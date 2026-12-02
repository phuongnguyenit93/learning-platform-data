# Phân biệt khởi động lại tại chỗ với tạo bản sao thay thế

Trong Kubernetes, khi một ứng dụng gặp lỗi, có hai hành động thường bị gọi chung là “restart”: kubelet khởi động lại container ngay trong Pod hiện tại, hoặc một controller tạo Pod mới để thay thế Pod cũ. Hai hành động này khác nhau về danh tính Pod, vòng đời dữ liệu tạm, địa chỉ mạng, node có thể được chọn và cách hệ thống duy trì số bản sao mong muốn.

**Khởi động lại tại chỗ** thường có nghĩa là container được tạo lại trong cùng một Pod. Pod vẫn giữ UID và danh tính của nó; container có ID mới và bộ đếm restart tăng. **Tạo Pod thay thế** có nghĩa là Pod cũ kết thúc hoặc bị xóa, sau đó controller tạo một Pod object mới. Pod mới có UID khác, có thể nhận IP và node khác, và có vòng đời lưu trữ tạm riêng.

Phân biệt đúng hai cơ chế giúp người vận hành chọn đúng cách xử lý sự cố, hiểu dữ liệu nào còn tồn tại, đọc đúng tín hiệu từ Kubernetes và tránh thao tác gây gián đoạn ngoài dự kiến. Đây là kiến thức nền tảng khi học vòng đời workload, self-healing, rollout và scheduling trong module **DEVOPS_ORCHESTRATION_FUNDAMENTALS**.

## 1. Hai loại hành động ở hai cấp độ khác nhau

Kubernetes quản lý workload thông qua nhiều đối tượng. Pod là đơn vị nhỏ nhất có thể được lập lịch; một Pod có thể chứa một hoặc nhiều container chạy cùng node và chia sẻ một số tài nguyên như network namespace và volume. Kubelet trên node quản lý vòng đời container trong Pod. Các controller ở control plane quản lý số lượng và vòng đời của Pod theo loại workload.

Vì vậy, cần tách hai câu hỏi:

- **Container trong Pod có cần chạy lại không?** Đây là quyết định ở cấp container, thường do kubelet thực hiện theo restart policy hoặc kết quả liveness/startup probe.
- **Pod có còn phù hợp để tồn tại không?** Nếu Pod bị xóa, bị evict, kết thúc hoặc cần được thay thế trong quá trình rollout, controller quản lý workload có thể tạo Pod mới để đáp ứng trạng thái mong muốn.

~~~mermaid
flowchart TD
    A["Container gặp lỗi hoặc probe thất bại"] --> B{"Pod còn được giữ lại?"}
    B -->|"Có"| C["Kubelet khởi động lại container"]
    C --> D["Pod giữ nguyên UID"]
    B -->|"Không: Pod bị xóa / kết thúc / thay thế"| E["Controller quan sát thiếu Pod"]
    E --> F["Tạo Pod object mới"]
    F --> G["Pod mới có UID mới"]
    G --> H["Scheduler và kubelet đưa workload lên node"]
~~~

Một cách diễn đạt chính xác là: Kubernetes thường khởi động lại **container bên trong Pod**, còn khi cần thay Pod, controller tạo **Pod object mới**. Pod không được “restart tại chỗ” theo cùng nghĩa với container.

## 2. Khởi động lại container tại chỗ

### 2.1. Cơ chế hoạt động

Kubelet theo dõi container trong Pod. Khi tiến trình trong container kết thúc, kubelet dựa vào trường restartPolicy của Pod để quyết định có khởi động lại container hay không. Với workload do Deployment quản lý, restartPolicy của Pod phải là Always; đây cũng là giá trị mặc định của Pod thông thường.

Nếu chính sách cho phép, kubelet yêu cầu container runtime tạo container mới từ cùng Pod spec. Container mới có container ID mới. Pod object vẫn là đối tượng cũ, vì vậy:

- UID của Pod không đổi.
- Tên Pod và namespace không đổi.
- Pod IP thường giữ nguyên trong lần restart container đó.
- Node đã gán cho Pod không đổi.
- Bộ đếm restart của container tăng.
- Container có writable layer mới; dữ liệu chỉ nằm trong filesystem riêng của container cũ không được xem là dữ liệu bền vững.

