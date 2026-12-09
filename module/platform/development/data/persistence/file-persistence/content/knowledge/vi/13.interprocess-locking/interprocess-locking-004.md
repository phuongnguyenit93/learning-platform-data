# Khóa toàn tệp và khóa theo vùng byte

Khi nhiều tiến trình cùng truy cập một kho dữ liệu dựa trên tệp, ứng dụng cần một giao thức để phối hợp các thao tác đọc và ghi. Java NIO cung cấp `FileLock` để khóa toàn bộ tệp hoặc một vùng byte được xác định bằng offset và độ dài. Khóa toàn tệp phù hợp khi mọi cập nhật cần được tuần tự hóa. Khóa theo vùng byte cho phép các tiến trình thao tác đồng thời trên những vùng không chồng lấn của cùng một tệp.

Phạm vi khóa phải khớp với đơn vị nhất quán của dữ liệu. Nếu một bản ghi cố định chiếm một vùng byte riêng, khóa vùng đó có thể cho phép nhiều writer làm việc song song. Nếu một thao tác thay đổi header, index và nhiều bản ghi, khóa riêng từng vùng có thể không đủ; ứng dụng cần khóa rộng hơn hoặc giao thức commit riêng.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ dữ liệu bền vững bằng Java `Path`, `Files`, định dạng bản ghi, ghi nguyên tử, khóa liên tiến trình, kiểm soát toàn vẹn và phục hồi sự cố. Các ví dụ dùng Java 11 trở lên. `FileLock` phối hợp giữa các tiến trình theo khả năng của provider và hệ điều hành; nó không thay thế khóa thread trong cùng JVM hoặc giao thức kiểm tra dữ liệu.

## Mục tiêu

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa khóa toàn tệp và khóa theo vùng byte.
- Dùng `FileChannel.lock()` và `tryLock()` để lấy khóa độc quyền.
- Dùng shared lock cho thao tác đọc khi provider hỗ trợ.
- Xác định vùng khóa bằng offset, độ dài và ranh giới byte.
- Dùng positional I/O để đọc/ghi vùng đã khóa.
- Phối hợp khóa byte-range với định dạng record cố định và index.
- Tránh `OverlappingFileLockException`, deadlock và việc xóa lock file không an toàn.
- Phân biệt khóa advisory/mandatory, khóa trong JVM và khóa liên tiến trình.
- Kết hợp khóa với force, checksum, commit marker và recovery.

## 1. FileLock là gì?

`FileLock` đại diện cho một khóa trên một vùng của tệp được giữ thông qua `FileChannel`. Khóa có thể bao phủ toàn bộ tệp hoặc chỉ một đoạn byte. Các tiến trình phối hợp bằng cách mở cùng một tệp và yêu cầu khóa trên những vùng tương ứng.

Một `FileLock` có các thuộc tính quan trọng:

- `position()`: offset bắt đầu của vùng khóa, tính từ byte 0.
- `size()`: số byte trong vùng khóa.
- `isShared()`: cho biết khóa hiện tại là shared hay exclusive.
- `isValid()`: cho biết khóa còn hiệu lực.
- `release()`: giải phóng khóa.

`FileLock` được giữ thay mặt cho toàn bộ JVM. Vì vậy, nó không phải cơ chế phù hợp để điều phối nhiều thread trong cùng JVM. Dùng `synchronized`, `ReentrantLock` hoặc khóa đọc/ghi trong JVM để điều phối thread; dùng `FileLock` để phối hợp với tiến trình khác.

## 2. Khóa toàn tệp

Khóa toàn tệp yêu cầu một tiến trình có quyền truy cập độc quyền lên toàn bộ vùng dữ liệu được chia sẻ. Đây là lựa chọn đơn giản khi:

- Tệp được cập nhật như một đơn vị duy nhất.
- Một thao tác có thể thay đổi nhiều record hoặc metadata.
- Số writer thấp và việc tuần tự hóa chấp nhận được.
- Định dạng chưa có ranh giới vùng dữ liệu độc lập rõ ràng.

