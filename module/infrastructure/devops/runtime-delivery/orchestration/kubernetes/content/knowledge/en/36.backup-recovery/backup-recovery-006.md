# Giới hạn của snapshot lưu trữ đối với tính nhất quán và phục hồi dịch vụ

Một PersistentVolumeClaim (PVC) của PostgreSQL được snapshot thành công, Kubernetes báo `readyToUse: true`, nhưng sau khi tạo volume mới từ snapshot, database không khởi động hoặc dữ liệu đơn hàng không khớp với file hóa đơn trong object storage. Đây không nhất thiết là lỗi của Kubernetes: **snapshot lưu trữ chỉ ghi nhận trạng thái của một phạm vi lưu trữ tại một thời điểm theo khả năng của backend**. Nó không tự biến toàn bộ hệ thống phân tán thành một bản sao lưu nhất quán và có thể phục hồi dịch vụ.

Bài thuộc chương **Sao lưu và phục hồi** trong module **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES**. Trọng tâm là hiểu ranh giới giữa dữ liệu volume, trạng thái Kubernetes, giao dịch ứng dụng và những phụ thuộc bên ngoài; từ đó xây dựng quy trình snapshot, khôi phục và xác minh dựa trên **trạng thái mong muốn, networking, storage, scheduling, RBAC và vận hành an toàn**.

## 1. Kết quả cần đạt

Sau bài học, bạn có thể:

- Giải thích `VolumeSnapshot`, `VolumeSnapshotClass`, `VolumeSnapshotContent` và vai trò CSI driver/snapshot controller.
- Phân biệt **storage-level consistency**, **crash consistency**, **filesystem consistency**, **application/transaction consistency** và **multi-volume/distributed consistency**.
- Nhận diện vì sao `readyToUse: true` hoặc tạo được PVC từ snapshot chưa chứng minh dữ liệu ứng dụng có thể sử dụng.
- Tách sao lưu dữ liệu PVC khỏi sao lưu metadata Kubernetes, etcd, Secret, chứng chỉ, cấu hình và hệ thống ngoài cluster.
- Phân tích giới hạn về RPO, RTO, retention, khả năng phục hồi khi mất cluster/zone/region, khóa mã hóa và độ phụ thuộc vào backend snapshot.
- Thực hành quy trình kiểm tra snapshot và khôi phục **cô lập**, kiểm chứng dữ liệu cùng chức năng dịch vụ trước khi chuyển traffic.

## 2. Snapshot nằm ở lớp nào?

Ứng dụng Kubernetes vận hành trên nhiều lớp trạng thái:

```mermaid
flowchart TD
    APP["Ứng dụng và giao dịch nghiệp vụ"] --> DB["Database, WAL/binlog, cache, queue"]
    DB --> FS["Filesystem / block device trong Pod"]
    FS --> PVC["PVC -> PV -> CSI volume"]
    PVC --> SNAP["CSI / backend storage snapshot"]
    APP --> META["Deployment, StatefulSet, Service, Secret, RBAC, CRD"]
    APP --> EXT["Dịch vụ ngoài: object storage, API, message broker"]
    META --> API["Kubernetes API / etcd"]
    SNAP -. "chỉ bao phủ phạm vi volume được chụp" .-> PVC
```

Khi CSI snapshot một PVC, dữ liệu được bảo vệ chủ yếu là **nội dung volume**. Nó không tự chụp các đối tượng API trong `etcd`, không sao lưu toàn bộ filesystem container ngoài volume, không bảo đảm ứng dụng đã flush dữ liệu trong bộ nhớ xuống đĩa và không chụp trạng thái của hệ thống ngoài volume đó.

### 2.1. Các lớp thường bị lẫn lộn

| Lớp | Ví dụ | Snapshot PVC thường ghi lại được? |
| --- | --- | --- |
| Block/file trên PV được chọn | File DB, data directory, file upload trên PVC | Có, trong phạm vi backend/driver hỗ trợ và trạng thái lưu trữ tại thời điểm chụp. |
| Buffer chưa ghi xuống volume | Dirty page trong RAM, transaction chưa flush | **Không bảo đảm**; các byte chưa xuống storage có thể không nằm trong snapshot. |
| Tính nhất quán của DB | Quan hệ giữa nhiều bảng, WAL/binlog, checkpoint, giao dịch phân tán | **Không tự bảo đảm**; cần phối hợp database/backup workflow. |
| PVC thứ hai của cùng ứng dụng | Volume log, volume dữ liệu khác | Không, trừ khi được snapshot riêng hay dùng cơ chế group nhất quán có hỗ trợ. |
| Kubernetes API metadata | Namespace, StatefulSet, Service, ConfigMap, RBAC, Secret, CRD | Không; cần kế hoạch sao lưu/khôi phục metadata riêng. |
| Cấu hình và chứng chỉ của control plane | etcd, PKI, manifest của installer | Không được bảo vệ chỉ nhờ snapshot PVC ứng dụng. |
| Dữ liệu ngoài cluster | S3-compatible object store, SaaS, queue được quản lý bên ngoài | Không; phải có phương án dữ liệu và đồng bộ riêng. |
| Image và dependency triển khai | Container image, Helm chart, GitOps revision, CSI/CNI version | Không; cần registry, artifact/IaC và quy trình tái dựng tương thích. |

Tương tự, **etcd snapshot** lưu trạng thái Kubernetes API và **CSI VolumeSnapshot** lưu volume là hai cơ chế khác nhau. Có cả hai vẫn chưa đủ để bảo đảm khôi phục dịch vụ nếu dữ liệu ngoài cluster, credential, khóa mã hóa hoặc chương trình ứng dụng không còn.

## 3. CSI VolumeSnapshot hoạt động thế nào?

### 3.1. Ba đối tượng chính

Kubernetes dùng các tài nguyên API mở rộng để yêu cầu snapshot volume thông qua **Container Storage Interface (CSI)**. Cluster cần các CRD snapshot, snapshot controller và CSI driver hỗ trợ snapshot; không phải mọi cluster/StorageClass đều có chức năng này.

| Đối tượng | Scope | Vai trò |
| --- | --- | --- |
| `VolumeSnapshot` (`snapshot.storage.k8s.io/v1`) | Namespace | Yêu cầu snapshot của PVC hoặc tham chiếu snapshot content đã có; cung cấp status cho người dùng. |
| `VolumeSnapshotClass` | Cluster | Chọn CSI driver và tham số snapshot; `deletionPolicy` định nghĩa xử lý snapshot backend khi tài nguyên liên quan bị xóa. |
| `VolumeSnapshotContent` | Cluster | Liên kết một snapshot API với snapshot thực trên backend CSI; chứa thông tin driver, snapshot handle và binding tới `VolumeSnapshot`. |

