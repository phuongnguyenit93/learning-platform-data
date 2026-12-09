# Kiểm thử cạnh tranh giữa nhiều luồng và nhiều tiến trình

Một file store có thể hoạt động đúng khi chỉ có một thread ghi dữ liệu, nhưng hỏng khi nhiều request cùng cập nhật một record, khi hai JVM cùng mở một kho dữ liệu hoặc khi cleanup chạy đồng thời với backup. Các lỗi thường gặp gồm mất cập nhật (lost update), ghi đè lẫn nhau, đọc dữ liệu dở dang, khóa không có tác dụng giữa các process và deadlock khiến tác vụ chờ vô hạn.

Kiểm thử concurrency phải chứng minh các thao tác đồng thời vẫn giữ được invariant của dữ liệu. Kiểm thử nhiều thread trong một JVM chỉ xác minh phối hợp trong process đó; nó không chứng minh khóa liên tiến trình hoạt động. Muốn kiểm tra nhiều process, cần khởi chạy các JVM độc lập cùng truy cập một thư mục dữ liệu thử nghiệm và cùng tuân thủ protocol khóa.

Bài học thuộc module `DATA_PERSISTENCE_FILE_PERSISTENCE`, tập trung vào lưu trữ dữ liệu bền vững bằng Java `Path`, `Files`, định dạng bản ghi và tổ chức thư mục. Người học thực hành ghi nguyên tử, fsync, khóa liên tiến trình, kiểm soát toàn vẹn, khôi phục sự cố, backup và kiểm thử để bảo vệ dữ liệu khi ứng dụng gặp lỗi. Các ví dụ dùng Java 11 trở lên.

## Mục tiêu

Sau bài học, bạn có thể:

- Phân biệt race condition giữa thread và giữa process.
- Xác định invariant cần giữ khi nhiều actor cùng đọc/ghi file.
- Tạo interleaving có kiểm soát bằng latch và barrier.
- Kiểm tra lost update và read-modify-write transaction.
- Phối hợp khóa JVM với `FileLock` để bảo vệ cả thread lẫn process.
- Khởi chạy JVM con để kiểm thử khóa liên tiến trình thực tế.
- Kiểm tra reader không thấy file ghi dở khi writer publish generation mới.
- Kiểm thử append, positional I/O, manifest và multi-file generation.
- Kiểm tra timeout, deadlock, cancellation và giải phóng lock sau crash.
- Phân biệt kiểm thử deterministic, stress test và fault injection.
- Chạy kiểm thử trên filesystem/provider giống môi trường triển khai.

## 1. Vì sao phải kiểm thử cạnh tranh?

Khi nhiều thread hoặc process truy cập cùng một kho file, thứ tự thực thi có thể thay đổi giữa các lần chạy. Một lỗi chỉ xuất hiện khi hai thao tác chồng lấn trong một khoảng thời gian ngắn thường không lộ ra trong unit test tuần tự.

Ví dụ một counter được lưu trong file:

~~~text
Initial value = 10

Thread A: read 10
Thread B: read 10
Thread A: write 11
Thread B: write 11

Expected after two increments: 12
Actual: 11
~~~

Mỗi thao tác đọc và ghi riêng lẻ có thể thành công. Lỗi nằm ở transaction read-modify-write: cả hai actor cùng đọc một giá trị cũ rồi ghi kết quả dựa trên giá trị đó. Gọi `Files.writeString` hoặc dùng `FileChannel` không tự làm toàn bộ transaction trở thành atomic.

Kiểm thử concurrency phải quan sát kết quả ở cấp nghiệp vụ, không chỉ kiểm tra rằng API không ném exception.

## 2. Phân biệt thread concurrency và process concurrency

| Phạm vi | Actor | Cơ chế phối hợp thường cần | Cách kiểm thử |
|---|---|---|---|
| Trong một JVM | Nhiều thread | `synchronized`, `Lock`, semaphore, concurrent collection | Executor, latch, barrier, future. |
| Giữa nhiều JVM | Nhiều process trên cùng host | File lock, lock service hoặc protocol liên tiến trình | `ProcessBuilder` khởi chạy JVM con. |
| Giữa nhiều host | Nhiều máy cùng truy cập storage | Distributed lock/lease hoặc storage protocol được hỗ trợ | Integration test trên môi trường mạng thực tế. |

`synchronized` và `ReentrantLock` chỉ điều phối thread trong một JVM. Chúng không ngăn một JVM khác ghi vào cùng file.

`FileLock` được hệ điều hành/provider quản lý và có thể phối hợp giữa các process trên cùng vùng lưu trữ nếu filesystem hỗ trợ semantics cần thiết. Tính chất advisory hay mandatory phụ thuộc OS và filesystem. Dù lock có được hệ điều hành cưỡng chế hay không, mọi writer, recovery worker, backup worker và maintenance tool vẫn cần tuân thủ cùng protocol.

Không suy luận rằng kiểm thử trên hai thread đã chứng minh được an toàn khi hai JVM cùng chạy. Đây là hai lớp kiểm thử riêng.

## 3. Xác định invariant trước khi viết test

Invariant là điều kiện phải luôn đúng bất kể thứ tự thực thi. Nếu không định nghĩa invariant, test concurrency dễ chỉ chạy nhiều tác vụ mà không phát hiện dữ liệu sai.

Ví dụ:

| Dạng dữ liệu | Invariant cần kiểm tra |
|---|---|
| Counter | Giá trị cuối bằng giá trị đầu cộng tổng số increment thành công. |
| Append-only log | Mọi record đã commit xuất hiện đúng một lần, sequence hợp lệ và checksum đúng. |
| Snapshot | Reader chỉ thấy một generation hoàn chỉnh. |
| Index và data | Generation trong index trùng generation của data file. |
| Manifest CURRENT | Pointer chỉ trỏ tới generation đã publish và verify. |
| Cleanup | Không xóa file còn được CURRENT, manifest, lease hoặc backup dependency tham chiếu. |
| Backup | Mọi file trong manifest có mặt, đúng kích thước và checksum. |
| Lock | Chỉ một actor giữ exclusive critical section tại một thời điểm. |

