# Phối hợp nhật ký, điểm kiểm tra và phục hồi giao dịch

## 1. Vì sao database cần nhật ký và phục hồi?

Một hệ quản trị dữ liệu phải giữ trạng thái nhất quán ngay cả khi tiến trình bị dừng đột ngột, máy chủ mất điện, hệ điều hành crash hoặc thiết bị lưu trữ gặp lỗi. Một transaction có thể đã cập nhật nhiều trang dữ liệu trong bộ nhớ nhưng chưa ghi hết các trang đó xuống đĩa khi sự cố xảy ra.

Nếu chỉ ghi trực tiếp các trang dữ liệu và hy vọng mọi thao tác hoàn tất đúng thứ tự, database có thể rơi vào trạng thái cập nhật một phần: một hàng đã được ghi, hàng liên quan chưa được ghi; hoặc transaction đã báo thành công nhưng dữ liệu chưa bền vững.

Nhiều hệ quản trị dùng **Write-Ahead Logging (WAL)** để ghi mô tả thay đổi vào nhật ký trước khi ghi trang dữ liệu tương ứng. Khi sự cố xảy ra, engine dùng nhật ký và thông tin checkpoint để xác định thay đổi nào cần phát lại, thay đổi nào cần hoàn tác.

Ba thành phần phối hợp:

- **Transaction log/WAL:** ghi lại các thay đổi và trạng thái transaction theo một thứ tự có thể phục hồi.
- **Checkpoint:** ghi nhận một mốc phục hồi và bảo đảm một phần trạng thái cần thiết đã được xử lý xuống storage; nhờ đó recovery không phải luôn đọc log từ đầu.
- **Crash recovery:** dùng checkpoint, log và metadata để đưa database về trạng thái hợp lệ, giữ lại transaction đã commit theo durability policy và loại bỏ tác động của transaction chưa commit.

WAL, checkpoint và backup có vai trò khác nhau. WAL giúp phục hồi trạng thái sau crash; checkpoint rút ngắn phạm vi recovery; backup là bản sao phục vụ khôi phục khi mất hoặc hỏng dữ liệu trên diện rộng.

## 2. Write-Ahead Logging (WAL)

### 2.1. Ý tưởng cốt lõi

WAL áp dụng nguyên tắc **ghi nhật ký trước, ghi trang dữ liệu sau**. Khi transaction thay đổi một trang, engine tạo log record mô tả thay đổi. Log record được gắn vị trí trong log, thường gọi là **Log Sequence Number (LSN)** hoặc một dạng sequence tương đương.

Trước khi một trang dữ liệu chứa thay đổi được ghi bền vững xuống data file, log mô tả thay đổi đó phải được ghi bền vững tới vị trí tương ứng. Nhờ vậy, nếu máy bị crash giữa lúc ghi trang, recovery vẫn có thông tin để tái tạo trạng thái đúng.

Quy tắc khái quát:

1. Transaction tạo thay đổi trong buffer/cache.
2. Engine tạo log record mô tả thay đổi.
3. Log record được append vào WAL buffer.
4. Khi cần bảo đảm durability, log được flush tới storage.
5. Trang dữ liệu bẩn có thể được ghi xuống data file sau khi log cần thiết đã bền vững.

WAL không đòi hỏi mọi trang dữ liệu phải được ghi ngay khi transaction commit. Đây chính là điểm quan trọng: log bền vững cho phép trì hoãn ghi data page mà vẫn có thể phục hồi.

### 2.2. Write-ahead rule

Với một data page có page LSN là L, engine phải bảo đảm log đã bền vững ít nhất tới L trước khi page đó được ghi bền vững xuống data file.

Có thể biểu diễn quy tắc:

\[
durable\_log\_position \ge page\_LSN
\]

Đây là cách diễn đạt khái niệm. Engine có thể dùng nhiều cấu trúc và cơ chế flush khác nhau, nhưng phải duy trì quan hệ thứ tự tương đương.

Nếu data page được ghi trước log tương ứng, rồi hệ thống mất điện, page có thể chứa thay đổi mà WAL không đủ thông tin để phục hồi. Điều đó phá vỡ bảo đảm WAL.

### 2.3. Log record chứa gì?

Tùy engine và recovery algorithm, log record có thể chứa:

- Transaction ID.
- LSN hoặc sequence number.
- Page ID, record ID hoặc đối tượng bị thay đổi.
- Loại thao tác.
- Dữ liệu trước/sau thay đổi, hoặc thông tin đủ để tái tạo chúng.
- Quan hệ với log record trước đó của cùng transaction.
- Commit/abort record hoặc metadata phục hồi.

Không phải mọi WAL đều lưu SQL statement gốc. Nhiều engine ghi thông tin ở mức page/record hoặc dạng logical operation. Recovery thường tái tạo trạng thái storage từ log record, không đơn giản chạy lại câu SQL do client gửi.

