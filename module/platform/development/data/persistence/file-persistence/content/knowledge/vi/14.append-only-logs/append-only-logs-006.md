# Xử lý nhiều bên ghi mà không giả định mọi lần ghi nối là nguyên tử

## Mục tiêu của bài học

Nhật ký nối tiếp (append-only log) thường được nhiều luồng hoặc nhiều tiến trình dùng chung. Mỗi writer muốn thêm một bản ghi vào cuối tệp mà không làm thay đổi những bản ghi trước đó. Cách ghi nối có vẻ đơn giản, nhưng một lần gọi write không mặc nhiên tương đương một transaction nguyên tử. Writer có thể ghi một phần, nhiều lời gọi ghi có thể xen kẽ, tiến trình có thể dừng giữa bản ghi, và hai tiến trình có thể cùng tính vị trí cuối tệp rồi ghi đè lên nhau.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, nhật ký nối tiếp thường được dùng cho audit, journal, event, checkpoint hoặc lịch sử thay đổi. Nếu nhiều writer không phối hợp, tệp có thể chứa bản ghi bị trộn byte, mất record, sequence sai thứ tự hoặc phần đuôi không hoàn chỉnh. Ứng dụng cần xác định rõ ai được phép ghi, cách tuần tự hóa thao tác append, cách xác minh ranh giới record và cách phục hồi sau crash.

Bài học này trình bày:

- Vì sao không thể mặc định một lần append là nguyên tử.
- Khác biệt giữa ghi nối trong một JVM và ghi nối giữa nhiều process.
- Single-writer, khóa trong JVM và FileLock liên tiến trình.
- Framing record bằng magic, version, length và checksum.
- Cách ghi đầy đủ một frame và đồng bộ dữ liệu.
- Cách xử lý sequence, retry và kết quả ghi không chắc chắn.
- Recovery phần đuôi bị ghi dở và phân biệt lỗi giữa tệp.
- Các lựa chọn tăng throughput như queue, group commit và segment.
- Cách kiểm thử cạnh tranh, crash và phục hồi.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Append không đồng nghĩa với atomic record

Một thao tác append chỉ mô tả ý định ghi byte vào cuối tệp. Nó không tự định nghĩa ranh giới bản ghi, không đảm bảo một record nhiều byte luôn xuất hiện đầy đủ, và không điều phối các writer độc lập.

Ví dụ, hai writer cùng ghi:

~~~text
Writer A: [HEADER-A][PAYLOAD-A][CRC-A]
Writer B: [HEADER-B][PAYLOAD-B][CRC-B]
~~~

Nếu các lần ghi bị chia nhỏ và xen kẽ, tệp có thể trở thành:

~~~text
[HEADER-A][HEADER-B][PAYLOAD-A][PAYLOAD-B][CRC-A][CRC-B]
~~~

Reader không còn biết byte nào thuộc record nào.

Có ba vấn đề cần tách biệt:

- **Vị trí append:** writer xác định offset cuối tệp ở thời điểm nào?
- **Tính không xen kẽ:** byte của một record có bị writer khác chen vào không?
- **Durability:** khi nào dữ liệu được đồng bộ đủ để ứng dụng xác nhận thành công?

Một giải pháp chỉ xử lý vị trí append chưa chắc xử lý hai vấn đề còn lại.

## 2. Hành vi của APPEND phụ thuộc hệ thống

Java NIO cung cấp StandardOpenOption.APPEND để mở tệp ở chế độ ghi nối. Khi dùng chế độ này, thao tác ghi được định hướng tới cuối tệp. Tuy nhiên, tài liệu Java nêu rõ việc dịch chuyển vị trí và ghi byte có được thực hiện như một thao tác nguyên tử hay không phụ thuộc hệ thống và không được bảo đảm portable.

Ngay cả khi một lần gọi write trên một hệ điều hành cụ thể có hành vi append nguyên tử đối với một kích thước nhất định, ứng dụng vẫn không nên suy rộng thành bảo đảm cho:

- Nhiều lần write tạo thành một record.
- Nhiều FileChannel hoặc nhiều process.
- Tệp trên network filesystem.
- Buffering ở tầng Writer hoặc thư viện.
- Record lớn hơn giới hạn nguyên tử của nền tảng.
- Crash hoặc mất điện giữa lúc ghi.

Không dựa vào giả định rằng một lần gọi write luôn ghi đủ toàn bộ ByteBuffer. FileChannel.write có thể ghi ít byte hơn số byte còn lại; caller phải tiếp tục ghi cho đến khi buffer được tiêu thụ hết.

## 3. Nhiều writer trong cùng JVM

Các luồng trong cùng JVM có thể cùng dùng một FileChannel hoặc mở nhiều channel tới cùng một đường dẫn. Đồng bộ method trên một object chỉ bảo vệ những luồng cùng dùng object đó.

Ví dụ:

~~~java
synchronized void append(byte[] record) throws IOException {
    channel.write(ByteBuffer.wrap(record));
}
~~~

Cách này chỉ phối hợp các luồng gọi cùng instance. Nếu một lớp khác mở channel riêng và ghi trực tiếp, monitor trên instance không bảo vệ được thao tác đó.

Tương tự, hai instance của repository có hai ReentrantLock riêng cũng không phối hợp với nhau dù chúng cùng trỏ tới một tệp.

