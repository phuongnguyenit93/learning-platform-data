# Triển khai kho một tệp cho mỗi đối tượng

## Mục tiêu của bài học

Một repository trên tệp có thể lưu mỗi đối tượng nghiệp vụ trong một file riêng. Ví dụ, hồ sơ khách hàng có file riêng, cấu hình thiết bị có file riêng hoặc metadata của từng generation được lưu độc lập. Cách tổ chức này giúp đọc và cập nhật một đối tượng mà không cần quét hoặc rewrite toàn bộ store.

Mô hình một file cho mỗi đối tượng phù hợp khi object có kích thước vừa phải, truy cập chủ yếu theo ID và số lượng file nằm trong khả năng quản lý của filesystem. Nó đòi hỏi thiết kế rõ cách chuyển object ID thành path, format record, schema version, ghi nguyên tử, đồng bộ đồng thời, index, backup, recovery và giới hạn số file trong directory.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, repository cần bảo vệ dữ liệu qua Path, Files, FileChannel, atomic replace, khóa liên tiến trình và kiểm soát integrity. Bài học này xây dựng một thiết kế có thể triển khai bằng Java 11 trở lên, đồng thời chỉ ra các giới hạn khi số object tăng lớn hoặc nhiều process cùng truy cập.

Bài học này trình bày:

- Khi nào chọn mô hình một file cho mỗi object.
- Thiết kế object ID và ánh xạ ID sang path an toàn.
- Tổ chức thư mục và shard để giới hạn số entry.
- Định dạng record, schema version và checksum.
- Đọc có giới hạn, validate và xử lý file hỏng.
- Ghi temp, force và atomic replace.
- Concurrency, revision check, FileLock và fencing.
- Index, cache, list/pagination và delete lifecycle.
- Backup, restore, migration, recovery và vận hành.
- Java NIO repository skeleton và kiểm thử.

## 1. Mô hình một file cho mỗi đối tượng

Mỗi object được lưu trong một file độc lập:

~~~text
repository/
  objects/
    00/
      00a1...e9.obj
      00b2...f0.obj
    01/
      01c3...a1.obj
  locks/
    00a1...e9.lck
  metadata/
    repository.meta
~~~

Tên file được suy ra từ object ID theo một quy tắc ổn định. File chứa một record hoàn chỉnh gồm header, metadata, payload và integrity check.

Đọc một object thường chỉ cần xác định path và đọc file đó. Cập nhật object có thể ghi phiên bản mới vào temp file rồi thay thế pathname bằng một thao tác publish được kiểm soát.

## 2. Khi nào mô hình này phù hợp?

Mô hình một file cho mỗi object phù hợp khi:

- Object có kích thước nhỏ hoặc vừa.
- Truy cập chủ yếu theo object ID.
- Cập nhật thường thay toàn bộ object.
- Số object và tốc độ tạo/xóa nằm trong giới hạn filesystem.
- Không cần transaction mạnh giữa nhiều object.
- Có thể chấp nhận chi phí metadata cho từng file.
- Index có thể được xây dựng lại từ các object.

Ví dụ phù hợp: profile, cấu hình, metadata job, trạng thái thiết bị, manifest nhỏ và object cache có persistence.

## 3. Khi nào không nên dùng?

Cân nhắc mô hình khác nếu:

- Có hàng chục hoặc hàng trăm triệu object nhỏ.
- Cần truy vấn nhiều điều kiện hoặc sort/filter phức tạp.
- Cần transaction nguyên tử giữa nhiều object.
- Nhiều writer cập nhật cùng object với tần suất cao.
- Cần append liên tục vào object lớn.
- Directory metadata trở thành bottleneck.
- Yêu cầu snapshot/backup toàn bộ dataset với consistency mạnh.
- Cần replication hoặc multi-host coordination phức tạp.

Một file cho mỗi object không biến filesystem thành database có transaction và query planner. Khi workload vượt giới hạn, embedded database hoặc database server có thể phù hợp hơn.

## 4. Xác định repository contract

Trước khi viết implementation, định nghĩa API và semantics:

| Operation | Hợp đồng cần xác định |
|---|---|
| find(id) | Trả object, not found hay corruption |
| create(id, value) | Chỉ tạo khi chưa tồn tại |
| save(id, value) | Replace có kiểm soát |
| update(id, expectedRevision, f) | Compare-and-set revision |
| delete(id) | Logical hay physical delete |
| exists(id) | Có theo dõi tombstone không |
| list(cursor, limit) | Thứ tự và snapshot semantics |
| verify(id) | Kiểm tra format/integrity |
| backup(snapshot) | Chụp tập object nhất quán |

