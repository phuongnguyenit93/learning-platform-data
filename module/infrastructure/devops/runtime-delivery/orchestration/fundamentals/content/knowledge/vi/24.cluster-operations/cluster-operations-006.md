# Sao lưu trạng thái điều khiển và phân biệt với sao lưu dữ liệu ứng dụng

Một cluster Kubernetes có thể mất khả năng điều khiển dù các máy chủ ứng dụng và volume dữ liệu vẫn còn nguyên. Ngược lại, control plane có thể hoạt động bình thường nhưng database, file hoặc object mà ứng dụng sử dụng đã bị xóa hay hỏng. Hai tình huống này cần hai kế hoạch khôi phục khác nhau.

Sao lưu trạng thái điều khiển tập trung vào dữ liệu và cấu hình giúp Kubernetes biết cluster có những resource nào, workload mong muốn ra sao, danh tính và quyền nào đang tồn tại. Trong cluster tự quản lý, etcd snapshot là một thành phần quan trọng của loại backup này. Sao lưu dữ liệu ứng dụng tập trung vào nội dung nghiệp vụ thực tế như database, file trên PersistentVolume, object storage, message và dữ liệu ở hệ thống bên ngoài.

Một etcd snapshot không chứa nội dung của volume hoặc database bên ngoài. Tương tự, một bản backup database không thể khôi phục Deployment, RBAC, CRD, Service hay trạng thái điều khiển của cluster. Kế hoạch disaster recovery cần xác định cả hai phạm vi, lưu trữ chúng an toàn và kiểm thử việc khôi phục theo đúng thứ tự.

Trong module **DevOps Orchestration Fundamentals**, người học tìm hiểu cách Kubernetes điều phối workload qua trạng thái mong muốn, scheduling, discovery, lưu trữ và vòng đời tài nguyên. Bài học này tập trung vào sao lưu trạng thái điều khiển và phân biệt với sao lưu dữ liệu ứng dụng, từ đó xây dựng kế hoạch backup/restore có RPO, RTO và bằng chứng khôi phục rõ ràng.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích etcd lưu trữ loại trạng thái nào của Kubernetes.
- Phân biệt etcd snapshot, backup resource Kubernetes và backup dữ liệu ứng dụng.
- Nhận diện các cấu hình, certificate và encryption key cần bảo vệ cùng control plane.
- Lập kế hoạch sao lưu PVC, database, object storage và dữ liệu bên ngoài cluster.
- Chọn phương án backup phù hợp với consistency, RPO, RTO và failure domain.
- Mô tả trình tự khôi phục control plane, resource, storage và workload.
- Kiểm tra tính toàn vẹn của backup và thực hiện restore drill.

## 1. Hai loại trạng thái cần bảo vệ

Một hệ thống chạy trên Kubernetes có ít nhất hai nhóm dữ liệu cần khôi phục:

1. **Trạng thái điều khiển (control-plane state):** mô tả cluster và trạng thái mong muốn của workload. Kubernetes dùng dữ liệu này để quyết định cần tạo, cập nhật, đặt lịch hoặc xóa resource nào.
2. **Dữ liệu ứng dụng (application data):** dữ liệu mà ứng dụng đọc/ghi để thực hiện nghiệp vụ. Nó thường nằm trong database, volume, object storage, message broker hoặc dịch vụ bên ngoài.

Ví dụ một dịch vụ thương mại điện tử:

- Deployment, Service, Ingress/Gateway, ConfigMap, Secret, ServiceAccount, Role và PVC là các resource Kubernetes.
- etcd lưu các object API tương ứng trong cluster tự quản lý.
- Database chứa khách hàng, đơn hàng và thanh toán.
- PersistentVolume có thể trỏ đến một disk hoặc volume do cloud/storage backend quản lý.
- Object storage chứa ảnh sản phẩm và tài liệu.
- Registry chứa image của ứng dụng.

Nếu khôi phục etcd nhưng database đã mất dữ liệu, cluster có thể tạo lại Pod nhưng ứng dụng vẫn thiếu đơn hàng. Nếu khôi phục database nhưng mất control-plane state, dữ liệu nghiệp vụ còn đó nhưng cần tái tạo cluster resource, credential và đường truy cập.

### So sánh phạm vi backup

