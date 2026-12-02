# Backup, binlog và khôi phục cơ sở dữ liệu đến một thời điểm trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu học tập

Một hệ thống bán hàng viết bằng Spring Boot chạy trên ECS hoặc ACK, lưu đơn hàng, thanh toán và tồn kho trong **ApsaraDB RDS for MySQL**. Vào 10:15, một thao tác vận hành chạy nhầm câu lệnh xóa dữ liệu đơn hàng; tới 10:20 hệ thống phát hiện lỗi. Nếu chỉ có bản backup lúc 02:00, khôi phục từ bản đó sẽ bỏ mất các giao dịch hợp lệ phát sinh từ 02:00 đến trước lúc xóa nhầm. Nếu có **data backup + log backup (binlog)** đầy đủ, đội vận hành có thể phục hồi tới một thời điểm **ngay trước giao dịch sai**, kiểm tra bản khôi phục, rồi xử lý đưa dữ liệu hợp lệ trở lại production theo kế hoạch.

Bài học **“Backup, binlog và khôi phục cơ sở dữ liệu đến một thời điểm”** thuộc chương **Cơ sở dữ liệu quan hệ**, mô-đun **CLOUD_PROVIDERS_ALIBABA**. Người học vận dụng kiến thức về RDS, RAM/VPC, ECS/ACK, OSS, bảo mật, giám sát và tối ưu chi phí để bảo vệ dữ liệu ứng dụng trên Alibaba Cloud.

Trọng tâm là **ApsaraDB RDS for MySQL** vì nền tảng MySQL sử dụng binary log cho cơ chế Point-in-Time Recovery (PITR). Các engine **RDS PostgreSQL, SQL Server, MariaDB** có cơ chế transaction logs, backup và tính năng restore khác; không áp dụng câu lệnh MySQL hoặc các giới hạn retention trong bài này cho mọi engine.

**Kết quả mong đợi:**

1. Phân biệt bản sao lưu dữ liệu **full/snapshot/physical/logical**, **MySQL binlog cục bộ**, **RDS log backup** và **PITR**.
2. Diễn giải được tại sao PITR cần **một bản backup nền còn dùng được cùng chuỗi log liên tục** đến thời điểm đích.
3. Đọc và thiết lập chính sách backup RDS, bao gồm **backup cycle, retention, log backup, Enhanced PITR**, kiểm tra quyền và quota.
4. Hiểu các khái niệm **Recovery Point Objective (RPO)**, **Recovery Time Objective (RTO)**, thời gian phục hồi thực tế và mất dữ liệu có thể chấp nhận.
5. Thực hiện quy trình khôi phục toàn bộ vào **instance mới**, xác minh kết quả, lựa chọn phục hồi bảng riêng hoặc migration ngược vào nguồn.
6. Xử lý đúng sự cố xóa nhầm bảng, dữ liệu bị cập nhật sai, mất instance, thiếu log chain hoặc region không khả dụng.
7. Thiết kế **cross-region backup**, audit, least-privilege RAM, lịch diễn tập và ngân sách backup/restore.
8. Thực hành trên sandbox không ảnh hưởng dữ liệu production và thu hồi tài nguyên thử nghiệm an toàn.

## 2. Vì sao backup là yêu cầu nghiệp vụ, không phải thao tác tùy chọn?

Dữ liệu trong RDS có thể bị hỏng/mất vì thao tác vận hành, lỗi logic ứng dụng, malware, account bị xâm phạm, thay đổi schema thiếu an toàn, sự cố vùng hoặc xóa nhầm instance. High Availability, automatic failover và replication bảo vệ một số loại lỗi hạ tầng nhưng **không thay thế bản backup lịch sử**.

Ví dụ: câu lệnh **DELETE FROM orders** được ứng dụng hoặc DBA thực thi hợp lệ ở primary. Một replica có thể sao chép chính xác thao tác xóa ấy. Khi primary failover sang standby, dữ liệu vẫn đã bị xóa. Cần **khôi phục về thời điểm trước lỗi** hoặc phục hồi chọn lọc từ backup để xử lý lỗi logic này.

### 2.1. Các năng lực khác nhau

| Cơ chế | Giải quyết | Không giải quyết mặc định |
|---|---|---|
| RDS High Availability, primary/secondary | Hỏng primary/VM, failover | Xóa/cập nhật dữ liệu nhầm được replicate |
| Read-only replica | Mở rộng lượt đọc | Không phải bản lịch sử bất biến |
| **Data backup** | Khôi phục tại thời điểm snapshot/backup | Thay đổi xảy ra sau bản backup |
| **Binlog cục bộ** | Replication, data tracking, nguồn tạo log backup | Bảo đảm bản backup phục hồi dài hạn |
| **RDS log backup** | Lưu chuỗi thay đổi để replay cho PITR | Không khôi phục độc lập nếu không có full data backup |
| **PITR** | Dựng lại DB ở thời điểm trước lỗi trong khoảng hỗ trợ | Không hoàn tác chọn lọc một giao dịch trên production tự động |
| Cross-region backup | Bảo vệ bản backup khi một region gặp sự cố | Không mặc định đạt RPO bằng 0 hoặc failover tức thời |
| Export logic, DBS/Data Disaster Recovery | Backup theo database/table, lưu trữ/khôi phục theo nhu cầu | Không tự thay chính sách RDS PITR nếu chưa cấu hình tương ứng |

### 2.2. Bốn câu hỏi cần trả lời trước khi mua hạ tầng

- **Dữ liệu nào là quan trọng?** Đơn hàng và thanh toán khác cache, session hoặc ảnh có thể tái tạo.
- **Mất bao nhiêu dữ liệu là chấp nhận được?** RPO đặt ra, ví dụ tối đa 5 phút; không nhầm với retention 7 ngày.
- **Được ngừng dịch vụ bao lâu?** RTO mục tiêu, ví dụ 60 phút, phải đo trong diễn tập.
- **Cần giữ dữ liệu bao lâu để tuân thủ?** 7/30/90 ngày hoặc yêu cầu lưu trữ dài hạn, cân nhắc chi phí và quyền truy cập.

**Không có chiến lược backup nào được xem là đã hoạt động chỉ vì nút Enable bật.** Cần chứng minh bằng lần phục hồi dữ liệu thật trong sandbox, log kết quả, thời gian và phạm vi mất dữ liệu.

## 3. Bốn lớp dữ liệu phục hồi trong ApsaraDB RDS MySQL

~~~mermaid
flowchart TB
    APP["Spring Boot / ACK / ECS\nSQL transactions"] --> DB["RDS MySQL primary\nlive data + local binlogs"]
    DB --> FULL["Data backup / snapshot\nbackup storage của RDS"]
    DB --> LOG["Log backup\nbinlog được upload lên backup storage"]
    FULL --> ENGINE["RDS restore engine"]
    LOG --> ENGINE
    ENGINE --> REC["Restored RDS instance\nstate at target time"]
    REC --> VERIFY["Schema/counts/checksums\nbusiness validation"]
    VERIFY --> CUT["Controlled cutover / selective migration"]
~~~

### 3.1. Data backup

RDS tạo **data backup sets** định kỳ. Phương pháp cụ thể tùy local disk/cloud disk và cấu hình: backup vật lý hoặc snapshot. RDS MySQL data backup thường **bật mặc định và không thể tắt**; tối thiểu hai lần mỗi tuần, retention cơ bản tối thiểu 7 ngày, trong khi phiên bản/chính sách có thể cho nhiều lựa chọn tần suất hơn.

Data backup là **mốc nền** để phục hồi. Nó chứa trạng thái nhất quán của dữ liệu tại thời điểm backup theo cơ chế sản phẩm. Tăng tần suất full backup có thể rút ngắn thời gian replay log sau một sự cố nhưng làm thay đổi dung lượng, lịch backup và chi phí.

### 3.2. Binlog nằm trên RDS instance

**MySQL binary log** ghi sự kiện thay đổi dữ liệu (DML/DDL theo cấu hình) để hỗ trợ replication, data tracking và phục hồi. Trên **ApsaraDB RDS for MySQL**, binlog cục bộ luôn được bật, không thể tắt như với một MySQL tự quản thông thường.

Binlog có thể giữ trên **local storage của RDS instance** và được quản lý bằng chính sách **Local Log Retention Policy**. Việc loại log cũ khỏi đĩa instance khi đủ điều kiện **không đồng nghĩa mất các log backup đã được upload** vào không gian sao lưu của RDS.

### 3.3. Log backup lưu ngoài dung lượng instance

Khi **Log Backup** bật, Alibaba Cloud sao chép/upload binlog tới **backup storage** để tạo log backup sets. Chúng giúp engine phục hồi replay các sự kiện sau bản full backup đến một thời điểm được chọn.

- **Local binlog:** dùng cho replication/data tracking, chiếm storage gắn với instance.
- **Log backup:** bản log trong RDS backup storage, tính vào tổng backup usage và chính sách retention; dùng cho PITR.
- **General log/slow query/error log:** phục vụ chẩn đoán, **không thay được binary log chain** để PITR.

**Quan trọng:** nếu tắt **RDS Log Backup**, bản log backup hiện hữu có thể bị xóa tự động trong **1–3 phút**, và khả năng PITR có thể mất ngay. Đừng tắt chỉ để tiết kiệm dung lượng khi chưa được phê duyệt.

### 3.4. PITR là một kết quả khôi phục, không phải một file riêng

**Point-in-Time Recovery** là quy trình khôi phục **trạng thái DB tại một thời điểm cụ thể** trong khoảng thời gian được Console/API xác nhận. Nền tảng chọn full data backup hợp lệ rồi replay chuỗi log tới thời điểm đích.

Một DB backup + binlog *không* đủ nếu:

- Full backup nền đã bị xóa/không thể dùng.
- Chuỗi log bị thiếu đoạn giữa hai mốc.
- Log backup chưa bật trước thời điểm xảy ra sự cố.
- Thời điểm cần phục hồi nằm ngoài **available recovery time range**.
- Storage/permission/region/engine constraints không đáp ứng.

## 4. Timeline minh họa cách PITR hoạt động

~~~mermaid
flowchart LR
    B["02:00\nFull data backup"] --> A["09:40\nĐơn hàng hợp lệ"]
    A --> C["10:14:58\nTrạng thái tốt"]
    C --> D["10:15:00\nDELETE nhầm"]
    D --> E["10:20\nPhát hiện sự cố"]
    B -. "Restore nền + replay logs" .-> R["PITR target\n10:14:59 UTC theo giả định"]
    R --> V["Instance mới\nkiểm tra đơn hàng"]
~~~

Bài toán đơn giản hóa: **02:00 UTC** có data backup; log backup đã lưu liên tục từ sau backup; trước **10:15 UTC** dữ liệu đúng; tại 10:15 một transaction xóa sai được commit; 10:20 mới phát hiện.

Cách phục hồi:

1. Chọn **điểm đích 10:14:59 UTC** (một giây trước thay đổi lỗi, nếu đây là thời điểm commit đã xác minh).
2. RDS phục hồi bản data backup phù hợp từ 02:00 hoặc mốc gần hơn.
3. Hệ thống áp các binlog events **đến thời điểm đích**.
4. Tạo bản dữ liệu độc lập để kiểm tra, thay vì quay ngược production tùy tiện.
5. So sánh dữ liệu được phục hồi với dữ liệu production và quyết định có **copy riêng các rows bị mất** hoặc chuyển cả workload sang instance mới.

