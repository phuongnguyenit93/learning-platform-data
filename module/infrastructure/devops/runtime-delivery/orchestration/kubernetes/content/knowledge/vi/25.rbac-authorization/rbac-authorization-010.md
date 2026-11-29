# Rà soát quyền, quản lý truy cập khẩn cấp và lưu bằng chứng thay đổi

> **Chương: Phân quyền RBAC.** Bài học thuộc mô-đun `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, hướng đến việc nắm cơ chế điều phối Kubernetes từ Pod, Deployment và Service đến networking, lưu trữ, scheduling, RBAC và autoscaling; thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload trên cluster theo **trạng thái mong muốn** và **vận hành an toàn**. Chủ đề ở đây là **rà soát quyền Kubernetes có chứng cứ**, tổ chức **truy cập khẩn cấp (break-glass)** không biến thành quyền vĩnh viễn, và **lưu bằng chứng trước–trong–sau thay đổi** để có thể kiểm toán, khôi phục và phòng ngừa leo thang đặc quyền.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **danh tính**, **nguồn cấp quyền**, **quyền hiệu lực** và **bằng chứng sử dụng quyền** trong Kubernetes.
2. Đọc Role, ClusterRole, RoleBinding, ClusterRoleBinding, subject User/Group/ServiceAccount và cách namespace quyết định phạm vi.
3. Kiểm kê các nguồn quyền trực tiếp và gián tiếp; nhận diện các quyền rủi ro như `cluster-admin`, `secrets`, `pods/exec`, `escalate`, `bind`, `impersonate` và quyền tạo Pod chạy ServiceAccount đặc quyền.
4. Dùng `kubectl auth can-i`, `kubectl auth whoami`, mô tả RBAC và Kubernetes API audit để kiểm chứng **đúng hành động, đúng danh tính, đúng namespace**.
5. Thiết kế bảng rà soát theo owner, lý do nghiệp vụ, mức độ rủi ro, thời hạn, nguồn cấp quyền và kế hoạch thu hồi.
6. Thiết kế break-glass có **kích hoạt theo sự cố, phê duyệt, giới hạn thời gian/phạm vi, giám sát và hậu kiểm**, không mặc định bật quyền admin vô thời hạn.
7. Phân biệt **annotation ghi thời hạn** với **cơ chế thực thi thu hồi thật**; hiểu RBAC tiêu chuẩn không tự hết hạn theo annotation.
8. Ghi bằng chứng thay đổi: phiếu phê duyệt, manifest/diff được duyệt, kết quả kiểm chứng, audit trail, thời điểm thu hồi và trạng thái cuối cùng, **không chứa token/private key hoặc dữ liệu nhạy cảm**.
9. Thực hành lab tạo Role/RoleBinding chỉ đọc Pod, cấp thêm một quyền tạm thời có phạm vi hẹp, thu hồi quyền đó rồi xác minh sự khác biệt.
10. Xây dựng runbook khi một quyền vẫn hiệu lực sau khi xóa binding, hệ thống GitOps tự tạo lại quyền, hoặc credential đặc quyền bị lộ.

## 1. Vì sao RBAC không thể “cấp một lần rồi quên”?

RBAC kiểm soát **ai được thực hiện hành động nào trên tài nguyên nào**, nhưng hệ thống Kubernetes thay đổi liên tục:

- Nhân viên chuyển nhóm, nghỉ việc hoặc nhận công việc mới.
- Controller được cập nhật và chỉ còn cần ít quyền hơn trước.
- CI/CD, GitOps và operator được gắn thêm ClusterRoleBinding để chữa một lỗi tạm thời.
- Namespace bị tạo thêm, ServiceAccount được dùng lại cho nhiều Pod.
- Một nhóm trong IdP được thêm thành viên mà RoleBinding Kubernetes không hề đổi.
- Một sự cố tạo ra quyền quản trị khẩn cấp, nhưng quyền đó không được thu hồi sau khi hệ thống khỏe trở lại.
- Một binding xóa bằng tay được GitOps/Helm khôi phục vì Git vẫn giữ phiên bản cũ.

Vì thế, **an toàn RBAC là một quy trình liên tục**, không chỉ là file Role/RoleBinding hợp lệ về cú pháp.

**Ba yêu cầu vận hành đi cùng nhau:**

| Yêu cầu | Câu hỏi thực tế | Kết quả cần tạo |
|---|---|---|
| **Rà soát quyền** | Tại sao principal này còn cần quyền này? | Danh sách grant có owner, rủi ro, quyết định giữ/giảm/xóa. |
| **Truy cập khẩn cấp** | Khi production hỏng, ai có quyền vượt mức thông thường, trong bao lâu? | Quy trình kích hoạt tạm thời, audit, phê duyệt và kết thúc rõ ràng. |
| **Bằng chứng thay đổi** | Ai phê duyệt, thực hiện và xác minh? Quyền đã được thu hồi thật chưa? | Change record/ticket, Git diff, API audit và kết quả kiểm thử trước–sau. |

### 1.1 Sơ đồ vòng đời một quyền

```mermaid
flowchart LR
    NEED["Nhu cầu nghiệp vụ<br/>verb/resource/namespace"] --> REVIEW["Rà soát & phê duyệt"]
    REVIEW --> GRANT["Cấp RoleBinding/ClusterRoleBinding<br/>theo GitOps/điều khiển"]
    GRANT --> VERIFY["Kiểm chứng hiệu lực<br/>đúng subject/action/scope"]
    VERIFY --> MONITOR["Theo dõi audit & định kỳ rà soát"]
    MONITOR --> DECIDE{"Còn cần quyền?"}
    DECIDE -->|"Có, đúng phạm vi"| MONITOR
    DECIDE -->|"Không / quá rộng"| REVOKE["Giảm hoặc thu hồi grant"]
    REVOKE --> AFTER["Kiểm chứng sau thu hồi<br/>và lưu bằng chứng"]
```

**Tình huống khẩn cấp** có thể rút ngắn thời gian phê duyệt bình thường theo một quy trình đã được ủy quyền, nhưng **không bỏ** yêu cầu có owner, phạm vi, log, thời hạn và hậu kiểm.

## 2. Mô hình quyền: danh tính → authorization → hành động

Khi client gửi yêu cầu đến Kubernetes API server, nó thường đi qua:

1. **Authentication**: xác định username, groups, ServiceAccount và các thuộc tính danh tính.
2. **Authorization**: dùng các authorizer được cấu hình, trong đó có RBAC, để cho phép/từ chối hành động.
3. **Admission**: kiểm tra hoặc điều chỉnh yêu cầu tạo/sửa tài nguyên, khi áp dụng.
4. **Controller/runtime**: sau khi API chấp nhận thay đổi, các controller đối soát trạng thái mong muốn.

```mermaid
flowchart TD
    U["Human qua SSO/kubeconfig<br/>hoặc Pod qua ServiceAccount"] --> APIS["Kubernetes API server"]
    APIS --> AUTHN["Authentication<br/>username/groups"]
    AUTHN --> AUTHZ["Authorization<br/>RBAC + authorizer khác nếu có"]
    RB["Roles / ClusterRoles<br/>RoleBindings / ClusterRoleBindings"] -.-> AUTHZ
    AUTHZ -->|"Forbidden"| NO["403, action bị từ chối"]
    AUTHZ -->|"Allowed"| AD["Admission khi áp dụng"]
    AD --> OK["Thay đổi API object<br/>và controller reconcile"]
    AUD["API audit policy/backend"] -. "Ghi nhận request phù hợp policy" .-> APIS
```

**Không đánh đồng:**

- `403 Forbidden` thường là thiếu quyền authorization, không tự động là lỗi token.
- `401 Unauthorized` thường liên quan authentication, nhưng proxy/cấu hình anonymous có thể khiến biểu hiện khác.
- Quyền `create pods` được cho phép không chứng minh PodSpec vượt qua Pod Security Admission, ResourceQuota hoặc policy khác.
- RBAC không thay NetworkPolicy, TLS, cloud IAM hoặc quyền đăng nhập database.
- API audit có thể ghi metadata/yêu cầu theo cấu hình, nhưng **không tự tạo một access review hay tự thu hồi quyền**.

### 2.1 Định danh subject thật, không chỉ alias trong kubeconfig

Một người dùng có thể đăng nhập bằng OIDC/client certificate/credential helper; kubeconfig chỉ chỉ cách client lấy credential, không tự tạo API user. Một Pod thường dùng requester dạng:

```text
system:serviceaccount:<namespace>:<serviceaccount-name>
```

Các group hệ thống có thể gồm:

```text
system:authenticated
system:serviceaccounts
system:serviceaccounts:<namespace>
```

Trên các hệ thống dùng IdP, username/groups phải được xác nhận từ thông tin API server thực nhận, không suy từ email, tên kubeconfig context hoặc Cloud IAM role theo cảm tính.

**Rà soát một RoleBinding cho group** đồng nghĩa phải xem cả **thành viên group trong IdP**, không chỉ file YAML trên cluster. Nếu nhân viên mới gia nhập group đã có quyền admin, quyền Kubernetes có thể tăng mà không có commit thay đổi RoleBinding.

## 3. Bốn đối tượng RBAC cần rà soát cùng nhau

| Đối tượng | Phạm vi tồn tại | Tác động |
|---|---|---|
| **Role** | Namespaced | Quy tắc trên tài nguyên namespaced trong namespace; không cấp quyền cho tài nguyên cluster-scoped hoặc non-resource URL. |
| **RoleBinding** | Namespaced | Gắn Role hoặc ClusterRole cho các subject; cấp quyền **trong namespace chứa RoleBinding** đối với tài nguyên namespaced phù hợp. |
| **ClusterRole** | Cluster-scoped | Tập quy tắc có thể áp cho cluster-scoped resources, non-resource URLs hoặc tài nguyên namespaced qua binding. |
| **ClusterRoleBinding** | Cluster-scoped | Gắn ClusterRole cho subject với phạm vi tương ứng trên cluster; có thể có tác động toàn bộ namespace. |

Một ví dụ đọc Pod tối thiểu:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: list-pods
  namespace: review-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: bind-list-pods
  namespace: review-lab
subjects:
  - kind: ServiceAccount
    name: review-reader
    namespace: review-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: list-pods
```

**Đọc đúng từng trường:**

