# Phối hợp ánh xạ với thay đổi kích thước và thay thế tệp

Memory mapping cho phép chương trình truy cập nội dung tệp qua vùng địa chỉ bộ nhớ. Cách này hữu ích khi đọc record theo offset, quét segment lớn hoặc chia sẻ dữ liệu giữa nhiều tiến trình. Tuy nhiên, một mapping gắn với một vùng byte có kích thước xác định tại thời điểm tạo. Nó không tự mở rộng khi tệp lớn lên và không tự trở nên an toàn khi một tiến trình khác truncate hoặc thay thế tệp.

Nếu writer thay đổi kích thước trong lúc reader vẫn truy cập mapping, reader có thể đọc dữ liệu không nhất quán, truy cập vùng không còn thuộc tệp hoặc gặp hành vi phụ thuộc hệ điều hành. Nếu writer thay thế một pathname đang được map, tiến trình cũ và mới có thể nhìn thấy những đối tượng tệp khác nhau; một số nền tảng còn từ chối thao tác thay thế khi mapping vẫn mở.

Bài này trình bày cách phối hợp mapping với resize và replace trong Java. Nguyên tắc an toàn là xác định vòng đời mapping, ngăn resize khi còn người dùng, dùng generation file bất biến để thay thế dữ liệu đang hoạt động, publish một active pointer có kiểm soát và chỉ thu hồi generation cũ sau khi không còn reader tham chiếu. Bài cũng phân biệt hành vi của `MappedByteBuffer` trên Java 17 với `MemorySegment` và `Arena` trên Java 22 trở lên.

## 1. Mapping là một cửa sổ có kích thước cố định

Khi gọi `FileChannel.map(mode, offset, size)`, chương trình tạo một vùng ánh xạ cho đoạn byte bắt đầu tại `offset` với độ dài `size`. Vùng này không phải một đối tượng file có khả năng tự thay đổi kích thước.

Ví dụ:

~~~text
Tệp tại thời điểm map:  [------------------------------]  1 MiB
Mapping A:               [----------]                     offset 0, size 256 KiB
Mapping B:                          [----------]          offset 256 KiB

Sau khi tệp tăng lên 2 MiB:
Tệp:                     [------------------------------------------------------------]
Mapping A và B:          [----------] [----------]        vẫn giữ nguyên phạm vi cũ
Vùng mới:                                            [...] chưa nằm trong mapping cũ
~~~

Các điểm cần nhớ:

- Tăng kích thước tệp không làm mapping cũ có thêm capacity.
- Muốn truy cập vùng mới, phải tạo mapping mới cho vùng đó.
- Giảm kích thước tệp khi mapping cũ còn được sử dụng có thể làm truy cập vùng cuối trở nên không an toàn.
- Thay thế pathname không đảm bảo mapping đang tồn tại tự chuyển sang nội dung mới.
- Kích thước mapping phải nằm trong phạm vi file đã chuẩn bị; không dựa vào hành vi mở rộng ngầm của hệ điều hành.

Mapping cũng không phải transaction. Nó chỉ cung cấp cách truy cập byte; ứng dụng vẫn phải thiết kế lock, record framing, checksum và commit protocol.

## 2. Ba loại mapping trong Java NIO

`FileChannel.MapMode` có ba chế độ chính:

| Chế độ | Ý nghĩa | Có ghi ngược vào tệp? |
|---|---|---|
| `READ_ONLY` | Chỉ đọc vùng được map | Không |
| `READ_WRITE` | Đọc và sửa vùng được map | Có, theo semantics của mapping |
| `PRIVATE` | Copy-on-write; thay đổi là riêng cho mapping | Không ghi ngược vào tệp gốc |

`PRIVATE` phù hợp khi chương trình muốn sửa dữ liệu tạm trong bộ nhớ mà không làm thay đổi tệp. Không dùng nó cho cập nhật cần được tiến trình khác nhìn thấy hoặc cần tồn tại sau restart.

Để tạo `READ_WRITE` mapping, channel phải được mở với quyền ghi. Dù mapping cho phép ghi, điều đó không tự cấp quyền phối hợp với writer khác. Nếu nhiều tiến trình cùng sửa vùng byte, cần một giao thức đồng bộ riêng.