Container runtime có thể cần tạo lại tiến trình và môi trường container, nhưng điều đó không đồng nghĩa tạo Pod object mới. Network namespace và các volume gắn với Pod được quản lý theo vòng đời Pod, không phải vòng đời riêng của một lần chạy container.

### 2.2. restartPolicy quyết định điều gì?

Trường **spec.restartPolicy** thuộc Pod spec và có ba giá trị:

| Giá trị | Hành vi khi container kết thúc |
|---|---|
| **Always** | Kubelet luôn thử khởi động lại container, bất kể exit code. Đây là chính sách mặc định cho Pod và là chính sách bắt buộc của Pod do Deployment, ReplicaSet, StatefulSet và DaemonSet quản lý. |
| **OnFailure** | Kubelet khởi động lại container khi container kết thúc với exit code khác 0. |
| **Never** | Kubelet không khởi động lại container sau khi nó kết thúc. |

Với Job, restartPolicy thường được chọn là OnFailure hoặc Never tùy cách muốn xử lý lần thử lại. OnFailure cho phép kubelet khởi động lại container trong cùng Pod khi container kết thúc với lỗi. Never để container kết thúc; khi Pod thất bại, Job controller có thể tạo Pod khác theo backoffLimit. Với OnFailure, Job cũng tính các lần container restart khi đánh giá số lần thử. Vì vậy, restartCount của container và số Pod thử lại là hai tín hiệu khác nhau cần đọc cùng nhau.

Với Deployment, không thể đặt restartPolicy là OnFailure hoặc Never cho Pod template. Deployment dùng Always để duy trì ứng dụng chạy liên tục. Nếu container thoát, kubelet thử khởi động lại nó trong Pod hiện tại.

### 2.3. Các tình huống thường dẫn đến container restart

Container có thể được khởi động lại khi:

- Tiến trình kết thúc và restartPolicy cho phép khởi động lại.
- Liveness probe thất bại liên tiếp vượt ngưỡng cấu hình; kubelet kết thúc container và khởi động lại theo restartPolicy.
- Startup probe thất bại liên tiếp vượt ngưỡng; kubelet kết thúc container và khởi động lại theo restartPolicy.
- Container bị OOMKilled do vượt giới hạn bộ nhớ hoặc node gặp áp lực bộ nhớ, tùy tình huống và chính sách.

Readiness probe có vai trò khác. Khi readiness probe thất bại, Pod được đánh dấu không sẵn sàng để nhận traffic qua Service tương ứng. Kết quả này tự nó không khiến kubelet restart container.

Bảng sau tóm tắt:

| Tín hiệu hoặc sự kiện | Hành động điển hình | Có tự tạo Pod mới không? |
|---|---|---|
| Tiến trình thoát, restartPolicy là Always | Kubelet khởi động lại container trong Pod. | Không. |
| Liveness probe thất bại đủ ngưỡng | Kubelet khởi động lại container. | Không. |
| Startup probe thất bại đủ ngưỡng | Kubelet khởi động lại container. | Không. |
| Readiness probe thất bại | Pod không được xem là Ready; endpoint phục vụ traffic được cập nhật. | Không. |
| Container bị OOMKilled trong Pod do Deployment quản lý | Kubelet thường khởi động lại container theo Always. | Thường không; Pod vẫn có thể giữ nguyên. |
| Pod bị xóa khỏi API | Controller quản lý workload có thể tạo Pod khác để duy trì trạng thái mong muốn. | Có, nếu có controller và chính sách tương ứng. |
| Pod bị evict hoặc kết thúc | Controller có thể tạo Pod thay thế để duy trì workload. | Có, nếu workload được controller quản lý. |

### 2.4. Backoff khi restart liên tục

Nếu container liên tục thoát ngay sau khi khởi động, kubelet tăng thời gian chờ giữa các lần restart để tránh vòng lặp khởi động quá dày. Người vận hành thường thấy trạng thái **CrashLoopBackOff** trong cột STATUS của lệnh kubectl.

CrashLoopBackOff không phải Pod phase và cũng không phải một restart policy mới. Đây là trạng thái chờ/backoff được hiển thị khi container đang thất bại lặp lại và kubelet trì hoãn lần thử tiếp theo.

