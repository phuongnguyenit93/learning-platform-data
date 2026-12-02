# Pod scheduling gate và cách nhận diện điều kiện chưa đủ để xếp lịch

Một Pod được API server chấp nhận **không có nghĩa scheduler phải lập tức chọn node cho Pod đó**. Đôi khi tổ chức muốn trì hoãn việc xếp lịch cho tới khi một điều kiện bên ngoài được xác nhận: quota đặc biệt đã được phê duyệt, tài nguyên chuyên dụng đã được chuẩn bị, một hệ thống điều phối đã cấp phép hoặc một bước kiểm tra release đã hoàn tất. Kubernetes cung cấp **Pod scheduling gate** thông qua `spec.schedulingGates` để thể hiện rõ trạng thái “**chưa được phép bắt đầu xếp lịch**” thay vì để scheduler thử đi thử lại trên một Pod chưa sẵn sàng.

Điểm quan trọng là phải phân biệt **Pod bị giữ lại có chủ đích bởi scheduling gate** với **Pod đã được scheduler xem xét nhưng không tìm được node phù hợp**. Cả hai có thể có phase `Pending`, nhưng nguyên nhân, cách điều tra và cách khắc phục **khác nhau hoàn toàn**.

Bài học thuộc chương **Lập lịch Pod** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, đặt scheduling gate trong bối cảnh Kubernetes điều phối Pod, Deployment và Service cùng networking, lưu trữ, scheduling, RBAC và autoscaling. Mục tiêu là thực hành triển khai, quan sát và khắc phục sự cố workload theo **trạng thái mong muốn và nguyên tắc vận hành an toàn**.

Sau khi học, bạn có thể:

- Giải thích ý nghĩa `spec.schedulingGates` và hành vi của scheduler khi còn ít nhất một gate.
- Nhận diện Pod đang **SchedulingGated** qua spec, trạng thái `PodScheduled`, Events và `kubectl describe`.
- Phân biệt scheduling gate với **readiness gate**, readiness/liveness probe, taints/tolerations, node affinity và lỗi `FailedScheduling`.
- Nêu đúng quy tắc **thêm gate lúc tạo Pod; sau khi tạo chỉ được gỡ gate**, không dùng update để gắn thêm gate mới cho Pod đã tồn tại.
- Thực hành tạo Pod có **hai gate độc lập**, gỡ từng gate bằng JSON Patch có kiểm tra điều kiện và quan sát Pod được đưa vào scheduling khi danh sách trống.
- Thiết kế controller giải phóng gate, RBAC, admission và cơ chế timeout/giám sát để tránh Pod chờ vô hạn.
- Chẩn đoán chính xác Pod Pending do gate, thiếu CPU/memory, taints, selector, topology/PVC hay sự cố **sau** khi xếp lịch.

## 1. Pod được xếp lịch như thế nào?

Một đường đi thông thường khi tạo Pod:

1. Client hoặc workload controller (Deployment/Job/StatefulSet...) gửi Pod đến Kubernetes API server.
2. API server xác thực, kiểm tra RBAC, admission và lưu Pod nếu yêu cầu hợp lệ.
3. **Scheduler** quan sát Pod chưa gán node, lọc các node không phù hợp theo ràng buộc và tài nguyên, sau đó chọn một node phù hợp.
4. Kubernetes ghi việc gán Pod vào node; kubelet trên node chuẩn bị volume, networking, image và khởi chạy container.
5. Pod chuyển qua các trạng thái vòng đời, đạt Ready khi các điều kiện tương ứng thành công; Service có thể gửi traffic tới endpoint phù hợp.

```mermaid
flowchart TD
    A["Client / Deployment / Job"] --> API["API server: auth, admission, lưu Pod"]
    API --> G{"spec.schedulingGates còn phần tử?"}
    G -- "Có" --> HOLD["Giữ Pod chưa xếp lịch: SchedulingGated"]
    HOLD --> EXT["Controller/người được phép gỡ gate"]
    EXT --> G
    G -- "Không" --> S["Scheduler đánh giá node"]
    S --> FIT{"Tìm được node phù hợp?"}
    FIT -- "Không" --> FAIL["Pending, FailedScheduling và lý do cụ thể"]
    FAIL --> S
    FIT -- "Có" --> BIND["Gán Pod tới node"]
    BIND --> K["Kubelet: volume, image, container"]
    K --> READY["Readiness / Pod Ready / Service endpoints"]
```

Sơ đồ mô tả **luồng logic**, không phải một vòng lặp đồng bộ chạy liên tục. Controller và scheduler thực tế quan sát thông tin qua API và các hàng đợi; Events, status và dataplane cập nhật bất đồng bộ.

### 1.1. Phân biệt phase, trạng thái hiển thị và condition

Kubernetes có nhiều lớp biểu diễn trạng thái:

| Khái niệm | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| `status.phase` | `Pending` | Pod đã được nhận nhưng một hoặc nhiều container chưa chạy; **không nói nguyên nhân** |
| Cột `STATUS` từ `kubectl get pods` | `Pending`, `SchedulingGated`, `ContainerCreating`, `ImagePullBackOff` | Giá trị hiển thị phục vụ chẩn đoán, có thể là reason thay vì phase |
| `status.conditions[]` | `type: PodScheduled` với `status: "False"` | Điều kiện xếp lịch hiện tại cùng reason/message nếu có |
| `spec.nodeName` | Tên node hoặc rỗng | Pod đã được gán node hay chưa |
| `spec.schedulingGates` | Danh sách tên gate | Còn điều kiện **chặn scheduler bắt đầu** hay không |
| Events | `SchedulingGated`, `FailedScheduling`, `Scheduled` tùy tình huống | Dấu vết quá trình controller/scheduler xử lý; không phải log vĩnh viễn |

Không kết luận “scheduler đã thử rồi thất bại” chỉ vì `phase=Pending`. Pod Pending có thể do **gate**, do **không tìm thấy node**, hoặc do **đã gán node nhưng kubelet chưa chạy được container**.

## 2. Scheduling gate là gì?

