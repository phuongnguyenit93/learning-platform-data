# Volume snapshot, clone và các thành phần bổ sung cần thiết

Một ứng dụng Kubernetes lưu dữ liệu trong **PersistentVolumeClaim (PVC)** có thể giữ dữ liệu qua lần thay thế Pod, nhưng điều đó không tự tạo **bản sao tại một thời điểm**, **điểm khôi phục** hoặc **bản sao độc lập để kiểm thử**. Khi cần phục hồi sau lỗi thao tác, tạo môi trường thử nghiệm từ dữ liệu mẫu, thực hiện migration hoặc rút ngắn thời gian tạo volume, hai cơ chế thường được xem xét là **CSI Volume Snapshot** và **PVC Volume Cloning**.

Hai cơ chế này khác nhau về API, vòng đời và mục đích. **Snapshot** ghi nhận một trạng thái dữ liệu tại thời điểm logic do hệ thống lưu trữ quản lý và có thể dùng làm nguồn tạo PVC mới. **Clone** dùng một PVC hiện có làm nguồn để cấp phát PVC khác. Cả hai **chỉ hoạt động nếu CSI driver, controller và các thành phần liên quan thực sự hỗ trợ**; không phải cứ có Kubernetes, PVC hoặc StorageClass thì chức năng này sẽ sẵn sàng.

Trong chương **Lưu trữ bền vững** của mô-đun **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**, bài học kết nối storage với Pod, StatefulSet, scheduling, networking, RBAC, autoscaling, giám sát và khắc phục sự cố workload theo **trạng thái mong muốn và nguyên tắc vận hành an toàn**. Trọng tâm là biết **khi nào cần snapshot, khi nào cần clone, cần cài những gì, cách kiểm chứng kết quả và các giới hạn về dữ liệu**.

**Sau bài học, bạn có thể:**

- Phân biệt **PVC/PV, VolumeSnapshot, VolumeSnapshotContent, VolumeSnapshotClass** và các thành phần CSI tương ứng.
- Giải thích vì sao **snapshot CRD, snapshot-controller, CSI external-snapshotter sidecar và driver hỗ trợ** là những điều kiện khác nhau.
- Tạo snapshot từ PVC, theo dõi `readyToUse`, sau đó tạo PVC mới từ snapshot.
- Clone một PVC sang PVC khác qua `spec.dataSource` và hiểu giới hạn namespace, StorageClass, volume mode, size và quyền truy cập.
- Phân biệt **crash-consistent**, **application-consistent**, snapshot storage-native, backup tách failure domain và kế hoạch restore thực tế.
- Xử lý đúng `deletionPolicy: Delete/Retain`, quyền tạo snapshot/clone, mã hóa và rủi ro sao chép dữ liệu nhạy cảm.
- Thực hành quy trình **PVC nguồn → snapshot → PVC khôi phục** và **PVC nguồn → PVC clone** trong namespace lab khi cluster đã có CSI capability.
- Đọc Events, status và controller logs để tìm lỗi provision/snapshot/restore/clone mà không tự chỉnh storage backend sản xuất.

## 1. Phân biệt PV/PVC, snapshot, clone và backup

### 1.1. PVC/PV là nơi ứng dụng dùng storage

Một **PersistentVolumeClaim** thể hiện yêu cầu storage của workload, ví dụ dung lượng 10Gi, access mode và StorageClass. PVC được bind tới PersistentVolume tương ứng, có thể được cấp phát động bởi CSI provisioner.

```text
StatefulSet / Pod
      │ mount
      ▼
PVC data-orders-0
      │ bound
      ▼
PV pvc-...
      │ volumeHandle / CSI
      ▼
Storage backend (disk, network storage, block/file system...)
```

Pod bị thay thế **không nhất thiết** làm PVC mất dữ liệu, nhưng muốn ứng dụng hoạt động trên node mới còn phụ thuộc loại storage, AccessModes, CSI attach/mount, topology và độ khỏe của backend. PVC/PV là cơ chế **sử dụng dữ liệu sống**, không phải lịch sử nhiều phiên bản dữ liệu.

### 1.2. Snapshot là một điểm trạng thái của volume

Volume snapshot được tạo từ một PVC có sẵn, qua CSI driver hỗ trợ, và có thể đại diện cho một **point-in-time copy** do storage backend quản lý.

```text
PVC nguồn ──────→ VolumeSnapshot
                     │
                     ▼
             VolumeSnapshotContent
                     │ CSI snapshotHandle
                     ▼
             Snapshot ở storage backend
                     │
                     ▼
             PVC khôi phục (mới)
```

**Snapshot không phải một folder mà bạn có thể trực tiếp mount giống PVC.** Trong mô hình Kubernetes CSI chuẩn, để sử dụng dữ liệu từ snapshot, bạn thường **tạo PVC mới** có `dataSource` trỏ tới `VolumeSnapshot`, rồi mount PVC đó vào Pod.

### 1.3. Clone là PVC mới từ PVC có sẵn

```text
PVC nguồn (Bound) ── CSI clone ──> PVC clone (Bound)
                                        │
                                        ▼
                                    Pod thử nghiệm
```

Clone không cần tạo `VolumeSnapshot` object riêng trước. CSI provisioner/driver thực hiện cấp phát volume mới từ **PVC nguồn**, theo khả năng backend.

### 1.4. Backup không đồng nghĩa snapshot

| Cơ chế | Mục đích phổ biến | Giới hạn nổi bật |
| --- | --- | --- |
| PVC/PV đang dùng | Dữ liệu hoạt động của ứng dụng | Không lưu lịch sử, không tự bảo vệ khỏi xóa nhầm dữ liệu |
| CSI VolumeSnapshot | Điểm phục hồi ngắn hạn, copy-on-write/storage-native theo backend | Có thể nằm **cùng failure domain**, phụ thuộc controller/driver/backend |
| PVC clone | Volume mới để kiểm thử, phân nhánh môi trường, migration | Không tự lưu lịch sử hay bảo đảm độc lập vật lý ở mọi backend |
| Backup | Bản dữ liệu được quản lý để phục hồi theo RPO/RTO, có thể lưu xa/khác hệ thống | Phải có công cụ, retention, encryption, restore test và quản trị riêng |
| Application dump/export | Bản dữ liệu theo logic ứng dụng, ví dụ database dump | Tốc độ/độ nhất quán/schema phụ thuộc ứng dụng; cần lưu bền vững |

**Snapshot nhanh không nhất thiết là backup an toàn.** Nếu snapshot nằm cùng hệ thống lưu trữ với volume nguồn, sự cố ở storage backend có thể ảnh hưởng cả hai. Snapshot có thể tham chiếu block dùng chung hoặc phụ thuộc metadata backend; phải đọc cam kết của nhà cung cấp.

## 2. Kiến trúc CSI snapshot và các thành phần bổ sung

Kubernetes dùng **Container Storage Interface (CSI)** để điều phối storage qua driver. Snapshot là một tập resource và controller bổ sung; **có CSI driver để mount PVC chưa chắc đã đủ để snapshot**.

```mermaid
flowchart TD
    U["Người dùng / GitOps"] --> VS["VolumeSnapshot (namespaced)"]
    VS --> SC["Snapshot controller + CRDs"]
    SC --> VSC["VolumeSnapshotContent (cluster-scoped)"]
    VSC --> ES["CSI external-snapshotter sidecar"]
    ES --> DRIVER["CSI driver (CreateSnapshot/DeleteSnapshot)"]
    DRIVER --> STORE["Storage backend / snapshot vật lý"]
    CL["VolumeSnapshotClass (cluster-scoped)"] -. "driver + chính sách xóa" .-> SC
    REST["PVC mới từ VolumeSnapshot"] --> PROV["CSI external-provisioner"]
    PROV --> DRIVER
    STORE -. "Dữ liệu nguồn cho restore" .-> DRIVER
```

Sơ đồ thể hiện **các trách nhiệm logic**. Triển khai thực tế có thể dùng controller được quản lý bởi cloud provider hoặc CSI distribution với cách đóng gói khác nhau; cần xác định thành phần nào do nhà cung cấp cluster cài và vận hành.

### 2.1. Bảng thành phần bắt buộc và vai trò

| Thành phần | Scope/vị trí | Vai trò |
| --- | --- | --- |
| `VolumeSnapshot` CRD/object | **Namespaced** | Người dùng yêu cầu snapshot của một PVC hoặc tham chiếu snapshot content có sẵn |
| `VolumeSnapshotContent` CRD/object | **Cluster-scoped** | Liên kết Snapshot object với snapshot thực của CSI/storage backend |
| `VolumeSnapshotClass` CRD/object | **Cluster-scoped** | Chọn CSI driver, tham số class và `deletionPolicy` |
| Snapshot controller | Thành phần control plane bổ sung | Watch và quản lý binding/lifecycle của VolumeSnapshot/Content |
| CSI `external-snapshotter` sidecar | Gắn với CSI controller deployment | Gọi giao diện CSI tạo/xóa/kiểm tra snapshot qua driver |
| CSI driver | Vendor/open-source driver tương ứng | Tạo snapshot/clone, quản lý backend, hỗ trợ restore |
| CSI `external-provisioner` | Sidecar provision PVC/PV | Cấp volume PVC mới, gồm PVC restore hoặc clone khi được hỗ trợ |
| StorageClass | Cluster-scoped | Chỉ định CSI provisioner và thông số volume mới |
| PV/PVC | PV cluster-scoped, PVC namespaced | Nguồn snapshot/clone và đích restore/clone |
| Validation/admission và RBAC | Nền tảng | Kiểm soát schema, quyền, policy và ngăn thao tác trái phép |

