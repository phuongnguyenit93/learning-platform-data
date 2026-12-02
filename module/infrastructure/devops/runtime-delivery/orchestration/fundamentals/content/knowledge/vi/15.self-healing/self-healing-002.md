# Phát hiện mất bản sao và tạo đối tượng thay thế để đạt trạng thái mong muốn

## 1. Tự phục hồi bắt đầu từ trạng thái mong muốn

Trong một cluster, Pod và container có thể dừng vì nhiều nguyên nhân: tiến trình thoát, lỗi ứng dụng, thiếu bộ nhớ, node mất kết nối, thao tác xóa nhầm hoặc bảo trì hạ tầng. Nếu hệ thống chỉ chạy đúng số Pod được tạo ban đầu mà không theo dõi trạng thái sau đó, một lỗi đơn lẻ có thể làm workload giảm năng lực hoặc ngừng phục vụ.

Kubernetes giải quyết bài toán này bằng mô hình **desired state** và các vòng lặp đối soát (*reconciliation loops*). Người vận hành khai báo trạng thái mong muốn, ví dụ Deployment cần ba replica. Các controller quan sát trạng thái thực tế và tạo, xóa hoặc cập nhật đối tượng để đưa hệ thống về gần trạng thái đã khai báo.

Tự phục hồi (*self-healing*) là khả năng nền tảng phát hiện một số sai lệch hoặc lỗi có thể quan sát được, sau đó tự thực hiện hành động khôi phục. Ví dụ, khi một Pod do ReplicaSet quản lý bị xóa, ReplicaSet tạo Pod khác để duy trì số replica. Khi một tiến trình container kết thúc, kubelet có thể khởi động lại container theo `restartPolicy`.

Self-healing không có nghĩa Kubernetes tự sửa được mọi lỗi của ứng dụng. Nó có thể khôi phục số lượng Pod, khởi động lại tiến trình hoặc thay Pod trên node khác; nó không tự sửa dữ liệu bị hỏng, giải quyết deadlock nghiệp vụ, khôi phục bản backup hay bảo đảm ứng dụng mới tạo đã hoạt động đúng.

## 2. Desired state, actual state và reconciliation loop

Một tài nguyên workload thường mô tả trạng thái mong muốn trong `spec`. Trạng thái thực tế được phản ánh trong `status`. Controller liên tục đọc hai phần này và thực hiện hành động cần thiết để giảm chênh lệch.

Ví dụ, Deployment khai báo `replicas: 3`:

- Nếu chỉ có hai Pod được quản lý, controller cần tạo thêm một Pod.
- Nếu có bốn Pod được quản lý, controller cần giảm về ba theo cách phù hợp với loại workload.
- Nếu Pod bị xóa, ReplicaSet nhận ra số Pod hiện có thấp hơn số mong muốn và tạo Pod thay thế.
- Nếu image trong Pod template thay đổi, Deployment điều phối rollout để chuyển dần sang phiên bản mới.

```mermaid
flowchart TD
    A[Người vận hành khai báo spec] --> B[API Server lưu trạng thái mong muốn]
    B --> C[Controller quan sát actual state]
    C --> D{Actual state khớp desired state?}
    D -- Có --> E[Tiếp tục theo dõi]
    D -- Không --> F[Tạo, xóa hoặc cập nhật đối tượng]
    F --> G[Scheduler và kubelet thực thi]
    G --> C
    E --> C
```

Vòng lặp này diễn ra liên tục và bất đồng bộ. Sau khi xóa Pod, không nhất thiết Pod thay thế xuất hiện ngay lập tức: controller cần quan sát thay đổi, tạo Pod object, scheduler chọn node, kubelet kéo image và khởi chạy container, sau đó probe xác nhận trạng thái. Nếu cluster thiếu tài nguyên hoặc image không tải được, quá trình có thể bị trì hoãn.

Các controller có trách nhiệm khác nhau. Deployment controller quản lý ReplicaSet; ReplicaSet duy trì số Pod; StatefulSet quản lý Pod có ordinal ổn định; DaemonSet đảm bảo Pod trên các node phù hợp; Job quản lý các lần chạy tác vụ hoàn thành. Kubelet quản lý container trên node. Không có một tiến trình duy nhất chịu trách nhiệm sửa mọi loại lỗi.

## 3. Phân biệt container restart, Pod replacement và workload recovery

