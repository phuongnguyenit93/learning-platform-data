# Di chuyển workload có kiểm soát và tôn trọng giới hạn gián đoạn

Khi bảo trì node, thay node pool, nâng cấp hệ điều hành hoặc di chuyển workload sang hạ tầng mới, Kubernetes cần dừng Pod ở vị trí cũ và tạo Pod thay thế ở vị trí phù hợp. Quá trình này thường được gọi là drain và rescheduling. Nó không phải live migration: Pod cũ bị kết thúc theo vòng đời Kubernetes, controller tạo Pod mới và ứng dụng cần chịu được khoảng thời gian chuyển tiếp, bao gồm cả kết nối bị ngắt hoặc công việc phải retry.

Di chuyển an toàn đòi hỏi phối hợp ba yếu tố: **khả năng phục vụ còn lại**, **giới hạn gián đoạn tự nguyện** và **khả năng khởi chạy lại workload ở nơi mới**. PodDisruptionBudget (PDB) giúp giới hạn số Pod được phép gián đoạn qua Eviction API; scheduler cần đủ capacity và topology phù hợp để đặt Pod thay thế; ứng dụng cần graceful shutdown và khả năng phục hồi. Nếu chỉ chạy lệnh drain mà không kiểm tra các điều kiện này, dịch vụ có thể mất quorum, thiếu endpoint hoặc bị gián đoạn kéo dài.

Trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**, người học cần biết cách chuẩn bị node cho bảo trì, di chuyển workload theo từng bước, đọc PDB, xác minh capacity và storage, xử lý Pod không thể eviction, rồi đưa node trở lại cluster sau khi bảo trì hoàn tất.

## 1. Di chuyển Pod trong Kubernetes thực sự có nghĩa gì?

Pod là đơn vị triển khai và scheduling. Khi Pod bị eviction khỏi node, Kubernetes không chuyển nguyên trạng thái process và memory sang node khác. Với workload do Deployment, ReplicaSet, StatefulSet hoặc Job quản lý, controller sẽ tạo Pod thay thế theo desired state. Pod mới có thể có UID và IP khác; volume được gắn lại theo khả năng của storage backend.

Một lần drain thường gồm các hành động:

1. Ngăn scheduler đặt Pod mới lên node bằng cách đánh dấu node unschedulable.
2. Yêu cầu eviction các Pod phù hợp trên node.
3. API server kiểm tra admission và PDB nếu eviction đi qua Eviction API.
4. Kubelet kết thúc Pod theo termination grace period.
5. Controller phát hiện thiếu replica và tạo Pod thay thế.
6. Scheduler tìm node khác đáp ứng requests, affinity, taints, topology và storage constraints.
7. Pod mới khởi động, readiness thành công và endpoint được đưa trở lại phục vụ.

~~~mermaid
flowchart TD
    A["Chọn node cần bảo trì"] --> B["Cordon node"]
    B --> C["Kiểm tra PDB và capacity"]
    C --> D["Drain: Eviction API"]
    D --> E{"PDB cho phép?"}
    E -->|"Không"| F["Dừng, khôi phục health hoặc điều chỉnh kế hoạch"]
    F --> C
    E -->|"Có"| G["Pod cũ graceful termination"]
    G --> H["Controller tạo Pod thay thế"]
    H --> I["Scheduler chọn node phù hợp"]
    I --> J{"Có capacity và storage?"}
    J -->|"Không"| K["Pod Pending; xử lý capacity/constraint"]
    J -->|"Có"| L["Pod mới Ready"]
    L --> M["Xác nhận SLO và replica"]
    M --> N["Bảo trì node"]
    N --> O["Uncordon sau khi kiểm tra"]
~~~

Kết quả là workload được khởi chạy lại trên node khác nếu có thể. Ứng dụng có thể mất kết nối đang mở, phải thực hiện lại request hoặc khôi phục tác vụ dang dở. Vì vậy, cần xem drain như một sự kiện gián đoạn có kiểm soát, không phải một thao tác di chuyển trong suốt.

## 2. Cordon, drain và uncordon

Ba thao tác thường dùng khi bảo trì node:

| Thao tác | Tác dụng | Khi dùng |
|---|---|---|
| Cordon | Đánh dấu node unschedulable, ngăn Pod mới được schedule lên node. | Chuẩn bị bảo trì hoặc ngừng nhận workload mới. |
| Drain | Evict các Pod phù hợp khỏi node, thường thông qua Eviction API. | Di chuyển workload ra khỏi node trước khi bảo trì. |
| Uncordon | Cho phép scheduler đặt Pod mới lên node trở lại. | Sau khi bảo trì và xác minh node hoạt động bình thường. |

### 2.1. Cordon không di chuyển Pod đang chạy

Lệnh cordon chỉ thay đổi trạng thái schedulable của node. Các Pod đang chạy vẫn ở nguyên vị trí và tiếp tục hoạt động. Pod mới do controller tạo ra sẽ không được scheduler đặt lên node đó, trừ các trường hợp đặc biệt như Pod chỉ định node trực tiếp hoặc workload có hành vi scheduling riêng.

~~~bash
kubectl cordon worker-03
kubectl get nodes
~~~

Sau cordon, node thường hiển thị SchedulingDisabled. Điều này không có nghĩa node đã tắt hoặc Pod đã dừng.

### 2.2. Drain thực hiện eviction

