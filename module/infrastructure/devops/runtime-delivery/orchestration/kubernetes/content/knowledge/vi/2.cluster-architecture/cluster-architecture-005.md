# kubelet và việc duy trì container trên từng node

## Mục tiêu bài học

Trong một cụm Kubernetes, control plane nhận yêu cầu triển khai, scheduler chọn nơi đặt Pod, nhưng **kubelet trên từng Node** mới là thành phần theo dõi Pod đã được gán và phối hợp với container runtime để chạy workload. Hiểu kubelet giúp giải thích tại sao container bị khởi động lại, Pod vẫn `Running` dù ứng dụng chưa sẵn sàng, Node chuyển `NotReady` hoặc Pod không thể khởi động do image, volume và tài nguyên.

Sau bài này, bạn có thể:

- Mô tả vị trí của kubelet trong kiến trúc cụm và phân biệt kubelet với scheduler, controller, container runtime và kube-proxy.
- Giải thích cách kubelet nhận PodSpec, thực hiện vòng đồng bộ Pod, yêu cầu tạo Pod sandbox/container qua CRI, theo dõi và báo cáo trạng thái về Kubernetes API.
- Phân biệt **restart container trong cùng Pod** với **tạo Pod mới do controller**, cũng như hiểu giới hạn tự phục hồi khi Node mất kết nối.
- Đọc `restartPolicy`, `containerStatuses`, `restartCount`, probe, các phase và condition liên quan đến sức khỏe Pod.
- Giải thích tác động của CPU/memory requests và limits, lỗi image, volume, CNI/CSI, áp lực tài nguyên và việc kết thúc container.
- Thực hành quan sát kubelet duy trì container và sử dụng `kubectl` để chẩn đoán từ Pod đến Node theo nguyên tắc trạng thái mong muốn.

**Phạm vi:** Bài thuộc chương *Kiến trúc cụm* của module Kubernetes, gắn với vận hành Pod, Deployment, Service, networking, lưu trữ, scheduling, RBAC và autoscaling. Nội dung tập trung vào kubelet và các tương tác sát Node; những controller khác được giới thiệu để làm rõ ranh giới trách nhiệm. Phần thực hành sử dụng cluster lab đã được cấp quyền, không yêu cầu sửa cấu hình kubelet thật.

## 1. Kubelet là gì và chạy ở đâu?

**Kubelet** là một agent của Kubernetes chạy trên mỗi Node được quản lý, chịu trách nhiệm bảo đảm những container thuộc **Pod được giao cho Node đó** được thiết lập và vận hành theo PodSpec, trong phạm vi điều kiện của máy. Kubelet giao tiếp với Kubernetes API, container runtime và các thành phần cung cấp mạng, lưu trữ; nó cũng báo cáo trạng thái Pod và Node cho control plane.

Một Node thường có các thành phần sau:

```mermaid
flowchart TB
    API["kube-apiserver<br/>Lưu PodSpec, tiếp nhận status"] <-->|"Watch Pod, cập nhật Pod/Node status"| K["kubelet trên Worker Node"]
    K -->|"CRI"| R["Container runtime<br/>containerd / CRI-O"]
    R --> P["Pod sandbox và các container"]
    R -.-> N["CNI plugin<br/>Cấu hình mạng Pod"]
    K --> V["Volume manager / CSI<br/>Gắn và mount volume"]
    K --> Probe["Probe manager<br/>Readiness, liveness, startup"]
    K --> NM["Theo dõi Node<br/>Tài nguyên, trạng thái, áp lực"]
    Probe -.-> P
    V -.-> P
    NM -.-> K
```

Sơ đồ biểu diễn **quan hệ khái niệm**. Từng runtime, CNI hoặc CSI có thể bố trí tiến trình khác nhau tùy bản phân phối Kubernetes; chẳng hạn việc gọi CNI thường diễn ra qua container runtime hoặc thành phần mạng tương ứng. Kubelet không trực tiếp thực hiện mọi thao tác ở mức kernel.

| Thành phần | Quyết định/thực hiện điều gì? | Điều không nên nhầm lẫn |
|---|---|---|
| **kube-apiserver** | Cổng API lưu/đọc đối tượng và nhận cập nhật trạng thái | Không phải agent khởi chạy container trên Node |
| **kube-scheduler** | Chọn Node cho Pod chưa được gán, theo tài nguyên và ràng buộc | Không tự chạy container hoặc sửa lỗi image |
| **Deployment/ReplicaSet controller** | Duy trì số bản sao, mẫu Pod và rollout ở cấp workload | Không restart trực tiếp tiến trình trong container |
| **kubelet** | Thực thi và theo dõi Pod đã được gán cho Node; vận hành vòng đồng bộ cục bộ | Không tự quyết định số replica Deployment hay Node đặt Pod |
| **Container runtime** | Tải image, tạo/dừng container và Pod sandbox qua giao diện CRI | Không quản lý trực tiếp mong muốn của Deployment |
| **CNI / CSI** | Hỗ trợ kết nối mạng và lưu trữ Pod theo khả năng cluster | Không thay thế cơ chế lập lịch hoặc controller |
| **kube-proxy / triển khai Service dataplane** | Tham gia chuyển tiếp lưu lượng Service, tùy giải pháp mạng | Không kiểm tra liveness để restart container |

Một câu ghi nhớ: **scheduler chọn nơi Pod sẽ chạy; kubelet vận hành Pod trên Node đã chọn; controller quyết định cần bao nhiêu Pod; runtime tạo và quản lý container theo yêu cầu.**

## 2. Từ Deployment đến container: kubelet nhận việc ở bước nào?

Giả sử bạn áp dụng một Deployment:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: orders-api
  template:
    metadata:
      labels:
        app: orders-api
    spec:
      containers:
        - name: api
          image: example.invalid/orders-api:2.0
```

Đoạn trên minh họa cấu trúc, **image không tồn tại để chạy thật**. Trong một cluster hoạt động bình thường, luồng tổng quát:

1. `kubectl` gửi Deployment đến Kubernetes API.
2. Deployment controller tạo/điều chỉnh ReplicaSet; ReplicaSet controller tạo các đối tượng Pod từ mẫu.
3. Scheduler xem xét các Pod chưa gán Node và chọn Node phù hợp theo `requests` cùng các ràng buộc khác. Kết quả gán được lưu qua API, thể hiện ở `Pod.spec.nodeName`.
4. **Kubelet trên Node được chọn** nhận ra Pod thuộc trách nhiệm của mình thông qua việc theo dõi API và đưa Pod vào quy trình đồng bộ.
5. Kubelet phối hợp chuẩn bị volume và yêu cầu container runtime thiết lập môi trường chạy, bao gồm Pod sandbox, image, container và mạng theo cấu hình.
6. Kubelet theo dõi tiến trình, thực hiện các probe đã khai báo, quản lý việc khởi động lại khi cần và cập nhật trạng thái Pod về API.
7. Các controller và thành phần liên quan đọc trạng thái mới; Service có thể sử dụng các endpoint sẵn sàng để phân phối lưu lượng.

```mermaid
sequenceDiagram
    participant U as kubectl / hệ thống CD
    participant A as kube-apiserver
    participant C as Deployment / ReplicaSet controllers
    participant S as Scheduler
    participant K as kubelet tại Node
    participant R as Container runtime
    U->>A: Ghi Deployment spec
    A-->>C: Deployment / Pod events
    C->>A: Tạo ReplicaSet và Pod
    A-->>S: Pod chưa có Node
    S->>A: Gán Pod cho Node
    A-->>K: PodSpec được gán
    K->>R: Tạo Pod sandbox, container qua CRI
    R-->>K: Container đang chạy / trạng thái
    K->>A: Pod status, readiness, sự kiện
    A-->>C: Thông tin quan sát mới