| Phạm vi | Nội dung được bảo vệ | Không tự động bảo vệ |
|---|---|---|
| etcd snapshot | Object Kubernetes và trạng thái được lưu trong etcd | Nội dung PVC, database ngoài cluster, object storage, image registry |
| Backup resource qua Kubernetes API | Manifest/resource được chọn, có thể gồm namespaced và cluster-scoped resources | Dữ liệu bên trong volume hoặc hệ thống ngoài |
| Control-plane configuration | Manifest control plane, cấu hình etcd, PKI, encryption configuration và thông tin bootstrap cần thiết | Dữ liệu nghiệp vụ của ứng dụng |
| Volume/storage backup | Nội dung volume hoặc snapshot ở storage backend | Deployment, Service, RBAC và trạng thái điều khiển |
| Database-native backup | Dữ liệu database, transaction log/WAL hoặc bản dump theo công cụ | Resource Kubernetes và volume khác |
| Object storage backup | Object, version hoặc replication theo chính sách bucket | Cluster resource và database độc lập |
| Image/artifact backup | Container image, package, SBOM và provenance | Runtime state hoặc dữ liệu ứng dụng |

Không nên coi một loại backup là bản thay thế cho các loại còn lại. Kế hoạch cần lập danh sách tài sản, chủ sở hữu, nguồn dữ liệu và phương án restore riêng.

## 2. etcd lưu gì trong Kubernetes?

Trong nhiều cluster tự quản lý, etcd là datastore phân tán giữ trạng thái của Kubernetes API. API server đọc và ghi object vào etcd; các controller theo dõi trạng thái qua API rồi điều chỉnh workload.

etcd có thể chứa:

- Namespace, Pod, Deployment, ReplicaSet, StatefulSet, DaemonSet, Job và CronJob.
- Service, EndpointSlice, Ingress/Gateway API resource và NetworkPolicy.
- ConfigMap, Secret, ServiceAccount, Role, RoleBinding và các resource RBAC khác.
- PersistentVolumeClaim, PersistentVolume, StorageClass và VolumeSnapshot resource metadata.
- CustomResourceDefinition và các Custom Resource đã được lưu trong API.
- Node object, Lease, Event và nhiều resource API khác.
- Desired state, metadata, labels, annotations và trạng thái được API server lưu.

Nội dung cụ thể phụ thuộc các API/resource được cài đặt và phiên bản cluster. etcd snapshot phản ánh trạng thái datastore tại thời điểm snapshot, không phải bản sao mọi thành phần đang chạy trong cluster.

### Những gì etcd không chứa

etcd không phải nơi lưu:

- File thực tế bên trong PersistentVolume.
- Block data hoặc object data ở storage backend.
- Database bên ngoài cluster như managed SQL/NoSQL service.
- Message payload nằm trong broker độc lập.
- Object trong S3-compatible/object storage.
- Container image trong registry.
- File trên node hoặc hostPath, trừ khi nội dung đó được lưu như một object API (bản thân file không nằm trong etcd).
- Runtime memory, process state hoặc cache đang nằm trong Pod.

PV object có thể chứa thông tin nhận diện volume hoặc tham chiếu đến storage backend. Khôi phục object đó không đồng nghĩa backend đã khôi phục nội dung volume.

### Secret và encryption at rest

Secret là Kubernetes API object và được lưu trong etcd. Base64 trong YAML chỉ là encoding, không phải mã hóa. Nếu API server được cấu hình encryption at rest, dữ liệu resource được mã hóa trước khi ghi vào datastore theo encryption provider đã cấu hình.

Khi backup etcd, cần biết Secret có được mã hóa ở tầng API hay không. Nếu đã mã hóa, phải bảo vệ encryption configuration và key/KMS dependency để có thể giải mã sau restore. Nếu mất key hoặc không còn truy cập KMS, snapshot có thể tồn tại nhưng Secret bên trong không đọc được.

Encryption at rest không thay thế RBAC. Người có quyền đọc Secret qua Kubernetes API vẫn có thể lấy nội dung đã được API server giải mã.

## 3. Sao lưu trạng thái điều khiển bằng etcd snapshot

Với cluster tự quản lý, etcd snapshot là cách phổ biến để lưu một điểm khôi phục của datastore. Nên dùng cơ chế snapshot được etcd hỗ trợ thay vì sao chép trực tiếp data directory khi etcd đang hoạt động.

Ví dụ lệnh snapshot với etcd v3 và TLS trong một cấu hình kubeadm phổ biến:

~~~bash
export ETCDCTL_API=3

etcdctl \
  --endpoints=https://127.0.0.1:2379 \
  --cacert=/etc/kubernetes/pki/etcd/ca.crt \
  --cert=/etc/kubernetes/pki/apiserver-etcd-client.crt \
  --key=/etc/kubernetes/pki/apiserver-etcd-client.key \
  snapshot save /secure-backup/etcd-20261202.db
~~~

Đường dẫn certificate, endpoint và quyền truy cập thay đổi theo cách triển khai. Cluster dùng external etcd hoặc managed Kubernetes có quy trình riêng; không sao chép nguyên ví dụ này mà chưa xác nhận cấu hình thực tế.

