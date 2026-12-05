# Sửa rò rỉ stream và descriptor trong tác vụ xử lý nhiều tệp

Một tác vụ quét thư mục, đọc hàng nghìn tệp rồi tổng hợp dữ liệu có thể chạy đúng với vài tệp nhưng thất bại khi đưa vào production. Sau nhiều batch, số file descriptor tăng dần, ứng dụng gặp lỗi “Too many open files”, việc mở file mới thất bại và các thao tác không liên quan cũng có thể bị ảnh hưởng. Nguyên nhân thường là stream hoặc handle không được đóng trên mọi nhánh thực thi, hoặc chương trình mở quá nhiều tệp cùng lúc.

Trong Java, nhiều API trả về một object có thể đóng nhưng không tự đóng khi terminal operation kết thúc. Đặc biệt, Files.list, Files.walk, Files.find và Files.lines trả về Stream có liên kết với tài nguyên hệ thống; phải gọi close, thường thông qua try-with-resources. Tác vụ xử lý nhiều tệp còn phải giới hạn số tệp mở đồng thời, giữ ownership rõ ràng và bảo đảm cleanup khi exception, cancellation hoặc task bị từ chối.

Bài thực hành này xây dựng một bộ xử lý tệp có thể tái hiện leak, sửa bằng try-with-resources, mở rộng sang nhiều tệp và kiểm tra số descriptor sau nhiều vòng chạy.

Các đoạn code là ví dụ theo từng phần, không phải một class hoàn chỉnh duy nhất; cần ghép helper/import theo ứng dụng. Files.lines và Files.walk có từ Java 8; List.of, InputStream.transferTo và cú pháp try với biến resource có sẵn từ Java 9; String.isBlank có từ Java 11; Stream.toList có từ Java 16. Nếu dùng JDK cũ hơn, thay các API tương ứng bằng Arrays.asList, vòng lặp copy, trim().isEmpty() hoặc collect(Collectors.toList()).

## 1. Mục tiêu và tình huống lab

Một job nhận thư mục đầu vào, đọc từng file văn bản, đếm số dòng hợp lệ rồi ghi kết quả. Job chạy theo batch và có thể xử lý hàng nghìn tệp.

Mục tiêu:
- Tìm các API giữ file descriptor hoặc directory handle.
- Tái hiện lỗi do stream không được đóng.
- Đóng đúng mọi resource trên nhánh thành công và thất bại.
- Không mở toàn bộ tệp trước khi xử lý.
- Giới hạn concurrency để số descriptor không vượt ngân sách.
- Kiểm tra cleanup khi exception và cancellation.
- Đo descriptor count trước/sau nhiều batch để phát hiện xu hướng tăng.

### 1.1. Phạm vi tài nguyên

| Resource | API ví dụ | Cách đóng |
| --- | --- | --- |
| File stream | Files.newInputStream, Files.newOutputStream | close |
| Reader/writer | Files.newBufferedReader, Files.newBufferedWriter | close |
| File channel | FileChannel.open | close |
| Directory stream | Files.newDirectoryStream | close |
| Lazy file stream | Files.list, Files.walk, Files.find, Files.lines | Stream.close |
| Archive | ZipFile, JarFile | close |
| Random access file | RandomAccessFile | close |
| Socket/channel | Socket, SocketChannel | close |

Không phải mọi object tên Stream đều giữ descriptor. Stream API được tạo từ collection trong memory thường không sở hữu OS handle. Cần xác định API nào mở tài nguyên bên ngoài và ai chịu trách nhiệm đóng nó.

## 2. Phân biệt Stream API và resource-backed stream

Java Stream là abstraction để xử lý chuỗi phần tử. Một stream có thể chỉ đọc collection trong memory, hoặc có thể giữ file/directory handle.

Ví dụ stream không giữ file descriptor:

~~~java
List<String> names = List.of("a", "b", "c");
long count = names.stream().count();
~~~

Ví dụ stream có resource cần đóng:

~~~java
try (Stream<String> lines =
         Files.lines(path, StandardCharsets.UTF_8)) {
    long count = lines.count();
}
~~~

Terminal operation như count, forEach, collect hoặc findFirst không tự động gọi close trên resource-backed stream. Stream phải được đóng rõ ràng.

### 2.1. Những API cần chú ý

| API | Tài nguyên có thể được giữ |
| --- | --- |
| Files.lines(path) | File handle trong lúc stream được tiêu thụ |
| Files.list(directory) | Directory stream |
| Files.walk(root) | Directory streams trong quá trình traversal |
| Files.find(root, ...) | Directory streams trong quá trình traversal |
| Files.newDirectoryStream(path) | Directory handle |
| ZipFile.stream() | Stream entries gắn với ZipFile; ZipFile vẫn phải được đóng |
| BufferedReader.lines() | Reader/file vẫn do BufferedReader sở hữu |
| Files.readAllLines(path) | Đọc eager và đóng file trong lời gọi; không trả resource-backed stream |