Cần xác định phạm vi chia sẻ:

| Cách gọi | Phạm vi được bảo vệ |
|---|---|
| synchronized trên một instance | Các luồng dùng cùng instance |
| static synchronized hoặc static lock | Các luồng trong cùng class loader/JVM |
| ReentrantLock dùng chung | Các luồng cùng nhận một lock object |
| FileLock | Các process tuân thủ cùng giao thức khóa trên file |
| Một writer thread | Các request gửi qua cùng hàng đợi writer |

Nếu ứng dụng có nhiều instance, cần một LockManager dùng chung theo đường dẫn log hoặc một dịch vụ writer duy nhất.

## 4. Nhiều process cùng ghi một tệp

Khóa trong JVM không thể ngăn process khác ghi vào cùng tệp. Một ứng dụng có thể có hai instance, một tiến trình batch hoặc một công cụ bảo trì cùng append log.

Tình huống nguy hiểm:

1. Process A đọc kích thước tệp là 10.000 byte.
2. Process B cũng đọc kích thước là 10.000 byte.
3. A ghi record tại offset 10.000.
4. B cũng ghi tại offset 10.000.
5. Dữ liệu của một writer có thể ghi đè hoặc xen kẽ với writer còn lại.

Với nhiều process, cần một cơ chế phối hợp ở cấp hệ điều hành hoặc kiến trúc single-writer. FileLock là một lựa chọn trong Java NIO, nhưng phải hiểu rõ tính advisory, phạm vi khóa và hành vi của filesystem.

## 5. Chọn mô hình writer

Có ba mô hình phổ biến.

| Mô hình | Cách hoạt động | Phù hợp khi |
|---|---|---|
| Single writer thread | Mọi request đưa record vào một queue; chỉ một thread ghi log | Nhiều luồng trong một JVM |
| Shared lock | Mỗi writer lấy cùng JVM lock và FileLock trước khi append | Có nhiều process cùng truy cập log |
| Per-writer segment | Mỗi writer ghi một tệp segment riêng; reader hợp nhất theo metadata | Throughput cao, có thể chấp nhận merge |

Single writer thường dễ kiểm soát nhất trong một process. Nó tập trung thứ tự record, sequence, buffering, flush và error handling vào một nơi.

Shared lock có thể đơn giản hơn khi nhiều process cần ghi chung một log, nhưng làm tăng thời gian chờ và đòi hỏi mọi writer tuân thủ cùng protocol.

Per-writer segment giảm tranh chấp trên một tệp duy nhất. Đổi lại, hệ thống cần manifest, quy tắc đặt tên segment, thứ tự merge và cleanup.

Không có mô hình nào tự đảm bảo durability. Dù dùng single writer, vẫn cần framing, checksum, force và recovery.

## 6. Single-writer queue

Trong một JVM, các request có thể gửi payload vào BlockingQueue. Một writer thread lấy từng item, tạo frame và ghi nối tiếp.

~~~text
Request threads
   |    |    |
   v    v    v
+------------------+
| BlockingQueue    |
+------------------+
          |
          v
+------------------+
| Single writer    |
| assign sequence  |
| encode frame     |
| append + force   |
+------------------+
          |
          v
      append.log
~~~

Ưu điểm:

- Chỉ một luồng thao tác trên log.
- Thứ tự record được xác định tại writer.
- Không cần mỗi request tự lấy nhiều khóa.
- Có thể gom nhiều record thành một lần force.
- Dễ áp dụng backpressure khi queue đầy.

Cần quy định thời điểm request được xác nhận:

- Xác nhận khi record vào queue: chỉ xác nhận đã nhận yêu cầu, chưa bền vững.
- Xác nhận sau write: dữ liệu đã được chuyển cho channel nhưng chưa chắc đã bền vững sau mất điện.
- Xác nhận sau force: mức xác nhận mạnh hơn theo khả năng của provider và thiết bị.
- Xác nhận sau group commit: tất cả request trong batch được xác nhận sau khi batch đã force thành công.

Queue cần giới hạn dung lượng. Queue vô hạn có thể làm heap tăng liên tục khi tốc độ request lớn hơn tốc độ ghi. Khi queue đầy, ứng dụng phải block, reject hoặc áp dụng backpressure có giới hạn.

## 7. Khóa trong JVM và FileLock

Nếu nhiều process cùng ghi, một protocol thường có hai lớp khóa:

1. JVM lock để phối hợp các luồng trong cùng process.
2. FileLock trên một lock file ổn định để phối hợp các process.

Thứ tự acquire phải thống nhất. Ví dụ:

~~~text
JVM ReentrantLock
        |
        v
OS FileLock
        |
        v
Read current log size
        |
        v
Write complete frame
        |
        v
force(true)
        |
        v
Release FileLock
        |
        v
Release JVM lock
~~~

Mọi writer phải lấy khóa theo cùng thứ tự. Nếu một đường code lấy FileLock trước rồi chờ JVM lock, còn đường khác lấy JVM lock trước rồi chờ FileLock, hai lớp khóa có thể tạo deadlock.

FileLock thường mang tính advisory trên nhiều hệ điều hành: chỉ những process cùng tuân thủ giao thức mới phối hợp. Khả năng khóa và ngữ nghĩa trên network filesystem có thể khác local filesystem. Hãy kiểm thử trên môi trường triển khai.

