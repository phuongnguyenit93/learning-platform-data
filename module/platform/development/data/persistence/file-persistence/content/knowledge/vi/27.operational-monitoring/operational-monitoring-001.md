# Ghi nhật ký theo thao tác, khóa dữ liệu và thế hệ lưu trữ

Một file store có thể gặp lỗi dù từng lời gọi đọc hoặc ghi đều trả về thành công: writer chờ khóa quá lâu, process khác giữ lock cũ, generation mới được tạo nhưng chưa publish, manifest trỏ đến segment không còn tồn tại, hoặc garbage collector xóa dữ liệu khi reader vẫn đang sử dụng. Khi chỉ ghi log chung như “write failed” hay “lock acquired”, người vận hành khó xác định thao tác nào bị ảnh hưởng, dữ liệu thuộc generation nào và process nào đang giữ tài nguyên.

Theo dõi vận hành cần nối ba góc nhìn: **thao tác dữ liệu**, **vòng đời khóa** và **vòng đời generation**. Mỗi thao tác quan trọng có operation ID; log ghi trạng thái bắt đầu, kết quả, thời gian và đối tượng liên quan. Lock event ghi resource, mode, thời gian chờ/giữ, owner và fencing epoch. Generation event ghi source/target, manifest, sequence, validation, publish, retire và reclaim. Khi ghép các sự kiện này, ta có thể lần theo một commit hoặc sự cố từ request đến file cụ thể mà không cần ghi payload nhạy cảm.

## Vì sao cần log theo thao tác?

Một request cập nhật record có thể đi qua nhiều bước:

1. Xác thực quyền truy cập store.
2. Lấy lock cho partition hoặc file.
3. Đọc generation hiện hành.
4. Append record vào segment.
5. Force dữ liệu.
6. Cập nhật index hoặc checkpoint.
7. Publish manifest/generation mới.
8. Nhả lock và trả kết quả.

Nếu chỉ ghi một log “update thành công”, khi recovery phát hiện sequence bị thiếu sẽ không biết bước nào đã hoàn tất. Nếu log riêng từng syscall, lượng log có thể quá lớn và không thể hiểu theo ngữ nghĩa nghiệp vụ.

Hãy ghi theo **ranh giới thao tác có ý nghĩa**: bắt đầu một append batch, commit một transaction, mở một generation, lấy/nhả lock, publish manifest hoặc chạy recovery. Các lần read/write nhỏ bên trong một buffer thường không cần log riêng; chúng được quan sát qua metric và trace khi cần.

## Ba lớp quan sát

| Lớp | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| Operation log | Thao tác nào đã chạy, trên store/generation nào, kết quả ra sao? | record.append.completed, snapshot.restore.failed |
| Lock log | Ai chờ hoặc giữ khóa nào, trong bao lâu? | storage.lock.wait_started, storage.lock.acquired, storage.lock.timeout |
| Generation log | Generation nào được tạo, xác minh, publish, retire hoặc reclaim? | generation.created, generation.published, generation.reclaimed |

Ba lớp cần dùng chung các định danh như storeId, operationId, generationId, lockResourceId và epoch để ghép sự kiện. Metrics tổng hợp cho biết xu hướng; logs giải thích từng trường hợp; traces nối các bước qua nhiều thành phần.

## Thiết kế schema log có cấu trúc

Ưu tiên log dạng JSON hoặc structured logging thay vì ghép chuỗi tự do. Mỗi event nên có các field ổn định:

| Field | Ý nghĩa |
|---|---|
| timestamp | Thời điểm event theo UTC |
| level | INFO, WARN, ERROR |
| event | Tên event ổn định, có thể dùng làm bộ lọc |
| service | Tên service |
| instanceId | ID instance/process đang chạy |
| processId | PID nếu hữu ích trong môi trường triển khai |
| storeId | Định danh kho dữ liệu |
| operationId | ID cho một thao tác logic |
| traceId / requestId | Liên kết với request hoặc trace bên ngoài |
| operation | Loại thao tác: read, append, commit, recover, backup |
| resourceId | ID logic của file, partition hoặc lock; tránh raw path |
| generationId | Generation được đọc hoặc tạo |
| sourceGeneration / targetGeneration | Nguồn và đích của migration/snapshot |
| sequence / offset | Vị trí logic hoặc byte offset liên quan |
| lockMode / lockOwner | Mode và chủ thể giữ khóa |
| epoch / fencingToken | Token ngăn owner cũ tiếp tục ghi |
| durationMs | Thời gian thao tác hoặc chờ |
| bytes / recordCount | Khối lượng đã xử lý |
| outcome | SUCCESS, FAILED, TIMEOUT, UNKNOWN |
| errorCode / exceptionType | Mã lỗi ổn định và loại exception |