`spec.schedulingGates` là danh sách các gate đặt trên **Pod spec**. Mỗi phần tử mang một tên riêng:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gated-example
spec:
  schedulingGates:
    - name: training.example.com/approval
    - name: training.example.com/reservation
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["echo 'Container started'; sleep 600"]
```

Trong ví dụ, Pod phải được giải phóng khỏi **cả hai** gate trước khi scheduler bình thường được phép tiến hành xếp lịch. Tên `training.example.com/approval` và `training.example.com/reservation` là tên minh họa dạng **qualified name**, không phải hai chức năng Kubernetes được cài sẵn.

### 2.1. Gate chỉ là tín hiệu chặn, không tự kiểm tra điều kiện

**Kubernetes không tự tìm hệ thống tên “approval” để hỏi xem đã được duyệt chưa.** Một gate có tên phù hợp chỉ cho biết “còn bị giữ lại”. Muốn được giải phóng, phải có một actor đáng tin cậy:

- Một controller tự động kiểm tra điều kiện bên ngoài rồi **patch Pod** để gỡ gate.
- Một pipeline phát hành có cổng phê duyệt rồi điều khiển việc gỡ gate.
- Người vận hành được ủy quyền gỡ gate sau khi kiểm tra, như trong lab.

Không có controller/actor gỡ gate, Pod có thể **Pending vô hạn**. Kubernetes không suy ra gate đã hoàn thành từ việc ConfigMap tồn tại, PVC bind, CPU node rảnh hoặc một hệ thống bên ngoài đổi trạng thái.

### 2.2. Mỗi gate có ý nghĩa nghiệp vụ riêng

Ví dụ có hai gate:

| Gate | Bên chịu trách nhiệm | Điều kiện minh họa |
| --- | --- | --- |
| `training.example.com/approval` | Bộ phận phê duyệt release | Workload đã qua review vận hành và bảo mật |
| `training.example.com/reservation` | Controller tài nguyên bên ngoài | Đã có allocation/reservation trong hệ thống liên quan |

Scheduler **không hiểu nội dung nghiệp vụ** hai điều kiện này: nó chỉ cần biết danh sách gate còn rỗng hay không. Chỉ bên sở hữu gate mới nên được phép gỡ gate đó sau khi kiểm chứng.

### 2.3. Quy tắc bất biến một chiều

Đặc điểm quan trọng của API:

- Có thể khai báo **một hoặc nhiều scheduling gate khi tạo Pod**.
- Sau khi Pod được tạo, được phép **gỡ** các gate đã tồn tại.
- **Không được thêm gate mới** vào Pod hiện hữu hoặc sử dụng update để làm một Pod đã không còn gate quay lại trạng thái gated.
- Tên gate phải hợp lệ theo ràng buộc của API và các phần tử trong danh sách không được trùng tên.

Điều này tạo một tiến trình **một chiều**: Pod đi từ “đang chờ đủ điều kiện” tới “đủ điều kiện để thử scheduling”. Nếu phát hiện yêu cầu mới sau khi Pod đã được scheduler gán node, muốn chặn workload cần một quy trình khác (ví dụ giới hạn admission trước lúc tạo, ngừng controller hoặc tạo lại Pod với gate đúng), không cố thêm `schedulingGates` vào Pod cũ.

## 3. Nhận diện một Pod đang SchedulingGated

Khi còn gate và Pod chưa được gán node, những quan sát thường gặp:

- `kubectl get pods` có thể hiển thị `STATUS` là `SchedulingGated` (tùy phiên bản/CLI) hoặc Pod vẫn chỉ hiển thị Pending.
- `status.phase` vẫn thường là **`Pending`**, không có phase riêng tên `SchedulingGated`.
- `spec.schedulingGates` có ít nhất một phần tử.
- `spec.nodeName` thường **chưa có giá trị**, vì scheduler chưa gán node.
- Điều kiện `PodScheduled`, khi đã được scheduler báo, thường có `status=False` và `reason=SchedulingGated`.
- Chưa có container trên node để chạy, vì vậy logs của container có thể chưa tồn tại, và liveness/readiness probe chưa bắt đầu.

**Tham chiếu đúng nhất là `spec.schedulingGates`**, kết hợp PodScheduled condition và Events. Không dựa hoàn toàn vào cột STATUS vì phiên bản/đường hiển thị có thể khác.

### 3.1. Bộ lệnh chẩn đoán

```bash
# Thay namespace và Pod bằng tên có thật
kubectl -n scheduling-gate-lab get pod gated-demo -o wide
kubectl -n scheduling-gate-lab describe pod gated-demo

# Danh sách các gate còn lại
kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .spec.schedulingGates[*]}{.name}{"\n"}{end}'

# Pod đã có node chưa?
kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'

# Tình trạng PodScheduled cùng reason/message (nếu condition đã được báo)
kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .status.conditions[?(@.type=="PodScheduled")]}{.type}{" "}{.status}{" "}{.reason}{" "}{.message}{"\n"}{end}'
```

Nếu JSONPath điều kiện trả **dòng rỗng**, có thể condition chưa được cập nhật. Điều đó không chứng minh Pod đã xếp lịch; hãy xem `spec.schedulingGates`, `spec.nodeName` và Events.

### 3.2. Vì sao không thấy `FailedScheduling` là bình thường?

Với Pod có scheduling gate, scheduler **không đi qua bước tìm node thông thường** cho tới khi gate được gỡ. Vì vậy có thể **không có Events `FailedScheduling` vì thiếu CPU, taint hoặc affinity**, dù những khó khăn ấy sẽ xuất hiện **sau** khi gate đã được giải phóng.

Một hệ thống giám sát chỉ đếm `FailedScheduling` sẽ bỏ sót những Pod cố tình đứng chờ gate. Cần đo thời gian Pod còn gate, loại gate, số Pod Pending có gate và tình trạng actor chịu trách nhiệm.

## 4. Scheduling gate khác readiness gate và probe

Từ “gate” xuất hiện ở nhiều nơi nhưng tác động khác nhau:

| Cơ chế | Vị trí | Ngăn điều gì? | Ai giải phóng? |
| --- | --- | --- | --- |
| **Scheduling gate** | `spec.schedulingGates` | Ngăn scheduler bắt đầu xếp lịch Pod | Controller/người được ủy quyền **gỡ phần tử** |
| **Readiness gate** | `spec.readinessGates` | Có thể giữ **Pod Ready=False** dù container đã chạy | Controller cập nhật Pod condition tương ứng qua status |
| **Readiness probe** | `containers[].readinessProbe` | Giữ container NotReady nếu kiểm tra thất bại; ảnh hưởng endpoint phục vụ traffic | Kubelet kiểm tra ứng dụng |
| **Startup probe** | `containers[].startupProbe` | Cho phép thời gian khởi động, trì hoãn liveness/readiness đến khi startup thành công | Kubelet kiểm tra ứng dụng |
| **Liveness probe** | `containers[].livenessProbe` | Nếu liên tục thất bại, kubelet yêu cầu restart container theo chính sách | Kubelet kiểm tra ứng dụng |

Ví dụ readiness gate:

```yaml
spec:
  readinessGates:
    - conditionType: training.example.com/TrafficApproved