**Lưu ý về webhook:** snapshot validation webhook có thể được cài để xác thực thêm các quy tắc; cách đóng gói/khả dụng tùy phiên bản distribution. **Không gộp nó với snapshot-controller hoặc coi mọi cluster bắt buộc có cùng một tên Pod webhook**.

### 2.2. Không phải resource có sẵn trên cluster Kubernetes mới

Các object `VolumeSnapshot`, `VolumeSnapshotContent` và `VolumeSnapshotClass` thuộc API group `snapshot.storage.k8s.io`, **không phải mặc định có mặt trên mọi cluster Kubernetes**.

Kiểm tra bằng lệnh chỉ đọc:

```bash
kubectl api-resources --api-group=snapshot.storage.k8s.io
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get storageclasses.storage.k8s.io
```

Nếu lệnh đầu không có resource snapshot, **đừng chỉ tạo manifest VolumeSnapshot rồi kỳ vọng API hiểu**. Cần nhóm nền tảng xác nhận CRD/controller/driver và phiên bản phù hợp. Không tự cài CRD/snapshot-controller trên production để làm lab.

### 2.3. Driver hỗ trợ snapshot và clone là hai capability riêng

CSI specification có các RPC/capability liên quan, ví dụ `CreateSnapshot`/`DeleteSnapshot`, `CreateVolume` với volume content source, và các tính năng controller khác. Driver có thể hỗ trợ:

- PVC provisioning nhưng **không snapshot**.
- Snapshot nhưng không hỗ trợ **PVC cloning**.
- Clone chỉ trong một topology/volume mode nhất định.
- Snapshot với điều kiện backend, quota, region hoặc StorageClass riêng.

**Việc có StorageClass `provisioner: driver.example.com` không phải bằng chứng driver đã implement snapshot/clone.** Phải dựa vào capability matrix của CSI driver đúng phiên bản và thử trong sandbox.

## 3. Ba resource của CSI VolumeSnapshot

### 3.1. `VolumeSnapshot`: yêu cầu trong namespace ứng dụng

Ví dụ:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: orders-before-upgrade
  namespace: orders
spec:
  volumeSnapshotClassName: approved-snapshot-class
  source:
    persistentVolumeClaimName: orders-data
```

Ý nghĩa:

- `metadata.namespace: orders`: snapshot object được tạo trong namespace `orders`.
- `source.persistentVolumeClaimName: orders-data`: PVC nguồn **cùng namespace**.
- `volumeSnapshotClassName`: chọn class có CSI driver phù hợp với volume nguồn.
- Không có `spec.storageClassName` trên VolumeSnapshot; StorageClass thuộc PVC/PV.

Các tên chỉ để minh họa, **không áp dụng nếu object/class không tồn tại**. Đây là **dynamic snapshot** từ PVC hiện có.

### 3.2. `VolumeSnapshotClass`: chính sách của nền tảng

Ví dụ cấu trúc:

```yaml
# Chỉ minh họa; CSI driver name phải là driver được cài thực.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotClass
metadata:
  name: approved-snapshot-class
driver: csi.example.com
deletionPolicy: Delete
parameters: {}
```

`VolumeSnapshotClass` **cấp cluster**, nên thường do đội nền tảng/storage quản lý. `driver` phải khớp CSI driver xử lý PV nguồn; `parameters` nếu có là tham số riêng của driver.

Hai lựa chọn xóa quan trọng:

| `deletionPolicy` | Hành vi dự kiến khi xóa VolumeSnapshot | Rủi ro/đòi hỏi vận hành |
| --- | --- | --- |
| `Delete` | Snapshot controller/sidecar phối hợp xóa VolumeSnapshotContent và snapshot backend được quản lý theo policy | **Dữ liệu điểm khôi phục có thể mất**, phải rõ retention trước khi xóa |
| `Retain` | Giữ VolumeSnapshotContent/snapshot backend khi VolumeSnapshot bị xóa theo lifecycle | Có thể **tồn lưu chi phí/dữ liệu nhạy cảm**, cần quy trình ownership và dọn thủ công |

`deletionPolicy` của **VolumeSnapshotContent** là yếu tố quyết định lifecycle của backend snapshot. Nó **khác** với `persistentVolumeReclaimPolicy` của PV. Một class `Retain` không phải cơ chế backup hoàn chỉnh, còn `Delete` không được dùng trong retention policy không có kiểm soát.

### 3.3. `VolumeSnapshotContent`: liên kết snapshot với backend

Snapshot controller thường tạo/bind một VolumeSnapshotContent khi xử lý dynamic VolumeSnapshot.

```yaml
# Minh họa ý tưởng static snapshot; KHÔNG apply.
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotContent
metadata:
  name: existing-snapshot-content
spec:
  deletionPolicy: Retain
  driver: csi.example.com
  source:
    snapshotHandle: EXISTING_BACKEND_SNAPSHOT_HANDLE
  volumeSnapshotRef:
    name: existing-point
    namespace: orders
```

Ví dụ này mô tả **static/pre-provisioned snapshot**: đã có một snapshot backend và biết handle do CSI driver quản lý. Không được tự bịa `snapshotHandle`, vì nó là định danh snapshot thực ở storage backend; thông tin handle còn có thể được coi là nhạy cảm trong một số hạ tầng.

Với **dynamic snapshot**, ứng dụng bình thường **không nên tự tạo hoặc sửa VolumeSnapshotContent** để “chữa lỗi binding”. Nó là đối tượng cluster-scoped và cần quyền nền tảng; thay đổi sai có thể dẫn đến mất dữ liệu hoặc lẫn snapshot giữa tenant.

### 3.4. Hai kiểu cung cấp snapshot

| Kiểu | Người dùng khai báo | Nguồn nội dung |
| --- | --- | --- |
| **Dynamic provisioning** | VolumeSnapshot trỏ `persistentVolumeClaimName` và class | CSI driver tạo snapshot backend, controller liên kết Content |
| **Static provisioning** | VolumeSnapshot/VolumeSnapshotContent liên kết snapshot backend đã tồn tại | CSI snapshot handle có thật, được nền tảng chuẩn bị đúng |

Trong học tập và GitOps ứng dụng, **dynamic snapshot trên PVC do mình sở hữu** thường dễ quản lý hơn. Static provisioning cần quyền và kiến thức backend cao hơn, không nên tùy tiện thao tác.

## 4. Luồng tạo snapshot và cách đọc trạng thái

### 4.1. Đường xử lý chính

```mermaid
sequenceDiagram
    participant U as User / CI
    participant A as API server
    participant C as Snapshot controller
    participant S as CSI snapshotter sidecar
    participant D as CSI driver / backend
    U->>A: Create VolumeSnapshot (source PVC)
    A-->>C: Watch VolumeSnapshot
    C->>A: Xác định/bind VolumeSnapshotContent
    S->>D: CreateSnapshot(volumeHandle, params)
    D-->>S: Snapshot ID / status
    S->>A: Cập nhật VolumeSnapshotContent status
    C->>A: Cập nhật VolumeSnapshot status, readyToUse
    U->>A: Read status, Event và Content binding