```

Luồng này **bất đồng bộ**, các hành động có thể chậm, retry hoặc lỗi. Một lệnh `kubectl apply` thành công chứng minh API đã chấp nhận thay đổi, chưa chứng minh kubelet đã tạo và khởi chạy container.

### `spec.nodeName` không phải là quyết định của kubelet

Khi Pod có `spec.nodeName: worker-2`, kubelet của `worker-2` có trách nhiệm xử lý Pod đó. Kubelet không tự chuyển Pod sang máy khác nếu Node quá tải, mất mạng hoặc hỏng đĩa. Nếu cần một Pod thay thế trên Node khác, thường phải có quá trình điều khiển từ các thành phần cấp cluster và một Pod mới được scheduler gán lại.

Vì vậy, khi Pod `Pending`, hãy phân biệt:

- **Chưa có `spec.nodeName`:** thường cần điều tra scheduling, tài nguyên hoặc các ràng buộc của Pod.
- **Đã có `spec.nodeName` nhưng chưa chạy:** cần xem kubelet/Node, khả năng kéo image, runtime, CNI, CSI, volume, secret hoặc cấu hình Pod.

Đây là cách chia bước chẩn đoán rất hữu ích: **vướng trước khi kubelet nhận Pod** hay **vướng trong lúc kubelet thực thi Pod**.

## 3. Vòng đồng bộ Pod của kubelet

Kubelet không chỉ chạy một lần khi Pod xuất hiện. Nó liên tục theo dõi Pod được giao, trạng thái runtime và thay đổi liên quan, sau đó đối chiếu và thực hiện hành động cần thiết. Ta có thể diễn giải vòng đồng bộ cục bộ (*Pod sync/reconciliation*) như sau:

```mermaid
flowchart TD
    W["PodSpec / thay đổi từ API<br/>và thông tin trạng thái runtime"] --> L["kubelet xử lý Pod cần đồng bộ"]
    L --> V{"Volume, image,<br/>sandbox và điều kiện đã phù hợp?"}
    V -->|Chưa| Setup["Chuẩn bị volume / image / sandbox<br/>theo thứ tự phù hợp"]
    Setup --> B["Đồng bộ container<br/>qua CRI"]
    V -->|Rồi| B
    B --> C{"Container cần được<br/>tạo, khởi động lại hay kết thúc?"}
    C -->|Có| Act["Yêu cầu runtime hành động<br/>theo PodSpec / restartPolicy"]
    C -->|Không| Check["Kiểm tra probe, trạng thái"]
    Act --> Check
    Check --> Report["Báo Pod status và sự kiện<br/>về API khi cần"]
    Report --> Retry["Tiếp tục quan sát, xử lý sự kiện<br/>hoặc đồng bộ lại"]
    Retry --> L
```

Đây là mô hình để học, **không phải mã nguồn hay thứ tự nội bộ chính xác của mọi phiên bản kubelet**. Kubelet sử dụng nhiều thành phần/manager và cơ chế thông báo sự kiện khác nhau để đồng bộ Pod; không có một vòng lặp duy nhất phải làm mọi bước tuần tự như sơ đồ.

### 3.1. “Duy trì container” nghĩa là duy trì những gì?

Đối với Pod được giao, kubelet cố gắng thực hiện các yêu cầu liên quan:

1. Xác nhận Pod còn thuộc Node và có cần được tạo/chạy/đóng theo PodSpec không.
2. Chuẩn bị thư mục, tài nguyên và volume cần thiết.
3. Phối hợp runtime thiết lập Pod sandbox và mạng tương ứng.
4. Kéo image nếu chưa có hoặc theo `imagePullPolicy`, rồi tạo container với lệnh, biến môi trường, mounts, ports, security context phù hợp.
5. Khởi động init container theo quy tắc của loại container đó trước các container ứng dụng; quản lý các container hỗ trợ nếu có.
6. Theo dõi trạng thái container và thực hiện khởi động lại theo `restartPolicy` khi điều kiện áp dụng.
7. Thực hiện startup/readiness/liveness probe và cập nhật trạng thái có liên quan.
8. Khi Pod cần kết thúc, điều phối quá trình dừng container, tháo gắn tài nguyên và báo trạng thái theo khả năng của Node.

Kubelet quản lý các container của **Pod mà nó có trách nhiệm**, không tự động nhận mọi container bất kỳ do người vận hành chạy trực tiếp bằng container runtime trên máy.

### 3.2. “Giữ đúng PodSpec” khác với “ứng dụng hoạt động tốt”

Kubelet có thể kiểm tra container đang chạy và liveness probe thành công, nhưng không tự biết các giao dịch đơn hàng có được lưu đúng vào database hay không. Nếu probe chỉ trả HTTP 200 trong khi ứng dụng xử lý đơn hàng lỗi, Pod vẫn có thể được báo Ready.

Muốn hệ thống tự phản ứng tốt, ứng dụng phải có:

- Probe phản ánh đúng khả năng khởi động, sống và sẵn sàng phục vụ.
- Log/metric/tracing có ý nghĩa để điều tra lỗi nghiệp vụ.
- Cách xử lý tín hiệu dừng, đóng kết nối và khôi phục dữ liệu an toàn.

Kubelet cung cấp cơ chế thực thi và tín hiệu ở tầng Node/Pod; tính đúng đắn nghiệp vụ vẫn thuộc về ứng dụng và kiến trúc hệ thống.

## 4. Kubelet giao tiếp với container runtime qua CRI

Kubernetes sử dụng **Container Runtime Interface (CRI)** để kubelet làm việc với runtime tương thích, ví dụ containerd hoặc CRI-O. CRI cho phép kubelet yêu cầu các thao tác như tạo/dừng Pod sandbox, tải image, tạo/khởi chạy/dừng container, lấy trạng thái và danh sách container.

### 4.1. Pod sandbox là gì?

Trước khi tạo các container ứng dụng, runtime thường chuẩn bị **Pod sandbox**: môi trường dùng để gắn kết những tài nguyên được chia sẻ ở cấp Pod, đặc biệt là network namespace. Một số runtime dùng container hạ tầng thường được gọi là *pause container* để giữ namespace mạng của Pod. Những container ứng dụng trong cùng Pod có thể dùng chung địa chỉ IP Pod và giao tiếp qua `localhost`; chúng có filesystem riêng ngoại trừ những volume được mount chung.

Một Pod có hai container web và sidecar:

```mermaid
flowchart TB
    P["Pod: IP 10.244.x.y<br/>Network namespace chung"] --> C1["Container web<br/>cổng 8080"]
    P --> C2["Container sidecar<br/>cổng 9090"]
    P --> Vol["Volume được khai báo dùng chung"]
    C1 -. "localhost:9090" .-> C2
    C1 --> Vol
    C2 --> Vol