**Giới hạn quan trọng:** nếu có giao dịch hợp lệ và giao dịch lỗi commit **trong cùng giây**, chọn mốc thời gian theo giây có thể không tách chính xác hai giao dịch. Cần điều tra transaction ordering/binlog position hoặc dùng khôi phục chọn lọc sau đó để tránh mất giao dịch hợp lệ. Với giao dịch thanh toán/đơn hàng, việc chọn thời điểm là quyết định nghiệp vụ và phải được kiểm chứng, không lấy 10:14:59 chỉ vì dễ nhớ.

### 4.1. PITR không “undo” database production tại chỗ

Trong workflow **full-instance restore** của RDS MySQL, phương án an toàn và phổ biến là **tạo RDS instance mới** ở trạng thái thời điểm đích, giữ nguyên source để đối chiếu. RDS có chức năng **khôi phục database/table tới instance hiện có** trong những cấu hình được hỗ trợ, nhưng chức năng này thường tạo bảng/database mới hoặc tên suffix để **tránh ghi đè** và có giới hạn theo storage type.

**Không nhầm** “restore table vào instance gốc” với **rollback toàn bộ instance đang nhận traffic**. Chọn thao tác restore theo phạm vi và destination cụ thể của Console.
## 5. RPO, RTO, retention và recovery window: bốn con số không giống nhau

Trong một kế hoạch DR, các thuật ngữ này phải được ghi thành yêu cầu đo được:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **RPO** (Recovery Point Objective) | Mất tối đa bao nhiêu dữ liệu? | 5 phút |
| **RTO** (Recovery Time Objective) | Dịch vụ được gián đoạn tối đa bao lâu? | 60 phút |
| **Retention** | Backup/log được giữ bao nhiêu ngày? | 7 hoặc 30 ngày |
| **Recovery window** | Những mốc thời gian nào thực sự có thể restore? | 2026-11-22 02:00 đến 2026-11-29 09:59 UTC |
| **Recovery point (target)** | Phục hồi về đúng thời điểm nào? | 2026-11-29 09:40:00 UTC |
| **Restore duration** | Việc dựng instance/replay logs/validate/cutover mất bao lâu? | Kết quả diễn tập |
| **Log backup lag** | Các bản log đã được đưa tới backup storage trễ bao lâu? | Metric quan sát theo instance |
| **Maximum tolerable downtime** | Giới hạn nghiệp vụ cuối cùng chấp nhận? | Do chủ hệ thống xác nhận |

### 5.1. RPO không bằng thời gian giữ log

Cấu hình lưu log backup **30 ngày** có nghĩa nhắm giữ khả năng phục hồi trong lịch sử 30 ngày, **không chứng minh mất dữ liệu tối đa 30 ngày hoặc 0 giây** khi region đột ngột hỏng. RPO thực tế phụ thuộc log upload lag, backup chain, trạng thái instance, độ trễ cross-region và điểm phục hồi cuối có sẵn.

### 5.2. RTO không bằng thời gian bấm nút Restore

RTO trải từ **phát hiện sự cố → phân loại → chọn target → dựng instance → replay log → kiểm tra dữ liệu → cập nhật ứng dụng/endpoint → smoke test**. Nếu phục hồi dữ liệu mất 15 phút nhưng network/cutover/validation mất 90 phút, RTO thực tế có thể hơn 105 phút.

### 5.3. Backup thành công chưa đủ để cam kết phục hồi

Một kế hoạch chỉ được xem là đạt khi:

1. Bản full backup có trạng thái **Completed/Successful**.
2. Log backup liên tục cho khoảng thời gian cam kết; có **available recovery range** xác nhận.
3. Một bản được chọn có thể restore lên destination hợp lệ.
4. Dữ liệu phục hồi đạt kiểm tra schema, integrity và nghiệp vụ.
5. Có đường cutover an toàn và đã đo RTO/RPO bằng diễn tập.

Tài liệu RDS MySQL mô tả PITR khả dụng đến **đơn vị giây** trong retention; điều đó là **độ phân giải mốc phục hồi**, không phải lời bảo đảm mọi yêu cầu DR đều đạt **RPO = 0**.

## 6. Lập chính sách data backup cho RDS MySQL

### 6.1. Full backup: lịch và thời gian lưu

Đối với RDS MySQL theo backup policy cơ bản:

- **Data backup bật mặc định, không thể tắt.**
- **Tần suất tối thiểu hai lần mỗi tuần**; có thể cấu hình chu kỳ nhiều hơn nếu hỗ trợ.
- **Retention tối thiểu 7 ngày** và có các mức dài hơn; tài liệu chuẩn nêu thường **7–730 ngày** cho regular backups, có **archived backups** nếu cấu hình giữ lâu hơn 730 ngày ở các loại instance được hỗ trợ.
- **Backup start time** nên nằm ngoài đỉnh giao dịch nếu có thể, tránh tranh chấp I/O và ảnh hưởng tính ổn định.
- Cấu hình backup phụ thuộc **engine version, RDS edition, local SSD/cloud disk, region và advanced backup policy**.

**Không suy luận một snapshot mỗi 15 phút tự tạo PITR**: high-frequency snapshot/incremental backup là tính năng và mô hình tính phí khác với **binary log backup**. Cần xem chính xác feature, quota và policy đã bật.

### 6.2. Đặt chu kỳ theo RTO và chi phí

| Loại ứng dụng | Chu kỳ data backup đề xuất để đánh giá | Log backup | Nhận xét |
|---|---|---|---|
| Sandbox thử nghiệm | Tối thiểu theo dịch vụ | Tùy yêu cầu PITR/lab | Không nên chứa dữ liệu nhạy cảm |
| Website bán hàng nhỏ | Ít nhất theo chu kỳ chuẩn, cân nhắc hằng ngày | **Bật** nếu cần PITR | Dễ phục hồi lỗi dữ liệu logic |
| Thanh toán, đơn hàng quan trọng | Full định kỳ và kiểm chứng | **Bắt buộc nếu RPO đòi lịch sử liên tục** | Thêm DR/HA, quy trình diễn tập |
| Dữ liệu lớn/TB | Backup/snapshot theo quy mô và RTO | Bật theo RPO | Đo restore time và replay overhead |
| Lưu trữ hồ sơ dài hạn | Regular + archive theo compliance | Không mặc định kéo log bằng số năm | Lập chính sách lưu trữ riêng |

Bảng là **đề xuất thiết kế**, không phải cấu hình mặc định hay SLA Alibaba Cloud. Việc backup hằng ngày không tự làm RPO tốt hơn nếu PITR vẫn bị tắt.

### 6.3. Các bước xem/chỉnh trong Console

1. Đăng nhập **ApsaraDB RDS Console**, chọn **region** và instance đúng.
2. Vào **Backup and Restoration / Backup and Recovery** (tên có thể thay đổi theo giao diện).
3. Mở **Backup Strategy/Backup Policy**.
4. Kiểm tra **Basic Backup** hoặc **Advanced Backup** policy đang dùng; tham số cùng ý nghĩa nhưng bố cục khác nhau.
5. Xem **Full Backup Start Time, Full Backup Cycle, Full Backup Retention Period, Next Scheduled Backup Time**.
6. Chọn lịch và retention phù hợp RTO/compliance/quota; không giảm thời gian giữ trước khi thảo luận với chủ dữ liệu.
7. Xem danh sách **data backup sets**, xác nhận lần backup gần nhất **Success/Completed** và kích thước.
8. Ghi lại cấu hình **trước/sau, người phê duyệt, thời điểm thay đổi** vào change record.

### 6.4. Manual backup trước thay đổi có rủi ro

Trước migration DDL, nâng phiên bản ứng dụng, nhập dữ liệu hàng loạt hoặc chạy cleanup job, cân nhắc một **manual data backup** để có thêm restore point gần sự kiện. Tuy nhiên manual backup **không thay thế log backup**, và **backup request được tạo không đồng nghĩa đã hoàn thành**.

Cần đợi trạng thái backup thành công, xác nhận recovery window và ước lượng đủ dung lượng trước khi triển khai thay đổi. Với dữ liệu lớn, việc chạy DDL dài hoặc thao tác UPDATE nặng trong giờ backup có thể làm backup thất bại hoặc ảnh hưởng hiệu năng; sắp xếp cửa sổ bảo trì thích hợp.

## 7. Binlog cục bộ và log backup: chính sách retention khác nhau

### 7.1. Binlog chứa gì?

MySQL binlog ghi các events phục vụ replication và tracking của thay đổi. Hình thức biểu diễn có thể phụ thuộc **binlog_format** (ROW, STATEMENT hoặc MIXED) và engine/version/cấu hình. Với ROW, log bao gồm biến đổi ở row level; với STATEMENT, chứa câu lệnh SQL; không giả định mọi đoạn log sẽ hiện ra dưới dạng SQL dễ đọc.

Trên RDS MySQL, quyền truy cập binlog thường bị giới hạn theo role; không yêu cầu root/SSH vào server để đọc file. Tham khảo các biến ở mức read-only nếu có quyền:

~~~sql
-- Các câu lệnh chỉ đọc, dùng trên tài khoản RDS được cấp quyền.
SELECT @@version AS mysql_version;
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
~~~

**Không dùng lệnh PURGE BINARY LOGS hoặc chỉnh chính sách dọn log cục bộ** trên production như một bước thực hành. Binlog có thể đang phục vụ replication và backup; Alibaba Cloud có chính sách dọn riêng.

### 7.2. Local retention policy

Tài liệu RDS MySQL 2026 nêu các giá trị mặc định thường gặp:

| Tham số local binlog | Mặc định tham khảo | Vai trò |
|---|---:|---|
| Retention Period | **3 giờ** | Giữ log cục bộ trong thời gian tối đa, nếu đã backup thành công |
| Maximum Storage Space Usage | **30%** storage instance | Ngăn binlog chiếm quá nhiều disk |
| Maximum Files to Retain | **60 files** | Giới hạn số binlog files |
| Available Storage Space | Có tuỳ chọn auto-delete | Dọn log khi storage usage cao/ít dung lượng |

Đây là **default của local logs** trong tài liệu, có thể khác theo engine/edition/region. RDS có thể tự dọn log cục bộ khi điều kiện an toàn đáp ứng (ví dụ log đã được backup). **Không dùng retention 3 giờ của local binlog để suy luận PITR chỉ tồn tại 3 giờ**: PITR dựa vào **log backup storage**, thường giữ nhiều ngày.

### 7.3. Log backup retention và rủi ro khi tắt

Đối với Standard Log Backup trong RDS MySQL:

- **Bật mặc định** trong cấu hình sản phẩm hiện hành; phải xác nhận instance cụ thể.
- Thời gian giữ phổ biến **7–730 ngày**, mặc định **7 ngày**.
- Với policy cơ bản, log backup retention **không vượt data backup retention**.
- Một số instance **RDS MySQL 5.7 Basic Edition** cố định log retention 7 ngày.
- Tắt log backup có thể **xóa log backup sets trong 1–3 phút**; không thể khôi phục chúng sau khi đã xóa.

