# Quản lý nhiều tệp đang mở khi xử lý theo lô

## 1. Vì sao xử lý theo lô có thể làm cạn file descriptor?

Một job batch có thể cần đọc hàng nghìn hoặc hàng triệu tệp: nhập dữ liệu, tính checksum, chuyển đổi định dạng, nén archive, lập chỉ mục hoặc tổng hợp báo cáo. Lỗi thường gặp là mở tất cả tệp cùng lúc, giữ stream/channel trong danh sách rồi mới bắt đầu xử lý. Cách làm này khiến số file descriptor hoặc handle tăng theo tổng số tệp thay vì số tệp đang thực sự được xử lý.

Trên Unix/Linux, mỗi file, socket, pipe và một số tài nguyên I/O được process mở thường chiếm một file descriptor (FD). Trên Windows, process dùng handle cho file, socket và các đối tượng hệ điều hành; Java che giấu phần lớn khác biệt này qua stream/channel, nhưng giới hạn handle và tài nguyên hệ điều hành vẫn tồn tại.

Nếu process chạm giới hạn, thao tác mở tệp mới có thể thất bại với lỗi như `Too many open files` hoặc `EMFILE` trên Unix-like OS. Khi đó ứng dụng có thể không mở được cả file log, socket hoặc file tạm, làm sự cố lan rộng ra ngoài batch đang chạy.

Nguyên tắc quản lý là **số tệp đang mở phải bị giới hạn độc lập với tổng số tệp trong batch**. Mở tài nguyên sát lúc cần dùng, đóng ngay sau khi hoàn tất, và chỉ chạy song song trong mức ngân sách FD đã tính.

## 2. File descriptor là một phần của ngân sách process

File descriptor là một số nguyên nhỏ mà process dùng để tham chiếu tới một đối tượng I/O do kernel quản lý. Descriptor thường được tạo khi mở file, socket, pipe hoặc duplicate một descriptor hiện có. Descriptor tồn tại cho đến khi được đóng hoặc process kết thúc.

Một batch job không chỉ tiêu thụ FD cho các tệp dữ liệu. Process còn cần descriptor cho:

- Standard input, output và error.
- File log, file cấu hình và file tạm.
- Socket HTTP, database, message broker và DNS tùy runtime.
- Pipe giữa process, socket nội bộ và IPC.
- Directory stream trong lúc duyệt cây thư mục.
- File archive, file index hoặc file output đang được ghi.

Do đó, không được dùng toàn bộ giới hạn FD cho tệp dữ liệu. Phải dành headroom cho hoạt động bình thường của service, log, health check, kết nối downstream và xử lý lỗi.

### 2.1. Giới hạn theo hệ điều hành

Trên Linux, giới hạn số FD của process thường được kiểm soát bởi `RLIMIT_NOFILE`, có soft limit và hard limit. Soft limit là mức áp dụng cho process; hard limit là trần mà process không thể tự nâng vượt qua nếu không có quyền phù hợp.

Các lệnh kiểm tra thường dùng:

```bash
ulimit -n
cat /proc/<pid>/limits
```

`ulimit -n` hiển thị giới hạn của shell hiện tại và các process con được tạo từ shell đó. `/proc/<pid>/limits` cho biết giới hạn của process đang chạy. Trong container, cần kiểm tra đúng namespace và cấu hình runtime/container vì giá trị ở host chưa chắc là giá trị của process trong container.

Trên macOS có thể dùng `ulimit -n` và `lsof -p <pid>` để xem giới hạn và descriptor đang mở. Trên Windows, cần xem số handle của process bằng công cụ hệ điều hành như Process Explorer hoặc công cụ chẩn đoán handle; không nên diễn giải `RLIMIT_NOFILE` theo cách của Unix.

### 2.2. EMFILE và ENFILE

Trên Unix-like OS, hai lỗi thường bị nhầm:

- `EMFILE`: process đã đạt giới hạn descriptor riêng.
- `ENFILE`: bảng file handle toàn hệ thống đã cạn hoặc đạt giới hạn hệ thống.

`EMFILE` thường hướng điều tra tới process có quá nhiều FD mở hoặc giới hạn process quá thấp. `ENFILE` có thể ảnh hưởng nhiều process và cần kiểm tra host/kernel cùng workload khác. Tên lỗi và cách ánh xạ sang exception Java phụ thuộc API và hệ điều hành.