Ba hành động này thường bị nhầm lẫn nhưng có phạm vi khác nhau:

| Sự kiện | Thành phần xử lý chính | Kết quả | Danh tính Pod |
| --- | --- | --- | --- |
| Tiến trình trong container kết thúc | Kubelet theo `restartPolicy` | Container được khởi động lại trong Pod hiện tại nếu chính sách cho phép | Pod UID và Pod IP thường giữ nguyên |
| Pod bị xóa hoặc bị controller loại bỏ | Workload controller như ReplicaSet/StatefulSet | Tạo Pod object mới để thay thế nếu desired state yêu cầu | Pod mới có UID và có thể có IP khác |
| Node mất khả năng phục vụ | Node controller, kubelet, workload controller và scheduler phối hợp | Pod trên node có thể bị đánh dấu lỗi/evict; controller tạo Pod thay thế khi điều kiện cho phép | Pod thay thế là đối tượng mới; có thể được đặt trên node khác |

### 3.1. Container restart trong cùng Pod

Pod có `spec.restartPolicy` với các giá trị:

| Giá trị | Hành vi |
| --- | --- |
| `Always` | Khởi động lại container đã kết thúc, bất kể exit code |
| `OnFailure` | Khởi động lại container khi kết thúc với exit code khác 0 |
| `Never` | Không khởi động lại container đã kết thúc |

Với Pod do Deployment hoặc StatefulSet quản lý, `restartPolicy` thông thường phải là `Always`. Kubelet có thể restart riêng container lỗi mà không thay toàn bộ Pod. Ví dụ, nếu sidecar thoát nhưng container API vẫn chạy, kubelet có thể khởi động lại sidecar trong cùng Pod.

Khi container restart, Pod UID thường không đổi. Địa chỉ IP và volume của Pod cũng thường được giữ nguyên. Tuy nhiên, filesystem ghi tạm bên trong container có thể được tạo lại tùy runtime và cách container khởi động; dữ liệu cần chia sẻ hoặc giữ qua container restart nên được đặt trong volume phù hợp.

### 3.2. Pod replacement

Pod là đối tượng có vòng đời tương đối ngắn. Khi Pod bị xóa, ReplicaSet hoặc controller khác tạo Pod object mới nếu cần duy trì desired state. Pod mới có UID khác; IP thường được cấp lại và có thể thay đổi. Service giúp client truy cập nhóm backend mà không phải ghi cứng IP của từng Pod.

Pod replacement thường xảy ra khi Pod object bị xóa, bị evict, node được xác định không còn khả dụng hoặc controller cần thay Pod trong quá trình rollout. Một container chỉ bị restart không đồng nghĩa Pod bị thay thế.

### 3.3. Workload recovery

Workload recovery là kết quả ở cấp ứng dụng hoặc nhóm replica. Một Pod mới có thể đã `Running` nhưng ứng dụng chưa sẵn sàng, chưa đồng bộ dữ liệu hoặc chưa gia nhập cụm. Controller chỉ có thể kiểm soát những điều kiện Kubernetes được cấu hình; ứng dụng vẫn cần readiness, startup và logic phục hồi phù hợp.

## 4. ReplicaSet duy trì số lượng Pod

ReplicaSet là controller đảm bảo số Pod phù hợp với selector và số replica mong muốn. Deployment thường quản lý ReplicaSet thay vì người vận hành tạo ReplicaSet trực tiếp.

Khi Deployment khai báo ba replica, ReplicaSet theo dõi các Pod có label phù hợp và thuộc quyền quản lý của nó. Nếu một Pod bị xóa thủ công, ReplicaSet nhận thấy chỉ còn hai Pod và tạo thêm một Pod mới.

```yaml
apiVersion: apps/v1
kind: ReplicaSet
metadata:
  name: orders-api-rs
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
          image: nginx:1.27
```

Manifest trên minh họa cơ chế ReplicaSet; trong ứng dụng thực tế, nên quản lý ReplicaSet thông qua Deployment để có rollout và rollback thuận tiện. Selector phải khớp label trong Pod template. Các controller có selector chồng lấn có thể tranh quyền quản lý cùng Pod và gây hành vi khó dự đoán.

