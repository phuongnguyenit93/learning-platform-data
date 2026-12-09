# Đánh giá sự tuân thủ khóa của các tiến trình truy cập

Khi nhiều tiến trình Java cùng truy cập một kho dữ liệu dạng tệp, mỗi tiến trình có thể có bộ nhớ, cache và luồng thực thi riêng. Một khóa trong JVM chỉ phối hợp các thread thuộc JVM đó; nó không ngăn một JVM khác hoặc một chương trình khác cùng ghi vào tệp. Để bảo vệ dữ liệu liên tiến trình, các bên cần dùng chung một giao thức khóa ở cấp hệ điều hành hoặc một cơ chế điều phối tương đương.

Tuy nhiên, nhìn thấy một tệp tên `store.lock` trên đĩa không chứng minh rằng có tiến trình đang giữ khóa. Trạng thái khóa thực tế được quản lý bởi hệ điều hành và filesystem provider. Muốn đánh giá các tiến trình có tuân thủ hay không, cần xác định cùng một tài nguyên khóa, phạm vi khóa, thời điểm lấy/nhả, cách xử lý xung đột và kiểm thử bằng các tiến trình độc lập.

Bài này tập trung vào `FileLock` trong Java NIO, cách xây dựng giao thức khóa ổn định, đánh giá hành vi của writer/reader, các giới hạn advisory và khác biệt nền tảng, cùng cách kiểm thử và ghi nhận bằng chứng tuân thủ.

## 1. Tuân thủ khóa nghĩa là gì?

Một giao thức khóa chỉ có hiệu lực khi mọi tiến trình có quyền truy cập dữ liệu đều thực hiện cùng quy tắc. Ví dụ, kho dữ liệu có hai tệp:

```text
data/
  records.bin
  records.lock
```

`records.bin` chứa dữ liệu. `records.lock` là tài nguyên ổn định để các tiến trình phối hợp. Writer phải lấy khóa độc quyền trước khi đọc trạng thái hiện hành, thay đổi dữ liệu và commit. Reader có thể lấy khóa chia sẻ trong lúc đọc nếu filesystem/provider hỗ trợ semantics đó và mọi bên cùng tuân thủ.

Một tiến trình được xem là tuân thủ khi:

- Mở đúng lock file đã được quy định cho tài nguyên dữ liệu.
- Dùng đúng vùng khóa và chế độ shared/exclusive theo giao thức.
- Lấy khóa trước khi bắt đầu phần thao tác cần bảo vệ.
- Giữ khóa trong toàn bộ khoảng thời gian mà trạng thái dùng chung có thể bị thay đổi hoặc quan sát không nhất quán.
- Kiểm tra kết quả lấy khóa và xử lý xung đột đúng cách.
- Nhả khóa bằng `release()` hoặc đóng channel trong mọi đường thoát.
- Không truy cập dữ liệu bằng một đường code khác bỏ qua khóa.
- Tuân thủ cùng giao thức khi chạy ở nhiều JVM hoặc chương trình khác.

Chỉ gọi `FileChannel.lock()` ở một vài đoạn code chưa đủ. Cần chứng minh rằng tất cả đường đọc/ghi liên quan đều nằm trong giao thức.

## 2. Tệp khóa tồn tại không có nghĩa khóa đang được giữ

`FileLock` là trạng thái khóa do hệ điều hành quản lý trên một file region. Tệp được dùng làm lock target thường vẫn tồn tại sau khi tiến trình nhả khóa hoặc kết thúc.

| Quan sát | Có thể kết luận? | Giải thích |
|---|---|---|
| `records.lock` tồn tại | Không thể kết luận có lock đang giữ | File thường được tạo một lần và giữ lại lâu dài |
| `records.lock` không tồn tại | Không thể kết luận không có lock | Tệp có thể chưa được tạo đúng cách; giao thức có thể đang dùng một tài nguyên khác |
| `tryLock()` trả về `null` | Có lock xung đột từ một bên khác theo provider tại thời điểm gọi | Đây là bằng chứng tranh chấp, không cho biết toàn bộ danh tính tiến trình đang giữ |
| `tryLock()` ném `OverlappingFileLockException` | JVM hiện tại đã có lock chồng lấn | Đây là xung đột trong cùng JVM, không phải bằng chứng một JVM khác giữ khóa |
| `FileLock.isValid()` trả về `true` | Đối tượng lock hiện tại vẫn hợp lệ theo API | Không chứng minh mọi process khác đều tuân thủ giao thức |