Với Files.readAllLines, file được đọc vào List rồi phương thức kết thúc; cách này không để caller giữ stream nhưng có thể dùng nhiều heap nếu file lớn. Với Files.lines, dữ liệu được đọc lazy nên cần đóng stream.

### 2.2. File.listFiles không phải Stream cần close

File.listFiles() trả về mảng File. Bản thân mảng không phải resource-backed Stream để caller đóng. Leak descriptor thường đến từ việc mở stream/reader/channel cho từng file mà không đóng, hoặc giữ DirectoryStream/Files.walk lâu hơn cần thiết.

listFiles() có thể tạo mảng lớn và tăng heap pressure khi thư mục có rất nhiều entry; đó là vấn đề memory riêng với FD leak. Không quy mọi lỗi xử lý thư mục cho file descriptor.

## 3. Tái hiện lỗi: quên đóng Files.lines

Đoạn code sau có lỗi:

~~~java
static long countLinesWrong(Path file) throws IOException {
    Stream<String> lines =
            Files.lines(file, StandardCharsets.UTF_8);
    return lines.filter(line -> !line.isBlank()).count();
}
~~~

Terminal operation count() hoàn tất nhưng stream không được đóng. File handle có thể còn mở. Nếu gọi hàm nhiều lần cho nhiều file, số descriptor có thể tăng theo số lần gọi.

Một lỗi tương tự thường xuất hiện trong vòng lặp:

~~~java
for (Path file : files) {
    long count = Files.lines(file).count();
    totals.add(count);
}
~~~

Không nên dựa vào garbage collector để đóng stream. GC chạy theo áp lực memory và thời điểm không xác định; nó không phải cơ chế quản lý lifecycle cho file handle.

### 3.1. Tại sao leak chỉ xuất hiện sau một thời gian?

Một batch nhỏ có thể không vượt giới hạn descriptor. Sau nhiều batch:
- Mỗi lần xử lý để lại một hoặc nhiều handle.
- FD count tăng dần.
- Ứng dụng chạm soft limit của process.
- Lệnh open/accept/socket có thể thất bại.
- Thread tiếp tục chạy nhưng không thể mở resource mới.
- Retry có thể làm tình hình xấu hơn.

Lỗi thường thấy trên Linux là IOException hoặc FileSystemException với thông báo “Too many open files” (EMFILE). ENFILE thường phản ánh giới hạn file table toàn hệ thống. Cần xác định lỗi ở process hay system-wide trước khi tăng limit.

## 4. Sửa bằng try-with-resources

Bản sửa đóng stream trên mọi đường đi:

~~~java
static long countLines(Path file) throws IOException {
    try (Stream<String> lines =
             Files.lines(file, StandardCharsets.UTF_8)) {
        return lines.filter(line -> !line.isBlank()).count();
    }
}
~~~

try-with-resources gọi close khi rời khỏi block, kể cả khi:
- Terminal operation hoàn tất bình thường.
- Predicate hoặc mapper ném exception.
- Method return sớm.
- Thread bị hủy theo luồng exception phù hợp.

Stream của Files.lines implement AutoCloseable, nên có thể dùng trực tiếp trong try-with-resources.

### 4.1. Không chỉ đóng khi thành công

Cách viết sai:

~~~java
Stream<String> lines = Files.lines(file);
long count = lines.count();
lines.close();
return count;
~~~

Nếu count() ném exception, close() không được gọi. Cũng không nên viết close thủ công ở nhiều nhánh vì dễ bỏ sót.

Cách đúng:

~~~java
try (Stream<String> lines = Files.lines(file)) {
    return lines.count();
}
~~~

### 4.2. Reader sở hữu stream

Nếu dùng BufferedReader.lines(), đóng BufferedReader sẽ đóng reader/file underlying:

~~~java
static long countNonBlank(Path file) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(
                 file, StandardCharsets.UTF_8)) {
        return reader.lines()
                .filter(line -> !line.isBlank())
                .count();
    }
}
~~~

Không cần tạo một try-with-resources lồng chỉ để đóng reader.lines() riêng. Reader là owner của resource; đóng reader sẽ giải phóng file handle. Tránh tạo nhiều lớp ownership không cần thiết.

### 4.3. Không trả resource-backed stream ra ngoài nếu ownership mơ hồ

Ví dụ API dễ gây leak:

~~~java
Stream<String> openLines(Path file) throws IOException {
    return Files.lines(file);
}
~~~

Caller phải biết rằng mình nhận ownership và phải đóng stream. Nếu caller quên, file handle bị giữ. Tốt hơn là tiêu thụ resource trong method và trả dữ liệu/result không còn giữ file:

~~~java
long countLines(Path file) throws IOException {
    try (Stream<String> lines = Files.lines(file)) {
        return lines.count();
    }
}
~~~

