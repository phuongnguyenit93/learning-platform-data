# Sao lưu logic và sao lưu vật lý: phạm vi và mục đích

Một cửa hàng trực tuyến có cơ sở dữ liệu chứa khách hàng, đơn hàng, thanh toán, sản phẩm và lịch sử tồn kho. Một nhân viên vô tình xóa nhầm bảng giá; vài ngày sau, máy chủ lưu trữ bị hỏng. Hai sự cố này đều cần phục hồi dữ liệu, nhưng cách khôi phục có thể rất khác nhau.

Nếu chỉ cần đưa lại một bảng hoặc một nhóm bản ghi, bản xuất logic thường thuận tiện. Nếu phải dựng lại toàn bộ database sau khi mất máy chủ, bản sao lưu vật lý thường phù hợp hơn. Nếu cần khôi phục hệ thống về đúng trạng thái ngay trước thời điểm xóa nhầm, có thể cần bản sao lưu nền kết hợp với log giao dịch để phục hồi theo thời điểm.

**Sao lưu logic (logical backup)** lưu cấu trúc và dữ liệu dưới dạng đối tượng hoặc câu lệnh có thể được DBMS diễn giải lại. **Sao lưu vật lý (physical backup)** lưu các thành phần lưu trữ của database theo định dạng mà engine có thể dùng để tái tạo trạng thái dữ liệu. Hai cách có phạm vi, tốc độ, tính di động và khả năng phục hồi khác nhau.

Bài học thuộc chương **Vận hành cơ bản** của mô-đun **DATABASE_FUNDAMENTALS**. Nội dung giúp người học hiểu hệ quản trị cơ sở dữ liệu, cấu trúc bảng, giao dịch và các nguyên tắc vận hành kho dữ liệu. Sau bài này, người học có thể:

1. Giải thích sự khác nhau giữa backup logic và backup vật lý.
2. Chọn loại backup theo mục tiêu: khôi phục đối tượng, di chuyển dữ liệu, phục hồi toàn hệ thống hoặc phục hồi theo thời điểm.
3. Nhận diện các thành phần cần có trong một chiến lược backup như schema, data, roles, configuration và transaction logs.
4. Hiểu vai trò của consistency, RPO, RTO, retention và kiểm thử restore.
5. Thực hiện hoặc đọc các ví dụ backup/restore cơ bản trên PostgreSQL, MySQL/InnoDB, SQL Server và SQLite.

Ví dụ lệnh trong bài nhằm minh họa quy trình. Cần điều chỉnh database, đường dẫn, quyền, phiên bản và chính sách lưu trữ cho môi trường thực tế; không chạy lệnh restore ghi đè trên production khi chưa có kế hoạch được phê duyệt.

## 1. Backup logic và backup vật lý là gì?

### 1.1. Sao lưu logic (logical backup)

Logical backup trích xuất nội dung database thành biểu diễn ở mức logic, chẳng hạn:

- Lệnh tạo schema, table, view, index, constraint, function và các đối tượng được công cụ hỗ trợ.
- Dữ liệu hàng được biểu diễn thành câu lệnh `INSERT`, `COPY` hoặc định dạng xuất riêng.
- Metadata cần để công cụ restore dựng lại đối tượng.

Khi phục hồi, DBMS đọc bản xuất và thực hiện lại các thao tác tạo đối tượng/nạp dữ liệu. Bản backup thường có thể dùng để chọn database, schema, table hoặc nhóm đối tượng cần khôi phục, tùy công cụ.

Ví dụ:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE
);