Không xóa lock file sau khi nhả khóa. Nếu process A đang giữ khóa trên đối tượng tệp cũ, process B chờ trên đối tượng đó, rồi một process khác xóa tên và tạo lại lock file, các tiến trình có thể khóa những đối tượng tệp khác nhau dù dùng cùng một đường dẫn. Quy tắc an toàn là giữ lock file ổn định, không rename hoặc delete nó trong vòng đời kho dữ liệu.

PID, hostname hoặc timestamp được ghi trong lock file chỉ có giá trị chẩn đoán. Chúng có thể cũ sau crash, PID có thể được tái sử dụng và đồng hồ có thể lệch. Không dùng nội dung đó thay cho trạng thái khóa của hệ điều hành.

## 3. Chọn lock file ổn định

Thông thường nên dùng một lock file riêng, có tên ổn định, nằm trong thư mục dữ liệu được bảo vệ:

```text
store/
  data.bin
  data.lock
```

Không nên khóa trực tiếp `data.bin` nếu quy trình cập nhật thay thế nó bằng atomic move. Sau move, đường dẫn `data.bin` có thể trỏ tới một đối tượng tệp mới, trong khi lock vẫn gắn với đối tượng cũ. Lock file riêng không bị thay thế giúp các tiến trình tiếp tục phối hợp trên cùng tài nguyên khóa.

Các tiến trình phải thống nhất:

- Đường dẫn tuyệt đối và cách chuẩn hóa đường dẫn lock.
- Thư mục và file store chứa lock file.
- Tên lock file theo tài nguyên, tenant hoặc shard.
- Phạm vi byte được khóa.
- Quy tắc shared/exclusive.
- Thứ tự lấy nhiều khóa nếu một thao tác chạm nhiều tài nguyên.

Nếu hai tiến trình dùng hai đường dẫn khác nhau tới cùng dữ liệu, ví dụ mỗi bên tạo lock file cạnh một đường dẫn alias khác nhau, chúng có thể vô tình mở hai lock file khác nhau. Nếu hai đường dẫn chỉ là hai tên trỏ tới cùng một đối tượng lock file, chúng có thể vẫn phối hợp; điều cần tránh là tạo ra hai đối tượng lock khác nhau cho cùng một kho dữ liệu. Cần cấu hình một đường dẫn chuẩn và tránh alias không được kiểm soát. Chuẩn hóa chuỗi đường dẫn không phải lúc nào cũng giải quyết được alias do symlink hoặc mount point; cần quản lý cấu trúc thư mục và quyền truy cập.

## 4. Lấy khóa độc quyền bằng `FileChannel.lock()`

`FileChannel.lock()` yêu cầu khóa độc quyền trên toàn bộ tệp. Lời gọi sẽ chờ cho tới khi lấy được khóa hoặc gặp lỗi/interrupt. Ví dụ:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}