Định nghĩa rõ exception, retryability, durability level và behavior khi process crash. Không để từng caller tự suy đoán save có ghi đè hay không.

## 5. Object ID là định danh, không phải path

Không dùng tên hoặc giá trị do người dùng gửi trực tiếp làm filename. Object ID nên có format giới hạn và ổn định, chẳng hạn UUID hoặc opaque identifier được encode bằng alphabet an toàn.

ID không nên chứa:

- Slash hoặc backslash.
- Drive prefix hoặc UNC prefix.
- Thành phần dấu chấm hoặc hai dấu chấm.
- Ký tự điều khiển.
- Tên người dùng, email hoặc PII nếu không cần.
- Dữ liệu không giới hạn độ dài.

Path là chi tiết nội bộ của repository. Caller truyền ID, repository tự quyết định path.

## 6. Ánh xạ UUID sang filename

Với UUID, có thể bỏ dấu gạch nối và dùng chuỗi hex lowercase:

~~~java
import java.nio.file.Path;
import java.util.UUID;

static Path objectPath(Path objectsRoot, UUID id) {
    String hex = id.toString().replace("-", "");
    String shard = hex.substring(0, 2);

    return objectsRoot
        .resolve(shard)
        .resolve(hex + ".obj");
}
~~~

UUID tạo ra 32 ký tự hex khi bỏ dấu gạch nối. Hai ký tự đầu phân phối object vào 256 shard directory. Repository vẫn nên kiểm tra path đã normalize nằm dưới objectsRoot và parent directory được bảo vệ.

## 7. Không lấy object ID tùy ý làm path component

Nếu API nhận String ID, parse và validate trước khi resolve. Ví dụ với UUID canonical:

~~~java
static UUID parseObjectId(String value) {
    UUID id = UUID.fromString(value);
    if (!id.toString().equalsIgnoreCase(value)) {
        throw new IllegalArgumentException("Object ID không canonical");
    }
    return id;
}
~~~

Không dùng normalize như biện pháp duy nhất chống traversal. Việc ID có grammar chặt và không thể chứa separator là hàng rào đầu tiên.

## 8. Sharding để tránh directory quá lớn

Một directory có quá nhiều entry có thể làm listing, backup, cleanup và metadata operation chậm. Sharding chia object vào nhiều thư mục con theo prefix của ID.

Ví dụ:

~~~text
objects/
  00/
  01/
  02/
  ...
  fe/
  ff/
~~~

Với UUID hex, hai ký tự đầu tạo 256 shard. Nếu số object rất lớn, có thể dùng thêm một cấp prefix. Chọn số shard dựa trên số lượng object, filesystem và benchmark thực tế.

Không tạo một directory cho mỗi object trừ khi object có nhiều file con hoặc lifecycle riêng cần directory ownership.

## 9. Đặt giới hạn cho mỗi shard

Không có một ngưỡng entry chung cho mọi filesystem. Đặt mục tiêu vận hành, ví dụ số file tối đa mỗi shard, rồi đo:

- Create/delete latency.
- Directory enumeration time.
- Backup duration.
- Startup scan duration.
- Metadata IOPS.
- Cleanup throughput.

Khi shard vượt ngưỡng, cần migration/rebalance protocol. Không thay thuật toán mapping trực tiếp vì object path cũ sẽ không còn được tìm thấy.

## 10. Layout repository và metadata

Một layout có thể là:

~~~text
repository/
  repository.meta
  objects/
    00/
    01/
  locks/
    00/
    01/
  indexes/
    by-status/
  temp/
  quarantine/
  backup-staging/
~~~

- repository.meta chứa repository ID, format version và configuration metadata.
- objects chứa record chính.
- locks chứa lock artifact ổn định.
- indexes chứa dữ liệu dẫn xuất có thể rebuild.
- temp chứa file đang được tạo.
- quarantine chứa file lỗi cần điều tra.
- backup-staging chứa artifact backup tạm.

Không đặt temp ở filesystem khác nếu cần atomic move sang object path.

## 11. Phân biệt record chính và index

File object là nguồn dữ liệu chính. Index giúp tìm object nhanh theo thuộc tính như status, owner hoặc update time.

Index nên được coi là dữ liệu dẫn xuất trừ khi protocol có transaction bảo đảm consistency giữa object và index. Nếu index bị hỏng, repository có thể rebuild bằng cách scan object files và đọc metadata.

