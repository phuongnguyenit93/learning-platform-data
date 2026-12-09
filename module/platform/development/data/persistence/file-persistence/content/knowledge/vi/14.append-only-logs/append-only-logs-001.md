# Mô hình lưu bằng cách nối thêm bản ghi thay đổi

Append-only log là mô hình lưu trữ trong đó ứng dụng ghi các thay đổi thành những bản ghi mới ở cuối nhật ký. Bản ghi đã được commit không bị sửa tại chỗ; nếu cần điều chỉnh dữ liệu cũ, ứng dụng ghi thêm một bản ghi mới mô tả thay đổi hoặc bù trừ. Trạng thái hiện tại được tạo bằng cách đọc lại (replay) các bản ghi theo thứ tự.

Mô hình này phù hợp với lưu trữ dữ liệu bền vững bằng tệp vì thao tác ghi chủ yếu là nối thêm, lịch sử thay đổi được giữ lại và có thể phục hồi trạng thái bằng cách phát lại log. Tuy nhiên, append-only không tự bảo đảm một lần ghi là nguyên tử, không tự xử lý nhiều writer và không tự làm byte bền vững sau mất điện. Ứng dụng vẫn cần định dạng record, sequence, checksum, khóa, force, recovery và chính sách snapshot/retention.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, append-only log có thể dùng cho nhật ký sự kiện, lịch sử thay đổi, hàng đợi bền vững hoặc kho trạng thái nhỏ. Bài học này trình bày cách thiết kế một log có thể đọc lại, phát hiện phần ghi dở và duy trì nhất quán qua nhiều lần chạy.

## 1. Ý tưởng của append-only log

Thay vì ghi đè trạng thái hiện tại, mỗi thay đổi được thêm thành một record:

~~~text
Ban đầu:
  account-42 có số dư 100

Các record:
  1. AccountOpened(account-42, 100)
  2. MoneyDeposited(account-42, 30)
  3. MoneyWithdrawn(account-42, 20)

Trạng thái sau replay:
  account-42 có số dư 110
~~~

Log lưu lại các sự kiện đã xảy ra. Trạng thái hiện tại là kết quả áp dụng tuần tự các sự kiện đó. Nếu ứng dụng cần sửa một giao dịch cũ, nó ghi một record điều chỉnh hoặc record bù trừ thay vì sửa byte của record cũ.

Các đặc điểm chính:

- **Chỉ nối thêm:** record mới được ghi ở cuối log hoặc vào segment mới.
- **Lịch sử có thứ tự:** mỗi record có sequence hoặc vị trí xác định.
- **Replay được:** reader có thể dựng lại trạng thái bằng cách áp dụng record theo thứ tự.
- **Có thể kiểm tra:** framing, sequence và checksum giúp phát hiện bản ghi lỗi hoặc thiếu.
- **Có thể phân đoạn:** log dài được chia thành các segment để giới hạn kích thước và thuận tiện archive.

Append-only là một cách tổ chức dữ liệu. Nó không đồng nghĩa với event sourcing đầy đủ: event sourcing còn yêu cầu mô hình sự kiện nghiệp vụ, quy tắc versioning, xử lý sự kiện và quản lý read model. Một tệp log append-only đơn giản có thể chỉ là nhật ký thay đổi kỹ thuật.

## 2. So sánh ghi đè trạng thái và nối thêm thay đổi

| Tiêu chí | Ghi đè trạng thái | Append-only log |
|---|---|---|
| Cách ghi | Thay nội dung hiện tại | Thêm record ở cuối |
| Lịch sử | Thường chỉ còn trạng thái mới | Giữ lại các thay đổi đã ghi |
| Khôi phục | Cần backup hoặc bản sao trước | Có thể replay log đã commit |
| Ghi một thay đổi nhỏ | Có thể phải ghi lại cả tệp | Thường chỉ ghi record mới |
| Đọc trạng thái hiện tại | Đọc trực tiếp snapshot | Replay hoặc dùng snapshot/index |
| Dung lượng | Có thể giữ kích thước ổn định | Tăng dần theo số record |
| Sửa dữ liệu cũ | Cập nhật tại chỗ | Ghi record điều chỉnh/bù trừ |
| Bảo trì | Thay thế snapshot | Cần segment, snapshot và retention |