Không phải event nào cũng cần mọi field. Dùng schema thống nhất, bỏ field không áp dụng thay vì điền giá trị giả. Timestamp dùng để đọc timeline; duration nên đo bằng monotonic clock như System.nanoTime() để không bị ảnh hưởng bởi chỉnh đồng hồ hệ thống.

Ví dụ một operation log:

~~~json
{
  "timestamp": "2026-12-09T04:20:31.412Z",
  "level": "INFO",
  "event": "record.append.completed",
  "service": "file-persistence",
  "instanceId": "node-03",
  "storeId": "orders",
  "operationId": "op-7f82",
  "traceId": "tr-93ab",
  "generationId": "gen-018",
  "segmentId": "seg-0042",
  "firstSequence": 88210,
  "lastSequence": 88217,
  "recordCount": 8,
  "bytes": 6144,
  "force": true,
  "durationMs": 4.8,
  "outcome": "SUCCESS"
}
~~~

Event nên là tên ổn định để dashboard và alert không phụ thuộc câu văn. Không đưa operationId, recordId hoặc path duy nhất thành label của metric vì cardinality sẽ tăng không giới hạn; các giá trị này phù hợp trong log.

## Log bắt đầu, kết thúc và lỗi

Với thao tác kéo dài hoặc có nhiều bước, ghi event bắt đầu và event kết thúc có cùng operation ID:

~~~text
storage.operation.started operationId=op-7f82 operation=append storeId=orders
storage.operation.completed operationId=op-7f82 outcome=SUCCESS durationMs=4.8 bytes=6144
~~~

Khi lỗi:

~~~text
storage.operation.failed operationId=op-7f82 outcome=FAILED errorCode=DISK_FULL exceptionType=IOException
~~~

Event bắt đầu giúp phát hiện thao tác bị treo nếu không có event kết thúc. Event kết thúc ghi duration và kết quả. Với thao tác rất ngắn và tần suất cao, có thể chỉ ghi lỗi hoặc log theo sampling có kiểm soát; nhưng các commit, recovery, lock timeout và generation publish nên có audit trail đầy đủ.

Không ghi event completed trước khi điều kiện thành công thực sự được thỏa mãn. Ví dụ append có durability contract yêu cầu force thì chỉ log commit thành công sau force và checkpoint cần thiết. Nếu atomic move đã xảy ra nhưng directory sync hoặc phản hồi bị lỗi, ghi outcome=UNKNOWN hoặc event publish.outcome_unknown, rồi reconcile manifest/CURRENT; không đoán thành công hay thất bại.

## Ví dụ Java: wrapper log theo operation ID

Ví dụ dùng SLF4J. Trong production, cấu hình backend để xuất các cặp key-value thành JSON. Wrapper đo thời lượng bằng nanoTime và giữ nguyên exception để caller quyết định retry hoặc báo lỗi.

Các ví dụ SLF4J bên dưới đặt cặp key-value trong message để dễ đọc trong tài liệu. Backend không tự động biến mọi chuỗi có dạng key=value thành field JSON. Với SLF4J 2.x, có thể ghi field có cấu trúc trực tiếp:

~~~java
log.atInfo()
    .addKeyValue("event", "storage.operation.started")
    .addKeyValue("operationId", operationId)
    .addKeyValue("storeId", storeId)
    .addKeyValue("generationId", generationId)
    .log("Storage operation started");
~~~

Nếu dùng phiên bản SLF4J cũ, hãy cấu hình encoder có khả năng parse format đã chọn hoặc dùng facade hỗ trợ structured logging. Test cần parse output JSON cuối cùng để chắc chắn event và key thực sự là field, không chỉ nằm trong message text.