Lệnh drain đánh dấu node không nhận Pod mới rồi yêu cầu eviction các Pod có thể di chuyển. Ví dụ:

~~~bash
kubectl drain worker-03 \
  --ignore-daemonsets \
  --timeout=10m
~~~

Cờ ignore-daemonsets cho phép drain bỏ qua Pod do DaemonSet quản lý. Những Pod này thường vẫn ở trên node cho đến khi node bị tắt hoặc DaemonSet controller thay đổi desired state; drain không xóa chúng.

Drain có thể bị chặn bởi PDB, Pod không được controller quản lý, local data, volume hoặc thời gian termination. Khi drain không hoàn tất, cần đọc thông báo và xác định Pod nào đang chặn, không mặc định dùng cờ force để bỏ qua mọi điều kiện.

### 2.3. Uncordon sau khi bảo trì

Sau khi node đã được vá, khởi động lại hoặc thay đổi cấu hình, kiểm tra node Ready, kubelet, container runtime, CNI, CSI và các DaemonSet thiết yếu trước khi cho scheduler dùng lại.

~~~bash
kubectl get node worker-03
kubectl describe node worker-03
kubectl uncordon worker-03
kubectl get pods -A -o wide
~~~

Uncordon chỉ cho phép scheduling trở lại. Nó không tự khôi phục Pod đã bị xóa nếu controller không còn desired replica hoặc workload không thể schedule vì constraints.

## 3. PodDisruptionBudget bảo vệ điều gì?

PodDisruptionBudget (PDB) đặt giới hạn gián đoạn tự nguyện cho một nhóm Pod được chọn bằng label selector. Nó thường được dùng để bảo vệ workload trong các thao tác như drain node hoặc công cụ gọi Eviction API.

PDB cho biết số Pod có thể bị gián đoạn tại một thời điểm mà vẫn giữ mức availability đã định. Hai cách khai báo phổ biến:

- **minAvailable:** số Pod tối thiểu phải còn available sau một eviction.
- **maxUnavailable:** số Pod tối đa có thể unavailable do disruption trong nhóm được chọn.

Chỉ chọn một trong hai trường cho một PDB. Giá trị có thể là số nguyên hoặc phần trăm. Với phần trăm, Kubernetes làm tròn theo quy tắc của API để tính số Pod; cần kiểm tra kết quả thực tế khi replica count nhỏ.

### 3.1. Ví dụ minAvailable

Một API có bốn replica và cần giữ ít nhất ba Pod available trong quá trình bảo trì:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: checkout-api-pdb
  namespace: production
spec:
  minAvailable: 3
  selector:
    matchLabels:
      app: checkout-api
~~~

Nếu cả bốn Pod đều healthy và available, PDB thường cho phép một voluntary disruption tại một thời điểm. Sau khi một Pod bị eviction, controller tạo Pod thay thế. PDB chỉ cho phép disruption tiếp theo khi số Pod available đã phục hồi đủ theo ngân sách.

PDB không bảo đảm Pod mới sẽ Ready ngay. Nếu Pod thay thế Pending do thiếu capacity hoặc lỗi startup, PDB có thể tiếp tục chặn drain node khác.

### 3.2. Ví dụ maxUnavailable

Với sáu replica, có thể cho phép tối đa một Pod unavailable trong nhóm:

~~~yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: worker-pdb
  namespace: batch
spec:
  maxUnavailable: 1
  selector:
    matchLabels:
      app: invoice-worker
~~~

Nếu mục tiêu là cho phép tối đa 20% replica bị gián đoạn, có thể dùng maxUnavailable: 20%. Cần lưu ý phần trăm được tính theo số replica hiện tại và làm tròn theo quy tắc API; với nhóm ít Pod, tỷ lệ phần trăm có thể tương đương một Pod hoặc lớn hơn dự kiến.

### 3.3. PDB không phải số replica mong muốn

Deployment hoặc StatefulSet khai báo desired replicas. PDB mô tả mức gián đoạn tự nguyện có thể chấp nhận. Hai cấu hình có liên quan nhưng không thay thế nhau.

Ví dụ Deployment có ba replica và PDB minAvailable 3. PDB không làm Deployment tạo thêm replica thứ tư; nó có thể chặn mọi eviction tự nguyện cho đến khi số Pod available vượt hoặc đáp ứng budget theo trạng thái hiện tại. Nếu chỉ có đúng ba Pod available, drain node chứa một Pod trong nhóm có thể bị chặn.

Muốn bảo trì node mà vẫn giữ ba Pod phục vụ, có thể cần tăng replica tạm thời lên bốn, chờ Pod mới Ready, rồi mới drain. Cần tính capacity cho replica bổ sung và xác nhận chúng được phân bố ở các node/failure domain khác nhau.

### 3.4. PDB chỉ bảo vệ voluntary disruption qua Eviction API

PDB chủ yếu được thực thi khi một client dùng Eviction API, chẳng hạn kubectl drain. Nó không ngăn được mọi loại gián đoạn:

- Node crash, mất điện hoặc mất kết nối đột ngột.
- Kernel panic hoặc phần cứng hỏng.
- Pod bị xóa trực tiếp bằng thao tác DELETE thông thường.
- Một số thao tác quản trị hoặc controller không đi qua Eviction API.
- Deployment hoặc StatefulSet thực hiện rolling update theo chiến lược riêng của controller.

Deployment rolling update được điều khiển bởi maxSurge và maxUnavailable trong Deployment strategy. PDB không thay thế các trường đó và không phải công cụ điều khiển rollout của Deployment/StatefulSet.

