# Di chuyển máy chủ hoặc blob store bằng quy trình được hỗ trợ

> **Chương:** Nâng cấp và di chuyển  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS  
> **Phạm vi:** Lập kế hoạch chuyển Sonatype Nexus Repository sang máy chủ/hạ tầng mới hoặc di chuyển nội dung giữa các blob store; chọn đúng phương pháp theo database, repository type, storage backend và phiên bản; bảo đảm database, blob, Node ID, cấu hình, quyền truy cập và endpoint consumer nhất quán sau cutover.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt migration máy chủ, di chuyển data directory, di chuyển blob store và đổi blob store của repository.
2. Inventory Nexus instance, database, repository, blob store, Node ID và dependency hạ tầng.
3. Chọn chiến lược migration phù hợp cho H2/PostgreSQL, file/S3/object storage và deployment đơn node/HA.
4. Di chuyển file blob store sang vị trí mới bằng quy trình được hỗ trợ.
5. Dùng task Admin - Change repository blob store khi đủ điều kiện.
6. Hiểu giới hạn version, database và repository format của task migration.
7. Sử dụng vendor tools khi chuyển lượng dữ liệu lớn sang object storage.
8. Di chuyển Nexus sang máy chủ mới nhưng giữ đúng data directory, database, blob content và Node ID.
9. Thực hiện delta sync, freeze write, cutover và rollback có kiểm soát.
10. Kiểm tra repository, artifact digest, metrics, logs và pipeline sau migration.

**Nguyên tắc:** migration là chuyển một hệ thống có nhiều phần liên kết. Database giữ metadata và tham chiếu đến blob; blob store giữ artifact bytes; data directory giữ cấu hình và Node ID. Di chuyển một phần rồi khởi động Nexus có thể khiến artifact thiếu, reference mồ côi hoặc instance nhận identity sai. Backup toàn bộ backup set trước khi bắt đầu và chỉ cutover khi đã kiểm tra được tính nhất quán. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

## 2. Phân biệt các loại migration

Từ “move Nexus” có thể mô tả nhiều thay đổi khác nhau. Xác định mục tiêu trước khi chọn task.

| Loại thay đổi | Nội dung di chuyển | Cơ chế thường dùng |
|---|---|---|
| Máy chủ cũ sang máy chủ mới | Application, database connection, data/config, blob storage và Node ID | Backup/restore, redeploy cùng version, cutover endpoint |
| File blob store sang volume mới | Blob files sang path/storage filesystem mới | New blob store + blob store group/task hoặc quy trình shared storage |
| Repository sang blob store khác | Component của repository từ source blob store sang destination | Admin - Change repository blob store |
| Blob store group đổi member | Blobs từ group member được rút ra hoặc thay thế | Admin - Remove a member from a blob store group |
| File storage sang S3/cloud | Objects/blobs sang cloud object storage | Vendor migration tools và quy trình cập nhật cấu hình được Sonatype hỗ trợ |
| On-prem sang resilient/HA | Database, blob storage rồi kiến trúc node/load balancer | Migration theo từng giai đoạn |

Không đổi đường dẫn của blob store hiện có bằng cách sửa chuỗi path rồi hy vọng Nexus tự tìm dữ liệu. Theo tài liệu Sonatype, path của blob store không thể thay trực tiếp sau khi tạo; tạo blob store mới tại đích và dùng quy trình chuyển dữ liệu được hỗ trợ. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html)

## 3. Inventory trước migration

Tạo inventory để biết những gì cần di chuyển và quan hệ giữa chúng.

### 3.1. Nexus instance

Ghi lại:
- Nexus Repository version/build và edition/license.
- Java/runtime, OS, container image hoặc installation package.
- Application directory và data directory.
- Database type/version/endpoint/schema.
- Node ID và keystore/truststore.
- HTTP/HTTPS connector, base URL, reverse proxy và load balancer.
- HA/single-node topology, node names và health checks.
- Scheduled tasks, cleanup policies và maintenance windows.
- TLS certificates, DNS, firewall, proxy egress và outbound dependencies.