Các thành phần điều phối:

- **Snapshot controller** theo dõi `VolumeSnapshot` và `VolumeSnapshotContent`, quản lý binding và cập nhật các trạng thái liên quan.
- **CSI external-snapshotter sidecar** phối hợp với driver CSI để gọi các thao tác snapshot/kiểm tra trạng thái trên storage backend.
- **CSI storage driver + backend** thực hiện tạo, lưu trữ, nhân bản hoặc khôi phục snapshot theo khả năng của nhà cung cấp.

```mermaid
flowchart LR
    U["Operator tạo VolumeSnapshot"] --> VS["VolumeSnapshot"]
    VS --> CTRL["Snapshot controller"]
    CTRL --> VSC["VolumeSnapshotContent"]
    VSC --> SIDE["CSI external-snapshotter"]
    SIDE --> DRIVER["CSI driver / storage backend"]
    DRIVER --> STORE["Snapshot thực tế"]
    STORE -. "trạng thái khả dụng" .-> VS
    VS --> REST["PVC mới: dataSource=VolumeSnapshot"]
    REST --> PV["PV mới từ snapshot"]
```

Khi snapshot động thành công, backend có thể dùng copy-on-write, redirect-on-write hoặc một cơ chế khác. Những đặc điểm như thời gian chụp, dung lượng tính phí, atomicity, hỗ trợ cross-zone, mã hóa và cách khôi phục **do CSI driver và storage provider quy định**. Kubernetes API không áp đặt một mức nhất quán giao dịch cho cơ sở dữ liệu.

### 3.2. `readyToUse` có và không có ý nghĩa gì?

`VolumeSnapshot.status.readyToUse: true` cho biết snapshot được driver báo là **sẵn sàng dùng làm nguồn tạo volume mới** theo giao thức snapshot. Không nên suy diễn:

- Không có nghĩa database đã chạy checkpoint đúng lúc hoặc backup đã qua kiểm tra `restore`.
- Không có nghĩa nhiều PVC được snapshot cùng đúng một mốc thời gian.
- Không có nghĩa snapshot đã được copy sang tài khoản/khu vực độc lập để chịu sự cố xóa tài khoản hoặc mất backend.
- Không có nghĩa đã backup namespace, Secret, ứng dụng hoặc toàn bộ cluster.
- Không có nghĩa việc khôi phục PVC và khởi động workload sẽ đạt RTO/SLO mong muốn.

Ngược lại, `readyToUse: false` hoặc chưa có trường này có thể là snapshot đang xử lý, driver chưa hoàn tất, thiếu quyền hoặc lỗi storage. Xem `status.error`, Events và log snapshot controller/CSI trước khi kết luận.

### 3.3. Snapshots không tự biến thành bản backup độc lập

Nhiều storage snapshot tham chiếu dữ liệu gốc hoặc các khối chia sẻ trong cùng hệ thống lưu trữ. Nếu cả volume gốc và snapshot cùng phụ thuộc một pool/backend hoặc cùng tài khoản quản lý, sự cố ở failure domain ấy có thể ảnh hưởng cả hai. Chính sách `Retain` của `VolumeSnapshotContent` giữ tài nguyên backend theo cách driver hỗ trợ, nhưng **không thay thế** một bản sao dữ liệu độc lập, được kiểm thử, có phân quyền và retention riêng.

Để bảo vệ trước mất cluster, lỗi người vận hành, ransomware hoặc mất khu vực, thường cần kết hợp **backup/copy có thể khôi phục độc lập**, versioning/object lock nếu phù hợp, tách quyền và kiểm thử khôi phục trên một môi trường khác.

## 4. Năm mức nhất quán: snapshot đang bảo vệ điều gì?

Một snapshot “thành công” chỉ là tín hiệu kỹ thuật. Muốn biết dữ liệu có sử dụng được sau restore phải xác định **consistency contract** của dữ liệu đó.

### 4.1. Storage-level consistency

Backend ghi nhận các block ở một mốc hoặc theo cơ chế snapshot của nó. Với driver/backend cung cấp snapshot nguyên tử ở mức volume, bản chụp có thể phản ánh một ảnh block thống nhất tại điểm cắt. Nhưng Kubernetes không chuẩn hóa cách backend thực hiện atomic snapshot cho mọi thiết bị. Nếu driver không cung cấp bảo đảm đó, không tự gán nhãn “crash-consistent” chỉ vì API trả thành công.

### 4.2. Crash consistency

Một snapshot **crash-consistent** phản ánh dữ liệu tương tự trạng thái sau khi máy bất ngờ mất điện ở một thời điểm. Đây có thể là mức chấp nhận được cho filesystem hoặc ứng dụng có **journal/WAL** và cơ chế recovery đúng. Tuy nhiên, ứng dụng có thể mất các ghi chưa được fsync, phải replay journal/WAL, và có thể không phục hồi được nếu thiết kế lưu trữ không đủ.

Ví dụ: database dùng write-ahead log (WAL) trên **cùng một volume** và có cơ chế crash recovery hợp lệ. Snapshot block nguyên tử có thể cho phép database thực hiện recovery khi được chạy lại. Nhưng nếu WAL và data nằm trên **hai PVC snapshot lệch mốc**, database có thể thấy tập log và data file không tương thích.

### 4.3. Filesystem consistency

Filesystem consistency là tình trạng metadata/file được đồng bộ để filesystem có thể mount hoặc kiểm tra nhất quán. Công cụ như `fsfreeze` có thể hỗ trợ tạm ngừng ghi filesystem khi snapshot, tùy filesystem, storage driver và quy trình. **Filesystem nhất quán không đồng nghĩa ứng dụng nhất quán**: DB vẫn có cache và transaction chưa hoàn tất, còn các dịch vụ khác có thể tiếp tục ghi.

Nếu thao tác freeze không được phối hợp và có giới hạn thời gian, ứng dụng có thể bị chặn I/O, timeout, mất readiness hoặc gây gián đoạn. Việc freeze/unfreeze phải được thiết kế và giám sát bằng công cụ backup tương thích; Kubernetes `VolumeSnapshot` không tự cung cấp một hook pre/post snapshot chung cho mọi ứng dụng.

### 4.4. Application/transaction consistency

Application-consistent backup phải bảo đảm dữ liệu phản ánh một trạng thái logic mà ứng dụng có thể sử dụng, ví dụ:

- Chờ các transaction quan trọng hoàn thành hoặc đảm bảo có thể replay/rollback chính xác.
- Dùng API backup/checkpoint/flush chuyên dụng của database; đảm bảo WAL/binlog hoặc log cần thiết được giữ đủ.
- Giữ version/schema và dependency tương thích với dữ liệu.
- Với message queue hoặc hệ thống đặt hàng, xác định trạng thái “đã commit DB”, “đã phát event”, “đã ghi object” và cách xử lý khi lệch.

Các database khác nhau có phương pháp chuẩn khác nhau. PostgreSQL có base backup/WAL và phương án point-in-time recovery; MySQL/MariaDB có backup nhất quán theo engine và binlog; các hệ phân tán có snapshot/backup protocol riêng. Không giả định một lời gọi `fsfreeze` hay `kubectl exec ... checkpoint` là quy trình backup được hỗ trợ cho mọi database.

### 4.5. Multi-volume và distributed consistency

Nếu dịch vụ ghi vào nhiều PVC, storage snapshot từng PVC **không mặc nhiên cùng một thời điểm**. Nếu dịch vụ trải nhiều Pod/nhiều node hay có external queue/object store, vấn đề còn lớn hơn.

Một số storage provider hỗ trợ **consistency group** hoặc tính năng group snapshot, nhưng khả năng hỗ trợ, mức ổn định của API và semantics phụ thuộc driver/nền tảng. Cần xác minh cụ thể rằng cơ chế đó **cam kết tính nhất quán nguyên tử cho tập volume yêu cầu**; không coi việc tạo nhiều `VolumeSnapshot` liên tiếp là một group snapshot.

| Mức bảo vệ | Điều kiện cần | Điều vẫn có thể thiếu |
| --- | --- | --- |
| Tạo được snapshot PVC | CRD/controller/driver/storage backend hoạt động. | Tính nhất quán logic, bản sao ngoài failure domain. |
| Snapshot nguyên tử mức block | Backend/driver cam kết một ảnh dữ liệu thống nhất tại một thời điểm. | Buffer ứng dụng, transaction nhất quán. |
| Crash-consistent database | Storage snapshot đúng semantics, database có journaling/WAL và recovery khả dụng. | Giao dịch trên hệ ngoài volume; restore test chưa chắc đã qua. |
| Application-consistent database | Workflow database backup/checkpoint/flush/WAL phù hợp. | Nhất quán giữa nhiều hệ thống/DB hoặc mốc đồng bộ. |
| Phục hồi dịch vụ | Dữ liệu + cấu hình + Secret + image + network + dependencies + quy trình restore + kiểm thử. | Khả năng đáp ứng RPO/RTO nếu chưa đo trong diễn tập. |

## 5. Ví dụ thực tế: order-service, database và object storage

Hệ thống xử lý đơn hàng gồm:

- `orders-api` là Deployment, có 3 Pod, dùng ConfigMap và Secret để kết nối hệ thống.
- PostgreSQL là StatefulSet, data directory nằm trên PVC `pgdata-orders-0`.
- Đối tượng hóa đơn PDF lưu trên object storage ngoài cluster.
- Khi đơn được thanh toán, ứng dụng cập nhật DB rồi phát một event đến queue cho dịch vụ email.

Lúc 10:00 hệ thống ghi DB `order#42 = PAID`, lúc 10:00:02 upload file hóa đơn, lúc 10:00:04 phát event. Snapshot PVC tại khoảng 10:00:01 chỉ có thể phản ánh phần DB tùy semantics storage; nó **không** đồng thời sao lưu file PDF và trạng thái queue. Nếu khôi phục DB về 10:00:01 nhưng object store/queue ở trạng thái 10:05, ứng dụng có thể gặp:

- File hóa đơn tồn tại nhưng không còn bản ghi DB tham chiếu, hoặc ngược lại.
- Event/email đã được gửi trước sự cố nhưng DB sau restore cho thấy chưa gửi.
- Một transaction cũ được retry và tạo giao dịch trùng, nếu workflow không có idempotency key.
- Ứng dụng deploy phiên bản schema mới nhưng restore database schema cũ.

Đây là lý do cần **recovery boundary** rõ ràng: thời điểm nhất quán của mỗi hệ, cơ chế log/replay, outbox/idempotency, thứ tự khôi phục và cách đối soát dữ liệu sau sự cố. Một snapshot PVC đúng kỹ thuật có thể chỉ là **một thành phần** của kế hoạch.

## 6. Mục tiêu RPO/RTO và các giới hạn cần tính trước

**RPO (Recovery Point Objective)** là mức độ dữ liệu có thể mất tối đa tính theo thời gian. **RTO (Recovery Time Objective)** là thời gian tối đa để phục hồi chức năng dịch vụ đến mức đã cam kết.

Ví dụ hệ thống snapshot database mỗi 6 giờ, không có WAL/PITR hoặc bản backup độc lập bổ sung:

- Nếu snapshot gần nhất hợp lệ cách thời điểm sự cố gần 6 giờ, **RPO thực tế có thể xấp xỉ 6 giờ**, thậm chí tệ hơn nếu snapshot gần nhất lỗi hoặc không thể restore.
- Nếu mất 20 phút tạo volume, 15 phút khởi động/replay DB, 30 phút khôi phục metadata/secrets, 10 phút kiểm thử nghiệp vụ và 20 phút xử lý DNS/traffic, RTO đã là **95 phút**, chưa kể thời gian phát hiện/sự cố ngoài dự kiến.
- `readyToUse=true` sau vài giây không đại diện cho **thời gian khôi phục dịch vụ**.

| Yếu tố | Ảnh hưởng RPO | Ảnh hưởng RTO |
| --- | --- | --- |
| Tần suất snapshot | Khoảng cách giữa các điểm dữ liệu khả dụng. | Số bản và việc chọn điểm restore. |
| WAL/binlog/PITR | Có thể giảm mất dữ liệu giữa hai base backup. | Cần phát lại log và xác nhận điểm dừng chính xác. |
| Copy độc lập/cross-region | Bảo vệ khi bản snapshot cùng backend không còn. | Thời gian tải/chuyển dữ liệu lớn hoặc chờ tài nguyên khu vực khác. |
| Kích thước volume và throughput | Không trực tiếp làm tăng độ mới dữ liệu. | Tác động thời gian provisioning, copy, mount, replay. |
| CSI/StorageClass/zone | Snapshot có thể chỉ restore được trong vùng/storage được hỗ trợ. | Pod có thể Pending vì topology/volume attachment. |
| Kubernetes metadata và Secret | Thiếu cấu hình có thể làm mất bối cảnh recovery. | Chậm tái tạo Deployment, RBAC, Service, certificate, webhook. |
| Dịch vụ phụ thuộc | Nhiều hệ có thể ở mốc dữ liệu khác nhau. | Phục hồi và đối soát nhiều hệ trước khi mở traffic. |
| Diễn tập restore | Giúp phát hiện backup hỏng sớm để không bị mất dữ liệu quá mức. | Giúp đo thời gian và tìm bước thủ công làm chậm phục hồi. |