Append-only thường làm đơn giản đường ghi và giữ lịch sử, nhưng làm tăng chi phí đọc lại nếu không có snapshot. Hệ thống thực tế thường kết hợp log với snapshot hoặc index có thể tái tạo.

## 3. Record phải có framing rõ ràng

Không thể chỉ nối payload tùy ý vào nhau rồi mong reader biết ranh giới. Một log nhị phân cần quy tắc đóng khung record. Các lựa chọn thường gặp:

- Delimiter: mỗi record kết thúc bằng ký tự hoặc chuỗi đặc biệt; payload phải escape delimiter.
- Length prefix: header chứa số byte của record theo sau.
- Fixed-size: mọi record có cùng số byte.

Với log chứa payload nhị phân hoặc dữ liệu biến độ dài, length prefix thường dễ áp dụng. Ví dụ:

~~~text
+-------------+-------------+--------------+----------+----------+
| length      | sequence    | timestamp    | type     | payload  |
| 4 bytes     | 8 bytes     | 8 bytes      | 2 bytes  | N bytes  |
+-------------+-------------+--------------+----------+----------+
| CRC32C: 4 bytes ở cuối record                              |
+------------------------------------------------------------+
~~~

Định dạng cần quy định:

1. Byte order của các trường nhiều byte, ví dụ big-endian.
2. Length tính bằng byte và có bao gồm chính trường length hay không.
3. Giới hạn tối đa cho một record.
4. Phiên bản định dạng và loại record.
5. Phạm vi byte được checksum bảo vệ.
6. Quy tắc xử lý EOF khi header hoặc payload chưa đủ.

Ví dụ trong bài dùng length là số byte theo sau trường length, bao gồm sequence, timestamp, type, payload và checksum. CRC32C được tính trên length prefix cùng phần nội dung trước trường checksum.

## 4. Sequence number và thứ tự record

Mỗi record nên có sequence number tăng đơn điệu trong phạm vi log hoặc segment. Sequence hỗ trợ:

- Phát hiện record bị thiếu hoặc lặp.
- Xác định thứ tự áp dụng thay đổi.
- Đối chiếu snapshot với vị trí log.
- Nhận biết record đã được commit đến đâu.
- Phát hiện một writer dùng sequence cũ.

Sequence phải được cấp trong cùng vùng khóa với thao tác append. Nếu hai writer cùng đọc sequence cuối là 100 rồi đều tạo sequence 101, log có thể chứa sequence trùng. Một single-writer hoặc lock liên tiến trình có thể bảo vệ chuỗi đọc sequence → cấp số → append → commit.

Không dùng timestamp làm thứ tự duy nhất. Đồng hồ hệ thống có thể điều chỉnh, hai record có thể có cùng timestamp và các máy khác nhau có độ lệch giờ. Timestamp hữu ích cho truy vấn và quan sát; sequence hoặc offset là căn cứ thứ tự ổn định hơn trong một log.

## 5. Checksum và kiểm tra toàn vẹn

Một record có length hợp lệ vẫn có thể chứa byte bị hỏng. Checksum giúp phát hiện thay đổi ngoài dự kiến:

- CRC32C phù hợp để phát hiện lỗi ngẫu nhiên trong dữ liệu.
- Hash mật mã như SHA-256 có thể hỗ trợ nhận diện nội dung và liên kết record.
- MAC hoặc chữ ký số cần thiết nếu phải xác thực nguồn gốc và chống sửa đổi có chủ ý.

CRC32C không phải cơ chế bảo mật. Kẻ có chủ ý sửa payload có thể tính lại CRC. Nếu log là ranh giới bảo mật hoặc phải phát hiện giả mạo, cần thiết kế khóa và MAC/chữ ký riêng.