### Lấy khóa độc quyền bằng `lock()`

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateStore(Path lockFile) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockFile,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {

        if (!lock.isValid()) {
            throw new IOException("File lock is no longer valid");
        }

        performProtectedUpdate();
    }
}
```

`channel.lock()` yêu cầu khóa độc quyền toàn bộ tệp và chờ nếu một tiến trình khác đang giữ vùng khóa xung đột. `FileLock` được đóng trước `FileChannel` vì tài nguyên được giải phóng theo thứ tự ngược với thứ tự khai báo. Đóng channel cũng giải phóng các khóa do channel đó giữ.

`performProtectedUpdate()` là logic nghiệp vụ minh họa. Trong thực tế, mọi tiến trình truy cập kho dữ liệu phải mở cùng lock file và tuân theo cùng giao thức. Một tiến trình không lấy khóa vẫn có thể đọc/ghi dữ liệu nếu filesystem dùng advisory locking.

### Thử lấy khóa bằng `tryLock()`

Nếu ứng dụng không muốn chờ vô hạn, dùng `tryLock()`:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

boolean tryUpdateStore(Path lockFile) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockFile,
            StandardOpenOption.CREATE,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        FileLock lock = channel.tryLock();
        if (lock == null) {
            return false; // Tiến trình khác đang giữ khóa xung đột.
        }

        try (lock) {
            performProtectedUpdate();
            return true;
        }
    }
}
```

`tryLock()` trả về `null` nếu khóa không thể lấy ngay do xung đột với khóa của tiến trình khác. Nó có thể ném `OverlappingFileLockException` nếu vùng yêu cầu chồng lấn với khóa đã được giữ bởi cùng JVM. Caller phải phân biệt hai tình huống này.

### Shared lock cho đọc toàn tệp

Nếu nhiều tiến trình chỉ đọc dữ liệu, có thể yêu cầu shared lock:

```java
try (FileChannel channel = FileChannel.open(
        dataFile, StandardOpenOption.READ);
     FileLock lock = channel.lock(0L, Long.MAX_VALUE, true)) {
    readConsistentSnapshot(channel);
}
```

Shared lock cho phép nhiều reader cùng giữ khóa trên vùng tương ứng nếu provider và hệ điều hành hỗ trợ. Writer cần khóa độc quyền trên vùng chồng lấn và phải chờ các shared lock được giải phóng.

Không giả định shared lock luôn được hỗ trợ. Một số hệ thống có thể chuyển yêu cầu shared thành exclusive; kiểm tra `lock.isShared()` nếu ứng dụng cần biết loại khóa thực tế. Kênh dùng shared lock phải được mở cho đọc. Trên nền tảng không hỗ trợ shared lock, việc lấy khóa có thể dẫn đến hành vi khác với kỳ vọng về concurrency.

## 3. Khóa theo vùng byte

Khóa vùng byte chỉ bảo vệ một đoạn của tệp. Phương thức chính là:

```java
FileLock lock(long position, long size, boolean shared)
FileLock tryLock(long position, long size, boolean shared)
```

Vùng khóa bắt đầu tại `position` và có độ dài `size`. Offset được tính bằng byte từ đầu tệp, không phải số record hoặc số ký tự. Hai vùng không chồng lấn có thể được các tiến trình khóa độc lập.

Ví dụ:

```text
Byte offset
0                 64                128               192
|-----------------|-----------------|-----------------|
| Header          | Record 0        | Record 1        |
|-----------------|-----------------|-----------------|
                  ^                 ^
                  |                 |
             lock [64,128)     lock [128,192)
```

Ký hiệu `[64,128)` nghĩa là vùng bắt đầu tại byte 64 và gồm 64 byte; byte 128 nằm ngoài vùng khóa. Hai vùng `[64,128)` và `[128,192)` không chồng lấn.

### Các điều kiện đầu vào