## 3. Tính ngân sách FD trước khi chọn batch size

Hãy xác định giới hạn FD, số descriptor nền mà process đã sử dụng và phần dự phòng cần giữ. Có thể ước lượng ngân sách dành cho batch như sau:

\[
FD_{batch} = FD_{limit} - FD_{baseline} - FD_{reserve}
\]

Trong đó:

- `FD_limit`: soft limit hoặc giới hạn thực tế áp dụng cho process/container.
- `FD_baseline`: số descriptor service đang dùng khi không chạy batch.
- `FD_reserve`: headroom dành cho log, socket mới, file tạm, health check và dao động tải.

Nếu mỗi worker đồng thời mở tối đa `FD_per_task` descriptor, giới hạn worker theo FD có thể ước lượng:

\[
workers_{FD} = \left\lfloor \frac{FD_{batch}}{FD_{per\_task}} \right\rfloor
\]

Ví dụ giả định process có soft limit 1.024 FD, baseline 180 FD và reserve 220 FD. Ngân sách còn lại cho batch là 624 FD. Nếu một task mở tối đa 2 file dữ liệu và 1 file phụ, số worker theo FD không nên vượt quá 208. Đây chỉ là giới hạn theo FD; CPU, heap, I/O throughput, database hoặc storage có thể yêu cầu mức thấp hơn.

Khi một task có thể mở số tệp biến thiên, hãy dùng giá trị cực đại có kiểm soát hoặc giới hạn số resource mở bên trong task. Không lập ngân sách dựa trên số trung bình nếu một số đường code có thể mở nhiều tệp hơn đáng kể.

## 4. Mở và đóng tệp theo đúng vòng đời

### 4.1. Dùng try-with-resources

Các stream/channel triển khai `AutoCloseable` nên được quản lý bằng try-with-resources. Java sẽ gọi `close()` khi rời khỏi block, kể cả khi code ném exception.

```java
void processOne(Path path) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(
            path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            processLine(line);
        }
    }
}
```

Mỗi lần gọi `processOne`, file được mở trước khi đọc và đóng khi method kết thúc. Nếu batch có một triệu tệp, số lần mở/đóng có thể lên tới một triệu, nhưng số FD đồng thời vẫn nhỏ nếu xử lý tuần tự.

### 4.2. Đóng tất cả resource liên quan

Một operation có thể mở nhiều resource phụ thuộc nhau, ví dụ reader và writer. Đặt tất cả vào cùng try-with-resources:

```java
void convert(Path source, Path target) throws IOException {
    try (BufferedReader reader = Files.newBufferedReader(source);
         BufferedWriter writer = Files.newBufferedWriter(target)) {
        String line;
        while ((line = reader.readLine()) != null) {
            writer.write(transform(line));
            writer.newLine();
        }
    }
}
```

Java đóng các resource theo thứ tự ngược với thứ tự khai báo. Nếu `close()` của một resource ném exception trong khi thân block cũng đã ném exception, exception cleanup có thể được lưu dưới dạng suppressed exception; hãy giữ lại thông tin này khi ghi log.

### 4.3. Không giữ stream trong collection

Tránh mở tất cả stream rồi lưu chúng để xử lý sau:

```java
// Không nên: số FD tăng theo số file trong danh sách.
List<BufferedReader> readers = new ArrayList<>();
for (Path path : paths) {
    readers.add(Files.newBufferedReader(path));
}
```

Nếu mở lỗi ở giữa vòng lặp, các reader đã mở trước đó cũng cần được đóng. Nếu danh sách lớn, cách làm này còn giữ nhiều buffer và object trong heap. Thay vào đó, giữ `Path` hoặc metadata nhỏ, rồi mở từng file khi task bắt đầu xử lý.

## 5. Duyệt thư mục mà không làm rò rỉ directory stream

`Files.list()`, `Files.walk()` và `Files.find()` trả về `Stream` có thể giữ tài nguyên hệ điều hành. Phải đóng stream bằng try-with-resources:

```java
try (Stream<Path> files = Files.list(inputDirectory)) {
    files.filter(Files::isRegularFile)
         .forEach(this::submitOrProcess);
}
```