```

Sơ đồ là mô hình logic; controller thực tế hoạt động **bất đồng bộ**. Trạng thái PVC hoặc volume backend có thể mất thời gian hội tụ, và các bước tạo snapshot có thể bị retry nếu driver/storage tạm thời không sẵn sàng.

### 4.2. Các trường status nên xem

```bash
kubectl -n orders get volumesnapshots.snapshot.storage.k8s.io
kubectl -n orders get volumesnapshot orders-before-upgrade -o yaml
kubectl -n orders describe volumesnapshot orders-before-upgrade
```

Trong `status`:

| Trường | Ý nghĩa |
| --- | --- |
| `readyToUse` | Snapshot được controller/driver báo sẵn sàng dùng làm nguồn restore |
| `boundVolumeSnapshotContentName` | Tên VolumeSnapshotContent được bind |
| `creationTime` | Thời điểm tạo snapshot backend được công bố, nếu có |
| `restoreSize` | Kích thước cần xem xét khi khôi phục PVC |
| `error` | Thông tin lỗi snapshot từ controller/driver nếu có |

Một số trường có thể **chưa xuất hiện** trong lúc provisioning hoặc tùy khả năng driver. Không kết luận “snapshot hỏng” chỉ vì `readyToUse` chưa có ngay sau `kubectl apply`.

### 4.3. `readyToUse=True` chưa phải xác nhận dữ liệu ứng dụng đúng

Nó chứng minh snapshot được **báo có thể dùng để khôi phục** theo trạng thái lưu trữ. Nó **không tự xác nhận**:

- Database đã flush mọi transaction xuống volume.
- Dữ liệu trên nhiều PVC được chụp **cùng một thời điểm logic**.
- File system không có corruption hoặc ứng dụng khởi động được sau restore.
- Snapshot đã được copy ra vùng storage độc lập và tồn tại khi backend chính hỏng.
- Dữ liệu đáp ứng tiêu chí bảo mật, mã hóa và retention của tổ chức.

Chỉ việc tạo được VolumeSnapshot object **không phải một buổi diễn tập disaster recovery thành công**. Phải tạo PVC restore và kiểm tra dữ liệu/ứng dụng thật.

## 5. Tính nhất quán: crash-consistent và application-consistent

Đây là vấn đề quan trọng nhất khi dùng snapshot cho database hoặc workload có nhiều file liên quan.

### 5.1. Snapshot ở mức block/storage không hiểu logic ứng dụng

Một CSI snapshot thông thường có thể cung cấp trạng thái tương tự thời điểm hệ thống đột ngột ngừng nguồn/tiến trình, tùy backend. Đó là mức **crash-consistency** hoặc các bảo đảm cụ thể mà storage provider công bố.

Ví dụ database có các hoạt động:

```text
12:00:00.100  App nhận giao dịch
12:00:00.120  Ghi vào buffer/cache trong process
12:00:00.150  WAL/log có thể chưa fsync
12:00:00.170  Storage snapshot được thực hiện
12:00:00.200  Ứng dụng flush dữ liệu
```

Một snapshot được tạo giữa các bước có thể **không chứa dữ liệu chỉ còn trong bộ nhớ**, dù ứng dụng đã trả một thông báo thành công theo cơ chế riêng. Khả năng recovery còn phụ thuộc WAL, fsync semantics, filesystem và transactional guarantees của DB.

**Không khẳng định mọi snapshot đều crash-consistent tuyệt đối**: độ nhất quán thực tế có thể khác theo driver, filesystem, volume layout và cách ứng dụng ghi. Phải đọc tài liệu của CSI/storage backend.

### 5.2. Application-consistent snapshot cần phối hợp

Một quy trình thông dụng:

1. Đặt ứng dụng vào chế độ **quiesce** hoặc tạm dừng những thao tác ghi cần thiết.
2. Flush dữ liệu, checkpoint hoặc dùng API backup của database.
3. Kiểm tra transaction/replication state và trạng thái ổn định đủ để snapshot.
4. Tạo snapshot/nhóm snapshot theo phương án phù hợp.
5. Xác nhận snapshot backend đã đạt điều kiện cần thiết trước khi tiếp tục.
6. **Resume ghi trong finally/rollback path**, không để ứng dụng bị freeze vô hạn khi snapshot thất bại.
7. Khôi phục snapshot vào môi trường test và chạy kiểm tra dữ liệu/ứng dụng.

Với hệ thống có giao dịch liên tục, một số cơ sở dữ liệu có cơ chế **online backup**, WAL archival, incremental backup hoặc snapshot orchestration riêng cho tính nhất quán. Không tự dùng lệnh `fsfreeze`/kill database production theo hướng dẫn chung; cần runbook do chủ sở hữu database và storage phê duyệt.

### 5.3. Nhiều PVC không tự có snapshot nguyên tử

Một database có thể có PVC riêng cho data, WAL và metadata. Tạo ba `VolumeSnapshot` lần lượt **không đảm bảo tất cả cùng một thời điểm logic**. Nếu cần application consistency xuyên nhiều volume:

- Dùng backup protocol của database.
- Dùng volume group snapshot chỉ khi **cluster, CRD, CSI driver và storage backend thực sự hỗ trợ** feature tương ứng.
- Hoặc phối hợp quiesce/flush/restore theo runbook ứng dụng.

**VolumeGroupSnapshot là khả năng bổ sung**, không được mặc định có mặt chỉ vì `VolumeSnapshot` được hỗ trợ.

### 5.4. Không chỉ kiểm tra file tồn tại

Một restore test đúng cho dữ liệu quan trọng có thể cần:

- Chạy kiểm tra integrity/checksum hoặc database consistency checks.
- Khởi động ứng dụng ở môi trường cô lập.
- Kiểm tra schema version, migration state, WAL replay và dữ liệu nghiệp vụ mẫu.
- Đo thời gian từ yêu cầu restore đến ứng dụng phục vụ được (**RTO thực tế**).
- Đối chiếu điểm dữ liệu cuối cùng khôi phục được với mục tiêu **RPO**.

Một snapshot có `readyToUse=True` nhưng database không thể khởi động **không đáp ứng mục tiêu phục hồi**.

## 6. Khôi phục snapshot: tạo PVC mới từ `VolumeSnapshot`

Đây là thao tác **restore vào PVC mới**, không phải tự động ghi đè PVC đang được application sử dụng.

Ví dụ một PVC đích:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-restore
  namespace: orders
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: approved-csi-sc
  resources:
    requests:
      storage: 10Gi
  dataSource:
    name: orders-before-upgrade
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

**Luồng xử lý:**

1. VolumeSnapshot nguồn phải tồn tại, thuộc namespace phù hợp và được reported ready khi cần sử dụng.
2. CSI external-provisioner quan sát PVC mới có `dataSource` loại `VolumeSnapshot`.
3. Driver/storage backend tạo volume đích từ snapshot được tham chiếu.
4. PVC đích được bind tới PV mới.
5. Pod mount PVC đích và thực hiện **kiểm tra nội dung/khởi động ứng dụng**.

### 6.1. Điều kiện tương thích cần kiểm tra

- `storageClassName` của PVC đích phải sử dụng **provisioner/CSI driver tương thích** với snapshot backend. Không có cơ chế chuẩn để đổi snapshot của driver A thành volume của driver B tùy ý.
- `resources.requests.storage` phải **không nhỏ hơn mức cần thiết để restore** (`restoreSize` hoặc điều kiện driver) và tuân thủ policy/size increment của StorageClass.
- `volumeMode` (Filesystem/Block) và access mode phải phù hợp với driver/nguồn; không tự chuyển volumeMode khác khi chưa có khả năng hỗ trợ.
- PVC đích thường nằm trong **cùng namespace với VolumeSnapshot** khi dùng `dataSource` tiêu chuẩn.
- Nếu StorageClass dùng `WaitForFirstConsumer`, PVC có thể chờ Pod consumer và scheduler quyết định topology trước khi bind; **Pending PVC chưa chắc là lỗi**.
- Volume được clone/restore **có thể chứa dữ liệu nhạy cảm** y hệt nguồn. RBAC và admission phải kiểm soát người được đọc/khởi chạy Pod trên PVC đích.

### 6.2. Đừng mount đồng thời PVC đang dùng để “restore in place”

Thực hành an toàn:

```text
PVC nguồn (production) ── tạo snapshot ──> Snapshot S1
                                          │
                                          ▼
                                  PVC restore mới
                                          │
                                          ▼
                               Pod kiểm chứng riêng
```

Không dùng `kubectl edit pvc` để cố biến một PVC Bound đang hoạt động thành PVC có `dataSource` mới; các trường PVC có giới hạn chỉnh sửa và **restore không phải phép ghi đè dữ liệu tùy tiện**.

Khi muốn đưa dữ liệu đã khôi phục trở lại production, cần quy trình cutover: tạm dừng writer, kiểm tra consistency, cập nhật StatefulSet/PVC reference khi hợp lệ, cân nhắc AccessModes/attach/detach, DNS/Service, backups và rollback. Nhiều workflow cần copy/migration dữ liệu hoặc thay claim có kiểm soát, không chỉ một lần patch PVC.

## 7. Clone PVC: tạo bản sao trực tiếp từ một claim

PVC cloning dùng **PVC nguồn** làm data source của PVC mới:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-test-clone
  namespace: orders
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: approved-csi-sc
  resources:
    requests:
      storage: 10Gi
  dataSource:
    kind: PersistentVolumeClaim
    name: orders-data
```

### 7.1. Điều kiện của PVC clone chuẩn

1. PVC nguồn **đã tồn tại và Bound**, có volume được CSI driver hỗ trợ clone.
2. PVC nguồn và PVC đích **cùng namespace** trong mô hình cloning với `dataSource` tiêu chuẩn.
3. Hai volume phải phù hợp về **StorageClass/CSI driver** và **volumeMode**, và yêu cầu kích thước của PVC đích phải lớn hơn hoặc bằng PVC nguồn theo yêu cầu cloning.
4. Driver và external-provisioner phải hỗ trợ CSI volume cloning; không phải CSI driver nào cũng có.
5. Nếu StorageClass có topology/`WaitForFirstConsumer`, quá trình cấp phát có thể chờ Pod tiêu thụ.
6. Clone chỉ cho dữ liệu storage; ứng dụng phải biết cách xử lý database identity, node ID, credential và state đã được copy.

Không suy ra quyền clone từ việc **RBAC có `get pvc`**. Hoạt động tạo PVC đích thông qua data source có thể làm lộ dữ liệu từ PVC nguồn; đây là vấn đề **quyền đọc dữ liệu gián tiếp** cần được kiểm soát bằng namespace isolation, quyền tạo PVC/Pod và admission.

### 7.2. Clone là đối tượng mới, không phải đồng bộ liên tục

Sau khi tạo:

```text
PVC nguồn ── snapshot/clone nội bộ do CSI backend chọn ──> PVC clone
     │                                                     │
     ├── ghi thêm dữ liệu sau thời điểm clone                └── thay đổi riêng
     └── không tự đồng bộ sang clone
```

Clone **không phải replication realtime**. Các write sau đó tới PVC nguồn **không tự cập nhật vào PVC clone**, và write trên clone không tự sửa nguồn trong mô hình clone hợp lệ. Tuy nhiên backend có thể dùng copy-on-write/shared blocks cho hiệu năng/chi phí, nên **tính độc lập logic không đồng nghĩa đã có hai bản vật lý tách failure domain**.

### 7.3. Nguồn đang được mount thì có clone được không?

Một số CSI backend có thể clone từ volume đang được sử dụng; số khác có hạn chế hoặc cần điều kiện đặc biệt. Dù backend cho phép, **dữ liệu sao chép có thể không nhất quán ở tầng ứng dụng nếu writer đang hoạt động**.

