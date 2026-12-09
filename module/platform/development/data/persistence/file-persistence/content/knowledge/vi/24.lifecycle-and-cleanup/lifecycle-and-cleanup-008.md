# Xử lý lỗi xóa và lập lịch thử lại có kiểm soát

## Mục tiêu của bài học

Xóa file tưởng như là một thao tác đơn giản: gọi Files.delete hoặc Files.deleteIfExists rồi kết thúc. Trong hệ thống lưu trữ đang chạy, thao tác đó có thể thất bại vì file còn được mở, directory chưa rỗng, permission thay đổi, filesystem tạm thời không khả dụng, network share mất kết nối hoặc một process khác đang tạo/xóa dữ liệu cùng lúc.

Thử lại ngay lập tức không phải lúc nào cũng giải quyết được vấn đề. Nếu lỗi là permission denied, retry liên tục chỉ tạo tải và log noise. Nếu lỗi là file đang được process khác sử dụng, retry quá nhanh có thể tiếp tục thất bại. Nếu retry không có giới hạn, hàng nghìn tác vụ có thể tạo thành một vòng lặp vô hạn. Nếu thao tác xóa không idempotent hoặc path được tái sử dụng, lần retry có thể xóa nhầm file mới.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, dọn dẹp thường liên quan đến file tạm, segment cũ, generation hết hạn, backup staging, lock artifact, log đã truncate và thư mục quarantine. Bài học này xây dựng một quy trình xóa có trạng thái, phân loại lỗi, retry có giới hạn và phục hồi được sau khi process restart.

Bài học này trình bày:

- Vòng đời của một đối tượng trước khi xóa.
- Phân loại lỗi xóa thành thành công, retryable và cần can thiệp.
- Idempotency và bảo vệ khỏi xóa nhầm file được tạo lại.
- Exponential backoff, jitter, deadline và retry budget.
- Lập lịch retry không chặn worker thread.
- Durable retry queue và phục hồi sau crash.
- Rename-to-trash, recursive deletion và symlink safety.
- Java NIO implementation, metrics và fault-injection tests.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Vì sao thao tác xóa có thể thất bại?

Một số nguyên nhân phổ biến:

- File vẫn đang được một process giữ handle.
- Reader hoặc backup job vẫn còn sử dụng generation.
- Directory còn file con.
- Permission hoặc ACL không cho phép xóa.
- File đang bị antivirus, indexer hoặc backup agent giữ.
- Filesystem hoặc network share tạm thời không khả dụng.
- Disk/network I/O gặp lỗi.
- Path bị đổi, parent directory biến mất hoặc symlink xuất hiện.
- Một process khác tạo lại file cùng tên trong lúc cleanup.
- Process crash giữa lúc xóa nhiều file.

Không phải mọi IOException đều có cùng cách xử lý. Một lỗi có thể retry được trên một provider nhưng là lỗi cấu hình vĩnh viễn trên provider khác.

## 2. Không xóa chỉ vì file đã cũ

Tuổi file không chứng minh rằng file không còn được sử dụng. Một segment cũ có thể vẫn được reader pin; một backup file có thể vẫn được catalog tham chiếu; một temporary file có thể thuộc job đang chạy nhưng bị pause lâu.

Trước khi xóa, cần xác minh:

- File không còn là CURRENT hoặc được manifest tham chiếu.
- Không còn reader lease hoặc migration/backup pin.
- Không còn transaction/recovery cần file.
- Retention policy đã hết hạn.
- File thuộc đúng generation/object dự kiến.
- Cleanup job có quyền sở hữu đối tượng đó.

Dọn dẹp phải dựa trên lifecycle state và reference, không chỉ dựa vào tên hoặc last-modified time.

## 3. State machine cho vòng đời xóa

Một đối tượng có thể đi qua các trạng thái:

~~~text
ACTIVE
  |
  v
RETIRING
  |
  v
TOMBSTONED
  |
  v
WAIT_FOR_PINS
  |
  v
DELETE_PENDING
  |
  v
DELETING
  |
  v
DELETED
~~~

Ý nghĩa:

- ACTIVE: file đang được sử dụng bình thường.
- RETIRING: ngừng nhận write mới hoặc không còn được chọn cho dữ liệu mới.
- TOMBSTONED: không còn hiển thị như đối tượng active.
- WAIT_FOR_PINS: chờ reader, backup hoặc job khác nhả reference.
- DELETE_PENDING: đủ điều kiện xóa và đã có task bền vững.
- DELETING: một worker đang thực hiện cleanup.
- DELETED: đường dẫn/generation đã được xác nhận không còn tồn tại.

State transition phải được ghi bền vững theo protocol. Không đánh dấu DELETED trước khi thao tác xóa đã thành công hoặc target đã được xác nhận vắng mặt.

## 4. Tombstone tách logical delete khỏi physical delete

Một ứng dụng có thể cần xóa record khỏi kết quả lookup ngay lập tức nhưng chưa thể xóa file vì reader cũ còn mở.

Tombstone cho phép tách hai việc:

1. Logical delete: đánh dấu record/generation không còn được chọn cho request mới.
2. Physical cleanup: xóa file sau khi mọi reader/backup/reference đã kết thúc.

Với generation bất biến, manifest mới có thể bỏ tham chiếu tới generation cũ; generation cũ vẫn tồn tại cho reader đã pin. Cleanup chạy sau khi lease hết hạn hoặc được giải phóng.

