# File lock và thời gian giữ quyền truy cập tệp

Khi nhiều thread hoặc nhiều process cùng đọc và cập nhật một file, cần một giao thức phối hợp để tránh ghi đè dữ liệu, đọc trạng thái dở dang hoặc cùng xử lý một công việc nhiều lần. File lock cung cấp cơ chế khóa một file hoặc một vùng byte của file. Tuy nhiên, khóa file có phạm vi và semantics riêng của hệ điều hành; nó không tự thay thế lock trong JVM, transaction hay cơ chế bảo đảm dữ liệu đã được ghi bền vững.

Thời gian giữ lock cũng là một phần của ngân sách tài nguyên. Giữ lock quá lâu làm process khác chờ, kéo dài latency, tăng số file descriptor đang mở và có thể khiến queue tác vụ tích lũy. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, cần thiết kế cả cách acquire/release lock, thời gian chờ, thời gian giữ quyền và hành vi khi timeout, lỗi hoặc process dừng bất thường.

## 1. File lock giải quyết vấn đề gì?

File lock là cơ chế phối hợp để các bên tuân theo cùng một quy tắc truy cập file. Ví dụ:

- Một process cập nhật file cấu hình trong khi process khác đọc.
- Nhiều instance cùng ghi một file trạng thái hoặc file checkpoint.
- Nhiều worker muốn nhận quyền xử lý một file đầu vào.
- Một chương trình cần bảo vệ vùng dữ liệu được cập nhật theo nhiều bước.
- Một tiến trình cần ngăn hai lần chạy đồng thời cùng ghi vào file kết quả.

Lock giúp xác định bên nào được quyền thực hiện thao tác trong một khoảng thời gian. Nó không tự bảo đảm nội dung file hợp lệ, không tự rollback khi process crash và không bảo đảm dữ liệu đã được flush xuống thiết bị lưu trữ.

Muốn dùng file lock hiệu quả, tất cả thành phần tham gia phải tuân thủ cùng một giao thức: cùng lock file hoặc vùng byte, cùng quy tắc đọc/ghi và cùng cách xử lý khi không lấy được lock.

## 2. FileLock trong Java NIO

Java NIO cung cấp FileChannel và FileLock trong package java.nio.channels. FileChannel có các phương thức chính:

- lock(): chờ để lấy exclusive lock trên toàn bộ file.
- lock(position, size, shared): chờ để lấy lock trên một vùng byte, có thể yêu cầu shared hoặc exclusive.
- tryLock(): thử lấy exclusive lock mà không chờ.
- tryLock(position, size, shared): thử lấy lock trên vùng byte mà không chờ.

Ví dụ cơ bản:

~~~java
Path path = Path.of("/var/app/data/state.lock");

try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    updateProtectedFile();
}
~~~

FileChannel được mở để ghi vì ví dụ lấy exclusive lock. Khi khối try-with-resources kết thúc, FileLock được release rồi channel được đóng. Nếu chỉ cần lock một file để phối hợp, file lock có thể là file riêng không chứa dữ liệu nghiệp vụ.

Cần tạo thư mục cha trước khi mở file. Quyền truy cập của user chạy ứng dụng phải cho phép tạo/mở file lock.

## 3. Exclusive lock và shared lock

FileLock có hai chế độ:

- **Exclusive lock:** chỉ một bên được cấp lock tương thích để cập nhật vùng được bảo vệ.
- **Shared lock:** nhiều bên có thể cùng giữ shared lock trên vùng đó; exclusive lock xung đột với shared lock.

Ví dụ yêu cầu shared lock cho vùng đầu file:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ);
     FileLock lock = channel.lock(0, 4096, true)) {

    readProtectedHeader(channel);
}
~~~

Ví dụ yêu cầu exclusive lock cho cùng vùng:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock(0, 4096, false)) {

    updateProtectedHeader(channel);
}
~~~

Shared lock cần channel mở để đọc; exclusive lock cần channel mở để ghi. Hệ điều hành hoặc filesystem có thể không hỗ trợ shared lock đúng như yêu cầu. Một số nền tảng có thể cấp exclusive lock thay cho shared lock; kiểm tra lock thực tế bằng FileLock.isShared() nếu chế độ được cấp có ý nghĩa với ứng dụng.