- `apiGroups: [""]` là **core API group**, không phải mọi group.
- `resources: ["pods"]` không mặc nhiên gồm `pods/log`, `pods/exec` hoặc `secrets`.
- `verbs: ["get", "list"]` không cho `create/update/patch/delete/watch`.
- `subjects[].namespace` của ServiceAccount là nơi SA **tồn tại**, khác với namespace chứa RoleBinding nếu tham chiếu cross-namespace.
- `roleRef` trỏ đến Role/ClusterRole chứa quy tắc; **roleRef là bất biến sau khi RoleBinding được tạo** theo semantics RBAC, nếu cần đổi phải dùng quy trình thay binding đúng cách.
- Một RoleBinding tham chiếu ClusterRole không vì thế thành ClusterRoleBinding; phạm vi cấp quyền namespaced vẫn thuộc namespace binding.

### 3.1 Một principal có thể nhận quyền từ nhiều binding

Giả sử một ServiceAccount `review-lab/review-reader` đồng thời có:

- RoleBinding A → Role `get/list pods` trong `review-lab`.
- RoleBinding B → ClusterRole `view` trong `review-lab`.
- ClusterRoleBinding C → ClusterRole `some-cross-namespace-reader`.

Xóa A **không bảo đảm** hành động `list pods` trở thành `no`, vì B hoặc C vẫn có thể cấp quyền tương đương. RBAC là mô hình **cộng quyền từ các binding phù hợp**, không có một RoleBinding “deny” ưu tiên cao để phủ định allow khác.

**Vì thế, review phải phân biệt:**

- **Grant cụ thể**: quyền do một binding đang cấp.
- **Effective authorization**: cuối cùng API server có cho phép verb/resource/namespace này không.

Khi thu hồi, phải chứng minh **quyền hiệu lực đã mất**, không chỉ là đối tượng binding A không còn.

### 3.2 Subject User, Group và ServiceAccount

```yaml
# Trích đoạn subjects trong RoleBinding; chỉ minh họa.
subjects:
  - kind: User
    name: engineer@example.test
    apiGroup: rbac.authorization.k8s.io
  - kind: Group
    name: example-platform-observers
    apiGroup: rbac.authorization.k8s.io
  - kind: ServiceAccount
    name: observability-reader
    namespace: monitoring
```

Các subject mang tính OR: principal khớp **một** subject được binding cấp role. Với user/group từ IdP, username và group claim mapping phụ thuộc cấu hình API server. Với ServiceAccount, namespace/name phải khớp thật. Không dùng email trong mẫu để cấp quyền nếu chưa xác định danh tính thực sau authentication.

### 3.3 ClusterRole aggregation có thể khiến quyền thay đổi gián tiếp

Một số ClusterRole được tổng hợp bởi **ClusterRole aggregation** dựa trên labels của những ClusterRole khác. Một thay đổi nhãn/ClusterRole thành viên có thể tác động nội dung quyền được tổng hợp cho `admin`, `edit`, `view` hoặc role tùy chỉnh.

Do đó khi rà soát:

1. Đọc `aggregationRule` của ClusterRole, nếu có.
2. Kiểm tra chính sách ai được tạo/sửa ClusterRole có nhãn aggregation.
3. Đánh giá tập quyền sau tổng hợp, không chỉ tên role.
4. Đối chiếu lịch sử Git, audit của việc tạo/sửa role thành viên.
5. Không tự chỉnh `rules` của role do aggregation controller quản lý rồi nghĩ thay đổi sẽ giữ nguyên.

Đây là một đường **thay đổi quyền gián tiếp** dễ bị bỏ sót trong checklist chỉ tìm `ClusterRoleBinding`.

## 4. Kiểm kê quyền: ai, làm gì, ở đâu, vì sao, đến khi nào?

Một bảng rà soát tối thiểu cần nhiều hơn tên tài nguyên:

| Trường bằng chứng | Ví dụ minh họa | Tại sao cần |
|---|---|---|
| Cluster/environment | `k8s-staging-east` | Tránh nhầm môi trường; production cần kiểm soát riêng. |
| Identity source | OIDC group / ServiceAccount / client cert | Biết phải xử lý quyền và credential ở đâu. |
| Principal thực | `system:serviceaccount:review-lab:review-reader` | Không chỉ alias kubeconfig. |
| Grant source | `RoleBinding review-lab/bind-list-pods` | Truy nguyên quyền cụ thể. |
| RoleRef/rules | `get/list pods`, core API | Định lượng quyền, tránh xét tên role mang tính quảng cáo. |
| Scope | Namespace `review-lab` | Biết resource/namespace nào chịu tác động. |
| Mục đích | Báo cáo trạng thái Pod | Kiểm tra least privilege so với nhu cầu. |
| Data sensitivity | Metadata Pod thấp hơn secrets, nhưng vẫn có thể nhạy cảm | Đánh giá risk và hạn chế chia sẻ output. |
| Owner | Nhóm vận hành đã được xác định | Có người duyệt và chịu trách nhiệm. |
| Approval/change | Ticket được duyệt hoặc Git PR | Biết ai yêu cầu/cấp quyền. |
| Expected expiry/review date | Thời điểm UTC/RFC3339 đã được phê duyệt | Ngăn “quyền tạm” thành thường trực. |
| Verification | Kết quả can-i/audit kiểm tra có thời điểm | Chứng minh quyền hiệu lực trước/sau thay đổi. |
| Decision | Giữ, giảm, thay, xóa, điều tra | Hành động cụ thể và người chịu trách nhiệm. |

**Giữ metadata phục vụ kiểm toán, không ghi token, khóa riêng, raw kubeconfig hoặc nội dung Secret** vào bảng access review. Nếu cần thông tin chứng cứ bảo mật cao, đặt tại kho lưu có kiểm soát truy cập/retention, chỉ lưu tham chiếu trong ticket.

### 4.1 Phân loại rủi ro theo loại quyền

| Mức rủi ro tương đối | Ví dụ quyền | Cần hỏi |
|---|---|---|
| Thấp–trung bình tùy dữ liệu | `get/list/watch pods` trong một namespace | Có lộ tên, image, annotations, topology hoặc thông tin hệ thống nội bộ? |
| Trung bình–cao | `get pods/log`, `get configmaps`, `get events` | Logs/config/event có chứa dữ liệu người dùng hoặc bí mật do ứng dụng ghi không? |
| Cao | `get/list/watch secrets` | Có thể đọc credential, token, config nhạy cảm ở phạm vi nào? |
| Cao | `create/update/patch deployments` hoặc `create pods` | Có thể chạy code trong Pod dùng SA hoặc volume nhạy cảm không? |
| Cao | `pods/exec`, `pods/attach`, `pods/portforward` | Có thể tiếp cận tiến trình, filesystem, mạng và dữ liệu runtime? |
| Rất cao | `escalate`, `bind`, `impersonate` | Có thể cấp quyền lớn hơn hiện có hoặc đóng vai subject khác? |
| Rất cao | `update rolebindings/clusterrolebindings`, `update clusterroles` | Có thể thay đổi quyền của toàn bộ team/cluster? |
| Rất cao | `cluster-admin`, client cert thuộc `system:masters` | Mức tác động toàn cluster/control plane, thậm chí không khống chế bằng RBAC thông thường. |

Đây là **khung đánh giá**, không phải chính sách mặc định của mọi doanh nghiệp. Một Role chỉ `get pods` vẫn có thể nguy hiểm trong namespace nhạy cảm nếu Pod metadata chứa dữ liệu nội bộ.

### 4.2 Những quyền leo thang gián tiếp quan trọng

Ngoài các role mang tên `admin`, cần tìm:

- `create pods`: trong một số thiết kế, người tạo Pod có thể dùng ServiceAccount hiện hữu trong namespace, mount Secrets, chạy image tùy chọn và gián tiếp thực hiện hành động dưới credential của Pod. Admission và RBAC phải được thiết kế cùng nhau.
- `create/update/patch deployments` và workload templates: có thể triển khai code/Pod mới, ảnh hưởng quyền chạy.
- `get/list secrets`: có thể lấy credential để tiếp cận hệ thống khác.
- `pods/exec` hoặc các subresource tương tự: có thể truy cập container đã chạy và nội dung volume.
- `escalate` và `bind`: kiểm soát đặc biệt của RBAC để ngăn tạo/ủy quyền role cao hơn quyền hiện có; nếu cấp không kiểm soát có thể vượt rào chắn ấy.
- `impersonate`: có thể gửi yêu cầu với danh tính khác khi được cấp quyền.
- `serviceaccounts/token`: có thể mint token ServiceAccount theo phạm vi quyền; cần xem subject nào được phép.
- wildcard `verbs: ["*"]`, `resources: ["*"]`, `apiGroups: ["*"]`: dễ vô tình bao gồm API mới trong tương lai.
- quyền với CSR, admission webhooks, RBAC/cert config và một số resource cluster-scoped: thay đổi được ranh giới tin cậy của API/cluster.

**Review dựa trên khả năng thực hiện tác động**, không chỉ tên resource. Người có quyền chạy Pod với ServiceAccount đặc quyền có thể đạt hiệu lực gần giống người có RoleBinding trực tiếp với SA đó.

## 5. Đánh giá quyền hiệu lực: công cụ nào, giới hạn nào?

### 5.1 Lệnh chỉ đọc cơ bản

```bash
kubectl config current-context
kubectl config get-contexts
kubectl auth whoami
kubectl auth can-i get pods -n review-lab
kubectl auth can-i list secrets -n review-lab
kubectl get rolebindings -n review-lab
kubectl get roles -n review-lab
kubectl get clusterrolebindings
kubectl get clusterroles
```

**Lưu ý quyền:** các lệnh `get clusterrolebindings/clusterroles` là cluster-scoped, có thể bị RBAC từ chối. Không nâng quyền bản thân chỉ để “xem tất cả”; nhờ đội platform chạy access review phù hợp.

`kubectl auth whoami` cần phiên bản/kết nối tương thích; nếu không hỗ trợ, kiểm tra thông tin danh tính qua IdP/audit theo quyền. Không suy identity từ tên entry `users:` ở kubeconfig.

### 5.2 Kiểm tra một hành động, không chỉ “role name”

```bash
kubectl auth can-i get pods -n review-lab
kubectl auth can-i list pods -n review-lab
kubectl auth can-i get pods --subresource=log -n review-lab
kubectl auth can-i create deployments.apps -n review-lab
kubectl auth can-i get secrets -n review-lab
kubectl auth can-i update rolebindings.rbac.authorization.k8s.io \
  -n review-lab
```