### 3.2. Repository và blob store mapping

Tạo bảng cho từng repository:

| Repository | Format/type | Blob store hiện tại | Consumer/endpoint | Migration action |
|---|---|---|---|---|
| maven-releases | Maven hosted | file-default | CI publish / build resolve | Move repository blobs |
| maven-public | Maven group | N/A hoặc group metadata mapping | Developer/CI | Xác minh group semantics |
| npm-proxy | npm proxy | file-cache | CI resolve | Xem task/version support |
| docker-hosted | Docker hosted | s3-docker | CI push/runtime pull | Kiểm tra manifest/layer |
| raw-archive | Raw hosted | file-archive | Release download | Move và digest verify |

Giá trị trong bảng là ví dụ. Lấy tên và mapping thực tế từ Nexus UI/API và cấu hình hiện hành. Group repository có thể có metadata/asset liên quan group riêng, còn các member repositories giữ nội dung của chúng; không giả định di chuyển group sẽ tự di chuyển toàn bộ members.

### 3.3. Dung lượng và hiệu năng

Thu thập:
- Tổng dung lượng và số lượng blob.
- Tăng trưởng/ngày hoặc tuần.
- Số lượng component/assets theo repository/format.
- Storage tier, IOPS, throughput và latency.
- Network bandwidth giữa source và destination.
- S3/object request cost, replication lag và transfer cost.
- Thời gian copy toàn bộ và thời gian delta sync.
- Capacity đích cộng headroom cho temporary duplicate data.
- Database backup size và thời gian restore.

Ước tính thời gian copy:

```text
Thời gian tối thiểu xấp xỉ = dữ liệu cần copy / throughput hữu dụng
```

Ví dụ: 4 TB ở tốc độ hữu dụng 100 MB/s có thời gian lý thuyết khoảng 11,1 giờ, chưa tính listing, checksum, retry, API/database work, throttling và delta sync. Dùng benchmark trên môi trường tương tự thay vì lấy băng thông danh nghĩa của network.

## 4. Chọn phương pháp theo kiến trúc

### 4.1. Khi nào dùng backup/restore máy chủ?

Dùng backup/restore khi:
- Chuyển toàn bộ Nexus sang host/VM/container mới.
- Thay OS hoặc installation path.
- Chuyển environment/cloud region.
- Cần giữ database và repository state nguyên vẹn.

Backup set phải bao gồm database và blob store tương ứng, Node ID và file system configuration cần thiết. Backup database và repository data ở thời điểm gần nhau. Nếu dùng file blob store mặc định trong data directory, tránh backup dữ liệu blobs hai lần khi đã backup riêng. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 4.2. Khi nào dùng Admin - Change repository blob store?

Dùng task này khi muốn chuyển nội dung của một repository từ blob store source sang blob store đích mà không cần đổi toàn bộ máy chủ.

Task:
- Copy component từ blob store này sang blob store khác.
- Repository vẫn phục vụ artifact trong quá trình migrate.
- New components được ghi vào destination trong khi dữ liệu cũ được copy theo batch.
- Chạy trong background và có thể mất nhiều thời gian.

Task chỉ khả dụng trong licensed Nexus Repository entitlements. Sonatype khuyến nghị Nexus 3.58.0 trở lên; các phiên bản cũ hơn có nguy cơ data loss. [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html)

### 4.3. Khi nào dùng blob store group?

Dùng group khi cần chuyển một file blob store sang path mới theo quy trình thêm member mới và rút member cũ:
- Backup blob store.
- Tạo blob store mới tại location đích.
- Đưa blob store hiện tại vào group.
- Đặt fill policy phù hợp.
- Thêm blob store mới làm member.
- Dùng task Remove a member from a blob store group để chuyển nội dung và loại member cũ.

Chọn fill policy và thứ tự member đúng theo tài liệu. Task removal ghi blobs trong member được rút về group, rồi xóa blobs khỏi member đó. Kiểm tra capacity và backup trước khi thực hiện. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html) [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html)

## 5. Di chuyển file blob store sang location mới

