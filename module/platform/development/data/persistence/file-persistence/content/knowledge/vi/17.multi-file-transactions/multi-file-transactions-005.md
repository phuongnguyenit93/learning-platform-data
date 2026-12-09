# Nguyên tắc ghi nhật ký trước khi sửa dữ liệu gốc

Một thao tác nghiệp vụ có thể phải cập nhật nhiều tệp cùng lúc. Ví dụ, ứng dụng ghi một record vào data file, cập nhật index, tăng sequence trong metadata và thay manifest trỏ tới generation mới. Nếu tiến trình dừng giữa các lần ghi, một số tệp có thể chứa phiên bản mới trong khi các tệp còn lại vẫn ở phiên bản cũ. Khi khởi động lại, ứng dụng không thể chỉ nhìn từng tệp riêng lẻ để biết giao dịch đã hoàn tất hay chưa.

**Write-ahead logging (WAL)** giải quyết vấn đề này bằng cách ghi mô tả thay đổi vào nhật ký trước khi sửa dữ liệu gốc. Nhật ký được ghi theo thứ tự và có ranh giới record rõ ràng. Chỉ sau khi phần log cần thiết đã được đồng bộ bền vững, ứng dụng mới được phép ghi các thay đổi tương ứng vào data file. Nếu crash xảy ra, recovery đọc log để xác định giao dịch nào đã commit và áp dụng lại hoặc hoàn tác thay đổi theo protocol.

Quy tắc này thường được gọi là **write-ahead rule**: bản ghi log mô tả một thay đổi phải bền vững trước khi trang dữ liệu hoặc tệp gốc chứa thay đổi đó được ghi ra. WAL giúp khôi phục nhất quán, nhưng bản thân nó không tự tạo ra atomicity. Ứng dụng vẫn phải định nghĩa transaction boundary, commit marker, thứ tự ghi, khóa và quy trình recovery.

## 1. Vì sao phải ghi log trước dữ liệu gốc?

Giả sử một giao dịch chuyển số dư giữa hai tài khoản cần sửa hai tệp:

~~~text
accounts/A.dat: balance = 100
accounts/B.dat: balance = 50

Giao dịch:
  A giảm 20
  B tăng 20

Kết quả mong muốn:
  A = 80
  B = 70
~~~

Nếu ứng dụng ghi A trước rồi crash trước khi ghi B, trạng thái trên đĩa trở thành A=80, B=50. Giao dịch mới chỉ được áp dụng một nửa.

WAL ghi ý định hoặc thông tin cần thiết để phục hồi trước:

~~~text
wal.log:
  BEGIN txn-42
  UPDATE A: old=100, new=80
  UPDATE B: old=50,  new=70
  COMMIT txn-42
~~~

Sau khi log đã được force theo durability policy, ứng dụng mới ghi data file. Nếu crash trong lúc cập nhật A hoặc B, recovery đọc WAL để hoàn thành các thay đổi của giao dịch đã commit.

Không phải lúc nào cũng cần lưu cả old value và new value. Loại thông tin phụ thuộc recovery strategy:

- **Redo log:** lưu dữ liệu mới hoặc thao tác đủ để áp dụng lại.
- **Undo log:** lưu dữ liệu cũ hoặc thông tin đủ để khôi phục trạng thái trước giao dịch.
- **Undo/redo log:** lưu cả thông tin trước và sau để hỗ trợ nhiều kiểu recovery.

Với file store nhỏ, redo log thường dễ triển khai hơn nếu mọi thao tác có thể được replay idempotent và data file được cập nhật theo một protocol xác định.

## 2. Write-ahead rule và thứ tự force

Quy tắc quan trọng nhất:

> Không ghi một thay đổi vào dữ liệu gốc trước khi log chứa thông tin cần thiết để phục hồi thay đổi đó đã được force thành công.

Một trình tự redo WAL cơ bản:

1. Lấy khóa ghi cho transaction hoặc vùng dữ liệu bị ảnh hưởng.
2. Tạo transaction ID và sequence duy nhất.
3. Ghi các log record mô tả thay đổi.
4. Ghi commit record vào WAL.
5. Gọi force trên WAL để yêu cầu log và commit record bền vững.
6. Ghi các data file và index theo nội dung transaction.
7. Force các tệp dữ liệu theo durability policy.
8. Đánh dấu transaction đã checkpoint hoặc có thể reclaim log khi điều kiện cho phép.
9. Nhả khóa và trả kết quả cho caller theo hợp đồng đã chọn.

~~~mermaid
flowchart TD
    A["Bắt đầu transaction"] --> B["Ghi WAL records"]
    B --> C["Ghi COMMIT record"]
    C --> D["Force WAL"]
    D --> E{"Force thành công?"}
    E -->|Không| F["Không sửa data file; transaction chưa được xác nhận"]
    E -->|Có| G["Ghi các data file"]
    G --> H["Force data files"]
    H --> I["Checkpoint / cập nhật metadata"]
    I --> J["Hoàn tất transaction"]
~~~

Nếu hệ thống ghi data file trước khi force WAL, crash có thể làm dữ liệu mới xuất hiện nhưng WAL không có thông tin để phục hồi hoặc xác định tính hợp lệ. Khi đó recovery không biết phải giữ hay hoàn tác dữ liệu.

Write-ahead rule tổng quát yêu cầu log record mô tả một thay đổi phải bền vững trước khi data page chứa thay đổi đó được ghi ra. Trình tự ở trên dùng một biến thể redo-only đơn giản và mạnh hơn: không áp dụng bất kỳ data file nào cho tới khi COMMIT đã được force. Một storage engine dùng chính sách cho phép ghi page của transaction chưa commit (steal) phải force đủ undo information trước khi page được ghi; khi đó recovery cần undo các transaction chưa commit. Không trộn hai protocol nếu chưa định nghĩa rõ thứ tự và thông tin log cần thiết.

### Force khác với flush

