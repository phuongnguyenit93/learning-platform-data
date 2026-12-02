# Kubernetes là gì và giải quyết bài toán điều phối container nào?

## Mục tiêu bài học

Sau bài này, bạn có thể:

- Giải thích Kubernetes (thường viết tắt là **K8s**) là gì, tại sao việc đóng gói ứng dụng thành container chưa đủ để vận hành hệ thống phân tán.
- Chỉ ra những bài toán Kubernetes giải quyết: đặt workload lên máy phù hợp, duy trì số bản sao, phục hồi sau sự cố, định tuyến truy cập, triển khai phiên bản mới và thay đổi quy mô.
- Mô tả quan hệ giữa **cluster → Node → Pod → container**, vai trò của control plane và cách các bộ điều khiển đưa trạng thái thực tế về trạng thái mong muốn.
- Phân biệt vai trò khởi đầu của Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling.
- Tự triển khai một ứng dụng HTTP mẫu, quan sát quá trình khôi phục Pod, cập nhật/hoàn tác phiên bản và tìm nguyên nhân khi workload không chạy như kỳ vọng.

**Kiến thức nền nên có:** hiểu container image, cổng TCP/HTTP và các lệnh terminal cơ bản. Bạn không cần có sẵn cluster để hiểu phần lý thuyết; phần thực hành cần một cluster Kubernetes mà `kubectl` có quyền truy cập.

## 1. Vì sao chạy được container vẫn chưa đủ?

Giả sử một nhóm xây dựng ứng dụng bán hàng với ba thành phần: frontend, API và một bộ xử lý đơn hàng chạy nền. Lúc thử nghiệm, mỗi thành phần chạy bằng một container trên một máy chủ. Nhóm có thể dùng lệnh của container runtime để khởi động, xem log và dừng container. Cách này phù hợp với môi trường nhỏ, nhưng khi hệ thống có nhiều máy, nhiều bản sao và yêu cầu phục vụ liên tục, câu hỏi thay đổi:

1. Có 20 bản sao API và 5 máy chủ: **đặt bản sao nào lên máy nào** để đủ CPU, RAM và không dồn tải vào một máy?
2. Một container hoặc một máy chủ chết lúc nửa đêm: **ai phát hiện, ai tạo bản sao thay thế**, và thay thế trên máy nào?
3. Số bản sao API thay đổi từ 3 lên 10: **client tìm các bản sao đang sẵn sàng bằng cách nào** nếu địa chỉ IP thay đổi?
4. Cần phát hành phiên bản mới: **làm sao cập nhật dần**, giảm gián đoạn và có thể quay về phiên bản trước?
5. Lưu lượng tăng gấp nhiều lần: **ai bổ sung bản sao**, và khi không còn chỗ trên máy hiện tại thì xử lý ra sao?
6. Ứng dụng cần dữ liệu, thông tin cấu hình và quyền truy cập: **gắn lưu trữ, phân phối cấu hình, giới hạn quyền** bằng cơ chế nào?

Đó là **bài toán điều phối container** (*container orchestration*): quản lý việc triển khai và vòng đời của nhiều workload trên một tập máy, trong điều kiện trạng thái và nhu cầu liên tục thay đổi.

| Vấn đề vận hành | Nếu quản lý thủ công | Kubernetes cung cấp |
|---|---|---|
| Đặt workload | Chọn máy và phân bổ tài nguyên từng lần | Scheduler lựa chọn Node đáp ứng điều kiện |
| Duy trì bản sao | Tự kiểm tra, chạy lại container | Controller liên tục đối chiếu số bản sao mong muốn với thực tế |
| Máy/Pod gặp sự cố | Khởi động lại và cấu hình lại truy cập | Phát hiện thay đổi, tạo Pod thay thế khi còn tài nguyên và điều kiện cho phép |
| IP của bản sao thay đổi | Cập nhật danh sách endpoint thủ công | Service và cơ chế khám phá dịch vụ qua DNS |
| Phát hành phiên bản | Dừng/chạy đồng loạt, dễ gián đoạn | Deployment thực hiện rolling update, theo dõi rollout và hỗ trợ rollback |
| Lưu lượng biến động | Tự tăng/giảm bản sao | HPA điều chỉnh số Pod theo metric nếu đã cấu hình các phụ thuộc cần thiết |
| Dữ liệu và cấu hình | Gắn ổ, sao chép tham số bằng tay | Volume/PVC, ConfigMap và Secret với các giới hạn tương ứng |
| Quyền và chính sách | Tùy từng script, từng máy | API, RBAC, admission policy, quota và các đối tượng chính sách |

**Giới hạn cần nhớ:** Kubernetes là cơ chế điều phối, không phải cam kết rằng hệ thống luôn sẵn sàng. Nếu image sai, ứng dụng lỗi, cluster hết tài nguyên hoặc dữ liệu không được sao lưu, bộ điều khiển không thể tự sửa tất cả các nguyên nhân đó.

## 2. Kubernetes là gì?

**Kubernetes là một nền tảng mã nguồn mở để tự động hóa việc triển khai, mở rộng và quản lý ứng dụng được đóng gói trong container trên một cluster.** Thay vì chỉ định từng container phải chạy trên máy cụ thể rồi tự quản lý từng bước, bạn mô tả **trạng thái mong muốn** bằng các đối tượng khai báo qua API: chẳng hạn “ứng dụng API phải có 3 bản sao, dùng image X, mỗi bản sao yêu cầu 100 millicore CPU và được truy cập qua Service tên `api`”.

Kubernetes lưu khai báo này, quan sát trạng thái hiện có và liên tục thực hiện những hành động hợp lệ để thu hẹp chênh lệch giữa hai trạng thái. Cách làm đó gọi là **điều khiển hòa giải** (*reconciliation*).

Kubernetes thường vận hành các container qua một **container runtime** tương thích Container Runtime Interface (CRI), chẳng hạn containerd hoặc CRI-O. Kubernetes và công cụ build image/container phục vụ những vai trò khác nhau:

| Thành phần | Trách nhiệm chủ yếu |
|---|---|
| Docker/Podman và công cụ build image | Đóng gói, build, chạy hoặc kiểm tra container ở mức máy/công cụ phát triển |
| Registry | Lưu và cung cấp container image |
| Kubernetes | Quyết định workload cần tồn tại ra sao trên cluster, chọn nơi chạy, khôi phục và cập nhật workload |
| CI/CD hoặc GitOps | Kiểm thử, phê duyệt và đưa phiên bản cấu hình/image mới đến Kubernetes API theo quy trình |

Kubernetes **không tự build image**, không thay thế logic xử lý lỗi trong ứng dụng, không tự cung cấp hệ thống giám sát/log tập trung hoàn chỉnh và không mặc định quản lý được mọi thành phần nằm ngoài cluster, chẳng hạn một cơ sở dữ liệu do nhà cung cấp khác vận hành.

### Khi nào điều phối thực sự hữu ích?

Với một dịch vụ nhỏ trên một máy, Docker Compose hoặc một dịch vụ chạy container được quản lý có thể dễ triển khai và ít chi phí vận hành hơn. Kubernetes phát huy giá trị khi có nhiều workload, nhiều Node, cần rollout lặp lại, cần tự động khôi phục và cần cơ chế chung để áp dụng chính sách vận hành. Đổi lại, nhóm cần đầu tư vào kỹ năng, giám sát, bảo mật, nâng cấp và chi phí quản lý cluster.

## 3. Mô hình nền tảng: Cluster, Node, Pod và container

Hãy hình dung một cluster gồm nhiều máy tính. Mỗi máy chạy một hoặc nhiều Pod, mỗi Pod chứa một hoặc nhiều container cần phối hợp chặt chẽ với nhau.

```mermaid
flowchart TB
    C["Kubernetes cluster"]
    C --> CP["Control plane: tiếp nhận yêu cầu, lập lịch, điều khiển"]
    C --> N1["Worker Node A"]
    C --> N2["Worker Node B"]
    N1 --> P1["Pod API #1"]
    N1 --> P2["Pod worker"]
    N2 --> P3["Pod API #2"]
    N2 --> P4["Pod API #3"]
    P1 --> I1["Container API"]
    P2 --> I2["Container worker"]
    P3 --> I3["Container API"]
    P4 --> I4["Container API"]
```

- **Cluster:** tập hợp control plane và các Node cùng phục vụ một hệ thống Kubernetes.
- **Node:** máy vật lý hoặc máy ảo cung cấp CPU, bộ nhớ và môi trường chạy Pod.
- **Pod:** đơn vị triển khai và lập lịch nhỏ nhất trong Kubernetes. Các container trong cùng Pod chia sẻ network namespace (IP, không gian cổng) và có thể dùng chung volume được khai báo. Chúng được đặt lên cùng một Node.
- **Container:** tiến trình ứng dụng và các phụ thuộc được đóng gói trong image, chạy bên trong Pod.

**Pod không đồng nghĩa với container.** Một Pod phổ biến chỉ có một container ứng dụng, nhưng có thể có thêm sidecar phục vụ chức năng hỗ trợ. Các container trong cùng Pod có thể truy cập nhau qua `localhost`; hai Pod khác nhau thường giao tiếp qua mạng Pod/Service.

**Pod không phải máy chủ cố định.** Pod có thể bị xóa và tạo mới với tên, IP hoặc Node khác. Vì thế client nên dùng Service/DNS thay vì lưu địa chỉ IP Pod như một hợp đồng truy cập lâu dài.

## 4. Kubernetes điều khiển hệ thống bằng trạng thái mong muốn như thế nào?

Hãy xét một Deployment có `replicas: 3`. Nếu cluster hiện chỉ có hai Pod phù hợp, Deployment controller sẽ tìm cách tạo thêm một Pod thông qua ReplicaSet. Nếu có bốn Pod thuộc tập quản lý của ReplicaSet đang vượt số mong muốn, controller có thể thu hẹp số lượng. **Scheduler** chịu trách nhiệm gán những Pod chưa có Node; **kubelet** trên Node được chọn chịu trách nhiệm chạy container.

```mermaid
flowchart TD
    U["Người vận hành / hệ thống CI-CD"] -->|kubectl apply hoặc API| API["kube-apiserver"]
    API <--> DB[("etcd: trạng thái cluster")]
    API --> CT["Các controller đối chiếu trạng thái"]
    CT -->|Tạo / thay đổi các đối tượng| API
    API --> SCH["Scheduler: chọn Node cho Pod chưa được gán"]
    SCH -->|Ghi quyết định gán Node| API
    API --> K["kubelet trên Node phù hợp"]
    K --> CR["Container runtime: tạo/chạy container"]
    CR --> OBS["Pod và container thực tế"]
    OBS -. "Trạng thái, sự kiện" .-> K
    K -. "Báo cáo trạng thái" .-> API
```

Một vòng đời điển hình:

1. Bạn gửi một manifest YAML qua `kubectl apply` hoặc gọi Kubernetes API.
2. API server xác thực danh tính, kiểm tra quyền, áp dụng các bước admission có cấu hình và lưu trạng thái đối tượng hợp lệ vào `etcd`.
3. Deployment controller phát hiện một Deployment cần ba bản sao, nên quản lý ReplicaSet tương ứng; ReplicaSet controller tạo các Pod còn thiếu.
4. Scheduler xem các Pod chưa có Node, đối chiếu yêu cầu CPU/bộ nhớ cùng điều kiện scheduling, rồi gán Node phù hợp cho từng Pod.
5. kubelet trên Node yêu cầu container runtime tải image, tạo và giám sát container; các thành phần mạng/lưu trữ cung cấp những khả năng Pod đã khai báo.
6. kubelet và các controller cập nhật trạng thái vào Kubernetes API. Nếu trạng thái thay đổi, những vòng hòa giải sau tiếp tục thực hiện công việc cần thiết.
7. Service trỏ tới các endpoint của Pod đủ điều kiện, để các thành phần khác truy cập qua tên ổn định.

