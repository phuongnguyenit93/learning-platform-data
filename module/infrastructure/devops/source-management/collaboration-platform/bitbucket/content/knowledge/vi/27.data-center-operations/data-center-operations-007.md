# Lập lịch sao lưu nhất quán và diễn tập phục hồi sự cố

Bitbucket Data Center lưu mã nguồn Git trên filesystem, nhưng nhiều trạng thái quan trọng khác lại nằm trong database: pull requests, comments, users, groups, permissions và metadata. Nếu chỉ sao chép thư mục repository hoặc chỉ dump database, tổ chức có thể khôi phục được một phần dữ liệu nhưng nhận về trạng thái không khớp: PR hiển thị đã merge trong khi commit không có trên disk, repository có trong database nhưng thiếu thư mục Git, hoặc secrets không giải mã được vì mất encryption keys.

Một kế hoạch backup đúng phải giữ **database và filesystem ở cùng một thời điểm logic**, đồng thời bao gồm **shared home**, **home của từng Mesh node nếu dùng Mesh**, các encryption keys/configuration quan trọng và những dữ liệu bổ sung do plugin hoặc hạ tầng ngoài Bitbucket quản lý. Sau backup, đội vận hành phải chứng minh có thể restore trong một môi trường cô lập, kiểm tra repository/PR, đo thời gian phục hồi và luyện thao tác failover trước khi sự cố thật xảy ra.

Bài học thuộc chương **Vận hành Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung áp dụng cho Bitbucket Data Center self-managed, nơi nhóm phát triển quản lý Git repositories, branches, pull requests, code review, merge checks, Pipelines, webhook, runner và quyền truy cập theo nhóm. Trọng tâm là lập lịch backup nhất quán, khôi phục có kiểm soát và diễn tập disaster recovery (DR).

> **Quy tắc cần nhớ:** backup của Bitbucket là backup của **toàn bộ trạng thái ứng dụng**, không chỉ là bản sao các Git repositories. Phải phối hợp snapshot filesystem và database; nếu dùng Mesh, thêm từng Mesh home. Một backup chỉ được xem là đáng tin khi có thể restore và vượt qua kiểm tra thực tế.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt backup, restore, disaster recovery, high availability và failover.
2. Xác định **RPO, RTO và RCO** cho dịch vụ Bitbucket.
3. Liệt kê các nguồn dữ liệu cần backup: shared home, database, Mesh homes và các cấu hình/keys thiết yếu.
4. Giải thích vì sao database và home directory phải được chụp ở cùng một thời điểm logic.
5. Phân biệt **Zero Downtime Backup**, **DIY Backup** và snapshot khi dừng toàn bộ cluster.
6. Hiểu khi nào dùng block-level snapshot, database snapshot, dump/restore và point-in-time recovery (PITR).
7. Phân biệt việc dùng rsync trong DIY Backup có khóa ứng dụng với việc rsync filesystem đang hoạt động để replicate DR.
8. Lập lịch backup theo RPO, retention, offsite copy và chính sách bảo vệ backup.
9. Bảo vệ encryption keys, secured configuration, credentials và dữ liệu backup.
10. Khôi phục Bitbucket theo thứ tự an toàn và xác minh repository, PR, users, permissions, Git operations.
11. Hiểu Integrity Checker làm được gì và không làm được gì.
12. Thiết kế cold standby, replication và quy trình failover/failback.
13. Tổ chức diễn tập backup/restore và DR trong môi trường cô lập, tránh ghi vào production.
14. Ghi lại bằng chứng, thời gian phục hồi, dữ liệu mất và các hành động cải tiến sau diễn tập.

## 2. Backup, restore, high availability và disaster recovery

### 2.1. Backup

**Backup** là bản sao dữ liệu và cấu hình được tạo tại một thời điểm, lưu ở vị trí có thể truy cập khi hệ thống chính bị lỗi, dữ liệu bị xóa nhầm, bị hỏng hoặc bị mã hóa bởi ransomware.

Backup phục vụ:

- Khôi phục dữ liệu sau lỗi phần cứng, storage, database hoặc thao tác quản trị sai.
- Khôi phục sau lỗi ứng dụng, nâng cấp hoặc thay đổi cấu hình.
- Tạo bản sao an toàn trước các thay đổi lớn.
- Phục hồi khi cả primary và standby đều không còn trạng thái tin cậy.

### 2.2. Restore

**Restore** là quá trình đưa backup trở lại một môi trường Bitbucket có thể chạy được. Restore bao gồm nhiều phần: database, shared home, Mesh home, cấu hình, encryption keys, certificates và các tích hợp liên quan.

Một restore chỉ thành công khi người dùng có thể đăng nhập, xem project/repository, clone/push theo quyền, xem PR/comments và sử dụng những chức năng quan trọng của dịch vụ.

### 2.3. High availability (HA)

**High availability** tập trung giảm gián đoạn dịch vụ, thường bằng nhiều Bitbucket nodes trong cùng môi trường, load balancer, shared storage, database HA và khả năng restart/failover tự động.

HA giúp xử lý một số lỗi node hoặc thành phần, nhưng không thay thế backup. Nếu một người xóa repository hoặc ransomware mã hóa shared storage và bản sao đồng bộ, HA có thể nhân bản cả thay đổi xấu đó.

### 2.4. Disaster recovery (DR)

**Disaster recovery** tập trung khôi phục dịch vụ tại một vị trí thay thế khi trung tâm dữ liệu chính không còn khả dụng. DR thường có standby ở vùng địa lý khác, database replica, replicated shared home và quy trình chuyển traffic.

### 2.5. Failover và failback

- **Failover:** chuyển dịch vụ từ primary sang standby khi primary không thể phục vụ.
- **Failback:** đưa dịch vụ trở lại primary hoặc chuyển sang kiến trúc vận hành ổn định mới sau khi xử lý sự cố.

Failover là một thao tác thay đổi quyền ghi của database, filesystem và các node; không chỉ là đổi DNS. Failback cần đồng bộ dữ liệu phát sinh trong thời gian standby hoạt động và có cửa sổ chuyển đổi rõ ràng.

~~~mermaid
flowchart LR
    A["Primary Bitbucket"] --> B["Backup / replication"]
    B --> C["Offsite backup or standby"]
    A --> D["Failure / disaster"]
    D --> E["Restore or failover"]
    C --> E
    E --> F["Validate Git, PR, users, permissions"]
    F --> G["Resume service"]
    G --> H["Failback or keep standby as primary"]
~~~

## 3. Đặt RPO, RTO và RCO trước khi chọn lịch

Atlassian dùng ba mục tiêu để mô tả bài toán DR:

| Mục tiêu | Tên đầy đủ | Câu hỏi cần trả lời |
| --- | --- | --- |
| **RPO** | Recovery Point Objective | Có thể chấp nhận mất tối đa bao nhiêu dữ liệu/thời gian thay đổi? |
| **RTO** | Recovery Time Objective | Sau sự cố, dịch vụ phải hoạt động trở lại trong bao lâu? |
| **RCO** | Recovery Cost Objective | Tổ chức chấp nhận chi phí bao nhiêu cho phương án phục hồi? |

### 3.1. Ví dụ RPO

Nếu RPO là 1 giờ, tổ chức đặt mục tiêu rằng khi phục hồi từ backup/replica, lượng thay đổi bị mất không vượt quá khoảng một giờ. Điều này ảnh hưởng tới:

- Tần suất tạo backup.
- Tần suất database replication.
- Tần suất snapshot shared home.
- Khoảng cách giữa snapshot database và filesystem.
- Thời gian phát hiện backup thất bại.

RPO không chỉ bằng lịch chạy backup. Nếu một thành phần bị lỗi hoặc không được chụp, RPO thực tế có thể dài hơn.

### 3.2. Ví dụ RTO

Nếu RTO là 4 giờ, quy trình cần tính tổng:

~~~text
Phát hiện và xác nhận sự cố
  + quyết định restore/failover
  + cấp quyền truy cập backup
  + khôi phục database và filesystem
  + cấu hình Bitbucket/standby
  + khởi động ứng dụng và integrity checks
  + kiểm tra Git/PR/permissions
  + chuyển traffic và thông báo
  = thời gian dịch vụ trở lại
~~~

Không tính riêng thời gian database restore rồi kết luận đạt RTO. Phải đo toàn bộ từ lúc tuyên bố sự cố tới khi người dùng hoàn tất thao tác quan trọng.

### 3.3. RCO và trade-off

RPO càng nhỏ thường cần backup/replication thường xuyên hơn, storage nhanh hơn và standby sẵn sàng hơn. RTO càng ngắn thường cần automation, runbook, hạ tầng standby và người trực có kỹ năng.

Không có một lịch backup chung phù hợp mọi tổ chức. Hãy thống nhất RPO/RTO/RCO với owner dịch vụ, security, database/storage teams và người sử dụng Bitbucket.

### 3.4. Ví dụ mục tiêu để diễn tập

