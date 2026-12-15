# Nhật ký ghi trước (WAL), xác nhận giao dịch và khả năng phục hồi

Một ứng dụng ngân hàng báo **“Chuyển tiền thành công”** sau khi khách chuyển 2.000.000 đồng. Vài mili giây sau, máy chủ mất điện. Khi khởi động lại, hệ thống phải bảo đảm giao dịch đã được xác nhận vẫn tồn tại đầy đủ: tài khoản nguồn đã trừ tiền, tài khoản đích đã nhận tiền và sổ giao dịch có bản ghi tương ứng.

Một cửa hàng trực tuyến cũng cần câu trả lời chắc chắn cho câu hỏi tương tự: khi DBMS trả về thành công sau lệnh `COMMIT`, điều gì đã được ghi xuống thiết bị lưu trữ? Các trang dữ liệu của bảng đã được ghi hết chưa? Nếu máy chủ dừng đột ngột giữa lúc ghi, DBMS khôi phục bằng cách nào?

Một cơ chế quan trọng để trả lời những câu hỏi này là **Write-Ahead Logging (WAL, nhật ký ghi trước)**. DBMS ghi lại thông tin cần thiết để phục hồi vào nhật ký trước khi ghi các trang dữ liệu tương ứng xuống tệp dữ liệu. Khi transaction commit, hệ thống phải bảo đảm phần nhật ký cần thiết cho việc phục hồi đã đạt mức bền vững theo cấu hình và hợp đồng xác nhận của DBMS.

Bài học thuộc chương **Lưu trữ dữ liệu** của module `DATABASE_FUNDAMENTALS`. Nội dung đi từ quy tắc ghi trước, vòng đời commit, checkpoint và crash recovery đến fsync, group commit, sao lưu, phục hồi theo thời điểm và khác biệt giữa PostgreSQL, MySQL InnoDB, SQL Server, SQLite và Oracle.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích WAL và nguyên tắc **ghi nhật ký trước khi ghi trang dữ liệu**.
- Phân biệt buffer trong bộ nhớ, trang dữ liệu, bản ghi WAL, commit record và checkpoint.
- Mô tả điều kiện để DBMS xác nhận một transaction đã commit và ý nghĩa của tính bền vững (durability).
- Giải thích crash recovery, redo, undo, transaction log và vì sao dữ liệu chưa commit không được xem là giao dịch thành công.
- Phân biệt WAL/redo log với undo log, binary log, transaction log, archive log và bản sao lưu.
- Nhận diện vai trò của fsync/flush, cache hệ điều hành, bộ điều khiển lưu trữ và cấu hình độ bền.
- Hiểu group commit, đồng bộ sao chép và giới hạn của xác nhận giao dịch.
- Giải thích checkpoint, WAL archiving và Point-in-Time Recovery (PITR).
- So sánh cách các DBMS phổ biến triển khai nhật ký và phục hồi.
- Xây dựng quy trình giám sát dung lượng log, kiểm thử sự cố, sao lưu và phục hồi.

## 2. WAL là gì và vì sao cần ghi nhật ký trước?

### 2.1. Trang dữ liệu không nhất thiết được ghi ngay khi UPDATE

Khi ứng dụng chạy:

```sql
UPDATE accounts
SET balance = balance - 2000000
WHERE account_id = 10;
```

DBMS thường không cần ghi ngay toàn bộ trang dữ liệu của bảng xuống thiết bị lưu trữ trước khi trả kết quả câu lệnh. Nó có thể:

1. Đọc trang dữ liệu vào bộ nhớ.
2. Thay đổi bản ghi trong buffer cache.
3. Đánh dấu trang là **dirty page** (trang đã thay đổi nhưng chưa được ghi xuống tệp dữ liệu).
4. Ghi thông tin phục hồi vào log theo cơ chế của engine.
5. Ghi các trang dữ liệu xuống thiết bị ở thời điểm phù hợp, chẳng hạn khi checkpoint hoặc khi cần giải phóng buffer.

Cách tổ chức này giảm I/O ngẫu nhiên và cho phép DBMS gom nhiều thay đổi. Nhưng nếu máy chủ mất điện trước khi dirty page được ghi xuống, DBMS vẫn phải có đủ thông tin để phục hồi các transaction đã commit.

### 2.2. Quy tắc Write-Ahead

Nguyên tắc cốt lõi:

> **Bản ghi nhật ký mô tả một thay đổi phải được ghi bền vững trước khi trang dữ liệu chứa thay đổi đó được phép ghi xuống bộ lưu trữ bền vững.**

Đây là **write-ahead rule**. Nhật ký chứa thông tin để DBMS có thể phát lại (redo) hoặc xử lý thay đổi sau sự cố.

Một trang dữ liệu có thể chưa được ghi, nhưng nhật ký tương ứng đã được flush. Nếu máy chủ gặp sự cố, DBMS dùng nhật ký để tái tạo trạng thái đã commit.

```mermaid
flowchart TD
    A["Ứng dụng gửi UPDATE"] --> B["DBMS sửa trang trong buffer cache"]
    B --> C["Tạo bản ghi WAL / transaction log"]
    C --> D["Flush log đến LSN cần thiết"]
    D --> E["Có thể xác nhận COMMIT theo cấu hình"]
    B --> F["Dirty page chờ ghi"]
    F --> G["Checkpoint / background writer"]
    G --> H["Ghi trang dữ liệu xuống storage"]
    H --> I["WAL cũ chỉ tái sử dụng khi không còn cần cho recovery/replication"]
```

Sơ đồ mô tả luồng khái quát. Thứ tự cụ thể, thời điểm flush và cách tổ chức buffer phụ thuộc DBMS.

### 2.3. WAL thường ghi gì?

Nhật ký có thể chứa thông tin như:

- Transaction ID hoặc định danh thao tác.
- Vị trí thay đổi trong trang/tệp dữ liệu.
- Thông tin trước/sau hoặc dạng mô tả thao tác đủ để phục hồi.
- Commit/abort record.
- Thông tin cấu trúc và thay đổi metadata.
- Sequence/LSN để xác định thứ tự và vị trí nhật ký.

Không phải DBMS nào cũng ghi đúng cùng một dạng bản ghi. Có engine ghi log theo thay đổi vật lý của trang; có engine kết hợp thông tin logic và vật lý; có hệ thống dùng thêm undo log hoặc journal.

**WAL không nhất thiết là bản sao đầy đủ của mọi hàng sau mỗi câu UPDATE.** Nó là định dạng nhật ký phục vụ các mục tiêu cụ thể của engine.

## 3. Từ câu lệnh đến COMMIT: transaction đi qua những bước nào?

Giả sử transaction chuyển tiền:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 2000000
WHERE account_id = 10
  AND balance >= 2000000;

UPDATE accounts
SET balance = balance + 2000000
WHERE account_id = 20;

INSERT INTO transfers (
    transfer_id, from_account_id, to_account_id, amount, status
)
VALUES (
    7001, 10, 20, 2000000, 'COMPLETED'
);