Hai lệnh `get pods` và `get pods --subresource=log` không hỏi cùng quyền. Và `get pods` không tự cấp `list pods`.

**Kết quả `yes`** nghĩa là API server/authorizer cho phép hành động được hỏi tại thời điểm kiểm tra; nó **không** bảo đảm workload có network, Secret đã tồn tại, resource quota cho phép hay admission không từ chối thao tác ghi.

### 5.3 Quyền impersonation phải được cấp riêng

Khi người vận hành có quyền thích hợp, có thể hỏi authorizer về subject khác:

```bash
# CHỈ khi caller được cấp quyền impersonate theo chính sách.
kubectl auth can-i list pods \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab
```

Nếu lệnh trả `Forbidden` do **caller không được phép impersonate**, không thể kết luận ServiceAccount đích có hay không có quyền. Không yêu cầu `cluster-admin` hoặc mint token chỉ để làm lab.

Với human identity, `--as=<username>` **không tự dựng chính xác mọi group/extra claim** mà IdP cung cấp. Thử quyền của human user qua impersonation cần hiểu `--as-group` và cơ chế authorization của cluster; kết luận phải ghi rõ giả định. Tránh diễn giải một lần `can-i --as` là mô phỏng hoàn chỉnh SSO của người khác.

### 5.4 `kubectl auth can-i --list` không phải chân lý tuyệt đối

```bash
kubectl auth can-i --list -n review-lab
```

Lệnh trên giúp nhìn tổng quan những quyền được mô tả/giải quyết, nhưng:

- với nhiều authorizer (ví dụ RBAC kết hợp webhook), không phải mọi tác động đều được liệt kê hoàn hảo;
- group/identity có thể đổi sau lần đăng nhập;
- có quyền **gián tiếp** qua tạo workload, secrets, pods/exec, binding hoặc admission cấu hình;
- thông tin thiếu do permission constraints và cách review engine diễn giải;
- một quyền có thể được cấp bởi nhiều bindings.

Vì vậy cần ghép **đọc manifest RBAC, kiểm tra cụ thể bằng can-i/SubjectAccessReview theo quyền, kiểm tra IdP groups và audit**, thay vì chỉ chụp một output `--list`.

### 5.5 SubjectAccessReview và bằng chứng kết quả

Kubernetes cung cấp API authorization reviews, chẳng hạn:

- `SelfSubjectAccessReview`: kiểm tra request của chính caller.
- `SubjectAccessReview`: kiểm tra một user/group theo thông tin chỉ định; chỉ dùng khi có quyền và hiểu cách biểu diễn group/extra.
- `SelfSubjectRulesReview`: liệt kê quy tắc có thể áp dụng, nhưng có trường hợp chưa đầy đủ khi authorizer không thể diễn giải toàn bộ.

Các API này phục vụ đánh giá authorization, **không cấp quyền**. Đừng tạo SubjectAccessReview cho username chưa được xác minh rồi dùng nó làm bằng chứng một người hiện tại không còn truy cập: quyền thực còn phụ thuộc credential, groups, authenticator và các hệ thống ngoài RBAC.

## 6. Rà soát định kỳ: từ danh sách binding đến quyết định

### 6.1 Các bước review được khuyến nghị

1. **Xác định phạm vi:** cluster, namespace, các nhóm chủ thể, environment, khoảng thời gian.
2. **Kiểm tra nguồn chân lý:** GitOps/Helm/Terraform, RBAC objects trong API, IdP/cloud IAM mappings.
3. **Kiểm kê grantee:** Users/Groups/ServiceAccounts và thành viên nhóm thực.
4. **Mở rộng RoleRef:** đọc quy tắc Role/ClusterRole, cả aggregation và wildcard.
5. **Đánh giá rủi ro:** có secrets, create pods, exec, RBAC, impersonation, token mint, admission/control-plane?
6. **So với nhu cầu:** tài nguyên/verbs nào ứng dụng/người dùng thật sự cần? Có thể thu hẹp?
7. **Kiểm tra owner, expiry và hoạt động:** role nào không có owner, quyền khẩn cấp quá hạn, tài khoản rời team?
8. **Quyết định:** giữ có lý do, giảm quyền, chuyển identity, thu hồi hoặc điều tra thêm.
9. **Triển khai qua change review:** Git PR/approval, dry-run, diff và áp thay đổi an toàn.
10. **Xác minh và lưu chứng cứ:** trạng thái trước/sau, effective authorization, audit, rollback.
11. **Lập kỳ review tiếp theo:** theo phân loại rủi ro và chính sách tổ chức.

**Gợi ý tần suất có điều kiện:** các quyền đặc biệt/cấp khẩn cấp cần review **ngay khi phiên kết thúc**; quyền admin và quyền đọc secrets có thể cần chu kỳ ngắn hơn quyền đọc metadata. Không gán một con số ngày cố định làm tiêu chuẩn chung nếu chính sách tổ chức khác.

### 6.2 Bảng quyết định minh họa

| Principal | Grant | Nhu cầu hiện tại | Quyết định | Việc kiểm chứng |
|---|---|---|---|---|
| SA ứng dụng web | `get/list secrets` namespace | Ứng dụng chỉ cần một Secret đã mount trong Pod | Đánh giá gỡ quyền API đọc Secret, giữ mount nếu hợp lệ | Xem Role/Binding, test app, can-i secrets sau thu hồi |
| CI service identity | `create/patch deployments` trong một namespace | Deploy chính namespace đó | Giữ có thời hạn/review, không cấp cluster-admin | Scope và audit pipeline |
| Nhân viên rời nhóm platform | ClusterRoleBinding admin | Không còn cần | Thu quyền + cập nhật IdP/cloud identity | Kiểm tra grants khác, token/cert còn hạn, audit |
| SA monitoring | `get/list/watch pods` nhiều namespace | Discovery workload cụ thể | Rà lại cần cluster-scope hay từng namespace | Cân nhắc labels/namespace scope và kiểm thử discovery |
| Break-glass principal | Quyền admin toàn cluster | Chỉ dùng lúc sự cố đặc biệt | Giữ dormant, bảo vệ vault, cấp phiên có log và hậu kiểm | Audit truy cập vault/API, drill được duyệt |

### 6.3 Thiết kế Role theo nhu cầu thay vì sửa một role chung

Nếu team A cần `get pods/log`, tránh thêm verb/resource này vào một ClusterRole dùng chung cho toàn doanh nghiệp. Tốt hơn thường là:

- tạo Role theo namespace/workload;
- chỉ bind Role đến subject cần quyền;
- review các namespace chứa dữ liệu nhạy cảm;
- giới hạn thời gian nếu là nhu cầu tạm;
- ghi evidence và owner;
- cân nhắc read-only log access vẫn có thể làm lộ dữ liệu cá nhân hoặc token trong ứng dụng lỗi.

Không dùng một role “troubleshooter” với `resources: ["*"]` cho mọi nhóm chỉ vì dễ quản trị.

## 7. Thiết kế truy cập khẩn cấp (break-glass)

**Break-glass** là cơ chế cho phép người được chỉ định thực hiện thay đổi rủi ro cao **khi quy trình bình thường không đáp ứng kịp**, ví dụ mất truy cập SSO, lỗi phân quyền khiến không thể sửa cluster, API/control plane cần khôi phục, hoặc một sự cố nghiêm trọng đã được xác nhận.

Một phiên break-glass **không** đồng nghĩa “mọi kỹ sư được cấp cluster-admin vô thời hạn”.

### 7.1 Nguyên tắc thiết kế

| Nguyên tắc | Biện pháp |
|---|---|
| **Need-to-use** | Chỉ kích hoạt khi có incident/change với mức khẩn xác định. |
| **Least privilege khả thi** | Ưu tiên namespace/verb/resource cần chữa; toàn cluster chỉ khi thực sự cần. |
| **Two-person control khi khả thi** | Người thực hiện và người phê duyệt khác nhau; khi sự cố quá cấp bách, có cơ chế emergency approval/hậu kiểm đã quy định. |
| **Time-bounded** | Phiên có thời điểm bắt đầu và hết hạn; cơ chế **thực thi** thu hồi chứ không chỉ nhãn trên object. |
| **Credential isolation** | Break-glass identity/credential riêng khỏi user hằng ngày và CI/CD, đặt trong vault có audit. |
| **Strong authentication** | MFA/hardware-backed factor theo khả năng môi trường, cùng bảo vệ credential offline nếu cần khôi phục IdP. |
| **Observable** | Ghi access vault, API audit, change ticket, bắt các thao tác quan trọng. |
| **Review and rotate** | Thu hồi/đóng phiên, đối chiếu kết quả, rotate credential theo mô hình, post-incident review. |
| **Tested recovery** | Diễn tập trong môi trường được duyệt, đảm bảo không tự khóa toàn bộ quyền quản trị. |

### 7.2 Những đường truy cập khẩn cấp thường gặp

1. **Nâng quyền tạm qua IdP/SSO group:** user được thêm vào nhóm có quyền phù hợp, sau đó bị gỡ, có approvals/audit. Token đã phát hành có thể giữ group claim cũ đến expiry tùy cấu hình; cần xét TTL và cách revoke.
2. **RoleBinding tạm cho subject riêng:** cấp một Role/ClusterRole đã được duyệt vào namespace cụ thể rồi xóa sau thời hạn. Dùng GitOps/automation để bảo đảm hồi phục desired state.
3. **Privileged access management (PAM):** hệ thống cấp session/credential có thời hạn, ghi lại truy cập và thu hồi khi hết hạn.
4. **Credential break-glass dùng khi identity provider mất:** ví dụ một cert quản trị được niêm phong; mức rủi ro cao, phải có vault, quy trình cấp phát và rotation sau khi dùng.
5. **Khôi phục control plane qua kênh hạ tầng:** thao tác cloud/host/bootstrap có quy trình riêng, không tự cho rằng RBAC giải quyết được mọi trường hợp.

**Ưu tiên quyền hẹp trước, quyền rộng sau theo mức độ sự cố**. Khi chỉ cần xem Pod events ở một namespace, không có lý do cấp `cluster-admin`.

### 7.3 Một annotation hết hạn **không tự thu hồi RBAC**

Ví dụ RoleBinding được gắn metadata:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: temporary-pod-diagnostics
  namespace: review-lab
  annotations:
    access.example.test/change-id: REPLACE_WITH_APPROVED_CHANGE_ID
    access.example.test/expires-at: REPLACE_WITH_APPROVED_RFC3339_TIME
