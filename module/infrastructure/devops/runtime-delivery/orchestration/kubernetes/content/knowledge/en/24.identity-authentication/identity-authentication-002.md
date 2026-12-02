# Luồng xác thực, phân quyền và admission khi gửi yêu cầu API

## 1. Một lệnh `kubectl` đi qua những cổng kiểm soát nào?

Giả sử một lập trình viên đã kết nối được tới Kubernetes cluster bằng kubeconfig và chạy:

```bash
kubectl --context LAB_CONTEXT -n orders get pods
```

Hoặc một container chạy trong cluster dùng ServiceAccount token để gọi Kubernetes API:

```text
GET /api/v1/namespaces/orders/pods
Authorization: Bearer <token>
```

Yêu cầu không được gửi trực tiếp tới etcd hay kubelet để tự lấy dữ liệu. Nó đến **kube-apiserver**, cổng điều khiển Kubernetes API. Trước khi kết quả được trả về hoặc một tài nguyên được tạo/sửa, API server cần trả lời các câu hỏi khác nhau:

1. **Xác thực (authentication):** bên gửi yêu cầu là ai? Chứng chỉ, bearer token hay cơ chế xác thực nào hợp lệ?
2. **Phân quyền (authorization):** danh tính vừa được xác thực có được thực hiện hành động này trên resource, namespace, subresource cụ thể không?
3. **Admission:** với những thao tác có liên quan, object hoặc yêu cầu sau khi được phân quyền có đáp ứng chính sách tạo/sửa/xóa hay không, và có cần áp dụng mặc định/đột biến có kiểm soát không?
4. **Kiểm tra tính hợp lệ và xử lý nghiệp vụ API:** request có đúng schema/quy tắc API, có conflict hay không; nếu là thao tác ghi thì trạng thái được lưu và các controller tiếp tục hòa giải.

Ba bước **authentication**, **authorization** và **admission** giải quyết ba vấn đề khác nhau. Một bearer token hợp lệ không có nghĩa được xem Secret; được RBAC cho phép tạo Pod không có nghĩa được tạo Pod privileged; và Pod được admission chấp thuận không có nghĩa ứng dụng đã Ready hay Service có endpoint.

Bài thuộc chương **Danh tính và xác thực** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu tổng thể là hiểu Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, đồng thời thực hành triển khai, cập nhật, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn** và nguyên tắc **vận hành an toàn**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

- Diễn giải đúng chuỗi xử lý từ kết nối TLS, **authentication → authorization → admission**, cho tới API validation, persistence hoặc kết quả trả về.
- Phân biệt danh tính người dùng, group, ServiceAccount, kubeconfig context, client certificate và bearer/OIDC token.
- Viết và đọc Role, ClusterRole, RoleBinding, ClusterRoleBinding theo nguyên tắc **quyền tối thiểu**.
- Giải thích tại sao `pods/log`, `pods/exec`, `secrets` và `pods` cần quyền khác nhau, và vì sao HTTP method không luôn trùng RBAC verb.
- Phân biệt Mutating Admission, Validating Admission, Pod Security Admission, ResourceQuota, LimitRange và admission webhook/policy.
- Phân tích các lỗi `401`, `403`, lỗi validation, webhook timeout và sự cố RBAC mà không nhầm chúng với lỗi workload.
- Thực hành ServiceAccount chỉ được **liệt kê Pod**, bị từ chối **liệt kê Secret**, và một Pod privileged bị **admission từ chối** trong namespace lab.

## 2. Sơ đồ xử lý yêu cầu trong kube-apiserver

### 2.1. Chuỗi logic chính

```mermaid
flowchart TD
    C["kubectl / ứng dụng / controller"] --> TLS{"Kết nối HTTPS/TLS và request hợp lệ ở mức giao thức?"}
    TLS -->|Không| TF["TLS/transport error; có thể chưa tới HTTP API"]
    TLS -->|Có| A{"Authentication: yêu cầu gắn với danh tính nào?"}
    A -->|Không xác thực được và không có anonymous access phù hợp| R401["HTTP 401 hoặc phản hồi tùy cơ chế"]
    A -->|Có danh tính / anonymous được cấu hình| Z{"Authorization: được phép verb/resource/scope?"}
    Z -->|Không| R403["HTTP 403 Forbidden"]
    Z -->|Có| M{"Thao tác cần admission?"}
    M -->|Thường không: GET/LIST/WATCH| READ["API read / watch và xử lý phản hồi"]
    M -->|Có: ví dụ CREATE/UPDATE| MUT["Mutating admission, defaulting liên quan"]
    MUT --> VAL["Validating admission: policy/webhook"]
    VAL --> V{"Validation, conflict, quota và quy tắc API hợp lệ?"}
    V -->|Không| ERR["4xx hoặc lỗi tương ứng; không commit object"]
    V -->|Có| STORE["Xử lý API và lưu trạng thái khi cần"]
    STORE --> RECON["Controller reconciliation bất đồng bộ"]
```

Sơ đồ là **mô hình giảng dạy**, không mô tả chính xác mọi hàm nội bộ của kube-apiserver. Các bước giải mã, kiểm tra cấu trúc request, defaulting, chuyển version, validation và admission có tương tác/điểm chạy chi tiết theo loại API; không nên dùng thứ tự đơn giản này để khẳng định tất cả validation chỉ diễn ra *sau* validating admission. Điều quan trọng là **authorization không thể bị admission thay thế**, và admission không được coi là bộ lọc chung cho các API read.

### 2.2. Ba câu hỏi khác nhau

| Tầng | Câu hỏi chính | Dữ liệu đầu vào | Kết quả |
| --- | --- | --- | --- |
| **Authentication** | “Ai gọi?” | Client certificate, bearer token, external identity integration, API server settings | `username`, `uid`, `groups`, `extra` hoặc lỗi |
| **Authorization** | “Được làm gì, ở đâu?” | Danh tính + verb, API group, resource/subresource, namespace/name hoặc non-resource URL | Allow, deny/no-opinion theo cấu hình authorizers |
| **Admission** | “Một yêu cầu đã được phép có đáp ứng chính sách đối tượng không?” | Operation, resource, object cũ/mới, userInfo, namespace, policy/webhook | Mutate, allow hoặc reject |

Không được viết quy trình bảo mật theo kiểu “xác thực xong là gọi API được”. Một danh tính hợp lệ chỉ cho API server biết ai đang yêu cầu; **quyền được quyết định ở bước tiếp theo**.

### 2.3. API ghi không đồng nghĩa workload phục vụ ngay

Khi yêu cầu tạo Deployment được cho phép và resource được lưu, **Deployment controller**, ReplicaSet controller, scheduler, kubelet và các thành phần khác còn phải hòa giải trạng thái mong muốn. Vì thế:

- `kubectl apply` thành công **không bảo đảm** Pod đã Running/Ready.
- Admission chấp thuận Pod **không bảo đảm** image có thể pull, PVC có thể mount hoặc scheduler có node phù hợp.
- Một request tạo Service được phép **không chứng minh** EndpointSlice đã có backend Ready.

Đây là ranh giới quan trọng giữa **kiểm soát API control plane** và **vận hành workload**.

## 3. Authentication: danh tính đến từ đâu?

### 3.1. Những cơ chế thường gặp

| Cách xác thực | Danh tính thường gặp | Ưu điểm / giới hạn |
| --- | --- | --- |
| **Client certificate (X.509)** | Subject CN thường làm username, O biểu diễn groups trong cơ chế mặc định tương ứng | Hỗ trợ mTLS client; quản lý vòng đời, CA, hạn chứng chỉ và thu hồi cần chặt chẽ |
| **Bearer token** | ServiceAccount hoặc user từ hệ thống identity | Tiện cho API client; token là credential phải giữ bí mật |
| **OIDC/JWT hoặc identity provider tích hợp** | User/group từ nhà cung cấp danh tính | Hữu ích cho SSO; mapping claims, issuer, audience, thời gian hiệu lực phải đúng |
| **Authentication webhook/proxy** | UserInfo do hệ thống xác thực được tin cậy cung cấp | Linh hoạt nhưng cần bảo vệ proxy, header, trust boundary và khả dụng |
| **ServiceAccount token** | `system:serviceaccount:<namespace>:<name>` | Danh tính workload trong cluster, nên dùng token có audience/thời hạn rõ |
| **Anonymous (khi cấu hình cho phép)** | Thường `system:anonymous`, group `system:unauthenticated` | Không nên coi là đã xác thực; quyền phải rất hạn chế |

