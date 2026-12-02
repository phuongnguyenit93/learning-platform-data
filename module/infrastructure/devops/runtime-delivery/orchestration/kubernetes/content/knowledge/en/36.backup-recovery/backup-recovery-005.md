# Sao lưu volume cùng dữ liệu ứng dụng nhất quán

## 1. Mục tiêu: khôi phục được ứng dụng, không chỉ khôi phục được ổ đĩa

Trong Kubernetes, Pod có thể bị thay thế bất cứ lúc nào; dữ liệu cần tồn tại độc lập với vòng đời Pod thường được đặt trong **PersistentVolumeClaim (PVC)** và lưu trên PersistentVolume (PV) do hệ thống storage cấp phát. Tuy nhiên, sao chép dữ liệu từ một volume đang có ứng dụng ghi liên tục chưa chắc tạo ra bản sao có thể phục hồi đúng.

Ví dụ: một ứng dụng xử lý đơn hàng lưu dữ liệu chính trong PostgreSQL trên PVC, file đính kèm trên PVC thứ hai và thông tin cấu hình trong ConfigMap/Secret. Nếu chỉ tạo snapshot của PVC chứa file đính kèm, ta có thể thu được file chưa ghi xong, hoặc file mới nhưng giao dịch tham chiếu đến file chưa có trong bản sao database. Ngay cả khi từng snapshot hợp lệ, **trạng thái tổng thể của ứng dụng** vẫn có thể không nhất quán.

