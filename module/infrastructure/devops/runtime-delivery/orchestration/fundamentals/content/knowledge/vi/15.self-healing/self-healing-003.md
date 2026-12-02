# Phân biệt khởi động lại tiến trình, thay workload và chuyển sang nút khác

Trong module DEVOPS_ORCHESTRATION_FUNDAMENTALS, tự phục hồi (self-healing) là khả năng Kubernetes và ứng dụng phản ứng với lỗi để đưa workload trở lại trạng thái mong muốn. Tuy nhiên, “khởi động lại”, “tạo Pod thay thế” và “chuyển sang node khác” là ba hành động ở các lớp khác nhau. Nhầm lẫn giữa chúng dễ dẫn tới kỳ vọng sai về thời gian phục hồi, trạng thái dữ liệu và mức độ sẵn sàng của dịch vụ.

Khi một tiến trình trong container thoát, kubelet có thể khởi động lại container trong cùng Pod. Khi một Pod bị xóa hoặc mất, controller như ReplicaSet hoặc StatefulSet có thể tạo Pod mới để bù số replica. Pod mới chưa được gán node sẽ được scheduler chọn node phù hợp; nếu node cũ không còn khả dụng, Pod có thể được đặt lên node khác. Kubernetes không di chuyển bộ nhớ và tiến trình đang chạy từ node này sang node khác như một cơ chế live migration thông thường.

## 1. Ba cấp độ phục hồi

| Hành động | Thành phần chính | Điều gì được tạo lại? | Pod identity | Khi nào thường xảy ra? |
|---|---|---|---|---|
| Restart container | Kubelet và container runtime | Tiến trình/container trong Pod | Giữ nguyên Pod UID; container có container ID mới | Process thoát, liveness probe thất bại hoặc runtime cần khởi động lại container |
| Thay Pod/workload | Workload controller như ReplicaSet, StatefulSet hoặc Job controller | Pod object mới theo template hoặc trạng thái mong muốn | Pod UID mới; tên có thể mới hoặc được tái sử dụng theo controller | Pod bị xóa, eviction, node mất hoặc số replica thấp hơn mong muốn |
| Đặt Pod lên node khác | Scheduler phối hợp controller và kubelet | Pod chưa được gán node được bind vào node khả thi | Pod mới có UID mới; nodeName có thể khác | Pod cũ không còn tồn tại/được giải phóng và cluster có node khác đáp ứng ràng buộc |

Ba hành động có thể nối tiếp nhau nhưng không phải lúc nào cũng cùng xảy ra. Nếu container crash trong Pod đang tồn tại, kubelet có thể restart container mà không cần controller tạo Pod mới. Nếu Pod bị xóa, controller tạo Pod khác; scheduler có thể đặt Pod đó lên cùng node hoặc node khác. Chỉ khi node cũ không phù hợp hoặc không còn khả dụng thì việc đặt lên node khác mới là kết quả cần thiết.

~~~~mermaid
flowchart TD
    A[Sự cố được phát hiện] --> B{Pod object còn tồn tại?}
    B -->|Có| C{Container cần khởi động lại?}
    C -->|Có| D[Kubelet restart container trong Pod]
    C -->|Không| E[Pod tiếp tục chạy hoặc chờ điều kiện phục hồi]
    B -->|Không| F{Có controller duy trì workload?}
    F -->|Không| G[Không tự tạo Pod thay thế]
    F -->|Có| H[Controller tạo Pod mới theo desired state]
    H --> I[Pod mới chưa được gán node]
    I --> J[Scheduler lọc và chọn node]
    J --> K[Kubelet trên node đích tạo Pod sandbox và container]
~~~~

## 2. Restart container trong cùng Pod

Container restart là hành động ở cấp container. Pod object vẫn tồn tại với cùng UID và thường giữ nguyên Pod IP, volume mount và node placement. Container runtime tạo một container instance mới, nên container ID thay đổi; số lần restart được phản ánh trong trạng thái container.

Kubelet có thể restart container trong các tình huống:

- Process kết thúc với mã thoát khác 0 hoặc thoát theo cách được restart policy xử lý.
- Liveness probe thất bại liên tiếp vượt failure threshold.
- Startup probe thất bại quá ngưỡng trong giai đoạn khởi tạo.
- Runtime hoặc môi trường container gặp lỗi cần tạo lại container.

Restart policy của Pod quy định cách xử lý khi container kết thúc:

| restartPolicy | Hành vi khái quát |
|---|---|
| Always | Kubelet khởi động lại container khi nó kết thúc, bất kể exit code; đây là giá trị mặc định của Pod và là chính sách thường dùng cho Deployment/StatefulSet |
| OnFailure | Khởi động lại container khi kết thúc với lỗi |
| Never | Không tự khởi động lại container đã kết thúc |

Với workload được quản lý bởi Deployment hoặc StatefulSet, Pod template thường phải dùng restartPolicy Always. Job thường dùng OnFailure hoặc Never tùy cách thiết kế retry của tác vụ.

Restart không xóa Pod object. Dữ liệu trong bộ nhớ của process mất; dữ liệu trong writable layer của container có thể không còn sau khi container instance bị thay thế. Volume gắn với Pod như emptyDir vẫn tồn tại qua lần restart container khi Pod còn sống. PersistentVolume vẫn được mount theo vòng đời Pod và driver, nếu không có sự kiện khác làm tháo volume.

Một lần restart không đưa Pod sang node khác. Kubelet vẫn quản lý Pod trên node đã được gán. Nếu node không còn khả dụng, kubelet không thể thực hiện restart tại node đó; khi đó cần cơ chế phục hồi ở cấp Pod và node.

## 3. Liveness probe và process restart

Liveness probe cho kubelet biết tiến trình có còn hoạt động theo tiêu chí nội tại hay không. Khi probe thất bại liên tiếp vượt failure threshold, kubelet kết thúc container. Sau đó restartPolicy quyết định container có được khởi động lại hay không.

Liveness phù hợp để phát hiện deadlock hoặc trạng thái nội bộ không thể tự phục hồi. Nó không nên thất bại chỉ vì database hoặc API bên ngoài tạm thời mất kết nối; nếu mọi Pod cùng restart trong lúc dependency dùng chung lỗi, hệ thống có thể rơi vào restart storm.

Readiness probe có tác động khác: khi thất bại, Pod bị đánh dấu không Ready để ngừng nhận traffic thông thường, nhưng container không bị restart. Startup probe bảo vệ giai đoạn khởi tạo; nếu startup thất bại quá ngưỡng, kubelet kết thúc container.

~~~~yaml
containers:
  - name: api
    image: ghcr.io/example/api:1.0.0
    startupProbe:
      httpGet:
        path: /health/startup
        port: 8080
      periodSeconds: 5
      failureThreshold: 24
    readinessProbe:
      httpGet:
        path: /health/ready
        port: 8080
      periodSeconds: 5
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /health/live
        port: 8080
      periodSeconds: 10
      failureThreshold: 3
~~~~

Trong ví dụ, startup có ngân sách thử khởi tạo dài hơn. Readiness loại Pod khỏi traffic khi chưa phục vụ được; liveness chỉ yêu cầu restart khi trạng thái process thực sự không thể tiến triển.

## 4. Controller thay Pod để duy trì desired state

Kubernetes hoạt động theo mô hình khai báo trạng thái mong muốn. Người vận hành khai báo số replica, image và cấu hình; controller liên tục so sánh trạng thái thực tế với desired state rồi tạo hoặc xóa tài nguyên để thu hẹp chênh lệch.

Ví dụ Deployment yêu cầu ba replica. Nếu một Pod bị xóa, ReplicaSet nhận thấy chỉ còn hai Pod phù hợp và tạo Pod mới. Pod mới có UID khác và được tạo từ Pod template của Deployment. Nó có thể được đặt trên node cũ nếu node vẫn khả dụng và đáp ứng ràng buộc, hoặc trên node khác nếu scheduler chọn như vậy.

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      containers:
        - name: api
          image: ghcr.io/example/payments-api:2.0.0
          ports:
            - name: http
              containerPort: 8080
~~~~

Nếu một Pod bị xóa bằng API, ReplicaSet tạo Pod khác để duy trì ba replica. Nếu chỉ có một Pod độc lập được tạo trực tiếp bằng kind Pod, không có Deployment/ReplicaSet/StatefulSet đứng phía sau, Kubernetes không tự tạo Pod thay thế khi Pod đó bị xóa.

Controller chỉ duy trì đối tượng và số lượng theo quy tắc của nó. Nó không thể bảo đảm ứng dụng bên trong xử lý đúng, dữ liệu không hỏng hoặc dependency bên ngoài sẵn sàng. Pod mới có thể được tạo nhưng vẫn Pending, ImagePullBackOff, ContainerCreating hoặc NotReady.