Không xóa file đang được reader sử dụng chỉ để làm cho directory gọn hơn.

## 5. Chọn thời điểm cleanup an toàn

Một generation chỉ đủ điều kiện xóa khi:

- Không còn trong CURRENT.
- Không được manifest active tham chiếu.
- Không còn reader pin.
- Không còn backup/restore job cần nó.
- Không còn migration hoặc rollback window tham chiếu.
- Retention period đã hết.
- Có backup/replica phù hợp nếu policy yêu cầu.

Với nhiều process, reference tracking phải liên tiến trình. Một biến đếm trong JVM không đủ nếu reader chạy ở process khác.

Lease có thể chứa owner ID, generation ID, expiry và heartbeat. Cleanup cần xác minh lease theo policy trước khi xóa. Không chỉ dựa vào mtime vì clock skew hoặc process pause có thể làm lease bị hiểu nhầm.

## 6. Vì sao retry vô hạn nguy hiểm?

Một vòng retry không giới hạn có thể:

- Giữ task trong hệ thống mãi mãi.
- Tạo log hàng nghìn dòng mỗi giây.
- Làm queue cleanup chiếm hết worker.
- Gây tải metadata lên filesystem.
- Che giấu permission hoặc path bug.
- Xóa nhầm file nếu path được tái sử dụng.
- Làm shutdown hoặc deployment không kết thúc.

Retry phải có giới hạn số lần, thời gian tối đa, tốc độ toàn hệ thống và chính sách chuyển task sang trạng thái cần can thiệp.

## 7. Phân loại kết quả xóa

Nên phân loại theo ý nghĩa nghiệp vụ thay vì chỉ nhìn exception class:

| Kết quả | Diễn giải | Hành động |
|---|---|---|
| Deleted | File đã được xóa | Đánh dấu hoàn tất |
| Already absent | File không còn tồn tại | Xem là thành công idempotent |
| Retryable transient | Lỗi tạm thời đã nhận diện | Lập lịch retry |
| Directory not empty | Còn entry con hoặc có writer mới | Cleanup con, kiểm tra ownership |
| Permission/configuration | ACL, read-only hoặc quyền sai | Dừng retry tự động, báo operator |
| Path/identity mismatch | Target không còn là object dự kiến | Dừng, không xóa |
| Unknown I/O failure | Chưa biết có thể retry an toàn không | Giới hạn thử lại hoặc chuyển review |

Không biến mọi IOException thành retryable. Cần biết operation có thể lặp an toàn và nguyên nhân có khả năng tự hết hay không.

## 8. NoSuchFileException có thể là thành công

Nếu mục tiêu là bảo đảm path cụ thể không còn tồn tại, việc file đã bị xóa bởi lần chạy trước hoặc process khác có thể được xem là thành công.

Files.deleteIfExists thường trả về false khi target không tồn tại. Một số tình huống race hoặc provider có thể ném NoSuchFileException, ví dụ một thành phần path biến mất giữa lúc resolve và delete.

Chỉ coi absence là thành công khi:

- Path nằm trong root được phép.
- Task định danh đúng object/generation.
- Parent/path absence có nghĩa là object đã được thu hồi.
- Không có cơ chế tái sử dụng cùng path cho object khác.

Nếu parent directory bị mất ngoài dự kiến, có thể đó là dấu hiệu store corruption; cần ghi finding thay vì âm thầm coi toàn bộ cleanup đã đúng.

## 9. AccessDeniedException không tự động là lỗi tạm thời

AccessDeniedException có thể do:

- ACL/permission sai.
- Process không có quyền xóa.
- Windows sharing violation hoặc handle đang mở.
- File/directory có thuộc tính read-only.
- Policy bảo vệ của hệ thống.

Trên một số nền tảng, file đang được mở có thể làm delete thất bại; trên nền tảng khác, unlink có thể thành công nhưng storage vẫn được giữ tới khi handle đóng.

Không retry AccessDeniedException vô hạn. Nếu provider-specific error code cho biết sharing violation tạm thời, có thể retry theo policy. Nếu không phân biệt được, chuyển sang operator review hoặc dùng số lần thử rất nhỏ, có giới hạn.

Không parse message đã localize như một API ổn định. Nếu cần phân loại sâu, dùng provider/OS-specific adapter và test trên môi trường triển khai.

## 10. DirectoryNotEmptyException là một tín hiệu khác

Khi xóa directory, DirectoryNotEmptyException có thể nghĩa là:

- File con chưa được xóa.
- Một process vừa tạo file mới.
- Có temp file hoặc lock artifact chưa kết thúc.
- Directory không thuộc quyền sở hữu cleanup job.

Retry trực tiếp xóa directory mà không xử lý entry con sẽ lặp lại cùng lỗi. Cần kiểm tra cây con, khóa writer nếu cần và chỉ xóa sau khi directory đã rỗng.

Nếu directory là vùng active, không được dùng recursive delete để "dọn cho sạch".

## 11. Idempotency của thao tác xóa

Một thao tác xóa idempotent khi chạy lại không tạo ra tác động sai. Files.deleteIfExists hữu ích vì lần thứ hai có thể trả về false nếu file đã biến mất.

Tuy nhiên, deleteIfExists(path) chỉ idempotent đối với cùng một object/path trong điều kiện không có object mới được tạo lại tại path đó.

