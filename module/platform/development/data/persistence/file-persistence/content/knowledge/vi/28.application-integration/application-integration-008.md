# Chuyển lỗi lưu trữ thành kết quả nghiệp vụ có thể xử lý

Ứng dụng dùng file để lưu dữ liệu thường gọi Path, Files, FileChannel hoặc một storage adapter. Các API này trả về IOException và những exception con mô tả sự cố ở tầng filesystem. Người dùng và nghiệp vụ lại cần câu trả lời khác: tài liệu đã lưu chưa, khóa có bị trùng không, tài nguyên có tồn tại không, yêu cầu có thể thử lại không, hay dữ liệu đang cần phục hồi?

Nếu để IOException đi xuyên qua mọi tầng, mỗi controller và use case sẽ tự đoán ý nghĩa của lỗi. Cùng một NoSuchFileException có thể bị trả thành 404 dù thực tế thư mục storage đã bị xóa; AccessDeniedException có thể bị hiểu nhầm là người dùng không có quyền; còn lỗi sau khi rename có thể khiến ứng dụng báo thất bại dù dữ liệu đã được publish. Những cách xử lý này làm API thiếu ổn định và có thể gây ghi trùng hoặc mất dữ liệu.

Giải pháp là đặt một ranh giới rõ giữa application/domain và file persistence adapter. Adapter chuyển lỗi filesystem thành một tập lỗi kỹ thuật có ngữ nghĩa ổn định. Use case tiếp tục chuyển các lỗi đó thành kết quả nghiệp vụ phù hợp với từng thao tác. Bài học này trình bày cách thiết kế ranh giới đó, phân loại lỗi, quyết định retry, xử lý kết quả ghi không xác định, ánh xạ sang API, ghi log và kiểm thử.

## 1. Tách lỗi filesystem khỏi kết quả nghiệp vụ

Một lỗi kỹ thuật không tự mang ý nghĩa nghiệp vụ. Ý nghĩa phụ thuộc vào thao tác đang thực hiện, object được truy cập, invariant và trạng thái commit.

Ví dụ:

| Lỗi kỹ thuật | Ngữ cảnh | Ý nghĩa có thể có |
|---|---|---|
| NoSuchFileException | Đọc object theo key hợp lệ | Object không tồn tại |
| NoSuchFileException | Mở storage root hoặc manifest bắt buộc | Storage bị cấu hình sai hoặc thiếu dữ liệu |
| FileAlreadyExistsException | Tạo object với create-if-absent | Xung đột key |
| FileAlreadyExistsException | Tạo temp file có tên ngẫu nhiên | Va chạm tên; có thể sinh tên khác |
| AccessDeniedException | Đọc object trong storage | Lỗi quyền của process/service |
| AccessDeniedException | Người dùng không được phép truy cập object | Phải được quyết định bởi authorization layer |
| IOException sau atomic move | Ghi object mới | Có thể chưa commit hoặc đã publish nhưng chưa xác nhận durability |
| FileLock không lấy được | Cập nhật object đang được khóa | Busy/conflict hoặc retry sau |

Vì vậy không nên viết một hàm toàn cục kiểu IOException luôn trở thành 500 hoặc mọi NoSuchFileException luôn trở thành 404. Cần biết operation và invariant trước khi chuyển lỗi.

## 2. Kiến trúc port và adapter

Application layer định nghĩa khả năng lưu trữ cần dùng. Infrastructure layer hiện thực bằng Java NIO:

~~~text
HTTP / CLI / Message Consumer
             |
             v
       Application Use Case
             |
             v
       Storage Port
             |
             v
    File Persistence Adapter
       Path / Files / Channel
             |
             v
        Filesystem
~~~

Use case không cần biết tên exception của provider, separator của hệ điều hành, đường dẫn vật lý hoặc cách ghi temp file. Adapter chịu trách nhiệm:

- Ánh xạ storage key thành Path dưới root được cấu hình.
- Thực hiện đọc, ghi, xóa, lock và kiểm tra integrity.
- Áp dụng atomic replacement và durability policy.
- Bắt lỗi từ Java NIO tại đúng ranh giới.
- Chuyển lỗi thành kết quả kỹ thuật có kiểu và có ngữ cảnh.

Application layer quyết định lỗi đó có nghĩa gì đối với use case, có được retry không và trả response nào.

## 3. Định nghĩa storage port theo hành vi

Không để port lộ Path hoặc IOException. Dùng key logic và kiểu kết quả:

~~~java
import java.util.Objects;

record DocumentKey(String value) {
    DocumentKey {
        if (value == null || !value.matches("[a-zA-Z0-9_-]{1,80}")) {
            throw new IllegalArgumentException("Invalid document key");
        }
    }
}

record Document(byte[] content, long revision) {
    Document {
        content = Objects.requireNonNull(content).clone();
        if (revision < 0) {
            throw new IllegalArgumentException("Invalid revision");
        }
    }

    @Override
    public byte[] content() {
        return content.clone();
    }
}

interface DocumentStore {
    ReadResult read(DocumentKey key);
    WriteResult create(DocumentKey key, Document document,
                       String idempotencyKey);
    WriteResult replace(DocumentKey key, long expectedRevision,
                        Document document, String idempotencyKey);
    DeleteResult delete(DocumentKey key, long expectedRevision,
                        String idempotencyKey);
}
~~~

Đoạn interface minh họa hợp đồng ở application boundary. Trong dự án thực tế, chọn kiểu đồng bộ hoặc bất đồng bộ theo use case; không cần khai báo IOException nếu adapter đã chuyển lỗi thành kết quả được định nghĩa.