COMMIT;
```

Đoạn SQL là ví dụ khái niệm; ứng dụng cần kiểm tra số hàng bị trừ ở tài khoản nguồn, xác nhận tài khoản đích tồn tại, dùng định danh giao dịch duy nhất và bảo đảm cả ba thay đổi thuộc cùng transaction.

### 3.1. Vòng đời khái quát

1. **BEGIN:** DBMS tạo/ngữ cảnh transaction và theo dõi thay đổi.
2. **Đọc/ghi:** các trang liên quan được đọc, sửa trong buffer; engine tạo log records cần thiết.
3. **COMMIT:** DBMS ghi commit record vào nhật ký.
4. **Flush:** log được ghi bền vững đến vị trí cần thiết theo chính sách durability.
5. **ACK:** DBMS/driver trả xác nhận commit cho client.
6. **Checkpoint/background write:** các dirty page được ghi dần xuống tệp dữ liệu.
7. **Recycle/truncate/archive:** phần log chỉ được tái sử dụng hoặc thu hồi khi không còn cần cho crash recovery, backup, replication hay các mục đích khác.

Điểm mấu chốt: **COMMIT được xác nhận không nhất thiết có nghĩa mọi trang dữ liệu đã được ghi xuống tệp dữ liệu**. Với WAL, nhật ký bền vững có thể đủ để phục hồi các thay đổi đã commit sau crash.

### 3.2. Commit record và LSN

Nhiều DBMS dùng một vị trí tuần tự trong log để định danh tiến độ. Trong PostgreSQL, vị trí đó gọi là **LSN (Log Sequence Number)**. Một transaction commit có thể được gắn với vị trí WAL tương ứng.

Có thể hình dung:

```text
LSN 1000: transaction bắt đầu thay đổi
LSN 1040: cập nhật tài khoản nguồn
LSN 1080: cập nhật tài khoản đích
LSN 1120: ghi transfer
LSN 1160: commit record
              |
              +-- WAL được flush đến vị trí cần thiết
              +-- DBMS có thể xác nhận commit theo cấu hình
```

LSN là khái niệm về vị trí trong nhật ký; định dạng và cách quan sát khác nhau giữa DBMS. **Không dùng LSN như số thứ tự transaction toàn cục giữa các máy chủ độc lập.**

## 4. COMMIT thành công có nghĩa gì?

### 4.1. Atomicity và durability là hai thuộc tính liên quan nhưng khác nhau

ACID gồm:

- **Atomicity:** các thay đổi thuộc transaction được xử lý như một đơn vị; nếu transaction thất bại trước khi commit, DBMS không để một phần thay đổi trở thành kết quả đã xác nhận.
- **Consistency:** transaction hợp lệ đưa dữ liệu từ trạng thái thỏa quy tắc sang trạng thái thỏa quy tắc.
- **Isolation:** các transaction đồng thời được phối hợp theo mức cô lập đã chọn.
- **Durability:** thay đổi đã commit được bảo toàn qua sự cố theo hợp đồng durability của DBMS và cấu hình lưu trữ.

WAL hỗ trợ đặc biệt cho **durability và recovery**, đồng thời kết hợp với các cơ chế khác để bảo vệ atomicity.

### 4.2. Sau khi nhận xác nhận commit, điều gì được kỳ vọng?

Với cấu hình durability cục bộ đầy đủ, khi DBMS báo commit thành công, nhật ký cần thiết của transaction đã được flush đến một lớp lưu trữ mà DBMS tin là bền vững. Sau khi máy chủ khởi động lại, crash recovery có thể phục hồi transaction đó dù các data page chưa được ghi hết.

Tuy nhiên, phải đọc hợp đồng theo cấu hình thực tế:

- Có tùy chọn cho phép xác nhận commit trước khi log được flush hay không?
- Thiết bị có thực sự tôn trọng lệnh flush không?
- Có cache phần cứng được bảo vệ khi mất điện không?
- Có yêu cầu xác nhận trên replica không?
- Ứng dụng nhận được xác nhận từ DBMS hay từ proxy/driver đã tự trả kết quả?

**“Commit thành công” chỉ có ý nghĩa trong phạm vi cam kết của DBMS và hạ tầng được cấu hình.**

### 4.3. COMMIT ACK không đồng nghĩa đã sao lưu

Một commit bền vững trên máy chủ chính không tự tạo ra backup độc lập. Nếu ổ đĩa bị hỏng hoàn toàn, dữ liệu và log cùng nằm trên ổ đó có thể mất.

- **Durability cục bộ:** bảo toàn commit qua crash theo khả năng của storage.
- **Replication:** truyền dữ liệu/log sang máy khác để có bản sao vận hành.
- **Backup:** tạo bản sao phục vụ khôi phục khi mất dữ liệu hoặc cần quay về thời điểm trước.
- **Archive log/WAL archive:** giữ chuỗi nhật ký để phục hồi hoặc phát lại tới thời điểm mong muốn.

Các cơ chế này bổ sung nhau.

## 5. Flush, fsync và lớp lưu trữ bền vững

### 5.1. Dữ liệu qua nhiều lớp trước khi nằm trên thiết bị

Một yêu cầu ghi có thể đi qua:

```mermaid
flowchart TD
    A["DBMS buffer / WAL buffer"] --> B["System call write"]
    B --> C["OS page cache"]
    C --> D["Filesystem / block layer"]
    D --> E["Storage controller / device cache"]
    E --> F["SSD / HDD / persistent media"]
```

Khi ứng dụng gọi `write`, dữ liệu có thể mới được chép vào cache của hệ điều hành. Để yêu cầu lưu trữ bền vững, DBMS cần cơ chế flush như `fsync`, `fdatasync` hoặc phương thức tương ứng trên nền tảng.

Lệnh flush yêu cầu các lớp bên dưới đẩy dữ liệu xuống vùng lưu trữ được coi là ổn định. Nhưng **nếu firmware, controller hoặc thiết bị báo hoàn tất sai**, DBMS không thể tự bảo đảm dữ liệu vật lý còn tồn tại sau khi mất điện.

### 5.2. fsync là gì?

`fsync` là lời gọi hệ điều hành yêu cầu đồng bộ các thay đổi của tệp tới thiết bị lưu trữ theo hợp đồng của hệ điều hành/filesystem. DBMS sử dụng fsync hoặc phương thức tương đương để thực thi durability.

Các rủi ro cần hiểu:

- Thiết bị có volatile write cache không được bảo vệ khi mất điện.
- Controller có thể báo hoàn tất trước khi dữ liệu thật sự bền vững nếu cấu hình/phần cứng sai.
- Một số filesystem hoặc môi trường ảo hóa có hành vi flush khác nhau.
- Network storage cần bảo đảm flush semantics end-to-end.
- Lỗi I/O khi flush phải được giám sát; không được bỏ qua và vẫn tuyên bố durability đầy đủ.

### 5.3. Đừng tắt fsync để “tăng tốc” production

Một số DBMS cho phép cấu hình giảm hoặc tắt đồng bộ ghi. Điều này có thể tăng tốc nhưng tạo ra cửa sổ mất dữ liệu hoặc nguy cơ hỏng dữ liệu khi hệ điều hành/thiết bị gặp sự cố.

Ví dụ PostgreSQL:

```sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
```

`fsync = off` làm giảm bảo đảm an toàn khi hệ thống crash; **không nên tắt trong production** chỉ để cải thiện benchmark. Nếu cần thử nghiệm tốc độ, dùng môi trường có thể tái tạo và ghi rõ dữ liệu không có bảo đảm durability như production.

`full_page_writes` trong PostgreSQL giúp bảo vệ trước một số trường hợp torn page sau checkpoint bằng cách ghi full page image trong WAL ở những thời điểm phù hợp. Đây là một cơ chế bổ trợ, không thay thế fsync hoặc backup.

## 6. Crash recovery: DBMS làm gì sau khi máy chủ dừng đột ngột?

### 6.1. Vì sao phải phục hồi?

Giả sử DBMS đã sửa một số trang trong buffer nhưng chưa ghi hết xuống data file. Máy chủ mất điện. Khi khởi động lại, tệp dữ liệu có thể chứa:

- Một số thay đổi của transaction đã commit.
- Một số trang chưa được cập nhật.
- Các trang được ghi ở những thời điểm khác nhau.
- Thay đổi của transaction chưa commit nhưng đã ghi xuống data page.

DBMS cần tái dựng trạng thái hợp lệ theo nhật ký và cơ chế transaction.

### 6.2. Redo và undo

Hai thuật ngữ phổ biến:

- **Redo:** phát lại thay đổi cần thiết để đưa dữ liệu về trạng thái tương ứng với log đã ghi.
- **Undo:** loại bỏ/hoàn tác thay đổi của transaction chưa commit theo cơ chế của engine.

Một số kiến trúc recovery còn phân tích log, xác định transaction đang hoạt động tại thời điểm crash, rồi thực hiện redo/undo theo quy tắc. Thuật toán ARIES là một mô hình nổi tiếng gồm các pha Analysis, Redo và Undo; không phải mọi DBMS đều triển khai ARIES nguyên dạng.

### 6.3. Phục hồi không có nghĩa phát lại mọi câu SQL của ứng dụng

DBMS không đơn giản đọc lại request HTTP hoặc chạy lại toàn bộ câu SQL theo thứ tự ứng dụng. Nhật ký chứa thông tin ở mức phù hợp với engine để khôi phục cấu trúc và trạng thái transaction.

Ví dụ:

```text
Trước crash:
  T1: cập nhật A
  T1: commit
  T2: cập nhật B
  T2: chưa commit
  Máy chủ crash