Cluster không nhất thiết bật tất cả cơ chế trên. Tên issuer, claim mapping, chính sách certificate và anonymous access **phụ thuộc cấu hình kube-apiserver và bản phân phối**.

### 3.2. TLS server authentication không phải Kubernetes user authorization

`kubectl` thường dùng HTTPS để kết nối API server. Client cần tin cậy server certificate qua CA hoặc trust configuration đúng. Nếu CA/SAN/hostname không khớp, **TLS handshake có thể thất bại trước khi authorization diễn ra**.

Trong trường hợp dùng **client certificate**, chứng chỉ của client còn có thể cung cấp danh tính cho Kubernetes khi được API server tin cậy. Tuy nhiên:

- Kết nối HTTPS bảo vệ kênh không tự cấp quyền `list secrets`.
- Một client certificate hợp lệ cũng cần authorization.
- Không dùng `--insecure-skip-tls-verify` để “chữa RBAC”; cờ này bỏ kiểm tra danh tính server và mở đường cho tấn công trung gian.

### 3.3. Kubeconfig: context, cluster và user entry

Kubeconfig thường liên kết:

```text
context name
  ├── cluster entry: API server URL + CA / TLS settings
  ├── user entry: client cert/token/exec credential plugin
  └── namespace mặc định
```

Tên **`users[].name` trong kubeconfig là alias phía client**, không phải bằng chứng rằng API server sẽ thấy cùng username. Một `exec` credential plugin có thể lấy token từ identity provider; server nhận danh tính dựa vào credential đã được kiểm chứng, không dựa vào tên alias trong file.

Lệnh kiểm tra an toàn:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl config view --minify
```

**Không dùng `kubectl config view --raw` rồi dán output vào ticket/chat**, vì kubeconfig có thể chứa bearer token, certificate/key hoặc đường dẫn credential nhạy cảm. Chỉ chia sẻ thông tin đã lọc, không in token/private key ra terminal/log.

### 3.4. ServiceAccount là API object; User người thường không phải

ServiceAccount là tài nguyên Kubernetes **có namespace**:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: report-reader
  namespace: reports
```

Khi Pod có `serviceAccountName: report-reader`, token ServiceAccount hợp lệ có thể được dùng để gọi API server. Identity tương ứng thường có tên:

```text
system:serviceaccount:reports:report-reader
```

và nhóm như `system:serviceaccounts`, `system:serviceaccounts:reports`, `system:authenticated` trong các cấu hình phổ biến.

Ngược lại, Kubernetes **không có API resource `User` chung để tạo một con người như cách tạo ServiceAccount**. Người dùng thường được nhận diện qua client cert, OIDC hoặc external identity. **Tạo RoleBinding cho username chưa xác nhận được từ authenticator** có thể không mang lại quyền cho đúng người.

### 3.5. Projected ServiceAccount token và vòng đời credential

Kubernetes hiện đại thường cung cấp **projected, bound ServiceAccount token** cho Pod có automount token được bật. Token có thể mang audience/expiration và được kubelet tự xoay vòng. Không nên mặc định tạo Secret token tồn tại vô thời hạn theo mô hình cũ.

Một số ứng dụng **không cần gọi Kubernetes API**. Khi đó ưu tiên tắt automount:

```yaml
spec:
  automountServiceAccountToken: false
```

Nếu workload cần API access, cấp một ServiceAccount riêng với RBAC tối thiểu và audience/expiration phù hợp. Token là **bearer credential**: bên nào có token hợp lệ có thể dùng các quyền được gắn cho danh tính đó trong phạm vi token và các kiểm soát khác.

Không in token vào logs, biến môi trường debug hoặc dùng token dài hạn lưu trong Git. Nếu bị lộ credential, thực hiện quy trình thu hồi/rotate theo identity provider hoặc ServiceAccount token lifecycle; không chỉ xóa file văn bản đã ghi token.

## 4. Authorization: sau khi biết danh tính, API server kiểm tra quyền gì?

### 4.1. Request attributes và RBAC verb

Kubernetes authorization xét những thuộc tính như:

- **User/groups:** danh tính do authentication tạo ra.
- **Verb:** `get`, `list`, `watch`, `create`, `update`, `patch`, `delete`, `deletecollection`, ...
- **API group:** ví dụ `""` cho core API (Pod, Secret, Service), `apps` cho Deployment, `batch` cho Job.
- **Resource/subresource:** `pods`, `pods/log`, `pods/exec`, `deployments/scale`...
- **Namespace và resource name:** namespace của yêu cầu namespaced, tên object nếu có.
- **Non-resource URL:** ví dụ đường `/healthz` trong những cơ chế authorization hỗ trợ.

HTTP method và RBAC verb **không luôn trùng một-một**:

| Request/API operation | RBAC verb/resource thường cần | Vì sao |
| --- | --- | --- |
| `GET /api/v1/namespaces/demo/pods` | `list` trên `pods` | Đọc **collection** Pod |
| `GET /api/v1/namespaces/demo/pods/api-123` | `get` trên `pods` | Đọc **một object** |
| `kubectl get pods --watch` | `list`/`watch` tùy cách client thực hiện | Xem stream biến đổi |
| `kubectl logs pod-name` | `get` trên `pods/log` | Log là **subresource** |
| `kubectl exec ...` | Quyền trên `pods/exec`, thường `create` theo client/protocol | Exec là subresource nhạy cảm, khác đọc Pod |
| `kubectl patch deployment ...` | `patch` trên `deployments` của group `apps` | Thay resource workload |
| HPA cập nhật scale | Quyền tương ứng trên `.../scale` | Scale subresource riêng |

Quyền `get pods` **không mặc nhiên cho `get pods/log` hoặc `create pods/exec`**. Một người có thể xem Pod YAML mà không được chạy lệnh trong container hoặc đọc log chứa dữ liệu nhạy cảm.

### 4.2. Những authorizer nào có thể tồn tại?

Kubernetes có các cơ chế authorization như **RBAC**, **Node**, **ABAC** và **Webhook** tùy cấu hình. Trong phần lớn thực hành, chúng ta tập trung vào RBAC vì nó là cơ chế khai báo role/binding quen thuộc. Tuy nhiên quyết định cuối chịu ảnh hưởng **chuỗi authorizer được cấu hình**. Không mặc định “đã có RoleBinding thì chắc chắn mọi lớp authorizer ngoài RBAC đều cho qua”.

RBAC là hệ thống **cấp quyền theo rule allow**. Không có một RBAC rule “deny” để ghi đè rule allow theo priority. Quyền của một danh tính có thể được cộng từ nhiều binding hợp lệ trong scope, nên **thêm một Role ít quyền không thu hồi quyền đã cấp từ binding khác**.

### 4.3. Phạm vi Role/Binding

| Resource | Phạm vi object | Tác dụng |
| --- | --- | --- |
| **Role** | Namespaced | Tập rules cho tài nguyên trong một namespace |
| **ClusterRole** | Cluster-scoped | Tập rules có thể dùng cluster-wide hoặc được bind trong một namespace |
| **RoleBinding** | Namespaced | Cấp quyền Role hoặc ClusterRole **trong namespace của binding** đối với resource namespaced |
| **ClusterRoleBinding** | Cluster-scoped | Cấp quyền ClusterRole ở phạm vi cluster thích hợp |

**RoleBinding tới ClusterRole không đồng nghĩa ClusterRoleBinding.** Một RoleBinding nằm ở `reports` có thể dùng ClusterRole đọc Pod nhưng chỉ cấp quyền đọc Pod **trong namespace reports**, không phải mọi namespace.