Đây là **hệ thống hội tụ dần** (*eventual convergence*): thay đổi không nhất thiết xảy ra ngay lập tức, và không có bảo đảm hội tụ nếu điều kiện không đáp ứng. Một Pod có thể vẫn `Pending` vì không Node nào đủ tài nguyên; Kubernetes tiếp tục ghi nhận vấn đề nhưng không thể tạo CPU/RAM từ hư không.

### Phân biệt `spec` với `status`

Trong nhiều đối tượng, `spec` mô tả bạn **muốn** gì, còn `status` phản ánh hệ thống **quan sát** được gì:

```yaml
spec:
  replicas: 3             # Mục tiêu do người dùng khai báo
status:
  replicas: 3             # Số bản sao được quan sát (minh họa)
  readyReplicas: 2        # Chỉ 2 bản sao đã sẵn sàng nhận lưu lượng
```

Đoạn trên chỉ minh họa hai nhánh của một đối tượng Deployment, không phải manifest hoàn chỉnh để `apply`. Nếu `readyReplicas` nhỏ hơn `spec.replicas`, cần xem Pod, probe, tài nguyên, sự kiện và rollout để hiểu nguyên nhân. **Số Pod đang chạy và số Pod đủ sẵn sàng nhận lưu lượng là hai khái niệm khác nhau.**

## 5. Thành phần nào thực hiện những quyết định đó?

Kubernetes thường chia kiến trúc thành **control plane** và **worker nodes**.

### 5.1. Control plane

| Thành phần | Vai trò | Điểm cần lưu ý |
|---|---|---|
| `kube-apiserver` | Cửa vào Kubernetes API; tiếp nhận/kiểm tra các thay đổi và phục vụ truy vấn trạng thái | `kubectl` tương tác với API server, không điều khiển trực tiếp từng container |
| `etcd` | Kho key-value lưu dữ liệu trạng thái quan trọng của cluster | Cần bảo vệ quyền truy cập, sao lưu/khôi phục phù hợp khi tự quản trị |
| `kube-scheduler` | Tìm Node phù hợp cho Pod chưa được gán | Dựa vào requests, điều kiện lọc, affinity, taint/toleration và các ràng buộc khác |
| `kube-controller-manager` | Chạy nhiều controller, chẳng hạn Deployment liên quan đến ReplicaSet, Node và Job controllers | Các controller liên tục theo dõi và hòa giải trạng thái |
| `cloud-controller-manager` (khi có) | Tích hợp một số chức năng với hạ tầng cloud | Tùy môi trường, không phải cluster nào cũng cần hoặc dùng giống nhau |

Trong dịch vụ Kubernetes được nhà cung cấp quản lý, phần lớn control plane có thể do nhà cung cấp vận hành; nhóm ứng dụng vẫn chịu trách nhiệm với manifest, quyền, tài nguyên, chi phí và vận hành workload của mình.

### 5.2. Worker Node

| Thành phần | Vai trò |
|---|---|
| `kubelet` | Agent theo dõi Pod được gán cho Node; yêu cầu runtime tạo container và báo cáo trạng thái |
| Container runtime (như containerd, CRI-O) | Kéo image, tạo và quản lý vòng đời container theo yêu cầu |
| CNI và các thành phần mạng | Kết nối mạng Pod theo triển khai networking của cluster |
| `kube-proxy` hoặc cơ chế thay thế | Triển khai một phần việc chuyển tiếp lưu lượng Service; một số CNI dùng giải pháp khác, ví dụ dựa trên eBPF |

**Ranh giới trách nhiệm:** scheduler quyết định *đặt Pod ở đâu*; kubelet/runtime thực hiện *chạy nó tại Node đã chọn*; controller quyết định *cần bao nhiêu đối tượng và trạng thái của chúng phải ra sao*. Tách đúng ba vai trò này giúp đọc sự cố nhanh hơn.

## 6. Những đối tượng quan trọng và vấn đề chúng giải quyết

| Đối tượng/cơ chế | Khi nào dùng | Điều cần tránh hiểu nhầm |
|---|---|---|
| **Pod** | Đơn vị chạy một hoặc nhiều container cùng vòng đời | Pod riêng lẻ không tự bảo đảm số bản sao sau khi bị xóa |
| **ReplicaSet** | Duy trì số Pod thỏa selector | Với ứng dụng stateless, thường để Deployment quản lý ReplicaSet |
| **Deployment** | Quản lý phiên bản, số bản sao và rollout của ứng dụng thường không lưu trạng thái cục bộ | Deployment không tự xử lý an toàn việc di chuyển dữ liệu hay migration database |
| **Service** | Tạo địa chỉ truy cập logic ổn định tới các Pod phù hợp | Service không tạo Pod và không tự xác nhận ứng dụng xử lý nghiệp vụ đúng |
| **StatefulSet** | Workload cần danh tính Pod ổn định và thường cần lưu trữ ổn định | Không thay thế thiết kế replication/backup ở tầng database |
| **DaemonSet** | Chạy Pod theo các Node phù hợp, thường phục vụ agent log/monitoring/network | Không dùng để thay số bản sao tùy ý cho web API |
| **Job / CronJob** | Tác vụ hoàn thành một lần / tác vụ theo lịch | Khác dịch vụ chạy liên tục |
| **ConfigMap / Secret** | Truyền cấu hình và dữ liệu nhạy cảm theo đối tượng Kubernetes | Secret không mặc nhiên đồng nghĩa dữ liệu đã được mã hóa an toàn trong `etcd` |
| **PersistentVolumeClaim (PVC)** | Workload yêu cầu dung lượng lưu trữ, có thể được cấp qua StorageClass/CSI | Độ bền dữ liệu phụ thuộc backend, chính sách lưu trữ và backup |
| **ServiceAccount / RBAC** | Xác định danh tính workload và quyền truy cập Kubernetes API | Quyền cluster/API khác với quyền truy cập mạng hay quyền của ứng dụng |
| **HPA** | Điều chỉnh số bản sao workload theo metric | Không tự bổ sung Node và cần nguồn metric thích hợp |