Viết mục tiêu kiểu “snapshot mỗi giờ nên RPO chắc chắn 1 giờ” là chưa đủ. Cần có giám sát backup thành công, retention phù hợp, chain log/PITR không bị đứt, độ lệch đồng hồ và bằng chứng **restore thực sự thành công**.

## 7. Kiểm tra cluster có hỗ trợ VolumeSnapshot không

Các câu lệnh sau chỉ **đọc trạng thái**. `shop` là namespace ví dụ; thay bằng namespace thực tế:

```bash
# API resources cần thiết để dùng CSI VolumeSnapshot
kubectl get crd volumesnapshots.snapshot.storage.k8s.io
kubectl get crd volumesnapshotcontents.snapshot.storage.k8s.io
kubectl get crd volumesnapshotclasses.snapshot.storage.k8s.io

kubectl get storageclass
kubectl get volumesnapshotclass
kubectl get pvc -n shop
kubectl get pods -n shop -o wide
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Nếu CRD không tồn tại, `kubectl get volumesnapshotclass`/`volumesnapshot` có thể báo Kubernetes không nhận diện resource; đây là dấu hiệu cluster **chưa cài API snapshot phù hợp**, không phải bằng chứng PVC đã mất dữ liệu.

Tiếp theo, kiểm tra StorageClass và PV có gắn với CSI driver hỗ trợ snapshot:

```bash
kubectl get storageclass STORAGE_CLASS -o yaml
kubectl get pvc PVC_NAME -n shop -o yaml
kubectl get pv PV_NAME -o yaml
kubectl get volumesnapshotclass SNAPSHOT_CLASS -o yaml
```

Thay `STORAGE_CLASS`, `PVC_NAME`, `PV_NAME`, `SNAPSHOT_CLASS` bằng tên thật. Các điểm cần xác nhận:

- `StorageClass.provisioner` và `PV.spec.csi.driver` (nếu là CSI PV) có phù hợp `VolumeSnapshotClass.driver` không?
- CSI driver có hỗ trợ thao tác snapshot và **restore từ snapshot** cho volume type, vùng, encryption và phiên bản driver hiện tại không?
- Các snapshot controller/sidecar có hoạt động và có quyền đọc/ghi các tài nguyên cần thiết không?
- Snapshot có retention, quota, phí storage, backup location và policy xóa nào?
- Hạ tầng khác môi trường ban đầu có hỗ trợ nhập/xuất/khôi phục snapshot không, hay chỉ restore được trong cùng tài khoản/pool/zone?

Không dựa duy nhất vào tên StorageClass chứa chữ “snapshot” để kết luận driver hỗ trợ. Hành vi thực tế phụ thuộc CSI driver.

## 8. Ví dụ VolumeSnapshot: tạo và quan sát

Giả sử namespace `shop` có PVC `orders-data` được CSI driver hỗ trợ snapshot. Cấu hình minh họa dưới đây có **placeholder** `example.csi.driver` và tên lớp snapshot; phải đối chiếu driver/class thực tế trước khi dùng. Ví dụ chỉ tập trung vào API, chưa bảo đảm application consistency.

### 8.1. VolumeSnapshotClass: do người quản lý storage chuẩn bị

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotClass
metadata:
  name: orders-snapshot-class
driver: example.csi.driver
deletionPolicy: Retain
```

`VolumeSnapshotClass` có phạm vi cluster. `driver` phải khớp CSI driver của PV. `deletionPolicy: Retain` hướng tới việc giữ snapshot backend khi xóa đối tượng snapshot/content theo semantics của CSI; nó **không** sao chép snapshot sang storage độc lập. Nếu dùng `Delete`, xóa các tài nguyên liên quan có thể làm xóa snapshot backend theo chính sách; cần kiểm tra cách backend triển khai và quyền thực tế.

Không nên tạo một VolumeSnapshotClass mới với driver giả trên cluster thật. Hãy dùng class đã được quản trị và được xác nhận phù hợp.

### 8.2. VolumeSnapshot: chọn đúng PVC

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: orders-data-snap-001
  namespace: shop
spec:
  volumeSnapshotClassName: orders-snapshot-class
  source:
    persistentVolumeClaimName: orders-data
```

Với snapshot động, `VolumeSnapshot` yêu cầu lấy nội dung từ PVC `orders-data` trong **cùng namespace** với VolumeSnapshot. Trước thao tác, workflow ứng dụng phải xác định có cần quiesce, backup/checkpoint hay đóng ghi không. Nếu dữ liệu là database, không dùng manifest này một mình làm cam kết “backup nhất quán”.

Sau khi hệ thống có snapshot được tạo qua GitOps/quy trình vận hành, quan sát:

```bash
kubectl get volumesnapshot -n shop
kubectl describe volumesnapshot orders-data-snap-001 -n shop
kubectl get volumesnapshot orders-data-snap-001 -n shop -o yaml
kubectl get volumesnapshotcontent
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Kiểm tra `status.readyToUse`, `status.restoreSize` (nếu có), `status.boundVolumeSnapshotContentName` và `status.error`. Nếu snapshot lỗi, trace từ Events tới CSI snapshot controller/sidecar và storage backend; tên Pod/namespace controller phụ thuộc cách cài đặt, không mặc định luôn ở một tên cố định.

### 8.3. Các trạng thái thường gặp

| Quan sát | Diễn giải có thể có | Hướng điều tra |
| --- | --- | --- |
| Không nhận diện resource `VolumeSnapshot` | Chưa cài/đăng ký CRD thích hợp hoặc quyền API. | CRD, snapshot controller, RBAC. |
| VolumeSnapshot không `readyToUse` | Backend tạo snapshot chưa hoàn tất hoặc gặp lỗi. | `status.error`, Events, log controller/CSI, quota/permission. |
| `boundVolumeSnapshotContentName` tồn tại nhưng vẫn lỗi | Có binding với content, song backend chưa tạo/đọc snapshot thành công. | VolumeSnapshotContent, snapshot handle, driver, status. |
| `readyToUse=true` nhưng restore PVC Pending | Snapshot sẵn cho restore, song provisioning/StorageClass/topology/quota còn lỗi. | PVC Events, provisioner, PV/CSI, encryption/zone. |
| PVC Bound nhưng database không khởi động | Khả năng lỗi consistency, WAL, version, permission, filesystem hoặc config. | DB recovery log, checksum, data directory, bảo đảm application consistency. |
| Restore được nhưng sai dữ liệu nghiệp vụ | Snapshot ở mốc không khớp giao dịch hoặc phụ thuộc ngoài volume. | Transaction/WAL/PITR, đối soát đối tượng ngoài cluster và event. |