### 5.1. Quy trình shared storage được tài liệu Sonatype mô tả

Khi chuyển blob store sang shared network location trong deployment hỗ trợ:
1. Backup blob store.
2. Tạo/chuẩn bị location mới trống và kiểm tra mount/permission.
3. Chỉ trong đúng quy trình Migrating to Shared Blob Storage được hỗ trợ, cập nhật đường dẫn blob store trong UI đến location mới; không áp dụng bước này cho migration thông thường.
4. Đặt Nexus vào read-only mode trong thời gian chuyển.
5. Dùng công cụ copy như rsync hoặc công cụ vendor để chuyển blobs.
6. Xác minh dữ liệu và quyền tại location đích.
7. Tắt read-only mode và xác nhận service hoạt động.

Tài liệu Migrating to Shared Blob Storage yêu cầu location đích phải trống khi đổi location của blob store hiện có; bật read-only trong lúc di chuyển để tránh database corruption. Tính năng này chỉ available trong Nexus Repository Pro và có yêu cầu shared network storage cho HA. Đây là quy trình riêng được tài liệu hóa; không được suy rộng thành quyền sửa path tùy ý cho mọi blob store. Với migration thông thường, tạo blob store mới và sử dụng blob store group hoặc task migration được hỗ trợ. Xác minh đúng UI/version trước khi thao tác. [Sonatype — Migrating to Shared Blob Storage](https://help.sonatype.com/en/migrating-to-shared-blob-storage.html)

### 5.2. Kiểm tra filesystem

Trước khi copy:
- Nexus process có user/group owner nào?
- UID/GID trên source và destination có tương thích?
- Có đủ free space, inode và quota?
- Mount options, filesystem consistency và durability phù hợp?
- File permissions, symlinks và metadata có được giữ?
- Network filesystem có latency/performance phù hợp cho Nexus?
- Backup tool có copy file đang thay đổi không?
- Destination có thực sự trống hay còn file ẩn/old backup?

Ví dụ copy file store với rsync trong maintenance window:

```bash
rsync -aH --numeric-ids --info=progress2 \
  /mnt/nexus-blobs-source/ \
  /mnt/nexus-blobs-destination/
```

Đây chỉ là ví dụ tham khảo; tùy filesystem và platform, cần kiểm tra ACL, xattrs, hard links, sparse files và ownership. Dùng trailing slash đúng để copy contents của directory. Không chạy lệnh xóa source ngay sau copy; giữ nguyên source cho tới khi destination được xác minh và rollback window kết thúc.

### 5.3. Xác minh copy

Kiểm tra:
- Tổng số files/objects và tổng bytes.
- Các blob path đại diện ở mọi repository.
- File size và checksum/hash theo khả năng tooling.
- Ownership/permissions và read/write access của Nexus service user.
- Không có lỗi copy, permission denied hoặc file bị bỏ qua.
- Nexus logs không báo missing blob sau khi cutover.
- Artifact download trả bytes/digest đúng.

Count và tổng dung lượng bằng nhau chưa đủ chứng minh mọi file đúng; dùng checksum sampling hoặc full checksum verification theo yêu cầu RPO/data integrity và chi phí.

## 6. Di chuyển repository sang blob store khác bằng task

### 6.1. Điều kiện và giới hạn version

Theo tài liệu Sonatype cho Admin - Change repository blob store:
- Task thuộc licensed Nexus Repository entitlements.
- Nên nâng cấp lên Nexus 3.58.0 trở lên trước khi dùng; phiên bản cũ có known risk data loss.
- Task không còn khả dụng cho OrientDB từ 3.45.0.
- Task bị disabled trong một số phiên bản 3.45 đến 3.58.0.
- Hỗ trợ proxy repository được thêm từ 3.61.0.
- Hỗ trợ group repository được thêm từ 3.65.0 và yêu cầu PostgreSQL.
- Repository và target blob store phải phù hợp với cấu hình task; blob store group không được dùng làm destination trực tiếp.

Xác nhận release note, API/UI và support matrix của đúng instance. Không áp dụng task này cho OrientDB hoặc version nằm trong khoảng bị disabled chỉ vì menu/task name xuất hiện ở tài liệu mới. [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html)

### 6.2. Quy trình cấu hình

1. Backup database và blob store source.
2. Tạo blob store destination với capacity, permissions và encryption phù hợp.
3. Kiểm tra destination chưa chứa dữ liệu xung đột.
4. Vào Settings → Tasks.
5. Tạo task loại Admin - Change repository blob store.
6. Chọn repository cần chuyển.
7. Chọn Target Blob Store.
8. Cấu hình schedule và notification theo change plan.
9. Xem lại source repository, destination, version/database compatibility.
10. Chạy task trong cửa sổ đã chọn và theo dõi task logs.

Khi task bắt đầu:
- Nexus đổi cấu hình repository để write mới đi vào destination.
- Existing components được copy theo batch từ source sang destination.
- Nội dung vẫn có thể được phục vụ trong quá trình migration theo behavior task.
- Field destination được clear sau khi bắt đầu để tránh cấu hình lại nhầm; đây không có nghĩa destination đã rỗng hoặc task thất bại.
- Có thể stop/restart task theo hướng dẫn mà không thay target đã chọn.

Các trạng thái/field cụ thể phụ thuộc version và UI. Đọc task log và tài liệu instance trước khi can thiệp.

### 6.3. Group repository có semantics riêng

Khi dùng task trên group repository, task chỉ chuyển metadata assets liên quan trực tiếp tới group repository content ID; không chuyển hoặc ảnh hưởng dữ liệu trong member repositories. Sử dụng task cho group repository yêu cầu PostgreSQL.

Nếu mục tiêu là chuyển artifact thực tế của các member, phải migration từng member repository hoặc dùng phương pháp đúng cho cấu trúc blob store. Không kết luận rằng di chuyển group đồng nghĩa đã di chuyển tất cả hosted/proxy member data. [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html)

### 6.4. Theo dõi task

Ghi lại:
- Task ID/name và start/end time.
- Source repository và source blob store.
- Destination blob store.
- Component/asset count trước và sau.
- Task progress/log, exception và retry.
- Read/write behavior và latency trong migration.
- Disk/network/database load.
- Thời điểm task hoàn tất.

Task có thể kéo dài đáng kể. Lập capacity và performance plan trước, nhất là khi migration nhiều terabyte hoặc nhiều repository cùng lúc. Sonatype có công bố performance testing; kết quả phụ thuộc storage type và môi trường, không xem benchmark mẫu là cam kết throughput. [Sonatype — Change Repository Blob Store Performance Testing](https://help.sonatype.com/en/change-repository-blob-store-task-performance-testing.html)

## 7. Di chuyển blob store sang cloud object storage

### 7.1. Dùng vendor migration tools

Với dữ liệu lớn, Sonatype khuyến nghị dùng công cụ của cloud vendor để copy nhanh và tiết kiệm chi phí hơn. Quy trình chuyển file/object sang S3, Azure hoặc Google Cloud Storage phụ thuộc provider và loại deployment.

Chỉ áp dụng procedure cloud-specific khi Nexus instance chạy trong cùng cloud environment với destination cloud blob store. Không trỏ Nexus on-premises tới cloud object blob store trong production theo ví dụ migration này. Backup blob store trước mọi thao tác. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html)

Ví dụ công cụ có thể dùng theo provider:
- AWS DataSync cho file/object data transfer.
- Công cụ migration/transfer của Azure Storage.
- Công cụ transfer phù hợp của Google Cloud Storage.

Chọn tool theo source type, destination, region, network, encryption, metadata preservation và vendor guidance. Với nhiều terabyte, làm việc với cloud vendor để dự báo thời gian, chi phí request/egress và throttling.

### 7.2. Phương án copy online và final sync

Một cách triển khai vendor migration được Sonatype mô tả:
1. Tạo blob store cloud mới trong Nexus.
2. Dùng vendor tool copy dữ liệu source sang destination khi Nexus vẫn chạy để giảm downtime.
3. Dừng Nexus khi copy bulk đã hoàn tất.
4. Đồng bộ các thay đổi cuối cùng khi server dừng.
5. Cập nhật cấu hình database theo đúng procedure cloud migration của Sonatype.
6. Khởi động Nexus và xác minh repository mapping, readback và metrics.

Lưu ý: một số cloud migration procedure của Sonatype có bước SQL update cho blob store configuration. Đây là thao tác database trực tiếp, chỉ thực hiện đúng script, version, thứ tự và điều kiện trong tài liệu chính thức hoặc theo chỉ dẫn Sonatype Support. Không tự viết lại, biến đổi tên bảng/field hoặc thử SQL trên production theo phỏng đoán. Giữ backup database và blob store trước bước này. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html)