### 3.5. Selector phải khớp đúng workload

PDB chỉ tính các Pod được label selector chọn. Nếu selector không khớp, PDB có thể không bảo vệ workload như mong muốn. Với policy/v1, selector rỗng có thể chọn tất cả Pod trong namespace; tránh để selector rỗng ngoài chủ đích.

Một Pod được chọn bởi nhiều PDB có thể làm eviction bị từ chối vì budget không rõ ràng. Thiết kế selector không chồng lấn và kiểm tra danh sách Pod thực tế trước khi bảo trì.

### 3.6. Pod unhealthy và unhealthyPodEvictionPolicy

Nếu Pod đã unhealthy hoặc chưa Ready, PDB có thể làm drain bị chặn tùy trạng thái budget và policy. Trên cluster hỗ trợ trường unhealthyPodEvictionPolicy, có thể cân nhắc AlwaysAllow để cho phép eviction Pod không healthy; giá trị mặc định IfHealthyBudget có hành vi thận trọng hơn.

Không đổi policy chỉ để drain chạy qua. Hãy xác định Pod unhealthy có đang là bản sao cuối cùng, đang giữ dữ liệu hay đang trong quá trình phục hồi hay không. Kiểm tra phiên bản Kubernetes và semantics của API trước khi sử dụng trường này.

## 4. Đọc trạng thái PDB trước khi drain

Trước bảo trì, xem PDB và số Pod available:

~~~bash
kubectl get pdb -A
kubectl describe pdb checkout-api-pdb -n production
kubectl get pods -n production -l app=checkout-api
~~~

Các trường trạng thái thường cần chú ý (có thể xem qua kubectl describe pdb hoặc API status):

| Trường | Ý nghĩa |
|---|---|
| DISRUPTIONS ALLOWED | Số eviction tự nguyện hiện có thể được phép theo budget. |
| CURRENT / currentHealthy | Số Pod hiện đang healthy trong nhóm PDB. |
| DESIRED / desiredHealthy | Số Pod cần healthy theo policy hiện tại. |
| MIN AVAILABLE | Ngưỡng minAvailable được cấu hình, nếu dùng trường này. |
| EXPECTED PODS / expectedPods | Số Pod dự kiến thuộc nhóm được PDB chọn. |

Nếu disruptionsAllowed bằng 0, eviction tiếp theo có thể bị chặn. Điều đó có thể xảy ra vì workload đang thiếu replica Ready, PDB quá chặt, selector sai, hoặc Pod thay thế chưa phục hồi.

PDB không phải một hàng đợi đảm bảo eviction sẽ tự hoàn tất sau một khoảng thời gian. Khi budget không có chỗ, cần khôi phục availability, bổ sung replica/capacity hoặc thay đổi kế hoạch bảo trì.

## 5. Capacity phải đủ để đặt Pod thay thế

PDB cho phép gián đoạn theo availability; scheduler cần tài nguyên và vị trí hợp lệ để chạy Pod thay thế. Hai điều kiện phải cùng đạt.

Khi drain một node, requests của các Pod bị di chuyển cần được hấp thụ bởi các node còn lại. Tính capacity theo Node Allocatable và tổng requests đã được schedule, không chỉ nhìn CPU usage tức thời.

Một checklist capacity:

- CPU và memory allocatable còn lại trên node khác.
- Requests của Pod bị drain cộng với requests của workload hiện có.
- DaemonSet và system workload trên các node còn lại.
- HPA maxReplicas, Deployment maxSurge và Job parallelism.
- Taint/toleration, nodeSelector và node affinity.
- Pod anti-affinity và topology spread constraints.
- GPU, ephemeral storage và thiết bị chuyên dụng.
- Namespace ResourceQuota và LimitRange.
- PVC topology, volume attach limit và CSI capacity.
- Autoscaler có thể thêm node đúng node pool hay không và mất bao lâu.

### 5.1. Ví dụ capacity trước và sau drain

Cluster có bốn node, mỗi node có 8 CPU allocatable. Tổng capacity là 32 CPU. Các workload hiện tại đã request 24 CPU, phân bố tương đối đều. Một node cần bảo trì đang chạy workload có tổng request 6 CPU.

Ba node còn lại có tổng cộng 6 CPU allocatable chưa được request. Trên tổng số, phần này vừa đủ cho 6 CPU request cần reschedule nhưng không còn headroom. Nếu workload cần di chuyển là một Pod duy nhất request 6 CPU, không node nào có đủ 6 CPU trống riêng lẻ vì mỗi node chỉ còn khoảng 2 CPU; Pod đó sẽ Pending dù tổng capacity còn trống là 6 CPU. Nếu workload gồm nhiều Pod nhỏ, chúng có thể được phân bố nếu affinity, topology và các ràng buộc khác cho phép.

| Số liệu | Trước drain | Sau khi loại một node |
|---|---:|---:|
| Node | 4 | 3 |
| CPU allocatable | 32 CPU | 24 CPU |
| Tổng requests hiện tại | 24 CPU | 18 CPU còn chạy trên node khác |
| Requests cần reschedule | 6 CPU trên node bảo trì | Cần thêm 6 CPU vào ba node còn lại |
| Capacity khả dụng theo request | 8 CPU toàn cluster | Phải kiểm tra phân bố từng node và constraints |