Bài học thuộc module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`, tập trung vào Kubernetes từ Pod, Deployment, Service đến networking, lưu trữ, scheduling, RBAC và autoscaling, với mục tiêu vận hành workload theo trạng thái mong muốn và thực hành an toàn. Trong chương **Sao lưu và phục hồi**, chủ đề này đi sâu vào việc phối hợp **volume**, **ứng dụng** và **kiểm thử phục hồi**, thay vì chỉ lưu manifest hoặc chụp ảnh volume.

Sau bài học, bạn sẽ có thể:

- Giải thích sự khác nhau giữa bản sao **crash-consistent**, **filesystem-consistent** và **application-consistent**.
- Chọn cách bảo vệ dữ liệu phù hợp cho file thông thường, database và ứng dụng có nhiều PVC.
- Sử dụng Kubernetes `VolumeSnapshot` qua CSI và biết những giới hạn của nó.
- Thiết kế quy trình tạm dừng/đồng bộ ghi, tạo snapshot, tiếp tục ghi, lưu bản sao độc lập và kiểm chứng.
- Khôi phục PVC sang môi trường kiểm thử, đối chiếu cả dữ liệu lẫn tính đúng đắn ở tầng ứng dụng.
- Đặt RPO/RTO và lập tiêu chí chấp nhận cho công việc sao lưu.

## 2. Ba cấp độ nhất quán phải phân biệt

| Cấp độ | Điều được bảo đảm ở mức khái niệm | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Crash-consistent** | Dữ liệu tương đương thời điểm hệ thống đột ngột mất điện, theo ngữ nghĩa của backend snapshot | Snapshot một block volume khi Pod vẫn ghi | Có thể cần filesystem journal recovery và database WAL redo; nhiều volume có thể lệch thời điểm |
| **Filesystem-consistent** | Dữ liệu filesystem đã được đồng bộ/đóng băng phù hợp trước khi chụp | Flush và `fsfreeze` với filesystem hỗ trợ | Không bảo đảm transaction hoặc quan hệ giữa nhiều dịch vụ nhất quán |
| **Application-consistent** | Ứng dụng hoặc database xác nhận bản sao có trạng thái phục hồi hợp lệ, với transaction/log/metadata được phối hợp | Backup PostgreSQL bằng công cụ native có WAL hợp lệ; quiesce ứng dụng rồi chụp snapshot | Phụ thuộc quy trình, kiến trúc ứng dụng và khả năng kiểm chứng sau restore |

**Crash-consistent không đồng nghĩa với hỏng dữ liệu.** Hệ quản trị database có thể tự phục hồi từ WAL/journal sau một crash, nhưng chỉ khi bản sao chứa đủ dữ liệu và log, cùng điều kiện mà công cụ/database hỗ trợ. Không nên lấy khả năng recover sau crash làm bằng chứng rằng mọi snapshot bất kỳ đều đủ an toàn.

**Filesystem-consistent không tự động là application-consistent.** Việc ghi các page dữ liệu và log vào đĩa có thể theo thứ tự mà chỉ engine database mới hiểu. Với nhiều volume, đóng băng một filesystem cũng không tạo điểm thời gian nguyên tử cho toàn bộ ứng dụng.

Một yêu cầu đúng nên mô tả **mức nhất quán cần đạt**, **phạm vi dữ liệu**, **RPO/RTO** và cách thử lại, thay vì chỉ ghi “backup thành công”.

### RPO, RTO và thời gian giữ bản sao

- **RPO (Recovery Point Objective):** chấp nhận mất tối đa bao nhiêu dữ liệu, tính từ thời điểm sự cố về thời điểm có thể phục hồi. Nếu RPO là 15 phút, snapshot mỗi 24 giờ không thể tự đáp ứng yêu cầu.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để đưa dịch vụ hoạt động trở lại, gồm tạo tài nguyên, phục hồi dữ liệu, chuyển lưu lượng và kiểm tra ứng dụng.
- **Retention:** giữ bao nhiêu điểm phục hồi, trong bao lâu và ở vị trí nào. Chính sách retention phải tính cả nhu cầu audit, xóa dữ liệu theo quy định và khả năng ransomware.
- **Failure domain:** nơi lưu backup có độc lập với cluster, storage backend, quyền quản trị và khu vực sự cố hay không.

Ví dụ minh họa:

| Workload | RPO mục tiêu | RTO mục tiêu | Phương án khả thi |
| --- | --- | --- | --- |
| File nội bộ thay đổi ít | 24 giờ | 4 giờ | Backup định kỳ sang object storage độc lập, restore thử theo lịch |
| Database đơn hàng | 15 phút | 1 giờ | Base backup có xác nhận của database + WAL/binlog liên tục + quy trình PITR |
| Dịch vụ phân tán đa volume | 5 phút | 2 giờ | Cơ chế backup ứng dụng hỗ trợ consistency toàn cụm hoặc tính năng group snapshot được chứng minh |

*Các số trong bảng là giả định bài tập. RPO/RTO thực tế phải do chủ sở hữu dữ liệu và nhóm vận hành thống nhất; không suy ra từ khả năng kỹ thuật của CSI.*

## 3. Hiểu đúng PVC, PV và VolumeSnapshot

Kubernetes cung cấp đối tượng `VolumeSnapshot` để yêu cầu chụp snapshot của PVC thông qua **Container Storage Interface (CSI)**. Các thành phần thường gồm:

- `PersistentVolumeClaim`: yêu cầu storage mà Pod đang dùng.
- `PersistentVolume`: volume được cấp phát và ràng buộc với PVC; với CSI PV có driver và volume handle do storage backend quản lý.
- `VolumeSnapshot`: yêu cầu snapshot một PVC trong một namespace.
- `VolumeSnapshotClass`: lớp snapshot dùng để định tuyến đến CSI driver và chính sách xóa snapshot.
- `VolumeSnapshotContent`: đối tượng cluster-scoped kết nối yêu cầu snapshot với bản snapshot thực ở backend.
- CSI snapshot controller, CSI external-snapshotter và CSI driver: phối hợp xử lý vòng đời snapshot.

Không phải CSI driver nào cũng hỗ trợ snapshot; việc cluster có StorageClass hoặc PVC đang chạy **không chứng minh** đã cài CRD/controller snapshot, hay backend hỗ trợ snapshot nhất quán theo nhu cầu ứng dụng.

~~~mermaid
flowchart TD
    APP["Ứng dụng / database"] --> PVC["PVC nguồn"]
    PVC --> PV["PV qua CSI driver"]
    BACKUP["Quy trình backup ứng dụng"] --> Q["Quiesce / backup native / checkpoint"]
    Q --> SNAP["VolumeSnapshot"]
    SNAP --> CONTENT["VolumeSnapshotContent"]
    CONTENT --> STORE["Snapshot trong storage backend"]
    STORE --> COPY["Bản sao độc lập / repository backup"]
    COPY --> TEST["Phục hồi thử và xác minh"]
    BACKUP --> META["Manifest, metadata, log/WAL, khóa giải mã"]
    META --> TEST
~~~

Sơ đồ là mô hình khái niệm: **snapshot nội bộ storage không mặc nhiên là backup độc lập**. Một snapshot có thể chia sẻ cùng thiết bị, quyền truy cập hoặc vùng lỗi với dữ liệu gốc. Nếu lỗi backend, xóa nhầm tài khoản hay mất cluster làm mất cả nguồn và snapshot, mục tiêu bảo vệ dữ liệu chưa đạt.

### Kiểm tra môi trường trước khi thao tác

Chạy lệnh theo đúng Kubernetes context và quyền đọc được cấp:

~~~bash
kubectl config current-context
kubectl get storageclasses
kubectl get volumesnapshotclasses.snapshot.storage.k8s.io
kubectl get volumesnapshotcontents.snapshot.storage.k8s.io
kubectl -n app-staging get pvc -o wide
kubectl -n app-staging get pods -o wide
~~~

Namespace `app-staging` chỉ là ví dụ; thay bằng namespace phù hợp. Nếu Kubernetes trả về lỗi không nhận dạng resource `volumesnapshotclasses`, cần kiểm tra CSI snapshot CRD/controller đã được cài chưa. Nếu báo `Forbidden` thì cần xác minh quyền RBAC; không được kết luận snapshot không tồn tại.

Kiểm tra driver/StorageClass của PVC thực tế:

~~~bash
kubectl -n app-staging get pvc reports-data -o yaml
kubectl get pv PV_NAME -o yaml
kubectl get volumesnapshotclass -o yaml
~~~

Thay `PV_NAME` bằng tên PV được trường `spec.volumeName` của PVC báo về. Đối chiếu `spec.csi.driver` của PV và `driver` của VolumeSnapshotClass, cùng hướng dẫn tương thích, hạn mức snapshot, kích thước/loại volume và chính sách backup của nhà cung cấp.

**Lưu ý:** Không tải về hoặc chia sẻ nguyên văn ConfigMap/Secret, credential hoặc output chứa thông tin nhạy cảm. Hồ sơ kiểm kê chỉ cần tên tài nguyên, driver, loại bảo vệ và bằng chứng cần thiết.

## 4. Tạo VolumeSnapshot cho một PVC

Ví dụ dưới đây giả sử namespace `app-staging` đã có PVC `reports-data`, CSI snapshot API đã sẵn sàng và VolumeSnapshotClass `csi-backup` đã được quản trị viên xác nhận tương thích. Tên lớp, dung lượng, namespace và PVC đều là **giá trị minh họa**, phải thay bằng tài nguyên thật; **không áp dụng nguyên mẫu lên production**.

~~~yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: reports-20261129
  namespace: app-staging
  labels:
    purpose: restore-test
spec:
  volumeSnapshotClassName: csi-backup
  source:
    persistentVolumeClaimName: reports-data
~~~

Sau khi lưu thành `snapshot.yaml`, yêu cầu tạo snapshot:

~~~bash
kubectl apply -f snapshot.yaml
kubectl -n app-staging get volumesnapshot reports-20261129
kubectl -n app-staging describe volumesnapshot reports-20261129
kubectl -n app-staging get volumesnapshot reports-20261129 \
  -o jsonpath='{.status.readyToUse}{"\n"}'
~~~

Trường `status.readyToUse: true` cho biết snapshot đã được backend/controller báo là có thể dùng để tạo volume mới. Nó **không chứng nhận snapshot có application consistency**, không chứng minh repository backup độc lập đã nhận dữ liệu, và không thay thế việc restore kiểm thử.

Quan sát thêm `status.boundVolumeSnapshotContentName`, sự kiện trong VolumeSnapshot và tình trạng VolumeSnapshotContent khi cần điều tra. Trên một số nền tảng, snapshot hoàn tất bất đồng bộ; không được suy rằng chỉ cần `kubectl apply` trả mã 0 là dữ liệu đã sao lưu xong.

### Chính sách xóa và độ bền

Trường `deletionPolicy` của `VolumeSnapshotClass` hoặc `VolumeSnapshotContent` có thể là `Delete` hoặc `Retain` tùy cấu hình. Với `Retain`, việc xóa VolumeSnapshot có thể để lại snapshot trong backend để quản trị viên xử lý tiếp; đây không phải retention policy đầy đủ của hệ thống backup. Cần kiểm tra quy trình dọn dẹp, khôi phục và tính phí tại storage provider. Không xóa resource thử nghiệm nếu chưa biết chính sách và phụ thuộc của snapshot.

## 5. Làm thế nào để dữ liệu ứng dụng nhất quán?

Cách tạo snapshot ở mục 4 chỉ giải quyết cơ chế storage. Để dùng trong khôi phục nghiệp vụ, nhóm vận hành cần phối hợp ứng dụng **trước, trong và sau thời điểm chụp**.

### Trường hợp A: thư mục file thông thường

Ví dụ một ứng dụng ghi báo cáo ra PVC, không có engine database và có khả năng tạm dừng ghi.

1. Yêu cầu ứng dụng dừng nhận **thao tác ghi mới**, đồng thời cho các thao tác đang chạy hoàn tất. Nếu chạy nhiều replica, áp dụng write barrier cho **tất cả nơi có thể ghi**, không chỉ một Pod.
2. Flush buffer tại tầng ứng dụng; xác định metadata/index liên quan đã được ghi hoàn chỉnh.
3. Khi kiến trúc/storage cho phép và được phê duyệt, đồng bộ hoặc đóng băng filesystem một cách kiểm soát. `fsfreeze` đòi hỏi loại filesystem và quyền hệ điều hành phù hợp, thường phải thao tác từ host hoặc container đặc quyền; không coi đây là thao tác `kubectl` phổ quát.
4. Yêu cầu snapshot. Chỉ mở ghi lại khi backend xác nhận đã đạt **điểm chụp cố định** theo tài liệu driver/provider; nếu chưa biết chính xác ngữ nghĩa, cần kiểm chứng trong staging và thiết kế timeout an toàn.
5. Luôn **gỡ trạng thái freeze/maintenance** kể cả khi tạo snapshot thất bại; xác nhận ứng dụng ghi trở lại.
6. Chuyển hoặc sao lưu dữ liệu đến kho độc lập, lưu manifest và checksum/metadata phù hợp, rồi restore thử.

Ví dụ thuật toán điều phối có cơ chế khôi phục khi lỗi:

~~~text
acquire_backup_lock()
try:
    pause_new_writes_for_all_writers()
    wait_for_inflight_operations()
    flush_application_buffers()
    quiesce_filesystem_if_supported()

    request_snapshot()
    wait_for_backend_capture_checkpoint_with_timeout()
finally:
    unfreeze_filesystem_if_frozen()
    resume_writes_for_all_writers()
    release_backup_lock()

wait_until_snapshot_ready_to_use()
export_snapshot_to_independent_backup_repository()
verify_backup_artifact_and_metadata()
schedule_restore_test()
~~~

Đây là **pseudocode**, không phải script thực thi. Các lệnh `pause`, `quiesce` và điều kiện `capture_checkpoint` phụ thuộc giao diện ứng dụng và CSI backend. Không để hệ thống sản xuất đóng băng vô thời hạn chỉ vì controller snapshot chậm hoặc mất kết nối.

### Trường hợp B: database đang ghi

Với database, nên ưu tiên **cơ chế sao lưu do database hỗ trợ** vì engine hiểu transaction, checkpoint và log:

| Hệ thống | Hướng tiếp cận thường dùng | Điều cần xác minh |
| --- | --- | --- |
| PostgreSQL | `pg_basebackup`/công cụ backup chuyên dụng cùng WAL archiving; hoặc `pg_dump` cho yêu cầu backup logic | Base backup và WAL đầy đủ, timeline, điểm khôi phục, roles/extension, tính khả dụng replica |
| MySQL/InnoDB | Công cụ physical hot backup có hỗ trợ phiên bản; hoặc logic dump với `--single-transaction` cho bảng giao dịch | Binlog/PITR, DDL đồng thời, engine bảng, metadata, quyền và điểm nhất quán |
| MongoDB | Công cụ backup hỗ trợ replica set/sharding và oplog | Mốc thời gian, consistency giữa shard, toàn vẹn oplog và version |
| Stateful service khác | Công cụ/operator backup chính thức của hệ thống | Cluster metadata, quorum, checkpoint, thứ tự phục hồi, bộ đệm và replication |

Ví dụ: PostgreSQL có thể tạo một base backup hợp lệ và lưu liên tục các WAL segment để khôi phục về một thời điểm cụ thể (PITR). Chụp raw PVC trong khi PostgreSQL hoạt động mà thiếu WAL phù hợp hoặc hiểu sai cách engine phục hồi sẽ không có mức bảo đảm tương đương. Nếu dùng phương pháp snapshot vật lý, phải tuân theo đúng quy trình backup mode/WAL hoặc cơ chế snapshot nhất quán mà phiên bản PostgreSQL và công cụ backup hỗ trợ.

Với `pg_dump`, consistency ở mức snapshot logic của database không đồng nghĩa backup được toàn bộ cluster PostgreSQL: globals như roles/tablespaces, extension phụ thuộc môi trường, nhiều database, file ngoài database và cấu hình ứng dụng cần được kiểm kê và bảo vệ riêng.

**Quy tắc:** Công cụ backup native phải phù hợp chính xác phiên bản database, topology (primary/replica/shard) và chính sách recovery. Luôn thử khôi phục. Không tự kết luận snapshot CSI đủ bảo vệ database chỉ vì filesystem mount được sau restore.

### Trường hợp C: ứng dụng trải trên nhiều PVC hoặc nhiều dịch vụ

Giả sử hệ thống dùng ba PVC:

- `db-data` chứa database.
- `media-data` chứa file được database tham chiếu.
- `search-index` chứa chỉ mục tìm kiếm.

Ba lệnh tạo VolumeSnapshot độc lập có thể chụp **ba thời điểm khác nhau**. Vì thế không được gọi đó là snapshot nhất quán toàn ứng dụng. Cần chọn một trong các hướng:

1. Dùng công cụ backup native ở mức ứng dụng, xuất checkpoint hoặc manifest trỏ đến cùng một điểm logic, kèm log phục hồi.
2. Đặt write barrier trên các thành phần có quan hệ, rồi tạo backup nhất quán; vẫn phải xác nhận ngữ nghĩa chụp nhiều volume của storage backend.
3. Nếu CSI/backend có **consistency group/group snapshot** được hỗ trợ trên phiên bản đang dùng, xác minh tính năng, giới hạn driver và tài liệu provider trước khi dựa vào khả năng chụp nguyên tử.
4. Nếu dữ liệu phụ có thể xây dựng lại (ví dụ search index), ghi rõ dữ liệu nào bắt buộc sao lưu, dữ liệu nào sẽ tái tạo và chi phí/thời gian tái tạo có nằm trong RTO không.

Với hệ thống phân tán (Kafka, Elasticsearch, Cassandra, hệ quản trị có shard/replication), ứng dụng thường có cơ chế snapshot/backup đặc thù. Một nhóm snapshot volume không tự tạo nhất quán giao dịch hoặc quorum toàn cluster.

## 6. Gắn snapshot với bản backup có thể sống sót sau sự cố

Kubernetes resource và PV snapshot cần được bảo vệ dưới dạng **một bộ dữ liệu khôi phục có phiên bản**, có thể bao gồm:

| Nhóm dữ liệu | Cần lưu và liên kết |
| --- | --- |
| Dữ liệu PV | Snapshot đã được xác thực hoặc bản sao/export của dữ liệu volume |
| Dữ liệu logic | Database dump/base backup, WAL/binlog/oplog, mốc checkpoint |
| Kubernetes resources | Deployment/StatefulSet, Service, ConfigMap, PVC/PV metadata, RBAC, Ingress, CRD/CR, operator config có liên quan |
| Bí mật/cấu hình | Cách phục hồi Secret, khóa mã hóa, credentials, tài liệu kết nối; quản lý qua kho bảo mật thay vì nhúng vào backup metadata |
| Danh tính bản sao | Cluster, namespace, ứng dụng, thời điểm UTC, phiên bản image/chart, StorageClass/CSI, backup job ID |
| Tính toàn vẹn | Checksum khi thích hợp, trạng thái upload, mã hóa, quyền truy cập, kết quả kiểm thử restore |

Đối với các công cụ như **Velero**, các tính năng hỗ trợ CSI snapshot hoặc file-system backup có ngữ nghĩa riêng tùy phiên bản/cấu hình. Phải xác nhận **plugin, snapshot data movement, repository và đích lưu trữ** trước khi tuyên bố snapshot đã được di chuyển ra ngoài backend gốc. Đối với PostgreSQL hoặc database khác, backup repository phải liên kết được base backup với log tương ứng.

### Chính sách lưu trữ và bảo mật

- Giữ ít nhất một bản sao ở **failure domain khác** với cluster/storage nguồn; với dữ liệu quan trọng cân nhắc bản sao bất biến/immutable và tài khoản backup tách quyền.
- Mã hóa trên đường truyền và khi lưu; quản lý khóa giải mã sao cho vẫn có thể khôi phục sau sự cố làm mất cluster chính.
- Áp dụng quyền tối thiểu: quyền chụp snapshot và quyền **xóa backup** nên được phân tách khi mô hình vận hành cho phép.
- Dùng chính sách retention rõ ràng, tránh xóa backup là điểm khôi phục duy nhất. Kiểm tra vòng đời snapshot backend và storage object độc lập.
- Ghi nhật ký backup, lỗi, tỷ lệ thành công, dung lượng, số lượng điểm phục hồi và cảnh báo quá hạn RPO.
- Đảm bảo các object bên ngoài PVC (ví dụ database managed, object storage, message queue) có kế hoạch backup riêng.

Một bucket nhận manifest YAML nhưng không nhận nội dung PVC **không phải** bản backup volume. Tương tự, backup PV nhưng không giữ dữ liệu log, cấu hình Secret, CRD hoặc điều kiện chạy ứng dụng có thể không đủ để phục hồi dịch vụ.

## 7. Phục hồi từ VolumeSnapshot vào PVC mới

Khi thử khôi phục, luôn dùng **PVC mới** và môi trường tách biệt về quyền ghi, traffic và tài khoản kết nối. Không mount bản phục hồi vào cùng một database đang hoạt động vì có thể tạo xung đột dữ liệu.

Ví dụ sau minh họa phục hồi trong cùng namespace `app-staging` đã tạo snapshot `reports-20261129` ở mục 4. Trong luồng CSI VolumeSnapshot thông thường, nguồn snapshot và PVC phục hồi nằm trong **cùng namespace**; không sao chép tên snapshot từ production sang namespace khác rồi kỳ vọng reference xuyên namespace hoạt động. Nếu cần restore sang cluster/namespace khác, phải dùng cơ chế import/export hoặc backup tool hỗ trợ do nhà cung cấp xác nhận.

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: reports-data-restore-check
  namespace: app-staging
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: fast-csi
  resources:
    requests:
      storage: 50Gi
  dataSource:
    name: reports-20261129
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
~~~

Lưu thành `restore-pvc.yaml`, thay `fast-csi` bằng StorageClass tương thích và `50Gi` bằng kích thước **không nhỏ hơn** dung lượng yêu cầu của PVC/snapshot nguồn theo điều kiện của backend:

~~~bash
kubectl apply -f restore-pvc.yaml
kubectl -n app-staging get pvc reports-data-restore-check
kubectl -n app-staging describe pvc reports-data-restore-check
~~~

Sau khi PVC `Bound`, tạo Pod hoặc workload kiểm thử **riêng** để mount PVC mới. Bảo đảm access mode, node affinity/topology, mount options, filesystem, securityContext và version ứng dụng tương thích. Với backend dạng `WaitForFirstConsumer`, PVC có thể ở `Pending` cho đến khi Pod tiêu thụ volume được lập lịch; đây chưa chắc là lỗi backup.

Ví dụ Pod đọc dữ liệu ở môi trường thử nghiệm:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: restore-inspector
  namespace: app-staging
spec:
  restartPolicy: Never
  containers:
    - name: inspector
      image: busybox:1.36
      command: ["sh", "-c", "ls -la /restore && sleep 3600"]
      volumeMounts:
        - name: restored
          mountPath: /restore
          readOnly: true
  volumes:
    - name: restored
      persistentVolumeClaim:
        claimName: reports-data-restore-check
        readOnly: true
~~~

Manifest này chỉ minh họa đọc filesystem, **không chứng minh application consistency**. Với database, kiểm tra bằng công cụ và quy trình của database ở môi trường cách ly; tùy loại backup, có thể cần replay WAL/redo hoặc phương pháp restore native. Giữ trạng thái ghi an toàn trong toàn bộ quá trình kiểm tra. Nếu Pod không thể tạo vì `ReadWriteOnce`, topology, quyền hoặc image policy, cần sửa môi trường kiểm thử và không dùng lỗi đó để kết luận bản snapshot hỏng.

### Kiểm tra sau phục hồi

Một bản backup được xem là **usable** khi kiểm chứng được từ dữ liệu đến nghiệp vụ:

1. PVC mới được cấp phát và mount đúng; filesystem không báo lỗi ở chế độ kiểm tra tương thích.
2. Checksum/manifest đối chiếu được với thời điểm backup khi có tham chiếu và không có file nào bị thiếu ngoài phạm vi cho phép.
3. Database khởi động an toàn theo hướng dẫn restore, hoàn tất WAL/binlog/redo, các bảng/index/schema hợp lệ và query kiểm tra chạy thành công.
4. Các quan hệ dữ liệu ứng dụng đúng: số lượng bản ghi, file đính kèm liên quan, đối chiếu giao dịch/đơn hàng hoặc checkpoint ở mức nghiệp vụ.
5. Workload chạy được ở môi trường phục hồi với Secret, ConfigMap, service account, RBAC, network policy, ingress/DNS phù hợp mà **không kết nối nhầm vào production**.
6. Ghi thời điểm bắt đầu–hoàn tất và thời điểm dữ liệu có thể phục hồi để tính **RPO/RTO thực tế**, không lấy thời gian tạo snapshot làm thời gian restore.

Phải đo **thời gian khôi phục đến trạng thái phục vụ được**, không chỉ thời gian PVC chuyển sang `Bound`.

## 8. Quy trình vận hành từ đầu đến cuối

Một quy trình được phê duyệt nên có các bước, người phụ trách và điều kiện rollback rõ ràng.

~~~mermaid
flowchart TD
    A["Xác định workload, RPO/RTO, nguồn dữ liệu"] --> B["Kiểm tra CSI, backend, quyền, vị trí backup"]
    B --> C["Chọn cơ chế app-consistent / native backup"]
    C --> D["Tạo checkpoint / quiesce có timeout"]
    D --> E["Chụp snapshot hoặc tạo backup nhất quán"]
    E --> F["Bảo đảm unfreeze / resume ghi"]
    F --> G["Xác minh snapshot và log/metadata"]
    G --> H["Export hoặc đồng bộ tới kho độc lập"]
    H --> I["Kiểm tra integrity và retention"]
    I --> J["Phục hồi thử trong môi trường cách ly"]
    J --> K{"Đạt RPO/RTO và kiểm tra nghiệp vụ?"}
    K -->|Có| L["Đánh dấu restore point usable"]
    K -->|Không| M["Điều tra, sửa quy trình và thử lại"]
~~~

Trong Kubernetes, công việc có thể chạy bằng CronJob, backup operator hoặc hệ thống automation ngoài cluster. Lựa chọn phụ thuộc thời gian chạy, quyền CSI, khả năng tự phục hồi, cơ chế khóa chống backup trùng lịch, giám sát và mức chịu lỗi. CronJob chỉ chứng minh một lịch chạy được kích hoạt; cần kiểm tra **kết quả backup + export + restore**. Với StatefulSet/Deployment, không tùy tiện scale replica về 0 để tạo backup nếu làm vi phạm availability hoặc phá vỡ đồng bộ cluster.

### Những phép đo nên có

| Chỉ số | Diễn giải |
| --- | --- |
| `last_successful_recovery_point` | Thời điểm dữ liệu mới nhất đã được bảo vệ và kiểm chứng ở mức chính sách |
| `backup_lag` | Khoảng cách từ hiện tại tới recovery point usable gần nhất |
| `backup_duration` | Thời gian tạo và xuất dữ liệu backup; phân biệt thời gian khóa ghi |
| `restore_duration` | Thời gian restore và đưa ứng dụng phục vụ thử được |
| `restore_test_success` | Kết quả kiểm tra filesystem, database và nghiệp vụ |
| `repository_integrity` | Tình trạng hash/checksum, object, bản sao bất biến và log liên quan |

Cảnh báo không chỉ vì job lỗi; cần cảnh báo khi **không có recovery point đủ mới** so với RPO, khi repository không truy cập được hoặc khi kiểm thử restore thất bại.

## 9. Các lỗi thường gặp khi phối hợp volume và ứng dụng

| Hiện tượng | Nguyên nhân khả dĩ | Hướng điều tra |
| --- | --- | --- |
| Không tạo được VolumeSnapshot | Snapshot CRD/controller thiếu, RBAC, CSI driver không hỗ trợ, VolumeSnapshotClass sai | Kiểm tra resource, sự kiện, driver và quyền truy cập |
| `readyToUse` không chuyển thành `true` | CSI/backend chưa hoàn tất, quota, storage lỗi, snapshot content bind sai | Kiểm tra `describe`, events và log controller theo quyền được cấp |
| Snapshot thành công nhưng database không phục hồi | Thiếu WAL/binlog, không có backup mode đúng, dữ liệu/log ở nhiều volume lệch điểm | Dùng backup native, đối chiếu mốc checkpoint và phục hồi staging |
| PVC restore mãi `Pending` | StorageClass không hỗ trợ dataSource, thiếu dung lượng/quota, topology hoặc `WaitForFirstConsumer` | Xem `describe pvc`, scheduling và storage backend |
| File có nhưng nghiệp vụ sai | File/PVC và database chụp khác thời điểm, cache chưa flush, transaction dở | Bổ sung write barrier, application checkpoint hoặc group consistency |
| Backup tồn tại nhưng mất cùng cluster | Snapshot chỉ nằm ở storage backend nguồn, không export sang kho độc lập | Xác định failure domain, backup data movement và quyền tách biệt |
| Restore được volume nhưng service không chạy | Thiếu Secret/CRD/operator, cấu hình endpoint, image/version, RBAC | Bổ sung bản kê phụ thuộc và kiểm thử application restore đầy đủ |
| Job backup treo làm gián đoạn ghi | Quiesce không có timeout/finally, lỗi webhook/CSI | Thiết kế resume trong nhánh cleanup, cảnh báo và runbook can thiệp |
| Có backup nhưng không đạt RPO | Lịch backup thưa, log archiving gián đoạn, backup gần nhất chưa usable | Theo dõi recovery point mới nhất và kiểm thử PITR |

### Khi nào phải dừng và điều tra?

- Không biết snapshot có tạo được **điểm thời gian nhất quán** theo backend hay không, trong khi ứng dụng đang ghi nhiều volume.
- Không có phương án giải phóng trạng thái quiesce/freeze khi xảy ra lỗi.
- Khả năng restore phụ thuộc Secret, khóa mã hóa hoặc log chưa được sao lưu.
- Bản backup mới chỉ nằm cùng storage failure domain và chưa có bản sao độc lập theo mục tiêu bảo vệ.
- Không khởi động được ứng dụng sau restore thử, hoặc dữ liệu nghiệp vụ không khớp checkpoint.
- Bản backup gần nhất vượt RPO hay thời gian restore thử vượt RTO.

Ghi tình trạng **chưa đạt**, mở yêu cầu khắc phục và kiểm thử lại; không đánh dấu thành công dựa trên việc lệnh tạo snapshot trả về `created`.

## 10. Bài thực hành: bảo vệ ứng dụng có PVC

Giả sử một ứng dụng báo cáo thử nghiệm trong `app-staging` có PVC `reports-data` và cần sao lưu định kỳ. Nhiệm vụ là chứng minh có thể tạo một **recovery point có ý nghĩa**, chứ không chỉ tạo `VolumeSnapshot`.

### Các bước thực hiện

1. **Khảo sát:** kiểm tra context, namespace, StorageClass, CSI driver, VolumeSnapshotClass, quyền RBAC, loại dữ liệu và cách ứng dụng ghi ra volume. Xác nhận môi trường chỉ là staging hoặc bản sao đã được cho phép sử dụng.
2. **Đặt tiêu chí:** chọn RPO/RTO giả định, phạm vi file và cấu hình cần giữ, mức nhất quán và vị trí backup độc lập.
3. **Tạo điểm nhất quán:** ứng dụng cần hỗ trợ tạm dừng ghi/flush hoặc dùng công cụ backup native. Ghi thời điểm checkpoint và cơ chế tự resume khi lỗi.
4. **Chụp snapshot:** áp dụng manifest `VolumeSnapshot` ở mục 4, kiểm tra `readyToUse` và metadata backend; ghi rõ đây là kết quả lớp storage.
5. **Bảo vệ độc lập:** dùng công cụ/export do provider hỗ trợ để lưu dữ liệu cùng manifest/checkpoint vào repository khác failure domain; kiểm tra dữ liệu thực sự đã chuyển và có quyền phục hồi.
6. **Khôi phục:** tạo PVC mới ở mục 7; mount vào Pod test hoặc restore database bằng công cụ native trong môi trường cách ly.
7. **Xác thực:** đối chiếu file/record/checkpoint, thực hiện thao tác đọc nghiệp vụ, ghi thời gian restore và kết luận so với RPO/RTO.
8. **Lập báo cáo:** nêu backup ID, ảnh chụp bằng chứng, điểm nhất quán, repo đích, log/dữ liệu cần thiết, kết quả restore, lỗi và cách xử lý.

### Mẫu biên bản kiểm thử

| Thuộc tính | Giá trị cần điền |
| --- | --- |
| Cluster / namespace / workload | Tên thực tế và owner |
| PVC và CSI driver | Tên PVC, StorageClass, driver, dung lượng |
| Mức nhất quán | Crash / filesystem / application; cách tạo checkpoint |
| Backup ID, thời gian UTC | Snapshot ID, job ID, application checkpoint |
| Nguồn và vị trí bản sao độc lập | CSI backend, repository, vùng lưu, retention |
| Log và metadata bắt buộc | WAL/binlog, manifest, Secret/khóa giải mã có phương án phục hồi |
| RPO/RTO mục tiêu | Ngưỡng được thống nhất |
| Restore thực tế | Thời điểm dữ liệu phục hồi, tổng thời gian, lỗi |
| Kiểm tra nghiệp vụ | Truy vấn, số lượng record, liên kết file, hash, kết quả smoke test |
| Kết luận | **PASS** khi phục hồi đạt tiêu chí; **FAIL/CHƯA RÕ** nếu thiếu bằng chứng |

Một bài thực hành được xem là hoàn tất khi **file/PVC hoặc database được phục hồi và kiểm tra bằng thao tác nghiệp vụ thật**. Nếu chỉ tạo xong resource VolumeSnapshot, bài thực hành mới hoàn thành phần tạo snapshot tầng lưu trữ.

## 11. Câu hỏi tự đánh giá

1. Một `VolumeSnapshot` có `readyToUse=true` chứng minh được điều gì, và **không** chứng minh được điều gì?
2. Khi nào có thể dùng snapshot crash-consistent, và khi nào bắt buộc dùng backup application-consistent?
3. Vì sao chụp hai PVC bằng hai lệnh riêng biệt có thể làm hỏng tính nhất quán của ứng dụng, dù từng volume đều phục hồi được?
4. Với PostgreSQL cần phục hồi về một thời điểm cụ thể, tại sao chỉ có một bản snapshot vật lý thường chưa đủ?
5. Điều gì xảy ra nếu quiesce/freeze thành công nhưng lệnh snapshot bị lỗi mạng? Quy trình phải xử lý nhánh lỗi như thế nào?
6. Làm sao phân biệt **snapshot cùng backend** với **bản backup độc lập** đủ sức chịu sự cố mất cluster?
7. Tại sao PVC đã `Bound` và filesystem đọc được vẫn chưa kết luận RTO và tính nhất quán nghiệp vụ đã đạt?

## 12. Tài liệu tham chiếu

- [Kubernetes – Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/): mô hình VolumeSnapshot, VolumeSnapshotClass, VolumeSnapshotContent.
- [Kubernetes – Persistent Volume Claim Data Source](https://kubernetes.io/docs/concepts/storage/persistent-volumes/#volume-snapshot-and-restore-volume-from-snapshot-support): dùng snapshot để cấp phát PVC mới.
- [Kubernetes CSI Documentation](https://kubernetes-csi.github.io/docs/): kiến trúc và yêu cầu hỗ trợ CSI.
- [PostgreSQL – Continuous Archiving and Point-in-Time Recovery](https://www.postgresql.org/docs/current/continuous-archiving.html): backup vật lý, WAL và PITR.
- Tài liệu phiên bản cụ thể của **CSI driver, cloud provider, backup operator và hệ quản trị database** đang dùng là nguồn quyết định để triển khai. Phiên bản tính năng, semantics snapshot, hạn mức và cách export có thể khác nhau theo môi trường.

**Kết luận học tập:** **Snapshot là một cơ chế chụp dữ liệu của storage; backup đáng tin cậy là khả năng phục hồi trạng thái ứng dụng theo RPO/RTO đã định.** Để đạt điều đó, cần phối hợp dữ liệu volume với transaction/log, lưu recovery point độc lập, có thủ tục xử lý lỗi và chứng minh bằng phép thử khôi phục.