- flush thường đẩy dữ liệu khỏi buffer của Java stream xuống lớp bên dưới.
- FileChannel.force yêu cầu provider đồng bộ nội dung và metadata tệp theo khả năng của hệ thống.
- force trên WAL không tự force các data file.
- force trên file không tự bảo đảm directory entry mới tạo hoặc rename đã bền vững trên mọi filesystem.
- Atomic move và force giải quyết các vấn đề khác nhau: atomic visibility và durability.

Mức bảo đảm cuối cùng phụ thuộc hệ điều hành, filesystem, thiết bị, cache phần cứng và provider. Ứng dụng cần mô tả rõ threat model: chịu được process crash, OS crash hay mất điện.

## 3. WAL record cần đủ thông tin để recovery

Một WAL nên có framing rõ ràng để parser phân biệt record hoàn chỉnh với phần đuôi ghi dở. Một record có thể chứa:

| Trường | Ý nghĩa |
|---|---|
| Magic | Nhận diện loại log |
| Format version | Phiên bản định dạng WAL |
| Record length | Kích thước toàn bộ record hoặc payload |
| Transaction ID | Nhóm record thuộc cùng giao dịch |
| Log sequence number (LSN) | Thứ tự duy nhất của record |
| Record type | BEGIN, UPDATE, COMMIT, ABORT, CHECKPOINT |
| Target file ID | Tệp hoặc logical object bị thay đổi |
| Offset/key | Vị trí hoặc khóa dữ liệu |
| Before image | Giá trị trước thay đổi nếu cần undo |
| After image | Giá trị sau thay đổi nếu cần redo |
| Checksum | Phát hiện record bị hỏng |
| Frame footer | Xác nhận record frame đã được ghi đủ |
| COMMIT record (record type riêng) | Đánh dấu giao dịch đã commit theo protocol |

Không phải mọi WAL đều cần mọi trường. Ví dụ redo log có thể chỉ cần after image; log theo page có thể dùng page ID và page image; log theo operation có thể lưu command cùng tham số. Điều quan trọng là recovery có đủ thông tin để xác định giao dịch và tái tạo trạng thái.

### Transaction ID và LSN

Transaction ID nhận diện giao dịch. LSN xác định thứ tự record trong WAL. Hai khái niệm không giống nhau:

- Một transaction có thể tạo nhiều LSN.
- Nhiều transaction có thể xen kẽ record trong WAL nếu hệ thống cho phép concurrency.
- Commit record có LSN riêng và là ranh giới quyết định transaction đã commit.
- Data file hoặc page có thể lưu LSN cuối cùng đã áp dụng để recovery tránh redo lặp.

LSN cần tăng đơn điệu trong phạm vi log hoặc partition. Nếu log được chia segment, metadata segment phải xác định first LSN và last LSN để recovery nối đúng thứ tự.

### Ví dụ WAL text để minh họa

~~~text
BEGIN|txn-42|lsn=100
PUT|txn-42|lsn=101|file=A.dat|key=balance|after=80
PUT|txn-42|lsn=102|file=B.dat|key=balance|after=70
COMMIT|txn-42|lsn=103
~~~

Đây là dạng minh họa logic, không phải định dạng production. Log thực tế cần encoding xác định, escaping hoặc binary framing, giới hạn record length, checksum và quy tắc tương thích schema.

## 4. Commit record là ranh giới của giao dịch

Một transaction chỉ được coi là committed khi recovery có thể xác minh commit record hoàn chỉnh và bền vững theo protocol.

Ví dụ, WAL chứa:

~~~text
BEGIN txn-42
UPDATE A
UPDATE B
COMMIT txn-42
~~~

Nếu crash trước khi commit record được ghi đầy đủ hoặc force hoàn tất, recovery coi transaction chưa commit. Với redo-only protocol, các data file chưa được phép nhận thay đổi của transaction đó. Nếu transaction có thể đã ghi data trước commit theo một protocol khác, cần undo log để phục hồi.

Nếu crash sau khi commit record đã được force nhưng trước khi data file được cập nhật, recovery redo transaction để hoàn thành.

Nếu crash trong lúc ghi data file sau commit, recovery kiểm tra LSN/version của từng file hoặc record rồi redo phần chưa được áp dụng.

### Commit acknowledgement

Thời điểm API trả thành công cho caller cần được định nghĩa rõ:

- Nếu API hứa durability, chỉ trả thành công sau khi commit record đã được force.
- Nếu API chỉ hứa dữ liệu đã được chấp nhận vào buffer, cần nói rõ có thể mất khi crash.
- Nếu data file được ghi bất đồng bộ sau commit WAL, caller có thể nhận thành công trước khi mọi data file được cập nhật, miễn recovery có thể redo từ WAL.
- Không trả thành công trước khi commit record bền vững nếu hợp đồng yêu cầu transaction sống sót qua crash.

WAL cho phép commit nhanh hơn việc force từng data file nếu protocol redo được thiết kế đúng: force log trước, data pages có thể được ghi sau. Nhưng log phải được giữ cho tới khi mọi thay đổi phụ thuộc vào nó đã bền vững hoặc được checkpoint an toàn.

## 5. Redo, undo và lựa chọn recovery strategy

### Redo logging

Redo log lưu thông tin cần để áp dụng lại thay đổi. Recovery chỉ redo transaction có commit record hợp lệ.

Ví dụ:

~~~text
WAL:
  UPDATE A: new=80
  UPDATE B: new=70
  COMMIT txn-42
~~~

Nếu data file vẫn chứa A=100, B=50, recovery ghi A=80 và B=70. Nếu A đã là 80 nhưng B còn 50, recovery chỉ cần hoàn thành B hoặc ghi lại A=80 một cách idempotent.

Redo-only phù hợp khi ứng dụng bảo đảm data file chỉ được cập nhật sau commit log và có thể nhận diện trạng thái đã áp dụng.

### Undo logging

Undo log lưu thông tin trước thay đổi. Khi transaction chưa commit nhưng đã sửa data file, recovery dùng before image để khôi phục trạng thái cũ.