- `position` phải không âm.
- `size` phải lớn hơn 0.
- Offset và độ dài cần được tính bằng `long` để tránh giới hạn của `int`.
- Dùng `Math.addExact` và `Math.multiplyExact` khi tính offset để phát hiện overflow.
- Vùng khóa có thể kéo dài vượt kích thước hiện tại của tệp; việc khóa vùng không tự mở rộng tệp.

Khóa vùng byte không nhất thiết tương ứng với một record hoàn chỉnh. Ứng dụng phải thiết kế record layout và quy tắc ánh xạ record sang vùng khóa nhất quán giữa tất cả tiến trình.

## 4. Khóa record cố định theo offset

Với định dạng có header cố định và record kích thước cố định, offset của record thứ `i` có thể tính như sau:

\[
\text{recordOffset}(i) = \text{headerSize} + i \times \text{recordSize}
\]

Ví dụ header 64 byte, mỗi record 128 byte:

| Record index | Offset bắt đầu | Kích thước vùng |
|---:|---:|---:|
| 0 | 64 | 128 |
| 1 | 192 | 128 |
| 2 | 320 | 128 |
| 3 | 448 | 128 |

Mỗi writer có thể khóa vùng record riêng, đọc record hiện tại, tính nội dung mới và ghi bằng positional I/O. Các writer cập nhật record khác nhau có thể tiến hành đồng thời nếu vùng khóa không chồng lấn và filesystem hỗ trợ khóa vùng độc lập.

### Ví dụ khóa và cập nhật một record

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateRecord(Path dataFile, long recordIndex,
                  int headerSize, int recordSize) throws IOException {
    if (recordIndex < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IllegalArgumentException("Invalid record coordinates");
    }

    long offset;
    try {
        offset = Math.addExact(headerSize,
                Math.multiplyExact(recordIndex, (long) recordSize));
    } catch (ArithmeticException overflow) {
        throw new IOException("Record offset overflow", overflow);
    }

    try (FileChannel channel = FileChannel.open(
            dataFile, StandardOpenOption.READ, StandardOpenOption.WRITE);
         FileLock lock = channel.lock(offset, recordSize, false)) {

        ByteBuffer record = ByteBuffer.allocate(recordSize);
        readFullyAt(channel, record, offset);
        record.flip();

        byte[] updated = transformRecord(record);
        if (updated.length != recordSize) {
            throw new IOException("Updated record has an unexpected size");
        }

        ByteBuffer output = ByteBuffer.wrap(updated);
        writeFullyAt(channel, output, offset);
        channel.force(false);
    }
}

void readFullyAt(FileChannel channel, ByteBuffer target, long offset)
        throws IOException {
    long position = offset;
    while (target.hasRemaining()) {
        int count = channel.read(target, position);
        if (count < 0) {
            throw new EOFException("Record is truncated");
        }
        if (count == 0) {
            throw new IOException("Read made no progress");
        }
        position += count;
    }
}