```

Điều này cũng giải thích tại sao **hai container trong cùng Pod không thể cùng lắng nghe một cổng TCP trên cùng địa chỉ IP**, trừ khi chúng dùng địa chỉ/thiết lập phù hợp để tránh xung đột.

### 4.2. Mạng và lưu trữ liên quan đến kubelet

Kubelet không tự đảm nhận toàn bộ gói mạng. Việc thiết lập mạng Pod thường cần runtime và plugin tuân theo CNI hoặc giải pháp tích hợp mạng tương đương. Khi CNI lỗi, Pod có thể không tạo được sandbox dù image và spec đều hợp lệ.

Với lưu trữ, kubelet phối hợp các thành phần quản lý volume trên Node. Tùy loại volume và driver CSI, các bước có thể bao gồm attach ở cấp điều khiển và stage/publish/mount ở cấp Node. Một PVC chưa được bind hoặc volume không mount được có thể khiến container chưa khởi chạy. **Kubelet không thể tự sửa backend lưu trữ bị mất dữ liệu hay tạo volume ngoài khả năng của storage class/driver.**

### 4.3. Khi nào kubelet kéo image?

Kubelet yêu cầu runtime bảo đảm image cần thiết hiện diện. Hành vi phụ thuộc `imagePullPolicy` và tình trạng image trên Node. Ví dụ:

| Chính sách | Ý nghĩa |
|---|---|
| `Always` | Kubelet yêu cầu runtime kiểm tra/kéo image theo cơ chế registry/cache thích hợp trước khi chạy; layer đã có có thể được tái sử dụng |
| `IfNotPresent` | Dùng image cục bộ nếu đã hiện diện, nếu chưa thì kéo |
| `Never` | Chỉ dùng image sẵn trên Node; không tự kéo từ registry |

Image tag `:latest` thường làm mặc định của `imagePullPolicy` thành `Always` khi đối tượng được tạo; các giá trị mặc định có thể được xác định tại thời điểm tạo và không nhất thiết tự đổi khi tag image thay đổi về sau. Để triển khai có thể lặp lại, nên dùng tag phiên bản rõ ràng và cân nhắc pin digest.

Nếu image không tồn tại, thông tin đăng nhập registry sai hoặc đường mạng tới registry không hoạt động, Pod có thể báo `ErrImagePull` hoặc `ImagePullBackOff`. Kubelet có thể thử lại, nhưng không thể “sửa” tên image sai.

## 5. Pod phase, trạng thái container và lý do chờ

Đọc trạng thái chính xác là kỹ năng quan trọng khi chẩn đoán kubelet.

### 5.1. Pod phase không phải sức khỏe ứng dụng

Các phase chính trong `Pod.status.phase`:

| Pod phase | Diễn giải thực dụng |
|---|---|
| `Pending` | Pod đã được Kubernetes chấp nhận nhưng một hoặc nhiều container chưa sẵn sàng để chạy; có thể đang scheduling, chuẩn bị volume hoặc kéo image |
| `Running` | Pod đã được gán vào Node, các container đã được tạo và ít nhất một container đang chạy hoặc trong quá trình khởi động/khởi động lại |
| `Succeeded` | Mọi container trong Pod đã kết thúc thành công và sẽ không khởi động lại |
| `Failed` | Mọi container đã kết thúc và ít nhất một container kết thúc lỗi, hoặc Pod thất bại theo điều kiện tương ứng |
| `Unknown` | Không xác định được trạng thái Pod, thường do sự cố liên lạc với Node |

**`CrashLoopBackOff` không phải Pod phase.** Đây là thông tin thường được `kubectl get pods` hiển thị ở cột `STATUS`, phản ánh lý do container đang chờ restart theo backoff. Vì cột `STATUS` trình bày một trạng thái thuận tiện cho người dùng, nó không nhất thiết trùng với giá trị chính xác trong `Pod.status.phase`.

### 5.2. Trạng thái của từng container

Một container thường được biểu diễn bằng một trong ba trạng thái:

- `Waiting`: chưa chạy, có thể kèm lý do như `ContainerCreating`, `ImagePullBackOff` hoặc `CrashLoopBackOff`.
- `Running`: tiến trình container đang chạy.
- `Terminated`: container đã kết thúc, thường có `exitCode`, `reason`, thời điểm bắt đầu/kết thúc.

Khi kiểm tra `kubectl get pod <pod> -o yaml`, các thông tin trong `status.containerStatuses[]` giúp hiểu:

```yaml
status:
  containerStatuses:
    - name: worker
      ready: false
      restartCount: 4
      state:
        waiting:
          reason: CrashLoopBackOff
      lastState:
        terminated:
          exitCode: 1
          reason: Error
```

Đây chỉ là trích đoạn minh họa. `restartCount` đếm số lần container được khởi động lại đã ghi nhận; `lastState` lưu thông tin trạng thái trước đó khi có. Chú ý `state.waiting.reason` và `lastState.terminated.exitCode` để phân biệt chờ image, chờ container hay lỗi tiến trình.

### 5.3. Pod `Running` vẫn có thể `READY 0/1`

`Running` có thể cho biết tiến trình đã được tạo, nhưng **Ready** cho biết Pod đã đạt các điều kiện để được xem là sẵn sàng. Kubelet và các probe tham gia cập nhật `ContainersReady` và `Ready`. Một Pod có container chạy nhưng readiness probe thất bại sẽ thường có `READY 0/1`, và không được đưa vào danh sách endpoint **sẵn sàng** của Service thông thường.

Không nên đánh giá tình trạng thực tế chỉ bằng cột `STATUS`. Hãy xem `READY`, số lần restart, condition, event và thời gian của các chuyển trạng thái.

## 6. Khởi động lại container: vai trò của restartPolicy

Mỗi Pod có chính sách `spec.restartPolicy`. Ba giá trị:

| `restartPolicy` | Hành vi chính đối với container ứng dụng kết thúc |
|---|---|
| `Always` | Kubelet tìm cách khởi động lại khi container kết thúc, dù mã thoát là 0 hay khác 0 |
| `OnFailure` | Kubelet tìm cách khởi động lại khi container kết thúc không thành công |
| `Never` | Không tự khởi động lại container đã kết thúc |

Nếu không khai báo, Pod thường mặc định `Always`. Pod do **Deployment** quản lý phải dùng `restartPolicy: Always` cho các container ứng dụng theo mô hình Deployment. Các loại Job thường dùng `Never` hoặc `OnFailure`, tùy chiến lược xử lý công việc.

Chi tiết cho init container và sidecar kiểu mới có khác biệt về restart behavior; khi dùng các loại container đó, cần hiểu quy tắc riêng thay vì suy rộng từ một bảng đơn giản dành cho container ứng dụng.

### 6.1. Restart xảy ra trong cùng Pod

Ví dụ một container khởi động, chạy 10 giây và thoát với exit code 1 trong Pod có `restartPolicy: Always`:

```text
Pod UID = abcd...  (không đổi)
  container instance #1 -> exit 1
  kubelet thấy kết thúc -> chờ theo restart backoff
  container instance #2 -> exit 1
  kubelet thấy kết thúc -> chờ lâu hơn
  container instance #3 -> ...