```

Đây là **mảnh Pod spec**. Pod có thể vẫn được scheduler gán node và container có thể chạy; chỉ điều kiện Ready bị ảnh hưởng cho tới khi condition được công bố thành công. Không nhầm trường `readinessGates` với `schedulingGates`: một cái liên quan **khả năng nhận traffic**, cái kia liên quan **được bắt đầu xếp lịch hay chưa**.

### 4.1. Service và EndpointSlice chịu ảnh hưởng thế nào?

Pod chưa được schedule thường chưa có Pod IP và container Ready. Nó **không trở thành backend phục vụ traffic bình thường** của một Service chỉ vì label khớp selector. Khi gate được gỡ, Pod còn phải:

1. Tìm node phù hợp.
2. Được kubelet khởi chạy container.
3. Đạt readiness và các Pod readiness gate (nếu được cấu hình).
4. Được cập nhật vào endpoint/routing theo cơ chế controller và dataplane.

Vì vậy **gỡ scheduling gate không có nghĩa ngay lập tức có endpoint Ready**. Cần theo dõi toàn bộ đường đi từ scheduling đến Serving.

## 5. So sánh với các nguyên nhân Pod chưa được xếp lịch

Đây là phần quan trọng nhất khi giải quyết một Pod Pending.

| Tình huống | Thường thấy ở spec/status/Events | Cách xử lý phù hợp |
| --- | --- | --- |
| **Có `schedulingGates` chưa gỡ** | Gate list khác rỗng; có thể `SchedulingGated`, nodeName rỗng | Xác định actor phụ trách, kiểm chứng điều kiện, gỡ đúng gate |
| **Thiếu CPU/memory request capacity** | Sau khi không còn gate: `FailedScheduling`, `Insufficient cpu`/`memory` | Xem requests, allocatable, quota, cluster autoscaler, node pool |
| **Taint không có toleration** | `FailedScheduling` nói node có taint không được toleration | Kiểm tra taint và workload policy; chỉ thêm toleration có chủ đích |
| **`nodeSelector`/node affinity không khớp** | Không có node thỏa yêu cầu selector/affinity | Kiểm tra labels và node pool, sửa ràng buộc/label theo quyền |
| **Pod affinity/anti-affinity hoặc topology spread** | Scheduler báo ràng buộc topology/affinity không được đáp ứng | Kiểm tra distribution, selector, topologyKey, node count |
| **PVC hoặc volume topology không phù hợp** | Scheduler báo volume binding/topology hoặc Pod kẹt Pending | Kiểm tra PVC, StorageClass, PV, node/zone affinity; đọc Events |
| **Quota hoặc admission từ chối khi tạo Pod** | API request thất bại, có thể **không có Pod object** | Kiểm tra lệnh apply, ResourceQuota, admission/RBAC |
| **Đã gán node nhưng image không pull được** | `spec.nodeName` có giá trị, `ImagePullBackOff`, Events pull image | Xử lý image, registry, imagePullSecrets, network node |
| **Đã gán node nhưng container chưa mount/run** | `ContainerCreating`, `FailedMount`, kubelet Events | Xem CSI, Secrets, filesystem, runtime và node |
| **Pod Running nhưng NotReady** | Container đang chạy, readiness thất bại | Kiểm tra readiness/app/dependencies, **không** gỡ scheduling gate |

### 5.1. Trình tự điều tra đúng

1. Xác nhận **Pod object đã được tạo** hay API trả lỗi ở bước admission.
2. Xem `spec.schedulingGates`. Nếu còn gate, xác định bên sở hữu và lý do chưa hoàn tất.
3. Khi gate đã trống, xem `status.conditions[PodScheduled]` và Events để biết scheduler có tìm được node không.
4. Khi đã có `spec.nodeName`, kiểm tra kubelet, image pull, volume và container.
5. Khi container chạy, kiểm tra readiness/liveness và Service/EndpointSlice.

**Không tăng CPU request, không thêm toleration wildcard và không xóa PVC khi Pod chỉ đang chờ gate.** Ngược lại, gỡ gate cũng không tự sửa lỗi `Insufficient cpu` hay `FailedMount`.

## 6. Khi nào nên dùng scheduling gate?

Scheduling gate phù hợp với trường hợp một Pod **được khai báo hợp lệ**, nhưng scheduler nên chờ một bước **ngoài vòng xếp lịch thông thường**.

### 6.1. Phê duyệt tài nguyên chuyên dụng

Một tổ chức có pool GPU hoặc accelerator được phân phối thông qua hệ thống cấp phát bên ngoài. Hệ thống muốn:

- Tạo Pod với gate `training.example.com/reservation`.
- Controller kiểm tra một allocation đã được chấp thuận.
- Chỉ khi allocation hợp lệ mới gỡ gate, cho scheduler lọc node GPU và lập lịch thực tế.

**Cần phân biệt:** gate không tự cấp GPU và không thay thế device plugin, resource requests, node affinity hoặc topology. Nó chỉ trì hoãn việc **bắt đầu scheduler xử lý** cho tới khi bước bên ngoài đã đạt.

### 6.2. Điều phối theo một policy của tổ chức

Một pipeline có thể tạo Pod cần ký duyệt dữ liệu/cấu hình, rồi chờ controller bảo mật hoặc vận hành gỡ gate. Thiết kế này hữu ích nếu workload thực sự được phép tồn tại trước nhưng **chưa được phép tiêu thụ tài nguyên node**.

Nếu đây là điều kiện **an toàn bắt buộc**, không dựa **chỉ** vào scheduling gate vì người có quyền patch Pod có thể gỡ gate nếu không được hạn chế. Cần validation/admission và RBAC rõ ràng.

### 6.3. Tránh scheduling thử đi thử lại trước khi điều kiện ngoài sẵn sàng

Nếu một resource ngoài cluster chưa được chuẩn bị, để scheduler liên tục thử Pod có thể tạo nhiễu Events và tải không cần thiết. Gate thể hiện rõ nguyên nhân chờ thay vì làm Pod trông như “không có node”.

Nhưng không dùng gate để che lỗi lâu dài: **cần owner, metric, thời gian chờ tối đa và quy trình giải phóng hoặc hủy Pod**.

### 6.4. Khi nào không nên dùng?

- **Ứng dụng chỉ đang khởi động chậm:** dùng startup/readiness probe, không cần chặn scheduling.
- **Pod không tìm được node do requests/taints/affinity:** giải quyết ràng buộc scheduler/cluster capacity; gate không tạo node mới.
- **PVC dùng `WaitForFirstConsumer`:** một số bước binding/provisioning volume cần thông tin từ chính scheduling. Tạo gate chờ PVC “được bind trước” có thể gây **vòng chờ** nếu binding đang phụ thuộc scheduler.
- **Muốn ngừng Pod đã chạy nhận traffic:** dùng readiness/drain hoặc cơ chế deployment phù hợp, không thể thêm gate sau khi Pod đã chạy.
- **Muốn duy trì quota an toàn:** dùng ResourceQuota, LimitRange, policy và capacity planning; gate không thay thế các công cụ ấy.

## 7. Một thiết kế controller giải phóng scheduling gate

Trong production, gate thường cần được **thêm khi tạo Pod** và **gỡ bởi controller đáng tin cậy**.

```mermaid
sequenceDiagram
    participant W as Workload controller / Client
    participant A as API server + admission
    participant P as Pod
    participant C as Gate controller
    participant E as Hệ thống xét duyệt/cấp phát
    participant S as Scheduler
    W->>A: Tạo Pod (có schedulingGates)
    A->>P: Lưu Pod, chưa gán node
    C->>P: Watch Pod còn gate của mình
    C->>E: Kiểm tra điều kiện
    E-->>C: Chưa đạt
    C->>C: Đợi/reconcile, báo metric và trạng thái
    E-->>C: Đã đạt
    C->>A: Patch Pod, gỡ gate thuộc quyền phụ trách
    A->>P: Danh sách gate cập nhật
    P-->>S: Không còn gate → có thể schedule
    S->>P: Chọn node khi mọi constraint thỏa
