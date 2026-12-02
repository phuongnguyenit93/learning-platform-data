# API group, resource, subresource và verb trong một quy tắc quyền

Một tài khoản vận hành Kubernetes có thể được phép **xem Pod** nhưng vẫn bị từ chối khi đọc **logs**; một operator có thể được phép **thay số replicas qua subresource scale** nhưng không được sửa Pod template; một ServiceAccount có thể **đọc ConfigMap** nhưng không được **đọc Secret**. Những tình huống này cho thấy Kubernetes không chỉ phân quyền theo namespace hoặc tên Role.

Trong **Role-Based Access Control (RBAC)**, một yêu cầu truy cập tài nguyên Kubernetes thường được diễn tả theo bốn thành phần:

- **API group**: nhóm API chứa loại tài nguyên.
- **Resource**: loại tài nguyên mà API request thao tác, ở dạng tên plural theo API discovery.
- **Subresource**: chức năng/điểm cuối cụ thể của resource, ghi dưới dạng **resource/subresource** trong rules.
- **Verb**: hành động API được kiểm tra như **get**, **list**, **watch**, **create**, **update**, **patch**, **delete**.

**Role/ClusterRole** chứa các **PolicyRule** mô tả quyền. **RoleBinding/ClusterRoleBinding** kết nối các quyền ấy với danh tính user, group hoặc ServiceAccount. Quyền phải vừa đủ cho nhu cầu vận hành, thay vì cấp **cluster-admin** mỗi khi gặp một lỗi **Forbidden**.

Bài thuộc chương **Phân quyền RBAC** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Mục tiêu là triển khai, cập nhật, giám sát và xử lý sự cố Pod, Deployment, Service, networking, storage và autoscaling theo **trạng thái mong muốn**, với quyền tối thiểu và vận hành an toàn.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Đọc, giải thích và viết một **PolicyRule** dùng **apiGroups**, **resources**, **verbs**, **resourceNames** hoặc **nonResourceURLs** khi phù hợp.
- Xác định **core API group** là chuỗi rỗng **""**, phân biệt với **apps**, **batch**, **networking.k8s.io**, **autoscaling** và các group khác.
- Phân biệt **Kind**, **apiVersion**, **API group** và **plural resource name**.
- Giải thích quyền trên **subresource**: **pods/log**, **pods/exec**, **pods/portforward**, **deployments/scale**, **deployments/status**.
- Hiểu vì sao **get pods** không tự cấp **get pods/log**, và quyền update tài nguyên gốc khác quyền update subresource.
- Phân biệt **get/list/watch/create/update/patch/delete/deletecollection** và verbs đặc biệt **impersonate**, **bind**, **escalate**.
- Hiểu ý nghĩa và giới hạn của **resourceNames**, nhất là với **list/watch** và **create**.
- Phân biệt **resource requests** với **non-resource URL requests**.
- Chọn **Role/RoleBinding** hoặc **ClusterRole/ClusterRoleBinding** đúng phạm vi quyền.
- Dùng **kubectl api-resources**, **kubectl auth can-i**, Events và lỗi **Forbidden** để xác minh quyền thay vì đoán.
- Nhận diện khác biệt giữa **authorization**, **admission**, **ResourceQuota**, schema và trạng thái workload.
- Thực hành một lab namespace hẹp, cho phép xem ConfigMap và Pod/log nhưng **không** cho xem Secret, exec, sửa Deployment.
- Phân tích rủi ro cấp quyền nhạy cảm như **pods/exec**, **pods/portforward**, **serviceaccounts/token**, **secrets**, **bind/escalate/impersonate**.
- Viết checklist quyền cho CI/CD, GitOps, monitoring, controllers và support team.

## 2. RBAC nằm ở đâu trong một Kubernetes API request?

~~~mermaid
flowchart TD
    C["kubectl / ứng dụng / controller"] --> A["Authentication: ai gọi API?"]
    A --> Z{"Authorization: request được phép?"}
    Z -->|Không| D["403 Forbidden"]
    Z -->|Có| M["Admission / schema / quota policy"]
    M -->|Từ chối| R["Request không được ghi"]
    M -->|Cho phép| S["API Server tiếp nhận object"]
    S --> K["Controllers reconcile desired state"]
~~~

**Authentication** trả lời “ai?”, dựa trên user identity, groups hoặc ServiceAccount đã được chấp nhận.

**Authorization** trả lời “danh tính này có được làm hành động cụ thể trên resource/subresource cụ thể không?”. RBAC là một authorizer phổ biến; cluster còn có thể cấu hình các cơ chế authorizer khác theo API server.

**Admission** có thể mutate hoặc từ chối một request được authorize. Một người có quyền **create pods** vẫn có thể bị Pod Security Admission, ResourceQuota, validation hoặc admission webhook từ chối.

### 2.1. Đọc Pod được nhưng xem log không được

~~~bash
kubectl -n demo get pod api-0
kubectl -n demo logs api-0
~~~

Các quyền thường cần:

~~~yaml
# Xem object Pod
apiGroups: [""]
resources: ["pods"]
verbs: ["get"]

# Đọc log của Pod
apiGroups: [""]
resources: ["pods/log"]
verbs: ["get"]
~~~

Nếu chỉ có quyền đầu, **get pod** có thể thành công nhưng **logs** báo **Forbidden**. Không cần cấp **pods/exec** để đọc logs, vì exec mở một kênh thao tác bên trong container với rủi ro lớn hơn.

Một số câu lệnh kubectl có thể phát sinh API requests bổ sung tùy phiên bản/flags. Khi tối ưu least privilege, xem **request thực tế** và thử nghiệm đúng command path.

### 2.2. Tại sao phải cấp hạt mịn?

Một đội trực ca cần:

- **get/list/watch pods** để theo dõi trạng thái.
- **get pods/log** để chẩn đoán lỗi.
- **get services** để kiểm tra selector và port.

Họ không nhất thiết cần:

- **get secrets** (credential).
- **create pods/exec** (tương tác trong container).
- **patch deployments** (thay image/cấu hình).
- **create serviceaccounts/token** (xin bearer token).
- **bind**, **escalate**, **impersonate** (các quyền liên quan leo thang đặc quyền).

Tách quyền giúp giới hạn hậu quả của lỗi thao tác, token bị lộ và thay đổi ngoài quy trình.

## 3. Cấu trúc PolicyRule

Ví dụ một **Role** cho phép đọc Pod và logs:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Đây là **hai PolicyRules**. Một rule diễn tả tập API groups, resources và verbs được cho phép; request phải khớp các thuộc tính cần thiết mới được RBAC cho phép.

### 3.1. Những trường của một rule

| Field | Ví dụ | Tác dụng |
| --- | --- | --- |
| **apiGroups** | **[""]**, **["apps"]** | Group của API resource |
| **resources** | **["pods"]**, **["pods/log"]** | Tên resource/subresource |
| **verbs** | **["get","list"]** | Thao tác API |
| **resourceNames** | **["settings"]** | Chỉ định object names cho các request hỗ trợ |
| **nonResourceURLs** | **["/healthz"]** | Một số non-resource endpoints, không thuộc resource API |

**apiGroups không phải apiVersion**, **resources không phải Kind**, và **verbs không phải tên câu lệnh kubectl**. Đó là các authorization attributes do API server sử dụng.

### 3.2. Tổ hợp fields không ghép theo chỉ số

~~~yaml
- apiGroups: ["", "apps"]
  resources: ["pods", "deployments"]
  verbs: ["get", "list"]
~~~

Các danh sách không ghép phần tử cùng chỉ số (group[0] với resource[0]). Đây là một tập các tổ hợp group/resource/verb có thể khớp. Những cặp không tồn tại trong API không tự tạo resource mới.

Để chính sách dễ audit, thường tách rule theo nhóm:

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list"]
~~~

### 3.3. Quyền RBAC cộng dồn

Kubernetes RBAC theo mô hình **additive allow**, không có PolicyRule **deny** để loại bỏ quyền đã được cấp từ binding khác:

~~~text
Binding A: get pods
Binding B: list pods
Binding C: get secrets

Quyền RBAC hiệu dụng: get/list pods + get secrets.
Không có rule "deny get secrets" để trừ quyền Binding C.
~~~

Khi kiểm tra least privilege, phải kiểm kê **toàn bộ Roles, ClusterRoles và Bindings liên quan danh tính**, không chỉ Role mới được tạo. Một Role hẹp **không thu hồi** các quyền rộng đang có qua nhóm hoặc binding khác.

## 4. API group và cách tra cứu tài nguyên

### 4.1. Core group là chuỗi rỗng

Một Pod có manifest:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: api-0
  namespace: demo
~~~

nhưng RBAC dùng:

~~~yaml
apiGroups: [""]
resources: ["pods"]
verbs: ["get", "list", "watch"]
~~~

**Không viết apiGroups: ["v1"]** cho Pod. Core API group dùng chuỗi rỗng, còn **v1** là version.

Những core resources thường gặp:

- **pods**, **services**, **configmaps**, **secrets**, **serviceaccounts**.
- **persistentvolumeclaims** là namespaced resource.
- **nodes**, **persistentvolumes**, **namespaces** thuộc core group nhưng cluster-scoped.
- **events** của core group; cluster cũng có API group **events.k8s.io** tùy cách clients dùng.

### 4.2. Các named API groups

| Manifest apiVersion | Kind | apiGroups | resources |
| --- | --- | --- | --- |
| **v1** | Pod | **[""]** | **["pods"]** |
| **v1** | Secret | **[""]** | **["secrets"]** |
| **apps/v1** | Deployment | **["apps"]** | **["deployments"]** |
| **apps/v1** | StatefulSet | **["apps"]** | **["statefulsets"]** |
| **batch/v1** | Job | **["batch"]** | **["jobs"]** |
| **batch/v1** | CronJob | **["batch"]** | **["cronjobs"]** |
| **autoscaling/v2** | HorizontalPodAutoscaler | **["autoscaling"]** | **["horizontalpodautoscalers"]** |
| **networking.k8s.io/v1** | NetworkPolicy | **["networking.k8s.io"]** | **["networkpolicies"]** |
| **networking.k8s.io/v1** | Ingress | **["networking.k8s.io"]** | **["ingresses"]** |
| **policy/v1** | PodDisruptionBudget | **["policy"]** | **["poddisruptionbudgets"]** |
| **rbac.authorization.k8s.io/v1** | Role | **["rbac.authorization.k8s.io"]** | **["roles"]** |
| **rbac.authorization.k8s.io/v1** | RoleBinding | **["rbac.authorization.k8s.io"]** | **["rolebindings"]** |
| **storage.k8s.io/v1** | StorageClass | **["storage.k8s.io"]** | **["storageclasses"]** |
| **gateway.networking.k8s.io/v1** | HTTPRoute | **["gateway.networking.k8s.io"]** | **["httproutes"]** nếu CRD có cài |

**Gateway API là CRD mở rộng**, không mặc định có sẵn trên mọi cluster. Role cho phép **httproutes** không tự cài CRDs hoặc controller.

### 4.3. Kind và resource plural name không giống nhau

~~~text
Kind Deployment -> resource "deployments"
Kind Pod -> resource "pods"
Kind PodDisruptionBudget -> resource "poddisruptionbudgets"
Kind HTTPRoute -> resource "httproutes" nếu CRD đã cài
~~~

