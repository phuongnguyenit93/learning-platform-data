# Kiểm tra tính toàn vẹn và diễn tập phục hồi định kỳ trên Alibaba Cloud

## 1. Mục tiêu học tập và bối cảnh

Một hệ thống có lịch backup hằng ngày không nhất thiết phục hồi được khi xảy ra sự cố. Backup có thể báo `Succeeded` nhưng tệp bị thiếu, bản sao lưu không chứa transaction log cần thiết, mật khẩu hoặc KMS key giải mã không còn sử dụng được, cơ sở dữ liệu khôi phục không nhất quán với object trên OSS, hay ứng dụng Java/Spring Boot không khởi động được vì thiếu cấu hình. Đến lúc cần khôi phục, những vấn đề này mới lộ ra thì **RTO** và **RPO** đã có nguy cơ bị vi phạm.

**Kiểm tra tính toàn vẹn backup** là xác minh dữ liệu được lưu đủ, không bị hỏng, có thể đọc/giải mã, có tính nhất quán cần thiết và phù hợp với nghiệp vụ. **Diễn tập phục hồi định kỳ** là chủ động dựng lại hệ thống hoặc dữ liệu từ bản backup trong môi trường có kiểm soát, đo thời gian, xác thực kết quả và cải tiến runbook.

Bài thuộc chương **Sao lưu và khôi phục** của module `CLOUD_PROVIDERS_ALIBABA`. Mô-đun này hướng tới xây dựng và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, IAM, VPC, ECS, OSS, database đến container, serverless, giám sát, bảo mật và kiểm soát chi phí. Bài học kết nối các năng lực đó trong một **quy trình kiểm chứng khả năng phục hồi**, thay vì chỉ hướng dẫn bật một lịch sao lưu.

Sau bài học, người học có thể:

1. Phân biệt backup, snapshot, replication, high availability và disaster recovery; chỉ ra vì sao chúng không thay thế hoàn toàn cho nhau.
2. Xác định RPO/RTO, phạm vi dữ liệu, consistency boundary và mức ưu tiên khôi phục theo nghiệp vụ.
3. Thiết kế kiểm tra đa lớp: backup job/metadata → checksum → khả năng restore → database consistency → đối soát nghiệp vụ → phục hồi ứng dụng.
4. Chọn phương án kiểm thử phù hợp cho ECS, Cloud Backup, ApsaraDB RDS, OSS và các workload chạy trong ACK.
5. Lập runbook diễn tập restore vào **môi trường cô lập**, thu thập bằng chứng, đo thời gian và kiểm tra access controls.
6. Tổ chức lịch diễn tập định kỳ, xử lý lỗi, quản lý chi phí và cải tiến sau diễn tập hoặc incident.

**Tình huống xuyên suốt:** `order-api` là Spring Boot service chạy trong Alibaba Cloud Container Service for Kubernetes (ACK), sử dụng ApsaraDB RDS for MySQL, object trong OSS và một số dữ liệu/configuration trên ECS. Nhóm phải chứng minh có thể phục hồi giao dịch đặt hàng mà không làm ảnh hưởng production. Các số liệu và mục tiêu trong bài là **ví dụ minh họa**, không phải cam kết SLA của Alibaba Cloud.

## 2. Backup tồn tại không đồng nghĩa phục hồi thành công

| Khái niệm | Mục đích | Vì sao chưa đủ nếu đứng một mình? |
| --- | --- | --- |
| **Backup** | Lưu dữ liệu ở một hoặc nhiều thời điểm để có thể phục hồi | Có thể hết hạn, bị hỏng, mất key, thiếu dependency |
| **Snapshot** | Ghi lại trạng thái một volume/disk tại một thời điểm | Có thể chỉ crash-consistent và không gồm dữ liệu trên dịch vụ khác |
| **Replication** | Tạo bản sao dữ liệu gần thời gian thực sang bản sao/region khác | Lỗi xóa, ransomware hoặc ghi sai có thể được nhân bản |
| **High availability (HA)** | Giữ dịch vụ tiếp tục chạy khi một thành phần lỗi | HA không đưa dữ liệu đã xóa/sửa sai trở về thời điểm trước |
| **Disaster recovery (DR)** | Khôi phục năng lực phục vụ theo RTO/RPO khi hệ thống gặp thảm họa | Cần dữ liệu, compute, identity, network, DNS và diễn tập |
| **Restore test** | Kiểm chứng backup có thể dùng để phục hồi | Một bài test đơn lẻ không chứng minh mọi thời điểm và kịch bản đều an toàn |

Ví dụ RDS chạy HA có thể tự chuyển primary khi node lỗi, nhưng nếu một lệnh ứng dụng xóa nhầm 10.000 đơn hàng thì thao tác xóa có thể được sao chép tới node còn lại. Để quay về một thời điểm trước thao tác, cần **backup và khả năng phục hồi theo thời điểm** phù hợp, sau đó đối soát các giao dịch cần giữ lại.

Tương tự, OSS versioning giúp giữ phiên bản object trước khi bị ghi đè hoặc đánh dấu xóa, nhưng không tự bảo đảm toàn bộ nghiệp vụ có thể chạy lại nếu metadata đơn hàng trong RDS bị mất. Khả năng khôi phục cuối cùng là thuộc tính của **cả hệ thống**, không chỉ của một dịch vụ.

## 3. Ba mục tiêu: RPO, RTO và tính đúng sau phục hồi

### 3.1. RPO: cho phép mất tối đa bao nhiêu dữ liệu?

**Recovery Point Objective (RPO)** là mức mất dữ liệu tối đa chấp nhận được, thường biểu diễn bằng thời gian. Nếu RPO là 15 phút, doanh nghiệp đặt mục tiêu sau thảm họa có thể phục hồi dữ liệu gần sự cố với mức mất không quá 15 phút theo phạm vi đã định nghĩa.

Ví dụ:

```text
Sự cố bắt đầu:                14:00 UTC
Giao dịch cuối được ghi:      13:59 UTC
Điểm khôi phục khả dụng:      13:55 UTC
Khoảng dữ liệu có nguy cơ mất: 4 phút (13:55 → 13:59)
RPO mục tiêu:                 15 phút
```

Trong ví dụ, mức mất được ước 4 phút nên đạt RPO mục tiêu 15 phút **nếu xác minh dữ liệu thực tế phù hợp**. Không chỉ lấy timestamp snapshot rồi mặc định tất cả transaction trước đó có trong bản backup; cần kiểm tra transaction log/consistency và dữ liệu cuối cùng.

### 3.2. RTO: phục hồi trong bao lâu?

