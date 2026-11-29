# API group, resource, subresource và phạm vi tài nguyên

> **Chương:** API và đối tượng  
> **Phạm vi:** Kubernetes vận hành theo trạng thái mong muốn: người vận hành gửi khai báo tài nguyên qua Kubernetes API, control plane lưu và xử lý khai báo, các controller/scheduler/kubelet phối hợp để tạo workload thực tế. Để triển khai Deployment, kết nối Service, theo dõi Pod, thiết lập RBAC hay dùng HPA đúng cách, bạn phải hiểu **API group**, **resource**, **subresource** và **scope** (phạm vi namespace hay toàn cluster). Đây cũng là cơ sở để đọc lỗi API, viết quyền tối thiểu và làm việc với CustomResourceDefinition (CRD).

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích cách Kubernetes tổ chức API theo **group**, **version**, **kind**, **resource** và **subresource**; đọc và tạo đúng URL tài nguyên theo REST API.
2. Phân biệt **GVK** (*Group–Version–Kind*) của đối tượng với **GVR** (*Group–Version–Resource*) của endpoint; nhận biết tên resource dạng số nhiều và cách tra cứu bằng discovery.
3. Xác định khi nào tài nguyên có phạm vi **namespaced** hoặc **cluster-scoped**; biết hệ quả với đường dẫn, `metadata.namespace`, `kubectl -n`, `--all-namespaces` và RBAC.
4. Hiểu mục đích, quyền truy cập và hành vi của các subresource phổ biến như `/status`, `/scale`, `/log`, `/exec`, `/eviction` và `/ephemeralcontainers`.
5. Đọc kết quả `kubectl api-resources`, `kubectl api-versions`, `kubectl explain`, `kubectl auth can-i` và kiểm tra endpoint bằng `kubectl get --raw`.
6. Phân tích trường hợp API bị `Forbidden`, `NotFound`, conflict hoặc sai namespace/group/version; thiết kế quyền phù hợp khi viết controller và tự động hóa.

---

## 1. API là hợp đồng chung giữa các thành phần Kubernetes

Kubernetes API là giao diện để người dùng, hệ thống CI/CD và các thành phần như controller, scheduler, kubelet, HPA làm việc với tài nguyên cluster. API server tiếp nhận yêu cầu, xác thực và phân quyền chủ thể, áp dụng admission/validation theo trường hợp, rồi đọc hoặc cập nhật trạng thái được quản lý. Các thành phần khác quan sát thay đổi và liên tục cố đưa hệ thống về trạng thái khai báo.

Ví dụ, bạn chạy:

```bash
kubectl apply -f deployment.yaml
kubectl get deployments -n demo-api
kubectl scale deployment/web --replicas=3 -n demo-api
kubectl logs pod/web-xxxxx -n demo-api
```

Những lệnh này **không cùng thao tác lên một endpoint**:

- Tạo/cập nhật Deployment làm việc với resource `deployments` thuộc group `apps`.
- Đọc Deployment dùng GET trên resource đó.
- Thao tác scale có thể sử dụng subresource `deployments/scale`.
- Đọc log của Pod dùng subresource `pods/log`, khác với GET đối tượng Pod.

Sự khác biệt này quan trọng khi thiết kế RBAC, công cụ tự động hóa, điều tra vì sao một lệnh được phép nhưng lệnh khác bị từ chối.

### 1.1. Mô hình dữ liệu cơ bản

Một manifest Kubernetes điển hình:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - containerPort: 80
```

Đọc theo bốn lớp:

| Trường | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| `apiVersion` | Group và version của kiểu đối tượng được gửi qua API | `apps/v1` |
| `kind` | Kiểu đối tượng ở dạng tên singular, thường viết PascalCase | `Deployment` |
| `metadata.name` | Tên một đối tượng trong phạm vi định danh của resource | `web` |
| `metadata.namespace` | Namespace chứa đối tượng nếu loại đó có scope namespaced | `demo-api` |

`spec` là trạng thái mong muốn cho phần lớn đối tượng workload; `status` thường phản ánh trạng thái quan sát. Không phải mọi loại đối tượng đều có `spec` và `status` theo cùng một hình thức, và schema thực tế phụ thuộc loại tài nguyên.

**Cảnh báo khái niệm:** `kind: Deployment` **không phải** tên resource dùng trong URL. Endpoint resource là `deployments` (số nhiều, chữ thường) thuộc `apps/v1`.

### 1.2. Bốn câu hỏi để đọc bất kỳ tài nguyên nào

Trước khi viết một manifest hoặc một rule RBAC, hãy hỏi:

1. **Nhóm nào?** Resource thuộc core group hay một nhóm có tên như `apps`, `batch`, `rbac.authorization.k8s.io`?
2. **Phiên bản nào?** Cluster hiện phục vụ version nào của group đó?
3. **Resource hay subresource nào?** `pods`, `deployments`, `deployments/scale`, `pods/log`...?
4. **Phạm vi nào?** Có cần namespace trong URL và quyền không, hay đây là đối tượng cấp cluster?

Chỉ cần trả lời bốn câu này, bạn đã giảm đáng kể lỗi endpoint, lỗi manifest và lỗi phân quyền.

---

## 2. API group và version: cách Kubernetes phân loại hợp đồng

### 2.1. Core API group và named API group

Kubernetes có hai dạng API group phổ biến.

**Core group** (còn gọi là *legacy group*) có tên group **rỗng**. Các tài nguyên cốt lõi như Pod, Service, ConfigMap, Secret, Namespace, Node, PersistentVolume và PersistentVolumeClaim thường được phục vụ qua đường dẫn:

```text
/api/v1
```

Manifest cho Pod:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: sample
```

Lưu ý `apiVersion: v1` nghĩa là **core group**, không có chuỗi `core/` hay tên group khác ở phía trước.

**Named API group** có tên rõ ràng, ví dụ:

| API group | Version thường gặp | Resource ví dụ |
| --- | --- | --- |
| `apps` | `v1` | `deployments`, `replicasets`, `statefulsets`, `daemonsets` |
| `batch` | `v1` | `jobs`, `cronjobs` |
| `rbac.authorization.k8s.io` | `v1` | `roles`, `rolebindings`, `clusterroles`, `clusterrolebindings` |
| `networking.k8s.io` | `v1` | `ingresses`, `networkpolicies`, `ingressclasses` |
| `autoscaling` | `v2` | `horizontalpodautoscalers` |
| `policy` | `v1` | `poddisruptionbudgets` |
| `storage.k8s.io` | `v1` | `storageclasses`, `csidrivers`, `csinodes` |
| `apiextensions.k8s.io` | `v1` | `customresourcedefinitions` |

Các group có tên đi qua tiền tố `/apis`:

```text
/apis/apps/v1
/apis/batch/v1
/apis/rbac.authorization.k8s.io/v1
```

Tên API group là **tên logic**, không phải tên namespace, node hay máy chủ API riêng.

### 2.2. Version là hợp đồng trao đổi dữ liệu

Một group có thể có nhiều version, chẳng hạn alpha/beta/GA tùy tài nguyên và phiên bản Kubernetes. Cách hiểu thông thường:

- `v1alpha1`: giao diện còn mang tính thử nghiệm, có thể thay đổi.
- `v1beta1`: tiến triển hơn nhưng vẫn cần xem chính sách tương thích.
- `v1`: phiên bản ổn định của giao diện đã được công bố.

Đây là **quy ước đặt tên**; phải kiểm tra mức hỗ trợ cụ thể của từng API trên phiên bản cluster đang sử dụng. Không suy diễn rằng một API `v1beta1` vẫn tồn tại vì từng có trong tài liệu cũ.

Một đối tượng có thể được đọc/ghi qua nhiều version được phục vụ trong một giai đoạn chuyển tiếp. API server có thể thực hiện chuyển đổi giữa version bên ngoài và dạng lưu trữ nội bộ; **version dùng trong manifest không nhất thiết trùng storage version**. Với CRD, cấu hình `served` và `storage` quyết định version nào phục vụ client, version nào dùng cho lưu trữ.

### 2.3. Discovery: tra cứu những gì cluster thực sự hỗ trợ

Không cần đoán endpoint từ tên sản phẩm hay bài viết cũ. Hãy hỏi cluster:

```bash
kubectl api-versions
kubectl api-resources
kubectl api-resources -o wide
kubectl api-resources --api-group=apps
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
```

