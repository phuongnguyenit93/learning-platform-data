# ReclaimPolicy và hậu quả khi xóa PVC hoặc PV

Một nhóm vận hành muốn dọn namespace thử nghiệm. Họ xóa PersistentVolumeClaim (PVC) `db-data` vì tưởng rằng “xóa claim chỉ ngắt kết nối của Pod”. Vài phút sau, PersistentVolume (PV) liên quan cũng biến mất và ổ đĩa do cloud provider cấp không còn. Ở một cluster khác, người quản trị cũng xóa PVC nhưng PV chuyển sang trạng thái `Released` và volume backend vẫn tồn tại, tiếp tục tính phí. Cả hai kết quả đều có thể phù hợp với cấu hình Kubernetes: sự khác biệt lớn nằm ở **`persistentVolumeReclaimPolicy`** và cách provisioner/CSI driver xử lý vòng đời tài nguyên.

Điểm cần nhớ ngay từ đầu:

> **`Retain` và `Delete` là chính sách thu hồi của PV khi claim được giải phóng; chúng không phải nút “backup”, cũng không phải lời hứa tuyệt đối về số phận của dữ liệu trong mọi cách xóa PV, StorageClass hoặc tài nguyên cloud.**

Bài học thuộc chương **Lưu trữ bền vững** trong mô-đun Kubernetes về Pod, Deployment, Service, networking, storage, scheduling, RBAC và autoscaling. Mục tiêu là biết xóa đúng đối tượng, dự đoán tác động của controller/provisioner, xác minh trạng thái thật và bảo vệ dữ liệu trong các quy trình triển khai, cập nhật, giám sát và khắc phục sự cố workload theo nguyên tắc trạng thái mong muốn.

Sau bài học, bạn có thể:

- Phân biệt **PVC**, **PV**, **StorageClass**, **storage backend**, **CSI driver/provisioner** và quan hệ binding.
- Giải thích `Retain`, `Delete` và tình trạng legacy của `Recycle`; biết trường cấu hình nằm ở đâu.
- Vẽ được các luồng **xóa PVC → PV Released hoặc xử lý Delete → backend data** và **xóa PV trực tiếp**.
- Đọc `claimRef`, `phase`, `finalizers`, `deletionTimestamp` và Events để đánh giá tài nguyên có đang bị giữ/xóa hay không.
- Hiểu vì sao **PVC đang được Pod sử dụng** hoặc **PV đang Bound** có thể kẹt `Terminating` theo cơ chế protection.
- Phân biệt `persistentVolumeReclaimPolicy` của PV với chính sách **PVC retention của StatefulSet** và lifecycle của generic ephemeral volumes.
- Thực hiện bài kiểm tra chỉ đọc, và (trên cluster lab được phép) chứng minh `Retain` tạo PV `Released` sau khi xóa PVC mà **không xóa dữ liệu thử nghiệm theo chính sách thu hồi**.
- Thiết kế checklist backup, change control và xử lý sự cố tránh xóa nhầm ổ đĩa thật hoặc để volume mồ côi phát sinh chi phí.

## 1. Vấn đề cốt lõi: ba tài nguyên, ba vòng đời khác nhau

Trong Kubernetes, **Pod không nhất thiết sở hữu trực tiếp storage**. Một mô hình lưu trữ bền vững thường có:

~~~mermaid
flowchart TD
    APP["Pod/StatefulSet<br/>dùng volumeMount"] --> PVC["PVC namespaced<br/>yêu cầu capacity/access mode"]
    PVC -->|"Binding"| PV["PV cluster-scoped<br/>mô tả volume cụ thể"]
    SC["StorageClass<br/>provisioner, parameters,<br/>reclaimPolicy mặc định cho PV mới"] -.->|"Dynamic provisioning"| PV
    PV --> CSI["CSI driver / provisioner<br/>hoặc cơ chế storage khác"]
    CSI --> DISK["Backend asset<br/>cloud disk, SAN, NAS, v.v."]
~~~

| Thành phần | Namespace? | Chức năng | Có phải dữ liệu vật lý? |
| --- | --- | --- | --- |
| **Pod** | Có | Chạy tiến trình; mount PVC tại đường dẫn sử dụng | Không |
| **PersistentVolumeClaim (PVC)** | Có | Yêu cầu lượng storage, access mode, StorageClass và các điều kiện binding | Không |
| **PersistentVolume (PV)** | **Không**, cluster-scoped | Đại diện một volume có capacity, access mode, claimRef, source và reclaim policy | Không phải chính bytes dữ liệu |
| **StorageClass** | **Không**, cluster-scoped | Cấu hình provisioning, binding mode, reclaim policy cho PV được cấp động | Không |
| **CSI provisioner/driver** | Thành phần hạ tầng | Cấp phát, attach/mount, detach và xóa backend theo khả năng/ủy quyền | Không trực tiếp là dữ liệu |
| **Storage backend** | Ngoài API Kubernetes hoặc được hạ tầng quản lý | Giữ bytes thực, snapshots, encryption và tính phí | **Có** |

**Xóa Kubernetes object và xóa dữ liệu backend không phải lúc nào là cùng hành động.** Một PV object có thể `Released` nhưng backend volume vẫn còn. Ngược lại, khi controller/driver thực thi `Delete`, Kubernetes object biến mất có thể đi kèm yêu cầu xóa volume backend.

### 1.1. PVC và PV kết nối với nhau bằng binding

Một PVC có thể trông như:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: app-data
  namespace: staging
spec:
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
  storageClassName: approved-storage
~~~

Khi bound:

~~~text
PVC staging/app-data
  status.phase: Bound
  spec.volumeName: pvc-1234-abcd
             |
             v
PV pvc-1234-abcd
  status.phase: Bound
  spec.claimRef:
    namespace: staging
    name: app-data
    uid: <UID của PVC>
  spec.persistentVolumeReclaimPolicy: Delete hoặc Retain
             |
             v
Backend volume ID / volumeHandle / device path
~~~

Đây là dữ liệu minh họa. **`spec.claimRef.uid` giúp phân biệt PVC hiện tại với PVC mới trùng tên.** Không coi tên PVC/PV đơn lẻ là bằng chứng đã gắn đúng dữ liệu.

### 1.2. Access mode không quyết định reclaim

`ReadWriteOnce`, `ReadWriteMany`, `ReadOnlyMany` và `ReadWriteOncePod` diễn đạt yêu cầu sử dụng/mount của volume theo plugin và phạm vi hỗ trợ. Chúng **không** quyết định dữ liệu bị giữ hay xóa khi claim biến mất.

Ví dụ hai PV cùng `ReadWriteOnce` có thể có:

~~~text
PV-A: ReadWriteOnce + Retain → giữ asset sau khi claim được giải phóng
PV-B: ReadWriteOnce + Delete → yêu cầu xóa asset sau khi claim được giải phóng
~~~

Đừng suy ra “ReadWriteOnce là dữ liệu an toàn vì chỉ một node có thể ghi”. Access mode không tự tạo replication, backup, snapshot, fencing hoặc transaction correctness.

## 2. ReclaimPolicy nằm ở đâu?

Trường quyết định của **một PV đã tồn tại** là:

~~~yaml
spec:
  persistentVolumeReclaimPolicy: Retain
~~~

hoặc:

~~~yaml
spec:
  persistentVolumeReclaimPolicy: Delete
~~~

Đó là trường **`PersistentVolume.spec.persistentVolumeReclaimPolicy`**, không phải một trường trực tiếp trong `PersistentVolumeClaim.spec`.

### 2.1. StorageClass định giá trị cho PV cấp phát động

Một StorageClass minh họa:

~~~yaml
# CHỈ MINH HỌA, KHÔNG apply trên cluster dùng chung
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: team-storage-retain
provisioner: csi.example.invalid
reclaimPolicy: Retain
volumeBindingMode: WaitForFirstConsumer
allowVolumeExpansion: true
~~~

`csi.example.invalid` là **driver giả**, không thể sử dụng thật. Để PVC được cấp phát động, cluster phải có StorageClass với provisioner thật, CSI driver tương thích, quota/capacity và quyền phù hợp.

Ở StorageClass:

- `reclaimPolicy` là giá trị được sử dụng cho **PV mới provision qua class ấy**.
- `volumeBindingMode` điều khiển lúc binding/provisioning (ví dụ `Immediate` hay `WaitForFirstConsumer`); không phải reclaim.
- `allowVolumeExpansion` liên quan khả năng mở rộng volume, không liên quan xóa dữ liệu.
- `parameters`, topology và driver quyết định đặc tính backend.

### 2.2. Đừng nhầm StorageClass với PV hiện có

| Tình huống | ReclaimPolicy nào được xét? |
| --- | --- |
| PVC yêu cầu StorageClass để tạo **PV mới** | `StorageClass.reclaimPolicy` góp phần xác lập policy cho PV được provision |
| PV đã được tạo và Bound | **`PV.spec.persistentVolumeReclaimPolicy` hiện tại** |
| Chọn StorageClass khác cho **PVC mới** | Chỉ ảnh hưởng provisioning mới theo class đó |
| Xóa StorageClass sau khi đã có PV | **Không tự xóa data của PV đang tồn tại** và không tự thay policy của PV ấy |
| Sửa giá trị reclaimPolicy trên StorageClass | Không coi là cập nhật hồi tố những PV đã tồn tại; thao tác sửa class có ràng buộc API và quy trình quản trị |
| Sửa reclaim policy trên **PV cụ thể** | Là cách tác động đến lựa chọn reclaim của PV đó, cần xác minh quyền và thời điểm |

**Không lấy `kubectl get storageclass` làm bằng chứng cuối cùng cho chính sách của một PV cụ thể.** Đọc PV thực trước hành động xóa PVC.

### 2.3. Giá trị mặc định và legacy

| Giá trị | Ý nghĩa | Nhận xét |
| --- | --- | --- |
| **`Retain`** | Giữ PV/backend asset sau khi claim được giải phóng; cần reclaim thủ công | Phù hợp khi không muốn tự xóa dữ liệu, nhưng đòi quy trình thu hồi/cost |
| **`Delete`** | Controller/provisioner/driver cố gắng xóa PV và backend storage asset khi claim được giải phóng | Phổ biến ở dynamic provisioning; có **nguy cơ mất dữ liệu** |
| `Recycle` | Cơ chế làm sạch volume để dùng lại từ các hệ thống cũ | **Legacy/deprecated, không nên dùng** trên cluster Kubernetes hiện đại |

Khi `reclaimPolicy` không được cấu hình ở StorageClass, giá trị mặc định thông dụng cho dynamic provisioning là **`Delete`**. Với PV tạo thủ công và bỏ qua `persistentVolumeReclaimPolicy`, API mặc định thường là **`Retain`**. Tuy nhiên không bao giờ dựa vào trí nhớ về mặc định khi xóa dữ liệu: **đọc giá trị thực đã được API server lưu**.

## 3. Retain: giải phóng claim nhưng không tự giải phóng backend data

Một PV có:

~~~yaml
spec:
  persistentVolumeReclaimPolicy: Retain
~~~

Khi PVC đang Bound bị xóa **và đã qua các bước bảo vệ tài nguyên đang dùng**, Kubernetes thường chuyển PV từ `Bound` sang `Released`. **Backend volume không được hệ thống tự xóa theo chính sách Retain**, vì dữ liệu có thể còn cần khôi phục hoặc bàn giao.

~~~mermaid
flowchart TD
    A["PVC Bound với PV Retain"] --> B["Người vận hành yêu cầu xóa PVC"]
    B --> C{"PVC còn đang dùng bởi Pod?"}
    C -->|Có| WAIT["PVC có thể Terminating<br/>chờ Pod ngừng sử dụng"]
    C -->|Không hoặc đã an toàn| D["PVC object được xóa"]
    WAIT --> D
    D --> E["PV chuyển Released"]
    E --> F["PV và backend asset được giữ lại"]
    F --> G["Cần quy trình thủ công:<br/>kiểm tra, backup, thu hồi hoặc tái sử dụng"]
~~~

### 3.1. `Released` không có nghĩa volume tự động Available cho claim mới

Khi PVC cũ bị xóa, PV `Retain` thường vẫn chứa `spec.claimRef` tới **PVC cũ**. Binding này giúp ngăn một claim không liên quan vô tình chiếm data còn tồn tại.

~~~yaml
# Ví dụ trạng thái PV sau khi giải phóng claim; KHÔNG apply
apiVersion: v1
kind: PersistentVolume
metadata:
  name: pv-orders-archive
spec:
  persistentVolumeReclaimPolicy: Retain
  claimRef:
    namespace: staging
    name: orders-data
    uid: old-claim-uid
status:
  phase: Released