Tổng capacity sau drain là 24 CPU, trong đó 18 CPU request đã ở trên ba node còn lại và cần thêm 6 CPU. Về tổng số, workload vừa khít và không còn headroom cho surge hoặc tải tăng. Pod lớn hơn phần capacity trống trên từng node, DaemonSet phát sinh thêm hoặc affinity/zone spread giới hạn vị trí đều có thể khiến Pod Pending dù phép cộng tổng cho thấy vừa đủ.

### 5.2. Cluster Autoscaler không phải giải pháp tức thời

Cluster Autoscaler hoặc node provisioning controller có thể thêm node khi Pod Pending vì thiếu capacity và có node group phù hợp. Quá trình này mất thời gian để cấp VM, bootstrap node, cài CNI/CSI và đăng ký node.

Không bắt đầu drain dựa trên giả định node mới sẽ xuất hiện ngay. Nếu bảo trì có deadline, cần có capacity dự phòng trước khi drain hoặc kế hoạch chuyển tải theo từng nhóm nhỏ. Kiểm tra Pod Pending và events để biết autoscaler có nhận diện được nhu cầu hay không.

## 6. Graceful termination và giới hạn thời gian gián đoạn

Khi Pod bị eviction, Kubernetes bắt đầu quy trình termination. Control plane cập nhật endpoint và kubelet xử lý lifecycle của Pod; thay đổi endpoint lan truyền bất đồng bộ đến proxy và dataplane. Ứng dụng cần ngừng nhận request mới, hoàn tất hoặc checkpoint công việc đang chạy rồi thoát trước khi hết termination grace period.

Các trường quan trọng:

- **terminationGracePeriodSeconds:** tổng thời gian cho quá trình kết thúc Pod trước khi container bị cưỡng bức dừng.
- **preStop:** lifecycle hook chạy trước khi kubelet gửi tín hiệu kết thúc process; thời gian hook nằm trong grace period.
- **SIGTERM:** tín hiệu ứng dụng thường nhận để bắt đầu graceful shutdown.
- **SIGKILL:** được gửi khi hết grace period mà container chưa thoát.

Ví dụ:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout-api
  namespace: production
spec:
  replicas: 4
  selector:
    matchLabels:
      app: checkout-api
  template:
    metadata:
      labels:
        app: checkout-api
    spec:
      terminationGracePeriodSeconds: 60
      containers:
        - name: api
          image: example/checkout-api:3.2.0
          lifecycle:
            preStop:
              httpGet:
                path: /drain
                port: 8080
~~~

Endpoint drain là logic do ứng dụng triển khai. Nó có thể chuyển server sang trạng thái không nhận request mới hoặc yêu cầu proxy đóng connection theo chính sách. Kubernetes không tự hiểu ý nghĩa endpoint này.

Cần kiểm tra thời gian request dài nhất, gRPC stream, WebSocket, message processing và flush dữ liệu. Nếu tác vụ có thể chạy lâu hơn grace period, cần checkpoint, retry hoặc cơ chế chuyển công việc an toàn. PDB không bảo vệ request đang mở khỏi bị ngắt khi Pod kết thúc.

## 7. Stateful workload và persistent storage

Di chuyển Pod stateless thường dễ hơn StatefulSet vì Pod mới có thể khởi động và lấy trạng thái từ dịch vụ bên ngoài. Stateful workload có thể gắn PVC, giữ identity theo ordinal và phụ thuộc topology của volume.

Trước khi drain node chứa StatefulSet, cần xác minh:

- Pod có PVC nào và PV nằm ở zone/node nào?
- StorageClass có volumeBindingMode WaitForFirstConsumer không?
- CSI driver hỗ trợ detach/attach sang node khác không?
- Volume có node affinity hoặc zone affinity cố định không?
- Ứng dụng có replication/quorum và dữ liệu đã đồng bộ chưa?
- Pod disruption có làm mất quorum hoặc leader không?
- Có backup và quy trình phục hồi đã kiểm chứng không?

### 7.1. Volume topology có thể ngăn rescheduling

Một PV local hoặc volume chỉ khả dụng trong một zone có thể khiến Pod thay thế không thể chạy ở node khác. Pod sẽ Pending dù PDB cho phép eviction và cluster còn CPU/memory.

Với local PersistentVolume, dữ liệu gắn với node cụ thể. Drain có thể làm Pod rời node nhưng PV vẫn bị ràng buộc vào node cũ; scheduler không thể tự sao chép dữ liệu sang node mới. Cần dùng giải pháp replication/backup hoặc kế hoạch bảo trì riêng cho workload đó.

Với cloud block volume, volume có thể attach lại trên node khác trong cùng zone nếu CSI và backend hỗ trợ. Nếu zone đó mất hoặc attach limit đã đạt, Pod có thể chờ lâu.

### 7.2. StatefulSet và quorum

Với database cluster hoặc hệ thống consensus, số Pod Ready không phải tiêu chí duy nhất. Cần xác nhận quorum, leader, replication lag và khả năng failover trước khi eviction member.

Ví dụ một hệ thống ba member cần quorum hai. Nếu hai member cùng bị drain hoặc một member đã lỗi trước đó, việc eviction thêm một member có thể làm hệ thống mất quorum. PDB minAvailable 2 có thể giúp giới hạn một disruption tự nguyện, nhưng không thay thế kiểm tra health và topology của database.

