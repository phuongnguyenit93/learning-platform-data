# Quá trình binding và lựa chọn StorageClass mặc định

## 1. Vì sao PVC cứ Pending hoặc tự tạo đĩa dù không chỉ định StorageClass?

Một nhóm triển khai PostgreSQL trên Kubernetes. Họ tạo `PersistentVolumeClaim` (PVC) yêu cầu 10Gi và không ghi `storageClassName`. Trong cluster phát triển, PVC chuyển `Bound` ngay và một volume mới được tạo. Trên cluster khác, PVC vẫn `Pending` vì không có StorageClass mặc định. Ở môi trường thứ ba, PVC đã `Bound` nhưng Pod không schedule được vì volume nằm ở một availability zone không tương thích.

Ba hành vi đó có thể **đều phù hợp với cấu hình cluster**. Cần phân biệt:

- **PVC**: yêu cầu lưu trữ mà workload muốn sử dụng.
- **PV**: tài nguyên lưu trữ cụ thể được liên kết với một claim.
- **StorageClass**: mô tả cách cấp phát/quản trị volume, bao gồm provisioner và thời điểm binding.
- **Binding**: bước ghép một PVC với **một PV thích hợp**, không phải bước bảo đảm ứng dụng đã mount và ghi dữ liệu thành công.
- **Default StorageClass**: lựa chọn do cluster quy định cho PVC không yêu cầu class tường minh, có thể dẫn đến **dynamic provisioning**.

Bài thuộc chương **Lưu trữ bền vững** của module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Người học sẽ áp dụng tư duy desired state, theo dõi controller, scheduling, Service và quyền vận hành khi triển khai workload Kubernetes, tránh gây mất dữ liệu hoặc cấp phát tài nguyên cloud ngoài dự kiến.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả quan hệ một-một giữa PV và PVC trong quá trình binding, phân biệt binding với attach/mount.
2. Phân tích đường đi của **static provisioning** và **dynamic provisioning**.
3. Đọc đúng `StorageClass.provisioner`, `volumeBindingMode`, `reclaimPolicy`, `allowVolumeExpansion` và các tham số liên quan.
4. Phân biệt ba cách khai báo PVC: **bỏ qua `storageClassName`**, ghi `storageClassName: ""`, hoặc chỉ rõ **tên một StorageClass**.
5. Giải thích annotation đánh dấu StorageClass mặc định, nhiều default class và cơ chế gán default cho một số PVC tạo trước đó.
6. So sánh `Immediate` và `WaitForFirstConsumer`, đặc biệt khi PV/CSI bị giới hạn theo node/zone và scheduler phải chọn vị trí Pod.
7. Xác minh trạng thái `Pending/Bound`, `Available/Released`, Events và các lỗi chọn class/binding phổ biến.
8. Thực hành đọc cấu hình cluster, tạo một PVC **cố ý không cấp phát storage**, và tùy chọn tạo PVC được provision theo default class **khi được cấp phép**.
9. Dọn tài nguyên thử nghiệm an toàn theo reclaim policy, không xóa PV/PVC chứa dữ liệu nghiệp vụ.

> **An toàn:** Không tạo/xóa StorageClass hay PV cấp cluster trong các lab. Không sửa annotation default của StorageClass đang dùng chung, không xóa PVC production, không tự tạo cloud disk khi chưa được phê duyệt. Các manifest minh họa về PV/StorageClass chỉ để đọc, trừ những manifest được ghi rõ dành cho namespace lab.

## 2. Bốn thực thể và hai vòng đời khác nhau

### 2.1. PersistentVolume (PV)

`PersistentVolume` là resource **cluster-scoped**, mô tả một volume có dung lượng, access modes, volume mode, StorageClass và thông tin backend. PV có thể do quản trị viên tạo trước, hoặc do dynamic provisioner tạo sau khi PVC yêu cầu.

PV cũng có trạng thái và chính sách thu hồi. Nó không thuộc namespace của ứng dụng, nhưng khi đã bind có `spec.claimRef` chỉ tới PVC cụ thể.

### 2.2. PersistentVolumeClaim (PVC)

`PersistentVolumeClaim` là resource **namespaced**. Workload cùng namespace tham chiếu PVC bằng tên trong `spec.volumes[].persistentVolumeClaim.claimName`.

Một PVC thường mô tả:

- `resources.requests.storage`: dung lượng cần.
- `accessModes`: quyền truy cập theo semantics storage backend, ví dụ `ReadWriteOnce`.
- `volumeMode`: `Filesystem` hoặc `Block`.
- `storageClassName`: class muốn dùng, hoặc biểu thị không dùng class nếu đặt `""`.
- `selector` hoặc `volumeName` nếu chọn trước volume tĩnh.
- Các yêu cầu khác khi driver/API hỗ trợ, ví dụ volume attributes hoặc data source phù hợp.

Một PVC `Bound` tới **một** PV. Một PV không được binder chia thành nhiều phần dung lượng để bind độc lập cho nhiều PVC. Một số access mode cho phép nhiều Pod cùng **dùng một PVC** theo backend/driver, nhưng đó không có nghĩa một PV bind đồng thời nhiều PVC.

### 2.3. StorageClass

`StorageClass` là resource **cluster-scoped** mô tả nhóm storage và quy trình cấp phát. Tùy class, các thuộc tính chính:

| Field | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `metadata.name` | Tên class mà PVC dùng | Phải khớp `PVC.spec.storageClassName` khi chỉ định |
| `provisioner` | Driver/provisioner tạo PV động | Driver có thể không tồn tại hoặc không khỏe dù class tồn tại |
| `parameters` | Thuộc tính backend do provisioner hiểu | Thường vendor-specific; không chứa secret dạng rõ nếu không được thiết kế |
| `reclaimPolicy` | Chính sách PV được tạo động sau khi claim bị giải phóng | Nếu không đặt, StorageClass mặc định thường dùng `Delete` |
| `volumeBindingMode` | `Immediate` hoặc `WaitForFirstConsumer` | Nếu không đặt, mặc định là `Immediate` |
| `allowVolumeExpansion` | Có cho phép yêu cầu tăng dung lượng claim không | Chỉ hoạt động nếu driver/backend hỗ trợ |
| `mountOptions` | Tùy chọn mount cho volume được tạo | Sai cấu hình có thể làm mount thất bại |
| `allowedTopologies` | Giới hạn topology khi driver/provisioner hỗ trợ | Có thể làm PVC không provision nếu không có node phù hợp |

**StorageClass không phải volume.** Nó mô tả cách cấp phát một hoặc nhiều volume khi có yêu cầu. Một class tồn tại không bảo đảm provisioner đã chạy hoặc backend còn quota/capacity.

### 2.4. Pod tiêu thụ PVC

Pod tham chiếu PVC rồi mount vào container:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: db-consumer
  namespace: app