### 6.1. Deployment, Pod và Service giải quyết ba vấn đề khác nhau

Ví dụ có ba Pod chạy cùng một API:

```mermaid
flowchart LR
    Client["Ứng dụng gọi API"] --> S["Service: api"]
    S --> P1["Pod api-1"]
    S --> P2["Pod api-2"]
    S --> P3["Pod api-3"]
    D["Deployment: replicas = 3"] --> RS["ReplicaSet"]
    RS -. "duy trì số Pod" .-> P1
    RS -. "duy trì số Pod" .-> P2
    RS -. "duy trì số Pod" .-> P3
```

- **Pod** là nơi mã ứng dụng thực thi.
- **Deployment** khai báo và quản lý cách tập Pod đó tồn tại, thay đổi số bản sao và cập nhật phiên bản.
- **Service** chọn Pod theo label, cung cấp một đích truy cập logic để client không phải biết Pod nào mới bị thay thế.

Service có nhiều kiểu. `ClusterIP` là lựa chọn thường gặp để truy cập nội bộ cluster; `NodePort` mở cổng trên Node; `LoadBalancer` yêu cầu tích hợp hạ tầng hỗ trợ bộ cân bằng tải bên ngoài. Để định tuyến HTTP theo hostname/đường dẫn, có thể dùng **Ingress** hoặc **Gateway API** với controller/implementation tương ứng. Việc tạo đối tượng Ingress hoặc Gateway đơn thuần không bảo đảm đã có bộ điều khiển thực thi.

DNS của Service thông thường có dạng `<service>.<namespace>.svc.cluster.local` (hậu tố domain có thể được cấu hình khác). Cùng namespace, Pod thường truy cập Service bằng tên ngắn, ví dụ `http://web`.

### 6.2. Scheduler và tài nguyên

Scheduler không đoán workload cần bao nhiêu tài nguyên: nó sử dụng **requests** và các ràng buộc do bạn khai báo để tìm Node phù hợp. Chẳng hạn:

```yaml
resources:
  requests:
    cpu: 100m       # 0,1 CPU
    memory: 64Mi
  limits:
    memory: 128Mi    # Vượt giới hạn bộ nhớ có thể bị OOMKilled
```

`requests` ảnh hưởng đến scheduling; `limits` đặt một số giới hạn khi chạy. Đơn vị `m` của CPU nghĩa là millicore: `1000m = 1` CPU. Giới hạn CPU nếu đặt quá thấp có thể gây throttling; giới hạn bộ nhớ nếu quá thấp có thể khiến container bị kết thúc. Requests thiếu thực tế dẫn đến đặt quá nhiều Pod lên một Node hoặc không tận dụng được tài nguyên.

Scheduler còn xem các yếu tố như `nodeSelector`, node affinity/anti-affinity, topology spread constraints, taint/toleration và yêu cầu volume. **Toleration cho phép Pod cân nhắc Node có taint phù hợp; tự nó không bắt buộc scheduler chọn Node đó.**

### 6.3. Networking và trạng thái sẵn sàng

Pod có IP riêng trong mạng cluster, nhưng IP có thể thay đổi khi Pod được tạo lại. Service dùng selector để tìm Pod và gắn với các endpoint phù hợp, thường được biểu diễn qua **EndpointSlice**. Một số yếu tố ảnh hưởng khả năng truy cập:

- **Readiness probe:** kiểm tra container đã sẵn sàng nhận lưu lượng chưa. Khi không đạt, Pod có thể bị loại khỏi các endpoint sẵn sàng của Service; readiness **không tự khởi động lại container**.
- **Liveness probe:** phát hiện container cần được khởi động lại. Cấu hình quá gắt có thể gây vòng lặp restart.
- **Startup probe:** dành thời gian khởi động cho ứng dụng chậm trước khi liveness/readiness tiếp tục đánh giá theo cơ chế của probe.
- **NetworkPolicy:** có thể hạn chế lưu lượng ingress/egress nếu CNI thực thi NetworkPolicy; việc tạo policy không có tác dụng như kỳ vọng nếu dataplane không hỗ trợ.

Không nên xem “Pod ở trạng thái `Running`” là đủ kết luận ứng dụng truy cập tốt. Hãy kiểm tra `READY`, endpoint, probe, DNS và log ứng dụng.

### 6.4. Lưu trữ, bảo mật và mở rộng

Container filesystem thường không phải nơi thích hợp để lưu dữ liệu cần tồn tại sau khi Pod bị thay thế. Với workload có trạng thái, ứng dụng thường cần volume/PVC và một backend lưu trữ hỗ trợ (thường thông qua CSI). Cơ chế volume **không tự bảo đảm** snapshot, backup, replication hay khôi phục sau sự cố; các khả năng này phụ thuộc giải pháp lưu trữ và quy trình vận hành.

RBAC giúp cấp quyền Kubernetes API theo nguyên tắc **đủ dùng** cho người dùng và ServiceAccount. Namespace hỗ trợ tổ chức và áp dụng chính sách, nhưng không phải ranh giới cách ly bảo mật mạnh theo mặc định. Secret cần được bảo vệ bằng RBAC, cấu hình mã hóa khi lưu trong `etcd` (nếu phù hợp), và giải pháp quản lý bí mật đáp ứng yêu cầu hệ thống; dữ liệu base64 trong YAML không phải mã hóa bảo mật.