void writeFullyAt(FileChannel channel, ByteBuffer source, long offset)
        throws IOException {
    long position = offset;
    while (source.hasRemaining()) {
        int count = channel.write(source, position);
        if (count == 0) {
            throw new IOException("Write made no progress");
        }
        position += count;
    }
}
```

`transformRecord` là hàm nghiệp vụ trả về đúng số byte của một record mới. Ví dụ minh họa quy trình đọc-sửa-ghi trong vùng khóa. `force(false)` yêu cầu đồng bộ nội dung tệp sau cập nhật; nó không biến chuỗi thao tác thành giao dịch nguyên tử và không thay thế checksum hoặc recovery.

### Điều gì xảy ra nếu record có kích thước thay đổi?

Nếu record có độ dài biến đổi, cập nhật có thể làm dịch chuyển offset của những record phía sau. Khi đó, khóa riêng vùng byte của record hiện tại không đủ để bảo vệ index và các record bị dịch chuyển. Có thể cần:

- Khóa toàn tệp khi compact hoặc tái tổ chức dữ liệu.
- Khóa một vùng metadata/index chung để cấp phát và cập nhật offset.
- Dùng append-only log với index generation mới.
- Dùng copy-on-write hoặc snapshot để công bố layout mới.

Không sử dụng byte-range lock nếu không thể xác định trước phạm vi byte bị ảnh hưởng bởi thao tác.

## 5. Shared và exclusive byte-range lock

`FileChannel.lock(position, size, shared)` có thể yêu cầu hai loại khóa:

| Loại | Mục đích | Quy tắc phối hợp |
|---|---|---|
| Shared (`true`) | Nhiều tiến trình đọc cùng vùng | Nhiều shared lock có thể cùng tồn tại; exclusive lock xung đột phải chờ. |
| Exclusive (`false`) | Một tiến trình sửa vùng | Không cho phép shared hoặc exclusive lock xung đột khác cùng giữ vùng. |

Ví dụ shared lock theo vùng:

```java
try (FileChannel channel = FileChannel.open(dataFile, StandardOpenOption.READ);
     FileLock lock = channel.lock(recordOffset, recordSize, true)) {
    if (!lock.isShared()) {
        // Provider đã chuyển yêu cầu sang exclusive lock.
        recordFallbackMetric();
    }
    readRecordAt(channel, recordOffset, recordSize);
}
```

Ví dụ exclusive lock theo vùng:

```java
try (FileChannel channel = FileChannel.open(
        dataFile, StandardOpenOption.READ, StandardOpenOption.WRITE);
     FileLock lock = channel.lock(recordOffset, recordSize, false)) {
    updateRecordAt(channel, recordOffset);
}
```

Shared lock chỉ hữu ích nếu mọi writer cũng tuân thủ giao thức và lấy exclusive lock cho cùng vùng. Một writer bỏ qua khóa có thể sửa dữ liệu trong lúc reader đang giữ shared lock trên hệ thống advisory.

## 6. `lock()` và `tryLock()` cho vùng byte

Hai phương thức có hành vi chờ khác nhau:

- `lock(position, size, shared)` chờ cho đến khi lấy được khóa hoặc thao tác thất bại.
- `tryLock(position, size, shared)` thử lấy ngay; nếu tiến trình khác giữ khóa xung đột, phương thức trả `null`.
- Cả hai có thể ném `OverlappingFileLockException` khi vùng yêu cầu chồng lấn với một khóa đang được giữ bởi cùng JVM.

Ví dụ timeout không có sẵn trong `tryLock`. Nếu cần timeout, có thể thử lại với khoảng chờ có backoff và deadline:

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.util.concurrent.TimeUnit;

FileLock tryLockUntil(FileChannel channel, long position, long size,
                      long timeoutMillis) throws IOException, InterruptedException {
    long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(timeoutMillis);

    while (System.nanoTime() < deadline) {
        FileLock lock = channel.tryLock(position, size, false);
        if (lock != null) {
            return lock;
        }
        TimeUnit.MILLISECONDS.sleep(10);
    }
    return null;
}
```

Hàm trên là ví dụ polling đơn giản, không phải cơ chế fairness. Trong ứng dụng thực tế, cần giới hạn timeout, thêm backoff/jitter nếu nhiều tiến trình cùng retry, kiểm tra interrupt và xử lý `OverlappingFileLockException` như lỗi phối hợp trong cùng JVM. Không bắt exception này rồi lặp vô hạn vì nó thường cho thấy kiến trúc khóa trong JVM chưa đúng.

## 7. OverlappingFileLockException và giới hạn trong cùng JVM

Một đặc điểm quan trọng của Java `FileLock`: khóa được giữ thay mặt toàn bộ JVM. Nếu một thread đã giữ khóa trên một vùng và thread khác trong cùng JVM yêu cầu vùng chồng lấn, lời gọi có thể ném `OverlappingFileLockException` thay vì chờ như `ReentrantLock`.