**Recovery Time Objective (RTO)** là giới hạn thời gian từ khi bắt đầu mất khả năng phục vụ đến khi dịch vụ trở lại mức hoạt động đã thỏa thuận. Nếu RTO là 60 phút, không chỉ tính thời gian restore database: phải tính cả chuẩn bị môi trường, khôi phục network/identity, cấu hình ứng dụng, DNS/traffic cutover và kiểm chứng.

```text
Ảnh hưởng khách hàng bắt đầu:  14:00 UTC
Restore job chạy:              14:07 → 14:30 UTC
Ứng dụng + kiểm thử xong:       14:48 UTC
RTO quan sát:                  48 phút
RTO mục tiêu:                  60 phút
```

Ví dụ trên đạt RTO mục tiêu 60 phút nếu dịch vụ thực sự phục vụ được tại 14:48Z. Không lấy `restore job completed at 14:30` làm mốc recovered khi database đã phục hồi nhưng API vẫn không thể xử lý đơn hàng.

### 3.3. Mục tiêu về tính đúng

Khôi phục đúng không chỉ là đạt RPO và RTO. Cần thêm những tiêu chí như:

- Không thiếu cấu trúc bảng, index, constraint hoặc dữ liệu tham chiếu quan trọng.
- Tổng số đơn hàng, tổng tiền, trạng thái thanh toán và luồng hoàn tiền **nhất quán theo mốc phục hồi**.
- File đính kèm và metadata tham chiếu trên OSS tương ứng với dữ liệu RDS.
- Credential, certificate và KMS key dùng được nhưng **không mở quyền quá rộng**.
- Ứng dụng đúng version tương thích schema, ghi log và export metrics bình thường.
- Khôi phục không làm rò rỉ dữ liệu thật sang môi trường diễn tập ít bảo mật hơn.

## 4. Tổ chức backup theo failure domain và consistency boundary

```mermaid
flowchart TB
    A[Client / ALB] --> B[Spring Boot trên ACK]
    B --> C[(RDS MySQL: orders)]
    B --> D[(OSS: attachments)]
    B --> E[(Cache / Queue)]
    F[Git / IaC / ACR] --> B
    G[RAM / KMS / Secrets] --> B
    C --> H[Data backup + log backup / PITR]
    D --> I[Versioning / backup / replication]
    E --> J[Recovery plan theo nghiệp vụ]
    F --> K[Manifest, image, config được version hóa]
    G --> L[Role, secret, key recovery process]
    H --> M[Isolated restore environment]
    I --> M
    J --> M
    K --> M
    L --> M
    M --> N[Integrity + business tests + RPO/RTO]
```

Một hệ thống phải xác định **consistency boundary**: tập dữ liệu nào cần nhất quán với nhau ở cùng một mốc. Snapshot volume ECS lúc 13:55 và PITR RDS lúc 14:00 có thể không cùng trạng thái nghiệp vụ. Nếu API đã ghi metadata vào RDS nhưng object OSS chưa hoàn tất, bản restore có thể chứa record trỏ tới object không tồn tại.

Thiết kế theo ưu tiên:

1. Liệt kê **system of record** cho từng nghiệp vụ: orders trong RDS, hóa đơn trong OSS, event outbox hoặc queue, trạng thái thanh toán ở hệ thống bên ngoài.
2. Xác định **khung thời gian nhất quán**: có cần cùng một thời điểm, có thể chấp nhận eventual consistency hay có khả năng replay event?
3. Mô tả phương án kết hợp backup giữa các dịch vụ; khi không thể đồng bộ snapshot chính xác, cần **reconciliation và idempotency**.
4. Tách các failure domain: cùng AZ, nhiều AZ, cùng region, nhiều region, cùng account và khác account; sao chép cùng account không phải bảo vệ tối ưu trước mất quyền quản trị account.
5. Tạo phương án cho trường hợp backup mới nhất không sử dụng được: điểm backup trước đó, bản sao ngoài vùng/tài khoản hoặc quy trình phục hồi thay thế.

**Quy tắc 3-2-1** (ba bản sao, hai dạng môi trường lưu trữ, một bản ngoài địa điểm) là nguyên tắc lập kế hoạch phổ biến, không phải yêu cầu mặc định do Alibaba Cloud tự áp. Trên cloud, có thể điều chỉnh thành **bản sao độc lập, quyền quản trị tách biệt và vùng lưu ngoài failure domain chính** theo RPO/RTO và ngân sách của tổ chức.

## 5. Các lớp kiểm tra tính toàn vẹn backup

Kiểm tra nên được xây thành nhiều tầng. Mỗi tầng trả lời một câu hỏi; không nên dừng khi tầng đầu thành công.

| Tầng | Câu hỏi | Bằng chứng |
| --- | --- | --- |
| **L1 — Job metadata** | Backup job có chạy đúng lịch và hoàn thành không? | Job ID, start/end time, trạng thái, log lỗi, điểm backup |
| **L2 — Completeness** | Những resource/file/database cần bảo vệ có mặt không? | Inventory, backup catalog, object count, disk list |
| **L3 — Bit integrity** | Bytes khi đọc lại có khớp với bản gốc đáng tin không? | SHA-256/checksum, size, object/version ID |
| **L4 — Restorability** | Có tạo được disk, file, database hoặc instance mới từ bản backup không? | Restore job, mounted filesystem, DB kết nối được |
| **L5 — Data consistency** | Database table/constraint/transaction, file tham chiếu có nhất quán không? | Query kiểm chứng, consistency checks, đối soát |
| **L6 — Application correctness** | Ứng dụng khởi động và giao dịch nghiệp vụ chạy được không? | Smoke tests, integration tests, synthetic transactions |
| **L7 — Recoverability objective** | Hệ thống đạt RPO, RTO và chính sách truy cập không? | Timeline, last known transaction, metrics, sign-off |

Một backup job `Success` chỉ cho thấy bước **L1** đã đạt theo cơ chế của dịch vụ. Restore test đúng nghĩa phải ít nhất kiểm tra L4–L6. Đối với hệ thống thanh toán hoặc dữ liệu có yêu cầu kiểm toán, cần cả đối soát nghiệp vụ và kiểm tra nguồn sự thật bên ngoài hệ thống.

### 5.1. Kiểm tra checksum và những giới hạn

Checksum giúp phát hiện truyền/tải/lưu dữ liệu bị lỗi. Với tệp có **manifest được tạo từ nguồn tin cậy trước khi xảy ra sự cố**, có thể so SHA-256 tệp sau khôi phục:

```bash
# Ví dụ trên máy Linux trong môi trường kiểm thử.
sha256sum ./source/inventory.json
sha256sum ./restored/inventory.json

# Nếu đã lưu trusted manifest đúng thời điểm backup:
cd ./restored
sha256sum -c ../trusted-manifest.sha256
```

Để lệnh `sha256sum -c` hữu ích, manifest phải chứa checksum và **đường dẫn tương ứng** với file khôi phục, được tạo ở thời điểm chuẩn và lưu/bảo vệ riêng. Không tạo lại cả manifest lẫn hash từ tệp vừa khôi phục rồi coi hai giá trị khớp là bằng chứng bản sao phản ánh dữ liệu gốc.

Với OSS, dịch vụ hỗ trợ kiểm tra CRC-64 theo ECMA-182 thông qua header `x-oss-hash-crc64ecma` khi metadata phù hợp. CRC-64 hữu ích để kiểm tra **tính toàn vẹn truyền dữ liệu**, nhưng **không phải cơ chế xác thực mật mã chống kẻ tấn công cố ý sửa nội dung**. Nếu cần phát hiện giả mạo, sử dụng checksum mật mã, chữ ký/manifest đáng tin và quyền truy cập/audit theo yêu cầu. Một số object cũ hoặc multipart upload trong điều kiện cụ thể có thể không có CRC64 như mong đợi; phải kiểm tra metadata thực tế.

### 5.2. Tính nhất quán ứng dụng khác tính toàn vẹn byte

Một backup có hash đúng vẫn có thể chứa database đang ở trạng thái logic không phù hợp. Ví dụ:

- Tệp metadata được lưu sau khi transaction DB hoàn tất, nhưng bản backup OSS là trước transaction.
- Snapshot disk xảy ra trong khi database buffer chưa flush, khiến restore phải chạy crash recovery hoặc không thể phục hồi ở trạng thái yêu cầu.
- Cơ sở dữ liệu và queue bị phục hồi tại hai thời điểm khác nhau, làm event được xử lý trùng hoặc bỏ sót.
- Key/certificate bị xoay sau backup khiến dữ liệu được restore không giải mã/kết nối được.

Vì vậy phải xác định từng nguồn cần **crash-consistent** hay **application-consistent**. Đối với workload DB, dùng cơ chế backup chuyên dụng, quiesce/freeze theo hướng dẫn engine hoặc snapshot group/ứng dụng nhất quán nơi được hỗ trợ; không mặc định snapshot của một disk đơn lẻ đã tạo transaction-consistent backup cho cả hệ thống.

## 6. Lập inventory và chọn điểm khôi phục

Mỗi hệ thống quan trọng cần một danh sách có thể kiểm toán:

| Hạng mục | Ví dụ `order-api` | Nội dung cần ghi |
| --- | --- | --- |
| Database | RDS MySQL orders | Instance ID, engine/version, backup set, log backup/PITR, TTL |
| Compute | ECS helper hoặc ACK node/workload | Disk/snapshot ID, image, manifests, config/volume |
| Object storage | OSS invoice-attachments | Bucket, prefix, versioning, replication và quyền KMS |
| Runtime state | ACK PV, cache, queue | Loại dữ liệu bền vững/khôi phục bằng replay, owner |
| IaC/config | Git, Terraform/ROS, Argo CD | Revision, state backend, secrets, image digests |
| IAM/secrets | RAM/KMS/Secrets Manager | Role trust, key, secret reference, recovery delegation |
| Network | VPC/vSwitch/SG/ALB/DNS | Khả năng dựng lại trong môi trường DR |
| Observability | SLS/ARMS/CloudMonitor/ActionTrail | Alert, audit, bằng chứng và thời hạn lưu |

Khi chọn điểm restore:

1. Xác nhận backup point thật sự nằm trong **retention còn hiệu lực**, job completed và không có cảnh báo lỗi.
2. Với database, xác nhận log backup/PITR hỗ trợ thời điểm mong muốn; không suy luận chỉ từ một bản full backup.
3. Chọn **mốc sạch** trước dữ liệu hỏng/ransomware/sai thao tác; backup mới nhất có thể đã chứa lỗi.
4. Xác định những transaction phát sinh sau mốc sạch có thể cần replay hoặc xử lý thủ công.
5. Nếu khôi phục nhiều dịch vụ, lập kế hoạch consistency và đối soát các mốc.
6. Kiểm tra có đủ key, quyền, network, quota, dung lượng và ngân sách để restore ở region/zone đích.

### 6.1. Lịch định kỳ minh họa

| Hoạt động | Cadence gợi ý | Phạm vi |
| --- | --- | --- |
| Kiểm tra job và cảnh báo thất bại | Hằng ngày hoặc sau mỗi lịch backup | Backup job, điểm gần nhất, thời gian hoàn thành, dung lượng |
| Kiểm tra catalog/retention | Hằng tuần | Các resource bắt buộc, backup bị thiếu/hết hạn, quyền key |
| File restore + checksum | Hằng tháng với mẫu đại diện | OSS, ECS file backup, manifest đã ký |
| RDS PITR restore vào môi trường cô lập | Hằng quý hoặc theo mức quan trọng | Chọn thời điểm, query business invariant, đo thời gian |
| Diễn tập ứng dụng end-to-end | Ít nhất theo chu kỳ rủi ro của hệ thống | RDS + OSS + app + network/identity + smoke tests |
| Diễn tập region/account failure | Theo DR plan của nghiệp vụ | Cross-region backup, quotas, key, DNS/cutover |
| Sau thay đổi lớn | Theo change risk, ví dụ engine upgrade hoặc đổi KMS | Kiểm tra khả năng phục hồi bị ảnh hưởng |

Cadence trên **không phải SLA hoặc chuẩn Alibaba Cloud**. Tổ chức phải định nghĩa tần suất theo giá trị dữ liệu, tần suất thay đổi, RPO/RTO, nghĩa vụ tuân thủ và mức rủi ro chấp nhận.

## 7. Kiểm tra và phục hồi ECS/cloud disk an toàn

Alibaba Cloud ECS hỗ trợ snapshot cho disk; Cloud Backup cũng cung cấp quy trình bảo vệ và phục hồi các loại dữ liệu/workload liên quan. Trong hướng dẫn Alibaba Cloud năm 2026:

- Snapshot disk thông thường là **crash-consistent**: phản ánh dữ liệu đã được ghi xuống disk, không bao gồm dữ liệu chỉ còn trong RAM; workload cần nhất quán cao phải dùng cách tạo snapshot phù hợp.
- Với nhiều disk liên quan, **snapshot-consistent group** có thể bảo vệ tính nhất quán cùng thời điểm theo yêu cầu/tính năng hỗ trợ.
- Cloud Backup có thể tạo backup ECS và cho phép **restore original disk/instance** hoặc **clone new disk/instance** theo loại và trạng thái backup; tên menu/tính năng cụ thể có thể thay đổi theo phiên bản.
- **Rollback disk gốc là thao tác phá hủy trạng thái sau điểm backup** và có các điều kiện như dừng instance khi cần. Để kiểm thử nên ưu tiên **clone/new disk** thay vì rollback production disk.

### 7.1. Runbook test phục hồi cloud disk

1. Chọn snapshot/backup point của **ECS lab**, ghi ID, region, thời điểm, loại disk, encryption và retention.
2. Tạo **disk mới từ snapshot** hoặc dùng Cloud Backup `Clone` vào một ECS test cô lập. Không chọn `Roll Back Disk` cho disk production.
3. Kiểm tra VPC/security group, OS version, filesystem format và quyền mount. Với Linux, nhận dạng disk mới bằng `lsblk`/`blkid`, không đoán tên device sẽ luôn là `/dev/vdb`.
4. Mount ở chế độ read-only nếu mục tiêu là kiểm tra; cẩn thận với filesystem journal replay và volume chứa dữ liệu nhạy cảm.
5. So danh sách file, kích thước, checksum, quyền sở hữu và dữ liệu ứng dụng quan trọng với manifest đã tin cậy.
6. Nếu volume chứa database hoặc nhiều disk phụ thuộc nhau, dùng quy trình engine/database recovery phù hợp, không chỉ mount rồi coi dữ liệu nhất quán.
7. Lưu log test và kết quả, tháo disk an toàn, hủy tài nguyên test sau khi có phê duyệt.

Một ví dụ **đọc-only trên máy test Linux**, chỉ chạy sau khi nhận dạng đúng disk/partition:

```bash
lsblk -f
# Ví dụ duy nhất: /dev/vdb1 đã được xác minh là volume clone.
sudo mkdir -p /mnt/recovery-check
sudo mount -o ro,noload /dev/vdb1 /mnt/recovery-check
find /mnt/recovery-check -maxdepth 2 -type f | head -n 30
sudo umount /mnt/recovery-check
```

Tùy loại filesystem, tùy chọn `noload` không phải lúc nào cũng được hỗ trợ; cần chọn mount flags theo filesystem và phương án tránh journal replay. Không tự động chạy `fsck -y` trên bản sao duy nhất mà chưa có snapshot/clone khác và kế hoạch bảo toàn bằng chứng.

## 8. Kiểm tra PITR cho ApsaraDB RDS for MySQL

**Point-in-time recovery (PITR)** đưa database về một thời điểm đủ điều kiện dựa trên **full/data backup** cộng log backup (ví dụ MySQL binlog). Tài liệu Alibaba Cloud RDS for MySQL xác nhận có thể khôi phục full instance sang **instance mới** từ backup set hoặc thời điểm nằm trong cửa sổ khả dụng. PITR yêu cầu log backup và các điều kiện theo edition/version/storage cụ thể.

> **Quan trọng:** không lấy câu “RDS tự backup” làm bằng chứng PITR được bật và còn giữ dữ liệu đủ xa. Kiểm tra lịch data backup, log backup, retention, thời điểm khôi phục có sẵn và quyền tạo instance mới trên đúng engine/edition.

### 8.1. Diễn tập RDS restore vào instance mới

1. Trên Console RDS chọn đúng region và instance thử nghiệm, vào **Backup and Restoration**.
2. Xác nhận có bản data backup hoàn tất và log backup phù hợp. Kiểm tra **available recovery time range**, không mặc định luôn khôi phục được đúng giờ mong muốn.
3. Ghi `target_time` trong UTC, đã được chọn trước lỗi giả lập; tránh khôi phục sang điểm dữ liệu đã bị hỏng.
4. Chọn restore full data vào **new instance** thay vì tác động source production; đặt VPC/vSwitch, security whitelist, engine/storage/instance type, quyền và các cấu hình cần thiết.
5. Đợi restore job hoàn tất; ghi start/end, kích thước DB, version, instance ID mới và chi phí phát sinh.
6. Kết nối bằng **test credential** trong VPC được cho phép, không mở database public để tiện kiểm thử.
7. Chạy kiểm tra schema, bảng/index, constraint, record count, transaction, foreign keys và business invariants.
8. Khởi động bản `order-api` thử nghiệm có tương thích schema, chạy smoke/integration tests trong môi trường chỉ chứa dữ liệu được cấp quyền.
9. Xác minh mốc giao dịch cuối có thể đọc được, tính RPO thực đo; ghi thời gian đưa API chạy trở lại để đánh giá RTO.
10. Sau khi ký xác nhận, dọn clone RDS, VPC/SG và secret test theo quy trình; không xóa/đổi backup production.

Không giả định việc tạo instance mới miễn phí: clone/restore instance có chi phí compute/storage/network riêng ngay khi được tạo theo cấu hình.

### 8.2. Đối soát bằng SQL

Giả sử có bảng `orders`, `order_items` và `payments` trong một cơ sở dữ liệu thử nghiệm, sử dụng truy vấn **chỉ đọc**:

```sql
-- Kiểm tra số dòng và cửa sổ thời gian theo mốc phục hồi.
SELECT COUNT(*) AS orders_count,
       MIN(created_at) AS first_order,
       MAX(created_at) AS last_order
FROM orders;

-- Số lượng bản ghi theo trạng thái.
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY status;

-- Tìm item không có đơn hàng tương ứng (nếu không bị ràng buộc FK).
SELECT COUNT(*) AS orphan_items
FROM order_items i
LEFT JOIN orders o ON o.id = i.order_id
WHERE o.id IS NULL;

-- So sánh tổng tiền và số giao dịch chỉ khi định nghĩa trạng thái phù hợp.
SELECT COUNT(*) AS payments_count,
       SUM(amount) AS amount_sum
FROM payments
WHERE status = 'COMPLETED';
```

Các tên bảng/cột là **ví dụ schema của bài lab**, không phải cấu trúc mặc định của RDS. `COUNT(*)` đơn giản không chứng minh dữ liệu đúng: bản backup thiếu 200 đơn hàng vẫn có thể trả COUNT thành công. Cần so với **baseline đã ghi trước đó**, ledger/event ID, dữ liệu từ cổng thanh toán hoặc các bất biến nghiệp vụ đã định nghĩa.

Nếu snapshot được tạo từ dữ liệu đang chạy, chỉ so các bản ghi mà về mặt thời gian phải tồn tại **trước điểm backup an toàn**; không so trực tiếp với số bản ghi ở production hiện tại rồi coi chênh lệch là corruption.