Không viết **resources: ["Deployment"]** chỉ vì manifest có **kind: Deployment**. Với custom resources, **group**, **plural**, **scope** và **subresources** được định nghĩa trong CRD; không đoán theo tên Kind.

### 4.4. Tra cứu group/resource có thật

~~~bash
kubectl api-resources
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
kubectl api-resources --api-group=apps
kubectl api-resources --api-group=networking.k8s.io
kubectl api-resources --api-group=rbac.authorization.k8s.io
~~~

Ví dụ đầu ra:

~~~text
NAME          SHORTNAMES   APIVERSION   NAMESPACED   KIND
pods          po           v1           true         Pod
deployments   deploy       apps/v1      true         Deployment
~~~

Lệnh discovery cho biết **resource plural**, group/version và scope mà API server đang phục vụ. Subresources có thể cần xem discovery chi tiết/CRD schema/tài liệu API; không suy chỉ từ kết quả ngắn rằng mọi subresource đều xuất hiện như resource gốc.

### 4.5. Version không phải giá trị cấp phép

~~~yaml
apiVersion: apps/v1
kind: Deployment
~~~

cần tách thành:

~~~text
API group: apps
API version: v1
RBAC resources: deployments
~~~

Trong PolicyRule, **apiGroups: ["apps"]**, không phải **["apps/v1"]**. RBAC không cung cấp field để cấp riêng một version của cùng resource; nếu cần ràng buộc schema/fields, dùng validation/admission và compatibility policy phù hợp.

## 5. Resource là gì và được biểu diễn ra sao?

**Resource** trong RBAC là **tên API resource**, không phải tên object, không phải file YAML và không phải tên container.

Ví dụ:

~~~yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get"]
~~~

cho phép **get Deployment resources** trong phạm vi mà RoleBinding/ClusterRoleBinding cấp. Nó không phải quyền riêng cho một Deployment có tên **deployments**, và không cấp **get Pod**.

### 5.1. Resource type khác object name

Xét:

~~~text
Group: apps
Resource: deployments
Namespace: shop
Object name: checkout-api
Verb: get
~~~

Một request get:

~~~text
GET /apis/apps/v1/namespaces/shop/deployments/checkout-api
~~~

có thể khớp PolicyRule:

~~~yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get"]
~~~

nếu identity đã được bind Role/ClusterRole đúng phạm vi. Nếu muốn giới hạn một số thao tác theo **tên checkout-api**, dùng **resourceNames** theo điều kiện ở phần sau, không ghi tên object vào **resources**.

### 5.2. Namespaced và cluster-scoped resources

**Pod, Service, Deployment, ConfigMap, Secret, Role, RoleBinding, PVC** thường là namespaced.

**Node, Namespace, PersistentVolume, StorageClass, ClusterRole, ClusterRoleBinding** thường là cluster-scoped.

Một **Role** trong namespace **shop** chỉ cấp quyền tài nguyên namespaced trong namespace đó. Nó không cấp quyền get **nodes** toàn cluster chỉ vì apiGroups/resources có vẻ hợp lệ.

Ví dụ muốn xem Node metadata thường phải dùng **ClusterRole** và **ClusterRoleBinding** phù hợp:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: node-metadata-reader-example
rules:
  - apiGroups: [""]
    resources: ["nodes"]
    verbs: ["get", "list"]
~~~

Đây chỉ là **định nghĩa quyền**, chưa cấp cho ai cho đến khi có binding đúng. Trong môi trường thực, quyền đọc Node có thể tiết lộ cấu trúc hạ tầng; không cấp cluster-scoped rights chỉ vì một namespace troubleshooting cần xem Pod.

### 5.3. Một rule có nhiều resources

~~~yaml
- apiGroups: [""]
  resources: ["pods", "services", "configmaps"]
  verbs: ["get", "list", "watch"]
~~~

Mỗi resource trong danh sách nhận những verbs được liệt kê. Không có nghĩa quyền **watch** chỉ áp dụng resource cuối. Nếu muốn **get Secrets nhưng không list Secrets**, hãy tách rule và cân nhắc lại mức truy cập Secret cần thiết.

### 5.4. Đừng cấp quyền root resource để chữa lỗi subresource

Một operator có thể có:

~~~yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get", "list"]
~~~

nhưng khi muốn scale Deployment, API request đến **deployments/scale**. Cần phân biệt quyền vào **root resource** với **subresource**; việc chép thêm **update deployments** có thể rộng hơn cần thiết và không phải mô hình least privilege mong muốn.

## 6. Subresource: cùng object nhưng API endpoint và quyền riêng

**Subresource** là một endpoint con của resource, thường tách một chức năng đặc biệt để API server áp schema, trạng thái và quyền độc lập.

Cú pháp phổ biến của RBAC:

~~~yaml
resources: ["<resource>/<subresource>"]
~~~

