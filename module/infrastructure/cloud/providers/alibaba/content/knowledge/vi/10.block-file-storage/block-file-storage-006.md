# Snapshot disk và tính nhất quán của ứng dụng trên Alibaba Cloud

> **Chương:** Lưu trữ khối và tệp
>
> **Module:** `CLOUD_PROVIDERS_ALIBABA`
>
> **Bối cảnh:** Tìm hiểu xây dựng và vận hành ứng dụng trên Alibaba Cloud từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless và tích hợp sự kiện. Người học thực hành thiết kế hạ tầng an toàn, có khả năng mở rộng, giám sát và kiểm soát chi phí.

Một máy chủ ECS chạy ứng dụng Spring Boot ghi tệp vào một cloud disk. Đội vận hành tạo snapshot trước khi nâng cấp; tác vụ hoàn tất, snapshot hiển thị trong console. Nhưng khi phục hồi, ứng dụng không khởi động được vì một phần dữ liệu chỉ nằm trong bộ nhớ hoặc transaction log ở một disk khác. **Một snapshot tồn tại không đồng nghĩa với một bản khôi phục ứng dụng nhất quán.**

Alibaba Cloud ECS Snapshot giúp lưu trạng thái dữ liệu trên **cloud disk tại một thời điểm**, nhưng mức bảo vệ thực tế phụ thuộc vào **đối tượng được chụp**, **các disk có liên quan**, **cách ứng dụng ghi dữ liệu**, **bộ đệm I/O**, và **thứ tự phục hồi**. Bài học này giải thích snapshot đơn disk, snapshot consistency group, application-consistent snapshot và cách thiết kế kiểm thử restore có thể kiểm chứng được.

**Phạm vi quan trọng:** Bài tập chủ yếu áp dụng cho **cloud disks gắn ECS**, gồm system disk và data disk. **NAS** là file storage và có quy trình snapshot/backup riêng; **RDS** là database managed service có cơ chế backup/PITR riêng; **OSS** là object storage có versioning/lifecycle/replication. Không sử dụng ECS disk snapshot để khẳng định đã bảo vệ tất cả dịch vụ dữ liệu khác.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **snapshot**, backup, image, replica và bản sao DR; xác định dữ liệu thực sự nằm trong cloud disk nào.
2. Giải thích snapshot **crash-consistent**, **file-system-consistent**, **application-consistent** và tính nhất quán **đồng thời nhiều disk**.
3. Đọc đúng ý nghĩa của `RPO`, `RTO`, thời điểm snapshot, TTL retention và trạng thái upload/instant access.
4. Chọn snapshot một disk hay **snapshot-consistent group** cho nhiều ESSD, hiểu giới hạn cùng AZ, disk type và multi-attach.
5. Chuẩn bị ứng dụng cho snapshot nhất quán: tạm dừng ghi/quiesce, flush dữ liệu, phối hợp database, WAL, pre/post scripts hoặc Windows VSS.
6. Tạo và theo dõi snapshot thủ công, tự động, group; phân biệt **snapshot created/available** với **application restore verified**.
7. Phục hồi an toàn bằng cách tạo **disk mới từ snapshot** hoặc rollback **disk gốc** khi đáp ứng điều kiện, biết nguy cơ mất dữ liệu và xung đột UUID.
8. Thiết kế lịch snapshot, retention, cross-region copy, kiểm soát IAM/KMS, giám sát, chi phí và diễn tập định kỳ.

## 2. Snapshot đang bảo vệ dữ liệu nào?

### 2.1. Các lớp dữ liệu trong một ứng dụng

Xét API Spring Boot:

- `/opt/app/application.jar` nằm trên **system disk** của ECS.
- `/srv/uploads` chứa file người dùng trên **data disk**.
- Một tác vụ chuyển đổi video dùng thư mục tạm `/tmp` hoặc local ephemeral storage.
- Giao dịch nằm trên **ApsaraDB RDS MySQL**.
- Ảnh đã hoàn tất upload nằm trên **OSS**.
- Trạng thái session/cache nằm trong Tair/Redis hoặc bộ nhớ ứng dụng.

Snapshot data disk `/srv/uploads` **không** lưu mọi thành phần ở trên. Nó chỉ ghi nhận các block thuộc disk đó. Nếu một giao dịch ứng dụng gồm vừa ghi MySQL, vừa ghi file và đẩy event, một disk snapshot duy nhất không thể đảm bảo toàn bộ các hệ thống đang cùng ở một mốc nghiệp vụ.

| Dữ liệu/tài nguyên | Cơ chế bảo vệ phù hợp | Tại sao không chỉ dùng ECS disk snapshot? |
|---|---|---|
| Linux OS, cấu hình, binary trên ECS system disk | Snapshot system disk; image/Infrastructure-as-Code; backup cấu hình | Chụp system disk không chụp data disk |
| Dữ liệu file trên ECS data disk | Cloud disk snapshot, snapshot group nếu dùng nhiều disk | Cần bảo vệ buffer, metadata và các disk liên quan |
| Dữ liệu trên nhiều disk/LVM/RAID | Snapshot-consistent group + quiesce theo ứng dụng | Snapshot từng disk ở thời điểm khác nhau có thể không nhất quán |
| RDS MySQL/SQL Server | RDS native backup/PITR, HA, log theo engine | RDS không phải ECS disk do người dùng gắn vào instance |
| OSS bucket | OSS versioning, replication, backup và lifecycle theo yêu cầu | Disk snapshot không ghi lại object ngoài ECS |
| NAS file system | NAS snapshot/backup nếu loại file system và Region hỗ trợ | NAS là dịch vụ file storage riêng, không phải ECS block disk |
| Ephemeral/local disk/temporary file | Tái tạo hoặc lưu dữ liệu bền vững ở dịch vụ khác | Không phải mọi loại local/ephemeral disk được ECS Snapshot hỗ trợ |

**Câu hỏi đầu tiên trước khi lập lịch:** “Nguồn chân lý của nghiệp vụ nằm ở đâu, và nếu khôi phục một disk về 02:00 thì các thành phần còn lại đang ở thời điểm nào?”

### 2.2. Snapshot, backup, replica và image

| Khái niệm | Chức năng | Giới hạn quan trọng |
|---|---|---|
| **Disk snapshot** | Trạng thái block của một cloud disk tại một thời điểm | Mức nhất quán phụ thuộc cách chụp; không có dữ liệu ngoài disk |
| **Snapshot-consistent group** | Tạo điểm chụp nhất quán theo thời gian cho nhiều ESSD | Mặc định chỉ có crash consistency, không tự hiểu transaction của DB |
| **Application-consistent snapshot** | Phối hợp ứng dụng/OS để flush và tạm dừng ghi trước mốc chụp | Phụ thuộc scripts/VSS và sự phối hợp thực tế; phải kiểm thử restore |
| **Backup ứng dụng/database** | Bản phục hồi theo logic nghiệp vụ, có thể gồm full + logs/PITR | Cần tổ chức job, catalog, retention và kiểm tra tính hợp lệ |
| **Replication** | Sao chép gần thời gian thực sang nơi khác | Lỗi xóa hoặc ghi sai có thể được nhân bản; không thay bản lưu lịch sử |
| **Custom image** | Mẫu tạo ECS mới từ system disk/configuration được hỗ trợ | Không tự đảm bảo sao lưu data disk và các hệ thống bên ngoài |
| **Disaster recovery plan** | Quy trình phục hồi toàn hệ thống theo RPO/RTO | Cần network, tài khoản, keys, endpoint, DNS, dữ liệu và diễn tập |

Snapshot dùng dữ liệu block và thường **incremental** để tiết kiệm dung lượng: snapshot đầu là bản tham chiếu đầy đủ, những lần sau lưu thay đổi/new blocks. Mỗi snapshot vẫn có thể phục hồi được trạng thái đầy đủ mà nó đại diện; **không được tự xóa “snapshot đầu” theo cách thủ công ở lớp lưu trữ**. Việc quản lý chuỗi block do dịch vụ thực hiện.

Alibaba Cloud lưu dữ liệu ECS snapshot trong hạ tầng OSS do dịch vụ quản lý, **không hiển thị bucket tương ứng cho người dùng**; không thể thay bằng một OSS bucket tùy chọn hay tải trực tiếp snapshot như file ZIP.

## 3. Ba cấp độ nhất quán: crash, file system và application

### 3.1. Crash-consistent: tương đương cúp điện tại mốc snapshot

**Crash-consistent snapshot** phản ánh những block đã thực sự được ghi xuống storage tại thời điểm chụp, không bao gồm dữ liệu chỉ còn trong bộ nhớ ứng dụng/OS. Alibaba Cloud ECS **manual single-disk snapshot mặc định là crash-consistent**.

Giả sử chương trình thực hiện:

1. Nhận request upload file.
2. Ghi một phần file vào page cache của Linux.
3. Ghi metadata “upload hoàn tất” vào database.
4. Snapshot disk được kích hoạt trước khi bytes còn trong bộ nhớ xuống disk.
5. ECS bị lỗi; restore và phát hiện metadata có nhưng file không đủ.

Crash consistency **không** tương đương một “bản backup logic đã cam kết thành công” đối với mọi ứng dụng. File system có journaling như ext4/XFS có thể replay journal để sửa metadata sau sự cố; nhưng journaling không đảm bảo dữ liệu transaction của ứng dụng trên nhiều file/disk cùng nhất quán.

**Khi phù hợp:** máy stateless có thể tạo lại từ image, file ít cập nhật, hoặc khi hệ thống chấp nhận quá trình crash recovery và có test xác nhận.

### 3.2. File-system-consistent: ổn định cấu trúc file system

File-system consistency hướng tới việc đảm bảo cấu trúc filesystem phản ánh mốc ghi hợp lệ, ví dụ bằng cơ chế flush/quiesce của OS khi snapshot point được chụp. Linux có các kỹ thuật `sync`/`fsfreeze`; Windows có VSS. Tuy nhiên:

- File system-consistent **không** đảm bảo database đã commit đồng bộ transaction, checkpoint hoặc flush WAL đúng thứ tự nghiệp vụ.
- Một process giữ buffer riêng không bắt buộc đã đưa mọi trạng thái cần thiết ra filesystem chỉ vì đã gọi `sync`.
- Khi có nhiều filesystem/disk, cần đảm bảo mốc giữa chúng đồng thời, không dùng hai lệnh snapshot rời rạc rồi gọi đó là một transaction toàn cục.

**Không trực tiếp chạy `fsfreeze -f` trên filesystem production và để nó đóng băng đến khi snapshot upload xong.** Việc đóng băng I/O có thể khiến ứng dụng và cả máy vận hành bị treo; chỉ dùng runbook đã thiết kế timeout/failsafe, hoặc dùng tính năng application-consistent snapshot được sản phẩm hỗ trợ.

### 3.3. Application-consistent: tôn trọng ranh giới giao dịch

Application-consistent snapshot yêu cầu ứng dụng chuẩn bị trạng thái:

- Dừng nhận ghi mới hoặc chuyển sang read-only trong một khoảng ngắn.
- Hoàn tất/rollback transaction đang mở.
- Flush WAL, redo/binlog, metadata và buffers theo đúng engine.
- Giữ thứ tự giữa các disk chứa data files và log.
- Tạo mốc snapshot **sau khi quiesce**, rồi mở lại ghi ở **post-hook**.
- Kiểm tra restore bằng ứng dụng/engine thật, không chỉ mount filesystem.

Với **MySQL**, có thể cần cơ chế backup/lock/checkpoint và điều phối kết nối theo loại engine, GTID/binlog, môi trường replication. Một lệnh `sync` hoặc `FLUSH TABLES WITH READ LOCK` copy tùy tiện mà không quản lý phiên/transaction **không thể được xem là quy trình production an toàn**. Dùng hướng dẫn MySQL của Alibaba Cloud và tài liệu engine, thử trong staging trước.

Với **Windows**, Alibaba Cloud dùng **Volume Shadow Copy Service (VSS)** và các VSS writers khi chế độ application-consistent được bật đúng; nếu writers không được dùng hoặc health không đạt, có thể chỉ nhận file-system-consistent snapshot.

### 3.4. Bảng so sánh nhanh

| Tiêu chí | Crash-consistent | File-system-consistent | Application-consistent |
|---|---|---|---|
| Block đã xuống disk | Có | Có | Có, sau bước chuẩn bị ứng dụng |
| Dữ liệu còn trong RAM app | Không đảm bảo | Không đảm bảo | Cần flush/quiesce theo ứng dụng |
| Metadata filesystem | Có thể cần journal recovery | Hướng tới trạng thái ổn định | Hướng tới trạng thái ổn định |
| Transaction DB/WAL | Phụ thuộc khả năng crash recovery DB | Không đảm bảo | Được chuẩn bị theo engine nếu scripts/writers đúng |
| Multi-disk cùng mốc | Chỉ nếu dùng cơ chế group phù hợp | Cần cơ chế đồng thời | Cần group và quiesce toàn workload liên quan |
| Chi phí/độ phức tạp vận hành | Thấp | Trung bình | Cao, cần quyền, hooks, timeout và kiểm thử |
| Bằng chứng thành công | Snapshot status + restore test | Tags/trạng thái + mount/FS check | AppConsistent tag **và** restore test nghiệp vụ |

**Không suy luận ngược:** một snapshot được gắn nhãn application-consistent **không thay cho bài kiểm chứng dữ liệu nghiệp vụ thực tế**, đặc biệt khi ứng dụng còn phụ thuộc RDS/OSS, event bus hoặc dịch vụ bên ngoài.

## 4. Điểm thời gian của snapshot và giao dịch trên nhiều disk

Một máy chủ ECS có:

- `/dev/vdb`: data files của một database tự quản lý.
- `/dev/vdc`: WAL/redo log.
- `/dev/vda`: system disk và script cấu hình.

Nếu snapshot data disk lúc 10:00:00 và snapshot WAL disk lúc 10:00:12, hai bản sao có thể ghi nhận **hai trạng thái khác nhau**. Khởi động lại một database từ các disk này có thể yêu cầu recovery không thể thực hiện, dù từng snapshot riêng lẻ hợp lệ.

```mermaid
sequenceDiagram
    participant App as Ứng dụng / DB
    participant Data as ESSD Data
    participant Log as ESSD WAL / Log
    participant Snap as Snapshot Service
    App->>Data: Ghi block transaction T
    App->>Log: Ghi WAL / metadata
    Note over Data,Log: Hai disk phải chụp cùng mốc
    Snap->>Data: Snapshot riêng tại t1
    App->>Data: Ghi thêm transaction T+1
    Snap->>Log: Snapshot riêng tại t2
    Note over Data,Log: t1 khác t2 → nguy cơ lệch trạng thái
    App-->>Snap: Quiesce/flush qua hook ứng dụng
    Snap->>Data: Snapshot group tại T0
    Snap->>Log: Snapshot group tại T0
    Snap-->>App: Trả quyền ghi sau khi chụp mốc
```

**Snapshot-consistent group** giải quyết sự lệch *mốc thời gian giữa disk* bằng cách chụp đồng thời một tập cloud disks; mặc định đảm bảo **crash consistency trên toàn group**, không tự chạy nghiệp vụ ứng dụng để khóa transaction. Khi cần app consistency, kết hợp group với **application-consistent snapshot** theo giới hạn ECS.

### 4.1. Tính nhất quán logic xuyên nhiều hệ thống

Nếu Spring Boot lưu file vào ECS disk, metadata vào RDS managed và phát sự kiện qua EventBridge, snapshot group ECS **không** chụp đồng thời RDS/OSS/EventBridge theo một transaction phân tán. Để phục hồi chính xác, cần thiết kế ứng dụng:

- Ưu tiên **externalize state**: file bền vững vào OSS, database vào RDS, queue có retry/idempotency.
- Dùng transaction/outbox hoặc cơ chế reconciliation nếu metadata và file cần đồng bộ.
- Có restore plan riêng cho RDS (backup/PITR), OSS (versioning/replication), và tệp ECS.
- Lưu mốc bản phát hành (image/config/schema version) và thời gian snapshot theo cùng hệ thống log.
- Định nghĩa điều kiện nhất quán nghiệp vụ khi restore, ví dụ “file tồn tại khi record upload_status=COMPLETED”.

Một tập snapshot “tất cả disk ECS” không thể thay thế transaction coordinator cho dữ liệu nằm ngoài ECS.

## 5. Alibaba Cloud Snapshot: đối tượng, cách lưu và điều kiện

### 5.1. Snapshot một cloud disk

Trong ECS console, có thể tạo snapshot thủ công cho **system disk** hoặc **data disk**. Các điều kiện cơ bản:

- ECS Snapshot service được kích hoạt cho account.
- Disk loại cloud disk hỗ trợ snapshot, gắn với ECS hoặc từng được gắn theo điều kiện dịch vụ.
- Nếu disk ở trạng thái `In Use`, instance liên quan ở trạng thái `Running` hoặc `Stopped`.
- Chọn đúng Region, disk ID, tên, thời gian giữ snapshot và các tùy chọn có phí.
- Không giả định snapshot chụp **RAM/cache của ứng dụng**. Trên ECS đang chạy, mặc định là crash-consistent.

Với **ESSD series**, Alibaba Cloud có **snapshot instant access**: có thể sử dụng snapshot sau vài giây khi trạng thái `Available`, trước khi upload đầy đủ về OSS. Nhưng nếu Zone nguồn bị lỗi khi dữ liệu còn phụ thuộc instant access, việc tạo disk/rollback có thể không khả dụng. Không đồng nhất “Available = hoàn tất truyền toàn bộ dữ liệu sang OSS” khi lập kế hoạch DR.

### 5.2. Snapshot-consistent group

Tại ECS **Storage & Snapshots → Snapshot-consistent Groups**, có thể chọn một instance và nhiều disk, hoặc chọn các disk từ nhiều instance trong **cùng AZ** khi tạo crash-consistent group theo tính năng/API hỗ trợ.

Giới hạn đáng chú ý từ tài liệu ECS cập nhật năm 2026:

| Điều kiện | Quy tắc |
|---|---|
| Disk type | Chỉ **ESSD series** được hỗ trợ theo loại/Region: ESSD, ESSD AutoPL, ESSD Entry và Regional ESSD theo quy định |
| Multi-attach | Disk bật **multi-attach** không được tham gia snapshot-consistent group |
| Vùng sẵn sàng | **Tất cả disk trong group cùng AZ** |
| Giới hạn một group | Tối đa **128 disk**, tổng dung lượng **256 TiB** |
| Nhiều ECS trong một group | Có thể ở mức **crash consistency** khi cùng AZ và API/config hỗ trợ |
| Application-consistent qua ECS console | Chỉ cho cloud disks thuộc **cùng một ECS instance**, không hỗ trợ xuyên nhiều instance |
| Retention | Snapshot-consistent group được **giữ vĩnh viễn** theo mặc định, không có retention tùy chỉnh |
| Đồng thời | Số snapshot tasks đang chạy trên một disk bị giới hạn; với ESSD series, ví dụ quota là **10 tác vụ đồng thời/disk** |

**Regional ESSD** được hỗ trợ theo phiên bản tài liệu tính năng mới, nhưng nhóm chứa Regional ESSD phải chỉ có Regional ESSD, không trộn với disk ESSD theo Zone thường. Hãy kiểm điều kiện theo disk category cụ thể, Region và hướng dẫn console/API hiện tại.

Snapshot group **không phải** cơ chế để chụp nhiều disk thuộc **hai AZ khác nhau** cùng mốc. Với distributed database multi-AZ, dùng công cụ backup/replication ứng dụng và tính năng native của dịch vụ tương ứng.

