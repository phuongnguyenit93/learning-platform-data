# Sao lưu, phục hồi và kiểm soát quyền trên bản sao

## 1. Bài toán: có volume chưa có nghĩa là dữ liệu được bảo vệ

Container thường được thiết kế ngắn hạn, trong khi dữ liệu nghiệp vụ phải tồn tại qua nhiều lần triển khai. Docker **named volume**, Kubernetes **PersistentVolumeClaim (PVC)**, object storage, cơ sở dữ liệu quản lý bởi nhà cung cấp cloud và các tệp cấu hình đều có thể chứa dữ liệu cần giữ lại. Một thao tác triển khai nhầm, xóa volume, ransomware, thay đổi quyền hay lỗi vùng lưu trữ có thể làm mất dữ liệu ngay cả khi image đã được quét lỗ hổng và ký số.

**Sao lưu (backup)** tạo một hoặc nhiều bản sao có quản lý, có khả năng khôi phục về trạng thái được xác định. **Phục hồi (restore)** là thao tác đưa dữ liệu từ bản sao vào môi trường có thể sử dụng. **Kiểm soát quyền trên bản sao** bảo đảm người được đọc, tạo, sửa, xóa, xuất và phục hồi bản sao chỉ có đúng quyền cần thiết. Nếu mọi tài khoản quản trị container đều có thể xóa cả dữ liệu gốc lẫn bản sao thì “có backup” vẫn chưa đủ để chống sự cố.

Bài **Sao lưu, phục hồi và kiểm soát quyền trên bản sao** thuộc chương **Lưu trữ an toàn** của module **DEVSECOPS_CONTAINER_SECURITY**. Đây là một mắt xích của bảo mật container xuyên suốt build, phân phối và chạy workload: image được pin digest, scan/SBOM, registry có phân quyền; khi chạy còn cần secrets, giới hạn đặc quyền Linux, chính sách Pod/Kubernetes, kiểm soát volume và giám sát runtime. Backup an toàn giúp phục hồi dữ liệu sau sự cố nhưng **không** thay thế những lớp bảo vệ trên.

**Mục tiêu học tập:**

1. Phân biệt backup, snapshot, replication, versioning, archive và disaster recovery.
2. Xác định tài sản cần sao lưu trong Docker/Kubernetes, mục tiêu **RPO/RTO** và tính nhất quán dữ liệu.
3. Áp dụng nguyên tắc quyền tối thiểu, tách nhiệm vụ, mã hóa, immutable retention và lưu bản sao khác vùng/tài khoản.
4. Thực hành sao lưu rồi phục hồi **Docker named volume** vào volume mới, so sánh nội dung và kiểm tra quyền.
5. Thực hành luồng **Kubernetes CSI VolumeSnapshot → PVC mới** nếu cluster hỗ trợ, hiểu rõ giới hạn snapshot.
6. Phân biệt backup tệp với backup nhất quán cho PostgreSQL hoặc database nhiều thành phần.
7. Thiết kế giám sát, diễn tập restore, quy trình sự cố và checklist nghiệm thu cho production.

**Phạm vi an toàn:** Hai lab chỉ dùng dữ liệu giả và tài nguyên mang tên riêng của lab. Không chạy lệnh xóa/restore đè lên volume, database, namespace hoặc object bucket production. Ví dụ có placeholder phải được thay bằng tên và quyền phù hợp trước khi dùng.

## 2. Các khái niệm: đừng gọi mọi bản sao là “backup”

| Cơ chế | Ý nghĩa | Tác dụng chính | Giới hạn |
| --- | --- | --- | --- |
| **Full backup** | Bản sao đủ dữ liệu trong phạm vi được định nghĩa | Phục hồi từ một mốc | Tốn dung lượng/thời gian |
| **Incremental backup** | Ghi thay đổi so với một mốc hoặc bản incremental trước | Giảm khối lượng chuyển dữ liệu | Phụ thuộc chuỗi bản sao; phải kiểm tra đầy đủ chuỗi |
| **Differential backup** | Ghi thay đổi kể từ bản full gốc | Restore có thể đơn giản hơn chuỗi incremental | Tăng dung lượng theo thời gian |
| **Volume snapshot** | Ảnh chụp trạng thái volume tại một thời điểm do storage backend quản lý | Phục hồi nhanh, copy-on-write tùy backend | Có thể phụ thuộc cùng hệ thống/vùng, chưa chắc nhất quán ứng dụng |
| **Replication** | Đồng bộ dữ liệu sang replica hoặc vùng khác | Availability/failover | Xóa nhầm/mã hóa bởi ransomware có thể bị sao chép sang replica |
| **Object versioning** | Giữ nhiều version của object | Hoàn tác sửa/xóa trong giới hạn policy | Không tự tạo backup có cô lập quyền và không bảo đảm đủ tài nguyên ứng dụng |
| **Archive** | Giữ dữ liệu lâu dài để pháp lý/đối soát | Retention lâu, chi phí tối ưu | Thời gian truy xuất có thể lâu; không thay backup vận hành |
| **Disaster recovery (DR)** | Khôi phục toàn dịch vụ/hệ thống | Đạt mục tiêu kinh doanh sau thảm họa | Cần cả dữ liệu, cấu hình, danh tính, hạ tầng, quy trình |

**Snapshot không tự động là một bản backup độc lập.** Nếu snapshot nằm cùng storage account, cluster hoặc hệ thống quản trị với volume nguồn, một lỗi vùng hoặc tài khoản có quyền xóa rộng có thể phá hủy cả hai. Một phương án DR thực tế cần biết bản sao có được xuất sang miền lỗi và miền quyền khác hay không.

**Backup chỉ được xem là khả dụng sau khi restore được kiểm chứng.** Một job sao lưu báo “SUCCESS” chỉ chứng minh một bước chạy, không chứng minh ứng dụng có thể khởi động và đọc dữ liệu đúng khi sự cố xảy ra.

### 2.1. RPO và RTO

- **RPO (Recovery Point Objective):** Khoảng thời gian mất dữ liệu tối đa mà tổ chức có thể chấp nhận, đo từ điểm khôi phục cuối đến lúc xảy ra sự cố.
- **RTO (Recovery Time Objective):** Thời gian tối đa mong muốn để dịch vụ hoạt động lại sau khi bắt đầu sự cố/được phát hiện theo thỏa thuận SLO/DR.

Ví dụ minh họa: backup PostgreSQL mỗi 6 giờ nhưng không có WAL archiving, trong trường hợp xấu có thể mất gần **6 giờ dữ liệu**. Nếu yêu cầu **RPO 15 phút**, lịch đó không đủ; cân nhắc continuous archiving/PITR hoặc cơ chế backup của database có khả năng phục hồi gần thời điểm sự cố.

Nếu backup lấy 1 giờ, chuyển đến vùng DR 30 phút và restore + kiểm thử ứng dụng mất 2 giờ, cần tính cả việc truy cập khóa giải mã, mạng, resource provisioning và dependency khi đánh giá RTO. Không suy luận RTO chỉ từ tốc độ giải nén một file.

### 2.2. Tính nhất quán của dữ liệu

| Kiểu bản sao | Định nghĩa | Ví dụ |
| --- | --- | --- |
| **Crash-consistent** | Tương đương ổ đĩa tại thời điểm máy dừng đột ngột | Snapshot volume khi ứng dụng còn ghi |
| **Filesystem-consistent** | Dữ liệu/filesystem đã được đồng bộ theo cơ chế phù hợp | Flush/freeze ở thời điểm snapshot |
| **Application-consistent** | Ứng dụng/database đảm bảo trạng thái có thể phục hồi hợp lệ | PostgreSQL pg_dump hoặc cơ chế base backup + WAL đúng quy trình |
| **Cross-volume consistent** | Nhiều volume được chụp ở cùng mốc nhất quán | Database data/WAL nằm trên các volume khác nhau; cần group snapshot hoặc phối hợp ứng dụng |

Một bản **tar** của volume đang bị ghi liên tục có thể chứa các file ở nhiều thời điểm khác nhau. Một CSI VolumeSnapshot không mặc nhiên gọi API database để flush transaction. Nếu dữ liệu nhiều volume, việc snapshot từng volume riêng lẻ không bảo đảm có cùng giao dịch nhất quán.

## 3. Bản đồ dữ liệu cần được bảo vệ

Trước khi lập lịch backup, lập inventory theo workload, mức nhạy cảm và chủ sở hữu.