Ví dụ nguy hiểm:

1. Task A được lên lịch xóa records/current.data.
2. Lần xóa đầu thất bại.
3. Một writer tạo file mới tại cùng path.
4. Retry của task A xóa file mới.

Vì vậy, dùng path bất biến theo generation/object ID, không tái sử dụng tên trước khi task cũ kết thúc và xác minh file identity khi cần.

## 12. Dùng generation-specific path

Thay vì:

~~~text
records/current.data
~~~

Dùng:

~~~text
records/
  object-42/
    generation-0007.data
    generation-0008.data
~~~

Task xóa generation-0007 không thể nhầm với generation-0008. CURRENT/manifest chỉ trỏ generation đang active.

Tên path bất biến là một hàng rào an toàn quan trọng khi retry chạy trễ hoặc queue bị replay sau nhiều ngày.

## 13. Xác minh file identity trước khi xóa

Nếu hệ thống cần bảo vệ trước việc path bị thay thế, task có thể lưu file key hoặc generation token khi tạo object. Trước khi delete, đọc attributes với NOFOLLOW_LINKS và so sánh identity.

BasicFileAttributes.fileKey() có thể null hoặc không ổn định giữa provider/restart. Vì vậy file key là một tín hiệu bổ sung, không phải định danh portable duy nhất.

Cách mạnh hơn là dùng tên file/generation không tái sử dụng, manifest ownership và quyền thư mục chỉ cho service account quản lý. Không xóa nếu identity không khớp task.

## 14. Retry chỉ an toàn khi operation có thể lặp

Trước khi retry, trả lời:

- Lần trước có thể đã xóa thành công dù caller chưa ghi nhận không?
- Lần chạy lại có thể xóa nhầm object mới không?
- Operation có side effect ngoài filesystem không?
- Trạng thái task đã được ghi bền vững chưa?
- Có writer hoặc reader khác đang cạnh tranh không?

Nếu xóa file xong rồi crash trước khi đánh dấu task DONE, retry có thể thấy file vắng mặt và hoàn tất. Đây là mẫu idempotent tốt.

Nếu task gửi notification hoặc cập nhật catalog ngoài filesystem, các side effect đó cần operation ID/dedup riêng.

## 15. Exponential backoff

Thay vì retry sau mỗi 10 ms, tăng dần thời gian chờ:

\[
delay_n = \min(maxDelay,\ baseDelay \times 2^{n-1})
\]

Ví dụ base delay 250 ms, max delay 30 giây:

| Lần retry | Delay trước jitter |
|---:|---:|
| 1 | 250 ms |
| 2 | 500 ms |
| 3 | 1.000 ms |
| 4 | 2.000 ms |
| 5 | 4.000 ms |
| 6 | 8.000 ms |
| 7 | 16.000 ms |
| 8+ | 30.000 ms |

Backoff giảm áp lực lên filesystem khi lỗi kéo dài. Giá trị thực cần dựa trên SLA, loại lỗi và thời gian hệ thống thường phục hồi.

## 16. Jitter tránh retry đồng loạt

Nếu hàng nghìn task cùng thất bại lúc 12:00:00 và đều retry sau đúng 30 giây, chúng có thể cùng dồn vào filesystem lúc 12:00:30. Đây là retry synchronization hoặc thundering herd.

Full jitter chọn delay ngẫu nhiên trong khoảng:

\[
retryDelay \sim Uniform(0,\ cappedBackoff)
\]

Ví dụ cap là 8 giây thì mỗi task chọn thời gian từ 0 đến 8 giây. Có thể dùng equal jitter hoặc decorrelated jitter, nhưng phải ghi rõ policy và giữ giới hạn tối đa.

Jitter không thay thế rate limit. Khi có nhiều task, vẫn cần giới hạn tổng số attempt mỗi giây.

## 17. Giới hạn attempts và elapsed time

Một retry policy nên có ít nhất:

- maxAttempts.
- maxElapsedTime hoặc absolute deadline.
- baseDelay.
- maxDelay.
- jitter mode.
- retryable error classifier.
- retry budget toàn hệ thống.
- dead-letter/manual-review policy.

Ví dụ cấu hình minh họa:

~~~text
maxAttempts=8
baseDelay=250ms
maxDelay=30s
maxElapsed=10m
jitter=FULL
maxConcurrentDeletes=8
maxScheduledRetriesPerSecond=50
~~~

Không dùng cấu hình này như con số mặc định cho mọi workload. Tác vụ cleanup nền có thể chấp nhận lâu hơn request online; xóa file tạm có thể có deadline ngắn hơn việc thu hồi backup lớn.

## 18. Retry budget và backpressure

Giới hạn từng task chưa đủ nếu hàng triệu task cùng retry. Cần giới hạn ở cấp hệ thống:

- Số deletion worker đồng thời.
- Số retry được dispatch mỗi giây.
- Tổng task đang chờ.
- Số byte đang chờ cleanup.
- Số task mỗi tenant/generation.
- Retry budget theo cửa sổ thời gian.
- Queue age tối đa.

Khi retry budget cạn, trì hoãn hoặc chuyển task sang trạng thái throttled. Không để cleanup cạnh tranh hết I/O với foreground reads/writes.

Backpressure giúp hệ thống tiếp tục phục vụ công việc chính trong khi cleanup tiến triển có kiểm soát.