Ví dụ **pods/log**, **pods/exec**, **deployments/scale**, **deployments/status**. Dấu **/** có ý nghĩa thật trong resource string.

### 6.1. Pod logs: pods/log

~~~yaml
apiGroups: [""]
resources: ["pods/log"]
verbs: ["get"]
~~~

thường cho phép gọi endpoint log của Pod, ví dụ:

~~~bash
kubectl -n shop logs checkout-api-abc123 --container=app
~~~

**get pods** không tự cấp **get pods/log**, và **get pods/log** cũng không tự cấp **list pods**. Một số kubectl invocations cần đọc metadata hoặc tìm Pod bằng label; để workflow hoạt động, có thể cần kết hợp quyền **get/list pods** nhưng vẫn không cần **pods/exec**.

**Logs có thể chứa dữ liệu nhạy cảm** nếu ứng dụng in token/credential/personal data. Dù chỉ là quyền get, quyền này cần được phê duyệt theo phân loại dữ liệu logs.

### 6.2. Interactive exec: pods/exec

~~~yaml
apiGroups: [""]
resources: ["pods/exec"]
verbs: ["create"]
~~~

Đây là một quyền thường được dùng cho **kubectl exec** qua endpoint connect/upgrade:

~~~bash
kubectl -n shop exec pod/checkout-api-abc123 -- id
~~~

**Lưu ý:** Verb Kubernetes **create** ở đây không nhất thiết có nghĩa tạo thêm một object Pod mới trong etcd; nó là **authorization verb** cho thao tác kết nối exec vào một Pod.

Khả năng protocol/HTTP verb của clients có thể thay đổi theo phiên bản. Hãy kiểm tra access review/audit cho đường kết nối thực, nhưng **không cấp quyền exec rộng** chỉ để chữa một công cụ hỗ trợ không còn kết nối được.

**Rủi ro:** Khi exec vào container, người được cấp quyền có thể đọc file trong container, dữ liệu ứng dụng, các Secret/token volume được mount và trong một số trường hợp tác động workload. Quyền **pods/exec** có thể nguy hiểm gần tương đương quyền thao tác container được tiếp cận.

### 6.3. Port-forward: pods/portforward

~~~yaml
apiGroups: [""]
resources: ["pods/portforward"]
verbs: ["create"]
~~~

Quyền này thường liên quan:

~~~bash
kubectl -n shop port-forward pod/checkout-api-abc123 18080:8080
~~~

Một số workflows **port-forward Service** cần truy vấn Service/Pod để chọn Pod và sau đó dùng Pod port-forward endpoint. Quyền port-forward không phải quyền “chỉ xem network config”: nó có thể mở đường truy cập tới cổng ứng dụng nội bộ và bỏ qua con đường Ingress/Gateway bình thường.

**Không cấp pods/portforward toàn namespace** cho người chỉ cần đọc Service endpoints nếu chưa đánh giá rủi ro truy cập DB/admin/debug ports.

### 6.4. Attach vào container: pods/attach

~~~yaml
apiGroups: [""]
resources: ["pods/attach"]
verbs: ["create"]
~~~

Quyền này cho phép tương tác với stdin/stdout của container hiện hữu trong những trường hợp API/client hỗ trợ. Không nhầm nó với Pod resource **get/list**, hoặc VolumeAttachment trong storage; đây là **subresource của Pod**, không phải CSI volume attach.

### 6.5. Scale: deployments/scale

~~~yaml
apiGroups: ["apps"]
resources: ["deployments/scale"]
verbs: ["get", "update", "patch"]
~~~

Dùng cho thao tác **scale subresource**. Ví dụ:

~~~bash
kubectl -n shop scale deployment checkout-api --replicas=5
~~~

Tùy client và cách thực thi, có thể cần **get/update** scale subresource hoặc các quyền khác liên quan đọc target. Rule phải được thiết kế theo nhu cầu thực và thử với đúng phiên bản CLI.

**Quyền update deployments/scale không đồng nghĩa được đổi container image hoặc Pod template**. Đây là lý do subresource có ích cho separation of duties.

Ngược lại, cấp **patch deployments** root resource có thể cho phép thay nhiều trường quan trọng của Deployment nếu không có admission policy ngăn chặn. Đừng cấp root patch khi chỉ cần scale.

### 6.6. Status: deployments/status

~~~yaml
apiGroups: ["apps"]
resources: ["deployments/status"]
verbs: ["get", "update", "patch"]
~~~

Kubernetes controller thường cập nhật **status** để phản ánh observed state, ví dụ **availableReplicas**, **conditions**. Các quyền update/patch trên **status subresource** thường dành cho controller/operator có trách nhiệm, không phải tài khoản CI/CD thay image.

**Không cấp update deployments/status** cho người dùng ứng dụng chỉ vì họ cần đọc Deployment status; **get deployments** thường đã đủ để đọc status trong response của root resource.

Điểm quan trọng: **root resource** và **status subresource** được kiểm tra quyền theo các API endpoints khác nhau. Muốn quyết định chính xác quyền của một câu lệnh hoặc controller, đọc requests/audit, không đoán theo tên field YAML.

### 6.7. Những subresource khác cần nhận diện

| Subresource | Nhóm API điển hình | Verb thông dụng | Mục đích/rủi ro |
| --- | --- | --- | --- |
| **pods/log** | **""** | **get** | Đọc logs; có thể chứa thông tin nhạy cảm |
| **pods/exec** | **""** | **create** | Chạy command trong container |
| **pods/attach** | **""** | **create** | Tương tác stream container |
| **pods/portforward** | **""** | **create** | Kết nối tới port Pod |
| **pods/ephemeralcontainers** | **""** | **update**, **patch** | Thêm ephemeral debug container, rất nhạy cảm |
| **pods/status** | **""** | **get**, **update**, **patch** | Quan sát/cập nhật status của Pod |
| **deployments/status** | **apps** | **get**, **update**, **patch** | Trạng thái controller của Deployment |
| **deployments/scale** | **apps** | **get**, **update**, **patch** | Số replicas qua scale API |
| **statefulsets/scale** | **apps** | **get**, **update**, **patch** | Scale StatefulSet |
| **replicasets/scale** | **apps** | **get**, **update**, **patch** | Scale ReplicaSet |
| **serviceaccounts/token** | **""** | **create** | Yêu cầu bearer token qua TokenRequest; rất nhạy cảm |
| **nodes/proxy** | **""** | **get** và verbs tùy request | Proxy đến node/kubelet; quyền rộng, cần tránh cấp không cần thiết |

Bảng là các ví dụ quan trọng, **không phải danh mục đầy đủ hoặc lời cam kết mọi API/kubectl version dùng chính xác một verb**. Với CRDs, subresources phụ thuộc cách CRD khai báo và controller.

### 6.8. Phân biệt resourceNames và subresource

Hai điều sau là khác nhau:

~~~yaml
# Resource con của Pod, không phải tên của một Pod:
resources: ["pods/log"]

# Chỉ object Pod tên api-0 (khi operation hỗ trợ):
resourceNames: ["api-0"]
~~~

Muốn giới hạn đọc log Pod **api-0** theo tên, có thể cần cả **resources: ["pods/log"]** và **resourceNames: ["api-0"]**. Tên Pod do Deployment tạo thường thay đổi khi rollout, nên giới hạn cố định có thể làm observability bị lỗi sau Pod replacement.

## 7. Verb: hành động thực sự được kiểm tra

Một **verb** trong RBAC là **Kubernetes authorization verb**. Nó liên hệ tới hành động trên API resources, nhưng không đồng nhất hoàn toàn với tên lệnh kubectl hay mọi HTTP verb trong protocol.

### 7.1. Các verbs phổ biến

| Verb | Ý nghĩa thường gặp | Ví dụ về nhu cầu |
| --- | --- | --- |
| **get** | Đọc một object đã xác định tên | Xem ConfigMap cụ thể, đọc Pod |
| **list** | Liệt kê các objects theo collection scope | Xem các Pods trong namespace |
| **watch** | Nhận luồng các thay đổi qua API watch | Controller/monitor cập nhật khi objects đổi |
| **create** | Tạo resource hoặc gọi một số subresource connect/token operations | Tạo Pod, pods/exec, serviceaccounts/token |
| **update** | Gửi object cập nhật kiểu replace | PUT update Deployment/scale |
| **patch** | Sửa một phần object/subresource | PATCH Deployment template hoặc scale |
| **delete** | Xóa một object theo tên | Xóa Pod thử nghiệm |
| **deletecollection** | Xóa một collection đối tượng theo API | Tác động lớn, thường không cần |
| **impersonate** | Gửi request dưới danh tính user/group/SA được phép | Debug/audit có kiểm soát |
| **bind** | Cho phép binding một Role/ClusterRole theo cơ chế chống escalation | Nhạy cảm khi sửa RBAC |
| **escalate** | Cho phép tạo/sửa Role/ClusterRole chứa quyền cao hơn đang có theo điều kiện API | Rất nhạy cảm |
| **approve**, **sign** | Verbs đặc thù cho một số workflow như CSR | Chỉ cấp theo API-specific protocol |

Không đoán rằng **get** tự bao gồm **list** hoặc **watch**. Mỗi verb là một quyền có thể cấp tách biệt.

### 7.2. get khác list và watch

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get"]
~~~

Người có quyền này có thể lấy ConfigMap **khi biết tên** trong phạm vi được bind, nhưng không tự có quyền:

~~~bash
kubectl -n shop get configmaps
kubectl -n shop get configmaps --watch
~~~

Lệnh liệt kê cần **list**, còn chế độ watch cần **watch** (có thể có request list ban đầu tùy client). Với controllers, chỉ có get thường không đủ để duy trì cache/informer, vì informer cần list/watch.

### 7.3. update khác patch

~~~yaml
- apiGroups: ["apps"]
  resources: ["deployments"]
  verbs: ["update"]
~~~

khác:

~~~yaml
- apiGroups: ["apps"]
  resources: ["deployments"]
  verbs: ["patch"]
~~~

**update** thường ứng với thay thế object qua PUT, còn **patch** ứng với PATCH các field theo patch type (JSON Patch, Merge Patch, Strategic Merge Patch hoặc Server-Side Apply tùy endpoint).

Một số lệnh **kubectl apply** hoạt động theo create khi object chưa có và patch/update khi đã tồn tại, tùy client mode và API interactions. **Không viết một Role chỉ có patch rồi chắc chắn tuyên bố mọi kubectl apply sẽ thành công**. Kiểm tra đúng thao tác create/update/patch của pipeline đang dùng.

### 7.4. delete khác deletecollection

~~~yaml
verbs: ["delete"]
~~~

không đồng nghĩa:

~~~yaml
verbs: ["deletecollection"]
~~~

**deletecollection** có thể xóa hàng loạt resources theo một collection request. Không cấp nếu CI/CD chỉ cần xóa một named Deployment/Pod khi rollback.

Lệnh kubectl có thể chọn xóa từng object theo tên hoặc thực hiện collection-level API operations tùy flags/client; xem audit/API thực.

### 7.5. Một dòng CLI có thể cần nhiều verbs

~~~bash
kubectl -n shop rollout status deployment/checkout-api
kubectl -n shop logs deployment/checkout-api
kubectl -n shop scale deployment/checkout-api --replicas=4
~~~

Tùy phiên bản kubectl và API path:

- **rollout status** thường cần đọc/watch Deployment và trạng thái mà controller cập nhật.
- **logs deployment/...** cần tìm Pod phù hợp rồi đọc **pods/log**.
- **scale** có thể đọc target/scale object và update scale subresource.

**Tài liệu lệnh kubectl không phải bản đặc tả duy nhất của RBAC**. Dùng **kubectl auth can-i**, audit và thử với đúng user/ServiceAccount để tìm tập rights tối thiểu.

## 8. Wildcard verbs/resources/API groups: dễ cấp quá rộng

Có thể viết:

~~~yaml
apiGroups: ["*"]
resources: ["*"]
verbs: ["*"]
~~~

nhưng đây là **quyền bao trùm hiện tại và có nguy cơ bao gồm resources/subresources mới được bổ sung trong tương lai**. Trong Role namespaced, nó vẫn bị giới hạn phạm vi namespace khi bind bằng RoleBinding, nhưng đủ mạnh để kiểm soát nhiều tài nguyên nhạy cảm trong namespace.

### 8.1. Wildcard không phải cách chữa lỗi Forbidden

Nếu CI/CD không tạo được Deployment, **đừng cấp * trên mọi resource**. Xác định:

- Group đúng **apps**.
- Resource đúng **deployments**.
- Verb thực sự **create**, **patch** hoặc **update**.
- Namespace và binding đúng.
- Pipeline có thao tác kèm theo đọc/watching Pods hay Events không.

### 8.2. Future CRD risk

Một ClusterRole có:

~~~yaml
apiGroups: ["*"]
resources: ["*"]
verbs: ["get", "list", "watch"]
~~~

có thể cho phép đọc các CRDs mới được cài sau này, bao gồm tài nguyên có dữ liệu nội bộ nhạy cảm nếu chúng khớp wildcard. Danh sách quyền **nở rộng khi API surface thay đổi**, dù người quản trị không sửa Role.

Với controller cần một CRD cụ thể, nên chỉ rõ group và plural resource đó:

~~~yaml
apiGroups: ["example.platform.io"]
resources: ["workloadpolicies"]
verbs: ["get", "list", "watch"]
~~~

Đây là group/resource giả định dùng để minh họa, không tự tồn tại ở cluster. **Tra cứu CRD thực** trước khi đưa vào manifest production.

## 9. resourceNames: giới hạn object name, không phải label selector

**resourceNames** là danh sách tên object được cho phép cho **những API operations xác định được resource name**.

Ví dụ chỉ đọc ConfigMap tên **public-settings**:

~~~yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["public-settings"]
verbs: ["get"]
~~~

Với binding đúng namespace, identity được cấp có thể **get public-settings**, nhưng không tự có quyền get **private-settings**.

### 9.1. Resource type khác resourceNames

~~~yaml
# Loại object của API
resources: ["configmaps"]

# Tên cụ thể của object
resourceNames: ["public-settings"]
~~~

Ví dụ:

~~~bash
kubectl -n shop get configmap public-settings
kubectl -n shop get configmap private-settings
~~~

Rule trên chỉ khớp yêu cầu **get public-settings**, không khớp yêu cầu thứ hai.

**resourceNames không hỗ trợ prefix/wildcard hoặc label selector** như **app=checkout**. Nếu cần giới hạn create/update theo labels, fields hoặc naming convention, phải dùng namespace partitioning, admission policy hoặc một cơ chế authorization khác phù hợp, không gán resourceNames thành biểu thức.

### 9.2. list/watch cần metadata.name field selector

Một rule:

~~~yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["public-settings"]
verbs: ["get", "list", "watch"]
~~~

không đồng nghĩa user có thể **list toàn bộ** ConfigMaps. Với **list/watch** được giới hạn theo tên, request phải có **field selector metadata.name** tương ứng để authorization xét được object name.

~~~bash
# Không khớp resourceNames nếu list collection không lọc tên:
kubectl -n shop get configmaps

# Truy vấn collection chỉ chọn public-settings:
kubectl -n shop get configmaps \
  --field-selector=metadata.name=public-settings

kubectl -n shop get configmaps --watch \
  --field-selector=metadata.name=public-settings
~~~

Kết quả còn tùy API interactions của client; hiểu nguyên tắc authorization trước khi kết luận lỗi. Named GET **kubectl get configmap public-settings** có thể được phép dù unfiltered collection list bị chặn.

### 9.3. Không dùng resourceNames để giới hạn create

Với **create**, authorization thường xử lý collection endpoint, chưa có resource name theo cách named request. Vì vậy **RBAC không hỗ trợ hạn chế create chỉ theo resourceNames**. **deletecollection** cũng không được hạn chế như named delete.

Cấu hình sau **không đạt kỳ vọng** “chỉ được tạo ConfigMap public-settings”:

~~~yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["public-settings"]
verbs: ["create"]
~~~

Nếu muốn chính sách tạo object chỉ theo tên hợp lệ:

- Dùng **admission policy** kiểm tra metadata.name/labels.
- Sử dụng namespace riêng và Role hẹp.
- Ủy thác resource creation qua một controller có validation.
- Dùng GitOps review/approval thay vì cho operator create tùy ý.

### 9.4. Pod names thay đổi qua rollout

~~~yaml
apiGroups: [""]
resources: ["pods/log"]
resourceNames: ["checkout-api-abc123"]
verbs: ["get"]
~~~

Deployment có thể tạo Pod mới **checkout-api-def456**. Quyền logs gắn cứng tên cũ sẽ không tự cho đọc logs Pod mới. Nếu cần observability theo Deployment, có thể dùng **namespace-scoped logs permission** hoặc một logging backend quản lý identity/tenant authorization, thay vì cố cấp RBAC theo selector label của Pod.

## 10. Role, ClusterRole và Binding: phạm vi quyền

Một Role/ClusterRole định nghĩa **được làm gì**, còn RoleBinding/ClusterRoleBinding gắn quyền cho **ai** và với phạm vi phù hợp.

~~~mermaid
flowchart TD
    ID["User / Group / ServiceAccount"] --> RB["RoleBinding trong shop"]
    RB --> R["Role trong shop"]
    ID --> RCB["RoleBinding trong shop -> ClusterRole"]
    RCB --> CR["ClusterRole có thể tái sử dụng"]
    ID --> CB["ClusterRoleBinding toàn cluster"]
    CB --> CR
~~~

### 10.1. Role + RoleBinding

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    verbs: ["get", "list"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: config-reader-binding
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: app-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: config-reader
~~~

Đây là mô hình cấp quyền **trong shop**. ServiceAccount **app-reader** phải tồn tại nếu workload dùng nó; roleRef chỉ tới Role **config-reader** ở namespace shop.

### 10.2. ClusterRole + RoleBinding

Một ClusterRole có thể được dùng như mẫu quyền tái sử dụng:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: read-pods-shared
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: read-pods-shop
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: app-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: read-pods-shared
~~~

**ClusterRole tồn tại ở cấp cluster nhưng RoleBinding chỉ cấp quyền resource namespaced trong shop**. Không có quyền xem Pods mọi namespace trừ khi có binding tương ứng khác.

### 10.3. ClusterRole + ClusterRoleBinding

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRoleBinding
metadata:
  name: cluster-observer-binding-example
subjects:
  - kind: Group
    name: platform-observers
    apiGroup: rbac.authorization.k8s.io
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: ClusterRole
  name: cluster-observer
~~~

Đây chỉ là **Binding mẫu**; ClusterRole **cluster-observer** phải tồn tại và được phê duyệt riêng. ClusterRoleBinding có thể cấp quyền namespaced trên toàn cluster cùng quyền cluster-scoped nếu ClusterRole chứa chúng.

**Không cấp ClusterRoleBinding chỉ để đọc Pods trong một namespace**.

### 10.4. Subject ServiceAccount có namespace riêng

RoleBinding nằm ở **shop** có thể tham chiếu ServiceAccount **deploy-bot** ở namespace **automation**:

~~~yaml
subjects:
  - kind: ServiceAccount
    name: deploy-bot
    namespace: automation
~~~

ServiceAccount vẫn có danh tính **system:serviceaccount:automation:deploy-bot**, còn quyền từ RoleBinding được áp dụng trong **shop**. Đây là cách một ServiceAccount có thể được cấp quyền trên nhiều namespaces qua nhiều RoleBindings; cần audit các binding cross-namespace.

### 10.5. RoleBinding không cấp cluster-scoped resources

Một ClusterRole có quyền **get nodes** nhưng chỉ được bind bằng **RoleBinding** trong shop **không làm phát sinh quyền get nodes toàn cluster**. RoleBinding chỉ có phạm vi namespace; đọc cluster-scoped resource cần cluster-scoped permission/binding phù hợp.

### 10.6. roleRef immutable

Trường **roleRef** của RoleBinding/ClusterRoleBinding là **immutable**. Muốn đổi sang Role/ClusterRole khác, thường phải xóa và tạo lại Binding (hoặc tạo binding mới) theo quy trình review/audit, không cập nhật roleRef trực tiếp trên object hiện hữu.

### 10.7. Role không có Binding thì không tự cấp quyền

~~~yaml
kind: Role
metadata:
  name: namespace-viewer
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
~~~

Role chỉ là policy object. Nếu ServiceAccount vẫn nhận 403, kiểm tra **subjects**, **roleRef**, namespace và các bindings; đừng vội mở rộng verbs/resource.

## 11. nonResourceURLs: endpoints không thuộc resource API

Một số endpoints của API server là non-resource URLs:

~~~text
/healthz
/livez
/readyz
/version
/metrics
~~~

Chúng **không được kiểm tra như get pods hoặc get deployments**, mà dùng **nonResourceURLs** cùng verbs được hỗ trợ.

Ví dụ ClusterRole chỉ cho một số health endpoints:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: ClusterRole
metadata:
  name: apiserver-health-checker-example
rules:
  - nonResourceURLs: ["/healthz", "/livez", "/readyz"]
    verbs: ["get"]
~~~

**Đây là health endpoints của Kubernetes API server**, không phải Pod probes hay Service HTTP endpoints của ứng dụng.

### 11.1. /metrics của API server khác metrics.k8s.io

**/metrics** của API server là non-resource endpoint có thể lộ số liệu vận hành; không cấp đại trà.

