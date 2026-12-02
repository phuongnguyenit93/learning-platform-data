# Sao lưu ECS, NAS và dữ liệu ứng dụng

> **Chương:** Sao lưu và khôi phục  
> **Module:** `CLOUD_PROVIDERS_ALIBABA` — vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS, cơ sở dữ liệu đến container, serverless và tích hợp sự kiện; đảm bảo an toàn, khả năng mở rộng, giám sát và kiểm soát chi phí.  
> **Phạm vi:** Thiết kế và thực hành bảo vệ dữ liệu trên **Elastic Compute Service (ECS)**, **File Storage NAS** và dữ liệu của ứng dụng Java/Spring Boot bằng **Cloud Backup**, snapshot, chính sách lưu giữ và diễn tập khôi phục. Các đường dẫn, thời gian, định danh và ngưỡng trong ví dụ là minh họa; cần kiểm tra region, loại đĩa, edition và quyền tài khoản thực tế.

Sao lưu không chỉ là tạo một file hoặc bật lịch snapshot. Khi một máy ECS hỏng, một thư mục NAS bị xóa, một người dùng ghi đè dữ liệu hay ransomware mã hóa các file, đội vận hành cần biết **khôi phục phần nào, từ thời điểm nào, mất tối đa bao nhiêu dữ liệu và mất bao lâu để ứng dụng hoạt động trở lại**. Quan trọng hơn, không phải tất cả dữ liệu đều nằm trong đĩa ECS: một ứng dụng có thể lưu file trên NAS, đơn hàng trong ApsaraDB RDS, tài liệu ở OSS và trạng thái công việc trong hàng đợi.

Chiến lược tốt phải xác định rõ **nguồn dữ liệu**, **ranh giới nhất quán**, **cách tạo recovery point**, **kho lưu trữ**, **quyền kiểm soát** và **bằng chứng khôi phục được**. Một backup job báo `Completed` chưa chứng minh ứng dụng đã phục hồi đúng nghiệp vụ.

## 1. Mục tiêu học tập và tình huống xuyên suốt

Sau bài học, người học có thể:

1. Phân biệt **ECS disk snapshot**, **snapshot consistency group**, **Cloud Backup ECS Instance Backup**, **ECS File Backup** và **NAS Backup**.
2. Xác định RPO, RTO, retention và mức nhất quán (crash-consistent, file-system-consistent, application-consistent) theo nhu cầu nghiệp vụ.
3. Tạo chính sách bảo vệ ECS instance/đĩa hoặc thư mục, có lịch chạy, kiểm tra trạng thái, điểm khôi phục và khả năng sao chép dự phòng.
4. Cấu hình Cloud Backup cho **General-purpose NAS** và hiểu giới hạn: bản sao lưu chứa file, không tự phục dựng mọi cấu hình file system/mount target.
5. Phối hợp snapshot/file backup với cơ chế riêng của RDS/DB, object storage, transaction log, queue và ứng dụng Java.
6. Thực hiện phục hồi vào môi trường cô lập, xác minh integrity, quyền truy cập, database/schema, file links và luồng nghiệp vụ.
7. Thiết kế phân quyền RAM, mã hóa KMS, backup immutability khi được hỗ trợ, cảnh báo và dự toán chi phí.

**Tình huống:** Ứng dụng `orders-api` viết bằng Java/Spring Boot chạy trên hai ECS sau ALB. Máy chứa JAR, cấu hình runtime và một thư mục `/var/lib/orders/cache` trên đĩa dữ liệu. Hóa đơn và file người dùng lưu trên General-purpose NAS mount tại `/mnt/orders-share`; đơn hàng lưu ở ApsaraDB RDS MySQL. Nhóm cần khôi phục sau khi: (a) xóa nhầm file hóa đơn, (b) đĩa ECS lỗi, (c) ứng dụng triển khai phiên bản sai làm hỏng dữ liệu, hoặc (d) cả region bị gián đoạn.

**Quy tắc đầu tiên:** Không dùng một backup ECS duy nhất để bảo vệ mặc định NAS/RDS/OSS bên ngoài. Mỗi loại lưu trữ có backup plan và restore contract riêng.

## 2. Xác định đúng RPO, RTO và dữ liệu cần bảo vệ

### 2.1. Thuật ngữ không được nhầm

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **RPO — Recovery Point Objective** | Mức mất dữ liệu tối đa cho phép, tính từ thời điểm sự cố lùi về điểm phục hồi | RPO 1 giờ nghĩa là chấp nhận mất tối đa khoảng 1 giờ thay đổi |
| **RTO — Recovery Time Objective** | Thời gian tối đa cho phép để phục hồi chức năng trong mức chấp nhận | API đặt hàng phải hoạt động lại trong 2 giờ |
| **Backup window** | Khoảng thời gian/job có thể tạo bản sao lưu | Chạy lúc 02:00 và dự kiến kết thúc trước 04:00 |
| **Retention** | Thời gian giữ các recovery points | 7 ngày, 30 ngày, nhiều tháng tùy loại dữ liệu |
| **Recovery point** | Trạng thái dữ liệu có thể lựa chọn phục hồi | Bản ghi backup 01:00 ngày 29/11 |
| **Consistency** | Những dữ liệu trong một recovery point có cùng trạng thái hợp lệ không | DB transaction/WAL và file đính kèm tương thích |
| **Backup success** | Job đã tạo backup point theo công cụ | Chưa đồng nghĩa file đọc được hay ứng dụng khởi động |
| **Restore verification** | Kiểm chứng đã khôi phục được dữ liệu/dịch vụ | Checksum, file count, DB checks, API smoke test |

RPO là **mục tiêu nghiệp vụ**, không phải bảo đảm đạt được chỉ bằng việc đặt lịch. Nếu backup cứ mỗi 4 giờ, RPO thực tế có thể xấu hơn 4 giờ do job chạy lâu, thất bại hoặc replication trễ. RTO phải tính cả **phát hiện + quyết định + cấp tài nguyên + restore + kiểm thử + chuyển traffic**, không chỉ thời gian tải file.

### 2.2. Lập ma trận dữ liệu trước khi cấu hình

| Dữ liệu/đối tượng | Vị trí | Mức thay đổi | RPO minh họa | RTO minh họa | Hướng bảo vệ |
| --- | --- | --- | --- | --- | --- |
| Hệ điều hành và cấu hình ECS | System disk ECS | Vài lần mỗi tuần | 24 giờ | 2 giờ | ECS instance backup/image và IaC |
| File local nghiệp vụ | ECS data disk | Theo từng tác vụ | 1 giờ | 2 giờ | ECS disk/instance backup hoặc ECS file backup, chọn một plan rõ |
| File hóa đơn và upload | General-purpose NAS | Liên tục | 1 giờ | 4 giờ | Cloud Backup NAS + ứng dụng có index/manifest |
| Dữ liệu đơn hàng | RDS MySQL | Giao dịch liên tục | 5 phút | 1 giờ | Cơ chế RDS backup/PITR phù hợp, **độc lập** với ECS backup |
| Log ứng dụng | SLS | Liên tục | Tùy yêu cầu audit | Tùy nhu cầu tra cứu | SLS retention/export theo chính sách |
| Image/JAR của release | ACR/Artifact repo | Khi phát hành | Theo release | Vài chục phút | Registry/artifact retention + Git manifest |
| Event trên queue | Message service | Theo tải | Theo business contract | Theo backlog SLA | Durability, retry/DLQ, replay/idempotency, không mặc định file backup |

Các mốc ở bảng chỉ là giả định cho bài thực hành. RPO 5 phút của DB thường đòi hỏi backup/log-based PITR hoặc cơ chế đặc thù của RDS, **không thể hứa bằng snapshot ECS định kỳ**. Một hệ thống có nhiều dữ liệu liên quan phải xét **RPO tổng thể**: khôi phục DB và NAS ở hai thời điểm không tương thích có thể gây mất nhất quán nghiệp vụ dù từng backup riêng đều thành công.

### 2.3. Vẽ ranh giới nhất quán dữ liệu

~~~mermaid
flowchart LR
    U["Người dùng"] --> ALB["ALB"]
    ALB --> A["ECS: orders-api Java"]
    A --> D["ECS system/data cloud disks"]
    A --> N["General-purpose NAS: invoices"]
    A --> R["RDS: orders database"]
    A --> Q["Message service: order events"]
    D --> BD["Cloud Backup ECS / disk snapshots"]
    N --> BN["Cloud Backup NAS"]
    R --> BR["RDS managed backup / PITR"]
    Q --> BQ["Queue retention / DLQ / replay plan"]
    A -. "Git, image, IaC" .-> CD["Release/configuration recovery"]
    BD --> DR["Recovery runbook"]
    BN --> DR
    BR --> DR
    BQ --> DR
    CD --> DR
~~~

Đây là **kiến trúc logic**: không có một nút bấm trong Cloud Backup đảm bảo một transaction được chụp đồng thời ở ECS, NAS, RDS và message queue. Để phục hồi đúng trạng thái nghiệp vụ cần transaction IDs, manifest, log hoặc thao tác quiesce/drain/maintenance được thiết kế riêng.

## 3. Chọn đúng công cụ sao lưu trên Alibaba Cloud

### 3.1. Những cơ chế bảo vệ khác nhau

