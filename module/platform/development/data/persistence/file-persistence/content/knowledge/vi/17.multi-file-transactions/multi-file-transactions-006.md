# Phân biệt phục hồi bằng áp dụng lại và bằng hoàn tác

## Mục tiêu của bài học

Một giao dịch nhiều tệp có thể cập nhật nhiều file dữ liệu, index, manifest hoặc metadata. Ví dụ, chuyển tiền có thể sửa hai file tài khoản và một file lịch sử; cập nhật một đối tượng có thể ghi file nội dung rồi thay đổi index tra cứu. Nếu process dừng giữa các lần ghi, trên đĩa có thể chỉ còn một phần thay đổi.

Để phục hồi đúng, hệ thống cần biết thay đổi nào phải được giữ và thay đổi nào phải bị loại bỏ. Hai cách cơ bản là:

- **Redo (áp dụng lại):** đọc thông tin thay đổi đã ghi vào log và thực hiện lại để đưa dữ liệu về trạng thái cần có.
- **Undo (hoàn tác):** dùng thông tin trạng thái trước thay đổi để khôi phục dữ liệu về trạng thái cũ.

Redo và undo giải quyết hai chiều khác nhau của recovery. Redo tái tạo thay đổi cần tồn tại; undo loại bỏ thay đổi không được commit. Một hệ thống có thể dùng riêng một cách nếu protocol ghi dữ liệu phù hợp, hoặc kết hợp cả hai để hỗ trợ cập nhật tại chỗ và recovery sau crash.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, các kỹ thuật này cần phối hợp với Path, Files, FileChannel, khóa liên tiến trình, ghi nguyên tử, checksum, force, backup và kiểm thử lỗi. Bài học tập trung vào cách chọn protocol và thứ tự ghi để nhiều file cùng đạt trạng thái nhất quán.

Bài học này trình bày:

- Trạng thái transaction và điểm commit bền vững.
- Cấu trúc log với transaction ID, LSN, before-image và after-image.
- Redo logging, undo logging và undo/redo logging.
- Write-ahead logging (WAL) và thứ tự force.
- Recovery khi crash trước, trong và sau commit.
- Tính idempotent của thao tác redo/undo.
- Khôi phục nhiều file, checkpoint và log truncation.
- Java implementation ở mức FileChannel.
- Kiểm thử crash, partial write, retry và restore.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Bài toán: giao dịch nhiều tệp bị dừng giữa chừng

Giả sử ứng dụng chuyển 100 đơn vị từ tài khoản A sang tài khoản B. Dữ liệu được lưu trong hai file:

~~~text
accounts/
  A.dat
  B.dat
~~~

Trạng thái ban đầu:

~~~text
A.balance = 500
B.balance = 200
~~~

Giao dịch cần tạo trạng thái:

~~~text
A.balance = 400
B.balance = 300
~~~

Nếu ứng dụng ghi A.dat trước rồi crash trước khi ghi B.dat, dữ liệu trên đĩa có thể thành:

~~~text
A.balance = 400
B.balance = 200
~~~

Đây là trạng thái không nhất quán: tiền đã bị trừ khỏi A nhưng chưa được cộng vào B.

Một transaction manager cần ghi lại đủ thông tin để sau restart quyết định:

- Transaction đã commit chưa?
- Nếu đã commit, thay đổi nào còn thiếu và phải áp dụng lại?
- Nếu chưa commit, thay đổi nào đã chạm vào file và phải hoàn tác?
- Nếu recovery bị crash giữa chừng, lần recovery tiếp theo có thể chạy lại an toàn không?

## 2. Redo và undo khác nhau ở điều gì?

Giả sử một record có giá trị trước là 500 và giá trị sau là 400.

~~~text
Before image: 500
After image:  400
~~~

Redo áp dụng after-image:

~~~text
current value := 400
~~~

Undo áp dụng before-image:

~~~text
current value := 500
~~~

Có thể nhớ:

| Cơ chế | Hành động | Mục tiêu |
|---|---|---|
| Redo | Áp dụng lại thay đổi | Đảm bảo thay đổi cần giữ xuất hiện trên file |
| Undo | Khôi phục trạng thái trước thay đổi | Loại bỏ thay đổi của transaction chưa commit |

Redo thường cần after-image hoặc operation có thể phát lại. Undo thường cần before-image hoặc thông tin đảo ngược tương đương.

Nếu log lưu cả before-image và after-image, hệ thống có thể hỗ trợ cả hai hướng.

## 3. Transaction có các trạng thái rõ ràng

Một transaction nhiều tệp có thể đi qua các trạng thái:

~~~text
NEW
 |
 v
ACTIVE
 |
 +---- lỗi ----> ABORTING ----> ABORTED
 |
 v