Khi gặp trạng thái này, nên kiểm tra:

- Exit code và lý do kết thúc của container trước đó.
- Log của lần chạy trước bằng tùy chọn previous.
- Liveness/startup probe có cấu hình quá gắt hay không.
- Biến môi trường, Secret, ConfigMap, quyền file và tham số khởi động.
- Giới hạn bộ nhớ, CPU và sự kiện OOMKilled.
- Dependency mà ứng dụng cần trong giai đoạn startup.

Lệnh thường dùng:

~~~bash
kubectl describe pod <pod-name> -n production
kubectl logs <pod-name> -n production -c api --previous
kubectl get pod <pod-name> -n production -o wide
~~~

Log thông thường có thể chỉ hiển thị lần chạy hiện tại. Khi container đã restart, tùy chọn previous giúp xem log của instance container trước đó nếu runtime còn giữ log.

## 3. Tạo Pod thay thế

### 3.1. Cơ chế hoạt động

Pod object có vòng đời riêng và không thể được tái sử dụng như một container process. Khi Pod cũ bị xóa hoặc không còn được workload controller chấp nhận, controller quan sát số lượng Pod thực tế so với trạng thái mong muốn. Nếu thiếu bản sao, controller tạo Pod object mới theo Pod template của workload.

Pod thay thế có các đặc điểm:

- UID khác Pod cũ.
- Tên Pod thường khác với Pod cũ đối với Deployment/ReplicaSet; StatefulSet có thể tái sử dụng tên theo ordinal nhưng UID vẫn khác.
- Có thể được scheduler gán lên node khác.
- Có thể nhận Pod IP khác.
- Container mới có container ID và writable layer mới.
- Dữ liệu trong filesystem tạm thuộc Pod cũ mất khi Pod cũ kết thúc và bị dọn.
- Volume bền vững có thể được gắn lại nếu loại volume, access mode, CSI driver và trạng thái storage cho phép.

Với Deployment, ReplicaSet controller giữ số Pod gần với số replica mong muốn. Nếu một Pod bị xóa, ReplicaSet phát hiện thiếu replica và tạo Pod mới. Deployment controller điều phối các ReplicaSet trong quá trình cập nhật template.

### 3.2. Controller nào tạo Pod thay thế?

Khả năng tạo Pod thay thế phụ thuộc vào controller quản lý workload:

| Workload | Cách duy trì hoặc tạo Pod |
|---|---|
| Deployment | Quản lý ReplicaSet; ReplicaSet duy trì số replica và tạo Pod mới khi thiếu. Phù hợp với ứng dụng stateless hoặc workload có thể chạy nhiều bản sao tương đương. |
| ReplicaSet | Duy trì số Pod theo replicas và selector. Thường được Deployment quản lý trực tiếp. |
| StatefulSet | Duy trì Pod theo ordinal và danh tính ổn định; Pod thay thế có thể dùng lại tên ordinal nhưng là Pod object mới. |
| DaemonSet | Bảo đảm có Pod trên các node phù hợp theo cấu hình; Pod có thể được tạo lại khi node hoặc Pod thay đổi. |
| Job | Tạo Pod để hoàn tất số lần thực thi công việc; có thể tạo Pod thử lại theo backoffLimit và chính sách retry. |
| CronJob | Tạo Job theo lịch; Job tiếp tục quản lý Pod của lần chạy đó. |
| Pod độc lập | Không có controller cấp cao duy trì Pod. Khi Pod bị xóa hoặc kết thúc, Kubernetes không tự tạo Pod thay thế chỉ vì Pod đó từng tồn tại. |

Đây là khác biệt quan trọng: việc xóa một Pod do Deployment quản lý thường dẫn đến Pod mới, nhưng xóa một Pod độc lập không có nghĩa Kubernetes tự tái tạo nó.

### 3.3. Pod thay thế không nhất thiết xuất hiện ngay lập tức

Controller cần quan sát thay đổi và thực hiện reconciliation. Quá trình có thể bị trì hoãn bởi:

- Pod cũ đang trong giai đoạn Terminating.
- Node không đủ CPU hoặc memory để lập lịch Pod mới.
- Node selector, affinity, taints/tolerations không có node phù hợp.
- PVC chưa được cấp phát hoặc volume chưa thể attach/mount.
- Admission policy từ chối Pod.
- Quota hoặc giới hạn tài nguyên của namespace.
- Node mất kết nối và Pod chưa hết thời gian toleration cho trạng thái not-ready/unreachable.

Nếu node mất liên lạc, Kubernetes có thể giữ Pod ở trạng thái Unknown hoặc Terminating trong một khoảng thời gian trước khi xử lý tiếp. Với các Pod do workload controller quản lý, việc thay thế còn phải tránh tạo nhiều bản sao cùng ghi vào một storage hoặc thực hiện cùng một công việc ngoài ý muốn. Đặc biệt với StatefulSet và volume gắn đơn node, cần bảo đảm node cũ đã thực sự ngừng sử dụng volume trước khi gắn volume sang node khác.

Vì vậy, không nên kết luận controller hỏng chỉ vì Pod mới chưa xuất hiện ngay. Hãy xem events, trạng thái node, điều kiện scheduling và trạng thái volume.

## 4. So sánh trực tiếp hai cơ chế

| Tiêu chí | Restart container trong cùng Pod | Tạo Pod thay thế |
|---|---|---|
| Đối tượng được tạo lại | Container | Pod object và các container của Pod |
| Pod UID | Giữ nguyên | Thay đổi |
| Tên Pod | Giữ nguyên | Thường đổi với Deployment; StatefulSet có thể dùng lại tên ordinal |
| Container ID | Thay đổi | Thay đổi |
| Restart count | Tăng trên container status của Pod hiện tại | Pod mới bắt đầu bộ đếm riêng |
| Pod IP | Thường giữ nguyên | Có thể thay đổi |
| Node | Giữ node đã gán | Có thể là node khác |
| Container writable layer | Được tạo lại; dữ liệu trong layer cũ mất | Layer mới; dữ liệu cũ mất |
| emptyDir | Tiếp tục tồn tại qua container restart trong cùng Pod | Không được mang sang Pod mới |
| PersistentVolume | Tiếp tục gắn với Pod theo vòng đời hiện tại | Có thể gắn lại theo cấu hình và khả năng của storage |
| Controller cần thiết | Kubelet quản lý restart theo restartPolicy/probe | Cần controller quản lý workload để tự duy trì Pod thay thế |
| Ví dụ | Liveness probe thất bại, tiến trình thoát với restartPolicy Always | Pod bị xóa trong Deployment, rollout tạo Pod mới |

Điểm cần nhớ về lưu trữ: container restart không xóa volume gắn với Pod, nhưng filesystem riêng của container vẫn được tạo lại. Khi Pod bị thay thế, các volume gắn theo Pod cũ kết thúc cùng vòng đời Pod; volume bền vững có thể được gắn lại cho Pod mới nếu hệ thống lưu trữ hỗ trợ và quy trình attach/detach hoàn tất.

## 5. Ví dụ: quan sát restart container và Pod thay thế

Giả sử một Deployment quản lý hai replica của API. Pod template dùng image catalog-api và có liveness probe. Ban đầu cluster có hai Pod:

~~~bash
kubectl get pods -n production \
  -l app=catalog-api \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,PHASE:.status.phase,RESTARTS:.status.containerStatuses[*].restartCount,NODE:.spec.nodeName
~~~

Ví dụ kết quả ban đầu:

~~~text
NAME                         UID        PHASE    RESTARTS   NODE
catalog-api-7b9d6f8c9d-a1b2c  uid-111   Running  0          node-a
catalog-api-7b9d6f8c9d-d3e4f  uid-222   Running  0          node-b
~~~

### 5.1. Tình huống A: container restart tại chỗ

Giả sử tiến trình trong Pod đầu tiên bị treo và liveness probe thất bại đủ ngưỡng. Kubelet khởi động lại container.

Sau đó, người vận hành có thể thấy:

~~~text
NAME                         UID        PHASE    RESTARTS   NODE
catalog-api-7b9d6f8c9d-a1b2c uid-111   Running  1          node-a
catalog-api-7b9d6f8c9d-d3e4f uid-222   Running  0          node-b
~~~

UID vẫn là uid-111, tên Pod và node không đổi, nhưng restart count tăng. Điều đó cho thấy container được tạo lại trong cùng Pod.

