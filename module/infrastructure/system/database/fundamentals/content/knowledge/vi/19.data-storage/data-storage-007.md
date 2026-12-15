# Checkpoint và phục hồi sau sự cố ở mức tổng quan

> **Chương:** Lưu trữ dữ liệu  
> **Phạm vi:** `DATABASE_FUNDAMENTALS` — xây dựng nền tảng về hệ quản trị cơ sở dữ liệu, mô hình quan hệ và phi quan hệ, cấu trúc bảng, khóa và ràng buộc toàn vẹn; người học hiểu chuẩn hóa, SQL cơ bản, giao dịch, truy cập đồng thời, chỉ mục và các nguyên tắc chọn, kết nối, vận hành kho dữ liệu.

## 1. Vì sao cơ sở dữ liệu cần checkpoint và phục hồi?

Một ứng dụng bán hàng có thể đang xử lý hàng nghìn giao dịch khi máy chủ mất điện hoặc tiến trình DBMS dừng đột ngột. Một số thay đổi đã được xác nhận commit, một số transaction đang thực hiện dở, và nhiều trang dữ liệu trong bộ nhớ chưa được ghi xuống tệp dữ liệu chính.

Khi hệ thống khởi động lại, DBMS phải trả lời những câu hỏi quan trọng:

- Những thay đổi nào đã được ghi nhận đủ bền vững để được giữ lại?
- Những thay đổi nào mới nằm trong bộ nhớ và có thể chưa được ghi vào tệp dữ liệu?
- DBMS bắt đầu kiểm tra và phát lại log từ vị trí nào?
- Làm thế nào đưa database về trạng thái nhất quán sau khi tiến trình bị dừng?
- Nếu ổ đĩa hoặc máy chủ lưu dữ liệu bị hỏng, làm thế nào khôi phục từ bản sao lưu?
- Có thể khôi phục đến một thời điểm trước khi người dùng xóa nhầm dữ liệu hay không?

Hai khái niệm nền tảng giúp trả lời các câu hỏi này:

1. **Checkpoint (điểm kiểm tra):** mốc trong hoạt động lưu trữ/phục hồi của DBMS, gắn với việc ghi các trang dữ liệu bẩn xuống lưu trữ bền vững và ghi nhận vị trí phục hồi trong log.
2. **Recovery (phục hồi):** quy trình DBMS hoặc người vận hành dùng log, dữ liệu trên đĩa và bản sao lưu để đưa hệ thống trở lại trạng thái có thể sử dụng, nhất quán theo mục tiêu đã chọn.

Checkpoint giúp giới hạn công việc cần xem xét khi phục hồi sau crash. Bản sao lưu và log lưu trữ giúp phục hồi khi dữ liệu trên thiết bị bị mất, hỏng hoặc cần quay về thời điểm trước đó.

**Checkpoint không phải bản sao lưu.** Một checkpoint không tạo ra bản copy độc lập của database và không bảo vệ bạn trước mọi loại hỏng hóc của thiết bị lưu trữ.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích vai trò của buffer cache, dirty page, transaction log và checkpoint.
2. Mô tả nguyên tắc write-ahead logging (WAL) và vì sao log phải bền vững trước trang dữ liệu tương ứng.
3. Phân biệt checkpoint với commit, backup, replication và snapshot.
4. Mô tả ở mức tổng quan quá trình crash recovery và vai trò của checkpoint.
5. Phân biệt phục hồi sau crash với phục hồi sau hỏng thiết bị hoặc mất dữ liệu.
6. Hiểu backup vật lý, backup logic, WAL archiving và point-in-time recovery (PITR).
7. Đọc các mục tiêu RPO/RTO và liên hệ chúng với chiến lược backup/restore.
8. Nhận diện những nguyên nhân gây mất dữ liệu và các bước kiểm thử khôi phục.
9. Biết vì sao bản sao lưu chưa được thử restore chưa thể được xem là phương án phục hồi đã được xác minh.

## 2. Dữ liệu trong bộ nhớ và dữ liệu trên lưu trữ bền vững

DBMS không nhất thiết ghi mọi thay đổi của một hàng trực tiếp xuống tệp dữ liệu ngay khi câu lệnh SQL hoàn tất. Để đạt hiệu năng, nó thường dùng bộ nhớ đệm (*buffer cache* hoặc *buffer pool*) chứa các trang dữ liệu đang được đọc và sửa đổi.

### 2.1. Page là đơn vị quản lý dữ liệu

Database thường chia dữ liệu thành các **page/block** có kích thước do DBMS quy định. Một page có thể chứa nhiều hàng hoặc một phần cấu trúc dữ liệu. Khi ứng dụng đọc một hàng, DBMS có thể phải đọc page chứa hàng đó vào bộ nhớ.

Ví dụ khái niệm:

```text
Tệp dữ liệu trên đĩa
+----------------------+
| Page 1               |
| Page 2               |
| Page 3               |
| ...                  |
+----------------------+
          |
          | Đọc page
          v
Buffer cache trong RAM
+----------------------+
| Page 1 (clean)       |
| Page 2 (dirty)       |
| Page 3 (clean)       |
+----------------------+
```

Một page được đọc vào cache nhưng chưa bị sửa có thể được xem là *clean*. Khi DBMS thay đổi nội dung page trong bộ nhớ, page đó trở thành **dirty page** (trang bẩn), nghĩa là bản trong RAM khác bản đã ghi ở vùng lưu trữ dữ liệu chính.

### 2.2. Dirty page không đồng nghĩa dữ liệu đã mất

Ví dụ transaction cập nhật trạng thái đơn từ `PENDING` sang `PAID`. DBMS có thể sửa page tương ứng trong buffer cache và đánh dấu page là dirty. Tại thời điểm đó, bản trên tệp dữ liệu có thể vẫn chứa `PENDING`.

Điều này không tự động có nghĩa transaction commit không bền vững. DBMS có thể đã ghi log cần thiết xuống thiết bị bền vững trước khi xác nhận commit, nhờ đó có thể tái tạo thay đổi sau crash.

### 2.3. Hai loại dữ liệu cần phân biệt

- **Data page:** trang dữ liệu/index chứa trạng thái cấu trúc của database.
- **Transaction log/WAL:** chuỗi bản ghi mô tả những thay đổi cần thiết để phục hồi hoặc sao chép trạng thái.

Dữ liệu page có thể được ghi muộn hơn thời điểm transaction commit. Log là thành phần quan trọng bảo đảm khả năng phục hồi trong khoảng thời gian đó.

## 3. Write-ahead logging (WAL): ghi log trước dữ liệu

**Write-ahead logging (WAL)** là nguyên tắc yêu cầu thông tin log cần thiết phải được ghi bền vững trước khi các trang dữ liệu chứa thay đổi tương ứng được ghi xuống nơi lưu trữ chính.

Trong PostgreSQL, WAL (Write-Ahead Log) ghi lại các thông tin cần thiết để khôi phục database sau sự cố và hỗ trợ replication/archiving.

### 3.1. Trình tự khái niệm

Một luồng cập nhật có thể được hiểu như sau:

1. Transaction thay đổi một page trong buffer cache.
2. DBMS tạo các bản ghi WAL mô tả thay đổi.
3. Khi cần xác nhận commit, WAL cần thiết được flush tới lưu trữ bền vững theo chế độ commit đã cấu hình.
4. DBMS có thể trả xác nhận commit cho client.
5. Dirty data page có thể được ghi xuống tệp dữ liệu sau đó, chẳng hạn bởi background writer hoặc checkpoint.