~~~java
import java.util.UUID;
import java.util.concurrent.Callable;
import org.slf4j.Logger;

record OperationContext(
    String storeId,
    String operationId,
    String traceId,
    String generationId
) {
    static OperationContext create(
            String storeId, String traceId, String generationId) {
        return new OperationContext(
            storeId, UUID.randomUUID().toString(),
            traceId, generationId);
    }
}

final class OperationLogger {
    private OperationLogger() {}

    static <T> T execute(
            Logger log,
            OperationContext context,
            String operation,
            Callable<T> action) throws Exception {

        long started = System.nanoTime();
        log.info(
            "storage.operation.started operationId={} storeId={} traceId={} operation={} generationId={}",
            context.operationId(), context.storeId(), context.traceId(),
            operation, context.generationId());

        try {
            T result = action.call();
            long durationMs =
                (System.nanoTime() - started) / 1_000_000;
            log.info(
                "storage.operation.completed operationId={} storeId={} traceId={} operation={} generationId={} durationMs={} outcome=SUCCESS",
                context.operationId(), context.storeId(),
                context.traceId(), operation, context.generationId(),
                durationMs);
            return result;
        } catch (Exception failure) {
            long durationMs =
                (System.nanoTime() - started) / 1_000_000;
            log.error(
                "storage.operation.failed operationId={} storeId={} traceId={} operation={} generationId={} durationMs={} outcome=FAILED exceptionType={}",
                context.operationId(), context.storeId(),
                context.traceId(), operation, context.generationId(),
                durationMs, failure.getClass().getName(), failure);
            throw failure;
        }
    }
}
~~~

Wrapper trên là ví dụ tối giản. Nếu operation có nhiều outcome như conflict, timeout hoặc unknown, hãy dùng event riêng và mã kết quả rõ ràng. Với Error nghiêm trọng, policy có thể cần log ở tầng process handler; không nên bắt mọi Throwable rồi tiếp tục hoạt động.

Không tạo operation ID mới cho mỗi lần retry nếu muốn gom các lần thử vào cùng một request. Có thể giữ requestId ổn định và tạo attemptId riêng cho từng attempt. Khi đó dashboard có thể phân biệt một request thất bại sau ba lần retry với ba request độc lập.

## Theo dõi vòng đời khóa dữ liệu

Một lock event cần mô tả được resource, mode, owner và thời gian:

| Event | Khi ghi | Field quan trọng |
|---|---|---|
| storage.lock.wait_started | Bắt đầu chờ lock | lock ID, mode, operation ID |
| storage.lock.acquired | Đã lấy lock thành công | wait duration, owner, epoch |
| storage.lock.timeout | Hết deadline | wait duration, resource, mode |
| storage.lock.released | Đã nhả lock | hold duration, outcome |
| storage.lock.release_failed | Nhả lock lỗi | exception, owner, resource |
| storage.lock.owner_stale | Phát hiện owner/lease cũ | owner ID, last heartbeat, epoch |
| storage.lock.fencing_rejected | Token cũ bị từ chối | supplied/current epoch |

Đo riêng:

- **Wait time:** từ lúc bắt đầu yêu cầu đến lúc acquire thành công hoặc timeout.
- **Hold time:** từ lúc acquire thành công đến lúc release.
- **Contention:** số lần tryLock không thành công hoặc số waiter.
- **Timeout rate:** tỷ lệ request không lấy được lock trong deadline.

Wait time cao thường chỉ ra contention hoặc owner bị treo. Hold time cao có thể do critical section quá rộng, I/O chậm, force nằm trong lock hoặc code không nhả lock khi exception. Cần ghép lock event với operation ID để biết thao tác nào giữ khóa lâu.

Không ghi log mỗi lần polling tryLock. Ghi một event wait_started, một acquired/timeout và có thể một event cảnh báo khi vượt ngưỡng. Polling chi tiết phù hợp với metric hoặc trace sampling.

## Owner và fencing token

PID đơn lẻ không đủ xác định owner vì PID có thể được tái sử dụng. Một lock owner nên có:

- instanceId hoặc process boot ID duy nhất.
- PID và hostname/container ID để chẩn đoán.
- lockResourceId và mode.
- operationId đang giữ lock.
- acquiredAt, holdDurationMs.
- epoch hoặc fencing token tăng đơn điệu nếu protocol hỗ trợ.