DocumentKey chỉ là ví dụ value object. Quy tắc key phải phù hợp với domain và không cho người gọi truyền path tùy ý.

## 4. Kết quả có kiểu thay cho chuỗi thông báo

Kết quả nên mô tả các trạng thái mà use case có thể xử lý. Với Java 17 trở lên, sealed interface và record giúp thể hiện tập trạng thái:

~~~java
sealed interface ReadResult
        permits Found, NotFound, ReadTemporarilyUnavailable,
                DataCorrupted, ReadIncompatible {}

record Found(Document document) implements ReadResult {}
record NotFound() implements ReadResult {}
record ReadTemporarilyUnavailable(String incidentCode)
        implements ReadResult {}
record DataCorrupted(String incidentCode) implements ReadResult {}
record ReadIncompatible(String incidentCode) implements ReadResult {}

sealed interface DeleteResult
        permits Deleted, AlreadyDeleted, DeleteConflict,
                DeleteTemporarilyUnavailable, DeleteOutcomeUnknown {}

record Deleted(long revision) implements DeleteResult {}
record AlreadyDeleted(long revision) implements DeleteResult {}
record DeleteConflict(long currentRevision) implements DeleteResult {}
record DeleteTemporarilyUnavailable(String incidentCode)
        implements DeleteResult {}
record DeleteOutcomeUnknown(String operationId) implements DeleteResult {}

sealed interface WriteResult
        permits Stored, AlreadyStored, WriteConflict,
                QuotaExceeded, WriteTemporarilyUnavailable,
                WriteOutcomeUnknown, WriteRejected {}

record Stored(long revision) implements WriteResult {}
record AlreadyStored(long revision) implements WriteResult {}
record WriteConflict(long currentRevision) implements WriteResult {}
record QuotaExceeded(String incidentCode) implements WriteResult {}
record WriteTemporarilyUnavailable(String incidentCode)
        implements WriteResult {}
record WriteOutcomeUnknown(String operationId) implements WriteResult {}
record WriteRejected(String reasonCode) implements WriteResult {}
~~~

Không nhất thiết mọi ứng dụng đều cần nhiều loại kết quả như ví dụ. Chọn các trạng thái thật sự có hành vi khác nhau. Nếu hai trạng thái luôn được xử lý giống nhau, có thể gộp chúng.

Kết quả có kiểu tốt hơn một chuỗi như "disk error" vì compiler và test có thể kiểm tra từng nhánh. Không đưa exception message, absolute path hoặc tên volume vào mã lỗi công khai.

## 5. Phân biệt lỗi nghiệp vụ và lỗi vận hành

Các nhóm thường gặp:

| Nhóm | Ví dụ | Chủ thể quyết định |
|---|---|---|
| Input/domain invalid | Key sai format, revision âm | Domain/application |
| Not found | Object hợp lệ nhưng không tồn tại | Use case |
| Conflict | Object đã tồn tại, revision thay đổi | Use case/concurrency policy |
| Capacity/quota | Tenant vượt quota được cấp | Quota policy |
| Storage unavailable | Volume mất kết nối, I/O tạm thời | Resilience/operations |
| Storage misconfigured | Root không tồn tại, process thiếu quyền | Deployment/operations |
| Integrity failure | Checksum sai, record hỏng | Recovery/security policy |
| Format incompatible | Schema hoặc codec chưa hỗ trợ | Version/migration policy |
| Outcome unknown | Không biết write đã publish hay chưa | Reconciliation/idempotency |

Không ánh xạ lỗi cấu hình filesystem thành lỗi quyền của người dùng. Authorization trả lời người dùng có được phép làm việc với object hay không; AccessDeniedException thường nói process không được OS cho phép truy cập path.

## 6. Tạo taxonomy lỗi kỹ thuật ổn định

Adapter có thể chuyển exception thành một kiểu StorageFault nội bộ:

~~~java
enum StorageFaultKind {
    OBJECT_MISSING,
    ALREADY_EXISTS,
    PROCESS_PERMISSION,
    CAPACITY_UNAVAILABLE,
    STORE_MISCONFIGURED,
    LOCK_BUSY,
    CAPABILITY_UNSUPPORTED,
    DATA_INTEGRITY,
    FORMAT_INCOMPATIBLE,
    IO_UNKNOWN,
    OUTCOME_UNKNOWN
}

enum StorageOperation {
    READ_OBJECT,
    CREATE_IF_ABSENT,
    REPLACE_OBJECT,
    DELETE_OBJECT,
    ACQUIRE_LOCK,
    OPEN_STORE_METADATA
}

record StorageFault(
        StorageFaultKind kind,
        StorageOperation operation,
        String storageKey,
        String incidentCode,
        Throwable cause) {}
~~~

StorageFault là chi tiết nội bộ, không phải response gửi cho client. storageKey ở đây là logical key đã được kiểm soát; không chứa absolute path.

## 7. Ánh xạ exception theo operation

Một mapper nên nhận cả operation và exception:

~~~java
import java.nio.file.AccessDeniedException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.FileAlreadyExistsException;
import java.nio.file.NoSuchFileException;
import java.nio.file.FileSystemException;