```mermaid
sequenceDiagram
    participant App as Ứng dụng
    participant DB as DBMS
    participant RAM as Buffer cache
    participant WAL as WAL trên lưu trữ
    participant Data as Data files
    App->>DB: UPDATE / COMMIT
    DB->>RAM: Sửa page, đánh dấu dirty
    DB->>WAL: Ghi bản ghi WAL
    WAL-->>DB: WAL được flush theo cấu hình
    DB-->>App: Xác nhận COMMIT
    Note over DB,Data: Ghi data page có thể diễn ra sau
    DB->>Data: Flush dirty pages
```

Sơ đồ minh họa nguyên tắc chung, không mô tả mọi chi tiết nội bộ của từng DBMS hoặc mọi chế độ commit.

### 3.2. Vì sao phải ghi log trước?

Giả sử DBMS ghi data page xuống đĩa trước khi WAL chứa thay đổi tương ứng được lưu bền vững. Nếu mất điện đúng lúc đó, database có thể chứa page mới nhưng log cần thiết để phục hồi lại chưa có. DBMS sẽ thiếu thông tin để xác định hoặc tái tạo trạng thái đúng.

WAL đảo thứ tự rủi ro: log được bảo đảm trước; page dữ liệu có thể ghi sau. Nếu crash trước khi page mới được ghi, recovery có thể phát lại log để tái tạo thay đổi.

### 3.3. WAL và xác nhận commit

Khi DBMS xác nhận commit theo chế độ durability được cấu hình, log cần thiết cho transaction đã được flush theo bảo đảm của hệ thống. Điều này cho phép transaction đã commit tồn tại sau crash ngay cả khi một số dirty page chưa được ghi xuống data files.

Các cấu hình như synchronous commit, synchronous replication và chính sách flush có thể thay đổi phạm vi xác nhận. Không nên giả định mọi hệ thống đều dùng cùng một cấu hình hoặc mọi loại lưu trữ đều có cùng bảo đảm khi mất điện.

### 3.4. WAL không phải bản sao lưu độc lập

WAL chứa thông tin phục hồi theo định dạng của DBMS, nhưng bản thân một đoạn WAL không thay thế bản sao lưu cơ sở. Nếu mất toàn bộ data files và không có base backup phù hợp, chỉ có log không nhất thiết đủ để tái tạo database.

Muốn phục hồi sau mất thiết bị, thường cần:
- Một bản sao lưu nền (*base backup*) hợp lệ.
- Các WAL segment liên tục cần thiết sau điểm bắt đầu của backup.
- Metadata/cấu hình để DBMS biết cách phát lại log.
- Hạ tầng lưu trữ và quy trình restore đã được kiểm thử.

## 4. Checkpoint là gì?

**Checkpoint** là một mốc phục hồi mà DBMS ghi nhận sau khi thực hiện công việc đồng bộ các dirty page liên quan xuống lưu trữ bền vững và ghi checkpoint record vào log theo cơ chế của sản phẩm.

Trong PostgreSQL, checkpoint:
- Ghi các buffer bẩn cần thiết ra các tệp dữ liệu.
- Ghi một checkpoint record vào WAL.
- Xác định vị trí WAL từ đó recovery cần bắt đầu redo theo metadata checkpoint.
- Hỗ trợ quản lý vòng đời WAL vì những đoạn log cũ có thể không còn cần cho crash recovery cục bộ sau khi các điều kiện liên quan đã được đáp ứng (dù có thể vẫn cần cho archive/replication/backup).

Checkpoint là **mốc nội bộ phục hồi**, không phải thao tác xuất dữ liệu thành một bản backup độc lập.

### 4.1. Minh họa một chu kỳ checkpoint

```text
Thời gian ---------------------------------------------------->

WAL:  [records ... R1 ... R2 ... R3 ... CHECKPOINT C1 ... R4 ...]
Data: [page cũ]     [dirty pages được flush tới trạng thái C1]
                         |
                         +-- Checkpoint C1 ghi nhận mốc recovery
```

Khi xảy ra crash sau C1, DBMS có thể dùng checkpoint gần nhất phù hợp để xác định điểm bắt đầu cần đọc/phát lại WAL, thay vì luôn phải quét toàn bộ lịch sử từ lúc database được tạo.

### 4.2. Checkpoint không nhất thiết dừng toàn bộ ứng dụng

Nhiều DBMS thực hiện checkpoint trong khi vẫn cho phép transaction tiếp tục. Quá trình ghi page và checkpoint được phối hợp với WAL, buffer management và concurrency control.

Một checkpoint có thể tạo thêm I/O, nhưng DBMS thường điều tiết việc ghi để tránh dồn toàn bộ công việc vào một thời điểm. Chi tiết phụ thuộc hệ thống, cấu hình và tải.

### 4.3. Checkpoint khác commit

| Khái niệm | Phạm vi | Ý nghĩa |
|---|---|---|
| COMMIT | Một transaction | Xác nhận thay đổi transaction |
| ROLLBACK | Một transaction | Hủy thay đổi chưa commit trong transaction |
| CHECKPOINT | Trạng thái phục hồi của DBMS | Đồng bộ page và ghi mốc phục hồi |
| BACKUP | Một tập dữ liệu được sao lưu | Tạo bản copy có thể dùng cho restore |
| REPLICATION | Nhiều bản database/stream thay đổi | Duy trì bản sao ở node khác theo cơ chế replication |

Một transaction commit không có nghĩa checkpoint được chạy ngay sau đó. Một checkpoint cũng không có nghĩa mọi transaction đang mở đã commit.

## 5. Vì sao checkpoint cần thiết cho crash recovery?

Nếu không có checkpoint, DBMS có thể phải đọc và xử lý một đoạn WAL rất dài để tìm điểm cần phục hồi. Checkpoint tạo mốc để thu hẹp phạm vi log cần kiểm tra.

### 5.1. Recovery bắt đầu từ checkpoint phù hợp

Sau khi phát hiện database shutdown không sạch, DBMS có thể:
1. Đọc metadata/control information để xác định trạng thái shutdown và checkpoint phù hợp.
2. Tìm vị trí redo bắt đầu được ghi trong checkpoint.
3. Đọc WAL từ vị trí cần thiết.
4. Phát lại các thay đổi cần thiết lên data files/buffer.
5. Khôi phục database về trạng thái nhất quán để có thể mở lại phục vụ truy cập.

Trong PostgreSQL, cơ chế recovery dựa vào WAL và checkpoint; nó không nên được mô tả đơn giản như “đọc tất cả giao dịch từ đầu rồi undo từng transaction” theo mô hình chung của một số hệ thống khác.

### 5.2. Transaction chưa commit thì sao?

Một transaction có thể đã ghi WAL và sửa page trước khi crash nhưng chưa commit. Sau khi recovery hoàn tất, các thay đổi của transaction chưa commit không được xem là dữ liệu đã commit để ứng dụng đọc như trạng thái hợp lệ.

Cơ chế MVCC và thông tin trạng thái transaction của DBMS xác định phiên bản nào có hiệu lực. Không nên nhầm “WAL chứa bản ghi của transaction” với “transaction đó chắc chắn đã commit”.

### 5.3. Checkpoint không loại bỏ nhu cầu WAL

Một checkpoint không làm WAL trở nên vô dụng. Sau checkpoint vẫn có các thay đổi mới; nếu crash xảy ra, DBMS cần WAL sau mốc checkpoint để phục hồi các thay đổi chưa được ghi vào data files.

