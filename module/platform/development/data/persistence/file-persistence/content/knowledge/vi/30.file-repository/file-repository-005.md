# Triển khai kho nhật ký nối tiếp với một bộ ghi

Một kho file có nhiều thread cùng sửa một tệp cần một quy tắc phối hợp rõ ràng. Nếu mỗi thread tự mở channel, đọc kích thước hiện tại rồi ghi vào cuối file, hai writer có thể cùng chọn một offset, record có thể xen kẽ hoặc sequence bị trùng. Khóa từng đoạn code bằng `synchronized` cũng chưa giải quyết được nhiều process cùng mở kho.

Một cách tổ chức dễ kiểm soát là **single-writer journal**: mọi yêu cầu ghi đi vào một hàng đợi có giới hạn; chỉ một writer sở hữu channel và nối record vào cuối nhật ký. Writer cấp sequence theo thứ tự xử lý, ghi record theo format có length và checksum, sau đó force dữ liệu theo durability policy. Các reader không ghi vào journal; chúng đọc projection hoặc replay journal để dựng trạng thái.

Bài này xây dựng mô hình đó bằng Java NIO. Nội dung đi từ record framing, writer queue, append và force, tới recovery, snapshot, phối hợp liên tiến trình, vận hành và kiểm thử. Mục tiêu là xác định chính xác thứ tự commit, giới hạn của một writer và trạng thái mà ứng dụng có thể công bố sau mỗi lần ghi.

Các ví dụ dùng Java 17 trở lên; CRC32C có từ Java 9 và record có từ Java 16. Có thể thay record bằng class nếu project dùng source level thấp hơn.

## 1. Vì sao cần một writer duy nhất?

Giả sử nhiều request cùng append vào một journal:

~~~text
Thread A: size = 4096 ── ghi record A tại offset 4096
Thread B: size = 4096 ── ghi record B tại offset 4096
                              |
                              v
                     record bị ghi đè/xen kẽ
~~~

Một FileChannel có position nội bộ không tự tạo transaction cho một record gồm nhiều lần write. Nếu mỗi writer tự quản lý position hoặc mở channel riêng, ứng dụng phải giải quyết race, partial write, thứ tự sequence và force ở nhiều nơi.

Single-writer chuyển bài toán thành một luồng có thứ tự:

~~~text
Request threads
      |
      v
Bounded command queue
      |
      v
Single writer thread
      |
      +--> assign sequence
      +--> encode record
      +--> append bytes
      +--> force according to policy
      +--> update in-memory projection
      +--> complete caller futures
      |
      v
Append-only journal
~~~

Các request vẫn có thể đến đồng thời. Hàng đợi quyết định thứ tự writer nhận lệnh; writer là nơi duy nhất thay đổi journal và sequence. Nhờ vậy, logic kiểm soát offset, record boundary, group commit và lỗi ghi tập trung tại một thành phần.

Single-writer không có nghĩa ứng dụng chỉ xử lý một request tại một thời điểm. Nhiều producer có thể chuẩn bị command song song; chỉ giai đoạn commit vào journal được tuần tự hóa.

## 2. Chọn ranh giới của một journal

Một journal thường lưu các event hoặc mutation đã được chấp nhận:

| Thành phần | Vai trò |
|---|---|
| Command | Yêu cầu thay đổi trạng thái từ application |
| Event/record | Biểu diễn thay đổi đã được xác nhận |
| Journal | Nguồn tuần tự của các record đã commit |
| Sequence | Thứ tự tăng đơn điệu trong một store |
| Projection/index | Trạng thái dựng lại từ journal |
| Snapshot | Checkpoint để giảm thời gian replay |

Không ghi trực tiếp object domain bằng Java native serialization. Hãy chuyển command thành event có schema rõ ràng, encode thành byte và ghi theo format có version. Event nên đủ thông tin để replay độc lập với request ban đầu.

Ví dụ event:

~~~java
import java.util.UUID;

public record BalanceCredited(
        UUID operationId,
        String accountId,
        long amountMinorUnits) {
    public BalanceCredited {
        if (operationId == null || accountId == null || accountId.isBlank()) {
            throw new IllegalArgumentException("Missing event identity");
        }
        if (amountMinorUnits <= 0) {
            throw new IllegalArgumentException("Amount must be positive");
        }
    }
}
~~~

operationId hỗ trợ idempotency khi caller gửi lại request sau timeout. sequence do writer cấp, không do producer tự chọn. Không lấy timestamp làm thứ tự commit vì đồng hồ có thể lệch hoặc hai event có cùng thời điểm.

## 3. Xác định durability contract trước khi viết code

Một lần append có thể đạt các mức xác nhận khác nhau:

| Mức | Khi nào trả thành công? | Điều caller có thể giả định |
|---|---|---|
| Queued | Command đã vào queue | Writer có thể chưa ghi gì |
| Written | Byte đã được gửi tới channel | Dữ liệu có thể còn trong page cache |
| Forced | force hoàn tất theo provider | OS/provider đã được yêu cầu đẩy dữ liệu ổn định |
| Replicated | Backend/replica xác nhận theo protocol | Có mức bảo vệ lỗi node/backend theo thiết kế |

Không gọi trạng thái Queued hoặc Written là durable commit. Nếu hợp đồng của repository nói “thành công nghĩa là record đã bền vững theo policy”, chỉ hoàn tất future sau khi force tương ứng đã thành công.

FileChannel.force(true) yêu cầu force nội dung và metadata file; force(false) có thể bỏ qua metadata không cần thiết. Cả hai không phải lời hứa phổ quát rằng mọi filesystem, controller, network mount hay thiết bị đã chống được mọi kiểu mất điện. Hãy kiểm chứng backend mục tiêu và mô tả giới hạn.

Khi tạo journal lần đầu, việc force nội dung file chưa chắc đã làm entry của file trong thư mục cha bền vững trên mọi nền tảng. Nếu contract yêu cầu chống mất điện ngay sau lần tạo đầu tiên, cần xác minh cách force directory metadata mà OS/provider hỗ trợ; Java NIO không có một API portable áp dụng đồng nhất cho mọi filesystem.

## 4. Record framing: journal phải tự tìm được ranh giới

Không nối các payload tùy ý mà không có framing. Khi recovery đọc file, nó cần biết record hiện tại dài bao nhiêu byte, version nào và sequence nào.

Một format đơn giản:

~~~text
+----------+---------+--------+----------+----------+---------+----------+
| Magic(4) | Ver(1)  | Type(1)| Flags(2) | Length(4)| Seq(8)  | Payload  |
+----------+---------+--------+----------+----------+---------+----------+
| CRC32C(4)                                                         |
+-------------------------------------------------------------------+
~~~

Các trường trong ví dụ:

| Trường | Kích thước | Ý nghĩa |
|---|---:|---|
| Magic | 4 byte | Nhận diện journal record |
| Version | 1 byte | Phiên bản format |
| Type | 1 byte | Loại event |
| Flags | 2 byte | Cờ đã định nghĩa; hiện tại phải bằng 0 |
| Payload length | 4 byte | Số byte payload, giới hạn bởi cấu hình |
| Sequence | 8 byte | Số thứ tự tăng đơn điệu |
| Payload | N byte | Nội dung đã encode |
| CRC32C | 4 byte | Phát hiện thay đổi ngoài ý muốn |

Ví dụ này dùng byte order big-endian. CRC cần bao phủ toàn bộ header và payload, không bao gồm chính trường CRC. Khi đổi layout, tăng format version và cung cấp reader tương thích hoặc migration.

Checksum phát hiện corruption ngẫu nhiên; nó không xác thực nguồn gửi. Nếu attacker có thể sửa journal và tính lại CRC, cần MAC/HMAC hoặc chữ ký với key được quản lý riêng.

## 5. Encode một record có giới hạn kích thước

Codec phải kiểm tra payload trước khi cấp phát buffer. Không tin length đọc từ file; length có thể bị hỏng hoặc bị cố tình làm rất lớn.

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class JournalCodec {
    static final int MAGIC = 0x4A4E4C31; // JNL1
    static final byte VERSION = 1;
    static final int HEADER_BYTES = 20;
    static final int CRC_BYTES = Integer.BYTES;
    static final int MAX_PAYLOAD_BYTES = 4 * 1024 * 1024;

    byte[] encode(byte type, long sequence, byte[] payload) {
        if (sequence <= 0) {
            throw new IllegalArgumentException("Sequence must be positive");
        }
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Payload is too large");
        }

        ByteBuffer buffer = ByteBuffer.allocate(
            HEADER_BYTES + payload.length + CRC_BYTES
        ).order(ByteOrder.BIG_ENDIAN);

        buffer.putInt(MAGIC);
        buffer.put(VERSION);
        buffer.put(type);
        buffer.putShort((short) 0); // reserved flags
        buffer.putInt(payload.length);
        buffer.putLong(sequence);
        buffer.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(buffer.array(), 0, HEADER_BYTES + payload.length);
        buffer.putInt((int) crc.getValue());
        return buffer.array();
    }
}
~~~

Header ở đây dài 20 byte: 4 + 1 + 1 + 2 + 4 + 8. Record tối đa là header + payload limit + CRC. Khi decode, kiểm tra magic, version, flags, length, sequence và CRC trước khi chuyển payload thành event.