INSERT INTO customers (customer_id, email)
VALUES (101, 'user-101@example.test');
```

Đây là dạng biểu diễn logic dễ đọc. Backup logic thực tế có thể dùng định dạng nén/nhị phân riêng thay vì chỉ là file SQL văn bản.

### 1.2. Sao lưu vật lý (physical backup)

Physical backup lưu các đơn vị lưu trữ mà database engine sử dụng, ví dụ:

- File dữ liệu, page/block hoặc datafile.
- File điều khiển, metadata lưu trữ và cấu trúc cần để nhận diện database.
- Transaction log, write-ahead log (WAL), redo log hoặc log backup cần cho recovery.
- Các tablespace/filegroup và thành phần lưu trữ liên quan.

Khi restore, engine phục hồi các file/khối theo định dạng của chính nó, sau đó áp dụng log cần thiết để đưa database về trạng thái nhất quán.

Physical backup thường gắn chặt với DBMS, engine, phiên bản, cấu trúc cluster và cách bố trí file. Nó thường phù hợp cho phục hồi toàn database/instance hoặc disaster recovery, nhưng không phải định dạng trao đổi dữ liệu phổ quát.

### 1.3. Không đồng nhất physical backup với việc copy file tùy ý

Sao chép thư mục database khi server vẫn đang ghi có thể tạo ra một tập file không nhất quán. Một database có nhiều file được cập nhật ở những thời điểm khác nhau; file system copy không phối hợp với transaction log có thể chụp trạng thái giữa chừng.

Physical backup đúng nghĩa phải dùng cơ chế được DBMS/engine hỗ trợ, hoặc snapshot lưu trữ được phối hợp để bảo đảm tính nhất quán (ví dụ freeze/quiesce, checkpoint, snapshot atomic theo hướng dẫn của engine). **Không phải cứ copy file data là có một bản backup hợp lệ.**

## 2. So sánh phạm vi và mục đích

| Tiêu chí | Logical backup | Physical backup |
| --- | --- | --- |
| Nội dung | Schema, dữ liệu và đối tượng ở mức logic. | File/page/block và log theo định dạng engine. |
| Đơn vị khôi phục | Có thể chọn database, schema, table hoặc đối tượng nếu công cụ hỗ trợ. | Thường khôi phục database, tablespace, filegroup hoặc instance; granular restore tùy engine. |
| Tính di động | Thường thuận tiện hơn để chuyển dữ liệu giữa môi trường/phiên bản tương thích. | Thường phụ thuộc engine, phiên bản, nền tảng và cấu trúc lưu trữ. |
| Tốc độ backup/restore | Có thể chậm với dữ liệu lớn vì phải đọc/diễn giải/nạp từng đối tượng và hàng. | Thường hiệu quả hơn với database lớn vì làm việc ở mức file/page và log. |
| Dung lượng | Có thể nhỏ hơn hoặc lớn hơn tùy dữ liệu, định dạng, nén và đối tượng. | Có thể lớn; có thể dùng compression, incremental/differential tùy công cụ. |
| Phục hồi theo thời điểm | Không tự có chỉ từ một bản export; cần log/change stream và quy trình bổ sung. | Thường kết hợp base backup với WAL/redo/binlog/log backup để PITR. |
| Phục hồi một bảng | Thường thuận tiện hơn. | Có thể phức tạp hoặc cần restore phụ vào môi trường khác rồi trích xuất. |
| Phụ thuộc DBMS | Phụ thuộc cú pháp/định dạng export và khả năng tương thích. | Phụ thuộc rất mạnh vào engine và định dạng file/log. |
| Trường hợp điển hình | Di chuyển dữ liệu, sao lưu bảng/schema, kiểm tra, phục hồi đối tượng. | Disaster recovery, phục hồi database lớn, dựng lại instance và PITR. |

Không có loại nào luôn tốt hơn. Câu hỏi đúng là: **cần phục hồi cái gì, đến thời điểm nào, trong bao lâu và trên nền tảng nào?**

### 2.1. Ví dụ chọn theo sự cố

| Sự cố | Hướng phù hợp thường gặp | Lý do |
| --- | --- | --- |
| Một bảng cấu hình bị xóa nhầm | Logical backup của schema/table hoặc restore bản phụ rồi trích xuất. | Cần một đối tượng nhỏ, không muốn thay toàn bộ database hiện tại. |
| Cần chuyển database sang môi trường mới | Logical export/import hoặc công cụ migration chuyên dụng. | Cần tái tạo đối tượng và dữ liệu trên môi trường đích. |
| Mất toàn bộ volume chứa datafile | Physical backup và log cần thiết. | Cần dựng lại các file/cluster ở mức engine. |
| Database lớn cần phục hồi nhanh | Physical full/base backup, incremental/differential và transaction logs tùy engine. | Restore logic từng hàng thường tốn nhiều thời gian. |
| Xóa nhầm dữ liệu lúc 14:05, phát hiện 14:20 | Base backup trước sự cố + log để PITR tới thời điểm ngay trước thao tác sai; sau đó trích xuất dữ liệu cần. | Một file export đơn lẻ không tái tạo được trạng thái tại 14:04 nếu không có log/change history. |
| Cần chỉ lấy 20 khách hàng để kiểm thử | Logical query/export có lọc và masking. | Có thể giảm phạm vi dữ liệu và xử lý theo mục đích. |

### 2.2. Backup không phải replication hay high availability

Replication tạo thêm bản sao đang được cập nhật để tăng khả năng sẵn sàng hoặc phân tải. Nó không nhất thiết bảo vệ khỏi thao tác sai được replicate ngay lập tức.

Ví dụ, nếu một câu `DELETE` nhầm được commit và replication hoạt động bình thường, bản ghi bị xóa cũng có thể biến mất trên replica. Backup có lịch sử và retention cho phép quay lại trạng thái trước đó; replica đơn thuần có thể không làm được điều đó.

| Cơ chế | Mục tiêu chính | Có thay thế backup không? |
| --- | --- | --- |
| Replication | Có bản sao gần thời gian thực, failover/đọc phân tải. | Không. Lỗi logic có thể lan sang replica. |
| High availability/failover | Giảm thời gian gián đoạn khi node hỏng. | Không. Failover không khôi phục dữ liệu đã bị xóa hợp lệ ở cấp DBMS. |
| Backup | Lưu trạng thái lịch sử để phục hồi sau mất mát/hỏng hóc. | Là cơ chế phục hồi lịch sử, cần được kiểm thử. |
| Archive/log retention | Giữ lịch sử thay đổi phục vụ PITR/audit theo thiết kế. | Không thay base backup; thường phải kết hợp. |

## 3. Chọn chiến lược theo yêu cầu phục hồi

Trước khi chọn công cụ, xác định bốn yêu cầu:

- **Phạm vi (scope):** một hàng, bảng, schema, database, cluster hay toàn bộ instance?
- **Mốc thời gian (recovery point):** cần bản chụp gần nhất hay khôi phục tới một thời điểm cụ thể?
- **Thời gian phục hồi (recovery time):** hệ thống được phép ngừng bao lâu?
- **Môi trường đích:** cùng DBMS/phiên bản, phiên bản mới hơn, nền tảng khác hay môi trường cô lập?

### 3.1. RPO — Recovery Point Objective

RPO là mức mất dữ liệu tối đa có thể chấp nhận, thường biểu diễn bằng thời gian. Nếu RPO là 15 phút, tổ chức cần thiết kế backup/log replication sao cho khi có sự cố, lượng dữ liệu chưa được bảo vệ không vượt quá khoảng thời gian đó.

Ví dụ: chỉ backup logic mỗi đêm có thể khiến dữ liệu trong gần một ngày bị mất nếu database hỏng ngay trước lần backup tiếp theo. Lịch đó không đáp ứng RPO 15 phút.

### 3.2. RTO — Recovery Time Objective

RTO là khoảng thời gian mục tiêu để đưa dịch vụ trở lại hoạt động sau sự cố. RTO gồm thời gian phát hiện, quyết định phục hồi, chuẩn bị hạ tầng, restore, replay log, kiểm tra dữ liệu, mở quyền truy cập và xác nhận ứng dụng hoạt động.

Một bản backup nhỏ không tự bảo đảm RTO ngắn nếu restore chậm hoặc thiếu tài liệu cấu hình. Cần đo thời gian phục hồi thực tế, không chỉ thời gian tạo backup.

### 3.3. RPO và RTO định hướng lịch backup

| Yêu cầu ví dụ | Thiết kế có thể cân nhắc |
| --- | --- |
| RPO 24 giờ, RTO 8 giờ | Backup full hằng ngày, logical/physical tùy kích thước và phạm vi; kiểm thử restore định kỳ. |
| RPO 1 giờ, RTO 2 giờ | Backup nền thường xuyên hơn, giữ transaction logs/WAL/binlog; tự động hóa restore và kiểm tra. |
| RPO vài phút, RTO dưới 30 phút | Physical/base backup phù hợp engine + archive log liên tục, hạ tầng phục hồi sẵn, giám sát log và diễn tập failover/restore. |

Đây là ví dụ minh họa, không phải cấu hình chuẩn cho mọi hệ thống. RPO/RTO phải được chủ hệ thống và nghiệp vụ phê duyệt dựa trên mức ảnh hưởng khi gián đoạn hoặc mất dữ liệu.

## 4. Sao lưu logic: công cụ và quy trình

Logical backup thường thuận tiện khi cần chọn đối tượng, di chuyển schema/data hoặc tạo dataset cho môi trường khác. Công cụ export có thể tạo SQL text hoặc định dạng archive riêng.

### 4.1. PostgreSQL: pg_dump và pg_restore

```bash
# Xuất một database sang custom archive.
pg_dump -Fc -f appdb.dump appdb

# Xem danh sách đối tượng trong archive.
pg_restore --list appdb.dump

# Tạo database đích rỗng (chạy bằng role có quyền phù hợp).
createdb appdb_restore

