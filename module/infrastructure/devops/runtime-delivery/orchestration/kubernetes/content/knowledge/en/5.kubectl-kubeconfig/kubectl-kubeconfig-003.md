# Sử dụng get, describe, explain và api-resources để khám phá cụm

> **Chương:** kubectl và kubeconfig  
> **Mô-đun:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`
>
> Khi vận hành Kubernetes, điều quan trọng đầu tiên là biết **cluster đang có những tài nguyên nào, trạng thái của chúng ra sao, API cho phép khai báo những trường gì và vì sao trạng thái thực tế khác mong đợi**. Bài học tập trung vào bốn lệnh quan sát và khám phá: `kubectl get`, `kubectl describe`, `kubectl explain` và `kubectl api-resources`. Chúng giúp bạn chuẩn bị cho các chủ đề Pod, Deployment, Service, networking, storage, scheduling, RBAC, autoscaling, rollout và troubleshooting theo nguyên tắc **trạng thái mong muốn**.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích sự khác nhau giữa **khám phá loại tài nguyên** (`api-resources`), **tra cấu trúc API** (`explain`), **đọc danh sách/chi tiết đối tượng** (`get`) và **phân tích đối tượng cùng sự kiện** (`describe`).
2. Chọn đúng **context**, **namespace**, **resource type**, **tên đối tượng** và kiểu output trước khi chạy lệnh.
3. Sử dụng `get` để liệt kê, lọc bằng label/field selector, sắp xếp, theo dõi thay đổi và lấy dữ liệu cấu trúc.
4. Sử dụng `describe` để đọc điều kiện, sự kiện, container, lịch scheduling, volume và thông tin quan hệ giữa các đối tượng.
5. Sử dụng `explain` để tra `spec`, `status` và các trường lồng nhau của manifest Kubernetes; nhận biết khác biệt giữa schema và trạng thái runtime.
6. Sử dụng `api-resources` để biết cluster **thực sự phục vụ những resource type nào**, kể cả CRD, group/version và phạm vi namespace.
7. Đi từ triệu chứng đến bằng chứng khi Pod Pending, ứng dụng không Ready hoặc Service không có backend, đồng thời tuân thủ phạm vi quyền RBAC và bảo vệ dữ liệu nhạy cảm.

## 1. Bức tranh tổng quan: bốn câu hỏi, bốn lệnh

Một Kubernetes cluster vận hành qua API server. Trạng thái mong muốn của workload thường được khai báo trong trường `spec`; controller và kubelet cố gắng đưa các đối tượng thực tế đến trạng thái đó. Thông tin quan sát, điều kiện và dữ liệu runtime thường xuất hiện trong `status`, các đối tượng liên quan và Events.

Bạn không cần bắt đầu bằng việc thay đổi manifest hoặc restart Pod. Trước hết hãy trả lời:

| Câu hỏi | Lệnh phù hợp | Bạn sẽ nhận được gì? |
| --- | --- | --- |
| **Cluster này có thể quản lý loại tài nguyên nào?** | `kubectl api-resources` | Tên resource, nhóm/phiên bản API, phạm vi namespace, Kind, short name và các verb được hỗ trợ |
| **Một tài nguyên có thể khai báo trường nào?** | `kubectl explain` | Tài liệu schema: kiểu dữ liệu, mô tả field và các field con |
| **Hiện có đối tượng nào và giá trị hiện tại là gì?** | `kubectl get` | Danh sách, trạng thái tóm tắt hoặc JSON/YAML của đối tượng đang tồn tại |
| **Tại sao một đối tượng chưa đạt trạng thái mong muốn?** | `kubectl describe` | Bản trình bày giàu ngữ cảnh: điều kiện, container, volume, lịch sử sự kiện và nguyên nhân |

Ví dụ, khi Pod `orders-api-abc` chưa chạy:

~~~text
api-resources → Có loại "pods", "deployments", "events" không?
      ↓
explain       → Pod.spec.containers / resources.requests nghĩa là gì?
      ↓
get           → Pod đang Pending? NODE đã được gán? ReplicaSet nào sở hữu?
      ↓
describe      → Events có "FailedScheduling", "FailedMount" hay "FailedPull"?
      ↓
Điều tra đúng lớp: scheduling / image / storage / networking / ứng dụng
~~~

**Hai trục thông tin cần tách biệt:**

- **Mô hình API:** `api-resources` và `explain` cho biết *loại tài nguyên và schema*, không cho biết cụ thể ứng dụng đang lỗi.
- **Trạng thái đối tượng thực:** `get` và `describe` đọc *các đối tượng hiện có*. Chúng không thay thế metric, application logs hay packet tracing khi cần điều tra sâu.

### 1.1. Vì sao chọn đúng lệnh tiết kiệm thời gian?

Nếu không biết một trường YAML có hợp lệ không, xem log container sẽ không giúp bạn hiểu schema. Nếu Service không có endpoint Ready, xem mô tả `Service.spec` thôi vẫn chưa biết Pod nào đang NotReady. Nếu CRD chưa được cài, lệnh `kubectl get` theo tên Kind đó sẽ lỗi ngay, bất kể Pod có khỏe hay không. Chọn công cụ theo câu hỏi giúp tránh sửa nhầm lớp.

## 2. Trước khi khám phá: đảm bảo đang truy cập đúng cluster

`kubectl` là client gọi Kubernetes API server. Nó thường dùng **kubeconfig** để biết endpoint cluster, thông tin xác thực, context và namespace mặc định. Một máy phát triển có thể kết nối nhiều cluster: kind/minikube, development, staging và production. **Lệnh chỉ đọc chạy nhầm context vẫn có thể làm lộ dữ liệu nhạy cảm**, hoặc khiến bạn đưa ra chẩn đoán sai.

### 2.1. Context là gì?

Một context thường liên kết:

- Một **cluster**: API server và thông tin chứng chỉ/kết nối.
- Một **user/credential**: danh tính gửi yêu cầu đến API server.
- Có thể có **namespace mặc định**: phạm vi của các lệnh namespaced khi không truyền `-n`.

**Context không phải cluster**: nhiều context có thể cùng trỏ một cluster nhưng dùng user hoặc namespace khác nhau.

~~~mermaid
flowchart LR
    C["kubectl + kubeconfig"] --> CTX["Context được chọn"]
    CTX --> CL["Cluster: API server"]
    CTX --> U["User / credentials"]
    CTX --> NS["Namespace mặc định (nếu cấu hình)"]
    CL --> API["API discovery và resource requests"]
~~~

### 2.2. Các bước kiểm tra chỉ đọc

~~~bash
# Xem các context được cấu hình và context đang chọn.
kubectl config get-contexts
kubectl config current-context

# Xem thông tin cluster ở context đã chọn.
kubectl cluster-info

# Liệt kê namespace và node để xác nhận môi trường thực.
kubectl get namespaces
kubectl get nodes -o wide
~~~

Kết quả `kubectl config current-context` là **giá trị local** trong kubeconfig; nó không chứng minh API server đang truy cập được. Lệnh `kubectl cluster-info` và `get nodes` mới thử kết nối và còn phụ thuộc quyền.

Trong ví dụ toàn bài, giả sử bạn có context **`lab-k8s`**, namespace **`demo`** và workload **`orders`**. Đây là **tên minh họa**, cần thay bằng giá trị thực tế của cluster bạn được phép quan sát. Để tránh phụ thuộc context mặc định:

~~~bash
kubectl --context lab-k8s get namespaces
kubectl --context lab-k8s -n demo get pods
kubectl --context lab-k8s -n demo get deployments
~~~

Các ví dụ tiếp theo có thể bỏ `--context` để ngắn gọn khi context đã được xác minh. Trong công việc thật, nên nhất quán chỉ rõ context ở script hoặc terminal dành riêng cho cluster.

### 2.3. Namespace, all-namespaces và cluster-scoped

| Cách gọi | Phạm vi |
| --- | --- |
| `kubectl get pods` | Pod trong namespace mặc định của context |
| `kubectl -n demo get pods` | Pod trong namespace `demo` |
| `kubectl get pods -A` | Pod trong **tất cả namespace** mà danh tính được phép liệt kê |
| `kubectl get nodes` | Node là tài nguyên **cluster-scoped**; không thuộc namespace |
| `kubectl get namespaces` | Namespace là tài nguyên **cluster-scoped** |

`-A` hoặc `--all-namespaces` áp dụng cho loại tài nguyên có namespace. Với loại cluster-scoped, đừng suy luận rằng một namespace cụ thể sở hữu resource đó. Danh tính của bạn có thể được phép xem một namespace nhưng **không có quyền list toàn cluster**; việc `-A` bị từ chối là kết quả RBAC hợp lệ, không có nghĩa cluster trống.

### 2.4. Giới hạn quyền và bảo mật

Bốn lệnh chính nhằm **đọc/khám phá**, nhưng dữ liệu trả về có thể chứa endpoint nội bộ, biến môi trường, image registry, nhãn hoặc chi tiết workload. Đặc biệt, `kubectl get secret -o yaml` có thể hiển thị trường `data` dạng base64, **không phải mã hóa bảo mật**.

Không đưa credential, kubeconfig đầy đủ, Secret hay output nhạy cảm lên ticket công khai. Nếu cần kiểm tra quyền thay vì liên tục thử một lệnh thất bại:

~~~bash
kubectl auth can-i list pods --namespace demo
kubectl auth can-i get deployments.apps --namespace demo
kubectl auth can-i list pods --all-namespaces
~~~

`api-resources` cho biết API server **có loại tài nguyên đó**, không khẳng định user **được quyền đọc đối tượng đó**. `kubectl auth can-i` giúp kiểm tra quyền hiệu lực trong ngữ cảnh xác thực hiện tại.

## 3. `kubectl get`: câu trả lời "đang có gì?"

### 3.1. Cú pháp và cách nhận diện đối tượng

Các mẫu cơ bản:

~~~bash
kubectl get pods
kubectl get pod orders-api-abc -n demo
kubectl get deployments -n demo
kubectl get services -n demo
kubectl get nodes
~~~

Trong `kubectl get pod orders-api-abc -n demo`:

- `pod` là **loại tài nguyên** (resource type), có thể dùng `pods`.
- `orders-api-abc` là **tên đối tượng hiện có**.
- `-n demo` là namespace nơi đối tượng tồn tại.
- Lệnh chỉ có ý nghĩa khi bạn có quyền đọc và đối tượng tồn tại trong đúng cluster/namespace.

Nhiều resource có **short names**:

~~~bash
kubectl get po -n demo
kubectl get deploy -n demo
kubectl get svc -n demo
kubectl get ns
kubectl get no
~~~

Tên viết tắt được cung cấp bởi API discovery. Khi chưa chắc tên nào hợp lệ, dùng `kubectl api-resources` thay vì đoán; với custom resources, short names có thể do người tạo CRD cấu hình.

### 3.2. Đọc bảng tóm tắt của Pod

Ví dụ **đầu ra minh họa**, các giá trị sẽ khác trên cluster của bạn:

~~~text
NAME                         READY   STATUS             RESTARTS   AGE
orders-api-6c9dfcf8c-2cx7m  1/1     Running            0          14m
orders-api-6c9dfcf8c-nv8qk  0/1     CrashLoopBackOff   5          12m
orders-api-6c9dfcf8c-wzr8d  0/1     Pending            0          1m
~~~

| Cột | Đọc thế nào? |
| --- | --- |
| `NAME` | Tên Pod; khi Deployment thay Pod, tên này thường đổi |
| `READY` | Số container được đánh dấu Ready / số container được xét trong hiển thị thông thường |
| `STATUS` | Trạng thái **trình bày bởi kubectl**; có thể hiện lý do chờ container như `CrashLoopBackOff` |
| `RESTARTS` | Số lần container khởi động lại được thống kê; không có nghĩa Pod đã bị tạo lại |
| `AGE` | Thời gian kể từ khi đối tượng được tạo, không phải thời gian ứng dụng xử lý request |

**Cảnh báo:** Cột `STATUS` không hoàn toàn đồng nhất với `status.phase` của Pod trong API. Ví dụ `CrashLoopBackOff` là một lý do hiển thị liên quan đến container, **không phải** Pod phase chính thức. Một Pod `Running` cũng **chưa chắc Ready** hoặc phục vụ request thành công.

Muốn biết node và Pod IP:

~~~bash
kubectl get pods -n demo -o wide
~~~

`-o wide` bổ sung các cột hữu ích tùy resource type, thường có `IP`, `NODE` và thông tin khác. Đây vẫn là **bảng rút gọn**, không phải mọi trường trong API.

### 3.3. Lấy nhiều loại resource cùng lúc

~~~bash
# Xem các loại workload và Service thông dụng trong namespace.
kubectl -n demo get deployments,replicasets,pods,services

# Có thể dùng viết tắt, nhưng toàn bộ đối tượng vẫn thuộc đúng namespace.
kubectl -n demo get deploy,rs,po,svc -o wide

# Xem workload dạng StatefulSet, Job, CronJob nếu có.
kubectl -n demo get statefulsets,jobs,cronjobs
~~~

**Đừng coi `kubectl get all` là kiểm kê đầy đủ.** `all` chỉ bao gồm một nhóm resource phổ biến; có thể bỏ sót Secret, ConfigMap, PVC, NetworkPolicy, CRD và nhiều loại khác. Muốn kiểm kê theo mục tiêu, chọn cụ thể các loại cần đọc.

### 3.4. Lọc bằng nhãn: `-l` / `--selector`

**Label** là metadata dạng key–value để nhóm tài nguyên. Ví dụ Pod có `app=orders` và `tier=backend`.

~~~bash
# Chỉ xem Pod mang label app=orders.
kubectl -n demo get pods -l app=orders

# Hai yêu cầu cùng lúc: app=orders AND tier=backend.
kubectl -n demo get pods -l app=orders,tier=backend

# Chọn nhiều giá trị.
kubectl -n demo get pods -l 'environment in (dev,test)'

# Quan sát label hiện có.
kubectl -n demo get pods --show-labels
~~~

Với selector set-based, cách đặt dấu nháy có thể phụ thuộc shell; dấu nháy đơn thường hoạt động trong Bash và PowerShell khi truyền trực tiếp cho `kubectl`. Dấu nháy không làm thay đổi logic selector.

**Phân biệt:** selector của **Service** hoặc **Deployment** được khai báo trong `spec` để controller chọn tài nguyên; selector trong lệnh `kubectl get -l` là **bộ lọc cho kết quả của chính lệnh đọc**. Cả hai sử dụng nhãn nhưng có vai trò khác nhau.

### 3.5. Lọc bằng field selector

Khác label selector, **field selector** lọc theo một số trường API được server hỗ trợ; **không phải trường nào cũng lọc được**.

~~~bash
# Pod đã có trạng thái phase Pending.
kubectl -n demo get pods --field-selector=status.phase=Pending

# Pod trên một node xác định.
kubectl -n demo get pods --field-selector=spec.nodeName=node-a

# Tìm object theo tên chính xác qua field selector.
kubectl -n demo get pods --field-selector=metadata.name=orders-api-abc
~~~

Nếu field selector không được loại tài nguyên hỗ trợ, API server thường trả lỗi `field label not supported` hoặc thông báo tương đương. Với truy vấn phức tạp, bạn có thể lấy JSON rồi phân tích bằng công cụ riêng theo quy trình được phép, nhưng tránh tự tin rằng mọi trường trong YAML đều có thể dùng làm server-side field selector.

### 3.6. Đọc dạng YAML/JSON: thông tin đầy đủ của đối tượng

~~~bash
# Lấy YAML đầy đủ của một Deployment.
kubectl -n demo get deployment orders -o yaml

# Lấy JSON của cùng đối tượng.
kubectl -n demo get deployment orders -o json

# Xem Service và nhãn Selector trong YAML.
kubectl -n demo get service orders -o yaml

# Kiểm tra các thành phần Pod: spec, status, metadata.
kubectl -n demo get pod orders-api-abc -o yaml
~~~

Trong output thường có:

- **`apiVersion` / `kind`:** nhóm, phiên bản API và loại đối tượng.
- **`metadata`:** tên, namespace, labels, annotations, UID, thời điểm tạo, `ownerReferences`.
- **`spec`:** cấu hình khai báo mong muốn, ví dụ số replica, container image, resource requests, selector.
- **`status`:** trạng thái hệ thống quan sát được, do controller/kubelet cập nhật.

Ví dụ ý nghĩa khi xem Deployment:

~~~yaml
# Trích đoạn MINH HỌA từ một Deployment, không phải toàn bộ manifest.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: demo
spec:
  replicas: 3
status:
  replicas: 3
  readyReplicas: 2
  availableReplicas: 2
~~~

Ở đây `spec.replicas: 3` là **mong muốn**, `status.readyReplicas: 2` là **quan sát**. Chênh lệch không đồng nghĩa controller hỏng: có thể Pod chưa Ready, gặp lỗi image, không đủ tài nguyên hoặc đang rollout. Dùng `describe` và Pod/Events để tìm nguyên nhân.

**Cẩn trọng với output:** YAML/JSON từ API có thể chứa dữ liệu nội bộ, một số `annotations` nhạy cảm hoặc trạng thái deployment. Chỉ trích xuất trường cần thiết khi chia sẻ chẩn đoán; không chia sẻ `kubectl get secret ... -o yaml` trên kênh không phù hợp.

### 3.7. Tùy biến các cột để đối chiếu nhiều Pod

`-o custom-columns` hữu ích khi cần xem các trường cố định trong một bảng:

~~~bash
kubectl -n demo get pods -o custom-columns=NAME:.metadata.name,NODE:.spec.nodeName,PHASE:.status.phase,PODIP:.status.podIP
~~~

Ví dụ:

~~~text
NAME                         NODE     PHASE     PODIP
orders-api-6c9dfcf8c-2cx7m  node-a   Running   10.244.1.15
orders-api-6c9dfcf8c-wzr8d  <none>   Pending   <none>
~~~

Giá trị `<none>` trong cột NODE có thể cho thấy Pod chưa được scheduler gán node. Khi đó ưu tiên `kubectl describe pod` để xem Events của scheduler thay vì kiểm tra network Service.

Nếu cần format cho script, `-o json` thường phù hợp hơn việc parse cột text vì cột người dùng có thể thay đổi theo phiên bản và loại resource. `-o jsonpath=...` cũng hữu ích, nhưng dấu nháy và escape có thể khác giữa Bash, PowerShell và các shell khác. Khi viết automation, hãy thử trực tiếp ở shell mục tiêu.

### 3.8. Sắp xếp, xem sự kiện và theo dõi thay đổi

~~~bash
# Sắp xếp Pod theo thời điểm tạo (thuộc tính API).
kubectl -n demo get pods --sort-by=.metadata.creationTimestamp

# Liệt kê Events, hỗ trợ điều tra gần thời điểm lỗi.
kubectl -n demo get events --sort-by=.metadata.creationTimestamp

# Theo dõi Pod khi rollout hoặc thay đổi readiness; Ctrl+C để dừng.
kubectl -n demo get pods -w
~~~

`-w` hoặc `--watch` hiển thị diễn biến từ API watch, thích hợp để quan sát Pod mới được tạo, status thay đổi hoặc Pod bị xóa. Nó **không** thay thế hệ thống metrics/logs và có thể bị ngắt theo timeout, mạng hay phiên xác thực.

Events có thời gian lưu giữ hữu hạn và có thể gộp nhiều lần lặp thành một record. Không thấy Events cũ **không** chứng minh chưa từng có lỗi; ở môi trường production còn cần logging/monitoring tập trung.

## 4. `kubectl describe`: đọc triệu chứng và nguyên nhân theo ngữ cảnh

Khi `get` cho thấy một đối tượng có vấn đề, `describe` hiển thị dạng **dễ đọc cho người**: trường quan trọng, điều kiện, mối liên hệ với tài nguyên khác và các Events gắn với đối tượng.

### 4.1. Cú pháp

~~~bash
kubectl -n demo describe pod orders-api-abc
kubectl -n demo describe deployment orders
kubectl -n demo describe service orders
kubectl describe node node-a
kubectl -n demo describe pvc orders-data
~~~

Lệnh `describe` thường trình bày **đúng loại thông tin quan trọng của resource**. Nó không phải dump YAML nguyên vẹn và không bảo đảm cùng định dạng đầu ra giữa các phiên bản kubectl.

### 4.2. Đọc `describe pod` theo nhóm thông tin

Một Pod đang Pending hoặc container bị lỗi thường có những vùng sau (tên, giá trị minh họa):

~~~text
Name:             orders-api-abc
Namespace:        demo
Node:             <none>
Status:           Pending
Containers:
  orders-api:
    Image:        registry.example.org/orders:v2
    Port:         8080/TCP
    Requests:
      cpu:        500m
      memory:     512Mi
Conditions:
  PodScheduled:   False
Events:
  Type     Reason            Message
  Warning  FailedScheduling  0/2 nodes are available:
                              2 Insufficient memory.
~~~

**Đây là output minh họa, không phải kết quả thực thi trên cluster.** Cách đọc:

- `Node: <none>` và `PodScheduled: False` cho thấy chưa được gán node.
- `Requests` mô tả **tài nguyên scheduler xét khi xếp Pod**.
- `FailedScheduling: Insufficient memory` chỉ ra nguyên nhân phù hợp ở lớp scheduling/capacity.
- Chưa có bằng chứng để kết luận image lỗi hoặc Service routing lỗi, vì Pod chưa đến bước đó.

Khi Pod đã được gán node nhưng không chạy, các Events khác có thể xuất hiện:

| Event/triệu chứng | Lớp cần kiểm tra |
| --- | --- |
| `FailedScheduling` | Requests CPU/RAM, taints/tolerations, nodeSelector, affinity, topology, quota |
| `FailedMount` / `FailedAttachVolume` | PVC/PV, CSI, zone/topology của volume và quyền truy cập |
| `FailedPull` / `ErrImagePull` / `ImagePullBackOff` | Registry, tên image, tag/digest, imagePullSecrets, đường mạng node |
| `BackOff` / `CrashLoopBackOff` | Lệnh chạy, exit code, config/env, liveness/startup, thiếu tài nguyên |
| `Unhealthy` từ probe | App không đáp ứng probe; xem port/path, thời gian startup, dependencies |

Event reason và message cụ thể do thành phần phát ra, có thể khác theo version và plugin. Sử dụng message **như bằng chứng ban đầu**, sau đó đối chiếu thêm logs, trạng thái container hoặc node nếu cần.

### 4.3. `describe deployment` giúp đọc vòng reconcile

~~~bash
kubectl -n demo get deployment orders
kubectl -n demo describe deployment orders
kubectl -n demo get replicasets
kubectl -n demo get pods -l app=orders
~~~

Trong mô tả Deployment, chú ý:

- **Desired / updated / available replicas**: trạng thái mong muốn và số Pod đủ điều kiện.
- **Strategy**: ví dụ RollingUpdate, các tham số surge/unavailable.
- **Pod template**: image, env, probes, requests/limits.
- **Conditions**: `Available`, `Progressing` và lý do khi rollout không đạt.
- **Old/New ReplicaSets** và Events: tình hình rollout, tạo Pod và scale.

Nếu Deployment nói `3 desired / 2 available`, cần tìm **Pod chưa Ready** và đọc `describe pod`. Deployment chỉ quản lý bản sao; lý do cuối cùng có thể nằm trong container, scheduler, volume hoặc ứng dụng.

### 4.4. `describe service` và `describe node`

Với Service:

~~~bash
kubectl -n demo get service orders -o wide
kubectl -n demo describe service orders
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders
~~~

`describe service` giúp bạn đối chiếu selector, Service port/targetPort, ClusterIP và endpoints được hiển thị. Nếu Service không có backend, hãy so label/selector và xem Pod Ready/EndpointSlice; **không vội kết luận kube-proxy hỏng**.

Với Node:

~~~bash
kubectl get nodes -o wide
kubectl describe node node-a
~~~

Các vùng đáng chú ý: **Conditions** (`Ready`, áp lực memory/disk/PID), **Capacity/Allocatable**, số lượng Pod và tài nguyên được phân bổ, taints, labels cùng Events. `Allocatable` là tài nguyên Kubernetes có thể phân bổ cho Pod theo mô hình scheduler, không phải số bộ nhớ ứng dụng luôn còn trống theo thời gian thực.

### 4.5. Hạn chế của `describe`

`describe` thuận tiện cho người đọc nhưng không nên dùng làm nguồn duy nhất cho báo cáo tự động:

1. Định dạng text không phải API có cấu trúc ổn định.
2. Events có thể bị loại bỏ sau thời gian lưu giữ hoặc gộp sự kiện lặp lại.
3. Một số điều kiện lỗi chỉ nhìn rõ trong **container logs**, metric, logs controller hoặc hệ thống cloud.
4. `describe` phản ánh **thời điểm truy vấn**, không bảo đảm giữ nguyên khi lệnh tiếp theo chạy.

Nếu cần lấy trường chính xác, dùng `kubectl get RESOURCE NAME -o json`. Nếu cần giải thích lý do lỗi, kết hợp `describe`, `get events` và công cụ quan sát chuyên sâu.

## 5. `kubectl explain`: tra schema trước khi đọc hoặc viết YAML

`kubectl explain` giải thích **các trường được API resource hỗ trợ** dựa trên thông tin schema/OpenAPI mà kubectl lấy từ API server và khả năng discovery của client. Nó phù hợp khi bạn gặp trường lạ như `spec.selector`, `spec.template`, `resources.requests`, `readinessProbe` hoặc muốn biết cấu trúc của đối tượng.

### 5.1. Từ Kind xuống trường cụ thể

~~~bash
# Khái quát Deployment và các trường cấp cao.
kubectl explain deployment

# Mô tả phần spec.
kubectl explain deployment.spec

# Tra trường replicas.
kubectl explain deployment.spec.replicas

# Tra đường dẫn tới container trong Pod template.
kubectl explain deployment.spec.template.spec.containers

# Tra trường resources của container.
kubectl explain deployment.spec.template.spec.containers.resources
~~~

Đường dẫn có dạng `KIND.field.nestedField`. Với cấu trúc mảng như `containers[]`, lệnh `explain` mô tả **schema của phần tử**, không yêu cầu chỉ số container cụ thể như `containers[0]`. Khi cần xem toàn bộ nhánh:

~~~bash
kubectl explain deployment.spec.template.spec.containers --recursive
~~~

`--recursive` có thể trả output rất dài. Trong học tập, nên bắt đầu từ field cụ thể rồi mở rộng khi cần.

### 5.2. Từ một manifest Deployment đến cấu trúc API

Xét YAML minh họa:

~~~yaml
# Trích đoạn mẫu để đọc cấu trúc; không cần apply.
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: api
          image: example.org/orders:v2
          ports:
            - containerPort: 8080
          resources:
            requests:
              cpu: 100m
              memory: 128Mi
~~~

Bạn có thể tra từng lớp:

| Trường trong YAML | Câu hỏi | Lệnh khám phá |
| --- | --- | --- |
| `spec.replicas` | Muốn có bao nhiêu Pod? | `kubectl explain deployment.spec.replicas` |
| `spec.selector` | Deployment nhận diện Pod nào? | `kubectl explain deployment.spec.selector` |
| `spec.template` | Mẫu Pod nằm ở đâu? | `kubectl explain deployment.spec.template` |
| `spec.template.spec.containers` | Khai báo image và container thế nào? | `kubectl explain deployment.spec.template.spec.containers` |
| `spec.template.spec.containers.resources.requests` | Cấu hình CPU/RAM yêu cầu ra sao? | `kubectl explain deployment.spec.template.spec.containers.resources.requests` |

Ở đây, schema giải thích **trường nào tồn tại và ý nghĩa của nó**, còn `kubectl get deployment orders -o yaml` cho biết **giá trị hiện tại của đối tượng orders**. Hai lệnh bổ sung cho nhau.

### 5.3. Xem schema cho Service, Pod, PVC và RBAC

~~~bash
kubectl explain service.spec
kubectl explain service.spec.selector
kubectl explain service.spec.ports
kubectl explain pod.spec
kubectl explain pod.spec.containers
kubectl explain persistentvolumeclaim.spec
kubectl explain role.rules
~~~

Ví dụ, nếu Service báo lỗi khi cấu hình `targetPort`, hãy xem `kubectl explain service.spec.ports` và đối chiếu manifest. Nếu Pod chưa xếp được node, xem `pod.spec.nodeSelector` và những trường liên quan scheduling. Nếu cần lưu trạng thái database, xem `persistentvolumeclaim.spec` trước khi tạo PVC.

### 5.4. API group/version và `--api-version`

Một Kind có thể xuất hiện ở group/version khác nhau. Deployment thông thường dùng `apps/v1`; Pod và Service thuộc core API `v1`. Để yêu cầu giải thích theo phiên bản cụ thể:

~~~bash
kubectl explain deployment --api-version=apps/v1
kubectl explain deployment.spec.template --api-version=apps/v1
kubectl explain service.spec --api-version=v1
~~~

Sự hỗ trợ cho schema và version phụ thuộc API server và phiên bản kubectl. Nếu một option/field không xuất hiện, kiểm tra phiên bản API thật sự bằng `api-resources` và tài liệu tương thích; **không tự đoán** rằng mọi cluster đều có cùng tập field.

### 5.5. `explain` không thể thay thế quan sát runtime

| Điều `explain` trả lời | Điều `explain` không trả lời |
| --- | --- |
| `spec.replicas` là field gì? | Deployment hiện tại có bao nhiêu Pod Ready? |
| `readinessProbe` gồm những trường nào? | HTTP endpoint hiện có trả 200 hay không? |
| `resources.requests` nhận giá trị ra sao? | Node hiện tại có đủ tài nguyên để schedule không? |
| `service.spec.selector` dùng để làm gì? | Service hiện có endpoint Ready nào? |
| CRD có schema được phục vụ cho explain không? | Custom controller đã reconcile thành công chưa? |

Tài liệu schema còn có thể chưa phản ánh đầy đủ **quy tắc validation động**, admission policies, constraint do webhook, hành vi mặc định của controller hoặc cấu hình CNI/CSI. Vì vậy, "field hợp lệ" chưa có nghĩa workload sẽ chạy đúng.

## 6. `kubectl api-resources`: bản đồ loại tài nguyên của chính cluster

Kubernetes API có nhiều nhóm tài nguyên, không chỉ Pod/Deployment/Service. Cluster có thể cài thêm Gateway API, cert-manager, metrics API hoặc CustomResourceDefinition (CRD). `kubectl api-resources` dùng **discovery** để liệt kê resource type được API server công bố.

### 6.1. Các cách gọi cơ bản

~~~bash
# Liệt kê các resource API mà cluster công bố.
kubectl api-resources

# Hiển thị nhiều cột hơn, thường gồm verbs.
kubectl api-resources -o wide

# Chỉ xem nhóm API apps (ví dụ Deployment, DaemonSet, StatefulSet).
kubectl api-resources --api-group=apps

# Những loại có namespace.
kubectl api-resources --namespaced=true

# Những loại có phạm vi toàn cluster.
kubectl api-resources --namespaced=false

# Những loại hỗ trợ các verb được chỉ định.
kubectl api-resources --verbs=get,list
~~~

**Lưu ý:** danh sách được **API discovery** công bố; user chưa chắc có quyền dùng mọi verb đối với mọi object. Hỗ trợ API và quyền RBAC là hai lớp khác nhau.

### 6.2. Cách đọc các cột

Ví dụ **minh họa**:

~~~text
NAME          SHORTNAMES   APIVERSION   NAMESPACED   KIND
pods          po           v1           true         Pod
services      svc          v1           true         Service
nodes         no           v1           false        Node
deployments   deploy       apps/v1      true         Deployment
statefulsets  sts          apps/v1      true         StatefulSet
namespaces    ns           v1           false        Namespace
~~~

| Cột | Ý nghĩa và cách sử dụng |
| --- | --- |
| `NAME` | Tên resource dạng số nhiều dùng trong API và thường dùng với `kubectl get` |
| `SHORTNAMES` | Bí danh CLI như `po`, `deploy`, `svc`; không phải loại tài nguyên mới |
| `APIVERSION` | Core `v1` hoặc nhóm/phiên bản như `apps/v1`, `batch/v1` |
| `NAMESPACED` | `true` là resource thuộc namespace; `false` là resource cấp cluster |
| `KIND` | Tên Kind trong manifest như `Pod`, `Deployment` |
| `VERBS` (với `-o wide`) | Các thao tác API mà resource hỗ trợ, **không phải** danh sách quyền RBAC của user |

### 6.3. API group khác nhau và tên trùng

Kubernetes có thể phục vụ tài nguyên cùng tên quen thuộc ở nhiều nhóm API, chẳng hạn `events` trong core API và `events.events.k8s.io` trong nhóm Events. Khi cần chỉ rõ:

~~~bash
# Yêu cầu Deployment từ nhóm apps.
kubectl get deployments.apps -A

# Yêu cầu Events từ nhóm events.k8s.io.
kubectl -n demo get events.events.k8s.io
~~~

Biểu thức `RESOURCE.GROUP` giúp giảm nhầm lẫn khi tên resource có nhiều group, nhất là khi cài thêm CRD. API `apiVersion` trong manifest là **nhóm/phiên bản**, ví dụ `apps/v1`; `deployments.apps` là cách tham chiếu **resource và API group** trong lệnh CLI.

Để xem tất cả phiên bản API được công bố, có lệnh bổ trợ:

~~~bash
kubectl api-versions
~~~

`api-versions` trả về danh sách group/version, còn `api-resources` cho biết **resource types** thuộc các group/version đó.

### 6.4. Custom Resource và CRD

Cluster có thể cài CRD do một operator hay extension định nghĩa. Ví dụ minh họa một CRD `widgets.example.org` có thể tạo loại resource `widgets` với Kind `Widget`.

Quy trình khám phá:

1. Chạy `kubectl api-resources` để xem loại resource có thực sự tồn tại.
2. Kiểm tra **APIVERSION**, **KIND**, **NAMESPACED** và tên chính xác.
3. Nếu có quyền, dùng `kubectl get RESOURCE -n NAMESPACE` hoặc `-A` theo phạm vi tương ứng.
4. Dùng `kubectl explain RESOURCE` khi CRD công bố schema hỗ trợ cho OpenAPI/explain.
5. Dùng `kubectl describe RESOURCE NAME` nếu kubectl hoặc extension hỗ trợ hiển thị ngữ cảnh; nếu không, `get -o yaml/json` là nguồn quan sát chắc chắn hơn.

**Không coi tên `widgets.example.org` là loại resource sẵn có:** đó chỉ là ví dụ về cách đặt tên. CRD chỉ xuất hiện sau khi được cài trên đúng cluster và được API discovery công bố.

### 6.5. Tại sao `api-resources` có ích khi gặp lỗi "unknown resource"?

Nếu chạy một lệnh như `kubectl get gateways` và nhận báo lỗi loại tài nguyên không tồn tại, nguyên nhân có thể là:

- API group/CRD chưa cài hoặc không được phục vụ ở version tương ứng.
- Resource thực có tên khác hoặc viết tắt khác.
- API server/aggregated API chưa sẵn sàng nên discovery lỗi.
- Kubeconfig/context đang trỏ nhầm cluster.
- Dữ liệu discovery cache hoặc phiên bản client/server không phù hợp trong một số trường hợp.

`kubectl api-resources` giúp xác minh **API có công bố loại đó không** trước khi điều tra object cụ thể. Nếu resource đã tồn tại nhưng user bị `Forbidden`, đó thường là **vấn đề RBAC**, không phải "API không hỗ trợ".

## 7. Phối hợp bốn lệnh theo một quy trình khám phá

Hãy dùng chuỗi **loại tài nguyên → cấu trúc → đối tượng → nguyên nhân** để tránh chạy lệnh ngẫu nhiên.

~~~mermaid
flowchart TD
    A["Mục tiêu: hiểu hoặc chẩn đoán workload"] --> B{"Biết resource type/nhóm API chưa?"}
    B -->|Chưa| C["kubectl api-resources"]
    B -->|Rồi| D{"Biết field YAML/ý nghĩa chưa?"}
    C --> D
    D -->|Chưa| E["kubectl explain KIND.field"]
    D -->|Rồi| F["kubectl get loại/tên -n namespace"]
    E --> F
    F --> G{"Đã rõ trạng thái và nguyên nhân?"}
    G -->|Có| H["Ghi nhận bằng chứng và kết luận"]
    G -->|Chưa| I["kubectl describe + Events"]
    I --> J["Nếu cần: logs, metrics, CNI/CSI, controller"]
    J --> H
~~~

### Tình huống 1 — Deployment có ba replica nhưng chỉ hai Pod Ready

**Bối cảnh:** Ứng dụng `orders` trong namespace `demo` mới rollout. Client phản ánh lỗi gián đoạn, dashboard cho thấy tỷ lệ Ready thấp.

**Bước 1: xác định đúng context/namespace và tài nguyên.**

~~~bash
kubectl config current-context
kubectl -n demo get deployments.apps orders
kubectl -n demo get pods -l app=orders -o wide
~~~

Ở đây, `kubectl get deployment` cho biết tổng quan replicas và `kubectl get pods` giúp tìm Pod NotReady, Pending hoặc restart lặp.

**Bước 2: xem cấu trúc/giá trị mong muốn.**

~~~bash
kubectl explain deployment.spec.replicas
kubectl -n demo get deployment orders -o yaml
kubectl -n demo describe deployment orders
~~~

Đối chiếu `spec.replicas` với `status.readyReplicas`, image, readiness probe và rollout strategy. Nếu Pod mới chưa lên:

~~~bash
kubectl -n demo get pods -l app=orders -o wide
kubectl -n demo describe pod TEN_POD_CAN_KIEM_TRA
kubectl -n demo get events --sort-by=.metadata.creationTimestamp
~~~

Tên `TEN_POD_CAN_KIEM_TRA` phải được thay bằng **tên Pod thật lấy từ `get pods`**. Ví dụ:

- `FailedScheduling`: xem node capacity, taints, requests.
- `ImagePullBackOff`: xem registry/image tag/credential.
- Probe `Unhealthy`: xem app startup, path, port và dependencies.

Kết quả là bạn điều tra đúng lớp trước khi quyết định thay đổi `spec`. Bốn lệnh này chủ yếu **đọc trạng thái** và không tự sửa lỗi.

### Tình huống 2 — Service tồn tại nhưng không có endpoint phục vụ

**Bối cảnh:** Service `orders` được khai báo, DNS phân giải được, nhưng request từ client không thành công.

~~~bash
# Xem Service và Pod backend.
kubectl -n demo get svc orders -o wide
kubectl -n demo describe svc orders
kubectl -n demo get pods --show-labels

# Xem các EndpointSlice thuộc Service orders.
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=orders -o yaml
~~~

So `spec.selector` của Service với **labels thực** trên Pod và đối chiếu readiness, targetPort. Bạn có thể tra trường liên quan:

~~~bash
kubectl explain service.spec.selector
kubectl explain service.spec.ports
kubectl explain pod.spec.containers
~~~

Nếu không biết cluster dùng EndpointSlice hay tài nguyên nào, dùng `kubectl api-resources` trước. Không có endpoint có thể do selector không khớp hoặc Pod chưa Ready, nên **không kết luận ngay kube-proxy/CNI lỗi**.

### Tình huống 3 — Pod Pending do scheduling

**Bối cảnh:** Pod mới tạo không có node.

~~~bash
kubectl -n demo get pods --field-selector=status.phase=Pending -o wide
kubectl -n demo describe pod TEN_POD_PENDING
kubectl get nodes -o wide
kubectl describe node TEN_NODE
~~~

Thay các tên ví dụ bằng tên từ output thực. Nếu Pod chưa được gán bất kỳ node nào, chưa cần chạy `describe node TEN_NODE` cho một node cụ thể trừ khi scheduler/Events gợi ý; trước tiên xem tất cả node và lý do `FailedScheduling`. Sau đó có thể dùng:

~~~bash
kubectl explain pod.spec.nodeSelector
kubectl explain pod.spec.affinity
kubectl explain pod.spec.tolerations
kubectl explain pod.spec.containers.resources
~~~

Kiểm tra requests/limits, node selector, affinity, taints/tolerations và quota. Nếu do hết CPU/RAM, việc xóa Service thường không giải quyết được.

### Tình huống 4 — Cluster có CRD của một operator

**Bối cảnh:** Người vận hành nói cần kiểm tra tài nguyên do operator tạo, nhưng bạn chưa biết Kind.

~~~bash
kubectl api-resources -o wide
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

Tìm API group tương ứng theo tên/nhóm mà người vận hành cung cấp. Sau đó dùng đúng resource type và namespace; ví dụ cú pháp tổng quát:

~~~text
kubectl get RESOURCE.GROUP -n NAMESPACE
kubectl get RESOURCE.GROUP OBJECT_NAME -n NAMESPACE -o yaml
kubectl explain KIND_OR_RESOURCE
kubectl describe RESOURCE.GROUP OBJECT_NAME -n NAMESPACE
~~~

Đây là **mẫu cú pháp**, không phải tên tài nguyên được giả định đang tồn tại. Một số CRD có schema chưa đầy đủ hoặc phiên bản explain không tương thích; khi đó xem chính object YAML/JSON và tài liệu của operator.

## 8. Tập lệnh quan sát an toàn cho một cluster mới

Giả sử bạn vừa được cấp quyền **read-only** với cluster lab. Một chuỗi khám phá hợp lý:

~~~bash
# 1. Xác định nơi kubectl đang trỏ tới.
kubectl config get-contexts
kubectl config current-context
kubectl cluster-info

# 2. Xem phạm vi cụm.
kubectl get namespaces
kubectl get nodes -o wide

# 3. Xem API server hỗ trợ tài nguyên nào.
kubectl api-resources
kubectl api-resources --api-group=apps

# 4. Kiểm tra workload trong namespace được cấp quyền.
kubectl -n demo get deployments,replicasets,pods,services -o wide
kubectl -n demo get statefulsets,jobs,cronjobs
kubectl -n demo get pvc

# 5. Quan sát nguyên nhân nếu trạng thái không như mong đợi.
kubectl -n demo get events --sort-by=.metadata.creationTimestamp

# 6. Tra schema nếu không hiểu một trường trong cấu hình.
kubectl explain deployment.spec.template.spec
kubectl explain service.spec
~~~

Nếu có lỗi `Forbidden` tại bước nào, hãy dừng ở phạm vi được cấp và dùng `kubectl auth can-i` để xác minh quyền. Không cần tìm cách vượt RBAC để hoàn thành bài khám phá. Nếu chưa có namespace `demo`, thay bằng namespace được cung cấp; các lệnh `get` bên trên không tạo ra namespace hoặc tài nguyên mới.

### 8.1. Một bản ghi quan sát hữu ích

Để báo cáo sự cố rõ ràng, ghi theo cấu trúc:

| Thông tin | Ví dụ minh họa |
| --- | --- |
| Cluster/context | `lab-k8s`; xác nhận endpoint cluster |
| Namespace | `demo` |
| Workload | `deployment/orders` |
| Mong muốn | `spec.replicas=3` |
| Quan sát | `readyReplicas=2`, một Pod `Pending` |
| Bằng chứng gần nhất | `FailedScheduling: Insufficient memory` trong Events |
| Đã đối chiếu | Node allocatable, container requests và taints |
| Hướng xử lý đề xuất | Điều chỉnh capacity hoặc yêu cầu tài nguyên sau khi phân tích tác động |

Báo cáo như vậy tách **triệu chứng**, **bằng chứng** và **đề xuất**. Không cần dán toàn bộ YAML có credential hoặc thông tin hệ thống vào kênh chia sẻ.

## 9. So sánh bốn lệnh và các lỗi người mới thường gặp

### 9.1. Chọn lệnh theo mục tiêu

| Mục tiêu | Lệnh nhanh | Vì sao? |
| --- | --- | --- |
| Xem Pods trong namespace | `kubectl -n demo get pods` | Danh sách và trạng thái cơ bản |
| Xem Pod chạy trên node nào | `kubectl -n demo get pods -o wide` | Cột IP/NODE |
| Xem label để đối chiếu selector | `kubectl -n demo get pods --show-labels` | Nhãn thực trên Pod |
| Xem field thực tế của Deployment | `kubectl -n demo get deploy orders -o yaml` | Spec/status và metadata |
| Biết vì sao Pod không chạy | `kubectl -n demo describe pod POD_NAME` | Events, conditions, resources |
| Xem lý do rollout có vấn đề | `kubectl -n demo describe deploy orders` | ReplicaSets, conditions, events |
| Hiểu `targetPort` | `kubectl explain service.spec.ports` | Schema/ý nghĩa field |
| Biết cluster có `statefulsets` không | `kubectl api-resources --api-group=apps` | API discovery |
| Liệt kê loại resource toàn cluster | `kubectl api-resources --namespaced=false` | Phạm vi cluster-scoped |
| Xác minh quyền đọc Pod | `kubectl auth can-i list pods -n demo` | Kiểm tra RBAC |

### 9.2. Mười ngộ nhận cần tránh

**1. "`kubectl get all` trả về mọi tài nguyên trong cluster."** Sai. `all` là một nhóm chọn lọc, không bao gồm mọi API resource như PVC, Secret hay CRD. Dùng `api-resources` để khám phá và liệt kê loại cần thiết.

**2. "Không truyền `-n` nghĩa là nhìn tất cả namespace."** Sai. Thông thường bạn chỉ nhìn **namespace mặc định của context**. Dùng `-A` khi phù hợp và được cấp quyền.

**3. "`STATUS=Running` nghĩa là ứng dụng luôn phục vụ được."** Sai. Readiness và khả năng phục vụ thực tế có thể chưa đạt; kiểm tra `READY`, probes, Service endpoints và logs.

**4. "`CrashLoopBackOff` là Pod phase."** Sai. Đó thường là trạng thái chờ/retry liên quan đến container được kubectl trình bày; đọc thêm `containerStatuses` và Events.

**5. "`get -o wide` hiển thị toàn bộ nội dung API."** Sai. Muốn thông tin đầy đủ, dùng `-o yaml` hoặc `-o json`; nếu cần giải thích hãy dùng `describe`.

**6. "`describe` thay thế được JSON API cho automation."** Không nên. Đây là đầu ra hướng tới con người, không ổn định bằng JSON/YAML có cấu trúc.

**7. "`explain` cho biết một Pod đang lỗi gì."** Sai. Nó giải thích **schema**, không trả lời trạng thái runtime của một object cụ thể.

**8. "`api-resources` liệt kê resource nào thì tôi có quyền đọc tất cả."** Sai. Hỗ trợ API và RBAC độc lập. Dùng `auth can-i` nếu bị `Forbidden`.

**9. "Không có Events nghĩa là chưa từng có sự cố."** Sai. Events có thể hết hạn, bị gộp hoặc bị giới hạn; cần logs/metric/history nếu điều tra lịch sử.

**10. "Tên context giống tên cluster nên chắc chắn đúng môi trường."** Sai. Context là cấu hình client, có thể trỏ endpoint khác hoặc cũ. Xác nhận API server, namespace, danh tính và phạm vi cloud khi cần.

### 9.3. Những lỗi thường thấy trong CLI

| Thông báo hoặc biểu hiện | Nguyên nhân có thể | Bước kiểm tra |
| --- | --- | --- |
| `The connection to the server ... was refused` | API endpoint sai, cluster chưa chạy, mạng/VPN không tới được | `kubectl config current-context`, `cluster-info`, kết nối |
| `Unauthorized` / `You must be logged in` | Credential/token/chứng chỉ không hợp lệ hoặc hết hạn | Kiểm tra auth flow/kubeconfig theo quy trình cluster |
| `Forbidden` | RBAC không cho thao tác đã yêu cầu | `kubectl auth can-i ...`, namespace và role |
| `NotFound` | Object không tồn tại trong scope đã chọn, sai tên/namespace/group | `get` danh sách, context, namespace, `api-resources` |
| `the server doesn't have a resource type ...` | Gõ sai resource, thiếu CRD, API discovery lỗi | `api-resources`, group/version, trạng thái API extension |
| `No resources found` | Trong scope/selector đang hỏi không có đối tượng được trả về | Kiểm tra `-n`, `-A`, label selector, object name |
| `field label not supported` | Field selector không được server hỗ trợ cho resource | Bỏ field selector đó; dùng truy vấn JSON phía client nếu phù hợp |
| `explain` không thấy field kỳ vọng | Khác API version, schema/CRD thiếu field, phiên bản kubectl | `api-resources`, `--api-version`, schema tương ứng |
| `describe` có Events nhưng đã hết | Lỗi cũ bị TTL/aggregation loại khỏi API | Logs/metrics/monitoring hoặc tái hiện an toàn |