Lease hết hạn không tự động chứng minh process cũ đã dừng. Một process bị pause có thể tiếp tục sau khi lease hết hạn. Fencing token giúp storage layer từ chối thao tác của owner có token thấp hơn token hiện hành. Log cần ghi token được cấp và token bị từ chối.

FileLock trong Java thường mang tính advisory và semantics phụ thuộc provider/FileStore. Tất cả process phải tuân thủ cùng protocol. Trong cùng JVM, các lock chồng lấn có thể gây OverlappingFileLockException; đừng diễn giải exception này như lock đã được acquire. Lock file phải có identity ổn định và không bị xóa/recreate khi process còn có thể đang giữ handle.

## Ví dụ Java: ghi log acquire và release FileLock

Ví dụ sau dùng lock file đã được provision sẵn, không tự tạo lại khi bị thiếu. Nó chờ bằng tryLock(), ghi một event khi acquire/timeout và đo hold duration khi release.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.slf4j.Logger;

final class LoggedFileLock implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;
    private final Logger log;
    private final String lockResourceId;
    private final String operationId;
    private final String ownerId;
    private final long fencingEpoch;
    private final long acquiredNanos;

    private LoggedFileLock(
            FileChannel channel,
            FileLock lock,
            Logger log,
            String lockResourceId,
            String operationId,
            String ownerId,
            long fencingEpoch,
            long acquiredNanos) {
        this.channel = channel;
        this.lock = lock;
        this.log = log;
        this.lockResourceId = lockResourceId;
        this.operationId = operationId;
        this.ownerId = ownerId;
        this.fencingEpoch = fencingEpoch;
        this.acquiredNanos = acquiredNanos;
    }

    static LoggedFileLock acquire(
            Path precreatedLockFile,
            String lockResourceId,
            String operationId,
            String ownerId,
            long fencingEpoch,
            Duration timeout,
            Logger log) throws IOException, InterruptedException {

        if (timeout == null || timeout.isNegative()) {
            throw new IllegalArgumentException("timeout không hợp lệ");
        }
        long started = System.nanoTime();
        long timeoutNanos;
        try {
            timeoutNanos = timeout.toNanos();
        } catch (ArithmeticException overflow) {
            timeoutNanos = Long.MAX_VALUE;
        }
        log.info(
            "storage.lock.wait_started lockResourceId={} operationId={} ownerId={} fencingEpoch={} mode=EXCLUSIVE",
            lockResourceId, operationId, ownerId, fencingEpoch);

        FileChannel channel = FileChannel.open(
            precreatedLockFile,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
        boolean transferred = false;
        try {
            while (true) {
                FileLock acquired = null;
                try {
                    acquired = channel.tryLock();
                } catch (OverlappingFileLockException busyInThisJvm) {
                    // Một thread/process trong cùng JVM đang giữ lock chồng lấn.
                }

                if (acquired != null) {
                    long now = System.nanoTime();
                    long waitMs = TimeUnit.NANOSECONDS.toMillis(now - started);
                    log.info(
                        "storage.lock.acquired lockResourceId={} operationId={} ownerId={} fencingEpoch={} mode=EXCLUSIVE waitMs={}",
                        lockResourceId, operationId, ownerId, fencingEpoch, waitMs);
                    transferred = true;
                    return new LoggedFileLock(
                        channel, acquired, log, lockResourceId,
                        operationId, ownerId, fencingEpoch, now);
                }

                long elapsed = System.nanoTime() - started;
                if (elapsed >= timeoutNanos) {
                    long waitMs =
                        TimeUnit.NANOSECONDS.toMillis(elapsed);
                    log.warn(
                        "storage.lock.timeout lockResourceId={} operationId={} ownerId={} fencingEpoch={} mode=EXCLUSIVE waitMs={}",
                        lockResourceId, operationId, ownerId, fencingEpoch, waitMs);
                    throw new IOException("Timed out acquiring file lock");
                }
                Thread.sleep(10);
            }
        } finally {
            if (!transferred) {
                channel.close();
            }
        }
    }

    @Override
    public void close() throws IOException {
        long holdMs =
            TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - acquiredNanos);
        try {
            lock.release();
            log.info(
                "storage.lock.released lockResourceId={} operationId={} ownerId={} fencingEpoch={} holdMs={} outcome=SUCCESS",
                lockResourceId, operationId, ownerId, fencingEpoch, holdMs);
        } catch (IOException failure) {
            log.error(
                "storage.lock.release_failed lockResourceId={} operationId={} ownerId={} fencingEpoch={} holdMs={}",
                lockResourceId, operationId, ownerId, fencingEpoch, holdMs, failure);
            throw failure;
        } finally {
            channel.close();
        }
    }
}
~~~