Một ReplicaSet duy trì số lượng Pod tồn tại theo selector, không bảo đảm tất cả Pod đều Ready. Nếu Pod tồn tại nhưng readiness probe thất bại, ReplicaSet thường vẫn tính Pod đó vào số replica; nó không tự tạo Pod thứ tư chỉ vì Pod hiện tại chưa Ready. Đây là lý do cần phân biệt số lượng Pod với số endpoint sẵn sàng phục vụ.

## 5. Deployment điều phối thay thế và rollout

Deployment quản lý ReplicaSet để triển khai ứng dụng stateless. Nó bổ sung chiến lược cập nhật, lịch sử rollout và khả năng quay lại revision trước.

Với chiến lược `RollingUpdate`, Deployment có thể tạo Pod mới trước khi xóa Pod cũ. Hai tham số quan trọng:

- `maxSurge`: số Pod có thể vượt số replica mong muốn trong quá trình rollout.
- `maxUnavailable`: số Pod tối đa có thể không sẵn sàng trong quá trình rollout.

Ví dụ, với ba replica, `maxSurge: 1` và `maxUnavailable: 1`, Deployment có thể tạo thêm một Pod mới rồi thay dần các Pod cũ, đồng thời giới hạn mức thiếu hụt khả dụng theo chiến lược. Các giá trị này cần được chọn theo capacity và SLO.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-api
  namespace: production