Checksum nên bao phủ các trường quan trọng như length, sequence, timestamp, type và payload. Nếu chỉ checksum payload, lỗi ở sequence hoặc length có thể không được phát hiện đúng cách.

## 6. Ví dụ mã hóa một record

Ví dụ sau dùng Java 9 trở lên vì có CRC32C. Record gồm length 4 byte, sequence 8 byte, timestamp 8 byte, type 2 byte, payload và CRC32C 4 byte. Length tính số byte sau trường length.

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class LogRecordCodec {
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;
    static final int FIXED_BODY_BYTES =
            Long.BYTES + Long.BYTES + Short.BYTES + Integer.BYTES;

    static ByteBuffer encode(
            long sequence,
            long timestampMillis,
            short type,
            byte[] payload) {

        if (sequence <= 0) {
            throw new IllegalArgumentException("sequence phải dương");
        }
        if (payload == null || payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("payload không hợp lệ");
        }

        int bodyLength = Math.addExact(FIXED_BODY_BYTES, payload.length);
        int frameLength = Math.addExact(Integer.BYTES, bodyLength);
        ByteBuffer frame = ByteBuffer.allocate(frameLength)
                .order(ByteOrder.BIG_ENDIAN);

        frame.putInt(bodyLength);
        frame.putLong(sequence);
        frame.putLong(timestampMillis);
        frame.putShort(type);
        frame.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(frame.array(), 0, frame.position());
        frame.putInt((int) crc.getValue());
        frame.flip();
        return frame;
    }
}
~~~

Việc dùng Math.addExact giúp phát hiện tràn số khi tính kích thước. MAX_PAYLOAD_BYTES giới hạn cấp phát từ dữ liệu không tin cậy. Trong một định dạng production, nên có header segment với magic number và format version, đồng thời quy định type hợp lệ và cách giải mã payload.

## 7. Append bằng FileChannel

FileChannel.write không bảo đảm một lần gọi sẽ ghi hết ByteBuffer. Writer phải lặp đến khi buffer cạn. Một lần ghi cũng có thể dừng vì lỗi I/O; khi đó log có thể có phần record cuối chưa hoàn chỉnh và recovery phải nhận biết được.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void appendFrame(Path logPath, ByteBuffer frame, boolean forceEachRecord)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            logPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.APPEND)) {

        while (frame.hasRemaining()) {
            int written = channel.write(frame);
            if (written == 0) {
                throw new IOException("Append không tiến triển");
            }
        }

        if (forceEachRecord) {
            channel.force(true);
        }
    }
}
~~~

Đoạn code phù hợp để minh họa một writer đơn lẻ. Trong ứng dụng thật, thường giữ channel mở trong vòng đời writer để tránh mở/đóng cho từng record. Nếu nhiều thread hoặc process có thể append cùng lúc, cần một giao thức khóa bao trùm toàn bộ vòng lặp ghi frame; không để các byte của hai frame xen kẽ.

StandardOpenOption.APPEND yêu cầu thao tác ghi đặt vị trí ở cuối tệp. Tuy nhiên, không nên dựa vào nó như một giao thức đa writer portable cho cả frame nhiều byte: đặc tính nguyên tử giữa việc định vị cuối tệp và ghi phụ thuộc hệ thống. Single-writer là cách đơn giản để bảo đảm thứ tự. Nếu có nhiều process, dùng lock file ổn định và FileLock theo đúng giao thức.

## 8. Một writer duy nhất và phối hợp nhiều writer

Mô hình single-writer đưa mọi yêu cầu ghi qua một hàng đợi:

~~~mermaid
flowchart TD
    A[Thread nghiệp vụ A] --> Q[Queue yêu cầu ghi]
    B[Thread nghiệp vụ B] --> Q
    C[Thread nghiệp vụ C] --> Q
    Q --> W[Single writer]
    W --> S[Cấp sequence]
    S --> E[Mã hóa frame]
    E --> F[Append và force]
    F --> CMT[Xác nhận commit]
~~~

Lợi ích:

- Không có hai thread cùng sửa position hoặc append frame vào một channel.
- Sequence được cấp theo một thứ tự duy nhất.
- Có thể gom nhiều record thành một nhóm rồi force một lần.
- Dễ đo queue depth và thời gian commit.

Queue phải có giới hạn và chính sách backpressure. Nếu queue đầy, ứng dụng cần chờ, từ chối hoặc giảm tốc độ nhận lệnh; không nên tăng bộ nhớ vô hạn.

Nếu nhiều tiến trình cùng ghi, single-writer trong từng JVM vẫn chưa đủ. Các tiến trình cần dùng cùng lock file và khóa liên tiến trình, hoặc kiến trúc chỉ định một process sở hữu log. Khóa phải bảo vệ việc xác định offset cuối, sequence, toàn bộ frame và trạng thái commit.

## 9. Khóa tệp và append-only log

Với nhiều process, nên dùng lock file riêng và ổn định:

~~~text
store/
  events.log
  events.lock
~~~

Các writer mở và khóa events.lock, sau đó append vào events.log. Không nên khóa trực tiếp events.log nếu log có thể được rotate hoặc thay thế bằng segment mới; handle khóa có thể gắn với đối tượng tệp cũ trong khi tên đường dẫn đã trỏ đến đối tượng khác.

FileLock chỉ phối hợp những writer cùng tuân thủ giao thức và có semantics phụ thuộc filesystem. Trong cùng JVM, dùng ReentrantLock dùng chung trước khi lấy FileLock để tránh OverlappingFileLockException. Không xóa lock file sau khi release.

## 10. Khi nào một record được xem là đã commit?

Ghi byte thành công qua FileChannel không đồng nghĩa record đã bền vững. Có thể phân biệt các mốc:

1. **Encoded:** record đã được mã hóa trong bộ nhớ.
2. **Written:** các byte đã được chuyển qua channel.
3. **Forced:** FileChannel.force đã được gọi theo durability policy.
4. **Committed:** ứng dụng xác nhận record thuộc phần log hợp lệ.
5. **Acknowledged:** caller được thông báo thao tác đã hoàn tất theo hợp đồng.

Nếu cần xác nhận từng record sau khi dữ liệu được yêu cầu đồng bộ, writer có thể gọi force sau mỗi frame. Cách này tăng độ trễ và giảm throughput. Một lựa chọn khác là group commit: append nhiều record, gọi force một lần, sau đó xác nhận toàn bộ nhóm.

Không được xác nhận caller ngay khi record mới vào queue nếu hợp đồng nói rằng dữ liệu đã bền vững. API bất đồng bộ nên trả Future/CompletionStage để caller biết khi nào commit hoàn tất và có thể nhận lỗi.

FileChannel.force(false) yêu cầu đồng bộ nội dung tệp và metadata cần thiết để đọc lại nội dung. force(true) yêu cầu cả metadata của tệp. Việc chọn phụ thuộc filesystem và durability contract. Force trên tệp không tự đồng bộ entry của thư mục; directory durability cần cơ chế riêng theo nền tảng.

## 11. Group commit

Group commit gom nhiều record vào một batch:

~~~text
Append sequence 101
Append sequence 102
Append sequence 103
force(log)
Xác nhận 101, 102, 103
~~~

Lợi ích là giảm số lần đồng bộ storage. Đổi lại, các request trong batch phải chờ đến khi batch được force. Nếu process crash trước force, nhóm đó có thể chưa bền vững dù write đã trả về.

Một group commit cần theo dõi:

- Sequence đầu và cuối của batch.
- Offset bắt đầu và offset kết thúc.
- Những caller nào đang chờ xác nhận.
- Kết quả force và cách xử lý nếu force thất bại.
- Cách recovery xác định record nào hợp lệ sau restart.

Không xác nhận một phần batch nếu force chung thất bại trừ khi có cơ chế riêng chứng minh phần đó đã commit. Khi lỗi không rõ trạng thái, cần đọc lại log và xác minh sequence/checksum trước khi retry.