~~~

Nội dung rút gọn minh họa, không phải manifest PV hợp lệ để tạo mới. **Tạo một PVC mới cùng tên `orders-data` không tự khôi phục binding**, vì PVC mới có UID khác và PV cũ còn claimRef.

### 3.2. Retain không có nghĩa data đã được backup

Giữ backend asset sau xóa PVC **khác** với:

- Tạo bản backup có phiên bản, độc lập với volume nguồn.
- Có snapshot nhất quán với transaction/database.
- Bảo đảm data tồn tại khi node/zone/cloud account bị mất.
- Bảo đảm encryption keys/credentials còn để đọc dữ liệu.
- Chứng minh dữ liệu chưa bị xóa bởi người quản trị trực tiếp ở cloud console.

Một volume được giữ lại vẫn có thể hỏng, quá hạn retention, bị overwrite hoặc mất khóa mã hóa. **Retain giúp tránh xóa tự động trong một bước reclaim cụ thể; nó không phải chiến lược disaster recovery.**

### 3.3. Reclaim thủ công cần những quyết định nào?

Trước khi tái sử dụng một PV `Released`:

1. Xác minh PV thật sự do nhóm bạn quản lý; đối chiếu backend volume ID, PVC cũ và data classification.
2. Xác minh writer cũ đã dừng, volume đã detach/unmount đúng; không tạo double-writer.
3. Chụp snapshot/backup đã kiểm chứng nếu dữ liệu cần giữ.
4. Quyết định **tái sử dụng dữ liệu cũ**, **sao lưu rồi xóa sạch** hay **hủy asset**.
5. Nếu tái sử dụng, chuẩn bị PVC/PV binding mới theo runbook của storage team; kiểm tra access modes, topology, FS type, driver, permissions và UID.
6. Nếu hủy, xóa backend theo chính sách retention/secure deletion chính thức và cập nhật asset inventory/cost tracking.

**Không xóa `spec.claimRef` khỏi PV Bound hoặc Released của người khác chỉ để PVC Pending nhanh chóng được Bound.** Việc đó có thể nối Pod mới vào dữ liệu nhạy cảm hoặc volume đang được ứng dụng cũ ghi.

### 3.4. Các hậu quả vận hành của Retain

| Lợi ích | Chi phí/rủi ro đi kèm |
| --- | --- |
| Tránh xóa asset tự động khi PVC bị xóa nhầm | Volume mồ côi có thể tiếp tục **tính phí** |
| Tạo cơ hội kiểm tra và phục hồi dữ liệu | Rebinding thủ công, dễ sai `claimRef`/volumeHandle |
| Hỗ trợ quy trình bảo toàn dữ liệu trước migration | Phải dừng writer, quản lý fencing và topology |
| Cho phép quy trình tiêu hủy kiểm soát | Phải có owner, retention SLA và secure deletion |
| Có thể giúp điều tra sự cố | Dữ liệu còn lưu có thể chứa secret/PII cần kiểm soát |

**`Retain` giảm rủi ro xóa tự động nhưng tăng trách nhiệm của người vận hành.**

## 4. Delete: thu hồi tài nguyên có thể kéo theo xóa dữ liệu thật

PV có:

~~~yaml
spec:
  persistentVolumeReclaimPolicy: Delete
~~~

Khi PVC bị xóa và binding được giải phóng, controller/provisioner thường thực hiện **thu hồi PV bằng cách xóa tài nguyên lưu trữ bên dưới**, trong phạm vi driver/provisioner được cấu hình. Với nhiều CSI driver cloud disk, điều đó có thể là gọi thao tác `DeleteVolume` để xóa disk đang giữ bytes dữ liệu.

~~~mermaid
flowchart TD
    A["PVC Bound với PV Delete"] --> B["Yêu cầu xóa PVC"]
    B --> C["PVC protection chờ Pod ngừng dùng<br/>nếu còn active use"]
    C --> D["PVC bị xóa / binding giải phóng"]
    D --> E["PV reclaim controller / external-provisioner"]
    E --> F["Yêu cầu xóa backend asset<br/>theo driver"]
    F --> G{"Driver xóa thành công?"}
    G -->|Có| H["PV object được dọn<br/>backend volume không còn"]
    G -->|Không| I["PV/operation có thể pending/fail<br/>cần đọc Events/logs, không force"]
~~~

Đây là **đường đi mục tiêu thường gặp**, không phải cam kết một thứ tự sự kiện giống hệt ở mọi Kubernetes/CSI version. Controller có thể retry và finalizers có thể giữ API object cho đến khi hoàn tất cleanup.

### 4.1. Delete có phải luôn xóa mọi bytes và mọi bản sao?

**Không thể kết luận như vậy chỉ từ policy.** Phải phân biệt:

- **Backend volume chính:** có thể được xóa nếu provisioner/driver thực hiện Delete thành công.
- **Storage snapshots:** có thể tồn tại độc lập theo chính sách snapshot/controller/cloud.
- **Application backups:** có thể còn ở hệ thống khác.
- **Replicas/archives:** phụ thuộc backend và quy định retention riêng.
- **Physical secure erase:** không phải ngữ nghĩa được bảo đảm chỉ bằng `persistentVolumeReclaimPolicy: Delete`.

Với bảo mật/compliance, câu hỏi “backend đã xóa asset?” và “dữ liệu đã được xóa an toàn ở mọi bản sao?” là **hai phép kiểm chứng khác nhau**.

### 4.2. Delete không đồng nghĩa xóa tức thời

Ngay cả khi mọi thứ đúng, việc xóa có thể chậm do:

- Pod còn mount PVC và đang dùng file.
- VolumeAttachment chưa được detach.
- CSI controller chưa nhận hoặc chưa hoàn tất DeleteVolume.
- Cloud API rate limit, quota, trạng thái disk hoặc mạng lỗi.
- Snapshot/retention policy ở backend.
- Finalizers và vòng reconcile bất đồng bộ.

Thời gian xóa **không có SLA mặc định từ riêng ReclaimPolicy**. Không đặt retry script xóa liên tục hoặc remove finalizer để “tăng tốc” khi chưa hiểu hậu quả.

### 4.3. Không dùng Delete cho dữ liệu chưa có đường khôi phục

Đối với database, WAL, transaction store, tài liệu người dùng và dữ liệu được giữ theo quy định, phải xác định **nguồn backup/restore** trước khi dùng class/PV có policy Delete. Đặc biệt nguy hiểm khi namespace được dọn bằng automation hoặc GitOps prune mà PVC cũng nằm trong phạm vi bị xóa.

## 5. Recycle: giá trị lịch sử, không phải lựa chọn triển khai mới

`Recycle` từng mô tả một hình thức làm sạch volume bằng bước tái chế, sau đó đưa PV trở lại trạng thái có thể dùng. **Cơ chế này đã deprecated/không còn được khuyến nghị** trong Kubernetes hiện đại và hỗ trợ phụ thuộc loại volume/phiên bản rất hạn chế.

Không tạo StorageClass hoặc PV mới với `Recycle` để “giải quyết giữa Retain và Delete”. Thay vào đó:

- Chọn `Retain` và triển khai runbook thu hồi/tái sử dụng có kiểm soát.
- Chọn `Delete` nếu backend và dữ liệu cho phép xóa tự động.
- Với yêu cầu wipe/reuse, dùng công cụ storage/provisioner được tổ chức hỗ trợ, kiểm soát secure deletion và quyền truy cập.

**Đừng kỳ vọng Recycle tự xóa an toàn mọi dữ liệu nhạy cảm.**

## 6. Vòng đời PV và PVC: hiểu đúng các trạng thái

### 6.1. PV phases

| `status.phase` của PV | Ý nghĩa điển hình | Có thể suy ra data mất chưa? |
| --- | --- | --- |
| `Available` | PV chưa bound, đang sẵn sàng cho claim phù hợp | **Không** |
| `Bound` | PV đã ràng buộc với PVC | **Không** |
| `Released` | Claim trước bị xóa, PV chưa hoàn tất quá trình thu hồi/tái sử dụng | **Không**; với Retain thường giữ dữ liệu |
| `Failed` | Reclaim/provisioning hoặc volume operation có lỗi theo hệ thống | **Không**; cần bằng chứng backend |

`PVC.status.phase` thường có `Pending`, `Bound` hoặc `Lost` theo tình huống. **`PVC Terminating` ở cột STATUS của `kubectl` thường phản ánh deletionTimestamp/finalizer**, không phải một pha bảo đảm rằng dữ liệu đã xóa.

### 6.2. Trạng thái có thể chuyển như thế nào?

~~~mermaid
flowchart LR
    AV["PV Available"] -->|"PVC binding"| BO["PV Bound"]
    BO -->|"PVC bị xóa"| RE["PV Released"]
    RE -->|"Retain"| MAN["Giữ PV + backend;<br/>reclaim thủ công"]
    RE -->|"Delete"| DEL["Provisioner xóa backend<br/>và PV theo cơ chế"]
    RE -.->|"Lỗi reclaim"| FAIL["PV Failed / Events"]
    MAN -->|"Được người vận hành xử lý an toàn"| NEW["Available / PV mới<br/>theo quy trình storage"]
~~~

Sơ đồ rút gọn luồng chính, **không nói mọi PV bắt buộc đi qua từng phase theo thứ tự nhìn thấy được**. Trạng thái có thể thay đổi bất đồng bộ; một PV Delete được dọn quá nhanh để bạn kịp thấy Released.

### 6.3. claimRef và data ownership

Khi PV Bound, trường `spec.claimRef` thường chứa:

~~~yaml
claimRef:
  apiVersion: v1
  kind: PersistentVolumeClaim
  namespace: team-a
  name: app-data
  uid: "old-uid-example"
~~~

Không chỉ đọc `name`. Nếu có một PVC mới cùng tên nhưng UID mới, đó **không phải** claim cũ. Trong tình huống Retain, claimRef còn trỏ tới UID cũ là dấu hiệu volume chưa được release lại để binder chọn claim mới.

**Không sửa claimRef như thao tác khắc phục phổ thông khi PVC bị Pending.** Trước tiên phải hiểu dữ liệu nằm trong volume và writer cũ đã được fencing/stop hay chưa.

## 7. Xóa PVC khác xóa PV trực tiếp

Đây là điểm then chốt của tiêu đề bài. Có hai loại đối tượng:

~~~text
kubectl delete pvc <claim> -n <namespace>
kubectl delete pv  <volume>
~~~

Hai lệnh tác động **khác API objects**, đi qua protection/finalizer/controller khác nhau và không được thay thế cho nhau.

### 7.1. Xóa PVC: yêu cầu giải phóng claim

Với PVC Bound vào PV:

1. API server nhận yêu cầu xóa PVC nếu principal có quyền.
2. PVC đang được Pod active sử dụng có thể giữ ở trạng thái `Terminating` nhờ `kubernetes.io/pvc-protection`.
3. Khi an toàn để xóa claim, object PVC biến mất khỏi API.
4. PV mất binding với claim đang tồn tại và được xử lý theo **`PV.spec.persistentVolumeReclaimPolicy`**.
5. Với `Retain`, PV/asset thường ở lại `Released`; với `Delete`, controller/driver sẽ cố thu hồi backend.

**Không dùng câu “xóa PVC luôn chỉ xóa metadata”.** Với `Delete`, việc xóa claim có thể mở đầu quá trình xóa volume thật.

### 7.2. Xóa PV: yêu cầu xóa object đại diện volume

Khi bạn chạy `kubectl delete pv TEN_PV`, bạn đang yêu cầu xóa **PV cluster-scoped**, không chỉ ngắt mount của một Pod. Các kết quả phụ thuộc:

- PV hiện `Bound` hay đã `Released`/`Available`?
- PV còn claimRef tới PVC hợp lệ hay không?
- `persistentVolumeReclaimPolicy` đang là gì?
- PV được provision bởi CSI/external provisioner hay driver khác?
- Kubernetes/CSI version có các protection/finalizers nào?
- Backend asset còn gắn/đang được sử dụng, DeleteVolume có thể thành công không?

**Đặc biệt:** `Retain` trong quá trình PVC reclaim **không nên được hiểu là “xóa bất kỳ PV object nào cũng bảo đảm dữ liệu an toàn mãi mãi”.** Với PV được Retain, xóa object có thể khiến Kubernetes **mất bản ghi quản lý/claimRef** trong khi backend asset còn tồn tại, tạo **volume mồ côi**. Với PV có `Delete` và CSI finalizer tương ứng, xóa PV có thể dẫn tới việc provisioner xử lý xóa backend — phải kiểm tra implementation và version.

### 7.3. Khi PV đang Bound, Kubernetes có thể trì hoãn xóa