### 5.4. Full-page writes và page bị ghi dở

Một sự cố mất điện có thể xảy ra khi một page đang được ghi, khiến page trên thiết bị chỉ chứa một phần nội dung mới. Đây là rủi ro *torn page* hoặc partial-page write.

PostgreSQL có cơ chế full-page writes trong WAL để bảo vệ việc phục hồi page ở những thời điểm cần thiết, chẳng hạn ghi ảnh đầy đủ của page ở lần sửa đầu tiên sau checkpoint theo cấu hình liên quan. Cơ chế này giúp phục hồi page nếu việc ghi page bị gián đoạn.

Chi tiết triển khai, chi phí WAL và cấu hình cần được đọc theo phiên bản DBMS. Tắt cơ chế bảo vệ liên quan mà không hiểu rủi ro có thể làm giảm khả năng phục hồi sau crash.

## 6. Checkpoint quá thường xuyên hoặc quá thưa

Checkpoint có chi phí I/O. Cấu hình không phù hợp có thể làm tăng độ trễ ghi, áp lực lưu trữ hoặc thời gian recovery.

### 6.1. Checkpoint quá thường xuyên

Nếu checkpoint xảy ra quá dày:
- DBMS có thể phải flush dirty page thường xuyên.
- Tạo áp lực I/O và cạnh tranh tài nguyên với truy vấn.
- Tăng hoạt động ghi data files.
- Có thể gây biến động latency khi tải ghi lớn.
- Tăng số lần xử lý checkpoint và công việc liên quan.

Checkpoint quá thường xuyên không nhất thiết luôn làm hệ thống chậm; kết quả phụ thuộc tốc độ ghi, cache, storage và cách DBMS điều tiết.

### 6.2. Checkpoint quá thưa

Nếu checkpoint cách nhau quá lâu:
- WAL cần giữ cho crash recovery có thể dài hơn.
- Sau crash, recovery có thể phải replay một đoạn WAL dài hơn.
- Có thể làm tăng thời gian khởi động phục hồi.
- Dung lượng WAL cần thiết và áp lực lưu trữ có thể tăng, tùy cơ chế quản lý log.

Một khoảng checkpoint dài hơn có thể giảm tần suất flush nhưng làm tăng công việc recovery trong trường hợp crash.

### 6.3. Các tham số PostgreSQL thường gặp

Một số tham số liên quan:
- `checkpoint_timeout`: khoảng thời gian tối đa giữa các checkpoint tự động theo cấu hình.
- `max_wal_size`: ngưỡng WAL có thể góp phần kích hoạt checkpoint sớm khi đạt áp lực log.
- `checkpoint_completion_target`: mục tiêu trải đều công việc checkpoint trong khoảng thời gian cho phép.
- `checkpoint_warning`: cảnh báo về checkpoint quá thường xuyên theo cấu hình.

Tên, phạm vi và mặc định có thể thay đổi theo phiên bản. Cần đọc tài liệu đúng phiên bản PostgreSQL trước khi thay đổi.

Có thể quan sát cấu hình hiện tại:

```sql
SHOW checkpoint_timeout;
SHOW max_wal_size;
SHOW checkpoint_completion_target;
```

Không nên sao chép một bộ giá trị cấu hình từ blog rồi áp dụng cho mọi máy chủ. Hãy đo IOPS, latency, WAL generation rate, dung lượng, thời gian recovery và đặc điểm workload.

### 6.4. Lệnh CHECKPOINT thủ công

PostgreSQL có lệnh:

```sql
CHECKPOINT;
```

Lệnh này yêu cầu DBMS thực hiện checkpoint. Nó hữu ích trong một số quy trình vận hành/kiểm thử có chủ đích, nhưng không phải lệnh cần chạy thường xuyên sau mỗi transaction. Ép checkpoint liên tục có thể tạo tải I/O không cần thiết.

## 7. Crash recovery và media recovery

Hai tình huống phục hồi khác nhau cần được phân biệt.

### 7.1. Crash recovery: DBMS dừng không sạch

Ví dụ:
- Máy chủ mất điện.
- Tiến trình DBMS bị kill.
- Hệ điều hành reboot đột ngột.
- Container/VM bị dừng bất thường.

Nếu data files và log vẫn còn đọc được, DBMS thường tự chạy crash recovery khi khởi động:
1. Phát hiện shutdown không sạch.
2. Tìm checkpoint phù hợp.
3. Đọc và replay WAL cần thiết.
4. Hoàn tất quá trình phục hồi.
5. Mở database để phục vụ truy cập.

Đây là lý do WAL và checkpoint là thành phần cốt lõi của khả năng phục hồi sau crash.

### 7.2. Media recovery: thiết bị hoặc tệp dữ liệu bị mất/hỏng

Ví dụ:
- Ổ đĩa chứa data files hỏng.
- Tệp database bị xóa.
- Storage volume bị mất.
- File system bị hỏng không thể đọc.
- Một thao tác quản trị làm mất dữ liệu đã commit.

Trong tình huống này, DBMS không thể chỉ replay WAL trên những data files đã mất. Cần khôi phục từ backup và áp dụng log còn đầy đủ theo quy trình của sản phẩm.

### 7.3. Bảng so sánh

| Tiêu chí | Crash recovery | Media recovery |
|---|---|---|
| Nguyên nhân | Tiến trình/host dừng bất thường | Mất/hỏng thiết bị hoặc tệp dữ liệu |
| Data files | Thường vẫn còn | Có thể mất/hỏng |
| Cơ chế chính | WAL + checkpoint hiện có | Backup phù hợp + WAL/log cần thiết |
| Tự động khi khởi động | Thường có | Thường cần thao tác restore |
| Mục tiêu | Hoàn tất phục hồi sau crash | Tái tạo database từ bản sao lưu/log |
| Kiểm thử | Restart/crash test có kiểm soát | Restore từ backup vào môi trường riêng |

### 7.4. Logical error không giống crash

Nếu người dùng chạy:

```sql
DELETE FROM customers;
COMMIT;
```

và transaction đã commit, crash recovery sẽ bảo vệ tính nhất quán của trạng thái **đã commit**, tức là dữ liệu bị xóa vẫn là trạng thái hợp lệ theo lịch sử transaction. Crash recovery không tự biết người dùng “không có ý định” xóa toàn bộ khách hàng.

Để phục hồi thao tác xóa nhầm, thường cần backup và PITR tới thời điểm trước thao tác, hoặc quy trình khôi phục logic từ bản sao dữ liệu.

## 8. Backup: bản sao lưu phục vụ phục hồi

**Backup** là bản sao dữ liệu được tạo và lưu ở nơi có thể dùng để khôi phục khi database hoặc thiết bị chính gặp sự cố.

Một chiến lược backup phải xác định:
- Phạm vi dữ liệu cần bảo vệ.
- Tần suất backup.
- Thời gian lưu giữ.
- Nơi lưu bản backup.
- Mã hóa và quyền truy cập.
- Tính nhất quán của backup.
- Khả năng phục hồi và thời gian restore.
- Cách phối hợp backup với log để PITR.

### 8.1. Backup vật lý

Backup vật lý sao chép các tệp dữ liệu, cấu trúc lưu trữ và những thành phần cần thiết để khôi phục một database/cluster theo định dạng DBMS.

Với PostgreSQL, có thể tạo base backup bằng công cụ như `pg_basebackup` hoặc giải pháp backup vật lý phù hợp.

