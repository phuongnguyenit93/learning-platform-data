# Xử lý Pod StatefulSet bị kẹt khi cập nhật hoặc khi node gặp sự cố

## Mục tiêu học tập

StatefulSet quản lý các Pod **có danh tính ổn định và vòng đời có thứ tự**. Điều này rất hữu ích cho database, message broker và các hệ thống cần volume gắn với từng thành viên, nhưng cũng khiến việc khắc phục sự cố khác đáng kể so với Deployment. Một Pod chưa Ready có thể chặn cập nhật các Pod khác; một node mất liên lạc có thể khiến một Pod vừa không thể xác nhận đã dừng, vừa không thể chuyển volume an toàn sang node mới.

Bài thuộc chương **StatefulSet** của lộ trình vận hành Kubernetes: từ Pod, Service, networking, storage, scheduling và RBAC đến theo dõi, cập nhật, autoscaling và xử lý sự cố theo nguyên tắc trạng thái mong muốn. Sau khi học, bạn có thể:

1. Giải thích vì sao thứ tự ordinal, Pod identity và PVC riêng khiến StatefulSet xử lý rollout/node failure khác Deployment.
2. Đọc `spec.updateStrategy`, `spec.podManagementPolicy`, `status.currentRevision`, `updateRevision` và trạng thái Pod để phân biệt rollout chậm với rollout thực sự bị kẹt.
3. Chẩn đoán Pod `Pending`, `NotReady`, `CrashLoopBackOff`, `Terminating`, `Unknown` và các lỗi attach/mount volume.
4. Khôi phục bản cập nhật Pod template lỗi bằng cách hoàn nguyên cấu hình, rồi xử lý Pod không Ready theo đúng thứ tự, **không xóa dữ liệu**.
5. Xây dựng quy trình xử lý node NotReady/unreachable, xác minh node cũ đã ngừng chạy (**fencing**) trước các thao tác cưỡng bức có nguy cơ tạo hai writer.
6. Thực hành an toàn trên cluster lab có StorageClass/PVC và biết giới hạn của một lần diễn tập so với phục hồi dữ liệu production.

## 1. Điều gì khiến StatefulSet khác Deployment?

StatefulSet giữ danh tính ổn định cho từng thành viên bằng **ordinal**, thường là các tên `web-0`, `web-1`, `web-2`. Khi Pod được tạo lại, tên/ordinal dự kiến được giữ nhưng **UID, node và IP có thể thay đổi**. Khi dùng `volumeClaimTemplates`, mỗi ordinal thường có một PVC riêng, chẳng hạn `data-web-0`, `data-web-1`.

~~~mermaid
flowchart TD
    S["StatefulSet web<br/>replicas: 3"]
    H["Headless Service web-hl<br/>ổn định tên DNS từng Pod"]
    P0["Pod web-0<br/>ordinal 0"]
    P1["Pod web-1<br/>ordinal 1"]
    P2["Pod web-2<br/>ordinal 2"]
    V0[("PVC data-web-0")]
    V1[("PVC data-web-1")]
    V2[("PVC data-web-2")]
    S --> P0
    S --> P1
    S --> P2
    H -.-> P0
    H -.-> P1
    H -.-> P2
    P0 --- V0
    P1 --- V1
    P2 --- V2
~~~

Điều quan trọng khi xử lý sự cố:

- **Danh tính không thay đổi chỉ vì Pod được thay thế:** `web-1` mới có thể gắn lại `data-web-1`, nhưng việc gắn thành công phụ thuộc loại volume và trạng thái node cũ.
- **Dữ liệu không tự được sao chép giữa các ordinal:** PVC của `web-0` khác PVC của `web-1`. StatefulSet không tự triển khai replication hoặc bầu leader cho database.
- **Thứ tự mặc định có thể chặn tiến trình:** nếu `web-2` đang được cập nhật nhưng chưa Ready, controller có thể chưa cập nhật `web-1`.
- **Tự xóa Pod không giải quyết mọi trường hợp:** controller có thể tạo lại Pod mắc cùng lỗi; xóa cưỡng bức khi node đang partition có thể gây hai tiến trình cùng tin mình là thành viên `web-1`.

### Danh tính mạng và dữ liệu

Với headless Service `web-hl` trong namespace `stateful-lab`, từng Pod có thể được gọi bằng tên như:

~~~text
web-0.web-hl.stateful-lab.svc.cluster.local
web-1.web-hl.stateful-lab.svc.cluster.local
~~~

DNS có thể phụ thuộc trạng thái Ready và chính sách publish địa chỉ; tên ổn định **không đảm bảo Pod lúc nào cũng truy cập được**. IP Pod có thể thay đổi khi tái lập. Tính nhất quán dữ liệu, fencing và failover ứng dụng vẫn là trách nhiệm của phần mềm stateful/đơn vị vận hành.

## 2. Vì sao Pod bị kẹt khi StatefulSet cập nhật?

### 2.1. RollingUpdate mặc định thực hiện theo thứ tự ngược

StatefulSet thường dùng `updateStrategy.type: RollingUpdate`. Với cách cập nhật **OrderedReady** mặc định, controller bắt đầu thay thế Pod có ordinal cao nhất và chờ Pod mới **Running và Ready** (và qua `minReadySeconds` nếu được đặt), rồi mới chuyển xuống ordinal thấp hơn.

Ví dụ StatefulSet có ba Pod, cập nhật từ v1 sang v2:

~~~mermaid
flowchart TD
    A["web-0, web-1, web-2<br/>v1 đang Ready"]
    B["Đổi Pod template sang v2"]
    C["Thay web-2 -> v2<br/>chờ Ready"]
    D{"web-2 Ready?"}
    E["Thay web-1 -> v2"]
    F["Thay web-0 -> v2"]
    G["Rollout hoàn tất"]
    X["Rollout bị chặn<br/>web-1 và web-0 vẫn v1"]
    A --> B --> C --> D
    D -->|"Không"| X
    D -->|"Có"| E --> F --> G