Không trả kết quả từ index mà không xác minh object còn tồn tại và revision vẫn khớp khi consistency yêu cầu điều đó.

## 12. Định dạng record có header rõ ràng

Không chỉ serialize object thành JSON hoặc bytes rồi ghi tùy ý. Một envelope có thể chứa:

~~~text
magic
formatVersion
schemaVersion
objectId
revision
createdAt
updatedAt
payloadLength
payload
checksum
~~~

Header giúp reader xác định file có đúng repository format không. Object ID bên trong phải khớp ID từ path; điều này phát hiện file bị copy nhầm hoặc mapping sai.

## 13. Tách format version và schema version

- Format version mô tả framing, byte order, header, checksum và cách đọc file.
- Schema version mô tả cấu trúc payload nghiệp vụ.

Có thể đổi JSON sang binary codec nhưng vẫn giữ schema nghiệp vụ; hoặc thêm field vào schema mà không thay envelope. Version riêng giúp migration rõ ràng.

Reader cần định nghĩa version nào được hỗ trợ, version nào cần migration và version nào phải từ chối. Không âm thầm đọc format tương lai bằng cách bỏ qua field chưa biết nếu điều đó làm mất semantics.

## 14. Chọn codec có contract ổn định

Repository nên phụ thuộc một interface codec:

~~~java
interface RecordCodec<T> {
    byte[] encode(T value) throws Exception;
    T decode(byte[] payload, int schemaVersion) throws Exception;
}
~~~

Codec chịu trách nhiệm serialize/deserialize payload. Envelope chịu trách nhiệm object ID, revision, length, format, checksum và integrity.

Không dùng Java native serialization cho file lâu dài nếu không có kiểm soát chặt về class evolution và deserialization security. JSON, CBOR, Protocol Buffers hoặc binary format có schema thường dễ quản lý version hơn khi được cấu hình đúng.

## 15. Giới hạn kích thước record

Một file object không nên được đọc không giới hạn vào heap. Đặt:

- Maximum file size.
- Maximum payload size.
- Maximum string/collection length.
- Maximum nesting depth nếu codec hỗ trợ.
- Maximum decompressed size nếu payload nén.
- Maximum decode time hoặc resource budget.

Kiểm tra kích thước trước khi allocate. Một file lớn bất thường có thể là corruption hoặc input độc hại.

## 16. Checksum và integrity

Checksum giúp phát hiện corruption ngẫu nhiên hoặc file bị cắt. Có thể dùng CRC32C cho kiểm tra lỗi nhanh và SHA-256 khi cần digest mạnh hơn.

Nếu attacker có thể sửa file, checksum không xác thực nguồn gốc. Dùng MAC hoặc digital signature với key được quản lý riêng nếu threat model cần authenticity.

Integrity check nên bao phủ header fields quan trọng và payload, ví dụ:

~~~text
digest = SHA-256(
    magic || formatVersion || schemaVersion ||
    objectId || revision || payloadLength || payload
)
~~~

Không tính checksum trên một representation khác với bytes thực tế được lưu.

## 17. Java: envelope và checksum ở mức khái niệm

Một codec có thể tạo payload bytes; envelope writer thêm metadata và digest. Ví dụ cấu trúc đơn giản:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.UUID;

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 không có", e);
    }
}

static byte[] encodeEnvelope(
        UUID id,
        long revision,
        int schemaVersion,
        byte[] payload) {

    if (id == null || payload == null || revision < 0
            || schemaVersion < 1 || payload.length > 16 * 1024 * 1024) {
        throw new IllegalArgumentException("Envelope input không hợp lệ");
    }

    byte[] idBytes = id.toString().getBytes(
        java.nio.charset.StandardCharsets.US_ASCII
    );

    final int bodyLength;
    try {
        bodyLength = Math.addExact(
            22 + idBytes.length,
            payload.length
        );
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException("Envelope quá lớn", overflow);
    }

    ByteBuffer body = ByteBuffer.allocate(bodyLength)
        .order(ByteOrder.BIG_ENDIAN);

    body.putInt(0x46505231); // FPR1
    body.putShort((short) 1); // format version
    body.putShort((short) schemaVersion);
    body.putShort((short) idBytes.length);
    body.put(idBytes);
    body.putLong(revision);
    body.putInt(payload.length);
    body.put(payload);

    byte[] bodyBytes = body.array();
    byte[] digest = sha256(bodyBytes);

    ByteBuffer result = ByteBuffer.allocate(
        Math.addExact(bodyBytes.length, digest.length)
    );
    result.put(bodyBytes);
    result.put(digest);
    return result.array();
}
~~~