| Hạng mục | Mục tiêu minh họa | Ghi chú |
| --- | --- | --- |
| RPO của primary | ≤ 1 giờ | Giá trị ví dụ, tổ chức phải phê duyệt |
| RTO của dịch vụ | ≤ 4 giờ | Tính cả validation và chuyển traffic |
| Backup full-state | Ít nhất hằng ngày | Theo khuyến nghị Atlassian tối thiểu daily |
| Retention | 30 ngày | Atlassian khuyến nghị giữ ít nhất một tháng |
| Offsite copy | Có | Đặt ở failure domain khác |
| Restore rehearsal | Hằng tháng hoặc theo policy | Đo RTO và kiểm dữ liệu |

Các con số RPO/RTO trong bảng là **giả định cho bài tập**, không phải SLA mặc định của Atlassian.

## 4. Những thành phần tạo nên trạng thái Bitbucket

Atlassian xác định ba nguồn dữ liệu nền tảng phải được backup nhất quán:

1. **Bitbucket home/shared home** trên filesystem.
2. **Database** mà Bitbucket sử dụng.
3. **Home directory của từng Mesh node**, nếu dùng Bitbucket Mesh để quản lý repositories.

Ngoài ra cần giữ encryption keys và các file cấu hình bảo mật; các plugin có thể lưu dữ liệu ở nơi khác và cần backup riêng theo hướng dẫn nhà cung cấp.

| Thành phần | Chứa gì | Vì sao cần backup |
| --- | --- | --- |
| Shared home | Git repository data, logs, installed plugins và dữ liệu ứng dụng liên quan | Thiếu có thể mất repositories hoặc cấu hình ứng dụng |
| Database | PRs, comments, users, groups, permissions và metadata | Thiếu sẽ mất trạng thái cộng tác và quyền |
| Mesh home từng node | Repository data và Mesh logs | Mesh repositories cần được phục hồi đồng bộ |
| Encryption keys/config | Khóa mã hóa và secured configuration | Thiếu khóa có thể không giải mã được secrets |
| Plugin/external data stores | Dữ liệu plugin hoặc tích hợp nằm ngoài shared home/database | Cần backup theo hướng dẫn plugin/vendor |
| Search index | Chỉ mục OpenSearch | Có thể dựng lại từ database và repository data; search bị ảnh hưởng trong lúc rebuild |
| Hạ tầng/config bên ngoài | TLS, proxy, DNS, database connection, SSH configuration | Cần để dựng lại node và kết nối dịch vụ |

### 4.1. Shared home

Shared home được chia sẻ giữa các Bitbucket application nodes trong cluster. Đây là phần dữ liệu persistent quan trọng, chứa repository data và nhiều file ứng dụng.

Đường dẫn thực tế được xác định bởi cấu hình instance; không giả định mọi môi trường dùng cùng một đường dẫn. Inventory backup phải ghi rõ:

- Shared home path và filesystem/volume.
- Loại storage, mount options và snapshot capability.
- Owner/group và quyền truy cập.
- Cách snapshot/restore theo vendor.
- Dung lượng, tốc độ tăng trưởng và thời gian copy.

### 4.2. Database

Database lưu trạng thái cộng tác và quản trị như:

- Pull requests và trạng thái merge.
- Comments, tasks và activity metadata.
- Users, groups và permissions.
- Repository/project metadata.
- Các dữ liệu ứng dụng liên quan.

Database snapshot phải tương ứng với trạng thái filesystem được backup. Một bản database mới hơn vài phút so với repository snapshot có thể chứa PR đã merge nhưng filesystem snapshot chưa có merge commit.

### 4.3. Mesh home directories

Nếu Bitbucket dùng Mesh, mỗi Mesh node có home directory riêng chứa repository data và logs. Backup hoặc DR replication phải bao gồm **từng Mesh node home** theo kiến trúc đang triển khai.

Không backup mỗi Bitbucket shared home rồi cho rằng Mesh repository data đã được bảo vệ. Lập inventory với node ID, host, volume, vị trí standby tương ứng và snapshot schedule của từng node.

### 4.4. Encryption keys và secured configuration

Atlassian yêu cầu chú ý các đường dẫn sau trong shared home:

~~~text
$BITBUCKET_HOME/shared/keys
$BITBUCKET_HOME/shared/secured
$BITBUCKET_HOME/shared/secrets-config.yaml
~~~

- **shared/keys:** chứa encryption keys.
- **shared/secured:** chứa dữ liệu cấu hình bảo mật bổ sung.
- **shared/secrets-config.yaml:** chứa cấu hình liên quan tới encrypted secrets.

Nếu mất những file này, Bitbucket có thể không truy cập được secrets đã mã hóa và không vận hành đúng. Backup các file này phải đi kèm kiểm soát truy cập nghiêm ngặt, mã hóa storage và quy trình khôi phục keys.

### 4.5. OpenSearch/search index

Nếu dùng remote OpenSearch, search index có thể được dựng lại từ database và repository content. Atlassian cho biết không bắt buộc đưa index vào backup cốt lõi.

Tuy nhiên:

- Khi index mất hoặc cũ, chức năng tìm kiếm bị ảnh hưởng.
- Rebuild có thể mất nhiều thời gian ở instance lớn.
- Core Bitbucket functions vẫn có thể hoạt động khi search server offline, nhưng kết quả tìm kiếm chưa đầy đủ/đúng cho tới khi index rebuild hoàn tất.

Vì vậy hãy ghi search index là **dữ liệu có thể tái tạo**, đồng thời đưa thời gian rebuild vào RTO và kế hoạch truyền thông.

### 4.6. Plugin và dữ liệu ngoài

Shared home có thể chứa installed plugins và plugin data, nhưng một số plugin lưu dữ liệu trong database riêng, object storage, filesystem hoặc dịch vụ ngoài.

Lập danh sách plugin:

- Plugin name/version/owner.
- Dữ liệu persistent lưu ở đâu.
- Cách export/backup/restore.
- Credentials/API tokens liên quan.
- Compatibility với Bitbucket version phục hồi.

Atlassian lưu ý các file được plugin thêm vào bằng cơ chế ngoài những nguồn dữ liệu cốt lõi có thể cần replication riêng; liên hệ plugin vendor để có hướng dẫn.

### 4.7. Cấu hình hạ tầng cần lưu riêng

Backup dữ liệu ứng dụng không thay thế inventory hạ tầng. Lưu trong kho cấu hình được bảo vệ:

- **bitbucket.properties** và các cấu hình instance cần thiết.
- Database connection details (không ghi plaintext passwords vào runbook).
- TLS certificates và certificate chains.
- Reverse proxy/load balancer configuration.
- DNS records và base URL/context path.
- SSH server keys/configuration.
- License information và hướng dẫn cấp lại license.
- Service definitions, systemd/Windows service settings.
- Network/security rules và firewall routes.

Một số mirror hoặc node có thể tái tạo từ primary, nhưng vẫn cần giữ những file cấu hình quan trọng như SSL certificate, server.xml ở phiên bản cũ, SSH server keys và bitbucket.properties theo hướng dẫn nâng cấp/backup phù hợp.

## 5. Vì sao phải backup database và filesystem nhất quán?

Bitbucket liên tục cập nhật database và repository filesystem. Một thao tác merge PR có thể thay đổi Git refs trên disk và trạng thái PR trong database. Nếu hai nguồn được chụp cách nhau, backup có thể lưu hai thời điểm khác nhau.

### 5.1. Ví dụ không nhất quán

~~~text
10:00:00  Database snapshot
10:00:30  PR #42 được merge
10:01:00  Filesystem snapshot

Database backup:
  PR #42 = OPEN

Filesystem backup:
  main đã có merge commit
~~~

Khi restore, Bitbucket thấy database và repository state không trùng nhau. Integrity Checker có thể phát hiện và điều chỉnh một số dạng không nhất quán, nhưng không thể khôi phục dữ liệu chưa từng được backup.

### 5.2. Snapshot cùng thời điểm logic

Mục tiêu là database và filesystem thể hiện cùng một trạng thái ứng dụng. Có thể đạt bằng:

- Atomic block-level snapshots phối hợp với database snapshot.
- Database Point-in-Time Recovery về đúng thời điểm filesystem snapshot.
- Khóa Bitbucket ngắn hạn, drain/latch kết nối rồi backup DB và filesystem khi không có ghi mới.
- Dừng tất cả Bitbucket nodes trước khi chụp snapshot theo quy trình hỗ trợ.

### 5.3. Cửa sổ giữa hai snapshot

Ngay cả khi hai snapshot chỉ cách nhau vài giây, PR/commit có thể thay đổi trong khoảng đó. Càng rút ngắn khoảng cách hoặc dùng PITR cùng thời điểm, nguy cơ mismatch càng thấp.

### 5.4. Không đồng nhất “file copy xong” với “backup nhất quán”

Một lệnh copy kết thúc thành công chỉ chứng minh file đã được chuyển. Nó không chứng minh:

- Database và filesystem đại diện cùng thời điểm.
- Repository objects đầy đủ.
- Mesh replicas đồng bộ.
- Encryption keys còn sử dụng được.
- Backup không bị mã hóa/xóa cùng primary.
- Có thể restore vào một Bitbucket instance chạy được.