spec:
  replicas: 3
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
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
          image: registry.example.com/orders-api:1.4.0
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            periodSeconds: 5
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /live
              port: http
            periodSeconds: 10
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
```

Trong ví dụ, Deployment duy trì ba replica. `minReadySeconds: 5` yêu cầu Pod Ready liên tục ít nhất năm giây trước khi được xem là Available cho mục tiêu tiến độ rollout. Readiness probe quyết định Pod có đủ điều kiện nhận traffic hay không; liveness probe giúp phát hiện container không còn hoạt động đúng và yêu cầu kubelet restart container khi thất bại liên tục theo ngưỡng.

Nếu Pod mới không Ready, rollout có thể dừng tiến triển. Đây là hành vi bảo vệ: Deployment không nên tiếp tục thay mọi Pod cũ bằng phiên bản mới đang lỗi. Người vận hành cần xem event, log, probe và trạng thái rollout thay vì liên tục xóa Pod.

## 6. StatefulSet, DaemonSet và Job có cách phục hồi khác nhau

Không phải mọi workload đều dùng ReplicaSet. Mỗi controller có mô hình phục hồi riêng:

| Controller | Desired state | Khi một đối tượng mất đi |
| --- | --- | --- |
| Deployment/ReplicaSet | Duy trì số Pod replica có thể thay thế cho nhau | ReplicaSet tạo Pod mới để đủ số lượng |
| StatefulSet | Duy trì Pod có ordinal, tên và storage identity ổn định | Tạo lại Pod cùng ordinal; PVC tương ứng có thể được gắn lại |
| DaemonSet | Duy trì một Pod trên mỗi node đủ điều kiện | Tạo Pod trên node phù hợp; Pod gắn với node cụ thể |
| Job | Hoàn thành số lượng lần chạy hoặc số task yêu cầu | Tạo Pod chạy lại theo `backoffLimit` và chính sách Job |
| CronJob | Tạo Job theo lịch | Job và Pod được tạo theo lịch; xử lý retry phụ thuộc cấu hình Job |

### 6.1. StatefulSet

StatefulSet duy trì danh tính theo ordinal như `ledger-0`, `ledger-1`, `ledger-2`. Nếu Pod `ledger-1` bị thay thế, controller tạo Pod mới cùng tên logic và có thể gắn lại PVC của ordinal đó. UID và IP vẫn có thể đổi.

StatefulSet không tự khôi phục dữ liệu bị hỏng và không tự bầu leader. Ứng dụng cần xử lý replication, quorum, đồng bộ dữ liệu và phục hồi thành viên. Nếu volume chưa detach khỏi node lỗi, việc gắn PVC vào Pod mới có thể bị trì hoãn hoặc cần xử lý storage trước.

### 6.2. DaemonSet

DaemonSet đảm bảo Pod hiện diện trên các node đủ điều kiện, thường dùng cho log agent, node exporter hoặc thành phần mạng. Nếu Pod agent trên một node bị xóa nhưng node vẫn hoạt động, DaemonSet controller tạo Pod thay thế trên node đó. Nếu node không còn đủ điều kiện hoặc bị loại khỏi cluster, DaemonSet điều chỉnh tập Pod theo tập node mục tiêu.

### 6.3. Job và CronJob

Job tập trung vào việc hoàn thành công việc hữu hạn. Nếu Pod thất bại, Job controller có thể tạo Pod chạy lại theo `backoffLimit`, `restartPolicy` và trạng thái completions. Không phải mọi Job đều nên retry vô hạn; tác vụ cần idempotency hoặc cơ chế checkpoint để tránh ghi dữ liệu trùng khi chạy lại.

## 7. Phát hiện lỗi qua container state và health probes

Kubernetes có nhiều tín hiệu để xác định một container hoặc Pod đang hoạt động ra sao. Cần dùng đúng tín hiệu cho đúng mục tiêu.

| Tín hiệu | Ý nghĩa | Hành động liên quan |
| --- | --- | --- |
| Container process exit | Tiến trình chính đã kết thúc | Kubelet áp dụng `restartPolicy` |
| Liveness probe thất bại liên tục | Container không còn hoạt động đúng theo kiểm tra đã cấu hình | Kubelet restart container |
| Startup probe chưa thành công | Ứng dụng chưa hoàn tất khởi động theo ngưỡng cấu hình | Tạm trì hoãn liveness/readiness probe theo cấu hình startup |
| Readiness probe thất bại | Container chưa sẵn sàng nhận traffic | Pod không được xem là Ready; endpoint Service thường không được chọn để phục vụ |
| Pod bị xóa/evict | Pod object kết thúc hoặc bị loại khỏi node | Workload controller có thể tạo Pod thay thế |
| Node NotReady/Unreachable | Node không báo trạng thái hoặc không sẵn sàng | Node controller áp dụng taint; Pod có thể bị evict sau thời gian toleration |

### 7.1. Readiness không tự restart container

Readiness probe trả lời câu hỏi “container có thể nhận traffic lúc này không?”. Khi readiness thất bại, Pod chuyển sang NotReady và EndpointSlice phản ánh endpoint không sẵn sàng. Kubelet không restart container chỉ vì readiness probe thất bại.

Nếu một Pod tồn tại nhưng luôn NotReady, ReplicaSet vẫn có thể xem Pod đó là một replica tồn tại. Do đó, workload có thể thiếu endpoint phục vụ dù số Pod đang chạy bằng số replica mong muốn. Cần điều tra ứng dụng, dependency và readiness logic.

### 7.2. Liveness có thể tạo restart loop nếu cấu hình sai

Liveness probe nên kiểm tra tiến trình còn có khả năng hoạt động hay không, không nên phụ thuộc mọi dịch vụ bên ngoài. Nếu database tạm thời chậm và liveness của API kiểm tra trực tiếp database, nhiều Pod có thể bị restart đồng loạt dù tiến trình API vẫn có thể phục hồi. Điều này làm sự cố lan rộng.

Startup probe phù hợp với ứng dụng khởi động chậm. Khi startup probe được khai báo, liveness và readiness probe chưa được thực thi cho tới khi startup probe thành công. Cấu hình probe cần có timeout, period và failure threshold đủ thực tế.

## 8. Node failure và quá trình tạo Pod thay thế

Node có thể mất kết nối do lỗi phần cứng, kernel panic, mất mạng hoặc kubelet dừng hoạt động. Control plane theo dõi trạng thái Node qua Node status và Lease heartbeat. Khi node không gửi heartbeat trong thời gian phù hợp, trạng thái có thể chuyển thành `Unknown` hoặc `NotReady`.

Node lifecycle controller có thể gắn taint như `node.kubernetes.io/unreachable` hoặc `node.kubernetes.io/not-ready`. Pod có toleration tương ứng có thể tiếp tục tồn tại trong khoảng thời gian nhất định; sau khi hết thời gian toleration, Pod có thể bị evict. Pod do nhiều controller tiêu chuẩn tạo thường có toleration mặc định cho các tình huống này, nhưng thời gian và hành vi có thể được cấu hình khác.

Khi Pod cũ được xác định không còn có thể chạy, ReplicaSet/StatefulSet hoặc controller tương ứng tạo Pod thay thế. Scheduler tìm node đáp ứng requests, affinity, topology, taint/toleration và các điều kiện khác. Nếu không node nào phù hợp, Pod mới ở trạng thái Pending cho tới khi có capacity hoặc cấu hình được điều chỉnh.

```mermaid
sequenceDiagram
    participant N as Node
    participant K as Kubelet
    participant C as Control Plane
    participant W as Workload Controller
    participant S as Scheduler
    N->>K: Node hoạt động và gửi heartbeat
    K->>C: Cập nhật Node status / Lease
    N--xK: Node mất kết nối
    C->>C: Phát hiện heartbeat quá hạn
    C->>C: Đánh dấu NotReady/Unknown, thêm taint
    C->>W: Pod được xử lý theo toleration/eviction
    W->>C: Tạo Pod thay thế theo desired state
    C->>S: Pod mới chưa có node
    S->>C: Chọn node phù hợp
    C->>K: Kubelet trên node mới chạy Pod