static StorageFault mapFailure(
        StorageOperation operation,
        String key,
        String incidentCode,
        java.io.IOException error) {

    if (error instanceof NoSuchFileException
            && operation == StorageOperation.READ_OBJECT) {
        return new StorageFault(
                StorageFaultKind.OBJECT_MISSING,
                operation, key, incidentCode, error);
    }

    if (error instanceof NoSuchFileException
            && operation == StorageOperation.OPEN_STORE_METADATA) {
        return new StorageFault(
                StorageFaultKind.STORE_MISCONFIGURED,
                operation, key, incidentCode, error);
    }

    if (error instanceof FileAlreadyExistsException
            && operation == StorageOperation.CREATE_IF_ABSENT) {
        return new StorageFault(
                StorageFaultKind.ALREADY_EXISTS,
                operation, key, incidentCode, error);
    }

    if (error instanceof AccessDeniedException) {
        return new StorageFault(
                StorageFaultKind.PROCESS_PERMISSION,
                operation, key, incidentCode, error);
    }

    if (error instanceof AtomicMoveNotSupportedException) {
        return new StorageFault(
                StorageFaultKind.CAPABILITY_UNSUPPORTED,
                operation, key, incidentCode, error);
    }

    if (error instanceof FileSystemException) {
        return new StorageFault(
                StorageFaultKind.IO_UNKNOWN,
                operation, key, incidentCode, error);
    }

    return new StorageFault(
            StorageFaultKind.IO_UNKNOWN,
            operation, key, incidentCode, error);
}
~~~

Đây là mapper tối thiểu để minh họa nguyên tắc. Production mapper cần thêm các exception mà adapter thực sự phát sinh, ví dụ FileSystemLoopException, ClosedByInterruptException và lỗi của provider riêng.

NoSuchFileException chỉ được coi là object missing khi thao tác đang đọc object đã được định danh. Nếu thiếu storage root, manifest hoặc thư mục cha cần thiết, đó là lỗi vận hành hoặc integrity. Nếu create parent directory là một phần hợp đồng, hãy xử lý riêng và kiểm tra root trước khi ghi.

## 8. Những gì Java NIO không thể phân loại portable

Java NIO không cung cấp một exception portable riêng cho mọi tình huống disk full, quota exhausted, media failure hoặc remote filesystem timeout. Nhiều trường hợp chỉ trả IOException hoặc FileSystemException với reason phụ thuộc OS/provider.

Vì vậy:

- Không parse message tiếng Anh hoặc reason string không ổn định như một API chuẩn.
- Dùng provider-specific classifier nếu triển khai trên một filesystem/provider xác định.
- Ghi lại exception class, reason và OS/provider metadata ở log nội bộ.
- Khi không đủ bằng chứng, giữ nhóm IO_UNKNOWN và xử lý theo policy an toàn.
- FileStore.getUsableSpace() chỉ là tín hiệu capacity, không bảo đảm lần ghi tiếp theo thành công.

Nếu ứng dụng quản lý quota theo tenant, kiểm tra quota trong application trước khi ghi và cập nhật quota theo transaction. Lỗi hết dung lượng toàn volume là sự cố storage của service; không được quy kết cho tenant nếu chưa xác định quota của tenant đã bị vượt.

## 9. Không nhầm AccessDeniedException với HTTP 403

AccessDeniedException thường có nghĩa process chạy ứng dụng không đủ quyền đọc/ghi filesystem. Người dùng có thể đã được authorization layer cho phép nhưng service account không được OS cấp quyền.

Ví dụ:

- Người dùng có quyền sửa document.
- Use case gọi DocumentStore.replace().
- Service account không có quyền ghi thư mục data.
- Files.write hoặc move ném AccessDeniedException.

Kết quả đúng thường là lỗi service/internal storage và alert vận hành, không phải 403. Trả 403 sẽ khiến client nghĩ người dùng cần xin thêm quyền, trong khi vấn đề nằm ở deployment permission.

Authorization phải chạy trước hoặc độc lập với filesystem. Không dùng permission bits của file làm nguồn duy nhất cho quyền nghiệp vụ nếu hệ thống có user/tenant policy riêng.

## 10. Không nhầm object missing với storage root missing

NoSuchFileException có thể xảy ra khi:

- File object không tồn tại.
- Parent directory bị xóa.
- Storage root chưa mount.
- Manifest hoặc CURRENT pointer bị mất.
- Một segment bắt buộc bị thiếu.

Các tình huống này có hậu quả khác nhau. Chỉ trả NotFound khi key hợp lệ và namespace/storage đã được xác minh đang hoạt động. Nếu root hoặc metadata bắt buộc bị thiếu, trả lỗi storage unavailable/integrity và giữ lại thông tin để điều tra.

Có thể kiểm tra storage root trong startup health check và định kỳ. Nhưng không dựa vào check-then-use: root có thể thay đổi sau health check. Mỗi thao tác vẫn phải xử lý lỗi I/O.

## 11. FileAlreadyExistsException và semantics tạo mới

Nếu use case là create-if-absent, file đã tồn tại có thể trở thành Conflict hoặc AlreadyStored tùy idempotency key và nội dung.

Nếu tên file temp ngẫu nhiên bị trùng, đây không phải business conflict. Có thể tạo tên khác và retry giới hạn.

Nếu replace operation mong muốn ghi đè, FileAlreadyExistsException từ một bước phụ có thể chỉ ra race hoặc provider semantics. Không chuyển nó thành conflict nếu hợp đồng replace cho phép overwrite.

Tóm lại, exception phải được diễn giải theo operation contract, không chỉ theo class.

## 12. Access denied, permission và cấu hình

Khi gặp AccessDeniedException:

1. Xác định operation và path category bằng logical key, không log path nhạy cảm ra client.
2. Kiểm tra service account, ACL, mount options và permission của parent directory.
3. Phân biệt read permission, create permission, rename permission và delete permission.
4. Kiểm tra temp directory có cùng quyền với target directory.
5. Ghi incident code và alert nếu lỗi lặp lại.
6. Không retry liên tục nếu permission không đổi.

Không tự chmod hoặc nới quyền rộng để chữa lỗi trong runtime. Quyền filesystem cần được quản lý qua deployment/configuration.

## 13. Capacity exceeded và disk full

Khi volume hết dung lượng, nhiều thao tác có thể fail:

- Ghi payload.
- Ghi checksum hoặc footer.
- Force file.
- Tạo temp file.
- Rename/publish tùy filesystem.
- Ghi manifest hoặc journal.

Một file có thể đã được ghi một phần. Không trả Stored cho đến khi commit protocol hoàn tất. Temp partial phải được giữ ở namespace recovery hoặc dọn theo policy sau khi xác minh không còn được sử dụng.

Phân biệt:

- Tenant quota exceeded: business outcome có thể là QuotaExceeded.
- Global filesystem full: service unavailable hoặc storage capacity incident.
- Temporary capacity pressure: có thể retry sau khi cleanup/provision hoàn tất, nhưng phải có backoff và budget.

Không dùng getUsableSpace() như reservation. Nhiều writer có thể cùng nhìn thấy đủ dung lượng rồi cùng ghi, dẫn đến hết chỗ sau đó.

## 14. Lock contention và concurrency conflict

FileLock.tryLock() có thể trả null khi lock không lấy được. OverlappingFileLockException có thể xuất hiện khi cùng JVM đã giữ lock overlap. Đây là hai trường hợp khác với IOException do provider.

Use case có thể chuyển thành:

- Conflict nếu contract là optimistic concurrency và revision đã đổi.
- Busy/TemporarilyUnavailable nếu lock là tài nguyên ngắn hạn và client có thể thử lại.
- Service failure nếu lock provider không hỗ trợ hoặc lock file hỏng.

Không giữ lock trong lúc gọi service ngoài hoặc chờ mạng. Lock nên bảo vệ đoạn critical section ngắn và có thứ tự acquire nhất quán để giảm deadlock.

FileLock là advisory và semantics phụ thuộc provider. Tất cả writer phải tuân thủ cùng protocol; lock không bảo vệ trước process cố tình bỏ qua nó.

## 15. Atomic replacement và kết quả write không xác định

Ghi an toàn thường gồm:

1. Tạo temp file trong cùng filesystem với target.
2. Ghi đầy đủ payload và metadata.
3. Force file theo durability policy.
4. Validate length/checksum.
5. Move temp sang target bằng ATOMIC_MOVE nếu provider hỗ trợ.
6. Đồng bộ directory metadata theo khả năng nền tảng nếu yêu cầu.
7. Chỉ trả Stored sau khi commit protocol xác nhận.

Điểm khó là lỗi có thể xảy ra sau khi move thành công nhưng trước khi ứng dụng nhận được xác nhận cuối cùng. Lúc này dữ liệu có thể đã được publish, nhưng caller thấy exception. Trả "failed" và để caller gửi lại với operation ID mới có thể tạo duplicate hoặc ghi đè ngoài ý muốn.

Hãy có trạng thái OutcomeUnknown và reconciliation path. Caller truy vấn theo idempotency key hoặc operation ID để biết lần ghi trước đã commit chưa.

## 16. Idempotency key cho thao tác ghi

Mỗi lệnh ghi có thể mang idempotency key duy nhất trong phạm vi client/tenant/use case. Storage layer hoặc application ledger lưu liên kết giữa key và kết quả đã commit.

Ví dụ:

~~~text
operationId: req-8f2c
documentKey: invoice-2026-0042
expectedRevision: 6
payloadDigest: 9a...
state: COMMITTED
resultRevision: 7
~~~

Khi client retry cùng operationId:

- Nếu ledger cho biết COMMITTED với cùng payload digest, trả lại kết quả cũ.
- Nếu operation đang IN_PROGRESS, trả trạng thái đang xử lý hoặc retry sau.
- Nếu operation chưa tồn tại, có thể bắt đầu xử lý.
- Nếu cùng key nhưng payload khác, trả conflict.

Ledger phải được ghi bền vững theo protocol tương thích với file publish. Nếu ledger và data nằm ở hai file, cần transaction intent/journal hoặc generation manifest để recovery không tạo trạng thái lệch.

## 17. Retry chỉ khi operation có thể retry an toàn

Không retry mọi IOException. Chia theo nguyên nhân và trạng thái commit:

| Tình huống | Retry? | Điều kiện |
|---|---|---|
| Lock busy | Có thể | Có deadline, backoff và không giữ lock khác |
| Remote filesystem timeout | Có thể | Operation idempotent hoặc outcome được reconcile |
| Permission denied | Không tự retry | Chờ cấu hình/quyền được sửa |
| Invalid path/key | Không | Input hoặc cấu hình phải được sửa |
| Corrupt data | Không | Cần recovery/repair |
| Unsupported atomic move | Không lặp vô hạn | Chọn policy/provider phù hợp |
| Disk full | Chỉ sau khi capacity được giải phóng | Kiểm tra lại state và dùng cùng idempotency key |
| Outcome unknown | Không gửi operation mới | Reconcile operation cũ trước |

