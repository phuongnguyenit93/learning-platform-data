# Giới hạn số tệp mở và quản lý vòng đời kênh

Mỗi lần ứng dụng mở một tệp bằng `FileChannel`, `InputStream`, `DirectoryStream` hoặc API tương tự, hệ điều hành phải cấp một tài nguyên để process truy cập tệp. Trên Unix-like, tài nguyên thường được biểu diễn bằng file descriptor; trên Windows, Java làm việc với native handle. Những tài nguyên này có giới hạn. Nếu ứng dụng mở quá nhiều tệp cùng lúc hoặc quên đóng channel, thao tác mở mới có thể thất bại với lỗi như `Too many open files`.

Quản lý vòng đời kênh (channel lifecycle) là một phần của thiết kế hiệu năng và độ tin cậy. Mục tiêu không chỉ là gọi `close()`, mà còn là xác định ai sở hữu channel, thời gian channel cần tồn tại, số channel được phép mở đồng thời, cách xử lý khi tác vụ lỗi/hủy và cách quan sát mức sử dụng tài nguyên. Một giới hạn có kiểm soát giúp hệ thống duy trì headroom cho log, socket, pipe, thư viện và các tệp hệ thống khác.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ dữ liệu bền vững bằng Java `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích file descriptor/handle và giới hạn tài nguyên của process.
- Ước lượng ngân sách channel và dành headroom cho tài nguyên khác.
- Quản lý `FileChannel`, stream và directory stream bằng try-with-resources.
- Xác định ownership khi channel được bọc bởi stream hoặc reader.
- Tránh rò rỉ channel khi exception, cancellation hoặc xử lý lazy stream.
- Giới hạn số channel mở đồng thời bằng semaphore hoặc worker pool có giới hạn.
- Quyết định khi nào mở theo từng thao tác, giữ channel lâu dài hoặc dùng pool.
- Phối hợp truy cập đồng thời mà không chia sẻ mutable position thiếu kiểm soát.
- Theo dõi file descriptor/handle, phát hiện rò rỉ và xử lý lỗi mở tệp.
- Kiểm thử giới hạn, vòng đời và phục hồi tài nguyên.

## 1. Một channel đang mở tiêu thụ tài nguyên nào?

Khi gọi `FileChannel.open(path, ...)`, Java yêu cầu provider mở tệp. Provider và hệ điều hành tạo tài nguyên native để process đọc, ghi, khóa hoặc truy cập metadata của tệp. Channel là object Java đại diện cho tài nguyên đó.

Trên Linux và nhiều Unix-like, process có bảng file descriptor. Một descriptor có thể đại diện cho:

- Tệp thường.
- Directory.
- Socket mạng.
- Pipe hoặc FIFO.
- Một số thiết bị và tài nguyên kernel khác.

Do đó, giới hạn descriptor không chỉ dành cho tệp dữ liệu của module. Log file, socket, pipe, JAR, thư viện native và những thành phần khác cũng dùng tài nguyên trong ngân sách của process. Trên Windows, mô hình là handle thay vì descriptor POSIX; số handle của process cũng hữu hạn và có thể bao gồm nhiều loại kernel object.

Nếu ứng dụng mở tệp trong vòng lặp nhưng không đóng channel, số tài nguyên đang giữ có thể tăng theo số lần lặp. Khi chạm giới hạn, thao tác mới có thể thất bại dù ổ đĩa vẫn còn dung lượng.

## 2. Các giới hạn thường gặp

Trên Unix-like, cần phân biệt:

| Giới hạn | Phạm vi | Ý nghĩa |
|---|---|---|
| `RLIMIT_NOFILE` soft limit | Process | Mức descriptor tối đa process được phép dùng thông thường. |
| `RLIMIT_NOFILE` hard limit | Process/user policy | Trần mà soft limit có thể được nâng lên nếu quyền cho phép. |
| System-wide file table limit | Toàn hệ thống | Giới hạn tài nguyên file được kernel quản lý trên máy. |
| Container/service limit | Môi trường chạy | Giới hạn có thể khác shell đăng nhập hoặc máy host. |

Một số lỗi:

- `EMFILE`: process đã dùng hết descriptor được phép.
- `ENFILE`: bảng file toàn hệ thống đã hết tài nguyên.
- `Too many open files`: thông báo thường gặp khi mở tệp/socket vượt giới hạn.
- `AccessDeniedException`, sharing violation hoặc lỗi native khác: có thể do quyền hoặc chia sẻ file, không nhất thiết do hết descriptor.

Không giả định giới hạn của môi trường phát triển giống môi trường production. Service manager, container runtime, job scheduler và cấu hình OS có thể đặt limit riêng. Trên Windows, không diễn giải `RLIMIT_NOFILE` theo mô hình POSIX; cần theo dõi handle và lỗi chia sẻ file theo nền tảng.

## 3. Lập ngân sách channel

Không nên cho ứng dụng dùng hết giới hạn hệ điều hành. Cần dành phần dự phòng cho tài nguyên không thuộc workload đọc/ghi dữ liệu.

~~~text
OS/process open-resource limit
        |
        +-- logging and diagnostics
        +-- network sockets
        +-- pipes, JARs and libraries
        +-- temporary files and directory scans
        +-- database/other connectors
        +-- safety headroom
        |
        +-- maximum channels for file workload
~~~

Có thể ước lượng:

\[
F_{budget} = F_{limit} - F_{reserved} - F_{headroom}
\]

Trong đó:

- `F_limit`: giới hạn thực tế của process/runtime.
- `F_reserved`: tài nguyên dành cho log, socket, thư viện và tác vụ nền.
- `F_headroom`: khoảng an toàn cho biến động tải, thao tác tạm và lỗi cleanup.
- `F_budget`: ngân sách tối đa dành cho workload file được kiểm soát.

Không chọn một con số chung cho mọi hệ thống. Đo số tài nguyên nền khi ứng dụng khởi động, quan sát peak khi tải cao và chọn headroom theo mức biến động. Nếu một tác vụ cần mở đồng thời 500 tệp, phải xác minh cả giới hạn process, số channel khác và giới hạn storage provider trước khi chấp nhận thiết kế.

Ngân sách nên được chia theo loại workload hoặc service. Ví dụ, tác vụ import lớn không được chiếm hết channel khiến request đọc cấu hình hoặc ghi audit log không thể mở tệp. Có thể dành permit riêng cho hoạt động thiết yếu.

## 4. Quy tắc cơ bản: ai mở thì người đó đóng

Nguyên tắc ownership đơn giản nhất:

- Thành phần mở channel chịu trách nhiệm đóng channel.
- Nếu ownership được chuyển sang thành phần khác, phải ghi rõ việc chuyển giao.
- Thành phần chỉ mượn (borrow) channel không tự ý đóng nó.
- Không trả channel ra ngoài một helper nếu helper đã giải phóng permit hoặc đóng channel.
- Channel phải được đóng trên cả đường thành công lẫn đường exception.

Mẫu chuẩn:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

long readFirstLong(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        if (channel.size() < Long.BYTES) {
            throw new IOException("File is shorter than one long");
        }

        ByteBuffer buffer = ByteBuffer.allocate(Long.BYTES);
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new IOException("Unexpected end of file");
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
        }
        buffer.flip();
        return buffer.getLong();
    }
}
~~~

Try-with-resources gọi `close()` kể cả khi phần thân ném exception hoặc return sớm. Nếu cả thao tác đọc và close cùng thất bại, exception trong phần thân là exception chính, còn lỗi close được ghi nhận dưới dạng suppressed exception. Cơ chế này giữ lại thông tin lỗi cleanup thay vì làm mất lỗi gốc.

Không dựa vào garbage collector để đóng channel. Thời điểm object Java trở nên unreachable không phải thời điểm tài nguyên native được giải phóng theo hợp đồng mà ứng dụng có thể dựa vào.

## 5. Quản lý nhiều tài nguyên bằng try-with-resources

Nếu một thao tác cần source và target, khai báo cả hai trong cùng try-with-resources:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void copyBytes(Path source, Path target) throws IOException {
    try (FileChannel input = FileChannel.open(
                 source, StandardOpenOption.READ);
         FileChannel output = FileChannel.open(
                 target, StandardOpenOption.CREATE_NEW,
                 StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.allocate(64 * 1024);
        while (true) {
            int count = input.read(buffer);
            if (count < 0) {
                break;
            }
            if (count == 0) {
                throw new IOException("Read made no progress");
            }
            buffer.flip();
            while (buffer.hasRemaining()) {
                int written = output.write(buffer);
                if (written == 0) {
                    throw new IOException("Write made no progress");
                }
            }
            buffer.clear();
        }
        output.force(true);
    }
}
~~~

Ví dụ trên minh họa ownership và đóng hai channel. Code production cần xử lý trường hợp read trả 0 để tránh vòng lặp không tiến triển, kiểm tra source/target và xác định chính sách khi copy thất bại (xóa target tạm, giữ lại để recovery hay cách ly). Nếu cần publish file, ghi vào target tạm rồi thay thế nguyên tử theo protocol riêng.

Các resource được đóng theo thứ tự ngược với thứ tự khai báo. Trong ví dụ, output đóng trước input. Điều này hữu ích khi một resource phụ thuộc resource khác.

Không mở target trước khi đã xác minh target path và quyền sở hữu. Nếu target đã tồn tại, `CREATE_NEW` từ chối ghi đè; đây thường là lựa chọn an toàn cho file staging có tên duy nhất.

## 6. Stream và directory stream cũng giữ tài nguyên

Không chỉ `FileChannel` mới cần đóng. Những API sau trả về resource có thể giữ descriptor/handle:

- `Files.list(path)`.
- `Files.walk(path)`.
- `Files.find(path, ...)`.
- `Files.lines(path)`.
- `Files.newDirectoryStream(path)`.
- `Files.newInputStream(path)` và `Files.newOutputStream(path)`.
- `DirectoryStream`.
- `ZipFile` và các API đọc archive.
- `WatchService` và các watch key/resource liên quan.

Các stream của `Files.list`, `walk`, `find` và `lines` là lazy; việc tạo stream có thể mở tài nguyên, còn đọc dữ liệu diễn ra ở terminal operation. Luôn đóng stream trong cùng scope:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.stream.Stream;

long countDataFiles(Path directory) throws IOException {
    try (Stream<Path> paths = Files.list(directory)) {
        return paths.filter(Files::isRegularFile).count();
    }
}
~~~

Không viết:

~~~java
Stream<Path> paths = Files.list(directory);
return paths.filter(Files::isRegularFile);
~~~

Nếu trả stream cho caller, ownership đóng stream phải được chuyển giao rõ ràng. Caller bắt buộc đóng stream sau terminal operation. API nội bộ thường dễ an toàn hơn nếu tự thực hiện terminal operation bên trong helper.

Với directory tree:

~~~java
try (Stream<Path> paths = Files.walk(root)) {
    var iterator = paths.filter(Files::isRegularFile).iterator();
    while (iterator.hasNext()) {
        Path file = iterator.next();
        inspectOneFile(file); // Hàm này tự mở và đóng channel.
    }
}
~~~

Đừng dùng `parallelStream()` một cách tùy tiện trên hàng trăm nghìn path nếu mỗi task tự mở channel. Nó có thể tạo nhiều thao tác đồng thời, làm tăng descriptor usage và I/O contention. Dùng executor có giới hạn và ngân sách channel rõ ràng.

## 7. Stream wrapper và ownership của channel

Một resource có thể được bọc qua nhiều lớp:

~~~text
FileChannel
   |
   +-- Channels.newInputStream(channel)
          |
          +-- InputStreamReader
                 |
                 +-- BufferedReader
~~~

Khi đóng wrapper ngoài cùng, các wrapper bên trong thường được đóng theo chuỗi; với stream tạo bởi `Channels.newInputStream(channel)`, đóng stream sẽ đóng channel. Tránh đóng cùng resource từ nhiều owner không phối hợp.

Ví dụ:

~~~java
import java.nio.charset.StandardCharsets;

try (var reader = Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
    String line;
    while ((line = reader.readLine()) != null) {
        process(line);
    }
}
~~~

Ở đây `BufferedReader` sở hữu reader/stream bên dưới và đóng chúng khi kết thúc. Không cần mở thêm `FileChannel` riêng cho cùng thao tác đọc văn bản.

Nếu lấy channel từ một stream như `FileInputStream.getChannel()`, phải hiểu quan hệ vòng đời giữa stream và channel. Đóng một trong hai sẽ đóng resource nền; không tách chúng thành hai owner độc lập. Ưu tiên một điểm sở hữu và một try-with-resources rõ ràng.

## 8. Tránh mở một channel cho từng record

Một anti-pattern phổ biến:

~~~java
for (Path file : files) {
    try (FileChannel channel = FileChannel.open(file, StandardOpenOption.READ)) {
        readOneRecord(channel);
    }
}
~~~

Mẫu trên không rò rỉ tài nguyên nếu mọi channel được đóng đúng, nhưng tạo chi phí open/close lặp lại. Nếu một file chứa nhiều record, mở một channel rồi đọc nhiều record thường hiệu quả hơn:

~~~java
try (FileChannel channel = FileChannel.open(path, StandardOpenOption.READ)) {
    for (long index = 0; index < recordCount; index++) {
        readRecordAt(channel, index);
    }
}
~~~

Nếu mỗi record nằm trong một file riêng, có thể xử lý tuần tự hoặc dùng số worker giới hạn. Không cần giữ mọi channel mở cùng lúc chỉ vì danh sách path đã được tạo.

Việc tái sử dụng channel trong cùng một thao tác giúp giảm open/close overhead, nhưng phải chú ý vị trí hiện tại của channel. Nếu nhiều task dùng chung một channel, dùng positional read/write với offset rõ ràng hoặc serialize thao tác phụ thuộc position.

## 9. FileChannel có thể được dùng bởi nhiều thread không?

`FileChannel` được thiết kế an toàn cho truy cập đồng thời từ nhiều thread. Tuy nhiên, thao tác có sử dụng hoặc thay đổi vị trí hiện tại của channel được tuần tự hóa theo quy tắc API. Các thao tác positional như `read(buffer, position)` và `write(buffer, position)` không thay đổi channel position, phù hợp hơn cho các tác vụ độc lập.

Những giới hạn vẫn còn:

- `ByteBuffer` dùng chung không tự thread-safe.
- Hai writer cùng sửa một vùng byte vẫn cần khóa và protocol.
- Một thread đóng channel có thể làm thao tác của thread khác thất bại.
- File lock có semantics riêng; khóa chồng lấp trong cùng JVM có thể ném `OverlappingFileLockException`.
- Thread-safe không có nghĩa record update hay transaction nhiều file là atomic.

Nếu nhiều worker cần đọc các offset khác nhau:

1. Mở một channel dùng chung nếu lifetime và ownership rõ.
2. Mỗi worker có buffer riêng.
3. Dùng positional read với offset đã xác minh.
4. Không đóng channel đến khi mọi worker hoàn tất.
5. Nếu có writer, dùng immutable generation hoặc lock thích hợp.

Với một workload đơn giản, mỗi worker tự mở/đóng channel trong phạm vi tác vụ có thể dễ quản lý hơn; chỉ cần giới hạn số worker để không vượt ngân sách tài nguyên.

## 10. Giới hạn concurrency bằng Semaphore

Một semaphore có thể giới hạn số channel mà một nhóm tác vụ trong cùng JVM được phép mở đồng thời. Permit phải được lấy trước khi mở và chỉ trả sau khi channel đã đóng.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.Semaphore;

@FunctionalInterface
interface ChannelOperation {
    void apply(FileChannel channel) throws IOException;
}

final class BoundedFileAccess {
    private final Semaphore permits;

    BoundedFileAccess(int maxOpenChannels) {
        if (maxOpenChannels <= 0) {
            throw new IllegalArgumentException(
                    "maxOpenChannels must be positive");
        }
        this.permits = new Semaphore(maxOpenChannels, true);
    }

    void withReadChannel(Path path, ChannelOperation operation)
            throws IOException {
        try {
            permits.acquire();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException(
                    "Interrupted while waiting for a file channel", interrupted);
        }

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            operation.apply(channel);
        } finally {
            // Channel đã được đóng trước khi permit được trả.
            permits.release();
        }
    }
}
~~~

Ưu điểm:

- Số channel qua helper không vượt maxOpenChannels.
- Nếu `FileChannel.open()` thất bại, permit vẫn được trả.
- Nếu operation ném exception, try-with-resources vẫn đóng channel và finally trả permit.
- Fair semaphore có thể giảm tình trạng một số waiter bị bỏ đói, đổi lại có overhead điều phối.

Giới hạn quan trọng: semaphore này chỉ kiểm soát các channel được mở qua instance `BoundedFileAccess` trong một JVM. Nó không giới hạn channel do thư viện khác, instance khác hoặc process khác mở. Nếu có nhiều loại workload, dùng một resource coordinator chung hoặc chia ngân sách có chủ đích.

Không trả channel từ callback để caller giữ sau khi helper kết thúc. Khi đó permit đã được trả nhưng channel vẫn mở, làm mất tác dụng giới hạn. Nếu cần lease dài hạn, thiết kế một đối tượng lease sở hữu channel và permit, có `close()` idempotent và luôn trả permit sau khi channel đóng.

## 11. Giới hạn worker và hàng đợi

Semaphore giới hạn tài nguyên đang mở; executor giới hạn số task đang chạy. Nên kiểm soát cả hai:

~~~text
Input paths
    |
    v
Bounded work queue
    |
    v
Fixed worker pool
    |
    v
Channel permit
    |
    v
Open -> process -> close -> release permit
~~~

Nếu tạo một future cho mọi file trong một triệu file, dù chỉ có 8 worker, hàng triệu task vẫn có thể chiếm heap. Dùng producer/consumer với queue có capacity hoặc batch theo trang. Worker lấy một path, mở channel, xử lý, đóng rồi mới lấy path tiếp theo.

Không dùng `parallelStream()` mặc định làm cơ chế giới hạn file. Số worker của common ForkJoinPool không được thiết kế như ngân sách file descriptor của ứng dụng; các tác vụ blocking I/O có thể làm nghẽn pool.

Khi queue đầy, cần backpressure: producer chờ, giảm tốc hoặc từ chối tác vụ theo policy. Không tiếp tục nhận vô hạn công việc trong khi tài nguyên file đã bão hòa.

## 12. Có nên dùng channel pool?

Channel pool giữ một số channel đã mở để tái sử dụng. Pool có thể hữu ích khi cùng một tập file được truy cập lặp lại với tần suất cao và chi phí open/close đo được là đáng kể. Tuy nhiên, pool cũng giữ descriptor/handle lâu hơn và thêm trạng thái cần quản lý.

Trước khi dùng pool, so sánh:

| Cách | Ưu điểm | Rủi ro/chi phí |
|---|---|---|
| Open/close mỗi tác vụ | Ownership rõ, dễ cleanup, không giữ tài nguyên nhàn rỗi | Tốn chi phí open/close khi tần suất rất cao. |
| Một channel trong một thao tác/batch | Tái sử dụng trong phạm vi ngắn | Cần quản lý position và concurrency. |
| Pool giới hạn | Tái sử dụng channel cho file nóng | Giữ tài nguyên, eviction phức tạp, stale handle và ownership khó hơn. |
| Một channel toàn cục cho mọi file | Không phù hợp vì channel gắn với một file | Không thể đại diện nhiều path và dễ tạo điểm tranh chấp. |

Nếu dùng pool, tối thiểu cần:

- Giới hạn tổng số channel và số channel mỗi file.
- Có lease/borrow-return rõ ràng.
- Đóng channel khi eviction, shutdown hoặc phát hiện lỗi.
- Không trả channel đang được sử dụng cho borrower khác.
- Xác định behavior khi path bị thay thế hoặc file bị xóa.
- Quản lý timeout, idle expiration và retry.
- Không chia sẻ mutable position nếu không có đồng bộ.
- Đảm bảo lock và transaction lifetime không vượt quá lease.

### Stale handle khi file được thay thế

Trên Unix, một channel đang mở có thể tiếp tục trỏ đến file object cũ ngay cả khi path được atomic replace bằng file mới. Reader mở path sau đó có thể thấy file mới, trong khi channel trong pool vẫn đọc file cũ. Trên Windows, quy tắc sharing/deletion khác và thao tác thay thế có thể thất bại khi handle đang mở.

Vì vậy, pool cần gắn channel với file identity/generation, hoặc invalidate pool entry sau khi publish generation mới. Không chỉ dùng chuỗi path làm bằng chứng rằng channel đang trỏ đến nội dung hiện hành.

Đối với immutable generation, một lựa chọn đơn giản là pool theo generation và đóng toàn bộ channel của generation cũ sau khi mọi lease hoàn tất.

## 13. Channel pool và FileLock

`FileLock` gắn với channel và được OS/provider quản lý. Nếu channel đóng, lock liên quan được giải phóng theo lifecycle của channel. Vì vậy:

- Không trả channel về pool khi transaction vẫn đang giữ lock.
- Không đóng channel từ eviction thread khi borrower đang dùng lock.
- Không giữ lock lâu hơn cần thiết chỉ vì channel nằm trong pool.
- Dùng lock file ổn định riêng nếu protocol yêu cầu lock không phụ thuộc file data bị replace.
- Kết hợp khóa JVM với FileLock khi nhiều thread trong cùng JVM có thể yêu cầu vùng khóa chồng lấp.

FileLock thường là advisory và cần mọi writer/recovery tuân thủ. Nó không thay thế transaction journal, generation publication hay kiểm tra checksum.

## 14. MappedByteBuffer và vòng đời channel

Mapping có vòng đời khác với channel:

- Đóng `FileChannel` không bảo đảm `MappedByteBuffer` được unmap ngay.
- Mapping có thể tiếp tục giữ vùng address space và tham chiếu đến file backing.
- Trên một số nền tảng, mapping còn sống có thể ảnh hưởng khả năng xóa/replace file.
- `MappedByteBuffer` trong Java 11 không có `close()`/`unmap()` công khai portable.

Do đó, giới hạn số channel không đồng nghĩa giới hạn số mapping. Theo dõi cả mapping count, tổng mapped bytes và thời gian giữ reference. Không tạo mapping mới cho mọi record rồi giữ chúng trong cache không giới hạn.

Nếu dùng generation bất biến, reader nên pin generation trong suốt thao tác và garbage collector chỉ xóa generation khi không còn reader lease. Không truncate file đang được map.

## 15. AsynchronousFileChannel và tác vụ chưa hoàn tất

`AsynchronousFileChannel` cũng giữ tài nguyên file trong thời gian channel mở. Không đóng channel ngay sau khi submit I/O nếu operation vẫn cần hoàn tất.

Mẫu lifecycle:

1. Mở asynchronous channel.
2. Submit read/write operations.
3. Theo dõi `Future` hoặc completion handler.
4. Chờ hoặc xử lý cancellation theo policy.
5. Đóng channel sau khi các operation đã hoàn tất hoặc đã được xử lý theo semantics close.

Nếu đóng channel quá sớm, operation đang chờ có thể hoàn tất với lỗi như `AsynchronousCloseException`. Cancellation không có nghĩa mọi tác động đã biến mất ngay lập tức; cần xử lý callback/future và giải phóng buffer/permit đúng lúc.

Không cấp một permit cho tác vụ async rồi trả permit ngay sau khi submit. Permit phải theo lifetime thực của channel/operation, hoặc pool phải có lease quản lý đến completion.

## 16. Cancellation, timeout và shutdown

Khi tác vụ bị timeout hoặc ứng dụng shutdown:

- Ngừng nhận task mới.
- Đánh dấu queue để producer không tiếp tục đẩy vô hạn.
- Chờ worker hoàn tất trong khoảng thời gian có giới hạn.
- Hủy task còn chờ theo policy.
- Đóng channel do service sở hữu sau khi worker không còn dùng.
- Xử lý operation async còn outstanding.
- Trả permit đúng một lần.
- Ghi nhận channel không đóng được hoặc worker không dừng.

Không để shutdown hook đóng channel đang được worker sử dụng nếu code không có giao thức cancellation. Đóng channel có thể làm I/O khác thất bại. Một coordinator nên sở hữu lifecycle và chỉ đóng sau khi các borrower đã trả lease hoặc deadline shutdown đã kích hoạt policy cưỡng chế.

## 17. Xử lý lỗi mở và đóng tệp

Không phải mọi lỗi `IOException` đều là hết descriptor. Phân loại theo nguyên nhân:

| Dấu hiệu | Khả năng | Hướng xử lý |
|---|---|---|
| `Too many open files` / `EMFILE` | Hết descriptor của process | Kiểm tra leak, giảm concurrency, tăng limit theo policy. |
| `ENFILE` | Hết tài nguyên file toàn hệ thống | Kiểm tra tải toàn host và service khác; báo vận hành. |
| `AccessDeniedException` | Quyền hoặc sharing restriction | Kiểm tra ACL, owner, file sharing và trạng thái file. |
| `NoSuchFileException` | Path không còn tồn tại | Kiểm tra race, generation và manifest. |
| `FileSystemException` | Lỗi filesystem/provider cụ thể | Ghi reason, path tương đối và nguyên nhân native nếu có. |
| Lỗi khi close | Cleanup hoặc flush thất bại | Ghi nhận; không bỏ qua chỉ vì operation chính đã chạy xong. |

Khi mở thất bại do resource exhaustion, không retry vòng lặp nóng ngay lập tức. Retry liên tục có thể làm tăng tải và log noise. Giảm tốc, backoff có giới hạn, từ chối/queue tác vụ và cảnh báo khi usage vượt ngưỡng.

Không tự động tăng giới hạn OS từ ứng dụng. Việc đó thường thuộc cấu hình service/container/host và có thể cần quyền quản trị. Ứng dụng nên giới hạn concurrency dưới ngân sách đã được cấu hình.

## 18. Quan sát số channel và file handle

Theo dõi ít nhất:

- Số channel đang mở do ứng dụng quản lý.
- Số lease đang được mượn và số permit còn trống.
- Số lần open/close thành công và thất bại.
- Số lỗi resource exhaustion.
- Thời gian chờ permit và queue depth.
- Số channel sống lâu hơn ngưỡng dự kiến.
- Số mapping và tổng mapped bytes nếu có memory mapping.
- File descriptor/handle count của process từ hệ điều hành.

Số channel do ứng dụng đếm không nhất thiết bằng số descriptor của process: thư viện, socket, log và runtime cũng mở tài nguyên. So sánh app metrics với OS metrics để phát hiện phần chênh lệch.

### Công cụ trên Linux/Unix

Tùy môi trường:

~~~bash
ulimit -n
ls /proc/<pid>/fd | wc -l
lsof -p <pid>
~~~

`ulimit -n` trong shell hiện tại không nhất thiết là limit của service đang chạy; kiểm tra cấu hình service/container và thông tin process thực tế. `/proc/<pid>/fd` chỉ có trên Linux và quyền đọc có thể bị giới hạn. `lsof` có thể không được cài sẵn.

### Công cụ trên Windows

- Process Explorer có thể xem handle của process.
- Sysinternals `handle.exe` giúp tra cứu handle theo process hoặc tên file.
- Performance Monitor và công cụ vận hành có thể theo dõi handle count.

Handle count gồm nhiều loại object, không phải tất cả đều là file. Cần đối chiếu tên/loại handle khi điều tra.

## 19. Phát hiện resource leak

Các dấu hiệu:

- Open handle count tăng đều theo thời gian dù tải ổn định.
- Số channel được mượn cao hơn số tác vụ đang chạy.
- Mỗi lần chạy import/backup làm baseline descriptor tăng.
- Tệp cũ không thể xóa hoặc replace vì còn handle.
- Tác vụ mới bắt đầu thất bại sau một khoảng thời gian dài.
- Shutdown mất nhiều thời gian hoặc có channel chưa đóng.

Điều tra:

1. Ghi log resource ID/path tương đối khi open.
2. Ghi thời gian mở và owner/task ID.
3. Ghi thời điểm close hoặc lý do không close.
4. So sánh app counter với OS handle list.
5. Tìm các đường exception/cancellation bỏ qua cleanup.
6. Kiểm tra stream lazy chưa được đóng.
7. Kiểm tra pool entry không được eviction.
8. Kiểm tra mapping hoặc async operation có lifecycle riêng.

Trong production, tránh log mỗi lần open/close nếu volume lớn. Có thể dùng sampling, counter, histogram và cảnh báo khi resource sống quá lâu. Không ghi nội dung dữ liệu nhạy cảm vào log.

## 20. Batch processing để giảm số channel

Nếu cần quét hàng triệu file:

- Duyệt thư mục bằng `Files.walk` hoặc `DirectoryStream` trong scope được đóng.
- Xử lý một file hoặc một batch nhỏ tại một thời điểm.
- Mở channel trong worker, đọc metadata cần thiết rồi đóng.
- Dùng bounded queue và worker pool.
- Không lưu tất cả channel trong danh sách.
- Không tạo một future cho mỗi file nếu số lượng không bị giới hạn.
- Tách workload scan, backup và request latency-sensitive thành ngân sách riêng nếu cần.

Với nhiều record trong một file, giữ một channel trong suốt batch thay vì mở lại cho mỗi record. Với nhiều file nhỏ, mở/đóng từng file có thể hợp lý vì giữ tất cả channel không giúp ích nếu không truy cập chúng đồng thời.

## 21. Tối ưu open/close mà vẫn giữ giới hạn

Một số chiến lược:

### Reuse trong scope ngắn

Mở một channel cho một request hoặc một batch, thực hiện mọi thao tác liên quan, rồi đóng. Đây thường là lựa chọn cân bằng giữa overhead và ownership.

### Bounded channel pool

Chỉ dùng khi benchmark chứng minh open/close là nút thắt. Giới hạn pool và quản lý lease, eviction, file replacement, shutdown.

### Positional I/O

Dùng `read(buffer, position)`/`write(buffer, position)` để nhiều worker truy cập offset độc lập mà không tranh chấp channel position. Mỗi worker có buffer riêng.

### Sequential scan

Nếu đọc tuần tự, một channel và buffer tái sử dụng thường đủ. Không map hoặc mở lại file cho từng record nếu không có lợi ích đo được.

### Cache metadata, không cache channel vô hạn

Cache offset, record ID hoặc metadata có thể giảm số lần mở file. Cache channel giữ native resource; cần budget và eviction rõ.

## 22. Ví dụ: đọc nhiều file với worker pool có giới hạn

Đoạn mã sau minh họa producer duyệt path và một executor có số worker cố định. Mỗi worker mở/đóng channel trong tác vụ của mình:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.ThreadPoolExecutor;

void scanFiles(Iterable<Path> files) throws IOException {
    int workers = 8;
    ExecutorService executor = new ThreadPoolExecutor(
            workers, workers, 0L, TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.CallerRunsPolicy());

    try {
        for (Path path : files) {
            executor.execute(() -> {
                try (FileChannel channel = FileChannel.open(
                        path, StandardOpenOption.READ)) {
                    inspect(channel);
                } catch (IOException failure) {
                    reportFailure(path, failure);
                }
            });
        }
    } finally {
        executor.shutdown();
        try {
            if (!executor.awaitTermination(60, TimeUnit.SECONDS)) {
                executor.shutdownNow();
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    throw new IOException("File workers did not stop after cancellation");
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while stopping file workers",
                    interrupted);
        }
    }
}
~~~

Ví dụ trên giới hạn số worker và queue ở 256 task; khi queue đầy, `CallerRunsPolicy` chạy tác vụ ngay trên producer để tạo backpressure. Ngược lại, `Executors.newFixedThreadPool` dùng queue không giới hạn, nên không phù hợp để submit vô hạn task cho hàng triệu file. Production cũng cần xác định thời gian shutdown, cách xử lý task bị hủy và cách báo lỗi từng file.

Số worker phải được chọn theo ngân sách channel và đặc điểm I/O. Nếu mỗi task mở hai hoặc ba channel cùng lúc, giới hạn worker phải tính theo số channel tối đa mỗi task, không chỉ số thread.

## 23. Kiểm thử giới hạn và vòng đời

Kiểm thử nên chứng minh channel được đóng khi mọi đường đi kết thúc:

1. Tác vụ đọc thành công; open count quay về baseline.
2. Tệp không tồn tại; permit được trả sau khi open thất bại.
3. Operation ném exception; channel đóng và permit được trả.
4. Thread bị interrupt khi chờ permit; interrupt flag được giữ lại.
5. Queue đầy; producer chịu backpressure hoặc từ chối theo policy.
6. Worker bị cancel; channel được đóng khi task kết thúc theo protocol.
7. Directory stream/Files.walk bị exception; stream vẫn đóng.
8. Files.lines dừng sớm; stream được đóng.
9. Shutdown khi còn task; không để channel bị bỏ lại.
10. Pool eviction; channel chỉ đóng khi không còn borrower.
11. File được atomic replace; pool không trả stale channel cho generation mới.
12. Số channel peak không vượt ngân sách trong tải đồng thời.

Trong test tích hợp, có thể chạy workload lặp và quan sát OS descriptor/handle count trước, trong và sau. Tránh làm cạn tài nguyên trên máy dùng chung hoặc production; nếu cần test exhaustion, dùng process/container riêng với limit thấp và dữ liệu thử nghiệm.

## 24. Checklist review

Khi review code mở file, hãy hỏi:

- Channel/stream được mở ở đâu?
- Ai là owner và ai đóng?
- Mọi return/exception/cancel path có đóng không?
- Có stream lazy hoặc directory stream chưa đóng không?
- Có mở channel bên trong vòng lặp quá nhiều không?
- Có tạo task/future không giới hạn không?
- Có giới hạn số channel đồng thời và headroom không?
- Channel có được chia sẻ giữa thread không; nếu có, buffer/position/lock được quản lý ra sao?
- Có đóng channel trong khi async operation hoặc borrower còn chạy không?
- Mapping có bị nhầm với channel lifecycle không?
- Pool có giới hạn, lease và invalidation khi file replace không?
- Có metric và cảnh báo resource usage không?

## 25. Lỗi thường gặp

### Dựa vào garbage collector để đóng channel

Thời điểm cleanup không xác định. Dùng try-with-resources hoặc ownership/lease rõ ràng.

### Đóng stream quá muộn hoặc không đóng

`Files.list`, `walk`, `lines` có thể giữ tài nguyên. Đóng stream ngay sau terminal operation.

### Trả channel ra ngoài helper nhưng đã trả permit

Channel vẫn mở trong khi semaphore cho phép mở thêm. Không để channel thoát khỏi scope được quản lý hoặc chuyển cả channel và permit trong một lease.

### Dùng parallelStream cho hàng triệu file

Concurrency và queue không gắn với ngân sách descriptor. Dùng worker pool/queue có giới hạn.

### Giữ channel trong cache không giới hạn

Cache trở thành resource leak. Dùng pool bounded và eviction có close.

### Chia sẻ channel có mutable position giữa nhiều worker

Các thao tác có thể tranh chấp vị trí. Dùng positional I/O, buffer riêng và khóa khi ghi.

### Đóng channel khi tác vụ async chưa xong

Operation có thể thất bại hoặc callback chưa hoàn tất. Gắn lifecycle channel với completion.

### Chỉ đếm channel của ứng dụng

Socket, log và thư viện khác cũng dùng handle. Đối chiếu app metrics với OS metrics.

### Retry nóng khi đã hết tài nguyên

Mở lại ngay liên tục không giải quyết nguyên nhân. Backoff, backpressure, giảm concurrency và điều tra leak.

## 26. Quy trình triển khai

1. Đo giới hạn tài nguyên của process trong môi trường triển khai.
2. Đo baseline và peak descriptor/handle count khi workload chạy.
3. Dành ngân sách cho log, socket, thư viện, tác vụ nền và headroom.
4. Xác định ownership cho mọi `FileChannel`, stream và directory stream.
5. Dùng try-with-resources ở đúng scope; đóng lazy stream sau terminal operation.
6. Giảm open/close lặp lại bằng batch hoặc reuse trong scope ngắn.
7. Giới hạn concurrency bằng bounded worker pool, queue và semaphore.
8. Chỉ dùng channel pool khi có số liệu và có lease/eviction/invalidation.
9. Phối hợp channel, lock, async operation và mapping theo lifecycle riêng.
10. Ghi metric open/close/failure/lease/queue và cảnh báo gần ngưỡng.
11. Kiểm thử exception, cancellation, shutdown, file replacement và resource limit.
12. Xác minh số handle trở về baseline sau workload.

## Bài tập thực hành

Viết một chương trình Java quét thư mục dữ liệu có nhiều nghìn file. Dùng `Files.walk` trong try-with-resources và xử lý từng file bằng `FileChannel` trong try-with-resources. Đo thời gian scan và số channel peak. Sau đó tạo phiên bản dùng fixed worker pool và bounded queue; bảo đảm số channel mở đồng thời không vượt ngân sách đã cấu hình.

Tiếp theo, triển khai `BoundedFileAccess` dùng `Semaphore`. Kiểm thử khi `FileChannel.open` thất bại, operation ném exception và thread bị interrupt. Trong mọi trường hợp, permit phải được trả đúng một lần và channel phải đóng trước khi permit được giải phóng. Không cho callback trả channel ra ngoài helper.

Cuối cùng, cố ý tạo một phiên bản rò rỉ bằng cách không đóng `Files.list` hoặc `FileChannel`, chạy trong process thử nghiệm có resource limit thấp và quan sát lỗi. Sửa lại ownership, kiểm tra OS handle count trước/sau, rồi viết báo cáo về baseline, peak, headroom và concurrency an toàn. Thử thay thế một file khi channel cũ còn mở để quan sát sự khác biệt giữa filesystem/OS và xác định cách invalidate pool entry.