| Phương án | Mức bảo vệ | Cơ chế | Phục hồi điển hình | Lưu ý quan trọng |
| --- | --- | --- | --- | --- |
| **ECS disk snapshot** | Một cloud disk | Snapshot cấp block, crash-consistent theo cơ chế hỗ trợ | Tạo disk từ snapshot hoặc rollback disk | Không tự lấy mọi disk/NAS/RDS |
| **Snapshot consistency group** | Nhiều cloud disks phù hợp | Snapshot phối hợp theo thời điểm, crash-consistent group | Khôi phục các disk tương ứng | Giới hạn loại disk/zone; application consistency có điều kiện |
| **Cloud Backup ECS Instance Backup** | ECS instance và các disk được chọn | Điều phối snapshot agentless, quản lý policy/recovery points | Restore instance, clone instance/disk | Cơ chế phối hợp nhất quán phụ thuộc loại disk |
| **Cloud Backup ECS File Backup** | Directory/file được chọn trên ECS | Backup client + vault, theo file và chính sách | Restore file/folder tới ECS gốc/mới | Không tự tạo image bootable; cần bảo vệ dữ liệu ứng dụng đang ghi |
| **Cloud Backup NAS Backup** | Thư mục và file của NAS được hỗ trợ | Quét/tạo bản sao lưu ở cấp file | Restore NAS gốc hoặc NAS mới | Không tự phục hồi mount target/cấu hình file system |
| **ECS custom image** | Mẫu máy OS/cấu hình, disks được hỗ trợ | Tạo image/associated snapshots | Tạo instance mới từ image | Hữu ích phục hồi môi trường, không thay thế backup DB/file thường xuyên |
| **RDS managed backup/PITR** | DB trên RDS | Backup và log theo engine/gói hỗ trợ | Khôi phục RDS/database theo điểm thời gian | Không lấy qua ECS snapshot |
| **OSS versioning/backup** | Object và phiên bản object | Object versioning/cơ chế backup riêng | Restore object/version | Tách khỏi NAS và ECS, cấu hình riêng |

**Không chạy cùng lúc Cloud Backup ECS Instance Backup và ECS Disk Snapshot Service trên cùng disk theo hai lịch độc lập nếu gây xung đột snapshot**: tài liệu Cloud Backup cảnh báo không nên dùng đồng thời hai phương án đó cho cùng cloud disk. Chọn một cơ chế sở hữu lịch chính, hoặc thiết kế phối hợp rõ ràng sau khi kiểm tra hướng dẫn sản phẩm.

### 3.2. Crash-consistent, file-system-consistent và application-consistent

- **Crash-consistent:** Như máy bị mất điện ngay thời điểm snapshot. Nội dung đã xuống đĩa được ghi nhận; ứng dụng/DB có thể phải replay journal/transaction log khi khởi động.
- **File-system-consistent:** Quá trình flush/quiesce hệ file giúp metadata và filesystem ở trạng thái hợp lệ hơn, nhưng **không** bảo đảm transaction của DB hoặc nhiều dịch vụ ở cùng điểm logic.
- **Application-consistent:** Ứng dụng/database được phối hợp để flush hoặc đóng băng ghi đúng cách; yêu cầu công cụ/hook được hỗ trợ, thời gian chụp và quy trình resume đúng.

Ví dụ một process Java ghi file JSON theo nhiều bước trong khi snapshot chạy: bản crash-consistent có thể chứa file đang viết dở. Dù filesystem sau restore mount thành công, parser JSON vẫn có thể lỗi. Muốn backup đáng tin cần ứng dụng ghi file theo kiểu **ghi tạm + flush + atomic rename trên cùng filesystem** khi phù hợp, hoặc phát ra manifest/checksum sau khi commit.

### 3.3. Snapshot có thay thế backup không?

Không nên xem snapshot lưu cùng phạm vi bảo vệ/đặc quyền là chiến lược chống mọi kiểu mất dữ liệu. Để đối phó lỗi operator, ransomware, xóa account hay outage region cần xét:

1. Lịch giữ nhiều recovery points (không chỉ điểm mới nhất).
2. Quyền xóa/tắt lịch backup tách khỏi quyền ghi dữ liệu production.
3. Bản sao độc lập/cross-region hoặc cross-account theo tính năng hỗ trợ.
4. Encryption và KMS key có thể truy cập lúc phục hồi.
5. **Diễn tập restore** vào nơi khác và đo RPO/RTO thực tế.
6. Policy immutability (nếu nguồn/vault/region hỗ trợ), tránh tin rằng snapshot nào cũng bất biến.

## 4. Thiết kế chính sách theo rủi ro và vòng đời

### 4.1. Một backup policy phải mô tả điều gì?

| Thành phần | Câu hỏi thiết kế | Giá trị minh họa |
| --- | --- | --- |
| Scope | Disk/instance, NAS file system, thư mục nào được bảo vệ? | ECS `orders-app-01`; NAS `/invoices` |
| Schedule | Lịch, timezone, giờ bắt đầu và khoảng cách | Mỗi 4 giờ, timezone rõ ràng |
| Retention | Giữ các recovery points bao lâu? | 7 ngày gần nhất + bản dài hạn nếu cần |
| Vault/đích | Lưu trong snapshot service hay Cloud Backup vault nào? | Vault có KMS và owner đúng |
| Consistency | Có cần app hook/VSS/quiesce hay chỉ crash-consistent? | Snapshot ứng dụng cho DB tự quản phù hợp |
| Replica/DR | Có backup ngoài region/account? | Replication vault/snapshot theo hỗ trợ |
| Immutability | Có chính sách lock trước khi hết hạn không? | Bật cho nguồn và loại policy hỗ trợ |
| Health alert | Khi backup fail, overdue hoặc không có recovery point? | Thông báo tới storage/on-call |
| Restore owner | Ai được phép chọn bản, tạo instance/disk mới và test? | SRE + DB/app owner |
| Test cadence | Diễn tập restore định kỳ? | Theo quý cho dịch vụ quan trọng |

Một YAML ví dụ cho **policy nội bộ** (không phải schema Cloud Backup API):

~~~yaml
backup_contract:
  service: orders-api
  environment: production
  timezone: Asia/Ho_Chi_Minh

  datasets:
    - id: ecs-runtime-disks
      source_type: ecs-instance
      source_ref: "i-example-orders-app-01"
      schedule: "every-6-hours"
      retention_days: 14
      consistency: "crash-consistent"
      restore_strategy: "clone-to-isolated-subnet"

    - id: nas-invoice-files
      source_type: general-purpose-nas
      source_ref: "example-nas-file-system-id"
      include_paths: ["/invoices"]
      schedule: "every-hour"
      retention_days: 30
      restore_strategy: "restore-to-new-nas"

    - id: orders-database
      source_type: apsaradb-rds-mysql
      source_ref: "rm-example-orders"
      mechanism: "rds-managed-backup-with-pitr"
      restore_strategy: "restore-to-new-db-for-verification"

  recovery_objectives:
    rpo: "as-defined-per-dataset"
    rto: "4-hours-end-to-end"
  owner_team: "commerce-platform"
  drill_interval: "quarterly"
~~~

Không nhập YAML này vào Cloud Backup console. Đây là hợp đồng giữa đội ứng dụng, cloud operations và data owners. Nếu RPO của dữ liệu quan trọng là **1 giờ**, lịch 6 giờ ở ECS có thể chưa đủ; chọn lịch và công cụ từ **điểm dữ liệu cần bảo vệ**, không từ mẫu chung của mọi hệ thống.

### 4.2. Retention không chỉ là số ngày

Một thiết kế điển hình có thể giữ: nhiều bản gần nhau cho lỗi mới xảy ra, bản hằng ngày trong một tháng và bản hằng tháng trong vài quý. Chính sách phải xét:

- Dữ liệu thay đổi nhiều → dung lượng snapshot/backup tăng, recovery point càng xa có thể thiếu trạng thái mới.
- Đáp ứng nhu cầu điều tra/tuân thủ → có thể cần retention dài và tách quyền xóa.
- Ransomware có thể không được phát hiện ngay → nếu chỉ giữ backup 3 ngày, điểm lành có thể đã hết hạn.
- Xóa thông tin theo yêu cầu hợp lệ → phải cân bằng với backup retention, legal hold và quy trình quản lý dữ liệu.
- Replication không đồng bộ → bản ở vùng dự phòng có thể trễ, không hứa cùng RPO như bản nguồn nếu chưa đo.

### 4.3. Mục tiêu 3-2-1 như nguyên tắc kiểm tra

**3-2-1** thường được hiểu là có ba bản dữ liệu, trên ít nhất hai loại môi trường lưu trữ, một bản ở vị trí tách biệt. Trong hạ tầng cloud, không nên diễn giải máy móc rằng hai snapshot ở cùng account/region đáp ứng toàn bộ mục tiêu. Ưu tiên **độc lập miền lỗi, quyền quản trị, ranh giới xóa và khả năng phục hồi**.

Với dịch vụ quan trọng, bổ sung mục tiêu có **một bản bất biến/khó xóa** và **một lần restore được kiểm chứng**, vì số lượng backup không có ý nghĩa nếu khóa KMS bị mất hoặc ứng dụng không thể dùng dữ liệu.

