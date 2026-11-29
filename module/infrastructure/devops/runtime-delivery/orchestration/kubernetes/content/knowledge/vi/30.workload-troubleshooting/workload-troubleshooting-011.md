# Pod ở trạng thái Terminating và đánh giá trước khi ép xóa

Khi chạy `kubectl get pods`, đôi lúc Pod hiển thị `Terminating` trong nhiều phút dù một lệnh xóa, rollout hoặc thao tác drain đã được gửi. Thao tác `kubectl delete pod --force --grace-period=0` có thể làm đối tượng Pod biến mất khỏi API nhanh hơn, nhưng **không bảo đảm process trên Node đã dừng**. Với ứng dụng có dữ liệu trạng thái, ghi vào volume hoặc tham gia một cụm có leader/quorum, xóa cưỡng bức sai thời điểm có thể tạo hai tiến trình cùng dùng một danh tính logic và gây hỏng dữ liệu.

Bài học thuộc chương **Chẩn đoán workload** của module điều phối Kubernetes. Trọng tâm là **xác định Pod đang dừng bình thường hay bị mắc kẹt**, phân biệt lỗi ở ứng dụng, kubelet/Node, finalizer và storage; kiểm tra tác động đến Deployment, StatefulSet, Service và PodDisruptionBudget; sau đó lựa chọn chờ, sửa nguyên nhân, hoặc ép xóa khi có căn cứ và biện pháp an toàn. Các ví dụ sử dụng lệnh chỉ đọc cho quá trình quan sát và đặt lệnh xóa cưỡng bức trong phần đánh giá rủi ro riêng.

## 1. Hiểu đúng `Terminating`

### 1.1. `Terminating` là trạng thái trình bày, không phải Pod phase

Kubernetes Pod có các phase chính như `Pending`, `Running`, `Succeeded`, `Failed` và `Unknown`. `Terminating` mà `kubectl get pods` hiển thị **không phải một giá trị độc lập của `status.phase`**. Nó thường cho biết Pod đã nhận yêu cầu xóa và có `metadata.deletionTimestamp` nhưng đối tượng vẫn còn trong API.

Đọc các trường sau để xác nhận:

| Trường | Điều cần hiểu |
| --- | --- |
| `metadata.deletionTimestamp` | Thời điểm API server ghi nhận dự định xóa Pod. Có giá trị nghĩa là yêu cầu xóa đã được chấp nhận; chưa chứng minh process đã chết |
| `metadata.deletionGracePeriodSeconds` | Grace period liên quan yêu cầu xóa đang diễn ra, nếu được ghi nhận |
| `spec.terminationGracePeriodSeconds` | Khoảng thời gian dừng êm mặc định của Pod (thông thường 30 giây nếu không cấu hình); không phải đồng hồ bảo đảm tuyệt đối trong mọi lỗi hạ tầng |
| `metadata.finalizers` | Danh sách thành phần phải hoàn tất công việc dọn dẹp trước khi API xóa hẳn object |
| `status.phase` | Phase theo vòng đời Pod, có thể vẫn là `Running` khi giao diện hiển thị `Terminating` |
| `status.containerStatuses` | Process/container đang chạy, đã dừng, mã thoát, lần restart |
| `spec.nodeName` | Node mà Pod được gán, điểm bắt đầu để tìm trạng thái kubelet và khả năng liên lạc |

Ví dụ dữ liệu **minh họa**:

```yaml
metadata:
  name: payments-0
  namespace: app
  deletionTimestamp: "2026-11-29T03:15:00Z"
  deletionGracePeriodSeconds: 30
  finalizers:
    - example.com/storage-cleanup
spec:
  nodeName: worker-3
  terminationGracePeriodSeconds: 30
status:
  phase: Running
```

Pod này đã được yêu cầu xóa và vẫn có finalizer tùy chỉnh. `phase: Running` không phủ định việc nó đang ở quy trình kết thúc, nhưng bản ghi cũng **chưa cho biết** process thực tế trên `worker-3` đã dừng chưa.

### 1.2. Xóa Pod là chuỗi bước phối hợp

Một quy trình dừng êm thông thường diễn ra như sau:

```mermaid
flowchart TD
    A["Người dùng / controller / drain yêu cầu xóa hoặc eviction"] --> B["API server ghi deletionTimestamp và grace period"]
    B --> C["Pod xuất hiện Terminating trong kubectl"]
    C --> D["Kubelet trên Node quan sát Pod cần dừng"]
    D --> E["Thực thi preStop nếu có và đủ điều kiện"]
    E --> F["Yêu cầu process dừng (thường SIGTERM)"]
    F --> G{"Container kết thúc trong grace period?"}
    G -->|Có| H["Kubelet dọn container và tài nguyên cục bộ"]
    G -->|Không| I["Hết thời hạn: cố dừng cưỡng bức (thường SIGKILL)"]
    I --> H
    H --> J{"Còn finalizer hoặc trở ngại hoàn tất?"}
    J -->|Có| K["API object còn lại; cần điều tra"]
    J -->|Không| L["Pod được xóa khỏi API"]
```

Sơ đồ tóm lược đường đi phổ biến; một số bước chạy bất đồng bộ và thứ tự thực tế phụ thuộc container runtime, sidecar, cấu hình Pod, phiên bản Kubernetes và lỗi hạ tầng. Trong lúc dừng, EndpointSlice có thể đánh dấu endpoint đang kết thúc để thiết bị định tuyến ngừng cấp **lưu lượng mới**, trong khi ứng dụng hoàn thành những request còn lại.

