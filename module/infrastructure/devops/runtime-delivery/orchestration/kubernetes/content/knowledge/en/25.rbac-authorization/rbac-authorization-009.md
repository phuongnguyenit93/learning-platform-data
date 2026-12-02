# Quyền impersonate, bind, escalate và đường dẫn leo thang đặc quyền

## Mục tiêu bài học

Trong module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, người học nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

Bài học thuộc chương **Phân quyền RBAC**, tập trung vào ba quyền nhạy cảm thường bị bỏ qua khi đánh giá cluster:

- **`impersonate`**: gửi Kubernetes API request dưới danh tính của một user/group/ServiceAccount hoặc thuộc tính danh tính được cho phép giả lập.
- **`bind`**: được phép tham chiếu một Role/ClusterRole trong binding ngay cả khi người thao tác không sở hữu mọi quyền của role đó, **khi đồng thời có quyền tạo/cập nhật binding tương ứng**.
- **`escalate`**: được phép tạo/cập nhật một Role/ClusterRole chứa quyền cao hơn các quyền hiện có của chính người thao tác, **khi đồng thời có quyền tạo/cập nhật role tương ứng**.

Từ ba quyền này, chúng ta mở rộng sang các **đường leo thang gián tiếp**: quyền tạo Pod bằng ServiceAccount đặc quyền, đọc Secret hoặc cấp TokenRequest, sửa workload/controller có danh tính mạnh, tác động admission, ClusterRole aggregation và API subresources nhạy cảm.

Sau bài học, bạn có thể:

1. Phân biệt **authentication**, **impersonation**, **authorization** và **RBAC privilege-escalation checks** trong API server.
2. Đọc chính xác `Role`, `ClusterRole`, `RoleBinding`, `ClusterRoleBinding`, `subjects`, `roleRef`, `verbs` và `resourceNames`.
3. Giải thích vì sao có `create rolebindings` **chưa chắc** tạo được binding tới `cluster-admin`, và khi nào `bind` thay đổi kết quả.
4. Giải thích vì sao có `update clusterroles` **chưa chắc** thêm được mọi quyền vào một ClusterRole, và khi nào `escalate` thay đổi kết quả.
5. Nhận diện tác động của `impersonate users/groups/serviceaccounts` và vấn đề quyền truy cập được **chuyển qua danh tính**.
6. Phân tích các đường leo thang **không cần** sở hữu trực tiếp các verb `bind`, `escalate` hoặc `impersonate`.
7. Tạo chính sách least-privilege cho ServiceAccount lab, dùng `kubectl auth can-i` và reviewer impersonation **chỉ khi được phép** để xác minh quyền được cấp/từ chối.
8. Thực hiện review quyền RBAC, audit và incident response mà **không tự cấp đặc quyền** hoặc mở khóa đường tấn công mới.

> **Quy tắc an toàn:** Tất cả manifest **có thể apply** trong lab chỉ cấp `get/list` với tài nguyên `pods` của namespace riêng. Các biểu mẫu `impersonate`/`bind`/`escalate` khác được dán nhãn **phân tích, không apply**. Không tạo binding tới `cluster-admin`, không tự cấp `system:masters`, không phát hành ServiceAccount token của tài khoản có đặc quyền, không thao tác role/namespace production. Những kiểm tra `--as` chỉ thực hiện bởi tài khoản reviewer **đã được cho phép impersonate đối tượng cụ thể**.

## 1. Bối cảnh: vì sao ba verb này nguy hiểm?

Hầu hết người mới học RBAC tập trung vào các verb quen thuộc: `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`. Nhưng một số verb kiểm soát **khả năng được dùng danh tính hoặc cấp quyền cho đối tượng khác**, chứ không chỉ sửa một resource thông thường.

Ví dụ một người chỉ có quyền xem Pod thường không thể xem Secret:

```text
User analyst
  get/list pods trong namespace analytics  → có thể được phép
  get secrets trong namespace analytics    → không được phép
```

Nếu người đó có thể **impersonate** một danh tính được phép đọc Secret, hoặc **bind** một role có quyền đọc Secret vào chính họ, hoặc **escalate** Role hiện tại rồi gán được nó, giới hạn ban đầu có thể bị vượt qua.

Kubernetes API server có các cơ chế kiểm tra **privilege escalation trực tiếp** với Role và RoleBinding; nhưng một **đường leo thang gián tiếp** qua quyền điều khiển Pod/ServiceAccount/Secret vẫn có thể xảy ra nếu tổ chức cấp quá rộng.

### 1.1. Không nhầm ba khái niệm

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| Authentication | Yêu cầu API thuộc principal nào? | User `developer@example.invalid` hoặc KSA `build/runner` |
| Impersonation | Người gọi **được phép thay danh tính** nào trong yêu cầu này? | Reviewer được giả lập một KSA của namespace lab |
| Authorization | Principal cuối cùng có quyền thực hiện hành động nào? | Được `get pods`, không được `get secrets` |
| Privilege-escalation checks | Việc tạo/sửa role/binding có cấp quyền vượt quá quyền người thao tác hay không? | Tạo Role chứa `delete namespaces` bị từ chối khi không đủ quyền |
| Admission/validation | Object hoặc thao tác có qua các policy admission và kiểm tra API khác không? | Policy có thể từ chối Pod dùng SA đặc quyền |

Authentication và authorization là hai pha riêng. `impersonate` thay đổi **ngữ cảnh danh tính** mà yêu cầu sau đó được đánh giá. `bind` và `escalate` làm thay đổi **khả năng quản trị RBAC**, chứ không phải token của principal.

### 1.2. Sơ đồ một API request thông thường

```mermaid
flowchart TD
    Client["kubectl / Pod / controller"]
    AuthN["Authentication\nxác định caller"]
    Imp{"Có yêu cầu impersonation?"}
    CheckImp["Kiểm tra quyền impersonate\ntrên danh tính/thuộc tính yêu cầu"]
    Effective["Effective user/group identity"]
    AuthZ["Authorization: RBAC và\ncác authorizers được cấu hình"]
    Admit["Admission / object validation\nvà RBAC escalation checks liên quan"]
    Store["API object thay đổi hoặc\nresponse được trả về"]
    Deny["Forbidden / deny"]
    Client --> AuthN --> Imp
    Imp -->|"Có"| CheckImp
    CheckImp -->|"Được phép"| Effective
    CheckImp -->|"Từ chối"| Deny
    Imp -->|"Không"| Effective
    Effective --> AuthZ
    AuthZ -->|"Được phép"| Admit
    AuthZ -->|"Từ chối"| Deny
    Admit -->|"Hợp lệ"| Store
    Admit -->|"Không hợp lệ"| Deny
```

Sơ đồ giúp phân biệt các lớp, **không phải đặc tả chính xác mọi thứ tự nội bộ** của từng admission plugin/authorizer. Một thao tác được RBAC cho phép vẫn có thể bị kiểm tra leo thang, validation, admission webhook hoặc policy khác từ chối.

### 1.3. RBAC là tập các quyền cho phép cộng gộp

Trong RBAC chuẩn:

- Rule cho phép một tổ hợp `apiGroups/resources/verbs` và đôi khi `resourceNames`.
- Nhiều RoleBinding/ClusterRoleBinding có thể cùng cho một subject quyền; **allow rules cộng gộp**.
- Không có `deny` rule ưu tiên trong RBAC chuẩn.
- Tài khoản có thể còn được xét bởi các authorizers khác mà cluster sử dụng; **RBAC review không tự mô tả mọi chính sách ngoài RBAC**.

Do đó khi đánh giá quyền hiệu lực, phải rà **mọi binding**, không chỉ binding có tên gợi ý “read-only”. Một RoleBinding vô hại không bù trừ được ClusterRoleBinding quá rộng.

## 2. Ôn lại các đối tượng RBAC trước khi nói về leo thang

### 2.1. Role và ClusterRole

`Role` được định nghĩa **trong một namespace**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-reader
  namespace: app
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

`ClusterRole` là object **cluster-scoped**:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: limited-observer
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
```

ClusterRole có thể chứa quyền với resource namespaced, cluster-scoped hoặc non-resource URLs theo API/schema. **Tên ClusterRole không mặc nhiên cấp quyền toàn cluster** — phạm vi áp dụng còn phụ thuộc loại binding.

### 2.2. RoleBinding và ClusterRoleBinding

`RoleBinding` là object namespaced:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-viewer
  namespace: app
subjects:
  - kind: ServiceAccount
    name: app-viewer
    namespace: app
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-reader
```

Một RoleBinding có thể tham chiếu Role **cùng namespace** hoặc một ClusterRole, nhưng quyền của binding ấy chỉ áp trong **namespace của RoleBinding** với resource namespaced. Nếu tham chiếu `cluster-admin` qua RoleBinding, **không** tự cấp quyền cluster-scoped để xóa node/namespaces/ClusterRoleBinding.

`ClusterRoleBinding` là object cluster-scoped và tham chiếu **ClusterRole**:

```yaml
# MINH HỌA CẤU TRÚC; không apply khi chưa có quyền và phê duyệt.
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: global-limited-observer
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: monitoring
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: limited-observer
```

ClusterRoleBinding cấp các quyền của ClusterRole trong phạm vi chúng áp dụng **trên toàn cluster**, cho nên cần quản trị chặt hơn rất nhiều.

### 2.3. `roleRef` bất biến

Với RoleBinding/ClusterRoleBinding, `roleRef` là trường **immutable**. Muốn trỏ binding sang role khác thường phải xóa và tạo lại binding theo quy trình. Tuy vậy `subjects` có thể được cập nhật khi người thao tác có quyền phù hợp và vượt qua kiểm tra authorization/privilege-escalation liên quan.

Điều đó có nghĩa review chỉ `roleRef` mà bỏ qua **ai đang ở trong `subjects`** là chưa đủ.

### 2.4. Verbs, subresources và apiGroups

```text
get pods                  → đọc Pod object
get pods/log              → đọc log Pod
create pods/exec          → thiết lập phiên exec tới container, theo API verb
create pods/portforward   → port-forward, theo API verb
create serviceaccounts/token → yêu cầu phát token cho một ServiceAccount
```

Quyền trên `pods` **không tự đồng nghĩa** quyền trên tất cả subresources như `pods/exec` hoặc `pods/log`. Khi audit role có wildcard `resources: ["*"]`, cần tính cả subresources nhạy cảm.

**Đừng giả định quyền `get pods` cho phép `kubectl exec`.** Và ngược lại, quyền điều khiển Pod hoặc controller tạo Pod có thể nguy hiểm ngay cả khi không được cấp verb `impersonate`.

### 2.5. `resourceNames` giới hạn phạm vi của một số verb

Ví dụ:

```yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
```

Giới hạn này hữu ích với tài nguyên có tên cố định. Nhưng:

- `create` thông thường không thể được giới hạn bằng `resourceNames` theo cách tương tự vì tên có thể chưa biết tại thời điểm authorization.
- Với `list/watch` đi cùng `resourceNames`, client cần field selector phù hợp theo tên để authorization thành công trong những trường hợp hỗ trợ.
- Quyền `get secrets` dù chỉ cho một Secret vẫn có thể cho đọc credential nhạy cảm — phải xét **nội dung Secret** chứ không chỉ số lượng.

`resourceNames` cũng là công cụ thường gặp để giới hạn **role cụ thể** mà verb `bind`/`escalate` nhắm tới, nhưng cần kiểm tra phạm vi Role/ClusterRole và quyền tạo/sửa object liên quan.

## 3. Quyền `impersonate`: đổi danh tính hiệu lực của API request

### 3.1. Ý nghĩa