Ví dụ này chỉ minh họa exclusive lock trên provider hỗ trợ FileLock. Nếu thread bị interrupt trong lúc chờ, finally đóng channel và lock không được coi là đã acquire. Lock file phải được tạo và bảo vệ quyền truy cập trong bước khởi tạo store; nếu file không tồn tại, open thất bại và hệ thống nên báo lỗi cấu hình thay vì âm thầm tạo lock file mới.

fencingEpoch trong ví dụ phải được cấp bởi coordinator hoặc metadata bền vững có bộ đếm tăng đơn điệu. FileLock không tạo token này. Mọi thao tác ghi phải kiểm tra epoch hiện hành tại storage boundary; nếu chỉ log epoch mà không kiểm tra khi ghi, token không ngăn được owner cũ tiếp tục hoạt động.

Để nhiều reader trong cùng JVM dùng shared lock, có thể dùng một read/write lock nội bộ và một shared OS lock đại diện cho toàn bộ reader trong process. Không để mỗi thread cố lấy shared FileLock chồng lấn trên cùng file.

## Theo dõi vòng đời generation

Generation là ranh giới nhất quán quan trọng của file store. Các event nên phản ánh state transition, không chỉ ghi “đã tạo file”:

| Event | Thời điểm | Dữ liệu cần ghi |
|---|---|---|
| generation.create_started | Bắt đầu tạo generation | operation ID, source/target, reason |
| generation.created | Thư mục/manifest staging đã tạo | generation ID, parent, epoch |
| generation.validation_started | Bắt đầu kiểm tra | manifest digest, file count |
| generation.validation_failed | Checksum/schema/invariant sai | error code, file/sequence logic |
| generation.validated | Toàn bộ kiểm tra đạt | digest, bytes, record count |
| generation.publish_started | Chuẩn bị đổi CURRENT | old/new generation, transaction ID |
| generation.published | Pointer commit đã xác nhận | current generation, epoch, duration |
| generation.publish_outcome_unknown | Không xác định được kết quả bền vững | transaction ID, reason |
| generation.retired | Không còn active | retire epoch, retention deadline |
| generation.reclaimed | GC đã xóa an toàn | bytes/files, GC run ID |

Mọi event cần gắn storeId và generationId. Với publish, ghi cả sourceGeneration, targetGeneration, oldEpoch, newEpoch, manifestDigest và transactionId. Nhờ đó, khi startup reconcile sau crash có thể tìm đúng lần publish.

Ví dụ timeline:

~~~text
generation.create_started operationId=op-91 targetGeneration=gen-019
generation.created operationId=op-91 targetGeneration=gen-019 parent=gen-018
generation.validation_started operationId=op-91 targetGeneration=gen-019
generation.validated operationId=op-91 targetGeneration=gen-019 records=240018
generation.publish_started operationId=op-91 source=gen-018 target=gen-019 epoch=43
generation.published operationId=op-91 current=gen-019 epoch=44
generation.retired operationId=op-91 generation=gen-018 epoch=44
~~~

Nếu process crash sau atomic move nhưng trước event generation.published, startup đọc CURRENT và manifest. Nếu CURRENT đã trỏ target generation và transaction ID khớp, ghi event reconcile như generation.publish_reconciled; không chạy publish lần nữa như một transaction mới.

## Phân biệt state transition và progress log

State transition là các mốc ít xảy ra và cần được giữ đầy đủ. Progress log có thể xuất hiện nhiều lần trong một thao tác dài:

- bytes copied hoặc records processed.
- segment count scanned.
- checkpoint sequence.
- compaction input/output bytes.
- backup file count.