Không nên giả định shared lock luôn cho phép đọc song song trên mọi filesystem. Cần thử nghiệm trên đúng hệ điều hành, filesystem và kiểu mount được triển khai.

## 4. Lock toàn file và lock theo vùng byte

FileChannel.lock() không tham số yêu cầu exclusive lock cho toàn bộ file. Dạng có position và size cho phép khóa một vùng byte:

~~~java
FileLock lock = channel.lock(position, size, shared);
~~~

Vùng khóa bắt đầu tại position và có độ dài size. Các lock chồng lấn có thể xung đột theo semantics của hệ điều hành và JVM.

Lock theo vùng hữu ích khi file chứa nhiều record độc lập và ứng dụng có giao thức phân vùng rõ ràng. Tuy nhiên, nó làm thiết kế phức tạp hơn:

- Mọi bên phải tính cùng offset và độ dài.
- Record có thể thay đổi kích thước khiến vùng khóa không còn đúng.
- Metadata dùng chung ở đầu/cuối file vẫn có thể cần một lock riêng.
- Thứ tự lấy nhiều vùng lock phải nhất quán để tránh deadlock ở tầng ứng dụng.

Không dùng byte range lock như một cách tự động biến file thành database. Nếu cần cập nhật record có index, checksum, journal và crash recovery, cần thiết kế định dạng file và giao thức ghi đầy đủ.

## 5. File lock không thay thế lock giữa các thread trong cùng JVM

Một điểm rất quan trọng trong Java: file lock được giữ thay mặt cho toàn bộ JVM, không phải một thread riêng lẻ. File lock không phải công cụ phù hợp để điều phối các thread trong cùng JVM.

Nếu một thread trong JVM đã giữ lock trên vùng file, một thread khác trong cùng JVM yêu cầu vùng chồng lấn có thể nhận OverlappingFileLockException thay vì chờ thread đầu tiên nhả lock.

Vì vậy, khi vừa cần phối hợp giữa nhiều process vừa cần phối hợp giữa nhiều thread trong một process, thường phải kết hợp:

1. ReentrantLock hoặc synchronized để tuần tự hóa các thread trong cùng JVM.
2. FileLock để phối hợp với process khác.

Mọi đường code trong cùng JVM phải dùng chung cơ chế local lock cho cùng file hoặc vùng dữ liệu. Nếu một thành phần bỏ qua local lock và tự gọi FileChannel.lock(), nó có thể tạo OverlappingFileLockException.

Không nên bắt OverlappingFileLockException rồi xem đó như một lỗi I/O thông thường. Đây là tín hiệu có lock chồng lấn đang được giữ trong JVM; cần xác định đó là contention dự kiến hay lỗi giao thức.

## 6. Advisory lock và nghĩa vụ hợp tác của các process

Trên nhiều hệ điều hành, file lock là advisory lock: hệ điều hành ghi nhận lock, nhưng chương trình khác vẫn có thể đọc hoặc ghi file nếu nó không kiểm tra và tuân thủ lock. Một số hệ thống có mandatory locking hoặc semantics riêng.

Do đó, file lock không phải ranh giới bảo mật. Nó không ngăn được một chương trình tùy ý mở file và sửa dữ liệu nếu chương trình đó không tham gia giao thức khóa.

Nếu có nhiều ứng dụng cùng thao tác file, cần quy định:

- Mọi reader/writer có phải lấy lock hay không.
- Reader dùng shared hay exclusive lock.
- Writer có bắt buộc exclusive lock hay không.
- Lock file hoặc vùng byte nào đại diện cho tài nguyên.
- Khi lock không lấy được thì chờ, retry, trả lỗi hay bỏ qua công việc.
- Cách xử lý khi process crash hoặc dữ liệu đang ghi dở.

Nếu chỉ một phần chương trình dùng lock, phần còn lại vẫn có thể làm hỏng dữ liệu.

## 7. Blocking lock và tryLock

lock() là thao tác blocking: thread chờ cho đến khi lock có thể được cấp hoặc xảy ra lỗi/interrupt. Nếu holder không release, caller có thể chờ rất lâu.

tryLock() thử lấy lock ngay và trả về:

- FileLock nếu lấy được.
- null nếu lock tương thích chưa khả dụng.
- OverlappingFileLockException nếu JVM hiện tại đã giữ lock chồng lấn.
- IOException hoặc exception liên quan nếu filesystem/channel gặp lỗi.

