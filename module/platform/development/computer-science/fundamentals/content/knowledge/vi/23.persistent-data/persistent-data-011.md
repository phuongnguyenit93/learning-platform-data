# Nhật ký, bản sao lưu, snapshot và kiểm tra phục hồi

Một học viên vừa hoàn thành bài kiểm tra, nhận điểm 9/10 và nhìn thấy thông báo **“Đã lưu kết quả”**. Ngay sau đó, máy chủ mất điện. Khi khởi động lại, điểm số có còn không? Nếu ổ đĩa chứa cơ sở dữ liệu hỏng hoàn toàn thì sao? Nếu dữ liệu vẫn nguyên nhưng người quản trị vô tình xóa cả khóa học vào hôm sau, hệ thống có đưa dữ liệu về thời điểm trước khi xóa được không? Và nếu một bản sao lưu tồn tại trong kho lưu trữ, điều đó có chứng minh rằng **phục hồi được** hay chưa?

Để trả lời, phải phân biệt bốn công cụ dễ bị gọi chung là “lưu dữ liệu”:

- **Nhật ký (log):** ghi lại những sự kiện/thao tác hoặc thay đổi theo trình tự để hỗ trợ kiểm tra, phát lại hoặc phục hồi, tùy loại log.
- **Checkpoint:** ghi nhận một mốc xử lý/lưu trữ giúp giới hạn phần công việc cần duyệt lại khi khởi động hoặc phục hồi.
- **Snapshot:** ảnh chụp trạng thái tại một **điểm nhất quán được định nghĩa**; có thể là ảnh của cơ sở dữ liệu, filesystem, volume hoặc trạng thái ứng dụng.
- **Backup (bản sao lưu):** bản dữ liệu được quản lý để **khôi phục** khi bản chính hỏng, bị xóa, bị ghi sai hoặc không còn sử dụng được.

Những khái niệm có thể phối hợp, nhưng **không phải từ đồng nghĩa**. Một database write-ahead log có thể hỗ trợ hồi phục sau crash, một volume snapshot có thể giúp tạo backup nhanh, và một bản backup có thể cần kèm chuỗi nhật ký để **point-in-time recovery (PITR)**. Mặt khác, nếu backup cùng nằm trên một ổ có thể hỏng hoặc chưa từng được thử restore, lời hứa “đã có sao lưu” vẫn thiếu bằng chứng.

Trong chương **Dữ liệu bền vững** của **COMPUTER_SCIENCE_FUNDAMENTALS**, ta liên kết biểu diễn bit và tệp, logic trạng thái, thuật toán, cấu trúc dữ liệu, hệ điều hành, mạng và cơ sở dữ liệu với bài toán bảo vệ dữ liệu thực tế. Bài học tập trung vào **mô hình và nguyên tắc kỹ thuật**, không giả định một DBMS, dịch vụ cloud hoặc hệ điều hành cụ thể. Các đoạn Python/SQL dưới đây ghi rõ phạm vi minh họa; không tự thay thế giao thức backup và recovery được nhà cung cấp hệ quản trị bảo đảm.

**Sau bài học, bạn có thể:**

1. Phân biệt **crash recovery**, **media/disaster recovery** và **khôi phục sai sót logic**.
2. Giải thích nguyên tắc **write-ahead logging (WAL)**, record commit, redo/undo và vì sao thứ tự ghi/flush quan trọng.
3. Nêu checkpoint cắt giảm phần log cần xử lý như thế nào, đồng thời biết khi nào **không được xóa log cũ**.
4. Phân biệt **crash-consistent** với **application-consistent snapshot** và **snapshot** với **backup độc lập**.
5. So sánh backup **full, incremental, differential**, dạng **logical/physical**, và tổ chức chuỗi khôi phục/PITR.
6. Thiết lập mục tiêu **RPO, RTO**, retention, lịch backup và bài thử phục hồi có kiểm chứng.
7. Phân tích rủi ro replication, tham nhũng dữ liệu, ransomware, credential compromise, mã hóa và quyền truy cập.
8. Thiết kế đường phục hồi cho một nền tảng học tập chứa **DB, tệp bài nộp, object storage và queue/worker**.

## 1. Dữ liệu bền vững là một lời hứa có điều kiện

Trong bộ nhớ RAM, một biến có thể mất khi process hoặc máy khởi động lại:

~~~python
completed_lessons = 12
completed_lessons += 1
~~~

Giá trị 13 trong RAM **không tự bảo đảm tồn tại sau mất điện**. Muốn giữ nó, chương trình cần đưa thay đổi vào một cơ chế lưu trữ có chính sách **durability** rõ ràng.

### 1.1. Ba cấp độ “đã lưu”

~~~text
Ứng dụng gán biến / cập nhật bộ nhớ
                 |
                 v
Gửi dữ liệu tới OS / DBMS buffer
                 |
                 v
Hệ thống lưu trữ xác nhận mốc bền vững theo hợp đồng
~~~

Các cấp này **không tương đương**. Ví dụ, hàm ghi tệp trả về sau khi copy byte vào page cache không nhất thiết đồng nghĩa mọi byte đã được thiết bị lưu giữ bền vững khi mất điện.

### 1.2. Durability phải nói rõ mô hình lỗi

Có nhiều sự cố:

| Sự cố | Ví dụ | Thứ cần bảo vệ |
| --- | --- | --- |
| Process crash | Ứng dụng bị kill, OS còn chạy | Transaction/nhật ký và phục hồi ứng dụng |
| OS crash/mất điện | RAM/cache bay mất | Write ordering, flush, WAL, cơ chế lưu trữ |
| Hỏng ổ/volume | Thiết bị không đọc được | Backup trên hạ tầng độc lập, redundancy |
| Xóa nhầm | `DELETE` sai điều kiện | Backup/PITR, quyền và quy trình |
| Lỗi phần mềm ghi sai | Cập nhật sai hàng loạt | Bản phục hồi **trước khi** lỗi, kiểm tra logic |
| Tấn công/ransomware | Bản chính bị mã hóa hoặc backup bị xóa | Bản bất biến/cách ly, quyền và audit |
| Sự cố vùng/hạ tầng | Mất cả site/zone | Bản sao khác miền lỗi, runbook chuyển đổi |

Một DBMS có WAL không nhất thiết cứu được dữ liệu khi **toàn bộ phương tiện lưu WAL cũng mất**. Một backup tuần trước cũng không khôi phục được **mọi transaction mới nhất** nếu không có cơ chế log archiving/replication bổ sung.

### 1.3. Atomicity, consistency và durability

Trong ACID:

- **Atomicity:** một transaction được áp dụng theo nguyên tắc **toàn bộ hoặc không** trong phạm vi của nó.
- **Consistency:** transaction đưa DB từ trạng thái thỏa các ràng buộc đã định sang trạng thái thỏa ràng buộc, với giả thiết logic và ràng buộc đúng.
- **Isolation:** những transaction đồng thời có quan hệ quan sát theo mức bảo đảm đã chọn.
- **Durability:** khi DBMS xác nhận commit theo hợp đồng, thay đổi có cơ chế tồn tại qua những kiểu lỗi được bao phủ.

Một hệ thống có thể cấu hình **mức bền vững yếu hơn** để đổi lấy hiệu năng. Vì vậy cần đọc **cấu hình, bảo đảm của DBMS và hạ tầng lưu trữ**, không suy ra “mọi COMMIT chắc chắn sống sót qua mọi thảm họa”.

### 1.4. Mục tiêu của bài không phải “không bao giờ mất dữ liệu”

Thiết kế tốt là nêu:

1. **Loại lỗi** đang chuẩn bị.
2. **Khoảng mất dữ liệu tối đa chấp nhận** theo mục tiêu.
3. **Thời gian khôi phục chấp nhận**.
4. **Điều kiện cần có** để phục hồi được.
5. **Bằng chứng kiểm thử** rằng quy trình hoạt động.

Không có một lựa chọn log/snapshot/backup đơn lẻ bảo đảm mọi mục tiêu với chi phí bằng không.

## 2. Bốn khái niệm: log, checkpoint, snapshot và backup

### 2.1. Log là chuỗi record có ý nghĩa

Một log có thể biểu diễn:

~~~text
LSN 101: Transaction T7 bắt đầu
LSN 102: T7 sửa hàng bài học
LSN 103: T7 COMMIT
LSN 104: Transaction T8 bắt đầu
LSN 105: T8 sửa điểm
~~~

Mỗi record có thể chứa định danh, kiểu thao tác, thông tin phục hồi và tham chiếu theo cấu trúc cụ thể của hệ quản trị. Các dòng trên là **mô hình khái niệm**, không phải format WAL của mọi DBMS.

### 2.2. Checkpoint là mốc giảm việc phục hồi

Một hệ thống có thể ghi:

~~~text
Checkpoint C:
  trạng thái nào đã được đẩy xuống nơi lưu phù hợp?
  transaction nào còn hoạt động?
  log nào còn cần redo/undo?
~~~

Checkpoint không nhất thiết đồng nghĩa **tất cả trang dữ liệu đã flush và mọi transaction đều đóng**. Các DBMS có cơ chế checkpoint khác nhau, trong đó có **fuzzy checkpoint**.

### 2.3. Snapshot là biểu diễn của một trạng thái

Ví dụ trạng thái lúc 10:00:

~~~text
Courses: 120
Learners: 800
Submissions: 5200
Progress as-of T
~~~

Một snapshot có thể được triển khai bằng copy vật lý, copy-on-write, metadata tham chiếu block, ảnh logic hoặc định dạng riêng. **Tính nhất quán** phải được xác định: dữ liệu có tương ứng **một trạng thái hợp lệ của ứng dụng/DB** không?

### 2.4. Backup là khả năng phục hồi, không chỉ một bản copy

Một backup hữu ích có:

- Nội dung/chuỗi phụ thuộc cần thiết.
- Vị trí và miền lỗi tách khỏi bản chính theo mục tiêu.
- Metadata về thời điểm và phạm vi.
- Quyền truy cập, khóa mã hóa và retention phù hợp.
- Cách restore có thể thực thi.
- Bằng chứng **restore test** và kiểm tra dữ liệu.

Một file `backup.zip` nằm cạnh database **có thể là bản sao dữ liệu**, nhưng chưa đủ để gọi là chiến lược phục hồi đáng tin cậy.

### 2.5. Bảng so sánh

| Công cụ | Mục tiêu chính | Có phải bản độc lập? | Ví dụ lỗi giải quyết tốt |
| --- | --- | --- | --- |
| WAL/transaction log | Ghi thay đổi để khôi phục transaction theo DBMS | Không mặc định | Process/OS crash |
| Checkpoint | Giảm phạm vi scan/replay log | Không mặc định | Rút ngắn startup recovery |
| Filesystem/volume snapshot | Truy cập trạng thái tại mốc T | Không mặc định, có thể cùng storage | Rollback/copy nhanh trong phạm vi hỗ trợ |
| Full backup | Tạo bản có thể dùng làm gốc restore | Có thể, tùy cách lưu | Mất dữ liệu bản chính |
| Incremental backup | Lưu phần đổi sau mốc phụ thuộc | Phụ thuộc chuỗi | Giảm lượng dữ liệu mỗi kỳ |
| Archived WAL/binlog | Lưu nhật ký để nối từ base backup tới mốc mong muốn | Phụ thuộc cấu hình | PITR theo timeline/position |
| Replica | Duy trì bản phục vụ sẵn sàng/đọc theo replication | Bản dữ liệu khác nhưng cùng lỗi logic có thể lan | Sự cố node, failover |

### 2.6. Một hình dung tổng thể

~~~text
              Dữ liệu đang hoạt động
                       |
                Transaction log
                       |
              +--------+---------+
              |                  |
         Crash recovery     Log archive
              |                  |
       DB tiếp tục chạy          v
                            Point-in-time restore
                               ^       |
                               |       |
                     Base backup/snapshot
~~~

Sơ đồ cho thấy các cơ chế **hợp tác**; nó không phải một pipeline bắt buộc cho mọi hệ thống.

## 3. Phân loại nhật ký: không phải “log nào cũng khôi phục được DB”

### 3.1. Transaction/recovery log

Một DBMS có thể ghi **WAL/redo/undo log** để bảo đảm transaction và khôi phục trạng thái sau crash. Đây là loại log có **ngữ nghĩa lưu trữ** chặt chẽ, đôi khi dùng định dạng nhị phân nội bộ.

### 3.2. Application log

~~~text
2026-11-29T09:00:00Z INFO learner=L42 action=submit
2026-11-29T09:00:01Z INFO result=accepted
~~~

Log ứng dụng phục vụ **quan sát và chẩn đoán**. Nó có thể thiếu payload, thiếu trình tự nguyên tử và không tuân theo hợp đồng redo/undo, nên không thể mặc định dùng để xây lại DB chính xác.

### 3.3. Audit log

Audit log tập trung vào **ai đã làm gì, lúc nào, từ đâu và theo quyền nào**. Nó có yêu cầu về chống sửa đổi và kiểm soát truy cập riêng, nhưng **audit record** không nhất thiết chứa đủ trạng thái để restore.

### 3.4. Event log/event sourcing

Trong event sourcing, hệ thống lưu các sự kiện nghiệp vụ có nghĩa:

~~~text
EnrollmentCreated
LessonCompleted
SubmissionAccepted
ScorePublished
~~~

Nếu thiết kế event schema, thứ tự, version và replay đúng, có thể tái dựng **projection/state** từ event history. Nhưng event sourcing **không phải WAL DBMS**, và việc replay event có thể gây side effect ngoài ý muốn nếu handler gửi email/thanh toán lại mà không có chế độ replay an toàn.

### 3.5. Database change-data capture (CDC)

CDC có thể quan sát các thay đổi từ log/stream của DB để cấp dữ liệu cho hệ thống khác. Nó phục vụ **đồng bộ downstream**, không tự thay thế **base backup + archive cần thiết** khi phải dựng lại DB sau sự cố.

### 3.6. Đặt câu hỏi đúng

Khi nghe “đã lưu log”, phải hỏi:

1. Log thuộc **loại nào**?
2. Có ghi **đủ thông tin** để khôi phục không?
3. Có **thứ tự và ranh giới commit** được định nghĩa không?
4. Log có được **flush/replicate/archive** trước khi xác nhận không?
5. Nó còn tồn tại sau loại lỗi đang xét không?

## 4. Write-ahead logging (WAL): ghi nhật ký trước dữ liệu

**Write-ahead logging** là nguyên tắc theo đó **thông tin nhật ký cần thiết để phục hồi một thay đổi phải được đưa tới mức bền vững phù hợp trước khi phiên bản trang dữ liệu chứa thay đổi ấy được ghi ra lưu trữ theo quy tắc DBMS**.

### 4.1. Vì sao cần thứ tự?

Giả sử DB có một trang chứa:

~~~text
lessons_completed = 12
~~~

Transaction T tăng thành 13. Nếu DB ghi trang mới **trước** khi bảo đảm có log cần thiết, rồi mất điện ở điểm xấu, hệ thống có thể gặp trang mới **mà không có đủ thông tin** để biết nó thuộc transaction nào hoặc cần phục hồi thế nào.

Với WAL, DBMS tổ chức:

~~~text
1. Tạo log record mô tả thay đổi
2. Bảo đảm log cần thiết bền vững trước data page theo quy tắc
3. Cho phép trang dữ liệu được flush vào thời điểm phù hợp
~~~

**Không phải** mọi implementation đều “mỗi UPDATE phải fsync log ngay”: DBMS thường dùng **buffering, group commit và chính sách flush** tối ưu.

### 4.2. Log sequence number (LSN)

Một số DBMS gắn **LSN** cho record để biểu diễn thứ tự logic của log. Trang dữ liệu có thể mang metadata như **page LSN** cho biết trạng thái áp dụng log tới đâu trong cơ chế phục hồi.

Ví dụ mô hình:

~~~text
LSN 101: BEGIN T1
LSN 102: UPDATE T1, counter 12 -> 13
LSN 103: COMMIT T1
~~~

LSN **không phải timestamp tường chính xác**; nó biểu thị vị trí/thứ tự trong hệ thống log. Không nên dùng LSN của DBMS A để so trực tiếp với LSN của DBMS B mà không có một giao thức ánh xạ.

### 4.3. Hai hướng phục hồi: REDO và UNDO

- **REDO:** áp dụng lại thay đổi được phép để bảo đảm trạng thái bền vững chứa những cập nhật cần giữ.
- **UNDO:** đảo các cập nhật của transaction chưa commit trong những kiến trúc cho phép các thay đổi ấy đã đến data page.

Không phải mọi DBMS đều dùng **cùng loại undo log và cùng thuật toán**. Có hệ thống MVCC, append-only storage hoặc cơ chế WAL khác, nên phải phân biệt **mô hình giáo khoa** với hiện thực cụ thể.

### 4.4. WAL không đồng nghĩa mọi update được ghi hai lần y hệt

Log có thể ghi **physical record, logical record, physiological record** hoặc cấu trúc khác. “Ghi trước” mô tả ràng buộc thứ tự; định dạng/chi phí từng triển khai có thể khác.

### 4.5. WAL giải quyết gì và không giải quyết gì?

WAL có thể giúp khôi phục sau crash **khi bản log và dữ liệu cần thiết vẫn truy cập được**, theo bảo đảm DBMS.

WAL không tự:

- Cứu được ổ đã bị phá hủy nếu log cùng nằm trên ổ ấy.
- Khôi phục về hôm qua nếu log đã được tái sử dụng/xóa và không có backup.
- Ngăn một câu `DELETE` hợp lệ xóa nhầm dữ liệu rồi commit.
- Đảm bảo external email hoặc payment API nằm trong cùng transaction.
- Chống lại kẻ tấn công có quyền xóa/corrupt cả database lẫn log.

## 5. Commit, flush và thứ tự sống sót sau crash

Một transaction được xác nhận **COMMIT** có ý nghĩa theo hợp đồng DBMS và **chế độ durability**. Muốn suy luận, phải biết cách log/data page được ghi và flush.

### 5.1. Ba trạng thái quan sát

~~~text
Update trong memory
        |
        v
WAL record tạo/buffer
        |
        v
Commit record / flush theo chính sách DBMS
        |
        v
Ứng dụng nhận COMMIT thành công
~~~

Giữa những mốc này có thể xảy ra crash. Khi DBMS cấu hình durability nghiêm ngặt phù hợp, mục tiêu là **những transaction đã xác nhận commit không bị mất chỉ vì crash nằm trong mô hình được hỗ trợ**. Để đảm bảo mức ấy, hệ quản trị và storage phải thực hiện các thao tác cần thiết, kể cả sync/barrier theo thiết kế.

### 5.2. Crash trước COMMIT

Nếu transaction chưa commit, DBMS phải phục hồi để **không để lộ một kết quả nửa chừng** theo atomicity đã hứa. Cách đạt được tùy cơ chế undo/MVCC/redo.

### 5.3. Crash sau COMMIT nhưng trước khi trang dữ liệu flush

Trong nhiều hệ WAL, điều này **có thể chấp nhận**: commit record và log cần thiết đã được bền vững, còn trang dữ liệu có thể được **redo** từ log khi recovery.

### 5.4. Ứng dụng timeout trong lúc COMMIT

Một client có thể mất kết nối **trong khi server đang commit**. Client không nhận xác nhận, nhưng transaction có thể:

- Chưa được commit.
- Đang chờ commit/flush.
- Đã commit và phản hồi bị mất.

Đây là bài toán **unknown outcome** của mạng, cần **tra cứu theo business/operation ID**, không thể chỉ hỏi “client exception gì?” để xác định sự thật DB.

### 5.5. Đảm bảo của thiết bị lưu trữ

Ngay cả thao tác sync ở OS có hiệu quả thực tế còn phụ thuộc **filesystem, thiết bị, power-loss protection, controller và cấu hình**. Một thiết bị nói “đã flush” nhưng không tuân thủ đúng hợp đồng có thể khiến giả thiết bền vững của tầng trên không còn đúng.

Không nên khẳng định “gọi `flush()` là đủ” hoặc “mọi máy có `fsync()` đều chống mọi dạng hỏng hóc phần cứng”.

### 5.6. Group commit

DBMS có thể gom một số transaction để **flush log theo nhóm**:

~~~text
T1 COMMIT record --+
T2 COMMIT record --+--> một đợt flush log phù hợp
T3 COMMIT record --+
~~~

Điều này giảm số lần thao tác bền vững tốn chi phí, nhưng thêm tradeoff về **latency, throughput và chính sách acknowledgment**. Không được nhầm “group commit” với việc lược bỏ bảo đảm durability.

## 6. Mô phỏng một lịch crash và phục hồi

Xét trạng thái ban đầu:

\[
counter=10.
\]

Transaction T1 tăng 2, T2 tăng 5. Ta giả định một engine dùng cơ chế REDO/UNDO phù hợp.

### 6.1. Lịch minh họa

| LSN | Sự kiện | Trạng thái logic liên quan |
| ---: | --- | --- |
| 100 | Base state/checkpoint | `counter=10` |
| 101 | `BEGIN T1` | T1 active |
| 102 | `UPDATE T1: 10→12` | T1 có thay đổi |
| 103 | `COMMIT T1` | T1 committed |
| 104 | `BEGIN T2` | T2 active |
| 105 | `UPDATE T2: 12→17` | T2 chưa commit |
| — | **CRASH** | Phần trạng thái trong RAM mất |

Sau phục hồi đúng theo giả thiết:

\[
counter_{\text{recovered}}=12.
\]

T1 được giữ; T2 chưa commit nên không được xuất hiện như một transaction hoàn tất. Engine cụ thể có thể **redo/undo** các record theo thuật toán và vị trí trang dữ liệu thực tế, không nhất thiết “chạy lại tất cả các dòng SQL”.

### 6.2. Nếu T2 COMMIT trước crash

Thêm record:

~~~text
LSN 106: COMMIT T2
~~~

nếu record commit và các điều kiện durability được đáp ứng **trước crash**, trạng thái mong muốn:

\[
counter_{\text{recovered}}=17.
\]

### 6.3. Không đoán chỉ từ data page vật lý

Ngay trước crash, data page trên đĩa có thể:

- Vẫn là 10.
- Đã phản ánh T1 = 12.
- Trong một engine hỗ trợ cập nhật trang chưa commit, có thể chứa giá trị cần undo.

Không thể chỉ nhìn byte cuối trên data file mà suy ra **transaction nào committed**; log và metadata phục hồi quyết định trạng thái hợp lệ.

### 6.4. Bất biến của ứng dụng

Nếu hai transaction cập nhật điểm học viên và tổng tiến độ theo một hợp đồng, hệ phục hồi không được để **bài hoàn thành đã commit nhưng bộ đếm liên quan bị rollback riêng** khi chúng cùng một transaction được bảo vệ đúng.

Khả năng crash đúng chỉ là **một phần của tính đúng**; thuật toán cập nhật và các constraint vẫn phải chính xác.

## 7. Recovery algorithm: phân tích, redo và undo

Nhiều hệ quản trị có những bước khôi phục dữ liệu và transaction sau crash. Một khung giáo khoa nổi tiếng là **ARIES**, với các ý tưởng analysis, redo và undo, nhưng không được coi đó là thuật toán được mọi DBMS sử dụng nguyên xi.

### 7.1. Analysis: xác định điểm khởi đầu

Hệ phục hồi cần biết:

- Có những transaction nào đang hoạt động khi crash?
- Những trang dữ liệu nào có thể chưa được flush?
- Có checkpoint hợp lệ nào gần nhất?
- Đoạn log nào cần xem để xác định trạng thái?

Tùy thiết kế, metadata như **transaction table, dirty page table, checkpoint records** hỗ trợ trả lời.

### 7.2. Redo: tái tạo lịch sử cần thiết

Trong mô hình **redo history**, hệ thống phát lại thay đổi cần thiết để dữ liệu đạt một trạng thái nhất quán với log. Nó có thể cần **redo cả một số cập nhật chưa commit** trong giai đoạn xử lý trước khi thực hiện undo, theo thuật toán.

Điều này không có nghĩa bên ngoài được phép thấy transaction chưa commit như kết quả cuối cùng. Các giai đoạn nội bộ phục vụ bảo toàn atomicity.

### 7.3. Undo: loại ảnh hưởng transaction dở dang

Những transaction không có bằng chứng commit hợp lệ có thể cần **rollback/undo** trong engine áp dụng kiểu phục hồi này. Log có thể chứa thông tin đủ để đảo thao tác, ví dụ before-image hoặc **compensation log record** theo thiết kế.

### 7.4. Lý do redo phải cân nhắc idempotency

Recovery có thể bị gián đoạn lần nữa:

~~~text
Crash #1
    |
    v
Recovery: redo một phần
    |
    X Crash #2
    |
    v
Recovery chạy lại
~~~

Hệ phải tránh áp dụng cùng thay đổi **hai lần sai**. Metadata như LSN và quy tắc kiểm tra trang có thể giúp engine biết cập nhật nào đã được phản ánh, thay vì mỗi lần khởi động lại tăng bộ đếm thêm một.

### 7.5. Phân biệt redo vật lý và gọi lại nghiệp vụ

**Redo log** là cơ chế bên trong storage engine. Nó không nhất thiết chạy lại code Python/HTTP handler, không tự gửi lại email. Nếu người dùng gửi cùng HTTP POST vì client timeout, đó là **một nguồn lặp khác** và phải xử lý ở tầng ứng dụng.

### 7.6. Không có câu trả lời chung cho mọi DBMS

Một engine có thể lưu các phiên bản bất biến và thay đổi con trỏ gốc; engine khác dùng update-in-place cùng WAL. Vì vậy khi phục hồi DB thực phải dùng **thủ tục chuẩn của DBMS đang triển khai**, không tự áp dụng một thuật toán đọc file WAL từ ví dụ giáo khoa.

## 8. Checkpoint: giới hạn công việc khôi phục

Nếu transaction log tăng liên tục, recovery không thể luôn quét mọi record kể từ ngày đầu hệ thống chạy. **Checkpoint** tạo một mốc giúp thu hẹp phần log và metadata cần đọc.

### 8.1. Một điểm mốc đơn giản

~~~text
LSN  100 ... 200 ... 300 ... 400 ... 500
              ^                 ^
         checkpoint C       crash
~~~

Hệ thống có thể bắt đầu analysis/recovery gần checkpoint thay vì phải quét từ LSN 100, **nếu thuật toán và metadata cho phép**.

### 8.2. Checkpoint không đồng nghĩa toàn bộ transaction đã kết thúc

Ở một hệ có checkpoint mờ (*fuzzy checkpoint*), tại mốc checkpoint có thể:

- Một số transaction vẫn đang chạy.
- Một số data page còn dirty trong buffer.
- Một số record log trước checkpoint vẫn cần thiết.

Checkpoint có thể ghi **bảng transaction đang hoạt động** và trạng thái các trang liên quan, nên không được xóa mọi log phía trước checkpoint chỉ dựa vào một số LSN duy nhất.

### 8.3. Checkpoint không nhất thiết là snapshot

Hai khái niệm thường bị lẫn:

- **Checkpoint DBMS:** phục vụ tối ưu quản lý dirty pages và recovery metadata.
- **Database snapshot:** đại diện trạng thái database tại một mốc dùng cho truy vấn/clone/backup tùy API.

Một checkpoint không tự tạo một bản backup độc lập. Ngược lại, một snapshot storage chưa chắc chứa **checkpoint metadata** cần thiết để phục hồi application ở trạng thái nhất quán.

### 8.4. Tradeoff tần suất checkpoint

Checkpoint quá thưa có thể làm recovery xử lý nhiều log. Checkpoint quá thường xuyên có thể tăng:

- I/O flush.
- Contention.
- Độ trễ của workload.
- Tải storage.

Cần cân bằng **chi phí runtime, dung lượng log và thời gian recovery mong muốn**, dựa trên hệ quản trị và workload thực.

### 8.5. Log truncation cần xét các phụ thuộc

DBMS có thể cần giữ log cũ cho:

- Recovery từ checkpoint.
- Transaction lâu chưa xong.
- Replication slot/consumer.
- Change-data-capture.
- Backup hoặc PITR.

Xóa log thủ công vì “đã có checkpoint” có thể phá cả **replication và đường phục hồi**.

### 8.6. Checkpoint trong xử lý luồng

Các hệ stream processing cũng có thuật ngữ checkpoint để chụp **state và vị trí input** cho việc chạy lại. Nó liên quan nhưng không đồng nghĩa checkpoint của storage engine. Nếu checkpoint chỉ lưu state mà không lưu offset hoặc ranh giới output thích hợp, replay sau crash vẫn có thể **mất hoặc xử lý trùng event**.

## 9. Log archiving và chuỗi phụ thuộc phục hồi

DBMS thường tái sử dụng hoặc xóa những đoạn log không còn cần cho **crash recovery tại chỗ**. Nếu muốn phục hồi **về một mốc trong quá khứ** hoặc dựng lại ở máy mới, cần chính sách **lưu trữ log ngoài vòng đời log hoạt động**.

### 9.1. Active log và archived log

~~~text
Active WAL / transaction log
       |
       | lưu trữ các đoạn hoàn tất/được phép archive
       v
Archived WAL / log segments
       |
       +-- kết hợp base backup
             để phục hồi theo timeline/position
~~~

Điều quan trọng là archive phải **đủ liên tục**, có thể truy cập và có đúng metadata cần thiết.

### 9.2. “Có đủ file log” vẫn cần tính đúng chuỗi

Ví dụ:

~~~text
Base backup ở LSN 100
Archived segments: 101-200, 201-300, 401-500
~~~

Đoạn **301–400 bị thiếu**. Không thể tự tuyên bố khôi phục từ base tới LSN 450 bằng replay tuần tự nếu cơ chế cần một chuỗi không đứt và không có nguồn bù hợp lệ.

### 9.3. Timeline và đổi vai trò leader

Sau failover hoặc point-in-time recovery, một số DBMS có **timeline/branch** của lịch sử WAL. Hai đoạn có tên/vị trí gần nhau không nhất thiết thuộc cùng một chuỗi hợp lệ.

Một kế hoạch phục hồi phải giữ **thông tin lineage/timeline**, không chỉ lưu file theo ngày rồi nối tùy ý.

### 9.4. Retention log phụ thuộc RPO và khoảng PITR

Nếu cần khôi phục tới bất kỳ thời điểm nào trong 7 ngày trước, cần giữ **base backup thích hợp và các log cần thiết trong khoảng đó** theo đặc tính DBMS.

Không thể chỉ “giữ 7 ngày log” mà không có **base snapshot/backup tương ứng** và metadata chain; cũng không thể chỉ giữ full backup 7 ngày trước rồi mong khôi phục mọi transaction tới phút hiện tại mà không có log phù hợp.

### 9.5. Theo dõi archiver

Các dấu hiệu cần giám sát:

- Archive gần nhất hoàn tất khi nào.
- Có segment chờ hoặc lỗi upload.
- Có gap/corrupt segment.
- Dung lượng active WAL tăng bất thường.
- Retention có đang loại nhầm log cần cho backup/replica.
- Restore test đã thực sự đọc các segment đó chưa.

Một lịch backup chạy “thành công” nhưng **log archiving bị ngắt 2 ngày** có thể khiến mục tiêu PITR thất bại.

## 10. OS buffer, flush, sync và atomic file replacement

Hiểu giao diện lưu trữ của hệ điều hành giúp tránh suy luận quá đơn giản về độ bền. Đây là **nguyên tắc**, không phải công thức thay thế kiểm chứng storage trên mọi nền tảng.

### 10.1. `write` và page cache

Một chương trình viết:

~~~python
with open("progress.txt", "w", encoding="utf-8") as f:
    f.write("L42=complete\n")
~~~

Thao tác thường đi qua buffer của thư viện/runtime và OS. Đóng file thường flush buffer ở tầng thư viện, nhưng **không phải bảo đảm tuyệt đối chống mất điện** cho mọi dữ liệu/metadata mới.

### 10.2. `flush` và `fsync` không giống nhau

Trong Python:

~~~python
import os

with open("progress.txt", "w", encoding="utf-8") as f:
    f.write("L42=complete\n")
    f.flush()                  # Đẩy buffer Python sang OS.
    os.fsync(f.fileno())        # Yêu cầu OS đồng bộ theo hợp đồng.
~~~

`flush` giải quyết buffer của đối tượng file. `os.fsync` yêu cầu OS đồng bộ dữ liệu theo API hệ điều hành; hiệu quả thực tế còn phụ thuộc filesystem, thiết bị, driver và chế độ ghi.

Đoạn trên **không chứng minh** đã tạo được một transaction giữa nhiều file hoặc nhiều bảng DB.

### 10.3. Cập nhật file trực tiếp có thể để lại file nửa chừng

Nếu mở file cũ với chế độ `"w"`, nội dung có thể bị truncate trước khi toàn bộ dữ liệu mới được ghi. Process crash giữa chừng có thể để lại tệp **rỗng hoặc chỉ một phần**.

### 10.4. Ghi file tạm rồi đổi tên

Một mẫu thường dùng là:

~~~text
write new content -> temporary file trong cùng filesystem
flush/sync temporary file
atomic replace/rename theo bảo đảm của filesystem
sync directory metadata nếu nền tảng yêu cầu và hỗ trợ
~~~

Mục tiêu là người đọc thấy **bản cũ hoặc bản mới**, tránh thấy file đang được ghi dở trong những điều kiện hỗ trợ. Tuy nhiên, **atomic visibility của rename** và **durability sau mất điện** là hai thuộc tính khác nhau.

### 10.5. Ví dụ Python giới hạn cho tệp đơn

~~~python
import os
import tempfile
from pathlib import Path


def atomic_replace_text(path: Path, text: str) -> None:
    """Minh họa cập nhật một file; không phải DB transaction."""
    parent = path.parent
    parent.mkdir(parents=True, exist_ok=True)

    temp_path: str | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            dir=parent,
            prefix=".new-",
            delete=False,
        ) as tmp:
            temp_path = tmp.name
            tmp.write(text)
            tmp.flush()
            os.fsync(tmp.fileno())

        os.replace(temp_path, path)
        temp_path = None
    finally:
        if temp_path is not None:
            try:
                os.unlink(temp_path)
            except FileNotFoundError:
                pass
~~~

Đoạn mã dùng `os.replace` cho một file trên cùng filesystem. **Chưa thực hiện directory fsync**, nên không được coi là mẫu bảo đảm độ bền mạnh nhất cho mọi filesystem sau power loss. Quy tắc sync metadata thư mục và thao tác thay thế khác nhau theo hệ điều hành. Trên filesystem/network share đặc thù, cần kiểm tra bảo đảm của API.