```

### 7.1. Gate cần được thêm tại thời điểm tạo Pod

Ví dụ các phương án:

- Client/controller tạo Pod đã có `spec.schedulingGates`.
- Pod template của Deployment/Job đã khai báo gate để các Pod tương lai được tạo với gate.
- **Mutating admission webhook** được vận hành bởi nền tảng có thể bổ sung gate trong yêu cầu tạo Pod trước khi API server lưu object, nếu được cấu hình đúng và đáp ứng policy.

**Đừng cố bổ sung gate sau khi Pod đã lưu**, vì cập nhật như vậy bị giới hạn bởi validation của Pod API. Khi triển khai chính sách qua admission, phải xét cả Pod được sinh từ Deployment/Job, không chỉ Pod người dùng tạo thủ công.

### 7.2. Một controller nên sở hữu một gate rõ ràng

Ví dụ:

```text
Pod schedulingGates:
  - training.example.com/approval
  - training.example.com/reservation

Approval controller:
  chỉ gỡ training.example.com/approval khi duyệt xong

Reservation controller:
  chỉ gỡ training.example.com/reservation khi cấp phát xong

Scheduler:
  chỉ bắt đầu khi không còn gate nào
```

Thiết kế cần tính tới **retry, cập nhật đồng thời, idempotency và failure recovery**. Nếu hai controller cùng sửa danh sách gate, patch dựa vào vị trí array đã cũ có thể gỡ sai phần tử. Khi dùng JSON Patch, có thể thêm thao tác `test` để kiểm tra đúng tên gate ở index trước khi `remove`; nếu xung đột, đọc lại Pod và thử lại với danh sách mới.

### 7.3. Giám sát và giới hạn thời gian

Vì Kubernetes không tự hoàn thành gate:

- Ghi nhận gate nào còn lại, chủ sở hữu, thời điểm Pod được tạo và lý do chờ.
- Có metric “số Pod gated theo gate/namespace” và “thời gian chờ theo gate”.
- Phát cảnh báo khi quá ngưỡng vận hành, nhất là trên Deployment có replica thiếu lâu.
- Có chính sách xử lý khi controller phụ trách offline: repair, retry, operator review hoặc xóa Pod có kiểm soát.
- Xác định việc **đã đạt điều kiện** bằng dữ liệu bền vững, không chỉ trạng thái cache thoáng qua.

Một gate không có owner và không có đường giải phóng sẽ khiến Pod tồn tại dưới dạng Pending mà không phục vụ mục tiêu nào.

## 8. RBAC và bảo mật khi gỡ scheduling gate

Quyền `patch pods` trong namespace là quyền nhạy cảm: RBAC không tự giới hạn thao tác chỉ được gỡ đúng một `schedulingGates[]`. Nếu người dùng có thể patch Pod, khả năng họ thay đổi những field được API cho phép phải được đánh giá đầy đủ, không chỉ scheduling gate.

| Nhiệm vụ | Quyền/API có thể cần | Rủi ro cần kiểm soát |
| --- | --- | --- |
| Quan sát Pod đang có gate | `get/list/watch pods` | Thấy metadata/spec, cân nhắc dữ liệu nội bộ |
| Gỡ gate qua API | `patch pods` hoặc quyền update phù hợp | Có thể tác động Pod ngoài phạm vi dự kiến nếu Role rộng |
| Tạo Pod với gate | `create pods` hoặc quyền sửa template của controller sinh Pod | Có thể tạo workload tùy ý nếu không có policy |
| Tự động thêm gate khi admission | Admission webhook/policy do nền tảng quản lý | Lỗi webhook có thể ảnh hưởng việc tạo Pod diện rộng |
| Chọn node và chạy Pod | Scheduler/kubelet theo quyền và điều kiện cluster | Không nên cấp đặc quyền scheduler cho gate controller |

Các biện pháp nên áp dụng:

1. ServiceAccount chuyên dụng cho controller; giới hạn namespace và thao tác theo yêu cầu.
2. Admission policy kiểm tra những thay đổi Pod spec được cho phép, actor hợp lệ và tên gate (nếu cần quyền ở mức field).
3. Tránh cho người dùng phổ thông quyền `patch pods` rộng chỉ để mở một gate; dùng API trung gian/controller có kiểm soát khi phù hợp.
4. Ghi audit về ai đã gỡ gate và dựa trên quyết định nào; không cần đưa Secret hoặc dữ liệu nhạy cảm vào tên gate.
5. Kiểm tra controller có xử lý được delete/recreate Pod cùng tên nhưng **UID khác** không; không nhầm hai Pod theo tên.

**Scheduling gate không phải ranh giới bảo mật tự thân**. Nếu điều kiện phải bắt buộc trước khi chạy workload, cần admission/RBAC hợp lý và cơ chế giám sát, thay vì chỉ tin vào tên gate.

## 9. Thực hành: tạo Pod có hai gate và gỡ lần lượt

Lab tập trung vào **quan sát trạng thái**, không yêu cầu cài controller, không tạo tải lớn và không cần quyền trên node. Bạn sẽ thấy:

1. Pod thông thường được xếp lịch nếu cluster đủ capacity.
2. Pod có hai scheduling gate vẫn Pending dù image và requests hợp lệ.
3. Gỡ **một gate** vẫn chưa giải phóng Pod.
4. Gỡ **gate cuối** cho phép scheduler bắt đầu xử lý; Pod có thể Running/Ready nếu không có ràng buộc khác.

**Điều kiện:** cluster Kubernetes có hỗ trợ `spec.schedulingGates`, `kubectl`, quyền tạo namespace/Pod, quyền patch Pod trong namespace lab, và node có thể pull `busybox:1.36`. Trên cluster cũ không hỗ trợ field này hoặc admission chặn, cần báo người quản trị; **không tự bật tính năng, đổi policy hoặc sửa cluster production** chỉ để chạy lab.

### 9.1. Tạo namespace và xác nhận context

```bash
kubectl config current-context
kubectl cluster-info
kubectl create namespace scheduling-gate-lab

