# Vai trò của control plane và các thành phần chạy workload

> **Bối cảnh:** Kubernetes là nền tảng điều phối container theo **trạng thái mong muốn** (*desired state*). Để triển khai, cập nhật, giám sát và khắc phục sự cố workload an toàn, cần phân biệt rõ **control plane** (nhận yêu cầu, ra quyết định, liên tục đối chiếu trạng thái) với **các thành phần trên node** (thực thi workload và duy trì hoạt động thực tế). Bài này thuộc chương **Tổng quan Kubernetes** và là nền tảng để học tiếp Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling.

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích control plane gồm những thành phần nào, mỗi thành phần chịu trách nhiệm gì và giao tiếp với nhau qua đâu.
- Phân biệt vai trò của `kubelet`, container runtime, `kube-proxy`, CNI với các tài nguyên như Pod, Deployment và Service.
- Lần theo đường đi của một yêu cầu triển khai: từ `kubectl apply`, lưu trạng thái, tạo Pod, chọn node, khởi chạy container đến nhận lưu lượng.
- Đọc trạng thái workload và chọn đúng nhóm thành phần cần kiểm tra khi Pod không được schedule, không khởi chạy hoặc Service không truy cập được.
- Nhận diện giới hạn của khả năng tự phục hồi và những nguyên tắc vận hành an toàn của cluster.

## 1. Bức tranh tổng thể: ai quyết định, ai thực thi?

Một Kubernetes cluster thường có hai nhóm node theo vai trò:

- **Control plane:** vận hành API và các vòng điều khiển; lưu trạng thái cluster, quyết định Pod nên chạy ở node nào, phát hiện chênh lệch giữa hiện tại và mong muốn.
- **Worker node:** cung cấp CPU, RAM, mạng, thiết bị và môi trường thực thi cho các Pod. `kubelet` trên từng node nhận cấu hình Pod đã được phân công và phối hợp với container runtime để chạy container.

Sự phân chia trên là **phân chia vai trò**, không bắt buộc mỗi vai trò phải ở máy vật lý riêng. Cluster thử nghiệm có thể chạy control plane và workload trên cùng một node; cluster production thường phân tách hoặc dùng control plane do nhà cung cấp quản lý.

```mermaid
flowchart TB
    U["Người vận hành / CI-CD / kubectl"] --> A
    subgraph CP["Control plane"]
        A["kube-apiserver"]
        E[("etcd: lưu trạng thái")]
        S["kube-scheduler"]
        C["kube-controller-manager"]
        CC["cloud-controller-manager (nếu có)"]
        A <--> E
        S <--> A
        C <--> A
        CC <--> A
    end
    subgraph W["Worker node"]
        K["kubelet"]
        R["Container runtime (CRI)"]
        P["Các Pod / container"]
        N["CNI: kết nối mạng Pod"]
        X["kube-proxy hoặc dataplane thay thế"]
        K --> R
        R --> P
        N --> P
        X --> P
    end
    A <--> K
    A <--> X
```

Sơ đồ nhấn mạnh hai nguyên tắc:

1. **`kube-apiserver` là điểm giao tiếp trung tâm.** Controller, scheduler, kubelet và công cụ quản trị làm việc với tài nguyên Kubernetes thông qua API; chúng không tự ý ghi trực tiếp vào `etcd`.
2. **Trạng thái được hội tụ dần.** Ghi `replicas: 3` không đồng nghĩa có ngay ba Pod đang phục vụ. Kubernetes phải tạo đối tượng, chọn node, tải image, chạy container và kiểm tra readiness. Nếu cluster thiếu tài nguyên hoặc cấu hình sai, trạng thái thực tế có thể chưa đạt mong muốn.

Phân biệt ba khái niệm dễ nhầm:

| Khái niệm | Bản chất | Ví dụ |
| --- | --- | --- |
| **Thành phần hệ thống** | Tiến trình thực hiện một trách nhiệm của cluster | `kube-apiserver`, `kube-scheduler`, `kubelet` |
| **Đối tượng API** | Dữ liệu mô tả cấu hình/trạng thái mà Kubernetes quản lý | Pod, Deployment, Service, Node, PersistentVolumeClaim |
| **Controller** | Vòng điều khiển quan sát đối tượng API rồi hành động để đưa thực tế về gần trạng thái mong muốn | Deployment controller, ReplicaSet controller, Job controller |

Deployment **không phải** một tiến trình chạy container; đó là đối tượng do controller quản lý. Pod là đơn vị nhỏ nhất được Kubernetes lên lịch chạy trên node; Pod có thể chứa một hoặc nhiều container chia sẻ mạng và một số tài nguyên.

## 2. Các thành phần của control plane

### 2.1. `kube-apiserver`: cổng vào và trung tâm trao đổi trạng thái

API server cung cấp Kubernetes API (thường qua HTTPS) cho `kubectl`, hệ thống CI/CD, dashboard, scheduler, controller và kubelet. Khi nhận yêu cầu, API server xử lý những bước liên quan đến:

1. **Authentication:** xác thực chủ thể gửi yêu cầu, chẳng hạn người dùng hoặc ServiceAccount.
2. **Authorization:** kiểm tra chủ thể có quyền thực hiện hành động đó hay không, thường qua RBAC.
3. **Admission:** áp dụng các cơ chế kiểm tra, mặc định hoặc từ chối tài nguyên theo chính sách đã cấu hình.
4. **Validation và persistence:** kiểm tra đối tượng hợp lệ, lưu hoặc đọc trạng thái qua tầng lưu trữ; cung cấp cơ chế `watch` để các thành phần biết khi có thay đổi.

