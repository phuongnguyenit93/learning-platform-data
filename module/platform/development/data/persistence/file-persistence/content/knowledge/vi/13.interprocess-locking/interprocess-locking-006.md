# Xử lý vùng khóa chồng lấn trong cùng JVM

Java NIO cung cấp `FileChannel.lock()` và `tryLock()` để phối hợp truy cập tệp giữa các tiến trình. Tuy nhiên, `FileLock` không phải là khóa dành cho từng thread trong một JVM. Các khóa tệp được quản lý thay mặt cho toàn bộ JVM. Nếu một thread đã giữ một vùng khóa và thread khác trong cùng JVM yêu cầu vùng chồng lấn, lời gọi có thể ném `OverlappingFileLockException` thay vì chờ như một khóa thread thông thường.

Điều này thường gây bất ngờ khi mỗi repository tự mở một `FileChannel`, hoặc mỗi lần cập nhật lại tạo một đối tượng `FileLock` mới. Dù hai thread dùng hai channel khác nhau, JVM vẫn nhận biết chúng đang yêu cầu khóa chồng lấn trên cùng tệp. Cách xử lý đúng là phối hợp thread trong JVM trước, rồi mới lấy khóa hệ điều hành để phối hợp với tiến trình khác.

Bài học này giải thích ngữ nghĩa của vùng khóa, nguyên nhân `OverlappingFileLockException`, cách kết hợp `ReentrantLock` với `FileLock`, quản lý khóa theo toàn tệp hoặc byte range, và các lỗi thường gặp khi dùng `tryLock`, shared lock, nested lock hay atomic replace. Mục tiêu là mỗi vùng dữ liệu được bảo vệ bởi một giao thức khóa thống nhất trong JVM và giữa các tiến trình.

## 1. `FileLock` được quản lý ở phạm vi JVM

`FileLock` đại diện cho khóa trên một vùng byte của tệp. Hệ điều hành hoặc filesystem thực hiện cơ chế khóa bên dưới, nhưng Java quản lý các khóa mà tiến trình JVM đang nắm giữ.

Một điểm quan trọng trong hợp đồng Java NIO:

- Khóa tệp được giữ thay mặt cho toàn bộ JVM, không phải riêng thread đã gọi `lock()`.
- `FileLock` không phù hợp để điều phối nhiều thread trong cùng JVM.
- Nếu vùng yêu cầu chồng lấn với khóa đã được JVM giữ, Java có thể ném `OverlappingFileLockException`.
- Nếu một thread khác trong cùng JVM đang chờ lấy khóa trên vùng chồng lấn, một yêu cầu khác cũng có thể ném `OverlappingFileLockException`.
- Với xung đột do một tiến trình khác giữ khóa, `lock()` thường chờ cho đến khi khóa được giải phóng; `tryLock()` có thể trả về `null`.

Vì vậy, không nên dùng riêng `FileChannel.lock()` như thể nó là `synchronized` hoặc `ReentrantLock`. Hãy dùng khóa trong JVM để điều phối các thread, sau đó dùng `FileLock` để phối hợp với process khác.

## 2. Ví dụ tạo ra `OverlappingFileLockException`

Giả sử hai thread cùng mở một lock file và cùng yêu cầu khóa toàn bộ tệp:

```java
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void acquire(Path lockPath) throws Exception {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        performCriticalWork();
    }
}
```

Nếu thread A đang giữ khóa, thread B gọi `acquire()` trên cùng lock file. Dù B tạo một `FileChannel` khác, yêu cầu khóa vẫn chồng lấn với khóa mà JVM đang giữ. Thay vì chờ A như `ReentrantLock`, B có thể nhận `OverlappingFileLockException`.

Đừng sửa lỗi bằng cách bắt exception rồi lập tức lặp lại `lock()` trong vòng lặp bận. Khóa trong JVM vẫn chưa được giải phóng; retry liên tục có thể tiêu thụ CPU và che giấu lỗi thiết kế. Hãy đặt một khóa thread-level trước lời gọi FileLock để thread B chờ đúng cách.

## 3. Vùng khóa là một khoảng byte

Các phương thức positional của `FileChannel` nhận vị trí bắt đầu và kích thước vùng khóa:

```java
FileLock lock = channel.lock(position, size, shared);
FileLock lock = channel.tryLock(position, size, shared);
```

