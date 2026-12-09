# Cập nhật bản ghi mà vẫn giữ bản cũ khi ghi thất bại

## Mục tiêu của bài thực hành

Bài thực hành xây dựng một luồng cập nhật record trên filesystem với yêu cầu: nếu quá trình chuẩn bị dữ liệu mới thất bại, reader vẫn đọc được bản cũ. Người học tích hợp các kỹ thuật đã học trong module DATA_PERSISTENCE_FILE_PERSISTENCE: Path và Files, record envelope, checksum, FileChannel.force, atomic move, khóa liên tiến trình, revision, crash recovery, backup và kiểm thử fault injection.

Ta sẽ lưu mỗi revision thành một file bất biến. Một file CURRENT pointer xác định revision đang hoạt động. Khi cập nhật, repository ghi file version mới vào cùng filesystem, force và xác minh nội dung, sau đó mới thay CURRENT bằng một pointer mới. Thao tác publish pointer là commit point. Các version cũ được giữ lại trong thời gian retention hoặc khi còn reader pin.

Cách tổ chức này giúp phân biệt rõ hai trạng thái: dữ liệu mới đã được chuẩn bị nhưng chưa active; và dữ liệu mới đã được publish thành công. Nếu lỗi trước commit point, CURRENT vẫn trỏ bản cũ. Nếu process crash sau commit nhưng trước khi trả response, recovery đọc CURRENT để xác định update đã commit hay chưa.

Bài thực hành gồm:

- Thiết kế layout object directory và version file.
- Định nghĩa record envelope và CURRENT pointer.
- Đọc record hiện tại và xác minh integrity.
- Kiểm tra expected revision dưới lock.
- Ghi version mới vào temp, force và verify.
- Publish version và CURRENT theo thứ tự.
- Giữ bản cũ khi write/verify/publish thất bại.
- Phân loại lỗi trước commit, lỗi sau commit và trạng thái không xác định.
- Inject lỗi tại từng điểm và kiểm tra recovery.
- Kiểm thử đồng thời, crash và durability.
- Xây dựng checklist vận hành và mở rộng.

Các ví dụ Java dùng Java 11 trở lên. Một số semantics của atomic replacement và directory durability phụ thuộc filesystem provider; phải xác minh trên môi trường triển khai.

## 1. Bài toán cần giải quyết

Giả sử object có ID cố định và đang ở revision 12. Một request muốn cập nhật payload thành revision 13. Nếu code mở file active bằng TRUNCATE_EXISTING rồi ghi dữ liệu mới, reader có thể gặp file rỗng hoặc payload mới chỉ được ghi một phần khi disk full, process crash hoặc I/O error.

Yêu cầu của bài:

1. Revision 12 vẫn đọc được trong lúc tạo revision 13.
2. Reader không thấy revision 13 trước khi file mới hoàn chỉnh.
3. Nếu serialize, write, force hoặc verify thất bại, revision 12 vẫn là active.
4. Chỉ một writer được quyết định revision tiếp theo tại một thời điểm.
5. Reader đọc pointer một lần và dùng đúng version đã chọn.
6. Sau crash, repository xác định được update đã commit hay chưa.
7. Không xóa revision cũ trước khi reader và rollback policy cho phép.

## 2. Thiết kế theo immutable version và CURRENT pointer

Layout cho một object:

~~~text
repository/
  objects/
    7a/
      7a4c...object-id/
        CURRENT
        versions/
          rev-0000000000000012-<version-id>.rec
          rev-0000000000000013-<version-id>.rec
        temp/
  locks/
    <object-id>.lck
~~~

- CURRENT chứa revision, version ID và digest của record đang active.
- versions chứa các record hoàn chỉnh, không sửa tại chỗ.
- temp chứa file đang được tạo; reader không bao giờ scan thư mục này.
- locks chứa lock file ổn định, tách khỏi file version.
- version cũ được giữ cho reader đã pin và rollback window.

Object ID được validate trước khi tạo path. Version ID là UUID do repository tạo, không nhận từ request.

## 3. Commit point của update

~~~text
Đọc CURRENT revision 12
          |
          v
Validate expectedRevision = 12
          |
          v
Serialize revision 13
          |
          v
Ghi temp version file
          |
          v
force(true) + verify checksum
          |
          v
Atomic move temp -> immutable version 13
          |
          v
Ghi temp CURRENT trỏ version 13
          |
          v
force(true) + verify pointer
          |
          v
Atomic replace CURRENT  <--- COMMIT POINT
          |
          v
Trả revision 13
~~~

Trước commit point, reader mới vẫn chọn revision 12. Sau commit point, reader mới chọn revision 13. Version 12 vẫn tồn tại để reader cũ tiếp tục đọc và để rollback theo policy.

Atomic replace CURRENT cần được hỗ trợ và kiểm thử trên provider đích. Nếu provider không đáp ứng contract, repository phải từ chối triển khai hoặc dùng một cơ chế publish khác đã được thiết kế; không fallback sang copy/delete.

## 4. Vì sao ghi version trước pointer?

Nếu pointer được publish trước khi version file hoàn chỉnh, reader có thể chọn một file chưa tồn tại hoặc còn partial. Vì vậy thứ tự bắt buộc là:

1. Ghi version file.
2. Force version file.
3. Verify version file.
4. Publish tên version file bất biến.
5. Ghi và force pointer tạm.
6. Atomic replace CURRENT.