Nếu thật sự cần API trả stream, ghi rõ contract “caller must close”, tài liệu hóa ownership và cung cấp ví dụ try-with-resources.

## 5. Xử lý nhiều tệp mà chỉ mở từng file khi cần

Không mở tất cả file trước rồi mới xử lý. Hãy enumerate path và mở nội dung từng file trong scope ngắn.

Ví dụ xử lý tuần tự bằng Files.walk:

~~~java
static long countAllLines(Path root) throws IOException {
    long total = 0;

    try {
        try (Stream<Path> paths = Files.walk(root)) {
            Iterator<Path> iterator = paths
                    .filter(path -> Files.isRegularFile(
                            path, LinkOption.NOFOLLOW_LINKS))
                    .iterator();

            while (iterator.hasNext()) {
                Path file = iterator.next();

                try (BufferedReader reader =
                         Files.newBufferedReader(
                             file, StandardCharsets.UTF_8)) {
                    while (reader.readLine() != null) {
                        total++;
                    }
                }
            }
        }
    } catch (UncheckedIOException traversalError) {
        throw traversalError.getCause();
    }

    return total;
}
~~~

Có hai ownership scope:
1. Stream paths do Files.walk tạo, đóng ở cuối toàn bộ traversal.
2. BufferedReader cho từng file, đóng ngay sau khi file đó xử lý xong.

Tại một thời điểm, code chỉ mở reader của một file. Files.walk vẫn có thể giữ directory handles trong lúc traversal, nên phải đóng stream paths kể cả khi xử lý file gặp lỗi.

### 5.1. Vì sao không collect toàn bộ path nếu không cần?

Đoạn sau materialize mọi path:

~~~java
List<Path> allFiles;
try (Stream<Path> paths = Files.walk(root)) {
    allFiles = paths
            .filter(Files::isRegularFile)
            .toList();
}
~~~

Sau khi block kết thúc, directory stream đã đóng. Tuy nhiên, list có thể chiếm nhiều heap với cây thư mục rất lớn. Nếu chỉ cần xử lý tuần tự, dùng iterator trong try-with-resources để stream path và xử lý từng file.

Không nhầm việc collect path với FD leak: list giữ Path object trong heap, không giữ file handle của nội dung file.

### 5.2. Dùng Files.walkFileTree khi cần visitor

Files.walkFileTree phù hợp khi muốn xử lý theo từng file, kiểm soát lỗi truy cập và không cần giữ Stream<Path> ở caller:

~~~java
Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs)
            throws IOException {
        if (attrs.isRegularFile()) {
            processOneFile(file);
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(
            Path file, IOException error)
            throws IOException {
        logFailure(file, error);
        return FileVisitResult.CONTINUE;
    }
});
~~~

File visitor nhận từng entry. API quản lý việc mở/đóng directory traversal nội bộ. Nếu bỏ qua lỗi, ghi rõ file nào bị bỏ và số lượng lỗi; không biến lỗi permission thành thành công im lặng.

Với cây thư mục rất sâu hoặc rất lớn, đánh giá số directory handle được giữ theo độ sâu và dùng giới hạn depth/chính sách symlink phù hợp.

### 5.3. Symbolic link và vòng lặp thư mục

Files.walk mặc định không theo symbolic link khi duyệt cây. Nếu bật FOLLOW_LINKS, có thể gặp FileSystemLoopException hoặc đi ra ngoài root dự kiến.

Chỉ bật follow links khi yêu cầu nghiệp vụ rõ ràng. Nếu xử lý file trong vùng tenant hoặc thư mục không tin cậy, xác minh path policy và tránh theo symlink ra ngoài vùng được phép.

## 6. Đóng nhiều resource lồng nhau

Một tác vụ có thể mở input, output và channel cùng lúc. Đưa tất cả vào try-with-resources:

~~~java
static void copyFile(Path source, Path target)
        throws IOException {
    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        input.transferTo(output);
    }
}
~~~

Ví dụ dùng transferTo yêu cầu Java 9+. Với Java 8, dùng buffer và vòng lặp read/write.

Khi block kết thúc, resource được đóng theo thứ tự ngược với thứ tự khai báo: output đóng trước, input đóng sau. Nếu close ném exception trong khi body cũng ném exception, try-with-resources giữ exception chính và gắn close exception dưới dạng suppressed exception.

### 6.1. Không bỏ qua close exception

Close có thể flush output hoặc báo lỗi ghi cuối cùng. Nếu close thất bại, dữ liệu có thể chưa được ghi đầy đủ. Ghi nhận exception và không báo job thành công nếu output chưa được đóng thành công.

Không nuốt exception trong finally:

~~~java
finally {
    try {
        stream.close();
    } catch (IOException ignored) {
    }
}
~~~

Nếu cần cleanup thủ công vì resource không thể dùng trong try-with-resources, phải bảo toàn exception chính và log suppressed/close failure.

### 6.2. Archive và entry stream

