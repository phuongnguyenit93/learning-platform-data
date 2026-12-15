# Phân biệt sao lưu, sao chép dữ liệu và tính sẵn sàng cao

Một hệ thống quản lý khóa học đang hoạt động cần bảo vệ dữ liệu đăng ký, điểm số và lịch sử thanh toán. Nếu máy chủ cơ sở dữ liệu hỏng ổ đĩa, nếu một người vô tình xóa bảng, hoặc nếu trung tâm dữ liệu mất kết nối, hệ thống cần những cách ứng phó khác nhau. **Sao lưu (backup), sao chép dữ liệu (replication) và tính sẵn sàng cao (high availability — HA) có liên quan nhưng giải quyết những vấn đề khác nhau.**

Backup tạo điểm phục hồi để khôi phục dữ liệu sau mất mát hoặc hỏng hóc. Replication duy trì một bản sao nhận các thay đổi từ hệ thống chính để phục vụ đọc, dự phòng hoặc khôi phục khi node chính gặp sự cố. HA kết hợp nhiều thành phần và quy trình phát hiện lỗi, chuyển dịch vụ sang node khác để giảm thời gian gián đoạn. Một replica không thay thế backup; một file backup cũng không tự tạo ra hệ thống HA.

Bài học thuộc chương **Vận hành cơ bản** của module **DATABASE_FUNDAMENTALS**. Nội dung dùng PostgreSQL làm ví dụ chính và so sánh một số cơ chế trong MySQL, SQL Server, Oracle Database và SQLite. Mục tiêu là giúp bạn chọn đúng cơ chế theo yêu cầu khôi phục, thời gian gián đoạn và mức độ mất dữ liệu có thể chấp nhận.

Sau bài học, bạn có thể:

- Phân biệt backup, replication, disaster recovery và high availability.
- Giải thích RPO và RTO bằng tình huống vận hành.
- So sánh backup logic, backup vật lý, full, incremental, snapshot và point-in-time recovery.
- Mô tả replication đồng bộ và bất đồng bộ, độ trễ và các giới hạn nhất quán.
- Giải thích failover, failback, quorum và fencing.
- Hiểu vì sao lỗi logic hoặc lệnh xóa có thể lan sang replica.
- Thiết kế chiến lược lưu giữ, mã hóa và bảo vệ bản backup.
- Kiểm tra tính toàn vẹn và diễn tập khôi phục định kỳ.
- Theo dõi replication lag, trạng thái backup và khả năng phục hồi.
- Lập quy trình xử lý sự cố phù hợp với mục tiêu dịch vụ.

## 1. Ba khái niệm, ba mục tiêu

### 1.1. Sao lưu (backup)

Backup là bản dữ liệu được lưu tại một thời điểm hoặc theo một chuỗi thời điểm, để có thể khôi phục khi dữ liệu chính bị mất, hỏng hoặc thay đổi ngoài ý muốn.

Backup hữu ích khi:

- Ổ đĩa hoặc máy chủ chứa database bị hỏng.
- Người dùng chạy nhầm DELETE, UPDATE hoặc DROP.
- Một bản phát hành ứng dụng ghi dữ liệu sai hàng loạt.
- Dữ liệu bị mã hóa hoặc phá hoại bởi mã độc.
- Cần khôi phục database về thời điểm trước sự cố.
- Cần dựng lại môi trường kiểm thử hoặc phục hồi sau thảm họa.

Một backup chỉ có giá trị vận hành khi có thể đọc, xác minh và restore được trong thời gian phù hợp.

### 1.2. Sao chép dữ liệu (replication)

Replication duy trì một hoặc nhiều bản sao của dữ liệu bằng cách truyền các thay đổi từ nguồn sang đích. Trong mô hình primary/standby, primary nhận ghi và standby áp dụng WAL hoặc log thay đổi.

Replication có thể phục vụ:

- Dự phòng khi primary hỏng.
- Đọc báo cáo trên read replica.
- Chuyển workload sang vùng địa lý khác.
- Phân phối dữ liệu tới hệ thống phân tích hoặc tích hợp.
- Giảm thời gian cần thiết để có một node sẵn sàng thay thế.

Replica thường theo sát dữ liệu hiện tại. Vì vậy, thao tác xóa nhầm hoặc dữ liệu sai có thể được truyền sang replica.

### 1.3. Tính sẵn sàng cao (high availability)

HA là kiến trúc và quy trình giúp dịch vụ tiếp tục hoạt động hoặc nhanh chóng hoạt động lại khi một thành phần gặp lỗi.

Một hệ thống HA có thể gồm:

- Nhiều database node.
- Replication.
- Cơ chế phát hiện node lỗi.
- Bộ điều phối hoặc quản lý cluster.
- Quorum hoặc cơ chế tránh hai primary cùng ghi.
- Proxy, DNS hoặc endpoint chuyển hướng kết nối.
- Quy trình failover và failback.
- Giám sát, cảnh báo và runbook vận hành.

HA không chỉ là có một replica. Nếu không có cách phát hiện lỗi, quyết định node nào được promote và chuyển kết nối ứng dụng, replica có thể tồn tại nhưng dịch vụ vẫn ngừng lâu.

### So sánh nhanh

| Tiêu chí | Backup | Replication | HA |
| --- | --- | --- | --- |
| Mục tiêu chính | Khôi phục dữ liệu về điểm đã lưu. | Duy trì bản sao thay đổi. | Giảm thời gian dịch vụ ngừng hoạt động. |
| Dữ liệu thường thấy | Bản chụp hoặc chuỗi backup theo thời điểm. | Gần dữ liệu hiện tại, có thể trễ. | Phụ thuộc kiến trúc và replication. |
| Chống xóa nhầm | Có thể, nếu giữ bản trước khi xóa. | Thường không; xóa có thể được sao chép. | Không tự giải quyết. |
| Chống hỏng node | Có, sau khi restore. | Có thể chuyển sang replica. | Có quy trình failover để chuyển dịch vụ. |
| Khôi phục lịch sử | Có thể qua nhiều bản backup/WAL. | Thường không giữ lịch sử dài theo nhu cầu backup. | Không phải mục tiêu chính. |
| Thành phần cần thiết | Backup storage, catalog và quy trình restore. | Nguồn, đích và kênh truyền thay đổi. | Nhiều node, điều phối, fencing và endpoint. |

## 2. Một ví dụ xuyên suốt

Giả sử hệ thống có database **training_db** với các bảng học viên, khóa học và đăng ký.

Một kiến trúc đơn giản:

- **db-primary**: nhận các thao tác đọc/ghi chính.
- **db-standby**: nhận WAL từ primary và có thể được promote khi primary hỏng.
- **backup-store**: lưu backup định kỳ và WAL archive ở một miền lỗi độc lập.
- **course-api**: kết nối qua endpoint hoặc proxy được quản lý.
- **monitoring**: theo dõi trạng thái database, replica, backup và ứng dụng.