### 5.2. Tình huống B: Pod bị xóa và controller tạo Pod thay thế

Giả sử người vận hành xóa Pod đầu tiên để minh họa cơ chế ReplicaSet:

~~~bash
kubectl delete pod catalog-api-7b9d6f8c9d-a1b2c -n production
kubectl get pods -n production -l app=catalog-api -w
~~~

ReplicaSet nhận thấy số Pod thực tế thấp hơn replicas mong muốn và tạo Pod mới. Kết quả minh họa:

~~~text
NAME                         UID        PHASE    RESTARTS   NODE
catalog-api-7b9d6f8c9d-d3e4f uid-222   Running  0          node-b
catalog-api-6c8b7d9f5a-k5m6n uid-333   Running  0          node-c
~~~

Pod mới có UID uid-333 và tên khác; scheduler có thể gán nó lên node-c. Bộ đếm restart bắt đầu từ đầu trong Pod mới. Pod cũ và container cũ không được biến đổi thành Pod mới.

Lệnh delete ở ví dụ này là thao tác thay đổi cluster. Chỉ thực hiện trong môi trường lab hoặc khi có quy trình vận hành cho phép. Trong production, cần xác nhận mức sẵn sàng, disruption budget, khả năng phục vụ của các replica còn lại và tác động đến phiên người dùng trước khi xóa Pod.

## 6. Quan sát bằng UID, owner reference và container status

Không nên chỉ dựa vào tên Pod để kết luận một Pod có được tạo mới hay không. Một số workload, đặc biệt StatefulSet, có thể tạo Pod mới với tên giống ordinal cũ. UID là định danh của Pod object trong suốt vòng đời object đó.

Có thể xem nhanh UID, node, IP và số lần restart:

~~~bash
kubectl get pods -n production \
  -l app=catalog-api \
  -o custom-columns=NAME:.metadata.name,UID:.metadata.uid,NODE:.spec.nodeName,IP:.status.podIP,RESTARTS:.status.containerStatuses[*].restartCount
~~~

Xem owner reference để xác định controller quản lý Pod:

~~~bash
kubectl get pod <pod-name> -n production \
  -o jsonpath='{.metadata.ownerReferences[*].kind}{" "}{.metadata.ownerReferences[*].name}{"\n"}'
~~~

Với Deployment, owner reference trực tiếp của Pod thường là ReplicaSet. ReplicaSet lại có owner reference trỏ đến Deployment. Chuỗi này giúp xác định Pod thuộc workload nào và ReplicaSet nào đã tạo nó.

Xem trạng thái container và lý do kết thúc:

~~~bash
kubectl get pod <pod-name> -n production \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restartCount="}{.restartCount}{" ready="}{.ready}{" state="}{.state}{" lastState="}{.lastState}{"\n"}{end}'
~~~

Các trường hữu ích:

- **restartCount:** số lần container đã được restart trong Pod.
- **state:** trạng thái hiện tại như running, waiting hoặc terminated.
- **lastState:** trạng thái lần chạy trước, có thể chứa reason, exitCode và thời điểm.
- **ready:** container có được đánh dấu sẵn sàng hay không.
- **imageID:** image mà runtime báo đã sử dụng.

Khi container restart, UID Pod giữ nguyên nhưng restartCount thường tăng. Khi Pod thay thế, UID đổi; restartCount của Pod mới bắt đầu lại. Nếu Pod mới có tên giống Pod cũ, UID vẫn giúp phân biệt hai object.

## 7. Tác động đến dữ liệu và trạng thái ứng dụng

### 7.1. Filesystem của container

Container có writable layer riêng. Khi container bị restart, layer của container cũ không phải nơi lưu dữ liệu bền vững. Những file chỉ ghi trong writable layer có thể mất khi container được tạo lại.

Nếu dữ liệu cần tồn tại qua container restart hoặc Pod replacement, hãy đặt nó trong volume hoặc hệ thống lưu trữ bên ngoài theo thiết kế của ứng dụng. Không nên dựa vào filesystem writable của container cho dữ liệu cần khôi phục.

### 7.2. emptyDir