Với cây thư mục sâu:

```java
try (Stream<Path> paths = Files.walk(rootDirectory)) {
    paths.filter(Files::isRegularFile)
         .forEach(this::submitOrProcess);
}
```

Không gọi `Files.walk(root).toList()` trên cây quá lớn nếu không cần giữ toàn bộ danh sách path trong heap. Có thể xử lý theo luồng hoặc chia thành các chunk metadata nhỏ.

`Files.walk()` duyệt cây theo kiểu lazy và giữ directory stream trong quá trình traversal. Đóng stream khi hoàn tất hoặc khi traversal thất bại. Nếu callback ném exception, try-with-resources vẫn đóng stream.

Nếu cần dùng `DirectoryStream` trực tiếp, cũng phải đóng:

```java
try (DirectoryStream<Path> entries =
         Files.newDirectoryStream(inputDirectory, "*.csv")) {
    for (Path path : entries) {
        processOne(path);
    }
}
```

Không để iterator hoặc stream thoát khỏi scope mà không có owner chịu trách nhiệm đóng resource. Đối với traversal lồng nhau, tránh mở nhiều directory stream rồi giữ chúng trong stack callback lâu hơn cần thiết.

## 6. Xử lý tuần tự, theo chunk và theo batch

### 6.1. Xử lý tuần tự

Đây là lựa chọn đơn giản và dễ kiểm soát nhất khi throughput cho phép:

```java
void processDirectory(Path directory) throws IOException {
    try (DirectoryStream<Path> entries =
            Files.newDirectoryStream(directory, "*.dat")) {
        for (Path path : entries) {
            if (Files.isRegularFile(path)) {
                processOne(path); // File được đóng trước file tiếp theo.
            }
        }
    }
}
```

Ưu điểm là số FD dữ liệu rất thấp, lỗi dễ truy vết và thứ tự xử lý rõ ràng. Hạn chế là không tận dụng được I/O song song nếu storage có thể phục vụ nhiều request đồng thời.

### 6.2. Chia danh sách thành chunk

Nếu cần xử lý theo batch, có thể lấy một nhóm path nhỏ, xử lý xong rồi mới lấy nhóm tiếp theo. Chunk giới hạn số task và metadata trong bộ nhớ. Quan trọng là không mở mọi file trong chunk cùng lúc nếu không cần.

```java
for (List<Path> chunk : chunks(paths, 100)) {
    for (Path path : chunk) {
        processOne(path);
    }
}
```

Kích thước 100 chỉ là ví dụ. Nếu `Path` list đã có sẵn từ nguồn metadata, chunk chủ yếu giới hạn công việc đang chờ. Nếu danh sách path rất lớn, hãy đọc metadata theo trang hoặc stream thay vì materialize toàn bộ.

### 6.3. Tách metadata khỏi resource đang mở

Một task trong queue nên giữ `Path`, ID hoặc metadata nhỏ. Không mở `InputStream` trước rồi mới submit task nếu task có thể phải chờ lâu trong queue. Làm vậy sẽ giữ FD trong thời gian chờ, kể cả worker chưa bắt đầu đọc.

Mở file bên trong task giúp vòng đời FD gắn với thời gian thực thi thực tế:

```java
executor.execute(() -> {
    try {
        processOne(path); // Mở và đóng bên trong task.
    } catch (IOException failure) {
        recordFailure(path, failure);
    }
});
```

Nếu submit bị từ chối, chưa có file nào được mở trong task. Nếu resource đã được mở trước submit vì lý do đặc biệt, caller phải đóng resource khi submit thất bại hoặc task bị hủy trước khi bắt đầu.

## 7. Song song có giới hạn

Song song có thể tăng throughput, nhưng mỗi worker có thể giữ một hoặc nhiều FD trong suốt thời gian xử lý. Số worker phải nằm trong ngân sách FD, CPU, heap và năng lực storage.

### 7.1. Giới hạn số task đang chạy và đang chờ

Ví dụ dưới đây dùng `CompletionService` để chỉ giữ tối đa `parallelism` task đã submit mà chưa thu kết quả. Mỗi task mở file bên trong `processOne()` và đóng file trước khi hoàn tất.