Sau khi tạo snapshot:

~~~bash
etcdutl snapshot status /secure-backup/etcd-20261202.db -w table
~~~

etcdutl và cú pháp restore/status phụ thuộc phiên bản etcd. Cần dùng công cụ tương thích với phiên bản cluster và theo hướng dẫn của bản phát hành đang vận hành. Kiểm tra snapshot thành công mới chỉ xác nhận file có thể được đọc và metadata của snapshot hợp lệ; vẫn cần thử restore trong môi trường cô lập.

### Những nguyên tắc khi chụp snapshot

- Dùng etcd snapshot API/CLI được hỗ trợ; không copy nóng data directory như một file thông thường.
- Ghi lại thời điểm UTC, cluster identity, phiên bản Kubernetes và etcd.
- Xác nhận snapshot có kích thước hợp lý, status/checksum hợp lệ và không bị truncate.
- Mã hóa file backup trước khi chuyển đến nơi lưu trữ.
- Đẩy snapshot ra ngoài cluster và failure domain của cluster.
- Giới hạn ai có thể tạo, đọc, xóa hoặc restore snapshot.
- Giữ encryption key và credential cần thiết trong kho an toàn, có quy trình khôi phục độc lập.
- Theo dõi dung lượng, tuổi snapshot, thời gian tạo và kết quả backup.

Snapshot có thể chứa toàn bộ trạng thái API nhạy cảm, bao gồm Secret và RBAC. Cần bảo vệ nó tương đương hoặc nghiêm ngặt hơn dữ liệu cấu hình nhạy cảm.

### Không chỉ backup etcd

Với control plane tự quản lý, cần bảo vệ thêm các cấu hình nằm ngoài etcd:

- Static Pod manifest hoặc cấu hình triển khai API server, scheduler, controller manager và etcd.
- Cấu hình etcd: member name, peer/client URLs, data directory và TLS.
- PKI/certificate authority, certificate và private key cần cho control plane.
- Kubeadm configuration hoặc công cụ bootstrap/IaC tương ứng.
- API server encryption configuration và key/KMS provider dependency.
- Service account signing key và verifier/public key nếu kiến trúc cần.
- Kubeconfig quản trị và cấu hình truy cập cần thiết, được lưu với quyền hạn chặt chẽ.
- Cấu hình network, load balancer, DNS, firewall, storage và node provisioning.

Không phải mọi file trong /etc/kubernetes đều cần được sao chép nguyên trạng sang cluster mới. Cần xác định file nào là nguồn cấu hình, file nào được sinh tự động và file nào chứa private key. Private key, kubeconfig admin và encryption key phải được mã hóa, giới hạn người truy cập và có audit.

### Managed Kubernetes

Với dịch vụ Kubernetes managed, nhà cung cấp thường vận hành control plane và etcd. Người dùng có thể không truy cập trực tiếp etcd snapshot hoặc control-plane filesystem.

Trong trường hợp này:

- Xác minh nhà cung cấp có backup control plane hay không, tần suất, retention, RPO/RTO và quy trình restore.
- Xác minh backup có bao gồm resource metadata, Secret, CRD và cluster-scoped resource nào.
- Dùng công cụ backup Kubernetes resource nếu cần bản sao độc lập hoặc portability.
- Bảo vệ cấu hình IaC, GitOps repository, identity, KMS và các dependency do tổ chức quản lý.
- Tiếp tục backup dữ liệu ứng dụng độc lập; managed control plane không đồng nghĩa nhà cung cấp backup database/PVC thay cho người dùng.

Không nên giả định mọi managed service có cùng chính sách. Trách nhiệm thực tế cần dựa trên tài liệu dịch vụ, hợp đồng và cấu hình đã bật.

## 4. Backup resource qua Kubernetes API khác gì etcd snapshot?

Resource-level backup đọc các object qua Kubernetes API rồi lưu manifest/metadata được chọn. Công cụ như Velero và các giải pháp tương tự có thể hỗ trợ backup namespaced resources, cluster-scoped resources và phối hợp volume snapshot theo cấu hình plugin.

Ưu điểm của resource-level backup:

- Có thể chọn namespace, label, resource type hoặc phạm vi cần backup.
- Dễ chuyển một ứng dụng hoặc nhóm resource sang cluster khác.
- Có thể loại bỏ hoặc biến đổi một số metadata khi restore.
- Có thể phối hợp với volume snapshot nếu driver và plugin hỗ trợ.

Giới hạn:

- Không nhất thiết bảo toàn toàn bộ trạng thái nội bộ của etcd.
- Có thể bỏ sót resource cluster-scoped hoặc custom resource nếu cấu hình include/exclude chưa đúng.
- Restore có thể phụ thuộc CRD, controller, admission webhook và API version.
- Không tự backup dữ liệu bên trong volume nếu chưa cấu hình snapshot/data mover.
- Các resource động như Pod/EndpointSlice hoặc status có thể được tái tạo thay vì restore nguyên trạng.

Lệnh kubectl get all -A không phải backup đầy đủ. Nhóm resource all không bao gồm mọi loại resource Kubernetes, chẳng hạn Secret, ConfigMap, PVC, RBAC hoặc CRD. Nếu xuất manifest thủ công, cần inventory API resource và kiểm tra cả namespaced lẫn cluster-scoped object.

### Khi nào chọn từng cách?

| Mục tiêu | Cách phù hợp |
|---|---|
| Khôi phục trạng thái datastore của cluster tự quản lý sau sự cố control plane | etcd snapshot cùng control-plane configuration |
| Di chuyển một ứng dụng/namespace sang cluster khác | Resource-level backup, IaC/GitOps và backup dữ liệu |
| Phục hồi riêng một PVC hoặc database | Volume snapshot hoặc database-native backup |
| Tái tạo cluster từ cấu hình mong muốn đã version hóa | IaC/GitOps, policy và resource manifests; không nhất thiết cần snapshot etcd cũ |
| Khôi phục toàn bộ hệ thống sau mất region/account | Control-plane/resource backup, application data backup và dependency ở failure domain khác |

Hai phương pháp có thể bổ sung cho nhau. etcd snapshot thường phục vụ phục hồi cluster tại một điểm; resource-level backup và IaC/GitOps giúp tái tạo workload hoặc di chuyển sang cluster khác.

## 5. Sao lưu dữ liệu ứng dụng

Dữ liệu ứng dụng cần được phân loại theo nơi lưu, cách ghi và yêu cầu nhất quán. Một PVC có thể chứa file, database hoặc chỉ cache; mỗi loại cần phương án backup khác nhau.

### PersistentVolume và storage backend

PVC là yêu cầu lưu trữ từ workload; PV đại diện tài nguyên lưu trữ được Kubernetes quản lý. Nội dung thực tế thường nằm trên disk cloud, SAN, NAS, distributed storage hoặc backend của CSI driver.

Các phương án:

- CSI VolumeSnapshot nếu driver và storage backend hỗ trợ.
- Snapshot ở cấp cloud disk/storage array.
- Backup bằng agent hoặc data mover sao chép file sang nơi lưu trữ độc lập.
- Replication đến vùng hoặc account khác nếu yêu cầu DR cần.

VolumeSnapshot object và VolumeSnapshotContent là metadata điều phối. Cần xác minh snapshot data thực sự tồn tại ở backend, được bảo vệ và có thể restore. Không phải mọi StorageClass hoặc CSI driver đều hỗ trợ snapshot.

### Database

Với database, ưu tiên công cụ backup được database hỗ trợ:

- Logical dump cho khả năng phục hồi/di chuyển ở mức schema và dữ liệu.
- Physical/base backup cho phục hồi toàn bộ data files.
- Transaction log, WAL hoặc binlog để point-in-time recovery (PITR).
- Replica hoặc backup copy ở vùng khác cho disaster recovery.

Crash-consistent volume snapshot có thể không đủ để bảo đảm database nhất quán về mặt ứng dụng. Cần dùng database backup API, checkpoint, freeze/quiesce hoặc cơ chế phối hợp snapshot phù hợp với engine.

### Object storage, message và hệ thống ngoài cluster

- Object storage: bật versioning, retention/immutability, replication hoặc backup theo bucket và key policy.
- Message broker: xác định message retention, replication, consumer offset và khả năng replay; không phải mọi queue đều cần snapshot như database.
- External database/API: kiểm tra backup, PITR, export và SLA của nhà cung cấp.
- Registry: bảo vệ image, digest, chart/package, SBOM và provenance để có thể tái triển khai đúng artifact.
- Secret manager/KMS: bảo vệ key, version, policy và quyền truy cập; không để backup chỉ phụ thuộc một credential đã mất.

### Dữ liệu trên node và hostPath

hostPath và local PersistentVolume có thể lưu dữ liệu trực tiếp trên node. Chúng không tự được backup bởi etcd snapshot. Nếu workload sử dụng các loại storage này, phải ghi nhận node placement, đường dẫn, volume mapping và cách khôi phục dữ liệu. Với node ephemeral, việc thay node có thể làm mất dữ liệu cục bộ nếu không có backup riêng.

## 6. Nhất quán giữa control-plane backup và application backup