PV có finalizer bảo vệ như `kubernetes.io/pv-protection` khi còn gắn claim. API server có thể ghi `metadata.deletionTimestamp` nhưng **chưa xóa PV object**, chờ ràng buộc được giải quyết.

Tương tự, PVC còn được Pod sử dụng có thể giữ `kubernetes.io/pvc-protection`. Điều này giúp tránh một số lỗi xóa ngẫu nhiên nhưng **không phải backup** và **không cấp phép cho bạn bypass finalizer**.

### 7.4. Finalizers của CSI có ý nghĩa gì?

Trong các phiên bản Kubernetes/CSI phù hợp, PV được cấp phát bằng CSI có thể có finalizer như:

~~~yaml
metadata:
  finalizers:
    - kubernetes.io/pv-protection
    - external-provisioner.volume.kubernetes.io/finalizer
~~~

Hoặc trong những trường hợp/provisioner khác có `kubernetes.io/pv-controller`. Danh sách **phụ thuộc PV source, controller và phiên bản**; không phải mọi PV đều có đúng hai dòng mẫu.

Mục tiêu của các finalizer liên quan reclaim là giúp backend cleanup được xử lý đúng trước khi PV API object biến mất theo chính sách `Delete`, kể cả một số tình huống xóa PVC/PV khác thứ tự trên các phiên bản hỗ trợ. **Không tự động xóa finalizer bằng patch để chữa `Terminating`**, vì có thể:

- Mất tín hiệu/record để provisioner dọn backend.
- Để lại disk mồ côi và tiếp tục bị tính phí.
- Tạo rủi ro data còn tồn tại ngoài kiểm soát.
- Che lỗi CSI detach/DeleteVolume cần được xử lý.

Nếu finalizer kẹt, kiểm tra lý do và hệ thống sở hữu finalizer trước; chỉ đội vận hành storage theo runbook mới quyết định xử lý thủ công.

### 7.5. Việc xóa theo thứ tự PVC rồi PV khác PV rồi PVC

| Thứ tự/thao tác | Với `Retain` | Với `Delete` | Cảnh báo |
| --- | --- | --- | --- |
| Xóa **PVC** sau khi Pod ngừng dùng | PV thường `Released`, backend giữ lại | Provisioner cố xóa backend và PV | Phải đọc **policy trên PV thật** |
| Yêu cầu xóa **PVC khi Pod còn dùng** | PVC có thể `Terminating` cho tới khi không còn active use | Tương tự protection trước reclaim Delete | Không force-finalizer |
| Yêu cầu xóa **PV khi PVC còn Bound** | Có thể bị bảo vệ/trì hoãn; rủi ro mất quản lý backend nếu xóa thành công | Có thể bị bảo vệ/trì hoãn; driver/finalizer xử lý xóa khi điều kiện phù hợp | Không phải cách chuẩn để “dọn claim” |
| Xóa **PV Released với Retain** | PV API object mất; backend có thể còn nhưng trở thành asset phải quản lý ngoài Kubernetes | Không áp dụng cùng trạng thái policy nếu hiện là Retain | Cần lưu thông tin backend handle trước |
| Xóa **PV có Delete** trực tiếp | Không áp dụng nếu PV hiện Delete | Có thể kích hoạt cleanup backend tùy cơ chế CSI/provisioner; các finalizers mới giúp bảo đảm thứ tự | Không suy ra “chỉ xóa metadata” |
| Xóa **namespace** chứa PVC | PVC namespaced bị đưa vào lifecycle delete; PV vẫn cluster-scoped | Có thể kích hoạt reclaim xóa volume thật | Nguy cơ lớn khi teardown/GitOps prune |

**Không có quy tắc an toàn chung là “cứ xóa PV trước để bảo toàn data” hoặc “cứ xóa PVC trước sẽ không động disk”.** Lựa chọn đúng cần dựa vào policy, lifecycle, owner và bằng chứng backend.

## 8. Thay đổi ReclaimPolicy trước khi xóa: cần kiểm chứng PV cụ thể

Một StorageClass có thể khai báo `reclaimPolicy: Delete` cho volume cấp phát động. Khi application owner nhận ra dữ liệu cần được giữ, họ có thể cần thay đổi **`spec.persistentVolumeReclaimPolicy` trên PV đã được provision** trước khi xóa PVC.

### 8.1. Đọc chuỗi binding trước khi có bất kỳ thao tác ghi nào

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pvc TEN_PVC -o wide
kubectl -n TEN_NAMESPACE get pvc TEN_PVC -o yaml
kubectl -n TEN_NAMESPACE get pvc TEN_PVC \
  -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl get pv TEN_PV -o yaml
kubectl get storageclass TEN_STORAGE_CLASS -o yaml
~~~

**Thay placeholder bằng tên thật lấy từ kết quả trước**. Lưu ý `PVC.spec.volumeName` có thể rỗng khi PVC chưa Bound, đặc biệt với `volumeBindingMode: WaitForFirstConsumer`. Trong trường hợp đó, đừng đoán PV name; hãy tìm hiểu binding/scheduling trước.

Khi đọc PV, xác nhận tối thiểu:

- `metadata.name` và `metadata.uid` của PV.
- `spec.claimRef.namespace/name/uid` có trỏ tới đúng claim dự kiến không.
- `spec.persistentVolumeReclaimPolicy` là `Retain` hay `Delete`.
- `spec.csi.driver`/`volumeHandle` hoặc volume source liên quan, nhưng **không in các thông tin nhạy cảm không cần thiết**.
- `status.phase`, `metadata.deletionTimestamp` và `metadata.finalizers`.
- Người/ứng dụng sở hữu claim, hạ tầng backend và dữ liệu.

### 8.2. Một thao tác patch phải được đặt sau change review

Khi **và chỉ khi** PV cụ thể đã được xác nhận thuộc quyền quản lý, data owner chấp thuận và việc giữ backend là mục tiêu:

~~~bash
# MẪU HÀNH ĐỘNG GHI, KHÔNG CHẠY TRONG PRODUCTION NẾU CHƯA PHÊ DUYỆT
# Bash-style quoting; TEN_PV là PV đã kiểm chứng, KHÔNG phải tên PVC
kubectl patch pv TEN_PV \
  -p '{"spec":{"persistentVolumeReclaimPolicy":"Retain"}}'
~~~

Hoặc trong một runbook quản trị được kiểm soát, sử dụng công cụ GitOps/manifest tương ứng. **Quyền `patch persistentvolumes` là quyền cluster-scoped nhạy cảm**, thường chỉ đội nền tảng/storage nên có.

Sau khi patch, **đọc lại PV từ API server**:

~~~bash
kubectl get pv TEN_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv TEN_PV -o yaml
~~~

Chỉ khi đã xác minh **chính PV ấy** hiện `Retain` mới được cân nhắc bước xóa claim theo runbook đã phê duyệt. Nếu PV đã ở trạng thái deletion/reclaim đang chạy, **đổi field không chắc đảo ngược thao tác xóa backend đã khởi phát**; cần dừng và làm việc với đội storage.

### 8.3. StorageClass đã đổi không có nghĩa PV cũ tự đổi

Ví dụ:

~~~text
Ngày 1:
  StorageClass fast: reclaimPolicy Delete
  PVC data-a → PV pvc-a: Delete

Ngày 5:
  Tổ chức chuyển sang StorageClass khác có reclaimPolicy Retain
  PVC data-a vẫn → PV pvc-a: Delete

Ngày 6:
  Xóa PVC data-a
  PV pvc-a vẫn được xử lý theo policy của chính nó
~~~

StorageClass là **template cho provisioning**, không phải một controller luôn đồng bộ `reclaimPolicy` xuống các PV đã tồn tại. Trong nhiều trường hợp, trường của StorageClass có tính bất biến và cần quy trình tạo class mới thay vì sửa class cũ. Đừng khuyến nghị `kubectl edit storageclass` như giải pháp hồi tố mặc định.

### 8.4. Thay Retain về Delete không phải thao tác cleanup vô hại

Một PV `Released` chứa dữ liệu cũ nếu bị chuyển thành `Delete` có thể bước vào quá trình xóa backend theo controller/provisioner. Trước khi thay:

1. Xác nhận dữ liệu được phép tiêu hủy và không còn nghĩa vụ retention/legal hold.
2. Xác nhận không còn writer/reader cần data.
3. Xác nhận backup/snapshot theo yêu cầu đã độc lập và có thể restore.
4. Xác minh driver, backend asset ID và reclaim behavior.
5. Có change ticket, người phê duyệt và kế hoạch đối soát cloud asset.

Đừng dùng patch `Delete` trên PV không rõ nguồn chỉ để làm danh sách `Released` ngắn đi.

## 9. StatefulSet PVC retention policy khác PV ReclaimPolicy

StatefulSet đặt tên Pod ổn định theo ordinal, ví dụ `db-0`, và thường dùng `volumeClaimTemplates` để mỗi Pod có PVC riêng. Có **hai chính sách khác nhau** cần phân biệt:

1. **StatefulSet PVC retention policy**: controller có tự xóa PVC được tạo từ `volumeClaimTemplates` khi StatefulSet bị xóa hoặc scale down không?
2. **PV reclaim policy**: sau khi **PVC thật sự bị xóa**, PV/backend được giữ lại hay được xóa theo `Retain`/`Delete`?

### 9.1. StatefulSet PVC retention policy điều khiển ai xóa claim

Ví dụ:

~~~yaml
# ĐOẠN StatefulSet.spec, KHÔNG phải manifest hoàn chỉnh
persistentVolumeClaimRetentionPolicy:
  whenDeleted: Retain
  whenScaled: Retain
~~~

Hai giá trị `Retain`/`Delete` ở đây **không phải** `PersistentVolume.spec.persistentVolumeReclaimPolicy`:

- `whenDeleted` xét hành vi PVC khi **StatefulSet bị xóa** theo cơ chế hỗ trợ.
- `whenScaled` xét PVC của replica bị loại khi **scale down** theo cơ chế hỗ trợ.
- Thông thường mặc định giữ PVC khi không cấu hình retention policy, nhưng phải đọc **StatefulSet spec và controller/version thực tế**.
- Chính sách này liên quan PVC từ `volumeClaimTemplates`, không tự áp cho mọi PVC được một Pod mount.

Nếu StatefulSet configured `whenDeleted: Delete`, PVC được controller quản lý theo chính sách đó có thể bị xóa khi StatefulSet bị xóa. **Sau đó** PV reclaim policy mới quyết định bước lưu trữ bên dưới.

### 9.2. Ma trận hai chính sách độc lập

| StatefulSet PVC retention khi xóa/scale | PV ReclaimPolicy | Kết quả thường gặp |
| --- | --- | --- |
| **Retain** | **Delete** | PVC vẫn tồn tại khi sự kiện StatefulSet tương ứng xảy ra; **chưa** kích hoạt reclaim chỉ vì StatefulSet bị xóa. Nếu PVC bị xóa sau đó, PV có thể bị xóa backend |
| **Retain** | **Retain** | PVC vẫn tồn tại; nếu về sau claim bị xóa, PV/backend được giữ lại để reclaim thủ công |
| **Delete** | **Retain** | Controller có thể xóa PVC theo chính sách; PV chuyển `Released` và backend giữ lại |
| **Delete** | **Delete** | Controller có thể xóa PVC, rồi provisioner có thể xóa cả backend volume |

**Nguy cơ mất dữ liệu lớn nhất là nhầm “StatefulSet xóa Pod” với “StatefulSet controller xóa cả PVC” và không kiểm tra PV policy.**

### 9.3. Ví dụ StatefulSet có volumeClaimTemplates

~~~yaml
# MANIFEST MINH HỌA, KHÔNG apply
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: ledger
spec:
  serviceName: ledger-peers
  replicas: 2
  persistentVolumeClaimRetentionPolicy:
    whenDeleted: Retain
    whenScaled: Retain
  selector:
    matchLabels:
      app: ledger
  template:
    metadata:
      labels:
        app: ledger
    spec:
      containers:
        - name: app
          image: example.invalid/company/ledger:v1
          volumeMounts:
            - name: ledger-data
              mountPath: /var/lib/ledger
  volumeClaimTemplates:
    - metadata:
        name: ledger-data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: REPLACE_WITH_APPROVED_CLASS
        resources:
          requests:
            storage: 10Gi
~~~

`example.invalid` và StorageClass placeholder không dùng được trực tiếp. Kể cả khi StatefulSet có `whenDeleted: Retain`, **một lệnh xóa PVC riêng lẻ** vẫn có thể kích hoạt PV reclaim. Không dùng StatefulSet retention policy như bảo hiểm chống lại quản trị viên hoặc automation xóa claim trực tiếp.