Các cột thường gặp của `kubectl api-resources -o wide`:

| Cột | Đọc thế nào |
| --- | --- |
| `NAME` | Tên resource trong API, thường ở dạng số nhiều |
| `SHORTNAMES` | Tên viết tắt nếu được khai báo, ví dụ `po` cho `pods` |
| `APIVERSION` | `v1`, `apps/v1`, `batch/v1`... |
| `NAMESPACED` | `true` nếu resource nằm trong namespace |
| `KIND` | Tên kiểu đối tượng |
| `VERBS` | Các thao tác được API resource hỗ trợ; có thể khác giữa các subresource |

Ví dụ bảng được rút gọn để minh họa:

```text
NAME          APIVERSION    NAMESPACED   KIND
pods          v1            true         Pod
services      v1            true         Service
nodes         v1            false        Node
deployments   apps/v1       true         Deployment
jobs          batch/v1      true         Job
```

Đây là ví dụ về **cách đọc**, không phải cam kết rằng đầu ra trên mọi cluster có đúng thứ tự/các cột này. API discovery phụ thuộc version và API extensions đã cài.

### 2.4. Khi version không có trên cluster

Manifest cũ:

```yaml
apiVersion: apps/v1beta1
kind: Deployment
```

có thể bị từ chối trên những cluster không còn phục vụ API đó. Thông báo thường nêu không tìm thấy resource mapping cho group/version/kind. Cách xử lý:

1. Xem group/version hiện có qua `kubectl api-versions` và resource qua `kubectl api-resources`.
2. Tra schema mới bằng `kubectl explain deployment --api-version=apps/v1`.
3. Cập nhật **cả cấu trúc manifest** khi có thay đổi schema, không chỉ thay chuỗi version.
4. Kiểm thử trên môi trường phù hợp trước khi cập nhật production.

**Không nên dùng** `kubectl --validate=false` như giải pháp mặc định cho API đã bị loại bỏ: tắt kiểm tra phía client không thể tạo ra endpoint mà API server không cung cấp.

---

## 3. GVK và GVR: cùng một đối tượng, hai cách định danh

### 3.1. GVK (*Group–Version–Kind*)

GVK trả lời: **đối tượng JSON/YAML này thuộc kiểu nào?**

Ví dụ Deployment:

```text
Group   = apps
Version = v1
Kind    = Deployment
apiVersion: apps/v1
```

Ví dụ Pod:

```text
Group   = ""  (core group)
Version = v1
Kind    = Pod
apiVersion: v1
```

`kind` nằm trong phần thân của đối tượng và được dùng khi deserialize/validate một manifest. Kubernetes client dùng discovery/schema để biết GVK tương ứng có tài nguyên nào.

### 3.2. GVR (*Group–Version–Resource*)

GVR trả lời: **đường dẫn REST API thao tác tập đối tượng nào?**

```text
Group    = apps
Version  = v1
Resource = deployments
```

Đường dẫn collection của Deployment trong namespace `demo-api`:

```text
/apis/apps/v1/namespaces/demo-api/deployments
```

Một đối tượng cụ thể:

```text
/apis/apps/v1/namespaces/demo-api/deployments/web
```

Với Pod:

```text
/api/v1/namespaces/demo-api/pods
/api/v1/namespaces/demo-api/pods/sample
```

Resource name trong URL thường là dạng **số nhiều, chữ thường**, nhưng **không nên suy ra hoàn toàn bằng cách thêm `s` vào kind**: có các tên bất quy tắc, resource đặc biệt và tài nguyên do extension cung cấp. API discovery và RESTMapper là nguồn tra cứu đáng tin cậy.

### 3.3. Bảng ánh xạ GVK ↔ GVR

| Manifest `apiVersion` | Manifest `kind` | Resource khi gọi API | Ví dụ URL của collection |
| --- | --- | --- | --- |
| `v1` | `Pod` | `pods` | `/api/v1/namespaces/demo-api/pods` |
| `v1` | `Service` | `services` | `/api/v1/namespaces/demo-api/services` |
| `v1` | `Node` | `nodes` | `/api/v1/nodes` |
| `apps/v1` | `Deployment` | `deployments` | `/apis/apps/v1/namespaces/demo-api/deployments` |
| `batch/v1` | `Job` | `jobs` | `/apis/batch/v1/namespaces/demo-api/jobs` |
| `rbac.authorization.k8s.io/v1` | `ClusterRole` | `clusterroles` | `/apis/rbac.authorization.k8s.io/v1/clusterroles` |

`kubectl get deployments.apps -n demo-api` dùng tên resource đủ nhóm để tránh nhập nhằng. Cách viết `deployments.apps` là **resource.group**, không bao gồm version trong chuỗi rút gọn đó.

### 3.4. Ví dụ đọc trực tiếp qua API server

`kubectl get --raw` cho phép truy vấn endpoint dạng HTTP GET thông qua kết nối đã cấu hình của `kubectl`:

```bash
# Khám phá group và version
kubectl get --raw /api
kubectl get --raw /apis
kubectl get --raw /apis/apps/v1

# Collection cấp cluster và namespaced
kubectl get --raw /api/v1/nodes
kubectl get --raw /api/v1/namespaces/default/pods
kubectl get --raw /apis/apps/v1/namespaces/default/deployments
```

Kết quả thường là JSON, có thể dài. Những lệnh này cần kết nối cluster và quyền đọc tài nguyên tương ứng; `kubectl get --raw` không phải là cách bỏ qua RBAC. Namespace `default` trong ví dụ phải được đổi nếu muốn đọc namespace khác.

---

## 4. Resource, collection, tên riêng và các HTTP verb

### 4.1. Resource là tập đối tượng trên API

Resource `pods` là một **collection**; một Pod cụ thể được định danh bằng `metadata.name` trong namespace. Các đường dẫn thường có hai dạng:

```text
Collection: /api/v1/namespaces/demo-api/pods
Object:     /api/v1/namespaces/demo-api/pods/web-abc123
```

Các thao tác chính:

| HTTP method | Mục đích điển hình | RBAC verb liên quan |
| --- | --- | --- |
| `GET` một object | Đọc một đối tượng cụ thể | `get` |
| `GET` collection | Đọc danh sách đối tượng | `list` |
| `GET` collection với watch | Theo dõi thay đổi | `watch` |
| `POST` vào collection | Tạo đối tượng | `create` |
| `PUT` vào object | Thay thế/cập nhật đối tượng | `update` |
| `PATCH` vào object | Cập nhật một phần đối tượng | `patch` |
| `DELETE` object | Xóa một đối tượng | `delete` |
| `DELETE` collection | Xóa nhóm đối tượng theo request | `deletecollection` |

Đây là **ánh xạ khái niệm**, không có nghĩa mọi resource/subresource đều hỗ trợ toàn bộ method/verb. API discovery công bố những verb mà endpoint hỗ trợ.

`kubectl apply` có thể sử dụng các cơ chế PATCH, trong đó **server-side apply** dùng thao tác apply patch có field ownership. Đừng đồng nhất `apply` với một verb RBAC tên `apply`: RBAC kiểm tra thao tác API thực tế (`patch` hoặc thao tác liên quan).

### 4.2. Danh sách không đồng nghĩa watch

Controller cần quan sát thay đổi thay vì liên tục đọc lại toàn bộ đối tượng. Kubernetes API cung cấp cơ chế `list` và `watch` với các khái niệm như `resourceVersion`, `bookmark` hoặc cơ chế phục hồi watch phù hợp. Một watch dài có thể bị đóng hoặc hết hiệu lực lịch sử; client cần xử lý reconnect/relist theo API và thư viện đang dùng.

```text
LIST  /apis/apps/v1/namespaces/demo-api/deployments
WATCH /apis/apps/v1/namespaces/demo-api/deployments?watch=true
GET   /apis/apps/v1/namespaces/demo-api/deployments/web
```

Chúng có **verb RBAC khác nhau**: có `get` không đồng nghĩa có `list`, có `list` không đồng nghĩa có `watch`. Đội viết controller thường cần `get`, `list`, `watch` trên tài nguyên mà controller theo dõi, cùng `create`/`update`/`patch`/`delete` cho những tài nguyên mà controller có quyền quản lý.

### 4.3. API response có `kind: *List` là gì?

Lệnh `kubectl get pods -o json` thường trả đối tượng danh sách kiểu `PodList` chứa mảng `items`. `PodList` là kiểu dữ liệu trả về collection, **không nhất thiết là resource REST độc lập** tên `podlists`.