Một snapshot etcd lúc 02:00 và database backup lúc 02:20 không nhất thiết mô tả cùng một trạng thái nghiệp vụ. Nếu manifest ở etcd yêu cầu schema phiên bản mới nhưng database được khôi phục về thời điểm trước migration, ứng dụng có thể không khởi động hoặc đọc sai dữ liệu.

Các khái niệm cần phân biệt:

- **Crash-consistent:** snapshot phản ánh trạng thái sau khi hệ thống được dừng đột ngột tại một thời điểm; dữ liệu có thể cần database recovery.
- **Application-consistent:** backup phối hợp với ứng dụng/database để đảm bảo dữ liệu ở trạng thái nhất quán theo giao dịch hoặc checkpoint.
- **Point-in-time recovery:** khôi phục database về thời điểm cụ thể bằng base backup và transaction log.
- **Cross-system consistency:** nhiều hệ thống được backup tại các điểm tương thích với nhau hoặc có quy trình replay/reconciliation.

Với ứng dụng phân tán, có thể cần:

1. Ghi lại release version, image digest, schema version và cấu hình tại thời điểm backup.
2. Dừng hoặc pause job ghi dữ liệu nếu nghiệp vụ yêu cầu cửa sổ nhất quán.
3. Tạo database backup/snapshot theo cơ chế native.
4. Tạo volume snapshot cho dữ liệu cần thiết và xác nhận backend đã hoàn tất.
5. Ghi lại watermark, transaction position, log sequence hoặc thời điểm backup.
6. Tạo etcd snapshot/resource backup và lưu cùng manifest metadata của đợt backup.
7. Chạy kiểm tra tính nhất quán hoặc reconciliation sau restore.

Không phải ứng dụng nào cũng cần dừng ghi khi backup. Database có thể hỗ trợ online backup nhất quán; điều quan trọng là hiểu semantics của công cụ và kiểm tra được kết quả.

## 7. RPO, RTO và retention

Backup chỉ có ý nghĩa khi đáp ứng mục tiêu khôi phục.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, thường biểu thị bằng thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để đưa dịch vụ trở lại mức phục vụ đã định.
- **Retention:** khoảng thời gian giữ bản backup.
- **Restore point:** điểm thời gian cụ thể có thể chọn để khôi phục.

Ví dụ:

| Thành phần | RPO minh họa | RTO minh họa | Phương án |
|---|---:|---:|---|
| etcd/control-plane state | 15 phút | 2 giờ | Snapshot định kỳ, off-cluster, restore drill |
| Database giao dịch | 5 phút | 1 giờ | Base backup + WAL/binlog archive, PITR |
| PVC file upload | 1 giờ | 4 giờ | CSI snapshot/backup data mover |
| Object storage | 15 phút | 2 giờ | Versioning và replication/backup |
| Image và manifest | Theo mỗi release | 30 phút | Registry retention, digest, GitOps/IaC |

Các con số chỉ minh họa. RPO/RTO thực tế phải do owner dịch vụ, business và platform team thống nhất dựa trên mức độ quan trọng và chi phí.

Retention nên có nhiều mốc: backup ngắn hạn để phục hồi lỗi gần đây, backup dài hạn theo yêu cầu audit/compliance và bản sao off-site/off-account để chống sự cố diện rộng. Không giữ mọi bản backup vô thời hạn nếu chi phí và chính sách dữ liệu không cho phép.

## 8. Lưu trữ backup an toàn

Backup có thể chứa dữ liệu nhạy cảm và quyền kiểm soát hệ thống. Kẻ tấn công thường tìm cách xóa hoặc mã hóa cả backup sau khi xâm nhập production.

Nguyên tắc:

- Lưu bản sao ngoài cluster và ngoài failure domain chính.
- Dùng encryption in transit và at rest.
- Dùng immutable/WORM retention hoặc object lock khi phù hợp.
- Tách identity/credential backup khỏi quyền quản trị production.
- Áp dụng least privilege cho create, read, delete và restore.
- Bật versioning và audit log cho kho backup.
- Giữ encryption key, KMS recovery procedure và credential break-glass độc lập.
- Kiểm tra khả năng truy cập backup khi production identity provider hoặc network chính gặp sự cố.
- Kiểm soát dữ liệu cá nhân và yêu cầu xóa dữ liệu theo retention policy.

Mô hình 3-2-1 là một nguyên tắc tham khảo: có nhiều bản sao, dùng hơn một loại phương tiện/hệ thống lưu trữ và có ít nhất một bản sao ngoài site/failure domain chính. Với môi trường quan trọng, cần thêm bản sao immutable và diễn tập restore.

## 9. Trình tự khôi phục control plane và ứng dụng