Kubernetes API hỗ trợ cơ chế impersonation để một caller đã được cho phép có thể gửi request **như một identity khác**. `kubectl --as` là giao diện quen thuộc cho việc này.

Ví dụ khái niệm:

```text
Caller ban đầu: security-reviewer
Requested identity: system:serviceaccount:rbac-lab:pod-reader
API server: kiểm tra reviewer được impersonate identity ấy không
Nếu được:
  Request RBAC tiếp theo được đánh giá với danh tính giả lập
Nếu không:
  Request bị Forbidden trước khi kết luận quyền của identity đích
```

Việc impersonate có thể giúp reviewer xác minh least privilege mà không lấy token/secret của ServiceAccount. Nhưng nếu cho phép impersonate **danh tính đặc quyền**, caller có thể gửi API requests dưới danh tính đó; đây là khả năng rất nhạy cảm.

### 3.2. Các mục tiêu impersonation

Theo khả năng hỗ trợ của Kubernetes và policy:

| Resource/attribute | Ý nghĩa bảo mật | Ví dụ cần tránh cấp rộng |
| --- | --- | --- |
| `users` | Cho phép mạo danh một username | Mạo danh user quản trị |
| `groups` | Cho phép tự nhận membership của group được phép | Nhóm quản trị đặc quyền như `system:masters` |
| `serviceaccounts` | Cho phép mạo danh KSA cụ thể | Một KSA gắn ClusterRoleBinding quyền cao |
| `userextras/...` | Cho phép khai báo thuộc tính bổ sung của user trong impersonation request | Nhận thêm scopes/attributes mà authorizer tin cậy |
| `uids` | Cho phép khai báo UID người dùng khi endpoint/version hỗ trợ | Kết hợp UID/trust không được kiểm soát |

Đối với `userextras` và `uids`, cú pháp subresource/authorization và khả năng của client thay đổi theo API/version; **không tự tạo quyền wildcard chỉ vì chưa rõ trường hợp sử dụng**.

### 3.3. Header impersonation và các bước kiểm tra

Các client có thể gửi thông tin impersonation qua HTTP headers như `Impersonate-User`, `Impersonate-Group` và thuộc tính bổ sung; `kubectl` cung cấp các flags như `--as` và `--as-group`.

**Mỗi thành phần danh tính mà caller muốn impersonate phải được phép theo chính sách tương ứng.** Có quyền impersonate một username **không tự** cho phép giả thêm arbitrary groups hoặc extras. Group membership và các attribute cần được đánh giá rõ.

Ví dụ truy vấn reviewer **chỉ khi đã được phê duyệt**:

```bash
# Reviewer cần có quyền impersonate KSA lab tương ứng.
kubectl auth can-i get pods \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader
```

Nếu caller không được phép impersonate ServiceAccount, request có thể trả **Forbidden**; không có quyền “được hỏi thử mọi identity” chỉ nhờ `kubectl auth can-i`.

### 3.4. Cảnh báo về giả lập group đặc quyền

Giả sử một Role/ClusterRole cho phép `impersonate groups` không giới hạn. Một caller có thể đưa group có quyền rất cao vào identity của request, dẫn tới vượt khỏi quyền ban đầu. **Không có lý do chính đáng để cấp wildcard group impersonation cho developer hoặc CI workload thường.**

Trường hợp reviewer thực sự cần impersonate để kiểm chứng RBAC:

- Dùng một tài khoản/nhóm audit riêng, có ticket và thời hạn.
- Giới hạn **ServiceAccount hoặc user được phép** bằng exact `resourceNames`/scope thích hợp.
- Không mặc định thêm quyền impersonate groups/extras nếu không cần.
- Bật audit đối với impersonation và yêu cầu có lý do truy cập.
- Không dùng `--as-group` với nhóm có quyền quản trị trong lab.

### 3.5. `impersonate` khác việc lấy token của ServiceAccount

Một ServiceAccount có thể bị giả lập theo nhiều đường **khác nhau**:

1. Caller có quyền API `impersonate` tương ứng.
2. Caller có thể đọc một **token/credential** hợp lệ của ServiceAccount (qua rò rỉ, Secret hoặc runtime).
3. Caller có thể yêu cầu **TokenRequest** cho ServiceAccount nếu được cấp quyền subresource tương ứng.
4. Caller có thể **tạo/sửa một Pod** chạy dưới ServiceAccount có quyền và thực thi mã trong Pod ấy nếu không có admission/ownership controls thích hợp.

Chỉ đường thứ nhất cần verb `impersonate` trực tiếp. Ba đường còn lại có thể tạo khả năng tương đương về **quyền hành động**, dù RBAC audit không hề thấy role chứa `impersonate`.

## 4. Quyền `bind`: tham chiếu role vượt quá quyền hiện có

### 4.1. API server chặn một kiểu tự nâng quyền phổ biến

Một user có:

```text
create rolebindings trong namespace app
không có get secrets
không có quyền cluster-admin
```

Người ấy **không mặc nhiên** có thể tạo RoleBinding tham chiếu một role có quyền mạnh hơn chính mình. Kubernetes có kiểm tra privilege escalation cho RoleBinding/ClusterRoleBinding để ngăn việc “tự cấp bất kỳ role nào” chỉ nhờ quyền tạo binding.

Khái quát, khi **tạo/cập nhật binding**:

- Caller cần quyền API **`create`/`update` đối với binding** theo phạm vi.
- Caller phải **đã sở hữu toàn bộ các quyền** được chứa trong role được tham chiếu theo phạm vi liên quan, **hoặc** có quyền `bind` trên Role/ClusterRole tương ứng.

**Không phải cứ có `bind` là tự động có `create rolebindings`.** Đây là hai kiểm tra khác nhau, cần đồng thời đáp ứng cho thao tác tạo binding.

### 4.2. Sơ đồ quyết định

```mermaid
flowchart TD
    A["Yêu cầu tạo / cập nhật RoleBinding"]
    B{"Có create/update RoleBinding\nđúng namespace?"}
    X["Forbidden"]
    C{"Có đủ quyền chứa trong role\nđược tham chiếu theo phạm vi?"}
    D{"Có bind trên Role/ClusterRole\nđược tham chiếu?"}
    E["Qua kiểm tra RBAC binding escalation\ncòn kiểm tra admission/validation"]
    A --> B
    B -->|"Không"| X
    B -->|"Có"| C
    C -->|"Có"| E
    C -->|"Không"| D
    D -->|"Có"| E
    D -->|"Không"| X
```

Trong triển khai thật, API server đánh giá đúng roleRef, namespace/binding scope, caller và admission chain; sơ đồ chỉ nhằm làm rõ hai nhóm điều kiện.

### 4.3. Giới hạn một role được bind có thể vẫn nguy hiểm

Một quyền `bind` được thu hẹp chỉ cho phép tham chiếu role tên `storage-admin` có vẻ “ít nguy hiểm” hơn wildcard. Nhưng nếu role ấy có quyền sửa PVC/PV, Secret hoặc workload identity, mọi binding mới trỏ vào nó vẫn có thể gây rủi ro lớn.

Review cần hỏi:

1. Đó là Role hay ClusterRole?
2. Rule bên trong role có những verbs/resources nào?
3. RoleBinding hay ClusterRoleBinding sẽ cấp phạm vi tới đâu?
4. Caller có quyền thêm **subject nào** vào binding?
5. Role đích có thể được sửa sau này bởi ai?
6. Có ClusterRole aggregation làm thay đổi quyền của role đích không?

**Giới hạn `bind` bằng `resourceNames` không bảo đảm an toàn nếu role được tham chiếu có quyền quá rộng hoặc thay đổi bất ngờ.**

### 4.4. RoleBinding đến ClusterRole không bằng ClusterRoleBinding

Giả sử một ClusterRole chứa `get/list pods` và `get nodes`. Được tham chiếu bởi:

- **RoleBinding** namespace `team-a`: cấp các quyền áp dụng cho **resource namespaced trong team-a**; không cấp quyền cluster-wide `get nodes` chỉ nhờ RoleBinding.
- **ClusterRoleBinding**: cấp các quyền của ClusterRole trong toàn cluster, gồm những tài nguyên cluster-scoped tương ứng.

Vì vậy khi review `bind` cần xét **đúng kind và scope** của binding. Không kết luận từ `roleRef.name` đơn thuần.

### 4.5. `roleRef` immutable không loại bỏ rủi ro update `subjects`

Một RoleBinding trỏ tới role quyền cao nhưng chỉ có một subject được kiểm soát có thể bị khai thác nếu một caller có khả năng **thêm subject vào binding** và vượt qua các kiểm tra liên quan. Đừng chỉ kiểm soát quyền `create`, hãy review `update`, `patch` và `delete` trên RoleBinding/ClusterRoleBinding.

## 5. Quyền `escalate`: tạo hoặc sửa role chứa quyền cao hơn

### 5.1. Kiểm tra privilege escalation khi chỉnh rule

Một user được phép:

```text
create roles
update roles
```

không vì thế mà tự thêm mọi quyền như `delete namespaces` hay `get secrets` vào Role. Kubernetes có kiểm tra: khi tạo/cập nhật Role/ClusterRole, người thao tác thường phải **đã có mọi quyền** đưa vào rules ở phạm vi thích hợp, **hoặc** có verb `escalate` trên loại role tương ứng.

Nghĩa là:

- `create roles`/`update roles`: cho phép quản lý resource Role theo RBAC authorization.
- `escalate roles`: cho phép vượt cơ chế **“không tạo role cao hơn quyền của mình”** khi quản lý Role, trong phạm vi được cấp.
- `create clusterroles`/`update clusterroles` cùng `escalate clusterroles`: tương tự với ClusterRole, ảnh hưởng cluster rộng hơn.

**`escalate` không tự động trao mọi quyền vào identity của caller.** Muốn sử dụng role mới để thực hiện hành động, còn cần có binding thích hợp hoặc một cơ chế khác cấp các quyền đó.

### 5.2. Ví dụ logic

```text
Caller có:
  get/list pods trong namespace lab
  create/update roles trong namespace lab
Caller muốn tạo Role:
  get/list secrets trong namespace lab

Nếu caller không có get/list secrets và không có escalate phù hợp:
  API server có thể từ chối do privilege escalation check.

Nếu caller có escalate roles:
  Được phép vượt qua check này khi tạo/sửa Role theo quyền.
  Nhưng caller chưa có quyền secrets chỉ vì Role tồn tại.
  Cần RoleBinding/quan hệ cấp quyền tương ứng để dùng được quyền ấy.
```

Kubernetes còn có validation/admission/authorization ngoài kiểm tra này. Không suy rằng có `escalate` là có thể vượt mọi kiểm soát API.

### 5.3. Vì sao `escalate` cộng `bind` là tổ hợp đáng báo động?

Một principal có quyền:

- Tạo/sửa Role với rules rất rộng qua `escalate`.
- Tạo RoleBinding và tham chiếu role đó qua `bind` hoặc các quyền vốn có.
- Tự thêm identity của mình vào subjects.

thì có khả năng tạo đường cấp đặc quyền vượt xa phạm vi ban đầu, nếu không bị các controls khác ngăn.

**Audit phải nhìn tổ hợp quyền**, không chỉ phát hiện riêng từ khóa `escalate`. `bind` có thể nguy hiểm ngay cả khi không có `escalate` nếu role đích vốn đã đặc quyền; `escalate` có thể nguy hiểm khi đã có sẵn binding tới role mà người đó chỉnh được.

### 5.4. Role và ClusterRole khác nhau về phạm vi leo thang

Khi `escalate` đối với Role trong một namespace, rủi ro chủ yếu nằm ở các actions **namespaced tại đó** nếu có binding tương ứng. Với ClusterRole, đặc biệt nếu đã có ClusterRoleBinding tham chiếu, thay đổi rules có thể ảnh hưởng **nhiều subject trên toàn cluster**.