Đây là minh họa envelope, chưa phải parser production. Parser phải kiểm tra magic, version, độ dài, overflow, object ID, revision và digest trước khi decode payload. Không cast length từ file không tin cậy sang int trước khi kiểm tra giới hạn.

## 18. Đọc object an toàn

Quy trình read:

1. Validate object ID.
2. Tính path từ ID.
3. Mở file với NOFOLLOW_LINKS nếu provider hỗ trợ.
4. Kiểm tra file type và size.
5. Đọc trong giới hạn.
6. Parse envelope.
7. Kiểm tra format/schema version.
8. Kiểm tra object ID bên trong khớp path.
9. Verify checksum/MAC.
10. Decode payload.
11. Trả object cùng revision/metadata.

Không trả payload trước khi integrity validation hoàn tất nếu API hứa chỉ cung cấp object hợp lệ.

## 19. Phân biệt not found và corruption

Repository nên có lỗi riêng:

| Kết quả | Ý nghĩa |
|---|---|
| NotFound | File không tồn tại |
| CorruptRecord | Header, length, checksum hoặc payload sai |
| UnsupportedVersion | Format/schema chưa hỗ trợ |
| AccessDenied | Service identity không có quyền |
| StorageUnavailable | Filesystem không truy cập được |
| Conflict | Revision không còn khớp |
| InvalidId | ID không hợp lệ |

Không bắt mọi IOException rồi trả Optional.empty. Làm vậy biến corruption và permission failure thành không có object, có thể gây mất dữ liệu khi caller tạo mới cùng ID.