Có ba sự cố khác nhau:

1. **Primary mất ổ đĩa:** standby có thể giúp khôi phục dịch vụ nhanh; backup là phương án dựng lại hoặc phục hồi sâu hơn.
2. **Nhân viên xóa nhầm toàn bộ đăng ký:** replica có thể nhận lệnh xóa; cần phục hồi từ backup/PITR hoặc khôi phục dữ liệu chọn lọc.
3. **Cả vùng cloud mất kết nối:** replica và backup ở cùng vùng có thể đều không truy cập được; cần bản sao ở vùng độc lập và kế hoạch disaster recovery.

Không có một công nghệ duy nhất xử lý tối ưu cả ba tình huống.

## 3. RPO và RTO: hai mục tiêu phục hồi

Khi thiết kế backup và HA, cần định lượng mức mất dữ liệu và thời gian gián đoạn có thể chấp nhận.

### RPO — Recovery Point Objective

**RPO** là mức mất dữ liệu tối đa có thể chấp nhận, tính theo khoảng thời gian từ thời điểm sự cố tới điểm dữ liệu gần nhất có thể khôi phục.

Ví dụ:

- RPO 0: mục tiêu không mất giao dịch đã xác nhận trong phạm vi cam kết.
- RPO 5 phút: có thể chấp nhận mất tối đa khoảng 5 phút dữ liệu.
- RPO 24 giờ: có thể chấp nhận khôi phục về bản backup gần nhất trong vòng một ngày.

RPO càng thấp thường cần replication đồng bộ, log được chuyển liên tục hoặc backup/WAL archive với tần suất và độ tin cậy cao hơn. Không thể kết luận RPO chỉ từ lịch chạy backup; cần xem bản backup cuối cùng có hợp lệ và log liên tục tới đâu.

### RTO — Recovery Time Objective

**RTO** là thời gian mục tiêu để khôi phục dịch vụ về mức hoạt động được chấp nhận sau sự cố.

Ví dụ:

- RTO 1 phút: cần chuyển dịch vụ nhanh, thường cần HA/failover tự động hoặc gần tự động.
- RTO 1 giờ: có thể có thời gian dựng node, promote replica hoặc restore một phần.
- RTO 1 ngày: có thể khôi phục từ backup lớn với quy trình thủ công.

RTO không chỉ là thời gian chạy lệnh restore. Nó còn gồm phát hiện sự cố, quyết định phương án, cấp hạ tầng, khôi phục dữ liệu, kiểm tra tính đúng đắn, chuyển endpoint và xác nhận ứng dụng hoạt động.

### Bảng ví dụ

| Nghiệp vụ | RPO minh họa | RTO minh họa | Cách tiếp cận có thể phù hợp |
| --- | --- | --- | --- |
| API đăng ký khóa học | 1–5 phút | 5–15 phút | Replication, backup liên tục và failover có kiểm soát. |
| Báo cáo nội bộ | 1 giờ | 4 giờ | Replica đọc và backup định kỳ. |
| Kho lưu trữ lịch sử | 24 giờ | 1–2 ngày | Backup định kỳ, lưu trữ dài hạn và quy trình restore. |

Các giá trị trong bảng chỉ là ví dụ để lập yêu cầu, không phải chuẩn chung. Chủ hệ thống cần xác định RPO/RTO dựa trên tác động nghiệp vụ và chi phí.

## 4. Chọn chiến lược theo RPO/RTO

Có thể dùng ma trận khái quát:

| | RTO ngắn | RTO dài hơn |
| --- | --- | --- |
| **RPO rất thấp** | HA với replication đồng bộ hoặc cơ chế xác nhận ghi phù hợp; vẫn cần backup. | Replication/DR có log liên tục, quy trình restore đã diễn tập. |
| **RPO lớn hơn** | Replica bất đồng bộ có thể giúp failover nhanh, chấp nhận độ trễ/mất một phần thay đổi chưa nhận. | Backup định kỳ và phục hồi theo điểm lưu phù hợp. |

Lựa chọn thực tế còn phụ thuộc network latency, vùng địa lý, DBMS, workload và mức độ mất dữ liệu được phép.

**RPO 0 không thể được hứa chỉ bằng cách bật một tùy chọn replication.** Phải xác định rõ giao dịch nào được coi là đã xác nhận, trạng thái WAL nào đã được lưu bền vững ở node nào, và hành vi khi mất liên lạc giữa các node.

## 5. Các loại backup phổ biến

### 5.1. Backup logic (logical backup)

Logical backup lưu cấu trúc và nội dung dưới dạng lệnh SQL hoặc định dạng logic do công cụ DBMS tạo ra.

Ví dụ PostgreSQL:

- **pg_dump** sao lưu một database.
- **pg_dumpall** có thể xuất nhiều database và đối tượng toàn cluster như role.
- **pg_restore** phục hồi archive do pg_dump tạo với định dạng phù hợp.

Ưu điểm:

- Có thể phục hồi chọn lọc bảng hoặc schema.
- Có thể di chuyển dữ liệu giữa một số phiên bản hoặc môi trường tương thích.
- Dễ kiểm tra nội dung logic hơn backup vật lý.
- Hữu ích cho export/import và tạo môi trường kiểm thử.

Đánh đổi:

- Restore database lớn có thể lâu.
- Cần tạo lại cấu trúc và dữ liệu qua nhiều câu lệnh.
- Không phải lúc nào cũng bảo toàn mọi chi tiết ở cấp file vật lý.
- Không tự thay thế WAL archive để khôi phục tới một thời điểm tùy ý.

### 5.2. Backup vật lý (physical backup)

Physical backup lưu các file dữ liệu, cấu trúc trang và thành phần lưu trữ cần thiết để dựng lại cluster hoặc database theo cơ chế của DBMS.

Với PostgreSQL, **pg_basebackup** tạo bản backup vật lý của cluster. Backup vật lý thường gắn với cùng họ phiên bản và các yêu cầu tương thích của server.

Ưu điểm:

- Phục hồi database lớn thường nhanh hơn việc dựng lại toàn bộ bằng SQL.
- Có thể kết hợp WAL archive để point-in-time recovery.
- Phù hợp dựng standby hoặc phục hồi toàn cluster.

Đánh đổi:

- Ít linh hoạt hơn khi chỉ muốn lấy một bảng.
- Cần quản lý phiên bản, cấu hình, tablespace và WAL.
- Cần lưu trữ dung lượng lớn.
- Quy trình restore đòi hỏi hiểu layout và trạng thái cluster.

### 5.3. Full, incremental và differential backup

Đây là cách phân loại theo lượng dữ liệu được lưu:

- **Full backup:** lưu một bản đầy đủ theo định nghĩa của công cụ.
- **Incremental backup:** lưu phần thay đổi kể từ một backup trước đó, thường là backup gần nhất hoặc mốc incremental.
- **Differential backup:** lưu phần thay đổi kể từ full backup nền.

Ví dụ khái niệm:

| Thời điểm | Loại | Nội dung |
| --- | --- | --- |
| Chủ nhật | Full | Toàn bộ phạm vi backup. |
| Thứ hai | Incremental | Thay đổi kể từ backup trước. |
| Thứ ba | Incremental | Thay đổi kể từ backup thứ hai. |
| Thứ ba | Differential | Nếu dùng differential, lưu thay đổi kể từ full Chủ nhật. |

Incremental có thể tiết kiệm dung lượng và thời gian tạo backup, nhưng restore có thể cần chuỗi backup đầy đủ và đúng thứ tự. Cơ chế cụ thể tùy công cụ; không phải mọi DBMS đều dùng thuật ngữ và mô hình giống nhau.

### 5.4. Snapshot ở cấp storage

Snapshot là điểm chụp của volume hoặc storage system. Snapshot có thể rất nhanh và tiết kiệm dung lượng nhờ copy-on-write hoặc cơ chế tương tự.

Tuy nhiên, snapshot của một volume đang ghi không mặc nhiên là backup database nhất quán. Cần cơ chế phối hợp với DBMS, filesystem hoặc storage provider để bảo đảm:

- Các file liên quan được chụp nhất quán.
- WAL/log cần thiết được giữ.
- Snapshot không bỏ sót volume hoặc tablespace khác.
- Có quy trình restore và kiểm tra sau phục hồi.

Snapshot tiện lợi nhưng vẫn cần bảo vệ khỏi việc bị xóa cùng hệ thống chính, retention riêng và kiểm thử restore.

## 6. Backup nóng, backup lạnh và tính nhất quán

### Backup lạnh (cold backup)

Database được dừng hoặc đưa về trạng thái không ghi trong khi sao chép file dữ liệu. Cách này có thể đơn giản về tính nhất quán, nhưng gây gián đoạn dịch vụ.

### Backup nóng (hot/online backup)

Backup được thực hiện khi database vẫn phục vụ truy vấn và ghi. DBMS cần cơ chế đảm bảo bản backup nhất quán, ví dụ snapshot giao dịch hoặc kết hợp data files với transaction log/WAL.

Không nên tự ý copy thư mục data đang hoạt động bằng công cụ file thông thường rồi coi đó là physical backup hợp lệ. File có thể thay đổi trong lúc copy, tạo tập file không nhất quán.

Với backup online, phải dùng công cụ được DBMS hỗ trợ hoặc cơ chế snapshot đã được tài liệu hóa và phối hợp đúng với log.

## 7. Point-in-time recovery (PITR)

**PITR** cho phép khôi phục database tới một thời điểm cụ thể, thay vì chỉ quay về thời điểm backup gần nhất.

Cách hoạt động khái quát:

1. Có một physical base backup hợp lệ.
2. Thu thập và lưu liên tục các WAL segment sau mốc backup.
3. Khi cần phục hồi, restore base backup vào một vị trí mới.
4. Phát lại WAL liên tục tới thời điểm hoặc transaction mục tiêu.
5. Dừng recovery tại điểm mong muốn và mở database theo quy trình của DBMS.

PITR rất hữu ích khi lệnh xóa nhầm xảy ra lúc 10:20. Nếu có base backup và WAL đầy đủ, có thể phục hồi một bản database riêng tới ngay trước thao tác đó, rồi trích xuất dữ liệu cần thiết.

### PITR không giống replica

Replica thường tiếp tục áp dụng thay đổi mới nhất. PITR dùng backup và log lịch sử để chọn một điểm phục hồi. Nếu xóa nhầm đã được replicate, replica hiện tại cũng có thể đã xóa hàng; PITR vẫn có thể khôi phục bản trước sự cố nếu chuỗi backup/log còn đầy đủ.

## 8. PostgreSQL: tạo logical backup bằng pg_dump

Ví dụ tạo backup định dạng custom:

```bash
pg_dump \
  --format=custom \
  --file=training_db_2026-12-15.dump \
  --host=db-primary.example.internal \
  --port=5432 \
  --username=backup_user \
  training_db
```

Định dạng custom có thể được xử lý bằng **pg_restore**, hỗ trợ chọn lọc đối tượng và một số tùy chọn phục hồi song song.

Khôi phục vào database đích đã được tạo:

```bash
createdb \
  --host=db-restore.example.internal \
  --username=restore_admin \
  training_restore

pg_restore \
  --host=db-restore.example.internal \
  --username=restore_admin \
  --dbname=training_restore \
  --verbose \
  training_db_2026-12-15.dump
```

Tên host, database và tài khoản chỉ là ví dụ. Không ghi mật khẩu trực tiếp vào command line hoặc script dùng chung; dùng .pgpass với quyền file phù hợp, secret manager hoặc phương thức xác thực được quản trị.

### Backup role và đối tượng toàn cluster

**pg_dump** sao lưu một database, không tự sao lưu tất cả role và tablespace ở cấp cluster. Có thể xuất global objects bằng:

```bash
pg_dumpall \
  --globals-only \
  --host=db-primary.example.internal \
  --username=backup_user \
  > globals.sql
```

Bảo vệ file globals.sql như một phần backup nhạy cảm: nó chứa cấu hình role và có thể có thông tin cần bảo mật tùy tùy chọn/công cụ. Kiểm tra quyền và nội dung trước khi lưu trữ hoặc chia sẻ.

### Kiểm tra backup logic

- Kiểm tra mã thoát của lệnh và log.
- Xác nhận file có kích thước hợp lý.
- Với archive custom, dùng pg_restore --list để đọc catalog.
- Thực hiện restore vào database thử nghiệm.
- Kiểm tra số bảng, dữ liệu mẫu, sequence, function, quyền và encoding.
- Ghi nhận thời gian tạo và phiên bản công cụ.

Một file có tồn tại không chứng minh nội dung đầy đủ hoặc restore thành công.

## 9. PostgreSQL: backup vật lý bằng pg_basebackup

pg_basebackup tạo bản sao vật lý của một PostgreSQL cluster thông qua giao thức replication.

Ví dụ:

```bash
pg_basebackup \
  --host=db-primary.example.internal \
  --port=5432 \
  --username=replication_backup \
  --pgdata=/backup/postgres/base_2026-12-15 \
  --format=plain \
  --wal-method=stream \
  --progress
```

Điều kiện thực tế gồm:

- Role backup có quyền replication cần thiết.
- pg_hba.conf cho phép kết nối replication từ nguồn được kiểm soát.
- Server có cấu hình WAL và replication phù hợp.
- Đường dẫn đích có đủ dung lượng và quyền truy cập.
- Phiên bản công cụ tương thích với server.
- Backup được lưu ra miền lỗi độc lập với primary.

Có thể dùng --write-recovery-conf (-R) khi mục tiêu là tạo standby; tùy chọn này tạo cấu hình kết nối và tín hiệu standby cần thiết. Không dùng tùy chọn đó một cách máy móc cho mọi backup dùng để restore độc lập.