## 9. Khôi phục từ snapshot thành một PVC mới

Để giảm rủi ro ghi đè dữ liệu hiện hành, **ưu tiên tạo một PVC phục hồi mới** và thử trong môi trường cô lập trước khi quyết định cutover. Ví dụ:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: orders-data-restore-test
  namespace: shop
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: orders-csi
  resources:
    requests:
      storage: 100Gi
  dataSource:
    name: orders-data-snap-001
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

Ở ví dụ, `orders-csi` là tên StorageClass placeholder, `100Gi` là kích thước yêu cầu **giả định không nhỏ hơn kích thước nguồn mà driver yêu cầu**. Trước khi triển khai phải xác nhận `VolumeSnapshot.status.restoreSize`, access mode/volume mode, driver, vùng, cấu hình mã hóa và các hạn chế của CSI provisioner. Không phải mọi snapshot có thể restore ra mọi StorageClass hoặc mọi zone.

Sau khi PVC được tạo, theo dõi:

```bash
kubectl get pvc orders-data-restore-test -n shop -o wide
kubectl describe pvc orders-data-restore-test -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

`Bound` cho biết PVC đã gắn với PV, **không** khẳng định dữ liệu lành hoặc ứng dụng tương thích. Cần gắn PVC mới vào một Pod **đọc/kiểm thử cô lập**, có image, UID/GID, filesystem permissions và cấu hình DB phù hợp. Không cho Pod production và Pod restore **cùng ghi** vào một data directory/volume nếu engine không hỗ trợ.

Với StatefulSet, claim có thể được tạo từ `volumeClaimTemplates` với tên xác định theo Pod ordinal. Khôi phục sang claim mới rồi chuyển StatefulSet sang dùng dữ liệu mới đòi hỏi quy trình mapping PVC/cutover phù hợp; **không xóa PVC cũ và đổi ngẫu nhiên tên claim** khi chưa xác minh ownership, retentionPolicy và mức gián đoạn.

### 9.1. Một kịch bản khôi phục an toàn để thử

1. Xác định mốc snapshot, ứng dụng/data version, loại consistency dự kiến và log/WAL cần thiết.
2. Dựng namespace hoặc môi trường thử cô lập với tài nguyên config tối thiểu cần thiết; không mở Ingress hoặc nối vào queue production khi chưa kiểm soát.
3. Tạo PVC mới từ VolumeSnapshot, chờ Bound, kiểm tra filesystem và log khởi động. Bảo đảm Pod test không chạy các background job có tác dụng lên dữ liệu production.
4. Chạy kiểm thử nghiệp vụ có thể kiểm chứng: số bản ghi, ràng buộc FK, checksum, mẫu giao dịch, DB integrity checks và query quan trọng.
5. Kiểm tra compatibility giữa image app, migration/schema, Secret/TLS, DNS/service dependency; nếu dùng WAL/PITR, phục hồi về mốc được chấp nhận và đối chiếu điểm dừng.
6. Đo thời gian từng bước: lấy snapshot, provision/restore volume, replay log, khởi động DB, khôi phục API/network và xác nhận lưu lượng.
7. Chỉ khi đủ bằng chứng mới thiết kế cutover thực tế với backup hiện trạng, maintenance window và kế hoạch khôi phục nếu cutover thất bại.

Các lệnh `kubectl apply`, đổi PVC của StatefulSet hoặc chuyển traffic đều **thay đổi cluster**; không thực hiện trên production chỉ để kiểm tra ví dụ sách học. Tập trung vào quy trình có khả năng quan sát, phê duyệt và rollback theo hệ thống đang quản lý.

## 10. Tính nhất quán của database: vì sao WAL, checkpoint và PITR quan trọng?

### 10.1. Data file và log phải tương thích

Database thường có buffer pool, metadata nội bộ, transaction log/WAL/binlog và cơ chế commit. Nếu hệ lưu trữ chụp một snapshot trong lúc có ghi:

- Các thay đổi đã được xác nhận ở tầng ứng dụng nhưng chưa durable đúng theo cam kết của DB có thể chưa nằm trong snapshot.
- Một giao dịch đang dở có thể cần rollback khi khởi động lại.
- Các data page đã ghi một phần cần được khôi phục bằng journal/WAL; mức độ thành công phụ thuộc thiết kế DB và tính nguyên tử của snapshot.
- Nếu WAL và data directory ở **volume khác nhau**, snapshot lệch mốc có thể phá ranh giới crash recovery.

Vì vậy, không đưa ra bảo đảm chung “có WAL thì snapshot online luôn an toàn”. Đọc tài liệu backup/recovery của database, cấu hình fsync/durability và **thử restore** từ chính storage/driver đang dùng.

### 10.2. Base backup + continuous log và point-in-time recovery

Một chiến lược thường gặp là:

```mermaid
flowchart LR
    BASE["Base backup nhất quán"] --> LOG["Lưu WAL / binlog liên tục"]
    LOG --> POINT["Chọn recovery target"]
    POINT --> RESTORE["Khôi phục + replay log"]
    RESTORE --> VERIFY["DB integrity + kiểm tra ứng dụng"]
