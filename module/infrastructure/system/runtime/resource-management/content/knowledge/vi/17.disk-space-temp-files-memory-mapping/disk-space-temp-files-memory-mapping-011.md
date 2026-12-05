# Xử lý hết đĩa và I/O chậm mà vẫn thu hồi tài nguyên

Ứng dụng có thể gặp lỗi ghi dù heap còn nhiều và CPU chưa bão hòa. Volume đầy, quota container hết, inode cạn, filesystem chuyển sang read-only hoặc thiết bị lưu trữ phản hồi chậm đều có thể làm thao tác file thất bại hoặc kéo dài bất thường. Khi đó, file tạm và staging file có thể bị bỏ lại; worker tiếp tục giữ file descriptor, buffer, request context hoặc connection; queue I/O tăng và làm nghẽn các phần khác của runtime.

Xử lý đúng cần làm đồng thời ba việc: phát hiện chính xác loại lỗi storage, giới hạn công việc mới để backlog không tiếp tục tăng, và thu hồi tài nguyên theo đúng lifetime của thao tác đang chạy. Không xóa file khi worker vẫn ghi, không retry liên tục một lỗi hết dung lượng, và không coi timeout/cancel là bằng chứng I/O đã dừng.

Bài học thuộc module **RUNTIME_RESOURCE_MANAGEMENT**: quản lý CPU, heap và off-heap, thread, file, socket, connection pool và buffer; kiểm soát vòng đời cấp phát/thu hồi, đặt timeout, giới hạn tải, theo dõi JVM/container và xử lý nghẽn hoặc rò rỉ. Trọng tâm là ứng phó disk full và slow I/O mà vẫn đóng handle, giải phóng buffer, dọn file tạm và giữ dịch vụ trong ngân sách tài nguyên.

## 1. Nhận diện các dạng sự cố storage

Không phải mọi lỗi ghi đều là disk full. Cần phân loại trước khi quyết định retry, giảm tải hoặc cleanup.

| Tình huống | Dấu hiệu thường gặp | Tác động |
|---|---|---|
| Hết block/dung lượng | ENOSPC, No space left on device | Không thể cấp thêm block cho dữ liệu hoặc metadata |
| Hết quota | EDQUOT, Disk quota exceeded | User/project/container chạm giới hạn dù filesystem tổng còn trống |
| Hết inode | Tạo file mới thất bại dù còn byte trống | Không thể tạo thêm directory entry/file |
| Filesystem read-only | Read-only file system | Write, rename và một số thao tác metadata thất bại |
| Lỗi thiết bị/filesystem | I/O error, stale handle, filesystem unavailable | Đọc/ghi có thể thất bại hoặc kết quả không chắc chắn |
| I/O latency cao | Write/flush/read kéo dài, queue depth tăng | Worker, buffer và request bị giữ lâu |
| Storage throttling | Throughput bị giới hạn hoặc latency tăng theo tải | Tăng concurrency có thể làm tình trạng nặng hơn |

Trên Java, nhiều lỗi trên xuất hiện dưới dạng IOException hoặc subclass. Không nên phân loại chỉ bằng cách so khớp message của exception vì nội dung phụ thuộc OS, filesystem và provider. Ghi nhận exception type, operation, path tương đối, filesystem, job ID và metric storage cùng thời điểm.

### 1.1. Dung lượng byte và inode là hai ngân sách riêng

Filesystem có thể còn nhiều gigabyte nhưng hết inode do ứng dụng tạo quá nhiều file nhỏ. Ngược lại, inode còn nhưng một số file lớn làm đầy block storage. Theo dõi cả:

- Byte đã dùng, còn trống và quota áp dụng cho process/container.
- Inode đã dùng/còn lại nếu filesystem cung cấp.
- Số file và directory do ứng dụng sở hữu.
- Kích thước file lớn nhất và tuổi artifact cũ nhất.
- Tốc độ tạo file/byte theo phút và tốc độ cleanup.

Đừng chỉ dùng kích thước logic của file. File sparse, compression, copy-on-write và filesystem snapshot có thể khiến logical size khác physical allocation.

## 2. Đo capacity trước khi ghi