Tài liệu RDS có cả cách gọi **Log Backup**, **Point-in-time Restore/Recovery** và phiên bản policy mới. Khi nút **Point-in-time Recovery** được tắt trên chính sách tương ứng, **Log Backup cũng có thể bị tắt**, khiến PITR không còn khả dụng. Phải kiểm tra thông báo xác nhận trong Console.

### 7.4. Binlog liên tục quyết định khả năng PITR

~~~mermaid
flowchart LR
    F["Full backup T0"] --> L1["binlog T0-T1"]
    L1 --> L2["binlog T1-T2"]
    L2 --> L3["binlog T2-T3"]
    L3 --> R["PITR tại T3"]
    X["Thiếu log T1-T2"] -. "Chuỗi không còn liên tục" .-> L2
~~~

Giả sử có đầy đủ full backup, nhưng thiếu log từ 03:15 đến 03:20. Không thể đơn giản áp log sau 03:20 vào trạng thái 03:15 và gọi đó là PITR chính xác tại 04:00, vì DB có thể mất các transaction trong khoảng trống. **Không hứa phục hồi vượt đoạn thiếu log** mà chưa có cơ chế backup hợp lệ khác.

## 8. Standard Log Backup so với Enhanced PITR

Alibaba Cloud đã triển khai từng giai đoạn cơ chế **Point-in-Time Recovery (PITR) policy tăng cường** cho RDS MySQL. Hai cách có cùng nền tảng data backup + binlog, nhưng khác **quản lý retention/độ dài recovery window**.

### 8.1. Standard log backup truyền thống

Với retention 7 ngày và full backup vài lần/tuần, khả năng chọn một thời điểm cách đây đúng 7 ngày có thể dao động do **bản full backup phụ thuộc** bị xóa hoặc backup bị trễ. Do đó, một số trường hợp có retention cấu hình 7 ngày nhưng **available recovery range** thực tế bắt đầu muộn hơn mong đợi.

Đây là lý do phải đọc **Time Range of Specific Points in Time for Restoration** hoặc thông tin recovery range có thực, không suy từ con số retention thuần.

### 8.2. Enhanced PITR bảo vệ cửa sổ thời gian

Chế độ PITR tăng cường giữ **một full backup hợp lệ trước đầu cửa sổ được bảo vệ** và toàn bộ log backups tiếp theo để bảo đảm chuỗi phục hồi. Ví dụ đặt window **7 ngày**, hệ thống có thể cần giữ **7–9 ngày dữ liệu backup** hoặc một số backup sets bổ sung để che đoạn trước mốc 7 ngày.

Chế độ Enhanced PITR **chỉ khả dụng ở các region/instance đáp ứng điều kiện**. Tài liệu Alibaba Cloud nói rollout theo region, storage và version; instance mới có thể cần thời gian sau khi tạo trước khi chức năng PITR mới xuất hiện.

| Tiêu chí | Standard Log Backup | Enhanced PITR |
|---|---|---|
| Nguồn dữ liệu | Full data backup + log backup | Giống nhau |
| Quản lý retention | Gắn với chu kỳ backup/log retention truyền thống | Giữ thêm backup dependency cho recovery window |
| Khoảng lịch sử restore | Có thể dao động gần ranh giới retention | Thiết kế để bảo vệ đủ khoảng thời gian cấu hình |
| Cấu hình | Log Backup + retention | Bật Point-in-time Recovery + retention/window |
| Khả dụng | Nhiều loại RDS MySQL | Rollout có điều kiện region/instance |
| Chi phí | Backup storage vượt quota | Có thể giữ thêm backups/logs và phát sinh phí |

**Đừng coi Enhanced PITR là khả năng khôi phục dữ liệu đã bị xóa khỏi backup storage trước khi bật.** Việc chuyển chế độ không tái tạo lịch sử đã mất, và chỉ bảo vệ window theo điều kiện hiện tại.

### 8.3. Kiểm tra policy và recovery range

1. Vào **RDS → Backup and Restoration → Backup Strategy**.
2. Xem **Log Backup**, **Point-in-time Recovery**, retention và cửa sổ restore trên Console.
3. Nếu enhanced PITR khả dụng, kiểm tra điều kiện bật và cấu hình theo chính sách dữ liệu.
4. Xem **Time Range of Specific Points in Time for Restoration** hoặc API recovery-time tương ứng để xác định mốc thực tế.
5. Ghi **ngày/giờ theo timezone**, so sánh với mục tiêu retention/RPO.
6. Đặt alert khi range bị ngắn hơn chính sách hoặc log backup thất bại.
7. Diễn tập restore một mốc sát đầu window để kiểm tra kết quả.

Chọn **7 ngày** cho một hệ thống có nguy cơ phát hiện lỗi âm thầm sau 3 tuần có thể không đủ. Retention phải dựa trên **thời gian phát hiện lỗi + quy định tuân thủ**, không dựa đơn thuần vào default.
## 9. Quy trình PITR toàn bộ RDS MySQL sang instance mới

**Tình huống:** production RDS MySQL vẫn hoạt động nhưng một lệnh xóa nhầm dữ liệu lúc 10:15 UTC. Chủ dữ liệu cần phiên bản DB trước lỗi, muốn tránh ghi đè ngay instance gốc.

### 9.1. Preflight bắt buộc

| Điều kiện | Cần kiểm tra |
|---|---|
| Instance | Đúng account, region, instance ID, engine version, edition |
| Sự cố | Thời gian phát hiện, người xác nhận, phạm vi bảng/DB |
| Target time | Mốc **trước commit lỗi**, timezone được quy đổi rõ |
| Backup foundation | Full backup hợp lệ trước target và log backup liên tục |
| Recovery range | Target nằm trong **available recovery time range** hiển thị |
| Billing | Quyền và ngân sách tạo RDS instance mới |
| Network | VPC/vSwitch, Security Group, whitelist, endpoint và ứng dụng kiểm tra |
| Account | Quyền đọc DB sau restore, password/privileges và thông tin quản trị |
| Integrity | Tiêu chí row counts, checksum, foreign keys, số đơn hàng |
| Cutover | Kế hoạch dừng writes/quy trình sync chọn lọc/rollback |
| Security | RAM authorization, audit logs, mã hóa và phân loại dữ liệu |

**Không chọn thời điểm chỉ bằng cảm giác.** Nếu có transaction lớn chạy qua 10:15, thời điểm bắt đầu request khác thời điểm **commit**. Đối chiếu application logs, database audit, SQL Explorer, DMS data tracking, trace IDs và change ticket để khoanh mốc.

### 9.2. Thao tác restore qua Console

1. Đăng nhập **ApsaraDB RDS Console**, chọn region chứa instance và instance ID nguồn.
2. Vào **Backup and Restoration**.
3. Chọn **Restore Database/Restore Instance** hoặc thao tác restore tương ứng từ bản backup.
4. Chọn **Restore Mode: By Time / Point in Time**.
5. Chọn chính xác **Restoration Time** nằm trong **available recovery range**.
6. Cấu hình **instance mới**: region/zone cho phép, billing method (ví dụ pay-as-you-go cho diễn tập ngắn), storage/compute, VPC/vSwitch, network access và các tham số được Console yêu cầu.
7. Xem phí ước tính và tạo instance; **không đụng instance nguồn** trong toàn bộ quá trình restore full instance.
8. Chờ tiến trình restore hoàn tất và instance mới ở trạng thái **Running**.
9. Truy cập instance mới qua **private endpoint**, kiểm tra schema, data integrity, accounts và permissions.
10. Ghi thời gian phục hồi, mốc target, ID instance, backup chain và các bài kiểm thử; **chưa cập nhật production connection string** khi chưa qua phê duyệt.

Tài liệu full-data restore của Alibaba Cloud mô tả thao tác này theo hướng **tạo một RDS MySQL instance mới**. Restore toàn bộ instance không có nghĩa copy thẳng backup xuống production và ghi đè. Các thông tin như whitelist, backup settings hoặc một số account/parameter settings được kế thừa theo quy tắc của dịch vụ, nhưng vẫn **phải xác minh thủ công**.

### 9.3. Sau restore, kiểm chứng có hệ thống

- **Source schema:** các bảng và index mong đợi có tồn tại không?
- **Đơn hàng quan trọng:** những đơn trước sự cố có đầy đủ, số tiền và trạng thái đúng không?
- **Giao dịch sau mốc target:** có giao dịch hợp lệ bị bỏ khỏi restored instance không? Cần kế hoạch merge/replay.
- **Khóa ngoại/unique constraints:** restore có còn tham chiếu đúng không?
- **Sequences/auto-increment:** có collision nếu merge vào production không?
- **Tài khoản/permissions:** đúng least privilege; không mở public RDS endpoint chỉ để test.
- **Ứng dụng:** dùng staging app kiểm tra read-only/smoke tests trước.
- **Runtime:** so sánh phiên bản MySQL, character set, time zone, SQL mode, stored procedures/triggers/events.

**Không trỏ ngay production vào clone đã restore** nếu có các writes hợp lệ sau target hoặc state ở các systems khác như Redis, OSS, Message Queue. Cần thực hiện **reconciliation** theo nghiệp vụ.

## 10. Restore chỉ một database hoặc một số bảng

Không phải sự cố nào cũng cần phục hồi cả RDS instance. Nếu chỉ bảng **orders** bị xóa nhầm, phục hồi toàn bộ instance về mốc cũ có thể làm mất dữ liệu hợp lệ của **customers, inventory, payments** phát sinh sau đó.

### 10.1. Quyết định theo phạm vi

| Phạm vi cần lấy lại | Phương án phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Toàn bộ instance tại thời điểm T | Full PITR vào **instance mới** | Sau restore phải xử lý mọi writes sau T |
| Vài tables trong một database | RDS **individual database/table restore** nếu hỗ trợ | Giới hạn edition, storage type, destination và phí |
| Một số rows bị xóa/cập nhật sai | Restore clone trước T → trích rows → merge có kiểm soát | Không ghi đè các rows được sửa hợp lệ sau T |
| Database riêng lẻ cần export | Logical dump hoặc Data Disaster Recovery/DBS | Kiểm tra consistency và binlog/PITR riêng |
| Khôi phục server không còn chạy | Backup retained after release/recycle bin/cross-region | Chính sách giữ backup sau khi xóa instance |
| Nhiều dịch vụ đồng bộ dữ liệu | Restore + reconciliation/outbox/compensation | Đảm bảo tổng thể nghiệp vụ nhất quán |

### 10.2. RDS MySQL database/table restore có điều kiện

Tài liệu riêng của Alibaba Cloud về khôi phục **individual databases and tables** mô tả:

- Có chế độ **standard restoration** và **fast restoration** với giới hạn khác nhau.
- Với **Premium Local SSD**, standard restore có thể hỗ trợ **original instance hoặc new instance** theo điều kiện.
- Với **cloud disks**, database/table restore tiêu chuẩn thường chỉ hỗ trợ **original instance**.
- **Fast restoration** có hạn chế về storage type, destination và gói free/paid; không coi mọi instance đều được chọn “Any Point in Time”.
- Khi restore vào original instance, có thể tạo các bảng mới với hậu tố như **_backup**, tránh ghi đè dữ liệu hiện tại.
- Một số tính năng mới có thể yêu cầu **CDM/fast database-table restore**, billing method và retention riêng.

**Phải xem Capability/Available Methods trong Console đúng instance.** Không đưa giả định “cloud disk có thể restore từng table vào new instance” vào runbook nếu trang sản phẩm không cho phép.

