# Phạm vi bảo vệ của khóa Java và khóa tệp hệ điều hành

## 1. Vì sao cần phân biệt khóa trong JVM và khóa liên tiến trình?

Khi nhiều luồng cùng cập nhật một tệp, ứng dụng cần ngăn các thao tác đọc-sửa-ghi chồng lấn làm mất dữ liệu. Khi có nhiều tiến trình cùng truy cập kho dữ liệu, phạm vi bảo vệ còn phải vượt ra ngoài một JVM.

Java cung cấp nhiều cơ chế khóa, nhưng chúng bảo vệ những phạm vi khác nhau:

- **synchronized và monitor:** phối hợp các luồng dùng cùng monitor trong một JVM.
- **ReentrantLock và các lớp trong java.util.concurrent.locks:** phối hợp các luồng trong JVM thông qua một đối tượng khóa dùng chung.
- **FileLock:** yêu cầu hệ điều hành/provider khóa một vùng của tệp để phối hợp các tiến trình cùng tuân thủ giao thức khóa.

Một ReentrantLock không tự ngăn một tiến trình Java khác hoặc một chương trình native sửa cùng tệp. Ngược lại, FileLock cũng không thay thế khóa trong JVM, vì Java định nghĩa file lock theo phạm vi toàn JVM và các yêu cầu khóa vùng chồng lấn từ cùng JVM có thể ném OverlappingFileLockException thay vì chờ nhau.

Một thiết kế an toàn thường kết hợp cả hai tầng:

1. Khóa trong JVM để điều phối các luồng và các instance repository trong cùng tiến trình.
2. FileLock trên một tệp khóa ổn định để phối hợp các tiến trình khác.
3. Thực hiện toàn bộ vùng tới hạn dưới hai khóa, từ lúc đọc trạng thái hiện tại đến lúc ghi và công bố trạng thái mới.

## 2. Những gì synchronized bảo vệ

synchronized khóa một monitor gắn với một đối tượng hoặc một lớp. Chỉ các luồng tranh chấp cùng monitor mới phải chờ nhau.

~~~java
final class CounterStore {
    private long nextSequence;

    public synchronized long nextSequence() {
        return ++nextSequence;
    }
}
~~~

Trong ví dụ này, các luồng gọi nextSequence() trên cùng một instance CounterStore được tuần tự hóa. Nếu tạo hai instance khác nhau, mỗi instance có monitor riêng và hai luồng có thể chạy đồng thời.

Dùng synchronized trên phương thức static sẽ khóa monitor của đối tượng Class tương ứng:

~~~java
final class GlobalCounter {
    private static long next;

    public static synchronized long nextSequence() {
        return ++next;
    }
}
~~~

Monitor của GlobalCounter.class chỉ điều phối các luồng trong cùng JVM. Một tiến trình khác có lớp GlobalCounter riêng và monitor riêng, nên không bị khóa bởi monitor trong tiến trình hiện tại.

Ngoài mutual exclusion, synchronized còn tạo quan hệ happens-before giữa thao tác unlock và lần lock tiếp theo trên cùng monitor. Điều này giúp các luồng trong JVM nhìn thấy thay đổi bộ nhớ theo Java Memory Model.

Tuy nhiên, happens-before không đồng nghĩa dữ liệu đã được ghi xuống thiết bị lưu trữ. Khóa bộ nhớ và đồng bộ I/O là hai vấn đề khác nhau.

## 3. ReentrantLock bảo vệ các luồng trong JVM

ReentrantLock cho phép điều khiển rõ hơn thời gian chờ, thử lấy khóa, fairness và điều kiện chờ:

~~~java
import java.util.concurrent.locks.ReentrantLock;

final class InMemoryState {
    private final ReentrantLock lock = new ReentrantLock();
    private long generation;

    long advance() {
        lock.lock();
        try {
            return ++generation;
        } finally {
            lock.unlock();
        }
    }
}
~~~

Luôn đặt unlock() trong finally để giải phóng khóa kể cả khi thân vùng tới hạn ném ngoại lệ.