subjects:
  - kind: ServiceAccount
    name: review-reader
    namespace: review-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-diagnostics
```

**Annotation chỉ là chuỗi metadata.** Kubernetes RBAC chuẩn **không** tự nhìn vào `access.example.test/expires-at` để xóa binding hoặc từ chối request sau giờ đó. Chỉ có chính sách/controller/automation được triển khai riêng, hoặc **người vận hành thực hiện thủ tục thu hồi**, mới làm nó có hiệu lực.

Muốn break-glass có thời hạn thật, quy trình phải nêu rõ:

- **Ai/cái gì** chịu trách nhiệm thu hồi?
- Trigger nào bảo đảm thu hồi, kể cả người thực hiện đang bận incident?
- Nếu GitOps áp lại binding sau khi xóa thủ công thì xử lý thế nào?
- Ai kiểm tra **effective authorization** sau thu hồi?
- Nếu credential dùng cert đặc quyền `system:masters`, có thể thu hồi bằng RBAC không?
- Có alert/escalation nếu phiên vượt thời hạn?

**Không tuyên bố “TTL được cưỡng chế” chỉ vì có label/annotation chứa ngày hết hạn.**

### 7.4 Quy trình trước–trong–sau một phiên break-glass

```mermaid
flowchart TD
    INC["Incident/điều kiện khẩn cấp"] --> QUAL{"Đủ tiêu chí kích hoạt?"}
    QUAL -->|"Không"| NORMAL["Dùng change/approval bình thường"]
    QUAL -->|"Có"| REQUEST["Ghi ID, owner, scope, duration, lý do"]
    REQUEST --> APPROVE["Phê duyệt theo mức sự cố"]
    APPROVE --> GRANT["Cấp identity/RoleBinding/PAM session tạm"]
    GRANT --> BASE["Kiểm chứng quyền cần dùng; bật audit"]
    BASE --> OPERATE["Thao tác khôi phục tối thiểu<br/>ghi mốc hành động"]
    OPERATE --> REVOKE["Hết nhu cầu hoặc đến expiry:<br/>thu hồi quyền/credential"]
    REVOKE --> VERIFY["Đối soát effective access<br/>và GitOps desired state"]
    VERIFY --> CLOSE["Postmortem, evidence, rotation nếu cần"]
```

**Không chờ đến hết thời hạn nếu sự cố đã được khắc phục.** Thu hồi ngay sau khi quyền không còn cần, rồi xác nhận workload vẫn hoạt động và quyền truy cập còn lại phù hợp.

## 8. Trường hợp khẩn cấp cực kỳ đặc biệt: quyền ngoài RBAC thông thường

Một số danh tính/quy trình quản trị có tính chất khác RoleBinding thông thường.

### 8.1 Client certificate với group `system:masters`

Trong cấu hình xác thực/ủy quyền phổ biến của Kubernetes, client certificate được nhận diện vào group đặc biệt `system:masters` có quyền siêu đặc biệt **không bị giới hạn theo RBAC như user bình thường**.

Hệ quả khi credential này rò hoặc cần thu hồi:

- Xóa một RoleBinding/ClusterRoleBinding **không** nhất thiết chặn được cert.
- Xóa kubeconfig local hoặc CSR object không tự làm client certificate đã cấp mất hiệu lực.
- Có thể cần **rotation client CA/trust**, thay certificate, cập nhật các thành phần control plane và kế hoạch không mất khả năng quản trị.
- Có thể dùng network containment để giảm rủi ro khẩn cấp nhưng **không** thay việc xử lý credential.
- Đổi CA sai quy trình có thể khiến kubelet/controller/admin không kết nối được API server, gây outage nghiêm trọng.

**Bài học không cung cấp lệnh tạo hoặc thay client CA/system:masters credential**, vì việc đó cần runbook riêng của đội sở hữu cluster và không thuộc một lab RBAC namespaced.

### 8.2 External authorizer, cloud IAM và API authentication

Kubernetes có thể dùng authorizer khác ngoài RBAC, và managed cluster có cloud access mapping riêng. Quyền hiệu lực đôi khi được xác định bởi **nhiều hệ thống**.

Vì vậy, incident thu hồi quyền cần kiểm tra:

- IdP/SSO account, groups, refresh/session tokens;
- cloud IAM principal và cluster access mapping;
- RoleBinding/ClusterRoleBinding;
- client cert/key được trust bởi API server;
- ServiceAccount/projected/legacy token nếu liên quan;
- quyền GitOps/CI/CD gián tiếp;
- quyền vault/break-glass lấy credential khác.

**RBAC review không tương đương tất cả lớp thu hồi quyền truy cập**. Nếu token IdP đã phát hành vẫn còn hạn, có thể phải chờ expiry hoặc dùng cơ chế issuer/provider phù hợp trong khi đã gỡ quyền tại API authorizer.

## 9. Bằng chứng thay đổi: cần ghi gì trước, trong và sau?

Một quyền được cấp rồi thu hồi đúng kỹ thuật nhưng không có log/bằng chứng khiến việc kiểm toán sau này khó trả lời ai đã làm gì, có phê duyệt không, và quyền đã hết chưa.

### 9.1 Tối thiểu cần ghi lại

**Trước thay đổi:**

- Change/incident ID, mục tiêu, owner, người phê duyệt, người thực hiện.
- Cluster/context/namespace (metadata không bí mật theo chính sách).
- Principal thực và nguồn identity, group membership liên quan.
- Manifest RBAC hiện tại, grant đang cấp, kết quả kiểm tra action trước thay đổi.
- Scope/verb/resource/subresource, mức rủi ro và lý do cần quyền.
- Rollback/revocation plan, thời hạn và người chịu trách nhiệm.

**Trong thay đổi:**

- Git PR/commit hoặc change record được duyệt, diff manifest đã scrub.
- Thời điểm bắt đầu/kết thúc, phiên đặc quyền/PAM/vault access.
- Kết quả áp thay đổi, events/audit records phù hợp.
- Các thao tác quan trọng và lý do, kể cả extension/đổi phạm vi nếu có.
- Tín hiệu sức khỏe hệ thống trước/sau (Pod Ready, API availability) khi liên quan incident.

**Sau thay đổi:**

- Thao tác thu hồi, ai làm, thời điểm UTC.
- Kết quả xác minh RBAC/identity hiệu lực đã giảm.
- Xác nhận GitOps/Helm không tạo lại binding cũ.
- Credential/session rotation hoặc offboarding tại issuer (nếu cần).
- Kết quả kiểm tra dịch vụ không bị ảnh hưởng, rollback/chốt risk.
- Link đến audit evidence và thời hạn lưu theo chính sách tổ chức.

### 9.2 Bằng chứng nào có giá trị, bằng chứng nào chưa đủ?

| Bằng chứng | Chứng minh được | Chưa chứng minh |
|---|---|---|
| Git PR có reviewer và commit hash | Một bản manifest/ý định thay đổi được review. | Cluster đã áp đúng, không có drift. |
| `kubectl diff` trước apply | Khác biệt dự kiến giữa manifest và API object trong một số phạm vi. | Authorization effective đã thay hay controller đã reconcile. |
| `kubectl get rolebinding -o yaml` | Binding hiện tại tồn tại/có subject và roleRef nào. | Đây là nguồn grant duy nhất hoặc token đã revoke. |
| `kubectl auth can-i ...` | Quyết định authorizer cho action/scope/caller tại một thời điểm. | Toàn bộ quyền trong mọi scope, hoặc không thể leo thang gián tiếp. |
| Audit event request/change | Requester, verb/resource, thời gian và response theo audit policy. | Không có request ngoài khoảng log hoặc ngoài pipeline audit. |
| IdP session revoke record | Nguồn danh tính đã thực hiện thao tác revoke phù hợp. | Mọi token đã phát hành tức thì không còn hợp lệ. |
| RoleBinding không còn trong API | Object grant cụ thể đã xóa. | Không còn binding/authorizer khác cấp cùng quyền. |
| Bằng chứng can-i sau revoke = no | Action đã hỏi không được phép ở thời điểm test. | Tất cả access của principal ở mọi cluster đã thu hồi. |

**Quy tắc:** không ghi bằng chứng ở mức độ mạnh hơn phép kiểm chứng thực tế. Nếu chỉ kiểm tra namespace `review-lab`, không ghi “principal đã bị thu hồi toàn cluster”.

### 9.3 Mẫu bản ghi thay đổi đã khử bí mật

```yaml
changeId: CHG-EXAMPLE-ONLY
environment: lab
clusterRef: training-cluster
namespace: review-lab
requesterRef: incident-or-change-owner
subject:
  kind: ServiceAccount
  namespace: review-lab
  name: review-reader
authorization:
  resource: pods/log
  verb: get
  scope: namespace
grant:
  binding: temporary-pod-diagnostics
  role: pod-diagnostics
  mechanism: RoleBinding
approval:
  reference: APPROVAL-REDACTED
  scopeReviewed: true
  requestedExpiryUtc: REPLACE_WITH_APPROVED_RFC3339_TIME
verification:
  before: "not allowed, if impersonation test was authorized"
  during: "allowed, if impersonation test was authorized"
  after: "not allowed, if no other grants exist"
  evidenceRefs:
    - AUDIT_EVENT_ID_PLACEHOLDER
    - GIT_COMMIT_ID_PLACEHOLDER
closure:
  revoked: true
  gitSourceAligned: true
  reviewerRef: REVIEWER_ID_PLACEHOLDER