Đặc điểm:
- Phù hợp phục hồi toàn cluster hoặc phạm vi vật lý mà công cụ hỗ trợ.
- Có thể kết hợp WAL để PITR.
- Thường phụ thuộc phiên bản, kiến trúc và tương thích binary/storage.
- Có thể cần nhiều dung lượng và quy trình restore chuyên biệt.

### 8.2. Backup logic

Backup logic xuất các đối tượng và dữ liệu dưới dạng có thể tái tạo bằng SQL hoặc định dạng dump logic.

Ví dụ PostgreSQL:

```bash
pg_dump -Fc -d sales_db -f sales_db.dump
```

Khôi phục có thể dùng:

```bash
pg_restore -d sales_db_restore sales_db.dump
```

Backup logic hữu ích khi:
- Di chuyển dữ liệu giữa môi trường/phiên bản phù hợp.
- Chọn một database/schema/table cụ thể.
- Kiểm tra, xuất/nhập dữ liệu.
- Khôi phục đối tượng theo phạm vi logic.

Nhưng backup logic không thay thế đầy đủ base backup + WAL archive cho PITR toàn cluster. Nó thường không cho phép đơn giản “phát lại WAL tới một giây cụ thể” trên dump như với quy trình phục hồi vật lý.

### 8.3. Snapshot storage

Snapshot là ảnh chụp trạng thái volume hoặc storage tại một thời điểm theo khả năng của nền tảng. Snapshot có thể hữu ích cho backup nhanh, nhưng phải hiểu:
- Snapshot có nhất quán với database không?
- Có cần quiesce/freeze hoặc phối hợp backup mode không?
- WAL và data files có cùng trạng thái logic không?
- Snapshot được lưu ở cùng vùng lỗi hay đã sao chép ra nơi khác?
- Có thể restore và mở database thành công không?

Một snapshot chỉ được xem là backup đáng tin khi quy trình tạo và restore được thiết kế đúng với DBMS.

## 9. Point-in-time recovery (PITR)

**Point-in-time recovery (PITR)** cho phép phục hồi database về một thời điểm hoặc mục tiêu cụ thể trong lịch sử, thường bằng cách:
1. Khôi phục một base backup phù hợp.
2. Phát lại WAL đã lưu trữ từ thời điểm backup tới mục tiêu cần phục hồi.
3. Dừng recovery ở thời điểm/transaction/LSN được chọn theo khả năng DBMS.

Ví dụ, người vận hành phát hiện dữ liệu bị xóa nhầm lúc 14:35. Nếu có base backup và WAL liên tục đủ để phục hồi tới trước thời điểm đó, có thể dựng một bản database ở thời điểm 14:34:59 hoặc một mốc phù hợp khác.

### 9.1. Thành phần cần có

- Base backup hợp lệ.
- WAL archive đầy đủ từ mốc backup đến mục tiêu.
- Metadata/control information cần thiết.
- Cấu hình restore command và quyền đọc archive.
- Mục tiêu phục hồi được xác định rõ.
- Storage đủ dung lượng cho bản restore.
- Quy trình kiểm tra dữ liệu sau recovery.

Thiếu một WAL segment cần thiết có thể làm PITR không thể tiến tới mục tiêu đã chọn.

### 9.2. Sơ đồ PITR

```mermaid
flowchart LR
    A["Base backup tại T0"] --> B["Restore data files"]
    C["WAL archive T0 đến T3"] --> D["Replay WAL"]
    B --> D
    D --> E{"Đạt recovery target?"}
    E -->|Chưa| D
    E -->|Rồi| F["Mở database ở thời điểm mục tiêu"]
```

### 9.3. PITR không phải quay ngược database đang chạy

PITR thường dựng một database mới hoặc một bản khôi phục riêng từ backup và WAL. Nó không đơn giản đảo ngược các thay đổi trên primary đang chạy mà không ảnh hưởng hệ thống.

Quy trình vận hành thường:
1. Xác định thời điểm cần phục hồi.
2. Dựng môi trường restore riêng.
3. Phục hồi tới target.
4. Kiểm tra dữ liệu và tính toàn vẹn.
5. Quyết định trích xuất dữ liệu cần thiết hay chuyển dịch vụ sang bản khôi phục.
6. Thực hiện cutover theo kế hoạch và có phê duyệt vận hành phù hợp.

Nếu chỉ cần một số hàng bị xóa nhầm, có thể restore sang môi trường phụ rồi trích xuất dữ liệu cần thiết thay vì thay toàn bộ primary.

### 9.4. PITR cần đồng bộ thời gian và giám sát WAL

Khi chọn target time, cần hiểu:
- Múi giờ và timestamp trong log.
- Đồng hồ máy chủ và sai lệch thời gian.
- Thời điểm transaction commit, không chỉ lúc người dùng nhấn nút.
- Tần suất archive WAL và độ trễ archive.
- WAL segment bị thiếu hoặc archive command thất bại.

Không nên chọn target time chỉ dựa vào thời gian hiển thị trên trình duyệt nếu không biết nó tương ứng với timestamp nào trong DBMS.

## 10. RPO và RTO: hai mục tiêu phục hồi

Hai chỉ số thường dùng để diễn đạt yêu cầu phục hồi:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, đo theo khoảng thời gian hoặc phạm vi dữ liệu.
- **RTO (Recovery Time Objective):** thời gian tối đa mục tiêu để khôi phục dịch vụ về trạng thái hoạt động chấp nhận được.

Ví dụ một hệ thống báo cáo nội bộ có thể chấp nhận:
- RPO 1 giờ.
- RTO 4 giờ.

Một hệ thống xử lý đơn hàng hoặc thanh toán có thể cần RPO gần 0 và RTO thấp hơn nhiều, tùy mức độ quan trọng và chi phí.

### 10.1. Ví dụ minh họa

Giả sử backup gần nhất lúc 00:00, sự cố xảy ra 10:00:
- Nếu chỉ có backup hằng ngày, có thể mất các thay đổi sau 00:00.
- Nếu có WAL archive liên tục và đủ, PITR có thể phục hồi gần tới thời điểm sự cố hoặc một mốc ngay trước lỗi.
- Thời gian thực tế để restore, replay WAL, xác minh và chuyển dịch vụ quyết định RTO.

WAL archive không tự bảo đảm RPO=0 nếu có độ trễ hoặc khoảng trống archive. RPO phụ thuộc cách cấu hình và xác nhận log đã được lưu ở nơi độc lập.

### 10.2. RPO/RTO có chi phí

RPO thấp hơn thường đòi hỏi:
- Backup/WAL archive thường xuyên hơn.
- Replication đồng bộ hoặc cơ chế bảo vệ dữ liệu mạnh hơn.
- Storage bền vững và nhiều vùng lỗi.
- Giám sát và cảnh báo.
- Quy trình restore nhanh, tự động hóa và diễn tập.

RTO thấp hơn thường đòi hỏi:
- Backup có thể truy cập nhanh.
- Hạ tầng restore dự phòng.
- Runbook rõ ràng.
- Tự động hóa.
- Nhân sự trực và kiểm thử định kỳ.

Không nên đặt RPO/RTO chỉ bằng mong muốn. Cần đánh giá rủi ro, tổn thất kinh doanh và ngân sách.

## 11. Replication không phải backup

Replication duy trì một bản sao của dữ liệu trên node hoặc hệ thống khác. Nó có ích cho high availability, read scaling và disaster recovery, nhưng **không thay thế backup**.

### 11.1. Vì sao replica có thể sao chép cả lỗi logic?