Khi nhận tín hiệu dừng, ứng dụng phải chủ động thực hiện shutdown: ngừng nhận request mới, chờ request đang xử lý trong giới hạn thời gian, flush/commit dữ liệu, nhả lease/lock và thoát. Nếu process chính không truyền đúng tín hiệu xuống tiến trình con (chẳng hạn shell không dùng `exec`) hoặc `preStop` bị treo, việc dừng có thể kéo dài.

**Không có bảo đảm rằng mọi thứ sẽ hoàn tất đúng sau 30 giây:** thời gian xử lý của kubelet, khả năng Node liên lạc, preStop, finalizer, runtime và volume cleanup có thể ảnh hưởng kết quả. Khoảng grace chủ yếu quy định ngân sách shutdown thông thường khi Node còn hoạt động và nhận được yêu cầu.

### 1.3. Ai có thể khởi động quá trình xóa?

Nguồn yêu cầu có thể là:

- Người vận hành hoặc pipeline trực tiếp gọi `DELETE Pod`.
- Deployment rollout hoặc scale xuống, làm ReplicaSet giảm Pod cũ.
- StatefulSet cập nhật, scale hoặc đổi template theo chiến lược của nó.
- Job/CronJob hoàn thành hay tác vụ dọn dẹp controller.
- `kubectl drain` gọi **Eviction API** đối với Pod đủ điều kiện, thường xét PodDisruptionBudget (PDB).
- Node bị áp lực hoặc bị đánh dấu bảo trì khiến Pod bị loại bỏ tùy cơ chế.

Xem ownerReferences, Events và lịch sử triển khai để biết nguồn thay đổi. `deletionTimestamp` tự thân **không ghi danh tính người khởi xướng**; nếu cần truy chủ thể API request, audit log (nếu bật, có quyền và còn retention) mới phù hợp.

## 2. Thu thập bằng chứng trước mọi hành động

Giả sử namespace là `app` và Pod là `payments-0`. Đó chỉ là tên minh họa; cần thay bằng tên Pod đang gặp sự cố. Bắt đầu bằng xác minh đúng cụm:

```bash
kubectl config current-context
kubectl get namespaces
kubectl -n app get pod payments-0 -o wide
kubectl -n app describe pod payments-0
```

Khi truy cụm production, nên ghi lại **cluster/context, namespace, tên, Pod UID, Node, thời điểm bắt đầu Terminating**. Tên Pod có thể được dùng lại bởi StatefulSet sau khi một object cũ biến mất; UID giúp phân biệt lần tồn tại cũ với lần thay thế.

### 2.1. Đọc metadata và trạng thái trực tiếp

```bash
kubectl -n app get pod payments-0 -o yaml

kubectl -n app get pod payments-0 -o jsonpath='{.metadata.uid}{"\n"}{.metadata.deletionTimestamp}{"\n"}{.metadata.deletionGracePeriodSeconds}{"\n"}{.spec.terminationGracePeriodSeconds}{"\n"}{.metadata.finalizers}{"\n"}{.spec.nodeName}{"\n"}{.status.phase}{"\n"}'

kubectl -n app get pod payments-0 -o jsonpath='{range .status.containerStatuses[*]}{.name}{"\t"}{.state.running.startedAt}{"\t"}{.state.terminated.reason}{"\t"}{.state.terminated.exitCode}{"\n"}{end}'
```

Nếu dùng PowerShell, có thể cần điều chỉnh cách trích dẫn JSONPath khi shell diễn giải dấu nháy; `-o yaml` là cách đối chiếu đầy đủ. Nếu `metadata.deletionTimestamp` không có, chưa thể khẳng định Pod đang trải qua quá trình xóa chỉ dựa vào giao diện hoặc ảnh chụp cũ.

Đọc cả `status.conditions` và trạng thái init container/sidecar nếu có. Container đang `Terminated` không đồng nghĩa object xóa được ngay: có thể còn finalizer hoặc lỗi cleanup. Ngược lại, object đã biến mất khỏi API **không phải chứng cứ chắc chắn** process trên Node đã kết thúc khi đã dùng force delete.

### 2.2. Đọc Event và log, biết giới hạn của chúng

```bash
kubectl -n app get events --sort-by=.metadata.creationTimestamp
kubectl -n app describe pod payments-0

# Thay "payments" bằng tên container có thật trong Pod.
kubectl -n app logs payments-0 -c payments --timestamps --tail=200
```

Event có thể cho biết `Killing`, lỗi preStop hook, volume mount/unmount, vấn đề Node hoặc component tương ứng; tuy nhiên Event lưu có thời hạn, có thể gộp, bị trễ hay không hiện đủ. Log stdout/stderr có thể cho thấy ứng dụng đã nhận SIGTERM và bắt đầu flush/close. Với Pod đã bị xóa hẳn, khả năng đọc log qua `kubectl logs` thường mất; nếu có hệ thống log tập trung thì truy theo Pod UID, container ID và mốc thời gian.

Không suy luận “không có Event nghĩa là kubelet không làm gì” hoặc “log ghi Shutting down nghĩa là process đã chết”. Cần kiểm tra trạng thái runtime và Node khi kết luận về việc process còn sống.

### 2.3. Kiểm tra owner và sức khỏe workload