```

Đây là **mẫu học tập**, không phải hệ thống evidence storage tự động. Các trường `verification` chỉ là **kết quả ví dụ có điều kiện**, phải thay bằng kết quả thật đã được kiểm chứng, và nếu không có quyền kiểm chứng thì ghi `not-verified` chứ không điền “no” cho đẹp.

### 9.4 Nguồn audit và mức độ nhạy cảm

Kubernetes audit policy có các mức như:

- `None`: không ghi audit cho request phù hợp rule.
- `Metadata`: ghi metadata request (requester, verb, resource, timestamp...) theo cấu hình.
- `Request`: có thể bao gồm **request body**.
- `RequestResponse`: có thể bao gồm request và response body.

**Không tự bật audit `RequestResponse` trên toàn cluster để điều tra một RoleBinding**: dữ liệu trả về có thể bao gồm Secrets, token, cấu hình nhạy cảm, log hoặc PII, làm tăng rủi ro và chi phí lưu trữ. Audit policy phải do đội security/platform thiết kế với redaction, RBAC, retention và bảo vệ sink.

Không khẳng định mọi API request đều chắc chắn được ghi: phụ thuộc audit policy, backend, pipeline health, retention và clock synchronization.

### 9.5 Tính nguyên vẹn, thời gian và chain of custody

Một bản evidence tốt cần:

1. Timestamp UTC nhất quán, xác định được cluster và actor.
2. Request/incident ID để liên kết ticket, PR, vault session và audit events.
3. Giới hạn quyền đọc/chỉnh sửa evidence, có audit người truy cập evidence.
4. Retention/archival và deletion theo chính sách pháp lý/tổ chức.
5. Chống sửa đổi tùy tiện hoặc cơ chế phát hiện sửa đổi (immutable storage, hash/signature nơi phù hợp).
6. Redact Secrets/JWT/private key; lưu tham chiếu chứ không lưu giá trị bí mật.
7. Phân biệt **evidence trực tiếp** (API audit/RBAC status) với **giải thích của người thực hiện**.
8. Sau hậu kiểm, đánh dấu kết quả còn thiếu thay vì ghi “thành công toàn diện” khi chưa đủ quan sát.

**Không tự tạo fake audit evidence từ YAML ví dụ.** Manifest ở phần 9 là cấu trúc học tập, không phải chứng cứ đã xảy ra một thay đổi.

## 10. Phân biệt nguồn chân lý GitOps với tình trạng hiện tại trong cluster

Một team dùng Argo CD, Flux, Helm hoặc Terraform có thể có hai “sự thật” khác nhau:

- **Desired state ở Git/IaC:** manifest RoleBinding/ClusterRoleBinding mà controller dự kiến sẽ áp.
- **Live state trong Kubernetes API:** object hiện tại mà authorizer đang sử dụng.

Và có lớp thứ ba:

- **Authorization decision thực tế:** bao gồm tất cả binding, group identity, authorizers, cache/cấu hình đang có hiệu lực.

### 10.1 Khi xóa binding thủ công mà quyền quay trở lại

Ví dụ:

1. Git còn `RoleBinding emergency-access`.
2. SRE dùng `kubectl delete rolebinding emergency-access`.
3. GitOps controller phát hiện drift và **recreate binding**.
4. Principal lại có quyền cũ.

Do đó quy trình thu hồi phải:

- thay đổi **nguồn chân lý** hoặc dùng cơ chế break-glass override được chính GitOps policy cho phép;
- kiểm tra sync status, audit và manifest mới;
- xác minh lại quyền sau một khoảng reconcile phù hợp;
- lưu evidence về việc quyền đã không bị khôi phục;
- tránh tắt toàn bộ GitOps controller trừ khi runbook incident cho phép và hiểu tác động.

### 10.2 Quy trình thay đổi chuẩn

```mermaid
flowchart LR
    P["Đề xuất PR/ticket<br/>subject + quyền + lý do"] --> D["Diff + review + policy check"]
    D --> A["Approval theo mức rủi ro"]
    A --> APPLY["Áp qua GitOps/approved path"]
    APPLY --> V["Live RBAC + can-i/audit"]
    V --> CLOSE["Record bằng chứng / owner / next review"]
    CLOSE --> EXP["Đến hạn hoặc hết nhu cầu:<br/>PR revoke + verify"]
```

Ở môi trường có áp chế GitOps, một thao tác khẩn cấp bằng `kubectl` có thể được phép tạm thời theo break-glass; nhưng ngay sau đó phải cập nhật/ghi nhận nguồn mong muốn để tránh drift kéo dài.

### 10.3 `roleRef` bất biến và rủi ro sửa role dùng chung

Không thể coi thay đổi `RoleBinding.roleRef` như một `patch` tùy tiện trên live object: trường này **bất biến** trong API RBAC. Nếu muốn chuyển RoleBinding sang Role khác, có thể phải xóa và tạo lại binding mới theo change procedure.

Còn khi sửa **Role/ClusterRole được nhiều binding tham chiếu**, quyền của **mọi subject được gắn** có thể thay đổi đồng thời. Rà soát blast radius bằng cách tìm tất cả bindings dùng role đó, không chỉ ticket yêu cầu một team.

## 11. Lab: rà soát, cấp quyền tạm và thu hồi trong namespace riêng

> **Giới hạn an toàn:** chỉ chạy trên cluster lab được phép, namespace `review-lab` riêng. Lab tạo đúng **1 ServiceAccount, 2 Role và 2 RoleBinding**; không tạo token/Pod, không yêu cầu `cluster-admin` và không đọc Secret. Tài nguyên khẩn cấp chỉ cấp thêm `get pods/log` trong namespace lab, để minh họa bước cấp–thu. **Không cần đọc log của ứng dụng thật**, vì log có thể chứa thông tin nhạy cảm.

### 11.1 Bước 1 — Kiểm tra context và quyền ghi

```bash
kubectl config current-context
kubectl config get-contexts
kubectl auth whoami

kubectl get namespace review-lab
kubectl auth can-i create serviceaccounts -n review-lab
kubectl auth can-i create roles -n review-lab
kubectl auth can-i create rolebindings -n review-lab
kubectl auth can-i delete rolebindings -n review-lab
```

Nếu namespace chưa tồn tại và bạn có quyền tạo **trên cluster lab**:

```bash
# LỆNH GHI; chỉ khi cluster đã được xác nhận là lab.
kubectl create namespace review-lab
```

Nếu thiếu quyền tạo namespace, dùng namespace lab do platform cấp, không mượn `kube-system` hay namespace production. Trước khi áp, kiểm tra các RoleBindings đã tồn tại để tránh trùng tên/subject.

### 11.2 Bước 2 — Quyền nền: ServiceAccount chỉ được đọc metadata Pod

Lưu tệp `review-baseline.yaml`:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: review-reader
  namespace: review-lab
  labels:
    app.kubernetes.io/part-of: rbac-review-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-metadata-reader
  namespace: review-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: review-reader-baseline
  namespace: review-lab
subjects:
  - kind: ServiceAccount
    name: review-reader
    namespace: review-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-metadata-reader
```

Quan sát:

- `get/list pods` cho metadata, **không** `get pods/log`.
- `RoleBinding` chỉ trong `review-lab`.
- Pod/ServiceAccount khác không được gắn chủ động bởi manifest này.
- Không cấp quyền `get/list secrets` hoặc ClusterRoleBinding.
- Không có một token được mint trong bài; chính sách cấp quyền độc lập với việc có token.

Kiểm tra trước khi tạo:

```bash
kubectl apply --dry-run=server -f review-baseline.yaml
kubectl diff -f review-baseline.yaml

# LỆNH GHI, trong namespace lab đã được duyệt.
kubectl apply -f review-baseline.yaml

kubectl get serviceaccount review-reader -n review-lab
kubectl get role pod-metadata-reader -n review-lab
kubectl get rolebinding review-reader-baseline -n review-lab
```

Lệnh `kubectl diff` có thể trả exit code 1 nếu có thay đổi dự kiến. Server dry-run **không kiểm tra toàn bộ grant hiệu lực** hay quyền GitOps sẽ áp lại sau đó.

### 11.3 Bước 3 — Ghi nhận trạng thái quyền trước khi cấp tạm

Khi được quyền **impersonate** ServiceAccount trong lab:

```bash
kubectl auth can-i list pods \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get secrets \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab
```

**Kỳ vọng trong lab không có grant khác:** `yes` cho list pods, `no` cho get pods/log, `no` cho get secrets.

Nhưng nếu caller không được phép impersonate, kết quả có thể là `Forbidden` do **caller** bị chặn. Trong trường hợp này:

- ghi `VALIDATION_NOT_PERMITTED: impersonation denied` vào bản ghi lab;
- đọc Role/RoleBinding và giải thích phạm vi **theo manifest**, không tuyên bố đã kiểm chứng quyền hiệu lực;
- không xin thêm quyền `impersonate`/`cluster-admin` và không dùng token thật chỉ để làm lab;
- owner/platform có thể thực hiện kiểm thử authorization bằng công cụ được cấp phép.

Ngoài ra, các binding khác trong cluster có thể cấp cùng quyền; không tự kết luận `no` là kết quả bắt buộc trên mọi cluster.

### 11.4 Bước 4 — Chuẩn bị Role cho nhu cầu chẩn đoán tạm thời

Lưu `review-emergency-role.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-diagnostics
  namespace: review-lab
  labels:
    app.kubernetes.io/part-of: rbac-review-lab
rules:
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
```

**Ý nghĩa:** cho phép truy vấn subresource log của Pod trong **namespace review-lab**; không tự cấp `exec`, `get secrets`, `create pods` hay quyền toàn cluster.

**Nhắc lại rủi ro:** log có thể chứa token/PII trong môi trường thật; chỉ cấp quyền này cho đúng owner/scope, và không dùng Role rộng hơn khi mục tiêu chỉ là mô phỏng một emergency grant.

Kiểm tra và tạo Role:

```bash
kubectl apply --dry-run=server -f review-emergency-role.yaml

# LỆNH GHI trong lab.
kubectl apply -f review-emergency-role.yaml
kubectl get role pod-diagnostics -n review-lab -o yaml
```

Tại bước này chưa có RoleBinding gắn Role, nên bản thân Role **chưa cấp quyền** cho SA.

### 11.5 Bước 5 — Cấp tạm qua RoleBinding có ID/expiry metadata

Trước khi tạo binding, giả định đã có ticket và phê duyệt cho lab. Lưu `review-emergency-binding.yaml`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: temporary-pod-diagnostics
  namespace: review-lab
  labels:
    app.kubernetes.io/part-of: rbac-review-lab
    access.example.test/purpose: emergency-diagnostics
  annotations:
    access.example.test/change-id: REPLACE_WITH_APPROVED_CHANGE_ID
    access.example.test/expires-at: REPLACE_WITH_APPROVED_RFC3339_EXPIRY
    access.example.test/owner: REPLACE_WITH_APPROVED_OWNER_REFERENCE
subjects:
  - kind: ServiceAccount
    name: review-reader
    namespace: review-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-diagnostics