### 5.3. Phân biệt loại nhất quán qua tags

Khi bật **application-consistent snapshot** trên group, Alibaba Cloud hiển thị nhãn:

- `AppConsistent:True` — quy trình ứng dụng/VSS được đánh giá hoàn tất theo cơ chế plugin.
- `FsConsistent:True` — đạt file-system consistency nhưng **chưa được xác nhận application consistency**.

Đối với **Linux**, nếu pre/post script không tồn tại, đường dẫn/quyền sai hoặc script chạy lỗi, hệ thống có thể tạo **file-system-consistent** snapshot thay vì application-consistent. Do đó **không chỉ xem group status = Completed**; phải kiểm tag, kết quả Cloud Assistant command và **restore test**.

Đối với **Windows**, muốn application-consistent phải bật chế độ VSS writers (**Contain Writers by Default** hoặc tùy chọn tương đương) và đảm bảo writers hoạt động; nếu bỏ chọn có thể chỉ tạo filesystem-consistent snapshot.

## 6. Thiết kế yêu cầu RPO, RTO và khoảng retention

### 6.1. RPO khác RTO thế nào?

- **Recovery Point Objective (RPO):** mức mất dữ liệu tối đa **tính theo thời gian** mà nghiệp vụ chấp nhận, chẳng hạn 60 phút.
- **Recovery Time Objective (RTO):** thời gian tối đa cần để đưa dịch vụ trở lại hoạt động sau sự cố, chẳng hạn 30 phút.
- **Recovery Point thực tế:** thời điểm cuối cùng **đã có bản snapshot/backup thành công và được kiểm chứng**, không phải thời điểm job được lên lịch.
- **Recovery Time thực tế:** thời gian từ phát hiện sự cố đến khi ứng dụng đáp ứng đủ kiểm thử, gồm tạo disk/rollback, khởi động, mount, replay DB, sửa DNS/SG và smoke test.

Ví dụ lên lịch snapshot mỗi 6 giờ (00:00, 06:00, 12:00, 18:00) và snapshot 06:00 thành công nhưng 12:00 thất bại. Nếu sự cố xảy ra 17:50 thì snapshot thành công gần nhất ở 06:00; mất dữ liệu tiềm năng gần **11 giờ 50 phút**, vượt RPO 6 giờ. Vì vậy không thể lấy “schedule interval” thay cho “effective RPO” khi job có thể lỗi.

### 6.2. Bảng nhu cầu theo loại workload

| Workload | Ví dụ RPO/RTO | Chiến lược |
|---|---|---|
| ECS stateless chứa image và config | RPO gần 0 cho cấu hình được version; RTO bằng thời gian tạo mới | IaC + image version, snapshot trước thay đổi quan trọng |
| File upload ít thay đổi trên ECS data disk | RPO vài giờ, RTO hàng giờ theo SLO | Snapshot định kỳ + checksum + restore drill |
| MySQL tự quản lý trên nhiều ESSD | RPO phút/giờ tùy nghiệp vụ | Application-consistent group + DB backup/binlog/PITR riêng, test recovery |
| RDS managed database | RPO theo dịch vụ/engine/SLA | Native RDS backup + PITR/HA, không ECS snapshot |
| Video lớn lưu trên OSS | RPO/retention theo chính sách object | OSS versioning/replication, không ECS snapshot |
| Dữ liệu ransomware-sensitive | RPO/RTO theo risk assessment | Snapshot lock/retention, copy vùng khác, IAM tách biệt, kiểm integrity |

Các giá trị RPO/RTO ở bảng chỉ minh họa, không phải cam kết SLA của Alibaba Cloud. Tổ chức cần xác định mục tiêu từ business impact analysis và thử nghiệm thực tế.

## 7. Chuẩn bị trước khi snapshot có tính nhất quán

### 7.1. Inventory toàn bộ luồng ghi

Trước khi thiết kế hook, lập bản đồ:

```text
Ứng dụng Spring Boot
  ├─ System disk /            : OS + binary + config
  ├─ Data disk   /srv/uploads : file upload + temp metadata
  ├─ Data disk   /srv/index   : index/manifest nếu có
  ├─ RDS MySQL                : bản ghi giao dịch (backup riêng)
  └─ OSS                      : object storage (versioning/backup riêng)
```

Câu hỏi thực hành:

1. Service nào đang ghi vào mountpoint?
2. Transaction được commit lúc nào? File `fsync`/`rename` có được dùng để đảm bảo atomic write?
3. Mỗi disk chứa dữ liệu, log, binary, journal hay swap? Có filesystem/LVM/RAID spanning disks không?
4. Khi stop/quiesce, ứng dụng có trả về lỗi/đưa request vào queue hay mất request?
5. Nếu snapshot thất bại, **ai** và **cách nào** khôi phục luồng ghi?
6. Khi restore, có cần đảm bảo version schema, cấu hình app, event offsets, OSS object version và DB timestamp đồng bộ không?

**Mốc dữ liệu:** nên có file marker/manifest trong lab ghi release ID, timestamp, checksum và transaction ID để kiểm tra có khôi phục đúng lúc hay không. Nhưng marker đặt trên một disk **không** chứng minh những dữ liệu ngoài disk cũng có cùng mốc.

### 7.2. Chuẩn bị OS và Cloud Assistant

Với Linux ECS:

- ECS đang `Running`, Cloud Assistant Agent `Normal`, OS phiên bản được dịch vụ hỗ trợ.
- Snapshot service đã bật và RAM **instance role** có policy cho phép plugin tạo/đọc snapshot group theo API liên quan.
- Disk là ESSD phù hợp, **multi-attach disabled** và tất cả disk cần chụp nằm trong **cùng một ECS** nếu dùng application-consistent mode trên console.
- Tạo hai script `/tmp/prescript.sh` và `/tmp/postscript.sh` theo đúng đường dẫn/tên được tài liệu plugin yêu cầu; owner root, permission `700`.
- Thiết kế quiesce timeout và recovery nếu hook bị lỗi; không để DB trong tình trạng khóa write vô thời hạn.
- Không nhúng mật khẩu database trực tiếp trong script hoặc log Cloud Assistant; dùng secret manager/cơ chế cung cấp credential phù hợp.

Với Windows ECS:

- Windows Server thuộc bản hỗ trợ (theo hướng dẫn hiện hành, từ **Windows Server 2012 R2**).
- VSS writers của ứng dụng (ví dụ SQL Server writer) hoạt động.
- Chọn **Enable Application-consistent Snapshot** và bật **Contain Writers by Default**.
- Kiểm Cloud Assistant result và tags sau snapshot.

Với Linux, tài liệu giới hạn những OS hỗ trợ như **CentOS 7.6 trở lên, Ubuntu 18.04 trở lên, Alibaba Cloud Linux 2**, nhưng hỗ trợ theo phiên bản/OS lifecycle cần xác minh; không dùng OS đã hết hỗ trợ bảo mật chỉ vì phù hợp ngưỡng tối thiểu.

## 8. Pre/post scripts: quiesce đúng, phục hồi được

### 8.1. Mô hình lifecycle của application-consistent snapshot

```mermaid
flowchart TD
    A["Kiểm instance, ESSD, Cloud Assistant, RAM"] --> B["Pre-script: dừng/khóa write theo ứng dụng"]
    B --> C{"Pre-script thành công?\nKhông còn writer bất ngờ?"}
    C -->|"Không"| X["Khôi phục write, cảnh báo, không coi là app-consistent"]
    C -->|"Có"| D["Quiesce/flush, capture đồng bộ các disk"]
    D --> E["Post-script: mở lại write, kiểm dịch vụ"]
    E --> F{"Plugin và tags hợp lệ?"}
    F -->|"AppConsistent:True"| G["Kiểm snapshot group + restore drill"]
    F -->|"FsConsistent:True hoặc lỗi"| H["Chỉ nhận mức thấp hơn,\nđiều tra scripts/VSS/timeout"]
    G --> I{"Ứng dụng phục hồi và dữ liệu hợp lệ?"}
    I -->|"Có"| J["Đánh dấu backup VERIFIED"]
    I -->|"Không"| K["Incident: sửa quy trình backup/restore"]
```

Không xem `AppConsistent:True` là dữ liệu đã được khôi phục và chạy thử. **Validation phải là một bước khác**.

### 8.2. Ví dụ scripts cho một service ghi file trong LAB

Giả sử trong lab **chỉ có một service** tên `demo-writer.service` ghi file lên một ESSD duy nhất. Ta chủ động dừng toàn bộ service để tránh ghi mới trong khoảng snapshot point được tạo. Đây **không phải script cho MySQL/Redis/RDS hoặc production nhiều service**.

Ví dụ nội dung `/tmp/prescript.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

# LAB ONLY: dừng service ghi file, cần biết downtime trước khi chạy
systemctl stop demo-writer.service

# Không trả về success nếu service còn hoạt động
if systemctl is-active --quiet demo-writer.service; then
  echo "demo-writer vẫn đang chạy; không được coi là quiesced" >&2
  exit 1
fi

# Đẩy dữ liệu filesystem đã được ghi xuống storage
sync
echo "demo-writer stopped; filesystem sync requested"
```

Ví dụ nội dung `/tmp/postscript.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

# LAB ONLY: khôi phục writer sau khi capture snapshot
systemctl start demo-writer.service

# Post-script thất bại phải phát tín hiệu cho giám sát
systemctl is-active --quiet demo-writer.service
echo "demo-writer resumed"
```

Cấp owner/mode theo hướng dẫn plugin:

```bash
sudo chown root:root /tmp/prescript.sh /tmp/postscript.sh
sudo chmod 700 /tmp/prescript.sh /tmp/postscript.sh
sudo ls -l /tmp/prescript.sh /tmp/postscript.sh
```