Trong khi aggregated **metrics.k8s.io** cung cấp resource API, ví dụ:

~~~yaml
apiGroups: ["metrics.k8s.io"]
resources: ["pods"]
verbs: ["get", "list"]
~~~

Rule này (nếu Metrics API có cài) dành cho **PodMetrics resources**, không phải quyền **get /metrics**.

### 11.2. URL wildcards cũng có rủi ro

Non-resource URL rules có thể dùng wildcard/prefix patterns theo semantics API. Nếu cấp quá rộng, user có thể truy cập nhiều endpoints khác hoặc mới xuất hiện sau nâng cấp. Chỉ khai báo endpoint thật sự cần.

### 11.3. Phạm vi cluster

Non-resource URL request **không có namespace**; không kỳ vọng RoleBinding namespaced sẽ cấp quyền cho nó như Pod API request. Thông thường cần **ClusterRole + ClusterRoleBinding** với identity được giới hạn.

Không dùng quyền nonResourceURLs để truy cập health endpoint của chính ứng dụng qua Service; đó là traffic ứng dụng/network, không phải Kubernetes API Server non-resource authorization.

## 12. Custom resources và subresources của CRDs

Khi operator/extension cài **CustomResourceDefinition (CRD)**, một API group và tên plural resource mới có thể xuất hiện. Ví dụ một CRD giả định:

~~~yaml
spec:
  group: example.platform.io
  names:
    kind: WorkloadPolicy
    plural: workloadpolicies
  scope: Namespaced
  versions:
    - name: v1
      served: true
      storage: true
      subresources:
        status: {}
~~~

Nếu CRD này thực sự được cài, quyền xem root resource có thể là:

~~~yaml
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies"]
  verbs: ["get", "list", "watch"]
~~~

Quyền operator sửa status có thể là:

~~~yaml
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies/status"]
  verbs: ["get", "update", "patch"]
~~~

Đây là **CRD giả định cho mục đích minh họa**, không phải file CRD đầy đủ để apply. Chỉ những subresources được API hỗ trợ mới có thể được gọi; không suy mọi CRD có **/status** hoặc **/scale**.

### 12.1. Vì sao operator thường cần status subresource?

Một operator điển hình:

1. Đọc custom resource chứa **desired state**.
2. Tạo/sửa Deployment, Service hoặc ConfigMap được quản lý bằng tài khoản controller riêng.
3. Cập nhật **status.conditions** để ghi reconcile result.

Phân tách trách nhiệm:

~~~yaml
# User/operator triển khai spec theo quyền được cấp
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies"]
  verbs: ["get", "create", "patch", "update"]

# Controller cập nhật observed status
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies/status"]
  verbs: ["get", "patch", "update"]
~~~

**Không cấp controller update toàn bộ custom resource** nếu chỉ cần patch status, trừ khi implementation thực sự yêu cầu.

### 12.2. CRD scale subresource cần schema riêng

Nếu CRD định nghĩa **scale** subresource đúng JSON paths/schema, HPA hoặc clients hỗ trợ có thể thao tác **workloadpolicies/scale**. Nếu không, thêm một RBAC rule **resources: ["workloadpolicies/scale"]** không tự tạo endpoint đó.

### 12.3. Gateway API, Karpenter và metrics API

Các nhóm như:

~~~text
gateway.networking.k8s.io -> httproutes, gateways
karpenter.sh -> nodepools, nodeclaims (khi hỗ trợ)
metrics.k8s.io -> metrics resources (khi aggregated API được cài)
~~~

chỉ tồn tại khi cluster có CRDs/aggregated APIs tương ứng. RBAC grant đúng group/resource **không cài controller, không tạo CRD và không khiến dataplane tự hoạt động**.

**Tra cứu API discovery và CRD schema của cluster thật** trước khi copy policies từ cluster khác. Tránh dùng wildcard để chữa lỗi không có resource type.

## 13. Những quyền nhạy cảm và leo thang đặc quyền

### 13.1. get/list Secrets

~~~yaml
apiGroups: [""]
resources: ["secrets"]
verbs: ["get", "list"]
~~~

Người được cấp có thể đọc Secret objects trong phạm vi binding, bao gồm trường data thường hiển thị dưới dạng base64. **Base64 là encoding, không phải encryption**.

Ngay cả **get** một Secret có tên cũng là quyền nhạy cảm, còn **list** nhiều Secrets mở rộng đáng kể phạm vi dữ liệu. Không cấp get/list secrets cho một support role chỉ cần xem Pod events/logs.

### 13.2. create Pods và quyền truy cập Secrets gián tiếp

Một danh tính không có **get secrets** nhưng có **create pods** trong namespace có thể trong một số tình huống tạo Pod mount Secret cùng namespace và đọc file bằng container mới. Tương tự, quyền sửa Pod template Deployment có thể đưa container/image/volumeMounts khác vào workload.

Vì vậy:

- **create/update/patch Pods và Deployments** phải được xem là quyền nhạy cảm.
- Dùng **namespace isolation**, admission policy, Pod Security, image policy, tenant RBAC.
- Không coi việc từ chối get Secrets là bảo vệ hoàn chỉnh nếu vẫn cho tạo/exec Pod chứa credentials.
- Kiểm tra **pods/exec**, **pods/attach**, **pods/ephemeralcontainers**, **pods/portforward** trong mọi support roles.
- Có audit và phê duyệt debug sessions production.

### 13.3. serviceaccounts/token

~~~yaml
apiGroups: [""]
resources: ["serviceaccounts/token"]
verbs: ["create"]
~~~

Quyền gọi **TokenRequest** có thể cấp bearer token đại diện một ServiceAccount trong phạm vi được phép. Nếu ServiceAccount có quyền rộng, token có thể được dùng để gọi API phù hợp identity/audience, nên phải xem đây là **đường vào quan trọng của mô hình quyền**.

Quyền **create serviceaccounts/token** khác **create serviceaccounts**. Khi một automation thực sự cần TokenRequest, giới hạn namespace/target names và audience/TTL theo platform security; tránh cấp toàn namespace chỉ để debug một lệnh kubectl.

### 13.4. impersonate: thử dưới danh tính khác

~~~yaml
apiGroups: [""]
resources: ["serviceaccounts"]
verbs: ["impersonate"]
~~~

Đây là ví dụ một quyền **rất nhạy cảm**. Nếu cấp quá rộng, người dùng có thể gửi request dưới danh tính ServiceAccount khác theo API impersonation. Việc impersonate **users**, **groups** hoặc **serviceaccounts** có cách biểu diễn RBAC resource tương ứng; cần hạn chế target identity bằng **resourceNames** hoặc chính sách platform được hỗ trợ khi thích hợp.

**Không cấp quyền impersonate toàn cluster cho người chỉ muốn chạy kubectl auth can-i --as**. Hãy để admin được ủy quyền chạy access review hoặc dùng cơ chế kiểm tra được cấp quyền phù hợp.

### 13.5. bind và escalate: cơ chế chống tự nâng quyền

Kubernetes có kiểm tra chống privilege escalation khi user tạo/chỉnh **Role/ClusterRole** hoặc tạo **RoleBinding/ClusterRoleBinding**. Thông thường người dùng không được tự tạo Role chứa quyền họ chưa sở hữu, hay bind tới một Role cao quyền, trừ khi thỏa điều kiện hoặc được cấp verbs đặc biệt.

Hai verbs:

- **escalate:** cho phép vượt cơ chế kiểm tra một số tình huống tạo/chỉnh Role/ClusterRole, rất nhạy cảm.
- **bind:** cho phép bind tới Role/ClusterRole trong những tình huống được quy định, cũng rất nhạy cảm.

Ví dụ một admin có thể cấp quyền bind **một ClusterRole cụ thể** theo chính sách, chứ không cần toàn bộ ClusterRoles:

~~~yaml
apiGroups: ["rbac.authorization.k8s.io"]
resources: ["clusterroles"]
resourceNames: ["approved-deployer"]
verbs: ["bind"]
~~~

