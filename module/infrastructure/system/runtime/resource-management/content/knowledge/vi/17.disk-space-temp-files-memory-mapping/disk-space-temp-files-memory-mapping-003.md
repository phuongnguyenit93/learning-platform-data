# Dọn tệp khi thất bại, hủy tác vụ và khởi động lại ứng dụng

Ứng dụng thường tạo tệp tạm để tải lên, giải nén, chuyển đổi dữ liệu, tạo báo cáo, ghi nội dung trước khi publish hoặc xử lý file lớn mà không giữ toàn bộ dữ liệu trong heap. Các tệp này tiêu thụ dung lượng đĩa, inode, file descriptor và đôi khi cả page cache hoặc vùng nhớ ánh xạ. Nếu cleanup chỉ chạy trên đường thành công, một exception, timeout, client disconnect, cancellation hoặc process crash có thể để lại hàng nghìn tệp rác.

Xóa tệp tạm cũng có rủi ro nếu thực hiện quá sớm. Một callback hoặc worker có thể vẫn đang ghi/đọc file sau khi owner đã gọi cancel. Trên một số hệ điều hành, file đang mở hoặc memory-mapped có thể chưa xóa được; trên hệ điều hành khác, tên file có thể biến mất nhưng dung lượng chưa được thu hồi cho đến khi handle cuối cùng đóng.

Vì vậy, cleanup cần gắn với ownership và lifecycle của công việc. Tác vụ tạo file phải biết ai chịu trách nhiệm xóa; handle phải được đóng trước khi xóa; cancellation chỉ là yêu cầu cho tới khi worker thực sự dừng; và startup cleanup cần phân biệt artifact cũ với công việc vẫn đang hoạt động.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; kiểm soát vòng đời cấp phát/thu hồi, đặt timeout, giới hạn tải, theo dõi JVM/container và xử lý nghẽn hoặc rò rỉ. Trọng tâm là dọn tệp tạm an toàn khi lỗi, hủy tác vụ và khởi động lại ứng dụng.

## 1. Vì sao tệp tạm bị sót?

Các tình huống thường để lại file:

- Code tạo file rồi ném exception trước khi đến lệnh delete.
- Task bị cancel nhưng worker vẫn tiếp tục ghi vì bỏ qua interrupt.
- Process bị kill, container bị thay thế hoặc máy bị mất điện trước khi `finally` chạy.
- Shutdown hook không chạy hoặc không đủ thời gian hoàn tất.
- Callback chạy muộn sau khi owner đã xóa file hoặc đóng stream.
- Retry tạo file mới nhưng không xóa artifact của lần thử trước.
- Upload/download bị ngắt giữa chừng và file partial không có trạng thái phân biệt.
- Tệp memory-mapped vẫn còn mapping/handle nên hệ điều hành chưa thu hồi dung lượng.
- Nhiều replica cùng dùng một thư mục tạm và một instance xóa nhầm file của instance khác.

`finally` và try-with-resources giải quyết exception trong vòng đời process đang chạy. Chúng không thể bảo đảm cleanup khi JVM bị kill cưỡng bức, host crash hoặc storage mất kết nối. Cần thêm cơ chế phục hồi sau restart.

## 2. Xác định ownership của file

Trước khi tạo file, xác định owner và thời điểm ownership kết thúc.

| Loại file | Owner | Khi nào được xóa |
|---|---|---|
| File tạm của một method đồng bộ | Method tạo file | Sau khi xử lý xong hoặc lỗi |
| File tạm của một task nền | Task hoặc job manager | Sau khi task thật sự kết thúc và không còn borrower |
| File upload partial | Upload session | Khi upload hoàn tất, bị hủy hoặc hết TTL |
| File staging trước publish | Publisher/job | Sau khi publish thành công hoặc thất bại |
| Cache file có thể tạo lại | Cache manager | Theo eviction/TTL và không còn reader |
| File dùng chung giữa nhiều request | Component sở hữu | Khi không còn lease/reader và component đóng |
| File memory-mapped | Mapping owner | Sau khi mapping được giải phóng theo API hỗ trợ và không còn reader |