Nếu người dùng xóa nhầm toàn bộ bảng và transaction commit, thay đổi đó có thể được replication sang replica. Khi đó cả primary và replica đều phản ánh thao tác xóa.

Tương tự:
- Ransomware hoặc lỗi ứng dụng sửa dữ liệu có thể lan sang replica.
- Một migration sai có thể được phát lại.
- Xóa dữ liệu theo nghiệp vụ có thể lan đến bản sao.

Backup có lịch sử lưu giữ cho phép khôi phục về thời điểm trước lỗi; replica thường phản ánh thay đổi hiện tại theo cơ chế replication.

### 11.2. Vai trò bổ sung

| Cơ chế | Mục tiêu chính | Rủi ro vẫn còn |
|---|---|---|
| Checkpoint + WAL local | Crash recovery | Mất/hỏng toàn bộ storage |
| Backup vật lý | Khôi phục data files/cluster | Backup quá cũ hoặc không restore được |
| WAL archive + PITR | Khôi phục tới mốc trong lịch sử | WAL thiếu/hỏng, target sai |
| Replication | Dự phòng/HA và bản sao gần hiện tại | Lỗi logic có thể lan sang replica |
| Snapshot | Khôi phục trạng thái storage theo mốc | Không nhất quán hoặc cùng vùng lỗi |
| Backup logic | Di chuyển/khôi phục đối tượng logic | Không thay thế toàn bộ PITR vật lý |

Một chiến lược tốt thường kết hợp backup, WAL archive, replication và restore drill theo yêu cầu kinh doanh.

## 12. Ví dụ PostgreSQL: quan sát và vận hành ở mức cơ bản

PostgreSQL là DBMS quan hệ dùng WAL, checkpoint và cơ chế phục hồi khi khởi động. Các ví dụ sau mang tính minh họa; tên tham số, view thống kê và quyền có thể thay đổi theo phiên bản.

### 12.1. Kiểm tra cấu hình checkpoint

```sql
SHOW checkpoint_timeout;
SHOW max_wal_size;
SHOW checkpoint_completion_target;
SHOW wal_level;
SHOW archive_mode;
SHOW archive_timeout;
```

Các giá trị này giúp người vận hành hiểu:
- Tần suất checkpoint.
- Ngưỡng WAL ảnh hưởng việc kích hoạt checkpoint.
- Cách trải đều checkpoint.
- Cấp độ WAL cần cho replication/logical decoding theo cấu hình.
- Có bật archiving hay không.

Không được giả định `archive_mode = on` nghĩa archive đang thành công liên tục; cần kiểm tra tiến trình và lỗi archive.

### 12.2. Kiểm tra trạng thái cluster và backup

Có thể dùng các công cụ PostgreSQL như:
- `pg_controldata` để xem thông tin control file/checkpoint/shutdown state ở cấp cluster, theo quyền và môi trường.
- `pg_stat_checkpointer` ở các phiên bản PostgreSQL hỗ trợ view này để quan sát thống kê checkpoint.
- Các view thống kê WAL/replication phù hợp với phiên bản.
- `pg_basebackup` để tạo base backup.
- `pg_verifybackup` để kiểm tra cấu trúc và checksum theo khả năng của backup được tạo.

Tên view/thống kê có thay đổi theo phiên bản; phải kiểm tra tài liệu đúng phiên bản, tránh copy truy vấn giám sát từ một bản PostgreSQL khác.

### 12.3. Tạo base backup với pg_basebackup

Ví dụ lệnh minh họa chạy từ máy có công cụ PostgreSQL và quyền phù hợp:

```bash
pg_basebackup \
  -h db-primary.example.internal \
  -U backup_user \
  -D /backups/base_2026_12_15 \
  -Fp \
  -Xs \
  -P
```

Ý nghĩa tổng quát:
- Kết nối tới server nguồn.
- Dùng role backup đã được cấp quyền.
- Ghi backup vào thư mục đích.
- Dùng định dạng directory/plain theo tùy chọn.
- Lấy WAL cần thiết theo chế độ streaming.
- Hiển thị tiến độ.

Đây là ví dụ cú pháp; cần cấu hình xác thực, quyền, dung lượng, bảo mật thông tin đăng nhập và chính sách lưu trữ trước khi dùng. Không đưa mật khẩu trực tiếp vào lịch sử shell.

### 12.4. WAL archiving

PostgreSQL có thể lưu trữ WAL segment đã hoàn tất bằng `archive_command` hoặc cơ chế tương ứng của nền tảng.

Một cấu hình có thể trông như:

```text
archive_mode = on
archive_command = '... copy WAL segment to durable archive ...'
```

Không dùng chuỗi placeholder trên làm cấu hình production. Lệnh thực tế phải:
- Sao chép segment đến vị trí bền vững, tốt nhất ở vùng lỗi độc lập.
- Không ghi đè nhầm archive đã tồn tại.
- Trả mã thành công chỉ khi lưu trữ thành công.
- Có giám sát dung lượng và lỗi.
- Được kiểm tra restore end-to-end.

Nếu archive command thất bại, WAL cần lưu có thể tích tụ trên máy chủ nguồn và làm tăng áp lực storage. Phải có cảnh báo khi archive lag hoặc dung lượng gần đầy.

### 12.5. Restore và recovery target

PostgreSQL có cơ chế khôi phục từ base backup và phát lại WAL, với các tham số recovery phù hợp như:
- `restore_command`.
- `recovery_target_time`.
- `recovery_target_lsn`.
- `recovery_target_action`.

Cấu hình chính xác phụ thuộc phiên bản và quy trình triển khai. Một môi trường PITR cần:
1. Dựng data directory từ backup.
2. Cung cấp các WAL segment cần thiết.
3. Cấu hình target và cơ chế recovery.
4. Khởi động PostgreSQL trong chế độ phục hồi.
5. Kiểm tra trạng thái recovery và dữ liệu.
6. Chỉ promote/cutover khi đã xác nhận đúng mục tiêu.

Không thử restore lần đầu trên primary production. Hãy dùng môi trường tách biệt và runbook đã được diễn tập.

## 13. Backup và restore có tính nhất quán

Một bản backup chỉ có ích nếu có thể restore thành công và dữ liệu sau restore nhất quán.

### 13.1. Backup khi database vẫn đang hoạt động

Nhiều DBMS hỗ trợ backup online bằng cơ chế phối hợp snapshot, log hoặc backup mode. Điều đó không có nghĩa chỉ cần copy tùy tiện từng tệp khi server đang chạy là có một backup hợp lệ.

Đối với PostgreSQL, `pg_basebackup` phối hợp với cơ chế backup của server và WAL để tạo bản backup vật lý có thể phục hồi theo quy trình được hỗ trợ.

### 13.2. Kiểm tra tính toàn vẹn backup

Các bước kiểm tra có thể gồm:
- File backup đầy đủ và không bị truncate.
- Checksum/manifest đúng.
- WAL liên quan hiện diện.
- Backup metadata/label có sẵn.
- Phiên bản DBMS tương thích.
- Role, extension, tablespace và cấu hình cần thiết đã được ghi nhận.
- Restore thử vào môi trường độc lập.
- Chạy kiểm tra schema, constraint và các truy vấn nghiệp vụ sau restore.

Một job báo “backup thành công” chưa chứng minh toàn bộ quy trình phục hồi đã thành công.

### 13.3. Lưu backup ở vùng lỗi độc lập

