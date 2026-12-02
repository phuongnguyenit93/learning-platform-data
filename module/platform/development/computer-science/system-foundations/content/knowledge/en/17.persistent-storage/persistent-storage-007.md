# Ghi nhật ký trước (write-ahead logging), điểm kiểm tra và phục hồi sau sự cố

Một hệ quản trị cơ sở dữ liệu có thể đã thay đổi dữ liệu trong bộ nhớ nhưng chưa ghi các trang dữ liệu xuống thiết bị lưu trữ khi máy chủ mất điện hoặc tiến trình bị dừng đột ngột. Để vẫn bảo đảm giao dịch đã xác nhận không bị mất và giao dịch chưa hoàn tất không để lại trạng thái dở dang, hệ thống cần một cơ chế ghi nhận thay đổi có thể phục hồi. **Write-ahead logging (WAL)** giải quyết vấn đề này bằng cách ghi mô tả thay đổi vào log bền vững trước khi ghi trang dữ liệu tương ứng. Khi khởi động lại, hệ thống đọc log để làm lại các thay đổi cần thiết và hoàn tác những thay đổi chưa commit.

WAL thường đi cùng **checkpoint** (điểm kiểm tra), giúp giới hạn lượng log cần xem xét khi phục hồi. Checkpoint ghi lại mốc trạng thái và thông tin phục hồi; nó không thay thế backup và cũng không có nghĩa mọi giao dịch đang chạy đã kết thúc. Một thiết kế WAL đúng cần xác định thứ tự ghi log và data page, thời điểm xác nhận commit, cách flush dữ liệu xuống thiết bị, cách xử lý ghi dở dang và cách phục hồi sau từng loại sự cố.

Trong module **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS**, bài học này kết nối lưu trữ bền vững với bộ nhớ đệm, filesystem, thiết bị lưu trữ, giao dịch và độ tin cậy của hệ thống. Ta sẽ theo dõi log sequence number (LSN), pageLSN, quy tắc write-ahead, commit, checkpoint, quy trình analysis/redo/undo, group commit, bảo vệ trước torn page và phục hồi theo thời điểm.

## 1. Bài toán: dữ liệu trong RAM chưa chắc đã bền vững

Database thường giữ nhiều trang dữ liệu trong buffer pool ở RAM. Khi giao dịch cập nhật một bản ghi, engine có thể sửa trang trong buffer pool và đánh dấu trang đó là dirty. Việc ghi trang dirty xuống file dữ liệu có thể diễn ra sau đó, theo lịch của background writer hoặc cơ chế checkpoint.

Ví dụ, một giao dịch chuyển 100 đơn vị từ tài khoản A sang tài khoản B:

1. Đọc trang chứa số dư A và B.
2. Trừ 100 khỏi A trong buffer pool.
3. Cộng 100 vào B trong buffer pool.
4. Ghi nhận giao dịch commit.
5. Trả kết quả thành công cho client.
6. Các trang dữ liệu có thể được ghi xuống file ở thời điểm muộn hơn.

Nếu hệ thống mất điện sau bước 5 nhưng trước bước 6, client đã nhận xác nhận nhưng file dữ liệu có thể chưa chứa các thay đổi. Nếu không có log bền vững, giao dịch đã commit có thể biến mất sau khởi động lại.

Một vấn đề khác xuất hiện nếu trang A đã được ghi xuống đĩa nhưng trang B chưa được ghi. Sau crash, trạng thái có thể chỉ trừ tiền ở A mà chưa cộng tiền ở B. Database cần phục hồi để đưa dữ liệu về trạng thái nhất quán theo quy tắc giao dịch.

WAL tách hai việc:

- **Ghi log:** ghi mô tả thay đổi theo thứ tự có thể phục hồi.
- **Ghi data page:** ghi các trang dữ liệu đã thay đổi xuống file chính, có thể trễ hơn.

Nhờ vậy, hệ thống không cần ghi đồng bộ mọi data page trước khi trả commit. Nó chỉ cần bảo đảm log đủ bền vững theo quy tắc WAL.

## 2. Write-ahead logging là gì?

**Write-ahead logging** nghĩa là ghi log trước khi ghi dữ liệu mà log mô tả. Trước khi một dirty page được ghi xuống storage, tất cả log record cần thiết để phục hồi trạng thái của trang đó phải được ghi bền vững đến ít nhất LSN tương ứng.

Quy tắc cốt lõi:

> Log record mô tả một thay đổi phải được lưu bền vững trước khi data page chứa thay đổi đó được ghi bền vững.

Với giao dịch cần bảo đảm durability, commit record cũng phải được flush bền vững trước khi database xác nhận commit thành công cho client, theo cấu hình durability mà hệ thống cam kết.

WAL cho phép database:

- Ghi tuần tự vào log, thường hiệu quả hơn nhiều lần ghi rải rác vào data page.
- Hoãn ghi data page mà vẫn giữ khả năng phục hồi.
- Làm lại thay đổi đã commit sau crash.
- Hoàn tác thay đổi chưa commit nếu chúng đã xuất hiện trong data file.
- Hạn chế thời gian phục hồi bằng checkpoint.

WAL là một giao thức về thứ tự và tính bền vững của ghi, không chỉ là một file log văn bản. Log thường là cấu trúc nhị phân có header, loại record, transaction ID, LSN, checksum và payload.

## 3. Những thành phần thường gặp