## 19. Không sleep trong worker thread

Cách đơn giản nhưng kém hiệu quả:

~~~java
while (retry) {
    try {
        delete();
        break;
    } catch (IOException e) {
        Thread.sleep(1000);
    }
}
~~~

Thread bị chiếm trong lúc chờ. Nếu có nhiều task, pool có thể hết thread và không xử lý được công việc khác.

Dùng ScheduledExecutorService hoặc scheduler bền vững để lên lịch attempt sau. Worker chỉ thực hiện một attempt, lưu kết quả và nhả thread.

Nếu ứng dụng shutdown, task đang chờ phải được lưu bền vững hoặc scheduler phải drain theo policy.

## 20. Java: tính backoff có giới hạn và full jitter

~~~java
import java.util.concurrent.ThreadLocalRandom;

static long fullJitterDelayMillis(
        int retryNumber,
        long baseDelayMillis,
        long maxDelayMillis) {

    if (retryNumber < 1 || baseDelayMillis < 1
            || maxDelayMillis < baseDelayMillis
            || maxDelayMillis == Long.MAX_VALUE) {
        throw new IllegalArgumentException("Retry policy không hợp lệ");
    }

    long cap = baseDelayMillis;
    for (int i = 1; i < retryNumber && cap < maxDelayMillis; i++) {
        if (cap > maxDelayMillis / 2) {
            cap = maxDelayMillis;
        } else {
            cap *= 2;
        }
    }

    cap = Math.min(cap, maxDelayMillis);
    return ThreadLocalRandom.current().nextLong(cap + 1);
}
~~~

Hàm giới hạn phép nhân để tránh overflow và trả về delay trong khoảng 0..cap. retryNumber bắt đầu từ 1 cho lần retry đầu tiên. Policy production cần validate maxAttempts và deadline ở nơi gọi.

## 21. Phân loại exception bằng policy rõ ràng

Một classifier đơn giản:

~~~java
import java.nio.file.AccessDeniedException;
import java.nio.file.DirectoryNotEmptyException;
import java.nio.file.NoSuchFileException;

enum DeleteFailureKind {
    ALREADY_ABSENT,
    CHILDREN_REMAIN,
    ACCESS_REQUIRES_REVIEW,
    TRANSIENT_RETRYABLE,
    UNKNOWN_IO
}

static DeleteFailureKind classifyDeleteFailure(Exception error) {
    if (error instanceof NoSuchFileException) {
        return DeleteFailureKind.ALREADY_ABSENT;
    }
    if (error instanceof DirectoryNotEmptyException) {
        return DeleteFailureKind.CHILDREN_REMAIN;
    }
    if (error instanceof AccessDeniedException) {
        return DeleteFailureKind.ACCESS_REQUIRES_REVIEW;
    }
    return DeleteFailureKind.UNKNOWN_IO;
}
~~~

Classifier này cố ý không gọi mọi lỗi UNKNOWN_IO là retryable. Adapter theo OS/provider có thể nhận diện một số lỗi tạm thời đã biết, chẳng hạn sharing violation hoặc network unavailable. Chỉ các mã lỗi đã được xác minh mới được tự động retry.

NoSuchFileException chỉ được coi là hoàn tất sau khi task đã xác minh đúng target/generation và absence là kết quả mong muốn.

## 22. Java: một lần delete idempotent

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

enum DeleteResult {
    DELETED,
    ALREADY_ABSENT
}

static DeleteResult deleteOnce(Path target) throws IOException {
    boolean deleted = Files.deleteIfExists(target);
    return deleted ? DeleteResult.DELETED : DeleteResult.ALREADY_ABSENT;
}
~~~

Hàm này chỉ thực hiện một attempt. Caller chịu trách nhiệm xác minh target thuộc root/generation được phép và quản lý retry. Không truyền path tùy ý từ request hoặc task file chưa được validate.

Nếu delete thất bại, exception được giữ để classifier quyết định bước tiếp theo. Không bắt IOException rồi trả success giả.

## 23. Java: lên lịch attempt tiếp theo

Ví dụ minh họa scheduler trong memory:

~~~java
import java.nio.file.Path;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

final class DeleteScheduler {
    private final ScheduledExecutorService scheduler;
    private final DeleteWorker worker;

    DeleteScheduler(
            ScheduledExecutorService scheduler,
            DeleteWorker worker) {
        this.scheduler = scheduler;
        this.worker = worker;
    }

    void schedule(DeleteTask task, long delayMillis) {
        scheduler.schedule(
            () -> worker.submitOneAttempt(task),
            delayMillis,
            TimeUnit.MILLISECONDS
        );
    }
}
~~~

DeleteWorker nên dùng bounded executor. Scheduler chỉ dispatch, không thực hiện recursive delete lâu trên scheduler thread. Đây là scheduler trong memory; nó mất task khi process restart nếu không có durable queue.

Không tạo một ScheduledExecutorService cho mỗi task. Dùng một scheduler có giới hạn và quản lý lifecycle rõ ràng.

## 24. Durable retry queue

Nếu cleanup cần tiếp tục sau restart, task phải được lưu bền vững.

Một task có thể chứa:

~~~text
taskId=delete-000042
operationId=cleanup-gen-0007
objectId=generation-0007
rootId=primary-store
relativePath=generations/gen-0007
generation=7
state=PENDING
attempts=3
notBeforeEpochMillis=...
deadlineEpochMillis=...
lastErrorCode=SHARING_VIOLATION
policyVersion=2
checksum=...
~~~