Volume **emptyDir** được tạo khi Pod được gán lên node và tồn tại trong vòng đời Pod. Các container trong cùng Pod có thể chia sẻ emptyDir theo cách mount được khai báo.

- Container restart trong cùng Pod: emptyDir vẫn tồn tại.
- Pod bị xóa và Pod mới được tạo: emptyDir của Pod cũ bị xóa cùng vòng đời Pod; Pod mới nhận emptyDir trống.

Điều này hữu ích cho dữ liệu tạm dùng chung giữa container trong một Pod, ví dụ file trung gian giữa init container và ứng dụng. Không dùng emptyDir làm nơi lưu dữ liệu cần tồn tại sau khi Pod được thay thế.

### 7.3. PersistentVolume và PersistentVolumeClaim

PersistentVolumeClaim (PVC) biểu diễn yêu cầu storage; PersistentVolume (PV) là tài nguyên lưu trữ được cấp phát hoặc quản lý cho yêu cầu đó. Nếu Pod mới tham chiếu cùng PVC, volume có thể được gắn lại theo access mode, topology, CSI driver và trạng thái attach/detach.

Tính bền vững của volume không đồng nghĩa mọi tình huống đều gắn lại tức thì hoặc dữ liệu được backup. Một số volume có ràng buộc node hoặc zone. Một volume ReadWriteOnce không cho phép nhiều node cùng mount ở chế độ read-write đồng thời theo nghĩa phổ biến của access mode đó. Cần xem loại storage và hành vi thực tế của driver.

StatefulSet thường tạo PVC theo volumeClaimTemplates và gắn claim tương ứng với ordinal. Khi Pod ordinal được tạo lại, claim có thể được giữ lại để Pod mới dùng lại dữ liệu. Chính sách xóa PVC và PV cần được hiểu rõ trước khi thay đổi hoặc xóa StatefulSet.

### 7.4. Session và trạng thái trong bộ nhớ

Nếu ứng dụng lưu session hoặc trạng thái quan trọng trong bộ nhớ của container, cả container restart lẫn Pod replacement đều làm mất trạng thái trong bộ nhớ đó. Khi một request tiếp theo được định tuyến đến replica khác, ứng dụng có thể không tìm thấy session.

Với ứng dụng chạy nhiều replica, trạng thái cần chia sẻ thường được đặt trong database, cache hoặc session store dùng chung. Nếu dùng sticky session, cần hiểu rằng nó chỉ ảnh hưởng cách định tuyến và không làm cho dữ liệu trong bộ nhớ sống sót qua restart hoặc replacement.

### 7.5. Công việc đang xử lý

Khi container restart hoặc Pod bị thay thế, request đang xử lý có thể bị gián đoạn. Ứng dụng cần hỗ trợ shutdown graceful, timeout hợp lý và cơ chế phục hồi công việc.

Với worker xử lý queue, cần thiết kế ack/nack, visibility timeout, retry và idempotency để một công việc có thể được giao lại mà không gây tác dụng phụ trùng lặp. Kubernetes quản lý vòng đời tiến trình; tính đúng đắn của giao dịch vẫn thuộc về ứng dụng và hệ thống hàng đợi.

## 8. Khi nào nên restart container, khi nào cần thay Pod?

Lựa chọn phụ thuộc vào loại lỗi và mục tiêu khôi phục.

| Tình huống | Hành động thường phù hợp | Lý do |
|---|---|---|
| Tiến trình bị deadlock nhưng Pod và node vẫn hoạt động | Liveness probe có thể yêu cầu restart container nếu được thiết kế đúng. | Khởi tạo lại tiến trình trong cùng Pod có thể phục hồi mà không cần đổi Pod identity. |
| Ứng dụng khởi động lỗi do cấu hình sai | Kiểm tra nguyên nhân trước; restart đơn thuần thường lặp lại lỗi. | Container mới vẫn dùng cùng cấu hình và image. |
| Cần triển khai image hoặc Pod template mới | Thay Pod qua Deployment rollout. | Pod mới được tạo từ template mới và có thể chạy trên node khác. |
| Cần cập nhật biến môi trường lấy từ Secret/ConfigMap | Thực hiện rollout nếu ứng dụng chỉ đọc cấu hình lúc khởi động; nếu có reload hỗ trợ thì theo thiết kế đó. | Restart container hoặc Pod chỉ có ý nghĩa khi ứng dụng nạp lại cấu hình. |
| Node có vấn đề hoặc cần đưa workload sang node khác | Cordon/drain node theo quy trình và để controller tạo Pod thay thế. | Restart container trong cùng Pod không chuyển Pod sang node khác. |
| Container bị OOMKilled liên tục | Điều tra memory usage, requests/limits và leak; điều chỉnh cấu hình hoặc ứng dụng. | Restart lặp lại không giải quyết nguyên nhân thiếu bộ nhớ. |
| Pod cần được cập nhật theo rollout có kiểm soát | Dùng rollout của controller và theo dõi availability. | Quản lý thay thế theo chiến lược Deployment. |
| Pod độc lập bị xóa | Tạo lại manifest hoặc dùng controller phù hợp. | Không có controller duy trì thì không có Pod thay thế tự động. |