# Phục hồi archive vào database đích.
pg_restore -d appdb_restore appdb.dump
```

`pg_dump` tạo bản dump logic ở cấp một database. Custom format `-Fc` cho phép `pg_restore` chọn đối tượng và hỗ trợ parallel restore. Có thể dùng plain SQL format nếu muốn đọc/chạy bằng client SQL, nhưng khả năng chọn đối tượng và điều khiển restore khác nhau.

Một số tùy chọn thường gặp:

| Tùy chọn | Ý nghĩa |
| --- | --- |
| `-Fc` | Custom archive format. |
| `-Fp` | Plain SQL format. |
| `-s` | Chỉ xuất schema, không xuất dữ liệu. |
| `-a` | Chỉ xuất dữ liệu, không xuất schema. |
| `-t table_name` | Chọn bảng cụ thể (cần hiểu giới hạn đối tượng phụ thuộc). |
| `-j N` của pg_restore | Khôi phục song song với N job khi định dạng/cấu trúc hỗ trợ. |

Ví dụ chỉ xuất schema:

```bash
pg_dump --schema-only -Fc -f appdb_schema.dump appdb
```

### 4.2. Logical dump không nhất thiết bao gồm mọi cấu hình cấp cluster

`pg_dump` sao lưu một database; các đối tượng toàn cluster như role và tablespace definitions không được bao gồm như một bản sao lưu đầy đủ của toàn cluster. Có thể xuất globals riêng bằng:

```bash
pg_dumpall --globals-only > cluster_globals.sql
```

Khi restore, cần tạo role/tablespace và chuẩn bị quyền trước hoặc dùng quy trình phù hợp. Không lưu mật khẩu role/secret trong nơi không được bảo vệ.

### 4.3. MySQL: mysqldump

Với bảng InnoDB, `mysqldump --single-transaction` có thể tạo consistent snapshot mà không khóa ghi toàn bộ bảng trong suốt dump, trong các điều kiện hỗ trợ. Ví dụ:

```bash
mysqldump \
  --single-transaction \
  --routines \
  --events \
  --triggers \
  --databases appdb \
  > appdb.sql

# Restore vào máy chủ/database đích theo nội dung dump.
mysql < appdb.sql
```

Lưu ý:

- `--single-transaction` phù hợp với transactional tables như InnoDB; không tạo snapshot nhất quán tương tự cho storage engine không transactional.
- Tránh DDL đồng thời như `ALTER TABLE`, `DROP TABLE`, `RENAME TABLE` trên các bảng đang dump; DDL có thể làm mất giả định snapshot.
- Kiểm tra routines, events, triggers, users/grants và các đối tượng cần thiết; không giả định mọi metadata server-level đều nằm trong dump của một database.
- Cú pháp, quyền và khả năng tương thích phụ thuộc phiên bản MySQL/MariaDB và công cụ client.

### 4.4. SQL Server: BACPAC và xuất dữ liệu logic

SQL Server có công cụ xuất database theo dạng BACPAC (schema và dữ liệu) để di chuyển database giữa một số môi trường/phiên bản/dịch vụ được hỗ trợ. BACPAC là gói logic; nó khác native backup `.bak` dùng để phục hồi database theo cơ chế backup của SQL Server.

BACPAC hữu ích cho migration hoặc chuyển database có kích thước và tính năng phù hợp. Nó không thay thế chiến lược native full/differential/log backup cho disaster recovery và PITR.

### 4.5. SQLite: .dump

SQLite CLI có lệnh `.dump` để xuất database thành các câu lệnh SQL có thể chạy lại:

```bash
sqlite3 app.db ".dump" > app.sql

# Tạo database đích từ bản dump.
sqlite3 restored.db < app.sql
```

Đây là backup logic ở mức schema/data. Với database lớn hoặc cần bản sao nhanh ở mức file, SQLite có API backup và lệnh `.backup` phù hợp hơn trong nhiều trường hợp.

## 5. Sao lưu vật lý: công cụ và quy trình

Physical backup làm việc với file/page/log theo định dạng engine. Với database đang chạy, phải dùng phương thức online backup được hỗ trợ hoặc phối hợp snapshot đúng cách.

### 5.1. PostgreSQL: base backup và WAL

PostgreSQL dùng WAL (Write-Ahead Logging) để ghi lại thay đổi. Một chiến lược physical backup thường kết hợp:

1. **Base backup:** bản sao vật lý nhất quán của cluster tại một mốc.
2. **WAL archive:** các segment WAL liên tục sau mốc base backup để replay khi phục hồi.
3. **Recovery configuration:** hướng dẫn PostgreSQL lấy WAL và dừng tại mốc cần thiết.

Ví dụ tạo base backup:

```bash
pg_basebackup \
  -D /backups/postgres/base_2026_12_15 \
  -Fp \
  -X stream \
  -P