## 5. Sao lưu ECS ở cấp instance với Cloud Backup

### 5.1. Cơ chế và giới hạn

**Cloud Backup ECS Instance Backup** dùng Snapshot Service của Alibaba Cloud để tạo recovery points ở cấp ECS. Đây là **backup agentless dựa trên snapshot đĩa**, khác với file backup cần client.

Theo tài liệu ECS Instance Backup cập nhật năm 2026:

- Mỗi backup point của instance tổ chức snapshot của các cloud disks được chọn.
- Nếu **tất cả** cloud disks phù hợp là **ESSD**, Cloud Backup có thể dùng snapshot consistency group để tạo **crash-consistent instance backup** phối hợp; một số cấu hình hỗ trợ **Application Consistent Backup** khi đáp ứng điều kiện.
- Nếu instance có disk không phải ESSD, Cloud Backup tạo snapshot từng disk; thời điểm chính xác có thể lệch nhau, nên **không đảm bảo tính nhất quán giữa tất cả disks**.
- **Local disks/ephemeral storage** không được tự bảo vệ như cloud disk thông thường; phải kiểm tra nguồn và loại ECS instance. Dữ liệu NAS mounted, RDS và OSS cũng không trở thành thành phần của snapshot system/data cloud disks.
- Lần backup đầu trong một plan là full; các lần sau có thể incremental theo cơ chế sản phẩm, vẫn cần đủ recovery chain để restore.

**Trước khi chọn phương án:** ghi danh sách disk IDs, loại disk, volume mount, filesystem, ứng dụng đang ghi và nhu cầu consistency. Nếu dữ liệu giao dịch được chia giữa hai ổ không có group consistency, cần phối hợp ứng dụng hoặc dùng backup ở cấp DB.

### 5.2. Tạo kế hoạch ECS Instance Backup

Các bước theo Cloud Backup console (tên menu có thể thay đổi theo phiên bản giao diện):

1. Kích hoạt **Cloud Backup** và **ECS Snapshot Service** theo yêu cầu; kiểm tra region được hỗ trợ và quyền service-linked role/RAM cần thiết.
2. Vào **Cloud Backup → Backup → ECS Instance Backup** và chọn region chứa instance.
3. Chọn ECS instance/scope disks; kiểm tra disk types, instance state, dữ liệu stateful, backup plan đã có.
4. Tạo **backup policy** hoặc plan có lịch chạy, thời gian lưu, encryption, lựa chọn replication và tính năng immutability nếu có.
5. Nếu có tùy chọn **Application Consistent Backup**, chỉ bật sau khi kiểm tra tất cả điều kiện ESSD, Cloud Assistant, OS và scripts/VSS phù hợp; không coi bật toggle là đủ.
6. Gắn policy với instance, chạy lần đầu nếu cần; quan sát `Backup Status` đến `Completed` và xem điểm khôi phục trong lịch sử.
7. Đối chiếu danh sách cloud disks trong recovery point, sự nhất quán có thể đạt và dự kiến RPO thực.
8. Tạo test restore/clone tới instance mới trong vùng thử nghiệm; không dùng "đã backup xong" làm tiêu chí nghiệm thu cuối cùng.

Cloud Backup có thể tạo **clone instance**, **restore instance** hoặc **clone disk** từ recovery point. Nếu instance nguồn đã bị release, phương án clone mới có thể phù hợp hơn phục hồi tại chỗ.

### 5.3. Khôi phục ECS instance: tại chỗ hay clone?

| Phương án | Khi nào thích hợp | Rủi ro/điều kiện |
| --- | --- | --- |
| **Restore original instance** | ECS còn tồn tại và cần quay về recovery point | Có thể ghi đè trạng thái disk hiện tại; cần bảo toàn dữ liệu mới trước khi thao tác |
| **Clone new ECS instance** | Điều tra, kiểm thử, chuyển vùng máy hoặc instance cũ không còn | Phát sinh phí ECS, cấu hình network/IP/SG, identity và DNS có thể khác |
| **Clone new disk** | Chỉ cần đọc/chuyển một số file hoặc gắn bản sao vào test host | Không gắn rồi mount ghi đè nhầm dữ liệu; xác minh partition/FS |
| **Cross-zone/cross-region recovery** | Mất zone/region hoặc xây môi trường dự phòng | Cần replication đã cấu hình trước, có sẵn key/quota và hướng dẫn giới hạn từng nguồn |

**Khuyến nghị an toàn:** Khi không có yêu cầu phục hồi nóng bắt buộc và còn thời gian theo RTO, bắt đầu bằng **clone mới trong subnet cô lập**; đọc và kiểm tra dữ liệu trước khi cutover. Khi restore original có thể ghi đè, phải lập snapshot/backup bảo toàn trạng thái trước khôi phục và có phê duyệt của data owner.

### 5.4. Application-consistent ECS snapshots

Cần phân biệt **snapshot consistency group** với **application consistency**:

- Snapshot consistency group phối hợp điểm chụp các disk được hỗ trợ; **không tự flush mọi buffer của DB/app**.
- Tính năng application-consistent của ECS đòi hỏi disk/OS/Cloud Assistant và quyền phù hợp. Trên **Linux**, dùng các custom pre/post scripts theo hợp đồng của sản phẩm; trên **Windows**, có thể dùng VSS writers. Theo tài liệu ECS, Linux custom scripts do khách hàng xây và Alibaba Cloud **không bảo đảm** application consistency nếu scripts không thực hiện đúng.
- Với Linux, nếu cấu hình script không đúng, snapshot có thể chỉ đạt mức **file-system-consistent**; không khẳng định đã chụp một transaction DB hợp lệ.
- Các giới hạn snapshot consistency group gồm loại ESSD series được hỗ trợ, cùng zone, không multi-attach và không có local/elastic ephemeral disks. Application-consistent snapshots có hạn chế chặt hơn, trong đó yêu cầu ESSD phù hợp và các disk của cùng ECS instance.

Một quy trình phối hợp ứng dụng (khái niệm) có thể như sau:

~~~mermaid
sequenceDiagram
    participant Job as Backup scheduler
    participant App as Java/DB workload
    participant Disk as ECS cloud disks
    participant Snap as Snapshot service
    Job->>App: Announce backup / quiesce window
    App->>App: Pause writers, flush, checkpoint
    App-->>Job: Ready for consistent capture
    Job->>Snap: Create snapshot group
    Snap->>Disk: Capture consistent point
    Snap-->>Job: Snapshot capture confirmed
    Job->>App: Resume writers
    Job->>Job: Verify point, logs, metadata
~~~

Sơ đồ mô tả **yêu cầu nghiệp vụ**, không phải giao thức REST/API có sẵn trong Java hoặc AWS-style hook. Cần dùng cơ chế chính thức của từng engine/database và phục hồi ứng dụng khi lỗi xảy ra giữa chừng. Quiesce kéo dài có thể gây backlog/timeout; đặt timeout và watchdog khôi phục ghi để tránh downtime vô hạn.

## 6. ECS Snapshot Service trực tiếp: khi nào dùng?

Không phải mọi nhu cầu cần Cloud Backup cấp instance. **ECS Snapshot Service** có thể tạo snapshot cho **một cloud disk**, sử dụng **automatic snapshot policy** hoặc tạo **snapshot consistency group** cho nhiều disk phù hợp. Snapshot direct hữu ích khi muốn bảo vệ một volume cụ thể, chuẩn bị nâng cấp hệ điều hành, tạo custom image hoặc sao chép disk cho test.

### 6.1. Backup một disk

1. Chọn đúng account/region, instance ID, disk ID và vị trí mount. Kiểm tra disk là system hay data.
2. Xác định tài nguyên đó có được Cloud Backup ECS Instance Backup quản lý lịch snapshot không; tránh hai lịch độc lập cùng tác động một disk.
3. Tạo snapshot thủ công hoặc automatic snapshot policy theo điều kiện hỗ trợ.
4. Theo dõi trạng thái snapshot, số điểm khôi phục và retention; ghi ID snapshot và time.
5. Nếu restore, ưu tiên tạo **disk mới từ snapshot** để đọc/test trước. Thao tác **rollback disk tại chỗ** có thể cần dừng instance/tháo disk và **ghi đè dữ liệu hiện tại**, tùy loại disk và API.
6. Sau restore, xác minh mount, filesystem, quyền sở hữu, hash/file count, ứng dụng/DB; không chỉ nhìn disk status.

### 6.2. Snapshot consistency group

Khi một ứng dụng lưu dữ liệu ở nhiều **ESSD series disks** được hỗ trợ, tạo **snapshot consistency group** giúp các snapshot phản ánh một thời điểm phối hợp hơn so với chụp từng disk tùy ý. Các hạn chế cụ thể gồm loại disk, same zone, multi-attach, số lượng disk/quota và điều kiện application consistency theo tài liệu.

**Ví dụ:** Java chạy trên đĩa hệ thống A, file nghiệp vụ trên đĩa B và DB tự quản trên đĩa C. Một consistency group có thể cải thiện đồng bộ thời điểm giữa A/B/C, nhưng DB vẫn cần checkpoint/transaction log và cách phục hồi được hỗ trợ. Nếu file NAS hoặc RDS nằm ngoài nhóm disk, nó **không** được chụp cùng group.