Không log mỗi record hoặc mỗi byte. Ghi progress theo batch, theo tỷ lệ phần trăm hoặc theo khoảng thời gian đủ lớn. Nếu thao tác có hàng triệu record, một event mỗi batch 10.000 record có thể đủ để theo dõi; con số thực tế cần chọn theo throughput và chi phí logging.

Progress event phải có operationId, generationId, lastCompletedSequence hoặc offset bền vững. Không dùng counter trong RAM làm bằng chứng commit. Nếu process restart, progress có thể được tái dựng từ journal/checkpoint và cần phân biệt observedProgress với durableCheckpoint.

## Metrics cần đi cùng logs

Logs giải thích một lần xảy ra; metrics cho biết vấn đề đang lan rộng hay chỉ là trường hợp riêng. Các metric hữu ích:

| Metric | Loại | Dùng để phát hiện |
|---|---|---|
| storage_operation_duration_seconds | Histogram | p50/p95/p99 của read/append/commit/recovery |
| storage_operation_errors_total | Counter | Tỷ lệ lỗi theo operation/error code |
| storage_bytes_read_total / storage_bytes_written_total | Counter | Lưu lượng I/O |
| storage_force_duration_seconds | Histogram | Force/fsync chậm |
| storage_lock_wait_seconds | Histogram | Lock contention |
| storage_lock_hold_seconds | Histogram | Critical section kéo dài |
| storage_lock_timeouts_total | Counter | Không lấy được lock |
| storage_locks_held | Gauge | Số lock đang giữ theo loại/resource class |
| storage_generation_active | Gauge | Generation active hiện tại |
| storage_generation_retired | Gauge | Số generation đang chờ reclaim |
| storage_generation_publish_total | Counter | Số lần publish thành công/thất bại |
| storage_gc_backlog_bytes | Gauge | Dung lượng đang chờ thu hồi |
| storage_recovery_duration_seconds | Histogram | Thời gian recovery |

Metric label nên có cardinality thấp như operation, outcome, lock_mode, error_code, store_class. Không dùng operation ID, trace ID, raw filename hoặc generation ID làm label Prometheus; chúng tạo quá nhiều time series. Các ID chi tiết nằm trong log.

## Alert theo triệu chứng và ngưỡng

Ví dụ alert cần điều chỉnh theo SLO:

- p99 commit latency vượt ngưỡng trong nhiều cửa sổ liên tiếp.
- Lock wait p95 tăng hoặc lock timeout xuất hiện liên tục.
- Một lock được giữ quá lâu so với giới hạn critical section.
- Generation ở trạng thái PUBLISH_OUTCOME_UNKNOWN chưa được reconcile.
- Generation staging tồn tại lâu nhưng không có progress.
- Số generation retired hoặc GC backlog bytes tăng liên tục.
- Recovery duration vượt RTO.
- Force latency tăng đột biến hoặc I/O error xuất hiện.
- Không có backup/manifest verification thành công trong khoảng thời gian policy.

Alert nên chứa store ID hoặc nhóm store, event/error code, dashboard link và operation ID mẫu nếu có. Tránh alert theo một log đơn lẻ không có ngưỡng hoặc điều kiện lặp, vì sẽ tạo noise.

## Bảo vệ dữ liệu nhạy cảm trong log

Log vận hành không nên trở thành bản sao thứ hai của dữ liệu nghiệp vụ:

- Không ghi payload, record body, secret, token, password hoặc encryption key.
- Không ghi raw path chứa username, tenant name hoặc thông tin cá nhân nếu không cần.
- Dùng ID nội bộ hoặc hash/pseudonym có key khi cần liên kết đối tượng.
- Escape ký tự điều khiển để tránh log injection.
- Giới hạn độ dài field và exception message.
- Phân quyền đọc log, mã hóa log khi truyền/lưu và đặt retention.
- Tách audit log khỏi diagnostic log nếu yêu cầu pháp lý hoặc chống sửa đổi khác nhau.

Nếu cần audit-grade evidence, lưu audit event ở nơi có quyền ghi riêng, append-only/immutable và có kiểm tra integrity. Log framework bất đồng bộ có thể mất event khi process crash; không dùng nó thay WAL, journal hoặc commit record. Dữ liệu cần thiết để recovery phải nằm trong format bền vững của store, còn log vận hành hỗ trợ quan sát và điều tra.