ZipFile giữ file handle của archive; stream lấy từ entry cũng cần được đóng khi xử lý xong:

~~~java
static void readZip(Path archive) throws IOException {
    try (ZipFile zip = new ZipFile(archive.toFile())) {
        Enumeration<? extends ZipEntry> entries =
                zip.entries();

        while (entries.hasMoreElements()) {
            ZipEntry entry = entries.nextElement();
            if (entry.isDirectory()) {
                continue;
            }

            try (InputStream input =
                     zip.getInputStream(entry)) {
                consume(input);
            }
        }
    }
}
~~~

Đóng từng entry stream sau khi tiêu thụ và đóng ZipFile sau cùng. Không giữ ZipFile mở xuyên nhiều batch hoặc trả entry stream ra ngoài scope mà không transfer ownership rõ ràng.

### 6.3. FileChannel

~~~java
try (FileChannel channel =
         FileChannel.open(path, StandardOpenOption.READ)) {
    ByteBuffer buffer = ByteBuffer.allocate(8192);
    while (channel.read(buffer) >= 0) {
        buffer.flip();
        consume(buffer);
        buffer.clear();
    }
}
~~~

FileChannel là resource phải đóng. Nếu dùng asynchronous channel, completion handler có thể còn chạy sau khi method submit trả về; owner phải giữ channel cho đến khi operation kết thúc hoặc bị cancel hoàn toàn.

## 7. Không giữ resource trong collection hoặc field dài hạn

Một lỗi phổ biến là lưu stream/reader vào list để xử lý sau:

~~~java
List<Stream<String>> opened = new ArrayList<>();

for (Path file : files) {
    opened.add(Files.lines(file));
}
~~~

Số descriptor tăng theo số file. Nếu có 10.000 file, chương trình có thể cố giữ hàng nghìn handle cùng lúc.

Thay vào đó, lưu Path hoặc metadata, rồi mở resource khi worker bắt đầu xử lý:

~~~java
for (Path file : files) {
    processFile(file);
}
~~~

Nếu cần xử lý song song, queue chỉ nên giữ Path/metadata nhẹ. Mỗi worker mở file bên trong task và đóng trước khi task hoàn tất.

Không giữ BufferedReader, InputStream, DirectoryStream hoặc FileChannel trong field singleton trừ khi component thực sự sở hữu lifecycle dài hạn và có close/shutdown rõ ràng.

## 8. Giới hạn concurrency khi xử lý song song

Tách task thành nhiều worker có thể tăng throughput, nhưng số file mở đồng thời cũng tăng. Nếu mỗi task mở một input và một output, 100 worker có thể cần ít nhất 200 FD chỉ cho file, chưa tính log, socket, directory traversal và các thư viện khác.

Ước lượng ngân sách:

~~~text
open FD peak
    ≈ process baseline FD
      + concurrent file tasks × FD per task
      + traversal/temporary FD
      + safety headroom
~~~

Ví dụ:
- Process baseline: 80 FD.
- 12 file tasks đồng thời.
- Mỗi task mở 2 file handle.
- Traversal và temp file: 20 FD.
- Safety headroom: 40 FD.

Ước lượng peak: 80 + 12×2 + 20 + 40 = 164 FD.

Đây là phép dự trù, không phải giới hạn chính xác. Hãy đo peak thực tế và giữ headroom cho socket, log, metrics, runtime và các workload khác.

### 8.1. Không submit hàng triệu task cùng lúc

Executor có queue unbounded có thể giữ hàng triệu Path/task object trong heap. Dù mỗi task chưa mở file, queue vẫn tạo memory pressure và shutdown backlog.

Giới hạn:
- Worker count.
- Số task in-flight.
- Queue capacity hoặc producer window.
- Số file mở đồng thời.
- Bytes của payload đang xử lý.

Backpressure producer khi số task in-flight đạt giới hạn.

### 8.2. Ví dụ bounded in-flight với CompletionService

Ví dụ sau giới hạn tổng task chưa được thu nhận kết quả. Worker chỉ mở file bên trong processFile; queue chỉ giữ Path:

~~~java
static void processTreeParallel(Path root, int workers)
        throws IOException, InterruptedException {
    if (workers <= 0) {
        throw new IllegalArgumentException("workers must be positive");
    }

    int maxInFlight = workers * 2;
    ExecutorService executor =
            Executors.newFixedThreadPool(workers);
    CompletionService<Void> completed =
            new ExecutorCompletionService<>(executor);
    Set<Future<Void>> outstanding = new HashSet<>();
    boolean drained = false;

    try {
        try (Stream<Path> paths = Files.walk(root)) {
            Iterator<Path> iterator = paths
                    .filter(path -> Files.isRegularFile(
                            path, LinkOption.NOFOLLOW_LINKS))
                    .iterator();

            while (iterator.hasNext()) {
                Path file = iterator.next();

                Future<Void> future = completed.submit(() -> {
                    processOneFile(file);
                    return null;
                });
                outstanding.add(future);

                if (outstanding.size() >= maxInFlight) {
                    Future<Void> finished = completed.take();
                    outstanding.remove(finished);
                    getResult(finished);
                }
            }
        }

        while (!outstanding.isEmpty()) {
            Future<Void> finished = completed.take();
            outstanding.remove(finished);
            getResult(finished);
        }

        drained = true;
    } catch (UncheckedIOException traversalError) {
        throw traversalError.getCause();
    } finally {
        if (drained) {
            executor.shutdown();
        } else {
            for (Future<?> future : outstanding) {
                future.cancel(true);
            }
            executor.shutdownNow();
        }

        try {
            if (!executor.awaitTermination(30, TimeUnit.SECONDS)) {
                List<Runnable> neverStarted = executor.shutdownNow();
                logNotStartedTasks(neverStarted.size());
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    logWorkersStillRunning();
                }
            }
        } catch (InterruptedException interrupted) {
            executor.shutdownNow();
            Thread.currentThread().interrupt();
            throw interrupted;
        }
    }
}

static void getResult(Future<Void> future)
        throws IOException, InterruptedException {
    try {
        future.get();
    } catch (ExecutionException error) {
        Throwable cause = error.getCause();
        if (cause instanceof IOException) {
            throw (IOException) cause;
        }
        throw new IOException("File processing failed", cause);
    }
}
~~~

Đây là mẫu minh họa cho producer window. maxInFlight giới hạn số task được submit nhưng chưa được thu nhận completion; vì vậy queue nội bộ dù dùng implementation unbounded cũng chỉ nhận số task hữu hạn theo cửa sổ này. Nếu muốn bảo vệ thêm ở tầng executor, có thể dùng ThreadPoolExecutor với ArrayBlockingQueue và xử lý RejectedExecutionException theo policy rõ ràng.

Trong ví dụ này, task chỉ capture Path và chỉ mở reader khi bắt đầu chạy. Vì vậy các task trong queue được trả về bởi shutdownNow chưa sở hữu file handle cần đóng. Nếu task của ứng dụng capture stream, channel, permit hoặc byte reservation trước khi submit, owner phải có cleanup hook cho từng task chưa chạy. logNotStartedTasks và logWorkersStillRunning là helper logging do ứng dụng cung cấp; khi worker chưa dừng, không đóng resource dùng chung mà worker còn truy cập.

### 8.3. Mở file bên trong worker

~~~java
static void processOneFile(Path file) throws IOException {
    try (BufferedReader reader =
             Files.newBufferedReader(
                 file, StandardCharsets.UTF_8)) {
        for (String line; (line = reader.readLine()) != null; ) {
            if (Thread.currentThread().isInterrupted()) {
                throw new CancellationException(
                        "File task cancelled");
            }
            processLine(line);
        }
    }
}
~~~

Task chỉ mở reader sau khi worker bắt đầu chạy. Khi task chưa bắt đầu bị cancel, nó chỉ giữ Path nên không có file handle cần đóng. Khi task đang chạy bị cancel, reader được đóng khi code thoát khỏi try-with-resources.

Lưu ý: interrupt không bảo đảm mọi filesystem operation dừng tức thời. Không đóng reader từ thread khác trong khi worker vẫn đang đọc. Nếu worker không kết thúc, ghi nhận task còn chạy và không đóng shared resource mà worker vẫn cần.

### 8.4. Không dùng CallerRuns tùy tiện

CallerRunsPolicy có thể khiến producer thread tự chạy file task khi queue đầy. Điều này có thể là backpressure trong một batch CLI, nhưng có thể làm event loop hoặc request thread bị block nếu executor được chia sẻ với server.

Chọn rejection policy theo loại thread submit và bảo đảm task bị reject chưa mở resource. Nếu task đã nhận ownership của handle trước khi submit, caller phải cleanup khi rejection xảy ra.

## 9. Cleanup khi exception và cancellation

Mọi resource phải có một owner rõ:
- Method mở resource chịu trách nhiệm đóng.
- Nếu chuyển ownership sang component khác, việc transfer phải rõ ràng.
- Caller timeout không tự chứng minh worker đã dừng.
- Cancel task trước khi chạy thì cleanup phần resource task đã reserve.
- Cancel task đang chạy thì worker cleanup sau khi operation thực sự dừng.

### 9.1. Exception trong lúc đọc

~~~java
try (InputStream input = Files.newInputStream(path)) {
    parse(input); // Có thể ném IOException hoặc RuntimeException
}
~~~

Dù parse ném lỗi, input vẫn được đóng. Đừng bắt exception rồi return trước khi đóng resource; try-with-resources giúp giữ cấu trúc cleanup rõ ràng.

### 9.2. Task bị reject trước khi chạy