### Backup vật lý không phải bản sao file tùy ý

Không tự copy riêng một số file trong thư mục data, bỏ qua WAL hoặc tablespace. Dùng pg_basebackup hoặc công cụ backup vật lý đã được kiểm chứng và tuân theo quy trình restore của PostgreSQL.

## 10. PostgreSQL: WAL archive và PITR

WAL (Write-Ahead Log) ghi nhận thay đổi cần thiết để phục hồi và replication. Với PITR, cần lưu WAL liên tục từ sau base backup tới điểm muốn khôi phục.

Cấu hình minh họa trong postgresql.conf:

```ini
archive_mode = on
archive_command = 'test -f /backup/wal/%f || cp %p /backup/wal/%f'
```

Đây là ví dụ đơn giản cho môi trường thử nghiệm, không phải cấu hình production hoàn chỉnh. Trong production, archive command phải chuyển file tới storage bền vững, xác minh thành công, xử lý retry và cảnh báo khi archive bị kẹt. Chỉ trả mã thành công khi WAL đã được lưu an toàn. Không xóa WAL cần thiết trước khi chính sách retention và backup xác nhận có thể loại bỏ.

Để phục hồi PITR, quy trình khái quát gồm:

1. Dừng instance phục hồi và chuẩn bị thư mục data đích trống.
2. Restore base backup.
3. Cấu hình restore_command để lấy WAL từ archive.
4. Tạo recovery.signal theo quy trình PostgreSQL của phiên bản sử dụng.
5. Đặt mục tiêu recovery, ví dụ thời điểm trước thao tác xóa nhầm.
6. Khởi động PostgreSQL và theo dõi log recovery.
7. Xác nhận database dừng đúng điểm, dữ liệu đúng và không có WAL bị thiếu.
8. Chỉ sau khi xác minh mới quyết định promote hoặc chuyển ứng dụng sang instance phục hồi.

Ví dụ cấu hình mục tiêu phục hồi trong môi trường thử nghiệm:

```ini
restore_command = 'cp /backup/wal/%f %p'
recovery_target_time = '2026-12-15 10:19:59+07'
recovery_target_action = 'pause'
```

Thời điểm chỉ là ví dụ. Cần chọn mốc trước giao dịch gây lỗi, bảo đảm archive có đủ WAL và xác minh log cho biết recovery đã dừng đúng mục tiêu.

Tham số recovery và cú pháp có thể khác theo phiên bản. Luôn dùng tài liệu chính thức của đúng phiên bản PostgreSQL và thử quy trình trên môi trường khôi phục riêng.

## 11. Replication vật lý và logical replication

### Physical replication

Physical replication truyền các thay đổi ở mức WAL/block để standby tái tạo trạng thái vật lý tương ứng với primary.

Đặc điểm:

- Thường dùng để tạo standby gần như bản sao của cluster.
- Có thể hỗ trợ failover.
- Replica thường ở chế độ chỉ đọc khi đang standby hot.
- Thường yêu cầu tương thích phiên bản và cấu hình cluster phù hợp.
- Không phải công cụ lọc tùy ý từng hàng hoặc từng bảng theo cách logical replication làm.

### Logical replication

Logical replication truyền các thay đổi ở mức logic của bảng/đối tượng được chọn, ví dụ INSERT, UPDATE và DELETE trên các bảng được publish.

Đặc điểm:

- Có thể chọn bảng và dữ liệu cần đồng bộ.
- Hữu ích cho tích hợp, nâng cấp hoặc phân phối dữ liệu.
- Có thể cho phép schema ở phía subscriber khác trong giới hạn tương thích.
- Không tự đồng bộ mọi đối tượng như role, function, DDL hoặc sequence theo cùng cách physical replication.
- Cần quản lý schema và thứ tự thay đổi ở publisher/subscriber.

Logical replication không mặc nhiên là standby HA thay thế hoàn toàn. Cần đánh giá khả năng ghi, đồng bộ schema, lag, xung đột và cách chuyển ứng dụng.

## 12. Replication đồng bộ và bất đồng bộ

### Asynchronous replication

Primary xác nhận commit mà không chờ standby xác nhận đã nhận hoặc lưu WAL theo mức đồng bộ yêu cầu.

Ưu điểm:

- Độ trễ ghi thường thấp hơn.
- Có thể đặt standby ở xa hơn.
- Không buộc giao dịch phải chờ mạng standby.

Đánh đổi:

- Khi primary hỏng đột ngột, một phần giao dịch đã xác nhận có thể chưa tới standby.
- Replica lag có thể tăng khi mạng hoặc standby chậm.
- RPO khi failover có thể lớn hơn 0.

### Synchronous replication

Primary chờ một hoặc nhiều standby xác nhận trạng thái WAL theo cấu hình trước khi coi commit hoàn tất.

Ưu điểm:

- Có thể giảm hoặc loại bỏ mất giao dịch đã xác nhận trong phạm vi cấu hình và giả định lỗi.
- Phù hợp khi RPO cần rất thấp.

Đánh đổi:

- Độ trễ ghi phụ thuộc network round trip và khả năng standby.
- Standby hoặc mạng chậm có thể làm giao dịch chờ.
- Nếu không còn standby đáp ứng điều kiện, ghi có thể bị trì hoãn hoặc ngừng tùy cấu hình.

Trong PostgreSQL, synchronous_commit có các mức như remote_write, on và remote_apply; chúng khác nhau ở điểm standby xác nhận đã ghi, đã flush WAL hoặc đã replay thay đổi. Cần đọc đúng semantics phiên bản và cấu hình synchronous_standby_names.

**Synchronous replication không thay thế backup.** Nó có thể sao chép cả thao tác sai hoặc xóa nhầm sau khi commit.

## 13. Replication lag và tính nhất quán khi đọc

Replica bất đồng bộ có thể chậm hơn primary. Độ trễ có thể đến từ:

- Network bandwidth hoặc latency.
- WAL được tạo nhanh hơn tốc độ truyền.
- Standby thiếu I/O hoặc CPU.
- Truy vấn đọc dài trên standby.
- Replay bị trì hoãn bởi cấu hình hoặc xung đột.
- Một replica ở xa địa lý.

Nếu ứng dụng ghi một đăng ký trên primary rồi lập tức đọc từ replica, nó có thể chưa nhìn thấy đăng ký vừa tạo.

Các chiến lược:

- Đọc lại dữ liệu vừa ghi từ primary.
- Dùng read-after-write routing trong một khoảng thời gian.
- Theo dõi replay position/LSN nếu ứng dụng cần bảo đảm cụ thể.
- Chấp nhận eventual consistency cho báo cáo không cần tức thời.
- Không giả định replica luôn đồng bộ tuyệt đối.

### Theo dõi PostgreSQL replication

Trên primary:

```sql
SELECT
    application_name,
    state,
    sync_state,
    sent_lsn,
    write_lsn,
    flush_lsn,
    replay_lsn,
    write_lag,
    flush_lag,
    replay_lag
FROM pg_stat_replication;
```