Ví dụ, khi thực hiện `kubectl apply -f web-demo.yaml`, API server chấp nhận và ghi khai báo Deployment nếu yêu cầu hợp lệ. **API server không trực tiếp chọn node, kéo image hay tạo container.** Những công việc đó thuộc các thành phần khác.

Do API là điểm phối hợp trung tâm, lỗi xác thực, RBAC, chứng chỉ, API không phản hồi hoặc admission từ chối có thể khiến một thao tác triển khai thất bại **trước khi** bất cứ Pod mới nào được tạo.

### 2.2. `etcd`: nguồn dữ liệu trạng thái của cluster

`etcd` là kho lưu trữ khóa–giá trị nhất quán, lưu các đối tượng và trạng thái mà Kubernetes cần để tiếp tục điều khiển cluster: thông tin Node, Deployment, Pod, Service, ConfigMap, Secret và các đối tượng khác.

Điểm cần nhớ:

- Các thành phần Kubernetes thông thường **đọc/ghi đối tượng qua API server**, không truy cập trực tiếp `etcd`.
- `etcd` cần độ sẵn sàng, độ trễ lưu trữ phù hợp và **sao lưu/khôi phục được kiểm chứng**. Trong mô hình nhiều thành viên, khả năng ghi phụ thuộc vào việc duy trì *quorum*.
- Secret là đối tượng có dữ liệu thường được biểu diễn bằng Base64 trong manifest; **Base64 không phải mã hóa**. Bảo vệ Secret đòi hỏi RBAC phù hợp và cấu hình mã hóa dữ liệu lưu trữ (*encryption at rest*) khi cần.
- Mất dữ liệu `etcd` có thể làm mất trạng thái điều phối cluster, dù một số container trên node vẫn còn chạy tại thời điểm sự cố.

`etcd` không xử lý lưu lượng mạng của ứng dụng và không giữ dữ liệu nghiệp vụ của ứng dụng thay cho volume/database.

### 2.3. `kube-scheduler`: chọn node phù hợp cho Pod

Scheduler quan sát các Pod mới **chưa được gán node** và tìm nơi chạy phù hợp. Quyết định dựa trên các điều kiện như:

- CPU, bộ nhớ **được yêu cầu** qua `resources.requests` và khả năng cấp phát còn lại của node.
- `nodeSelector`, node affinity/anti-affinity, taint và toleration.
- Pod affinity/anti-affinity, topology spread constraints, nhu cầu volume và các ràng buộc khác.
- Điểm ưu tiên giữa những node thỏa điều kiện (*filter* rồi *score*).

Sau khi chọn node, scheduler ghi quyết định **binding** Pod với node thông qua API. Scheduler **không tạo container** và không có nhiệm vụ giữ CPU/RAM luôn dưới ngưỡng trong lúc ứng dụng chạy; kubelet và container runtime xử lý phần thực thi, hệ điều hành thực thi các giới hạn tài nguyên.

Ví dụ: Deployment muốn ba Pod, nhưng các node còn lại không đủ bộ nhớ theo `requests`. Controller vẫn có thể tạo đủ ba đối tượng Pod; Pod chưa tìm được nơi chạy sẽ ở trạng thái chờ với sự kiện như `FailedScheduling`. Kubernetes không thể tạo thêm CPU/RAM từ không khí. Nếu có Cluster Autoscaler hoặc hệ thống cung cấp node khác được cài đặt, hệ thống đó **có thể** bổ sung node; đây không phải chức năng tự thân của scheduler.

### 2.4. `kube-controller-manager`: các vòng điều khiển duy trì trạng thái mong muốn

Controller manager chạy nhiều controller cốt lõi. Mỗi controller thường lặp lại chu trình:

1. Quan sát tài nguyên và sự kiện qua API.
2. So sánh trạng thái thực tế được ghi nhận với `spec` mong muốn.
3. Tạo, cập nhật hoặc xóa tài nguyên liên quan.
4. Theo dõi kết quả và tiếp tục đối chiếu.

Một số ví dụ:

| Controller / nhóm điều khiển | Tình huống đảm nhiệm |
| --- | --- |
| **Deployment controller** | Tạo/quản lý ReplicaSet, điều phối rollout và rollback theo khai báo Deployment |
| **ReplicaSet controller** | Bảo đảm có số Pod phù hợp với `replicas` được yêu cầu |
| **Node controller** | Theo dõi tình trạng Node và phối hợp xử lý Node mất liên lạc |
| **Job / CronJob controller** | Điều phối công việc chạy đến khi hoàn thành hoặc theo lịch |
| **EndpointSlice controller** | Duy trì thông tin endpoint của các Service có selector |
| **Các controller khác** | Duy trì các quan hệ và trạng thái tài nguyên hệ thống |

Ví dụ, khi xóa thủ công một Pod do ReplicaSet quản lý, ReplicaSet controller có thể tạo **Pod mới có tên/UID khác** để bù số lượng. Kubernetes không “hồi sinh” chính Pod đã xóa.

> **Lưu ý về tự phục hồi:** Controller cố gắng khôi phục trạng thái mong muốn. Khả năng thực sự đạt trạng thái đó còn phụ thuộc image hợp lệ, tài nguyên node, mạng, volume, quyền và sức khỏe ứng dụng. `replicas: 3` không bảo đảm ba Pod luôn `Ready`.

### 2.5. `cloud-controller-manager`: cầu nối với hạ tầng đám mây

Trong cluster tích hợp cloud provider, `cloud-controller-manager` có thể quản lý thông tin node từ nhà cung cấp, điều phối load balancer cho Service loại `LoadBalancer` và một số thao tác hạ tầng khác, tùy provider.