COMMITTING
 |
 v
COMMITTED
~~~

Ý nghĩa:

- ACTIVE: transaction đang tạo thay đổi.
- COMMITTING: transaction đã bắt đầu quy trình commit nhưng chưa có bằng chứng commit bền vững.
- COMMITTED: commit record đã được force theo durability contract.
- ABORTING: recovery hoặc ứng dụng đang hoàn tác.
- ABORTED: undo đã hoàn tất và trạng thái abort được ghi nhận.

Không nên suy ra transaction đã commit chỉ vì một số file đã có giá trị mới. Dấu mốc quyết định là commit record hợp lệ và bền vững trong transaction log, hoặc một commit pointer tương đương được protocol định nghĩa.

## 4. Log là nguồn thông tin cho recovery

Transaction log lưu thứ tự các thay đổi và trạng thái transaction. Một record log thường có:

| Trường | Vai trò |
|---|---|
| LSN | Log Sequence Number, thứ tự toàn cục của record |
| transactionId | Transaction sở hữu thay đổi |
| prevLSN | Record trước đó của cùng transaction |
| type | BEGIN, UPDATE, COMMIT, ABORT, CLR... |
| fileId | Định danh file dữ liệu |
| offset/key | Vị trí hoặc khóa cần cập nhật |
| beforeImage | Byte hoặc giá trị trước thay đổi |
| afterImage | Byte hoặc giá trị sau thay đổi |
| checksum | Phát hiện record log bị cắt hoặc hỏng |

LSN phải tăng đơn điệu trong phạm vi log generation. Transaction ID phải duy nhất trong phạm vi mà recovery có thể gặp. Không dùng đường dẫn tùy ý từ record log để mở file; fileId phải được ánh xạ qua registry tin cậy nằm dưới root dữ liệu.

## 5. Before-image và after-image

Before-image là dữ liệu trước khi cập nhật. Nó hỗ trợ undo.

After-image là dữ liệu sau khi cập nhật. Nó hỗ trợ redo.

Ví dụ thay đổi số dư:

~~~text
UPDATE
  txId: TX-104
  lsn: 820
  fileId: account-A
  offset: 0
  before: 500
  after: 400
~~~

Nếu transaction chưa commit và file đã chứa 400, recovery có thể undo bằng cách ghi lại 500.

Nếu transaction đã commit nhưng file vẫn còn 500, recovery có thể redo bằng cách ghi 400.

Với file dạng record, image có thể là toàn bộ record hoặc một phần byte được định nghĩa chính xác. Nếu chỉ log delta, phải bảo đảm phép biến đổi đảo ngược và phát lại có quy tắc rõ, đặc biệt khi có cập nhật đồng thời.

## 6. Redo logging: áp dụng lại thay đổi đã commit

Trong redo logging thuần, ứng dụng ghi after-image vào log trước. Dữ liệu chính chưa được cập nhật trước commit. Sau khi commit record đã bền vững, ứng dụng có thể áp dụng after-image lên các file dữ liệu.

Ví dụ:

~~~text
1. Append BEGIN TX-104
2. Append UPDATE A: after=400
3. Append UPDATE B: after=300
4. Force log
5. Append COMMIT TX-104
6. Force log
7. Apply after-image to A.dat
8. Apply after-image to B.dat
9. Force data files
~~~

Nếu crash sau bước 6 nhưng trước khi ghi xong A và B, recovery thấy COMMIT và redo các after-image còn thiếu.

Nếu crash trước khi COMMIT được force, transaction chưa commit; redo-only protocol không áp dụng các after-image đó.

Điều kiện quan trọng: trong redo-only deferred-update protocol, thay đổi chưa commit không được ghi vào file dữ liệu chính. Nếu ứng dụng đã ghi dữ liệu chưa commit ra file, redo-only không đủ để loại bỏ chúng; cần undo hoặc copy-on-write isolation.

## 7. Undo logging: hoàn tác thay đổi chưa commit

Trong undo logging thuần, ứng dụng lưu before-image trước khi ghi dữ liệu mới lên file chính.

Ví dụ:

~~~text
1. Append BEGIN TX-104
2. Append UPDATE A: before=500
3. Force log
4. Write A.dat = 400
5. Append UPDATE B: before=200
6. Force log
7. Write B.dat = 300
8. Force A.dat and B.dat
9. Append COMMIT TX-104
10. Force log
~~~

Ở protocol undo-only đơn giản này, mọi data file đã sửa phải được force trước khi commit record được ghi và force. Khi commit record bền vững, dữ liệu mới đã bền vững; do đó recovery không cần redo transaction đã commit.

Nếu crash trước commit, recovery đọc before-image và khôi phục các file về giá trị trước giao dịch.

