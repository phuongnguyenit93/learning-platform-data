# PVC Pending, volume không attach hoặc không mount được

Một Pod có thể không khởi động dù image, command và cấu hình ứng dụng đều hợp lệ. Nguyên nhân đôi khi nằm ở **PersistentVolumeClaim (PVC) chưa được cấp phát**, **volume đã bind nhưng không attach được vào Node**, hoặc **volume attach thành công nhưng kubelet không mount được vào container**. Ba lỗi này có thể cùng xuất hiện dưới trạng thái Pod `Pending` hoặc `ContainerCreating`, nhưng thuộc các giai đoạn khác nhau của đường đi lưu trữ.

Bài học thuộc chương **Chẩn đoán hạ tầng** trong module Kubernetes. Mục tiêu là đọc trạng thái mong muốn và trạng thái thực tế của Pod, PVC, PersistentVolume (PV), StorageClass, Node và CSI driver; khoanh vùng lỗi provisioning, binding, scheduling, attach, mount; phân biệt lỗi API/controller với lỗi backend storage hoặc kubelet; rồi chọn hành động vận hành **an toàn cho dữ liệu**. Trong các ví dụ, `app` là namespace giả định, `data-reports-0` là PVC, `reports-0` là Pod, `worker-2` là Node. Phải thay bằng tài nguyên thật khi thực hành.

## 1. Mô hình tư duy: một volume đi qua nhiều lớp

Đối với Pod sử dụng persistent storage, hành trình thông dụng là:

```mermaid
flowchart LR
    A["Pod tham chiếu PVC"] --> B["PVC: yêu cầu dung lượng, access mode, StorageClass"]
    B --> C{"Binding / Provisioning"}
    C -->|Thành công| D["PV Bound: đại diện volume đã cấp phát"]
    C -->|Lỗi| E["PVC Pending; kiểm tra SC, provisioner, topology"]
    D --> F["Scheduler chọn Node khả thi"]
    F --> G{"Attach nếu driver yêu cầu"}
    G -->|Lỗi| H["FailedAttachVolume; kiểm tra Node, VolumeAttachment, backend"]
    G -->|Thành công hoặc không cần attach| I["Kubelet/CSI stage, publish và mount"]
    I -->|Lỗi| J["FailedMount; kiểm tra CSI Node, filesystem, quyền và mount options"]
    I -->|Thành công| K["Container có thể khởi động và dùng volume"]
```

Trong triển khai thực tế, thứ tự **binding và scheduling phụ thuộc `volumeBindingMode`**. Với `Immediate`, hệ thống cố provision/bind PVC sớm. Với `WaitForFirstConsumer`, hệ thống chờ Pod tiêu thụ PVC để scheduler cân nhắc topology trước khi volume được chọn hoặc provision. Một số driver không yêu cầu bước *controller attach*, nên không có VolumeAttachment tương ứng; không vì thiếu object đó mà kết luận volume lỗi.

### 1.1. Các tài nguyên và thành phần phải phân biệt

| Thành phần | Vai trò | Cách quan sát |
| --- | --- | --- |
| **Pod** | Khai báo volume cần dùng qua `spec.volumes[].persistentVolumeClaim.claimName` và mount vào container | `kubectl describe pod`, `kubectl get pod -o yaml` |
| **PVC** | Yêu cầu storage, access mode, volume mode và lớp lưu trữ trong **namespace** | `kubectl get/describe pvc -n app` |
| **PV** | Tài nguyên cấp cụm đại diện volume; có `claimRef`, `capacity`, `accessModes`, `nodeAffinity` tùy loại | `kubectl get/describe pv` |
| **StorageClass (SC)** | Cấu hình provisioner/CSI driver, tham số backend, reclaim policy, binding mode | `kubectl get/describe storageclass` |
| **CSI controller / external-provisioner / external-attacher** | Tạo volume và điều phối attach/detach tùy driver | Event PVC/PV, controller log nếu được cấp quyền |
| **VolumeAttachment** | Theo dõi yêu cầu attach PV vào Node với các driver CSI yêu cầu attach | `kubectl get/describe volumeattachments` |
| **CSI node plugin / kubelet** | Stage/publish volume, mount vào Pod và dọn khi Pod kết thúc | Event của Pod, log kubelet/CSI node nếu có quyền |
| **Backend storage** | Volume, vùng lưu trữ, quota, quyền IAM/identity, attach API, tình trạng thực tế | Dashboard/metric/log nền tảng storage |

**PVC `Bound` chỉ chứng minh yêu cầu đã gắn với một PV.** Nó không bảo đảm backend healthy, volume đã attach tới đúng Node, filesystem đọc được hoặc ứng dụng có quyền ghi vào thư mục mount. Tương tự, Pod `ContainerCreating` có thể bị chặn ở image pull, network sandbox hoặc mount; cần đọc Event để xác định đúng nguyên nhân.

### 1.2. Phân biệt triệu chứng ngay từ đầu

| Triệu chứng | Vùng cần kiểm tra trước | Điều chưa thể kết luận |
| --- | --- | --- |
| PVC `Pending`, PV chưa liên kết | StorageClass, PVC Event, provisioner, PV matching, binding mode | Chưa thể nói lỗi kubelet mount |
| PVC `Bound`, Pod `Pending`, `FailedScheduling` | Node, topology/zone, PV node affinity, taint, tài nguyên Node | Chưa chắc có lỗi attach |
| PVC `Bound`, Pod `ContainerCreating`, `FailedAttachVolume` | VolumeAttachment, CSI controller, Node/backend, multi-attach | Không có nghĩa PVC cần tạo lại |
| PVC `Bound`, Pod `ContainerCreating`, `FailedMount` | CSI node, kubelet, filesystem, mount options, Secret/permission | Không mặc nhiên là lỗi provisioning |
| Pod chạy nhưng ứng dụng báo `Permission denied` | UID/GID, `fsGroup`, file permissions, SELinux, backend policy | Mount có thể đã thành công |
| Pod cũ `Terminating`, Pod mới bị `Multi-Attach` | Node cũ, lease/fencing, attach/detach, StatefulSet/PVC | Force delete Pod cũ chưa chắc an toàn |