## 6. Chọn chiến lược backup phù hợp

Atlassian mô tả hai chiến lược chính cho Bitbucket Data Center: **Zero Downtime Backup** và **DIY Backup**. Ngoài ra có thể dừng toàn bộ cluster rồi snapshot shared home và database.

| Chiến lược | Cơ chế | Downtime | Yêu cầu chính | Phù hợp khi |
| --- | --- | --- | --- | --- |
| **Zero Downtime Backup** | Atomic block-level filesystem snapshots + database snapshot/PITR cùng thời điểm | Không cần lock ứng dụng tại thời điểm backup | Filesystem snapshot atomic và database snapshot/PITR tương thích | Instance lớn, cần backup thường xuyên, không muốn gián đoạn |
| **DIY Backup** | Chuẩn bị bản sao ban đầu, khóa Bitbucket ngắn, drain/latch kết nối, dump DB và copy filesystem nhất quán | Thấp; khóa trong thời gian tạo bản consistent copy | Script và công cụ DB/filesystem vendor | Muốn tùy chỉnh quy trình và chấp nhận maintenance ngắn |
| **Stop-and-snapshot** | Dừng tất cả Bitbucket nodes, snapshot shared home và database | Cao hơn, phụ thuộc thời gian dừng | Có cửa sổ downtime và snapshot/restore đã kiểm chứng | Backup trước nâng cấp hoặc thay đổi lớn |

Bitbucket Data Center 4.8+ hỗ trợ Zero Downtime Backup và DIY Backup theo tài liệu Atlassian; chi tiết yêu cầu phụ thuộc version và hạ tầng.

## 7. Zero Downtime Backup

### 7.1. Điều kiện

Zero Downtime Backup yêu cầu:

1. Shared home nằm trên filesystem volume hỗ trợ **atomic block-level snapshots**.
2. Database có thể tạo atomic snapshot hoặc phục hồi snapshot về đúng thời điểm filesystem snapshot.
3. Có script/tool theo vendor để tạo và restore snapshots.

Ví dụ công nghệ filesystem có thể hỗ trợ block-level snapshots:

- Amazon EBS snapshots.
- LVM.
- NetApp snapshots.
- XFS.
- ZFS.

Việc hỗ trợ snapshot phụ thuộc cách volume/filesystem được triển khai; không mặc định mọi NFS/NAS đều cung cấp atomic snapshot phù hợp.

### 7.2. Database snapshot hoặc PITR

Hai cách phổ biến:

- **Database dump/snapshot:** tạo database backup gần đồng thời với filesystem snapshot.
- **Point-in-time recovery:** bật khả năng PITR của database vendor để khi restore có thể đưa database về cùng timestamp với filesystem snapshot.

PITR giảm công việc dump database trong mỗi lần backup nhưng cần quy trình restore và log/WAL/binlog đầy đủ theo database vendor.

### 7.3. Trình tự khái niệm

~~~mermaid
sequenceDiagram
    participant S as Backup scheduler
    participant F as Shared home filesystem
    participant D as Database
    participant M as Mesh nodes
    participant O as Offsite backup
    S->>F: Create atomic block snapshot
    S->>D: Snapshot or record PITR point
    S->>M: Snapshot each Mesh home
    S->>O: Transfer immutable backup set
    O-->>S: Verify manifest and completion
~~~

Trong thực tế, trình tự cụ thể phải được thiết kế để đồng bộ thời điểm DB/filesystem theo công nghệ đang dùng. Không lấy sơ đồ minh họa này làm script sản xuất.

### 7.4. Lưu ý về rsync

**Không dùng rsync để replicate shared home đang được Bitbucket ghi liên tục** trong DR. Một repository có thể thay đổi trong lúc copy, làm dữ liệu Git trên standby không còn nhất quán. Atlassian khuyến nghị filesystem replication dựa trên atomic snapshots.

Zero Downtime Backup cũng không dùng BACKUP_HOME_TYPE=rsync làm snapshot atomic; tài liệu Atlassian nêu đây không phải lựa chọn hợp lệ cho ZDB.

## 8. DIY Backup

### 8.1. Mục tiêu

DIY Backup cho phép tổ chức tự viết quy trình bằng công cụ database/filesystem vendor, giảm downtime nhưng vẫn tạo được một backup consistent.

### 8.2. Cách hoạt động

Một workflow điển hình:

1. **Prepare:** khi Bitbucket vẫn chạy, tạo initial/incremental backup để giảm lượng dữ liệu cần copy trong maintenance window.
2. **Lock:** yêu cầu Bitbucket vào trạng thái backup/maintenance lock.
3. **Drain/latch:** đợi kết nối database và filesystem được drain/latch để ngăn các thao tác ghi.
4. **Consistent backup:** dump database và copy filesystem khi Bitbucket đã được khóa.
5. **Mesh:** nếu dùng Mesh, thực hiện backup trên từng Mesh node theo thiết kế.
6. **Unlock:** thông báo Bitbucket backup hoàn tất và mở lại dịch vụ.
7. **Archive/verify:** đóng gói, checksum, upload offsite và kiểm tra kết quả.

### 8.3. Công cụ ví dụ

Atlassian minh họa các công cụ:

| Thành phần | Công cụ ví dụ |
| --- | --- |
| PostgreSQL | pg_dump, pg_restore |
| Microsoft SQL Server | sqlcmd và công cụ backup tương ứng |
| Filesystem | LVM/SAN snapshots hoặc rsync trong giai đoạn Bitbucket đã khóa |
| Archive | tar hoặc định dạng theo backup platform |
| REST coordination | Bitbucket REST API theo hướng dẫn DIY Backup |

Các công cụ này chỉ là ví dụ. Hãy dùng phiên bản được database/filesystem vendor hỗ trợ và kiểm tra đúng phiên bản Bitbucket.

### 8.4. Rsync trong DIY Backup khác rsync replication

Hai trường hợp phải được phân biệt:

| Tình huống | Dùng rsync? | Lý do |
| --- | --- | --- |
| Copy shared home trong khi Bitbucket vẫn ghi dữ liệu | Không | Repository có thể thay đổi trong quá trình copy |
| Initial copy trước khi lock, sau đó final copy khi app đã lock/drain | Có thể, theo DIY workflow | Final copy consistent khi Bitbucket không ghi |
| Replicate live shared home sang DR standby bằng rsync thường xuyên | Không | Không đảm bảo atomic repository snapshot |
| Snapshot volume bằng công nghệ atomic | Có | Toàn bộ filesystem được chụp tại cùng điểm logic |

DIY Backup dùng rsync vì Bitbucket đã khóa và drain/latch trước khi tạo final backup. Không lấy chi tiết đó để suy luận rằng rsync an toàn cho live DR replication.

### 8.5. Tham khảo script Atlassian

Atlassian cung cấp repository ví dụ atlassian-bitbucket-diy-backup. Đây là **starting point**, không phải DR solution hoàn chỉnh cho mọi hạ tầng.

~~~text
https://bitbucket.org/atlassianlabs/atlassian-bitbucket-diy-backup
~~~

Trước khi dùng:

- Đọc README và file example variables.
- Xác minh script còn tương thích với Bitbucket/database version.
- Tự viết phần snapshot/restore nếu vendor không có example.
- Không dùng nguyên credentials mẫu trong tài liệu.
- Kiểm tra quyền file và secret management.
- Chạy restore test ở sandbox trước.

## 9. Backup khi dừng toàn bộ cluster

Với Bitbucket Data Center, có thể dừng tất cả application nodes rồi snapshot shared home và database.

Quy trình khái niệm:

1. Thông báo maintenance window và chặn traffic qua load balancer.
2. Dừng tất cả Bitbucket application nodes.
3. Nếu dùng Mesh, dừng/đưa Mesh nodes vào trạng thái an toàn theo runbook tương ứng.
4. Chụp shared home filesystem.
5. Chụp database hoặc tạo dump nhất quán.
6. Backup từng Mesh home.
7. Backup encryption keys, secured configuration và cấu hình ngoài.
8. Tạo manifest/checksum, copy offsite.
9. Kiểm tra backup hoàn tất rồi mới khởi động lại dịch vụ.

Đây là lựa chọn đơn giản về tính nhất quán nhưng downtime có thể dài, phụ thuộc dung lượng dữ liệu và thời gian snapshot/dump.

## 10. Lập lịch backup theo RPO

### 10.1. Atlassian khuyến nghị tối thiểu

Tài liệu Data Recovery and Backups của Atlassian khuyến nghị:

- Backup **ít nhất hằng ngày**.
- Giữ backup **ít nhất một tháng**.
- Lưu backup ở **offsite location**.
- Restore backup vào staging thường xuyên để chứng minh chiến lược backup hoạt động.
- Nếu chiến lược có downtime, đặt lịch ngoài giờ cao điểm để giảm ảnh hưởng người dùng.

Đây là mức khởi điểm. Tổ chức có RPO thấp hơn một ngày cần lịch backup/replication thường xuyên hơn.

### 10.2. Ví dụ lịch theo mục tiêu