~~~

**Thứ tự minh họa trên có thể thay đổi khi cấu hình chiến lược đặc biệt hoặc phiên bản hỗ trợ các tính năng bổ sung; cần đọc cấu hình và trạng thái thực tế.** Ở chế độ chuẩn, một Pod lỗi là đủ khiến các ordinal thấp hơn không được cập nhật.

### 2.2. `podManagementPolicy` không phải nút sửa lỗi rollout

Hai chính sách thường gặp:

| Trường | Ý nghĩa | Cảnh báo |
|---|---|---|
| `podManagementPolicy: OrderedReady` (mặc định) | Tạo/scale theo thứ tự ordinal và chờ điều kiện tương ứng | Pod ở ordinal thấp chưa Ready có thể chặn scale-up. |
| `podManagementPolicy: Parallel` | Cho phép tạo hoặc xóa Pod đồng thời khi **scale** | **Không biến rolling update mặc định thành cập nhật song song**; thay policy không tự sửa một Pod mới bị lỗi. |

Điều này quan trọng trong sự cố: nếu StatefulSet bị chặn tại `web-2` trong một lần rollout, đặt `podManagementPolicy: Parallel` không phải cách đáng tin cậy để “vượt qua” Pod lỗi.

### 2.3. Partition có thể khiến “không cập nhật” là đúng thiết kế

Một cấu hình khác:

~~~yaml
updateStrategy:
  type: RollingUpdate
  rollingUpdate:
    partition: 2
~~~

Với ordinal bắt đầu từ 0 và `replicas: 3`, các Pod ordinal **từ 2 trở lên** là đối tượng được cập nhật. `web-0` và `web-1` giữ Pod template cũ. Nếu partition lớn hơn số replica, không Pod nào được cập nhật vì chưa đạt ngưỡng ordinal.

Đây có thể là **canary/rollout từng phần có chủ đích**, không nhất thiết là controller bị treo. Trước khi chẩn đoán, kiểm tra `partition` và quy trình phát hành.

### 2.4. Chiến lược `OnDelete` cần xóa Pod có chủ đích

~~~yaml
updateStrategy:
  type: OnDelete
~~~

Với `OnDelete`, việc sửa Pod template **không tự động** thay các Pod hiện có. Pod được tạo lại với template mới khi Pod cũ bị xóa hoặc không còn. Nếu quên chiến lược này, người vận hành có thể tưởng rollout bị kẹt dù StatefulSet đang làm đúng cấu hình.

Đừng xóa hàng loạt Pod stateful để ép cập nhật: phải hiểu replication, quorum và kế hoạch bảo toàn dữ liệu của ứng dụng.

## 3. Các trạng thái cần đọc trước khi hành động

Trước khi thay đổi, xác nhận context, namespace và tên StatefulSet. Với ví dụ `web` trong `stateful-lab`:

~~~bash
kubectl config current-context
kubectl -n stateful-lab get statefulset web -o wide
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab get pvc
~~~

Các trường quan trọng:

| Trường | Diễn giải |
|---|---|
| `spec.replicas` | Số thành viên StatefulSet mong muốn. |
| `spec.template` | Pod template mà controller phải hội tụ tới theo chiến lược hiện tại. |
| `spec.updateStrategy` | `RollingUpdate`/`OnDelete`, `partition` và các tùy chọn được hỗ trợ. |
| `spec.podManagementPolicy` | Cách quản lý thứ tự khi scale; không nên nhầm với update strategy. |
| `status.replicas` | Số replica controller ghi nhận. |
| `status.readyReplicas` | Số Pod Ready theo báo cáo. |
| `status.availableReplicas` | Số Pod đã Available (nếu phiên bản API báo trường này). |
| `status.currentRevision` | Revision mà controller xem là revision hiện tại/cũ trong tiến trình điều phối. |
| `status.updateRevision` | Revision của Pod template mà controller muốn triển khai. |
| `status.currentReplicas`, `updatedReplicas` | Số Pod tương ứng các revision, nếu được báo cáo. |
| `metadata.generation` và `status.observedGeneration` | Thế hệ khai báo và thế hệ controller đã quan sát; giúp nhận ra controller còn chưa kịp xử lý. |

Nếu `currentRevision` khác `updateRevision` và có Pod mới chưa Ready, rollout có thể đang ở trạng thái chuyển tiếp. Tuy vậy, **hai revision bằng nhau cũng chưa chứng minh ứng dụng khỏe**; phải xem số Pod Ready/Available và kiểm tra ứng dụng.

StatefulSet quản lý các **ControllerRevision** để lưu lịch sử Pod template. Bạn có thể dùng:

~~~bash
kubectl -n stateful-lab rollout history statefulset/web
kubectl -n stateful-lab get controllerrevisions
kubectl -n stateful-lab get pods -l app=web --show-labels
kubectl -n stateful-lab rollout status statefulset/web --timeout=120s
~~~

Label `controller-revision-hash` ở Pod và các ControllerRevision liên quan giúp xác định Pod nào đang mang template nào. Đừng tự sửa label hoặc xóa ControllerRevision để “đặt lại” lịch sử.

### Phân biệt timeout của kubectl với lỗi Pod

`kubectl rollout status ... --timeout=120s` có thể thoát khi **client đã chờ đủ thời gian**, không tự động chứng minh StatefulSet hỏng hoặc Pod không thể phục hồi. Không suy rằng StatefulSet có cùng `progressDeadlineSeconds` như Deployment: không áp dụng trường này cho StatefulSet theo cách của Deployment.

Muốn kết luận nguyên nhân, cần xem Pod, Events, PVC và node; đừng chỉ dựa trên dòng “timed out waiting for the condition”.