| Thành phần | Vai trò |
|---|---|
| Transaction manager | Theo dõi trạng thái giao dịch, commit/abort |
| Log manager | Tạo record, cấp LSN, buffer và flush log |
| Buffer pool | Giữ các data page trong RAM |
| Page writer | Ghi dirty page xuống data file |
| Checkpoint manager | Tạo checkpoint và điều phối việc làm sạch page |
| Recovery manager | Phân tích log và phục hồi sau crash |
| Storage layer | Thực hiện ghi, flush và đồng bộ xuống thiết bị |

Luồng dữ liệu khái quát:

~~~text
Transaction
    |
    v
Update data page in buffer pool -----> Dirty page
    |
    v
Create WAL record
    |
    v
Log buffer -> WAL file -> durable storage
                              |
                              | WAL durable before page flush
                              v
                       Data file page
~~~

Thứ tự chính xác giữa cập nhật buffer page và tạo log record phụ thuộc implementation. Điều bắt buộc là log tương ứng phải được bảo đảm bền vững trước khi data page được phép ghi xuống storage.

## 4. Log record, LSN và pageLSN

Mỗi log record mô tả một sự kiện phục hồi, chẳng hạn bắt đầu giao dịch, thay đổi page, commit/abort, compensation record khi undo, checkpoint hoặc cập nhật metadata.

**LSN (Log Sequence Number)** là định danh thứ tự của record trong log. LSN thường tăng đơn điệu theo thứ tự log được tạo, cho phép engine xác định record nào xảy ra trước hoặc sau. LSN có thể là byte offset, cặp segment/offset hoặc một số thứ tự logic; không phải database nào cũng dùng cùng định dạng.

Ví dụ:

~~~text
LSN 100  BEGIN T1
LSN 110  UPDATE T1, page P7, old=A, new=B
LSN 120  UPDATE T1, page P9, old=C, new=D
LSN 130  COMMIT T1
~~~

Trong nhiều thiết kế WAL kiểu ARIES, mỗi data page có **pageLSN**, ghi LSN của log record gần nhất đã được áp dụng vào trang. Nếu page P7 có pageLSN = 110, trạng thái trang đã phản ánh thay đổi tương ứng LSN 110 hoặc một trạng thái mới hơn theo quy tắc của engine.

Khi recovery redo record có LSN \(r\) cho page P:

- Nếu pageLSN của P nhỏ hơn \(r\), thay đổi có thể chưa được phản ánh trên page và cần redo.
- Nếu pageLSN của P lớn hơn hoặc bằng \(r\), page đã phản ánh record đó hoặc trạng thái mới hơn, nên có thể bỏ qua redo record này.

Đây là nguyên tắc khái quát. Engine còn phải xử lý page identity, generation, checksum, record loại đặc biệt và quy tắc riêng của định dạng lưu trữ. pageLSN giúp recovery không áp dụng mù quáng mọi thay đổi nhiều lần.

## 5. Quy tắc WAL khi ghi data page

Giả sử một dirty page có pageLSN bằng 500. Trước khi page được ghi xuống data file, log manager phải bảo đảm log đã được flush đến ít nhất LSN 500.

Một quy trình khái quát:

1. Transaction sửa page trong buffer pool.
2. Engine tạo WAL record với LSN 500.
3. Page được đánh dấu dirty và pageLSN được cập nhật.
4. Page writer muốn ghi page xuống data file.
5. Page writer yêu cầu log manager flush log đến LSN 500.
6. Chỉ sau khi flush hoàn tất, page writer mới được ghi page.

~~~mermaid
sequenceDiagram
    participant T as Transaction
    participant B as Buffer pool
    participant L as Log manager
    participant S as Storage
    T->>B: Sửa page P
    T->>L: Tạo log record LSN 500
    L-->>T: Trả LSN 500
    B->>B: Đánh dấu dirty, pageLSN=500
    B->>L: Yêu cầu flush đến LSN 500
    L->>S: Ghi WAL và đồng bộ
    S-->>L: WAL durable
    L-->>B: Cho phép flush page
    B->>S: Ghi data page P
~~~

Nếu data page được ghi trước WAL, crash có thể làm xuất hiện dữ liệu mới mà log phục hồi tương ứng chưa tồn tại. Recovery sẽ không có đủ thông tin để đưa database về trạng thái đúng. Đây chính là điều WAL ngăn chặn.

## 6. Commit và durability

Khi giao dịch commit, database cần bảo đảm log chứa đầy đủ thông tin để phục hồi giao dịch đó. Với WAL thông dụng:

1. Ghi các log record thay đổi của transaction.
2. Ghi commit record.
3. Flush WAL đến commit record theo chế độ durability đang cam kết.
4. Sau khi flush thành công, xác nhận commit cho client.

Data page chưa cần được ghi xuống data file trước khi trả commit. Nếu crash ngay sau khi client nhận thành công, recovery sẽ redo thay đổi từ WAL.

Nếu crash trước khi commit record được flush, database không thể khẳng định giao dịch đã commit bền vững. Khi recovery, giao dịch có thể được xem là chưa commit và bị undo nếu các thay đổi của nó đã ghi xuống data file.

Client có thể gặp tình huống không biết commit đã thành công hay chưa: request bị ngắt trước khi nhận phản hồi, trong khi server có thể đã flush commit record. Đây là **ambiguous commit outcome**. Ứng dụng cần thiết kế retry an toàn bằng transaction ID, idempotency key hoặc truy vấn trạng thái giao dịch thay vì gửi lại thao tác không kiểm soát.