~~~text
WAL:
  UPDATE A: old=100
  UPDATE B: old=50
~~~

Nếu crash trước commit, recovery có thể khôi phục A=100 và B=50. Undo log cần được force trước khi ghi đè dữ liệu gốc để bảo đảm luôn có thông tin hoàn tác.

### Undo/redo logging

Undo/redo log lưu cả before image và after image. Recovery có thể:

- Redo các transaction đã commit nhưng data chưa được ghi đầy đủ.
- Undo các transaction chưa commit nhưng đã ghi một phần dữ liệu.
- Xử lý trường hợp data file chứa một phần thay đổi của nhiều transaction.

Cách này linh hoạt hơn nhưng phức tạp hơn về record format, LSN, transaction state và thứ tự recovery.

### Chọn chiến lược

| Chiến lược | WAL lưu | Điều kiện chính | Độ phức tạp |
|---|---|---|---|
| Redo-only | After image hoặc operation đủ để redo | Data chỉ được ghi sau commit log | Thấp hơn |
| Undo-only | Before image | Phải undo thay đổi chưa commit | Trung bình |
| Undo/redo | Before và after image | Cần quản lý cả hai hướng phục hồi | Cao hơn |

Đối với một file store đơn giản, redo-only với immutable generation hoặc data file copy-on-write có thể giảm nhu cầu undo. Với cập nhật tại chỗ nhiều tệp, undo/redo có thể cần thiết để khôi phục trạng thái nhất quán.

## 6. Ghi WAL bằng FileChannel

Một WAL dạng binary nên dùng record framing, giới hạn độ dài và checksum. Ví dụ sau minh họa cách nối byte vào cuối log và force nội dung:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendAndForce(Path walPath, byte[] encodedRecord)
        throws IOException {

    Path parent = walPath.toAbsolutePath().normalize().getParent();
    if (parent != null) {
        Files.createDirectories(parent);
    }

    try (FileChannel channel = FileChannel.open(
            walPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        // Caller phải giữ exclusive WAL lock trong toàn bộ thao tác append.
        channel.position(channel.size());

        ByteBuffer buffer = ByteBuffer.wrap(encodedRecord);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }

        channel.force(true);
    }
}
~~~

Hàm này chỉ minh họa thao tác append. Trong hệ thống thực tế, WAL channel thường được giữ mở để tránh mở/đóng cho mỗi record, và writer phải serialize việc cấp LSN cùng append. Nếu nhiều thread cùng ghi, một lock trong JVM hoặc một writer thread cần bao quanh cả bước cấp sequence và ghi frame. Nếu nhiều process cùng ghi, cần lock liên tiến trình ổn định.

Không được để hai writer cùng đọc channel.size(), đặt position về EOF rồi ghi mà không khóa. Cả hai có thể chọn cùng offset hoặc trộn byte của hai frame.

### Ghi frame hoàn chỉnh

Nếu record gồm header, payload, checksum và footer, hãy serialize vào buffer hoặc ghi từng phần theo một thứ tự cố định. Hàm write phải xử lý partial write:

~~~java
static void writeFully(FileChannel channel, ByteBuffer buffer)
        throws IOException {
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            Thread.onSpinWait();
        }
    }
}
~~~

Trong production, cần tránh spin vô hạn nếu provider liên tục trả 0; có thể dùng chiến lược retry có giới hạn hoặc API blocking phù hợp. FileChannel trên file thông thường thường tiến triển, nhưng code cần có chính sách xử lý lỗi và interrupt rõ ràng.

Một transaction có nhiều record phải ghi BEGIN, các UPDATE và COMMIT theo format đã quy định. Nếu crash giữa frame, recovery chỉ nhận record hoàn chỉnh. Nếu commit record chưa hoàn chỉnh hoặc chưa force thành công, transaction chưa được xác nhận committed.

## 7. Áp dụng dữ liệu gốc sau khi WAL đã bền vững

Sau khi commit record được force, ứng dụng có thể áp dụng after image vào các data file. Với mỗi target, cần xác định:

- Đường dẫn tệp hoặc logical file ID.
- Offset hoặc key cần cập nhật.
- LSN của thay đổi.
- Nội dung after image.
- Cách ghi an toàn: ghi tại chỗ có recovery, hay tạo file mới rồi atomic replace.

Một cách để redo an toàn là lưu applied LSN trong metadata của từng page hoặc record. Khi replay log có LSN nhỏ hơn hoặc bằng applied LSN, recovery biết thay đổi đã được áp dụng và có thể bỏ qua.

~~~java
static boolean shouldApply(long recordLsn, long appliedLsn) {
    return recordLsn > appliedLsn;
}
~~~

Đây chỉ là quy tắc so sánh. Giá trị applied LSN phải được lưu cùng dữ liệu theo cách nhất quán. Nếu data bytes được ghi nhưng applied LSN chưa được ghi, redo có thể chạy lại; vì vậy thao tác redo phải idempotent hoặc phải cập nhật data và LSN như một đơn vị có thể phục hồi.

### Redo phải idempotent

Một thao tác redo idempotent có thể chạy nhiều lần mà kết quả cuối không thay đổi sau lần đầu. Ví dụ:

- Ghi after image tuyệt đối: đặt balance thành 80.
- Không dùng phép cộng tương đối: cộng thêm -20 mỗi lần replay.

Nếu recovery replay lại thao tác cộng -20 sau khi crash, số dư có thể thành 60. Nếu ghi giá trị tuyệt đối 80, replay lần nữa vẫn giữ 80.

Khi log lưu operation tương đối như increment, cần sequence/applied marker để bảo đảm thao tác chỉ được áp dụng một lần. Không giả định mọi callback hoặc business operation đều idempotent.

### Ghi từng file và đồng bộ

Với cập nhật tại chỗ, có thể dùng FileChannel để ghi after image tại offset. Ví dụ:

~~~java
static void writeAt(FileChannel channel, long offset, byte[] bytes)
        throws IOException {

    ByteBuffer buffer = ByteBuffer.wrap(bytes);
    long position = offset;

    while (buffer.hasRemaining()) {
        int written = channel.write(buffer, position);
        if (written == 0) {
            Thread.onSpinWait();
            continue;
        }
        position = Math.addExact(position, written);
    }

    channel.force(true);
}
~~~

Nếu một transaction cập nhật nhiều tệp, force từng tệp sau khi ghi có thể tốn I/O nhưng giúp đơn giản hóa durability. Có thể gom force theo batch hoặc group commit nếu protocol ghi log và checkpoint được thiết kế đúng. Không được báo hoàn tất durable khi các thay đổi cần thiết chưa đáp ứng durability contract.

## 8. WAL bảo đảm recovery, nhưng chưa chắc reader thấy atomic multi-file update

Giả sử transaction cập nhật A.dat và B.dat. WAL commit đã được force. Ứng dụng ghi A.dat thành công rồi mới ghi B.dat. Nếu một reader khác đọc đúng lúc đó, nó có thể thấy A mới và B cũ.

WAL giúp recovery hoàn thành B sau crash, nhưng không tự ngăn reader đang chạy quan sát trạng thái nửa chừng.

Cần phân biệt:

| Bảo đảm | WAL có tự cung cấp không? | Cơ chế bổ sung |
|---|---|---|
| Có đủ thông tin để redo sau crash | Có, nếu log và protocol đúng | WAL framing, force, recovery |
| Transaction chưa commit không được redo | Có, theo commit marker | Transaction state trong log |
| Reader không thấy cập nhật nhiều file nửa chừng | Không nhất thiết | Lock reader/writer hoặc generation pointer |
| Data file và index luôn khớp khi đọc | Không tự động | Cùng snapshot/version hoặc khóa |
| Dữ liệu sống sót sau mất điện | Phụ thuộc force và filesystem | Durability protocol theo nền tảng |

### Cách 1: khóa reader trong lúc apply

Reader lấy shared/read lock trước khi đọc tất cả file liên quan. Writer lấy exclusive lock trong lúc áp dụng transaction. Khi đó reader không thể đọc xen giữa các lần ghi.

Cách này phù hợp với workload nhỏ hoặc transaction ngắn. Reader và writer phải tuân thủ cùng giao thức. Nếu reader giữ lock quá lâu, writer bị chặn.

### Cách 2: immutable generation và manifest pointer

Một cách thường dễ kiểm soát hơn là tạo một generation mới chứa tất cả file đã cập nhật:

1. Đọc generation hiện tại.
2. Tạo thư mục generation tạm.
3. Copy hoặc tạo các data file mới và index mới.
4. Force và xác thực từng file.
5. Ghi manifest mô tả toàn bộ generation.
6. Force manifest.
7. Atomic move generation tạm sang tên chính thức nếu cần.
8. Thay current manifest bằng atomic move.
9. Reader đọc current manifest một lần rồi dùng đúng generation đó cho mọi file.

Điểm commit visibility là lúc current manifest được thay thế. Reader cũ tiếp tục dùng generation cũ; reader mới chọn generation mới. Các file cũ chỉ được xóa sau retention/lease.

Nếu durability contract bao gồm cả việc tạo hoặc đổi tên directory entry, cần kiểm tra khả năng đồng bộ thư mục trên nền tảng triển khai. Java NIO không cung cấp một cách force thư mục portable cho mọi provider; force các file con và atomic move pointer chưa tự chứng minh rằng mọi tên mới sẽ sống sót sau mất điện trên mọi filesystem.

~~~mermaid
flowchart TD
    A["WAL commit đã bền vững"] --> B["Tạo generation tạm"]
    B --> C["Ghi data A, data B và index"]
    C --> D["Force và xác thực mọi file"]
    D --> E["Ghi manifest generation"]
    E --> F["Atomic replace current pointer"]
    F --> G["Reader mới dùng generation mới"]
    F --> H["Reader cũ tiếp tục dùng generation cũ"]
~~~

Generation pointer giúp reader thấy một bộ file cùng phiên bản. WAL vẫn có thể cần thiết để phục hồi transaction hoặc theo dõi commit, nhưng hai cơ chế có vai trò khác nhau: WAL ghi lại thay đổi và hỗ trợ redo; pointer công bố một snapshot nhiều file.

## 9. Recovery sau crash

Recovery thường có hai giai đoạn logic:

1. **Analysis:** đọc WAL, xác định transaction nào đã commit, transaction nào dang dở, LSN hợp lệ cuối cùng và checkpoint gần nhất.
2. **Redo/Undo:** áp dụng lại các thay đổi đã commit nhưng chưa bền vững vào data file; hoàn tác thay đổi của transaction chưa commit nếu protocol có thể đã ghi chúng vào dữ liệu gốc.

Với redo-only protocol, writer không sửa data trước khi commit WAL. Khi đó transaction chưa commit không có thay đổi data cần undo; recovery chỉ redo các transaction có commit record hợp lệ.

### Trạng thái transaction trong WAL

| Record | Ý nghĩa recovery |
|---|---|
| BEGIN | Transaction đã bắt đầu |
| UPDATE | Có thay đổi cần redo/undo |
| COMMIT | Transaction đã commit nếu record hoàn chỉnh và bền vững |
| ABORT | Transaction đã bị hủy theo protocol |
| CHECKPOINT | Mốc phục hồi đã được xác nhận |
| END | Transaction không còn cần theo dõi trong active set, nếu protocol định nghĩa |

Một transaction có BEGIN và UPDATE nhưng không có COMMIT là transaction chưa commit. Trong redo-only, bỏ qua các UPDATE của transaction đó. Trong undo/redo, cần undo nếu chúng đã được áp dụng vào data file.

### Crash matrix