Một số phương thức thường dùng:

| Phương thức | Hành vi |
| --- | --- |
| lock() | Chờ cho đến khi lấy được khóa |
| lockInterruptibly() | Có thể hủy việc chờ khi luồng bị interrupt |
| tryLock() | Thử lấy ngay, trả false nếu chưa lấy được |
| tryLock(timeout, unit) | Chờ tối đa khoảng thời gian được chỉ định |
| unlock() | Nhả một lần giữ khóa |
| isHeldByCurrentThread() | Kiểm tra luồng hiện tại có giữ khóa không |

ReentrantLock là khóa tái nhập: luồng đang giữ khóa có thể lấy lại chính khóa đó. Mỗi lần lấy thành công phải có một lần unlock tương ứng.

Đối với dữ liệu tệp, ReentrantLock chỉ đủ nếu mọi thao tác truy cập đều diễn ra trong cùng JVM và cùng dùng một đối tượng khóa. Khi có nhiều tiến trình, cần thêm cơ chế khóa liên tiến trình.

## 4. Phạm vi của FileLock

FileLock thuộc package java.nio.channels. Nó đại diện cho một khóa trên một vùng byte của tệp, được yêu cầu thông qua FileChannel.

~~~java
FileLock lock = channel.lock();
~~~

Lời gọi lock() yêu cầu khóa độc quyền trên toàn bộ tệp và có thể chờ nếu tiến trình khác đang giữ khóa xung đột. Có thể chỉ định vùng byte cụ thể:

~~~java
FileLock lock = channel.lock(position, size, shared);
~~~

Trong đó:

- position là offset byte bắt đầu, không âm.
- size là số byte trong vùng khóa.
- shared là true nếu yêu cầu khóa chia sẻ; false nếu yêu cầu khóa độc quyền.

Khóa vùng không nhất thiết phải nằm trong phần dữ liệu hiện có. Một số hệ thống cho phép khóa vùng vượt quá EOF. Điều này hữu ích khi định nghĩa vùng khóa riêng, nhưng phải thống nhất chính xác offset và kích thước giữa các tiến trình.

FileLock có thể được giải phóng bằng release() hoặc khi channel sở hữu nó được đóng. FileLock triển khai AutoCloseable, vì vậy có thể quản lý bằng try-with-resources.

## 5. FileLock không phải khóa luồng trong JVM

Đây là điểm dễ gây lỗi nhất khi dùng FileLock:

- File lock được giữ thay mặt cho toàn bộ JVM.
- File lock không được thiết kế để thay thế khóa giữa các luồng trong cùng JVM.
- Nếu JVM đã giữ một khóa chồng lấn trên cùng tệp, một yêu cầu khóa chồng lấn khác từ cùng JVM có thể ném OverlappingFileLockException.
- Hai luồng trong cùng JVM không nên dựa vào việc gọi channel.lock() lần lượt để tự chờ nhau.

Ví dụ không an toàn khi hai thread cùng chạy:

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    updateStore();
}
~~~

Nếu hai thread cùng yêu cầu vùng khóa chồng lấn trong cùng JVM, thread thứ hai có thể nhận OverlappingFileLockException. Nó không nhất thiết chờ thread thứ nhất nhả khóa như cách nhiều người mong đợi.

Cách đúng là dùng khóa trong JVM trước, rồi mới lấy FileLock:

~~~text
Thread A ----+
             +--> ReentrantLock trong JVM
Thread B ----+             |
                           v
                    FileChannel.lock()
                           |
                           v
                    vùng tới hạn trên tệp
                           |
                           v
                    nhả FileLock
                           |
                           v
                    nhả ReentrantLock
~~~

Khóa trong JVM tuần tự hóa các thread. FileLock phối hợp với các process khác. Thứ tự lấy khóa phải giống nhau ở mọi đường code để tránh deadlock.

## 6. Khóa tệp có thể là advisory hoặc phụ thuộc nền tảng