### 8.3. Quy tắc khi chạy MySQL CHECK TABLE

Nếu dùng `CHECK TABLE` hoặc kiểm tra tính nhất quán chuyên sâu, phải xét engine, tính năng, dung lượng và tải vì thao tác có thể tạo I/O đáng kể. Chỉ chạy các kiểm tra nặng trên **restored instance cô lập** hoặc trong window được phê duyệt, không tự ý quét toàn bộ DB production. Kiểm tra kết quả cùng log của engine và phương pháp phục hồi chính thức.

## 9. OSS: versioning, CRC64, replication và khôi phục object

OSS có các cơ chế bảo vệ dữ liệu như versioning, server-side encryption, cross-region replication và những chính sách retention/WORM khi được hỗ trợ và bật đúng cách. Chúng giải quyết những mối đe dọa khác nhau.

| Biện pháp | Tác dụng | Không thay thế được |
| --- | --- | --- |
| Versioning | Giữ object version cũ để khôi phục khi ghi đè/xóa nhầm | Backup độc lập khi tài khoản/role bị chiếm và version bị xóa |
| Cross-region replication (CRR) | Có bản sao object ở region khác theo chính sách replication | Bảo vệ tuyệt đối trước delete/corruption được nhân bản |
| Server-side encryption (SSE/KMS) | Bảo vệ dữ liệu at rest | Quyền object hoặc quyền giải mã của kẻ tấn công đã được cấp sai |
| CRC64 | Kiểm tra truyền dữ liệu | Xác thực chống giả mạo có chủ đích |
| Object Lock / WORM | Hạn chế sửa/xóa object trong retention khi cấu hình hỗ trợ | Kiểm tra consistency/khả năng chạy lại của toàn ứng dụng |
| Backup/export sang kho độc lập | Tạo bản sao tách biệt về chính sách/quyền/failure domain | Diễn tập restore, giữ key và kiểm soát lifecycle |

**Lưu ý khả năng hỗ trợ:** chính sách ObjectWorm cấp object đã được Alibaba Cloud mô tả là tính năng **invitation-only** ở tài liệu năm 2026; không coi là mặc định có trên mọi tài khoản. Bucket-level WORM và object-level policy có điều kiện/tính bất biến riêng. Trước khi bật retention không thể đảo ngược, cần xem xét pháp lý, chi phí và cơ chế xóa dữ liệu hết hạn.

### 9.1. Kiểm thử OSS object restoration

1. Tạo object thử có nội dung không nhạy cảm, ghi `bucket`, `key`, `versionId` nếu versioning bật, `Content-Length`, checksum được tạo ở nguồn và thời điểm.
2. Tải bản đã lưu về môi trường test; so size, checksum/manifest đáng tin, metadata, MIME type và quyền truy cập.
3. Thử mô phỏng ghi đè/xóa với **object lab**; chọn version trước đó để khôi phục, không thử trên object production.
4. Nếu có CRR, kiểm tra trạng thái replication và khả năng đọc dữ liệu ở destination region; đo replication lag nếu cần.
5. Với object được mã hóa KMS, thử đọc bằng role test được cấp quyền hợp lệ; xác minh role ngoài phạm vi bị từ chối.
6. Kiểm tra URL/kết nối ứng dụng tới bucket restore và đối soát với record `orders/attachments` trong RDS.

**Không coi ETag là MD5 của object trong mọi trường hợp**: multipart upload và một số cách mã hóa/xử lý làm ETag có ý nghĩa khác. Ưu tiên checksum/manifest riêng cùng CRC64 khi metadata có sẵn và yêu cầu bảo mật phù hợp.

## 10. Phục hồi ứng dụng trên ACK: dữ liệu là chưa đủ

ACK application có thể không tự lưu trạng thái quan trọng ở container image/pod; dữ liệu thường ở RDS/OSS/PersistentVolume, còn cấu hình nằm trong Git/Helm/Kustomize/IaC và secret trong KMS/Secret Manager. Khôi phục chỉ DB mà không dựng lại identity và network vẫn chưa tạo ra hệ thống chạy được.

**Inventory cần có** cho `order-api`:

- Source revision hoặc image digest đã lưu trong Container Registry (ACR) và artifact registry.
- Manifest/Helm chart/Kustomize overlay, ConfigMap, môi trường triển khai, namespace và Service/Ingress/ALB.
- RAM workload identity, secret reference, KMS key/policy, TLS certificates.
- VPC/vSwitch, security group, network policy, private endpoint tới RDS/OSS.
- PersistentVolume/PersistentVolumeClaim nào chứa dữ liệu bắt buộc; backup/restore tương ứng với loại volume.
- Queue/cache state nào có thể rebuild hoặc phải replay từ nguồn bền vững.
- SLS/ARMS/CloudMonitor alert, logs và danh tính người vận hành dùng trong DR.

### 10.1. Khôi phục trong namespace hoặc cluster DR

1. Chuẩn bị cluster/namespace riêng hoặc môi trường DR được phép, cô lập khỏi traffic và tài nguyên production theo chính sách mạng.
2. Provision network/IAM bằng IaC có review; tránh gán cùng credential toàn quyền production cho môi trường drill.
3. Khôi phục RDS mới và object/file/PV cần thiết, xác minh dữ liệu.
4. Deploy đúng application image/config version tương thích, trỏ dependency vào **đích test**.
5. Không cho worker/event consumer chạy nhiệm vụ có side effect thật: khóa email, payment charge, webhook, scheduled jobs hoặc queue production.
6. Chạy health check, smoke tests, contract tests, query/invariant và test tải nhẹ; kiểm tra log/trace.
7. Nếu mục tiêu là DR end-to-end, mô phỏng traffic cutover trong môi trường lab và đo thời điểm có thể chuyển thật khi được phép.
8. Ghi lại thành phần còn thủ công (DNS, secret rotation, route, certificate) và tác động tới RTO.

**Không tự động mang nguyên dữ liệu production nhạy cảm vào môi trường ít quyền.** Nếu cần dữ liệu thật để kiểm chứng, phải có cơ sở sử dụng, masking, phân quyền và retention được phê duyệt. Tốt hơn là dùng dataset lab có checkpoint nghiệp vụ đã biết hoặc restore cô lập với mạng không có egress ngoài ý muốn.

## 11. Runbook diễn tập phục hồi định kỳ

Một runbook phải giúp người trực **không cần tác giả ban đầu vẫn thực hiện được**, không phụ thuộc trí nhớ cá nhân, và có kế hoạch quay lại nếu restore thất bại.