spec:
  containers:
    - name: app
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args: ["sleep 3600"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: db-data
```

Manifest này chỉ minh họa **mối quan hệ**, không đủ để chạy nếu namespace `app` hoặc PVC `db-data` chưa có. Pod không tham chiếu trực tiếp StorageClass; nó tham chiếu PVC, còn PVC quyết định class/PV.

### 2.5. Sơ đồ quan hệ

```mermaid
flowchart TB
    POD["Pod / Deployment / StatefulSet"] -->|"claimName"| PVC["PVC: namespace app"]
    PVC -->|"Bound: spec.volumeName"| PV["PV: cluster-scoped"]
    PVC -. "nếu cần cấp phát động" .-> SC["StorageClass: cluster-scoped"]
    SC -. "provisioner / CSI" .-> PV
    PV --> DISK["Backend disk / file share / storage system"]
    CTRL["PV controller / external provisioner"] -. "reconcile PVC/PV" .-> PVC
    SCHED["Scheduler / VolumeBinding"] -. "chọn node & volume" .-> POD
    SCHED -. "topology" .-> PVC
```

**Đừng gộp ba cột trạng thái:** PVC `Bound` là binding về mặt control plane; Pod `PodScheduled=True` là được gán node; volume `Mounted` và app `Ready` còn phụ thuộc kubelet/CSI, filesystem và ứng dụng.

## 3. Binding PV ↔ PVC diễn ra như thế nào?

### 3.1. Các điều kiện matching quan trọng

Khi ghép một PVC với PV có sẵn, hệ thống cần xét tương thích giữa yêu cầu và tài nguyên. Các thuộc tính thường liên quan:

| Điều kiện PVC | Điều kiện trên PV | Ví dụ |
| --- | --- | --- |
| Dung lượng yêu cầu | PV capacity phải **đủ lớn** | PVC 5Gi có thể bind PV 10Gi, không dùng PV 2Gi |
| `accessModes` | PV hỗ trợ các mode được yêu cầu | PVC RWO cần PV hỗ trợ RWO |
| `volumeMode` | Cần phù hợp giữa `Filesystem` và `Block` | PVC Block không bind PV chỉ phù hợp Filesystem |
| `storageClassName` | Class phải phù hợp | PVC `fast-ssd` không được bind PV `slow-hdd` |
| `selector.matchLabels/matchExpressions` | PV labels phải khớp | Chỉ chọn PV thuộc nhóm volume chuẩn bị trước |
| Binding/claimRef | PV chưa được dành cho PVC khác | PV Bound không sẵn cho claim mới |
| Topology | Ảnh hưởng khả năng Pod sử dụng PV | PV nodeAffinity có thể chặn scheduling nếu node không hợp |

Thông tin **nodeAffinity** đặc biệt quan trọng: một PVC có thể bind vào PV nhưng Pod không thể chạy trên node có quyền truy cập PV. Điều này dễ xảy ra khi volume được bind/provision theo `Immediate` trước khi scheduler xem các ràng buộc Pod.

### 3.2. PVC Bound có nghĩa gì?

Khi binding thành công:

- `PVC.status.phase` thường là `Bound`.
- `PVC.spec.volumeName` trỏ tên PV được bind.
- `PV.status.phase` là `Bound`.
- `PV.spec.claimRef` tham chiếu PVC (namespace/name và các thông tin định danh cần thiết).

Không tự xem `Bound` là bằng chứng:

- Filesystem đã được tạo và mount.
- Pod đã được schedule.
- Dữ liệu có backup hoặc được nhân bản qua zone.
- Volume được phép attach vào nhiều node.
- Dung lượng backend và độ bền dữ liệu đáp ứng RPO/RTO.

### 3.3. Trạng thái PV và PVC

| Resource | Phase | Cách diễn giải |
| --- | --- | --- |
| PV | `Available` | Volume có sẵn, chưa bind với claim |
| PV | `Bound` | PV đã ghép với một PVC |
| PV | `Released` | Claim đã xóa nhưng PV chưa sẵn sàng tái sử dụng |
| PV | `Failed` | Xử lý tự động liên quan volume thất bại |
| PVC | `Pending` | Chưa bind vào PV; có thể đang chờ provisioner hoặc consumer Pod |
| PVC | `Bound` | Đã bind với một PV |
| PVC | `Lost` | PVC từng bind nhưng không còn tìm thấy PV tương ứng trong một số tình huống lỗi |

**PVC Pending không đồng nghĩa thất bại.** Với `WaitForFirstConsumer`, PVC mới tạo mà chưa có Pod consumer có thể Pending đúng thiết kế. Ngược lại PVC Pending lâu với `Immediate` và Events `ProvisioningFailed` thường đòi điều tra driver/quota.

### 3.4. Binding là một quy trình bất đồng bộ

Kubernetes hoạt động theo kiểu reconcile desired state:

```mermaid
flowchart TD
    A["PVC được API server chấp nhận"] --> B{"Có PV tĩnh phù hợp?"}
    B -->|"Có và có thể bind"| C["Binder gán PVC <-> PV"]
    B -->|"Không"| D{"PVC dùng StorageClass với dynamic provisioner?"}
    D -->|"Không"| E["PVC Pending, chờ PV phù hợp"]
    D -->|"Có"| F{"Binding mode?"}
    F -->|"Immediate"| G["Provision trước/sớm khi PVC xuất hiện"]
    F -->|"WaitForFirstConsumer"| H["Chờ Pod consumer được scheduler xem xét"]
    G --> I["Provisioner tạo PV và backend"]
    H --> I
    I --> C
    C --> J["PVC/PV Bound"]
    J --> K["Pod schedule / CSI attach-mount / app Ready"]
```

Sơ đồ lược giản: với `WaitForFirstConsumer` và **PV có sẵn**, scheduler cũng có thể phối hợp chọn PV phù hợp topology thay vì nhất thiết tạo PV mới. Ngoài ra một class có thể là class tĩnh với `kubernetes.io/no-provisioner`, không tạo PV động.

## 4. Static provisioning: ghép PVC với PV đã chuẩn bị

### 4.1. Luồng static binding

Quản trị viên tạo PV trước (đại diện NFS share, local volume hoặc backend khác). Người dùng tạo PVC yêu cầu storage phù hợp. Binder chọn PV `Available` đáp ứng điều kiện matching.

```text
Admin tạo PV (Available)
    |
    +--> PVC xuất hiện, size/mode/class/selector tương thích
                |
                +--> PV controller bind
                         |
                         +--> PV Bound <-> PVC Bound
                         |
                         +--> Pod mount qua PVC (khi khả dụng)
```

Ví dụ **PV local để đọc, KHÔNG APPLY** vì cần chuẩn bị path trên node, topology chính xác và quyền cluster-scoped:

```yaml
apiVersion: v1
kind: PersistentVolume
metadata:
  name: manual-local-pv-demo
  labels:
    storage-lab: manual
spec:
  capacity:
    storage: 5Gi
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  persistentVolumeReclaimPolicy: Retain
  storageClassName: ""
  local:
    path: /mnt/manual-volume-demo
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: kubernetes.io/hostname
              operator: In
              values:
                - example-worker
```

**Không có volume thật** nếu chỉ copy YAML. Với `local` PV, path phải có trên node có hostname tương ứng, có quyền file đúng; scheduler còn phải chọn được node. Trong production, local PV không cung cấp replication/failover xuyên node.

### 4.2. PVC yêu cầu PV không có class

Ví dụ **PVC khái niệm** muốn chọn static PV class rỗng:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: manual-claim
  namespace: app
spec:
  storageClassName: ""
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 3Gi
  selector:
    matchLabels:
      storage-lab: manual
```

Nếu PV `manual-local-pv-demo` còn `Available`, class rỗng và điều kiện khác khớp, PVC có thể bind vào PV 5Gi dù chỉ yêu cầu 3Gi. Không phải PVC được chia cấp đúng 3Gi: **toàn bộ PV được dành cho PVC đó**.

### 4.3. Pre-binding bằng `volumeName` và `claimRef`

Đôi khi cần chỉ định PV/PVC chính xác:

```yaml
# Trích đoạn trong PVC.spec
spec:
  volumeName: manual-local-pv-demo
  storageClassName: ""
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 3Gi
```

Ở phía PV, admin có thể **dành trước** PV cho một PVC cụ thể:

```yaml
# Trích đoạn trong PV.spec
spec:
  claimRef:
    namespace: app
    name: manual-claim
```

Pre-binding hữu ích khi cần tái gắn PV đã giữ dữ liệu hoặc khi có nhiều PV cùng capacity/class. Tuy nhiên:

- Phải kiểm tra owner, namespace, thông tin claim và trạng thái PV thật.
- Binding được yêu cầu đích danh có thể bỏ qua một số quy tắc matching tự động như node affinity; các điều kiện về **storageClass, access modes và requested storage size** vẫn được kiểm tra.
- Pre-bind không tạo storage backend, không sửa data path, và **không đảm bảo Pod schedule được**.
- Không tự patch `claimRef` trên PV đang Bound/Released có dữ liệu production; phải theo quy trình phục hồi/ownership.

### 4.4. Selector có thể ngăn dynamic provisioning

Một PVC có `selector` không rỗng thường dùng để chọn PV tĩnh cụ thể. Theo cơ chế Kubernetes chuẩn, PVC có selector không rỗng **không được dynamic provision** như PVC không selector. Nếu không có PV match, nó có thể Pending dù cluster có default StorageClass.

Đây là một lý do phổ biến của câu hỏi “có StorageClass mặc định mà sao PVC không tạo đĩa?”. Đọc cả `spec.selector` và Events, không chỉ trường class.

## 5. Dynamic provisioning: StorageClass và external provisioner

### 5.1. Đường đi khi volume chưa tồn tại

Với dynamic provisioning, người dùng không cần tạo PV thủ công cho mỗi PVC. PVC dùng một StorageClass có provisioner phù hợp:

```mermaid
sequenceDiagram
    participant U as User / Controller
    participant API as API Server
    participant PVCTRL as PV Binder
    participant PROV as External Provisioner / CSI
    participant STORE as Storage Backend
    U->>API: Create PVC (storageClassName)
    API-->>PVCTRL: PVC chưa Bound
    PVCTRL-->>PROV: PVC cần provisioning theo StorageClass
    PROV->>STORE: CreateVolume theo params, capacity, topology
    STORE-->>PROV: Volume được tạo
    PROV->>API: Tạo PV và liên kết claim
    PVCTRL->>API: Bind PV <-> PVC
    API-->>U: PVC.status.phase = Bound
```

Sơ đồ chỉ mô tả logic. Thực tế có nhiều controller/sidecar và phiên bản CSI; với `WaitForFirstConsumer`, scheduler phải tham gia chọn node/topology trước lúc cấp volume, nên thứ tự chi tiết khác.

### 5.2. Ví dụ StorageClass (chỉ đọc, không apply)

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: example-csi-standard
provisioner: csi.example.invalid
parameters:
  type: standard
reclaimPolicy: Delete
allowVolumeExpansion: true
volumeBindingMode: WaitForFirstConsumer
```

`csi.example.invalid` chỉ là tên driver **giả**; manifest không hoạt động nếu không có provisioner. Các keys của `parameters` phụ thuộc driver thực tế.

Khi PVC chỉ rõ class này (và driver có thật):

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: app
spec:
  storageClassName: example-csi-standard
  accessModes:
    - ReadWriteOnce
  volumeMode: Filesystem
  resources:
    requests:
      storage: 10Gi
```

Nếu driver không khỏe, thiếu cloud permissions, hết quota hoặc không tìm được topology/capacity phù hợp, PVC có thể Pending và ghi Events như `ExternalProvisioning` hay `ProvisioningFailed`.

### 5.3. StorageClass không bảo đảm một chuẩn hiệu năng

Tên `fast`, `gold` hay `ssd` chỉ là convention do tổ chức định nghĩa. Nó **không tự đảm bảo** IOPS, throughput, latency, độ bền dữ liệu, replication, snapshot, mã hóa hay backup.

Khi chọn class cho database, cần xác minh:

- Storage backend và zone/region availability.
- Hỗ trợ access mode, volume mode, expansion và snapshot.
- IOPS/throughput/cost model.
- Chính sách reclaim, mã hóa và data retention.
- CSI driver compatibility, provisioner identity và limits.
- Khả năng failover/attach/detach.
- Quota của namespace, cloud account và storage pool.

## 6. Lựa chọn StorageClass mặc định

### 6.1. Đánh dấu class mặc định bằng annotation

Một StorageClass có thể được đánh dấu default:

```yaml
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: standard-lab
  annotations:
    storageclass.kubernetes.io/is-default-class: "true"
provisioner: csi.example.invalid
volumeBindingMode: Immediate
```

Đây là **ví dụ cấu trúc để đọc**, không tạo class. Một class đánh dấu default chỉ giúp Kubernetes biết nên gán class nào cho PVC **chưa chỉ định class**; nó không tự thay đổi PVC đã ghi rõ class khác.

**Quan trọng:** Default class được nhận diện qua **annotation**, không phải vì tên class là `standard`, `default` hay vì nó đứng đầu bảng `kubectl get sc`.

### 6.2. Ba cách khai báo PVC và hệ quả khác nhau

| PVC.spec | Ý nghĩa | Hành vi phổ biến |
| --- | --- | --- |
| Không có `storageClassName` | “Chưa chỉ định class; có thể dùng default” | Admission/controller có thể gán StorageClass mặc định |
| `storageClassName: ""` | **Chủ động yêu cầu không dùng StorageClass** | Không được tự gán default; tìm PV không class phù hợp |
| `storageClassName: fast-ssd` | **Chọn class cụ thể** | Chỉ tìm/provision theo class đó; không đổi sang default khác |
| `storageClassName: null` | Trạng thái unset trong những trường hợp API/defaulting hỗ trợ | Không tương đương chuỗi rỗng; kiểm tra object sau admission |

Ví dụ 1 — Không khai báo:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: implicit-default
  namespace: app
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 2Gi
```

Nếu cluster có default StorageClass phù hợp, PVC thường được gán class đó, rồi có thể bắt đầu dynamic provisioning hoặc đợi consumer theo binding mode.

Ví dụ 2 — Tường minh **không class**:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: no-class
  namespace: app
spec:
  storageClassName: ""
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 2Gi
```

PVC này không được tự chọn default class. Nó cần PV class rỗng và các điều kiện matching khác phù hợp để bind; nếu không có, nó Pending. **Cách này không giống bỏ field.**

Ví dụ 3 — Chọn class:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: explicit-class
  namespace: app
spec:
  storageClassName: fast-ssd
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 2Gi
```

Nếu class `fast-ssd` không tồn tại hoặc không có provisioner thích hợp, PVC có thể Pending; Kubernetes không tự fallback sang default khác chỉ vì class được chọn lỗi.

### 6.3. Hệ quả cho GitOps, Helm và manifest dùng chung

Một chart Helm có PVC không khai báo `storageClassName` có thể:

- Dùng storage khác nhau giữa clusters có default khác nhau.
- Tạo disk cloud có chi phí ở production trong khi ở kind/minikube khác lại Pending.
- Thay đổi behavior của các PVC **mới** sau khi platform đổi default.
- Khó dự đoán zone, encryption, reclaim policy và performance.

Với workload có yêu cầu dữ liệu rõ ràng, nên **chỉ định StorageClass được phê duyệt** trong cấu hình môi trường, hoặc xác nhận default class như một phần contract vận hành.

Không dùng `storageClassName: ""` như cách chung để “ngăn tốn tiền” nếu ứng dụng thật cần persistent volume: nó sẽ yêu cầu PV tĩnh không class phù hợp và có thể khiến Pod Pending mãi.

## 7. Khi default StorageClass được tạo hoặc thay đổi

### 7.1. Không có default lúc tạo PVC

Một PVC **không khai báo** `storageClassName` được tạo khi cluster chưa có default có thể Pending chờ volume phù hợp. Kubernetes có cơ chế **retroactive default StorageClass assignment** cho PVC chưa có class phù hợp khi default class xuất hiện về sau.

Đặc điểm cần nhớ:

1. PVC đã ghi `storageClassName: ""` sẽ **không** được đổi sang default theo cơ chế đó.
2. PVC không có field `storageClassName` có thể được cập nhật để dùng default được thiết lập sau.
3. PVC **đã Bound** hoặc đã được gán class tường minh không nên xem là được di chuyển tự động sang backend khác.
4. Cơ chế và thời điểm cập nhật phụ thuộc phiên bản/tình trạng controllers của cluster; phải kiểm tra object thực và Events.

**Rủi ro:** Một PVC Pending nhiều ngày do không có class có thể bắt đầu **dynamic provisioning** sau khi platform bật default class, tạo volume và chi phí mới. Đội vận hành cần inventory các PVC chưa chỉ định class trước thay đổi default.

### 7.2. Nếu có nhiều StorageClass cùng đánh dấu default

Kubernetes có thể có **nhiều class cùng annotation default**. Với PVC mới không chỉ định `storageClassName`, cơ chế mặc định chọn **StorageClass mặc định được tạo gần nhất** theo hành vi Kubernetes hiện hành.

Đừng xem đây là cấu hình mong muốn lâu dài. Nhiều default tạo rủi ro:

- Người triển khai không biết PVC mới sẽ dùng class nào.
- Mỗi cluster có lịch sử tạo StorageClass khác nhau.
- Thay đổi lifecycle/default annotation có thể làm hành vi provisioning lệch.
- Policy về encryption, dữ liệu, cost và topology dễ bị chọn nhầm.

Khác với một số API khác, **nhiều default StorageClass không nhất thiết khiến việc tạo PVC bị từ chối ngay**. Cần xem danh sách annotation và metadata creationTimestamp thay vì suy từ một giá trị `(default)` trên bảng.

### 7.3. Chuyển default class không di chuyển dữ liệu cũ

Nếu hôm nay default class là `standard-hdd`, mai đổi sang `premium-ssd`:

- **PVC mới không chỉ định class** có thể dùng class mới.
- PVC đã có `spec.storageClassName: standard-hdd` và đã Bound không tự chuyển dữ liệu sang SSD.
- StorageClass thay đổi không tự copy disk, resize filesystem hay chuyển availability zone.
- Muốn migration cần thiết kế snapshot/restore, clone/replication hoặc ứng dụng chuyển dữ liệu theo backend hỗ trợ, và rollback.

**Không sửa default class của cluster để chữa một PVC đơn lẻ** mà không kiểm tra toàn bộ workload sẽ tạo claim mới (StatefulSet, Helm releases, CronJob hoặc operator).

### 7.4. Kiểm chứng default từ API, không chỉ bảng tóm tắt

```bash
kubectl get storageclasses
kubectl get storageclasses -o yaml
kubectl describe storageclass APPROVED_CLASS
```

Thay `APPROVED_CLASS` bằng tên được trả về. Tìm:

- `metadata.annotations.storageclass.kubernetes.io/is-default-class`.
- `metadata.creationTimestamp` nếu có nhiều default.
- `provisioner`, `volumeBindingMode`, `reclaimPolicy`.
- `allowedTopologies`, `parameters`, `allowVolumeExpansion`.
- Quyền/chính sách nền tảng xác định class cho production.

`kubectl get sc` thường hiển thị nhãn `(default)` để tiện nhận diện, nhưng **nội dung API YAML** mới là nguồn kiểm tra cụ thể.

## 8. Hai chế độ binding: Immediate và WaitForFirstConsumer

### 8.1. Immediate: cấp/bind volume trước khi biết Pod sẽ ở đâu

Với `volumeBindingMode: Immediate`, quy trình binding/provisioning bắt đầu khi PVC được tạo, **chưa cần Pod tiêu thụ**.

```mermaid
sequenceDiagram
    participant PVC as PVC
    participant PROV as Provisioner / Binder
    participant PV as PV + Backend
    participant POD as Pod consumer
    participant SCH as Scheduler
    PVC->>PROV: PVC tạo với Immediate
    PROV->>PV: Tìm/bind PV hoặc tạo volume
    PV-->>PVC: Bound
    POD->>SCH: Yêu cầu schedule và mount PVC
    SCH->>PV: Kiểm tra topology/volume node affinity
    PV-->>SCH: Compatible hoặc conflict
```

Ưu điểm: có thể thấy PVC Bound trước khi Pod tồn tại. Tuy nhiên, với storage bị ràng buộc zone/node, volume có thể được provision hoặc bind ở nơi không hợp với `nodeSelector`, node affinity, requests hoặc topology của Pod.

Ví dụ: volume chỉ ở `zone-a` trong khi Pod có required node affinity bắt buộc `zone-b`. PVC Bound, nhưng Pod vẫn Pending và Events có thể báo `volume node affinity conflict`.

### 8.2. WaitForFirstConsumer (WFFC): phối hợp scheduler và storage

Với `volumeBindingMode: WaitForFirstConsumer`, việc bind/provision được trì hoãn tới khi có Pod dùng claim và scheduler có thể xem tổng thể:

- Pod resource requests và node còn capacity.
- Pod `nodeSelector`, node affinity, taints/tolerations.
- PV `nodeAffinity` đối với PV tĩnh.
- CSI topology constraints và `StorageClass.allowedTopologies` nếu có.
- Các PVC mà Pod cần dùng.

```mermaid
sequenceDiagram
    participant POD as Pod consumer
    participant SCH as Scheduler / VolumeBinding
    participant PVC as PVC (WFFC)
    participant CSI as Provisioner / PV binding
    participant NODE as Node được chọn
    POD->>SCH: Pod cần PVC chưa bound
    SCH->>SCH: Lọc node theo requests và affinity
    SCH->>PVC: Phối hợp chọn topology/node
    PVC->>CSI: Provision/bind theo kết quả phù hợp
    CSI-->>PVC: PV/PVC Bound nếu thành công
    SCH->>NODE: Gán Pod tới node
    NODE->>NODE: Kubelet + CSI attach/mount
```

Đây là mô hình logic; chi tiết reserve/bind/provisioning là bất đồng bộ. WFFC **không** bảo đảm volume được tạo nếu CSI driver, quota, topology hoặc node capacity không đáp ứng.

### 8.3. PVC Pending trước consumer có thể là đúng

Một claim dùng WFFC được tạo **không có Pod consumer** có thể giữ `Pending` và có Event liên quan `WaitForFirstConsumer`. Đây không phải lỗi cần khắc phục bằng cách tự chuyển sang `Immediate`.

Hãy kiểm tra:

1. StorageClass thật sự có `volumeBindingMode: WaitForFirstConsumer`?
2. Có Pod consumer tham chiếu đúng PVC trong cùng namespace không?
3. Pod có bị loại hết node do requests/affinity/taints/topology không?
4. Provisioner/CSI có khỏe, được phép tạo volume và còn quota không?
5. Pod/PVC Events đang cho biết chờ consumer hay provision thất bại?

### 8.4. Tránh `spec.nodeName` khi dùng WFFC

Gán trực tiếp `Pod.spec.nodeName` làm Pod **bỏ qua scheduler** thông thường. Với WFFC, đây có thể làm PVC Pending vì quy trình phối hợp volume binding/provisioning không diễn ra như dự kiến.

**Không dùng `nodeName` để “sửa nhanh” Pod Pending khi PVC dùng WFFC.** Nếu cần giới hạn Pod ở node nhất định, dùng `nodeSelector` hoặc node affinity phù hợp để scheduler vẫn tham gia.

### 8.5. So sánh ngắn

| Tiêu chí | Immediate | WaitForFirstConsumer |
| --- | --- | --- |
| Thời điểm binding/provision | Khi PVC được tạo | Khi có consumer Pod được scheduler xử lý |
| PVC có thể Bound khi chưa có Pod? | Có | Thường chờ, tùy trạng thái/volume đã có |
| Scheduler biết Pod constraints trước khi chọn volume? | Không nhất thiết | Có thể phối hợp trước khi chọn node/volume |
| Phù hợp storage zonal/local | Có nguy cơ topology mismatch | Thường phù hợp hơn khi driver hỗ trợ |
| Khi PVC Pending chưa có Pod | Có thể là vấn đề provisioning/matching | Có thể là trạng thái đúng |
| Dùng Pod `spec.nodeName` | Có rủi ro placement khác | Đặc biệt dễ làm chậm/chặn WFFC |
| Bảo đảm Pod mount thành công | Không | Không |

## 9. Topology, access mode và giới hạn attach

### 9.1. PV nodeAffinity và availability zone

Một PV bị giới hạn bởi node/zone:

```yaml
# Trích đoạn PV.spec: minh họa
spec:
  nodeAffinity:
    required:
      nodeSelectorTerms:
        - matchExpressions:
            - key: topology.kubernetes.io/zone
              operator: In
              values:
                - zone-a
```

PVC có thể Bound vào PV đó nhưng Pod required affinity `zone-b` sẽ không thể schedule lên một node vừa thỏa Pod vừa truy cập volume. Không tự thay PV `nodeAffinity` thành zone khác nếu dữ liệu vật lý không di chuyển.

### 9.2. Binding khác attach và mount

Ba bước cần phân biệt:

1. **Binding:** PVC ↔ PV trong Kubernetes API.
2. **Attach (nếu backend cần):** CSI/controller gắn volume vào node; bị giới hạn bởi storage/provider và access semantics.
3. **Mount:** Kubelet/CSI trên node chuẩn bị filesystem hoặc block device cho container.

PVC Bound nhưng Pod ở `ContainerCreating` có thể do `FailedAttachVolume`/`FailedMount`, CSI node plugin, filesystem hoặc credentials. Đọc **Pod Events** thay vì sửa StorageClass mặc định.

### 9.3. Access modes không phải lời hứa concurrency tuyệt đối

| Mode | Ý nghĩa khái quát | Cẩn trọng |
| --- | --- | --- |
| `ReadWriteOnce` (RWO) | Mount read-write bởi **một node** tại một thời điểm theo backend | Nhiều Pod trên cùng node có thể cùng dùng một PVC tùy điều kiện |
| `ReadOnlyMany` (ROX) | Nhiều node có thể mount read-only nếu driver hỗ trợ | Không suy rằng volume được nhân bản hoặc có backup |
| `ReadWriteMany` (RWX) | Nhiều node có thể mount read-write nếu storage hỗ trợ | Không phải mọi CSI driver hỗ trợ; app phải quản lý đồng thời |
| `ReadWriteOncePod` (RWOP) | Giới hạn dùng volume read-write với **một Pod** theo driver/API hỗ trợ | Cần CSI và phiên bản/thành phần phù hợp |

Không chọn RWX chỉ vì muốn scale nhiều replica của database: access mode không thay thế ứng dụng quản lý consistency, locks và replication.

### 9.4. Một Pod có nhiều PVC còn khó schedule hơn

Pod có hai PVC Bound vào hai PV bị khóa hai zone khác nhau có thể **không có node nào** truy cập được cả hai. WFFC giúp lựa chọn ở thời điểm thích hợp cho các PVC chưa bound, nhưng không tự di chuyển dữ liệu của các PV đã Bound.

Tương tự, một node có đủ CPU/RAM nhưng vượt giới hạn **số volume attach** của CSI/cloud cũng có thể không chạy Pod mới. Khắc phục phải xét Node Allocatable, VolumeAttachment/CSI và topology cùng nhau.

## 10. Reclaim policy và vòng đời dữ liệu: tránh xóa nhầm

### 10.1. `Delete` khác `Retain`

`persistentVolumeReclaimPolicy` trên PV quyết định xử lý PV/backend volume khi claim được giải phóng:

| Chính sách | Ý nghĩa | Rủi ro |
| --- | --- | --- |
| `Delete` | Khi claim/PV được thu hồi theo lifecycle, provisioner có thể xóa backend volume | **Dữ liệu có thể mất vĩnh viễn**, chi tiết tùy driver |
| `Retain` | Giữ PV/backend sau khi PVC không còn; cần can thiệp thủ công để tái sử dụng | Lưu data/cost tồn đọng, dễ tái dùng sai nếu không xóa/kiểm tra claimRef đúng |
| `Recycle` | Cơ chế cũ đã bị loại bỏ khỏi đa số workflow hiện đại | Không thiết kế workflow mới dựa vào nó |

StorageClass `reclaimPolicy` quy định chính sách PV được **dynamic provision** (nếu không đặt thường mặc định `Delete`). **Quy tắc áp dụng khi xóa claim là policy của PV thực tế**, không suy chỉ từ tên StorageClass.

### 10.2. Xóa PVC không giống ngừng Pod

- Xóa Pod sử dụng PVC có thể ngừng consumer nhưng PVC/PV vẫn tồn tại, ứng dụng có thể mount lại theo ràng buộc access/topology.
- Xóa PVC có thể dẫn tới reclaim volume theo PV policy; với `Delete`, backend disk có thể bị xóa.
- PVC/PV có thể có **protection finalizers** khiến deletion bị trì hoãn khi tài nguyên vẫn đang được sử dụng.
- Khi PV ở `Released` với `Retain`, dữ liệu cũ vẫn có thể tồn tại. Không gỡ claimRef và bind cho tenant khác nếu chưa có quy trình sanitization/ownership.

**Không coi `kubectl delete pvc` là thao tác dọn metadata vô hại.** Với production, xác minh backup, snapshot, RPO/RTO, reclaim policy, application owner và ticket phê duyệt trước.

### 10.3. Resize không phải binding

Nếu `allowVolumeExpansion: true` và driver hỗ trợ, có thể tăng yêu cầu PVC storage. Việc này thuộc **mở rộng volume/filesystem**, khác quá trình chọn PV hoặc chọn default class. Không dùng resize để giải quyết sai `storageClassName`, thiếu PV phù hợp hoặc không có CSI provisioner.

### 10.4. Quota và cost

PVC có thể bị từ chối ở admission vì `ResourceQuota`/`LimitRange`, hoặc provisioner có thể thất bại do:

- Hết cloud disk quota, storage pool capacity.
- Thiếu quyền IAM/service account của CSI.
- Thiếu IP/network reachability tới storage backend.
- Không có topology khả dụng.
- Có hạn mức kích thước tối thiểu/tối đa của provider.
- Quota namespace theo storage size hoặc số PVC.

Phân biệt **API admission từ chối việc tạo PVC** với **PVC đã được tạo nhưng Pending trong provisioning**. Hai tình huống cần hướng điều tra khác nhau.

## 11. Đọc status, Events và dấu vết binding

### 11.1. Các lệnh nên bắt đầu

```bash
kubectl config current-context
kubectl get storageclasses
kubectl get storageclasses -o yaml
kubectl -n APP_NAMESPACE get pvc -o wide
kubectl -n APP_NAMESPACE describe pvc PVC_NAME
kubectl -n APP_NAMESPACE get pvc PVC_NAME -o yaml
kubectl -n APP_NAMESPACE get events \
  --sort-by=.metadata.creationTimestamp
```

Thay `APP_NAMESPACE`, `PVC_NAME` bằng dữ liệu đã xác minh. Đọc:

- `PVC.spec.storageClassName`: giá trị thực sau admission/defaulting.
- `PVC.spec.volumeName` và `status.phase`.
- `PVC.spec.selector`, `volumeMode`, `accessModes`, requests storage.
- Events: `WaitForFirstConsumer`, `ExternalProvisioning`, `Provisioning`, `ProvisioningFailed` hoặc thông điệp matching không có PV.
- `StorageClass.provisioner`, `volumeBindingMode`, annotation default.
- Nếu có Pod tiêu thụ, các `FailedScheduling`, `FailedMount`, `FailedAttachVolume`.

**Đừng ghi nguyên thông tin định danh cloud, nội dung Secret hoặc credentials vào báo cáo công khai** khi chia sẻ output YAML đầy đủ.

### 11.2. Xác định PV đã bind (nếu có)

```bash
kubectl -n APP_NAMESPACE get pvc PVC_NAME \
  -o jsonpath='{.status.phase}{"\n"}{.spec.storageClassName}{"\n"}{.spec.volumeName}{"\n"}'
kubectl get pv PV_NAME -o yaml
kubectl describe pv PV_NAME
```

Nếu chưa Bound, `spec.volumeName` thường rỗng và không có `PV_NAME` để tra. Không tự thay `PV_NAME` bằng một PV bất kỳ trên cluster rồi cho rằng đó là volume của PVC đang xét.

PV là resource cấp cluster nên có thể cần RBAC đọc riêng. Nếu không được phép, yêu cầu đội nền tảng cung cấp trường topology/reclaim liên quan; không tự nâng quyền.

### 11.3. Đọc Pod khi PVC đã Bound nhưng app vẫn Pending

```bash
kubectl -n APP_NAMESPACE get pods -o wide
kubectl -n APP_NAMESPACE describe pod POD_NAME
kubectl -n APP_NAMESPACE get pod POD_NAME -o yaml
```

Phân loại:

| Pod | PVC | Khả năng |
| --- | --- | --- |
| `spec.nodeName` trống, `PodScheduled=False` | Pending WFFC | Có thể scheduler không tìm được node, hoặc chờ provisioning |
| `spec.nodeName` trống | Bound vào PV zonal | Pod affinity/taint/topology không có node compatible |
| Đã có `spec.nodeName`, `ContainerCreating` | Bound | CSI attach/mount, volume setup, image pull |
| Pod Running nhưng không Ready | Bound | Probe/app logic, không nhất thiết binding |
| Pod Running/Ready | Bound | Luồng app được kiểm tra, nhưng backup/durability vẫn là chuyện khác |

Không kết luận PV binding hỏng chỉ từ trạng thái Pod Pending. Phải xem **PVC status và Pod Events** cùng nhau.

### 11.4. Bộ bằng chứng tối thiểu cho ticket sự cố

```text
Cluster context / namespace:
PVC name, UID, generation, creation time:
PVC storageClassName (absent, "", or explicit):
PVC storage requests/accessModes/volumeMode/selector:
PVC phase, volumeName:
StorageClass default annotation/provisioner/volumeBindingMode/reclaimPolicy:
PV phase, claimRef, nodeAffinity (nếu có):
Pod consumer, nodeName, selector/affinity, Events:
PVC/PV/CSI Events và thời điểm:
Backend quota/capacity (nếu nền tảng cung cấp):
Data ownership / backup / cleanup approval:
```

Ticket này giúp phân biệt **không có class**, **không có PV match**, **provisioner lỗi**, **topology mismatch** và **mount failure**.

## 12. Lab A: khảo sát StorageClass và default mà không tạo đĩa

### 12.1. Điều kiện thực hành

- Chỉ làm trên cluster **dev/lab** đã được phép; không sửa resource cluster-wide.
- Có `kubectl`, quyền đọc StorageClass/PVC; đọc PV/CSIDriver là tùy quyền.
- Các ví dụ dùng context `kind-lab-k8s` **chỉ là placeholder**; thay bằng context cluster lab thật.
- Không cần CNI đặc biệt hoặc CSI driver mới để làm phần **chỉ đọc** này.

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s get storageclasses
kubectl --context=kind-lab-k8s get storageclasses -o yaml
```

Nếu cluster không có StorageClass, kết quả list rỗng là dữ kiện quan trọng: PVC thiếu `storageClassName` có thể không được cấp volume động; vẫn có khả năng bind PV tĩnh phù hợp.

### 12.2. Ghi ma trận class hiện có

| Class thực tế | Default? | Provisioner | Binding mode | Reclaim policy | Topology/ghi chú |
| --- | --- | --- | --- | --- | --- |
| Tên từ API | `true/false` | Từ `provisioner` | `Immediate/WFFC` | `Delete/Retain` | Theo platform |
| ... | ... | ... | ... | ... | ... |

Đọc annotation `storageclass.kubernetes.io/is-default-class` trên **từng** class. Nếu thấy nhiều default, ghi nhận và báo người quản trị thay vì tự đổi annotation.

Đọc thêm nếu được cấp quyền:

```bash
kubectl --context=kind-lab-k8s get csidrivers
kubectl --context=kind-lab-k8s get nodes \
  -L topology.kubernetes.io/zone
kubectl --context=kind-lab-k8s get pv -o wide
```

Không có quyền đọc PV/CSI không có nghĩa bạn phải xin cluster-admin. Bài lab có thể dừng ở cấu hình StorageClass và trạng thái PVC trong namespace mình sở hữu.

### 12.3. Phân loại ba manifest PVC bằng suy luận, không apply

Giả định cluster có một default StorageClass `approved-standard`:

| PVC khai báo | Class có khả năng nhận | Dynamic provisioning? |
| --- | --- | --- |
| Không ghi `storageClassName` | Default `approved-standard` | Có thể có, tùy provisioner/binding mode |
| `storageClassName: ""` | Không class | Không theo default; cần PV no-class |
| `storageClassName: premium` | `premium` | Chỉ theo class `premium` nếu tồn tại và hỗ trợ |

Nếu class default có `WaitForFirstConsumer`, PVC chưa có Pod consumer có thể vẫn Pending dù driver khỏe.

**Bài lab A hoàn tất** khi bạn biết chính xác tên default class, provisioner, binding mode, reclaim policy và điều gì sẽ xảy ra với PVC bỏ field/ghi chuỗi rỗng/chỉ định class trong cluster của mình.

## 13. Lab B: PVC cố ý Pending mà **không cấp storage backend**

Lab này nhằm kiểm chứng `storageClassName: ""` **không kích hoạt default**. Nó tạo PVC yêu cầu 1Gi với một selector cố ý không khớp PV nào, nên không yêu cầu CSI tạo đĩa.

### 13.1. Điều kiện an toàn

- Chỉ làm trên cluster lab, có quyền tạo Namespace/PVC và xem PV labels (hoặc đã được nền tảng bảo đảm key marker không tồn tại).
- Không có PV nào mang nhãn `lesson.storage.example.invalid/claim=never-match-005`. Nếu có, đổi key/value và xác minh lại trước khi chạy.
- ResourceQuota/LimitRange có thể chặn PVC request 1Gi; nếu vậy bỏ qua, không đổi quota namespace chỉ để chạy bài.
- Một PVC Pending vẫn tồn tại trong API và có thể chiếm quota **số PVC hoặc storage requests**; dọn sau khi thử.

Kiểm tra:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get pv \
  -l lesson.storage.example.invalid/claim=never-match-005
kubectl --context=kind-lab-k8s auth can-i create namespaces
```

Nếu không được phép liệt kê PV để xác nhận selector chưa được dùng, **bỏ qua Lab B** hoặc nhờ đội nền tảng xác minh; không tạo claim có rủi ro bắt nhầm PV.

### 13.2. Tạo namespace riêng

```bash
kubectl --context=kind-lab-k8s create namespace storage-binding-lab
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  auth can-i create persistentvolumeclaims
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get persistentvolumeclaims
```

Nếu namespace đã tồn tại, xác minh ownership/tài nguyên; không tự sử dụng namespace dùng chung.

### 13.3. Manifest không dùng class và không PV match

Lưu `pvc-no-class-pending.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: intentionally-unbound
  namespace: storage-binding-lab
  labels:
    lesson: binding-005
spec:
  storageClassName: ""
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  selector:
    matchLabels:
      lesson.storage.example.invalid/claim: never-match-005
```

Tại sao manifest này an toàn hơn một PVC bỏ field?

- `storageClassName: ""` **không nhận StorageClass default**.
- `selector` chỉ nhận PV có label riêng đã kiểm tra không tồn tại.
- Không có Pod consumer, không có StorageClass/provisioner nào được yêu cầu tạo đĩa cho claim này.
- Kỳ vọng PVC `Pending`; nếu quota/admission không cho phép, Kubernetes có thể từ chối tạo ngay và không có PVC để quan sát.

Áp dụng chỉ trong namespace lab:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f pvc-no-class-pending.yaml
kubectl --context=kind-lab-k8s apply \
  -f pvc-no-class-pending.yaml
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc intentionally-unbound -o wide
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pvc intentionally-unbound
```

Nếu API admission policy yêu cầu StorageClass cụ thể hoặc từ chối empty class, ghi nhận kết quả và **không vượt qua policy**.

### 13.4. Quan sát và rút kết luận chính xác

Đọc object:

```bash
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc intentionally-unbound \
  -o jsonpath='{.spec.storageClassName}{"\n"}{.status.phase}{"\n"}{.spec.volumeName}{"\n"}'

kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc intentionally-unbound -o yaml
```

Kỳ vọng:

- `spec.storageClassName` là chuỗi rỗng (JSONPath in dòng trống).
- `status.phase: Pending`.
- `spec.volumeName` chưa có.
- Events có thể báo không có PV phù hợp hoặc không có StorageClass; wording phụ thuộc control plane.

**Không kết luận “cluster không hỗ trợ PVC” từ ví dụ này:** bạn **cố ý** tạo claim không thể match. Mục tiêu là chứng minh default class không bị gán khi `storageClassName: ""`. Đây là **negative control**, không phải bài kiểm tra provisioning thành công.

### 13.5. Dọn PVC Pending

Vì claim này chưa bound và không provision backend theo thiết kế, có thể dọn **đúng object lab**:

```bash
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  delete pvc intentionally-unbound
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc
```

Nếu đã phát hiện PVC thực sự Bound với một PV (do preflight selector sai hoặc thay đổi ngoài dự kiến), **dừng cleanup này** và kiểm tra PV/reclaim/ownership trước khi xóa. Không giả định dữ liệu an toàn chỉ vì tên claim chứa `intentionally-unbound`.

## 14. Lab C (tùy chọn): dynamic provisioning với default StorageClass

**Chỉ làm khi có sự chấp thuận rõ ràng cho tạo 1Gi persistent volume** trên cluster lab. Có thể phát sinh disk, cloud charge, quota và dữ liệu còn tồn tại sau thử nghiệm. Nếu cluster không có default class hoặc nhiều default chưa được platform xác nhận, **bỏ qua Lab C**.

### 14.1. Kiểm tra default và reclaim policy

Trước khi ghi:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get storageclasses
kubectl --context=kind-lab-k8s get storageclasses -o yaml
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get resourcequotas,limitranges
```

Chọn đúng **một** default class được phê duyệt. Xác minh:

1. Provisioner và CSI driver được đội nền tảng hỗ trợ.
2. `volumeBindingMode`: `Immediate` hay `WaitForFirstConsumer`.
3. `reclaimPolicy` của PV mới và chi phí.
4. Class cho phép claim 1Gi, RWO/Filesystem trên cluster lab.
5. Capacity và quota đủ; không có policy cấm tạo volume mới.
6. Namespace `storage-binding-lab` vẫn thuộc bài, không dùng chung.

**Bài lab này cố ý không ghi `storageClassName`** để quan sát default assignment. Nếu nhóm nền tảng yêu cầu khai báo explicit class, không sửa yêu cầu an toàn; thay bằng bài tập suy luận hoặc một lab khác được phê duyệt riêng.

### 14.2. Tạo PVC không khai báo StorageClass

Lưu `pvc-default-class.yaml`:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: default-class-claim
  namespace: storage-binding-lab
  labels:
    lesson: binding-005
spec:
  volumeMode: Filesystem
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
```

Không có `storageClassName` trong manifest. Cluster có thể điền class mặc định trong object được lưu.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f pvc-default-class.yaml
kubectl --context=kind-lab-k8s apply \
  -f pvc-default-class.yaml
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc default-class-claim -o yaml
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pvc default-class-claim
```

Chú ý: server dry-run kiểm tra API/admission; nó **không chứng minh** provisioner đã cấp volume. Khi apply thật, quan sát `spec.storageClassName` đã được gán thành tên default. Nếu vẫn absent, kiểm tra admission/default controller và cấu hình cluster trước khi kết luận.

### 14.3. Diễn giải kết quả theo binding mode

| Quan sát | Nếu class `Immediate` | Nếu class `WaitForFirstConsumer` |
| --- | --- | --- |
| PVC Pending ngay sau tạo | Có thể đang provision/bind | Bình thường khi chưa có Pod consumer |
| Event `WaitForFirstConsumer` | Không điển hình cho Immediate | Phù hợp với WFFC |
| PVC Bound trước Pod | Có thể xảy ra | Không phải trạng thái bắt buộc trước consumer |
| ProvisioningFailed | Kiểm tra CSI/quota/permissions | Kiểm tra CSI/quota/topology và scheduler |
| Tạo consumer Pod | Kiểm tra attach/mount và node | Kích hoạt scheduler chọn node/topology và có thể provision/bind |

Không tự chuyển mode của StorageClass mặc định để xử lý một claim Pending; hãy xem Pod consumer và Events trước.

### 14.4. Tạo Pod consumer nhỏ để kích hoạt WFFC

Lưu `pod-default-consumer.yaml`:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: default-consumer
  namespace: storage-binding-lab
  labels:
    lesson: binding-005
spec:
  restartPolicy: Always
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "PVC consumer started"
          echo "lab-marker-005" > /data/marker.txt
          sleep 3600
      resources:
        requests:
          cpu: "20m"
          memory: "32Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: default-class-claim
```

Không khai báo `spec.nodeName`: để scheduler tham gia quy trình WFFC. Nếu cluster có taints, affinity hoặc policy khác, chỉnh **Pod lab** theo chính sách phê duyệt, không sửa nhãn/taints node dùng chung.

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server \
  -f pod-default-consumer.yaml
kubectl --context=kind-lab-k8s apply \
  -f pod-default-consumer.yaml

kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc default-class-claim -o wide
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pod default-consumer -o wide
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pvc default-class-claim
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pod default-consumer
```

Nếu CSI/backend/topology phù hợp, PVC có thể chuyển Bound và Pod chạy. Nếu vẫn Pending, xem `FailedScheduling`/provisioner Events, **không** đổi class hoặc xóa PV có dữ liệu của người khác.

### 14.5. Kiểm tra mount và marker (khi Pod đã Ready)

```bash
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  wait --for=condition=Ready pod/default-consumer --timeout=180s

kubectl --context=kind-lab-k8s -n storage-binding-lab \
  exec pod/default-consumer -- cat /data/marker.txt

kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc default-class-claim \
  -o jsonpath='{.spec.storageClassName}{"\n"}{.status.phase}{"\n"}{.spec.volumeName}{"\n"}'
```

Kỳ vọng `lab-marker-005` nếu volume được mount và lệnh startup ghi file thành công. Điều này chứng minh Pod test có thể ghi/đọc trong mount hiện tại, **chưa chứng minh** volume có backup, chịu mất zone hoặc được mã hóa theo yêu cầu nghiệp vụ.

Không cần xóa/tạo lại Pod để xác nhận binding; nếu muốn thử tính bền vững qua Pod recreation, chỉ làm trên PVC lab có owner/cost/cleanup đã rõ và sau khi xác minh dữ liệu hoàn toàn là thử nghiệm.

### 14.6. Cleanup phải xét reclaim policy

Trước khi dọn dynamic claim:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pod default-consumer
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pvc default-class-claim -o wide
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  describe pvc default-class-claim
```

Nếu PVC Bound, đọc `spec.volumeName` để tìm PV và kiểm tra `persistentVolumeReclaimPolicy` theo quyền được cấp. **Nếu không xác minh được reclaim/cost/owner, dừng ở bước đọc và báo đội nền tảng.**

Khi đã phê duyệt xóa **chính PVC lab** và backend:

```bash
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  delete pod default-consumer
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  delete pvc default-class-claim
```

Với `Delete`, backend volume có thể bị xóa **không khôi phục**; với `Retain`, PV/backend có thể tiếp tục tồn tại và cần người sở hữu xử lý để tránh chi phí. Không xóa PV trực tiếp hoặc gỡ finalizer để ép dọn nếu chưa hiểu CSI backend và không có quyền.

## 15. Những tình huống Pending và hướng chẩn đoán

### 15.1. Bảng chẩn đoán theo triệu chứng

| Hiện tượng | Nguồn cần đọc | Hướng xử lý |
| --- | --- | --- |
| PVC không có `storageClassName` và không có default | `get sc -o yaml`, PVC spec/events | Chọn class được phê duyệt cho PVC mới hoặc chuẩn bị PV tĩnh |
| PVC ghi `storageClassName: ""` | PVC spec, PV no-class | Cần PV không class phù hợp; default không tự cấp |
| PVC chỉ class không tồn tại | PVC spec, StorageClass list | Sửa manifest/source of truth, không kỳ vọng fallback |
| Có default nhưng PVC vẫn Pending | PVC selector, mode, Events, quota | Kiểm tra non-empty selector, WFFC, driver/quota |
| `WaitForFirstConsumer` khi chưa có Pod | StorageClass mode, PVC Events | Có thể bình thường; tạo consumer hợp lệ nếu được phép |
| Pod chỉ định `nodeName` với WFFC | Pod spec, PVC Pending | Không bypass scheduler; dùng selector/affinity |
| `ProvisioningFailed` | PVC Events, CSI controller/provisioner logs | Quota, credential, storage backend, size/topology |
| `ExternalProvisioning` kéo dài | CSI provisioner health, class.provisioner | Driver chưa sẵn sàng hoặc chờ xử lý |
| PV `Available` nhưng PVC không bind | Size, accessModes, volumeMode, class, selector, claimRef | Sửa mismatch đúng nguồn; không cưỡng ép volume đang dùng |
| PVC Bound nhưng Pod Pending | PV nodeAffinity, Pod affinity, taints, node capacity | Tìm node tương thích hoặc migration volume được duyệt |
| PVC Bound, Pod `ContainerCreating` | Pod Events, CSI attach/mount, volume permissions | Phân loại `FailedMount`/`FailedAttachVolume` |
| PVC `Lost` | PVC/PV UIDs, PV deletion/retention | Incident về dữ liệu, không xóa bừa claim |
| PVC xóa lâu ở `Terminating` | Pod còn dùng claim, finalizers | Kiểm tra PVC protection/consumer; không gỡ finalizer mù |
| PV `Released` sau xóa PVC | PV reclaim policy `Retain` | Đội storage xử lý dữ liệu, claimRef, ownership và cleanup |
| Lỗi ResourceQuota ngay lúc tạo | API admission errors, quota namespace | Đánh giá requests/limit và quyền, không đổi quota tùy tiện |
| Nhiều default class | Annotation + creationTimestamp | Kiểm tra policy platform; chỉ định class rõ trong manifests |
| Sau đổi default, PVC cũ vẫn class cũ | PVC Bound/spec.storageClassName | Dự kiến; migration dữ liệu là workflow khác |
| Một PVC dùng nhiều Pod bị multi-attach | Access mode, CSI/VolumeAttachment Events | Xem RWO/RWOP/RWX, vị trí node và thiết kế stateful |

### 15.2. Runbook chín bước

1. Ghi đúng cluster context, namespace, PVC name/UID và workload owner.
2. Đọc PVC `spec.storageClassName` — absent, `""` hay class cụ thể?
3. Đọc StorageClass list/default annotation, provisioner và binding mode.
4. Đọc `PVC.status.phase`, `spec.volumeName` và PVC Events theo thời gian.
5. Nếu static, đọc PV `capacity/accessModes/volumeMode/class/selector/claimRef`.
6. Nếu dynamic, kiểm tra CSI driver/provisioner, quota, `allowedTopologies`, storage backend theo quyền.
7. Nếu WFFC, tìm consumer Pod và scheduling conditions; tránh `nodeName`.
8. Nếu PVC Bound mà Pod lỗi, điều tra attach/mount, PV node affinity và Node/Pod placement.
9. Sửa source of truth có rollback, theo dõi Bound/Pod Ready và **không** xóa PV/PVC nếu chưa xác minh dữ liệu.

### 15.3. Lệnh chỉ đọc với tên ví dụ

```bash
kubectl config current-context
kubectl get sc -o yaml
kubectl -n storage-binding-lab get pvc -o wide
kubectl -n storage-binding-lab describe pvc default-class-claim
kubectl -n storage-binding-lab describe pod default-consumer
kubectl -n storage-binding-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Nếu chưa chạy Lab C, `default-class-claim`/`default-consumer` sẽ `NotFound`; thay bằng object đã tồn tại và được phép chẩn đoán. Không tạo một volume mới trên production chỉ để chạy lại lệnh.

## 16. Quy trình vận hành chọn StorageClass an toàn

### 16.1. Bắt đầu từ contract dữ liệu

Trước khi để PVC dùng default hay class tường minh, xác định:

- Workload stateless, cache có thể bỏ hay dữ liệu cần giữ?
- Capacity ban đầu, resize, IOPS/throughput và traffic pattern?
- Số Pod/node cần mount, access mode/volume mode?
- RPO/RTO, snapshot/backup, replication/multi-zone?
- Topology của compute pool và StorageClass CSI?
- Reclaim policy, xóa theo Helm/GitOps/StatefulSet và data retention?
- Encryption, compliance, owner và chi phí dự kiến?
- Quota namespace/cloud và giới hạn attach của node?
- Cần WFFC để phối hợp scheduling hay volume có thể cấp ngay?
- Ai được phép thay default StorageClass và khi nào?

### 16.2. Khi nào dùng default và khi nào explicit class?

| Bối cảnh | Khuyến nghị |
| --- | --- |
| Lab tạm chấp nhận backend chuẩn của cluster | Có thể bỏ class **sau khi đọc default/reclaim/cost** |
| Production database với yêu cầu IOPS/encryption | Chọn StorageClass rõ tên qua cấu hình môi trường |
| Static PV do storage admin chuẩn bị, không class | Dùng `storageClassName: ""` và matching/prebind khi phù hợp |
| StorageClass zonal với Pod affinity phức tạp | Ưu tiên nghiên cứu WFFC và CSI topology |
| Không có default hoặc nhiều default chưa được phê duyệt | Không dựa vào implicit class; phối hợp platform |
| Migration dữ liệu từ class A sang B | Quy trình snapshot/replication/copy, không chỉ sửa default |
| App cần RWX trên nhiều node | Xác nhận backend/CSI thực sự hỗ trợ RWX và consistency |
| Muốn không phát sinh disk trong bài học | Dùng lab no-class có selector không match và cleanup |

### 16.3. GitOps và Helm

Trong templates, đừng vô tình biến ý định “không chỉ định class” thành “explicit empty” hoặc ngược lại:

```yaml
# A: Không có field -> được default khi cluster có class mặc định
spec:
  accessModes: ["ReadWriteOnce"]

# B: Field tường minh rỗng -> không nhận default
spec:
  storageClassName: ""
  accessModes: ["ReadWriteOnce"]

# C: Explicit class -> ổn định lựa chọn giữa các cluster nếu class có thật
spec:
  storageClassName: approved-encrypted-ssd
  accessModes: ["ReadWriteOnce"]
```

Đây là ba đoạn trích `spec` để đối chiếu, **không phải manifest PVC hoàn chỉnh**. Template engine có thể render null/empty/omit khác nhau; luôn xem **manifest đã render** và object sau admission.

Đổi class trên PVC đang Bound thường không phải phép đổi backend trực tiếp; không thiết kế migration bằng `kubectl patch pvc ... storageClassName=...`. Cần kế hoạch dữ liệu riêng, volume mới và chuyển workload an toàn.

### 16.4. Trước khi thay default cấp cluster

Đội nền tảng nên:

1. Inventory tất cả StorageClass, default annotations và PVC không khai báo class.
2. Kiểm tra retroactive default behavior và các PVC Pending có thể được gán class sau thay đổi.
3. Xác minh quota, cost, encryption, topology và reclaim của class mới.
4. Đánh giá workload tự tạo PVC: StatefulSet volumeClaimTemplates, Helm, operators.
5. Thử trên môi trường staging và đo provisioning/attach latency.
6. Thông báo owners, chuẩn bị rollback/monitoring.
7. Thay đổi có phê duyệt, quan sát PVC mới được provision đúng class.
8. Không tự động thay class/dữ liệu của PVC đã Bound.

## 17. Cleanup namespace lab và kiểm tra hậu quả

Sau Lab B, PVC `intentionally-unbound` phải đã được xóa. Sau Lab C, xác nhận Pod đã xóa và PVC `default-class-claim` đã được xử lý theo reclaim policy bằng quyền được cấp.

Kiểm tra lại:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s -n storage-binding-lab \
  get pods,pvc
kubectl --context=kind-lab-k8s get namespace storage-binding-lab
```

**Chỉ xóa namespace khi** được tạo riêng cho bài, không có tài nguyên/dữ liệu của người khác và đã xác nhận trạng thái PV/backend của Lab C:

```bash
kubectl --context=kind-lab-k8s delete namespace storage-binding-lab
```

Xóa namespace sẽ xóa **mọi tài nguyên namespaced** bên trong, bao gồm PVC chưa được dọn; điều này có thể kích hoạt reclaim/xóa volume. Nếu namespace dùng chung, không xóa namespace; chỉ dọn resource bài học đã được xác minh quyền sở hữu.

**Không xóa StorageClass, PV, CSIDriver, VolumeAttachment hoặc gỡ finalizer** chỉ vì namespace còn Pending/Terminating; vấn đề persistent data cần đội nền tảng xử lý theo runbook.

## 18. Bài tập tình huống

### Bài 1 — Absent khác explicit empty

Cùng một cluster có default StorageClass `standard`. PVC A không ghi `storageClassName`; PVC B ghi `storageClassName: ""`. Dự đoán class mà mỗi claim nhận, cách binder/provisioner xử lý và tình huống nào có thể khiến B Pending.

### Bài 2 — Hai default StorageClass

Cluster có `standard-a` và `standard-b` đều đánh dấu default; `standard-b` được tạo sau. Một PVC mới không khai báo class có thể nhận class nào theo hành vi Kubernetes hiện hành? Vì sao production vẫn không nên dựa vào tình trạng nhiều default?

### Bài 3 — Default được tạo sau PVC

Lúc 09:00 cluster chưa có StorageClass mặc định. PVC X không khai báo class và Pending; PVC Y khai báo `storageClassName: ""`. Lúc 10:00 đội nền tảng đánh dấu một class là default. PVC nào có thể được retroactively assigned? Điều gì còn phụ thuộc driver/binding mode?

### Bài 4 — PVC Bound, Pod không schedule

PV Bound vào PVC nhưng `PV.spec.nodeAffinity` chỉ cho `zone-a`. Pod có required node affinity `zone-b`. Tại sao `PVC.status.phase=Bound` không đảm bảo Pod chạy? Đề xuất phương án không làm mất dữ liệu.

### Bài 5 — Immediate và WFFC

Với storage zonal, hãy vẽ sự khác nhau giữa cấp volume theo `Immediate` và `WaitForFirstConsumer`. Nếu PVC WFFC Pending khi chưa có consumer Pod, có phải provisioning đã hỏng không?

### Bài 6 — Pre-binding và mismatch

Admin pre-bind PVC yêu cầu 10Gi vào PV chỉ có 5Gi, hoặc class khác. Control plane có bỏ qua mọi matching rule vì `spec.volumeName` không? Nêu những kiểm tra còn áp dụng và nguy cơ nodeAffinity mismatch.

### Bài 7 — PVC có selector

PVC có `selector.matchLabels: {team: payments}`, nhưng không có PV phù hợp. Cluster có default CSI class đang khỏe. Vì sao PVC vẫn có thể Pending thay vì dynamic provision?

### Bài 8 — Access mode và multi-attach

Hai replica chạy ở hai node cùng mount một PVC RWO. Một replica báo multi-attach. RWO có nghĩa chỉ một Pod hay một node được phép mount read-write theo semantics? So sánh RWOP/RWX khi storage driver hỗ trợ và đề xuất cách thiết kế dữ liệu.

### Bài 9 — Xóa PVC có dữ liệu

Một StatefulSet bị xóa; PVC cũ vẫn Bound với PV. Bạn muốn dọn nhanh để giảm chi phí. Liệt kê những điều phải kiểm tra trước khi xóa PVC và ý nghĩa `Delete`/`Retain`/finalizers đối với backend volume.

### Bài 10 — Di chuyển sang class khác

Đội vận hành muốn chuyển PostgreSQL PVC từ class `standard-hdd` sang `premium-ssd`. Họ đề nghị đổi annotation default và patch `spec.storageClassName`. Vì sao cách này không migration volume? Hãy vạch ra các bước snapshot/replication/migration/rollback ở cấp tổng quan.

### Bài 11 — Chẩn đoán Pending

Cho ba trường hợp:

- PVC không có class, không có default, `Pending`.
- PVC WFFC có Event `WaitForFirstConsumer`, chưa có Pod.
- PVC Immediate có Event `ProvisioningFailed` liên quan quota.

Với mỗi trường hợp, nêu lệnh/nguồn kiểm tra, nguyên nhân chính, việc nên/không nên làm tiếp.

### Bài 12 — Thiết kế lab không phát sinh cloud disk

Bạn muốn chứng minh explicit empty không dùng default class. Hãy viết manifest PVC có `storageClassName: ""` và selector không match, preflight kiểm tra PV labels, dự đoán phase, Events và cách cleanup mà không đụng PV cluster-scoped.

### Bài 13 — Điều kiện xác nhận dynamic provisioning

Một PVC dynamic báo `Bound`. Những bằng chứng bổ sung nào cần trước khi tuyên bố ứng dụng đã dùng persistent storage thành công? Xem Pod nodeName, CSI attach/mount, marker file, readiness, PV reclaim policy và backup.

### Bài 14 — ADR về default StorageClass

Viết Architecture Decision Record ngắn gồm: storage requirements, lựa chọn default/explicit/no-class, binding mode, topology, CSI, access mode, reclaim, encryption, chi phí, quotas, recovery plan, monitoring, rollback và tác động retroactive khi thay default.

## 19. Ghi nhớ trọng tâm và tài liệu tham khảo

- **PVC là yêu cầu**, PV là volume cụ thể, StorageClass mô tả cách cấp phát. Binding là PVC↔PV, **không** tự chứng minh Pod đã mount/ứng dụng Ready.
- **Static provisioning** ghép claim với PV có sẵn; **dynamic provisioning** dùng StorageClass/provisioner tạo PV/backend theo yêu cầu khi điều kiện cho phép.
- **Bỏ `storageClassName` khác `storageClassName: ""`**. Bỏ field có thể nhận default; explicit empty ngăn gán default và yêu cầu PV no-class phù hợp.
- **Chỉ định class tường minh** giúp kiểm soát chọn backend; class sai/không tồn tại không tự fallback sang default khác.
- **Default class dùng annotation `storageclass.kubernetes.io/is-default-class: "true"`**, không dựa vào tên class.
- **Có thể có nhiều default**; hành vi chọn default dựa trên class mặc định được tạo gần nhất, nhưng đây là tình trạng cần platform khắc phục để tránh khó dự đoán.
- **Retroactive default assignment** có thể tác động PVC chưa khai báo class khi default xuất hiện sau; không tác động explicit `""` và không tự di chuyển volume đã Bound.
- **Immediate** cấp/bind trước khi biết Pod placement; **WFFC** phối hợp scheduler, hữu ích với storage zonal/local. PVC Pending chưa có consumer trong WFFC có thể là bình thường.
- **Không gán `spec.nodeName`** cho Pod WFFC để ép schedule; dùng nodeSelector/nodeAffinity để scheduler chọn topology.
- **PV Bound không bảo đảm attach/mount**, cũng không bảo đảm RPO/RTO/backup. Kiểm tra Pod Events, CSI và readiness.
- **ReclaimPolicy cực kỳ quan trọng:** xóa PVC có thể xóa backend với `Delete`; `Retain` giữ dữ liệu và cần xử lý thủ công.
- **Vận hành an toàn:** đọc StorageClass/default/quota/reclaim trước khi tạo volume, tách lab không cấp đĩa với lab dynamic có phê duyệt, theo dõi Events và dọn đúng namespace.

### Tài liệu tham khảo

- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Dynamic Volume Provisioning](https://kubernetes.io/docs/concepts/storage/dynamic-provisioning/)
- [Kubernetes — Persistent Volumes: Binding](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#binding)
- [Kubernetes — Persistent Volumes: Pre-binding](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#reserving-a-persistentvolume)
- [Kubernetes — Retroactive Default StorageClass Assignment](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#retroactive-default-storageclass-assignment)
- [Kubernetes — StorageClass Volume Binding Mode](https://kubernetes.io/docs/concepts/storage/storage-classes/#volume-binding-mode)
- [Kubernetes — CSI Volumes](https://kubernetes.io/docs/concepts/storage/volumes/#csi)
- [Kubernetes — Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Resource Quotas](https://kubernetes.io/docs/concepts/policy/resource-quotas/)
- [Kubernetes — Configure a Pod to Use a PersistentVolume](https://kubernetes.io/docs/tasks/configure-pod-container/configure-persistent-volume-storage/)