```

**Phải thay** các giá trị `REPLACE_WITH_...` bằng metadata của phiên lab/ticket đã phê duyệt trước khi apply.

**Quan trọng hơn cả:** annotation `expires-at` **không tự xóa binding**. Lab này có bước thu hồi **thủ công có xác minh**. Trong production, cần controller/PAM/automation đã được tổ chức duyệt để bảo đảm thu hồi đúng giờ, kể cả khi người trực quên. Nếu chưa có cơ chế đó, ghi nhận rõ rằng hạn chỉ là **cam kết quy trình**, không phải bảo đảm kỹ thuật.

```bash
kubectl apply --dry-run=server -f review-emergency-binding.yaml
kubectl diff -f review-emergency-binding.yaml

# LỆNH GHI trong namespace lab đã được phê duyệt.
kubectl apply -f review-emergency-binding.yaml

kubectl get rolebinding temporary-pod-diagnostics -n review-lab
kubectl describe rolebinding temporary-pod-diagnostics -n review-lab
```

### 11.6 Bước 6 — Kiểm chứng quyền trong phiên, không đọc log thật

Nếu được phép impersonate:

```bash
kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get secrets \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n default
```

**Kỳ vọng khi không có grant khác:** `yes` cho logs của `review-lab`, `no` cho secrets và `no` cho logs ở `default`. Đây là **kiểm tra authorization**, không cần tạo Pod hoặc thực sự đọc nội dung log.

Lưu evidence có thời điểm:

- tài nguyên RoleBinding và namespace;
- subject danh tính được kiểm thử;
- verb/resource/subresource;
- kết quả `yes/no` hoặc ghi rõ `not verified (impersonation denied)`;
- change ID và reviewer;
- không ghi token, raw kubeconfig hay thông tin application logs.

### 11.7 Bước 7 — Thu hồi grant tạm ngay khi hết nhu cầu

**Đây là bước bắt buộc trong lab.** Sau khi xác nhận binding do bạn tạo, xóa đúng nó:

```bash
# LỆNH GHI: thu hồi riêng RoleBinding tạm, không đụng Role nền.
kubectl delete rolebinding temporary-pod-diagnostics \
  -n review-lab

# Xác nhận binding không còn trong live state:
kubectl get rolebinding temporary-pod-diagnostics -n review-lab

# ServiceAccount và quyền nền vẫn tồn tại:
kubectl get serviceaccount review-reader -n review-lab
kubectl get rolebinding review-reader-baseline -n review-lab
```

Nếu có quyền impersonate, kiểm tra lại:

```bash
kubectl auth can-i get pods --subresource=log \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab

kubectl auth can-i list pods \
  --as=system:serviceaccount:review-lab:review-reader \
  -n review-lab
```

**Kỳ vọng khi không có grant khác:** `no` cho logs, `yes` cho list pods. Không coi việc Role `pod-diagnostics` vẫn còn là quyền được cấp: **Role chỉ mô tả rules, cần binding tới subject để tạo grant**.

**Cảnh báo GitOps:** nếu tệp binding vẫn nằm trong đường được GitOps reconcile thì nó có thể xuất hiện trở lại. Với môi trường GitOps, cần **gỡ binding khỏi nguồn chân lý** theo thủ tục đã phê duyệt và xác nhận sync trạng thái; không dùng một lần `kubectl delete` làm bằng chứng kết thúc phiên.

### 11.8 Bước 8 — Dọn lab có kiểm soát

Chỉ xóa các tài nguyên bạn đã tạo trong namespace lab:

```bash
kubectl delete rolebinding temporary-pod-diagnostics \
  -n review-lab --ignore-not-found
kubectl delete rolebinding review-reader-baseline \
  -n review-lab --ignore-not-found

kubectl delete role pod-diagnostics \
  -n review-lab --ignore-not-found
kubectl delete role pod-metadata-reader \
  -n review-lab --ignore-not-found

kubectl delete serviceaccount review-reader \
  -n review-lab --ignore-not-found
```

Không xóa namespace nếu được chia sẻ, không xóa `default` ServiceAccount, không tạo/xóa ClusterRoleBinding hoặc sửa binding production. Nếu lab được quản lý GitOps, dọn tại nguồn manifests trước.

### 11.9 Ma trận kết quả kiểm thử kỳ vọng

| Giai đoạn | Có RoleBinding nền? | Có RoleBinding tạm? | `list pods` | `get pods/log` |
|---|---|---|---|---|
| Sau khi tạo nền | Có | Không | Yes | No |
| Sau khi cấp tạm | Có | Có | Yes | Yes |
| Sau khi thu hồi tạm | Có | Không | Yes | No |
| Sau khi dọn hoàn toàn | Không | Không | Không còn grant từ lab | Không còn grant từ lab |

Bảng giả định **không có binding/authorizer khác** cho subject. Nếu kết quả thực tế khác, **điều tra** nguồn quyền thay vì sửa bảng evidence để khớp lý thuyết.

## 12. Thu hồi quyền khẩn cấp và kiểm chứng thật sự

### 12.1 Thu hồi grant khác thu hồi credential

Khi xóa RoleBinding cấp quyền `pods/log`:

- Subject ServiceAccount/human vẫn có thể **authentication** thành công.
- Quyền `pods/log` do binding đó cấp không còn.
- Một RoleBinding/ClusterRoleBinding khác vẫn có thể cấp cùng hành động.
- Các request đã thực hiện trước đó không thể “hoàn tác” chỉ bằng xóa binding.
- API authorization có thể có cache/propagation delay; không bảo đảm tuyệt đối kết quả chuyển ngay tại cùng một mili giây.
- Nếu IdP access token hoặc client certificate đã bị lộ, phải xử lý **credential tại issuer/CA** riêng.

**Mục tiêu kiểm chứng sau revoke** là: “Với danh tính/nhóm này, ở cluster/namespace này, hành động X hiện bị từ chối và những quyền nền Y còn hoạt động.” Không tuyên bố rộng hơn bằng chứng.

### 12.2 Checklist kết thúc break-glass

1. Incident đã ổn định; quyền khẩn cấp không còn cần.
2. Người chịu trách nhiệm/approver được thông báo phiên đang đóng.
3. Thu hồi RoleBinding/temporary group/PAM session theo cơ chế thực.
4. Credential được rotate/revoke nếu phiên đã cấp/tiết lộ credential tĩnh hoặc theo policy.
5. So Git/IaC với API, bảo đảm binding không xuất hiện lại.
6. Đọc audit xác định những thao tác đặc quyền trong phiên.
7. Kiểm chứng quyền vừa cấp không còn cho action/scope đã cam kết.
8. Kiểm chứng quyền nền phục vụ ứng dụng/đội vận hành không bị mất ngoài ý muốn.
9. Ghi thời điểm đóng, người xác minh độc lập và link evidence.
10. Đánh giá có sự cố cấp quyền quá rộng hoặc hành động ngoài phạm vi không.
11. Nếu không thể thu hồi đúng hạn, kích hoạt escalation và ghi ngoại lệ rủi ro có owner/expiry mới.
12. Hoàn thành post-incident review và cập nhật runbook.

### 12.3 Khi quyền vẫn hoạt động sau khi xóa binding

Đừng vội tạo một role “deny all” vì Kubernetes RBAC tiêu chuẩn **không có deny rule precedence**. Điều tra:

- Có RoleBinding khác gắn trực tiếp User/SA?
- Có binding cho Group của requester, nhất là group IdP?
- Có ClusterRoleBinding cấp cùng verb/resource?
- Role được aggregate từ ClusterRole khác?
- Có cloud access mapping/authorizer bổ sung?
- Có một kubeconfig/credential khác được dùng khi test?
- Subject giả lập thiếu group hay impersonation khác identity thật?
- GitOps/controller có recreate binding?
- Có caching/propagation delay khiến kiểm tra ngay một lần không đại diện trạng thái ổn định?
- Với cert `system:masters`, RBAC có phải tầng có thể thu hồi không?

**Không sửa trực tiếp tài nguyên cluster-scoped rủi ro cao khi chưa biết nguồn grant**.

## 13. Sự cố RBAC và bằng chứng chẩn đoán

### 13.1 Ma trận triệu chứng

| Hiện tượng | Nguyên nhân khả dĩ | Kiểm chứng an toàn |
|---|---|---|
| RoleBinding tồn tại nhưng user bị 403 | Subject username/group/namespace không khớp, roleRef sai hoặc verb/resource thiếu. | `auth whoami`, RoleBinding YAML, can-i đúng action. |
| User được 403 trước khi impersonate | Caller thiếu quyền impersonate. | RBAC của caller, không kết luận quyền subject đích. |
| Quyền quay lại sau khi delete | GitOps/Helm/controller reconcile từ nguồn cũ. | Live binding sau reconcile, Git PR/sync status/audit. |
| Đã revoke một binding nhưng user còn yes | Binding khác, group, ClusterRoleBinding hoặc authorizer khác. | Kiểm kê toàn bộ grants/effective access. |
| Token bị disable tại IdP mà user vẫn truy cập | JWT đã phát hành còn TTL, cache/mapping hoặc credential khác. | Token lifetime/issuer, audit, authn config. |
| Pod cần watch nhưng Role chỉ có get/list | Thiếu verb `watch` hoặc resource/subresource khác. | can-i watch resource, code/client behavior. |
| Controller cần patch status nhưng Role patch resource chính | Thiếu quyền subresource `*/status`. | Review exact API verb/resource/subresource. |
| Xóa RoleBinding làm ứng dụng mất chức năng | Binding đang dùng thật hoặc cùng role/SA dùng chung. | App telemetry, owner, rollback, scope. |
| Log access được mở khẩn cấp lộ dữ liệu | Quá rộng hoặc log có PII/tokens. | Audit reads, DLP/scrubbing, incident process. |
| Break-glass annotation hết hạn nhưng binding còn | Không có TTL enforcement controller/automation. | RoleBinding live, owner/revoke process. |
| Client cert `system:masters` tiếp tục truy cập | Quyền vượt RBAC thông thường, cert vẫn trusted. | Platform incident runbook, CA/cert lifecycle. |
| Git PR đã merge nhưng API chưa thay | Sync chưa chạy, lỗi reconcile/admission/permissions. | GitOps health/drift và API audit/events. |
| `kubectl diff` khác dự kiến | Object bị controller chỉnh, default/admission hoặc live drift. | Diff với owner, source of truth, admission. |
| Audit thiếu sự kiện | Audit policy/sink/retention, log pipeline hỏng hoặc request không phát sinh. | Audit configuration/health, không suy không có truy cập. |
| Access review chỉ xem RoleBinding local | Bỏ sót ClusterRoleBindings và IdP group. | Scope toàn cluster + identity source. |

### 13.2 Runbook chỉ đọc khi cần rà soát quyền

```bash
kubectl config current-context
kubectl auth whoami