## 12. Replay log để dựng trạng thái

Reader bắt đầu từ đầu log hoặc từ snapshot gần nhất, đọc từng frame, xác minh rồi áp dụng record:

~~~java
for (LogRecord record : recordsInSequence) {
    validateSequence(record);
    validatePayload(record);
    state = apply(state, record);
}
~~~

Hàm apply nên xác định và có thể kiểm thử độc lập. Với cùng snapshot và cùng chuỗi record, kết quả replay phải nhất quán. Nếu xử lý record phụ thuộc thời gian hiện tại, dữ liệu bên ngoài hoặc random mà không lưu kết quả vào record, replay có thể tạo ra trạng thái khác.

Reader cần xử lý version schema. Khi payload thay đổi theo thời gian, record cũ vẫn có thể phải đọc được. Có thể lưu format version hoặc event version trong record và dùng bộ chuyển đổi tương ứng. Không thay đổi ý nghĩa của một type cũ mà không có kế hoạch tương thích.

## 13. Recovery khi record cuối bị ghi dở

Một crash có thể xảy ra giữa lúc append frame. Ví dụ log kết thúc như sau:

~~~text
[record 101 hợp lệ][record 102 hợp lệ][length][payload chưa đủ...]
~~~

Recovery phải chạy khi writer đã dừng hoặc dưới exclusive lock bảo vệ cùng log. Nếu writer vẫn append trong lúc quét, kích thước tệp và offset cuối có thể thay đổi giữa các lần đọc; reader có thể kết luận sai rằng frame đang được ghi là frame bị cắt cụt.

Recovery quét tuần tự từ offset đã biết:

1. Đọc đủ length prefix.
2. Kiểm tra length nằm trong giới hạn cho phép.
3. Đọc đủ phần còn lại của frame.
4. Tính lại checksum và so sánh.
5. Kiểm tra sequence theo quy tắc của log.
6. Ghi nhận offset ngay sau record hợp lệ cuối cùng.

Nếu EOF xảy ra giữa length hoặc payload ở cuối tệp, record cuối chưa hoàn chỉnh. Ứng dụng có thể truncate phần đuôi về validEndOffset nếu định dạng append-only bảo đảm các record trước đó độc lập và hợp lệ.

Nếu checksum sai hoặc sequence bất thường ở giữa log, không nên tự động truncate tất cả phần sau rồi tiếp tục như không có vấn đề. Đây có thể là corruption ở giữa, lỗi thiết bị hoặc lỗi writer. Hãy cách ly log, báo lỗi và dùng backup/recovery policy.

## 14. Ví dụ quét và phát hiện phần đuôi không hoàn chỉnh

Ví dụ sau minh họa cách đọc frame có length prefix với giới hạn kích thước. Hàm readAt lặp để xử lý partial read:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static boolean readAt(FileChannel channel, ByteBuffer target, long offset)
        throws IOException {
    while (target.hasRemaining()) {
        int count = channel.read(target, offset + target.position());
        if (count < 0) {
            return false;
        }
        if (count == 0) {
            throw new IOException("Đọc không tiến triển tại offset " + offset);
        }
    }
    return true;
}

static long findValidEnd(FileChannel channel) throws IOException {
    final int maxBodyLength = 16 * 1024 * 1024 + 22;
    long fileSize = channel.size();
    long offset = 0;

    while (offset < fileSize) {
        ByteBuffer lengthBuffer = ByteBuffer.allocate(Integer.BYTES);
        if (!readAt(channel, lengthBuffer, offset)) {
            break; // Header cuối bị cắt cụt.
        }
        lengthBuffer.flip();
        int bodyLength = lengthBuffer.getInt();

        if (bodyLength < 22 || bodyLength > maxBodyLength) {
            throw new IOException("Length không hợp lệ tại offset " + offset);
        }

        long frameSize = Integer.BYTES + (long) bodyLength;
        if (frameSize > fileSize - offset) {
            break; // Payload cuối chưa đủ byte.
        }

        ByteBuffer body = ByteBuffer.allocate(bodyLength);
        if (!readAt(channel, body, offset + Integer.BYTES)) {
            break;
        }
        body.flip();

        // Phần còn lại: giải mã sequence/type/payload, xác minh CRC32C,
        // kiểm tra sequence và chỉ sau đó mới chấp nhận frame.
        validateBody(bodyLength, body);
        offset += frameSize;
    }
    return offset;
}
~~~