Nếu crash sau bước 4 nhưng trước bước 6, version mới là orphan chưa active. CURRENT vẫn trỏ version cũ. Orphan có thể được phát hiện và cleanup sau khi kiểm tra task state.

## 5. Failure boundary và trạng thái update

| Điểm lỗi | Trạng thái mong đợi |
|---|---|
| Serialize thất bại | CURRENT cũ |
| Tạo temp thất bại | CURRENT cũ |
| Ghi temp version thất bại | CURRENT cũ; temp partial |
| Force version thất bại | CURRENT cũ; temp partial |
| Verify checksum thất bại | CURRENT cũ |
| Install version thất bại | CURRENT cũ; có thể có orphan |
| Ghi temp pointer thất bại | CURRENT cũ; version mới chưa active |
| Force pointer thất bại | CURRENT cũ; pointer temp không được publish |
| Atomic replace CURRENT thành công | Revision mới active |
| Crash sau replace, trước response | Cần đọc CURRENT để xác định đã commit |
| Kết quả move không xác định | Reconcile CURRENT dưới lock; không đoán |

Không phải mọi IOException đều chứng minh operation chưa xảy ra. Khi lỗi xảy ra đúng quanh atomic move, trạng thái có thể cần đọc lại từ durable metadata để phân loại.

## 6. Record envelope

Một record cần header có thể validate trước khi decode payload:

~~~text
magic             4 bytes
formatVersion     4 bytes
revision          8 bytes
payloadLength     4 bytes
payload           payloadLength bytes
sha256            32 bytes
~~~

Digest bao phủ magic, format version, revision, payload length và payload. CURRENT cũng lưu digest của toàn bộ record bytes. Hai lớp này giúp kiểm tra pointer có trỏ đúng version và record có framing hợp lệ.

Giới hạn payload trong bài là 16 MiB để ví dụ đơn giản. Production phải chọn giới hạn theo workload và validate mọi length trước allocate.

## 7. Pointer format

CURRENT là binary record có kích thước cố định:

~~~text
magic             4 bytes
pointerVersion    4 bytes
revision          8 bytes
versionUuid       16 bytes
recordSha256      32 bytes
~~~

Tổng cộng 64 bytes. Tên version file được tính từ revision và UUID, không lấy path tùy ý trong pointer. Ví dụ:

~~~text
rev-0000000000000013-8d4b...uuid.rec
~~~

Reader parse pointer, kiểm tra magic/version/revision, tạo filename theo quy tắc, mở version file và xác minh digest. Nếu CURRENT không hợp lệ, báo corruption/recovery-required; không tự chọn file có revision lớn nhất.

## 8. Object ID và path mapping

Dùng UUID làm object ID. Bỏ dấu gạch nối tạo 32 ký tự hex lowercase; hai ký tự đầu dùng làm shard:

~~~java
import java.nio.file.Path;
import java.util.UUID;

static Path objectDirectory(Path objectsRoot, UUID id) {
    String hex = id.toString().replace("-", "");
    return objectsRoot.resolve(hex.substring(0, 2)).resolve(hex);
}
~~~

Không nhận raw path từ caller. Repository validate UUID, resolve dưới root đã cấu hình và bảo vệ ancestor directories khỏi sửa đổi trái phép. normalize chỉ kiểm tra lexical path, không giải quyết symlink race.

## 9. Tạo thư mục object

Khi tạo object lần đầu, tạo shard directory, object directory, versions và temp. Kiểm tra object directory không phải symlink trái policy và nằm dưới repository root. Với service chạy trong môi trường nhiều người dùng, quyền trên parent directory phải ngăn user không tin cậy thay directory giữa check và open.

Lock file nên được tạo trong locks root ổn định. Không xóa lock file trong khi repository đang hoạt động.

## 10. Hash SHA-256

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 không có trong runtime", e);
    }
}
~~~

SHA-256 phát hiện byte thay đổi nếu digest tham chiếu được bảo vệ. Nó không tự xác thực người tạo file. Nếu attacker có thể sửa cả record lẫn CURRENT, cần MAC/signature hoặc metadata được bảo vệ bằng quyền và key riêng.

## 11. Encode record có giới hạn và kiểm tra overflow

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

static final int RECORD_MAGIC = 0x46505231;
static final int RECORD_FORMAT = 1;
static final int MAX_PAYLOAD = 16 * 1024 * 1024;
static final int DIGEST_LENGTH = 32;
static final int RECORD_HEADER = 4 + 4 + 8 + 4;