Sau recovery:
  T1: thay đổi đã commit được bảo toàn (redo nếu cần)
  T2: thay đổi chưa commit không trở thành kết quả đã xác nhận
```

Cách thực hiện chi tiết khác nhau: InnoDB có redo và undo; SQL Server dùng transaction log để redo/undo; PostgreSQL phát lại WAL và dùng thông tin transaction/MVCC để xác định khả năng hiển thị; SQLite phục hồi theo rollback journal hoặc WAL mode; Oracle dùng redo và undo.

### 6.4. Không phải mọi engine đều có một file “undo log” giống nhau

WAL là nguyên tắc ghi nhật ký trước, nhưng recovery architecture khác nhau. Một số engine có undo log tách biệt; một số ghi đủ thông tin vào transaction log và sử dụng cơ chế khác; một số dùng journal để khôi phục.

Vì vậy, khi học khái niệm redo/undo, hãy phân biệt:

- **Mục tiêu chung:** sau crash, giữ transaction đã commit và loại bỏ tác động không commit theo hợp đồng.
- **Cơ chế cụ thể:** định dạng log, undo record, page version, transaction status, journal và thuật toán recovery của từng DBMS.

## 7. Checkpoint: rút ngắn công việc phục hồi

### 7.1. Checkpoint là gì?

Trong khi DBMS chạy, WAL có thể tiếp tục tăng. Nếu mỗi lần crash phải phát lại nhật ký từ đầu lịch sử, thời gian phục hồi sẽ rất dài.

**Checkpoint** là một mốc mà DBMS ghi nhận tiến độ đồng bộ dữ liệu/log, đồng thời bảo đảm các trang cần thiết trước mốc đó được xử lý theo quy tắc của engine. Sau checkpoint, recovery thường có thể bắt đầu từ một vị trí gần hơn thay vì quét toàn bộ log từ khi database được tạo.

Một checkpoint không nhất thiết ghi mọi trang của database trong một khoảnh khắc duy nhất. Nhiều engine thực hiện checkpoint theo tiến trình và chính sách riêng.

### 7.2. Checkpoint và WAL có quan hệ thế nào?

- WAL ghi thay đổi theo thứ tự log.
- Dirty page được ghi xuống data file dần.
- Checkpoint xác nhận tiến độ và mốc recovery.
- Phần log cũ chỉ có thể tái sử dụng khi không còn cần cho recovery, replication, backup, logical decoding hoặc mục đích khác.

Checkpoint quá thường xuyên có thể làm tăng I/O và gây tải ghi. Checkpoint quá thưa có thể khiến lượng log cần xử lý sau crash lớn hơn và yêu cầu giữ nhiều WAL hơn.

### 7.3. Checkpoint không phải backup

Checkpoint không tạo bản sao độc lập của database. Nếu data file bị xóa hoặc thiết bị hỏng, checkpoint không thể thay thế backup.

Trong PostgreSQL, có thể quan sát checkpoint qua thống kê và cấu hình; không nên chạy lệnh checkpoint thủ công liên tục chỉ vì thấy WAL tăng. Hãy để cơ chế tự động hoạt động theo thiết kế và điều chỉnh dựa trên số liệu.

## 8. Group commit: nhiều transaction cùng chia sẻ một lần flush

### 8.1. Vì sao flush log có thể tốn thời gian?

Flush tới thiết bị lưu trữ thường có độ trễ cao hơn nhiều thao tác CPU hoặc ghi vào bộ nhớ. Nếu mỗi transaction phải chờ một lần flush riêng, tốc độ commit có thể bị giới hạn bởi latency của thiết bị.

**Group commit** cho phép nhiều transaction có commit record gần nhau được gom vào cùng một lần flush log. Sau khi log được flush tới vị trí đủ bao phủ các transaction đó, DBMS có thể xác nhận cho nhiều transaction.

```mermaid
sequenceDiagram
    participant T1 as Transaction 1
    participant T2 as Transaction 2
    participant T3 as Transaction 3
    participant L as WAL / Log
    T1->>L: Append commit record
    T2->>L: Append commit record
    T3->>L: Append commit record
    L->>L: Một lần flush bao phủ nhiều commit
    L-->>T1: Commit acknowledged
    L-->>T2: Commit acknowledged
    L-->>T3: Commit acknowledged