Nếu clone để kiểm thử database, hãy phối hợp quiesce/backup/checkpoint hoặc clone từ điểm dữ liệu được phê duyệt theo runbook. Đừng kết luận “clone thành công” đồng nghĩa bản database clone khởi động an toàn và dữ liệu đã được ẩn danh.

## 8. Snapshot hay clone? Ma trận lựa chọn

| Tiêu chí | Snapshot → restore PVC | PVC clone trực tiếp |
| --- | --- | --- |
| Nguồn API | `VolumeSnapshot` object của PVC | `PersistentVolumeClaim` nguồn |
| Object trung gian | Có snapshot/Content/Class | Không cần VolumeSnapshot object do người dùng tạo |
| Dùng cho nhiều lần restore từ cùng điểm | **Phù hợp**, nếu giữ snapshot và backend cho phép | Muốn một điểm cố định cần quản lý nguồn/trạng thái riêng |
| Dùng làm checkpoint trước migration | **Phù hợp** sau khi kiểm tra consistency | Có thể tạo bản test, nhưng không tự lưu lịch sử rollback |
| Tạo bản sao tách môi trường thử nghiệm | Có, qua restore PVC | **Phù hợp** khi muốn clone trực tiếp |
| Có thể dùng như backup duy nhất | **Không nên** | **Không** |
| Thành phần CSI cần | CRDs, snapshot-controller, external-snapshotter, driver snapshot, provisioner để restore | CSI driver/provisioner hỗ trợ clone |
| Quản trị retention | SnapshotClass/Content `deletionPolicy`, backend snapshot | PVC/PV reclaim policy của đích, không có Snapshot object riêng |
| Nhất quán ứng dụng | Cần phối hợp app nếu yêu cầu | Cũng cần phối hợp nếu nguồn đang được ghi |
| Chi phí | Theo model snapshot/incremental/retention của backend | Theo volume mới, copy-on-write/capacity của backend |
| Rủi ro lộ dữ liệu | Người tạo snapshot/restore có thể sao chép data | Người clone PVC có thể sao chép data |
| Failure domain | Có thể cùng backend với nguồn | Thường cùng hoặc liên quan backend với nguồn |

**Gợi ý quyết định:** nếu muốn **giữ nhiều điểm khôi phục** và có quy trình retention, dùng snapshot (cùng hệ thống backup phù hợp). Nếu cần **một volume mới từ một PVC đang có** cho thử nghiệm hoặc branching, dùng clone khi driver hỗ trợ. Nếu mục tiêu là **khôi phục sau mất storage backend/region**, cả hai chưa đủ nếu không có bản dữ liệu độc lập.

## 9. Các điều kiện hạ tầng phải có trước khi thao tác

### 9.1. Kiểm kê khả năng cấp volume

```bash
kubectl get storageclasses.storage.k8s.io
kubectl get storageclasses.storage.k8s.io -o yaml

# Nếu có quyền xem node/PV, chỉ dùng để quan sát
kubectl get persistentvolumes
kubectl get csidrivers.storage.k8s.io
```

Đặc biệt kiểm tra:

- StorageClass provisioner có thực sự là driver hỗ trợ snapshot/clone?
- `volumeBindingMode` là `Immediate` hay `WaitForFirstConsumer`?
- Có limit/quota dung lượng hoặc snapshot count từ nhà cung cấp?
- PVC source đã `Bound` và `volumeMode` phù hợp không?
- Driver có hỗ trợ resize, topology, attach/mount trên node pool đích không?
- Cluster có chạy snapshot-controller/snapshotter sidecar phù hợp phiên bản không?

Không phải mọi resource cluster-scoped đều hiển thị cho tài khoản namespace-scoped. Nếu `Forbidden`, xin thông tin capability từ nhóm nền tảng thay vì nâng quyền tùy ý.

### 9.2. SnapshotClass phải khớp CSI driver

Một trường hợp lỗi phổ biến:

```text
PVC nguồn → StorageClass provisioner: csi.vendor-a.example
VolumeSnapshotClass.driver: csi.vendor-b.example
                         ↳ Không phải driver của nguồn
```

SnapshotClass không được chọn chỉ vì tên có chữ “fast” hoặc “default”. Cần match driver thực tế và các tham số backend. Nếu cluster có **nhiều default VolumeSnapshotClass cho cùng driver**, việc bỏ qua `volumeSnapshotClassName` có thể gây lỗi; chọn class một cách **tường minh** khi phù hợp.

### 9.3. Storage topology có thể giới hạn restore/clone

Một volume có thể gắn với **zone, node pool, loại disk hoặc storage array** cụ thể. Khi tạo volume mới từ snapshot/clone:

- Driver có thể yêu cầu restore tại vùng hỗ trợ nguồn.
- `WaitForFirstConsumer` làm PVC đích chờ Pod consumer để chọn topology.
- Một snapshot ở region/zone A có thể không được restore trực tiếp ở B nếu nhà cung cấp không hỗ trợ copy.
- PVC đã Bound có thể không mount được vào node do attach constraint hoặc `ReadWriteOnce`.

Không “chữa” lỗi bằng cách xóa nodeAffinity, sửa PV cluster-scoped hoặc đổi StorageClass ngẫu nhiên trên production.

### 9.4. `ReadWriteOnce` không có nghĩa chỉ một Pod trên toàn cluster

`ReadWriteOnce` thường mô tả volume có thể được mount **read-write bởi một node** tại một thời điểm, tùy driver, chứ không phải nhất thiết độc quyền một Pod. `ReadWriteOncePod` (khi CSI và cluster hỗ trợ) là lựa chọn thể hiện giới hạn theo một Pod.

Khi kiểm thử clone/restore, hãy dùng **PVC đích riêng** và Pod riêng thay vì cố mount PVC nguồn vào nhiều node đồng thời; điều đó có thể phát sinh `Multi-Attach error`.

## 10. RBAC, dữ liệu nhạy cảm và rủi ro sao chép

Snapshot và clone không chỉ là thao tác storage. Chúng có thể cho phép **nhân bản dữ liệu** ra một Pod mới mà người tạo snapshot/clone kiểm soát.

### 10.1. Ai có thể sao chép dữ liệu?

Giả sử namespace chứa PVC database có bản ghi khách hàng. Một tài khoản có quyền tạo PVC, tạo VolumeSnapshot và tạo Pod tương ứng có thể tạo bản volume khác để đọc dữ liệu, tùy CSI capability và policy. **Không nên giả định phải có quyền `get secrets` hoặc được gắn vào Pod database gốc mới có thể truy cập dữ liệu trong volume**.

Nguyên tắc:

1. Giới hạn **ai được tạo/đọc/xóa VolumeSnapshot** trong namespace có dữ liệu quan trọng.
2. Giới hạn **ai được tạo PVC từ `dataSource`** và **ai được tạo Pod mount PVC**.
3. Xem xét admission policy kiểm soát **`dataSource.kind`, `name`, StorageClass, namespace, ownership labels**.
4. Với snapshot/clone sang môi trường test, cần **mask/anonymize dữ liệu** và tách quyền IAM/network/Secret phù hợp.
5. Lưu audit về ai tạo snapshot/clone, từ nguồn nào, mục đích và thời hạn lưu.

### 10.2. RBAC chuẩn không hạn chế toàn bộ giá trị field

Role cho phép `create persistentvolumeclaims` **không tự giới hạn** người dùng chỉ được tạo PVC rỗng. Họ có thể tạo PVC với `dataSource` trong phạm vi API cho phép, nếu không có admission/storage policy bổ sung.

Ví dụ Role **chỉ đọc** snapshot cho operator quan sát:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: snapshot-observer
  namespace: orders
rules:
  - apiGroups: ["snapshot.storage.k8s.io"]
    resources: ["volumesnapshots"]
    verbs: ["get", "list", "watch"]
  - apiGroups: [""]
    resources: ["persistentvolumeclaims", "pods"]
    verbs: ["get", "list", "watch"]
```

Đây **không phải quyền tạo snapshot**; cần RoleBinding tới danh tính được phê duyệt nếu muốn sử dụng. Đọc `VolumeSnapshotContent` và `VolumeSnapshotClass` thường liên quan quyền cluster-scoped; không cấp quyền đó cho mọi pipeline app nếu không cần.

### 10.3. Mã hóa, Secret và audit

- Snapshot/clone có thể **sao chép cả dữ liệu nhạy cảm** trong filesystem/database, gồm file credential do ứng dụng ghi vào PV.
- Nếu volume source được mã hóa, cần hiểu cách backend xử lý **encryption key**, key rotation và quyền restore.
- Không lưu `snapshotHandle`/backend metadata nhạy cảm trong log công khai.
- Thực hiện test restore trong namespace/cluster đã được phê duyệt, không đẩy dữ liệu production vào laptop hoặc môi trường chia sẻ.
- Xóa PVC clone không chứng minh mọi block dữ liệu đã bị xóa vật lý; retention và sanitization phụ thuộc storage backend.

**Một snapshot hợp lệ về API có thể vi phạm chính sách dữ liệu** nếu người tạo không có quyền sao chép dữ liệu nghiệp vụ. Vì vậy governance của snapshot/clone phải đi cùng RBAC, admission, IAM/storage policy và bảo mật ứng dụng.

## 11. Retention, `Delete`/`Retain` và chi phí

### 11.1. Ba vòng đời cần quản lý riêng

```text
PVC/PV nguồn ── nguồn dữ liệu đang hoạt động
     │
     └── VolumeSnapshot + VolumeSnapshotContent ── snapshot backend
                  │
                  └── PVC/PV restore hoặc clone ── volume dữ liệu mới