## 4. Bảng nhận diện sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Bằng chứng nên thu thập |
|---|---|---|
| Pod mới `Running` nhưng `Ready=False` | Readiness probe lỗi, app warm-up chậm, cấu hình sai, readiness gate | `describe pod`, app logs, Events, probe path/port, trạng thái Service. |
| `ImagePullBackOff` / `ErrImagePull` | Tag sai, registry/TLS/DNS, imagePullSecrets lỗi | Container waiting reason và Events trên Pod. |
| `CrashLoopBackOff` | Process thoát, thiếu config/secret, lỗi dependency hoặc OOM | `logs --previous`, `lastState`, exit code, memory limits. |
| Pod `Pending` + `FailedScheduling` | Thiếu tài nguyên, taint, affinity, PVC chưa bind hoặc topology volume | Pod Events, PVC, node allocatable, StorageClass. |
| Pod `ContainerCreating` kéo dài | Volume mount/attach, CNI, image pull, kubelet/runtime | `describe pod`, `describe pvc`, node Events, CSI controller. |
| `Multi-Attach error` | Volume chưa detach khỏi node cũ, topology/access mode không cho phép mount mới | Pod/PVC/PV/VolumeAttachment và trạng thái node cũ. |
| Pod `Terminating` rất lâu | Node unreachable, kubelet không xác nhận dừng, grace period/finalizer, volume cleanup | Node conditions, Pod deletionTimestamp/finalizers, kubelet/CSI events. |
| Pod `Unknown` hoặc nằm trên node `NotReady` | Control plane mất tín hiệu từ kubelet, node tắt hoặc phân vùng mạng | `get nodes`, `describe node`, hạ tầng xác nhận nguồn điện và đường mạng. |
| StatefulSet không cập nhật ordinal thấp | Pod ordinal cao chưa Ready hoặc partition chặn | `spec.updateStrategy`, ControllerRevision, Pod ở ordinal cao. |
| Đã revert template nhưng Pod lỗi vẫn ở revision cũ | Known failure mode của OrderedReady khi Pod mới không Ready | So sánh updateRevision/currentRevision, Pod hash, Events; cân nhắc xóa **Pod lỗi** sau khi đã revert. |
| PVC vẫn còn sau khi xóa Pod | Thông thường PVC được giữ để bảo vệ dữ liệu | `get pvc`, retention policy và reclaim policy. |

Nếu một Pod đang Pending do **node chưa phù hợp**, sửa readiness probe thường không có tác dụng vì container còn chưa chạy. Nếu Pod NotReady do ứng dụng lỗi, xóa PVC sẽ không sửa code/config mà có thể làm mất dữ liệu.

## 5. Cách chẩn đoán theo chuỗi phụ thuộc

### 5.1. Bắt đầu từ StatefulSet

~~~bash
kubectl -n stateful-lab describe statefulset web
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab rollout history statefulset/web
kubectl -n stateful-lab get pods -l app=web -o wide
~~~

Xác định Pod **ordinal nào đầu tiên chưa đạt kỳ vọng**. Với RollingUpdate mặc định, thường kiểm tra ordinal cao nhất đang được cập nhật trước, không mở đầu bằng việc xóa Pod thấp nhất.

### 5.2. Đi sâu vào Pod đang lỗi

~~~bash
kubectl -n stateful-lab describe pod web-1
kubectl -n stateful-lab get pod web-1 -o yaml
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
~~~

Quan sát `status.conditions`, `containerStatuses`, `initContainerStatuses`, `restartCount`, `lastState.terminated.reason` và `spec.nodeName`.

Nếu container từng chạy:

~~~bash
kubectl -n stateful-lab logs web-1 -c nginx --tail=100
kubectl -n stateful-lab logs web-1 -c nginx --previous --tail=100
~~~

`--previous` chỉ hoạt động nếu có log của lần container trước còn truy cập được. Với lỗi image pull hoặc volume attach trước khi container chạy, có thể không có log ứng dụng; Events và trạng thái container mới là dữ liệu đầu tiên.

### 5.3. Kiểm tra PVC và node

~~~bash
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab describe pvc data-web-1
kubectl get nodes -o wide
kubectl describe node TEN_NODE
~~~

Thay `TEN_NODE` bằng tên node từ `kubectl get pod -o wide`. Các thao tác này cần quyền RBAC thích hợp. Chỉ kiểm tra tài nguyên node/CSI trong phạm vi được cấp quyền; không tự cấp thêm cluster-admin để xử lý một Pod đơn lẻ.

Đối với StorageClass/CSI, xác định PVC đã `Bound` chưa, PV dùng access mode gì, có topology constraint nào và có thông báo attach/mount thất bại không.

## 6. Rollout bị kẹt vì Pod template mới lỗi: khôi phục như thế nào?

### 6.1. Tình huống phổ biến

StatefulSet `web` có hai replica đã Ready ở v1. Bạn cập nhật Pod template v2 với readiness probe sai. Controller thay `web-1` trước; Pod `web-1` v2 chạy nhưng NotReady. Vì chế độ cập nhật có thứ tự, `web-0` vẫn v1. Rollout bị chặn chờ `web-1`.

Một phản xạ dễ gặp là **đổi template v2 về v1 và chờ**. Tuy nhiên, với StatefulSet OrderedReady có một tình huống đặc biệt: sau khi revert template, controller có thể **vẫn chờ Pod lỗi theo revision cũ thành Ready**, nên bản cập nhật không tự tháo gỡ.

### 6.2. Quy trình khôi phục có kiểm soát