Trên standby có thể xem trạng thái WAL receiver:

```sql
SELECT
    status,
    receive_start_lsn,
    written_lsn,
    flushed_lsn,
    latest_end_lsn,
    latest_end_time
FROM pg_stat_wal_receiver;
```

Các cột và khả năng quan sát phụ thuộc phiên bản PostgreSQL. Lag theo thời gian có thể không phản ánh chính xác mọi trường hợp khi hệ thống rảnh hoặc timestamp không cập nhật; nên kết hợp LSN, WAL rate và log.

## 14. HA: failover là chuyển vai trò có kiểm soát

**Failover** là quá trình chuyển vai trò phục vụ chính từ node lỗi sang node dự phòng.

Một quy trình failover có thể gồm:

1. Phát hiện primary không còn đáp ứng.
2. Xác định lỗi thực sự, tránh phản ứng với một sự cố mạng tạm thời.
3. Ngăn primary cũ tiếp tục nhận ghi nếu nó có thể quay lại.
4. Chọn standby đủ điều kiện và có dữ liệu mới nhất theo chính sách.
5. Promote standby thành primary.
6. Chuyển endpoint/proxy/DNS hoặc cấu hình ứng dụng.
7. Kiểm tra quyền ghi, dữ liệu và sức khỏe dịch vụ.
8. Xử lý primary cũ trước khi đưa nó trở lại cluster.

Failover có thể tự động hoặc cần người vận hành xác nhận. Tự động hóa giảm thời gian phản ứng nhưng phải có cơ chế chống split-brain.

### Failback

Failback là đưa hệ thống trở lại topology hoặc vùng hoạt động ban đầu sau khi sự cố đã được xử lý.

Không nên đơn giản bật lại node cũ rồi cho nó nhận ghi. Node cũ có thể đã diverge khỏi primary mới. Cần đồng bộ lại hoặc dựng lại node theo quy trình của DBMS/cluster manager.

## 15. Split-brain, quorum và fencing

**Split-brain** xảy ra khi hai node cùng tin rằng mình là primary và cùng nhận ghi độc lập. Kết quả có thể là hai nhánh dữ liệu khác nhau, rất khó hợp nhất.

Các cơ chế phòng tránh:

- **Quorum:** cần đủ số phiếu từ các thành viên cluster hoặc dịch vụ điều phối để quyết định node nào được hoạt động.
- **Fencing:** cô lập hoặc tắt khả năng ghi của node cũ trước khi promote node mới.
- **Lease/consensus:** dùng cơ chế điều phối có thời hạn hoặc đồng thuận để xác định vai trò.
- **Single-writer endpoint:** bảo đảm ứng dụng chỉ gửi ghi tới primary được xác nhận.
- **STONITH hoặc fencing hạ tầng:** trong một số cluster, tắt hoặc cách ly máy cũ qua quản lý nguồn/ảo hóa.

Chỉ kiểm tra “không ping được primary” chưa đủ để kết luận primary đã chết. Có thể chỉ là đường mạng từ một node bị đứt trong khi primary vẫn nhận ghi từ nơi khác.

Một HA design cần xác định rõ ai có quyền quyết định failover, cách fencing, cách xử lý quorum mất và cách ngăn hai primary cùng hoạt động.

## 16. Vì sao replica không phải backup?

Hãy xét các tình huống:

| Sự cố | Replica có thể giúp? | Backup có thể giúp? |
| --- | --- | --- |
| Primary hỏng phần cứng | Có thể promote standby. | Có thể restore, thường chậm hơn. |
| Người dùng xóa nhầm bảng | Replica thường nhận lệnh xóa. | Có thể phục hồi về trước thời điểm xóa. |
| Ứng dụng cập nhật sai hàng loạt | Sai lệch có thể replicate. | Có thể khôi phục bản trước hoặc trích xuất dữ liệu đúng. |
| Mã độc xóa cả primary và replica cùng vùng | Có thể mất cả hai. | Bản backup độc lập/immutable có thể còn. |
| Lỗi storage ở một node | Replica trên storage khác có thể giúp. | Backup ở miền lỗi khác giúp dựng lại. |
| Cần truy vấn dữ liệu lịch sử | Replica hiện tại thường không giữ lịch sử dài. | Backup và WAL retention có thể hỗ trợ. |

**Replication truyền thay đổi; backup giữ các điểm phục hồi.** Hai cơ chế cần bổ sung cho nhau.

## 17. Chiến lược backup 3-2-1 và bản sao bất biến

Một nguyên tắc phổ biến là **3-2-1**:

- Giữ ít nhất 3 bản dữ liệu (bao gồm dữ liệu chính và các bản sao/backup theo cách đếm của chính sách).
- Lưu trên ít nhất 2 loại phương tiện hoặc miền lưu trữ độc lập.
- Có ít nhất 1 bản ở ngoài site hoặc vùng lỗi chính.

Với nguy cơ ransomware hoặc tài khoản quản trị bị chiếm, có thể mở rộng thành **3-2-1-1-0**:

- 3 bản dữ liệu.
- 2 loại phương tiện/miền lưu trữ.
- 1 bản offsite.
- 1 bản offline hoặc immutable (không thể sửa/xóa trong thời hạn bảo vệ).
- 0 lỗi chưa được xác minh trong các lần kiểm tra/restore.

Đây là nguyên tắc lập kế hoạch, không phải công thức bắt buộc cho mọi tổ chức. Điều quan trọng là backup không thể bị xóa cùng lúc với database chính bởi cùng một tài khoản hoặc cùng một sự cố.

### Immutable backup

Immutable backup dùng retention lock, object lock hoặc cơ chế lưu trữ chỉ-ghi-trong-thời-hạn để hạn chế sửa/xóa bản backup.

Cần lưu ý:

- Tài khoản tạo backup và tài khoản xóa backup nên tách biệt.
- Khóa mã hóa phải được quản lý độc lập.
- Retention lock phải phù hợp chính sách lưu trữ và yêu cầu pháp lý.
- Cần thử restore từ chính bản immutable, không chỉ kiểm tra metadata.
- Không lưu duy nhất bản backup ở cùng tài khoản cloud và cùng quyền quản trị với production.

## 18. Mã hóa và bảo vệ backup

Backup có thể chứa toàn bộ dữ liệu nhạy cảm của hệ thống. Khi bị lộ, nó có thể nguy hiểm hơn một API bị lộ vì chứa dữ liệu rộng và lịch sử.

Bảo vệ:

- Mã hóa khi truyền và khi lưu trữ.
- Quản lý khóa mã hóa tách biệt với bản backup.
- Giới hạn quyền đọc, ghi, xóa và restore.
- Audit mọi lần truy cập.
- Không đưa secret vào script hoặc log.
- Kiểm soát bản backup tải về laptop hoặc môi trường kiểm thử.
- Mask/anonymize dữ liệu khi dùng cho test nếu cần.
- Xác định thời hạn lưu giữ và quy trình xóa an toàn.
- Bảo vệ catalog, manifest và metadata backup.
- Thử khôi phục khi sử dụng đúng khóa và quyền production dự kiến.