Một số database cho phép chế độ commit bất đồng bộ hoặc giảm mức flush để đổi lấy latency. Khi đó, server có thể trả thành công trước khi log được bảo đảm trên thiết bị bền vững. Sự cố mất điện có thể làm mất một số giao dịch vừa được xác nhận, dù database vẫn phục hồi được cấu trúc. Vì vậy cần đọc rõ durability contract của cấu hình đang chạy.

WAL hỗ trợ atomicity và durability, nhưng mức bảo đảm cụ thể phụ thuộc cấu hình, storage stack và phạm vi sự cố. Consistency còn phụ thuộc ràng buộc dữ liệu và logic giao dịch.

## 7. Flush log khác với ghi vào page cache

Một lệnh ghi thành công không nhất thiết có nghĩa dữ liệu đã nằm trên phương tiện lưu trữ bền vững. Dữ liệu có thể mới được sao chép vào buffer của ứng dụng, kernel page cache, cache của controller hoặc cache của thiết bị.

Trên Unix-like systems:

- write() thường chỉ xác nhận số byte đã được kernel nhận.
- fdatasync() yêu cầu đồng bộ dữ liệu file và metadata cần để truy xuất dữ liệu.
- fsync() yêu cầu đồng bộ dữ liệu cùng metadata file cần thiết.
- Với một số thao tác tạo/rename file, cần đồng bộ cả directory để bảo đảm thay đổi tên file bền vững theo hợp đồng filesystem.

Các API và semantics cụ thể khác nhau giữa hệ điều hành. Database thường đóng gói logic flush trong storage layer. Nếu ổ đĩa hoặc controller báo hoàn tất flush trước khi dữ liệu thực sự bền vững, database không thể tự khắc phục lời hứa sai từ tầng dưới. Power-loss protection, battery-backed cache hoặc firmware đúng chuẩn giúp tăng độ tin cậy.

## 8. STEAL và FORCE: hai lựa chọn ảnh hưởng recovery

Hai thuộc tính thiết kế thường dùng để mô tả buffer management:

- **STEAL:** buffer manager có thể ghi một dirty page chứa thay đổi của transaction chưa commit xuống data file.
- **NO-STEAL:** không ghi page có thay đổi chưa commit xuống data file.
- **FORCE:** khi transaction commit, buộc ghi tất cả page của transaction xuống data file trước khi xác nhận.
- **NO-FORCE:** không cần ghi tất cả data page tại thời điểm commit; log đủ bền vững để recovery redo sau đó.

Nhiều database dùng chiến lược **STEAL + NO-FORCE** để tận dụng RAM và giảm chi phí commit. Điều này đòi hỏi recovery có cả redo và undo:

| Chính sách | Hệ quả |
|---|---|
| STEAL | Thay đổi chưa commit có thể đã xuất hiện trên data file; cần UNDO sau crash |
| NO-FORCE | Thay đổi đã commit có thể chưa xuất hiện trên data file; cần REDO sau crash |

Nếu dùng NO-STEAL, việc undo sau crash có thể đơn giản hơn nhưng buffer pool bị hạn chế vì phải giữ page chưa commit. Nếu dùng FORCE, commit có thể chậm vì phải ghi nhiều data page đồng bộ. WAL với redo/undo cho phép thiết kế linh hoạt hơn.

## 9. REDO và UNDO

Recovery cần trả lời hai câu hỏi:

- Những thay đổi nào đã commit nhưng chưa chắc được ghi xuống data file? Cần **REDO**.
- Những thay đổi nào thuộc transaction chưa commit nhưng có thể đã ghi xuống data file? Cần **UNDO**.

REDO áp dụng lại thay đổi đã có trong log để bảo đảm hiệu ứng của transaction commit xuất hiện trong database. Trong thiết kế kiểu ARIES, recovery thường redo các record cần thiết để tái tạo lịch sử đến thời điểm crash, sau đó undo các transaction chưa commit.

UNDO đảo ngược các thay đổi của transaction chưa commit. Log có thể lưu old value, before-image hoặc thông tin đủ để tạo thao tác ngược. Một số record cấu trúc không thể đảo ngược bằng cách ghi giá trị cũ đơn giản; engine cần loại record và thuật toán riêng.

Ví dụ:

~~~text
T1 BEGIN
T1 UPDATE A: 1000 -> 900
T1 UPDATE B:  500 -> 600
T1 COMMIT

T2 BEGIN
T2 UPDATE C:  200 -> 150
CRASH
~~~

Nếu T1 có commit record durable, recovery phải bảo đảm A=900 và B=600 sau khi phục hồi. T2 chưa commit nên thay đổi C=150 phải được undo nếu nó đã được ghi vào data page.

## 10. Before-image, after-image và loại log record

Log có thể lưu dữ liệu cũ (before-image), dữ liệu mới (after-image) hoặc mô tả thao tác ở mức logic/physical. Cách lưu ảnh ảnh hưởng khả năng redo/undo và dung lượng log.

| Kiểu thông tin | Hữu ích cho | Ví dụ |
|---|---|---|
| Before-image | UNDO | Giá trị trước khi cập nhật |
| After-image | REDO | Giá trị mới cần ghi lại |
| Physical/logical operation | REDO/UNDO theo semantics | Thay đổi byte, slot, record hoặc thao tác logic |
| Compensation Log Record (CLR) | Ghi nhận undo đã thực hiện | Record mô tả hành động bù và vị trí tiếp tục undo |