FileLock yêu cầu provider và hệ điều hành áp dụng khóa. Cách các chương trình khác bị ảnh hưởng phụ thuộc nền tảng:

- Trên nhiều hệ thống Unix, file lock thường mang tính advisory: tiến trình khác có thể vẫn đọc/ghi nếu nó không kiểm tra hoặc không tuân thủ khóa.
- Trên một số nền tảng, hệ điều hành có thể thực thi hạn chế truy cập đối với một số thao tác I/O.
- Hệ thống tệp mạng, container và provider tùy chỉnh có thể có hành vi khác với filesystem cục bộ.

Vì vậy, không nên giả định FileLock tự ngăn mọi chương trình sửa tệp. Nó là một giao thức phối hợp. Mọi writer và reader tham gia phải cùng khóa đúng tệp, đúng vùng và đúng thứ tự.

Nếu một chương trình bên ngoài bỏ qua khóa advisory rồi ghi trực tiếp vào tệp, ứng dụng Java không thể dựa vào FileLock để ngăn thay đổi đó. Cần kiểm soát quyền truy cập hệ thống, quyền thư mục và các writer tham gia.

## 7. Dùng một lock file ổn định

Với kho dữ liệu có thể được cập nhật bằng cách ghi tệp tạm rồi atomic move thay thế tệp chính, không nên khóa trực tiếp tệp dữ liệu rồi thay thế chính đường dẫn đó.

FileLock gắn với đối tượng tệp mà channel đã mở. Khi tệp dữ liệu bị đổi tên/thay thế, đường dẫn có thể trỏ đến một đối tượng tệp mới trong khi khóa vẫn gắn với đối tượng cũ. Một tiến trình khác mở đường dẫn mới có thể không tranh chấp cùng khóa.

Nên dùng một lock file riêng, ổn định:

~~~text
data/
  store.lock       <- khóa liên tiến trình, không thay thế hoặc xóa
  state.dat        <- dữ liệu có thể được thay thế nguyên tử
  .state-abc.tmp   <- tệp tạm trong lúc cập nhật
~~~

Tất cả tiến trình phải khóa cùng store.lock. Dữ liệu state.dat có thể được ghi vào tệp tạm rồi công bố, trong khi khóa vẫn nằm trên store.lock và không thay đổi đối tượng tệp.

Quy tắc quan trọng:

- Tạo lock file một lần và giữ nó ổn định.
- Không xóa lock file sau khi nhả khóa.
- Không thay lock file bằng atomic move.
- Không tạo nhiều tên lock khác nhau cho cùng một kho dữ liệu.
- Tất cả tiến trình phải dùng cùng đường dẫn lock và cùng quy ước vùng khóa.

Sự tồn tại của store.lock không có nghĩa là tệp đang bị khóa. Khóa thực tế do hệ điều hành quản lý; lock file có thể tồn tại liên tục ngay cả khi không có tiến trình nào giữ khóa.

## 8. Kết hợp ReentrantLock và FileLock