### 8.1. Restart container không phải cách cập nhật cấu hình hoặc image

Nếu sửa image trong Deployment, Deployment controller tạo ReplicaSet mới và thay Pod theo rollout strategy. Container trong Pod cũ không tự đổi image chỉ vì registry có tag mới.

Nếu chỉ cập nhật ConfigMap hoặc Secret, hành vi phụ thuộc cách ứng dụng sử dụng cấu hình. Environment variables được lấy lúc container khởi động không tự đổi khi ConfigMap/Secret thay đổi. Volume mount có thể được cập nhật nội dung theo cơ chế của Kubernetes, nhưng ứng dụng phải có khả năng đọc lại hoặc reload. Một số cách mount như subPath có hành vi cập nhật khác. Hãy thiết kế quy trình rollout hoặc reload rõ ràng thay vì giả định kubelet tự khởi động lại container sau mỗi thay đổi cấu hình.

### 8.2. Dùng rollout restart đúng mục đích

Lệnh:

~~~bash
kubectl rollout restart deployment/catalog-api -n production
~~~

yêu cầu controller khởi động một rollout bằng cách cập nhật Pod template metadata. Deployment tạo ReplicaSet mới và thay Pod theo chiến lược rollout. Đây là quá trình thay Pod, không phải kubelet restart container tại chỗ.

Theo dõi:

~~~bash
kubectl rollout status deployment/catalog-api -n production
kubectl rollout history deployment/catalog-api -n production
~~~

Trước khi chạy trong production, kiểm tra replicas, readiness probes, PodDisruptionBudget, tài nguyên cluster và mức độ sẵn sàng của dependency. Nếu cấu hình readiness sai hoặc ứng dụng không tương thích khi chạy song song hai phiên bản, rollout có thể làm giảm khả năng phục vụ.

## 9. Những hiểu lầm thường gặp

- **“Restart Pod giữ nguyên Pod object.”** Trong thực tế, thao tác thường được gọi là restart Pod hay delete Pod rồi để controller tạo object mới. Pod mới có UID khác. Container restart mới là khởi động lại trong cùng Pod.
- **“CrashLoopBackOff có nghĩa Pod đã được tạo lại.”** CrashLoopBackOff thường phản ánh kubelet đang backoff giữa các lần khởi động container trong cùng Pod.
- **“Readiness probe thất bại sẽ restart container.”** Readiness chỉ ảnh hưởng trạng thái sẵn sàng nhận traffic. Liveness và startup probe mới có thể khiến kubelet restart container khi vượt ngưỡng thất bại.
- **“Pod mới sẽ luôn được tạo ngay lập tức.”** Scheduling, quota, node health, storage attach và admission policy có thể làm quá trình bị trì hoãn.
- **“Pod mới có tên giống Pod cũ nghĩa là cùng một Pod.”** StatefulSet có thể tái sử dụng tên theo ordinal; hãy so sánh UID.
- **“PersistentVolume nghĩa là mọi dữ liệu đều sống sót.”** Volume cần được cấu hình và hỗ trợ đúng; filesystem writable, emptyDir, session trong memory và dữ liệu chưa flush có vòng đời khác nhau.
- **“Xóa Pod luôn an toàn vì Deployment sẽ tạo Pod khác.”** Controller có thể tạo Pod thay thế, nhưng ứng dụng vẫn có thể gián đoạn request, xử lý trùng công việc hoặc mất trạng thái tạm.
- **“Tăng restart count chứng minh Pod đã thay thế.”** Restart count tăng thường cho thấy container restart trong Pod hiện tại; để xác nhận replacement, kiểm tra UID và owner reference.