Trình tự cụ thể phụ thuộc cluster tự quản lý hay managed, stacked hay external etcd, storage driver và cách triển khai ứng dụng. Quy trình dưới đây là khung lập kế hoạch, không phải lệnh restore dùng chung cho mọi cluster.

### Giai đoạn 1: xác định sự cố và điểm khôi phục

1. Xác định phạm vi: control plane, một namespace, node, storage backend, database hay toàn region.
2. Ngăn thao tác ghi hoặc controller cũ gây split-brain nếu đang chuyển sang cluster phục hồi.
3. Chọn etcd snapshot/resource backup và application data backup có thời điểm tương thích.
4. Xác nhận encryption key, certificate, credential, image và cấu hình cần thiết còn truy cập được.
5. Ghi lại RPO/RTO mục tiêu và người phê duyệt restore.

### Giai đoạn 2: khôi phục control plane

Với cluster tự quản lý:

1. Chuẩn bị node/control-plane host và phiên bản Kubernetes/etcd tương thích.
2. Khôi phục cấu hình triển khai, network, certificate, encryption configuration và KMS access.
3. Restore etcd snapshot theo hướng dẫn đúng phiên bản và topology.
4. Với etcd nhiều member, thực hiện quy trình restore cho toàn bộ cluster etcd theo tài liệu etcd; không ghép một member được restore vào cluster cũ đang hoạt động tùy tiện.
5. Khởi động API server và kiểm tra /readyz, etcd health, scheduler và controller manager.
6. Kiểm tra Node, Namespace, RBAC, CRD và resource quan trọng.

Restore etcd có thể yêu cầu tạo data directory mới, cấu hình member/cluster identity và cập nhật endpoint hoặc static Pod manifest. Các bước này khác nhau giữa stacked etcd, external etcd và bản phân phối Kubernetes. Không chạy lệnh restore lên data directory đang được cluster hoạt động sử dụng.

Với managed Kubernetes, dùng quy trình restore/recreate do nhà cung cấp hỗ trợ. Nếu nhà cung cấp không cung cấp etcd restore cho khách hàng, dùng IaC/GitOps và resource-level backup để tái tạo cluster theo thiết kế.

### Giai đoạn 3: khôi phục resource và storage

Nếu khôi phục từ etcd snapshot, nhiều Kubernetes resource đã có trong trạng thái datastore được restore. Cần xác minh các resource đó tham chiếu đúng hạ tầng, node, storage backend và endpoint hiện tại.

Nếu tái tạo cluster bằng resource-level backup:

1. Tạo namespace, CRD và các thành phần nền tảng cần trước.
2. Cài controller/operator, CSI, CNI, ingress/gateway và admission dependency theo thứ tự.
3. Tạo StorageClass và khôi phục PV/PVC hoặc VolumeSnapshot resource theo yêu cầu của driver.
4. Xác nhận volume snapshot/backend data đã restore và volume có thể attach/mount.
5. Khôi phục ConfigMap, Secret, RBAC, ServiceAccount và workload resource.

Custom Resource thường chỉ restore được sau khi CRD và controller tương ứng sẵn sàng. Không nên khởi động toàn bộ workload trước khi dependency của chúng đã có.

### Giai đoạn 4: khôi phục dữ liệu ứng dụng

1. Restore database từ base/physical/logical backup và replay WAL/binlog nếu cần PITR.
2. Restore PVC/file/object storage từ snapshot hoặc backup data mover.
3. Xác nhận encryption key, ownership, permission, volume topology và consistency.
4. Khôi phục queue hoặc replay message theo chính sách chống xử lý trùng.
5. Kiểm tra schema version và khả năng tương thích với image/config sẽ chạy.

### Giai đoạn 5: đưa dịch vụ trở lại

1. Khởi động workload theo dependency order.
2. Kiểm tra Pod readiness, Service endpoints, DNS, ingress/gateway và egress.
3. Chạy smoke test và synthetic transaction.
4. So sánh số liệu nghiệp vụ, row count, checksum, watermark hoặc transaction position.
5. Mở traffic theo từng bước nếu có thể.
6. Theo dõi SLI/SLO, error rate, latency, queue lag và log bất thường.
7. Chỉ xóa hoặc cô lập môi trường cũ sau khi xác nhận không còn writer và đường rollback đã được quyết định.

## 10. Ví dụ kế hoạch backup cho một ứng dụng Stateful

Giả sử ứng dụng Orders gồm:

- Deployment/API và worker chạy trên Kubernetes.
- PostgreSQL chạy trong StatefulSet với PVC.
- File hóa đơn nằm trên object storage.
- Secret database được lưu trong Kubernetes Secret và có bản sao trong secret manager.