Nếu task chỉ giữ Path, không có FD nào được mở nên không cần close file. Nếu task đã mở file trước khi submit, phải đóng khi executor reject:

~~~java
InputStream input = Files.newInputStream(path);
try {
    executor.execute(() -> {
        try (input) {
            consume(input);
        } catch (IOException error) {
            recordFailure(error);
        }
    });
} catch (RejectedExecutionException rejected) {
    input.close();
    throw rejected;
}
~~~

Mẫu trên minh họa ownership transfer: trước khi submit, caller sở hữu input; khi submit thành công, task sở hữu input; khi reject, ownership vẫn ở caller và caller phải đóng. Trong code thực tế, cần xử lý close exception và bảo đảm không có race khiến cả caller lẫn worker cùng đóng một resource theo contract không idempotent.

Thiết kế tốt hơn thường là chỉ submit Path rồi mở resource bên trong worker, tránh transfer file handle qua queue.

### 9.3. Task đang chạy bị interrupt

Task phải phản ứng với cancellation:
- Kiểm tra interrupt trong vòng lặp xử lý.
- Dùng timeout cho operation có timeout.
- Hủy request/query/channel qua API chuyên dụng nếu có.
- Đóng resource trong finally/try-with-resources sau khi không còn sử dụng.
- Giữ interrupt status nếu bắt InterruptedException và không thể ném tiếp.

Không swallow InterruptedException rồi tiếp tục đọc vô hạn.

### 9.4. Cleanup phải đúng một lần

Nếu callback success và cancellation có thể chạy cạnh tranh, dùng state/lease có chuyển trạng thái atomic để chỉ một nhánh thực hiện cleanup. Đóng resource hai lần thường được nhiều stream hỗ trợ như no-op, nhưng không nên dựa vào điều đó cho mọi native handle hoặc custom resource.

## 10. Phân biệt FD leak với FD peak hợp lệ

Số descriptor tăng không phải lúc nào cũng là leak. Cần quan sát theo thời gian và theo loại descriptor.

| Dấu hiệu | Khả năng |
| --- | --- |
| FD tăng sau mỗi batch và không giảm khi idle | Leak hoặc cache/owner giữ handle lâu |
| FD tăng trong lúc chạy song song rồi giảm sau batch | Peak concurrency hợp lệ |
| Socket tăng nhưng file không tăng | Connection/socket lifecycle |
| Directory FD tăng theo độ sâu traversal | Directory stream giữ trong quá trình walk |
| FD count ổn định nhưng EMFILE vẫn xuất hiện | Burst vượt headroom hoặc process limit thấp |
| FD tăng cùng queue depth và task count | Task backlog đang giữ resource hoặc task mở file quá sớm |

Đếm tổng FD chỉ là bước đầu. Xem symlink target trong /proc để phân loại file, socket, pipe và anon_inode.

## 11. Xác minh trên Linux

### 11.1. Xem giới hạn thực tế của process

~~~bash
cat /proc/<pid>/limits
~~~

Tìm dòng Max open files để xem soft/hard limit áp dụng cho process. ulimit -n trong shell hiện tại không nhất thiết là limit của JVM đã chạy từ trước hoặc process ở namespace khác.

### 11.2. Đếm descriptor đang mở

~~~bash
ls /proc/<pid>/fd | wc -l
~~~

Xem descriptor đang trỏ tới đâu:

~~~bash
ls -l /proc/<pid>/fd
~~~

Nếu có lsof:

~~~bash
lsof -p <pid>
lsof -p <pid> | grep -E 'log|csv|json|deleted'
~~~

Các lệnh cần chạy trong đúng PID namespace/container hoặc dùng PID host đã được xác minh. Một số container không có lsof; /proc thường đủ để kiểm tra cơ bản.

### 11.3. Phân biệt process limit và system limit

- EMFILE thường có nghĩa process đã chạm giới hạn descriptor của chính nó.
- ENFILE thường liên quan file table toàn hệ thống.
- Kiểm tra /proc/<pid>/limits cho process.
- Kiểm tra hệ thống và node metrics khi nghi system-wide exhaustion.
- Không tăng ulimit ngay khi chưa tìm ownership leak.

Tăng limit có thể giảm lỗi tạm thời nhưng chỉ trì hoãn sự cố nếu ứng dụng tiếp tục để descriptor tăng không giới hạn.

### 11.4. Windows

Trên Windows, file handle là handle của process chứ không hiển thị qua /proc. Dùng Process Explorer hoặc công cụ giám sát process handle count để quan sát xu hướng. Nguyên tắc ownership và try-with-resources trong Java vẫn giống nhau.

## 12. Kiểm tra descriptor trong Java trên Linux

Có thể đếm descriptor của process hiện tại bằng /proc/self/fd:

~~~java
static long openFdCount() throws IOException {
    Path fdDirectory = Paths.get("/proc/self/fd");
    try (Stream<Path> descriptors = Files.list(fdDirectory)) {
        return descriptors.count();
    }
}
~~~