### 4.4. Ví dụ Role chỉ cho đọc Pod

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: reports
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
```

Rule này **không cấp** `list secrets`, `get pods/log`, `create pods` hay quyền cấp cluster. Thêm `resources: ["*"]` hoặc `verbs: ["*"]` sẽ mở rộng quyền rất lớn, không phù hợp với nhu cầu đọc Pod đơn thuần.

Bind Role cho ServiceAccount cùng namespace:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-binding
  namespace: reports
subjects:
  - kind: ServiceAccount
    name: report-reader
    namespace: reports
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

`subjects` xác định danh tính nhận quyền; `roleRef` chỉ Role hoặc ClusterRole. Hãy luôn kiểm tra **namespace của RoleBinding**, **namespace của ServiceAccount subject** và **roleRef.kind/name**. Một RoleBinding không tự tạo ServiceAccount, và không tự chứng thực token của một user.

### 4.5. Vì sao `list secrets` là quyền nhạy cảm?

Kubernetes Secret là API object chứa dữ liệu có thể là credential, certificate hoặc token. Dữ liệu `Secret.data` thường mã hóa base64 cho biểu diễn API, **không phải encryption của nội dung**. Người được quyền `get/list secrets` có thể đọc dữ liệu nhạy cảm trong namespace được cấp.

Người có thể **tạo Pod** với quyền sử dụng một ServiceAccount hoặc mount một Secret ở cùng namespace trong cấu hình thông thường cũng có thể đạt được khả năng truy cập gián tiếp. Vì vậy chỉ rà soát `get secrets` **chưa đủ**; cần kiểm soát quyền tạo/sửa workload, RBAC, admission, namespace tenancy và chính sách sử dụng ServiceAccount.

## 5. Authorization có thể được kiểm tra thế nào?

### 5.1. `kubectl auth can-i` theo danh tính hiện tại

```bash
kubectl config current-context
kubectl --context LAB_CONTEXT auth can-i list pods -n reports
kubectl --context LAB_CONTEXT auth can-i list secrets -n reports
kubectl --context LAB_CONTEXT auth can-i create pods -n reports
kubectl --context LAB_CONTEXT auth can-i get pods/log -n reports
```

`LAB_CONTEXT` và `reports` ở đây là ví dụ, phải đổi đúng context/namespace. Các lệnh hỏi **quyền của credential trong kubeconfig hiện tại**, không hỏi tự động quyền của ServiceAccount `report-reader`.

Nếu kết quả `yes`, đó là quyết định authorization đối với hành động tương ứng tại thời điểm kiểm tra. Nó **không bảo đảm** admission sẽ cho phép object cụ thể được tạo, hoặc cluster đủ capacity để chạy Pod.

### 5.2. Không dùng `--as` nếu chưa có quyền impersonate

Có thể gặp hướng dẫn:

```bash
kubectl --context LAB_CONTEXT auth can-i list pods -n reports \
  --as=system:serviceaccount:reports:report-reader