### 2.4. WAL buffer và durable log

Log có thể được gom trong bộ đệm RAM trước khi flush. Một transaction chỉ được xác nhận thành công khi commit record đã đạt mức durability mà engine/cấu hình cam kết.

Cần phân biệt:

- **Appended:** log record đã được thêm vào bộ đệm log.
- **Written:** dữ liệu đã được gửi tới file hoặc tầng I/O.
- **Flushed/durable:** dữ liệu đã được yêu cầu lưu bền vững theo semantics của hệ điều hành và storage.
- **Applied:** thay đổi đã được phản ánh vào data page hoặc trạng thái có thể đọc.

Một commit có thể durable dù data page chưa được ghi xuống data file, miễn là WAL đủ để phục hồi transaction đó. Ngược lại, log chỉ nằm trong RAM có thể mất khi mất điện.

### 2.5. WAL và thứ tự commit

Giả sử T1 cập nhật tài khoản rồi commit. Engine ghi log record cho thay đổi và commit record. Khi commit được xác nhận, log phải bền vững theo policy của hệ thống.

    Transaction T1
         |
         v
    Create change log record
         |
         v
    Append commit record
         |
         v
    Flush WAL through commit LSN
         |
         v
    Acknowledge COMMIT to client
         |
         v
    Data page may be written later

Sơ đồ mô tả một chính sách durability phổ biến. Một số hệ thống cho phép cấu hình yếu hơn, chẳng hạn asynchronous commit; khi đó client có thể nhận ACK trước khi commit record được flush và có nguy cơ mất transaction vừa xác nhận khi crash.

## 3. Log Sequence Number (LSN)

### 3.1. LSN là gì?

LSN xác định vị trí hoặc thứ tự của một log record trong WAL. Nó giúp engine trả lời:

- Log record nào đứng trước record nào?
- Một page đã phản ánh tới thay đổi nào?
- WAL đã được flush tới đâu?
- Follower hoặc archive đã nhận log tới vị trí nào?
- Recovery cần bắt đầu quét từ vị trí nào?

LSN thường tăng đơn điệu theo log stream, nhưng định dạng cụ thể có thể là offset, cặp segment/offset hoặc cấu trúc khác.

### 3.2. Page LSN

Một data page có thể lưu **page LSN** để chỉ log record cuối cùng đã được áp dụng vào page đó.

Khi recovery replay một log record L lên page:

- Nếu page LSN đã bằng hoặc lớn hơn L, thay đổi có thể đã được áp dụng và không cần redo lần nữa.
- Nếu page LSN nhỏ hơn L, recovery có thể cần redo thay đổi theo thuật toán của engine.

Kiểm tra page LSN giúp redo có tính idempotent trong những mô hình phù hợp: phát lại log không làm một thao tác đã được áp dụng bị thực hiện sai lần nữa.

### 3.3. Các vị trí log cần phân biệt

Một hệ thống có thể theo dõi:

- **Current/end LSN:** vị trí log hiện tại.
- **Written LSN:** vị trí đã gửi ghi.
- **Flushed LSN:** vị trí đã flush bền vững.
- **Checkpoint LSN:** mốc checkpoint dùng trong recovery.
- **Replay/apply LSN:** vị trí replica hoặc engine đã áp dụng.

Không nên dùng chung một chỉ số “log position” cho mọi mục đích. Ví dụ, replica đã nhận log tới LSN X chưa có nghĩa log đã flush hoặc đã apply tới X.

## 4. Buffer pool và dirty page

### 4.1. Buffer pool

Database thường giữ các page đang hoạt động trong RAM qua **buffer pool** hoặc page cache riêng. Khi transaction đọc một page, engine có thể nạp page từ storage vào buffer. Khi transaction sửa page, page đó trở thành **dirty page** vì nội dung trong RAM khác với bản đã ghi xuống data file.

Dirty page có thể được ghi xuống storage bởi background writer, page cleaner, checkpoint process hoặc khi buffer cần chỗ trống.

### 4.2. Vì sao không ghi mọi page ngay khi commit?

Ghi page ngay sau mỗi thao tác có thể tạo nhiều I/O nhỏ, tăng write amplification và làm transaction chậm. WAL cho phép gom log và trì hoãn việc ghi page, đồng thời vẫn giữ khả năng phục hồi.

Một transaction có thể commit sau khi commit record bền vững trong WAL dù các dirty page của nó còn ở RAM. Nếu crash, redo sẽ phát lại thay đổi từ WAL.

### 4.3. Dirty page table

Một số recovery algorithm duy trì metadata về những page còn dirty và LSN sớm nhất có thể cần redo cho từng page. Trong ARIES, cấu trúc khái niệm này gọi là **Dirty Page Table (DPT)**.