Thành phần này **không bắt buộc có trong mọi cluster**. Cluster tự quản lý trên máy vật lý có thể dùng giải pháp khác. Plugin CSI, CNI và các controller của nhà cung cấp cũng có thể chạy độc lập; không nên gộp mọi chức năng cloud vào `cloud-controller-manager`.

### 2.6. Control plane có tính sẵn sàng cao như thế nào?

Trong cấu hình HA, nhiều bản sao API server có thể phục vụ yêu cầu; scheduler và controller manager thường dùng cơ chế **leader election** để chỉ một bản sao chủ động thực hiện các quyết định điều khiển tương ứng; `etcd` duy trì nhất quán qua quorum.

Nếu control plane tạm thời không thể phục vụ API, **các container đang chạy trên worker node có thể vẫn tiếp tục xử lý yêu cầu**, tùy mạng và các phụ thuộc còn hoạt động. Tuy nhiên việc tạo Pod mới, điều phối thay thế, cập nhật cấu hình và thao tác bằng `kubectl` sẽ bị ảnh hưởng. HA của control plane cần kết hợp với HA của worker, workload và dữ liệu; một mình HA API server chưa đủ để ứng dụng đạt tính sẵn sàng cao.

## 3. Các thành phần vận hành workload trên node

### 3.1. `kubelet`: tác nhân quản lý Pod tại mỗi node

`kubelet` là agent chạy trên từng node. Nó theo dõi những Pod được phân công cho node qua Kubernetes API (và trong một số cách triển khai, Pod tĩnh từ manifest cục bộ), sau đó bảo đảm các container của Pod được thiết lập và giám sát theo khai báo.

Trách nhiệm quan trọng:

- Nhận PodSpec được phân công, điều khiển container runtime tạo và quản lý container.
- Phối hợp gắn/mount volume, thiết lập điều kiện cần thiết để Pod chạy.
- Thực hiện các probe được cấu hình như **startup**, **liveness** và **readiness**.
- Ghi nhận/truyền trạng thái Pod và Node về API; khởi động lại container khi chính sách restart và kết quả probe yêu cầu.

Kubelet **không tự quyết định** Pod mới sẽ chạy trên node nào trong luồng scheduling thông thường. Sau khi scheduler đã chọn node, kubelet của node đó mới đảm nhiệm phần thực thi.

### 3.2. Container runtime: thực thi container theo CRI

Container runtime tương thích **Container Runtime Interface (CRI)**, phổ biến như `containerd` và CRI-O, là phần mềm thực sự phối hợp với hệ điều hành để:

- Kéo image từ registry (theo yêu cầu của kubelet).
- Tạo môi trường sandbox cho Pod và khởi chạy/dừng container.
- Quản lý vòng đời container và trả trạng thái cho kubelet.

Kubernetes không yêu cầu runtime phải là Docker Engine. Trên node hiện đại, kubelet nói chuyện với runtime qua CRI; runtime triển khai các thao tác chạy container bên dưới.

**Ví dụ chẩn đoán:** Pod bị `ImagePullBackOff` thường liên quan đến địa chỉ image, tag/digest, kết nối registry, chứng thực `imagePullSecrets` hoặc chính sách mạng; cần xem sự kiện Pod và khả năng kéo image từ node. Đây thường **không phải lỗi chọn node của scheduler**.

### 3.3. CNI: mạng cho Pod

**Container Network Interface (CNI)** là giao diện mà plugin mạng sử dụng để cấu hình kết nối mạng container/Pod. Plugin CNI triển khai việc cấp cấu hình mạng, kết nối Pod tới mạng của cluster và nhiều chính sách mạng tùy giải pháp.

Trong mô hình mạng Kubernetes thông thường, mỗi Pod có địa chỉ IP riêng; các container trong **cùng Pod chia sẻ network namespace**, cùng IP và không gian cổng. Các Pod trên những node khác nhau cần mạng Pod được cấu hình đúng để liên lạc.

Không phải mọi plugin CNI đều cung cấp `NetworkPolicy`; nếu muốn chặn/cho phép lưu lượng giữa Pod, phải kiểm tra plugin và chính sách đang sử dụng.

### 3.4. `kube-proxy` hoặc cơ chế data plane thay thế: dẫn lưu lượng Service

Service cung cấp địa chỉ truy cập logic ổn định cho một tập Pod có thể thay đổi. `kube-proxy` quan sát Service và endpoint qua API, rồi cấu hình cơ chế chuyển tiếp gói tin trên node (ví dụ dựa trên các quy tắc của hệ điều hành) để lưu lượng tới Service có thể đi đến backend phù hợp.

Một số giải pháp mạng dùng **eBPF hoặc data plane thay thế** và không chạy `kube-proxy`. Vì thế, khi xử lý lỗi Service, phải xác định cluster thực sự dùng cơ chế nào thay vì mặc định mọi node đều có `kube-proxy`.

`kube-proxy` không tạo Pod, không quyết định số replica và không phải một HTTP Ingress controller.

### 3.5. Những thành phần thường gặp nhưng không nên nhầm với lõi node