Ví dụ:

```json
{
  "apiVersion": "v1",
  "kind": "PodList",
  "items": [
    {
      "apiVersion": "v1",
      "kind": "Pod",
      "metadata": {
        "name": "web-abc123",
        "namespace": "demo-api"
      }
    }
  ]
}
```

Đầu ra trên chỉ là minh họa rút gọn; API thật có thêm `metadata`, `spec`, `status` và các trường khác. Không viết RBAC cho `podlists` khi mục tiêu là quyền `list` resource `pods`.

### 4.4. Tên trùng trên hai namespace vẫn là hai đối tượng khác nhau

Bạn có thể có:

```text
demo-api/Service: web
staging/Service:  web
```

Hai Service khác namespace và có danh tính API khác nhau. Cùng `kind`/`name` nhưng khác namespace chưa phải cùng object. Ngược lại, `Node` là tài nguyên cấp cluster, nên `metadata.namespace` không phải phần định danh của một Node.

---

## 5. Phạm vi tài nguyên: namespaced và cluster-scoped

### 5.1. Namespaced là gì?

Một tài nguyên **namespaced** có namespace là phần của đường dẫn và danh tính đối tượng:

```text
/api/v1/namespaces/{namespace}/pods/{name}
/apis/apps/v1/namespaces/{namespace}/deployments/{name}
```

Những ví dụ phổ biến:

- Pod, Service, ConfigMap, Secret, PersistentVolumeClaim.
- Deployment, StatefulSet, DaemonSet, ReplicaSet.
- Job, CronJob.
- Role, RoleBinding, NetworkPolicy, Ingress.
- HorizontalPodAutoscaler, PodDisruptionBudget.

Khi chạy `kubectl get pods` mà không truyền `-n`, `kubectl` sử dụng namespace của context (thường là `default` nếu chưa đổi). Để tránh thao tác nhầm, hãy viết rõ:

```bash
kubectl get pods -n demo-api
kubectl get deployments -n demo-api
kubectl get pods --all-namespaces
kubectl get pods -A
```

`--all-namespaces` là cách yêu cầu xem các đối tượng namespaced qua nhiều namespace; nó **không cấp thêm quyền**. RBAC vẫn được áp dụng theo từng API request.

### 5.2. Cluster-scoped là gì?

Tài nguyên **cluster-scoped** không nằm trong namespace:

```text
/api/v1/nodes/{name}
/api/v1/namespaces/{name}
/api/v1/persistentvolumes/{name}
/apis/rbac.authorization.k8s.io/v1/clusterroles/{name}
```

Ví dụ thường gặp:

- Node, Namespace, PersistentVolume.
- StorageClass, CSIDriver, CSINode.
- ClusterRole, ClusterRoleBinding.
- CustomResourceDefinition.
- IngressClass.

Không thêm `metadata.namespace` để biến Node/PV/StorageClass thành tài nguyên namespaced. Namespace là **một đối tượng cấp cluster**, dù nó đại diện vùng tên cho nhiều resource khác.

### 5.3. Bảng so sánh nhanh

| Tiêu chí | Namespaced | Cluster-scoped |
| --- | --- | --- |
| Danh tính | Group/resource + namespace + name | Group/resource + name |
| Ví dụ | `demo-api/deployment/web` | `node/worker-01` |
| URL object | Có đoạn `/namespaces/{ns}/` | Không có đoạn namespace |
| Trường `metadata.namespace` | Được dùng để xác định namespace | Không áp dụng như trường phạm vi |
| Lệnh `kubectl -n` | Xác định namespace truy vấn | Không khiến resource trở thành namespaced |
| Quyền thường dùng | Role/RoleBinding trong namespace hoặc quyền cấp cluster phù hợp | ClusterRole/ClusterRoleBinding theo cấu hình quyền |

**Phạm vi là thuộc tính của loại resource**, không phải quyền tùy ý trên từng object. Người dùng không thể tự thêm `namespace: demo-api` vào `Node` để cấp Node đó cho riêng namespace.

### 5.4. Namespaces không phải rào chắn bảo mật hoàn chỉnh

Namespace giúp phân chia tên và quản trị nhiều tài nguyên, nhưng nó **không tự tạo cách ly mạng, node, CPU, dữ liệu hoặc quyền truy cập** ở tất cả các lớp.

Để phân tách workload giữa nhóm/team thường cần kết hợp:

- RBAC cấp đúng quyền trên API.
- ResourceQuota và LimitRange (nếu phù hợp) để quản lý tài nguyên.
- NetworkPolicy được CNI thực thi để hạn chế kết nối.
- Admission policies/Pod Security Admission và `securityContext`.
- Node taint/affinity hoặc cluster tách riêng nếu yêu cầu cô lập mạnh.
- Quy trình quản lý Secret, storage, DNS và routing phù hợp.

Namespace dùng đúng giúp quản trị dễ hơn; mức cô lập thực tế đến từ **các lớp kiểm soát bổ sung**.

### 5.5. Namespace trong manifest và trong lệnh

Ví dụ hai cách đặt namespace:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: app-settings
  namespace: demo-api
data:
  MODE: test
```

```bash
kubectl apply -f app-settings.yaml
kubectl get configmap app-settings -n demo-api
```

Nếu manifest đã chỉ rõ namespace và người dùng cũng truyền `-n`, hai giá trị phải phù hợp; dùng namespace khác có thể bị từ chối tùy thao tác và công cụ. **Đừng dựa vào context mặc định** khi tự động hóa trên nhiều môi trường.

---

## 6. Subresource: thao tác chuyên biệt trên một resource

### 6.1. Vì sao có subresource?

Một resource có thể có các giao diện phụ để đọc hoặc thay đổi **một phần trạng thái** hay thực hiện **một thao tác chuyên biệt** mà không cấp quyền toàn bộ đối tượng.

Cấu trúc thường thấy:

```text
.../{resource}/{name}/{subresource}
```

Ví dụ:

```text
/apis/apps/v1/namespaces/demo-api/deployments/web/status
/apis/apps/v1/namespaces/demo-api/deployments/web/scale
/api/v1/namespaces/demo-api/pods/web-abc123/log
/api/v1/namespaces/demo-api/pods/web-abc123/exec
```

Các subresource có thể có schema, HTTP method và RBAC verb riêng. Không nên giả định mọi subresource đều trả cùng `kind` với parent.

### 6.2. Bảng các subresource quan trọng

| Resource/subresource | Vai trò | RBAC ví dụ | Lệnh/khả năng liên quan |
| --- | --- | --- | --- |
| `deployments/status` | Đọc/cập nhật phần trạng thái Deployment theo hợp đồng API | `get`, `update`, `patch` tùy client | Controller cập nhật trạng thái |
| `deployments/scale` | Đọc/điều chỉnh số replica bằng giao diện `Scale` | `get`, `update`, `patch` | `kubectl scale`, HPA |
| `statefulsets/scale` | Giao diện điều chỉnh replica của StatefulSet | `get`, `update`, `patch` | HPA, lệnh scale |
| `pods/log` | Lấy log container trong Pod | `get` | `kubectl logs` |
| `pods/exec` | Mở phiên thực thi lệnh trong container | Thường cần `create` | `kubectl exec` |
| `pods/attach` | Gắn phiên vào luồng I/O container | Thường cần `create` | `kubectl attach` |
| `pods/portforward` | Tạo phiên chuyển tiếp cổng qua API | Thường cần `create` | `kubectl port-forward` |
| `pods/ephemeralcontainers` | Cập nhật container tạm để debug Pod | `update`/`patch` phù hợp | `kubectl debug` theo chế độ |
| `pods/eviction` | Yêu cầu eviction Pod theo Eviction API | `create` | Drain/eviction client |
| `pods/binding` | Ràng buộc Pod với Node qua Binding API | `create` | Scheduler/binding client |
| `serviceaccounts/token` | Yêu cầu cấp token qua TokenRequest API | `create` | Công cụ dùng TokenRequest |

**Chú ý:** Subresource được hỗ trợ khác nhau theo loại resource và version. Các giao thức streaming có thể dùng các HTTP method/upgrade đặc thù tùy phiên bản client/server; quyền RBAC phải được thử đúng với client và cluster đang dùng. Ví dụ `kubectl exec` thường cần `create` trên `pods/exec`, không thể suy ra quyền này từ `get pods`.

### 6.3. `/status`: tách trạng thái quan sát khỏi trạng thái mong muốn

Deployment có hai vùng dữ liệu thường gặp:

```yaml
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 2
  availableReplicas: 2
  observedGeneration: 7