## 5. Pod replacement khác container restart

Khi container restart, Pod UID và phần lớn cấu hình Pod không đổi. Khi controller thay Pod, một Pod object mới được tạo theo template và có UID mới. Với Deployment, tên Pod thường khác vì ReplicaSet tạo Pod với hậu tố mới. Với StatefulSet, Pod mới có thể dùng lại tên ordinal cũ như database-0, nhưng UID mới.

| Thuộc tính | Container restart | Pod replacement |
|---|---|---|
| Pod UID | Không đổi | Thay đổi |
| Container ID | Thay đổi | Thay đổi |
| Node placement | Giữ node đã gán | Scheduler có thể chọn node mới |
| Pod IP | Thường giữ nguyên trong cùng Pod sandbox | Thường được cấp lại và có thể khác |
| Bộ nhớ process | Mất | Mất |
| emptyDir | Thường còn khi Pod vẫn tồn tại | Pod mới có volume tạm mới |
| PVC | Tiếp tục gắn theo Pod | Có thể được mount lại nếu claim, topology và access mode phù hợp |
| Controller cần tạo Pod mới? | Không | Có, nếu workload được controller quản lý |

Không nên dựa vào Pod IP hoặc container ID làm định danh bền vững. Client nên truy cập workload qua Service/DNS; ứng dụng stateful cần dùng identity và volume theo mô hình phù hợp.

## 6. Đặt Pod mới lên node khác: scheduler làm gì?

Scheduler chỉ lập lịch Pod chưa được gán node. Nó lọc các node không đáp ứng yêu cầu, chấm điểm node khả thi rồi bind Pod vào node được chọn. Scheduler không lấy một process đang chạy rồi di chuyển bộ nhớ sang node khác.

Khi Pod cũ đã bị xóa hoặc controller tạo Pod thay thế, Pod mới ở trạng thái chưa được gán node. Scheduler có thể chọn node khác dựa trên:

- CPU và memory requests còn khả dụng.
- Node selector, required node affinity và taints/tolerations.
- Pod affinity/anti-affinity và topology spread constraints.
- Ràng buộc volume, zone và topology của storage.
- Host port, thiết bị hoặc tài nguyên mở rộng mà Pod yêu cầu.
- Chính sách scheduling và điểm ưu tiên.

Nếu không node nào đáp ứng, Pod tiếp tục Pending với sự kiện FailedScheduling. Việc node khác tồn tại không đồng nghĩa Pod chắc chắn chạy được ở đó; node đích phải đáp ứng toàn bộ ràng buộc.

~~~~mermaid
flowchart TD
    A[Controller tạo Pod thay thế] --> B[Pod chưa có nodeName]
    B --> C[Scheduler Filter]
    C --> D{Có node khả thi?}
    D -->|Không| E[Pod Pending / FailedScheduling]
    D -->|Có| F[Scheduler Score và chọn node]
    F --> G[Bind Pod vào node]
    G --> H[Kubelet tạo sandbox, mount volume và chạy container]
    H --> I[Startup và readiness probes]
    I --> J{Pod Ready?}
    J -->|Có| K[Service đưa endpoint vào nhóm phục vụ]
    J -->|Không| L[Pod tồn tại nhưng chưa nhận traffic]
~~~~

## 7. Điều gì xảy ra khi node gặp sự cố?

Khi node mất kết nối với control plane hoặc kubelet không còn báo trạng thái, control plane có thể đánh dấu node NotReady hoặc Unknown. Node controller có thể thêm taint như node.kubernetes.io/not-ready hoặc node.kubernetes.io/unreachable. Pod có toleration tương ứng trong một khoảng thời gian; khi hết thời gian và điều kiện eviction được thỏa mãn, Pod có thể bị xóa/evict khỏi node để controller tạo Pod thay thế.

Kubernetes thường tự thêm toleration 300 giây cho các taint not-ready và unreachable nếu Pod không khai báo toleration khác. Giá trị thực tế có thể thay đổi theo cấu hình, phiên bản và controller. Vì thế, phục hồi sau node failure không nhất thiết xảy ra ngay lúc node mất heartbeat; có thể có khoảng chờ để tránh phản ứng với một sự cố mạng ngắn.

Luồng khái quát:

1. Node không gửi heartbeat hoặc status đúng hạn.
2. Control plane đánh dấu node không sẵn sàng/không thể tiếp cận.
3. Taint được áp dụng và Pod toleration được tính đến.
4. Sau thời gian chờ và quy trình eviction, Pod cũ được giải phóng khỏi node theo trạng thái control plane.
5. Workload controller nhận thấy replica thiếu và tạo Pod thay thế.
6. Scheduler tìm node khác khả thi; kubelet node đích tạo Pod và mount volume nếu có thể.
7. Startup/readiness xác định khi nào Pod mới có thể phục vụ.

Đây là quá trình có nhiều bước và phụ thuộc trạng thái API, node controller, eviction, controller workload, scheduler, storage và mạng. Nếu node cũ chỉ bị partition chứ process vẫn chạy, cần cẩn trọng với việc tạo replica mới cho workload có trạng thái.

## 8. Không có live migration mặc định cho Pod

Pod không được Kubernetes di chuyển trực tiếp từ node A sang node B cùng với RAM, process state và các TCP connection đang mở. Khi cần chạy workload ở node khác, hệ thống thường kết thúc hoặc mất Pod cũ, tạo Pod mới và khởi tạo lại ứng dụng từ image, cấu hình, volume và trạng thái bền vững.

Điều này có một số hệ quả:

- Request đang xử lý có thể bị ngắt; client cần retry an toàn.
- Kết nối TCP, WebSocket hoặc gRPC stream có thể bị đóng.
- Bộ nhớ process và dữ liệu chỉ nằm trong writable layer có thể mất.
- Ứng dụng phải phục hồi trạng thái từ database, log, checkpoint hoặc PVC.
- Pod mới cần thời gian scheduling, image pull, attach/mount volume và startup.

Một số nền tảng ảo hóa có live migration cho máy ảo, nhưng đó là cơ chế ở tầng hypervisor/VM và không phải hành vi mặc định của Kubernetes Pod. Nếu ứng dụng cần chuyển tác vụ đang chạy, phải thiết kế checkpoint/resume hoặc cơ chế handoff ở tầng ứng dụng.

## 9. Workload controller nào có thể tạo Pod thay thế?

| Controller | Hành vi duy trì workload |
|---|---|
| Deployment/ReplicaSet | Duy trì số replica Pod theo template; thay Pod bị xóa để đạt desired replicas |
| StatefulSet | Duy trì Pod có ordinal và identity ổn định; Pod thay thế có thể dùng lại tên ordinal và PVC tương ứng |
| DaemonSet | Đảm bảo Pod phù hợp chạy trên các node được chọn; khi node mới tham gia, controller có thể tạo Pod trên node đó |
| Job | Tạo Pod để hoàn tất số lần chạy thành công theo completions và retry policy |
| CronJob | Tạo Job theo lịch; không phải cơ chế thay thế Pod dịch vụ liên tục |
| Pod độc lập | Không có controller cấp cao để tạo Pod mới khi Pod bị xóa |

Restart container và retry của Job cũng không giống nhau. Kubelet có thể restart container trong cùng Pod theo restartPolicy; Job controller có thể tạo Pod khác khi Pod thất bại theo backoffLimit và chính sách Job. Cần xác định tầng nào đang chịu trách nhiệm retry để tránh chạy trùng công việc.

## 10. Self-healing không sửa được mọi loại lỗi

Kubernetes có thể phát hiện và thay thế một số tài nguyên bị lỗi, nhưng không thể tự suy ra cách sửa mọi lỗi ứng dụng hoặc dữ liệu.

Kubernetes thường có thể:

- Restart container khi process thoát hoặc liveness/startup probe thất bại.
- Tạo Pod mới khi controller thấy số replica thấp hơn desired state.
- Đặt Pod mới lên node khả thi khi Pod cần được lập lịch lại.
- Đưa endpoint không Ready ra khỏi nhóm phục vụ thông thường.
- Tạo lại Pod do DaemonSet/StatefulSet/Deployment quản lý theo trạng thái mong muốn.

Kubernetes không tự bảo đảm:

- Khôi phục dữ liệu bị xóa hoặc database bị hỏng.
- Sửa bug khiến process crash ngay sau mỗi lần restart.
- Tạo thêm node nếu cluster không có autoscaler hoặc hạ tầng không cấp capacity.
- Chuyển RAM và connection đang mở sang Pod mới.
- Đảm bảo Pod mới mount được volume nếu storage backend lỗi hoặc topology không phù hợp.
- Ngăn split-brain trong ứng dụng stateful nếu ứng dụng không có quorum/fencing.
- Khôi phục dependency bên ngoài như DNS, database, API đối tác hoặc cloud service.