Kế hoạch backup cần tách:

| Thành phần | Backup | Kiểm tra restore |
|---|---|---|
| etcd | Snapshot định kỳ hoặc provider-managed control-plane backup | Restore cluster test, API /readyz và resource inventory |
| Kubernetes manifests | GitOps/IaC và resource-level backup | Recreate namespace, RBAC, CRD, Deployment, Service |
| PostgreSQL | Base backup + WAL archive hoặc công cụ native | PITR vào môi trường cô lập, query consistency |
| PVC của PostgreSQL | Snapshot phối hợp database nếu cần | Attach/restore volume và kiểm tra database recovery |
| Object storage | Versioning/replication hoặc backup độc lập | Khôi phục object và kiểm tra checksum |
| Secret/encryption key | Secret manager backup, KMS key policy/recovery | Decrypt thử bằng quy trình break-glass |
| Container image | Registry retention, digest, SBOM/provenance | Pull image theo digest và triển khai thử |

Một backup thành công của từng thành phần riêng lẻ chưa bảo đảm toàn hệ thống có thể phục hồi. Cần ghi nhận thời điểm và version để biết database, manifests và object storage có tương thích với nhau hay không.

## 11. Kiểm chứng backup và restore drill

Backup job báo Success chỉ là một tín hiệu. Bằng chứng quan trọng là dữ liệu có thể được đọc, giải mã, restore và dùng để đưa dịch vụ về trạng thái phục vụ.

Một quy trình kiểm chứng nên gồm:

- Kiểm tra file snapshot có tồn tại, kích thước, checksum/status và metadata.
- Kiểm tra backup đã được sao chép sang kho off-site/off-account.
- Kiểm tra encryption và quyền truy cập bằng identity phục hồi.
- Restore etcd hoặc resource backup vào môi trường cô lập.
- Restore database và volume vào môi trường không ảnh hưởng production.
- Chạy consistency check, query nghiệp vụ và checksum.
- Đo thời gian từ bắt đầu restore đến khi dịch vụ đạt điều kiện phục vụ.
- Ghi nhận RPO thực tế, RTO thực tế, lỗi và bước thủ công.
- Cập nhật runbook, automation và owner sau mỗi lần diễn tập.

### Chỉ số cần theo dõi

| Chỉ số | Ý nghĩa |
|---|---|
| Last successful backup age | Tuổi của bản backup thành công gần nhất |
| Backup duration | Thời gian hoàn thành backup |
| Backup size/change rate | Phát hiện snapshot đột ngột quá nhỏ hoặc tăng bất thường |
| Backup failure rate | Tỷ lệ job thất bại hoặc bị bỏ lỡ |
| Off-site replication lag | Độ trễ sao chép sang failure domain khác |
| Restore test success | Tỷ lệ diễn tập restore thành công |
| Measured RPO | Khoảng dữ liệu thực tế có thể mất |
| Measured RTO | Thời gian phục hồi thực tế |

Alert nên phát hiện backup quá cũ so với RPO, replication không tiến triển, dung lượng kho gần đầy, key hết hạn hoặc restore test thất bại. Không nên chỉ alert khi backup job trả exit code khác 0.

## 12. Các lỗi backup/restore thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| etcd snapshot có nhưng Secret không giải mã được | Mất encryption key/config hoặc KMS access | Khôi phục key/config đúng phiên bản, kiểm tra quyền KMS |
| API server không Ready sau etcd restore | etcd endpoint/cert/member config không khớp | Kiểm tra topology, TLS, data directory và version |
| Deployment tồn tại nhưng Pod không chạy | Node, CNI, CSI, image registry hoặc dependency chưa phục hồi | Khôi phục platform dependency trước workload |
| PVC Bound nhưng dữ liệu trống | Chỉ restore PV/PVC metadata, chưa restore backend data | Restore snapshot/data ở storage backend |
| Database chạy nhưng thiếu giao dịch gần nhất | RPO hoặc WAL/binlog archive không đủ | Kiểm tra backup chain, archive và PITR target |
| Custom Resource không restore được | CRD/controller chưa cài hoặc API version không tương thích | Cài CRD/operator trước và kiểm tra conversion webhook |
| Workload chạy nhưng dùng Secret cũ | Secret manager/KMS hoặc resource backup không đồng bộ | Chọn secret version tương thích và xác minh rotation |
| Restore thành công nhưng ứng dụng sai dữ liệu | Backup các hệ thống ở thời điểm không tương thích | Reconcile theo watermark, transaction log hoặc business key |
| Không truy cập được backup khi production gặp sự cố | Backup dùng cùng account, IAM hoặc KMS dependency | Thiết kế credential và recovery path độc lập |
| Snapshot có nhưng không restore được | Chưa kiểm thử version/topology hoặc file hỏng | Restore drill định kỳ bằng môi trường cô lập |