kubectl auth can-i create pods -n scheduling-gate-lab
kubectl auth can-i patch pods -n scheduling-gate-lab
kubectl auth can-i get pods -n scheduling-gate-lab
```

Nếu namespace đã tồn tại hoặc do nhóm khác sở hữu, dùng một namespace riêng được cấp phép và thay nhất quán trong các lệnh. Không xóa namespace dùng chung.

### 9.2. Lưu manifest `scheduling-gates-lab.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: gated-demo
  labels:
    app: scheduling-gate-lab
    case: gated
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  schedulingGates:
    - name: training.example.com/approval
    - name: training.example.com/reservation
  containers:
    - name: demo
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "START pod=$POD_NAME node=$NODE_NAME"
          sleep 600
      env:
        - name: POD_NAME
          valueFrom:
            fieldRef:
              fieldPath: metadata.name
        - name: NODE_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
---
apiVersion: v1
kind: Pod
metadata:
  name: baseline-demo
  labels:
    app: scheduling-gate-lab
    case: baseline
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  containers:
    - name: demo
      image: busybox:1.36
      imagePullPolicy: IfNotPresent
      command: ["/bin/sh", "-c"]
      args: ["echo 'Baseline Pod started'; sleep 600"]
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
```

Lý do lựa chọn:

- Hai Pod dùng cùng image và resource requests nhỏ; chỉ `gated-demo` chứa `schedulingGates`.
- `restartPolicy: Never` khiến Pod kết thúc khi lệnh ngủ hoàn thành; đó là hành vi lab bình thường, không phải cơ chế phục hồi dài hạn.
- Không cần ServiceAccount API token, `hostPath`, privileged hoặc network egress đặc biệt.
- Hai gate tồn tại **ngay từ lúc tạo Pod**; không có controller ngoài nào tự gỡ chúng.
- `NODE_NAME` dùng Downward API và được in khi container thực sự bắt đầu, giúp chứng minh nó đã được schedule.
- `sleep 600` giữ Pod chạy khoảng 10 phút nếu image được pull và script chạy bình thường; không phải một yêu cầu hiệu năng.

### 9.3. Dry-run và áp dụng

```bash
# Kiểm tra schema và admission trên API server, chưa lưu resource
kubectl -n scheduling-gate-lab apply --dry-run=server \
  -f scheduling-gates-lab.yaml

kubectl -n scheduling-gate-lab apply -f scheduling-gates-lab.yaml

kubectl -n scheduling-gate-lab get pods \
  -l app=scheduling-gate-lab -o wide
```

Kỳ vọng nếu scheduler/node đủ tài nguyên:

| Pod | `PHASE` thông thường | `STATUS` hiển thị có thể thấy | `NODE` |
| --- | --- | --- | --- |
| `baseline-demo` | `Running` sau khi khởi chạy | `Running` | Một node hợp lệ |
| `gated-demo` | `Pending` | `SchedulingGated` hoặc `Pending` | Chưa có node |

Đây là **kỳ vọng**, không phải output từ cluster của người học. Nếu Pod baseline cũng Pending, phải đọc nguyên nhân (node, taint, quota, image...) trước khi kết luận gate là yếu tố duy nhất.

### 9.4. Xác nhận hai gate và lý do chưa schedule

```bash
kubectl -n scheduling-gate-lab describe pod gated-demo

kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .spec.schedulingGates[*]}{.name}{"\n"}{end}'

kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{.status.phase}{" node="}{.spec.nodeName}{"\n"}'

kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .status.conditions[?(@.type=="PodScheduled")]}{.status}{" "}{.reason}{"\n"}{end}'

kubectl -n scheduling-gate-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Danh sách gate dự kiến:

```text
training.example.com/approval
training.example.com/reservation
```

Nếu chưa có node, logs có thể trả lỗi tương tự container chưa tồn tại; đó là điều bình thường. **Chưa có scheduler attempt không đồng nghĩa kubelet hoặc image đang lỗi**.

### 9.5. Chỉ gỡ gate thứ nhất

Giả sử bước phê duyệt đã đạt trong **lab giả lập**. JSON Patch sau có thao tác `test` trước khi xóa phần tử ở vị trí 0:

```bash
kubectl -n scheduling-gate-lab patch pod gated-demo \
  --type=json \
  -p='[
    {"op":"test","path":"/spec/schedulingGates/0/name","value":"training.example.com/approval"},
    {"op":"remove","path":"/spec/schedulingGates/0"}
  ]'

kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{range .spec.schedulingGates[*]}{.name}{"\n"}{end}'

kubectl -n scheduling-gate-lab get pod gated-demo -o wide
```

Kỳ vọng chỉ còn:

```text
training.example.com/reservation
```

**Pod vẫn không được scheduler lập lịch vì còn một gate.** Tên gate không bắt buộc scheduler đợi đủ một khoảng thời gian; điều kiện là **danh sách phải trống**.

Nếu patch báo lỗi `test failed` hoặc xung đột, **không đổi index bừa**. Đọc lại danh sách `schedulingGates`; có thể một actor khác đã gỡ gate hoặc thay đổi đồng thời.