## 8. Dùng lock file riêng

Có thể dùng một tệp khóa ổn định bên cạnh log:

~~~text
logs/
  events.log
  events.log.lock
~~~

Các writer khóa toàn bộ vùng của events.log.lock. Sau khi lấy được khóa, writer mở events.log, đọc kích thước hiện tại và ghi record.

Mọi process phải cấu hình cùng một đường dẫn lock chuẩn hóa. Hai đường dẫn khác nhau do symbolic link, mount alias hoặc cấu hình lệch có thể tạo ra hai lock file khác nhau dù cùng được cho là bảo vệ một log. Không để request tự chọn lock path.

Không nên xóa lock file sau khi unlock. Nếu process A vẫn giữ khóa trên file object cũ trong khi process B xóa rồi tạo file mới cùng tên, process C có thể khóa file object mới. Khi đó A và C tưởng rằng họ dùng cùng một lock path nhưng thực tế đang khóa hai đối tượng khác nhau.

Lock file cần tồn tại ổn định trong suốt vòng đời kho. Quyền thư mục phải ngăn tác nhân không tin cậy thay thế hoặc xóa nó.

## 9. FileLock không thay thế khóa trong JVM

FileLock có một số đặc tính quan trọng:

- Khóa gắn với vùng byte của file.
- Khóa có thể được giữ giữa các process theo hỗ trợ của hệ điều hành.
- Khóa thường được giải phóng khi channel đóng hoặc process kết thúc.
- Hai vùng khóa chồng lấn trong cùng JVM có thể gây OverlappingFileLockException thay vì làm luồng thứ hai chờ.
- Tính advisory/mandatory và hành vi trên filesystem phụ thuộc nền tảng.

Vì vậy, nếu nhiều thread trong cùng JVM cùng xin một vùng FileLock, cần một JVM lock dùng chung để xếp hàng trước. Nếu không, các thread có thể nhận OverlappingFileLockException.

Ví dụ mở lock channel:

~~~java
try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock ignored = lockChannel.lock()) {

    // Chỉ thực hiện append trong vùng khóa này.
}
~~~

Mọi process cần dùng đúng lock path và vùng khóa tương ứng. Nếu một writer ghi trực tiếp mà không lấy FileLock, giao thức không còn bảo vệ được log.

## 10. Định nghĩa ranh giới record bằng framing

Một append-only log không nên chỉ nối các chuỗi JSON hoặc dòng văn bản mà không có quy tắc phát hiện record bị cắt. Reader cần biết record bắt đầu ở đâu, payload dài bao nhiêu và làm sao phát hiện dữ liệu sai.

Một frame nhị phân có thể gồm:

~~~text
+----------+---------+------------+---------+-------------+
| Magic    | Version | Length     | Payload | CRC32C      |
| 4 bytes  | 2 bytes | 4 bytes    | N bytes | 4 bytes     |
+----------+---------+------------+---------+-------------+
~~~

Ý nghĩa:

- Magic nhận diện loại log và hỗ trợ phát hiện lệch vị trí.
- Version cho biết cách diễn giải header và payload.
- Length xác định chính xác số byte payload.
- Payload chứa record đã serialize.
- CRC32C phát hiện record bị cắt hoặc thay đổi ngoài dự kiến.

Định dạng phải quy định byte order, giới hạn payload tối đa, cách tính checksum và cách xử lý version không hỗ trợ. Không dựa vào charset mặc định của máy; nếu payload là text, mã hóa bằng UTF-8.

## 11. Tạo frame có CRC32C trong Java

Ví dụ sau tạo frame với header cố định và checksum CRC32C. CRC được tính trên magic, version, length và payload, không bao gồm trường CRC cuối cùng.

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.zip.CRC32C;

final class LogFrame {
    static final int MAGIC = 0x4A4C4F47;
    static final short VERSION = 1;
    static final int HEADER_BYTES = 10;
    static final int TRAILER_BYTES = 4;
    static final int MAX_PAYLOAD_BYTES = 16 * 1024 * 1024;

    static byte[] encode(byte[] payload) {
        if (payload == null) {
            throw new IllegalArgumentException("Payload không được null");
        }
        if (payload.length > MAX_PAYLOAD_BYTES) {
            throw new IllegalArgumentException("Payload vượt giới hạn");
        }

        int totalBytes = Math.addExact(
            HEADER_BYTES + TRAILER_BYTES,
            payload.length
        );

        ByteBuffer buffer = ByteBuffer.allocate(totalBytes)
            .order(ByteOrder.BIG_ENDIAN);

        buffer.putInt(MAGIC);
        buffer.putShort(VERSION);
        buffer.putInt(payload.length);
        buffer.put(payload);

        CRC32C crc = new CRC32C();
        crc.update(buffer.array(), 0, buffer.position());
        buffer.putInt((int) crc.getValue());

        return buffer.array();
    }

    private LogFrame() {
    }
}
~~~

CRC32C là checksum để phát hiện lỗi ngẫu nhiên, không phải chữ ký xác thực chống kẻ tấn công. Nếu cần chống sửa đổi có chủ đích, dùng HMAC hoặc chữ ký số với khóa được quản lý riêng.