## 2. Quy trình thu thập bằng chứng ban đầu

Trước khi sửa StorageClass, PV, PVC hoặc Pod, xác minh đang ở **đúng cluster và namespace**. Nếu truy cập môi trường production, ghi Pod/PVC/PV UID và mốc thời gian; lỗi xảy ra trong rollout có thể liên quan hai Pod cùng lúc.

```bash
kubectl config current-context
kubectl -n app get pods -o wide
kubectl -n app get pvc -o wide
kubectl get storageclass
kubectl -n app get events --sort-by=.metadata.creationTimestamp
```

Tiếp theo, đi theo tham chiếu **Pod → PVC → PV → Node**:

```bash
# Pod sử dụng volume nào? Container mount volume ở đâu?
kubectl -n app get pod reports-0 -o yaml
kubectl -n app describe pod reports-0

# Yêu cầu storage đã được chấp nhận/bind chưa?
kubectl -n app get pvc data-reports-0 -o yaml
kubectl -n app describe pvc data-reports-0

# Nếu PVC Bound: tên PV nằm ở spec.volumeName.
kubectl -n app get pvc data-reports-0 -o jsonpath='{.spec.volumeName}{"\n"}'

# Nếu biết tên PV, thay <pv-name> bằng tên thực.
kubectl describe pv <pv-name>
kubectl get pv <pv-name> -o yaml
```

Với một Pod có nhiều PVC, không suy luận chỉ từ PVC đầu tiên. Lệnh sau cho biết các volume tham chiếu PVC; volume khác như ConfigMap, Secret hoặc `emptyDir` sẽ để trống ở cột claim:

```bash
kubectl -n app get pod reports-0 -o jsonpath='{range .spec.volumes[*]}{.name}{"\t"}{.persistentVolumeClaim.claimName}{"\n"}{end}'
```

**Kết hợp Event ở cả Pod và PVC**: provisioning/binding thường phản ánh qua Event trên PVC; scheduling, attach và mount thường được thấy qua Event của Pod. Event được lưu trong thời gian giới hạn, có thể gộp các lần lặp; không có Event không chứng minh hoàn toàn không có lỗi. Đọc `reason` **cùng message nguyên văn**, thời điểm và object liên quan.

Khi không có quyền xem tài nguyên cấp cụm như PV, StorageClass, VolumeAttachment hoặc Node, dùng `kubectl auth can-i` để ghi rõ giới hạn rồi chuyển thông tin cho quản trị viên:

```bash
kubectl auth can-i get pvc -n app
kubectl auth can-i list persistentvolumes
kubectl auth can-i list storageclasses.storage.k8s.io
kubectl auth can-i list volumeattachments.storage.k8s.io
kubectl auth can-i get nodes
```

Lệnh `auth can-i` kiểm tra quyền đối với Kubernetes API, không xác nhận quyền truy cập backend storage hoặc cloud console.

## 3. PVC Pending: xác định binding đang chờ hay provisioning thất bại

### 3.1. Kiểm tra PVC trước, không đoán theo Pod

```bash
kubectl -n app get pvc data-reports-0 -o yaml
kubectl -n app describe pvc data-reports-0
kubectl get storageclass -o wide
```

Một PVC minh họa:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: data-reports-0
  namespace: app
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-block
  resources:
    requests:
      storage: 20Gi
  volumeMode: Filesystem
```

PVC yêu cầu `20Gi` với `ReadWriteOnce` và class `fast-block`. Nếu chưa có PV phù hợp hoặc provisioner chưa tạo volume, PVC có thể ở `Pending`. Đọc các trường:

- `spec.storageClassName`: storage class được yêu cầu (hoặc việc không yêu cầu class);
- `spec.resources.requests.storage`: dung lượng yêu cầu;
- `spec.accessModes`: quyền truy cập mà PV/driver cần đáp ứng;
- `spec.volumeMode`: `Filesystem` hay `Block`;
- `spec.selector`, `spec.volumeName`: ràng buộc/chỉ định PV thủ công nếu có;
- `status.phase`, `status.capacity`, `status.accessModes`: kết quả binding sau khi controller xử lý;
- Event `Provisioning`, `ProvisioningFailed`, `WaitForFirstConsumer`, `FailedBinding` hoặc message tương đương.

Không sửa trực tiếp PVC ngay khi thấy `Pending`: cần xem liệu trạng thái đó là **chờ theo thiết kế** hay **lỗi thực sự**.

### 3.2. Phân biệt `Immediate` và `WaitForFirstConsumer`

```bash
kubectl get storageclass fast-block -o yaml
kubectl -n app describe pvc data-reports-0
kubectl -n app get pods -o wide
```

Các StorageClass có thuộc tính `volumeBindingMode`:

| Chế độ | Ý nghĩa | Hệ quả khi điều tra |
| --- | --- | --- |
| `Immediate` | Binding hoặc provisioning được thử ngay khi PVC tạo ra | PVC Pending lâu thường cần kiểm tra PV matching/provisioner/quota/backend |
| `WaitForFirstConsumer` | Hoãn binding/provisioning cho đến khi có Pod tiêu thụ để tính topology | PVC Pending khi chưa có Pod phù hợp có thể **hoàn toàn bình thường** |

Ví dụ `StorageClass`:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: zonal-block
provisioner: csi.example.com
volumeBindingMode: WaitForFirstConsumer
reclaimPolicy: Delete
allowVolumeExpansion: true
parameters:
  type: ssd
```