### 6.3. Custom ECS image phục vụ phục hồi cấu hình

Custom image phù hợp để tạo lại máy từ OS, packages, base configuration và những cloud disks được hỗ trợ. Nó không thay thế retention nhiều recovery points cho dữ liệu liên tục. Đối với ứng dụng Java, nên kết hợp:

- IaC (ROS/Terraform) tái tạo VPC, ECS, Security Group, ALB.
- Image/JAR có version trong ACR hoặc artifact repository.
- Cloud Backup/snapshot cho filesystem cần bảo vệ.
- RDS/OSS/NAS backup hoặc versioning riêng cho dữ liệu nghiệp vụ.
- Runbook DNS/ALB/credential và health endpoint để chuyển traffic.

Nếu chỉ có custom image tháng trước nhưng không có dữ liệu mới/backup DB, RPO giao dịch không thể được đáp ứng.

## 7. Sao lưu ECS theo thư mục/file với Cloud Backup

### 7.1. Khi nào chọn ECS File Backup?

**Cloud Backup ECS File Backup** có client và recovery points để phục hồi **file hoặc thư mục riêng lẻ**. Tài liệu 2026 phân biệt:

- **Essential Edition:** giải pháp đơn giản với policy cố định, lịch tự động hằng ngày và khả năng tìm lại file theo cửa sổ retention được sản phẩm công bố.
- **Standard Edition:** cấu hình đường dẫn, lịch, retention, backup policy và đích khôi phục linh hoạt hơn; có tính năng enterprise tùy vùng/phiên bản client.
- **Client V2.0:** là phiên bản client được tài liệu khuyến nghị cho ECS file backup mới; cần kiểm tra OS, resources, cài đặt và client status.

Dùng khi mất một file config, báo cáo hoặc thư mục nhỏ, không muốn rollback cả disk/instance. **Không xem file backup là bản sao bootable ECS** và không mặc định file copy trong lúc DB đang ghi là transactional database backup.

### 7.2. Chuẩn bị directory scope

Ví dụ tập nguồn:

| Thư mục | Ý định | Có backup không? |
| --- | --- | --- |
| `/etc/orders-api` | Cấu hình app không chứa secret plaintext | Có nếu không được tái tạo hoàn toàn qua IaC |
| `/var/lib/orders/documents` | Tài liệu lưu local cần bảo vệ | Có |
| `/var/log/orders-api` | Log đã forward SLS | Thường không cần giữ mọi file nếu SLS retention đủ |
| `/tmp` / cache tái tạo được | File tạm | Thường loại trừ |
| `/mnt/orders-share` | NAS đã mount | **Không tự backup trùng** nếu NAS có plan riêng |
| MySQL data directory đang chạy | Database self-managed | Không dùng file copy đơn giản; chọn database-aware backup |

Trong một số cấu hình, ECS File Backup có thể đi xuyên mounted filesystem, gây backup **trùng nguồn NAS** hoặc OSS mount, tăng request và phí; thiết lập scope/exclusions rõ và kiểm tra path thực.

### 7.3. Lập kế hoạch backup file

1. Vào **Cloud Backup → ECS File Backup Standard Edition**, chọn đúng region và ECS instance.
2. Cài/kích hoạt backup client theo hướng dẫn; xác minh **Client Status=Activated** và OS, dung lượng bộ nhớ/CPU đủ cho số file.
3. Chọn **Source Paths**, include/exclude rules, loại file nếu có, backup vault và backup policy.
4. Đặt lịch/retention/encryption và lựa chọn replicate/immutable nếu thuộc loại vault/policy được hỗ trợ.
5. Chạy backup; phân biệt `Completed`, `Failed` và `Partially Completed`. Với partial completion, kiểm tra **danh sách file lỗi**, không đánh dấu đạt RPO.
6. Browse recovery point, kiểm tra file thử nghiệm và đặt lịch restore drill đến **đường dẫn khác** trước khi ghi đè file production.

Theo tài liệu Cloud Backup về restore ECS files, có thể phục hồi tới **ECS gốc**, **ECS mới có client Standard Edition được kích hoạt**, hoặc **máy tại chỗ có backup client tương ứng**. Một số loại file như socket/hard link có giới hạn restore. Khi chọn đường dẫn đích tùy ý, **thư mục đích phải tồn tại trước**; không mặc định Cloud Backup sẽ tự tạo.

### 7.4. Khôi phục file an toàn

- Chọn đúng **backup point** (thời điểm và nội dung), chọn include/exclude items, đích gốc/máy mới và conflict policy.
- Ưu tiên restore vào **`/restore/orders-api/...`** hoặc máy tách biệt để đối chiếu với dữ liệu hiện có. Nếu thư mục đích không tồn tại, tạo nó trước bằng quy trình có quyền.
- Kiểm tra file size, hashes, JSON/CSV schema, Unix ownership/mode, symlink, hard link và encoding. Tài liệu file restore có giới hạn với một số loại file đặc biệt.
- Nếu có chính sách virus scanning khi restore, bật theo mức độ rủi ro/chi phí; không khôi phục file nghi nhiễm mã độc vào production chưa cách ly.
- Nếu buộc phải overwrite, lưu bản copy trạng thái hiện tại và có phê duyệt. Khôi phục file config cũ có thể làm ứng dụng kết nối DB sai version hoặc sử dụng credential đã thu hồi.

## 8. Sao lưu File Storage NAS với Cloud Backup

### 8.1. General-purpose NAS backup thực sự bảo vệ những gì?

Đối với **Alibaba Cloud General-purpose NAS**, Cloud Backup sao lưu **thư mục và file**, sử dụng cơ chế quét file system hiệu quả thay vì xem đó là một ECS disk snapshot. Theo tài liệu NAS, cơ chế này có thể làm việc với NFS/SMB và NAS file system được mount hoặc chưa mount, tùy điều kiện nguồn và vùng.

Ví dụ nguồn:

~~~text
General-purpose NAS
  /invoices/
    2026/11/invoice-0001.pdf
    2026/11/invoice-0002.pdf
  /uploads/
    customer-attachments/
  /reports/
    monthly/
  /tmp/
    upload-in-progress/
~~~

Nên đưa `/invoices`, `/uploads` vào phạm vi cần bảo vệ và cân nhắc loại `/tmp` nếu chỉ là dữ liệu tạm tái tạo được. Cần kiểm tra liệu ứng dụng còn lưu chỉ mục, quyền truy cập hay metadata trong RDS/DB riêng không.

**Giới hạn bắt buộc ghi trong runbook:** Cloud Backup NAS lưu **dữ liệu file**, không tự tạo lại đầy đủ **mount target, recycle bin, operation logs và cấu hình** của NAS file system. Nếu NAS nguồn bị xóa, có thể khôi phục file tới file system mới, nhưng phải cấu hình lại mount target, mạng, quyền và điểm mount ứng dụng. Đây là khác biệt quan trọng với backup instance ECS.

### 8.2. Tạo một kế hoạch NAS backup

1. Kích hoạt Cloud Backup và service-linked role, kiểm tra đúng **General-purpose NAS** và region.
2. Vào **Cloud Backup → NAS Backup**, hoặc từ NAS console tới **Data Service → File Backup** theo giao diện thực tế.
3. Chọn NAS file system ID, source paths, include/exclude rules và loại file cần bảo vệ.
4. Gắn backup policy hoặc cấu hình backup vault, interval, retention, encryption; các lựa chọn cross-region/immutability chỉ dùng khi vault/region hỗ trợ.
5. Chạy backup đầu, theo dõi job status; kiểm tra `Completed`, file count và scope. Với job `Partially Completed`, đọc danh sách file lỗi.
6. Đọc lịch sử backup, ghi recovery point ID/thời gian; thử restore file mẫu tới **đường dẫn khác**.
7. Giám sát path missing, permissions, file system bị xóa, job overdue và lỗi policy/vault.

Theo tài liệu Cloud Backup, lần đầu thường là **full backup**, các lần sau **incremental**. Với NAS có hàng triệu file, quá trình quét metadata rất quan trọng; tài liệu khuyến nghị giới hạn quy mô mỗi backup job và mỗi thư mục. Chia thư mục/backup plans hợp lý trước khi tăng quy mô.

**Phân biệt nguồn:** Extreme NAS và NAS tự quản/on-premises có tài liệu, yêu cầu, backup client/network khác. Đừng áp cấu hình General-purpose NAS nguyên trạng cho mọi NAS. Nếu NAS được mount trong ECS, tránh vô tình đưa toàn bộ mount vào ECS File Backup khi đã có kế hoạch NAS riêng.

### 8.3. Khôi phục NAS về nguồn hoặc NAS mới

Cloud Backup cho phép phục hồi NAS files vào NAS gốc hoặc NAS mới trong cùng vùng theo khả năng hiện hành. Với cross-region/cross-account, có thể cần copy backup sang đích/vault tương ứng trước khi restore.

**Runbook an toàn:**