DPT giúp recovery xác định log record nào có khả năng cần redo. Checkpoint có thể lưu hoặc cập nhật thông tin về dirty page để recovery không phải quét và xử lý toàn bộ WAL.

## 5. Checkpoint là gì?

### 5.1. Mục tiêu của checkpoint

**Checkpoint** là một mốc phục hồi được ghi vào metadata/log, cho biết engine đã đạt một trạng thái nhất định của quá trình ghi và quản lý transaction. Nó giúp giảm lượng log phải phân tích khi crash recovery.

Nếu không có checkpoint, recovery có thể phải quét một lượng log rất lớn kể từ khi database được khởi tạo hoặc từ một mốc rất xa. Checkpoint cung cấp điểm bắt đầu hợp lý gần hơn với trạng thái hiện tại.

Checkpoint thường phối hợp:

- Flush log cần thiết.
- Ghi một phần dirty page xuống data file.
- Ghi metadata về transaction đang hoạt động và page còn dirty.
- Ghi checkpoint record hoặc cập nhật checkpoint pointer.
- Cho phép xác định log cũ nào không còn cần cho crash recovery, nếu không còn mục đích khác.

### 5.2. Checkpoint không phải backup

Checkpoint không phải bản sao độc lập của toàn bộ database. Nó không đủ để phục hồi nếu data file bị xóa, storage hỏng toàn bộ hoặc có thao tác phá hoại đã được ghi bền vững.

| Cơ chế | Mục tiêu chính | Phạm vi |
|---|---|---|
| WAL | Ghi lịch sử thay đổi để phục hồi | Các thay đổi theo thứ tự log |
| Checkpoint | Tạo mốc để rút ngắn crash recovery | Trạng thái và metadata tại một mốc |
| Backup | Có bản sao dữ liệu để khôi phục | Toàn database hoặc tập dữ liệu được chọn |
| Archive log | Giữ log ngoài vòng quay hoạt động | Chuỗi log phục vụ PITR/replica/restore |

### 5.3. Checkpoint và consistency

Checkpoint cần đảm bảo quan hệ nhất quán giữa log và page. Engine không thể chỉ ghi một checkpoint pointer mới rồi xóa log cũ nếu các page còn phụ thuộc log đó chưa bền vững hoặc recovery metadata chưa đủ.

Điều kiện chính xác phụ thuộc thuật toán. Nguyên tắc chung là không được tái sử dụng/xóa log còn cần để redo, undo, phục hồi replica hoặc point-in-time recovery.

## 6. Fuzzy checkpoint và checkpoint nhất quán

### 6.1. Quiescent checkpoint

Một cách checkpoint đơn giản về mặt khái niệm là tạm dừng các transaction mới hoặc chờ các transaction đang hoạt động kết thúc, flush các page cần thiết rồi ghi checkpoint. Cách này tạo trạng thái dễ giải thích nhưng có thể làm giảm throughput hoặc gây pause.

### 6.2. Fuzzy checkpoint

Nhiều engine dùng **fuzzy checkpoint** để tránh dừng toàn bộ hoạt động. Trong lúc checkpoint chạy:

- Transaction vẫn có thể bắt đầu hoặc commit.
- Page vẫn có thể được sửa.
- Background writer vẫn có thể ghi page.
- Checkpoint ghi nhận một tập metadata về transaction đang hoạt động và dirty page tại một thời điểm logic.

Do các hoạt động tiếp tục diễn ra, không phải mọi page đều được flush cùng một lúc. Recovery phải dùng checkpoint metadata và WAL để xử lý những thay đổi nằm quanh mốc checkpoint.

### 6.3. Checkpoint record

Checkpoint record hoặc metadata tương đương có thể lưu:

- LSN của checkpoint.
- Các transaction đang hoạt động.
- Transaction state và vị trí log liên quan.
- Dirty page table hoặc thông tin page cần redo.
- Các mốc log đã được flush.
- Metadata đặc thù của engine.

Trong fuzzy checkpoint, transaction có thể đã bắt đầu trước checkpoint và commit sau checkpoint. Recovery cần nhận biết transaction đó vẫn còn liên quan, không được coi checkpoint như ranh giới mà mọi transaction đều đã hoàn tất.

### 6.4. Checkpoint không nhất thiết flush mọi page

Một số engine checkpoint flush đủ dirty page để đáp ứng recovery policy; một số engine dùng checkpoint chủ yếu để ghi metadata và điều phối background flushing. Tên gọi “checkpoint” không bảo đảm mọi dirty page đã được ghi hết trong mọi hệ quản trị.

Hãy đọc semantics cụ thể của engine: checkpoint có đồng bộ data page tới storage hay chỉ ghi một mốc log/metadata; nó có thể gây I/O spike hay không; và log cũ được giữ tới đâu.