## Sampling, rotation và độ bền của log

Không phải mọi operation đều cần log đầy đủ ở INFO:

- Commit, publish generation, lock timeout, recovery failure và integrity error: ghi đầy đủ.
- Read thành công tần suất cao: dùng metric, trace sampling hoặc DEBUG có kiểm soát.
- Progress dài: log theo batch hoặc interval.
- Repeated error: rate limit nhưng vẫn tăng counter và giữ mẫu đại diện.

Rotation log cần có giới hạn dung lượng, số file và retention. Nếu log được dùng làm audit trail, rotation phải bảo toàn thứ tự và không xóa event trước khi chuyển sang kho lưu trữ. Khi disk gần đầy, log không được làm cạn dung lượng dành cho data file, WAL hoặc manifest. Có thể dùng partition/quota riêng cho log và có policy ưu tiên giữ error/audit event.

## Truy vấn log để chẩn đoán

### Một operation chậm

Lọc theo operationId hoặc traceId, ghép:

1. operation.started.
2. lock.wait_started/acquired.
3. append/read/force/checkpoint.
4. generation publish nếu có.
5. lock.released.
6. operation.completed/failed.

Nếu wait time cao nhưng hold time thấp, vấn đề là contention trước critical section. Nếu wait thấp nhưng hold cao, kiểm tra I/O, force hoặc code bên trong lock.

### Lock bị giữ lâu

Tìm lockResourceId, ownerId, operationId và acquiredAt. Đối chiếu với process heartbeat và operation log. Không tự xóa lock file chỉ vì owner không còn heartbeat; cần xác minh process đã dừng hoặc fencing token cũ không còn được chấp nhận.

### Generation publish không rõ kết quả

Lọc theo transactionId và source/target generation. Đọc manifest/CURRENT để reconcile. Nếu CURRENT đã trỏ target và manifest hợp lệ, ghi publish_reconciled. Nếu vẫn trỏ source, có thể tiếp tục publish sau khi xác minh staging. Nếu pointer hoặc manifest mâu thuẫn, chuyển read-only/repair.

### GC backlog tăng

Đối chiếu generation.retired, reader lease, backup retention, migration pin và lock wait. Candidate bị pin lâu có thể là reader rò rỉ, backup job treo hoặc grace period quá dài. Không giảm grace period chỉ để làm dashboard đẹp hơn nếu chưa chứng minh reader cũ đã kết thúc.

## Ví dụ log theo generation

Một generation build/validate/publish nên dùng cùng operation ID và transaction ID:

~~~java
import org.slf4j.Logger;

final class GenerationEvents {
    static void publishStarted(
            Logger log,
            String operationId,
            String transactionId,
            String storeId,
            String sourceGeneration,
            String targetGeneration,
            long oldEpoch) {
        log.info(
            "generation.publish_started operationId={} transactionId={} storeId={} sourceGeneration={} targetGeneration={} oldEpoch={}",
            operationId, transactionId, storeId,
            sourceGeneration, targetGeneration, oldEpoch);
    }

    static void publishCompleted(
            Logger log,
            String operationId,
            String transactionId,
            String storeId,
            String targetGeneration,
            long newEpoch,
            String manifestDigest,
            long durationMs) {
        log.info(
            "generation.published operationId={} transactionId={} storeId={} targetGeneration={} newEpoch={} manifestDigest={} durationMs={} outcome=SUCCESS",
            operationId, transactionId, storeId, targetGeneration,
            newEpoch, manifestDigest, durationMs);
    }

    static void publishUnknown(
            Logger log,
            String operationId,
            String transactionId,
            String storeId,
            String sourceGeneration,
            String targetGeneration,
            String reason) {
        log.error(
            "generation.publish_outcome_unknown operationId={} transactionId={} storeId={} sourceGeneration={} targetGeneration={} reason={}",
            operationId, transactionId, storeId,
            sourceGeneration, targetGeneration, reason);
    }

    private GenerationEvents() {}
}
~~~