Self-healing cần được kết hợp với observability, backup, capacity planning, retry/idempotency, quorum và quy trình vận hành.

## 11. Readiness, liveness và startup trong quá trình phục hồi

Probe quyết định cách Kubernetes phản ứng với trạng thái container:

- Startup thất bại quá ngưỡng: kubelet kết thúc container; restart policy xử lý lần khởi động tiếp theo.
- Liveness thất bại quá ngưỡng: kubelet kết thúc container để khởi động lại.
- Readiness thất bại: container vẫn chạy nhưng Pod không Ready, endpoint không được dùng cho traffic thông thường.

Không dùng readiness như tín hiệu yêu cầu restart. Nếu Pod không thể phục vụ vì database đang bảo trì, readiness có thể false để ngừng traffic; liveness nên vẫn pass nếu process còn hoạt động đúng và có thể phục hồi khi database trở lại.

Khi Pod mới được tạo, startup probe có thể bảo vệ giai đoạn khôi phục dữ liệu hoặc khởi tạo dài. Chỉ sau startup thành công, readiness/liveness mới bắt đầu. Readiness cần chuyển true sau khi ứng dụng đủ điều kiện phục vụ; không nên trả Ready chỉ vì port đã mở nếu ứng dụng vẫn đang replay log hoặc tham gia quorum.

## 12. Ảnh hưởng của volume khi Pod chuyển node

Với Pod dùng emptyDir, dữ liệu gắn với Pod và node; Pod mới không nhận lại nội dung emptyDir cũ. Với PVC, Pod mới có thể mount lại volume bền vững nếu driver, access mode, topology và backend cho phép.

Một số điểm cần kiểm tra:

- **ReadWriteOnce (RWO):** volume thường được mount read-write trên một node tại một thời điểm; điều này không nhất thiết giới hạn chỉ một Pod nếu các Pod cùng node và driver hỗ trợ. Khi chuyển node, volume có thể cần detach khỏi node cũ trước khi attach sang node mới.
- **ReadWriteMany (RWX):** backend hỗ trợ mount read-write từ nhiều node; filesystem hoặc ứng dụng vẫn cần xử lý đồng thời và locking.
- **ReadOnlyMany (ROX):** volume có thể được mount read-only trên nhiều node nếu driver hỗ trợ.
- **ReadWriteOncePod (RWOP):** giới hạn volume được mount read-write bởi một Pod trong cluster theo hỗ trợ của CSI và phiên bản Kubernetes.

Nếu node cũ không phản hồi, thao tác detach có thể bị trì hoãn hoặc cần quy trình fencing của storage provider. Không nên force attach cùng một block volume cho node mới khi node cũ có thể vẫn ghi; hai node cùng ghi vào filesystem không hỗ trợ multi-writer có thể làm hỏng dữ liệu.

Với PV có topology theo zone, scheduler cần chọn node nằm trong vùng có thể truy cập volume. Nếu chỉ còn node ở zone khác, Pod có thể Pending dù CPU và memory còn đủ. Self-healing của Pod không thể tự di chuyển dữ liệu vật lý sang zone khác trừ khi storage system có khả năng replication hoặc failover tương ứng.

## 13. StatefulSet: identity ổn định nhưng không tự bảo đảm dữ liệu

StatefulSet phù hợp với workload cần ordinal, network identity và PVC riêng. Nếu Pod database-1 bị mất, StatefulSet controller có thể tạo Pod database-1 mới. Pod mới có UID mới nhưng tên/ordinal ổn định và thường tham chiếu PVC tương ứng.

Việc dùng lại PVC giúp ứng dụng phục hồi dữ liệu, nhưng không chứng minh dữ liệu nhất quán. Database cần replay log, kiểm tra trạng thái replication, tham gia election hoặc thực hiện recovery theo giao thức của nó. Nếu volume cũ còn được gắn trên node lỗi, cần xác nhận detach/fencing trước khi khởi chạy writer mới.

StatefulSet cũng không tự động thay thế cơ chế consensus. Nếu một cụm ba member chỉ còn một member có thể liên lạc, tạo Pod thứ tư hoặc restart member không nhất thiết khôi phục quorum. Phải tuân theo quy trình membership và recovery của database.