Vùng khóa được mô hình hóa như khoảng byte bắt đầu tại `position` và có `size` byte. Khi mô tả bằng khoảng nửa mở, ta viết `[start, end)` với `end = start + size`.

Trong API `FileChannel.lock(position, size, ...)` và `tryLock(...)`, `size == 0` có nghĩa vùng khóa kéo dài từ `position` đến cuối tệp, kể cả khi tệp được mở rộng hoặc thu nhỏ sau đó. `channel.lock()` tương đương yêu cầu khóa toàn bộ vùng tệp. Khi xây dựng range registry, hãy biểu diễn vùng zero-size như một interval mở đến EOF, không coi nó là vùng rỗng.

Hai vùng `[aStart, aEnd)` và `[bStart, bEnd)` chồng lấn khi:

\[
aStart < bEnd \quad \text{và} \quad bStart < aEnd
\]

Ví dụ:

| Vùng A | Vùng B | Kết quả |
|---|---|---|
| `[0, 100)` | `[50, 150)` | Chồng lấn từ byte 50 đến 99 |
| `[0, 100)` | `[100, 200)` | Không chồng lấn; tiếp giáp tại byte 100 |
| `[20, 40)` | `[25, 30)` | B nằm hoàn toàn trong A |
| `[100, 200)` | `[0, 100)` | Không chồng lấn |
| `[0, 100)` | `[0, 100)` | Cùng một vùng |

Khi tính `end`, cần kiểm tra tràn số. Không cộng `start + size` mà không xác thực nếu các giá trị có thể đến từ dữ liệu bên ngoài. Có thể dùng `Math.addExact(start, size)` để phát hiện overflow.

## 4. `lock()` và `tryLock()` xử lý xung đột khác nhau

| Tình huống | `FileChannel.lock(...)` | `FileChannel.tryLock(...)` |
|---|---|---|
| Vùng đang bị process khác khóa | Chờ đến khi có thể lấy khóa hoặc bị interrupt/đóng channel | Trả `null` nếu khóa không thể lấy ngay |
| Vùng chồng lấn với khóa của cùng JVM | Ném `OverlappingFileLockException` | Cũng có thể ném `OverlappingFileLockException` |
| Không có xung đột | Trả `FileLock` | Trả `FileLock` |
| Lỗi I/O hoặc channel không hợp lệ | Ném ngoại lệ phù hợp | Ném ngoại lệ phù hợp |

`tryLock()` không phải cách né `OverlappingFileLockException`. Nó chỉ tránh chờ đối với xung đột khóa ở tầng hệ điều hành; xung đột vùng khóa do JVM quản lý vẫn cần được điều phối trong tiến trình.

Nếu `tryLock()` trả về `null`, ứng dụng có thể chờ theo chính sách retry có giới hạn, dùng backoff hoặc trả trạng thái bận cho caller. Nếu ném `OverlappingFileLockException`, trước tiên hãy kiểm tra registry khóa trong JVM, phạm vi vùng khóa và việc có thread nào đang chờ cùng vùng hay không.

## 5. Giải pháp cơ bản: khóa trong JVM trước, FileLock sau