Đổi lại, force tất cả file dữ liệu trước commit có thể làm commit chậm. Undo-only thường không phù hợp khi muốn commit record được xác nhận trước khi data page đã được ghi bền vững.

## 8. Undo/redo logging: kết hợp hai hướng

Undo/redo logging ghi cả before-image và after-image. Nó cho phép hệ thống cập nhật file tại chỗ trước commit, đồng thời vẫn có thể redo các thay đổi cần thiết và undo transaction chưa commit.

Một protocol điển hình:

~~~text
1. Append BEGIN
2. Append UPDATE with before-image + after-image
3. Force log record trước khi ghi data file
4. Apply after-image lên file dữ liệu
5. Có thể force data file trước hoặc sau commit theo policy
6. Append COMMIT
7. Force commit record
8. Trả thành công cho caller
~~~

WAL bảo đảm log chứa đủ thông tin trước khi data file có thể ghi thay đổi tương ứng.

Khi recovery, một thiết kế kiểu ARIES có thể redo các log update cần thiết để tái tạo lịch sử đã xảy ra, sau đó undo những transaction chưa commit. Cách này hỗ trợ steal/no-force: data của transaction chưa commit có thể đã xuống đĩa, và data của transaction đã commit có thể chưa xuống đĩa.

Đây là cách linh hoạt hơn nhưng phức tạp hơn: cần LSN trên page/record, prevLSN, undo chain, compensation log record và checkpoint.

## 9. So sánh ba protocol

| Đặc điểm | Redo-only | Undo-only | Undo/redo |
|---|---|---|---|
| Log cần | After-image | Before-image | Cả before và after |
| Ghi data trước commit | Không trong deferred update | Có thể | Có thể |
| Force log trước data write | Log chứa after-image phải bền vững trước khi apply | Before-image phải bền vững trước khi ghi data | Update log phải bền vững trước khi ghi data |
| Commit cần chờ data file force? | Không, nếu redo log và commit record đã force | Có, theo protocol undo-only đơn giản | Không nhất thiết, nếu recovery có thể redo |
| Recovery transaction đã commit | Redo | Không cần redo nếu data đã force trước commit | Redo khi cần |
| Recovery transaction chưa commit | Bỏ qua after-image chưa commit | Undo | Undo sau redo |
| Độ phức tạp | Thấp đến vừa | Thấp đến vừa | Cao hơn |

Không có protocol nào tự động tốt nhất. Hãy chọn theo yêu cầu latency, dung lượng log, khả năng cập nhật tại chỗ và mức độ phức tạp có thể vận hành.

## 10. Write-ahead logging (WAL)

WAL là quy tắc về thứ tự bền vững:

**Log record mô tả thay đổi phải được force trước khi data file chứa thay đổi đó được force.**

Nếu record log có LSN 820 cập nhật offset trong A.dat, page/file region chứa thay đổi không được ghi bền vững trước khi log tới LSN 820 đã bền vững.

Một invariant thường dùng:

~~~text
dataFile.pageLSN = N
    implies
durableLogLSN >= N
~~~

Nếu data file có LSN mới hơn log bền vững, recovery có thể không biết phải redo hoặc undo điều gì.

WAL không có nghĩa là force log sau mỗi byte. Có thể gom nhiều log record rồi force một batch, nhưng không được force data file vượt qua LSN mà log tương ứng chưa bền vững.

## 11. Thứ tự commit và ACK

Caller chỉ nên nhận xác nhận thành công sau khi commit record đã được force theo durability contract.

Với redo logging:

~~~text
UPDATE records -> force log -> COMMIT -> force log -> ACK
                                             |
                                             +--> data files can be flushed later
~~~

Với undo-only:

~~~text
before-images -> force log
             -> write data files
             -> force all changed files
             -> COMMIT -> force log -> ACK
~~~

Với undo/redo WAL:

~~~text
update records (before + after) -> force log before data writes
                                -> apply data updates
                                -> COMMIT -> force log -> ACK
~~~

Nếu process crash sau khi commit record được force nhưng trước khi gửi response, caller có thể không biết transaction đã commit. Đây là ambiguous outcome. Dùng transaction ID hoặc idempotency key để caller truy vấn trạng thái hoặc retry mà không tạo giao dịch trùng.

## 12. Redo-only recovery hoạt động thế nào?

Recovery scan log, xác định transaction nào có COMMIT hợp lệ, rồi áp dụng after-image của những transaction đã commit.

~~~text
Log:
  BEGIN T1
  UPDATE T1 A: 500 -> 400
  UPDATE T1 B: 200 -> 300
  COMMIT T1
  BEGIN T2
  UPDATE T2 C: 700 -> 650
  -- crash

Recovery:
  T1 committed  -> REDO A=400, B=300
  T2 uncommitted -> IGNORE its after-images