Đối với payload lớn, không cần giữ toàn bộ record trong heap. Có thể stream payload vào buffer/channel, nhưng phải giữ được length, checksum và record boundary. Đặt giới hạn rõ ràng để một record hỏng không làm ứng dụng cấp phát tùy ý.

## 6. Một writer sở hữu channel và sequence

Channel append nên được mở một lần bởi writer và đóng khi store shutdown. Không để producer tự mở channel:

~~~java
FileChannel channel = FileChannel.open(
    journalPath,
    StandardOpenOption.CREATE,
    StandardOpenOption.READ,
    StandardOpenOption.WRITE);
channel.position(channel.size());
~~~

Khi writer là chủ sở hữu duy nhất, nó có thể quản lý position hiện tại và sequence tiếp theo. Sau recovery, sequence tiếp theo phải bằng sequence hợp lệ cuối cùng cộng một. Nếu dùng segment, sequence phải tiếp tục xuyên segment.

Mở channel với READ hữu ích khi cùng channel được dùng cho scan/recovery trước khi writer bắt đầu. Có thể dùng channel riêng cho recovery rồi đóng trước khi khởi chạy writer. Không để reader khác thay đổi position của channel writer.

Không dùng APPEND như một thay thế cho protocol. Semantics append và atomicity của write phụ thuộc provider; record nhiều phần vẫn cần một writer, framing và recovery.

## 7. Ghi đầy đủ byte, xử lý partial write

FileChannel.write có thể ghi ít byte hơn số byte còn lại trong buffer. Luôn lặp đến khi buffer cạn:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

final class ChannelWrites {
    static void writeFully(FileChannel channel, ByteBuffer buffer)
            throws IOException {
        int zeroProgress = 0;
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written == 0) {
                if (++zeroProgress > 100) {
                    throw new IOException("Channel made no write progress");
                }
                Thread.onSpinWait();
            } else {
                zeroProgress = 0;
            }
        }
    }
}
~~~

Giới hạn zero-progress giúp writer không quay vô hạn nếu provider không tiến triển. Với storage chậm, nên có metric và chính sách timeout ở tầng cao hơn; không đặt một vòng retry vô hạn trong helper.

Writer phải ghi một record liên tục theo thứ tự, không chuyển sang record kế tiếp khi record hiện tại chưa hoàn tất. Nếu write lỗi giữa record, dừng writer và đưa store vào trạng thái failed/unavailable. Không tiếp tục append record mới phía sau một tail chưa xác định.

## 8. Hàng đợi có giới hạn tạo backpressure

Hàng đợi không giới hạn có thể làm heap tăng mãi nếu storage chậm hơn tốc độ request. Dùng queue bounded:

~~~java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.CompletableFuture;

record AppendCommand(byte type, byte[] payload,
                     CompletableFuture<Long> completion) {}

final class WriterQueue {
    private final BlockingQueue<AppendCommand> queue =
        new ArrayBlockingQueue<>(1024);

    CompletableFuture<Long> submit(byte type, byte[] payload)
            throws InterruptedException {
        CompletableFuture<Long> result = new CompletableFuture<>();
        queue.put(new AppendCommand(type, payload.clone(), result));
        return result;
    }

    AppendCommand take() throws InterruptedException {
        return queue.take();
    }
}
~~~

put tạo backpressure bằng cách chờ khi queue đầy. Ứng dụng có thể chọn offer(timeout) để trả lỗi StorageBusyException thay vì chờ vô hạn. Queue capacity phải được chọn theo kích thước command và heap budget, không chỉ theo số lượng item.

Clone payload khi nhận command để producer không sửa mảng byte sau khi submit. Với object event, serialize thành immutable bytes trước khi enqueue hoặc chuyển ownership rõ ràng.

Producer không được tự cấp sequence. Sequence chỉ được gán khi writer lấy command và quyết định thứ tự append. Điều này làm thứ tự journal phản ánh thứ tự commit của single writer.

## 9. Luồng writer và thời điểm hoàn tất future

Writer loop về mặt logic:

~~~java
while (accepting || !queue.isEmpty()) {
    AppendCommand command = queue.take();
    long sequence = nextSequence;
    if (sequence <= 0 || sequence == Long.MAX_VALUE) {
        throw new IllegalStateException("Journal sequence space is exhausted");
    }
    byte[] record = codec.encode(command.type(), sequence, command.payload());
    writeFully(channel, ByteBuffer.wrap(record));
    channel.force(false);
    nextSequence = sequence + 1;
    applyToProjection(command, sequence);
    command.completion().complete(sequence);
}
~~~

Đây là skeleton để minh họa thứ tự; production code cần xử lý shutdown sentinel, interruption, exception, queue draining và fatal writer state. Sequence chỉ được chuyển sang giá trị tiếp theo sau khi record đã force. Nếu write/force lỗi, writer phải dừng thay vì thử tiếp tục dùng sequence trong cùng process; recovery sẽ xác định lại sequence từ journal.