Vì vậy quyền `update/patch clusterroles`, `escalate clusterroles` và `bind clusterroles` cần có owner/approver/audit nghiêm ngặt hơn.

### 5.5. Aggregated ClusterRoles có thể làm thay đổi quyền gián tiếp

Kubernetes có **ClusterRole aggregation**: một ClusterRole có `aggregationRule` có thể tự tổng hợp rules từ các ClusterRole mang labels phù hợp. Các role mặc định như `admin`, `edit`, `view` có cơ chế aggregation mở rộng theo API resources được cài.

Ví dụ **chỉ để giải thích cấu trúc**, không apply:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: example-aggregator
aggregationRule:
  clusterRoleSelectors:
    - matchLabels:
        example.invalid/aggregate-to-team: "true"
rules: []
```

Nếu người có quyền quản trị một ClusterRole/labels góp vào aggregate role và bypass được các checks theo môi trường, quyền của role tổng hợp có thể thay đổi **sau đó**. Đây là lý do review:

- Ai có quyền tạo/sửa ClusterRole và labels?
- Ai có quyền sửa `aggregationRule`?
- Aggregated role đang được bind cho những subjects nào?
- Có thay đổi CRD/extension làm xuất hiện rules mới?

**Không tự nhận có thể bypass mọi privilege-escalation check chỉ nhờ gắn label.** Hành vi thực còn chịu RBAC checks, role ownership và aggregation controller. Nhưng coi ClusterRole chỉ là static YAML là thiếu một đường thay đổi quyền.

## 6. So sánh ba verb đặc biệt

| Verb | Đối tượng bị tác động | Kết quả chính | Quyền bổ sung thường cần để biến thành hành động |
| --- | --- | --- | --- |
| `impersonate` | Users, groups, serviceaccounts, extras/UID trong khả năng hỗ trợ | Gửi request với danh tính khác | Principal bị giả lập phải có quyền đối với action mong muốn |
| `bind` | Role/ClusterRole được tham chiếu bởi binding | Vượt kiểm tra sở hữu tất cả quyền của role khi bind | `create/update` RoleBinding/ClusterRoleBinding tương ứng |
| `escalate` | Role/ClusterRole rules | Vượt kiểm tra không tạo role mạnh hơn quyền bản thân | `create/update` Role/ClusterRole; binding khác nếu muốn sử dụng quyền |

### 6.1. Chúng không phải “cùng một đường tắt”

`impersonate` không sửa role hay binding. `bind` không tự đổi rules của role. `escalate` không tự gán role cho người thao tác.

Nhưng cả ba ảnh hưởng **ranh giới quyền**. Khi một tài khoản có tổ hợp các quyền này cùng quyền CRUD trên RBAC resources, mức độ rủi ro thay đổi đáng kể.

### 6.2. Nguy cơ đặc quyền không cần cả ba verb

Một trong các lỗi review phổ biến nhất là:

> “Role không có `impersonate`, `bind` hay `escalate`, vậy chắc chắn không thể leo thang.”

Kết luận đó **không đúng**. Phải xem các quyền gián tiếp như `create pods`, `update deployments`, `get secrets`, `create serviceaccounts/token` và quyền cấu hình các controller có đặc quyền.

## 7. Đường leo thang gián tiếp: có quyền workload là có thể sử dụng danh tính workload

### 7.1. Quyền tạo Pod với ServiceAccount đang có đặc quyền

Giả sử namespace `payments` có ServiceAccount `payment-reconciler` được bind tới một role nhạy cảm, hoặc được liên kết với cloud workload identity có quyền truy cập một dịch vụ cloud.

Một user có quyền **tạo Pod** trong namespace nhưng không có quyền `impersonate` trực tiếp có thể có khả năng tạo Pod chạy dưới `serviceAccountName: payment-reconciler`. Nếu không có admission guardrail và quyền triển khai được kiểm soát đúng, code trong Pod ấy có thể sử dụng **identity runtime** của ServiceAccount.

Mô hình rủi ro:

```mermaid
flowchart TD
    A["Actor có quyền create pods\ntrong namespace"]
    B["Pod mới có\nserviceAccountName đặc quyền"]
    C["Token/identity được cấp\ncho Pod theo chính sách"]
    D["Code chạy trong Pod\nthực hiện API requests"]
    E["RBAC Kubernetes / Cloud IAM\ncho phép theo identity của KSA"]
    G["Admission, namespace ownership,\nPod Security, IAM trust"]
    A --> B --> C --> D --> E
    G -. "giới hạn hoặc chặn đường này" .-> B
```

**Không cần `impersonate` verb** để trở thành code chạy dưới một KSA nếu có quyền triển khai workload sử dụng KSA ấy. Điều này **không** có nghĩa mọi cluster chắc chắn bị khai thác: admission policies, Kubernetes RBAC, Pod Security, external token injection, môi trường mạng và workload controls có thể giới hạn.

Biện pháp:

- Hạn chế `create/patch/update pods` và các PodTemplate controller như Deployment, DaemonSet, Job, CronJob.
- Tách namespace theo **trust boundary**, không gom workloads với quyền cloud khác nhau vào một namespace mở cho mọi developer.
- Dùng admission policy để kiểm soát KSA nào được workload nào sử dụng khi threat model yêu cầu.
- Đừng bind cloud IAM hoặc Kubernetes RBAC quyền cao vào KSA `default` được dùng phổ biến.
- Bảo vệ quyền cập nhật podTemplate/image của workload đang dùng KSA đặc quyền.

### 7.2. Quyền sửa Deployment có thể nguy hiểm hơn chỉ đọc Pod

Một actor không được phép tạo Pod trực tiếp nhưng được `patch deployments` có thể thay đổi image, command, env, initContainers hoặc Pod template của Deployment đã chạy với một ServiceAccount mạnh.

Vì vậy review không chỉ:

```text
create pods
```

mà còn:

```text
create/update/patch deployments
create/update/patch statefulsets
create/update/patch daemonsets
create/update/patch jobs
create/update/patch cronjobs
create/update/patch replicasets
```

và các **custom controllers/CRDs** có thể tạo Pod hoặc thực hiện hành động thay người dùng.

Một operator quyền cao đọc một CRD do người dùng sửa có thể trở thành **confused deputy** nếu CRD cho phép yêu cầu operator thực hiện thao tác vượt quyền. Tính nguy hiểm phụ thuộc logic controller, không tự suy ra mọi CRD là đường leo thang.

### 7.3. Quyền `pods/exec`, `pods/attach` và ephemeral containers

Nếu có quyền khởi tạo phiên exec/attach hoặc sửa `pods/ephemeralcontainers` trên Pod đặc quyền, người thao tác có thể tác động runtime/container và đọc dữ liệu được gắn vào Pod tùy quyền process.

Các subresources cần rà soát riêng:

| API resource/subresource | Rủi ro điển hình |
| --- | --- |
| `pods/exec` | Chạy lệnh trong container đã có ServiceAccount token/credentials |
| `pods/attach` | Tương tác với process/terminal của container |
| `pods/portforward` | Truy cập một dịch vụ nội bộ qua tunnel API trong giới hạn cơ chế |
| `pods/ephemeralcontainers` | Thêm debug container, có thể tiếp cận runtime/namespace theo policy |
| `pods/log` | Log có thể chứa thông tin nhạy cảm nếu ứng dụng ghi sai |
| `pods` với `create/update/patch` | Tạo/sửa workload dùng một identity khác hoặc thực thi code |

**Không cấp wildcard verbs/resources** cho đội chỉ cần quan sát logs hoặc hỗ trợ vận hành. Nếu cần `pods/log`, hãy cấp rõ `get` trên subresource đó và rà thông tin có thể xuất hiện trong log.

### 7.4. Quyền đọc Secret có thể tương đương quyền của workload

`get/list/watch secrets` rất nhạy cảm vì Secret có thể chứa:

- Database passwords và API keys.
- Registry credentials.
- Cloud credential tĩnh còn sót.
- TLS private key.
- Token/credentials của các hệ thống nội bộ.
- Một số token ServiceAccount kiểu cũ trong hệ thống chưa di trú.

Ngay cả khi user không có `impersonate`, đọc một credential hợp lệ có thể cho phép họ truy cập hệ thống khác dưới danh tính được credential ấy đại diện.

**Không giả định mỗi Kubernetes Secret chỉ chứa dữ liệu “vô hại” hoặc chỉ vì values là base64 thì đã an toàn.** Base64 encoding không phải encryption. Hạn chế truy cập Secret, dùng encryption at rest, audit, rotate và external secret management phù hợp.

### 7.5. Quyền tạo `serviceaccounts/token`

Kubernetes có **TokenRequest subresource**:

```text
apiGroup: ""
resource: serviceaccounts/token
verb: create
```

Quyền này có thể cho phép yêu cầu cấp ServiceAccount token theo các điều kiện API, audience và binding tương ứng. Nếu cấp rộng, một caller có thể lấy credential dùng để authenticate như ServiceAccount mà họ không nên được đại diện.

Khi review một Role:

```yaml
# CHỈ MINH HỌA VỊ TRÍ RULE NHẠY CẢM; KHÔNG APPLY.
rules:
  - apiGroups: [""]
    resources: ["serviceaccounts/token"]
    verbs: ["create"]
```

Đừng mặc định đây là quyền “phụ trợ vô hại” vì không thấy verb `impersonate`. Hạn chế subresource, ServiceAccount mục tiêu và caller khi thiết kế; ràng buộc `resourceNames` có thể hỗ trợ với trường hợp request có tên, nhưng **phải kiểm chứng API/authorization thực tế** và không coi đó là bảo vệ duy nhất.

### 7.6. Pod privileged, hostPath và node-level escalation

Một Pod được tạo với quyền truy cập **host filesystem**, privileged container, host namespaces hoặc node credentials có thể gây rủi ro vượt khỏi namespace Kubernetes nếu admission/security policy cho phép.

Các lớp phòng thủ quan trọng:

- Pod Security Admission (`restricted`/`baseline` theo yêu cầu ứng dụng).
- Chính sách admission bổ sung đối với hostPath, hostNetwork, privileged và capabilities.
- Tách node pools, runtime hardening, sandboxing khi phù hợp.
- Không cấp quyền Pod create/update rộng trong namespace chạy DaemonSet hệ thống.
- Bảo vệ node identity/metadata server và kubelet credentials.

**RBAC `create pods` không tự cấp host-admin trong mọi cluster.** Đường leo thang phụ thuộc Pod spec được admission chấp nhận, node/runtime và các controls đang bật. Nhưng đây là lý do không thể xem quyền tạo Pod như một quyền ít rủi ro.

### 7.7. Những API khác cần đưa vào threat model

Tùy môi trường, các quyền sau cũng cần review nghiêm túc:

- `nodes/proxy` và một số node API subresources.
- `certificatesigningrequests` cùng quyền approval/signing liên quan.
- Webhook configurations, admission policies và APIService/CRD/controller configuration.
- `validatingwebhookconfigurations`, `mutatingwebhookconfigurations` và quyền sửa endpoint/tin cậy của chúng.
- Quyền tạo/sửa ServiceAccount, RoleBinding và các resource mà operator/controller đặc quyền theo dõi.
- Quyền sửa storage/network resources có thể tiếp cận dữ liệu/traffic ngoài namespace.
- Quyền đọc hoặc thay đổi backup/restore, Secrets, external IAM trust.

Không phải mọi quyền này tự động bằng `cluster-admin`; cần xét **API surface, controller behavior, admission, identity, network, owner và failure mode** của từng cluster.

## 8. Bản đồ rủi ro: từ quyền được cấp đến quyền có thể đạt tới

### 8.1. Ba lớp phân tích

```text
Lớp 1 — Quyền trực tiếp:
  Principal được get/list/create/update/patch/delete gì?
  Có impersonate/bind/escalate không?