## 7. Phục hồi sau crash: REDO và UNDO

### 7.1. Vì sao cần hai hướng xử lý?

Khi crash, database có thể có hai nhóm transaction:

- Transaction đã commit nhưng một số data page chưa được ghi xuống storage. Các thay đổi đó cần được **REDO** để bảo đảm transaction đã commit xuất hiện sau recovery.
- Transaction chưa commit tại thời điểm crash nhưng một phần thay đổi đã được ghi xuống data page. Các thay đổi đó cần được **UNDO** để không xuất hiện như dữ liệu đã commit.

Đây là lý do một số recovery algorithm cần cả redo và undo. Một số engine dùng thiết kế khác, ví dụ copy-on-write hoặc versioned storage, nhưng vẫn phải đạt kết quả tương đương: giữ trạng thái đã commit và loại bỏ trạng thái chưa commit.

### 7.2. REDO

REDO phát lại thay đổi đã ghi trong log lên data page khi cần. Nó xử lý tình huống commit record đã bền vững nhưng data page chưa được flush trước crash.

Ví dụ:

1. T1 cập nhật số dư từ 1.000 thành 900.
2. Commit record của T1 đã được flush.
3. Data page vẫn ở buffer pool.
4. Máy crash.
5. Khi restart, recovery đọc WAL và redo cập nhật của T1.

Kết quả sau recovery vẫn là 900, đúng với commit đã được xác nhận.

### 7.3. UNDO

UNDO hoàn tác thay đổi của transaction chưa commit. Nếu transaction đã sửa page và page được ghi xuống data file trước crash, recovery cần khôi phục giá trị trước thay đổi hoặc thực hiện thao tác bù tương đương.

Ví dụ:

1. T2 cập nhật số dư từ 500 thành 300.
2. T2 chưa commit.
3. Dirty page chứa 300 bị ghi xuống data file.
4. Máy crash.
5. Recovery xác định T2 chưa commit và undo thay đổi.

Kết quả phải quay về 500 theo trạng thái đã commit trước đó.

### 7.4. Commit record là ranh giới quan trọng

Transaction được coi là committed theo log khi commit record đã được ghi theo semantics của engine. Recovery không thể chỉ nhìn data page để quyết định transaction đã commit hay chưa, vì data page có thể được flush trước commit hoặc còn chưa flush sau commit.

Log transaction state là nguồn thông tin quan trọng để phân biệt REDO và UNDO.

### 7.5. Phân loại tình huống tại thời điểm crash

| Trạng thái trước crash | Kết quả theo durability policy | Công việc recovery có thể cần |
|---|---|---|
| Chưa có commit record | Transaction chưa commit | Undo thay đổi đã lọt xuống data page hoặc loại bỏ version chưa commit |
| Commit record đã durable, data page chưa durable | Transaction đã commit | Redo để đưa thay đổi lên data page |
| Commit record và data page đều durable | Transaction đã commit | Kiểm tra page/log; thường không cần redo page nếu page đã phản ánh LSN mới |
| Client đã nhận ACK nhưng commit record chưa durable | Chỉ có thể xảy ra nếu policy cho phép async/relaxed commit hoặc storage vi phạm guarantee | Transaction có thể biến mất sau crash; đây là rủi ro của cấu hình đó |

Ví dụ log khái niệm:

~~~text
LSN 100  BEGIN T1
LSN 110  UPDATE T1, page 7, balance: 1000 -> 900
LSN 120  COMMIT T1
LSN 130  BEGIN T2
LSN 140  UPDATE T2, page 9, balance: 500 -> 300
          -- crash trước COMMIT T2
~~~

T1 là transaction đã commit; T2 là transaction còn dang dở. Recovery cần bảo đảm kết quả của T1 được giữ lại và tác động của T2 không xuất hiện như dữ liệu đã commit. Với ARIES, redo có thể phát lại lịch sử gồm cả thay đổi của T2 rồi undo T2 ở pha sau; một engine khác có thể tổ chức recovery khác nhưng phải đạt trạng thái logic tương đương.

## 8. ARIES: một mô hình recovery tiêu biểu

ARIES (Algorithms for Recovery and Isolation Exploiting Semantics) là một thuật toán recovery nổi tiếng dùng WAL, page LSN, compensation log record và ba pha Analysis, Redo, Undo. Không phải mọi database đều triển khai ARIES nguyên bản, nhưng mô hình này giúp hiểu cách một engine có thể phục hồi.

### 8.1. Analysis phase

Analysis bắt đầu từ checkpoint gần nhất và quét log để tái dựng:

- Transaction nào còn active tại crash.
- Transaction nào đã commit hoặc abort.
- Dirty page nào có thể cần redo.
- LSN sớm nhất có thể cần redo (recLSN) cho từng dirty page.