```bash
kubectl -n app get pod payments-0 -o jsonpath='{.metadata.ownerReferences}'
kubectl -n app get deployments
kubectl -n app get statefulsets
kubectl -n app get replicasets
kubectl -n app get pdb
kubectl -n app get pods -o wide
```

Cần hiểu Pod thuộc:

- **Deployment/ReplicaSet:** controller thường quản lý số replica khả dụng. Pod mới có thể được tạo trong rollout; vẫn cần kiểm tra readiness, replica và capacity trước khi kết luận force delete vô hại.
- **StatefulSet:** Pod mang danh tính bền vững như `payments-0`, có thể dùng PVC/volume ổn định. Việc API tạo lại cùng ordinal trong khi process cũ còn chạy là tình huống **rủi ro cao**.
- **Job/CronJob:** Pod có thể đang thực hiện một tác vụ hữu hạn; ép xóa dễ gây xử lý lặp nếu tác vụ chưa commit hoặc không idempotent.
- **Pod không có owner:** xóa object có thể làm workload biến mất vĩnh viễn cho đến khi quy trình triển khai tạo lại.

PDB đặc biệt quan trọng khi có drain/eviction; xem `disruptionsAllowed` và selector tương ứng. Tuy nhiên **PDB không phải nguyên nhân thông thường khiến một Pod đã có `deletionTimestamp` bị treo**. PDB giới hạn eviction tự nguyện *trước khi yêu cầu đó được chấp nhận*; direct Pod deletion và force delete không được PDB bảo vệ như Eviction API.

## 3. Phân loại nguyên nhân Pod bị giữ ở Terminating

| Nhóm nguyên nhân | Bằng chứng thường gặp | Hướng điều tra phù hợp |
| --- | --- | --- |
| **Graceful shutdown lâu** | Thời gian từ `deletionTimestamp` còn ngắn so với grace; log đang xử lý request/flush; Node khỏe | Xem grace period, `preStop`, tín hiệu PID 1, thời gian thực tế cần để hoàn tất |
| **Hook hoặc ứng dụng không thoát** | preStop báo lỗi/treo; log dừng giữa chừng; thời gian vượt grace; Node vẫn liên lạc | Kiểm tra hook, child process, kubelet/container runtime và shutdown path |
| **Finalizer chưa hoàn tất** | `metadata.finalizers` khác rỗng; object vẫn tồn tại sau khi container dừng | Xác định chủ sở hữu finalizer, controller dọn dẹp và tài nguyên phụ thuộc |
| **Node/kubelet không liên lạc** | Node `Ready=False/Unknown`, Event Node bất thường, mất heartbeat | Kiểm tra Node, hạ tầng, khả năng process cũ còn sống, yêu cầu fencing |
| **Container runtime hoặc volume cleanup kẹt** | Node vẫn sống nhưng kubelet báo lỗi stop/unmount; VolumeAttachment/PVC bất thường | Nhờ operator xem kubelet/runtime/CSI; kiểm tra attachment và ứng dụng còn giữ file |
| **Rollout, drain hoặc controller đồng thời thay đổi** | Nhiều Pod đang dừng, PDB không cho eviction mới, resource áp lực | Xác định sequence của controller, replica, disruption budget và quyền vận hành |
| **Chưa đủ bằng chứng hoặc chỉ là hiển thị cũ** | Ảnh chụp không khớp `kubectl get ... -o yaml` | Lấy lại trạng thái trực tiếp, so UID, context và mốc thời gian |

Không có một mốc cố định kiểu “quá 5 phút phải force delete”. Một ứng dụng xử lý giao dịch có thể cần grace dài; một Pod với finalizer tùy chỉnh cần controller dọn dẹp; một Node bị cô lập mạng có thể vẫn còn ghi dữ liệu. Tiêu chí phải dựa trên **nguyên nhân và ảnh hưởng của việc thay thế Pod**.

## 4. Nhánh điều tra A: ứng dụng đang dừng êm hoặc bị kẹt trong hook

### 4.1. Xác nhận ngân sách shutdown

```bash
kubectl -n app get pod payments-0 -o jsonpath='{.spec.terminationGracePeriodSeconds}{"\n"}'
kubectl -n app get pod payments-0 -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
kubectl -n app get pod payments-0 -o yaml
```

Trong Pod spec, kiểm tra `containers[].lifecycle.preStop`, image, command/args và `terminationGracePeriodSeconds`. Grace period thường bắt đầu tính khi kubelet xử lý termination và bao gồm thời gian `preStop`; nếu hook chiếm hết ngân sách, ứng dụng còn ít thời gian nhận TERM để thoát. Kubelet có thể xin gia hạn ngắn trong một số phiên bản khi preStop vẫn chạy, nhưng không thể dựa vào đó để thiết kế shutdown.

Ví dụ một hook dễ kéo dài hoặc treo:

```yaml
terminationGracePeriodSeconds: 45
containers:
  - name: api
    image: registry.example.com/team/api:2.1.0
    lifecycle:
      preStop:
        exec:
          command:
            - /bin/sh
            - -c
            - "curl -fsS http://127.0.0.1:8080/drain"
```

Trong cấu hình này, lệnh `curl` không có timeout rõ ràng và phụ thuộc ứng dụng/đường HTTP loopback đáp ứng. Nếu handler đang chờ DB hoặc deadlock, hook có thể dùng cạn grace period. Ví dụ chỉ nhằm nhận diện vấn đề; nếu image không có `/bin/sh` hoặc `curl`, hook có thể thất bại thay vì chạy.