~~~mermaid
flowchart LR
    A["Workload container / Pod"] --> B["Docker volume / PVC / CSI"]
    A --> C["Database / object storage bên ngoài"]
    A --> D["ConfigMap, Secret, deployment metadata"]
    B --> E["Snapshot và backup job"]
    C --> E
    D --> E
    E --> F["Backup repository được bảo vệ<br/>mã hóa, ACL, retention"]
    F --> G["Khu vực phục hồi biệt lập"]
    G --> H["Kiểm tra dữ liệu, schema, app và access"]
~~~

| Dữ liệu | Cần giữ những gì? | Chú ý bảo mật |
| --- | --- | --- |
| **Docker named volume/bind mount** | Nội dung và metadata cần cho khôi phục | Không nhầm volume container test với volume production |
| **Kubernetes PVC/PV** | Dữ liệu, StorageClass/CSI/restore parameters | Snapshot CRD không thay bản sao ngoài backend |
| **Database** | Dữ liệu nhất quán, schema, WAL/binlog, cấu hình backup | Chọn phương thức database-aware |
| **Object storage** | Objects, version/delete markers, bucket policy, lifecycle | IAM, object lock/versioning, khóa mã hóa |
| **Kubernetes resource manifests** | Deployment/StatefulSet/Service, NetworkPolicy, PVC template, RBAC cần thiết | Có thể tái tạo qua GitOps; không coi cluster backup thay thế Git |
| **Secrets và certificates** | Khóa giải mã, token cần khôi phục, tài liệu quản trị quyền | Sao lưu bí mật đòi mức bảo vệ đặc biệt, không đưa vào repository công khai |
| **Image và artifact** | Image digest, manifest, signature, SBOM/provenance, registry metadata quan trọng | Dùng registry/retention và khả năng kéo lại artifact đã duyệt |
| **Etcd/control plane** | Cluster metadata theo quy trình quản trị cluster | Không chứa mọi dữ liệu PV, có thể chứa Secrets nếu không mã hóa đúng |
| **Backup catalog** | ID, version, thời gian, hash, nơi lưu, tình trạng khóa, trạng thái thử restore | Catalog là tài sản quan trọng, cần chống sửa/xóa trái phép |

**Không nhất thiết sao lưu cache dùng để tái tạo.** Phân loại thông tin có thể dựng lại (container image, dependency cache) và dữ liệu độc nhất (database, tệp upload, khóa riêng có quản trị) để ưu tiên RPO/RTO, chi phí và retention.

### 3.1. Các tình huống đe dọa

1. **Ransomware hoặc tài khoản bị chiếm:** Kẻ tấn công vừa mã hóa volume, vừa xóa backup repository nếu quyền quá rộng.
2. **Insider/automation lỗi:** Job dọn dẹp chạy nhầm bucket hoặc xóa snapshot có policy Delete.
3. **Rò rỉ dữ liệu:** Người có quyền đọc backup có thể lấy database, Secret, bản sao file cấu hình và thông tin cá nhân.
4. **Tampering/supply chain:** Archive backup bị thay nội dung hoặc metadata, dẫn đến khôi phục một dữ liệu/mã độc không tin cậy.
5. **Key loss:** Backup mã hóa vẫn tồn tại nhưng tổ chức mất khóa KMS hoặc không còn quyền decrypt ở vùng DR.
6. **Storage outage:** Snapshot và volume cùng nằm trên hạ tầng đang mất khả dụng.
7. **Backup logic không đầy đủ:** Chỉ sao lưu PVC nhưng thiếu WAL, schema, bucket uploads hoặc manifest khiến ứng dụng không khôi phục đúng.
8. **Exfiltration qua restore:** Dữ liệu production bị giải mã trong namespace test có quyền truy cập rộng, tạo bản sao nhạy cảm ngoài phạm vi.

Phòng vệ phải bao trùm **cả đường tạo bản sao, nơi lưu và đường phục hồi**, không chỉ một lệnh backup.

## 4. Thiết kế lớp bảo vệ: 3-2-1-1-0 và miền lỗi

Quy tắc **3-2-1** thường được dùng làm điểm khởi đầu: có **3 bản dữ liệu**, trên **2 loại phương tiện/miền lưu trữ** thích hợp, và **1 bản offsite**. Biến thể **3-2-1-1-0** bổ sung **ít nhất 1 bản offline/immutable/air-gapped** theo mô hình tổ chức, và mục tiêu **0 lỗi được phát hiện qua kiểm chứng định kỳ**. Đây là định hướng thiết kế, không phải bảo đảm tuyệt đối; backup thực tế còn phụ thuộc RPO/RTO, loại dữ liệu và quy định.

**Ví dụ kiến trúc:**

~~~mermaid
flowchart LR
    P["Production: database/PVC"] --> S["Snapshot nhanh trong primary storage"]
    P --> B["Backup job / database-aware export"]
    B --> R["Backup repository riêng tài khoản/quyền"]
    R --> O["Immutable / Object Lock / offsite copy"]
    R --> T["Restore drill ở môi trường cô lập"]
    O --> T
    K["KMS / key recovery governance"] --> R
    K --> O
    AUD["Monitoring + audit không do job backup kiểm soát"] --> B
    AUD --> R
    AUD --> O
~~~

### 4.1. Lựa chọn theo mức ưu tiên

| Mục tiêu | Cách triển khai khả thi | Điều cần xác minh |
| --- | --- | --- |
| Restore nhanh do lỗi thao tác | Snapshot định kỳ cùng vùng | Có đúng mốc và trạng thái app nhất quán? |
| Chịu mất storage backend | Backup độc lập ở vùng/tài khoản khác | Có thể tải và giải mã khi primary mất? |
| Chịu ransomware/credential compromise | Retention immutable/WORM, phân quyền xóa riêng | Job bị chiếm có xóa/sửa backup cũ không? |
| Khôi phục tới thời điểm gần sự cố | Base backup + WAL/PITR của database | Chuỗi WAL liên tục, kiểm chứng timeline/LSN |
| Tuân thủ retention và xóa dữ liệu | Lifecycle có phân loại, legal hold, hạn lưu | WORM có xung đột yêu cầu xóa dữ liệu không? |
| Chống mất khóa mã hóa | Quản trị khóa riêng, phân quyền và kế hoạch key recovery | Quyền decrypt có tồn tại tại DR đúng thời điểm? |

**Cần tránh:** Đẩy backup vào cùng volume đang sao lưu, chỉ đồng bộ một bản không có version, lưu private key giải mã ngay cạnh ciphertext với cùng quyền, hoặc cho job backup quyền xóa mọi object/snapshot.

### 4.2. Quyền kiểm soát miền lỗi

- Khác **node** chưa chắc khác **availability zone**.
- Khác **bucket** trong cùng tài khoản chưa chắc khác miền IAM; một token admin có thể xóa cả hai.
- Khác **region** chưa chắc chống xóa chủ đích nếu cùng quyền KMS và root account.
- Snapshot được đánh dấu **Retain** chưa chắc đã được sao chép ra khỏi storage backend.
- Object Lock/WORM cần chọn retention mode, lifecycle, legal hold và quyền quản trị phù hợp; không gọi một bucket “immutable” chỉ vì bật versioning.

Quy tắc thực hành: thử nghiệm với role của backup job, rồi xác minh role đó **không** được thay đổi hoặc xóa bản sao cũ nằm trong kỳ bảo vệ. Chỉ thực hiện trên dữ liệu thử nghiệm.

## 5. Phân quyền backup và restore theo nguyên tắc ít quyền nhất

### 5.1. Phân chia vai trò

| Vai trò | Nên được phép | Không nên được phép |
| --- | --- | --- |
| **Ứng dụng** | Đọc/ghi dữ liệu nghiệp vụ trong volume của mình | Đọc hoặc xóa backup repository; sửa policy lưu giữ |
| **Backup writer** | Đọc nguồn được giao, ghi backup mới theo prefix/job | Xóa backup cũ, sửa retention, đọc mọi project |
| **Backup restore operator** | Đọc/giải mã bản sao được chọn, restore vào đích được phê duyệt | Sửa chính sách immutable, ghi đè production tùy tiện |
| **Backup policy/retention admin** | Cấu hình chính sách có review và audit | Đọc toàn bộ nội dung dữ liệu nếu không cần |
| **KMS/key admin** | Quản lý vòng đời và chính sách khóa | Tự động có quyền đọc database/backup nếu không cần |
| **Auditor/monitoring** | Xem metadata, kết quả backup/restore, audit log | Xem secret hoặc tải bản sao dữ liệu thô |