Với một lock file cho mỗi tệp logic, cách đơn giản và an toàn là dùng một `ReentrantLock` chung trong JVM. Mỗi thread phải lấy local lock trước khi mở channel và gọi `FileChannel.lock()`.

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class FileLockCoordinator {
    @FunctionalInterface
    interface IOAction<T> {
        T run() throws IOException;
    }

    private final ConcurrentMap<Path, ReentrantLock> localLocks =
            new ConcurrentHashMap<>();

    <T> T withExclusiveLock(Path stableLockFile, IOAction<T> action)
            throws IOException {
        Path key = stableLockFile.toAbsolutePath().normalize();
        ReentrantLock local = localLocks.computeIfAbsent(
                key, ignored -> new ReentrantLock());

        if (local.isHeldByCurrentThread()) {
            throw new IllegalStateException(
                    "Nested acquisition for the same file is not supported");
        }

        try {
            local.lockInterruptibly();
        } catch (InterruptedException interrupted) {
            Thread.currentThread().interrupt();
            throw new IOException("Interrupted while waiting for local lock",
                    interrupted);
        }

        try {
            Path parent = key.getParent();
            if (parent != null) {
                Files.createDirectories(parent);
            }

            try (FileChannel channel = FileChannel.open(
                    key,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock ignored = channel.lock()) {
                return action.run();
            }
        } finally {
            local.unlock();
        }
    }
}
```

Trong ví dụ:

1. `localLocks` ánh xạ một lock-file key sang một `ReentrantLock`.
2. Các thread cùng key phải chờ nhau trong JVM.
3. Chỉ thread đã lấy được local lock mới mở channel và yêu cầu `FileLock`.
4. `FileChannel.lock()` phối hợp với tiến trình khác đang dùng cùng lock file.
5. Khi action kết thúc, `FileLock` được giải phóng và channel đóng; sau đó local lock được nhả.

`FileLockCoordinator` phải là một đối tượng dùng chung trong toàn JVM, chẳng hạn singleton được inject vào các repository. Nếu mỗi repository tự tạo một coordinator riêng, mỗi instance có map riêng và lỗi chồng lấn vẫn có thể xảy ra.

Map trong ví dụ giữ một `ReentrantLock` cho mỗi key và không tự dọn entry. Cách này phù hợp khi số lock file được giới hạn. Nếu ứng dụng tạo lock cho rất nhiều tên tệp động, hãy dùng registry có reference count an toàn hoặc lock striping. Không xóa entry ngay sau `unlock()` nếu chưa tính cả waiter, vì thread đang chờ có thể vẫn giữ reference đến lock cũ.

Trong ví dụ, key chỉ được `toAbsolutePath().normalize()`. Đây là chuẩn hóa cú pháp, không giải quyết symbolic link hoặc mọi alias filesystem. Ứng dụng phải truyền vào một stable lock path đã được canonicalize theo chính sách của storage root. Lock file cần tồn tại ổn định và không bị xóa/tạo lại trong khi các process đang phối hợp.

## 6. Vì sao cần khóa một lock file ổn định?

Nếu dữ liệu được cập nhật bằng cách ghi tệp tạm rồi atomic replace, không nên giữ `FileLock` trên chính tệp dữ liệu sẽ bị thay thế. Channel đang mở có thể tiếp tục tham chiếu file object cũ trong khi tên đường dẫn đã trỏ đến file object mới. Một process khác mở tên đích có thể khóa đối tượng mới và không xung đột với khóa trên đối tượng cũ.

Thay vào đó, dùng một lock file riêng có tên ổn định:

```text
data/
├── state.bin
├── state.bin.tmp-...
└── .locks/
    └── state.bin.lock
```

`state.bin` có thể được thay thế; `state.bin.lock` đại diện cho vị trí logic và không bị đổi tên trong quá trình cập nhật. Tất cả process phải dùng cùng quy tắc ánh xạ tệp dữ liệu sang lock file.

Không xóa lock file ngay sau khi nhả khóa. Nếu một process đang giữ handle đến file object cũ, process khác xóa file và tạo lại cùng tên, hai process có thể khóa hai file object khác nhau. Lock file nên tồn tại lâu dài; việc dọn chúng cần quy trình bảo trì khi chắc chắn không còn process sử dụng.

## 7. Phạm vi local lock nên là toàn tệp hay từng vùng?

Có hai lựa chọn phổ biến:

| Chiến lược | Cách hoạt động | Đánh đổi |
|---|---|---|
| Một local lock cho toàn tệp | Mọi thao tác trên cùng tệp tuần tự hóa trong JVM | Đơn giản, dễ đúng; các vùng byte không liên quan cũng phải chờ |
| Local range-lock manager | Theo dõi các vùng đang dùng và chỉ chặn vùng chồng lấn | Tăng concurrency; cần quản lý interval, waiter, shared/exclusive và vòng đời phức tạp |

Nếu số thao tác ít hoặc tệp nhỏ, khóa toàn tệp thường là lựa chọn tốt. Nếu nhiều thread cập nhật các record độc lập trong một tệp lớn, có thể dùng range-lock manager để cho phép các vùng không chồng lấn hoạt động song song.

Điều quan trọng là local coordinator phải ngăn hai lời gọi `FileChannel.lock` trong cùng JVM cùng yêu cầu vùng chồng lấn. Không thể trông đợi hệ điều hành biến các lời gọi đó thành hai thread chờ nhau.

## 8. Điều phối vùng khóa bằng interval

Một range-lock manager cần theo dõi ít nhất:

- File identity hoặc canonical lock key.
- `position` và `size` của từng yêu cầu.
- Loại khóa: shared hay exclusive.
- Thread đang giữ vùng và các thread đang chờ.
- Trạng thái hủy hoặc interrupt của waiter.
- `FileLock` tương ứng ở tầng hệ điều hành.

Với khóa exclusive, hai vùng chồng lấn không thể cùng được giữ. Với shared lock, nhiều reader về mặt filesystem có thể cùng đọc một vùng nếu provider hỗ trợ; nhưng trong cùng JVM không nên để mỗi reader gọi một `FileChannel.lock(..., true)` chồng lấn riêng. JVM có thể ném `OverlappingFileLockException` ngay cả khi cả hai yêu cầu đều là shared.

Nếu cần nhiều reader trong cùng JVM, một thiết kế nâng cao có thể giữ **một** shared `FileLock` cho vùng tương ứng và dùng bộ đếm reader trong JVM để nhiều thread cùng chia sẻ quyền đọc dưới local `ReadWriteLock`. Chỉ reader đầu tiên mở OS lock; reader cuối cùng rời vùng mới release `FileLock`. Cách này phức tạp hơn và phải xử lý writer chờ, nâng cấp/downgrade khóa và cancellation cẩn thận.

Với ứng dụng không cần concurrency đọc cao, tuần tự hóa mọi yêu cầu khóa chồng lấn bằng một `ReentrantLock` theo tệp là cách dễ kiểm chứng hơn.

## 9. Xác định hai vùng có chồng lấn an toàn

Một hàm kiểm tra interval có thể viết như sau:

```java
static boolean overlaps(long aPosition, long aSize,
                        long bPosition, long bSize) {
    if (aPosition < 0 || bPosition < 0 || aSize < 0 || bSize < 0) {
        throw new IllegalArgumentException("Invalid lock region");
    }

    // Theo FileChannel, size == 0 nghĩa là khóa từ position đến EOF.
    long aEnd = aSize == 0 ? Long.MAX_VALUE : Math.addExact(aPosition, aSize);
    long bEnd = bSize == 0 ? Long.MAX_VALUE : Math.addExact(bPosition, bSize);
    return aPosition < bEnd && bPosition < aEnd;
}
```

Hàm dùng `Math.addExact` để không âm thầm wrap khi phép cộng tràn `long`. Với `size == 0`, nó dùng `Long.MAX_VALUE` làm điểm kết thúc mở gần đúng cho mô hình interval trong registry. Nếu ứng dụng có quy ước riêng về file size hoặc vùng byte, hãy giữ nguyên ngữ nghĩa EOF của API khi chuyển yêu cầu thành lock key.

Ví dụ:

```java
overlaps(0, 100, 50, 20);   // true: [0,100) và [50,70)
overlaps(0, 100, 100, 50);  // false: hai vùng chỉ tiếp giáp
overlaps(10, 10, 12, 2);   // true: vùng thứ hai nằm trong vùng đầu
```

Hàm này chỉ xác định quan hệ giữa hai vùng; nó không tự giải quyết tranh chấp. Registry cần thực hiện kiểm tra và đăng ký vùng trong một critical section duy nhất để hai thread không cùng thấy “chưa có vùng xung đột” rồi đồng thời đăng ký.

## 10. Tránh nested FileLock trên cùng vùng

`ReentrantLock` cho phép cùng thread lấy lại khóa mà nó đang giữ. Điều đó không làm `FileLock` trở thành reentrant. Nếu một hàm đang giữ FileLock gọi lại một hàm khác và hàm đó mở channel rồi yêu cầu FileLock trên vùng chồng lấn, JVM có thể ném `OverlappingFileLockException`.

Ví dụ tình huống lỗi:

```java
withFileLock(lockPath, () -> {
    updateHeader();
    updateRecord(); // Hàm này lại gọi withFileLock(lockPath, ...)
});
```

Nên thiết kế hai lớp API:

- Hàm public lấy khóa và mở transaction, ví dụ `withFileLock(...)`.
- Hàm private thực hiện thao tác khi caller đã giữ khóa, ví dụ `updateRecordWhileLocked(...)`.

Không mở thêm channel và lấy lại cùng FileLock bên trong vùng đã khóa. Nếu cần lồng các thao tác, truyền một context/guard đại diện cho quyền khóa hiện tại hoặc gọi các hàm `...WhileLocked`.

## 11. Dùng `tryLock()` với local coordination

Nếu muốn không chờ vô hạn khi process khác giữ lock, lấy local lock trước rồi mới gọi `tryLock()`:

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE)) {
    FileLock fileLock = channel.tryLock();
    if (fileLock == null) {
        return LockResult.BUSY;
    }

    try (FileLock acquired = fileLock) {
        performCriticalWork();
        return LockResult.ACQUIRED;
    }
}
```

Đoạn mã giả định caller đã giữ `ReentrantLock` tương ứng. Nếu bỏ local lock, hai thread trong cùng JVM vẫn có thể gặp `OverlappingFileLockException` thay vì một thread nhận `BUSY`.

Khi `tryLock()` trả `null`, đó là tín hiệu khóa chưa thể lấy ngay, thường do một process khác đang giữ vùng. Khi ném `OverlappingFileLockException`, hãy coi đó là xung đột nội bộ JVM: có lock hoặc waiter chồng lấn chưa được điều phối. Hai trường hợp cần cách xử lý khác nhau.

Nếu retry, dùng backoff có giới hạn và deadline. Không lặp vô hạn hoặc spin nhanh vì có thể gây starvation và tiêu thụ CPU.

## 12. Shared lock không loại bỏ xung đột trong JVM

`FileChannel.lock(position, size, true)` yêu cầu shared lock. Nếu filesystem hỗ trợ, nhiều process có thể cùng giữ shared lock và writer cần exclusive lock sẽ phải chờ. Nếu không hỗ trợ shared lock, provider có thể chuyển yêu cầu thành exclusive; dùng `FileLock.isShared()` để kiểm tra loại khóa thực tế.

Trong cùng JVM, không nên giả định nhiều thread có thể tự do tạo các shared `FileLock` chồng lấn. Các khóa được quản lý ở phạm vi JVM, nên một yêu cầu chồng lấn khác vẫn có thể ném `OverlappingFileLockException`. Nếu cần nhiều reader đồng thời, hãy dùng local read/write coordination và chia sẻ một OS-level shared lock duy nhất cho nhóm reader, hoặc chấp nhận tuần tự hóa tại JVM.

Không dùng `ReentrantReadWriteLock` theo cách mỗi reader đều gọi `channel.lock(..., true)` riêng cho cùng vùng. Điều đó chỉ cho phép nhiều thread qua local read lock rồi lại tạo nhiều yêu cầu OS lock chồng lấn trong JVM.

## 13. Khóa vùng không chồng lấn có thể chạy song song

Nếu ứng dụng quản lý range-lock manager đúng cách, hai vùng không chồng lấn có thể được khóa độc lập:

```text
Tệp data.bin

byte 0                100               200
    |------------------|------------------|
        Region A             Region B
        [0,100)              [100,200)
```

Ví dụ, thread A cập nhật record ở byte `[0, 100)`, thread B cập nhật record ở byte `[100, 200)`. Hai vùng chỉ tiếp giáp nên không chồng lấn. Filesystem có thể cho phép hai `FileLock` riêng trên các vùng này, nhưng ứng dụng vẫn phải bảo đảm cấu trúc record, checksum, header và index không tạo ra phụ thuộc chung.

Nếu mỗi cập nhật đều thay toàn bộ snapshot bằng atomic move, khóa theo byte range của tệp tạm không bảo vệ được tên đích logic. Khi đó, dùng khóa toàn tệp hoặc lock file theo logical destination.

## 14. Vòng đời `FileLock` và channel

`FileLock` cần được release khi không còn dùng. Có thể gọi `release()` rõ ràng hoặc dùng try-with-resources vì `FileLock` triển khai `AutoCloseable`.

```java
try (FileChannel channel = FileChannel.open(
        lockPath,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE);
     FileLock lock = channel.lock()) {
    doWork();
}
```

Tài nguyên được đóng theo thứ tự ngược: `FileLock` được đóng trước, sau đó channel. Đóng channel cũng giải phóng các khóa gắn với channel, nhưng quản lý `FileLock` rõ ràng giúp thể hiện ranh giới critical section.

Một số nguyên tắc:

- Không trả `FileLock` ra ngoài vùng sở hữu channel nếu caller không quản lý vòng đời rõ ràng.
- Không đóng channel trước khi công việc cần khóa kết thúc.
- Kiểm tra `lock.isValid()` khi cần xác minh khóa còn hiệu lực.
- Nếu channel bị đóng hoặc thread bị interrupt trong lúc chờ, xử lý exception và khôi phục trạng thái interrupt phù hợp.
- Không xóa lock file khi một process khác có thể đang giữ lock trên file object đó.

Khi process kết thúc, hệ điều hành thường giải phóng file lock của process. Tuy vậy, ứng dụng không nên dựa vào crash để giải phóng khóa trong hoạt động bình thường; dùng try-with-resources và `finally`.

## 15. Không nhầm `OverlappingFileLockException` với lock contention từ process khác

Phân loại lỗi giúp chẩn đoán đúng:

| Kết quả | Ý nghĩa thường gặp | Hướng xử lý |
|---|---|---|
| `OverlappingFileLockException` | JVM đã giữ hoặc có thread đang chờ vùng chồng lấn trên cùng tệp | Kiểm tra local registry, key, range và nested lock |
| `tryLock()` trả `null` | Khóa không lấy được ngay, thường do process khác | Trả BUSY hoặc retry có backoff/deadline |
| `FileLockInterruptionException` | Thread bị interrupt trong khi chờ lock | Khôi phục interrupt flag và hủy thao tác |
| `AsynchronousCloseException` | Channel bị đóng khi thao tác khóa đang chờ | Kiểm tra vòng đời channel và cancellation |
| `IOException` | Lỗi mở/khóa tệp hoặc lỗi provider | Ghi nhận nguyên nhân và xử lý theo chính sách storage |

Không bắt `OverlappingFileLockException` rồi coi như “file đang bận bởi process khác”. Điều đó che giấu việc ứng dụng chưa phối hợp thread trong JVM và có thể dẫn đến retry không bao giờ thành công.

## 16. Lock key phải thống nhất cho mọi alias

Local lock registry chỉ có tác dụng khi các caller cùng tài nguyên tra ra cùng key. Các đường dẫn sau có thể đại diện cùng một lock file:

- Relative path và absolute path.
- Đường dẫn có `.` hoặc `..`.
- Symbolic link đến cùng lock file.
- Tên có khác biệt hoa/thường trên filesystem không phân biệt case.

`toAbsolutePath().normalize()` chỉ xử lý một phần alias cú pháp. Với file đã tồn tại, có thể dùng `toRealPath()` theo chính sách follow link. Với file chưa tồn tại, canonicalize thư mục cha đã tồn tại rồi ghép tên cuối. Không tự lowercase đường dẫn vì Linux có thể phân biệt `A.lock` và `a.lock`.

Nếu hai alias tạo ra hai local lock key khác nhau nhưng cùng trỏ đến một lock file, hai thread vẫn có thể yêu cầu FileLock chồng lấn và nhận `OverlappingFileLockException`. Do đó, canonicalization là một phần của cơ chế khóa, không phải tiện ích tùy chọn.

## 17. Khóa theo logical file và khóa theo byte range

Hãy chọn phạm vi khóa theo loại cập nhật:

| Workload | Phạm vi local lock | Phạm vi FileLock |
|---|---|---|
| Ghi snapshot bằng temp + rename | Toàn logical file | Toàn bộ lock file ổn định |
| Append journal với một writer | Toàn journal hoặc một writer queue | Toàn tệp/region append theo protocol |
| Cập nhật record cố định độc lập | Lock theo record/range nếu có range manager | Vùng byte tương ứng |
| Đọc snapshot không sửa | Local read policy hoặc snapshot handle | Shared lock nếu provider hỗ trợ và coordinator quản lý đúng |
| Cập nhật header chung và record | Khóa bao trùm header cùng record hoặc transaction | Vùng lớn đủ bao phủ dữ liệu phụ thuộc |

Đừng chia khóa quá nhỏ nếu các record vẫn phụ thuộc cùng header, checksum tổng, index hoặc sequence. Hai thread ghi hai byte range không chồng lấn vẫn có thể làm hỏng cấu trúc logic nếu một thread thay đổi metadata chung.

## 18. Nhiều tệp và thứ tự lấy khóa

Một giao dịch có thể cần nhiều lock file, ví dụ khóa snapshot và index. Nếu thread A lấy khóa X rồi Y, trong khi thread B lấy Y rồi X, cả hai có thể deadlock ở local lock hoặc chờ nhau ở file lock.

Quy định một thứ tự toàn cục:

1. Tạo canonical key cho mọi lock file cần thiết.
2. Loại bỏ key trùng.
3. Sắp xếp theo thứ tự ổn định do ứng dụng định nghĩa.
4. Lấy local lock theo thứ tự đó.
5. Lấy FileLock theo cùng thứ tự.
6. Thực hiện giao dịch và nhả tài nguyên theo thứ tự ngược.

Nếu một bước lấy FileLock thất bại, phải nhả các khóa đã lấy trước đó. Không giữ một phần lock vô thời hạn trong khi chờ một lock khác.

## 19. Kiểm thử `OverlappingFileLockException`

Kiểm thử cần tái hiện xung đột trong cùng JVM, không chỉ kiểm tra hai process:

1. Tạo một tệp khóa tạm.
2. Mở channel A và lấy khóa vùng `[0, 100)`.
3. Mở channel B trong cùng JVM và yêu cầu khóa `[50, 150)`.
4. Xác minh yêu cầu thứ hai ném `OverlappingFileLockException`.
5. Release khóa A và xác minh channel B có thể lấy khóa sau đó.

Có thể thêm các trường hợp:

| Trường hợp | Kết quả cần xác minh |
|---|---|
| Hai vùng chồng lấn, hai channel trong cùng JVM | Yêu cầu thứ hai bị phát hiện là overlapping |
| Hai vùng không chồng lấn | Có thể lấy đồng thời nếu provider hỗ trợ vùng khóa độc lập |
| Hai thread dùng coordinator chung | Thread thứ hai chờ local lock, không tạo overlapping exception |
| Hai coordinator riêng trong cùng JVM | Có thể tái hiện lỗi do registry không dùng chung |
| Nested acquisition cùng key | Bị từ chối hoặc tái sử dụng context hiện tại, không lấy FileLock lần hai |
| `tryLock()` bị process khác giữ | Trả `null` hoặc xử lý theo provider |
| Thread bị interrupt khi chờ local lock | Không rò reference hoặc giữ khóa; interrupt flag được khôi phục |
| Channel đóng | FileLock mất hiệu lực và được giải phóng theo hợp đồng |
| Hai process dùng cùng lock file | Process thứ hai chờ hoặc nhận BUSY theo API |

Dùng `CountDownLatch` hoặc `CyclicBarrier` để đồng bộ thread trong kiểm thử. Không dựa vào `Thread.sleep()` để đoán thread nào đang giữ lock. Đảm bảo mọi channel và FileLock được đóng trong `finally` hoặc try-with-resources.

## 20. Checklist xử lý vùng khóa chồng lấn

Trước khi triển khai, hãy xác nhận:

- Đã hiểu `FileLock` được quản lý ở phạm vi JVM chưa?
- Mọi thread có lấy local lock trước khi gọi `FileChannel.lock/tryLock` không?
- Registry khóa có được dùng chung bởi toàn bộ repository trong JVM không?
- Lock key có canonicalize để alias không tạo local lock riêng không?
- Lock file có ổn định và tách khỏi tệp dữ liệu bị atomic replace không?
- Các vùng byte có được xác định và kiểm tra overflow không?
- Local coordinator có chặn mọi yêu cầu chồng lấn, kể cả shared lock không?
- Có nested acquisition khiến cùng thread yêu cầu FileLock lần hai không?
- Có phân biệt `OverlappingFileLockException` với `tryLock() == null` không?
- Có xử lý interrupt, timeout, release và channel close đúng cách không?
- Nhiều khóa có thứ tự lấy thống nhất để tránh deadlock không?
- Có kiểm thử hai thread trong cùng JVM và hai process riêng biệt không?

`OverlappingFileLockException` thường chỉ ra rằng nhiều thread trong cùng JVM đang yêu cầu các vùng FileLock chồng lấn mà chưa có bộ điều phối local. Cách xử lý cơ bản là dùng một registry `ReentrantLock` chung theo canonical lock key, lấy local lock trước rồi mới mở channel và lấy `FileLock`. Với tệp lớn cần concurrency theo vùng, xây dựng range-lock manager để đăng ký và tuần tự hóa các interval chồng lấn. `FileLock` tiếp tục đảm nhiệm phối hợp giữa process; local lock đảm nhiệm phối hợp thread. Giữ rõ hai tầng này giúp tránh exception, tránh retry vô ích và bảo vệ đúng vùng dữ liệu trong các thao tác lưu trữ Java.