### 10.3. Quy trình phục hồi bảng riêng an toàn

1. Kiểm tra **individual database/table restore** có hỗ trợ engine/edition/storage type không.
2. Chọn database/table cần khôi phục, **mốc PITR trước lỗi** hoặc backup set phù hợp.
3. Chọn destination và tên target **không trùng tên production** nếu quy trình cho phép.
4. Chờ restore hoàn tất rồi **so cấu trúc cột, row count và các khóa liên kết**.
5. Trước khi merge, xác định các rows được thay đổi hợp lệ sau sự cố.
6. Dùng **staging table**, batch import hoặc SQL upsert có khóa nghiệp vụ/transaction được review.
7. Thực hiện với giới hạn QPS/lock timeout thích hợp; ghi audit cho từng batch.
8. Chỉ đánh dấu completed sau khi đối chiếu trạng thái với dữ liệu hệ thống khác và business owners.
9. Cleanup bảng **_backup**/clone sau khi hết thời hạn giữ để rollback và kiểm toán.

Không thực hiện trực tiếp **REPLACE INTO** cho một bảng quan trọng nếu chưa hiểu cascades/foreign keys/triggers: thao tác này có thể tạo xóa-chèn lại và hiệu ứng dây chuyền.

## 11. Chọn target time theo timezone và thứ tự giao dịch

### 11.1. Đồng hồ của ai?

Một hệ thống có thể dùng các thời điểm sau:

- **User-facing time** theo Asia/Ho_Chi_Minh (UTC+07:00).
- **Application logs** theo UTC hoặc local timezone của container.
- **RDS/MySQL server time_zone** có thể khác UTC.
- **Console restore time** hiển thị theo timezone/giao diện hiện hành.
- **Audit events** chứa timestamps theo nguồn log và độ phân giải khác nhau.

**Quy tắc:** trước khi nhập Restoration Time, chuyển về một hệ quy chiếu (khuyến nghị UTC) rồi xác nhận Console đang dùng timezone nào. Không chọn 10:14:59 của Việt Nam như 10:14:59 UTC.

Ví dụ:

| Sự kiện | Giờ TP.HCM (UTC+7) | UTC |
|---|---|---|
| Backup full minh họa | 09:00, 29/11/2026 | 02:00, 29/11/2026 |
| DELETE nhầm commit | 17:15, 29/11/2026 | 10:15, 29/11/2026 |
| Target dự định | 17:14:59, 29/11/2026 | 10:14:59, 29/11/2026 |
| Phát hiện | 17:20, 29/11/2026 | 10:20, 29/11/2026 |

Những mốc này là **dữ liệu ví dụ**, không phải event của một RDS instance thật.

### 11.2. Lấy mốc commit lỗi đáng tin hơn timestamp thao tác

Một sự kiện thao tác có thể xảy ra qua nhiều bước:

1. Operator mở SQL console lúc 10:14:58.
2. Query bắt đầu thực thi lúc 10:15:01.
3. Transaction **COMMIT** lúc 10:15:07.
4. Application alert lúc 10:15:15.

Nếu lấy 10:14:59, có thể loại cả những giao dịch hợp lệ giữa 10:15:00–10:15:06. Nếu phục hồi tới 10:15:08, câu lệnh xóa sai có thể đã được replay. Cần phân tích **transaction boundary** và lựa chọn có kiểm chứng: phục hồi trước commit lỗi rồi merge các giao dịch hợp lệ phát sinh sau target.

### 11.3. Rủi ro với precision một giây

RDS MySQL PITR cho phép chọn **mốc theo giây** trong range. Khi hàng trăm transactions commit trong cùng giây, một mốc giây không phải lúc nào cũng đủ phân định đúng một transaction. Với bài toán yêu cầu loại chính xác một giao dịch, cân nhắc khôi phục một clone và dùng **binlog event analysis, DMS data tracking, selective row recovery** ở môi trường cô lập; đừng tự áp dụng thao tác đảo ngược DML trên production.
## 12. MySQL binlog: cách đọc và kiểm tra an toàn

### 12.1. Binlog format

| Format | Chứa gì? | Khi xem log |
|---|---|---|
| STATEMENT | Các SQL statements có thể tái chạy | Dễ nhìn cú pháp nhưng có nondeterministic cases |
| ROW | Các row events ghi thay đổi | mysqlbinlog có thể giải mã để xem chi tiết |
| MIXED | Kết hợp STATEMENT và ROW | Phải phân tích theo từng event |

Ở RDS MySQL, format cụ thể phụ thuộc phiên bản và cấu hình; kiểm tra **binlog_format** thay vì giả định. Những câu lệnh SELECT thông thường không thay đổi dữ liệu sẽ không tạo events phục hồi dữ liệu như DML.

### 12.2. Kiểm tra biến cấu hình chỉ đọc

~~~sql
-- Chỉ đọc, thực hiện khi được cấp quyền trên RDS.
SELECT @@version AS mysql_version;
SHOW VARIABLES LIKE 'log_bin';
SHOW VARIABLES LIKE 'binlog_format';
SHOW VARIABLES LIKE 'binlog_row_image';
~~~

**Không chạy PURGE BINARY LOGS**, thay đổi replication settings hoặc tắt binlog trên production. RDS MySQL quản lý binlog để hỗ trợ replication và backup. Việc xem hoặc tải binlog tùy quyền, engine version, tính năng Console và audit policy của tài khoản.

### 12.3. Binlog cục bộ không phải file backup tải xuống

RDS quản lý binlog trên instance và **log backups** trong backup storage. Nếu có quyền, người dùng có thể tải một số file log backup qua Console/API theo sản phẩm; download có thể tạo task xử lý/định dạng và phí network/conversion.

**Đừng coi file binlog tải về là SQL dump**. Muốn replay đúng cần biết engine version, format, file sequence, GTID/positions, backup nền, compression/encryption, timezone và transaction boundaries. Với bài toán khôi phục RDS thông thường, chọn **Restore By Time** trong Console để dịch vụ kết hợp chain phù hợp thay vì ghép file thủ công.

### 12.4. mysqlbinlog chỉ dùng trong lab self-managed

Với MySQL **tự quản** hoặc bản phục hồi clone đã được tách khỏi production, **mysqlbinlog** có thể đọc các file binlog:

~~~bash
# Chỉ giải mã file binlog mẫu; không ghi vào database.
mysqlbinlog --verbose --base64-output=DECODE-ROWS \
  --start-datetime="2026-11-29 10:00:00" \
  --stop-datetime="2026-11-29 10:14:59" \
  ./binlog-demo.000001 > ./decoded-events.txt
~~~

**Lưu ý:** datetime filter do công cụ diễn giải theo timezone của môi trường/nguồn log; phải xác minh trước khi dùng. Ví dụ trên **chỉ đọc và xuất nội dung**, không pipe vào một MySQL server. Binlog có thể chứa PII hoặc dữ liệu nhạy cảm, nên output phải được bảo vệ và có retention.

### 12.5. Lỗi nguy hiểm phải tránh

- **Không tự replay binlog vào production** bằng pipe mysqlbinlog sang mysql khi chưa chứng minh transaction ordering/idempotency.
- **Không purge local binlogs để giảm phí backup**: phí backup storage khác local disk, và có thể ảnh hưởng replication.
- **Không giải nén hoặc đặt binary logs trong OSS public-read**.
- **Không tắt log backup** khi đang điều tra sự cố; có thể mất toàn bộ chuỗi lịch sử PITR.
- **Không lấy 3 giờ local binlog retention làm recovery window 3 giờ**: log backup giữ riêng.
- **Không coi một event SQL đã tìm thấy là bằng chứng có thể đảo ngược an toàn mọi bảng khác**: transaction có thể liên quan triggers, foreign keys hoặc multi-table operations.

## 13. Khi nào dùng Data Disaster Recovery (DBS) hoặc logical backup?

ApsaraDB RDS có backup mặc định, nhưng có thể cần backup bổ sung cho **subset tables, cross-account, thời gian lưu dài hoặc tiêu chí DR đặc biệt**.

### 13.1. Đánh giá các công cụ

| Công cụ | Phù hợp | Hạn chế |
|---|---|---|
| **RDS full data + log backup** | PITR toàn bộ instance do dịch vụ quản lý | Backup cơ bản cùng region, chain/retention giới hạn |
| **RDS individual table/database restore** | Lấy một bảng/DB nếu engine hỗ trợ | Giới hạn storage/edition/destination, có thể có phí CDM |
| **RDS cross-region backup** | Bản backup dự phòng ở region khác | Đồng bộ không tức thời, phí và điều kiện restore |
| **Data Disaster Recovery (DBS)** | DB/table backup, lịch backup, cross-account/OSS tùy gói | Có phí riêng, cấu hình schedule và quyền |
| **mysqldump hoặc logical export** | Migration một database/table, điều tra schema | Không có PITR nếu không quản binlog chain riêng |
| **DTS (Data Transmission Service)** | Migration và đồng bộ thay đổi liên tục | **Không phải bản backup bất biến**; lỗi DML có thể replicate |
| **Self-managed binlog replay** | Phục hồi nâng cao sau full backup trong sandbox | Cần chuyên môn, có nguy cơ tạo thêm corruption |

**DBS/Data Disaster Recovery không thay yêu cầu data backup RDS.** Nếu chọn thêm DBS, phải biết rõ đang backup những tables nào, retention, dữ liệu ở region/account nào, có incremental log hay không, lịch restore và ngân sách.

### 13.2. Logical backup với mysqldump có giới hạn gì?

- Dump/import nhiều TB dữ liệu có thể rất chậm, RTO không đạt.
- Tùy engine/storage, **--single-transaction** giúp có snapshot nhất quán với InnoDB khi không có DDL cạnh tranh; không bảo đảm mọi table engines.
- Cần kiểm tra backup **triggers, routines, events, user privileges, collations, timezone** theo mục tiêu; mặc định có thể không đủ.
- Nếu không có log chain tương ứng, chỉ restore về **thời điểm dump**.
- Dump SQL plaintext cần mã hóa, quản lý access, retention và quyền đọc các bảng nhạy cảm.

Ví dụ một lệnh **dump chỉ đọc** trong sandbox với quyền phù hợp:

~~~bash
# Chỉ chạy trên database demo, không đưa password vào CLI args.
mysqldump --single-transaction --quick \
  --routines --triggers --events \
  --databases pitr_lab > ./pitr_lab.sql
~~~

Lệnh này xuất dữ liệu và metadata tùy quyền; **không tự tạo PITR**. Khi restore file SQL phải dùng tài khoản và destination cô lập. Không tự chạy import lên production vì file dump có thể chứa DDL/DML xóa dữ liệu hiện tại.

## 14. Khôi phục sự cố xóa nhầm: lựa chọn theo mức độ nghiêm trọng

### 14.1. Sự cố chỉ một số hàng trong orders

Đơn hàng **O-1024** bị xóa, nhưng production vẫn nhận nhiều đơn hợp lệ. Chiến lược ưu tiên:

1. **Giữ nguyên production RDS** và giới hạn tác động: tạm dừng batch job nguy hiểm, giữ audit.
2. Xác định thời điểm commit lỗi, user/process và phạm vi rows.
3. Chọn PITR **vào instance mới** tại thời điểm trước lỗi.
4. Truy vấn bản clone để lấy rows cần phục hồi và các dữ liệu phụ thuộc (order_items, payments, shipment links).
5. So sánh với production hiện tại: rows nào đã tồn tại, bị thay đổi hợp lệ, hay không còn?
6. Duyệt **selective insert/upsert** trong một transaction có điều kiện, bảo vệ unique keys và không làm phát sinh triggers/events ngoài ý muốn.
7. Ghi log transaction ID, trước/sau và báo cáo đối soát.
8. Giữ clone đến khi qua cửa sổ kiểm chứng, rồi cleanup có kiểm soát.

### 14.2. Toàn bộ schema bị DROP hoặc ransomware

Nếu nhiều tables/database bị xóa, việc merge thủ công có thể không thực tế. Có thể cần:

- **Freeze writes** sau khi xác nhận kế hoạch để tránh tiếp tục thay đổi nguồn.
- **Quarantine credentials** đã bị lạm dụng và hạn chế access.
- Restore một **full clone trước thời điểm bị phá hủy**.
- Verify schema, account permissions, dữ liệu business và malware/SQL injection root cause.
- Nếu mất quá nhiều writes hợp lệ giữa mốc restore và cutover, cân nhắc **data reconciliation** trước khi chuyển endpoint.
- Chạy DR cutover có rollback plan: cập nhật connection strings/secret/DNS/route và đợi connection pools chuyển sang instance mới.

**Không thông báo RPO=0 khi clone không chứa các giao dịch sau target**. Nếu khả năng ghi tiếp trên production tồn tại, cần một kế hoạch merge rõ ràng.

### 14.3. Instance bị xóa/released

Khôi phục từ một instance đã bị xóa khác với restore PITR của instance đang hoạt động. Có thể dùng:

- **Recycle bin** của RDS trong khoảng thời gian mà sản phẩm cho phép.
- **Deleted Instance Backups**, nếu backup retention sau release được bật/đủ điều kiện.
- **Cross-region backup** nếu đã bật trước sự cố.
- **DBS/self-managed dump** nếu có bản backup độc lập.

Tài liệu Alibaba Cloud năm 2026 nêu recycle-bin windows có điều kiện theo kiểu release/overdue và thời điểm instance được xóa. **Không xem đó là bảo hiểm vĩnh viễn**: kiểm tra thời hạn cụ thể, storage type và chính sách đã được cấu hình *trước khi xóa*. Chỉ sử dụng phương án khôi phục tương ứng quyền và dữ liệu còn tồn tại.

## 15. Cross-region backup và DR khi một region gặp sự cố

### 15.1. Vì sao backup cùng region chưa đủ?

Backup mặc định RDS thường lưu cùng region với instance nguồn. Nếu cần khả năng phục hồi khi **toàn region** không sẵn sàng, doanh nghiệp phải cân nhắc **Cross-Region Backup** hoặc mô hình DR khác. Cross-region backup không tự động triển khai app, network và database mới khi xảy ra thảm họa.

~~~mermaid
flowchart LR
    subgraph A["Region A: production"]
      APPA["ACK/ECS App"] --> RDSA["RDS MySQL"]
      RDSA --> BA["Full + log backups"]
    end
    BA -->|"Cross-region replication"| BB["Backup storage Region B"]
    BB --> RDSB["Restore new RDS Region B"]
    RDSB --> APPB["Standby app / DR runbook"]
    DNS["DNS / Traffic switch"] -. "Cutover after verification" .-> APPB
~~~

### 15.2. Mô hình khôi phục đa vùng

| Mục tiêu | Đánh đổi |
|---|---|
| Không có region B | Rẻ nhưng không bảo vệ region-level disaster |
| Cross-region backup | Bản backup ở region khác, phải tạo RDS mới và khởi động app khi DR |
| Cross-region data replication/DTS | Có thể RTO thấp hơn nếu DR runtime sẵn, nhưng lỗi DML hợp lệ vẫn lan |
| Active-passive DB DR có kiểm soát | Cần network, data conflict policy, cutover/drill và phí nền |
| Hybrid backup cross-account | Cải thiện isolation khi được dịch vụ hỗ trợ, tăng quản trị IAM/retention |

Tài liệu cross-region RDS MySQL nêu **log backups được đồng bộ gần thời gian thực**, nhưng vẫn có độ trễ do quét/chuyển dữ liệu. Ví dụ một quy trình quét thay đổi binlog **mỗi 2 giây** được mô tả; trong kịch bản mất toàn region, **không bảo đảm khôi phục đến giây cuối cùng**.

### 15.3. Những giới hạn khi restore cross-region

- Cần **bật cross-region backup trước sự cố**.
- **Full backup + log backup** ở vùng đích quyết định có thể chọn By Time hay chỉ By Backup Set.
- Với **cloud disk RDS MySQL**, tài liệu cross-region restore có hạn chế về destination: thường **restore vào instance mới** ở vùng đích.
- Với **Premium Local SSD**, tùy cấu hình có thể có lựa chọn restore database/table vào existing instance.
- Cần kiểm tra phiên bản/region support, encryption/KMS, RDS account, IP whitelist, latency, DNS và cost.

Không bật cross-region backup xong rồi tuyên bố hệ thống đã multi-region HA. Diễn tập **RDS restore → application connectivity → business transactions → traffic switch** để chứng minh RTO/RPO.
## 16. Bảo mật backup và phân tách quyền truy cập

Backup có thể chứa **toàn bộ dữ liệu khách hàng**, bao gồm thông tin cá nhân, địa chỉ, lịch sử giao dịch, trạng thái thanh toán và dữ liệu nội bộ. Sao lưu an toàn không chỉ là bảo vệ database khi chạy mà còn bảo vệ **các bản sao và đường phục hồi**.

### 16.1. Bốn vai trò khác nhau

| Role | Quyền tối thiểu về mặt trách nhiệm | Không nên có |
|---|---|---|
| **Database operator** | Xem instance/backup health, lịch backup, alert | Thay đổi retention hoặc xóa backup không được duyệt |
| **Backup administrator** | Quản chính sách backup, tạo backup và đối soát phí | Sửa nghiệp vụ dữ liệu nếu không cần |
| **Recovery operator** | Khôi phục vào instance sandbox/new clone theo change ticket | Trỏ app production sang clone tự ý |
| **Application service account** | Query những DB/tables cần thiết | Quản RDS backup, xóa instance, xem mọi backup |
| **Security/auditor** | Xem audit events và compliance reports | Tải backup đầy dữ liệu sản xuất ra máy cá nhân |

Dùng **RAM policies** tách quyền xem backup, thay backup retention, tạo restore instance và xóa instance. Với DMS/SQL, cấp quyền theo database/table, yêu cầu kiểm duyệt DDL/DML rủi ro nếu có quy trình kiểm soát.

### 16.2. Least privilege và lớp bảo vệ dữ liệu

1. **RAM:** chỉ người được phép mới được tắt Log Backup, giảm retention, tạo hoặc xóa RDS instance; cân nhắc multi-person approval cho thao tác làm mất recovery window.
2. **Database account:** application không dùng privileged DBA account; phân tách read/write/migration; hạn chế các câu lệnh DROP/TRUNCATE/DELETE không có WHERE.
3. **Network:** backup/restore clone nằm trong **private VPC**, whitelist Security Group, không mở Internet endpoint khi không cần.
4. **Encryption:** bật encryption at rest/TDE/KMS khi engine/edition hỗ trợ, TLS in transit, quản lifecycle của KMS keys.
5. **Download:** nếu tải backup, chỉ đặt trong bucket/storage được phê duyệt, mã hóa, logging, retention và giới hạn access; tuyệt đối không public-read.
6. **Audit:** log việc đổi backup policy, tạo/deleting backup, restore, quản lý key và các lệnh SQL nguy hiểm ở nền tảng tương ứng.
7. **Recovery environment:** clone chứa dữ liệu production thực nên phải áp dụng cùng security classification/retention, không xem đó là dữ liệu demo.
8. **Ransomware/insider threat:** xem xét cross-account/offsite backup được hỗ trợ, separation of duties và bảo vệ quyền xóa, không dựa chỉ vào snapshot cùng account.

### 16.3. Xóa backup và giảm retention là thay đổi phá hủy

Các trường hợp cần change approval:

- **Disable Log Backup/Enhanced PITR**: có thể làm mất toàn bộ log backup sets chỉ sau 1–3 phút.
- **Giảm data backup retention**: full backup cũ bị xóa sau khi quá hạn, làm mất recovery history.
- **Xóa manual backup sets**: giảm điểm có thể khôi phục; automated backups thường không xóa tay được như manual.
- **Release RDS instance**: backup retention sau release phụ thuộc storage type/purchase date/policy; không mặc định mọi backup được giữ.
- **Xóa/thu hồi KMS key** dùng mã hóa backup: có thể làm dữ liệu không giải mã được; cần chiến lược key lifecycle riêng.

Đội vận hành nên kiểm tra **hai người duyệt**, xem **backup dependency** và diễn tập restore trước khi giảm retention nhằm tối ưu phí.

### 16.4. Dữ liệu backup và tuân thủ

Nếu chính sách quy định xóa PII sau một thời gian, các bản backup immutable/retained cũng có thể chứa PII cho đến khi hết hạn. Phải có **data retention matrix** giữa production, RDS backup, archived backups, DBS, cross-region copies, downloaded files và clone phục hồi. Không xóa vội bản backup cần cho DR mà chưa thống nhất với pháp lý/security.

## 17. Chi phí backup, binlog và restore trên Alibaba Cloud

### 17.1. Các hạng mục phát sinh

| Thành phần | Cách phát sinh phí |
|---|---|
| Data backup RDS | Backup storage vượt quota miễn phí |
| Log backup RDS | Dùng chung backup quota với data backup, vượt quota bị tính phí |
| Local binary logs | Chiếm dung lượng instance storage, không phải backup storage fee riêng |
| Manual/advanced/high-frequency backup | Có thể tăng backup usage hoặc có phí tính năng theo sản phẩm |
| Archived backups >730 ngày | Storage class và đơn giá riêng, không dùng quota regular backup như thường |
| Cross-region backups | Phí backup storage/replication/traffic theo gói/region |
| Download backup | Có thể có network egress và phí conversion/task theo storage type |
| Data Disaster Recovery/DBS | Phí backup schedule, storage, data transfer, v.v. theo gói |
| Restore clone RDS | **Instance mới tính phí compute/storage từ khi tạo** |
| HA/DR app | Standby ACK/ECS, ALB, NAT, network, monitors, audit |

**Bật Log Backup có thể không có phí kích hoạt riêng**, nhưng **storage của log backup** được tính vào tổng backup usage. Số thay đổi DML rất lớn có thể làm backup log to lên nhanh ngay cả khi dữ liệu chính chỉ tăng ít.

### 17.2. Quota backup miễn phí

Theo tài liệu backup usage/billing RDS MySQL 2026, quota miễn phí phụ thuộc loại disk và storage compression:

| Storage type | Compression tắt | Compression bật (nếu hỗ trợ) |
|---|---:|---:|
| Cloud disk / Premium ESSD | **200%** dung lượng storage mua | Có thể **400%** |
| Premium Local SSD | **50%** dung lượng storage mua | Có thể **100%** |