~~~

Đây là deferred update: file dữ liệu chính chỉ được cập nhật từ transaction đã commit. Nếu transaction T2 đã lỡ ghi C=650 trước crash, giả định redo-only bị vi phạm và dữ liệu T2 sẽ không tự được khôi phục về 700.

## 13. Undo-only recovery hoạt động thế nào?

Recovery xác định transaction không có COMMIT hợp lệ và áp dụng before-image theo thứ tự ngược.

~~~text
Log:
  BEGIN T1
  UPDATE T1 A: before=500
  UPDATE T1 B: before=200
  COMMIT T1
  BEGIN T2
  UPDATE T2 C: before=700
  UPDATE T2 D: before=900
  -- crash

Recovery:
  T1 committed -> keep data as written and forced before commit
  T2 active    -> UNDO D=900, then UNDO C=700
~~~

Undo theo thứ tự ngược vì các cập nhật sau có thể phụ thuộc vào trạng thái do cập nhật trước tạo ra. Ví dụ cùng một file offset bị sửa nhiều lần trong một transaction; undo theo thứ tự ghi ngược sẽ khôi phục đúng chuỗi trạng thái.

## 14. Undo/redo recovery: phân tích, redo rồi undo

Một recovery kiểu ARIES thường chia thành các pha:

1. **Analysis:** đọc checkpoint và log để xác định transaction đang hoạt động, trạng thái commit và LSN liên quan.
2. **Redo:** phát lại các thay đổi cần thiết để khôi phục lịch sử đã được log, kể cả một số thay đổi của transaction chưa commit.
3. **Undo:** hoàn tác các transaction chưa commit theo thứ tự ngược, ghi compensation log record để recovery có thể tiếp tục nếu lại crash.

Sơ đồ:

~~~text
Log + checkpoint
       |
       v
   ANALYSIS
       |
       v
     REDO
       |
       v
     UNDO
       |
       v
Recovery complete
       |
       v
Open store for normal traffic
~~~

Redo-before-undo quan trọng khi data của transaction chưa commit có thể đã được ghi xuống file. Recovery trước tiên tái tạo đúng lịch sử log, sau đó mới loại bỏ phần transaction chưa commit.

Một triển khai đơn giản hơn có thể không cần đầy đủ ARIES, nhưng phải ghi rõ invariant và thứ tự recovery tương ứng.

## 15. Ví dụ crash và quyết định recovery

| Vị trí crash | Redo-only | Undo-only | Undo/redo |
|---|---|---|---|
| Trước UPDATE log | Không có thay đổi cần áp dụng | Không có thay đổi | Không có thay đổi |
| Sau UPDATE log, trước COMMIT | Bỏ qua transaction | Undo nếu data đã ghi | Redo history rồi undo transaction |
| Sau COMMIT force, trước data write | Redo committed transaction | Không xảy ra nếu protocol buộc force data trước COMMIT | Redo nếu page/file chưa có thay đổi |
| Sau một phần data write, trước COMMIT | Vi phạm deferred-update nếu data bị ghi | Undo phần đã ghi | Redo history rồi undo |
| Sau COMMIT force, trước ACK | Transaction đã commit; retry phải nhận diện cùng ID | Transaction đã commit và data đã force | Transaction đã commit; redo khi cần |
| Trong recovery | Lặp redo phải an toàn | Lặp undo phải an toàn | Redo và undo phải tiếp tục được từ log |

Bảng này giả định log record và commit marker đã được phân loại bằng checksum/sequence hợp lệ. Một commit record bị cắt ở cuối không phải commit hợp lệ.

## 16. Multi-file transaction cần một log chung

Nếu transaction sửa nhiều file, mỗi file có log riêng mà không có coordinator sẽ khó xác định transaction đã commit toàn cục hay chưa.

Ví dụ:

~~~text
store/
  data/
    account-A.dat
    account-B.dat
    transfer-history.dat
  wal/
    transactions.log
  control/
    CURRENT
~~~

Transaction log chung ghi tất cả update record và một commit marker. Mỗi update phải có fileId, offset/key, before/after image và LSN.

Recovery dùng cùng một transaction ID để xác định tất cả file thuộc giao dịch. Không xem từng file được ghi thành công là một commit riêng.

Một file có thể được mở bằng FileChannel riêng, nhưng commit logic vẫn phải nằm trong transaction coordinator chung.

## 17. Atomicity và visibility là hai yêu cầu khác nhau

Redo/undo bảo đảm khả năng phục hồi sau crash. Chúng không tự động ngăn reader đang chạy nhìn thấy trạng thái giữa transaction.

Ví dụ transaction đang cập nhật A.dat rồi B.dat. Một reader không khóa có thể đọc A mới và B cũ ngay cả khi recovery sau crash có thể sửa lại.