```

Lệnh này **chỉ nên dùng trong bối cảnh đã được cho phép kiểm thử impersonation**, bởi API server phải cho phép danh tính hiện tại **impersonate** chủ thể khác. Nếu thiếu quyền, nhận `Forbidden` là đúng; không được cấp `impersonate users/groups/serviceaccounts` diện rộng để làm bài lab. Việc giả lập user/groups không đúng cũng có thể dẫn đến kết luận sai.

Trong lab mục 9, thay vì impersonate, chúng ta dùng **Pod thật mang ServiceAccount riêng** để gửi request và quan sát HTTP status. Cách đó phản ánh danh tính thực tế của workload hơn.

### 5.3. SubjectAccessReview không phải là quyền “tự cấp”

Kubernetes có các API đánh giá quyền như **SelfSubjectAccessReview** và **SubjectAccessReview**. `kubectl auth can-i` thường dựa vào API review tương ứng. Chủ thể không được tự đưa một `SubjectAccessReview` rồi làm API server cấp thêm quyền; đó là **câu hỏi đánh giá quyền**, không phải object thay đổi authorization.

Việc đánh giá quyền trên một resource/verb cụ thể cũng **không chứng minh** mọi admission policy hoặc data-plane policy cho phép thực hiện thao tác cuối cùng.

## 6. Admission: request đã được phép vẫn có thể bị chặn hoặc bị chỉnh

### 6.1. Mutating và validating admission

Admission là các cơ chế kiểm soát **object hoặc operation** sau khi request đã qua authorization. Một cách nhìn thực dụng:

- **Mutating admission:** có thể thêm/cập nhật trường đối tượng trước khi lưu, ví dụ default resource request hoặc chèn thành phần theo policy/controller.
- **Validating admission:** kiểm tra object và điều kiện tổ chức, cho phép hoặc từ chối, **không sửa object theo mục đích validating**.

Ví dụ một Pod không khai báo resource requests có thể được **LimitRanger** mặc định hóa theo `LimitRange` trong namespace. Sau khi mutation xảy ra, validating admission có thể kiểm tra tổng requests theo `ResourceQuota`; một policy bảo mật có thể từ chối Pod privileged.

Trong hệ thống thực, mutating webhook có thể được gọi lại theo cơ chế `reinvocationPolicy` nếu cấu hình phù hợp; thứ tự và đối tượng đã default/mutate ở từng bước cần được hiểu theo tài liệu API/controller. Không nên giả định “Webhook A luôn chạy trước B theo thứ tự YAML” hoặc mọi mutation chỉ xảy ra đúng một lần.

### 6.2. Những admission controller/policy đáng biết

| Cơ chế | Vai trò | Ví dụ |
| --- | --- | --- |
| **Pod Security Admission (PSA)** | Áp các chuẩn bảo mật Pod theo namespace labels và cấu hình cluster | Từ chối Pod `privileged` trong namespace enforce `restricted` |
| **LimitRange / LimitRanger** | Default hoặc giới hạn requests/limits của container/PVC tùy cấu hình | Thêm CPU request mặc định hoặc từ chối resources ngoài ngưỡng |
| **ResourceQuota** | Giới hạn tổng lượng resource trong namespace | Từ chối tạo thêm Pod/PVC khi vượt quota |
| **MutatingAdmissionWebhook** | Gọi dịch vụ webhook có thể mutate object | Thêm label hoặc cấu hình được tổ chức cho phép |
| **ValidatingAdmissionWebhook** | Gọi webhook để chấp thuận/từ chối object | Kiểm tra registry image, label bắt buộc, naming policy |
| **ValidatingAdmissionPolicy** | Dùng biểu thức CEL trong API Kubernetes khi được hỗ trợ/cấu hình | Kiểm tra quy tắc object mà không cần webhook riêng |

Không phải cluster nào cũng kích hoạt/cài đúng những cơ chế nêu trên. Một resource namespace label có ý nghĩa PSA **chỉ khi Pod Security Admission của cluster thực sự thực thi**. Một YAML admission policy tồn tại cũng cần binding/parameter và trạng thái áp dụng đúng mới có hiệu lực.

### 6.3. Admission không sửa lỗi “không có quyền”

Giả sử user `alice` **không có RBAC `create pods`**. Khi `alice` tạo một Pod hợp lệ hoặc không hợp lệ:

1. Authentication xác thực `alice` thành công.
2. Authorization thấy `create pods` không được cho phép.
3. API server trả `403 Forbidden` **trước khi Pod được đưa tới admission kiểm tra bảo mật**.

Vì vậy, thêm annotation “admission approved” hoặc đổi Pod Security label **không cấp quyền RBAC**. Ngược lại, một user có quyền `create pods` vẫn bị PSA/webhook từ chối nếu object vi phạm policy.

### 6.4. Admission thường không kiểm tra các yêu cầu GET/LIST/WATCH

Admission thường can thiệp vào những operation làm thay đổi tài nguyên như `CREATE`, `UPDATE`, `DELETE`, và một số operation đặc biệt tùy plugin. **Không dùng admission webhook để coi như đã hạn chế mọi GET/LIST/WATCH.**

Ví dụ:

- Muốn chặn một danh tính đọc Secret: thiết kế **authorization (RBAC/authorizer)** và các lớp bảo vệ dữ liệu.
- Muốn hạn chế Pod được tạo có `privileged: true`: thiết kế **PSA/validating admission**.
- Muốn API client chỉ truy cập endpoints ứng dụng qua HTTP với user role: cần **ứng dụng/API gateway authorization**, không phải Kubernetes API RBAC cho Pod.

### 6.5. Admission webhook và fail-open/fail-closed

Một validating/mutating webhook có thể có:

- `clientConfig` chỉ định service/URL và CA tin cậy.
- `rules`, `namespaceSelector`, `objectSelector`, `matchConditions` hoặc `matchPolicy` tùy version/cấu hình.
- `timeoutSeconds` và `failurePolicy`.
- `sideEffects` để API server biết xử lý `dryRun` có được hỗ trợ an toàn hay không.

**`failurePolicy: Fail`** thường khiến request phù hợp bị từ chối khi webhook gặp lỗi gọi hoặc timeout; **`Ignore`** có thể cho request tiếp tục qua webhook lỗi, nhưng không có nghĩa các lớp RBAC/admission/validation khác tự động bị bỏ qua. Cả hai có trade-off **availability vs policy enforcement**; không đổi từ Fail sang Ignore trên production chỉ để “API chạy lại” khi chưa đánh giá rủi ro.

## 7. Đọc lỗi đúng tầng: 401, 403, 422 và những tình huống khác

### 7.1. Tại sao cùng `403` có thể là hai nguyên nhân khác nhau?

Ví dụ thứ nhất, `403` do RBAC:

```text
User "system:serviceaccount:orders:report-reader"
cannot list resource "secrets" in API group "" in namespace "orders"
```

Ví dụ thứ hai, `403` do Pod Security Admission:

```text
pods "unsafe" is forbidden: violates PodSecurity "restricted": ...
```

Cả hai đều là “Forbidden”, nhưng cách sửa khác hoàn toàn:

- RBAC: rà soát danh tính, Role/RoleBinding/authorizer. Nếu mục tiêu nghiệp vụ không cần đọc Secret, **không cấp thêm quyền**; lỗi đó là kết quả bảo mật đúng.
- PSA: sửa securityContext, volume type, capabilities, privilege settings của Pod cho phù hợp policy. **Không nới rộng RoleBinding để chữa lỗi PSA**.

Một validating webhook hoặc quota cũng có thể tạo thông báo `Forbidden`. **Đọc nguyên văn `Status.message`, reason, resource/operation, Events và audit** thay vì xử lý dựa vào status code duy nhất.

### 7.2. Bảng phân loại triệu chứng

| Biểu hiện | Tầng nên kiểm tra trước | Gợi ý điều tra |
| --- | --- | --- |
| TLS `certificate signed by unknown authority` / SAN mismatch | Transport/TLS | CA/server hostname, kubeconfig, API endpoint |
| `401 Unauthorized` | Authentication | Token hết hạn, audience/issuer sai, client cert không được tin cậy |
| `403 ... cannot list ... secrets` | Authorization | RBAC/authorizer, user/groups, namespace, verb/resource |
| `403 ... violates PodSecurity` | Admission | Namespace PSA labels, Pod securityContext, volume/capability |
| `403 ... exceeded quota` | Admission/ResourceQuota | Quota namespace, usage, yêu cầu tài nguyên |
| `failed calling webhook` | Admission infrastructure | Webhook service, CA, timeout, failurePolicy, availability |
| `400 BadRequest` | Request parsing/protocol/validation | Cú pháp, field/value, API version |
| `422 Invalid / Unprocessable Entity` | API object validation | Trường bắt buộc, immutable fields, field constraints |
| `409 Conflict` | API concurrency/ownership | resourceVersion, optimistic concurrency, apply conflicts |
| `429 Too Many Requests` | API flow control/quotas tùy ngữ cảnh | Client burst, APF, retry/backoff |
| `404 NotFound` | API/resource path/scope | Namespace, name, API group/resource chưa tồn tại |
| `kubectl apply` thành công, Pod Pending | Controller/scheduler/kubelet | Requests, taints, PVC, image, scheduling events |

**Lưu ý về 401/403:** khi API server cho phép anonymous authentication, request không có credential có thể được gắn danh tính `system:anonymous` và **bị từ chối ở authorization bằng 403**, thay vì nhận 401 ngay từ authentication. Phản hồi thực tế phụ thuộc cấu hình; không suy luận tuyệt đối chỉ từ mã lỗi.

### 7.3. Một yêu cầu có thể bị từ chối dù user đã đăng nhập SSO

Đăng nhập thành công vào identity provider chỉ chứng minh hệ thống bên ngoài đã xác thực credential. Kube-apiserver còn phải:

1. Tin cậy token thông qua issuer, signature, audience, expiration và claim mapping.
2. Nhận đúng `username/groups` mà RBAC đang tham chiếu.
3. Có RoleBinding/ClusterRoleBinding/authorizer cho phép verb/resource.
4. Có admission policy chấp nhận object nếu là thao tác ghi.

SSO có thể hoàn toàn khỏe nhưng kubeconfig dùng token hết hạn hoặc group claim khác mong đợi. Không sửa admission để giải quyết sự cố token mapping.

## 8. Ví dụ xuyên suốt: một danh tính gọi hai resource và thử tạo Pod

Giả sử ServiceAccount `system:serviceaccount:reports:report-reader` được Role `get/list/watch pods` trong namespace `reports`. Kết quả kỳ vọng:

| API request | Authentication | Authorization | Admission | Kỳ vọng |
| --- | --- | --- | --- | --- |
| `GET /api/v1/namespaces/reports/pods` | Token hợp lệ → nhận diện ServiceAccount | `list pods` được phép | GET không đi qua admission thông thường | **200 OK**, list Pod |
| `GET /api/v1/namespaces/reports/secrets` | Cùng token | `list secrets` không được cấp | Chưa tới admission | **403 Forbidden** |
| `POST /api/v1/namespaces/reports/pods` | Cùng token | `create pods` không được cấp | Chưa tới admission | **403 Forbidden** |
| User khác có `create pods`, tạo Pod privileged trong namespace PSA restricted | Xác thực thành công | `create pods` được phép | PSA phát hiện vi phạm | **Bị từ chối**, thường 403 |
| User có `get pods` nhưng backend container chưa Ready | Xác thực thành công | Đọc Pod được phép | Không liên quan | **200 OK** vẫn có thể thấy Pod Pending |

Không thể từ một RoleBinding suy ra trạng thái thực tế của mọi request nếu danh tính còn được cấp quyền qua binding/authorizer khác. Trong **namespace lab cô lập**, chúng ta tạo ServiceAccount mới và Role hẹp để làm thử nghiệm có kiểm soát.

### 8.1. Hình dung ba hàng rào

```mermaid
flowchart LR
    U["Credential / token"] --> I{"Ai?"}
    I -->|ServiceAccount| A{"Được verb/resource?"}
    A -->|list pods| OK["Đọc Pod"]
    A -->|list secrets: không có quyền| DENY["403 RBAC"]
    A -->|create pods: có quyền với user khác| V{"Object hợp policy?"}
    V -->|Pod privileged trong restricted namespace| PS["403 Pod Security Admission"]
    V -->|Hợp lệ| P["Lưu Pod, scheduler/kubelet xử lý tiếp"]
```

Một công cụ thực hành tốt phải có cả **positive test** (đọc Pod thành công) và **negative test** (đọc Secret không thành công, Pod privileged bị admission chặn). Nếu chỉ kiểm tra request được phép, bạn chưa chứng minh chính sách đã từ chối những yêu cầu cần bị từ chối.

## 9. Lab: ServiceAccount read-only + RBAC + Pod Security Admission

### 9.1. Giới hạn và điều kiện bắt buộc

Lab tạo **namespace riêng `auth-flow-lab`** với Pod Security Admission mức `restricted`, một ServiceAccount chỉ được `get/list/watch pods`, RoleBinding tương ứng và **một Pod client Python**:

- Pod dùng **projected ServiceAccount token thực sự**; Python chỉ đọc token trong memory, gửi qua HTTPS với CA của cluster và **không ghi/in token**.
- Pod gọi API `list pods` trong namespace lab, kỳ vọng **HTTP 200**.
- Cùng Pod gọi `list secrets` trong namespace lab, kỳ vọng **HTTP 403** vì ServiceAccount không có quyền đó.
- Người dùng có quyền `create pods` có thể thử **server-side dry-run** với một manifest Pod privileged, kỳ vọng admission `restricted` từ chối mà **không tạo Pod thật**.

Chỉ chạy trên **kind/minikube hoặc cluster lab đã được phê duyệt**. Không tạo ClusterRoleBinding, không bật `cluster-admin`, không đọc Secret từ production, không in token và không sửa configuration của kube-apiserver, RBAC/PSA/webhook toàn cluster.

**Điều kiện kết quả:** authn/authz test có ý nghĩa khi API server, Kubernetes DNS/Service và CA mount hoạt động, không có policy khác cấp quyền rộng cho ServiceAccount mới. Admission test có ý nghĩa khi **Pod Security Admission đang thực thi `enforce: restricted`** và danh tính chạy `kubectl` có quyền tạo Pod trong namespace lab. Nếu thiếu một trong các điều kiện đó, ghi nhận giới hạn thay vì nới policy để ép kết quả.

### 9.2. Preflight context và RBAC

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i create namespaces
kubectl --context LAB_CONTEXT auth can-i create serviceaccounts -n auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i create roles -n auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i create rolebindings -n auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i create pods -n auth-flow-lab
```