1. Xác định source NAS, source path, loại file, thời điểm lỗi và recovery point gần nhất còn **lành**.
2. Kiểm soát các writer trong phạm vi dữ liệu cần phục hồi (pause/drain/maintenance khi phù hợp), tránh ghi đè lẫn nhau.
3. Ưu tiên **restore vào NAS mới hoặc thư mục tách biệt** để so sánh với dữ liệu hiện tại.
4. Chọn `Restore Items`, destination, restore path và **file conflict policy** (skip/overwrite/so sánh thời gian theo sản phẩm). Không chọn overwrite trước khi xác minh.
5. Theo dõi job completion, kiểm tra số file, checksum, kích thước, ACL/UID/GID và dữ liệu nghiệp vụ.
6. Nếu phải tạo NAS mới, tái lập **mount target, VPC/vSwitch, Security Group, NFS/SMB permissions, mount options** bằng IaC/runbook.
7. Mount vào ứng dụng thử nghiệm, kiểm tra Java process đọc/ghi đúng với service account trước khi đưa người dùng thật vào.
8. Ghi thời gian thực hiện, gap dữ liệu, chi phí, kết quả test và phê duyệt cutover.

**Cảnh báo:** Restore job có trạng thái hoàn tất chỉ nói về tác vụ copy file. Nếu mount target chưa có hoặc UID/GID không đúng, ứng dụng vẫn không truy cập được. Ngoài ra, khôi phục từ điểm cũ trực tiếp lên thư mục nguồn có thể mất các file mới tạo sau thời điểm sao lưu.

## 9. Tính nhất quán của dữ liệu ứng dụng Java

### 9.1. Phân loại dữ liệu theo nơi tồn tại

| Thành phần | Ví dụ dữ liệu | Phương án bảo vệ |
| --- | --- | --- |
| Git, release artifacts | Git commit, image digest, JAR | Repository/ACR retention, CI/CD manifest, IaC |
| System disk của ECS | OS, JDK, service config | ECS backup, image, quản lý cấu hình |
| Data disk ECS | Local documents, stateful application files | ECS disk/instance hoặc file backup đúng phạm vi |
| NAS | PDF hóa đơn, tài liệu người dùng | Cloud Backup NAS + file integrity manifest |
| RDS | Orders, transaction status | Backup/PITR của **RDS**, tách khỏi ECS/NAS |
| Self-managed DB trên ECS | MySQL/Oracle/SQL Server | Database-aware backup/transaction logs, không chỉ copy file nóng |
| Message queue | Order events, retry/DLQ | Retention/redo/replay/idempotency phù hợp sản phẩm |
| Cache | Dữ liệu tính toán lại được | Thường có thể tái tạo; xác định warm-up time |
| Logs/audit | SLS, ActionTrail, traces | Chính sách retention/export riêng và khả năng điều tra |

**Một snapshot không thể bảo đảm trạng thái transaction đồng nhất xuyên NAS, RDS, message queue và nhiều ECS instance.** Cần chuẩn bị manifest, checkpoints, quy trình dừng ghi hoặc reconciliation ở tầng ứng dụng.

### 9.2. Ví dụ transaction không thể phục hồi bằng cách ghép tùy ý

~~~text
T1: INSERT order 42 trong RDS
T2: Ghi invoice-42.tmp lên NAS
T3: Flush và rename thành invoice-42.pdf
T4: UPDATE orders SET invoice_path = 'invoice-42.pdf'
T5: PUBLISH InvoiceGenerated event vào message queue
~~~

Nếu khôi phục DB đến **T4** nhưng NAS chỉ đến **T1**, ứng dụng có bản ghi đơn hàng chỉ tới file không tồn tại. Nếu phục hồi NAS sau **T3** và RDS trước **T1**, lại có file không tìm thấy DB record. Nếu replay event sau khôi phục không idempotent, consumer có thể tạo file/hành động thanh toán trùng.

Biện pháp:

- File upload được commit qua **ghi file tạm → flush/check → atomic rename** khi filesystem và ứng dụng hỗ trợ.
- DB lưu file ID, checksum, trạng thái hoàn tất và version; không đánh dấu `READY` khi file còn đang ghi.
- Có **reconciliation job** đối chiếu DB metadata và NAS thực tế: missing files, orphan files, checksum mismatch.
- Với message queue, thiết kế outbox/inbox, idempotency key, DLQ và cơ chế replay có kiểm soát.
- Với hệ dữ liệu đòi hỏi nhất quán chặt, thiết kế **application checkpoint/consistent cut** hoặc cơ chế transaction/compensation phù hợp thay vì tuyên bố "NAS backup 01:00 và RDS backup 01:00 chắc chắn đồng bộ".
- Khi rollback JAR, đảm bảo schema và dữ liệu còn tương thích với bản đã khôi phục; các bản migration phá tương thích cần runbook riêng.

### 9.3. Recovery manifest do ứng dụng tự tạo

Một metadata manifest sau khi ứng dụng đã chốt một batch file:

~~~json
{
  "manifest_version": 1,
  "dataset": "orders-invoices",
  "batch_id": "invoice-batch-20261129-001",
  "committed_at": "2026-11-29T06:00:00Z",
  "db_checkpoint_ref": "rds-backup-or-log-reference",
  "nas_relative_path": "invoices/2026/11",
  "files": [
    {
      "name": "invoice-0001.pdf",
      "bytes": 10240,
      "sha256": "REPLACE_WITH_REAL_64_HEX_SHA256"
    },
    {
      "name": "invoice-0002.pdf",
      "bytes": 12288,
      "sha256": "REPLACE_WITH_REAL_64_HEX_SHA256"
    }
  ],
  "application_release_id": "orders-api-r20261129-02"
}
~~~

Đây là **metadata tự thiết kế**, không phải định dạng do Cloud Backup tạo ra. Mục tiêu: có nguồn kiểm tra file count/hash/version liên kết DB để xác định bản phục hồi có đủ không. Manifest cũng cần được bảo vệ theo retention/permission, nếu không việc mất manifest làm suy yếu kiểm chứng.

Lệnh **chỉ đọc** trên máy thử nghiệm đã mount bản phục hồi:

~~~bash
# Chỉ chạy trên đúng đường dẫn sandbox đã xác minh.
test -f /mnt/restore/invoices/2026/11/invoice-0001.pdf
stat /mnt/restore/invoices/2026/11/invoice-0001.pdf
sha256sum /mnt/restore/invoices/2026/11/invoice-0001.pdf

# Tổng số file mẫu, đối chiếu với manifest trước backup.
find /mnt/restore/invoices/2026/11 -type f | wc -l
~~~

Đối chiếu SHA-256 với **hash ghi nhận trước backup**, không dùng hash tự tính từ bản phục hồi làm chuẩn. Kiểm tra thêm PDF mở được, owner/ACL và bản ghi đơn hàng tương ứng trong DB test.

### 9.4. DB-aware backup với RDS hoặc database chạy trên ECS

Với **ApsaraDB RDS MySQL**, dùng backup/PITR theo engine và gói tính năng hỗ trợ. Với **self-managed MySQL/SQL Server/Oracle trên ECS**, cân nhắc Cloud Backup ECS Database Backup nếu engine phù hợp, hoặc native backup/transaction logs của database. **Không** dùng bản sao file DB đang mở ghi để đảm bảo transaction consistency.

Quy trình phục hồi DB:

1. Xác nhận thời điểm khôi phục mục tiêu, yêu cầu bảo toàn giao dịch và khả năng PITR/log.
2. Restore vào DB mới **cô lập** và giới hạn network/role, tránh nối nhầm vào production.
3. Kiểm tra schema migration, constraints, rows, indexes, transaction logs và ứng dụng có thể đọc/ghi an toàn.
4. Đối chiếu DB file references tới NAS/OSS; ghi rõ số record thiếu hoặc cần bù trừ.
5. Kiểm tra idempotency khi replay message queue sau phục hồi.
6. Nhớ rằng thao tác với hệ ngoài (thanh toán, gửi email, vận chuyển) **không tự đảo ngược** khi DB được restore về quá khứ.

## 10. Lập chiến lược phục hồi cho từng mức sự cố

### 10.1. Bảng chọn hướng restore

| Sự cố | Dữ liệu bị ảnh hưởng | Phục hồi khuyến nghị | Điều cần bảo toàn |
| --- | --- | --- | --- |
| Xóa nhầm file hóa đơn | Một file trong NAS | NAS file restore vào path tách biệt | File mới hơn, quyền ACL, DB metadata |
| Sửa sai config trên ECS | Một thư mục cấu hình | Git/IaC hoặc ECS File Backup | Secret refs, release version, thay đổi mới |
| System disk ECS hỏng | OS/instance | Clone instance/disk từ ECS backup/custom image | Instance/network config, disk IDs |
| Data disk ECS lỗi | Local data | Restore từ snapshot/backup point vào disk mới | Dữ liệu sau recovery point |
| NAS file system bị xóa | NAS file và mount config | Tạo NAS mới + restore file + tái lập mount target | Quyền, NFS/SMB, UID/GID, ACL |
| Đơn hàng DB bị sửa | RDS data | RDS backup/PITR và reconciliation | External side effects, binlog/log |
| Ransomware | Máy/file/identity có thể bị xâm nhập | Cô lập, chọn **điểm backup sạch**, restore tách biệt | Forensic evidence, credential revocation |
| Hỏng một vùng | Nhiều lớp và network | Backup đã replicate + DR environment + failover | KMS, quota, IAM, DNS, traffic cutover |