### 7.3. S3 và object storage checks

Trước cutover:
- Bucket/prefix và region đúng.
- Versioning và replication theo DR policy.
- IAM policy cấp quyền tối thiểu cho Nexus runtime và migration role.
- KMS key/encryption context được restore ở destination.
- Network endpoint, DNS, private endpoint và TLS hoạt động.
- Object count/bytes, checksum hoặc inventory tương ứng.
- Replication lag về mức chấp nhận được.
- Lifecycle policy không xóa object mà Nexus còn tham chiếu.
- Backup account/DR identity có thể đọc object.

Không bật lifecycle expiration trên prefix đang chứa live Nexus blob khi chưa hiểu reference và backup/restore semantics.

## 8. Di chuyển toàn bộ Nexus sang máy chủ mới

### 8.1. Chiến lược migration

Hai chiến lược cơ bản:

| Cách | Mô tả | Khi phù hợp |
|---|---|---|
| Cold migration | Dừng Nexus, backup/copy database và blobs, restore host mới, chuyển traffic | Tập dữ liệu vừa phải, downtime chấp nhận được |
| Staged/online migration | Pre-copy storage/database theo cơ chế hỗ trợ, final sync/freeze, cutover | Data lớn, cần giảm downtime, có orchestration tốt |

Database và blob stores phải dùng cùng recovery point. Nếu PostgreSQL và object storage có snapshot/replication riêng, phải xác định consistency guarantee và final sync. Không chỉ clone VM rồi đổi IP nếu database/blob/config đang ở dịch vụ external hoặc path riêng.