## 3. Vì sao resize và replace cần giao thức

Giả sử tệp `records.dat` đang được map bởi reader A:

1. Reader A map offset 0, length 1 MiB.
2. Writer B truncate tệp xuống 512 KiB.
3. Reader A tiếp tục truy cập offset 800 KiB.

Kết quả phụ thuộc nền tảng và filesystem. Trên một số hệ thống POSIX, truy cập trang mapping nằm sau EOF có thể gây lỗi truy cập bộ nhớ như `SIGBUS`. Trên Windows, thao tác thay đổi kích thước hoặc xóa/thay thế tệp có thể bị chặn khi còn mapping hoặc handle tương ứng. Java không cung cấp một bảo đảm portable rằng thao tác này luôn thành công hoặc mapping sẽ tự điều chỉnh.

Tình huống replace cũng có khác biệt:

- Trên hệ thống hỗ trợ rename thay thế inode, mapping cũ có thể tiếp tục tham chiếu đối tượng file cũ trong khi pathname trỏ tới file mới.
- Trên hệ thống khóa file chặt hơn, thao tác replace/delete có thể thất bại khi mapping còn mở.
- Một reader mở pathname sau replace có thể đọc generation mới, trong khi reader cũ vẫn đang dùng generation trước.

Vì thế, không dùng resize hoặc replace tại chỗ như một thao tác vô hại. Cần xác định reader nào đang giữ mapping, ai được phép thay đổi file và lúc nào generation cũ có thể bị thu hồi.

## 4. Không map vượt quá EOF

Trước khi map một vùng, hãy kiểm tra kích thước tệp và bảo đảm vùng yêu cầu nằm trong phạm vi đã chuẩn bị:

~~~java
long fileSize = channel.size();
long end = Math.addExact(offset, length);
if (offset < 0 || length < 0 || end > fileSize) {
    throw new IOException("Mapping range is outside the prepared file");
}
~~~

Đoạn kiểm tra cần dùng checked arithmetic để tránh overflow ở phép cộng offset và length. Nếu cần vùng lớn hơn, hãy mở rộng hoặc tạo tệp mới trước, force theo durability contract, rồi mới map.

Không dựa vào giả định rằng `FileChannel.map` sẽ tự mở rộng tệp nếu vùng map vượt EOF. Hành vi trong trường hợp đó không được quy định đủ để làm cơ sở cho một storage protocol portable.

## 5. Vòng đời mapping trên Java 17

Với Java 17, `FileChannel.map` trả về `MappedByteBuffer`:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static MappedByteBuffer mapReadOnly(Path path, long offset, long length)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        if (offset < 0 || length < 0
                || Math.addExact(offset, length) > channel.size()) {
            throw new IOException("Invalid mapping range");
        }
        return channel.map(FileChannel.MapMode.READ_ONLY, offset, length);
    } catch (ArithmeticException overflow) {
        throw new IOException("Mapping range overflow", overflow);
    }
}
~~~

Đóng `FileChannel` không đồng nghĩa mapping đã được unmap. `MappedByteBuffer` không có phương thức close/unmap portable để ứng dụng gọi một cách xác định trên mọi Java 17 runtime. Mapping thường được giải phóng khi buffer và các view liên quan không còn được tham chiếu và runtime thu hồi chúng.

Do không có unmap xác định, không nên thiết kế quy trình yêu cầu truncate hoặc replace ngay lập tức sau khi bỏ biến buffer. Việc gán `buffer = null` không chứng minh mapping đã được giải phóng. Cũng không nên dựa vào API nội bộ như `Unsafe` để ép unmap; cách đó không portable và có thể hỏng khi đổi JDK.

Nếu cần thay thế thường xuyên trên Java 17, ưu tiên tạo file generation mới và trì hoãn cleanup file cũ cho tới khi mapping được giải phóng theo vòng đời của ứng dụng và hệ điều hành. Trên Windows, cần đặc biệt thận trọng vì file cũ có thể chưa xóa/replace được khi mapping còn mở.

## 6. Vòng đời xác định với MemorySegment trên Java 22+

Từ Java 22, `FileChannel` có overload map trả về `MemorySegment` và nhận một `Arena`. Vòng đời của mapping gắn với arena; đóng arena làm segment hết hiệu lực và giải phóng tài nguyên mapping theo API:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