Không lưu path tuyệt đối tùy ý rồi mở trực tiếp. Lưu root ID và relative path đã được validate dưới root cấu hình. Task cần schema version, checksum và giới hạn độ dài/count.

Nếu metadata task bị hỏng, đưa vào quarantine/manual review; không đoán path rồi tiếp tục xóa.

## 25. Thứ tự ghi task và xóa file

Durable queue phải xử lý crash ở mọi điểm.

Một thứ tự an toàn:

1. Ghi task DELETE_PENDING và force.
2. Worker ghi trạng thái ATTEMPTING/attempt number và force nếu policy yêu cầu.
3. Thực hiện delete.
4. Nếu thành công hoặc target đã vắng mặt, ghi DONE atomically và force.
5. Nếu retryable, ghi attempts, error code và notBefore mới rồi force.
6. Nếu hết budget, ghi NEEDS_REVIEW/DEAD_LETTER.

Nếu crash sau bước 3 nhưng trước bước 4, task vẫn đang ATTEMPTING. Sau restart, retry kiểm tra target: nếu đã vắng mặt thì đánh dấu DONE. Nếu target còn tồn tại và identity khớp, tiếp tục theo policy.

Không ghi DONE trước delete; nếu crash sau DONE nhưng trước delete, file sẽ bị bỏ sót.

## 26. Phục hồi task đang ATTEMPTING

Khi startup, queue scanner có thể gặp task ở trạng thái ATTEMPTING từ process đã crash.

Quy trình:

- Xác minh task checksum và schema.
- Xác minh root ID và relative path.
- Kiểm tra generation/object identity.
- Nếu target vắng mặt, chuyển DONE.
- Nếu target còn đúng identity, chuyển PENDING với delay an toàn.
- Nếu identity khác, chuyển NEEDS_REVIEW.
- Nếu không đọc được root/filesystem, giữ task và retry scan theo policy.

Không giả định process crash đồng nghĩa thao tác delete chưa chạy. Delete có thể đã thành công trước khi crash.

## 27. Lưu lịch retry bền vững

Khi retryable failure xảy ra, ghi notBefore và attempts trước khi worker kết thúc. Dùng atomic replace hoặc append-only journal có framing/checksum.

Nếu dùng một file task riêng:

1. Ghi task mới vào temp cùng thư mục.
2. Force temp.
3. Atomic replace task file.
4. Xác minh state.
5. Chỉ sau đó mới coi lịch retry đã được lưu.

Nếu dùng append-only queue log, mỗi task update cần sequence/version để recovery chọn bản mới nhất. Compaction queue phải có protocol riêng.

Timestamp notBefore dùng wall clock vì cần sống qua restart; deadline trong process nên đo bằng monotonic clock. Nếu clock hệ thống nhảy, scheduler cần clamp delay và kiểm tra deadline theo policy.

## 28. Queue scan và dispatch

Không scan hàng triệu task rồi schedule tất cả vào memory. Có thể:

- Duy trì index theo notBefore.
- Đọc theo page/batch.
- Chỉ dispatch task đến hạn.
- Giới hạn số task in-flight.
- Giới hạn số task mỗi root/tenant.
- Đặt semaphore cho deletion worker.
- Dùng queue bounded.
- Khi queue quá tải, ngừng nhận cleanup mới hoặc giảm tốc độ producer.

Nếu nhiều process cùng xử lý queue, cần claim/lease task atomically. Hai worker không được cùng thực hiện một task nếu thao tác không có ownership/idempotency guard.

## 29. Claim task và lease

Task có thể có:

~~~text
state=IN_PROGRESS
ownerId=cleanup-worker-3
leaseUntil=...
attemptId=...
version=12
~~~

Claim phải là compare-and-swap hoặc thao tác dưới lock bền vững. Worker chỉ được cập nhật task nếu version/owner vẫn khớp.

Nếu worker crash, lease hết hạn cho phép worker khác nhận lại. Trước khi retry, worker mới vẫn phải kiểm tra target identity và absence. Lease không biến delete thành exactly-once; nó chỉ hạn chế cạnh tranh.

## 30. Retry recursive directory deletion

Recursive delete có thể xóa một phần cây trước khi gặp lỗi. Lần retry phải xử lý được phần đã xóa.

Java Files.walkFileTree mặc định không follow symbolic link. Một visitor có thể xóa file trước, rồi xóa directory sau:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

static void deleteTree(Path root) throws IOException {
    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult visitFile(
                Path file,
                BasicFileAttributes attrs) throws IOException {
            Files.deleteIfExists(file);
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path directory,
                IOException error) throws IOException {
            if (error != null) {
                throw error;
            }
            Files.deleteIfExists(directory);
            return FileVisitResult.CONTINUE;
        }
    });
}
~~~

Nếu một entry thất bại, exception dừng traversal. Lần retry có thể đi lại cây và bỏ qua những file đã biến mất. Nhưng root phải là vùng retired, không có writer mới; nếu không, file mới có thể xuất hiện giữa scan và delete.

## 31. Xử lý symbolic link khi xóa cây

Không bật FOLLOW_LINKS khi cleanup một cây không tin cậy. Với walkFileTree mặc định, symbolic link được xử lý như entry và visitFile có thể xóa chính link đó thay vì đi vào target.