Kết quả là transaction table và dirty page table dùng cho các pha tiếp theo.

### 8.2. Redo phase

Redo bắt đầu từ LSN sớm nhất có khả năng cần redo, thường dựa trên recLSN trong dirty page table.

Với mỗi log record phù hợp, recovery kiểm tra page LSN và điều kiện redo. Nếu page đã phản ánh thay đổi đó, không cần áp dụng lại. Nếu chưa, recovery phát lại thay đổi.

Redo có thể phát lại một số thay đổi của transaction cuối cùng sẽ bị undo. Đây là đặc điểm quan trọng của ARIES: redo lịch sử cần tái tạo trạng thái page trước, sau đó undo transaction chưa hoàn tất.

### 8.3. Undo phase

Undo xử lý các transaction còn loser/incomplete sau crash. Engine lần theo log chain của từng transaction theo thứ tự ngược để hoàn tác thay đổi.

Khi undo một log record, ARIES có thể ghi **Compensation Log Record (CLR)**. CLR ghi nhận thao tác undo đã được thực hiện để nếu lại crash trong lúc recovery, hệ thống có thể tiếp tục recovery mà không undo cùng thay đổi sai lần nữa.

### 8.4. Sơ đồ ba pha

    Crash detected
          |
          v
       ANALYSIS
    Rebuild transaction table
    Rebuild dirty page table
          |
          v
         REDO
    Repeat history as needed
    Restore page state
          |
          v
         UNDO
    Roll back incomplete transactions
          |
          v
    Database available

Đây là mô hình ARIES ở mức khái niệm. Chi tiết quét log, recLSN, pageLSN, CLR và xử lý transaction phụ thuộc implementation.

## 9. Checkpoint rút ngắn recovery như thế nào?

Giả sử WAL có các LSN từ 1 đến 1.000.000. Checkpoint gần nhất cho biết không cần phân tích toàn bộ lịch sử từ LSN 1; recovery có thể bắt đầu từ một vị trí log gần hơn và dùng metadata để xác định page/transaction còn liên quan.

Checkpoint có thể giúp:

- Giảm lượng log cần scan.
- Giảm thời gian khởi động lại database.
- Cho phép thu hồi log cũ khi không còn phụ thuộc.
- Giảm thời gian xác định dirty page và transaction đang hoạt động.

Tuy nhiên, checkpoint quá thường xuyên có thể tạo I/O lớn và làm workload bị giật. Checkpoint quá thưa có thể làm WAL tích lũy nhiều và recovery lâu hơn.

Mục tiêu là cân bằng checkpoint write load, lượng WAL, thời gian recovery và latency của workload.

## 10. Group commit và durability

### 10.1. Chi phí flush log

Flush log có thể cần chờ storage hoàn tất thao tác bền vững. Nếu mỗi transaction nhỏ đều buộc một lần flush riêng, throughput có thể bị giới hạn bởi số lần flush và latency thiết bị.

### 10.2. Group commit

**Group commit** gom nhiều commit record vào cùng một đợt flush. Nhiều transaction có thể được xác nhận sau khi một lần flush đã bao phủ commit LSN của tất cả transaction đó.

Ví dụ:

    T1 commit record ----+
    T2 commit record -----+--> WAL buffer
    T3 commit record ----+          |
                                   v
                              One flush
                                   |
                         Durable through LSN X
                                   |
                         ACK T1, T2, T3

Group commit cải thiện throughput mà vẫn giữ durability nếu ACK chỉ được gửi sau khi flush đã bao phủ commit record tương ứng.

### 10.3. Synchronous và asynchronous commit

Một số hệ thống cho phép cấu hình commit chờ WAL flush hay không:

- **Synchronous/durable commit:** client chỉ nhận thành công sau khi commit record đạt mức durability được cam kết.
- **Asynchronous commit:** client có thể nhận thành công trước khi commit record được flush; crash ngay sau ACK có thể làm mất transaction vừa báo thành công.

Tên cấu hình và guarantee cụ thể phụ thuộc engine. Cần hiểu liệu flush có bao gồm fsync/force unit access hoặc cơ chế tương đương và storage có bảo đảm thực hiện đúng hay không.

## 11. Torn page, partial write và bảo vệ page

### 11.1. Torn page

Một page database có thể lớn hơn đơn vị ghi nguyên tử của thiết bị. Nếu mất điện giữa lúc ghi page, một phần page mới và một phần page cũ có thể cùng tồn tại. Đây là **torn page** hoặc partial page write.

WAL record thông thường có thể đủ để redo thay đổi logic, nhưng nếu page gốc bị hỏng cấu trúc, engine cần cách khôi phục một page hợp lệ trước khi redo.