```

- `spec.replicas` mô tả **số replica mong muốn**.
- `status.replicas`, `readyReplicas`, `availableReplicas` phản ánh **những gì controller quan sát**.
- `metadata.generation` thường tăng khi trạng thái mong muốn thay đổi; `status.observedGeneration` giúp nhận biết controller đã quan sát đến thế hệ cấu hình nào (nếu tài nguyên/controller cung cấp trường này).

Các controller cập nhật `/status` mà không cần quyền thay đổi toàn bộ `spec`. Với những tài nguyên hỗ trợ status subresource, việc ghi tới endpoint chính thường không được dùng để thay đổi `status` như ghi tới `/status`. Cách tách này tránh một controller báo trạng thái vô tình sửa ý định của người vận hành.

```text
PATCH /apis/apps/v1/namespaces/demo-api/deployments/web/status
```

**Ví dụ quyền:** Một operator chỉ cần báo trạng thái có thể được cấp `patch` hoặc `update` đối với `widgets/status` mà không được phép cập nhật `widgets` ở endpoint chính. Tùy controller, nó có thể còn cần quyền `get/list/watch` để đọc đối tượng.

### 6.4. `/scale`: giao diện chung để chỉnh replica

`/scale` cung cấp kiểu đối tượng `Scale`, thường có dạng:

```yaml
apiVersion: autoscaling/v1
kind: Scale
metadata:
  name: web
  namespace: demo-api
spec:
  replicas: 5
status:
  replicas: 3
```

Phân biệt:

- `Scale.spec.replicas`: số replica **đang yêu cầu**.
- `Scale.status.replicas`: số replica quan sát qua đối tượng scale theo triển khai tài nguyên tương ứng.
- HPA có thể điều chỉnh mục tiêu scale của workload được hỗ trợ mà không cần biết đầy đủ schema workload bên dưới.
- Khi scale qua `kubectl`, controller vẫn cần thời gian tạo/xóa Pod, scheduler đặt Pod, kubelet khởi chạy và readiness thành công.

Đọc một endpoint scale trong namespace:

```bash
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments/web/scale
```

Việc đọc `/scale` dùng HTTP GET. Thao tác thay đổi qua `/scale` cần quyền phù hợp với HTTP method được dùng. **Quyền `patch deployments` không mặc nhiên cấp `patch deployments/scale`.**

### 6.5. `/log`, `/exec`, `/attach` và `/portforward`

Đây là các giao diện phục vụ quan sát hoặc tương tác với container:

```bash
kubectl logs deployment/web -n demo-api
kubectl exec -n demo-api pod/web-abc123 -- sh
kubectl port-forward -n demo-api deployment/web 8080:80
```

Cần phân biệt:

- `logs` đọc dữ liệu đầu ra của container; Kubernetes không phải hệ thống lưu log lâu dài. Log có thể mất khi container/node bị xóa hoặc theo chính sách lưu của runtime.
- `exec` mở một lệnh/process trong container, có thể làm thay đổi dữ liệu hoặc hành vi runtime; nên giới hạn cho người/công cụ thực sự cần.
- `port-forward` tạo đường kết nối tạm từ máy người vận hành tới một Pod được chọn, không tự biến Service thành endpoint public.
- `attach` kết nối tới I/O của process đang chạy, khác với tạo lệnh mới.

Nếu người dùng được `get pods` nhưng bị `Forbidden` khi `kubectl logs`, thiếu quyền `get pods/log` là một hướng kiểm tra. Nếu xem log được nhưng `kubectl exec` thất bại, cần kiểm tra quyền `pods/exec`, chính sách bảo mật và trạng thái container.

### 6.6. `/eviction`: tại sao `drain` không chỉ là xóa Pod?

Eviction API thường dùng resource phụ `pods/eviction` để yêu cầu hệ thống chủ động giải phóng Pod khỏi node, xét một số cơ chế như **PodDisruptionBudget (PDB)** khi áp dụng. Eviction là yêu cầu có chính sách; nó khác việc đơn thuần gửi DELETE cho Pod.

```text
POST /api/v1/namespaces/demo-api/pods/web-abc123/eviction
```

Phần thân yêu cầu chứa đối tượng `Eviction` (thường `apiVersion: policy/v1`, `kind: Eviction`). Quyền RBAC phù hợp là `create` trên `pods/eviction`. Eviction có thể bị từ chối hoặc yêu cầu thử lại khi việc gián đoạn vi phạm các điều kiện bảo vệ; PDB không bảo vệ mọi trường hợp lỗi node.

### 6.7. Truy cập subresource phải khớp chính xác

Trong RBAC:

```yaml
resources: ["pods"]
```

**không phải** là viết tắt cho mọi subresource như `pods/log` hay `pods/exec`.

Để đọc log:

```yaml
resources: ["pods/log"]
verbs: ["get"]
```

Để tương tác `/exec` theo quyền điển hình:

```yaml
resources: ["pods/exec"]
verbs: ["create"]
```

Muốn cấp quyền trên cả parent và subresource phải liệt kê chúng rõ ràng (hoặc dùng wildcard với nhận thức được phạm vi rất rộng). Đó là lý do `kubectl auth can-i` nhận dạng `pods/log`, `deployments/scale` như tên resource dùng khi kiểm tra quyền.

---

## 7. RBAC gắn trực tiếp với group, resource, verb và scope

### 7.1. Quy tắc RBAC trả lời câu hỏi nào?

Quyết định phân quyền thường cần thông tin:

```text
Chủ thể (user / group / ServiceAccount)
  + API group
  + resource hoặc subresource
  + verb
  + namespace hoặc phạm vi cluster
  + ràng buộc khác (nếu có)
```

Ví dụ, các yêu cầu dưới đây khác nhau:

| Yêu cầu | Group | Resource | Verb | Phạm vi |
| --- | --- | --- | --- | --- |
| Đọc Pod `web` | `""` | `pods` | `get` | `demo-api` |
| Liệt kê Pod | `""` | `pods` | `list` | `demo-api` |
| Xem log Pod | `""` | `pods/log` | `get` | `demo-api` |
| Exec vào Pod | `""` | `pods/exec` | `create` thường dùng | `demo-api` |
| Đọc Deployment | `apps` | `deployments` | `get` | `demo-api` |
| Scale Deployment | `apps` | `deployments/scale` | `patch` hoặc `update` | `demo-api` |
| Đọc Node | `""` | `nodes` | `get` | Cấp cluster |

RBAC **không tự cấp quyền** chỉ vì tên `kind` giống nhau hoặc đã có một quyền khác trên parent.

### 7.2. Role tối thiểu cho một công cụ đọc Pod và log

Ví dụ Role chỉ cho phép đọc một số thông tin trong namespace `demo-api`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: pod-observer
  namespace: demo-api
rules:
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["pods/log"]
    verbs: ["get"]
  - apiGroups: ["apps"]
    resources: ["deployments"]
    verbs: ["get", "list"]
```

Chú ý:

- `apiGroups: [""]` là **core API group**, không phải nhóm không có quyền.
- Với Deployment cần `apiGroups: ["apps"]`.
- Subresource log được ghi dưới dạng `pods/log`.
- Role thuộc namespace; rule không cho quyền đọc `nodes`, `namespaces` hoặc resource cấp cluster.
- **Tạo Role chưa cấp quyền cho bất kỳ chủ thể nào.** Cần `RoleBinding` gắn Role cho user/group/ServiceAccount phù hợp.

Ví dụ RoleBinding nếu đã có ServiceAccount `observer` trong `demo-api`:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: pod-observer-to-sa
  namespace: demo-api