Hàm validateBody là phần phụ thuộc định dạng: cần tính CRC32C trên đúng các byte đã quy định, kiểm tra sequence và xác minh payload. Ví dụ chỉ trả về offset sau frame hợp lệ cuối cùng; nó không tự truncate. Trước khi sửa tệp, recovery nên giữ bản sao hoặc log lại offset và lý do.

Nếu offset trả về nhỏ hơn kích thước tệp, ứng dụng chỉ truncate phần đuôi khi đang giữ exclusive lock và xác định đó là record cuối chưa hoàn chỉnh theo chính sách. Sau truncate, gọi force theo yêu cầu để đồng bộ thay đổi kích thước tệp. Không dùng quy tắc này để che giấu corruption ở giữa log.

## 15. Segment rotation

Một log duy nhất có thể tăng vô hạn, khiến thời gian replay, backup và phục hồi ngày càng dài. Segment rotation chia log thành nhiều tệp có kích thước hoặc khoảng sequence giới hạn:

~~~text
logs/
  segment-000001.log
  segment-000002.log
  segment-000003.log
  active.log
  manifest.json
~~~

Khi segment đạt giới hạn:

1. Hoàn tất record đang ghi.
2. Force segment theo policy.
3. Đóng segment và đánh dấu generation/sequence cuối.
4. Tạo segment mới với header và version phù hợp.
5. Cập nhật manifest hoặc commit marker theo giao thức.
6. Chỉ sau khi segment mới được công bố, writer chuyển sang ghi segment đó.

Tên segment nên duy nhất và không tái sử dụng. Segment đã đóng nên bất biến để reader, backup và checksum có thể dựa vào nội dung ổn định.

## 16. Manifest và tính nhất quán khi rotate

Manifest có thể ghi danh sách segment đã commit cùng sequence range:

~~~json
{
  "generation": 8,
  "segments": [
    {"name": "segment-000001.log", "firstSequence": 1, "lastSequence": 500},
    {"name": "segment-000002.log", "firstSequence": 501, "lastSequence": 920}
  ],
  "active": "segment-000003.log"
}
~~~

Manifest là metadata quan trọng. Nếu manifest trỏ đến segment chưa được force hoặc chưa tồn tại sau crash, reader có thể không khởi động được. Cần quy định thứ tự công bố:

- Ghi và force segment/header mới.
- Công bố manifest mới bằng quy trình thay thế an toàn.
- Đồng bộ namespace theo khả năng nền tảng nếu durability policy yêu cầu.
- Chỉ sau khi manifest mới được commit mới dọn dữ liệu cũ không còn cần.

Nếu manifest có thể tái tạo bằng cách quét thư mục và đọc header segment, hãy xem nó là index dẫn xuất và thiết kế rebuild. Nếu manifest là nguồn duy nhất xác định segment hợp lệ, phải backup và kiểm tra nó như dữ liệu cốt lõi.

## 17. Snapshot và compaction

Replay toàn bộ log từ đầu có thể chậm khi số record tăng. Snapshot lưu trạng thái đã dựng đến một sequence N:

~~~text
snapshot-N.dat  = trạng thái sau khi áp dụng record 1..N
log segment     = các record từ N+1 trở đi
~~~

Khi khởi động, ứng dụng nạp snapshot N rồi replay phần log có sequence lớn hơn N. Snapshot cần chứa sequence checkpoint, schema version và checksum để xác định chính xác ranh giới.

Một quy trình snapshot an toàn:

1. Chọn checkpoint N đã commit.
2. Tạo snapshot tạm từ trạng thái tương ứng với N.
3. Ghi, xác minh checksum và force snapshot.
4. Công bố snapshot mới bằng atomic move hoặc giao thức commit phù hợp.
5. Cập nhật manifest để tham chiếu snapshot N.
6. Chỉ xóa các segment cũ khi manifest mới đã commit và recovery không còn cần chúng.

Nếu crash trước bước cập nhật manifest, snapshot mới có thể chỉ là tệp mồ côi; snapshot cũ và log vẫn phải đủ để phục hồi. Nếu xóa log trước khi snapshot được công bố bền vững, dữ liệu có thể mất.

Compaction có thể gộp nhiều segment hoặc bỏ các record đã được snapshot bao phủ. Chỉ thực hiện sau khi xác minh snapshot, manifest, backup và các reader không còn sử dụng segment cũ.

## 18. Idempotency và retry

Caller có thể gửi lại yêu cầu nếu không nhận được phản hồi do timeout, dù record thực tế đã được append và commit. Nếu retry tạo record mới giống hệt, nghiệp vụ có thể bị áp dụng hai lần.

Các cách xử lý:

- Gắn idempotency key duy nhất cho mỗi lệnh nghiệp vụ.
- Lưu key trong record hoặc index và từ chối key đã xử lý.
- Dùng sequence/generation để caller tra cứu kết quả commit.
- Thiết kế event bù trừ khi không thể xóa hoặc sửa record cũ.

Không thể suy ra rằng một thao tác chưa commit chỉ vì caller nhận IOException. Lỗi có thể xảy ra sau khi bytes đã được ghi hoặc sau khi publish. Khi trạng thái không rõ, recovery cần kiểm tra log và idempotency key trước khi retry.

## 19. Append-only không có nghĩa là không bao giờ xóa

Trong giai đoạn hoạt động, record đã commit không bị sửa tại chỗ. Tuy nhiên, log có thể được archive, compact hoặc xóa segment cũ theo retention policy sau khi snapshot/backup đã đủ để khôi phục.

Nếu cần xóa một dữ liệu nghiệp vụ, có thể append tombstone hoặc sự kiện xóa. Tombstone biểu thị trạng thái logic đã xóa; nó không lập tức xóa byte cũ khỏi log. Nếu có yêu cầu xóa vật lý hoặc quy định lưu giữ, cần compaction có kiểm soát và quy trình backup phù hợp.

## 20. Kiểm thử append-only log

Các bài test nên bao gồm:

1. Append một record và nhiều record; replay cho đúng trạng thái.
2. Sequence tăng liên tục, không trùng và không đảo thứ tự.
3. Payload rỗng, payload lớn nhất cho phép và payload vượt giới hạn.
4. Length prefix bị cắt ở từng byte.
5. Payload cuối bị cắt cụt.
6. Checksum sai ở record cuối và ở giữa log.
7. Process dừng trước/sau write, force và publish.
8. Nhiều thread append qua single-writer queue.
9. Nhiều process append với lock file ổn định.
10. Group commit lỗi và retry sau khi kết quả commit chưa rõ.
11. Segment rotation ở đúng ranh giới record.
12. Manifest thiếu, cũ hoặc trỏ đến segment không tồn tại.
13. Snapshot và compaction crash ở từng bước.
14. Replay từ snapshot cho cùng kết quả với replay toàn log.
15. Idempotency key ngăn xử lý trùng khi caller retry.
16. Backup/restore một nhóm segment và xác minh checksum.

Test crash nên tạo trạng thái ghi dở có kiểm soát hoặc dừng process tại hook xác định. Kill process không mô phỏng đầy đủ mất điện; nếu cần bảo đảm power-loss, phải thử trên filesystem và thiết bị lưu trữ mục tiêu.