Một thiết kế dừng êm tốt thường gồm: cho endpoint readiness báo không sẵn sàng, ngừng nhận request mới, dọn các kết nối đang mở, flush/commit đúng hạn, thoát process chính với mã phù hợp và đo thời gian shutdown dưới tải thực tế.

### 4.2. Kiểm tra tín hiệu đến PID 1

Container có thể chạy `/bin/sh -c "/app/server & wait"` hoặc startup script tự tạo child process. Nếu script không truyền SIGTERM xuống tiến trình con hoặc chờ sai cách, ứng dụng không shutdown đúng hạn. Khởi động executable trực tiếp hoặc dùng `exec` khi phù hợp giúp việc nhận tín hiệu rõ ràng hơn.

```yaml
# Ví dụ entrypoint cho image có /bin/sh
command: ["/bin/sh", "-c"]
args:
  - "exec /app/server --port 8080"
```

Không thay đổi entrypoint ngay trên production để thử nghiệm thiếu kiểm soát: cần xác minh image thực có executable, phụ thuộc startup và cách process xử lý SIGTERM. Log, metric shutdown và thử nghiệm trong môi trường tương đương có ích hơn chỉ quan sát `Terminating`.

### 4.3. Ảnh hưởng đến traffic và Service

Khi Pod đang kết thúc, EndpointSlice thường đánh dấu endpoint `terminating=true` và `ready=false` để tương thích với client cũ; trường `serving` có thể cho biết endpoint vẫn phục vụ được trong khi drain. Có ngoại lệ về cách biểu diễn readiness, chẳng hạn Service dùng `publishNotReadyAddresses`. Vì vậy, không suy đoán traffic chỉ từ nhãn `Terminating` của Pod.

Nếu Pod phục vụ qua Service tên `payments`:

```bash
kubectl -n app get service payments -o yaml
kubectl -n app get endpointslices -l kubernetes.io/service-name=payments -o yaml
```

Kiểm tra các endpoint thuộc đúng Pod/UID, tình trạng `ready`, `serving`, `terminating` và khả năng replica thay thế đã Ready. Việc Service không gửi traffic mới **không chứng minh** không còn kết nối đang xử lý hoặc không còn writer vào database.

**Nên chờ và quan sát** khi ứng dụng đang drain hợp lệ, Node khỏe và thời gian còn nằm trong cửa sổ shutdown dự kiến. Đánh giá có thể gồm số kết nối còn lại, request duration, metric backlog, transaction đang mở và readiness của replica thay thế.

## 5. Nhánh điều tra B: finalizer ngăn object bị xóa

Finalizer là các chuỗi trong `metadata.finalizers`, dùng để buộc một controller hoặc cơ chế dọn dẹp hoàn tất trước khi xóa object khỏi API. Khi một object có finalizer nhận yêu cầu xóa, API server đặt `deletionTimestamp` nhưng giữ object đến khi danh sách finalizer trống.

Xem finalizer:

```bash
kubectl -n app get pod payments-0 -o jsonpath='{.metadata.finalizers}{"\n"}'
kubectl -n app get pod payments-0 -o yaml
```

Nếu thấy finalizer tên miền ứng dụng như `example.com/storage-cleanup`, cần trả lời:

1. Controller/hệ thống nào sở hữu finalizer và có đang chạy khỏe không?
2. Finalizer đang bảo vệ dữ liệu nào: lease, tài nguyên bên ngoài, snapshot, trạng thái giao dịch, hay bước cleanup?
3. Controller có lỗi RBAC, dependency, API, timeout hoặc thiếu tài nguyên không?
4. Có bằng chứng cleanup đã hoàn tất hoặc hệ thống đã được cô lập/fenced an toàn chưa?

**Force delete không phải cách đáng tin để bỏ qua finalizer.** Một yêu cầu `--force --grace-period=0` có thể rút ngắn dừng êm nhưng object vẫn bị finalizer giữ lại. Việc patch/xóa finalizer bằng tay bỏ qua giao thức dọn dẹp của controller và có thể để lại dữ liệu/ràng buộc ngoài Kubernetes; chỉ nên cân nhắc qua quy trình xử lý riêng với chủ sở hữu finalizer, sau khi xác minh hậu quả. Bài này không cung cấp lệnh xóa finalizer tùy tiện.

Phân biệt finalizer trên **Pod** với finalizer `kubernetes.io/pvc-protection` trên **PVC**: cần kiểm tra object nào thực sự đang bị giữ. Một PVC ở `Terminating` không mặc nhiên đồng nghĩa Pod có finalizer.

## 6. Nhánh điều tra C: Node không sẵn sàng hoặc kubelet không hoàn tất cleanup

### 6.1. Kiểm tra Node

```bash
kubectl -n app get pod payments-0 -o jsonpath='{.spec.nodeName}{"\n"}'
kubectl get nodes -o wide
kubectl describe node worker-3
kubectl get node worker-3 -o yaml
```

`worker-3` chỉ là tên ví dụ. Tìm `Ready=True/False/Unknown`, thời gian heartbeat, dấu hiệu áp lực bộ nhớ/đĩa, taint và Event của Node. Có quyền phù hợp mới đọc được Node toàn cụm; không có quyền là giới hạn RBAC, không phải bằng chứng Node khỏe.