### 10.6. Atomic replacement không phải snapshot nhiều file

Nếu trạng thái gồm `users.json` và `scores.json`, thay mỗi file lần lượt vẫn có **khoảng thời gian một file mới, một file cũ**. Muốn atomicity của cả hai, cần giao thức manifest/version, transaction của hệ lưu trữ hoặc thiết kế tương ứng.

### 10.7. Crash consistency và kiểm thử

Để biết một quy trình chịu được crash, cần kiểm tra:

- Ghi dở giữa record.
- Crash giữa sync data và rename.
- Crash sau rename nhưng trước sync metadata.
- Thiết bị báo lỗi I/O.
- Hệ thống khởi động lại nhiều lần trong recovery.

Không thể chỉ đọc mã và cho rằng “có `fsync` một chỗ thì mọi trường hợp đều an toàn”.

## 11. Snapshot: “ảnh trạng thái” có nhiều kiểu

**Snapshot** là cơ chế trình bày dữ liệu như tại một mốc nhất định theo những bảo đảm cụ thể của hệ thống. Thuật ngữ này có thể được dùng cho:

- Volume/block snapshot.
- Filesystem snapshot.
- Database snapshot/consistent read.
- VM snapshot.
- Snapshot của ứng dụng, index hoặc stream processor.

### 11.1. Snapshot không tự mang một nghĩa nhất quán duy nhất

Ta phân biệt:

- **Crash-consistent snapshot:** tương tự trạng thái storage **ngay tại thời điểm máy dừng đột ngột**, trong phạm vi bảo đảm của snapshot. Ứng dụng/DB có thể cần recovery từ WAL.
- **Application-consistent snapshot:** đã có bước phối hợp ứng dụng (ví dụ quiesce/flush/freeze ở ranh giới thích hợp) nhằm bảo đảm tập dữ liệu phù hợp để khôi phục theo hợp đồng.
- **Transactionally consistent snapshot:** trong phạm vi DBMS, biểu diễn một trạng thái dữ liệu theo quy tắc transaction/MVCC được bảo đảm.

Các khái niệm có thể chồng lấn; **không được khẳng định mọi volume snapshot tự động application-consistent**.

### 11.2. Snapshot DB khác snapshot raw disk

Một DB có thể cung cấp **consistent snapshot** cho truy vấn hoặc backup mà vẫn tiếp tục nhận writes. Trong khi đó snapshot volume tại tầng storage có thể chỉ đóng băng **block device** mà không biết DB đang giữa transaction.

DBMS có thể hỗ trợ các thủ tục backup kết hợp snapshot storage, nhưng **phải dùng đúng giao thức phối hợp** của DBMS.

### 11.3. Một ví dụ hai tệp không nhất quán

Ứng dụng lưu:

~~~text
orders.json         contains order #42
payments.json       contains payment for order #42
~~~

Nếu snapshot tệp thứ nhất ở \(t_1\) và tệp thứ hai ở \(t_2\), trong khoảng đó có transaction ứng dụng, kết quả backup có thể chứa **order không payment** hoặc ngược lại. Từng file hoàn chỉnh không bảo đảm **snapshot toàn ứng dụng** có ý nghĩa.

### 11.4. Nhất quán nhiều volume

Nếu database data files ở volume A, WAL ở volume B, snapshot A và B **không được phối hợp cùng một mốc** có thể gây trạng thái không khôi phục được. Phải dùng **consistency group/snapshot orchestration** hoặc quy trình backup do DBMS hỗ trợ.

### 11.5. Snapshot là một công cụ, không phải kế hoạch phục hồi

Ngay cả snapshot application-consistent, nếu chỉ nằm trong **cùng storage array**, có thể mất cùng storage khi array bị phá hủy hoặc bị xóa bằng quyền quản trị. Muốn chống lỗi đó, cần **copy/replicate bản được bảo vệ tới miền lỗi khác** và thử restore.

## 12. Copy-on-write, redirect-on-write và chi phí snapshot

Snapshot thường nhanh vì không cần copy ngay mọi block tại thời điểm tạo. Một số hệ dùng **copy-on-write (CoW)** hoặc **redirect-on-write**.

### 12.1. Copy-on-write ở mức ý tưởng

~~~text
Trước snapshot:
  Volume current -> Block A, B, C

Tạo snapshot S:
  S -> A, B, C  (tham chiếu logic tới phiên bản cũ)

Ghi block B mới:
  Volume current -> A, B_new, C
  Snapshot S      -> A, B_old, C
~~~

Hệ thống giữ **phiên bản cũ** cho snapshot trong khi dữ liệu đang hoạt động thấy phiên bản mới. Triển khai thật có thể lưu block/metadata khác sơ đồ này.

### 12.2. Thời gian tạo snapshot

Một snapshot metadata-based có thể tạo **rất nhanh**, nhưng điều đó không có nghĩa:

- Dữ liệu đã được copy tới thiết bị độc lập.
- Chi phí lưu trữ bằng không.
- Mọi kiểu thay đổi block đều miễn phí.
- Restore sẽ nhanh như tạo snapshot.

### 12.3. Dung lượng snapshot tăng theo thay đổi

Nếu nhiều block gốc được cập nhật, hệ thống có thể phải giữ các phiên bản cũ. Dung lượng dùng có thể tăng theo **khối lượng thay đổi, cách chia block và thời gian giữ**.

Nếu storage đầy do snapshot tăng, ứng dụng hoạt động có thể chịu ảnh hưởng nghiêm trọng. Cần theo dõi **snapshot usage** và policy retention.

### 12.4. Chuỗi snapshot và phụ thuộc

Một số nền tảng tạo snapshot theo kiểu phụ thuộc phiên bản/parent. Xóa một snapshot có thể cần hợp nhất dữ liệu, và việc phục hồi phụ thuộc **metadata graph** chứ không chỉ một filename.

Không tự xóa những block/tệp backend vì nghĩ snapshot “chỉ là alias”.

### 12.5. Snapshot và mục tiêu thời gian

Snapshot có thể hỗ trợ rollback rất nhanh trong cùng hệ thống; nhưng khi **toàn bộ volume mất**, tốc độ restore phụ thuộc bản copy ở nơi khác, băng thông, kích thước và cơ chế tái dựng. **Snapshot creation time không phải RTO.**

## 13. Snapshot nhất quán ở ranh giới ứng dụng

Để snapshot có thể phục hồi cả một ứng dụng, phải xác định **trạng thái nào được bao phủ và mốc nào các thành phần cùng hiểu**.

### 13.1. Một ứng dụng có nhiều loại lưu trữ

~~~text
Learning platform
  |
  +-- Relational DB: learners, courses, scores
  |
  +-- Object storage: submission files
  |
  +-- Queue: grading jobs
  |
  +-- Search index: search projection
  |
  +-- Cache: session or derived state
~~~

Một snapshot của DB **không tự sao lưu object storage**, không đóng băng queue và không xác định trạng thái cache.

### 13.2. Thứ nào là nguồn có thẩm quyền?

Phân loại:

| Thành phần | Có thể tái tạo? | Cần xét khi backup |
| --- | --- | --- |
| Điểm số đã commit trong DB | Thường không tự suy lại từ chỗ khác | Backup/PITR bắt buộc theo mục tiêu |
| Tệp bài nộp gốc | Thường là tài sản đầu vào | Backup/versioning/kiểm tra hash |
| Search index từ DB | Có thể rebuild nếu nguồn còn đủ | Thời gian rebuild ảnh hưởng RTO |
| Cache kết quả từ DB | Thường có thể tạo lại | Cần chính sách cache invalidation |
| Queue chứa job chưa hoàn tất | Phụ thuộc thiết kế bền vững và replay | Recovery/ack/outbox/dedupe |
| Application configuration/secrets | Không luôn có thể suy lại | Backup cấu hình, lưu secrets an toàn |

### 13.3. Quiesce

**Quiesce** nghĩa là đưa hệ thống tới trạng thái mà snapshot có thể được tạo đúng:

- Tạm dừng một nhóm writes theo quy tắc.
- Đợi transaction đang chạy tới mốc phù hợp.
- Flush dữ liệu/log yêu cầu.
- Đánh dấu snapshot boundary.
- Cho phép xử lý tiếp sau snapshot.

Không nhất thiết phải dừng toàn bộ ứng dụng nếu DBMS/storage hỗ trợ consistent online backup. Điều quan trọng là **quy trình chính thức**, không “dừng server rồi copy đại một thư mục”.

### 13.4. Quản lý references giữa DB và object storage

Ví dụ DB snapshot chứa row:

~~~text
submission A-317 -> object key submissions/A-317.bin
~~~

Nếu object bị xóa sau snapshot nhưng không có versioned backup, restore DB sẽ chỉ tạo lại **tham chiếu tới một object đã mất**.

Cần bảo vệ **cùng tập object/phiên bản** hoặc có giao thức duy trì object cho đến khi mọi snapshot/backup cần nó hết hạn.

### 13.5. Queue và trạng thái commit

Một job có thể:

1. Được đưa vào queue.
2. Được worker nhận.
3. Ghi kết quả vào DB.
4. Ack queue.

Snapshot DB và queue ở hai mốc khác nhau có thể gây **job trùng hoặc thiếu**. Hệ thống nên có **ID công việc, outbox/inbox hoặc chiến lược khôi phục** để replay an toàn.

### 13.6. Một snapshot nhất quán không đồng nghĩa ứng dụng sẵn sàng

Restore có thể cần:

- Recovery WAL.
- Khởi tạo lại connection pool.
- Rebuild search index.
- Quét job PENDING quá hạn.
- Xác minh object references.
- Làm mới cache.

Chỉ khi các bước này hoàn tất theo tiêu chí mới nên báo dịch vụ **READY** cho lưu lượng thật.

## 14. Backup full, incremental và differential

Ba chiến lược thường gặp khác nhau ở **phần dữ liệu được chụp trong mỗi kỳ** và **chuỗi phụ thuộc khi restore**.

### 14.1. Full backup

**Full backup** tạo một bản gốc đủ để khôi phục tập dữ liệu ở mốc đã chọn theo định dạng và hợp đồng backup.

~~~text
Chủ nhật: FULL F0
    |
    +-- có toàn bộ dữ liệu thuộc phạm vi backup tại mốc F0
~~~

Ưu điểm:

- Tương đối dễ xác định **điểm gốc phục hồi**.
- Chuỗi restore ít phụ thuộc vào các bản khác hơn.

Đánh đổi:

- Nhiều dữ liệu phải đọc/truyền/lưu.
- Có thể tạo tải I/O đáng kể.

“Full” luôn phải nêu **phạm vi**: full backup của một database không có nghĩa backup toàn hệ thống bao gồm cả object storage, cấu hình và khóa mã hóa.

### 14.2. Incremental backup

**Incremental backup** lưu thay đổi kể từ **bản backup phù hợp gần nhất** theo định nghĩa của hệ thống.

~~~text
Ngày 0: F0 full
Ngày 1: I1 đổi từ F0
Ngày 2: I2 đổi từ I1
Ngày 3: I3 đổi từ I2
~~~

Trong mô hình chuỗi đơn giản, restore đến ngày 3 cần:

\[
F_0 + I_1 + I_2 + I_3.
\]

Ưu điểm: kỳ backup thường đọc/truyền ít dữ liệu hơn full khi tốc độ thay đổi thấp.

Đánh đổi: restore phụ thuộc **nhiều bản**; thiếu/corrupt một mắt xích có thể khiến điểm phục hồi đó không khả dụng.

### 14.3. Differential backup

**Differential backup** lưu thay đổi kể từ **full backup nền**:

~~~text
Ngày 0: F0 full
Ngày 1: D1 đổi từ F0
Ngày 2: D2 đổi từ F0
Ngày 3: D3 đổi từ F0
~~~

Trong mô hình này, restore tới ngày 3 cần:

\[
F_0+D_3.
\]

Differential các ngày sau có thể lớn dần vì tích lũy thay đổi từ full. Đổi lại, chuỗi restore thường ngắn hơn incremental thuần.

### 14.4. Bảng so sánh

| Tiêu chí | Full | Incremental | Differential |
| --- | --- | --- | --- |
| Dữ liệu mỗi kỳ | Toàn phạm vi | Phần đổi kể từ backup mốc gần nhất | Phần đổi từ full nền |
| Tải backup | Thường lớn nhất | Thường nhỏ khi đổi ít | Có thể tăng theo ngày |
| Restore trong mô hình đơn giản | Một bản full | Full + mọi incremental cần thiết | Full + differential cuối |
| Rủi ro thiếu mắt xích | Ít chuỗi hơn | Chuỗi dài dễ bị ảnh hưởng | Phụ thuộc full và differential |
| Mục tiêu phù hợp | Gốc phục hồi rõ | Giảm chi phí mỗi lần copy | Đổi tốc độ restore lấy chi phí copy |

### 14.5. Incremental không chỉ có một định nghĩa hiện thực

Các nền tảng có thể dùng:

- Changed-block tracking.
- File-level deltas.
- Synthetic full.
- Incremental forever.
- Deduplication/content-addressed chunks.

Những cơ chế ấy có thể **tái dựng một full logic từ các chunk** mà không copy nguyên toàn bộ byte mỗi lần. Bảng trên là **mô hình học tập**, cần đọc định nghĩa cụ thể của công cụ backup đang dùng.

### 14.6. Retention không được cắt gãy chuỗi

Nếu giữ I3 nhưng xóa I1 hoặc I2 trong một backup dạng chuỗi, I3 có thể **không đủ để restore**. Chính sách xóa phải hiểu **dependency graph**, không chỉ xóa file có ngày cũ hơn \(N\) ngày.

### 14.7. Sao lưu nhiều lần không tự chứng minh khôi phục được

Một backup job báo “COMPLETED” chứng minh **job đã kết thúc theo tiêu chí của công cụ**, không tự chứng minh:

- Mọi bảng/tệp cần thiết đã được bao phủ.
- Chuỗi backup đầy đủ.
- File không corrupt.
- Key giải mã còn dùng được.
- Restore đáp ứng RTO.

**Restore test** mới kiểm tra các giả thiết ấy bằng thực tế.

## 15. Logical backup và physical backup

Hai loại này khác nhau ở **mức dữ liệu được mô tả**.

### 15.1. Logical backup

Một logical backup biểu diễn **schema, row, object logic hoặc câu lệnh tạo dữ liệu** theo định dạng phù hợp:

~~~sql
CREATE TABLE lessons (
    lesson_id VARCHAR(100) PRIMARY KEY,
    title VARCHAR(255) NOT NULL
);

INSERT INTO lessons (lesson_id, title)
VALUES ('CS-101-01', 'Tư duy thuật toán');
~~~

Đây là **ví dụ một phần nội dung logical dump**; backup thật còn cần quyền, indexes, triggers, functions, metadata, sequences, large objects, collation và những thành phần khác tùy DBMS.

Ưu điểm có thể có:

- Di chuyển một phần dữ liệu/tables.
- Đọc/kiểm tra logic dễ hơn.
- Hỗ trợ một số tình huống migrate giữa phiên bản, khi tương thích.

Đánh đổi:

- Export/import lớn có thể chậm.
- Có thể khó tái tạo toàn bộ thuộc tính vật lý.
- Cần consistency snapshot khi dump giữa các writes.

### 15.2. Physical backup

Physical backup copy **cấu trúc lưu trữ của DBMS**, chẳng hạn data files/pages và các thành phần hỗ trợ cần thiết, theo quy trình được hỗ trợ.

Ưu điểm có thể:

- Restore nhanh với dữ liệu lớn.
- Bảo toàn nhiều cấu trúc nội bộ.
- Kết hợp tốt với WAL/archive trong một số hệ.

Đánh đổi:

- Phụ thuộc phiên bản, format và kiến trúc storage hơn.
- Không được tùy ý copy khi DB đang chạy nếu không có giao thức backup nhất quán.

### 15.3. Khác biệt portability

Không thể mặc định một physical backup của DBMS phiên bản A sẽ restore trực tiếp lên mọi phiên bản B hoặc kiến trúc khác. Ngược lại, logical dump không tự tương thích giữa mọi loại SQL database vì **kiểu dữ liệu, syntax, collation, extension và constraint** có thể khác nhau.

### 15.4. Online backup và offline backup

- **Offline/cold backup:** tạo bản trong khi DB đã dừng hoặc ở trạng thái phù hợp theo công cụ, dễ suy luận hơn về đồng bộ nhưng ảnh hưởng availability.
- **Online/hot backup:** chạy khi DB còn nhận workload, cần cơ chế snapshot/MVCC/log và metadata để đảm bảo nhất quán.

Một online backup có thể cần **log được giữ từ mốc bắt đầu tới mốc kết thúc** để restore thành trạng thái hợp lệ. Không được xem việc copy file trong lúc DB chạy bằng lệnh thông thường là một online backup hợp lệ nếu công cụ/DBMS không hỗ trợ.

### 15.5. Bao gồm schema và môi trường

Restore dữ liệu cần nghĩ tới:

- DB schema và migrations.
- Encoding/collation.
- Extensions/procedures.
- User/role/privileges.
- Version của phần mềm.
- Cấu hình retention/PITR.
- Khóa mã hóa hoặc secret cần thiết.

