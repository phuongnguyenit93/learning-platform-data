# Sử dụng FileLock với FileChannel

Khi nhiều tiến trình cùng truy cập một kho dữ liệu dạng tệp, khóa trong bộ nhớ của một JVM không đủ để phối hợp. Mỗi tiến trình có heap, monitor và đối tượng lock riêng. Java NIO cung cấp **FileLock** thông qua **FileChannel** để các tiến trình có thể phối hợp quyền truy cập vào một tệp hoặc một vùng byte của tệp, nếu filesystem và hệ điều hành hỗ trợ cơ chế khóa tương ứng.

FileLock hữu ích khi nhiều tiến trình cần tuần tự hóa thao tác đọc-sửa-ghi, cấp sequence, append record hoặc cập nhật manifest. Tuy nhiên, khóa không tự làm dữ liệu bền vững, không tạo transaction nhiều tệp và không thay thế khóa thread trong cùng JVM. Ứng dụng phải xác định tài nguyên được khóa, phạm vi byte, vòng đời channel và giao thức mà tất cả writer cùng tuân thủ.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, FileLock thường được kết hợp với tệp khóa ổn định, ghi tệp tạm, kiểm tra checksum, FileChannel.force và công bố phiên bản bằng move hoặc commit marker. Bài học này tập trung vào cách dùng FileLock đúng phạm vi và các giới hạn cần tính đến khi triển khai trên filesystem thực tế.

## 1. Vì sao cần khóa liên tiến trình?

Giả sử hai tiến trình Java cùng cập nhật một tệp trạng thái:

~~~text
Process A: đọc giá trị 10
Process B: đọc giá trị 10
Process A: tính giá trị 11
Process B: tính giá trị 11
Process A: ghi 11
Process B: ghi 11
~~~

Mỗi tiến trình có thể thực hiện I/O thành công, nhưng kết quả cuối cùng là 11 thay vì 12. Đây là lost update. Khóa như synchronized hoặc ReentrantLock trong Process A không có tác dụng với Process B vì hai tiến trình không chia sẻ cùng một JVM monitor hay đối tượng lock.

Các tình huống thường cần phối hợp liên tiến trình:

- Nhiều instance của ứng dụng cùng ghi một thư mục dữ liệu dùng chung.
- Một tiến trình nền cập nhật manifest trong khi tiến trình chính append record.
- Công cụ bảo trì hoặc tác vụ định kỳ cùng truy cập kho với ứng dụng đang chạy.
- Nhiều worker độc lập cần cấp sequence hoặc tạo segment không trùng tên.
- Các tiến trình cùng thực hiện retention, archive hoặc rebuild index.

FileLock cung cấp cơ chế để các tiến trình hợp tác về quyền truy cập. Mọi tiến trình tham gia phải dùng cùng lock file, cùng quy ước vùng khóa và cùng trình tự lấy khóa.

## 2. FileLock và FileChannel

FileLock là khóa trên một vùng của tệp. Java tạo khóa thông qua FileChannel:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void runExclusive(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        if (!lock.isValid()) {
            throw new IOException("FileLock không còn hợp lệ");
        }

        // Vùng tới hạn: thao tác trên tài nguyên được khóa.
    }
}
~~~

Ví dụ mở tệp khóa với CREATE, READ và WRITE. Nếu tệp chưa tồn tại, nó được tạo; sau đó channel yêu cầu khóa độc quyền trên toàn bộ tệp. Khi thoát khỏi try-with-resources, FileLock được release và channel được đóng.

Không cần ghi dữ liệu vào lock file để khóa có hiệu lực. Trạng thái khóa do hệ điều hành hoặc filesystem quản lý; sự tồn tại của tệp khóa trên đĩa không có nghĩa là hiện có tiến trình giữ khóa.

Tệp khóa cần có thư mục cha tồn tại và quyền truy cập phù hợp. Trong hệ thống thật, hãy chọn đường dẫn tuyệt đối từ storage root đã cấu hình, không để vị trí lock file phụ thuộc vào working directory.