| Công việc | Lịch minh họa | Mục tiêu |
| --- | --- | --- |
| Zero Downtime Backup set | Mỗi giờ | Hỗ trợ RPO 1 giờ |
| Full backup độc lập | Mỗi ngày | Điểm phục hồi độc lập và dễ kiểm tra |
| Offsite immutable copy | Sau mỗi backup thành công | Chống lỗi primary/ransomware |
| Verify manifest/checksum | Sau mỗi backup | Phát hiện file thiếu hoặc lỗi truyền |
| Restore vào staging | Hằng tháng | Đo RTO và kiểm dữ liệu |
| DR failover exercise | Hằng quý | Kiểm standby, DNS/proxy và người trực |
| Kiểm retention/restore catalog | Hằng tháng | Đảm bảo còn các recovery points cần thiết |

Lịch trên là ví dụ thiết kế cho một dịch vụ có yêu cầu RPO/RTO vừa phải; hãy thay đổi theo phê duyệt thực tế.

### 10.3. Lập lịch dựa trên RPO

Nếu RPO mục tiêu là 4 giờ, có thể thiết kế backup interval ngắn hơn 4 giờ để còn dư thời gian cho một lần backup thất bại. Ví dụ chạy mỗi giờ giúp có nhiều recovery points hơn; nhưng phải đo backup lag và xác nhận các thành phần cùng hoàn tất.

Không dùng riêng cron schedule để kết luận RPO đạt. Theo dõi:

- Last successful backup timestamp.
- Database snapshot/PITR point.
- Shared home snapshot ID/time.
- Mesh snapshot time cho từng node.
- Offsite copy completion time.
- Checksum/manifest status.
- Backup restore test result.

### 10.4. Ví dụ bảng lịch vận hành

~~~text
01:00  Backup job starts
01:05  DB snapshot / PITR marker recorded
01:06  Shared home atomic snapshot completed
01:07  Mesh node A snapshot completed
01:08  Mesh node B snapshot completed
01:15  Backup manifest generated
01:25  Offsite transfer completed
01:30  Checksums verified
01:35  Backup catalog marked SUCCESS
~~~

Thời gian trên chỉ là minh họa. Nếu một thành phần thất bại, backup set không được đánh dấu SUCCESS dù những thành phần còn lại đã hoàn tất.

## 11. Retention, offsite và bảo vệ backup

### 11.1. Retention

Một chính sách retention có thể gồm:

- Daily recovery points trong 30 ngày.
- Weekly recovery points trong thời gian dài hơn theo policy.
- Monthly/quarterly recovery points nếu yêu cầu audit.
- Legal hold khi có yêu cầu bảo toàn dữ liệu.

Không chỉ xóa backup theo tuổi; cần xác nhận có recovery point mới hơn đã được verify trước khi xóa bản cũ.

### 11.2. Offsite

Backup đặt cùng storage, cùng account hoặc cùng site với primary có thể mất đồng thời khi có:

- Lỗi storage hoặc controller.
- Cháy, ngập, mất điện hoặc sự cố trung tâm dữ liệu.
- Ransomware xâm nhập credential backup.
- Tài khoản cloud/storage bị chiếm.
- Lỗi quản trị xóa nhầm volume/snapshot.

Lưu offsite ở failure domain khác và kiểm tra khả năng truy cập khi primary identity/network không còn.

### 11.3. Immutable backup

Nếu backup platform hỗ trợ object lock/immutability hoặc retention lock:

- Dùng tài khoản backup riêng, tách khỏi tài khoản Bitbucket admin.
- Hạn chế quyền xóa/ghi đè backup.
- Bật immutable retention theo policy.
- Mã hóa dữ liệu khi truyền và khi lưu.
- Giữ audit log cho thao tác tạo/xóa/restore.
- Kiểm tra cách khôi phục encryption keys nếu primary key management bị mất.

### 11.4. Tách quyền

Không để một tài khoản vừa có quyền quản trị Bitbucket, vừa có quyền xóa mọi backup offsite. Tách vai trò:

| Vai trò | Trách nhiệm |
| --- | --- |
| Bitbucket Admin | Xác nhận trạng thái ứng dụng và phối hợp backup |
| Database Admin | Snapshot/dump, PITR và restore database |
| Storage Admin | Snapshot shared home và Mesh volumes |
| Backup Admin | Catalog, retention, offsite, immutability và restore access |
| DR Incident Lead | Tuyên bố DR, điều phối failover/failback |
| Application Owner | Chấp nhận kết quả validation và thông báo người dùng |

### 11.5. Kiểm tra backup trước khi đánh dấu thành công

- Có đủ database backup hoặc PITR marker.
- Có shared home snapshot.
- Có tất cả Mesh home snapshots nếu dùng Mesh.
- Có encryption keys và secured configuration.
- Có các plugin/external data backups cần thiết.
- Manifest ghi version, timestamps, snapshot IDs, checksums và restore instructions.
- Offsite copy hoàn tất.
- Backup không bị ghi đè bởi job khác.

## 12. Manifest và inventory của mỗi backup set

Mỗi recovery point nên có manifest dễ tra cứu:

~~~yaml
backup_id: bb-prod-2026-12-15T010000Z
bitbucket_version: "11.0.x"
strategy: zero-downtime
created_at_utc: "2026-12-15T01:00:00Z"
database:
  engine: postgresql
  snapshot_id: db-snapshot-id
  point_in_time: "2026-12-15T01:06:00Z"
shared_home:
  snapshot_id: shared-home-snapshot-id
  snapshot_time: "2026-12-15T01:06:00Z"
mesh:
  - node: mesh-a
    snapshot_id: mesh-a-snapshot-id
  - node: mesh-b
    snapshot_id: mesh-b-snapshot-id
secrets:
  keys_included: true
  secured_config_included: true
offsite:
  copy_verified: true
checksums_verified: true
status: SUCCESS
~~~

Các ID và timestamp trong ví dụ là dữ liệu giả. Manifest thật không nên chứa password, private key, database secret hoặc token.

Manifest giúp trả lời:

- Backup nào thuộc Bitbucket version nào?
- Database và filesystem snapshot có khớp timestamp không?
- Mesh nodes nào đã được backup?
- Encryption keys/config đã có trong backup chưa?
- Backup đã chuyển offsite và verify chưa?
- Ai chạy job và ai xác nhận?

## 13. Quy trình trước khi backup

### 13.1. Pre-flight checklist

1. Kiểm Bitbucket cluster healthy và database không có sự cố đang mở.
2. Kiểm shared home còn đủ dung lượng và filesystem hoạt động ổn định.
3. Kiểm Mesh nodes healthy và không có repository replication errors bất thường.
4. Kiểm database replication/backup status.
5. Kiểm lần backup gần nhất và cảnh báo chưa xử lý.
6. Xác nhận backup target và offsite credentials sẵn sàng.
7. Xác nhận snapshot/backup tools tương thích.
8. Ghi version Bitbucket, database engine và backup script version.
9. Kiểm retention và dung lượng backup destination.
10. Nếu là DIY Backup, xác nhận lock/drain/unlock path có thể hoàn tất.

### 13.2. Trong lúc backup

- Theo dõi trạng thái Bitbucket lock/maintenance nếu chiến lược cần khóa.
- Theo dõi DB snapshot/dump.
- Theo dõi filesystem snapshots/copy.
- Theo dõi Mesh node backups riêng.
- Không đánh dấu thành công nếu một thành phần thất bại.
- Ghi timestamps thực tế, không chỉ thời điểm scheduler bắt đầu.

### 13.3. Sau backup

1. Xác nhận Bitbucket đã unlock và phục vụ request bình thường.
2. Kiểm tra database dump/snapshot có thể đọc/restore.
3. Kiểm tra snapshot IDs và filesystem mounts.
4. Tạo checksum và manifest.
5. Copy offsite và xác nhận immutable policy.
6. Gửi cảnh báo nếu job thiếu một thành phần.
7. Cập nhật backup catalog.

## 14. Quy trình restore tổng quát

Restore phải được thực hiện trong môi trường đã chuẩn bị, với quyền truy cập được phê duyệt. Đừng ghi đè primary đang chạy để thử một bản backup.

### 14.1. Chuẩn bị môi trường phục hồi

- Chọn đúng Bitbucket version tương thích với backup.
- Chuẩn bị application nodes, shared filesystem, database và Mesh nodes.
- Cài cấu hình/network prerequisites.
- Xác định base URL, proxy, DNS và các endpoint thay thế.
- Chuẩn bị encryption keys, secured config và credentials theo quy trình.
- Cô lập môi trường khỏi production khi restore để thử nghiệm.

### 14.2. Dừng dịch vụ trước restore

Atlassian hướng dẫn quá trình restore Zero Downtime Backup phải được thực hiện khi Bitbucket đã dừng; với cluster phải dừng tất cả nodes. Dịch vụ search cũng được dừng theo quy trình tương ứng.

~~~text
1. Chặn traffic qua load balancer.
2. Dừng tất cả Bitbucket application nodes.
3. Dừng/đưa Mesh nodes vào trạng thái phù hợp với restore plan.
4. Xác nhận không còn tiến trình ghi vào database/shared home.
5. Bắt đầu restore database và filesystem từ cùng recovery point.
~~~