| Điểm crash | Trạng thái sau restart | Recovery |
|---|---|---|
| Trước khi ghi WAL | Không có transaction record | Không có gì để redo |
| Trong lúc ghi UPDATE | WAL có frame dở | Bỏ phần đuôi incomplete; transaction chưa commit |
| Sau UPDATE, trước COMMIT | Có log record nhưng không có commit | Bỏ qua redo; undo nếu data đã bị sửa theo protocol |
| Trong lúc ghi COMMIT | Commit frame không hoàn chỉnh | Coi transaction chưa commit |
| Sau khi append COMMIT nhưng trước force | Commit record có thể còn hoặc mất sau crash | Recovery xác minh WAL; nếu commit hợp lệ còn tồn tại thì redo, nếu không thì xử lý như chưa commit; caller cần retry cùng transaction ID |
| Sau force COMMIT, trước data write | Transaction committed, data cũ | Redo toàn bộ thay đổi |
| Trong lúc ghi file A hoặc B | Một phần data mới, phần còn lại cũ | Redo các thay đổi chưa áp dụng |
| Sau data write, trước checkpoint | Data có thể đã mới, WAL còn đầy đủ | Redo idempotent hoặc bỏ qua theo applied LSN |
| Trong lúc checkpoint | Checkpoint có thể chưa commit | Dùng checkpoint cũ hoặc scan WAL từ mốc an toàn |

Không quyết định transaction committed chỉ dựa vào việc thấy một chuỗi COMMIT trong buffer đọc. Commit record phải có frame hoàn chỉnh, checksum hợp lệ và đáp ứng durability contract. Nếu crash xảy ra trước khi force hoàn tất, trạng thái commit có thể không được đảm bảo.

## 10. Scan WAL và phân loại phần đuôi

WAL cần framing rõ ràng như magic, version, length, LSN, transaction ID, record type và checksum. Recovery scan từ checkpoint đã xác thực hoặc từ đầu log:

- Frame đầy đủ, checksum hợp lệ: đưa vào transaction analysis.
- EOF giữa header hoặc payload cuối: incomplete tail; dừng tại offset record cuối hợp lệ.
- Header đầy đủ nhưng magic/version/length sai: corruption.
- Frame đủ chiều dài nhưng checksum sai: corruption, không tự động truncate chỉ vì nó nằm cuối file.
- LSN bị lặp hoặc nhảy sai quy tắc: lỗi log ordering hoặc corruption.

Nếu WAL có record COMMIT ở cuối nhưng frame chưa đủ, transaction chưa được coi là committed. Recovery có thể truncate phần đuôi chưa hoàn chỉnh sau khi có exclusive writer lock. Nếu checksum mismatch trên frame đủ chiều dài, giữ bản gốc để điều tra hoặc phục hồi từ backup.

Không tìm magic tiếp theo rồi bỏ qua một record hỏng ở giữa log. Làm vậy có thể khiến recovery bỏ mất một UPDATE nhưng vẫn chấp nhận COMMIT phía sau, dẫn đến trạng thái sai.

## 11. Checkpoint và thu hồi WAL

Nếu không có checkpoint, recovery có thể phải scan WAL từ đầu mỗi lần khởi động. Khi log tăng lâu ngày, thời gian startup và dung lượng đĩa sẽ tăng. Checkpoint ghi nhận rằng một phần trạng thái đã được áp dụng và bền vững, cho phép recovery bắt đầu từ mốc gần hơn.

Một checkpoint an toàn cần xác định:

- LSN đã được áp dụng đầy đủ vào data files.
- Các data file hoặc generation tương ứng đã được force theo durability policy.
- Metadata/manifest mô tả trạng thái checkpoint đã được ghi và force.
- Các transaction đang hoạt động và snapshot còn cần log từ LSN nào.
- WAL segment nào vẫn phải giữ để redo, undo hoặc replication.

### Trình tự checkpoint đơn giản

Với hệ thống có thể tạm dừng writer trong thời gian checkpoint:

1. Ngăn transaction mới bắt đầu hoặc lấy checkpoint lock.
2. Chờ các thao tác đang ghi hoàn tất theo protocol.
3. Ghi các data file còn dirty tới checkpoint LSN.
4. Force tất cả data file liên quan.
5. Ghi checkpoint metadata vào tệp tạm.
6. Force tệp metadata.
7. Atomic move để công bố checkpoint metadata.
8. Chỉ sau khi checkpoint được xác minh mới xem xét reclaim WAL segment cũ.
9. Nhả checkpoint lock.

Nếu checkpoint metadata được công bố trước khi data file bền vững, recovery có thể bỏ qua log cần thiết trong khi dữ liệu gốc chưa thực sự được ghi. Thứ tự này phá vỡ write-ahead guarantee.

### Không xóa WAL chỉ vì data file đã được ghi

WAL segment chỉ có thể được reclaim khi mọi mục đích sử dụng nó đã kết thúc:

- Mọi thay đổi trong segment đã được áp dụng và force.
- Checkpoint xác nhận mốc LSN mới đã bền vững.
- Không transaction đang hoạt động cần record cũ để undo hoặc redo.
- Không snapshot, replica, backup hoặc consumer yêu cầu log từ LSN cũ.
- Segment không còn thuộc một giao dịch đang phục hồi.

Nếu một transaction bắt đầu ở LSN 100 và vẫn chưa kết thúc, một số protocol cần giữ log từ LSN 100 dù checkpoint đã tiến tới 200. Tương tự, replica chưa xác nhận đã nhận log tới LSN 180 có thể cần các segment chứa LSN sau 180.

### Checkpoint generation

Với mô hình immutable generation, checkpoint có thể là manifest trỏ tới một generation hoàn chỉnh:

~~~text
checkpoint:
  generationId = gen-0042
  appliedLsn = 98214
  dataFiles = [...]
  indexFiles = [...]
  checksums = ...
~~~

Khi generation được force và manifest được công bố an toàn, recovery có thể tải generation đó rồi replay WAL từ appliedLsn + 1. Các WAL segment cũ chỉ được xóa khi mọi transaction, snapshot và replication policy cho phép.

## 12. Đồng bộ nhiều writer và cấp LSN