## 3. Khóa độc quyền và khóa chia sẻ

FileLock có hai chế độ:

- **Exclusive lock:** chỉ một bên có thể giữ khóa trên vùng byte tương ứng. Đây là lựa chọn thông thường cho writer.
- **Shared lock:** nhiều bên có thể đồng thời giữ khóa chia sẻ trên cùng vùng; thường dùng cho reader khi writer lấy khóa độc quyền.

Khóa không tham số của FileChannel:

~~~java
FileLock lock = channel.lock();
~~~

tương đương yêu cầu khóa độc quyền toàn bộ tệp. Có thể chỉ định rõ vùng byte và chế độ:

~~~java
FileLock shared = channel.lock(0L, Long.MAX_VALUE, true);
FileLock exclusive = channel.lock(0L, Long.MAX_VALUE, false);
~~~

Tham số gồm:

| Tham số | Ý nghĩa |
|---|---|
| position | Offset byte bắt đầu vùng khóa, tính từ đầu tệp |
| size | Độ dài vùng khóa tính bằng byte |
| shared | true yêu cầu khóa chia sẻ; false yêu cầu khóa độc quyền |

Một yêu cầu khóa chia sẻ có thể được provider hoặc hệ điều hành chuyển thành khóa độc quyền nếu nền tảng không hỗ trợ shared lock. Dùng isShared() để kiểm tra loại khóa thực tế được cấp. Vì vậy, không được giả định rằng yêu cầu shared luôn cho phép nhiều reader chạy song song.

Để dùng shared lock, channel phải được mở để đọc. Trong ví dụ thực tế, mở READ và WRITE thường giúp tương thích rộng hơn với các thao tác khóa, nhưng quyền cần thiết vẫn phụ thuộc hệ điều hành và filesystem.

## 4. Khóa toàn bộ tệp hay khóa một vùng byte?

Khóa toàn bộ tệp phù hợp khi mọi thao tác ghi cần tuần tự hóa trên một tài nguyên logic:

~~~java
try (FileLock lock = channel.lock()) {
    // Một writer tại một thời điểm cho toàn bộ lock file.
}
~~~

Khóa vùng byte có thể hữu ích khi tệp chứa các vùng record độc lập:

~~~java
long recordOffset = 4096L;
long recordSize = 128L;

try (FileLock lock = channel.lock(recordOffset, recordSize, false)) {
    // Phối hợp truy cập vùng byte tương ứng.
}
~~~

Mọi tiến trình phải tính cùng offset và size theo cùng một định dạng. Nếu record có độ dài thay đổi, offset có thể thay đổi sau append hoặc compaction; khi đó cần index và giao thức cập nhật index nhất quán.

Khóa vùng byte không tự biết ranh giới record của ứng dụng. Nó chỉ khóa một dải byte. Nếu một thao tác cập nhật cần sửa header, payload và index ở nhiều vùng, khóa một vùng payload có thể không đủ. Khi chưa có mô hình phân vùng độc lập rõ ràng, khóa toàn bộ tài nguyên thường dễ kiểm soát hơn.

## 5. lock() và tryLock()

FileChannel cung cấp hai cách lấy khóa:

- **lock():** chờ cho đến khi lấy được khóa hoặc thao tác thất bại.
- **tryLock():** thử lấy khóa ngay; trả về null nếu vùng khóa đang bị một chương trình khác giữ.

Ví dụ dùng tryLock:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryRun(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException exception) {
            throw new IOException(
                    "JVM hiện tại đã có khóa chồng lấn trên tệp", exception);
        }

        if (lock == null) {
            return false;
        }

        try {
            // Thực hiện vùng tới hạn.
            return true;
        } finally {
            lock.release();
        }
    }
}
~~~

Khi khóa được một tiến trình khác giữ, tryLock thường trả null. Nếu vùng khóa chồng lấn với khóa đang được giữ hoặc đang được yêu cầu bởi một thread khác trong cùng JVM, Java có thể ném OverlappingFileLockException. Đây là lý do ứng dụng vẫn cần khóa nội bộ JVM bên cạnh FileLock.