Trước khi xóa root:

- Canonicalize root và xác minh nằm trong data root.
- Không cho root là filesystem root hoặc thư mục cha quá rộng.
- Xác minh generation/object ID.
- Không follow symbolic link.
- Giữ parent directory dưới quyền kiểm soát.
- Không dùng path do người dùng cung cấp trực tiếp.

Việc xóa symlink không xóa target mà link trỏ tới. Điều này là chủ đích để tránh xóa dữ liệu ngoài root.

## 32. Directory có thể bị tạo lại trong lúc recursive delete

Nếu một process vẫn ghi vào directory, cleanup có thể xóa file mới ngay sau khi writer tạo ra hoặc liên tục gặp DirectoryNotEmptyException.

Giải pháp:

1. Đưa directory sang RETIRING/TOMBSTONED.
2. Ngăn writer mới nhận path đó.
3. Chờ writer lease và reader pin theo policy.
4. Rename sang vùng trash nếu phù hợp.
5. Xóa tree trong vùng không còn writer.
6. Giữ task retry cho phần còn sót.

Một directory retired phải có owner duy nhất chịu trách nhiệm cleanup. Không cho path được tái sử dụng trong lúc task cũ còn pending.

## 33. Rename-to-trash để tách logical cleanup

Có thể đổi tên một generation sang trash bằng atomic move trong cùng filesystem:

~~~text
generations/gen-000007
        |
        | atomic move
        v
trash/delete-000042
~~~

Sau khi rename thành công, reader mới không còn tìm thấy generation qua active manifest. Worker có thể xóa trash bất đồng bộ.

Ưu điểm:

- Logical removal nhanh.
- Không phải xóa toàn bộ tree trong critical section.
- Retry cleanup trên path trash riêng.
- Tách path active khỏi path đang xóa.

Điều kiện:

- Source và trash phải trên cùng filesystem nếu cần atomic move.
- Không còn reader/backup reference theo policy.
- Tên trash duy nhất và không tái sử dụng.
- Metadata pointer được cập nhật theo transaction protocol.
- Durability của rename cần kiểm thử trên nền tảng triển khai.

Rename không tự bảo đảm directory entry đã bền vững sau mất điện trên mọi provider.

## 34. Java: rename một generation vào trash

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static Path moveToTrash(Path source, Path trashTarget)
        throws IOException {

    if (Files.exists(trashTarget)) {
        throw new IOException("Trash target đã tồn tại");
    }

    try {
        return Files.move(
            source,
            trashTarget,
            StandardCopyOption.ATOMIC_MOVE
        );
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Không hỗ trợ atomic move sang trash",
            e
        );
    }
}
~~~

Caller phải giữ metadata lock, xác minh source generation và đảm bảo trashTarget được tạo từ task ID duy nhất. Nếu crash sau move nhưng trước khi cập nhật task, recovery kiểm tra source/trash: source vắng mặt và trash có đúng identity nghĩa là bước move đã hoàn tất.

Không tự động dùng move không atomic như fallback nếu protocol yêu cầu một điểm chuyển đổi nguyên tử.

## 35. Xử lý lỗi trong recursive visitor

Có thể override visitFileFailed để ghi nhận lỗi theo từng entry, nhưng không được nuốt lỗi bắt buộc rồi báo thành công.

Policy có thể:

- Retryable: lưu path relative, identity và lỗi để retry entry.
- Permanent: đưa task vào NEEDS_REVIEW.
- DirectoryNotEmpty: kiểm tra child entries và writer ownership.
- Root identity mismatch: dừng toàn bộ job.
- Permission denied: dừng subtree và báo operator.

Nếu tiếp tục scan sau lỗi, report phải ghi rõ tree chưa được xóa hoàn tất. Một kết quả partial không được đánh dấu DELETED.

## 36. Java: retry decision có giới hạn

Một worker có thể dùng classifier và policy:

~~~java
enum RetryAction {
    COMPLETE,
    RETRY,
    NEEDS_REVIEW
}

static RetryAction decide(
        DeleteFailureKind kind,
        int attempts,
        int maxAttempts,
        boolean deadlineExpired) {

    if (kind == DeleteFailureKind.ALREADY_ABSENT) {
        return RetryAction.COMPLETE;
    }

    if (deadlineExpired || attempts >= maxAttempts) {
        return RetryAction.NEEDS_REVIEW;
    }

    if (kind == DeleteFailureKind.TRANSIENT_RETRYABLE) {
        return RetryAction.RETRY;
    }

    return RetryAction.NEEDS_REVIEW;
}
~~~

Trong hệ thống thực tế, provider-specific adapter chỉ được trả TRANSIENT_RETRYABLE cho mã lỗi đã xác minh là tạm thời. Không coi mọi UNKNOWN_IO là retryable. CHILDREN_REMAIN cần bước cleanup con, không phải chỉ schedule cùng thao tác xóa directory.

## 37. Retry deadline và clock

Có hai loại thời gian:

- Persistent schedule time: notBefore/deadline lưu trên disk, thường dùng epoch millis.
- In-process elapsed time: đo bằng System.nanoTime để tránh clock adjustment.

Khi process restart, nanoTime cũ không còn ý nghĩa. Đọc notBefore theo wall clock, tính delay còn lại, clamp vào khoảng hợp lý rồi schedule. Nếu đồng hồ bị lùi hoặc tiến mạnh, ghi metric clock-skew và áp dụng policy vận hành.