Pod object vẫn là cùng một Pod; container instance/container ID thay đổi.
```

Kubelet dùng cơ chế backoff để tránh khởi động lại liên tục với tần suất quá cao; khoảng chờ có thể tăng dần khi container lỗi liên tiếp và được reset theo điều kiện/triển khai kubelet. Đừng mong giá trị `restartCount` tăng tức thì ngay sau khi container crash.

### 6.2. Khi nào tạo Pod mới?

| Tình huống | Chủ thể chính | Kết quả thường gặp |
|---|---|---|
| Tiến trình container trong Pod chết | kubelet + container runtime | Khởi động lại container theo `restartPolicy` **trong cùng Pod** |
| Liveness probe thất bại đủ ngưỡng | kubelet | Kết thúc và khởi động lại container liên quan theo cơ chế probe/restart |
| Người vận hành xóa một Pod của Deployment | ReplicaSet controller + scheduler + kubelet | Pod mới để duy trì số replica, có **UID mới** |
| Thay đổi Pod template của Deployment | Deployment controller + ReplicaSet + kubelet | Rollout các Pod mới theo chiến lược |
| Node mất kết nối kéo dài | Node lifecycle controllers, controller workload, scheduler | Có thể bị đánh dấu không sẵn sàng và sinh Pod thay thế theo cơ chế, thời gian và điều kiện cụ thể |
| Pod độc lập bị xóa | Không có replica controller quản lý | Không tự xuất hiện Pod thay thế chỉ vì trước đó có một Pod |

Kubelet **không thể tự di chuyển live container giữa các Node**. Trong Kubernetes thông thường, khả năng phục hồi workload đa Node đến từ sự phối hợp giữa controller tạo Pod thay thế, scheduler chọn Node mới và kubelet trên Node đó chạy Pod mới.

## 7. Health probes: khi nào đánh dấu Ready, khi nào restart?

Kubelet chạy các probe khai báo trong PodSpec và dùng kết quả cho sức khỏe container.

| Probe | Mục đích | Khi thất bại vượt ngưỡng |
|---|---|---|
| **Startup probe** | Cho ứng dụng có thời gian khởi động dài trước khi các probe khác được xét | Kubelet có thể restart container theo chính sách |
| **Liveness probe** | Phát hiện container bị kẹt và cần khởi động lại | Kubelet restart container liên quan |
| **Readiness probe** | Xác định container có nên nhận lưu lượng mới hay không | Đánh dấu container chưa Ready; **không restart chỉ vì readiness thất bại** |

Nếu có startup probe, kubelet trì hoãn đánh giá readiness và liveness cho đến khi startup probe thành công. Probe có thể là HTTP GET, TCP socket, exec command hoặc gRPC, tùy phiên bản và khả năng được hỗ trợ.

Ví dụ cho ứng dụng HTTP lắng nghe cổng 8080:

```yaml
containers:
  - name: api
    image: example.invalid/api:1.0
    ports:
      - containerPort: 8080
    startupProbe:
      httpGet:
        path: /started
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    livenessProbe:
      httpGet:
        path: /live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
    readinessProbe:
      httpGet:
        path: /ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
```

**Đây là đoạn cấu hình minh họa:** các đường dẫn chỉ có tác dụng nếu ứng dụng thực sự triển khai endpoint tương ứng. Với `periodSeconds: 5` và `failureThreshold: 24`, startup probe cho phép nhiều lần kiểm tra khởi động trước khi xem là thất bại; thời gian thực tế còn tùy timeout và thời điểm probe bắt đầu.

### 7.1. Thiết kế probe hợp lý

- **Liveness** nên đo tình trạng ứng dụng không thể tự phục hồi. Nếu phụ thuộc database tạm thời mất kết nối nhưng tiến trình vẫn khỏe, liveness không nhất thiết phải thất bại; restart hàng loạt có thể làm tình hình xấu hơn.
- **Readiness** nên phản ánh khả năng xử lý request mới. Có thể trả false trong lúc khởi tạo cache, kết nối phụ thuộc quan trọng hoặc khi ứng dụng đang chuẩn bị dừng.
- **Startup** giúp tránh liveness giết container trong giai đoạn khởi động hợp lệ.
- Cần chọn `timeoutSeconds`, `periodSeconds`, `failureThreshold` theo đặc điểm thực tế; probe quá gắt gây restart/loại endpoint không cần thiết, quá lỏng làm chậm phát hiện lỗi.
- Probe chạy tại Node (ví dụ kubelet gửi HTTP tới container), nên **kết quả probe không thay thế kiểm tra end-to-end qua Service, Ingress, Gateway hoặc mạng bên ngoài**.

### 7.2. Readiness ảnh hưởng Service như thế nào?

Khi Pod được đánh dấu NotReady, Kubernetes thường cập nhật EndpointSlice để endpoint không được xem là sẵn sàng nhận lưu lượng, và Service dataplane áp dụng thay đổi đó. Các bước này diễn ra bất đồng bộ; kết nối đã thiết lập và hành vi của proxy/ứng dụng vẫn cần được xem xét.

Vì thế, đặt readiness probe phù hợp hỗ trợ rolling update và graceful shutdown, nhưng không tự cam kết **zero downtime**.

## 8. Kubelet báo cáo trạng thái Node và nhận diện tài nguyên

Ngoài Pod, kubelet còn đăng ký/cập nhật thông tin Node (tùy cách cấu hình cluster), báo cáo capacity, allocatable, condition và dữ liệu vận hành cần thiết. Kubelet cũng làm mới **Node Lease** trong namespace hệ thống để cung cấp tín hiệu heartbeat nhẹ; Node controller ở control plane sử dụng các tín hiệu để đánh giá Node còn đáp ứng hay không.

### 8.1. Các thông tin cần đọc trên Node

```bash
kubectl get nodes -o wide
kubectl describe node <ten-node>
kubectl get node <ten-node> -o yaml
```

| Thành phần Node status | Giúp trả lời câu hỏi |
|---|---|
| `Ready` condition | Kubelet/Node có đủ điều kiện báo sẵn sàng phục vụ Pod theo cơ chế Kubernetes hay không? |
| `MemoryPressure` | Node có đang gặp áp lực bộ nhớ không? |
| `DiskPressure` | Node có đang thiếu không gian đĩa/inode theo ngưỡng không? |
| `PIDPressure` | Node có đang gần giới hạn số tiến trình không? |
| `NetworkUnavailable` (nếu áp dụng) | Mạng Node có đang được báo chưa cấu hình/sẵn sàng không? |
| `Capacity` và `Allocatable` | Tổng tài nguyên Node và phần Kubernetes có thể phân bổ cho Pod |
| `Allocated resources` trong `describe node` | Tổng requests/limits được thể hiện cho những Pod trên Node |
| Events, taints | Có cảnh báo, lỗi hoặc điều kiện ngăn xếp Pod lên Node không? |

**Capacity khác Allocatable.** Scheduler xem xét phần tài nguyên có thể phân bổ và requests của Pod, không chỉ tổng RAM/CPU vật lý. Kubelet và hệ thống cần có tài nguyên dành cho tiến trình hạ tầng; tùy cấu hình, Node allocatable có thể thấp hơn capacity.

### 8.2. Kubelet thực thi giới hạn tài nguyên ra sao?

Kubernetes hỗ trợ khai báo:

```yaml
resources:
  requests:
    cpu: 100m
    memory: 64Mi
  limits:
    cpu: 500m
    memory: 128Mi