### 9.4. Dọn StatefulSet hoặc namespace cần kế hoạch dữ liệu riêng

Trước khi xóa StatefulSet/namespace:

- Liệt kê PVC tạo bởi từng ordinal và PV tương ứng.
- Đọc `persistentVolumeClaimRetentionPolicy` của StatefulSet.
- Đọc **`persistentVolumeReclaimPolicy` của từng PV**.
- Kiểm tra Pod/volume attachments và quy trình tắt database.
- Xác minh backup/restore, replication/quorum, encryption keys.
- Xem deletion propagation/cascade, owner references, GitOps/Helm hooks và automations.

Đừng dùng `kubectl delete namespace` làm “cleanup thử” nếu namespace chứa PVC dữ liệu thật.

## 10. Helm, GitOps, operator và các controller có thể xóa PVC gián tiếp

Người vận hành thường không trực tiếp gõ `kubectl delete pvc`. PVC có thể mất vì:

- Manifest PVC bị loại khỏi repository GitOps và công cụ **prune** theo policy.
- Một Helm upgrade/uninstall hoặc hook/operator dọn resources theo quy tắc sở hữu.
- Xóa namespace hoặc ứng dụng được controller quản lý.
- StatefulSet configured PVC deletion cho scale-down/deletion.
- Generic ephemeral volume tạo PVC có ownerRef tới Pod và PVC bị GC khi Pod bị xóa.
- Một cleanup script quét “không còn dùng” nhưng không đánh giá data owner.

### 10.1. Ma trận “ai xóa đối tượng nào?”

| Hành động ban đầu | Đối tượng có thể bị xóa | ReclaimPolicy PV bắt đầu quan trọng khi nào? |
| --- | --- | --- |
| Deployment rolling restart | Pod cũ → Pod mới | **Không** kích hoạt reclaim PVC nếu PVC vẫn còn |
| Xóa Pod mount PVC thông thường | Pod | PVC thường còn; chỉ nếu controller/owner policy khác xóa PVC |
| Xóa PVC trực tiếp | PVC | Khi claim được xóa/giải phóng và PV được reclaim |
| Xóa namespace | Tài nguyên namespaced gồm PVC | Khi PVC trong namespace bị xóa theo lifecycle |
| StatefulSet scale down với `whenScaled: Delete` | Pod và PVC liên quan theo cơ chế | Khi PVC thực sự bị xóa |
| StatefulSet delete với `whenDeleted: Delete` | PVC liên quan theo cơ chế | Khi PVC bị xóa |
| Generic ephemeral Pod bị xóa | PVC generated thuộc Pod theo ownerRef | Khi PVC bị GC/xóa |
| Xóa PV trực tiếp | PV object, phụ thuộc protection/finalizers | Không phải cùng workflow “PVC được giải phóng”; có thể có backend delete theo driver/finalizers |
| Xóa StorageClass | StorageClass | Không tự xóa PVC/PV hiện hữu vì riêng hành động này |

Helm có những cơ chế đặc thù cho PVC của chart/workload; **không suy ra “Helm uninstall luôn giữ PVC” hoặc “luôn xóa PVC”**. Phải đọc manifests, hooks, annotations, ownership và policy của hệ thống triển khai thực tế.

### 10.2. PVC có phải đối tượng được GitOps quản lý không?

Một PVC có thể được operator tạo thay vì một manifest được commit trực tiếp. Nếu bạn xóa PVC bằng tay nhưng controller vẫn có desired state để tạo lại, một **PVC mới cùng tên với UID mới** có thể xuất hiện.

Điều này không tự đồng nghĩa PV Retain cũ sẽ được bind lại. Nếu PV cũ đang `Released` với claimRef UID cũ, claim mới có thể chờ một PV khác hoặc kích hoạt dynamic provisioning mới; điều đó dẫn tới **dữ liệu cũ bị bỏ quên** và ứng dụng có thể khởi chạy với volume trống.

**Đừng coi “PVC mới Bound và Pod Running” là bằng chứng dữ liệu cũ đã được khôi phục.** Kiểm tra volumeHandle, filesystem contents/checksum và application consistency theo quy trình.

### 10.3. Generic ephemeral volume có đặc tính xóa claim theo Pod

Đoạn Pod spec minh họa:

~~~yaml
# ĐOẠN spec.volumes, KHÔNG apply
volumes:
  - name: temp-claim
    ephemeral:
      volumeClaimTemplate:
        spec:
          accessModes: ["ReadWriteOnce"]
          storageClassName: REPLACE_WITH_APPROVED_CLASS
          resources:
            requests:
              storage: 1Gi
~~~

Đây là **generic ephemeral volume**, trong đó Kubernetes tạo PVC gắn ownerRef với Pod. Khi Pod bị xóa, generated PVC được thiết kế bị xóa theo garbage collection, sau đó **PV reclaim policy vẫn quyết định hậu quả backend**.

Do đó `ephemeral` trong Pod spec **không bảo đảm backend được xóa sạch**. Với `Retain` có thể còn volume mồ côi; với `Delete` backend có thể bị xóa. Không dùng generic ephemeral volume làm nguồn lưu dữ liệu phải sống lâu hơn Pod.

## 11. VolumeSnapshot, backup và ReclaimPolicy là ba cơ chế khác nhau

Một snapshot có thể được quản lý qua các tài nguyên CSI snapshot API nếu cluster đã cài CRDs, snapshot controller và driver hỗ trợ. Ví dụ:

~~~text
PVC app-data → PV → backend disk
       |
       | Snapshot operation (khi được hỗ trợ)
       v
VolumeSnapshot → VolumeSnapshotContent → backend snapshot
~~~

**ReclaimPolicy của PV** không tự quyết định vòng đời của một `VolumeSnapshotContent`. Snapshot API có những chính sách riêng, như `deletionPolicy` của VolumeSnapshotClass/VolumeSnapshotContent liên quan snapshot backend.

### 11.1. Reclaim của PV không phải Snapshot deletionPolicy

| Chính sách | Áp dụng trên | Điều khiển |
| --- | --- | --- |
| `PV.spec.persistentVolumeReclaimPolicy` | PersistentVolume | Phương thức thu hồi PV/backend khi claim bị giải phóng |
| `StorageClass.reclaimPolicy` | StorageClass | Giá trị reclaim mặc định cho PV được cấp phát từ class |
| `StatefulSet.spec.persistentVolumeClaimRetentionPolicy` | StatefulSet | PVC tạo từ volumeClaimTemplates được giữ/xóa khi scale hoặc xóa StatefulSet |
| `VolumeSnapshotClass.deletionPolicy` | VolumeSnapshotClass | Cách xử lý snapshot backend khi snapshot contents được thu hồi |
| Policy backup bên ngoài | Backup system | Retention, encryption, offsite, integrity và restore của backup |

Đừng dùng cùng chữ `Retain`/`Delete` để suy ra chúng là **cùng một policy**.

### 11.2. Snapshot không tự luôn nhất quán với database

Một volume snapshot có thể ghi lại block/device state tại một thời điểm, nhưng database đang ghi có thể cần **quiesce**, checkpoint, backup plugin, transactional snapshot hoặc phối hợp application-level. Snapshot cũng có thể nằm trong cùng tài khoản/vùng và chịu những rủi ro chung với disk nguồn.

Để gọi là backup đáng tin cậy, phải có:

- Data owner xác nhận tập dữ liệu được bảo vệ.
- Consistency model phù hợp ứng dụng.
- Retention và vị trí lưu độc lập khi cần.
- Quyền restore và encryption keys sẵn sàng.
- Thử nghiệm **khôi phục thật** theo RPO/RTO mục tiêu.

**Không xóa PVC có policy Delete chỉ vì nhìn thấy một VolumeSnapshot object mà chưa xác minh snapshot backend và quy trình restore.**

### 11.3. Delete PV có tự xóa snapshot không?

Không có câu trả lời chung từ riêng PV ReclaimPolicy. Snapshot lifecycle có thể độc lập hoặc phụ thuộc backend/cloud retention policy. Phải kiểm tra `VolumeSnapshotContent`, deletion policy, CSI driver và backend snapshots hiện có. Ngay cả khi disk chính bị xóa, snapshots có thể tiếp tục **tính phí** và chứa dữ liệu nhạy cảm.

## 12. Dữ liệu an toàn và chi phí: hai mặt của vòng đời storage

### 12.1. Rủi ro mất dữ liệu của Delete

Một thao tác xóa namespace staging tưởng là vô hại có thể xóa:

~~~text
namespace staging
  └── PVC data-postgres (Bound)
        └── PV pv-abc (Delete)
              └── cloud disk X
~~~

Nếu no-backup hoặc backup chưa được kiểm chứng, cleanup này có thể gây **mất dữ liệu không thể khôi phục**.

### 12.2. Rủi ro chi phí của Retain

Ngược lại:

~~~text
PVC data-postgres bị xóa
  → PV pv-abc Released, Retain
  → cloud disk X vẫn tồn tại
  → không Pod nào mount disk
  → billing vẫn tiếp tục theo backend
~~~

Một PV `Released` nhiều tháng có thể là **dữ liệu cần giữ theo pháp lý**, **backup không chính thức** hoặc **asset mồ côi**. Không quyết định xóa chỉ dựa tuổi của PV.

### 12.3. Bảng câu hỏi trước khi reclaim

| Câu hỏi | Vì sao quan trọng? |
| --- | --- |
| Ai sở hữu PVC/PV/dữ liệu? | Quyền chấp thuận xóa hoặc lưu giữ |
| Có dữ liệu cá nhân, bí mật, khóa hay audit logs? | Retention, encryption và secure deletion |
| Có backup/restore kiểm chứng được không? | Mất disk có thể dẫn tới mất dữ liệu |
| Đây là production, staging có dữ liệu thật hay lab giả? | Mức rủi ro khác nhau; staging không mặc định disposable |
| PV source/volumeHandle trỏ backend asset nào? | Tránh xóa nhầm disk |
| StorageClass/PV có ReclaimPolicy gì? | Dự đoán workflow thu hồi |
| Pod/StatefulSet/controller nào còn dùng PVC? | Tránh cắt ứng dụng hoặc xóa khi đang mount |
| CSI driver hỗ trợ Delete/Retain thế nào? | Finalizers, detach và cleanup khác nhau |
| Đã có snapshot độc lập chưa? | Khả năng rollback/restore |
| Sau Retain ai dọn asset, khi nào? | Tránh storage orphan và chi phí kéo dài |

### 12.4. Bảo mật và quyền thao tác

PV là tài nguyên phạm vi cluster. Principal có quyền sửa/xóa PV có thể ảnh hưởng volume của nhiều namespace, không chỉ một nhóm ứng dụng. PVC là tài nguyên namespaced nhưng xóa PVC có thể kích hoạt **xóa backend asset** do provisioner thực hiện với quyền hạ tầng cao.

Vì vậy:

- RBAC cấp tối thiểu quyền `delete/patch persistentvolumeclaims` cho người cần.
- Quyền `patch/delete persistentvolumes` thường thuộc đội storage/platform, có audit/change control.
- Admission policy hoặc quy trình review nên bảo vệ workloads/dữ liệu quan trọng.
- Không nhầm Kubernetes RoleBinding với quyền xóa disk bằng cloud console: hai miền quyền riêng.
- StorageClass public/default nên được kiểm soát theo workload tier và data classification.
- Có inventory PV/volumeHandle/owner và monitor PV `Released` lâu ngày.

**Xóa một PVC namespaced vẫn có thể kích hoạt hành động phá hủy cluster/cloud**, nên không dùng quyền namespace như căn cứ duy nhất rằng thao tác xóa là vô hại.

## 13. Chọn Retain hay Delete theo yêu cầu phục hồi

Không có một policy tốt nhất cho mọi volume. Quyết định thường phải căn cứ vào **loại dữ liệu**, **tuổi thọ workload**, **backup**, **chi phí** và **đội chịu trách nhiệm reclaim**.

| Workload/tình huống | Hướng lựa chọn thường gặp | Điều kiện bắt buộc |
| --- | --- | --- |
| Dữ liệu database production | Cân nhắc `Retain` và governance nghiêm ngặt | Backup/restore, replication, encryption, runbook reclaim |
| Dữ liệu audit hoặc retention bắt buộc | Thường cần chính sách giữ và backup độc lập | Phân loại dữ liệu, chính sách pháp lý, secure disposal |
| PVC của môi trường CI thử nghiệm hoàn toàn disposable | Có thể `Delete` | Không chứa dữ liệu thật, quota/cost và cleanup có chủ |
| Cache tái tạo được | Có thể `Delete` hoặc dùng ephemeral storage phù hợp | Cache miss không làm mất nghiệp vụ |
| Data migration giữa cluster | Thường cần `Retain` tạm thời theo kế hoạch | Stop writer, snapshot, import/rebind an toàn |
| PVC của Job tính toán có output cần giữ | Cân nhắc external store hoặc `Retain` có kiểm soát | Output phải được commit/backup trước xóa |
| Generic ephemeral volume | Thường phù hợp dữ liệu tạm theo Pod | Reclaim policy backend phải phù hợp cost/security |
| Volume dùng để kiểm chứng sự cố | Có thể chuyển sang `Retain` **trước thao tác xóa** | Phê duyệt incident/forensics và dữ liệu nhạy cảm |