### 8.2. Chuẩn bị máy chủ mới

- Cài cùng Nexus version/build đã inventory.
- Chuẩn bị Java/runtime/OS/container theo support matrix.
- Chuẩn bị data directory và quyền filesystem.
- Kết nối database đã restore hoặc database endpoint mới.
- Mount blob store/object store đúng path/credentials.
- Khôi phục Node ID vào data directory/keystores/node trước khi start.
- Cài certificate/truststore và license/entitlement.
- Cấu hình proxy, firewall, outbound DNS và connector.
- Chuẩn bị hostname hoặc reverse proxy cutover.
- Đặt maintenance/traffic isolation để không có hai Nexus cùng ghi vào một database/blob store ngoài kiến trúc được hỗ trợ.

Node ID backup nằm trong data directory ở keystores/node. Sonatype yêu cầu restore đúng files vào cùng location trước khi khởi động để blob metrics size/count và Nexus Firewall reports tiếp tục hoạt động. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html)

### 8.3. Cutover checklist

1. Thông báo maintenance window và ngăn pipeline publish mới.
2. Dừng Nexus source khi tới final consistency point.
3. Hoàn tất final database/blob sync hoặc chọn backup set cùng recovery point.
4. Restore database và all corresponding blob stores ở destination.
5. Restore data/config/Node ID.
6. Kiểm tra database connectivity và filesystem/object permissions.
7. Khởi động Nexus trên host mới trong network cô lập.
8. Xem startup log, database migration message, task state và health endpoint.
9. Kiểm tra repository list, Blob Store mapping và representative artifacts.
10. Chạy read canary và write canary trong test hosted.
11. Kiểm tra TLS, authentication, authorization và proxy upstream.
12. Chuyển DNS/load balancer/consumer endpoint.
13. Theo dõi traffic, errors, metrics và pipeline.
14. Chỉ giải phóng host cũ theo retention/rollback plan đã duyệt.