Không để một task có notBefore xa trong tương lai giữ worker hoặc chiếm in-memory timer vô hạn.

## 38. Circuit breaker cho filesystem failure

Nếu nhiều thao tác delete cùng root liên tục thất bại do filesystem unavailable, tiếp tục dispatch có thể làm tình trạng xấu hơn.

Circuit breaker có thể:

- Mở khi tỷ lệ lỗi transient vượt ngưỡng.
- Tạm dừng dispatch cleanup cho root đó.
- Chờ cooldown.
- Cho một số probe nhỏ kiểm tra filesystem đã phục hồi.
- Đóng breaker khi probe thành công.
- Chuyển sang operator alert nếu lỗi kéo dài.

Circuit breaker nên theo root/filesystem hoặc backend, không gom mọi loại lỗi vào một breaker toàn hệ thống. Permission denied có thể là lỗi cấu hình cần alert ngay, không phải transient outage.

## 39. Metrics và log cho retry

Theo dõi:

- Delete attempts.
- Delete success.
- Already absent.
- Retry scheduled.
- Retry exhausted.
- Permanent failure.
- Tasks in queue.
- Oldest task age.
- Attempts per task.
- Bytes/files pending cleanup.
- Delay distribution.
- Worker concurrency.
- Circuit breaker state.
- NEEDS_REVIEW/dead-letter count.

Log dùng task ID, object/generation ID, error code, attempt number và delay. Hạn chế ghi absolute path hoặc dữ liệu nhạy cảm. Không log toàn bộ stack trace mỗi lần retry nếu cùng một lỗi lặp lại; có thể log chi tiết lần đầu và tổng hợp định kỳ.

## 40. Dead-letter và operator review

Khi hết attempts/deadline hoặc lỗi không tự phục hồi, chuyển task sang NEEDS_REVIEW/DEAD_LETTER.

Record cần có:

- Task ID và operation ID.
- Object/generation ID.
- Root ID và relative path đã validate.
- Số lần thử.
- Error code cuối.
- Thời điểm lỗi gần nhất.
- Policy version.
- Bằng chứng identity.
- Hướng dẫn hành động.

Operator có thể kiểm tra permission, handle, reader lease hoặc filesystem health rồi retry thủ công. Không xóa dead-letter task chỉ để làm queue sạch; giữ audit trail và trạng thái unresolved.

## 41. Shutdown và restart

Khi ứng dụng shutdown:

- Ngừng nhận cleanup task mới nếu cần.
- Không schedule thêm attempt sau khi executor đóng.
- Chờ attempt đang chạy trong giới hạn shutdown timeout.
- Lưu trạng thái task trước khi trả worker.
- Để task chưa xử lý ở durable queue.
- Đóng channel và lock theo đúng thứ tự.

Khi startup:

- Scan durable queue theo batch.
- Validate checksum/schema/path.
- Reconcile task ATTEMPTING.
- Phát hiện target đã vắng mặt.
- Phục hồi notBefore/deadline.
- Dispatch theo concurrency/rate limit.
- Không chạy toàn bộ backlog cùng lúc.

## 42. Thứ tự khóa và tránh deadlock

Cleanup có thể cần metadata lock, generation lock và OS FileLock. Định nghĩa một thứ tự thống nhất, ví dụ:

1. JVM coordinator lock.
2. Store metadata lock.
3. Generation ownership/lease.
4. OS FileLock nếu protocol yêu cầu.
5. Thực hiện rename hoặc delete.
6. Ghi task result.
7. Nhả lock theo thứ tự ngược.

Không giữ lock toàn store trong lúc chờ backoff. Giữ lock chỉ trong một attempt cần thiết; giữa hai lần retry phải nhả để writer/reader và cleanup task khác tiếp tục.

Nếu deleteTree mất nhiều thời gian, cân nhắc claim generation bằng state bền vững rồi thực hiện trên vùng trash độc quyền, tránh giữ global lock trong toàn bộ traversal.

## 43. Phân biệt lỗi delete với lỗi durability

Files.deleteIfExists thành công nghĩa là provider đã thực hiện thao tác theo semantics của nó. Điều đó không tự chứng minh directory metadata đã bền vững sau mất điện trên mọi filesystem.

Nếu yêu cầu crash durability:

- Ghi intent/task trước thao tác.
- Thực hiện delete/rename.
- Đồng bộ metadata directory nếu nền tảng/provider hỗ trợ và protocol yêu cầu.
- Ghi completion marker theo thứ tự đã định.
- Test power-loss/process-crash scenarios trên filesystem đích.

Java NIO không cung cấp một cách portable thống nhất để force directory entry trên mọi provider. Không tuyên bố durability mạnh hơn khả năng đã kiểm thử.

## 44. Test retry bằng fault injection