### 13.1. Quy trình quyết định tối thiểu

~~~mermaid
flowchart TD
    A["Định xóa PVC/PV"] --> B{"Đã xác định owner + backend asset?"}
    B -->|Chưa| STOP["DỪNG: inventory, hỏi data owner"]
    B -->|Rồi| C{"Dữ liệu được phép mất hoàn toàn?"}
    C -->|Không| D["Kiểm tra Retain, backup và restore"]
    C -->|Có| E["Kiểm tra Delete và cleanup policy"]
    D --> F{"Writer đã dừng và backup đạt?"}
    F -->|Không| STOP
    F -->|Có| G["Runbook reclaim có kiểm soát"]
    E --> H{"Tài nguyên chỉ thuộc lab/disposable?"}
    H -->|Không rõ| STOP
    H -->|Có| G
    G --> I["Quan sát PVC/PV/CSI/backend sau hành động"]
~~~

**Đổi policy không thay thế việc xác nhận yêu cầu dữ liệu.** Trong trường hợp cần giữ dữ liệu nhưng chưa có phương án restore, chọn `Retain` trước PVC deletion có thể giúp tránh xóa tự động, nhưng vẫn phải có storage team và xử lý backup đúng.

### 13.2. Phân biệt "muốn giải phóng Kubernetes claim" và "muốn tiêu hủy backend"

Nếu mục tiêu là **ngừng một ứng dụng dùng storage**:

- Scale down/stop writer theo quy trình.
- Xác minh việc detach/mount.
- Giữ PVC nếu còn cần data hoặc có kế hoạch restore.
- Không xóa PVC chỉ để Pod dừng.

Nếu mục tiêu là **xóa toàn bộ dữ liệu đã hết retention**:

- Có phê duyệt data owner.
- Xác minh đúng PVC/PV/backend ID.
- Quyết định Delete hoặc backend deletion theo cơ chế hỗ trợ.
- Đối soát cả snapshots, backups, encryption keys, billing và asset inventory.

Hai mục tiêu khác nhau có thể đòi **các bước khác nhau**. Không trộn việc giảm replica, xóa Pod, xóa PVC và xóa PV thành một lệnh cleanup duy nhất.

## 14. Bài thực hành A — Kiểm tra reclaim mà không xóa gì

Phần này **chỉ đọc Kubernetes API**, phù hợp nhất khi mới làm quen với storage. Không cần quyền xóa PVC/PV, không cần tạo StorageClass, không động tới backend storage.

### 14.1. Điều kiện thực hiện

- Đang ở cluster/namespace **được phép quan sát**.
- Có ít nhất một PVC thật đã Bound và được data owner đồng ý cho xem metadata.
- Có quyền đọc PVC/PV/StorageClass tương ứng. Một số môi trường giới hạn quyền đọc PV vì PV là tài nguyên cluster-scoped.
- Không in vào báo cáo bí mật trong PV CSI source hoặc annotations chưa được phê duyệt.

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pvc
kubectl -n TEN_NAMESPACE describe pvc TEN_PVC
~~~

Ghi tên PVC, namespace, `STATUS`, `VOLUME` và `STORAGECLASS` từ kết quả thực tế. Nếu claim `Pending` và `VOLUME` trống, **chưa có PV cụ thể để kiểm tra reclaim policy**.

### 14.2. Liên hệ PVC với PV thật

~~~bash
kubectl -n TEN_NAMESPACE get pvc TEN_PVC \
  -o jsonpath='{.spec.volumeName}{"\n"}'
kubectl get pv TEN_PV
kubectl describe pv TEN_PV
~~~

`TEN_PV` là tên thật ở `PVC.spec.volumeName`. Với lệnh `describe pv`, chú ý `Reclaim Policy` và `Claim` nhưng **đối chiếu chính PV spec** nếu cần bằng chứng có cấu trúc.

~~~bash
kubectl get pv TEN_PV \
  -o jsonpath='{.status.phase}{"\n"}'
kubectl get pv TEN_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv TEN_PV \
  -o jsonpath='{.spec.claimRef.namespace}{"/"}{.spec.claimRef.name}{"\n"}'
kubectl get pv TEN_PV \
  -o jsonpath='{.spec.claimRef.uid}{"\n"}'
kubectl get pv TEN_PV \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
~~~

Kết quả `status.phase=Bound` cùng claimRef đúng namespace/name/UID chứng minh binding hiện tại; **không chứng minh backup đã an toàn**.

### 14.3. Đọc StorageClass để so với PV

~~~bash
kubectl -n TEN_NAMESPACE get pvc TEN_PVC \
  -o jsonpath='{.spec.storageClassName}{"\n"}'
kubectl get storageclass TEN_CLASS -o yaml
~~~

So sánh:

| Thông tin | PVC | PV | StorageClass |
| --- | --- | --- | --- |
| Tên/namespace | `metadata.name/namespace` | `metadata.name` cluster-scoped | `metadata.name` cluster-scoped |
| Đối tượng binding | `spec.volumeName` | `spec.claimRef` | Cấu hình provisioner |
| Reclaim | Không có trường `PVC.spec.reclaimPolicy` | **`spec.persistentVolumeReclaimPolicy`** | `reclaimPolicy` làm mẫu cho PV cấp mới |
| Storage size | `spec.resources.requests.storage` | `spec.capacity.storage` | Không phải size của mọi PV |
| Driver | `storageClassName` gián tiếp | `spec.csi.driver` hoặc source khác | `provisioner` |

Nếu PV policy khác StorageClass hiện tại, **không vội cho rằng cluster hỏng**: PV có thể là volume tạo thủ công, class có thể đã thay lịch sử, hoặc PV policy từng được quản trị viên sửa. Chính PV là nguồn đúng để dự đoán reclaim đối với claim đang Bound.

### 14.4. Đánh giá tình huống bằng bảng, không xóa dữ liệu

Điền bảng từ môi trường được phép:

| Câu hỏi | Giá trị bạn quan sát |
| --- | --- |
| Namespace/PVC | … |
| PVC UID | … |
| PV name/UID | … |
| PV phase | … |
| PV ReclaimPolicy | … |
| StorageClass ReclaimPolicy | … |
| ClaimRef có khớp PVC hiện tại? | … |
| Có protection/CSI finalizer? | … |
| Có Pod đang dùng claim? | … |
| Nếu **giả định xóa PVC**, backend theo policy sẽ được giữ hay có thể bị xóa? | … |
| Cần thêm bằng chứng gì trước khi thực sự xóa? | … |

**PASS phần A:** bạn giải thích được hậu quả giả định khi xóa PVC mà **không chạy lệnh xóa**. Nếu thiếu RBAC đọc PV/StorageClass, ghi `BLOCKED: insufficient read permission` và nhờ storage team cung cấp metadata tối thiểu.

## 15. Bài thực hành B — Retain trong namespace lab cô lập

Đây là phần **tùy chọn và có bước xóa PVC thật**. Chỉ thực hiện trên cluster thử nghiệm, với **dữ liệu giả hoàn toàn disposable** và **StorageClass đã được hạ tầng phê duyệt có `reclaimPolicy: Retain`**. Lab có thể tạo **backend volume thật và chi phí lưu trữ**, nên phải có owner chịu trách nhiệm **dọn backend sau lab**.

**Nếu không có StorageClass Retain được phê duyệt, không chạy phần này.** Phần A và bảng tình huống đã đủ để học ngữ nghĩa; không tự tạo StorageClass cluster-scoped, không dùng default StorageClass Delete rồi xóa PVC để “xem điều gì xảy ra”.

### 15.1. Preflight: đúng cluster, class và người chịu trách nhiệm cleanup

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl get storageclasses
kubectl get namespace pv-reclaim-lab
~~~

Xác nhận với storage team:

1. Đây là cluster **không có dữ liệu production** liên quan bài lab.
2. StorageClass được chọn có **`reclaimPolicy: Retain`** và provisioner hợp lệ.
3. Quota/cost cho một volume nhỏ, ví dụ 1Gi, được cho phép.
4. Hệ thống có người trực tiếp nhận trách nhiệm xử lý PV `Released` và backend volume sau lab.
5. Có phương án xác định backend asset ID mà không phơi bí mật.
6. Có khả năng cấp phát PVC `ReadWriteOnce` trên node lab.

Đọc class chính xác:

~~~bash
kubectl get storageclass TEN_RETAIN_CLASS -o yaml
kubectl get storageclass TEN_RETAIN_CLASS \
  -o jsonpath='{.reclaimPolicy}{"\n"}'
kubectl get storageclass TEN_RETAIN_CLASS \
  -o jsonpath='{.volumeBindingMode}{"\n"}'
~~~

**Bắt buộc xác nhận `Retain` tại StorageClass; sau khi PVC Bound, xác nhận lại trên PV thật**. Nếu class mặc định không công bố field rõ ràng, chỉ tiếp tục khi giá trị thực và chính sách được xác minh.

Nếu namespace `pv-reclaim-lab` đã tồn tại và không thuộc quyền quản lý của bạn, **không sử dụng hoặc xóa nó**. Chỉ tạo namespace lab riêng nếu được phê duyệt:

~~~bash
kubectl create namespace pv-reclaim-lab
kubectl auth can-i create persistentvolumeclaims -n pv-reclaim-lab
kubectl auth can-i delete persistentvolumeclaims -n pv-reclaim-lab
kubectl auth can-i create pods -n pv-reclaim-lab
kubectl auth can-i delete pods -n pv-reclaim-lab
kubectl auth can-i get persistentvolumes
~~~

Nếu không có quyền, **không tự cấp ClusterRoleBinding**; nhờ người quản trị chỉ định môi trường và thủ tục phù hợp.

### 15.2. Tạo PVC có tên rõ, không tái sử dụng claim sẵn có

Lưu file `retain-pvc.yaml`:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: retain-demo-claim
  namespace: pv-reclaim-lab
  labels:
    lab: pv-reclaim
    data-class: disposable-demo
spec:
  storageClassName: REPLACE_WITH_APPROVED_RETAIN_CLASS
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 1Gi
~~~

**Trước khi apply**, thay `REPLACE_WITH_APPROVED_RETAIN_CLASS` bằng class thực đã kiểm tra. Không cố tạo PVC nếu StorageClass yêu cầu dung lượng tối thiểu lớn hơn ngân sách lab hoặc có topology/driver không hỗ trợ.

~~~bash
kubectl -n pv-reclaim-lab apply -f retain-pvc.yaml
kubectl -n pv-reclaim-lab get pvc retain-demo-claim -o wide
kubectl -n pv-reclaim-lab describe pvc retain-demo-claim
~~~

Nếu class có `volumeBindingMode: WaitForFirstConsumer`, PVC **có thể tiếp tục Pending** cho tới khi có Pod tiêu thụ được scheduler đặt lên node phù hợp. Đây không phải dấu hiệu mặc định storage bị lỗi; tiếp tục tạo **Pod lab** ở bước sau. Đừng dùng `spec.nodeName` ép Pod lên một node vì có thể bỏ qua scheduler/volume binding.

### 15.3. Tạo Pod ghi một file kiểm chứng rất nhỏ

Lưu file `retain-writer.yaml`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: retain-writer
  namespace: pv-reclaim-lab
  labels:
    lab: pv-reclaim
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
          printf 'reclaim-lab=%s\n' "$HOSTNAME" > /data/retain-proof.txt
          cat /data/retain-proof.txt
          sleep 3600
      volumeMounts:
        - name: data
          mountPath: /data
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          memory: 64Mi
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
  volumes:
    - name: data
      persistentVolumeClaim:
        claimName: retain-demo-claim
~~~

Manifest dùng image BusyBox cho **dữ liệu giả**, UID non-root, `fsGroup` để hỗ trợ quyền ghi volume và root filesystem read-only. Một số CSI driver không hỗ trợ quyền/chế độ mount như ví dụ, hoặc Pod Security Admission cấm cấu hình nhất định. Nếu gặp lỗi, **đọc Events và ghi BLOCKED**, không chuyển Pod thành privileged hoặc root tùy tiện.