**Không copy rule này cho CI/CD mà không review**. Người có quyền tạo RoleBinding/ClusterRoleBinding cùng bind tới Role cao quyền có thể cấp quyền đó cho chính mình/người khác theo scope phù hợp.

### 13.6. Quyền trên /proxy, ephemeralcontainers và debug

Một số subresources mở các kết nối nhạy cảm:

- **pods/exec**: chạy lệnh trong container.
- **pods/attach**: attach streams.
- **pods/portforward**: kết nối tới ports nội bộ.
- **pods/ephemeralcontainers**: thêm container debug.
- **nodes/proxy**: có thể truy cập proxy vào kubelet/node APIs, rủi ro lớn.

Không cấp các quyền này để chữa lỗi **kubectl logs** hoặc metrics. Một quyền nghe có vẻ “quan sát” ở tầng CLI có thể cho phép tương tác sâu vào runtime.

### 13.7. RBAC không phải security boundary duy nhất

Một thiết kế thực tế có nhiều lớp:

~~~mermaid
flowchart TD
    ID["Authentication / identity"] --> RB["RBAC / authorization"]
    RB --> AD["Admission / quotas / Pod Security"]
    AD --> NET["NetworkPolicy, firewall, TLS"]
    NET --> FS["Filesystem permissions / Secret mounts"]
    FS --> AUD["Audit, monitoring, incident response"]
~~~

RBAC không tự bảo vệ file Secret đã được ứng dụng đưa vào image, logs hoặc mount world-readable. Nó cũng không thay thế NetworkPolicy, TLS, image signing, security context và khóa quyền cloud provider.

## 14. Lab: Role chỉ cho phép đọc có chủ đích

Lab sử dụng namespace **rbac-rule-lab**, một ServiceAccount **observer-sa**, hai ConfigMaps không nhạy cảm để thử **resourceNames**, một Role và một RoleBinding. Mục tiêu là quan sát sự khác biệt giữa:

- **get configmaps** bị giới hạn theo **resourceNames**.
- **get/list pods** để xem metadata Pod.
- **get pods/log** để đọc log nếu có Pod phù hợp trong namespace.
- **không có** quyền **get secrets**, **create pods/exec**, **patch deployments**, **create serviceaccounts/token**.

**Lab không thực sự cần Pod/container chạy** vì có thể kiểm tra PolicyRule bằng authorization API. Không tạo credential thật, không dùng ServiceAccount token để đăng nhập, không sửa tài nguyên production, không yêu cầu Node/ClusterRoleBinding.

### 14.1. Điều kiện thực hành

- Kubernetes cluster **lab/staging được cấp phép**; xác nhận đúng kubectl context trước khi apply.
- Có quyền tạo namespace riêng hoặc đã được cấp namespace an toàn.
- Người thao tác có quyền **create/update configmaps, serviceaccounts, roles, rolebindings** trong namespace lab, và quyền **bind** những quyền thích hợp theo kiểm tra chống privilege escalation của API server.
- Nếu muốn dùng **--as** để giả danh ServiceAccount khi thử, người thực hiện cần **quyền impersonate** được tổ chức cho phép. Quyền này **không được cấp chỉ để hoàn thành lab**.
- Không cần cluster-admin cho bản thân nội dung bài; quyền RBAC cần có phụ thuộc cách cluster phân bổ quyền cho người thực hành.
- Có thể dừng ở bước phân tích manifest và **SelfSubjectAccessReview** cho identity hiện tại khi không có quyền sửa RBAC hoặc impersonate.

**Quy tắc an toàn:** Nếu bất kỳ quyền preflight nào thiếu, dừng đúng bước, nhờ platform team cấp phạm vi lab phù hợp; không sửa ClusterRole/ClusterRoleBinding hệ thống để vượt qua.

### 14.2. Bước 1 — Kiểm tra context và namespace

~~~bash
kubectl config current-context

kubectl auth can-i create namespaces
kubectl create namespace rbac-rule-lab

kubectl auth can-i create configmaps -n rbac-rule-lab
kubectl auth can-i create serviceaccounts -n rbac-rule-lab
kubectl auth can-i create roles.rbac.authorization.k8s.io -n rbac-rule-lab
kubectl auth can-i create rolebindings.rbac.authorization.k8s.io -n rbac-rule-lab
~~~

Nếu **rbac-rule-lab** đã tồn tại và chứa tài nguyên người khác, **không ghi đè**; chọn một namespace mới thuộc quyền hoặc nhờ platform team cấp tên riêng.

**kubectl auth can-i create roles** chỉ kiểm tra verb/resource cơ bản; việc tạo Role chứa quyền vượt quyền hiện có còn chịu **RBAC escalation prevention**. Vì vậy can-i trả **yes** cho create roles không bảo đảm mọi Role manifest có thể tạo.

### 14.3. Bước 2 — Lưu rbac-rule-lab.yaml

~~~yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: observer-sa
  namespace: rbac-rule-lab
automountServiceAccountToken: false
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: public-settings
  namespace: rbac-rule-lab
data:
  message: "demo-public"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: private-settings
  namespace: rbac-rule-lab
data:
  message: "demo-not-confidential"
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: limited-observer
  namespace: rbac-rule-lab
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: limited-observer-binding
  namespace: rbac-rule-lab
subjects:
  - kind: ServiceAccount
    name: observer-sa
    namespace: rbac-rule-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: limited-observer
~~~

**Giải thích thiết kế:**

- **public-settings** và **private-settings** chỉ chứa dữ liệu thử nghiệm không nhạy cảm. Tên private-settings là để thử deny theo resourceName, không phải Secret thật.
- **observer-sa** là ServiceAccount không tự động mount token vào Pod, nhưng trong lab **không tạo Pod** sử dụng ServiceAccount đó.
- Rule thứ nhất có resource **configmaps** và giới hạn **resourceNames: ["public-settings"]**.
- Rule thứ hai cho đọc/list metadata Pods, nhưng không cấp create/update/delete Pods.
- Rule thứ ba cấp **get pods/log** để minh họa subresource riêng.
- Không có **secrets**, **pods/exec**, **pods/portforward**, **deployments**, **serviceaccounts/token** trong rules.
- **RoleBinding** ở namespace rbac-rule-lab chỉ bind ServiceAccount observer-sa trong namespace đó.

**Lưu ý về tên private-settings:** RBAC không có field đánh dấu “bí mật” bằng tên object. Nó bị chặn trong bài vì **resourceNames chỉ chứa public-settings**, không phải vì tên chứa từ private.

### 14.4. Bước 3 — Dry-run và apply

~~~bash
kubectl apply --dry-run=server -f rbac-rule-lab.yaml
kubectl apply -f rbac-rule-lab.yaml

kubectl -n rbac-rule-lab get serviceaccount observer-sa
kubectl -n rbac-rule-lab get role limited-observer -o yaml
kubectl -n rbac-rule-lab get rolebinding limited-observer-binding -o yaml
~~~

Nếu server trả:

~~~text
Forbidden: attempt to grant extra privileges ...
~~~

thì đó có thể là **RBAC privilege-escalation prevention**, không phải lỗi cú pháp manifest. Dù có quyền create roles/rolebindings, người dùng **không tự grant quyền mà họ không sở hữu** khi các điều kiện chống escalation không thỏa. **Không xin verb escalate hoặc cluster-admin chỉ để vượt lỗi này**; nhờ administrator được ủy quyền apply trong namespace lab.

Nếu apply thất bại, không đánh dấu bài là đã thực hành thành công. Phần giải thích policy vẫn có thể học qua việc đọc YAML.

### 14.5. Bước 4 — Xác định danh tính ServiceAccount

ServiceAccount có định danh Kubernetes dạng:

~~~text
system:serviceaccount:rbac-rule-lab:observer-sa
~~~

Một số nhóm mặc định của ServiceAccount có thể tồn tại theo cơ chế authentication:

~~~text
system:serviceaccounts
system:serviceaccounts:rbac-rule-lab
system:authenticated
~~~

**Các quyền hiệu dụng có thể lớn hơn Role vừa tạo** nếu cluster đã cấp bindings khác cho những group/danh tính này. Trong lab, kỳ vọng negative tests chỉ đúng nếu **không có quyền rộng từ nơi khác**.

### 14.6. Bước 5 — Thử theo danh tính được ủy quyền

**Chỉ thực hiện nếu operator có quyền impersonate identity này theo policy của cluster.** Không tạo token thực, không in JWT hoặc secret.

~~~bash
kubectl auth can-i get configmaps \
  --resource-name=public-settings \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i get configmaps \
  --resource-name=private-settings \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i list configmaps \
  --resource-name=public-settings \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

**Kỳ vọng khi không có bindings khác:**

~~~text
get configmaps/public-settings -> yes
get configmaps/private-settings -> no
list configmaps với resourceName public-settings -> yes
~~~

**Nếu chạy --as mà nhận Forbidden liên quan impersonation**, kết quả không phải là “observer-sa không có quyền ConfigMap”. Đó có thể là **người thực hiện không được phép impersonate**. Dừng và nhờ security/platform team thực hiện access review có thẩm quyền; không tạo token giả danh làm workaround.

### 14.7. Bước 6 — Kiểm tra root resource và subresource riêng

~~~bash
kubectl auth can-i get pods \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i list pods \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i get pods/log \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i create pods/exec \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i create pods/portforward \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

Kỳ vọng:

| Hành động | Kết quả kỳ vọng nếu chỉ có Role lab | Nguyên nhân |
| --- | --- | --- |
| **get pods** | yes | Rule pods/get |
| **list pods** | yes | Rule pods/list |
| **get pods/log** | yes | Rule pods/log/get |
| **create pods/exec** | no | Không cấp pods/exec |
| **create pods/portforward** | no | Không cấp pods/portforward |

Dù **get pods/log** được phép theo RBAC, lab không có Pod để xem logs. **Authorization yes không chứng minh có một Pod tồn tại hoặc app đã sinh logs**.

### 14.8. Bước 7 — Thử các quyền nhạy cảm không được cấp

~~~bash
kubectl auth can-i get secrets \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i list secrets \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i patch deployments.apps \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i patch deployments/scale \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa

kubectl auth can-i create serviceaccounts/token \
  -n rbac-rule-lab \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

Tất cả được kỳ vọng **no** nếu không có grants khác. Không cần tạo Secret, Deployment hay token để thử câu hỏi authorization này.

**Không cố thực hiện request thật để chứng minh bị deny** nếu nó liên quan đọc Secret, mở exec hoặc thay Deployment sản xuất. Access review đủ cho bước học.

### 14.9. Bước 8 — Hiểu sự khác nhau giữa kiểm tra và tác vụ thật

Với identity có quyền impersonate và namespace lab:

~~~bash
kubectl -n rbac-rule-lab get configmap public-settings \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

có thể thành công.

Tuy nhiên:

~~~bash
kubectl -n rbac-rule-lab get configmaps \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

có thể bị Forbidden vì **list không có metadata.name field selector** tương ứng với resourceNames.

Cách giới hạn collection:

~~~bash
kubectl -n rbac-rule-lab get configmaps \
  --field-selector=metadata.name=public-settings \
  --as=system:serviceaccount:rbac-rule-lab:observer-sa
~~~

**Giải thích:** CLI là công cụ phát request, còn API server đánh giá resource/verb/name của request. Việc một SelfSubjectAccessReview/SAR cho phép một named resource không có nghĩa client có quyền lấy toàn collection.

### 14.10. Bước 9 — Thay đổi Role có kiểm soát