Java NIO cung cấp FileStore để quan sát dung lượng filesystem:

~~~java
FileStore store = Files.getFileStore(tempRoot);
long totalBytes = store.getTotalSpace();
long usableBytes = store.getUsableSpace();
long unallocatedBytes = store.getUnallocatedSpace();
~~~

getUsableSpace thường hữu ích hơn cho ứng dụng vì nó gần với dung lượng có thể sử dụng bởi process, nhưng vẫn chỉ là một snapshot. Một process khác có thể ghi ngay sau khi đo; quota container hoặc volume plugin có thể có semantics riêng; số liệu không dự trữ chỗ cho lần ghi tiếp theo.

Vì vậy, không dùng phép kiểm tra kiểu “còn hơn 100 MB thì chắc chắn ghi được”. Hãy dùng nó để admission control sớm, đồng thời vẫn xử lý IOException tại thao tác ghi thực tế.

### 2.1. Dự trù headroom

Không để workload bình thường sử dụng hết toàn bộ volume. Dành headroom cho:

- File staging và file tạm đang được tạo.
- Metadata filesystem, journal và directory entry.
- Log, checkpoint và trạng thái phục hồi.
- Cleanup retry hoặc quarantine.
- Burst tải và sai số giữa metric với thời điểm ghi.

Đặt quota theo job/tenant và giới hạn kích thước upload/export. Nếu storage gần ngưỡng, từ chối công việc mới hoặc giảm concurrency trước khi volume đầy. Không đợi tới lúc toàn bộ hệ thống không ghi được cả log và trạng thái vận hành.

### 2.2. Không nhầm dung lượng host với quota container

Container có thể bị giới hạn ephemeral storage hoặc volume quota riêng. Host còn trống không có nghĩa container còn được phép ghi. Đo từ bên trong container và đối chiếu quota do orchestrator/runtime áp dụng.

Với shared volume, capacity là tài nguyên dùng chung giữa các replica. Mỗi replica tự thấy còn trống không có nghĩa tổng concurrency của cả cụm nằm trong ngân sách. Cần tính tổng số writer, tổng byte dự kiến và tốc độ ghi của toàn bộ instance.

## 3. Ghi file an toàn khi có thể hết dung lượng

Ghi file có thể thất bại sau khi một phần dữ liệu đã được ghi. Vì vậy, không coi một lần write là giao dịch nguyên tử. Nếu ghi trực tiếp vào file đích, consumer có thể nhìn thấy file partial hoặc file cũ bị ghi đè dở dang.

Một quy trình an toàn hơn:

1. Tạo staging file trong thư mục đích hoặc cùng filesystem.
2. Ghi dữ liệu vào staging file.
3. Xử lý partial write đúng theo API.
4. Flush/force nếu yêu cầu durability.
5. Đóng channel/stream và kiểm tra lỗi close.
6. Xác minh checksum, kích thước hoặc format.
7. Publish bằng atomic move nếu filesystem hỗ trợ.
8. Nếu thất bại, xóa staging file; nếu xóa cũng thất bại, ghi nhận cleanup pending.

### 3.1. Ví dụ dùng FileChannel

FileChannel.write có thể ghi ít byte hơn số byte còn lại trong buffer. Phải lặp cho đến khi buffer được tiêu thụ:

~~~java
static Path writeAndPublish(
        Path targetDir, Path target, byte[] payload) throws IOException {
    Path staging = Files.createTempFile(targetDir, "export-", ".part");

    try {
        try (FileChannel channel = FileChannel.open(
                staging,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(payload);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(staging, target, StandardCopyOption.ATOMIC_MOVE);
        return target;
    } catch (IOException | RuntimeException | Error failure) {
        try {
            Files.deleteIfExists(staging);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

Ví dụ giả định targetDir và target nằm trên cùng filesystem, target có chính sách ghi đè được xác định, và payload đã có giới hạn kích thước. ATOMIC_MOVE có thể không được provider hỗ trợ; khi đó Files.move ném AtomicMoveNotSupportedException. Quyết định rõ việc fail hay dùng một giao thức publish khác; không âm thầm copy sang tên cuối và coi đó là atomic.

force(true) yêu cầu provider đẩy nội dung và metadata file theo hợp đồng của nó, nhưng không bảo đảm mọi thiết bị hoặc filesystem chống được mọi sự cố mất điện. Nó cũng có thể tăng latency đáng kể. Chỉ dùng khi durability yêu cầu và đo chi phí.

### 3.2. Lỗi có thể xuất hiện khi close hoặc force

Một số lỗi ghi chỉ được phát hiện khi flush, force hoặc close vì filesystem/device báo lỗi muộn. Do đó, kiểm tra thành công của lệnh write chưa đủ để tuyên bố file hoàn chỉnh.

Try-with-resources giúp close channel ngay cả khi ghi ném exception; nếu close cũng lỗi, Java giữ exception chính và thêm lỗi close vào suppressed exceptions. Ghi log cả exception chính lẫn suppressed exceptions khi điều tra lỗi storage.

## 4. Dọn staging file khi hết đĩa

Khi ghi thất bại vì ENOSPC hoặc quota, staging file có thể còn tồn tại và chiếm phần dung lượng đã ghi. Cleanup cần chạy ngay sau khi writer đã đóng handle.

Các bước:

- Ngừng ghi thêm vào staging file.
- Đóng stream/channel.
- Xóa staging file nếu không còn cần để resume.
- Nếu file phải giữ để resume, chuyển trạng thái job sang partial/retryable và áp dụng quota/TTL.
- Nếu delete thất bại, lưu cleanup metadata nhỏ ở nơi còn capacity hoặc gửi metric/log ra hệ thống ngoài volume bị lỗi.

Delete cũng là thao tác filesystem và có thể thất bại khi storage lỗi nghiêm trọng, mount read-only hoặc metadata không thể cập nhật. Không giả định cleanup luôn thành công trong tình huống disk full. Thiết kế startup scavenger để xử lý artifact còn sót sau khi storage hồi phục.

### 4.1. Không xóa file đang được worker sử dụng

Nếu worker vẫn đang ghi, xóa file ngay khi request timeout có thể gây lỗi hoặc tạo file mồ côi tùy OS. Cancellation chỉ là yêu cầu; đợi worker thực sự thoát khỏi thao tác file hoặc API cung cấp một cơ chế abort có hợp đồng rõ ràng.

Worker sở hữu staging file nên tự đóng và cleanup trong finally. Owner bên ngoài chỉ xóa artifact sau khi đã xác nhận worker termination hoặc đã giành được quyền sở hữu cleanup theo state machine.

### 4.2. Giữ khả năng ghi trạng thái cleanup

Nếu volume chứa cả file tạm và log/state bị đầy, ứng dụng có thể không ghi được thông tin cleanup pending. Nên tách log vận hành sang stdout/stderr hoặc hệ thống logging ngoài; metadata phục hồi cần nhỏ và có nơi lưu được dự trù.

Một số hệ thống có thể dùng một vùng reserve được provision riêng để ghi thông tin lỗi hoặc hoàn tất cleanup. Không dựa vào việc tự tạo thêm file reserve khi volume đã đầy; reserve phải được chuẩn bị trước và việc giải phóng nó phải có kiểm soát.

## 5. Xử lý inode exhaustion và file nhỏ

Khi inode cạn, xóa file cũ có thể giúp tạo inode mới, nhưng việc tạo thêm file marker/log có thể thất bại. Tránh tạo một file cho mỗi event hoặc request nếu metadata có thể được gom theo batch.

Biện pháp:

- Giới hạn số file đồng thời theo job/tenant.
- Gộp nhiều record nhỏ vào một file segment.
- Dùng bounded queue và batch writer.
- Dọn file cũ theo TTL sau khi xác nhận không active.
- Theo dõi inode usage và số file theo thư mục.
- Tránh retry tạo file marker liên tục khi đã nhận lỗi inode exhaustion.

Không xóa file theo tuổi một cách mù quáng. File cũ có thể vẫn đang được đọc, mapping hoặc giữ bởi một job sống lâu. Dùng active lease/lock hoặc metadata job để xác định stale artifact.

## 6. I/O chậm làm giữ tài nguyên như thế nào?

Khi storage latency tăng, mỗi worker ở trong thao tác đọc/ghi lâu hơn. Với cùng arrival rate, số công việc đang tồn tại tăng theo quan hệ Little:

\[
L = \lambda \times W
\]

Trong đó L là số công việc trung bình đang trong hệ thống, lambda là tốc độ công việc đến/hoàn tất ở trạng thái ổn định và W là thời gian trung bình trong hệ thống.

Ví dụ, nếu 100 tác vụ ghi đến mỗi giây và thời gian ghi trung bình tăng từ 50 ms lên 1 giây, số tác vụ đang tồn tại trung bình có thể tăng từ khoảng 5 lên 100. Các tác vụ đó có thể giữ:

- File descriptor và FileChannel.
- ByteBuffer/direct buffer hoặc byte array.
- Request body và object graph trong heap.
- Semaphore permit hoặc executor worker.
- Connection hoặc transaction nếu code giữ chúng trong lúc ghi file.
- Temp file partial và metadata job.

Tăng số thread để che latency có thể làm nhiều I/O cùng tranh chấp thiết bị, tăng queue depth và làm latency xấu hơn. Virtual thread giảm chi phí platform thread cho một số thao tác blocking, nhưng không tăng throughput của disk và không loại bỏ heap/file descriptor/buffer đang bị giữ.

## 7. Giới hạn concurrency của I/O

Đặt giới hạn theo volume hoặc loại workload, không cho mọi request tạo I/O không giới hạn. Có thể dùng semaphore:

~~~java
final class DiskWriter {
    private final Semaphore permits = new Semaphore(8);

    void write(Path path, byte[] data) throws Exception {
        if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
            throw new RejectedExecutionException("Storage đang quá tải");
        }
        try {
            Files.write(path, data);
        } finally {
            permits.release();
        }
    }
}
~~~

Giới hạn 8 chỉ là ví dụ; chọn theo benchmark, loại storage, kích thước file và quota. Mọi writer tới cùng volume cần đi qua quota chung nếu muốn giới hạn tổng. Semaphore chỉ giới hạn số thao tác đồng thời; nó không giới hạn tổng byte hoặc số file. Cần thêm max file size, per-job quota và tổng disk budget.

### 7.1. Bounded executor cho I/O blocking

Nếu cần tách file I/O khỏi request thread, dùng executor có worker và queue bounded:

~~~java
ThreadPoolExecutor ioExecutor = new ThreadPoolExecutor(
        4,
        4,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        new ThreadPoolExecutor.AbortPolicy()
);
~~~

Khi queue đầy, AbortPolicy từ chối task bằng RejectedExecutionException để caller có thể trả 429/503 hoặc ghi nhận công việc chưa được nhận. Đừng dùng queue không giới hạn cho I/O chậm vì backlog sẽ giữ object và payload trong heap.

CallerRunsPolicy có thể tạo backpressure, nhưng nếu caller là event-loop, HTTP acceptor hoặc thread đang giữ lock/connection, nó có thể làm nghẽn chính luồng xử lý request. Chọn rejection policy theo thread submit và semantics của công việc.

Executor phải có owner và shutdown lifecycle rõ ràng. Không tạo pool mới cho mỗi request. Đặt queue capacity theo thời gian chờ tối đa và memory retained trên mỗi task, không chỉ theo số worker.

### 7.2. Tách quota theo loại I/O

Upload lớn, log append, report export, cache spill và file nhỏ có đặc tính khác nhau. Một nhóm export lớn có thể chiếm hết permit của upload tương tác. Có thể dùng bulkhead riêng theo workload class, nhưng tổng quota vẫn phải nằm trong capacity của volume.

Không giữ database connection hoặc application lock trong lúc chờ disk permit hoặc ghi file. Tạo snapshot/dữ liệu cần ghi, trả connection/lock, rồi thực hiện I/O trong scope riêng nếu nghiệp vụ cho phép.

## 8. Timeout, cancellation và I/O không dừng ngay

Timeout ở tầng HTTP không bảo đảm lệnh ghi file đã dừng. Future bị cancel cũng không luôn interrupt được underlying I/O. Một thao tác đồng bộ có thể chỉ kết thúc khi syscall/provider trả về; hành vi phụ thuộc OS, filesystem và loại handle.

Thiết kế nên:

1. Đặt deadline tổng cho request/job.
2. Đặt timeout cho queue admission và chờ permit.
3. Kiểm tra cancellation trước khi bắt đầu chunk tiếp theo.
4. Dùng API I/O có cancellation/close semantics rõ khi cần hủy.
5. Không xóa staging file khi writer còn có thể ghi.
6. Đóng handle và release permit trong finally sau khi operation kết thúc.
7. Ghi nhận cleanup pending nếu worker không dừng trong deadline.

Với file I/O, timeout thường có thể giới hạn thời gian chờ ở tầng queue/admission, nhưng không phải mọi filesystem operation đều hỗ trợ deadline/cancel. Không hứa với caller rằng file đã được xóa chỉ vì future chuyển sang trạng thái cancelled.

## 9. Buffer và memory-mapped file khi storage chậm

Storage chậm có thể làm buffer bị giữ lâu hơn. Với direct ByteBuffer hoặc buffer pool, release sớm khi I/O vẫn đang dùng buffer có thể làm dữ liệu bị ghi sai hoặc buffer được tái sử dụng trong khi thao tác cũ chưa kết thúc.

Quy tắc:

- Buffer được giữ tới khi I/O hoàn tất theo contract của API.
- Không trả buffer về pool khi callback/operation còn đọc nó.
- Giới hạn số byte buffer đang in-flight, không chỉ số task.
- Dùng chunk có kích thước giới hạn thay vì materialize toàn bộ file vào heap.
- Đặt lease/reference count cho buffer dùng chung.
- Đo direct memory, heap allocation và số byte đang chờ ghi.

Với memory-mapped file, page fault hoặc writeback có thể gây latency cao. Đóng FileChannel không đồng nghĩa mapping đã unmap; file mapping có thể tiếp tục giữ page và ngăn xóa/thay thế file trên một số OS. Ngừng cấp mapping mới, chờ reader/writer kết thúc và dùng API lifetime phù hợp JDK trước khi cleanup.

Không gọi force liên tục sau mỗi byte/chunk nhỏ nếu không có yêu cầu durability tương ứng. Gom write theo batch/chunk và chọn điểm force dựa trên yêu cầu mất dữ liệu cho phép.

## 10. Retry có điều kiện, không khuếch đại sự cố

Retry hữu ích với lỗi tạm thời, nhưng retry ngay khi disk full không tạo thêm dung lượng. Retry liên tục có thể tạo log, CPU, queue và I/O pressure lớn hơn.

| Lỗi | Hướng xử lý |
|---|---|
| ENOSPC | Dừng nhận công việc ghi mới, cleanup artifact không active, chờ capacity được phục hồi |
| EDQUOT | Giảm/từ chối workload thuộc quota, yêu cầu quota owner xử lý hoặc cleanup đúng tenant |
| Inode exhaustion | Dọn file stale, giảm số file nhỏ, gộp segment |
| Read-only filesystem | Ngừng write, cảnh báo vận hành, không retry liên tục |
| Transient I/O error | Retry giới hạn với exponential backoff và jitter nếu thao tác idempotent |
| Slow but successful I/O | Giảm concurrency, backpressure và điều tra storage saturation |
| Unknown I/O error | Ghi nhận exception/cause, giữ artifact ở trạng thái có thể phục hồi và tránh retry vô hạn |

Retry cần idempotency. Nếu không biết lần ghi trước đã publish hay chưa, dùng job ID, checksum và trạng thái publish để tránh tạo file trùng hoặc ghi đè dữ liệu hợp lệ.

## 11. Thu hồi tài nguyên theo thứ tự

Khi một thao tác ghi thất bại hoặc bị hủy, cleanup theo ownership:

1. Ngừng nhận dữ liệu mới cho job.
2. Yêu cầu worker dừng tại điểm an toàn.
3. Chờ operation đang dùng file/buffer kết thúc theo deadline.
4. Đóng OutputStream/FileChannel.
5. Release buffer/direct memory lease.
6. Xóa staging file nếu job không cần resume.
7. Trả semaphore permit và executor capacity.
8. Đóng resource khác mà job sở hữu; trả connection về pool nếu đã mượn.
9. Cập nhật job state thành FAILED, CANCELLED hoặc CLEANUP_PENDING.

Không giữ connection database trong khi chờ cleanup file trên volume chậm nếu có thể tách giai đoạn. Ghi trạng thái lỗi sau khi đã nhả tài nguyên chính; nếu database cũng đang lỗi, cần durable retry/telemetry ở một nơi độc lập.

### 11.1. Cleanup idempotent

Cleanup có thể được gọi từ finally, cancellation handler, shutdown coordinator và startup scavenger. Thiết kế để gọi nhiều lần vẫn an toàn:

- Dùng delete-if-exists trong namespace được sở hữu.
- Chuyển state job bằng compare-and-set hoặc transaction để chỉ một owner cleanup.
- Không release cùng semaphore permit hai lần.
- Không close resource dùng chung từ borrower.
- Ghi nhận cleanup failure để retry sau.

Idempotent không có nghĩa bỏ qua mọi exception. Lỗi quyền truy cập, filesystem unavailable hoặc path sai cần được phân biệt và cảnh báo.

## 12. Theo dõi I/O chậm và disk pressure

Đo cả latency và queue, không chỉ throughput.

| Nhóm | Metric |
|---|---|
| Capacity | Used/usable bytes, quota, inode usage |
| I/O latency | Read/write/flush/force latency p50/p95/p99 |
| Throughput | Bytes read/written per second |
| Queue | Pending I/O tasks, oldest task age, queue wait |
| Concurrency | Active writers/readers, semaphore permits |
| Temp files | File count, bytes, partial files, oldest artifact |
| Handles | Open file descriptors, active channels |
| Memory | Heap, direct memory, in-flight buffer bytes |
| Errors | ENOSPC/EDQUOT/I/O error, retry, cleanup failure |
| Container | Ephemeral storage usage, volume quota, throttling |

Theo dõi latency theo filesystem/volume và workload class. Average có thể bình thường trong khi p99 tăng rất cao. Cảnh báo khi queue age hoặc pending writer tăng liên tục, dung lượng gần quota, inode gần cạn hoặc cleanup pending không giảm.

### 12.1. Công cụ hệ điều hành

Trên Linux, các lệnh thường dùng:

~~~bash
df -h
df -i
du -xhd1 /var/lib/my-service/tmp
iostat -xz 1
ls -l /proc/<pid>/fd | wc -l
~~~

df -h xem block usage; df -i xem inode; du phân rã dung lượng thư mục; iostat hỗ trợ quan sát utilization/await/queue theo thiết bị; FD count cho biết process đang giữ bao nhiêu file/socket. Cần quyền phù hợp và diễn giải theo loại storage.

Trên Windows, đối chiếu volume free space, quota, process handle count và disk read/write latency qua Performance Monitor hoặc công cụ giám sát của nền tảng. Trong container/orchestrator, xem cả ephemeral storage request/limit và volume metrics.

## 13. Quy trình ứng phó disk full

1. Xác định filesystem/volume đầy, quota hay inode.
2. Ngừng hoặc giảm nhận upload/export/job ghi mới.
3. Xác định thư mục và loại artifact chiếm dung lượng.
4. Kiểm tra job active, open handle, mapping và owner trước khi xóa.
5. Dừng task không cần thiết và chờ worker thực sự kết thúc.
6. Cleanup staging/partial file không còn active.
7. Nếu delete thất bại, ghi cleanup pending và chuyển sang retry sau.
8. Khôi phục capacity/quota hoặc mở rộng volume theo quy trình vận hành.
9. Kiểm tra log/state có ghi được và filesystem không còn read-only.
10. Mở lại admission dần, quan sát write latency, queue và dung lượng.
11. Xác minh không có file partial bị publish và không có worker tiếp tục ghi vào artifact đã dọn.

Không xóa file log, database hoặc dữ liệu nghiệp vụ chỉ dựa trên kích thước lớn. Xác định owner, retention và khả năng phục hồi trước khi xóa.

## 14. Quy trình ứng phó slow I/O

1. Đo read/write/force latency và queue depth theo volume.
2. Kiểm tra throughput, device await/utilization và storage throttling.
3. Xác định workload class đang tạo nhiều I/O nhất.
4. Giảm concurrency hoặc tạm từ chối workload không ưu tiên.
5. Kiểm tra queue có bounded không và task có giữ heap/connection/lock khi chờ không.
6. Tách file I/O khỏi request/event-loop và database transaction.
7. Giảm kích thước buffer hoặc batch theo benchmark; tránh flush/force quá thường xuyên.
8. Đặt timeout ở admission/queue và deadline cho job.
9. Không hủy/đóng file khi operation vẫn đang sử dụng; xác nhận termination trước cleanup.
10. Tăng tải trở lại từng bước sau khi latency và queue ổn định.

Nếu storage là network filesystem, object-store mount hoặc volume phân tán, phân biệt lỗi phía client, network, metadata server và backend. Tăng worker có thể chỉ làm queue phía storage lớn hơn.

## 15. Những sai lầm thường gặp

1. **Chỉ xem dung lượng byte:** bỏ qua inode và quota.
2. **Chỉ kiểm tra free space trước write:** coi snapshot như reservation.
3. **Ghi trực tiếp vào file đích:** để consumer thấy file partial.
4. **Không xử lý partial write:** giả định một lần FileChannel.write ghi hết buffer.
5. **Không kiểm tra close/force error:** bỏ sót lỗi storage được báo muộn.
6. **Retry liên tục khi ENOSPC:** không tạo thêm capacity và khuếch đại tải.
7. **Xóa file khi worker còn ghi:** tạo race hoặc file hỏng.
8. **Dùng queue I/O không giới hạn:** heap và task backlog tăng.
9. **Tăng thread để chữa disk chậm:** tăng contention trên cùng thiết bị.
10. **Giữ DB connection/lock trong lúc ghi file:** làm nghẽn thêm pool và critical section.
11. **Release buffer ngay khi cancel:** I/O có thể vẫn đang đọc buffer.
12. **Tin timeout nghĩa syscall đã dừng:** file operation có thể chưa kết thúc.
13. **Chỉ nhìn host free space:** bỏ qua quota container/volume.
14. **Cleanup lỗi nhưng không có retry/metric:** artifact tích tụ âm thầm.
15. **Dọn toàn bộ thư mục khi chưa xác định ownership:** xóa nhầm file của job/replica khác.

## 16. Checklist giữ tài nguyên trong ngân sách

- Đã theo dõi byte, inode, quota và free space theo đúng volume/container.
- Đã đặt headroom, max file size và quota theo job/tenant.
- File được ghi vào staging path và publish có kiểm soát.
- Partial write, force/flush và close error được xử lý.
- Worker đóng handle trước khi cleanup file.
- Cancellation được phân biệt với operation termination.
- Queue I/O và số writer đồng thời có giới hạn.
- Buffer/direct memory và số byte in-flight có ngân sách.
- Không giữ lock hoặc DB connection trong lúc chờ disk I/O.
- Retry có backoff, giới hạn và idempotency; ENOSPC/EDQUOT không bị retry mù quáng.
- Cleanup pending có trạng thái, metric và startup recovery.
- Slow I/O được quan sát bằng p95/p99, queue age và throughput.
- Load test bao gồm disk full, inode exhaustion, quota và latency tăng.
- Đã xác minh hệ thống phục hồi mà không publish file partial hoặc xóa artifact đang active.

Xử lý disk full và slow I/O an toàn không chỉ là thêm dung lượng hoặc thêm worker. Khi capacity được đo theo volume/quota/inode, I/O concurrency và queue được giới hạn, file được publish qua staging, và cleanup chỉ diễn ra sau khi handle/worker thực sự ngừng sử dụng, ứng dụng có thể phục hồi mà không làm rò rỉ file descriptor, buffer, heap hoặc dung lượng đĩa.