## 13. Checklist lập kế hoạch backup

Trước khi đưa hệ thống vào production, cần xác định:

1. Những thành phần nào lưu trạng thái điều khiển? etcd, resource API, IaC, GitOps và control-plane configuration.
2. Những thành phần nào lưu dữ liệu nghiệp vụ? Database, PVC, object storage, queue, file và dịch vụ ngoài.
3. RPO/RTO của từng thành phần là bao nhiêu?
4. Backup được tạo bằng công cụ nào, ở đâu và ai sở hữu?
5. Snapshot có nhất quán theo ứng dụng/database không?
6. Encryption key, KMS, certificate và credential được backup/khôi phục ra sao?
7. Bản sao có nằm ngoài cluster, account, region hoặc failure domain chính không?
8. Ai có quyền xóa backup và có immutable retention không?
9. Restore order, dependency và runbook có được ghi rõ không?
10. Restore drill gần nhất thành công khi nào, RPO/RTO đo được là bao nhiêu?
11. Các resource cluster-scoped, CRD và controller có được đưa vào resource backup không?
12. Image digest, schema version, configuration và secret version có được ghi nhận cùng restore point không?

## 14. Những hiểu lầm thường gặp

**etcd snapshot là full backup của cluster.** Nó lưu trạng thái datastore/API object, không lưu nội dung volume, database ngoài cluster, image registry hay node filesystem.

**Backup PV/PVC object là backup dữ liệu volume.** PV/PVC là metadata và tham chiếu storage. Cần snapshot hoặc backup nội dung ở backend.

**kubectl get all -A xuất toàn bộ cluster.** Nhóm resource all không bao gồm tất cả resource type và không phải cơ chế backup hoàn chỉnh.

**Secret base64 đã được mã hóa.** Base64 chỉ là encoding. Cần encryption at rest và bảo vệ key/config.

**Managed Kubernetes tự backup mọi dữ liệu.** Nhà cung cấp thường quản lý control plane theo hợp đồng dịch vụ; database, PVC và object storage có trách nhiệm backup riêng.

**Snapshot thành công nghĩa là restore chắc chắn thành công.** Chỉ restore drill mới kiểm chứng được quy trình, key, version và dependency.

**Backup etcd và database ở hai thời điểm bất kỳ vẫn tương thích.** Release, schema, secret và transaction state có thể lệch; cần phối hợp restore point hoặc reconciliation.

**Có replication là không cần backup.** Replication có thể sao chép cả thao tác xóa, mã hóa hoặc corruption; cần backup có version/retention độc lập.

## 15. Nguyên tắc vận hành

- **Tách control-plane state khỏi application data:** lập inventory và kế hoạch backup riêng cho từng loại.
- **Backup etcd theo cách được hỗ trợ:** dùng snapshot API/CLI phù hợp phiên bản và bảo vệ file snapshot.
- **Bảo vệ cấu hình ngoài etcd:** PKI, encryption config/key, bootstrap, IaC và cấu hình control plane.
- **Backup dữ liệu ở đúng backend:** dùng database-native backup, CSI/storage snapshot hoặc data mover.
- **Phối hợp restore point:** ghi nhận release, schema, image digest, secret version và transaction watermark.
- **Lưu bản sao độc lập:** off-cluster, off-account hoặc off-region theo failure domain cần bảo vệ.
- **Giới hạn quyền và chống xóa:** encryption, immutable retention, audit và credential riêng.
- **Đặt RPO/RTO theo nghiệp vụ:** đo bằng restore drill thay vì chỉ dựa trên lịch backup.
- **Khôi phục theo dependency order:** control plane, platform, storage, data, workload, traffic và kiểm tra nghiệp vụ.
- **Kiểm thử thường xuyên:** xác minh snapshot, key, restore, consistency và runbook.

Sao lưu trạng thái điều khiển giúp Kubernetes khôi phục resource và trạng thái mong muốn của cluster; sao lưu dữ liệu ứng dụng giúp khôi phục nội dung nghiệp vụ mà workload sử dụng. etcd snapshot là một phần quan trọng của backup control plane trong cluster tự quản lý, nhưng không thay thế backup database, PVC, object storage, image và cấu hình hạ tầng. Khi các bản backup được phối hợp theo RPO/RTO, lưu ngoài failure domain chính và kiểm chứng bằng restore drill, tổ chức mới có bằng chứng rằng cả cluster lẫn dữ liệu ứng dụng đều có thể phục hồi.