Nên bảo trì từng member theo runbook của ứng dụng, chờ member thay thế đồng bộ và tham gia quorum trước khi tiếp tục member tiếp theo.

## 8. DaemonSet, static Pod và Pod không được controller quản lý

Không phải mọi Pod trên node đều được drain giống nhau.

| Loại Pod | Hành vi khi drain | Lưu ý |
|---|---|---|
| Deployment/ReplicaSet | Thường được eviction; controller tạo Pod thay thế. | Kiểm tra replica và PDB. |
| StatefulSet | Có thể được eviction; controller tạo lại ordinal tương ứng. | Kiểm tra PVC, quorum và topology. |
| Job/CronJob | Pod có thể bị eviction và Job controller có thể tạo Pod thay thế tùy trạng thái. | Kiểm tra idempotency, retry và deadline. |
| DaemonSet | Drain bỏ qua khi dùng ignore-daemonsets; Pod vẫn gắn với node. | Không dùng drain để xóa DaemonSet Pod như workload thường. |
| Static/mirror Pod | Được kubelet quản lý qua manifest trên node; không thể xử lý như Pod thông thường qua API. | Cần quản lý manifest/node riêng. |
| Pod không có controller | Không có controller tạo lại sau khi bị xóa. | Drain thường yêu cầu force; cần xác nhận trước khi xóa. |

### 8.1. DaemonSet

DaemonSet đảm bảo Pod chạy trên các node phù hợp, ví dụ CNI, log agent hoặc node monitoring. Drain thường cần cờ ignore-daemonsets để bỏ qua các Pod này. Những Pod vẫn ở node và sẽ dừng khi node bị tắt hoặc khi DaemonSet/node policy thay đổi.

Không bỏ qua DaemonSet trong capacity planning. Khi node mới gia nhập, DaemonSet có thể tạo Pod hệ thống và sử dụng CPU/memory trước khi workload ứng dụng được schedule.

### 8.2. Pod không được quản lý

Pod tạo trực tiếp không có owner controller sẽ không tự xuất hiện lại sau khi bị eviction hoặc xóa. Kubectl drain thường từ chối xử lý các Pod này trừ khi dùng force.

Chỉ dùng force sau khi xác định owner, dữ liệu và khả năng tái tạo. Nếu Pod giữ trạng thái duy nhất hoặc tác vụ chưa checkpoint, xóa nó có thể làm mất dữ liệu hoặc công việc.

### 8.3. emptyDir và dữ liệu cục bộ

Drain có thể từ chối Pod sử dụng emptyDir nếu chưa xác nhận cho phép xóa dữ liệu. Cờ delete-emptydir-data cho phép drain tiếp tục và chấp nhận dữ liệu trong emptyDir bị mất khi Pod bị xóa.

Không dùng cờ này nếu ứng dụng lưu dữ liệu cần giữ trong emptyDir mà chưa có checkpoint hoặc bản sao khác. Dữ liệu trong writable container layer cũng không được bảo toàn khi Pod được tạo lại.

## 9. Các cờ drain và rủi ro

Một số cờ thường gặp:

| Cờ | Ý nghĩa | Cách sử dụng |
|---|---|---|
| ignore-daemonsets | Bỏ qua Pod do DaemonSet quản lý. | Thường dùng khi drain node thông thường. |
| delete-emptydir-data | Chấp nhận xóa dữ liệu emptyDir của Pod bị drain. | Chỉ dùng khi dữ liệu tạm có thể mất. |
| force | Cho phép xử lý Pod không được controller quản lý hoặc một số trường hợp drain thường từ chối. | Chỉ dùng sau khi xác minh owner và khả năng phục hồi. |
| grace-period | Ghi đè thời gian graceful termination cho Pod được drain. | Tránh đặt thấp hơn thời gian ứng dụng cần để shutdown. |
| timeout | Giới hạn tổng thời gian drain chờ hoàn tất. | Dùng để tránh thao tác treo vô hạn; timeout không có nghĩa Pod đã được drain. |
| disable-eviction | Dùng delete thay cho Eviction API, bỏ qua PDB. | Không dùng trong quy trình bảo trì thông thường. |

Ví dụ drain có chấp nhận emptyDir:

~~~bash
kubectl drain worker-03 \
  --ignore-daemonsets \
  --delete-emptydir-data \
  --timeout=15m
~~~

Cờ disable-eviction có thể bỏ qua PDB và làm gián đoạn vượt ngân sách. Không dùng nó để xử lý PDB đang chặn drain nếu chưa có quyết định break-glass, đánh giá blast radius và thông báo cho owner.

Không thêm force hoặc delete-emptydir-data theo thói quen. Đọc thông báo drain để xác định chính xác loại Pod đang chặn và chọn cờ phù hợp với dữ liệu cũng như chính sách.

## 10. Quy trình bảo trì node an toàn

Một quy trình bảo trì production nên có preflight, drain từng node, xác minh workload và hoàn tất node.

### Giai đoạn A: Preflight

1. Xác định node, lý do bảo trì, thời gian dự kiến và người chịu trách nhiệm.
2. Xem Pod đang chạy trên node và owner của từng Pod.
3. Xem PDB, disruptionsAllowed, current/desired và replica Ready.
4. Kiểm tra capacity trên node còn lại và khả năng autoscaling.
5. Kiểm tra PVC/PV, local storage, topology và volume attach.
6. Xác nhận database/quorum và trạng thái replication.
7. Kiểm tra alert, error rate, latency và SLO hiện tại.
8. Tạm dừng hoặc điều chỉnh CronJob/batch có thể tạo tải trong lúc bảo trì nếu cần.