Không để hai instance độc lập cùng dùng chung database/data path nếu không phải deployment topology được Sonatype hỗ trợ. Đặc biệt không cho source instance tiếp tục ghi trong khi destination đã cutover và nhận publish.

## 9. Rollback plan

Trước migration, định nghĩa điều kiện rollback:
- Nexus mới không start hoặc database migration không hoàn tất.
- Artifact digest mismatch.
- Repository mapping sai hoặc blob missing.
- Read/write canary fail.
- Authentication/TLS/proxy integration không hoạt động.
- Error rate/latency vượt ngưỡng rollback.
- Database/blob store consistency không xác nhận được.

### 9.1. Rollback trước khi nhận write trên host mới

Nếu host mới chưa nhận publish:
1. Giữ nguyên source host và backup set.
2. Dừng/isolated host mới.
3. Khôi phục traffic về source theo plan.
4. Xác nhận source vẫn ở recovery point nhất quán.
5. Điều tra lỗi trên host mới.

### 9.2. Rollback sau khi host mới đã nhận write

Phức tạp hơn:
- Không đơn giản chuyển DNS về source vì source database/blob có thể cũ hơn.
- Dừng ghi mới và inventory publish phát sinh trên host mới.
- Chọn recovery point và đồng bộ dữ liệu mới bằng quy trình hỗ trợ.
- Không copy database cũ đè lên database mới mà không có reconciliation.
- Nếu không bảo đảm consistency, giữ traffic ở một phía, khôi phục bằng backup và republish artifact bị thiếu từ nguồn chuẩn.

Rollback phải được thử trong rehearsal trước production. Host cũ chỉ là rollback target khi data state của nó vẫn phù hợp với những write đã xảy ra.

## 10. Verify sau migration

### 10.1. Database và repository

- Nexus version/build và database connection đúng.
- Repository configuration, type, format và blob store mapping đầy đủ.
- User/role/realm, content selector và anonymous policy đúng.
- Scheduled tasks, cleanup policies và capabilities đúng.
- Browse/search index và format metadata hoạt động.
- Không có lỗi database/blob reference trong logs.

Nếu migration database hoặc version yêu cầu post-migration tasks, chờ chúng hoàn tất trước khi upgrade tiếp hoặc tuyên bố hệ thống ổn định. Sonatype cảnh báo không restart trong lúc post-migration tasks đang chạy vì có thể làm hỏng browse/search index. [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html)

### 10.2. Artifact integrity

Kiểm tra đại diện theo format:
- Maven: POM, main JAR, classifier và checksum.
- npm: package metadata, tarball/integrity.
- Docker/OCI: manifest, config, layer và digest.
- Helm: chart metadata/archive hoặc OCI artifact.
- Raw: file path, size và SHA-256.
- Proxy: cached artifact và một cold-cache fetch an toàn.

So digest với release manifest hoặc backup inventory. Một response HTTP 200 không chứng minh bytes đúng.

### 10.3. Pipeline và observability

- Developer/CI consumer resolve từ URL mong muốn.
- Publisher chỉ ghi đúng hosted repository.
- Docker login/pull/push và connector port hoạt động.
- TLS cert chain/hostname hợp lệ.
- Proxy egress đến upstream thành công.
- Prometheus scrape và status endpoint hoạt động.
- Logs được forward; audit events xuất hiện.
- Backup schedule trỏ tới storage mới.
- Restore/runbook và on-call ownership được cập nhật.

## 11. Những khác biệt và giới hạn cần nhớ