tryLock() không tự tạo timeout; nó chỉ không chờ trong một lần gọi. Muốn có timeout, ứng dụng cần tự quản lý deadline, retry với khoảng chờ có giới hạn và xử lý interruption.

Không dùng vòng lặp retry sát nhau liên tục vì sẽ tạo busy spin và tiêu thụ CPU. Dùng backoff ngắn hoặc park/sleep có giới hạn, kiểm tra deadline và interrupt ở mỗi vòng.

## 8. Ví dụ lấy lock với timeout và local lock

Ví dụ sau minh họa một giao thức kết hợp ReentrantLock trong JVM với FileLock giữa các process. Tất cả code trong JVM phải dùng cùng localGate cho lockPath đó.

~~~java
@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}

static boolean runWithFileLock(
        Path lockPath,
        ReentrantLock localGate,
        Duration timeout,
        IOAction action) throws IOException, InterruptedException {

    long budgetNanos = timeout.toNanos();
    if (budgetNanos <= 0) {
        throw new IllegalArgumentException("timeout must be positive");
    }

    long started = System.nanoTime();

    boolean localAcquired;
    try {
        localAcquired = localGate.tryLock(
                budgetNanos,
                TimeUnit.NANOSECONDS
        );
    } catch (InterruptedException interrupted) {
        Thread.currentThread().interrupt();
        throw interrupted;
    }

    if (!localAcquired) {
        return false;
    }

    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        FileLock acquired = null;

        while (acquired == null) {
            long elapsed = System.nanoTime() - started;
            long remaining = budgetNanos - elapsed;
            if (remaining <= 0) {
                return false;
            }

            try {
                acquired = channel.tryLock();
            } catch (OverlappingFileLockException localConflict) {
                // Một thành phần trong JVM có thể đang giữ vùng lock này.
                // Mọi caller bình thường phải đi qua localGate dùng chung.
            }

            if (acquired == null) {
                long pause = Math.min(
                        remaining,
                        TimeUnit.MILLISECONDS.toNanos(10)
                );
                LockSupport.parkNanos(pause);

                if (Thread.interrupted()) {
                    Thread.currentThread().interrupt();
                    throw new InterruptedException("Interrupted waiting for file lock");
                }
            }
        }

        try (FileLock held = acquired) {
            action.run();
            return true;
        }
    } finally {
        localGate.unlock();
    }
}
~~~

Ví dụ lược bỏ import. Các kiểu dùng gồm FileChannel, FileLock, OverlappingFileLockException, ReentrantLock, Duration, TimeUnit, LockSupport và các StandardOpenOption. Thư mục cha của lockPath phải tồn tại.

Phương thức trả về true nếu action chạy khi đã giữ cả local lock và file lock; trả về false nếu hết thời gian chờ. Nếu action ném IOException, lỗi được truyền về caller. Nếu thread bị interrupt trong lúc chờ, phương thức khôi phục interrupt flag rồi ném InterruptedException.

Ví dụ dùng một khoảng chờ tối đa 10 ms giữa các lần thử để tránh busy spin. Giá trị này chỉ mang tính minh họa; có thể điều chỉnh theo latency mục tiêu và đặc điểm filesystem. Thời gian timeout được tính từ trước khi lấy localGate, nên bao gồm cả thời gian chờ thread trong JVM và thời gian chờ file lock.

Đây là một mẫu minh họa cho giao thức đơn giản. Ứng dụng cần quản lý vòng đời localGate theo lockPath, không tạo một ReentrantLock mới cho mỗi lần gọi. Registry local lock không nên tăng vô hạn theo đường dẫn động; cần giới hạn tập file được khóa hoặc quản lý việc loại bỏ entry an toàn.

Không gọi lồng runWithFileLock cho cùng lockPath từ bên trong action. ReentrantLock cho phép cùng thread lấy lại localGate, nhưng FileLock không phải lock reentrant; lần lấy file lock thứ hai có thể gặp OverlappingFileLockException và chờ đến timeout trong khi chính thread đó vẫn giữ lock đầu tiên.

## 9. Thời gian chờ lock và thời gian giữ lock là hai metric khác nhau

Cần tách hai khoảng thời gian:

- **Lock wait time:** từ lúc bắt đầu yêu cầu lock đến khi lock được cấp.
- **Lock hold time:** từ lúc lock được cấp đến khi lock được release.

Wait time cao cho biết có contention hoặc holder giữ lock lâu. Hold time cao cho biết critical section dài, I/O chậm hoặc code không release đúng lúc.

Ví dụ, một thao tác có wait time 2 giây và hold time 5 ms phản ánh tình trạng chờ trước khi được chạy. Một thao tác có wait time 1 ms nhưng hold time 4 giây cho thấy holder đang giữ lock lâu.

Không gộp hai metric thành một duration duy nhất. Chúng dẫn tới hướng điều tra khác nhau.

## 10. Đo thời gian bằng đồng hồ đơn điệu

Trong Java, dùng System.nanoTime() để đo duration. Không dùng System.currentTimeMillis() vì đồng hồ lịch có thể bị điều chỉnh bởi đồng bộ thời gian hoặc quản trị hệ thống.

Ví dụ:

~~~java
long waitStarted = System.nanoTime();
FileLock lock = channel.lock();
long acquiredAt = System.nanoTime();

try {
    updateFile();
} finally {
    try {
        lock.release();
    } finally {
        long releasedAt = System.nanoTime();

        waitTimer.record(
                acquiredAt - waitStarted,
                TimeUnit.NANOSECONDS
        );
        holdTimer.record(
                releasedAt - acquiredAt,
                TimeUnit.NANOSECONDS
        );
    }
}
~~~

Ví dụ dùng lock() nên có thể chờ vô hạn nếu không có timeout. finally lồng nhau bảo đảm metric vẫn được ghi nếu release() ném IOException.

Có thể ghi histogram cho wait time và hold time để xem p50/p95/p99, thay vì chỉ xem trung bình. Một số ít lần giữ lock rất lâu có thể làm tail latency tăng mạnh dù thời gian trung bình vẫn thấp.

## 11. Giữ critical section ngắn

Khi đã lấy lock, chỉ thực hiện phần thao tác cần được bảo vệ. Tránh giữ lock trong lúc:

- Chờ người dùng nhập liệu hoặc xác nhận.
- Gọi HTTP/database không thuộc giao thức file.
- Chờ một Future hoặc callback khác.
- Thực hiện tính toán lớn không cần đọc/ghi vùng được bảo vệ.
- Retry vô hạn một dependency.
- Nén hoặc giải nén file lớn nếu không cần bảo vệ toàn bộ quá trình.

Tuy nhiên, không được rút ngắn critical section bằng cách đưa thao tác đọc/ghi cần bảo vệ ra ngoài lock. Cần xác định invariant: nếu cả chuỗi đọc-modify-write phải không bị xen giữa, lock phải bao trùm đúng chuỗi đó.

Một mẫu hữu ích là chuẩn bị dữ liệu ngoài lock, lấy lock để kiểm tra phiên bản và commit phần thay đổi ngắn, rồi release. Cách này chỉ an toàn nếu có version/checksum hoặc cơ chế phát hiện dữ liệu đã thay đổi trong lúc chuẩn bị.

## 12. Lock file riêng hay khóa trực tiếp file dữ liệu?

Có hai cách thường gặp:

**Khóa trực tiếp file dữ liệu:** process mở file dữ liệu và lock vùng tương ứng. Cách này gắn lock với file đang mở, nhưng có thể phức tạp nếu ứng dụng thay thế file bằng rename hoặc atomic move.

**Dùng lock file riêng:** process lock một file ổn định như state.lock, sau đó đọc/ghi file dữ liệu khác. Cách này hữu ích khi file dữ liệu được ghi vào file tạm rồi thay thế bằng atomic move.

Với mẫu lock file riêng, mọi process phải dùng đúng cùng một lock file. Không xóa rồi tạo lại lock file trong lúc có process khác có thể đang giữ lock. Trên hệ thống dùng inode/file identity, đổi file lock bằng rename hoặc delete/recreate có thể khiến hai process khóa hai file object khác nhau dù tên đường dẫn giống nhau.

Lock file có thể vẫn tồn tại sau khi mọi process đã release lock. Sự tồn tại của file không có nghĩa lock đang được giữ; trạng thái lock do hệ điều hành quản lý. Không xóa lock file chỉ vì nghĩ nó "stale" dựa trên thời gian sửa đổi.