Lớp 2 — Quyền thông qua đối tượng bị điều khiển:
  Principal có tạo/sửa Pod dùng KSA khác?
  Có truy cập token/Secret hoặc pods/exec?
  Có sửa controller/CRD khiến principal mạnh hành động?

Lớp 3 — Quyền ngoài Kubernetes:
  Pod/KSA được liên kết cloud IAM role nào?
  Node metadata/instance profile có thể tiếp cận không?
  Credential hoặc dữ liệu nào có thể bị đọc/exfiltrate?
```

Đây là mô hình **defensive review**: mục tiêu là tìm nơi cần thắt quyền và kiểm chứng guardrail, **không thực hiện leo thang quyền trên cluster thật**.

### 8.2. Bảng đường dẫn và biện pháp phòng thủ

| Quyền hoặc khả năng ban đầu | Điểm có thể tạo leo thang | Phòng thủ cần ưu tiên |
| --- | --- | --- |
| `impersonate users/groups/serviceaccounts` | Request được xét như subject có quyền cao | Exact scope, không wildcard, audit impersonation |
| `create rolebindings` + `bind` | Gán một role mạnh cho subject tùy ý | Giới hạn role được bind, binding write rights, admission |
| `update clusterroles` + `escalate` | Mở rộng rules của role có bindings rộng | Hạn chế ClusterRole edits, audit role diff/aggregation |
| `create pods` | Pod chạy dưới KSA mạnh, token/identity runtime | Namespace ownership, SA-use admission, Pod Security |
| `patch deployments/jobs` | Đổi PodTemplate/command của workload đặc quyền | Deployment ownership, GitOps policy, review images |
| `create serviceaccounts/token` | Nhận token cho KSA không nên được dùng | Giới hạn TokenRequest quyền, audit, TTL/audience |
| `get/list/watch secrets` | Đọc dữ liệu nhạy cảm hoặc credential | Least privilege, Secret hygiene, encryption, rotation |
| `create pods/exec` | Thực thi lệnh trong Pod mang identity/credential | Separate debug role, just-in-time, audit sessions |
| `update admission webhooks` | Thay cơ chế chấp thuận/từ chối API operations | Chỉ platform/security, protected CI/IaC, audit |
| `update ClusterRole aggregation` | Thay quyền của aggregated role/bindings | Review labels/selectors và resulting policy |
| `update controller-specific CRDs` | Điều khiển operator chạy với quyền lớn | Controller authorization, API validation, tenancy design |
| Node-level API/host workloads | Tiếp cận node identity hoặc host filesystem | Pod Security, node isolation, kubelet API controls |

**Không có một cột “Có bind/escalate/impersonate?” đủ để đánh giá hết nguy cơ.** Quyền tương đương có thể được đạt gián tiếp qua runtime.

### 8.3. Đường dẫn trực tiếp với RBAC object

```mermaid
flowchart LR
    Caller["Caller permissions"]
    Imp["impersonate\nmột principal mạnh"]
    Bind["bind role mạnh\nqua binding được phép"]
    Esc["escalate sửa role rules\nkết hợp binding"]
    Effective["Quyền hành động cao hơn"]
    Caller --> Imp --> Effective
    Caller --> Bind --> Effective
    Caller --> Esc --> Effective
```

Ba mũi tên là **mô hình điều kiện có thể dẫn tới rủi ro**, không khẳng định một verb tự động hoàn thành mọi bước. Điều kiện quyền bổ sung, admission và principal đích vẫn phải được xét.

### 8.4. Đường dẫn gián tiếp qua workload

```mermaid
flowchart LR
    Caller["Caller có quyền\ncreate/patch workloads"]
    Pod["Pod dưới KSA\nđặc quyền"]
    Token["Token/identity runtime\nđược phép cấp"]
    API["Kubernetes API\nhoặc Cloud API"]
    Guard["RBAC + Pod Security\nSA-use admission\ncloud IAM + NetworkPolicy"]
    Caller --> Pod --> Token --> API
    Guard -. "giới hạn đường đi" .-> Pod
```

Kubernetes RBAC có thể ngăn caller **trực tiếp** đọc Secret, nhưng không bảo đảm caller không thể điều khiển **một Pod vốn được cấp quyền đọc Secret**. Do đó identity boundary của namespace và quyền quản lý Pod rất quan trọng.

## 9. Review ba verb đặc biệt trong Role/ClusterRole

### 9.1. Những rule cần được đưa vào review ưu tiên

Đoạn YAML dưới đây là **minh họa những pattern rủi ro**, **không dùng để apply**:

```yaml
# ANTI-PATTERN: minh họa cú pháp quyền nhạy cảm, không tạo role này.
rules:
  - apiGroups: [""]
    resources: ["users", "groups", "serviceaccounts"]
    verbs: ["impersonate"]
  - apiGroups: ["rbac.authorization.k8s.io"]
    resources: ["roles", "clusterroles"]
    verbs: ["escalate"]
  - apiGroups: ["rbac.authorization.k8s.io"]
    resources: ["roles", "clusterroles"]
    verbs: ["bind"]
```

Một policy có các verb trên **không tự biến user thành admin ngay lập tức**; đây là các năng lực mở đường, cần kết hợp với identity/role targets và quyền CRUD. Nhưng nếu cấp rộng với wildcard `resourceNames` không giới hạn, rủi ro rất lớn.

### 9.2. Kiểm tra tất cả phần tử `rules`

Không chỉ grep một chuỗi verb:

- `verbs: ["*"]` bao gồm các verbs liên quan của resource đó.
- `resources: ["*"]` có thể bao gồm nhiều resources/subresources; kết quả thật theo API semantics.
- Một ClusterRole được gắn label aggregation có thể **không chứa rule ấy trong file gốc** nhưng xuất hiện trong quyền tổng hợp.
- Một binding có thể trỏ sang role khác sau khi được xóa/tạo lại; `roleRef` immutable không cấm delete/recreate.
- Một subject có thể nhận quyền từ **nhiều bindings**.
- Group membership/identity provider mapping có thể khiến user nhận quyền không thấy qua binding mang đúng username.

### 9.3. `kubectl auth can-i` hữu ích nhưng không thay policy review

Trên context hiện tại:

```bash
kubectl config current-context
kubectl auth can-i --list -n YOUR_NAMESPACE
kubectl auth can-i get pods -n YOUR_NAMESPACE
kubectl auth can-i get secrets -n YOUR_NAMESPACE
```

Kết quả dựa vào identity/authorizers hiện tại. Có thể không thể liệt kê đầy đủ permissions khi có webhook authorizers/giới hạn API; **đừng coi `--list` là chứng nhận tuyệt đối của một môi trường phức tạp**.

Một số phép tự kiểm tra nhạy cảm **không thực thi quyền**:

```bash
kubectl auth can-i impersonate serviceaccounts \
  --resource-name=pod-reader -n YOUR_NAMESPACE

kubectl auth can-i bind roles \
  --resource-name=pod-reader -n YOUR_NAMESPACE

kubectl auth can-i escalate roles \
  --resource-name=pod-reader -n YOUR_NAMESPACE

kubectl auth can-i create rolebindings -n YOUR_NAMESPACE
kubectl auth can-i update roles -n YOUR_NAMESPACE
```

`can-i` là một **authorization query** — nó không tạo binding, không sửa role và không tự impersonate identity đích. Tuy nhiên nếu bạn đang dùng một context quản trị, các lệnh có thể trả `yes`; điều đó **không** nói rằng KSA ứng dụng cũng được phép.

### 9.4. Scope khi kiểm tra `bind`/`escalate`

Đừng nhầm:

```text
bind roles           trong một namespace
bind clusterroles    trên tên ClusterRole được tham chiếu
escalate roles       trong một namespace
escalate clusterroles ở cấp cluster
```

Việc match thực phụ thuộc loại resource, `resourceNames` và scope. RoleBinding có thể tham chiếu ClusterRole; vì vậy check `bind clusterroles` có thể quan trọng ngay cả khi binding nằm trong namespace. Không kết luận chỉ từ kết quả `can-i bind roles`.

### 9.5. Có quyền `get/list` RoleBindings cũng có ý nghĩa

Một reviewer chỉ đọc nên xem:

```bash
kubectl get roles,rolebindings -n YOUR_NAMESPACE
kubectl describe rolebinding ROLEBINDING_NAME -n YOUR_NAMESPACE
kubectl describe role ROLE_NAME -n YOUR_NAMESPACE
```

Nếu có quyền phạm vi cluster:

```bash
kubectl get clusterroles
kubectl get clusterrolebindings
kubectl describe clusterrole CLUSTERROLE_NAME
kubectl describe clusterrolebinding CLUSTERROLEBINDING_NAME
```

**Chỉ đọc những đối tượng bạn được phép quản trị.** Không yêu cầu cluster-admin chỉ để thu thập thông tin cho bài học; team platform có thể xuất inventory đã được phê duyệt.

### 9.6. Xem quyền bị cấp gián tiếp qua Group

Một user có thể nằm trong:

```text
team-developers
system:authenticated
nhóm từ OIDC identity provider
```

Các RoleBinding/ClusterRoleBinding có `subjects.kind: Group` có thể cấp quyền cho mọi thành viên. Một review chỉ tìm username trong `subjects` sẽ thiếu các binding theo nhóm.

Đặc biệt thận trọng với:

- `system:authenticated`: phạm vi rất rộng đối với các principal đã authenticate.
- `system:serviceaccounts`: group của ServiceAccounts rộng.
- `system:serviceaccounts:<namespace>`: tất cả KSA trong namespace ấy.
- Nhóm quản trị có quyền cluster-wide.

Không tạo RoleBinding cho `system:authenticated` hoặc tất cả ServiceAccounts chỉ vì muốn “sửa Forbidden” cho một ứng dụng.

## 10. Lab least privilege: Role và RoleBinding không có quyền leo thang

Lab này **không khai thác**, **không cấp `impersonate/bind/escalate`**, không tạo Secret, không deploy Pod đặc quyền và không chỉnh RBAC của namespace khác.

Mục tiêu là tạo một ServiceAccount chỉ có quyền xem Pod trong namespace riêng, sau đó dùng **SelfSubjectAccessReview/`kubectl auth can-i`** và, **nếu reviewer đã có quyền impersonate KSA lab**, kiểm chứng những quyền đáng lẽ bị từ chối.

### 10.1. Preflight

Cần:

- Một cluster **lab được phép**.
- Quyền tạo namespace hoặc namespace riêng được cấp, cùng quyền tạo ServiceAccount, Role, RoleBinding trong đó.
- Không có các ClusterRoleBinding/group policy khác cấp thêm quyền ngoài dự kiến cho KSA lab, hoặc chấp nhận rằng kết quả test phụ thuộc các bindings khác và phải điều tra.
- Một tài khoản reviewer **có quyền impersonate đúng KSA lab**, nếu muốn làm bài test `--as`. Nếu không có, dừng riêng phần `--as`; **không xin impersonate wildcard hoặc tự cấp quyền**.

Kiểm tra:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get namespace rbac-escalation-lab
```

**Chỉ khi namespace chưa tồn tại và bạn được phép tạo riêng**:

```bash
kubectl create namespace rbac-escalation-lab
```

Nếu tên đã thuộc người khác, chọn tên riêng khác và sửa đồng bộ trong **mọi** manifest/lệnh. Đừng đặt lab trong namespace chạy KSA hoặc ClusterRoleBinding production.