### 11.2. Full-page image

Một số hệ thống ghi full-page image (FPI) hoặc page image vào WAL tại một số thời điểm, chẳng hạn lần thay đổi đầu tiên của page sau checkpoint. Nếu phát hiện torn page, recovery có thể khôi phục page từ image rồi tiếp tục redo các thay đổi sau đó.

FPI làm tăng dung lượng WAL, nhưng giúp phục hồi page khi partial write. Cơ chế và thời điểm ghi image tùy engine.

### 11.3. Doublewrite buffer

Một số storage engine dùng **doublewrite buffer**: ghi page vào vùng an toàn trước, flush vùng đó, rồi ghi page vào vị trí cuối. Nếu crash trong lúc ghi vị trí cuối, engine có thể lấy bản page đầy đủ từ doublewrite area.

Đây là một cách bảo vệ torn page, khác với full-page image trong WAL. Không phải engine nào cũng dùng doublewrite; một số dựa vào atomic write, checksums, FPI hoặc cơ chế storage khác.

### 11.4. Checksum và phát hiện corruption

Checksum trên page giúp phát hiện page bị hỏng hoặc dữ liệu đọc không khớp. Checksum không tự sửa dữ liệu; cần WAL, backup, replica hoặc page repair mechanism để phục hồi.

Một hệ thống cần phân biệt lỗi page checksum, lỗi thiết bị, log corruption và lỗi logic ứng dụng vì mỗi loại có quy trình phục hồi khác nhau.

## 12. WAL segment, retention và archive

### 12.1. WAL segment

WAL thường được chia thành các segment hoặc file có kích thước cố định/được quản lý theo vòng quay. Khi segment đầy, engine chuyển sang segment tiếp theo. Segment cũ chỉ được tái sử dụng hoặc xóa khi không còn cần cho recovery hoặc các chức năng phụ thuộc.

### 12.2. Vì sao không thể xóa log ngay sau checkpoint?

Một segment có thể còn cần cho:

- Crash recovery từ checkpoint.
- Replica chưa nhận log.
- Point-in-time recovery (PITR).
- Backup đang yêu cầu một chuỗi log nhất quán.
- Replication slot hoặc consumer còn giữ vị trí đọc.
- Recovery của transaction/feature khác theo engine.

Do đó, checkpoint không đồng nghĩa tất cả WAL trước checkpoint có thể xóa ngay. Hệ thống cần xét mọi consumer và retention policy.

### 12.3. WAL archiving

**WAL archiving** sao chép các segment đã hoàn tất tới vùng lưu trữ archive độc lập. Kết hợp base backup với chuỗi WAL liên tục, hệ thống có thể khôi phục tới một thời điểm cụ thể trước sự cố.

Archive cần được giám sát về:

- Tốc độ archive và backlog.
- Lỗi upload hoặc checksum.
- Dung lượng và retention.
- Tính liên tục của sequence.
- Khả năng truy cập khi restore.
- Mã hóa và quyền truy cập.

Nếu một segment bị thiếu hoặc hỏng, khả năng PITR có thể dừng ở trước khoảng trống đó.

## 13. Point-in-Time Recovery (PITR)

### 13.1. Khái niệm

PITR cho phép khôi phục database từ một base backup rồi phát lại WAL tới một thời điểm hoặc vị trí xác định, thay vì chỉ khôi phục trạng thái mới nhất.

Ví dụ, một lệnh xóa nhầm được commit lúc 14:05. Nếu có backup trước thời điểm đó và archive WAL liên tục, có thể restore vào một instance riêng tới 14:04:59 để lấy lại dữ liệu trước thao tác xóa.

### 13.2. Quy trình khái quát

1. Chọn base backup hợp lệ trước thời điểm mục tiêu.
2. Khôi phục backup vào một instance hoặc data directory riêng.
3. Cung cấp các WAL segment cần thiết theo thứ tự.
4. Chọn recovery target: timestamp, transaction/LSN hoặc marker tùy engine.
5. Replay log tới target.
6. Kiểm tra dữ liệu và tính toàn vẹn.
7. Promote/open instance phục hồi theo quy trình vận hành.

### 13.3. PITR không thay thế backup

WAL archive không đủ nếu không có base backup. Base backup cũng không đủ để phục hồi tới một thời điểm sau backup nếu thiếu chuỗi WAL liên tục.

Cần kiểm thử restore định kỳ. Một archive job báo thành công không chứng minh rằng toàn bộ chuỗi log và backup có thể được dùng để khôi phục.

## 14. Checkpoint và WAL trong replication

Replication thường dùng WAL hoặc một log stream tương đương để chuyển thay đổi tới follower. Các vị trí cần theo dõi có thể gồm:

- Log đã được leader tạo.
- Log đã gửi qua mạng.
- Log follower đã nhận.
- Log follower đã flush bền vững.
- Log follower đã replay/apply.

Checkpoint có thể ảnh hưởng tới retention và vị trí bắt đầu phục hồi, nhưng không đồng nghĩa follower đã nhận hoặc apply log tới checkpoint. Replica lag cần được đo riêng.

Một replica bị gián đoạn quá lâu có thể mất segment cần thiết do retention. Khi đó, nó có thể cần base backup mới thay vì chỉ tiếp tục stream từ LSN cũ.

WAL archive cũng có thể phục vụ PITR và bootstrap replica, nhưng cần cấu hình retention đủ dài và storage độc lập.

## 15. Tình huống phục hồi sau crash

Giả sử database có hai transaction:

- T1 cập nhật số dư tài khoản A từ 1.000 xuống 900 và đã commit bền vững.
- T2 cập nhật số dư tài khoản B từ 500 xuống 300 nhưng chưa commit.
- Một phần dirty page của T1 và T2 đã được ghi xuống data file.
- Sau đó máy chủ mất điện.

Sau restart, recovery cần:

1. Đọc checkpoint gần nhất.
2. Phân tích WAL để xác định T1 đã commit và T2 còn active.
3. Redo các thay đổi cần thiết để bảo đảm T1 xuất hiện đầy đủ.
4. Undo thay đổi chưa commit của T2 nếu chúng đã tác động tới page bền vững.
5. Hoàn tất recovery và mở database cho workload.

Trạng thái cuối phải giữ A=900 và B=500. Không thể quyết định chỉ dựa vào page trên disk vì page có thể chứa thay đổi chưa commit hoặc thiếu thay đổi đã commit.

## 16. Quan sát và vận hành WAL/checkpoint/recovery

### 16.1. Chỉ số WAL

Theo dõi:

- WAL bytes generated per second.
- Log write/flush latency.
- Flush LSN và current LSN.
- WAL segment count và disk usage.
- Archive success/failure và archive backlog.
- Replica receive/flush/replay positions.
- Log retention bị giữ bởi backup hoặc replication consumer.

WAL tăng nhanh có thể do write workload lớn, bulk update, index maintenance, full-page image hoặc checkpoint policy. Cần tìm nguyên nhân thay vì chỉ tăng disk vô hạn.

### 16.2. Chỉ số checkpoint

Theo dõi:

- Số checkpoint trong một khoảng thời gian.
- Thời gian checkpoint.
- Số page được flush.
- I/O bandwidth và latency trong checkpoint.
- Dirty page backlog.
- WAL generated giữa hai checkpoint.
- Thời gian recovery dự kiến/đo được sau restart.

Checkpoint quá dồn dập có thể tạo I/O spike; checkpoint quá thưa có thể tăng thời gian recovery và dung lượng WAL cần giữ.

### 16.3. Chỉ số recovery

Theo dõi:

- Thời gian analysis/redo/undo.
- Số log record được scan hoặc replay.
- Số transaction phải rollback.
- Page checksum/corruption error.
- Thời gian database sẵn sàng nhận kết nối.
- Số WAL segment thiếu hoặc không đọc được.

Các chỉ số này giúp đánh giá RTO thực tế, không chỉ dựa vào cấu hình trên giấy.

### 16.4. Cảnh báo vận hành

- Disk WAL/archive gần đầy.
- Archive backlog tăng hoặc segment bị thiếu.
- Checkpoint kéo dài bất thường.
- Log flush latency tăng cao.
- Replica giữ WAL quá lâu.
- Database restart thường xuyên hoặc recovery vượt RTO.
- Page checksum error hoặc WAL corruption.
- Async commit được bật trong workload yêu cầu durability mạnh.

## 17. Kiểm thử crash recovery

Không thể chứng minh recovery chỉ bằng việc database đang chạy ổn định. Cần diễn tập trong môi trường kiểm thử với các kịch bản có kiểm soát:

1. Commit transaction và xác minh dữ liệu đã tồn tại.
2. Tạo transaction chưa commit rồi dừng tiến trình đột ngột.
3. Tạo workload có nhiều dirty page trong lúc checkpoint chạy.
4. Crash sau khi commit record flush nhưng trước khi data page flush.
5. Crash trong khi recovery đang redo/undo để xác minh recovery có thể tiếp tục.
6. Kiểm tra WAL archive và restore tới một thời điểm trước/sau thao tác thử.
7. Mô phỏng disk full hoặc archive destination unavailable.
8. Kiểm tra checksum và phát hiện page corruption theo cơ chế được hỗ trợ.
9. Đo thời gian phục hồi và so sánh với RTO/RPO.