Retry policy nên có số lần tối đa, deadline, exponential backoff và jitter. Dùng cùng idempotency key cho mọi lần retry của một logical operation.

## 18. Ví dụ bounded retry

Ví dụ dưới đây chỉ retry một loại lỗi được phân loại là tạm thời. Nó không retry lỗi dữ liệu hỏng, permission hoặc outcome chưa xác định:

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

static Duration retryDelay(int attempt) {
    if (attempt < 0) {
        throw new IllegalArgumentException("Negative retry attempt");
    }
    long baseMillis = 100L;
    long capMillis = 2_000L;
    int exponent = Math.min(attempt, 5);
    long ceiling = Math.min(capMillis, baseMillis << exponent);
    long jitter = ThreadLocalRandom.current().nextLong(
            Math.max(1L, ceiling / 2), ceiling + 1);
    return Duration.ofMillis(jitter);
}
~~~

Đây là hàm tính delay, không phải retry loop hoàn chỉnh. Retry loop phải kiểm tra deadline, cancellation/interruption, retry budget và trạng thái commit. Không sleep trên event-loop hoặc request thread nếu framework yêu cầu non-blocking.

## 19. Giữ interrupt và cancellation

Khi thao tác bị interrupt:

- Không nuốt InterruptedException.
- Khôi phục interrupt flag nếu tầng hiện tại không thể propagate InterruptedException.
- Không tiếp tục retry khi request đã bị hủy.
- Đóng channel/lock trong finally hoặc try-with-resources.
- Nếu write đã bắt đầu, xác minh temp/publish state trước khi kết luận.

ClosedByInterruptException là một dấu hiệu có thể xuất hiện với I/O qua channel. Không tự động coi đây là lỗi dữ liệu hoặc lỗi người dùng. Phân biệt cancellation của request với sự cố storage.

## 20. Đọc dữ liệu: phân biệt missing, corrupt và unavailable

Read path cần ít nhất các trạng thái:

| Kết quả | Ý nghĩa | Hành vi |
|---|---|---|
| Found | Record đọc và validate thành công | Trả dữ liệu |
| NotFound | Key hợp lệ, object thực sự không tồn tại | Trả missing theo domain |
| Unavailable | Không đọc được do I/O/volume tạm thời | Retry có giới hạn hoặc 503 |
| Corrupt | Checksum/framing/schema invariant sai | Không trả payload như dữ liệu hợp lệ |
| Incompatible | Format/schema chưa được hỗ trợ | Dùng reader/migration phù hợp |

Không biến checksum mismatch thành NotFound. Không trả byte partial cho client. Nếu có replica/backup, recovery policy có thể thử nguồn khác nhưng phải xác minh checksum và generation.

## 21. Ghi dữ liệu: phân biệt conflict, quota và unavailable

Write path có thể trả:

- Stored: dữ liệu đã commit theo durability contract.
- AlreadyStored: idempotent replay của operation đã commit.
- Conflict: revision không khớp hoặc key đã tồn tại theo create-only contract.
- QuotaExceeded: quota nghiệp vụ của tenant đã vượt.
- TemporarilyUnavailable: lỗi storage tạm thời, chưa commit.
- OutcomeUnknown: không thể xác định commit state.
- Rejected: input hoặc policy không cho phép.

Không trả Stored ngay sau Files.write() nếu ứng dụng còn phải force, checksum, publish manifest hoặc commit ledger.

## 22. Xóa dữ liệu: idempotency và tombstone

Delete thường cần phân biệt:

- Object không tồn tại.
- Object đã được xóa trước đó.
- Revision đã thay đổi.
- Tombstone đã commit nhưng physical cleanup chưa chạy.
- File bị thiếu bất thường trong khi catalog vẫn tham chiếu.

Nhiều API chọn delete idempotent: xóa một object đã xóa trả thành công. Nhưng nếu catalog còn active reference mà file mất, đó là integrity failure chứ không phải delete thành công.

Với append-only log hoặc backup, delete có thể là tombstone trước, physical deletion sau. Không báo đã xóa vĩnh viễn nếu chỉ mới ghi tombstone.

## 23. Một use case chuyển kết quả thành response

Application service xử lý kết quả port và giữ domain policy:

~~~java
sealed interface SaveResponse
        permits SaveAccepted, SaveConflict, SaveQuotaExceeded,
                SavePending, SaveUnavailable, SaveRejected {}

record SaveAccepted(long revision) implements SaveResponse {}
record SaveConflict(long currentRevision) implements SaveResponse {}
record SaveQuotaExceeded() implements SaveResponse {}
record SavePending(String operationId) implements SaveResponse {}
record SaveUnavailable(String incidentCode) implements SaveResponse {}
record SaveRejected(String reasonCode) implements SaveResponse {}

final class SaveDocumentUseCase {
    private final DocumentStore store;

    SaveDocumentUseCase(DocumentStore store) {
        this.store = store;
    }

    SaveResponse execute(
            DocumentKey key,
            Document document,
            String idempotencyKey) {
        WriteResult result =
                store.create(key, document, idempotencyKey);

        if (result instanceof Stored saved) {
            return new SaveAccepted(saved.revision());
        }
        if (result instanceof AlreadyStored saved) {
            return new SaveAccepted(saved.revision());
        }
        if (result instanceof WriteConflict conflict) {
            return new SaveConflict(conflict.currentRevision());
        }
        if (result instanceof QuotaExceeded) {
            return new SaveQuotaExceeded();
        }
        if (result instanceof WriteOutcomeUnknown unknown) {
            return new SavePending(unknown.operationId());
        }
        if (result instanceof WriteTemporarilyUnavailable unavailable) {
            return new SaveUnavailable(unavailable.incidentCode());
        }
        if (result instanceof WriteRejected rejected) {
            return new SaveRejected(rejected.reasonCode());
        }
        throw new AssertionError("Unreachable write result");
    }
}
~~~