1. **Xác định tác nhân quản lý**: manifest GitOps, Helm, operator hay lệnh thủ công; tránh vừa revert trong API vừa bị GitOps đặt lại template lỗi.
2. **Ghi nhận trạng thái hiện tại**: StatefulSet spec/status, revision, Pod ordinal, Events và PVC. Với dịch vụ có replication, kiểm tra leader/quorum và quyền ghi dữ liệu.
3. **Sửa nguyên nhân trong desired state**: hoàn nguyên trường Pod template lỗi về cấu hình tốt hoặc dùng `kubectl rollout undo statefulset/web` theo lịch sử phù hợp, sau khi kiểm tra bản đích.
4. **Kiểm tra Pod lỗi vẫn tồn tại hay không**: khi controller vẫn chờ Pod không Ready ở revision lỗi, cần xử lý riêng Pod đó.
5. **Nếu node còn khỏe, chỉ xóa Pod lỗi bằng cách thông thường** sau khi đảm bảo tác vụ không gây mất quorum, và để StatefulSet controller tái tạo đúng ordinal theo desired state đã sửa.
6. **Quan sát lại** ControllerRevision, Pod readiness, PVC mount, trạng thái rollout và sức khỏe ứng dụng. Chỉ tiếp tục ordinal khác khi đã đủ bằng chứng.

Ví dụ trong namespace lab, **sau khi đã revert spec và đã xác nhận node vẫn hoạt động**:

~~~bash
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab get pod web-1 -o wide

# Chỉ cho lab: delete thông thường, có graceful termination
kubectl -n stateful-lab delete pod web-1 --wait=true

kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab rollout status statefulset/web --timeout=180s
~~~

Lệnh delete thông thường **khác hoàn toàn** force delete: Kubernetes có cơ hội chấm dứt Pod qua kubelet và thực hiện unmount. Nếu node mất liên lạc và không thể xác minh Pod cũ đã dừng, **không áp dụng quy trình xóa này như thể đó chỉ là một rollout lỗi trên node khỏe**; xem mục 7.

### 6.3. Vì sao xóa Pod trước khi revert có thể khiến lỗi lặp?

Nếu `spec.template` vẫn chứa readiness path sai hoặc image không tồn tại, controller sẽ tạo lại `web-1` từ **desired state đang lỗi**. Pod mới lại NotReady và quy trình cập nhật tiếp tục kẹt. Cần sửa nguồn cấu hình trước, rồi mới cân nhắc thay thế Pod bị chặn.

### 6.4. Vì sao không xóa StatefulSet/PVC để “reset”?

Xóa StatefulSet không sửa được image, readiness, dữ liệu hay topology; nó còn tác động tới ownership và vòng đời Pod/PVC. Xóa PVC có thể **xóa quyền truy cập hoặc dữ liệu thực** tùy StorageClass, CSI và reclaim policy. Đối với database, tạo Pod trắng với cùng danh tính nhưng dữ liệu khác có thể nguy hiểm hơn rollout thất bại.

## 7. Node NotReady hoặc unreachable: ưu tiên an toàn dữ liệu

Khi một node mất mạng, control plane **không thể khẳng định** tiến trình trên node đó đã ngừng chạy. Node có thể thật sự tắt nguồn, cũng có thể đang chạy ứng dụng và ghi vào storage nhưng mất kết nối tới API server. Đây là khác biệt cốt lõi giữa **lỗi node** và **lỗi Pod bình thường**.

~~~mermaid
flowchart TD
    A["Stateful Pod không khả dụng<br/>Node NotReady / Unreachable"]
    B{"Node cũ có còn<br/>khả năng chạy workload/ghi dữ liệu?"}
    C["Chưa biết hoặc còn chạy"]
    D["Đã xác nhận dừng an toàn / fenced"]
    E["Không force-delete<br/>không ép attach volume<br/>điều tra mạng/kubelet/ứng dụng"]
    F["Kiểm tra PVC/PV/CSI, topology,<br/>quorum và kế hoạch failover"]
    G["Thực hiện quy trình phục hồi<br/>theo runbook/storage admin"]
    H["Theo dõi Pod thay thế,<br/>Ready và nhất quán dữ liệu"]
    A --> B
    B -->|"Chưa chắc"| C --> E
    B -->|"Đã xác nhận"| D --> F --> G --> H
~~~

### 7.1. Thu thập bằng chứng trước

~~~bash
kubectl get nodes -o wide
kubectl describe node TEN_NODE
kubectl -n stateful-lab get pod web-1 -o wide
kubectl -n stateful-lab describe pod web-1
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
~~~

Hãy phân biệt:

- **`NodeNotReady` hoặc `Unknown`:** trạng thái node/kubelet không đủ tin cậy. Không suy rằng máy đã tắt hoàn toàn.
- **Pod `Terminating` trên node mất liên lạc:** yêu cầu xóa có thể đã được ghi trong API nhưng kubelet không xác nhận đã dừng tiến trình.
- **Node đã được shutdown graceful có xác nhận:** kubelet và hạ tầng có thể ghi nhận quy trình shutdown, giúp thay thế Pod an toàn hơn.
- **Sự cố mất nguồn hoàn toàn (non-graceful shutdown):** cần xác minh ngoài control plane hoặc cơ chế fencing độc lập, rồi dùng quy trình được quản trị viên phê duyệt.

Kubernetes có các taint `node.kubernetes.io/not-ready` và `node.kubernetes.io/unreachable`, cùng cơ chế toleration/eviction. Pod thông thường được thêm các toleration mặc định khoảng **300 giây** cho những tình huống này, nhưng giá trị có thể bị override và còn tùy policy/phiên bản cluster. Không dùng mốc 300 giây như cam kết rằng Pod hoặc volume sẽ tự chuyển node chính xác ở giây thứ 300.

### 7.2. Fencing là gì?

**Fencing** là hành động/bằng chứng làm cho node hoặc instance cũ **không thể tiếp tục ghi** vào dữ liệu đang được dùng để phục hồi ở nơi khác. Tùy hạ tầng, nó có thể là xác nhận tắt nguồn qua hệ thống quản lý máy ảo, cách ly truy cập storage, thiết bị STONITH hoặc cơ chế khóa/leader fencing của ứng dụng.

Đối với workload stateful, trình tự an toàn là:

1. Xác định Pod/ordinal, volume và node cũ.
2. Kiểm tra tính khả dụng của node cũ bằng tín hiệu **ngoài API Kubernetes** nếu cần: console/hypervisor/BMC/storage.
3. Xác nhận node/tiến trình cũ đã dừng hoặc bị fencing, để tránh hai writer.
4. Kiểm tra replication/quorum và trạng thái dữ liệu theo runbook của ứng dụng.
5. Phối hợp quản trị viên cluster/storage để thực hiện recovery cần thiết, rồi xác minh PVC được attach/mount trên node phù hợp.
6. Chỉ tuyên bố phục hồi khi Pod mới Ready **và** ứng dụng đã kiểm tra được tính nhất quán dữ liệu.

**Không tự chạy `kubectl delete pod --force --grace-period=0` khi node cũ chưa được xác minh đã dừng.** Force delete có thể làm đối tượng Pod biến mất khỏi Kubernetes API trước khi tiến trình trên node cũ thực sự kết thúc. Nếu StatefulSet tạo lại cùng ordinal ở node khác, hai tiến trình có thể cùng nhận một danh tính hoặc tranh cùng dữ liệu.

### 7.3. Node shutdown không graceful và taint out-of-service

Kubernetes có cơ chế xử lý node mất điện không graceful (trong các phiên bản hỗ trợ) với taint `node.kubernetes.io/out-of-service`. Khi điều kiện và quy trình quản trị được thỏa mãn, taint này có thể hỗ trợ xử lý Pod không còn chạy và giải phóng volume để phục hồi.

Đây là **thao tác cấp cluster ảnh hưởng nhiều Pod/volume**, không phải mẹo sử dụng cho bất kỳ node `NotReady` nào. Chỉ quản trị viên được ủy quyền nên áp dụng theo runbook **sau khi xác nhận node đã shutdown hoặc fencing**; nếu dùng sai khi node còn hoạt động, rủi ro split-brain và mất dữ liệu tăng lên. Bài lab này không thực hiện gắn taint out-of-service hay shutdown node.

## 8. PVC, CSI và Multi-Attach: đọc đúng trước khi thay volume

### 8.1. Quan hệ PVC theo ordinal

Một StatefulSet có `volumeClaimTemplates`:

~~~yaml
volumeClaimTemplates:
  - metadata:
      name: data
    spec:
      accessModes: ["ReadWriteOnce"]
      resources:
        requests:
          storage: 1Gi
~~~

thường tạo các PVC `data-web-0`, `data-web-1` khi StatefulSet tên `web` tạo Pod tương ứng. Khi `web-1` được thay thế, controller muốn sử dụng lại `data-web-1` thay vì tạo PVC có tên ngẫu nhiên.

Điều này không tự bảo đảm dữ liệu an toàn trong mọi sự cố. Khả năng attach/mount phụ thuộc vào PV, CSI driver, access mode, topology và tình trạng node cũ.

### 8.2. `ReadWriteOnce` không có nghĩa “chỉ một Pod trong toàn cluster”

| Access mode | Cách hiểu vận hành |
|---|---|
| `ReadWriteOnce` (RWO) | Volume có thể được mount đọc-ghi bởi **một node** tại một thời điểm theo semantics của storage; nhiều Pod trên cùng node vẫn có thể cùng dùng nếu driver cho phép. |
| `ReadWriteOncePod` (RWOP) | Giới hạn dùng volume đọc-ghi cho **một Pod trong toàn cluster** khi CSI/cluster hỗ trợ đầy đủ. |
| `ReadOnlyMany` / `ReadWriteMany` | Các kiểu truy cập nhiều node tùy khả năng lưu trữ; không tự cung cấp transaction, locking hay replication ứng dụng. |

Ngay cả khi có RWO/RWOP, không coi access mode là bằng chứng rằng tiến trình trên node cũ đã dừng trong một sự cố partition. Storage fencing và ứng dụng vẫn cần được xem xét.

### 8.3. Chẩn đoán lỗi attach/mount

~~~bash
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab describe pvc data-web-1
kubectl -n stateful-lab describe pod web-1
kubectl get storageclass
~~~

Với quyền quản trị thích hợp có thể cần kiểm tra PV, `VolumeAttachment` và log CSI controller/node plugin. Những đối tượng đó có thể chứa thông tin hạ tầng nhạy cảm và không nhất thiết người vận hành namespace được cấp quyền đọc.

Các lý do thường gặp:

- PVC `Pending` vì không có StorageClass/provisioner hoặc topology binding phù hợp.
- PVC đã `Bound` nhưng Pod bị `FailedMount` do node/plugin hoặc thông tin filesystem.
- `Multi-Attach` vì volume còn gắn node cũ, trong khi node mới không được phép attach đồng thời.
- Mount được nhưng dữ liệu cần recovery ở cấp database trước khi trở lại phục vụ.

Không xóa `VolumeAttachment`, finalizer, PV hoặc PVC chỉ để xóa thông báo lỗi mà không có runbook của CSI/storage provider. Việc ép detach có thể cắt I/O của tiến trình còn chạy và gây hỏng filesystem/dữ liệu.

### 8.4. Xóa Pod không mặc nhiên xóa PVC, nhưng cần đọc retention policy

Mặc định, PVC do `volumeClaimTemplates` tạo thường được **giữ lại** khi Pod hoặc StatefulSet bị xóa, nhằm bảo vệ dữ liệu. Một số cluster/phiên bản hỗ trợ `spec.persistentVolumeClaimRetentionPolicy` với các lựa chọn như `Retain`/`Delete` cho sự kiện scale hoặc xóa StatefulSet. Chính sách này khác với `persistentVolumeReclaimPolicy` của PV/StorageClass, vốn ảnh hưởng dữ liệu lưu trữ sau khi PVC bị xóa.

Trước bất kỳ thao tác scale-down, xóa StatefulSet hoặc cleanup có PVC, kiểm tra cả hai lớp chính sách và phương án backup; **không giả định tạo lại Pod là tạo lại dữ liệu đã mất**.

## 9. Runbook ra quyết định theo tình huống

### Tình huống A — Rollout kẹt, node và PVC vẫn khỏe