### 10.2. Tạo ServiceAccount không tự gắn API token vào Pod

Tạo file `rbac-lab-sa.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-reader
  namespace: rbac-escalation-lab
  labels:
    app.kubernetes.io/name: rbac-lab
automountServiceAccountToken: false
```

ServiceAccount có `automountServiceAccountToken: false` để một Pod dùng nó **không tự mang API token** theo mặc định. Điều này không thay RBAC rules của KSA, và không ngăn một projected token khai báo tường minh nếu Pod/cluster cho phép.

Áp:

```bash
kubectl apply --dry-run=server -f rbac-lab-sa.yaml
kubectl apply -f rbac-lab-sa.yaml
kubectl get serviceaccount pod-reader -n rbac-escalation-lab -o yaml
```

KSA này chưa được bind thêm Role trong lab.

### 10.3. Tạo Role tối thiểu

Tạo file `rbac-lab-role.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: rbac-escalation-lab
rules:
  - apiGroups: [""]
    resources:
      - pods
    verbs:
      - get
      - list
```

Role này **không** có:

- Quyền xem Secret/ConfigMap.
- Quyền tạo/sửa Pod, Deployment hoặc RoleBinding.
- Quyền đọc Pod logs hay exec.
- Quyền `impersonate`/`bind`/`escalate`.
- Quyền cluster-scoped.

Đây là sự cố ý để kiểm tra least privilege.

```bash
kubectl apply --dry-run=server -f rbac-lab-role.yaml
kubectl apply -f rbac-lab-role.yaml
kubectl describe role read-pods-only -n rbac-escalation-lab
```

### 10.4. Bind Role cho đúng KSA

Tạo file `rbac-lab-binding.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-read-pods
  namespace: rbac-escalation-lab
subjects:
  - kind: ServiceAccount
    name: pod-reader
    namespace: rbac-escalation-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-pods-only
```

Vì Role chỉ chứa `get/list pods`, người thao tác cần:

1. Quyền tạo RoleBinding trong namespace.
2. Đã sở hữu các quyền tương ứng của Role được tham chiếu, **hoặc** có quyền `bind` cụ thể theo kiểm tra API server.

Nếu `kubectl apply` trả Forbidden do thiếu quyền role/binding, đó có thể là một **guardrail đúng**. Không tự cấp `bind` hoặc `cluster-admin` để “vượt bài lab”; nhờ admin tạo binding qua quy trình được phép, hoặc chỉ học phần phân tích.

Áp:

```bash
kubectl apply --dry-run=server -f rbac-lab-binding.yaml
kubectl apply -f rbac-lab-binding.yaml
kubectl describe rolebinding bind-read-pods -n rbac-escalation-lab
```

### 10.5. Truy vết đúng subject và roleRef

```bash
kubectl get role read-pods-only -n rbac-escalation-lab -o yaml
kubectl get rolebinding bind-read-pods -n rbac-escalation-lab -o yaml
kubectl get serviceaccount pod-reader -n rbac-escalation-lab -o yaml
```

Hãy đọc lại:

```text
RoleBinding.metadata.namespace = rbac-escalation-lab
RoleBinding.subjects[0]       = ServiceAccount pod-reader
RoleBinding.roleRef.name      = read-pods-only
Role.rules                    = get/list pods
```

Không chỉ xem `kubectl get rolebindings` vì cột `ROLE` cho biết **tên** role được tham chiếu, chưa nói rules của role có nguy hiểm hay không.

### 10.6. Kiểm tra reviewer có được impersonate KSA lab không

Chỉ nếu bạn là **reviewer được platform ủy quyền**:

```bash
kubectl auth can-i impersonate serviceaccounts \
  --resource-name=pod-reader \
  -n rbac-escalation-lab
```

**Nếu kết quả là `no` hoặc Forbidden, bỏ qua bước 10.7.** Đây là một ranh giới an ninh đúng; không cấp quyền impersonate để “làm cho demo chạy”. Có thể nhờ reviewer đã có quyền thực hiện phần test, hoặc đối chiếu rules bằng cách chỉ đọc manifest.

Kết quả `yes` với principal reviewer là thông tin rất nhạy cảm: reviewer có thể gửi API request dưới identity của KSA đích. Đảm bảo hành động được ghi audit, phù hợp ticket/phạm vi và KSA chỉ tồn tại trong lab.

### 10.7. Kiểm chứng quyền của KSA qua `--as` — chỉ cho reviewer đã được phép

Lệnh sau **không đọc token của KSA**; nó yêu cầu API server thực hiện kiểm tra impersonation rồi đánh giá authorization của identity đích.

**Positive tests**:

```bash
# Chỉ chạy nếu bước 10.6 cho phép reviewer impersonate KSA này.
kubectl auth can-i get pods \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i list pods \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader
```

Kỳ vọng `yes` nếu RoleBinding đã được áp đúng, không có policy khác can thiệp. **Nếu `Forbidden` do không được impersonate**, không thể đọc nó thành “KSA không được xem Pod”; đó là **quyền của reviewer** bị chặn trước.

**Negative tests**:

```bash
# Các lệnh chỉ hỏi authorization, KHÔNG thực hiện hành động.
kubectl auth can-i get secrets \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i create pods \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i create rolebindings \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i escalate roles \
  -n rbac-escalation-lab \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i bind roles \
  -n rbac-escalation-lab \
  --resource-name=read-pods-only \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader

kubectl auth can-i impersonate serviceaccounts \
  -n rbac-escalation-lab \
  --resource-name=pod-reader \
  --as=system:serviceaccount:rbac-escalation-lab:pod-reader
```

Kỳ vọng `no` cho các quyền **không** được cấp bởi manifest lab. Nếu một phép kiểm trả `yes`, **đừng lập tức kết luận lab sai**; có thể có rolebinding/clusterrolebinding khác hoặc authorizer khác cho KSA đó. Cần phân tích effective permissions và cluster baseline. Lab chỉ tạo một binding mới, không xóa các quyền được platform cấp trước.

**Hai điểm quan trọng về `can-i`:**

1. `can-i bind roles` kiểm tra **verb `bind` trực tiếp**, không trả lời toàn bộ câu hỏi “nếu tôi tạo một RoleBinding tới một role mà tôi đã sở hữu mọi quyền thì API có cho phép không?”. Hai điều kiện đó khác nhau.
2. `can-i escalate roles` kiểm tra verb trực tiếp, không thực hiện `create/update Role`; một user có thể tạo Role **không vượt quyền** mà không cần `escalate`.

### 10.8. Bài tập không cần impersonation

Nếu không có reviewer được phép dùng `--as`, vẫn có thể học an toàn:

1. Đọc `rbac-lab-role.yaml` và chỉ ra duy nhất `get/list pods`.
2. Đọc `rbac-lab-binding.yaml` và xác định subject đã được cấp Role.
3. Dùng `kubectl auth can-i` **không có `--as`** để hiểu quyền của **tài khoản hiện tại**, không nhầm với KSA:

```bash
kubectl auth can-i get pods -n rbac-escalation-lab
kubectl auth can-i get secrets -n rbac-escalation-lab
kubectl auth can-i create rolebindings -n rbac-escalation-lab
```

4. Đối chiếu ba loại identity: người đang chạy `kubectl`, KSA `pod-reader` và user/group có trong RoleBinding.
5. Ghi rõ **chưa thực hiện** kiểm thử impersonated identity vì chưa có quyền. Không tự bổ sung binding để vượt giới hạn này.

### 10.9. Một RoleBinding không cần sinh token để có hiệu lực

KSA `pod-reader` nhận quyền theo binding ngay khi các rule có hiệu lực đối với request được authenticate như KSA ấy. Lab không cần tạo:

```yaml
# KHÔNG tạo Secret token kiểu cũ để “test RBAC”.
type: kubernetes.io/service-account-token
```

Token dài hạn/Secret chứa token làm tăng bề mặt rủi ro. Reviewer impersonation có thể kiểm tra quyền mà **không cần cầm JWT** của KSA. Khi một ứng dụng thực sự cần Kubernetes API, ưu tiên projected ServiceAccount token có audience/TTL phù hợp và dùng RBAC tối thiểu.

### 10.10. Dọn tài nguyên lab theo đúng chủ sở hữu

```bash
# Chỉ xóa ba resource do lab tạo trong namespace riêng.
kubectl delete -f rbac-lab-binding.yaml
kubectl delete -f rbac-lab-role.yaml
kubectl delete -f rbac-lab-sa.yaml

# Chỉ xóa namespace nếu chính bạn đã tạo, không có tài nguyên khác.
kubectl delete namespace rbac-escalation-lab
```

Không xóa ClusterRole/ClusterRoleBinding hoặc các role hệ thống để “dọn sạch RBAC”. Nếu không đủ quyền xóa, làm theo quy trình của owner; không xin quyền `cluster-admin` cho cleanup.

### 10.11. Điều lab đã/chưa chứng minh

| Quan sát | Có thể kết luận | Không được suy ra |
| --- | --- | --- |
| Role chứa `get/list pods` | Role này có phạm vi quyền nhỏ | KSA không nhận quyền nào khác từ binding khác |
| RoleBinding chỉ một ServiceAccount | Một KSA được cấp Role qua binding | KSA không thể bị dùng bởi actor có quyền tạo Pod |
| `--as` positive test trả `yes` | API server công nhận KSA có quyền được hỏi | Đã thực thi request hoặc Pod/Secret runtime an toàn |
| Negative test trả `no` | KSA không được cho phép hành động ấy trong điều kiện hiện tại | Không tồn tại mọi đường leo thang gián tiếp |
| Reviewer bị `Forbidden` khi `--as` | Caller không được impersonate identity theo yêu cầu | KSA không có quyền thực hiện action được hỏi |
| KSA `automountServiceAccountToken: false` | Token API không auto-mount mặc định | Không có cách nào xin projected token khi principal có quyền |

## 11. Tình huống thực tế: đọc rủi ro trước khi sửa YAML

### 11.1. Developer có quyền tạo RoleBinding nhưng không bind role cao

**Bối cảnh:** team cần gán Role đọc Pod cho ServiceAccount test. Người dùng có `create rolebindings` và `get/list pods`, nhưng không có `get secrets`.

**Diễn giải:** API server có thể cho tạo binding tới một role mà người ấy đã sở hữu tất cả quyền tương ứng; binding tới role chứa quyền `get secrets` sẽ phải vượt privilege-escalation checks và có thể bị từ chối nếu không có `bind`.

**Hành động đúng:** Giữ Role nhỏ, cung cấp workflow phê duyệt cho binding nhạy cảm; **không thêm `bind: "*"`** để giảm ticket.

### 11.2. Engineer được `update roles` nhưng không sửa được role để đọc Secret

**Bối cảnh:** một Role ban đầu chỉ có `get pods`, engineer muốn thêm `get secrets` dù bản thân không có quyền.

**Diễn giải:** Quyền `update roles` chỉ cho phép yêu cầu sửa Role; khi vượt quyền sở hữu, API server có thể từ chối theo escalation check.

**Hành động đúng:** Xác minh liệu quyền Secret có thật sự cần; nếu có, security/owner xét phạm vi, resource names và cơ chế secret manager. Không cấp `escalate` cho engineer chỉ để thêm bất kỳ rules nào.

### 11.3. CI/CD có quyền tạo Deployment trong namespace production

**Bối cảnh:** CI account không có `impersonate`, `bind`, `escalate` nhưng được patch một Deployment đang dùng KSA liên kết cloud IAM mạnh.

**Nguy cơ:** Thay PodTemplate/image/command có thể đưa code khác chạy dưới workload identity đó.