**Restore into original** chỉ phù hợp khi đã xác minh phạm vi và cho phép ghi đè. Khi chưa rõ, ưu tiên clone/restore vào **môi trường cô lập**. Mọi recovery ở production phải có người chịu trách nhiệm quyết định điểm khôi phục và chấp nhận data loss.

### 10.2. Quy trình khôi phục end-to-end

~~~mermaid
flowchart TD
    I["Incident hoặc restore drill"] --> Q["Xác định phạm vi, RPO/RTO và recovery point"]
    Q --> P["Dừng ghi / bảo toàn dữ liệu nếu cần"]
    P --> N["Tạo instance/disk/NAS/DB đích cô lập"]
    N --> K["Xác minh quyền RAM, key KMS, network, quota"]
    K --> R["Restore ECS + NAS + DB theo từng cơ chế"]
    R --> C["Kiểm tra filesystem, checksum, schema"]
    C --> J["Reconcile DB - NAS - queue"]
    J --> T["Java smoke tests + business tests + security"]
    T --> D{"Đạt tiêu chí?"}
    D -- "Không" --> F["Điều tra, chọn điểm/khắc phục phù hợp"]
    F --> Q
    D -- "Có" --> A["Phê duyệt cutover ALB/DNS/traffic"]
    A --> M["Giám sát, báo cáo RPO/RTO, cleanup"]
~~~

Thứ tự thực tế phụ thuộc dependency. Với một ứng dụng dùng RDS và NAS, có thể cần tạo network, NAS mount và DB đích trước khi app được khởi động. **Không mở lại traffic khi đang restore** hoặc khi chưa xác minh data consistency.

### 10.3. Checklist hậu kiểm

| Nhóm | Bằng chứng cần có |
| --- | --- |
| **ECS** | Instance boot, disks mount, systemd/JVM, patch/OS, network, RAM role |
| **NAS** | File system, mount target, VPC/SG, NFS/SMB, owner/ACL, file count/hash |
| **RDS** | Version/schema, constraints/indexes, record counts, test queries, restore cutoff |
| **Java app** | Readiness/live, DB connectivity, NAS reads, environment/secrets, không lỗi startup |
| **Business** | Tạo/đọc đơn giả, đọc hóa đơn, event replay đúng, không duplicate side effects |
| **Security** | KMS, key access, dữ liệu không nhiễm mã độc, role đúng, không lộ public service |
| **Observability** | SLS/ARMS/CloudMonitor và audit trail hoạt động, alert route đúng |
| **Cutover** | ALB backend/health, DNS, TTL, client caching và rollback plan |
| **Cost** | Resource mới và bản clone tạm, traffic replication, kế hoạch cleanup |

## 11. Tính RPO/RTO bằng dữ liệu thật, không đoán

### 11.1. Data loss window

Giả sử NAS backup point cuối hợp lệ có mốc **09:12**, sự cố xảy ra lúc **10:05**. **Recovery-point lag** bằng **53 phút**, chưa tính dữ liệu bị ghi nhưng chưa commit/replication lag. Nếu job 10:00 đang chạy mà chưa tạo recovery point hợp lệ, không dùng 10:00 làm bằng chứng đã bảo vệ.

~~~text
recovery_point_lag = incident_time - last_usable_recovery_point_time
RPO đạt khi recovery_point_lag <= RPO mục tiêu
~~~

Cần xác định timestamp backup là lúc chụp trạng thái nào (start, capture point hay completed). Với RDS PITR, điểm có thể khác mốc full backup nếu log-based recovery còn hiệu lực.

### 11.2. RTO end-to-end

Ví dụ mục tiêu RTO 4 giờ:

| Công đoạn | Thời gian minh họa |
| --- | ---: |
| Phát hiện, triage, xác định phạm vi | 15 phút |
| Chọn recovery points, phê duyệt | 15 phút |
| Tạo ECS/NAS/DB đích, network và quyền | 40 phút |
| Restore và kiểm tra dữ liệu thô | 80 phút |
| Reconcile, kiểm thử Java và nghiệp vụ | 45 phút |
| Cutover, giám sát và buffer dự phòng | 45 phút |
| **Tổng** | **240 phút (4 giờ)** |

Không phải tốc độ cam kết của Cloud Backup. RTO phụ thuộc volume data, số lượng file nhỏ, bandwidth, quota, KMS và cold restore. Phải đo qua diễn tập.

### 11.3. Biên bản diễn tập

~~~yaml
# Mẫu biên bản nội bộ, không phải Cloud Backup API.
drill_id: DRILL-2026-Q4-ORDERS-01
service: orders-api
environment: isolated-lab
incident_time: "2026-11-29T01:00:00Z"
test_started_at: "2026-11-29T01:00:00Z"
recovery_points:
  ecs_instance: ecs-point-example
  nas_files: nas-point-example
  rds_database: rds-pitr-point-example
measured:
  recovered_data_cutoff: "2026-11-29T00:25:00Z"
  app_ready_at: "2026-11-29T03:35:00Z"
  actual_rpo_minutes: 35
  actual_rto_minutes: 155
checks:
  ecs_boot: pass
  nas_hashes: pass
  db_schema: pass
  orders_api: pass
  db_nas_reconciliation: pass
owner: commerce-platform
evidence_ref: INTERNAL_DRILL_REPORT
~~~

Số đo giả lập này nhất quán với `incident_time` và `app_ready_at`. Ở thực tế, mỗi dataset có recovery cutoff riêng; không nên đưa một RPO tổng thể nếu không xác định dữ liệu giao dịch quan trọng nhất đã phục hồi tới đâu.

## 12. Bảo vệ backup trước xóa nhầm, lạm quyền và ransomware

### 12.1. Phân quyền, backup vault và khóa mã hóa

- Dùng RAM roles/service-linked roles được Cloud Backup yêu cầu; phân biệt quyền tạo backup, xem metadata, restore và **xóa vault/snapshot**.
- Không lưu AccessKey/password trong Java source hoặc script backup; ưu tiên STS, instance role và KMS/Secrets Manager.
- Đặt người phê duyệt thao tác restore ghi đè production, thay IAM/RAM hoặc giảm retention.
- Audit thay đổi backup policy, vault/permissions, lịch tự động và snapshot deletion khi nguồn hỗ trợ; alert các thao tác bất thường.
- Cân nhắc tách backup khỏi quyền xóa của production operators/account; đánh giá vùng/account DR theo khả năng và yêu cầu dữ liệu.

**Encryption:** Nguồn backup, vault và snapshots có cơ chế mã hóa/KMS tùy sản phẩm. Runbook phải ghi rõ key ở nguồn/đích và quyền giải mã, nhất là cross-region. Một backup point không còn KMS key tương ứng có thể trở thành **không thể phục hồi** dù dữ liệu vẫn được lưu.

### 12.2. Immutable Backup và giới hạn

Cloud Backup có **Immutable Backup** cho một số **general backup vaults/policies** và **ECS Instance Backup Policies**. Theo tài liệu hiện hành:

- Khi bật ở general backup policy/vault được hỗ trợ, những backup points hiện có và mới trong vault có thể được khóa theo retention.
- Với ECS Instance Backup Policy, chỉ **backup points mới** được tạo sau khi bật mới bị khóa; các điểm cũ không tự được bảo vệ theo cách này.
- Một số **free-trial backup vault types**, gồm NAS Backup Free for 30 days, không hỗ trợ immutable backup. Kiểm tra vault type trước khi thiết kế.
- Khi immutability được bật, có thể **không tắt được** trước khi backup hết hạn và không thể xóa dữ liệu sớm; cần chọn retention và kiểm tra chi phí.

Không suy luận mọi snapshot hoặc archive backup đều bất biến. Immutability cũng **không bảo đảm backup sạch** nếu ransomware đã mã hóa dữ liệu trước điểm chụp. Hãy kiểm tra lịch sử và dấu hiệu nhiễm mã độc, và bảo toàn evidence khi sự cố được phát hiện.

### 12.3. Cross-region và cross-account

Cloud Backup hỗ trợ các mô hình sao chép tới vùng khác theo **loại backup và policy**. Với ECS Instance Backup, có cơ chế liên quan tới snapshot replication; với general backup vault, dữ liệu có thể được sao chép **bất đồng bộ** tới vault đích. Không dùng một workflow duy nhất cho mọi nguồn.

Trước khi tin một kế hoạch DR, kiểm tra:

1. Nguồn có được phép bật cross-region/cross-account restore hoặc vault replication không?
2. Bản **đã có trước** khi bật replication có được sao chép không, hay chỉ các backup points **sau đó**?
3. Backup vault/disk ở vùng đích có key KMS tương ứng và permission khôi phục không?
4. Phí storage, egress/transfer, replication và restore test đã được tính chưa?
5. Vùng đích có quota ECS, NAS, RDS, VPC/ALB, image JAR và secrets không?
6. Nếu region nguồn hoàn toàn không truy cập được, đường khôi phục có phụ thuộc vào API/source metadata còn ở vùng nguồn không?

**RPO của vùng dự phòng có thể lớn hơn RPO backup nguồn** vì replication bất đồng bộ. Cần đo `last_replicated_recovery_point_time` riêng cho DR.

## 13. Giám sát năng lực sao lưu và khôi phục

Một hệ thống có lịch backup tự động vẫn có thể mất khả năng phục hồi khi client không chạy, backup vault hết quyền, source path đổi, số file tăng đột biến hoặc nhiều job `Partially Completed` bị bỏ qua.