**Backup của bảng dữ liệu** chưa chắc đủ để **khởi động dịch vụ ứng dụng**.

## 16. Metadata, manifest và kiểm tra tính toàn vẹn

Một bản sao lưu nên có **manifest** hoặc metadata có thể kiểm tra, thay vì chỉ tên tệp.

### 16.1. Những thông tin hữu ích

~~~yaml
backup_id: backup-2026-11-29-0100
type: full
source: learning-db
created_at_utc: 2026-11-29T01:00:00Z
consistency: db-consistent
tool_version: example-version
base_backup_id: null
log_start_position: "example-LSN-100"
log_end_position: "example-LSN-500"
encryption_key_reference: "key-ref-not-secret"
integrity_manifest: "manifest-hash-reference"
~~~

Đây là **manifest minh họa**, không phải định dạng YAML mà một DBMS cụ thể sử dụng. Không lưu **giá trị khóa bí mật** trực tiếp vào manifest phân phối chung.

### 16.2. Checksum xác minh điều gì?

Ví dụ SHA-256 cho một tệp:

\[
h=\operatorname{SHA256}(\text{file bytes}).
\]

Sau khi tải/copy, so:

\[
\operatorname{SHA256}(\text{restored file})\stackrel{?}{=}h.
\]

Nếu bằng nhau, ta có bằng chứng mạnh về **tính toàn vẹn byte so với giá trị hash đã lưu**, giả sử thuật toán và quy trình lưu hash phù hợp.

Nhưng checksum **không chứng minh**:

- Dữ liệu gốc đã đúng nghiệp vụ.
- Bản backup là nhất quán theo transaction.
- Hash chưa bị một kẻ tấn công có quyền sửa đổi thay thế.
- Key để giải mã còn tồn tại.

### 16.3. Hash cần có nguồn tin cậy

Nếu attacker sửa được cả backup và file checksum bên cạnh, hắn có thể tạo checksum mới khớp bản đã sửa. Với mối đe dọa chủ động, cần **xác thực manifest/chữ ký/mã xác thực có khóa** theo chính sách, phân quyền kho và giám sát.

### 16.4. Ví dụ Python kiểm tra checksum của bản copy

~~~python
import hashlib
from pathlib import Path


def sha256_file(path: Path, chunk_bytes: int = 1024 * 1024) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        while True:
            part = stream.read(chunk_bytes)
            if not part:
                break
            digest.update(part)
    return digest.hexdigest()


def copy_matches_expected(path: Path, expected_sha256: str) -> bool:
    return sha256_file(path) == expected_sha256.lower()
~~~

Mã đọc tệp theo từng khối để không cần giữ toàn tệp trong RAM. Nó **không tự tạo backup, không ký manifest và không chứng minh DB restore được**. Trong production, xác thực định dạng checksum và nguồn manifest trước khi tin.

### 16.5. Kiểm tra cấu trúc và kiểm tra ngữ nghĩa

Ngoài checksum byte, restore test nên kiểm tra:

- Database khởi động không lỗi.
- Bảng/schema/index/constraint cần thiết tồn tại.
- Tham chiếu giữa hàng và object storage hợp lệ.
- Số lượng/bất biến nghiệp vụ phù hợp.
- Truy vấn mẫu và luồng API quan trọng hoạt động.

**Hash PASS** chỉ xác minh một lớp; **business validation PASS** mới xác minh thêm ý nghĩa của dữ liệu.

### 16.6. Giữ thông tin về nguồn và thời điểm

Nếu không biết backup tạo từ **môi trường nào, ở thời điểm/timeline nào**, dễ restore nhầm bản cũ hoặc sai tenant. Metadata phải đủ để xác định **provenance** và scope, nhưng không được tiết lộ secrets không cần thiết.

## 17. Point-in-time recovery (PITR): quay về trước sự cố logic

Giả sử 15:20 một truy vấn sai xóa 10.000 bài làm rồi **COMMIT**. DBMS đã thực hiện đúng yêu cầu SQL, vì vậy crash recovery bình thường sẽ **giữ luôn thao tác xóa đã commit**. Muốn lấy lại dữ liệu trước 15:20, cần một đường **PITR hoặc khôi phục theo version**.

### 17.1. Thành phần PITR

Một kế hoạch thường gồm:

1. **Base backup nhất quán** ở mốc trước sự cố.
2. **Chuỗi log archive** liên tục, đúng timeline từ mốc backup tới điểm muốn phục hồi.
3. Công cụ restore/recovery hiểu định dạng đó.
4. Đích/điểm dừng được xác định chính xác theo **time/LSN/transaction marker** mà DBMS hỗ trợ.
5. Kiểm tra dữ liệu ở bản được phục hồi.

### 17.2. Dòng thời gian

~~~text
10:00              15:19:59          15:20        16:00
 |--------------------|------------------|-----------|
 Base backup         Safe target        DELETE lỗi    Phát hiện
 |<----- archived log cần replay ----->|
~~~

Khôi phục từ base ở 10:00, áp dụng log **tới mốc đủ sớm trước thao tác xóa sai**, tạo một nhánh trạng thái phục hồi.

### 17.3. Dùng timestamp có rủi ro ranh giới

Nếu khôi phục “tới 15:20:00” mà có transaction tốt và xấu cùng gần mốc đó, timezone, thời điểm commit và ngữ nghĩa inclusive/exclusive của công cụ có thể khiến chọn sai điểm.

Khi có thể, dùng **transaction ID/LSN/restore point** được DBMS hỗ trợ để xác định chính xác hơn, và luôn **kiểm tra bản khôi phục trong môi trường cách ly** trước khi thay hệ chính.

### 17.4. Không restore đè ngay lên production

Một quy trình an toàn thường:

~~~text
Phát hiện xóa nhầm
   |
   v
Ngăn ghi thêm nếu cần theo kế hoạch sự cố
   |
   v
Giữ evidence/log/backup hiện tại
   |
   v
Restore PITR trên một instance riêng
   |
   v
So sánh, trích xuất bản ghi cần phục hồi
   |
   v
Áp dụng phục hồi có kiểm soát / cutover
~~~

Nếu restore đè lên hệ đang vận hành ngay lập tức, có thể **làm mất các transaction hợp lệ sau thời điểm sự cố**. Cần chiến lược **merge, bù dữ liệu hoặc cutover** phù hợp với nghiệp vụ.

### 17.5. PITR không tự khôi phục ngoại vi

Nếu trong khoảng 10:00–15:20 ứng dụng đã gửi email hoặc gọi payment API, restore DB về trước mốc sẽ không **thu hồi email hoặc hoàn tiền** tự động. Cần reconciliation với những side effect ngoài DB.

### 17.6. Bản ghi tốt sau điểm khôi phục

Nếu xóa lỗi lúc 15:20, tới 16:00 vẫn có 500 bài nộp mới hợp lệ, PITR toàn DB về 15:19 có thể làm mất 500 bài đó trong nhánh được chọn. Vì vậy thường nên **restore vào DB phụ**, lấy dữ liệu bị xóa và tích hợp trở lại, thay vì rollback mù toàn bộ production.

### 17.7. Điểm PITR phải được thử thực sự

Không chỉ kiểm tra có thư mục `archive/`. Hãy thử:

- Restore base.
- Áp dụng log tới một target cụ thể.
- Xác định một row tồn tại trước target.
- Xác định một thay đổi xấu sau target chưa xuất hiện.
- Kiểm tra các transaction hợp lệ lân cận mốc.

## 18. RPO và RTO: hai đại lượng không được đánh đồng

**Recovery Point Objective (RPO)** là mục tiêu về mức mất dữ liệu **theo thời gian** tối đa chấp nhận được trong những kịch bản xác định.

**Recovery Time Objective (RTO)** là mục tiêu về khoảng thời gian để **khôi phục dịch vụ/chức năng được định nghĩa** sau sự cố.

### 18.1. Ví dụ RPO

Giả sử có full backup lúc 00:00 hằng ngày, không có log archive, không có bản mới hơn. Nếu storage mất lúc 23:50, mất dữ liệu có thể gần **23 giờ 50 phút** theo giả thiết backup dùng được.

Vì vậy một bản full hằng ngày **không tự đáp ứng RPO 5 phút**.

### 18.2. Ví dụ RTO

Khôi phục một DB 2 TB có thể gồm:

~~~text
Phát hiện và ra quyết định           20 phút
Cấp hạ tầng sạch                    40 phút
Tải dữ liệu backup                   80 phút
Replay log và recovery               30 phút
Kiểm tra ứng dụng                    30 phút
Cutover/routing                      20 phút
--------------------------------------------
Tổng minh họa                       220 phút
~~~

Các số chỉ là **ước lượng giả định**. Nếu các bước có thể chồng lấn, tổng đường găng có thể khác tổng cộng đơn giản. RTO phải tính tới **phát hiện, khởi tạo, restore, kiểm chứng và đưa dịch vụ hoạt động**, không chỉ tốc độ copy file.

### 18.3. RPO và RTO là mục tiêu, không phải kết quả đo

- **RPO mục tiêu:** tối đa 15 phút dữ liệu có thể mất.
- **RTO mục tiêu:** phục hồi chức năng quan trọng trong 2 giờ.
- **RPO thực đo:** từ mốc dữ liệu bền vững được phục hồi đến sự cố.
- **RTO thực đo:** từ thời điểm bắt đầu tính theo quy trình đến khi tiêu chí phục vụ đạt.

Nếu bài thử chỉ đạt RTO 6 giờ, việc tài liệu viết “RTO 2 giờ” **không khiến hệ thống tự đáp ứng**.

### 18.4. RPO bằng không có chi phí và phạm vi

Mục tiêu **zero data loss** thường cần cơ chế bảo đảm đồng bộ/bền vững nghiêm ngặt trong phạm vi lỗi xác định, ví dụ synchronous replication/quorum phù hợp. Điều này có thể tăng latency hoặc giảm availability khi các thành phần mất kết nối.

Không có nghĩa một hệ thống đạt RPO=0 với một số lỗi sẽ không bao giờ mất dữ liệu dưới **mọi dạng thiên tai, tấn công hoặc lỗi phần mềm**.

### 18.5. Công thức đơn giản cho backup định kỳ

Giả sử full backup được tạo mỗi \(\Delta\) giờ, hoàn tất đúng và không có log mới hơn. **Khoảng mất dữ liệu lớn nhất** theo mô hình đơn giản có thể gần:

\[
RPO_{\mathrm{worst}}\approx\Delta+\text{độ trễ hoàn tất/công bố khả dụng phù hợp}.
\]

Không được biến công thức này thành bảo đảm thực nếu backup có thể fail, chạy chồng, storage chậm hoặc lịch bị bỏ lỡ.

### 18.6. Phân loại theo mức quan trọng

| Loại dữ liệu/chức năng | RPO/RTO thường cần cân nhắc |
| --- | --- |
| Điểm thi/transaction quan trọng | Mất dữ liệu rất nhỏ, restore và đối soát chặt |
| Nội dung bài học đã publish | Có thể tái tải từ nguồn/version, tùy pipeline |
| Search index | Có thể rebuild, RTO phụ thuộc dung lượng |
| Metric/telemetry | Có thể chấp nhận lỗ hổng theo hợp đồng |
| Cache sinh từ DB | RPO thường ít liên quan vì tái tạo được, RTO ảnh hưởng tốc độ phục vụ |

**Không mặc định** mọi trường đều cùng một RPO/RTO; cần yêu cầu nghiệp vụ và kịch bản lỗi.

## 19. Replication, HA và backup: ba mục tiêu khác nhau

**Replication** tạo và cập nhật một hoặc nhiều bản dữ liệu để hỗ trợ **khả dụng, đọc phân tán hoặc khôi phục khi một node lỗi**. Nhưng replication thường chuyển tiếp **cả những thay đổi logic sai đã được chấp nhận**.

### 19.1. Xóa nhầm lan sang replica

~~~text
Primary:
  DELETE FROM submissions;
  COMMIT;
      |
      | replication
      v
Replica:
  Các row cũng bị xóa theo thay đổi đã commit
~~~

Nếu replica cập nhật đúng, nó sẽ **nhân bản sai sót của con người**. Do đó replica không thay bản backup có **phiên bản lịch sử độc lập**.

### 19.2. Synchronous và asynchronous replication

- **Synchronous replication:** ack của primary có thể chờ những xác nhận từ peer/quorum theo hợp đồng; mức bảo đảm cụ thể phụ thuộc topology, protocol và cấu hình.
- **Asynchronous replication:** primary có thể xác nhận trước khi replica nhận được thay đổi; failover có thể mất phần thay đổi chưa tới replica.

Không nên chỉ đọc từ “synchronous” mà kết luận mọi lỗi đều có **RPO=0 tuyệt đối**; cần biết quorum, disk durability, failover correctness và miền lỗi.

### 19.3. Replica trễ không phải backup phiên bản

Một replica được cấu hình delay có thể hữu ích trong một số chiến lược phục hồi lỗi logic, nhưng vẫn cần xem:

- Nếu delete được phát hiện sau thời gian delay thì sao?
- Nếu replica bị mất cùng site?
- Nếu credential quản trị có thể xóa cả hai?
- Nếu corruption lan qua replication?

Nó có thể **bổ trợ**, không tự thay backup/retention/PITR.

### 19.4. Failover và split brain

Nếu hai node cùng tưởng là primary và chấp nhận writes không được phối hợp, dữ liệu có thể **phân nhánh/xung đột**. Cần quy tắc leader/quorum/fencing phù hợp để chọn nguồn có thẩm quyền.

Một backup lấy từ node đang phân nhánh sai có thể chứa dữ liệu khác với bản ứng dụng nghĩ là đúng.

### 19.5. HA khác disaster recovery

- **High availability (HA):** giảm gián đoạn khi một thành phần lỗi thông thường.
- **Disaster recovery (DR):** khôi phục khi miền lỗi lớn hoặc bản chính bị phá hủy, kể cả phương án dùng backup.
- **Backup/PITR:** cho phép quay lại trạng thái lịch sử hoặc dựng lại dữ liệu.

Hệ HA mạnh vẫn cần **backup chống sai sót logic**; hệ có backup tốt nhưng restore mất 12 giờ có thể chưa đáp ứng HA/RTO mong muốn.

## 20. Nguyên tắc 3-2-1 và cách ly miền lỗi

Một nguyên tắc phổ biến là **3-2-1 backup**, diễn giải thực hành:

- Có **ít nhất ba bản dữ liệu tổng cộng** (bản chính và các bản sao).
- Dùng **ít nhất hai loại/phạm vi lưu trữ** được tách phù hợp.
- Có **ít nhất một bản offsite** hoặc ở miền lỗi độc lập.

Đây là một **heuristic để thiết kế**, không phải định lý bảo đảm an toàn nếu cả ba bản dùng cùng credential có thể bị xóa, cùng lỗi phần mềm hoặc cùng khóa mã hóa bị mất.

### 20.1. Miền lỗi (*failure domain*)

Hai bản trên hai đĩa nhưng cùng máy có thể mất khi máy cháy. Hai máy trong cùng datacenter có thể mất khi nơi đó gặp sự cố. Hai vùng cloud cùng credential quản trị có thể cùng bị xóa nếu tài khoản bị chiếm quyền.

Vì vậy phải xét **độc lập về phần cứng, vị trí, quyền, mạng và vận hành**, không chỉ đếm số bản copy.

### 20.2. Offsite

Một bản offsite giúp chống sự cố vùng/site, nhưng có chi phí:

- Băng thông và độ trễ copy.
- Chi phí lưu trữ/egress.
- Thời gian lấy dữ liệu về khi restore.
- Chính sách dữ liệu và quyền truy cập xuyên vùng.

Phải kiểm tra RTO khi **đường Internet tới kho offsite chậm hoặc bị gián đoạn**.

### 20.3. Bản offline/air-gapped

Một bản sao **không được kết nối hoặc không thể bị tác động trực tiếp** bằng những thông tin xác thực của hệ production có thể tăng khả năng chống ransomware và xóa nhầm. Tuy nhiên quy trình cập nhật, xác minh và quản lý khóa phải rõ; “đã rút ổ” không có nghĩa bản sao chắc chắn đọc được.

### 20.4. Immutability và object lock

Một số kho lưu trữ hỗ trợ **chế độ bất biến/retention lock** để ngăn sửa/xóa object trước hạn theo chính sách. Tính hiệu lực phụ thuộc **cấu hình đúng, quyền đặc biệt, chế độ lưu trữ và hợp đồng nhà cung cấp**.

Không nên khẳng định “bật versioning là đủ ngăn tài khoản root/admin xóa mọi phiên bản” nếu nền tảng không bảo đảm điều đó.

### 20.5. Chống lỗi tương quan

Ví dụ có ba bản:

~~~text
Primary DB:         production account
Backup A:           same account/same region
Backup B:           separate account/separate region
~~~

Backup B thường tốt hơn để giảm **một số lỗi tương quan**, nhưng vẫn cần kiểm soát quyền, key, kiểm thử restore và khả năng truy cập khi tài khoản production bị khóa.

### 20.6. 3-2-1 phải đi kèm thử khôi phục

Ba bản đều **chứa cùng dữ liệu corrupt** hoặc đều không giải mã được thì không có lợi ích như mong đợi. Cần kết hợp **version history, integrity check và restore drill**.