```

- `requests` góp phần giúp **scheduler** xác định Pod có thể xếp ở Node hay không. Kubelet/runtime trên Node thực hiện cấu hình tài nguyên tương ứng theo khả năng của hệ thống.
- Giới hạn CPU có thể gây **CPU throttling** khi vượt mức cho phép, làm ứng dụng chậm dù container không chết.
- Giới hạn memory có thể dẫn đến container bị **OOMKilled** nếu tiến trình dùng vượt khả năng cho phép; tùy trạng thái và restartPolicy, kubelet có thể restart nó.
- Thiếu memory/đĩa ở **mức Node** có thể kích hoạt cơ chế eviction theo ngưỡng và chính sách kubelet. Eviction Pod khác với OOM kill của riêng một container.

Giá trị `100m` nghĩa là 0,1 CPU; `64Mi` là 64 mebibyte. Không nên đặt requests/limits theo cảm tính: chúng ảnh hưởng scheduling, độ ổn định và khả năng phục hồi khi lượng tải thay đổi.

### 8.3. Eviction do áp lực tài nguyên

Kubelet có thể thực hiện **node-pressure eviction** để bảo vệ Node trước ngưỡng thiếu tài nguyên, theo thứ tự ưu tiên dựa trên nhiều yếu tố như requests, mức dùng thực tế và Priority của Pod. Cách chọn Pod bị eviction phức tạp hơn quy tắc “Pod dùng nhiều RAM nhất sẽ bị xóa trước”.

Khi một Pod do Deployment quản lý bị eviction và không còn đáp ứng số replica, controller có thể tạo Pod thay thế. Tuy nhiên, nếu cluster tiếp tục thiếu tài nguyên, Pod mới vẫn có thể `Pending` hoặc gặp eviction tiếp. Để chẩn đoán:

```bash
kubectl describe node <ten-node>
kubectl get pods -A -o wide
kubectl describe pod <ten-pod> -n <namespace>
kubectl get events -A --sort-by=.metadata.creationTimestamp
```

Chỉ dùng các placeholder `<...>` khi giải thích; khi chạy thật cần thay bằng tên Node, Pod và namespace cụ thể. Không xóa Pod trên production để “lấy lại tài nguyên” khi chưa biết nguyên nhân áp lực.

## 9. Node lỗi và ranh giới tự phục hồi

Kubelet trên một Node **chỉ hoạt động khi Node và kubelet còn đủ khả năng hoạt động**. Nếu máy mất điện hoặc mất kết nối mạng hoàn toàn, kubelet không thể gửi Pod status mới hay tự tái lập container trên máy khác.

Diễn biến tổng quát:

1. Node ngừng gửi heartbeat/Lease hoặc điều kiện Node bị cập nhật thành không sẵn sàng.
2. Các thành phần quản lý vòng đời Node trong control plane phát hiện và đánh dấu tình trạng tương ứng, có thể áp dụng taint như `node.kubernetes.io/not-ready` hoặc `node.kubernetes.io/unreachable`.
3. Những Pod bị ảnh hưởng có thể trải qua cơ chế toleration/eviction; thời điểm phụ thuộc chính sách và loại Pod, kể cả toleration mặc định của Kubernetes.
4. Nếu Pod bị coi là cần thay thế và được một controller quản lý, controller có thể tạo Pod mới; scheduler đặt Pod mới lên Node đủ điều kiện; kubelet của Node đó chạy container.
5. Nếu thiếu tài nguyên hoặc volume không thể chuyển sang Node mới, việc phục hồi có thể vẫn bị chặn.

**Không có live migration Pod mặc định.** Pod thay thế thường có UID mới, IP có thể khác, dữ liệu trên filesystem tạm của container cũ không mặc nhiên chuyển theo.

### 9.1. PodDisruptionBudget có giúp trong trường hợp này?

PodDisruptionBudget (PDB) có thể giới hạn một số **gián đoạn tự nguyện** đi qua Eviction API, chẳng hạn khi drain Node theo quy trình hỗ trợ PDB. PDB không ngăn được mọi lỗi bất ngờ như mất điện Node hoặc kernel crash. Kubelet cũng không thể trì hoãn mãi việc khởi động lại tiến trình vừa chết chỉ để bảo đảm ứng dụng không gián đoạn.

### 9.2. Stateful workload cần thêm gì?

Database và dịch vụ lưu dữ liệu cần xem xét PVC, storage backend, khả năng attach/mount giữa Node, replication, backup và tính nhất quán. Pod có thể được tạo lại nhưng dữ liệu vẫn không sẵn sàng vì volume chưa được giải phóng hoặc storage class không hỗ trợ di chuyển kiểu đó. Kubernetes không tự biến một database đơn lẻ thành hệ thống chịu lỗi.

## 10. Static Pod: trường hợp kubelet nhận cấu hình tại Node

Ngoài Pod nhận qua Kubernetes API, kubelet có thể được cấu hình để theo dõi **static Pod manifest** trên chính Node (thường qua đường dẫn cấu hình như `staticPodPath`). Kubelet trực tiếp duy trì những Pod này từ cấu hình cục bộ.

Static Pod thường được sử dụng cho một số thành phần control plane trong cluster tự quản lý. Kubelet có thể tạo **mirror Pod** trên API để người dùng quan sát, nhưng việc sửa/xóa mirror Pod trên API không thay thế cách quản lý nguồn manifest cục bộ.

| Pod thông thường | Static Pod |
|---|---|
| Nguồn PodSpec thường nằm trên Kubernetes API | Nguồn PodSpec được kubelet đọc từ manifest cục bộ đã cấu hình |
| Scheduler có thể gán Node cho Pod chưa được gán | Pod gắn với Node chạy kubelet đọc manifest |
| Có thể được quản lý bởi Deployment, DaemonSet, Job, StatefulSet… | Kubelet quản lý cục bộ; không trực tiếp thuộc cơ chế quản lý ReplicaSet/Deployment |
| Quản lý chủ yếu qua Kubernetes API | Cần quản lý đúng cấu hình/static manifest trên Node |

Static Pod là một ngoại lệ hữu ích để hiểu kubelet có thể chạy ngay cả khi một số thành phần API chưa sẵn sàng, nhưng **không phải lựa chọn mặc định để triển khai ứng dụng thông thường**. Không tự sửa manifest control plane trên Node nếu chưa có quy trình vận hành được phê duyệt.

## 11. Thực hành: quan sát kubelet duy trì container trong cùng Pod

### 11.1. Môi trường và yêu cầu

Sử dụng một cluster **lab** có quyền tạo Namespace/Pod/Deployment, Node đủ tài nguyên và kết nối đến registry chứa image `busybox:1.36`, `nginx:1.28-alpine`. Không cần quyền SSH vào Node hay thay đổi kubelet service.

Thí nghiệm gồm hai phần:

1. Tạo **Pod độc lập** có container chủ động thoát lỗi để quan sát kubelet restart trong **cùng một Pod**.
2. Tạo **Deployment** rồi xóa một Pod để phân biệt **controller tạo Pod mới** với kubelet khởi động lại container.

Tất cả tài nguyên ở Namespace `kubelet-lab`. Kiểm tra context trước khi chạy:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
```

Nếu context trỏ đến môi trường production hoặc cluster dùng chung không dành cho thí nghiệm, hãy chuyển sang cluster lab được cho phép.