static void inspectMappedRegion(Path path, long offset, long length)
        throws IOException {
    try (Arena arena = Arena.ofShared();
         FileChannel channel = FileChannel.open(
             path, StandardOpenOption.READ)) {
        if (offset < 0 || length < 0
                || Math.addExact(offset, length) > channel.size()) {
            throw new IOException("Invalid mapping range");
        }

        MemorySegment mapped = channel.map(
            FileChannel.MapMode.READ_ONLY, offset, length, arena);

        long mappedSize = mapped.byteSize();
        // Đọc dữ liệu qua MemorySegment trong phạm vi arena còn mở.
        // Không để thread khác sử dụng mapped sau khi arena đóng.
    } catch (ArithmeticException overflow) {
        throw new IOException("Mapping range overflow", overflow);
    }
}
~~~

`Arena.ofShared()` cho phép segment được truy cập từ nhiều thread; điều đó không có nghĩa các thread tự động được đồng bộ khi cùng ghi dữ liệu. Caller vẫn phải bảo vệ dữ liệu bằng lock hoặc protocol phù hợp. Chỉ đóng arena sau khi mọi thread đã ngừng truy cập segment.

API Foreign Function & Memory cần JDK 22 trở lên. Nếu dự án chạy Java 17, không thể dùng ví dụ này mà không nâng JDK; khi đó phải quản lý mapping theo vòng đời buffer và tránh yêu cầu unmap tức thời.

## 7. MappedByteBuffer có giới hạn kích thước

`MappedByteBuffer` kế thừa `ByteBuffer`, nên capacity và vị trí truy cập được biểu diễn bằng số nguyên 32-bit. Trong các JDK trước Java 22, một mapping đơn lẻ bị giới hạn xấp xỉ 2 GiB. Với tệp lớn hơn:

- Chia tệp thành các cửa sổ mapping nhỏ.
- Dùng offset dạng `long` để chọn cửa sổ.
- Kiểm soát việc chuyển cửa sổ để không giữ quá nhiều mapping cùng lúc.
- Trên Java 22+, cân nhắc `MemorySegment` có kích thước dạng `long`, nhưng vẫn phải tính tới giới hạn address space và nền tảng.

Không giả định map một tệp nhiều chục GiB vào một `MappedByteBuffer` duy nhất.

## 8. Quy tắc trước khi giảm kích thước tệp

Truncate là thao tác có thể làm mất dữ liệu và làm mapping đang tồn tại trở nên không an toàn. Một protocol in-place tối thiểu cần:

1. Chặn writer mới và lấy exclusive lock.
2. Ngăn reader mới tạo mapping cho generation/file sắp thay đổi.
3. Chờ các reader đang giữ mapping kết thúc hoặc đóng lease.
4. Force những thay đổi cần giữ lại.
5. Đảm bảo không còn mapping nào truy cập vùng bị cắt.
6. Gọi truncate về kích thước mới.
7. Force file và directory metadata nếu yêu cầu durability cần điều đó.
8. Tạo mapping mới cho kích thước mới.
9. Mở lại quyền truy cập reader/writer.

Nếu không thể chứng minh tất cả mapping cũ đã được giải phóng, không truncate tại chỗ. Trên Java 17, việc thiếu unmap portable khiến điều kiện này khó bảo đảm trong cùng process. Hãy dùng file generation mới.

## 9. Quy tắc trước khi tăng kích thước tệp

Tăng kích thước thường ít rủi ro mất dữ liệu hơn truncate, nhưng vẫn cần phối hợp:

- Reader đang map vẫn chỉ thấy vùng cũ.
- Mapping mới phải được tạo cho phần mở rộng.
- Header/manifest phải được cập nhật để reader biết vùng nào đã được khởi tạo.
- Không công bố dung lượng mới trước khi các byte mới được chuẩn bị.
- Nếu writer và reader dùng chung file, cần lock để tránh đọc vùng mới trong lúc writer đang khởi tạo.

`FileChannel.truncate(newSize)` chỉ thu nhỏ tệp nếu kích thước hiện tại lớn hơn `newSize`; nó không phải API để mở rộng. Muốn mở rộng, writer thường ghi ít nhất một byte tại vị trí cuối mong muốn hoặc dùng cơ chế cấp phát phù hợp của hệ thống. Sau khi mở rộng, force file trước khi publish metadata cho phép reader truy cập vùng mới.