## 21. Bảo mật backup: bí mật, toàn vẹn và khả dụng

Backup thường chứa **nhiều dữ liệu nhạy cảm hơn một màn hình ứng dụng**, vì nó có thể bao gồm toàn bộ người dùng, điểm số, thông tin cá nhân và token/cấu hình nếu xuất sai phạm vi.

### 21.1. Confidentiality

Các biện pháp:

- Mã hóa khi truyền.
- Mã hóa dữ liệu lưu.
- Quyền đọc tối thiểu.
- Quản lý key tách khỏi kho backup khi phù hợp.
- Không đưa credentials thô vào log/manifest.

### 21.2. Integrity

Các biện pháp:

- Hash/chữ ký hoặc xác thực manifest thích hợp.
- Chống sửa/xóa ngoài chính sách.
- Audit trail cho thao tác backup/restore.
- Định kỳ phát hiện corruption.
- Restore test để kiểm tra giải mã và cấu trúc.

### 21.3. Availability

Cần chắc chắn có thể:

- Truy cập kho khi production site chết.
- Lấy đủ chain base + incremental + logs.
- Dùng khóa giải mã cần thiết.
- Có nhân sự/quyền thực hiện restore.
- Đạt RTO thực tế qua đường truyền và hạ tầng dự phòng.

### 21.4. Phân tách quyền backup và quyền xóa

Một tài khoản production có thể cần quyền **ghi bản mới**, nhưng không nhất thiết cần quyền **xóa mọi bản backup**. Tách vai trò, giới hạn scope và audit những thao tác đặc quyền có thể giảm tác hại của compromise.

### 21.5. Khóa mã hóa có thể là điểm lỗi duy nhất

Nếu backup được mã hóa mà toàn bộ key/KMS access mất cùng production, bản backup có thể trở nên **không thể giải mã**.

Kế hoạch phải định nghĩa:

- Cách lưu trữ/recover key được cho phép.
- Phân quyền giải mã khi khẩn cấp.
- Key rotation và backup cũ.
- Thử restore bằng quy trình **không dựa vào phiên đăng nhập production đang hoạt động**.

Không bao giờ đưa private key hoặc mật khẩu vào tài liệu đào tạo, log hoặc source code chỉ để “dễ phục hồi”.

### 21.6. Ransomware và tấn công có chủ đích

Kịch bản khó:

1. Attacker chiếm tài khoản vận hành.
2. Mã hóa dữ liệu production.
3. Xóa hoặc sửa backup mà tài khoản có quyền.
4. Tắt giám sát/archiving.

Một hệ thống có **immutable/offline backups**, phân quyền, audit và diễn tập phục hồi **có thể tăng khả năng phục hồi**. Nhưng cần xác minh rằng kẻ tấn công **không có cùng quyền kiểm soát** các lớp bảo vệ ấy.

### 21.7. Phát hiện backup bị nhiễm lỗi logic

Nếu backup sau thời điểm dữ liệu đã bị sửa sai, restore backup mới nhất có thể **khôi phục lại dữ liệu sai**. Giữ nhiều thế hệ thời điểm, giám sát integrity/anomaly và khả năng PITR là phần quan trọng để chọn **mốc sạch**.

## 22. Retention: giữ được bản phục hồi mà không giữ dữ liệu vô hạn

**Retention policy** quy định backup/log/snapshot được giữ bao lâu, dưới những điều kiện nào, và cách xóa khi đã hết nghĩa vụ.

### 22.1. Vì sao cần nhiều mốc thời gian?

Giả sử lỗi dữ liệu được phát hiện **sau 20 ngày**. Nếu chỉ giữ các backup **7 ngày gần nhất**, mọi bản còn lại có thể đã chứa trạng thái sai.

Một chiến lược có thể giữ:

~~~text
Daily:    14 bản gần nhất
Weekly:    8 bản gần nhất
Monthly:  12 bản gần nhất
Yearly:    theo nghĩa vụ nếu có
~~~

Các con số **chỉ là ví dụ**, không phải khuyến nghị bắt buộc. Cần cân bằng chi phí, quy định lưu trữ và nhu cầu phát hiện sự cố muộn.

### 22.2. Retention phải dependency-aware

Nếu snapshot B2 phụ thuộc base B0 và incremental B1, việc xóa B0 chỉ vì “cũ hơn 30 ngày” có thể làm B2 **vô dụng**.

Quy tắc xóa đúng phải xét **tất cả bản đang được giữ còn phụ thuộc vào bản nào**, kể cả metadata, log và key giải mã.

### 22.3. Retention của WAL và snapshot phải phối hợp

PITR tới một mốc chỉ khả thi khi có:

\[
\text{base backup hợp lệ}
\quad+\quad
\text{log chain đủ tới target}.
\]

Nếu archive log bị cắt sớm hơn đường phục hồi của base backup, khoảng PITR thực tế có thể ngắn hơn chính sách ghi trên giấy.

### 22.4. Quyền riêng tư và xóa dữ liệu

Dữ liệu cá nhân có thể chịu yêu cầu về **hạn lưu, mục đích xử lý, quyền truy cập và xóa khi đến hạn**. Backup không nên biến thành nơi dữ liệu được giữ vô thời hạn không có kiểm soát. Cần thiết kế:

- Retention phù hợp với quy định áp dụng.
- Phạm vi có thể khôi phục/xóa hoặc cơ chế **xóa theo vòng đời backup**.
- Không tái tạo dữ liệu đã được yêu cầu xóa trái với chính sách khi restore bản cũ.
- Quy trình áp dụng lại các yêu cầu xóa/giới hạn dữ liệu khi khôi phục.

Không có một chính sách pháp lý áp dụng giống nhau cho mọi quốc gia/ngành; đội ngũ phụ trách dữ liệu cần quyết định chi tiết theo môi trường.

### 22.5. Legal hold và sự kiện đặc biệt

Một số tổ chức có thể cần **tạm giữ dữ liệu** do nghĩa vụ hợp pháp hoặc kiểm toán. Điều đó phải được kiểm soát riêng, có người phê duyệt và audit, không được dùng để biện minh cho retention vô hạn mặc định.

### 22.6. Xóa backup cũng phải an toàn

Một lệnh xóa nhầm có thể gây thảm họa:

~~~text
delete all backups older than last Sunday
~~~

Nếu không hiểu chuỗi incremental, nó có thể phá bản đang cần. Quy trình xóa nên có:

1. Tính danh sách bản sẽ bị xóa.
2. Kiểm tra dependency graph.
3. Xác minh còn đủ restore points.
4. Áp dụng quyền và phê duyệt phù hợp.
5. Ghi audit và giám sát sau xóa.

### 22.7. Retention không phải backup schedule

“Backup mỗi giờ” nói về **tần suất tạo bản**; “giữ 90 ngày” nói về **thời gian giữ**. Một hệ có thể backup hằng giờ nhưng xóa sau 3 ngày; hệ khác backup hằng ngày và giữ một năm. Hai thuộc tính cần được thiết kế riêng.

## 23. Chi phí, dung lượng và giới hạn mạng khi sao lưu

Backup cũng là một workload I/O. Nó có thể làm chậm application nếu tranh **CPU, đĩa, băng thông và connection pool**.

### 23.1. Một phép tính thời gian truyền

Giả sử cần tải **400 GiB** dữ liệu qua đường truyền có tốc độ hữu ích ổn định **100 MiB/s** trong điều kiện lý tưởng:

\[
T=\frac{400\times1024\ \text{MiB}}{100\ \text{MiB/s}}
=4096\ \text{s}\approx68.3\ \text{phút}.
\]

Con số này chỉ tính **truyền dữ liệu**; chưa có compression, checksum, latency, throttling, restore metadata hoặc xử lý DB.

### 23.2. Tốc độ danh nghĩa khác goodput

Một link quảng cáo 1 Gb/s không có nghĩa backup luôn chuyển đúng 125 MB/s dữ liệu hữu ích. Có overhead, congestion, giới hạn storage, mã hóa và chi phí hệ thống.

### 23.3. Dữ liệu thay đổi là yếu tố then chốt

Full backup của DB 2 TB có thể tốn nhiều giờ; nếu mỗi ngày chỉ đổi 50 GiB, incremental có thể giảm đáng kể dữ liệu gửi. Nhưng nếu dữ liệu nén/mã hóa hoặc thay đổi block theo cách không thuận lợi, phần “changed data” thực tế có thể lớn hơn dự đoán.

### 23.4. Compression và deduplication

- **Compression:** giảm byte cần lưu/truyền khi dữ liệu có tính nén được.
- **Deduplication:** nhận diện các chunk/khối trùng để tránh lưu nhiều bản y hệt, theo thuật toán và phạm vi.

Hai công nghệ có thể giúp giảm chi phí, nhưng:

- Dữ liệu đã mã hóa/nén có thể khó nén thêm.
- Deduplication tạo dependency tới chunk chung.
- Corruption của chunk chung có thể ảnh hưởng nhiều restore points.
- Mã hóa và privacy có thể tác động tới thiết kế dedupe.

### 23.5. Backup window

Nếu backup chạy từ 01:00 tới 05:00, cửa sổ **4 giờ** phải đủ cho tạo bản, truyền dữ liệu, kiểm tra và các bước quan trọng theo chính sách. Nếu backup chưa xong trước lần tiếp theo, có thể phát sinh backlog và retention sai.

### 23.6. Recovery có thể chậm hơn backup

Restore có thể phải:

- Tải nhiều bản/chunk từ offsite.
- Giải mã/giải nén.
- Viết lại data files.
- Replay archived WAL.
- Rebuild index/metadata.
- Kiểm tra ứng dụng.

Do đó **backup throughput không phải restore throughput**, và chỉ đo thời gian upload không đủ để xác nhận RTO.

### 23.7. Tách tài nguyên cho backup

Các biện pháp có thể cân nhắc:

- Snapshot/backup từ replica được hỗ trợ.
- Throttle backup I/O.
- Lịch theo mức tải.
- Cô lập worker tài nguyên.
- Sử dụng khả năng snapshot/backup của storage provider.

Tuy nhiên backup từ replica phải xác minh **replication lag, trạng thái nhất quán, timeline và tính đầy đủ**; không phải mọi replica tại mọi thời điểm đều thích hợp làm nguồn backup.

## 24. Một runbook restore từ bản sao lưu

**Runbook** là quy trình được viết trước để khôi phục trong tình huống cụ thể. Một runbook tốt có điều kiện đầu vào, người chịu trách nhiệm, dữ liệu kiểm chứng, điểm quyết định và tiêu chí dừng.

### 24.1. Bước 1 — Nhận diện sự cố và ngăn thiệt hại lan

Xác định:

- Lỗi là crash, media failure, corruption hay xóa nhầm?
- Có hoạt động ghi sai đang tiếp diễn không?
- Backup/log/replica có nguy cơ tiếp tục bị phá hay xóa không?
- Có cần cô lập credentials hoặc kết nối để bảo vệ bản sạch?

Không vội **xóa bản hiện tại** vì nó có thể chứa dữ liệu tốt mới hơn hoặc bằng chứng giúp đối soát.

### 24.2. Bước 2 — Xác định mốc phục hồi

Ví dụ:

~~~text
Incident discovered: 2026-11-29T15:40:00Z
Bad mutation began:  2026-11-29T15:17:00Z
Recovery target:      before bad mutation
~~~

Cần phân biệt **thời gian bắt đầu lỗi**, **thời điểm commit** và **thời điểm phát hiện**. Không chọn mốc bằng cảm tính.

### 24.3. Bước 3 — Chọn bản backup và chuỗi phụ thuộc

Kiểm tra:

- Backup ID/phạm vi/consistency.
- Phiên bản DBMS, môi trường.
- Hash/chữ ký/manifest.
- Full/differential/incremental chain.
- Archived logs và timeline tới target.
- Key giải mã, quyền và đường mạng.

Không bắt đầu restore rồi mới phát hiện **thiếu đoạn log giữa chừng**.

### 24.4. Bước 4 — Khởi tạo môi trường cách ly

Ưu tiên một **restore target riêng** trong các tình huống cần kiểm tra/trích xuất, với:

- Cấu hình tương thích.
- Quyền mạng giới hạn.
- Không tự động gửi email/webhook.
- Không kết nối nhầm payment provider production.
- Đủ dung lượng lưu trữ và tài nguyên.

**Không để instance thử restore tự phát sinh side effect nghiệp vụ ngoài ý muốn.**

### 24.5. Bước 5 — Phục hồi và replay đúng mốc

Thực hiện quy trình chính thức của DBMS:

~~~text
Create clean instance
      |
      v
Restore base backup
      |
      v
Apply increments / differential / archived logs
      |
      v
Stop at target position/time
      |
      v
DB recovery and consistency checks
~~~

Với những DBMS không hỗ trợ một bước trong sơ đồ, dùng quy trình được **nhà cung cấp công bố**; đừng áp dụng các lệnh giả định.

### 24.6. Bước 6 — Kiểm tra mức byte và cấu trúc

Xác minh:

- Backup chain không thiếu/corrupt.
- Database mở/đọc được.
- Schema/extensions/roles phù hợp.
- Index/constraint còn hợp lệ theo công cụ.
- Object references có dữ liệu tương ứng.
- Không có lỗi recovery chưa được xử lý.

### 24.7. Bước 7 — Kiểm tra nghiệp vụ

Ví dụ nền tảng học tập:

- Học viên L42 còn tài khoản và được phân quyền.
- Attempt A317 tồn tại với đúng nội dung theo snapshot.
- Điểm số có bản ghi hợp lệ, không trùng.
- Tệp bài nộp có checksum đúng.
- Không có event/job trùng gây chấm hai lần.
- Một số API đọc trọng yếu trả kết quả phù hợp.

### 24.8. Bước 8 — Quyết định cách cutover hoặc trích xuất

Hai lựa chọn khác nhau:

- **Cutover toàn bộ** sang instance được phục hồi tại mốc T: đơn giản hơn về nhất quán nhánh nhưng có nguy cơ mất cập nhật tốt sau T.
- **Trích xuất/merge dữ liệu bị ảnh hưởng** vào hệ đang vận hành: giữ được các transaction hợp lệ mới hơn nhưng khó hơn vì khóa, quan hệ và xung đột.

Quyết định cần dựa vào phạm vi lỗi và phê duyệt, không chỉ bản backup nào restore nhanh.

### 24.9. Bước 9 — Khôi phục service và theo dõi

Sau cutover:

- Kiểm tra DNS/load balancer/connection strings.
- Theo dõi DB replication/backup schedules.
- Kiểm tra job queue và consumer.
- Xác nhận liveness/readiness.
- Theo dõi lỗi ghi mới và trạng thái object storage.

### 24.10. Bước 10 — Ghi nhận kết quả và học từ sự cố

Runbook nên ghi:

~~~text
Incident ID
Recovery target
Backup IDs và log segments đã dùng
Thời gian từng bước
RPO/RTO thực đạt
Các kiểm tra PASS/FAIL
Dữ liệu còn phải đối soát
Người phê duyệt cutover
Hành động phòng ngừa
~~~

Một restore “có vẻ chạy xong” nhưng không có bằng chứng **bản ghi nào đúng và dịch vụ nào đã sẵn sàng** chưa phải kiểm thử phục hồi hoàn chỉnh.

## 25. Kiểm tra phục hồi: backup PASS chưa phải restore PASS

**Restore verification** là thực hiện hoặc mô phỏng đủ quy trình để xác minh bản sao có thể chuyển thành **dịch vụ và dữ liệu hợp lệ**, trong môi trường kiểm soát.

### 25.1. Các mức kiểm tra

| Mức | Kiểm tra | Hạn chế |
| --- | --- | --- |
| Backup job status | Công cụ báo nhiệm vụ thành công | Không chứng minh dữ liệu đọc/restore được |
| Object/file integrity | Hash và kích thước so manifest | Không chứng minh nhất quán DB |
| Restore to isolated instance | Đọc và phục hồi được bản sao | Có thể chưa chạm đầy đủ ứng dụng |
| DB consistency checks | Schema/index/transaction state hợp lệ | Không chứng minh luồng nghiệp vụ |
| Application smoke tests | Đăng nhập, xem khóa học, tra kết quả | Không kiểm mọi dữ liệu/đường đi |
| Business reconciliation | Số lượng, tổng, khóa ngoại, đối chiếu ngoài | Phụ thuộc bộ invariants và phạm vi |
| Full DR drill | Đo chuyển đổi hệ thống và RTO | Tốn tài nguyên, cần cô lập tốt |

### 25.2. Bài thử phải chọn cả bản cũ, không chỉ bản mới nhất

Nếu mọi lần chỉ restore bản backup vừa tạo, có thể không biết **bản của 20 ngày trước đã hỏng**, hoặc không biết chuỗi incremental cũ đã thiếu đoạn.

Cần lấy mẫu **nhiều thế hệ, nhiều loại bản và nhiều target PITR** phù hợp yêu cầu, đồng thời thực hiện những bài thử toàn diện định kỳ.

### 25.3. Test checksum và test semantic

Hai câu hỏi:

1. **Byte có nguyên vẹn không?**
2. **Dữ liệu có đúng nghĩa nghiệp vụ không?**

Một tệp backup chứa database đã bị xóa nhầm nhưng không bị corrupt vẫn có **checksum hoàn toàn hợp lệ**. Vì thế cần kiểm tra **bất biến** và chọn thời điểm sạch.