Một test tốt có thể kiểm tra nhiều invariant cùng lúc, nhưng mỗi assertion cần chỉ ra được loại lỗi mà nó phát hiện.

## 4. Phân loại race condition trong file store

### Lost update

Hai actor cùng đọc giá trị cũ và ghi đè kết quả của nhau.

### Torn hoặc partial write

Reader nhìn thấy file đã truncate nhưng writer chưa ghi xong nội dung mới.

### Stale read

Reader tiếp tục dùng channel hoặc generation cũ sau khi path đã được publish sang generation mới.

### Check-then-act race

Cleanup kiểm tra file không còn được tham chiếu, nhưng writer thêm reference ngay sau đó rồi cleanup vẫn xóa file.

### Duplicate append

Hai process cùng ghi record hoặc sequence mà không có cơ chế phân phối ID và commit rõ ràng.

### Split lock

Hai process tưởng rằng chúng khóa cùng một resource nhưng thực tế khóa hai file object khác nhau, thường do xóa rồi tạo lại lock file hoặc dùng path alias.

### Deadlock hoặc starvation

Các actor giữ lock theo thứ tự khác nhau, chờ lẫn nhau hoặc một actor liên tục bị trì hoãn.

## 5. Thiết kế test có thể lặp lại

Không nên dựa vào việc chạy test nhiều lần và hy vọng scheduler tạo đúng race. Hãy điều khiển thứ tự tại các điểm quan trọng:

- `CountDownLatch`: chờ một hoặc nhiều actor đến một checkpoint.
- `CyclicBarrier`: buộc nhiều actor cùng vượt qua một điểm trước khi tiếp tục.
- `Phaser`: điều phối nhiều phase trong test phức tạp.
- `Future.get(timeout, unit)`: đặt giới hạn thời gian và nhận exception từ worker.
- Marker file hoặc pipe: phối hợp giữa các process độc lập.

Một test deterministic có thể buộc hai thread cùng đọc một giá trị cũ trước khi cho một thread ghi. Cách này tái tạo lost update theo đúng interleaving cần kiểm tra.

Tránh dùng `Thread.sleep()` để giả định thread A đã chạy xong một bước trước thread B. Sleep chỉ làm thay đổi xác suất của race và khiến test phụ thuộc tốc độ máy. Dùng latch/barrier để biểu diễn điều kiện đồng bộ.

## 6. Ví dụ: tái tạo lost update một cách deterministic

Đoạn mã sau dùng hai latch để đảm bảo cả hai worker đọc cùng giá trị trước khi ghi. Hai lần ghi được xếp tuần tự để kết quả không phụ thuộc vào việc hai thao tác truncate/write có chồng lấn hay không:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

void demonstrateLostUpdate(Path counterFile) throws Exception {
    Files.writeString(counterFile, "0", StandardCharsets.UTF_8);

    CountDownLatch bothRead = new CountDownLatch(2);
    CountDownLatch firstWriteDone = new CountDownLatch(1);
    ExecutorService pool = Executors.newFixedThreadPool(2);

    try {
        Future<?> first = pool.submit(() -> {
            int value = Integer.parseInt(
                    Files.readString(counterFile, StandardCharsets.UTF_8).trim());
            bothRead.countDown();
            if (!bothRead.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("Second worker did not reach read checkpoint");
            }
            writeCounter(counterFile, value + 1);
            firstWriteDone.countDown();
            return null;
        });

        Future<?> second = pool.submit(() -> {
            int value = Integer.parseInt(
                    Files.readString(counterFile, StandardCharsets.UTF_8).trim());
            bothRead.countDown();
            if (!bothRead.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("First worker did not reach read checkpoint");
            }
            if (!firstWriteDone.await(5, TimeUnit.SECONDS)) {
                throw new IllegalStateException("First write did not finish");
            }
            writeCounter(counterFile, value + 1);
            return null;
        });

        first.get(10, TimeUnit.SECONDS);
        second.get(10, TimeUnit.SECONDS);
    } finally {
        pool.shutdownNow();
        if (!pool.awaitTermination(5, TimeUnit.SECONDS)) {
            throw new IllegalStateException("Lost-update test workers did not stop");
        }
    }

    int actual = Integer.parseInt(
            Files.readString(counterFile, StandardCharsets.UTF_8).trim());
    if (actual != 1) {
        throw new AssertionError("Expected lost update result 1, got " + actual);
    }
}

void writeCounter(Path path, int value) throws Exception {
    Files.writeString(path, Integer.toString(value), StandardCharsets.UTF_8,
            StandardOpenOption.WRITE, StandardOpenOption.TRUNCATE_EXISTING);
}
~~~

Hai worker đều đọc `0`. Worker thứ nhất ghi `1`; sau đó worker thứ hai cũng ghi `1` dựa trên giá trị đã đọc trước đó. Test chứng minh hai thao tác riêng lẻ thành công nhưng transaction tổng thể không được bảo vệ.

Đây là test minh họa race, không phải cách triển khai counter production. Ghi trực tiếp bằng `TRUNCATE_EXISTING` còn có thể để lại file rỗng nếu process crash giữa truncate và write.

## 7. Bảo vệ transaction read-modify-write

Nếu một thao tác gồm đọc, tính toán và ghi, lock phải bao trọn cả ba bước:

~~~text
Acquire lock
    |
    v
Read current value
    |
    v
Calculate new value
    |
    v
Write and force
    |
    v
Release lock
~~~

Chỉ khóa bước ghi không đủ. Nếu hai actor cùng đọc trước khi một actor lấy write lock, cả hai vẫn có thể ghi kết quả dựa trên cùng giá trị cũ.

Với nhiều file, critical section phải bao trọn protocol cập nhật các file liên quan, hoặc dùng immutable generation và một commit pointer để công bố kết quả.

## 8. Kết hợp khóa trong JVM với FileLock

`FileLock` không thay thế khóa thread. Trong cùng JVM, các vùng file lock chồng lấp có thể làm `tryLock()` ném `OverlappingFileLockException`, thay vì chờ thread khác nhả lock như nhiều người mong đợi.