## 20. Java: giới hạn kích thước trước khi đọc

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static long checkedFileSize(Path file, long maxBytes)
        throws IOException {

    BasicFileAttributes attrs = Files.readAttributes(
        file,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (!attrs.isRegularFile()) {
        throw new IOException("Object path không phải regular file");
    }

    long size = attrs.size();
    if (size < 0 || size > maxBytes) {
        throw new IOException("Object file vượt giới hạn kích thước");
    }

    return size;
}
~~~

Attributes có thể thay đổi sau check. Trong môi trường có attacker có quyền sửa directory, cần bảo vệ parent directory và mở file an toàn; kiểm tra size rồi mở path là một check-then-open race nếu namespace không đáng tin cậy.

## 21. Ghi một object: temp rồi publish

Không truncate object active rồi ghi payload mới. Reader có thể thấy file rỗng hoặc partial. Mẫu an toàn:

1. Serialize object và tạo envelope.
2. Tạo temp trong cùng shard directory.
3. Ghi toàn bộ bytes.
4. Force temp theo durability policy.
5. Đóng channel.
6. Verify temp nếu cần.
7. Atomic replace target.
8. Ghi index/outbox theo consistency protocol.
9. Dọn temp còn sót sau crash.

Nếu provider không hỗ trợ atomic move, không tự động fallback copy/delete khi contract yêu cầu atomic visibility.

## 22. Java: ghi temp và atomic replace

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void replaceAtomically(Path target, byte[] bytes)
        throws IOException {

    Path parent = target.toAbsolutePath().normalize().getParent();
    if (parent == null) {
        throw new IOException("Target thiếu parent directory");
    }

    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, ".object-", ".tmp");
    boolean moved = false;

    try {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Ghi temp không tiến triển");
                }
            }
            channel.force(true);
        }

        try {
            Files.move(
                temp,
                target,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Filesystem không hỗ trợ atomic replace", e);
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Behavior của ATOMIC_MOVE khi target tồn tại phụ thuộc provider; kiểm thử trên filesystem đích. File force không tự đảm bảo directory entry đã bền vững sau mất điện trên mọi OS. Nếu cần durability mạnh, thiết kế directory sync/provider-specific handling và crash test.

## 23. Create khác với replace

create(id, value) cần bảo đảm object chưa tồn tại. save(id, value) có thể thay object hiện tại theo revision hoặc policy.

Không dùng cùng một helper mà vô tình cho create ghi đè. CREATE_NEW hữu ích cho create-only, nhưng concurrency và publication vẫn cần lock/commit protocol.

Với object immutable, có thể ghi generation file tên duy nhất rồi publish pointer hoặc metadata reference. Với mutable object file, dùng lock và revision check trước replace.

## 24. Revision và optimistic concurrency

Mỗi record nên có revision tăng đơn điệu:

~~~text
objectId=...
revision=18
payload=...
~~~

Caller đọc revision 18, tính update và gửi expectedRevision=18. Repository chỉ commit nếu revision hiện tại vẫn là 18; nếu writer khác đã lưu revision 19, trả Conflict.

Điều này ngăn lost update khi hai request cùng đọc một version rồi ghi đè lẫn nhau. Revision check phải nằm trong vùng critical section cùng với replace, không chỉ check trước khi lấy lock.

## 25. Khóa trong JVM và giữa các process

Có hai lớp coordination:

- JVM lock/striped lock để tránh hai thread trong cùng process đụng FileLock overlapping.
- OS FileLock trên lock file ổn định để phối hợp process, nếu provider/filesystem hỗ trợ.

Lock file nên tách khỏi object file vì object được thay bằng rename. Không xóa lock file khi đang vận hành; nếu process khác đang giữ lock trên file cũ và file bị unlink/recreate, các process có thể khóa hai object filesystem khác nhau.

FileLock có thể advisory và semantics khác nhau trên NFS/SMB. Test đúng provider; multi-host cần coordinator hoặc backend có fencing rõ nếu lock không đủ mạnh.

## 26. Java: lock theo object ID

Ví dụ skeleton dùng striped JVM locks và lock file:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

final class ObjectLockManager {
    private final ReentrantLock[] stripes;
    private final Path lockRoot;

    ObjectLockManager(Path lockRoot, int stripeCount)
            throws IOException {
        if (stripeCount < 1) {
            throw new IllegalArgumentException("stripeCount phải dương");
        }
        this.lockRoot = lockRoot;
        Files.createDirectories(lockRoot);
        this.stripes = new ReentrantLock[stripeCount];
        for (int i = 0; i < stripeCount; i++) {
            stripes[i] = new ReentrantLock();
        }
    }

    <T> T withLock(String safeId, IOCallable<T> action)
            throws Exception {
        int index = Math.floorMod(safeId.hashCode(), stripes.length);
        ReentrantLock local = stripes[index];
        local.lock();
        try {
            Path lockFile = lockRoot.resolve(safeId + ".lck");
            try (FileChannel channel = FileChannel.open(
                    lockFile,
                    StandardOpenOption.CREATE,
                    StandardOpenOption.WRITE);
                 FileLock ignored = channel.lock()) {
                return action.call();
            }
        } finally {
            local.unlock();
        }
    }

    interface IOCallable<T> {
        T call() throws Exception;
    }
}
~~~

safeId phải là ID đã validate/encode, không phải input path tùy ý. Striped lock có thể khóa nhầm hai ID khác nhau cùng stripe; điều này chỉ làm giảm concurrency, không làm sai dữ liệu. Không xóa lock file trong lúc repository đang hoạt động.

Các stripe trong ví dụ thuộc một ObjectLockManager instance. Mọi repository instance dùng chung cùng store root trong một JVM phải dùng chung manager/lock registry; nếu mỗi instance tạo stripe riêng, hai thread vẫn có thể gọi FileChannel.lock trên cùng lock file và gặp OverlappingFileLockException. FileLock không thay thế JVM coordination. Nếu cần timeout, dùng tryLock theo vòng lặp có deadline và xử lý OverlappingFileLockException riêng; không giữ thread vô hạn khi request path gọi operation này.

## 27. Revision check phải nằm trong lock

Trình tự update:

1. Acquire JVM lock.
2. Acquire process lock.
3. Đọc record hiện tại.
4. Verify envelope và revision.
5. So sánh expectedRevision.
6. Tạo revision mới.
7. Ghi temp, force và verify.
8. Atomic replace.
9. Cập nhật outbox/index theo protocol.
10. Release locks.

Nếu revision check xảy ra trước lock, hai writer có thể cùng thấy revision 18 rồi đều publish revision 19. Khi đó một update bị mất dù mỗi file replace riêng đều atomic.

## 28. Java: update theo expected revision

~~~java
final class Stored<T> {
    final T value;
    final long revision;

    Stored(T value, long revision) {
        this.value = value;
        this.revision = revision;
    }
}

static <T> Stored<T> nextRevision(
        Stored<T> current,
        long expectedRevision,
        T replacement) {

    if (current.revision != expectedRevision) {
        throw new IllegalStateException("Revision conflict");
    }

    if (current.revision == Long.MAX_VALUE) {
        throw new IllegalStateException("Revision exhausted");
    }

    return new Stored<>(replacement, current.revision + 1);
}
~~~

Đây là logic thuần minh họa. Repository phải gọi nó bên trong lock rồi persist version mới trước khi trả thành công. Trong API thực tế nên dùng exception Conflict riêng thay vì IllegalStateException chung.

## 29. Atomic file update không phải multi-object transaction

Nếu một business operation cập nhật hai object A và B, replace A rồi replace B có thể crash ở giữa. Atomicity của từng file không làm hai file commit cùng nhau.

Các lựa chọn:

- Journal/transaction log ghi intent và commit marker.
- Manifest generation chứa snapshot của nhiều object.
- Outbox và reconciliation.
- Single-writer protocol với recovery.
- Chuyển sang database nếu transaction đa object là yêu cầu thường xuyên.

Không gọi repository một-file là transactional database nếu chưa có protocol cho nhiều file.

## 30. Index là dữ liệu dẫn xuất

Một index có thể map status hoặc owner sang object IDs. Nếu update object và index là hai thao tác độc lập, crash có thể làm index stale.

Mẫu an toàn:

- Object record là source of truth.
- Ghi object và outbox/index update theo protocol.
- Index entry chứa object revision.
- Reader xác minh revision trước khi tin index.
- Rebuild index từ object files khi cần.
- Ghi checkpoint/index generation sau khi rebuild hoàn tất.

Nếu cần index và object cùng commit nguyên tử, dùng transaction journal hoặc manifest pointer chung.

## 31. List và pagination trên filesystem

Listing directory có thể tốn thời gian và trả thứ tự không ổn định. Không giả định Files.list trả theo thứ tự ID hoặc update time.

Với list API:

- Dùng index nếu query cần sort/filter.
- Nếu scan shard, đọc theo batch.
- Đặt page size tối đa.
- Cursor cần xác định thứ tự và snapshot semantics.
- Xử lý file biến mất trong lúc scan.
- Bỏ qua temp/quarantine/lock file.
- Không expose absolute path.

Nếu cần pagination nhất quán qua nhiều request, cursor phải gắn index generation hoặc snapshot token. Cursor chỉ chứa last filename có thể bỏ sót/thấy trùng khi object được thêm/xóa đồng thời.

## 32. Cache và invalidation

Cache object theo ID có thể giảm disk reads nhưng cần revision-aware invalidation. Nhiều process có thể thay object mà cache của process khác không biết.

Các lựa chọn:

- TTL có giới hạn và chấp nhận staleness.
- Version/revision check từ metadata.
- Invalidation event/journal.
- Cache chỉ trong request snapshot.
- Không cache object có consistency requirement mạnh nếu không có coherence protocol.

Không dùng một cache in-memory làm nguồn sự thật. Sau restart, repository phải đọc file và xác minh integrity.

## 33. Delete: physical delete hay tombstone?

Physical delete làm pathname biến mất. Nhưng nếu index, backup, reader hoặc audit còn tham chiếu, việc xóa ngay có thể gây lỗi.

Tombstone lưu trạng thái deleted và revision mới. Cleanup physical chạy sau khi retention/reference hết hạn.

Với object file, tombstone có thể là một record envelope có deleted flag, hoặc một tombstone record riêng trong journal. Chọn một cách và định nghĩa rõ find/list semantics.

find(id) có thể trả NotFound cho tombstone nhưng audit/replication vẫn cần biết delete event đã xảy ra.

## 34. Java: delete idempotent có kiểm soát

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteIfPresent(Path objectFile) throws IOException {
    return Files.deleteIfExists(objectFile);
}
~~~

Helper này chỉ là thao tác filesystem. Production repository cần giữ object lock, xác minh ID/generation và cập nhật tombstone/index/outbox theo protocol. Không để một task retry trễ xóa object mới được tạo lại cùng path; dùng ID không tái sử dụng hoặc generation-specific filename.

## 35. Temp file và orphan recovery

Crash có thể để lại temp file. Temp cần:

- Prefix/suffix riêng.
- Job/operation ID hoặc naming convention.
- Cùng shard directory nếu cần atomic move.
- Không được reader coi là object.
- Ownership/lease nếu writer có thể pause lâu.

Startup cleanup không nên xóa mọi .tmp theo mtime đơn thuần. Kiểm tra task state, process ownership, lease và tuổi tối thiểu theo policy. Temp không rõ nguồn gốc chuyển quarantine thay vì xóa mù quáng.

## 36. Quarantine file hỏng

Khi record checksum sai hoặc header không hợp lệ:

1. Không decode/trả payload như object hợp lệ.
2. Ghi integrity event với object ID, path logic và error code.
3. Giữ file gốc nếu cần điều tra.
4. Copy/hash vào evidence area theo policy.
5. Có thể move file sang quarantine dưới lock nếu protocol cho phép.
6. Không tạo object rỗng thay thế cùng ID.
7. Khôi phục từ backup hoặc rebuild theo recovery plan.

Một lỗi đọc không nên bị chuyển thành NotFound. Corruption cần hiển thị riêng để caller không ghi đè bằng dữ liệu mặc định.

## 37. Backup repository

Backup cần một snapshot nhất quán. Có thể:

- Pin immutable generation.
- Tạm dừng writer hoặc dùng journal high-water mark.
- Copy object files theo shard.
- Capture metadata/index checkpoint.
- Ghi catalog, file count, byte count và checksum.
- Verify backup trước khi release pin.

Nếu object files mutable và writer tiếp tục thay file trong lúc scan, backup có thể trộn revision. Ghi rõ snapshot point và replay log cần thiết.

## 38. Restore và migration

Restore vào staging root riêng. Verify repository ID, format version, schema, object ID/path mapping, checksum, file count và index references trước cutover.

Migration format nên tạo file mới hoặc generation mới. Không sửa hàng triệu object tại chỗ mà không có checkpoint, progress và rollback plan. Reader phải biết schema versions được hỗ trợ trong giai đoạn rolling deployment.

## 39. Performance và filesystem limits

Mỗi object là một file nên chi phí metadata có thể đáng kể:

- Inode/MFT entries.
- Directory lookup và enumeration.
- Open/close system calls.
- Per-file ACL/metadata.
- Backup file count.
- Antivirus/indexer overhead.
- Network round trips trên shared filesystem.

Benchmark theo object size distribution, read/write ratio, shard count, concurrency, filesystem type và cache state. Đo p50/p95/p99, IOPS, metadata latency, open handles, disk usage và recovery scan time.

Nếu số object tăng nhanh, có thể chuyển sang pack files/segment store hoặc database; migration cần mapping và verification.

## 40. File descriptor và batching

Không mở hàng nghìn FileChannel cùng lúc nếu không cần. Dùng try-with-resources và đóng channel sớm. Batch reads có thể giảm overhead nhưng phải giới hạn số handle và byte in flight.

Không giữ channel mở vô thời hạn chỉ để tránh open cost nếu điều đó làm cạn handles hoặc cản trở delete/replace trên Windows. Cache metadata thay vì cache vô hạn channel khi phù hợp.

## 41. Repository interface và separation of concerns

Tách các phần:

- ObjectId codec: parse và validate ID.
- Path mapper: map ID tới shard/path.
- Record codec: serialize payload.
- Envelope codec: format/revision/checksum.
- Storage engine: open/read/write/move/force.
- Lock manager: JVM và process coordination.
- Index manager: derived indexes.
- Repository service: business semantics.
- Recovery/maintenance: scan, verify, quarantine, rebuild.

Tách lớp giúp test từng contract và thay provider mà không làm business code biết filesystem details.

## 42. Java: interface repository tối giản

~~~java
import java.util.Optional;
import java.util.UUID;

interface FileRepository<T> {
    Optional<Stored<T>> find(UUID id) throws Exception;

    void create(UUID id, T value) throws Exception;

    Stored<T> update(
        UUID id,
        long expectedRevision,
        T replacement
    ) throws Exception;

    void delete(UUID id, long expectedRevision) throws Exception;
}
~~~

Interface này cố ý dùng expected revision cho update/delete để tránh lost update. Exception thực tế nên phân loại NotFound, Conflict, CorruptRecord, UnsupportedVersion và StorageUnavailable.

## 43. Test repository theo contract

Unit tests:

- ID validation và path mapping.
- Envelope encode/decode.
- Schema/format version.
- Length limit và checksum mismatch.
- Create-only semantics.
- Revision conflict.
- Temp cleanup khi write fail.
- NotFound khác CorruptRecord.

Integration tests:

- Atomic replace trên filesystem đích.
- Reader giữ handle khi update.
- Hai thread và hai process cùng update.
- FileLock behavior.
- Disk full/permission denied.
- Crash trước/sau force và move.
- Temp/orphan recovery.
- Index rebuild.
- Backup/restore staging.
- Shard directory growth.

Test phải xác minh nội dung và revision, không chỉ assert không có exception.

## 44. Observability và vận hành

Theo dõi:

- Object count và count mỗi shard.
- Object size distribution.
- Read/write latency.
- Conflict rate.
- Checksum failure/corrupt count.
- Open channel/handle count.
- Lock wait/hold duration.
- Atomic move failure.
- Temp/orphan count.
- Index lag/rebuild duration.
- Backup age và verification status.
- Disk free space và inode usage.

Log object ID opaque, revision, operation ID và error code. Tránh log payload hoặc path chứa PII. Corruption và permission failure cần alert riêng; không gộp tất cả thành read failure.

## 45. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng object ID làm path trực tiếp | Traversal và path collision | Validate/encode ID |
| Một directory chứa mọi file | Metadata/listing chậm | Sharding |
| Ghi đè active bằng truncate | Reader thấy partial | Temp + atomic publish |
| Không có revision | Lost update | Optimistic concurrency |
| Check revision ngoài lock | Hai writer cùng commit | Check trong critical section |
| Chỉ có JVM lock | Process khác vẫn ghi | FileLock/coordinator |
| Xóa lock file đang dùng | Split lock identity | Giữ lock file ổn định |
| Index là source of truth | Index stale làm mất object | Object record là source |
| Update object và index riêng | Crash tạo inconsistency | Outbox/journal/rebuild |
| Bắt mọi IOException thành NotFound | Che corruption/permission | Error taxonomy |
| Đọc file không giới hạn | Heap exhaustion | Size limits |
| Dựa vào mtime cleanup temp | Xóa temp của writer còn sống | Lease/task ownership |
| Giả định atomic move portable | Replace không đúng contract | Test provider |
| Dùng cho transaction nhiều object | Partial commit | Journal/DB |
| Không benchmark file count | Metadata bottleneck | Load test và migration threshold |

## 46. Quy trình triển khai

1. Xác định object size, count, access pattern và consistency needs.
2. Định nghĩa repository API và error taxonomy.
3. Chọn object ID opaque, canonical và không tái sử dụng.
4. Thiết kế shard mapping ổn định.
5. Định nghĩa envelope, format/schema version và checksum.
6. Implement bounded read và validate trước decode.
7. Implement create-only và temp-plus-atomic-replace.
8. Thêm revision check dưới lock.
9. Chọn JVM lock và process coordination phù hợp provider.
10. Xây index dẫn xuất cùng outbox/rebuild protocol.
11. Định nghĩa tombstone, cleanup và quarantine.
12. Xây backup/restore snapshot và migration.
13. Thêm metrics, alert và startup recovery.
14. Test concurrency, crash, permission, corruption và scale.
15. Đặt ngưỡng chuyển mô hình khi file count hoặc transaction needs vượt giới hạn.

## Checklist thiết kế

Trước khi đưa file repository vào production:

- Object ID có grammar chặt và không chứa path syntax?
- Path mapper có shard ổn định và root containment?
- Directory count được giới hạn và đo?
- Record envelope có magic, version, ID, revision, length và checksum?
- Payload/schema có version và migration policy?
- Reader có giới hạn file size trước allocate?
- NotFound khác corruption và permission failure?
- Writer dùng temp cùng filesystem, force và publish có kiểm soát?
- Atomic move đã test trên provider đích?
- Revision check nằm trong lock?
- Multi-process lock/fencing có phù hợp deployment không?
- Lock file có được giữ ổn định?
- Index có thể rebuild từ object files?
- Multi-object update có transaction/journal protocol?
- Delete có tombstone/retention/reference gate?
- Temp/orphan/quarantine có recovery policy?
- Backup có snapshot point và checksum?
- Restore vào staging và verify trước cutover?
- Metrics có object count, shard size, latency, corruption và lock wait?
- Có benchmark và migration threshold khi file count tăng?

## Kết luận

Repository một file cho mỗi đối tượng tạo ra cách truy cập đơn giản theo ID và cho phép thay thế từng record độc lập. Để đáng tin cậy, nó cần ID không thể trở thành path tùy ý, shard có quy tắc ổn định, envelope có version và integrity check, bounded reads, atomic publication và revision check dưới coordination lock.

Index nên là dữ liệu dẫn xuất có thể rebuild; delete cần lifecycle/tombstone; backup phải pin một snapshot nhất quán; corruption cần được phân biệt với NotFound. Atomic replace từng file không cung cấp transaction giữa nhiều object. Nếu workload cần nhiều truy vấn, nhiều object transaction hoặc số lượng file quá lớn, cần cân nhắc pack/segment store hoặc database.

Hãy benchmark trên filesystem triển khai thật và theo dõi metadata latency, file count, lock contention, backup duration cùng recovery time. Khi repository contract, path mapping, concurrency, integrity và lifecycle được định nghĩa rõ, mô hình một file cho mỗi object có thể vận hành dự đoán được và phục hồi có kiểm soát.

