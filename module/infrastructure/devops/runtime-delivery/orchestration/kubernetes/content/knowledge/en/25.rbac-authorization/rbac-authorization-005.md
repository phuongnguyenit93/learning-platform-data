# Tái sử dụng ClusterRole thông qua RoleBinding trong namespace Kubernetes

## Mục tiêu học tập

Kubernetes dùng **Role-Based Access Control (RBAC)** để xác định một danh tính được làm gì với tài nguyên API. Một nhu cầu thường gặp là dùng cùng một **bộ quyền chuẩn** cho nhiều nhóm ứng dụng, nhưng vẫn giữ ranh giới namespace. Thay vì sao chép nhiều `Role` giống nhau, có thể định nghĩa một **`ClusterRole` dùng chung** rồi gắn nó vào những namespace cụ thể bằng **`RoleBinding` riêng biệt**.

Điểm cốt lõi: **`ClusterRole` không đồng nghĩa quyền được cấp cho toàn cluster.** Nó là tập **quy tắc** có phạm vi tồn tại cluster-wide; phạm vi áp dụng thực tế phụ thuộc **loại binding**. `RoleBinding` tham chiếu ClusterRole chỉ cấp những quyền thích hợp đối với tài nguyên **namespaced trong namespace chứa RoleBinding**. Chỉ `ClusterRoleBinding` mới là cơ chế cấp quyền cluster-wide theo quy tắc ClusterRole, bao gồm tài nguyên cluster-scoped khi rule cho phép.