## 10. Quy trình chẩn đoán nhanh

Khi nhận báo cáo “Pod bị restart”, hãy xác định chính xác điều gì đã xảy ra trước khi xử lý:

1. **Ghi nhận danh tính Pod.** Lấy tên, UID, namespace, node và thời điểm tạo.
2. **Kiểm tra restart count.** Nếu restartCount tăng trên cùng UID, nhiều khả năng container đã restart tại chỗ.
3. **Đọc lastState và events.** Tìm OOMKilled, exit code, probe failure, eviction, node condition hoặc lý do kết thúc.
4. **Kiểm tra owner reference.** Xác định Pod có thuộc Deployment/ReplicaSet, StatefulSet, DaemonSet hay Job không.
5. **Đối chiếu ReplicaSet và replica count.** Xem controller đã tạo Pod thay thế hay rollout có đang diễn ra không.
6. **Kiểm tra node và storage.** Nếu Pod mới Pending hoặc ContainerCreating, xem scheduling events, PVC và volume mount.
7. **Đánh giá tác động ứng dụng.** Xác định request hoặc job có bị gián đoạn, trạng thái tạm có mất và có nguy cơ xử lý trùng không.

Một vài lệnh hữu ích:

~~~bash
# Xem Pod, UID, node, IP và restart count
kubectl get pods -n production -o wide

# Xem sự kiện và lý do container kết thúc
kubectl describe pod <pod-name> -n production

# Xem log lần chạy trước của container
kubectl logs <pod-name> -n production -c api --previous

# Xem controller quản lý Pod
kubectl get pod <pod-name> -n production \
  -o jsonpath='{.metadata.ownerReferences[*].kind}{" "}{.metadata.ownerReferences[*].name}{"\n"}'

# Xem trạng thái rollout của Deployment
kubectl rollout status deployment/catalog-api -n production

# Xem ReplicaSet và số Pod thuộc từng revision
kubectl get replicasets -n production -l app=catalog-api -o wide
~~~

Khi điều tra, so sánh trạng thái hiện tại với thông tin trước sự cố nếu có. Nếu Pod cũ đã bị xóa và không còn trong API, UID cũ có thể chỉ còn trong event, log tập trung hoặc hệ thống quan sát. Vì thế, thu thập log và sự kiện tập trung giúp điều tra tốt hơn.

## 11. Câu hỏi tự kiểm tra

1. Container restart theo restartPolicy Always có làm thay đổi UID của Pod không? Vì sao?
2. Khi liveness probe thất bại đủ ngưỡng, thành phần nào yêu cầu restart container?
3. Readiness probe thất bại ảnh hưởng traffic như thế nào, và vì sao nó không đồng nghĩa container bị restart?
4. Vì sao Pod mới có thể có tên giống Pod cũ nhưng UID khác?
5. Dữ liệu trong writable layer, emptyDir và PersistentVolume có vòng đời khác nhau ra sao khi container restart và khi Pod bị thay thế?
6. Vì sao Pod độc lập bị xóa không tự được tạo lại, trong khi Pod thuộc Deployment thường có Pod thay thế?
7. Khi Pod mới Pending sau khi Pod cũ bị evict, cần kiểm tra những nhóm nguyên nhân nào?
8. Lệnh rollout restart của Deployment thực hiện loại thay đổi nào và khác gì với kubelet restart container?

Khởi động lại container là cơ chế phục hồi tiến trình trong phạm vi một Pod. Tạo Pod thay thế là cơ chế phục hồi workload ở cấp đối tượng Pod, thường do controller thực hiện để duy trì trạng thái mong muốn hoặc triển khai template mới. UID, restartCount, ownerReferences, node, Pod IP và trạng thái volume là những bằng chứng giúp phân biệt hai trường hợp. Hiểu rõ ranh giới này giúp người vận hành chọn đúng biện pháp, dự đoán tác động đến dữ liệu và request đang xử lý, đồng thời chẩn đoán chính xác vòng đời workload trên cluster.