Một hệ thống có thể dùng physiological logging: log mô tả thao tác vật lý bên trong một page nhưng xác định page bằng định danh logic. Đây là cách cân bằng giữa log vật lý quá chi tiết và log logic quá khó tái hiện. Không phải database nào cũng lưu old/new value theo đúng dạng ví dụ; cấu trúc record là chi tiết implementation.

## 11. Checkpoint là gì?

Nếu database phải đọc log từ đầu lịch sử mỗi khi crash, thời gian recovery sẽ tăng theo kích thước log. **Checkpoint** tạo một mốc phục hồi để engine biết phần nào của log cần xét và trạng thái nào cần quan tâm.

Checkpoint có thể ghi nhận:

- LSN tại thời điểm bắt đầu hoặc kết thúc checkpoint.
- Danh sách transaction đang hoạt động.
- Danh sách dirty page và recLSN của mỗi page.
- Các metadata cần để khởi động recovery.
- Mốc log cũ nhất chưa thể tái sử dụng.

Checkpoint không nhất thiết ghi tất cả dirty page ngay lập tức. Trong nhiều engine, checkpoint là fuzzy checkpoint: giao dịch vẫn chạy, page vẫn được cập nhật và log tiếp tục tăng trong lúc checkpoint diễn ra.

Checkpoint khác backup:

- Checkpoint giúp recovery bắt đầu gần trạng thái gần nhất và xác định log cần xử lý.
- Backup là bản sao dữ liệu dùng để khôi phục khi data file mất hoặc hỏng.
- Archive log/WAL cho phép phát lại các thay đổi sau backup, hỗ trợ phục hồi đến một thời điểm.

Checkpoint không tạo ra bản sao độc lập của database và không thay thế backup.

## 12. Fuzzy checkpoint và dirty page table

Một checkpoint đơn giản có thể dừng ghi, flush mọi dirty page và ghi một mốc duy nhất. Cách này dễ hình dung nhưng có thể gây pause dài với database lớn.

Fuzzy checkpoint giảm thời gian dừng bằng cách ghi lại trạng thái phục hồi trong khi hệ thống vẫn tiếp tục xử lý giao dịch. Một cấu trúc quan trọng trong kiểu ARIES là **Dirty Page Table (DPT)**, liệt kê các page có thể còn thay đổi chưa được ghi xuống data file.

Với mỗi dirty page, DPT có thể lưu **recLSN**: LSN sớm nhất có thể cần redo cho page đó. Recovery không cần redo các record trước recLSN của page nếu trạng thái page trên disk đã phản ánh chúng.

| Page | recLSN | Ý nghĩa |
|---|---:|---|
| P1 | 120 | Thay đổi sớm nhất chưa chắc đã được flush bắt đầu ở LSN 120 |
| P4 | 175 | P4 có thể cần redo từ LSN 175 |
| P9 | 210 | P9 có thể cần redo từ LSN 210 |

LSN bắt đầu redo có thể là recLSN nhỏ nhất trong DPT, không nhất thiết là LSN của checkpoint record.

## 13. Checkpoint không có nghĩa mọi transaction đã commit

Một checkpoint có thể diễn ra trong khi transaction vẫn đang chạy:

~~~text
LSN 100  BEGIN T1
LSN 110  UPDATE T1, page P1
LSN 120  CHECKPOINT BEGIN
LSN 130  BEGIN T2
LSN 140  UPDATE T2, page P2
LSN 150  CHECKPOINT END (snapshot trạng thái)
LSN 160  COMMIT T1
CRASH
~~~

T1 có thể commit sau checkpoint; T2 có thể chưa commit. Recovery phải dùng trạng thái transaction và dirty page tại checkpoint cùng các record sau đó để xác định công việc. Không thể chỉ thấy checkpoint rồi xem tất cả transaction trước đó đã hoàn tất.

Checkpoint giúp rút ngắn quá trình phân tích log, nhưng recovery vẫn phải xem các record cần thiết sau checkpoint và có thể phải xét các transaction bắt đầu trước checkpoint nhưng kết thúc sau đó.

## 14. ARIES: Analysis, Redo và Undo

**ARIES (Algorithms for Recovery and Isolation Exploiting Semantics)** là một thuật toán recovery nổi tiếng cho database dùng WAL, STEAL và NO-FORCE. Nhiều hệ thống dùng biến thể hoặc nguyên tắc tương tự, nhưng không phải database nào cũng triển khai ARIES nguyên bản.

ARIES mô tả ba pha chính:

1. **Analysis:** xác định transaction nào đang hoạt động tại thời điểm crash và page nào có thể dirty.
2. **Redo:** phát lại các thay đổi cần thiết để tái tạo trạng thái database tại thời điểm crash (repeat history).
3. **Undo:** hoàn tác các transaction chưa commit.

~~~mermaid
flowchart TD
    A["Crash recovery bắt đầu"] --> B["Analysis: đọc checkpoint và log"]
    B --> C["Dựng Transaction Table và Dirty Page Table"]
    C --> D["Redo: phát lại các record cần thiết"]
    D --> E["Database tái tạo lịch sử đến lúc crash"]
    E --> F["Undo: hoàn tác transaction chưa commit"]
    F --> G["Ghi CLR và trạng thái abort/end"]
    G --> H["Recovery hoàn tất, cho phép phục vụ"]
~~~