Nếu mất khóa mã hóa, bản backup có thể không còn sử dụng được. Vì vậy, backup key material và quy trình phục hồi khóa cũng là một phần của kế hoạch DR.

## 19. Retention: lưu backup bao lâu?

Retention policy xác định bản backup nào được giữ và trong bao lâu.

Ví dụ minh họa:

| Loại bản lưu | Chính sách ví dụ | Mục tiêu |
| --- | --- | --- |
| Backup hàng ngày | Giữ 14 ngày | Khôi phục sự cố gần đây. |
| Backup hàng tuần | Giữ 8 tuần | Khôi phục sự cố phát hiện muộn. |
| Backup hàng tháng | Giữ 12 tháng | Lịch sử dài hạn hoặc yêu cầu kiểm toán. |
| WAL archive | Giữ đủ chuỗi cho cửa sổ PITR và backup phụ thuộc | Khôi phục tới thời điểm. |
| Bản immutable | Giữ theo thời hạn bảo vệ riêng | Chống xóa/phá hoại. |

Các khoảng thời gian chỉ là ví dụ. Cần cân bằng:

- Yêu cầu nghiệp vụ và pháp lý.
- RPO/PITR window.
- Dung lượng lưu trữ.
- Chi phí.
- Thời gian phát hiện sự cố.
- Khả năng khôi phục từ từng mốc.
- Chính sách xóa dữ liệu cá nhân.

Không xóa WAL hoặc incremental backup mà một chuỗi backup khác còn phụ thuộc. Retention phải hiểu dependency giữa full, incremental, log archive và catalog.

## 20. Diễn tập restore: bằng chứng backup có thể dùng được

**Backup chưa được restore thử thì chưa được chứng minh là khôi phục được.**

Một quy trình diễn tập nên:

1. Chọn một bản backup ngẫu nhiên hoặc theo lịch.
2. Dùng tài khoản và khóa phù hợp để lấy dữ liệu.
3. Restore vào môi trường cô lập.
4. Áp dụng WAL/log nếu kiểm tra PITR.
5. Kiểm tra cấu trúc, số lượng hàng và dữ liệu mẫu.
6. Chạy truy vấn nghiệp vụ quan trọng.
7. Kiểm tra role, quyền, extension, function và sequence.
8. Đo thời gian restore và thời gian xác minh.
9. Ghi lại RPO/RTO thực tế.
10. Sửa runbook nếu có bước thiếu hoặc lỗi.

Có thể dùng kiểm tra checksum, manifest hoặc công cụ verify của nhà cung cấp, nhưng những kiểm tra đó không thay thế một lần restore thực tế.

### Kiểm tra logic nghiệp vụ

Sau restore, không chỉ chạy SELECT đơn giản. Hãy xác nhận:

- Học viên và đăng ký có quan hệ hợp lệ.
- Tổng số đăng ký và tổng tiền không sai lệch bất thường.
- Unique constraint và foreign key hợp lệ.
- Sequence/identity tiếp tục cấp giá trị đúng.
- View, function và extension cần thiết hoạt động.
- Role runtime có thể kết nối và thao tác đúng phạm vi.
- Ứng dụng khởi động và chạy luồng nghiệp vụ cốt lõi.

## 21. Quy trình phục hồi sau xóa nhầm

Giả sử nhân viên chạy nhầm lệnh xóa đăng ký lúc 10:20.

Một quy trình có thể là:

1. Dừng hoặc giới hạn các writer có thể tiếp tục thay đổi dữ liệu liên quan.
2. Ghi nhận thời điểm sự cố, câu lệnh, người thực hiện và phạm vi bị ảnh hưởng.
3. Không promote replica hiện tại với kỳ vọng dữ liệu trước khi xóa sẽ tự quay lại.
4. Chọn base backup và WAL archive có thể khôi phục tới trước 10:20.
5. Restore sang một instance/database cô lập.
6. Xác minh dữ liệu cần lấy lại.
7. Trích xuất các hàng hoặc bảng bị ảnh hưởng.
8. Đối chiếu khóa, sequence và quan hệ với dữ liệu hiện tại.
9. Nạp lại dữ liệu có kiểm soát hoặc chuyển ứng dụng sang instance phục hồi nếu cần.
10. Kiểm tra nghiệp vụ và ghi nhận nguyên nhân gốc.

Khôi phục cả database về thời điểm trước sự cố có thể làm mất những giao dịch hợp lệ phát sinh sau đó. Nếu chỉ một bảng bị xóa nhầm, thường nên restore vào môi trường riêng rồi trích xuất phần cần thiết, thay vì ghi đè toàn bộ production.

## 22. Quy trình failover khi primary gặp sự cố

Một runbook failover cần có các bước rõ ràng:

1. Xác định phạm vi lỗi: process, host, network, storage hay toàn vùng.
2. Xác nhận primary không còn có thể nhận ghi hoặc thực hiện fencing.
3. Kiểm tra trạng thái và độ mới của các standby.
4. Chọn standby phù hợp theo chính sách dữ liệu và quorum.
5. Promote một node duy nhất.
6. Chuyển endpoint hoặc proxy sang primary mới.
7. Xác minh ứng dụng kết nối, đọc và ghi thành công.
8. Kiểm tra RPO thực tế và giao dịch có thể bị mất.
9. Giữ node cũ ở trạng thái cách ly cho tới khi có kế hoạch đồng bộ lại.
10. Ghi nhận thời gian phát hiện, failover, phục hồi và dữ liệu bị ảnh hưởng.

Nếu có nhiều standby với mức lag khác nhau, chọn node chỉ dựa trên tốc độ promote có thể làm tăng mất dữ liệu. Quyết định cần tuân thủ chính sách RPO và trạng thái WAL.

## 23. Failback và tái đồng bộ node cũ

Sau khi primary mới hoạt động, node cũ không nên tự động quay lại làm primary.

Các bước thường gồm:

- Xác minh node cũ không còn nhận ghi.
- Xác định timeline/nhánh dữ liệu của primary mới.
- Dùng công cụ tái đồng bộ phù hợp hoặc dựng lại standby từ primary mới.
- Kiểm tra WAL cần thiết và khả năng rewind nếu DBMS hỗ trợ.
- Xác nhận node đã theo kịp và có thể tham gia cluster.
- Chỉ chuyển vai trò khi có kế hoạch và điều kiện rõ ràng.

Với PostgreSQL, **pg_rewind** có thể hỗ trợ đồng bộ lại một data directory đã phân nhánh khi các điều kiện tiên quyết được đáp ứng và WAL cần thiết còn có sẵn. Nếu không đáp ứng, cần dựng lại standby từ backup/base backup. Không chạy pg_rewind mà chưa hiểu trạng thái cluster và yêu cầu của phiên bản.