```java
void processFiles(List<Path> paths, int parallelism)
        throws InterruptedException, ExecutionException {
    if (parallelism <= 0) {
        throw new IllegalArgumentException("parallelism must be positive");
    }

    ExecutorService pool = Executors.newFixedThreadPool(parallelism);
    CompletionService<Void> completed =
            new ExecutorCompletionService<>(pool);
    int inFlight = 0;

    try {
        for (Path path : paths) {
            completed.submit(() -> {
                processOne(path);
                return null;
            });
            inFlight++;

            if (inFlight >= parallelism) {
                completed.take().get();
                inFlight--;
            }
        }

        while (inFlight > 0) {
            completed.take().get();
            inFlight--;
        }
    } catch (InterruptedException interrupted) {
        pool.shutdownNow();
        Thread.currentThread().interrupt();
        throw interrupted;
    } finally {
        pool.shutdown();
        if (Thread.currentThread().isInterrupted()) {
            pool.shutdownNow();
        } else {
            try {
                if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                    pool.shutdownNow();
                    if (!pool.awaitTermination(30, TimeUnit.SECONDS)) {
                        recordPoolDidNotTerminate();
                    }
                }
            } catch (InterruptedException interrupted) {
                pool.shutdownNow();
                Thread.currentThread().interrupt();
                throw interrupted;
            }
        }
    }
}
```

Đây là ví dụ khung cho batch có danh sách path đã biết. `processOne()` cần đóng file bằng try-with-resources; `recordPoolDidNotTerminate()` là hook logging/metrics của ứng dụng. Trong production, cần xác định chính sách khi một task ném `ExecutionException`: có dừng submit phần còn lại, tiếp tục các file khác hay ghi nhận lỗi theo từng file. Nếu dừng sớm, executor vẫn cần drain hoặc cancel task đã submit và chờ worker kết thúc trước khi đóng các dependency dùng chung.

`newFixedThreadPool()` có queue nội bộ không giới hạn, nhưng ví dụ giới hạn số task in-flight bằng cách đợi một completion sau mỗi `parallelism` lần submit. Vì vậy số task đã submit nhưng chưa thu kết quả bị chặn ở mức `parallelism`. Nếu bỏ logic in-flight này và submit toàn bộ triệu file, queue có thể giữ lượng lớn Runnable/path trong heap dù số worker cố định.

### 7.2. Ước lượng concurrency

Giả sử một worker mở tối đa một file input và một file output. Nếu batch được phép dùng 100 FD, mức worker tối đa theo FD là 50. Nhưng nếu mỗi worker còn mở một file phụ để tra cứu, mức tối đa giảm còn khoảng 33. Cần cộng cả FD nền và reserve trước khi chọn số worker.

Thực tế nên bắt đầu với concurrency thấp, đo throughput, queue wait, FD peak và storage latency, rồi tăng dần. Tăng worker quá cao có thể làm storage queue sâu hơn, tăng seek/metadata contention và giảm throughput tổng thể.

### 7.3. Tránh parallel stream không có ngân sách rõ ràng

`parallelStream()` có thể dùng common ForkJoinPool và khiến số thao tác file đồng thời phụ thuộc vào scheduler chung. Nếu mỗi phần tử mở file hoặc gọi blocking I/O, việc dùng parallel stream không tự tạo giới hạn FD theo nhu cầu ứng dụng.

Với batch I/O, executor có concurrency và queue capacity rõ ràng thường dễ quan sát và kiểm soát hơn. Nếu dùng parallel stream, phải có cơ chế admission/limiting bên trong và hiểu ảnh hưởng tới common pool cùng workload khác.

## 8. Giới hạn số file mở bằng semaphore

Khi số worker không phản ánh chính xác số file mỗi task mở, có thể đặt một semaphore ở abstraction quản lý file. Mỗi lần mở resource, task lấy permit; khi đóng resource, permit được trả.

```java
final class OpenFileBudget {
    private final Semaphore permits;

    OpenFileBudget(int maxOpenFiles) {
        this.permits = new Semaphore(maxOpenFiles, true);
    }

    <T> T withInput(Path path, IOFunction<InputStream, T> action)
            throws IOException, InterruptedException {
        permits.acquire();
        try (InputStream input = Files.newInputStream(path)) {
            return action.apply(input);
        } finally {
            permits.release();
        }
    }
}
```