**Analysis** bắt đầu từ checkpoint phù hợp và đọc tiếp log. Nó dựng Transaction Table (trạng thái transaction và lastLSN), Dirty Page Table (page có thể chưa được flush và recLSN tương ứng) cùng các mốc LSN cần thiết để redo và undo. Transaction đã có commit/end record được xem là hoàn tất; transaction còn active hoặc chưa commit tại crash được xem là loser transaction cần undo.

**Redo** bắt đầu từ LSN sớm nhất cần thiết, thường dựa trên recLSN nhỏ nhất trong DPT. Với mỗi record có thể redo, recovery kiểm tra pageLSN trên page. Nếu pageLSN nhỏ hơn LSN record và record áp dụng được, thực hiện redo; nếu pageLSN đã bằng hoặc lớn hơn LSN record, có thể bỏ qua vì page đã phản ánh thay đổi đó.

Redo có thể phát lại thay đổi của cả transaction sau này sẽ bị undo. Đây là ý tưởng **repeat history**: trước tiên tái tạo chính xác trạng thái lịch sử tại thời điểm crash, sau đó mới undo các loser transaction.

**Undo** đi ngược chuỗi log của từng loser transaction để đảo ngược các thay đổi. Khi undo một record, ARIES ghi **Compensation Log Record (CLR)** mô tả thao tác bù đã thực hiện. CLR có thông tin như undoNextLSN để recovery biết record tiếp theo cần undo nếu lại crash.

CLR là redo-only: khi recovery chạy lại, nó phát lại hành động bù đã ghi nhận, không undo CLR một lần nữa. Nhờ đó, recovery có thể tự phục hồi nếu chính quá trình recovery bị crash.

## 15. Vì sao cần Compensation Log Record?

Giả sử T2 đã cập nhật page P ở LSN 200 nhưng chưa commit. Recovery bắt đầu undo T2 và đảo ngược thay đổi đó. Nếu máy lại mất điện ngay sau khi undo nhưng trước khi ghi một dấu mốc bền vững, lần recovery tiếp theo không biết thao tác undo đã hoàn tất hay chưa.

CLR ghi nhận hành động bù như một phần của WAL:

~~~text
LSN 200  UPDATE T2, page P
LSN 250  CLR T2, undo UPDATE P, undoNextLSN=180
CRASH DURING RECOVERY
~~~

Khi recovery chạy lại, nó redo CLR để bảo đảm thao tác bù được phản ánh, rồi tiếp tục undo từ undoNextLSN. CLR làm cho recovery có thể tiếp tục qua nhiều lần crash mà không đảo ngược nhầm một hành động bù đã hoàn tất.

Đây là một chi tiết quan trọng của recovery hiện đại: không chỉ giao dịch ứng dụng cần WAL; chính các thao tác phục hồi cũng cần được ghi log bền vững.

## 16. Một ví dụ phục hồi đầy đủ

Xét log và trạng thái page sau đây:

~~~text
LSN 10  BEGIN T1
LSN 20  UPDATE T1, P1: balance 1000 -> 900
LSN 30  BEGIN T2
LSN 40  UPDATE T2, P2: stock 20 -> 19
LSN 50  COMMIT T1
LSN 60  UPDATE T2, P3: count 5 -> 4
CRASH
~~~

Giả sử P1 và P2 đã được flush, P3 chưa được flush. T1 có commit record durable; T2 chưa commit.

Recovery cần:

- Giữ thay đổi T1 trên P1 vì T1 đã commit.
- Undo thay đổi của T2 trên P2 và P3 vì T2 chưa commit.
- Không cần redo P1/P2 nếu pageLSN trên disk đã phản ánh record tương ứng; page P2 vẫn phải được undo vì thay đổi đó thuộc T2.
- Ghi CLR cho mỗi thao tác undo cần được ghi nhận.

Sau recovery:

| Dữ liệu | Trạng thái mong đợi |
|---|---|
| P1.balance | 900 |
| P2.stock | 20 |
| P3.count | 5 |

T1 được giữ lại; T2 được hoàn tác toàn bộ. Kết quả không phụ thuộc việc page nào đã được flush trước crash, miễn là WAL và recovery metadata tuân thủ giao thức.

## 17. Group commit: chia sẻ chi phí flush log

Nếu mỗi transaction commit đều yêu cầu một lần flush đồng bộ riêng, throughput có thể bị giới hạn bởi latency của storage. **Group commit** cho phép nhiều transaction cùng chờ và dùng chung một lần flush log.

Ví dụ:

1. T1 tạo commit record tại LSN 100.
2. T2 tạo commit record tại LSN 110.
3. T3 tạo commit record tại LSN 120.
4. Log manager flush WAL đến LSN 120.
5. Khi flush hoàn tất, T1, T2 và T3 có thể được xác nhận commit.

Điều kiện là flush đến LSN 120 cũng làm bền vững mọi record trước đó trong cùng thứ tự log. Group commit cải thiện throughput bằng cách gom nhiều commit vào một I/O đồng bộ, nhưng có thể thêm một khoảng chờ ngắn để gom nhóm.

Batch lớn có thể tăng throughput nhưng tăng commit latency; batch nhỏ giảm thời gian chờ nhưng tăng số lần flush. Hệ thống cần cân bằng theo workload, thiết bị và yêu cầu latency. Group commit không thay đổi quy tắc WAL; nó tối ưu cách thực hiện flush.

## 18. Checkpoint và việc tái sử dụng log

WAL thường được chia thành segment hoặc file nối tiếp. Log cũ chỉ có thể được tái sử dụng hoặc xóa khi chắc chắn không còn cần cho:

- Recovery sau crash từ checkpoint hiện tại.
- Undo transaction còn hoạt động.
- Replica hoặc standby chưa nhận log, nếu hệ thống dùng replication.
- Backup và point-in-time recovery.
- Các consumer khác đang đọc log.

Một checkpoint hoàn tất không nhất thiết cho phép xóa toàn bộ log trước checkpoint. Transaction lâu dài, dirty page chưa flush, replication slot hoặc backup có thể giữ lại một mốc log cũ hơn.

Nếu log bị giữ lại quá lâu, dung lượng storage có thể tăng nhanh. Các nguyên nhân thường gặp gồm transaction mở quá lâu, checkpoint không theo kịp tốc độ ghi, replication consumer bị chậm, backup/archive bị gián đoạn hoặc page writer/storage quá chậm.

Xóa log còn cần thiết có thể khiến recovery hoặc replica không thể tiếp tục. Retention phải do database quản lý theo metadata; không nên xóa thủ công file WAL đang được hệ thống sử dụng.

## 19. Torn page và partial write

Một data page có thể được ghi theo nhiều sector hoặc nhiều thao tác ở tầng thiết bị. Nếu crash giữa lúc ghi, page trên storage có thể chứa một phần dữ liệu cũ và một phần dữ liệu mới. Đây là **torn page** (trang bị xé/ghi dở).

WAL record có thể đủ để redo thay đổi logic, nhưng nếu page nền đã bị hỏng ở mức vật lý, engine cần biết cách tái tạo page hợp lệ. Một số hệ thống dùng:

- **Full-page image/full-page write:** ghi ảnh đầy đủ của page vào WAL ở lần thay đổi đầu tiên sau checkpoint hoặc theo chính sách tương tự.
- **Page checksum:** phát hiện page bị hỏng hoặc ghi dở.
- **Atomic write support:** tận dụng khả năng ghi nguyên tử của thiết bị/sector nếu có và nếu storage contract bảo đảm.
- **Doublewrite buffer:** ghi page vào vùng an toàn trước, đồng bộ, rồi mới ghi vị trí chính; khi crash có thể phục hồi từ bản sao hoàn chỉnh.

Các kỹ thuật có chi phí về dung lượng log hoặc I/O. Chi tiết phụ thuộc database, filesystem, kích thước page và thiết bị. WAL không thay thế checksum, backup, replication hoặc kiểm tra lỗi thiết bị. Nếu cả data page và log record cần thiết đều hỏng, recovery có thể không đủ thông tin để khôi phục.

## 20. WAL và filesystem journaling

Database WAL và filesystem journaling có cùng ý tưởng ghi metadata/thay đổi vào journal trước khi áp dụng chúng vào vị trí chính, nhưng phạm vi và mục tiêu khác nhau.

| Khía cạnh | Database WAL | Filesystem journal |
|---|---|---|
| Đối tượng | Transaction, record và data page của database | Metadata filesystem, đôi khi cả file data |
| Mục tiêu | Atomicity, durability và recovery của database | Giữ cấu trúc filesystem nhất quán sau crash |
| Transaction | Theo semantics SQL/database | Theo transaction nội bộ filesystem |
| Redo/undo | Có thể phục hồi transaction đã commit và undo transaction chưa commit | Tùy chế độ journaling, thường tập trung vào consistency metadata |
| Phạm vi | Nội dung logic của database | Cấu trúc và metadata filesystem |

Một database WAL thường nằm trên filesystem, nên hai tầng cùng có thể dùng journaling hoặc cache. Điều này tạo ra nhiều tầng buffering và flush; database phải dùng API đồng bộ phù hợp để không dựa vào giả định sai về thứ tự ghi của filesystem.

Filesystem journal không thay thế database WAL. Ngược lại, database WAL cũng không bảo vệ toàn bộ metadata của filesystem.

## 21. WAL trong SQLite và PostgreSQL

Các hệ quản trị cơ sở dữ liệu phổ biến dùng WAL nhưng chi tiết khác nhau.

### SQLite WAL mode

Trong WAL mode, SQLite ghi các thay đổi vào file WAL thay vì ghi đè ngay vào database file. Reader có thể đọc snapshot phù hợp; writer append frame vào WAL. Checkpoint chuyển các page từ WAL trở lại database file.

Một số khái niệm:

- WAL file chứa header và các frame.
- Mỗi frame chứa page number, thông tin commit/snapshot và nội dung page.
- Commit được xác định bằng metadata trong frame cuối của transaction.
- Checkpoint copy các page cần thiết từ WAL về database file.
- WAL có thể tiếp tục tồn tại sau checkpoint và được tái sử dụng tùy trạng thái reader/writer.

Reader đang giữ snapshot cũ có thể khiến checkpoint không thể hoàn tất việc chuyển mọi frame về database file. Đây là một lý do WAL file có thể lớn dù ứng dụng vẫn đọc/ghi bình thường.

### PostgreSQL WAL

PostgreSQL ghi WAL record mô tả thay đổi trước khi data page tương ứng được ghi xuống data file. Commit record được flush theo cấu hình durability; background writer và checkpoint writer ghi dirty buffers xuống data files. WAL cũng được dùng cho crash recovery, streaming replication và point-in-time recovery.

Một số thuật ngữ:

- WAL segment: file chứa một phần dải log.
- Checkpoint: mốc phục hồi và đồng bộ dirty buffers theo chính sách.
- Archive: sao chép segment đã hoàn tất sang kho lưu trữ.
- LSN: vị trí trong luồng WAL.
- Replication slot: có thể giữ WAL cần thiết cho consumer.