| Thành phần / tiện ích | Vai trò | Cần phân biệt |
| --- | --- | --- |
| **CoreDNS** | Phân giải tên Service/Pod theo cấu hình DNS cluster | DNS giúp tìm địa chỉ; không tự thay thế đường truyền mạng |
| **CSI driver và controller** | Tích hợp hệ thống lưu trữ, hỗ trợ cấp phát và gắn volume | `PersistentVolumeClaim` là yêu cầu lưu trữ; CSI mới là phần tích hợp với storage |
| **Ingress controller / Gateway API controller** | Hiện thực quy tắc điều hướng lưu lượng vào cluster, thường ở lớp HTTP/TLS | Tạo đối tượng Ingress/HTTPRoute chưa đủ nếu thiếu controller phù hợp |
| **Metrics Server / monitoring stack** | Cung cấp hoặc thu thập metrics vận hành, phục vụ quan sát và một số cơ chế autoscaling | Không phải thành phần lõi bắt buộc để kubelet chạy Pod |
| **Cluster Autoscaler** | Có thể điều chỉnh số node khi có điều kiện và tích hợp phù hợp | Khác với scheduler; không có mặt mặc định trong mọi cluster |

Các tiện ích này có thể được cài đặt như workload riêng trong cluster. Một thành phần hỗ trợ việc **chạy** workload không nhất thiết phải là một thành phần cốt lõi của control plane.

## 4. Tài nguyên workload và thành phần chịu trách nhiệm

Hiểu ai sở hữu trạng thái của một đối tượng giúp tránh thao tác nhầm.

| Tài nguyên API | Dùng khi nào | Thành phần quản lý liên quan |
| --- | --- | --- |
| **Pod** | Nhóm container cần chạy cùng node, chia sẻ mạng và có thể chia sẻ volume | Scheduler chọn node; kubelet và runtime chạy; controller cấp cao có thể tạo Pod |
| **Deployment** | Ứng dụng stateless cần replicas, rolling update và rollback | Deployment controller → ReplicaSet controller → Pod |
| **ReplicaSet** | Duy trì số Pod theo template/selector | ReplicaSet controller |
| **StatefulSet** | Workload cần danh tính Pod ổn định và lưu trữ gắn với replica | StatefulSet controller, scheduler, kubelet, CSI nếu dùng volume |
| **DaemonSet** | Chạy Pod trên các node phù hợp, ví dụ agent thu thập log | DaemonSet controller, scheduler/kubelet theo luồng tương ứng |
| **Job / CronJob** | Tác vụ hoàn thành một lần hoặc chạy theo lịch | Job/CronJob controller |
| **Service** | Điểm truy cập logic đến nhóm backend | EndpointSlice controller và cơ chế chuyển tiếp Service |
| **PersistentVolumeClaim** | Khai báo nhu cầu lưu trữ của workload | PV controller, scheduler, CSI và kubelet tùy giai đoạn |

Đường quan hệ phổ biến của ứng dụng web là:

```text
Deployment (replicas = 3)
  └── ReplicaSet (do Deployment quản lý)
       ├── Pod A ──> Node 1 ──> kubelet ──> container runtime
       ├── Pod B ──> Node 2 ──> kubelet ──> container runtime
       └── Pod C ──> Node 2 ──> kubelet ──> container runtime

Service (selector: app=web)
  └── EndpointSlice chứa các backend Pod phù hợp
       └── Data plane chuyển tiếp kết nối tới backend đủ điều kiện
```

Service **không sở hữu vòng đời** các Pod. Deployment/ReplicaSet mới quyết định Pod cần tồn tại bao nhiêu; Service nhận diện backend theo label selector và thông tin endpoint. Khi một Pod bị thay thế và nhận IP mới, Service vẫn có thể giữ tên DNS và địa chỉ truy cập ổn định.

## 5. Một lần triển khai đi qua các thành phần nào?

Giả sử ta khai báo một Deployment `web-demo` với hai bản sao và một Service cùng selector.

```mermaid
sequenceDiagram
    autonumber
    participant Dev as kubectl / CI-CD
    participant API as API server
    participant DB as etcd
    participant DC as Deployment controller
    participant RC as ReplicaSet controller
    participant SCH as Scheduler
    participant K as Kubelet
    participant RT as Runtime
    Dev->>API: apply Deployment + Service
    API->>DB: Lưu đối tượng hợp lệ
    DC->>API: Quan sát Deployment, tạo ReplicaSet
    RC->>API: Quan sát ReplicaSet, tạo Pod
    SCH->>API: Chọn node và bind Pod
    K->>API: Theo dõi Pod gán cho node
    K->>RT: Kéo image, tạo và chạy container
    K->>API: Cập nhật status và kết quả probe
```

Diễn tiến chi tiết:

1. **Gửi khai báo:** `kubectl` gọi API server. Authentication, authorization, admission và validation được áp dụng; cấu hình hợp lệ được lưu vào `etcd`.
2. **Nhận diện chênh lệch:** Deployment controller quan sát Deployment, tạo hoặc cập nhật ReplicaSet phù hợp. ReplicaSet controller tạo các Pod còn thiếu. Pod mới ban đầu chưa có node được chọn.
3. **Lên lịch:** Scheduler xét các Pod chưa được gán node, lọc các node không đáp ứng ràng buộc và chọn node phù hợp; quyết định được ghi lại qua API.
4. **Thực thi:** Kubelet trên node đã chọn phối hợp với runtime để chuẩn bị sandbox, kéo image, tạo container, cấu hình volume và mạng thông qua các thành phần tích hợp.
5. **Kiểm tra sức khỏe:** Kubelet theo dõi container, chạy probe và cập nhật `status` của Pod. Container chạy chưa chắc Pod đã `Ready`.
6. **Cập nhật đường đi của Service:** Với Service dùng selector, EndpointSlice controller duy trì endpoint; cơ chế data plane lấy thông tin cần thiết để chuyển tiếp tới backend đủ điều kiện.
7. **Tiếp tục hòa giải:** Nếu Pod hỏng, node mất kết nối hoặc bạn đổi replicas/image, các controller và kubelet lại phản ứng theo trách nhiệm của mình.