**Cảnh báo an toàn:** khi pre-script đã dừng service nhưng snapshot/plugin thất bại, post-script có thể không chạy thành công. Runbook phải có **watchdog/timeout/đường quản trị dự phòng** để start lại service, kiểm log và xử lý backlog. Đừng dùng script minh họa này cho DB production; hệ thống ghi trên nhiều filesystem, process hoặc transactions cần giao thức quiesce có đầy đủ precondition, rollback và kiểm soát thời gian.

Với MySQL chạy trên ECS, dùng script được chỉnh theo best-practice MySQL và backup/recovery của phiên bản MySQL thực tế. Không khẳng định `systemctl stop mysqld` luôn là giải pháp production vì nó tạo downtime, có thể làm shutdown kéo dài hoặc ảnh hưởng replication/cluster.

### 8.3. Bật application consistency trong ECS console

1. Mở ECS console → **Storage & Snapshots → Snapshot-consistent Groups**.
2. Chọn Region và ECS Linux đang chạy, chọn các ESSD cần chụp (cùng instance).
3. Trong **Advanced Settings**, bật **Application-consistent Snapshot**.
4. Kiểm Cloud Assistant Agent và RAM role; với Linux đảm bảo scripts ở `/tmp/prescript.sh` và `/tmp/postscript.sh`, quyền `700`, nội dung phù hợp ứng dụng.
5. Gửi yêu cầu, ghi task/command ID và theo dõi kết quả Cloud Assistant.
6. Sau khi hoàn thành, vào group để xem snapshot statuses và **tags `AppConsistent:True` / `FsConsistent:True`**.
7. Xác minh application service đã **resumed**, không còn bị block write, và health check đã trở lại bình thường.
8. Đặt lịch restore drill và đánh giá dữ liệu từ snapshot trong môi trường cô lập.

Nếu plugin rơi xuống file-system consistency, **không đánh dấu trạng thái ứng dụng là đã được bảo vệ nghiêm ngặt**. Nêu lý do: script thiếu/sai, quyền RAM, timeout, unsupported OS, VSS writer lỗi hoặc pre/post chạy không thành công.

## 9. Lab 1 — Snapshot thủ công một cloud disk an toàn

### 9.1. Chuẩn bị tài nguyên lab

- Một ECS Linux lab, một **data disk** loại cloud disk được hỗ trợ; không đặt dữ liệu kinh doanh thật.
- Cloud disk đã được partition/format/mount theo hướng dẫn ECS trước khi làm bài. **Không format lại disk đang có dữ liệu.**
- Folder ví dụ `/srv/snapshot-lab` sẽ nằm trên đúng disk muốn chụp. Trước khi tạo nội dung, kiểm mountpoint của data disk bằng `findmnt` để tránh ghi nhầm lên system disk.
- Quyền RAM tạo/list snapshot trong đúng Region và disk lab.
- Dự toán chi phí snapshot storage, và phương án xóa tài nguyên cuối lab.
- Một kênh quản trị hợp lệ (Workbench hoặc Session Manager); không mở SSH public chỉ để thao tác snapshot.

**Kiểm tra disk thực tế, không đoán tên /dev/vdb:**

```bash
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS
# Kiểm filesystem đang chứa /srv; xác nhận đúng data disk từ kết quả lsblk
findmnt -T /srv
df -hT
```

Đường mount có thể là `/dev/vdb1`, `/dev/nvme1n1p1` hoặc tên khác. Với filesystem XFS/LVM/RAID, đường logic cũng có thể khác disk ID Alibaba Cloud. Đối chiếu ECS console disk ID ↔ block device bằng serial/sysfs/`lsblk` theo hướng dẫn trước khi chọn.

### 9.2. Tạo dữ liệu có thể kiểm chứng

Trên **data disk lab** được phép ghi:

```bash
sudo mkdir -p /srv/snapshot-lab

# Tạo nội dung nhỏ đủ đối chiếu sau restore
printf 'release=before-snapshot\nrecord=1001\n' \
  | sudo tee /srv/snapshot-lab/manifest.txt >/dev/null

# Ghi checksum ra màn hình/biên bản lab
sha256sum /srv/snapshot-lab/manifest.txt

# Yêu cầu flush ở mức OS; không đồng nghĩa application consistency
sync
```

Lưu checksum trong biên bản **ngoài disk sẽ được khôi phục**. Nếu dấu mốc/biên bản nằm chính trên disk này, rollback sẽ đưa luôn biên bản về quá khứ.

### 9.3. Tạo snapshot bằng console

1. Mở **ECS console → Storage & Snapshots → Disks**, chọn **Region** và disk ID lab đã xác minh.
2. Chọn thao tác **Create Snapshot** (cũng có thể ở tab **Snapshots** theo giao diện).
3. Đặt tên `lab-before-upgrade-20261129`, mô tả mốc backup, retention thử nghiệm.
4. Gửi yêu cầu; ghi **Snapshot ID**, **Disk ID**, thời điểm yêu cầu và trạng thái `Creating`/`Available`/`Accomplished` theo giao diện/API.
5. Theo dõi đến trạng thái dùng được và/hoặc upload hoàn tất như yêu cầu runbook. Với ESSD instant access, ghi thêm tình trạng upload nếu thấy.
6. Nhận diện đây là **single-disk crash-consistent snapshot**; việc `sync` trước đó giúp giảm dữ liệu pending ở OS nhưng không biến nó thành application-consistent snapshot.

**Phải kiểm tra snapshot thành công trước khi thử xóa file.** Nếu thất bại, dừng lab, không tiến hành thao tác gây mất dữ liệu.

### 9.4. Thay đổi dữ liệu để có điểm phục hồi rõ ràng

Sau khi snapshot có hiệu lực:

```bash
printf 'release=after-snapshot\nrecord=2002\n' \
  | sudo tee /srv/snapshot-lab/manifest.txt >/dev/null
sha256sum /srv/snapshot-lab/manifest.txt
```

Bây giờ disk hiện tại chứa `record=2002`; snapshot trước thay đổi dự kiến chứa `record=1001`. Đây là cách kiểm chứng **thời điểm point-in-time**, không kiểm thử transaction phức tạp.

### 9.5. Không rollback disk gốc chỉ để xem file

Đối với lab, ưu tiên **Create Disk from Snapshot** để khôi phục dữ liệu vào một disk **mới** và kiểm tra trên ECS recovery tách biệt. Việc rollback disk gốc yêu cầu dừng instance nếu đang gắn, ghi đè dữ liệu mới, và có thể ảnh hưởng mọi service dùng disk.

**Kết quả cần ghi:** ID snapshot, nguồn disk, mốc tạo, trạng thái, sha256 trước/sau, thời gian restore, file `record=1001` trên disk phục hồi và nguồn dữ liệu mới `record=2002` không bị phá hủy trên disk gốc.

## 10. Lab 2 — Snapshot-consistent group của hai ESSD

### 10.1. Mục tiêu

Trên **một ECS Linux** có hai ESSD, giả định:

- `/srv/data` chứa file data của một ứng dụng lab.
- `/srv/log` chứa journal/manifest của cùng ứng dụng lab.
- Cả hai disk đều **cùng AZ**, thuộc loại ESSD hỗ trợ và **multi-attach tắt**.

Thực hiện **snapshot-consistent group** để capture cả hai disk tại cùng mốc thay vì gửi hai snapshot đơn disk nối tiếp.

### 10.2. Các bước

1. Vào ECS console → **Snapshot-consistent Groups → Create Snapshot-consistent Group**.
2. Chọn **Instance**, ECS lab và hai ESSD. Xác minh **disk IDs** khớp `/srv/data`, `/srv/log` đã kiểm tra bằng `lsblk/findmnt`.
3. Đặt tên `lab-app-data-log-consistent-001`. Không tạo group chứa disk khác của người dùng.
4. Với bài thử cơ sở, **không bật application-consistent mode** để quan sát mức **group crash consistency**. Đảm bảo ứng dụng lab không ghi dữ liệu quan trọng.
5. Gửi yêu cầu, ghi `SnapshotGroupId`, thời gian, từng `SnapshotId` con.
6. Kiểm group và tất cả snapshot con có trạng thái dùng được, không lỗi.
7. Restore **cả hai disk** vào ECS lab phục hồi tách biệt; không ghép disk dữ liệu từ snapshot T0 với disk log đang chạy ở T1.
8. Kiểm manifest/checksum/mốc ghi trên từng filesystem và chạy ứng dụng demo hoặc validator đúng version.
9. Ghi kết quả: cùng mốc được capture, disk pairing phù hợp và tình trạng app (với crash consistency, phải chấp nhận khả năng recovery từ journal).

**Không chạy thử mất data trên database production** chỉ để chứng minh tính nhất quán. Phải thiết kế lab/workload mô phỏng và sử dụng test application-specific riêng khi muốn xác nhận transaction integrity.

### 10.3. Nâng cấp bài thử lên application consistency

- Tạo pre/post scripts chuyên dụng cho workload lab và đúng quyền `700`.
- Bật application-consistent trong Advanced Settings theo điều kiện Cloud Assistant + RAM role.
- Xem Cloud Assistant result, tags và nhận diện trường hợp fallback `FsConsistent:True`.
- So sánh bài kiểm chứng restore giữa group crash-consistent và group application-consistent.
- Kiểm ứng dụng đã resume ghi sau post-hook, không có request bị treo vô hạn.

**Điểm quan trọng:** Cloud Assistant trả ExitCode 0 và `AppConsistent:True` xác nhận các bước plugin được thực thi thành công; **không** tự thay kiểm thử khôi phục dữ liệu hay nghiệp vụ.

## 11. API và Alibaba Cloud CLI: theo dõi snapshot có chủ đích

Trong hệ thống có nhiều ECS, có thể tự động bằng Alibaba Cloud CLI/SDK. Các lệnh sau là **minh họa cú pháp API ECS**, không thực thi trong bài; cần thay Region/disk IDs/profile phù hợp, kiểm tài liệu CLI/version trước khi dùng.