`csi.example.com` chỉ là tên CSI driver minh họa, không phải driver triển khai được nếu không có thành phần tương ứng.

Với `WaitForFirstConsumer`, hãy kiểm tra một **Pod tiêu thụ PVC** có tồn tại hay không, Pod có bị `FailedScheduling` vì resource/taint/node affinity không, và driver có hỗ trợ topology phù hợp không. Khi Pod bị đặt `spec.nodeName` trực tiếp, scheduler có thể bị bỏ qua và PVC với `WaitForFirstConsumer` không được provision đúng quy trình; thường dùng `nodeSelector` hoặc node affinity thay vì ép `nodeName` trong trường hợp này.

**Kết luận đúng:** chỉ riêng `PVC Pending` chưa đủ để chẩn đoán lỗi nếu class đang chờ first consumer; cần biết trạng thái Pod và scheduler.

### 3.3. StorageClass không tồn tại, không mặc định hoặc cấu hình sai

Quan sát:

```bash
kubectl get storageclass
kubectl get storageclass fast-block -o yaml
kubectl -n app describe pvc data-reports-0
```

Các khả năng thường gặp:

1. PVC khai báo `storageClassName: fast-block` nhưng cụm **không có StorageClass tên đó**.
2. StorageClass có `provisioner` không trùng tên driver đang vận hành, hoặc CSI provisioner chưa khỏe.
3. Cluster không có **default StorageClass** trong khi PVC không chỉ định class và không có PV phù hợp. Cần xem hành vi gán default class theo phiên bản/cấu hình cụm.
4. PVC khai báo `storageClassName: ""`: yêu cầu **không dùng class**, khác với field bị bỏ trống. Không mong chờ dynamic provisioning theo default StorageClass từ PVC này.
5. `StorageClass.parameters` hoặc topology không được driver hỗ trợ; controller báo lỗi provisioning.

Ví dụ Event (minh họa):

```text
Warning  ProvisioningFailed  persistentvolumeclaim/data-reports-0
failed to provision volume with StorageClass "fast-block":
rpc error: code = PermissionDenied desc = create volume denied
```

Đây là lỗi khi CSI controller gọi backend, không thể giải quyết chỉ bằng restart ứng dụng trong Pod. Kiểm tra driver, quyền service account/cloud identity và chính sách backend qua đội vận hành hạ tầng.

**Không thay đổi `storageClassName` trên PVC `Bound` như một thao tác “đổi đĩa” đơn giản.** Các thuộc tính PVC/PV thường có giới hạn bất biến; cần thiết kế migration/snapshot/restore hoặc quy trình thay thế volume theo ứng dụng.

### 3.4. Static PV không tương thích PVC

Nếu cụm sử dụng PV cấp phát sẵn, PVC chỉ bind được với PV tương thích và đủ điều kiện. Kiểm tra:

```bash
kubectl get pv
kubectl get pv <pv-name> -o yaml
kubectl -n app get pvc data-reports-0 -o yaml
```

Các yếu tố matching quan trọng:

| Yếu tố | PVC | PV | Tình huống gây Pending |
| --- | --- | --- | --- |
| StorageClass | `storageClassName` | `storageClassName` | Class không khớp |
| Capacity | `requests.storage` | `capacity.storage` | PV nhỏ hơn yêu cầu |
| Access mode | `accessModes` | `accessModes` | PV không đáp ứng access modes PVC yêu cầu |
| Volume mode | `volumeMode` | `volumeMode` | `Block` và `Filesystem` không tương thích |
| Selector | `selector.matchLabels`/`matchExpressions` | `metadata.labels` | Không có PV thỏa selector |
| Claim binding | `volumeName` nếu có | `claimRef`, `status.phase` | PV đã bound/giữ cho claim khác hoặc ở `Released` |
| Topology | Pod + scheduler | `nodeAffinity` | Có thể bind được nhưng không có Node tương thích để chạy Pod |

PV ở `Released` **không mặc nhiên là `Available` để PVC mới sử dụng**: dữ liệu cũ và `claimRef` cần xử lý theo chính sách reclaim và quy trình phục hồi có thẩm quyền. Không xóa `claimRef` hoặc PV để ép bind mà chưa đánh giá dữ liệu.

PVC có `selector` thường được dùng để chọn PV tĩnh; việc chỉ định selector không bảo đảm dynamic provisioning tự tạo volume khớp selector. Đọc Event/provisioner behavior và thiết kế lại binding khi cần.

### 3.5. Quota, dung lượng backend, snapshot và tham số provisioning

Lỗi provisioning có thể do:

- **Quota namespace:** ResourceQuota giới hạn tổng `requests.storage`, số PVC hoặc storage class cụ thể.
- **Quota cloud/backend:** hết số lượng volume, dung lượng, IOPS hoặc API rate limit.
- **Vùng đặt volume:** zone/region không có capacity hay không tương thích Node đã chọn.
- **Driver/sidecar:** controller CSI hoặc external-provisioner không hoạt động, lỗi credential, timeout, webhook hoặc network.
- **Nguồn dữ liệu:** PVC tạo từ snapshot/clone nhưng snapshot nguồn chưa Ready, không tồn tại, sai driver hoặc thiếu quyền.

Các lệnh đọc liên quan:

```bash
kubectl -n app get resourcequota
kubectl -n app describe resourcequota
kubectl -n app get pvc data-reports-0 -o yaml
kubectl get csidrivers
```