WAL là một chuỗi có thứ tự. Nếu nhiều thread cùng ghi, ứng dụng phải bảo đảm record không bị trộn và LSN không bị cấp trùng.

Một thiết kế đơn giản là một WAL writer thread nhận request qua queue:

~~~text
worker threads
   | transaction records
   v
bounded queue
   |
   v
single WAL writer
   | cấp LSN
   | serialize record
   | append tuần tự
   | force theo batch
   v
wal.log
~~~

Lợi ích:

- Chỉ một nơi quyết định thứ tự append.
- Không có hai thread cùng thay đổi channel position.
- Có thể gom nhiều commit record vào một lần force.
- Dễ đo queue depth và WAL throughput.

Nhược điểm là queue có thể trở thành điểm nghẽn. Cần giới hạn queue để backpressure được truyền về caller, thay vì tăng bộ nhớ vô hạn.

Nếu dùng lock thay writer thread, phải khóa cả chuỗi cấp LSN, serialize, append và cập nhật trạng thái transaction. Chỉ khóa riêng lệnh write có thể để LSN và thứ tự record lệch nhau.

### Group commit

Group commit gom nhiều transaction đã ghi record vào WAL, sau đó force một lần. Mọi transaction trong nhóm chỉ được acknowledge durable sau khi force thành công.

~~~text
append txn-1 records
append txn-2 records
append txn-3 records
          |
          v
       force WAL
          |
          v
ack txn-1, txn-2, txn-3
~~~

Group commit giảm số lần force và có thể tăng throughput. Chỉ các transaction có COMMIT record hoàn chỉnh nằm trong batch đã force mới được acknowledge durable. Tuy nhiên:

- Không acknowledge transaction nào trong nhóm trước khi force hoàn tất.
- Nếu force thất bại, mọi transaction trong batch có kết quả durability chưa xác định; recovery phải đọc WAL để phân loại.
- Không được trộn transaction chưa commit vào trạng thái committed chỉ vì UPDATE records đã được append.
- Cần giới hạn thời gian gom nhóm để không làm tăng latency quá mức.
- Cần giữ thứ tự LSN và transaction state khi hoàn tất batch.

### Lock liên tiến trình

Nếu nhiều process cùng ghi một WAL, khóa trong JVM là chưa đủ. Có thể dùng FileLock trên một lock file ổn định:

- Tất cả writer mở cùng một lock path.
- Không xóa hoặc thay thế lock file khi process có thể đang giữ khóa.
- Giữ lock trong toàn bộ thao tác cần serialize.
- Xử lý giới hạn advisory lock và khác biệt filesystem mạng.
- Không giả định FileLock bảo vệ khỏi process không tuân thủ giao thức.

Với một file store, thường đơn giản hơn nếu chỉ có một process chịu trách nhiệm WAL và các process khác giao tiếp qua API của nó.

## 13. Giao dịch nhiều tệp theo một protocol hoàn chỉnh

Một transaction cập nhật nhiều file có thể được triển khai theo các bước sau:

~~~text
PREPARE
  tạo txnId
  lấy khóa transaction và WAL
  xác định LSN
  serialize mọi thay đổi

LOG
  append BEGIN
  append UPDATE cho file A
  append UPDATE cho file B
  append COMMIT
  force WAL

APPLY
  áp dụng after image cho A
  force A
  áp dụng after image cho B
  force B

COMPLETE
  cập nhật applied LSN/checkpoint metadata
  nhả khóa
  trả kết quả cho caller
~~~

Nếu dùng immutable generation, bước APPLY tạo generation mới chứa cả A và B, sau đó công bố manifest pointer. Nếu dùng in-place update, reader cần lock hoặc versioning để không quan sát bộ file ở trạng thái nửa chừng.

### Pseudocode cho transaction manager

~~~text
commit(transaction):
    acquire required locks
    txnId = create unique transaction id
    changes = validate and serialize all file changes

    append BEGIN(txnId)
    for each change:
        append UPDATE(txnId, lsn, target, afterImage)
    append COMMIT(txnId)

    force WAL
    // Chỉ từ đây transaction mới được acknowledge durable.

    try:
        for each change:
            apply idempotently using LSN
        force every modified data file
        mark transaction applied
    catch error:
        mark store as recovery-required
        stop new writes or route them through recovery
        do not discard WAL

    release locks
~~~

Pseudocode giả định WAL append và transaction state được serialize theo protocol. Nếu transaction manager cho phép nhiều transaction xen kẽ, recovery cần theo dõi active transaction table và phân loại commit theo từng transaction ID.

### Không bỏ WAL sau khi apply một file

Ví dụ transaction cập nhật A, B và index. Sau khi A đã force, B chưa ghi xong, index chưa cập nhật. WAL vẫn phải được giữ. Chỉ khi toàn bộ thay đổi được xác nhận bền vững hoặc checkpoint đã ghi một generation nhất quán mới có thể reclaim log liên quan.

## 14. Xử lý lỗi và kết quả commit không chắc chắn

Một lỗi I/O có thể xảy ra sau khi commit record đã được append nhưng trước khi ứng dụng nhận được kết quả force. Khi đó caller không biết chắc transaction đã commit bền vững hay chưa.

Đừng giả định rằng IOException đồng nghĩa transaction chắc chắn chưa commit. Dữ liệu có thể đã tới storage nhưng API không trả được xác nhận; hoặc chỉ một phần dữ liệu được ghi.

Cách xử lý an toàn:

1. Gắn transaction ID ổn định với request nghiệp vụ.
2. Nếu WAL force trả lỗi, đánh dấu store cần recovery và ngừng nhận write mới nếu không thể chứng minh trạng thái.
3. Sau restart, scan WAL và xác định transaction ID có commit record hợp lệ hay không.
4. Nếu đã commit, trả lại kết quả đã commit khi caller retry cùng transaction ID.
5. Nếu chưa commit, cho phép retry theo idempotency policy.
6. Không tạo một transaction mới có thể áp dụng cùng tác động lần thứ hai mà không kiểm tra transaction ID cũ.