Để runtime reader không thấy trạng thái nửa chừng, cần thêm một cơ chế visibility:

- Giữ read/write lock trong suốt transaction.
- Reader dùng snapshot generation.
- Dùng copy-on-write và atomic replace một manifest duy nhất.
- Reader kiểm tra commit metadata trước khi chấp nhận version.
- Dùng MVCC với transaction visibility rules.

Atomicity sau crash và isolation khi nhiều thread/process hoạt động là hai thuộc tính riêng. Thiết kế phải giải quyết cả hai.

## 18. Chọn đơn vị log: record, file hay page

Log có thể lưu:

- **Logical operation:** ví dụ tăng số dư 100 hoặc xóa key.
- **Physical image:** byte trước/sau tại offset cụ thể.
- **Page image:** toàn bộ page/block.
- **File replacement:** tên file generation mới và pointer commit.

Logical log nhỏ hơn nhưng redo/undo phải có semantics ổn định và operation có thể phát lại an toàn. Physical image dễ áp dụng chính xác hơn nhưng tốn dung lượng và phụ thuộc layout. Page image phù hợp khi file có cấu trúc page. File replacement phù hợp với copy-on-write hoặc immutable generation.

Chọn đơn vị log nhất quán với reader và storage format. Không lưu offset byte rồi thay đổi layout mà không version hóa protocol.

## 19. Thiết kế record log có framing

Không nối các chuỗi text mà không có ranh giới. Một record nhị phân có thể có:

~~~text
+---------+---------+---------+-----------+---------+
| Magic   | Length  | LSN     | Payload   | CRC32C  |
+---------+---------+---------+-----------+---------+
~~~

Payload có transaction ID, type, file ID, offset, before-image và after-image.

Reader cần kiểm tra:

- Magic và format version.
- Length không âm và không vượt giới hạn.
- LSN hợp lệ và đúng thứ tự.
- Transaction ID hợp lệ.
- File ID thuộc registry được phép.
- Checksum đúng.
- Record đủ byte trước EOF.

Nếu EOF nằm giữa record cuối, có thể xem là tail chưa hoàn chỉnh và truncate theo protocol. Nếu checksum sai ở giữa log, dừng recovery và giữ bằng chứng; không tự cắt bỏ phần sau.

## 20. Java: ghi đầy đủ log record

FileChannel.write có thể ghi ít byte hơn buffer còn lại. Helper cần lặp tới khi buffer hết.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written <= 0) {
            throw new IOException("Ghi log không tiến triển");
        }
    }
}
~~~

Một transaction log append record cần:

1. Serialize record với LSN và checksum.
2. Lấy log writer lock.
3. Đặt vị trí cuối tệp sau khi đã khóa.
4. Ghi hết frame.
5. Force log nếu protocol cần record bền vững trước bước kế tiếp.
6. Nhả lock.

Nếu nhiều process cùng ghi log, cần thêm FileLock trên lock file ổn định. Mọi writer phải dùng cùng thứ tự lấy JVM lock và FileLock.

## 21. Java: force log trước khi ghi data

Ví dụ helper dưới đây minh họa nguyên tắc WAL. Caller phải giữ transaction lock thích hợp và tự quản lý LSN/transaction state.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void appendWalBeforeData(
        FileChannel wal,
        ByteBuffer encodedUpdate) throws IOException {

    wal.position(wal.size());
    writeFully(wal, encodedUpdate);
    wal.force(true);
}
~~~

Chỉ sau khi helper hoàn tất mới được ghi data file tương ứng nếu protocol cho phép cập nhật tại chỗ.

Trong production, không nên tạo một FileChannel dùng chung mà không có synchronization. Cần một WAL manager quản lý thứ tự append, LSN, group commit và force. Nếu group commit, mỗi transaction chỉ được phép ghi data sau khi future xác nhận LSN của nó đã bền vững.

## 22. Java: áp dụng after-image và before-image

Ví dụ đơn giản ghi một image vào offset đã biết:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static void writeImage(
        FileChannel data,
        long offset,
        byte[] image) throws IOException {

    ByteBuffer buffer = ByteBuffer.wrap(image);
    long position = offset;

    while (buffer.hasRemaining()) {
        int written = data.write(buffer, position);
        if (written <= 0) {
            throw new IOException("Ghi data image không tiến triển");
        }
        position += written;
    }
}
~~~

Redo gọi writeImage với after-image. Undo gọi writeImage với before-image.

Hàm trên chỉ minh họa positional write. Hệ thống thật cần xác minh offset, file identity, record length, version và checksum trước khi áp dụng. Nếu file có thể bị thay thế, log cần chỉ rõ generation/file identity để tránh ghi vào một file mới có cùng tên.