static void withExclusiveProcessLock(Path lockPath, IOAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        if (!lock.isValid() || lock.isShared()) {
            throw new IOException("An exclusive lock was not acquired");
        }
        action.run();
    }
}
```

Channel được mở với `READ` và `WRITE` để hỗ trợ cả nhu cầu khóa chia sẻ lẫn độc quyền trong các ví dụ sau. Đối với lock file riêng, không truncate hoặc ghi đè nội dung tệp khi lấy khóa; nội dung của nó không phải cơ chế khóa.

`try-with-resources` bảo đảm `FileLock` được đóng và channel được đóng khi action kết thúc bình thường hoặc ném exception. Đóng lock hoặc channel giải phóng khóa theo hợp đồng API. Không giữ đối tượng `FileLock` sau khi channel đã đóng.

Đoạn code trên chỉ xử lý khóa ở cấp process. Nếu nhiều thread trong cùng JVM gọi đồng thời, chúng có thể nhận `OverlappingFileLockException` thay vì chờ nhau. Cần thêm khóa trong JVM quanh thao tác lấy `FileLock`.

## 5. Phối hợp thread trong JVM và process bên ngoài

`FileLock` được giữ thay mặt cho toàn bộ JVM, không phải một thread riêng lẻ. Vì vậy, nó không phải cơ chế thay thế `synchronized`, `ReentrantLock` hoặc `ReentrantReadWriteLock` khi phối hợp thread trong cùng tiến trình.

Ví dụ dưới đây dùng một khóa JVM cho một tài nguyên và `FileLock` để phối hợp với các JVM khác:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class LockedStore {
    private final Path lockPath;
    private final ReentrantLock jvmGate = new ReentrantLock();

    LockedStore(Path lockPath) {
        this.lockPath = lockPath;
    }

    void update(IOAction operation) throws IOException {
        jvmGate.lock();
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock processLock = channel.lock()) {
            if (!processLock.isValid() || processLock.isShared()) {
                throw new IOException("Exclusive process lock is invalid");
            }
            operation.run();
        } finally {
            jvmGate.unlock();
        }
    }
}
```

Ví dụ giả định một `LockedStore` dùng chung cho mọi thread trong JVM và quản lý một lock path. Nếu ứng dụng tạo nhiều instance cho cùng một lock file, các instance phải dùng chung một khóa JVM tương ứng; nếu không, xung đột chồng lấn vẫn có thể xảy ra trong cùng JVM.

Trong ứng dụng nhiều tài nguyên, có thể quản lý khóa JVM theo lock key bằng một registry có vòng đời được kiểm soát. Không tạo map khóa vô hạn cho các tên tùy ý mà không có chính sách thu hồi.

## 6. Shared lock và exclusive lock

Khóa chia sẻ cho phép nhiều reader cùng giữ khóa trong khi không có writer giữ khóa xung đột. Khóa độc quyền loại trừ cả reader và writer khác trong cùng vùng khóa.

| Hoạt động | Chế độ khóa thường dùng | Điều kiện |
|---|---|---|
| Chỉ đọc snapshot và không thay đổi dữ liệu | Shared | Tất cả writer dùng exclusive trên cùng vùng |
| Read-modify-write | Exclusive | Giữ khóa từ trước khi đọc trạng thái tới sau commit |
| Thay thế tệp hoặc cập nhật index | Exclusive | Giữ khóa xuyên suốt publish và cập nhật metadata liên quan |
| Kiểm tra trạng thái không thay đổi | Shared | Kết quả không được dùng để quyết định một ghi sau khi đã nhả khóa nếu không kiểm tra lại |

Ví dụ lấy shared lock trên vùng toàn tệp:

Giả sử lock file đã được tạo trong bước khởi tạo kho và được giữ ổn định. Reader chỉ cần mở nó ở chế độ đọc; writer mở cùng lock file ở chế độ ghi để lấy exclusive lock.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withSharedLock(Path lockPath, IOAction readAction)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.READ);
         FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {
        if (!lock.isValid() || !lock.isShared()) {
            throw new IOException("Provider did not grant a shared lock");
        }
        readAction.run();
    }
}
```

Trên nền tảng không hỗ trợ shared lock, yêu cầu shared có thể được chuyển thành exclusive. Có thể kiểm tra `lock.isShared()` để biết chế độ thực tế được cấp. Vì vậy, không được giả định nhiều reader chắc chắn chạy đồng thời chỉ vì code yêu cầu `shared=true`.

Nếu reader chỉ lấy một bản sao hoàn chỉnh vào bộ nhớ rồi xử lý sau, có thể nhả shared lock ngay sau khi đọc đủ byte và xác minh snapshot. Nếu reader tiếp tục đọc nhiều tệp phụ thuộc nhau, lock hoặc generation lease phải bao phủ toàn bộ khoảng cần giữ tính nhất quán.

## 7. Khóa vùng byte và giới hạn của region lock

`FileChannel.lock(position, size, shared)` khóa một vùng byte bắt đầu tại `position` với kích thước `size`. Cả hai giá trị phải không âm; cần kiểm tra phép tính offset và end position để tránh overflow.

Ví dụ:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;

static void withRecordLock(
        FileChannel channel,
        long recordOffset,
        long recordSize,
        IOAction action) throws IOException {
    if (recordOffset < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid lock region");
    }
    Math.addExact(recordOffset, recordSize);

    try (FileLock lock = channel.lock(recordOffset, recordSize, false)) {
        if (!lock.isValid() || lock.isShared()) {
            throw new IOException("Exclusive record lock was not acquired");
        }
        action.run();
    }
}
```