Không chỉ test một lần delete thành công. Cần mô phỏng lỗi và crash:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Target đã vắng mặt | COMPLETE idempotent |
| Delete thành công, crash trước DONE | Retry thấy absent và COMPLETE |
| Lỗi transient lần đầu | Lập lịch với backoff+jitter |
| Lỗi permanent | NEEDS_REVIEW, không retry vô hạn |
| Hết maxAttempts | DEAD_LETTER |
| Deadline hết | NEEDS_REVIEW |
| Directory còn child | Cleanup child hoặc báo partial |
| Writer tạo file mới | RETIRING/lock ngăn race |
| Path bị thay generation | Identity mismatch, không xóa |
| Symlink trỏ ra ngoài root | Chỉ xóa link hoặc reject theo policy |
| Hai worker claim cùng task | Một owner hợp lệ |
| Restart khi ATTEMPTING | Reconcile trước khi retry |
| Queue metadata hỏng | Quarantine, không đoán path |
| Filesystem unavailable | Circuit breaker/backpressure |
| Shutdown giữa delay | Task còn trong durable queue |
| Rename sang trash rồi crash | Recovery nhận ra source/trash state |

Test Windows sharing violation, POSIX open/unlink semantics và network filesystem riêng nếu các môi trường đó được hỗ trợ.

## 45. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Retry mọi IOException | Vòng lặp vô hạn, che lỗi cấu hình | Classify rõ và bounded retry |
| Retry ngay lập tức | Thundering herd và metadata load | Exponential backoff+jitter |
| Sleep trong worker | Cạn thread pool | Scheduler và bounded executor |
| Chỉ lưu retry trong memory | Mất task khi restart | Durable queue |
| Đánh dấu DONE trước delete | File bị bỏ sót | Intent trước, completion sau |
| Xóa theo path tái sử dụng | Xóa nhầm object mới | Generation-specific path |
| Chỉ dựa vào mtime | Xóa file còn được tham chiếu | Lease/reference lifecycle |
| Recursive delete trên active dir | Xóa dữ liệu mới hoặc race | Tombstone, stop writers, trash |
| Follow symbolic links | Xóa ngoài root | Không FOLLOW_LINKS và root confinement |
| Giữ global lock trong backoff | Chặn toàn store | Nhả lock giữa các attempt |
| AccessDenied luôn retry | Không xử lý permission bug | Operator review/provider adapter |
| Bỏ qua partial failure | Báo DELETED sai | Report partial và giữ task |
| Xóa dead-letter | Mất audit và unresolved work | Giữ trạng thái review |
| Gọi delete là secure erase | Cam kết sai về dữ liệu vật lý | Nêu rõ semantics và retention |

## 46. Quy trình triển khai

Khi xây dựng cleanup có retry:

1. Định nghĩa lifecycle state và điều kiện đủ để xóa.
2. Tombstone/retire object để ngăn writer mới.
3. Chờ reader, backup, migration và rollback reference kết thúc.
4. Tạo task DELETE_PENDING bền vững với object/generation identity.
5. Validate root-relative path và symlink policy.
6. Thực hiện một delete attempt idempotent.
7. Phân loại lỗi bằng exception/provider adapter.
8. Với lỗi transient đã nhận diện, tính exponential backoff+jitter.
9. Kiểm tra maxAttempts, deadline và retry budget.
10. Persist notBefore/attempt state trước khi kết thúc worker.
11. Dispatch qua scheduler và bounded worker pool.
12. Reconcile ATTEMPTING tasks sau restart.
13. Chuyển task hết budget sang NEEDS_REVIEW/DEAD_LETTER.
14. Theo dõi queue age, error rate, retry và circuit breaker.
15. Chỉ đánh dấu DELETED sau khi target đã vắng mặt và identity được xác minh.

## Checklist thiết kế

Trước khi bật cleanup tự động, hãy xác nhận:

- File đã hết mọi manifest/reference/reader lease chưa?
- Có tombstone hoặc retirement state ngăn write mới không?
- Path có generation/object ID bất biến không?
- Task có root ID và relative path đã validate không?
- Symlink và TOCTOU có được xử lý không?
- Delete operation có idempotent không?
- NoSuchFile có được phân biệt với path/identity mismatch không?
- AccessDenied và DirectoryNotEmpty có policy riêng không?
- Chỉ lỗi transient đã nhận diện mới được retry không?
- Backoff có exponential cap và jitter không?
- Có maxAttempts, deadline và retry budget không?
- Scheduler/worker có bounded concurrency không?
- Retry task có được lưu bền vững không?
- Crash sau delete trước DONE có thể reconcile không?
- Nhiều process có claim/lease task an toàn không?
- Có dead-letter và operator review không?
- Cleanup có nhả lock trong lúc backoff không?
- Có metrics và alert cho queue age/error rate không?
- Có test trên OS/filesystem production và fault injection không?

## Kết luận

Xử lý lỗi xóa đáng tin cậy bắt đầu từ lifecycle rõ ràng: object phải được retire, tombstone và hết mọi reference trước khi physical delete. Retry chỉ an toàn khi operation idempotent, path gắn với generation/object identity và không thể bị tái sử dụng cho dữ liệu mới.

Phân loại lỗi trước khi retry. Dùng exponential backoff có jitter, max attempts, deadline, retry budget và bounded concurrency để cleanup không gây tải dây chuyền. Với công việc phải sống qua restart, lưu task bền vững và reconcile trạng thái ATTEMPTING vì delete có thể đã thành công trước khi process crash.

Một hệ thống tốt có thể nói rõ file nào đã xóa, file nào đã vắng mặt, task nào đang chờ, task nào cần operator xử lý và vì sao. Khi cleanup có state machine, durable queue, identity guard và fault-injection tests, việc dọn dẹp trở thành một phần có thể quan sát và phục hồi của storage lifecycle.