Nếu backup nằm cùng ổ đĩa vật lý, cùng tài khoản cloud hoặc cùng vùng lỗi với primary, một sự cố có thể làm mất cả hai. Cần xem xét:
- Tài khoản/quyền tách biệt.
- Storage riêng hoặc region khác theo yêu cầu.
- Mã hóa khi truyền và khi lưu.
- Immutable/object lock hoặc chính sách chống xóa.
- Retention và lifecycle.
- Quyền xóa backup hạn chế.
- Kiểm tra restore định kỳ.

## 14. Các kiểu sự cố và cách lựa chọn phục hồi

| Sự cố | Ví dụ | Hướng xử lý thường cân nhắc |
|---|---|---|
| DB process crash | Tiến trình bị kill | Khởi động lại và để crash recovery chạy |
| OS/power failure | Máy chủ mất điện | Crash recovery với WAL/checkpoint, kiểm tra storage |
| Data file corruption | Page hoặc file bị hỏng | Đánh giá mức hỏng, backup/PITR hoặc cơ chế sửa chữa DBMS |
| Disk/volume loss | Mất thiết bị chứa data files | Restore backup vật lý và WAL |
| Accidental DELETE/UPDATE | Xóa nhầm dữ liệu đã commit | PITR tới trước lỗi hoặc restore riêng rồi trích xuất |
| Ransomware | Tệp database/backup bị mã hóa | Bản backup độc lập, immutable, khôi phục môi trường sạch |
| Region failure | Mất trung tâm dữ liệu | DR site/replica/backup theo RPO-RTO |
| WAL archive gap | Thiếu một đoạn WAL cần thiết | Tìm bản archive khác hoặc chấp nhận target phục hồi sớm hơn |
| Backup hỏng | Restore thất bại | Dùng bản backup khác, sửa pipeline và kiểm tra định kỳ |

Không có một lệnh “recovery” dùng được cho mọi sự cố. Trước tiên phải xác định **phạm vi mất dữ liệu**, trạng thái storage, backup/WAL còn lại và mục tiêu nghiệp vụ.

## 15. RPO, RTO và thiết kế chiến lược backup

### 15.1. RPO: có thể mất bao nhiêu dữ liệu?

RPO trả lời: nếu sự cố xảy ra, tổ chức chấp nhận mất tối đa dữ liệu của khoảng thời gian nào?

Ví dụ:
- RPO 24 giờ: backup hằng ngày có thể gần đạt nếu lịch và restore phù hợp, nhưng không đảm bảo nếu backup thất bại.
- RPO 1 giờ: có thể cần backup thường xuyên hơn và WAL archive liên tục.
- RPO gần 0: có thể cần replication đồng bộ hoặc cơ chế ghi bền vững mạnh hơn, nhưng vẫn phải phân tích phạm vi sự cố và cam kết thực tế.

### 15.2. RTO: mất bao lâu để hoạt động trở lại?

RTO tính cả:
- Phát hiện và phân loại sự cố.
- Chuẩn bị hạ tầng.
- Lấy backup.
- Restore data files.
- Replay WAL.
- Kiểm tra dữ liệu.
- Chuyển ứng dụng sang hệ thống khôi phục.
- Xác minh các dịch vụ phụ thuộc.

Một base backup rất lớn nhưng mất 12 giờ để tải và restore có thể không đáp ứng RTO 1 giờ.

### 15.3. Ma trận ví dụ

| Hệ thống | RPO mục tiêu minh họa | RTO mục tiêu minh họa | Hướng cân nhắc |
|---|---:|---:|---|
| Kho báo cáo nội bộ | 24 giờ | 1 ngày | Backup định kỳ, restore test |
| CRM vận hành | 1 giờ | 4 giờ | Backup thường xuyên + WAL archive |
| Đơn hàng trực tuyến | 5 phút | 1 giờ | WAL archive/replication và DR plan |
| Sổ cái tài chính | Gần 0 theo yêu cầu đã phê duyệt | Rất thấp | Durability/replication mạnh, backup độc lập, kiểm soát nghiệp vụ |

Các con số là ví dụ để hiểu khái niệm, không phải khuyến nghị áp dụng trực tiếp. RPO/RTO phải được chủ hệ thống, nghiệp vụ, bảo mật và vận hành phê duyệt.

## 16. Runbook phục hồi tổng quan

Một runbook nên mô tả ai làm gì, trong điều kiện nào và kiểm tra thành công bằng cách nào.

### 16.1. Khi database crash nhưng data files còn nguyên

1. Xác định nguyên nhân dừng và trạng thái storage.
2. Kiểm tra log DBMS và hệ điều hành.
3. Đảm bảo không có hai instance cùng mở một data directory.
4. Khởi động DBMS theo quy trình bình thường.
5. Theo dõi crash recovery/WAL replay.
6. Xác nhận database sẵn sàng.
7. Kiểm tra các bảng/chỉ tiêu quan trọng.
8. Xác minh replication, backup và WAL archive đã tiếp tục.
9. Ghi nhận thời gian phục hồi và nguyên nhân gốc.

Không xóa WAL hoặc sửa control file thủ công chỉ vì database chưa khởi động ngay. Có thể làm mất dữ liệu cần cho recovery.

### 16.2. Khi mất data volume

1. Cô lập thiết bị/hạ tầng hỏng.
2. Xác định backup mới nhất có thể sử dụng.
3. Xác định WAL archive liên tục tới target.
4. Chuẩn bị môi trường khôi phục riêng.
5. Restore base backup.
6. Cấu hình replay WAL và recovery target.
7. Chạy recovery.
8. Xác minh schema, constraint và dữ liệu nghiệp vụ.
9. Quyết định cutover hoặc trích xuất dữ liệu.
10. Kiểm tra backup/replication sau khi dịch vụ hoạt động.

### 16.3. Khi phát hiện xóa nhầm

1. Dừng hoặc hạn chế các thao tác có thể ghi đè/lan rộng lỗi nếu phù hợp.
2. Xác định thời điểm transaction gây lỗi đã commit.
3. Bảo toàn log và bằng chứng liên quan.
4. Restore sang môi trường riêng tới thời điểm ngay trước lỗi.
5. Trích xuất các hàng/bảng cần khôi phục.
6. Đối chiếu khóa, FK và các thay đổi hợp lệ phát sinh sau đó.
7. Nạp lại dữ liệu theo transaction có kiểm soát.
8. Kiểm thử ứng dụng và đối soát.
9. Ghi nhận nguyên nhân và biện pháp ngăn tái diễn.

Không nên PITR toàn bộ primary về quá khứ nếu các giao dịch hợp lệ sau thời điểm đó cần được giữ lại; có thể restore sang môi trường phụ để lấy dữ liệu chọn lọc.

## 17. Diễn tập restore và kiểm tra khả năng phục hồi

**Backup chưa được restore thử là một giả định chưa được xác minh.**

Một kế hoạch backup cần có restore drill:
- Chọn bản backup thực tế.
- Khôi phục vào môi trường cách ly.
- Replay WAL nếu cần.
- Đo thời gian hoàn thành.
- Kiểm tra dữ liệu, schema và constraint.
- Kiểm tra ứng dụng kết nối và đọc/ghi ở môi trường test.
- Đối chiếu RPO/RTO mục tiêu với kết quả.
- Ghi lại lỗi, thời gian, người thực hiện và biện pháp sửa.

### 17.1. Kiểm tra định kỳ