| Tình huống | Hướng dẫn/giới hạn |
|---|---|
| Đổi path của blob store đã tạo | Không sửa path cũ tùy tiện; tạo blob store mới và dùng supported migration |
| Change repository blob store | Licensed feature; khuyến nghị 3.58+ |
| OrientDB | Task change repository blob store không khả dụng từ 3.45 |
| Nexus 3.45–3.58 | Task bị disabled ở khoảng version được tài liệu nêu |
| Proxy repository | Hỗ trợ task từ 3.61 |
| Group repository | Hỗ trợ task từ 3.65, cần PostgreSQL; chỉ chuyển metadata trực tiếp của group, không chuyển member data |
| Blob store group | Dùng task remove member để move data ra khỏi member bị loại |
| Cloud object storage | Áp dụng cloud procedure đúng deployment environment; không dùng ví dụ on-prem sang cloud như production pattern |
| HA/shared storage | Cần shared location accessible bởi tất cả nodes; entitlement/kiến trúc cần xác minh |
| Node ID | Restore đúng ID trước start |
| SQL config updates | Chỉ dùng script chính thức đúng version/Support; không tự suy đoán |

## 12. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Nexus không thấy artifact sau move | Database mapping hoặc blob destination sai | Kiểm tra repository mapping, task log và blob path |
| Task Change repository blob store không có trong UI | Edition/version/database không hỗ trợ | Kiểm tra entitlement, OrientDB, phiên bản 3.58/3.61/3.65 |
| Task move fail giữa chừng | Storage/network/DB error hoặc destination permission | Task log, disk/I/O, DB và retry guidance |
| Destination blob store không được ghi | Task chưa bắt đầu hoặc config/target sai | Task state, repository config và write canary |
| Task báo complete nhưng download lỗi | Một số blob thiếu hoặc mapping sai | Search, asset metadata, log và checksum |
| Group move không chuyển hosted member data | Semantics chỉ tác động metadata group | Move từng member repository theo kế hoạch |
| Copy file store sai owner | UID/GID/ACL không được giữ | Kiểm tra service account, ACL/xattrs và permissions |
| S3 object bị AccessDenied | IAM/KMS/bucket policy không đúng | Test bằng Nexus runtime identity |
| S3 replication chậm | Replication lag hoặc versioning/config sai | Bucket metrics, object versions và final sync |
| Nexus mới không start | DB URL, secret, filesystem, Node ID hoặc version mismatch | Startup log, config và database connectivity |
| Metrics blob size/count sai | Node ID không được restore | Khôi phục Node ID đúng path và kiểm tra |
| Pipeline vẫn dùng host cũ | DNS/cache/config hard-coded | Search endpoint trong client/CI, DNS TTL và proxy |
| Rollback host cũ có artifact thiếu | Host mới đã nhận writes sau cutover | Inventory writes và đồng bộ bằng supported recovery |
| Post-migration task đang chạy quá lâu | Index/build tasks hoặc volume data lớn | Task logs, CPU/DB và không restart giữa chừng |

Không dùng SQL/filesystem trực tiếp để xóa blob, đổi database reference hoặc sửa metadata ngoài procedure Sonatype được hỗ trợ. Một thao tác thủ công tưởng như sửa đường dẫn có thể khiến cả repository không truy cập được.

## 13. Lab: di chuyển một repository sang blob store mới

**Bối cảnh:** Nexus lab có Maven hosted repository dùng file blob store. Cần chuyển repository sang blob store mới, sau đó xác minh và rollback trong lab.

### Phần A — kiểm tra điều kiện

1. Ghi Nexus version, edition và database type.
2. Xác minh task Change repository blob store có được hỗ trợ.
3. Backup database và blob store source.
4. Ghi repository-to-blob-store mapping.
5. Ghi component count, asset count và digest mẫu.
6. Tạo blob store đích trống và kiểm tra permissions/capacity.
7. Lập change/rollback plan.

### Phần B — task migration

1. Vào Settings → Tasks.
2. Tạo Admin - Change repository blob store.
3. Chọn repository lab.
4. Chọn blob store destination.
5. Review source/target và schedule.
6. Chạy task.
7. Theo dõi task log, write location và migration progress.
8. Khi hoàn tất, xác nhận repository mapping trỏ về đích.
9. Search component và download asset mẫu.
10. So checksum/digest và read/write canary.

### Phần C — chuyển máy chủ