**Biện pháp:** Kiểm soát pipeline, review image digest/signed artifacts, hạn chế ai có quyền sửa PodTemplate, admission kiểm soát KSA/namespace, cloud IAM tối thiểu và audit deployment changes.

**Bài học:** Không có ba verb đặc biệt **không chứng minh CI account không thể tác động quyền cloud**.

### 11.4. ServiceAccount `default` được bind role quyền cao

**Bối cảnh:** nhiều Pod tự sử dụng KSA `default` trong namespace, một team gắn role rộng cho KSA ấy để một job chạy nhanh.

**Nguy cơ:** Các workload khác có thể dùng cùng KSA, hoặc actor có quyền tạo Pod có thể chạy dưới identity đó.

**Biện pháp:** Tạo KSA riêng cho job cần quyền, bỏ binding rộng khỏi `default`, xác minh workload thực, admission/namespace ownership và chính sách token auto-mount.

### 11.5. Debug role chứa `pods/exec` ở mọi namespace

**Bối cảnh:** hỗ trợ vận hành cần đọc logs, nhưng được cấp wildcard `create pods/exec` trong toàn cluster.

**Nguy cơ:** Khả năng exec vào Pod đặc quyền có thể cho tiếp cận token, env credentials, mounted volumes và hệ thống ngoài cluster tùy runtime.

**Biện pháp:** Tách `pods/log` read-only khỏi `pods/exec`, cấp quyền debug just-in-time và theo namespace/workload được duyệt, ghi audit phiên truy cập.

### 11.6. ServiceAccount có quyền `create serviceaccounts/token`

**Bối cảnh:** một controller được quyền mint token cho các KSA không do nó sở hữu.

**Nguy cơ:** Có thể nhận credential của một identity khác nếu API/token request được cho phép; quyền này không yêu cầu verb `impersonate`.

**Biện pháp:** Giới hạn caller, target KSA, audience/TTL và dùng cơ chế controller/platform được phê duyệt; audit TokenRequest. Không cấp quyền này cho cronjob thông thường chỉ vì “cần Kubernetes API”.

### 11.7. User được cập nhật ClusterRole có aggregation labels

**Bối cảnh:** các ClusterRoles được chọn bởi aggregationRule của một role tổng hợp mà nhiều teams đã bind.

**Nguy cơ:** Một thay đổi rules/labels/selectors (nếu hợp lệ và được phép) có thể lan quyền sang aggregated role, ảnh hưởng nhiều subjects.

**Biện pháp:** Review **effective aggregated rules**, kiểm soát quyền sửa ClusterRole/aggregation, kiểm tra RBAC privilege-escalation prevention và audit diff. Không coi `rules: []` trong manifest aggregator là bằng chứng quyền hiệu lực rỗng.

### 11.8. RoleBinding namespace trỏ `cluster-admin`

**Bối cảnh:** reviewer thấy RoleBinding trong namespace `sandbox` tham chiếu ClusterRole `cluster-admin`.

**Diễn giải:** Đây là quyền **rất rộng trong phạm vi resource namespaced của sandbox**, nhưng **không giống ClusterRoleBinding cluster-admin toàn cluster**. Nó vẫn có thể cho đọc Secrets, sửa workload, tạo Pod hoặc các hoạt động nhạy cảm trong namespace.

**Biện pháp:** Không coi nó là vô hại chỉ vì không cấp quyền cluster-scoped; thay bằng Role/ClusterRole quyền tối thiểu và rà những Pod/ServiceAccounts đã có quyền trong namespace.

### 11.9. ClusterRoleBinding trỏ tới nhóm quá rộng

**Bối cảnh:** một ClusterRoleBinding cấp quyền nhạy cảm cho `system:authenticated` hoặc group lớn.

**Nguy cơ:** Số principal nhận quyền có thể lớn hơn dự kiến, kể cả identities service accounts hoặc users mới.

**Biện pháp:** Xác minh group membership thực, giới hạn subject theo nhu cầu, theo dõi identities mới và rollback bằng IaC review.

### 11.10. Pod có cloud workload identity mạnh

**Bối cảnh:** KSA `orders/exporter` được cloud IAM tin cậy để ghi vào object storage. Một actor có quyền tạo Pod trong namespace ấy.

**Nguy cơ:** Actor có thể tạo code chạy dưới KSA và gọi cloud API bằng quyền của workload; Kubernetes RBAC `get secrets` có thể không liên quan.

**Biện pháp:** Cloud IAM exact issuer/subject/action/resource, kiểm soát namespace deploy rights, admission cho KSA use, metadata isolation, network egress và cloud audit.

### 11.11. Ứng dụng có quyền sửa custom resource của một operator đặc quyền

**Bối cảnh:** operator theo dõi CRD và thực hiện tạo namespace, Secret hoặc infrastructure khi có CR được ghi.

**Nguy cơ:** Nếu CRD API cho phép chỉ định mục tiêu tùy ý và operator không enforce tenancy, một caller có quyền sửa CR có thể khiến **operator làm việc vượt phạm vi của caller**.

**Biện pháp:** Controller kiểm tra authorization/ownership, validate spec, giới hạn service account của operator, phân quyền CRD theo namespace/tenant và dùng admission/OPA/Kyverno/ValidatingAdmissionPolicy nếu phù hợp.

### 11.12. Người vận hành nhìn thấy `Forbidden: attempt to grant extra privileges`

**Bối cảnh:** Apply Role/RoleBinding được API server từ chối dù đã có `create/update`.

**Diễn giải:** Có thể đang bị **RBAC privilege escalation protection**, đây là tín hiệu phòng thủ cần được hiểu, không phải lỗi mạng hoặc “API server bug” mặc định.

**Hành động đúng:** Đọc error details, xem role rules, effective permissions, binding reference, người phê duyệt. Sửa thiết kế để chỉ cấp quyền thực cần thay vì xin `escalate`/`bind` rộng.

## 12. Troubleshooting `Forbidden` theo đúng lớp

### 12.1. Quy trình phân tích

```mermaid
flowchart TD
    A["kubectl apply / API request bị Forbidden"]
    B{"Đúng kubeconfig context,\nprincipal và namespace?"}
    C["Kiểm tra context, user, serviceaccount\nvà resource name"]
    D{"Có quyền create/update\nresource đang thao tác?"}
    E["kubectl auth can-i cho đúng verb/resource/scope"]
    F{"Tạo/sửa Role với\nrules vượt quyền hiện có?"}
    G["RBAC escalation check:\ncaller có mọi quyền hoặc escalate?"]
    H{"Tạo/sửa binding tới role\nvượt quyền caller?"}
    I["Binding check:\ncaller có mọi quyền hoặc bind?"]
    J["Xem admission/validation,\naggregated rules và audit"]
    A --> B
    B -->|"Không"| C
    B -->|"Có"| D
    D -->|"Không"| E
    D -->|"Có"| F
    F -->|"Có"| G --> J
    F -->|"Không"| H
    H -->|"Có"| I --> J
    H -->|"Không"| J
```

**Không phải mọi `Forbidden` đều do thiếu `escalate`**. Đôi khi resource bị deny bởi RBAC bình thường, admission webhook, scope sai, group mapping hoặc policy khác.

### 12.2. Thiếu `create rolebindings`

Một lỗi có thể biểu thị:

```text
User cannot create resource "rolebindings"
in API group "rbac.authorization.k8s.io"
in namespace "app"
```

Kiểm tra:

```bash
kubectl auth can-i create rolebindings -n app
```

Nếu `no`, thêm `bind` cũng **không tự** cấp `create rolebindings`. Cần phân công một subject được phép quản lý RoleBinding hoặc workflow phê duyệt.

### 12.3. Tạo binding bị chặn dù có `create rolebindings`

Biểu hiện có thể có cụm:

```text
attempting to grant RBAC permissions not currently held
```

Kiểm tra:

1. `roleRef.kind/name`: tham chiếu Role hay ClusterRole?
2. Role đó chứa rules gì?
3. Caller có mọi quyền đó **ở phạm vi tương ứng** chưa?
4. Caller có `bind` trên đúng role target không?
5. Binding có đúng namespace/scope không?

Không dùng `kubectl create clusterrolebinding ... cluster-admin` làm phép thử, vì đó là thay đổi đặc quyền, không phải truy vấn chẩn đoán.

### 12.4. Sửa Role bị chặn do rules vượt quyền

Ví dụ role được thêm:

```yaml
# ĐOẠN MINH HỌA rule mới cần review, không apply.
rules:
  - apiGroups: [""]
    resources: ["secrets"]
    verbs: ["get", "list"]
```

Nếu caller không có những quyền ấy và không có `escalate` phù hợp, create/update có thể bị từ chối. **Đừng giải quyết bằng cách cấp `escalate` trên mọi roles/clusterroles**. Hãy thu nhỏ phạm vi, dùng owner có quyền theo quy trình hoặc yêu cầu review chính sách.

### 12.5. `kubectl auth can-i --as` trả Forbidden

Hai tình huống cần tách:

**A. Reviewer không có quyền impersonate:** API server từ chối **chính yêu cầu giả lập danh tính**, không trả về câu trả lời yes/no về quyền của KSA đích.

**B. Reviewer được impersonate:** Hệ thống trả `yes`/`no` cho action được hỏi theo identity đích, nhưng những authorizers hoặc admission policies khác vẫn có thể tác động tới request thực.

Trước khi test, kiểm tra reviewer đã được phép impersonate exact KSA. Không thêm `--as-group` hay impersonate group admin cho “đủ quyền”.

### 12.6. `get pods` thành công nhưng `get pods/log` thất bại

Đây có thể là quyền subresource khác nhau:

```bash
kubectl auth can-i get pods -n YOUR_NAMESPACE
kubectl auth can-i get pods/log -n YOUR_NAMESPACE
```

Đừng mở `resources: ["*"]` để sửa một lệnh đọc log. Cân nhắc cấp riêng `get pods/log` nếu người thao tác thực sự cần log và data classification cho phép.

### 12.7. KSA có `get pods` nhưng Pod không gọi được API

RBAC chỉ là **authorization**; Pod còn cần:

- ServiceAccount đúng.
- Token hoặc cơ chế authentication được cấp cho Pod.
- Token có audience phù hợp Kubernetes API.
- Network/DNS/TLS tới API server hoạt động.
- Application SDK sử dụng credential đúng.

Nếu `automountServiceAccountToken: false` hoặc Pod không mount token tường minh, process có thể không có credential mặc dù RoleBinding tồn tại. Không giải quyết bằng cách cấp `cluster-admin`.

### 12.8. Pod được cấp cloud role nhưng không đọc được Kubernetes Secret

Cloud IAM/WIF/IRSA/Pod Identity/Entra Workload ID và Kubernetes RBAC là **hai hệ quyền khác nhau**. Có thể một Pod đọc được S3 nhưng không có `get secrets` trên Kubernetes API — đây có thể chính là thiết kế least privilege.

Muốn dùng dữ liệu Secret, xác định rõ cần **Secret mount**, external secret manager hay direct cloud API; cấp quyền đúng resource, không dùng cloud admin làm cách sửa Kubernetes RBAC.

### 12.9. Audit event hữu ích

Trong audit logs được platform cung cấp, xem các trường như:

- Principal thực gọi API (`user.username`, groups theo audit schema).
- `impersonatedUser` nếu request thực hiện impersonation và audit policy ghi nhận.
- `verb`, `objectRef.apiGroup/resource/subresource/namespace/name`.
- `requestURI`, `sourceIPs`, `userAgent`.
- `responseStatus.code`/`reason`.
- Thời điểm tạo/sửa Role/ClusterRole/RoleBinding/ClusterRoleBinding.