Payload nên được serialize một cách xác định. Nếu hai lần serialize cùng một record tạo ra byte khác nhau do thứ tự field hoặc charset không ổn định, checksum vẫn đúng với từng lần ghi nhưng việc so sánh hoặc deduplicate sẽ khó hơn.

## 12. Ghi đầy đủ ByteBuffer

Không giả định một lần FileChannel.write tiêu thụ hết buffer. Hãy lặp đến khi buffer không còn byte:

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

Đối với file channel blocking, thao tác ghi thông thường sẽ tiến triển, nhưng vòng lặp vẫn cần xử lý partial write. Nếu không có tiến triển, báo lỗi để caller phục hồi thay vì lặp vô hạn.

Khi một record được ghi bằng nhiều lần write, khóa phải được giữ xuyên suốt tất cả lần write. Nếu nhả khóa sau khi ghi header rồi mới ghi payload, writer khác có thể chen frame vào giữa.

## 13. Ví dụ append có JVM lock và FileLock

Ví dụ dưới đây giả định mọi thread trong JVM dùng cùng một instance appender hoặc cùng một ReentrantLock được chia sẻ cho cùng log path. Các process khác dùng cùng lock file. Mỗi lần append tạo một frame hoàn chỉnh trước khi lấy khóa; frame trong ví dụ không mang sequence toàn cục.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class MultiProcessAppender {
    private final Path logPath;
    private final Path lockPath;
    private final ReentrantLock jvmLock;

    MultiProcessAppender(Path logPath, ReentrantLock sharedJvmLock) {
        this.logPath = logPath.toAbsolutePath().normalize();
        this.lockPath = this.logPath.resolveSibling(
            this.logPath.getFileName().toString() + ".lock"
        );
        this.jvmLock = sharedJvmLock;
    }

    void append(byte[] payload) throws IOException, InterruptedException {
        byte[] frame = LogFrame.encode(payload);
        Files.createDirectories(logPath.getParent());

        jvmLock.lockInterruptibly();
        try (FileChannel lockChannel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
             FileLock ignored = lockChannel.lock();
             FileChannel logChannel = FileChannel.open(
                    logPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE)) {

            // Recovery phải chạy dưới cùng khóa trước khi nối record mới.
            recoverTail(logChannel);
            logChannel.position(logChannel.size());
            writeFully(logChannel, ByteBuffer.wrap(frame));
            logChannel.force(true);
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

Điểm quan trọng của ví dụ:

- Frame được tạo trước khi lấy khóa vì nó chưa phụ thuộc sequence toàn cục.
- JVM lock được lấy trước FileLock để các thread trong cùng JVM xếp hàng.
- FileLock được giữ từ lúc đọc kích thước đến khi ghi xong và force.
- Vị trí cuối tệp được đọc sau khi đã lấy FileLock.
- Channel log không mở với TRUNCATE_EXISTING.
- Khóa được nhả trong mọi trường hợp nhờ try-with-resources và finally.

recoverTail là routine theo quy trình ở mục 19. Để đơn giản và an toàn, bản triển khai cơ sở có thể scan toàn bộ log dưới khóa trước mỗi append; cách này tốn thời gian tăng theo kích thước log. Hệ thống lớn nên chia segment hoặc dùng checkpoint tail đã xác minh để giới hạn phạm vi scan. Không bỏ qua recovery sau crash của một process khác chỉ vì process hiện tại chưa từng gặp IOException.

Đây là ví dụ nền tảng. Ứng dụng thật phải chạy recovery tail khi khởi động và sau lỗi ghi không chắc chắn trước khi cho phép append tiếp. Nếu log có sequence toàn cục, sequence phải được cấp dưới cùng khóa, dựa trên tail đã xác minh hoặc một giao thức commit tương đương.

Nếu nhiều instance appender trong cùng JVM dùng hai ReentrantLock riêng, FileLock có thể ném OverlappingFileLockException. Hãy inject cùng lock object theo log path hoặc dùng LockManager tập trung. Ví dụ cũng giả định lock file không bị xóa/thay thế và mọi writer đều tuân thủ protocol.

## 14. Vì sao phải đọc kích thước sau khi lấy khóa?

Nếu writer đọc size trước khi khóa, hai writer có thể cùng nhận một offset. Do đó, thứ tự phải là:

1. Lấy JVM lock.
2. Lấy FileLock.
3. Mở hoặc truy cập log.
4. Đọc size hiện tại.
5. Đặt position tại size.
6. Ghi hết frame.
7. Force nếu cần durability.
8. Nhả FileLock rồi JVM lock.

Không giữ một cached offset trong bộ nhớ rồi dùng cho mọi lần append nếu có nhiều process. Cached offset có thể đã lỗi thời do writer khác hoặc công cụ phục hồi thay đổi tệp.

Nếu sử dụng StandardOpenOption.APPEND cùng lock, vẫn cần hiểu hành vi append của provider. Dùng position(size) sau khi khóa làm quy trình rõ ràng, miễn là mọi writer đều tuân thủ cùng lock protocol.

## 15. Sequence và thứ tự commit

Sequence giúp reader phát hiện record trùng, mất hoặc đảo thứ tự. Nhưng sequence phải phản ánh thứ tự commit, không chỉ thứ tự request đến ứng dụng.

Nếu hai thread lấy sequence từ AtomicLong trước khi lấy FileLock, thread nhận sequence 10 có thể bị chậm, còn thread nhận sequence 11 ghi trước. Log khi đó có sequence không tăng dù cả hai record đều hợp lệ.

Nếu cần sequence toàn cục:

- Cấp sequence sau khi đã lấy tất cả khóa writer.
- Đọc sequence tiếp theo từ tail đã xác minh hoặc metadata bền vững có giao thức commit.
- Không dùng AtomicLong riêng trong từng process làm nguồn sequence toàn cục.
- Quy định cách xử lý overflow và sequence bị lặp sau restore.
- Nếu record bị ghi nhưng client chưa nhận ack, retry phải có operation ID để deduplicate.

Một sequence file riêng cũng cần transaction với log. Nếu tăng sequence file trước khi append rồi crash, có thể có gap. Nếu append trước rồi tăng sequence file và crash, lần sau có thể tái sử dụng sequence. Cần chọn một nguồn chân lý hoặc dùng manifest/generation có commit rõ ràng.

## 16. force và thời điểm xác nhận thành công

Ghi xong vào FileChannel không đồng nghĩa dữ liệu đã bền vững sau mất điện. FileChannel.force(true) yêu cầu provider đồng bộ nội dung và metadata của tệp theo khả năng nền tảng.

Với append-only log:

- Nếu chỉ cần best-effort, có thể force theo chu kỳ và chấp nhận mất một khoảng record khi crash.
- Nếu cần xác nhận durable cho từng record, force trước khi trả thành công.
- Nếu dùng group commit, chỉ xác nhận các record trong batch sau khi force batch hoàn tất.
- Giữ lock trong lúc ghi và force để writer khác không chen vào trước khi record trước đã đạt trạng thái commit theo protocol.

force(true) không phải bảo đảm portable cho mọi metadata thư mục, cache phần cứng hoặc network filesystem. Với tệp mới tạo, durability của entry thư mục có thể cần xử lý đặc thù nền tảng. Hãy định nghĩa durability contract theo hệ điều hành và filesystem thực tế.

## 17. Lỗi ghi và kết quả không chắc chắn

Giả sử writer đã ghi đủ frame nhưng force ném IOException. Caller không biết chắc record đã bền vững hay chưa. Tương tự, process có thể ghi thành công rồi chết trước khi gửi phản hồi cho request.

Đây là kết quả không chắc chắn (ambiguous outcome). Retry mù có thể tạo record trùng.

Cách xử lý:

- Mỗi thao tác nghiệp vụ có operation ID duy nhất.
- Reader hoặc recovery có thể phát hiện operation ID đã được commit.
- Retry dùng cùng operation ID để deduplicate.
- Nếu write/force lỗi, đánh dấu appender cần recovery trước lần append kế tiếp.
- Không tăng sequence trong bộ nhớ rồi tiếp tục mà không xác minh tail.
- Ghi nhận lỗi và trạng thái commit không chắc chắn để caller có thể truy vấn lại.

Exactly-once ở cấp nghiệp vụ cần idempotency hoặc deduplication. Append-only file đơn thuần không tự cung cấp exactly-once cho request từ client.

## 18. Record bị cắt ở cuối tệp

Crash có thể xảy ra sau khi header và một phần payload đã được ghi. Khi khởi động, reader thấy frame cuối chưa đủ byte.

Ví dụ:

~~~text
[FRAME-1 hợp lệ][FRAME-2 hợp lệ][HEADER-3][PAYLOAD-3 một phần]
~~~

Nếu length trong header cho biết frame 3 cần thêm byte nhưng EOF xuất hiện sớm, đây là tail không hoàn chỉnh. Recovery có thể truncate về offset bắt đầu frame 3 sau khi đã xác minh tất cả frame trước đó.

Không áp dụng cùng cách xử lý cho lỗi checksum ở giữa tệp. Checksum sai có thể là corruption, bit rot hoặc lỗi thiết bị. Tự động cắt bỏ từ đó có thể làm mất nhiều record hợp lệ phía sau.

## 19. Quy trình recovery dưới khóa độc quyền

Recovery cần dùng cùng protocol khóa với writer:

1. Lấy JVM lock.
2. Lấy FileLock độc quyền.
3. Quét log từ offset 0 hoặc từ checkpoint đã xác minh.
4. Kiểm tra magic, version, length và giới hạn payload.
5. Xác định frame cuối cùng hoàn chỉnh.
6. Nếu chỉ có tail thiếu byte, truncate về ranh giới frame cuối hợp lệ.
7. Gọi force(true) sau truncate.
8. Nếu checksum sai hoặc header không hợp lệ ở giữa log, dừng và chuyển sang quy trình điều tra/quarantine.
9. Cập nhật sequence/index từ dữ liệu đã xác minh.
10. Nhả khóa rồi mới cho writer mới hoạt động.

Không cho cleanup hoặc writer chạy song song với recovery. Nếu một writer append trong lúc recovery đang tính offset, kết quả truncate có thể xóa record mới.

### Phân loại lỗi

| Trạng thái | Hành động |
|---|---|
| EOF nằm giữa header cuối | Tail chưa hoàn chỉnh; truncate về đầu frame cuối |
| EOF nằm giữa payload/trailer cuối | Tail chưa hoàn chỉnh; truncate về đầu frame cuối |
| CRC32C sai ở frame cuối nhưng đủ chiều dài | Corruption hoặc torn data; giữ bằng chứng và xử lý theo chính sách |
| Magic/version sai ở bất kỳ vị trí nào | Dừng scan, không tự cắt bỏ phần sau |
| Length vượt giới hạn | Từ chối record và điều tra |
| Sequence trùng hoặc lùi | Phát hiện vi phạm protocol; không tự sắp xếp lại |
| Operation ID lặp | Deduplicate hoặc đánh dấu retry tùy quy tắc nghiệp vụ |

### Mã phục hồi phần đuôi chưa hoàn chỉnh

Ví dụ sau dùng định dạng LogFrame ở mục 11 và hàm readFully ở mục 20. Nó chỉ tự truncate khi EOF chứng minh frame cuối chưa đủ byte. Header sai hoặc CRC mismatch sẽ làm recovery dừng để giữ lại bằng chứng corruption.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.zip.CRC32C;

static void recoverTail(FileChannel channel) throws IOException {
    long size = channel.size();
    long offset = 0;

    while (offset < size) {
        long remaining = size - offset;

        if (remaining < LogFrame.HEADER_BYTES) {
            truncateTail(channel, offset);
            return;
        }

        ByteBuffer header = ByteBuffer.allocate(LogFrame.HEADER_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
        if (!readFully(channel, header, offset)) {
            truncateTail(channel, offset);
            return;
        }

        header.flip();
        int magic = header.getInt();
        short version = header.getShort();
        int payloadLength = header.getInt();

        if (magic != LogFrame.MAGIC
                || version != LogFrame.VERSION
                || payloadLength < 0
                || payloadLength > LogFrame.MAX_PAYLOAD_BYTES) {
            throw new IOException("Header log không hợp lệ tại offset " + offset);
        }

        long frameLength = (long) LogFrame.HEADER_BYTES
            + payloadLength + LogFrame.TRAILER_BYTES;

        if (remaining < frameLength) {
            truncateTail(channel, offset);
            return;
        }

        ByteBuffer frame = ByteBuffer.allocate((int) frameLength);
        if (!readFully(channel, frame, offset)) {
            truncateTail(channel, offset);
            return;
        }

        byte[] bytes = frame.array();
        CRC32C crc = new CRC32C();
        crc.update(bytes, 0, bytes.length - LogFrame.TRAILER_BYTES);

        int storedCrc = ByteBuffer.wrap(
                bytes,
                bytes.length - LogFrame.TRAILER_BYTES,
                LogFrame.TRAILER_BYTES)
            .order(ByteOrder.BIG_ENDIAN)
            .getInt();

        if (storedCrc != (int) crc.getValue()) {
            throw new IOException("CRC32C sai tại offset " + offset);
        }

        offset += frameLength;
    }
}

static void truncateTail(FileChannel channel, long validEnd)
        throws IOException {
    channel.truncate(validEnd);
    channel.force(true);
}
~~~

Hàm phải chạy khi đã giữ JVM lock và FileLock. Nó scan toàn bộ tệp nên phù hợp làm baseline dễ kiểm chứng; với log lớn, dùng segment hoặc checkpoint tail đã xác minh để tránh quét lại toàn bộ dữ liệu trước mỗi append. Không tự động truncate khi CRC sai, kể cả ở frame cuối, vì lỗi đó không chứng minh được nguyên nhân chỉ là crash giữa lần ghi.

## 20. Minh họa đọc frame theo offset

Reader cần dùng positional read hoặc quản lý một FileChannel riêng. Hàm sau đọc đủ byte tại một offset và trả false nếu EOF đến trước khi buffer đầy:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static boolean readFully(
        FileChannel channel,
        ByteBuffer buffer,
        long offset) throws IOException {

    long position = offset;

    while (buffer.hasRemaining()) {
        int read = channel.read(buffer, position);

        if (read < 0) {
            return false;
        }
        if (read == 0) {
            throw new IOException("Đọc log không tiến triển");
        }

        position += read;
    }

    return true;
}
~~~

Khi scan:

1. Đọc header cố định.
2. Parse length sau khi kiểm tra magic và version.
3. Từ chối length âm hoặc vượt MAX_PAYLOAD_BYTES.
4. Tính tổng frame length bằng phép toán an toàn.
5. Kiểm tra số byte còn lại trong tệp.
6. Đọc toàn frame và xác minh CRC.
7. Chỉ sau khi frame hợp lệ mới chuyển offset sang record kế tiếp.

Reader không nên cấp phát buffer theo length chưa được kiểm tra. Một length hỏng có thể khiến ứng dụng cấp phát bộ nhớ rất lớn.

## 21. Vì sao phải giữ khóa qua toàn bộ record?

Nếu writer chỉ khóa khi lấy offset rồi nhả khóa trước khi ghi xong, writer khác có thể ghi vào cùng vị trí hoặc xen vào giữa frame.

Nếu writer khóa riêng từng lần write, các lần write của hai record vẫn có thể xen kẽ. Vì vậy, khóa phải bao trùm:

- Xác định vị trí append.
- Cấp sequence nếu có.
- Ghi toàn bộ frame.
- Force theo durability contract.
- Cập nhật metadata commit cần thiết.

Nếu thời gian force quá dài, contention tăng. Khi đó, hãy cân nhắc single-writer queue hoặc group commit thay vì rút ngắn critical section theo cách làm mất tính nhất quán.

## 22. Group commit và throughput

Group commit gom nhiều record thành một batch:

1. Writer thread nhận một nhóm request.
2. Gán sequence theo thứ tự queue.
3. Encode từng frame.
4. Nối các frame vào một buffer hoặc ghi tuần tự.
5. Ghi toàn batch.
6. Gọi force một lần.
7. Hoàn tất tất cả future của batch.

Lợi ích là giảm số lần force và tăng throughput. Đổi lại, request đầu batch phải chờ thêm thời gian gom batch. Nếu process crash trước force, các record chưa được xác nhận có thể mất.

Cần quy định:

- Kích thước batch tối đa theo byte và record count.
- Thời gian gom batch tối đa.
- Queue capacity và backpressure.
- Cách xử lý lỗi giữa batch.
- Future nào được hoàn tất sau force.
- Recovery xử lý partial batch ở cuối tệp.

Không trả ack durable trước khi force của batch hoàn tất nếu API hứa dữ liệu đã bền vững.

## 23. Tách segment thay vì một tệp vô hạn

Khi log lớn, có thể chia thành segment:

~~~text
logs/
  segment-000001.log
  segment-000002.log
  segment-000003.log
  CURRENT
  writer.lock
~~~

Segment mới được tạo khi segment hiện tại đạt ngưỡng kích thước hoặc theo chính sách thời gian.

Ưu điểm:

- Recovery chỉ cần scan segment đang mở hoặc segment chưa sealed.
- Backup, archive và retention theo đơn vị nhỏ.
- Giới hạn kích thước file.
- Có thể tạo nhiều segment độc lập cho từng writer rồi merge.

Manifest hoặc CURRENT phải xác định segment nào đã sealed và segment nào đang active. Không chỉ chọn segment có tên lớn nhất nếu segment đó có thể được tạo nhưng chưa commit.

Khi xoay segment, cần một protocol để công bố segment mới và giữ segment cũ nhất quán. FileLock vẫn cần bao trùm thao tác thay đổi metadata segment nếu nhiều process cùng ghi.

## 24. Per-writer log và merge

Nếu một lock toàn cục gây bottleneck, có thể cho mỗi writer hoặc partition có segment riêng:

~~~text
logs/
  writer-A/
    segment-0001.log
  writer-B/
    segment-0001.log
  writer-C/
    segment-0001.log
~~~

Cách này giảm tranh chấp append. Tuy nhiên, thứ tự toàn cục giữa writer không còn tự nhiên.

Nếu cần thứ tự toàn cục, cần sequence được cấp từ một coordinator hoặc timestamp/causal metadata có quy tắc rõ. Timestamp đơn thuần không đảm bảo thứ tự commit do đồng hồ lệch và độ phân giải thời gian.

Nếu nghiệp vụ chỉ cần thứ tự trong từng partition, có thể giữ sequence cục bộ theo writer và merge theo partition khi đọc.

## 25. Kiểm soát lỗi và observability

Một hệ thống append nhiều writer cần đo:

- Số writer và số process đang hoạt động.
- Thời gian chờ JVM lock.
- Thời gian chờ FileLock.
- Thời gian ghi frame.
- Thời gian force.
- Số partial write hoặc lỗi I/O.
- Số lần recovery tail.
- Số byte bị truncate.
- Số checksum mismatch.
- Queue depth và số request bị backpressure.
- Số retry và duplicate operation ID.
- Kích thước log và segment.

Log chẩn đoán nên có process ID, thread name, operation ID, segment ID và offset. Không log payload nhạy cảm.

Nếu thời gian chờ FileLock tăng, có thể có writer giữ khóa quá lâu hoặc process bị treo. Nếu recovery tail xuất hiện thường xuyên, cần điều tra crash, lỗi thiết bị hoặc shutdown không đúng quy trình.

## 26. Kiểm thử nhiều writer

Kiểm thử phải chạy nhiều thread và, nếu protocol hỗ trợ, nhiều process. Sau khi hoàn tất, đọc toàn bộ log và xác minh:

- Tổng số record bằng số record đã xác nhận thành công.
- Mỗi frame có magic/version/length hợp lệ.
- CRC32C của từng frame khớp.
- Không có byte thừa giữa các frame.
- Sequence tăng theo protocol nếu có.
- Operation ID không bị nhân đôi ngoài chính sách.
- Payload sau decode bằng payload đã gửi.
- Không có record bị xen byte.

Một test chỉ kiểm tra số dòng hoặc kích thước file không đủ. Log có thể có đúng số byte nhưng record bị trộn.

## 27. Kiểm thử crash và recovery

Dùng fault injection để dừng writer ở các điểm:

| Điểm dừng | Kết quả cần kiểm tra |
|---|---|
| Trước khi lấy khóa | Không có byte mới |
| Sau khi lấy FileLock, trước write | Lock được giải phóng khi process chết |
| Sau một phần header | Recovery nhận diện tail thiếu |
| Sau header và một phần payload | Recovery truncate về đầu frame cuối |
| Sau payload, trước CRC | Frame chưa hoàn chỉnh |
| Sau toàn frame, trước force | Record có thể tồn tại nhưng durability chưa được xác nhận |
| Sau force, trước response | Retry phải deduplicate bằng operation ID |
| Trong group commit | Chỉ xác nhận những record thuộc batch đã force |
| Trong segment rotation | CURRENT/manifest phải chọn segment hợp lệ |
| Hai process cùng append | Không có frame xen kẽ nếu cả hai tuân thủ lock protocol |

Ngoài unit test, nên có integration test chạy hai process riêng biệt cùng ghi vào một thư mục tạm. Kiểm thử trên filesystem tương tự môi trường production, vì FileLock và force có thể có khác biệt nền tảng.

## 28. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Cho rằng APPEND luôn nguyên tử | Record có thể xen kẽ hoặc ghi dở | Dùng protocol writer và framing |
| Chỉ dùng synchronized trên một instance | Instance khác hoặc process khác vẫn ghi | Dùng shared lock hoặc single writer |
| Đọc size trước khi lấy khóa | Hai writer dùng cùng offset | Đọc size bên trong vùng khóa |
| Gọi write một lần rồi giả định đủ byte | Partial write làm frame thiếu | Lặp đến khi ByteBuffer hết |
| Nhả khóa giữa header và payload | Record bị writer khác chen vào | Giữ khóa qua toàn bộ frame |
| Dùng FileLock mà không có JVM lock | OverlappingFileLockException trong cùng JVM | Phối hợp JVM lock trước |
| Xóa lock file sau unlock | Các process có thể khóa hai file object khác nhau | Giữ lock file ổn định |
| Cấp sequence trước khi khóa | Sequence không phản ánh thứ tự commit | Cấp sequence trong vùng khóa |
| Retry sau IOException mà không deduplicate | Record trùng | Operation ID và recovery |
| Append tiếp sau tail hỏng | Reader mất đồng bộ framing | Recovery trước lần ghi tiếp |
| Truncate mọi CRC mismatch | Có thể xóa dữ liệu hợp lệ sau vùng hỏng | Chỉ tự sửa tail thiếu byte theo policy |
| Force mỗi record mà không đo | Throughput thấp | Đo và cân nhắc group commit |

## 29. Quy trình triển khai

Khi thiết kế append-only log có nhiều writer, hãy đi theo trình tự:

1. Xác định số process và thread có thể ghi cùng log.
2. Chọn single writer, shared lock hoặc per-writer segment.
3. Định nghĩa record framing với magic, version, length và checksum.
4. Quy định payload size tối đa và byte order.
5. Chuẩn hóa lock path và phạm vi FileLock.
6. Dùng JVM lock chung cho các thread trong cùng process.
7. Lấy FileLock trước khi đọc size hoặc cấp sequence.
8. Ghi hết frame trong một critical section.
9. Force theo durability contract trước khi trả ack durable.
10. Tạo operation ID để xử lý retry không chắc chắn.
11. Recovery tail dưới cùng protocol khóa trước khi append tiếp.
12. Không tự truncate corruption ở giữa log.
13. Đo contention, force latency và recovery.
14. Kiểm thử nhiều thread, nhiều process, crash và restore.
15. Nếu throughput không đạt, cân nhắc single-writer queue, group commit hoặc segment.

## Checklist thiết kế

Trước khi đưa append-only log vào vận hành, hãy xác nhận:

- Đã xác định tất cả writer trong JVM và process khác chưa?
- Mọi writer có dùng cùng một protocol không?
- APPEND có bị giả định sai là atomic record không?
- Frame có magic, version, length và checksum không?
- Length có giới hạn trước khi cấp phát bộ nhớ không?
- Writer có lặp write đến khi hết buffer không?
- Vị trí cuối tệp có được đọc sau khi lấy khóa không?
- JVM lock và FileLock có thứ tự acquire thống nhất không?
- Lock file có được giữ ổn định không?
- Sequence có được cấp trong vùng khóa không?
- force có hoàn tất trước ack durable không?
- IOException có làm appender yêu cầu recovery trước lần ghi tiếp không?
- Tail không hoàn chỉnh có được phân biệt với corruption giữa log không?
- Retry có operation ID để deduplicate không?
- Có kiểm thử nhiều process và crash trên filesystem mục tiêu không?
- Queue, group commit hoặc segment có giới hạn tài nguyên rõ ràng không?

## Kết luận

Append-only không có nghĩa là mỗi lần ghi tự động nguyên tử. Nhiều writer cần phối hợp để xác định vị trí, tránh xen kẽ byte, cấp sequence và thống nhất thời điểm commit. Trong một JVM, single-writer queue hoặc một lock object dùng chung thường là lựa chọn dễ kiểm soát. Khi nhiều process cùng ghi, cần thêm FileLock hoặc chuyển sang kiến trúc writer riêng.

Framing bằng magic, version, length và checksum giúp reader phát hiện record bị cắt hoặc sai. Writer phải ghi đầy đủ frame trong một vùng khóa, force theo durability contract và không append tiếp sau lỗi chưa được recovery. Kết hợp operation ID, tail recovery, kiểm thử nhiều process và quan sát lock/force latency sẽ giúp nhật ký nối tiếp giữ được tính toàn vẹn khi nhiều bên cùng ghi.