```

Quá trình này không tức thời. Nó phụ thuộc thời gian phát hiện node lỗi, toleration, eviction, scheduler, capacity và thời gian khởi động ứng dụng. Với workload stateful, detach/attach volume và kiểm tra an toàn dữ liệu có thể làm thời gian phục hồi dài hơn.

### 8.1. Cẩn trọng với Pod trên node không thể liên lạc

Khi node bị mất kết nối, control plane có thể chưa biết chắc tiến trình trong Pod đã dừng hay vẫn ghi dữ liệu. Xóa Pod cưỡng bức và tạo bản thay thế quá sớm có thể khiến hai tiến trình cùng truy cập một dữ liệu nếu node cũ thực tế vẫn hoạt động nhưng bị phân vùng mạng.

Với volume `ReadWriteOnce`, CSI driver và storage backend thường có cơ chế attach/detach để hạn chế gắn volume đồng thời, nhưng chi tiết phụ thuộc driver và backend. Với cơ sở dữ liệu phân tán, cần cơ chế fencing hoặc consensus của ứng dụng để tránh split-brain. Không dùng force delete như thao tác mặc định khi Pod ở trạng thái Unknown hoặc Terminating.

## 9. Service và EndpointSlice duy trì đường phục vụ

Pod replacement thường tạo Pod IP mới. Client không nên ghi cứng địa chỉ Pod. Kubernetes Service cung cấp một điểm truy cập ổn định và dùng selector để chọn Pod backend. EndpointSlice controller cập nhật tập endpoint khi Pod được tạo, xóa hoặc thay đổi trạng thái sẵn sàng.

Khi một Pod cũ mất đi:

1. EndpointSlice được cập nhật để endpoint cũ không còn được dùng như endpoint Ready.
2. Workload controller tạo Pod thay thế nếu desired state yêu cầu.
3. Pod mới khởi động và thực hiện readiness probe.
4. Khi Pod Ready, endpoint mới được công bố cho Service.

Trong khoảng chuyển tiếp, số endpoint có thể thấp hơn mong muốn. Nếu không còn endpoint Ready, Service không có backend sẵn sàng để phục vụ request. Việc Service tồn tại và có ClusterIP không bảo đảm ứng dụng phía sau đang khỏe mạnh.

## 10. PodDisruptionBudget và giới hạn bảo vệ khả dụng

PodDisruptionBudget (PDB) cho phép khai báo mức gián đoạn tự nguyện tối đa hoặc số Pod tối thiểu cần sẵn sàng trong một nhóm Pod. PDB thường được dùng để giúp các thao tác voluntary eviction như `kubectl drain` không làm giảm số Pod sẵn sàng quá mức cho phép.

Ví dụ:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders-api-pdb
  namespace: production
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: orders-api
```

Với selector trên, PDB yêu cầu tối thiểu hai Pod phù hợp sẵn sàng trong các thao tác eviction tự nguyện được PDB kiểm soát. Nếu workload có ba replica và một Pod đang lỗi, thao tác drain có thể bị chặn cho tới khi đủ số Pod Ready hoặc chính sách được điều chỉnh.

PDB không ngăn lỗi ngoài ý muốn như node crash, mất điện, kernel panic hoặc Pod bị xóa trực tiếp bằng các thao tác không đi qua Eviction API. PDB cũng không thay thế `maxUnavailable` và `maxSurge` trong chiến lược rollout của Deployment; rolling update do Deployment controller điều phối theo strategy riêng.

PDB cần selector khớp đúng nhóm Pod và không nên đặt yêu cầu cao hơn năng lực thực tế của workload. PDB quá chặt có thể làm bảo trì node bị đình trệ; PDB quá lỏng không bảo vệ đủ số replica cần thiết.