Ví dụ sau dùng một ReentrantLock dùng chung trong JVM, sau đó lấy khóa độc quyền trên lock file. Hàm callback chạy trong vùng tới hạn:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class StoreLock {
    @FunctionalInterface
    interface IOAction {
        void run() throws IOException;
    }

    // Mọi instance trong JVM phải dùng chung khóa này cho cùng kho dữ liệu.
    private static final ReentrantLock JVM_LOCK = new ReentrantLock();

    static void withExclusiveLock(Path lockPath, IOAction action)
            throws IOException, InterruptedException {

        Path absoluteLock = lockPath.toAbsolutePath().normalize();
        Path parent = absoluteLock.getParent();
        if (parent != null) {
            Files.createDirectories(parent);
        }

        JVM_LOCK.lockInterruptibly();
        try (FileChannel channel = FileChannel.open(
                    absoluteLock,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
             FileLock fileLock = channel.lock()) {

            if (!fileLock.isValid()) {
                throw new IOException("File lock không còn hợp lệ");
            }

            action.run();
        } finally {
            JVM_LOCK.unlock();
        }
    }
}
~~~

Cách gọi:

~~~java
StoreLock.withExclusiveLock(lockPath, () -> {
    Snapshot current = readSnapshot(dataPath);
    Snapshot updated = applyChange(current, command);
    publishSnapshotAtomically(dataPath, updated);
});
~~~

Các hàm readSnapshot(), applyChange() và publishSnapshotAtomically() đại diện cho logic của repository. Điều quan trọng là toàn bộ thao tác đọc-sửa-ghi-công bố nằm bên trong callback, không nhả khóa giữa chừng.

Nếu chỉ khóa phần write mà đọc trạng thái cũ ở ngoài vùng khóa, hai tiến trình vẫn có thể cùng đọc một phiên bản, sau đó lần lượt ghi đè nhau. Đây là lost update.

Ví dụ trên dùng một khóa tĩnh duy nhất để minh họa và đơn giản hóa. Ứng dụng có nhiều kho dữ liệu có thể dùng registry ConcurrentHashMap<Path, ReentrantLock> để có khóa riêng cho từng lock file. Registry phải chuẩn hóa đường dẫn nhất quán, được chia sẻ bởi mọi repository instance trong JVM và có chính sách quản lý vòng đời để không tăng bộ nhớ vô hạn.

toAbsolutePath().normalize() chỉ chuẩn hóa thành phần đường dẫn, không hợp nhất mọi alias do symbolic link hoặc hard link. Các tiến trình cần thống nhất đường dẫn lock; tốt nhất cấu hình một đường dẫn canonical duy nhất và không truy cập cùng kho qua nhiều alias.

## 9. Dùng tryLock khi không muốn chờ vô hạn

lock() chờ đến khi có thể lấy khóa. Nếu ứng dụng cần từ chối nhanh hoặc có timeout, có thể dùng tryLock():

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryAcquire(Path lockPath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE)) {

        FileLock lock;
        try {
            lock = channel.tryLock();
        } catch (OverlappingFileLockException e) {
            throw new IOException("JVM hiện tại đã giữ khóa chồng lấn", e);
        }
        if (lock == null) {
            return false; // Một process khác đang giữ vùng khóa xung đột.
        }

        try (FileLock held = lock) {
            performShortOperation();
            return true;
        }
    }
}
~~~

Trong ví dụ này, performShortOperation() là phần công việc minh họa; lockPath phải nằm trong thư mục đã tồn tại. Phương thức mở CREATE để bảo đảm lock file được tạo nếu chưa có, nhưng ứng dụng vẫn phải giữ file này ổn định sau đó.

Đây chỉ là ví dụ phần FileLock; trong ứng dụng thực tế, vẫn cần ReentrantLock dùng chung trong JVM trước khi gọi tryLock().

Có hai kết quả khác nhau:

- tryLock() trả về null: không lấy được khóa vì một chương trình khác đang giữ khóa xung đột.
- tryLock() ném OverlappingFileLockException: JVM hiện tại đã giữ một khóa chồng lấn; cần kiểm tra điều phối trong JVM.

Nếu cần timeout, có thể lặp tryLock() với thời gian chờ hữu hạn, backoff và kiểm tra interrupt. Không nên lặp liên tục không nghỉ vì sẽ gây busy-wait và tiêu thụ CPU.

## 10. Khóa chia sẻ và khóa độc quyền

FileLock hỗ trợ yêu cầu khóa chia sẻ và độc quyền:

| Loại khóa | Mục đích | Tương tác |
| --- | --- | --- |
| Shared lock | Cho phép nhiều reader cùng giữ khóa nếu provider hỗ trợ | Xung đột với exclusive lock trên vùng chồng lấn |
| Exclusive lock | Cho phép một writer giữ quyền cập nhật vùng được khóa | Xung đột với shared và exclusive lock chồng lấn |

Ví dụ reader lấy shared lock trên lock file:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