### 11.1. Tạo snapshot một disk

```bash
aliyun ecs CreateSnapshot \
  --RegionId ap-southeast-1 \
  --DiskId d-REPLACE_WITH_LAB_DISK_ID \
  --SnapshotName lab-before-change \
  --profile lab-snapshot
```

Kết quả thành công có cấu trúc chứa `SnapshotId` và `RequestId`:

```json
{
  "SnapshotId": "s-examplelab001",
  "RequestId": "42A0C8FA-FAKE-4A10-B2DD-EXAMPLE12345"
}
```

**Response thành công chỉ có nghĩa yêu cầu được nhận**, không nghĩa dữ liệu ứng dụng đã khôi phục được. Đọc trạng thái `DescribeSnapshots`, thực hiện restore drill và kiểm chứng.

### 11.2. Xem snapshots của một disk

```bash
aliyun ecs DescribeSnapshots \
  --RegionId ap-southeast-1 \
  --DiskId d-REPLACE_WITH_LAB_DISK_ID \
  --profile lab-snapshot
```

Tùy kiểu snapshot/API, các giá trị như `Status=accomplished`, `Progress=100%` hoặc `Available=true` có ý nghĩa khác nhau. Với ESSD instant access, khả năng dùng snapshot có thể đến **trước khi upload hoàn chỉnh về OSS**, do đó runbook DR phải biết mình đang kiểm tra “usable now” hay “fully protected off disk”.

### 11.3. Tạo snapshot-consistent group

Ví dụ một **cấu hình request mang tính minh họa**, để đội vận hành đối chiếu với `CreateSnapshotGroup` khi cần gọi từ SDK:

```json
{
  "RegionId": "ap-southeast-1",
  "InstanceId": "i-REPLACE_WITH_LAB_ECS_ID",
  "Name": "lab-consistent-data-and-log",
  "DiskId": [
    "d-REPLACE_WITH_DATA_DISK_ID",
    "d-REPLACE_WITH_LOG_DISK_ID"
  ]
}
```

Không xem JSON trên là payload mà mọi CLI đều chấp nhận nguyên dạng: `DiskId.N` có dạng flatten/array tùy SDK và CLI parser. API `CreateSnapshotGroup` hỗ trợ chọn một instance hoặc danh sách disk IDs, nhưng nếu dùng `InstanceId` thì các `DiskId.N` phải thuộc **chính instance đó**; không kết hợp `DiskId.N` với `ExcludeDiskId.N`. Với group đa ECS ở cùng AZ, dùng kiểu chọn disk theo API được hỗ trợ và **không bật application-consistent qua console** nếu vượt phạm vi một ECS.

Theo dõi bằng `DescribeSnapshotGroups`, `DescribeSnapshots` và log Cloud Assistant nếu bật ứng dụng nhất quán. Đừng coi snapshot group `Completed` là DB nhất quán nếu tag chỉ ghi `FsConsistent:True` hoặc ứng dụng chưa có quiesce protocol.

### 11.4. Tự động hóa cần idempotency và kiểm tra post-condition

- Ghi backup job ID, disk IDs, group ID, timestamp và phiên bản ứng dụng trước khi submit.
- Chỉ tạo snapshot cho các disk nằm trong allowlist/project được phê duyệt.
- Dùng `ClientToken` ở API có hỗ trợ để tránh tạo trùng khi retry lỗi mạng.
- Có backoff/quota checks; một disk có giới hạn snapshot đồng thời.
- Đợi trạng thái thích hợp, verify tag/kết quả plugin, gửi cảnh báo khi fallback nhất quán.
- Test tạo disk và read data ngoài đường production.
- Ghi kết quả vào inventory backup: **CREATED / SNAPSHOT_AVAILABLE / APP_CONSISTENCY_VERIFIED / RESTORE_VERIFIED** là các trạng thái khác nhau.

## 12. Khôi phục: disk mới an toàn hơn rollback phá hủy

### 12.1. Phương án A — Create Disk from Snapshot

**Khuyến nghị cho kiểm chứng, trích xuất file và điều tra:** tạo disk **mới** từ snapshot rồi gắn vào ECS recovery.

1. Chọn snapshot đúng Region/mốc và tình trạng hợp lệ.
2. Trong ECS console chọn **Create Disk from Snapshot**; chọn disk category/size phù hợp và AZ của ECS recovery theo giới hạn dịch vụ.
3. Gắn disk mới vào **máy phục hồi cô lập** có RAM/SG tối thiểu, không kết nối ứng dụng production tới disk chưa xác minh.
4. Trong Linux kiểm `lsblk -f`, `blkid`, `findmnt` và loại filesystem trước khi mount.
5. Mount bằng phương pháp phù hợp, ưu tiên **read-only** để không thay đổi bằng chứng khi cần phân tích.
6. Kiểm checksum, files, database recovery/read-only query, schema/app version và quyền truy cập.
7. Khi dữ liệu đã xác nhận, lựa chọn restore/copy file cần thiết hoặc thay thế service theo plan.
8. Gỡ disk/snapshot test sau khi có biên bản và chính sách retention cho phép, tránh phát sinh phí disk mới.

**Cảnh báo UUID:** disk mới tạo từ snapshot thường có **filesystem UUID giống disk nguồn**. Nếu gắn cả source và clone vào cùng Linux ECS, hệ thống có thể báo conflict, mount nhầm, đặc biệt với XFS. Tốt hơn dùng một ECS recovery tách biệt. Nếu buộc gắn cùng máy, đọc hướng dẫn Alibaba Cloud về **UUID conflict** trước khi thay UUID hoặc mount với tùy chọn thích hợp; không tự chạy `mkfs` hay `xfs_admin -U generate` trên disk không xác minh đúng.

### 12.2. Lệnh quan sát không phá dữ liệu

Trên Linux ECS recovery:

```bash
# CHỈ đọc thông tin, không format, không mount ghi
lsblk -o NAME,SIZE,FSTYPE,UUID,MOUNTPOINTS
sudo blkid
findmnt -a
sudo fdisk -l
```

Khi đã xác định chính xác disk/partition/RAID/LVM và loại filesystem, chọn mount read-only có tùy chọn tương ứng; ví dụ **XFS** có thể yêu cầu `ro,nouuid` khi gắn clone vào cùng hệ thống có UUID trùng, còn **ext4** có thể cần `ro,noload` trong kịch bản điều tra để tránh journal replay ghi lên volume. Các tùy chọn không hoán đổi chung cho mọi filesystem; kiểm tài liệu OS và kế hoạch forensics trước khi mount.

### 12.3. Phương án B — Roll back disk gốc

**Rollback là thao tác phá hủy dữ liệu mới.** ECS `Roll Back Disk` đưa cloud disk **gốc** về snapshot của chính disk đó:

- Snapshot phải thuộc **disk gốc**, sẵn có để rollback và không có tác vụ snapshot đang chạy cản trở.
- Nếu disk gắn ECS, instance phải ở trạng thái **Stopped** trước khi rollback.
- Với dynamic volume, LVM/RAID hoặc ứng dụng trải nhiều disk, phải dừng mọi writer và dùng mốc đồng bộ phù hợp; không rollback một disk độc lập khi các disk khác đang ở trạng thái mới.
- Dữ liệu thay đổi **sau thời điểm snapshot** bị mất vĩnh viễn trên disk khi rollback; nên tạo bản chụp hiện trạng trước khi quyết định.
- Snapshot copy hoặc shared snapshot **không dùng để rollback trực tiếp source disk** theo giới hạn API; có thể tạo disk mới từ snapshot copy.
- Sau khi **thay system disk/OS image**, snapshot của system disk cũ không rollback vào system disk mới; dùng tạo disk/image và phương án trích xuất dữ liệu phù hợp.

**Ví dụ rủi ro:** snapshot lúc 02:00, rollback lúc 15:00 sẽ mất những thay đổi local từ 02:00 đến 15:00. Nếu RDS vẫn giữ records đến 15:00, trạng thái app-file và DB sẽ lệch; cần kế hoạch replay/reconciliation hoặc khôi phục các dịch vụ về một mốc logic có thể chấp nhận.

### 12.4. Runbook rollback cần có

| Bước | Điều kiện trước | Bằng chứng bắt buộc |
|---|---|---|
| Phê duyệt | RPO/RTO và dữ liệu mất sau snapshot đã được chấp nhận | Ticket/change/incident ID |
| Quiesce | Không còn writer hoặc request đang ghi vào disk | Log dừng service, health/queue draining |
| Bảo vệ hiện trạng | Snapshot hiện trạng hoặc backup khác nếu khả thi | Snapshot ID mới, trạng thái usable |
| Chọn mốc | Snapshot thuộc đúng disk và đủ consistency | Disk ID, timestamp, tags, group mapping |
| Dừng ECS | Instance có disk gắn đã `Stopped` | ECS status |
| Rollback | Đúng disk, đúng snapshot; có approval | RequestId, snapshot ID, thao tác |
| Khởi động | OS/filesystem mount thành công, app version phù hợp | Boot logs, `fsck`/DB logs nếu cần |
| Kiểm ứng dụng | Query/file checksum/health và data reconciliation | Bộ test nghiệp vụ và số liệu |
| Kết thúc | SLO ổn định, alert tắt, ghi bài học | Biên bản RTO/RPO thực tế |

**Không thực hành rollback trên production** chỉ vì thấy nút thao tác trong console. Lab an toàn nên dùng create-disk-from-snapshot và giữ nguyên disk gốc.

## 13. Tự động snapshot theo lịch và retention

ECS **không tự động có backup cloud disks chỉ vì instance đã tạo**. Cần cấu hình **Automatic Snapshot Policy** và gắn đúng disk hoặc instance/tags theo điều kiện dịch vụ.

### 13.1. Lập chính sách

Ví dụ với ứng dụng lab:

| Thành phần | Ví dụ | Cần kiểm chứng |
|---|---|---|
| Scope | Disk ID của data disk hoặc instance tag `backup=daily` | Gắn đúng resources, không bỏ sót disk mới |
| Schedule | Mỗi ngày lúc 02:00 theo timezone của hệ thống policy | Job thực chạy, không đụng peak I/O |
| Retention | 14 ngày | Có đủ lịch sử lỗi, phù hợp chi phí/quy định |
| Snapshot category | Standard/Archive khi sản phẩm hỗ trợ | Thời gian sử dụng/restore đáp ứng RTO |
| Cross-region copy | Bật nếu cần DR ở Region khác | Băng thông, storage, KMS, chính sách dữ liệu |
| Report | Số snapshot success/fail, độ trễ, dung lượng | Có cảnh báo nếu bỏ lỡ |

Tần suất/lịch/retention phải dựa trên RPO/RTO của nghiệp vụ. Snapshot theo lịch là **khôi phục theo block**, không tự đảm bảo transaction-level consistency với DB đang ghi mạnh. Với workload nghiêm ngặt, phối hợp pre/post ở chế độ app-consistent hoặc dùng backup engine-native, và **kiểm tag thực tế**.

### 13.2. Instance-level snapshot và group trong 2026

Theo cập nhật ECS Automatic Snapshot Policy năm 2026, khi gắn policy ở **instance level** và mọi disk của instance đều thuộc **ESSD family**, hệ thống có thể tạo **snapshot-consistent group** để đảm bảo crash consistency và thứ tự thời gian giữa nhiều disk. Tuy nhiên:

- Không được suy ra mọi lịch automatic snapshot đều **application-consistent**; mặc định chỉ có crash consistency/group.
- Khi disk không đủ điều kiện group, cơ chế thực hiện có thể khác; cần kiểm danh sách snapshot và activity.
- Policy gắn bằng tags có thể tự bao gồm disk mới theo cơ chế cập nhật của sản phẩm, nhưng phải xác minh thực tế sau khi gắn disk.
- Các snapshot group có retention mặc định **permanent** và giới hạn riêng; xem chi phí/cleanup. Không giả định retention 14 ngày của policy đơn disk sẽ tự áp dụng cho group đã tạo theo cách không được hỗ trợ.
- Khi thay retention của automatic snapshot policy, **các snapshot cũ thường không tự đổi retention**; thay đổi áp dụng cho snapshot được tạo sau đó.

### 13.3. Tạo copy cross-region cho DR

Snapshot copy qua Region khác hỗ trợ kịch bản khôi phục khi Region nguồn lỗi. Cần chú ý:

1. Chọn **snapshot đã đạt trạng thái được phép copy**; không giả định copy một bản instant-access mới chưa upload đủ sẽ luôn an toàn.
2. Sao chép cross-region có phí **data transfer** và **storage ở Region đích**, có thể thêm KMS cho encrypted copy.
3. Bản copy nhận **snapshot ID khác** và không dùng trực tiếp rollback disk gốc ở Region nguồn.
4. Bản copy thường không giữ nguyên retention/tags trừ khi quy trình cấu hình theo API/console; phải quản lý lifecycle riêng.
5. Bảo đảm availability của **KMS key** và quyền tạo disk/instance ở Region đích khi thử restore.
6. Một bản copy trong Region khác không tự phục hồi VPC, DNS, SG, RAM, ECS image, RDS hay OSS — cần DR runbook toàn hệ thống.

## 14. Phục hồi dữ liệu có transaction: cách kiểm thật

### 14.1. Không chỉ kiểm mount

Một đợt restore thành công cần nhiều lớp:

| Lớp | Câu hỏi | Kiểm chứng |
|---|---|---|
| Block/disk | Disk mới tạo được từ snapshot đúng ID? | Disk status, size, AZ, snapshot source |
| Filesystem | Mount/FS check an toàn? | File tree, filesystem logs, journal recovery |
| File | Nội dung đúng version? | Checksum/manifest, số file, metadata |
| DB | WAL/redo/transaction khôi phục hợp lệ? | Engine startup/recovery logs, consistency check |
| Ứng dụng | Spring Boot khởi động và đọc dữ liệu không lỗi? | Readiness, API smoke tests, integration tests |
| Nghiệp vụ | Record/file/transaction tương ứng nhau? | Invariants, sums/counts, reconciliations |
| Bảo mật | Secrets/keys/permissions còn hợp lệ? | RAM/OS permission, TLS, key access |
| Khả năng vận hành | RPO/RTO có đạt không? | Timeline sự cố và thời gian đến service ready |

Một MySQL tự quản lý chạy được sau crash recovery vẫn có thể cần kiểm **foreign key, application invariants, replication offsets và tính đầy đủ event/outbox**. Không dùng `mysqlcheck` đơn lẻ để khẳng định mọi nghiệp vụ đều đúng.

### 14.2. Ví dụ bài kiểm tra file lab

Trước snapshot, file `/srv/snapshot-lab/manifest.txt` chứa:

```text
release=before-snapshot
record=1001
```

Sau snapshot, file nguồn đổi thành:

```text
release=after-snapshot
record=2002
```

Khi tạo **disk mới từ snapshot trước**, mount vào ECS recovery bằng phương pháp an toàn, file trong disk recovery phải có **`record=1001`**. Nếu vẫn là `record=2002`, cần xác nhận đã chọn đúng snapshot/disk, không đọc nhầm mountpoint nguồn, chưa ghi đè clone sau restore và chưa dùng bản snapshot sau thời điểm thay đổi.

Một phép thử chỉ có một file xác minh được **khả năng point-in-time restore của lab**, chứ chưa chứng minh database ACID trên nhiều disk hoặc hệ thống phân tán có thể phục hồi.

## 15. Bảo mật snapshot: RAM, encryption, lock và retention

### 15.1. Phân quyền RAM theo nhiệm vụ

Snapshot có thể chứa **credentials, PII, khóa SSH, token, database files và thông tin cấu hình** từ disk. Người có quyền **Create Disk from Snapshot** hoặc copy/share snapshot có thể truy cập dữ liệu nhạy cảm nếu quyền và encryption không đủ chặt.

- Tách role **backup operator** (tạo/list snapshot) khỏi role **restore operator** (tạo disk/mount/rollback) và role **snapshot admin** (delete/share/copy).
- Giới hạn RAM resource scope theo disk/instance/snapshot IDs hoặc tags khi API hỗ trợ; đối chiếu bảng authorization của từng API.
- Hạn chế `ecs:DeleteSnapshot`, `ecs:DeleteSnapshotGroup`, `ecs:RollbackDisk`, `ecs:CopySnapshot` và quyền gắn disk cho những người thật sự cần.
- Dùng MFA/approval cho rollback và xóa backup, logs qua ActionTrail.
- Không đưa AccessKey lâu dài vào shell script snapshot; dùng RAM roles/STS temporary credentials.
- Thường xuyên kiểm tra user nào có quyền **share snapshot** sang account khác.

Ví dụ danh sách quyền định hướng (không phải RAM policy dùng ngay):

```text
Backup role:
  ecs:CreateSnapshot
  ecs:CreateSnapshotGroup
  ecs:DescribeSnapshots
  ecs:DescribeSnapshotGroups

Restore role (cần duyệt riêng):
  ecs:CreateDisk
  ecs:AttachDisk
  ecs:RollbackDisk

Admin/delete role (cực kỳ giới hạn):
  ecs:DeleteSnapshot
  ecs:DeleteSnapshotGroup
  ecs:CopySnapshot
```

Danh sách hành động phải được đối chiếu **Resource type và dependent actions** theo tài liệu ECS RAM Authorization. Với app-consistent snapshot plugin, ECS **instance RAM role** cần những quyền Cloud Assistant/snapshot API theo hướng dẫn riêng; không cấp administrator toàn account chỉ để tránh lỗi plugin.

### 15.2. Encryption và KMS

Với encrypted cloud disks/snapshots:

- Kiểm yêu cầu KMS khi copy, create-disk-from-snapshot hoặc restore sang Region khác.
- Quyền truy cập khóa và lifecycle KMS ảnh hưởng trực tiếp khả năng phục hồi; mất key có thể khiến bản mã hóa **không đọc được**.
- Thử phục hồi dùng đúng role/key ở môi trường cô lập để chắc chắn kế hoạch DR thực sự khả thi.
- Xem chi phí KMS và quy định key rotation, cross-account grant, lưu trữ dữ liệu theo địa lý.

Không nên đưa dữ liệu nhạy cảm vào snapshot không mã hóa rồi share rộng chỉ để tăng tốc test.

### 15.3. Snapshot lock, xóa và nguy cơ ransomware

Alibaba Cloud hỗ trợ **Snapshot Lock** để giảm rủi ro xóa snapshot khi bị tấn công hoặc thao tác nhầm, theo chế độ/khả năng đang được sản phẩm cung cấp. Tuy nhiên:

- Lock, backup account separation và cross-region copy phục vụ mục tiêu khác nhau; cần phối hợp.
- Snapshot group bị xóa có thể kéo theo **xóa tất cả snapshots trong group** và không thể khôi phục sau khi xóa. Không dùng lệnh delete như một thao tác dọn đơn giản khi chưa kiểm inventory.
- Khi bật tự động xóa snapshot cùng disk, phải hiểu hậu quả nếu ECS/instance release hoặc replace system disk.
- Có ít nhất một bản backup/replica có quyền quản trị tách biệt nếu yêu cầu chống xóa ác ý ở mức cao.
- Kiểm restore drill định kỳ để xác nhận khóa và dữ liệu vẫn khả dụng.

## 16. Theo dõi snapshot và kiểm soát chi phí

### 16.1. Metric tối thiểu