### 25.4. Kiểm tra tính nhất quán cross-resource

Ví dụ:

~~~text
DB has 1000 submission references
Object storage has 998 referenced files
~~~

Cần xác định 2 tệp thiếu do **backup thiếu, lỗi restore, dữ liệu gốc thiếu trước backup hay chính sách xóa hợp lệ**. Không chỉ sửa số đếm cho khớp.

### 25.5. Đo RTO như người dùng thực thấy

DB có thể đã khởi động sau 20 phút, nhưng API chưa hoạt động vì thiếu secret, migration, DNS hoặc index. RTO nên đo tới **chức năng nghiệp vụ được định nghĩa hoạt động**, không phải thời điểm process DB trả PID.

### 25.6. Tiêu chí PASS nên cụ thể

~~~text
Restore selected backup chain: PASS
PITR target reached: PASS
Required DB schema present: PASS
Critical API smoke tests: PASS
Object references verified: PASS
No unexpected production side effect: PASS
Measured RTO <= target: PASS
Measured RPO <= target: PASS
~~~

Nếu một tiêu chí FAIL, báo rõ **giới hạn khả năng phục hồi**. Không đổi thành “PASS toàn bộ” chỉ vì không thấy exception.

### 25.7. Kiểm tra backup phải tự tạo cảnh báo hữu ích

Đừng chỉ lưu log “backup succeeded”. Nên có:

- Backup age.
- Age of latest archived WAL.
- Restore point coverage.
- Integrity verification status.
- Last successful restore drill.
- RTO/RPO thực đo.
- Key/permission availability.
- Capacity/retention drift.

### 25.8. Restore test có thể làm phát sinh side effect nguy hiểm

Một bản DB phục hồi có thể chứa outbox message “gửi email chưa xong”. Nếu môi trường test bật consumer trỏ vào production, nó có thể gửi email thật.

**Cô lập network, vô hiệu hóa side effect hoặc dùng fake dependencies** trước khi khởi động worker. Đây là bước bắt buộc trong kế hoạch kiểm thử nghiêm túc.

## 26. Thực hành mô hình: nhật ký append-only có checksum

Để thấy vì sao nhật ký hỗ trợ khôi phục, ta xây một mô hình **nhỏ, đơn tiến trình, chỉ ghi những phép gán giá trị**. Đây **không phải DBMS, không có transaction nhiều bản ghi, không xử lý concurrent writers và không đủ tính năng để bảo vệ dữ liệu production**.

### 26.1. Đặc tả toy log

Một record logic:

~~~json
{
  "seq": 3,
  "operation": "set",
  "key": "L42:lesson-7",
  "value": "completed"
}
~~~

Mỗi record có:

- `seq`: số thứ tự tăng dần.
- `operation="set"`: phép gán tuyệt đối.
- `key` và `value`: trạng thái cần ghi.
- `sha256` của payload theo encoding đã chuẩn hóa trong ví dụ.

Ghi lại `set(key,value)` có lợi hơn `increment counter` trong mô hình phát lại, vì nếu vô tình replay cùng record nhiều lần, phép gán cùng giá trị **không cộng thêm một lượt**. Tuy nhiên, việc replay nhiều lần vẫn cần quy tắc sequence/checkpoint rõ ràng khi log có nhiều phiên bản hoặc side effect khác.

### 26.2. Chuyển record thành bytes

~~~python
import hashlib
import json


def encode_record(seq: int, key: str, value: str) -> bytes:
    if seq < 1 or not key:
        raise ValueError("seq và key không hợp lệ")

    payload = {
        "seq": seq,
        "operation": "set",
        "key": key,
        "value": value,
    }
    # Cách biểu diễn ổn định cho toy format.
    payload_bytes = json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")

    envelope = {
        "payload": payload,
        "sha256": hashlib.sha256(payload_bytes).hexdigest(),
    }
    return (
        json.dumps(
            envelope,
            sort_keys=True,
            ensure_ascii=False,
            separators=(",", ":"),
        ).encode("utf-8")
        + b"\n"
    )
~~~

JSON Lines ở đây là **định dạng giảng dạy**, không có bảo đảm giống binary WAL của một DBMS. Chuỗi hash giúp kiểm tra sự thay đổi byte của payload theo encoding đã chọn, **không xác thực người ghi** vì không dùng khóa/chữ ký.

### 26.3. Append và yêu cầu flush bền vững

~~~python
import os
from pathlib import Path


def append_record(path: Path, record_bytes: bytes) -> None:
    if not record_bytes.endswith(b"\n"):
        raise ValueError("Record thiếu dấu kết thúc")

    with path.open("ab") as log:
        log.write(record_bytes)
        log.flush()
        os.fsync(log.fileno())
~~~

Trong mô hình **một writer** và storage tuân thủ hợp đồng, hàm yêu cầu đưa record xuống lớp lưu trữ trước khi trả. Nhưng:

- Nếu process crash **trong lúc ghi**, có thể còn record dở.
- Nếu nhiều process cùng append, cần cơ chế đồng bộ và framing riêng.
- Nếu phải tạo mới log file, còn vấn đề độ bền của **directory metadata** theo nền tảng.
- Nếu muốn nhiều field thay đổi **nguyên tử**, một record `set` đơn lẻ chưa đủ.

Vì vậy không được sao chép hai hàm này làm engine giao dịch.

### 26.4. Replay chỉ những record hợp lệ

~~~python
import hashlib
import json
from pathlib import Path


def canonical_payload_bytes(payload: dict) -> bytes:
    return json.dumps(
        payload,
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    ).encode("utf-8")


def replay_log(path: Path) -> tuple[dict[str, str], int]:
    state: dict[str, str] = {}
    last_seq = 0

    if not path.exists():
        return state, last_seq

    with path.open("rb") as stream:
        for raw_line in stream:
            if not raw_line.endswith(b"\n"):
                # Fail closed: không tự coi record bị cắt là commit.
                raise IOError("Record cuối chưa hoàn chỉnh")

            try:
                envelope = json.loads(raw_line.decode("utf-8"))
                payload = envelope["payload"]
                expected_hash = envelope["sha256"]
                actual_hash = hashlib.sha256(
                    canonical_payload_bytes(payload)
                ).hexdigest()

                if expected_hash != actual_hash:
                    raise ValueError("Checksum không khớp")
                if (
                    payload["operation"] != "set"
                    or not isinstance(payload["key"], str)
                    or not isinstance(payload["value"], str)
                    or type(payload["seq"]) is not int
                    or payload["seq"] != last_seq + 1
                ):
                    raise ValueError("Record sai schema hoặc sequence")
            except (
                UnicodeError,
                json.JSONDecodeError,
                KeyError,
                TypeError,
                ValueError,
            ) as error:
                raise IOError(
                    "Nhật ký không hợp lệ; cần điều tra phục hồi"
                ) from error

            state[payload["key"]] = payload["value"]
            last_seq = payload["seq"]

    return state, last_seq
~~~

Hàm kiểm tra checksum và sequence, rồi áp dụng những **phép gán**. Nếu gặp record bị cắt hoặc không hợp lệ, nó **báo lỗi thay vì tự bỏ qua ở giữa log**. Một engine production có thể có quy tắc riêng về **torn tail, stable prefix, redo/undo và record commit**, nên không thể suy ra rằng mọi record dở nên được bỏ qua tùy ý.

### 26.5. Chạy thử mô hình trên dữ liệu giả

~~~python
from pathlib import Path
from tempfile import TemporaryDirectory

with TemporaryDirectory() as folder:
    log_path = Path(folder) / "progress.log"

    append_record(
        log_path, encode_record(1, "L42:lesson-1", "completed")
    )
    append_record(
        log_path, encode_record(2, "L42:lesson-2", "completed")
    )

    recovered_state, recovered_seq = replay_log(log_path)
    assert recovered_seq == 2
    assert recovered_state == {
        "L42:lesson-1": "completed",
        "L42:lesson-2": "completed",
    }
~~~

Đoạn thử tạo file trong thư mục tạm và gọi các hàm ở trên. Nó minh họa **replay state từ một log hợp lệ**, không phải kiểm thử mất điện thật hoặc chứng minh `fsync` đúng trên mọi thiết bị.

### 26.6. Bất biến của mô hình

Với những record hợp lệ có sequence \(1,\ldots,n\):

\[
\operatorname{Replay}(L_1,\ldots,L_n)
\]

tạo trạng thái chứa **giá trị của lần `set` cuối cho mỗi key**, với giả thiết sequence đúng và không có side effect khác. Nếu record thứ \(i\) thiếu, thuật toán báo lỗi vì chuỗi không liên tục.

### 26.7. Vì sao đây chưa phải WAL chuẩn?

Vì nó thiếu:

- Transaction ID và ranh giới commit.
- Redo/undo nhiều trang và dirty page metadata.
- Concurrency, crash-safe file creation/segment rotation.
- Phân biệt update chưa commit và đã commit.
- Checkpoint/recovery metadata.
- Đồng bộ nhiều file/volume.
- Phát hiện và xử lý những lỗi I/O phức tạp.
- Backup, retention, encryption, replication.

**Bài học quan trọng là mô hình hóa đúng thứ tự và dữ liệu cần để replay**, không phải viết một storage engine đầy đủ trong vài chục dòng Python.

## 27. Checkpoint và snapshot trong một ứng dụng nhỏ

Nếu replay log từ đầu mỗi lần khởi động, thời gian có thể tăng theo **tổng số record kể từ ngày đầu**. Một snapshot trạng thái có thể giúp giới hạn phần cần replay.

### 27.1. Snapshot kèm sequence

~~~json
{
  "last_applied_seq": 1000,
  "state": {
    "L42:lesson-1": "completed",
    "L42:lesson-2": "completed"
  }
}
~~~

Khi khởi động lại:

1. Đọc snapshot hợp lệ tới sequence 1000.
2. Tìm log record từ **1001 trở đi** trong chuỗi đúng.
3. Replay theo thứ tự để cập nhật state.

### 27.2. Điểm nguy hiểm khi snapshot và log là hai file

Nếu:

~~~text
1. Snapshot state tới seq=1000
2. Xóa log cũ tới seq=1000
~~~

nhưng snapshot chưa được ghi/sync bền vững trước lúc xóa log, crash có thể làm **mất cả state gốc lẫn log cần thiết**.

Thứ tự an toàn hơn ở mức ý tưởng:

~~~text
Create snapshot temp at seq=1000
Validate/sync snapshot
Publish snapshot atomically theo storage API
Validate backup/snapshot reference
Only then consider log truncation, after all dependencies checked
~~~

Đây không phải thủ tục trực tiếp cho mọi DBMS; cần tuân theo engine của hệ thống thực.

### 27.3. Generation number và manifest

Thay vì sửa đè một tệp snapshot duy nhất, có thể tạo:

~~~text
snapshot-0001000.json
snapshot-0002000.json
manifest-current.json
~~~

Metadata chứa sequence/filename/checksum để biết bản nào có hiệu lực. Cần bảo đảm **manifest và snapshot** có một quy tắc atomic publish/rollback rõ; một manifest tham chiếu tới file chưa sync là một dạng crash bug.

### 27.4. Checkpoint phải thống nhất với luồng xử lý

Giả sử cập nhật hai key cùng transaction:

~~~text
student.L42.score = 9
student.L42.status = "completed"
~~~

Snapshot có score mới nhưng status cũ có thể không thỏa invariant. Cần lấy snapshot **ở ranh giới transaction** hoặc có cơ chế nhất quán phù hợp, không đơn giản serialize một dictionary mutable **trong lúc thread khác đang sửa**.

### 27.5. Chi phí recovery

Nếu checkpoint tại LSN \(c\), crash ở LSN \(n\), công việc replay đơn giản có thể xấp xỉ:

\[
O(n-c)
\]

theo số record cần duyệt, cộng chi phí đọc snapshot và áp dụng cập nhật. Nhưng trong engine thực còn metadata, random I/O, undo/redo, index và nhiều cấu trúc khác.

### 27.6. Snapshot cũ không thay thế archive log

Snapshot ở mốc T nếu không có log sau T chỉ cho phép phục hồi gần mốc T. Muốn đạt RPO thấp trong khoảng giữa các snapshot, cần **log archive hoặc cơ chế bền vững tương đương**.

## 28. Phục hồi đồng bộ giữa DB, tệp và công việc ngoài hệ thống

Một cơ sở dữ liệu có thể phục hồi chính xác nhưng **nền tảng học tập vẫn sai** nếu object storage/queue/payment provider ở trạng thái khác.

### 28.1. Ranh giới giao dịch

~~~text
DB transaction COMMIT
        |
        +-- ghi row submission
        +-- ghi outbox event

Object storage:
        +-- tệp bài nộp gốc

Queue:
        +-- công việc chấm bài

Email provider:
        +-- thông báo kết quả
~~~

Không được mặc định một lệnh rollback của DB có thể **thu hồi file đã xóa, message đã gửi hoặc email đã phát**.

### 28.2. Một chu trình tiếp nhận tệp an toàn hơn

Một thiết kế có thể:

1. Upload tệp vào một **object key tạm/phiên bản bất biến**.
2. Xác minh checksum/kích thước và quyền.
3. Trong DB transaction, ghi **tham chiếu tới object version** và trạng thái nhận.
4. Commit transaction.
5. Dùng outbox để phát job chấm.

Nếu crash trước DB commit, có thể còn object **mồ côi** cần cleanup theo retention. Nếu crash sau commit trước outbox publish, publisher có thể phát lại; worker phải idempotent.

### 28.3. Restore DB phải kiểm tra object version

Giả sử DB backup ngày 10 tham chiếu version V1 của tệp, còn ngày 12 object bị thay bằng V2. Nếu chỉ restore DB ngày 10 và tải “object mới nhất”, kết quả có thể **không khớp bài nộp đã chấm**.

Giải pháp tùy hệ thống: **version ID, immutable object key, checksum và backup object cùng phạm vi**, có kế hoạch retention phù hợp.

### 28.4. Khôi phục queue từ nguồn bền vững

Một queue có thể mất trạng thái theo sự cố riêng. Nếu DB có **outbox và operation state**, hệ thống có thể tái tạo job cần chạy, với **ID cố định** để worker không áp dụng side effect trùng.

Không được tự động gửi lại **mọi sự kiện lịch sử** vào một consumer đang phát email thật mà không có cơ chế replay-safe.

### 28.5. External payment

Nếu service đã gọi payment provider trước crash rồi backup DB về mốc cũ, provider có thể vẫn giữ **giao dịch đã thanh toán**. DB phục hồi không thể tự suy “không còn payment row” thành “khách chưa bị trừ tiền”.

Cần **tra cứu bằng payment operation ID**, đối soát statement/ledger từ provider và sửa trạng thái theo nghiệp vụ.

### 28.6. Chế độ replay

Khi tái dựng projection hoặc worker state từ event log, nên có phân biệt:

~~~text
REPLAY_MODE:
  rebuild local state
  do not reissue external irreversible side effects

LIVE_MODE:
  process new messages with idempotency rules
~~~

Nhưng việc phân loại **side effect nào được phép replay** phải do thiết kế nghiệp vụ quyết định, không chỉ một cờ Boolean rải rác.

### 28.7. Recovery phải bao gồm trạng thái “chưa biết”

Nếu trước crash có operation đang ở `PAYMENT_UNKNOWN`, restore cần giữ đủ ID để **đối soát**, không tự chuyển thành `FAILED` rồi tạo một khoản thu mới. Đây là giao điểm giữa kiến thức **mạng timeout** và **dữ liệu bền vững**.

## 29. Case study: phục hồi nền tảng học tập sau xóa nhầm

Giả sử hệ thống học tập có:

- DB chính quản lý khóa học, học viên, bài nộp và điểm.
- Object storage chứa tệp bài nộp gốc.
- Queue/worker chấm bài bất đồng bộ.
- Search index được sinh lại từ DB.
- Backup full hằng ngày, lưu WAL archive liên tục theo quy trình.

### 29.1. Mô tả sự cố

Ngày 29/11 lúc 14:05, một lệnh cập nhật cấu hình sai dẫn tới **xóa 2.000 row bài nộp**. Lệnh đã commit. Đến 14:40 mới phát hiện. Trong 35 phút ấy, vẫn có **180 lượt nộp mới hợp lệ**.

~~~text
01:00                   14:05                 14:40
 |-----------------------|---------------------|
 Full backup            DELETE sai           Phát hiện
 |<-------- archived WAL có chuỗi liên tục -------->|
                          |
              180 submissions mới hợp lệ sau mốc lỗi
~~~

Tất cả số lượng và thời gian là **ví dụ giả định**, không chỉ một hệ thống thật.

### 29.2. Vì sao crash recovery không giúp?

Lệnh `DELETE` đã được **COMMIT hợp lệ** dưới góc nhìn DBMS. Nếu restart DB, WAL/crash recovery có nhiệm vụ giữ các transaction đã commit theo bảo đảm, **kể cả transaction xóa sai**.

Muốn đảo sai sót logic, cần **PITR, backup/version history hoặc thao tác bù có kiểm soát**.

### 29.3. Vì sao không restore production thẳng về 14:04?

Nếu toàn bộ DB quay về 14:04, 180 lượt nộp mới hợp lệ sau 14:05 có thể **bị mất trong nhánh được phục hồi**, cùng các thay đổi khác như đăng ký tài khoản, chấm điểm và cấu hình.