Đây là ví dụ minh họa Java 17; chuỗi kiểm tra đã xử lý mọi biến thể của WriteResult được khai báo ở trên. Khi thêm biến thể mới, phải cập nhật mapping và test tương ứng. Trong code production có thể dùng switch pattern trên JDK hỗ trợ để kiểm tra tính đầy đủ khi biên dịch.

## 24. Ánh xạ kết quả nghiệp vụ sang HTTP

HTTP mapping thuộc adapter web, không thuộc file adapter:

| Kết quả application | HTTP gợi ý | Ghi chú |
|---|---:|---|
| Created/Stored | 201 hoặc 200 | Chọn theo semantics endpoint |
| NotFound | 404 | Object không tồn tại theo domain |
| Conflict | 409 | Key/revision conflict |
| Invalid input | 400 hoặc 422 | Theo API contract |
| Quota exceeded | 409 hoặc 429 | Chọn theo quota semantics và API convention |
| Storage unavailable | 503 | Có thể kèm Retry-After nếu retry an toàn |
| Outcome unknown | 202 nếu operation đã được nhận và theo dõi; nếu chưa thì 503 kèm operation ID | Client query trạng thái hoặc retry cùng idempotency key |
| Corrupt data | 500/503 | Không tiết lộ chi tiết corruption |
| Incompatible format | 500/503 | Cần deployment/migration action |

Không có một status code duy nhất đúng cho mọi hệ thống. API contract phải ổn định và phân biệt retry-safe với retry-unsafe. Không trả 404 cho permission error hoặc corruption.

## 25. Error response ổn định

Một response lỗi nên có:

- Stable error code.
- Message phù hợp với người dùng và ngôn ngữ.
- Correlation/request ID.
- Retryable flag hoặc hướng dẫn tiếp theo.
- Operation ID nếu outcome chưa xác định.
- Retry-After khi có thể đưa ra thời gian hợp lý.

Ví dụ:

~~~json
{
  "code": "STORAGE_TEMPORARILY_UNAVAILABLE",
  "message": "Dịch vụ lưu trữ đang tạm thời không khả dụng.",
  "requestId": "req-8f2c",
  "retryable": true
}
~~~

Không đưa absolute path, tên máy, mount point, username của process, stack trace hoặc raw exception message vào response. Các thông tin này có thể tiết lộ topology hoặc dữ liệu nhạy cảm.

## 26. Logging và incident correlation

Log nội bộ nên có:

- Error code và exception class.
- Storage operation.
- Logical object key đã redact/hash nếu nhạy cảm.
- Store/root ID không chứa đường dẫn thật.
- Request ID và operation/idempotency ID.
- Stage của write protocol.
- Commit state: NOT_STARTED, TEMP_WRITTEN, PUBLISHED, VERIFIED hoặc UNKNOWN.
- Retry attempt và elapsed time.
- Provider/filesystem identity ở mức vận hành được phép.

Không log payload hoặc secret. Nếu cần path để điều tra, ghi vào audit log có access control và retention riêng, không đưa vào metric label.

Incident code giúp ghép response của client, log application, metric và alert. Nó không thay thế exception cause; giữ cause trong log nội bộ để chẩn đoán.

## 27. Phân biệt lỗi dự kiến và lỗi bất ngờ

Lỗi dự kiến theo contract có thể trả bằng result type: NotFound, Conflict, QuotaExceeded hoặc LockBusy. Lỗi vận hành và lỗi bất ngờ cần được log/alert, có thể chuyển thành service unavailable hoặc internal failure.

Không catch Throwable. Không catch Exception rồi trả NotFound. Không bỏ qua IOException trong cleanup hoặc close. Khi thêm một loại lỗi mới, cập nhật:

1. Storage fault taxonomy.
2. Application result mapping.
3. HTTP/message adapter mapping.
4. Logging/metrics.
5. Unit và integration tests.

## 28. Không làm mất nguyên nhân gốc

Khi wrap exception, giữ cause:

~~~java
final class StorageUnavailableException extends RuntimeException {
    StorageUnavailableException(String incidentCode, Throwable cause) {
        super("Storage operation unavailable: " + incidentCode, cause);
    }
}
~~~

Message trong exception nội bộ nên ổn định và không chứa path nếu có thể. Cause giữ nguyên để logger hoặc telemetry lấy exception class, provider reason và stack trace.

Không tạo exception mới rồi bỏ cause; điều đó làm mất thông tin về lỗi I/O thực tế.

## 29. Circuit breaker và degraded mode

Nếu storage đang lỗi liên tục, retry từ mọi request có thể làm tình trạng nặng hơn. Circuit breaker có thể:

- Theo dõi lỗi tạm thời theo storage root/volume.
- Tạm ngừng request mới trong thời gian ngắn.
- Cho phép health probe hoặc half-open request giới hạn.
- Phục hồi trạng thái khi storage ổn định.

Degraded mode phải trung thực:

- Read cache có thể phục vụ dữ liệu cũ nếu product policy cho phép và response đánh dấu stale.
- Write có thể được đưa vào durable queue riêng nếu queue có durability contract rõ.
- Không trả thành công cho write chỉ nằm trong memory.
- Không chuyển sang volume khác mà không bảo đảm identity, consistency và backup policy.