```

Một thao tác xóa có thể tác động khác nhau:

| Hành động | Điều không nên giả định |
| --- | --- |
| Xóa Pod dùng PVC nguồn | PVC nguồn không tự xóa chỉ vì Pod bị xóa, trừ khi có owner/lifecycle khác |
| Xóa PVC nguồn sau khi snapshot ready | Không mặc định snapshot backend cũng bị xóa |
| Xóa VolumeSnapshot với `deletionPolicy: Delete` | **Có thể xóa dữ liệu snapshot backend**; phải xác nhận policy |
| Xóa VolumeSnapshot với `deletionPolicy: Retain` | Backend snapshot/Content có thể còn, **chi phí và dữ liệu không tự biến mất** |
| Xóa PVC clone hoặc PVC restore | Volume đích có vòng đời PV/reclaim riêng; không đồng nghĩa xóa snapshot nguồn |
| Xóa namespace | Không bảo đảm mọi tài nguyên **cluster-scoped** và backend storage sẽ được dọn sạch nếu retention giữ lại |

### 11.2. Khi nào chọn `Retain`?

Có thể chọn nếu tổ chức cần giữ snapshot backend ngay cả khi một VolumeSnapshot object bị xóa nhầm hoặc cần chuyển giao quyền quản lý theo quy trình riêng. Nhưng muốn an toàn phải có:

- Chủ sở hữu và thông tin tra cứu snapshot/backend handle.
- Lịch retention, legal hold và chính sách xóa hợp lệ.
- Quota/billing alert và quy trình cleanup cluster-scoped Content.
- Kiểm soát quyền truy cập snapshot được giữ lại.
- Kiểm tra khả năng tái sử dụng snapshot handle bằng static provisioning nếu cần.

**Đừng đặt `Retain` để “cho chắc” rồi bỏ mặc tài nguyên**. Nó có thể tích lũy snapshot không ai sở hữu và chứa dữ liệu nhạy cảm.

### 11.3. Tính toán dung lượng và chi phí

Không phải snapshot nào cũng là bản copy toàn bộ với kích thước bằng PVC:

- Một số backend dùng incremental/copy-on-write, tính phí theo block khác biệt.
- Một số backend tính theo logical/physical size, số snapshot, IOPS, throughput, replication hoặc thời gian lưu.
- Clone có thể tạo bản sao đầy đủ hoặc shared blocks tùy nhà cung cấp.
- Giữ nhiều snapshot lâu có thể khiến block cũ không được giải phóng sau khi source thay đổi.

Không dự báo chi phí chỉ bằng phép nhân `số snapshot × dung lượng PVC` mà không đọc mô hình backend. Theo dõi cả số lượng, tuổi, dung lượng thay đổi, storage tier và retention thực tế.

## 12. Lab an toàn: snapshot → restore PVC và clone PVC nguồn

**Mục tiêu:** tạo PVC nguồn chứa một file giả, chụp snapshot, tạo PVC mới từ snapshot và tạo PVC clone trực tiếp từ nguồn. Sau đó mount mỗi PVC đích vào **Pod đọc riêng** để xác minh cùng nội dung.

**Điều kiện bắt buộc trước khi làm lab:**

- Cluster **sandbox** được phép cấp phát storage thật; nếu dùng cloud CSI, tạo PVC/snapshot/clone có thể phát sinh chi phí.
- Có một **CSI StorageClass** được phê duyệt hỗ trợ **dynamic provisioning và clone**.
- Có một **VolumeSnapshotClass** khớp driver nguồn và snapshot stack/CRDs/controller đang hoạt động.
- Quyền tạo namespace, PVC, Pod, VolumeSnapshot; đọc Events/VolumeSnapshot status và dùng `pods/exec`/logs trong namespace lab.
- Đủ quota/capacity cho ít nhất **ba PVC nhỏ** (nguồn, restore, clone), cùng một snapshot.
- Không có dữ liệu nhạy cảm; file mẫu chỉ chứa `version=v1`.

**Nếu thiếu một trong các điều kiện, không ép cluster hoạt động bằng cách tự cài CRD/driver hoặc nâng quyền.** Có thể học manifest theo cách read-only và trao đổi capability với nhóm nền tảng.

### 12.1. Chọn StorageClass và SnapshotClass có thật

```bash
kubectl config current-context
kubectl cluster-info

kubectl get storageclasses
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl api-resources --api-group=snapshot.storage.k8s.io
```

Xem chi tiết một class được đội nền tảng xác nhận:

```bash
# Thay CSI_LAB_STORAGECLASS và CSI_LAB_SNAPSHOTCLASS bằng tên thật
kubectl get storageclass CSI_LAB_STORAGECLASS -o yaml
kubectl get volumesnapshotclass CSI_LAB_SNAPSHOTCLASS -o yaml
```

**Không chạy nguyên văn hai lệnh này**: các token viết hoa là vị trí cần thay. Kiểm tra:

- `StorageClass.provisioner` tương ứng `VolumeSnapshotClass.driver`.
- `VolumeSnapshotClass.deletionPolicy` là `Delete` hay `Retain`; biết ai sẽ dọn snapshot backend.
- Driver hỗ trợ snapshot và clone thực tế trong môi trường sandbox.
- PVC size tối thiểu mà class chấp nhận; ví dụ dưới dùng `1Gi` và có thể cần điều chỉnh theo policy của sandbox.

### 12.2. Tạo namespace lab

```bash
kubectl create namespace storage-snapshot-lab
kubectl auth can-i create persistentvolumeclaims -n storage-snapshot-lab
kubectl auth can-i create volumesnapshots.snapshot.storage.k8s.io \
  -n storage-snapshot-lab
kubectl auth can-i create pods -n storage-snapshot-lab
kubectl auth can-i get volumesnapshots.snapshot.storage.k8s.io \
  -n storage-snapshot-lab
```

Nếu namespace này đã tồn tại hoặc có owner khác, dùng namespace riêng được phê duyệt và thay tất cả lệnh/manifest tương ứng. **Không xóa namespace dùng chung** chỉ để dọn bài.

### 12.3. Lưu `01-source-pvc.yaml`

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: snapshot-source
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: CSI_LAB_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
```

**Trước khi apply**, thay `CSI_LAB_STORAGECLASS` bằng tên StorageClass thật và kiểm tra class hỗ trợ dung lượng. Nếu `volumeBindingMode: WaitForFirstConsumer`, PVC **có thể Pending cho tới khi Pod sử dụng nó được tạo**; không coi đó là lỗi.

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 01-source-pvc.yaml
kubectl -n storage-snapshot-lab apply -f 01-source-pvc.yaml
kubectl -n storage-snapshot-lab get pvc snapshot-source -o wide
```

### 12.4. Lưu `02-source-writer.yaml` để ghi file giả

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: source-writer
  labels:
    app: snapshot-lab
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: writer
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          printf 'version=v1\n' > /data/version.txt
          sync
          echo "Source data written"
          exec sleep 3600
      resources:
        requests:
          cpu: 20m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: snapshot-source
```

Quy trình:

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 02-source-writer.yaml
kubectl -n storage-snapshot-lab apply -f 02-source-writer.yaml
kubectl -n storage-snapshot-lab wait \
  --for=condition=Ready pod/source-writer --timeout=180s

kubectl -n storage-snapshot-lab get pvc snapshot-source -o wide
kubectl -n storage-snapshot-lab logs pod/source-writer -c writer
kubectl -n storage-snapshot-lab exec pod/source-writer -c writer -- \
  cat /data/version.txt
```

Kỳ vọng đọc được:

```text
version=v1
```

Lệnh `sync` và việc writer không tiếp tục cập nhật file giúp lab đơn giản, nhưng **không phải quy trình bảo đảm application consistency cho database production**. Nếu `Permission denied` hoặc `FailedMount`, kiểm tra CSI driver, `fsGroup`, mode/permissions và Events; không đổi sang hostPath hoặc tự bật privileged.

### 12.5. Tạo snapshot từ PVC nguồn

Lưu `03-snapshot.yaml`:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: snapshot-v1
spec:
  volumeSnapshotClassName: CSI_LAB_SNAPSHOTCLASS
  source:
    persistentVolumeClaimName: snapshot-source
```

Thay `CSI_LAB_SNAPSHOTCLASS` bằng class snapshot thực tương thích với CSI driver nguồn trước khi apply.

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 03-snapshot.yaml
kubectl -n storage-snapshot-lab apply -f 03-snapshot.yaml

kubectl -n storage-snapshot-lab get volumesnapshots.snapshot.storage.k8s.io
kubectl -n storage-snapshot-lab describe volumesnapshot snapshot-v1

# Chờ readyToUse=True khi CRD/controller báo về
kubectl -n storage-snapshot-lab wait \
  --for=jsonpath='{.status.readyToUse}'=true \
  volumesnapshot/snapshot-v1 --timeout=300s
```

Sau đó đọc các trường:

```bash
kubectl -n storage-snapshot-lab get volumesnapshot snapshot-v1 \
  -o jsonpath='{.status.readyToUse}{"\n"}{.status.boundVolumeSnapshotContentName}{"\n"}{.status.restoreSize}{"\n"}'
```

**Nếu lệnh chờ timeout:** đừng áp dụng restore PVC vội. Xem `status.error`, Events và tham khảo logs snapshot-controller/CSI snapshotter qua nhóm nền tảng. Một snapshot có thể đang tạo hoặc lỗi do quota, class mismatch, backend timeout.

### 12.6. Lưu `04-restore-clone-pvcs.yaml`

File này tạo **hai PVC mới**: một từ snapshot, một trực tiếp từ PVC nguồn.

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: snapshot-restored
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: CSI_LAB_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
  dataSource:
    apiGroup: snapshot.storage.k8s.io
    kind: VolumeSnapshot
    name: snapshot-v1
---
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: snapshot-clone
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: CSI_LAB_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
  dataSource:
    kind: PersistentVolumeClaim
    name: snapshot-source
```