```

Lệnh này minh họa backup vật lý dạng plain vào thư mục đích. Cần chuẩn bị thư mục rỗng, quyền replication, cấu hình kết nối và dung lượng phù hợp. `-X stream` lấy WAL cần thiết trong lúc backup qua một stream riêng; WAL archive liên tục vẫn cần cho PITR sau thời điểm base backup.

Physical backup thường phải được restore bằng phiên bản PostgreSQL tương thích, thông thường cùng major version; nó không phải cách nâng cấp major version. Khi chuyển sang máy chủ khác, kiểm tra đường dẫn tablespace và dùng ánh xạ tablespace phù hợp nếu vị trí lưu thay đổi. Các file cấu hình như `postgresql.conf`, `pg_hba.conf` hoặc `pg_ident.conf` có thể nằm ngoài data directory và cần được quản lý/khôi phục riêng.

Một cấu hình archive có thể sử dụng `archive_mode` và `archive_command`. Cần thiết kế kho lưu WAL độc lập, xử lý retry và giám sát khi archive bị lỗi; không xóa WAL còn cần cho bất kỳ backup nào chưa hết vòng đời.

### 5.2. Phục hồi PostgreSQL tới thời điểm (PITR)

Để PITR, khôi phục base backup vào một data directory riêng, cung cấp WAL cần thiết, cấu hình `restore_command` và mốc recovery mong muốn. Trên PostgreSQL hiện đại, tạo file `recovery.signal` trong data directory đã restore để yêu cầu recovery theo cấu hình.

Ví dụ cấu hình khái niệm:

```text
restore_command = 'cp /archive/%f %p'
recovery_target_time = '2026-12-15 14:04:59+07'
recovery_target_action = 'pause'
```

Đây là cấu hình minh họa; lệnh copy phải phù hợp hệ điều hành và kho archive thực tế. Định dạng timestamp, timezone, quyền đọc archive và cấu hình phiên bản cần kiểm tra kỹ. Sau khi phục hồi đến mốc mục tiêu, kiểm tra dữ liệu trước khi promote/mở phục vụ ứng dụng.

### 5.3. Kiểm tra backup PostgreSQL

Với backup được tạo bởi `pg_basebackup` và có manifest, `pg_verifybackup` có thể kiểm tra tính toàn vẹn của file theo manifest và WAL cần thiết theo khả năng của phiên bản. Kiểm tra này hữu ích nhưng **không thay thế một lần restore đầy đủ và kiểm tra ứng dụng**.

```bash
pg_verifybackup /backups/postgres/base_2026_12_15
```

### 5.4. MySQL/InnoDB: physical backup

Physical backup của MySQL/InnoDB thường dùng công cụ engine-aware như MySQL Enterprise Backup hoặc Percona XtraBackup, tùy phiên bản, edition và môi trường. Công cụ có thể sao chép datafile trong khi server chạy, sau đó áp dụng redo log để làm backup nhất quán theo cơ chế của InnoDB.

Quy trình tổng quát:

1. Chạy công cụ backup với tài khoản/quyền phù hợp.
2. Lưu bản backup vào storage riêng.
3. Chạy bước prepare/apply log theo công cụ.
4. Restore vào data directory hoặc server phục hồi theo hướng dẫn của phiên bản.
5. Khởi động DBMS và kiểm tra consistency, schema, dữ liệu cùng ứng dụng.

Không copy riêng file `.ibd` hoặc thư mục data đang hoạt động rồi coi đó là bản backup có thể restore độc lập. Cần xử lý tablespace metadata, redo/undo, system tablespace và cấu hình liên quan theo công cụ.

### 5.5. SQL Server: native backup

SQL Server native backup lưu các trang dữ liệu và log cần thiết theo định dạng backup của engine. Ví dụ full database backup:

```sql
BACKUP DATABASE Sales
TO DISK = 'D:\SqlBackups\Sales_full.bak'
WITH INIT, COMPRESSION, CHECKSUM, STATS = 10;
```

Native backup có thể hỗ trợ full, differential và transaction log backup tùy recovery model. File `.bak` không đơn giản là bản copy thư mục MDF/LDF; SQL Server điều phối quá trình backup để tạo bộ backup có thể restore.

### 5.6. SQLite: online backup và file copy

SQLite hỗ trợ backup API để tạo snapshot database nhất quán trong khi database đang được sử dụng theo điều kiện của API. CLI có thể dùng:

```bash
sqlite3 app.db ".backup 'app-backup.db'"
```

Nếu database dùng WAL mode, không nên chỉ copy file `app.db` đang hoạt động rồi bỏ qua file `app.db-wal` và `app.db-shm`. WAL có thể chứa các thay đổi đã commit chưa checkpoint vào file chính. Dùng backup API/CLI hoặc dừng ứng dụng và thực hiện quy trình checkpoint/backup an toàn theo tài liệu SQLite.

## 6. Full, differential và incremental: một trục phân loại khác

Logical/physical mô tả **backup lưu dữ liệu ở dạng nào**. Full/differential/incremental mô tả **backup bao gồm lượng dữ liệu nào so với các bản backup trước**. Đây là hai trục phân loại độc lập.

| Kiểu backup | Nội dung | Khi restore thường cần |
| --- | --- | --- |
| Full | Toàn bộ phạm vi dữ liệu được chọn tại thời điểm backup. | Bản full và log cần thiết nếu muốn phục hồi tới thời điểm sau đó. |
| Differential | Những thay đổi kể từ full backup nền gần nhất. | Full backup nền mới nhất + differential mới nhất + log cần thiết. |
| Incremental | Những thay đổi kể từ mốc backup trước đó (thường là full hoặc incremental). | Full backup nền + toàn bộ chuỗi incremental đúng thứ tự + log cần thiết. |

Không phải mọi DBMS hoặc công cụ dùng thuật ngữ giống nhau. PostgreSQL thường kết hợp base backup với WAL archive; SQL Server có native full/differential/log backup; các công cụ MySQL physical backup có thể hỗ trợ incremental theo cách riêng.

### 6.1. Ví dụ chuỗi full và incremental

Giả sử:

- Chủ nhật: full backup.
- Thứ hai: incremental A.
- Thứ ba: incremental B.
- Thứ tư: incremental C.

Muốn khôi phục tới cuối thứ tư, phải có full Chủ nhật và toàn bộ incremental A, B, C theo đúng thứ tự. Nếu thiếu incremental B, không thể đơn giản áp dụng C lên A rồi kỳ vọng có trạng thái hoàn chỉnh.

### 6.2. Differential khác incremental

Giả sử có full backup vào Chủ nhật:

- Differential thứ hai chứa thay đổi từ Chủ nhật đến thứ hai.
- Differential thứ ba chứa thay đổi từ Chủ nhật đến thứ ba.
- Differential thứ tư chứa thay đổi từ Chủ nhật đến thứ tư.

Để restore tới thứ tư, thường chỉ cần full Chủ nhật và differential thứ tư (cùng log backup cần thiết). Differential có thể lớn dần cho đến khi tạo full backup mới.

### 6.3. SQL Server: full, differential và transaction log

Ví dụ tạo full, differential và log backup:

```sql
BACKUP DATABASE Sales
TO DISK = 'D:\SqlBackups\Sales_full.bak'
WITH COMPRESSION, CHECKSUM;

BACKUP DATABASE Sales
TO DISK = 'D:\SqlBackups\Sales_diff.bak'
WITH DIFFERENTIAL, COMPRESSION, CHECKSUM;

BACKUP LOG Sales
TO DISK = 'D:\SqlBackups\Sales_log_1400.trn'
WITH COMPRESSION, CHECKSUM;
```

Log backup yêu cầu recovery model và chuỗi log phù hợp. Trong simple recovery model, SQL Server không hỗ trợ log backup theo cách này; trong full hoặc bulk-logged recovery model, phải duy trì log backup chain theo thiết kế. Không được tùy tiện chuyển recovery model hoặc làm đứt chuỗi log khi đang cần point-in-time recovery.

Thứ tự restore minh họa:

```sql
RESTORE DATABASE Sales
FROM DISK = 'D:\SqlBackups\Sales_full.bak'
WITH NORECOVERY;

RESTORE DATABASE Sales
FROM DISK = 'D:\SqlBackups\Sales_diff.bak'
WITH NORECOVERY;

RESTORE LOG Sales
FROM DISK = 'D:\SqlBackups\Sales_log_1400.trn'
WITH RECOVERY;
```

Ví dụ trên giả định differential được tạo trên đúng full backup nền và log backup là phần tiếp theo hợp lệ của chuỗi. Nếu có nhiều log backup, restore tất cả theo thứ tự; chỉ dùng `WITH RECOVERY` ở bước cuối khi không còn áp dụng log nào nữa. Nếu cần dừng trước một thao tác sai, có thể dùng tùy chọn phục hồi theo thời điểm phù hợp như `STOPAT` trên log backup cuối cùng.

Ví dụ dừng log restore trước mốc sự cố (thời gian minh họa):

```sql
RESTORE LOG Sales
FROM DISK = 'D:\SqlBackups\Sales_log_1400.trn'
WITH STOPAT = '2026-12-15T14:04:59',
     RECOVERY;