Nếu cần timeout, có thể lặp tryLock đến deadline và dùng backoff có giới hạn. Phải kiểm tra interrupt và tránh vòng lặp bận liên tục vì nó tiêu thụ CPU. Không dùng thời gian chờ tùy ý như một bằng chứng rằng tiến trình giữ khóa đã chết.

## 6. FileLock không thay thế khóa thread trong cùng JVM

FileLock được quản lý ở phạm vi JVM và hệ điều hành; nó không phải công cụ đồng bộ thread tổng quát. Tài liệu Java cảnh báo rằng khóa tệp không phù hợp để điều khiển truy cập giữa nhiều thread trong cùng JVM.

Khi hai thread trong cùng JVM yêu cầu các vùng khóa chồng lấn, một thread có thể nhận OverlappingFileLockException thay vì chờ theo cách của ReentrantLock. Vì vậy, mô hình thông thường có hai tầng:

1. Dùng synchronized hoặc ReentrantLock dùng chung để tuần tự hóa thread trong JVM.
2. Sau khi có khóa nội bộ, dùng FileLock để phối hợp với tiến trình khác.

Mọi thành phần trong cùng JVM phải dùng cùng đối tượng khóa nội bộ cho cùng lock file. Nếu mỗi repository tạo ReentrantLock riêng, chúng vẫn có thể tranh chấp FileLock và ném OverlappingFileLockException.

Ví dụ:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.concurrent.locks.Lock;

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}

final class InterprocessGuard {
    private final Path lockFile;
    private final Lock jvmLock;

    InterprocessGuard(Path lockFile, Lock sharedJvmLock) {
        if (lockFile == null || !lockFile.isAbsolute()) {
            throw new IllegalArgumentException("lockFile phải tuyệt đối");
        }
        this.lockFile = lockFile.normalize();
        this.jvmLock = Objects.requireNonNull(sharedJvmLock);
    }