Trên local filesystem, khi process kết thúc hoặc hệ điều hành đóng các handle của process, các lock do process giữ thường được giải phóng bởi hệ điều hành; file lock trên đĩa vẫn có thể còn nguyên. Với network filesystem, cần kiểm tra cơ chế phục hồi lock sau client/server restart và network partition theo cấu hình thực tế.

## 13. File lock và atomic file replacement

Một quy trình cập nhật file an toàn thường kết hợp lock, file tạm, flush và atomic move:

1. Lấy lock ổn định cho tài nguyên.
2. Đọc trạng thái hiện tại.
3. Tạo nội dung mới trong file tạm cùng filesystem.
4. Ghi đầy đủ dữ liệu và kiểm tra lỗi.
5. Gọi FileChannel.force(true) nếu yêu cầu durability và API/filesystem hỗ trợ.
6. Thay thế file đích bằng move có tùy chọn ATOMIC_MOVE nếu filesystem hỗ trợ.
7. Release lock.

Atomic move giúp reader không nhìn thấy file đích ở trạng thái ghi dở trong các điều kiện filesystem hỗ trợ. Nó không thay thế lock nếu nhiều writer có thể cùng tính toán và commit dựa trên cùng một phiên bản cũ.

Nếu ATOMIC_MOVE không được hỗ trợ, ứng dụng cần xác định fallback và chấp nhận semantics phù hợp. Cũng cần xem xét đồng bộ metadata thư mục và độ bền sau mất điện theo yêu cầu của hệ thống lưu trữ.

## 14. File lock không bảo đảm durability

Lock chỉ phối hợp quyền truy cập. Nó không tự bảo đảm byte đã ghi được đẩy xuống thiết bị lưu trữ hoặc không bị mất khi mất điện.

Các thao tác cần phân biệt:

- FileChannel.write(): ghi dữ liệu qua channel.
- FileChannel.force(metadata): yêu cầu cập nhật file được ghi tới thiết bị lưu trữ theo hợp đồng API.
- FileLock.release(): nhả quyền khóa.
- FileChannel.close(): đóng channel và giải phóng lock do channel giữ.
- Atomic move: thay thế tên file theo semantics của filesystem.

Thứ tự các bước phụ thuộc giao thức. Ví dụ, không release lock trước khi commit hoàn tất nếu process khác có thể đọc trạng thái mới ngay sau khi lock được nhả. Nếu cần durability, xác định chính xác lúc nào dữ liệu được force và lúc nào reader được phép quan sát bản mới.

## 15. Lock lifetime gắn với FileLock và FileChannel

FileLock có thể được release rõ ràng bằng release() hoặc tự release khi channel đóng. Dùng try-with-resources giúp giảm nguy cơ quên release:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    performCriticalFileUpdate();
}
~~~

Khi khối kết thúc, resource được đóng theo thứ tự ngược: FileLock trước, FileChannel sau. Nếu channel bị đóng, các lock do channel giữ cũng được release.

Không lưu FileLock trong một field toàn cục rồi để channel đã đóng. Không chia sẻ FileLock cho nhiều thành phần mà không có quy ước release rõ. FileLock không nên tồn tại lâu hơn channel sở hữu nó.

Nếu channel bị đóng bất đồng bộ hoặc thread đang chờ lock bị interrupt, các exception như AsynchronousCloseException hoặc ClosedByInterruptException có thể xuất hiện tùy tình huống. Cần xử lý như đường kết thúc lỗi và không giả định lock đã được cấp.

## 16. Interrupt và cancellation khi đang chờ lock

Một thread có thể bị interrupt trong lúc chờ FileChannel.lock(). Với blocking lock, interrupt có thể làm channel bị đóng và ném ClosedByInterruptException. Việc đóng channel cũng có thể làm thread khác đang chờ thao tác trên channel nhận AsynchronousCloseException.

Đối với tryLock polling, ứng dụng tự kiểm tra interrupt giữa các lần thử và dừng chờ. Cần khôi phục interrupt flag nếu đã dùng Thread.interrupted() để đọc và xóa cờ.