### 9.6. Gỡ gate cuối cùng và theo dõi scheduler

Trong lab giả lập, coi bước cấp phát đã hoàn tất:

```bash
kubectl -n scheduling-gate-lab patch pod gated-demo \
  --type=json \
  -p='[
    {"op":"test","path":"/spec/schedulingGates/0/name","value":"training.example.com/reservation"},
    {"op":"remove","path":"/spec/schedulingGates/0"}
  ]'

# Khi danh sách trống, scheduler mới có thể xử lý Pod
kubectl -n scheduling-gate-lab get pod gated-demo -o wide
kubectl -n scheduling-gate-lab describe pod gated-demo

# Chờ condition PodScheduled nếu scheduler tìm được node
kubectl -n scheduling-gate-lab wait \
  --for=condition=PodScheduled pod/gated-demo --timeout=120s
```

Nếu cluster còn node hợp lệ và image pull thành công, Pod sẽ được gán node, sau đó có thể chạy container. Xác minh:

```bash
kubectl -n scheduling-gate-lab get pod gated-demo \
  -o jsonpath='{.spec.nodeName}{"\n"}'

kubectl -n scheduling-gate-lab get pods \
  -l app=scheduling-gate-lab -o wide

kubectl -n scheduling-gate-lab logs pod/gated-demo -c demo
```

Log mong đợi khi container bắt đầu:

```text
START pod=gated-demo node=<tên-node-được-gán>
```

Đây là dòng **minh họa**, không phải log đã được chạy ở một cluster cụ thể. `kubectl wait` có thể timeout nếu scheduler vẫn không tìm được node; khi đó đọc Events để xem điều kiện **mới xuất hiện sau khi gỡ gate**.

### 9.7. Thử thêm gate sau khi Pod đã tạo (không áp dụng lên Pod thật)

Trong namespace lab, một yêu cầu cố **thêm** gate sau khi tạo thường bị API validation từ chối:

```bash
# Cố tình tạo lỗi validation; CHỈ dùng trên Pod lab
kubectl -n scheduling-gate-lab patch pod gated-demo \
  --type=json \
  -p='[
    {"op":"add","path":"/spec/schedulingGates/-","value":{"name":"training.example.com/late-gate"}}
  ]'
```

**Kỳ vọng: API từ chối** vì Pod hiện hữu không được bổ sung scheduling gate mới. Nếu Pod đã hết gate và field `schedulingGates` bị bỏ hẳn khỏi representation, JSON Patch có thể còn thất bại từ bước tìm đường dẫn `/-`. Trong cả hai tình huống, không diễn giải đây là cách hợp lệ để đưa Pod đã chạy về trạng thái gated.

Đây chỉ là kiểm chứng quy tắc API trong namespace thử nghiệm. Đừng áp dụng phép thử này với Pod production.

### 9.8. Dọn dẹp lab

```bash
kubectl -n scheduling-gate-lab delete -f scheduling-gates-lab.yaml
```

Chỉ xóa namespace nếu **chính bạn tạo riêng** và đã kiểm tra không có resource/dữ liệu của người khác:

```bash
kubectl delete namespace scheduling-gate-lab
```

Nếu Pod còn `Terminating`, điều tra kubelet/finalizer trước khi cân nhắc thao tác cưỡng bức. Không xóa bừa Pod của một controller khác trong cluster chia sẻ.

## 10. Scheduling gate trong Deployment, Job và workflow

Một Pod thủ công là cách dễ thấy nhất trong lab, nhưng scheduling gate có thể được đặt trong **Pod template**:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: batch-api
spec:
  replicas: 2
  selector:
    matchLabels:
      app: batch-api
  template:
    metadata:
      labels:
        app: batch-api
    spec:
      schedulingGates:
        - name: training.example.com/approval
      containers:
        - name: app
          image: registry.example.com/team/batch-api:1.0.0
          ports:
            - containerPort: 8080
```

Manifest này **chỉ minh họa cấu trúc**; image `registry.example.com` không phải artifact có thật của lab, không apply nguyên trạng.

### 10.1. Một Pod mới sẽ có gate mới

Deployment controller tạo Pod từ template. Khi Pod đã được giải phóng gate và chạy, bản **Pod template của Deployment vẫn chứa gate**. Nếu Pod ấy bị xóa hoặc controller tạo thêm replica, **Pod mới cũng nhận gate**. Vì vậy controller phụ trách gate phải xử lý **từng Pod mới**, không chỉ giải phóng một lần cho cả Deployment.

Sửa trực tiếp gate của Pod không làm `Deployment.spec.template` tự đổi. Để dừng yêu cầu gate với các Pod tương lai, cần cập nhật Pod template qua quy trình release có kiểm soát; không trông chờ patch một Pod đã chạy thay đổi cách tạo replica sau này.

### 10.2. RollingUpdate có thể đứng nếu không giải phóng gate

Khi một Deployment thay image hoặc template, Pod mới có thể Pending vì gate. Nếu Pod mới không được schedule:

- Nó không đạt Ready/Available.
- `maxSurge` có thể tạo thêm Pod nhưng không có thêm capacity phục vụ.
- Controller Deployment không hoàn tất rollout theo mong muốn, tùy `maxUnavailable` và tình trạng Pod cũ.
- `kubectl rollout status` có thể chờ đến khi timeout ở client; Deployment còn có thể báo `ProgressDeadlineExceeded` nếu vượt ngưỡng tiến độ của nó.

**Giải pháp đúng:** xem lý do gate chưa được gỡ, trạng thái gate controller và thời gian chờ. Đừng sửa `maxUnavailable` để “bỏ qua” bước phê duyệt hoặc xóa toàn bộ Pod cũ khi Pod mới còn gated.

### 10.3. Job và CronJob cũng chịu tác động

Job có Pod template gắn scheduling gate sẽ tạo Pod chưa được lập lịch; Job có thể chưa tiến triển, dù đối tượng Job đã được tạo thành công. Với CronJob, các lượt lịch mới có thể tiếp tục tạo Job có Pod gated, làm tăng số object chờ nếu không kiểm soát `concurrencyPolicy`, `startingDeadlineSeconds`, deadline và retention.

Không dùng scheduling gate để giả làm hàng đợi công việc nghiệp vụ. Nếu mục tiêu là hàng đợi batch có thứ tự, cần thiết kế queue, Job controller và dữ liệu xử lý cho phù hợp. Gate chỉ kiểm soát **điểm bắt đầu scheduling của từng Pod**.

## 11. Tương tác với scheduler, node resources và volumes

### 11.1. Gate không sửa ràng buộc node

Sau khi gate được gỡ, scheduler vẫn đánh giá:

- `requests.cpu` và `requests.memory` so với node allocatable và Pod đã được gán.
- `nodeSelector`, required node affinity và những ràng buộc topology.
- Taints/tolerations, Pod affinity/anti-affinity và topology spread.
- Volume binding/topology, node readiness và những plugin scheduling khác.

Nếu sau khi gỡ gate Pod báo `0/3 nodes are available: Insufficient cpu`, đó là **lỗi capacity thật**, không còn là lỗi gate. Hãy kiểm tra resource requests, node pools, cluster autoscaler và quota theo đúng nguyên nhân.

### 11.2. Gate không tự bảo vệ hoặc đặt chỗ tài nguyên

Pod chưa được schedule không có nghĩa node đã dành CPU/RAM cho nó. Những Pod khác có thể được gán vào các node đang rảnh trong thời gian gate còn tồn tại. Khi gate được gỡ, tài nguyên có thể đã hết; scheduler vẫn từ chối cho tới khi có capacity.

**Nếu ứng dụng cần reservation thực sự**, phải có hệ thống reservation/resource management đảm bảo phù hợp, không dùng một gate đơn lẻ làm cam kết “chắc chắn còn chỗ”.

Pod có gate **vẫn là một object API** và có thể chịu quota tạo Pod hoặc các quy tắc admission; đừng dùng scheduling gate để vượt ResourceQuota.

### 11.3. Tránh vòng chờ với PVC

Ví dụ một StorageClass dùng `volumeBindingMode: WaitForFirstConsumer`. Việc chọn/provision volume có thể cần thông tin node khi scheduler xử lý Pod.

Nếu đặt một gate với ý nghĩa **“chỉ gỡ khi PVC đã bind trước scheduling”**, quá trình có thể bị kẹt:

```text
Gate controller chờ PVC Bound
             ↓