static byte[] encodeRecord(long revision, byte[] payload) {
    if (revision < 1 || payload == null || payload.length > MAX_PAYLOAD) {
        throw new IllegalArgumentException("Record input không hợp lệ");
    }

    final int bodyLength;
    try {
        bodyLength = Math.addExact(RECORD_HEADER, payload.length);
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException("Record quá lớn", overflow);
    }

    ByteBuffer body = ByteBuffer.allocate(bodyLength)
        .order(ByteOrder.BIG_ENDIAN);

    body.putInt(RECORD_MAGIC);
    body.putInt(RECORD_FORMAT);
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

Không cast length từ file không tin cậy sang int trước khi kiểm tra giới hạn. Với format thực tế, nên dùng long để kiểm tra size, xác thực header và giới hạn payload trước khi allocate buffer.

## 12. Decode và verify record

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.util.Arrays;

static byte[] decodeRecord(byte[] encoded, long expectedRevision)
        throws IOException {

    if (encoded == null
            || encoded.length < RECORD_HEADER + DIGEST_LENGTH
            || encoded.length > RECORD_HEADER + MAX_PAYLOAD + DIGEST_LENGTH) {
        throw new IOException("Record size không hợp lệ");
    }

    int bodyLength = encoded.length - DIGEST_LENGTH;
    byte[] body = Arrays.copyOfRange(encoded, 0, bodyLength);
    byte[] storedDigest = Arrays.copyOfRange(
        encoded, bodyLength, encoded.length
    );

    if (!MessageDigest.isEqual(storedDigest, sha256(body))) {
        throw new IOException("Record checksum mismatch");
    }

    ByteBuffer input = ByteBuffer.wrap(body).order(ByteOrder.BIG_ENDIAN);
    int magic = input.getInt();
    int format = input.getInt();
    long revision = input.getLong();
    int payloadLength = input.getInt();

    if (magic != RECORD_MAGIC || format != RECORD_FORMAT) {
        throw new IOException("Record format không được hỗ trợ");
    }
    if (revision != expectedRevision || revision < 1) {
        throw new IOException("Record revision không khớp");
    }
    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD
            || payloadLength != input.remaining()) {
        throw new IOException("Payload length không hợp lệ");
    }

    byte[] payload = new byte[payloadLength];
    input.get(payload);
    return payload;
}
~~~

Parser kiểm tra checksum trước khi trả payload, sau đó kiểm tra format, revision và length. Production code cần phân loại CorruptRecord và UnsupportedVersion riêng để operator biết cần repair hay nâng cấp reader.

## 13. Pointer data structure

~~~java
import java.util.UUID;

final class CurrentPointer {
    final long revision;
    final UUID versionId;
    private final byte[] recordDigest;

    CurrentPointer(long revision, UUID versionId, byte[] recordDigest) {
        if (revision < 1 || versionId == null
                || recordDigest == null || recordDigest.length != 32) {
            throw new IllegalArgumentException("Pointer không hợp lệ");
        }
        this.revision = revision;
        this.versionId = versionId;
        this.recordDigest = recordDigest.clone();
    }

    byte[] recordDigest() {
        return recordDigest.clone();
    }
}
~~~

Clone digest để caller không thể thay đổi nội dung pointer sau khi tạo. Khi so sánh pointer, so sánh revision, version ID và digest; không chỉ so revision.

## 14. Encode pointer cố định 64 bytes

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

static final int POINTER_MAGIC = 0x46504331;
static final int POINTER_FORMAT = 1;
static final int POINTER_BYTES = 64;

static byte[] encodePointer(CurrentPointer pointer) {
    ByteBuffer output = ByteBuffer.allocate(POINTER_BYTES)
        .order(ByteOrder.BIG_ENDIAN);

    output.putInt(POINTER_MAGIC);
    output.putInt(POINTER_FORMAT);
    output.putLong(pointer.revision);
    output.putLong(pointer.versionId.getMostSignificantBits());
    output.putLong(pointer.versionId.getLeastSignificantBits());
    output.put(pointer.recordDigest());
    return output.array();
}

static CurrentPointer decodePointer(byte[] bytes) throws IOException {
    if (bytes == null || bytes.length != POINTER_BYTES) {
        throw new IOException("CURRENT length không hợp lệ");
    }

    ByteBuffer input = ByteBuffer.wrap(bytes).order(ByteOrder.BIG_ENDIAN);
    if (input.getInt() != POINTER_MAGIC
            || input.getInt() != POINTER_FORMAT) {
        throw new IOException("CURRENT format không hợp lệ");
    }

    long revision = input.getLong();
    UUID versionId = new UUID(input.getLong(), input.getLong());
    byte[] digest = new byte[32];
    input.get(digest);

    if (revision < 1) {
        throw new IOException("CURRENT revision không hợp lệ");
    }
    return new CurrentPointer(revision, versionId, digest);
}
~~~

Đây là format mẫu cố định. Nếu thay đổi layout, tăng pointer format version và giữ reader tương thích trong thời gian migration.

## 15. Tạo tên version file từ metadata đã validate

~~~java
import java.util.Locale;

static String versionFileName(CurrentPointer pointer) {
    return String.format(
        Locale.ROOT,
        "rev-%020d-%s.rec",
        pointer.revision,
        pointer.versionId
    );
}
~~~

Filename được tạo từ long revision dương và UUID. Reader không lấy chuỗi path tùy ý từ file CURRENT. Nếu dùng format pointer khác có filename field, phải validate grammar nghiêm ngặt và cấm separator, absolute path, dot component và reserved name.

## 16. Đọc file với giới hạn

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readBounded(Path path, int maxBytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ,
            LinkOption.NOFOLLOW_LINKS)) {

        long size = channel.size();
        if (size < 0 || size > maxBytes) {
            throw new IOException("File vượt giới hạn đọc");
        }

        ByteBuffer buffer = ByteBuffer.allocate((int) size);
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("File kết thúc sớm");
            }
            if (count == 0) {
                throw new IOException("Đọc file không tiến triển");
            }
        }
        return buffer.array();
    }
}
~~~

Version file là immutable sau khi publish nên size không đổi theo protocol. Directory và file phải được bảo vệ khỏi process không tin cậy; NOFOLLOW_LINKS không bảo vệ mọi ancestor path khỏi TOCTOU.