Nên xem xét **restore tại môi trường phụ**, tìm 2.000 row bị xóa và **merge có kiểm soát** về production. Việc merge có thể khó nếu có khóa ngoại, index, event hoặc quyền đã thay đổi sau thời điểm đó.

### 29.4. Bước bảo toàn bằng chứng

Trước khi sửa:

1. Xác định chính xác thao tác xóa và thời điểm.
2. Sao lưu/giữ bản hiện tại trước khi thử merge.
3. Giữ WAL/log cần thiết và ngăn retention xóa mốc đang điều tra.
4. Đóng băng quyền hoặc đường chạy gây lỗi theo quy trình.
5. Ghi incident ID, người phê duyệt, phạm vi ảnh hưởng.

Không nên “chạy lại migration và hy vọng” mà không biết trạng thái đang có.

### 29.5. Restore bản phụ

~~~text
Full backup 01:00
       |
       v
Restore to isolated recovery DB
       |
       v
Replay archive tới trước DELETE sai
       |
       v
Kiểm tra số row và tham chiếu tệp
       |
       v
Export các row bị mất có kiểm soát
~~~

**Không bật worker gửi email hoặc gọi payment provider** trên DB phụ.

### 29.6. Tìm dữ liệu cần bù

Giả sử mỗi submission có một ID duy nhất và thuộc người học. So sánh:

- Tập ID trên bản DB phục hồi trước lỗi.
- Tập ID hiện tại trên production.

Xác định **những ID bị mất do DELETE sai**, không khôi phục mù mọi row khác nhau vì có thể có **xóa/hủy hợp lệ** sau mốc 14:04.

### 29.7. Kiểm tra tệp liên quan

Mỗi row có thể tham chiếu:

~~~text
submission_id: S-917
object_key: submissions/S-917.bin
object_version: V3
sha256: ...
~~~

Restore row mà object đã bị xóa không đem lại bài nộp đầy đủ. Cần xác minh **version và checksum** của các object trước khi phục hồi tham chiếu.

### 29.8. Merge và ràng buộc dữ liệu

Một kế hoạch merge an toàn phải xử lý:

- Foreign key.
- Unique constraint.
- Trạng thái submission/score.
- Tính hợp lệ của attempt version.
- Cập nhật đồng thời đang diễn ra.
- Event/outbox sau khi bù dữ liệu.

Nếu dùng một transaction lớn, phải cân nhắc khóa và ảnh hưởng latency. Nếu chia nhiều transaction, cần **ID/marker phục hồi và khả năng chạy lại an toàn**.

### 29.9. Không phát lại email “đã chấm xong” cho mọi row

Nếu khôi phục 2.000 row trong DB rồi phát tất cả event `SubmissionCreated` như sự kiện mới, học viên có thể nhận **2.000 email/notification trùng**.

Phân biệt:

- Dữ liệu được **rebuild**.
- Sự kiện cần **đồng bộ projection**.
- Side effect ngoại vi **không được phát lại**.

### 29.10. Đối soát 180 lượt nộp mới

Sau merge, cần xác nhận:

\[
\text{Valid submissions current}
\supseteq
\text{180 lượt nộp hợp lệ sau sự cố}
\]

và các row được phục hồi không làm trùng những ID đã tồn tại.

### 29.11. Kiểm tra nghiệp vụ

Các phép kiểm tra:

- Số lượng 2.000 row bị xóa được phục hồi theo danh sách sự cố.
- 180 lượt nộp mới vẫn tồn tại.
- Mọi submission có owner hợp lệ.
- Mọi object reference có object/version tương ứng.
- Không tạo điểm trùng khi worker đọc lại job.
- Các API xem bài nộp, chấm điểm và thống kê hoạt động.
- Audit incident/restore không lộ dữ liệu riêng tư.

### 29.12. Đo RPO/RTO của sự cố

Nếu restore bản phụ thành công nhưng merge và validation mất 4 giờ, **thời gian người dùng được phục vụ đúng** phải được đo theo phạm vi RTO đã định.

Nếu mọi lượt nộp tốt đều được giữ, **mất dữ liệu hiệu dụng** có thể bằng không đối với tập dữ liệu mục tiêu sau reconciliation, nhưng không nên tuyên bố “RPO=0 toàn hệ” nếu vẫn còn dữ liệu khác chưa kiểm.

### 29.13. Nếu backup/log thiếu

Nếu archived WAL có gap đúng trong khoảng cần PITR, phải báo **đường phục hồi này không đáp ứng target**. Những lựa chọn còn lại có thể gồm:

- Backup/snapshot cũ hơn.
- Bản khác từ object version hoặc nguồn dữ liệu riêng.
- Replica chậm còn trước điểm lỗi (nếu còn và hợp lệ).
- Event lịch sử đủ để rebuild.
- Thu thập lại dữ liệu từ phía người dùng trong phạm vi được phép.

Không tự tạo lại điểm số hoặc câu trả lời không có bằng chứng.

### 29.14. Nếu ransomware tấn công thay vì xóa nhầm

Khi credentials production có thể đã bị chiếm:

1. Cô lập các hệ bị ảnh hưởng.
2. Bảo vệ bản backup độc lập/immutable và key.
3. Xác định **mốc sạch** và phạm vi dữ liệu bị sửa.
4. Dựng môi trường sạch, thay credentials theo quy trình.
5. Restore, quét/kiểm chứng, chỉ mở network khi đã sẵn sàng.
6. Giám sát nguy cơ tái nhiễm và hành vi bất thường.

Chỉ restore dữ liệu vào cùng môi trường bị xâm nhập **mà không xử lý nguyên nhân tấn công** có thể khiến bản phục hồi tiếp tục bị phá.

### 29.15. Sau sự cố: cải thiện hệ thống

Các việc có thể làm:

- Thêm quyền tối thiểu và phê duyệt cho mass delete.
- Thêm soft delete/versioning khi hợp lý.
- Kiểm tra backup/log archive liên tục.
- Thử PITR ở nhiều mốc hơn.
- Lưu ID và snapshot consistency metadata.
- Cập nhật runbook/đào tạo nhân sự.
- Đo RTO thực tế và tối ưu bước chậm nhất.

### 29.16. Bài học từ case study

Một hệ thống khôi phục tốt không chỉ có file backup. Nó có **chuỗi dữ liệu đầy đủ, mốc đáng tin, cách trích xuất/merge đúng, bảo vệ side effect và phép kiểm tra nghiệp vụ**.

## 30. Những hiểu lầm phổ biến

| Nhận định sai | Vì sao sai | Cách hiểu chính xác |
| --- | --- | --- |
| “Ghi vào RAM là bền vững.” | RAM có thể mất khi crash/mất điện. | Cần hợp đồng lưu trữ. |
| “`write()` trả về là đã an toàn trước mất điện.” | Có thể chỉ tới buffer/cache. | Hiểu flush/fsync và storage. |
| “`flush()` giống `fsync()`.” | Giải quyết hai tầng buffer khác nhau. | Kiểm tra đúng API/OS. |
| “COMMIT luôn sống qua mọi thảm họa.” | Phụ thuộc cấu hình, lỗi và miền lưu trữ. | Nêu durability contract và backup. |
| “WAL là log text của ứng dụng.” | WAL có record/ordering phục hồi đặc thù. | Phân biệt recovery log và observability log. |
| “Audit log đủ để dựng lại database.” | Có thể không chứa toàn bộ state/transaction. | Đánh giá dữ liệu và replay contract. |
| “Event sourcing và WAL cùng một thứ.” | Ngữ nghĩa và schema khác. | Phân biệt business events và storage redo. |
| “Redo nghĩa là gọi lại HTTP handler.” | Redo thường ở storage engine. | Không làm lại external side effect. |
| “Sau checkpoint có thể xóa toàn log cũ.” | Có thể còn transaction/replica/backup phụ thuộc. | Dùng retention do engine quản lý. |
| “Checkpoint là backup.” | Có thể chỉ là mốc metadata nội bộ. | Backup phải restore độc lập phù hợp. |
| “Snapshot là bản copy độc lập hoàn toàn.” | CoW snapshot có thể chia sẻ cùng storage. | Xem failure domain. |
| “Snapshot volume luôn consistent với ứng dụng.” | Có thể chỉ crash-consistent. | Phối hợp DB/ứng dụng. |
| “Snapshot DB bao gồm mọi file bài nộp.” | Object storage là tài nguyên khác. | Backup toàn nguồn có thẩm quyền. |
| “Mỗi bản incremental tự restore một mình.” | Có thể phụ thuộc full + incremental trước đó. | Kiểm tra chain. |
| “Differential là đổi từ bản ngày trước.” | Thường tính từ full base. | Phân biệt với incremental. |
| “Full backup nghĩa là cả hệ thống.” | Phạm vi có thể chỉ một DB. | Có manifest/scope rõ. |
| “Có backup là khôi phục được.” | Có thể corrupt, thiếu key, chain, quyền. | Restore test thực tế. |
| “Checksum PASS chứng minh dữ liệu đúng nghiệp vụ.” | Hash chỉ kiểm byte so expected. | Thêm semantic checks. |
| “Hash nằm cạnh backup chống attacker sửa.” | Attacker có thể thay cả hash. | Xác thực manifest/phân quyền. |
| “PITR không cần base backup.” | Nhiều hệ cần base + log chain. | Xác định quy trình DBMS. |
| “Có mọi WAL thì restore tới bất kỳ timestamp nào.” | Còn cần base, timeline, metadata và semantics target. | Kiểm chứng PITR target. |
| “Một câu DELETE commit sai sẽ bị crash recovery undo.” | Crash recovery giữ transaction đã commit. | PITR/compensation. |
| “Restore về hôm qua không mất dữ liệu tốt hôm nay.” | Có thể làm mất transaction hợp lệ mới. | Restore phụ và merge khi thích hợp. |
| “Replica là backup.” | Delete/corruption có thể lan. | Có lịch sử độc lập/PITR. |
| “Synchronous replica luôn zero loss mọi lỗi.” | Phụ thuộc quorum/durability/failure model. | Nêu bảo đảm cụ thể. |
| “HA nghĩa là DR.” | HA và DR khác phạm vi/thời gian. | Đặt RPO/RTO riêng. |
| “RTO bằng thời gian copy backup.” | Còn setup, replay, validation, cutover. | Đo end-to-end. |
| “RPO 5 phút đạt được với backup ngày một lần.” | Có thể mất gần một ngày. | Thêm archive/replication phù hợp. |
| “Backup 3-2-1 với cùng admin credential là đủ.” | Lỗi tài khoản có thể ảnh hưởng cả ba bản. | Phân tách quyền/failure domains. |
| “Versioning luôn chống mọi thao tác xóa.” | Quyền/admin và chế độ lưu trữ khác nhau. | Immutability/retention đúng. |
| “Mã hóa backup là xong.” | Key có thể mất hoặc không có quyền restore. | Kiểm thử key recovery. |
| “Giữ backup mãi là an toàn nhất.” | Rủi ro privacy/pháp lý/chi phí. | Retention có mục tiêu và quyền. |
| “Restore test có thể bật mọi worker.” | Có thể phát lại email/payment. | Cô lập external side effects. |
| “DB restore đúng là hệ thống đã sẵn sàng.” | Index, object, queue, secrets có thể thiếu. | Validate toàn ứng dụng. |
| “Có log thì không cần backup.” | Log có thể mất cùng disk và không đủ base. | Kết hợp log + backup. |
| “Backup mới nhất luôn tốt nhất.” | Có thể chứa corruption/xóa nhầm. | Chọn mốc sạch và verify. |
| “Khôi phục xong là hết việc.” | Còn đối soát, kiểm lỗi, update runbook. | Post-restore validation/audit. |

### 30.1. Cách phản biện một đề xuất restore

Khi nghe “đã có bản snapshot ở 12:00, chỉ cần restore”, hãy hỏi:

1. Snapshot có **application-consistent** không?
2. Nó nằm ở **miền lỗi độc lập** với nguồn chính không?
3. Muốn đạt RPO nào; dữ liệu 12:00 tới hiện tại thì sao?
4. Có đủ **WAL/archive/timeline** để PITR không?
5. Có **tệp, queue, cấu hình và key** ngoài DB phải phục hồi không?
6. Thử restore trước đây có **bằng chứng PASS** không?
7. Sau restore, **side effect ngoài** nào cần đối soát?

Không trả lời được những câu hỏi ấy thì lời đề xuất chưa đủ để thực thi an toàn.

## 31. Bài tập thực hành có hướng dẫn giải

### Bài 1 — RAM và dữ liệu bền vững

**Đề:** Một biến `score=9` chỉ tồn tại trong RAM của process. Process bị kill. Có thể khẳng định điểm sẽ còn sau khi khởi động lại không?

**Gợi ý giải:** Không. Giá trị RAM không tự có tính bền vững. Cần cơ chế lưu có hợp đồng durability, ví dụ DB transaction được commit phù hợp.

### Bài 2 — Phân loại lỗi

**Đề:** So sánh process crash và mất toàn bộ ổ lưu trữ. WAL cùng trên ổ DB giúp gì trong mỗi trường hợp?

**Gợi ý giải:** WAL có thể giúp **crash recovery** nếu log/data liên quan còn đọc được. Nếu toàn ổ chứa cả log lẫn data mất, cần **backup/replica hay nguồn khác ở miền lỗi độc lập**.

### Bài 3 — Transaction committed

**Đề:** Transaction xóa nhầm 10.000 row đã COMMIT, sau đó DB restart. Crash recovery có tự undo thao tác xóa ấy không?

**Gợi ý giải:** Không theo mục tiêu thông thường của crash recovery: transaction đã commit phải được giữ theo hợp đồng. Muốn đảo lỗi logic cần PITR/version/compensation.

### Bài 4 — WAL trước data

**Đề:** Vì sao phải bảo đảm log cần thiết bền vững trước khi flush data page chứa thay đổi chưa được bảo vệ?

**Gợi ý giải:** Nếu data page đã đổi mà log chưa đủ để phục hồi, crash có thể để lại trạng thái không thể redo/undo đúng. WAL áp đặt thứ tự cần thiết để recovery biết cách xử lý.

### Bài 5 — LSN

**Đề:** LSN 105 có chắc tương ứng 10:05 sáng không?

**Gợi ý giải:** Không. LSN là thông tin thứ tự/vị trí trong log theo DBMS, không phải timestamp tường.

### Bài 6 — REDO và UNDO

**Đề:** T1 tăng counter 10→12 và commit; T2 tăng 12→17 nhưng crash trước commit. Giá trị hợp lệ sau recovery theo mô hình là gì?

**Gợi ý giải:** 12. Giữ ảnh hưởng T1 và không để ảnh hưởng T2 chưa commit thành kết quả cuối.

### Bài 7 — Crash sau commit, trước data flush

**Đề:** Vì sao một hệ WAL có thể phục hồi transaction commit dù data page mới chưa nằm trên disk?

**Gợi ý giải:** Nếu log/commit record cần thiết đã bền vững, engine có thể **REDO** cập nhật từ log sau crash theo thuật toán.

### Bài 8 — `flush` và `fsync`

**Đề:** Trong Python, gọi `file.flush()` có chứng minh chống mất điện không?

**Gợi ý giải:** Không. Nó đẩy buffer của Python tới tầng OS; cần cơ chế sync/storage thích hợp, và ngay cả vậy còn phụ thuộc hợp đồng filesystem/thiết bị.

### Bài 9 — Atomic rename

**Đề:** Thay file bằng `os.replace` có tự tạo transaction nguyên tử cho cả `scores.json` và `progress.json` không?

**Gợi ý giải:** Không. Một thay thế file theo API không tự gộp hai file. Cần giao thức state/version/manifest hoặc storage transaction phù hợp.

### Bài 10 — Torn record

**Đề:** Log append có record cuối chỉ ghi một nửa rồi mất điện. Recovery có nên tự coi nửa record ấy là committed không?

**Gợi ý giải:** Không. Cần record framing, checksum/commit marker và quy tắc recovery của engine; mô hình toy ở bài **báo lỗi**, không tự diễn giải record cắt dở thành thay đổi hợp lệ.

### Bài 11 — Phân biệt log

**Đề:** Log ứng dụng có dòng “UPDATE score succeeded” đủ để tái tạo DB transaction cùng indexes/constraints không?

**Gợi ý giải:** Không mặc định. Log ứng dụng có thể thiếu payload, sequence và transaction semantics. Phải dùng cơ chế backup/recovery hoặc event log được thiết kế để replay thật.

### Bài 12 — Checkpoint

**Đề:** Sau một fuzzy checkpoint ở LSN 200, có thể xóa mọi record trước 200 không?

**Gợi ý giải:** Không tự động. Có thể còn dirty pages, transactions, replicas hoặc PITR cần log cũ. Chỉ dọn log theo cơ chế dependency-aware của DBMS.

### Bài 13 — Checkpoint và snapshot

**Đề:** Checkpoint DBMS có tự là một bản backup độc lập để mang sang máy khác không?

**Gợi ý giải:** Không. Nó thường là mốc/metadata phục vụ recovery; snapshot/backup cần cơ chế xuất dữ liệu và bảo đảm khác.

### Bài 14 — Crash-consistent snapshot

**Đề:** Storage snapshot lấy giữa khi DB đang ghi. Nó chắc chắn application-consistent?