publishCompleted chỉ được gọi sau khi pointer/manifest commit đã được xác nhận theo durability contract. Nếu atomic move đã xảy ra nhưng directory sync hoặc kết quả I/O không xác định, gọi publishUnknown, giữ transaction ID và reconcile khi khởi động lại. Không log manifest digest nếu digest có thể tiết lộ dữ liệu; thông thường digest metadata không nhạy cảm nhưng vẫn cần policy rõ.

## Kiểm thử observability

Log cũng cần được kiểm thử như một phần contract vận hành:

1. Mỗi operation thành công có started/completed cùng operation ID.
2. Operation lỗi có failed event và error code ổn định.
3. Lock wait có acquired hoặc timeout; không có acquired event trước khi lấy được lock.
4. Lock release ghi hold duration và outcome.
5. Generation publish ghi source, target, transaction ID và epoch.
6. Publish outcome unknown được reconcile sau restart.
7. GC/retire event có generation ID và GC run ID.
8. Retry có attempt ID riêng nhưng giữ request/correlation ID gốc.
9. Log không chứa payload, secret hoặc raw path bị cấm.
10. Sampling không loại bỏ integrity error, lock timeout hoặc publish failure.
11. Rotation không xóa audit event chưa được lưu trữ.
12. Khi log sink unavailable, hành vi fallback được xác định và không làm hỏng commit protocol.

Có thể dùng test appender để xác minh event name và key fields. Với JSON encoder, parse JSON trong test thay vì so sánh nguyên văn chuỗi có thứ tự field thay đổi. Kiểm tra log failure không được biến một commit đã thành công thành rollback giả; logging là quan sát, còn commit protocol quyết định trạng thái dữ liệu.

## Quy trình vận hành khi có sự cố

1. **Xác định store và thời điểm:** lấy store ID, instance ID, trace/operation ID.
2. **Lần theo operation:** ghép started, lock, I/O, force, generation và kết quả.
3. **Kiểm tra lock:** owner, mode, wait/hold duration và fencing epoch.
4. **Kiểm tra generation:** CURRENT, manifest digest, source/target và publish outcome.
5. **Đối chiếu durable state:** journal, checkpoint và file metadata; không chỉ dựa vào log.
6. **Chọn hành động:** retry idempotent, reconcile, recovery hoặc read-only/repair.
7. **Ghi kết quả:** error code, thời gian khôi phục và root cause đã xác minh.
8. **Theo dõi sau sửa:** p99, lock contention, generation backlog và integrity metrics trở lại bình thường.

## Checklist triển khai

- [ ] Mỗi thao tác quan trọng có operation ID và event name ổn định.
- [ ] Started/completed/failed có thể ghép theo operation ID.
- [ ] Log ghi store, generation, sequence/offset và transaction khi phù hợp.
- [ ] Lock wait, acquire, timeout và release có duration.
- [ ] Owner có instance ID và fencing epoch khi protocol hỗ trợ.
- [ ] Generation create, validate, publish, retire và reclaim có event.
- [ ] Publish outcome unknown có quy trình reconcile.
- [ ] Metrics có histogram cho latency và lock wait/hold.
- [ ] Metric labels có cardinality thấp.
- [ ] Payload, secret, key và raw path nhạy cảm không xuất hiện trong log.
- [ ] Log rotation không làm cạn dung lượng data store.
- [ ] Audit log được bảo vệ riêng nếu cần bằng chứng chống sửa đổi.
- [ ] Test xác minh event và correlation trong success, failure, timeout và crash.

## Kết luận

Theo dõi vận hành file store hiệu quả cần liên kết operation log, lock lifecycle và generation lifecycle bằng các ID ổn định. Ghi event ở ranh giới có ý nghĩa, đo riêng lock wait/hold và operation duration, lưu source/target generation cùng transaction/epoch khi publish. Dùng metrics để phát hiện xu hướng, logs để điều tra từng thao tác và traces để nối request qua các bước. Không ghi payload hoặc secret, không coi log framework là WAL và không kết luận commit chỉ từ một event. Khi publish outcome không rõ, đối chiếu CURRENT, manifest và journal trước khi retry; khi lock hoặc generation có trạng thái mâu thuẫn, ưu tiên giữ dữ liệu và chuyển sang reconcile/repair.