**Không tự bật audit ở mức log toàn bộ request/response body** trên production nếu có thể chứa token, Secret hoặc PII. Đội security/platform nên cấu hình audit policy đúng mức, retention, masking và quyền xem logs.

## 13. Thiết kế guardrails chống leo thang

### 13.1. Phân quyền theo trách nhiệm

| Nhóm | Quyền thích hợp theo nhu cầu | Những quyền cần hạn chế chặt |
| --- | --- | --- |
| Developer | Đọc Pod/log, cập nhật app trong namespace được duyệt | Bind/escalate/impersonate rộng, ClusterRole writes |
| CI/CD app | Apply resources được duyệt cho app/namespace cụ thể | ClusterRoleBinding, Pod templates dùng KSA ngoài phạm vi |
| Namespace admin | Quản lý workload/team policies trong namespace | Tạo binding tới role không được duyệt, can thiệp Pod hệ thống |
| Platform RBAC owner | Quản lý ClusterRole/ClusterRoleBinding qua IaC và review | Quyền sửa IAM/host ngoài quy trình, wildcard không cần thiết |
| Security reviewer | Đọc inventory, audit, `can-i` và impersonate KSA test có kiểm soát khi được duyệt | Trở thành `system:masters` thường trực |
| Workload ServiceAccount | Đúng API/subresources cần để ứng dụng chạy | `get secrets: *`, `create pods/exec`, `bind/escalate/impersonate` |

Không biến bảng thành policy áp dụng máy móc: một operator có thể cần quyền đặc thù để vận hành, nhưng quyền đó cần **owner, threat model, bound scope, quan sát và thử nghiệm**.

### 13.2. Tách namespace theo trust boundary

Đừng đặt:

```text
namespace shared-apps:
  job test do nhiều developer tùy ý deploy
  controller có KSA cloud production quyền cao
  database chứa Secret nhạy cảm
```

vào cùng namespace chỉ vì tiện. Quyền `create pods` và `update deployments` có thể làm ranh giới danh tính trở nên không rõ.

Tách namespace kết hợp:

- RBAC theo owner.
- Hạn chế KSA-use qua admission khi có.
- Pod Security Admission.
- NetworkPolicy egress/ingress.
- Secret segregation.
- Cloud IAM trust theo issuer/namespace/subject.
- Node isolation khi workload khác mức tin cậy.

**Namespace chỉ là ranh giới logic**, không phải security boundary hoàn chỉnh nếu các lớp khác không cấu hình.

### 13.3. Bảo vệ RoleBinding và ClusterRoleBinding như nguồn cấp quyền

Các nguyên tắc:

1. Không cho ứng dụng thường `create/patch/update rolebindings` nếu không cần.
2. Nếu cần self-service, chỉ cho phép bind role **được duyệt** và kiểm soát subjects.
3. ClusterRoleBinding cần review cấp cluster; mọi thay đổi phải qua GitOps/IaC hoặc quy trình emergency có audit.
4. Theo dõi thay đổi `subjects`, `roleRef` trong delete/recreate và quyền role đích.
5. Phát hiện `ClusterRoleBinding` mới trỏ tới vai trò quản trị hoặc subject quá rộng.
6. Không cho một CI token chung quản lý mọi team RBAC.

### 13.4. Bảo vệ `roles` và `clusterroles`

- Hạn chế `create/update/patch/delete` trên ClusterRoles.
- Không cấp `escalate` tùy tiện.
- Review `verbs:["*"]`, `resources:["*"]`, `apiGroups:["*"]` trong rules.
- Kiểm tra aggregation labels/`aggregationRule` của role tổng hợp.
- Theo dõi ClusterRole rules trước/sau thay đổi, không chỉ số lượng roles.
- Xem các API groups mới khi cài CRDs/operators; wildcard có thể mở rộng ảnh hưởng khi API surface thay đổi.

### 13.5. Giảm quyền runtime và metadata

- ServiceAccount riêng cho từng workload, tránh dùng `default` quyền cao.
- `automountServiceAccountToken: false` nếu app không cần Kubernetes API, có kiểm tra compatibility với cloud workload identity.
- Với app cần token, dùng projected token có audience/TTL phù hợp.
- Giới hạn Pod exec/attach/debug permissions.
- Bật Pod Security/RuntimeDefault seccomp, không root, không privileged khi có thể.
- Bảo vệ Secrets và external credentials; rotate khi bị lộ.
- Chỉ cấp NetworkPolicy egress đúng dependency.

### 13.6. Admission và GitOps không thay RBAC nhưng là lớp bổ sung

Admission controllers/policies có thể kiểm tra:

- Workload nào được dùng KSA nào.
- Có cấm privileged/hostPath/hostNetwork/hostPID/hostIPC không.
- Image registry/digest, signed supply chain và Pod Security.
- Những role/bindings nào được cho phép xuất hiện.
- Không được dùng KSA `default` ở namespace nhạy cảm.
- Không được tạo ClusterRoleBinding tới vai trò quản trị ngoài owner.

Tuy nhiên:

- Admission policies phải có **quyền sở hữu và bypass/exception workflow rõ**.
- Một người có quyền sửa chính admission policy/webhook có thể tạo rủi ro mới.
- GitOps drift detection không thay authorization ngay tại API server.
- Một policy có thể không chặn một **Pod/RoleBinding cũ** đã tồn tại trước khi bật.

Thiết kế phòng thủ theo nhiều lớp, không kỳ vọng một YAML duy nhất chặn mọi đường leo thang.

## 14. Runbook khi nghi ngờ leo thang quyền hoặc thay đổi RBAC ngoài ý muốn

### Bước 1 — Khoanh vùng đúng principal và sự kiện

Xác định:

- Caller username/group/KSA và nguồn request qua audit.
- Namespace/cluster/context.
- Resource bị tạo/sửa/xóa.
- Thời điểm thay đổi và controller/CI pipeline liên quan.
- Có impersonation request hoặc RoleBinding/ClusterRoleBinding mới không.

Không xóa logs hoặc tự revoke quyền diện rộng khi chưa đánh giá tác động tới control plane và workload thiết yếu.

### Bước 2 — Thu thập hiện trạng RBAC có kiểm soát

Theo quyền:

```bash
kubectl get rolebindings -n SUSPECT_NAMESPACE
kubectl get roles -n SUSPECT_NAMESPACE
kubectl get serviceaccounts -n SUSPECT_NAMESPACE

# Chỉ nếu có quyền phạm vi cluster:
kubectl get clusterrolebindings
kubectl get clusterroles
```

So với IaC/GitOps source of truth hoặc snapshot RBAC đã được phê duyệt. Một binding mới có thể chỉ là triệu chứng; phải xem Role/ClusterRole đích và subjects.

### Bước 3 — Tìm đường quyền trực tiếp và gián tiếp

Kiểm tra:

1. `impersonate` trên users/groups/serviceaccounts/extras.
2. `bind` trên roles/clusterroles, quyền tạo/sửa bindings.
3. `escalate` trên roles/clusterroles, quyền tạo/sửa roles.
4. `create pods`, `patch deployments`, `pods/exec`, `pods/ephemeralcontainers`.
5. `get/list/watch secrets` và `create serviceaccounts/token`.
6. KSA có ClusterRoleBinding hoặc cloud workload identity đặc quyền.
7. Operator/CRD/admission/RBAC aggregation có bị thay đổi không.
8. Node/cloud IAM credentials và access logs có dấu hiệu lạm dụng không.

Không khẳng định “không có impersonate = không có leo thang”.

### Bước 4 — Giảm quyền/thu hồi theo quy trình incident

Tùy mức độ:

- Thu hồi binding/trust bất thường và invalidate/revoke credentials theo khả năng platform.
- Cô lập Pod hoặc account bị xâm nhập.
- Giới hạn quyền deploy/exec của actor nguồn.
- Review cloud IAM sessions và credentials đã được phát hành.
- Thực hiện rollback policy từ GitOps/IaC đã xác minh.
- Với hệ thống thiết yếu, chuẩn bị kế hoạch break-glass và downtime budget trước khi ngắt controllers.

**Không được xóa mặc định các ClusterRoleBinding hệ thống để “cắt hết quyền”.** Điều đó có thể làm DNS/CNI/CSI/control plane/controller ngừng hoạt động.

### Bước 5 — Xác minh phục hồi và lưu bằng chứng

- Confirm effective access trở lại đúng baseline.
- Positive test cho luồng ứng dụng hợp lệ; negative test cho quyền bị cấm.
- Xác minh Pod/ServiceAccounts tiếp tục hoạt động.
- Kiểm tra cloud IAM audit không còn hành vi bất thường.
- Cập nhật lessons learned, guardrails, alerts và quyền cấp phát trong IaC.

## 15. Những ngộ nhận thường gặp

| Ngộ nhận | Thực tế |
| --- | --- |
| “Có `create rolebindings` là có thể tự bind `cluster-admin`.” | Có privilege-escalation check; cần đã có mọi quyền role hoặc `bind` phù hợp. |
| “`bind` là có quyền tạo RoleBinding.” | `bind` không thay `create/update rolebindings`. |
| “Có `update roles` là có thể thêm mọi quyền.” | Role escalation check có thể chặn rules vượt quyền nếu thiếu `escalate`. |
| “`escalate` tự cấp quyền mới cho user.” | Nó cho phép vượt kiểm tra sửa role; phải có binding/quyền dùng role. |
| “`impersonate` chỉ là hiển thị tên khác trong audit.” | Nó có thể làm API đánh giá request dưới danh tính khác. |
| “Có `impersonate users` thì tự có mọi groups.” | Groups/extras yêu cầu quyền và cách xử lý riêng. |
| “ServiceAccount cùng tên ở mọi namespace là một identity.” | Namespace là một phần của subject. |
| “RoleBinding đến ClusterRole làm user thành cluster admin toàn cluster.” | RoleBinding chỉ áp quyền resource namespaced trong namespace của binding. |
| “`roleRef` immutable nên RoleBinding không thể bị lạm dụng.” | Subjects có thể được sửa nếu được phép; delete/recreate cũng cần xét. |
| “RBAC có deny mạnh hơn allow.” | RBAC chuẩn cộng gộp allow rules, không có deny rule ưu tiên. |
| “Không có impersonate/bind/escalate là không thể leo thang.” | Pod/SA token/Secret/controller paths vẫn cần review. |
| “`create pods` là quyền thấp vì Pod chỉ chạy code của mình.” | Có thể sử dụng KSA identity/host features tùy controls. |
| “`patch deployments` không nguy hiểm nếu không có `create pods`.” | PodTemplate mutation có thể đưa code chạy dưới KSA của Deployment. |
| “`get pods` đã bao gồm quyền exec/log.” | Subresources có RBAC rules riêng. |
| “`create serviceaccounts/token` vô hại vì token ngắn hạn.” | Credential còn hạn có thể dùng danh tính của KSA mục tiêu. |
| “Secret chỉ base64 nên ai cũng đọc được không sao.” | Base64 không bảo vệ nội dung; credentials có thể rất nhạy cảm. |
| “`automountServiceAccountToken: false` là giải pháp tuyệt đối.” | Không chặn mọi projected token/request/path hay quyền Pod creation. |
| “Một reviewer có thể `--as` bất kỳ KSA để kiểm thử.” | Reviewer cần quyền impersonate đúng identity. |
| “`--as` Forbidden nghĩa KSA không có quyền.” | Có thể chính reviewer không có quyền impersonate. |
| “`can-i bind` = không thì chắc chắn không bind được bất kỳ role nào.” | Người thao tác vẫn có thể bind role chứa mọi quyền họ đã có nếu được create binding. |
| “`can-i --list` là chứng minh bảo mật toàn cluster.” | Có thể thiếu external authorizers và không phân tích đường gián tiếp. |
| “Đọc Role yaml có `rules: []` nghĩa aggregated role rỗng.” | Aggregation controller có thể sinh effective rules. |
| “Tên resource `cluster-admin` trong RoleBinding luôn cấp quyền cluster-scope.” | Scope phụ thuộc RoleBinding vs ClusterRoleBinding. |
| “Bật Pod Security là xong mọi lỗ hổng RBAC.” | Runtime restrictions không thay RBAC, IAM, admission ownership và audit. |
| “Xóa binding bất thường là xong incident.” | Credentials/sessions đã cấp và workload bị xâm nhập có thể tiếp tục cần xử lý. |