Không thực hiện thử nghiệm crash trên production nếu chưa có kế hoạch, phạm vi và phương án phục hồi được phê duyệt. Dùng môi trường cô lập, snapshot/backup thử nghiệm và xác minh kết quả dữ liệu sau mỗi kịch bản.

## 18. Những nhầm lẫn thường gặp

**“WAL nghĩa là data page được ghi trước commit.”** Không. WAL cho phép commit record bền vững trước khi dirty page được ghi xuống data file.

**“Chỉ cần append log là transaction đã durable.”** Không. Log có thể vẫn ở RAM hoặc cache chưa bền vững. Cần biết commit ACK được gửi sau mốc flush nào.

**“Checkpoint là backup.”** Không. Checkpoint chỉ tạo mốc phục hồi và điều phối trạng thái/log; nó không thay thế bản sao dữ liệu độc lập.

**“Checkpoint luôn flush mọi dirty page.”** Không. Fuzzy checkpoint và cơ chế từng engine có thể không flush toàn bộ page tại một thời điểm.

**“Crash recovery chỉ cần REDO.”** Không phải luôn. Nếu page đã chứa thay đổi của transaction chưa commit, recovery cần UNDO hoặc cơ chế tương đương.

**“Transaction commit thì mọi page đã nằm trong data file.”** Không. Commit durability có thể được bảo đảm bởi WAL; data page có thể được ghi sau.

**“WAL segment cũ xóa được ngay sau checkpoint.”** Không. Replica, archive, PITR, backup hoặc consumer khác có thể còn cần log.

**“Checksum sửa được page hỏng.”** Không. Checksum phát hiện sai lệch; phục hồi cần WAL image, replica, backup hoặc cơ chế repair.

**“Có backup và WAL là chắc chắn restore được.”** Chỉ khi backup hợp lệ, chuỗi WAL liên tục, archive đọc được và quy trình restore đã được kiểm thử.

**“Recovery xong là không mất transaction nào.”** Không. Guarantee phụ thuộc commit durability, sync policy, storage và phạm vi sự cố. Async commit hoặc lỗi storage có thể làm mất transaction đã ACK theo cấu hình yếu hơn.

## 19. Nguyên tắc thiết kế độ tin cậy

Khi vận hành một database dùng WAL:

1. Xác định chính xác durability policy của commit.
2. Bảo đảm write-ahead rule giữa log và data page.
3. Theo dõi LSN, flush position và page state.
4. Chọn checkpoint interval/target theo workload và RTO.
5. Theo dõi dirty page, checkpoint I/O và WAL growth.
6. Giữ WAL đủ lâu cho crash recovery, replica và PITR.
7. Archive log tới storage độc lập và giám sát tính liên tục.
8. Có base backup hợp lệ và kiểm thử restore.
9. Hiểu cơ chế bảo vệ torn page và checksum của engine.
10. Diễn tập crash recovery, failover và point-in-time restore.
11. Giới hạn quyền truy cập, mã hóa log/archive và bảo vệ metadata nhạy cảm.
12. Ghi lại RPO/RTO thực tế sau mỗi lần diễn tập.

Độ tin cậy không đến từ một tham số đơn lẻ. Nó là kết quả của thứ tự ghi đúng, log bền vững, checkpoint phù hợp, recovery algorithm đã kiểm thử và backup có thể restore.

## 20. Kết nối với nền tảng hệ thống máy tính

WAL, checkpoint và crash recovery kết nối nhiều lớp của hệ thống:

- **Biểu diễn dữ liệu:** log record mô tả thay đổi bằng định dạng nhị phân, LSN và metadata transaction.
- **Bộ nhớ:** buffer pool giữ dirty page; mất nguồn điện làm mất dữ liệu volatile chưa được flush.
- **Lưu trữ:** thứ tự ghi, flush, fsync, atomic write và durability của thiết bị quyết định độ tin cậy.
- **Hệ điều hành:** filesystem, page cache, I/O scheduler và system call ảnh hưởng thời điểm dữ liệu thực sự được ghi.
- **Đồng thời:** transaction state, lock, commit order, redo và undo xác định trạng thái có thể quan sát.
- **Mạng và hệ phân tán:** WAL streaming, archive và replica position ảnh hưởng failover và phục hồi node.
- **Độ tin cậy:** checkpoint, backup, PITR, checksum, RPO và RTO quyết định khả năng phục hồi thực tế.

Khi điều tra một sự cố database, hãy lần theo thứ tự: transaction tạo log, log đạt durability ở LSN nào, data page đã flush tới đâu, checkpoint ghi nhận trạng thái nào và recovery đã redo/undo những gì. Chuỗi bằng chứng này giúp giải thích vì sao dữ liệu đã commit còn tồn tại, vì sao transaction chưa commit bị loại bỏ và vì sao thời gian restart thay đổi theo lượng log cùng checkpoint.