Không phải dịch vụ nào cũng hỗ trợ tách quyền hoàn toàn; trong những trường hợp đó, cần bổ sung cơ chế duyệt, separate accounts, immutable retention hoặc break-glass để tránh một danh tính kiểm soát mọi bước.

### 5.2. Quyền trên ba lớp phải cùng đúng

1. **Trong container/Pod:** UID/GID, rootless, capabilities, readOnly mount, SELinux/AppArmor và các quyền đọc source.
2. **Trên storage/registry:** Quyền PVC/CSI/backend snapshot, filesystem ACL, object storage IAM/RBAC, prefix/bucket policies.
3. **Đối với khóa mã hóa:** Ai được encrypt, decrypt, rotate, disable/delete KMS key; backup được mã hóa bằng key nào và cách phục hồi key tại DR.

Ví dụ, đặt **volumeMount.readOnly: true** giúp job không ghi vào source volume qua mount đó, nhưng **không** tự ngăn một ServiceAccount có quyền patch/delete PVC/VolumeSnapshot thông qua Kubernetes API. Ngược lại, role chỉ có quyền create snapshot vẫn có thể tạo snapshot từ dữ liệu nhạy cảm nếu RBAC cho phép và backend không tách tenant đúng.

### 5.3. Đừng sửa lỗi permission bằng chmod 777

Một ứng dụng backup cần đọc volume dưới UID khác với ứng dụng chính. Cách đúng là phân quyền source có chủ đích (UID/GID, fsGroup/ACL, CSI access mode) hoặc dùng cơ chế snapshot/database API. **chmod -R 777** sẽ mở quyền đọc/ghi cho nhiều process hơn, trái mục tiêu sao lưu an toàn.

Trên Kubernetes, **fsGroup** có thể giúp quyền truy cập volume tùy CSI driver và FSGroupPolicy; nó không đảm bảo mọi backend tự động thay ownership theo mong đợi. Kiểm tra quyền thực tế trên Pod test và dùng đúng SecurityContext thay vì cho Pod privileged.

### 5.4. Tách danh tính runtime và backup

Không cho application ServiceAccount quyền tạo **VolumeSnapshot** hoặc đọc tất cả Secret chỉ vì ứng dụng cần được backup. Backup controller/job có identity riêng, chỉ được thao tác tài nguyên trong namespace/nhãn/phạm vi được quản lý. Với cloud workload identity, gắn policy bucket/KMS theo identity của backup job chứ không cấp quyền admin cho node instance role.

## 6. Mã hóa, toàn vẹn và bảo vệ metadata

### 6.1. Mã hóa trên đường truyền và khi lưu

- **In transit:** Dùng HTTPS/TLS hoặc kênh được bảo mật khi gửi archive, snapshot export, object copy. Xác minh hostname và CA.
- **At rest:** Dùng encryption của storage backend/KMS và/hoặc client-side encryption theo mức yêu cầu.
- **Client-side encryption:** Có thể bảo vệ bản sao khỏi người chỉ có quyền đọc storage nhưng làm tăng phụ thuộc vào quy trình quản lý key/decrypt.
- **Envelope encryption/KMS:** Phải bảo đảm quyền dùng key bị giới hạn; chính sách lưu key và bản backup cần tương thích thời hạn retention.
- **Restore test:** Kiểm tra cả quyền đọc backup, quyền **decrypt**, khả năng tải key, và khả năng khôi phục trong vùng/tài khoản khác.

**Không** lưu cùng một file backup mã hóa với passphrase plaintext trong chung thư mục, chung CI log hoặc repository. Đặc biệt tránh truyền passphrase trong tham số CLI dễ lộ qua process listing/log. Dùng secret manager, file descriptor hoặc phương thức của công cụ được phê duyệt.

### 6.2. Checksum và xác thực nội dung

Checksum như **SHA-256** giúp phát hiện thay đổi ngoài dự kiến khi có một digest chuẩn được bảo vệ. Tuy nhiên, nếu kẻ tấn công có thể thay **cả archive lẫn file checksum**, phép so sánh vẫn “PASS”. Với dữ liệu quan trọng, lưu manifest/hash ở nơi phân quyền riêng, dùng chữ ký số/attestation hoặc cơ chế kiểm soát tính toàn vẹn của kho.

Một manifest backup tối thiểu nên ghi:

| Trường | Mục đích |
| --- | --- |
| **backupId / createdAt** | Phân biệt phiên và thời điểm |
| **source workload / volume / database** | Truy vết đúng nguồn |
| **application version / image digest** | Phục hồi đúng phiên bản ứng dụng |
| **schema version / database engine version** | Kiểm tra tương thích |
| **backup type / consistency mode** | Biết bản crash-consistent hay application-consistent |
| **checksum / size / object version** | Đối chiếu khi đọc và tải |
| **encryption key ID / algorithm** | Kế hoạch giải mã và quyền KMS |
| **retention / immutable-until** | Hạn giữ và giới hạn xóa |
| **restore drill ID / result** | Bằng chứng bản sao đã phục hồi được |

**Rà soát PII:** Tên file, database name, bucket prefix, tên khách hàng trong backup manifest cũng có thể nhạy cảm; cấp quyền xem metadata theo nhu cầu.

## 7. Lab A — Docker named volume: backup và restore vào volume mới

Lab dùng **BusyBox** và chuỗi đánh dấu không bí mật, không database thật. Nó chứng minh cách lấy bản sao từ một named volume rồi phục hồi vào một volume khác mà **không ghi đè** dữ liệu nguồn.

**Điều kiện:** Docker Engine/CLI trên Linux hoặc Docker Desktop hỗ trợ bind mount đến thư mục đang làm việc, Bash, quyền tạo volume và tải image **busybox:1.36**. Làm việc trong một thư mục lab riêng trên filesystem người dùng. Không dùng thư mục chứa dữ liệu production hoặc file secret.

### 7.1. Chuẩn bị tài nguyên được đặt tên

~~~bash
# Chạy trong thư mục lab mới và do chính bạn sở hữu.
mkdir -p "$PWD/backup-lab-008"
docker volume create lab008-source
docker volume create lab008-restore

# Viết duy nhất dữ liệu test vào source volume.
docker run --rm \
  --mount type=volume,source=lab008-source,target=/data \
  --network none \
  busybox:1.36 sh -ec '
    printf "SECURE_STORAGE_LAB_008\n" > /data/marker.txt
    printf "version=1\n" > /data/app.conf
    sync
  '

# Kiểm tra nguồn trước khi backup.
docker run --rm \
  --mount type=volume,source=lab008-source,target=/data,readonly \
  --network none busybox:1.36 \
  sh -ec 'cat /data/marker.txt; cat /data/app.conf'
~~~

**Kỳ vọng:** Có hai file chứa giá trị giả. Không có credential thật nào được đưa vào volume. **readonly** áp dụng cho source mount của container đọc/backup, không có nghĩa các container khác đang dùng volume không thể tiếp tục ghi.

### 7.2. Tạo archive từ source volume chỉ đọc

~~~bash
docker run --rm \
  --network none \
  --mount type=volume,source=lab008-source,target=/data,readonly \
  --mount "type=bind,source=$PWD/backup-lab-008,target=/out" \
  busybox:1.36 \
  sh -ec 'tar -C /data -czf /out/volume.tar.gz .'

# Trên host, xác minh archive đã được tạo và không rỗng.
test -s "$PWD/backup-lab-008/volume.tar.gz"
sha256sum "$PWD/backup-lab-008/volume.tar.gz"
~~~

Archive nằm trên host của lab và vẫn chưa phải backup đủ an toàn để dùng production: chưa có offsite copy, chưa mã hóa, chưa có kiểm soát quyền đọc, retention hay tính nhất quán ứng dụng.

**Lưu ý:** Lệnh tar lấy trạng thái filesystem trong lúc đọc, không tự dừng container khác đang ghi source. Nếu nguồn là database đang hoạt động, cách này có thể tạo bản sao không nhất quán. Chỉ dùng trực tiếp khi dữ liệu đã được quiesce hoặc có cơ chế snapshot/database-aware phù hợp.

### 7.3. Kiểm tra archive trước restore

~~~bash
# Liệt kê nội dung thay vì giải nén một archive chưa được kiểm chứng.
docker run --rm \
  --network none \
  --mount "type=bind,source=$PWD/backup-lab-008,target=/in,readonly" \
  busybox:1.36 \
  tar -tzf /in/volume.tar.gz
~~~