Lệnh kiểm tra:

~~~bash
kubectl get node worker-03
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
kubectl get pdb -A
kubectl get pods -n production -l app=checkout-api
kubectl get pvc -A
kubectl get pv
kubectl describe node worker-03
~~~

### Giai đoạn B: Cordon và drain

Cordon node để ngăn Pod mới được schedule lên. Sau đó drain theo kế hoạch và theo dõi PDB, Pod termination, Pod Pending và endpoint availability.

~~~bash
kubectl cordon worker-03

kubectl drain worker-03 \
  --ignore-daemonsets \
  --timeout=15m
~~~

Nếu drain bị chặn:

- Đọc Pod và PDB đang ngăn eviction.
- Kiểm tra Pod Ready và controller có tạo được Pod thay thế không.
- Xác minh node khác còn capacity.
- Khôi phục health hoặc tăng replica tạm thời nếu phù hợp.
- Dừng thao tác nếu việc tiếp tục có thể làm mất availability/quorum.
- Không bypass PDB chỉ để hoàn thành maintenance nhanh hơn.

### Giai đoạn C: Xác minh node đã drain

~~~bash
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03
kubectl get pdb -A
kubectl get pods -n production -l app=checkout-api
kubectl get events -A --sort-by=.lastTimestamp
~~~

Xác nhận các Pod ứng dụng đã rời node hoặc chỉ còn DaemonSet/static Pod theo dự kiến. Kiểm tra Pod thay thế ở node khác đã Ready, Service có endpoint và SLO ổn định.

Nếu Pod thay thế Pending, chưa nên tắt node hoặc tiếp tục drain node khác. Điều tra FailedScheduling, volume attach, quota và topology.

### Giai đoạn D: Bảo trì và uncordon

Sau khi drain hoàn tất, thực hiện nâng cấp hoặc sửa node theo runbook hạ tầng. Khi node trở lại:

1. Kiểm tra node Ready và version kubelet phù hợp.
2. Kiểm tra CNI, CSI, runtime, kube-proxy hoặc dataplane.
3. Kiểm tra DaemonSet và system Pod.
4. Xác nhận không còn condition bất thường như MemoryPressure hoặc DiskPressure.
5. Uncordon node nếu node được phép nhận workload.
6. Theo dõi Pod được schedule trở lại và metric cluster.

~~~bash
kubectl get node worker-03
kubectl describe node worker-03
kubectl uncordon worker-03
kubectl get pods -A -o wide
~~~

Không uncordon node đang lỗi chỉ để làm giảm số node unschedulable. Nếu node cần cách ly, giữ cordon và xử lý theo quy trình sự cố.

## 11. Di chuyển workload sang node pool hoặc hạ tầng mới

Đôi khi mục tiêu không chỉ là bảo trì một node mà là chuyển workload từ node pool cũ sang node pool mới, ví dụ đổi instance type, tách batch khỏi online hoặc chuyển sang zone khác.

Quy trình cần cập nhật policy placement:

- Label node pool mới.
- Taints/tolerations nếu cần cô lập workload.
- Node affinity hoặc nodeSelector trong Pod template.
- Topology spread và anti-affinity.
- StorageClass, volume topology và CSI capability.
- Resource requests phù hợp với loại node mới.
- Cluster Autoscaler/node group có capacity và quota cloud.

Không nên cordon/drain toàn bộ node pool cũ trước khi xác nhận workload có thể chạy ở node pool mới. Nếu Pod template vẫn yêu cầu label chỉ tồn tại trên node cũ, Pod thay thế sẽ Pending sau drain.

Một chiến lược an toàn là mở node pool mới, kiểm tra scheduling bằng một phần replica hoặc workload thử nghiệm, tăng dần tỷ lệ workload, rồi mới drain node pool cũ theo từng node hoặc từng nhóm nhỏ.

## 12. Giới hạn số node drain đồng thời

Ngay cả khi mỗi PDB cho phép một disruption, drain nhiều node cùng lúc có thể làm tổng số Pod available giảm mạnh. PDB áp dụng theo nhóm Pod; nhiều PDB độc lập không nhất thiết bảo vệ dependency hoặc toàn bộ ứng dụng.

Ví dụ API có ba replica và PDB minAvailable 2, worker có năm replica và PDB minAvailable 4. Nếu drain hai node cùng lúc, cả hai nhóm có thể cùng mất một Pod. Mỗi PDB vẫn hợp lệ, nhưng database hoặc cache dùng chung có thể chịu tải dồn lên các Pod còn lại.

Cần đặt giới hạn concurrency cho maintenance:

- Một node mỗi failure domain tại một thời điểm, nếu mục tiêu là chịu lỗi node.
- Không drain đồng thời nhiều member của cùng StatefulSet/quorum.
- Theo dõi tổng Pod available và SLO, không chỉ PDB riêng lẻ.
- Chờ Pod thay thế Ready và workload ổn định trước khi tiếp tục.
- Tính cả rollout, HPA scale-down và sự cố ngoài kế hoạch đang diễn ra.
- Phối hợp nhiều đội để tránh hai quy trình maintenance chạy song song.

PDB không phải bộ điều phối maintenance toàn cluster. Một lịch bảo trì hoặc controller có thể cần giới hạn số node đồng thời và thứ tự theo zone.