## 11. Self-healing không thay thế autoscaling và data recovery

Các cơ chế sau thường phối hợp nhưng giải quyết các vấn đề khác nhau:

| Cơ chế | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Self-healing | Khôi phục đối tượng hoặc tiến trình bị lỗi để đạt desired state | ReplicaSet tạo Pod thay thế |
| Horizontal Pod Autoscaler | Thay đổi số replica theo metric | Tăng Deployment từ 3 lên 6 Pod khi CPU/metric tăng |
| Cluster Autoscaler | Thay đổi số node để đáp ứng Pod chưa lập lịch hoặc tối ưu capacity | Thêm node khi Pod Pending do thiếu tài nguyên và cấu hình cho phép |
| Readiness/liveness/startup probes | Cung cấp tín hiệu về trạng thái container và khả năng nhận traffic | Đánh dấu NotReady hoặc restart container |
| Replication/backup/restore | Bảo vệ và khôi phục dữ liệu ứng dụng | Phục hồi bản backup database hoặc đồng bộ replica dữ liệu |

Nếu một Pod bị xóa, self-healing có thể tạo Pod mới. Nếu workload liên tục tăng tải, HPA có thể tăng replica. Nếu không có node để chạy Pod mới, Cluster Autoscaler có thể bổ sung node nếu được cài đặt và cấu hình. Nếu dữ liệu trong volume đã bị hỏng, cần cơ chế phục hồi dữ liệu của ứng dụng hoặc hệ thống storage.

Không nên coi “đủ số Pod” là bằng chứng ứng dụng đã phục hồi. Cần kiểm tra readiness, endpoint, latency, lỗi, replication lag, quorum và các chỉ số nghiệp vụ liên quan.

## 12. Chẩn đoán khi Pod không được thay thế hoặc không phục hồi

Một số lệnh hữu ích:

```bash
# Xem Deployment và số replica mong muốn/thực tế
kubectl get deployment orders-api -n production

# Xem ReplicaSet mà Deployment quản lý
kubectl get replicasets -n production -l app=orders-api

# Xem Pod, node và trạng thái
kubectl get pods -n production -l app=orders-api -o wide

# Xem chi tiết Pod, probe, container state và events
kubectl describe pod <pod-name> -n production

# Xem trạng thái node
kubectl get nodes
kubectl describe node <node-name>

# Xem sự kiện mới nhất trong namespace
kubectl get events -n production --sort-by=.metadata.creationTimestamp

# Theo dõi tiến trình rollout
kubectl rollout status deployment/orders-api -n production
kubectl rollout history deployment/orders-api -n production

# Xem log hiện tại và lần chạy trước của container
kubectl logs <pod-name> -n production -c api
kubectl logs <pod-name> -n production -c api --previous

# Kiểm tra endpoint của Service
kubectl get endpointslices -n production \
  -l kubernetes.io/service-name=orders-api
```

### 12.1. Bảng triệu chứng và hướng kiểm tra

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Pod bị xóa nhưng không có Pod thay thế | Không có controller quản lý, selector sai hoặc desired replica bằng 0 | Kiểm tra ownerReferences, Deployment, ReplicaSet và selector |
| Pod thay thế ở trạng thái Pending | Thiếu CPU/memory, PVC chưa bind, affinity/taint không phù hợp | `describe pod`, `describe node`, `describe pvc` và scheduler events |
| Pod ở CrashLoopBackOff | Tiến trình thoát liên tục, cấu hình sai, OOM hoặc liveness quá chặt | `logs --previous`, `describe pod`, exit code và probe events |
| Pod Running nhưng NotReady | Readiness thất bại hoặc dependency chưa sẵn sàng | Kiểm tra readiness endpoint, log và EndpointSlice |
| Node NotReady nhưng Pod cũ còn Unknown | Node mất kết nối; toleration/eviction chưa hoàn tất | Node conditions, taints, Pod tolerations và event |
| StatefulSet Pod mới không mount được volume | Volume chưa detach, CSI lỗi hoặc topology không phù hợp | PVC/PV, VolumeAttachment, CSI events và log storage |
| Deployment rollout bị dừng | Pod mới không Ready hoặc không đủ capacity | `rollout status`, `describe deployment`, Pod events và resource requests |
| Pod mới Ready nhưng ứng dụng vẫn lỗi | Ứng dụng chưa phục hồi state, sai config hoặc dependency lỗi | Application logs, SLO, replication/quorum và metric nghiệp vụ |