Nguyên tắc: component tạo file hoặc nhận ownership phải có đường cleanup rõ ràng. Một callback chỉ mượn file không được tự xóa file dùng chung; owner cũng không được xóa file khi borrower vẫn đang đọc hoặc ghi.

Nên tạo thư mục riêng cho từng job hoặc từng upload session. Tên thư mục dùng UUID/random identifier thay vì tên do người dùng cung cấp. Điều này giúp giới hạn phạm vi cleanup và tránh va chạm giữa các tác vụ.

## 3. Tạo file tạm trong thư mục do ứng dụng quản lý

Java cung cấp `Files.createTempFile` và `Files.createTempDirectory`. Nên chỉ định thư mục gốc thuộc quyền quản lý của ứng dụng thay vì để mọi thành phần tự chọn path.

~~~java
Path tempRoot = Path.of("/var/lib/my-service/tmp");
Files.createDirectories(tempRoot);

Path tempFile = Files.createTempFile(
        tempRoot,
        "report-",
        ".part"
);
~~~

Trong production, đường dẫn phải lấy từ cấu hình triển khai phù hợp với OS/container; ví dụ trên chỉ minh họa. Đảm bảo thư mục có quyền truy cập tối thiểu, quota phù hợp và không dùng chung với dữ liệu người dùng hoặc thư mục hệ thống quan trọng.

### 3.1. Không ghép trực tiếp tên file do người dùng gửi

Không dùng tên upload hoặc request parameter để tạo đường dẫn xóa. Tên có thể chứa `../`, separator, ký tự đặc biệt hoặc trỏ tới symbolic link.

Thay vào đó:

- Tạo tên file ngẫu nhiên bằng API của NIO.
- Lưu tên gốc của người dùng như metadata riêng nếu nghiệp vụ cần.
- Chuẩn hóa path và xác nhận nó nằm trong temp root trước khi thao tác.
- Chỉ xóa file thuộc namespace do ứng dụng sở hữu.
- Tránh đi theo symbolic link khi quét và dọn thư mục.

Ví dụ kiểm tra path nằm trong root:

~~~java
Path root = tempRoot.toAbsolutePath().normalize();
Path candidate = root.resolve(fileName).normalize();

if (!candidate.startsWith(root)) {
    throw new SecurityException("Path nằm ngoài temp root");
}
~~~

Kiểm tra prefix này là một lớp phòng vệ, không thay thế việc kiểm soát quyền ghi thư mục và symbolic link. Không cho người dùng khác ghi vào temp root; nếu có thể, tạo thư mục riêng với permission chỉ dành cho service account.

## 4. Cleanup khi method thành công hoặc thất bại

Với file chỉ dùng trong phạm vi một method, tạo file và xóa trong `finally`. Dùng try-with-resources để đóng stream trước khi delete.

~~~java
Path temp = Files.createTempFile(tempRoot, "convert-", ".tmp");
try {
    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(temp)) {
        convert(input, output);
    }

    consumeConvertedFile(temp);
} finally {
    Files.deleteIfExists(temp);
}
~~~

`deleteIfExists` giúp cleanup idempotent khi file đã bị xóa trước đó. Nếu conversion hoặc consume ném exception, khối `finally` vẫn được gọi trong điều kiện JVM tiếp tục unwind stack.

Nếu `deleteIfExists` cũng ném exception, lỗi cleanup có thể che lỗi ban đầu khi dùng `finally` thủ công. Với nhiều resource, try-with-resources tự giữ exception chính và gắn lỗi close vào suppressed exceptions. Với cleanup file có thể thất bại, nên ghi log đầy đủ path/job ID, giữ lại trạng thái để retry và phát metric; không nuốt exception.

### 4.1. Một helper cleanup có log

~~~java
static void deleteTempFile(Path path) {
    try {
        Files.deleteIfExists(path);
    } catch (IOException cleanupFailure) {
        logger.warn("Không thể xóa tệp tạm {}", path, cleanupFailure);
        cleanupFailureCounter.increment();
    }
}
~~~