Không nuốt interrupt rồi tiếp tục retry vô hạn. Cancellation cần làm task dừng chờ lock, release local lock nếu đã lấy và không để file descriptor hoặc permit bị giữ lại.

## 17. Deadlock khi lấy nhiều lock

Nếu một task cần lock nhiều file, hai process có thể lấy theo thứ tự khác nhau:

- Process A lấy lock file X rồi chờ file Y.
- Process B lấy lock file Y rồi chờ file X.

Cả hai cùng chờ và không thể tiến triển.

Một quy tắc phổ biến là sắp xếp lock theo thứ tự ổn định, ví dụ canonical path hoặc resource ID, rồi mọi process đều lấy theo cùng thứ tự. Nếu không lấy được lock tiếp theo trong deadline, release các lock đã lấy theo thứ tự ngược và retry theo backoff.

Không giữ lock đầu tiên vô thời hạn trong khi chờ lock thứ hai. Ghi nhận wait time theo từng lock để tìm chuỗi chờ.

## 18. Lock trên network filesystem và container

Semantics của file lock có thể khác theo filesystem, mount option, giao thức và cấu hình máy chủ. Với NFS, SMB hoặc storage được mount qua mạng, cần kiểm tra:

- Lock có được truyền giữa các client/host không.
- Server restart hoặc network partition ảnh hưởng lock như thế nào.
- Cache và attribute consistency có làm reader thấy dữ liệu cũ không.
- Atomic move và force có semantics gì trên filesystem đó.
- Nhiều container có thực sự mount cùng một file object hay các bản copy riêng.
- UID/GID và quyền ghi có nhất quán giữa các container không.

Không giả định file lock trên local disk có cùng hành vi với shared volume. Hãy chạy integration test trên đúng loại storage production sẽ dùng. Nếu cần distributed coordination với lease, fencing token và failure detection, cân nhắc một hệ thống coordination chuyên dụng; file lock trên network filesystem không tự cung cấp đầy đủ các semantics đó.

## 19. File descriptor và chi phí giữ lock

Để giữ FileLock, ứng dụng thường phải giữ FileChannel mở. Channel gắn với một file descriptor hoặc handle của hệ điều hành. Nếu mở channel cho nhiều lock rồi quên đóng, số descriptor có thể tăng và cuối cùng gặp lỗi như "Too many open files".

Theo dõi:

- Số file descriptor/handle đang mở của process.
- Số lock đang active.
- Số lần acquire thành công và timeout.
- Lock wait/hold duration.
- Số channel mở theo component.
- Lỗi open, lock, release và close.
- Số task đang chờ lock.

Không giữ một channel riêng cho mỗi request nếu không có lý do. Có thể dùng một lock file ổn định nhưng mở channel trong scope thao tác rồi đóng sau khi release. Nếu tái sử dụng channel, cần quản lý thread safety và lifecycle rõ ràng.

## 20. Quan sát contention và thiết lập cảnh báo

Một dashboard file-lock có thể có:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| file_lock_acquire_total | Counter | Số lần lấy lock thành công |
| file_lock_timeout_total | Counter | Số lần hết deadline khi chờ |
| file_lock_wait_seconds | Histogram | Thời gian chờ lock |
| file_lock_hold_seconds | Histogram | Thời gian giữ lock |
| file_lock_active | Gauge | Số lock đang được ứng dụng theo dõi |
| file_lock_failure_total | Counter | Lỗi acquire/release |
| open_file_descriptors | Gauge | Số descriptor đang mở |

Tên metric là gợi ý; dùng naming convention của hệ thống giám sát hiện có. Label nên có cardinality thấp như service, lock_name hoặc operation. Không đưa full file path động, user ID hay request ID vào label nếu chúng tạo số lượng series không giới hạn.

Có thể cảnh báo khi:

- p95/p99 lock wait vượt ngân sách latency.
- Hold time tăng liên tục so với baseline.
- Timeout hoặc acquisition failure xuất hiện bất thường.
- Active lock không giảm sau khi workload kết thúc.
- File descriptor tăng dần và không trở về baseline.
- Queue task chờ lock tăng cùng request latency.

Một lock hold dài đơn lẻ có thể hợp lệ với file lớn; ngưỡng cần dựa trên loại operation và SLO. Nên log lock name, process/instance, operation, wait time, hold time và kết quả để điều tra.