Trước khi apply, thay **cả hai** `CSI_LAB_STORAGECLASS` bằng class đã chọn. Nếu `restoreSize` của snapshot hoặc yêu cầu source PVC lớn hơn 1Gi, hãy điều chỉnh kích thước của PVC đích theo điều kiện driver; đừng tự thu nhỏ data volume.

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 04-restore-clone-pvcs.yaml
kubectl -n storage-snapshot-lab apply -f 04-restore-clone-pvcs.yaml

kubectl -n storage-snapshot-lab get pvc -o wide
kubectl -n storage-snapshot-lab get events \
  --sort-by=.metadata.creationTimestamp
```

Nếu PVC đích Pending vì `WaitForFirstConsumer`, tiếp tục tạo Pod đọc ở bước tiếp theo để scheduler chọn topology. Nếu Pending vì `invalid dataSource`, `unsupported cloning`, quota hoặc backend error, phải xử lý capability tương ứng; không thay `dataSource` bằng cấu hình khác một cách tùy tiện.

### 12.7. Lưu `05-verify-pods.yaml`

Hai Pod chỉ **đọc** volume restore/clone:

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: restore-reader
  labels:
    app: snapshot-lab-reader
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          cat /data/version.txt
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: true
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: snapshot-restored
        readOnly: true
---
apiVersion: v1
kind: Pod
metadata:
  name: clone-reader
  labels:
    app: snapshot-lab-reader
spec:
  restartPolicy: Never
  automountServiceAccountToken: false
  securityContext:
    runAsNonRoot: true
    runAsUser: 10001
    runAsGroup: 10001
    fsGroup: 10001
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: reader
      image: busybox:1.36
      command: ["/bin/sh", "-ec"]
      args:
        - |
          cat /data/version.txt
          exec sleep 3600
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: data
          mountPath: /data
          readOnly: true
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: snapshot-clone
        readOnly: true
```

Chạy:

```bash
kubectl -n storage-snapshot-lab apply --dry-run=server \
  -f 05-verify-pods.yaml
kubectl -n storage-snapshot-lab apply -f 05-verify-pods.yaml

kubectl -n storage-snapshot-lab wait \
  --for=condition=Ready pod/restore-reader --timeout=180s
kubectl -n storage-snapshot-lab wait \
  --for=condition=Ready pod/clone-reader --timeout=180s

kubectl -n storage-snapshot-lab get pvc,pods -o wide
kubectl -n storage-snapshot-lab logs pod/restore-reader -c reader
kubectl -n storage-snapshot-lab logs pod/clone-reader -c reader
```

Nếu hai PVC đã bind, CSI mount thành công và dữ liệu được copy đúng, log của **mỗi Pod đọc** sẽ có:

```text
version=v1
```

Đây là **kết quả mong đợi**, không phải output thực từ cluster được chạy sẵn. Hai PVC đích phải có tên **khác PVC nguồn**; hai Pod đọc cũng là Pod riêng, nên việc đọc không yêu cầu mount đồng thời cùng một PVC nguồn trên nhiều node.

**Kiểm chứng đạt yêu cầu học tập** khi có đủ bằng chứng:

1. `snapshot-v1.status.readyToUse=True`.
2. `snapshot-restored.status.phase=Bound` và `snapshot-clone.status.phase=Bound`.
3. Pod đọc mount thành công và thấy `version=v1` trên từng PVC.
4. SnapshotClass có deletion policy rõ ràng; PVC đích được cấp bởi CSI StorageClass dự định.

Đối với hệ thống nghiệp vụ thật, bước 3 **chưa đủ** để xác nhận consistency/backup: cần application-level integrity và restore test đầy đủ.

### 12.8. Thử thay đổi dữ liệu sau clone (tùy chọn, chỉ trên sandbox)

Clone và restore là **volume khác** với source. Có thể chứng minh thay đổi clone không tự sửa source bằng cách:

1. Xóa `clone-reader` để tránh tranh chấp mount/access mode.
2. Tạo một **Pod riêng** mount PVC `snapshot-clone` có quyền ghi theo chính sách.
3. Đổi file `version.txt` trên clone thành giá trị giả khác.
4. Đọc lại `snapshot-source` và `snapshot-restored` để xác nhận chúng không tự thay đổi.

Không thực hiện trên dữ liệu nhạy cảm hoặc volume source production. Vì thay đổi đích và quản lý mount phụ thuộc CSI, phần lab chuẩn **chỉ đọc** để tránh làm dữ liệu mẫu bị thay đổi ngoài ý muốn.

### 12.9. Dọn dẹp và kiểm tra retention

**Trước khi xóa snapshot**, xem `VolumeSnapshotClass.deletionPolicy`. Nếu là **`Retain`**, snapshot backend/VolumeSnapshotContent có thể còn và tính phí sau khi namespace bị xóa. Phải phối hợp nhóm nền tảng xử lý retention, **không xóa namespace rồi giả định sạch hoàn toàn**.

Nếu đã được xác nhận bài lab không chứa dữ liệu cần giữ và class dùng **`Delete`**, thứ tự dọn gợi ý:

```bash
# Xóa Pod trước để giải phóng mount
kubectl -n storage-snapshot-lab delete -f 05-verify-pods.yaml
kubectl -n storage-snapshot-lab delete -f 02-source-writer.yaml

# Xóa PVC đích/restore/clone
kubectl -n storage-snapshot-lab delete -f 04-restore-clone-pvcs.yaml

# Xóa snapshot theo deletionPolicy của VolumeSnapshotContent
kubectl -n storage-snapshot-lab delete -f 03-snapshot.yaml

# Xóa PVC nguồn sau cùng
kubectl -n storage-snapshot-lab delete -f 01-source-pvc.yaml
```

Chỉ xóa namespace khi **chính bạn tạo riêng** và đã xác minh các resource/chi phí còn lại:

```bash
kubectl -n storage-snapshot-lab get pvc,volumesnapshots.snapshot.storage.k8s.io
kubectl delete namespace storage-snapshot-lab
```

Nếu class là `Retain`, có snapshot content cluster-scoped, PVC/PV mang reclaim policy `Retain` hoặc CSI controller còn finalizers, cần runbook của nền tảng để xác minh và xử lý. **Không gỡ finalizer, xóa PV/VolumeSnapshotContent cluster-scoped hoặc backend snapshot thủ công** chỉ vì một lệnh `delete` chưa kết thúc.

## 13. Thiết kế pipeline backup/snapshot an toàn

Một pipeline có thể dùng snapshot làm **điểm checkpoint**, nhưng cần các bước rõ ràng và có đầu mối sở hữu:

```mermaid
flowchart TD
    PLAN["Chọn RPO/RTO, retention, data classification"] --> PRE["Precheck PVC, driver, quota, backend"]
    PRE --> APP["Quiesce / DB backup protocol"]
    APP --> SNAP["Tạo VolumeSnapshot và chờ readyToUse"]
    SNAP --> RESUME["Luôn resume writes theo runbook"]
    RESUME --> TEST["Tạo PVC restore thử nghiệm"]
    TEST --> VERIFY{"Integrity + app smoke tests đạt?"}
    VERIFY -- "Không" --> INC["Báo lỗi, giữ bằng chứng, không xóa bản tốt"]
    VERIFY -- "Có" --> COPY["Backup/copy sang failure domain độc lập nếu yêu cầu"]
    COPY --> RET["Retention, encryption, audit, cleanup"]
```

### 13.1. Chọn RPO/RTO và chu kỳ snapshot

- **RPO (Recovery Point Objective)**: mức mất dữ liệu thời gian mà hệ thống chấp nhận, ví dụ tối đa 15 phút; không tự đảm bảo bằng việc đặt CronJob mỗi 15 phút nếu snapshot thất bại hoặc dữ liệu không consistent.
- **RTO (Recovery Time Objective)**: thời gian tối đa chấp nhận để khôi phục dịch vụ, gồm provision PVC, attach/mount, ứng dụng recover, DNS/Service và kiểm tra nghiệp vụ.
- **Retention**: cần bao nhiêu checkpoint, giữ trong bao lâu, lưu ở đâu và ai được xóa.
- **Recovery domain**: mất Pod, node, zone, storage backend, cluster hay region sẽ cần các chiến lược khác nhau.

Một snapshot 1 phút có giá trị ít nếu **storage backend chứa cả source/snapshot** bị mất hoàn toàn. Tổ chức cần backup ngoài failure domain và/hoặc replication phù hợp với rủi ro đã xác định.

### 13.2. CronJob không tự biến snapshot thành quy trình bảo vệ dữ liệu

Một CronJob có thể gọi API tạo VolumeSnapshot, nhưng còn phải:

- Có ServiceAccount/RBAC đúng phạm vi và bảo vệ nguồn dữ liệu.
- Tránh tạo snapshot chồng nhau không kiểm soát.
- Chờ `readyToUse`, phát hiện timeout và báo lỗi.
- Phối hợp backup/flush của ứng dụng, bảo đảm resume writes kể cả khi job fail.
- Tránh giữ quá nhiều snapshot gây chi phí/áp lực backend.
- Chọn naming và cleanup idempotent, không xóa snapshot vừa tạo hoặc điểm khôi phục cuối.