`IOFunction` trong ví dụ là functional interface do ứng dụng định nghĩa để cho phép callback ném `IOException`. Có thể dùng `tryAcquire(timeout, unit)` thay cho `acquire()` nếu không muốn task chờ permit vô hạn. Khi không lấy được permit trong deadline, trả lỗi quá tải hoặc backpressure upstream.

Permit phải được lấy trước khi mở file và trả đúng một lần sau khi file đã đóng. Nếu mở file thất bại, `finally` vẫn trả permit. Không trả permit trước `close()`, nếu không task khác có thể mở thêm file trong khi descriptor cũ vẫn còn.

Semaphore trong một JVM chỉ giới hạn process đó. Nếu nhiều instance cùng mở tệp trên host hoặc filesystem dùng chung, tổng tải cần được tính ở cấp host/service hoặc hệ thống lưu trữ. Cũng cần trừ baseline FD không được quản lý bởi semaphore.

## 9. Không giữ file mở trong lúc chờ dependency khác

Một lỗi tinh vi là mở file, đọc một phần rồi gọi HTTP/database trong khi vẫn giữ stream mở. Nếu dependency chậm, file descriptor bị giữ lâu dù thao tác file đã tạm dừng.

Nên tách các giai đoạn:

1. Đọc phần dữ liệu cần thiết và đóng file.
2. Gọi dependency hoặc chờ semaphore/connection pool.
3. Mở lại file nếu cần ghi kết quả, hoặc ghi sang file tạm.

Nếu dữ liệu quá lớn để giữ trong heap, dùng streaming hoặc file tạm có vòng đời rõ ràng. Đừng giải quyết FD bằng cách đọc toàn bộ file vào `byte[]` nếu việc đó làm heap tăng quá ngân sách.

Khi xử lý một cặp input/output, giữ cả hai file mở trong khoảng thời gian cần thiết là hợp lý. Nhưng không nên giữ hàng trăm file output mở chỉ vì sẽ ghi kết quả sau khi hoàn tất tất cả input.

## 10. Ghi output an toàn và đóng file khi có lỗi

Khi batch tạo file output, có thể ghi vào file tạm cùng filesystem rồi rename sang tên đích sau khi ghi hoàn tất. Cách này giúp consumer không đọc một file đích đang ghi dở.

```java
void writeAtomically(Path target, byte[] content) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Path temp = Files.createTempFile(
            parent, target.getFileName().toString(), ".part");
    boolean moved = false;

    try {
        try (OutputStream out = Files.newOutputStream(temp)) {
            out.write(content);
        }

        try {
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            Files.move(temp, target, StandardCopyOption.REPLACE_EXISTING);
        }
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
```

Đoạn code minh họa ghi file tạm và đóng stream trước khi move. `ATOMIC_MOVE` phụ thuộc filesystem; fallback `REPLACE_EXISTING` không bảo đảm atomic. Nếu dữ liệu rất lớn, hãy stream trực tiếp vào temp file thay vì giữ toàn bộ `byte[]` trong heap. Trong production cần xử lý quyền truy cập, tên temp, durability/fsync nếu yêu cầu, và tình huống process crash để dọn file `.part` còn sót.

## 11. Đóng resource trong các đường lỗi và cancellation

Batch thường gặp lỗi giữa chừng: file không tồn tại, permission bị từ chối, disk đầy, network filesystem timeout hoặc task bị interrupt. Mọi đường kết thúc phải đóng stream/channel.

Try-with-resources bảo đảm `close()` được gọi khi rời block. Tuy nhiên, nếu API đang block không phản ứng với interrupt, task có thể chưa thoát khỏi block ngay. Cần timeout phù hợp hoặc cơ chế cancel/close riêng của API.

Nếu task bị hủy khi còn nằm trong executor queue, thân task chưa chạy nên try-with-resources bên trong task không được thực thi. Vì thế, không nên mở file trước khi submit. Nếu buộc phải mở trước, caller phải đóng resource khi submit thất bại hoặc task bị cancel trước khi bắt đầu.