Region lock có thể hữu ích khi các tiến trình cập nhật các record độc lập trong cùng một tệp. Nhưng cần xác minh:

- Mọi process tính offset và kích thước record theo cùng định dạng.
- Các vùng có thể giao nhau được khóa nhất quán.
- Header, index, checksum hoặc metadata dùng chung được bảo vệ bằng khóa riêng phù hợp.
- Filesystem thực sự hỗ trợ byte-range lock theo cách ứng dụng cần.

Channel dùng cho exclusive region lock phải được mở để ghi; channel dùng cho shared region lock phải được mở để đọc. Mở `READ` và `WRITE` đáp ứng cả hai yêu cầu nếu quyền filesystem cho phép. Ví dụ `withRecordLock` nhận một channel đã mở phù hợp từ caller.

Trên một số hệ điều hành, khóa tệp có thể áp dụng cho toàn bộ tệp dù ứng dụng yêu cầu vùng byte. Khi đó các vùng khác nhau vẫn tranh chấp. Nếu correctness phụ thuộc vào khóa vùng, phải kiểm thử trên từng file store triển khai; không suy ra tính song song từ API signature.

Khóa vùng cũng không tự ngăn một tiến trình không tuân thủ giao thức ghi vào byte đó. Trên filesystem dùng advisory lock, bên ghi không lấy khóa vẫn có thể làm hỏng dữ liệu.

## 8. `lock()` và `tryLock()` khi có tranh chấp

Hai cách lấy khóa có hành vi khác nhau:

- `lock()` chờ tới khi khóa được cấp hoặc thao tác bị lỗi/interrupt.
- `tryLock()` trả về `null` nếu một process khác đang giữ khóa xung đột tại thời điểm gọi.
- `tryLock()` có thể ném `OverlappingFileLockException` nếu JVM hiện tại đã giữ vùng khóa chồng lấn.
- Cả hai có thể ném `IOException` nếu provider hoặc hệ thống tệp gặp lỗi.