Node `NotReady` hoặc `Unknown` là tín hiệu quan trọng, nhưng **không phải chứng cứ chắc chắn máy ảo/máy vật lý đã tắt**. Node có thể bị tách khỏi mạng API server trong khi process ứng dụng vẫn chạy và vẫn kết nối được đến storage hoặc database. Nếu đó là Pod ghi dữ liệu, việc force delete rồi để controller tạo Pod mới có thể sinh hai writer.

Tùy mức quyền và nền tảng, quản trị viên Node có thể cần kiểm tra nhật ký kubelet, container runtime, mạng giữa Node và control plane, trạng thái compute instance và hệ thống giám sát. Người vận hành workload nên cung cấp Pod UID, Node, khoảng thời gian, Event và yêu cầu xác minh **process cũ đã chết hay đã được fencing**.

### 6.2. Storage và CSI là nhánh kiểm tra bắt buộc với StatefulSet

```bash
kubectl -n app get pod payments-0 -o yaml
kubectl -n app get pvc
kubectl get pv
kubectl get volumeattachments
```

`VolumeAttachment` là tài nguyên cấp cụm, có thể không được RBAC cho phép xem; danh sách PVC/PV cũng cần lọc theo claim thuộc đúng Pod. Xem Event và trạng thái từ CSI controller/operator nếu có quyền. Những điều cần kiểm chứng:

- Pod dùng volume nào, access mode nào (`ReadWriteOnce`, `ReadWriteOncePod`, `ReadWriteMany`) và có đang mount ở Node cũ không?
- Có tiến trình/Node cũ vẫn ghi dữ liệu hoặc giữ file handle không?
- Driver CSI và backend storage đã detach/unmount thành công chưa?
- Workload có yêu cầu leader election, lease, quorum hoặc fencing độc lập không?

**`ReadWriteOnce` không tự tương đương cơ chế khóa ứng dụng hay fencing writer.** Nó giới hạn cách mount theo Node trong những điều kiện nhất định, không chứng minh không có hai process đang ghi trên cùng Node hoặc qua đường truy cập khác. `ReadWriteOncePod` có thể giới hạn việc sử dụng PVC chặt hơn khi được hỗ trợ, nhưng cũng không thay thế xác minh tình trạng process trên Node bị cô lập trước thao tác nguy hiểm.

Với workload stateful, thứ tự an toàn thường là **xác minh trạng thái Node và writer cũ → thực hiện fencing/khóa cần thiết theo runbook → xác nhận storage có thể chuyển quyền → mới cân nhắc force delete để controller tái tạo Pod**. Nếu chưa xác minh được các điều kiện này, nên chuyển cho nhóm vận hành hạ tầng và storage.

## 7. Eviction, PodDisruptionBudget và lý do drain có thể bị chặn

Khi chạy `kubectl drain`, đối với nhiều Pod được quản lý, client gửi yêu cầu tới **Eviction API**. Eviction xét PDB để tránh giảm số Pod khả dụng vượt mức đã khai báo trong disruption tự nguyện. Nếu PDB không cho phép, yêu cầu eviction có thể bị từ chối hoặc phải chờ; đó là một nhánh khác với Pod đã được API chấp nhận xóa và có `deletionTimestamp`.

Các lệnh quan sát:

```bash
kubectl -n app get pdb
kubectl -n app describe pdb payments-pdb
kubectl -n app get pods -o wide
kubectl -n app get deployments,statefulsets
```

Kiểm tra selector của PDB có thực sự chọn Pod tương ứng không, `disruptionsAllowed` và replica Ready. Nếu `disruptionsAllowed=0`, tìm xem thiếu replica, readiness lỗi, quorum/capacity hạn chế hoặc cấu hình PDB quá nghiêm ngặt. Không tự xóa Pod trực tiếp để “vượt PDB” khi mục tiêu là drain an toàn; direct deletion không đi qua bảo vệ eviction như mong muốn.

Ví dụ:

- Deployment có 3 replicas, PDB yêu cầu tối thiểu 2 Pod Available; drain một Node có thể đợi khi các replica khác chưa Ready.
- StatefulSet 3 replicas nhưng chỉ 2 khỏe; một lần eviction mới có thể làm mất quorum nếu cứ cố vượt cơ chế bảo vệ.

Nếu Pod đã có `deletionTimestamp` nhưng không biến mất, phải quay lại nhánh graceful shutdown, Node, finalizer và cleanup. Tăng timeout của `drain` không khắc phục được finalizer hoặc process treo.

## 8. Quyết định trước khi ép xóa

`kubectl delete pod --force --grace-period=0` yêu cầu API xóa đối tượng ngay, **không đợi xác nhận từ kubelet rằng process đã dừng**. Nếu Node đang mất liên lạc với control plane, process có thể tiếp tục chạy. Controller có thể tạo bản thay thế trong khi bản cũ vẫn tồn tại ngoài tầm nhìn API server.

### 8.1. Bảng cân nhắc theo loại workload