## 14. PDB và các kiểu gián đoạn

PodDisruptionBudget (PDB) giới hạn số Pod khả dụng có thể bị gián đoạn bởi một số thao tác voluntary disruption dùng Eviction API, chẳng hạn kubectl drain. PDB giúp bảo trì node có kiểm soát, nhưng không ngăn mọi sự cố:

- Node crash hoặc mất điện là involuntary disruption.
- Node-pressure eviction do kubelet không được PDB ngăn chặn.
- Lỗi process và liveness restart không phải eviction được PDB bảo vệ.
- Xóa Pod trực tiếp bằng một số thao tác không đi qua Eviction API có thể không tuân thủ PDB.

Ví dụ PDB cho dịch vụ ba replica:

~~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: payments-api
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: payments-api
~~~~

PDB này yêu cầu giữ ít nhất hai Pod khả dụng đối với các eviction được PDB hỗ trợ. Nó không tạo replica mới, không tăng capacity và không đảm bảo hai Pod còn lại nằm trên hai node độc lập. Cần kết hợp PDB với topology spread, anti-affinity và số replica phù hợp.

## 15. Phân tán replica để một node lỗi không làm mất toàn bộ dịch vụ

Nếu tất cả replica nằm trên cùng một node, node failure có thể làm toàn bộ workload mất khả năng phục vụ. Có thể dùng topology spread constraints để phân bố Pod qua các node hoặc zone:

~~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: payments-api
spec:
  replicas: 3
  selector:
    matchLabels:
      app: payments-api
  template:
    metadata:
      labels:
        app: payments-api
    spec:
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: DoNotSchedule
          labelSelector:
            matchLabels:
              app: payments-api
      containers:
        - name: api
          image: ghcr.io/example/payments-api:2.0.0
~~~~

Với ba replica và đủ node, constraint trên cố gắng phân bố Pod đều theo hostname. Nếu không có node phù hợp, Pod có thể Pending vì DoNotSchedule. Cần lựa chọn whenUnsatisfiable theo yêu cầu availability và capacity; phân tán cứng có thể ngăn scheduling khi cluster thiếu node.

## 16. Eviction, drain và node failure khác nhau

| Tình huống | Ai khởi tạo? | Mục tiêu | PDB có tác dụng? |
|---|---|---|---|
| Liveness restart | Kubelet | Khởi động lại container không còn khỏe | Không |
| Pod bị xóa và controller thay thế | API/controller | Đưa replica về desired state | Xóa trực tiếp không mặc nhiên qua PDB |
| Node-pressure eviction | Kubelet | Giải phóng tài nguyên để bảo vệ node | Không |
| kubectl drain | Người vận hành qua Eviction API | Bảo trì node có kiểm soát | Có, theo quy tắc Eviction API |
| Node mất kết nối | Node/control plane controllers | Phát hiện node lỗi và xử lý Pod sau các ngưỡng/toleration | Không bảo vệ khỏi node failure |

Drain node chủ động đánh dấu node không nhận Pod mới và evict Pod theo quy trình. Nếu PDB không cho phép eviction, drain có thể bị chặn hoặc phải chờ. Node failure thì không có cơ hội chờ ứng dụng dừng êm trên node; control plane phải xử lý tình trạng node không thể liên lạc và tránh tạo replica mới quá sớm khi node cũ có thể chỉ đang partition.

## 17. Force delete và nguy cơ hai instance cùng chạy

Khi node không phản hồi, xóa Pod bằng force delete có thể loại API object mà không xác nhận process cũ đã dừng trên node. Controller có thể tạo Pod thay thế. Nếu node cũ thực tế vẫn chạy nhưng bị cô lập mạng, hai instance có thể cùng tồn tại.

Với workload stateless, tình huống này có thể gây request trùng hoặc xử lý job lặp. Với database hoặc workload ghi vào volume, rủi ro lớn hơn: hai writer có thể cùng thao tác trên dữ liệu hoặc storage. Cần dùng fencing, lease/epoch, cơ chế single-writer và quy trình storage detach an toàn trước khi ép xóa.

Force delete không phải cách thông thường để tăng tốc self-healing. Trước khi dùng, cần xác minh node đã tắt hoặc tiến trình cũ không thể tiếp tục ghi, đồng thời hiểu rõ hậu quả đối với volume và dữ liệu.