**Horizontal Pod Autoscaler (HPA)** có thể thay đổi số Pod dựa trên CPU, memory hoặc metric tùy chỉnh/ngoài cluster. HPA dựa trên CPU utilization cần dữ liệu metric và các CPU requests phù hợp; nếu Node không còn chỗ, Pod mới có thể vẫn `Pending`. Cơ chế mở rộng Node (ví dụ Cluster Autoscaler hoặc giải pháp tương đương) là mảnh ghép khác và phụ thuộc hạ tầng.

## 7. Thực hành: từ YAML đến ứng dụng chạy trên cluster

### 7.1. Bối cảnh và điều kiện

Ta tạo một **Deployment chạy 3 bản sao NGINX** và một **Service ClusterIP**. Đây là workload stateless đơn giản để quan sát hành vi điều phối, không phải cấu hình production hoàn chỉnh.

Bạn cần:

- Cluster Kubernetes có ít nhất một Node đủ tài nguyên; kiểm tra ngữ cảnh hiện tại trước khi thao tác.
- `kubectl` đã cấu hình truy cập cluster, có quyền tạo Namespace, Deployment và Service.
- Công cụ `curl` hoặc trình duyệt trên máy chạy `kubectl` để kiểm tra HTTP.

Để tránh tác động môi trường khác, toàn bộ bài dùng Namespace riêng `kube-intro`. **Chỉ chạy lệnh xóa Namespace ở bước dọn dẹp nếu Namespace này do bạn tạo riêng cho bài thực hành.**

Kiểm tra ngữ cảnh và cluster:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes
```

Nếu ngữ cảnh trỏ tới cluster dùng chung hoặc production, hãy chuyển sang môi trường lab được cho phép trước khi tiếp tục.

### 7.2. Tạo manifest `demo.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: kube-intro
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: kube-intro
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: web-demo
  template:
    metadata:
      labels:
        app: web-demo
    spec:
      containers:
        - name: nginx
          image: nginx:1.28.0-alpine
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: kube-intro
spec:
  type: ClusterIP
  selector:
    app: web-demo
  ports:
    - name: http
      port: 80
      targetPort: http
```

**Giải mã manifest:**

| Trường | Ý nghĩa |
|---|---|
| `kind: Namespace` | Tạo phạm vi quản lý riêng cho lab |
| `kind: Deployment` và `replicas: 3` | Yêu cầu duy trì 3 Pod theo mẫu bên dưới |
| `selector.matchLabels` và `template.metadata.labels` | Xác định tập Pod Deployment quản lý; hai bên phải phù hợp |
| `strategy.rollingUpdate` | Cho phép tạo tối đa 1 Pod vượt số mong muốn trong lúc cập nhật và đặt mục tiêu không làm giảm số Pod available do rollout chủ động |
| `containers[].image` | Image mà runtime cần kéo; trong production nên dùng phiên bản được duy trì và có thể pin digest |
| `readinessProbe` | Báo Pod sẵn sàng khi endpoint HTTP `/` đáp ứng thành công |
| `resources.requests` | Cơ sở để scheduler tính tài nguyên cần dành cho Pod |
| `Service.spec.selector` | Chọn các Pod có nhãn `app: web-demo` |
| `Service.spec.ports` | Service nhận cổng 80 và chuyển đến cổng có tên `http` của Pod |

Tham số `maxUnavailable: 0` giúp giữ mục tiêu số bản sao sẵn sàng khi **rolling update**, nhưng không bảo đảm không gián đoạn nếu Node, mạng, ứng dụng hoặc cluster gặp sự cố. Ví dụ giới hạn cho riêng container, chưa có yêu cầu về TLS, RBAC ứng dụng, NetworkPolicy, PodDisruptionBudget, autoscaling hay quản lý log sản xuất.

### 7.3. Áp dụng và quan sát trạng thái

```bash
# Kiểm tra manifest qua API server trước khi ghi
kubectl apply --dry-run=server -f demo.yaml

# Tạo/cập nhật các đối tượng khai báo
kubectl apply -f demo.yaml

# Xem Deployment, ReplicaSet, Pod và Service
kubectl -n kube-intro get deployments,replicasets,pods,services -o wide

# Chờ Deployment hoàn thành rollout trong thời gian giới hạn
kubectl -n kube-intro rollout status deployment/web --timeout=120s

# Xem endpoint được tạo cho Service
kubectl -n kube-intro get endpointslices \
  -l kubernetes.io/service-name=web