Ví dụ **không bật compression**:

- RDS cloud disk mua **500 GB**, free backup quota theo tỉ lệ **1.000 GB**.
- Data backups sử dụng **900 GB**, log backups **450 GB**; tổng **1.350 GB**.
- Phần vượt quota = max(0, 1.350 − 1.000) = **350 GB**.
- Đơn giá chính xác **thay đổi theo region, storage type, thời gian và billing policy**, nên tính phí dựa trên Backup Usage/giá hiện hành.

Không coi quota 200%/50% là dung lượng disk *tự cấp miễn phí cho database*: đó là **ngưỡng backup storage được miễn phí**, khác storage mà RDS primary đang dùng. Nếu có archived backups, chúng có cách tính riêng, không đơn giản cộng vào regular free quota.

### 17.3. Công thức so sánh

\[
U_{\mathrm{backup}}=U_{\mathrm{data}}+U_{\mathrm{log}}
\]

\[
U_{\mathrm{billable}}=\max(0,U_{\mathrm{backup}}-Q_{\mathrm{free}})
\]

\[
C_{\mathrm{backup}}=\int U_{\mathrm{billable}}(t)\cdot P_{\mathrm{GB/hour}}(t)\,dt
\]

Đây là **mô hình chi phí**, dùng đơn vị GB/thời gian nhất quán với bảng giá. Hóa đơn thực có thể tính dung lượng theo thời điểm và loại storage; không lấy số backup file hiển thị nhân giá một lần để coi là bill cả tháng.

### 17.4. Giảm chi phí mà không phá RPO

1. Xem **data backup size** và **log backup size** riêng trong RDS Console, đừng vội tắt PITR.
2. Kiểm tra DML tạo log lớn: bulk UPDATE/DELETE, sửa cột BLOB, import lặp, retry storm; tối ưu nghiệp vụ trước.
3. Xem full backup frequency và retention có tương ứng RPO/RTO/compliance không.
4. Chỉ giảm retention sau khi có **approval, archive policy và restore drill**.
5. Xem backup compression/advanced policy nếu instance có hỗ trợ; so lợi ích với phí/CPU/retention.
6. Dọn **clone RDS thử nghiệm**, backup download files và DBS schedules không còn cần, theo ownership.
7. Theo dõi **cross-region backup, archived backup và backup retained after deletion**, vì các mục này có thể còn tính phí khi source instance đã xóa.
8. Không mở rộng disk chỉ để tăng free backup quota nếu tổng chi phí disk mới cao hơn phí backup thừa.
9. Ghi cost-center/project tags cho RDS instances/DBS jobs phù hợp.

**Cảnh báo:** tắt Log Backup để tiết kiệm chi phí có thể xóa luôn khả năng PITR trong một thời gian ngắn. Đây là quyết định về **rủi ro mất dữ liệu**, không chỉ là tối ưu hóa storage.

## 18. Quan sát backup và diễn tập để xác minh khả năng phục hồi

Một hệ thống chỉ theo dõi CPU/connection count mà không theo dõi backup chain là thiếu tiêu chí vận hành dữ liệu quan trọng.

### 18.1. Bộ chỉ số cần theo dõi

| Metric/điều kiện | Vì sao quan trọng | Nguồn gợi ý |
|---|---|---|
| Last successful data backup | Không có snapshot nền thì PITR không dùng được | RDS Backup and Restoration |
| Data backup frequency/retention | Có đáp ứng policy/compliance? | Backup Strategy |
| Log Backup ON/OFF | Tắt là rủi ro lớn | Backup Strategy + audit |
| Available PITR range start/end | Khả năng restore thực, không chỉ retention | RDS UI/API thời gian phục hồi |
| Log backup upload delay/gaps | Có thể làm xấu RPO | RDS log backup/monitoring theo tính năng |
| Local binlog storage usage | Tránh full disk/instance locking | RDS Monitoring |
| Backup usage vs free quota | Phí phát sinh | Basic Information / Billing |
| Backup job failed/delayed | Recovery chain bị đe dọa | Backup events, CloudMonitor |
| Cross-region backup lag/health | RPO disaster region | Cross-region backup console/metrics |
| Last restore drill result | Chứng minh backup restore được | DR runbook/acceptance reports |
| Recover time RTO percentile | Thời gian phục hồi thực qua các diễn tập | Restore exercise report |

Không phải mọi cột ở trên đều có một **CloudMonitor metric** sẵn. Có thể tổng hợp qua RDS Console/API, event notifications, SLS/ActionTrail và job giám sát riêng. Những script tự kiểm tra phải dùng **read-only RAM role**, không tự tạo hoặc xóa backups.

### 18.2. Các cảnh báo hữu ích

- **Log Backup chuyển OFF** ngoài change window: high severity.
- **Không có data backup thành công** trong ngưỡng bảo vệ đã thỏa thuận.
- **PITR available range** bắt đầu muộn hơn mức retention cần bảo đảm.
- **Log backup gaps/lag** vượt RPO hoặc không có log mới dù source có writes.
- **Local binlog storage** tiến sát giới hạn; backup upload failure có thể ngăn local purge.
- **Backup usage** vượt quota tăng nhanh và hóa đơn backup vượt budget.
- **Cross-region backup delay** kéo dài hoặc replication thất bại.
- **Restore drill không đạt** RTO/RPO hoặc checksum nghiệp vụ.

### 18.3. Runbook diễn tập tối thiểu theo quý

1. Chọn một **RDS instance sandbox** hoặc dữ liệu đã được cho phép đưa vào môi trường khôi phục cô lập.
2. Chọn một mốc **gần hiện tại** và một mốc **gần đầu available recovery window**.
3. Khôi phục tới **new RDS instance**, đo thời gian create/restore.
4. Kiểm tra schema, row counts, checksums hoặc business invariants, rights và private network.
5. Chạy **ứng dụng staging** với restored DB, smoke test transaction read-only/isolated.
6. Đo RTO gồm phát hiện → phê duyệt → restore → kiểm chứng → traffic switch giả lập.
7. Đo RPO quan sát: transaction cuối được phục hồi so với điểm sự cố giả định.
8. Ghi thao tác không tự động, lỗi và người chịu trách nhiệm; lập kế hoạch cải thiện.
9. **Dọn clone** và phụ phí sau khi giữ đủ evidence.

Diễn tập cần tránh làm hỏng production: không dùng DNS/connection string live, không gửi email/charge payment thật và không cho worker staging đẩy event vào MQ production.

## 19. Runbook khẩn cấp cho sự cố dữ liệu

~~~mermaid
flowchart TD
    AL["Alert: dữ liệu xóa/sai"] --> SCOPE["Khoanh vùng: DB/table/transaction/time"]
    SCOPE --> HOLD["Giảm writes gây hại, lưu audit\nkhông tắt log backup"]
    HOLD --> RANGE{"Full backup + log backup\nđủ range?"}
    RANGE -->|Có| REST["Restore vào RDS instance mới\ntrước lỗi"]
    RANGE -->|Không| ALT["Kiểm tra cross-region,\nDBS, archive, recycle bin"]
    REST --> V["Validate schema + rows + business"]
    V --> PLAN{"Chỉ vài rows/tables\nhay cả DB?"}
    PLAN -->|Một phần| MERGE["Selective recovery + reconciliation"]
    PLAN -->|Toàn DB| SWITCH["Cutover có kiểm soát\nvà rollback plan"]
    MERGE --> VERIFY["Smoke test, integrity, audit"]
    SWITCH --> VERIFY
    VERIFY --> CLOSE["Postmortem, đo RPO/RTO,\nchi phí và chỉnh chính sách"]
~~~

### 19.1. Từ phút đầu đến quyết định khôi phục

1. **Nhận diện** nguồn sự cố, ứng dụng/instance bị ảnh hưởng, thời điểm bắt đầu và dữ liệu quan trọng.
2. **Cô lập** chức năng/credential gây hại; tạm dừng batch job sai, không tùy tiện xóa database source.
3. **Giữ bằng chứng**: audit, logs, trace IDs, schema và rows hiện tại nếu an toàn.
4. **Kiểm tra backup policy**: Log Backup ON, last full backup, available recovery window, cross-region/DBS.
5. **Chọn target time** trước commit lỗi với quy đổi timezone rõ ràng.
6. **Chốt phương án**: clone full PITR, table-level restore, selective merge hoặc region DR.
7. **Tạo clone** với budget/permissions đã duyệt; không ghi đè source.
8. **Validate** theo business invariants; phối hợp app owner và DBA.
9. **Cutover/merge** theo change approval; bảo đảm thông báo các services liên quan.
10. **Theo dõi sau khôi phục**, đối soát các side effects ngoài DB và tổng kết sự cố.

### 19.2. Phân công vai trò

| Vai trò | Quyết định/thao tác |
|---|---|
| Incident commander | Mức độ sự cố, ngắt writes, phê duyệt ưu tiên phục hồi |
| DBA/Data owner | Xác minh target/backup chain, integrity và phương án merge |
| Platform/Cloud operator | Tạo clone, cấu hình VPC/RAM, thu hồi clone |
| Application owner | Graceful stop, config DB endpoint, smoke test/idempotency |
| Security team | Audit, credential compromise, data privacy và KMS |
| Finance/Compliance | Chi phí restore, retention và bằng chứng tuân thủ |
| Communication owner | Thông tin tình trạng tới stakeholders |

**Không một cá nhân vừa tự ý chọn target, tự tạo clone, tự thay production endpoint và tự xác nhận thành công cho hệ thống quan trọng** mà không có approvals phù hợp.

## 20. Ma trận lỗi backup và PITR thường gặp

| Triệu chứng | Giả thuyết | Cách kiểm tra/khắc phục |
|---|---|---|
| Không thấy Restore By Time | Log Backup OFF, chưa có full backup, instance không hỗ trợ | Backup policy, recovery range, engine/edition |
| Mốc mong muốn nằm ngoài range | Backup/log hết retention, chain không đủ | UI/API range, cross-region/DBS backups |
| Restore lỗi dù có full backup | Không đủ log, backend error, quota, permissions | Backup status, restore events, ticket hỗ trợ |
| PITR range ngắn hơn 7 ngày kỳ vọng | Standard retention/backup dependencies | Kiểm tra Enhanced PITR eligibility |
| Vừa tắt log backup rồi bật lại | Log sets cũ bị xóa, thiếu lịch sử | Không hứa phục hồi đoạn đã mất; báo incident |
| Clone Running nhưng không kết nối | VPC/vSwitch, whitelist, endpoint hoặc account | RDS network, SG, credentials, DNS |
| Clone restore xong nhưng thiếu rows hợp lệ | Target trước thời điểm rows commit | Selective reconciliation từ các nguồn được kiểm chứng |
| Khôi phục nhầm bảng/tên schema | Sai source/destination/mapping | Verify row count, checksum, mapping trước merge |
| Có file binlog nhưng replay thất bại | Không có full nền, thiếu log, sai format/position/GTID | Dùng RDS PITR hoặc chuyên gia trên clone |
| Local binlog chiếm đầy disk | Write spike, backup lag, local policy | RDS monitoring, log backup health, capacity |
| Backup storage fee tăng | DML-heavy, tăng retention/versions, archive | Data/log usage, quota, pricing |
| Xóa instance xong vẫn bị tính phí | Retained backups sau release, snapshots/DBS | Policy và hóa đơn Deleted Instance Backups |
| Cross-region restore không tới giây cuối | Log replication near-real-time có lag | Xem available cross-region time/range |
| Restore quá chậm | Full backup lớn, replay log nhiều, instance mới nhỏ | Benchmark, backup cadence/compute sizing |
| Application lỗi sau cutover | Sai DB secrets, network, schema, connection pool | Smoke tests, logs, RDS parameter differences |
| Rollback app không phục hồi DB | DB schema/data đã thay đổi | Data migration/rollback/reconciliation riêng |
## 21. Bài thực hành: khôi phục đơn hàng xóa nhầm tới thời điểm trước sự cố