Ví dụ dùng `tryLock()` để không chờ vô hạn:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean tryRunExclusive(Path lockPath, IOAction action)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        final FileLock acquired;
        try {
            acquired = channel.tryLock();
        } catch (OverlappingFileLockException sameJvmConflict) {
            return false;
        }

        if (acquired == null) {
            return false;
        }

        try (FileLock lock = acquired) {
            if (!lock.isValid() || lock.isShared()) {
                throw new IOException("Exclusive lock is not valid");
            }
            action.run();
            return true;
        }
    }
}
```

Ví dụ trả `false` cho cả tranh chấp cùng JVM và trường hợp không lấy được khóa ngay. Trong hệ thống cần phân biệt hai nguyên nhân để chẩn đoán, hãy ghi nhận chúng riêng; không coi `OverlappingFileLockException` là một process khác đang giữ lock.

Nếu dùng retry, cần giới hạn thời gian chờ, số lần thử và backoff. Không retry vô hạn trong vòng lặp nóng vì sẽ tiêu thụ CPU và tạo tải lên filesystem. Với tác vụ có deadline, trả lỗi bận hoặc đưa vào hàng đợi có thể phù hợp hơn.

## 9. Phạm vi khóa phải bao phủ toàn bộ thao tác nghiệp vụ

Một lỗi thường gặp là chỉ khóa quanh lời gọi ghi cuối cùng:

1. Process A đọc generation 10.
2. Process B đọc generation 10.
3. A sửa dữ liệu và ghi generation 11.
4. B sửa bản sao generation 10 rồi ghi đè A.

Không có ghi đồng thời ở cùng thời điểm, nhưng vẫn xảy ra lost update vì hai process không khóa toàn bộ chu trình read-modify-write.

Giao thức an toàn thường là:

1. Lấy exclusive lock.
2. Đọc trạng thái hiện hành sau khi đã lấy khóa.
3. Kiểm tra version/generation hoặc điều kiện nghiệp vụ.
4. Tạo nội dung mới.
5. Ghi tệp tạm, force và validate.
6. Atomic move hoặc commit theo giao thức.
7. Ghi commit metadata cần thiết.
8. Nhả khóa.

Nếu cần giảm thời gian giữ khóa, có thể chuẩn bị một phần dữ liệu bên ngoài lock, nhưng phải đọc lại version và kiểm tra xung đột bên trong lock trước khi commit. Không dùng dữ liệu đã đọc trước lock như thể nó vẫn là trạng thái mới nhất.

## 10. Không được bỏ qua khóa ở đường đọc hoặc ghi phụ

Đánh giá tuân thủ cần lập danh sách mọi đường truy cập:

| Đường truy cập | Có cần khóa? | Cách đánh giá |
|---|---|---|
| API cập nhật chính | Có, exclusive | Kiểm tra lấy khóa trước read-modify-write và giữ tới commit |
| API đọc snapshot | Có, shared hoặc cơ chế snapshot khác | Kiểm tra đọc trong cùng giao thức với writer |
| Tác vụ rebuild index | Có nếu đọc/ghi cùng trạng thái | Kiểm tra lock scope và thứ tự publish |
| Job backup | Cần snapshot/lock hoặc version immutable | Xác minh backup không chụp trạng thái giữa giao dịch |
| Công cụ CLI bảo trì | Có | Xác minh CLI dùng cùng lock path và protocol |
| Script vận hành | Có nếu đọc/ghi dữ liệu đang hoạt động | Kiểm tra script không truy cập trực tiếp bỏ qua lock |
| GC hoặc cleanup | Có cơ chế phối hợp | Kiểm tra không xóa tệp đang được tham chiếu hoặc writer sử dụng |
| Reader chỉ đọc file đã immutable | Có thể không cần giữ lock lâu | Cần generation/lease bảo đảm file chưa bị cleanup |

Một tiến trình có thể tuân thủ ở API chính nhưng vi phạm qua script sửa file trực tiếp, tác vụ backup hoặc một đường code cũ. Hãy kiểm kê toàn bộ actor có quyền đọc/ghi thư mục, không chỉ các class dùng `FileChannel`.

## 11. Lock file và atomic replace

Nếu dữ liệu chính được thay bằng safe replace, hãy khóa một tệp riêng và ổn định:

```text
store/
  records.bin
  records.lock
  .records.pending-xyz