## 23. Idempotency: recovery có thể chạy lại

Recovery có thể crash giữa một lần redo/undo. Lần khởi động sau sẽ gặp lại cùng log record. Vì vậy, áp dụng lại cùng thao tác phải an toàn.

Với after-image, ghi giá trị tuyệt đối thường dễ idempotent:

~~~text
Redo: balance := 400
~~~

Chạy hai lần vẫn là 400.

Một thao tác tương đối như:

~~~text
Redo: balance := balance - 100
~~~

không idempotent nếu chạy hai lần sẽ trừ 200. Muốn dùng logical delta, cần LSN/version guard hoặc deduplication để nhận biết thao tác đã áp dụng.

Tương tự, undo ghi before-image tuyệt đối thường có thể lặp lại. Nhưng nếu transaction sau đã cập nhật cùng vùng dữ liệu, recovery phải tuân thủ thứ tự transaction/lock và không ghi đè thay đổi hợp lệ của transaction khác.

## 24. PageLSN hoặc version guard

Một page hoặc record có thể lưu LSN cuối cùng đã áp dụng. Khi redo record có LSN N:

- Nếu pageLSN >= N, thay đổi đã được áp dụng; bỏ qua.
- Nếu pageLSN < N, áp dụng after-image và cập nhật pageLSN = N.

Cơ chế này tránh redo trùng và hỗ trợ recovery từ checkpoint.

Ví dụ:

~~~java
if (page.pageLsn() < logRecord.lsn()) {
    applyAfterImage(page, logRecord.afterImage());
    page.setPageLsn(logRecord.lsn());
    writePage(page);
}
~~~

Đây là pseudocode: pageLSN và data page phải được ghi theo WAL. Nếu pageLSN mới được force mà data image chưa được ghi đầy đủ, metadata version có thể nói sai trạng thái. Cần ghi page và checksum theo một đơn vị có thể phục hồi.

## 25. Undo theo thứ tự ngược và compensation log record

Một transaction có thể cập nhật cùng một file nhiều lần:

~~~text
T1:
  LSN 10: X 100 -> 90
  LSN 12: X 90 -> 80
  LSN 15: X 80 -> 70
~~~

Undo phải đi từ LSN 15 về 12 rồi 10:

~~~text
X := 80
X := 90
X := 100
~~~

Nếu recovery crash sau khi undo LSN 15, lần sau cần biết phần undo đó đã hoàn tất. Một compensation log record (CLR) ghi nhận hành động undo đã thực hiện và vị trí cần tiếp tục.

Trong thiết kế ARIES, CLR là redo-only: nó ghi lại việc undo đã được áp dụng và có thể được redo nếu recovery lại crash. CLR cũng lưu undoNextLSN để recovery tiếp tục phần undo còn lại thay vì hoàn tác cùng một thao tác vô hạn.

Với protocol đơn giản, có thể ghi marker tiến độ undo sau mỗi bước và force trước khi tiếp tục, nhưng marker phải đủ thông tin để phục hồi chính xác.

## 26. Transaction nhiều file: ví dụ đầy đủ

Giả sử chuyển tiền giữa hai tài khoản và ghi một bản ghi lịch sử.

~~~text
File A: balance 500 -> 400
File B: balance 200 -> 300
File H: append transfer TX-104
~~~

Một undo/redo log có thể ghi:

~~~text
BEGIN TX-104
UPDATE A before=500 after=400
UPDATE B before=200 after=300
APPEND H beforeLength=1200 afterBytes=...
COMMIT TX-104
~~~

Nếu crash sau khi A đã ghi nhưng trước khi B ghi:

- Nếu TX-104 chưa commit, undo A về 500.
- Nếu TX-104 đã commit, redo B và H theo after-image.
- Nếu recovery crash trong lúc sửa B, lần recovery tiếp theo phải nhận diện LSN hoặc ghi absolute image để không áp dụng sai.

Đối với thao tác append H, before-image có thể là độ dài trước append và after-image là frame cần thêm. Undo có thể truncate về độ dài cũ chỉ khi không có transaction khác append sau offset đó. Vì thế append log nhiều writer cần khóa hoặc sequence/segment ownership phù hợp.

## 27. Khóa và thứ tự transaction

Undo/redo không giải quyết xung đột giữa hai transaction cùng cập nhật một file. Cần khóa dữ liệu hoặc cơ chế version conflict.

Ví dụ T1 và T2 cùng đọc balance=500:

~~~text
T1 tính 450
T2 tính 430
T1 ghi 450
T2 ghi 430
~~~

Nếu không có khóa hoặc optimistic version check, update của T1 bị mất.

Với nhiều file, khóa theo file ID hoặc key theo một thứ tự toàn cục để tránh deadlock. Giữ khóa cho tới commit/abort nếu protocol cần strict isolation. Reader có thể dùng shared lock hoặc snapshot.