`ResourceQuota` chỉ giải thích phần quota của Kubernetes; backend storage có thể áp hạn mức riêng. Khi thiếu quyền hoặc không có log CSI controller, cung cấp message `ProvisioningFailed`, StorageClass, namespace, PVC UID, thời gian và driver cho đội hạ tầng để kiểm tra.

## 4. PVC đã Bound nhưng volume không attach được

Sau binding, Pod cần được scheduler đặt lên Node phù hợp. Với nhiều block-volume CSI driver, control plane thực hiện thao tác attach (tương ứng `ControllerPublishVolume`) trước khi Node mount volume. Lỗi attach thường phản ánh trong Event của Pod:

```text
Warning  FailedAttachVolume  pod/reports-0
Multi-Attach error for volume "pvc-...":
Volume is already used by pod(s) ...
```

hoặc:

```text
Warning  FailedAttachVolume  pod/reports-0
AttachVolume.Attach failed for volume "pvc-...":
rpc error: code = DeadlineExceeded desc = attach operation timed out
```

### 4.1. Kiểm tra quan hệ PV, Pod và Node

```bash
kubectl -n app get pod reports-0 -o wide
kubectl -n app describe pod reports-0
kubectl -n app get pvc data-reports-0 -o wide
kubectl -n app get pvc data-reports-0 -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl describe pv <pv-name>
kubectl get nodes -o wide
```

Xác minh `spec.nodeName` của Pod, `nodeAffinity` của PV (nếu có), topology zone/region của backend và Node đang Ready hay không. PV thuộc zone A thường không thể attach một block volume zonal vào Node zone B. Scheduler thường cố xét các ràng buộc PV, nhưng sự cố topology, ràng buộc thủ công hoặc trạng thái hạ tầng thay đổi vẫn có thể gây lỗi.

### 4.2. Quan sát VolumeAttachment khi CSI driver dùng attach

```bash
kubectl get volumeattachments.storage.k8s.io
kubectl describe volumeattachment <volumeattachment-name>
kubectl get volumeattachment <volumeattachment-name> -o yaml
kubectl get csidrivers -o yaml
```

Với VolumeAttachment liên quan tới PV đang dùng, xem:

- `spec.source.persistentVolumeName`: đúng PV?
- `spec.nodeName`: attach tới đúng Node mới?
- `spec.attacher`: đúng driver?
- `status.attached`: `true` hay `false`?
- `status.attachError.message` / `status.detachError.message`: controller trả lỗi gì?
- `metadata.deletionTimestamp` hoặc finalizer: đang xử lý detach hay đã mắc kẹt?

**Không phải mọi driver đều tạo VolumeAttachment.** Với driver có `CSIDriver.spec.attachRequired: false`, hoặc loại volume không đi qua controller attach, bước attach có thể bỏ qua; khi đó chẩn đoán dựa vào Event mount, CSI node, kubelet và backend. Việc không thấy VolumeAttachment không đủ chứng minh controller bị thiếu.

### 4.3. `Multi-Attach` và truy vết Pod cũ

`ReadWriteOnce` (RWO) là access mode **đọc/ghi trên một Node** trong các điều kiện storage hỗ trợ, **không phải cam kết chỉ một Pod sử dụng PVC**. Nhiều Pod trên cùng một Node có thể dùng cùng PVC RWO nếu driver/ứng dụng cho phép; nhiều block-volume backend thường không cho attach cùng volume vào hai Node đồng thời.

Nếu Pod cũ của StatefulSet `reports-0` đã bị xóa khỏi API nhưng Node cũ mất kết nối, volume có thể vẫn đang attached và process cũ có thể đang chạy. Force delete Pod cũ **không tự xác nhận** detach hoặc dừng writer.

Trình tự an toàn:

1. Xác định PV, backend volume ID, Node đang attached và Node Pod mới cần chạy.
2. Kiểm tra Pod cũ có `Terminating`, Node cũ có `NotReady/Unknown` và tiến trình có thể còn sống không.
3. Với database hoặc workload stateful, xác minh fencing, lease/quorum và tình trạng writer cũ theo runbook.
4. Chỉ sau khi bảo đảm an toàn mới xét detach/recovery bằng phương thức do storage provider và đội hạ tầng hỗ trợ.
5. Theo dõi Event mới, VolumeAttachment và trạng thái Pod mới sau khắc phục.

**Không xóa VolumeAttachment hoặc force detach volume thủ công như phương án đầu tiên.** API object và trạng thái storage thực tế có thể lệch nhau; xóa bừa có nguy cơ kích hoạt detach sai Node hoặc tạo hai writer cùng dữ liệu.

### 4.4. Quyền, quota và controller CSI

Nếu Event trả `Unauthorized`, `PermissionDenied`, `DeadlineExceeded` hoặc lỗi API backend:

- Kiểm tra CSI controller deployment, external-attacher và log tương ứng nếu được phân quyền.
- Kiểm tra cloud identity/IAM, quyền attach và giới hạn số volume có thể gắn vào instance/Node.
- Kiểm tra tình trạng backend, quota, API throttling, khả năng mạng và giới hạn attach của Node.
- Đối chiếu Node ID được CSI đăng ký với instance thực, nhất là sau khi Node bị thay thế hoặc re-create.

Đầu ra `kubectl describe pod` thường đủ để xác định chủ đề cần chuyển tuyến, nhưng không đủ để kết luận root cause trong cloud API nếu không có log phía driver/backend.

## 5. Volume attach xong nhưng không mount được

Mount là việc kubelet/CSI node chuẩn bị thiết bị hoặc filesystem và trình bày volume tại đường dẫn mà container sử dụng. Với CSI, thường có các bước `NodeStageVolume` (nếu driver hỗ trợ) và `NodePublishVolume`, tương ứng với việc stage/mount/bind-mount theo driver. Một số driver network filesystem không có bước attach nhưng vẫn có thể lỗi mount.