Kết quả nên có **./marker.txt** và **./app.conf**. Với backup nhận từ nguồn không tin cậy, cần kiểm tra **đường dẫn tuyệt đối, ../ traversal, symlink, hardlink, quyền file và device node** trước khi giải nén. Không giải nén với quyền root vào filesystem host hay namespace production từ một archive không được xác minh. Trong lab, archive do chính bước trước tạo và chỉ chứa hai file đơn giản.

### 7.4. Phục hồi vào volume mới

~~~bash
# lab008-restore là volume mới, trống, chỉ dùng cho lab.
docker run --rm \
  --network none \
  --mount type=volume,source=lab008-restore,target=/restore \
  --mount "type=bind,source=$PWD/backup-lab-008,target=/in,readonly" \
  busybox:1.36 \
  sh -ec 'tar -C /restore -xzf /in/volume.tar.gz'

# Kiểm tra bằng container CHỈ ĐỌC trên volume vừa phục hồi.
docker run --rm \
  --network none \
  --mount type=volume,source=lab008-restore,target=/restored,readonly \
  busybox:1.36 \
  sh -ec '
    test "$(cat /restored/marker.txt)" = "SECURE_STORAGE_LAB_008"
    test "$(cat /restored/app.conf)" = "version=1"
    echo "PASS: restored content"
  '
~~~

**Kỳ vọng:** In **PASS: restored content**. Restore được thực hiện vào một volume khác, không ghi đè source. Đây là nền tảng của **isolated restore drill**: kiểm chứng bản sao trước khi quyết định cutover ứng dụng.

### 7.5. Kiểm thử quyền và toàn vẹn

~~~bash
# Container đọc backup không được ghi vào source volume.
docker run --rm \
  --network none \
  --mount type=volume,source=lab008-source,target=/data,readonly \
  busybox:1.36 \
  sh -c 'echo should-fail > /data/modified.txt'

# Container đọc archive không được sửa file trong bind mount readonly.
docker run --rm \
  --network none \
  --mount "type=bind,source=$PWD/backup-lab-008,target=/in,readonly" \
  busybox:1.36 \
  sh -c 'touch /in/should-not-exist'
~~~

Hai lệnh trên **được kỳ vọng FAIL** do read-only filesystem. Nếu thành công, cần kiểm tra lại mount options và runtime. Khi muốn ghi nhận tự động, bọc bằng **if ...; then FAIL; else PASS; fi**; đừng coi job thành công chỉ vì một lệnh test không có kiểm tra exit code.

Kiểm tra loại mount và mode:

~~~bash
docker volume inspect lab008-source
docker volume inspect lab008-restore

# Container nguồn read-only ở bước trước đã kết thúc;
# tạo một container tạm chỉ đọc nếu cần kiểm tra Mounts.
docker run --rm \
  --mount type=volume,source=lab008-source,target=/data,readonly \
  --network none busybox:1.36 \
  sh -c 'cat /proc/self/mountinfo'
~~~

**Quan sát cần ghi:** Volume nguồn khác volume restore; giá trị file khớp; container backup chỉ có quyền đọc nguồn, quyền ghi chỉ cấp cho thư mục output. **SHA-256 ở host** là bằng chứng bit-level cho archive nếu giữ hash độc lập. Với backup production, còn phải kiểm tra owner/mode/ACL, cấu trúc dữ liệu, khả năng ứng dụng khởi động và quyền decrypt.

### 7.6. Thu hồi đúng tài nguyên lab

~~~bash
# Chỉ khi chắc chắn hai volume do lab tạo và không còn cần.
docker volume rm lab008-source lab008-restore

# File volume.tar.gz vẫn nằm trong thư mục backup-lab-008 trên host.
# Chỉ tự xóa file/thư mục đó sau khi xác nhận đúng path lab
# và đã giữ lại bằng chứng cần thiết.
~~~

Không dùng **docker volume prune** hay xóa cả thư mục cha để dọn một lab. Nếu volume còn được container sử dụng, Docker có thể từ chối xóa; phải xác minh container liên quan thay vì ép dọn dữ liệu không thuộc quyền sở hữu.

## 8. Backup nhất quán cho database: không chỉ tar một thư mục đang ghi

### 8.1. Vì sao database cần cách tiếp cận riêng?

Database như PostgreSQL/MySQL có buffer, WAL/redo log, transaction và nhiều file liên quan. Sao chép các file đang bị thay đổi bằng **tar** trong lúc database ghi có thể thu được dữ liệu ở những mốc không đồng bộ. Snapshot block-level thường phản ánh trạng thái giống crash tại một thời điểm; database có thể recovery sau crash nếu đầy đủ log, nhưng không nên suy luận snapshot luôn đủ điều kiện ứng dụng.

Với PostgreSQL, các lựa chọn phổ biến:

| Phương thức | Dùng cho | Ranh giới |
| --- | --- | --- |
| **pg_dump -Fc** | Backup logic một database ở snapshot giao dịch nhất quán | Không bao gồm toàn bộ cluster globals/role; restore có thời gian và chi phí |
| **pg_dumpall --globals-only** | Role, tablespace hoặc metadata cluster phù hợp | Cần quyền phù hợp; file có thể nhạy cảm |
| **Base backup + WAL archive** | Physical backup, point-in-time recovery | Cần cấu hình WAL liên tục, timeline, retention, khóa và version engine |
| **Storage snapshot được quiesce** | Phục hồi nhanh ở cấp volume | Cần tính nhất quán nhiều volume và quy trình database đúng |
| **Managed database backup/PITR** | Dịch vụ DB do cloud quản lý | Theo provider; đánh giá region, IAM, retention, restore drills |

### 8.2. Ví dụ logic backup PostgreSQL trong container

**Ví dụ có điều kiện:** Giả sử một container PostgreSQL test đã được tạo tên **pg-lab-008**, có database **appdb** và Unix user **postgres** được quyền pg_dump. Không dùng trên production khi chưa có quy trình, quyền và dung lượng backup. Container này không được tạo bởi bài lab trước; đây là ví dụ cú pháp cho môi trường Postgres test đã có.

~~~bash
# Trên host test: ghi một bản pg_dump dạng custom archive.
# Lưu ý tệp backup thô có thể chứa dữ liệu nhạy cảm.
docker exec -u postgres pg-lab-008 \
  pg_dump -U postgres -d appdb -Fc \
  > "$PWD/appdb-008.dump"

# Chỉ xác minh tệp tồn tại và có nội dung.
test -s "$PWD/appdb-008.dump"

# Trên host có pg_restore CLI tương thích phiên bản:
pg_restore --list "$PWD/appdb-008.dump"
~~~

**Lưu ý bảo mật:**

- Tệp **appdb-008.dump** thô phải được bảo vệ hoặc mã hóa ngay, không đưa lên Git hay CI artifact công khai.
- Ví dụ dựa vào local trust/peer authentication của container test; với DB thực, cấp credential tối thiểu qua secret manager, dùng TLS tới database và không in mật khẩu.
- **pg_dump** cần quyền đọc các object liên quan; dùng role được duyệt. Cơ chế snapshot của pg_dump giúp các table có trạng thái transaction nhất quán theo phạm vi dump, nhưng không bao gồm thay đổi ngoài database như file upload trong object store.
- **pg_dump -Fc** không tự đảm bảo PITR, không thay thế WAL archiving và không backup toàn bộ role/global object nếu cần.
- Muốn restore đúng, kiểm tra version tương thích của **pg_restore/PostgreSQL**, extension, user/role, quyền, schema, encoding, locale và dependency.

### 8.3. Phục hồi database vào môi trường cô lập

Với môi trường test đã tạo database **appdb_restore_008** và role được cấp quyền đúng, minh họa một lệnh restore:

~~~bash
# Ví dụ: database đích được tạo riêng, KHÔNG phải database production.
# Lệnh chỉ chạy khi role/extension và database đích đã chuẩn bị hợp lệ.
pg_restore \
  --dbname="postgresql://RESTORE_USER@RESTORE_HOST:5432/appdb_restore_008" \
  --no-owner \
  --no-privileges \
  "$PWD/appdb-008.dump"
~~~

**Không** đưa password vào URI trong terminal/log. Dùng secret manager, file quyền hạn chế hoặc cơ chế xác thực được tổ chức duyệt. Cần hạn quyền mạng từ nơi restore tới DB test. Một restore có thể thực thi các SQL object/extension do dữ liệu dump cung cấp; chỉ restore archive từ nguồn tin cậy và xác minh trước khi mở quyền ngoài.

**Tiêu chí nghiệm thu:** Database test khởi động, schema và số lượng bản ghi/điểm kiểm tra nghiệp vụ đúng, permission/role được review, ứng dụng chạy smoke test, thời gian restore đo được và không có dịch vụ bên ngoài bị gọi ngoài ý muốn.