### 11.2. Lưu file `kubelet-lab.yaml`

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: kubelet-lab
---
apiVersion: v1
kind: Pod
metadata:
  name: restart-demo
  namespace: kubelet-lab
  labels:
    app: restart-demo
spec:
  restartPolicy: Always
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - sh
        - -c
        - |
          echo "worker started"
          sleep 8
          echo "simulate application failure"
          exit 1
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: kubelet-lab
spec:
  replicas: 2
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
          image: nginx:1.28-alpine
          ports:
            - containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: 80
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              memory: 128Mi
```

**Điểm cốt lõi:** `restart-demo` là Pod độc lập có `restartPolicy: Always`; tiến trình thực hiện `exit 1` sau 8 giây. Deployment `web` có hai Pod do ReplicaSet quản lý. Mục tiêu không phải tạo ứng dụng thực, mà là quan sát hai cơ chế sửa sai khác nhau.

Áp dụng:

```bash
# Kiểm tra phía client trước khi Namespace tồn tại
kubectl apply --dry-run=client -f kubelet-lab.yaml

# Tạo các đối tượng lab
kubectl apply -f kubelet-lab.yaml

# Xem Pod được scheduler đặt ở Node nào
kubectl -n kubelet-lab get pods -o wide

# Đợi Deployment sẵn sàng; Pod restart-demo cố tình không ổn định
kubectl -n kubelet-lab rollout status deployment/web --timeout=180s
```

Vì Namespace chưa tồn tại trước lần áp dụng đầu tiên, `--dry-run=server` cho toàn bộ tập manifest có thể không vượt qua kiểm tra đối tượng nằm trong Namespace mới. Sau khi Namespace được tạo, server-side dry-run có thể dùng để kiểm tra admission đối với những thay đổi tiếp theo. Thí nghiệm cần registry truy cập được; nếu kéo image thất bại, hãy xử lý lỗi registry/credentials trước khi kết luận về kubelet.

### 11.3. Quan sát kubelet restart một container

Trong terminal thứ nhất:

```bash
kubectl -n kubelet-lab get pod restart-demo -w
```

Trong terminal thứ hai:

```bash
# Tìm Node, trạng thái container và số lần restart
kubectl -n kubelet-lab get pod restart-demo -o wide
kubectl -n kubelet-lab describe pod restart-demo

# Xem log ở lần container hiện tại
kubectl -n kubelet-lab logs restart-demo -c worker --tail=50

# Xem log của lần container đã kết thúc trước đó (nếu đã restart)
kubectl -n kubelet-lab logs restart-demo -c worker --previous --tail=50
```

Đọc trực tiếp Pod status:

```bash
kubectl -n kubelet-lab get pod restart-demo \
  -o jsonpath='{.metadata.uid}{"\n"}{.spec.nodeName}{"\n"}{.status.phase}{"\n"}{.status.containerStatuses[0].restartCount}{"\n"}'
```

Lặp lại lệnh jsonpath sau khi container đã chạy lỗi vài lần. **Pod UID và Node được gán thường không đổi; `restartCount` tăng.** Trong `describe pod`, bạn có thể thấy `Last State: Terminated`, `Exit Code: 1` và sự kiện `BackOff`. `CrashLoopBackOff` có thể xuất hiện ở cột STATUS, trong khi phase Pod không nhất thiết là `Failed`.

Kết luận cần rút ra: kubelet và runtime restart container theo `restartPolicy` **mà không cần một Deployment tạo lại Pod**. Việc thử lại có backoff, nên không phải cứ đúng 8 giây là restart ngay.

Nếu lệnh `logs --previous` trả về “previous terminated container not found”, có thể lần restart đầu tiên chưa xảy ra. Kiểm tra `restartCount` và đọc lại sau; không xóa Pod để tạo giả lần restart.

### 11.4. Phân biệt với việc controller tạo Pod khác

Đọc tên và UID các Pod do Deployment quản lý:

```bash
kubectl -n kubelet-lab get pods -l app=web-demo \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,RESTARTS:.status.containerStatuses[0].restartCount
```

Chọn **một tên Pod thật** thuộc `web` trong output rồi xóa:

```bash
kubectl -n kubelet-lab delete pod <ten-pod-web-trong-lab>
kubectl -n kubelet-lab get pods -l app=web-demo -w
```

Trong các dòng lệnh trên, `<ten-pod-web-trong-lab>` là placeholder; phải thay bằng tên thực tế, không sao chép dấu `<` và `>` vào lệnh.

Quan sát: controller tiếp tục muốn hai Pod, nên một Pod **mới** được tạo để thay thế; Pod mới có tên/UID khác. Có thể có khoảng chờ cho đến khi Pod mới được scheduler gán và kubelet trên Node phù hợp chạy container NGINX.

So sánh:

| Điều bạn làm | Đối tượng đổi | Thành phần chính phản ứng | Bằng chứng |
|---|---|---|---|
| Container `restart-demo` tự `exit 1` | Container kết thúc trong Pod còn tồn tại | kubelet restart theo policy | Pod UID giữ nguyên, `restartCount` tăng |
| Xóa một Pod thuộc Deployment `web` | Pod object bị xóa | ReplicaSet controller tạo Pod mới; scheduler/kubelet vận hành Pod mới | Tên/UID Pod mới, số Pod mong muốn vẫn là 2 |

### 11.5. Kiểm tra thông tin Node tương ứng

Lấy tên Node từ cột `NODE` của `kubectl -n kubelet-lab get pods -o wide`, rồi:

```bash
kubectl get node <ten-node>
kubectl describe node <ten-node>
```

Trong kết quả, tìm `Ready`, `Capacity`, `Allocatable`, `Allocated resources` và Events. Với tài nguyên lab nhỏ, thông thường Node vẫn Ready. Nếu Node có `MemoryPressure` hoặc `DiskPressure`, đây là tín hiệu cần điều tra trước khi tăng thêm số Pod.

Nếu cluster có Metrics Server và bạn được cấp quyền, có thể xem:

```bash
kubectl top nodes
kubectl -n kubelet-lab top pods
```

**`kubectl top` yêu cầu Metrics Server hoặc API metrics tương thích**, nên lỗi “Metrics API not available” không tự chứng minh kubelet ngừng chạy. Công cụ này hiển thị metric sử dụng gần đây, còn scheduler xét requests và khả năng phân bổ.

### 11.6. Dọn dẹp an toàn

Ngừng các lệnh có `-w` bằng `Ctrl+C`. Chỉ xóa Namespace nếu chắc chắn `kubelet-lab` do bạn tạo riêng cho bài lab và không có tài nguyên người khác:

```bash
kubectl config current-context
kubectl -n kubelet-lab get pods,deployments
kubectl delete namespace kubelet-lab
```

Xóa Namespace sẽ bắt đầu xóa **tất cả** tài nguyên thuộc namespace. Nếu đây là môi trường dùng chung, chỉ xóa đúng những đối tượng bạn được phép quản lý theo quy trình của đội.

## 12. Chẩn đoán lỗi kubelet theo bằng chứng

Khi Pod không chạy, đi theo luồng **PodSpec → Node assignment → image/volume/sandbox → container → probe → status**.

### 12.1. Quy trình kiểm tra bằng `kubectl`

```bash
# 1. Kiểm tra Pod đang nằm trên Node nào
kubectl -n <namespace> get pod <ten-pod> -o wide