| Workload / tình trạng | Rủi ro khi force delete | Cần xác minh trước |
| --- | --- | --- |
| Deployment stateless, nhiều replica khỏe, không giữ local state | Có thể tương đối thấp nhưng vẫn có request đang xử lý và rủi ro tăng tải bản thay thế | Pod đang phục vụ traffic không, replica mới Ready chưa, Node có còn chạy không |
| API/worker dùng queue có xử lý tác vụ | Có thể xử lý trùng hoặc mất xử lý nếu không checkpoint/ack đúng | Chính sách ack/retry, idempotency, inflight job, consumer group |
| Job/CronJob đang chạy | Chạy lại tác vụ hoặc mất side effect trung gian | Có thể retry an toàn, checkpoint, transaction và khóa ngoài |
| StatefulSet có PVC/định danh cố định | Rất cao: hai process cùng ordinal, tranh quyền ghi, split-brain/hỏng dữ liệu | Fencing Node cũ, lease/quorum, volume detach, owner đồng ý |
| Node `Unknown`, không biết process cũ còn chạy | Cao kể cả khi workload trông stateless | Bằng chứng từ hạ tầng về Node/instance và ứng dụng |
| Pod có finalizer bảo vệ cleanup | Nguy cơ bỏ dở tài nguyên phụ thuộc; force không tự bỏ finalizer | Chủ sở hữu finalizer, trạng thái cleanup, quy trình phục hồi |

### 8.2. Sáu câu hỏi bắt buộc

Trước khi thực hiện force delete trên production, người ra quyết định phải trả lời được:

1. **Đúng đối tượng chưa?** Cluster/context, namespace, tên Pod, UID, owner, Node và thời điểm deletion có xác thực?
2. **Lý do mắc kẹt là gì?** Graceful shutdown còn hợp lệ, hook lỗi, finalizer, kubelet hoặc storage? Có chứng cứ đủ để loại trừ lỗi hiển thị?
3. **Process cũ còn sống không?** Đã nhận bằng chứng kubelet/container runtime hoặc xác nhận hạ tầng rằng Node/process cũ đã dừng? Nếu Node unreachable, có phương án fencing phù hợp chưa?
4. **Có dữ liệu trạng thái không?** PVC, database transaction, leader lease, queue ack, shared lock, in-flight request hoặc local storage có thể bị ảnh hưởng?
5. **Bản thay thế có an toàn không?** Controller tạo Pod mới ra sao, còn replica đủ phục vụ không, giới hạn capacity, readiness và PDB/quorum đang thế nào?
6. **Ai phê duyệt và làm sao xác minh?** Runbook, người sở hữu dịch vụ/hạ tầng, cách theo dõi duplicate writer, rollback/cứu hộ và lưu bằng chứng đã rõ chưa?

Nếu các câu 3 hoặc 4 chưa trả lời được đối với StatefulSet hoặc dữ liệu quan trọng, **không nên ép xóa**. Chờ xác minh/fencing hoặc chuyển tuyến phù hợp. `Terminating` lâu là triệu chứng cần điều tra; nó không tự cấp quyền xóa cưỡng bức.

### 8.3. Phân biệt các lệnh thường bị hiểu sai

| Lệnh / cách gọi | Tác động |
| --- | --- |
| `kubectl delete pod NAME -n NAMESPACE` | Yêu cầu xóa thông thường, sử dụng cơ chế graceful termination phù hợp |
| `kubectl delete pod NAME -n NAMESPACE --wait=false` | Client không chờ kết thúc; **không có nghĩa** yêu cầu force hoặc Pod đã dừng |
| `kubectl wait --for=delete pod/NAME -n NAMESPACE --timeout=120s` | Chờ đối tượng biến mất khỏi API; không trực tiếp ra lệnh xóa |
| `kubectl delete pod NAME -n NAMESPACE --force --grace-period=0` | Force delete, có thể bỏ qua chờ xác nhận từ kubelet; nguy cơ process cũ còn chạy |
| Xóa `metadata.finalizers` bằng patch | Bỏ qua cơ chế dọn dẹp controller; không phải biện pháp khắc phục mặc định |

**Ví dụ lệnh force delete để nhận biết, chỉ chạy khi đã hoàn tất đánh giá và được phê duyệt:**

```bash
kubectl -n app delete pod payments-0 --force --grace-period=0
```

Trong thực tế, đây là lệnh **thay đổi tài nguyên**, có thể kích hoạt controller tạo Pod mới ngay. Không sao chép lệnh từ tài liệu vào production khi chưa đối chiếu danh tính Pod và rủi ro nêu trên. Với Pod có finalizer, object có thể vẫn tồn tại vì finalizer chưa được gỡ. Đừng gửi lặp nhiều lệnh force delete để cố sửa tình huống không hiểu rõ.

## 9. Quy trình ra quyết định có thể thực hiện trong incident

```mermaid
flowchart TD
    A["Pod hiển thị Terminating lâu bất thường"] --> B["Xác nhận cluster, namespace, UID, deletionTimestamp"]
    B --> C{"Graceful shutdown vẫn trong thời gian dự kiến?"}
    C -->|Có| D["Quan sát log/drain, capacity, EndpointSlice"]
    C -->|Không hoặc chưa rõ| E["Kiểm tra finalizers, container, Node, Event, volume"]
    E --> F{"Có finalizer chưa hoàn tất?"}
    F -->|Có| G["Liên hệ/khôi phục controller sở hữu cleanup"]
    F -->|Không| H{"Node/process cũ có thể còn chạy?"}
    H -->|Có hoặc chưa biết| I["Xác minh thực tế; fencing khi cần"]
    H -->|Đã xác nhận dừng an toàn| J["Kiểm tra workload/volume/PDB/quorum và khả năng bản thay thế"]
    I --> J
    J --> K{"Rủi ro xử lý được và có phê duyệt?"}
    K -->|Chưa| L["Dừng force delete; điều tra hoặc chuyển tuyến"]
    K -->|Có| M["Cân nhắc force delete có kiểm soát"]
    M --> N["Xác minh Pod mới, workload, volume và dữ liệu"]
    D --> O["Chờ dừng hợp lệ rồi xác minh"]
    G --> O
```