~~~bash
kubectl -n pv-reclaim-lab apply -f retain-writer.yaml
kubectl -n pv-reclaim-lab wait --for=condition=Ready pod/retain-writer --timeout=180s
kubectl -n pv-reclaim-lab logs retain-writer
kubectl -n pv-reclaim-lab exec retain-writer -- cat /data/retain-proof.txt
kubectl -n pv-reclaim-lab get pvc retain-demo-claim
~~~

Kỳ vọng:

- PVC chuyển `Bound` sau khi provisioning/scheduling được giải quyết.
- Pod chạy và đọc được dòng marker `reclaim-lab=...`.
- Tài liệu báo cáo chỉ dùng dữ liệu giả, không in volumeHandle/secret/private endpoint vào chat công khai.

### 15.4. Kiểm tra **chính PV đã cấp** có Retain trước khi xóa gì

~~~bash
kubectl -n pv-reclaim-lab get pvc retain-demo-claim \
  -o jsonpath='{.metadata.uid}{"\n"}'
kubectl -n pv-reclaim-lab get pvc retain-demo-claim \
  -o jsonpath='{.spec.volumeName}{"\n"}'
~~~

Ghi tên PV thật vào biến ghi chú **`TEN_PV_LAB`** — không dùng ví dụ `pv-abc`. Sau đó:

~~~bash
kubectl get pv TEN_PV_LAB \
  -o jsonpath='{.status.phase}{"\n"}'
kubectl get pv TEN_PV_LAB \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv TEN_PV_LAB \
  -o jsonpath='{.spec.claimRef.namespace}{"/"}{.spec.claimRef.name}{"\n"}'
kubectl get pv TEN_PV_LAB \
  -o jsonpath='{.spec.claimRef.uid}{"\n"}'
kubectl get pv TEN_PV_LAB \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
~~~

**Điều kiện bắt buộc trước bước xóa PVC:**

| Kiểm tra | Giá trị yêu cầu |
| --- | --- |
| PVC namespace/name | `pv-reclaim-lab/retain-demo-claim` |
| PVC status | `Bound` |
| PV `status.phase` | `Bound` |
| PV `claimRef.namespace/name/uid` | Khớp đúng PVC lab |
| PV `persistentVolumeReclaimPolicy` | **`Retain`** |
| Data owner/backend asset | Được phép giữ và cleanup sau |
| Dữ liệu trong volume | **Chỉ marker giả** |

Nếu **bất kỳ điều kiện nào không đạt, đặc biệt PV là `Delete`**, dừng lab tại đây. **Không xóa PVC.** Không tự patch PV cluster-scoped để tiếp tục khi chưa có chấp thuận riêng; lệnh patch ví dụ ở `8.2` không phải một phần tự động của bài lab.

### 15.5. Dừng Pod writer, giữ nguyên PVC rồi quan sát

~~~bash
kubectl -n pv-reclaim-lab delete pod retain-writer --wait=true
kubectl -n pv-reclaim-lab get pvc retain-demo-claim -o wide
kubectl get pv TEN_PV_LAB
~~~

**Kỳ vọng:** Pod bị xóa, nhưng PVC vẫn tồn tại và thường còn `Bound` với PV. **Xóa Pod không đồng nghĩa xóa PVC thông thường**. Nếu PVC biến mất ngay sau xóa Pod, dừng và xem controller/owner references; lab không còn đúng giả định PVC độc lập do bạn tạo.

Tùy CSI/backend, quá trình unmount/detach có thể bất đồng bộ. Nếu còn `VolumeAttachment` hoặc operation đang chờ detach, làm việc với storage team trước khi có hành động tiếp theo.

### 15.6. Xóa đúng PVC lab và quan sát Retain

**Đây là thao tác xóa dữ liệu claim và có tác động tới vòng đời backend.** Chỉ chạy khi preflight, ownership và PV Retain đã được xác minh, Pod writer đã ngừng và người vận hành chịu trách nhiệm cleanup đã chấp thuận.

~~~bash
# CHỈ DÀNH CHO CLAIM MỚI TẠO TRONG LAB, KHÔNG THAY BẰNG CLAIM PRODUCTION
kubectl -n pv-reclaim-lab delete pvc retain-demo-claim --wait=true
kubectl -n pv-reclaim-lab get pvc retain-demo-claim
kubectl get pv TEN_PV_LAB
kubectl get pv TEN_PV_LAB -o yaml
~~~

Lệnh `get pvc` có thể trả `NotFound` — đây là kết quả dự kiến **sau khi xóa claim**. PV sẽ thường còn tồn tại và chuyển thành `Released`, với:

~~~text
PVC pv-reclaim-lab/retain-demo-claim: NotFound
PV TEN_PV_LAB:
  status.phase: Released
  persistentVolumeReclaimPolicy: Retain
  claimRef: vẫn nhận diện claim cũ
Backend: không bị tự động xóa theo Retain
~~~

**Đừng khẳng định bytes đã được khôi phục chỉ vì PV còn.** Bài lab chứng minh **Kubernetes giữ PV/không tự reclaim xóa backend theo Retain**, còn xác minh nội dung disk sau claim deletion cần quy trình truy cập backend/rebind được đội storage phê duyệt. Không tùy tiện gắn volume cũ vào Pod khác để chứng minh file có thật.

Nếu PV vẫn `Bound` trong thời gian ngắn, đợi controller đồng bộ và kiểm tra Events. Nếu PV không tồn tại hoặc policy xuất hiện khác dự kiến, ghi **FAILED/BLOCKED**, báo đội storage; **không tạo PVC mới tự động** hay chạy lệnh xóa bổ sung.

### 15.7. Dọn lab nhưng **không bỏ lại volume mồ côi**

Sau bước `Retain`, **PV là cluster-scoped và backend asset có thể tiếp tục bị tính phí**, dù PVC/namespace bị xóa. Vì thế không xem `kubectl delete namespace pv-reclaim-lab` là “dọn sạch mọi thứ”.

Quy trình kết thúc phải có:

1. Ghi PV name/UID, StorageClass, PV policy, trạng thái `Released` và backend asset identifier theo kênh nội bộ an toàn.
2. Chuyển asset cho **storage owner được chỉ định** cùng change ticket.
3. Storage owner xác minh writer dừng, volume detach, retention không còn cần và dữ liệu hoàn toàn thuộc lab.
4. Storage owner dọn **PV object/backend volume** theo quy trình chính thức của CSI/cloud, có kiểm tra deletion/finalizers và trạng thái thực tế.
5. Xác minh asset không còn bị tính phí ngoài dự kiến, hoặc có lịch giữ/xóa rõ ràng nếu phải tạm Retain.
6. Chỉ sau đó mới đóng báo cáo lab; namespace có thể được dọn nếu không còn tài nguyên của người khác.

**Không khuyến nghị xóa PV hoặc xóa finalizers bừa bãi trong bài lab.** Với PV Retain, việc xóa PV object đơn thuần có thể làm mất bản ghi backend mà không dọn storage asset; người có quyền và trách nhiệm cần xử lý theo runbook.

## 16. Bài thực hành C — Diễn tập logic Delete không xóa disk thật

Để hiểu `Delete`, không cần thực sự hủy một backend volume. Hãy dùng bảng tình huống trên giấy hoặc từ metadata cluster **chỉ đọc**.

### 16.1. Tình huống giả định

~~~text
PVC: qa/temp-builds
  Bound → PV pvc-temp-123

PV pvc-temp-123:
  persistentVolumeReclaimPolicy: Delete
  source: CSI volumeHandle=disk-temp-123
  finalizers: pv-protection, external-provisioner...

Người dùng muốn xóa namespace qa.
~~~

Trả lời lần lượt:

1. Pod nào còn mount PVC?
2. PVC có thể vào `Terminating` không?
3. Khi PVC được xóa, PV reclaim theo gì?
4. Có thể xuất hiện thao tác CSI `DeleteVolume` và hậu quả nào?
5. Backend snapshot/backup có bị ảnh hưởng theo chính policy PV không?
6. Nếu provisioner thất bại, cần kiểm tra gì thay vì remove finalizer?
7. Khi namespace biến mất nhưng PV còn `Terminating`, ai phải tiếp quản?

**Đáp án mẫu:** Dừng writer an toàn, đợi PVC protection, PV policy Delete dẫn tới backend deletion workflow; snapshot/backup có policy riêng; CSI Events/logs và backend API status là nơi điều tra; storage owner xử lý finalizers và cleanup; namespace deletion không phải dấu chấm hết của việc dọn tài nguyên cluster/cloud.

### 16.2. So sánh kết quả của cùng một PVC giả định

| Bước | PV Retain | PV Delete |
| --- | --- | --- |
| Xóa Pod đang mount | PVC còn; detach theo backend | PVC còn; detach theo backend |
| Xóa PVC | Claim biến mất | Claim biến mất |
| PV reclaim | Thường `Released`, giữ asset | Controller/provisioner cố xóa asset |
| Cần thao tác thủ công | Quyết định reuse/delete, tránh orphan | Theo dõi async delete, xử lý lỗi CSI |
| Dữ liệu có mặc nhiên khôi phục được? | **Không** | **Không** |
| Chi phí backend sau cleanup bình thường | Có thể còn cho tới lúc reclaim thủ công | Thường dừng khi asset thật được xóa |
| Cần backup cho data quan trọng? | **Có** | **Có** |

**PASS bài C:** giải thích được những đối tượng nào biến mất, khi nào backend có nguy cơ bị xóa và cần bằng chứng gì trước/ sau thao tác — **không chạy lệnh xóa PVC/PV có Delete**.

## 17. Có nên thử rebinding PV Retain sau khi PVC mất?

Việc dùng lại PV `Released` để khôi phục dữ liệu là một thao tác storage migration/recovery, không phải cleanup phổ thông.

### 17.1. Vì sao tạo lại cùng tên PVC không đủ?

PV còn `claimRef` trỏ tới PVC UID cũ. PVC mới cùng tên được API cấp UID mới; binder không tự coi đó là cùng một claim. Trong hệ thống có dynamic provisioning, PVC mới có thể được cấp **volume khác hoàn toàn**, khiến ứng dụng khởi động với thư mục trống.

### 17.2. Hướng runbook cần chuẩn bị

Đội storage cần:

- Xác nhận PV/backend asset còn nguyên và access controls phù hợp.
- Ngừng/detach toàn bộ writer cũ, xác minh fencing và tránh multi-attach.
- Có snapshot/backup khi dữ liệu quan trọng.
- Chọn một trong các phương án **tái tạo PV từ backend volume** hoặc **giải phóng claimRef theo quy trình được kiểm soát**.
- Nếu tạo PVC mới, thiết lập prebinding/selector/access modes/storageClass/volumeName để chọn **đúng PV**; không để binder tùy tiện lấy volume dữ liệu khác.
- Kiểm tra topology, CSI volumeHandle, filesystem format, mount options, encryption keys và permissions.
- Mount read-only nếu phục hồi/forensics yêu cầu; kiểm tra checksum/data consistency trước khi cho writer trở lại.
- Ghi nhận PVC mới đã Bound vào **đúng backend asset** và application restore đã được kiểm chứng.

Không đưa ra lệnh `kubectl patch pv ... claimRef: null` như bước phổ thông cho người mới, vì nó có thể gây gắn sai claim hoặc làm lộ data của nhóm khác. Trong môi trường production, runbook phải được review/cho phép bởi storage owner và data owner.

### 17.3. Rebinding không đồng nghĩa dữ liệu ứng dụng đã nhất quán

Đối với database, volume có thể tồn tại nhưng chứa trạng thái crash-consistent chưa phù hợp để mở cho writer mới. Cần quy trình database recovery, replication/quorum/fencing và kiểm tra transaction integrity. **PV Bound không phải kiểm tra tính đúng đắn của dữ liệu bên trong.**

## 18. Chẩn đoán PVC/PV kẹt Terminating, Released hoặc Lost

Đừng bắt đầu bằng `kubectl patch ... finalizers: []`. Khi storage bị kẹt, trạng thái Kubernetes và trạng thái backend có thể khác nhau; cần xác định **bên nào đang chờ bên nào**.

~~~mermaid
flowchart TD
    A["Lệnh xóa PVC/PV chưa hoàn tất"] --> B{"Đang xóa PVC hay PV?"}
    B -->|PVC| C{"PVC còn bị Pod active sử dụng?"}
    C -->|Có| D["pvc-protection: dừng Pod/writer<br/>theo runbook"]
    C -->|Không| E["Kiểm tra deletionTimestamp,<br/>finalizers, controller/events"]
    B -->|PV| F{"PV vẫn Bound?"}
    F -->|Có| G["pv-protection: kiểm tra claimRef,<br/>PVC/Pod và lifecycle"]
    F -->|Không| H{"Policy Delete hay Retain?"}
    H -->|Retain| I["Kiểm tra reclaim manual,<br/>asset ownership và orphan risk"]
    H -->|Delete| J["CSI/external-provisioner<br/>DeleteVolume, detach, logs"]
    E --> K["Đối chiếu backend asset + driver"]
    G --> K
    I --> K
    J --> K