Nếu không có nguồn bền vững thay thế, trả unavailable là đúng hơn giả vờ thành công.

## 30. Startup validation và readiness

Trước khi nhận traffic, ứng dụng nên kiểm tra:

- Storage root tồn tại và là directory hợp lệ.
- Process có quyền cần thiết trên root và temp directory.
- Có thể tạo, force, move và xóa một probe file trong vùng kiểm tra.
- File format/schema cần thiết được hỗ trợ.
- Manifest/current generation có thể đọc và validate.
- Encryption key/codec dependency cần thiết có thể truy cập.
- Capacity reserve đạt mức tối thiểu theo policy.

Probe file phải có tên riêng, không đụng object thật và được cleanup an toàn. Readiness không thể bảo đảm mọi write sau đó thành công; nó chỉ phát hiện cấu hình hỏng trước khi phục vụ.

Nếu storage mất kết nối sau startup, health check định kỳ và operation-level error handling vẫn cần thiết.

## 31. Path safety và tenant isolation

Không nhận absolute path từ request rồi chuyển thẳng cho Files. Client gửi logical key; adapter ánh xạ key sang path dưới root.

Kiểm tra:

- Key theo allowlist và giới hạn độ dài.
- Không có absolute path, drive prefix hoặc UNC.
- Không có thành phần đường dẫn là dấu chấm đơn hoặc hai dấu chấm.
- Normalize và xác minh path nằm dưới root.
- Không theo symlink nếu policy không cho phép.
- Directory permission ngăn caller không tin cậy thay parent giữa check và use.
- Mỗi tenant có namespace/quota rõ.

Path traversal là lỗi input/security, không phải lỗi storage unavailable. Không retry một key không hợp lệ.

## 32. Ranh giới transaction khi dữ liệu nằm ở nhiều file

Một use case có thể cần ghi data file, index, manifest và operation ledger. Filesystem thường không cung cấp transaction atomic chung cho nhiều file.

Các pattern:

- Append-only journal với commit marker.
- Immutable generation rồi publish một manifest pointer.
- Intent record và recovery state machine.
- Rebuild index từ data sau commit.
- Outbox/queue nếu cần đồng bộ sang hệ thống khác.

Nếu ứng dụng còn cập nhật database hoặc gửi message, không giả định file write và database commit nằm trong cùng transaction. Dùng outbox, saga hoặc reconciliation để xử lý partial success.

## 33. Xử lý partial success giữa file và hệ thống ngoài

Ví dụ:

1. Ghi file document thành công.
2. Cập nhật database catalog thất bại.
3. Client nhận timeout.

File có thể đã tồn tại nhưng catalog chưa tham chiếu. Đây không đơn giản là write failure; cần operation ID và recovery process để hoàn tất catalog update hoặc quarantine file.

Ngược lại, nếu catalog commit trước rồi file publish thất bại, metadata trỏ đến dữ liệu thiếu. Thứ tự publish và recovery protocol phải được thiết kế sao cho trạng thái trung gian có thể nhận biết và sửa.

Không cố rollback bằng cách xóa file ngay khi database lỗi nếu chưa biết file có được reader khác nhìn thấy hay không.

## 34. Quy tắc mapping theo từng thao tác

Một bảng mapping có thể dùng làm contract:

| Operation | Condition | Application outcome |
|---|---|---|
| Read | Key hợp lệ, file không tồn tại | NotFound |
| Read | Root/manifest bắt buộc thiếu | StorageUnavailable hoặc IntegrityFailure |
| Read | Checksum/framing sai | DataCorrupted |
| Read | Schema/codec không hỗ trợ | Incompatible |
| Create | Target tồn tại | Conflict hoặc AlreadyStored theo idempotency |
| Create | Tenant quota vượt | QuotaExceeded |
| Create | Global volume full | StorageUnavailable/CapacityIncident |
| Replace | Expected revision không khớp | Conflict |
| Replace | Publish outcome không rõ | OutcomeUnknown |
| Delete | Object đã tombstone | Success nếu delete idempotent |
| Delete | Catalog active nhưng file thiếu | IntegrityFailure |
| Lock | Lock busy | Busy/Conflict/Retryable theo contract |
| Any | Process permission sai | Operational failure, không phải user Forbidden |

Bảng này phải được điều chỉnh theo semantics thực tế của storage và domain.

## 35. Kiểm thử exception mapping

Unit test cho mapper nên tạo đúng exception và đúng operation:

- NoSuchFileException khi READ_OBJECT -> OBJECT_MISSING.
- NoSuchFileException khi OPEN_STORE_METADATA -> STORE_MISCONFIGURED.
- FileAlreadyExistsException khi CREATE_IF_ABSENT -> ALREADY_EXISTS.
- FileAlreadyExistsException khi temp name collision -> retry tên temp, không trả business conflict.
- AccessDeniedException -> PROCESS_PERMISSION.
- AtomicMoveNotSupportedException -> CAPABILITY_UNSUPPORTED.
- IOException không nhận diện -> IO_UNKNOWN.
- Lock busy -> LOCK_BUSY theo adapter protocol.

Test phải xác minh cause còn được giữ và không có absolute path trong error response.

## 36. Kiểm thử use case và API contract

Dùng fake DocumentStore để kiểm tra use case:

- Stored và AlreadyStored trả cùng response thành công.
- Conflict trả revision hiện tại theo policy.
- QuotaExceeded trả error code ổn định.
- TemporarilyUnavailable trả retryable.
- OutcomeUnknown trả operation ID và hướng dẫn query.
- Corrupt/Incompatible không bị biến thành NotFound.

Controller test xác minh HTTP status, error code, correlation ID và Retry-After. Không cần filesystem thật cho mọi test use case.

## 37. Integration test trên filesystem thật

Fake provider không thể mô phỏng đầy đủ permission, rename, lock, disk full hoặc durability. Integration test nên chạy trên filesystem mục tiêu:

- Create/read/replace/delete.
- Atomic move được hỗ trợ hoặc fallback policy.
- Temp và target nằm cùng FileStore.
- AccessDenied/permission behavior.
- Lock contention giữa hai process.
- Rename/delete khi file đang mở theo OS.
- File missing, parent missing và root missing.
- Checksum mismatch và truncated file.
- Disk-full test trong volume/quota giới hạn riêng nếu môi trường cho phép.
- Crash sau publish và reconcile operation ID.

Không chạy disk-full hoặc destructive test trên volume dùng chung với dữ liệu thật.

## 38. Kiểm thử kết quả write không xác định

Đây là nhóm test quan trọng:

1. Ghi temp file.
2. Force temp.
3. Publish target.
4. Tiêm lỗi trước khi ghi operation ledger hoặc trả response.
5. Restart adapter.
6. Query bằng idempotency key.
7. Xác minh chỉ có một logical record và revision đúng.

Lặp test với crash trước publish, sau publish, sau ledger commit và trước ACK. Kết quả có thể khác nhau ở filesystem, nhưng application contract phải luôn có cách xác định trạng thái hoặc trả OutcomeUnknown cho đến khi reconcile.

## 39. Observability và metric

Metric hữu ích:

- storage_operations_total theo operation và outcome.
- storage_io_failures_total theo fault kind.
- storage_retry_attempts_total.
- storage_lock_wait_seconds.
- storage_write_duration_seconds.
- storage_force_duration_seconds.
- storage_publish_duration_seconds.
- storage_outcome_unknown_total.
- storage_integrity_failures_total.
- storage_usable_bytes.
- storage_quota_rejections_total.
- storage_circuit_state.

Label phải có cardinality giới hạn: operation, outcome, storage root ID và provider. Không dùng object key, request ID hoặc full path làm label.

Alert:

- OutcomeUnknown tăng bất thường.
- Integrity failure lớn hơn 0.
- Process permission failure lặp lại.
- Usable space dưới reserve.
- Retry rate tăng kéo dài.
- Lock wait vượt latency budget.
- Circuit breaker mở lâu.

## 40. Runbook cho từng nhóm lỗi

| Nhóm | Hướng điều tra |
|---|---|
| PROCESS_PERMISSION | Service account, ACL, mount options, parent/temp directory |
| CAPACITY_UNAVAILABLE | FileStore, quota, volume growth, temp amplification, cleanup backlog |
| LOCK_BUSY | Process owner, stale lock protocol, lease expiry, long critical section |
| DATA_INTEGRITY | Checksum, manifest, backup/replica, recovery report |
| FORMAT_INCOMPATIBLE | App build, schema version, codec, migration tool |
| IO_UNKNOWN | OS/provider reason, storage health, network volume, file descriptor |
| OUTCOME_UNKNOWN | Operation ledger, target file, idempotency key, publish generation |

Runbook cần nêu điều kiện dừng, nguồn dữ liệu cần giữ, cách phục hồi và người chịu trách nhiệm. Không để client tự giải quyết lỗi vận hành bằng cách đổi tên file hoặc xóa lock file.

## 41. Checklist thiết kế

- Application/domain không phụ thuộc Path, FileChannel hoặc exception của provider.
- Storage port dùng logical key và kết quả có kiểu.
- Adapter giữ nguyên exception cause trong lỗi nội bộ.
- Mapping nhận cả operation context và exception.
- NoSuchFileException được phân biệt object missing với root/metadata missing.
- AccessDeniedException không bị đổi thành user 403.
- Disk full/quota được phân loại theo nguồn và scope.
- Không parse provider message như contract portable.
- Write chỉ thành công sau commit/durability protocol.
- Có OutcomeUnknown và idempotency key.
- Retry có giới hạn, backoff, jitter, deadline và reconciliation.
- Lock busy khác với permission hoặc I/O failure.
- Corruption không bị trả như NotFound.
- API response không lộ path, stack trace hoặc OS detail.
- Log có incident code, operation ID và commit stage.
- Có circuit breaker/degraded mode trung thực.
- Startup readiness kiểm tra root, permission, format, key và capacity.
- Multi-file và cross-system transaction có journal/outbox/reconciliation.
- Có unit test mapping, use case/controller test và filesystem integration test.
- Có metric, alert và runbook theo fault kind.

Chuyển lỗi lưu trữ thành kết quả nghiệp vụ có thể xử lý đòi hỏi giữ đúng ranh giới giữa domain và filesystem. Adapter phân loại exception theo operation và trạng thái commit; use case quyết định NotFound, Conflict, QuotaExceeded, Unavailable, Corrupt hay OutcomeUnknown. Không retry mù, không biến permission của process thành quyền người dùng và không báo write thất bại chắc chắn khi publish có thể đã xảy ra. Kết hợp idempotency key, reconciliation, error code ổn định, observability và test trên filesystem mục tiêu để ứng dụng có thể phản hồi nhất quán và bảo vệ dữ liệu khi storage gặp sự cố.