### Idempotency key

Một request có thể mang request ID hoặc transaction ID do ứng dụng cấp. WAL lưu ID đó cùng commit record. Khi caller retry sau timeout, transaction manager tra cứu ID:

| Trạng thái tìm thấy | Hành động |
|---|---|
| Đã commit và đã apply | Trả lại kết quả đã lưu |
| Đã commit nhưng chưa apply | Chạy redo rồi trả kết quả |
| Có BEGIN/UPDATE nhưng không có COMMIT | Theo protocol đánh dấu chưa commit hoặc undo |
| Không tìm thấy | Có thể bắt đầu transaction mới |
| ID trùng nhưng payload khác | Báo conflict, không tái sử dụng ID |

Idempotency không thay thế WAL. Nó giúp request retry không nhân đôi tác động khi caller không biết kết quả lần gọi trước.

## 15. Kiểm thử crash recovery

Kiểm thử WAL phải mô phỏng crash tại từng ranh giới quan trọng. Một test chỉ xác nhận WAL file tồn tại không chứng minh transaction nhiều tệp có thể phục hồi.

Các điểm nên inject failure:

- Trước BEGIN.
- Giữa header và payload của UPDATE.
- Sau UPDATE cuối nhưng trước COMMIT.
- Giữa COMMIT record.
- Sau append COMMIT nhưng trước force.
- Sau force WAL nhưng trước khi ghi data file đầu tiên.
- Sau khi ghi A nhưng trước khi ghi B.
- Sau force A nhưng trước force B.
- Sau khi mọi data file đã force nhưng trước checkpoint.
- Trong lúc ghi checkpoint metadata.
- Sau checkpoint commit nhưng trước khi xóa WAL cũ.

Kết quả cần xác minh:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Không có commit hợp lệ | Transaction không xuất hiện trong trạng thái cuối |
| Commit đã force, data chưa ghi | Recovery redo toàn bộ thay đổi |
| Commit đã force, chỉ A đã ghi | Recovery hoàn thành B và index |
| Data đã ghi, checkpoint chưa commit | WAL vẫn đủ để xác minh/replay |
| Checkpoint chưa hoàn chỉnh | Dùng checkpoint trước đó |
| WAL có incomplete tail | Dừng ở record hợp lệ cuối; truncate sau khi khóa |
| WAL frame đủ chiều dài nhưng checksum sai | Báo corruption, giữ log để điều tra |
| Caller retry cùng transaction ID | Không áp dụng thay đổi hai lần |
| Reader chạy đồng thời với apply | Lock hoặc generation pointer ngăn đọc trạng thái nửa chừng |

### Test logic idempotent redo

Một test đơn giản có thể áp dụng cùng after image hai lần và xác minh kết quả không đổi:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.HashMap;
import java.util.Map;

import org.junit.jupiter.api.Test;

class RedoIdempotencyTest {
    @Test
    void applyingSameAfterImageTwiceKeepsSameValue() {
        Map<String, Long> balances = new HashMap<>();
        balances.put("A", 100L);

        applyAfterImage(balances, "A", 80L);
        applyAfterImage(balances, "A", 80L);

        assertEquals(80L, balances.get("A"));
    }

    private static void applyAfterImage(
            Map<String, Long> state,
            String key,
            long value) {
        state.put(key, value);
    }
}
~~~

Test này chỉ kiểm tra semantics của after image trong bộ nhớ. Cần integration test dùng temporary directory và FileChannel để xác minh force, truncate, atomic replacement, LSN và recovery thực tế.

### Test multi-file atomic visibility

Nếu yêu cầu reader không được thấy A mới cùng B cũ, tạo hai generation:

- Generation cũ chứa A0 và B0.
- Generation mới chứa A1 và B1.
- Current pointer ban đầu trỏ generation cũ.
- Trong lúc tạo generation mới, reader vẫn chọn generation cũ.
- Chỉ sau khi tất cả file và manifest được force, current pointer mới chuyển sang generation mới.
- Reader mới phải đọc cả A1 và B1 từ cùng generation.

Không kiểm thử atomicity bằng cách chỉ đọc từng file riêng lẻ mà không cố định generation. Test phải mô phỏng reader lấy pointer một lần và dùng pointer đó xuyên suốt snapshot.

## 16. Những lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Ghi data file trước khi WAL bền vững | Crash có thể để lại dữ liệu không có log phục hồi | Force WAL trước data write |
| Coi UPDATE record là transaction đã commit | Recovery có thể redo transaction chưa hoàn tất | Chỉ commit khi COMMIT frame hợp lệ và durable |
| Ghi COMMIT nhưng không force WAL | Caller được báo thành công dù commit có thể mất khi crash | Force trước khi acknowledge durable |
| Xóa WAL sau khi apply một trong nhiều file | Các file còn lại không thể redo sau crash | Giữ log tới khi mọi file/checkpoint an toàn |
| Redo bằng phép cộng tương đối không có applied marker | Replay lặp có thể nhân đôi tác động | Dùng after image hoặc LSN/idempotency |
| Dùng timestamp thay LSN | Đồng hồ lệch có thể đảo thứ tự phiên bản | Dùng sequence tăng đơn điệu |
| Hai writer tự ghi cùng WAL | Frame có thể trộn hoặc LSN trùng | Single writer hoặc khóa toàn bộ append protocol |
| Recovery vừa scan vừa cho writer append | Offset và file size thay đổi trong lúc scan | Lấy exclusive recovery lock |
| Truncate mọi lỗi cuối file | Có thể xóa record đã ghi đầy đủ nhưng bị corruption | Chỉ truncate incomplete tail; checksum mismatch là corruption |
| Công bố checkpoint trước data files | Recovery có thể bỏ qua log cần thiết | Force data trước, rồi force và công bố checkpoint |
| Dùng WAL để giả định reader luôn thấy atomic multi-file state | Reader có thể đọc một file mới và một file cũ | Dùng read/write lock hoặc generation pointer |
| Xóa segment theo tuổi file | Có thể xóa log còn cần cho transaction hoặc replica | Reclaim theo checkpoint LSN và retention watermark |