**Gợi ý giải:** Không. Có thể chỉ crash-consistent; DB có thể cần WAL recovery. Phải dùng quy trình snapshot/backup do DBMS và storage hỗ trợ.

### Bài 15 — DB và object storage

**Đề:** DB snapshot chứa tham chiếu tới tệp S17 nhưng object đã bị xóa. Restore DB có giúp mở lại nội dung S17 không?

**Gợi ý giải:** Không. Phải có object/version backup tương ứng và kiểm tra reference.

### Bài 16 — Copy-on-write snapshot

**Đề:** Một snapshot CoW tạo tức thời và không copy hết data ngay. Nó đã được lưu ở nơi độc lập với ổ chính chưa?

**Gợi ý giải:** Không mặc định. Snapshot có thể chia sẻ cùng storage và mất khi storage hỏng; cần copy/replicate độc lập nếu mục tiêu là disaster recovery.

### Bài 17 — Full backup

**Đề:** Full backup của `learning-db` có đương nhiên bao gồm secret của ứng dụng và object storage?

**Gợi ý giải:** Không. “Full” chỉ có nghĩa toàn bộ **phạm vi được chọn** theo công cụ. Manifest/runbook phải liệt kê những nguồn cần bảo vệ.

### Bài 18 — Incremental chain

**Đề:** Có F0, I1, I2, I3. Nếu I2 bị mất, có thể khôi phục tới I3 theo chuỗi incremental đơn giản không?

**Gợi ý giải:** Không nếu I3 phụ thuộc I2 và không có đường khác. Restore cần F0+I1+I2+I3.

### Bài 19 — Differential

**Đề:** Có full F0 và differential D1, D2, D3 đều tính từ F0. Để phục hồi tới D3 cần những bản nào theo mô hình?

**Gợi ý giải:** F0 và D3, không cần D1/D2 cho restore point ấy.

### Bài 20 — Backup logical/physical

**Đề:** Logical dump và physical backup khác nhau thế nào về mức biểu diễn?

**Gợi ý giải:** Logical biểu diễn schema/row/đối tượng logic; physical biểu diễn cấu trúc lưu trữ của DBMS. Portability, tốc độ và điều kiện restore khác nhau.

### Bài 21 — Manifest

**Đề:** Vì sao nên lưu backup ID, source, timestamp UTC, chain và key reference thay vì chỉ tên `backup.zip`?

**Gợi ý giải:** Metadata giúp chọn đúng phạm vi/mốc, dựng chain, giải mã và kiểm tra nguồn gốc. Tên file không đủ chứng minh restore.

### Bài 22 — SHA-256

**Đề:** Backup và bản copy có SHA-256 giống nhau theo manifest. Đó đã là bằng chứng ứng dụng chạy đúng sau restore chưa?

**Gợi ý giải:** Chưa. Hash kiểm tính toàn vẹn byte so giá trị tham chiếu, không kiểm schema, tính nhất quán transaction hoặc business invariants.

### Bài 23 — Kẻ tấn công sửa cả hash

**Đề:** Nếu attacker thay cả backup và file checksum, checksum có tự phát hiện giả mạo không?

**Gợi ý giải:** Không. Cần bảo vệ nguồn manifest, chữ ký/MAC nếu phù hợp và phân quyền/chống sửa kho.

### Bài 24 — PITR

**Đề:** Full backup lúc 01:00, archived WAL liên tục tới 16:00. Xóa nhầm commit 14:05. Có thể phục hồi mốc trước xóa với quy trình PITR không?

**Gợi ý giải:** Có thể nếu DBMS hỗ trợ và **base, log chain, timeline, target và key** hợp lệ. Nên restore ở môi trường phụ rồi kiểm tra trước khi merge/cutover.

### Bài 25 — Timestamp PITR

**Đề:** Nếu transaction xóa và một transaction tốt commit rất gần 14:05, dùng “restore tới 14:05” có rủi ro gì?

**Gợi ý giải:** Có thể bao gồm sai transaction do độ chính xác, timezone, ngữ nghĩa cutoff; nên dùng restore point/LSN/transaction boundary được DBMS hỗ trợ và kiểm tra dữ liệu.

### Bài 26 — PITR và side effect ngoài

**Đề:** Restore DB về trước khi gọi payment API có tự hoàn tiền đã thu không?

**Gợi ý giải:** Không. Payment nằm ngoài transaction DB; cần tra cứu provider và compensation theo nghiệp vụ.

### Bài 27 — RPO theo backup ngày

**Đề:** Full backup đúng 00:00 hằng ngày, không có log archive. Storage mất lúc 23:30. Tổn thất dữ liệu có thể gần bao lâu?

**Gợi ý giải:** Gần 23 giờ 30 phút theo giả định bản full 00:00 hoàn tất và chỉ có bản đó. Không đáp ứng RPO vài phút.

### Bài 28 — RTO cộng các bước

**Đề:** Phát hiện 20 phút, cấp máy 40 phút, restore 80 phút, replay 30 phút, verify 30 phút, cutover 20 phút, thực hiện tuần tự. Tổng thời gian?

**Gợi ý giải:** \(20+40+80+30+30+20=220\) phút. Nếu các bước chồng lấn, phải đo **đường găng thực** chứ không luôn cộng đơn giản.

### Bài 29 — RPO và RTO khác nhau

**Đề:** Hệ thống phục hồi sau 30 phút nhưng mất dữ liệu 2 giờ. RTO và RPO quan sát là gì theo định nghĩa đo giản lược?

**Gợi ý giải:** RTO xấp xỉ 30 phút, RPO thực xấp xỉ 2 giờ trong kịch bản đó. Thời gian khôi phục nhanh không bảo đảm mất ít dữ liệu.

### Bài 30 — Replication

**Đề:** Primary DELETE sai rồi replica làm theo. Replica có thay bản backup trước thời điểm DELETE không?

**Gợi ý giải:** Không. Replication có thể truyền cả lỗi logic hợp lệ. Cần lịch sử độc lập/PITR.

### Bài 31 — Synchronous replication

**Đề:** Chỉ thấy từ “synchronous” trong cấu hình, có thể khẳng định zero data loss dưới mọi sự cố không?

**Gợi ý giải:** Không. Cần biết quorum, ack/disk durability, failover, split brain và failure model.

### Bài 32 — 3-2-1

**Đề:** Ba bản trên ba ổ nhưng cùng một máy bị cháy có đáp ứng mục tiêu phân tách miền lỗi tốt không?

**Gợi ý giải:** Không. Có lỗi chung ở cấp máy/site. Cần bản offsite/độc lập và quyền phù hợp.

### Bài 33 — Cùng tài khoản quản trị

**Đề:** Primary, backup trong cùng cloud account và backup vùng khác đều có thể bị xóa bằng một credential. Rủi ro nào còn?

**Gợi ý giải:** **Compromise của credential** có thể gây mất cả ba bản; cần phân tách quyền, immutable retention hoặc account độc lập theo mối đe dọa.

### Bài 34 — Key mã hóa

**Đề:** Bản backup còn nguyên nhưng KMS/key duy nhất đã bị xóa. Có chắc restore được không?

**Gợi ý giải:** Không. Phải có chính sách key backup/recovery và kiểm thử giải mã bằng quyền phục hồi phù hợp.

### Bài 35 — Retention chain

**Đề:** Vì sao xóa backup theo tuổi file mà không xét dependency có thể phá restore?

**Gợi ý giải:** Các incremental/snapshot có thể phụ thuộc bản cũ hoặc chunk chung; xóa một mắt xích làm chain đứt.

### Bài 36 — Restore test và email

**Đề:** Tại sao không nên bật worker gửi email thật khi khởi động DB restore trong môi trường kiểm thử?

**Gợi ý giải:** Outbox/job cũ có thể bị phát lại và gửi thông báo trùng. Cần cô lập side effect, dùng fake dependency/replay-safe mode.

### Bài 37 — Điểm kiểm tra ứng dụng

**Đề:** DB consistency check báo PASS nhưng 200 file bài nộp bị thiếu. Có thể coi toàn bộ khôi phục PASS không?

**Gợi ý giải:** Không. Restore end-to-end phải kiểm tra **cross-resource references** và chức năng nghiệp vụ. DB hợp lệ không đồng nghĩa application hợp lệ.

### Bài 38 — Checkpoint và độ phức tạp

**Đề:** Log có 1.000.000 record; snapshot hợp lệ tại seq=990.000. Theo mô hình chỉ replay record sau snapshot, cần duyệt bao nhiêu record?

**Gợi ý giải:** \(1{,}000{,}000-990{,}000=10{,}000\) record, cộng chi phí đọc snapshot và metadata. Mô hình thật có thể phức tạp hơn.

### Bài 39 — Snapshot/manifest và crash

**Đề:** Chương trình cập nhật manifest trỏ tới `snapshot-2000` trước khi file snapshot ấy bền vững; mất điện. Rủi ro gì?

**Gợi ý giải:** Manifest có thể trỏ tới file không tồn tại/không hoàn chỉnh. Cần publish snapshot và metadata theo **thứ tự sync/atomicity** được hệ lưu trữ hỗ trợ.

### Bài 40 — Tình huống xóa nhầm có giao dịch mới

**Đề:** Xóa sai lúc 14:05, phát hiện 14:40, có 180 lượt nộp mới đúng trong khoảng này. Nên restore production đè về 14:04 ngay không?

**Gợi ý giải:** Không mặc định. Restore một bản phụ tới mốc sạch, xác định các row bị xóa, **merge/đối soát** có kiểm soát để giữ dữ liệu mới hợp lệ.

### Bài 41 — WAL mất đoạn

**Đề:** Base backup ở LSN 100; archived logs có 101–200, 201–300 và 401–500, thiếu 301–400. Có thể khẳng định PITR tới 450 bằng replay liên tục không?

**Gợi ý giải:** Không. Thiếu một đoạn log cần thiết có thể làm restore chain không hợp lệ.

### Bài 42 — Backup từ replica

**Đề:** Một backup job lấy bản replica đang chậm 30 phút. Có thể coi backup chứa mọi commit trên primary tới thời điểm chạy job không?

**Gợi ý giải:** Không. Phải biết **replication position/lag** và mốc consistency của bản backup.

### Bài 43 — Restore trong môi trường bị xâm nhập

**Đề:** Ransomware đã có quyền admin production. Chỉ restore bản sạch vào cùng máy và dùng lại credential cũ có rủi ro gì?

**Gợi ý giải:** Hệ thống có thể bị tái nhiễm/xóa tiếp. Cần cô lập, xử lý nguyên nhân, thay credentials theo quy trình và dựng môi trường sạch.

### Bài 44 — Nguồn dữ liệu có thẩm quyền

**Đề:** DB phục hồi từ backup nhưng payment provider ghi nhận đã thu tiền. Có thể dựa vào DB không có payment row để thu lại ngay không?

**Gợi ý giải:** Không. Phải đối soát provider theo payment operation ID; dữ liệu DB rollback không thay đổi side effect ở dịch vụ ngoài.

### Bài 45 — Bài thử restore có giá trị

**Đề:** Nhóm A chỉ kiểm tra backup có file và hash; nhóm B còn restore isolated DB, query dữ liệu, kiểm object references và đo RTO. Bằng chứng nào mạnh hơn?

**Gợi ý giải:** Nhóm B, vì kiểm thêm khả năng **khởi động phục hồi và tính đúng nghiệp vụ**. Tuy nhiên vẫn cần kiểm nhiều kịch bản/mốc, không chỉ một lần.

## 32. Checklist thiết kế và kiểm tra khả năng phục hồi

~~~text
[ ] Tôi phân biệt RAM, OS buffer và mốc lưu bền vững.
[ ] Tôi nêu rõ failure model: crash, mất disk, xóa nhầm, ransomware.
[ ] Tôi hiểu atomicity và durability của DBMS là bảo đảm có điều kiện.
[ ] Tôi phân biệt recovery log, application log, audit log và event log.
[ ] Tôi hiểu WAL yêu cầu log cần thiết bền vững trước data page.
[ ] Tôi biết LSN không phải timestamp tường.
[ ] Tôi phân biệt REDO với UNDO và không gọi lại HTTP handler khi redo.
[ ] Tôi biết transaction COMMIT có thể phục hồi dù data page chưa flush.
[ ] Tôi không coi client timeout là bằng chứng transaction chưa commit.
[ ] Tôi hiểu checkpoint giúp giới hạn recovery, không thay backup.
[ ] Tôi không tự xóa log phía trước checkpoint.
[ ] Tôi giám sát WAL archive, gaps và timeline.
[ ] Tôi biết phải giữ base backup và log chain phù hợp cho PITR.
[ ] Tôi phân biệt write/flush/fsync với rename và directory metadata.
[ ] Tôi không coi atomic replace một file là transaction nhiều file.
[ ] Tôi phân biệt crash-consistent với application-consistent snapshot.
[ ] Tôi không coi CoW snapshot trong cùng storage là backup độc lập.
[ ] Tôi hiểu chi phí CoW snapshot tăng khi dữ liệu thay đổi.
[ ] Tôi xác định scope dữ liệu: DB, object, queue, config, secrets.
[ ] Tôi biết snapshot nhiều volume phải phối hợp consistency.
[ ] Tôi phân biệt full, incremental và differential backup.
[ ] Tôi hiểu chuỗi restore phụ thuộc những bản nào.
[ ] Tôi phân biệt logical backup với physical backup.
[ ] Tôi biết backup online cần cơ chế consistency của DBMS.
[ ] Tôi có metadata và manifest cho bản sao.
[ ] Tôi kiểm hash/chữ ký với nguồn manifest đáng tin khi phù hợp.
[ ] Tôi không coi checksum PASS là business correctness PASS.
[ ] Tôi có PITR target rõ và hiểu timeline/timezone/LSN.
[ ] Tôi ưu tiên restore phụ trước khi quyết định merge hoặc cutover.
[ ] Tôi biết restore về quá khứ có thể mất transaction tốt mới hơn.
[ ] Tôi đặt RPO riêng với RTO và đo cả hai.
[ ] Tôi biết RTO phải bao gồm phát hiện, restore, validate và cutover.
[ ] Tôi không coi replication là bản backup chống xóa nhầm.
[ ] Tôi xem xét split brain, lag và cấu hình synchronous replication.
[ ] Tôi có bản sao trong miền lỗi đủ độc lập theo mục tiêu.
[ ] Tôi phân quyền backup/restore/delete theo least privilege.
[ ] Tôi có cơ chế bảo vệ khỏi xóa/sửa backup ngoài chính sách.
[ ] Tôi có kế hoạch phục hồi key mã hóa/KMS.
[ ] Tôi biết retention phụ thuộc backup chain và dữ liệu riêng tư.
[ ] Tôi tính toán dung lượng, network goodput và restore bandwidth.
[ ] Tôi có runbook với người chịu trách nhiệm và điểm dừng.
[ ] Tôi cô lập môi trường test restore khỏi side effect production.
[ ] Tôi kiểm tra schema, business invariants và object references.
[ ] Tôi có cơ chế dedupe job/event khi khôi phục queue.
[ ] Tôi đối soát external side effects sau PITR/restore.
[ ] Tôi kiểm tra cả backup cũ, incremental chain và PITR target.
[ ] Tôi lưu kết quả restore drill, RPO/RTO thực đo và các FAIL.
[ ] Tôi diễn tập phục hồi nhiều lần, không dựa vào tuyên bố backup PASS.
~~~

## 33. Tổng kết: dữ liệu được bảo vệ khi đường khôi phục đã được chứng minh

**Nhật ký** giúp mô tả những thay đổi cần được giữ hoặc đảo theo một giao thức cụ thể; **WAL** tổ chức thứ tự bền vững để DBMS có thể phục hồi sau crash. **Checkpoint** giảm lượng công việc khôi phục, còn **snapshot** tạo một hình ảnh trạng thái theo mốc và mức nhất quán được định nghĩa. **Backup** mang ý nghĩa rộng hơn một bản copy: đó là một tập dữ liệu, metadata, quyền, khóa và quy trình đủ để **khôi phục trong những tình huống lỗi xác định**.

Không công cụ nào thay được tất cả công cụ khác. WAL thường không đủ nếu mất cả storage, replica có thể nhân bản một lần xóa nhầm, snapshot CoW có thể mất cùng array và full backup hằng ngày không tự đạt RPO vài phút. Đối với lỗi logic đã commit, cần **PITR hoặc trích xuất dữ liệu từ bản lịch sử**; đối với workflow nhiều hệ thống, phải đối soát **tệp, queue và side effect ngoài DB**. Những lựa chọn ấy luôn liên quan tới **RPO, RTO, retention, tính độc lập miền lỗi và chi phí vận hành**.

Vì vậy, câu hỏi quan trọng không phải **“có file backup chưa?”** mà là **“với loại lỗi này, lấy bản nào, từ đâu, dùng log và key nào, khôi phục đến trạng thái gì, trong bao lâu, và dựa vào bằng chứng nào để tuyên bố dữ liệu đúng?”**. Một kế hoạch chỉ đáng tin khi **restore, kiểm tra integrity, kiểm tra bất biến nghiệp vụ và diễn tập RPO/RTO** đã được thực hiện trong phạm vi rõ ràng. Đó là nền tảng để xây dựng hệ thống máy tính **không chỉ lưu được dữ liệu lúc bình thường mà còn có thể phục hồi đúng khi những điều kiện bình thường không còn**.