**Không có một lệnh điều khiển duy nhất gọi tất cả bước theo kiểu đồng bộ.** Các thành phần theo dõi đối tượng qua API và phối hợp theo cơ chế bất đồng bộ. Vì vậy cần xem `spec`, `status`, `conditions` và `events` để biết một yêu cầu đang dừng ở đâu.

### Ba trạng thái cần đọc riêng

- **Desired state (`spec`):** điều người vận hành yêu cầu, ví dụ `Deployment.spec.replicas = 2`.
- **Observed state (`status`):** điều controller/kubelet quan sát được, ví dụ `readyReplicas = 1`, Pod `Pending` hoặc node `NotReady`.
- **Events và conditions:** các dấu vết giúp giải thích tại sao chưa hội tụ, chẳng hạn `FailedScheduling`, `FailedMount`, `ImagePullBackOff`, readiness probe lỗi.

Một Pod có pha `Running` vẫn có thể **chưa `Ready`**. Ngược lại, `CrashLoopBackOff` là lý do/trạng thái chờ của container, không phải một giá trị độc lập của `Pod.phase`.

## 6. Thực hành: quan sát control plane điều phối hai Pod

Ví dụ sau dùng NGINX để minh họa việc Deployment tạo ReplicaSet/Pod, scheduler gán node và Service chọn backend. Thực hiện trên **cluster thử nghiệm** có quyền tạo namespace, workload và Service. Lưu nội dung vào `web-demo.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: demo-k8s
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web-demo
  namespace: demo-k8s
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web-demo
  strategy:
    type: RollingUpdate
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: nginx
          image: nginx:1.29-alpine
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
            initialDelaySeconds: 2
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 10
            periodSeconds: 10
---
apiVersion: v1
kind: Service
metadata:
  name: web-demo
  namespace: demo-k8s
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

Các chi tiết đáng chú ý:

- `replicas: 2` là yêu cầu để controller duy trì hai Pod; nó **không** chỉ định node cụ thể.
- `selector.matchLabels` của Deployment phải khớp label trong Pod template. Service dùng selector cùng label để tìm backend.
- Scheduler dùng `resources.requests` khi đánh giá chỗ đặt Pod. `limits` là giới hạn runtime áp dụng khi thực thi; CPU có thể bị throttling và vượt giới hạn bộ nhớ có thể dẫn đến OOM.
- Readiness probe quyết định Pod đã sẵn sàng nhận lưu lượng qua Service hay chưa; liveness probe giúp phát hiện tình trạng cần khởi động lại container. Hai loại probe có mục đích khác nhau.
- Image được ghi theo tag dễ thử nghiệm. Khi vận hành production, nên kiểm soát phiên bản image và **pin bằng digest** theo quy trình phát hành để tránh thay đổi nội dung image ngoài ý muốn.

### 6.1. Tạo workload và quan sát quan hệ đối tượng

```bash
kubectl config current-context
kubectl apply -f web-demo.yaml

kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s get deployment,replicaset,pod,service -o wide
kubectl -n demo-k8s get pods -o wide
kubectl -n demo-k8s get endpointslices \
  -l kubernetes.io/service-name=web-demo
```

Bạn nên quan sát:

1. Một Deployment đặt mục tiêu hai replica.
2. Một ReplicaSet thuộc Deployment, sinh ra hai Pod với tên động.
3. Cột `NODE` cho thấy scheduler đã chọn node; có thể cả hai Pod ở cùng node nếu cluster và ràng buộc cho phép.
4. `READY` chuyển thành `1/1` khi một container trong mỗi Pod sẵn sàng; EndpointSlice phản ánh backend liên quan đến Service.

Lệnh `kubectl get pods -o wide` chỉ phản ánh trạng thái hiện tại, **không chứng minh** có cân bằng tải giữa các node hoặc sẵn sàng đa vùng. Muốn phân bố có chủ đích phải khai báo ràng buộc scheduling tương ứng.

### 6.2. Thử đường đi của Service

Service `ClusterIP` có thể được gọi từ trong cluster bằng tên `web-demo` khi client ở cùng namespace; tên đầy đủ theo DNS mặc định thường là `web-demo.demo-k8s.svc.cluster.local`.

```bash
kubectl -n demo-k8s run curl-check \
  --rm -it --restart=Never \
  --image=curlimages/curl -- \
  curl -fsS http://web-demo
```

Nếu lệnh `run` tương tác không phù hợp với môi trường, bạn có thể dùng một Pod debug đã có hoặc chạy `kubectl -n demo-k8s port-forward service/web-demo 8080:80` và thử `http://localhost:8080` từ máy thực thi port-forward.

Đường đi về khái niệm:

```text
Client Pod
  → DNS giải tên Service
  → IP logic của Service
  → cơ chế chuyển tiếp trên node / dataplane
  → một endpoint Pod sẵn sàng
  → container NGINX
```

`ClusterIP` chỉ dành cho khả năng truy cập nội bộ cluster theo cấu hình thông thường; không nên hiểu rằng cứ tạo Service là ứng dụng tự được công khai ra Internet.

### 6.3. Thay đổi mong muốn để quan sát vòng điều khiển

```bash
kubectl -n demo-k8s scale deployment/web-demo --replicas=3
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s get pods -o wide

kubectl -n demo-k8s rollout restart deployment/web-demo
kubectl -n demo-k8s rollout status deployment/web-demo
kubectl -n demo-k8s describe deployment/web-demo
```