Bài thuộc chương **Phân quyền RBAC** của module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`. Nội dung liên hệ Pod, Deployment, Service, API resources, ServiceAccount, scheduling, storage, workload rollout và cách vận hành cluster theo **trạng thái mong muốn, nguyên tắc quyền tối thiểu và giám sát thay đổi an toàn**.

Sau bài học, bạn có thể:

1. Phân biệt `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding` về phạm vi tồn tại và phạm vi cấp quyền.
2. Dùng **một ClusterRole** thông qua **nhiều RoleBinding trong các namespace khác nhau**, không cần sao chép bộ rules.
3. Giải thích vì sao RoleBinding tham chiếu ClusterRole **không cấp** quyền đọc `nodes`/`namespaces` hoặc thay đổi tài nguyên cluster-scoped.
4. Viết `roleRef` đúng `apiGroup`/`kind`/`name` và khai báo `subjects` cho `ServiceAccount`/`User`/`Group` đúng ngữ cảnh.
5. Đọc và kiểm chứng RBAC với `kubectl auth can-i`, bao gồm giới hạn của kiểm thử qua impersonation và nguồn quyền khác.
6. Hiểu các nguy cơ của ClusterRole dùng chung: **thay rules ảnh hưởng nhiều namespace**, quyền cộng dồn, role aggregation, built-in roles và privilege escalation.
7. Thực hành trên namespace lab với ClusterRole `view` có sẵn: cấp quyền đọc cho từng ServiceAccount và thử kiểm tra **phạm vi namespace** mà không tự tạo ClusterRoleBinding.
8. Chẩn đoán lỗi `Forbidden`, thiếu quyền subresource, sai `apiGroup`/`resource`, trỏ sai danh tính hoặc namespace, và lên kế hoạch thay đổi RBAC có audit/rollback.

## 1. Bốn tài nguyên RBAC và ý nghĩa của “scope”

### 1.1. Quy tắc, đối tượng được cấp quyền và binding

RBAC trả lời một yêu cầu API thông qua các thành phần:

- **Subject / identity:** ai đang gửi yêu cầu? Một User, Group hoặc ServiceAccount đã được xác thực.
- **Rule:** các `verbs` như `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`; áp dụng lên `resources` và `apiGroups`, đôi khi giới hạn `resourceNames`.
- **Role / ClusterRole:** tài nguyên **chứa tập quy tắc**, bản thân nó **không gán** quyền cho một người hoặc service account.
- **RoleBinding / ClusterRoleBinding:** tài nguyên **nối subjects với Role hoặc ClusterRole**, qua đó quyết định phạm vi quyền được áp dụng.

~~~mermaid
flowchart LR
    SA["ServiceAccount<br/>apps-a/report-reader"]
    RB["RoleBinding<br/>namespace apps-a"]
    CR["ClusterRole<br/>report-observer<br/>(định nghĩa dùng chung)"]
    PodA["Pods trong apps-a"]
    RB2["RoleBinding<br/>namespace apps-b"]
    SA2["ServiceAccount<br/>apps-b/report-reader"]
    PodB["Pods trong apps-b"]
    SA --> RB --> CR
    RB -.->|"cấp quyền ở apps-a"| PodA
    SA2 --> RB2 --> CR
    RB2 -.->|"cấp quyền ở apps-b"| PodB
~~~

Các mũi tên chỉ quan hệ cấu hình/cấp quyền, không phải request flow trực tiếp từ ClusterRole tới Pod.

### 1.2. Ma trận phạm vi chuẩn

| Tài nguyên | Bản thân tồn tại ở đâu? | Tham chiếu tới | Phạm vi quyền được binding cấp |
|---|---|---|---|
| `Role` | **Một namespace** | Được `RoleBinding` trong cùng namespace tham chiếu | Namespace tương ứng. |
| `ClusterRole` | **Cluster-scoped** | Được `RoleBinding` hoặc `ClusterRoleBinding` tham chiếu | Phụ thuộc **loại binding**, không do ClusterRole tự quyết định. |
| `RoleBinding` | **Một namespace** | `Role` cùng namespace **hoặc** `ClusterRole` | Chỉ các tài nguyên namespaced trong **namespace của RoleBinding**. |
| `ClusterRoleBinding` | **Cluster-scoped** | `ClusterRole` | Quyền theo ClusterRole trên toàn cluster; tài nguyên cluster-scoped cũng được bao phủ nếu rules tương ứng. |

Điểm quan trọng: dù `ClusterRole` chứa rule `get pods` và `get nodes`, nếu chỉ gắn nó qua `RoleBinding` trong namespace `apps-a`, subject có thể được cấp `get pods` **trong apps-a** nhưng **không được cấp `get nodes` từ RoleBinding đó**.

**Không** suy ngược rằng subject chắc chắn không có quyền `get nodes`: nó có thể nhận quyền đó từ **một binding khác**, từ cơ chế authorization khác hoặc từ quyền nền của cluster. RBAC cho quyền theo kiểu **cộng dồn**, không có rule “deny” riêng để trừ đi quyền đã được cấp.

### 1.3. Hình dung request được xét ra sao

~~~mermaid
flowchart TD
    R["API request<br/>subject / verb / resource / namespace"]
    Auth["Authentication<br/>xác định User/Groups"]
    NZ{"Yêu cầu tới resource<br/>namespaced?"}
    RB["RoleBindings trong<br/>namespace của request"]
    CRB["ClusterRoleBindings<br/>có hiệu lực tương ứng"]
    Rules["Đối chiếu rules<br/>từ Roles/ClusterRoles"]
    Allow{"Có rule cho phép<br/>hợp lệ?"}
    Done["Authorized"]
    No["RBAC không cho phép"]
    R --> Auth --> NZ
    NZ -->|"Có"| RB --> Rules
    NZ -->|"Không"| CRB --> Rules
    NZ -->|"Có"| CRB
    Rules --> Allow
    Allow -->|"Có"| Done
    Allow -->|"Không"| No
~~~

Sơ đồ tập trung **RBAC authorizer**. Một cluster có thể cấu hình thêm authorizer khác (ví dụ Node/Webhook), và sau authorization request còn qua **admission** (nếu áp dụng). Vì vậy lỗi `Forbidden` có thể đến từ thiếu RBAC hoặc một lớp chính sách khác; thành công `auth can-i` cũng không có nghĩa request chắc chắn qua admission.

## 2. Tại sao tái sử dụng ClusterRole qua RoleBinding?

### 2.1. Bài toán sao chép Role

Giả sử một tổ chức có 30 namespace nhóm ứng dụng. Mọi namespace đều cần quyền đọc các Pod, Service, Deployment để quan sát, nhưng **không được sửa workload hoặc đọc Secret**.

Nếu mỗi namespace có một `Role` copy/paste:

- Quy tắc dễ **lệch nhau**: nơi có `pods/log`, nơi thiếu; nơi vô tình thêm `secrets`.
- Khi thay policy, phải cập nhật nhiều YAML; có thể bỏ sót và tạo drift.
- Việc đánh giá/audit khó vì 30 bản quy tắc có lịch sử khác nhau.

Với một `ClusterRole` dùng chung:

1. Platform/Security quản lý **một tập rules** với owner, review và version.
2. Mỗi namespace có **RoleBinding** riêng để chọn **subject nào** được nhận tập quyền đó.
3. Các namespace không tạo RoleBinding sẽ không được cấp quyền từ ClusterRole chung đó.
4. Thay đổi ClusterRole có thể đồng bộ logic policy, nhưng cũng có **blast radius lớn** nếu sửa sai.

### 2.2. Reuse không có nghĩa chia sẻ tất cả quyền

~~~text
ClusterRole: app-observer
  get/list/watch pods
  get pods/log
  get/list/watch services
  get/list/watch deployments.apps

Namespace team-a:
  RoleBinding: app-observer-for-a
  Subject: ServiceAccount team-a/reader
  Phạm vi: chỉ team-a

Namespace team-b:
  RoleBinding: app-observer-for-b
  Subject: ServiceAccount team-b/reader
  Phạm vi: chỉ team-b

Namespace team-c:
  Không tạo RoleBinding đó
  Không được cấp quyền từ ClusterRole app-observer
~~~

Đây là sự kết hợp giữa **tái sử dụng chính sách** và **phân quyền theo ranh giới namespace**. Nếu một service account `team-a/reader` được thêm vào RoleBinding ở `team-b` thì nó có thể được cấp quyền trên `team-b` **vì RoleBinding nằm ở team-b**; danh tính subject thuộc team-a không tự hạn chế phạm vi cấp quyền.

### 2.3. Khi nào nên dùng Role thay vì ClusterRole?

Chọn `Role` riêng nếu rules chỉ phù hợp với một namespace hoặc muốn **mỗi namespace thay đổi độc lập**, không chịu ảnh hưởng khi tập rules trung tâm thay đổi.

Chọn `ClusterRole + RoleBinding` khi cần một bộ rules **chuẩn hóa**, dùng lại tại nhiều namespace, platform chịu trách nhiệm quản trị và có quy trình kiểm soát version/impact.

Chọn `ClusterRoleBinding` chỉ khi subject **thật sự cần quyền cluster-wide** (ví dụ controller quản lý node/CRD hoặc xem tài nguyên across namespaces theo thiết kế được duyệt). Không chọn nó chỉ vì đối tượng đích là ClusterRole.

## 3. Cách viết ClusterRole tái sử dụng: đúng API group và đúng verb

### 3.1. ClusterRole chỉ định rules, không chỉ định namespace

Ví dụ một **ClusterRole do platform admin quản trị**, phục vụ quyền quan sát namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: app-observer-example
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments", "replicasets", "statefulsets"]
    verbs: ["get", "list", "watch"]
~~~

Đây là **manifest minh họa một policy do platform sở hữu**, **không phải tệp lab yêu cầu app team tự tạo**. Tài nguyên ClusterRole là cluster-scoped: chỉ tạo khi có quyền và change review phù hợp. Tên `app-observer-example` không thuộc nhóm `system:*` để tránh nhầm vai trò hệ thống.

Giải thích:

- API group của `pods`, `services`, `endpoints` là chuỗi rỗng `""` (core API group).
- API group của `deployments`, `replicasets`, `statefulsets` là `"apps"`.
- Đọc log Pod cần quyền lên **subresource `pods/log`**, không nhất thiết chỉ cần `get pods`.
- Không có `create`, `patch`, `update` hoặc `delete` nên rules này chỉ cho phép đọc các resource nêu rõ.
- Không có `secrets`, `configmaps`, `roles`, `rolebindings`, `nodes` hoặc `namespaces` trong tập rules.
- Không dùng `resources: ["*"]`, `verbs: ["*"]`; wildcard khó đánh giá khi API thêm tài nguyên mới.

**Lưu ý:** quyền đọc log vẫn có thể bộc lộ token, thông tin cá nhân hoặc dữ liệu nhạy cảm nếu ứng dụng ghi chúng vào log. “Read-only” **không đồng nghĩa** “không rủi ro bảo mật”. Nếu policy không cho đọc logs, loại bỏ rule `pods/log`.

### 3.2. Các verbs và subresources thường bị nhầm

| Rule/action | Permission cần xét | Vì sao dễ nhầm? |
|---|---|---|
| `kubectl get pod NAME` | `get` trên `pods` | Không cần `list` nếu chỉ đọc tên cụ thể, theo API request. |
| `kubectl get pods` | `list` trên `pods` | Có `get` không đồng nghĩa có `list`. |
| `kubectl get pods --watch` | `watch`, và có thể thêm `list` tùy lệnh/client flow | Một số watch clients cần list ban đầu. |
| `kubectl logs POD` | `get` trên `pods/log` | `pods/log` là subresource riêng. |
| `kubectl exec POD -- ...` | `create` trên `pods/exec` (và tùy client/protocol thêm verbs khác) | Cấp exec là quyền thực thi lệnh trong container, nhạy cảm. |
| `kubectl port-forward POD ...` | Thường cần quyền `create` trên `pods/portforward` | Có thể truy cập dịch vụ nội bộ không được expose; cần cân nhắc. |
| `kubectl scale deployment` | `update` trên `deployments/scale` và quyền khác tùy client | Không phải chỉ là `patch deployment`; có tác động workload/cost. |
| `kubectl rollout restart deployment` | Thường `patch` trên `deployments` | Là thao tác ghi, có thể làm thay Pods. |
| `kubectl get secrets` | `list` trên `secrets` | Secret chứa dữ liệu nhạy cảm, khác quyền đọc Pod. |
| `kubectl get nodes` | `get`/`list` trên `nodes` **cluster-scoped** | RoleBinding namespace không cấp quyền này từ ClusterRole. |

**Không** cấp `pods/exec` hoặc `pods/portforward` chỉ để người dùng xem trạng thái. Có thể sử dụng read-only endpoints, logs có giới hạn, metrics hoặc cơ chế debug có phê duyệt riêng.

### 3.3. Resource names và giới hạn chi tiết

Một RBAC rule có thể chỉ định `resourceNames` để giới hạn một số verbs tới resource được đặt tên:

~~~yaml
# Trích đoạn rule, không phải ClusterRole hoàn chỉnh
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["app-public-config"]
verbs: ["get", "update"]
~~~

Lưu ý:

- Với `list`/`watch` giới hạn `resourceNames`, client thường phải dùng field selector `metadata.name` thích hợp; lệnh liệt kê mọi resource sẽ không tự được phép.
- `create` không thể giới hạn một cách trực tiếp theo `resourceNames` vì tên object mới có thể chưa được xác định theo luồng admission.
- `resourceNames` không giới hạn nội dung key/data bên trong resource; nếu có `update`, subject vẫn có thể thay toàn bộ nội dung resource đó.
- RBAC không hỗ trợ ràng buộc theo từng field/label hoặc điều kiện nghiệp vụ tùy ý; muốn có cần cơ chế admission/policy khác.

Đối với bài này, ưu tiên rules nhỏ theo `resource + verb`, tránh đưa ví dụ giới hạn tên quá phức tạp vào các quyền cơ bản.

## 4. RoleBinding trỏ ClusterRole: đây mới là điểm định phạm vi

### 4.1. Manifest RoleBinding trong namespace

Giả sử ClusterRole `app-observer-example` đã được platform admin tạo và xác minh. Một ứng dụng ở namespace `team-a` có ServiceAccount `report-reader`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-observe
  namespace: team-a
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: app-observer-example
~~~

Các trường quyết định:

| Trường | Ý nghĩa | Lỗi hay gặp |
|---|---|---|
| `metadata.namespace` | **Namespace mà quyền được cấp** | Nghĩ rằng namespace của subject mới quyết định nơi có quyền. |
| `subjects[].kind` | `ServiceAccount`, `User` hoặc `Group` | Nhầm loại danh tính, nhất là User với ServiceAccount. |
| `subjects[].name` | Tên danh tính đúng kiểu | Viết sai tên SA khiến binding hợp lệ nhưng không gắn đúng subject cần dùng. |
| `subjects[].namespace` | Với ServiceAccount: namespace chứa **subject** | Bỏ trống hoặc nhầm namespace của SA khi có nhiều namespace. |
| `roleRef.apiGroup` | Luôn là `rbac.authorization.k8s.io` trong binding chuẩn | Sai apiGroup sẽ bị validation từ chối. |
| `roleRef.kind` | `ClusterRole` ở ví dụ này | Đặt `Role` sẽ tìm Role trong cùng namespace, không phải ClusterRole. |
| `roleRef.name` | Tên ClusterRole được tham chiếu | Tên sai/đối tượng chưa tồn tại làm rule không được áp cho subject như mong đợi. |

### 4.2. Cùng ClusterRole, thêm RoleBinding ở namespace khác

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: report-reader-observe
  namespace: team-b
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-b
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: app-observer-example
~~~

**Tính tái sử dụng:** hai RoleBinding có thể cùng tên ở hai namespace mà **không xung đột**, vì RoleBinding là tài nguyên namespaced. Chúng tham chiếu **cùng một ClusterRole cluster-scoped**, nhưng cấp quyền cho **hai subject khác nhau** và trong **hai namespace khác nhau**.

### 4.3. So sánh với ClusterRoleBinding

~~~yaml
# CẢNH BÁO — minh họa đối tượng KHÔNG dùng trong lab
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: risky-global-observer-example
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: app-observer-example
~~~

Manifest này có thể cấp quyền quan sát theo ClusterRole **trên toàn cluster** cho ServiceAccount `team-a/report-reader`, chứ không chỉ namespace `team-a`. **Không áp dụng** chỉ vì muốn “tái sử dụng” policy.

Ngay cả ClusterRole chứa chỉ tài nguyên namespaced, ClusterRoleBinding vẫn cấp quyền đối với những tài nguyên đó **ở mọi namespace**, vượt khỏi ranh giới mong muốn.

### 4.4. Quyền với tài nguyên cluster-scoped

Ví dụ ClusterRole có thêm:

~~~yaml
# Trích đoạn để giải thích, không phải policy khuyến nghị
- apiGroups: [""]
  resources: ["nodes", "namespaces", "persistentvolumes"]
  verbs: ["get", "list"]
~~~

Khi cluster-scoped rules này nằm trong ClusterRole:

- `RoleBinding` trong `team-a` **không cấp quyền** xem `nodes`/`namespaces`/`persistentvolumes` từ những rules đó.
- `ClusterRoleBinding` có thể cấp quyền này toàn cluster, theo rules và danh tính đã gắn.
- Những `nonResourceURLs` như `/healthz` cũng là phạm vi cấp cluster-wide qua ClusterRoleBinding, không được biến thành quyền namespaced nhờ RoleBinding.

Đây là lý do muốn tạo policy “chỉ có thể xem Pod trong namespace” thì phải **xác minh loại binding**, không chỉ kiểm tra tên ClusterRole.

## 5. Namespace của RoleBinding khác namespace của subject

### 5.1. Trường hợp bình thường: subject và binding cùng namespace

Nếu ServiceAccount `team-a/report-reader` được gắn qua RoleBinding ở `team-a`, nó nhận quyền theo rules đối với tài nguyên namespaced **trong team-a**. Đó là cấu hình phổ biến vì đơn giản, phù hợp ranh giới ownership và dễ audit.

### 5.2. Cross-namespace ServiceAccount subject vẫn hợp lệ

RoleBinding ở `team-b` **có thể** tham chiếu ServiceAccount thuộc `team-a`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: external-reader
  namespace: team-b
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: team-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: app-observer-example
~~~

Khi đó identity `system:serviceaccount:team-a:report-reader` được RoleBinding này cấp quyền **trên team-b**, không phải trên team-a. Nó không cần được tạo lại trong team-b để trở thành subject.

**Đây là khả năng kỹ thuật, không phải khuyến nghị mặc định.** Cross-namespace binding làm quyền khó theo dõi hơn và có thể phá ranh giới giữa các nhóm. Nên cần chủ namespace đích `team-b` phê duyệt, ghi rõ lý do, thời hạn và audit.

### 5.3. Đừng nhầm ServiceAccount với User hoặc Group

~~~yaml
# Các dạng subjects minh họa; không tự ghép tất cả vào binding production.
subjects:
  - kind: ServiceAccount
    name: deploy-bot
    namespace: team-a
  - kind: User
    name: alice@example.test
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: app-observers
    apiGroup: rbac.authorization.k8s.io
~~~

- `ServiceAccount` là danh tính do Kubernetes quản lý trong một namespace, khi xác thực có dạng thường gặp `system:serviceaccount:<namespace>:<name>`.
- `User` và `Group` có tên do hệ thống xác thực/identity provider quyết định; Kubernetes RBAC **không tự tạo** một người dùng chỉ vì bạn ghi tên trong binding.
- Với `User`/`Group`, dùng `apiGroup: rbac.authorization.k8s.io`; với `ServiceAccount` cần `namespace` và tên SA. Có thể ghi rõ namespace cho SA để tránh cách diễn giải sai.
- Nhóm đặc biệt `system:serviceaccounts` bao gồm nhiều ServiceAccount; `system:serviceaccounts:<namespace>` có phạm vi theo namespace identity. Bind cả nhóm quá rộng có thể cấp quyền cho workload mới chưa được rà soát.

Không dùng subject `system:authenticated` hoặc `system:serviceaccounts` toàn cluster chỉ để “cho ai cũng xem được”, trừ khi đó thật sự là quyết định chính sách đã được thẩm định kỹ.

### 5.4. ServiceAccount chỉ là identity, không phải credential phải chia sẻ

Không cần trích xuất token bí mật của một ServiceAccount rồi gửi cho người thử nghiệm để xác minh RBAC. Việc cấp quyền được biểu đạt bằng RoleBinding; credential vẫn phải được bảo vệ.

Nếu một Pod không cần truy cập Kubernetes API, có thể cấu hình:

~~~yaml
spec:
  serviceAccountName: report-reader
  automountServiceAccountToken: false
~~~

Điều này giúp tránh tự động mount token vào Pod, nhưng cũng có nghĩa workload không thể mặc nhiên dùng in-cluster API client dựa trên mounted token. Khi workload cần gọi API, phải thiết kế ServiceAccount/TokenRequest/mount/rotation phù hợp với nhu cầu thật và **không ghi token vào log hoặc tài liệu lab**.

Một Pod dùng `serviceAccountName` nào thì nhận danh tính tương ứng cho các request được xác thực bằng token của SA đó; **không** nhận quyền chỉ vì Pod có tên/label trùng RoleBinding.

## 6. Nhiều RoleBinding và nguyên tắc cộng dồn quyền

### 6.1. RBAC cho phép nếu có ít nhất một rule phù hợp

Một danh tính có thể đồng thời được gắn:

~~~text
ServiceAccount team-a/report-reader
  RoleBinding 1 -> ClusterRole app-observer-example  (read pods/deployments)
  RoleBinding 2 -> Role config-editor               (update một configmap)
  RoleBinding 3 -> ClusterRole team-maintainer       (patch deployments)
~~~

Quyền thực là **hợp của các rule được cấp** theo các RoleBinding/ClusterRoleBinding phù hợp. Một RoleBinding chỉ đọc **không thể phủ định** quyền ghi được cấp bởi một binding khác. RBAC không có `deny` rule để “trừ quyền”.

Vì vậy, nếu `kubectl auth can-i delete pods` trả `yes` dù RoleBinding `view` không có quyền delete, phải tìm **binding khác** (hoặc authorizer khác), không kết luận RBAC đã bỏ qua RoleBinding `view`.

### 6.2. Danh tính có thể nhận quyền qua nhiều group

User có thể thuộc những nhóm do identity provider cung cấp; ServiceAccount thuộc nhóm hệ thống thích hợp. Một RoleBinding gắn Group thay vì tên User có thể cấp quyền cho **mọi thành viên của nhóm**, và việc đổi membership tại identity provider làm quyền thay đổi mà không cần sửa YAML RBAC.

Những câu hỏi audit nên có:

- Subject là User, Group hay ServiceAccount?
- Nếu Group, membership được quản lý tại đâu?
- Có RoleBinding tương ứng trong namespace khác hoặc ClusterRoleBinding toàn cluster không?
- Có quyền từ default user-facing roles hoặc aggregated ClusterRole không?
- Có controller/operator tự tạo hoặc reconcile RBAC thay đổi không?

### 6.3. Những quyền có thể gián tiếp dẫn tới leo thang đặc quyền

Một subject có quyền `create pods` hoặc `patch deployments` trong namespace có thể đưa workload chạy dưới ServiceAccount **mạnh hơn**, mount Secret, sửa container command hoặc chạy mã không tin cậy nếu không có admission policy kiểm soát. Quyền thay workloads là quyền nhạy cảm, không chỉ “quyền sửa YAML”.

Tương tự:

- `get/list/watch secrets` có thể đọc credential nhạy cảm.
- `pods/exec` có thể truy cập filesystem, environment và service identity bên trong container.
- `create rolebindings` hoặc `update roles` có kiểm soát chống escalation riêng, nhưng vẫn cần giới hạn chặt.
- `impersonate` cho User/Group/ServiceAccount cho phép kiểm tra/đóng vai danh tính khác khi được cấp; rất nhạy cảm.

**Đừng cấp wildcard hoặc built-in `edit`/`admin` cho máy chỉ cần quan sát**. Hãy kiểm tra rules của role ở đúng cluster vì built-in roles có thể được mở rộng hoặc thay đổi theo tài nguyên/extension đã cài.

## 7. Built-in ClusterRoles và role aggregation

### 7.1. `view`, `edit` và `admin` là các vai trò phổ biến, không phải hợp đồng bất biến

Kubernetes cung cấp các user-facing ClusterRoles như `view`, `edit`, `admin`. Trong những cluster bình thường:

- `view` cho phép đọc phần lớn tài nguyên namespaced, nhưng **cố ý không cấp quyền đọc Secret** trong cấu hình mặc định.
- `edit` cho phép chỉnh sửa nhiều tài nguyên namespaced, có thể tạo khả năng truy cập gián tiếp Secret hoặc chạy Pod dưới ServiceAccount; không nên cấp chỉ vì tiện.
- `admin` cho phép quản trị nhiều đối tượng namespaced và có phạm vi khả năng với roles/bindings theo kiểm tra chống privilege escalation.

**Điều quan trọng:** quyền thực của built-in roles cần kiểm tra trên **cluster cụ thể**, vì Kubernetes có cơ chế aggregated ClusterRoles và các API extension/controller có thể bổ sung rules. Không dùng mô tả khái quát ở đây để khẳng định `view` luôn đúng y hệt ở mọi phiên bản.

~~~bash
# Read-only, cần quyền đọc ClusterRole
kubectl get clusterrole view -o yaml
kubectl get clusterrole edit -o yaml
kubectl get clusterrole admin -o yaml
~~~

Đối với lab ở mục 10, dùng **ClusterRole `view` có sẵn** để tránh yêu cầu học viên tự tạo ClusterRole cluster-scoped; trước khi bind phải xem rules thật và được platform cho phép.

### 7.2. Aggregated ClusterRole có thể thay đổi policy trung tâm

Một ClusterRole có thể có `aggregationRule`, cho phép controller tổng hợp các rules từ những ClusterRole khác có labels phù hợp. Ví dụ khái niệm:

~~~yaml
# CHỈ minh họa, KHÔNG tạo trên cluster dùng chung.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: example-aggregated-observer
aggregationRule:
  clusterRoleSelectors:
    - matchLabels:
        rbac.example.test/aggregate-to-observer: "true"
rules: []
~~~

Khi role được quản lý bởi aggregation controller, các rules trong role có thể được tái tính từ tập role được chọn; chỉnh tay `rules` không phải cách bền vững để thay đổi một aggregated ClusterRole.

Các built-in user-facing ClusterRoles có nhãn aggregation được dùng rộng rãi để cho các controller/CRDs mở rộng quyền một cách có chủ đích. Nhưng nếu một role bị gắn nhãn aggregate sai, nó có thể **mở rộng quyền của `view`/`edit`/`admin` ở nhiều namespace** thông qua các binding hiện có.

**Guardrail:** không tự thêm labels `rbac.authorization.k8s.io/aggregate-to-view`, `aggregate-to-edit` hoặc `aggregate-to-admin` lên role không được thẩm định. Đây là thay đổi có tác động rộng, không phải mẹo giúp custom resource hiện ra trong `kubectl get`.

### 7.3. ClusterRole dùng chung thay đổi là đổi policy cho nhiều namespace

Giả sử ClusterRole `app-observer-example` đang được 30 RoleBinding tham chiếu. Khi thêm rule:

~~~yaml
# ANTI-PATTERN — KHÔNG triển khai để "tiện điều tra"
- apiGroups: [""]
  resources: ["secrets"]
  verbs: ["get", "list", "watch"]
~~~

**Mọi subject đã được gắn ở 30 namespace** có thể nhận quyền mới trong những namespace tương ứng, sau khi controllers/authorizers cập nhật trạng thái. Vì vậy thay đổi rules của ClusterRole shared cần impact assessment theo danh sách bindings, security review và có thể version role theo release.

Không cố định giả định “RoleBinding không đổi nên quyền không đổi”; **đối tượng được tham chiếu cũng là một phần của policy**.

## 8. Cơ chế an toàn khi tạo hoặc thay RBAC

### 8.1. `roleRef` là immutable

Kubernetes không cho thay các trường `roleRef` của RoleBinding/ClusterRoleBinding sau khi tạo. Ví dụ chuyển từ `view` sang `edit` bằng cách chỉ `kubectl apply` sửa `roleRef.name` trong RoleBinding đã tồn tại có thể bị từ chối.

Cần lập kế hoạch **xóa/tạo lại binding** hoặc tạo binding mới sau khi kiểm tra quyền/phạm vi; với workload thật, đó là một thay đổi authorization có khả năng làm gián đoạn hoặc mở rộng quyền trong khoảng chuyển giao. Thực hiện qua GitOps/change control có review và rollback phù hợp, không xóa RoleBinding production để thử.

### 8.2. Không phải ai có quyền tạo RoleBinding cũng được tự cấp quyền bất kỳ

Kubernetes RBAC có cơ chế hạn chế **privilege escalation**:

- Khi tạo hoặc cập nhật `Role`/`ClusterRole`, người thực hiện thường phải **đã có** những quyền đang được đưa vào role ở đúng phạm vi, hoặc có quyền `escalate` phù hợp.
- Khi tạo/cập nhật binding, người thực hiện thường phải có quyền đang cấp qua role đó ở phạm vi phù hợp, hoặc có quyền `bind` trên role được tham chiếu.
- Các rule này bảo vệ khỏi tình huống “có quyền tạo RoleBinding nên tự bind `cluster-admin` cho mình”.

Các quyền `bind`, `escalate` và `impersonate` là quyền **rất nhạy cảm**. Không đề xuất thêm chúng một cách tùy tiện để khắc phục lỗi `Forbidden`.

### 8.3. RBAC không thay authentication và admission

Một workflow thường trải qua:

~~~mermaid
flowchart LR
    Client["kubectl / ứng dụng"]
    AuthN["Authentication<br/>User/ServiceAccount"]
    AuthZ["Authorization<br/>RBAC + authorizers cấu hình"]
    Admit["Admission<br/>policies / webhooks"]
    API["API resource được cập nhật"]
    Client --> AuthN --> AuthZ --> Admit --> API
~~~

Ví dụ `kubectl auth can-i create pods` có thể cho kết quả `yes`, nhưng `kubectl apply` vẫn bị Pod Security Admission chặn vì container privileged. Khi đó cần phân biệt **“được phép tạo Pod”** với **“Pod spec được admission chấp nhận”**.

### 8.4. Đừng nhầm đọc thông tin với khả năng hành động thực

Những thao tác như `kubectl auth can-i --list` liệt kê quyền được suy ra, nhưng có thể **không thể hiện đầy đủ các rule dựa trên context authorizer phức tạp hoặc resourceNames**, và không thay được kiểm thử request cụ thể trên API.

Nên kiểm tra theo từng cặp `verb/resource/namespace` và đối chiếu với thao tác dự kiến. Một quy trình read-only có thể vẫn cần hai verbs riêng (`list` và `watch`), hoặc `pods/log`, tùy công cụ.

## 9. Quy trình thiết kế một ClusterRole dùng chung trong tổ chức

### 9.1. Bắt đầu từ nhu cầu, không bắt đầu từ `cluster-admin`

Một nhóm phát triển muốn xem trạng thái Pod, đọc logs và biết Deployment hiện ở revision nào. Đừng bắt đầu bằng một mẫu `ClusterRoleBinding` gắn `cluster-admin` vì nhanh.

Hãy lập bảng yêu cầu:

| Hành động thực tế | API group / resource / verb | Namespace cần dùng | Có bắt buộc? |
|---|---|---|---|
| Xem thông tin Pod | `""` / `pods` / `get,list,watch` | Namespace ứng dụng | Có |
| Đọc log ứng dụng | `""` / `pods/log` / `get` | Namespace ứng dụng | Theo chính sách bảo mật |
| Xem Service | `""` / `services` / `get,list,watch` | Namespace ứng dụng | Có |
| Xem Deployment/ReplicaSet | `apps` / `deployments,replicasets` / `get,list,watch` | Namespace ứng dụng | Có |
| Xem Secret | `""` / `secrets` / `get,list` | Không cần | **Không cấp** |
| Exec vào container | `""` / `pods/exec` / `create` | Không cần | **Không cấp** |
| Scale Deployment | `apps` / `deployments/scale` / `update,patch` | Không cần | **Không cấp** |
| Xem toàn bộ node | `""` / `nodes` / `get,list` | Cluster-scoped, không thuộc nhu cầu | **Không cấp** |

Kiểm chứng người dùng có cần `watch` thật không; nếu tool chỉ gọi `get`/`list`, giảm verbs dư thừa. Không dùng `apiGroups: ["*"]` để “tránh quên CRD”.

### 9.2. Chọn đối tượng chủ sở hữu policy

| Thành phần | Owner hợp lý | Phạm vi thay đổi |
|---|---|---|
| ClusterRole `app-observer` | Platform/Security | Rules dùng chung; mọi namespace đã bind có thể bị ảnh hưởng. |
| RoleBinding trong `team-a` | Chủ namespace phối hợp platform | Subject nào có quyền trong namespace team-a. |
| ServiceAccount `team-a/report-reader` | Nhóm ứng dụng, theo policy | Danh tính của workload, Pod sử dụng và vòng đời token. |
| Impersonation / audit / admission | Cluster administrator/Security | Bảo đảm đánh giá quyền và ghi vết theo chính sách. |

Đây là cách tách **policy definition** khỏi **policy assignment**. Nếu tổ chức dùng GitOps/Helm/operator, xác định một source-of-truth cho ClusterRole và nguồn phù hợp cho RoleBinding; tránh hai controller cùng tranh chỉnh RBAC.

### 9.3. Tái sử dụng nhưng phải có cơ chế thay đổi version

Giả sử một nhóm cần thêm quyền đọc `jobs.batch`, nhưng các namespace khác chưa xác nhận cần nó:

- Có thể lập review nâng ClusterRole `app-observer`, liệt kê tất cả RoleBindings tham chiếu và đánh giá blast radius.
- Hoặc tạo một ClusterRole phiên bản/mục đích mới `app-observer-v2` rồi cho một namespace canary chuyển bằng **RoleBinding mới** có chủ đích.
- Khi muốn đổi `roleRef`, nhớ rằng field immutable; đừng cố patch trực tiếp một binding cũ.
- Xóa role/binding cũ chỉ sau khi xác minh không còn workload phụ thuộc và các owner đã phê duyệt.

Nếu đã dùng ClusterRole aggregated, phải biết tập contributor roles thay đổi ở đâu. Không nghĩ khóa file YAML ClusterRole chính là đã khóa được tập quyền hiệu lực.

### 9.4. Xem trước và lập kế hoạch triển khai

Với các file RBAC do owner quản lý:

~~~bash
# Đọc trước khi thay quyền; không thay bản ghi đang chạy.
kubectl config current-context
kubectl get clusterrole app-observer-example -o yaml
kubectl -n TEN_NAMESPACE get rolebinding report-reader-observe -o yaml

# Chỉ dùng khi đã có manifest chính xác và quyền thử.
kubectl apply --dry-run=server -f binding.yaml
kubectl diff -f binding.yaml
~~~

`kubectl diff` có thể trả exit code 1 khi phát hiện khác biệt. `--dry-run=server` xác minh schema/admission và cơ chế cấp quyền thao tác của identity đang dùng, **không chứng minh subject sau khi bind sẽ chỉ có những quyền bạn nghĩ**. Phải kiểm tra cả những bindings khác và permissions thực tế.

## 10. Lab an toàn: một ClusterRole `view`, hai RoleBinding ở hai namespace

### 10.1. Mục đích và điều kiện an toàn

Lab tạo:

- Namespace `rbac-reuse-lab-a` với ServiceAccount `observer` và RoleBinding `observer-view`.
- Namespace `rbac-reuse-lab-b` với một ServiceAccount `observer` **khác** và RoleBinding cùng tên `observer-view`.
- Cả hai RoleBinding tham chiếu ClusterRole **`view` có sẵn** trong cluster.

Lab **không** tạo/đổi ClusterRole, ClusterRoleBinding, ClusterRole `cluster-admin`, user credential hoặc ServiceAccount token. Không cần triển khai Pod, không cần chạy ứng dụng truy cập API, không làm ảnh hưởng dữ liệu lưu trữ hay Service công khai.

**Điều kiện:** cluster thử nghiệm, namespace lab được phép tạo, RoleBinding policy được admin cho phép, và ClusterRole `view` đã được kiểm tra rules đúng mục đích. Nếu bạn không có quyền bind `view`, đó là giới hạn bảo mật bình thường; **không tự thêm `bind`/`escalate`/`impersonate` để vượt qua**.

### Bước 1 — Xác nhận context và mức quyền hiện tại

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces

# Nếu có quyền đọc cluster-scoped ClusterRole:
kubectl get clusterrole view -o yaml
~~~

Đọc `rules` của `view` trên cluster thực. Built-in `view` thông thường cho đọc Pod, Service và Deployment nhưng không cấp đọc Secret. Tuy nhiên role aggregation và tùy biến cluster có thể thay đổi rules; nếu `view` đã có quyền trái policy lab, **dừng và xin một ClusterRole read-only được platform cung cấp**, không mặc nhiên bind.

Chỉ tạo namespace khi đúng context cluster lab và được phép:

~~~bash
kubectl create namespace rbac-reuse-lab-a
kubectl create namespace rbac-reuse-lab-b
~~~

Nếu không có quyền tạo namespace, có thể dùng một hoặc hai namespace lab **được cấp trước** và đổi namespace trong mọi manifest/lệnh; không tạo binding trong namespace production/shared nếu không được chủ sở hữu duyệt.

### Bước 2 — Tạo ServiceAccount cho từng namespace

Lưu thành `subjects.yaml`:

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer
  namespace: rbac-reuse-lab-a
automountServiceAccountToken: false
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer
  namespace: rbac-reuse-lab-b
automountServiceAccountToken: false
~~~

Hai ServiceAccounts trùng `metadata.name` nhưng **khác namespace**, nên là hai danh tính khác nhau:

~~~text
system:serviceaccount:rbac-reuse-lab-a:observer
system:serviceaccount:rbac-reuse-lab-b:observer
~~~

Trong lab không tạo Pod và không cần API token. `automountServiceAccountToken: false` giảm việc tự mount credential khi Pod dùng ServiceAccount này; không làm RoleBinding mất hiệu lực về mặt authorization.

Trước khi áp dụng:

~~~bash
kubectl auth can-i create serviceaccounts -n rbac-reuse-lab-a
kubectl auth can-i create serviceaccounts -n rbac-reuse-lab-b
kubectl apply --dry-run=server -f subjects.yaml
kubectl apply -f subjects.yaml
kubectl -n rbac-reuse-lab-a get serviceaccount observer
kubectl -n rbac-reuse-lab-b get serviceaccount observer
~~~

### Bước 3 — Tạo hai RoleBinding cùng trỏ đến `view`

Lưu thành `bindings.yaml`:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer-view
  namespace: rbac-reuse-lab-a
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: rbac-reuse-lab-a
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: observer-view
  namespace: rbac-reuse-lab-b
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: rbac-reuse-lab-b
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: view
~~~

Đọc kỹ:

1. **ClusterRole `view` chỉ tồn tại một lần** ở phạm vi cluster; lab không tạo bản sao.
2. `RoleBinding/observer-view` ở A và B có cùng tên nhưng thuộc hai namespace nên không trùng object.
3. `subjects[].namespace` lần lượt A/B giúp tham chiếu **đúng ServiceAccount**.
4. `metadata.namespace` của từng RoleBinding quyết định **phạm vi quyền**, không phải `roleRef` hay tên SA.

Xác minh quyền thao tác của **người chạy lab**:

~~~bash
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n rbac-reuse-lab-a
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io \
  -n rbac-reuse-lab-b
kubectl apply --dry-run=server -f bindings.yaml
~~~

Ngay cả nếu `can-i create rolebindings` trả `yes`, server dry-run hoặc apply vẫn có thể bị từ chối nếu người dùng **không có quyền cấp bộ rules của `view` hoặc quyền `bind` cần thiết**. Đây là chính sách chống privilege escalation có chủ đích.

Chỉ khi platform đã cho phép RoleBinding `view` trong cả hai namespace:

~~~bash
kubectl apply -f bindings.yaml
kubectl -n rbac-reuse-lab-a get rolebinding observer-view -o yaml
kubectl -n rbac-reuse-lab-b get rolebinding observer-view -o yaml
~~~

Không tạo ClusterRoleBinding chỉ để kiểm tra hiệu quả. Lab này hướng tới quyền **giới hạn theo namespace**.

### Bước 4 — Kiểm tra danh tính và phạm vi từ YAML

~~~bash
kubectl -n rbac-reuse-lab-a describe rolebinding observer-view
kubectl -n rbac-reuse-lab-b describe rolebinding observer-view
kubectl get clusterrole view -o name
~~~

Kỳ vọng:

~~~text
RoleBinding namespace A:
  roleRef: ClusterRole/view
  subjects: ServiceAccount rbac-reuse-lab-a/observer

RoleBinding namespace B:
  roleRef: ClusterRole/view
  subjects: ServiceAccount rbac-reuse-lab-b/observer

ClusterRole:
  clusterrole.rbac.authorization.k8s.io/view
~~~

Đây là kiểm chứng **cấu trúc binding**. Nó không thay thế phép thử authorization từng verb/resource hoặc rà soát quyền cộng dồn.

### Bước 5 — Kiểm tra quyền bằng impersonation nếu được cấp phép

Lệnh `kubectl auth can-i --as=...` cho phép mô phỏng danh tính khi người thực hiện có **quyền impersonate** tương ứng. Không mặc định mọi user được phép dùng `--as`; nếu gặp `Forbidden` trong bước impersonation, **không tự cấp thêm** quyền. Nhờ platform/SRE thực hiện SubjectAccessReview trong kênh được phê duyệt.

~~~bash
# CHỈ chạy nếu user đã được phép impersonate danh tính lab.
kubectl auth can-i list pods \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i list pods \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-b

kubectl auth can-i list pods \
  --as=system:serviceaccount:rbac-reuse-lab-b:observer \
  -n rbac-reuse-lab-b

kubectl auth can-i list pods \
  --as=system:serviceaccount:rbac-reuse-lab-b:observer \
  -n rbac-reuse-lab-a
~~~

Với cluster lab không có binding khác và mô phỏng identity/group đúng, kết quả kỳ vọng:

| Danh tính | Namespace truy vấn | `list pods` | Giải thích |
|---|---|---|---|
| `lab-a:observer` | `rbac-reuse-lab-a` | **yes** | Được bind `view` trong A. |
| `lab-a:observer` | `rbac-reuse-lab-b` | **no** | Không có RoleBinding trong B cho SA A. |
| `lab-b:observer` | `rbac-reuse-lab-b` | **yes** | Được bind `view` trong B. |
| `lab-b:observer` | `rbac-reuse-lab-a` | **no** | Không có RoleBinding trong A cho SA B. |

**Đây là kỳ vọng trong một môi trường cô lập với quyền nền đã được kiểm chứng, không phải bảo đảm cho mọi cluster.** Nếu nhận `yes` ở namespace bên kia, điều tra các bindings/group quyền khác; không suy rằng RoleBinding này tự lan quyền. Nếu nhận `error` vì thiếu impersonation permission, phân biệt lỗi của **người kiểm thử** với quyền của **ServiceAccount được thử**.

### Bước 6 — Kiểm chứng quyền đọc và quyền nhạy cảm

Nếu được phép impersonate:

~~~bash
# Trong namespace của SA A:
kubectl auth can-i get pods \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i list deployments.apps \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

# Những quyền KHÔNG mong muốn theo lab:
kubectl auth can-i list secrets \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i delete pods \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i get nodes \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer
~~~

Tập quyền `view` mặc định **thường** cho đọc Pods/Deployments, không cho đọc Secrets, xóa Pod hoặc xem nodes; nhưng kết quả cuối cùng phụ thuộc rules của `view` và **các binding/authorizer khác**. Trong môi trường được cấu hình khác, dùng kết quả để phân tích chính sách thay vì chỉnh quyền ngay.

Điểm quan trọng: `kubectl auth can-i get nodes` phải chạy **không có `-n`**, vì Node là tài nguyên cluster-scoped. RoleBinding namespace không cấp quyền node dù có roleRef tới ClusterRole.

### Bước 7 — Kiểm tra quyền phụ thuộc vào subresource

Với custom ClusterRole `app-observer-example`, người dùng có thể có `get pods/log` nhưng không có `pods/exec`. Còn built-in `view` thường cho đọc logs nhưng không cho exec; hãy xác minh cụ thể bằng:

~~~bash
# Nếu kubectl version hỗ trợ --subresource:
kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a

kubectl auth can-i create pods --subresource=exec \
  --as=system:serviceaccount:rbac-reuse-lab-a:observer \
  -n rbac-reuse-lab-a
~~~

**Chỉ chạy khi có quyền impersonate.** Nếu kubectl version không hỗ trợ flag `--subresource`, xem `kubectl auth can-i --help` của bản đang dùng và áp dụng phương pháp kiểm tra SubresourceAccessReview tương đương do platform cung cấp. Không dùng `kubectl exec` vào Pod thật để thử một quyền có rủi ro cao.

### Bước 8 — Dọn dẹp đúng phạm vi

~~~bash
kubectl config current-context
kubectl -n rbac-reuse-lab-a get serviceaccount,rolebinding
kubectl -n rbac-reuse-lab-b get serviceaccount,rolebinding
~~~

Chỉ khi **cả hai namespace** do bạn tạo riêng cho lab, không có workload/dữ liệu của người khác:

~~~bash
kubectl delete namespace rbac-reuse-lab-a
kubectl delete namespace rbac-reuse-lab-b
~~~

Nếu dùng namespace lab **được cấp chung**, chỉ xóa đúng RoleBinding và ServiceAccount `observer` do bạn tạo (sau khi xác minh owner), **không xóa namespace**. Không xóa hoặc sửa ClusterRole `view`, vì đây là tài nguyên **cluster-scoped được nhiều workload khác sử dụng**.

### 10.2. Kết quả nghiệm thu lab

| Kiểm tra | Đạt khi |
|---|---|
| Hai namespace riêng | Có đúng A/B, thuộc phạm vi được cấp. |
| Hai ServiceAccounts | Cùng tên `observer` nhưng khác namespace. |
| Hai RoleBindings | Mỗi binding chỉ ở một namespace và trỏ `ClusterRole/view`. |
| ClusterRole dùng lại | Không có bản sao `view`, không tạo ClusterRoleBinding. |
| Quyền trong namespace của subject | `list pods` được phép theo policy `view` thực tế. |
| Không lan sang namespace khác | Không được phép khi không có nguồn quyền khác. |
| Các quyền nhạy cảm | Không có `delete pods`, `list secrets` hoặc `get nodes` từ cấu hình lab. |
| Dọn lab | Chỉ xóa tài nguyên do lab sở hữu; ClusterRole `view` còn nguyên. |

**Không coi lab là thành công chỉ vì `kubectl apply` trả về Created/Configured.** Phải chứng minh mối quan hệ giữa **identity → RoleBinding namespace → ClusterRole rules → request cụ thể**, và kiểm tra các nguồn quyền khác khi kết quả không như mong đợi.

## 11. Runbook: API báo `Forbidden` dù đã tạo RoleBinding

### 11.1. Đọc thông báo lỗi theo danh tính, verb, resource và namespace

Ví dụ lỗi:

~~~text
Error from server (Forbidden):
pods is forbidden:
User "system:serviceaccount:team-a:report-reader"
cannot list resource "pods" in API group ""
in the namespace "team-b"
~~~

Lỗi cho biết:

1. **Danh tính đã xác thực** là ServiceAccount `team-a/report-reader`.
2. Hành động là `list`, không phải `get`.
3. Tài nguyên là `pods` thuộc core API group `""`.
4. Namespace được truy vấn là `team-b`.

Nếu RoleBinding chỉ tồn tại ở `team-a`, lỗi trong `team-b` là **hành vi đúng** theo phạm vi. Không tạo ClusterRoleBinding toàn cluster để “sửa” một yêu cầu vốn không được phép.

### 11.2. Cây quyết định chẩn đoán

~~~mermaid
flowchart TD
    A["API trả Forbidden"]
    B{"Identity trong lỗi<br/>đúng SA/User/Group?"}
    C["Kiểm tra kubeconfig,<br/>serviceAccountName, token/audience"]
    D{"Request namespace<br/>đúng nơi dự kiến?"}
    E["Kiểm tra -n, context,<br/>metadata.namespace"]
    F{"RoleBinding ở namespace<br/>đó có subject đúng?"}
    G["Kiểm tra subjects, roleRef,<br/>role tồn tại"]
    H{"ClusterRole có rule<br/>group/resource/verb?"}
    I["Kiểm tra API group,<br/>subresource và verbs"]
    J{"Subject còn có<br/>quyền qua binding khác?"}
    K["Kiểm tra quyền cộng dồn,<br/>aggregation, authorizers"]
    L["Kiểm tra admission/API<br/>nếu auth đã cho phép"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Không"| G
    F -->|"Có"| H
    H -->|"Không"| I
    H -->|"Có"| J
    J -->|"Có/Không"| K --> L
~~~

Không phải mọi `Forbidden` đều có nguyên nhân thiếu RoleBinding: lệnh có thể bị từ chối do **RBAC escalation guard, impersonation, admission policy hoặc authorizer khác**, tùy điểm thất bại.

### 11.3. Lệnh đọc kiểm tra RoleBinding và ClusterRole

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get rolebinding
kubectl -n TEN_NAMESPACE describe rolebinding TEN_BINDING
kubectl -n TEN_NAMESPACE get rolebinding TEN_BINDING -o yaml

# ClusterRole là cluster-scoped; không dùng -n để xác định một bản riêng.
kubectl get clusterrole TEN_CLUSTERROLE -o yaml
~~~

Đối chiếu:

- `metadata.namespace` của **RoleBinding** với namespace thật của request.
- `subjects[]` với User/Group/ServiceAccount thực ghi trong `Forbidden`.
- `subjects[].namespace` của ServiceAccount: đúng nơi **identity được tạo**.
- `roleRef.kind: ClusterRole`, `roleRef.name` đúng và ClusterRole tồn tại.
- `rules[].apiGroups`, `rules[].resources` và `verbs` đúng với API request.
- Nếu giới hạn `resourceNames`, request có tên hoặc field selector được phép chưa?

Không bắt đầu bằng `kubectl get clusterrolebinding` trên tất cả cluster nếu không có quyền. Nếu cần xem quyền toàn cluster, nhờ platform cung cấp inventory/báo cáo audit theo policy.

### 11.4. Bảng lỗi thường gặp

| Dấu hiệu | Nguyên nhân có thể | Cách xác minh và giải quyết |
|---|---|---|
| `cannot list pods` | Role có `get` nhưng không có `list`; sai namespace/binding | Đọc verb và `metadata.namespace`; chỉ thêm `list` nếu thực sự cần. |
| `cannot get pods/log` | Role có `get pods` nhưng thiếu `get pods/log` | Thêm subresource rule ở ClusterRole **sau security review** hoặc dùng cơ chế logs khác. |
| `cannot get deployments.apps` | Role khai báo `apiGroups: [""]` thay vì `"apps"` | Đối chiếu API group đúng, không mở wildcard. |
| `cannot create pods` | Role `view` không có quyền tạo | Đây là hành vi đúng nếu subject chỉ nên quan sát. |
| `cannot list secrets` | `view` mặc định không đọc Secret | Không cấp Secret read trừ khi có nhu cầu, approval và bảo vệ dữ liệu. |
| `cannot get nodes` | Node là cluster-scoped, RoleBinding không cấp quyền cluster-wide | Không đổi sang ClusterRoleBinding nếu không cần quyền toàn cluster. |
| SA A không đọc namespace B | RoleBinding chỉ có ở A | Nếu có lý do cần B, chủ B phê duyệt binding riêng trong B. |
| Binding có SA cùng tên nhưng không tác dụng | `subjects[].namespace` sai hoặc Pod dùng SA khác | Kiểm tra `serviceAccountName` thực của Pod và subjects. |
| `roleRef: Role` nhưng chỉ tồn tại ClusterRole | Binding đang tìm Role namespaced không tồn tại | Sửa thiết kế bằng binding mới tới ClusterRole đúng; `roleRef` immutable. |
| Lỗi cập nhật `roleRef` | `roleRef` không thay được sau khi tạo | Lập kế hoạch recreate binding, audit, tránh khoảng hở quyền. |
| Người tạo binding bị từ chối dù `can-i create` là yes | RBAC privilege escalation guard chưa cho phép bind quyền trong role | Nhờ owner có quyền hợp lệ thực hiện; không tự thêm `bind`. |
| `--as` trả `Forbidden` | Người kiểm thử không có `impersonate` tương ứng | Không coi đó là quyền của subject; yêu cầu assessment được ủy quyền. |
| `can-i yes` nhưng apply bị reject | Admission policy hoặc ràng buộc schema, quota, state, khác authorization | Đọc Error/Events/admission reason, không mở RBAC vô cớ. |
| User có quyền cao hơn dự kiến | Binding khác, Group, ClusterRoleBinding, aggregated roles, authorizer khác | Thu thập audit và kiểm kê các nguồn cấp quyền. |
| Rules thay đổi dù RoleBinding không đổi | ClusterRole dùng chung bị sửa hoặc aggregation controller cập nhật | Kiểm tra revision và source-of-truth của ClusterRole. |
| Job/Pod vẫn bị API từ chối dù RoleBinding đã có | ServiceAccount token bị thiếu/khác, app dùng kubeconfig khác, metric/resource sai | Kiểm tra identity thực trong lỗi và nhu cầu gọi API. |

### 11.5. Đừng nhầm `get`, `list` và `watch`

Một số công cụ cần `list` để lấy snapshot ban đầu rồi `watch` để nhận sự kiện. Cấp chỉ `get` có thể khiến các lệnh đọc tên cụ thể thành công nhưng controller watch bị `Forbidden`. Ngược lại, không nên tự động cấp mọi verb chỉ vì một list lỗi.

Quy trình phù hợp:

1. Lấy request API chính xác từ logs/audit/errors.
2. Đối chiếu với rule đang có.
3. Xác định thao tác thật có cần verb đó không.
4. Nếu cần, thêm **đúng verb/resource/subresource** theo policy.
5. Kiểm thử trong một namespace canary trước khi tăng phạm vi.

### 11.6. Không dùng `cluster-admin` để debug một lỗi đọc Pod

Những thao tác rủi ro thường gặp:

~~~bash
# PHẢN VÍ DỤ — KHÔNG CHẠY:
kubectl create clusterrolebinding quick-fix \
  --clusterrole=cluster-admin \
  --serviceaccount=team-a:report-reader
~~~

Lệnh này trao đặc quyền toàn cluster cho một SA có thể đang chạy workload và có token trong Pod; mở rộng phạm vi sự cố từ quyền đọc Pod thành quyền quản trị hạ tầng. Nếu đã có RoleBinding namespaced đúng policy, chỉ cần sửa chính xác namespace/subject/rule bị thiếu.

## 12. Tình huống thực tế: một bộ policy dùng chung, nhiều nhóm độc lập

### 12.1. Nhóm platform cung cấp policy quan sát tiêu chuẩn

Platform định nghĩa `ClusterRole/team-observer` gồm các rule cần đọc Pod, Service, Deployment nhưng không có `secrets`, `pods/exec`, `create` hay `delete`. Các namespace ứng dụng chọn subject cụ thể và tạo RoleBinding qua GitOps.

Lợi ích:

- Policy được review một lần và có changelog.
- Tên role thống nhất giúp audit.
- Có thể thêm namespace mới mà không nhân bản tập rule.
- Không cần ClusterRoleBinding nếu ứng dụng chỉ quan sát namespace của mình.

Đánh đổi:

- Một thay đổi vào ClusterRole trung tâm ảnh hưởng tất cả namespace đã bind.
- Nếu nhóm A cần quyền đặc thù, thêm thẳng vào role chung có thể mở rộng quyền cho B/C không cần thiết.
- Nên có profile/version tách biệt hoặc một Role/ClusterRole bổ sung hẹp khi nhu cầu khác nhau.

### 12.2. Controller đa namespace cần truy cập hai namespace nhưng không toàn cluster

Một controller chạy trong namespace `operations` với SA `operations/reconciler` cần **đọc** Pod ở `team-a` và `team-b` nhưng không cần `team-c`. Một thiết kế có thể:

1. ClusterRole `namespace-pod-reader` chứa read-only namespaced rules.
2. RoleBinding trong `team-a` gắn SA `operations/reconciler` tới ClusterRole.
3. RoleBinding trong `team-b` gắn **cùng SA** tới ClusterRole.
4. Không có RoleBinding ở `team-c`, không dùng ClusterRoleBinding.

Điều này sử dụng khả năng **cross-namespace subject** có kiểm soát. Controller application logic cũng phải **chỉ list/watch namespaces A/B**, tránh liên tục gửi request cluster-wide và nhận `Forbidden`.

Nếu controller dùng `list pods --all-namespaces`, yêu cầu đó là request **cluster-wide**; hai RoleBinding namespace **không** tự cấp quyền cho một request list tất cả namespaces. Controller cần điều chỉnh client/API calls để list từng namespace riêng, hoặc phải có quyết định authorization cluster-wide độc lập, được thẩm định.

### 12.3. Team mới cần đọc thêm custom resource

Giả sử ứng dụng dùng CRD `widgets.example.io` trong namespace. ClusterRole quan sát cũ không tự có quyền xem loại resource mới, trừ khi policy có rule phù hợp hoặc aggregation thêm vào.

Một rule hẹp:

~~~yaml
# Trích đoạn trong ClusterRole do platform quản lý.
- apiGroups: ["example.io"]
  resources: ["widgets"]
  verbs: ["get", "list", "watch"]
~~~

Cần xác minh CRD `widgets` là **namespaced** hay **cluster-scoped**. Nếu nó cluster-scoped, RoleBinding trong namespace không cấp quyền truy cập nó từ rule này. Không sử dụng `apiGroups: ["*"]` vì CRD mới xuất hiện trong tương lai có thể mở rộng phạm vi không mong muốn.

### 12.4. GitOps triển khai cùng policy vào 40 namespaces

GitOps template có thể sinh RoleBinding giống nhau về `roleRef` nhưng khác `metadata.namespace` và `subjects[].namespace`. Tuy nhiên phải chú ý:

- Không gắn sai subject khi dùng template variables.
- Không lấy namespace từ kubeconfig context ngầm nếu manifest đã định rõ namespace.
- Không tự đặt `ClusterRoleBinding` khi chuỗi namespace rỗng.
- Không xóa ClusterRole chung do một Helm release thuộc namespace A quản lý khi uninstall A.
- Tách chủ sở hữu cluster-scoped ClusterRole khỏi các RoleBindings do nhóm ứng dụng quản lý.

Một pipeline tốt có kiểm tra YAML schema, server-side dry-run trong staging và kiểm chứng quyền sau apply bằng assessment được ủy quyền.

### 12.5. Cần thu hồi quyền trong một namespace

Nếu nhóm `team-b` không còn cần quyền của `report-reader`:

- Xác nhận các workloads/users còn dùng SA và RoleBinding tương ứng không.
- Xóa hoặc cập nhật **RoleBinding trong team-b** theo quy trình, không sửa ClusterRole shared chỉ để thu hồi một nơi.
- Ghi lại audit change và kiểm tra những RoleBinding/ClusterRoleBinding khác cấp cùng quyền cho subject không.
- Token/credential còn tồn tại cần có quy trình quản lý riêng nếu identity bị compromise; xóa một binding không tự làm token bị thu hồi trong mọi tình huống.

Đây là một lợi ích lớn của RoleBinding namespaced: có thể **thu hồi một grant ở một namespace** mà không phá policy chung ở các namespace khác.

## 13. Kiểm soát thay đổi và audit khi dùng chung ClusterRole

### 13.1. Quy trình thay đổi rules không phá nhiều namespace

Một thay đổi nhỏ trong ClusterRole shared, ví dụ thêm `watch secrets` hoặc `patch deployments`, có thể ảnh hưởng hàng chục workload. Trước khi thay policy:

1. Xác minh **ClusterRole nào** đang được RoleBindings/ClusterRoleBindings tham chiếu và ai sở hữu.
2. Đọc `rules` hiện tại từ cluster và GitOps source-of-truth; kiểm tra `aggregationRule` nếu có.
3. Lập danh sách **subjects, namespaces, groups** bị ảnh hưởng nếu rules thay đổi.
4. Kiểm tra thay đổi có tạo quyền truy cập Secret, exec, port-forward, token request, workload mutation hoặc cluster-level access hay không.
5. Xác minh có cần **tách role mới** thay vì mở rộng role dùng chung.
6. Dùng staging/namespace canary, dry-run, kiểm tra authorization bằng tài khoản/đánh giá được phê duyệt.
7. Triển khai theo cửa sổ thay đổi, theo dõi audit logs và các tác động ứng dụng.
8. Định nghĩa rollback cho rules, binding và identity, kể cả trường hợp đã lộ dữ liệu nhạy cảm (rollback YAML không thu hồi thông tin đã đọc).

**Lưu ý:** quyền RBAC có thể có hiệu lực khá nhanh sau khi object thay đổi, và quá trình đồng bộ caches/controllers là bất đồng bộ. Không xem RBAC change như một đợt rollout Pod có thể tự “đi dần” theo từng replica; policy impact cần được tính trên tất cả binding tham chiếu.

### 13.2. Phiên bản role và chuyển đổi namespace theo đợt

Đối với tổ chức có nhiều tenant, cách giảm rủi ro:

~~~text
Giai đoạn 1:
  ClusterRole team-observer-v1 -> RoleBinding ở A, B, C

Giai đoạn 2:
  ClusterRole team-observer-v2 (được security review)
  RoleBinding mới chỉ ở A -> v2
  Test namespace A, audit và ứng dụng xác nhận

Giai đoạn 3:
  Migrate B, rồi C theo owner approval
  Loại bỏ grant v1 không cần thiết sau kiểm chứng
~~~

**Cẩn trọng:** nếu tạo đồng thời RoleBinding tới `v1` và `v2` cho cùng subject, quyền là **hợp của hai role** trong giai đoạn chồng lắp. Một RoleBinding mới hạn chế hơn không thể “thu hồi” quyền rộng của binding cũ cho tới khi binding cũ được gỡ. Vì vậy thiết kế thứ tự cutover dựa trên **grant mới là mở rộng hay thu hẹp**, và có đánh giá thời gian tồn tại quyền chồng lắp.

### 13.3. Phân biệt source-of-truth và trạng thái quan sát

Khi quyền không như kỳ vọng, phải kiểm tra:

- Manifest GitOps/Helm đang khai báo `ClusterRole` và `RoleBinding` nào?
- API server đang lưu object nào, revision gì?
- Admission/GitOps/operator có liên tục reconcile và đảo thay đổi thủ công không?
- ClusterRole có `aggregationRule`/labels tạo rules ngoài dự kiến không?
- Subjects có đang nhận quyền từ Group/ClusterRoleBinding khác không?
- Audit logs cho thấy request thực là namespace nào/verb nào/subresource nào?

Không chỉ đọc một file manifest trong repository rồi kết luận quyền của cluster; quyền thực là **hợp của các binding và authorizers tại thời điểm request**.

### 13.4. Đánh giá rủi ro khi tự động hóa RBAC

Một chart Helm có thể vừa tạo `ClusterRole` cluster-scoped vừa tạo RoleBinding ở một namespace. Khi cài cùng chart ở nhiều namespace:

- Tên ClusterRole có thể bị trùng giữa releases.
- Uninstall ở một namespace có thể cố xóa tài nguyên cluster-scoped mà các release khác đang dùng.
- Rules bị thay trong đợt upgrade của một tenant có thể ảnh hưởng tenant khác.
- Một template sai có thể sinh `ClusterRoleBinding` thay vì `RoleBinding`.

Khuyến nghị quản trị: ClusterRole dùng chung nên được **platform team sở hữu/lifecycle rõ ràng**, không để nhiều chart ứng dụng tùy ý ghi cùng một ClusterRole cluster-scoped. App charts thường chỉ nên tạo RoleBinding được phê duyệt trong namespace của chúng.

## 14. Checklist thiết kế và vận hành an toàn

### Khi lựa chọn kiểu RBAC

- [ ] Đã xác định yêu cầu là **namespaced** hay **cluster-wide** bằng API resource thật.
- [ ] Chọn `ClusterRole + RoleBinding` khi cần **tái sử dụng tập rules** nhưng cấp quyền riêng từng namespace.
- [ ] Chỉ dùng `ClusterRoleBinding` nếu nhu cầu cluster-wide đã được xác nhận, security review và audit.
- [ ] Không nhầm ClusterRole tồn tại cluster-scoped với việc quyền đã được grant cho subject.
- [ ] Đã xác định owner của ClusterRole shared và từng namespace RoleBinding.
- [ ] Biết nếu sửa ClusterRole shared thì nhiều namespace đã bind sẽ bị ảnh hưởng.

### Khi viết manifest

- [ ] `RoleBinding.metadata.namespace` là namespace cần **cấp quyền**, không lấy theo namespace subject một cách vô thức.
- [ ] `roleRef.apiGroup` là `rbac.authorization.k8s.io`, `kind: ClusterRole` và `name` đúng.
- [ ] Với ServiceAccount, `subjects[].namespace` và `subjects[].name` đúng danh tính.
- [ ] Với User/Group, `apiGroup` và tên từ identity provider đúng.
- [ ] `apiGroups` chính xác: core `""`, `apps`, `batch` hoặc API group CRD thực.
- [ ] `resources` gồm cả subresource cần thiết như `pods/log` nếu hợp lệ; không cấp `pods/exec` theo mặc định.
- [ ] `verbs` là tập nhỏ cần thiết; không dùng `*` khi chưa có phê duyệt.
- [ ] Không thêm `secrets`, `serviceaccounts/token`, `bind`, `escalate` hay `impersonate` tùy tiện.
- [ ] Đã xét giới hạn `resourceNames`/field selectors khi rules yêu cầu.
- [ ] Không cố patch `roleRef` immutable; đã có kế hoạch chuyển binding an toàn.

### Khi kiểm thử

- [ ] Đã đọc ClusterRole thực và RoleBinding hiện hành từ đúng cluster/context.
- [ ] Đã kiểm tra cả **verb được phép** và **verb không được phép** theo policy mong muốn.
- [ ] Đã thử `namespace A` và `namespace B` để xác minh ranh giới thực.
- [ ] Nếu dùng `--as`, tester có quyền impersonate hợp lệ và đánh giá group/context chính xác.
- [ ] Không chia sẻ token ServiceAccount để kiểm thử nếu có cách đánh giá được ủy quyền.
- [ ] Khi kết quả `can-i` khác dự kiến, đã kiểm tra **các binding khác, groups, aggregation và authorizers**.
- [ ] Đã phân biệt lỗi authorization với lỗi authentication/admission.
- [ ] Không dùng RoleBinding để hy vọng cấp quyền `nodes`/`namespaces` cluster-scoped.

### Khi triển khai và duy trì

- [ ] Có change review, người phê duyệt và rollback cho thay đổi ClusterRole shared.
- [ ] Đã lập danh sách RoleBindings tham chiếu trước khi sửa role trung tâm.
- [ ] Có kiểm tra permission drift và audit request nhạy cảm.
- [ ] Đã kiểm soát GitOps/Helm/operator ownership cho role và binding.
- [ ] Khi namespace hoặc workload ngừng hoạt động, dọn **đúng RoleBinding** của nó.
- [ ] Không xóa ClusterRole dùng chung chỉ vì một namespace được giải thể.
- [ ] Không bind Group quá rộng hoặc ClusterRoleBinding quá quyền chỉ để khắc phục `Forbidden`.

## 15. Những nhầm lẫn thường gặp

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “ClusterRole lúc nào cũng cấp quyền toàn cluster.” | ClusterRole là bộ rules; **RoleBinding** chỉ cấp quyền namespaced tại namespace của nó. |
| “Muốn dùng ClusterRole bắt buộc tạo ClusterRoleBinding.” | RoleBinding có thể `roleRef.kind: ClusterRole`. |
| “RoleBinding không tham chiếu được ClusterRole.” | Đây là cơ chế tiêu chuẩn để reuse policy theo namespace. |
| “Namespace của ServiceAccount quyết định phạm vi quyền.” | **Namespace của RoleBinding** quyết định nơi grant; SA có thể nằm namespace khác. |
| “Một RoleBinding ở A cấp quyền ở tất cả namespace vì roleRef là ClusterRole.” | Không; chỉ cấp quyền namespaced ở A. |
| “RoleBinding có thể cấp `get nodes` nhờ ClusterRole có rule nodes.” | Không; Node là cluster-scoped. |
| “Không có RoleBinding nào trong A thì subject chắc chắn không có quyền A.” | Có thể có ClusterRoleBinding, Group grants hoặc authorizer khác. |
| “RoleBinding `view` sẽ phủ định quyền write từ binding khác.” | RBAC cấp quyền cộng dồn, không có deny trừ quyền. |
| “`get pods` cũng đủ để đọc logs/exec.” | `pods/log` và `pods/exec` là subresources có rule riêng. |
| “`get` bao hàm `list` và `watch`.” | Verbs độc lập, phải xét request API cụ thể. |
| “Bất kỳ YAML role nào có apiGroup trống đều áp cho Deployment.” | Deployment thuộc `apps`, không phải core group `""`. |
| “Một User trong subjects sẽ được Kubernetes tự tạo.” | User/Group đến từ authentication/identity provider, không phải tài nguyên User của RBAC. |
| “RoleBinding tạo được thì chắc chắn bind `cluster-admin` được.” | Kubernetes có kiểm tra chống privilege escalation và quyền `bind`. |
| “Có quyền `create rolebindings` nghĩa là có `impersonate`.” | Đây là quyền khác; impersonation phải được cấp riêng. |
| “`kubectl auth can-i --as` bị Forbidden nghĩa SA không có quyền.” | Có thể chính **tester** thiếu quyền impersonate. |
| “`roleRef` có thể sửa trực tiếp bằng `kubectl apply`.” | `roleRef` là immutable; cần quy trình recreate binding. |
| “`view` là bộ rules bất biến qua mọi Kubernetes version.” | Built-in roles có thể được cập nhật/aggregate, cần đọc rules thực. |
| “Thêm nhãn aggregate-to-view vô hại.” | Có thể làm mở rộng quyền `view` trong mọi namespace đã bind. |
| “Thay đổi ClusterRole chỉ ảnh hưởng namespace đang triển khai file.” | Mọi RoleBinding/ClusterRoleBinding tham chiếu role đó có thể bị ảnh hưởng. |
| “Read-only RBAC không thể lộ thông tin nhạy cảm.” | Logs, config và một số CRDs vẫn có thể chứa dữ liệu nhạy cảm. |
| “`can-i yes` nghĩa request chắc chắn được API server chấp nhận.” | Admission/validation và trạng thái tài nguyên còn có thể từ chối. |
| “Xóa RoleBinding trong B là xóa toàn bộ quyền của SA B.” | Subject có thể còn quyền qua binding/group khác. |

## 16. Câu hỏi tự kiểm tra

1. Vì sao `ClusterRole` có thể được dùng với cả `RoleBinding` và `ClusterRoleBinding`?
2. Nếu một ClusterRole có rule `list pods`, một RoleBinding ở namespace `team-a` cấp quyền đó ở đâu?
3. Nếu ClusterRole có `get nodes`, RoleBinding ở namespace `team-a` có cấp được quyền này không? Vì sao?
4. Hai namespace `team-a` và `team-b` muốn dùng cùng policy đọc Deployment. Cần bao nhiêu ClusterRole và bao nhiêu RoleBinding?
5. `RoleBinding.metadata.namespace` khác `subjects[].namespace` của ServiceAccount thế nào?
6. Một RoleBinding ở `team-b` tham chiếu ServiceAccount `team-a/bot`. Bot được cấp quyền ở namespace nào?
7. Khi nào có thể dùng Role namespaced thay vì ClusterRole dùng chung?
8. `get pods` và `get pods/log` có phải một quyền không?
9. Một API request muốn `list deployments.apps` cần API group và verb gì?
10. Vì sao RoleBinding ở A không cấp quyền `kubectl get pods -A` cho subject?
11. Nếu subject có hai RoleBinding, một read-only và một patch, kết quả quyền thực được tính thế nào?
12. Nếu cluster có ClusterRoleBinding cấp quyền cho Group mà subject thuộc về, namespace RoleBinding có đủ để giới hạn toàn bộ quyền của subject không?
13. Tại sao `kubectl auth can-i --as` có thể bị từ chối ngay cả khi ServiceAccount được impersonate thật sự có quyền xem Pod?
14. Có cần đưa token ServiceAccount cho người học chỉ để test RBAC không? Phương án nào an toàn hơn?
15. Nếu RoleBinding tồn tại nhưng tham chiếu `kind: Role` trong khi chỉ có ClusterRole, kết quả là gì?
16. Vì sao `roleRef` immutable làm việc đổi từ `view` sang `edit` cần quy trình change control?
17. Kubernetes kiểm soát việc tự cấp quyền cao hơn khi tạo Role/RoleBinding như thế nào? `bind` và `escalate` liên quan gì?
18. Vì sao cấp `pods/exec` hoặc `secrets` cho máy chỉ cần xem Pod là rủi ro?
19. Nếu ClusterRole shared có 40 RoleBinding và được thêm `list secrets`, phạm vi tác động là gì?
20. Role aggregation có thể làm quyền của `view` thay đổi thế nào dù RoleBinding không đổi?
21. Làm sao phân biệt lỗi `Forbidden` vì namespace sai với lỗi vì thiếu verb `list`?
22. Vì sao controller cần đọc namespace A/B không nên mặc định gửi request `list pods --all-namespaces`?
23. Với custom resource `widgets.example.io`, cần kiểm tra yếu tố nào trước khi thêm rules vào ClusterRole?
24. Vì sao kết quả `can-i yes` không chứng minh resource sẽ vượt qua Pod Security Admission?
25. Khi thu hồi quyền ở namespace B, tại sao nên xử lý RoleBinding ở B thay vì xóa ClusterRole dùng chung?

## 17. Tài liệu tham khảo và điều cần đối chiếu theo cluster

Các nguồn Kubernetes chính thức cung cấp semantics và hướng dẫn quản lý RBAC:

1. [Kubernetes — Using RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/): `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding`, subjects, verbs, scope, escalation và role aggregation.
2. [Kubernetes — Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/): authentication/authorization, authorizers và quyết định truy cập API.
3. [Kubernetes — Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/): `serviceAccountName`, token và hành vi automount.
4. [Kubernetes — Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/): identities của workload và vòng đời credential.
5. [Kubernetes — Role Based Access Control Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/): nguyên tắc quyền tối thiểu, escalation và hạn chế ClusterRoleBinding không cần thiết.
6. [Kubernetes — kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/): SelfSubjectAccessReview/SubjectAccessReview, verb/resource/subresource và impersonation theo quyền.
7. [Kubernetes — Pod Security Admission](https://kubernetes.io/docs/concepts/security/pod-security-admission/): phân biệt authorization với admission khi tạo Pod.
8. [Kubernetes — Audit](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/): quan sát danh tính, API verb, resource, namespace và quyết định request.

**Phạm vi phiên bản:** các API RBAC `rbac.authorization.k8s.io/v1` ổn định, nhưng rules của built-in `view`/`edit`/`admin`, role aggregation, API groups/CRDs, kubectl flags và tập authorizers/admission có thể khác nhau theo cluster. Vì vậy mọi mẫu ở đây phải được đối chiếu với **quyền thật, namespace và policy đang áp dụng** trước khi tạo RoleBinding. Bài lab chỉ nhằm chứng minh **tái sử dụng ClusterRole bằng RoleBinding namespaced**, không mở quyền cluster-wide hoặc thay security policy của tổ chức.

**Ghi nhớ:** `ClusterRole` là một **bộ quy tắc có thể tái sử dụng**, không tự quyết định phạm vi quyền. **RoleBinding nằm ở namespace nào thì chỉ cấp những quyền namespaced thích hợp trong namespace đó**, kể cả khi `roleRef` trỏ tới một ClusterRole cluster-scoped. Khi cần dùng cùng policy ở nhiều namespace, tạo **RoleBinding riêng theo namespace và subject**, kiểm chứng từng `verb/resource/namespace` và giữ nguyên tắc quyền tối thiểu. Không đổi sang ClusterRoleBinding chỉ để chữa `Forbidden`; hãy tìm đúng identity, namespace, rule, binding và các nguồn quyền cộng dồn trước khi thay RBAC.