### 8.4. Khi cần phối hợp nhiều dịch vụ

Ví dụ ứng dụng lưu metadata trong PostgreSQL nhưng file upload nằm ở object storage. Backup DB lúc 10:00 và bucket lúc 10:15 có thể tạo các tham chiếu không khớp (DB trỏ file chưa có hoặc bucket chứa file mới không có record). Cần mốc khôi phục có quản lý, versioning object, log sự kiện hoặc cơ chế quiesce theo kiến trúc ứng dụng.

**Bản sao nhất quán theo ứng dụng** có thể cần: pause writes, drain queue, flush transaction, chụp nhiều nguồn cùng mốc, resume traffic và ghi **recovery marker** trong catalog. Việc dừng app cần cân bằng SLO; hệ thống lớn có thể dùng cơ chế backup nóng chuyên dụng thay vì downtime dài.

## 9. Kubernetes: hiểu PVC, VolumeSnapshot và backup controller

### 9.1. Ba cấp dữ liệu khác nhau

- **PVC/PV:** Abstraction cho dung lượng mà Pod mount; PV có thể sống lâu hơn Pod, tùy reclaim policy.
- **VolumeSnapshot:** Kubernetes API resource yêu cầu chụp một PVC qua CSI driver, thường thuộc namespace của PVC. **VolumeSnapshotContent** là tài nguyên cấp cluster tương ứng với snapshot thực ở storage backend.
- **Backup controller** (ví dụ công cụ backup Kubernetes như Velero hoặc giải pháp doanh nghiệp): Điều phối backup resource metadata, snapshot, file-level backup, chuyển dữ liệu tới storage khác, retention và restore. Hỗ trợ phụ thuộc phiên bản/cấu hình.

**VolumeSnapshot** dùng API **snapshot.storage.k8s.io/v1** khi CSI snapshot API được cài; các CRD **không** tự tồn tại trên mọi cluster. CSI driver, snapshot-controller, csi-snapshotter và một **VolumeSnapshotClass** phù hợp phải hoạt động. **Không thấy VolumeSnapshotClass** không phải lý do tự cài CRD/controller vào cluster production trong một lab.

### 9.2. Trạng thái và cơ chế xóa

Một VolumeSnapshot sau tạo sẽ có trạng thái **readyToUse** khi backend xử lý xong. Tham chiếu tới snapshot chưa sẵn sàng có thể khiến PVC restore chờ. **DeletionPolicy** của VolumeSnapshotClass/VolumeSnapshotContent quyết định khi xóa resource điều khiển thì snapshot backend bị xóa theo (**Delete**) hay giữ lại (**Retain**).

**Retain không tự nghĩa là immutable** và không đưa snapshot tới vùng khác. Nếu một namespace lab bị xóa nhưng VolumeSnapshotContent hoặc snapshot storage bị giữ lại, vẫn có thể phát sinh dung lượng/chi phí và cần quy trình dọn thủ công có quyền phù hợp.

### 9.3. RBAC và bảo mật metadata

Một tài khoản có quyền **create VolumeSnapshot** đối với PVC chứa bí mật có thể làm phát sinh bản sao nhạy cảm. Một tài khoản có quyền **create PVC từ snapshot** và mount PVC đó có thể lấy dữ liệu nếu cơ chế storage/tenant không giới hạn. Phải review:

1. Quyền create/get/list/delete các resource **volumesnapshots** thuộc group **snapshot.storage.k8s.io**.
2. Quyền đọc/tạo/sửa PVC, tạo Pod để mount PVC, xem Secrets và dùng StorageClass.
3. Quyền backend cloud CSI snapshot và IAM của CSI controller.
4. Quyền giải mã storage encryption key và khả năng restore xuyên namespace/cluster.
5. Admission policy bảo đảm project/tenant không tùy tiện chuyển dữ liệu vào vùng kém tin cậy.

**Không cấp backup job quyền cluster-admin chỉ vì cần sao lưu một namespace.** Nếu công cụ đòi cluster-scope quyền, rà soát đúng resource và quyền bắt buộc theo tài liệu, giới hạn identity và thời gian hoạt động.

## 10. Lab B — Kubernetes CSI VolumeSnapshot và PVC phục hồi

Lab này **chỉ chạy khi cluster test đã có CSI snapshot hỗ trợ**. Nếu không có, hãy thực hiện phần kiểm tra preflight rồi ghi **BLOCKED_BY_CLUSTER_PREREQUISITE**, không cố cài controller hoặc cấp cluster-admin để làm cho bài lab chạy.

### 10.1. Preflight (chỉ đọc)

~~~bash
kubectl api-resources | grep -i volumesnapshot

kubectl get volumesnapshotclass

kubectl get storageclass

kubectl get csidriver
~~~

Xác định **StorageClass** có driver hỗ trợ snapshot và **VolumeSnapshotClass** trỏ đúng CSI driver. Nhận diện **deletionPolicy** trước khi tạo snapshot. Nếu bạn không có quyền list toàn cluster, yêu cầu admin cung cấp cấu hình đã được phê duyệt; không tự leo thang quyền.

**Giả định lab:** Một StorageClass và VolumeSnapshotClass đã được quản trị cung cấp, hỗ trợ dynamic volume provisioning, snapshot và restore. Trong manifest, thay **REPLACE_WITH_SNAPSHOT_STORAGECLASS** và **REPLACE_WITH_SNAPSHOTCLASS** bằng tên thật. Cần PVC source đã **Bound** trước khi tạo VolumeSnapshot.

### 10.2. Tạo namespace và PVC chỉ cho lab

~~~bash
kubectl create namespace backup-lab-008
~~~

Lưu YAML sau thành **pvc-source-008.yaml** ở thư mục thực hành của bạn:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: source-pvc-008
  namespace: backup-lab-008
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: REPLACE_WITH_SNAPSHOT_STORAGECLASS
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: writer-008
  namespace: backup-lab-008
spec:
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
      command: ["sleep", "3600"]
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
        claimName: source-pvc-008
~~~

~~~bash
kubectl apply -f pvc-source-008.yaml
kubectl -n backup-lab-008 get pvc
kubectl -n backup-lab-008 wait --for=condition=Ready \
  pod/writer-008 --timeout=120s

# Chỉ tạo dữ liệu giả, đồng bộ trước khi snapshot.
kubectl -n backup-lab-008 exec writer-008 -- \
  sh -ec 'printf "RESTORE_MARKER_008\n" > /data/marker.txt; sync; cat /data/marker.txt'
~~~

**Nếu Pod không ghi được vào PVC:** Kiểm tra **fsGroup**, quyền filesystem và CSIDriver FSGroupPolicy. Không chạy privileged hoặc **chmod -R 777** trên volume không rõ nguồn gốc. Dừng lab nếu backend không hỗ trợ cách cấp quyền test đã thiết kế.

### 10.3. Tạo snapshot tại mốc có chủ đích

Đảm bảo writer không thực hiện thay đổi mới trong lúc snapshot. Với file marker đơn giản đã được sync, ví dụ sau minh họa mốc. Với database thật phải dùng quiesce/hook/database-aware backup; sync không tạo application consistency cho mọi workload.

Lưu **snapshot-008.yaml**:

~~~yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: source-snapshot-008
  namespace: backup-lab-008
spec:
  volumeSnapshotClassName: REPLACE_WITH_SNAPSHOTCLASS
  source:
    persistentVolumeClaimName: source-pvc-008
~~~

~~~bash
kubectl apply -f snapshot-008.yaml

# Xác minh trạng thái thực tế, không suy luận snapshot đã sẵn sàng ngay.
kubectl -n backup-lab-008 get volumesnapshot source-snapshot-008 -o yaml

kubectl -n backup-lab-008 describe volumesnapshot source-snapshot-008
~~~

Chỉ tiếp tục khi **status.readyToUse: true** và không có lỗi. Mốc này thể hiện snapshot đã sẵn sàng được backend báo, không tự khẳng định snapshot được lưu ở vùng độc lập hoặc có khả năng chống xóa.

### 10.4. Tạo khác biệt sau mốc snapshot

~~~bash
# Ghi tệp sau khi snapshot ready, chỉ lên source volume.
kubectl -n backup-lab-008 exec writer-008 -- \
  sh -ec 'printf "after-snapshot\n" > /data/after.txt; sync'
~~~

Điều này tạo một phép thử quan trọng: volume phục hồi từ snapshot trước đó nên chứa **marker.txt** nhưng **không** có **after.txt**.