Recovery cũng phải chạy khi writer bình thường đã dừng hoặc bị chặn bởi recovery lock. Không cho transaction mới sửa file trong lúc redo/undo đang quét log.

## 28. Checkpoint và giới hạn recovery time

Nếu log tăng vô hạn, mỗi lần restart phải scan từ đầu. Checkpoint ghi lại một trạng thái recovery đã xác minh:

- Checkpoint LSN.
- Transaction đang active.
- Dirty file/page table hoặc tập file cần xem xét.
- Generation/manifest hiện hành.
- Các file data đã force tới LSN nào.
- Metadata checksum.

Recovery có thể bắt đầu từ checkpoint hợp lệ và scan phần log sau đó. Không xóa log cũ chỉ vì đã tạo checkpoint; chỉ truncate khi mọi transaction cần log cũ đã hoàn tất và mọi data file liên quan đã bền vững theo protocol.

Checkpoint itself cũng cần atomic publication: ghi checkpoint tạm, force, verify, rồi thay pointer. Nếu crash giữa chừng, dùng checkpoint trước đó.

## 29. Khi nào có thể xóa log record?

Một log segment chỉ được thu hồi khi không còn cần cho:

- Redo transaction đã commit nhưng data chưa được force.
- Undo transaction chưa commit.
- Recovery từ checkpoint.
- Transaction đang chạy.
- Backup/restore và replication.
- Retry/idempotency window nếu operation ID được tra cứu từ log.

Với redo-only, không xóa after-image của transaction đã commit trước khi mọi file dữ liệu tương ứng đã được force và checkpoint xác nhận chúng đã áp dụng.

Với undo-only, không xóa before-image khi transaction chưa commit hoặc rollback chưa hoàn tất.

Với undo/redo, cần low-water mark xác định LSN nhỏ nhất còn có thể cần cho redo/undo. Truncate log theo checkpoint và trạng thái transaction, không theo tuổi file đơn thuần.

## 30. Recovery log bị cắt hoặc hỏng

Khi scan log:

- EOF ở giữa frame cuối: tail chưa hoàn chỉnh; có thể truncate về đầu frame cuối theo policy.
- CRC sai ở giữa log: corruption; dừng recovery và giữ bản sao để điều tra.
- LSN lặp hoặc lùi bất hợp lệ: log chain sai.
- Transaction ID không có BEGIN theo protocol: record mồ côi, cần phân loại.
- COMMIT marker không đầy đủ: transaction chưa có commit hợp lệ.
- File ID không được registry nhận diện: không mở path theo dữ liệu không tin cậy.

Không tự bỏ qua một record hỏng ở giữa log rồi tiếp tục. Các record sau có thể phụ thuộc vào nó.

## 31. Backup và restore với redo/undo log

Backup nhất quán cần lưu một checkpoint hoặc manifest cùng log cần thiết để phục hồi từ snapshot đó.

Một quy trình:

1. Chọn checkpoint đã force và xác minh.
2. Pin data files, manifest và log segment cần thiết.
3. Sao chép dữ liệu và log.
4. Ghi metadata backup gồm checkpoint LSN và generation.
5. Xác minh checksum sau copy.
6. Restore vào root riêng.
7. Chạy recovery trên bản restore.
8. Đọc thử dữ liệu và xác minh invariant nghiệp vụ.

Không restore data files từ một thời điểm nhưng log từ thời điểm khác nếu không có protocol xác định quan hệ giữa chúng.

## 32. Kiểm thử crash và recovery

| Điểm dừng | Điều cần xác minh |
|---|---|
| Trước BEGIN | Không có transaction |
| Sau BEGIN | Transaction được nhận diện là chưa commit |
| Sau UPDATE log, trước data write | Redo/undo quyết định đúng theo protocol |
| Sau một phần data write | Undo hoặc redo phục hồi đủ các file |
| Sau force log, trước COMMIT | Transaction vẫn chưa commit |
| Sau COMMIT force, trước ACK | Retry bằng cùng transaction ID không tạo giao dịch mới |
| Trong redo | Chạy lại không áp dụng delta hai lần |
| Trong undo | Recovery tiếp tục đúng vị trí |
| Sau CLR, trước checkpoint | CLR được redo và undo chain tiếp tục |
| Trong checkpoint | Dùng checkpoint cũ hoặc mới hợp lệ |
| Trong log truncation | Không mất log cần cho recovery |
| Sau restore backup | Recovery tạo trạng thái nhất quán |

Test phải kiểm tra nội dung từng file và invariant nghiệp vụ, không chỉ xác minh process khởi động thành công.