Đây là phép đo Linux-specific. Directory stream dùng để đếm cũng tạm mở một descriptor trong lúc count, nhưng nó được đóng bởi try-with-resources. Vì vậy hãy dùng cùng phương pháp cho mọi lần đo và so sánh xu hướng, không kỳ vọng con số tuyệt đối bằng số resource của ứng dụng.

### 12.1. Đo trước và sau nhiều batch

Quy trình:
1. Khởi động JVM và chờ runtime ổn định.
2. Đo baseline FD count khi ứng dụng idle.
3. Chạy một batch với số file cố định.
4. Chờ worker hoàn tất và cleanup.
5. Đo lại sau khi batch kết thúc.
6. Lặp lại nhiều batch.
7. So sánh count và phân loại descriptor nếu count tăng.

Không yêu cầu count trở về đúng baseline tuyệt đối vì logging, metrics, JIT hoặc runtime có thể mở resource nền. Quan trọng là sau warm-up, count phải ổn định quanh một mức, không tăng tuyến tính theo số file đã xử lý.

### 12.2. Test khi exception xảy ra

Tạo một file có encoding hoặc nội dung làm parser ném lỗi giữa chừng. Chạy batch nhiều lần và xác nhận:
- Reader của file lỗi vẫn đóng.
- Các file tiếp theo được xử lý theo policy.
- Batch không để FD tăng sau mỗi lần thất bại.
- Exception chính và close exception được ghi nhận.

### 12.3. Test khi cancel

Hủy một batch đang xử lý:
- Task chưa chạy không được mở file.
- Task đang chạy thoát qua try-with-resources.
- Queue còn lại được cancel theo policy.
- Worker kết thúc trước khi owner đóng shared resource.
- FD count ổn định sau khi cancellation hoàn tất.

Nếu worker bị kẹt trong operation không interruptible, ghi nhận nó còn sống và không tuyên bố cleanup đã xong.

## 13. Metrics và cảnh báo FD leak

Theo dõi theo process/container:
- Open file descriptor count.
- Soft/hard FD limit.
- FD utilization ratio.
- FD growth rate.
- File/socket/pipe breakdown nếu có.
- Open/close rate nếu instrumentation hỗ trợ.
- EMFILE/ENFILE error count.
- Số batch đang chạy.
- Số file task in-flight.
- Số stream/reader đang active ở application nếu có thể đo.

Tỷ lệ sử dụng:

~~~text
FD utilization = open FD count / process soft limit
~~~

Không chỉ alert khi chạm 100%. Có thể cảnh báo khi utilization cao kéo dài hoặc growth slope tiếp tục tăng sau khi workload kết thúc. Ngưỡng cụ thể phải dựa trên baseline và headroom của service.

### 13.1. Correlate với workload

Nếu FD tăng cùng concurrency và giảm sau batch, có thể là peak hợp lệ. Nếu FD tăng qua mỗi batch trong khi số task in-flight về 0, cần tìm owner không đóng resource hoặc cache giữ handle.

Theo dõi thêm:
- Executor queue depth/age.
- File task active.
- Connection pool active/pending.
- Socket count.
- Process RSS.
- Container memory.
- Batch duration và error rate.

Không gộp socket leak và file stream leak thành một giả thuyết duy nhất.

## 14. Các lỗi thường gặp khi sửa

| Cách làm sai | Vì sao không đủ | Cách sửa |
| --- | --- | --- |
| Chờ GC thu hồi stream | GC không có thời điểm deterministic | try-with-resources |
| Chỉ đóng khi thành công | Exception bỏ qua close | Đặt resource trong try-with-resources |
| Đóng Files.lines nhưng quên Files.walk | Directory stream vẫn mở | Đóng mọi resource-backed stream |
| Collect hàng triệu Path | Tăng heap, không cần thiết cho xử lý tuần tự | Duyệt lazy trong scope đã đóng |
| Mở file trước khi submit task | Queue giữ nhiều FD | Mở trong worker khi task bắt đầu |
| Tăng worker để xử lý nhanh | FD peak và dependency pressure tăng | Bounded concurrency theo FD budget |
| Dùng queue unbounded | Task backlog tăng heap | Giới hạn in-flight và queue |
| Cancel Future rồi đóng stream từ caller | Worker có thể vẫn đang đọc | Worker tự cleanup khi operation dừng |
| Tăng ulimit để che leak | Chỉ trì hoãn cạn descriptor | Sửa ownership và đo growth |
| Dùng File.listFiles rồi kết luận FD leak | Mảng File chủ yếu là heap data | Xác định API thật sự giữ handle |
| Nuốt close exception | Có thể mất lỗi flush/write | Ghi nhận suppressed/close failure |
| Theo dõi tổng FD mà không phân loại | Không biết file hay socket tăng | Xem /proc/<pid>/fd và OS tools |