Ví dụ Event:

```text
Warning  FailedMount  pod/reports-0
MountVolume.SetUp failed for volume "data":
mount failed: exit status 32
```

hoặc:

```text
Warning  FailedMount  pod/reports-0
Unable to attach or mount volumes: unmounted volumes=[data]
```

Thông điệp “Unable to attach or mount” có thể là tổng hợp: **phải đọc Event và log chi tiết trước đó** để biết thực chất lỗi attach hay mount.

### 5.1. Kiểm tra kubelet và CSI node

```bash
kubectl -n app describe pod reports-0
kubectl -n app get pod reports-0 -o yaml
kubectl get nodes -o wide
kubectl describe node worker-2
kubectl get csinodes
kubectl get csinode worker-2 -o yaml
```

`CSINode` có thể chỉ ra driver đã được đăng ký với Node và topology, nhưng sự hiện diện của driver trong object **không tự chứng minh** node plugin khỏe hoặc mount thành công. Theo quyền truy cập của đội hạ tầng, cần kiểm tra CSI node DaemonSet/Pod, log của driver và kubelet trên đúng Node, theo thời gian của Event lỗi. Đường dẫn mount thực tế bên trong kubelet và cách cleanup phụ thuộc driver và hệ điều hành; không tự thao tác trực tiếp thư mục kubelet trên production.

Nguyên nhân thường gặp gồm plugin chưa chạy trên Node, driver chưa đăng ký, lỗi giao tiếp với backend, device path không xuất hiện, filesystem sai loại, mount option không hỗ trợ, network filesystem DNS/kết nối bị lỗi hoặc credential mount thiếu/hết hạn.

### 5.2. Filesystem, `volumeMode` và `mountOptions`

Với `volumeMode: Filesystem`, container trông đợi một thư mục được mount. Với `volumeMode: Block`, container cần cấu hình `volumeDevices` và đường dẫn thiết bị tương ứng; cách ứng dụng sử dụng khác hẳn một thư mục filesystem.

Xem:

```bash
kubectl -n app get pvc data-reports-0 -o yaml
kubectl get pv <pv-name> -o yaml
kubectl get storageclass fast-block -o yaml
kubectl -n app get pod reports-0 -o yaml
```

Kiểm tra sự phù hợp giữa:

- `volumeMode` PVC/PV và cách Pod dùng `volumeMounts` hoặc `volumeDevices`.
- Filesystem type hỗ trợ bởi driver/Node (ví dụ `ext4`, `xfs` nếu backend cho phép).
- `mountOptions` đặt ở StorageClass/PV, đúng cú pháp và driver hỗ trợ.
- Volume mới hay volume chứa dữ liệu cũ; bước format tự động có thể nguy hiểm nếu nhầm volume.

Nếu Event nhắc `wrong fs type`, `bad superblock` hoặc lỗi filesystem, không chạy `mkfs`, `fsck` sửa chữa hay format lại thiết bị khi chưa có snapshot/backup, xác minh volume ID và hướng dẫn của nhóm storage. Các thao tác có thể gây mất dữ liệu, đặc biệt nếu thiết bị còn được Node khác dùng.

### 5.3. Quyền truy cập sau khi mount thành công

Một tình huống hay gặp: Pod đã `Running`, nhưng ứng dụng báo:

```text
open /var/lib/reports/checkpoint: permission denied
```

Trường hợp này có thể là **ứng dụng không được phép ghi sau mount**, không phải `FailedMount`. Điều tra:

- `securityContext.runAsUser`, `runAsGroup`, `fsGroup` và chính sách driver hỗ trợ;
- ownership và mode của thư mục trong volume;
- filesystem/network share thực tế, root-squash hoặc ACL;
- SELinux/AppArmor/chính sách bảo mật Node khi liên quan;
- `readOnly: true` trên `volumeMounts` hoặc `persistentVolumeClaim.readOnly` trong Pod.

`fsGroup` có thể giúp cấp quyền nhóm trên một số filesystem và CSI driver; hành vi thay đổi ownership và việc hỗ trợ phụ thuộc driver và cách mount. Không mặc định rằng thêm `fsGroup` sẽ sửa mọi lỗi permission. Tránh `chmod 777` hoặc chạy container root như sửa lỗi nhanh trên production.

### 5.4. Secret, credential hoặc network volume

Đối với CSI driver cần Secret cho provisioning, controller publish, node stage hoặc node publish, thông điệp lỗi có thể phản ánh Secret không tồn tại, sai namespace, sai key hoặc credential không hợp lệ. Network filesystem (NFS/SMB và giải pháp tương tự) cũng có thể lỗi DNS, firewall, export policy và server unreachable.

Xác minh **tên và tham chiếu Secret** trong StorageClass, PV/CSI config và driver logs nếu có quyền, thay vì in giá trị Secret. Khi cần kiểm tra mạng, ưu tiên công cụ quan sát được duyệt và Node/CSI node plugin thực sự phát sinh lỗi; Pod ứng dụng chưa khởi động không nhất thiết kiểm tra mạng được từ bên trong nó.

## 6. Scheduling và topology: storage có thể chặn Pod trước attach

Một Pod dùng PVC Bound có thể bị scheduler từ chối do volume topology, hoặc PVC `WaitForFirstConsumer` Pending lâu vì không có Node phù hợp. Ví dụ Event:

```text
Warning  FailedScheduling  pod/reports-0
0/3 nodes are available: 3 node(s) had volume node affinity conflict.
```

hoặc:

```text
Warning  FailedScheduling  pod/reports-0
0/3 nodes are available: 3 Insufficient cpu.
```