**Không tự ý tắt kiểm tra TLS, sửa kubeconfig từ nguồn không rõ hoặc nâng quyền RBAC** chỉ để một lệnh quan sát chạy được. Cần xác minh danh tính và môi trường đúng trước khi chẩn đoán tiếp.

## 10. Bài tập thực hành và tự kiểm tra

### Bài tập 1 — Không thấy Pod

Bạn chạy `kubectl get pods` và nhận `No resources found`, nhưng đồng nghiệp nói cluster có một workload `payments` trong namespace `staging`. Hãy chọn lệnh kiểm tra phù hợp.

**Gợi ý đáp án:**

~~~bash
kubectl config current-context
kubectl get namespaces
kubectl -n staging get pods
kubectl -n staging get deployments
~~~

Chưa thể kết luận cluster không có Pod vì lệnh đầu chỉ nhìn namespace mặc định. Nếu RBAC giới hạn quyền, `-A` có thể bị từ chối; truy cập đúng namespace đã được cấp.

### Bài tập 2 — Đọc sự khác biệt giữa `spec` và `status`

Deployment `orders` có `spec.replicas: 4` nhưng `status.readyReplicas: 2`. Bạn cần quan sát gì trước khi đề xuất tăng thêm replica?

**Gợi ý đáp án:** `kubectl get deployment orders -o yaml`, `kubectl describe deployment orders`, `kubectl get pods -l app=orders -o wide` và `kubectl describe pod` cho những Pod chưa Ready. Không nên tăng số replica khi lỗi thực chất là image pull, readiness, scheduling hoặc quota.