Nhánh từ “xác minh thực tế” đến đánh giá thay thế **chỉ hợp lệ nếu đã đạt điều kiện an toàn cần thiết**, đặc biệt là fencing với hệ thống stateful; không được hiểu rằng vừa xem Node `NotReady` là có thể xóa.

### Mẫu bằng chứng tối thiểu

```text
Cluster/context:    prod-eu-1
Namespace:          app
Pod / UID:          payments-0 / 12345678-aaaa-4444-bbbb-123456789abc
Owner:              StatefulSet/payments
Node:               worker-3
Deletion timestamp: 2026-11-29T03:15:00Z
Grace period:       30s
Finalizers:         []
Node Ready:         Unknown (không chứng minh process chết)
PVC:                data-payments-0 (cần xác minh mount/attach)
Replica/quorum:     Chưa xác nhận
Kết luận:           Chưa đủ điều kiện force delete; chuyển hạ tầng kiểm tra/fence Node
```

Mẫu nhấn mạnh bằng chứng và giới hạn của kết luận. Khi chuyển tuyến cho nhóm khác, giữ Pod UID và mốc thời gian, tránh chỉ ghi “Pod bị treo”.

## 10. Tình huống điển hình

### Tình huống A: Pod có `preStop` đang hoàn thành kết nối còn mở

**Dữ kiện:** Pod của Deployment `web` có grace period 120 giây, đã `Terminating` 50 giây; Node `Ready=True`; log đang ghi “draining 25 requests”; các replica còn lại Ready và nhận request mới.

**Kết luận tạm thời:** shutdown đang diễn ra trong thời gian dự kiến. Việc force delete ngay có thể hủy request và làm tăng retry. Nên quan sát thêm metric kết nối, theo dõi đến hết cửa sổ đã được thiết kế, kiểm tra endpoint readiness và tìm request không kết thúc nếu quá thời gian.

**Hành động cải tiến sau incident:** giới hạn timeout của preStop và từng request, điều chỉnh shutdown window dựa trên latency thực tế, kiểm tra xử lý SIGTERM/PID 1.

### Tình huống B: Pod đã dừng container nhưng finalizer vẫn tồn tại

**Dữ kiện:** Container có `state.terminated`, Node khỏe, đã vượt thời gian shutdown; Pod YAML có `metadata.finalizers: ["example.com/backup-cleanup"]`.

**Kết luận tạm thời:** khâu xử lý finalizer cần được điều tra. Yêu cầu force delete với grace bằng 0 không tự loại bỏ finalizer. Cần xác định controller sở hữu finalizer, xem log/permission/dependency của nó và xác minh backup/cleanup trước khi quyết định sửa cơ chế dọn dẹp.

**Sai lầm cần tránh:** patch `finalizers: []` chỉ vì muốn màn hình sạch; tài nguyên backup bên ngoài có thể còn dang dở.

### Tình huống C: StatefulSet gặp Node mất liên lạc

**Dữ kiện:** `db-0` ở `Terminating`, Node `worker-3` chuyển `Ready=Unknown`; PVC là volume của database. Kubernetes không nhận heartbeat nhưng trạng thái compute instance chưa được kiểm chứng.

**Kết luận tạm thời:** không đủ cơ sở xác nhận `db-0` đã ngừng ghi. Nếu force delete, StatefulSet có thể tạo lại Pod `db-0` với cùng identity trong API trong khi writer cũ vẫn chạy.

**Hành động phù hợp:** liên hệ đội quản trị Node/storage và owner database, kiểm tra máy cũ, fencing/lease/quorum, detach volume và failover theo runbook. Sau khi an toàn, mới cân nhắc force delete và xác minh integrity.

### Tình huống D: `kubectl drain` chờ PDB

**Dữ kiện:** drain một Node dừng ở eviction của Deployment; PDB có `disruptionsAllowed=0` do một replica chưa Ready, Pod đó chưa có `deletionTimestamp`.

**Kết luận tạm thời:** chưa phải Pod mắc kẹt ở `Terminating`; Eviction API đang bảo vệ availability. Hướng đúng là phục hồi readiness/capacity hoặc xử lý budget theo quy trình, thay vì xóa trực tiếp để vượt cơ chế PDB.

### Tình huống E: Sau force delete API không còn Pod cũ nhưng storage vẫn lỗi

**Dữ kiện:** Pod cũ biến mất, controller tạo Pod mới, nhưng Pod mới bị `ContainerCreating` và Event liên quan attach/mount volume.

**Kết luận tạm thời:** force delete chỉ thay đổi trạng thái API; không đảm bảo storage Node cũ đã nhả attachment. Tiếp tục điều tra CSI/PV/PVC/VolumeAttachment và writer cũ, không liên tục xóa Pod mới. Nếu đây là database, kiểm tra quyền truy cập dữ liệu trước khi cho ứng dụng ghi trở lại.

## 11. Xác minh sau khi Pod kết thúc hoặc đã được xử lý

Một cuộc xử lý thành công cần chứng minh **dịch vụ phục hồi** và **không có tác dụng phụ do Pod cũ**. Chỉ thấy tên Pod không còn trong `kubectl get` là chưa đủ.