```

Snapshot PVC có thể là một phần của base backup nếu workflow database và backend **hỗ trợ** cách chụp đó. Log liên tục được lưu ở nơi độc lập giúp giảm RPO, nhưng chain log phải đủ, liên tục và khớp base backup. Nếu thiếu một đoạn WAL/binlog hoặc khóa mã hóa của backup, không thể mặc nhiên phục hồi đến mốc mong muốn.

Trong hệ DB có replication, một lựa chọn là backup từ replica phù hợp. Tuy nhiên, replica lag, failover và tính nhất quán của log vẫn phải được tính vào RPO. Không cho rằng snapshot của một replica đang lag phản ánh trạng thái mới nhất của primary.

### 10.3. Chụp snapshot đồng thời nhiều thành phần

Ứng dụng có thể cần cả volume dữ liệu, volume WAL và một filesystem chứa dữ liệu tham chiếu. Có ba hướng thiết kế tùy công nghệ:

| Phương án | Khi nào phù hợp | Giới hạn |
| --- | --- | --- |
| Gom dữ liệu cần crash recovery vào một volume có snapshot nguyên tử được xác minh | Database nhỏ/vừa hoặc layout được DB hỗ trợ, có recovery journal/WAL. | Vẫn phải kiểm thử crash recovery và phụ thuộc ngoài volume. |
| Quiesce ứng dụng + snapshot theo orchestration | Có khả năng tạm dừng ghi an toàn và thời gian freeze đủ ngắn. | Có thể ảnh hưởng traffic, timeout; snapshot nhiều volume tuần tự không tự atomic. |
| Consistency group / native DB backup + log streaming | Nhiều volume hoặc hệ cần transaction consistency nghiêm ngặt. | Phụ thuộc hỗ trợ provider/DB, yêu cầu runbook và kiểm thử liên hệ giữa các bản. |

Nếu có hai database khác nhau cùng tham gia một giao dịch nghiệp vụ, ngay cả hai backup “application-consistent” riêng vẫn có thể không đồng nhất **trên ranh giới giao dịch phân tán**. Cần thiết kế recovery protocol, event replay/compensation, outbox hoặc khả năng đối soát.

## 11. Snapshot không sao lưu cluster và metadata phục vụ khôi phục

Khi mất toàn bộ cluster và chỉ còn snapshot volume, người vận hành vẫn cần tái tạo:

- Namespace, Deployment/StatefulSet, Service, Ingress/Gateway, NetworkPolicy và các label/selector.
- StorageClass, CSI driver/version, PV/PVC mapping, topology zone, access mode và các controller cần thiết để restore.
- Secret, certificate, khóa KMS, image registry credential, ServiceAccount và RBAC; lưu backup nhạy cảm bằng mã hóa và quyền truy cập phù hợp.
- CRD, custom resources, admission webhook, operator cùng đúng phiên bản để đọc schema/dữ liệu.
- GitOps/Helm/IaC, image digest, configuration, migration scripts và lịch sử release tương thích với data schema.
- DNS, TLS endpoint, external dependencies, queue/object storage, policy egress và các tuyến traffic khác.

`kubectl get all` **không** liệt kê đầy đủ mọi loại đối tượng Kubernetes; không dùng một bản export lệnh này làm toàn bộ cluster backup. Ngược lại, **etcd snapshot** bảo vệ phần lớn trạng thái API được lưu trong etcd nhưng không chứa byte dữ liệu của PVC thông thường, không bảo đảm bảo vệ dữ liệu hệ ngoài và không thay thế backup PKI/config của installer. Restore etcd là tác vụ control-plane có tác động lớn, phải theo runbook phiên bản/topology phù hợp.

### 11.1. Khôi phục thứ tự nào?

Một trình tự tham khảo khi phải dựng môi trường mới:

1. Khôi phục nền tảng cluster theo installer/provider, mạng node, storage driver/CSI và quyền truy cập cơ bản.
2. Áp dụng CRD/operator/admission và cấu hình hệ thống theo thứ tự phụ thuộc, tránh webhook chưa có endpoint làm kẹt API.
3. Khôi phục Namespace, cấu hình, Secret/certificate, StorageClass, PV/PVC binding theo cách hỗ trợ của backup tool.
4. Provision volume từ snapshot/backup phù hợp; đưa database/stateful dependency lên và thực hiện recovery/consistency checks.
5. Khôi phục Deployment/StatefulSet/service workload và các tích hợp bên ngoài sau khi DB đã đạt điểm phục hồi mong muốn.
6. Kiểm thử nghiệp vụ, TLS/DNS/network và readiness; chỉ sau đó mở traffic, theo dõi lỗi/latency và đối soát dữ liệu.

Thứ tự chính xác phụ thuộc công cụ backup, plugin CSI, loại database và quan hệ phụ thuộc. Một số bước có thể được tự động hóa trong GitOps/backup solution nhưng cần xác nhận rollback, cấu hình và tính nhất quán thực tế.

## 12. Bảo mật, retention và khả năng khôi phục khi gặp sự cố lớn

### 12.1. Phạm vi lỗi: snapshot có nằm cùng nơi với dữ liệu gốc?

| Sự cố giả định | Snapshot cùng backend có thể giúp? | Cần bổ sung gì? |
| --- | --- | --- |
| Xóa nhầm file trong PVC, snapshot trước đó còn hợp lệ | Có thể, nếu có khả năng restore và retention. | Kiểm thử khôi phục file/volume, thời điểm snapshot và quyền. |
| Hỏng filesystem/database logic đã tồn tại trước snapshot | Có thể restore chính dữ liệu lỗi. | Giữ nhiều điểm backup, integrity checks và PITR. |
| Mất node nhưng backend storage vẫn còn | Có thể không cần restore snapshot; volume có thể attach lại. | HA, storage topology, scheduler và thời gian attach/recover. |
| Mất storage pool/account/zone gốc | Snapshot cùng failure domain cũng có thể mất. | Copy/backup sang failure domain độc lập, kiểm tra cross-region restore. |
| Xóa snapshot bằng quyền quản trị bị lộ | Snapshot retention thông thường có thể không đủ. | Least privilege, immutable/offsite backup, tách tài khoản/quyền. |
| Mất khóa KMS hoặc Secret để giải mã | Snapshot còn byte nhưng không đọc được. | Key backup/escrow/lifecycle phù hợp với chính sách bảo mật. |
| Xóa Namespace/cluster metadata | Snapshot backend có thể còn nhưng không tự khôi phục API objects. | Backup cấu hình/metadata, mapping snapshot handles và công cụ restore. |

### 12.2. Retention và deletionPolicy

`VolumeSnapshotClass.deletionPolicy` quyết định cách xóa tài nguyên snapshot backend khi các đối tượng được dọn, theo semantics của CSI. `Retain` có thể giữ snapshot backend ngay cả khi VolumeSnapshotContent bị xóa, dẫn tới **tài nguyên mồ côi, chi phí và nhu cầu quản lý riêng**. `Delete` có thể xóa snapshot backend khi dọn resource, làm mất điểm khôi phục. Đây là quyết định vòng đời dữ liệu, cần quản lý qua policy retention, ownership, backup inventory và kiểm tra định kỳ.

Một snapshot không thể thay thế backup retention đa lớp: giữ nhiều mốc thời gian, bản sao offsite/immutable khi cần, mã hóa khi lưu và truyền, quyền tạo/xóa được tách hợp lý và cảnh báo khi job thất bại.

## 13. Runbook kiểm tra snapshot và diễn tập phục hồi

### Giai đoạn A: Thiết kế backup contract

Trước khi cấu hình schedule, đội ứng dụng và đội nền tảng cần thống nhất:

| Câu hỏi | Ví dụ câu trả lời cần có |
| --- | --- |
| Dữ liệu nào phải phục hồi? | DB PostgreSQL, object hóa đơn, queue state, Kubernetes metadata. |
| Đơn vị nhất quán là gì? | Một transaction DB, nhiều PVC, hoặc toàn bộ đơn hàng + file + event. |
| RPO/RTO cho từng dịch vụ? | RPO 15 phút, RTO 2 giờ (chỉ đạt nếu đã kiểm chứng). |
| Làm sao đạt consistency? | Native DB backup + WAL/PITR, quiesce hoặc group snapshot có cam kết. |
| Dữ liệu nằm ở đâu? | CSI PV, DB managed, object storage; có cùng failure domain không? |
| Ai sở hữu backup/snapshot? | RBAC/service account cụ thể, on-call, key custodian, đội ứng dụng. |
| Restore bằng công cụ nào? | CSI restore PVC + workflow DB recovery + GitOps metadata. |
| Kiểm tra thế nào? | Restore cô lập, checksum, DB integrity, smoke test API, đối soát sự kiện. |

### Giai đoạn B: Preflight trước khi chụp

```bash
kubectl get pvc -n shop -o wide
kubectl get pods -n shop -o wide
kubectl get storageclass
kubectl get volumesnapshotclass
kubectl get volumesnapshot -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
```

Ngoài việc đọc Kubernetes, đối chiếu backup job của DB, log/WAL archival, latency/dung lượng disk, volume topology và thời điểm dữ liệu ứng dụng được quiesce nếu quy trình cần. Xác minh snapshot class, driver và chính sách retention. Các lệnh `kubectl` chỉ là một phần của bằng chứng.

### Giai đoạn C: Tạo snapshot theo workflow của ứng dụng

1. Ghi nhận timestamp/ID backup, phiên bản application/schema, volume/PVC và driver.
2. Thực hiện **bước ứng dụng hỗ trợ** để lấy consistency contract (ví dụ native DB backup/WAL hoặc quiesce), kèm kiểm tra timeout và rollback nếu không thể freeze.
3. Tạo VolumeSnapshot hoặc nhóm snapshot theo cơ chế hỗ trợ; nếu nhiều volume, bảo đảm có điểm nhất quán chung theo cam kết của công nghệ.
4. Đọc `readyToUse`, error/Events, bản ghi backend và checksum/manifest backup cần thiết; chỉ đánh dấu backup usable khi các kiểm tra phù hợp đã pass.
5. Kết thúc quiesce một cách an toàn và xác nhận dịch vụ phục vụ bình thường.
6. Copy dữ liệu sang nơi độc lập nếu yêu cầu RPO/DR; kiểm tra snapshot retention, key và quyền xóa.

### Giai đoạn D: Restore test cô lập

1. Chọn snapshot theo mục tiêu RPO; xác định có cần WAL/binlog nào để đạt mốc yêu cầu.
2. Dựng tài nguyên restore ở môi trường riêng; tránh nối Pod test với queue/payment/email production.
3. Tạo PVC từ snapshot hoặc import backup theo driver; ghi thời gian volume `Bound`.
4. Khôi phục DB, chạy crash recovery/PITR và các integrity checks theo hướng dẫn database.
5. Chạy smoke test API và kiểm tra một chuỗi thao tác nghiệp vụ, đối soát dữ liệu ngoài DB.
6. Đo tổng RTO từ lúc phát hiện đến khi phục vụ được, không chỉ thời gian PVC Bound; lưu bằng chứng và cải tiến runbook.

### Giai đoạn E: Quyết định cutover

Chỉ chuyển production traffic khi có bằng chứng dữ liệu/ứng dụng đạt mục tiêu. Ghi rõ thời điểm kết thúc nhận ghi vào hệ cũ, điểm phục hồi được chọn, thay đổi DNS/Service/Ingress/Gateway và cách ngăn double writer. Có phương án tạm dừng và quay lại phiên bản an toàn nếu validation thất bại.

## 14. Năm tình huống điều tra điển hình

### Tình huống 1: Snapshot `readyToUse=true`, PostgreSQL vẫn không start

**Dấu hiệu:** PVC restored ở trạng thái Bound; Pod DB CrashLoopBackOff, log báo missing WAL hoặc data files không tương thích.

**Điều tra:** Snapshot có đạt cam kết block-level atomicity không? Data và WAL có nằm cùng volume hay được snapshot đồng bộ? Cấu hình fsync/backup có đúng không? Phiên bản PostgreSQL và UID/file permissions có khớp? Có đoạn WAL archive cần replay không?

**Hành động:** Dùng workflow backup/restore được PostgreSQL hỗ trợ, xác minh WAL và version; không coi PVC Bound là bằng chứng backup thành công. Nếu log đòi WAL còn thiếu, không ép DB bỏ qua khôi phục để mở dịch vụ.

### Tình huống 2: Một ứng dụng dùng hai PVC, snapshot từng cái đều thành công

**Dấu hiệu:** PVC data snapshot lúc 12:00:00, PVC log snapshot 12:00:08. Khi restore, database báo recovery error.

**Phân tích:** Mốc dữ liệu và log khác nhau; Kubernetes không cung cấp cam kết consistency group chỉ bằng hai tài nguyên VolumeSnapshot độc lập.

**Hướng xử lý:** Thiết kế một điểm đóng ghi/backup nhất quán, dùng native DB backup hoặc group snapshot được backend cam kết; thử restore cả bộ theo đúng thứ tự và logic DB.

### Tình huống 3: Khôi phục database xong nhưng thiếu hóa đơn

**Dấu hiệu:** DB trở lại mốc 08:00, object store vẫn ở 12:00. Một số hóa đơn tồn tại không có order tương ứng; một số event đã phát nhưng DB chưa ghi nhận.

**Phân tích:** Snapshot PVC DB không bao phủ object storage/queue. Cần xác định điểm nhất quán nghiệp vụ, dùng đối soát và cơ chế idempotency/replay/compensation.

**Hướng xử lý:** Lập thứ tự restore dữ liệu, audit các transaction sau mốc 08:00, xử lý lại event theo khóa chống trùng, kiểm thử luồng thanh toán/hóa đơn trước khi mở traffic.

### Tình huống 4: Cluster mất vùng lưu trữ, snapshot cũng biến mất

**Dấu hiệu:** PVC và snapshot được tạo trên cùng storage pool/tài khoản, sự cố làm không truy cập được cả hai.

**Phân tích:** Snapshot không tạo bản sao độc lập qua failure domain. `Retain` trên SnapshotClass không bảo vệ khi backend bị mất.

**Hướng xử lý:** Dùng backup/copy offsite hoặc giải pháp provider hỗ trợ cross-region; thử dựng volume trong vùng/cluster khác, kiểm tra quyền, mã hóa và thông lượng phục hồi.

### Tình huống 5: Có snapshot PVC nhưng ứng dụng không phục vụ sau restore

**Dấu hiệu:** Data volume mount thành công, nhưng Pod bị lỗi Secret, Service không có endpoint ready hoặc CRD/Operator chưa có.

**Phân tích:** Phục hồi dữ liệu không khôi phục metadata Kubernetes, image, RBAC, CRD và dependencies. Ngay cả khi DB lên được, request ngoài còn phụ thuộc DNS/TLS/Ingress/Gateway.

**Hướng xử lý:** Khôi phục cấu hình từ backup/GitOps, xác minh operator/CRD/CSI, Secret và certificate; kiểm tra rollout, readiness, EndpointSlice, kết nối ngoài, workload và smoke test trước khi kết luận phục hồi hoàn tất.

## 15. Bài thực hành tự đánh giá

### Bài 1: Đánh giá tính nhất quán

Một hệ PostgreSQL sử dụng PVC `pg-data` cho data files, PVC `pg-wal` cho WAL; snapshot độc lập của hai volume được tạo chênh nhau 15 giây, cả hai `readyToUse=true`.

**Câu hỏi:** Có thể tuyên bố đạt application consistency không? Bằng chứng gì cần bổ sung?

**Đáp án định hướng:** Chưa. Cần xác minh khả năng atomic group snapshot hoặc quy trình DB backup tạo một điểm nhất quán giữa data/WAL, tính liên tục của log và thử restore/recovery đúng phiên bản. Hai `readyToUse` chỉ nói từng snapshot đã sẵn sàng theo driver.

### Bài 2: Tính RPO và RTO thực tế

Ứng dụng có snapshot mỗi 4 giờ, bản mới nhất hợp lệ chụp lúc 08:00, xảy ra sự cố lúc 11:30. Không có WAL/PITR. Quá trình khôi phục volume mất 40 phút, DB recovery 20 phút, kiểm tra/đưa API lên 25 phút, phát hiện sự cố sau 15 phút.

**Câu hỏi:** Nếu dùng snapshot 08:00, mất dữ liệu trong khoảng nào? Tổng thời gian phục hồi theo kịch bản này?

**Đáp án:** Có nguy cơ mất các thay đổi từ sau 08:00 tới 11:30, tức **3 giờ 30 phút**. RTO thực tế giả định là **15 + 40 + 20 + 25 = 100 phút**, chưa tính bất kỳ thời gian phát sinh khác. Lịch snapshot 4 giờ không nói gì về RTO 100 phút nếu chưa được đo và kiểm thử.

### Bài 3: Restore sang cluster mới

Bạn có một CSI snapshot và một bản xuất YAML Deployment. Cluster cũ bị xóa. Cluster mới chưa cài CSI driver và mất Secret giải mã volume.

**Câu hỏi:** Vì sao không thể tạo PVC từ snapshot ngay? Cần chuẩn bị thêm gì?

**Đáp án định hướng:** Cần CRD/controller snapshot, CSI provisioner/driver phù hợp, khả năng truy cập snapshot backend, StorageClass/topology được hỗ trợ và khóa mã hóa. Deployment YAML đơn lẻ không gồm đủ Namespace, Secret, ConfigMap, Service/RBAC, CRD và external dependencies; phải khôi phục toàn bộ phần cần thiết cho dịch vụ.

### Bài 4: Chọn chiến lược đúng với mục tiêu

Hệ thống đặt hàng có RPO 5 phút, RTO 45 phút, database ghi liên tục vào PVC, object store nằm ngoài cluster. Có hai đề xuất:

- **A:** Snapshot PVC mỗi 24 giờ, không kiểm thử restore.
- **B:** Native DB base backup + log archival/PITR, snapshot volume làm điểm phục hồi bổ sung, sao lưu object/metadata độc lập và diễn tập restore định kỳ.

**Đáp án định hướng:** B là hướng đáp ứng mục tiêu tốt hơn vì có khả năng phục hồi theo mốc thời gian và bảo vệ nhiều lớp trạng thái. Nhưng vẫn phải **đo** tốc độ restore, đảm bảo log liên tục, điểm nhất quán giữa DB và object/queue cùng đủ tài nguyên để đạt RTO 45 phút. Không thể cam kết 45 phút chỉ từ tên giải pháp.

## 16. Checklist đánh giá snapshot có thực sự phục hồi được dịch vụ

- [ ] Biết rõ dữ liệu nằm trên PVC nào, DB nào, object store/queue nào và metadata Kubernetes nào.
- [ ] Xác minh CSI driver/VolumeSnapshotClass, snapshot controller, StorageClass và khả năng restore trên môi trường mục tiêu.
- [ ] Hiểu mức nhất quán mà **backend cam kết**, không suy luận từ `readyToUse=true`.
- [ ] Đảm bảo có workflow DB backup/WAL/PITR hoặc quiesce phù hợp với giao dịch cần bảo vệ.
- [ ] Với nhiều PVC, có kế hoạch consistency group hoặc orchestration tạo cùng điểm khôi phục; không chỉ tạo snapshot tuần tự.
- [ ] Xác định RPO/RTO, tần suất snapshot, log retention, storage throughput và thời gian phục hồi đã đo.
- [ ] Có backup Kubernetes metadata, CRD/operator, Secret/PKI, image/config, CSI/CNI và dịch vụ bên ngoài.
- [ ] Có bản sao/backup ngoài failure domain khi yêu cầu bảo vệ trước mất backend/region/tài khoản.
- [ ] Hiểu `deletionPolicy`, retention, quyền xóa, mã hóa/KMS, quota và khả năng chi trả storage.
- [ ] Kiểm thử restore PVC mới ở môi trường cô lập, không tạo double writer hay phát side effect production.
- [ ] Kiểm tra data integrity, DB recovery, schema version, endpoints, readiness và request nghiệp vụ.
- [ ] Lưu biên bản diễn tập: mốc backup, hash/ID, thời gian từng pha, lỗi, chênh lệch dữ liệu và thay đổi runbook.

**Ghi nhớ:** Snapshot lưu trữ giúp ghi lại trạng thái volume theo khả năng của CSI/backend, nhưng **snapshot thành công không đồng nghĩa ứng dụng nhất quán, backup độc lập hoặc dịch vụ đã có thể phục hồi**. Muốn đáp ứng RPO/RTO cần kết hợp backup database đúng cơ chế, lưu log, bảo vệ metadata và phụ thuộc ngoài volume, kiểm thử restore cô lập và xác nhận nghiệp vụ trước khi chuyển traffic.