## 15. Bài lab: thực hiện sửa lỗi theo từng bước

### Bước 1: Tạo fixture nhiều tệp

Tạo một thư mục test có:
- Vài nghìn file text nhỏ.
- Một số file lớn.
- Một thư mục con nhiều cấp.
- Một file không đọc được theo permission test nếu môi trường hỗ trợ.
- Một file khiến parser ném exception có kiểm soát.

Ghi số file, tổng bytes, độ sâu thư mục và encoding. Dùng cùng fixture cho bản lỗi và bản sửa.

### Bước 2: Tái hiện leak

Chạy phiên bản countLinesWrong nhiều lần trong môi trường test giới hạn FD. Ghi FD count sau từng batch. Dừng nếu FD tăng nhanh và gần giới hạn; không chạy thử nghiệm phá hoại trên production.

### Bước 3: Sửa ownership

- Dùng try-with-resources cho Files.lines hoặc BufferedReader.
- Đóng Files.walk/Files.list/Files.find.
- Đóng DirectoryStream, ZipFile và FileChannel.
- Mở resource ngay trước khi dùng.
- Đóng ngay sau khi hoàn tất từng file.
- Không lưu stream vào collection hoặc field dài hạn.

### Bước 4: Chạy tuần tự trước

Dùng Files.walk trong try-with-resources và mở từng reader trong vòng lặp. Xác nhận:
- Tổng dòng/file count đúng.
- FD count không tăng tuyến tính theo số file.
- Exception không làm bỏ qua cleanup.
- Batch sau vẫn chạy được.

### Bước 5: Thêm concurrency có giới hạn

Nếu cần parallel:
- Chọn worker count theo CPU và FD budget.
- Chỉ submit Path/metadata.
- Giới hạn in-flight task.
- Mở file bên trong worker.
- Đóng file trước khi task complete.
- Cancel task theo policy khi batch lỗi.
- Chờ worker dừng trước khi đóng shared resource.

Đo peak FD khi chạy concurrency cao nhất đã định. Không chỉ đo sau khi batch kết thúc.

### Bước 6: Test exception và cancellation

Inject lỗi trong lúc đọc, ghi hoặc parse. Hủy batch khi nhiều task đang chạy và nhiều task đang chờ. Xác nhận task đang chạy đóng resource, task chưa chạy không sở hữu file handle, và queue được giải phóng.

### Bước 7: So sánh trước/sau

| Chỉ số | Bản lỗi | Bản sửa kỳ vọng |
| --- | --- | --- |
| FD count sau mỗi batch | Tăng theo số file | Ổn định quanh baseline |
| Open reader đồng thời | Có thể tăng không kiểm soát | Không vượt worker limit |
| Batch sau nhiều lần chạy | Dễ gặp EMFILE | Tiếp tục chạy ổn định |
| Exception path | Có thể bỏ sót close | Resource được đóng |
| Cancel path | Handle có thể bị giữ | Worker cleanup khi dừng |
| Heap queue | Có thể tăng nếu submit mọi task | In-flight task được giới hạn |

## 16. Checklist nghiệm thu

- [ ] Mọi Files.lines stream đều được đóng.
- [ ] Mọi Files.list/walk/find stream đều được đóng.
- [ ] DirectoryStream được đóng.
- [ ] Reader/writer/input/output stream được đóng.
- [ ] FileChannel, ZipFile, JarFile và RandomAccessFile được đóng.
- [ ] Ownership được ghi rõ khi resource được transfer giữa component.
- [ ] Không mở file trước khi task được worker nhận nếu không cần thiết.
- [ ] Số file mở đồng thời có giới hạn.
- [ ] Số task in-flight và queue có giới hạn.
- [ ] Exception path vẫn cleanup.
- [ ] Cancellation không release resource khi worker còn dùng.
- [ ] Task bị reject trước khi chạy không để lại handle.
- [ ] FD count được đo trước/sau nhiều batch.
- [ ] FD growth không tăng tuyến tính sau khi workload kết thúc.
- [ ] EMFILE/ENFILE được phân biệt với socket/dependency error.
- [ ] Production alert có FD limit, utilization và growth trend.
- [ ] Test fixture bao gồm nhiều file, nested directory, lỗi đọc và cancellation.

Rò rỉ stream và descriptor thường xuất phát từ ownership không rõ hoặc resource-backed stream không được đóng. Sửa triệt để bằng cách đặt resource trong try-with-resources, giữ scope mở ngắn, mở file bên trong worker, giới hạn số task/file đồng thời và xác minh FD count qua nhiều batch. Khi exception, rejection hoặc cancellation xảy ra, owner cuối cùng vẫn phải chịu trách nhiệm cleanup. Không dựa vào GC hoặc tăng ulimit để che lỗi; hãy chứng minh sau khi workload kết thúc, descriptor count ổn định và batch tiếp theo vẫn xử lý được toàn bộ dữ liệu.