    void withExclusiveLock(IOAction action) throws IOException {
        Objects.requireNonNull(action);
        Path parent = lockFile.getParent();
        if (parent == null) {
            throw new IOException("Lock file không có thư mục cha");
        }
        Files.createDirectories(parent);

        jvmLock.lock();
        try (FileChannel channel = FileChannel.open(
                lockFile,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock fileLock = channel.lock()) {

            if (!fileLock.isValid()) {
                throw new IOException("Không lấy được FileLock hợp lệ");
            }
            action.run();
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

Mọi InterprocessGuard bảo vệ cùng một lock file trong JVM phải nhận cùng một sharedJvmLock. Ví dụ dùng Lock được inject để thể hiện yêu cầu chia sẻ; ứng dụng có thể quản lý lock theo tài nguyên trong một registry. Registry cần có chính sách vòng đời để không giữ vô hạn một lock object cho mọi đường dẫn từng xuất hiện.

## 7. Dùng lock file riêng, ổn định

Một lỗi thiết kế nguy hiểm là khóa trực tiếp tệp dữ liệu rồi thay thế tệp đó bằng atomic move:

~~~text
Process A mở state.dat và khóa đối tượng tệp hiện tại
Process B ghi state.tmp rồi move thay state.dat
Process C mở state.dat mới và lấy khóa trên đối tượng tệp mới
~~~

Khóa của Process A gắn với đối tượng tệp mà nó đã mở. Khi tên state.dat được thay bằng một đối tượng khác, Process C có thể đang khóa đối tượng mới trong khi Process A vẫn giữ khóa trên đối tượng cũ. Hai tiến trình tưởng đang khóa cùng một đường dẫn nhưng thực tế có thể khóa hai đối tượng khác nhau.

Giải pháp thường dùng là một lock file riêng, ổn định và không bị thay thế:

~~~text
store/
  state.dat
  state.lock
~~~

Writer luôn khóa state.lock, sau đó đọc hoặc thay thế state.dat. Lock file không bị rename, truncate hoặc xóa trong hoạt động bình thường. Việc thay thế state.dat không thay đổi đối tượng được dùng để phối hợp khóa.

Không xóa lock file ngay sau khi nhả khóa. Nếu Process A vẫn giữ handle đến file object cũ trong khi Process B xóa tên và Process C tạo lại cùng tên, các tiến trình có thể khóa hai đối tượng khác nhau. Lock file có thể tồn tại lâu dài và có kích thước bằng 0; sự tồn tại của nó không phải trạng thái khóa.

## 8. Khóa phải bao trùm toàn bộ thao tác logic

Với thao tác read-modify-write, chỉ khóa lệnh ghi cuối là không đủ. Khóa phải bao trùm:

1. Đọc phiên bản đã commit.
2. Xác minh checksum và version nếu có.
3. Tính trạng thái mới.
4. Tạo tệp tạm hoặc record mới.
5. Ghi đủ dữ liệu và xác minh.
6. Force nội dung nếu durability policy yêu cầu.
7. Công bố bằng move, manifest hoặc commit marker.
8. Đồng bộ directory entry nếu nền tảng hỗ trợ và policy yêu cầu.

Nếu nhả khóa sau khi đọc nhưng trước khi công bố, writer khác có thể thay đổi dữ liệu nền. Writer đầu tiên sau đó có thể ghi đè cập nhật mới hơn.

FileLock chỉ phối hợp những tiến trình cùng tuân theo giao thức. Nếu một chương trình khác ghi trực tiếp vào tệp mà không lấy khóa, FileLock không nhất thiết ngăn được chương trình đó.

## 9. Ví dụ: khóa rồi thay thế tệp dữ liệu

Ví dụ dưới đây thể hiện cấu trúc phối hợp: khóa JVM dùng chung, lấy FileLock trên lock file ổn định, ghi tệp tạm và công bố. Hàm publish được tách riêng để có thể áp dụng chính sách atomic move, force file và directory sync của kho:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Objects;
import java.util.concurrent.locks.ReentrantLock;

@FunctionalInterface
interface StatePublisher {
    void publish(Path target, byte[] bytes) throws IOException;
}

final class StateRepository {
    private final Path lockPath;
    private final Path dataPath;
    private final ReentrantLock jvmLock;
    private final StatePublisher publisher;

    StateRepository(
            Path lockPath,
            Path dataPath,
            ReentrantLock sharedLock,
            StatePublisher publisher) {
        if (!lockPath.isAbsolute() || !dataPath.isAbsolute()) {
            throw new IllegalArgumentException("Các đường dẫn phải tuyệt đối");
        }
        this.lockPath = lockPath.normalize();
        this.dataPath = dataPath.normalize();
        this.jvmLock = Objects.requireNonNull(sharedLock);
        this.publisher = Objects.requireNonNull(publisher);
    }

    void update(byte[] newState) throws IOException {
        jvmLock.lock();
        try {
            Path parent = lockPath.getParent();
            if (parent == null) {
                throw new IOException("Lock path không có thư mục cha");
            }
            Files.createDirectories(parent);

            try (FileChannel channel = FileChannel.open(
                    lockPath,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.READ,
                    StandardOpenOption.WRITE);
                 FileLock lock = channel.lock()) {

                if (!lock.isValid()) {
                    throw new IOException("FileLock không hợp lệ");
                }

                // Đọc trạng thái hiện tại, kiểm tra và tính trạng thái mới
                // trong vùng khóa nếu đây là thao tác read-modify-write.
                publisher.publish(dataPath, newState);
            }
        } finally {
            jvmLock.unlock();
        }
    }

}
~~~

StatePublisher là điểm tích hợp với publisher của kho. Implementation được inject phải thực hiện giao thức temp -> write -> verify -> force -> publish theo durability policy và filesystem mục tiêu. Tách publisher giúp ví dụ khóa tập trung vào phối hợp tiến trình, đồng thời không giả vờ rằng FileLock tự thực hiện ghi bền vững.

Ví dụ cũng giả định các instance của StateRepository cùng tài nguyên được truyền chung một ReentrantLock. Nếu mỗi instance nhận lock riêng, tầng FileLock có thể ném OverlappingFileLockException khi hai thread trong cùng JVM tranh khóa.

## 10. Khóa chia sẻ cho reader

Nếu reader cần đọc một tệp trong lúc writer cập nhật tại chỗ, có thể dùng shared lock cho reader và exclusive lock cho writer, nếu filesystem hỗ trợ semantics đó:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readUnderSharedLock(Path lockPath, Path dataPath) throws IOException {
    try (FileChannel lockChannel = FileChannel.open(
            lockPath,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock(0L, Long.MAX_VALUE, true)) {

        if (!lock.isValid()) {
            throw new IOException("Shared lock không hợp lệ");
        }
        return java.nio.file.Files.readAllBytes(dataPath);
    }
}
~~~

Trong thực tế, lock file phải được tạo trước hoặc mở với CREATE, và mọi writer phải lấy exclusive lock trên cùng vùng byte. Ví dụ minh họa shared lock; nếu provider chuyển yêu cầu shared thành exclusive, reader sẽ bị tuần tự hóa. Có thể kiểm tra lock.isShared() để quan sát loại khóa thực tế.

Nếu writer dùng generation bất biến và atomic publication, reader có thể không cần khóa dài: nó đọc manifest/generation đã công bố rồi mở một tệp bất biến. Tuy nhiên, phải có cơ chế giữ generation cũ trong khi reader đang dùng; nếu garbage collector xóa nó quá sớm, reader có thể thất bại. Với nhiều tệp cần đọc nhất quán cùng nhau, reader vẫn cần snapshot hoặc giao thức khóa phù hợp.

## 11. FileLock và khóa theo vùng byte

Một file lock có thể bảo vệ một vùng byte, không nhất thiết toàn bộ tệp. Ví dụ các tiến trình dùng vùng 0-63 cho header và các vùng khác nhau cho record:

~~~java
try (FileLock lock = channel.lock(1024L, 256L, false)) {
    // Vùng byte [1024, 1280) được khóa theo quy tắc của provider.
}
~~~

Hãy thống nhất quy ước offset và size giữa tất cả tiến trình. Vùng khóa thường được hiểu theo khoảng bắt đầu tại position và có độ dài size; không được tự diễn giải thành số record nếu record có kích thước thay đổi.

Khóa vùng byte có thể tăng concurrency khi các vùng thực sự độc lập. Nhưng nó làm giao thức phức tạp hơn:

- Cập nhật một record có thể đồng thời cần cập nhật header hoặc index.
- Hai record có thể chia sẻ một block metadata.
- Compaction có thể di chuyển mọi offset.
- Tệp có thể thay thế nguyên tử làm thay đổi đối tượng mà khóa đang gắn vào.

Nếu không thể chứng minh hai vùng cập nhật độc lập, dùng khóa toàn bộ lock file sẽ an toàn và dễ kiểm tra hơn.

## 12. FileLock có phải khóa bắt buộc không?

Hành vi khóa phụ thuộc hệ điều hành và filesystem. Trên nhiều hệ POSIX, file lock mang tính advisory: chương trình khác vẫn có thể đọc hoặc ghi nếu nó không tự kiểm tra và tuân theo khóa. Một số hệ thống có semantics khác. Vì vậy, không nên xem FileLock như một bức tường bảo vệ mọi truy cập tệp.

Mọi thành phần có quyền ghi vào kho phải dùng cùng giao thức:

- Ứng dụng chính.
- Worker hoặc scheduler.
- Công cụ migration và repair.
- Script quản trị.
- Các phiên bản ứng dụng cùng chạy trong lúc rolling deployment.

Nếu một công cụ ngoài ứng dụng ghi trực tiếp vào file mà không lấy lock, FileLock có thể không ngăn được hành vi đó. Khi cần bảo vệ trước tác nhân không hợp tác, cần kiểm soát quyền filesystem, cô lập thư mục, chỉ cho một service sở hữu dữ liệu hoặc dùng storage engine phù hợp hơn.

## 13. FileLock không thay thế durability

FileLock chỉ phối hợp quyền truy cập trong khoảng thời gian khóa được giữ. Nó không tự bảo đảm byte đã được ghi xuống thiết bị.

| Cơ chế | Trách nhiệm |
|---|---|
| ReentrantLock / synchronized | Phối hợp thread trong cùng JVM |
| FileLock | Phối hợp tiến trình cùng tuân thủ giao thức trên file/range |
| FileChannel.force(true) | Yêu cầu đồng bộ nội dung và metadata của tệp |
| ATOMIC_MOVE | Yêu cầu một thao tác move nguyên tử nếu provider hỗ trợ |
| Directory sync theo nền tảng | Yêu cầu đồng bộ thay đổi namespace khi cần |
| Checksum | Phát hiện dữ liệu bị thay đổi hoặc hỏng theo thuật toán |
| Journal/commit marker | Hỗ trợ xác định trạng thái giao dịch và recovery |

Một writer có thể lấy khóa thành công, ghi tệp rồi crash trước khi force. Khi tiến trình kết thúc, khóa thường được hệ điều hành giải phóng, nhưng dữ liệu có thể chưa đạt durability policy. Tiến trình tiếp theo lấy được khóa không có nghĩa dữ liệu trước đó chắc chắn hợp lệ; nó vẫn phải chạy recovery và xác minh generation/checksum.

## 14. Vòng đời khóa và xử lý lỗi

FileLock cần được release khi vùng tới hạn kết thúc. Cách an toàn là dùng try-with-resources cho cả FileChannel và FileLock. Khi channel đóng, các khóa được giữ qua channel đó cũng được giải phóng.

FileLock không phải khóa reentrant. Nếu một thread đang giữ một vùng rồi gọi sâu xuống một hàm khác cố lấy vùng chồng lấn trên cùng tệp, yêu cầu thứ hai có thể ném OverlappingFileLockException. Hãy truyền ngữ cảnh đã khóa xuống các hàm bên trong hoặc chia tách API để không lấy lại FileLock lồng nhau.

Các tình huống cần xử lý:

- **IOException khi mở channel:** có thể do quyền, đường dẫn, filesystem hoặc thiết bị.
- **OverlappingFileLockException:** JVM hiện tại có khóa chồng lấn; kiểm tra tầng lock nội bộ và các đường code khác.
- **tryLock trả null:** một chương trình khác đang giữ khóa; quyết định chờ, thử lại hoặc báo bận.
- **InterruptedException/ClosedByInterruptException:** thao tác chờ khóa có thể bị ngắt; bảo đảm tài nguyên và trạng thái ứng dụng được dọn đúng.
- **Channel bị đóng:** FileLock không còn hợp lệ.
- **Process crash:** hệ điều hành thường giải phóng khóa kernel khi process/handle kết thúc, nhưng lock file vẫn tồn tại.

Không dùng sự tồn tại của lock file, nội dung PID cũ hoặc timestamp để kết luận khóa còn được giữ. Trạng thái khóa phải được hỏi qua cơ chế FileLock; nội dung file chỉ có thể là metadata chẩn đoán và có thể stale.

## 15. Thứ tự lấy nhiều khóa và tránh deadlock

Nếu một thao tác cần khóa nhiều tài nguyên, mọi tiến trình phải lấy khóa theo cùng thứ tự. Ví dụ:

~~~text
Process A: lock tenant-A -> lock manifest
Process B: lock manifest -> lock tenant-A
~~~

Hai tiến trình có thể chờ nhau. Hãy định nghĩa thứ tự toàn cục, chẳng hạn sắp xếp lock key theo ID tài nguyên trước khi lấy khóa.

Trong cùng JVM, lấy khóa nội bộ trước rồi mới lấy FileLock. Mọi đường code phải giữ cùng thứ tự; tránh có một đường lấy FileLock trước rồi mới lấy ReentrantLock. Nếu cần nhiều FileLock, lấy theo thứ tự cố định và release theo thứ tự ngược lại.

Giữ lock trong thời gian cần thiết để bảo vệ thao tác logic, nhưng tránh thực hiện công việc không liên quan, gọi callback tùy ý hoặc chờ network lâu khi đang giữ khóa. Một writer chậm có thể làm mọi tiến trình khác bị chặn.

## 16. Lock file trên filesystem mạng và môi trường triển khai

Không phải mọi filesystem có cùng semantics khóa. Các filesystem mạng, NFS, SMB, volume container, overlay filesystem và một số thiết bị lưu trữ ảo có thể khác nhau về:

- Cách cấp và duy trì khóa.
- Hành vi khi client mất kết nối hoặc server khởi động lại.
- Thời gian phát hiện process chết.
- Cache metadata và tính nhất quán namespace.
- Hành vi khi mount lại hoặc failover.

Không nên suy ra rằng FileLock hoạt động giống nhau trên local NTFS, ext4, APFS và mọi NFS/SMB volume. Phải kiểm thử đúng phiên bản hệ điều hành, filesystem, mount option, runtime Java và môi trường container thực tế.

Nếu nhiều máy cùng ghi qua network filesystem, hãy đánh giá xem FileLock có đáp ứng yêu cầu phối hợp và fencing hay không. Với hệ phân tán, một lock có thể hết hạn hoặc bị mất kết nối trong khi client cũ vẫn tiếp tục ghi; chỉ có lock file không đủ để ngăn stale writer. Cần fencing token/generation hoặc một dịch vụ điều phối phù hợp nếu có nguy cơ nhiều node cùng hoạt động.

## 17. Kiểm thử FileLock

Kiểm thử nên chạy ít nhất hai JVM/process độc lập để xác nhận khóa liên tiến trình. Hai thread trong cùng JVM không chứng minh được cross-process coordination.

Các trường hợp nên kiểm tra:

1. Process A lấy exclusive lock; Process B gọi tryLock và nhận trạng thái bận.
2. Process A giữ lock; Process B gọi lock và chỉ tiếp tục sau khi A release.
3. Hai thread trong cùng JVM dùng cùng shared ReentrantLock và không tạo OverlappingFileLockException.
4. Hai thread bỏ qua local lock để xác minh ứng dụng phát hiện OverlappingFileLockException.
5. Shared lock và exclusive lock trên provider mục tiêu.
6. Hai vùng byte không chồng lấn và hai vùng chồng lấn.
7. Process giữ khóa bị dừng; process khác có thể lấy khóa sau khi hệ điều hành giải phóng handle.
8. Lock file không bị xóa hoặc thay thế trong lúc tiến trình đang dùng.
9. Data file được atomic replace trong khi lock file ổn định vẫn giữ vai trò phối hợp.
10. Nhiều writer cùng cập nhật sequence hoặc manifest; không có lost update.
11. Filesystem mạng hoặc volume container nếu nằm trong phạm vi triển khai.
12. Writer crash sau khi giữ khóa nhưng trước/sau force và publish; process tiếp theo chạy recovery đúng.

Test nên dùng process riêng với timeout và cơ chế đồng bộ rõ ràng. Không dùng Thread.sleep làm bằng chứng về thứ tự; có thể dùng marker file, pipe, socket hoặc latch ở tầng điều phối test để xác định thời điểm mỗi process đã lấy/nhả khóa.

## 18. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Dùng synchronized để phối hợp hai JVM | Monitor không được chia sẻ giữa process | Dùng FileLock hoặc cơ chế IPC |
| Dùng FileLock thay cho ReentrantLock giữa thread | Có thể gặp OverlappingFileLockException | Dùng khóa JVM dùng chung trước FileLock |
| Khóa data file rồi atomic replace chính file đó | Process khác có thể khóa đối tượng tệp mới dưới cùng tên | Dùng lock file riêng, ổn định |
| Xóa lock file sau khi release | Các process có thể khóa các file object khác nhau | Giữ lock file ổn định, không unlink/replace |
| Chỉ khóa lệnh ghi cuối | Lost update vẫn xảy ra do đọc snapshot cũ | Khóa toàn bộ read-modify-write và publish |
| Nghĩ lock file tồn tại nghĩa là đang bị khóa | Lock file thường tồn tại cả khi không có lock | Hỏi trạng thái qua FileLock |
| Nghĩ FileLock ngăn mọi chương trình ghi | Nhiều hệ thống dùng advisory lock | Yêu cầu mọi writer hợp tác và kiểm soát quyền |
| Dùng shared lock mà không kiểm tra thực tế | Provider có thể chuyển thành exclusive | Kiểm tra isShared và test trên nền tảng |
| Coi lấy được khóa là dữ liệu đã bền vững | Lock không force byte hoặc directory entry | Dùng durability protocol riêng |
| Không test trên filesystem triển khai | Semantics có thể khác local filesystem | Integration test đúng volume/runtime |

## 19. Checklist triển khai

- [ ] Chọn lock file riêng, ổn định và có đường dẫn tuyệt đối.
- [ ] Không thay thế hoặc xóa lock file trong hoạt động bình thường.
- [ ] Mở FileChannel với quyền đọc/ghi phù hợp và dùng try-with-resources.
- [ ] Dùng exclusive lock cho writer; chỉ dùng shared lock khi semantics được hỗ trợ và đã kiểm tra.
- [ ] Chọn khóa toàn bộ tệp hoặc byte range theo mô hình dữ liệu.
- [ ] Dùng cùng một ReentrantLock trong JVM cho mọi thành phần bảo vệ cùng lock file.
- [ ] Lấy khóa JVM trước FileLock theo một thứ tự nhất quán.
- [ ] Giữ khóa trong toàn bộ read-modify-write và publish.
- [ ] Xử lý null từ tryLock và OverlappingFileLockException.
- [ ] Không xem sự tồn tại của lock file là trạng thái khóa.
- [ ] Phân biệt lock với force, atomic move, checksum và recovery.
- [ ] Yêu cầu mọi writer tuân thủ giao thức khóa.
- [ ] Kiểm thử bằng nhiều process trên filesystem thực tế.
- [ ] Có timeout, logging và chính sách xử lý khi khóa bị giữ quá lâu.

## 20. Tự kiểm tra

1. Vì sao ReentrantLock trong một JVM không phối hợp được hai tiến trình Java?
2. FileChannel.lock() khác tryLock() như thế nào?
3. Khi nào tryLock trả null và khi nào có thể ném OverlappingFileLockException?
4. Shared lock có luôn được cấp dưới dạng shared trên mọi filesystem không?
5. Vì sao cần dùng ReentrantLock cùng FileLock khi nhiều thread trong một JVM cùng truy cập?
6. Vì sao nên khóa một lock file ổn định thay vì khóa tệp dữ liệu sẽ bị atomic replace?
7. FileLock có tự làm dữ liệu bền vững sau crash không?
8. Vì sao mọi writer phải tuân theo cùng giao thức nếu lock mang tính advisory?
9. Khi nào byte-range lock phù hợp hơn khóa toàn bộ tệp?
10. Cần kiểm thử những gì trên filesystem mạng hoặc volume container?

FileLock với FileChannel là cơ chế phối hợp quan trọng khi nhiều tiến trình cùng dùng một kho dữ liệu tệp. Dùng lock file riêng và ổn định, kết hợp khóa thread trong JVM, bao trùm toàn bộ thao tác logic và kiểm thử trên filesystem triển khai giúp giảm race condition giữa các process. Tuy nhiên, khóa chỉ điều phối quyền truy cập; ứng dụng vẫn cần giao thức ghi, force, publish, checksum và recovery để bảo vệ dữ liệu qua sự cố.