Có thể lên lịch:
- Kiểm tra file backup và manifest.
- Kiểm tra checksum.
- Kiểm tra archive WAL không bị gián đoạn.
- Restore một bản backup theo lịch.
- Thử PITR đến một target cụ thể.
- Kiểm tra dung lượng backup/archive.
- Kiểm tra quyền và khóa mã hóa.
- Diễn tập failover/failback nếu có replication/DR.

### 17.2. Đo thời gian thực tế

RTO không nên chỉ là một con số trong tài liệu. Hãy đo:
- Thời gian phát hiện.
- Thời gian quyết định.
- Thời gian cấp hạ tầng.
- Thời gian tải/restore backup.
- Thời gian replay WAL.
- Thời gian xác minh.
- Thời gian chuyển ứng dụng.

Nếu restore test mất 6 giờ nhưng RTO đặt 1 giờ, kiến trúc và quy trình hiện tại chưa đáp ứng yêu cầu.

## 18. Những hiểu lầm thường gặp

**“Checkpoint là backup.”** Không. Checkpoint là mốc phục hồi nội bộ, không tạo bản copy độc lập của database.

**“Transaction commit nghĩa là data page đã được ghi ngay xuống data file.”** Không nhất thiết. WAL cần được flush theo bảo đảm commit; dirty page có thể được ghi sau.

**“Nếu data page chưa ghi thì transaction đã commit có thể mất.”** Theo cơ chế WAL và durability được cấu hình đúng, log đã lưu bền vững cho phép phục hồi thay đổi đã commit sau crash.

**“Rollback sẽ xóa mọi dấu vết của transaction khỏi mọi cấu trúc.”** Không. Sequence và một số trạng thái quản trị/log có semantics riêng; rollback bảng không có nghĩa mọi đối tượng DB đều quay về nguyên trạng.

**“Checkpoint càng thường xuyên càng tốt.”** Không. Quá dày có thể tạo I/O; quá thưa có thể làm recovery dài hơn. Cần đo workload và cấu hình.

**“Checkpoint dừng toàn bộ giao dịch.”** Không nhất thiết. Nhiều DBMS thực hiện checkpoint trong khi workload tiếp tục, với cơ chế đồng bộ phù hợp.

**“WAL là bản backup đầy đủ.”** Không. PITR thường cần base backup và WAL liên tục; log đơn lẻ không thay thế data files.

**“Crash recovery và phục hồi khi mất ổ đĩa là cùng một việc.”** Không. Crash recovery thường dùng data files còn tồn tại và WAL; media recovery cần restore từ backup cùng log.

**“Replica thay thế được backup.”** Không. Lỗi logic có thể được replication sang replica. Backup lịch sử độc lập mới giúp quay về trước lỗi.

**“Backup báo thành công là chắc chắn restore được.”** Không. Phải kiểm tra tính đầy đủ, WAL, quyền, cấu hình và diễn tập restore.

**“PITR sửa trực tiếp database hiện tại về quá khứ mà không mất giao dịch sau đó.”** Không. Thường cần dựng bản restore riêng rồi quyết định trích xuất dữ liệu hoặc cutover; giao dịch sau target có thể không nằm trong bản phục hồi.

**“RPO bằng 0 chỉ cần bật WAL archive.”** Không. Cần xem độ trễ archive, durability, replication, vùng lỗi và các tình huống mất log chưa được lưu.

**“RTO là thời gian chạy lệnh restore.”** Không. RTO gồm phát hiện, chuẩn bị, restore, replay, xác minh và đưa dịch vụ trở lại.

**“Có backup lâu năm là đủ.”** Không. Cần retention, bảo vệ chống xóa/mã hóa, kiểm tra khả năng đọc và restore định kỳ.

## 19. Bài tập thực hành

### Bài 1. Phân biệt dirty page và WAL

Một transaction cập nhật đơn hàng. Page trong buffer cache đã đổi nhưng data file chưa ghi. WAL đã được flush trước commit. Nếu máy chủ crash, DBMS dựa vào đâu để phục hồi?

*Đáp án:* WAL đã lưu bền vững cho phép DBMS replay thay đổi cần thiết trong crash recovery. Dirty page chưa ghi không đồng nghĩa transaction commit bị mất.

### Bài 2. Checkpoint và commit

Một transaction commit lúc 10:05. Checkpoint gần nhất hoàn tất lúc 10:00. Có bắt buộc checkpoint mới phải chạy ngay lúc 10:05 không?

*Đáp án:* Không. Commit và checkpoint là hai hoạt động khác nhau; WAL bảo vệ thay đổi đã commit, data page có thể được flush ở checkpoint hoặc bởi cơ chế ghi nền sau đó.

### Bài 3. Vì sao cần WAL trước data page?

Nếu DBMS ghi data page mới xuống storage trước khi WAL tương ứng được lưu bền vững, rủi ro gì khi mất điện?

*Đáp án:* Page có thể phản ánh thay đổi nhưng log cần thiết để phục hồi chưa có; DBMS thiếu thông tin để khôi phục trạng thái nhất quán.

### Bài 4. Transaction chưa commit

WAL có bản ghi cho một transaction nhưng transaction chưa commit trước crash. Có thể coi dữ liệu đó là thay đổi đã xác nhận không?

*Đáp án:* Không. WAL chứa bản ghi không đồng nghĩa transaction đã commit. Recovery và transaction status xác định thay đổi chưa commit không được hiển thị như dữ liệu hợp lệ đã commit.

### Bài 5. Checkpoint quá dày

Một server ghi dữ liệu lớn và checkpoint xảy ra liên tục. Những chỉ số nào cần quan sát?

*Gợi ý đáp án:* IOPS, write latency, checkpoint duration, WAL generation, buffer writes, throughput, query latency và thời gian recovery. Điều chỉnh theo workload chứ không chỉ tăng timeout tùy ý.

### Bài 6. Checkpoint quá thưa

Một hệ thống giảm tần suất checkpoint để giảm I/O nhưng sau crash mất nhiều thời gian recovery hơn. Giải thích.

*Đáp án:* Mốc checkpoint xa hơn có thể khiến DBMS phải replay một đoạn WAL dài hơn. Giảm chi phí checkpoint có thể đánh đổi thời gian crash recovery.

### Bài 7. Crash hay media recovery?

DBMS process bị kill nhưng data files vẫn còn. Cơ chế nào thường được chạy khi khởi động?

*Đáp án:* Crash recovery dùng checkpoint và WAL hiện có. Nếu data files bị mất/hỏng, cần media recovery từ backup và log.

### Bài 8. Xóa nhầm dữ liệu đã commit

Người dùng xóa bảng khách hàng và commit. Khởi động lại DBMS có tự đưa bảng về trước khi xóa không?

*Đáp án:* Không. Crash recovery giữ trạng thái transaction đã commit. Muốn phục hồi thao tác logic cần PITR hoặc restore bản sao riêng rồi trích xuất dữ liệu.

### Bài 9. Replication và lỗi logic

Một DELETE nhầm được commit trên primary và phát sang replica. Replica có còn bản ghi đã xóa không?

*Đáp án:* Thường không, vì replica áp dụng thay đổi được replication. Cần backup/PITR độc lập để khôi phục về trước lỗi.

### Bài 10. PITR cần gì?

Ngoài WAL archive, PITR vật lý thường cần thành phần nào?

*Đáp án:* Base backup hợp lệ, WAL liên tục từ điểm backup tới target, metadata/cấu hình restore và môi trường đủ tài nguyên.

### Bài 11. RPO và RTO