## 33. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Gọi redo là rollback | Khôi phục sai hướng | Redo dùng after-image; undo dùng before-image |
| Ghi data trước log | WAL bị vi phạm | Force log trước data write |
| ACK trước commit record force | Caller tưởng đã commit nhưng crash làm mất transaction | ACK sau durable commit |
| Dùng undo-only nhưng commit trước data force | Transaction committed có thể mất data | Force tất cả data trước commit hoặc dùng redo |
| Dùng redo-only nhưng cho phép ghi uncommitted data | Không thể loại bỏ thay đổi chưa commit | Deferred update hoặc thêm undo |
| Redo bằng phép cộng/trừ không guard | Recovery lặp làm thay đổi nhiều lần | Absolute image hoặc LSN/version guard |
| Undo sai thứ tự | Không khôi phục trạng thái ban đầu | Undo theo reverse log order |
| Không log transaction ID/LSN | Không phân biệt transaction và thứ tự | Dùng ID, LSN và chain |
| Chỉ atomic replace từng file | Nhiều file vẫn có thể ở generation trộn | Một manifest commit pointer hoặc transaction log chung |
| Cho writer chạy trong recovery | Redo/undo ghi đè update mới | Recovery lock trước normal traffic |
| Xóa log quá sớm | Không thể redo/undo sau crash | Checkpoint và low-water mark |
| Xóa tombstone hoặc before-image sớm | Dữ liệu cũ có thể sống lại hoặc không rollback được | Retention theo snapshot/transaction |

## 34. Quy trình lựa chọn protocol

Khi thiết kế transaction nhiều tệp, hãy trả lời:

1. Data file có được cập nhật trước commit không?
2. Caller cần ACK ngay sau durable log commit hay chỉ sau data force?
3. Có thể giữ after-image đủ lớn trong log không?
4. Có cần rollback transaction đã ghi một phần không?
5. Reader có thể thấy intermediate state không?
6. Có một commit pointer chung cho mọi file không?
7. Recovery có thể chạy độc quyền trước khi mở traffic không?
8. Log có đủ metadata để tiếp tục nếu recovery lại crash không?

Gợi ý:

- Nếu có thể ghi output mới vào file tạm và publish một manifest nguyên tử, copy-on-write/shadow generation thường đơn giản hơn.
- Nếu dùng deferred update và chỉ áp dụng data sau commit, redo-only có thể phù hợp.
- Nếu ghi trực tiếp trước commit nhưng chấp nhận force data trước commit marker, undo-only có thể đơn giản.
- Nếu cần steal/no-force và cập nhật tại chỗ, undo/redo WAL linh hoạt hơn nhưng cần thiết kế recovery đầy đủ.

## Checklist thiết kế

Trước khi đưa transaction nhiều file vào vận hành, hãy xác nhận:

- Đã định nghĩa transaction state và commit marker chưa?
- Mỗi log record có transaction ID và LSN chưa?
- Before-image và after-image có đúng byte range không?
- WAL có được force trước khi data file ghi bền vững không?
- Protocol redo-only có ngăn uncommitted data chạm file chính không?
- Protocol undo-only có force mọi data file trước commit không?
- ACK có chỉ được trả sau durable commit không?
- Redo và undo có idempotent không?
- Undo có đi theo thứ tự ngược không?
- Có CLR hoặc undo progress marker để recovery tiếp tục không?
- Recovery có chạy trước normal traffic không?
- Reader có cơ chế tránh thấy trạng thái nửa transaction không?
- Checkpoint và log truncation có low-water mark rõ ràng không?
- Backup có đủ data, manifest, checkpoint và log cần thiết không?
- Có test crash ở mọi điểm ghi, force, commit và recovery không?

## Kết luận

Redo và undo là hai hướng phục hồi khác nhau. Redo áp dụng lại after-image để giữ thay đổi cần tồn tại; undo dùng before-image để loại bỏ thay đổi của transaction chưa commit. Redo-only phù hợp với deferred update, undo-only đơn giản cần force dữ liệu trước commit, còn undo/redo WAL hỗ trợ cập nhật tại chỗ và recovery linh hoạt hơn.

Với giao dịch nhiều tệp, log chung phải mô tả transaction ID, thứ tự LSN, file đích và image cần thiết. Log phải bền vững trước data write theo WAL; commit record phải bền vững trước ACK. Recovery cần idempotent, chạy dưới quyền kiểm soát độc quyền, và xử lý redo/undo theo thứ tự được protocol định nghĩa.

Cuối cùng, khả năng phục hồi sau crash không tự bảo đảm reader đang chạy không thấy trạng thái nửa chừng. Hãy kết hợp transaction log với lock, snapshot hoặc manifest commit pointer, checkpoint, backup và fault-injection tests để bảo vệ toàn bộ giao dịch.