```

Sau khi image tải thành công và đủ tài nguyên, kết quả thường thấy là Deployment có `READY 3/3`; có 3 Pod tương ứng và Service tên `web` có `ClusterIP`. Số lượng Pod được tạo tạm thời trong lúc rollout có thể khác 3 vì cấu hình `maxSurge`.

Nếu server-side dry-run không hoạt động do quyền hoặc admission đặc thù, hãy kiểm tra lỗi trước khi áp dụng; không bỏ qua dấu hiệu thao tác nhầm cluster.

### 7.4. Gọi ứng dụng thông qua Service

Trong một terminal:

```bash
kubectl -n kube-intro port-forward service/web 8080:80
```

Trong terminal khác:

```bash
curl -i http://localhost:8080/
```

Nếu thành công, bạn sẽ nhận phản hồi HTTP từ NGINX. `port-forward` tạo đường hầm thử nghiệm từ máy đang chạy `kubectl` vào tài nguyên trong cluster; nó **không** phải cách công bố dịch vụ Internet/production. Nhấn `Ctrl+C` để đóng đường hầm.

**Tư duy kết nối:** client gọi `Service/web`, còn Service chọn các Pod theo label và tình trạng endpoint. Vì vậy việc thay Pod không buộc client phải cập nhật IP của Pod.

### 7.5. Quan sát khả năng tự phục hồi của Deployment

Liệt kê Pod, chọn một tên thực tế rồi xóa **chỉ Pod trong lab**:

```bash
kubectl -n kube-intro get pods -l app=web-demo
kubectl -n kube-intro delete pod <ten-pod-trong-lab>
kubectl -n kube-intro get pods -l app=web-demo -w
```

Thay `<ten-pod-trong-lab>` bằng một tên trả về ở lệnh đầu. Bạn sẽ thấy Pod bị xóa và một Pod mới được tạo để đưa số bản sao về 3. Bản sao mới có thể có tên/IP/Node khác. Đây là hoạt động của **ReplicaSet/Deployment controller** kết hợp với scheduler và kubelet.

Lưu ý: `kubectl delete pod` trong thí nghiệm là cách tạo ra chênh lệch có chủ đích; đừng dùng việc xóa Pod làm cơ chế sửa lỗi chung khi chưa xem nguyên nhân. Nếu Pod liên tục lỗi do cấu hình, việc tạo Pod mới có thể lặp lại cùng lỗi.

### 7.6. Cập nhật phiên bản và quay lại khi cần

Thay đổi image từ bản NGINX Alpine sang bản NGINX cùng phiên bản trên nền khác để tạo một lần rollout quan sát được:

```bash
kubectl -n kube-intro set image deployment/web nginx=nginx:1.28.0
kubectl -n kube-intro rollout status deployment/web --timeout=120s
kubectl -n kube-intro rollout history deployment/web
kubectl -n kube-intro get pods -l app=web-demo -o wide
```

Deployment cập nhật mẫu Pod, tạo ReplicaSet cho revision mới và tiến hành thay thế Pod theo rolling update. Chạy thêm `kubectl -n kube-intro describe deployment web` để xem sự kiện nếu rollout chậm.

Thử hoàn tác:

```bash
kubectl -n kube-intro rollout undo deployment/web
kubectl -n kube-intro rollout status deployment/web --timeout=120s
```

**Rollback Deployment chỉ khôi phục mẫu Pod của revision**, không tự hoàn tác dữ liệu đã ghi, migration schema, cấu hình ngoại vi hay thay đổi ở dịch vụ khác. Với hệ thống có trạng thái, chiến lược cập nhật cần kiểm tra khả năng tương thích ngược và có kế hoạch khôi phục riêng.

### 7.7. Thay đổi quy mô bằng tay

```bash
kubectl -n kube-intro scale deployment/web --replicas=5
kubectl -n kube-intro rollout status deployment/web --timeout=120s
kubectl -n kube-intro get pods -l app=web-demo
```

Nếu cluster đủ chỗ, Deployment tiến tới 5 bản sao. Nếu thiếu tài nguyên, một số Pod có thể `Pending`. Câu lệnh `scale` là ví dụ thay đổi thủ công; với HPA đang điều khiển cùng workload, HPA có thể tiếp tục điều chỉnh số replica theo metric và chính sách của nó.

### 7.8. Dọn dẹp môi trường lab

Chỉ xóa khi chắc chắn Namespace `kube-intro` là Namespace được dành riêng cho bài này và không chứa tài nguyên của người khác:

```bash
kubectl delete namespace kube-intro
```

Lệnh xóa Namespace sẽ xóa toàn bộ tài nguyên nằm trong namespace theo vòng đời xóa Kubernetes; hãy kiểm tra đúng context và phạm vi trước khi chạy.

## 8. Khi có sự cố: Kubernetes cố gắng làm gì và bạn phải kiểm tra gì?

### 8.1. Bốn tình huống thường gặp

**Tình huống A — Một Pod của Deployment bị xóa.** Controller phát hiện số bản sao thiếu, tạo Pod thay thế. Nếu Pod được scheduler gán vào Node phù hợp và container khởi động thành công, mức sẵn sàng phục hồi. Đây là ví dụ rõ nhất của cơ chế duy trì trạng thái mong muốn.

**Tình huống B — Node bị mất kết nối.** Control plane có thể đánh dấu Node không sẵn sàng và, sau các quy trình phát hiện/eviction phù hợp, tạo khả năng thay thế Pod do controller quản lý ở Node khác. Thời gian và kết quả phụ thuộc cấu hình cluster, loại workload, tài nguyên còn lại và lưu trữ. Dữ liệu chỉ nằm trên đĩa cục bộ của Node hỏng không tự trở lại nhờ tạo Pod khác.

**Tình huống C — Image không tồn tại hoặc ứng dụng khởi động rồi thoát.** Pod có thể báo `ErrImagePull`/`ImagePullBackOff` hoặc `CrashLoopBackOff`. Kubernetes thử tải/chạy lại theo chính sách và cơ chế backoff, nhưng không thể sửa tag sai, credentials registry, cổng cấu hình sai hoặc bug ứng dụng. Người vận hành phải điều tra nguyên nhân gốc.

**Tình huống D — Pod chạy nhưng client không gọi được Service.** Có thể Pod chưa đạt readiness, selector của Service sai, ứng dụng không lắng nghe đúng cổng, EndpointSlice không có endpoint sẵn sàng hoặc chính sách mạng chặn kết nối. Chỉ nhìn số bản sao Deployment sẽ bỏ sót vấn đề này.

### 8.2. Quy trình đọc triệu chứng

Thực hiện theo hướng từ đối tượng tổng quát tới nguyên nhân cụ thể:

```bash
# 1. Xem trạng thái và vị trí Pod
kubectl -n kube-intro get deployment,replicaset,pod,service -o wide

# 2. Xem điều kiện, lịch sử sự kiện và mô tả Pod
kubectl -n kube-intro describe deployment web
kubectl -n kube-intro describe pod <ten-pod>
kubectl -n kube-intro get events --sort-by=.metadata.creationTimestamp

# 3. Đọc log hiện tại hoặc lần container trước (nếu đã restart)
kubectl -n kube-intro logs <ten-pod> -c nginx --tail=100
kubectl -n kube-intro logs <ten-pod> -c nginx --previous --tail=100