```

Đây là hình minh họa nguyên tắc. Thứ tự nhận ACK, nhóm transaction và ngưỡng flush tùy engine.

### 8.2. Group commit không làm mất tính bền vững nếu được cấu hình đúng

Các transaction trong nhóm vẫn cần có commit record bền vững theo hợp đồng. Group commit giảm số lần flush cần thiết trên mỗi transaction, không có nghĩa DBMS bỏ qua durability.

Đánh đổi có thể gồm:

- Tăng throughput commit.
- Có thể thêm một khoảng chờ ngắn để gom nhóm.
- Độ trễ commit phụ thuộc tải và chính sách flush.
- Hành vi thay đổi khi synchronous commit hoặc replication được cấu hình khác.

### 8.3. Tăng tốc commit không chỉ bằng cách giảm durability

Khi commit chậm, hãy xem:

- WAL/log storage có latency cao không?
- Có nhiều transaction quá ngắn gây nhiều commit không?
- Có group commit hoạt động hiệu quả không?
- Transaction có giữ khóa lâu không?
- Có yêu cầu synchronous replication không?
- Thiết bị có đủ IOPS và cache được bảo vệ không?

Không vội tắt fsync hoặc giảm bảo đảm commit để cải thiện số liệu benchmark.

## 9. WAL, redo log, undo log và binary log khác nhau thế nào?

Tên gọi gần nhau nhưng mục đích có thể khác.

| Thành phần | Mục đích thường gặp | Có thay thế backup không? |
|---|---|---|
| **WAL** | Nhật ký thay đổi theo thứ tự, phục vụ crash recovery và các tính năng liên quan. | Không. |
| **Redo log** | Thông tin để phát lại thay đổi đã ghi, thường là thành phần recovery. | Không. |
| **Undo log** | Thông tin để hoàn tác thay đổi chưa commit hoặc hỗ trợ consistent read, tùy engine. | Không. |
| **Binary log (MySQL)** | Ghi các sự kiện thay đổi logic/row phục vụ replication và point-in-time recovery cùng backup. | Không đứng riêng như backup đầy đủ. |
| **Transaction log (SQL Server)** | Nhật ký giao dịch phục vụ recovery, rollback, backup log và các tính năng liên quan. | Không. |
| **Archive log (Oracle)** | Bản lưu các redo log đã đầy trong ARCHIVELOG mode, phục vụ recovery/backup/standby. | Không. |
| **Rollback journal/WAL file (SQLite)** | Cơ chế journal để bảo vệ transaction và phục hồi tùy journal mode. | Không. |

### 9.1. MySQL: redo log và binary log không phải cùng một thứ

InnoDB dùng **redo log** để phục hồi trạng thái engine sau crash. MySQL **binary log** ghi các sự kiện thay đổi theo định dạng được chọn, thường phục vụ replication và PITR.

Một transaction có thể liên quan tới cả hai hệ thống log. Cấu hình flush redo và đồng bộ binary log có ảnh hưởng khác nhau tới durability và khả năng khôi phục/replication. Không được nhìn thấy binlog rồi kết luận redo log không cần thiết, hoặc ngược lại.

### 9.2. Undo log không phải nhật ký redo

Trong InnoDB, undo log hỗ trợ rollback transaction và consistent read/MVCC. Nó không phải một bản backup và cũng không đơn giản là bản ghi duy nhất để phục hồi mọi thay đổi sau crash. Redo log và undo log có vai trò phối hợp nhưng khác nhau.

### 9.3. SQL Server transaction log

SQL Server ghi transaction log theo thứ tự log. Recovery dùng log để redo/undo theo trạng thái transaction. **Log backup** trong recovery model phù hợp giúp duy trì log chain để phục hồi tới thời điểm mong muốn. Tệp `.ldf` không phải bản sao dữ liệu độc lập.

## 10. PostgreSQL: WAL và xác nhận commit

PostgreSQL là ví dụ rõ ràng về kiến trúc WAL.

### 10.1. Luồng WAL khái quát

- Thay đổi dữ liệu tạo WAL records.
- WAL được ghi trong các segment dưới thư mục `pg_wal`.
- Khi commit, DBMS cần flush WAL đến vị trí cần thiết theo `synchronous_commit`.
- Data pages có thể được ghi xuống sau đó bởi background writer/checkpointer.
- Sau crash, PostgreSQL phát lại WAL từ điểm recovery thích hợp.

**Không chỉnh sửa hoặc xóa thủ công file trong `pg_wal`**. DBMS quản lý vòng đời segment; xóa nhầm có thể khiến database không khởi động hoặc không phục hồi được.

### 10.2. Kiểm tra cấu hình liên quan

```sql
-- PostgreSQL: xem một số cấu hình WAL/durability.
SHOW fsync;
SHOW synchronous_commit;
SHOW wal_level;
SHOW full_page_writes;
SHOW max_wal_size;
SHOW checkpoint_timeout;
```

Ý nghĩa khái quát:

- `fsync`: có đồng bộ các thay đổi tới lưu trữ bền vững theo cơ chế hệ thống hay không.
- `synchronous_commit`: thời điểm xác nhận commit liên quan đến flush WAL cục bộ và/hoặc xác nhận replica theo chế độ.
- `wal_level`: mức thông tin WAL phục vụ các tính năng như replication/logical decoding.
- `full_page_writes`: ghi full page image trong các điều kiện cần để hỗ trợ phục hồi sau torn page.
- `max_wal_size`, `checkpoint_timeout`: tham gia điều khiển checkpoint và lượng WAL; không phải hard cap tuyệt đối trong mọi tình huống.

### 10.3. synchronous_commit

PostgreSQL có các mức cấu hình như `off`, `local`, `remote_write`, `on`, `remote_apply` (tùy bối cảnh có synchronous standby).

- `on` thường yêu cầu WAL được flush cục bộ trước khi báo commit thành công; nếu synchronous standby được cấu hình, có thể còn chờ xác nhận theo quy tắc đồng bộ.
- `local` yêu cầu flush cục bộ nhưng không chờ xác nhận đồng bộ từ standby.
- `remote_write` và `remote_apply` liên quan mức xác nhận từ standby khác nhau.
- `off` cho phép báo commit trước khi WAL được flush bền vững; một số transaction gần nhất có thể mất khi máy chủ crash, dù database vẫn có thể phục hồi về trạng thái nhất quán.

Tên mức và tác động cụ thể cần đối chiếu phiên bản PostgreSQL, cấu hình standby và loại sự cố. **Không dùng `synchronous_commit = off` cho dữ liệu cần xác nhận bền vững tuyệt đối nếu chưa chấp nhận rõ cửa sổ mất dữ liệu.**

### 10.4. Quan sát vị trí WAL

Ví dụ các hàm quan sát trong PostgreSQL:

```sql
SELECT pg_current_wal_lsn();
SELECT pg_wal_lsn_diff(
    pg_current_wal_lsn(),
    '0/1000000'
);
```

Đây là ví dụ quan sát vị trí log; LSN mẫu cần được thay bằng vị trí hợp lệ trong môi trường. Các hàm thống kê và cột trong `pg_stat_wal`/view liên quan phụ thuộc phiên bản.

Không dùng phép trừ LSN giữa các cluster khác nhau để kết luận chúng đồng bộ. Khi so primary và standby, dùng các hàm/cột replication lag được thiết kế cho quan hệ đó.

## 11. MySQL InnoDB: redo, undo, doublewrite và binary log

### 11.1. Các thành phần

InnoDB thường phối hợp:

- **Buffer pool:** cache các trang dữ liệu trong bộ nhớ.
- **Redo log:** ghi thông tin cần cho crash recovery.
- **Undo log:** hỗ trợ rollback và consistent read.
- **Doublewrite buffer/feature:** giúp bảo vệ trước một số trường hợp ghi trang bị xé (torn page), theo cơ chế/phiên bản.
- **Binary log:** nhật ký thay đổi ở cấp MySQL, phục vụ replication và PITR.

### 11.2. innodb_flush_log_at_trx_commit

Có thể xem cấu hình:

```sql
SHOW VARIABLES LIKE 'innodb_flush_log_at_trx_commit';
SHOW VARIABLES LIKE 'sync_binlog';
```

Diễn giải phổ biến cho InnoDB:

| Giá trị `innodb_flush_log_at_trx_commit` | Hành vi khái quát | Đánh đổi |
|---:|---|---|
| `1` | Ghi và flush redo log tới lưu trữ ở mỗi commit (có thể group commit). | Bảo đảm durability cục bộ mạnh nhất theo thiết bị/OS. |
| `2` | Ghi log ở mỗi commit nhưng flush định kỳ, thường khoảng mỗi giây. | Có thể mất các transaction gần nhất khi OS/mất điện. |
| `0` | Ghi và flush định kỳ, thường khoảng mỗi giây. | Cửa sổ mất dữ liệu có thể lớn hơn; commit không chờ ghi redo như chế độ 1. |

Khoảng thời gian thực tế phụ thuộc phiên bản, lịch flush và sự cố. Không coi “mỗi giây” là một bảo đảm thời gian chính xác.

`sync_binlog` điều khiển đồng bộ binary log. Nếu cần durability và khả năng replication/PITR, phải đánh giá **cả redo log và binlog**, cùng cấu hình storage. Thiết lập một biến tốt không tự bảo đảm toàn bộ hệ thống log bền vững.

### 11.3. Không nhầm redo log với binlog

- Redo log phục vụ InnoDB crash recovery.
- Binary log phục vụ replication và phát lại sự kiện thay đổi ở cấp MySQL.
- Undo log hỗ trợ rollback và consistent read.
- Backup vật lý/logical cùng binlog được phối hợp cho chiến lược khôi phục.

Khi phục hồi tới thời điểm, cần bản backup phù hợp và chuỗi binlog liên tục từ thời điểm backup đến thời điểm mục tiêu.

## 12. SQL Server: transaction log và recovery model

SQL Server dùng transaction log để ghi lại thay đổi. Các thao tác ghi log có thứ tự, và commit phải được log bền vững theo durability setting trước khi được xác nhận trong chế độ thông thường.

### 12.1. Recovery model

Ba recovery model thường gặp:

| Recovery model | Đặc điểm | Khả năng khôi phục |
|---|---|---|
| `SIMPLE` | Log được quản lý/tái sử dụng theo checkpoint khi không còn cần. | Không hỗ trợ log backup để PITR như FULL. |
| `FULL` | Duy trì log chain và yêu cầu log backup định kỳ để kiểm soát tăng trưởng log. | Có thể phục hồi tới thời điểm trong chuỗi log nếu backup đầy đủ và chuỗi log liên tục. |
| `BULK_LOGGED` | Một số thao tác bulk được ghi log tối thiểu hơn theo điều kiện. | Có giới hạn với phục hồi tới một thời điểm nằm trong log backup có bulk operation. |

Chọn recovery model theo yêu cầu RPO/RTO và quy trình backup. Đặt `FULL` mà không thực hiện log backup phù hợp có thể khiến transaction log tăng liên tục.

### 12.2. Quan sát log

Một số truy vấn quản trị:

```sql
-- SQL Server: dung lượng transaction log đang sử dụng.
SELECT *
FROM sys.dm_db_log_space_usage;
```

Thông tin log backup, VLF, transaction dài và checkpoint cần xem bằng DMV/công cụ phù hợp phiên bản. Không dùng thao tác shrink log định kỳ như biện pháp thay thế cho kế hoạch backup và sizing.

### 12.3. Log backup không phải copy file .ldf

Trong recovery model FULL, log backup là một phần của chuỗi phục hồi. Chỉ sao chép file `.ldf` khi database đang chạy không phải chiến lược backup hợp lệ. Dùng cơ chế backup/restore được SQL Server hỗ trợ và kiểm tra log chain.

## 13. SQLite: rollback journal và WAL mode

SQLite là DBMS nhúng, có cách tổ chức khác với database server nhiều tiến trình.

### 13.1. Hai journal mode phổ biến

- **Rollback journal:** trước khi ghi trang database, SQLite lưu thông tin cần để khôi phục trang cũ trong journal. Khi transaction commit theo cơ chế này, journal được xử lý theo quy tắc để database ở trạng thái nhất quán.
- **WAL mode:** thay đổi được ghi vào file `-wal`; reader có thể tiếp tục đọc snapshot trong khi writer ghi WAL. Checkpoint chuyển nội dung WAL trở lại database file.

Bật WAL mode:

```sql
PRAGMA journal_mode = WAL;
PRAGMA synchronous = FULL;
PRAGMA journal_mode;
PRAGMA synchronous;
```

Các giá trị synchronous và ý nghĩa durability phụ thuộc journal mode, phiên bản và môi trường. `FULL` là lựa chọn thường dùng khi cần durability mạnh; `NORMAL` có thể cho hiệu năng tốt hơn trong WAL mode nhưng có thể mất các transaction gần nhất khi mất điện theo hợp đồng SQLite.

### 13.2. WAL mode không có nhiều writer đồng thời như database server

Trong WAL mode, nhiều reader có thể hoạt động cùng lúc với writer, nhưng SQLite vẫn chỉ có **một writer tại một thời điểm**. Nếu ứng dụng có nhiều luồng ghi, cần quản lý transaction, busy timeout và retry.

### 13.3. Checkpoint và backup

Checkpoint chuyển các frame đã commit từ WAL vào database file. Nếu WAL còn chứa dữ liệu chưa checkpoint, chỉ copy riêng file database chính khi database đang hoạt động có thể tạo ra bản sao không đầy đủ.

Dùng SQLite backup API hoặc công cụ backup phù hợp; không tự copy/tách file `-wal` và database trong lúc ghi rồi cho rằng đó là một backup nhất quán.

## 14. Oracle Database: redo, undo và archive log

Oracle dùng **redo log** để phục hồi thay đổi và **undo** để hỗ trợ rollback, read consistency và các chức năng liên quan.

- **Online redo log:** các nhóm redo log được LGWR ghi theo cơ chế của Oracle.
- **Archived redo log:** khi database ở ARCHIVELOG mode, các redo log đầy được lưu trữ để phục hồi và standby.
- **Undo tablespace:** giữ thông tin undo theo cơ chế quản lý của Oracle.
- **Checkpoint:** DBWR ghi các dirty buffer theo tiến độ, và checkpoint information giúp recovery.

Một database ở NOARCHIVELOG mode có khả năng phục hồi hạn chế hơn so với ARCHIVELOG khi cần phục hồi tới thời điểm sau backup. Cấu hình và vận hành archive destination, dung lượng, backup và standby phải được quản lý liên tục.

Không xóa archived redo log thủ công trước khi RMAN/backup policy xác nhận chúng không còn cần cho recovery hoặc standby. Dùng công cụ quản lý backup của Oracle để bảo đảm chuỗi log.

## 15. WAL archive, backup và Point-in-Time Recovery

### 15.1. WAL không phải backup đầy đủ

WAL thường chỉ mô tả thay đổi. Nếu mất data file mà không có bản backup cơ sở, chỉ có WAL không đủ để tái dựng toàn bộ database.

Một chiến lược PITR thường cần:

1. **Base backup** (bản backup nền) tại một thời điểm.
2. Chuỗi WAL/archive log liên tục bắt đầu từ vị trí cần thiết.
3. Metadata/cấu hình phù hợp để xác định cách phục hồi.
4. Đích khôi phục riêng, tránh ghi đè dữ liệu đang phục vụ khi chưa xác minh.
5. Kiểm thử phục hồi định kỳ.

### 15.2. Point-in-Time Recovery là gì?

PITR cho phép khôi phục database đến một thời điểm hoặc vị trí log trước khi một lỗi xảy ra.

Ví dụ: lúc 14:05 nhân viên chạy nhầm lệnh xóa dữ liệu; hệ thống phát hiện lúc 14:12. Có thể:

- Khôi phục base backup gần nhất vào một máy chủ/cluster phục hồi.
- Phát lại log liên tục đến một mốc ngay trước 14:05.
- Xác minh dữ liệu.
- Trích xuất hoặc chuyển đổi dữ liệu cần thiết về hệ thống phục vụ theo quy trình kiểm soát.

PITR không nhất thiết khôi phục một bảng duy nhất. Với PostgreSQL, quá trình PITR thường phục hồi cả cluster/database instance theo base backup và WAL; muốn lấy một bảng, có thể phục hồi sang môi trường riêng rồi xuất dữ liệu cần thiết.

### 15.3. Chuỗi WAL phải liên tục

Một WAL segment bị thiếu có thể khiến quá trình phát lại dừng trước thời điểm mong muốn. Cần:

- Lưu archive ở vị trí độc lập với máy chủ chính.
- Theo dõi lỗi archive và độ trễ.
- Giữ đủ dung lượng và retention.
- Bảo vệ quyền truy cập và tính toàn vẹn.
- Kiểm tra khả năng đọc lại log đã lưu.
- Không xóa log mà backup, standby hoặc PITR còn cần.

### 15.4. Ví dụ PostgreSQL về archive và backup

Các cấu hình liên quan:

```sql
SHOW archive_mode;
SHOW archive_command;
SHOW wal_level;
```

Có thể tạo base backup bằng công cụ `pg_basebackup` theo quy trình và quyền phù hợp. Việc cấu hình archive command, quyền thư mục, mã hóa, giám sát và retention phụ thuộc hạ tầng. **Không bật archive rồi cho rằng PITR đã hoàn tất**; phải có base backup hợp lệ và thử restore với chuỗi WAL thực tế.

## 16. Replication và ý nghĩa của xác nhận commit

### 16.1. Primary đã commit, replica có thể chưa nhận

Trong replication bất đồng bộ (asynchronous replication):

1. Primary ghi và flush log cục bộ.
2. Primary xác nhận commit cho ứng dụng.
3. Log được gửi tới replica sau đó.
4. Replica nhận, ghi và replay log theo tiến độ.

Nếu primary mất ngay sau bước 2 nhưng trước khi replica nhận đủ log, các transaction vừa xác nhận có thể chưa có trên replica. Failover sang replica đó có nguy cơ mất dữ liệu.

Đây là khác biệt giữa **durability cục bộ** và **durability trên nhiều nút**.

### 16.2. Synchronous replication

Synchronous replication có thể yêu cầu primary chờ replica xác nhận log đã nhận, ghi hoặc replay tới một mốc nhất định trước khi xác nhận commit. Mức xác nhận cụ thể khác nhau:

- Đã nhận vào bộ nhớ.
- Đã ghi/flush vào lưu trữ bền vững.
- Đã replay và có thể đọc theo snapshot.

Không phải mọi chế độ synchronous đều bảo đảm replica đã áp dụng transaction theo cùng một cách. Phải đọc đúng semantics của DBMS.

### 16.3. Replication không thay thế backup

Replication có thể sao chép cả lỗi logic:

- Lệnh `DELETE` nhầm có thể được phát lại sang replica.
- Ransomware hoặc lỗi ứng dụng có thể tác động tới mọi bản sao đang đồng bộ.
- Hỏng dữ liệu do thao tác quản trị có thể lan sang replica.

Backup độc lập, retention và PITR giúp quay về trạng thái trước lỗi. Cần có cả replication lẫn backup theo yêu cầu RPO/RTO.

## 17. Các tình huống sự cố và trạng thái dữ liệu kỳ vọng

| Thời điểm sự cố | Trạng thái cần hiểu | Hướng recovery |
|---|---|---|
| Trước khi transaction ghi WAL | Chưa có thay đổi bền vững từ thao tác đó. | Transaction chưa thể được xác nhận. |
| Sau khi WAL ghi một phần nhưng trước commit | Chưa có commit record bền vững. | DBMS phục hồi theo log và loại bỏ thay đổi chưa commit theo cơ chế engine. |
| Commit record đã tạo nhưng chưa flush | Chưa thể khẳng định durability cục bộ. | Sau crash, transaction có thể không tồn tại nếu commit record không bền vững. |
| Commit record đã flush, data page chưa ghi | Transaction đã commit theo cấu hình local durability. | Crash recovery redo từ WAL/log nếu cần. |
| Commit đã xác nhận, phản hồi client bị mất | Client không biết kết quả; DBMS có thể đã commit. | Tra cứu bằng operation/idempotency key; không tạo giao dịch mới mù quáng. |
| Checkpoint đang ghi trang | Một số trang có thể đã ghi, số khác chưa. | WAL/checkpoint metadata giúp phục hồi trạng thái nhất quán. |
| Primary commit nhưng async replica chưa nhận log | Primary có thể bền vững, replica có thể thiếu transaction mới. | Đánh giá replication lag và chính sách failover. |
| Data volume bị mất hoàn toàn | WAL trên cùng volume cũng có thể mất. | Khôi phục base backup và archive log từ nơi độc lập. |

Điểm quan trọng: **thời điểm ACK, thời điểm flush, thời điểm ghi data page và thời điểm replica replay là những mốc khác nhau**.

## 18. Dung lượng log, checkpoint và áp lực vận hành

### 18.1. Vì sao WAL có thể tăng nhanh?

- Tốc độ ghi dữ liệu cao.
- Transaction lớn cập nhật nhiều trang.
- Checkpoint hoặc archive chậm.
- Replica bị lag.
- Backup/replication slot giữ lại log cũ.
- Consumer logical decoding không tiến triển.
- Một transaction dài giữ snapshot hoặc tài nguyên cần thiết.

Trong PostgreSQL, replication slot có thể giữ WAL dù archive hoặc checkpoint đã tiến triển. Trong SQL Server, transaction dài có thể ngăn log truncation. Trong MySQL, binlog retention và redo log sizing cần được quản lý theo nhu cầu replication/PITR.

### 18.2. Không xử lý log đầy bằng cách xóa file thủ công

Khi log đầy hoặc volume hết dung lượng:

- Transaction có thể không commit được.
- Database có thể ngừng nhận ghi.
- Archive/replication bị dừng.
- Crash recovery hoặc startup có thể bị ảnh hưởng nếu xóa nhầm file cần thiết.

Hãy xác định nguyên nhân giữ log: archive lỗi, slot bị bỏ quên, backup log chưa chạy, transaction dài, replica chậm hay dung lượng cấp phát thiếu. **Không xóa WAL/redo/transaction log bằng thao tác filesystem thủ công.**

### 18.3. Những chỉ số nên theo dõi

- Tốc độ tạo WAL/log theo thời gian.
- Dung lượng log đang sử dụng và phần còn trống.
- Thời gian archive thành công gần nhất và archive backlog.
- Checkpoint frequency, thời gian và số trang ghi.
- Replica receive/replay lag.
- Transaction lâu nhất và transaction chưa commit.
- Số lần flush, thời gian flush và latency của storage.
- Lỗi I/O, fsync và cảnh báo thiết bị.
- Tỷ lệ commit/rollback, commit latency p50/p95/p99.
- Khả năng restore backup và phát lại log.

### 18.4. Không tăng checkpoint chỉ để giảm WAL mà chưa đo

Checkpoint quá thường xuyên có thể làm tăng ghi đột biến và I/O. Checkpoint quá thưa có thể làm recovery lâu và WAL giữ nhiều hơn. Hãy điều chỉnh dựa trên workload, latency, storage throughput, recovery time objective và hướng dẫn DBMS.

## 19. Thiết kế backup và phục hồi theo RPO/RTO

Hai mục tiêu thường dùng:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa chấp nhận để khôi phục dịch vụ.

Ví dụ:

| Nhu cầu | Ý nghĩa |
|---|---|
| RPO = 0 cho commit đã xác nhận | Cần hợp đồng durability phù hợp, kiểm soát flush và có thể cần synchronous replication theo phạm vi sự cố. |
| RPO = 5 phút | Có thể chấp nhận mất tối đa khoảng 5 phút dữ liệu theo mô hình khôi phục đã định; cần kiểm chứng backup/log/replication. |
| RTO = 15 phút | Quy trình restore, máy dự phòng, dung lượng và tự động hóa phải đủ nhanh để đạt mục tiêu. |
| RTO = 8 giờ | Có thể dùng quy trình phục hồi chậm hơn, nhưng vẫn cần test thời gian thực tế. |

Không nên suy ra RPO chỉ từ tần suất backup. Nếu có base backup hằng đêm và archive WAL liên tục, PITR có thể giảm mất dữ liệu xuống gần thời điểm sự cố, miễn chuỗi WAL đầy đủ và được lưu an toàn.

### 19.1. Quy trình backup thực tế

1. Chọn công cụ backup được DBMS hỗ trợ.
2. Lưu bản backup ở vị trí khác failure domain với database chính.
3. Mã hóa và kiểm soát quyền truy cập.
4. Giữ WAL/binlog/transaction log/archive log theo chuỗi cần thiết.
5. Kiểm tra checksum hoặc tính toàn vẹn theo công cụ.
6. Theo dõi backup thất bại, thời gian và dung lượng.
7. Thử restore vào môi trường cô lập.
8. Đối soát dữ liệu sau restore.
9. Ghi thời gian restore thực tế và điều chỉnh RTO.
10. Lặp lại định kỳ, đặc biệt sau thay đổi cấu hình hoặc phiên bản.

### 19.2. Backup thành công chưa chứng minh restore thành công

Một file backup tồn tại không bảo đảm:

- Có thể đọc được.
- Có đủ log để phục hồi đến thời điểm mong muốn.
- Có khóa mã hóa và thông tin cấu hình.
- Có phiên bản DBMS tương thích.
- Có đủ dung lượng đích.
- Ứng dụng có thể kết nối và dữ liệu có ý nghĩa nghiệp vụ.

**Restore test là bằng chứng vận hành quan trọng hơn chỉ nhìn trạng thái backup job màu xanh.**

## 20. Kiểm thử crash recovery và durability

Không nên thử rút điện máy production. Hãy dùng môi trường thử nghiệm cô lập, dữ liệu có thể tạo lại và phương pháp fault injection được kiểm soát.

### 20.1. Test commit đã xác nhận

1. Tạo một transaction có định danh duy nhất.
2. Ghi thay đổi trên nhiều bảng.
3. Chờ DBMS xác nhận COMMIT.
4. Gây dừng tiến trình/VM theo kịch bản test đã được phê duyệt.
5. Khởi động lại DBMS.
6. Xác minh tất cả thay đổi đã commit còn tồn tại và nhất quán.

Không dùng kill cưỡng bức hoặc dừng tùy tiện trên máy đang chứa dữ liệu cần giữ; thử nghiệm phải ở môi trường riêng và hiểu ảnh hưởng của nền tảng.

### 20.2. Test transaction chưa commit

1. Mở transaction.
2. Ghi thay đổi trên một số bảng.
3. Chưa commit.
4. Gây crash trong môi trường thử.
5. Khởi động lại.
6. Xác minh transaction chưa commit không trở thành dữ liệu đã xác nhận.
7. Đối soát các bảng liên quan và constraint.

### 20.3. Test phản hồi commit bị mất

1. Client gửi COMMIT.
2. DBMS commit.
3. Test proxy cắt kết nối trước khi client nhận ACK.
4. Client ghi nhận kết quả chưa xác định.
5. Client tra cứu bằng operation ID/idempotency key.
6. Xác minh không tạo lại tác dụng phụ.

Test này phân biệt **durability của DBMS** với **khả năng client biết kết quả**.

### 20.4. Test backup/PITR

- Tạo base backup.
- Tạo một chuỗi giao dịch có marker thời gian.
- Archive WAL/binlog/log theo quy trình.
- Tạo một lỗi logic giả lập sau marker.
- Restore đến thời điểm ngay trước lỗi.
- Kiểm tra số hàng, tổng tiền, khóa và dữ liệu quan trọng.
- Đo thời gian từ lúc bắt đầu restore đến khi ứng dụng có thể phục vụ.

### 20.5. Ma trận kiểm thử

| ID | Ca kiểm thử | Điều cần chứng minh |
|---|---|---|
| R01 | Commit, sau đó crash | Transaction đã xác nhận được phục hồi. |
| R02 | Ghi nhưng chưa commit, sau đó crash | Transaction chưa xác nhận không trở thành kết quả đã commit. |
| R03 | Crash khi data page chưa checkpoint | WAL/log đủ để phục hồi thay đổi đã commit. |
| R04 | Mất ACK sau commit | Client tra cứu đúng kết quả, không thực hiện trùng. |
| R05 | WAL/archive destination đầy | Cảnh báo và xử lý đúng, không xóa log thủ công. |
| R06 | Archive log bị thiếu | PITR phát hiện không thể tiến tới mốc cần thiết. |
| R07 | Replica lag rồi primary lỗi | Failover tuân theo RPO đã công bố. |
| R08 | Restore base backup + log | Khôi phục đến thời điểm đã chọn. |
| R09 | Storage flush lỗi | DBMS báo lỗi/không xác nhận durability sai lệch. |
| R10 | Transaction rất dài | Theo dõi được log retention và tác động checkpoint. |
| R11 | Backup bị hỏng hoặc thiếu key | Quy trình phát hiện trước khi cần khôi phục thật. |
| R12 | Nâng cấp DBMS | Backup, WAL/log và quy trình recovery tương thích với phiên bản đích. |

## 21. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
|---|---|
| “COMMIT trả thành công nghĩa mọi data page đã ghi xuống disk.” | WAL/log có thể đã bền vững trong khi data page được ghi sau. |
| “WAL là bản backup của database.” | WAL ghi thay đổi phục vụ recovery; cần base backup và chuỗi log cho PITR. |
| “Có replica thì không cần backup.” | Lỗi logic có thể lan sang replica; cần backup độc lập và retention. |
| “Checkpoint là lúc database được backup.” | Checkpoint là mốc quản lý ghi dữ liệu/recovery, không tạo bản sao độc lập. |
| “fsync chỉ là tùy chọn hiệu năng.” | Nó liên quan trực tiếp tới durability; tắt có thể gây mất dữ liệu hoặc rủi ro hỏng sau crash. |
| “WAL chỉ chứa transaction đã commit.” | Log có thể chứa cả thay đổi của transaction chưa commit; recovery phân biệt trạng thái. |
| “Redo và undo là cùng một log.” | Chúng có mục tiêu khác nhau; kiến trúc engine quyết định cách lưu. |
| “MySQL redo log và binary log là một.” | Redo phục vụ InnoDB recovery; binlog phục vụ replication/PITR ở cấp MySQL. |
| “Log đầy thì xóa file cũ là xong.” | Log có thể còn cần cho recovery/replication; tìm nguyên nhân retention và dùng công cụ DBMS. |
| “Synchronous replication luôn có nghĩa replica đã replay transaction.” | Mức ACK có thể là nhận, flush hoặc apply; cần hiểu cấu hình cụ thể. |
| “Backup job thành công là đủ.” | Phải thử restore và đối soát dữ liệu. |
| “Commit timeout nghĩa transaction rollback.” | Client có thể không biết commit đã thành công; tra cứu theo operation ID. |
| “SQLite WAL cho phép nhiều writer đồng thời.” | SQLite vẫn điều phối một writer tại một thời điểm. |
| “Tăng checkpoint frequency luôn làm recovery nhanh hơn mà không có giá.” | Checkpoint quá thường xuyên có thể tăng I/O và gây tải ghi. |

## 22. Checklist vận hành WAL và khả năng phục hồi

Trước khi đưa database vào production, cần xác định:

1. **Durability contract:** commit ACK bảo đảm flush tới đâu?
2. **Storage:** thiết bị, controller và filesystem có tuân thủ flush semantics không?
3. **WAL/log configuration:** mức durability, kích thước, checkpoint và archive phù hợp chưa?
4. **Backup:** có base backup và bản sao độc lập không?
5. **Log chain:** WAL/binlog/transaction log/archive log có liên tục và đủ retention không?
6. **Replication:** async hay sync; ACK đại diện cho nhận, flush hay apply?
7. **Monitoring:** có cảnh báo dung lượng, archive lag, replication lag, fsync error và commit latency không?
8. **Recovery runbook:** ai thực hiện, dùng công cụ nào, restore đến đâu, xác minh ra sao?
9. **RPO/RTO:** mục tiêu được định lượng và thử nghiệm thực tế chưa?
10. **Crash test:** transaction đã commit/chưa commit và mất ACK đã được kiểm tra chưa?
11. **Security:** log và backup có thể chứa thông tin nhạy cảm; quyền và mã hóa đã được kiểm soát chưa?
12. **Capacity:** log growth, backup storage, archive retention và thời gian restore có đủ không?

### Sơ đồ quyết định khi có sự cố

```mermaid
flowchart TD
    A["Database hoặc ứng dụng gặp sự cố"] --> B{"DBMS còn chạy?"}
    B -->|"Có"| C["Kiểm tra transaction, log, I/O và lock"]
    B -->|"Không"| D["Khởi động theo runbook, cho DBMS crash recovery"]
    D --> E{"Recovery hoàn tất?"}
    E -->|"Không"| F["Bảo toàn log/data, chẩn đoán; không xóa file thủ công"]
    E -->|"Có"| G["Đối soát transaction và trạng thái ứng dụng"]
    C --> H{"Có mất dữ liệu / hỏng storage?"}
    G --> H
    H -->|"Không"| I["Khôi phục dịch vụ, theo dõi và ghi nhận"]
    H -->|"Có"| J["Chọn backup + log chain và mốc PITR"]
    J --> K["Restore ở môi trường đích an toàn"]
    K --> L["Kiểm tra dữ liệu, khóa, tổng và nghiệp vụ"]
    L --> M["Chuyển dịch vụ theo kế hoạch phục hồi"]