```

Thực tế cần xác định timezone/clock của máy chủ, mốc log backup và transaction sai chính xác. Không áp dụng ví dụ STOPAT nếu backup chain hoặc file log không bao phủ mốc đó.

### 6.4. MySQL: binary log và phục hồi theo thời điểm

MySQL binary log (binlog) ghi lại các sự kiện thay đổi dữ liệu/DDL theo định dạng và cấu hình replication. Khi bật và lưu giữ đúng cách, binlog có thể được phát lại sau khi restore một bản backup nền để phục hồi tới một mốc sau đó.

Quy trình khái quát:

1. Tạo logical hoặc physical backup nền có ghi nhận vị trí binlog/GTID tương ứng.
2. Bảo vệ và lưu binlog liên tục sau mốc backup.
3. Restore bản backup vào môi trường phục hồi.
4. Phát lại binlog tới ngay trước thời điểm sự cố hoặc tới GTID đã xác định.
5. Kiểm tra dữ liệu, sau đó mới mở ứng dụng.

Nếu không lưu được binlog liên tục hoặc không biết chính xác vị trí bắt đầu replay, PITR có thể không thực hiện được. Logical dump tự nó không thay thế binlog.

### 6.5. PostgreSQL: base backup + WAL archive

PostgreSQL không dùng cùng mô hình differential/incremental native như SQL Server. Mô hình phổ biến là base backup vật lý cộng WAL archive liên tục. WAL cho phép replay thay đổi từ điểm bắt đầu của backup đến mốc recovery được chọn, miễn chuỗi WAL cần thiết đầy đủ và hợp lệ.

Một bản base backup không kèm WAL cần thiết có thể chỉ khôi phục được tới trạng thái mà backup tự nó bảo đảm. Muốn PITR, phải kiểm tra archive liên tục, timeline, retention và khả năng truy xuất segment.

## 7. Consistency: bản backup có phản ánh một trạng thái hợp lệ không?

Một backup hữu ích phải đại diện cho trạng thái nhất quán của database. Nếu chụp dữ liệu trong khi transaction đang ghi dở mà không có cơ chế phối hợp, bản backup có thể chứa các file hoặc bảng ở những thời điểm khác nhau.

### 7.1. Logical backup và consistent snapshot

Logical dump thường đọc các bảng bằng snapshot nhất quán do DBMS cung cấp. Ví dụ PostgreSQL `pg_dump` sử dụng cơ chế snapshot để dump một database đang hoạt động mà không cần khóa toàn bộ ghi theo cách dừng dịch vụ.

Với MySQL, `mysqldump --single-transaction` có thể tạo consistent snapshot cho InnoDB. Tuy nhiên, các thao tác DDL đồng thời và bảng không transactional cần được xử lý riêng.

### 7.2. Physical backup online cần log recovery

Khi physical backup chạy trong lúc database vẫn hoạt động, các page/file có thể được sao chép ở những thời điểm khác nhau. Engine dùng WAL/redo log để đưa bản backup về trạng thái nhất quán trong quá trình recovery.

Đây là lý do phải dùng công cụ backup chính thức hoặc quy trình snapshot được chứng nhận cho engine. Không tự suy ra một bản file-system snapshot là hợp lệ chỉ vì tất cả file đều đã được copy.

### 7.3. Cold, warm và hot backup

| Cách backup | Trạng thái hệ thống | Đặc điểm |
| --- | --- | --- |
| Cold/offline backup | Database đã dừng sạch hoặc được shutdown theo hướng dẫn. | Dễ hiểu về consistency nhưng cần downtime; copy file có thể phù hợp khi engine đã dừng sạch và toàn bộ file cần thiết được giữ đúng. |
| Hot/online backup | Database tiếp tục phục vụ trong lúc backup. | Giảm downtime; cần snapshot/log/backup API của engine để bảo đảm consistency. |
| Snapshot phối hợp | Storage tạo snapshot trong quy trình được DBMS hỗ trợ. | Có thể nhanh, nhưng phải phối hợp quiesce/checkpoint và giữ đủ volume/file liên quan. |

Warm backup là thuật ngữ được dùng không thống nhất giữa các sản phẩm; hãy xem định nghĩa của DBMS/công cụ cụ thể thay vì giả định một semantics chung.

### 7.4. Application-consistent và crash-consistent

- **Crash-consistent snapshot:** tương đương trạng thái sau một sự cố mất điện tại một thời điểm; DBMS cần recovery bằng log khi khởi động.
- **Application-consistent backup:** ứng dụng/DBMS đã phối hợp để bảo đảm các thành phần liên quan được chụp ở trạng thái nghiệp vụ nhất quán hơn, có thể gồm flush/checkpoint/quiesce.

Với hệ thống có nhiều database, queue, object storage và dịch vụ ngoài, một snapshot nhất quán của riêng database chưa chắc tạo ra một snapshot nhất quán của toàn bộ nghiệp vụ. Cần xác định điểm đồng bộ hoặc thiết kế phục hồi theo workflow.

## 8. Phục hồi một đối tượng từ backup

Logical backup thường thuận tiện khi cần khôi phục một bảng hoặc schema. Với physical backup, cách an toàn thường là restore vào một instance/database phụ rồi trích xuất đối tượng cần thiết.

### 8.1. Khôi phục một bảng PostgreSQL từ custom dump

Ví dụ archive được tạo bằng `pg_dump -Fc`:

```bash
# Xem các đối tượng trong archive.
pg_restore --list appdb.dump

# Khôi phục một bảng vào database đích đã chuẩn bị.
pg_restore \
  --dbname=appdb_restore \
  --table=public.price_rules \
  appdb.dump