Khi `shutdownNow()` trả về các task chưa bắt đầu, coordinator cần xử lý chúng theo semantics batch và giải phóng tài nguyên đã chuẩn bị trước đó. Không giả định executor sẽ tự gọi cleanup cho object Runnable bị loại khỏi queue.

## 12. Chẩn đoán cạn file descriptor

### 12.1. Dấu hiệu

- Mở file mới thất bại với `Too many open files` hoặc `EMFILE`.
- Socket mới không mở được hoặc logging không ghi được file.
- Số FD tăng theo thời gian dù số task đang chạy không tăng.
- Batch chạy càng lâu càng dễ lỗi, nhất là khi có exception hoặc retry.
- Số file mở sau khi job kết thúc không trở về baseline.
- Container/service có lỗi tạo pipe, socket hoặc file tạm ngoài luồng batch.

### 12.2. Kiểm tra process trên Linux

```bash
cat /proc/<pid>/limits
ls -1 /proc/<pid>/fd | wc -l
ls -l /proc/<pid>/fd
lsof -p <pid>
```

`/proc/<pid>/fd` liệt kê descriptor đang mở của process. `lsof -p` giúp xem loại file/socket và đường dẫn tương ứng nếu công cụ được cài. Có thể lấy snapshot nhiều thời điểm để xem descriptor nào tăng liên tục.

Đếm tổng FD chỉ cho biết mức sử dụng, chưa chỉ ra owner trong code. Hãy nhóm theo loại descriptor/path, đối chiếu với số batch task đang chạy và tìm đường code mở nhưng không đóng.

### 12.3. Phân biệt leak với concurrency cao hợp lệ

Nếu FD tăng cùng số worker đang hoạt động rồi giảm khi batch hoàn tất, có thể đây là mức sử dụng hợp lệ. Nếu FD tăng theo tổng số file đã xử lý và không giảm dù task đã kết thúc, nghi ngờ leak.

So sánh:

- Số file đang xử lý và số task in-flight.
- Số stream/channel được mở bởi mỗi task.
- Số FD trước, trong và sau batch.
- FD theo loại: regular file, directory, socket, pipe.
- Tốc độ tăng FD theo thời gian và số file đã hoàn tất.

Một descriptor bị leak có thể không còn xuất hiện trong danh sách object Java dễ thấy nếu native/library code giữ handle. Cần kiểm tra cả thư viện và API bên dưới.

## 13. Metrics và cảnh báo

Với batch xử lý tệp, nên theo dõi:

| Metric | Ý nghĩa |
|---|---|
| `process_open_fds` | Số descriptor/handle đang mở của process nếu runtime/agent cung cấp |
| `open_fd_limit` | Giới hạn áp dụng cho process |
| `fd_utilization` | Tỷ lệ FD đang dùng so với limit |
| `files_opened_total` | Tổng số lần mở file |
| `files_closed_total` | Tổng số lần đóng file |
| `file_open_failures_total` | Số lần mở file thất bại |
| `batch_in_flight` | Số task batch đang chạy hoặc đang chờ |
| `batch_queue_depth` | Số task chờ xử lý |
| `file_processing_duration` | Thời gian xử lý từng file hoặc phân vị theo nhóm |
| `fd_peak_per_batch` | Mức FD cao nhất trong một batch |

Không phải JVM nào cũng cung cấp process FD metrics qua JMX mặc định. Có thể lấy từ OS exporter, container metrics hoặc agent phù hợp. Cần phân biệt FD count với số object `InputStream` trong heap: hai số này không nhất thiết bằng nhau.

Đặt cảnh báo theo tỷ lệ sử dụng và tốc độ tăng, có headroom cho burst. Ví dụ cảnh báo khi FD utilization duy trì trên ngưỡng vận hành trong vài phút hoặc tăng liên tục sau khi batch hoàn tất. Ngưỡng cụ thể phụ thuộc baseline và limit thực tế.

## 14. Khi nào nên tăng giới hạn FD?

Tăng `RLIMIT_NOFILE` có thể phù hợp nếu:

- Workload hợp lệ cần nhiều file/socket đồng thời.
- Đã xác minh tất cả resource được đóng đúng lifecycle.
- Concurrency có giới hạn và được tính từ ngân sách.
- Host/container có khả năng đáp ứng mức descriptor mới.
- Giới hạn hệ thống, runtime và orchestration đã được cấu hình đồng bộ.