## 10. Ví dụ mở rộng hoặc thu nhỏ khi không còn mapping

Hàm sau chỉ được gọi khi caller đã bảo đảm không còn mapping hoặc reader lease nào dùng file:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void resizeUnmappedFile(Path path, long newSize)
        throws IOException {
    if (newSize < 0) {
        throw new IllegalArgumentException("newSize must not be negative");
    }

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        long oldSize = channel.size();
        if (newSize < oldSize) {
            channel.truncate(newSize);
        } else if (newSize > oldSize) {
            channel.position(newSize - 1);
            ByteBuffer lastByte = ByteBuffer.wrap(new byte[] { 0 });
            while (lastByte.hasRemaining()) {
                int written = channel.write(lastByte);
                if (written == 0) {
                    throw new IOException("File extension made no progress");
                }
            }
        }
        channel.force(true);
    }
}
~~~

Hàm này không tự lấy lock và không kiểm tra mapping ở các process khác; đó là precondition của caller. Ghi byte cuối có thể tạo khoảng dữ liệu sparse tùy filesystem. Nếu ứng dụng cần đảm bảo dung lượng đã được cấp phát vật lý, cần API hoặc adapter nền tảng riêng và phải kiểm thử trên filesystem mục tiêu.

Sau resize, không tái sử dụng mapping cũ cho vùng mới. Tạo mapping mới sau khi kiểm tra file size và header/manifest đã commit.

## 11. Không thay thế tệp đang map theo pathname cố định

Một quy trình safe replace thông thường ghi file tạm rồi atomic move lên pathname đích. Với file đang được map, có thêm vấn đề về vòng đời handle:

- Reader cũ có thể tiếp tục đọc mapping của file cũ.
- Reader mới mở pathname có thể nhận nội dung file mới.
- Trên một số nền tảng, rename/delete/replace có thể thất bại khi file đang map.
- Việc đổi pathname không tự đồng bộ trạng thái trong cache hoặc index của ứng dụng.

Do đó, không dùng cùng một pathname cố định làm identity duy nhất của nội dung. Hãy đặt mỗi phiên bản nội dung dưới một tên generation riêng, ví dụ:

~~~text
store/
  generations/
    data-000120.bin
    data-000121.bin
  CURRENT
  publish.lock
  leases/
    data-000120.lock
    data-000121.lock
~~~

Writer tạo `data-000121.bin` trong khi reader cũ tiếp tục map `data-000120.bin`. Sau khi file mới đã được ghi, force và xác minh, writer cập nhật `CURRENT` để reader mới chọn generation 121. File cũ được giữ lại cho tới khi mọi mapping cũ kết thúc.

## 12. Active pointer tạo một điểm publish

`CURRENT` có thể chứa generation ID và checksum manifest:

~~~text
generation=121
file=generations/data-000121.bin
manifestSha256=...
~~~

Reader thực hiện:

1. Đọc `CURRENT` đúng một lần cho một snapshot handle.
2. Parse generation và file ID; chỉ chấp nhận path tương đối theo grammar.
3. Lấy lease cho generation đã chọn.
4. Mở file generation và tạo mapping trong phạm vi file size.
5. Dùng cùng generation cho toàn bộ thao tác của reader.
6. Giữ lease cho tới khi mapping không còn được sử dụng.

Writer thực hiện:

1. Tạo generation mới bằng tên duy nhất.
2. Ghi và force nội dung file.
3. Kiểm tra checksum, length và record structure.
4. Ghi manifest mô tả generation mới.
5. Lấy publish lock và đọc lại CURRENT để kiểm tra base generation.
6. Ghi pointer tạm, force, atomic move sang CURRENT.
7. Đồng bộ directory metadata theo yêu cầu nền tảng.
8. Nhả publish lock; giữ generation cũ theo lease/retention.

Reader không được đọc CURRENT lại giữa chừng rồi mở một số segment của generation khác. Một snapshot handle phải gắn với đúng generation.

## 13. Ghi active pointer bằng safe replace