## 17. Đọc CURRENT và version đang active

Reader:

1. Đọc CURRENT đúng một lần.
2. Decode pointer và validate revision/version ID.
3. Tạo version filename từ pointer.
4. Đọc version file với size limit.
5. So sánh SHA-256 toàn file với pointer digest.
6. Decode record và xác minh revision khớp.
7. Trả payload cùng revision.

Không đọc CURRENT lần nữa giữa request. Version cũ phải được giữ cho reader đã chọn pointer cũ. Bài thực hành chưa triển khai garbage collection; không xóa version cũ trong khi reader có thể còn dùng.

## 18. Verify digest toàn record

~~~java
static void verifyPointerRecord(
        CurrentPointer pointer,
        byte[] encodedRecord) throws IOException {

    byte[] actual = sha256(encodedRecord);
    if (!MessageDigest.isEqual(pointer.recordDigest(), actual)) {
        throw new IOException("CURRENT trỏ tới record có digest sai");
    }

    decodeRecord(encodedRecord, pointer.revision);
}
~~~

Pointer digest và checksum bên trong record có mục đích bổ sung. Digest trong pointer xác nhận pointer tham chiếu đúng bytes; checksum trong record xác nhận framing và payload của record.

## 19. Ghi file temp và force

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeForced(Path temp, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written <= 0) {
                throw new IOException("Ghi file không tiến triển");
            }
        }
        channel.force(true);
    }
}
~~~

Temp được tạo trước bằng Files.createTempFile trong đúng directory. Sau force, đóng channel trước khi move. force(true) yêu cầu force content và metadata của file theo khả năng provider; không tự đảm bảo directory entry sau rename đã bền vững trên mọi filesystem.

## 20. Cài version file bất biến

Version target có UUID mới nên không được tồn tại. Tạo temp trong versions directory, ghi/force/verify, sau đó move atomically sang tên version cuối.

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void installVersion(Path temp, Path versionTarget)
        throws IOException {
    try {
        Files.move(temp, versionTarget, StandardCopyOption.ATOMIC_MOVE);
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Không hỗ trợ atomic install version", e);
    }
}
~~~

Không dùng REPLACE_EXISTING cho version target duy nhất. Nếu target đã tồn tại, coi là collision hoặc state cần reconcile; không âm thầm ghi đè một version bất biến.

## 21. Publish CURRENT

Pointer temp phải nằm cùng directory với CURRENT để có cơ hội atomic replacement trên cùng filesystem:

~~~java
static void publishCurrent(
        Path objectDirectory,
        Path currentPath,
        byte[] pointerBytes) throws IOException {

    Path temp = Files.createTempFile(
        objectDirectory, ".CURRENT-", ".tmp"
    );
    boolean moved = false;

    try {
        writeForced(temp, pointerBytes);
        decodePointer(readBounded(temp, POINTER_BYTES));

        try {
            Files.move(
                temp,
                currentPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Không hỗ trợ atomic CURRENT replace", e);
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Behavior của ATOMIC_MOVE khi target đã tồn tại phụ thuộc provider; một số provider có thể không thực hiện replacement theo cách mong muốn. Phải có integration test trên filesystem đích. Nếu provider không đáp ứng, không tuyên bố update an toàn chỉ dựa trên code này.

## 22. Chuẩn bị update mới

Khi bắt đầu update revision 12 thành 13:

1. Lấy object lock.
2. Đọc CURRENT.
3. Đọc và verify version hiện tại.
4. So sánh expectedRevision với pointer revision.
5. Tính revision kế tiếp bằng Math.addExact.
6. Serialize payload và record envelope.
7. Tạo UUID version mới.
8. Tạo digest toàn record.
9. Tạo version target và pointer candidate.

Nếu expectedRevision không khớp, trả Conflict và không tạo file mới. Revision check phải nằm bên trong lock.

## 23. Ghi version mới trước khi thay CURRENT

Ghi record bytes vào temp trong versions directory. Sau write, force và close, đọc lại temp, verify checksum và revision. Nếu verify thất bại, không install version.

Sau khi verify, move temp sang version target bất biến. Từ đây version mới đã tồn tại nhưng chưa active. Nếu crash, CURRENT vẫn chỉ tới version cũ.

Không ghi file version mới trực tiếp bằng CREATE/TRUNCATE tại tên cuối. Reader hoặc recovery có thể nhìn thấy một tên cuối chứa bytes chưa hoàn chỉnh.

## 24. Tạo pointer candidate

Tạo CurrentPointer với:

- revision mới.
- UUID version mới.
- SHA-256 của toàn bộ record bytes.

Encode pointer, ghi vào temp trong object directory, force và decode lại để xác minh. Chỉ sau khi pointer temp hợp lệ mới thử atomic replace CURRENT.

Nếu ghi pointer temp lỗi, version mới chưa active. Giữ CURRENT cũ và để orphan version được cleanup sau theo task có identity.

## 25. Commit và kết quả trả về

Atomic replace CURRENT là commit point về visibility. Khi move trả thành công, update đã publish. Reader mới đọc CURRENT sẽ chọn version mới; reader đã đọc pointer cũ tiếp tục đọc version cũ.

Không xóa version cũ trong update path. Cleanup là một tác vụ riêng, phải xét reader pin, backup, rollback và retention.

Nếu lỗi xảy ra sau commit point nhưng trước khi trả response, client có thể không biết update đã thành công. Dùng operation ID/idempotency key hoặc cho client đọc lại revision để resolve.

## 26. Reconcile khi atomic move ném IOException

Một IOException quanh pointer move không luôn chứng minh CURRENT chưa thay đổi. Dưới cùng object lock:

1. Đọc lại CURRENT.
2. Nếu pointer khớp candidate mới, coi update đã commit.
3. Nếu pointer vẫn khớp pointer cũ, coi update chưa commit và trả lỗi ban đầu.
4. Nếu CURRENT không đọc được hoặc trỏ một state khác, chuyển RecoveryRequired.
5. Giữ cả version cũ và version mới cho tới khi reconcile hoàn tất.

Không xóa version mới ngay trong catch. Nếu move thực tế đã commit nhưng exception được báo, xóa version sẽ làm CURRENT trỏ tới file thiếu.

## 27. Skeleton orchestration của update

~~~java
interface FailureInjector {
    void hit(String point) throws IOException;
}

static void updateUnderLock(
        Path objectDirectory,
        Path versionsDirectory,
        Path currentPath,
        long expectedRevision,
        byte[] newPayload,
        FailureInjector faults) throws IOException {

    CurrentPointer oldPointer = decodePointer(
        readBounded(currentPath, POINTER_BYTES)
    );

    byte[] oldBytes = readBounded(
        versionsDirectory.resolve(versionFileName(oldPointer)),
        RECORD_HEADER + MAX_PAYLOAD + DIGEST_LENGTH
    );
    verifyPointerRecord(oldPointer, oldBytes);

    if (oldPointer.revision != expectedRevision) {
        throw new IOException("Revision conflict");
    }

    final long nextRevision;
    try {
        nextRevision = Math.addExact(oldPointer.revision, 1L);
    } catch (ArithmeticException overflow) {
        throw new IOException("Revision exhausted", overflow);
    }

    byte[] newRecord = encodeRecord(nextRevision, newPayload);
    byte[] newDigest = sha256(newRecord);
    UUID versionId = UUID.randomUUID();

    CurrentPointer candidate =
        new CurrentPointer(nextRevision, versionId, newDigest);

    String versionName = versionFileName(candidate);
    Path versionTarget = versionsDirectory.resolve(versionName);
    Path versionTemp = Files.createTempFile(
        versionsDirectory, ".version-", ".tmp"
    );
    Path pointerTemp = null;

    try {
        writeForced(versionTemp, newRecord);
        faults.hit("AFTER_VERSION_FORCE");

        byte[] verified = readBounded(
            versionTemp,
            RECORD_HEADER + MAX_PAYLOAD + DIGEST_LENGTH
        );
        verifyPointerRecord(candidate, verified);
        faults.hit("AFTER_VERSION_VERIFY");

        installVersion(versionTemp, versionTarget);
        faults.hit("AFTER_VERSION_INSTALL");

        pointerTemp = Files.createTempFile(
            objectDirectory, ".CURRENT-", ".tmp"
        );
        writeForced(pointerTemp, encodePointer(candidate));
        decodePointer(readBounded(pointerTemp, POINTER_BYTES));
        faults.hit("AFTER_POINTER_FORCE");

        try {
            Files.move(
                pointerTemp,
                currentPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (IOException moveFailure) {
            CurrentPointer observed;
            try {
                observed = decodePointer(
                    readBounded(currentPath, POINTER_BYTES)
                );
            } catch (IOException readFailure) {
                moveFailure.addSuppressed(readFailure);
                throw new IOException(
                    "RecoveryRequired: không xác định được CURRENT",
                    moveFailure
                );
            }

            if (samePointer(observed, candidate)) {
                return; // Commit đã xảy ra; response có thể bị trễ/lỗi.
            }
            if (samePointer(observed, oldPointer)) {
                throw moveFailure; // Commit chưa xảy ra; bản cũ còn active.
            }

            throw new IOException(
                "RecoveryRequired: CURRENT không khớp old hoặc candidate",
                moveFailure
            );
        }

        faults.hit("AFTER_CURRENT_COMMIT");
    } finally {
        deleteTempBestEffort(versionTemp);
        if (pointerTemp != null) {
            deleteTempBestEffort(pointerTemp);
        }
    }
}
~~~

Đây là skeleton orchestration, không phải class hoàn chỉnh. Caller phải giữ object lock xuyên suốt; imports, samePointer và repository exception types được bổ sung theo project. FailureInjector chỉ dùng trong test. Nếu fault được inject sau CURRENT commit, task đã commit dù method có thể ném lỗi; caller phải reconcile bằng CURRENT trước khi retry.

Hàm deleteTempBestEffort bên dưới phải ghi cleanup failure vào log/metric nhưng không được biến một update đã commit thành kết quả thất bại. Nếu cleanup không thành công, giữ artifact để janitor xử lý sau; không xóa version target candidate trong nhánh mơ hồ.

~~~java
static void deleteTempBestEffort(Path path) {
    try {
        Files.deleteIfExists(path);
    } catch (IOException cleanupFailure) {
        System.getLogger("FileRepository").log(
            System.Logger.Level.WARNING,
            "Không cleanup được temp artifact: " + path.getFileName(),
            cleanupFailure
        );
    }
}
~~~

## 28. So sánh pointer

~~~java
import java.security.MessageDigest;

static boolean samePointer(CurrentPointer left, CurrentPointer right) {
    return left.revision == right.revision
        && left.versionId.equals(right.versionId)
        && MessageDigest.isEqual(
            left.recordDigest(),
            right.recordDigest()
        );
}
~~~

So sánh cả UUID và digest ngăn nhận nhầm một candidate khác có cùng revision. Revision đơn lẻ không đủ nếu recovery hoặc migration có thể tạo nhiều candidate.

## 29. Khóa update theo object

Mọi update cho cùng object phải đi qua một lock manager dùng chung trong JVM và một process lock nếu deployment có nhiều process.

Thứ tự lock:

1. JVM striped lock.
2. OS FileLock trên lock file ổn định.
3. Đọc CURRENT và kiểm tra revision.
4. Thực hiện toàn bộ commit protocol.
5. Nhả FileLock.
6. Nhả JVM lock.

Mọi repository instance trong cùng JVM dùng cùng lock registry. Nếu mỗi instance tạo ReentrantLock riêng, FileChannel.lock có thể ném OverlappingFileLockException khi hai thread cùng JVM khóa cùng file.

## 30. FileLock và giới hạn provider

FileLock phụ thuộc OS/filesystem và có thể advisory. NFS/SMB, container volume và shared storage cần test riêng. Không xóa/recreate lock file trong khi repository đang chạy, vì process có thể khóa hai file object khác nhau.

Nếu nhiều host cùng cập nhật object, cần xác minh semantics lock trên đúng backend hoặc dùng coordinator có fencing token. Không dựa vào lease timestamp đơn thuần để ngăn worker stale commit.

## 31. Reader cũ và reader mới

Reader phải đọc CURRENT một lần rồi mở version immutable được pointer chỉ tới. Reader cũ đã giữ pointer revision 12 có thể tiếp tục đọc version 12. Reader mới sau commit đọc revision 13.

Không được xóa version 12 ngay sau commit. Cần reader pin/lease, reference tracking hoặc retention window có giới hạn và policy rõ. Bài thực hành giữ mọi version; garbage collection được tách thành bài vận hành riêng.

## 32. Vì sao bản cũ không bị ghi đè?

Trong protocol này, revision 12 là file immutable. Update không mở file revision 12 bằng WRITE hoặc TRUNCATE. Nó tạo một file revision 13 khác. Nếu ghi revision 13 thất bại, revision 12 vẫn nguyên vẹn.

CURRENT là file duy nhất được thay. Nó được tạo hoàn chỉnh ở temp, force và publish bằng atomic replacement. Vì vậy reader thấy pointer cũ hoặc pointer mới theo contract provider, không thấy pointer đang ghi dở.

## 33. Failure injection

FailureInjector cho phép dừng update tại các điểm:

- Trước khi tạo version temp.
- Sau khi ghi một phần version temp.
- Sau khi force version.
- Sau khi verify version.
- Sau khi install version.
- Sau khi ghi pointer temp.
- Sau khi force pointer.
- Ngay trước CURRENT replace.
- Ngay sau CURRENT replace.

Mỗi điểm phải có assertion riêng về CURRENT, version files, temp files và kết quả read. Không chỉ assert method ném exception.

## 34. Test ghi thất bại trước commit

Test giả lập write hoặc force version thất bại:

1. Tạo object revision 12.
2. Đọc và lưu digest version 12.
3. Inject IOException sau một phần write hoặc tại force.
4. Gọi update expectedRevision 12.
5. Xác minh update thất bại.
6. Đọc CURRENT và xác nhận revision vẫn là 12.
7. Đọc record active và xác nhận payload cũ.
8. Xác minh digest version 12 không đổi.
9. Xác minh temp partial không được reader chọn.
10. Cleanup temp theo job identity.

Đây là test cốt lõi của bài: lỗi khi chuẩn bị bản mới không làm mất bản đang hoạt động.

## 35. Test verify thất bại

Inject corruption vào temp sau khi write hoặc thay một byte trước verify. Verify checksum phải fail; version target chưa được install và CURRENT vẫn trỏ bản cũ.

Không tiếp tục publish pointer nếu checksum mismatch. Không tự sửa checksum để khớp bytes đã hỏng; điều đó chỉ che corruption.

## 36. Test install version thất bại

Inject AtomicMoveNotSupportedException hoặc permission failure khi move version temp sang tên cuối. CURRENT vẫn là bản cũ. Temp có thể còn hoặc đã được cleanup; version target không được coi là active.

Nếu provider không hỗ trợ atomic install, repository nên fail startup/preflight cho chế độ này. Không fallback copy file vào version target vì reader/recovery có thể thấy file partial.

## 37. Test pointer temp thất bại

Sau khi version 13 đã được install, inject lỗi khi ghi hoặc force pointer temp. CURRENT vẫn revision 12. Version 13 là orphan nhưng hoàn chỉnh và không active.

Recovery có thể nhận diện version không được CURRENT nào tham chiếu. Chỉ cleanup sau khi xác minh không có task đang tiếp tục, backup đang pin hoặc operation khác tham chiếu nó.

## 38. Test CURRENT replace thất bại

Giả lập provider từ chối atomic replacement khi CURRENT đã tồn tại. Đọc lại CURRENT dưới lock:

- Nếu pointer cũ vẫn còn, update chưa commit; trả lỗi và giữ revision cũ.
- Nếu pointer candidate đã xuất hiện, update đã commit; trả kết quả committed hoặc trạng thái có thể query.
- Nếu CURRENT không hợp lệ, báo RecoveryRequired và giữ mọi version.

Không bắt mọi IOException rồi mặc định "old record chắc chắn còn active". Reconcile là bắt buộc khi commit outcome không rõ.

## 39. Test crash sau version install

Terminate process sau khi version 13 đã được install nhưng trước khi CURRENT thay đổi. Sau restart:

- CURRENT vẫn trỏ revision 12.
- Version 12 đọc được.
- Version 13 tồn tại nhưng không active.
- Recovery phân loại version 13 là orphan candidate.
- Không tự chọn revision lớn nhất làm active.

Test này chứng minh version file mới có thể tồn tại mà chưa được commit.

## 40. Test crash sau CURRENT commit

Terminate process ngay sau atomic replace CURRENT nhưng trước khi trả response hoặc ghi audit success. Sau restart:

- CURRENT trỏ revision 13.
- Version 13 tồn tại và checksum hợp lệ.
- Revision 13 được xem là committed.
- Retry với operation ID phải nhận biết update đã hoàn tất hoặc revision conflict.
- Không ghi lại một revision khác chỉ vì client không nhận được response.

Đây là lý do commit marker phải là durable metadata có thể kiểm tra sau crash.

## 41. Test reader đồng thời

Dùng CountDownLatch để điều khiển:

1. Reader A đọc CURRENT revision 12 và giữ pointer.
2. Writer tạo và publish revision 13.
3. Reader B đọc CURRENT sau commit.
4. Reader A mở version 12.
5. Reader B mở version 13.
6. Cả hai xác minh digest và revision.

Kết quả hợp lệ: A đọc payload cũ, B đọc payload mới. Không reader nào thấy file partial hoặc payload không khớp pointer.

## 42. Test hai writer cùng expected revision

Hai writer cùng gửi expectedRevision 12:

- Writer A lấy lock, commit revision 13.
- Writer B lấy lock sau đó, đọc CURRENT revision 13.
- Writer B thấy expectedRevision 12 không còn khớp và trả Conflict.
- Không có hai version khác nhau cùng được publish làm revision 13.

Revision check phải nằm dưới lock. Nếu check ngoài lock, cả hai writer có thể cùng thấy revision 12 rồi cạnh tranh publish.

## 43. Test lỗi disk full và permission

Disk full có thể xuất hiện khi ghi temp version hoặc pointer temp. Permission có thể thay đổi giữa create và move. Test trên filesystem thực tế hoặc test volume có quota:

- Temp write partial.
- Force trả lỗi.
- Move bị AccessDeniedException.
- Volume read-only.
- Parent directory không có quyền create/delete.
- Hết inode hoặc quota nếu filesystem hỗ trợ.

Sau mỗi lỗi, xác minh CURRENT và old version. Không dùng mock duy nhất để kết luận hành vi disk/filesystem.

## 44. Test durability khác với process crash

Process kill test kiểm tra recovery khi process dừng đột ngột. Nó không mô phỏng đầy đủ power loss, controller cache hoặc filesystem journal replay.

Nếu yêu cầu chống mất điện:

- Force file version trước install.
- Force pointer temp trước replace.
- Xác định cách sync directory entry trên OS/provider mục tiêu.
- Kiểm tra mount options và storage cache policy.
- Dùng power-failure test hoặc fault-injection environment phù hợp.
- Ghi rõ durability guarantee thực tế.

Không tuyên bố force(true) trên file tự đảm bảo rename đã bền vững trên mọi filesystem.

## 45. Xử lý temp và orphan

Temp file có thể còn sau crash. Orphan version là version hoàn chỉnh nhưng không được CURRENT tham chiếu.

Cleanup phải:

- Chạy dưới maintenance task riêng.
- Xác định object ID và operation ID.
- Kiểm tra task state/lease.
- Đọc CURRENT và mọi metadata reference.
- Giữ version đang được reader/backup pin.
- Áp dụng retention/rollback window.
- Ghi audit trước khi xóa.

Không xóa file chỉ dựa trên suffix .tmp hoặc revision thấp hơn CURRENT. Một reader cũ có thể vẫn cần version trước.

## 46. Backup và restore

Backup phải capture CURRENT cùng version mà pointer tham chiếu và các artifact metadata cần thiết. Nếu backup nhiều object, dùng snapshot/pin hoặc journal high-water mark để tạo một điểm nhất quán.

Restore vào staging, verify pointer, version file, digest, record envelope và object identity. Chỉ publish staging sau khi validation đạt. Không restore trực tiếp đè lên active directory.

## 47. Index và outbox sau update

Nếu object có index phụ, commit record và index có thể không nguyên tử cùng nhau. Ghi outbox event hoặc journal entry gắn revision mới để indexer cập nhật idempotently.

Index entry nên chứa revision. Reader xác minh revision khi consistency yêu cầu. Nếu index update thất bại sau CURRENT commit, object update vẫn đã commit; index được rebuild/replay theo outbox. Không báo "old record restored" chỉ vì index update gặp lỗi sau commit.

## 48. API result và retry của client

API update nên phân biệt:

- Committed: CURRENT đã trỏ candidate.
- NotCommitted: CURRENT vẫn old pointer.
- Conflict: expected revision stale.
- Rejected: validation/permission/resource policy.
- RecoveryRequired: không xác định được commit outcome.

Nếu response bị mất sau commit, client query operation ID hoặc đọc revision hiện tại. Không retry mù với payload mới và expected revision cũ.

## 49. Observability

Ghi metrics/log:

- Object ID dạng opaque.
- Old revision và new revision.
- Operation ID.
- Bytes written.
- Temp write/force duration.
- Version install result.
- CURRENT publish duration.
- Commit outcome.
- Checksum failure.
- Conflict count.
- Orphan/temp count.
- Lock wait/hold time.
- RecoveryRequired count.
- Disk free space và quota.

Không log payload nhạy cảm. Alert riêng cho corruption, atomic move unsupported, repeated force failure và trạng thái commit không xác định.

## 50. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Truncate file active rồi ghi mới | Bản cũ mất trước khi bản mới hoàn chỉnh | Version file bất biến |
| Ghi CURRENT trước version | Reader trỏ file thiếu/partial | Install version trước |
| Không force temp | Data có thể chưa bền vững theo policy | Force trước publish |
| Không verify temp | Publish record hỏng | Decode/checksum trước commit |
| Xóa version cũ ngay | Reader cũ hoặc rollback bị lỗi | Pin và retention |
| Check revision ngoài lock | Lost update | Check dưới lock |
| Catch move error và giả định chưa commit | Có thể retry gây duplicate | Reconcile CURRENT |
| Retry không operation ID | Client tạo nhiều update | Idempotency/query result |
| Dùng tên version từ input | Path traversal/collision | UUID do repository tạo |
| Fallback copy/delete | Reader có thể thấy partial | Fail nếu atomic contract không đạt |
| Cleanup theo mtime | Xóa version còn được tham chiếu | Reference/lease-aware cleanup |
| Coi force file là directory durability | Mất entry sau power loss | Provider-specific directory sync |
| Index lỗi rồi rollback object | Rollback sai sau commit | Outbox và rebuild index |

## 51. Quy trình triển khai hoàn chỉnh

1. Validate object ID và resolve object directory.
2. Lấy JVM lock và process lock ổn định.
3. Đọc CURRENT đúng một lần.
4. Đọc version cũ, verify pointer digest và record checksum.
5. So sánh expectedRevision; conflict thì dừng.
6. Tính revision mới có kiểm tra overflow.
7. Serialize record envelope và tính digest.
8. Tạo temp version trong cùng versions directory.
9. Ghi đủ bytes, force(true), close và readback verify.
10. Atomic install sang tên version UUID bất biến.
11. Tạo pointer candidate gồm revision, version UUID và digest.
12. Ghi temp CURRENT, force và verify.
13. Atomic replace CURRENT; đây là commit point.
14. Nếu move lỗi, đọc lại CURRENT để reconcile.
15. Chỉ sau commit mới phát outbox/index event và trả committed.
16. Giữ version cũ cho reader pin/rollback.
17. Cleanup temp/orphan bằng maintenance task có policy.
18. Test failure injection tại mọi boundary và đo durability trên provider đích.

## Checklist thực hành

- Object ID có grammar chặt và không thể thành path tùy ý?
- Version file có tên duy nhất và bất biến?
- CURRENT pointer có format/version/length cố định?
- Record envelope có magic, revision, payload length và checksum?
- Payload length có giới hạn trước allocate?
- Expected revision được kiểm tra dưới lock?
- JVM lock registry có dùng chung giữa repository instances?
- FileLock có được kiểm thử trên filesystem triển khai?
- Temp version nằm cùng filesystem với version target?
- Temp được force và verify trước install?
- Version được install trước khi ghi/publish CURRENT?
- Pointer temp được force và verify?
- Atomic replacement của CURRENT đã được test khi target tồn tại?
- Lỗi quanh move có reconcile bằng cách đọc lại CURRENT?
- Version cũ được giữ cho reader và rollback?
- Crash sau version install và sau pointer commit đã được test?
- Disk full, permission denied và unsupported atomic move đã được test?
- Temp/orphan cleanup có kiểm tra task, lease và reference?
- Backup/restore giữ được CURRENT cùng version được tham chiếu?
- Index update sau commit có outbox/rebuild protocol?
- API có phân biệt committed, not committed, conflict và recovery required?

## Kết luận

Cách cập nhật an toàn là tạo một version mới độc lập, ghi đầy đủ, force và xác minh nó trước khi thay đổi điểm tham chiếu đang hoạt động. CURRENT pointer tạo ra commit point rõ ràng: trước commit, bản cũ vẫn active; sau commit, reader mới chọn bản mới. Version cũ vẫn được giữ để reader đã pin hoàn tất và để rollback theo policy.

Nếu write, force hoặc verify thất bại trước commit, repository giữ nguyên CURRENT cũ. Nếu lỗi xảy ra quanh atomic move, phải đọc lại pointer để xác định kết quả; không suy đoán từ exception. Sau crash, recovery dựa vào pointer và digest để phân biệt version đã commit với orphan chưa active.

Atomic replacement, FileLock và directory durability phụ thuộc provider/OS/filesystem. Kiểm thử trên volume triển khai thật, giữ version cũ đủ lâu, và chỉ cleanup khi mọi reader/backup/reference đã release. Khi commit point, failure boundary và recovery protocol được định nghĩa rõ, repository có thể cập nhật record mà vẫn giữ bản cũ khi ghi thất bại.