PVC WaitForFirstConsumer chờ lựa chọn node của scheduler
             ↓
Scheduler chưa chạy vì Pod còn schedulingGate
             ↓
Không bước nào tiến triển
```

Muốn dùng gate với storage, hãy hiểu rõ **thứ tự phụ thuộc** giữa controller ngoài, PV/PVC, scheduler và CSI. Thường phải gỡ gate ở thời điểm các điều kiện ngoài thực sự đã đạt, còn bước bind topology-dependent được để scheduler thực hiện sau đó.

## 12. Bảng lỗi và runbook chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Hướng điều tra |
| --- | --- | --- |
| `STATUS=SchedulingGated` kéo dài | Còn gate, chưa có actor gỡ | Xem `spec.schedulingGates`, owner, controller status, audit |
| `phase=Pending`, không có node, không có `FailedScheduling` | Có scheduling gate hoặc scheduler chưa cập nhật status | Đọc spec gates, `PodScheduled` condition và Events |
| Gỡ một gate nhưng Pod vẫn Pending | Còn gate khác | Liệt kê tất cả gate, không xóa nhầm của controller khác |
| Gỡ hết gate nhưng vẫn Pending | Scheduler giờ không tìm node hoặc chưa kịp xử lý | Đọc `FailedScheduling`, constraints, requests, node readiness |
| `kubectl patch` báo không được thêm gate | Pod đã tồn tại, API chỉ hỗ trợ gỡ | Tạo Pod mới với gate hoặc sửa template cho Pods tương lai |
| JSON Patch `test failed` | Index thay đổi, một controller khác đã gỡ gate | Đọc lại Pod, dùng test theo tên và retry có kiểm soát |
| Pod có nodeName, `ImagePullBackOff` | Lỗi image/registry sau scheduling | Kiểm tra image, Secrets, network và Events |
| Pod có nodeName, `FailedMount` | Kubelet/CSI/Secret/PVC lỗi | Kiểm tra Pod Events và nguồn volume |
| Rollout Deployment không tiến triển | Pod mới bị gate hoặc không thể schedule/Ready | Kiểm tra ReplicaSet/Pod template, gate controller, rollout conditions |
| Job Pending, không có Pod Running | Pod template có gate hoặc thiếu node | Đọc Pod con, Job active/deadline, Events |
| Đã gỡ gate nhưng Service vẫn không có endpoint | Pod chưa được schedule/chưa Ready hoặc selector sai | Kiểm tra PodScheduled, container Ready, labels, EndpointSlice |
| Gate controller bị offline | Không có actor gỡ gate | Kiểm tra controller Deployment/logs/leader election và cảnh báo |
| Pod tạo mới lại có gate dù bản cũ đã gỡ | Gate vẫn nằm trong Pod template của Deployment/Job | Cập nhật template nếu chính sách thay đổi, hoặc controller tiếp tục xử lý Pod mới |
| Pod tạo bị API từ chối | Admission, RBAC, field schema hoặc quota | Lỗi trực tiếp của `apply`; chưa phải lỗi scheduling |

### 12.1. Quy trình kiểm tra không thay đổi cluster

```bash
kubectl config current-context
kubectl -n scheduling-gate-lab get pods -o wide

# Spec + status + events của Pod
kubectl -n scheduling-gate-lab describe pod gated-demo
kubectl -n scheduling-gate-lab get pod gated-demo -o yaml
kubectl -n scheduling-gate-lab get events \
  --sort-by=.metadata.creationTimestamp