## 13. Khi drain bị chặn hoặc workload không phục hồi

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Eviction bị từ chối vì PDB | disruptionsAllowed bằng 0 hoặc số Pod Ready thấp. | Kiểm tra PDB, khôi phục health hoặc tăng replica/capacity có kiểm soát. |
| Pod thay thế Pending | Thiếu CPU/memory, quota, taint, affinity hoặc topology. | Đọc FailedScheduling và kiểm tra node pool. |
| PVC không attach được | Volume zone-bound, attach limit hoặc CSI lỗi. | Kiểm tra PV topology, CSI events và storage backend. |
| Drain chờ lâu | Pod termination chậm, preStop hoặc grace period dài. | Kiểm tra logs, shutdown behavior và request đang mở. |
| Pod không có owner | Pod tạo thủ công, không có controller tái tạo. | Xác định owner và dữ liệu; không force trước khi có kế hoạch. |
| Drain báo emptyDir | Pod có dữ liệu tạm trong emptyDir. | Xác nhận dữ liệu có thể mất hoặc checkpoint trước khi dùng cờ cho phép xóa. |
| DaemonSet Pod còn trên node | Drain bỏ qua DaemonSet. | Hành vi dự kiến; kiểm tra DaemonSet trước khi tắt node. |
| StatefulSet không lên ở node khác | PV local hoặc volume topology không phù hợp. | Dùng quy trình storage/database riêng, phục hồi hoặc replication. |
| Node vẫn SchedulingDisabled | Drain/cordon đã đánh dấu node unschedulable. | Uncordon sau khi bảo trì và kiểm tra node hoàn tất. |

Khi drain thất bại giữa chừng, node thường vẫn ở trạng thái unschedulable. Đừng giả định lệnh thất bại đồng nghĩa không có Pod nào đã bị eviction. Kiểm tra lại Pod list, PDB và node condition trước khi retry hoặc uncordon.

## 14. Kịch bản thực tế: nâng cấp node pool của API

Một API production có sáu replica phân bố qua ba zone, mỗi zone hai Pod. PDB đặt minAvailable 5. Đội platform cần nâng cấp node pool gồm sáu worker.

Kế hoạch an toàn:

1. Xác nhận sáu Pod đều Ready và phân bố đúng hai Pod mỗi zone.
2. Kiểm tra PDB disruptionsAllowed hiện là 1.
3. Xác minh các zone còn capacity để nhận Pod mới và HPA không đang scale-down.
4. Drain một node có một Pod API.
5. Chờ Pod thay thế được schedule và Ready; kiểm tra EndpointSlice và API latency.
6. Xác nhận PDB trở lại disruptionsAllowed 1.
7. Tiếp tục node kế tiếp, không drain đồng thời nhiều node cùng zone.
8. Sau mỗi zone, xác nhận hai replica còn lại hoặc số replica mới phân bố đúng và SLO ổn định.
9. Hoàn tất nâng cấp, kiểm tra node và uncordon.
10. Đối chiếu số replica, PDB, error rate và latency sau bảo trì.

Nếu Pod thay thế Pending do zone capacity, dừng ở node hiện tại. Tăng capacity hoặc điều chỉnh kế hoạch placement trước khi tiếp tục. Không giảm minAvailable chỉ để lệnh drain chạy được nếu chưa có chấp thuận của owner dịch vụ và đánh giá availability.

## 15. Lệnh kiểm tra hữu ích

~~~bash
# Xem node và trạng thái schedulable
kubectl get nodes

# Xem Pod trên node cần bảo trì
kubectl get pods -A -o wide --field-selector spec.nodeName=worker-03

# Xem PDB toàn cluster
kubectl get pdb -A

# Xem chi tiết PDB
kubectl describe pdb checkout-api-pdb -n production

# Xem owner và điều kiện Pod
kubectl describe pod <pod-name> -n production

# Xem Pod Pending và scheduling events
kubectl get pods -A --field-selector=status.phase=Pending
kubectl get events -A --sort-by=.lastTimestamp

# Xem PV/PVC và StorageClass
kubectl get pv
kubectl get pvc -A
kubectl get storageclass

# Xem Deployment/StatefulSet replica
kubectl get deployment,statefulset -A

# Xem DaemonSet trên node pool
kubectl get daemonsets -A

# Xem node pressure và allocatable
kubectl describe node worker-03

# Đánh dấu node không nhận Pod mới
kubectl cordon worker-03

# Drain node, bỏ qua DaemonSet
kubectl drain worker-03 --ignore-daemonsets --timeout=15m

# Cho phép scheduling trở lại sau bảo trì
kubectl uncordon worker-03
~~~

Khi dùng lệnh trong production, thay node, namespace và selector theo môi trường thực tế. Các thao tác cordon/drain/uncordon cần được ghi nhận trong change log hoặc hệ thống vận hành của tổ chức.

## 16. Những hiểu lầm thường gặp