Ví dụ sau minh họa phần ghi pointer. Caller phải giữ exclusive publish lock và kiểm tra base generation trước khi gọi:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

@FunctionalInterface
interface DirectorySync {
    void sync(Path directory) throws IOException;
}

static void publishCurrent(
        Path storeRoot,
        Path pointerTemp,
        Path current,
        byte[] pointerBytes,
        DirectorySync directorySync) throws IOException {
    Path root = storeRoot.toAbsolutePath().normalize();
    Path target = current.toAbsolutePath().normalize();
    Path temp = pointerTemp.toAbsolutePath().normalize();

    if (!root.equals(target.getParent())
            || !root.equals(temp.getParent())) {
        throw new IOException("Pointer files must be directly inside store root");
    }

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Pointer write made no progress");
            }
        }
        channel.force(true);
    }

    Files.move(
        temp,
        target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);

    directorySync.sync(root);
}
~~~

Theo hợp đồng NIO, khi dùng `ATOMIC_MOVE`, các tùy chọn khác có thể bị bỏ qua; nếu target đã tồn tại, hành vi thay thế hay báo lỗi phụ thuộc provider. Vì `CURRENT` thường đã tồn tại, phải kiểm thử atomic replacement trên JDK, OS và filesystem triển khai. Nếu provider không hỗ trợ thay thế nguyên tử target hiện hữu, dùng adapter nền tảng đã được kiểm thử hoặc thiết kế pointer khác. Không fallback copy/delete rồi tuyên bố thao tác vẫn atomic.

`DirectorySync` là adapter nền tảng. Java NIO không cung cấp một cách đồng bộ thư mục portable cho mọi provider. Nếu yêu cầu durability qua mất điện bao gồm directory entry của CURRENT, phải triển khai và kiểm thử adapter theo OS/filesystem thực tế.

## 14. Phối hợp reader lease và thu hồi generation cũ

Chỉ publish generation mới không có nghĩa file cũ có thể xóa ngay. Một reader có thể vẫn đang giữ mapping của generation trước.

Một giao thức lease có thể dùng lock file ổn định cho từng generation:

- Reader lấy shared lease trước khi mở và map file generation.
- Reader giữ lease trong suốt thời gian mapping có thể được truy cập.
- Khi hoàn tất, reader đóng mapping resource theo khả năng JDK và nhả lease.
- Cleaner lấy exclusive lease; chỉ xóa generation khi lấy được khóa và generation không còn active hoặc được backup/job tham chiếu.

Để tránh race giữa đọc CURRENT và lấy lease, có thể dùng publish lock chung: reader lấy shared publish lock, đọc CURRENT và lấy generation lease, sau đó nhả publish lock. Cleaner/publisher lấy exclusive publish lock khi đổi pointer hoặc bắt đầu reclaim. Mọi thread trong JVM vẫn cần một khóa JVM tương ứng vì `FileLock` không thay thế đồng bộ giữa các thread trong cùng process.

Lease file phải ổn định, không được xóa rồi tạo lại khi kho đang hoạt động. Nếu process chết, OS giải phóng file lock; cleaner có thể tiếp tục. Nếu dùng lease bằng record/heartbeat thay cho OS lock, phải có quy tắc timeout và xử lý clock skew.

Trong cùng JVM, nhiều reader thread không nên tự mở nhiều shared `FileLock` chồng lấn trên cùng lease file; NIO có thể ném `OverlappingFileLockException`. Dùng một lease cấp process được quản lý bằng khóa JVM và reference count: thread đầu tiên lấy shared process lock, các thread sau tăng số tham chiếu, thread cuối cùng mới nhả lock. Cleaner chỉ lấy exclusive lock sau khi không còn lease trong process và không còn lease ở process khác.

## 15. Khóa khi resize tại chỗ

Nếu kiến trúc buộc phải resize cùng một file, cần khóa ổn định bảo vệ toàn bộ vòng đời thao tác:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant L as Resize lock
    participant R as Reader
    participant F as File
    W->>L: Lấy exclusive lock
    W->>R: Ngừng cấp mapping mới
    R->>L: Reader cũ nhả lease
    W->>F: Force dữ liệu cần giữ
    W->>F: Resize file
    W->>F: Force file metadata
    W->>F: Tạo mapping mới
    W->>L: Mở lại reader và nhả lock