### 10.5. Phục hồi snapshot sang PVC mới

Lưu **pvc-restore-008.yaml**:

~~~yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: restored-pvc-008
  namespace: backup-lab-008
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: REPLACE_WITH_SNAPSHOT_STORAGECLASS
  dataSource:
    name: source-snapshot-008
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
  resources:
    requests:
      storage: 1Gi
---
apiVersion: v1
kind: Pod
metadata:
  name: reader-008
  namespace: backup-lab-008
spec:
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
      command: ["sleep", "3600"]
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      volumeMounts:
        - name: restore
          mountPath: /restored
          readOnly: true
  volumes:
    - name: restore
      persistentVolumeClaim:
        claimName: restored-pvc-008
~~~

~~~bash
kubectl apply -f pvc-restore-008.yaml
kubectl -n backup-lab-008 get pvc restored-pvc-008

kubectl -n backup-lab-008 wait --for=condition=Ready \
  pod/reader-008 --timeout=120s

# Positive test: marker có ở mốc snapshot.
kubectl -n backup-lab-008 exec reader-008 -- \
  sh -ec 'test "$(cat /restored/marker.txt)" = "RESTORE_MARKER_008"; echo "PASS: marker restored"'

# Negative test: file sinh sau snapshot không có trong bản phục hồi.
kubectl -n backup-lab-008 exec reader-008 -- \
  sh -ec 'test ! -e /restored/after.txt; echo "PASS: point-in-time snapshot"'

# Negative test: volumeMount chỉ đọc, không được tạo file.
kubectl -n backup-lab-008 exec reader-008 -- \
  sh -c 'touch /restored/forbidden.txt'
~~~

**Kỳ vọng:** Hai phép kiểm tra đầu **PASS**, lệnh cuối **FAIL** (read-only filesystem/permission). Nếu snapshot/PVC chưa sẵn sàng thì không được tính thành lỗi bảo mật; kiểm tra sự kiện CSI, StorageClass, quota và quyền. Nếu tệp **after.txt** xuất hiện, phải xác minh mốc snapshot, thời gian thực thi và dữ liệu nguồn; đừng cho phép một backup không đúng mốc đi vào production.

**Giới hạn của bài lab:** Tính nhất quán của file nhỏ đã flush không đại diện cho database nhiều giao dịch. Snapshot backend có thể có chi phí lưu lâu và phụ thuộc hạ tầng nguồn.

### 10.6. Kiểm tra quyền rồi cleanup

~~~bash
kubectl -n backup-lab-008 get \
  pod,pvc,volumesnapshot

kubectl -n backup-lab-008 describe volumesnapshot source-snapshot-008

# Chỉ sau khi xác nhận namespace này thuộc riêng bài lab:
kubectl delete namespace backup-lab-008
~~~

**Cảnh báo quan trọng:** Trước khi xóa namespace, xem **VolumeSnapshotClass.deletionPolicy**, **PersistentVolume reclaimPolicy** và trạng thái tài nguyên backend. Nếu snapshot có **Retain**, xóa resource trong namespace chưa chắc đã xóa snapshot lưu trữ; cần người quản trị storage xử lý theo chính sách và bảo toàn bằng chứng cần thiết. Không tự xóa **VolumeSnapshotContent** cấp cluster hoặc snapshot không thuộc quyền sở hữu.

## 11. Backup Kubernetes ngoài snapshot: metadata, Secrets và phạm vi cluster

### 11.1. Restore một ứng dụng cần nhiều hơn PVC

Ứng dụng triển khai dưới dạng StatefulSet có thể cần:

- Namespace, Service, StatefulSet/Deployment, PVC templates và StorageClass phù hợp.
- ConfigMap và Secret đúng phiên bản; image digest và cấu hình registry pull.
- ServiceAccount, RBAC, NetworkPolicy, Pod Security/admission policies.
- Các dịch vụ phụ trợ: object bucket, queue, external database, PKI và DNS.
- Version tương thích của CSI driver, API Kubernetes, database schema và application image.

Đừng đồng nhất **“PVC đã restore”** với **“ứng dụng đã phục hồi”**. Khi chạy ở cluster DR, cần kiểm tra access control, network policy, secret rotation và endpoint ngoài trước khi mở traffic.

### 11.2. Velero hoặc backup operator

Các sản phẩm backup Kubernetes có thể lưu Kubernetes resource metadata cùng dữ liệu volume bằng CSI snapshot, file-system backup hoặc data mover. Khả năng khác nhau theo phiên bản, driver và cấu hình. Ví dụ ở Velero hiện đại, tích hợp CSI snapshots đã được đưa vào thành phần Velero thay vì luôn yêu cầu plugin CSI riêng; tuy nhiên điều này **không** đảm bảo mọi snapshot đã được chuyển sang object storage độc lập.

Đánh giá trước khi triển khai:

1. Dữ liệu volume được snapshot tại backend hay thực sự được copy sang backup repository khác miền lỗi?
2. Backup metadata chứa Secret không, có mã hóa và RBAC đúng không?
3. Đã thử restore trên cluster mới, version/CSI driver khác hay chưa?
4. Backup job có quyền cluster-scope nào, có thể xóa bản sao cũ không?
5. Retention, backup location, object lock và KMS có phù hợp DR không?
6. Khi snapshot nguồn bị xóa hoặc backend mất, còn cách restore hay không?

### 11.3. Backup etcd khác backup PVC

Với cluster tự vận hành, snapshot **etcd** là biện pháp bảo vệ trạng thái control plane, nhưng **không chứa toàn bộ byte dữ liệu của PVC** nằm ở storage backend. Etcd có thể chứa Secret hoặc thông tin tài nguyên nhạy cảm, vì vậy bản snapshot etcd cần mã hóa và hạn quyền đặc biệt. Trên managed Kubernetes, phương thức backup control plane do nhà cung cấp hỗ trợ có thể khác, cần áp dụng quy trình chính thức.

Không hướng dẫn chạy lệnh **etcdctl snapshot restore** trên control plane production trong lab này; thao tác đó có thể ảnh hưởng cả cluster và cần runbook DR riêng.

## 12. Tự động hóa backup có kiểm soát và bằng chứng quan sát

### 12.1. Thiết kế pipeline backup

~~~mermaid
flowchart TD
    S["Scheduler / event"] --> PRE["Preflight: nguồn, quota, key, retention"]
    PRE --> CONS["Quiesce / database-aware consistency"]
    CONS --> COPY["Backup/snapshot → repository"]
    COPY --> ENC["Encrypt, hash, catalog"]
    ENC --> VERIFY["Read-back verify và kiểm tra completion"]
    VERIFY --> RET["Immutable retention / offsite copy"]
    RET --> TEST["Restore test định kỳ cách ly"]
    TEST --> AUD["Audit, cảnh báo, báo cáo RPO/RTO"]
~~~

Mỗi bước cần fail-safe, ghi trạng thái và kiểm soát quyền:

- Nếu backup job thất bại giữa chừng, không đánh dấu **SUCCESS** chỉ vì file đích xuất hiện; dùng cơ chế commit/manifest “complete” sau kiểm tra.
- Không ghi password/key/contents của Secret trong log CI hoặc Kubernetes Event.
- Giới hạn concurrency để không có hai job backup đè cùng tên object; dùng backup ID bất biến.
- Có timeout, retry có backoff và phân biệt lỗi tạm thời với lỗi permission/key.
- Với dữ liệu đang dùng, có hook pre/post thực hiện đúng app consistency; không để ứng dụng ở trạng thái tạm dừng mãi nếu job fail.
- Kết quả phải được gửi tới hệ thống giám sát có quyền riêng, không phụ thuộc cùng storage với backup.

### 12.2. Mẫu lịch và chỉ số cần theo dõi

| Metric / trường | Vì sao cần | Ví dụ điều kiện cảnh báo |
| --- | --- | --- |
| **lastSuccessfulBackupAt** | Biết mốc dữ liệu mới nhất | Không có bản đủ mới để đạt RPO |
| **backupDuration / bytes** | Dự báo thời gian và dung lượng | Tăng bất thường, job chưa hoàn thành |
| **backupIntegrityCheck** | Archive checksum/verify thành công | Hash không khớp hoặc manifest sai |
| **backupStorageCapacity** | Tránh đầy repository | Dung lượng vượt ngưỡng đã duyệt |
| **replication/offsite lag** | Bảo vệ DR khác miền lỗi | Chưa copy bản mới nhất đúng hạn |
| **immutableRetentionStatus** | Chống xóa/sửa bản cũ | Policy WORM bị thay đổi |
| **KMS decrypt success/failure** | Khả năng giải mã tại thời điểm phục hồi | Khóa bị disable/mất quyền |
| **lastRestoreDrill / restoreDuration** | Kiểm chứng khả năng restore và RTO | Quá hạn drill hoặc restore vượt RTO |
| **unauthorizedDeleteAttempts** | Phát hiện tấn công hoặc cấu hình sai | Nhiều yêu cầu delete từ role lạ |