### 11.1. Trước diễn tập (Prepare)

1. Chọn **kịch bản**: xóa nhầm bảng RDS, hỏng ECS disk, mất OSS object, mất zone hoặc mất region.
2. Xác nhận scope, danh sách backup, RPO/RTO, dữ liệu được dùng và tiêu chí thành công.
3. Chỉ định **Drill Lead**, Backup Owner, Restore Operator, Validator, Security Reviewer và Scribe (có thể kiêm nhiệm trong lab nhỏ).
4. Mở change ticket, chuẩn bị bảo vệ dữ liệu và giới hạn chi phí, thời gian/region, tài nguyên lab được phép.
5. Kiểm tra quota, role STS/RAM, cross-account/cross-region permissions, KMS key/secret, storage capacity và network.
6. Chuẩn bị health/business test, trusted checksum manifest và baseline đã ghi trước thời điểm backup.
7. Kiểm tra đồng hồ UTC; xác nhận nguồn log/audit và kế hoạch dọn sau diễn tập.

### 11.2. Trong diễn tập (Execute)

```mermaid
flowchart TD
    A[Chọn kịch bản + mốc sạch] --> B[Kiểm tra backup catalog và quyền]
    B --> C[Tạo môi trường restore cô lập]
    C --> D[Khôi phục RDS/ECS/OSS/PV]
    D --> E{Jobs hoàn tất?}
    E -->|Không| F[Ghi lỗi, phân loại, thử phương án thay thế có duyệt]
    F --> B
    E -->|Có| G[Kiểm tra checksum và DB consistency]
    G --> H{Dữ liệu hợp lệ?}
    H -->|Không| I[Đánh dấu drill thất bại, lưu bằng chứng]
    H -->|Có| J[Dựng app/network/identity]
    J --> K[Smoke + business test + SLO]
    K --> L[Tính RPO/RTO, báo cáo]
```

Nên lưu các mốc `T0...Tn` theo UTC:

| Mốc | Nội dung | Vai trò |
| --- | --- | --- |
| `T0` | Giả lập thời điểm tác động tới khách hàng/ứng dụng | Drill Lead |
| `T1` | Người trực nhận incident/drill, bắt đầu hành động | Scribe |
| `T2` | Chọn điểm backup và xác nhận quyền/consistency | Backup Owner |
| `T3` | Bắt đầu restore RDS/disk/OSS | Restore Operator |
| `T4` | Restore jobs hoàn tất | Restore Operator |
| `T5` | Kiểm tra dữ liệu/manifest và business invariants PASS | Validator |
| `T6` | Ứng dụng sẵn sàng nhận traffic test, synthetic transactions PASS | App Owner |
| `T7` | DR cutover (nếu có trong phạm vi), phục hồi đã xác minh | Drill Lead |

Nếu chỉ kiểm thử data restore chứ không chạy application, **không báo RTO toàn hệ thống**. Ghi rõ `Data Restore Duration` và những bước chưa được diễn tập.

### 11.3. Sau diễn tập (Review)

- Đối chiếu RPO/RTO mục tiêu với số đo, nêu những bước chưa kiểm chứng và mức độ không chắc chắn.
- Tạo danh sách lỗi theo mức ưu tiên: thiếu quyền RAM, key hết hạn, job fail, quota thấp, checksum mismatch, data invariant fail, runbook thiếu bước...
- Chốt action items có owner, deadline, acceptance criteria và bài kiểm thử xác nhận sửa lỗi.
- Lưu evidence, update inventory/manifest và đổi cấu hình IaC/runbook theo quy trình review.
- Dọn clone RDS/ECS, disk, OSS object lab, network, log và role/secret tạm; kiểm tra hóa đơn sau đó.
- Đặt lịch kiểm thử lại những điểm đã thất bại thay vì chờ chu kỳ tiếp theo.

## 12. Mẫu checklist kiểm tra và evidence

### 12.1. Checklist trước khi tuyên bố PASS

- [ ] Backup point đủ mới và nằm trong retention hợp lệ.
- [ ] Không có resource/dataset bắt buộc bị bỏ sót khỏi phạm vi backup.
- [ ] Credential/RAM/KMS còn sử dụng được và đủ quyền tối thiểu.
- [ ] Restore được thực hiện vào môi trường cô lập, không overwrite production.
- [ ] Job complete và dữ liệu restore đọc được.
- [ ] Hash/size/metadata khớp manifest đã tin cậy (nếu áp dụng).
- [ ] Database schema, foreign keys, counts và business invariants đạt.
- [ ] Object OSS và bản ghi RDS tương ứng khớp nhau.
- [ ] Spring Boot/ACK API và dependency có thể khởi động, xử lý test transaction.
- [ ] Queue, batch job, webhook và side effect thật được cô lập.
- [ ] RPO/RTO được tính đúng từ mốc nghiệp vụ, không chỉ từ thời gian job.
- [ ] Kết quả test, lỗi, owner và action items được lưu để review.
- [ ] Các tài nguyên phát sinh phí được dọn sau diễn tập.

### 12.2. Mẫu báo cáo

```text
Drill ID:                DRILL-2026-11-29-01
SERVICE_NAME:            CLOUD_PROVIDERS_ALIBABA
Scenario:                <RDS PITR / ECS disk / OSS object / region loss>
Business service:        order-api
Data owner / Drill lead: <role hoặc nhóm>
Region/source:           <region/account>
Restore destination:     <isolated region/account/VPC>
Backup point IDs:        <IDs, version IDs không nhạy cảm>
Backup start/end (UTC):  <...>
Target clean point (UTC):<...>
RPO objective:           <phút>
RTO objective:           <phút>
Business incident T0:    <UTC>
Restore job T3/T4:       <UTC>
Verified recovery T6/T7:<UTC>
Observed RPO:            <phút, dữ liệu nào thiếu>
Observed RTO:            <phút, gồm bước nào>
Integrity results:       <hash/size/counts/invariants>
Application tests:       <PASS/FAIL và evidence>
Security checks:         <network, RAM, KMS, masking>
Gaps and failures:       <mô tả + bằng chứng>
Action items:            <owner, deadline, acceptance criteria>
Costs and cleanup:       <clone instances, disks, OSS, network>
Overall outcome:         PASS / PARTIAL / FAIL
```

Kết quả `PARTIAL` phù hợp khi file restore PASS nhưng application recovery chưa thực hiện hoặc thiếu bài test cross-region; không tô xanh toàn bộ chỉ vì backup job chạy thành công.

## 13. Bài thực hành tích hợp: RDS + OSS + Spring Boot