~~~

### 18.1. Lệnh chỉ đọc dùng khi debug

~~~bash
kubectl config current-context
kubectl -n TEN_NAMESPACE get pvc TEN_PVC -o yaml
kubectl -n TEN_NAMESPACE describe pvc TEN_PVC
kubectl get pv TEN_PV -o yaml
kubectl describe pv TEN_PV
kubectl -n TEN_NAMESPACE get pods -o wide
kubectl -n TEN_NAMESPACE get events --sort-by=.lastTimestamp
~~~

Khi cần biết Pod nào đang tham chiếu PVC:

~~~bash
kubectl -n TEN_NAMESPACE get pods -o yaml
~~~

Tìm `spec.volumes[].persistentVolumeClaim.claimName` khớp tên PVC. Với StatefulSet/Deployment, kiểm tra controller/PVC templates và quá trình scale/termination. Lệnh đọc toàn bộ Pod YAML có thể trả nhiều dữ liệu; tránh in ServiceAccount tokens hoặc environment secrets trong báo cáo ngoài phạm vi cho phép.

### 18.2. Xem deletionTimestamp, finalizers và claimRef

~~~bash
kubectl -n TEN_NAMESPACE get pvc TEN_PVC \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
kubectl -n TEN_NAMESPACE get pvc TEN_PVC \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
kubectl get pv TEN_PV \
  -o jsonpath='{.metadata.deletionTimestamp}{"\n"}'
kubectl get pv TEN_PV \
  -o jsonpath='{.metadata.finalizers}{"\n"}'
kubectl get pv TEN_PV \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv TEN_PV \
  -o jsonpath='{.status.phase}{"\n"}'
~~~

Nếu `deletionTimestamp` không có, object có thể **chưa được yêu cầu xóa**; đừng nhầm một PVC Pending binding với PVC Terminating deletion.

Nếu PV có CSI finalizer, kiểm tra logs/events của provisioner theo quyền của đội storage; không coi finalizer tự nó là “lỗi”.

### 18.3. VolumeAttachment và detach

Với CSI volumes cần attach vào node, `VolumeAttachment` có thể phản ánh trạng thái attachment. Đội storage có thể kiểm tra:

~~~bash
kubectl get volumeattachments.storage.k8s.io
~~~

Resource này cluster-scoped và có thể tiết lộ topology/volume identifiers, nên giới hạn quyền và xử lý nội bộ. Không tự xóa VolumeAttachment để “giải cứu PVC” khi volume còn được workload dùng; làm vậy có thể gây lỗi IO, mất dữ liệu hoặc multi-attach.

### 18.4. Ma trận triệu chứng

| Triệu chứng | Nguyên nhân thường gặp | Bước điều tra an toàn |
| --- | --- | --- |
| PVC `Terminating`, Pod còn chạy và mount | `pvc-protection` chờ active use kết thúc | Tìm Pod tham chiếu PVC, shutdown theo runbook |
| PVC không xóa do finalizer riêng của operator | Controller chưa hoàn tất teardown | Xác định owner/finalizer, xem controller logs |
| PV `Terminating`, claim vẫn Bound | `pv-protection` và quan hệ claim chưa giải phóng | Đọc `claimRef`, PVC/Pod status |
| PV `Terminating`, CSI finalizer còn | Backend DeleteVolume/detach chưa xong | Events, CSI controller logs, backend API status |
| PVC đã xóa, PV `Released` với Retain | Reclaim manual chưa thực hiện | Owner, backup, asset billing, claimRef |
| PVC mới cùng tên nhưng Pending | PV Retain cũ vẫn claimRef UID cũ hoặc SC/topology khác | So PVC UID mới, PV claimRef và provisioner Events |
| PVC mới Bound nhưng data “trống” | Được provision **volume mới** thay vì dùng asset cũ | So `spec.volumeName`/backend handle, tránh overwrite |
| PV `Failed` khi reclaim Delete | Driver/provisioner không dọn được asset | CSI logs, retry/errors, backend quota/permissions |
| `VolumeAttachment` còn sau xóa Pod | Detach bất đồng bộ hoặc node chưa phản hồi | Node state, CSI attach/detach, platform runbook |
| `kubectl get pv` không còn nhưng cloud disk vẫn tồn tại | Orphan asset hoặc Retain/manual PV delete | Cloud asset inventory, PV records, backend IDs |
| `kubectl get pv` không còn và data cũng mất | Delete policy/backend cleanup có thể đã thực hiện | Audit trail, CSI DeleteVolume, backup/restore |
| PV Retain bị giữ lâu và tiếp tục tính phí | Chưa reclaim thủ công | Asset owner, retention/secure disposal |
| Xóa StatefulSet nhưng PVC vẫn còn | PVC retention policy giữ PVC | Đọc StatefulSet `persistentVolumeClaimRetentionPolicy` |
| Xóa StatefulSet và PVC cũng biến mất | PVC deletion policy hoặc automation/ownerRef | Audit/GitOps/operator events, PV reclaim |
| PVC `Pending` khi `WaitForFirstConsumer` | Chưa có Pod scheduling phù hợp | PVC Events, Pod scheduling, storage topology |
| PVC `Lost` hoặc PV backend không sẵn | Binding/storage backend thay đổi/lỗi | CSI/PV/PVC status và backup path |
| PV `Delete` nhưng không thấy xóa disk sau PVC deletion | Provisioner/driver lỗi hoặc policy không được thực thi như dự đoán | Controller Events/logs, backend state; không remove finalizers tùy ý |

### 18.5. Vì sao ép xóa finalizer nguy hiểm?

Finalizer là cơ chế **giữ object tồn tại cho tới khi một controller hoàn thành trách nhiệm**. Nếu remove nó thủ công:

- Controller có thể mất đối tượng làm nguồn trạng thái để hoàn tất cleanup.
- Backend asset có thể bị bỏ lại và tiếp tục tính phí.
- PVC/PV binding records có thể biến mất trong khi volume còn attached.
- Data owner có thể mất thông tin cần phục hồi hoặc điều tra.

Trong production, việc xóa finalizer thủ công là **quy trình cứu hộ được phê duyệt**, không phải mẹo khắc phục chung. Cần xác định controller sở hữu finalizer, trạng thái backend và hậu quả rollback trước khi thực hiện.

## 19. Những hiểu lầm thường gặp

**“PVC là disk.”** Không. PVC là **claim**, PV đại diện một volume và backend asset mới chứa bytes.

**“ReclaimPolicy nằm trong PVC spec.”** Không. Với PV đang tồn tại, đọc `PV.spec.persistentVolumeReclaimPolicy`; StorageClass là template cho PV cấp động.

**“StorageClass có Retain thì mọi PV trong cluster đều Retain.”** Không. PV có class/nguồn và policy khác nhau; đọc chính PV.

**“Đổi StorageClass ReclaimPolicy sẽ tự đổi mọi PV cũ.”** Không; PV hiện hữu không được coi là đồng bộ hồi tố theo class.

**“Xóa PVC chỉ xóa metadata, không bao giờ đụng data.”** Sai. Với `Delete`, backend volume có thể bị xóa.

**“Retain bảo đảm dữ liệu luôn phục hồi được.”** Sai. Không thay backup, replication, restore test, encryption keys và quản lý backend.

**“Delete có nghĩa xóa ngay lập tức.”** Sai. Protection, detach, CSI controller, cloud API và finalizers có thể làm quá trình bất đồng bộ.

**“Delete chứng minh mọi snapshot/backups đã bị xóa an toàn.”** Sai. Snapshot/backup có lifecycle riêng.

**“PV Released nghĩa là ai cũng có thể claim lại.”** Sai. `claimRef` tới claim cũ thường còn và cần reclaim có kiểm soát.

**“Tạo lại PVC cùng tên sẽ tự tìm đúng PV Retain cũ.”** Sai. PVC mới có UID mới, có thể provision một volume mới.

**“PV không còn trong API nghĩa là backend disk chắc chắn không còn.”** Sai. Có thể có orphan asset.

**“PV Retain được xóa khỏi Kubernetes là đã hoàn tất dọn dẹp.”** Sai. Backend có thể tiếp tục tồn tại và tính phí.

**“Nếu PV đang Bound thì xóa PV trước là cách gỡ claim an toàn.”** Không. Có pv-protection/finalizers và rủi ro storage/data khác nhau.

**“PVC Terminating là lỗi kubelet.”** Không nhất thiết. PVC protection có thể đang chờ Pod ngừng dùng.

**“Xóa finalizer luôn giải quyết vấn đề storage.”** Sai. Có thể gây leak backend/mất kiểm soát data hoặc lỗi attach/detach.

**“Đặt `Recycle` để volume được wipe sạch và reuse.”** Không phù hợp cluster hiện đại; Recycle là cơ chế legacy/deprecated.

**“StatefulSet retention policy chính là PV ReclaimPolicy.”** Sai. Một cái quyết định **PVC có bị controller xóa**; cái kia điều khiển **thu hồi PV/backend sau khi claim mất**.

**“Xóa StatefulSet thì chắc chắn PVC cũng bị xóa.”** Không mặc định trong nhiều trường hợp; phải đọc policy và controller.

**“StatefulSet giữ PVC thì PV policy Delete không còn tác dụng.”** Khi PVC sau này bị xóa, PV vẫn có thể Delete.

**“Xóa namespace chỉ dọn Pod/Service.”** Sai. PVC namespaced cũng có thể bị xóa và kích hoạt PV reclaim.

**“Helm/GitOps luôn giữ data.”** Không có đảm bảo chung; prune, ownership, hooks, controllers có thể xóa claim.

**“Có VolumeSnapshot là đủ để xóa volume an toàn.”** Chưa đủ; phải xác minh snapshot backend, consistency và restore.

**“PVC ReadWriteOnce bảo đảm không bao giờ có hai writer.”** Access mode là ràng buộc mounting theo implementation, không thay fencing/quorum và application safety.

**“Retain không có chi phí.”** Sai. Backend asset và snapshots vẫn có thể phát sinh billing.

**“Pod mới Running chứng minh dữ liệu cũ còn.”** Sai. Pod có thể gắn vào volume mới trống.

**“Generic ephemeral volume xóa Pod thì PV chắc chắn biến mất.”** Không thể kết luận chỉ từ chữ ephemeral; generated PVC bị xóa nhưng PV/backend tùy reclaim policy.

**“Có quyền xóa PVC trong namespace nghĩa là thao tác luôn an toàn.”** Sai. PVC deletion có thể kích hoạt xóa cloud disk.

## 20. Bài tập tự đánh giá