### Bài tập 3 — Hai đường dẫn schema

Bạn muốn biết trường nào quy định số lượng replica và trường nào khai báo image container trong Deployment. Hãy tra cứu bằng `explain`.

**Gợi ý đáp án:**

~~~bash
kubectl explain deployment.spec.replicas
kubectl explain deployment.spec.template.spec.containers
~~~

Đọc `spec.template` là **mẫu Pod** trong Deployment; image thuộc khai báo của từng container trong Pod template.

### Bài tập 4 — Phân biệt namespaced và cluster-scoped

Bạn không chắc `StorageClass` và `PersistentVolumeClaim` thuộc namespace hay toàn cluster. Dùng cách nào để tìm?

**Gợi ý đáp án:**

~~~bash
kubectl api-resources --namespaced=true
kubectl api-resources --namespaced=false
~~~

Đối chiếu cột `NAMESPACED`: PVC là namespaced, còn StorageClass là cluster-scoped. Có thể dùng `kubectl get pvc -A` và `kubectl get storageclasses` để quan sát khi có quyền.

### Bài tập 5 — Lọc Pod đang Pending

Bạn cần tìm tất cả Pod trong namespace `demo` có phase `Pending`. Sử dụng lệnh nào và điều gì cần làm tiếp?

**Gợi ý đáp án:**