1. Xem chiến lược RollingUpdate/OnDelete, partition và ordinal nào đang được thay.
2. Xem Pod status, readiness, image pull, logs và Events.
3. Sửa manifest/nguồn cấu hình lỗi, xác minh desired Pod template đã đổi.
4. Nếu OrderedReady vẫn chờ Pod ở revision lỗi, xóa **chỉ Pod đó theo cách graceful**, sau khi xác nhận tác động quorum và node còn khỏe.
5. Theo dõi Pod được tạo lại gắn đúng PVC, Ready, rồi controller mới xử lý ordinal tiếp theo.

### Tình huống B — Pod kẹt do scheduling hoặc volume

1. Xác nhận PVC `Pending` hay `Bound` và Pod đang chờ schedule hay chờ mount.
2. Đọc Events, StorageClass, access mode, topology, node capacity/taints.
3. Xử lý nguyên nhân hạ tầng: provisioner, quyền storage, quota, node phù hợp hoặc CSI; không sửa app probe khi container chưa chạy.
4. Không delete PVC nhằm “thử lại”, đặc biệt với dữ liệu production.

### Tình huống C — Node NotReady / mất liên lạc

1. Đóng băng các thao tác ép xóa/ép detach; thu thập bằng chứng Pod, node, PV và hạ tầng.
2. Xác minh node cũ đã ngừng thực thi hoặc được fencing **bằng cơ chế tin cậy**.
3. Kiểm tra quorum, leader, dữ liệu và khả năng mount an toàn theo runbook ứng dụng/CSI.
4. Sau khi đã fencing, phối hợp cluster/storage admin thực hiện phục hồi.
5. Quan sát Pod mới và thử nghiệm đọc/ghi ứng dụng theo kế hoạch, không chỉ dựa vào `Running`.

| Nên làm ngay | Tránh làm khi chưa có bằng chứng |
|---|---|
| `get`, `describe`, Events/log/metrics, kiểm tra revision và PVC | Xóa ngẫu nhiên các Pod có ordinal thấp hơn |
| Xác nhận context, RBAC, storage và owner | `delete pvc` hoặc `delete pv` để “reset” |
| Revert cấu hình lỗi ở nguồn quản lý | Patch live nhiều lần trong khi GitOps ghi lại |
| Kiểm tra node bằng console/hypervisor khi API không chắc chắn | Force delete Pod từ node partition |
| Phối hợp SRE/DBA/storage về quorum và fencing | Gỡ finalizer, ép detach volume khi node cũ còn khả năng ghi |

## 10. Thực hành an toàn: mô phỏng một rollout StatefulSet bị kẹt

**Điều kiện:** cluster lab (kind, minikube hoặc cluster được cấp), kubeconfig đúng, có StorageClass mặc định/provisioner **hỗ trợ cấp PVC**, quyền tạo namespace, StatefulSet, Service và PVC. Bài lab không cố ý làm mất kết nối node hay can thiệp vào CSI. Nếu cluster không có dynamic provisioning phù hợp, dừng phần tạo StatefulSet và nhờ quản trị viên chuẩn bị môi trường; đừng sửa StorageClass production.

### Bước 1 — Kiểm tra môi trường và tạo namespace riêng

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl get storageclass
kubectl auth can-i create namespaces
kubectl create namespace stateful-lab
kubectl auth can-i create statefulsets.apps -n stateful-lab
kubectl auth can-i create persistentvolumeclaims -n stateful-lab
~~~

Chỉ tiếp tục nếu context trỏ đúng cluster lab, quyền và storage đáp ứng. Nếu không có quyền tạo namespace, dùng namespace lab do quản trị viên cấp rồi sửa mọi đường dẫn `namespace` và lệnh; không dùng namespace đang có workload của người khác.

### Bước 2 — Viết manifest headless Service và StatefulSet

Lưu vào file `web.yaml` trên máy lab:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: web-hl
  namespace: stateful-lab
spec:
  clusterIP: None
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: web
  namespace: stateful-lab
spec:
  serviceName: web-hl
  replicas: 2
  podManagementPolicy: OrderedReady
  updateStrategy:
    type: RollingUpdate
    rollingUpdate:
      partition: 0
  minReadySeconds: 5
  revisionHistoryLimit: 5
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        resources:
          requests:
            storage: 1Gi
~~~

**Giải thích:** headless Service cung cấp danh tính mạng cho từng ordinal; hai Pod `web-0` và `web-1` sử dụng hai PVC `data-web-0` và `data-web-1`. Volume mount vào `/data` nên **không che mất trang mặc định của Nginx** tại `/usr/share/nginx/html`. Readiness HTTP `/` dùng cho bài lab; trong ứng dụng stateful thật nên thiết kế endpoint health phù hợp với leader/follower, dữ liệu và khả năng phục vụ.

Image tag trong bài chỉ để minh họa; production nên pin image digest/phiên bản được kiểm soát. PVC dùng StorageClass mặc định nếu cluster cung cấp; không giả định mọi cluster có provisioner.

### Bước 3 — Apply và quan sát trạng thái ban đầu

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
kubectl -n stateful-lab get statefulset web -o wide
kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab rollout status statefulset/web --timeout=180s
~~~

`kubectl diff` trả exit code 1 khi có khác biệt là điều bình thường. Nếu Pod chưa Ready, đọc Events/PVC trước khi mô phỏng lỗi tiếp theo. Nếu StorageClass không cấp được volume, sẽ thấy PVC Pending hoặc Pod chờ volume; không nên tự kết luận Nginx lỗi.

### Bước 4 — Ghi nhận danh tính và revision

~~~bash
kubectl -n stateful-lab get pods -l app=web --show-labels
kubectl -n stateful-lab get pod web-0 -o wide
kubectl -n stateful-lab get pod web-1 -o wide
kubectl -n stateful-lab get pvc
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab rollout history statefulset/web
~~~