Thay `LAB_CONTEXT` bằng context thật sau khi xác minh. Nếu namespace đã tồn tại và được nhóm khác sử dụng, **không ghi đè hoặc xóa namespace**; chọn tên khác và thay nhất quán trong manifest, Python code, URL và lệnh.

Nếu `auth can-i` trả `no`, dừng bước đòi quyền đó hoặc nhờ môi trường lab được chuẩn bị đúng scope. **Không cấp quyền impersonate hoặc cluster-admin** chỉ để hoàn tất bài học.

### 9.3. Manifest lab: Namespace, ServiceAccount, Role/RoleBinding và Pod

Lưu nội dung sau thành `identity-api-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: auth-flow-lab
  labels:
    pod-security.kubernetes.io/enforce: restricted
    pod-security.kubernetes.io/enforce-version: latest
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: pod-observer
  namespace: auth-flow-lab
automountServiceAccountToken: false
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: read-pods-only
  namespace: auth-flow-lab
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: allow-pod-observer-read-pods
  namespace: auth-flow-lab
subjects:
  - kind: ServiceAccount
    name: pod-observer
    namespace: auth-flow-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: read-pods-only
---
apiVersion: v1
kind: Pod
metadata:
  name: api-auth-probe
  namespace: auth-flow-lab
  labels:
    app: api-auth-probe
spec:
  serviceAccountName: pod-observer
  automountServiceAccountToken: true
  terminationGracePeriodSeconds: 10
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: client
      image: python:3.12-alpine
      command: ["python", "-u", "-c"]
      args:
        - |
          import ssl
          import time
          from pathlib import Path
          from urllib import error, request

          api = "https://kubernetes.default.svc"
          token_path = Path("/var/run/secrets/kubernetes.io/serviceaccount/token")
          ca_path = "/var/run/secrets/kubernetes.io/serviceaccount/ca.crt"
          token = token_path.read_text(encoding="utf-8").strip()
          context = ssl.create_default_context(cafile=ca_path)

          for resource in ("pods", "secrets"):
              path = "/api/v1/namespaces/auth-flow-lab/" + resource
              req = request.Request(
                  api + path,
                  headers={"Authorization": "Bearer " + token},
                  method="GET",
              )
              try:
                  with request.urlopen(req, context=context, timeout=8) as resp:
                      print("GET " + resource + ": HTTP " + str(resp.status), flush=True)
              except error.HTTPError as exc:
                  print("GET " + resource + ": HTTP " + str(exc.code), flush=True)
              except Exception as exc:
                  print("GET " + resource + ": transport or TLS error "
                        + type(exc).__name__, flush=True)

          print("No token, response body, or Secret data printed.", flush=True)
          time.sleep(1800)
      resources:
        requests:
          cpu: 25m
          memory: 48Mi
        limits:
          cpu: 150m
          memory: 192Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

**Giải thích các quyết định bảo mật:**

- Role chỉ cho `get/list/watch pods` trong namespace `auth-flow-lab`; nó **không** có `list secrets` và không cấp quyền cluster-wide.
- ServiceAccount đặt `automountServiceAccountToken: false` **theo mặc định tại ServiceAccount**, nhưng Pod kiểm thử **chủ động override thành `true`** vì Pod này có nhiệm vụ gọi Kubernetes API. Pod khác dùng cùng ServiceAccount nếu không override sẽ không tự mount token.
- Projected token/CA được Kubernetes cung cấp theo cơ chế ServiceAccount volume mặc định của Pod, nếu cluster cấu hình hỗ trợ. Python không in hoặc lưu token ra file log; token được dùng trong request header trên kết nối HTTPS **xác minh CA**.
- Đoạn mã chỉ gửi **GET** tới hai collections trong namespace lab. Nó **không đọc response body**, không lấy dữ liệu Secret và không gửi request ghi object.
- Pod chạy non-root, `readOnlyRootFilesystem`, seccomp RuntimeDefault, drop capabilities, tắt privilege escalation, không dùng hostNetwork/hostPath hoặc privileged. Pod Security `restricted` có thể chấp nhận cấu hình nếu cluster không áp thêm chính sách riêng.
- Image `python:3.12-alpine` chỉ dùng vì standard library có sẵn `ssl` và `urllib`; ở production nên pin image digest, scan vulnerabilities và dùng image được registry của tổ chức phê duyệt.
- Lệnh `time.sleep(1800)` giữ Pod đủ lâu để đọc logs. **Không chứa secret trong command/args**: token chỉ được đọc lúc chạy, vì thế không xuất hiện sẵn trong Pod spec.

Nếu namespace có NetworkPolicy default-deny egress, Python có thể không tới `kubernetes.default.svc` hoặc DNS resolver; khi đó lỗi transport không chứng minh authentication sai. Phải xem policy và đường mạng theo đúng scope.

### 9.4. Apply và đọc danh tính/rules đã tạo

```bash
kubectl --context LAB_CONTEXT apply -f identity-api-lab.yaml
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  describe role read-pods-only
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  describe rolebinding allow-pod-observer-read-pods
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  wait --for=condition=Ready pod/api-auth-probe --timeout=180s
```

Kỳ vọng Pod `api-auth-probe` Running/Ready sau khi image tải và Python bắt đầu. Nếu Pod Pending hoặc lỗi PodSecurity, xem `describe pod`/Events và registry/runtime policy trước. Không bật privileged hoặc sửa PSA để làm Pod chạy.

### 9.5. Xem kết quả authentication + authorization

```bash
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  logs pod/api-auth-probe -c client --tail=30
```

Output kỳ vọng trong cluster lab không có quyền rộng bất thường:

```text
GET pods: HTTP 200
GET secrets: HTTP 403
No token, response body, or Secret data printed.
```

Phân tích:

1. **GET pods: 200:** TLS/CA và bearer credential đã đủ để API server xác thực danh tính, authorization cho `list pods` được cấp trong namespace lab.
2. **GET secrets: 403:** cùng credential nhưng Role không cho `list secrets`. Hệ thống **đang từ chối đúng như ý định**.
3. Hai request là **GET**, không phải tình huống admission kiểm tra Pod được tạo. Khác biệt nằm ở **resource/verb** mà authorization xét.

Nếu `GET pods` trả `403`, cần kiểm tra Role/Binding/ServiceAccount token và policy bổ sung. Nếu `GET secrets` trả `200`, **không in response body**; phải điều tra ngay binding/authorizer khác đang cấp quyền bất ngờ cho ServiceAccount, vì nó vượt phạm vi dự kiến của lab.

### 9.6. Tự đối chiếu quyền của kubeconfig và quyền ServiceAccount

```bash
kubectl --context LAB_CONTEXT auth can-i list pods -n auth-flow-lab
kubectl --context LAB_CONTEXT auth can-i list secrets -n auth-flow-lab
kubectl --context LAB_CONTEXT -n auth-flow-lab get pod api-auth-probe \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'
kubectl --context LAB_CONTEXT -n auth-flow-lab get rolebinding \
  allow-pod-observer-read-pods -o yaml