subjects:
  - kind: ServiceAccount
    name: observer
    namespace: demo-api
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: pod-observer
```

Đây là cấu hình minh họa; ServiceAccount `observer` phải tồn tại. Không cấp quyền exec chỉ để xem log nếu không có nhu cầu thao tác trong container.

### 7.3. RoleBinding và ClusterRoleBinding khác nhau

- **Role** định nghĩa rules trong namespace.
- **RoleBinding** áp dụng quyền trong **namespace mà binding thuộc về**; nó có thể tham chiếu `Role` hoặc `ClusterRole`, nhưng phạm vi áp dụng vẫn là namespace đó.
- **ClusterRole** định nghĩa bộ quy tắc có thể dùng cho tài nguyên cluster-scoped, tài nguyên namespaced nhiều nơi hoặc non-resource URL.
- **ClusterRoleBinding** gắn ClusterRole với chủ thể ở phạm vi cluster.

Để đọc `nodes` hoặc `storageclasses`, chỉ tạo RoleBinding trong `demo-api` không đủ cấp quyền truy cập cấp cluster. Ngược lại, nếu chỉ cần đọc Pod trong một namespace, RoleBinding thường phù hợp hơn cấp quyền rộng toàn cluster.

### 7.4. Hạn chế quyền theo tên resource

RBAC rule có thể có `resourceNames` để hạn chế **tên đối tượng cụ thể** với các verb hỗ trợ. Ví dụ:

```yaml
apiGroups: [""]
resources: ["configmaps"]
resourceNames: ["app-settings"]
verbs: ["get", "update"]
```

Cần hiểu giới hạn:

- `create` thường không thể bị hạn chế theo `resourceNames` theo cách tương đương vì tên đối tượng có thể chưa xác định ở thời điểm phân quyền.
- Với `list` và `watch` có `resourceNames`, client phải đặt **field selector `metadata.name` phù hợp** để yêu cầu được ủy quyền.
- Không dùng `resourceNames` như cách cô lập toàn bộ tenant nếu còn nhiều API và subresource khác.

Việc thiết kế quyền phải dựa trên hành vi API thực tế, không chỉ nhìn tên lệnh `kubectl`.

### 7.5. Kiểm tra quyền trước khi debug

```bash
kubectl auth can-i get pods -n demo-api
kubectl auth can-i list pods -n demo-api
kubectl auth can-i get pods/log -n demo-api
kubectl auth can-i create pods/exec -n demo-api
kubectl auth can-i patch deployments/scale -n demo-api
kubectl auth can-i get nodes
```

`can-i` đánh giá quyền của **chủ thể đang dùng trong context hiện tại**. Kết quả không bảo đảm mọi thao tác sau đó thành công: API vẫn có thể bị admission, validation, policy hay tình trạng runtime chặn.

Để kiểm tra quyền của ServiceAccount khác, người có đủ quyền impersonation có thể sử dụng tùy chọn `--as=system:serviceaccount:demo-api:observer`. Không tự giả định bạn được impersonate người khác.

---

## 8. Tài nguyên mở rộng: CRD, custom resource và aggregated API

### 8.1. CRD tạo thêm API resource

Kubernetes hỗ trợ **CustomResourceDefinition (CRD)** để đăng ký loại tài nguyên mới trong API. Ví dụ một operator muốn quản lý đối tượng `Widget` thuộc group `demo.example.com`:

```yaml
apiVersion: apiextensions.k8s.io/v1
kind: CustomResourceDefinition
metadata:
  name: widgets.demo.example.com
spec:
  group: demo.example.com
  scope: Namespaced
  names:
    plural: widgets
    singular: widget
    kind: Widget
    shortNames:
      - wd
  versions:
    - name: v1
      served: true
      storage: true
      schema:
        openAPIV3Schema:
          type: object
          properties:
            spec:
              type: object
              properties:
                size:
                  type: integer
                  minimum: 1
```

Trong ví dụ:

- `CustomResourceDefinition` là **resource cấp cluster** thuộc `apiextensions.k8s.io/v1`.
- Custom resource `widgets` có **phạm vi Namespaced**, do `spec.scope` của CRD quyết định.
- Group/resource endpoint của một custom resource sẽ là:

```text
/apis/demo.example.com/v1/namespaces/demo-api/widgets
```

- Custom object có manifest:

```yaml
apiVersion: demo.example.com/v1
kind: Widget
metadata:
  name: sample-widget
  namespace: demo-api
spec:
  size: 2
```

Đây là ví dụ học thuật về schema tối thiểu. Trong production, CRD cần schema, validation, versioning, conversion và chính sách vận hành thích hợp.

### 8.2. CRD có resource nhưng chưa chắc có controller

API server có thể lưu/đọc custom object đã khai báo qua CRD. Nhưng khi bạn tạo:

```yaml
kind: Widget
spec:
  size: 2
```

**không có nghĩa sẽ tự xuất hiện Pod, Service hay volume**. Chỉ khi có controller/operator triển khai logic reconciliation cho `Widget`, trường `spec.size` mới có thể được diễn giải thành hành động.

Phân biệt:

```text
CRD                 → định nghĩa API, schema, scope và version
Custom Resource     → một đối tượng cụ thể của API đó
Custom Controller   → chương trình quan sát đối tượng và thực hiện hành vi
```

Nếu custom resource nằm ở `Cluster` scope, đường dẫn sẽ không có `/namespaces/{ns}`. Không thể đổi scope bằng cách tự thêm `metadata.namespace` vào object; phải thiết kế đúng từ CRD và kế hoạch nâng cấp.

### 8.3. CRD có thể khai báo `/status` và `/scale`

Trong CRD, tác giả API có thể cấu hình subresource:

```yaml
subresources:
  status: {}
  scale:
    specReplicasPath: .spec.replicas
    statusReplicasPath: .status.replicas
```

Đoạn trên chỉ là **phần bổ sung** trong một mục `spec.versions[]` thích hợp, không phải manifest CRD đầy đủ. Để hoạt động, schema và đối tượng phải có các trường `spec.replicas` và `status.replicas` phù hợp, cùng các yêu cầu khác của Scale API.

Khi được bật:

- Controller có thể cập nhật `/status` mà không thay đổi ý định trong `spec`.
- HPA có thể làm việc với `/scale` của custom resource **nếu** các điều kiện và metrics/controller liên quan được hỗ trợ.
- RBAC cho `widgets/status` và `widgets/scale` vẫn là quyền riêng với `widgets`.

### 8.4. API aggregation

Ngoài CRD, Kubernetes còn có **API aggregation layer**, cho phép đăng ký APIService để đưa một API server mở rộng vào Kubernetes API. Một số hệ thống metrics và phần mở rộng sử dụng cơ chế này.

Hai hướng khác nhau:

| Mô hình | Cách mở rộng | Điểm cần quan sát |
| --- | --- | --- |
| **CRD** | API server phục vụ custom resource được định nghĩa bằng CRD | CRD, schema, served/storage versions, conversion, controller |
| **Aggregated API** | API server chính chuyển tiếp các yêu cầu group/version phù hợp đến API server mở rộng | `APIService`, Service/endpoint của extension, TLS, availability |

Nếu `kubectl api-resources` không hoạt động tốt do API extension hỏng, nguyên nhân có thể nằm ở discovery hoặc một APIService không khỏe. Phải xác định nhóm API liên quan; không kết luận lỗi tất cả Kubernetes core chỉ từ một extension.

### 8.5. Tránh xung đột tên và giả định schema

Trong môi trường nhiều CRD, cùng tên resource có thể xuất hiện ở các group khác nhau. Ví dụ resource `widgets` từ hai group độc lập không phải cùng một loại đối tượng.

Khi tra cứu:

```bash
kubectl api-resources -o wide
kubectl get customresourcedefinitions
kubectl explain <resource> --api-version=<group/version>
```

Thay các placeholder bằng giá trị discovery thực tế. Với tên trùng, chỉ rõ resource kèm group, dùng đầy đủ `apiVersion` và `kind` trong manifest; đừng dùng short name mơ hồ trong tự động hóa production.

---

## 9. Ví dụ tổng hợp: từ manifest tới đường dẫn và quyền

Giả sử có ba tài nguyên trong hệ thống:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-api
spec:
  selector:
    app: web
  ports:
    - port: 80
      targetPort: 8080
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: app
          image: nginx:stable-alpine
          ports:
            - containerPort: 8080
```

**Đây là mẫu so sánh API**, không phải workload hoàn chỉnh để thử truy cập HTTP: cấu hình NGINX mặc định lắng nghe cổng 80, trong khi mẫu đặt `targetPort: 8080` và `containerPort: 8080`. Để chạy thực tế, cần làm cho cổng ứng dụng và Service khớp nhau (ví dụ đổi cả hai về 80). Việc API chấp nhận YAML không đồng nghĩa ứng dụng đã phục vụ được request.

Dựa vào manifest:

| Thành phần | Group/version | Kind | Resource/đường dẫn |
| --- | --- | --- | --- |
| Service `web` | Core `v1` | `Service` | `/api/v1/namespaces/demo-api/services/web` |
| Deployment `web` | `apps/v1` | `Deployment` | `/apis/apps/v1/namespaces/demo-api/deployments/web` |
| Pod do Deployment tạo | Core `v1` | `Pod` | `/api/v1/namespaces/demo-api/pods/{pod}` |
| Scale của Deployment | Giao diện scale của Deployment | `Scale` | `/apis/apps/v1/namespaces/demo-api/deployments/web/scale` |
| Log của Pod | Core `v1` | Dữ liệu log | `/api/v1/namespaces/demo-api/pods/{pod}/log` |

Tên `web` có thể đồng thời là tên **Service** và **Deployment** trong cùng namespace vì chúng thuộc **resource khác nhau**. Tên Pod do controller tạo có thể khác; không nên đoán tên Pod từ Deployment để gọi trực tiếp API.

### 9.1. Mô tả luồng dữ liệu và quyền

```mermaid
flowchart TD
    M["Manifest: apiVersion + kind + metadata"] --> MAP["Discovery / RESTMapper: GVK → GVR"]
    MAP --> URL["Resource URL + namespace/name"]
    URL --> AUTH["API server: Authentication / RBAC / Admission"]
    AUTH --> OBJ["Đối tượng được đọc/ghi hoặc từ chối"]
    OBJ --> CTR["Controller quan sát spec và cập nhật trạng thái"]
    CTR --> STATUS["Subresource status"]
    HPA["HPA / người vận hành"] --> SCALE["Subresource scale"]
    SCALE --> AUTH
    OBS["Công cụ quan sát"] --> LOG["Pod log / exec / portforward"]
    LOG --> AUTH
```

Sơ đồ nhắc rằng `kubectl` không đoán URL từ chuỗi tên file: client thực hiện mapping từ **GVK trong manifest** sang **GVR của API endpoint**, dựa trên discovery/schema được hỗ trợ.

---

## 10. Thực hành an toàn trên một namespace thử nghiệm

> Thực hiện trên cluster học tập có quyền tạo Namespace và workload. Bắt đầu bằng kiểm tra context. Các lệnh ghi chỉ tác động đến `demo-api`; các lệnh raw đọc API và discovery không thay đổi tài nguyên. Tránh thử trên cluster production hoặc namespace dùng chung.

### 10.1. Kiểm tra API mà cluster có

```bash
kubectl config current-context
kubectl api-versions
kubectl api-resources -o wide
kubectl api-resources --api-group=apps
kubectl api-resources --namespaced=false
kubectl explain deployment --api-version=apps/v1
kubectl explain deployment.spec --api-version=apps/v1
```

Trả lời bằng quan sát:

- Pod nằm ở `APIVERSION` nào? Có namespaced không?
- Deployment thuộc group nào? Kind khác resource ra sao?
- Node, StorageClass, ClusterRole có namespaced không?
- Group/version `autoscaling/v2` có được cluster phục vụ không?
- Có custom resource nào do CRD hoặc API extension cung cấp không?

### 10.2. Tạo Deployment đúng cổng

Lưu thành `api-resources-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-api
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: demo-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 128Mi
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: demo-api
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
```

Trong production nên sử dụng image đã kiểm thử và pin bằng digest; `nginx:stable-alpine` là tag thay đổi theo thời gian, dùng ở đây để minh họa.

```bash
kubectl apply -f api-resources-demo.yaml
kubectl -n demo-api rollout status deployment/web
kubectl -n demo-api get deployment,replicaset,pod,service -o wide
kubectl -n demo-api get deployments.apps
kubectl -n demo-api get services
```

Lệnh `get deployments.apps` chỉ rõ resource `deployments` thuộc group `apps`; lệnh `get services` truy cập resource core `services`.

### 10.3. So sánh `get` chuẩn với raw endpoint

```bash
# Deployment object
kubectl -n demo-api get deployment web -o json
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments/web

# Collection Deployment và Service
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments
kubectl get --raw /api/v1/namespaces/demo-api/services

# Đường dẫn cluster-scoped
kubectl get --raw /api/v1/namespaces/demo-api
```

So sánh `apiVersion`, `kind`, `metadata.name`, `metadata.namespace`, `spec` và `status` giữa các lệnh. Hai lệnh đầu truy vấn cùng một resource/object nhưng khác cách thể hiện: `kubectl get deployment` tự làm discovery/mapping, còn `--raw` yêu cầu đường dẫn API cụ thể.

### 10.4. Quan sát subresource `/scale`

```bash
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments/web/scale
kubectl -n demo-api scale deployment/web --replicas=3
kubectl -n demo-api rollout status deployment/web
kubectl get --raw /apis/apps/v1/namespaces/demo-api/deployments/web/scale
kubectl -n demo-api get pods -o wide
```

Phân biệt số replica khai báo với số đang tồn tại/ready theo thời điểm. Một API GET có thể trả trước khi controller tạo đủ Pod. Thao tác scale ở đây minh họa quá trình cập nhật desired state và controller hội tụ; không phải `kubectl scale` trực tiếp gọi runtime chạy thêm container.

### 10.5. So sánh parent và subresource log

Lấy tên Pod thực:

```bash
kubectl -n demo-api get pods -l app=web
```

Sau đó thay `TEN_POD_THUC_TE` bằng tên hiển thị:

```bash
kubectl -n demo-api get pod TEN_POD_THUC_TE -o yaml
kubectl -n demo-api logs pod/TEN_POD_THUC_TE
kubectl auth can-i get pods -n demo-api
kubectl auth can-i get pods/log -n demo-api
```

Bạn sẽ thấy việc đọc object và đọc log là **hai API request riêng**. Lệnh `kubectl logs` có thể chưa có dòng log nào nếu Pod chưa nhận request; đó không nhất thiết là sự cố.

Để tạo lưu lượng không cần công khai Service ra Internet, có thể dùng port-forward từ máy đang chạy lệnh:

```bash
kubectl -n demo-api port-forward service/web 8080:80
# Trong một terminal khác trên cùng máy:
curl http://localhost:8080/
```

Lệnh port-forward là thao tác streaming, cần quyền và kết nối phù hợp; nó không chứng minh public networking đã được cài.

### 10.6. Quan sát namespaced và cluster-scoped

```bash
kubectl -n demo-api get pods
kubectl get pods --all-namespaces
kubectl get nodes
kubectl get namespaces
kubectl get storageclasses
kubectl get clusterroles
```

`-n demo-api` chỉ áp dụng có ý nghĩa cho loại namespaced. Nếu được phép xem cluster resources, lưu ý `nodes`, `namespaces`, `storageclasses`, `clusterroles` không sống trong namespace `demo-api`.

### 10.7. Dọn thử nghiệm

Nếu đã xác nhận đúng context và namespace `demo-api` chỉ dành riêng cho bài này:

```bash
kubectl -n demo-api get all
kubectl delete namespace demo-api
```

Xóa namespace là thao tác **xóa mọi tài nguyên namespaced** bên trong, gồm những loại không được liệt kê hết bởi `kubectl get all`. Không thực hiện trên namespace có người khác sử dụng hoặc chứa PVC/Secret/dữ liệu cần giữ.

---

## 11. Xử lý lỗi dựa trên group, resource, subresource và scope

### 11.1. `Forbidden` và `Unauthorized` khác nhau thế nào?

| Mã/trường hợp | Nguyên nhân cần xem trước | Cách chẩn đoán |
| --- | --- | --- |
| `401 Unauthorized` | Chưa xác thực được client/token/chứng chỉ | Context, credential, cơ chế authentication |
| `403 Forbidden` | Chủ thể đã được xác thực nhưng thiếu quyền hoặc bị cơ chế ủy quyền từ chối | `kubectl auth can-i`, group/resource/subresource/verb/namespace |
| `404 NotFound` | Object không tồn tại hoặc URL/group/version/namespace không đúng | Discovery, `metadata.name`, namespace và endpoint |
| `405 MethodNotAllowed` | HTTP method không được endpoint hỗ trợ | `kubectl api-resources -o wide`, tài liệu API |
| `409 Conflict` | Xung đột cập nhật concurrent/resourceVersion hoặc điều kiện liên quan | Đọc lại object, áp dụng patch/update có điều kiện phù hợp |
| `422 UnprocessableEntity` | Dữ liệu không hợp lệ theo validation/schema | Đọc thông báo field và sửa manifest |
| `503 ServiceUnavailable` | API server/extension hoặc thành phần phục vụ chưa khả dụng | APIService/controller/backend, health và logs nếu có |