```

Phải xem dependency của bảng như sequence, type, function, FK và các bảng tham chiếu. Khôi phục riêng một table có thể không tự dựng đầy đủ mọi đối tượng phụ thuộc theo đúng ý muốn. Kiểm tra schema, owner, grant, constraint và dữ liệu sau restore.

### 8.2. Vì sao nên restore physical backup sang môi trường phụ?

Giả sử cần lấy lại một bảng đã bị xóa nhưng không muốn rollback toàn bộ database production về thời điểm cũ. Quy trình có thể là:

1. Restore physical backup và replay WAL/log vào một instance cô lập đến mốc trước sự cố.
2. Kiểm tra bảng cần lấy.
3. Export bảng logic hoặc copy dữ liệu có chọn lọc.
4. Đối chiếu khóa, constraint và dữ liệu với production hiện tại.
5. Import có kiểm soát vào production hoặc tạo phương án sửa dữ liệu được duyệt.
6. Xóa instance phục hồi khi hoàn tất theo chính sách.

Cách này tránh ghi đè các giao dịch hợp lệ đã phát sinh sau sự cố. Tuy nhiên, phải xử lý xung đột ID, thay đổi schema và dữ liệu phụ thuộc.

### 8.3. Không restore cả database cũ lên database hiện tại để lấy một bảng

Restore full backup có thể thay thế dữ liệu mới hơn, làm mất các giao dịch hợp lệ sau mốc backup. Hãy phục hồi vào môi trường riêng, trích xuất phần cần thiết và merge theo quy tắc nghiệp vụ.

## 9. Xây dựng lịch backup và retention

Không có lịch backup phù hợp cho mọi hệ thống. Lịch cần dựa trên RPO/RTO, tốc độ thay đổi dữ liệu, kích thước database, khả năng lưu trữ, thời gian restore và yêu cầu lưu giữ.

### 9.1. Ví dụ lịch cho một database giao dịch

| Thành phần | Lịch minh họa | Mục đích |
| --- | --- | --- |
| Physical full/base backup | Mỗi ngày hoặc theo kích thước/workload. | Có điểm nền để restore toàn database. |
| WAL/binlog/transaction log archive | Liên tục hoặc theo chu kỳ rất ngắn. | Giảm khoảng mất dữ liệu và hỗ trợ PITR. |
| Logical dump schema/đối tượng quan trọng | Hằng ngày hoặc trước migration lớn. | Khôi phục đối tượng, di chuyển và kiểm tra. |
| Export cấu hình/roles | Theo thay đổi và định kỳ. | Dựng lại quyền, cấu hình và phụ thuộc môi trường. |
| Restore drill | Theo tháng/quý hoặc theo mức rủi ro. | Đo RTO, kiểm tra khả năng phục hồi thực tế. |

Đây là lịch mẫu để thảo luận, không phải lịch mặc định cần áp dụng nguyên xi. Một database nhỏ ít thay đổi có thể không cần cùng lịch với hệ thống thanh toán có RPO vài phút.

### 9.2. Retention và chuỗi phụ thuộc

Retention là thời gian giữ bản backup/log trước khi hết hạn và được phép xóa theo chính sách. Khi dùng incremental/differential hoặc WAL/binlog, không thể xóa một thành phần chỉ vì nó đã cũ nếu backup còn phụ thuộc vào nó.

Ví dụ, nếu full backup Chủ nhật là nền cho các incremental thứ hai đến thứ tư, xóa full Chủ nhật có thể làm toàn bộ chuỗi incremental mất khả năng restore. Tương tự, xóa WAL cần thiết cho một base backup còn hiệu lực sẽ làm mất khả năng phục hồi tới một số mốc.

Hãy dùng catalog/manifest của công cụ backup để xác định dependency và retention. Không chỉ dựa vào tên file hoặc ngày tạo để xóa thủ công.

### 9.3. Lưu bản backup tách khỏi máy chủ nguồn

Nếu backup nằm trên cùng volume hoặc cùng tài khoản quản trị với database, sự cố storage, ransomware hoặc thao tác xóa nhầm có thể phá cả dữ liệu lẫn backup.

Áp dụng nguyên tắc 3-2-1 như một hướng dẫn:

- Có ít nhất ba bản dữ liệu (bản chính và các bản sao).
- Lưu trên ít nhất hai loại phương tiện/hệ thống lưu trữ độc lập.
- Có ít nhất một bản ở vị trí khác site hoặc offline/immutable.

Với môi trường cloud, có thể dùng object storage riêng, versioning, retention lock/immutability và tài khoản backup độc lập. Cần kiểm tra cấu hình để người vận hành database không thể tùy tiện xóa mọi bản backup.

## 10. Bảo vệ bản backup

Backup thường chứa gần như toàn bộ dữ liệu quan trọng của hệ thống. Một file dump đặt trên laptop hoặc bucket mở quyền công khai có thể tạo ra sự cố nghiêm trọng hơn cả database nguồn.

### 10.1. Mã hóa khi truyền và khi lưu

- Dùng TLS hoặc kênh truyền được bảo vệ khi chuyển backup qua mạng.
- Mã hóa backup tại nơi lưu trữ bằng cơ chế được quản lý.
- Giới hạn người có quyền giải mã và người có quyền xóa backup.
- Tách khóa mã hóa khỏi file backup; nếu mất khóa, bản backup đã mã hóa có thể không còn sử dụng được.
- Có quy trình xoay vòng, sao lưu và khôi phục khóa phù hợp.

Nén không phải mã hóa. Một file backup gzip hoặc archive có mật khẩu yếu không thay thế mã hóa được quản lý đúng cách.

### 10.2. Least privilege và tài khoản backup riêng

Tài khoản tạo backup chỉ cần quyền đọc/backup phù hợp với công cụ. Tài khoản lưu trữ và tài khoản restore nên được tách theo nhiệm vụ. Không dùng chung tài khoản superuser hoặc credential ứng dụng cho mọi thao tác.

Đối với kho backup:

- Chỉ dịch vụ backup được ghi vào vị trí lưu.
- Chỉ nhóm phục hồi được đọc/restore.
- Tài khoản ứng dụng không có quyền xóa bản backup.
- Thao tác xóa, đổi retention, giải mã và tải xuống được audit.
- Secret và credential không được ghi vào command history, log hoặc file cấu hình mở.

### 10.3. Immutable/offline copy

Immutable backup là bản sao được bảo vệ khỏi thay đổi/xóa trong một khoảng retention theo chính sách lưu trữ. Offline copy không thường xuyên kết nối với mạng sản xuất, giúp giảm rủi ro bị mã độc hoặc tài khoản bị chiếm quyền xóa đồng thời dữ liệu và backup.

Immutability không thay thế kiểm thử restore. Một file bị hỏng hoặc backup sai logic vẫn có thể được lưu bất biến trong nhiều tháng.

### 10.4. Backup cũng cần kiểm soát dữ liệu nhạy cảm

Logical dump có thể chứa câu lệnh, dữ liệu văn bản, email, thông tin tài chính và dữ liệu xác thực. Physical backup chứa dữ liệu ở mức lưu trữ và có thể chứa cùng thông tin nhạy cảm.

Không gửi backup thật qua email, chat hoặc công cụ chia sẻ không được phê duyệt. Nếu dùng backup cho môi trường kiểm thử, hãy restore vào vùng staging được kiểm soát rồi thực hiện masking theo quy trình riêng trước khi cấp cho developer/QA.

## 11. Quy trình restore có kiểm soát

Backup chỉ có giá trị khi có thể restore thành công. Một quy trình phục hồi nên được chuẩn bị trước khi sự cố xảy ra.

### 11.1. Các bước phục hồi tổng quát

1. Xác định sự cố và phạm vi ảnh hưởng: một đối tượng, database, instance, storage hay site.
2. Chọn recovery point phù hợp: bản backup nào và mốc log nào đáp ứng RPO.
3. Chuẩn bị hạ tầng đích: phiên bản DBMS, dung lượng, network, quyền và cấu hình.
4. Lấy backup cùng các thành phần phụ thuộc: full/base, differential/incremental, WAL/binlog/log backup, keys và metadata.
5. Kiểm tra tính toàn vẹn trước khi restore nếu công cụ hỗ trợ.
6. Restore vào môi trường cô lập hoặc vùng đích đã được phê duyệt.
7. Replay log theo đúng thứ tự và dừng tại mốc recovery đã chọn.
8. Kiểm tra schema, dữ liệu, ràng buộc, quyền, sequence và các thành phần phụ thuộc.
9. Chạy smoke test ứng dụng và xác nhận với chủ dữ liệu.
10. Chuyển traffic/mở ứng dụng theo kế hoạch; giữ bằng chứng và ghi nhận thời gian thực tế.

### 11.2. Tránh ghi đè dữ liệu mới hơn

Nếu chỉ cần khôi phục một bảng, restore toàn database lên môi trường production có thể xóa những thay đổi hợp lệ phát sinh sau backup. Ưu tiên restore vào môi trường phụ, trích xuất phần cần thiết và merge có kiểm soát.

Nếu phải thay thế toàn bộ database, cần xác định rõ thời điểm dừng ghi, cách xử lý giao dịch đang chạy, đồng bộ dữ liệu mới nhất và kế hoạch quay lui nếu restore không đạt.

### 11.3. Khôi phục cần cả cấu hình và phụ thuộc

Một database được restore nhưng thiếu role, extension, collation, encryption key, certificate, external table, file object hoặc cấu hình ứng dụng có thể không hoạt động.

Lập danh mục những gì nằm ngoài backup database:

- DBMS version, extension/plugin và cấu hình quan trọng.
- Roles, grants, ownership, tablespace/filegroup.
- Secret, key, certificate và thông tin kết nối.
- Object storage, file đính kèm và message/event cần phối hợp.
- Job scheduler, replication slot/subscription và cấu hình integration.

Không đưa secret thô vào cùng thư mục backup không được bảo vệ. Lưu tham chiếu và quy trình khôi phục secret trong hệ thống quản lý phù hợp.

## 12. Kiểm chứng backup và diễn tập restore

Một lệnh backup trả exit code thành công chỉ chứng minh công cụ không báo lỗi theo cách nó kiểm tra được. Nó không chứng minh ứng dụng có thể chạy trên dữ liệu đã restore.

### 12.1. Ba lớp kiểm chứng

| Lớp kiểm tra | Ví dụ | Điều chưa chứng minh được |
| --- | --- | --- |
| Kiểm tra file/manifest | Checksum, manifest, kích thước, archive listing. | Chưa chứng minh DBMS restore và ứng dụng hoạt động. |
| Kiểm tra restore | Restore vào server/database riêng, replay log. | Chưa chắc nghiệp vụ và tích hợp ngoài hoạt động đúng. |
| Kiểm tra ứng dụng/nghiệp vụ | Login test, đọc/ghi mẫu, đối chiếu số liệu, kiểm tra FK và báo cáo. | Không thay thế việc diễn tập toàn bộ quy trình DR nếu có phụ thuộc khác. |

### 12.2. Kiểm tra logical dump

Với PostgreSQL custom archive:

```bash
pg_restore --list appdb.dump
```

Danh sách archive giúp kiểm tra cấu trúc đọc được. Cần thực hiện restore thử vào database riêng, kiểm tra object count, row count, sequence, constraint, owner và ứng dụng.

Với SQL Server, `RESTORE VERIFYONLY` có thể kiểm tra một số đặc tính của backup set và tính đầy đủ của backup, nhưng không thay thế restore thật và kiểm tra database sau restore.

### 12.3. Kiểm tra tính toàn vẹn sau restore

Một số kiểm tra có thể thực hiện:

- Database khởi động và không báo lỗi recovery.
- Số bảng, index, view, function và schema đúng như mong đợi.
- Số hàng hoặc tổng hợp nghiệp vụ quan trọng khớp với mốc backup.
- PK/FK/unique/check constraint hợp lệ.
- Sequence/identity tiếp tục sinh giá trị không trùng.
- Quyền truy cập và role đúng.
- Ứng dụng thực hiện được các thao tác đọc/ghi đại diện.
- Dữ liệu được phục hồi đến đúng thời điểm và không vượt RPO.

Không chỉ kiểm tra tổng số hàng. Một bảng có cùng row count vẫn có thể chứa các giá trị sai hoặc thiếu một nhóm bản ghi quan trọng.

### 12.4. Diễn tập restore định kỳ

Lập lịch restore drill theo mức rủi ro. Trong mỗi lần diễn tập, ghi lại:

- Backup ID, thời điểm và các file/log đã sử dụng.
- Thời gian chuẩn bị hạ tầng, restore và replay log.
- Recovery point thực tế và dữ liệu mất (nếu có).
- Kết quả kiểm tra schema, dữ liệu và ứng dụng.
- Sự cố về quyền, khóa mã hóa, dung lượng, phiên bản hoặc tài liệu.
- Hành động khắc phục và người chịu trách nhiệm.

Nếu chưa từng restore thành công một backup gần đây, chưa có bằng chứng đủ mạnh để tuyên bố chiến lược backup đáp ứng RTO.

## 13. Các lỗi thường gặp khi sao lưu và phục hồi

| Lỗi | Hậu quả | Cách phòng tránh |
| --- | --- | --- |
| Chỉ có backup logic mỗi đêm nhưng yêu cầu RPO vài phút | Mất quá nhiều thay đổi kể từ lần dump gần nhất. | Kết hợp log archive/binlog/transaction log hoặc cơ chế backup phù hợp. |
| Copy file database đang chạy bằng lệnh file system thông thường | File có thể không đồng bộ hoặc thiếu WAL/redo. | Dùng online backup API/công cụ engine-aware hoặc quy trình snapshot được hỗ trợ. |
| Nghĩ replica là backup | Thao tác xóa/sai logic lan sang replica. | Giữ backup lịch sử độc lập và immutable/offsite. |
| Có full nhưng thiếu WAL/binlog/log cần thiết | Không PITR được hoặc không thể hoàn tất recovery. | Giám sát archive liên tục và dependency của backup chain. |
| Xóa full backup nền khi incremental còn phụ thuộc | Chuỗi incremental không thể restore. | Retention-aware cleanup theo catalog/manifest. |
| Chỉ backup schema, quên data hoặc ngược lại | Restore thiếu đối tượng hoặc thiếu bản ghi. | Xác định rõ scope và kiểm tra nội dung backup. |
| Quên roles/grants/config/keys | Database restore nhưng ứng dụng không truy cập hoặc không giải mã được. | Lập danh mục thành phần ngoài database và bảo vệ khóa. |
| Restore trực tiếp lên production để lấy một bảng | Có thể ghi đè dữ liệu mới hơn. | Restore phụ, trích xuất và merge có kiểm soát. |
| Chỉ kiểm tra file tồn tại | File có thể hỏng hoặc không restore được. | Verify, restore drill và smoke test ứng dụng. |
| Không đo thời gian restore | RTO chỉ là giả định. | Đo thời gian thực tế qua diễn tập. |
| Lưu backup trên cùng máy/credential với database | Sự cố hoặc ransomware có thể xóa cả hai. | Tách site, tài khoản, storage và có bản immutable/offline. |
| Mất encryption key | Backup mã hóa không thể giải mã. | Quản lý và kiểm thử quy trình recovery key độc lập. |
| Dump chứa dữ liệu nhạy cảm bị chia sẻ rộng | Rò rỉ dữ liệu dù production không bị xâm nhập. | Least privilege, encryption, audit và masking trước khi dùng cho test. |
| Không ghi nhận mốc thời gian/timezone | PITR có thể dừng sai thời điểm. | Dùng timestamp có timezone, đồng bộ clock và xác minh mốc sự cố. |

## 14. Bài tập vận dụng có lời giải

### Bài 1 — Phân biệt hai loại backup

Một file SQL chứa lệnh tạo bảng và INSERT dữ liệu thuộc loại backup nào?

**Đáp án:** Logical backup vì nội dung được biểu diễn ở mức schema và hàng dữ liệu để DBMS thực thi lại.

### Bài 2 — File datafile

Một công cụ engine-aware tạo bản sao file dữ liệu và log cần thiết để restore database theo định dạng DBMS. Đây thường là loại backup nào?

**Đáp án:** Physical backup vì nó làm việc với file/page/log theo định dạng lưu trữ của engine.

### Bài 3 — Copy thư mục database đang chạy

Vì sao không nên chỉ copy thư mục data trong khi DBMS vẫn đang ghi?

**Đáp án:** Các file có thể được cập nhật ở những thời điểm khác nhau. Nếu không phối hợp với transaction log hoặc backup API, bản copy có thể không nhất quán và không restore được.

### Bài 4 — Chọn backup để chuyển môi trường

Một nhóm cần chuyển một schema cùng dữ liệu sang database mới trên phiên bản DBMS tương thích. Nên cân nhắc loại backup nào trước?

**Đáp án:** Logical export/import thường thuận tiện vì có thể chọn schema/đối tượng và dựng lại dữ liệu trên môi trường đích. Cần kiểm tra tương thích và dependency.

### Bài 5 — Chọn backup khi mất cả máy chủ

Máy chủ database và volume dữ liệu bị mất. Hướng phục hồi nào thường phù hợp?

**Đáp án:** Physical backup cùng log cần thiết để dựng lại cluster/database trên hạ tầng mới. Có thể cần restore cấu hình, role, key và các phụ thuộc ngoài DB.

### Bài 6 — RPO

Một hệ thống chỉ dump logic mỗi 24 giờ. Nếu database hỏng ngay trước lần dump kế tiếp, RPO xấp xỉ tối đa là bao lâu?

**Đáp án:** Có thể gần 24 giờ, tùy thời điểm và thành công của lần backup gần nhất. Lịch này không đáp ứng yêu cầu RPO vài phút.

### Bài 7 — RTO

Một backup tạo trong 5 phút nhưng restore, replay log và kiểm tra ứng dụng mất 3 giờ. RTO thực tế có thể là 5 phút không?

**Đáp án:** Không. RTO bao gồm toàn bộ thời gian đưa dịch vụ trở lại, không chỉ thời gian tạo backup. Trong ví dụ, thời gian phục hồi thực tế ít nhất xấp xỉ 3 giờ cộng các bước phát hiện/chuẩn bị/chuyển traffic.

### Bài 8 — Full và incremental

Có full backup Chủ nhật và incremental thứ hai, thứ ba, thứ tư. Muốn restore tới thứ tư cần những bản nào?

**Đáp án:** Full Chủ nhật và toàn bộ incremental thứ hai, thứ ba, thứ tư theo đúng thứ tự, cùng log cần thiết nếu phục hồi xa hơn mốc backup.

### Bài 9 — Full và differential

Có full backup Chủ nhật và differential backup thứ tư. Để restore tới mốc differential thứ tư thường cần những gì?

**Đáp án:** Full Chủ nhật và differential mới nhất thứ tư, cùng transaction log cần thiết nếu cần tiến tới mốc sau đó.

### Bài 10 — PostgreSQL PITR

Muốn phục hồi PostgreSQL về 14:04 trước khi một câu DELETE chạy lúc 14:05, cần những thành phần nào?

**Đáp án:** Base backup phù hợp được tạo trước sự cố, WAL archive liên tục và hợp lệ từ base backup đến recovery target, cùng cấu hình restore/PITR có timezone đúng. Restore vào môi trường riêng rồi kiểm tra trước khi mở ứng dụng.

### Bài 11 — MySQL consistent snapshot

`mysqldump --single-transaction` có bảo đảm consistent snapshot cho mọi storage engine và mọi DDL chạy đồng thời không?

**Đáp án:** Không. Tùy chọn này phù hợp với transactional tables như InnoDB. Bảng không transactional và DDL đồng thời cần được xử lý riêng.

### Bài 12 — SQL Server log chain

Một database dùng full recovery model nhưng không lưu transaction log backup liên tục. Có thể mặc định PITR luôn thực hiện được không?

**Đáp án:** Không. Cần duy trì log backup chain và giữ đầy đủ các file log cần thiết. Thiếu một đoạn có thể làm mất khả năng phục hồi tới một số mốc.

### Bài 13 — Restore một bảng

Một bảng bị xóa nhầm nhưng các bảng khác vẫn có giao dịch hợp lệ sau thời điểm backup. Vì sao nên restore vào instance phụ rồi trích xuất bảng?

**Đáp án:** Restore toàn database lên production có thể ghi đè dữ liệu mới hơn. Restore phụ cho phép lấy riêng bảng, đối chiếu dependency và merge vào trạng thái hiện tại.

### Bài 14 — Kiểm tra backup

Lệnh verify của công cụ trả thành công. Đã đủ bằng chứng để nói ứng dụng có thể chạy sau restore chưa?

**Đáp án:** Chưa. Cần restore thực tế, kiểm tra schema/data/constraint/quyền và chạy smoke test ứng dụng. File/manifest verification chỉ là một lớp kiểm tra.

### Bài 15 — Backup và replication

Một database có replica đồng bộ. Có thể bỏ backup vì replica luôn có dữ liệu mới nhất không?

**Đáp án:** Không. Lệnh xóa nhầm hoặc dữ liệu sai có thể được replicate. Cần backup lịch sử độc lập, retention và restore drill.

## 15. Checklist thiết kế chiến lược backup

Trước khi công bố một chiến lược backup:

1. **Phạm vi:** xác định cần backup database, cluster, roles, schema, bảng, file và phụ thuộc nào.
2. **Mục tiêu:** xác định RPO, RTO và các tình huống sự cố cần phục hồi.
3. **Loại backup:** chọn logical, physical hoặc kết hợp; phân biệt full/differential/incremental với logical/physical.
4. **Consistency:** xác minh cơ chế snapshot, WAL/redo và điều kiện online/offline.
5. **Log:** giữ WAL/binlog/transaction log liên tục nếu cần PITR; theo dõi khoảng trống archive.
6. **Retention:** bảo vệ chuỗi phụ thuộc; không xóa base/log còn cần.
7. **Lưu trữ:** có bản độc lập/offsite/immutable; tách quyền và tài khoản.
8. **Bảo mật:** mã hóa, quản lý khóa, least privilege và audit.
9. **Kiểm chứng:** checksum/manifest, restore thử và smoke test ứng dụng.
10. **Diễn tập:** đo thời gian restore thực tế, recovery point và các bước thủ công.
11. **Tài liệu:** ghi lệnh, phiên bản, quyền, vị trí backup, dependency và người chịu trách nhiệm.
12. **Rà soát:** kiểm tra lại sau migration, nâng cấp DBMS, đổi schema, thay storage hoặc thay RPO/RTO.

## Ghi nhớ

**Logical backup lưu database ở mức đối tượng và dữ liệu; physical backup lưu các thành phần lưu trữ theo định dạng engine.** Logical backup thường thuận tiện để di chuyển hoặc khôi phục schema/bảng. Physical backup thường phù hợp hơn để phục hồi database lớn, dựng lại instance và kết hợp transaction log cho point-in-time recovery.

Logical/physical là một trục phân loại; full/differential/incremental là trục khác. Một chiến lược tốt phải xác định phạm vi, consistency, RPO, RTO, log archive, retention và các phụ thuộc cần phục hồi. Backup không thay thế replication, và replica không thay thế backup lịch sử.

Giữ bản backup tách khỏi hệ thống nguồn, mã hóa và giới hạn quyền truy cập. Quan trọng nhất, **hãy restore thử định kỳ** vào môi trường cô lập, kiểm tra dữ liệu và chạy ứng dụng. Chỉ khi quy trình phục hồi đã được thực hành và đo lường, tổ chức mới có bằng chứng rằng backup thật sự đáp ứng mục tiêu vận hành.