## 24. So sánh cơ chế backup và replication ở các DBMS

| DBMS | Backup/restore thường gặp | Replication/HA thường gặp |
| --- | --- | --- |
| PostgreSQL | pg_dump, pg_basebackup, WAL archive, PITR. | Streaming replication, synchronous standby, logical replication, cluster manager/proxy. |
| MySQL | Logical dump, physical backup của InnoDB, binary log để point-in-time recovery. | Asynchronous/semi-synchronous replication, Group Replication, InnoDB Cluster. |
| SQL Server | Full, differential, transaction log backup; restore theo chuỗi. | Always On Availability Groups, failover clustering và log shipping tùy edition/kiến trúc. |
| Oracle Database | RMAN backup, archived redo log, point-in-time recovery. | Data Guard, RAC và các cơ chế HA/DR liên quan. |
| SQLite | Backup API, VACUUM INTO, hoặc snapshot/copy nhất quán theo hướng dẫn. | Không có mô hình replication/HA server-side tích hợp tương đương DBMS client-server; thường cần giải pháp ở tầng ứng dụng/hạ tầng. |

Tên sản phẩm và khả năng cụ thể phụ thuộc edition, phiên bản, cấu hình và giấy phép. Không áp dụng lệnh backup/restore của PostgreSQL cho DBMS khác.

### MySQL và binary log

MySQL có binary log ghi nhận các thay đổi để replication và point-in-time recovery. Backup vật lý/logical phải được phối hợp với binlog position hoặc GTID theo công cụ và quy trình. Chỉ có file dump mà không giữ log cần thiết sẽ không khôi phục tới mọi thời điểm sau dump.

### SQL Server và transaction log

SQL Server dùng chuỗi full/differential/log backup để khôi phục tới thời điểm, với điều kiện recovery model và log chain phù hợp. Làm mất một phần log backup chain có thể ngăn restore tới mốc mong muốn.

### Oracle và RMAN

RMAN quản lý backup database, archived redo và quá trình restore/recovery. Cần lưu control file/catalog và thông tin cần thiết để tìm backup; chỉ sao chép datafile không thay thế quy trình RMAN được thiết kế đúng.

## 25. Theo dõi backup và replication

Nên có chỉ số và cảnh báo riêng cho backup, replication và HA.

### Backup

- Thời điểm backup thành công gần nhất.
- Thời lượng backup và tốc độ truyền.
- Kích thước bản backup.
- Dung lượng còn lại ở backup storage.
- Trạng thái WAL/binlog/archive.
- Khoảng PITR có thể phục hồi.
- Kết quả kiểm tra/restore gần nhất.
- Thời gian restore thực tế.
- Tuổi của bản immutable/offsite gần nhất.

### Replication

- Standby đang kết nối hay không.
- WAL/transaction log gửi, nhận, flush và replay.
- Replication lag theo LSN/GTID và thời gian.
- Dung lượng WAL/binlog đang chờ.
- Xung đột trên replica đọc.
- Trạng thái đồng bộ và standby được chọn.

### HA

- Node nào đang là primary.
- Số thành viên/quorum.
- Trạng thái fencing.
- Thời gian phát hiện và failover.
- Endpoint ứng dụng đang dùng.
- Số lần chuyển vai trò.
- Sức khỏe proxy, load balancer và DNS.
- Tình trạng tái đồng bộ node sau failover.

Ví dụ query PostgreSQL về các session replication đã trình bày ở phần trước. Với backup, cần tích hợp log của công cụ backup và kết quả restore drill; PostgreSQL không có một view duy nhất chứng minh toàn bộ chuỗi backup bên ngoài đã an toàn.

## 26. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Coi replica là backup | Xóa nhầm hoặc dữ liệu sai lan sang replica. | Duy trì backup độc lập và PITR. |
| Chỉ backup vào cùng máy chủ | Mất máy có thể làm mất cả dữ liệu và backup. | Lưu ngoài host/vùng lỗi, có bản immutable. |
| Chưa từng restore thử | Phát hiện backup hỏng khi đã xảy ra sự cố. | Diễn tập restore định kỳ. |
| Không lưu WAL/binlog cần thiết | Không thể phục hồi tới điểm mong muốn. | Theo dõi tính liên tục và retention log. |
| Chỉ giữ một bản full | Không có lịch sử phục hồi khi phát hiện lỗi muộn. | Lập retention nhiều mốc phù hợp. |
| Replication async nhưng cam kết RPO 0 | Có thể mất giao dịch chưa tới standby. | Chọn cơ chế đồng bộ phù hợp và kiểm thử. |
| Synchronous replication không dự phòng standby | Ghi có thể bị chặn khi node/mạng lỗi. | Thiết kế số standby và chính sách availability. |
| Tự động promote khi chỉ mất mạng | Có thể split-brain. | Quorum, fencing và điều phối rõ ràng. |
| Cho node cũ trở lại ghi ngay | Hai nhánh dữ liệu có thể xung đột. | Cách ly và tái đồng bộ trước khi tham gia. |
| Chỉ đo thời gian restore lệnh | Bỏ qua xác minh và chuyển ứng dụng. | Đo RTO end-to-end. |
| Backup không mã hóa | Lộ dữ liệu nhạy cảm. | Mã hóa, quản lý khóa và quyền truy cập. |
| Retention xóa WAL quá sớm | Chuỗi PITR bị đứt. | Quản lý dependency giữa base backup và WAL. |
| Chỉ giám sát primary | Không biết replica hoặc backup đã tụt hậu. | Dashboard và alert riêng từng lớp. |
| Không có runbook | Xử lý sự cố chậm và thiếu nhất quán. | Diễn tập quy trình theo vai trò. |

## 27. Quy trình thiết kế kế hoạch backup, DR và HA

Hãy bắt đầu từ yêu cầu nghiệp vụ thay vì chọn công cụ trước.

1. **Phân loại dữ liệu:** dữ liệu giao dịch, lịch sử, log, file đính kèm và dữ liệu có yêu cầu lưu giữ riêng.
2. **Xác định mức quan trọng:** dịch vụ nào cần phục hồi nhanh, dữ liệu nào có thể tái tạo.
3. **Đặt RPO/RTO:** xác định thời gian mất dữ liệu và gián đoạn tối đa.
4. **Chọn backup:** logical, physical, full/incremental, snapshot và PITR phù hợp.
5. **Chọn replication:** physical/logical, sync/async, vị trí standby và mức lag chấp nhận.
6. **Thiết kế HA:** phát hiện lỗi, quorum, fencing, promote, endpoint và failback.
7. **Tách miền lỗi:** backup offsite/immutable, credential và khóa độc lập.
8. **Thiết lập retention:** giữ đủ base backup, incremental và log cần cho cửa sổ phục hồi.
9. **Tự động hóa và giám sát:** kiểm tra job, dung lượng, lag và cảnh báo.
10. **Diễn tập restore/failover:** đo RPO/RTO thực tế và sửa runbook.
11. **Rà soát định kỳ:** cập nhật theo tăng trưởng dữ liệu, thay đổi workload và kiến trúc.