Một protocol WAL đúng cần thống nhất cả writer, reader, recovery và cleanup. Chỉ thêm một file wal.log mà không định nghĩa commit, force, LSN và checkpoint chưa đủ để tạo giao dịch bền vững.

## 17. Chính sách vận hành và quan sát WAL

WAL là dữ liệu quan trọng cho recovery, vì vậy cần theo dõi trạng thái và giới hạn tài nguyên:

| Chỉ số | Ý nghĩa |
|---|---|
| WAL bytes/segments | Dung lượng log đang giữ |
| Last assigned LSN | LSN cuối đã cấp |
| Last forced LSN | LSN cuối đã được force thành công |
| Last applied LSN | LSN cuối đã được áp dụng vào data files |
| Checkpoint LSN | Mốc recovery đã công bố |
| Oldest active transaction LSN | Mốc log cũ nhất còn transaction cần |
| Oldest reader/replica watermark | Mốc log hoặc version cần giữ |
| Recovery duration | Thời gian scan và redo/undo |
| Redo count / undo count | Khối lượng công việc phục hồi |
| Force latency và failures | Độ trễ và lỗi durability |
| Incomplete tail bytes | Phần đuôi WAL bị cắt cụt đã phát hiện |
| Corruption count | Số lần phát hiện lỗi cấu trúc/checksum |

Không ghi payload nhạy cảm vào log ứng dụng. Có thể ghi transaction ID, LSN, target file ID, record type, offset, thời gian và mã lỗi để điều tra.

Đặt giới hạn dung lượng WAL và chính sách backpressure. Nếu WAL không thể reclaim vì checkpoint bị kẹt, replica chưa theo kịp hoặc transaction treo, hệ thống cần cảnh báo và có thể từ chối write mới trước khi hết đĩa. Không tự xóa segment cũ để giải phóng dung lượng nếu chưa xác minh retention.

### Bảo vệ WAL

- Đặt quyền truy cập WAL phù hợp; WAL có thể chứa dữ liệu nhạy cảm hoặc before/after image.
- Nếu cần chống sửa đổi có chủ đích, dùng MAC/chữ ký và quản lý khóa riêng; checksum chỉ phát hiện lỗi ngẫu nhiên.
- Backup WAL cùng checkpoint và data generation theo một snapshot nhất quán.
- Kiểm tra restore định kỳ; backup chưa từng restore thử chưa chứng minh khả năng khôi phục.
- Nếu WAL được mã hóa, recovery phải có quyền truy cập khóa tương ứng.
- Giữ định dạng WAL có version và kế hoạch migration để phiên bản ứng dụng mới đọc được log cũ trong thời gian cần thiết.

## 18. Nguyên tắc cần nhớ

- WAL ghi mô tả thay đổi trước khi sửa data file; đây là write-ahead rule.
- Commit record phải hoàn chỉnh và được force trước khi API xác nhận durability.
- LSN xác định thứ tự log; transaction ID nhóm các record thuộc cùng giao dịch.
- Redo log lưu after image hoặc operation đủ để áp dụng lại; undo log lưu before image.
- Redo nên idempotent hoặc có applied LSN để không nhân đôi tác động.
- WAL force không tự force data file; từng lớp dữ liệu cần durability policy rõ ràng.
- WAL hỗ trợ crash recovery nhưng không tự bảo đảm reader thấy atomic multi-file update.
- Dùng lock reader/writer hoặc immutable generation pointer để bảo vệ snapshot nhiều tệp.
- Chỉ truncate incomplete tail; frame đầy đủ nhưng sai checksum là corruption.
- Checkpoint chỉ được công bố sau khi dữ liệu tương ứng đã bền vững.
- Không reclaim WAL còn cần cho active transaction, snapshot, replica hoặc recovery.
- Serialize WAL append và cấp LSN bằng single writer hoặc khóa phù hợp.
- Group commit chỉ acknowledge các transaction sau khi force batch thành công.
- Dùng transaction ID ổn định để xử lý kết quả commit không chắc chắn và request retry.
- Kiểm thử crash ở từng ranh giới ghi, force, apply và checkpoint.

## Bài tập tự kiểm tra

1. Vì sao phải ghi WAL trước khi sửa data file?
2. Write-ahead rule yêu cầu điều gì về thứ tự force?
3. flush và FileChannel.force khác nhau như thế nào?
4. Transaction ID và LSN khác nhau ở điểm nào?
5. Vì sao UPDATE record chưa đủ để kết luận transaction đã commit?
6. Redo-only, undo-only và undo/redo log khác nhau ở loại image cần lưu?
7. Vì sao redo bằng after image thường dễ replay an toàn hơn phép cộng tương đối?
8. Nếu commit record đã force nhưng data file chưa ghi, recovery phải làm gì?
9. Vì sao WAL không tự ngăn reader thấy A mới cùng B cũ?
10. Immutable generation và current pointer giúp atomic visibility như thế nào?
11. Khi nào recovery được phép truncate phần đuôi WAL?
12. Vì sao checksum mismatch trên frame đủ chiều dài không nên bị tự động truncate?
13. Checkpoint cần force những dữ liệu nào trước khi công bố?
14. Những điều kiện nào phải đạt trước khi reclaim WAL segment?
15. Group commit cải thiện throughput ra sao và khi nào mới được acknowledge?
16. Nếu force WAL trả lỗi sau khi commit đã được append, caller nên retry như thế nào?
17. Vì sao transaction ID cần được giữ để xử lý request retry?
18. Những điểm crash nào cần được mô phỏng trong integration test?

WAL biến một chuỗi ghi nhiều tệp thành một quy trình có thể phân tích và phục hồi. Để đạt được điều đó, ứng dụng phải ghi log trước dữ liệu, xác định commit bằng record bền vững, giữ log đủ lâu và dùng một cơ chế riêng để reader quan sát các tệp như cùng một phiên bản.