**Theo dõi cả thất bại của hệ thống backup.** Một pipeline có thể im lặng nếu scheduler mất quyền tạo Job hoặc node backup không khởi động; alert dựa trên **thời điểm thành công cuối**, không chỉ kiểm tra error log của job đã chạy.

### 12.3. CronJob Kubernetes: nguyên tắc, không tự cấp quyền rộng

Nếu dùng Kubernetes CronJob để backup, cần bảo đảm:

- **concurrencyPolicy: Forbid** hoặc một cơ chế khóa phù hợp khi không cho phép chồng phiên.
- **backoffLimit**, **activeDeadlineSeconds**, history limits và cleanup có chủ đích.
- ServiceAccount riêng và Role/RoleBinding tối thiểu; không mount token API nếu job chỉ đọc file và upload bằng workload identity khác.
- Không cấp hostPath, privileged, Docker socket chỉ để đọc volume.
- Output được mã hóa, truyền đến repository có quyền append-only/immutable.
- Nếu backup job cần đọc PVC RWO đang được Pod khác dùng, xem khả năng attach/mount trên node; không tự giả định RWO cho phép đồng thời mọi Pod ở node khác.
- Có cơ chế backup thành công phụ thuộc app quiesce và catalog, không chỉ trạng thái Pod Job Completed.

Ví dụ **fragment** cấu hình Job/CronJob cần review, không phải YAML backup hoàn chỉnh:

~~~yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: safe-backup-schedule-example
spec:
  schedule: "0 */6 * * *"
  timeZone: "Etc/UTC"
  concurrencyPolicy: Forbid
  startingDeadlineSeconds: 600
  successfulJobsHistoryLimit: 2
  failedJobsHistoryLimit: 3
  jobTemplate:
    spec:
      backoffLimit: 2
      activeDeadlineSeconds: 3600
      template:
        spec:
          restartPolicy: Never
          automountServiceAccountToken: false
          containers:
            - name: backup
              image: registry.example.com/backup-agent@sha256:REPLACE_WITH_VERIFIED_DIGEST
              command: ["/backup-entrypoint"]
~~~

**Không áp dụng nguyên xi**: image/entrypoint, workload identity, storage volumes, quyền backup repo, KMS, consistency hooks và metrics chưa được điền. Các thuộc tính này tùy tổ chức; **timeZone** cần phiên bản Kubernetes hỗ trợ. Lịch ví dụ 6 giờ **không** phù hợp mọi RPO.

## 13. Quy trình phục hồi an toàn, không làm tăng phạm vi lộ dữ liệu

Một restore production đúng phải coi bản sao là **dữ liệu nhạy cảm** và là **đầu vào có thể bị sửa đổi**.

### 13.1. Runbook restore

1. **Kích hoạt và phê duyệt:** Xác định incident, owner, thời điểm/mốc mục tiêu, mức độ mất dữ liệu cho phép, change record.
2. **Chọn bản sao:** Kiểm tra backup ID, nguồn, timestamp, kiểu nhất quán, trạng thái immutable, object version và chain incremental/WAL cần thiết.
3. **Kiểm tra tính toàn vẹn:** Verify hash/chữ ký/catalog từ trust root khác backup repository; rà soát nguồn archive và artifact.
4. **Cấp quyền có thời hạn:** Tạo restore identity chỉ đọc đúng bản cần dùng và được phép decrypt; không mở quyền liệt kê/tải toàn bộ backup store nếu không cần.
5. **Chuẩn bị đích cô lập:** Namespace/volume/database mới, network egress hạn chế, không tự gửi email/webhook/thanh toán từ dữ liệu phục hồi.
6. **Giải mã và restore:** Dùng công cụ phù hợp engine/version; không ghi đè production trong bước thử; bảo vệ file tạm.
7. **Kiểm tra ứng dụng:** Data/schema/checksum, endpoint, tính toàn vẹn nghiệp vụ, secret/role và log, đối chiếu RPO/RTO.
8. **Chuyển traffic có kiểm soát:** Quarantine nguồn lỗi nếu còn rủi ro; ghi quyết định cutover/rollback.
9. **Dọn dữ liệu tạm:** Thu hồi quyền, xóa bản test theo retention, bảo vệ audit log và giữ bằng chứng incident.
10. **Hậu kiểm:** Đo RPO/RTO thực tế, lỗi thiếu backup và thay đổi kiến trúc/policy.

### 13.2. Sự an toàn của archive

Các archive từ nguồn không tin cậy có thể chứa path traversal, symlink trỏ ra ngoài thư mục đích, file mode setuid hoặc device node. Tài khoản restore có quyền root trên host có thể gây hại nếu giải nén bừa.

- Chỉ restore vào filesystem/volume mới, không dùng path root của host.
- Kiểm tra archive listing, path, symlink, ownership và manifest.
- Dùng công cụ có tùy chọn phòng vệ khi giải nén và hạn quyền process.
- Không chạy script/binary tự động từ bản sao trước khi kiểm tra.
- Với database, không tin rằng một dump SQL là “vô hại”; có thể chứa code procedural, extension hoặc thao tác thay đổi quyền.
- Dùng vùng phục hồi cô lập, không mount host socket/cluster-admin token.

### 13.3. Phục hồi quyền và secrets

Restore database có thể mang theo tài khoản cũ, API token, hash mật khẩu, cấu hình kết nối hoặc quyền role không phù hợp môi trường mới. Một chiến lược an toàn:

1. Giải mã tại nơi chỉ restore operator được phép vào.
2. Không tự gắn production Secrets vào environment test.
3. Rotate credential nghi ngờ đã lộ, giới hạn egress và service account.
4. Kiểm tra ACL của volume/files; tránh chmod 777 để “làm cho ứng dụng chạy”.
5. Chạy policy gate trước khi mở mạng ra ngoài.
6. Ghi người đọc/restore bản sao và thời hạn cho phép truy cập.

## 14. Kịch bản sự cố: backup bị xóa, ransomware hoặc mất khóa

### 14.1. Khi bị xóa cả dữ liệu gốc và backup cùng tài khoản

**Tình huống:** Một CI role có quyền quá rộng vô tình hoặc cố tình xóa volume chính và bucket chứa backup.

**Xử lý:**

1. Cô lập credential/role gây lỗi, khóa quyền delete và giữ audit log.
2. Xác định object versions, snapshot state, immutable/offsite copies và mốc khôi phục an toàn.
3. Khôi phục từ bản nằm ngoài cùng miền quyền/rủi ro; không mặc định versioning đủ nếu attacker có quyền xóa version.
4. Verify backup và đưa vào môi trường cô lập để kiểm tra app.
5. Rotate credentials, sửa phân quyền backup writer theo append-only, policy WORM và cảnh báo delete.
6. Tập diễn tập lại tình huống trên dữ liệu test để chứng minh vai trò ứng dụng/CI không thể xóa bản cũ.

### 14.2. Khi nghi dữ liệu trong backup đã bị mã hóa bởi ransomware

Không chọn bản backup mới nhất một cách tự động. Xác định thời điểm mã độc xuất hiện và mốc sạch trước đó qua log, kiểm tra file, checksum, image digest và hoạt động runtime. Khôi phục trên môi trường cách ly, scan và kiểm thử nghiệp vụ. Nếu restore vào hệ thống vẫn còn lỗ hổng, ransomware có thể tái diễn.

### 14.3. Khi KMS key không còn dùng được

Backup vẫn có thể đúng byte nhưng không thể giải mã. Rà soát nguyên nhân key disabled/deleted, IAM policy, region, key alias/rotation, external key store và plan recovery. Không tìm cách phá mã; phối hợp key owner, secret management và backup operator theo quy trình. Vì vậy diễn tập khôi phục phải kiểm tra **quyền decrypt và key availability**, không chỉ khả năng liệt kê object.

### 14.4. Khi snapshot bị xóa hoặc không còn khả dụng