| Metric/sự kiện | Ý nghĩa | Cảnh báo |
|---|---|---|
| Snapshot task failed | Không tạo được mốc khôi phục mới | Alert ngay nếu vượt RPO |
| Snapshot quá cũ | Không có bản usable mới | Alert theo RPO và buffer |
| App-consistent thất bại/fallback | Chỉ có filesystem-consistent | Tăng mức độ nghiêm trọng khi workload cần ACID |
| Cloud Assistant pre/post exit không thành công | Ứng dụng có thể không resume | Alert + recovery runbook tức thời |
| Snapshot group thiếu disk | Data và WAL không cùng mốc | Không chấp nhận backup group |
| Snapshot upload kéo dài | Nguy cơ off-disk protection chưa hoàn tất | Theo dõi trạng thái đến đủ điều kiện DR |
| Restore drill thất bại | Backup tồn tại nhưng không khôi phục được | Không đánh dấu VERIFIED, điều tra nguyên nhân |
| Dung lượng snapshot tăng bất thường | Workload thay block nhiều, thay retention, snapshot không dọn | Kiểm chi phí và write amplification |
| Thay đổi policy/delete/share | Rủi ro cấu hình, bảo mật | ActionTrail, review IAM |
| Retention/lock gần hết hạn | Nguy cơ mất điểm phục hồi | Review theo chính sách |

Một dashboard nên có các cột: disk ID, instance ID, AZ, snapshot type, consistency level, snapshot timestamp, available/upload state, last restore-tested, owner, retention, encryption, RPO và cảnh báo.

### 16.2. Snapshot tính phí như thế nào?

Snapshot storage thường tính theo **dung lượng snapshot lưu trữ thực tế** và **thời gian lưu**, theo Region và loại standard/archive. Incremental snapshots giúp tiết kiệm so với chụp toàn disk mỗi lần, nhưng:

- Nếu dữ liệu biến động nhiều block, dung lượng snapshot chain vẫn tăng.
- Retention lâu giữ nhiều phiên bản block; phí tồn tại ngay cả khi ECS đang tắt hoặc disk được xử lý theo điều kiện khác.
- **Snapshot-consistent group** miễn phí thao tác group, nhưng **các snapshot bên trong vẫn có phí storage**; group giữ vĩnh viễn cần cleanup có kiểm soát.
- **Cross-region copy** phát sinh storage ở Region đích và data transfer, có thể thêm KMS.
- **Restore test** tạo disk và đôi khi ECS recovery, làm phát sinh phí disk/compute cho tới khi được giải phóng.
- Không tự suy ra “snapshot = 100 GiB disk” luôn được tính phí cho 100 GiB: chi phí phụ thuộc changed blocks/chuỗi snapshot và hành vi khấu trừ của dịch vụ.

### 16.3. Ví dụ dự toán có giả định rõ

Giả sử **để luyện tính**, dữ liệu snapshot thực tế phải lưu trong tháng trung bình là **150 GiB**, đơn giá giả định **0,08 USD/GiB-tháng**. Phí lưu trữ ước lượng đơn giản:

```text
150 GiB × 0,08 USD/GiB-tháng = 12 USD/tháng
```

**Đây không phải đơn giá Alibaba Cloud tại bất kỳ Region nào**. Cần lấy giá snapshot standard/archive, loại billing, thời điểm và dung lượng thực tế từ billing console trước khi dự toán. Không cộng thêm “128 disks/256 TiB” như thể đó là dung lượng sử dụng; đó là **quota tối đa**, không phải giá hay cam kết lưu trữ.

Nếu thay retention 30 ngày thành 7 ngày, cần đánh giá RPO/RTO và yêu cầu compliance trước; giảm phí không đáng nếu hệ thống mất mốc phục hồi cần thiết.

## 17. Troubleshooting: snapshot tạo được nhưng restore không đúng

| Hiện tượng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Snapshot đơn disk hoàn tất nhưng app lỗi | Dữ liệu trong RAM chưa flush, transaction bị cắt, file log ở disk khác | Xác định consistency level và disk map; dùng app-consistent group/DB backup |
| Dữ liệu/WAL không đồng bộ | Snapshot các disk ở thời điểm khác nhau | Snapshot-consistent group cùng AZ và quiesce theo workload |
| Cloud Assistant plugin báo lỗi | Agent không Normal, RAM role thiếu quyền, OS/disk không hỗ trợ | Kiểm task ExitCode và ECS logs, không chỉ bấm retry |
| Snapshot có `FsConsistent:True` | Scripts Linux sai/mất, Windows VSS writer không dùng hoặc lỗi | Xem plugin logs, quyền `700`, VSS writers và cấu hình |
| Sau pre-hook ứng dụng vẫn bị stop | Post-hook lỗi, timeout hoặc service không lên | Recovery runbook, service logs, restart có kiểm soát |
| Group không chứa được disk | Disk khác AZ, multi-attach bật, loại cloud disk không hỗ trợ | Kiểm ESSD category/AZ/attach/limits |
| Snapshot group thành công nhưng DB restore lỗi | Crash consistency không tương đương application consistency | Kiểm engine backup/checkpoint/WAL, test lại với quiesce |
| Clone disk mount lỗi trên ECS cũ | Filesystem UUID trùng | Dùng recovery ECS tách biệt hoặc theo hướng dẫn đổi/mount UUID |
| Rollback bị từ chối | ECS chưa Stopped, snapshot khác disk, snapshot đang bận | Kiểm prerequisites và disk lineage |
| Rollback xong mất file mới | Đúng tính chất rollback về quá khứ | Kích hoạt restore plan/khôi phục dữ liệu mới từ bản backup khác |
| Tạo clone từ snapshot copy nhưng không rollback disk nguồn | Snapshot copy có ID khác/source lineage khác | Create Disk from Snapshot thay vì rollback source disk |
| DR sang Region khác không đọc được | Snapshot chưa copy, thiếu KMS key/role hoặc data chưa hoàn tất upload | Kiểm copy status, IAM/KMS, Region/zone |
| Automatic snapshots không chạy | Policy chưa gắn đúng disk/instance, quota, resource state | Audit policy association, task history, alerts |
| Phí snapshot tăng bất thường | Retention vĩnh viễn, group không dọn, changed blocks nhiều | Theo dõi Snapshot Size/Cost Center, áp lifecycle hợp lệ |
| Snapshot bị xóa hoặc shared sai account | RAM quyền delete/share rộng, thiếu lock/audit | Kiểm ActionTrail, privilege split, policy và snapshot lock |

**Quy trình điều tra:** xác định đúng disk/instance/Region → trạng thái snapshot/group → **consistency level + tags + pre/post log** → restore test vào disk mới → filesystem/DB/app/transaction validation → giám sát chi phí/retention. Đừng sửa ứng dụng production bằng thao tác rollback trước khi biết mốc backup và lượng dữ liệu mới sẽ mất.

## 18. Bài thực hành tổng hợp: khôi phục một ứng dụng từ disk snapshot

**Tình huống:** nhóm triển khai một ứng dụng quản lý tài liệu nội bộ trên Spring Boot tại ECS Linux. Máy có hai ESSD: `/srv/uploads` (files) và `/srv/index` (metadata/index), còn tài khoản người dùng nằm trong RDS và tài liệu đã publish có bản sao OSS. Đội vận hành cần backup trước một đợt nâng cấp và chứng minh có thể phục hồi.

### Nhiệm vụ

1. **Inventory:** lập bảng tất cả nguồn dữ liệu và xác định disk, RDS, OSS nào cần backup độc lập.
2. **SLO:** đề xuất RPO và RTO phù hợp; minh họa nguy cơ khi một job automatic snapshot bỏ lỡ.
3. **Consistency:** giải thích vì sao hai single-disk snapshots nối tiếp nhau không đủ cho tập dữ liệu trải hai ESSD.
4. **Lab:** tạo snapshot-consistent group cho hai ESSD cùng AZ; kiểm điều kiện ESSD, không multi-attach, Cloud Assistant nếu có app-consistent.
5. **Application hooks:** xây pre/post scripts riêng cho workload demo, ghi trạng thái quiesce, timeout và recovery khi post-hook fail.
6. **Ghi lại:** group ID, từng snapshot ID, timestamp, tags AppConsistent/FsConsistent và exit status từ Cloud Assistant.
7. **Thay đổi dữ liệu:** cập nhật manifest/checksum trên disk lab sau snapshot để có mốc trước/sau rõ.
8. **Restore:** tạo **hai disk mới** từ snapshot cùng group và gắn vào ECS recovery; không rollback disk production.
9. **Validate:** kiểm filesystem, file checksums, index mapping, Spring Boot readiness, và reconciling với RDS/OSS theo phiên bản.
10. **Chống sai lệch:** cố ý mô phỏng khi app chỉ phục hồi uploads ở T0 nhưng index ở T1, rồi mô tả invariant bị vi phạm (không thử trên dữ liệu thật).
11. **Bảo mật:** thiết kế RAM roles tách create snapshot, restore, delete/share; kiểm encryption/KMS và ActionTrail.
12. **DR:** đề xuất cross-region copy nếu RPO/RTO/địa lý yêu cầu, nêu dữ liệu và cấu hình nào chưa được ECS snapshot bảo vệ.
13. **Chi phí:** chọn retention, tính storage và chi phí recovery ECS/disk theo giả định có nguồn; dọn snapshot group/clone đúng approval.
14. **Bàn giao:** viết runbook khôi phục, chỉ rõ thời điểm approval, stop instance, loại restore và tiêu chí hoàn tất.

### 18.1. Ma trận kiểm thử