## 21. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Nối payload không có framing | Reader không tìm được ranh giới record | Dùng delimiter, length prefix hoặc fixed-size |
| Dùng timestamp làm thứ tự duy nhất | Trùng hoặc đảo thứ tự khi đồng hồ thay đổi | Dùng sequence/offset |
| Không giới hạn length | Header hỏng có thể gây cấp phát quá lớn | Validate length trước allocation |
| Giả định một lần write ghi hết frame | Record có thể bị thiếu byte | Lặp đến khi buffer cạn |
| Nhiều writer dùng APPEND mà không khóa | Frame có thể xen kẽ hoặc sequence trùng | Single writer hoặc lock bao trùm frame |
| Xác nhận caller trước force | Caller tưởng dữ liệu bền vững khi chưa đạt policy | Xác nhận sau commit/group force |
| Truncate mọi phần sau checksum lỗi | Có thể che giấu corruption ở giữa log | Chỉ sửa tail khi đã chứng minh record cuối chưa hoàn chỉnh |
| Xóa segment trước khi snapshot/manifest commit | Không còn đủ dữ liệu để replay | Commit snapshot và manifest trước retention |
| Retry không idempotent | Một lệnh nghiệp vụ bị áp dụng hai lần | Idempotency key và kiểm tra trạng thái commit |
| Cho rằng append-only không cần backup | Log vẫn có thể hỏng hoặc bị xóa | Backup, checksum và restore test |

## 22. Checklist thiết kế

- [ ] Quy định record framing và byte order.
- [ ] Có format version, record type và giới hạn payload.
- [ ] Tính length theo byte, không theo số ký tự.
- [ ] Dùng sequence tăng đơn điệu trong phạm vi đã định nghĩa.
- [ ] Checksum bao phủ length và các trường quan trọng.
- [ ] Xử lý partial write và không giả định một lần write là đầy đủ.
- [ ] Chọn single-writer hoặc giao thức khóa cho nhiều writer.
- [ ] Phân biệt written, forced, committed và acknowledged.
- [ ] Chọn force từng record hoặc group commit theo durability/latency.
- [ ] Recovery quét frame, sequence và checksum trước khi chấp nhận log.
- [ ] Chạy recovery khi writer đã dừng hoặc dưới exclusive lock; không quét/truncate đồng thời với append.
- [ ] Chỉ truncate tail chưa hoàn chỉnh theo chính sách rõ ràng.
- [ ] Dùng segment rotation và manifest có generation.
- [ ] Tạo snapshot trước khi compact hoặc xóa segment cũ.
- [ ] Thiết kế idempotency cho caller retry.
- [ ] Backup và kiểm thử restore định kỳ.

## 23. Tự kiểm tra

1. Append-only log lưu thay đổi như thế nào và trạng thái hiện tại được tạo ra ra sao?
2. Vì sao record cần length prefix hoặc delimiter?
3. Sequence number giúp phát hiện những vấn đề nào?
4. CRC32C khác MAC hoặc chữ ký số ở điểm nào?
5. Vì sao một lần FileChannel.write không nhất thiết ghi hết ByteBuffer?
6. Group commit cải thiện throughput bằng cách nào và đổi lại điều gì?
7. Khi nào recovery được phép truncate phần đuôi log?
8. Vì sao corruption ở giữa log cần xử lý khác phần đuôi bị cắt cụt?
9. Manifest và snapshot phải được công bố theo thứ tự nào trước khi xóa segment cũ?
10. Idempotency key giúp gì khi caller retry sau một lỗi có trạng thái commit chưa rõ?

Append-only log giữ lịch sử thay đổi bằng cách nối thêm record, giúp replay và kiểm tra tiến trình cập nhật. Để mô hình này đáng tin cậy, mỗi record phải có framing, sequence và checksum; writer phải xử lý partial write, khóa đúng phạm vi và xác nhận sau mốc commit đã chọn. Recovery cần phân biệt tail chưa hoàn chỉnh với corruption ở giữa log, còn segment, manifest và snapshot phải được công bố theo thứ tự có thể phục hồi. Khi các quy tắc đó được kiểm thử cùng backup và retry idempotent, append-only log trở thành nền tảng phù hợp cho lưu trữ tệp có lịch sử và khả năng khôi phục.