try (FileChannel channel = FileChannel.open(
        lockPath, StandardOpenOption.READ);
     FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {

    if (!lock.isValid()) {
        throw new IOException("Shared lock không còn hợp lệ");
    }

    readConsistentSnapshot(dataPath);
}
~~~

Lock file phải được tạo trước khi reader mở bằng READ. Writer mở cùng lock file với WRITE và lấy exclusive lock. Nếu provider không hỗ trợ shared lock, yêu cầu shared có thể được chuyển thành exclusive; có thể kiểm tra lock.isShared() để biết loại khóa thực tế.

Không nên tự nâng cấp shared lock thành exclusive bằng cách lấy thêm một khóa chồng lấn. Thông thường cần nhả shared lock, lấy exclusive lock rồi đọc lại và xác minh trạng thái vì dữ liệu có thể đã thay đổi trong khoảng trống đó.

Shared lock chỉ hữu ích khi mọi writer tuân thủ giao thức exclusive lock trên cùng lock file. Reader không khóa vẫn có thể quan sát trạng thái không nhất quán nếu writer sửa tệp tại chỗ.

## 11. Khóa toàn bộ tệp hay khóa từng vùng?

Khóa toàn bộ tệp đơn giản hơn:

~~~java
FileLock lock = channel.lock();
~~~

Khóa vùng cho phép nhiều tiến trình làm việc trên các vùng byte không chồng lấn:

~~~java
FileLock lock = channel.lock(recordOffset, recordLength, false);
~~~

Ví dụ, một định dạng có header ở vùng đầu và nhiều record có offset cố định có thể dùng khóa riêng cho từng record. Tuy nhiên, khóa vùng làm giao thức phức tạp hơn:

- Mọi tiến trình phải tính cùng offset và length.
- Các vùng khóa chồng lấn có thể gây chờ hoặc lỗi.
- Thay đổi kích thước record có thể làm offset cũ không còn đúng.
- Cập nhật chỉ mục hoặc metadata chung vẫn cần khóa riêng.
- Cần định nghĩa thứ tự lấy nhiều khóa vùng để tránh deadlock.

Nếu thao tác sửa một record còn cập nhật header, index hoặc checksum tổng, chỉ khóa vùng record có thể chưa đủ. Hãy khóa toàn bộ cấu trúc hoặc dùng thứ tự khóa rõ ràng.

FileLock không tự khóa theo tên record, key nghiệp vụ hay object Java. Nó chỉ khóa vùng byte được yêu cầu.

## 12. Vòng đời khóa và giải phóng tài nguyên

Một khóa phải được giữ trong toàn bộ vùng tới hạn và giải phóng chắc chắn khi thoát.

~~~java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {

    updateStore();
}
~~~

Thứ tự đóng tài nguyên trong try-with-resources là ngược thứ tự khai báo: FileLock được đóng trước, sau đó FileChannel. Việc đóng channel cũng giải phóng các khóa do channel đó giữ.

Trên một số hệ điều hành, đóng bất kỳ channel nào đang mở cùng tệp có thể giải phóng mọi file lock mà JVM giữ trên tệp nền đó, kể cả khóa được lấy qua channel khác. Vì vậy, nên có một chủ sở hữu rõ ràng cho lock channel, không mở/đóng các channel phụ đến cùng lock file trong lúc khóa còn hiệu lực và chỉ đóng channel sau khi mọi vùng khóa đã được giải phóng.

Cần lưu ý:

- Không trả FileLock ra ngoài rồi đóng channel trước khi vùng tới hạn kết thúc.
- Không giữ khóa trong lúc thực hiện tác vụ mạng hoặc thao tác lâu không liên quan đến tệp.
- Không nuốt lỗi release/close nếu nó ảnh hưởng đến hợp đồng thao tác.
- Khi thread bị interrupt hoặc channel bị đóng bất thường, thao tác lấy khóa có thể thất bại bằng IOException phù hợp.
- Sau khi khóa bị release hoặc channel đóng, không tiếp tục dùng FileLock đó như thể vẫn còn quyền bảo vệ.

FileLock.isValid() cho biết đối tượng khóa còn hợp lệ theo API. Nó không thay thế việc xử lý IOException và không chứng minh mọi chương trình bên ngoài đều tôn trọng khóa.

## 13. Khóa được giải phóng khi process gặp sự cố

FileLock do hệ điều hành/provider quản lý. Khi tiến trình kết thúc hoặc hệ điều hành đóng các file handle tương ứng, khóa thường được giải phóng theo cơ chế nền tảng. Điều này khác với một lock file dạng cờ mà ứng dụng tự ghi PID vào rồi xóa khi thoát.

Không nên dùng sự tồn tại của một tệp store.lock làm dấu hiệu process đang chạy. Nếu process crash, file vẫn còn trên đĩa dù khóa hệ điều hành đã được giải phóng.

Có thể ghi thông tin chẩn đoán như PID, hostname hoặc thời điểm bắt đầu vào lock file, nhưng thông tin đó không phải bằng chứng quyền sở hữu. PID có thể được tái sử dụng, máy có thể khởi động lại và dữ liệu chẩn đoán có thể cũ.

Nếu cần phát hiện chủ sở hữu, hãy coi metadata đó là thông tin quan sát. Việc quyết định có được vào vùng tới hạn hay không phải dựa trên FileLock thành công.

## 14. Không xóa hoặc thay thế lock file

Một lỗi phổ biến là xóa lock file sau khi nhả khóa để thư mục gọn hơn:

~~~text
Process A: lock store.lock
Process A: unlock store.lock
Process A: delete store.lock
Process B: open store.lock cũ hoặc đang chờ
Process C: tạo store.lock mới
~~~

Sau khi đường dẫn được tạo lại, hai tiến trình có thể đang làm việc với hai đối tượng tệp khác nhau. Khóa trên đối tượng cũ không nhất thiết xung đột với khóa trên đối tượng mới. Điều này có thể phá vỡ toàn bộ giao thức liên tiến trình.

Vì vậy, lock file nên là một phần ổn định của cấu trúc kho dữ liệu. Có thể giữ nó rỗng hoặc chứa metadata chẩn đoán, nhưng không được thay thế hoặc xóa trong lúc các tiến trình có thể đang dùng kho.

Nếu cần di chuyển kho dữ liệu, phải có quy trình dừng mọi tiến trình, bảo đảm không còn lock holder, di chuyển cả dữ liệu và lock file, rồi cấu hình mọi tiến trình dùng cùng vị trí mới.

## 15. Tránh lost update bằng cách khóa toàn bộ chu trình

Giả sử hai tiến trình cùng tăng một bộ đếm lưu trong tệp:

~~~text
Giá trị ban đầu: 10

Process A đọc 10
Process B đọc 10
Process A ghi 11
Process B ghi 11

Kết quả: 11
Kết quả đúng mong muốn: 12
~~~

Cả hai tiến trình đều ghi một giá trị hợp lệ, nhưng cập nhật của A bị mất. Đây là lost update.

Khóa phải bao phủ toàn bộ chu trình:

~~~text
Lấy JVM lock
    |
    v
Lấy FileLock
    |
    v
Đọc giá trị hiện tại
    |
    v
Tính giá trị mới
    |
    v
Ghi và force / publish
    |
    v
Nhả FileLock
    |
    v
Nhả JVM lock
~~~

Nếu chỉ khóa thao tác write, hai tiến trình vẫn có thể đọc cùng giá trị cũ trước khi lấy khóa. Khi lấy khóa xong, mỗi bên lần lượt ghi kết quả dựa trên snapshot đã lỗi thời.

Một nguyên tắc dễ nhớ: mọi thao tác có quan hệ phụ thuộc với nhau phải nằm trong cùng vùng tới hạn. Với read-modify-write, vùng tới hạn bắt đầu trước lần đọc và kết thúc sau khi trạng thái mới đã được ghi/công bố theo giao thức.

## 16. FileLock không thay thế atomicity và durability

Khóa chỉ điều phối ai được thực hiện thao tác trong vùng tới hạn. Nó không tự làm cho thao tác ghi nguyên tử hoặc bền vững.

| Cơ chế | Giải quyết |
| --- | --- |
| ReentrantLock | Điều phối thread trong cùng JVM |
| FileLock | Điều phối process tuân thủ giao thức trên vùng tệp |
| Tệp tạm + atomic move | Công bố snapshot theo một bước nếu provider hỗ trợ |
| FileChannel.force(true) | Yêu cầu đồng bộ nội dung và metadata tệp |
| Checksum | Phát hiện một số dạng hỏng hoặc ghi thiếu |
| Journal/commit marker | Hỗ trợ xác định trạng thái cập nhật và phục hồi |

Một quy trình cập nhật an toàn có thể là:

1. Lấy JVM lock.
2. Lấy FileLock trên lock file ổn định.
3. Đọc và xác minh snapshot hiện tại.
4. Tạo snapshot mới.
5. Ghi tệp tạm và force.
6. Atomic move để công bố.
7. Đồng bộ metadata thư mục nếu nền tảng hỗ trợ và hợp đồng durability yêu cầu.
8. Nhả FileLock.
9. Nhả JVM lock.

Nếu force hoặc move thất bại, không báo thành công. Khi phục hồi, kiểm tra snapshot và checksum để xác định bản hợp lệ.

## 17. Hành vi trên filesystem mạng và môi trường triển khai

Không nên mặc định FileLock hoạt động giống nhau trên mọi nơi lưu trữ:

- Filesystem cục bộ thường có hành vi khóa được hỗ trợ trực tiếp bởi hệ điều hành.
- Network file system phụ thuộc server, protocol, client và cấu hình mount.
- Một số volume trong container có thể dùng lớp lưu trữ bên dưới với semantics khác.
- Filesystem đồng bộ hóa hoặc cloud-backed có thể có độ trễ và cách triển khai khóa riêng.

Cần kiểm thử trên đúng filesystem và nền tảng production. Nếu nhiều máy cùng ghi một kho trên network share, cần xác minh khóa có thực sự được phối hợp xuyên máy hay không. Nếu không có bảo đảm đáng tin cậy, nên dùng một service/leader duy nhất làm writer hoặc một hệ thống lưu trữ có cơ chế giao dịch phù hợp.

FileLock cũng không phải cơ chế phân tán tổng quát. Nó không cung cấp lease có fencing token, không giải quyết split-brain và không tự phát hiện một tiến trình bị treo nhưng vẫn giữ tài nguyên theo cách ứng dụng mong đợi.

## 18. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Chỉ dùng synchronized | Process khác không bị điều phối | Kết hợp FileLock trên lock file chung |
| Chỉ dùng FileLock cho thread | OverlappingFileLockException trong cùng JVM | Dùng ReentrantLock dùng chung trước FileLock |
| Mỗi repository instance có ReentrantLock riêng | Các instance trong cùng JVM vẫn chạy song song | Dùng registry khóa theo kho/path |
| Khóa trực tiếp tệp sẽ bị atomic replace | Khóa có thể gắn với đối tượng tệp cũ | Dùng lock file riêng, ổn định |
| Xóa lock file sau khi release | Process khác có thể khóa đối tượng tệp khác | Giữ lock file lâu dài |
| Chỉ khóa thao tác write | Lost update khi hai process cùng đọc giá trị cũ | Khóa toàn bộ read-modify-write |
| Dùng tryLock nhưng không xử lý null | Tiếp tục thao tác dù chưa có khóa | Dừng hoặc retry có timeout/backoff |
| Bỏ qua OverlappingFileLockException | Lỗi điều phối trong JVM bị che giấu | Xử lý như lỗi thiết kế hoặc tranh chấp cùng JVM |
| Giả định mọi process đều tuân thủ khóa | Writer ngoài có thể sửa tệp | Kiểm soát quyền truy cập và giao thức |
| Giữ khóa trong lúc chờ mạng | Tăng contention và dễ nghẽn | Giữ critical section ngắn |
| Dùng khóa vùng nhưng offset không thống nhất | Hai writer có thể không khóa cùng vùng | Định nghĩa layout và đơn vị byte chung |
| Dựa vào lock file tồn tại để nhận diện process | Nhận diện sai sau crash | Dựa vào trạng thái FileLock thực tế |

## 19. Kiểm thử khóa trong JVM và giữa các tiến trình

Cần kiểm thử hai phạm vi riêng biệt:

| Bài kiểm thử | Điều cần xác minh |
| --- | --- |
| Hai thread dùng cùng ReentrantLock | Critical section không chồng lấn |
| Hai repository instance trong cùng JVM | Registry khóa chia sẻ đúng đối tượng |
| Hai thread cùng gọi FileChannel.lock() trên vùng chồng lấn | Không giả định thread thứ hai sẽ tự chờ; xử lý OverlappingFileLockException |
| Hai process cùng khóa một lock file | Chỉ một process giữ exclusive lock tại một thời điểm |
| Một process giữ khóa, process khác gọi tryLock | Nhận null hoặc hành vi provider được ghi nhận |
| Process bị kill khi đang giữ khóa | OS giải phóng lock khi handle được đóng |
| Lock file bị thay thế trong lúc chạy | Test chứng minh vì sao phải cấm thay thế |
| Hai process cùng tăng bộ đếm | Không mất cập nhật |
| Reader dùng shared lock và writer dùng exclusive lock | Reader/writer tuân thủ cùng lock protocol |
| Filesystem mạng | Semantics khóa được xác minh trên môi trường triển khai |
| Writer crash trong lúc publish | Snapshot cũ/mới được xác minh theo giao thức atomic publish |

Một test đa tiến trình nên khởi chạy hai JVM độc lập cùng trỏ đến một thư mục tạm. Mỗi process lặp nhiều lần thao tác tăng bộ đếm dưới cùng lock file. Sau khi cả hai kết thúc, đọc kết quả và so sánh với tổng số lần tăng kỳ vọng.

Không chỉ kiểm tra kết quả cuối. Có thể ghi lại thời điểm lấy/nhả khóa, PID và sequence để phát hiện vùng tới hạn chồng lấn. Không dùng một biến static trong test làm bằng chứng cho khóa liên tiến trình vì hai JVM có bộ nhớ riêng.

## 20. Checklist trước khi đưa vào ứng dụng

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Có nhiều thread trong cùng JVM không? | Có ReentrantLock/synchronized dùng chung |
| Có nhiều process cùng truy cập không? | Có FileLock trên cùng lock file |
| Tất cả process dùng cùng đường dẫn khóa không? | Đường dẫn được cấu hình và chuẩn hóa thống nhất |
| Lock file có ổn định không? | Không bị xóa, rename hoặc thay thế |
| Vùng khóa có thống nhất không? | Offset và size được định nghĩa rõ |
| Có xử lý OverlappingFileLockException không? | Lỗi được nhận diện, không bị bỏ qua |
| Có timeout hoặc chính sách chờ không? | Caller biết khi nào phải chờ hoặc từ chối |
| Vùng tới hạn bao phủ read-modify-write không? | Không có lost update |
| Khóa được giải phóng khi lỗi không? | try-with-resources và finally đầy đủ |
| Có nhiều filesystem/provider không? | Đã kiểm thử trên môi trường thật |
| Có dùng atomic move hoặc force không? | Được thiết kế riêng ngoài cơ chế khóa |
| Có process ngoài không tuân thủ khóa không? | Quyền truy cập và writer được kiểm soát |

Khóa trong JVM và FileLock giải quyết hai phạm vi phối hợp khác nhau. Khi kết hợp một khóa luồng dùng chung, lock file ổn định, giao thức lấy khóa nhất quán và vùng tới hạn bao trọn read-modify-write, ứng dụng có thể ngăn các tiến trình hợp tác ghi đè trạng thái của nhau. Tính nguyên tử, độ bền và khả năng phục hồi vẫn cần được thiết kế bằng các cơ chế lưu trữ tương ứng.