Điều này áp dụng ngay cả khi hai thread dùng hai `FileChannel` riêng mở cùng một tệp. Không được dùng `FileLock` làm primitive đồng bộ thread.

Kiến trúc thường dùng hai lớp:

1. Khóa JVM (`ReentrantLock`, registry theo path hoặc theo object) để tuần tự hóa các thread cần vùng chồng lấn.
2. `FileLock` để phối hợp với các JVM/process khác.

Với byte-range locking, một khóa JVM đơn giản theo từng record có thể không phát hiện hai record range chồng lấn nếu record layout biến đổi. Trong trường hợp đó, dùng khóa JVM toàn tệp để bảo vệ mọi thao tác lấy FileLock, hoặc xây dựng interval-lock manager có kiểm tra giao nhau. Striped locks đơn giản hơn nhưng có thể tuần tự hóa các vùng không liên quan.

### Ví dụ phối hợp khóa JVM và FileLock

```java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class SharedStore {
    private final ReentrantLock jvmLock = new ReentrantLock();
    private final Path lockFile;

    SharedStore(Path lockFile) {
        this.lockFile = lockFile;
    }

    void update() throws IOException {
        jvmLock.lock();
        try (FileChannel channel = FileChannel.open(
                lockFile,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock processLock = channel.lock()) {
            updateSharedData();
        } finally {
            jvmLock.unlock();
        }
    }
}
```

`updateSharedData()` là logic ứng dụng. `jvmLock` khiến các thread trong JVM chờ nhau trước khi yêu cầu `FileLock`; `processLock` phối hợp với các tiến trình khác. Mọi đường code phải lấy hai lớp khóa theo cùng thứ tự để tránh deadlock.

## 8. Khóa lock file ổn định hay khóa trực tiếp data file?

Có hai mô hình thường gặp:

### Khóa trực tiếp tệp dữ liệu

Tiến trình mở data file và khóa toàn tệp hoặc byte range. Cách này phù hợp khi mọi tiến trình truy cập cùng một đối tượng tệp và không thay thế nó bằng rename trong lúc khóa.

### Dùng lock file riêng

Tiến trình khóa một tệp ổn định, ví dụ `locks/store.lock`, rồi đọc/ghi các tệp dữ liệu khác. Cách này thường phù hợp hơn với quy trình safe replace dùng atomic move, vì data file đích có thể bị thay bằng một đối tượng tệp mới trong khi lock file vẫn giữ nguyên.

Không xóa lock file sau khi nhả khóa. Một tiến trình có thể vẫn đang mở/khóa đối tượng tệp cũ; nếu tiến trình khác xóa rồi tạo file mới cùng tên, hai tiến trình có thể khóa hai đối tượng khác nhau. Giữ lock file ổn định trong suốt vòng đời kho dữ liệu.

### Một channel cho một tệp được khóa

Trên một số hệ điều hành, đóng bất kỳ channel nào mở cùng tệp có thể giải phóng mọi khóa mà JVM giữ trên tệp đó, kể cả khóa được lấy qua channel khác. Vì vậy, tài liệu Java khuyến nghị dùng một channel duy nhất để lấy tất cả khóa trên cùng một tệp trong một chương trình. Với lock file riêng, giữ một channel sở hữu lock rõ ràng và không mở/đóng tùy tiện các channel khác trỏ đến chính lock file đó trong khi khóa đang được giữ.

## 9. Khóa byte-range với append-only log

Append-only log có thể được tổ chức thành các record tuần tự. Nếu nhiều tiến trình cùng append, cần bảo vệ việc cấp phát offset và ghi record.

Một thiết kế có header chứa `committedEndOffset` hoặc sequence tiếp theo:

```text
Store file
+----------------------+---------------------------------------+
| Header / allocator   | Append-only records                  |
| nextOffset, sequence | record 0 | record 1 | record 2 | ...  |
+----------------------+---------------------------------------+
```

Một writer có thể:

1. Lấy exclusive lock trên vùng header/allocator.
2. Đọc `nextOffset` và sequence hiện tại.
3. Cấp phát vùng byte cho record mới.
4. Cập nhật metadata allocator theo giao thức commit.
5. Ghi record tại offset đã cấp phát.
6. Đồng bộ dữ liệu và commit marker theo yêu cầu.
7. Nhả khóa.

Tuy nhiên, nếu metadata allocator được cập nhật trước khi payload bền vững, crash có thể để lại một khoảng trống hoặc offset trỏ đến record chưa hoàn chỉnh. Nếu ghi payload trước rồi cập nhật allocator, crash có thể để lại orphan record chưa được công bố. Cần journal hoặc trạng thái reservation/commit để recovery phân biệt các trường hợp.

Với workload đơn giản, khóa toàn tệp cho toàn bộ append có thể dễ kiểm chứng hơn. Chỉ chuyển sang byte-range locking khi đã xác định ranh giới allocator, record và commit, và đã đo được lợi ích song song.

## 10. Khóa vùng byte không tự làm thao tác ghi nguyên tử

Một writer giữ exclusive lock trên vùng `[offset, offset + length)` vẫn có thể ghi dữ liệu qua nhiều lần `write()`. Tiến trình có thể crash giữa chừng. Khóa ngăn tiến trình tuân thủ giao thức khác ghi đồng thời vào vùng đó; nó không rollback byte đã ghi và không tạo transaction.

Để bảo vệ tính toàn vẹn, format nên có:

- Magic/version hoặc loại record.
- Length có giới hạn và được kiểm tra trước cấp phát.
- Sequence number hoặc generation.
- Checksum/hash của payload.
- Commit marker hoặc metadata chỉ công bố sau khi payload hoàn tất.
- Recovery scan để nhận diện record chưa commit.

Sau khi ghi, gọi `force(false)` hoặc `force(true)` theo durability contract. Khóa và force giải quyết hai vấn đề khác nhau: khóa phối hợp truy cập đồng thời; force yêu cầu đồng bộ dữ liệu.

## 11. Advisory lock và mandatory lock

Hành vi của file lock phụ thuộc hệ điều hành và filesystem:

- **Advisory lock**: filesystem cho phép tiến trình khác đọc/ghi nếu chúng bỏ qua giao thức khóa. Chỉ các chương trình cùng tuân thủ mới được phối hợp.
- **Mandatory lock**: hệ thống có thể chặn một số thao tác I/O xung đột ngay cả khi tiến trình không yêu cầu khóa. Hành vi và điều kiện kích hoạt phụ thuộc nền tảng.

Để viết ứng dụng có tính khả chuyển, hãy giả định khóa là advisory và yêu cầu mọi tiến trình truy cập kho phải tuân thủ cùng giao thức. Không dựa vào việc OS sẽ tự chặn mọi writer không hợp tác.

`FileLock` cũng không phải cơ chế phân tán tổng quát. Với NFS, SMB hoặc storage provider tùy biến, cần kiểm tra semantics của server, client, reconnect và failover. Một khóa có thể mất hiệu lực khi channel đóng hoặc kết nối lỗi; ứng dụng phải xử lý `isValid()` và các ngoại lệ I/O.

## 12. Shared lock có thể bị chuyển thành exclusive

Ứng dụng có thể yêu cầu shared lock nhưng provider không hỗ trợ shared locking. Trong trường hợp đó, provider có thể cấp exclusive lock thay thế. Luôn kiểm tra `FileLock.isShared()` nếu khả năng nhiều reader cùng chạy là yêu cầu hiệu năng.

Ví dụ:

```java
try (FileChannel channel = FileChannel.open(dataFile, StandardOpenOption.READ);
     FileLock lock = channel.lock(offset, length, true)) {
    if (lock.isShared()) {
        readWithSharedAccess(channel, offset, length);
    } else {
        recordExclusiveFallback();
        readWithExclusiveAccess(channel, offset, length);
    }
}
```