```

Sơ đồ chỉ là khung điều phối. Sự cố có thể cần dừng ghi, cô lập máy chủ, giữ nguyên bằng chứng và gọi đội DBA/storage theo runbook thực tế.

## 23. Bài tập tình huống

**Tình huống 1 — Commit đã xác nhận nhưng data page chưa ghi.** Một transaction đã commit và DBMS trả thành công. Máy chủ mất điện trước checkpoint. Có phải dữ liệu chắc chắn mất không?

**Gợi ý:** không theo thiết kế WAL/durability thông thường. Nếu log cần thiết đã flush bền vững, crash recovery có thể redo thay đổi đã commit dù data page chưa được ghi.

**Tình huống 2 — Mất điện trước khi flush commit record.** Ứng dụng gửi COMMIT nhưng máy chủ mất điện trước khi commit record bền vững. Có thể khẳng định transaction đã commit không?

**Gợi ý:** không. Sau recovery, transaction có thể không tồn tại như một giao dịch đã xác nhận. Client cần xử lý kết quả chưa xác định bằng operation ID/idempotency key.

**Tình huống 3 — Dirty page và WAL.** Một trang dữ liệu được ghi xuống storage nhưng WAL tương ứng chưa được flush. Vì sao điều này vi phạm write-ahead rule?

**Gợi ý:** nếu crash xảy ra, DBMS có thể không có đủ nhật ký để phục hồi hoặc xử lý trang đã ghi. WAL cần đi trước data page theo vị trí log cần thiết.

**Tình huống 4 — Checkpoint.** Nhóm vận hành nghĩ checkpoint hằng phút là backup hằng phút. Nhận định này đúng không?

**Gợi ý:** không. Checkpoint điều phối ghi dirty page và mốc recovery; nó không tạo bản sao độc lập. Cần backup và archive log.

**Tình huống 5 — PostgreSQL synchronous_commit.** DBA đặt `synchronous_commit = off` để giảm latency. Có thể vẫn tuyên bố mọi commit ACK bền vững trước power loss không?

**Gợi ý:** không. Chế độ này có thể ACK trước khi WAL được flush; các transaction gần nhất có thể mất khi crash. Phải chấp nhận rõ rủi ro hoặc dùng cấu hình phù hợp hơn.

**Tình huống 6 — MySQL binlog còn nhưng redo log có vấn đề.** Có thể bỏ qua redo log vì binary log vẫn tồn tại không?

**Gợi ý:** không. Redo log và binlog có mục đích khác nhau. InnoDB cần redo cho crash recovery; binlog phục vụ replication/PITR theo cơ chế riêng.

**Tình huống 7 — SQL Server log tăng liên tục.** Database ở recovery model FULL nhưng không có log backup định kỳ. Vì sao transaction log có thể không được tái sử dụng như mong đợi?

**Gợi ý:** log chain cần được duy trì và log backup là phần quan trọng để truncation trong FULL recovery. Cần thiết kế lịch log backup, không shrink lặp lại để che nguyên nhân.

**Tình huống 8 — SQLite WAL.** Ứng dụng copy riêng file database chính trong lúc còn file `-wal` có hoạt động. Có chắc bản sao chứa mọi transaction đã commit không?

**Gợi ý:** không. WAL có thể chứa các frame đã commit chưa checkpoint vào database file. Dùng backup API/cơ chế nhất quán thay vì copy file rời tùy tiện.

**Tình huống 9 — Replica async.** Primary xác nhận commit, nhưng replica còn lag. Primary hỏng và hệ thống failover ngay sang replica. Có thể mất transaction vừa xác nhận không?

**Gợi ý:** có, tùy vị trí log replica đã nhận/replay và chính sách failover. Durability cục bộ không đồng nghĩa durability trên replica.

**Tình huống 10 — Backup thành công.** Một job báo backup thành công nhưng chưa từng thử restore. Có đủ bằng chứng đạt RTO không?

**Gợi ý:** chưa. Cần restore test, đo thời gian thực tế, kiểm tra log chain, khóa mã hóa, phiên bản và đối soát dữ liệu.

**Tình huống 11 — WAL volume đầy.** PostgreSQL không thể tiếp tục ghi vì WAL/archive bị giữ lại. Có nên xóa thủ công các segment cũ trong `pg_wal` không?

**Gợi ý:** không. Xác định archive lỗi, replication slot, standby lag hoặc consumer giữ log; dùng công cụ và quy trình DBMS để giải phóng an toàn.

**Tình huống 12 — fsync và cache thiết bị.** DBMS đã gọi flush nhưng storage controller dùng cache dễ mất khi mất điện và báo hoàn tất sớm. DBMS có thể bảo đảm dữ liệu vẫn còn không?

**Gợi ý:** không thể bảo đảm nếu thiết bị vi phạm flush contract. Cần cache có bảo vệ nguồn điện, firmware/controller đúng và kiểm thử hạ tầng.

**Tình huống 13 — Crash giữa chuyển tiền.** Transaction đã trừ tài khoản A nhưng chưa cộng B rồi máy chủ crash. Sau recovery, điều gì phải đúng?

**Gợi ý:** transaction chưa commit không được để lại trạng thái một nửa. Recovery phải đưa dữ liệu về trạng thái nhất quán theo atomicity: hoặc cả hai bước đã commit, hoặc không bước nào trở thành kết quả đã xác nhận.

**Tình huống 14 — Group commit.** Ba transaction được xác nhận sau một lần flush chung. Có phải chỉ transaction cuối cùng được bảo vệ không?

**Gợi ý:** không. Nếu flush đã bao phủ commit record của cả ba transaction, mỗi transaction có thể được xác nhận theo điều kiện durability của engine.

**Tình huống 15 — PITR.** Có base backup thứ Hai và WAL archive liên tục tới thứ Sáu. Một lỗi xóa nhầm xảy ra thứ Năm. Có thể phục hồi tới ngay trước lệnh xóa không?

**Gợi ý:** có thể nếu base backup hợp lệ, WAL liên tục và cấu hình PITR đầy đủ; phải restore sang môi trường phù hợp, chọn mốc chính xác và xác minh kết quả.

## Tổng kết

**WAL là cơ chế ghi nhật ký trước khi ghi trang dữ liệu**, giúp DBMS phục hồi các thay đổi đã commit khi máy chủ dừng đột ngột. Commit ACK, flush log, ghi data page, checkpoint và replica replay là các mốc khác nhau. Hiểu rõ thứ tự này giúp giải thích vì sao transaction đã commit vẫn có thể được bảo toàn dù trang dữ liệu chưa được ghi xuống tệp.

Khả năng phục hồi không chỉ phụ thuộc WAL. Nó còn phụ thuộc fsync và storage, cách engine redo/undo, checkpoint, cấu hình durability, archive log, replication, backup và quy trình restore. PostgreSQL, MySQL InnoDB, SQL Server, SQLite và Oracle có những cơ chế riêng; không thể thay một cấu hình bằng tên tương tự rồi giả định cùng mức bảo đảm.

Khi vận hành, hãy định nghĩa rõ **RPO, RTO và hợp đồng commit**, giám sát dung lượng/độ trễ log, lưu backup và log archive ở failure domain phù hợp, rồi thử phục hồi định kỳ. Một database đáng tin cậy không chỉ là database trả lời được câu `COMMIT`; nó còn phải **giữ được những gì đã xác nhận và có quy trình chứng minh rằng dữ liệu có thể phục hồi sau sự cố**.