| Test | Điều kiện | Mong đợi |
|---|---|---|
| T1 | Single disk snapshot trên ECS đang chạy | Tạo được nếu disk hợp lệ; mặc định **crash-consistent** |
| T2 | Hai snapshot đơn ở thời điểm khác nhau | Không được gọi là một group nhất quán |
| T3 | Two ESSDs cùng AZ, multi-attach off | Có thể chọn snapshot-consistent group |
| T4 | Hai disk khác AZ | **Không** thuộc cùng snapshot-consistent group |
| T5 | Local/elastic ephemeral disk không hỗ trợ | Không tạo ECS snapshot theo cơ chế cloud disk |
| T6 | Linux application-consistent, scripts đúng | Plugin có thể tạo **AppConsistent:True** theo điều kiện |
| T7 | Linux thiếu script/quyền sai | Có thể chỉ nhận **FsConsistent:True**, cần cảnh báo |
| T8 | Windows không bật VSS writers | Không tự kết luận application-consistent |
| T9 | Snapshot disk T0, file sửa sau T0 | Clone từ snapshot phản ánh nội dung T0 |
| T10 | Clone XFS và source có trùng UUID | Có thể mount conflict; phải xử lý đúng |
| T11 | Rollback disk nguồn đang gắn ECS Running | Không đủ điều kiện; phải dừng ECS trước |
| T12 | RDS/OSS thay đổi sau snapshot ECS | Không tự rollback cùng mốc với ECS disk |
| T13 | Snapshot group tag app-consistent nhưng ứng dụng fail smoke test | Backup **chưa VERIFIED**, cần điều tra |
| T14 | Có snapshot mới nhưng upload chưa hoàn tất | Xem instant access và giới hạn DR thực tế |
| T15 | Automatic snapshot lịch 6h bị lỗi một lần | RPO thực có thể vượt 6h |
| T16 | Snapshot copy cross-region thiếu KMS permission | Restore bị chặn dù snapshot copy tồn tại |
| T17 | Xóa snapshot group chứa snapshots quan trọng | Nguy cơ mất toàn bộ snapshots trong group |
| T18 | Test khôi phục thành công trên ECS recovery | Có bằng chứng checksum, app health và timeline RTO |

### 18.2. Biên bản mẫu

```text
Region/AZ: [Region/Z lab]
Source ECS: [instance ID lab]
Disk mapping:
  data  -> [disk ID] /srv/uploads [filesystem]
  index -> [disk ID] /srv/index   [filesystem]

Snapshot group: [group ID]
Child snapshots: [snapshot ID data], [snapshot ID index]
Requested at / available at / upload finished at: [timestamps]
Expected consistency: crash / file-system / application
Observed tags: AppConsistent/FsConsistent (nếu dùng plugin)
Cloud Assistant pre/post exit: [status]
Application resumed after capture: PASS/FAIL
Restore method: new disks on isolated recovery ECS
Checksums and app readiness: PASS/FAIL
RDS and OSS restore plan: [native mechanisms riêng]
RPO measured: [time since latest verified backup]
RTO measured: [incident start -> application ready]
Retention/copy/KMS/access: [policy]
Cost estimate/cleanup owner: [team or role]
```

**Không lưu** mật khẩu, private keys, RAM AccessKeys, token, dữ liệu khách hàng hoặc bản sao file nhạy cảm trong biên bản. Với lab thực tế, dùng dữ liệu giả và Region đã được duyệt.

### 18.3. Câu hỏi tự kiểm tra

1. **Single-disk snapshot chạy lúc ECS đang Running có mặc định application-consistent không?** Không, mặc định là crash-consistent.
2. **Snapshot group giải quyết điều gì?** Cùng mốc chụp cho nhiều disk đủ điều kiện; không tự hiểu transaction ứng dụng.
3. **Tại sao `sync` chưa đủ bảo đảm MySQL transaction consistency?** Ứng dụng/DB còn buffer, WAL, transaction, locks và nhiều disk theo engine riêng.
4. **Có thể tạo application-consistent group từ nhiều ECS khác nhau trên hai AZ không?** Không theo chế độ ECS console hiện hành; group cũng yêu cầu các disk cùng AZ.
5. **Linux application-consistent dùng gì?** Cloud Assistant + instance RAM role + pre/post scripts đúng đường dẫn/quyền và quiesce phù hợp.
6. **Windows application-consistent dùng gì?** VSS cùng writers, với các điều kiện OS/Cloud Assistant/disk được hỗ trợ.
7. **`FsConsistent:True` có nghĩa app database đã nhất quán không?** Không.
8. **Clone disk từ snapshot rồi gắn cùng host có thể lỗi gì?** Trùng filesystem UUID hoặc nhận diện/mount nhầm disk.
9. **Rollback disk gốc có giữ thay đổi sau snapshot không?** Không. Dữ liệu mới sau mốc bị mất trên disk rollback.
10. **Snapshot ECS có bảo vệ RDS và OSS không?** Không, phải dùng cơ chế của các dịch vụ đó.
11. **Đặt lịch 6 giờ có bảo đảm RPO luôn là 6 giờ không?** Không, cần snapshot thành công/usable và báo lỗi job.
12. **Snapshot-consistent group được giữ bao lâu mặc định?** Vĩnh viễn theo tài liệu hiện hành, cần quản lý chi phí và xóa có kiểm soát.
13. **Snapshot copy sang Region khác có dùng rollback disk gốc không?** Không, nên tạo disk từ copy hoặc theo quy trình recovery phù hợp.
14. **Vì sao snapshot “Available” chưa đồng nghĩa dữ liệu đã upload đầy đủ?** ESSD instant access có thể cho dùng sớm khi upload còn tiếp tục.
15. **Khi nào một backup được xem là đáng tin cậy?** Khi đúng data scope, consistency level, snapshot state và **restore test thực tế** đạt.

## 19. Tài liệu chính thức Alibaba Cloud

Các nguồn dưới đây dùng để xác minh thao tác, điều kiện API và hành vi sản phẩm theo Region/phiên bản. Alibaba Cloud cập nhật giới hạn ECS Snapshot trong năm 2026; khi triển khai production cần kiểm tài liệu mới, chính sách IAM và giá hiện hành:

1. [ECS — Snapshot overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-overview): snapshot, backup, data scope, snapshot lifecycle.
2. [ECS — How snapshots work](https://www.alibabacloud.com/help/en/ecs/user-guide/how-do-snapshots-work): incremental block snapshots, OSS managed storage và snapshot chain.
3. [ECS — Manually create a single snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot): tạo snapshot cho system/data disk; mặc định crash-consistent.
4. [ECS — Create a snapshot consistency group](https://www.alibabacloud.com/help/en/ecs/user-guide/create-a-snapshot-consistent-group): same-AZ, ESSD, 128 disks/256 TiB, multi-attach và retention.
5. [ECS — Snapshot-consistent group overview](https://www.alibabacloud.com/help/en/ecs/user-guide/snapshot-consistency-group-overview/): các loại nhất quán, giới hạn và thao tác nhóm.
6. [ECS — Create application-consistent snapshots](https://www.alibabacloud.com/help/en/ecs/user-guide/create-application-consistent-snapshots-in-the-ecs-console): Linux pre/post scripts, Windows VSS writers, Cloud Assistant, RAM role, tags.
7. [ECS — MySQL application-consistent snapshots best practices](https://www.alibabacloud.com/help/en/ecs/user-guide/best-practices-for-creating-application-consistent-snapshots-for-a-linux-instance-on-which-mysql-is-deployed): ví dụ quiesce dành cho MySQL tự quản lý trên ECS.
8. [ECS — Automatic snapshot policy](https://www.alibabacloud.com/help/en/ecs/user-guide/automatically-create-snapshots/): schedule, retention, bảo vệ liên tục.
9. [ECS — Set automatic snapshot policy for an instance](https://www.alibabacloud.com/help/en/ecs/user-guide/apply-an-automatic-snapshot-policy-to-the-instance): tag/instance binding và snapshot group tự động với ESSD.
10. [ECS — Roll back a disk](https://www.alibabacloud.com/help/en/ecs/user-guide/roll-back-a-disk-by-using-a-snapshot): điều kiện stop ECS, lineage snapshot/disk và nguy cơ mất dữ liệu.
11. [ECS — Change disk UUID](https://www.alibabacloud.com/help/en/ecs/user-guide/modify-the-uuid-of-a-disk): xung đột UUID khi mount cloned disks.
12. [ECS — Snapshot instant access](https://www.alibabacloud.com/help/en/ecs/user-guide/enable-or-disable-the-instant-access-feature): dùng snapshot sớm và giới hạn khi Zone nguồn lỗi.
13. [ECS — Copy a snapshot](https://www.alibabacloud.com/help/en/ecs/user-guide/copy-a-snapshot): cross-region copy, mã hóa, KMS và phí.
14. [ECS — Optimize snapshot costs](https://www.alibabacloud.com/help/en/ecs/user-guide/reduce-snapshot-fees): lưu trữ incremental, retention, archive, snapshot costs.
15. [ECS API — CreateSnapshot](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createsnapshot): tham số `DiskId`, `SnapshotName` và kết quả `SnapshotId`.
16. [ECS API — CreateSnapshotGroup](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-createsnapshotgroup): `InstanceId`, `DiskId.N`, cùng AZ và điều kiện loại disk.
17. [ECS API — DescribeSnapshotGroups](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describesnapshotgroups): theo dõi trạng thái snapshot group.
18. [ECS API — DescribeSnapshots](https://www.alibabacloud.com/help/en/ecs/developer-reference/api-ecs-2014-05-26-describesnapshots): status, progress, snapshot size và retention.

**Kết luận:** ECS snapshot là một công cụ phục hồi block storage mạnh khi được cấu hình đúng, nhưng **tính nhất quán ứng dụng là yêu cầu phải thiết kế và chứng minh**. Hãy chọn đúng disk/tập disk, quiesce theo application khi cần, lưu lại trạng thái/tags, thiết lập retention và bản copy dự phòng, rồi **tập phục hồi vào môi trường cô lập**. Mục tiêu cuối cùng không phải số snapshot đã tạo, mà là khả năng đưa **ứng dụng và dữ liệu nghiệp vụ** trở lại trạng thái đúng trong RPO/RTO đã cam kết.