Nếu provider trả về exclusive lock, dữ liệu vẫn được bảo vệ khỏi writer tuân thủ giao thức nhưng mức song song đọc có thể thấp hơn. Không giả định chỉ vì tham số truyền vào là `true` thì lock thực tế chắc chắn là shared.

## 13. Xử lý timeout, interruption và lỗi

`lock()` là thao tác chờ. Nó không nhận timeout và không phải overload có thể interrupt theo cách của `ReentrantLock.lockInterruptibly()`. Nếu cần hủy hoặc timeout, dùng `tryLock()` theo deadline và kiểm tra interrupt trong vòng lặp retry.

Các lỗi cần xử lý:

- `OverlappingFileLockException`: vùng khóa chồng lấn với khóa đang giữ trong cùng JVM; bổ sung khóa JVM và kiểm tra thiết kế range.
- `NonReadableChannelException`: yêu cầu shared lock trên channel không mở để đọc.
- `NonWritableChannelException`: yêu cầu exclusive lock trên channel không mở để ghi.
- `ClosedChannelException`: channel đã đóng.
- `AsynchronousCloseException` hoặc `FileLockInterruptionException`: channel bị đóng hoặc thread bị interrupt trong lúc chờ khóa theo hành vi API.
- `IOException`: lỗi I/O hoặc provider khi lấy/giải phóng khóa.

Khi có lỗi, không giả định lock vẫn được giữ. Kiểm tra `isValid()` nếu còn tham chiếu, dừng thao tác dữ liệu nếu quyền bảo vệ không còn, và chuyển sang recovery phù hợp.

## 14. Quy tắc thứ tự khóa và tránh deadlock

Nếu một thao tác cần khóa nhiều vùng hoặc nhiều tệp, tất cả tiến trình phải dùng cùng thứ tự. Ví dụ, nếu cần cập nhật header và record:

1. Lấy khóa header/allocator.
2. Lấy khóa record theo offset tăng dần.
3. Thực hiện cập nhật và commit.
4. Nhả khóa record theo thứ tự ngược.
5. Nhả khóa header.

Không để một code path lấy record trước rồi header trong khi code path khác lấy header trước rồi record. Với nhiều tệp, sắp xếp theo một ID/path key ổn định trước khi khóa.

Byte-range locks có thể tạo deadlock nếu hai tiến trình giữ một vùng và chờ vùng còn lại. Timeout/retry có thể giảm thời gian chờ nhưng không thay thế quy tắc thứ tự toàn cục.

## 15. Những lỗi thường gặp

### Dùng khóa byte-range như khóa thread trong JVM

Các khóa chồng lấn do cùng JVM giữ có thể ném `OverlappingFileLockException`. Dùng khóa JVM để điều phối thread trước khi lấy FileLock.

### Tính offset bằng số record nhưng quên header

Offset phải tính bằng byte từ đầu tệp. Bao gồm header, alignment và các vùng metadata trong công thức.

### Dùng `int` cho offset lớn

Tệp lớn có thể vượt giới hạn `int`. Dùng `long` và các phép toán exact để phát hiện overflow.

### Khóa một record nhưng cập nhật index toàn cục

Khóa record không bảo vệ index dùng chung. Thêm khóa cho index hoặc thiết kế commit generation.

### Khóa vùng chưa biết kích thước

Record biến độ dài có thể dịch chuyển vùng phía sau. Dùng khóa toàn tệp hoặc một giao thức phân vùng/allocator rõ ràng.

### Xóa lock file sau khi nhả khóa

Có thể tạo hai đối tượng tệp khác nhau cùng tên và phá vỡ phối hợp. Giữ lock file ổn định.

### Cho rằng khóa bảo vệ khỏi process không hợp tác

Advisory lock không ngăn chương trình bỏ qua khóa. Mọi reader/writer phải tuân thủ giao thức.

### Cho rằng khóa đồng nghĩa commit bền vững