# 2. Xem chi tiết điều kiện, container, lỗi pull image và Events
kubectl -n <namespace> describe pod <ten-pod>

# 3. Xem Node liên quan
kubectl get node <ten-node>
kubectl describe node <ten-node>

# 4. Xem các sự kiện gần đây trong namespace
kubectl -n <namespace> get events \
  --sort-by=.metadata.creationTimestamp

# 5. Nếu container đã khởi chạy, đọc log
kubectl -n <namespace> logs <ten-pod> -c <ten-container> --tail=100

# 6. Nếu container đã restart, thử lấy log lần chạy trước
kubectl -n <namespace> logs <ten-pod> -c <ten-container> --previous --tail=100
```

Các placeholder trong ví dụ phải được thay bằng tên cụ thể; đây là mẫu chẩn đoán, không chạy nguyên văn. `kubectl logs` có thể thất bại nếu container chưa từng khởi chạy, runtime/Node không đáp ứng hoặc quyền không đủ. Trường hợp đó, `describe pod` và Events thường là điểm bắt đầu phù hợp.

### 12.2. Bảng triệu chứng và hướng xử lý

| Triệu chứng | Tầng cần xem | Tín hiệu có thể tìm thấy | Hướng khắc phục dựa trên nguyên nhân |
|---|---|---|---|
| Pod `Pending`, chưa có Node | Scheduler | `FailedScheduling`, requests, taint, affinity, PVC | Cân đối requests, xử lý ràng buộc hoặc bổ sung capacity phù hợp |
| Pod đã gán Node nhưng `ContainerCreating` kéo dài | kubelet, runtime, CNI, CSI | `describe pod`, `FailedCreatePodSandBox`, `FailedMount` | Kiểm tra plugin mạng, volume, secrets, Node |
| `ErrImagePull` / `ImagePullBackOff` | kubelet/runtime, registry | Tag image, registry auth, DNS/kết nối, Events | Sửa image, credential hoặc khả năng truy cập registry |
| `CrashLoopBackOff` | Container và restart của kubelet | `lastState`, `exitCode`, `restartCount`, log trước | Sửa lỗi ứng dụng/cấu hình; kiểm tra OOM và probe |
| `OOMKilled` | Runtime/kernel và memory limit | `lastState.terminated.reason`, memory usage/limit | Phân tích memory leak, điều chỉnh resources và giới hạn hợp lý |
| Pod `Running` nhưng `READY 0/1` | Readiness probe | Probe failures, endpoint/cổng sai | Sửa probe hoặc điều kiện khởi động/sẵn sàng ứng dụng |
| Pod bị eviction | Kubelet/Node pressure | `Evicted`, `MemoryPressure`, `DiskPressure` | Xác định tài nguyên thiếu, ưu tiên, requests/limits và capacity |
| Node `NotReady` / `Unknown` | Kubelet/Node network/control plane | Conditions, Lease/heartbeat, Node Events | Điều tra kết nối, runtime, kubelet và sức khỏe hạ tầng |
| Deployment thiếu replica nhưng Pod mới `Pending` | Controller + scheduler | Số desired/ready, `FailedScheduling` | Xử lý capacity/ràng buộc, không chỉ tăng `replicas` |

### 12.3. Khi có quyền quản trị Node

Trong cluster tự quản lý trên Linux dùng systemd, người quản trị Node có thể xem dịch vụ và nhật ký kubelet:

```bash
sudo systemctl status kubelet
sudo journalctl -u kubelet --since "15 minutes ago" --no-pager
```

Hai lệnh này chạy **trên Node**, không phải trên máy bất kỳ có `kubectl`. Chúng chỉ áp dụng khi Node dùng systemd và dịch vụ có tên phù hợp. Với managed Kubernetes, quyền truy cập Node có thể bị giới hạn; khi đó dùng công cụ quan sát/log của nhà cung cấp và Kubernetes API theo quyền được cấp.

Không tự khởi động lại kubelet trên cluster đang phục vụ người dùng chỉ vì Pod lỗi: sự cố có thể nằm ở image, probe, registry hoặc ứng dụng. Khởi động lại kubelet chỉ nên thực hiện sau khi đã xác định nguyên nhân và theo runbook phù hợp.

### 12.4. Nhìn đúng loại lỗi

**Tình huống A:** `kubectl apply` trả thành công nhưng Pod vẫn `Pending`. Hãy kiểm tra Pod có `nodeName` hay chưa. Nếu chưa, đây có thể là vấn đề scheduling, không phải kubelet từ chối chạy container.

**Tình huống B:** Pod đã có `nodeName`, Events báo `FailedMount`. Kubelet đã nhận việc nhưng chưa có volume cần thiết; khắc phục CSI/storage/credential theo evidence, không dùng xóa Pod lặp lại để “sửa” lỗi mount.

**Tình huống C:** Pod vẫn `Running`, `restartCount` tăng và log trước có `exit 1`. Khả năng cao kubelet đang restart **container trong cùng Pod**. Hãy xem lỗi tiến trình, cấu hình và liveness/OOM.

**Tình huống D:** Node mất mạng. Không thể chờ kubelet của máy đó tự chuyển Pod sang máy khác. Cần theo dõi Node condition, eviction/toleration, các Pod mới và lưu trữ trên Node thay thế.

## 13. Bảo mật và vận hành kubelet an toàn

Kubelet có quyền đáng kể trên Node vì nó yêu cầu runtime tạo tiến trình, mount volume và xử lý container. Do đó:

1. **Bảo vệ giao diện quản trị kubelet.** Kubelet API phải có xác thực/ủy quyền và bảo vệ kết nối theo cấu hình cluster; không công bố cổng quản trị cho mạng không tin cậy. Ví dụ, HTTPS kubelet API thường dùng cổng 10250, nhưng giá trị và khả năng truy cập phụ thuộc cấu hình.
2. **Áp dụng Node authorizer và NodeRestriction khi phù hợp.** Các cơ chế này giúp hạn chế Node/kubelet được đọc/sửa những tài nguyên Kubernetes nào, nhưng hiệu quả phụ thuộc cấu hình API server và admission.
3. **Không cho container đặc quyền nếu không cần.** Pod privileged, hostPath và host namespace có thể làm tăng mức tác động nếu workload bị xâm nhập; cần cơ chế Pod Security phù hợp.
4. **Quản lý quyền đọc log/exec/debug.** Các API cho phép xem log, exec hoặc gắn phiên debug cần RBAC chính xác; log có thể chứa thông tin nhạy cảm.
5. **Theo dõi tài nguyên hệ thống.** Dành đủ tài nguyên cho OS và thành phần Node, quan sát DiskPressure/MemoryPressure, xử lý image/log/volume theo chính sách; tránh sửa/xóa trực tiếp file runtime khi chưa hiểu hậu quả.
6. **Chuẩn bị graceful termination.** Ứng dụng nên xử lý SIGTERM, dùng `terminationGracePeriodSeconds` phù hợp, readiness và có thể `preStop` khi cần; nếu hết thời gian ân hạn, kubelet/runtime có thể buộc container dừng. Việc thay đổi endpoint theo readiness có độ trễ nên cần thiết kế tránh gián đoạn request đang xử lý.
7. **Phân biệt restart cục bộ với tính sẵn sàng đa Node.** Một Node duy nhất restart container không loại bỏ rủi ro Node chết. Cần cấu hình nhiều replica, điều kiện scheduling phân tán và giải pháp lưu trữ/backup phù hợp với hệ thống.
8. **Giám sát đúng tầng.** Kubelet/Node health, container restarts, readiness, rollout, Service endpoint và metric nghiệp vụ bổ trợ nhau; không nên chỉ đặt cảnh báo khi Node chuyển `NotReady`.

### Kubelet không phải một hệ thống tự chữa mọi lỗi

Một vòng restart có thể duy trì quá trình chạy khi container gặp sự cố ngắn, nhưng có thể che dấu lỗi nghiêm trọng nếu số lần restart ngày càng tăng. Ngược lại, một ứng dụng còn sống nhưng trả kết quả sai có thể không bị kubelet restart. Chính sách tốt là dùng cơ chế kubelet đúng mục đích, đo lường hiệu quả với người dùng và xử lý nguyên nhân gốc.

## 14. Tình huống tổng hợp: API bị lỗi trong lần phát hành mới

Giả sử bạn có Deployment `payments-api` với 4 replica ở hai Node. Sau khi cập nhật image:

- Một Pod mới khởi động nhưng tiến trình thoát vì thiếu biến môi trường.
- Một Pod khác `Running` nhưng readiness không vượt qua do thiếu kết nối database.
- Hai Pod phiên bản cũ vẫn Ready.

Phân tích theo trách nhiệm:

1. **Deployment controller** đã tạo ReplicaSet cho mẫu mới và điều khiển rollout theo chiến lược. Nếu Pod mới không Ready, rollout có thể thiếu tiến triển.
2. **Scheduler** gán Pod mới vào Node thỏa yêu cầu.
3. **Kubelet** của Node đã nhận Pod, tạo container qua runtime. Với tiến trình thoát lỗi, kubelet restart container theo `restartPolicy` và ghi số lần restart/trạng thái liên quan.
4. Với Pod `Running` nhưng readiness fail, **kubelet đánh dấu chưa Ready**. Đây không phải tín hiệu tự động restart container nếu chỉ readiness thất bại.
5. **Service/EndpointSlice** thường chỉ xem các Pod đủ sẵn sàng là backend có thể nhận lưu lượng mới.
6. **Người vận hành** kiểm tra logs/Events/probe, cấu hình image và phụ thuộc database; sau đó sửa bản phát hành hoặc rollback nếu phù hợp. Kubernetes không tự tạo biến môi trường đúng và không khôi phục dữ liệu database.

Đây là ví dụ cho thấy một bản phát hành thành công cần nhiều điều kiện cùng đúng: desired state được áp dụng, scheduler tìm được Node, kubelet chạy container, probes đạt, Service có endpoint và ứng dụng xử lý nghiệp vụ chính xác.

## 15. Tự kiểm tra và bài tập suy luận

### Câu hỏi trọng tâm

1. Nếu Deployment yêu cầu 5 replica nhưng cluster chỉ có 3 Pod, thành phần nào quyết định **cần tạo thêm Pod**? Thành phần nào chọn Node và thành phần nào chạy container?
2. Một Pod `restart-demo` có `UID` không đổi nhưng `restartCount` tăng từ 1 lên 5. Từ dữ kiện đó, có thể kết luận ReplicaSet đã tạo 4 Pod mới hay không? Vì sao?
3. `CrashLoopBackOff` khác `Pod.status.phase=Failed` ở điểm nào? Bạn sẽ xem trường nào để tìm exit code lần chạy trước?
4. Vì sao container có `state.running` vẫn có thể làm Pod `Ready=False`?
5. Tại sao readiness probe thất bại không được mặc định restart container, còn liveness probe thất bại có thể dẫn đến restart?
6. Nếu Pod chưa có `spec.nodeName`, bạn nên kiểm tra scheduler hay kubelet trước? Nếu đã có `nodeName` và báo `FailedCreatePodSandBox` thì sao?
7. Phân biệt memory limit gây `OOMKilled` và tình huống Node bị `MemoryPressure` dẫn đến eviction.
8. Kubelet có thể tự chuyển một Pod đang chạy trên Node chết sang Node khác không? Các thành phần nào phối hợp tạo Pod thay thế?
9. Vì sao mở rộng HPA từ 3 lên 10 replica không giúp gì khi Node hiện tại hết tài nguyên và cluster không có năng lực mở rộng Node?
10. Static Pod khác Pod do Deployment quản lý ở nguồn PodSpec và cách quản lý như thế nào?

### Bài tập: chọn bước kiểm tra đầu tiên

| Thông tin ban đầu | Bước kiểm tra hợp lý |
|---|---|
| Pod `Pending`, `NODE=<none>` | `kubectl describe pod` và Events để xem scheduling, requests, taint/affinity/PVC |
| Pod có Node, `ImagePullBackOff` | Events, image/tag, registry auth và khả năng truy cập registry |
| Pod vẫn `Running`, `READY 0/1` | Readiness probe, cổng ứng dụng, Pod conditions và EndpointSlice |
| Pod `CrashLoopBackOff`, restart nhiều lần | `logs --previous`, lastState, exitCode, OOM, liveness và biến môi trường |
| Node `NotReady`, nhiều Pod ảnh hưởng | Node conditions, Events, heartbeat, runtime/kubelet và hạ tầng Node |
| Deployment tạo Pod mới trên Node khác sau khi xóa Pod | So sánh UID Pod cũ/mới, ownerReferences, ReplicaSet và Node |

Hãy thực hành mô tả bằng lời hai tình huống “restart container trong cùng Pod” và “tạo Pod thay thế” trước khi đọc tiếp chủ đề Pod lifecycle hoặc scheduling. Nếu bạn còn dùng hai khái niệm như một, việc chẩn đoán `CrashLoopBackOff` và `FailedScheduling` sẽ rất dễ đi sai hướng.

## 16. Tổng kết

**Kubelet là tác nhân thực thi trạng thái mong muốn ở cấp Node.** Nó theo dõi các Pod được giao, phối hợp container runtime qua CRI để chuẩn bị sandbox và chạy container, tham gia quản lý volume/network, thực hiện probe, áp dụng chính sách restart và báo trạng thái Pod/Node về Kubernetes API.

Hãy ghi nhớ ba ranh giới trách nhiệm:

- **Pod cần được đặt ở đâu?** Scheduler chịu trách nhiệm chọn Node; kubelet không tự điều phối Pod sang máy khác.
- **Trong Pod đã được gán, container có được duy trì không?** Kubelet cùng runtime xử lý theo PodSpec, restartPolicy và probe; container có thể restart **trong cùng một Pod**.
- **Nếu cả Pod bị xóa hoặc Node hỏng, ai giữ số bản sao?** Controller workload tạo Pod thay thế theo desired state; scheduler và kubelet trên Node mới tiếp tục thực thi nếu đủ điều kiện.

Hiểu kubelet giúp bạn phân tích sự cố theo đúng tầng, thay vì xem mọi lỗi Pod đều là lỗi scheduler hay mọi lần restart đều là một Pod mới. Đây là nền tảng để triển khai, cập nhật, giám sát, dùng RBAC, quản lý tài nguyên và khắc phục sự cố workload Kubernetes an toàn hơn.