# 4. Kiểm tra selector và endpoint của Service
kubectl -n kube-intro describe service web
kubectl -n kube-intro get endpointslices \
  -l kubernetes.io/service-name=web
```

`--previous` chỉ có ý nghĩa khi container có lần chạy trước để lấy log; nếu chưa có lần chạy trước, lệnh có thể báo không có log. Với lỗi quyền truy cập Kubernetes API, kiểm tra RBAC theo danh tính hiện hành, ví dụ `kubectl -n kube-intro auth can-i get pods`.

| Triệu chứng | Cần xem đầu tiên | Hướng xử lý dựa trên bằng chứng |
|---|---|---|
| Pod `Pending` | `describe pod`, Events, resource requests, taint/affinity, PVC | Điều chỉnh requests/ràng buộc hoặc bổ sung tài nguyên/volume phù hợp |
| `ImagePullBackOff` | Tên image/tag, registry, imagePullSecrets, sự kiện | Sửa image tồn tại và quyền kéo image; kiểm tra mạng tới registry |
| `CrashLoopBackOff` | Log hiện tại/trước, lệnh khởi động, biến môi trường, probe, OOM | Sửa lỗi ứng dụng/cấu hình; điều chỉnh probe và resource dựa trên nguyên nhân |
| Pod `Running` nhưng `READY 0/1` | Readiness probe và endpoint HTTP | Kiểm tra ứng dụng thực sự lắng nghe và trả trạng thái hợp lệ |
| Service không có endpoint phù hợp | Service selector, label Pod, readiness, EndpointSlice | Sửa selector/label hoặc vấn đề sẵn sàng |
| Rollout đứng yên | `rollout status`, `describe deployment`, Events, quota, request | Xác minh revision mới có Pod sẵn sàng và có đủ tài nguyên |
| Một Node hết chỗ | `kubectl describe node`, requests của các Pod, tình trạng capacity | Tối ưu requests, phân bố Pod hoặc mở rộng Node theo chính sách cluster |

**Tránh sửa triệu chứng bằng cách tăng số bản sao vô hạn.** Nếu tất cả Pod đều khởi động lỗi do image/config hoặc database bên ngoài không truy cập được, mở rộng Pod chỉ nhân rộng lỗi và tiêu tốn thêm tài nguyên.

## 9. Những nguyên tắc giúp vận hành Kubernetes an toàn

Kubernetes giúp tự động hóa, nhưng cần tiêu chuẩn vận hành rõ ràng để automation đem lại kết quả mong muốn.

1. **Quản lý manifest có phiên bản.** Đưa YAML/Helm/Kustomize và thay đổi cấu hình vào quy trình review, CI/CD hoặc GitOps. Dùng `kubectl diff` và server-side dry-run khi phù hợp để xem khác biệt trước khi áp dụng.
2. **Kiểm tra cluster và namespace.** Đọc `kubectl config current-context` và chỉ định `-n <namespace>` rõ ràng trước khi sửa hoặc xóa tài nguyên; ưu tiên môi trường lab để thử nghiệm.
3. **Thiết lập requests, probes và chiến lược rollout.** Không xem số replica là bảo đảm tính sẵn sàng; theo dõi thực tế `readyReplicas`, thời gian khởi động và các ngưỡng latency/error.
4. **Giảm quyền và đường truy cập.** Dùng RBAC ít quyền nhất, ServiceAccount riêng khi phù hợp, giới hạn mạng bằng NetworkPolicy có backend hỗ trợ, xử lý Secret đúng chuẩn; tránh cấp quyền cluster-admin cho mọi workload.
5. **Bảo vệ dữ liệu.** Xác định workload stateless hay stateful; thiết kế PVC, backup, khôi phục, kiểm thử migration và mục tiêu RPO/RTO nếu ứng dụng lưu dữ liệu quan trọng.
6. **Quản lý dung lượng và autoscaling.** HPA chỉ làm tăng/giảm Pod; khi workload tăng nhanh, còn phải theo dõi sức chứa Node, quota, chi phí và phụ thuộc như database.
7. **Có khả năng quan sát.** Thu thập log, metric, event và trace phù hợp; đặt cảnh báo theo tác động tới người dùng, chẳng hạn tỷ lệ lỗi, latency, Pod không sẵn sàng và rollout thất bại.
8. **Kiểm thử sự cố và cập nhật.** Chọn chiến lược rolling update, readiness, ngân sách gián đoạn tự nguyện (PodDisruptionBudget khi cần), và diễn tập khôi phục; PDB không ngăn được mọi sự cố bất ngờ.

Đặc biệt, các giới hạn `maxUnavailable`, PodDisruptionBudget hay nhiều replica không thay thế thiết kế ứng dụng chịu lỗi: request đang xử lý, session, kết nối database, shutdown graceful và dữ liệu vẫn phải được ứng dụng xử lý đúng.

## 10. Chọn Kubernetes khi nào và tránh kỳ vọng gì?

| Bối cảnh | Đánh giá |
|---|---|
| Một ứng dụng thử nghiệm, một máy, ít thay đổi | Một cách triển khai đơn giản thường đủ, dễ học và dễ vận hành |
| Nhiều API/worker, cần triển khai lặp lại và mở rộng độc lập | Kubernetes có lợi nhờ Deployment, Service và scheduling chung |
| Nhiều Node, cần tự thay thế workload và phân bổ lại khi Node lỗi | Cluster cùng controller/scheduler giúp giảm thao tác thủ công |
| Tổ chức cần giới hạn tài nguyên, phân quyền và chuẩn hóa triển khai giữa các nhóm | Namespace, quota, RBAC và các policy hỗ trợ quản trị, nhưng cần cấu hình có chủ đích |
| Workload database quan trọng, cần tính nhất quán/durability cao | Có thể chạy trên Kubernetes, song phải đánh giá operator, storage, backup và năng lực vận hành; dịch vụ database được quản lý có thể phù hợp hơn |

Những điều **không nên mặc định**:

- Kubernetes tự bảo đảm zero downtime: **không**; còn phụ thuộc tài nguyên, cấu hình probe, rollout, mạng và ứng dụng.
- Tăng replica sẽ luôn làm tăng năng lực xử lý: **không** nếu nghẽn ở database, tài nguyên Node, quota hoặc một phụ thuộc bên ngoài.
- Tạo Service là Internet tự truy cập được: **không**; `ClusterIP` thường chỉ dành cho mạng nội bộ cluster.
- Chạy được Pod nghĩa là dữ liệu sẽ sống sót khi Node hỏng: **không**; cần thiết kế lưu trữ và sao lưu.
- Namespace mặc định tạo ranh giới bảo mật tương đương cluster riêng: **không**; phải bổ sung chính sách và kiểm soát phù hợp.
- Kubernetes tự tạo pipeline CI/CD hoặc hệ thống quan sát tập trung: **không**; cần tích hợp công cụ và quy trình phù hợp.

## 11. Tình huống tổng hợp: lượng truy cập tăng, một Node gặp sự cố

Hãy áp dụng mô hình đã học vào một API đặt hàng có `replicas: 3` và Service `orders-api`:

**Giai đoạn bình thường:** Deployment giữ 3 Pod đủ điều kiện. Service cung cấp tên truy cập cho các thành phần nội bộ. Scheduler trải Pod lên các Node tùy requests và ràng buộc được khai báo; nếu cần chống việc dồn cả 3 bản sao vào một miền lỗi, nhóm phải cấu hình thêm topology spread/anti-affinity phù hợp.

**Khi lượng truy cập tăng:** HPA (nếu được cài đặt và có metric) có thể tăng mục tiêu lên 6 Pod. ReplicaSet tạo Pod mới, scheduler tìm Node. Nếu capacity đủ, các Pod trở nên sẵn sàng và tham gia endpoint của Service. Nếu không đủ, Pod chờ ở `Pending`; HPA không tự biến Pod đó thành `Running`.

**Khi một Node mất kết nối:** Một số Pod có thể ngừng phục vụ. Các thành phần Kubernetes phát hiện tình huống theo cơ chế và thời gian cấu hình. Controller có thể đưa workload tiến về số bản sao mong muốn trên các Node còn khả dụng. Readiness và hệ thống endpoint giúp tránh chuyển lưu lượng tới các Pod không được đánh dấu sẵn sàng, nhưng người dùng vẫn có thể gặp lỗi trong khoảng chuyển tiếp.

**Khi triển khai bản API mới:** Deployment thay dần Pod theo chiến lược cập nhật. Nếu Pod mới không vượt qua readiness, rollout có thể bị kẹt. Kỹ sư xem Events/log, sửa manifest hoặc hoàn tác revision; đồng thời xem dữ liệu và phụ thuộc trước khi quyết định rollback.

Qua tình huống này, có thể phân biệt bốn trách nhiệm:

1. **Deployment/ReplicaSet:** cần bao nhiêu bản sao và thay đổi phiên bản thế nào?
2. **Scheduler/Node/kubelet:** Pod có chỗ chạy và thực sự chạy được không?
3. **Service/endpoint/network:** request có đi tới bản sao phù hợp không?
4. **Application/operations:** request có được xử lý đúng, dữ liệu còn an toàn và người dùng có trải nghiệm tốt không?

Kubernetes chủ yếu giải quyết ba lớp đầu bằng các cơ chế điều phối và chính sách. Lớp thứ tư cần thiết kế ứng dụng, dữ liệu, quan sát và quy trình vận hành cùng phối hợp.

## 12. Thuật ngữ cần nhớ và hướng học tiếp

| Thuật ngữ | Cách nhớ nhanh |
|---|---|
| **Declarative configuration** | Mô tả đích cần đạt thay vì viết từng lệnh tác động thủ công |
| **Desired state / observed state** | Điều mong muốn / điều hệ thống đang quan sát |
| **Reconciliation loop** | Vòng điều khiển liên tục giảm chênh lệch giữa hai trạng thái |
| **Control plane / Node** | Phần đưa ra/quản lý quyết định / nơi thực thi Pod |
| **Pod / Deployment / Service** | Nơi chạy container / quản lý vòng đời bản sao / địa chỉ truy cập logic |
| **Scheduler / kubelet** | Chọn Node / vận hành Pod tại Node |
| **Readiness / liveness** | Đã sẵn sàng nhận lưu lượng / cần khởi động lại container hay chưa |
| **PVC / RBAC / HPA** | Yêu cầu lưu trữ / phân quyền API / tự thay đổi số bản sao theo metric |

**Tự kiểm tra sau thực hành:**

- Vì sao xóa một Pod do Deployment quản lý thường dẫn tới Pod mới, trong khi xóa một Pod độc lập không có controller quản lý lại không có bảo đảm đó?
- Nếu Deployment ghi `replicas: 5` nhưng chỉ có `readyReplicas: 2`, bạn sẽ xem những đối tượng và tín hiệu nào trước?
- Tại sao một Service có tên DNS ổn định vẫn có thể không có endpoint để phục vụ?
- HPA đã yêu cầu thêm Pod mà chúng vẫn `Pending`: cần kiểm tra cơ chế điều phối nào?
- Trường hợp nào Kubernetes giúp tự động phục hồi workload nhưng **không** phục hồi được dữ liệu?

Điểm cốt lõi của bài: **Kubernetes tổ chức quá trình đưa các workload container về trạng thái mong muốn trên một cluster biến động**. Pod là đơn vị thực thi; Deployment quản lý bản sao và phiên bản; Service ổn định đường truy cập; scheduler, kubelet và các controller phối hợp qua Kubernetes API để biến khai báo thành hoạt động thực tế. Các chủ đề networking, lưu trữ, scheduling, RBAC và autoscaling tiếp tục mở rộng mô hình đó để vận hành hệ thống có kiểm soát.