Trường hợp thứ hai **không phải bằng chứng storage hỏng**: scheduler không tìm được Node đủ CPU; với `WaitForFirstConsumer`, PVC có thể tiếp tục Pending vì chưa có first consumer được scheduling.

### 6.1. Đối chiếu Node, PV và Pod

```bash
kubectl -n app describe pod reports-0
kubectl -n app get pod reports-0 -o yaml
kubectl get pv <pv-name> -o yaml
kubectl get nodes --show-labels
kubectl get nodes -o wide
```

Đọc `spec.affinity`, `nodeSelector`, `tolerations`, resource requests và `spec.nodeName` của Pod; `spec.nodeAffinity` của PV; topology labels trên Node và StorageClass `allowedTopologies` (nếu có). Với local PV, nodeAffinity thường gắn PV vào Node cụ thể; nếu Node đó không khả dụng, PVC có thể Bound nhưng Pod không thể chạy ở Node khác.

Chỉ xem `Bound` là đủ để bỏ qua scheduler là sai. Ngược lại, nếu Pod `PodScheduled=True` và Event báo `FailedMount`, không quay lại sửa scheduler khi chưa có lý do.

### 6.2. Access mode và khả năng truy cập thực tế

| Access mode | Diễn giải cần nhớ |
| --- | --- |
| `ReadWriteOnce` (RWO) | Volume có thể được mount đọc/ghi bởi một Node; nhiều Pod **trên cùng Node** có thể dùng chung trong những tình huống được hỗ trợ |
| `ReadOnlyMany` (ROX) | Có thể mount chỉ đọc bởi nhiều Node nếu driver/backend hỗ trợ |
| `ReadWriteMany` (RWX) | Có thể mount đọc/ghi từ nhiều Node nếu driver/backend hỗ trợ |
| `ReadWriteOncePod` (RWOP) | Nhằm ràng buộc volume đọc/ghi cho **một Pod** tại một thời điểm với CSI và phiên bản/driver phù hợp |

Access mode là **điều kiện khả năng sử dụng volume**, không phải cơ chế mã hóa, khóa file hoặc phân quyền chi tiết cho từng request. RWO không bảo vệ an toàn dữ liệu khỏi hai process cùng ghi trên một Node. RWX không tự giải quyết consistency hoặc transaction locking ở tầng ứng dụng.

## 7. Cây quyết định chẩn đoán từ trạng thái

```mermaid
flowchart TD
    A["Pod không khởi động do nghi vấn storage"] --> B["Xác định PVC từ spec.volumes và Event"]
    B --> C{"PVC Bound?"}
    C -->|Không, Pending| D{"SC WaitForFirstConsumer?"}
    D -->|Có| E["Kiểm tra Pod consumer, FailedScheduling, topology"]
    D -->|Không| F["Kiểm tra SC, provisioner, quota, PV matching, PVC Event"]
    C -->|Có| G{"Pod đã Scheduled?"}
    G -->|Không| H["Kiểm tra PV nodeAffinity, Node, CPU/taint, topology"]
    G -->|Có| I{"Event nào nổi bật?"}
    I -->|FailedAttachVolume| J["Kiểm tra VolumeAttachment nếu áp dụng, Node cũ, backend, CSI controller"]
    I -->|FailedMount| K["Kiểm tra kubelet/CSI node, fs, mount options, credential"]
    I -->|Pod Running, app permission denied| L["Kiểm tra UID/GID/fsGroup/ACL/readOnly và quyền ứng dụng"]
    I -->|Không rõ| M["Thu thêm Event/driver logs, đừng suy đoán nguyên nhân"]
    E --> N["Đưa ra giả thuyết và xác minh với đúng thành phần"]
    F --> N
    H --> N
    J --> N
    K --> N
    L --> N
    M --> N
```

**Quy tắc thực hành:** đừng kết luận lỗi mount chỉ từ trạng thái `ContainerCreating`, hoặc lỗi attach chỉ vì PVC đã Bound mà Pod chưa Ready. Trạng thái Kubernetes thể hiện sự kiện tổng hợp; nguyên nhân thường nằm ở **message của đúng controller/driver**.

## 8. Năm tình huống thực tế

### Tình huống A: PVC Pending vì chờ first consumer

**Hiện tượng:** PVC `Pending`; `kubectl describe pvc` có thông điệp chờ first consumer; StorageClass `WaitForFirstConsumer`; chưa tạo Pod nào dùng claim.

**Diễn giải:** trạng thái chờ là đúng thiết kế. Provisioning/binding bị trì hoãn để khi có Pod, scheduler chọn topology phù hợp.

**Hướng xử lý:** xác minh manifest workload tạo Pod có PVC reference đúng tên/namespace; khi Pod xuất hiện, kiểm tra Event scheduler và provisioning. Không đổi StorageClass hoặc tạo PV thủ công chỉ để ép PVC Bound trước khi có consumer.

### Tình huống B: Provisioner không đủ quyền tạo volume

**Hiện tượng:** PVC Pending sau khi có Pod consumer; Event `ProvisioningFailed` báo `PermissionDenied` từ backend; CSI controller đang gửi request tạo volume.

**Diễn giải:** yêu cầu PVC hợp lệ nhưng provisioner/backend không cho phép thao tác. Có thể là IAM/cloud identity, quota hoặc chính sách storage.

**Hướng xử lý:** chuyển PVC UID, StorageClass, driver, Event và thời gian cho nhóm hạ tầng; kiểm tra quyền, cấu hình controller và log backend. Restart Pod không sửa được quyền provisioner.

### Tình huống C: Volume attach ở Node cũ, Pod StatefulSet được tạo lại

**Hiện tượng:** PVC `Bound`; Pod mới đã scheduled sang Node B; Event `Multi-Attach`, VolumeAttachment vẫn liên quan Node A; Node A `Unknown`.