**Mục tiêu lab:** chứng minh bản backup tại mốc chọn trước có thể dựng lại dữ liệu đơn hàng và file đính kèm, khởi động ứng dụng test, đồng thời đo RPO/RTO và kiểm tra bảo mật.

### Phần A — Tạo baseline có thể kiểm chứng

1. Trong RDS test tạo một tập `orders`/`order_items` và tài liệu OSS đính kèm **không chứa dữ liệu cá nhân thật**.
2. Sinh một danh sách các order ID và object key, checksum cho một số file đại diện; lưu manifest ở nơi tin cậy **khác** vị trí backup đang kiểm thử.
3. Tạo một mốc business checkpoint (ví dụ order ID cuối được xác nhận, số đơn hàng/total amount).
4. Đảm bảo data backup/log backup RDS và các phiên bản OSS phù hợp đã tồn tại; kiểm tra retention.

### Phần B — Mô phỏng sự cố không phá production

Chọn một trong hai hướng:

- **Tabletop:** giả lập xóa nhầm dữ liệu lúc 14:00Z, chọn điểm PITR 13:55Z, không thực sự xóa gì.
- **Lab cô lập:** tạo dữ liệu thử, chủ động sửa/xóa một object hoặc record chỉ trong môi trường test rồi restore từ mốc đã tạo.

Không chạy `DELETE`/`DROP` trên RDS production để thử phục hồi.

### Phần C — Restore vào môi trường độc lập

1. Restore RDS tới instance test mới từ backup/PITR.
2. Khôi phục OSS objects từ version hoặc backup tương ứng mốc sạch.
3. Xác minh số bản ghi, checksum và tính nhất quán giữa bản ghi metadata với object tồn tại.
4. Triển khai bản `order-api` tương thích trong ACK namespace test; trỏ tới RDS/OSS test.
5. Chặn mọi consumer/webhook/payments production; bật audit/logging không chứa secret.

### Phần D — Kiểm chứng nghiệp vụ

Chạy các phép thử:

- Lấy chi tiết đơn hàng trước mốc restore, trả về đúng thông tin.
- Kiểm tra tất cả object attachment thuộc mẫu kiểm thử có thể tải, size và checksum đúng.
- Đảm bảo các bản ghi/item không mồ côi, số tổng tiền phù hợp.
- Kiểm tra credential ứng dụng được phép đọc RDS/OSS test, principal trái quyền bị từ chối.
- Xác minh `/actuator/health/readiness` hoặc endpoint health tương ứng báo Ready và API nghiệp vụ xử lý được request test.
- Ghi thời gian phục hồi **sau khi** business tests PASS.

### Phần E — Kết luận và dọn tài nguyên

Tính RPO thực đo từ transaction cuối đã bảo toàn tới điểm tổn thất, tính RTO từ `T0` tới `T6/T7` theo scope. Nếu fail, không sửa metadata để hợp thức hóa kết quả; ghi lỗi, chọn phương án khắc phục có review và lên lịch test lại. Dọn clone RDS, ECS/disk, OSS objects, pod và secret test, sau đó xác nhận chi phí đã dừng phát sinh từ compute thử nghiệm.

## 14. Tối ưu chi phí và bảo mật khi diễn tập

| Vấn đề | Biện pháp |
| --- | --- |
| Restore RDS tốn compute/storage | Chọn pay-as-you-go/lab instance phù hợp, giới hạn thời gian sống và dọn sau sign-off |
| Cloud disk/snapshot tăng chi phí | Theo dõi snapshot retention, clone disk và image; không để disk test không dùng |
| OSS versioning/CRR tăng dữ liệu lưu | Quản lý lifecycle/retention có review, tính phí từng version và traffic replication |
| Backup/log được giữ quá lâu | Tách dữ liệu audit bắt buộc với logs vận hành, chọn retention theo chính sách |
| IAM quá rộng để “restore cho nhanh” | Dùng RAM role riêng cho drill, quyền tạm/thời hạn rõ, audit mọi thay đổi |
| KMS key không sẵn ở DR site | Xác minh khả năng giải mã/khả năng dùng key tại đích trước khi xảy ra sự cố |
| Dữ liệu thật lọt sang lab | Masking, network isolation, deny public endpoints, kiểm soát người có quyền truy cập |
| Bài diễn tập làm gián đoạn production | Chọn **restore sang tài nguyên mới**, tách VPC/account nếu phù hợp và có guardrail |

**Giá/khả năng hỗ trợ thay đổi theo region, edition, loại disk và billing mode**. Không mặc định rằng restore job miễn phí đồng nghĩa **instance RDS mới, ECS disk, network egress, snapshot hay OSS clone** miễn phí. Cần lập ngân sách và tự động nhắc owner dọn tài nguyên.

## 15. Các lỗi thường gặp và cách xử lý

| Triệu chứng | Khả năng nguyên nhân | Bước điều tra |
| --- | --- | --- |
| Backup báo Success nhưng file thiếu | Scope backup không gồm path/volume mới | So inventory và danh sách backup |
| Không restore được RDS đúng thời điểm | Thiếu full backup phù hợp, log backup tắt/hết retention | Xem recovery time range và backup logs |
| Hash mismatch sau restore | Bản backup khác mốc, truyền lỗi, manifest sai, dữ liệu bị sửa | Kiểm tra source/target version và trusted manifest |
| ECS disk restore mount không được | Filesystem/partition/RAID không phù hợp hoặc snapshot chỉ crash-consistent | Clone lại, kiểm tra group/app-consistency, đọc-only forensic |
| RDS table mở được nhưng dữ liệu nghiệp vụ sai | Snapshot/DB và OSS ở mốc khác, event thiếu/trùng | Đối soát transaction, object/version, outbox/queue |
| Không đọc được OSS restore | RAM/OSS policy, KMS Decrypt, bucket/prefix sai | Kiểm tra role, key access, endpoint và version ID |
| App không chạy dù DB đã restore | Config/secret/DNS/ACR/namespace thiếu hoặc image không tương thích | Kiểm tra IaC revision, GitOps, readiness và logs |
| RTO thực tế vượt mục tiêu | Chờ quota, tạo network, restore chậm, hành động thủ công | Timeline từng pha, chuẩn bị DR foundation/capacity |
| Region backup đích không dùng được | Cross-region backup chưa bật hoặc bản sao chưa sẵn | Kiểm tra bản sao tại đích và thử cross-region riêng |
| Drill gây side effect thật | Worker/webhook/payment endpoint production chưa cô lập | Dừng ngay luồng test, audit tác động, sửa runbook |
| Hết tiền sau khi drill xong | Clone RDS/ECS/OSS và snapshot vẫn tồn tại | Kiểm kê theo tag/ID và dọn với approval |
| Restore một bản backup đã nhiễm lỗi | Chọn bản mới nhất chứ không phải mốc sạch | Xác định thời điểm bắt đầu lỗi, chọn backup cũ hơn và kiểm chứng |