### 13.1. Những tín hiệu cần cảnh báo

| Tín hiệu | Nguồn chính | Hành động |
| --- | --- | --- |
| Backup job `Failed` | Cloud Backup history/status | Kiểm tra source, storage, quota, network, KMS và permission |
| Backup job `Partially Completed` | ECS/NAS file backup report | Lấy danh sách file lỗi, xác định có file critical không |
| Không có recovery point mới đúng hạn | Backup catalog + job history | So sánh lag với RPO, báo nhóm sở hữu |
| ECS backup thiếu disk quan trọng | Recovery point scope | Đánh giá coverage, cập nhật backup plan |
| ECS file backup client `Not Activated` | Client status | Kiểm tra cài đặt, quyền, network và tài nguyên máy |
| NAS backup path missing | NAS backup job error | Kiểm tra NAS file system/path có bị xóa hoặc đổi không |
| Restore job lỗi | Cloud Backup restore history | Xem destination path, storage, quyền, conflict policy |
| Backup point không replicate đúng hạn | Replication status | Đánh giá DR RPO, sửa cấu hình và quota |
| Backup policy/retention bị đổi | Audit/ActionTrail khi có sự kiện hỗ trợ | So với change ticket, kiểm tra rủi ro xóa sớm |
| Diễn tập restore quá hạn | Sổ vận hành / service catalog | Mở task cho service owner, không coi đạt trạng thái "protected" |

**Hai loại cảnh báo dễ bị bỏ sót:**

1. **Backup không chạy:** Không có job `Failed` vì lịch đã bị gỡ hoặc policy không còn gắn nguồn. Cần giám sát lần backup thành công mới nhất.
2. **Restore không được kiểm chứng:** Backup jobs đều xanh nhưng môi trường restore test đã không hoạt động nhiều tháng. Cần một chỉ số riêng cho `last_verified_restore_at`.

### 13.2. Dashboard tối thiểu

Đề xuất theo từng dataset:

~~~json
{
  "dataset_id": "nas-invoice-files",
  "service": "orders-api",
  "source": "general-purpose-nas",
  "owner_team": "commerce-platform",
  "target_rpo_minutes": 60,
  "target_rto_minutes": 240,
  "last_backup_status": "Completed",
  "last_usable_recovery_point_at": "2026-11-29T05:00:00Z",
  "last_replicated_recovery_point_at": "2026-11-29T04:00:00Z",
  "last_restore_drill_at": "2026-10-01T02:00:00Z",
  "restore_drill_result": "passed",
  "coverage_state": "observed",
  "policy_ref": "backup-policy-example"
}
~~~

Đây là **schema dashboard nội bộ**, không phải JSON Cloud Backup tự phát ra. Tính `recovery_point_lag` dựa trên thời gian hiện tại và **điểm phục hồi có thể sử dụng**, không dựa vào lần job được lên lịch. Với source không có cross-region replication, đánh dấu `not_configured` thay vì phát sinh một timestamp giả.

Có thể sử dụng CloudMonitor, SLS, ActionTrail và cơ chế notification/API của Cloud Backup theo quyền hiện có; kiểm tra thực tế tính năng phát sự kiện trong region trước khi thiết kế pipeline thu thập. Nếu chọn polling job status, cần rate limit, phân trang và cảnh báo khi API không truy cập được.

### 13.3. Ai nhận cảnh báo?

- **P0/P1:** Mất mọi điểm khôi phục cho nguồn dữ liệu Tier-1 hoặc backup retention/immutability bị phá bất thường → trực SRE/cloud security + data owner.
- **P2:** Một plan fail nhưng vẫn còn điểm lành trong RPO và có thể chạy lại → on-call của ứng dụng/storage.
- **P3:** Trào lưu tăng dung lượng, quét NAS chậm hoặc cảnh báo cần tối ưu retention → ticket/capacity review.

Mức ưu tiên là **đề xuất vận hành**, không phải severity mặc định của Alibaba Cloud. Giảm nhiễu bằng grouping theo `dataset_id + source + failure_type`; không gom tất cả backup jobs thành một incident duy nhất làm che nguồn quan trọng.

## 14. Chi phí và khả năng mở rộng của backup

### 14.1. Thành phần phí cần dự tính

| Thành phần | Chi phí có thể phát sinh | Gợi ý kiểm soát |
| --- | --- | --- |
| **ECS Instance Backup** | Cloud Backup software/orchestration + storage của snapshot service | Chọn đúng nguồn disk, retention và tránh plan snapshot xung đột |
| **ECS disk snapshot** | Dung lượng snapshot được lưu, thời gian giữ | Chỉ giữ đủ recovery window và các mốc có ý nghĩa |
| **ECS File Backup** | Client/software usage + backup vault storage | Loại cache/tmp, tránh backup NAS/OSS mount trùng |
| **NAS Backup** | Vault/storage và phí theo chính sách sử dụng | Chia path hợp lý, theo dõi số file, cân đối lịch/retention |
| **Cross-region replication** | Storage đích và transfer/egress khi áp dụng | Dành cho dữ liệu/tier có yêu cầu DR, đo lag thực |
| **Immutability** | Không thể giảm retention/delete sớm | Đặt retention chính xác trước khi bật lock |
| **Restore drill** | ECS/NAS/RDS clone, vùng mạng, quét virus, traffic | Dự toán lab, TTL và quy trình dọn sau xác minh |
| **KMS và bảo mật** | Key/requests/storage tùy gói và cách dùng | Kiểm tra đơn giá thực trong account/region |

Kích hoạt Cloud Backup có thể miễn phí, nhưng **dịch vụ backup và tài nguyên liên quan vẫn có phí**. Giá thực phụ thuộc region, edition, dung lượng thay đổi, số file, lưu trữ và dịch vụ phục hồi; đối chiếu trang Pricing/Billing và Expenses and Costs trước khi thiết kế chính sách.

### 14.2. Tối ưu mà không đánh mất đường khôi phục

- Loại trừ **cache, temp, artifact có thể tái tạo**, tránh lưu cả đĩa ECS nếu chỉ cần vài thư mục nhưng vẫn phải bảo vệ boot/config ở lớp khác.
- Không để **ECS File Backup và NAS Backup** vô tình thu cùng dữ liệu mounted gây chi phí gấp đôi.
- Sử dụng incremental backups/retention phù hợp **cơ chế sản phẩm**; với NAS nhiều file nhỏ, tính cả phí/độ trễ scan metadata.
- Đặt backup theo **dataset RPO** thay vì một lịch chung. Dữ liệu hóa đơn có thể khác cache và config.
- Giữ thêm điểm sạch trong khoảng thời gian phát hiện ransomware trễ; không xóa mọi bản cũ chỉ vì có bản mới.
- Với môi trường restore lab, cấp tài nguyên đủ để đo RTO **thực tế**, không dùng máy quá yếu làm sai lệch kết luận.
- Kiểm tra cloud disks còn snapshot storage phí, backup vault cross-region còn dữ liệu, ECS clone/NAS mới chưa dọn sau diễn tập.
- Không giảm quota/backup retention bằng automation không qua change review khi dữ liệu có yêu cầu tuân thủ.

## 15. Bài thực hành: sao lưu và khôi phục ECS + NAS

**Đề bài:** Trên một môi trường **sandbox được phép**, xây đường backup và restore cho một ECS có cloud disk cùng một General-purpose NAS test file system. Chỉ tạo **dữ liệu giả**, không xóa/ghi đè dữ liệu production hoặc cấu hình mạng quan trọng. Nếu không có quyền tạo tài nguyên trả phí, có thể làm **mô phỏng** và ghi rõ kết quả nào chưa được chạy.

### 15.1. Chuẩn bị

1. Chọn account/region/zone, kiểm tra quota, disk type và chi phí ECS/NAS/vault/snapshot.
2. Chuẩn bị một thư mục local trên ECS (ví dụ `/data/orders-lab`) và một thư mục trên NAS đã mount (ví dụ `/mnt/orders-lab-nas/invoices`).
3. Tạo bộ dữ liệu giả gồm ít nhất 10 files JSON/PDF/CSV, có checksum và file count ghi **trước backup**.
4. Lập bảng `dataset_id`, source path, disk/NAS ID, backup owner, RPO/RTO lab, retention và chính sách cleanup.
5. Đặt mục tiêu minh họa **RPO ≤ 4 giờ, RTO ≤ 90 phút** cho dataset lab nhỏ, không mặc định áp dụng production.

### 15.2. Các bước tiến hành

**Bước A — ECS backup.** Chọn một chiến lược chính: **ECS Instance Backup** hoặc **direct disk snapshot**. Tạo điểm khôi phục đúng scope; ghi disk type và consistency đạt được. Nếu muốn thử ECS File Backup thì đặt plan riêng cho path local và loại trừ NAS mounted.

**Bước B — NAS backup.** Tạo NAS Backup plan/backup policy cho đường dẫn mẫu. Quan sát job, lấy recovery point ID, thời điểm backup và kết quả file scan.

**Bước C — Thay đổi dữ liệu an toàn.** Trên bản sao lab, đổi tên hoặc cập nhật một file giả sau backup. Không xóa file gốc nếu chưa có bản lưu và phê duyệt nội bộ. Ghi timestamp để tính RPO.