Ghi lại `currentRevision` và `updateRevision`, tên node từng Pod và trạng thái PVC. Trong cluster lab mới với template ban đầu, hai revision thường khớp sau khi Pod ổn định. Tên revision là hash/chuỗi do controller quản lý, không cần dự đoán giá trị.

### Bước 5 — Cố ý tạo lỗi readiness ở Pod template mới

**Chỉ trên lab**, sửa đường dẫn readiness thành một URL Nginx mặc định không tồn tại:

~~~bash
kubectl -n stateful-lab patch statefulset web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/not-found-for-lab"}]'

kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab rollout status statefulset/web --timeout=40s
~~~

Vì StatefulSet đang RollingUpdate với `partition: 0` và thứ tự mặc định, Pod `web-1` thường được thay trước. Pod mới có thể `Running` nhưng `Ready=False` vì HTTP 404; `web-0` tiếp tục template cũ. Chờ 40 giây ở CLI chỉ là **client timeout**; không kết luận controller sẽ tự rollback.

Quan sát:

~~~bash
kubectl -n stateful-lab describe pod web-1
kubectl -n stateful-lab get pod web-1 --show-labels
kubectl -n stateful-lab get pod web-0 --show-labels
kubectl -n stateful-lab get events --sort-by=.lastTimestamp
kubectl -n stateful-lab get pvc
~~~

Xác nhận PVC vẫn Bound và không có node failure trước khi xử lý.

### Bước 6 — Sửa desired state rồi giải phóng Pod bị kẹt

Trả Pod template về readiness path đúng:

~~~bash
kubectl -n stateful-lab patch statefulset web --type=json \
  -p='[{"op":"replace","path":"/spec/template/spec/containers/0/readinessProbe/httpGet/path","value":"/"}]'

kubectl -n stateful-lab get statefulset web -o yaml
kubectl -n stateful-lab get pod web-1 -o wide
~~~

**Kiểm tra:** nếu `web-1` vẫn mang template lỗi và chưa Ready, controller có thể không tự thay nó vì đang chờ trạng thái Ready trước khi tiến bước. Trong cluster lab này, khi **node chứa Pod đang khỏe, không có workload dữ liệu thật và cấu hình đã sửa**, bạn có thể xóa Pod lỗi theo cách thông thường:

~~~bash
kubectl -n stateful-lab delete pod web-1 --wait=true
kubectl -n stateful-lab get pods -l app=web -o wide
kubectl -n stateful-lab rollout status statefulset/web --timeout=180s
kubectl -n stateful-lab get pvc
~~~

Kubelet có cơ hội chấm dứt container graceful; controller tạo lại ordinal `web-1` từ template đang mong muốn. PVC `data-web-1` **thường vẫn được giữ lại**. Nếu Pod mới chưa Ready, đọc Events/log thay vì lặp lại delete.

**Không thực hiện xóa Pod này khi `web-1` nằm trên node unreachable hoặc chưa được fencing**; bài lab chỉ diễn tập lỗi readiness trên node khỏe.

### Bước 7 — Dọn dẹp cẩn trọng với PVC

Dừng lệnh `--watch` nếu có. Kiểm tra namespace/đối tượng trước khi dọn:

~~~bash
kubectl config current-context
kubectl -n stateful-lab get statefulsets,pods,services,pvc
~~~

Chỉ nếu namespace `stateful-lab` do bạn tạo riêng cho bài lab, **không chứa bất kỳ dữ liệu hoặc workload nào cần giữ**:

~~~bash
kubectl delete namespace stateful-lab
~~~

Xóa namespace có thể xóa cả PVC bên trong và khiến PV/dữ liệu được xử lý theo reclaim policy. **Không chạy trên production hoặc namespace có dữ liệu thật.** Nếu muốn giữ volume của lab để thử khôi phục, không xóa namespace cho tới khi đã có kế hoạch bảo toàn PVC/PV.

## 11. An toàn vận hành cho database và cluster nhiều node

Khi xử lý StatefulSet thật, còn phải xét:

### 11.1. Quorum và thứ tự failover

Một hệ thống phân tán có thể cần đa số thành viên đồng ý trước khi nhận ghi. Xóa Pod leader hoặc restart nhiều ordinal cùng lúc có thể làm mất quorum. **StatefulSet không hiểu logic đồng thuận của ứng dụng**; nó chỉ quản lý lifecycle theo template và ordinal.

- Đọc tài liệu/operator của database trước khi thay Pod.
- Xác định leader, replica lag, replication health và quorum.
- Thay **một thành viên tại một thời điểm** nếu runbook yêu cầu.
- Không ép hai thành viên cùng phục vụ với một danh tính khi chưa chắc node cũ đã tắt.

### 11.2. PDB và thao tác bảo trì node

PodDisruptionBudget có thể hạn chế một số **voluntary eviction** qua Eviction API, ví dụ khi `kubectl drain`. PDB **không phải cơ chế bảo đảm rollout StatefulSet luôn an toàn**, và không thay được kiểm tra quorum ứng dụng. Trước khi drain node chứa database, kiểm tra replication, PDB, PVC topology, số thành viên còn khỏe và khả năng reschedule.

### 11.3. Chọn thời điểm và nguồn quản lý cập nhật

Nếu GitOps/Helm/operator đang quản lý StatefulSet, sửa đúng **nguồn cấu hình** rồi cho hệ thống đồng bộ. Patch trực tiếp có thể bị áp lại và tạo vòng lặp revision mới. Không scale, đổi partition, thay `updateStrategy` hay sửa Pod template trong lúc sự cố nếu chưa xác định tác nhân nào đang quản lý field.

### 11.4. Backups và khôi phục dữ liệu

`rollout undo` hoặc sửa Pod template chỉ thay **mã chạy và cấu hình Pod**, không hoàn nguyên dữ liệu database. Snapshot storage cũng không luôn bảo đảm tính nhất quán ứng dụng nếu không quiesce/flush phù hợp. Với hệ thống quan trọng, cần backup đã được kiểm tra khả năng restore và quy trình phân tích dữ liệu trước khi thay thế node/volume.