Để minh họa separation of duties, hãy phân tích (không bắt buộc apply) rule sau:

~~~yaml
- apiGroups: ["apps"]
  resources: ["deployments/scale"]
  resourceNames: ["checkout-api"]
  verbs: ["get", "update"]
~~~

Khi được bind vào một namespace phù hợp, nó có thể cấp quyền scale **named Deployment** qua subresource nhưng không có nghĩa user được sửa image trên Deployment root.

**Không thêm rule này vào Role lab khi chưa có Deployment checkout-api và quyền phê duyệt**. Với mục tiêu bài, hiểu cấu trúc đủ; không cần tạo Deployment nặng chỉ để thử scale.

### 14.11. Bước 10 — Cleanup đúng phạm vi

~~~bash
kubectl -n rbac-rule-lab delete rolebinding \
  limited-observer-binding --ignore-not-found

kubectl -n rbac-rule-lab delete role \
  limited-observer --ignore-not-found

kubectl -n rbac-rule-lab delete serviceaccount \
  observer-sa --ignore-not-found

kubectl -n rbac-rule-lab delete configmap \
  public-settings private-settings --ignore-not-found
~~~

Chỉ xóa namespace **rbac-rule-lab** nếu bạn tạo riêng, có quyền và chắc chắn nó không chứa tài nguyên của người khác. **Không xóa ClusterRole hoặc ClusterRoleBinding hệ thống**.

Nếu GitOps quản lý các objects, sửa nguồn desired state để tránh controller tạo lại Role/Binding sau cleanup.

## 15. Runbook: xử lý 403 Forbidden theo đúng thành phần

Khi một công cụ báo **Forbidden**, thay vì thêm wildcard, hãy lần lượt xác định **identity, group, resource, subresource, verb, namespace và binding**.

~~~mermaid
flowchart TD
    E["API request bị Forbidden"] --> I["Identity là user/group/SA nào?"]
    I --> A["Tìm API group và resource plural"]
    A --> S{"Có subresource?"}
    S -->|Có| SR["Viết resource/subresource chính xác"]
    S -->|Không| RR["Dùng root resource plural"]
    SR --> V["Xác định authorization verb"]
    RR --> V
    V --> N["Namespace và resourceName"]
    N --> B["Liệt kê Role/ClusterRole và Bindings"]
    B --> T["can-i / access review theo danh tính đúng"]
    T --> C{"RBAC cho phép?"}
    C -->|Không| F["Xin cấp quyền tối thiểu, review"]
    C -->|Có| O["Kiểm tra admission, quota, schema, network hoặc runtime"]
~~~

### 15.1. Đọc lỗi Forbidden thay vì đoán

Một lỗi ví dụ:

~~~text
Error from server (Forbidden):
pods "checkout-api-abc123" is forbidden:
User "system:serviceaccount:shop:support-bot"
cannot get resource "pods/log"
in API group "" in the namespace "shop"
~~~

Nó cung cấp các thành phần:

| Trích từ lỗi | Ý nghĩa |
| --- | --- |
| **system:serviceaccount:shop:support-bot** | Identity được authentication chấp nhận |
| **cannot get** | Verb bị kiểm tra là get |
| **pods/log** | Resource là subresource logs, không phải pods root |
| **API group ""** | Core group |
| **namespace shop** | Namespace của request |
| **checkout-api-abc123** | Object name mà request nhắm tới |

Đây là lý do không nên cấp **get secrets** hay **create pods/exec** để sửa lỗi get pods/log: hai quyền đó không khớp yêu cầu.

### 15.2. Xác định identity của workload

Một Pod dùng ServiceAccount nào?

~~~bash
kubectl -n shop get pod <pod-name> \
  -o jsonpath='{.spec.serviceAccountName}{"\n"}'

kubectl -n shop get serviceaccount <sa-name> -o yaml
~~~

Nếu spec.serviceAccountName không được khai báo, Pod thường dùng ServiceAccount **default** của namespace, tùy cấu hình/admission. Không tự kết luận Pod dùng ServiceAccount của Deployment hoặc người chạy kubectl.

**Người chạy kubectl bằng kubeconfig** và **ServiceAccount của Pod** có thể là hai identities khác nhau. Một lệnh thao tác từ laptop thành công không chứng minh chương trình Java trong Pod có quyền tương tự.

### 15.3. Kiểm tra quyền của chính identity

~~~bash
kubectl auth can-i get pods -n shop
kubectl auth can-i get pods/log -n shop
kubectl auth can-i create pods/exec -n shop
kubectl auth can-i patch deployments.apps -n shop
~~~

Không dùng **--as** nếu chỉ muốn kiểm tra identity hiện tại. **kubectl auth can-i** thường gửi một **SelfSubjectAccessReview** để hỏi API server về quyền của identity request.

Nếu cần kiểm tra identity khác, chỉ thực hiện khi được phép impersonate:

~~~bash
kubectl auth can-i get pods/log \
  -n shop \
  --as=system:serviceaccount:shop:support-bot
~~~

**Forbidden do không có quyền impersonate** là lỗi của người thử, không phải chứng cứ support-bot thiếu quyền logs. Khi không được phép impersonate, nhờ administrator tạo một **SubjectAccessReview** có kiểm soát hoặc thực hiện kiểm tra thay.

### 15.4. Kiểm tra Role/RoleBinding đã thật sự gắn chưa

~~~bash
kubectl -n shop get roles,rolebindings
kubectl -n shop describe rolebinding <binding-name>
kubectl -n shop get role <role-name> -o yaml
~~~

Khi nghi có ClusterRole:

~~~bash
kubectl get clusterrole <clusterrole-name> -o yaml
kubectl get clusterrolebinding <binding-name> -o yaml
~~~

Những commands đọc cluster-scoped objects cần RBAC riêng. Nếu không được cấp, không cố lấy quyền rộng; nhờ platform/security team kiểm kê bindings.

Kiểm tra:

- **subjects.kind/name/namespace** có khớp danh tính SA không?
- **roleRef.kind/name/apiGroup** có trỏ đúng Role/ClusterRole đang tồn tại không?
- RoleBinding ở **namespace nào**?
- Có binding group rộng cho identity không?
- API group đúng **""** hay **apps**?
- Resource đúng **pods/log** hay lỡ ghi **pods**?
- Verb đúng **get** hay lỡ chỉ **list**?
- **resourceNames** có vô tình loại object hoặc làm unfiltered list không khớp?

### 15.5. can-i --list không thay việc thử hành động cụ thể

~~~bash
kubectl auth can-i --list -n shop
~~~

có thể hữu ích để xem những quyền mà API có thể tóm tắt cho identity hiện tại. Tuy nhiên **resourceNames**, non-resource URLs, quyền từ authorizers khác và những chi tiết context có thể cần một **access review theo hành động cụ thể**.

Khi chính sách quan trọng, hỏi từng câu:

~~~bash
kubectl auth can-i get configmaps \
  --resource-name=public-settings -n shop

kubectl auth can-i list configmaps -n shop
kubectl auth can-i get pods/log -n shop
kubectl auth can-i patch deployments/scale -n shop
~~~

**“Tôi có quyền get configmaps” không tự chứng minh có quyền list/watch hoặc create chúng.**

### 15.6. Phân biệt RBAC denial với lỗi sau authorization

| Dấu hiệu | Lớp cần kiểm tra | Ví dụ |
| --- | --- | --- |
| **403 Forbidden: cannot get resource pods/log** | Authorization/RBAC | Thiếu get pods/log |
| **403 Forbidden: cannot impersonate** | Authorization của người dùng --as | Không có quyền giả danh |
| **403: attempt to grant extra privileges** | Chống RBAC privilege escalation | Role/Binding có quyền vượt mức |
| **403 do Pod Security/Admission** | Admission hoặc policy riêng | Pod privileged bị từ chối |
| **Quota exceeded** | ResourceQuota/admission | Namespace vượt requests/pods |
| **NotFound** | Sai tên/namespace hoặc resource không tồn tại | Get Pod sai tên |
| **Invalid/schema validation** | API schema, field/format sai | Unknown field trong object |
| **ImagePullBackOff** | Kubelet/registry | RBAC đã cho tạo Pod, image không pull được |
| **FailedMount** | Kubelet/CSI/source | Pod được tạo nhưng mount lỗi |
| **HTTP 401 Unauthorized** | Authentication, credential/audience/expiry | Token không hợp lệ |
| **Network timeout/TLS error** | Network/Service/CNI/certificate | Request chưa hoặc không đến API server |

Không kết luận **RBAC thiếu quyền** chỉ vì kubelet không tạo được container hoặc resource không có. Đọc thông điệp lỗi, Events và logs đúng tầng.

## 16. Ma trận PolicyRule theo công việc thường gặp

Các bảng bên dưới **không phải Role để apply trực tiếp**; chúng mô tả nhu cầu ban đầu cần xác minh bằng request thực.

| Công việc | Group/resource | Verbs thường cần | Không tự bao gồm |
| --- | --- | --- | --- |
| Xem một Pod | **"" / pods** | **get** | pods/log, pods/exec |
| Liệt kê Pods | **"" / pods** | **list** | watch, get logs |
| Watch Pods | **"" / pods** | **watch** (có thể list lúc khởi đầu) | update Pod |
| Đọc logs | **"" / pods/log** | **get** | exec, portforward |
| Exec vào Pod | **"" / pods/exec** | **create** theo API path | get Secrets trực tiếp nhưng có thể đọc mounted Secrets |
| Port-forward Pod | **"" / pods/portforward** | **create** theo API path | Đọc logs |
| Attach stream | **"" / pods/attach** | **create** | Update Deployment |
| Thêm ephemeral container | **"" / pods/ephemeralcontainers** | **patch/update** | Tạo Pod mới |
| Get Deployment | **apps / deployments** | **get** | Scale/write |
| Rollout restart Deployment | **apps / deployments** | **patch** vào Pod template | patch scale riêng |
| Scale Deployment | **apps / deployments/scale** | **get/update/patch** theo client | Sửa container image |
| Cập nhật Deployment status | **apps / deployments/status** | **update/patch** | Sửa spec |
| Get Job | **batch / jobs** | **get** | Xem logs Pod job |
| Xem HTTPRoute | **gateway.networking.k8s.io / httproutes** | **get/list** | Sửa Gateway/Route |
| Sửa NetworkPolicy | **networking.k8s.io / networkpolicies** | **create/patch/update** | Sửa cloud firewall |
| Đọc PodMetrics | **metrics.k8s.io / pods** | **get/list** | Get API server /metrics |
| Đọc Secret | **"" / secrets** | **get** | Tự được phép dùng Secrets khác |
| Yêu cầu SA token | **"" / serviceaccounts/token** | **create** | Create ServiceAccount object |
| Tạo RoleBinding | **rbac.authorization.k8s.io / rolebindings** | **create** cộng kiểm tra binding/escalation | Tự bind bất kỳ ClusterRole |
| Đọc Namespace | **"" / namespaces** | **get/list** qua cluster-scope | Đọc tất cả Secrets mọi namespace |

### 16.1. Deployment automation: cần phân tách quyền

Một pipeline deploy phiên bản mới thường cần:

- **get** để đọc state hiện tại.
- **create** nếu resource chưa tồn tại.
- **patch** hoặc **update** theo cách apply/replace.
- **get/list/watch** Deployment/Pods để đợi rollout và báo trạng thái.
- **get services/configmaps** nếu pipeline kiểm tra dependencies.

Không tự cấp:

- **get/list secrets**, nếu pipeline không thực sự cần đọc credential.
- **pods/exec**, nếu không debug trong container.
- **roles/rolebindings** hoặc **bind/escalate**, nếu không được ủy quyền quản trị RBAC.
- Quyền **update deployments/status**, nếu trạng thái do Deployment controller ghi.

**Lưu ý bảo mật:** Quyền **patch deployments** root resource vẫn rất mạnh: người có quyền này có thể thay image, environment variables hoặc volume mounts, gián tiếp mở quyền đọc Secret nếu không có admission/tenant isolation thích hợp.

### 16.2. Application controller: get/list/watch và write tách biệt

Controller thường cần:

~~~yaml
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["example.platform.io"]
  resources: ["workloadpolicies/status"]
  verbs: ["get", "patch", "update"]
- apiGroups: ["apps"]
  resources: ["deployments"]
  verbs: ["get", "list", "watch", "create", "patch", "update"]
~~~

Đây là **mẫu theo giả định** controller thực sự quản lý Deployment và CRD WorkloadPolicy được cài. Nếu controller chỉ quan sát, không cấp create/patch. Nếu nó chỉ quản lý một số resource names, cân nhắc resourceNames ở các verbs phù hợp nhưng lưu ý **create không thể hạn chế theo tên bằng RBAC**.

Không cấp wildcard **apiGroups:["*"], resources:["*"], verbs:["*"]** chỉ vì operator được gọi là “cluster controller”.

### 16.3. Monitoring stack

Một agent quan sát Pod metrics có thể cần:

~~~yaml
- apiGroups: [""]
  resources: ["pods"]
  verbs: ["get", "list", "watch"]
- apiGroups: ["metrics.k8s.io"]
  resources: ["pods"]
  verbs: ["get", "list"]
~~~

Nhưng **scrape API server /metrics** là non-resource endpoint khác, và **scrape app metrics qua Service/Pod IP** là vấn đề network/TLS/auth của ứng dụng chứ không chỉ RBAC get Pod.

Có monitor Pod metadata chưa có nghĩa agent được đọc Secret/exec.

### 16.4. Support role chỉ đọc logs

~~~yaml
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
~~~

Thường là một điểm bắt đầu cho on-call support trong namespace được cấp. Tuy nhiên nếu logs chứa PII/credential, quyền này vẫn phải qua review phân loại dữ liệu.

### 16.5. GitOps controller và Server-Side Apply

Một GitOps controller có thể dùng **Server-Side Apply**, vốn phát request PATCH tới API resource. Nó cũng có thể cần create/get/list/watch/delete tùy resource lifecycle và reconciliation strategy.

**Không được kết luận “dùng apply nên chỉ cần verb create”** hoặc “chỉ cần patch trên mọi object” mà không xem controller thực sự gọi những API endpoints nào. Với ClusterRole/RoleBinding do GitOps quản lý, còn có **RBAC anti-escalation checks** cần kiến trúc ownership riêng.

## 17. Chính sách least privilege cho một ứng dụng Java dùng Kubernetes API

Một ứng dụng Java có thể dùng Kubernetes client để:

- Đọc một ConfigMap chứa cấu hình.
- Theo dõi Pod metadata của chính namespace.
- Đọc Service endpoints cho discovery nâng cao.
- Cập nhật status của một CRD do operator của mình quản lý.

Nhưng trong nhiều trường hợp, **ứng dụng không cần gọi Kubernetes API trực tiếp**: Service DNS, ConfigMap/Secret volumes, Downward API, readiness probes và logging pipeline có thể cung cấp những thông tin cần thiết mà không cần token có quyền rộng.

### 17.1. Xác định API requests trước khi cấp Role

Ví dụ Java service chỉ cần đọc **ConfigMap public-settings**:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: config-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["configmaps"]
    resourceNames: ["public-settings"]
    verbs: ["get"]
~~~

Nếu ứng dụng dùng **watch informer** để tự động refresh, nó có thể cần **list/watch** theo API client behavior. Khi dùng resourceNames, cần **fieldSelector metadata.name** khớp; nếu framework luôn list toàn namespace mà không cho tùy chỉnh field selector, Role nêu trên có thể không đủ cho framework đó.

Đây là sự khác nhau giữa **API nhu cầu thật của ứng dụng** và **giả định rằng get một tên là đủ cho mọi thư viện Kubernetes Java**.

### 17.2. ServiceAccount trong Pod

~~~yaml
spec:
  serviceAccountName: checkout-api-sa
  automountServiceAccountToken: false
~~~

Nếu ứng dụng không cần Kubernetes API, **automountServiceAccountToken: false** giúp tránh mount token mặc định. Nếu thực sự cần API, ứng dụng phải có token/audience phù hợp, endpoint TLS đáng tin cậy và RBAC tối thiểu. Việc khai báo serviceAccountName **không tự cấp get/list/watch** khi không có Binding.

**Không dùng namespace admin ServiceAccount hoặc default SA với quyền rộng** để ứng dụng Java đọc một ConfigMap.

### 17.3. Token có thật không có nghĩa quyền hợp lệ

Khi Java Kubernetes client nhận:

~~~text
HTTP 401 Unauthorized
~~~

hãy kiểm tra authentication: token expiry, audience, issuer, TLS/endpoint và ServiceAccount identity.

Khi client nhận:

~~~text
HTTP 403 Forbidden
~~~

hãy đọc thông điệp group/resource/verb/namespace, xác minh RoleBinding. Đừng sửa kubeconfig root hoặc tạo token dài hạn để chữa một Role thiếu get.

### 17.4. ResourceNames không là dynamic selector

Nếu Java client cần theo dõi mọi Pods có label **app=checkout**, RBAC không cho phép cấp quyền watch chỉ theo label selector bằng resourceNames. Một solution có thể cần:

- Namespace chuyên biệt cho ứng dụng/tenant.
- Controller/service trung gian có quyền đọc rộng hơn nhưng expose API đã kiểm soát.
- API server authorization policy mở rộng/admission logic theo yêu cầu tổ chức.
- Logging/metrics backend đã áp identity và tenant scoping.

**Không gán một label selector vào resourceNames** rồi kỳ vọng Kubernetes API server tự giới hạn RBAC theo nhãn.

## 18. Audit và kiểm thử hồi quy phân quyền

### 18.1. Trước khi thêm một verb

Hãy trả lời:

1. Workflow nào đang bị chặn?
2. Identity nào thực sự gửi request?
3. Request có API group nào?
4. Resource plural nào và có subresource không?
5. Verb nào được kiểm tra?
6. Namespace/resourceName nào?
7. Binding hiện tại là RoleBinding hay ClusterRoleBinding?
8. Nếu thêm quyền, có tạo đường gián tiếp đọc Secret/tạo Pod/exec không?
9. Có kiểm tra bằng access review và audit logs sau khi thay đổi không?
10. Có phương án rollback quyền/thu hồi credentials nếu cấp sai không?

### 18.2. Không chỉ test “được phép”, còn test “bị từ chối”

Một bộ regression tests nên xác định cả positive và negative requirements:

| Identity | Hành động | Expected |
| --- | --- | --- |
| observer-sa | get public-settings | Allow |
| observer-sa | get private-settings | Deny |
| observer-sa | get pods | Allow |
| observer-sa | get pods/log | Allow |
| observer-sa | create pods/exec | Deny |
| observer-sa | create pods/portforward | Deny |
| observer-sa | get secrets | Deny |
| observer-sa | patch deployments | Deny |
| observer-sa | create serviceaccounts/token | Deny |
| deploy-bot (nếu được định nghĩa) | patch một resource deployment được duyệt | Theo policy |
| deploy-bot | escalate clusterroles | Deny trừ quản trị viên chuyên trách |

**Expected Deny chỉ đúng khi identity không được cấp quyền rộng từ một binding khác**. Test trên cluster thật phải xét đầy đủ quyền hiệu dụng, không chỉ Role muốn đánh giá.

### 18.3. Logging/audit phù hợp

API server audit có thể cung cấp:

- User/groups/ServiceAccount.
- Verb, API group/resource/subresource.
- Namespace/resourceName.
- Request URI, status code và timestamp.
- Authorization decisions/reasons theo audit pipeline được cấu hình.

Bản ghi audit có thể chứa dữ liệu nhạy cảm hoặc metadata hạ tầng, nên cần **policy redaction/retention/access** phù hợp. Không paste raw audit có bearer tokens hoặc Secret bodies vào tài liệu công khai.

### 18.4. Quản lý thay đổi RBAC bằng GitOps

Roles và Bindings cũng là desired state:

~~~text
Git commit / PR review
  -> PolicyRule changed
  -> Admission/escalation checks
  -> RBAC objects reconciled
  -> Access review positive/negative
  -> Audit + rollback readiness
~~~

Một thao tác **kubectl patch Role** bằng tay có thể bị GitOps ghi đè. Ngược lại, một RoleBinding bị xóa nhầm có thể ngắt service đang chạy cần Kubernetes API.

Khi thu hồi quyền, xem các token/credentials đang hoạt động và ứng dụng caching theo thực tế; đổi RBAC thường tác động các authorization decisions mới, nhưng không làm đảo ngược dữ liệu đã bị đọc trước đó.

## 19. Checklist rà soát từng PolicyRule trước khi cấp

### Đúng group và resource

- [ ] API group đã tra cứu từ **apiVersion/API discovery** chưa?
- [ ] Với core group, đã dùng **apiGroups: [""]** thay vì **["v1"]** chưa?
- [ ] **resources** đã dùng plural lowercase đúng API name chưa?
- [ ] Có nhầm Kind **Deployment** với resource **deployments** không?
- [ ] Nếu là CRD, đã xác minh CRD group/plural/scope và subresources thực sự tồn tại?
- [ ] Có vô tình dùng **apiGroups: ["*"]** chỉ vì chưa tìm ra group đúng?
- [ ] Tài nguyên có namespaced hay cluster-scoped, và binding có phạm vi phù hợp?

### Đúng subresource và verb

- [ ] Workflow có cần **pods/log** riêng thay vì chỉ **pods**?
- [ ] Có phân biệt **pods/exec**, **pods/attach**, **pods/portforward** với logs?
- [ ] Nếu chỉ scale Deployment, có sử dụng **deployments/scale** phù hợp thay vì patch Pod template không?
- [ ] Nếu chỉ đọc status, có tránh cấp **update deployments/status** không cần thiết không?
- [ ] Verb đã phân biệt **get/list/watch** rõ, đặc biệt cho informers?
- [ ] **update** và **patch** có đúng API operation mà client/CI/CD phát ra?
- [ ] Có cần **deletecollection** thật không, hay chỉ **delete** named objects?
- [ ] Có vô tình cấp **pods/ephemeralcontainers** cho support user thường không?
- [ ] Có quyền **serviceaccounts/token**, **nodes/proxy**, **bind**, **escalate** hoặc **impersonate** không có lý do không?
- [ ] Có dùng **verbs: ["*"]** hoặc **resources: ["*"]** ngoài phạm vi review không?

### Đúng object, namespace và binding