- **Drain là live migration:** drain kết thúc Pod cũ và controller tạo Pod mới; process memory và kết nối không được chuyển nguyên vẹn.
- **Cordon làm Pod đang chạy dừng:** cordon chỉ ngăn scheduling Pod mới, không eviction Pod hiện có.
- **PDB bảo vệ mọi loại sự cố:** PDB chủ yếu điều tiết voluntary disruption qua Eviction API, không ngăn node crash hoặc mọi thao tác xóa.
- **PDB điều khiển Deployment rollout:** Deployment rolling update dùng maxSurge/maxUnavailable; PDB không thay thế chiến lược đó.
- **PDB minAvailable 1 luôn cho phép drain:** nếu chỉ có một Pod available, eviction có thể bị chặn.
- **Node còn CPU tổng là drain được:** Pod thay thế còn phụ thuộc per-node capacity, affinity, taint, topology và storage.
- **DaemonSet Pod bị drain xóa:** drain thường bỏ qua DaemonSet; cần hiểu Pod đó vẫn ở node.
- **Pod bị eviction chắc chắn được tạo lại:** Pod không có controller có thể biến mất; Job và StatefulSet còn có deadline, storage và semantics riêng.
- **emptyDir được giữ khi Pod đổi node:** dữ liệu emptyDir mất khi Pod bị xóa.
- **PDB bảo vệ quorum tự động:** PDB không hiểu trạng thái leader, replication lag hoặc quorum của ứng dụng.
- **Drain thất bại nghĩa là không có thay đổi:** một số Pod có thể đã bị eviction trước khi lệnh dừng.
- **Uncordon là bước tự động sau drain:** node vẫn unschedulable cho đến khi được uncordon.
- **Có thể drain nhiều node song song vì mỗi PDB đều hợp lệ:** nhiều disruption độc lập vẫn có thể làm dependency hoặc toàn hệ thống quá tải.

## 17. Checklist trước, trong và sau di chuyển workload

### Trước khi drain

- [ ] Xác định node, lý do, thời gian và owner của workload.
- [ ] Kiểm tra Pod owner, replica Ready và phân bố theo node/zone.
- [ ] Kiểm tra PDB selector, minAvailable/maxUnavailable và disruptionsAllowed.
- [ ] Xác nhận capacity trên node còn lại.
- [ ] Kiểm tra HPA, rollout, Job và CronJob đang hoạt động.
- [ ] Kiểm tra taints, affinity, topology spread và node pool đích.
- [ ] Kiểm tra PVC/PV, local storage, volume attach và CSI.
- [ ] Xác nhận quorum, leader và replication của StatefulSet/database.
- [ ] Xác nhận graceful shutdown và termination grace period.
- [ ] Thống nhất giới hạn số node/failure domain drain đồng thời.

### Trong khi drain

- [ ] Cordon đúng node.
- [ ] Dùng Eviction API qua kubectl drain theo quy trình chuẩn.
- [ ] Theo dõi PDB và disruptionsAllowed.
- [ ] Theo dõi Pod Pending, scheduling events và volume attach.
- [ ] Chờ Pod thay thế Ready trước khi tiếp tục node tiếp theo.
- [ ] Theo dõi SLO, endpoint và dependency.
- [ ] Dừng nếu availability, quorum hoặc capacity không đạt.
- [ ] Chỉ dùng force hoặc bỏ qua eviction sau khi có quyết định break-glass.

### Sau bảo trì

- [ ] Xác nhận node Ready và system DaemonSet hoạt động.
- [ ] Kiểm tra CNI, CSI, runtime và kubelet.
- [ ] Uncordon node khi đủ điều kiện.
- [ ] Kiểm tra Pod scheduling và replica count.
- [ ] Xác nhận PDB, EndpointSlice và SLO ổn định.
- [ ] Khôi phục lịch batch hoặc CronJob đã tạm dừng.
- [ ] Ghi nhận kết quả và cập nhật runbook.

## 18. Câu hỏi tự kiểm tra

1. Cordon, drain và uncordon khác nhau như thế nào?
2. Vì sao drain không phải live migration?
3. PDB minAvailable và maxUnavailable biểu diễn hai kiểu giới hạn nào?
4. Vì sao PDB không bảo vệ node crash hoặc thao tác xóa Pod trực tiếp?
5. Deployment maxUnavailable khác PDB maxUnavailable ở điểm nào?
6. disruptionsAllowed bằng 0 có ý nghĩa gì khi drain?
7. Vì sao tăng replica tạm thời có thể cần thiết trước khi drain?
8. Những điều kiện nào khiến Pod thay thế Pending dù PDB cho phép eviction?
9. Vì sao local PV hoặc volume zone-bound có thể ngăn StatefulSet phục hồi ở node khác?
10. DaemonSet và static Pod được xử lý ra sao trong quá trình drain?
11. Cờ delete-emptydir-data và force có thể làm mất những bảo đảm nào?
12. Vì sao cần giới hạn số node drain đồng thời dù từng PDB riêng lẻ vẫn cho phép?
13. Graceful termination và terminationGracePeriodSeconds giúp giảm loại gián đoạn nào?
14. Sau khi bảo trì, cần kiểm tra gì trước khi uncordon node?

Di chuyển workload có kiểm soát là quá trình phối hợp giữa eviction, PDB, scheduling, capacity, storage và vòng đời ứng dụng. Cordon ngăn Pod mới vào node; drain yêu cầu eviction theo giới hạn disruption; controller và scheduler tạo Pod thay thế nếu có vị trí phù hợp; graceful termination giúp ứng dụng hoàn tất công việc; uncordon đưa node trở lại sau khi kiểm tra. Khi bảo trì theo từng node, theo dõi PDB và SLO, đồng thời xác minh capacity và dữ liệu trước mỗi bước, cluster có thể được nâng cấp hoặc tái phân bố workload mà vẫn giữ gián đoạn trong giới hạn đã định.