1. PVC, PV và storage backend khác nhau ở điểm gì? Đối tượng nào là namespaced?
2. Vì sao `persistentVolumeReclaimPolicy` trên PV quan trọng hơn việc chỉ đọc `StorageClass.reclaimPolicy` trước khi xóa PVC?
3. PVC `app-data` Bound với PV `pv-a` có `Retain`. Khi Pod ngừng dùng và PVC bị xóa, PV/backend thường ra sao?
4. Vì sao PV `Released` với claimRef UID cũ chưa được binder tự chọn cho PVC mới cùng tên?
5. PVC Bound với PV `Delete`; xóa PVC có thể dẫn đến những thao tác nào trên cloud disk?
6. `Delete` có đồng nghĩa xóa sạch VolumeSnapshotContent và mọi bản backup không?
7. Nếu PVC đang được Pod sử dụng, lệnh `kubectl delete pvc` có thể đưa claim vào trạng thái gì? Finalizer nào liên quan?
8. Vì sao PV đang Bound có thể không biến mất ngay khi người dùng xóa PV?
9. CSI finalizer như `external-provisioner.volume.kubernetes.io/finalizer` có vai trò gì?
10. Vì sao không được patch bỏ tất cả finalizer trên PV Terminating chỉ để object biến mất?
11. Xóa PV Released với Retain có thể gây hậu quả gì nếu backend asset còn?
12. `Recycle` có nên là reclaim policy cho hệ thống CSI mới không? Vì sao?
13. Khi có `volumeBindingMode: WaitForFirstConsumer`, vì sao PVC có thể chưa có `spec.volumeName` dù đã được tạo?
14. Một StorageClass mới dùng `Retain`, nhưng PV cũ đang `Delete`. Xóa PVC cũ sẽ dựa trên policy nào?
15. Để đổi một PV cụ thể từ Delete sang Retain trước cleanup, cần kiểm chứng những gì và ai nên phê duyệt?
16. Vì sao đổi PV policy sang Retain **sau khi** backend DeleteVolume đã bắt đầu có thể không cứu được dữ liệu?
17. StatefulSet dùng `whenDeleted: Retain` nhưng PV là `Delete`. Khi xóa StatefulSet, PVC có mặc định bị xóa không? Nếu sau đó ai đó xóa PVC thì sao?
18. StatefulSet dùng `whenScaled: Delete` và PV là `Retain`. Scale down có thể làm PVC và PV ra sao?
19. Generic ephemeral volume tạo PVC từ template. Khi Pod bị xóa, vì sao vẫn cần quan tâm PV reclaim policy?
20. Một GitOps tool tự động prune PVC do manifest bị bỏ khỏi repo. Điều gì quyết định số phận backend disk?
21. Vì sao PV `Released` lâu ngày có thể vừa là “đường khôi phục dữ liệu” vừa là “chi phí mồ côi”?
22. Snapshot được tạo trước deletion có đủ chứng minh database khôi phục nhất quán không?
23. Nếu PV không còn trong `kubectl get pv` nhưng disk vẫn xuất hiện trong cloud console, điều gì có thể đã xảy ra?
24. PVC mới được provision và Pod chạy thành công, nhưng data cũ mất. Nêu nguyên nhân binding thường gặp.
25. Muốn kiểm tra `Retain` trong cluster lab, tại sao phải xác nhận policy của **PV thực tế** sau khi claim Bound?
26. Vì sao trong lab không nên để `default StorageClass Delete` tự chọn rồi xóa PVC chỉ để quan sát?
27. Khi xóa namespace chứa nhiều PVC, cần lập inventory những thành phần nào trước?
28. Một PV `Delete` kẹt Terminating vì CSI DeleteVolume thất bại. Cần thu thập loại bằng chứng nào?
29. Phân biệt `StatefulSet.persistentVolumeClaimRetentionPolicy` với `PV.persistentVolumeReclaimPolicy` qua một ví dụ.
30. Nếu dữ liệu có yêu cầu retention và mã hóa, thêm Retain đã đủ để bảo đảm tuân thủ chưa? Nêu các bước còn thiếu.

### Gợi ý đáp án

- **Câu 1:** PVC namespaced là yêu cầu; PV cluster-scoped là đối tượng đại diện; backend disk/share giữ bytes.
- **Câu 2:** reclaim của binding hiện hành dùng policy trên PV; StorageClass chủ yếu dùng khi provisioning PV mới.
- **Câu 3:** PVC mất, PV thường chuyển `Released`, backend asset được giữ lại cho reclaim thủ công.
- **Câu 4:** claimRef còn UID cũ, PVC mới là object mới với UID khác; không tự được coi là owner.
- **Câu 5:** provisioner/CSI có thể detach và DeleteVolume, sau đó xóa PV object khi cleanup hoàn tất.
- **Câu 6:** không; snapshot và backup có chính sách giữ/xóa riêng.
- **Câu 7:** `Terminating` với `kubernetes.io/pvc-protection` khi claim còn active use.
- **Câu 8:** `pv-protection` giữ PV khi còn Bound; có thể còn CSI finalizer.
- **Câu 9:** giúp bảo đảm quy trình cleanup/backend deletion phù hợp trước khi PV API object bị dọn trong các tình huống được hỗ trợ.
- **Câu 10:** có thể mất cleanup state, gây leak backend hoặc rủi ro dữ liệu/attachment.
- **Câu 11:** mất bản ghi PV/binding trong Kubernetes trong khi backend còn và tiếp tục tính phí, cần asset inventory.
- **Câu 12:** không; Recycle legacy/deprecated, cần Retain/manual reclaim hoặc Delete theo driver đã hỗ trợ.
- **Câu 13:** scheduler/volume binding có thể chờ Pod đầu tiên để quyết định topology/node phù hợp.
- **Câu 14:** policy hiện tại trên **PV cũ**, không tự theo class mới.
- **Câu 15:** owner, PVC–PV UID/claimRef, backend ID, app writer, backup, current policy, change approval của storage/data owner.
- **Câu 16:** controller/backend operation có thể đã được phát và không thể đảo ngược chỉ bằng patch spec.
- **Câu 17:** StatefulSet retention Retain giữ PVC theo sự kiện tương ứng; nếu PVC bị xóa riêng sau đó, PV Delete vẫn có thể xóa backend.
- **Câu 18:** PVC của replica bị scale down có thể bị xóa theo policy; PV Retain chuyển Released và giữ backend.
- **Câu 19:** generated PVC có owner Pod và bị GC, sau đó PV reclaim có thể Retain hoặc Delete.
- **Câu 20:** PV hiện hữu có Retain/Delete, cùng reclaim controller/CSI/backend; cần xem owner và backup.
- **Câu 21:** data chưa xóa tạo cơ hội phục hồi, nhưng volume vẫn bị tính phí và có nghĩa vụ retention/security.
- **Câu 22:** không; cần consistency/quiesce đúng với database và thử restore.
- **Câu 23:** có thể xóa PV object mà backend Retain/orphan chưa được dọn hoặc cleanup lỗi.
- **Câu 24:** PVC mới UID mới được provision disk mới, trong khi PV Retain cũ vẫn claimRef UID trước.
- **Câu 25:** chỉ PV hiện hành quyết định reclaim; StorageClass template và giá trị PV có thể khác.
- **Câu 26:** xóa claim có Delete là hành động có thể xóa disk thật, không cần để học lý thuyết.
- **Câu 27:** PVC/PV/claimRef/reclaim, Pods/controllers/StatefulSet retention, backend IDs, owner, backups/snapshots và các automation.
- **Câu 28:** PV metadata/finalizers/Events, CSI provisioner logs, VolumeAttachment/detach, backend API errors và correlation IDs.
- **Câu 29:** whenDeleted/whenScaled kiểm soát controller có xóa claim; PV reclaim điều khiển giữ/xóa asset **sau khi claim mất**.
- **Câu 30:** chưa; còn backup/restore, encryption keys, access controls, asset inventory, retention policy, secure disposal và audit.

## 21. Checklist trước khi xóa PVC/PV hoặc namespace có storage

| Kiểm tra | Bằng chứng phải có |
| --- | --- |
| Đúng cluster/context và namespace | `kubectl config current-context`, namespace owner |
| Xác nhận object đích | PVC namespace/name/UID; PV name/UID; không nhầm tên |
| PV binding chính xác | `PVC.spec.volumeName` và `PV.spec.claimRef` khớp |
| PV reclaim policy đã được đọc | `PV.spec.persistentVolumeReclaimPolicy` thực tế |
| Phân biệt class với PV | Không suy policy PV chỉ từ StorageClass |
| Xác định data owner | Người chịu trách nhiệm chấp thuận giữ/xóa |
| Xác định backend asset | CSI driver/volumeHandle/cloud disk theo kênh an toàn |
| Dữ liệu được phân loại | Production/staging có data thật/lab, PII/secret/legal hold |
| Backup đã độc lập | Snapshot/backup có bản sao, restore test theo yêu cầu |
| Writer cũ đã dừng | Pod/StatefulSet/Job, mount/detach và fencing được kiểm chứng |
| Protection/finalizers được hiểu | `pvc-protection`, `pv-protection`, CSI provisioner finalizers |
| Namespace/controller retention rõ | StatefulSet whenDeleted/whenScaled, Helm/GitOps prune/operator |
| CSI/cloud deletion behavior rõ | Version, driver, asynchronous operations và backend policy |
| Rủi ro disk orphan được quản lý | PV Released, owner/ticket/TTL cleanup, billing monitoring |
| Không force xóa finalizers | Chỉ xử lý qua runbook được phê duyệt khi thật sự cần |
| Có kế hoạch rollback/restore | Biết data source, thời gian khôi phục, quyền truy cập |
| Không tự động rebind dữ liệu cũ | Kiểm tra `claimRef`/PVC UID, writer, data ownership |
| Có quan sát sau thao tác | PVC/PV phase, Events, CSI logs, backend asset state |
| Có kiểm tra các bản sao | Snapshots, backups, encryption keys, retention |
| Có người đóng vòng cleanup | Không để Retain volume mồ côi, không xóa nhầm disk |

## 22. Dọn dẹp và báo cáo lab không gây thất thoát dữ liệu

Nếu **chỉ làm bài A hoặc C**, không có tài nguyên nào được tạo và không cần cleanup.

Nếu **đã làm bài B**:

~~~bash
kubectl -n pv-reclaim-lab get pods,pvc
kubectl get pv TEN_PV_LAB
kubectl get pv TEN_PV_LAB \
  -o jsonpath='{.spec.persistentVolumeReclaimPolicy}{"\n"}'
kubectl get pv TEN_PV_LAB \
  -o jsonpath='{.status.phase}{"\n"}'
~~~

Nếu PV đang `Released` với `Retain`, **không tự xóa PV ngay lập tức**. Gửi thông tin cho storage owner đã được chỉ định và hoàn tất quy trình backend cleanup trước khi đóng task.

Khi namespace `pv-reclaim-lab` **do bạn tạo riêng** và không còn tài nguyên khác cần giữ, có thể xóa namespace **sau khi đã kiểm tra phạm vi**:

~~~bash
kubectl -n pv-reclaim-lab get pods,services,pvc,secrets,configmaps
kubectl -n pv-reclaim-lab get events --sort-by=.lastTimestamp
# Chỉ khi namespace hoàn toàn do bạn sở hữu và được cho phép:
kubectl delete namespace pv-reclaim-lab
~~~

**Xóa namespace không xóa PV cluster-scoped Retain hoặc bảo đảm cloud disk đã bị dọn.** Kiểm tra asset owner, CSI/backend và billing sau thao tác. Không xóa namespace có workload của người khác; `kubectl get all` không liệt kê đầy đủ mọi đối tượng namespaced.

### 22.1. Mẫu báo cáo kết quả có bằng chứng

~~~text
CONTEXT:             <cluster thử nghiệm được phép>
NAMESPACE:           pv-reclaim-lab
PVC_NAME/UID:        retain-demo-claim / <UID thực>
PV_NAME/UID:         <PV thực> / <UID thực>
STORAGECLASS:        <class được phê duyệt>
PV_POLICY_BEFORE:    Retain
PV_PHASE_BEFORE:     Bound
WRITER_POD_STOPPED:  yes/no
PVC_DELETED:         yes/no
PV_PHASE_AFTER:      Released / khác + ghi lý do
BACKEND_DELETE:      not requested by Retain / unknown / verified by owner
BACKEND_OWNER:       <người/nhóm vận hành>
CLEANUP_TICKET:      <mã ticket nội bộ>
RESULT:              pass / blocked / failed + bằng chứng
~~~

Các giá trị trong dấu ngoặc là placeholder; **không điền kết quả giả**. Bài STEP 4 là tài liệu hướng dẫn, **không tuyên bố các lệnh đã được chạy trên cluster thật**.

## Ghi nhớ

**ReclaimPolicy quyết định cách Kubernetes thu hồi PV/backend khi PVC bị xóa và claim được giải phóng:** `Retain` thường để PV ở trạng thái `Released` và **giữ backend asset** cho quy trình thủ công, trong khi `Delete` có thể yêu cầu CSI/provisioner xóa cả backend volume và PV. Chính sách của **PV hiện hữu** tại `spec.persistentVolumeReclaimPolicy` là điều phải đọc trước thao tác; `StorageClass.reclaimPolicy` chủ yếu đặt giá trị cho PV cấp phát động, không tự cập nhật hồi tố. **Xóa PVC khác xóa PV trực tiếp**: PVC/PV có protection finalizers, CSI cleanup bất đồng bộ và backend behavior phụ thuộc driver/version; không force xóa finalizer hay claimRef như mẹo dọn dữ liệu. StatefulSet PVC retention policy điều khiển **PVC có bị controller xóa không**, còn PV reclaim policy quyết định bước tiếp theo **khi PVC thực sự mất**. `Retain` không thay backup và có thể để lại volume tính phí; `Delete` không bảo đảm xóa mọi snapshot/backup hoặc secure erase. Trước khi xóa PVC, PV, StatefulSet hoặc namespace, hãy xác minh đúng claimRef/UID, policy, writer state, data owner, backup/restore, CSI/backend và kế hoạch cleanup. **Đọc trạng thái thật, không đoán số phận dữ liệu từ một lệnh `kubectl delete` — đó là nền tảng vận hành storage Kubernetes an toàn.**