Bảng chỉ nêu hướng thường gặp; **mã và thông báo cụ thể** quyết định nguyên nhân. Ví dụ `Forbidden` cũng có thể phát sinh từ cơ chế admission hoặc policy; không thể tự kết luận chỉ do RoleBinding.

### 11.2. Quyền đọc Pod có nhưng log bị từ chối

Thông báo dạng:

```text
Error from server (Forbidden):
pods "web-abc123" is forbidden:
User "..." cannot get resource "pods/log"
in API group "" in the namespace "demo-api"
```

Cách đọc:

- `pods/log` là **subresource**, không phải `pods`.
- API group `""` là **core group**.
- RBAC verb cần xem là `get`.
- Namespace cần quyền là `demo-api`.

Chạy:

```bash
kubectl auth can-i get pods -n demo-api
kubectl auth can-i get pods/log -n demo-api
```

Nếu kết quả khác nhau, kiểm tra Role/ClusterRole và RoleBinding/ClusterRoleBinding tương ứng. Không cần cấp `cluster-admin` chỉ để đọc log một namespace.

### 11.3. Nhầm resource với kind trong RBAC

Rule viết như:

```yaml
apiGroups: ["apps"]
resources: ["Deployment"]
verbs: ["get"]
```

không đúng định dạng resource mong muốn. Trong RBAC `resources` dùng tên **REST resource** như `deployments` (chữ thường, số nhiều), không dùng Kind `Deployment`. Rule đúng:

```yaml
apiGroups: ["apps"]
resources: ["deployments"]
verbs: ["get"]
```

Nếu muốn quyền scale, cần thêm rule cho `deployments/scale` với verb phù hợp.

### 11.4. Sai namespace và resource scope

Tình huống: Deployment `web` nằm ở `staging`, nhưng lệnh:

```bash
kubectl get deployment web -n demo-api
```

trả `NotFound`. Kiểm tra namespace thực, hoặc:

```bash
kubectl get deployments --all-namespaces
```

nếu có quyền. Đừng tạo Deployment trùng ở namespace khác chỉ để làm lệnh thành công khi chưa xác định ứng dụng thuộc đâu.

Ngược lại, lệnh điều khiển Node không có scope namespace:

```bash
kubectl get node worker-01
```

Với Node, tên không chứa namespace. Đừng thêm `metadata.namespace` vào manifest Node; việc đặt `-n` không biến nó thành đối tượng namespaced.

### 11.5. Tên giống nhau nhưng khác group

Nếu cluster có nhiều tài nguyên tên `widgets` ở các group khác nhau, cú pháp ngắn có thể bị nhập nhằng. Kiểm tra:

```bash
kubectl api-resources -o wide
```

Rồi dùng resource kèm group, `apiVersion`/`kind` rõ ràng và kiểm tra endpoint. Cách này đặc biệt quan trọng với API extension/CRD và automation chạy trên nhiều cluster.

### 11.6. `status` chậm cập nhật có phải lỗi API?

Không nhất thiết. `spec.replicas=3` được API server ghi nhận trước khi ReplicaSet, scheduler và kubelet hoàn tất. Đọc:

```bash
kubectl -n demo-api get deployment web -o yaml
kubectl -n demo-api describe deployment web
kubectl -n demo-api get pods -o wide
kubectl -n demo-api get events --sort-by=.lastTimestamp
```

So sánh `metadata.generation`, `status.observedGeneration` (nếu có), `readyReplicas` và Events. Nếu controller chưa xử lý được hoặc Pod chưa `Ready`, đó là **chênh lệch desired/observed state** cần tìm bằng chứng, không nhất thiết là API server lưu dữ liệu sai.

---

## 12. Thiết kế client/controller đúng hợp đồng API

### 12.1. Discovery thay vì hardcode

Với một công cụ quản lý nhiều loại đối tượng, nên dùng Kubernetes client library/dynamic client cùng **RESTMapper/discovery** để chuyển GVK thành GVR. Không tự tạo tên số nhiều bằng công thức đơn giản và không giả định mọi resource đều có namespace.

Pseudo-code khái niệm:

```text
input = { apiVersion: "apps/v1", kind: "Deployment", metadata: ... }

gvk = parse(apiVersion, kind)
mapping = discovery.RESTMapping(gvk)
# mapping.resource: deployments.apps/v1
# mapping.scope: Namespaced

if mapping.scope == Namespaced:
    endpoint = /apis/apps/v1/namespaces/<namespace>/deployments
else:
    endpoint = /apis/apps/v1/deployments

client.create_or_patch(endpoint, input)
```

Ví dụ chỉ minh họa luồng xử lý; hàm `RESTMapping` và cách tạo client cụ thể phụ thuộc thư viện/ngôn ngữ. Đừng tự lắp URL rồi gọi HTTP khi đã có thư viện Kubernetes hỗ trợ xác thực, discovery, retry và version negotiation.

### 12.2. `resourceVersion`, optimistic concurrency và watch

Controller thường đọc object, tính chênh lệch, cập nhật và tiếp tục quan sát. Trong môi trường nhiều tác nhân, object có thể đổi giữa lúc đọc và lúc ghi. Kubernetes hỗ trợ kiểm soát đồng thời thông qua `metadata.resourceVersion` và các kiểu PATCH/update phù hợp.

Các nguyên tắc:

- Không xóa/trộn trường do controller khác sở hữu khi cập nhật.
- Khi gặp `409 Conflict`, đọc lại trạng thái và tính lại thay đổi; không ghi đè mù.
- Với server-side apply, hiểu **field ownership/field manager** trước khi dùng `--force-conflicts`.
- Dùng informers/watch/relist theo thư viện để tránh truy vấn dồn dập, xử lý watch hết hạn hay kết nối đứt.
- Đánh giá `status.observedGeneration` trước khi coi status đã phản ánh spec mới.
- Tách quyền cập nhật `spec` và `/status` nếu API có status subresource.

### 12.3. Status, conditions và observedGeneration

Một controller chất lượng cần thể hiện trạng thái có ích, không chỉ tạo Pod:

```yaml
status:
  observedGeneration: 12
  conditions:
    - type: Ready
      status: "False"
      reason: DependencyUnavailable
      message: "Không kết nối được storage backend"
```

Đây là cấu trúc **minh họa cho custom resource**, không phải schema chuẩn chung cho mọi built-in resource. Người viết CRD/controller cần định nghĩa types/reasons rõ ràng theo schema và cập nhật qua `/status` khi đã bật subresource.

Nhờ conditions, người vận hành thấy resource đang chờ gì. Kubernetes API cho phép lộ trạng thái, nhưng chất lượng thông điệp phụ thuộc người xây controller.

### 12.4. Các quyền cần thiết cho controller phải được mô tả rõ

Một custom controller quản lý `Widget` có thể cần:

```yaml
rules:
  - apiGroups: ["demo.example.com"]
    resources: ["widgets"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["demo.example.com"]
    resources: ["widgets/status"]
    verbs: ["get", "patch", "update"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get", "list", "watch", "create", "delete"]
```

Đây là **phần `rules` minh họa** bên trong Role/ClusterRole, không phải manifest độc lập. Quyền cần thiết phụ thuộc controller có tạo Pod thật hay không và CRD có scope nào. Không tự cấp quyền `*` cho tất cả API groups/resources/verbs vì tiện triển khai.

### 12.5. Đánh giá chi phí và an toàn của API

- Tránh polling `list` toàn cluster liên tục khi watch/informer phù hợp.
- Không đưa token, Secret hay dữ liệu người dùng nhạy cảm vào log hoặc URL.
- Sử dụng ServiceAccount riêng, RBAC theo nhu cầu và authentication chuẩn của môi trường.
- Cẩn trọng các subresource điều khiển phiên tương tác như `exec`, `portforward`, `attach` vì chúng có thể tạo đường tác động trực tiếp tới runtime.
- Kiểm thử manifest/CRD trên version cluster đích và kiểm soát deprecation khi nâng cấp Kubernetes.
- Sử dụng `kubectl auth can-i` để xác minh permission; kiểm thử chức năng thật để xác nhận admission, network, controller và runtime.