Điểm quan trọng là future chỉ hoàn tất sau force và sau khi projection đã được cập nhật theo chính sách đã chọn.

Nếu force thất bại, không trả thành công cho command. Writer phải ngừng nhận lệnh, đánh dấu store unavailable và để recovery xác định record nào đã thực sự tồn tại. Một số byte có thể đã tới storage dù force trả lỗi; caller không được tự suy ra chắc chắn “chưa commit”.

Nếu projection update thất bại sau khi journal đã force, journal vẫn chứa event. Đánh dấu projection cần rebuild hoặc dừng store; không xóa record đã commit chỉ để làm cho in-memory state trông nhất quán.

## 10. Group commit để giảm chi phí force

Force sau mỗi record có thể tốn kém. Writer có thể gom một batch:

1. Lấy record đầu tiên.
2. Lấy thêm tối đa N record hoặc trong một khoảng thời gian ngắn.
3. Gán sequence liên tiếp và append toàn bộ record.
4. Gọi force một lần.
5. Áp dụng event vào projection theo thứ tự.
6. Hoàn tất futures cho toàn batch.

~~~text
queue: [A] [B] [C] [D]
          |
          v
writer append A,B,C,D
          |
          v
      force once
          |
          v
ack A,B,C,D
~~~

Group commit tăng throughput bằng cách chia chi phí force cho nhiều record. Đổi lại, request đầu batch có thể phải đợi đủ thời gian gom nhóm. Giới hạn cả số record lẫn tổng byte và thời gian chờ.

Nếu batch append thành công một phần rồi force lỗi, tất cả command trong batch có kết quả chưa chắc chắn. Không ack một phần theo phỏng đoán. Recovery dựa vào framing/checksum sẽ quyết định record hoàn chỉnh nào được replay; idempotency key giúp caller retry an toàn.

## 11. Một API append ở tầng repository

Repository có thể trả về sequence đã commit:

~~~java
import java.util.concurrent.CompletionStage;

public interface EventJournal {
    CompletionStage<Long> append(byte eventType, byte[] encodedEvent);
}
~~~

Caller:

~~~java
long sequence = journal.append(EVENT_CREDITED, payload)
    .toCompletableFuture()
    .get();
~~~

Trong web server, không nên block request thread vô hạn. Có thể trả CompletionStage, áp timeout ở application boundary và map queue saturation thành lỗi tạm thời. Timeout không chứng minh record chưa commit: writer có thể force xong nhưng response chưa tới caller.

Để xử lý request retry, lưu operation ID trong payload hoặc một event deduplication index được rebuild từ journal. Nếu operation ID đã commit, trả lại sequence/kết quả cũ. Idempotency state phải có cùng durability boundary với event để không bị lệch.

## 12. Recovery: scan từ đầu hoặc từ snapshot

Khi mở store:

1. Lấy exclusive writer lock.
2. Đọc manifest và snapshot nếu có.
3. Xác minh snapshot checksum/version và sequence checkpoint.
4. Mở journal/segment tương ứng.
5. Scan từng record theo length.
6. Kiểm tra magic, version, flags, sequence, giới hạn length và checksum.
7. Replay record sau checkpoint vào projection.
8. Xác định sequence tiếp theo.
9. Chỉ sau recovery mới mở writer và báo readiness.

Replay phải deterministic. Cùng snapshot và cùng chuỗi event phải tạo cùng projection. Không gọi API bên ngoài, lấy thời gian hiện tại hoặc tạo UUID ngẫu nhiên trong reducer replay.

Nếu journal dài, snapshot giảm lượng record cần đọc. Snapshot không thay thế journal; nó là checkpoint của trạng thái đã được dựng từ journal.

## 13. Phân biệt tail bị ghi dở với corruption

Recovery phải phân loại lỗi theo vị trí và dạng record:

| Tình huống | Cách xử lý thường dùng |
|---|---|
| EOF trước khi đủ header | Tail record chưa hoàn chỉnh |
| Header đủ nhưng payload/checksum chưa đủ | Tail record chưa hoàn chỉnh |
| Magic sai ở giữa file | Corruption, dừng recovery |
| Sequence lặp hoặc nhảy sai | Corruption/protocol violation |
| Length vượt giới hạn | Corruption, không cấp phát theo length |
| Record đủ byte nhưng CRC sai | Corruption; không tự động bỏ qua |
| Version không hỗ trợ | Incompatible format; cần reader/migration |

Một record cuối bị cắt do process crash có thể được truncate về offset đầu record nếu policy xác nhận đó là incomplete tail. Ngược lại, CRC sai trên một record đủ chiều dài có thể là bit rot hoặc chỉnh sửa; không tự động xóa vì nó nằm cuối file.