- Khi scale từ hai lên ba, ReplicaSet controller tạo thêm Pod; scheduler chọn node; kubelet chạy container.
- `rollout restart` thay đổi Pod template của Deployment để tạo đợt rollout mới; Deployment controller phối hợp các ReplicaSet thay thế dần Pod cũ. Khả năng phục vụ trong rollout phụ thuộc strategy, probe, quota, node capacity và cấu hình ứng dụng.
- Không nên sửa trực tiếp Pod do Deployment quản lý để triển khai phiên bản mới. Hãy cập nhật **Deployment** và để controller thực hiện quy trình.

Thử nghiệm xong, nếu chỉ dùng namespace này cho ví dụ và đã xác nhận đúng context, có thể dọn tài nguyên bằng `kubectl delete namespace demo-k8s`. Thao tác xóa namespace cũng xóa các tài nguyên thuộc namespace, nên cần kiểm tra trước khi dùng.

## 7. Control plane tương tác với networking, lưu trữ và autoscaling ra sao?

### 7.1. Networking: khai báo và đường truyền là hai phần khác nhau

Giả sử một Service có `selector: app=web-demo`.

- **Control plane:** API lưu Service; các controller duy trì đối tượng EndpointSlice dựa trên Pod phù hợp cùng trạng thái endpoint.
- **Data plane:** kube-proxy hoặc giải pháp tương đương lập trình đường chuyển tiếp; CNI cung cấp kết nối Pod; DNS giúp client giải tên.
- **Workload:** NGINX lắng nghe cổng 80 và đáp ứng yêu cầu sau khi sẵn sàng.

Vì vậy, Service có `ClusterIP` nhưng không truy cập được có thể do selector không khớp label, không có endpoint sẵn sàng, DNS sai, ứng dụng không nghe đúng cổng, NetworkPolicy chặn lưu lượng hoặc lỗi data plane. Không thể kết luận ngay đó là lỗi API server.

### 7.2. Lưu trữ: scheduler và kubelet phối hợp với CSI

Với ứng dụng cần dữ liệu tồn tại sau khi Pod thay thế:

1. Workload khai báo volume tham chiếu `PersistentVolumeClaim` (PVC).
2. Storage controller/CSI provisioner có thể cung cấp PersistentVolume (PV) phù hợp, tùy StorageClass và cấu hình.
3. Scheduler xét cả ràng buộc lưu trữ, ví dụ vị trí/khả năng gắn volume, khi chọn node.
4. Kubelet phối hợp thành phần volume/CSI trên node để mount volume trước khi ứng dụng sử dụng.

Pod có thể chờ ở `Pending` hoặc `ContainerCreating` khi PVC chưa được bind, volume không thể attach/mount hoặc storage có ràng buộc không thỏa. **Tăng replica không tự động khắc phục lỗi volume**, đặc biệt với volume chỉ cho phép một kiểu truy cập nhất định.

### 7.3. Autoscaling: ai thay đổi replica, ai cung cấp node?

- **Horizontal Pod Autoscaler (HPA):** một controller dùng metrics phù hợp để điều chỉnh số replica mục tiêu của workload được hỗ trợ. Cần có nguồn metrics và cấu hình hợp lệ; HPA không trực tiếp chạy container.
- **Deployment/ReplicaSet controller:** nhận replica mục tiêu mới rồi tạo hoặc xóa Pod để hội tụ.
- **Scheduler:** cố gắng đặt những Pod mới lên node đủ điều kiện.
- **Cluster Autoscaler hoặc hệ thống node autoscaling khác (nếu có):** có thể bổ sung/thu bớt node theo quy tắc và tích hợp của nó.

Chuỗi phụ thuộc này giải thích vì sao một HPA đã tăng replica nhưng Pod vẫn `Pending`: **quyết định cần thêm Pod** khác với **có đủ node để đặt Pod**. Tương tự, HPA không thay thế được việc đặt `requests`, `limits`, probe và ngưỡng autoscaling hợp lý.

### 7.4. RBAC và các lớp bảo vệ khác

API server thực thi xác thực và ủy quyền đối với thao tác API. Với người dùng và ServiceAccount, RBAC kết hợp `Role`/`ClusterRole` với `RoleBinding`/`ClusterRoleBinding` để giới hạn quyền.

Cần nhớ:

- Quyền đọc Secret hoặc quyền tạo Pod có thể ảnh hưởng đến an toàn cluster; áp dụng **đặc quyền tối thiểu**.
- Admission có thể áp dụng chính sách với manifest, nhưng hành vi cụ thể tùy cấu hình cluster.
- NetworkPolicy kiểm soát một số luồng mạng giữa Pod/namespace tùy CNI; **RBAC không phải cơ chế lọc lưu lượng Pod**.
- `securityContext`, chính sách image, cấu hình Secret và giới hạn quyền của workload là các biện pháp bổ sung, không được thay thế bằng mỗi RBAC.

## 8. Kịch bản sự cố: nhìn triệu chứng để tìm đúng nơi

Khi troubleshooting, bắt đầu bằng **trạng thái đối tượng và Events**, rồi tìm thành phần sở hữu bước đang lỗi. Không nên khởi động lại hàng loạt Pod hay control plane trước khi biết nguyên nhân.