Không cấp CronJob `cluster-admin` hay quyền truy cập Secret toàn cluster để tạo snapshot của một PVC ứng dụng.

### 13.3. Application identity sau restore/clone

Dữ liệu đã clone có thể chứa:

- Node ID hoặc cluster membership ID của database.
- Thông tin leader/election state, replication offsets hoặc transaction log.
- Endpoint URL, credential, hostnames và config chỉ dành cho production.
- Dữ liệu khách hàng phải ẩn danh khi đưa sang test.

Không khởi chạy **bản clone database production** trong cùng mạng mà không tách identity và egress, vì nó có thể tự kết nối vào cụm production, ghi dữ liệu sai hoặc phát tán credential. Restore test cần namespace/network riêng, NetworkPolicy/Secret riêng và quy trình data masking.

## 14. Các lỗi thường gặp và cách chẩn đoán

| Triệu chứng | Nguyên nhân khả dĩ | Cách kiểm tra và hướng xử lý |
| --- | --- | --- |
| API không nhận `VolumeSnapshot` | Chưa có snapshot CRDs hoặc API version không phù hợp | `kubectl api-resources --api-group=...`, hỏi nền tảng |
| VolumeSnapshot tạo được nhưng `readyToUse` mãi trống | Snapshot controller/sidecar/CSI backend chưa xử lý, quota/driver lỗi | `describe volumesnapshot`, status.error, controller logs qua platform |
| Báo không tìm thấy SnapshotClass | Tên `volumeSnapshotClassName` sai hoặc class chưa được cài | `get volumesnapshotclasses`, xác minh capability |
| SnapshotClass.driver không khớp PVC | StorageClass provisioner khác CSI driver snapshot | Đối chiếu StorageClass/PV driver/SnapshotClass |
| Snapshot bị timeout khi PVC đang ghi nhiều | Backend chậm, quota, workload I/O hoặc CSI driver hạn chế | Quan sát backend, application quiesce theo runbook |
| Snapshot báo ready nhưng dữ liệu DB restore lỗi | Crash consistency không đủ, thiếu WAL, snapshot nhiều PVC lệch thời điểm | Application-consistent backup, integrity test |
| PVC restore bị Pending | Snapshot chưa ready, driver unsupported, size/class/volumeMode sai, WaitForFirstConsumer | `describe pvc`, Events, snapshot status và topology |
| PVC clone bị Pending/`unsupported dataSource` | CSI driver/external-provisioner không hỗ trợ clone, PVC source chưa Bound | Kiểm tra capability/version/source PVC |
| `DataSource` bị API chấp nhận nhưng PV chưa tạo | API validation khác provisioning/backend | Đọc PVC Events, CSI external-provisioner và driver logs |
| PVC restore request nhỏ hơn `restoreSize` | Không đáp ứng tối thiểu của snapshot/driver | Tăng PVC request cho phù hợp (trước khi Bound) |
| Pod restore `FailedMount` | CSI node plugin, volume attachment, node/zone affinity | Pod Events, PV topology và driver health |
| `Multi-Attach error` | Source/PVC đích gắn vào node khác với access mode không cho phép | Ngừng Pod dùng chung, đọc AccessModes và attachment |
| Clone thành công nhưng ghi dữ liệu trên bản clone ảnh hưởng nhầm production | Ứng dụng dùng credential/endpoint production được copy, hoặc kết nối lại cluster gốc | Tách identity/network/Secret, kiểm tra app config |
| Xóa VolumeSnapshot nhưng snapshot backend vẫn tồn tại | `deletionPolicy: Retain`, controller/cleanup lỗi | VolumeSnapshotContent/backend inventory, retention runbook |
| Snapshot backend bị xóa khi xóa object | `Delete` policy và không có backup độc lập | Điều tra deletion policy, quy trình retention/audit |
| Quota/storage bill tăng sau nhiều snapshot | Incremental history, clone volumes, retained contents | Kiểm kê snapshot age/size, lifecycle và bill |
| SnapshotClass đúng nhưng không restore qua region | Backend topology/cross-region capability không hỗ trợ | Thiết kế copy/backup tới region đích |
| Snapshot đã ready nhưng clone PVC trực tiếp thất bại | Snapshot và clone là hai capability CSI khác nhau | Test từng capability, không suy từ snapshot support |
| Người tạo PVC có thể đọc bản clone dữ liệu nhạy cảm | Quyền tạo PVC dataSource/Pod quá rộng, thiếu admission | Review RBAC, data ownership, admission và audit |
| Xóa namespace nhưng vẫn còn VolumeSnapshotContent | Content cluster-scoped, policy Retain hoặc finalizer | Nền tảng kiểm kê resource và backend trước khi cleanup |

### 14.1. Lệnh quan sát theo từng lớp

```bash
# Namespace lab
kubectl -n storage-snapshot-lab get pvc -o wide
kubectl -n storage-snapshot-lab get volumesnapshots.snapshot.storage.k8s.io
kubectl -n storage-snapshot-lab describe volumesnapshot snapshot-v1
kubectl -n storage-snapshot-lab describe pvc snapshot-restored
kubectl -n storage-snapshot-lab describe pvc snapshot-clone
kubectl -n storage-snapshot-lab get events \
  --sort-by=.metadata.creationTimestamp

# Cấp cluster, chỉ khi được cấp quyền quan sát
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get volumesnapshotcontents.snapshot.storage.k8s.io
kubectl get storageclasses
```

Không đọc chi tiết VolumeSnapshotContent hay backend handles của tenant khác khi không được phép. Nếu bị `Forbidden`, hướng xử lý là **escalate cho owner đúng**, không tự cấp cluster-admin.

### 14.2. Phân biệt bốn tầng lỗi

1. **API/CRD/admission:** resource không tạo được, schema sai, RBAC bị từ chối.
2. **Snapshot controller/CSI sidecar:** object được lưu nhưng không reconcile/bind được hoặc không gọi snapshot thành công.
3. **Storage backend/provisioning:** snapshot/clone/restore không có đủ quota, capability, topology hoặc key/credential.
4. **Pod/application:** volume Bound nhưng mount lỗi, permission, dữ liệu không nhất quán hoặc ứng dụng không khởi động được.

Không dùng `kubectl rollout restart` một Deployment để chữa lỗi CSI snapshot controller chưa cài; cũng không sửa SnapshotClass khi nguyên nhân là database crash consistency.

### 14.3. Ba tình huống cụ thể

**Tình huống A — PVC nguồn Bound, VolumeSnapshot đã tạo nhưng `readyToUse` luôn False.** Đọc `status.error`, Events và kiểm tra VolumeSnapshotClass.driver trùng CSI PV driver. Nếu tên class đúng, platform cần xem snapshot-controller, CSI snapshotter và backend. Không tạo hàng chục snapshot trùng tên/nguồn để “thử lại” khi chưa biết lỗi.

**Tình huống B — Snapshot ready, PVC restore Bound, nhưng database báo hỏng khi khởi động.** Đây có thể là lỗi **tính nhất quán ứng dụng**: WAL, checkpoint, nhiều PVC lệch nhau hoặc dữ liệu chưa flush. Không kết luận CSI lỗi chỉ vì storage-level snapshot ready. Dùng backup protocol của DB, restore test và kiểm tra consistency.

**Tình huống C — Team test clone PVC production rồi clone tự kết nối về database production.** Data copy bao gồm cả state/connection settings và credential. Cần isolate network, thay Secret, reset member identity và ẩn danh dữ liệu trước khi chạy. Nếu dữ liệu nhạy cảm đã bị copy ra nơi không hợp lệ, áp dụng quy trình incident/data governance của tổ chức.

## 15. Checklist trước khi đưa snapshot/clone vào production

1. **Rõ mục tiêu:** snapshot checkpoint, restore, clone testing hay backup/DR; không dùng từ “backup” cho mọi thao tác copy.
2. **Kiểm tra CRDs:** `VolumeSnapshot`/`VolumeSnapshotContent`/`VolumeSnapshotClass` có API version phù hợp.
3. **Kiểm tra controller:** snapshot-controller, CSI external-snapshotter, external-provisioner và CSI driver được platform hỗ trợ.
4. **Chọn đúng class:** `VolumeSnapshotClass.driver` khớp CSI của PVC nguồn; StorageClass đích tương thích.
5. **Xác minh driver capability:** snapshot, restore, clone, expansion, filesystem/block mode và topology là những điều kiện riêng.
6. **Đặt yêu cầu application consistency:** database quiesce/WAL/checkpoint, nhiều PVC/group snapshot theo khả năng thật.
7. **Kiểm tra restore:** PVC mới Bound, dữ liệu/ứng dụng khởi động, integrity test và ghi RTO/RPO thực.
8. **Phân chia quyền:** ai được tạo snapshot, clone, PVC, Pod và ai được truy cập dữ liệu đích.
9. **Kiểm soát data classification:** mask/anonymize production data khi sang test; bảo vệ snapshot handles/metadata.
10. **Mã hóa và key:** CSI/backend KMS, rotate/revoke, quyền restore cross-environment và audit.
11. **Thiết kế retention:** Delete/Retain, PV reclaim policy, owner, chi phí, legal hold và cleanup cluster-scoped Content.
12. **Giám sát dung lượng/quota:** số snapshot, tuổi, size/changed blocks, volume mới và storage backend costs.
13. **Tính topology và scheduling:** zone, node pool, `WaitForFirstConsumer`, AccessModes và attach/mount.
14. **Không sửa PVC Bound tùy tiện:** restore vào PVC mới, kiểm thử rồi cutover qua quy trình ứng dụng.
15. **Không xem snapshot là DR độc lập:** kiểm tra failure domain, off-cluster backup và recovery path khi backend bị mất.
16. **Triển khai bằng GitOps/pipeline có kiểm soát:** điều kiện trước/sau, idempotency, deadline và retry có backoff.
17. **Tránh auto-cleanup sai:** không xóa điểm khôi phục cuối cùng hoặc xóa khi `readyToUse` chưa được xác nhận.
18. **Quản lý quyền hạ tầng:** không cho app sửa tùy tiện VolumeSnapshotContent/SnapshotClass hoặc storage driver.
19. **Quan sát theo lớp:** API/CRD → controller/CSI → PV/PVC/binding → Pod mount → application integrity.
20. **Diễn tập định kỳ:** restore dữ liệu đại diện, kiểm tra schema, network isolation, TLS/Secret và thời gian phục hồi.