Xác định **VolumeSnapshotContent**, DeletionPolicy, snapshot ID thực tại backend và account/region đang chứa snapshot. Nếu underlying snapshot đã bị xóa, YAML VolumeSnapshot cũ không tự tái tạo dữ liệu. Phải sử dụng backup khác nguồn/miền lỗi hoặc phương án DR dự phòng. Chú ý chi phí retention với snapshot Retain và thủ tục dọn orphan snapshot có audit.

## 15. Checklist vận hành bảo vệ bản sao

### Thiết kế và inventory

- [ ] Liệt kê nguồn dữ liệu, PVC/volume/database/object store, owner và độ nhạy cảm.
- [ ] Xác định RPO/RTO, retention, legal hold và thời gian tối đa có thể mất dịch vụ.
- [ ] Phân biệt snapshot, replication và backup offsite; có ít nhất một bản độc lập khỏi miền lỗi chính.
- [ ] Với database, đã chọn quy trình nhất quán và WAL/binlog/transaction log phù hợp.
- [ ] Đã inventory các resource Kubernetes, schema, Secret, config, image digest cần phục hồi cùng dữ liệu.

### Quyền và mã hóa

- [ ] App không được đọc/xóa backup repository.
- [ ] Backup writer chỉ có quyền đọc nguồn cần thiết và ghi bản sao mới; quyền xóa/retention được tách.
- [ ] Restore operator chỉ được đọc/decrypt bản sao được duyệt, bằng identity có thời hạn.
- [ ] KMS key có owner, policy, backup/recovery plan và kiểm thử ở môi trường DR.
- [ ] Truyền backup qua TLS, mã hóa at rest phù hợp, không log secrets hoặc passphrase.
- [ ] Metadata/catalog cũng được bảo vệ và lưu tách khỏi đường tấn công chung.
- [ ] Có immutable retention/backup offsite phù hợp, quyền quản trị object lock được kiểm soát.

### Tính đúng và phục hồi

- [ ] Bản backup có ID, timestamp, version, checksum, consistency mode và trạng thái complete.
- [ ] Phép thử archive listing và integrity check PASS trước khi restore.
- [ ] Đã restore vào volume/database/namespace mới, không ghi đè nguồn.
- [ ] Đã đối chiếu dữ liệu, permission, schema, application smoke test và log.
- [ ] Restore drill được lên lịch và đo RPO/RTO thực tế.
- [ ] Khi dùng CSI snapshot, biết driver, VolumeSnapshotClass, readyToUse, DeletionPolicy và miền lưu snapshot.
- [ ] Có kế hoạch rollback, cleanup bản test và thu hồi quyền phục hồi sau diễn tập.

### Vận hành và xử lý sự cố

- [ ] Backup schedule có cảnh báo khi không có bản mới đúng RPO.
- [ ] Có giám sát dung lượng, tình trạng offsite copy, KMS, integrity và restore drill.
- [ ] Có audit create/read/delete/export backup và thay đổi retention/key policy.
- [ ] Có runbook ransomware, mất backup store, cluster outage và khóa giải mã bị mất quyền.
- [ ] Đã thử least-privilege negative test với identity **không được phép xóa** bản sao cũ.
- [ ] Ngoại lệ retention/restore quyền cao có owner, thời hạn và phê duyệt.

## 16. Bài tập tổng hợp và tiêu chí nghiệm thu

**Tình huống:** Một dịch vụ ecommerce chạy Kubernetes có PostgreSQL lưu giao dịch, object storage lưu hóa đơn, PVC chứa file tạm. Team hiện chỉ snapshot PVC mỗi ngày và lưu một bản trong cùng storage account. CI có quyền xóa toàn bộ snapshot; application ServiceAccount có quyền đọc nhiều Secret. Bộ phận kinh doanh yêu cầu **RPO 30 phút, RTO 2 giờ**.

**Hãy thiết kế giải pháp:**

1. Lập bảng dữ liệu cần giữ và phân biệt nguồn nào có thể dựng lại từ image/Git, nguồn nào là dữ liệu độc nhất.
2. Đề xuất backup PostgreSQL có consistency và WAL/PITR đáp ứng RPO 30 phút; nêu cách đo và kiểm thử.
3. Thiết kế versioning/backup object storage nhất quán với metadata DB; chỉ ra rủi ro mismatch.
4. Chọn snapshot cho restore nhanh và backup offsite/immutable để chống mất storage account.
5. Tách ít nhất bốn vai trò: app, backup writer, retention admin, restore operator; chỉ rõ IAM/KMS quyền cần và quyền không được có.
6. Thiết kế một quy trình restore vào namespace/cluster staging, kiểm tra application và chứng minh RTO 2 giờ.
7. Viết negative tests cho “CI không thể xóa immutable backup”, “app không thể tải backup”, “restore không tự gửi request production”.
8. Đề xuất dashboard và alert theo last successful backup, offsite lag, restore drill và key access.

### Bảng nghiệm thu

| Tiêu chí | Bằng chứng cần nộp |
| --- | --- |
| Khớp RPO/RTO | Lịch/kiến trúc và số liệu diễn tập phục hồi |
| Tính nhất quán | Mốc dữ liệu DB+object/PVC và phương pháp kiểm tra |
| Backup độc lập | Vị trí, miền quyền và retention của bản offsite/immutable |
| Least privilege | Ma trận IAM/RBAC/KMS và kết quả negative test |
| Bảo mật dữ liệu | Mã hóa, audit, không lộ secret trong CI/log |
| Có thể restore | Bản sao phục hồi trên môi trường mới, smoke test PASS |
| Chống xóa và tampering | Checksum/chữ ký/manifest và policy ngăn xóa |
| Sẵn sàng ứng phó | Runbook incident, key recovery và rollback |

### Câu hỏi tự kiểm tra

1. Vì sao snapshot cùng storage backend chưa chắc là phương án backup an toàn trước thảm họa?
2. Replication theo thời gian thực có ngăn dữ liệu bị xóa nhầm được nhân bản sang vùng khác không?
3. Tại sao một job **tar** đang chạy trên volume PostgreSQL không phải là cách mặc định để backup nhất quán?
4. Vì sao **status.readyToUse: true** của Kubernetes VolumeSnapshot không chứng minh bản sao đã được đưa offsite?
5. Role backup writer có nên được quyền **delete object versions** hoặc **sửa retention** không? Vì sao?
6. Vì sao checksum lưu cùng bucket với archive và có cùng quyền sửa không đủ để chống tampering?
7. Điều gì xảy ra khi backup vẫn còn nhưng KMS key đã bị xóa hoặc quyền decrypt bị thu hồi?
8. Trong lab Docker, tại sao restore sang **lab008-restore** tốt hơn giải nén ngay vào volume nguồn?
9. Vì sao có một file **pg_dump -Fc** chưa đủ cho yêu cầu PITR tới từng phút?
10. Khi phục hồi vào cluster test, vì sao phải giới hạn network egress và xử lý Secrets/role được mang từ production?

## 17. Nguồn kỹ thuật và ghi nhớ

**Tài liệu tham khảo chính thức:**

- Docker — Volumes: https://docs.docker.com/engine/storage/volumes/
- Kubernetes — Volume Snapshots: https://kubernetes.io/docs/concepts/storage/volume-snapshots/
- Kubernetes — Persistent Volumes (restore PVC from snapshot): https://kubernetes.io/docs/concepts/storage/persistent-volumes/
- Kubernetes CSI — Snapshot & Restore: https://kubernetes-csi.github.io/docs/snapshot-restore-feature.html
- Velero — CSI snapshot support (đối chiếu phiên bản): https://velero.io/docs/
- PostgreSQL — Backup and Restore: https://www.postgresql.org/docs/current/backup.html

**Ghi nhớ:**

- **Snapshot để phục hồi nhanh không tự thay backup độc lập có kiểm soát quyền.** Khi mất cùng storage account hoặc quyền admin bị chiếm, snapshot cũng có thể bị ảnh hưởng.
- **RPO và RTO phải đo bằng diễn tập restore**, không suy từ lịch cron hoặc thông báo job thành công.
- **Dữ liệu bản sao nhạy cảm như dữ liệu gốc**, phải áp dụng least privilege, mã hóa, quản lý khóa, immutable retention và audit.
- **Database cần tính nhất quán**, cả trong một database lẫn với các file/object ngoài database.
- **Chỉ restore từ bản sao được xác minh vào môi trường cô lập trước**, đối chiếu tính toàn vẹn, quyền, schema, ứng dụng và khả năng rollback.
- **Backup khả dụng là backup có thể giải mã và khôi phục**, kể cả khi production và vùng lưu trữ ban đầu không còn sẵn sàng.