| Triệu chứng | Thành phần / bước cần ưu tiên | Cách kiểm tra và hướng suy luận |
| --- | --- | --- |
| `kubectl apply` bị `Forbidden`, bị admission từ chối hoặc không kết nối được | API server, authentication, RBAC, admission, kết nối/chứng chỉ | Xem lỗi API nguyên văn; kiểm tra context, quyền và chính sách |
| Pod `Pending` kèm `FailedScheduling` | Scheduler, yêu cầu tài nguyên và ràng buộc node | `kubectl describe pod`; xem requests, taint/toleration, affinity, topology và tài nguyên node |
| Pod kẹt ở `ContainerCreating`, `FailedMount` | Kubelet, runtime, CNI, CSI/volume | Xem Events, PVC/PV, tình trạng node và plugin liên quan |
| Container `ImagePullBackOff` / `ErrImagePull` | Kubelet ↔ runtime ↔ registry | Kiểm tra image/tag, quyền kéo image, registry, DNS/network của node |
| Container `CrashLoopBackOff` | Ứng dụng, cấu hình, probe, kubelet/runtime | `kubectl logs --previous`, mã thoát, Events, startup/liveness probe |
| Pod `Running` nhưng `READY 0/1` | Readiness probe, cấu hình ứng dụng và endpoint | `kubectl describe pod`, logs, đường dẫn/cổng probe; kiểm tra EndpointSlice |
| Service có IP nhưng không có backend phù hợp | Label selector, EndpointSlice controller, readiness | So sánh selector và label Pod; kiểm tra EndpointSlice |
| Service có endpoint nhưng request timeout | CNI, cơ chế Service data plane, NetworkPolicy, cổng ứng dụng | Thử kết nối trực tiếp Pod IP trong điều kiện phù hợp; kiểm tra DNS/routing/policy |
| Node `NotReady` hoặc Pod bị thay thế chậm | Kubelet, node, network, node controller, ràng buộc workload | `kubectl describe node`; xem node conditions, taints, sự kiện, khả năng thay thế Pod |

Các lệnh đọc trạng thái thường dùng:

```bash
# Tổng quan cluster (cần quyền tương ứng)
kubectl get nodes -o wide
kubectl get pods -A -o wide

# Trong namespace ví dụ
kubectl -n demo-k8s describe deployment web-demo
kubectl -n demo-k8s get pods -o wide
kubectl -n demo-k8s get events --sort-by=.lastTimestamp
kubectl -n demo-k8s get endpointslices \
  -l kubernetes.io/service-name=web-demo

# Thay <pod-name> bằng tên Pod thực tế
kubectl -n demo-k8s describe pod <pod-name>
kubectl -n demo-k8s logs <pod-name> -c nginx --tail=100
kubectl -n demo-k8s logs <pod-name> -c nginx --previous --tail=100
```

`--previous` chỉ có dữ liệu khi có phiên bản container trước đó để lấy log. Events có thể hết hạn hoặc không phản ánh toàn bộ nguyên nhân; khi cần thêm bằng chứng, đối chiếu logs của ứng dụng, kubelet, runtime và thành phần mạng/lưu trữ theo quyền vận hành sẵn có.

### Ví dụ phân tích theo chuỗi phụ thuộc

**Tình huống A: Deployment yêu cầu bốn replica nhưng chỉ có hai Pod `Ready`.**

1. `kubectl get deploy,rs,pod` để xác định đã tạo đủ Pod chưa.
2. Nếu Pod thứ ba/thứ tư `Pending` với `FailedScheduling`, xem `requests` và node capacity: vấn đề nằm ở **scheduling/capacity**.
3. Nếu Pod được gán node nhưng `ImagePullBackOff`, xem thông tin image/registry: vấn đề nằm ở **kubelet/runtime/pull image**.
4. Nếu cả bốn Pod `Running` nhưng hai Pod `NotReady`, xem readiness/app: **khả năng phục vụ** của workload chưa đạt yêu cầu.

**Tình huống B: Pod đã `Ready`, nhưng gọi Service không thành công.**

1. Kiểm tra `Service.spec.selector` có khớp label của Pod không.
2. Kiểm tra EndpointSlice có địa chỉ và điều kiện endpoint phù hợp không.
3. Nếu có endpoint, kiểm tra `port`/`targetPort`, khả năng ứng dụng lắng nghe đúng cổng, DNS của client, NetworkPolicy và data plane đang sử dụng.

Hai tình huống cho thấy trạng thái `Ready` của Pod, số replica của Deployment và khả năng truy cập qua Service là **những tầng quan sát khác nhau**.

## 9. Nguyên tắc vận hành an toàn theo trách nhiệm thành phần

1. **Sửa ở đối tượng sở hữu trạng thái mong muốn.** Với Pod do Deployment quản lý, thay đổi Deployment; với Pod do StatefulSet quản lý, thay đổi StatefulSet. Sửa hoặc xóa Pod đơn lẻ thường không giải quyết được nguyên nhân gốc.
2. **Đặt `resources.requests` có cơ sở.** Scheduler dùng requests khi đặt Pod; requests quá cao có thể khiến Pod chờ, requests quá thấp có thể gây quá tải node. Theo dõi metrics để điều chỉnh.
3. **Dùng probe đúng mục đích.** Startup dành cho ứng dụng khởi động chậm; liveness dùng khi cần khởi động lại container bị kẹt; readiness quyết định khi nào nhận lưu lượng. Probe quá gắt có thể tự gây vòng lặp restart.
4. **Thiết kế tính sẵn sàng ở nhiều tầng.** Nhiều replica, phân bố qua node/vùng, chiến lược cập nhật, PodDisruptionBudget cho gián đoạn chủ động và năng lực node cần phối hợp. PDB không ngăn mọi sự cố node và không thay thế bản sao dự phòng.
5. **Quan sát trước khi can thiệp.** Bắt đầu từ `get`, `describe`, `logs`, Events và metrics; đối chiếu `spec` với `status`. Thao tác xóa/restart có thể che mất bằng chứng hoặc làm gián đoạn thêm.
6. **Phân quyền và bảo vệ dữ liệu.** Sử dụng RBAC tối thiểu, bảo vệ Secret, cân nhắc NetworkPolicy và chính sách bảo mật Pod; sao lưu/kiểm thử khôi phục dữ liệu ứng dụng và `etcd` bằng quy trình phù hợp.
7. **Hiểu đặc điểm môi trường.** Cluster managed, self-managed, single-node, multi-zone hoặc dùng eBPF/CSI khác nhau sẽ có cách quan sát, bảo trì control plane và data plane khác nhau.