**Bước D — ECS restore.** Tạo **disk clone/ECS clone** mới từ recovery point. Kiểm tra có đủ files, JDK/config/runtime và checksum. Không rollback disk gốc chỉ để kiểm thử.

**Bước E — NAS restore.** Restore dữ liệu NAS vào một **directory khác hoặc NAS mới**; không chọn overwrite trên nguồn. Kiểm tra file count, hash, ownership, ACL và mount target.

**Bước F — Application test.** Viết/chạy test Java nhỏ hoặc quy trình đọc file mô phỏng để kiểm tra JSON/PDF, dữ liệu liên kết DB sandbox, file không có bản ghi và bản ghi thiếu file. Nếu không dựng DB, nêu rõ giới hạn consistency chưa kiểm chứng.

**Bước G — Lỗi có kiểm soát.** Mô phỏng một job `Partially Completed` bằng dữ liệu giả hoặc phân tích report lỗi; soạn runbook xử lý client/network/path/KMS, không cố tình tắt backup production.

**Bước H — Tính RPO/RTO.** Ghi mốc `incident_time`, `recovery_point_time`, `app_ready_time`, thời điểm chạy smoke test và kích thước dữ liệu. Tính RPO/RTO dựa trên các mốc thực.

**Bước I — Cleanup.** Lưu kết quả test và biên bản; chỉ dọn clone/lab sau khi đã xem retention và chủ sở hữu của backup points. Đối chiếu billing.

### 15.3. Ma trận kiểm thử

| Test | Điều kiện | Kết quả mong đợi |
| --- | --- | --- |
| T01 | ECS có system + data disk | Backup point thể hiện scope và consistency |
| T02 | Instance có non-ESSD disk | Không tuyên bố cross-disk application consistency |
| T03 | Mounted NAS xuất hiện trong ECS file paths | Không backup trùng khi đã có NAS plan riêng |
| T04 | NAS source path không tồn tại | Job lỗi được ghi nhận, có người nhận cảnh báo |
| T05 | File được cập nhật sau recovery point | Restore không ghi đè bản mới nếu chưa duyệt |
| T06 | Clone ECS/disk | Boot/mount/file hash đúng |
| T07 | Restore NAS sang nơi mới | File đúng và mount target được tạo riêng |
| T08 | Thiếu quyền đọc/ghi hoặc KMS key | Job/restore không được ghi PASS giả |
| T09 | File có dấu hiệu ransomware giả lập | Chọn điểm lành và quy trình scan/cô lập |
| T10 | DB record tham chiếu file NAS bị thiếu | Reconciliation phát hiện discrepancy |
| T11 | Backup quá hạn RPO | Dashboard báo recovery-point lag |
| T12 | NAS restore thành công nhưng Java không đọc được | Restore drill **FAILED** cho đến khi sửa quyền/mount |
| T13 | Bản DR chưa replicate kịp | Không coi recovery point DR là sẵn sàng |
| T14 | Cleanup lab | Không đụng vào backup/instance production |

### 15.4. Tiêu chí nghiệm thu

- Có backup catalog nêu nguồn, scope, policy, lịch, retention, người quản lý và recovery point ID.
- Có bằng chứng một điểm sao lưu ECS và một điểm NAS đã được tạo, hoặc ghi rõ `not_executed` nếu chỉ mô phỏng.
- Có bằng chứng restore vào môi trường cô lập và kiểm tra hash/size/file count/quyền.
- Giải thích được sự khác nhau giữa **crash-, filesystem-, application-consistency** và giới hạn của loại backup đã dùng.
- Tính được RPO/RTO hoặc báo `not_measured`; không trình bày mục tiêu như số đo thực.
- Có test đọc dữ liệu từ app Java và đối soát NAS–DB ở mức bài tập.
- Có runbook và cảnh báo cho backup failed/partial/overdue, restore fail, logging gap.
- Có kiểm tra RAM/KMS, mã hóa, chi phí và quyết định retention.
- Có kế hoạch cleanup và lưu lịch sử/tài liệu để người khác lặp lại diễn tập.

## 16. Lỗi thiết kế thường gặp

1. **Tưởng snapshot ECS đã backup cả NAS/RDS:** Các nguồn dữ liệu bên ngoài disk scope vẫn bị mất.
2. **Lẫn lộn crash-consistent và app-consistent:** Filesystem có thể mount nhưng DB/app chưa chắc có transaction hợp lệ.
3. **Dùng copy file làm database backup nóng:** Không có cơ chế transaction log/consistent cut.
4. **Chạy backup cấp instance và snapshot trực tiếp xung đột cùng disk:** Làm lệch lịch/chi phí/rủi ro.
5. **Không xét ESSD/non-ESSD:** Multi-disk recovery point có giới hạn nhất quán.
6. **Bật Linux app-consistency nhưng hook không đúng:** Không đạt cam kết consistency.
7. **Bỏ qua job Partially Completed:** Mất đúng file quan trọng mà dashboard vẫn nhìn "có backup".
8. **Gồm NAS mounted trong ECS File Backup và NAS Backup:** Dữ liệu trùng, chi phí tăng.
9. **Chỉ restore file NAS mà không tạo lại mount target:** Java không truy cập được nguồn sau DR.
10. **Restore đè lên production trước khi kiểm tra:** Ghi mất bản mới hoặc tái phát ransomware.
11. **Không có file manifest/checksum:** Khó chứng minh dữ liệu được phục hồi đúng nội dung.
12. **Không xét DB–NAS–queue consistency:** Hóa đơn thiếu file, file orphan, consumer xử lý trùng.
13. **Không lưu version JAR/config/schema:** Dữ liệu phục hồi không tương thích ứng dụng hiện tại.
14. **Giữ chỉ bản backup mới nhất:** Bản sạch có thể hết hạn trước khi phát hiện sự cố.
15. **Dùng cùng quyền admin production để xóa toàn bộ backup:** Rủi ro mất toàn bộ điểm khôi phục.
16. **Quên KMS/quota vùng đích:** Có bản backup nhưng restore cross-region thất bại.
17. **Chỉ theo dõi job fail, không theo dõi overdue:** Lịch ngừng chạy nhưng không tạo sự kiện lỗi.
18. **Không diễn tập restore:** RPO/RTO chưa bao giờ được đo và có thể không đạt khi cần thật.
19. **Coi restore Completed là đã phục hồi nghiệp vụ:** DB, mounts, ALB, secrets và file ACL có thể vẫn sai.
20. **Xóa backup points/vault trước retention hoặc cleanup sai scope:** Tạo khoảng trống bảo vệ dữ liệu.

## 17. Tài liệu Alibaba Cloud tham khảo

Các liên kết dưới đây dùng để đối chiếu chức năng trên tài khoản/region/edition thực tế:

- [Cloud Backup — ECS backup overview](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/ecs-backup-overview): các phương án instance, file, database backup trên ECS.
- [Cloud Backup — Back up ECS instances](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-ecs-instances): snapshot-based agentless backup, policies, application consistency.
- [Cloud Backup — ECS Instance Backup vs Snapshot Service](https://www.alibabacloud.com/help/en/cloud-backup/support/what-are-the-differences-between-ecs-instance-backup-and-the-snapshot-service): khác biệt và cảnh báo tránh lịch snapshot xung đột.
- [Cloud Backup — Get started with ECS Instance Backup](https://www.alibabacloud.com/help/en/cloud-backup/getting-started/get-started-with-ecs-instance-backup): backup, restore, clone và nguyên tắc tính phí.
- [ECS — Snapshot consistency group overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-consistency-group-overview/): giới hạn ESSD, same zone, multi-attach.
- [ECS — Create application-consistent snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/create-application-consistent-snapshots-in-the-ecs-console): Linux scripts/Windows VSS và Cloud Assistant.
- [ECS — Backup and disaster recovery solutions](https://www.alibabacloud.com/help/en/ecs/user-guide/disaster-recovery-solutions): snapshot, image, async replication và Cloud Backup.
- [Cloud Backup — Back up files on ECS](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-files-from-an-ecs-instance): file backup client V2.0 và backup plans.
- [Cloud Backup — Restore ECS files](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/restore-files-to-an-ecs-instance): restore paths, destinations, conflict policies và limitations.
- [Cloud Backup — General-purpose NAS Backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/back-up-a-nas-file-system): NAS source paths, backup policies và restore.
- [NAS — Back up General-purpose NAS files](https://www.alibabacloud.com/help/en/nas/user-guide/back-up-files-from-a-general-purpose-nas-file-system): file-only recovery, không bao gồm mount target và cấu hình NAS.
- [Cloud Backup — NAS quick start](https://www.alibabacloud.com/help/en/cloud-backup/getting-started/get-started-with-alibaba-cloud-nas-backup): full/incremental, restore vùng nguồn và vùng đích.
- [Cloud Backup — Immutable backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/immutable-backup): phạm vi vault/policy, khác biệt ECS instance backup.
- [Cloud Backup — Cross-region backup](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/cross-region-backup): asynchronous vault replication.
- [Cloud Backup — Manage backup policies](https://www.alibabacloud.com/help/en/cloud-backup/user-guide/manage-backup-policies): interval, retention, encryption và replication.