### 12.2. Xác định ai sở hữu Pod

Một Pod được tạo trực tiếp mà không có controller sẽ không tự được tạo lại khi bị xóa. Hãy kiểm tra `ownerReferences` trong Pod hoặc dùng `kubectl describe pod` để xác định ReplicaSet, StatefulSet, DaemonSet hay Job đang quản lý nó.

Nếu Pod do ReplicaSet quản lý, kiểm tra selector và `spec.replicas`. Nếu Pod không có owner reference, cần xác định ai hoặc hệ thống nào chịu trách nhiệm tạo lại. Không nên giả định mọi Pod trong cluster đều có cơ chế tự phục hồi.

## 13. Các giới hạn và lỗi thiết kế thường gặp

1. **Chỉ kiểm tra số Pod:** Pod có thể Running nhưng chưa Ready hoặc ứng dụng chưa đồng bộ dữ liệu. Theo dõi cả readiness và metric nghiệp vụ.
2. **Dùng liveness để kiểm tra dependency:** dependency tạm lỗi có thể khiến mọi container restart liên tục. Dùng readiness cho khả năng nhận traffic và thiết kế liveness tập trung vào tiến trình.
3. **Không khai báo controller:** Pod chạy trực tiếp không được tự tạo lại sau khi bị xóa. Dùng Deployment, StatefulSet, DaemonSet hoặc Job phù hợp.
4. **Selector chồng lấn:** nhiều controller có thể cùng nhận một Pod thuộc nhóm của mình. Thiết kế label và selector riêng biệt.
5. **Thiếu capacity dự phòng:** controller tạo Pod thay thế nhưng scheduler không tìm được node phù hợp. Tính requests, headroom và khả năng mở rộng node.
6. **Hiểu PDB là bảo vệ trước mọi lỗi:** PDB chỉ kiểm soát một số voluntary disruption qua Eviction API, không ngăn node failure hoặc mọi cách xóa Pod.
7. **Force delete Pod stateful quá sớm:** có thể tạo hai tiến trình cùng truy cập dữ liệu nếu node cũ vẫn hoạt động. Xác minh fencing và storage trước khi xử lý.
8. **Không thiết kế ứng dụng cho retry/restart:** Pod mới có thể xử lý lại cùng message hoặc tác vụ. Dùng idempotency, checkpoint và giao dịch phù hợp.
9. **Cho rằng self-healing sửa dữ liệu:** tạo Pod mới không phục hồi dữ liệu bị xóa hoặc hỏng. Cần replication, backup và restore.
10. **Không kiểm tra endpoint sau phục hồi:** Pod có thể Ready nhưng Service selector sai hoặc endpoint chưa được cập nhật như mong đợi. Kiểm tra EndpointSlice và request thực tế.

## 14. Câu hỏi tự kiểm tra

1. Desired state và actual state được dùng như thế nào trong reconciliation loop?
2. Container restart khác Pod replacement ở UID, IP và volume như thế nào?
3. Vì sao ReplicaSet có thể duy trì đủ số Pod nhưng workload vẫn không đủ endpoint Ready?
4. Deployment dùng `maxSurge` và `maxUnavailable` để kiểm soát rollout ra sao?
5. StatefulSet xử lý Pod replacement khác Deployment ở điểm nào?
6. Node controller dùng heartbeat, condition và taint để phản ứng với node failure như thế nào?
7. PDB bảo vệ loại gián đoạn nào và không bảo vệ loại nào?
8. Vì sao readiness probe thất bại không tự làm container restart?
9. Khi Pod thay thế Pending, cần kiểm tra những ràng buộc scheduling và storage nào?
10. Vì sao self-healing không thay thế replication, backup và restore dữ liệu?

Self-healing của Kubernetes là kết quả phối hợp giữa kubelet, controller, scheduler, node lifecycle và cơ chế networking. Khi một container lỗi, kubelet có thể restart tiến trình; khi Pod bị mất, workload controller tạo đối tượng thay thế; khi node lỗi, control plane phát hiện và điều phối Pod mới nếu cluster còn điều kiện. Hiểu đúng từng cấp độ giúp thiết kế probe, replica, storage, disruption policy và quy trình chẩn đoán phù hợp với trạng thái mong muốn của workload.