```

Hai lệnh `auth can-i` ở đây kiểm tra **người đang dùng kubectl**, nên hoàn toàn có thể hiển thị `yes` khi Python trong Pod bị từ chối `list secrets`. Đây là **hai danh tính khác nhau**, không phải mâu thuẫn.

Không dùng `kubectl create token pod-observer` rồi in token ra màn hình để “kiểm chứng” trong lab; Pod đã có projected token và gửi request an toàn.

### 9.7. Admission: server-side dry-run một Pod `privileged` bị cấm

Tạo file local `psa-denied-pod.yaml` **chỉ để dry-run**, không apply tạo Pod thật:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: psa-denied-example
  namespace: auth-flow-lab
spec:
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: test
      image: busybox:1.36
      command: ["/bin/sh", "-c", "sleep 60"]
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        privileged: true
        allowPrivilegeEscalation: false
        capabilities:
          drop: ["ALL"]
```

Lệnh kiểm tra:

```bash
kubectl --context LAB_CONTEXT auth can-i create pods -n auth-flow-lab
kubectl --context LAB_CONTEXT create --dry-run=server -f psa-denied-pod.yaml
kubectl --context LAB_CONTEXT -n auth-flow-lab get pod psa-denied-example
```

**Chỉ chạy đúng lệnh có `--dry-run=server`.** Kỳ vọng khi Pod Security Admission `enforce=restricted` được bật và người dùng được phép `create pods`:

```text
Error from server (Forbidden): ... violates PodSecurity "restricted" ...
```

Thông báo chi tiết thay đổi theo Kubernetes version và chính sách. Dòng cuối `get pod psa-denied-example` phải cho thấy **không có Pod nào được tạo bởi phép thử**. Dry-run được API server xử lý và vẫn qua validation/admission phù hợp, nhưng không commit object. Một số webhook có `sideEffects` không tương thích dry-run có thể gây lỗi riêng; khi đó phải điều tra webhook config, không tự đổi `failurePolicy`.

Nếu lệnh `auth can-i create pods` trả `no`, một `403` lúc thử Pod là **authorization từ chối trước**, không chứng minh PSA đang thực thi. Nếu PSA không bật hoặc cấu hình khác, kết quả admission có thể không như kỳ vọng; **không chuyển sang tạo Pod privileged thật để kiểm tra**.

### 9.8. Dọn dẹp có kiểm soát

Namespace `auth-flow-lab` chứa ServiceAccount, Role, RoleBinding và Pod do lab tạo. Chỉ xóa namespace nếu **chính bạn đã tạo namespace riêng này** và không có resource của người khác:

```bash
kubectl --context LAB_CONTEXT get namespace auth-flow-lab
kubectl --context LAB_CONTEXT -n auth-flow-lab \
  get serviceaccounts,roles,rolebindings,pods
kubectl --context LAB_CONTEXT delete namespace auth-flow-lab --wait=false
kubectl --context LAB_CONTEXT \
  wait --for=delete namespace/auth-flow-lab --timeout=180s
```

Nếu namespace được chia sẻ, **không xóa Namespace**. Chỉ xóa chính xác Pod `api-auth-probe`, RoleBinding `allow-pod-observer-read-pods`, Role `read-pods-only` và ServiceAccount `pod-observer` mà bạn sở hữu, sau khi xác minh owner.

Lab không sửa ClusterRoleBinding, webhook configuration, control plane, APIService, Pod Security Admission plugin hay RBAC của user thật. Các file YAML local không bị xóa bởi lệnh Kubernetes trên.

## 10. Chẩn đoán thực tế theo từng tầng

### 10.1. Khi gặp lỗi authentication

Dấu hiệu có thể gồm:

- Token hết hạn, audience không dành cho API server, issuer/signature không được tin cậy.
- `exec` credential plugin từ kubeconfig lỗi đăng nhập hoặc trả credential hết hạn.
- Client cert hết hạn, CA client cert không được API server tin cậy.
- Token bị dùng ở cluster khác với cluster đã phát hành.
- Kết nối TLS fail do client không tin server CA hoặc server hostname không khớp.

**Đường chẩn đoán:** xác minh context/server URL, thời gian hệ thống, credential source/identity provider, CA và TLS. Không dán nguyên token/certificate key vào chat hay ticket; không vô hiệu hóa TLS validation để che lỗi.

### 10.2. Khi gặp lỗi RBAC

Ví dụ:

```text
Error from server (Forbidden): pods is forbidden:
User "system:serviceaccount:auth-flow-lab:pod-observer"
cannot list resource "pods" in API group "" in the namespace "other-namespace"
```

ServiceAccount lab được RoleBinding **chỉ trong `auth-flow-lab`**. Request tới `other-namespace` bị từ chối là hành vi hợp lý, trừ khi có quyền khác. Kiểm tra subject namespace, RoleBinding namespace, roleRef, verbs và API groups/subresources.

Nếu một operator cần `watch pods` nhưng chỉ được `list pods`, các request `watch` có thể bị từ chối. Nếu DevOps có `get pods` nhưng không được `pods/log`, `kubectl logs` có thể trả 403 dù `kubectl get pods` thành công.

### 10.3. Khi gặp lỗi admission

Ví dụ webhook từ chối vì image registry không được phê duyệt:

```text
admission webhook "...example..." denied the request: unapproved image registry
```

Đường xử lý khác RBAC:

1. Xác định request đã qua authorization hay chưa.
2. Đọc tên admission policy/webhook, kind và operation bị kiểm tra.
3. So manifest object trước và sau defaulting/mutation nếu có thể bằng server-side dry-run.
4. Sửa image/labels/securityContext/resources theo policy của tổ chức.
5. Nếu webhook timeout, kiểm tra Service/EndpointSlice, TLS CA, timeout và failurePolicy của webhook theo quyền platform team.

Không cấp `cluster-admin` để vượt qua validating admission. RBAC quyền cao **không đồng nghĩa bỏ qua mọi admission policy**; việc miễn trừ nếu có là do policy/control plane configuration và phải được quản trị.

### 10.4. Khi request thành công nhưng workload vẫn không chạy

Nếu `kubectl create -f deployment.yaml` thành công nhưng Pod Pending:

```bash
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get deployments,replicasets,pods
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE describe pod LAB_POD
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Điều tra **scheduler, CPU/memory requests, taints/tolerations, image pull, Pod Security, PVC và kubelet** thay vì liên tục thay RBAC. Một workload được API server chấp nhận có thể còn nhiều công việc bất đồng bộ trước khi Ready.

## 11. Audit, quan sát và least privilege trong production

### 11.1. Tại sao cần audit log?

Kubernetes audit có thể ghi lại các giai đoạn như `RequestReceived`, `ResponseStarted`, `ResponseComplete` hoặc `Panic` theo audit policy. Tùy mức audit được cấu hình, log có thể chứa:

- Danh tính `user.username` và `user.groups` đã được xác thực.
- Verb, request URI, API group/resource, namespace/name.
- Thời gian và `responseStatus.code`.
- Thông tin annotation liên quan authorization/admission theo cấu hình và implementation.

**Không phải cluster nào cũng bật cùng audit policy**, và không phải mọi giai đoạn/trường đều có trong log. Audit có thể chứa dữ liệu nhạy cảm: không bật mức RequestResponse cho Secret/token bừa bãi hoặc xuất toàn bộ audit log vào nơi không bảo vệ.

Một bản ghi 403 có thể giúp biết chính xác user, namespace/resource và thông báo từ chối; nhưng nếu audit chưa bật hoặc webhook timeout, vẫn cần API Events/controller logs theo runbook.

### 11.2. Checklist bảo mật danh tính

| Cần kiểm tra | Hướng làm an toàn |
| --- | --- |
| **Credential của người dùng** | Dùng SSO/OIDC hoặc client credential có thời hạn, xoay vòng, không chia sẻ kubeconfig chứa secret |
| **ServiceAccount** | Mỗi workload có identity riêng khi cần; không dùng default SA có quyền rộng |
| **Token mount** | `automountServiceAccountToken: false` cho Pod không gọi API; dùng projected/bound token khi cần |
| **RBAC** | Cấp verb/resource/namespace tối thiểu, tách `pods/log`, `pods/exec`, `secrets` |
| **Bindings** | Kiểm tra subject, roleRef, namespace; tránh ClusterRoleBinding rộng không cần thiết |
| **Impersonation** | Giới hạn quyền `impersonate`; không dùng để tránh kiểm soát thực |
| **Admission** | PSA restricted khi phù hợp, quota/LimitRange, validating policies/webhooks được phê duyệt |
| **Webhook resilience** | TLS, service availability, timeout, failurePolicy, monitoring và blast radius |
| **Audit** | Ghi nhận thay đổi API quan trọng và từ chối truy cập với chính sách bảo vệ dữ liệu |
| **Workload** | Phân biệt API authorization với Pod scheduling/readiness/data-plane authorization |

### 11.3. Quyền cao trong namespace cũng nguy hiểm

Ngay cả khi không có ClusterRoleBinding, một subject có quyền tạo/sửa Pod, Deployment hoặc RoleBinding trong một namespace có thể có khả năng gây tác động lớn trong namespace đó. Đặc biệt:

- Tạo workload với ServiceAccount nhiều quyền.
- Mount hoặc tiêu thụ Secret/configuration trong namespace.
- Sửa image, entrypoint, command hoặc volume để đọc dữ liệu của ứng dụng.
- Thay NetworkPolicy/Service/Ingress/Gateway route nếu đã được cấp quyền liên quan.
- Lạm dụng `pods/exec` vào Pod của service quan trọng.

Do đó, **namespace scope không tự biến mọi quyền thành an toàn**. Cần thiết kế RBAC, Pod Security Admission, policy image, ServiceAccount assignment, secrets management, NetworkPolicy và audit như những lớp phòng thủ bổ sung.

### 11.4. Bảo vệ webhook/admission khỏi sự cố dây chuyền

Một admission webhook phục vụ nhiều namespace có thể trở thành dependency của thao tác tạo/sửa workloads. Nếu webhook down và `failurePolicy: Fail`, nhiều deployment có thể bị chặn. Thiết kế cần:

- HA/availability phù hợp, timeout hợp lý, TLS/CA rotation có kiểm soát.
- Scope match hẹp, không chọn những resource/namespace không cần thiết.
- Monitoring admission error rate/latency và cảnh báo trước rollout thay đổi webhook.
- Kiểm thử server-side dry-run và môi trường staging, có rollback.
- Review policy thay đổi để không vô tình chặn controller cần hoạt động.

**Không giải quyết một webhook lỗi bằng cách đổi `failurePolicy: Ignore` trên production mà không có phê duyệt bảo mật và kế hoạch khôi phục.**

## 12. Các tình huống thường gặp và lời giải đúng lớp

### 12.1. “kubectl get pods chạy được, nhưng kubectl logs báo Forbidden”

`get pods` và `get pods/log` là **hai permission checks khác nhau**. Đọc error message, kiểm tra Role rules và nhu cầu thực tế. Nếu nhiệm vụ là quan sát log, cấp `get pods/log` ở namespace/subject cần thiết, không mở `resources: ["*"]` chỉ vì một subresource.

### 12.2. “OIDC login thành công nhưng mọi yêu cầu đều 403”

Có thể API server đã xác thực username nhưng RoleBinding không tham chiếu đúng user/group claim, hoặc không có quyền theo namespace/resource. Kiểm tra identity mapping và RBAC thay vì tạo Kubernetes User object (Kubernetes không có User API object tiêu chuẩn).

### 12.3. “ServiceAccount token hợp lệ nhưng đọc Secret bị cấm”

Đây có thể là **hành vi mong muốn** của least privilege. Không tăng quyền Secret nếu ứng dụng không thật sự cần. Nếu ứng dụng cần một Secret cụ thể, ưu tiên thiết kế cách cấp dữ liệu hợp lý với namespace/Secret RBAC và policy; tránh `list secrets` toàn namespace chỉ để đọc một giá trị.

### 12.4. “Đã là cluster-admin mà Pod vẫn vi phạm restricted policy”

Quyền RBAC cao cho phép yêu cầu tạo Pod tới admission, **không tự làm PSA/webhook bỏ qua chính sách**. Hãy sửa securityContext/container capabilities/volume types của Pod cho phù hợp, không nới Pod Security Admission để hợp thức hóa đặc quyền không cần thiết.

### 12.5. “Server-side dry-run báo lỗi nhưng client-side dry-run thì không”

`--dry-run=client` chỉ xử lý phần lớn ở phía client theo công cụ, không kiểm tra đầy đủ authorization/admission/validation của API server. `--dry-run=server` gửi request tới API server để áp dụng những kiểm tra tương ứng nhưng không persist object, khi webhook hỗ trợ dry-run. Chọn server-side khi muốn thử policy thực; không coi cả hai cách là tương đương.

### 12.6. “Pod mới không thấy token dù ServiceAccount tồn tại”

Pod hoặc ServiceAccount có thể đặt `automountServiceAccountToken: false`, hoặc token projection/mount bị lỗi. Kiểm tra Pod spec/ServiceAccount và Events. Chỉ bật automount cho workload **thực sự cần API access**; không bật đồng loạt để sửa một Pod.

### 12.7. “Kubeconfig dùng sai context, lệnh báo Forbidden”

Context trỏ cluster khác hoặc user credential khác nên API server đánh giá danh tính/quyền khác. Luôn chạy `kubectl config get-contexts` và dùng `--context`/`-n` tường minh trước thao tác nguy hiểm. Không tìm cách tạo RoleBinding trong cluster sai để khớp lệnh vô tình gửi.

### 12.8. “Namespace đã có quota, tạo Deployment được nhưng Pod không sinh ra”

Request tạo Deployment có thể được API server chấp nhận, trong khi ReplicaSet controller tạo Pod sau đó gặp quota/admission/scheduling và báo Events. Phải đọc events của ReplicaSet/Pod, quota và object phát sinh. **Admission được đánh giá cho từng API request**, không tự hứa rằng mọi request tương lai của controller đều được chấp nhận.

### 12.9. “Một validating webhook timeout làm nhiều team không deploy được”

Nếu webhook được scope rộng và fail-closed, nhiều request ghi resource có thể bị block. Chẩn đoán webhook backend/Service/EndpointSlice/TLS/network và audit theo quyền platform. Không vô hiệu hóa toàn bộ policy một cách vội vàng.

### 12.10. “API đọc Pod thành công nhưng HTTP vào Service vẫn 503”

Kubernetes API RBAC chỉ kiểm soát **quyền đối với Kubernetes API**, không phải HTTP authorization hoặc health của ứng dụng phía sau Service. Kiểm tra Service selector, EndpointSlice, Pod readiness, gateway/ingress, mạng và ứng dụng như một chuỗi riêng.

## 13. Runbook theo thứ tự: kiểm tra danh tính, quyền, admission rồi workload

### 13.1. Bắt đầu bằng các dữ kiện xác định scope

1. **Context/cluster:** API server URL và context đúng chưa? Request đến cluster nào?
2. **Namespace/resource:** nhóm API, kind, tên, subresource và RBAC verb là gì?
3. **Credential/identity:** service account nào, kubeconfig user entry nào, token/cert có hợp lệ không?
4. **HTTP status và message:** 401, 403 do RBAC, 403 do admission, 422 schema hay lỗi khác?
5. **Các policy liên quan:** Role/Binding hoặc ClusterRole/Binding, PSA labels, ResourceQuota, LimitRange, webhooks.
6. **Trạng thái mong muốn và kết quả:** object được persist chưa? Controller/scheduler/kubelet đã xử lý tới đâu?
7. **Chứng cứ khôi phục:** thử lại đúng operation trong scope bằng credential phù hợp; kiểm tra audit/Events, không chỉ “kubectl apply succeeded”.

### 13.2. Những lệnh nên thu thập trước

Các lệnh dưới đây **chỉ là khuôn mẫu**, cần thay tên trong môi trường được phép:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT auth can-i get pods -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i get pods/log -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT auth can-i list secrets -n LAB_NAMESPACE
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get serviceaccounts,roles,rolebindings
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get resourcequotas,limitranges
kubectl --context LAB_CONTEXT get namespace LAB_NAMESPACE --show-labels
kubectl --context LAB_CONTEXT -n LAB_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Việc người dùng có đủ quyền chạy mọi `get` trên hay không phụ thuộc RBAC. Nếu `Forbidden`, ghi nhận chính xác resource/verb bị thiếu; nhờ người có quyền đọc đúng scope cung cấp kết quả cần thiết, **không mở RBAC cluster-wide vì một lệnh debug**.

### 13.3. Khi cần kiểm tra một manifest mới

Với manifest không chứa bí mật và đã xác minh chỉ trỏ namespace an toàn:

```bash
kubectl --context LAB_CONTEXT create --dry-run=server -f manifest.yaml
```

Lệnh này cần quyền tạo resource tương ứng và có thể bị admission chặn; nó **không persist resource** khi dry-run được hỗ trợ. Kết quả giúp kiểm tra authorization/admission/validation ở mức API, nhưng không mô phỏng việc scheduler đặt Pod, CNI mount network, image pull hoặc ứng dụng Ready sau khi tạo thật.

### 13.4. Khi cần đổi RBAC hoặc admission policy

Đi theo quy trình change control:

- Xác định subject, resource, verb, namespace và nhu cầu nghiệp vụ thực; không chọn quyền wildcard nếu không cần.
- So tất cả binding hiện có: thêm một Role “hẹp” không thu hồi quyền rộng đã được cấp qua nơi khác.
- Dùng policy dưới dạng code, review và test positive/negative ở lab/staging.
- Với admission webhook, đánh giá `timeoutSeconds`, `failurePolicy`, `sideEffects` và scope selector.
- Xác minh audit và metric sau thay đổi, có rollback; không đụng control plane rộng hơn lỗi đang cần xử lý.
- Với ServiceAccount token, hạn chế audience/thời hạn, không giữ token không cần thiết, và xử lý credential lộ theo runbook.

## 14. Câu hỏi tự kiểm tra và tổng kết

1. **Bước nào trả lời “ai gửi yêu cầu”?** Authentication.
2. **Bước nào quyết định ServiceAccount có được `list secrets` không?** Authorization, thường RBAC.
3. **Bước nào thường chặn Pod `privileged` trong namespace enforce restricted?** Pod Security Admission.
4. **Một ServiceAccount token hợp lệ có tự cấp mọi quyền không?** Không. Token chứng minh identity, còn quyền được authorizer xác định.
5. **`kubectl get pods` và `kubectl logs` cần cùng resource RBAC không?** Không. `pods` khác `pods/log`.
6. **`kubectl exec` có luôn được phép với `get pods` không?** Không. `pods/exec` có quyền riêng, thường `create`.
7. **RoleBinding nằm namespace A có cấp quyền đọc Pod ở namespace B không?** Không, nếu chỉ là quyền namespaced của Role/ClusterRole được bind qua RoleBinding A.
8. **ClusterRole có thể được RoleBinding tham chiếu không?** Có. Quyền namespaced của nó khi đó được giới hạn bởi namespace của binding.
9. **Thêm RoleBinding ít quyền có thu hồi quyền rộng của subject không?** Không. RBAC allow được cộng từ nhiều bindings.
10. **Một username có cần tạo Kubernetes User resource trước khi gắn RoleBinding không?** Không có User API object tiêu chuẩn; identity đến từ authenticator.
11. **Tên `users[].name` trong kubeconfig có phải tên user API server xác thực không?** Không nhất thiết; đó là alias phía client.
12. **Một Pod không cần Kubernetes API có nên automount token không?** Thường không; dùng `automountServiceAccountToken: false`.
13. **ServiceAccount token nên được in vào debug log để xem quyền không?** Không. Đó là bearer credential nhạy cảm.
14. **Nếu API server cho anonymous authentication, request không có token luôn trả 401?** Không. Nó có thể vào authorization với `system:anonymous` và nhận 403.
15. **`403 Forbidden` luôn có nghĩa RBAC bị từ chối?** Không. PSA, quota hoặc validating webhook cũng có thể từ chối.
16. **RBAC cho phép `create pods` có bỏ qua validating admission không?** Không.
17. **Admission có phải cơ chế chính để chặn `GET /secrets` không?** Không; cần authorization.
18. **Mutating admission khác validating admission thế nào?** Mutating có thể sửa object được xét; validating kiểm tra/cho phép/từ chối.
19. **LimitRange và ResourceQuota có cùng mục đích không?** Không. LimitRange tập trung default/giới hạn resource theo đối tượng; ResourceQuota giới hạn tổng usage theo namespace.
20. **Webhook `failurePolicy: Ignore` có nghĩa RBAC bị bỏ qua không?** Không. Nó chỉ ảnh hưởng cách xử lý khi webhook đó lỗi theo cấu hình.
21. **Server-side dry-run có thật sự gửi request tới kube-apiserver không?** Có, nhưng không persist object khi hỗ trợ dry-run; khác client-side.
22. **Tạo Deployment thành công có chắc Pod chạy ngay không?** Không. Controller, scheduler, kubelet và admission của request sau còn tham gia.
23. **Lab vì sao đọc Pod được nhưng đọc Secret bị 403?** Role chỉ có `get/list/watch pods`, không có `list secrets`.
24. **Một Pod dùng ServiceAccount bị RBAC chặn có nên cấp cluster-admin để debug?** Không; kiểm tra resource/verb/scope và cấp quyền tối thiểu nếu nghiệp vụ thực cần.
25. **Vai trò của audit log là gì?** Ghi bằng chứng identity, operation, status/trace theo audit policy để điều tra và giám sát; cần bảo vệ dữ liệu nhạy cảm.
26. **PSA `restricted` từ chối Pod privileged trong dry-run có chứng minh Pod chạy được nếu bỏ privileged không?** Không. Đó chỉ là một bước admission; image, scheduling, volume, network và readiness còn phải xử lý.

### Checklist trước khi kết luận một API request đã “được phép”

| Kiểm tra | Câu hỏi |
| --- | --- |
| **Cluster/TLS** | Kubeconfig context/API endpoint đúng, TLS server verification tốt? |
| **Authentication** | Token/cert/OIDC mapping đúng issuer, audience, thời hạn, user/groups? |
| **Authorization** | Đúng verb, API group, resource/subresource, namespace và binding? |
| **Scope của quyền** | RoleBinding hay ClusterRoleBinding? Có wildcard hoặc binding khác mở rộng không? |
| **Admission** | PSA/LimitRange/ResourceQuota/webhook/policy nào đánh giá operation này? |
| **Validation** | Schema/API version, immutable fields, resourceVersion và constraints hợp lệ? |
| **Persistence** | API server đã ghi object thành công hay mới chỉ dry-run? |
| **Reconciliation** | Controller/scheduler/kubelet đã biến trạng thái mong muốn thành Pod/Service Ready chưa? |
| **Audit & bảo mật** | Có thể truy vết request, không làm lộ token/Secret, thay đổi quyền có review? |

### Ghi nhớ

- **Authentication = danh tính**, **authorization = quyền**, **admission = kiểm soát yêu cầu/object đã qua authorization**. Đây là các ranh giới riêng, không thể thay thế nhau.
- **Kubeconfig user alias không phải User API resource**; ServiceAccount là danh tính workload namespaced, token phải được bảo vệ.
- **Role/ClusterRole mô tả rules; RoleBinding/ClusterRoleBinding cấp rules cho subjects theo scope**. `pods`, `pods/log` và `pods/exec` là các quyền khác nhau.
- **RBAC tiêu chuẩn cấp allow cộng dồn**, không có “deny Role” để ghi đè quyền từ binding khác.
- **PSA, quota và admission webhook có thể từ chối một request đã được RBAC cho phép**; không chẩn đoán mọi 403 như lỗi RoleBinding.
- **GET/LIST/WATCH thường không đi qua admission như CREATE/UPDATE**; bảo vệ dữ liệu đọc bằng authorization và cơ chế bảo mật thích hợp.
- **API apply thành công chưa phải workload Ready**: còn reconciliation của controllers, scheduling, image/volume/network và readiness.
- **Vận hành an toàn:** quyền tối thiểu, projected token ngắn hạn, không in Secret, server-side dry-run ở môi trường lab, audit và thay đổi có kiểm soát.

Khi điều tra Kubernetes API, hãy luôn đặt câu hỏi theo đúng thứ tự: **“API server tin đây là ai?”, “danh tính đó có quyền làm thao tác này không?”, “object này có được chính sách admission chấp nhận không?”, và “sau khi lưu, workload có thực sự đạt trạng thái mong muốn chưa?”**. Trả lời riêng từng câu hỏi sẽ giúp xác định đúng lớp lỗi, tránh cấp quyền không cần thiết và giữ cho cluster an toàn.