Một số kết luận sai thường gặp:

- “Pod đang `Running` thì người dùng chắc chắn truy cập được.” → Cần xem **readiness, Service, endpoint và mạng**.
- “Scheduler thấy Pod lỗi sẽ tự restart container.” → **Kubelet/runtime** xử lý container trên node; scheduler chủ yếu chọn nơi đặt Pod.
- “Service sẽ tự tạo Pod để đáp ứng traffic.” → **Controller của workload** duy trì Pod; Service cung cấp đường truy cập.
- “Scale lên là hết `Pending`.” → Nếu thiếu tài nguyên node, scale thêm có thể tạo **nhiều Pod chờ hơn**.
- “Control plane mất kết nối thì mọi container lập tức dừng.” → Container hiện có **có thể tiếp tục chạy**, nhưng các hoạt động điều phối và thay đổi trạng thái sẽ bị ảnh hưởng.

## 10. Tự kiểm tra kiến thức

**Câu 1.** `kubectl apply` đã tạo Deployment thành công, nhưng chưa thấy Pod mới. Nên kiểm tra gì trước?

**Gợi ý:** Kiểm tra Deployment, ReplicaSet, `status` và Events. Deployment/ReplicaSet controller chịu trách nhiệm tạo đối tượng Pod; đây chưa chắc là lỗi kubelet.

**Câu 2.** Pod đã tồn tại nhưng `Pending` do `Insufficient memory`. Thành phần nào đang thực hiện quyết định, và cần thay đổi gì?

**Gợi ý:** Scheduler chưa tìm được node thỏa `resources.requests`. Xem requests, node allocatable, các ràng buộc, khả năng mở rộng node và nhu cầu thực tế của workload.

**Câu 3.** Pod đã được gán cho node, nhưng xuất hiện `ImagePullBackOff`. Có nên bắt đầu bằng việc sửa Service?

**Gợi ý:** Không. Kubelet/container runtime cần kéo image trước khi container chạy. Kiểm tra thông tin image, registry, quyền truy cập và Events.

**Câu 4.** Vì sao xóa một Pod thuộc Deployment thường dẫn tới Pod mới xuất hiện?

**Gợi ý:** ReplicaSet controller phát hiện số Pod thực tế thấp hơn replica mong muốn và tạo đối tượng Pod thay thế. Scheduler sau đó chọn node để chạy Pod mới.

**Câu 5.** Vì sao HPA tăng `replicas` mà ứng dụng chưa tăng được năng lực phục vụ?

**Gợi ý:** Các Pod mới còn phải được scheduler đặt lên node đủ tài nguyên, kubelet chạy container và ứng dụng vượt qua readiness probe. HPA không trực tiếp cung cấp node.

## 11. Tóm lược mô hình trách nhiệm

| Câu hỏi vận hành | Thành phần / đối tượng nên nghĩ tới trước |
| --- | --- |
| Ai nhận và kiểm soát yêu cầu thay đổi? | `kube-apiserver` với authentication, RBAC, admission |
| Ai lưu trạng thái cluster? | `etcd` thông qua API server |
| Ai phát hiện thiếu replica và tạo Pod? | Deployment/ReplicaSet controller |
| Ai quyết định Pod chạy ở node nào? | `kube-scheduler` |
| Ai thực sự khởi chạy và giám sát container? | `kubelet` phối hợp container runtime |
| Ai thiết lập mạng cho Pod? | Plugin CNI và hạ tầng mạng liên quan |
| Ai giúp Service chuyển lưu lượng tới Pod? | EndpointSlice controller và kube-proxy/data plane thay thế |
| Ai hỗ trợ gắn/cấp phát storage? | PV/PVC controller, scheduler, kubelet, CSI |
| Ai điều chỉnh replica dựa trên metrics? | HPA controller, nếu đã cấu hình |

**Điểm cốt lõi:** Kubernetes vận hành bằng nhiều vòng điều khiển phối hợp qua API. **Control plane diễn giải và liên tục theo đuổi trạng thái mong muốn; node biến quyết định đó thành container, network và volume thực tế.** Khi hiểu đường đi của một Pod từ khai báo đến lúc `Ready`, bạn sẽ biết cần quan sát thành phần nào, sửa đối tượng nào và tránh can thiệp sai tầng.

### Tài liệu đọc thêm

- [Kubernetes Components](https://kubernetes.io/docs/concepts/overview/components/) — Các thành phần chính của cluster.
- [Controllers](https://kubernetes.io/docs/concepts/architecture/controller/) — Cơ chế điều khiển và hòa giải trạng thái.
- [Pods](https://kubernetes.io/docs/concepts/workloads/pods/) — Đơn vị được lên lịch trên node.
- [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — Quản lý replica và rollout.
- [Services](https://kubernetes.io/docs/concepts/services-networking/service/) — Điểm truy cập ổn định cho backend.