## 16. Bài tập tình huống để luyện quyết định

### Tình huống 1 — Cần checkpoint trước nâng cấp schema

Một StatefulSet database chuẩn bị upgrade có thể thay đổi schema không tương thích. Team muốn giữ một điểm rollback.

**Câu hỏi:** có đủ nếu tạo `VolumeSnapshot` ngay khi DB đang ghi dữ liệu liên tục không?

**Định hướng:** không mặc định đủ. Cần backup protocol của DB hoặc quiesce/checkpoint phù hợp, tạo snapshot, chờ ready, restore thử vào môi trường cô lập và xác minh recovery. Sau đó mới thực hiện migration có plan rollback/rollforward. Nếu schema đã thay đổi không thể rollback logic chỉ bằng traffic switch.

### Tình huống 2 — Clone dữ liệu production để test hiệu năng

Team QA muốn clone PVC chứa dữ liệu khách hàng sang namespace thử nghiệm.

**Câu hỏi:** quyền `create pvc` của QA đã đủ hợp lệ về bảo mật chưa?

**Định hướng:** không. Cần approval của data owner, clone capability/namespace constraints, ẩn danh dữ liệu, IAM/Secret/network tách biệt, retention ngắn và audit. Nếu cần cross-namespace, `dataSource` tiêu chuẩn không tự cấp quyền; không ép bằng cách mở quyền storage cluster-wide.

### Tình huống 3 — Snapshot Retain và hóa đơn storage tăng

Một team xóa hết VolumeSnapshot trong namespace nhưng backend vẫn có nhiều snapshot tính phí.

**Câu hỏi:** bug Kubernetes hay chính sách lifecycle?

**Định hướng:** kiểm tra `deletionPolicy: Retain`, VolumeSnapshotContent cluster-scoped, backend inventory và retention policy. Có thể là hành vi được thiết kế. Nền tảng phải theo dõi cleanup/ownership, không xóa snapshot chưa xác định nội dung.

### Tình huống 4 — PVC clone Pending trên một StorageClass

PVC nguồn Bound, driver tạo snapshot được, nhưng PVC clone có Events báo unsupported cloning.

**Câu hỏi:** có thể suy ra support clone từ support snapshot không?

**Định hướng:** không. Snapshot/clone là capability riêng. Kiểm tra CSI driver/external-provisioner version, PVC source Bound, StorageClass, volume mode, namespace và Events. Nếu driver không hỗ trợ clone, chọn quy trình restore từ snapshot nếu được hỗ trợ hoặc copy qua ứng dụng theo phương án được duyệt.

### Tình huống 5 — Backend bị mất hoàn toàn

Storage array chứa volume nguồn và toàn bộ snapshot cùng bị hỏng.

**Câu hỏi:** vì sao “snapshot mỗi 5 phút” vẫn không đáp ứng RPO/RTO?

**Định hướng:** snapshot cùng failure domain có thể mất cùng nguồn. Cần bản backup/replication được kiểm chứng ở vùng/hệ thống độc lập, mã hóa và bản restore test; RPO/RTO phải đo từ dữ liệu thực có thể phục hồi.

## 17. Câu hỏi tự kiểm tra

1. Vì sao PVC/PV đang Bound không tự tạo lịch sử để rollback dữ liệu ứng dụng?
2. `VolumeSnapshot`, `VolumeSnapshotContent` và `VolumeSnapshotClass` khác nhau về scope và trách nhiệm?
3. CSI driver cấp PVC thành công có bảo đảm hỗ trợ VolumeSnapshot và clone không?
4. Snapshot CRD có mặc định tồn tại trên mọi cluster Kubernetes không?
5. Vai trò khác nhau của snapshot-controller và CSI external-snapshotter sidecar là gì?
6. `VolumeSnapshot.spec.source.persistentVolumeClaimName` trỏ tới PVC ở namespace nào?
7. Vì sao `VolumeSnapshot.status.readyToUse=True` chưa chứng minh database restore được?
8. Khi khôi phục snapshot, PVC đích khai báo `spec.dataSource.kind` và `apiGroup` ra sao?
9. Vì sao không nên sửa một PVC đang Bound để “ghi đè bằng snapshot”?
10. PVC clone chuẩn dùng nguồn là loại resource nào? Có cần VolumeSnapshot trung gian không?
11. Tại sao volume clone không được coi là bản sao dữ liệu luôn đồng bộ với nguồn?
12. Khi source PVC và target PVC khác namespace, `dataSource` tiêu chuẩn có tự cho phép clone không?
13. Khi StorageClass dùng `WaitForFirstConsumer`, PVC đích Pending ngay sau apply có luôn là lỗi không?
14. `deletionPolicy: Delete` và `Retain` ảnh hưởng snapshot backend như thế nào?
15. Xóa namespace có đảm bảo snapshot backend `Retain` không còn tính phí không?
16. `VolumeSnapshotClass.driver` cần quan hệ gì với driver của PVC nguồn?
17. Snapshot nhiều PVC lần lượt có bảo đảm application-consistent checkpoint cho database không?
18. Vì sao RPO/RTO không thể xác nhận chỉ bằng việc đặt CronJob tạo snapshot?
19. Nếu snapshot và volume nguồn nằm cùng storage backend, rủi ro nào vẫn chưa được xử lý?
20. Vì sao quyền `create persistentvolumeclaims` có thể nhạy cảm khi PVC được tạo với `dataSource`?
21. Clone database sang môi trường test có thể mang theo loại dữ liệu/identity nguy hiểm nào?
22. Khác nhau giữa `VolumeSnapshotClass.deletionPolicy` và `PersistentVolume.reclaimPolicy` là gì?
23. Khi snapshot ready nhưng PVC restore không Bound, phải kiểm tra các tầng nào?
24. Một bài restore test thành công nên kiểm tra những gì ngoài file tồn tại trên filesystem?

**Gợi ý đáp án:** (1) PVC quản lý volume hoạt động, không tự lưu điểm thời gian. (2) Snapshot namespaced là yêu cầu; Content cluster-scoped liên kết backend; Class cluster-scoped chọn CSI driver/policy. (3) Không. (4) Không; phải có CRD và controller tương ứng. (5) Controller quản lý binding/lifecycle object, sidecar gọi CSI driver/backend. (6) Cùng namespace Snapshot. (7) Nó chỉ báo storage-level readiness, không xác nhận consistency ứng dụng. (8) `kind: VolumeSnapshot`, `apiGroup: snapshot.storage.k8s.io`. (9) PVC Bound có field immutability và restore nên tạo PVC mới, cutover có kiểm soát. (10) PVC nguồn; không cần VolumeSnapshot object riêng. (11) Clone là điểm copy logic, không phải replication liên tục. (12) Không, cùng namespace trong cách dùng tiêu chuẩn. (13) Không; có thể chờ consumer/topology. (14) Delete xóa backend snapshot theo policy; Retain giữ Content/backend snapshot. (15) Không. (16) Phải khớp driver tương thích thực. (17) Không; cần group snapshot/app orchestration nếu được hỗ trợ. (18) CronJob không đảm bảo snapshot thành công, consistency hoặc restore time. (19) Backend/failure-domain loss làm mất cả source lẫn snapshot. (20) Có thể tạo bản dữ liệu mới từ PVC/snapshot nguồn nếu thiếu admission/authorization. (21) Credential, cluster ID, DB member state, dữ liệu khách hàng. (22) Một cái quản lý snapshot, cái kia quản lý volume của PV/PVC. (23) CRD/status, external-provisioner/CSI, class/size/mode, quota/topology và Events. (24) App/database integrity, schema, quyền truy cập, network isolation, RPO/RTO và dữ liệu nghiệp vụ mẫu.

**Ghi nhớ:** **Snapshot, clone và backup giải quyết ba bài toán liên quan nhưng không đồng nhất.** `VolumeSnapshot` ghi nhận một điểm trạng thái từ PVC qua **VolumeSnapshotClass/Content, snapshot-controller, CSI snapshotter và driver**; PVC restore sử dụng `dataSource.kind: VolumeSnapshot`. **PVC clone** dùng một **PVC nguồn** làm `dataSource` và cần driver/provisioner hỗ trợ cloning. Dù backend báo `readyToUse` hoặc PVC Bound, vẫn phải kiểm tra **tính nhất quán ứng dụng, quyền truy cập dữ liệu, retention/Delete/Retain, topology, failure domain và khả năng restore theo RPO/RTO**. Hãy thử trong namespace sandbox, đọc trạng thái controller, xác minh dữ liệu ở PVC mới và không dùng storage snapshot cùng backend làm phương án backup duy nhất.