```bash
# Đối tượng cũ đã biến mất hay chưa?
kubectl -n app get pod payments-0

# Theo dõi workload owner và Pod mới (nếu có).
kubectl -n app get statefulsets,deployments
kubectl -n app get pods -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp

# Nếu là Deployment, thay tên tương ứng.
kubectl -n app rollout status deployment/payments --timeout=120s

# Nếu ứng dụng nhận traffic qua Service:
kubectl -n app get endpointslices -l kubernetes.io/service-name=payments -o yaml

# Nếu có volume:
kubectl -n app get pvc
kubectl get volumeattachments
```

`kubectl -n app get pod payments-0` trả `NotFound` có thể là kết quả bình thường sau xóa thành công; nếu cùng tên xuất hiện lại ở StatefulSet, so **UID mới** để phân biệt Pod được tái tạo. Lệnh `rollout status` ở ví dụ chỉ dành cho Deployment thực sự tồn tại; với StatefulSet, kiểm tra `readyReplicas`, `updatedReplicas`, `currentRevision/updateRevision` tùy phiên bản và chiến lược, cùng health check ứng dụng.

Điểm xác minh tùy workload:

1. **Controller:** replica mong muốn và hiện tại, Pod Ready, rollout thành công, không liên tục tạo/xóa.
2. **Traffic:** Service/EndpointSlice, lỗi request, timeout, latency, session đang xử lý và SLO.
3. **Dữ liệu:** PVC được gắn đúng nơi, không còn writer/lease trái phép, không có split-brain, replication/quorum nhất quán.
4. **Tác vụ nền:** queue backlog, ack/retry, các job bị chạy trùng hoặc thiếu xử lý.
5. **Hạ tầng:** Node và CSI không còn lỗi stop/unmount/attach, Event mới không báo tái diễn.
6. **Dấu vết:** lưu Pod UID, các log/Event còn có, lý do quyết định và bằng chứng fencing/approval vào incident; loại bỏ Secret/token khỏi dữ liệu chia sẻ.

Nếu cần theo dõi Pod biến mất bằng lệnh chỉ đọc:

```bash
kubectl -n app wait --for=delete pod/payments-0 --timeout=120s
```

Lệnh đợi này chỉ xác minh đối tượng đã biến mất khỏi API trong thời hạn đã chọn; nếu hết thời gian chờ, phải điều tra tiếp chứ không tự động chuyển sang force delete.

## 12. Sai lầm phổ biến và bài tập tự kiểm tra

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Terminating là một Pod phase nên `status.phase` phải bằng Terminating.” | Đây thường là trạng thái hiển thị khi có `deletionTimestamp`; phase có thể vẫn `Running` |
| “Quá 30 giây thì chắc chắn process đã chết.” | Kubelet có thể không nhận lệnh, Node bị cô lập, hoặc cleanup/finalizer chưa hoàn tất |
| “Force delete bảo đảm kubelet đã kill tiến trình.” | API có thể xóa object mà không đợi xác nhận từ Node |
| “Node NotReady nghĩa là máy đã tắt.” | Node có thể chỉ mất liên lạc với control plane nhưng vẫn chạy và ghi storage |
| “ReadWriteOnce bảo vệ hoàn toàn khỏi double writer.” | Access mode không thay thế application lock, lease, fencing và xác minh process cũ |
| “PDB làm Pod đang xóa bị treo.” | PDB chủ yếu ảnh hưởng yêu cầu eviction trước khi được chấp nhận; sau khi Pod có deletionTimestamp cần kiểm tra nhánh khác |
| “Chỉ cần xóa finalizer là xong.” | Finalizer là hợp đồng cleanup; bỏ nó có thể để lại tài nguyên hoặc trạng thái dữ liệu không an toàn |
| “Pod cũ biến mất khỏi API tức sự cố đã hết.” | Phải xác minh workload, endpoints, dữ liệu, volume và process cũ theo mức rủi ro |

**Câu hỏi luyện tập:**

1. Một Pod `Terminating` có `status.phase=Running`. Hai trường metadata nào giúp xác nhận nó đã nhận yêu cầu xóa?
2. Với Pod của Deployment đang drain 80 giây trong ngân sách grace 120 giây và còn request đang xử lý, nên quan sát gì trước khi làm gì thêm?
3. Vì sao một StatefulSet Pod trên Node `Unknown` là ca nguy hiểm khi dùng `--force --grace-period=0`? Cần bằng chứng an toàn nào?
4. Khi Pod có finalizer tùy chỉnh, vì sao force delete không phải biện pháp sửa đúng nguyên nhân?
5. Một thao tác `drain` không eviction được Pod vì PDB. Trường hợp này khác gì Pod đã có `deletionTimestamp` nhưng không biến mất?
6. Sau khi force delete, Pod mới báo lỗi attach volume. Những nguồn dữ liệu nào phải được đối chiếu để tránh ghi dữ liệu từ hai nơi?

**Kết quả cần đạt:** người học biết bắt đầu từ `deletionTimestamp`, grace period, finalizer, owner và Node; đọc Event/log/probe/storage đúng ngữ cảnh; phân biệt graceful termination hợp lệ với lỗi cleanup; đánh giá PDB và rủi ro thay thế workload; chỉ cân nhắc ép xóa khi đã xác nhận process cũ, an toàn dữ liệu và quyền vận hành. Trong hệ thống điều phối theo trạng thái mong muốn, **xóa object khỏi API và chấm dứt tác động thực tế của workload là hai việc cần được xác minh riêng**.