### Checklist trước production

- [ ] RPO và RTO được chủ nghiệp vụ xác nhận.
- [ ] Có backup logic hoặc vật lý phù hợp.
- [ ] Có WAL/binlog/transaction log archive nếu cần PITR.
- [ ] Backup nằm ngoài miền lỗi của database chính.
- [ ] Có bản immutable/offline nếu yêu cầu chống phá hoại.
- [ ] Backup và khóa mã hóa được bảo vệ riêng.
- [ ] Retention giữ đủ chuỗi backup và log phụ thuộc.
- [ ] Replication mode phù hợp RPO và độ trễ mạng.
- [ ] Replication lag được giám sát.
- [ ] HA có quorum/fencing và một primary duy nhất.
- [ ] Failover và failback có runbook.
- [ ] Restore đã được diễn tập trên môi trường cô lập.
- [ ] Đã đo thời gian phục hồi end-to-end.
- [ ] Đã xác minh dữ liệu và nghiệp vụ sau restore.
- [ ] Có người chịu trách nhiệm và lịch diễn tập tiếp theo.

## 28. Bài tập tự kiểm tra

### Bài 1 — Backup và replication

Một DBA tạo standby nhận mọi thay đổi từ primary. Điều đó có bảo đảm khôi phục được dữ liệu trước một lệnh DROP TABLE chạy nhầm không?

**Gợi ý:** Không. DROP có thể được replicate. Cần backup hoặc PITR tới thời điểm trước thao tác.

### Bài 2 — RPO

Một hệ thống chỉ có backup mỗi đêm và bản backup gần nhất hoàn tất lúc 01:00. Sự cố xảy ra lúc 18:00. RPO theo dữ liệu backup đơn thuần có thể lên tới bao lâu?

**Gợi ý:** Gần 17 giờ, nếu không có log hoặc cơ chế khác cho phép phục hồi các thay đổi sau 01:00.

### Bài 3 — RTO

Một restore database mất 45 phút, xác minh dữ liệu mất 20 phút và chuyển endpoint mất 10 phút. RTO thực tế cần tính tối thiểu bao nhiêu?

**Gợi ý:** Ít nhất 75 phút, chưa tính phát hiện sự cố, quyết định và các bước bổ sung.

### Bài 4 — Logical và physical backup

Khi cần khôi phục riêng một bảng từ database lớn, loại backup nào thường thuận tiện hơn?

**Gợi ý:** Logical dump thường thuận tiện hơn cho khôi phục chọn lọc. Physical backup chủ yếu phục hồi cluster/đơn vị vật lý, sau đó cần trích xuất dữ liệu nếu chỉ cần một bảng.

### Bài 5 — PITR

Vì sao cần cả base backup và WAL archive để phục hồi tới một thời điểm sau base backup?

**Gợi ý:** Base backup tạo điểm bắt đầu nhất quán; WAL phát lại các thay đổi sau đó tới thời điểm mục tiêu.

### Bài 6 — Replication bất đồng bộ

Primary xác nhận commit nhưng standby chưa nhận WAL. Nếu primary hỏng ngay sau đó, điều gì có thể xảy ra?

**Gợi ý:** Standby được promote có thể thiếu giao dịch vừa xác nhận; đây là khoảng mất dữ liệu tiềm năng của asynchronous replication.

### Bài 7 — Synchronous replication

Bật synchronous replication có thể làm tăng điều gì?

**Gợi ý:** Độ trễ commit do phải chờ standby xác nhận; nếu standby hoặc mạng không đáp ứng, ghi có thể bị trì hoãn tùy cấu hình.

### Bài 8 — Split-brain

Một node không ping được primary và tự promote thành primary mới. Rủi ro nào cần ngăn chặn?

**Gợi ý:** Primary cũ có thể vẫn hoạt động và nhận ghi qua đường mạng khác. Cần quorum và fencing để tránh hai primary cùng ghi.

### Bài 9 — Backup immutable

Vì sao bản backup ở cùng tài khoản cloud và cùng quyền xóa với production có thể chưa đủ bảo vệ?

**Gợi ý:** Kẻ tấn công chiếm tài khoản quản trị có thể xóa cả production và backup. Cần tách quyền/tài khoản, vùng lỗi và retention immutable/offline.

### Bài 10 — Restore drill

Một job backup báo thành công và file có kích thước hợp lý. Đã đủ chứng minh có thể phục hồi chưa?

**Gợi ý:** Chưa. Phải thử restore, kiểm tra cấu trúc, dữ liệu, quyền và luồng nghiệp vụ; đồng thời đo thời gian.

### Bài 11 — Failback

Primary cũ hoạt động lại sau khi standby đã được promote. Có nên chuyển ứng dụng về primary cũ ngay không?

**Gợi ý:** Không. Cần cách ly, tái đồng bộ node cũ theo timeline mới và xác nhận nó đủ điều kiện tham gia cluster.

### Bài 12 — Chọn chiến lược

Một hệ thống cho phép mất tối đa 5 phút dữ liệu và cần hoạt động lại trong 10 phút sau lỗi node. Chỉ chạy backup hằng ngày có đáp ứng mục tiêu không?

**Gợi ý:** Thường không. Cần replication/HA để giảm RTO và cơ chế backup/log archive đủ gần để đạt RPO; phải kiểm thử failover và restore thực tế.

### Bài 13 — Logical replication

Logical replication PostgreSQL có tự động sao chép mọi DDL, role và sequence như physical replication không?

**Gợi ý:** Không. Logical replication tập trung vào thay đổi dữ liệu của các bảng được publish; schema, role, sequence và các đối tượng khác cần quy trình riêng tùy trường hợp.

### Bài 14 — Phục hồi xóa nhầm

Một bảng bị xóa nhầm nhưng các bảng khác vẫn nhận giao dịch hợp lệ. Vì sao restore toàn bộ production về thời điểm trước sự cố có thể gây vấn đề?

**Gợi ý:** Có thể làm mất giao dịch hợp lệ sau thời điểm phục hồi. Thường restore sang môi trường riêng rồi trích xuất bảng hoặc hàng cần khôi phục.

---

**Ghi nhớ:** Backup giữ các điểm phục hồi; replication duy trì bản sao của thay đổi; HA điều phối chuyển dịch vụ khi node lỗi. Replica có thể giúp failover nhanh nhưng cũng có thể nhận lệnh xóa hoặc dữ liệu sai. Backup chỉ đáng tin khi chuỗi log và retention được bảo vệ, có bản ngoài miền lỗi và đã được restore thử. Hãy đặt RPO/RTO theo yêu cầu nghiệp vụ, thiết kế quorum/fencing để tránh split-brain, rồi diễn tập cả restore lẫn failover để đo thời gian và mức mất dữ liệu thực tế.