Không khởi động Bitbucket giữa chừng khi database mới được restore nhưng shared home vẫn đang được thay thế.

### 14.3. Restore database và filesystem

1. Restore database snapshot/dump hoặc PITR về đúng timestamp.
2. Restore shared home snapshot.
3. Restore Mesh home của từng node nếu dùng Mesh.
4. Khôi phục encryption keys, secured config và secrets config.
5. Khôi phục plugin/external stores theo hướng dẫn vendor.
6. Kiểm quyền file, owner/group, mount points và dung lượng.
7. Kiểm cấu hình bitbucket.properties trỏ tới database, search server và các node đúng môi trường restore.

### 14.4. Start và kiểm tra

1. Xác nhận các data stores đã sẵn sàng.
2. Start Bitbucket theo runbook; trong DR có thể bắt đầu bằng một node.
3. Theo dõi application logs.
4. Chạy integrity checks nếu cần.
5. Kiểm repository và PR states.
6. Chỉ mở traffic sau khi application owner chấp nhận validation.

## 15. Integrity Checker: khả năng và giới hạn

### 15.1. Mục đích

Bitbucket Data Center có **Integrity Checker** để quét các điểm không nhất quán giữa database và home directory, ví dụ sau khi restore từ snapshot chụp ở thời điểm hơi khác nhau.

Integrity Checker có thể điều chỉnh một số trạng thái để database và filesystem khớp nhau, ví dụ:

- PR được đánh dấu merged trong database nhưng repository refs chưa có merge commit.
- PR đang mở trong database nhưng trạng thái filesystem cho thấy đã merge.
- Database có repository record nhưng directory trên filesystem không tồn tại.

### 15.2. Bật integrity check

Theo tài liệu Atlassian, đặt thuộc tính trong:

~~~text
$BITBUCKET_HOME/shared/bitbucket.properties
~~~

Thuộc tính:

~~~properties
disaster.recovery=true
~~~

Sau đó start Bitbucket. Trong cluster, Integrity Checker chạy trên một node. Nó có thể chạy nền trong khi người dùng đăng nhập và thực hiện hosting operations.

Sau khi restore và kiểm tra hoàn tất, tắt lại:

~~~properties
disaster.recovery=false
~~~

Không để thuộc tính true kéo dài qua các lần restart thông thường nếu không có chủ đích kiểm tra.

### 15.3. Integrity Checker không thay thế backup tốt

Integrity Checker **không**:

- Khôi phục commit/PR/comment bị mất sau recovery point.
- Phát hiện mọi loại corruption bên trong Git object database.
- Sửa filesystem snapshot bị thiếu dữ liệu ngoài phạm vi mà nó kiểm tra.
- Thay thế Mesh replication/backup.
- Tạo lại encryption keys đã mất.

Atlassian nêu Integrity Checker phát hiện mismatch giữa database và home directory, nhưng không phát hiện internal inconsistency bên trong repository. Nếu nghi repository corruption, cần kiểm tra riêng bằng Git tooling như git fsck và quy trình khôi phục repository phù hợp.

### 15.4. Đọc kết quả

Integrity Checker có thể hiển thị trạng thái:

- Đang chạy, chưa phát hiện inconsistency.
- Đang chạy, đã phát hiện inconsistency.
- Hoàn tất, không phát hiện inconsistency.
- Hoàn tất, đã phát hiện inconsistency.

Đọc application log, tìm các entry liên quan tới DefaultIntegrityCheckReporter. Điều chỉnh PR state có thể tạo activity/notifications; hãy ghi lại các thay đổi do Integrity Checker thực hiện.

### 15.5. Những dữ liệu không thể tái tạo

Nếu backup chạy mỗi giờ, dữ liệu phát sinh sau backup gần nhất có thể mất tới một giờ. Nếu database snapshot và filesystem snapshot cách nhau một phút, thay đổi PR trong khoảng đó có thể bị mất và Integrity Checker không thể tạo lại thông tin chưa từng được backup.

Do đó cách tốt nhất là backup DB và filesystem gần nhau nhất có thể hoặc dùng database PITR về đúng thời điểm filesystem snapshot.

## 16. Kiểm tra Git repository sau restore

Integrity giữa database và filesystem không đồng nghĩa mọi Git repository đều hoàn toàn khỏe.

### 16.1. Kiểm tra danh sách repository

- Số lượng project/repository khớp inventory.
- Repository slug/name và project key đúng.
- Không có repository bất ngờ rỗng hoặc thiếu.
- Repository archive/visibility giữ đúng trạng thái.
- LFS/object storage hoặc external storage (nếu có) còn truy cập được.

### 16.2. Kiểm tra Git refs

Với repository test, kiểm:

~~~bash
git ls-remote <repository-url>
git clone --mirror <repository-url> repo-validation.git
git -C repo-validation.git fsck --full
~~~

Các lệnh trên là ví dụ validation Git. Thay URL bằng repository sandbox/được phép kiểm tra. Với instance lớn, chọn tập repository đại diện và chạy kiểm tra sâu theo mức ưu tiên; tránh tạo tải không kiểm soát trên production.

### 16.3. Kiểm tra PR và collaboration state

- PR mở vẫn có source/destination refs.
- PR đã merge trỏ tới merge commit có thật.
- Comments, tasks và activity có thể xem được.
- Reviewers/approvals và merge checks phản ánh trạng thái dự kiến.
- Links sang Jira/Confluence hoặc application links hoạt động theo URL môi trường.

### 16.4. Kiểm tra quyền