# Các yếu tố môi trường (cần quyền tương ứng)
kubectl get nodes -o wide
kubectl -n scheduling-gate-lab get resourcequotas,limitranges
kubectl -n scheduling-gate-lab get pvc
```

Đối với Deployment thật, dùng các tên tương ứng:

```bash
# Thay <namespace> và <deployment-name> bằng giá trị thực tế
kubectl -n <namespace> describe deployment <deployment-name>
kubectl -n <namespace> rollout status deployment/<deployment-name>
kubectl -n <namespace> get replicasets
kubectl -n <namespace> get pods -o wide
```

Những token trong dấu `<...>` là **placeholder**; không chạy nguyên văn trong shell. Lệnh `get ... -o yaml` có thể lộ thông tin cấu hình/tên Secret tham chiếu, nên kiểm tra trước khi chia sẻ ra ngoài tổ chức.

### 12.2. Ba tình huống minh họa

**Tình huống A — Pod bị SchedulingGated và không xuất hiện Events thiếu tài nguyên.** Kiểm tra còn gate nào, bên nào chịu trách nhiệm, điều kiện bên ngoài đã hoàn tất chưa. Không sửa nodeSelector để “giúp Pod chạy” khi scheduler chưa bắt đầu.

**Tình huống B — Hai gate đã gỡ, nhưng giờ Pod báo `FailedScheduling: Insufficient memory`.** Đây là **bước chuyển trạng thái hợp lý**: scheduler đã bắt đầu đánh giá node và phát hiện hạn chế thật. Cần xử lý request/capacity, quota và node placement, không thêm gate lại.

**Tình huống C — Một Deployment liên tục thiếu Available replicas sau rollout.** Pod template chứa gate nhưng gate controller chỉ xử lý Pod ban đầu, bỏ sót Pod được ReplicaSet tạo sau đó. Cần sửa controller theo hướng watch/reconcile **mọi Pod mới** có gate, định danh bằng UID và làm thao tác idempotent.

## 13. Checklist vận hành và thiết kế gate production

1. **Rõ mục tiêu:** gate chặn bước nào cần hoàn thành trước scheduling, không lẫn với readiness hay giới hạn tài nguyên node.
2. **Rõ owner:** mỗi gate có tên hợp lệ, controller phụ trách và điều kiện gỡ cụ thể.
3. **Tạo gate từ đầu:** Pod spec ban đầu hoặc mutating admission có kiểm soát; không chờ tạo Pod rồi mới thêm gate.
4. **Gỡ một chiều:** chỉ xóa đúng gate đã hoàn thành; dùng patch an toàn với cập nhật đồng thời.
5. **Rõ RBAC:** controller có quyền cần thiết nhưng không được patch Pod vô hạn ngoài phạm vi; dùng admission để kiểm soát field/actor khi cần.
6. **Có metric và deadline vận hành:** theo dõi số Pod gated/thời gian gated, cảnh báo kẹt và quy trình can thiệp.
7. **Kiểm tra phụ thuộc:** tránh vòng chờ với PVC `WaitForFirstConsumer` hoặc controller khác đang chờ scheduler.
8. **Đo capacity sau gate:** CPU/memory requests, taints, affinity, volume topology vẫn được đánh giá khi scheduler bắt đầu.
9. **Tương thích workload controller:** Pods mới từ Deployment/Job/CronJob cũng phải được gate controller xử lý.
10. **Không coi gate là security boundary độc lập:** kết hợp admission, quyền patch, audit và quy trình phê duyệt.
11. **Kiểm tra rollout:** gate kéo dài làm Pod chưa Ready/Available, ảnh hưởng Deployment progress deadline và SLO.
12. **Diễn tập failure:** controller offline, race patch, gỡ một phần gate, node hết capacity và cluster autoscaler chưa kịp bổ sung.

## 14. Câu hỏi tự kiểm tra

1. `spec.schedulingGates` nằm ở cấp nào của Pod và có tác dụng gì với scheduler?
2. Một Pod có `status.phase=Pending`. Vì sao chỉ giá trị này chưa đủ để kết luận đang thiếu CPU?
3. Pod có hai gate, chỉ một gate được gỡ. Scheduler có được bắt đầu xếp lịch bình thường không?
4. Có thể thêm gate vào một Pod đã tạo, hoặc đưa Pod đã chạy về trạng thái gated bằng patch không?
5. `PodScheduled=False, reason=SchedulingGated` khác gì với `PodScheduled=False, reason=Unschedulable` và Events `FailedScheduling`?
6. Gỡ gate có bảo đảm Pod lập tức Running và Ready không? Những bước nào vẫn có thể thất bại?
7. Scheduling gate và readiness gate khác nhau về thời điểm và tác động tới Service thế nào?
8. Một Pod bị gate, tại sao thường chưa có Events “Insufficient cpu” dù node đang thiếu tài nguyên?
9. Scheduling gate có tự giữ sẵn CPU/RAM hoặc GPU cho Pod không?
10. Vì sao dùng gate chờ PVC Bound có thể gây deadlock với `WaitForFirstConsumer`?
11. Vì sao controller chỉ gỡ gate cho một Pod ban đầu là chưa đủ khi Deployment tạo Pod thay thế?
12. Tại sao người có `patch pods` cần được kiểm soát quyền cẩn thận, dù chỉ định gỡ gate?
13. Hai controller gỡ các gate khác nhau gần như đồng thời. Nên xử lý nguy cơ thay đổi vị trí phần tử trong array thế nào?
14. Pod đã được gán node rồi xuất hiện `ImagePullBackOff`. Đây còn là vấn đề scheduling gate không?
15. Khi thiết kế gate có ý nghĩa phê duyệt bảo mật, vì sao cần cả admission/RBAC/audit chứ không chỉ đặt tên gate?

**Gợi ý đáp án:** (1) `Pod.spec.schedulingGates`; ngăn scheduler thực hiện xếp lịch khi danh sách chưa trống. (2) Pending có thể do gate, do scheduling fail hoặc kubelet chưa khởi chạy container. (3) Không. (4) Không; chỉ được gỡ gate sau khi tạo. (5) Gated là cố ý chưa bắt đầu, Unschedulable là scheduler không tìm được node phù hợp. (6) Không; còn scheduler, kubelet, image, volume, network và readiness. (7) Scheduling gate chặn gán node, readiness gate tác động Pod Ready sau khi được chạy. (8) Scheduler chưa thử node vì gate. (9) Không. (10) PVC có thể cần scheduler chọn node mới được bind. (11) Mỗi Pod mới nhận gate từ template. (12) RBAC patch Pod không giới hạn theo field; cần policy và actor rõ ràng. (13) Đọc lại Pod, patch có `test` hoặc cơ chế concurrency có kiểm soát rồi retry idempotent. (14) Không; đó là giai đoạn kubelet sau scheduling. (15) Gate là tín hiệu, không tự xác minh ai được phép gỡ.

**Ghi nhớ:** **Scheduling gate nói “chưa được bắt đầu xếp lịch”; `FailedScheduling` nói “đã thử nhưng chưa tìm được node phù hợp”.** Hãy kiểm tra **`spec.schedulingGates` → `PodScheduled` condition → `spec.nodeName` → Events → kubelet/container/readiness** theo đúng thứ tự. Gate chỉ nên được gỡ khi điều kiện ngoài đã được xác minh; sau khi gate trống, mọi ràng buộc về CPU, memory, node, taint và volume vẫn phải được scheduler đáp ứng để Pod có thể chạy và phục vụ traffic.