1. Restore backup set vào một host lab mới.
2. Restore database, blob store, data configuration và Node ID.
3. Khởi động với traffic cô lập.
4. Verify repositories, TLS, authentication và logs.
5. Kiểm tra pipeline consumer bằng hostname test.
6. Thực hiện cutover giả lập.
7. Diễn tập rollback trước khi host mới nhận write production.

### Bảng kết quả lab

```text
Nexus version / edition: _________________________________
Database type: ___________________________________________
Source repository: _______________________________________
Source blob store: _______________________________________
Destination blob store: __________________________________
Change repository blob store task supported: _____________
Source component / asset count: __________________________
Destination capacity / permissions: _______________________
Backup set ID: ___________________________________________
Task start/end/status: ___________________________________
Task log reference: ______________________________________
Destination repository mapping: __________________________
Artifact digest/readback result: __________________________
Pipeline canary result: ___________________________________
Node ID restored: _________________________________________
Cutover/rollback rehearsal: _______________________________
Recovery owner / change record: ___________________________
Issues / follow-up: _______________________________________
```

## 14. Câu hỏi tự kiểm tra

1. Di chuyển máy chủ khác đổi blob store của một repository thế nào?
2. Vì sao database và blob store phải được backup cùng recovery point?
3. Vì sao không thể sửa path blob store hiện có rồi chỉ restart Nexus?
4. Admin - Change repository blob store task làm gì?
5. Vì sao Sonatype khuyến nghị Nexus 3.58.0 trở lên cho task này?
6. Task hỗ trợ OrientDB không? Vì sao cần kiểm tra database type?
7. Proxy và group support được thêm từ những version nào?
8. Khi move group repository, nội dung member repositories có được chuyển không?
9. Khi nào nên dùng blob store group và Remove a member task?
10. Destination storage cần điều kiện gì trước khi copy?
11. Vì sao phải read-only/freeze write trong shared-storage move?
12. Tại sao cloud migration cần final sync sau khi stop Nexus?
13. Vì sao SQL configuration update chỉ được chạy theo procedure chính thức?
14. Node ID ảnh hưởng tới báo cáo/metrics nào?
15. Những bước nào phải hoàn tất trước DNS/load balancer cutover?
16. Vì sao rollback sau khi host mới nhận write phức tạp?
17. Cần so digest nào để xác minh artifact đã di chuyển?
18. Những kiểm tra nào cần chạy sau migration ngoài việc mở được UI?

## 15. Tài liệu tham khảo chính thức

1. [Sonatype — Blob Stores](https://help.sonatype.com/en/blob-stores.html) — di chuyển blob store, blob store group và vendor migration tools.
2. [Sonatype — Change Repository Blob Store](https://help.sonatype.com/en/change-repository-blob-store.html) — task chuyển repository, supported database/version/format và rollback.
3. [Sonatype — Change Repository Blob Store Performance Testing](https://help.sonatype.com/en/change-repository-blob-store-task-performance-testing.html) — các yếu tố performance và giới hạn thử nghiệm.
4. [Sonatype — Migrating to Shared Blob Storage](https://help.sonatype.com/en/migrating-to-shared-blob-storage.html) — chuyển path sang shared network location và read-only window.
5. [Sonatype — Tasks](https://help.sonatype.com/en/tasks.html) — Remove a member from a blob store group và các task migration.
6. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html) — database, blob store, data directory và Node ID.
7. [Sonatype — Migrating to a Resilient Deployment](https://help.sonatype.com/en/migrating-to-a-resilient-deployment.html) — migration theo phase sang PostgreSQL/blob storage/HA.
8. [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html) — database migration và post-migration tasks.

> **Tiêu chí hoàn thành:** migration được chọn đúng theo loại thay đổi, database, version và storage backend; backup database/blob/config/Node ID có thể restore; destination được kiểm tra capacity/permissions; cutover có freeze/final sync và rollback; task/log được theo dõi; repository mapping, artifact digest, client pipeline, TLS, metrics và logs đều được xác minh sau khi chuyển.