---

## 13. Một sơ đồ đối chiếu tổng thể

```mermaid
flowchart TB
    F["Manifest YAML: apiVersion, kind, metadata"] --> GVK["GVK xác định kiểu dữ liệu"]
    GVK --> DISC["Discovery / RESTMapper"]
    DISC --> GVR["GVR: group + version + resource"]
    GVR --> SCOPE{"Scope của resource?"}
    SCOPE -->|Namespaced| N["/api[s]/.../namespaces/{ns}/{resource}/{name}"]
    SCOPE -->|Cluster-scoped| C["/api[s]/.../{resource}/{name}"]
    N --> APISERVER["API server"]
    C --> APISERVER
    APISERVER --> RBAC["Authentication + Authorization + Admission"]
    RBAC --> MAIN["Resource chính: spec/metadata"]
    RBAC --> SUB["Subresource: status, scale, log, exec..."]
    MAIN --> CTRL["Controller theo dõi và hội tụ"]
    CTRL --> SUB
```

Một ví dụ hoàn chỉnh:

```text
Manifest:
  apiVersion: apps/v1
  kind: Deployment
  metadata:
    name: web
    namespace: demo-api

GVK:
  apps / v1 / Deployment

GVR:
  apps / v1 / deployments

Scope:
  Namespaced

Resource URL:
  /apis/apps/v1/namespaces/demo-api/deployments/web

Subresource scale URL:
  /apis/apps/v1/namespaces/demo-api/deployments/web/scale

Subresource status URL:
  /apis/apps/v1/namespaces/demo-api/deployments/web/status
```

Với Pod, dùng core group và `/api/v1/...`; với Node dùng đường dẫn cấp cluster và **không có namespace**. Đó là toàn bộ khác biệt thiết yếu cần ghi nhớ trước khi lập trình một client hoặc viết policy RBAC.

---

## 14. Câu hỏi tự kiểm tra

**1. Vì sao `apiVersion: v1` của Pod khác với `apps/v1` của Deployment?**

Vì Pod thuộc **core group** có tên group rỗng; Deployment thuộc **named group `apps`**. API path tương ứng dùng `/api/v1` và `/apis/apps/v1`.

**2. `kind: Deployment` có thể đưa nguyên chuỗi `Deployment` vào `resources` của RBAC không?**

Không. `kind` xác định kiểu đối tượng; RBAC `resources` dùng REST resource name, ở đây là `deployments` chữ thường, số nhiều, với `apiGroups: ["apps"]`.

**3. Một người dùng xem Pod được nhưng `kubectl logs` bị Forbidden. Cần xem quyền nào?**

`get pods/log` trong core group và namespace của Pod. `get pods` không tự cấp `get pods/log`.

**4. Có thể đặt một `Node` vào namespace `staging` bằng `metadata.namespace` không?**

Không. Scope của `nodes` là **cluster-scoped**. Namespace không phải trường định danh Node.

**5. Vì sao `kubectl scale` và `kubectl patch deployment` có thể cần quyền khác nhau?**

Một thao tác có thể đi qua `deployments/scale`; thao tác kia đi qua `deployments` chính. RBAC phân biệt parent và subresource.

**6. Khi nào `status.observedGeneration` hữu ích?**

Khi cần biết controller đã quan sát cấu hình mới nhất chưa. Nếu `status.observedGeneration` còn thấp hơn `metadata.generation`, status có thể chưa phản ánh desired state hiện tại (với tài nguyên có các trường đó).

**7. CRD có `scope: Namespaced` và kind `Widget`. Endpoint của một Widget ở `demo-api` là gì nếu group `demo.example.com`, version `v1`, plural `widgets`?**

`/apis/demo.example.com/v1/namespaces/demo-api/widgets/{name}`. CRD bản thân là resource cấp cluster; các Widget là resource namespaced theo cấu hình đó.

**8. Vì sao `kubectl api-resources` hữu ích hơn việc đoán tên resource bằng cách thêm chữ `s` vào kind?**

Vì API discovery cung cấp resource name thực, version, scope, supported verbs và short names; một số tên/extension không tuân theo cách số nhiều đơn giản.

**9. `RoleBinding` trỏ đến `ClusterRole` có tự cấp quyền `get nodes` cho user trong namespace đó không?**

Không. RoleBinding áp dụng quyền ở namespace của binding; để cấp quyền trên resource cấp cluster như `nodes`, cần cấp quyền phù hợp ở phạm vi cluster.

**10. `POST /api/v1/namespaces/demo-api/pods/my-pod/eviction` khác gì `DELETE` Pod?**

Nó gửi một **Eviction API request** qua subresource `pods/eviction`, có thể chịu chính sách gián đoạn như PDB; DELETE là thao tác xóa resource chính. Quyền RBAC và hành vi có thể khác nhau.

**11. Vì sao operator có quyền cập nhật `widgets/status` vẫn có thể không được chỉnh `widgets/spec`?**

Bởi status subresource là endpoint độc lập. RBAC có thể cho `update/patch` trên `widgets/status` và chỉ `get/list/watch` trên `widgets` chính.

**12. Khi nâng cấp cluster, manifest dùng version cũ bị lỗi mapping. Cách xử lý?**

Kiểm tra API discovery của cluster mới, tìm group/version/resource còn được phục vụ, cập nhật manifest theo schema hiện hành và kiểm thử; không xem tắt validation là giải pháp thay API endpoint đã bị loại bỏ.

---

## 15. Bảng ghi nhớ và kết luận

| Khi cần... | Hãy kiểm tra... | Ví dụ |
| --- | --- | --- |
| Xác định kiểu object từ manifest | GVK: `apiVersion` và `kind` | `apps/v1`, `Deployment` |
| Gọi REST API tài nguyên | GVR: group/version/resource | `apps/v1/deployments` |
| Biết có cần namespace | Scope qua discovery | `pods`: true; `nodes`: false |
| Biết ai được đọc/sửa | RBAC: group, resource, verb, namespace | `get pods/log` trong `demo-api` |
| Đọc trạng thái controller | Resource object và subresource `/status` | `deployments/web/status` |
| Điều chỉnh replica | Giao diện `/scale` và workload controller | `deployments/web/scale` |
| Xem log hay vào container | Subresource chuyên biệt | `pods/log`, `pods/exec` |
| Làm việc với API mở rộng | CRD/APIService và discovery | `widgets.demo.example.com` |
| Chẩn đoán lỗi 404/403 | Endpoint, namespace, group/version, verb, quyền | `kubectl auth can-i`, `api-resources` |

**Nguyên tắc trung tâm:** Manifest mô tả đối tượng bằng **GVK**; API thao tác các tập đối tượng bằng **GVR**; mỗi resource có **scope** rõ ràng; subresource mở ra giao diện riêng cho những chức năng như **status, scale và logs**. Nhận diện đúng bốn lớp này giúp bạn triển khai workload, phân quyền theo đặc quyền tối thiểu, vận hành controller/HPA và xử lý sự cố Kubernetes nhất quán theo trạng thái mong muốn.

### Tài liệu tham khảo

- [Kubernetes API Concepts](https://kubernetes.io/docs/reference/using-api/api-concepts/) — Tổ chức resource, thao tác và cơ chế API.
- [Kubernetes API Overview](https://kubernetes.io/docs/reference/using-api/) — Tài liệu sử dụng Kubernetes API.
- [API Reference](https://kubernetes.io/docs/reference/kubernetes-api/) — Nhóm API, object và endpoint theo phiên bản.
- [Object Names and IDs](https://kubernetes.io/docs/concepts/overview/working-with-objects/names/) — Tên và danh tính object.
- [Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/) — Phạm vi quản lý namespaced.
- [RBAC Authorization](https://kubernetes.io/docs/reference/access-authn-authz/rbac/) — Rule cho API groups, resources và verbs.
- [Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — CRD và custom resources.
- [Extend the Kubernetes API with CustomResourceDefinitions](https://kubernetes.io/docs/tasks/extend-kubernetes/custom-resources/custom-resource-definitions/) — Khai báo CRD và subresources.
- [API Aggregation Layer](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/apiserver-aggregation/) — Aggregated API server.
- [kubectl api-resources](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_api-resources/) — Discovery tài nguyên.
- [kubectl auth can-i](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_auth/kubectl_auth_can-i/) — Kiểm tra quyền.