Không tăng giới hạn để che giấu leak. Nếu ứng dụng mở một FD cho mỗi file đã xử lý và không đóng, nâng limit chỉ kéo dài thời gian trước khi lỗi xảy ra. Cũng không đặt limit bằng một giá trị rất lớn mà không kiểm tra memory/kernel overhead và giới hạn cấp hệ thống.

Trong container/Kubernetes, cấu hình limit có thể nằm ở runtime, node hoặc security context tùy môi trường. Xác minh giá trị bên trong process thực tế sau khi deploy; cấu hình trên host không đảm bảo container nhận cùng giá trị.

## 15. Những sai lầm thường gặp

- **Mở tất cả tệp trước khi xử lý:** FD tăng theo tổng số file. Mở từng file hoặc dùng cửa sổ in-flight hữu hạn.
- **Đóng stream chỉ ở nhánh thành công:** exception làm rò rỉ FD. Dùng try-with-resources.
- **Quên đóng `Files.walk()`/`Files.list()`:** directory stream bị giữ. Đóng Stream bằng try-with-resources.
- **Submit task sau khi đã mở file:** task nằm trong queue vẫn giữ FD. Mở file bên trong task.
- **Dùng parallel stream cho blocking I/O không giới hạn:** concurrency khó kiểm soát. Dùng executor/admission control có budget.
- **Giới hạn worker nhưng submit hàng triệu task cùng lúc:** queue giữ nhiều Runnable và metadata trong heap. Giới hạn in-flight hoặc queue capacity.
- **Trả semaphore permit trước khi đóng file:** số file thực tế có thể vượt budget. Trả permit sau close.
- **Dùng số FD trung bình để lập ngân sách:** một task đặc biệt có thể mở nhiều file. Tính theo worst-case có kiểm soát.
- **Tăng ulimit khi chưa tìm leak:** chỉ trì hoãn sự cố. Kiểm tra FD theo thời gian và vòng đời resource.
- **Đọc toàn bộ file vào heap để giảm FD:** có thể chuyển lỗi FD thành heap exhaustion. Dùng streaming/chunk.
- **Đóng connection pool khi task còn chạy:** task có thể đang mượn connection. Shutdown theo thứ tự ownership.

## 16. Checklist thiết kế batch I/O

- Đã biết soft/hard FD limit của đúng process/container chưa?
- Đã đo baseline FD khi service hoạt động bình thường chưa?
- Đã dành reserve cho log, socket, pipe, health check và file tạm chưa?
- Mỗi task mở tối đa bao nhiêu file/descriptor?
- Số worker có nằm trong ngân sách FD và storage throughput không?
- Queue/in-flight task có giới hạn không?
- Task có giữ `Path`/metadata nhỏ thay vì mở file trước khi submit không?
- Stream, channel, `DirectoryStream`, `Files.list()` và `Files.walk()` có được đóng không?
- Mọi đường exception, timeout, cancellation và shutdown đều cleanup không?
- Semaphore permit có được trả sau khi resource đã đóng không?
- Có theo dõi FD peak, open failure và FD sau khi batch hoàn tất không?
- Đã kiểm thử với số file lớn, permission error, disk full, cancellation và shutdown chưa?
- Nếu tăng limit, đã chứng minh workload cần thiết và host/container có headroom chưa?

## 17. Kết luận

Quản lý nhiều tệp đang mở là bài toán ngân sách tài nguyên, không phải chỉ là tăng giới hạn hệ điều hành. File descriptor được dùng chung cho file, socket, pipe và nhiều tài nguyên I/O khác; batch mở quá nhiều file có thể làm process mất khả năng mở cả log hoặc kết nối cần thiết.

Hãy mở file sát thời điểm xử lý, đóng bằng try-with-resources, đóng stream duyệt thư mục, giữ queue và số task in-flight hữu hạn, đồng thời tính concurrency từ FD budget cùng năng lực storage. Theo dõi FD theo thời gian để phân biệt mức sử dụng hợp lệ với leak. Chỉ tăng giới hạn sau khi đã xác minh lifecycle và chứng minh workload cần thêm capacity. Cách làm này giữ số file đang mở ổn định ngay cả khi tổng số tệp trong batch rất lớn.