# Quyền hiện tại của caller:
kubectl auth can-i list pods -n review-lab
kubectl auth can-i get secrets -n review-lab
kubectl auth can-i get pods --subresource=log -n review-lab

# Grants namespace đang kiểm tra:
kubectl get roles,rolebindings -n review-lab
kubectl get rolebindings -n review-lab -o yaml

# Cluster-scope, chỉ chạy nếu có quyền:
kubectl get clusterroles
kubectl get clusterrolebindings

# Xem chi tiết RoleBinding cụ thể:
kubectl describe rolebinding review-reader-baseline -n review-lab
```

Nếu output YAML chứa annotation/subject nhạy cảm, **không gửi nguyên file ra ticket công khai**. Nếu `get clusterrolebindings` bị 403, dùng quy trình yêu cầu platform review thay vì tự xin quyền.

### 13.3 Giới hạn của lệnh trong việc chứng minh thu hồi

- `kubectl get rolebinding NAME` trả NotFound: binding **đó** đã mất, không nói gì về quyền khác.
- `kubectl auth can-i ...` trả `no`: action cụ thể bị từ chối **cho danh tính và request thực được kiểm tra** tại thời điểm đó.
- `kubectl auth can-i --list`: cho thông tin hữu ích nhưng không thể coi là mô hình hoàn chỉnh của mọi authorizer trong mọi cluster.
- API audit không thể chứng minh “không còn credential có thể sử dụng” nếu không có kiểm tra issuer/CA/session tương ứng.
- Trạng thái GitOps synced không chứng minh mọi admission/authorization effect tức thời nếu có các provider/caches ngoài.
- Không một lệnh riêng lẻ nào thay được access review tổng hợp theo owner, groups, cluster, credentials và threat model.

## 14. Tình huống thực tế và cách xử lý

### Tình huống A — “Cho quyền admin 15 phút” nhưng quên thu hồi

Incident kết thúc sau 12 phút, RoleBinding cấp `cluster-admin` vẫn tồn tại hai ngày vì chỉ có annotation `expires-at`.

**Phân tích:** annotation không cưỡng chế TTL; quy trình thiếu actor/automation revoke và alert quá hạn. Hành động: thu quyền ngay theo phê duyệt, kiểm tra hiệu lực, audit những thao tác trong khoảng quá hạn và cập nhật PAM/controller hoặc runbook.

### Tình huống B — Xóa RoleBinding mà quyền không mất

SA `team-a/reconciler` có một RoleBinding `read-pods` và một ClusterRoleBinding `cluster-reader`. Đội vận hành xóa RoleBinding `read-pods`, sau đó vẫn `list pods` được.

**Phân tích:** quyền từ ClusterRoleBinding vẫn tồn tại. Cần review toàn bộ nguồn grant; không kết luận API cache sai khi chưa kiểm tra.

### Tình huống C — Rò certificate quản trị cao nhất

Một private key thuộc client certificate `system:masters` bị gửi vào ticket. Người trực xóa một ClusterRoleBinding rồi báo đã revoke.

**Phân tích:** việc xóa binding không chắc hạn chế quyền của cert loại này. Kích hoạt incident response với platform/security, kiểm tra CA trust và kế hoạch rotate/containment có kiểm soát; không đổi CA bừa vì có thể làm cluster mất quản trị.

### Tình huống D — GitOps tạo lại quyền đã thu hồi

SRE xóa RoleBinding khẩn cấp, GitOps controller thấy drift và áp lại sau vài phút.

**Phân tích:** live state và desired state không đồng nhất. Thu hồi phải cập nhật Git/approved override rồi kiểm tra sync và kiểm chứng access sau reconciliation.

### Tình huống E — Nhóm IdP được mở rộng

Một RoleBinding cấp quyền namespace production cho group `release-engineers`. Một nhân viên mới được thêm vào group tại IdP nhưng RBAC YAML không thay.

**Phân tích:** quyền hiệu lực của nhân viên đã thay. Access review cần xem IdP group membership, approvals và audit, không chỉ Git diff trên cluster.

### Tình huống F — Đọc Pod log để chữa sự cố nhưng lộ token

Một người được cấp `get pods/log` trong namespace chứa app có logging header Authorization sai quy trình.

**Phân tích:** RBAC cho phép đọc log, nhưng dữ liệu trong log có thể nhạy cảm. Chỉ cấp quyền vừa đủ, scrub token trên app logging, giới hạn nơi lưu bằng chứng, đánh giá credential exposure theo incident policy.

### Tình huống G — Người tạo Pod không có RoleBinding admin

User chỉ có `create pods` trong namespace chứa ServiceAccount đặc quyền; có khả năng khởi chạy workload dùng SA đó.

**Phân tích:** quyền gián tiếp có thể cho phép sử dụng token của Pod và thực hiện hành động rộng hơn. Review cả admission, quyền tạo workload, SA binding và mount Secret, không chỉ Roles trực tiếp của User.

### Tình huống H — Thu hồi quyền làm mất chức năng controller

Đội security xóa RoleBinding `watch leases` của một controller; ứng dụng mất leader election và xảy ra gián đoạn.

**Phân tích:** grant có dependency thực. Trước revoke cần owner, hành vi controller, thử staging/canary, rollback và kế hoạch đổi sang Role hẹp chứ không xóa mù quáng.

### Tình huống I — Có Git commit nhưng không có audit

Team gửi PR approved nhưng không có event chứng minh cluster đã nhận thay đổi. API object vẫn khác source.

**Phân tích:** PR là bằng chứng phê duyệt/ý định, không chứng minh triển khai. Kiểm tra GitOps sync, API status và audit pipeline, ghi rõ gap nếu không thể xác minh.

### Tình huống J — Break-glass SSO bị lỗi

Sự cố IdP khiến SRE không thể đăng nhập; công ty có credential offline trong vault, nhưng không ai biết quy trình và người sở hữu CA.

**Phân tích:** break-glass phải được diễn tập trước, có owner/approver/escrow/rotation và rollback. Không tự tạo một admin token tĩnh mới khi đang mất quyền bình thường nếu không có chính sách và khả năng kiểm soát.

### Tình huống K — Tất cả RoleBindings được xóa, user vẫn có quyền

Một người dùng đang có ClusterRoleBinding theo group hoặc quyền đặc biệt do client cert. Chỉ kiểm kê RoleBinding namespace sẽ bỏ sót.

**Phân tích:** quyền hiệu lực là kết quả tổng hợp từ tất cả authorizers/subjects. Cần mở rộng review ra cluster-scope, identity mapping và credentials độc lập.

### Tình huống L — Kiểm thử giả lập user trả `Forbidden`

SRE chạy `kubectl auth can-i list pods --as=staff@example.test` nhưng không có quyền impersonate.

**Phân tích:** kết quả có thể chỉ phản ánh caller không được phép impersonate; không được ghi bằng chứng “staff không còn quyền”. Nhờ chủ thể phù hợp hoặc đội có quyền xác minh.

### Tình huống M — Role aggregate bị thay từ CRD operator

Một operator thêm ClusterRole có nhãn aggregation vào role được dùng cho nhiều team; quyền mới xuất hiện dù RoleBindings không đổi.

**Phân tích:** review rules sau aggregation và policy cho người được sửa ClusterRole/labels; giám sát change audit của role nguồn.

### Tình huống N — Credential đã bị revoke nhưng còn quyền GitOps

Nhân viên rời tổ chức không đăng nhập Kubernetes API trực tiếp được nữa, nhưng vẫn có quyền merge manifest làm GitOps controller cấp RoleBinding mới.

**Phân tích:** thu hồi trực tiếp chưa loại bỏ đường tác động gián tiếp. Access review cần cả quyền repo/CI/approval, secret store, deployment service identities.

## 15. Quy trình mẫu cho production

### 15.1 Trước khi cấp một quyền mới

1. Xác nhận cluster/context và namespace.
2. Xác định principal từ IdP/ServiceAccount, các group thực.
3. Xác định action/verb/resource/subresource/API group chính xác.
4. Chọn phạm vi hẹp nhất: RoleBinding namespaced nếu đủ.
5. Phân tích quyền gián tiếp và data sensitivity.
6. Đánh giá có cần admin/bind/escalate/impersonate không; nếu có, nâng mức phê duyệt.
7. Review manifest/diff/owner/expiry/revoke.
8. Kiểm tra RBAC/binding hiện có, tránh cấp trùng/quá rộng.
9. Test trên staging hoặc isolated lab nếu khả thi.
10. Triển khai theo GitOps/approved change path.
11. Xác minh hành động cần thiết được phép và hành động ngoài phạm vi bị từ chối.
12. Lưu evidence và lên lịch review/thu hồi.

### 15.2 Khi bắt buộc break-glass

1. Kích hoạt incident ID và mức độ.
2. Ghi lí do quyền thường không đủ và phạm vi cần sửa.
3. Xác định actor/approver, account riêng, thời hạn thực.
4. Chọn phương án privilege tối thiểu có thể chữa lỗi.
5. Kích hoạt telemetry/audit; giới hạn nguồn credential theo chính sách.
6. Áp grant/session đã được duyệt, test action hợp lệ.
7. Thực hiện đúng thao tác phục hồi cần thiết, tránh khám phá ngoài phạm vi.
8. Thu hồi ngay khi xong hoặc khi hết hạn, theo cơ chế đã định.
9. Kiểm chứng không có quyền dư, không bị GitOps tái tạo.
10. Rotate/revoke credential nếu cần; hậu kiểm và lưu chứng cứ.

### 15.3 Sau thay đổi hoặc khi đóng sự cố

1. So kết quả thực với change ticket.
2. Thu hồi mọi quyền tạm, ghi actor/time.
3. Kiểm tra actions nhạy cảm cụ thể sau revoke.
4. Kiểm tra các nguồn grant khác và IdP/cloud group.
5. Xác nhận workload không bị lỗi do thu quyền.
6. So desired Git state với live state.
7. Bảo đảm audit evidence không chứa token/Secret.
8. Ghi exceptions chưa giải quyết với owner/risk/next action.
9. Đóng incident/change có reviewer độc lập.
10. Cập nhật mẫu role/runbook để giảm nhu cầu break-glass trong tương lai.

## 16. Câu hỏi ôn tập và bài tập áp dụng

### 16.1 Câu hỏi

1. Vai trò của authentication khác authorization thế nào?
2. Role, ClusterRole, RoleBinding và ClusterRoleBinding khác nhau ở điểm nào?
3. Vì sao một RoleBinding tham chiếu ClusterRole không đồng nghĩa quyền toàn cluster?
4. Một ServiceAccount ở namespace A có thể được RoleBinding namespace B tham chiếu không?
5. `apiGroups: [""]` nghĩa là gì?
6. Quyền `get pods` có tự bao gồm `get pods/log` không?
7. Vì sao `RoleBinding` không có một rule deny ưu tiên?
8. Xóa một RoleBinding có chắc làm `kubectl auth can-i` chuyển từ yes sang no không?
9. User nhận quyền từ group IdP, làm thế nào nhận ra quyền vừa tăng dù YAML cluster không đổi?
10. `kubectl auth whoami` cung cấp thông tin gì?
11. `kubectl auth can-i --as` có thể báo Forbidden vì lý do gì?
12. Vì sao một lần `kubectl auth can-i --list` chưa phải kiểm toán quyền hoàn chỉnh?
13. `SelfSubjectAccessReview` khác `SubjectAccessReview` ra sao?
14. `RoleBinding.roleRef` có cập nhật tùy ý sau khi tạo không?
15. Nguy cơ từ wildcard `resources/verbs/apiGroups: ["*"]` là gì?
16. Quyền `create pods` có thể tạo rủi ro leo thang gián tiếp nào?
17. Vì sao quyền `get/list secrets` phải được phân loại cao?
18. Các verbs `escalate`, `bind`, `impersonate` nhạy cảm ở đâu?
19. Ai cần review quyền mint `serviceaccounts/token`?
20. ClusterRole aggregation có thể thay đổi quyền mà RoleBinding không đổi không?
21. Break-glass phù hợp cho loại sự cố nào?
22. Vì sao không nên dùng một admin kubeconfig chung cho người và CI?
23. Một annotation `expires-at` có tự thu hồi quyền không?
24. Nếu team không có automation TTL, cần thực hiện điều gì để bảo đảm phiên kết thúc?
25. Phải ghi bằng chứng gì trước khi cấp quyền khẩn cấp?
26. Sau khi cấp, cần kiểm chứng những hành động nào ngoài action mong muốn?
27. Sau revoke, vì sao cần kiểm tra GitOps sync?
28. Nếu break-glass credential là client cert `system:masters`, có thể chỉ xóa RoleBinding để thu hồi không?
29. Rủi ro khi tự đổi CA client production là gì?
30. Xóa RoleBinding có vô hiệu hóa OIDC token đã cấp không?
31. Một token IdP đã bị disable account có thể vẫn hợp lệ đến khi hết hạn không?
32. Audit mức `RequestResponse` có thể làm lộ loại dữ liệu nào?
33. Vì sao không dùng bằng chứng từ ticket thay cho API trạng thái thực?
34. `kubectl diff` chứng minh điều gì, chưa chứng minh điều gì?
35. Kết quả `can-i no` cho một namespace có chứng minh mất quyền mọi cluster không?
36. Trong lab, quyền nền và quyền tạm khác nhau ở resource/subresource nào?
37. Vì sao Role `pod-diagnostics` tự nó chưa cấp quyền cho ServiceAccount?
38. Nếu can-i cho `pods/log` vẫn yes sau xóa binding tạm, nên điều tra gì?
39. Khi xóa binding, quyền `list pods` nền có cần tiếp tục tồn tại không?
40. Vì sao không cần mint token ServiceAccount trong lab rà soát?
41. Bản ghi evidence nên có những định danh nào?
42. Bằng chứng không chứa secret cần được bảo vệ/retention ra sao?
43. Tại sao thiếu audit event không chắc chắn đồng nghĩa không có request?
44. Làm sao xử lý nếu người trực không có quyền `get clusterrolebindings`?
45. Reviewer nên xem cả quyền Git repo/CI ở điểm nào?
46. Có thể xảy ra RoleBinding bị tạo lại sau khi `kubectl delete` không?
47. Cần xử lý thế nào nếu quyền khẩn cấp không thể thu hồi đúng giờ?
48. Vì sao bảo vệ credential khác với thu quyền RBAC?
49. Vì sao chọn chỉ đọc log không có nghĩa dữ liệu hoàn toàn không nhạy cảm?
50. Các bước xác minh cuối cùng trước khi đóng một phiên break-glass?

**Đáp án tóm tắt:**

1. Authentication xác định identity; authorization quyết định hành động được phép. 2. Role/RoleBinding namespaced, ClusterRole/ClusterRoleBinding cluster-scoped; scope cấp quyền phụ thuộc binding. 3. RoleBinding giữ phạm vi namespace. 4. Có, subject ghi namespace của SA. 5. Core API group. 6. Không, `pods/log` là subresource. 7. RBAC chuẩn cộng các grants phù hợp, không có deny precedence. 8. Không, có thể còn grant khác. 9. Kiểm tra group membership/IdP và subject mappings. 10. UserInfo hiện tại khi được hỗ trợ. 11. Caller thiếu impersonate. 12. Không bao quát mọi authorizer/đường quyền gián tiếp. 13. Chính caller vs subject giả định có quyền review phù hợp. 14. Không, cần quy trình thay binding. 15. Quyền rộng, có thể gồm API mới. 16. Chạy Pod dùng SA/Secret đặc quyền. 17. Đọc credentials nhạy cảm. 18. Có thể vượt/cấp/giả danh quyền cao. 19. Đội security/platform, theo scope subject. 20. Có. 21. Sự cố nghiêm trọng khi quyền thường không đủ. 22. Khó audit/revoke, blast radius lớn. 23. Không. 24. Người/automation được phân công thu hồi thật và xác minh. 25. Incident ID, owner, approver, scope, baseline, rollback/expiry. 26. Các hành động ngoài scope phải từ chối. 27. GitOps có thể tái tạo binding. 28. Không đáng tin; phải xử lý cert/CA. 29. Mất truy cập control plane, ảnh hưởng clients. 30. Không, chỉ authz grant. 31. Có tùy token/issuer. 32. Request/response bodies gồm Secrets/PII/token. 33. Ticket chỉ phản ánh ý định/approval. 34. Diff dự kiến, không chứng minh effective authz. 35. Không. 36. Nền `pods get/list`, tạm `pods/log get`. 37. Thiếu RoleBinding. 38. Các binding/authorizer khác, GitOps, impersonation assumptions. 39. Có, nếu chỉ revoke phần tạm. 40. Vì chỉ cần kiểm tra RBAC theo quyền impersonation đã được phép hoặc đọc manifest. 41. Change ID, principal, grant, verb, namespace, timestamps, reviewer. 42. Kho bảo vệ, retention và integrity theo chính sách. 43. Audit policy/backend thiếu hoặc request không phát sinh. 44. Nhờ platform review, không tự nâng quyền. 45. Khi kiểm kê các đường ảnh hưởng gián tiếp tới production. 46. Có. 47. Escalate và ghi ngoại lệ có owner/thời hạn thật. 48. Credential có thể còn xác thực sau khi RBAC grant mất. 49. Logs có thể chứa secrets/PII. 50. Revoke, verify effective access, source Git, credential nếu cần, audit và owner closure.

## Tài liệu tham khảo chính thức

- [Kubernetes: RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Roles, ClusterRoles, Bindings, quyền đặc biệt, tổng hợp ClusterRole và ràng buộc cấp quyền.
- [Kubernetes: RBAC Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — least privilege, service accounts, escalation và giới hạn việc cấp quyền.
- [Kubernetes: Authentication](https://kubernetes.io/docs/reference/access-authn-authz/authentication/) — user identity, OIDC, client cert, ServiceAccount và group đặc biệt.
- [Kubernetes: Authorization Overview](https://kubernetes.io/docs/reference/access-authn-authz/authorization/) — quy trình authorization, authorizers và SubjectAccessReview.
- [Kubernetes: Auditing](https://kubernetes.io/docs/tasks/debug/debug-cluster/audit/) — audit policy, mức độ metadata/request/response và backend lưu dấu vết.
- [Kubernetes: Service Accounts](https://kubernetes.io/docs/concepts/security/service-accounts/) — workload identity và projected token.
- [Kubernetes: Configure Service Accounts for Pods](https://kubernetes.io/docs/tasks/configure-pod-container/configure-service-account/) — cách workload sử dụng danh tính và token.
- [Kubectl: kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — xác minh authorization theo verb/resource/namespace.
- [Kubectl: kubectl auth whoami](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_whoami/) — danh tính được nhận ở request hiện tại.
- [Kubernetes: kubeconfig](https://kubernetes.io/docs/concepts/configuration/organize-cluster-access-kubeconfig/) — cách client cấu hình credential và context.
- [Kubernetes: Admission Controllers](https://kubernetes.io/docs/reference/access-authn-authz/admission-controllers/) — cơ chế admission sau authorization trong các tình huống tạo/sửa workload.
- [Kubernetes: API Access Control Good Practices](https://kubernetes.io/docs/concepts/security/rbac-good-practices/) — nguyên tắc quản trị RBAC theo rủi ro.

## Kết luận

**Rà soát RBAC hiệu quả không dừng ở việc liệt kê RoleBinding: phải xác định quyền hiệu lực của đúng danh tính, đúng action/resource/subresource/namespace, kể cả group IdP, ClusterRoleBinding, aggregation và quyền gián tiếp.** Break-glass chỉ an toàn khi có **nhiệm vụ khẩn cụ thể, approver/owner, phạm vi tối thiểu, cơ chế thực thi thời hạn, audit và bước thu hồi được kiểm chứng**; annotation `expires-at` tự nó không làm quyền hết hiệu lực. **Bằng chứng** cần chứng minh cả **phê duyệt/ý định**, **trạng thái live**, **kết quả authorization** và **đóng phiên/thu hồi**, lưu có kiểm soát và không chứa Secret, token hay private key. Trong cluster quản lý bằng GitOps, phải sửa **nguồn trạng thái mong muốn** nếu không binding có thể quay lại. Với credential quản trị nhóm `system:masters` hoặc các phương thức xác thực đặc biệt, **RBAC revoke có thể không đủ**; cần runbook identity/CA/control plane và incident response phù hợp. Kết hợp nguyên tắc least privilege, thực hành lab có giới hạn, kiểm tra trước–sau và hậu kiểm sẽ giúp triển khai, giám sát và khắc phục sự cố Kubernetes an toàn, có khả năng giải trình và bám sát trạng thái mong muốn.