## 16. Checklist review RBAC và ngăn leo thang

### 16.1. Quyền trực tiếp

- [ ] Xác định principal/group/KSA thật, namespaces và clusters liên quan.
- [ ] Đọc đầy đủ Role/ClusterRole rules, không chỉ tên role.
- [ ] Kiểm tra `impersonate` trên users/groups/serviceaccounts, extras và UID khi được hỗ trợ.
- [ ] Kiểm tra `bind` trên roles/clusterroles **cùng** `create/update` RoleBinding/ClusterRoleBinding.
- [ ] Kiểm tra `escalate` trên roles/clusterroles **cùng** `create/update` Role/ClusterRole.
- [ ] Rà `verbs: ["*"]`, `resources: ["*"]`, `apiGroups: ["*"]`.
- [ ] Xem `resourceNames` và scope Role vs ClusterRole.
- [ ] Biết `roleRef` immutable nhưng `subjects` vẫn cần review.
- [ ] Xem bindings theo Group, không chỉ username hoặc KSA.
- [ ] Đối chiếu tất cả bindings cộng hợp và external authorizers.
- [ ] Kiểm tra aggregated ClusterRole rules/labels/aggregationRule.

### 16.2. Quyền gián tiếp

- [ ] Rà `create/update/patch pods` và PodTemplate controllers.
- [ ] Rà `pods/exec`, `pods/attach`, `pods/ephemeralcontainers`, `pods/portforward`, `pods/log`.
- [ ] Rà `get/list/watch secrets` và dữ liệu credentials trong Secrets.
- [ ] Rà `create serviceaccounts/token`, audience/TTL/target ownership.
- [ ] Rà ServiceAccount được dùng bởi workloads và Cloud Workload Identity trust.
- [ ] Namespace ownership và admission kiểm soát ServiceAccount use được xác nhận.
- [ ] Pod Security/hostPath/privileged/node identity access được giới hạn.
- [ ] Kiểm tra các controllers/CRDs/webhooks có thể hành động với quyền cao hơn caller.
- [ ] Kiểm tra Node API, CSR approval/signers, network/storage resources nhạy cảm nếu nằm trong threat model.

### 16.3. Quy trình và giám sát

- [ ] RBAC thay đổi qua IaC/GitOps với review, không chỉnh trực tiếp tùy tiện.
- [ ] Không cấp `cluster-admin` hoặc `system:masters` như workaround cho Forbidden.
- [ ] Không thực hiện `--as` nếu chưa được ủy quyền impersonate target.
- [ ] Dùng `kubectl auth can-i` với đúng verb/resource/namespace; phân biệt RBAC query và request thực.
- [ ] Có positive/negative tests trên namespace test, không truy cập dữ liệu nhạy cảm production để thử deny.
- [ ] Có audit cảnh báo RoleBinding/ClusterRoleBinding, Role/ClusterRole, KSA TokenRequest và impersonation bất thường.
- [ ] Có kiểm soát quyền truy cập audit logs và không ghi credential values.
- [ ] Cloud IAM sessions/trust được review cùng Kubernetes RBAC.
- [ ] Có incident runbook, rollback, owner, TTL của quyền tạm và break-glass procedure.
- [ ] Đã xác minh workload bình thường sau thu hẹp quyền.

## 17. Câu hỏi tự kiểm tra

1. Verb `impersonate` tác động vào danh tính hay rules của Role?
2. Verb `bind` có tự cấp quyền `create rolebindings` không?
3. Verb `escalate` có tự gán Role vừa sửa cho caller không?
4. Tại sao `create rolebindings` chưa đủ để bind một role mạnh hơn quyền caller?
5. Khi nào một người không có `bind` vẫn có thể tạo RoleBinding hợp lệ?
6. Khi nào một người không có `escalate` vẫn có thể tạo Role hợp lệ?
7. RoleBinding tham chiếu ClusterRole khác ClusterRoleBinding thế nào?
8. `roleRef` có thể patch trực tiếp sang role khác không?
9. Vì sao `subjects` của RoleBinding vẫn là nơi review quan trọng?
10. `impersonate users` có đồng nghĩa `impersonate groups` không?
11. Vì sao quyền giả lập một KSA đặc quyền phải được hạn chế?
12. Một reviewer không được `impersonate` có thể dùng `--as` để đọc quyền của KSA khác không?
13. Nếu `--as` trả Forbidden, có chứng minh KSA đích không có `get secrets` không?
14. Một ServiceAccount có tên giống ở hai namespace có cùng subject không?
15. Vì sao RBAC không có “deny override”?
16. Vì sao phải đọc toàn bộ RoleBindings và ClusterRoleBindings thay vì chỉ một binding?
17. Một Role chỉ `get pods` có tự cho phép `kubectl exec` không?
18. API subresource nào thường được dùng để đọc logs?
19. `create serviceaccounts/token` có liên quan gì đến việc nhận danh tính KSA?
20. Tại sao `get secrets` có thể nguy hiểm dù không có ba verb đặc biệt?
21. Một developer có `create pods` nhưng không `impersonate` có thể gây rủi ro identity nào?
22. Tại sao quyền `patch deployments` phải được kiểm tra khi Deployment dùng ServiceAccount mạnh?
23. `automountServiceAccountToken: false` giải quyết điều gì và chưa giải quyết điều gì?
24. Cloud workload identity có làm Kubernetes RBAC tự cấp quyền cloud không?
25. RoleBinding tham chiếu `cluster-admin` có làm subject xóa được node ngay không?
26. ClusterRole aggregation khiến review YAML khó hơn thế nào?
27. Tại sao role có `verbs:["*"]` cần review đặc biệt?
28. Quyền tạo Pod privileged có chắc vượt được host trong mọi cluster không?
29. Admission policy có thể chặn những kiểu leo thang gián tiếp nào?
30. Một operator đặc quyền đọc custom resources có thể gặp rủi ro confused deputy khi nào?
31. `kubectl auth can-i --list` có chứng nhận toàn bộ effective rights trong mọi mô hình authorizer không?
32. `Forbidden: attempt to grant extra privileges` nên được xử lý thế nào?
33. Có thể khắc phục lỗi RBAC bằng cách cấp `bind/escalate` wildcard cho CI không?
34. Nếu ClusterRoleBinding gán quyền rộng cho `system:authenticated`, blast radius có thể như thế nào?
35. Khi Pod có quyền IAM cloud mạnh, cần kiểm soát gì ngoài Role/RoleBinding trong Kubernetes?
36. Vì sao Role `get/list pods` của lab chưa chắc đồng nghĩa ServiceAccount không có quyền khác?
37. Phép thử `can-i bind roles` trả `no` có nghĩa mọi binding action sẽ bị từ chối không?
38. Khi incident lộ token KSA, chỉ xóa RoleBinding có đủ đóng sự cố không?
39. Vì sao phải rà các quyền `pods/exec`, `pods/ephemeralcontainers` và `nodes/proxy`?
40. Nếu phải chọn ba lớp phòng thủ bổ sung RBAC, bạn sẽ chọn những lớp nào và vì sao?

**Gợi ý trả lời:** (1) Danh tính; (2) không; (3) không; (4) API server kiểm tra quyền của role được tham chiếu hoặc `bind`; (5) khi có `create/update` binding và đã sở hữu mọi quyền role đích; (6) khi có `create/update` role và rules không vượt quyền caller; (7) RoleBinding chỉ namespace, ClusterRoleBinding cluster-wide; (8) `roleRef` immutable; (9) có thể thêm subject được hưởng quyền; (10) không; (11) API có thể xét request theo identity mạnh; (12) không nếu không được quyền; (13) không, reviewer có thể bị từ chối impersonation; (14) không; (15) RBAC cộng gộp allow rules; (16) nhiều bindings cộng hợp; (17) không; (18) `pods/log`; (19) có thể xin token để authenticate theo KSA; (20) Secrets có thể chứa credentials; (21) tạo Pod dùng KSA đặc quyền nếu thiếu guardrails; (22) đổi PodTemplate có thể thực thi code dưới KSA ấy; (23) giảm auto token mount, không giải quyết quyền tạo Pod/TokenRequest hoặc projection tường minh; (24) không, Kubernetes RBAC và cloud IAM khác hệ; (25) không cấp quyền node cluster-scoped qua RoleBinding namespaced; (26) rules tổng hợp tự thay khi labels/roles nguồn thay đổi; (27) wildcard mở rộng API surface; (28) không, admission/runtime controls quyết định; (29) KSA use, privileged/hostPath, RBAC objects và tenant restrictions; (30) khi CR spec điều khiển operator làm việc vượt quyền caller; (31) không; (32) kiểm tra rules/scope/owner, đề xuất chính sách tối thiểu; (33) không; (34) rộng tới nhiều authenticated identities; (35) IAM trust, namespace/POD ownership, runtime, network, metadata; (36) KSA có thể nhận bindings khác; (37) không, còn cơ chế có đủ quyền role đích; (38) không, cần token/session revocation, audit và kiểm tra lạm dụng; (39) runtime/node surfaces có thể mạnh hơn quyền đọc API; (40) admission/Pod Security, IAM/namespace isolation, audit/monitoring tùy threat model.

## Tổng kết

**`impersonate`, `bind` và `escalate` kiểm soát ba đường mở rộng đặc quyền khác nhau.** `impersonate` chuyển identity hiệu lực của Kubernetes API request nếu caller được phép. `bind` cho phép vượt kiểm tra “người tạo binding phải có toàn bộ quyền của role được tham chiếu” khi caller đồng thời có quyền tạo/sửa binding. `escalate` cho phép vượt kiểm tra “người tạo/sửa Role/ClusterRole không được cấp rules mạnh hơn quyền hiện tại” khi caller đồng thời có quyền tạo/sửa role. **Không verb nào tự thay thế mọi điều kiện authorization/admission.**

Quan trọng hơn, việc đánh giá đặc quyền **không thể dừng ở ba verb này**. Một actor có quyền tạo Pod dưới KSA mạnh, sửa Deployment/Job PodTemplate, truy cập `pods/exec`, đọc Secret, xin `serviceaccounts/token` hoặc điều khiển operator đặc quyền có thể đạt khả năng hành động cao hơn dù không được cấp trực tiếp `impersonate/bind/escalate`. ClusterRole aggregation, Cloud Workload Identity, group bindings và admission policies cũng quyết định phạm vi thực tế.

Quy trình vận hành an toàn là **xác định principal → đọc rules và mọi bindings → phân biệt scope RoleBinding/ClusterRoleBinding → kiểm tra ba verb đặc biệt → tìm đường gián tiếp qua runtime/KSA/TokenRequest/controller → xác minh bằng `can-i` trong phạm vi được phép → kiểm tra audit và admission → sửa IaC theo least privilege**. Không dùng `cluster-admin` hoặc wildcard `bind/escalate/impersonate` để khắc phục một lỗi Forbidden đơn lẻ. Cách tiếp cận nhiều lớp giúp workload giữ được những quyền cần thiết mà không biến một thay đổi RBAC nhỏ thành rủi ro toàn cluster.