**Diễn giải:** volume có thể còn attach và writer cũ có thể còn sống. Kubernetes API không đủ để khẳng định Node A đã tắt.

**Hướng xử lý:** xác minh process và volume ở Node A, thực hiện fencing nếu cần theo runbook, kiểm tra lease/quorum/replication, sau đó mới cho phép storage detach/reattach. Không ép xóa PV/PVC, VolumeAttachment hoặc detach trực tiếp khi chưa đảm bảo an toàn dữ liệu.

### Tình huống D: Volume đã attach nhưng mount thất bại

**Hiện tượng:** PVC Bound, VolumeAttachment cho biết `attached=true` (nếu driver yêu cầu attach); Event Pod `FailedMount` với thông điệp driver không hỗ trợ `mountOptions` hoặc filesystem type.

**Diễn giải:** thất bại tại kubelet/CSI node khi publish filesystem. Đây là bước **sau attach**.

**Hướng xử lý:** kiểm tra PV/StorageClass mount options, CSI node logs, driver documentation và filesystem thực tế. Sửa cấu hình tương thích qua quy trình thay đổi; tuyệt đối tránh format volume có dữ liệu để thử.

### Tình huống E: Mount thành công nhưng ứng dụng không ghi được

**Hiện tượng:** Pod `Running`, PVC `Bound`, container log báo `Permission denied` tại đường dẫn dữ liệu.

**Diễn giải:** lỗi quyền filesystem hoặc backend access policy sau mount, cần phân biệt với `FailedMount` trước khi container chạy.

**Hướng xử lý:** đối chiếu `runAsUser`, `fsGroup`, ownership, read-only flags và CSI driver support; sửa tối thiểu quyền cần thiết, kiểm chứng bằng workload tương đương, không mở quyền toàn volume tùy tiện.

### Tình huống F: Pod Pending do PV node affinity conflict

**Hiện tượng:** PVC `Bound` với local PV có `nodeAffinity` về Node A, nhưng Pod bị `nodeSelector`/affinity ràng buộc vào Node B. Scheduler ghi `volume node affinity conflict`.

**Diễn giải:** scheduler không thể chọn Node đáp ứng đồng thời ràng buộc Pod và vị trí volume. Không có request attach hay mount thành công nào để sửa bằng CSI logs.

**Hướng xử lý:** đánh giá lại placement/affinity và dữ liệu cần giữ, kiểm tra Node A có đủ điều kiện chạy không. Với local PV không tự di chuyển được, muốn chuyển Node cần migration dữ liệu theo quy trình thay vì xóa PVC và hy vọng provisioner tạo lại dữ liệu.

## 9. Khắc phục an toàn và các thao tác cần tránh

Các lệnh trong phần thu thập chủ yếu là **read-only**. Một số thao tác có thể trông “nhanh” nhưng ảnh hưởng dữ liệu hoặc tạo volume mồ côi:

| Hành động vội vàng | Rủi ro | Cách xử lý phù hợp |
| --- | --- | --- |
| Xóa PVC Pending mà không đọc Event | Làm mất bằng chứng; có thể bỏ dở quy trình provisioning hoặc tác động workload | Chẩn đoán binding mode, provisioner và nguyên nhân trước |
| Xóa PVC đã Bound | Tùy `reclaimPolicy` có thể kích hoạt xóa volume backend/dữ liệu | Xác minh backup, owner và chính sách retention; dùng quy trình thay đổi |
| Sửa `reclaimPolicy` hoặc xóa PV để “rebind” | Có thể orphan hoặc xóa dữ liệu, phá claimRef và trạng thái controller | Cần kế hoạch migration/recovery và xác nhận volume ID |
| Xóa VolumeAttachment thủ công | Controller/backend có thể lệch trạng thái; gây detach sai hoặc tranh quyền ghi | Chỉ xử lý với đội storage sau xác minh Node và backend |
| Force delete Pod cũ của StatefulSet | Có thể tái tạo Pod mới khi process cũ còn ghi dữ liệu | Xác minh Node cũ đã chết/fenced, volume không có writer trùng |
| Cấp RWX thay RWO cho mọi PVC | Backend có thể không hỗ trợ hoặc ứng dụng chưa chịu được concurrency | Chọn access mode theo driver và mô hình dữ liệu |
| `chmod 777` hoặc dùng root để sửa quyền | Mở quyền quá rộng, che lỗi thiết kế, có rủi ro bảo mật | Sửa ownership/ACL/`fsGroup` có kiểm chứng |
| Format/`mkfs`/`fsck` ghi vào block device khi nghi lỗi mount | Có thể phá dữ liệu đang tồn tại hoặc xung đột với writer khác | Snapshot/backup, bảo đảm volume đúng và offline theo runbook |

Khi bắt buộc phải thay đổi cấu hình storage, phân biệt **tài nguyên có thể chỉnh sửa an toàn** với **field bất biến**. Không cố sửa trực tiếp thuộc tính bất biến của PVC/PV hoặc StorageClass; xây dựng phương án tạo volume mới, snapshot/restore hay migration dữ liệu tùy workload và driver.

Không dùng `kubectl delete pod` như biện pháp duy nhất cho mọi lỗi: controller có thể tạo Pod thay thế nhưng PVC/backend vẫn hỏng. Đồng thời, tránh xóa lặp nhiều lần trước khi thu thập log Event vì có thể che mất chuỗi nguyên nhân gốc.

## 10. Checklist điều tra và xác minh phục hồi

### 10.1. Lệnh thu thập gọn