~~~bash
kubectl -n demo get pods --field-selector=status.phase=Pending -o wide
kubectl -n demo describe pod TEN_POD_PENDING
~~~

Tra `PodScheduled` và Events. Nếu Pod đang chờ được gán node, xem scheduling/capacity trước; nếu đã gán node, kiểm tra sự kiện image/volume/khởi tạo container.

### Bài tập 6 — API có nhưng không được xem

`kubectl api-resources` hiển thị `deployments`, nhưng `kubectl get deployments -A` trả `Forbidden`. Có phải Kubernetes thiếu Deployment API?

**Gợi ý đáp án:** Không. API discovery chứng minh loại resource được phục vụ, còn `Forbidden` thể hiện khả năng RBAC từ chối thao tác list trên scope được hỏi. Kiểm tra quyền tại namespace đã cấp:

~~~bash
kubectl auth can-i list deployments.apps --namespace demo
kubectl -n demo get deployments.apps
~~~

### Bài tập 7 — Service không có endpoint

Service `catalog` vẫn có ClusterIP nhưng `describe service` không cho thấy endpoint phù hợp. Bạn sẽ kiểm tra những gì?

**Gợi ý đáp án:** Đọc `spec.selector` và `ports`, xem labels các Pod, readiness và EndpointSlice:

~~~bash
kubectl -n demo get service catalog -o yaml
kubectl -n demo get pods --show-labels
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog -o yaml
kubectl explain service.spec.selector
~~~

Không vội restart kube-proxy: thiếu endpoint thường bắt đầu từ nhãn/selector hoặc Pod chưa Ready.

### Bài tập 8 — Khám phá một CRD mới

Bạn được thông báo đã cài operator có loại `DatabaseCluster`, nhưng chưa biết nó namespaced không và dùng group/version nào. Bạn cần làm gì?

**Gợi ý đáp án:** Chạy `kubectl api-resources -o wide`, tìm Kind và group/version thực, đọc `NAMESPACED`, sau đó dùng tên resource đầy đủ với `kubectl get`. Nếu schema có hỗ trợ, dùng `kubectl explain`; nếu không, xem YAML/JSON của object được phép truy cập.

## 11. Tóm tắt quy tắc sử dụng hiệu quả

Khi mới vào một cluster, hãy **kiểm tra context và namespace trước**, sau đó dùng bốn lệnh theo đúng mục tiêu:

| Lệnh | Câu nhớ nhanh | Cách vận dụng tốt |
| --- | --- | --- |
| **`api-resources`** | *Có loại gì?* | Xem resource type, Kind, API group/version, scope và tên viết tắt |
| **`explain`** | *Trường này nghĩa là gì?* | Hiểu `spec`, field lồng nhau, schema và phiên bản API |
| **`get`** | *Đối tượng đang thế nào?* | Liệt kê, lọc, quan sát spec/status bằng table/YAML/JSON |
| **`describe`** | *Vì sao nó như vậy?* | Đọc conditions, sự kiện, scheduling, container, volume và các liên kết |

Một cách làm nhất quán là **`api-resources → explain → get → describe`**, nhưng không bắt buộc chạy đủ bốn lệnh mọi lúc. Nếu đã biết loại tài nguyên, có thể bắt đầu ngay với `get`; nếu đã thấy lỗi, chuyển sang `describe` và logs/metrics cần thiết. Kết luận kỹ thuật phải dựa trên **trạng thái thực, bằng chứng sự kiện và quyền truy cập đúng**.

Nắm vững bốn lệnh này giúp bạn khám phá cluster một cách có hệ thống trước khi triển khai hoặc thay đổi workload: biết API nào tồn tại, khai báo như thế nào, controller đang cố đạt trạng thái nào và nguyên nhân nào đang ngăn trạng thái thực tế hội tụ về trạng thái mong muốn. Đây là năng lực nền tảng để tiếp tục học Deployment, Service, mạng, storage, scheduling, RBAC, autoscaling và xử lý sự cố Kubernetes an toàn.