**Mục tiêu:** chứng minh rằng **data backup + binlog/log backup** có thể tái tạo trạng thái dữ liệu ở một thời điểm trước thao tác lỗi. Bài thực hành được thiết kế **chỉ cho RDS MySQL sandbox có budget/authorization rõ ràng**. Nếu không có instance test, thực hiện **lab trên giấy** và mô phỏng timeline; không mua instance mới hoặc chạy DELETE trên production.

### 21.1. Chuẩn bị và điều kiện an toàn

| Thành phần | Yêu cầu |
|---|---|
| Tài khoản | Sandbox được cấp quyền, không chứa khách hàng thật |
| Database | ApsaraDB RDS for MySQL, có schema demo riêng **pitr_lab** |
| Backup | Data backup thành công và **Log Backup ON** |
| Recovery window | Mốc thử nằm trong available recovery range |
| Network | VPC/SG, database client được phê duyệt |
| Identity | User MySQL chỉ có quyền schema lab; RAM restore operator riêng |
| Budget | Cho phép tạo một **RDS clone pay-as-you-go** và xóa sau test |
| Audit | Ghi restore target, IDs, cost, người duyệt và thời gian |
| Cleanup | Chỉ xóa resources thuộc lab sau khi đã xác minh |

**Không giả định một RDS instance mới tạo có PITR ngay lập tức**. Có thể cần đợi backup nền đầu tiên hoàn tất và log backup được hệ thống chuẩn bị; trong một số chế độ PITR enhanced cần thêm thời gian để feature/range khả dụng. Kiểm tra Console trước khi test.

### Phần A — Xác minh chính sách backup

1. Vào **RDS → Instance → Backup and Restoration → Backup Strategy**.
2. Ghi Full Backup Start Time, Cycle, Retention.
3. Xác nhận **Log Backup ON**, kiểm tra log retention và PITR switch nếu có.
4. Xem danh sách backup sets và trạng thái backup gần nhất.
5. Xem **Time Range of Specific Points in Time for Restoration** hoặc available recovery range.
6. Ghi tổng data/log backup usage và free quota; không điều chỉnh retention khi chưa được duyệt.

**Nếu chưa có data backup hợp lệ, dừng phần khôi phục** và chỉ làm thiết kế trên giấy hoặc lên lịch lab sau khi đủ dữ liệu. Không tự ý tắt/bật log backup của shared instance.

### Phần B — Tạo dữ liệu demo

Chạy trên **schema lab**, đã xác minh đúng endpoint/account/instance:

~~~sql
-- Chỉ chạy trên RDS SANDBOX đã được cấp quyền.
CREATE DATABASE IF NOT EXISTS pitr_lab;
USE pitr_lab;