```bash
# 1. Cluster/namespace và triage tổng quan.
kubectl config current-context
kubectl -n app get pods,pvc -o wide
kubectl -n app get events --sort-by=.metadata.creationTimestamp

# 2. Object cụ thể: Pod dùng claim nào; PVC Pending/Bound vì sao?
kubectl -n app describe pod reports-0
kubectl -n app get pod reports-0 -o yaml
kubectl -n app describe pvc data-reports-0
kubectl -n app get pvc data-reports-0 -o yaml

# 3. StorageClass và PV liên quan.
kubectl get storageclass
kubectl get storageclass fast-block -o yaml
kubectl -n app get pvc data-reports-0 -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl describe pv <pv-name>

# 4. Nếu Pod đã Scheduled nhưng attach/mount lỗi.
kubectl get nodes -o wide
kubectl get csidrivers
kubectl get csinodes
kubectl get volumeattachments.storage.k8s.io
```

Các placeholder `<pv-name>` cần thay bằng tên PV thực tế; `fast-block` và `reports-0` chỉ là ví dụ. Không chạy các lệnh mô tả PV/VolumeAttachment trước khi kiểm tra cluster và quyền được cấp. Nếu một lệnh cluster-scope bị RBAC từ chối, ghi vào ticket thay vì xin quyền rộng một cách máy móc.

### 10.2. Mẫu ghi nhận trong incident

```text
Cluster/context:       prod-cluster-a
Namespace:             app
Pod / Pod UID:         reports-0 / <uid>
PVC / PVC UID:         data-reports-0 / <uid>
PVC phase:             Pending hoặc Bound
PV name:              <pv-name> (nếu Bound)
StorageClass:          fast-block
Binding mode:          Immediate hoặc WaitForFirstConsumer
Node:                  worker-2 (nếu đã scheduled)
Last relevant Event:   reason / message / time
CSI provisioner:       <driver>
VolumeAttachment:      attached=true/false/không áp dụng/không có quyền
Giả thuyết:            ...
Bằng chứng còn thiếu:  ...
Ảnh hưởng dữ liệu:     ...
Hành động đề xuất:     ...
Tiêu chí phục hồi:     ...
```

Khi chuyển tuyến, nội dung hữu ích nhất thường là **UID + StorageClass + PV/volume ID + Node + Event nguyên văn + timestamp**. Không đưa credential, token hoặc nội dung Secret vào báo cáo.

### 10.3. Kiểm tra sau khắc phục

1. **PVC/PV:** PVC chuyển `Bound` (nếu cần), `spec.volumeName` trỏ đúng PV, capacity và access mode phù hợp; không tạo PV mồ côi ngoài dự kiến.
2. **Scheduling:** Pod được đặt lên Node hợp lệ, không có `FailedScheduling` do PV node affinity hoặc tài nguyên.
3. **Attach:** với driver cần attach, volume attached tới đúng Node và không còn lỗi Multi-Attach/attach timeout; backend xác nhận không còn writer sai.
4. **Mount:** Pod hết `FailedMount`, container chạy ổn định, volume mount đúng path, không còn Event lỗi từ CSI node/kubelet.
5. **Ứng dụng:** readiness đạt, ứng dụng đọc/ghi dữ liệu được bằng quyền thực tế, kiểm tra integrity của dữ liệu; không chỉ nhìn `Pod Running`.
6. **Workload/controller:** replica khả dụng, Service/EndpointSlice và metric đáp ứng mục tiêu; không còn retry provisioning/attach/mount liên tục.
7. **Dấu vết:** lưu nguyên nhân, thay đổi, người phê duyệt và việc xác minh backup/fencing khi có rủi ro dữ liệu.

Đối với các volume chứa database, filesystem hoặc state quan trọng, một lần Pod chuyển `Ready=True` chưa đủ chứng minh consistency; cần kiểm tra sức khỏe ứng dụng và dữ liệu theo runbook của dịch vụ.

## 11. Bài tập tự kiểm tra

1. PVC đang `Pending` và StorageClass có `WaitForFirstConsumer`; chưa có Pod sử dụng. Vì sao điều này có thể là hành vi bình thường?
2. Một PVC đã `Bound` nhưng Pod vẫn `Pending` với Event `volume node affinity conflict`. Bạn cần xem những trường nào ở Pod, PV và Node?
3. Pod ở `ContainerCreating`, Event `Multi-Attach`, Node cũ `Unknown`. Vì sao không được xóa cưỡng bức VolumeAttachment khi chưa xác minh writer cũ?
4. Vì sao `ReadWriteOnce` không đồng nghĩa “chỉ một Pod được ghi dữ liệu”?
5. Có `FailedMount` do `wrong fs type`. Những bằng chứng nào cần thu thập trước khi một ai đó đề xuất chạy `mkfs`?
6. Pod `Running` nhưng ứng dụng báo `Permission denied` khi ghi thư mục volume. Bạn sẽ phân biệt lỗi mount với lỗi quyền ứng dụng thế nào?
7. Vì sao một CSI driver hợp lệ có thể không tạo object VolumeAttachment?
8. Khi Event `ProvisioningFailed` chứa `PermissionDenied`, trách nhiệm điều tra nằm chủ yếu ở thành phần nào và cần chuyển những bằng chứng gì?

**Kết quả cần đạt:** người học phân loại được chuỗi **PVC binding/provisioning → Pod scheduling → attach (nếu áp dụng) → kubelet/CSI mount → ứng dụng sử dụng storage**, đọc đúng Event và trạng thái ở mỗi lớp, nhận diện các ràng buộc StorageClass, topology, access mode và Node, rồi đưa ra quyết định khắc phục có bằng chứng. Trong Kubernetes, desired state ở Pod/PVC là một lời yêu cầu; khả năng lưu trữ thật còn phụ thuộc controller, driver, Node và backend. Việc phục hồi đúng phải bảo đảm **cả workload khả dụng lẫn dữ liệu an toàn**.