Khóa không force byte, không checksum và không phục hồi record dở dang. Kết hợp với durability và recovery protocol.

## 16. Kiểm thử khóa toàn tệp và byte-range

Kiểm thử nên chạy bằng nhiều JVM/process riêng biệt vì nhiều thread trong một JVM không mô phỏng đầy đủ hành vi liên tiến trình.

Các ca kiểm thử quan trọng:

1. Process A giữ exclusive whole-file lock; process B gọi `tryLock()` và nhận `null`.
2. Process A giữ shared lock; process B cũng lấy shared lock nếu provider hỗ trợ.
3. Process A giữ shared lock; process B yêu cầu exclusive lock và phải chờ hoặc thất bại khi dùng `tryLock()`.
4. Hai process khóa hai vùng byte không chồng lấn; xác minh chúng có thể tiến hành đồng thời.
5. Hai process yêu cầu vùng chồng lấn; xác minh process thứ hai phải chờ hoặc nhận `null`.
6. Hai thread trong cùng JVM yêu cầu vùng chồng lấn; xác minh `OverlappingFileLockException` được xử lý qua khóa JVM.
7. Channel bị đóng khi đang giữ lock; xác minh khóa được giải phóng và process khác có thể lấy khóa.
8. Process bị dừng bất thường; xác minh hệ điều hành giải phóng khóa và recovery kiểm tra dữ liệu trước khi tiếp tục.
9. Shared lock bị provider chuyển thành exclusive; ghi nhận `isShared()` và ảnh hưởng concurrency.
10. Filesystem mạng bị ngắt kết nối; xác minh ứng dụng xử lý lock invalid và trạng thái commit mơ hồ.
11. Crash giữa lúc ghi record đã khóa; xác minh checksum/commit marker giúp phát hiện record dở dang.

Không dùng `Thread.sleep()` làm cơ chế đồng bộ test. Dùng file marker, pipe, socket hoặc latch trong từng process để xác định chính xác thời điểm khóa đã được lấy và nhả.

## 17. Quy trình lựa chọn

1. Xác định đơn vị nhất quán: toàn kho, một tệp, một record hay một vùng allocator/index.
2. Nếu mọi cập nhật ảnh hưởng toàn tệp hoặc định dạng chưa có range độc lập, dùng whole-file lock.
3. Nếu record có offset/length ổn định, cân nhắc byte-range lock.
4. Chọn shared lock cho reader và exclusive lock cho writer; kiểm tra `isShared()`.
5. Thêm khóa JVM để phối hợp thread và tránh overlapping lock trong cùng JVM.
6. Dùng lock file ổn định nếu data file được thay bằng atomic move.
7. Quy định thứ tự lấy nhiều lock, timeout và hành vi retry.
8. Kết hợp khóa với positional I/O, checksum, commit marker và force theo yêu cầu.
9. Kiểm thử bằng nhiều process trên filesystem triển khai thực tế.

## Bài tập thực hành

Tạo một tệp nhị phân có header 64 byte và 100 record cố định, mỗi record 128 byte. Viết hai chương trình Java riêng: một chương trình cập nhật record theo index bằng exclusive byte-range lock và positional write; chương trình còn lại đọc record bằng shared lock. Chạy nhiều process để cập nhật các record khác nhau đồng thời và xác minh checksum của từng record.

Tiếp theo, thay đổi hai process để cập nhật cùng một record. Xác minh exclusive lock tuần tự hóa thao tác và không mất cập nhật. Thử yêu cầu vùng khóa chồng lấn trong cùng JVM để quan sát `OverlappingFileLockException`, rồi thêm `ReentrantLock` ở tầng JVM.

Cuối cùng, thêm một header allocator để append record biến độ dài. Thiết kế quy tắc khóa allocator, cấp phát offset, ghi payload, force và commit marker. Mô phỏng process crash giữa các bước và viết recovery để phân biệt reservation chưa commit với record hợp lệ. So sánh độ phức tạp và throughput với phương án khóa toàn tệp.