### 11.5. Quan sát sau khi Pod Ready

Kết thúc recovery nên kiểm tra nhiều lớp:

| Lớp | Tín hiệu cần xác minh |
|---|---|
| Kubernetes API | StatefulSet desired/ready/updated replicas, revision, Pod conditions và Events. |
| Scheduling/node | Pod trên node phù hợp, kubelet Ready, không còn lỗi node/volume. |
| Storage | PVC Bound, mount ổn định, CSI không còn lỗi, dữ liệu đúng ordinal. |
| Ứng dụng | Process hoạt động, leader/quorum đúng, replication theo kịp, dữ liệu nhất quán. |
| Networking/Service | Headless DNS/EndpointSlice phù hợp, client kết nối được qua đường đi thực tế. |
| Vận hành | Error rate, latency, backup/restore posture, alert và log sau sự cố ổn định. |

Một Pod `Running` và `Ready=True` chỉ là **điều kiện cần**, không đủ để công bố database đã phục hồi hoàn toàn.

## 12. Những nhầm lẫn cần tránh

| Nhầm lẫn | Cách hiểu đúng |
|---|---|
| “StatefulSet giống Deployment, xóa bất kỳ Pod nào cũng được.” | Ordinal và PVC gắn với danh tính; cần xem thứ tự, quorum và tình trạng node. |
| “Pod `web-1` thay thế có IP/UID giống Pod cũ.” | Tên/ordinal ổn định; IP và UID có thể đổi. |
| “`podManagementPolicy: Parallel` làm RollingUpdate song song.” | Chính sách này chủ yếu ảnh hưởng thứ tự khi scale, không bỏ qua quy tắc rolling update. |
| “Partition > 0 nghĩa là controller lỗi khi Pod nhỏ hơn không cập nhật.” | Đó có thể là canary/rollout từng phần theo thiết kế. |
| “Revert template là Pod NotReady tự được sửa.” | Với OrderedReady, có thể phải xóa Pod lỗi sau khi desired state đã revert. |
| “Xóa PVC giúp Pod thoát Pending an toàn.” | Có thể làm mất dữ liệu; cần xác định lỗi storage và retention trước. |
| “Node NotReady tức là tiến trình chắc chắn đã chết.” | Node có thể còn chạy và ghi dữ liệu nhưng bị partition. |
| “Force delete Pod chỉ là cách delete nhanh hơn.” | Force delete không xác nhận tiến trình thực sự đã dừng; có nguy cơ split-brain. |
| “RWO bảo đảm đúng một writer ứng dụng.” | RWO giới hạn mount theo node; không phải cơ chế consensus/fencing ứng dụng. |
| “StatefulSet tự đồng bộ dữ liệu giữa PVC.” | Dữ liệu/replication thuộc ứng dụng và storage, không phải công việc của StatefulSet. |
| “PVC sẽ tự mất mỗi lần Pod bị xóa.” | Thông thường PVC được giữ qua việc Pod được tạo lại; phải kiểm tra retention policy. |
| “Pod Ready là database đã an toàn.” | Cần kiểm tra tính nhất quán dữ liệu, leader/quorum, replication và client hoạt động. |

## 13. Câu hỏi tự kiểm tra

1. StatefulSet có `web-0`, `web-1`, `web-2` và RollingUpdate mặc định. Pod nào thường được cập nhật trước và tại sao `web-2` NotReady có thể chặn hai Pod còn lại?
2. Khi `spec.updateStrategy.rollingUpdate.partition: 2` và replicas bằng 3, những ordinal nào nằm trong phạm vi cập nhật?
3. Sự khác nhau giữa `podManagementPolicy: Parallel` và `updateStrategy: OnDelete` là gì?
4. Vì sao `currentRevision` và `updateRevision` có thể khác nhau khi rollout? Chúng bằng nhau có đủ xác minh ứng dụng khỏe không?
5. Pod cập nhật mới NotReady; bạn đã revert Pod template về bản khỏe nhưng Pod vẫn chưa được thay. Vì sao có thể xảy ra và bước nào phù hợp **nếu node vẫn khỏe**?
6. Vì sao quy trình xóa Pod graceful sau rollback trên node khỏe **không thể** sao chép nguyên xi cho Pod ở node mất liên lạc?
7. Trong sự cố node `NotReady`, các bằng chứng nào giúp xác minh node cũ đã dừng hoặc được fencing trước failover?
8. Volume `ReadWriteOnce` và `ReadWriteOncePod` khác nhau ở điểm nào? Vì sao không thể chỉ dựa vào access mode để đảm bảo không có split-brain?
9. Nếu PVC `data-web-1` vẫn Bound nhưng Pod mới báo `Multi-Attach`, bạn nên kiểm tra những đối tượng và thành phần nào trước khi hành động?
10. Tại sao xóa namespace lab có PVC có thể tác động tới dữ liệu, ngay cả khi xóa Pod riêng lẻ trước đó không xóa PVC?
11. `kubectl rollout status --timeout=40s` thất bại có nghĩa StatefulSet sẽ tự rollback sau 40 giây không?
12. Với database ba node cần quorum hai, những rủi ro gì xuất hiện nếu bạn restart hoặc xóa cưỡng bức hai Pod cùng lúc?

**Ghi nhớ:** một Pod StatefulSet bị kẹt có thể do **Pod template, thứ tự rollout, scheduling, storage hoặc node không còn xác thực được trạng thái**. Khi cập nhật lỗi trên node khỏe, hãy sửa desired state trước rồi mới thay thế đúng Pod bị chặn. Khi node mất liên lạc, **an toàn dữ liệu và fencing phải đi trước force delete hoặc attach volume ở nơi khác**. Chỉ kết luận phục hồi khi Kubernetes, storage và ứng dụng cùng trở lại trạng thái nhất quán, có thể giám sát.