```

Writer lấy `records.lock`, ghi tệp pending, force, validate rồi move pending thành `records.bin`. Sau khi commit xong mới nhả lock. Reader cần đọc dữ liệu nhất quán cũng lấy shared lock trên `records.lock`, hoặc dùng immutable generation/manifest với lease.

Không nên:

- Lấy lock trên `records.bin` rồi rename file đó.
- Xóa `records.lock` khi không thấy process đang chạy.
- Tạo lock file theo PID nên mỗi process dùng một file riêng.
- Dùng một lock path cho writer nhưng một lock path khác cho reader.
- Nhả lock ngay sau move trong khi còn phải cập nhật index hoặc manifest liên quan.

Nếu một giao dịch cập nhật nhiều tệp, cần giữ khóa cho đến khi mọi tệp và manifest được commit theo giao thức. Nhiều lần atomic move riêng lẻ không tạo thành một transaction nguyên tử cho cả nhóm.

## 12. Khóa là advisory hay mandatory?

Hành vi khóa phụ thuộc hệ điều hành, filesystem và provider. Trên nhiều hệ thống Unix, file lock thường mang tính advisory: chỉ những process chủ động kiểm tra và lấy cùng khóa mới phối hợp. Một process khác có thể mở và ghi tệp mà không lấy lock.

Một số môi trường có semantics bắt buộc hoặc kiểm soát truy cập khác, nhưng không nên giả định hành vi đó portable. Ngay cả khi OS có mandatory locking, hành vi cụ thể còn phụ thuộc loại filesystem, cách mở file và cấu hình hệ thống.

Do đó, khóa nên được xem là giao ước giữa các thành phần hợp tác. Để tăng khả năng tuân thủ:

- Giới hạn quyền ghi thư mục cho đúng tài khoản dịch vụ.
- Không cấp quyền sửa trực tiếp cho công cụ không tuân thủ giao thức.
- Đưa lock acquisition vào một lớp storage coordinator duy nhất.
- Yêu cầu CLI, batch, backup và GC gọi qua cùng thư viện hoặc protocol.
- Ghi generation/checksum để phát hiện thay đổi ngoài giao thức.
- Kiểm tra quyền và audit truy cập ở tầng hệ điều hành khi cần bằng chứng mạnh hơn.

File lock không phải ranh giới bảo mật. Một process có quyền ghi file vẫn có thể bỏ qua lock nếu filesystem không bắt buộc khóa.

## 13. Process crash, lock release và stale lock file

Khi một process kết thúc, hệ điều hành thường giải phóng file lock mà process đó giữ. Lock file trên đĩa vẫn còn; đó là điều bình thường và không có nghĩa lock bị kẹt.

Phân biệt:

- **Lock đang được giữ:** OS/provider đang quản lý một vùng khóa có xung đột.
- **Lock file còn tồn tại:** chỉ là tên tệp dùng làm lock target.
- **Transaction còn dang dở:** dữ liệu có thể cần recovery dù file lock đã được giải phóng.

Sau crash, process khác có thể lấy khóa thành công nhưng vẫn phải kiểm tra journal, temp file, commit marker và checksum trước khi tiếp tục. Khóa được giải phóng không có nghĩa dữ liệu giao dịch đã hoàn chỉnh.

Không dùng cách xóa lock file “stale” dựa trên PID hoặc tuổi tệp. Process có thể còn sống nhưng chậm, PID có thể tái sử dụng, và xóa/tạo lại file làm các process khóa hai đối tượng khác nhau. Giữ lock file ổn định; dùng OS lock để xác định tranh chấp và dùng journal/transaction metadata để phục hồi công việc dang dở.

## 14. Đánh giá hành vi khóa của các tiến trình

Không có một API Java portable cho phép liệt kê tất cả process đang giữ lock trên một tệp và xác nhận process nào tuân thủ protocol. `FileLock.isValid()` chỉ mô tả lock object mà JVM hiện tại đang giữ. Vì vậy, đánh giá tuân thủ cần kết hợp kiểm tra mã, kiểm thử hành vi và quan sát vận hành.

Một ma trận đánh giá hữu ích:

| Tiêu chí | Bằng chứng cần thu thập | Dấu hiệu không tuân thủ |
|---|---|---|
| Cùng lock identity | Cấu hình lock path, file store, canonical location | Mỗi process dùng tên hoặc thư mục lock khác nhau |
| Lấy khóa trước truy cập | Trace/log có acquire trước read/write | Đọc hoặc ghi trước khi acquire |
| Đúng mode | Shared cho read tương thích, exclusive cho mutation | Reader và writer dùng vùng/mode không tương thích |
| Đúng lock scope | Thời điểm acquire/release bao phủ transaction | Nhả lock trước khi commit xong |
| Xử lý contention | `lock`, `tryLock`, timeout/backoff và exception được xử lý | Bỏ qua lỗi hoặc tiếp tục thao tác khi không có lock |
| Nhả khóa | `release`/channel close trong mọi đường thoát | Rò rỉ channel hoặc giữ lock không giới hạn |
| Không có đường bypass | Kiểm kê API, CLI, script, backup, GC | Một actor ghi trực tiếp không lấy lock |
| Recovery | Journal, generation và checksum được kiểm tra sau crash | Process lấy được lock rồi coi dữ liệu dở dang là hợp lệ |
| Filesystem support | Kiểm thử trên đúng local/network file store | Chỉ kiểm thử trên máy dev khác môi trường triển khai |

Nên ghi log theo transaction ID, process ID, host, lock key, mode, thời gian bắt đầu chờ, thời gian acquire, thời gian release và kết quả commit. Log giúp phân tích hành vi, nhưng không thay thế bằng chứng từ hệ điều hành hoặc test có kiểm soát.

## 15. Kiểm thử bằng nhiều tiến trình độc lập

Kiểm thử bằng nhiều thread trong cùng JVM không đủ để chứng minh interprocess locking. Nó có thể chỉ kiểm tra `ReentrantLock` hoặc gặp `OverlappingFileLockException`, vốn là cơ chế khác với hai JVM tranh chấp khóa qua hệ điều hành.

Một bài test liên tiến trình nên:

1. Tạo một thư mục tạm trên loại file store cần kiểm thử.
2. Khởi chạy process A, yêu cầu A lấy exclusive lock và giữ trong một khoảng thời gian có điều khiển.
3. Khởi chạy process B, gọi `tryLock()` trên đúng lock path.
4. Xác minh B không lấy được khóa trong lúc A giữ.
5. Cho A nhả khóa hoặc kết thúc process.
6. Xác minh B có thể lấy khóa sau đó.
7. Lặp lại với shared/shared và shared/exclusive nếu cần.
8. Thử crash A khi đang giữ khóa, sau đó xác minh process khác có thể lấy khóa và recovery dữ liệu.

Không dùng `sleep` làm cơ chế đồng bộ duy nhất. Dùng pipe, socket cục bộ, marker file riêng hoặc stdout để process A báo “đã lấy khóa” và process B bắt đầu test sau tín hiệu đó. Marker chỉ điều phối bài test; nó không thay thế lock file trong ứng dụng.

### Kịch bản cần kiểm tra

| Kịch bản | Kết quả mong đợi |
|---|---|
| Hai process cùng lấy exclusive lock | Chỉ một process giữ lock tại một thời điểm |
| Process A giữ exclusive, B gọi `tryLock` | B nhận `null` hoặc kết quả xung đột theo provider |
| Hai process lấy shared lock | Có thể cùng giữ nếu provider hỗ trợ shared lock |
| Shared lock đang giữ, process khác xin exclusive | Process xin exclusive phải chờ hoặc thất bại ngay với `tryLock` |
| A bị kill khi đang giữ lock | OS giải phóng lock khi process kết thúc; process khác có thể acquire |
| Lock file vẫn tồn tại sau A kết thúc | Bình thường; không được xem là stale lock |
| Hai process dùng hai lock path khác nhau | Test phải phát hiện protocol không phối hợp |
| Một process ghi không lấy khóa | Trên advisory lock có thể vẫn ghi được; chứng minh lock không phải security boundary |
| Region lock trên hai vùng không giao nhau | Hành vi đúng theo yêu cầu chỉ khi provider hỗ trợ semantics này |
| Network filesystem bị ngắt kết nối | Lỗi và recovery phải được xác định theo backend; không giả định giống local disk |

## 16. Kiểm tra lỗi và timeout khi lấy khóa

Các lỗi cần được phân biệt:

- `OverlappingFileLockException`: JVM hiện tại đã có lock chồng lấn.
- `FileLockInterruptionException`: thread bị interrupt khi đang chờ khóa.
- `AsynchronousCloseException`: channel bị đóng trong lúc thao tác chờ.
- `NonReadableChannelException` hoặc `NonWritableChannelException`: channel không được mở đúng mode cho loại khóa.
- `IOException`: provider, filesystem hoặc thiết bị gặp lỗi.

Không bắt mọi exception rồi coi như “không có lock”. Khi không lấy được khóa, thao tác dữ liệu cần được dừng hoặc chuyển sang trạng thái retry có giới hạn.

Một chính sách chờ cần xác định:

- Deadline tối đa cho acquire.
- Số lần retry và backoff.
- Hành vi khi thread bị interrupt.
- Metric và log cho thời gian chờ.
- Phản hồi cho caller khi tài nguyên đang bận.

Với `lock()` blocking, có thể thread chờ lâu nếu process giữ khóa quá lâu. Nếu ứng dụng có deadline request, `tryLock()` trong vòng retry có backoff giúp kiểm soát thời gian chờ rõ hơn.

## 17. Khác biệt filesystem và môi trường triển khai

Không nên suy rộng kết quả từ một máy phát triển sang mọi môi trường:

- Local NTFS, ext4, XFS, APFS và filesystem khác có semantics lock/rename khác nhau.
- NFS, SMB và các network filesystem có thể phụ thuộc phiên bản giao thức, mount option, server và client cache.
- Container có thể chia sẻ volume giữa nhiều container; lock phải hoạt động trên volume dùng chung, không chỉ trong namespace riêng.
- Volume đồng bộ hóa hoặc cloud-mounted filesystem có thể không cung cấp semantics giống filesystem cục bộ.
- Provider Java tùy chỉnh có thể triển khai `FileLock` với giới hạn riêng.

Ghi lại môi trường kiểm thử: OS, filesystem, mount options, loại volume, JDK, provider và cấu hình container. Nếu ứng dụng triển khai trên nhiều loại file store, chạy test matrix trên từng loại được hỗ trợ.

Nếu semantics khóa trên network filesystem không đủ mạnh cho yêu cầu correctness, hãy cân nhắc dịch vụ điều phối tập trung, database transaction hoặc một storage backend có locking/transaction semantics rõ ràng.

## 18. Checklist đánh giá tuân thủ khóa

- Tất cả process dùng cùng lock file ổn định cho cùng một tài nguyên?
- Lock file có được giữ lại và không bị rename/delete trong lúc vận hành?
- Mọi reader/writer/CLI/backup/GC có đi qua cùng protocol?
- Writer lấy exclusive lock trước khi đọc trạng thái cần cập nhật?
- Reader dùng shared lock hoặc snapshot/generation có quy tắc rõ?
- Lock region và byte offset có giống nhau giữa các tiến trình?
- Có khóa JVM bổ sung để tránh `OverlappingFileLockException` giữa các thread?
- Có kiểm tra `null`, exception và `isValid()` đúng cách?
- Lock được giữ tới hết commit và nhả trong mọi đường thoát?
- Có tránh dùng PID/timestamp hoặc sự tồn tại của lock file làm bằng chứng khóa?
- Có test bằng hai JVM riêng biệt trên đúng filesystem triển khai?
- Có test crash, contention, shared/exclusive và process bypass?
- Có journal/recovery cho giao dịch dang dở sau khi process chết?
- Có metric/log đủ để điều tra thời gian chờ và xung đột?

## Kết luận

Đánh giá tuân thủ khóa liên tiến trình phải dựa trên giao thức mà tất cả actor cùng thực hiện, không dựa vào việc lock file có tồn tại hay không. Dùng lock file riêng và ổn định, khóa đúng vùng và đúng mode, lấy khóa trước read-modify-write, giữ tới commit rồi nhả bằng `FileLock`/channel. Bổ sung khóa trong JVM vì `FileLock` không thay thế cơ chế phối hợp thread và lock chồng lấn trong cùng JVM có thể ném `OverlappingFileLockException`. Cuối cùng, kiểm thử bằng nhiều process độc lập trên đúng filesystem triển khai, vì advisory semantics, shared lock và region lock có thể khác nhau theo nền tảng. Nếu có actor không tuân thủ hoặc backend không cung cấp semantics cần thiết, phải giới hạn quyền truy cập hoặc chuyển sang cơ chế điều phối mạnh hơn.