Một cấu trúc phổ biến:

1. Dùng `ReentrantLock` để tuần tự hóa các thread trong cùng JVM theo lock path.
2. Sau khi có JVM lock, mở lock file ổn định.
3. Lấy `FileLock` để phối hợp với process khác.
4. Đọc, sửa và ghi dữ liệu trong critical section.
5. Đóng `FileLock` và channel.
6. Nhả JVM lock trong `finally`.

Ví dụ Java 11:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.locks.ReentrantLock;

final class FileCounter {
    private static final ConcurrentMap<Path, ReentrantLock> JVM_LOCKS =
            new ConcurrentHashMap<>();

    private final Path lockPath;
    private final Path counterPath;
    private final ReentrantLock jvmLock;

    FileCounter(Path lockPath, Path counterPath) {
        this.lockPath = lockPath.toAbsolutePath().normalize();
        this.counterPath = counterPath.toAbsolutePath().normalize();
        this.jvmLock = JVM_LOCKS.computeIfAbsent(
                this.lockPath, ignored -> new ReentrantLock(true));
    }

    void increment() throws IOException {
        jvmLock.lock();
        try (FileChannel lockChannel = FileChannel.open(
                     lockPath, StandardOpenOption.CREATE,
                     StandardOpenOption.WRITE);
             FileLock ignored = lockChannel.lock()) {

            int current = Integer.parseInt(
                    java.nio.file.Files.readString(
                            counterPath, StandardCharsets.UTF_8).trim());
            byte[] bytes = Integer.toString(Math.addExact(current, 1))
                    .getBytes(StandardCharsets.UTF_8);

            try (FileChannel dataChannel = FileChannel.open(
                    counterPath, StandardOpenOption.WRITE,
                    StandardOpenOption.TRUNCATE_EXISTING)) {
                ByteBuffer buffer = ByteBuffer.wrap(bytes);
                while (buffer.hasRemaining()) {
                    int written = dataChannel.write(buffer);
                    if (written == 0) {
                        throw new IOException("Counter write made no progress");
                    }
                }
                dataChannel.force(true);
            }
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

Mọi instance trong một JVM dùng chung `JVM_LOCKS` theo lock path đã chuẩn hóa. Trong hệ thống có nhiều alias hoặc symbolic link, phải chuẩn hóa lock path tại cấu hình để mọi caller dùng cùng một định danh. `normalize()` chỉ xử lý thành phần path; nó không tự hợp nhất mọi alias filesystem.

Map tĩnh trong ví dụ phù hợp với tập lock path hữu hạn. Nếu hệ thống tạo hàng triệu lock ID động, registry cần chiến lược quản lý vòng đời để tránh tăng bộ nhớ vô hạn.

Ví dụ ghi counter trực tiếp vào file để tập trung vào tính đúng của critical section. Nếu cần bảo vệ cả crash giữa truncate và write, hãy ghi file tạm, force, rồi publish bằng protocol atomic replace hoặc journal đã được kiểm thử riêng.

## 9. Kiểm thử nhiều thread trong một JVM

Test dưới đây khởi động nhiều worker cùng lúc và xác minh tổng số increment:

~~~java
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

void verifyThreadConcurrency(Path testDirectory) throws Exception {
    Files.createDirectories(testDirectory);
    Path lockPath = testDirectory.resolve("counter.lock");
    Path counterPath = testDirectory.resolve("counter.txt");
    Files.writeString(counterPath, "0", StandardCharsets.UTF_8);

    int workerCount = 8;
    int iterations = 500;
    FileCounter counter = new FileCounter(lockPath, counterPath);
    ExecutorService pool = Executors.newFixedThreadPool(workerCount);
    CountDownLatch ready = new CountDownLatch(workerCount);
    CountDownLatch start = new CountDownLatch(1);
    List<Future<?>> futures = new ArrayList<>();

    try {
        for (int worker = 0; worker < workerCount; worker++) {
            futures.add(pool.submit(() -> {
                ready.countDown();
                start.await();
                for (int i = 0; i < iterations; i++) {
                    counter.increment();
                }
                return null;
            }));
        }

        if (!ready.await(10, TimeUnit.SECONDS)) {
            throw new AssertionError("Workers did not reach the start barrier");
        }
        start.countDown();

        for (Future<?> future : futures) {
            future.get(60, TimeUnit.SECONDS);
        }
    } finally {
        pool.shutdownNow();
        pool.awaitTermination(10, TimeUnit.SECONDS);
    }

    int actual = Integer.parseInt(
            Files.readString(counterPath, StandardCharsets.UTF_8).trim());
    int expected = workerCount * iterations;
    if (actual != expected) {
        throw new AssertionError(
                "Expected " + expected + " but got " + actual);
    }
}
~~~

`ready` đảm bảo mọi worker đã sẵn sàng trước khi bắt đầu. `start` tạo điểm xuất phát chung. `Future.get` giúp test nhận exception từ worker và áp timeout để không treo vô hạn.

Trong test suite thực tế, mỗi test nên dùng một thư mục tạm riêng, ví dụ `@TempDir` của JUnit 5. Không để các test song song dùng chung counter hoặc lock file.

## 10. Tại sao test nhiều thread chưa chứng minh FileLock liên tiến trình?

Các thread trong một JVM chia sẻ:

- Heap và static state.
- `ReentrantLock` registry.
- Class loader và các singleton.
- Cùng một JVM lock manager cho `FileLock`.

Hai JVM độc lập có heap và static lock registry riêng. Chỉ cơ chế liên tiến trình mới có thể phối hợp chúng.

Do đó, test nhiều process phải tạo tiến trình Java mới, không chỉ tạo thêm `ExecutorService` hoặc class loader.

## 11. Kiểm thử process bằng ProcessBuilder

`ProcessBuilder` có thể khởi chạy JVM con bằng executable Java hiện tại. Các process nhận cùng lock path và data path dưới dạng argument:

~~~java
Path javaExecutable() {
    String executable = System.getProperty("os.name")
            .toLowerCase().contains("win") ? "java.exe" : "java";
    return Path.of(System.getProperty("java.home"), "bin", executable);
}

Process startCounterWorker(Path lockPath, Path counterPath,
                           int iterations, Path logFile) throws IOException {
    String classPath = System.getProperty("java.class.path");
    return new ProcessBuilder(
            javaExecutable().toString(),
            "-cp", classPath,
            CounterWorker.class.getName(),
            lockPath.toString(),
            counterPath.toString(),
            Integer.toString(iterations))
            .redirectErrorStream(true)
            .redirectOutput(logFile.toFile())
            .start();
}
~~~

`CounterWorker` là class có `public static void main` được biên dịch cùng test code:

~~~java
import java.nio.file.Path;

public final class CounterWorker {
    public static void main(String[] args) throws Exception {
        Path lockPath = Path.of(args[0]);
        Path counterPath = Path.of(args[1]);
        int iterations = Integer.parseInt(args[2]);

        FileCounter counter = new FileCounter(lockPath, counterPath);
        for (int i = 0; i < iterations; i++) {
            counter.increment();
        }
    }
}
~~~

Parent test tạo counter ban đầu, khởi chạy nhiều process với cùng hai path, chờ mọi process kết thúc trong timeout, kiểm tra exit code và cuối cùng xác minh:

\[
final = initial + processCount \times iterations
\]

Ví dụ: 4 process, mỗi process 300 increment, giá trị ban đầu 0 thì kết quả phải là 1200. Mỗi child là một JVM độc lập nên static `JVM_LOCKS` của chúng không dùng chung; `FileLock` mới là cơ chế phối hợp giữa các process.

Để tăng độ lặp lại, có thể thêm ready marker và start marker: mỗi child ghi một file `ready-<id>` rồi chờ file `START`; parent chỉ tạo `START` sau khi mọi child đã sẵn sàng. Dùng deadline khi chờ marker và kiểm tra child process còn sống. Không chờ bằng vòng lặp vô hạn.

## 12. Kiểm thử cạnh tranh FileLock trực tiếp

Ngoài counter integration test, cần một test nhỏ xác minh hành vi lock:

1. Process A mở lock file và lấy exclusive lock.
2. A ghi marker `LOCK_HELD` để parent biết lock đã được lấy.
3. Process B mở cùng lock file và gọi `tryLock()`.
4. B phải quan sát lock đang bận (hoặc nhận kết quả phù hợp với provider).
5. Parent yêu cầu A nhả lock.
6. B thử lại và phải lấy được lock.

Đối với hai channel trong cùng JVM, `tryLock()` có thể ném `OverlappingFileLockException` khi vùng khóa chồng lấp. Đây là hành vi khác với process khác đang giữ lock. Test phải phân biệt:

- `null`: lock không lấy được vì đang bị giữ ở nơi khác theo semantics provider.
- `OverlappingFileLockException`: lock chồng lấp đã được JVM ghi nhận.
- `IOException`: lỗi mở/khóa file hoặc provider.

Không gom mọi trường hợp thành một assertion chung “lock thất bại”. Thông tin exception giúp xác định code đang thiếu JVM lock hay storage provider gặp vấn đề.

## 13. Test hai process cùng cập nhật một file

Counter test có thể mở rộng thành bài kiểm thử integration:

1. Tạo thư mục temp mới.
2. Tạo lock file path ổn định và counter file.
3. Khởi chạy nhiều `CounterWorker` độc lập.
4. Dùng start marker để chúng bắt đầu gần như cùng lúc.
5. Đặt timeout cho mỗi process và cho toàn test.
6. Nếu process thoát khác 0, đọc log của child để báo lỗi.
7. Kiểm tra final counter chính xác.
8. Chạy lại test với số process và số vòng lặp khác nhau.

Test có thể chạy với hai phiên bản worker:

- Phiên bản có `FileLock`.
- Phiên bản bỏ `FileLock`.

Phiên bản không khóa là negative control. Khi có interleaving phù hợp, nó có thể mất cập nhật; không nên yêu cầu mọi lần chạy ngẫu nhiên đều thất bại. Muốn tái tạo deterministic, thêm barrier giữa read và write trong child protocol.

## 14. Test file lock được giải phóng sau process crash

Một process có thể chết trong khi đang giữ lock. Trên các filesystem hỗ trợ file locking thông thường, OS giải phóng lock khi process/channel kết thúc, nhưng nội dung file đang ghi có thể vẫn dở dang.

Test:

1. Khởi chạy process A, để A lấy lock và ghi marker.
2. Parent xác nhận A đang trong critical section.
3. Parent buộc A kết thúc bất thường trong môi trường test riêng.
4. Khởi chạy process B và thử lấy cùng lock.
5. B phải lấy được lock sau khi A đã kết thúc, nếu provider hỗ trợ semantics đó.
6. Chạy recovery và xác minh dữ liệu chỉ ở trạng thái committed hợp lệ.

Phải tách hai kết quả:

- Lock được giải phóng: quyền truy cập không bị kẹt mãi.
- Data được phục hồi: journal/manifest/atomic replace đưa dữ liệu về trạng thái hợp lệ.

OS giải phóng lock không có nghĩa tự rollback các byte đã ghi. Không dùng file lock như cơ chế transaction hoặc crash recovery.

## 15. Kiểm thử atomic replace với reader và writer đồng thời

Một pattern phổ biến là writer ghi file tạm rồi publish bằng atomic move. Test nên chạy nhiều reader trong khi writer liên tục thay thế nội dung.

Thiết kế dữ liệu test:

- Mỗi payload có generation ID.
- Payload chứa độ dài cố định hoặc cấu trúc có checksum.
- Writer tạo file tạm duy nhất trong cùng thư mục.
- Writer ghi hết byte và force file theo durability contract.
- Writer đóng channel rồi move tạm sang target với `ATOMIC_MOVE`.
- Reader mở target, đọc toàn bộ nội dung và kiểm tra checksum/generation.

Invariant: mỗi reader chỉ thấy một payload hoàn chỉnh thuộc generation cũ hoặc generation mới. Reader không được thấy prefix của generation mới ghép với suffix của generation cũ.

Không khẳng định atomic move được hỗ trợ trên mọi provider. Test phải kiểm tra `AtomicMoveNotSupportedException` và chạy trên filesystem triển khai. Nếu provider không hỗ trợ, protocol publish phải có cơ chế khác và test riêng.

## 16. Kiểm thử multi-file generation

Một file store có thể gồm data, index và manifest. Atomic replace từng file không làm toàn bộ nhóm file trở thành transaction.

Một pattern dễ kiểm thử:

~~~text
store/
  generations/
    gen-104/
      data.bin
      index.bin
      manifest.json
    gen-105/
      data.bin
      index.bin
      manifest.json
  CURRENT
~~~

Writer:

1. Tạo generation directory mới.
2. Ghi data và index.
3. Verify checksum và generation ID.
4. Ghi manifest cuối cùng.
5. Publish pointer `CURRENT` nguyên tử.

Reader:

1. Đọc `CURRENT` một lần.
2. Resolve generation đã chọn.
3. Mở manifest, data và index trong cùng generation.
4. Xác minh generation ID nhất quán.

Test chạy nhiều writer/reader và xác minh reader không bao giờ thấy data generation 105 cùng index generation 104. Reader cần pin generation trong thời gian sử dụng để cleanup không xóa generation cũ quá sớm.

## 17. Kiểm thử append-only log với nhiều writer

Append-only log có thể bị hỏng nếu nhiều writer cùng ghi mà không có framing và serialization rõ ràng.

Các invariant cần kiểm tra:

- Record có header/length hợp lệ.
- Sequence number không bị trùng.
- Checksum từng record khớp.
- Record đã commit có thể parse đầy đủ.
- Tail dở dang được recovery nhận diện theo protocol.
- Không có record của writer này bị xen byte vào giữa record của writer khác.

Test nhiều writer với record chứa `writerId`, `sequence`, payload length và checksum. Sau khi mọi writer kết thúc, scan toàn bộ log và xác minh tập record đúng với tập dự kiến.

Không chỉ kiểm tra tổng số dòng nếu format có thể chứa newline trong payload. Dùng parser đúng framing của file format.

Nếu dùng `FileChannel` append, phải kiểm thử trên provider cụ thể. Không giả định mọi thao tác append của mọi filesystem đều cung cấp atomicity cho record nhiều byte. Có thể serialize writer bằng lock hoặc dùng một writer thread nhận message qua queue.

## 18. Kiểm thử positional I/O và vùng ghi chồng lấp

`FileChannel.read(buffer, position)` và `write(buffer, position)` không thay đổi channel position chung. Chúng hữu ích khi nhiều worker làm việc trên các offset độc lập.

Test:

- Chia file thành các range không chồng lấp.
- Gán mỗi range cho một worker.
- Mỗi worker có `ByteBuffer` riêng.
- Ghi pattern có worker ID và offset.
- Sau khi hoàn tất, đọc lại toàn file và xác minh từng range.

Sau đó tạo test negative với hai worker ghi cùng range. Xác minh rằng protocol khóa hoặc phân vùng dữ liệu ngăn update xung đột. Positional I/O không tự bảo vệ hai writer cùng sửa một vùng byte.

Không chia sẻ cùng một `ByteBuffer` giữa các thread nếu không có đồng bộ. `ByteBuffer` mutable không thread-safe.

## 19. Kiểm thử check-then-act của cleanup

Race giữa writer và cleanup thường khó tái hiện nếu chỉ chạy hai tác vụ ngẫu nhiên. Hãy chèn hook test tại các điểm:

~~~text
Cleanup                         Writer
   |                              |
   | read metadata: EXPIRED       |
   |                              | acquire lock
   |                              | add reference
   |                              | publish metadata
   | acquire lock                 |
   | re-read metadata             |
   | sees ACTIVE/reference        |
   | skip deletion                |
~~~

Test phải chứng minh cleanup đọc lại metadata sau khi lấy lock. Nếu cleanup chỉ kiểm tra một lần trước khi lấy lock, writer có thể thay đổi trạng thái ở giữa và cleanup xóa nhầm.

Các trường hợp cần thử:

- Writer thêm reference trước khi cleanup claim.
- Reader lấy lease ngay trước thời điểm cleanup.
- Legal hold được bật trong lúc candidate chờ.
- Backup worker pin generation trong lúc cleanup chạy.
- Hai cleanup worker cùng claim một candidate.

## 20. Kiểm thử thứ tự lock và deadlock

Nếu một thao tác cần lock A và B, mọi code path nên lấy lock theo cùng một thứ tự toàn cục, ví dụ sort theo lock ID. Nếu worker 1 lấy A rồi chờ B, còn worker 2 lấy B rồi chờ A, cả hai có thể deadlock.

Test:

1. Khởi chạy nhiều worker thao tác trên cặp resource.
2. Tạo contention tại checkpoint sau khi lấy lock đầu tiên.
3. Đặt timeout cho toàn test.
4. Khi timeout, thu thread dump và process log.
5. Xác minh lock được release sau exception/cancellation.

Không chỉ đặt timeout rồi báo “test failed”. Ghi lại actor, lock path, thời gian chờ và phase để chẩn đoán.

## 21. Timeout và xử lý worker bị treo

Mọi concurrency test nên có deadline:

- Thời gian chờ worker sẵn sàng.
- Thời gian chờ barrier/latch.
- Thời gian chờ future.
- Thời gian chờ process con.
- Thời gian chờ shutdown executor.

Khi timeout:

1. Thu log và trạng thái marker.
2. Ghi thread dump nếu có thể.
3. Hủy future hoặc shutdown executor.
4. Buộc dừng process con bị treo trong thư mục test.
5. Giữ artifact cần thiết để điều tra.
6. Đánh dấu test thất bại, không tiếp tục dùng chung fixture.

Không để child process hoặc worker thread còn chạy sau khi test kết thúc; nó có thể sửa file trong test kế tiếp và tạo lỗi giả.

## 22. Kiểm thử exception và cancellation trong critical section

Chèn exception tại các điểm:

- Sau khi lấy JVM lock.
- Sau khi mở lock channel.
- Sau khi lấy FileLock.
- Sau khi đọc dữ liệu.
- Sau khi ghi một phần payload.
- Sau khi force file.
- Trước khi publish manifest/pointer.
- Sau khi publish nhưng trước khi ghi audit completion.

Kiểm tra:

- `ReentrantLock` luôn được nhả trong `finally`.
- `FileLock` và channel được đóng bằng try-with-resources.
- Permit/semaphore được trả đúng một lần.
- Temporary file được giữ hoặc xóa theo recovery policy.
- Commit marker không xuất hiện trước khi payload hợp lệ.
- Recovery có thể tiếp tục sau restart.

Cancellation không tự động đảo ngược các byte đã ghi. Hãy kiểm tra trạng thái disk sau cancellation, không chỉ kiểm tra `Future.isCancelled()`.

## 23. Kiểm thử crash ở các điểm commit

Đối với atomic write hoặc multi-file generation, xây dựng fault injection hook:

~~~text
write temp payload
       |
       v
force payload
       |
       v
write manifest
       |
       v
force manifest
       |
       v
publish CURRENT
       |
       v
write audit
~~~

Dừng process tại từng checkpoint và restart recovery. Với mỗi điểm, xác định trạng thái hợp lệ được phép quan sát:

| Điểm crash | Kết quả mong đợi |
|---|---|
| Trước khi temp payload hoàn tất | CURRENT cũ còn nguyên; temp dở dang được recovery nhận diện. |
| Sau force payload, trước manifest | Payload chưa publish; không được coi là generation active. |
| Sau manifest, trước CURRENT | Generation có thể được kiểm tra rồi publish hoặc quarantine theo protocol. |
| Sau CURRENT, trước audit | Generation mới vẫn phải hợp lệ; audit được reconcile. |
| Trong lúc cleanup generation cũ | CURRENT và generation đang được pin không bị mất. |

Chạy child JVM để có thể kết thúc process thật. Một exception được ném rồi bắt lại trong cùng thread không tương đương với process crash hoặc mất điện.

## 24. Phân biệt process crash, OS crash và power loss

Các mức lỗi khác nhau:

- Thread exception: process vẫn chạy và có thể cleanup.
- Process termination: OS vẫn hoạt động; kernel đóng handle và giải phóng lock.
- OS crash/reboot: cache kernel và trạng thái filesystem có thể mất hoặc được replay.
- Power loss/storage failure: mức bảo vệ phụ thuộc filesystem, controller, thiết bị và cache write.

Test bằng `destroyForcibly()` chủ yếu mô phỏng process bị kết thúc. Nó không chứng minh durability trước power loss. Muốn xác minh durability, cần fault-injection hoặc môi trường thử nghiệm chuyên biệt có khả năng mô phỏng crash/storage fault.

Không thực hiện thử nghiệm power cut trên máy hoặc volume có dữ liệu thật.

## 25. Test lock file path và vòng đời lock

Lock file phải có tên/path ổn định và được mọi process sử dụng nhất quán.

Kiểm thử:

- Hai process mở đúng cùng lock path và tranh chấp exclusive lock.
- Các path alias/symlink không vô tình tạo hai lock file khác nhau.
- Lock file không bị xóa rồi tạo lại khi process khác đang giữ lock.
- Channel đóng thì lock được giải phóng theo provider semantics.
- Process crash không để lock bị kẹt vĩnh viễn.
- Mọi code path mở cùng lock file với vùng khóa tương thích.

Sự tồn tại của lock file không chứng minh lock đang được giữ. Có thể file vẫn tồn tại sau khi mọi process đóng channel. Không xóa lock file chỉ vì muốn “giải phóng khóa”.

## 26. Advisory lock và filesystem/provider

Tính chất advisory hay mandatory của `FileLock` phụ thuộc hệ điều hành và filesystem. Trên môi trường dùng advisory lock, process không lấy lock vẫn có thể ghi file nếu nó bỏ qua protocol. Vì vậy, test cần có:

- Một writer tuân thủ lock.
- Một writer cố ý không tuân thủ để chứng minh lock không phải ACL.
- Kiểm tra code path production đều gọi cùng coordinator.

Semantics có thể khác giữa local filesystem và network filesystem. NFS, SMB, container volume, cloud-mounted filesystem hoặc provider tùy biến cần được kiểm thử riêng. Không lấy kết quả trên NTFS/ext4 làm bằng chứng cho mọi môi trường.

Kiểm tra cả behavior khi:

- Lock blocking.
- `tryLock()` trả `null`.
- `OverlappingFileLockException`.
- Lock bị interrupt hoặc channel bị đóng.
- Process mất kết nối với storage.
- Provider không hỗ trợ loại lock yêu cầu.

Nếu ứng dụng chạy trên nhiều host, xác nhận file lock thực sự được triển khai nhất quán qua network filesystem. Nếu không, cần một distributed lock service hoặc storage design khác.

## 27. Kiểm thử reader không thấy dữ liệu dở dang

Chạy một writer publish liên tục các generation có checksum và nhiều reader đọc đồng thời.

Reader nên:

1. Đọc pointer một lần.
2. Mở generation được chỉ định.
3. Đọc manifest.
4. Xác minh generation ID của data và index.
5. Tính checksum.
6. Ghi nhận kết quả và đóng resource.

Invariant: reader chỉ đọc được generation hoàn chỉnh. Không được đọc pointer mới rồi kết hợp file từ generation cũ do resolve path nhiều lần qua các pointer thay đổi.

Nếu reader nhận lỗi vì generation đã bị cleanup quá sớm, kiểm tra reader lease/pin. Atomic pointer không tự giữ generation cũ sống trong suốt thời gian reader sử dụng.

## 28. Kiểm thử backup và cleanup chạy đồng thời

Backup và cleanup thường chạy nền trong khi writer vẫn tiếp tục hoạt động. Test cần xác minh:

- Backup pin generation trước khi bắt đầu copy.
- Cleanup không xóa generation đang được backup pin.
- Writer publish generation mới không làm backup trộn hai generation.
- Backup manifest ghi đúng generation và checksum.
- Cleanup chỉ xóa generation đã qua retention và không còn reference.
- Crash của backup worker để lại staging có thể nhận diện.
- Crash của cleanup worker không xóa mất commit marker hoặc tombstone.

Chạy nhiều vòng với lịch xen kẽ được điều khiển bằng latch. Sau mỗi vòng, restore backup vào thư mục mới và kiểm tra invariant; chỉ kiểm tra rằng file backup tồn tại là chưa đủ.

## 29. Stress test và giới hạn của nó

Stress test chạy nhiều worker, nhiều process và nhiều vòng lặp với lịch thực thi thay đổi. Nó hữu ích để tìm race hiếm nhưng không chứng minh không còn race.

Một stress test nên:

- Chọn seed ngẫu nhiên có thể tái sử dụng.
- Ghi lại worker/process ID và operation sequence.
- Tăng dần concurrency và số vòng lặp.
- Chạy trên nhiều loại storage/provider cần hỗ trợ.
- Đặt timeout và giới hạn dung lượng test.
- Kiểm tra invariant sau mỗi phase hoặc cuối run.
- Lưu artifact khi thất bại để tái hiện.

Khi test thất bại, ghi seed, số worker, số iteration, OS, filesystem/provider, JVM version và log. Có thể chạy lại cùng seed để tái hiện thứ tự tạo dữ liệu, nhưng scheduler vẫn có thể tạo interleaving khác.

Stress test nên bổ sung cho deterministic test. Không thay thế nó.

## 30. Property-based và model-based testing

Property-based test tạo nhiều chuỗi operation khác nhau, ví dụ:

- Create record.
- Update record.
- Read record.
- Replace generation.
- Append event.
- Snapshot.
- Cleanup.
- Restart/recover.

Sau mỗi chuỗi, kiểm tra invariant như sequence không giảm, checksum hợp lệ, CURRENT trỏ tới generation có manifest và không có record đã commit bị mất.

Model-based test có thể giữ một model đơn giản trong memory làm oracle. Test gửi cùng operation vào model và file store, sau đó so sánh kết quả. Với operation đồng thời, cần xác định các thứ tự tuần tự hợp lệ (linearizable/serializable behavior) mà implementation được phép tạo ra.

Các công cụ như JCStress hữu ích để kiểm tra memory model và phối hợp thread trong JVM. Chúng không thay thế integration test với file system hoặc nhiều JVM.

## 31. Kiểm thử thứ tự operation và linearizability

Đối với API được kỳ vọng hoạt động như một thao tác atomic, ghi lại:

- Thời điểm operation bắt đầu.
- Thời điểm operation kết thúc.
- Input và output.
- Actor/thread/process ID.
- Generation hoặc sequence trước/sau.

Sau đó kiểm tra có tồn tại một thứ tự tuần tự phù hợp với quan hệ thời gian thực hay không. Nếu hai operation chồng lấn, thứ tự tuần tự có thể chọn một trong hai; nếu A kết thúc trước khi B bắt đầu, B không được quan sát trạng thái cũ hơn A khi contract yêu cầu linearizability.

Với một file store, không phải mọi API đều cần linearizable. Hãy xác định contract: read có thể eventual/stale không, append có sequence toàn cục không, snapshot có point-in-time consistency không. Test phải theo đúng contract đã chọn.

## 32. Test dữ liệu không bị trộn giữa các writer

Tạo payload có thể nhận diện:

~~~text
generation=42
writer=process-3
sequence=108
payloadLength=4096
checksum=...
<payload bytes>
~~~

Mỗi writer dùng payload pattern riêng, ví dụ byte lặp theo writer ID và sequence. Reader xác minh:

- Header hợp lệ.
- Payload length đúng.
- Checksum khớp.
- Writer ID/sequence thuộc tập đã phát hành.
- Không có byte xen từ payload khác.

Đừng chỉ kiểm tra file có kích thước đúng. Hai payload bị trộn vẫn có thể có cùng kích thước.

## 33. Test path và fixture isolation

Mỗi test phải có:

- Thư mục temp riêng.
- Lock file riêng.
- Counter/data file riêng.
- Backup/staging/quarantine riêng nếu cần.
- Process log riêng.
- Marker file riêng.

Không hardcode một path như `D:\temp\store-test` cho toàn bộ suite. Test song song có thể cùng xóa, thay thế hoặc khóa file của nhau.

Dùng `Files.createTempDirectory` hoặc JUnit `@TempDir`. Sau test, đóng mọi channel/stream trước khi xóa thư mục. Trên Windows, handle còn mở có thể khiến delete/replace thất bại; đây cũng là dấu hiệu lifecycle resource cần được kiểm tra.

Không dùng `Files.exists` như đồng bộ hóa. Marker file chỉ nên là tín hiệu khi writer tạo marker sau khi hoàn thành bước được định nghĩa và reader kiểm tra deadline/điều kiện rõ ràng.

## 34. Kiểm tra giới hạn tài nguyên khi concurrency tăng

Tăng worker/process có thể làm số channel mở đồng thời vượt giới hạn. Theo dõi:

- Số channel/handle đang mở.
- Số lock đang giữ và thời gian chờ lock.
- Queue depth và thời gian chờ permit.
- Số lần open thất bại.
- Số process/thread còn sống sau timeout.
- Số temporary file còn lại sau test.
- Số generation hoặc staging chưa được cleanup.

Test nên xác minh concurrency limit hoạt động: khi số permit đã dùng hết, worker mới phải chờ hoặc bị từ chối theo policy, không tiếp tục mở file vô hạn.

## 35. Kiểm thử performance dưới contention

Correctness test và performance test trả lời câu hỏi khác nhau. Sau khi correctness đạt, đo:

- Throughput khi 1, 2, 4, 8... worker.
- P50/P95/P99 latency của read/write.
- Thời gian chờ JVM lock và FileLock.
- Số context switch và I/O queue nếu công cụ môi trường hỗ trợ.
- Hiệu năng khi lock file nóng và khi nhiều resource độc lập.

Không dùng một benchmark để chứng minh correctness. Không tối ưu bằng cách bỏ lock nếu invariant yêu cầu transaction tuần tự.

## 36. Ma trận kiểm thử khuyến nghị

| Test | Threads | JVM processes | Mục tiêu |
|---|---:|---:|---|
| Sequential baseline | 1 | 1 | Xác minh logic cơ bản. |
| Shared instance | N | 1 | JVM lock và transaction. |
| Multiple instances | N | 1 | Lock registry theo path. |
| Independent JVMs | 1 mỗi process | N | FileLock liên tiến trình. |
| Mixed workload | N | N | Reader/writer/cleanup cùng hoạt động. |
| Crash holder | 1 | 2+ | Lock release và recovery sau process death. |
| Atomic publish | N readers + writers | 1 hoặc N | Không đọc payload dở dang. |
| Backup/cleanup | N | 1 hoặc N | Pin generation và retention. |
| Provider matrix | N | N | Semantics trên filesystem triển khai. |

Chạy các test quan trọng trên hệ điều hành, filesystem, mount option và JVM version gần production nhất. Test local filesystem không thay thế test network filesystem nếu production dùng NFS/SMB hoặc storage provider khác.

## 37. Đọc kết quả và chẩn đoán lỗi

Khi test thất bại, thu thập:

- Test name, seed và cấu hình concurrency.
- Operation log có sequence và actor ID.
- Thread dump khi timeout.
- Exit code và output của child process.
- File inventory, kích thước, checksum và manifest.
- Lock path, lock range và thời gian giữ lock.
- OS/JVM/filesystem/provider version.
- Temporary artifact và trạng thái recovery.

Không ghi payload nhạy cảm vào log. Ghi ID, generation, checksum và offset thường đủ để xác định record lỗi.

Phân loại failure:

- Assertion/invariant mismatch.
- Timeout/deadlock.
- `OverlappingFileLockException`.
- `AccessDeniedException` hoặc sharing violation.
- `AsynchronousCloseException`.
- `NoSuchFileException` do race hoặc cleanup.
- `Too many open files`.
- Checksum mismatch hoặc record parse failure.

Mỗi nhóm cần hướng điều tra khác nhau; không retry tất cả lỗi như nhau.

## 38. Lỗi thường gặp khi viết concurrency test

### Chỉ chạy nhiều thread và không kiểm tra invariant

Số task hoàn tất không chứng minh dữ liệu đúng. Kiểm tra giá trị cuối, record set, checksum và generation.

### Dùng sleep để ép thứ tự

Test dễ flaky theo tốc độ máy. Dùng latch, barrier và marker có timeout.

### Dùng test cùng JVM để kết luận FileLock giữa process

Static state và JVM lock manager dùng chung. Khởi chạy JVM con.

### Chỉ khóa bước ghi

Read-modify-write vẫn có thể mất update. Lock phải bao toàn bộ transaction.

### Xóa lock file sau khi nhả lock

Process khác có thể vẫn mở file object cũ. Giữ lock path ổn định.

### Chỉ test trên filesystem của laptop

Semantics network filesystem/provider có thể khác. Test trên storage triển khai.

### Cho child process chạy vô hạn

Suite có thể treo và để lại process. Dùng timeout, log riêng và destroy khi cần.

### Chỉ test process crash rồi kết luận power-loss safe

Process death không mô phỏng OS crash hoặc mất điện. Tách các mức fault.

### Dùng stress test thay deterministic test

Race có thể hiếm và không xuất hiện trong lần chạy. Điều khiển interleaving tại checkpoint.

### Xem FileLock như transaction

Lock không rollback byte đã ghi và không tự tạo atomic multi-file commit. Cần journal/generation/recovery protocol.

## 39. Quy trình xây dựng test suite

1. Viết rõ invariant và contract concurrency cho từng loại file.
2. Tách test thread-level và process-level.
3. Dùng temp directory riêng cho từng test.
4. Tạo deterministic interleaving cho lost update và check-then-act.
5. Kiểm thử JVM lock registry và FileLock riêng biệt.
6. Khởi chạy JVM con để kiểm tra cross-process behavior.
7. Chạy reader/writer test cho atomic replace và multi-file generation.
8. Chèn exception, cancellation và process crash ở từng commit checkpoint.
9. Đặt timeout, thu log/thread dump và dọn child process.
10. Chạy stress/property test với seed có thể tái sử dụng.
11. Chạy provider matrix trên storage gần production.
12. Đo contention/performance sau khi correctness đạt.

## Bài tập thực hành

Tạo một file counter ban đầu bằng 0. Trước tiên, viết test deterministic bằng `CountDownLatch` để buộc hai thread cùng đọc giá trị 0 rồi ghi kết quả. Chứng minh final value bằng 1 dù có hai lần increment. Sau đó triển khai `FileCounter` dùng một `ReentrantLock` chung trong JVM và `FileLock` trên lock file ổn định; chạy 8 thread, mỗi thread 500 lần increment và xác minh kết quả bằng 4000.

Tiếp theo, tạo class `CounterWorker` có `main` và khởi chạy 4 JVM con bằng `ProcessBuilder`. Mỗi process thực hiện 300 lần increment trên cùng data file và lock file. Dùng ready/start marker để đồng bộ điểm bắt đầu, timeout để tránh treo, log riêng cho từng child và xác minh kết quả cuối là 1200. Chạy thêm negative control bỏ `FileLock` và ghi nhận lost update nếu interleaving xảy ra.

Cuối cùng, viết test reader/writer cho atomic generation publish: writer tạo payload có generation và checksum rồi publish pointer; nhiều reader đọc pointer một lần và xác minh data/index cùng generation. Chèn process crash trước và sau commit marker, chạy recovery và chứng minh reader không thấy generation dở dang. Chạy các test trên filesystem mục tiêu, ghi lại OS, provider, số thread/process, số vòng lặp, thời gian chờ lock và mọi invariant đã kiểm tra.