## 16. Sai lầm thiết kế cần tránh

1. **Thấy backup job xanh là tuyên bố có thể phục hồi:** thiếu xác minh restore và tính đúng nghiệp vụ.
2. **Không diễn tập vì sợ chạm production:** có thể restore/clone vào môi trường độc lập với dữ liệu lab và guardrail.
3. **Nhầm HA/replication với backup:** delete/corruption có thể lan sang replica.
4. **Snapshot disk là nhất quán với database mặc định:** snapshot thường crash-consistent, có thể thiếu dữ liệu chỉ trong RAM.
5. **Rollback disk production để thử:** có thể làm mất dữ liệu mới và gián đoạn hệ thống.
6. **RPO = lịch backup:** RPO thực tế phụ thuộc lần backup/log cuối còn phục hồi được và checkpoint nghiệp vụ.
7. **RTO = thời gian restore job:** còn network, application, permissions, cutover và verification.
8. **So checksum với manifest vừa tạo từ bản restore:** không chứng minh bản restore khớp dữ liệu gốc.
9. **Dùng ETag OSS như MD5 tuyệt đối:** multipart và các trường hợp khác làm giá trị không tương đương.
10. **Không backup đường đi tới hệ thống:** thiếu IaC, ACR image, secret, RAM role hoặc KMS key.
11. **Khôi phục DB nhưng không đối soát OSS/queue:** giao dịch có thể thiếu file hoặc xử lý trùng.
12. **Mở access public cho RDS restore để test nhanh:** vi phạm isolation và gia tăng nguy cơ rò rỉ.
13. **Giữ tất cả bản sao trong cùng một failure domain:** thiếu phương án account/region disaster.
14. **Không dọn tài nguyên diễn tập:** compute/storage và network tiếp tục tính phí.
15. **Không chuyển lỗi thành action item có owner:** lần diễn tập sau vẫn lặp lại sự cố.

## 17. Câu hỏi tự kiểm tra

1. Vì sao một backup job báo `Succeeded` vẫn không bảo đảm ứng dụng phục hồi được?
2. Điểm khác nhau giữa snapshot, replication, HA và backup trong trường hợp xóa nhầm dữ liệu là gì?
3. Với incident 14:00Z, bản phục hồi giữ được tới 13:55Z và giao dịch cuối 13:59Z, tổn thất theo thời gian ước bao nhiêu? Điều gì cần kiểm chứng thêm?
4. Tại sao RTO phải đo tới khi business API phục vụ được, không chỉ tới khi RDS restore job hoàn tất?
5. Một ECS snapshot chỉ crash-consistent ảnh hưởng gì đến ứng dụng database có nhiều volume?
6. Khi nào nên dùng snapshot-consistent group hoặc application-consistent backup?
7. Làm sao xác nhận checksum của object restore thực sự khớp bản gốc đáng tin?
8. Vì sao CRC64 có thể phát hiện lỗi truyền mà không bảo đảm chống giả mạo chủ đích?
9. RDS MySQL muốn PITR cần những loại backup nào? Nếu log backup hết retention thì sao?
10. Làm thế nào tránh DB khôi phục trỏ tới OSS object không tồn tại hoặc object đã bị ghi đè?
11. Vì sao restore cả RDS và ứng dụng ACK nhưng thiếu KMS key/role vẫn có thể khiến DR thất bại?
12. Nên thiết kế drill xuyên region/account như thế nào để không ảnh hưởng production và vẫn chứng minh được khả năng phục hồi?
13. Khi một lần diễn tập chỉ kiểm tra file restore mà chưa chạy application, báo cáo có nên ghi “RTO toàn hệ thống PASS” không?
14. Những khoản chi phí nào phát sinh trong restore drill dù không phục vụ traffic khách hàng?
15. Sau khi một drill phát hiện thiếu quyền đọc backup, action item như thế nào mới có thể nghiệm thu?

## 18. Tài liệu tham khảo chính thức

- [Alibaba Cloud ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview): snapshot, retention và cách dùng trong phục hồi.
- [Alibaba Cloud ECS — Manually create a single snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot): crash-consistency và tình huống cần application-consistency.
- [Alibaba Cloud ECS — Roll back a disk with a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/roll-back-a-disk-by-using-a-snapshot): điều kiện rollback và rủi ro mất dữ liệu sau thời điểm snapshot.
- [Alibaba Cloud Cloud Backup — Restore a disk](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-a-disk): phân biệt clone disk và rollback original disk.
- [Alibaba Cloud Cloud Backup — Back up an ECS instance](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): điều kiện backup và mô hình snapshot của ECS.
- [Alibaba Cloud RDS for MySQL — Restore full data](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance): restore sang instance mới, backup set và PITR.
- [Alibaba Cloud RDS for MySQL — Log backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-log-backup-feature): binlog, retention và điều kiện phục hồi theo thời gian.
- [Alibaba Cloud OSS — Check CRC-64 data transmission integrity](https://www.alibabacloud.com/help/en/oss/user-guide/check-data-transmission-integrity-by-using-crc-64): CRC64 và giới hạn sử dụng.
- [Alibaba Cloud OSS — Data protection overview](https://www.alibabacloud.com/help/en/oss/user-guide/data-protection-overview): versioning và replication.
- [Alibaba Cloud OSS — Object-level retention policy](https://www.alibabacloud.com/help/en/oss/user-guide/object-level-retention-policy-object-worm): điều kiện và giới hạn của ObjectWorm.
- [Alibaba Cloud ACK](https://www.alibabacloud.com/help/en/ack/): quản trị workload, state và môi trường Kubernetes.
- [Alibaba Cloud RAM](https://www.alibabacloud.com/help/en/ram/): quyền truy cập và credential phục vụ khôi phục.

**Điểm cần ghi nhớ:** mục tiêu của backup không phải tạo ra nhiều bản sao mà là **khôi phục đúng dữ liệu và đúng dịch vụ trong giới hạn RPO/RTO**. Trên Alibaba Cloud, phải xác minh job và backup catalog, checksum/consistency, khả năng restore ECS/RDS/OSS, quyền RAM/KMS và ứng dụng ACK; diễn tập trong môi trường cô lập, ghi bằng chứng khách quan, đo thời gian từ góc nhìn nghiệp vụ và khắc phục ngay những điểm thất bại được phát hiện.