Không nên áp dụng chi tiết frame của SQLite cho PostgreSQL hoặc ngược lại. Cả hai cùng dùng WAL nhưng cấu trúc record, checkpoint, concurrency và lifecycle file khác nhau.

## 22. Backup và Point-in-Time Recovery (PITR)

WAL cho phép phục hồi từ backup đến một thời điểm cụ thể nếu có đủ log liên tục từ thời điểm backup đến mục tiêu.

Một quy trình PITR khái quát:

1. Tạo base backup nhất quán của database.
2. Lưu trữ an toàn các WAL segment phát sinh từ lúc backup bắt đầu theo yêu cầu của database.
3. Khi cần phục hồi, khôi phục base backup vào một vị trí mới.
4. Cấu hình database phát lại WAL liên tục từ backup.
5. Dừng replay tại target time, target LSN hoặc transaction marker đã chọn.
6. Mở database ở trạng thái phục hồi mong muốn.

~~~mermaid
flowchart LR
    A["Base backup tại T0"] --> B["WAL segment liên tục"]
    B --> C["WAL replay"]
    C --> D["Target time / LSN T1"]
    D --> E["Database phục hồi tại T1"]
~~~

PITR không thể phục hồi log chưa được archive hoặc đã mất. Một lỗ hổng trong chuỗi WAL có thể khiến không thể replay vượt qua điểm đó. Backup và WAL archive cần được kiểm tra, sao lưu và thử restore định kỳ.

**RPO (Recovery Point Objective)** là lượng dữ liệu tối đa có thể chấp nhận mất theo thời gian. **RTO (Recovery Time Objective)** là thời gian tối đa mong muốn để dịch vụ hoạt động trở lại. Commit durability, tần suất archive, checkpoint, tốc độ storage, kích thước log và quy trình restore đều ảnh hưởng RPO/RTO.

## 23. Các tình huống crash và kết quả mong đợi

| Thời điểm crash | Trạng thái log/data | Recovery mong đợi |
|---|---|---|
| Trước khi có log record | Chưa có thay đổi bền vững được ghi nhận | Transaction không để lại thay đổi |
| Sau update log, trước commit | Có record cập nhật nhưng chưa commit | Undo transaction nếu thay đổi đã được ghi vào page |
| Sau commit record nhưng trước flush commit | Commit chưa được bảo đảm durable | Có thể được xem là chưa commit sau crash |
| Sau khi commit record durable, trước data page flush | WAL có commit bền vững, page có thể cũ | Redo để giữ giao dịch đã commit |
| Trong lúc ghi data page | Page có thể mới, cũ hoặc torn | Dùng WAL cùng cơ chế bảo vệ page để phục hồi |
| Trong lúc checkpoint | Checkpoint có thể chưa hoàn tất | Dùng checkpoint hợp lệ trước đó và log sau mốc cần thiết |
| Trong lúc undo recovery | Một phần undo có thể đã xảy ra | Dùng CLR để redo hành động bù và tiếp tục undo |

Điều quan trọng là trạng thái client nhìn thấy và trạng thái bền vững phải được xác định theo commit protocol. Nếu client không nhận được phản hồi, kết quả commit có thể chưa rõ; ứng dụng cần xử lý retry idempotent.

## 24. Theo dõi hoạt động WAL và checkpoint

Các hệ quản trị cung cấp thống kê hoặc view riêng để theo dõi:

- Số byte/segment WAL được tạo theo thời gian.
- Tốc độ flush và archive.
- Checkpoint được yêu cầu, hoàn tất và thời lượng.
- Dirty page được ghi trong checkpoint.
- WAL giữ lại do replication hoặc backup.
- Lỗi checksum, lỗi ghi hoặc lỗi archive.
- Thời gian recovery gần nhất và lượng WAL phải replay.

Với PostgreSQL, các view thống kê như pg_stat_wal và pg_stat_checkpointer (tùy phiên bản) cung cấp thông tin về WAL và checkpoint. Các cột và tên view thay đổi giữa phiên bản; cần xem tài liệu của đúng major version.

Với SQLite, có thể dùng lệnh WAL checkpoint qua API hoặc công cụ phù hợp, và quan sát kích thước file WAL. Cần cân nhắc reader đang mở vì snapshot của reader có thể giữ lại frame cần thiết.

Không nên đánh giá sức khỏe WAL chỉ bằng kích thước file. WAL lớn có thể do workload ghi nhiều, checkpoint bị chậm, reader lâu hoặc archive/replication bị giữ lại. Cần kết hợp tốc độ tăng, checkpoint progress, lag và storage capacity.

## 25. Thực hành mô phỏng WAL bằng bảng log

Xét các giao dịch sau:

~~~text
LSN 10  BEGIN T1
LSN 20  UPDATE T1 P1: X 10 -> 15
LSN 30  BEGIN T2
LSN 40  UPDATE T2 P2: Y 20 -> 25
LSN 50  COMMIT T1
LSN 60  UPDATE T2 P3: Z 30 -> 35
LSN 70  CHECKPOINT
LSN 80  BEGIN T3
LSN 90  UPDATE T3 P4: W 40 -> 45
CRASH
~~~

Giả sử:

- Commit record của T1 đã durable.
- T2 và T3 chưa commit.
- P1 đã flush đến pageLSN 20.
- P2 đã flush đến pageLSN 40.
- P3 và P4 chưa flush.
- Checkpoint metadata phản ánh T2 vẫn active và các dirty page liên quan; T3 bắt đầu sau checkpoint nên được nhận diện khi analysis đọc tiếp log.