Một hệ thống có RPO 15 phút, RTO 2 giờ. Hai mục tiêu này mô tả điều gì?

*Đáp án:* RPO là lượng dữ liệu tối đa có thể chấp nhận mất tương đương 15 phút; RTO là thời gian mục tiêu để dịch vụ hoạt động lại trong 2 giờ.

### Bài 12. Backup logic hay vật lý?

Cần chuyển một schema cụ thể sang môi trường khác và cần chọn một số bảng. Loại backup nào có thể thuận lợi?

*Đáp án:* Backup logic như pg_dump có thể phù hợp vì chọn database/schema/table và tái tạo đối tượng logic. Cần kiểm tra version, extension và dependency.

### Bài 13. Backup thành công nhưng restore lỗi

Một job backup kết thúc với mã 0 nhưng restore test không mở được database. Có thể kết luận hệ thống có backup tin cậy không?

*Đáp án:* Không. Phải tìm nguyên nhân, sửa pipeline và xác minh restore thành công; bản backup chưa được khôi phục kiểm chứng chưa đáp ứng yêu cầu.

### Bài 14. WAL archive bị thiếu một segment

Base backup và nhiều WAL segment đã có nhưng thiếu một segment ở giữa target. Có chắc PITR tới thời điểm sau segment thiếu được không?

*Đáp án:* Không. Nếu segment đó cần để phát lại liên tục, recovery không thể đi qua khoảng trống đó; có thể phải chọn target sớm hơn hoặc tìm bản segment còn thiếu.

### Bài 15. Restore để lấy lại vài hàng

Một người xóa nhầm 20 khách hàng nhưng sau đó hệ thống có nhiều đơn hàng hợp lệ mới. Có nhất thiết phải thay primary bằng bản PITR cũ không?

*Đáp án:* Không. Có thể restore sang môi trường phụ tới trước lỗi, trích xuất 20 khách hàng, kiểm tra FK/đơn hàng và nạp lại có kiểm soát để giữ các giao dịch hợp lệ sau đó.

### Bài 16. Full-page writes

Tại sao WAL có thể ghi ảnh page đầy đủ sau checkpoint?

*Đáp án:* Giúp phục hồi page nếu sự cố xảy ra khi page được ghi dở/torn page, theo cơ chế full-page writes của PostgreSQL.

### Bài 17. Kiểm tra RTO thực tế

Runbook ghi RTO 1 giờ nhưng restore backup mất 3 giờ. Hệ thống có đạt mục tiêu không?

*Đáp án:* Không. Phải đo toàn bộ quy trình và điều chỉnh kiến trúc/backup/compute hoặc RTO được phê duyệt.

### Bài 18. Snapshot có phải backup hợp lệ?

Một snapshot storage được tạo khi database đang hoạt động. Có thể mặc nhiên dùng snapshot đó để restore không?

*Đáp án:* Không. Cần biết snapshot có nhất quán với DBMS hay không, WAL/control metadata có đủ không và phải thực hiện restore test.

### Bài 19. Checkpoint thủ công

Có nên chạy `CHECKPOINT` sau mỗi transaction để chắc chắn dữ liệu an toàn hơn không?

*Đáp án:* Không. Commit durability được bảo vệ bằng WAL theo cấu hình; checkpoint có chi phí I/O và không cần chạy sau mỗi transaction.

### Bài 20. Lập kế hoạch phục hồi

Một hệ thống có primary, asynchronous replica, backup hằng ngày và WAL archive mỗi 15 phút. Hãy nêu ít nhất ba câu hỏi cần trả lời trước khi cam kết RPO/RTO.

*Gợi ý đáp án:* Archive có liên tục và độ trễ thực tế bao nhiêu? Backup có restore được và mất bao lâu? Replica lag bao nhiêu, có ở vùng lỗi độc lập không? WAL có được lưu an toàn? Có diễn tập PITR/cutover không? Ai xử lý và xác minh dữ liệu? RPO/RTO phải dựa trên đo đạc và tình huống sự cố được xác định.

## 20. Checklist thiết kế checkpoint và phục hồi

- [ ] Đã hiểu DBMS dùng buffer cache và dirty pages ra sao.
- [ ] Đã hiểu nguyên tắc WAL: log cần thiết phải bền vững trước data page tương ứng.
- [ ] Đã phân biệt commit, checkpoint, backup và replication.
- [ ] Có cấu hình checkpoint phù hợp workload và storage.
- [ ] Đã theo dõi WAL generation, archive lag, checkpoint duration và dung lượng.
- [ ] Có backup vật lý/logic đúng mục tiêu.
- [ ] Base backup và WAL archive được lưu ở vùng lỗi độc lập.
- [ ] WAL archive có kiểm tra tính liên tục và cảnh báo thất bại.
- [ ] Có RPO/RTO được chủ nghiệp vụ phê duyệt.
- [ ] Có runbook crash recovery và media recovery riêng.
- [ ] Có PITR target và cách xác định timestamp/LSN rõ ràng.
- [ ] Có quy trình restore riêng trước khi cutover primary.
- [ ] Backup có checksum/manifest và được kiểm tra.
- [ ] Có restore drill định kỳ và đo thời gian thực tế.
- [ ] Có giám sát replication lag nhưng không xem replica là backup.
- [ ] Có quy trình phục hồi xóa nhầm và trích xuất dữ liệu chọn lọc.
- [ ] Có quyền, mã hóa, retention và bảo vệ backup chống xóa.
- [ ] Không xóa WAL hoặc chỉnh control/data files thủ công khi chưa có runbook.
- [ ] Có log/correlation để truy vết sự cố và ghi nhận kết quả phục hồi.

## 21. Ghi nhớ

- **Buffer cache** giữ page trong RAM; page đã sửa trở thành dirty page và có thể chưa được ghi xuống data files.
- **WAL** ghi thông tin phục hồi; nguyên tắc write-ahead yêu cầu log cần thiết phải được lưu bền vững trước khi data page tương ứng được ghi.
- **Checkpoint** đồng bộ các dirty page cần thiết và ghi mốc phục hồi, giúp giới hạn phạm vi WAL cần replay sau crash.
- **Commit khác checkpoint**: commit xác nhận một transaction; checkpoint là hoạt động quản lý trạng thái phục hồi của DBMS.
- **Crash recovery** thường dùng data files còn tồn tại cùng checkpoint/WAL; **media recovery** cần backup và log khi data files bị mất/hỏng.
- **Backup không đồng nghĩa replication**; lỗi logic đã commit có thể lan sang replica.
- **PITR** thường cần base backup và WAL liên tục để phục hồi tới một mốc lịch sử.
- **RPO** nói về lượng dữ liệu có thể chấp nhận mất; **RTO** nói về thời gian mục tiêu để khôi phục dịch vụ.
- **Restore test là bắt buộc về mặt vận hành**: backup chưa được phục hồi thử chưa được xác minh là dùng được.
- **Chiến lược phục hồi là sự kết hợp** của checkpoint, WAL, backup, archive, replication, giám sát, runbook và diễn tập.

Checkpoint giúp DBMS phục hồi sau crash hiệu quả hơn; backup và WAL archive giúp người vận hành phục hồi khi dữ liệu bị mất hoặc cần quay lại một thời điểm trước đó. Một hệ thống đáng tin cậy phải biết rõ **đã lưu gì, có thể phục hồi tới đâu, mất tối đa bao nhiêu dữ liệu, mất bao lâu để hoạt động lại và đã kiểm chứng quy trình đó bằng restore thực tế hay chưa**.