- User có thể đăng nhập.
- Global/project/repository permissions đúng.
- Branch permissions vẫn bảo vệ main và release/*.
- SSH/HTTP access keys và tokens hoạt động theo policy.
- Bot/service accounts còn đúng scope và expiry.

## 17. Kiểm thử dịch vụ sau restore

Một smoke test nên bao gồm:

| Kiểm tra | Kết quả mong muốn |
| --- | --- |
| Mở dashboard | HTTP/UI hoạt động |
| Login test user | Thành công |
| Mở project và repository | Đúng quyền |
| Clone repository | Thành công |
| Fetch branch/tag | Refs đúng |
| Push feature branch sandbox | Thành công theo permission |
| Push protected main | Bị chặn theo branch policy |
| Mở PR | Metadata, comments và diff hiển thị |
| Review/comment test PR | Activity lưu đúng |
| Merge test PR | Merge checks và permissions hoạt động |
| Webhook test | Endpoint nhận sự kiện theo policy |
| Pipeline/service integration | Runner/build agent kết nối đúng |
| Search | Có kết quả sau khi index sẵn sàng |
| Email/notifications | Mail server hoạt động đúng môi trường |
| Audit log | Sự kiện restore/validation được ghi nhận |

Không mở traffic production chỉ vì trang login hiển thị. Owner phải kiểm tra các luồng phát triển quan trọng.

## 18. Lập kế hoạch Disaster Recovery

### 18.1. Chọn standby model

Atlassian mô tả cold standby cho Bitbucket DR:

- Bitbucket standby instance được cài đặt nhưng không chạy thường xuyên.
- Shared file server và database standby ở trạng thái hoạt động để nhận replication.
- Nếu dùng Mesh, standby Mesh node cho từng node primary cũng được chuẩn bị.
- Khi có sự cố, admin promote database/filesystem, cập nhật cấu hình và khởi động standby.

Cold standby giảm chi phí so với hot standby nhưng cần các bước thủ công khi failover; RTO phụ thuộc khả năng thực hiện nhanh và chính xác.

### 18.2. Các thành phần DR

~~~mermaid
flowchart TD
    subgraph Primary["Primary site"]
      APP["Bitbucket cluster"]
      DB["Primary database"]
      SH["Shared home"]
      M1["Mesh node A"]
      M2["Mesh node B"]
      APP --> DB
      APP --> SH
      APP --> M1
      APP --> M2
    end
    subgraph Standby["Standby site - cold"]
      SAPP["Standby Bitbucket cluster"]
      SDB["Standby database"]
      SSH["Standby shared home"]
      SM1["Standby Mesh A"]
      SM2["Standby Mesh B"]
    end
    DB -->|"DB replication"| SDB
    SH -->|"Atomic snapshot replication"| SSH
    M1 -->|"Atomic snapshot replication"| SM1
    M2 -->|"Atomic snapshot replication"| SM2
    SAPP --> SDB
    SAPP --> SSH
    SAPP --> SM1
    SAPP --> SM2
~~~

### 18.3. Shared home replication

Standby shared home phải được cập nhật nhanh, tin cậy và incremental. Công nghệ replication phải bảo vệ tính toàn vẹn của Git repositories.

Atlassian cảnh báo rsync không đáp ứng yêu cầu live replication cho shared home vì repository có thể thay đổi trong lúc truyền, dẫn tới corruption. Cách phù hợp là filesystem hỗ trợ atomic block-level snapshots, ví dụ ZFS trong worked example.

### 18.4. Database replication

Database replica cần được giữ cập nhật liên tục để đáp ứng RPO. Dùng giải pháp replication được database vendor hỗ trợ và theo dõi:

- Replication lag.
- Replica health.
- WAL/binlog/archive availability.
- Storage capacity.
- Khả năng promote thành writable primary.
- Khả năng phục hồi về một timestamp đã xác định.

### 18.5. Mesh replication

Nếu dùng Mesh, mỗi node cần standby tương ứng và home directory replication riêng. Theo hướng dẫn DR hiện hành, standby Mesh nodes chưa được coi là hot multi-region Mesh replication tự đồng bộ; phải replicate từng Mesh home bằng cơ chế filesystem atomic snapshot và chuẩn bị promote node tương ứng.

### 18.6. Search server replication

Search index không phải nguồn dữ liệu chính; có thể không replicate hoặc backup ở tần suất thấp hơn. Khi standby khởi động, Bitbucket có thể rebuild index từ database và repository data.

Nếu chọn không replicate search:

- Ghi nhận search chưa đầy đủ trong giai đoạn rebuild.
- Ước lượng thời gian index rebuild.
- Kiểm tra dung lượng CPU/RAM/disk của OpenSearch.
- Không coi search unavailable là mất Git repositories.

### 18.7. Dữ liệu plugin và dịch vụ ngoài

DR guide của Atlassian nhấn mạnh dữ liệu do plugin thêm bằng cơ chế ngoài các nguồn cốt lõi cần được xử lý riêng. Liên hệ plugin vendor để xác định:

- External database/object storage.
- API credentials.
- Scheduled jobs.
- Webhook endpoints.
- License/server bindings.
- Restore/replication order.

## 19. Chuẩn bị standby trước sự cố

### 19.1. Cài đặt tương đương

Standby nên có thành phần tương đương primary:

- Bitbucket version/build tương thích.
- Số lượng và topology application nodes theo DR design.
- Database standby.
- Shared home standby.
- Search server nếu dùng.
- Mesh standby nodes nếu dùng Mesh.
- Proxy/load balancer/DNS route.
- Certificates và keys/config.

### 19.2. Không khởi động standby ngoài quy trình test

Atlassian cảnh báo không start Bitbucket standby trước failover/testing. Standby được replicate từ primary và file bitbucket.properties có thể vẫn trỏ vào primary database/search/nodes. Start nhầm có thể làm replication hỏng hoặc standby ghi vào production.

### 19.3. Inventory của standby

| Thành phần | Thông tin cần lưu |
| --- | --- |
| Standby app nodes | Hostnames, IPs, Bitbucket version, node IDs |
| Database | Endpoint, replica state, promote procedure |
| Shared home | Snapshot target, mount path, snapshot timestamp |
| Mesh | Node mapping, home path, Mesh URL |
| Search | Standby URL hoặc rebuild plan |
| Proxy/DNS | Change owner, TTL, health checks |
| Mail | SMTP relay khác biệt nếu có |
| Secrets | Keys/config restore path và owner |

## 20. Diễn tập DR an toàn

### 20.1. Rủi ro lớn nhất khi test

Standby được cấu hình giống primary và file bitbucket.properties có thể chứa endpoint production. Nếu khởi động standby trong khi nó vẫn kết nối production database hoặc shared storage, test có thể:

- Ghi dữ liệu thử nghiệm vào database production.
- Gửi email hoặc webhook thật.
- Cập nhật Jira tickets qua application links.
- Kích hoạt Integrity Checker và làm thay đổi PR states.
- Làm standby và primary mất khả năng replicate đúng.

### 20.2. Cô lập trước khi start

Trước khi chạy thử DR:

1. Cô lập standby khỏi production network càng nhiều càng tốt.
2. Tạm dừng database replication tới standby.
3. Promote standby database thành writable database test.
4. Tạm dừng filesystem replication và promote standby shared home.
5. Làm tương tự cho từng Mesh home.
6. Sửa bitbucket.properties trên standby để trỏ tới database/search/cluster endpoints của standby.
7. Bật disaster.recovery=true nếu cần integrity checks trong test.
8. Kiểm SMTP/webhook/application links để tránh gửi sự kiện ra production.
9. Chỉ sau khi xác nhận isolation mới start Mesh/Bitbucket.

### 20.3. Không chạy thử bằng cách trỏ standby vào primary

Không dùng dữ liệu test để kiểm tra khả năng ghi vào production. Tạo môi trường cô lập, database riêng, shared home riêng, DNS/hostnames riêng và mock/test integrations nếu có thể.

### 20.4. Sau diễn tập

1. Dừng Bitbucket và Mesh standby.
2. Thu thập logs, metrics, timestamps và kết quả test.
3. Đánh giá dữ liệu đã thay đổi trong standby.
4. Reset standby database/filesystem/Mesh homes về trạng thái có thể replicate.
5. Khôi phục replication theo runbook.
6. Xác nhận standby đã bắt kịp primary.
7. Xóa/giữ dữ liệu test theo policy.
8. Tắt disaster.recovery=true nếu không còn cần.

Atlassian lưu ý trong một số môi trường, dựng lại standby infrastructure có thể dễ hơn việc reset các thành phần đã promote; hãy xác định cách reset trước buổi diễn tập.

## 21. Quy trình failover khi primary gặp sự cố

### 21.1. Xác nhận và tuyên bố DR

- Xác nhận primary không thể phục vụ.
- Phân biệt lỗi tạm thời/HA với sự cố toàn site.
- Ngăn primary cũ tiếp tục nhận ghi nếu còn khả năng.
- Tuyên bố DR theo incident process.
- Chọn recovery point và xác nhận replication lag/RPO.
- Ghi người phê duyệt promote standby.

### 21.2. Promote data stores

Theo DR guide, quy trình khái niệm:

1. Promote standby database và đảm bảo không còn nhận update từ primary.
2. Promote standby shared home filesystem và chặn mọi ghi từ primary.
3. Với mỗi Mesh node, promote home tương ứng, start Mesh và cập nhật node URL trong standby database nếu cần.
4. Cập nhật availability zone metadata nếu topology standby khác primary.

Các câu lệnh database/SQL/volume promote phụ thuộc vendor. Không copy lệnh ví dụ của môi trường khác vào production.

### 21.3. Sửa cấu hình standby

Kiểm tra bitbucket.properties trên standby. Theo Atlassian, tối thiểu cần xác minh:

~~~properties
disaster.recovery=true
jdbc.url=<URL của standby database>
plugin.search.config.baseurl=<URL của standby search server>
hazelcast.network.tcpip.members=<IP các standby cluster nodes>
~~~

Nếu dùng Mesh, xác minh node URL trỏ tới standby Mesh nodes. Kiểm tra tất cả thuộc tính khác có trỏ về primary hay không trước khi start.

### 21.4. Khởi động và kiểm tra

1. Start Bitbucket trên một node standby.
2. Theo dõi logs và integrity checks.
3. Kiểm database connectivity, shared home mount và Mesh nodes.
4. Nếu ổn, start các application nodes còn lại.
5. Kiểm health check/load balancer.
6. Chuyển DNS, HTTP proxy hoặc frontend route sang standby.
7. Cập nhật mail server nếu standby dùng SMTP relay khác.
8. Kiểm tra Git pushes, PR operations, application links và webhooks.

### 21.5. Mesh sau failover

Theo dõi log Mesh và các push failures. Push failure có thể cho thấy repository replica chưa nhất quán. Atlassian mô tả thử push branch/tag mới vào repository có vấn đề để kích hoạt repair trong một số trường hợp; thực hiện theo runbook và trên repository đã xác định, không tự động chạy hàng loạt.

## 22. Failback về primary

Failback thường cần outage window và kế hoạch đồng bộ rõ ràng. Trong thời gian standby hoạt động, dữ liệu mới được ghi tại standby; không thể bật primary cũ trở lại và cho cả hai cùng ghi.

Hai cách tổng quát:

1. Lên lịch downtime, tạo full backup từ standby (database, home và Mesh homes), rồi restore lên primary.
2. Chạy replication/failover theo chiều ngược lại: standby trở thành primary tạm thời, primary cũ trở thành standby cho tới khi cutover.

Checklist:

- Đảm bảo primary cũ đã được sửa và đủ capacity.
- Chọn recovery point/authoritative data source.
- Chặn writes trong cutover window.
- Backup trạng thái standby trước khi chuyển.
- Đồng bộ database, shared home và Mesh homes.
- Cập nhật bitbucket.properties, URLs, node membership và proxy/DNS.
- Start một node, kiểm tra logs/integrity, sau đó mới mở traffic.
- Theo dõi Git push, PR, Mesh replica, search và application links.

Application links được lưu trong database; nếu database replica mới nhất, link có thể được giữ nguyên. Tuy nhiên hostname/IP ở hai đầu link phải được kiểm tra. Nếu endpoint sử dụng IP khác sau failover, có thể cần thiết lập lại application links.

## 23. Diễn tập restore backup và DR

### 23.1. Bài tập A: restore backup hằng tháng

**Mục tiêu:** chứng minh bản backup gần nhất có thể phục hồi.

1. Chọn một backup set đã verify.
2. Tạo staging network tách production.
3. Restore database, shared home và Mesh homes.
4. Restore keys/config và plugin data.
5. Bật integrity checks nếu phù hợp.
6. Start Bitbucket.
7. Chạy smoke tests Git/PR/users/permissions.
8. Đo RTO thực tế và xác định recovery point.
9. Lưu bằng chứng và lỗi gặp phải.

### 23.2. Bài tập B: mô phỏng mất database primary

**Mục tiêu:** kiểm tra promote database replica.

1. Dùng staging DR environment.
2. Dừng/giả lập mất primary DB.
3. Kiểm replication lag và chọn điểm promote.
4. Promote standby DB.
5. Kiểm shared home snapshot tương ứng.
6. Start Bitbucket standby.
7. Kiểm PR, comments, users và permissions.
8. Ghi thời gian từ incident declaration tới service ready.

### 23.3. Bài tập C: mô phỏng mất primary site

**Mục tiêu:** thực hành toàn bộ failover.

1. Cô lập standby.
2. Dừng replication.
3. Promote database/shared home/Mesh.
4. Sửa bitbucket.properties.
5. Start một node Bitbucket.
6. Kiểm integrity và Git operations.
7. Start các nodes còn lại.
8. Chuyển traffic/DNS.
9. Kiểm email, webhooks, application links và search.
10. Đo RTO/RPO và lập action items.

### 23.4. Bài tập D: phục hồi sau xóa repository nhầm

**Mục tiêu:** kiểm tra khôi phục ở phạm vi nhỏ.

- Xác định repository và thời điểm xóa.
- Xác định backup point trước khi xóa.
- Restore vào sandbox.
- Kiểm repository refs, PR metadata, permissions và LFS/external data.
- Xác định cách đưa repository trở lại production theo quy trình change-approved.

Không restore toàn bộ database/home production chỉ để phục hồi một repository nếu chưa đánh giá tác động và phương án export/import phù hợp.

## 24. Mẫu lịch backup và diễn tập

Đây là một lịch tham khảo cho nhóm vận hành:

| Tần suất | Công việc | Owner | Bằng chứng |
| --- | --- | --- | --- |
| Mỗi giờ | Consistent snapshot/backup set theo RPO | Backup + DB + Storage | Snapshot IDs, timestamps |
| Hằng ngày | Kiểm job, manifest, checksums và offsite copy | Backup Admin | Job report |
| Hằng tuần | Rà failed jobs, replication lag, storage capacity | Operations | Weekly health report |
| Hằng tháng | Restore đầy đủ vào staging | Bitbucket + DB + Storage | Restore test report |
| Hằng quý | DR failover exercise | DR Incident Lead | RTO/RPO measurement |
| Nửa năm/năm | Kiểm failback và credential recovery | Application Owner + Security | DR review |
| Trước upgrade | Full backup và restore/upgrade rehearsal | Bitbucket Admin | Change record |

Lịch thực tế phải được điều chỉnh theo policy, RPO/RTO, quy mô instance và khả năng của hạ tầng.

## 25. Mẫu biên bản diễn tập

~~~yaml
exercise:
  id: BB-DR-EXERCISE-2026-12
  scenario: cold-standby-failover
  environment: isolated-staging
  date_utc: "2026-12-15"
  participants:
    incident_lead: team-operations
    bitbucket_admin: team-platform
    database_admin: team-database
    storage_admin: team-storage
  objectives:
    rpo_target_minutes: 60
    rto_target_minutes: 240
  results:
    backup_set_verified: true
    standby_isolated: true
    database_promoted: true
    shared_home_promoted: true
    mesh_nodes_ready: true
    integrity_check: passed
    git_validation: passed
    pull_request_validation: passed
    traffic_cutover: passed
    measured_rpo_minutes: 18
    measured_rto_minutes: 132
  follow_up:
    - owner: team-platform
      action: document application-link verification
      due: "2027-01-15"
~~~

Các tên nhóm, mục tiêu và kết quả trên là ví dụ minh họa. Không đưa credentials hoặc dữ liệu nhạy cảm vào biên bản.

## 26. Troubleshooting: lỗi backup và restore

| Triệu chứng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Backup job báo thành công nhưng repository thiếu | Chỉ backup DB hoặc thiếu shared home | Kiểm backup set gồm DB + home + Mesh |
| PR state không khớp Git refs | DB/filesystem snapshot khác thời điểm | Rút ngắn khoảng cách snapshot hoặc dùng PITR; chạy integrity checks |
| Zero downtime snapshot fail | Filesystem không hỗ trợ atomic snapshot | Dùng vendor-supported snapshot hoặc chiến lược backup khác |
| DB snapshot không cùng thời điểm | DB tool/PITR marker không khớp filesystem | Đồng bộ timestamps và thử restore |
| DIY Backup lock kéo dài | Final copy/dump lớn hoặc drain không hoàn tất | Tối ưu initial copy, kiểm DB/filesystem latency, rà script |
| Bitbucket vẫn nhận ghi khi final copy | Lock/drain workflow lỗi | Không dùng backup đó; sửa quy trình trước lần chạy sau |
| Mesh repository thiếu sau restore | Bỏ sót Mesh home hoặc node mapping | Restore từng Mesh home và kiểm node URLs |
| Mesh push fail sau failover | Replica không đồng bộ hoặc home snapshot lệch | Kiểm Mesh logs và repository replicas |
| Secrets không giải mã được | Thiếu shared keys/secured/secrets-config | Khôi phục đúng bộ keys/config từ cùng recovery set |
| Plugin mất dữ liệu | Plugin lưu ngoài shared home/database | Theo vendor backup/restore instructions |
| Search không có kết quả | OpenSearch index chưa rebuild | Kiểm search server và theo dõi index rebuild |
| Restore script từ chối target | Target home không rỗng hoặc có file không được whitelist | Chuẩn bị target theo hướng dẫn restore |
| Integrity Checker tạo PR activity | Phát hiện DB/filesystem mismatch và điều chỉnh | Đọc activity/logs, ghi nhận thay đổi |
| Integrity Checker không sửa Git corruption | Checker chỉ kiểm DB/home mismatch | Chạy git fsck và quy trình phục hồi repository |
| Standby start nhưng kết nối primary DB | bitbucket.properties chưa đổi | Dừng standby, cô lập và sửa endpoints trước khi start lại |
| Test DR gửi mail/webhook thật | Standby không cô lập integrations | Chặn SMTP/webhook/application links trong staging |
| Replication lag vượt RPO | DB/filesystem replication chậm hoặc job fail | Cảnh báo lag, tăng capacity hoặc điều chỉnh RPO |
| Backup offsite không truy cập được | Credential/identity/network phụ thuộc primary | Chuẩn bị break-glass access và test restore credentials |
| Failback mất dữ liệu mới | Primary cũ được bật lại trước khi đồng bộ standby | Chọn một authoritative primary và đồng bộ trước cutover |
| DNS chuyển nhưng user không vào được | Proxy/cert/base URL/health check chưa cập nhật | Kiểm DNS TTL, proxy, TLS và application health |

### Thứ tự chẩn đoán

~~~text
1. Xác định recovery point và Bitbucket version.
2. Kiểm manifest: DB, shared home, Mesh, keys/config.
3. Xác minh checksum và offsite copy.
4. Kiểm restore target đã sạch và đủ dung lượng.
5. Dừng tất cả application nodes trước restore.
6. Restore DB/filesystem/Mesh về cùng recovery point.
7. Kiểm bitbucket.properties và external endpoints.
8. Start theo thứ tự runbook và đọc application logs.
9. Chạy integrity checks khi cần.
10. Kiểm Git repository riêng nếu nghi corruption.
11. Kiểm PR/users/permissions/integrations.
12. Chỉ mở traffic khi owner xác nhận đạt.
~~~

## 27. Câu hỏi tự kiểm tra

1. **Backup nhất quán của Bitbucket gồm những nguồn dữ liệu cốt lõi nào?** Shared home, database và mỗi Mesh home nếu dùng Mesh.
2. **Database chứa gì?** PRs, comments, users, groups, permissions và metadata.
3. **Shared home chứa gì?** Repository data, logs, plugins và dữ liệu ứng dụng liên quan.
4. **Vì sao cần backup Mesh home riêng?** Mesh nodes giữ repository data và logs riêng.
5. **Các file encryption cần backup là gì?** shared/keys, shared/secured, shared/secrets-config.yaml.
6. **OpenSearch index có phải nguồn dữ liệu cốt lõi không?** Không; có thể dựng lại từ DB và repository data, nhưng search bị ảnh hưởng trong lúc rebuild.
7. **RPO là gì?** Mức dữ liệu/thời gian thay đổi tối đa có thể chấp nhận mất.
8. **RTO là gì?** Thời gian tối đa để dịch vụ hoạt động lại.
9. **RCO là gì?** Chi phí tổ chức chấp nhận cho phương án phục hồi.
10. **Atlassian khuyến nghị backup tối thiểu bao lâu một lần?** Ít nhất hằng ngày.
11. **Atlassian khuyến nghị retention tối thiểu bao lâu?** Ít nhất một tháng.
12. **Backup nên lưu ở đâu?** Offsite location, failure domain khác primary.
13. **Zero Downtime Backup cần gì?** Atomic block-level filesystem snapshots và database snapshot/PITR cùng thời điểm.
14. **DIY Backup hoạt động thế nào?** Lock Bitbucket, drain/latch connections, backup DB/filesystem consistent rồi unlock.
15. **Có thể dùng rsync để replicate live shared home sang DR không?** Không; repository có thể thay đổi khi copy và gây corruption.
16. **Vì sao rsync có thể dùng trong DIY Backup?** Final copy được thực hiện khi Bitbucket đã lock và drain.
17. **Khi stop-and-snapshot cần làm gì?** Dừng tất cả application nodes rồi snapshot shared home và database.
18. **Integrity Checker làm gì?** Phát hiện và điều chỉnh một số mismatch giữa database và home directory.
19. **Integrity Checker có sửa internal Git corruption không?** Không; có thể cần git fsck và phục hồi repository riêng.
20. **Bật integrity check bằng thuộc tính nào?** disaster.recovery=true trong shared bitbucket.properties.
21. **Sau khi integrity check hoàn tất cần làm gì?** Tắt lại disaster.recovery nếu không còn cần.
22. **Cold standby là gì?** Standby Bitbucket không chạy thường xuyên; cần thao tác quản trị để start khi DR.
23. **Standby database cần làm gì trước failover?** Promote thành writable và ngăn nhận thêm updates từ primary.
24. **Shared home DR replication cần gì?** Filesystem replication dựa trên atomic snapshots để bảo vệ Git data.
25. **Nếu dùng Mesh, cần chuẩn bị gì?** Standby Mesh node và replicated home cho từng primary Mesh node.
26. **Vì sao không được start standby tùy tiện?** Cấu hình có thể vẫn trỏ tới production database/services và làm hỏng replication hoặc ghi nhầm production.
27. **Trước khi test DR cần cô lập gì?** Database, shared filesystem, Mesh replication, integrations và endpoints production.
28. **Failover có chỉ là đổi DNS không?** Không; cần promote DB/home/Mesh, sửa config, start app, kiểm tra rồi mới chuyển traffic.
29. **Failback cần điều gì?** Đồng bộ trạng thái standby về primary hoặc reverse replication trong outage window.
30. **Một backup được xác nhận đáng tin khi nào?** Khi đã verify manifest/checksum và restore test thành công với dữ liệu/luồng nghiệp vụ cần thiết.

## 28. Checklist vận hành backup

**Thiết kế**

- [ ] RPO, RTO và RCO đã được owner phê duyệt.
- [ ] Đã chọn Zero Downtime, DIY hoặc stop-and-snapshot.
- [ ] Database và filesystem snapshot được phối hợp cùng thời điểm logic.
- [ ] Inventory có shared home, DB và tất cả Mesh homes.
- [ ] shared/keys, shared/secured, shared/secrets-config.yaml nằm trong backup set.
- [ ] Plugin/external data stores được kiểm kê.
- [ ] Search index được đánh dấu rebuildable và có thời gian rebuild ước tính.

**Lịch và retention**

- [ ] Backup ít nhất hằng ngày theo khuyến nghị Atlassian.
- [ ] Retention ít nhất một tháng hoặc dài hơn theo policy.
- [ ] Backup được lưu offsite.
- [ ] Lịch có dư thời gian để retry khi job fail.
- [ ] Replication lag và backup completion được theo dõi.
- [ ] Có cảnh báo khi thiếu bất kỳ thành phần nào.

**Bảo vệ**

- [ ] Backup được mã hóa khi truyền và khi lưu.
- [ ] Backup account tách khỏi Bitbucket admin.
- [ ] Có immutable retention hoặc kiểm soát xóa phù hợp.
- [ ] Encryption keys có quy trình lưu/khôi phục an toàn.
- [ ] Credentials không được ghi plaintext vào manifest/runbook.
- [ ] Offsite restore access được kiểm tra độc lập với primary.

**Xác minh**

- [ ] Manifest có version, timestamps, snapshot IDs và checksums.
- [ ] Có bản restore thử vào staging định kỳ.
- [ ] Đo RTO/RPO thực tế.
- [ ] Kiểm Git refs, PRs, users, permissions và integrations.
- [ ] Lưu logs và bằng chứng kết quả.

## 29. Checklist diễn tập DR

**Trước buổi diễn tập**

- [ ] Kịch bản và phạm vi được phê duyệt.
- [ ] Chọn recovery point và mục tiêu RPO/RTO.
- [ ] Có người chỉ huy, Bitbucket Admin, DB Admin và Storage Admin.
- [ ] Standby được cô lập khỏi production.
- [ ] Database replication được pause và standby DB được promote cho test.
- [ ] Shared home replication được pause và standby filesystem được promote.
- [ ] Từng Mesh home được cô lập/promote nếu có.
- [ ] bitbucket.properties trỏ tới standby endpoints.
- [ ] Mail/webhooks/application links được chặn hoặc chuyển sang test.

**Trong buổi diễn tập**

- [ ] Start standby theo đúng thứ tự.
- [ ] Kiểm logs và integrity check.
- [ ] Kiểm Git clone/fetch/push.
- [ ] Kiểm PR/comments/merge states.
- [ ] Kiểm users/groups/permissions.
- [ ] Kiểm Mesh push và repository health.
- [ ] Kiểm proxy/DNS/SSL và mail.
- [ ] Đo thời gian và lượng dữ liệu mất.

**Sau buổi diễn tập**

- [ ] Dừng standby.
- [ ] Reset database/filesystem/Mesh để replication có thể tiếp tục.
- [ ] Khôi phục replication và xác nhận standby bắt kịp.
- [ ] Tắt disaster.recovery=true nếu không còn cần.
- [ ] Lưu logs, manifest và biên bản.
- [ ] Gán owner/deadline cho action items.
- [ ] Cập nhật runbook và lịch diễn tập kế tiếp.

## 30. Tổng kết và tài liệu tham khảo

Một kế hoạch backup/DR cho Bitbucket Data Center cần bảo đảm:

1. **Đúng dữ liệu:** shared home, database, từng Mesh home và encryption keys/config.
2. **Đúng thời điểm:** DB và filesystem đại diện cùng một trạng thái logic.
3. **Đúng lịch:** backup theo RPO, tối thiểu daily theo khuyến nghị Atlassian, retention ít nhất một tháng và offsite copy.
4. **Đúng cách restore:** dừng nodes, restore DB/home/Mesh, sửa cấu hình và kiểm tra trước khi mở traffic.
5. **Đúng kỳ vọng Integrity Checker:** nó xử lý một số mismatch DB/home, không thay thế backup hoặc sửa mọi Git corruption.
6. **Đúng cách diễn tập:** standby phải được cô lập, promote riêng, thay endpoints và reset replication sau test.
7. **Đúng bằng chứng:** manifest, checksums, restore reports, RTO/RPO measurements và action items.

### Tài liệu Atlassian chính thức đã đối chiếu

1. [Data recovery and backups — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html) — các thành phần cần backup, encryption keys, lịch/retention/offsite và lựa chọn backup.
2. [Bitbucket zero downtime backup — Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-zero-downtime-backup-829920023.html) — atomic snapshots, database snapshot/PITR, prerequisites và restore.
3. [Bitbucket DIY Backup — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/bitbucket-diy-backup-776640056.html) — lock/drain/latch, consistent database/filesystem copy và Mesh backup.
4. [Running integrity checks in Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/running-integrity-checks-in-bitbucket-data-center-834210568.html) — disaster.recovery, khả năng và giới hạn của Integrity Checker.
5. [Disaster recovery guide for Bitbucket Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html) — cold standby, replication, DR testing, failover và failback.
6. [High availability for Bitbucket — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver104/high-availability-for-bitbucket-1822591996.html) — phân biệt HA và DR, các lựa chọn failover.
7. [Bitbucket Data Center upgrade guide 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-data-center-upgrade-guide-996641198.html) — backup trước upgrade, stop cluster và bảo vệ cấu hình.
8. [Atlassian DIY Backup scripts](https://bitbucket.org/atlassianlabs/atlassian-bitbucket-diy-backup) — worked examples để tham khảo và tùy chỉnh.

*Lưu ý phiên bản và vận hành:* Nội dung được đối chiếu theo tài liệu Atlassian hiện hành ngày **15/12/2026**: Disaster Recovery và Integrity Checks 11.0; Data Recovery/DIY Backup đang hiển thị tài liệu 10.5; Zero Downtime Backup 11.0. Một số ví dụ script và công nghệ snapshot phụ thuộc vendor, filesystem, database engine và phiên bản triển khai. Không chạy lệnh promote, restore, SQL hoặc filesystem snapshot trên production chỉ dựa vào ví dụ trong bài. Trước khi diễn tập phải cô lập standby và xác minh không có đường ghi tới production; mọi thay đổi primary/standby cần incident/change owner, backup recovery point và kế hoạch rollback.