- [ ] **resourceNames** có giới hạn đúng tên được phép không?
- [ ] Có hiểu list/watch với resourceNames cần **metadata.name field selector** không?
- [ ] Có cố dùng resourceNames hạn chế **create/deletecollection** không?
- [ ] Pod names động qua Deployment rollout có phá resourceNames cố định không?
- [ ] **RoleBinding** đã ở đúng namespace cấp quyền chưa?
- [ ] **roleRef** đã trỏ đúng Role/ClusterRole và không cần thay immutable field?
- [ ] **subjects** đã ghi đúng ServiceAccount namespace/name hoặc group/user identity chưa?
- [ ] Có dùng ClusterRoleBinding khi RoleBinding theo namespace đã đủ không?
- [ ] Một ServiceAccount có bindings ở namespace khác hoặc group quyền rộng đang làm policy bị mở rộng không?
- [ ] Quyền cho cluster-scoped resources như nodes có được review riêng không?

### Bảo mật và kiểm chứng

- [ ] Có phân tích khả năng **create pods/patch deployments** giúp truy cập Secrets gián tiếp không?
- [ ] Có xem logs/debug/port-forward có thể lộ credential hoặc cổng admin nội bộ không?
- [ ] Có phân biệt permission RBAC và admission/ResourceQuota/Pod Security không?
- [ ] Có thử **positive access review** cho tác vụ bắt buộc không?
- [ ] Có thử **negative access review** cho những tác vụ tuyệt đối không được phép không?
- [ ] Nếu dùng **--as**, người kiểm tra có quyền impersonate hợp lệ không?
- [ ] Có audit thay đổi Roles/Bindings và quy trình rollback theo GitOps không?
- [ ] Có kiểm tra token audience/expiry, ServiceAccount identity và workload namespace khi gặp 401/403 không?
- [ ] Có review policy định kỳ khi thêm CRDs, controllers, operators và API versions mới không?

## 20. Những nhầm lẫn phổ biến

| Nhầm lẫn | Cách hiểu đúng |
| --- | --- |
| “apiGroups: [v1] là core group” | Core group phải viết chuỗi rỗng **""** |
| “apps/v1 phải chép nguyên vào apiGroups” | Chỉ dùng group **apps**, không chứa version |
| “resources: [Deployment] đúng vì Kind Deployment” | Dùng plural **deployments** |
| “resources là object name” | resources là API resource type; **resourceNames** mới là tên |
| “Group và resource ghép theo index” | Trong rule, các giá trị tạo tập các tổ hợp quyền phù hợp |
| “get bao gồm list/watch” | Đây là ba verbs riêng |
| “get Pod cho xem logs” | Logs là **pods/log** với quyền riêng |
| “get Pod cho exec” | Exec là **pods/exec**, thường verb create |
| “create pods/exec là tạo Pod mới” | Đây là connect action qua subresource |
| “create Pods là quyền hoàn toàn vô hại nếu không có get Secrets” | Có thể gián tiếp mount/đọc Secret qua Pod |
| “port-forward là quyền quan sát Service thuần túy” | Có thể truy cập port nội bộ, kể cả admin/debug endpoints |
| “patch Deployment chỉ thay replicas” | Root patch có thể sửa image/template; scale có subresource riêng |
| “get Deployment cho phép update Deployment status” | Status update là subresource/verb khác |
| “watch chỉ cần get” | Watch là verb riêng; clients có thể cần list+watch |
| “kubectl apply chỉ cần create” | Tùy resource tồn tại, client mode và API requests, có thể cần patch/update |
| “update và patch giống nhau trong RBAC” | Hai verbs độc lập |
| “delete bao gồm deletecollection” | Hai verbs khác nhau |
| “resourceNames chọn theo label selector” | Chỉ là tên object, không lọc theo labels |
| “resourceNames cho phép tạo object đúng một tên” | Không dùng resourceNames để hạn chế create |
| “resourceNames + list cho phép list toàn collection” | Cần metadata.name field selector phù hợp |
| “Role quyền rộng nhưng thiếu Binding vẫn có tác dụng” | Role phải được bind để cấp quyền |
| “ClusterRole luôn cấp quyền toàn cluster dù RoleBinding một namespace” | RoleBinding giới hạn quyền namespaced trong namespace đó |
| “RoleBinding có thể cấp get nodes cluster-scoped” | Cluster-scoped resource cần binding phù hợp ở cluster |
| “ServiceAccount namespace khác thì Binding không thể dùng” | RoleBinding có thể tham chiếu ServiceAccount từ namespace khác |
| “roleRef đổi tự do khi sửa RoleBinding” | roleRef là immutable |
| “RBAC có deny rule để gỡ quyền ở binding khác” | RBAC là additive allow |
| “Một Role hẹp có thể thu hồi quyền cluster-admin đã được cấp” | Không; phải thu hồi binding rộng |
| “nonResourceURLs là các URL của ứng dụng trong Service” | Đây là non-resource endpoints của API server |
| “GET /metrics giống metrics.k8s.io pods” | Non-resource /metrics khác aggregated Metrics API |
| “CRD nào cũng tự có /status” | Phụ thuộc CRD definition/implementation |
| “Thêm Role cho HTTPRoute là Gateway API sẽ được cài” | RBAC không cài CRDs/controller |
| “403 luôn là RBAC” | Còn admission, policies, quotas và nhiều tầng khác |
| “401 và 403 cùng nghĩa thiếu RoleBinding” | 401 thường authentication; 403 thường authorization/policy |
| “kubectl auth can-i --as là vô hại và ai cũng dùng được” | Cần quyền impersonate, một quyền nhạy cảm |
| “Có create roles là tự tạo Role chứa mọi quyền” | Kubernetes có kiểm tra chống RBAC escalation |
| “bind và escalate là quyền bình thường của CI/CD” | Đây là những verbs đặc biệt, rủi ro cao |
| “ServiceAccount có token thì tự có quyền API” | RBAC/bindings vẫn quyết định quyền |
| “Lệnh kubectl một dòng chỉ cần đúng một permission” | Client có thể phát nhiều API requests |
| “Cấp wildcard dễ bảo trì và không tăng quyền về sau” | API surface mới có thể mở rộng quyền wildcard |
| “Role chỉ có get pods/log chắc chắn an toàn tuyệt đối” | Logs có thể chứa dữ liệu nhạy cảm |
| “Một negative test không cần xem bindings khác” | Quyền có thể cộng từ nhiều RoleBindings/ClusterRoleBindings |

## 21. Câu hỏi tự kiểm tra

1. Bốn thành phần **API group, resource, subresource, verb** trả lời những câu hỏi gì trong một API request?
2. Vì sao **apiVersion: v1** của Pod tương ứng **apiGroups: [""]**?
3. **apps/v1** trong manifest Deployment được chuyển thành apiGroups/resources như thế nào?
4. Kind, plural resource và object name khác nhau ở những điểm nào?
5. Tại sao **get pods** có thể thành công còn **get pods/log** bị Forbidden?
6. **pods/exec**, **pods/attach** và **pods/portforward** thường là subresources với authorization verb nào?
7. Vì sao **create pods/exec** không tương đương **create pods**?
8. **deployments/scale** và **deployments/status** khác gì so với Deployment root resource?
9. Khi muốn chỉ tăng replicas, vì sao không nên cấp patch Deployment root nếu có thể dùng scale subresource?
10. Nêu các verbs cần phân biệt trong get, list và watch. Tại sao informer thường cần nhiều hơn get?
11. update và patch khác nhau về HTTP/API operations và RBAC như thế nào?
12. **deletecollection** có tự được phép khi người dùng có verb delete không?
13. API group nào thường chứa Jobs, NetworkPolicies, StorageClasses và Roles?
14. Làm thế nào dùng kubectl để xem resource plural, group/version và NAMESPACED?
15. Với CRD mới, tại sao không nên tự suy resource plural/subresource theo Kind?
16. Vì sao **Role** chưa bind không tự cấp quyền cho ServiceAccount?
17. RoleBinding ở namespace shop bind một ClusterRole có quyền get pods: người dùng được get Pods ở đâu?
18. Khi nào cần ClusterRoleBinding thay vì RoleBinding?
19. RoleBinding ở namespace shop có thể gắn với ServiceAccount của namespace automation không?
20. Vì sao roleRef của RoleBinding không thể đổi tự do qua update?
21. **resourceNames: ["public-settings"]** giới hạn điều gì?
22. Vì sao unfiltered list ConfigMaps có thể bị deny dù Role có list cùng resourceNames?
23. Field selector nào có thể làm list/watch resourceNames hoạt động?
24. Có thể dùng resourceNames để giới hạn create ConfigMap chỉ tên public-settings không? Nếu không, dùng công cụ gì?
25. Vì sao giới hạn pods/log theo Pod name dễ bị gãy sau Deployment rollout?
26. **nonResourceURLs** dùng cho loại request nào và khác metrics.k8s.io như thế nào?
27. Tại sao RoleBinding namespaced không cấp quyền non-resource /metrics?
28. Khi một API group được thêm CRD mới, wildcard resources có thể tăng quyền ra sao?
29. Vì sao **get secrets** và **list secrets** cần review bảo mật khác nhau?
30. Người có quyền create pods nhưng không có get secrets có thể gặp rủi ro gì?
31. **create serviceaccounts/token** có tác động gì tới bảo mật?
32. **impersonate**, **bind** và **escalate** có liên quan tới những cơ chế nào?
33. Vì sao chỉ có create roles chưa chắc tạo được Role chứa quyền mình không sở hữu?
34. Một ServiceAccount nhận 401 từ Java client và một ServiceAccount nhận 403 khác nhau thế nào?
35. Khi kubectl auth can-i --as báo Forbidden do impersonation, có chứng minh target SA thiếu quyền không?
36. Với CI/CD dùng kubectl apply, những API verbs nào có thể cần tùy trạng thái resource?
37. Vì sao root patch Deployment là quyền có thể đọc Secret gián tiếp?
38. Làm sao audit tất cả bindings làm quyền hiệu dụng của một ServiceAccount tăng lên?
39. Tại sao không nên dùng RoleBinding/ClusterRoleBinding wildcard chỉ để chữa một lỗi pods/log?
40. Trong lab, vì sao observer-sa xem được public-settings nhưng không xem được private-settings?
41. Nếu lab chỉ có một Role nhưng negative test lại trả yes, bạn sẽ điều tra gì?
42. Một controller cần cập nhật CRD status thì nên cấp quyền lên resource/subresource nào?
43. Khi API server từ chối request bởi Pod Security hoặc ResourceQuota, thêm RBAC có chắc sửa được không?
44. Nếu Java app chỉ cần Service DNS và ConfigMap projected volume, có nhất thiết mount ServiceAccount token và cấp RBAC API access không?
45. Những thông tin tối thiểu nào phải ghi vào runbook khi xử lý một lỗi 403 Forbidden?

**Ghi nhớ:** **Kubernetes RBAC kiểm tra identity và quyền theo API group, resource hoặc subresource, verb, namespace và tên resource khi áp dụng.** Core group là **""**, tài nguyên dùng **tên plural**, subresource được viết **resource/subresource**, và các verbs như **get/list/watch/create/update/patch** là những quyền **khác nhau**. **Role/ClusterRole** định nghĩa quyền, còn **RoleBinding/ClusterRoleBinding** quyết định chủ thể và phạm vi. Không dùng **wildcard** hoặc **cluster-admin** để xử lý lỗi Forbidden khi có thể xác định chính xác **pods/log**, **deployments/scale** hay một API rule nhỏ hơn. Luôn kiểm tra cả **quyền được phép lẫn quyền phải bị từ chối**, chú ý **resourceNames, privilege escalation, ServiceAccount, Secrets, subresource debug** và quản lý thay đổi RBAC theo desired state.