Hãy xác định:

1. Transaction nào phải được giữ lại?
2. Transaction nào phải undo?
3. Những page nào cần redo?
4. Nếu P2 đã có pageLSN 40, recovery có cần redo record LSN 40 không?
5. Nếu crash xảy ra trong khi undo T2, record nào giúp lần recovery sau tiếp tục đúng?

Gợi ý đáp án:

- T1 đã commit nên giữ hiệu ứng.
- T2 và T3 chưa commit nên phải undo.
- P1/P2 đã phản ánh record tương ứng theo giả định pageLSN; P3/P4 cần xem xét redo theo DPT và pageLSN, nhưng các thay đổi của loser transaction cuối cùng sẽ bị undo.
- Nếu pageLSN P2 bằng 40, redo record LSN 40 có thể bỏ qua.
- CLR ghi nhận thao tác bù và undoNextLSN giúp recovery tiếp tục nếu crash lần nữa.

## 26. Các lỗi thiết kế và vận hành thường gặp

| Sai lầm | Hậu quả | Cách phòng tránh |
|---|---|---|
| Ghi data page trước khi WAL tương ứng durable | Không đủ log để phục hồi page mới sau crash | Tuân thủ WAL rule theo pageLSN |
| Xác nhận commit trước khi commit record durable nhưng vẫn tuyên bố durability đầy đủ | Giao dịch đã xác nhận có thể mất khi mất điện | Định nghĩa rõ synchronous/asynchronous commit |
| Nghĩ checkpoint là backup | Không có bản sao độc lập khi data file hỏng | Tạo base backup và kiểm tra restore |
| Xóa WAL thủ công để giải phóng dung lượng | Có thể phá recovery, archive hoặc replication | Dùng retention/cleanup do database quản lý |
| Bỏ qua WAL archive gap | Không thể PITR vượt qua đoạn log bị thiếu | Giám sát tính liên tục và kiểm tra archive |
| Không kiểm tra storage flush semantics | Database tưởng log durable nhưng thiết bị chưa bảo đảm | Xác minh filesystem, controller, cache và power-loss protection |
| Chỉ dựa vào checksum mà không có bản phục hồi | Phát hiện page hỏng nhưng không tái tạo được dữ liệu | Kết hợp WAL, full-page protection, backup và replica |
| Transaction mở quá lâu | Giữ log cũ, tăng WAL retention và cản checkpoint/vacuum tùy engine | Giám sát transaction age và giới hạn transaction |
| Không thử crash recovery | Lỗi phục hồi chỉ xuất hiện khi có sự cố thật | Diễn tập crash/restore trong môi trường thử nghiệm |

## 27. Checklist thiết kế và vận hành WAL

- [ ] Log record có LSN hoặc định danh thứ tự ổn định không?
- [ ] Mỗi dirty page có metadata đủ để xác định log đã phản ánh đến đâu không?
- [ ] WAL được flush trước khi data page tương ứng được ghi xuống storage không?
- [ ] Commit chỉ được xác nhận theo đúng durability contract đã công bố không?
- [ ] Storage stack có thực thi flush/barrier đúng cam kết không?
- [ ] Recovery có thể redo thay đổi đã commit và undo thay đổi chưa commit không?
- [ ] Undo có được ghi nhận bằng log/CLR để chịu được crash trong recovery không?
- [ ] Checkpoint có ghi đủ transaction state và dirty page metadata không?
- [ ] Log cũ chỉ được tái sử dụng khi không còn recovery/replication/backup consumer cần không?
- [ ] Có cơ chế phát hiện và xử lý torn page không?
- [ ] WAL archive có liên tục và được giám sát không?
- [ ] Base backup và PITR đã được thử restore định kỳ chưa?
- [ ] Group commit và checkpoint được điều chỉnh theo latency/throughput mục tiêu chưa?
- [ ] Có kế hoạch capacity cho WAL growth, archive lag và transaction dài không?

## 28. Kết nối với lưu trữ bền vững và độ tin cậy hệ thống

WAL biến một chuỗi cập nhật trong RAM thành lịch sử thay đổi có thể phục hồi. LSN xác định thứ tự log; pageLSN cho biết một page đã phản ánh đến đâu; WAL rule bảo đảm log đi trước data page; commit flush xác định thời điểm giao dịch trở nên durable theo hợp đồng. Checkpoint ghi lại trạng thái phục hồi để giới hạn công việc sau crash.

Khi crash, recovery dùng thông tin checkpoint và log để phân tích transaction/page, redo các thay đổi cần thiết và undo transaction chưa commit. CLR giúp chính quá trình undo cũng chịu được crash. Group commit tối ưu chi phí flush; full-page image, checksum hoặc doublewrite xử lý một số rủi ro ghi page dở dang; backup và WAL archive mở rộng khả năng phục hồi đến thời điểm mong muốn.

Một hệ thống bền vững cần phối hợp đúng giữa transaction manager, buffer pool, log manager, kernel, filesystem, controller và thiết bị lưu trữ. Khi đánh giá durability, hãy hỏi rõ **điều gì đã được xác nhận, log nào đã thật sự durable, page nào đã được flush, checkpoint nào hợp lệ và chuỗi backup/WAL nào còn dùng được**. Những câu hỏi này biến khái niệm WAL thành một quy trình có thể kiểm tra và diễn tập.