~~~

Quy tắc:

- Lock phải được lấy trước khi kiểm tra số reader đang hoạt động.
- Không cho reader mới map trong thời gian resize.
- Không giữ lock chỉ trong lúc gọi truncate rồi nhả ngay; mapping cũ phải được xử lý trước.
- Tất cả process và tool truy cập file phải tuân thủ cùng protocol.
- Nếu không chứng minh được mọi mapping cũ đã kết thúc, dừng resize.

`FileLock` thường mang semantics advisory và phụ thuộc filesystem. Một process không tuân thủ lock vẫn có thể sửa tệp. Vì vậy, quyền truy cập file và quy ước vận hành cũng phải giới hạn writer.

## 16. Khóa trong JVM và giữa các process

Một lớp phối hợp thường cần cả khóa JVM và file lock:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

@FunctionalInterface
interface LockedAction {
    void run() throws IOException;
}

final class StoreGate {
    private final Path lockPath;
    private final ReentrantLock jvmLock = new ReentrantLock();

    StoreGate(Path lockPath) {
        this.lockPath = lockPath;
    }

    void withExclusiveLock(LockedAction action) throws IOException {
        jvmLock.lock();
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock lock = channel.lock()) {
            if (!lock.isValid() || lock.isShared()) {
                throw new IOException("Exclusive store lock unavailable");
            }
            action.run();
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

Mọi thread trong JVM phải dùng cùng một coordinator cho cùng lock key; nhiều instance riêng biệt có thể gặp `OverlappingFileLockException`. Với reader lease, cần một thiết kế shared lock tương ứng và kiểm thử provider. Không xóa hoặc thay thế lock file khi process khác có thể đang mở nó.

## 17. Force mapping và durability

Với `MappedByteBuffer`, `force()` yêu cầu ghi các thay đổi của mapping xuống thiết bị lưu trữ. Nó không biến một chuỗi cập nhật nhiều field thành transaction nguyên tử.

Phân biệt:

- `MappedByteBuffer.force()`: force các thay đổi qua mapping.
- `FileChannel.force(true)`: force nội dung và metadata của file qua channel.
- Directory sync: đồng bộ thay đổi directory entry như tạo, rename hoặc replace; cần adapter theo nền tảng.

Không mặc định một lệnh force duy nhất bảo vệ cả record, index, manifest và active pointer. Nếu crash consistency phụ thuộc thứ tự, phải force theo thứ tự protocol.

Ví dụ một record có payload và commit marker:

1. Ghi payload và checksum.
2. Force mapping/file.
3. Ghi commit marker hoặc sequence xác nhận record hoàn chỉnh.
4. Force lần nữa.
5. Chỉ sau đó mới cập nhật index/pointer theo protocol.

Trong hệ thống nhiều tệp, journal PREPARE/COMMIT hoặc generation immutable thường rõ ràng hơn việc tự xây transaction chỉ bằng các lần ghi mapped byte.

## 18. Đồng bộ giữa thread và process

Mapping không tự cung cấp transaction isolation. Khi nhiều thread hoặc process cùng đọc/ghi:

- Không dùng cùng một `ByteBuffer`/`MappedByteBuffer` từ nhiều thread mà không đồng bộ.
- Dùng JVM lock để bảo vệ truy cập trong process.
- Dùng `FileLock` hoặc coordinator để bảo vệ process khác.
- Xác định thứ tự lock cố định nếu một thao tác cần nhiều file.
- Dùng record revision, sequence, checksum hoặc seqlock-like protocol để phát hiện reader thấy record đang cập nhật.
- Không trộn mapped write với `FileChannel.write` hoặc writer khác mà không có cùng lock/protocol.

Visibility giữa mapping và các tiến trình khác còn chịu ảnh hưởng của memory mapping semantics và hệ điều hành. Nếu cần đảm bảo một reader không thấy record nửa cập nhật, dùng lock hoặc protocol record có commit marker; đừng dựa vào việc byte “thường xuất hiện ngay”.

## 19. Mapping và crash consistency của record

Một lần ghi qua mapping có thể được flush theo đơn vị trang và thứ tự không tương ứng với ranh giới record nghiệp vụ. Vì vậy:

- Không giả định một record nhiều byte được ghi nguyên tử.
- Không giả định payload và checksum được persist cùng lúc.
- Không giả định commit marker được persist sau payload chỉ vì chương trình gọi put theo thứ tự.
- Khi cần thứ tự bền vững, force ở các ranh giới protocol.
- Khi cần phục hồi transaction, dùng journal hoặc copy-on-write generation.

Một định dạng record nên có length, version, sequence và checksum. Reader bỏ qua record chưa commit hoặc record checksum sai theo recovery policy; không cố diễn giải byte tail như record hợp lệ.

## 20. Tạo generation mới thay cho resize/replace tại chỗ

Đây thường là chiến lược dễ kiểm chứng nhất:

1. Đọc generation hiện hành.
2. Tạo file generation mới với tên chưa từng dùng.
3. Ghi nội dung và kích thước mục tiêu.
4. Force file.
5. Map lại file mới để kiểm tra record/index hoặc chạy validator.
6. Ghi manifest và force.
7. Publish CURRENT bằng safe replace.
8. Giữ file cũ cho reader đang giữ lease.
9. Reclaim file cũ sau khi hết reader lease và retention.

Nếu file mới bị lỗi trước publish, CURRENT vẫn trỏ generation cũ. Nếu process chết sau COMMIT decision nhưng trước publish, recovery có thể hoàn tất publish theo journal. Nếu process chết sau publish, reader mới chọn generation mới trong khi reader cũ tiếp tục dùng mapping cũ theo lease.

## 21. Xử lý thay thế file trên các hệ điều hành

| Tình huống | Hành vi cần dự liệu |
|---|---|
| Linux/Unix, rename pathname đang map | Mapping cũ thường tiếp tục tham chiếu file object cũ; pathname có thể trỏ object mới |
| Windows, replace/delete file đang map | Có thể thất bại do handle hoặc mapping còn mở; không dựa vào replace thành công |
| Filesystem mạng | Lock, cache coherence, atomic move và force có thể có semantics khác local disk |
| Container/volume mount | Hành vi phụ thuộc filesystem bên dưới, không chỉ phụ thuộc container runtime |

Bảng này mô tả xu hướng phổ biến, không phải bảo đảm cho mọi provider. Phải kiểm thử trên hệ điều hành, JDK và filesystem triển khai. Không dựa vào khác biệt POSIX để xây một protocol chạy đồng nhất trên Windows.

## 22. Giới hạn và quản lý cửa sổ mapping

Với tệp lớn, chia thành các cửa sổ:

~~~text
File offset:
0                 64 MiB             128 MiB            192 MiB
|-----------------|------------------|------------------|
   Window 0            Window 1           Window 2
~~~

Một window manager cần:

- Tính offset và length bằng `long`, kiểm tra overflow.
- Chỉ map vùng nằm trong file size đã xác minh.
- Giới hạn số mapping đang mở để tránh cạn address space/native resources.
- Không evict window khi thread khác còn giữ view hoặc lease.
- Không resize file khi có window mapping tới file đó.
- Đóng Arena khi dùng MemorySegment; với MappedByteBuffer, hiểu rằng giải phóng phụ thuộc GC.

Nếu record băng qua ranh giới window, reader có thể cần hai window hoặc một buffer copy nhỏ. Đừng giả định mọi record luôn nằm gọn trong một mapping nếu format không bảo đảm điều đó.

## 23. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Truncate khi reader còn map | Reader có thể truy cập vùng sau EOF | Chặn reader, chờ lease và unmap xác định hoặc tạo generation mới |
| Map vượt EOF | Hành vi không được đảm bảo | Chuẩn bị kích thước trước khi map |
| Nghĩ mapping tự tăng theo file | Không đọc được vùng mới hoặc đọc sai phạm vi | Tạo mapping mới cho vùng mới |
| Đóng channel rồi nghĩ mapping đã đóng | Mapping vẫn còn sống | Quản lý đúng vòng đời buffer/arena |
| Dùng PRIVATE cho dữ liệu cần lưu | Thay đổi không ghi vào file gốc | Dùng READ_WRITE nếu cần persist |
| Replace pathname đang map | Khác biệt OS, lỗi replace hoặc reader chia thành hai generation | Dùng tên generation bất biến và active pointer |
| Xóa generation cũ ngay sau publish | Reader cũ mất file hoặc mapping | Dùng lease và retention |
| Gọi force rồi cho rằng transaction đã commit | Có thể chỉ một phần dữ liệu bền vững | Dùng journal/commit protocol và force đúng thứ tự |
| Chỉ dùng FileLock trong cùng JVM | Thread có thể gặp overlapping lock hoặc thiếu đồng bộ | Kết hợp JVM lock và process lock |
| Dùng API unmap nội bộ | Không portable, phụ thuộc JDK | Dùng MemorySegment/Arena hoặc trì hoãn cleanup |

## 24. Kiểm thử resize, replace và mapping lifecycle

Kiểm thử phải chạy trên filesystem thực tế hỗ trợ:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Reader map file, writer yêu cầu truncate | Writer chờ lease hoặc từ chối resize |
| Reader map generation cũ, writer publish generation mới | Reader cũ đọc generation cũ; reader mới đọc generation mới |
| Mapping cũ còn sống trên Windows | Cleanup generation cũ trì hoãn nếu replace/delete bị chặn |
| File tăng kích thước | Mapping cũ giữ capacity cũ; mapping mới bao phủ vùng mới |
| Map offset/length overflow | Bị từ chối trước khi map |
| Map vùng vượt EOF | Bị từ chối trước khi gọi map |
| Crash trong lúc ghi generation mới | CURRENT tiếp tục trỏ generation cũ |
| Crash sau publish pointer | Recovery xác minh CURRENT và manifest |
| Force thất bại | Không báo durability thành công |
| Reader chết bất thường | OS giải phóng file lock; cleaner có thể reclaim sau kiểm tra |
| Hai publisher cùng base generation | Chỉ một publisher thắng; bên còn lại recheck và dừng/rebase |
| Cleaner chạy cùng reader mở generation | Lease ngăn xóa khi mapping còn được dùng |
| Java 17 buffer còn tham chiếu | Không giả định unmap tức thời |
| Java 22 Arena đóng sau khi worker dừng | Segment hết hiệu lực; tài nguyên mapping được đóng theo scope |

Unit test cho offset/length và state machine không thay thế integration test cho atomic move, lock, unmap và force. Kill process chỉ kiểm tra process crash; muốn xác nhận power-loss durability cần test trên môi trường đại diện và có phương pháp kiểm chứng riêng.

## 25. Checklist trước khi resize hoặc replace

- Có biết JDK và API mapping đang dùng?
- Có xác định mapping nào còn sống và thread/process nào đang giữ?
- File size đã được chuẩn bị trước khi map?
- Offset + length có kiểm tra overflow và nằm trong EOF?
- Có chặn reader mới trước resize?
- Có đợi mọi lease cũ kết thúc trước truncate?
- Có hiểu Java 17 MappedByteBuffer không có unmap portable?
- Có dùng Arena để quản lý vòng đời MemorySegment trên JDK 22+?
- Có dùng generation file bất biến thay vì replace pathname đang map?
- Reader có đọc CURRENT một lần và giữ đúng generation?
- Generation cũ có được giữ tới khi mọi reader/backup/job hết tham chiếu?
- Có phối hợp JVM lock và process lock?
- Có force file, manifest và directory metadata theo durability contract?
- Có kiểm thử ATOMIC_MOVE target-existing trên provider thật?
- Có test riêng trên Windows, POSIX và filesystem mạng nếu hỗ trợ?

## Kết luận

Mapping là một cửa sổ byte có kích thước cố định và vòng đời riêng. Không truncate hoặc thay thế file đang map khi chưa phối hợp với mọi reader; không giả định mapping cũ tự mở rộng hoặc tự unmap khi channel đóng. Với Java 17, MappedByteBuffer không có unmap portable, nên file generation cũ có thể phải được giữ lại. Java 22+ cung cấp MemorySegment gắn với Arena để quản lý vòng đời xác định hơn. Khi có thể, hãy ghi generation mới dưới tên bất biến, force và validate nó, publish qua active pointer, giữ lease cho reader cũ rồi mới reclaim. Cách này tạo ranh giới rõ giữa nội dung cũ và mới, đồng thời giảm phụ thuộc vào khác biệt resize/rename giữa các hệ điều hành.