CREATE TABLE IF NOT EXISTS orders (
    order_id VARCHAR(32) PRIMARY KEY,
    total_amount DECIMAL(12, 2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP(6) NOT NULL DEFAULT CURRENT_TIMESTAMP(6)
) ENGINE=InnoDB;

-- Sử dụng mã ID lab hoàn toàn giả, không có PII.
INSERT INTO orders (order_id, total_amount, status)
VALUES
    ('LAB-001', 100000.00, 'PAID'),
    ('LAB-002', 250000.00, 'PAID'),
    ('LAB-003', 75000.00, 'CREATED');

SELECT order_id, total_amount, status FROM orders ORDER BY order_id;
SELECT UTC_TIMESTAMP(6) AS before_accident_utc;
~~~

**Nếu bảng đã có dữ liệu từ lần chạy trước**, đừng ghi đè một cách mù quáng. Chọn một schema/instance mới được phép hoặc dọn bằng change procedure của lab sau khi đối soát.

Mong đợi có **3 rows** với IDs LAB-001, LAB-002, LAB-003. Ghi mốc UTC và trạng thái backup/recovery window. Đảm bảo log backup đã bắt đầu bao phủ thời gian test.

### Phần C — Mô phỏng xóa nhầm có giới hạn

**Chỉ trong lab riêng** và sau khi đã đảm bảo có full backup + log chain. Chờ vài giây sau mốc before_accident_utc để dễ phân biệt các giao dịch theo giây:

~~~sql
-- KHÔNG chạy trên production.
USE pitr_lab;

START TRANSACTION;
DELETE FROM orders WHERE order_id = 'LAB-002';
COMMIT;

SELECT UTC_TIMESTAMP(6) AS after_accident_utc;
SELECT order_id, total_amount, status FROM orders ORDER BY order_id;
~~~

Sau commit, bảng demo còn **2 rows**, thiếu **LAB-002**. Không dùng **DELETE không có WHERE** để mô phỏng sự cố; không dùng schema khác và không thay đổi trạng thái backup.

### Phần D — Chọn thời điểm và thực hiện PITR

1. Tìm **trước thời điểm DELETE commit** từ lab logs và câu lệnh SQL đã ghi.
2. Chọn restoration time **nằm sau INSERT thành công nhưng trước DELETE commit**, với khoảng cách đủ để không tranh chấp cùng giây.
3. Kiểm tra mốc được phép trong **available recovery time range**.
4. Vào RDS Console → **Restore Database / Restore Instance → By Time**.
5. Tạo **RDS instance mới** trong sandbox/VPC, dùng thông số/pay-as-you-go được duyệt.
6. Đợi restore hoàn tất; ghi create timestamp, restore duration, clone ID và endpoint.
7. Kiểm tra clone bằng tài khoản read-only/lab user, không đưa SQL cập nhật vào restored clone trước khi so dữ liệu.

**Nếu Console không cho chọn mốc trước DELETE** do retention/full backup chưa đủ, **không thay thế bằng mốc bất kỳ rồi tuyên bố PITR đạt**. Dừng và ghi nguyên nhân; đó là kết quả lab quan trọng.

### Phần E — Đối chiếu dữ liệu và giải thích khả năng cứu

Trên **clone đã khôi phục**:

~~~sql
-- Chỉ đọc trên restored RDS instance.
USE pitr_lab;

SELECT COUNT(*) AS restored_count FROM orders;

SELECT order_id, total_amount, status
FROM orders
ORDER BY order_id;

SELECT COUNT(*) AS recovered_target
FROM orders
WHERE order_id = 'LAB-002';
~~~

Kỳ vọng **3 rows** và **recovered_target = 1** nếu target đã chọn đúng. Trên **source lab** vẫn có 2 rows (nếu không có thao tác khác), chứng minh phục hồi full instance đã tạo một bản **riêng** thay vì sửa nguồn.

Báo cáo bắt buộc ghi:

- RDS instance nguồn/clone IDs đã che thông tin nhạy cảm.
- UTC before/after accident, target PITR, available recovery range.
- Last full backup và Log Backup ON.
- Kết quả source 2 rows, clone 3 rows, LAB-002 được phục hồi.
- Restore wall-clock duration, tài nguyên/chi phí phát sinh.
- Phương án merge row LAB-002 nếu đây là tình huống giả định production; **không thực hiện merge vào môi trường khác trong bài lab**.

### Phần F — Kịch bản kiểm thử âm tính trên giấy

| Trường hợp | Điều mong đợi |
|---|---|
| Chọn mốc trước full backup đầu tiên | Console không có recovery point hợp lệ |
| Log Backup đã bị tắt trước sự cố | Không thể replay các thay đổi không được sao lưu |
| Chọn mốc sau DELETE commit | Bản phục hồi vẫn thiếu row LAB-002 |
| Chọn thời gian local nhầm UTC | Có thể phục hồi sai thời điểm hàng giờ |
| Không đủ quyền tạo RDS clone | Restore không thể bắt đầu |
| Source VPC/SG không cho client lab kết nối clone | Clone Running nhưng test SQL không chạy được |
| Data backup thành công nhưng chuỗi log bị thiếu | Không bảo đảm chính xác PITR target |
| Có 1.000 giao dịch hợp lệ sau target | Clone không tự chứa các transaction này |
| Xóa clone nhưng giữ archived backups | Một số loại storage vẫn có thể tiếp tục tính phí |

Không chủ động **disable log backup** hoặc **delete backup files** để tạo ca âm tính; những bài test đó có thể phá cơ chế PITR. Chỉ mô phỏng và giải thích tác động.

### Phần G — Cleanup và đối soát

1. Đánh dấu bài lab hoàn thành sau khi báo cáo và evidence đã được review.
2. Không cho test application tiếp tục trỏ vào clone.
3. Kiểm tra clone không còn bị consumer/worker dùng.
4. **Release RDS clone pay-as-you-go** chỉ khi có quyền và đã đối soát data retention policy.
5. Đánh giá **backup retention after release**, DB snapshots, log backup retention, downloaded files và OSS backup riêng nếu có.
6. Giữ lại schema/source demo hoặc dọn schema **chỉ trên lab** theo chính sách; không xóa shared DB/table.
7. Kiểm tra RDS, networking, backup storage và các cloud service charges sau khi bill có dữ liệu.
8. Cập nhật runbook với thời gian restore, lỗi gặp phải và next exercise.

**Tiêu chí đạt:** dữ liệu LAB-002 được nhìn thấy trên instance phục hồi tại đúng thời điểm đích, source không bị ghi đè, có bằng chứng dữ liệu/billing và giải thích được vì sao Full Backup + Log Backup cần cùng tồn tại.

## 22. Tình huống thực tế và phương án ứng phó

### 22.1. UPDATE nhầm giá hàng loạt

**Bối cảnh:** một job cập nhật sai giá của 120.000 sản phẩm trong vòng 10 phút. Nếu rollback cả DB về trước job, các đơn hàng phát sinh hợp lệ trong khoảng đó có thể mất.

**Phương án:** dùng full PITR vào clone trước lỗi; trích bảng sản phẩm/price history; đối chiếu thay đổi hợp lệ sau mốc; tạo batch update có điều kiện theo product ID và version; giữ audit. Nếu nghiệp vụ có **effective price timeline** và dữ liệu ngoài DB, cần đối soát giá đã dùng để tính đơn hàng thực tế.

### 22.2. DROP TABLE orders ngay trước giờ cao điểm

**Bối cảnh:** bảng orders bị DROP, nhiều API đọc/ghi lỗi, RDS instance vẫn healthy.

**Phương án:** khoanh thời điểm commit, tạm dừng writes nguy hiểm, restore clone hoặc table-level restore nếu được hỗ trợ, kiểm tra FKs/triggers, khôi phục có kiểm soát. Đối soát orders và order_items, payment status, idempotency/outbox events; không chỉ kiểm tra COUNT(*) mà tuyên bố đã hồi phục.

### 22.3. Mất primary RDS nhưng standby còn hoạt động

**Bối cảnh:** RDS High Availability chuyển primary sang secondary vì hỏng máy. Không có lệnh xóa dữ liệu logic.

**Phương án:** ưu tiên cơ chế **HA failover** và ứng dụng reconnect/pool retry, không vội PITR về mốc cũ. Kiểm tra trạng thái data consistency, replica lag và app availability. Backup vẫn cần cho thảm họa hoặc lỗi logic riêng.

### 22.4. Sai lệch hóa đơn do ứng dụng nhưng không mất bảng

**Bối cảnh:** một lần release tạo amount sai cho 20 đơn hàng trong 10 phút, còn những đơn khác vẫn đúng.

**Phương án:** khôi phục clone để so sánh state trước lỗi, nhưng không giả định PITR tự xác định dữ liệu nào đúng; dùng audit/reconciliation với order/payment events và business approvals. Khôi phục selective rows/fields và có bút toán điều chỉnh theo hệ thống kế toán nếu cần.

### 22.5. Region production không thể phục hồi

**Bối cảnh:** toàn region có sự cố, RDS source và backup cùng region không truy cập được.

**Phương án:** kiểm tra cross-region backup RDS/DBS đã cấu hình **trước** sự cố; chọn latest available recovery target ở destination, tạo RDS ở region DR, chạy app standby, thay secrets/endpoint/routing có kiểm soát; tính RPO theo cross-region backup lag và xác minh các dịch vụ liên quan (OSS, MQ, DNS, KMS) cùng có kế hoạch DR.

## 23. Câu hỏi tự đánh giá

1. Vì sao RDS primary/secondary replica không thay thế PITR khi một DBA chạy nhầm DELETE?
2. Phân biệt **data backup**, **local binlog** và **log backup storage**.
3. Tại sao chỉ có một file binlog không đủ để phục hồi toàn bộ MySQL?
4. Trong RDS MySQL, binlog cục bộ có bật mặc định không? Có thể tắt tùy ý như self-managed MySQL không?
5. Local binlog retention **3 giờ** có nghĩa chỉ phục hồi PITR được 3 giờ không?
6. Log backup retention mặc định bao nhiêu ngày? Giới hạn thông thường là gì?
7. Vì sao tắt Log Backup là thay đổi có rủi ro mất dữ liệu lịch sử?
8. PITR trên Console chọn mốc theo độ phân giải nào, và có nhược điểm gì khi nhiều transactions commit cùng giây?
9. Sự khác nhau giữa **retention 7 ngày**, **RPO 5 phút** và **RTO 60 phút**?
10. Vì sao Standard Log Backup có thể có available recovery window ngắn hơn thời gian retention cấu hình?
11. Enhanced PITR giữ thêm dữ liệu gì để bảo vệ khoảng thời gian hồi phục?
12. Vì sao phải đọc **available recovery range** thay vì chọn thời điểm tùy ý?
13. Khi nào nên restore full instance sang **instance mới** thay vì restore một bảng vào source?
14. Individual database/table restore có sẵn cho mọi RDS storage type/edition không?
15. Vì sao không nối binlog files thủ công rồi replay vào production?
16. Ví dụ 17:15 ở Việt Nam tương ứng giờ UTC nào?
17. Vì sao khôi phục đến trước một giao dịch lỗi có thể bỏ lỡ các giao dịch hợp lệ sau đó?
18. Data Disaster Recovery/DBS khác backup RDS built-in ở phạm vi nào?
19. DTS stream replication có phải lịch sử backup bất biến không? Vì sao?
20. Cross-region backup có bảo đảm RPO=0 ở giây cuối cùng khi cả region bị mất không?
21. Khi dùng cloud disk RDS mua 500 GB, quota backup thường là bao nhiêu khi compression tắt?
22. Backup log tăng nhanh do loại thay đổi dữ liệu nào?
23. Vì sao clone khôi phục cần có RAM/VPC/security policy tương đương production?
24. Xóa một RDS instance có đồng nghĩa backup files sau release tự mất và không còn phí không?
25. Những metric/alert nào chứng minh backup thực sự có thể được khôi phục?
26. Tại sao bài lab phải chờ full backup hoàn tất và log backup cover khoảng test?
27. Khi việc restore clone hoàn tất, ứng dụng có tự động kết nối sang DB mới không?
28. Nếu clone có 3 rows nhưng source chỉ có 2, bước tiếp theo trong thực tế là gì?
29. Khi giảm backup retention để tiết kiệm, cần những approvals và kiểm chứng nào?
30. Restore drill nên đo những thành phần thời gian nào để tính RTO thực?

**Gợi ý:** (1) lỗi logic được replicate; (2) snapshot nền/local replication log/backup log lịch sử; (3) cần trạng thái nền và chain; (4) luôn bật, RDS quản lý; (5) không, PITR dùng log backup storage; (6) thường 7 ngày, 7–730 ngày theo policy/edition; (7) log backups có thể bị xóa sau 1–3 phút; (8) theo giây, không đủ tách tất cả transactions cùng giây; (9) thời gian lưu, mất dữ liệu tối đa và downtime tối đa là ba khái niệm khác nhau; (10) full backup dependencies; (11) full nền trước window và logs liên tục; (12) chỉ những mốc có chain hợp lệ; (13) tránh ghi đè source và cần đối soát dữ liệu; (14) không; (15) sai transaction ordering, duplicate, corruption; (16) 10:15 UTC; (17) clone là state tại target, không có writes sau target; (18) lịch backup chọn lọc/cross-account/khả năng riêng; (19) delete nhầm cũng có thể sync; (20) không, có replication lag; (21) 1.000 GB; (22) bulk DML, BLOB updates; (23) clone có dữ liệu nhạy cảm; (24) phụ thuộc retention và có phí; (25) chain/range/restore drill; (26) chưa có chain thì không PITR; (27) không; (28) selective merge sau kiểm tra nghiệp vụ; (29) change approval, backup dependency, restore test; (30) detection, triage, restore, validate, cutover, smoke test.
## 24. Tài liệu chính thức Alibaba Cloud và hướng nghiên cứu tiếp

Các tài liệu sau được đối chiếu khi soạn bài, tập trung vào **ApsaraDB RDS for MySQL**. Phần lớn trang đã được cập nhật trong năm **2026**; thuật ngữ trong Console có thể khác giữa **Basic Backup** và **Advanced Backup** policies, region/engine/storage type. Các liên kết mô tả **chức năng của sản phẩm**, không thay cho việc kiểm tra trực tiếp năng lực của instance đang dùng.

### 24.1. Backup và PITR

- [RDS MySQL backup guide](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/backup-guide) — data backup, log backup, local binlog, quota và backup usage.
- [Automatic and manual full data backups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/full-backup) — chu kỳ, retention, backup policy và lịch tạo backup.
- [RDS MySQL log backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-log-backup-feature) — bật/tắt log backup, retention 7–730 ngày và cảnh báo xóa bản log khi tắt.
- [Enhanced point-in-time recovery policy](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/any-point-in-time-recovery-protection) — bảo vệ recovery window qua full backup dependencies.
- [Phased rollout of enhanced PITR](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/rds-mysql-recovery-ability-gradually-upgrade-at-any-point-in-time-from-january-11-2024) — region/instance eligibility và lịch rollout.
- [Local binlog retention policies](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/view-and-delete-the-binary-log-files-of-an-apsaradb-rds-for-mysql-instance) — binlog cục bộ, xóa file và storage limitations.
- [Generation and purging of MySQL binlogs](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/generation-and-clearing-rules-of-mysql-binlogs) — phân biệt binlog cục bộ và log backup.

### 24.2. Restoration

- [Restore full data of an RDS MySQL instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-full-data-of-an-apsaradb-rds-for-mysql-instance) — tạo instance mới từ backup set/point in time.
- [Restore individual databases and tables](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-individual-databases-and-tables-of-an-apsaradb-rds-for-mysql-instance) — giới hạn local SSD/cloud disk, free/paid fast restore và destination.
- [Data restoration methods overview](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restoration-1/) — chọn restore theo lỗi xóa/mất instance, DB/table và self-managed.
- [Data restoration FAQ](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/faq-about-data-restoration) — full backup + log chain, hậu tố backup khi khôi phục bảng.
- [Restore MySQL binlog to self-managed instance](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-from-a-specific-point-in-time-to-a-self-managed-database) — cách replay binlog **sau khi** đã khôi phục full backup vào MySQL tự quản.

### 24.3. Cross-region, backup lifecycle và phí

- [RDS MySQL cross-region backup](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/use-the-cross-region-backup-feature-of-an-apsaradb-rds-for-mysql-instance) — tạo bản backup ở vùng khác.
- [Restore across regions](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/restore-the-data-of-an-apsaradb-rds-for-mysql-instance-across-regions) — RPO cross-region, cloud disk/local SSD restore limitations.
- [Backup pricing and billable items](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/billable-items-billing-methods-and-pricing) — phí storage vượt quota, backup retention và restore clone.
- [Reduce or delete backup files](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/delete-the-backup-files-or-reduce-the-size-of-backup-files-of-an-apsaradb-rds-for-mysql-instance) — tắt log backup có nguy cơ xóa lịch sử.
- [Backup retention after releasing instances](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-backup-retention-policies-for-released-instances) — giữ backup sau khi xóa RDS, phí và giới hạn storage type.
- [Download RDS backups](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/download-the-backup-files-of-an-apsaradb-rds-for-mysql-instance-download-the-backup-files-of-an-apsaradb-rds-for-mysql-instance) — backup download/conversion/network cost.
- [Default RDS backup vs Data Disaster Recovery](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/differences-between-default-rds-backups-and-data-disaster-recovery) — khi nào nên dùng DBS bổ sung.

### 24.4. Quy tắc vận hành cần nhớ

1. **Backup nền + chuỗi log liên tục = điều kiện kỹ thuật cốt lõi cho PITR.**
2. **Local binlog retention khác log backup retention**; không trộn hai khái niệm khi tính recovery window.
3. **RPO, RTO và retention** phải được định nghĩa, theo dõi, diễn tập và báo cáo riêng.
4. **Restore instance mới trước**, xác minh data và sự tương thích ứng dụng, sau đó mới xem xét cutover/selective merge.
5. **Không tắt Log Backup hoặc giảm retention** khi chưa đánh giá tác động và phê duyệt thay đổi.
6. **Cross-region backup không tự bảo đảm zero data loss**; lag/restore/cutover đều cần chứng minh.
7. **Chi phí clone và backup storage sau instance release** phải được quản lý cùng các chi phí RDS thông thường.
8. **Thành công của một lần backup không thay thế thành công của một lần restore test.**

**Kết luận:** trên Alibaba Cloud, kế hoạch bảo vệ cơ sở dữ liệu quan hệ không dừng lại ở việc bật lịch backup trong RDS. Đối với **RDS MySQL**, một chiến lược có thể kiểm chứng phải kết hợp **full data backup, log backup/PITR với recovery window hợp lệ, lựa chọn target time trước lỗi, clone restore, kiểm chứng nghiệp vụ, quyền RAM/VPC, ngân sách và diễn tập RPO/RTO**. Khi nguồn dữ liệu bị xóa/cập nhật sai, việc **phục hồi an toàn vào môi trường cô lập và đối soát các giao dịch hợp lệ** quan trọng hơn thao tác quay ngược nhanh một database production.