## 21. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Dùng FileLock để đồng bộ thread trong cùng JVM | OverlappingFileLockException hoặc race do code không dùng cùng giao thức | Dùng ReentrantLock/synchronized cùng FileLock khi cần cross-process |
| Dùng lock() mà không có timeout | Thread có thể chờ không giới hạn | Dùng tryLock với deadline và cancellation |
| Retry tryLock liên tục | Busy spin, CPU tăng | Backoff/park có giới hạn |
| Giữ lock trong lúc gọi dependency chậm | Hold time và tail latency tăng | Thu hẹp critical section nếu invariant cho phép |
| Không release khi exception | Lock/channel bị giữ lâu | try-with-resources và finally |
| Chỉ một writer tuân thủ lock | Process khác vẫn có thể ghi file | Đưa mọi reader/writer vào cùng giao thức |
| Xóa lock file khi process khác đang chạy | Các process có thể khóa file object khác nhau | Giữ lock file ổn định |
| Nhầm file lock với durability | Dữ liệu có thể chưa được force khi nhả lock | Thiết kế flush/force/atomic move riêng |
| Dùng local filesystem test để kết luận về NFS/SMB | Production có semantics khác | Test trên storage thực tế |
| Mở channel cho mỗi task nhưng không đóng | File descriptor tăng dần | Quản lý channel theo scope và đo open handles |

## 22. Quy trình triển khai file lock

1. **Xác định invariant:** dữ liệu hoặc vùng file nào cần được bảo vệ?
2. **Chọn lock identity:** file dữ liệu hay lock file ổn định riêng?
3. **Chọn phạm vi:** toàn file hay vùng byte; shared hay exclusive?
4. **Phối hợp trong JVM:** dùng local lock chung cho mọi thread truy cập cùng lock identity.
5. **Phối hợp giữa process:** dùng FileLock và xác minh semantics filesystem.
6. **Đặt timeout:** dùng deadline dựa trên System.nanoTime(), xử lý interrupt và retry có backoff.
7. **Giữ critical section ngắn:** chỉ bảo vệ thao tác cần invariant.
8. **Commit dữ liệu:** xác định write, force và atomic move theo yêu cầu durability.
9. **Release và close:** bảo đảm FileLock và FileChannel được giải phóng trên mọi đường.
10. **Instrument:** đo wait time, hold time, active lock, timeout và file descriptor.
11. **Kiểm thử:** nhiều thread, nhiều process, crash, cancellation, timeout và network storage.
12. **Diễn tập phục hồi:** xác minh process khác có thể lấy lock sau khi holder release hoặc process kết thúc.

## 23. Checklist review

- [ ] Đã mô tả invariant được bảo vệ bằng file lock.
- [ ] Đã xác định shared hay exclusive lock và vùng byte.
- [ ] Đã phân biệt lock trong JVM với lock liên tiến trình.
- [ ] Mọi thread trong JVM dùng chung local lock cho cùng tài nguyên.
- [ ] Mọi process liên quan đều tuân thủ cùng lock protocol.
- [ ] Có timeout hoặc deadline cho việc chờ lock.
- [ ] Retry có backoff, kiểm tra interrupt và không busy spin.
- [ ] Critical section không chứa công việc không cần bảo vệ.
- [ ] FileLock được release và FileChannel được đóng trong mọi đường.
- [ ] Lock file ổn định, không bị xóa/recreate khi có contender.
- [ ] Có quy trình write/force/atomic move nếu cần durability.
- [ ] Đã kiểm tra semantics của filesystem production, gồm network mount nếu có.
- [ ] Có metric riêng cho wait time, hold time, timeout và file descriptor.
- [ ] Đã kiểm thử concurrent access, rejection, cancellation, crash và recovery.

File lock giúp nhiều process phối hợp truy cập cùng dữ liệu, nhưng chỉ hiệu quả khi mọi bên dùng cùng giao thức. Hãy kết hợp local lock cho thread trong JVM, FileLock cho process khác, đặt timeout và giữ critical section ngắn. Đo riêng thời gian chờ và thời gian giữ lock, đồng thời quản lý FileChannel như một file descriptor có vòng đời hữu hạn. Cách làm này giảm contention, ngăn lock bị giữ ngoài ý muốn và giúp file I/O hoạt động ổn định dưới tải đồng thời.