## 18. HPA và Cluster Autoscaler không thay thế self-healing

Horizontal Pod Autoscaler điều chỉnh số replica theo metric và mục tiêu scale. Nó không sửa một Pod crash loop, không khôi phục dữ liệu và không chuyển process sang node khác. Deployment controller vẫn chịu trách nhiệm duy trì replica; HPA thay đổi desired replica count.

Cluster Autoscaler hoặc cơ chế node provisioning có thể bổ sung node khi Pod Pending vì thiếu capacity và cluster được cấu hình hỗ trợ. Nó không đảm bảo mọi Pod Pending đều được giải quyết: ràng buộc affinity, quota, zone, storage topology hoặc loại instance có thể không có node phù hợp.

Node auto-repair của nhà cung cấp hạ tầng có thể thay node lỗi, nhưng đó là cơ chế của hạ tầng. Kubernetes vẫn cần workload controller, scheduler, storage và network hoạt động để Pod mới phục hồi.

## 19. Theo dõi quá trình tự phục hồi

Để biết workload đã thực sự phục hồi, cần theo dõi cả object, container và khả năng phục vụ:

| Tín hiệu | Điều cần xác minh |
|---|---|
| Pod UID và restartCount | Container restart hay Pod đã được thay thế? |
| Container ID và Last State | Process kết thúc vì lỗi gì? Có OOMKilled hoặc probe failure không? |
| Pod phase và conditions | Pod Pending, Running, Ready hay Failed? |
| NodeName | Pod mới được đặt trên node nào? |
| Events | Có FailedScheduling, FailedMount, FailedAttachVolume, eviction hoặc image pull error không? |
| Desired/current/ready replicas | Controller đã tạo đủ Pod và có bao nhiêu Pod phục vụ được? |
| EndpointSlice | Pod mới đã được công bố làm endpoint Ready chưa? |
| Volume attachment | Volume đã detach khỏi node cũ và attach/mount vào node mới chưa? |
| Application metrics | Error rate, latency và throughput đã trở lại bình thường chưa? |

Chỉ thấy Pod ở trạng thái Running chưa đủ kết luận dịch vụ phục hồi. Pod có thể chưa Ready, ứng dụng chưa tham gia quorum hoặc Service chưa có endpoint phù hợp.

## 20. Lệnh kiểm tra từng cấp độ

~~~~bash
# Xem Pod, node, IP và restart count
kubectl get pods -l app=payments-api -o wide

# Xem UID, nodeName và trạng thái container
kubectl get pod <pod-name> -o yaml

# Xem lý do restart, probe và Events
kubectl describe pod <pod-name>

# Xem log container hiện tại
kubectl logs <pod-name> -c api

# Xem log lần chạy trước sau khi container restart
kubectl logs <pod-name> -c api --previous

# Xem desired/current/ready replicas
kubectl get deployment payments-api
kubectl get replicasets -l app=payments-api

# Xem tình trạng node
kubectl get nodes -o wide
kubectl describe node <node-name>

# Xem endpoint Service
kubectl get endpointslice \
  -l kubernetes.io/service-name=payments-api -o yaml

# Xem PVC và PV liên quan
kubectl get pvc -A
kubectl get pv

# Xem các sự kiện gần đây
kubectl get events -A --sort-by=.lastTimestamp
~~~~

Để phân biệt restart và replacement, so sánh Pod UID trước/sau sự cố. Nếu UID giữ nguyên nhưng restartCount tăng và container ID đổi, đó thường là container restart. Nếu UID đổi, controller đã tạo Pod object mới. Để biết có chuyển node hay không, so sánh spec.nodeName của Pod cũ và Pod mới.

## 21. Quy trình điều tra một sự cố tự phục hồi

1. **Xác định phạm vi:** một container, một Pod, một node hay nhiều replica cùng lỗi?
2. **Kiểm tra identity:** Pod UID có đổi không; restartCount tăng hay controller tạo Pod mới?
3. **Tìm nguyên nhân ban đầu:** process exit, liveness/startup probe, OOM, node pressure, node unreachable hay thao tác xóa?
4. **Kiểm tra controller:** desired replicas có được duy trì không; ReplicaSet/StatefulSet có tạo Pod thay thế không?
5. **Kiểm tra scheduling:** Pod mới được bind node nào; nếu Pending, đọc FailedScheduling và kiểm tra resource/affinity/taint/volume.
6. **Kiểm tra storage/network:** volume đã attach/mount chưa; Pod IP, DNS, Service và NetworkPolicy hoạt động chưa?
7. **Kiểm tra readiness:** Pod mới đã Ready và xuất hiện trong EndpointSlice chưa?
8. **Xác minh nghiệp vụ:** request thật, latency, error rate, queue và dữ liệu có bình thường không?
9. **Kiểm tra nguy cơ trùng instance:** đặc biệt khi node cũ bị partition hoặc dùng force delete; xác minh fencing và quyền ghi.