Helper chỉ minh họa. Trong production, logger và counter phải được inject; không log dữ liệu nhạy cảm trong path hoặc tên file. Nếu xóa thất bại, cần một cơ chế retry hoặc startup scavenger, không chỉ ghi log rồi quên.

## 5. Đóng handle trước khi xóa

Một file có thể vẫn được mở bởi `InputStream`, `OutputStream`, `FileChannel`, `RandomAccessFile` hoặc thư viện bên thứ ba. Đóng handle trước khi gọi delete giúp hành vi nhất quán hơn giữa các hệ điều hành.

~~~java
try (FileChannel channel = FileChannel.open(
        tempFile,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    writeContent(channel);
    channel.force(true);
}

Files.deleteIfExists(tempFile);
~~~

`force(true)` yêu cầu nội dung và metadata liên quan được ghi xuống storage theo hợp đồng của provider; nó không biến mọi filesystem hoặc thiết bị lưu trữ thành hệ thống chống mất điện tuyệt đối. Chỉ gọi khi yêu cầu durability cần thiết vì thao tác force có thể tăng latency.

Trên Unix-like systems, có thể unlink một file đang mở; process vẫn có thể đọc/ghi qua handle cho tới khi handle cuối cùng đóng, và dung lượng chỉ được thu hồi sau đó. Trên Windows, việc xóa file đang mở thường bị chặn tùy sharing mode và API. Không dựa vào khác biệt này; đóng handle trước khi delete để portable hơn.

## 6. Dọn file khi tác vụ bất đồng bộ bị hủy

Cancellation không đồng nghĩa worker đã dừng. `Future.cancel(true)` yêu cầu interrupt task đang chạy nếu implementation hỗ trợ, nhưng task có thể bỏ qua interrupt hoặc đang ở trong API không phản ứng ngay. `CompletableFuture.cancel(true)` cũng không phải cơ chế đáng tin cậy để interrupt thread thực thi underlying computation.

Không xóa file ngay khi nhận tín hiệu cancel nếu worker vẫn có thể ghi vào file. Trình tự an toàn:

1. Đánh dấu job là `CANCEL_REQUESTED`.
2. Ngừng nhận thêm dữ liệu hoặc task con.
3. Gửi cancellation/interrupt tới worker và API I/O nếu có hỗ trợ.
4. Chờ worker kết thúc trong một deadline.
5. Worker đóng stream/channel và xóa file trong `finally`.
6. Owner xác nhận termination rồi mới xóa artifact còn lại nếu cần.
7. Nếu quá deadline, ghi nhận job chưa cleanup; dùng cơ chế phục hồi sau đó.

### 6.1. Worker tự cleanup file mà nó sở hữu

Mẫu dưới đây tạo file bên trong task nên nếu task bị hủy trước khi bắt đầu, chưa có file nào được tạo:

~~~java
Callable<Result> work = () -> {
    Path temp = Files.createTempFile(tempRoot, "job-", ".part");
    try {
        try (OutputStream output = Files.newOutputStream(temp)) {
            produceData(output);
        }
        return process(temp);
    } finally {
        Files.deleteIfExists(temp);
    }
};

Future<Result> future = executor.submit(work);
~~~

Trong mẫu này, task sở hữu file từ lúc tạo đến khi kết thúc. Nếu `process` cần giữ file sau khi return, phải chuyển ownership tường minh sang một component khác thay vì xóa trong `finally`.

Nếu `process` trả về kết quả lazy hoặc stream đọc trực tiếp từ file, file phải còn tồn tại cho tới khi consumer hoàn tất. Trả về `Path` hoặc stream mà file đã bị xóa trong `finally` là lỗi lifetime.

### 6.2. Chờ termination thay vì chỉ chờ trạng thái Future

Nếu owner phải tự dọn file sau khi task dừng, cần một completion signal phản ánh worker thực sự đã thoát. Trạng thái cancelled của Future có thể được công bố trước khi code đang chạy kết thúc.

Một mẫu đơn giản là worker đếm latch trong `finally`:

~~~java
CountDownLatch workerTerminated = new CountDownLatch(1);

Future<?> future = executor.submit(() -> {
    try {
        writeTempArtifact();
    } finally {
        workerTerminated.countDown();
    }
});

// Khi cần hủy:
future.cancel(true);
boolean stopped = workerTerminated.await(5, TimeUnit.SECONDS);
if (!stopped) {
    reportCleanupPending();
}
~~~

Đoạn code trên chỉ phù hợp khi task chắc chắn đã bắt đầu trước khi owner chờ latch. Nếu task bị cancel trước khi worker bắt đầu, khối `finally` không chạy và latch sẽ không được đếm. Production cần quản lý cả trạng thái `NOT_STARTED`, `RUNNING`, `TERMINATED` và chuyển ownership file rõ ràng khi submit/rejection/cancel-before-start. Không dùng latch đơn lẻ như một abstraction đầy đủ cho mọi race.

Một cách dễ quản lý hơn là để worker tạo và tự xóa file; owner chỉ theo dõi completion và dọn các artifact còn sót sau khi worker termination đã được xác nhận.

## 7. Dùng staging file và publish nguyên tử

Khi tạo báo cáo hoặc file cần được consumer khác đọc, không ghi trực tiếp vào tên file cuối cùng. Consumer có thể mở file khi nội dung còn dang dở.

Quy trình:

1. Tạo staging file trong cùng thư mục/filesystem với file đích.
2. Ghi toàn bộ nội dung.
3. Đóng stream/channel; nếu cần durability, force dữ liệu.
4. Xác minh checksum/format/kích thước.
5. Move staging file sang tên đích bằng `ATOMIC_MOVE` nếu filesystem hỗ trợ.
6. Nếu bước trước thất bại, xóa staging file.

~~~java
Path staging = Files.createTempFile(targetDir, "export-", ".part");
Path target = targetDir.resolve("export-" + jobId + ".dat");

try {
    try (OutputStream output = Files.newOutputStream(staging)) {
        writeExport(output);
    }

    verifyExport(staging);
    Files.move(staging, target, StandardCopyOption.ATOMIC_MOVE);
} catch (IOException | RuntimeException failure) {
    try {
        Files.deleteIfExists(staging);
    } catch (IOException cleanupFailure) {
        failure.addSuppressed(cleanupFailure);
    }
    throw failure;
}
~~~

`ATOMIC_MOVE` chỉ được bảo đảm khi filesystem/provider hỗ trợ; move giữa hai filesystem thường không atomic. Tạo staging file ngay trong thư mục đích để tăng khả năng cùng filesystem. Nếu `AtomicMoveNotSupportedException` xảy ra, quyết định rõ: fail để giữ tính atomic, hoặc dùng protocol publish khác mà consumer biết cách bỏ qua file chưa hoàn tất. Không âm thầm copy từng byte vào tên cuối cùng rồi coi đó là atomic.

Nếu file đích có thể đã tồn tại, định nghĩa chính sách overwrite/versioning riêng. Với `ATOMIC_MOVE`, hành vi khi target tồn tại có thể phụ thuộc provider; không giả định mọi filesystem đều thay thế target giống nhau.

## 8. File tạm sau process crash hoặc container restart

`finally` không chạy khi process bị kill cưỡng bức, host mất điện hoặc container bị terminate trước khi cleanup hoàn tất. Vì vậy, thư mục tạm cần một chiến lược scavenging khi khởi động hoặc chạy định kỳ.

Một chiến lược cơ bản:

- Mỗi job có thư mục riêng với ID ngẫu nhiên.
- Metadata ghi loại artifact, thời điểm tạo/cập nhật và trạng thái job.
- Job đang chạy giữ một lease/lock hoặc cập nhật heartbeat.
- Cleaner chỉ xóa artifact quá TTL và không còn active lease.
- Cleanup giới hạn trong temp root do service sở hữu.
- File đang được xử lý hoặc publish không bị xóa giữa chừng.

### 8.1. Không chỉ dựa vào PID

Lưu PID của process tạo file không đủ để xác định file còn active. PID có thể được tái sử dụng sau restart; container namespace có PID khác host; một file có thể được chia sẻ giữa nhiều process.

Có thể kết hợp:

- Job UUID duy nhất.
- Instance ID/boot ID.
- Creation time và heartbeat.
- File lock hoặc lease do coordinator quản lý.
- Trạng thái job được lưu trong database/queue nếu job cần durability.

Với một instance đơn lẻ, TTL đủ dài có thể phù hợp cho file tạm không quan trọng. Với nhiều replica hoặc shared volume, cần cơ chế lease/lock phối hợp giữa các process; không xóa chỉ vì thư mục cũ hơn một khoảng thời gian ngắn.

### 8.2. File lock và giới hạn của nó

Java NIO cung cấp `FileChannel.tryLock()` để phối hợp các process trên filesystem hỗ trợ file lock. File lock thường là advisory: mọi process tham gia phải tôn trọng giao thức. Hành vi trên network filesystem và container volume phụ thuộc provider/mount.

Nếu dùng lock marker:

- Tạo file lock với tên ổn định cho job ID.
- Process đang chạy giữ lock trong suốt lifetime job.
- Cleaner chỉ xem xét xóa job khi lấy được exclusive lock.
- Xác minh filesystem triển khai có semantics lock phù hợp.
- Không xóa/recreate lock file tùy tiện trong khi process khác có thể đang mở inode cũ.

Với shared storage đa vùng hoặc nhiều host, một database lease hoặc distributed coordination service thường phù hợp hơn file lock cục bộ.

### 8.3. Graceful shutdown và shutdown hook

Shutdown hook có thể hỗ trợ cleanup khi JVM kết thúc bình thường, nhưng chỉ là cơ chế best-effort. Hook không được bảo đảm chạy khi process bị kill cưỡng bức, host crash hoặc runtime bị dừng theo cách bỏ qua shutdown sequence. Các hook cũng có thể chạy đồng thời và thứ tự giữa nhiều hook không được bảo đảm.

Một trình tự shutdown nên được điều phối ở cấp application:

1. Ngừng nhận request/job mới.
2. Chuyển job manager sang trạng thái closing để không tạo artifact mới.
3. Gửi cancellation tới task đang chạy và ngừng producer.
4. Chờ worker kết thúc trong một deadline chung.
5. Để từng worker đóng handle và cleanup file do nó sở hữu.
6. Đóng executor, client và resource dùng chung sau khi borrower đã kết thúc.
7. Ghi nhận artifact còn pending để startup scavenger xử lý ở lần chạy sau.

Không để shutdown hook tự xóa temp root khi worker có thể vẫn đang ghi. Hook không nên chờ vô hạn; khi deadline hết, log job/file còn active và để cơ chế phục hồi xử lý sau restart. Nếu ứng dụng dùng một hook, hook nên gọi một lifecycle coordinator duy nhất thay vì nhiều hook độc lập cùng dọn một thư mục.

### 8.4. Thư mục riêng theo instance trên shared volume

Nếu nhiều replica dùng chung volume, nên chia namespace theo application/instance/job, ví dụ `tmp/<service>/<instance-id>/<job-id>`. Mỗi instance có thể dọn namespace của chính nó sau khi xác nhận process cũ không còn active. Cleaner toàn cụm cần coordinator/lease để xác định ownership; không để mọi replica cùng quét và xóa toàn bộ root.

Instance ID cần phân biệt giữa các lần khởi động, không chỉ dùng hostname hoặc PID. Khi instance restart, namespace cũ có thể được đánh dấu stale sau khi xác minh lease/heartbeat đã hết hạn.

## 9. Startup scavenger: dọn artifact cũ có giới hạn

Cleaner khi khởi động nên chỉ quét thư mục do ứng dụng sở hữu và chỉ xóa các artifact nhận diện được. Không chạy recursive delete trên thư mục cấu hình tùy ý.

Các nguyên tắc:

1. Xác thực temp root là thư mục chuyên dụng.
2. Chỉ xét tên/thư mục theo format của ứng dụng.
3. Bỏ qua symbolic link hoặc xử lý link như một entry riêng; không đi theo link ra ngoài root.
4. Kiểm tra tuổi artifact và active lease/lock.
5. Xóa nội dung theo thứ tự file trước, thư mục sau.
6. Giới hạn số file hoặc thời gian chạy mỗi lượt để startup không bị treo.
7. Ghi metric số file/dung lượng xóa, bỏ qua và lỗi.
8. Retry cleanup lỗi theo lịch, không lặp tight loop.

Trên shared volume, chỉ quét namespace mà instance sở hữu hoặc dùng coordinator để claim một job stale. Không chạy một startup scavenger toàn root đồng thời trên mọi replica.

Ví dụ xóa một job directory đã được xác nhận stale:

~~~java
static void deleteTree(Path jobDir) throws IOException {
    Files.walkFileTree(jobDir, new SimpleFileVisitor<>() {
        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path dir, IOException failure) throws IOException {
            if (failure != null) {
                throw failure;
            }
            Files.deleteIfExists(dir);
            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

`walkFileTree` mặc định không theo symbolic link nếu không bật `FOLLOW_LINKS`; đây là lựa chọn an toàn hơn cho cleanup. Trước khi gọi, vẫn phải xác nhận `jobDir` nằm dưới temp root, là job directory do ứng dụng tạo và đã được đánh dấu stale bằng giao thức phù hợp. Không gọi hàm này trên root hoặc path do user cung cấp.

### 9.1. Chọn TTL và quota

TTL phải lớn hơn thời gian xử lý hợp lệ tối đa cộng khoảng headroom cho restart/recovery. Nếu job có thể chạy nhiều giờ, TTL ngắn sẽ xóa nhầm artifact đang dùng. Nếu TTL quá dài, file rác chiếm dung lượng lâu.

Theo dõi thêm:

- Tổng số artifact.
- Tổng byte theo job/type.
- Tuổi file cũ nhất.
- Dung lượng còn trống và quota filesystem/container.
- Số cleanup thành công/thất bại.
- Số job active và số lease/lock.

Đặt quota hoặc giới hạn dung lượng cho mỗi job/tenant để một upload hoặc export lỗi không chiếm hết volume tạm.

## 10. `deleteOnExit()` không phải chiến lược cleanup chính

`File.deleteOnExit()` đăng ký file để JVM thử xóa khi JVM kết thúc bình thường. Nó có nhiều giới hạn:

- Không chạy khi process bị kill cưỡng bức hoặc host crash.
- Không giúp cleanup ngay khi task kết thúc.
- Không phù hợp với file tạo liên tục trong process chạy lâu vì danh sách đăng ký có thể tăng.
- Không xử lý tốt file còn mở hoặc memory-mapped.
- Không thay thế startup scavenger.

Chỉ dùng cho số lượng rất nhỏ file có lifecycle đơn giản trong ứng dụng ngắn hạn. Với server lâu dài, ưu tiên cleanup tường minh và cơ chế dọn stale artifact.

## 11. Memory-mapped file và thời điểm xóa

`FileChannel.map()` tạo mapping giữa file và không gian địa chỉ của process. Dữ liệu được truy cập qua `MappedByteBuffer`; các page có thể được nạp vào RAM theo nhu cầu. Memory-mapped file không nằm hoàn toàn trong Java heap như một `byte[]`, nhưng vẫn tiêu thụ virtual address space, page cache và tài nguyên hệ điều hành.

Đóng `FileChannel` không đồng nghĩa mapping đã được unmap. `MappedByteBuffer` không có API `close()` công khai phổ quát trên các JDK cũ; mapping có thể còn tồn tại cho tới khi JVM thu hồi đối tượng theo cơ chế của runtime.

Hệ quả:

- Trên Windows, file mapping còn sống có thể ngăn xóa hoặc thay thế file.
- Trên Unix-like systems, tên file có thể được unlink nhưng dung lượng chưa được thu hồi cho tới khi mapping/handle cuối cùng được giải phóng.
- GC không phải deadline deterministic cho việc unmap.
- Dùng internal API/Unsafe để ép unmap có thể phụ thuộc implementation và không phải hợp đồng portable.

Khi cần xóa file mapped:

1. Ngừng cấp mapping mới.
2. Chờ mọi reader/writer kết thúc.
3. Giải phóng mapping theo API có hỗ trợ explicit lifetime trên JDK mục tiêu, nếu có.
4. Đóng channel và handle liên quan.
5. Xóa file; nếu hệ điều hành vẫn từ chối, ghi nhận pending cleanup và retry sau.

Nếu dùng memory-mapped file trong workload cần cleanup deterministic, chọn API và JDK có cơ chế quản lý lifetime rõ ràng ngay từ thiết kế. Không giả định `channel.close()` đã unmap mọi mapping.

## 12. Disk full và lỗi cleanup

Tệp tạm có thể làm đầy volume dù heap và CPU vẫn bình thường. Khi disk full:

- `write()` có thể ném `IOException`.
- Tạo file mới có thể thất bại.
- Atomic move có thể thất bại do filesystem hoặc metadata capacity.
- Log, checkpoint hoặc database local cũng có thể không ghi được.
- Cleanup có thể tiếp tục thất bại nếu filesystem read-only hoặc storage unavailable.

Không chỉ kiểm tra dung lượng tổng của host. Container có thể có ephemeral storage quota hoặc volume quota riêng. `FileStore.getUsableSpace()` hữu ích để quan sát nhưng không phải lúc nào cũng phản ánh chính xác quota mà workload bị áp dụng.

Ví dụ đọc dung lượng:

~~~java
FileStore store = Files.getFileStore(tempRoot);
long usable = store.getUsableSpace();
long total = store.getTotalSpace();
long unallocated = store.getUnallocatedSpace();
~~~

Đặt ngưỡng cảnh báo theo cả byte còn trống, tỷ lệ sử dụng, inode nếu nền tảng hỗ trợ và tốc độ tăng dung lượng. Dành headroom cho log, file staging và cleanup retry. Nếu gần cạn, từ chối upload/export mới hoặc giảm concurrency trước khi volume đầy hoàn toàn.

## 13. Retry cleanup và quarantine

Không phải file nào cũng xóa được ngay. Một file có thể đang mở, mapping chưa được giải phóng, filesystem tạm thời lỗi hoặc permission thay đổi.

Một cơ chế thực tế:

- Khi cleanup thất bại, chuyển job sang `CLEANUP_PENDING`.
- Lưu path tương đối, job ID, loại lỗi và thời điểm thử cuối.
- Retry với exponential backoff và jitter.
- Giới hạn số lần hoặc thời gian retry.
- Sau nhiều lần thất bại, chuyển metadata sang trạng thái quarantine để operator điều tra.
- Không ghi path tuyệt đối do người dùng kiểm soát vào lệnh xóa.

Quarantine nên nằm trong temp root riêng và có quota; nếu không, quarantine cũng có thể trở thành nơi tích tụ file vô hạn.

## 14. Observability cho vòng đời tệp tạm

Các metric nên có:

| Nhóm | Metric |
|---|---|
| Allocation | Files created, bytes created, create failures |
| Lifecycle | Active temp jobs, files open, age of oldest active artifact |
| Cleanup | Delete success/failure, bytes deleted, retry count |
| Disk | Used/usable bytes, filesystem quota, inode usage nếu có |
| Async | Cancel requested, worker terminated, cleanup pending |
| Mapping | Active mappings/bytes nếu ứng dụng instrument được |
| Restart recovery | Stale files discovered, reclaimed bytes, cleanup duration |

Log nên gắn job ID, instance ID, artifact type và lý do cleanup. Không log nội dung file hoặc dữ liệu nhạy cảm. Dùng tên metric có cardinality thấp; không đưa path đầy đủ hoặc UUID từng file thành label metric.

## 15. Quy trình xử lý tệp tạm bị sót

1. Xác định temp root, filesystem/volume và owner của thư mục.
2. Đo số file, tổng byte, tuổi file và tốc độ tăng.
3. Phân loại file theo prefix/type/job ID.
4. Kiểm tra job còn active, lease/lock, process owner và heartbeat.
5. Kiểm tra handle đang mở, socket/file channel và mapping.
6. Kiểm tra task cancellation có thực sự kết thúc worker hay chỉ đánh dấu future cancelled.
7. Đóng handle và giải phóng lease trước khi delete.
8. Dùng cleanup idempotent; ghi nhận lỗi thay vì bỏ qua.
9. Với artifact stale sau restart, xác minh không active rồi mới dọn theo TTL/quota.
10. Thêm retry/quarantine cho lỗi cleanup tạm thời.
11. Thêm dashboard và alert dung lượng/tuổi file.
12. Test lại exception, cancel, timeout, executor rejection, process restart và disk pressure.

Không xóa toàn bộ temp root khi chưa xác định quyền sở hữu. Có thể có file của job khác, replica khác hoặc tiến trình khác đang sử dụng.

## 16. Những sai lầm thường gặp

1. **Chỉ cleanup trên đường thành công:** exception để lại file.
2. **Dùng `deleteOnExit()` cho server lâu dài:** không cleanup khi crash và danh sách đăng ký có thể tăng.
3. **Xóa file ngay khi gọi cancel:** worker vẫn có thể đang ghi.
4. **Tin Future cancelled nghĩa worker đã dừng:** cancellation không phải termination.
5. **Xóa trước khi đóng stream/channel:** hành vi khác nhau giữa OS và provider.
6. **Trả Path/stream lazy sau khi đã xóa file:** consumer dùng artifact không còn tồn tại.
7. **Ghi trực tiếp vào tên file cuối:** consumer có thể đọc dữ liệu partial.
8. **Giả định atomic move luôn được hỗ trợ:** filesystem/provider có thể từ chối.
9. **Dựa vào PID để nhận diện file stale:** PID có thể được tái sử dụng.
10. **Startup cleanup không có active lease:** có thể xóa file của instance đang chạy.
11. **Recursive delete path tùy ý:** nguy cơ xóa dữ liệu ngoài temp root.
12. **Không xét memory mapping:** file vẫn chiếm dung lượng sau khi channel đóng.
13. **Không tính quota container:** host còn trống nhưng volume của container đã đầy.
14. **Nuốt lỗi delete:** file rác tích tụ mà không có cảnh báo.
15. **Retry không giới hạn:** tạo thêm tải I/O và log trong lúc storage đang lỗi.

## 17. Checklist thiết kế cleanup

- Temp root chuyên dụng, quyền truy cập tối thiểu và quota rõ ràng.
- Mỗi job/upload có ID và thư mục riêng.
- Owner và thời điểm chuyển giao ownership của file được xác định.
- File chỉ được xóa sau khi writer/reader/borrower kết thúc.
- Stream/channel/handle được đóng trước khi delete.
- Cleanup chạy trong `finally` hoặc try-with-resources cho lỗi thông thường.
- Cancellation được phân biệt với worker termination.
- Task bị cancel trước khi bắt đầu không tạo artifact hoặc có đường cleanup riêng.
- Staging file được publish bằng atomic move khi filesystem hỗ trợ.
- Startup scavenger dùng TTL cộng active lease/lock, không chỉ dựa vào PID.
- Cleaner không đi theo symlink và chỉ xóa trong namespace ứng dụng sở hữu.
- Memory mapping có lifetime được quản lý và không giả định channel close đã unmap.
- Disk byte, quota, inode, cleanup failure và stale artifact được theo dõi.
- Retry có backoff, giới hạn và quarantine.
- Đã thử exception, cancellation, restart, disk full và file đang mapped/open.

Dọn tệp tạm đáng tin cậy cần kết hợp ownership, cleanup tường minh và phục hồi sau crash. Khi task tự giải phóng file sau khi thực sự dừng, owner chỉ xóa sau khi không còn borrower, staging file được publish có kiểm soát, và startup scavenger xác định stale artifact bằng TTL cùng lease/lock, ứng dụng sẽ hạn chế file rác mà không xóa nhầm dữ liệu đang được sử dụng.