Trước khi truncate, lưu offset và lý do recovery vào log/metric hoặc file quarantine theo policy. Nếu dữ liệu quan trọng, tạo bản copy forensic/snapshot trước khi sửa tail. Recovery không nên âm thầm che giấu corruption.

## 14. Quét header và xác minh record

Đoạn code dưới đây minh họa cách đọc header với giới hạn:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

final class JournalScanner {
    static final int HEADER_BYTES = 20;
    static final int CRC_BYTES = 4;
    static final int MAX_PAYLOAD = 4 * 1024 * 1024;

    static ByteBuffer readHeader(FileChannel channel, long offset)
            throws IOException {
        ByteBuffer header = ByteBuffer.allocate(HEADER_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
        long size = channel.size();
        if (size - offset < HEADER_BYTES) {
            throw new EOFException("Incomplete tail header");
        }

        long position = offset;
        int zeroProgress = 0;
        while (header.hasRemaining()) {
            int count = channel.read(header, position);
            if (count < 0) {
                throw new EOFException("Incomplete tail header");
            }
            if (count == 0) {
                if (++zeroProgress > 100) {
                    throw new IOException("Channel made no read progress");
                }
                Thread.onSpinWait();
                continue;
            }
            zeroProgress = 0;
            position += count;
        }
        header.flip();
        return header;
    }

    static int checkedPayloadLength(ByteBuffer header) throws IOException {
        header.position(8);
        int length = header.getInt();
        if (length < 0 || length > MAX_PAYLOAD) {
            throw new IOException("Invalid journal payload length");
        }
        return length;
    }
}
~~~

Đây mới là phần đọc header; scanner hoàn chỉnh còn phải đọc đủ payload và CRC, kiểm tra sequence tăng đúng, kiểm tra checksum và phân biệt EOF tail với I/O error. Trong production, vòng lặp đọc positional cũng cần giới hạn zero-progress để tránh quay vô hạn.

Không dùng Files.readAllBytes cho toàn bộ journal lớn. Scan tuần tự bằng buffer có kích thước giới hạn hoặc đọc từng record theo offset.

## 15. Truncate incomplete tail có kiểm soát

Nếu scanner xác định chắc chắn record cuối chưa đủ header hoặc chưa đủ payload/CRC, có thể truncate về offset đầu record:

~~~java
channel.truncate(recordStartOffset);
channel.position(recordStartOffset);
channel.force(true);
~~~

Chỉ làm việc này khi:

- Store đã được mở độc quyền.
- Offset nằm đúng boundary của record trước đó.
- Lỗi được phân loại là incomplete tail, không phải checksum mismatch của record đầy đủ.
- Chính sách recovery cho phép tự động bỏ phần tail chưa commit.
- Có log và metric về số byte bị truncate.

Nếu journal có segment hoặc manifest, phải cập nhật metadata liên quan theo cùng protocol. Không truncate khi writer khác còn hoạt động.

## 16. Snapshot và checkpoint

Replay hàng triệu record có thể làm startup chậm. Snapshot lưu projection tại một sequence cụ thể:

~~~text
snapshot:
  storeId
  formatVersion
  lastAppliedSequence
  payload
  checksum
~~~

Tạo snapshot:

1. Chụp projection tại một sequence đã commit.
2. Encode snapshot với version và checksum.
3. Ghi temp file cùng thư mục với snapshot target.
4. Force temp file.
5. Publish bằng atomic replace đã kiểm chứng.
6. Cập nhật manifest/checkpoint bền vững.
7. Chỉ sau đó mới xem xét compact hoặc xóa segment cũ.

Nếu snapshot đang được tạo trong khi writer tiếp tục append, phải chốt sequence barrier. Snapshot không được bao gồm một phần event sau checkpoint. Có thể copy immutable projection tại sequence K, rồi để writer tiếp tục append K+1 trở đi.

Không xóa journal trước khi snapshot và manifest mới được xác minh. Khi crash giữa snapshot publish và manifest update, recovery phải biết chọn snapshot cũ hay snapshot mới theo protocol.

## 17. Segment rotation cho journal lớn

Một journal đơn có thể lớn mãi. Segment rotation chia log thành các file chỉ append:

~~~text
journal/
  segment-000000000001.log
  segment-000000010001.log
  segment-000000020001.log
  manifest
  snapshot.bin
~~~

Manifest ghi segment hiện hành, sequence đầu/cuối, format version và snapshot checkpoint. Khi rotate:

1. Force segment hiện tại.
2. Đóng segment.
3. Tạo segment mới với sequence tiếp theo.
4. Force file/header mới và metadata directory theo khả năng nền tảng.
5. Cập nhật manifest bằng safe replace.
6. Tiếp tục append vào segment mới.

Không đổi tên hoặc xóa active segment khi writer đang dùng. Segment đã đóng là immutable; có thể checksum, backup hoặc compact sau khi checkpoint vượt qua.

## 18. Single writer trong một JVM

Một queue và một writer thread đảm bảo chỉ một luồng ghi trong process. Tuy nhiên, hai instance EventJournal trong cùng JVM có thể vô tình tạo hai writer. Cần một lifecycle owner duy nhất cho mỗi storage root hoặc một registry/lock manager trong process.

Các lựa chọn:

- Khởi tạo một repository singleton theo storage root qua dependency injection.
- Giữ factory không public để không tạo instance tùy tiện.
- Dùng ReentrantLock/registry để phát hiện nhiều owner trong cùng JVM.
- Đóng writer khi application shutdown và không cho instance mới mở trước khi owner cũ nhả lock.

Không dựa vào FileLock đơn lẻ để phối hợp thread trong cùng JVM. File lock có semantics JVM-wide; các lock chồng lấn có thể ném OverlappingFileLockException.

## 19. Single writer qua nhiều process

Nếu nhiều JVM có thể mở cùng root, cần một lock file ổn định:

~~~text
store/
  writer.lock
  journal.log
  manifest
~~~

Quy tắc:

- Acquire lock trước recovery và trước khi mở writer.
- Giữ lock trong toàn bộ thời gian writer hoạt động.
- Dùng lock file ổn định; không xóa rồi tạo lại file lock trong lúc process khác có thể đang mở nó.
- Nếu tryLock() trả null, instance khác đang sở hữu writer.
- Bắt OverlappingFileLockException trong cùng JVM.
- Release lock sau khi writer dừng, channel được force/đóng và resource cleanup hoàn tất.

FileLock thường là advisory và phụ thuộc filesystem/provider. Kiểm thử trên backend thực tế; không mặc định lock trên NFS/SMB/CSI giống local ext4/NTFS. Nếu cần high availability nhiều node, cân nhắc leader election với lease và fencing token; một lease không có fencing có thể để writer cũ tiếp tục ghi sau network partition.

Ví dụ lấy exclusive lock trên lock file ổn định:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class WriterProcessLock {
    static FileChannel openLockChannel(Path lockPath) throws IOException {
        return FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
    }

    static FileLock acquire(FileChannel channel) throws IOException {
        try {
            FileLock lock = channel.tryLock();
            if (lock == null) {
                throw new IOException("Another process owns the journal writer lock");
            }
            return lock;
        } catch (OverlappingFileLockException alreadyHeldInThisJvm) {
            throw new IOException("Journal writer lock is already held in this JVM",
                alreadyHeldInThisJvm);
        }
    }
}
~~~

Caller giữ cả FileChannel lẫn FileLock sống trong toàn bộ lifecycle:

~~~java
try (FileChannel lockChannel = WriterProcessLock.openLockChannel(lockPath);
     FileLock lock = WriterProcessLock.acquire(lockChannel)) {
    recoverStore();
    runSingleWriter();
}
~~~

Không xóa lock file khi đóng. File lock được giữ bởi handle đang mở; xóa rồi tạo file mới có thể khiến process khác khóa một inode/file object khác và phá vỡ phối hợp.

## 20. Khi nào single-writer không đủ?

Single-writer phù hợp với throughput vừa phải, một store có thứ tự toàn cục và workload chấp nhận tuần tự hóa commit. Nó có giới hạn:

- Một writer thread là điểm giới hạn throughput.
- Một store có một active owner.
- Queue đầy tạo backpressure.
- Writer crash làm store tạm thời unavailable trong lúc recovery.
- Multi-host lock phụ thuộc semantics của shared filesystem.

Nếu cần nhiều writer độc lập, có thể partition journal theo key/tenant để mỗi partition có writer riêng. Khi đó cần định nghĩa thứ tự chỉ trong partition hay toàn cục. Nếu nghiệp vụ yêu cầu transaction xuyên partition, cần coordinator hoặc storage engine khác.

Không tăng số writer trên cùng file chỉ bằng cách tăng thread pool. Đó là thay đổi protocol, không phải tối ưu cấu hình.

## 21. Xử lý lỗi writer và trạng thái chưa chắc chắn

Writer nên có state machine:

~~~text
STARTING -> RECOVERING -> RUNNING -> STOPPING -> CLOSED
                         |
                         v
                       FAILED
~~~

Trong FAILED:

- Từ chối command mới.
- Hoàn tất các future chưa xử lý bằng lỗi rõ ràng.
- Không tiếp tục ghi vào journal.
- Giữ lại journal/segment để recovery.
- Đóng channel và release lock sau khi đã dừng writer thread.
- Phát metric/alert kèm storage identity và sequence cuối biết chắc.

Nếu lỗi xảy ra sau khi write bắt đầu, caller có thể không biết record đã tới storage chưa. Dùng operation ID và tra cứu kết quả sau recovery. Không retry bằng một operation ID mới nếu nghiệp vụ yêu cầu exactly-once effect.

Exactly-once delivery không tự xuất hiện từ file append. Thực tế thường đạt at-least-once request với idempotent command/event application.

## 22. Read model và read-after-write

Reader không nên tự sửa journal. Có hai mô hình:

**In-memory projection:** writer cập nhật projection sau khi force; reader đọc snapshot nhất quán qua immutable object hoặc cơ chế concurrency phù hợp.

**Replay reader:** process reader riêng replay journal hoặc snapshot. Reader cần biết high-water mark đã được force và commit; không đọc record tail đang được writer ghi dở như event đã commit.

Nếu API append trả sequence K, response read-after-write có thể yêu cầu projection đã apply tới ít nhất K. Với projection bất đồng bộ, trả sequence/version để caller chờ hoặc chấp nhận eventual consistency.

Không cập nhật projection trước commit rồi để caller nhìn thấy trạng thái chưa durable nếu hợp đồng yêu cầu read-after-write bền vững.

## 23. Backup nhất quán với journal

Copy journal đang append mà không có barrier có thể tạo bản backup cắt giữa record. Quy trình backup:

1. Writer force đến sequence K.
2. Ghi checkpoint/barrier K.
3. Tạo snapshot tại K hoặc xác định segment bất biến cần copy.
4. Copy manifest, snapshot và các segment cần thiết.
5. Xác minh checksum và sequence continuity.
6. Ghi backup manifest gồm store ID, format version, sequence và thời điểm.

Nếu backup live bằng snapshot volume, cần hiểu snapshot chỉ crash-consistent hay application-consistent. Recovery sau restore vẫn phải chạy trước khi nhận request.

Backup phải nằm ở failure domain khác. Test restore vào root riêng, đổi storage identity theo policy và đảm bảo không có production writer cùng mở bản clone.

## 24. Shutdown có trật tự

Khi ứng dụng dừng:

1. Ngừng nhận request mới.
2. Chuyển writer sang STOPPING.
3. Chờ queue được drain trong timeout.
4. Force các record đã append theo durability policy.
5. Hoàn tất future còn lại hoặc báo lỗi.
6. Đóng channel.
7. Release process lock.
8. Đánh dấu store CLOSED.

Không release lock trước khi writer thread thực sự dừng. Nếu timeout, không cho instance thứ hai mở store trong khi writer cũ có thể vẫn ghi. Có thể buộc process thoát và để recovery xử lý, nhưng phải ghi nhận trạng thái shutdown không sạch.

## 25. Kiểm thử với thư mục tạm và nhiều producer

Các test quan trọng:

| Test | Invariant cần kiểm tra |
|---|---|
| Nhiều producer cùng append | Sequence duy nhất, tăng liên tục |
| Queue đầy | Backpressure hoặc timeout theo contract |
| Partial write/failpoint | Không ack record chưa durable |
| Force failure | Writer chuyển FAILED và không nhận command mới |
| Process crash giữa record | Recovery xử lý incomplete tail đúng policy |
| CRC sai | Không âm thầm bỏ qua corruption |
| Snapshot + replay | Projection khôi phục đúng sequence |
| Hai JVM cùng mở root | Chỉ một writer lấy được lock |
| Shutdown khi queue còn lệnh | Drain hoặc fail rõ ràng |
| Backup/restore | Sequence và checksum nhất quán |

Dùng @TempDir riêng cho mỗi scenario. Test hai JVM cần dùng chung root trong phạm vi scenario, nhưng scenario khác không dùng lại root đó.

## 26. Ví dụ test thứ tự sequence

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.stream.IntStream;

import org.junit.jupiter.api.Test;
import org.junit.jupiter.api.io.TempDir;

class SingleWriterJournalTest {
    @Test
    void assignsOneIncreasingSequenceToConcurrentAppends(@TempDir Path root)
            throws Exception {
        try (TestJournal journal = TestJournal.open(root)) {
            ExecutorService pool = Executors.newFixedThreadPool(8);
            try {
                List<Future<Long>> results = new ArrayList<>();
                IntStream.range(0, 100).forEach(i ->
                    results.add(pool.submit(() ->
                        journal.append((byte) 1, new byte[] {(byte) i}))));

                List<Long> sequences = new ArrayList<>();
                for (Future<Long> result : results) {
                    sequences.add(result.get());
                }

                List<Long> sorted = sequences.stream().sorted().toList();
                assertEquals(IntStream.rangeClosed(1, 100)
                    .mapToObj(Integer::longValue).toList(), sorted);
            } finally {
                pool.shutdownNow();
            }
        }
    }
}
~~~

TestJournal là fixture đại diện cho API append đồng bộ chờ durable completion. Trong test production, cũng cần đọc lại journal bằng scanner độc lập và xác nhận từng sequence chỉ xuất hiện một lần; chỉ kiểm tra future trả số khác nhau chưa chứng minh byte trên disk đúng.

## 27. Fault injection và crash test

Thêm failpoint ở các ranh giới:

- Sau khi tạo segment nhưng trước khi ghi header.
- Sau một phần header.
- Sau header nhưng giữa payload.
- Sau payload nhưng trước CRC.
- Sau khi ghi record nhưng trước force.
- Sau force nhưng trước khi hoàn tất future.
- Sau snapshot publish nhưng trước manifest update.

Process crash test nên chạy trong JVM con. Process cha tạo store, khởi chạy child, gửi lệnh để child dừng tại failpoint rồi kill child. Sau đó mở store bằng instance mới và xác minh recovery.

Không giả lập power loss bằng cách chỉ kill JVM. Process crash, OS crash và power loss là ba failure model khác nhau. Kiểm thử force/power-loss cần môi trường và phương pháp phù hợp với filesystem/device/backend mục tiêu.

## 28. Metrics và vận hành

Theo dõi:

- Queue depth, queue wait time và rejected/timed-out submissions.
- Append latency, bytes per second và records per batch.
- Force latency và force failures.
- Last committed sequence và last applied projection sequence.
- Recovery duration, incomplete-tail truncations và corruption count.
- Writer state, lock owner/lock wait và lock acquisition failures.
- Segment size, snapshot age, backup age và restore test result.

Log không ghi payload nhạy cảm. Dùng operation ID, sequence, event type và storage identity để liên kết sự kiện. Alert khi queue liên tục đầy, force latency vượt ngưỡng, recovery không hoàn tất hoặc backup quá hạn.

## 29. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách xử lý |
|---|---|---|
| Nhiều thread cùng ghi vào channel | Record xen kẽ, sequence race | Single writer sở hữu channel |
| Queue không giới hạn | Heap tăng khi storage chậm | Bounded queue và backpressure |
| Ack ngay sau write | Caller tưởng dữ liệu đã durable | Ack sau force theo contract |
| Bỏ qua partial write | Record bị cắt | writeFully |
| Length không giới hạn | Heap exhaustion khi recovery | Validate trước cấp phát |
| Bỏ qua CRC sai | Che giấu corruption | Fail closed/quarantine |
| Truncate mọi lỗi cuối file | Có thể xóa record hỏng đã commit | Chỉ truncate incomplete tail theo policy |
| Xóa journal trước snapshot commit | Mất khả năng recovery | Snapshot, manifest và compaction có thứ tự |
| Chỉ dùng FileLock trên NFS mà không test | Nhiều writer cùng chạy | Kiểm chứng backend hoặc fencing |
| Retry bằng operation ID mới | Duplicate effect | Idempotency key bền vững |

## 30. Checklist trước khi dùng single-writer journal

- Chỉ một thành phần sở hữu channel và sequence.
- Queue có giới hạn, backpressure và timeout rõ.
- Record có magic, version, type, length, sequence và checksum.
- Length được kiểm tra trước cấp phát.
- Partial write được xử lý đến khi hết buffer.
- Future chỉ hoàn tất sau durability point đã công bố.
- Force failure khiến writer dừng và store unavailable.
- Recovery phân biệt incomplete tail với corruption.
- Sequence continuity được kiểm tra.
- Snapshot có checkpoint và publish protocol.
- Journal không bị compact trước khi snapshot/manifest an toàn.
- Multi-process lock được giữ suốt lifecycle writer.
- Shared filesystem lock semantics đã được kiểm chứng.
- Idempotency key xử lý kết quả append không chắc chắn.
- Backup có barrier/manifest và restore drill.
- Crash test bao phủ các failpoint quan trọng.
- Metrics thể hiện queue, force, recovery và lock.

## Kết luận

Single-writer journal gom mọi thao tác append vào một luồng có thứ tự. Producer gửi command qua queue có giới hạn; writer cấp sequence, encode record, ghi đủ byte, force theo durability contract rồi mới xác nhận và cập nhật projection. Framing cùng checksum cho phép recovery tìm record boundary, nhận diện tail chưa hoàn chỉnh và dừng khi gặp corruption. Snapshot, segment rotation và backup cần checkpoint/manifest có thứ tự. Nếu có nhiều process, writer lock phải bao phủ recovery và toàn bộ lifecycle, đồng thời được kiểm chứng trên filesystem thực tế. Mô hình này tạo ra một điểm commit rõ ràng và dễ kiểm thử, miễn là ứng dụng tôn trọng giới hạn một writer và không hứa durability vượt quá backend đang dùng.