Không nên chỉ tăng replica hoặc xóa Pod lặp lại nếu nguyên nhân gốc là image lỗi, secret sai, volume không mount được hoặc ứng dụng crash ngay khi khởi động. Những thao tác đó có thể tạo thêm Pod nhưng không đưa workload về trạng thái khỏe.

## 22. Tình huống: container crash nhưng Pod vẫn còn

Một Deployment có ba replica. Process trong container của Pod A thoát với exit code khác 0. Kubelet ghi nhận trạng thái terminated và áp dụng restartPolicy Always. Container mới được tạo trong cùng Pod; Pod UID không đổi, restartCount tăng. Khi container khởi động xong và readiness thành công, Pod tiếp tục nhận traffic.

Trong tình huống này, controller không cần tạo Pod mới vì số Pod object vẫn đủ ba. Scheduler không tham gia vì Pod đã được gán node. Nếu nguyên nhân là bug khiến process thoát ngay lập tức, container có thể rơi vào CrashLoopBackOff; cần sửa nguyên nhân ứng dụng hoặc cấu hình thay vì kỳ vọng restart tự khắc phục.

## 23. Tình huống: node mất và Pod được đặt lên node khác

Một Deployment có ba replica trên ba node. Node A mất nguồn. Control plane không nhận heartbeat, đánh dấu node không sẵn sàng và xử lý taint/toleration theo cấu hình. Sau khi Pod cũ được giải phóng khỏi trạng thái điều khiển, ReplicaSet tạo Pod thay thế. Scheduler chọn node B còn đủ tài nguyên và đáp ứng affinity. Kubelet node B tải image, tạo sandbox, mount volume và chạy container. Readiness probe chỉ thành công sau khi API khởi tạo xong.

Trong thời gian chờ, số replica Ready có thể giảm còn hai. Nếu không có capacity trên node B/C, Pod mới sẽ Pending. Nếu Pod dùng PVC gắn với zone A, volume topology có thể ngăn Pod chạy ở node khác zone. Nếu storage hỗ trợ replication/failover liên zone, cần thực hiện theo chính sách backend.

## 24. Những điểm cần nắm vững

- Container restart xảy ra trong cùng Pod; Pod UID thường giữ nguyên, container ID thay đổi và restartCount tăng.
- Readiness thất bại chỉ loại Pod khỏi traffic thông thường; liveness/startup thất bại quá ngưỡng có thể khiến kubelet restart container.
- Controller như ReplicaSet/StatefulSet tạo Pod thay thế để duy trì desired state; Pod mới có UID mới.
- Pod mới chưa được gán node sẽ được scheduler chọn node phù hợp; scheduler không live-migrate process đang chạy.
- Node failure có thể cần thời gian phát hiện, taint, toleration và eviction trước khi Pod thay thế được tạo.
- Pod độc lập không có workload controller thì không tự được tạo lại sau khi bị xóa.
- PVC có thể được mount lại trên node khác nếu access mode, topology, CSI và backend cho phép; emptyDir không mang dữ liệu sang Pod mới.
- PDB giúp giới hạn voluntary eviction qua Eviction API, không ngăn node failure, liveness restart hoặc node-pressure eviction.
- HPA thay đổi số replica; Cluster Autoscaler bổ sung node khi được cấu hình; chúng không thay thế controller self-healing hoặc backup.
- Pod Running chưa đồng nghĩa workload đã phục hồi; cần xác nhận Ready, EndpointSlice, storage, network và metric nghiệp vụ.

Khi phân biệt đúng restart container, thay Pod và lập lịch Pod mới trên node khác, người vận hành có thể xác định thành phần nào đang phục hồi, ước lượng thời gian gián đoạn và bảo vệ dữ liệu trong các tình huống process crash, Pod bị xóa hoặc node gặp sự cố.
