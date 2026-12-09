# Thử chuyển đổi định dạng rồi phục hồi khi quá trình bị gián đoạn

Một ứng dụng lưu dữ liệu bền vững bằng file thường phải sống lâu hơn một phiên bản của chính nó. Sau một thời gian, format cũ có thể không còn đáp ứng yêu cầu mới: cần thêm trường, thay đổi cách mã hóa, chuẩn hóa timestamp hoặc thêm checksum. Chuyển đổi format trên dữ liệu đang hoạt động là thao tác rủi ro vì process có thể dừng giữa chừng, máy có thể mất điện hoặc phiên bản mới có thể không đọc được một phần dữ liệu đã chuyển.

Bài thực hành này xây dựng một quy trình chuyển store từ format v1 sang v2. Store có nhiều file record, một manifest mô tả generation đang hoạt động và một con trỏ CURRENT. Quá trình migration tạo generation v2 riêng, chuyển record theo batch, lưu checkpoint bền vững, xác minh toàn bộ kết quả rồi mới publish generation mới. Nếu process dừng giữa chừng, lần chạy tiếp theo đọc checkpoint và tiếp tục an toàn.

Thiết kế kết hợp các kỹ năng của module lưu trữ file trong Java: Path và Files để tổ chức thư mục, codec để đọc/ghi format, atomic replace để publish, FileChannel.force để đồng bộ dữ liệu, khóa để bảo vệ writer, checksum để kiểm tra integrity, backup để giữ điểm phục hồi và fault injection để kiểm thử crash. Mục tiêu là làm cho mỗi trạng thái trung gian có thể nhận biết và có cách phục hồi xác định.

## 1. Kịch bản và điều kiện thành công

Giả sử ứng dụng lưu hồ sơ giao dịch. Mỗi hồ sơ là một file riêng. Format v1 lưu thời điểm dưới dạng epoch milliseconds; format v2 lưu timestamp chuẩn hóa cùng schema version và checksum.

Migration phải đáp ứng các điều kiện:

- Generation v1 đang hoạt động không bị sửa trong suốt quá trình chuyển đổi.
- Generation v2 được tạo ở thư mục staging riêng.
- Mỗi record được đọc, validate, chuyển đổi, ghi và xác minh trước khi checkpoint tiến lên.
- Nếu crash sau khi ghi record nhưng trước checkpoint, chạy lại batch không tạo record trùng hoặc dữ liệu khác.
- CURRENT luôn trỏ đến một generation đã được xác minh.
- Chỉ một migration process được chạy tại một thời điểm.
- Writer nghiệp vụ bị pause và drain trong thời gian migration/cutover của bài thực hành.
- Generation cũ và backup được giữ lại qua cửa sổ rollback.
- Chỉ mở write traffic sau khi cutover được xác nhận.

Một migration được coi là hoàn tất khi CURRENT trỏ đến manifest v2 hợp lệ, toàn bộ record đã qua kiểm tra, checkpoint ở trạng thái COMMITTED và writer gate được mở theo đúng thứ tự.

## 2. Ví dụ format trước và sau

Một record v1 có thể có các trường:

~~~text
formatVersion = 1
id = TX-1042
amountMinor = 12500
createdAtEpochMillis = 1760000000123
~~~

Record v2 lưu cùng ý nghĩa nghiệp vụ nhưng có cấu trúc rõ hơn:

~~~text
formatVersion = 2
id = TX-1042
amountMinor = 12500
createdAt = 2025-10-09T08:53:20.123Z
recordChecksum = SHA-256(...)
~~~

Đây là mô hình logic. Serializer thật có thể dùng binary framing, JSON, CBOR hoặc format riêng của ứng dụng. Migration phải gọi codec có version cụ thể; không sửa byte theo kiểu tìm/thay chuỗi vì có thể làm hỏng encoding, length prefix hoặc checksum.

Ví dụ Java dùng hai model:

~~~java
import java.time.Instant;

record LegacyRecord(
        String id,
        long amountMinor,
        long createdAtEpochMillis) {}

record CurrentRecord(
        int schemaVersion,
        String id,
        long amountMinor,
        Instant createdAt) {}

final class RecordConverter {
    CurrentRecord convert(LegacyRecord source) {
        return new CurrentRecord(
                2,
                source.id(),
                source.amountMinor(),
                Instant.ofEpochMilli(source.createdAtEpochMillis()));
    }
}
~~~

Chuyển epoch milliseconds sang Instant không đổi thời điểm. Nếu format v1 có quy tắc timezone khác, phải đưa quy tắc đó vào converter và test với các mốc biên như epoch, ngày nhuận và thời điểm trước/sau daylight-saving transition.

## 3. Tổ chức store theo generation

Không chuyển đổi trực tiếp file đang active. Dùng generation bất biến:

~~~text
store/
  CURRENT
  CURRENT.previous-mig-2026-04
  manifests/
    manifest-g001-v1
    manifest-g002-v2-mig-2026-04
  generations/
    g001-v1/
      records/
        TX-1001.dat
        TX-1002.dat
        TX-1042.dat
    g002-v2-mig-2026-04/
      records/
        TX-1001.dat
        TX-1002.dat
        TX-1042.dat
  migration/
    mig-2026-04.checkpoint
  locks/
    migration.lock
~~~

CURRENT chứa ID manifest đang active cùng checksum của manifest. Manifest mô tả generation, format version, số record, digest và sequence. Generation v1 không bị ghi đè; generation v2 được tạo riêng dưới một tên duy nhất. Nó chưa active cho đến khi CURRENT tham chiếu đến manifest đã xác minh.

Tên generation và migration ID phải duy nhất. Record key chỉ được phép chứa ký tự theo allowlist; không nối trực tiếp input không tin cậy thành path. Các ví dụ dùng file-per-record để tập trung vào protocol; nếu store dùng segment hoặc append-only log, checkpoint phải theo sequence/offset tương ứng.

## 4. Vì sao cần staging generation

Nếu sửa record tại chỗ, một crash có thể để lại store nửa v1 nửa v2. Reader không biết phải dùng codec nào và rollback có thể không khôi phục được byte ban đầu.

Staging generation giải quyết vấn đề bằng cách:

- Giữ nguyên nguồn v1 để đọc lại hoặc rollback.
- Chỉ ghi v2 vào vùng riêng.
- Cho phép kiểm tra số lượng record và digest trước khi active.
- Cho phép xóa staging khi migration bị hủy mà không đụng dữ liệu đang phục vụ.
- Chỉ thay một con trỏ nhỏ khi chuyển generation.

Không cho reader tự chọn generation có tên lớn nhất hoặc mới nhất. CURRENT là nguồn xác định generation active; manifest và checksum xác minh con trỏ đó.

## 5. Các file điều khiển migration

Migration dùng ba loại metadata:

| Metadata | Mục đích |
|---|---|
| CURRENT | Chỉ ra generation đang active |
| Manifest | Mô tả format, generation, count và digest |
| Checkpoint | Ghi tiến độ migration, source identity, target và phase |

Checkpoint minh họa:

~~~yaml
migrationId: mig-2026-04
sourceGeneration: g001-v1
sourceManifestSha256: 7f...
targetGeneration: g002-v2-mig-2026-04
targetFormatVersion: 2
lastCompletedKey: TX-1042
convertedRecords: 250
rollingDigest: a1...
phase: RUNNING
~~~

Checkpoint phải pin source generation và digest của manifest nguồn. Nếu source identity khác checkpoint, migration không được tiếp tục trên dữ liệu khác. Source generation bất biến giúp cursor lastCompletedKey có ý nghĩa ổn định.

Không lưu duy nhất một số đếm trong RAM. Sau crash, process mới phải biết batch nào đã hoàn tất và target nào cần kiểm tra.

## 6. Các phase của migration

Một state machine có thể dùng:

~~~text
NEW
 |
 v
RUNNING
 |
 v
VERIFIED
 |
 v
PREPARED
 |
 v
COMMITTED

Failure before CURRENT switch -> RESUME hoặc ABORT
Failure after CURRENT switch  -> RECONCILE CURRENT trước khi quyết định
~~~

- NEW: đã tạo migration ID và kiểm tra điều kiện ban đầu.
- RUNNING: đang chuyển record theo batch.
- VERIFIED: target generation đã qua kiểm tra logic và integrity.
- PREPARED: manifest v2 và bản sao pointer cũ đã được ghi bền vững.
- COMMITTED: directory sync theo policy đã thành công và migration journal xác nhận commit.
- ABORTED: migration dừng có kiểm soát; source vẫn active.

Phase trong checkpoint hỗ trợ phục hồi. CURRENT là bằng chứng quyết định generation active. Khi hai thông tin chưa khớp do crash giữa các bước, recovery phải kiểm tra manifest và generation thay vì tin một cờ đơn lẻ.

## 7. Khóa migration và dừng writer

Trước khi bắt đầu:

1. Lấy exclusive lock trên lock file ổn định.
2. Đưa application writer gate sang READ_ONLY hoặc MAINTENANCE.
3. Ngừng nhận write mới.
4. Drain các operation đang chạy đến committed sequence.
5. Xác minh không còn writer ngoài protocol.
6. Tạo backup và xác minh backup đọc được.

FileLock có thể phối hợp process trên filesystem đã kiểm thử, nhưng không phải distributed lock portable. Nếu nhiều host cùng truy cập store, phải dùng coordinator/lease có fencing hoặc một writer service. Mọi writer phải tuân thủ cùng gate; chỉ pause một instance trong cluster là chưa đủ.

Ví dụ khóa local:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static FileChannel openMigrationLock(Path lockPath) throws IOException {
    return FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
}

static FileLock acquireMigrationLock(FileChannel channel)
        throws IOException {
    try {
        FileLock lock = channel.tryLock();
        if (lock == null) {
            throw new IllegalStateException("Migration already running");
        }
        return lock;
    } catch (OverlappingFileLockException overlap) {
        throw new IllegalStateException(
                "Migration lock overlaps in this JVM", overlap);
    }
}
~~~

Caller phải giữ FileChannel mở trong toàn bộ thời gian giữ lock và đóng lock/channel bằng try-with-resources. Không xóa lock file để giải phóng lock. Với nhiều thread trong cùng JVM, dùng thêm synchronized hoặc ReentrantLock.

Ví dụ giữ cả channel và lock trong cùng scope:

~~~java
try (FileChannel channel = openMigrationLock(lockPath);
     FileLock lock = acquireMigrationLock(channel)) {
    runOrResumeMigration();
}
~~~

## 8. Backup trước migration

Backup là một phần của preflight:

- Snapshot source generation cùng manifest đang active.
- Ghi store ID, environment, format version và committed sequence vào backup metadata.
- Tính checksum cho từng file hoặc segment.
- Xác minh số record và logical digest sau backup.
- Thử đọc backup bằng reader tương ứng.
- Đảm bảo backup nằm ở failure domain phù hợp.

Không bắt đầu migration nếu backup chỉ mới copy xong mà chưa được verify. Backup chưa kiểm chứng không phải điểm phục hồi đáng tin cậy.

## 9. Preflight và kiểm tra khả năng chạy

Trước khi tạo staging generation, xác minh:

- CURRENT đọc được và checksum hợp lệ.
- Manifest trỏ đến generation v1 tồn tại.
- Mọi record nguồn đọc được bằng codec v1.
- Format version nguồn đúng với migration plan.
- Không có migration khác đang RUNNING.
- Disk còn đủ chỗ cho target generation, checkpoint, manifest và khoảng dự phòng.
- Temp và target nằm trên filesystem phù hợp với atomic move.
- File sync và directory sync capability đáp ứng durability policy.
- Backup đã qua restore/read verification.
- Writer gate đã pause và drain.

Nếu policy yêu cầu directory sync nhưng provider không hỗ trợ, dừng trước khi tạo target hoặc trước khi nhận write. Không tự đổi REQUIRED thành BEST_EFFORT trong runtime.

## 10. Định nghĩa plan và checkpoint bằng Java

Ví dụ model dùng JDK 17:

~~~java
enum MigrationPhase {
    NEW,
    RUNNING,
    VERIFIED,
    PREPARED,
    COMMITTED,
    ABORTED
}

record MigrationPlan(
        String migrationId,
        String sourceGeneration,
        String sourceManifestDigest,
        String targetGeneration,
        int targetFormatVersion,
        int batchSize) {}

record MigrationCheckpoint(
        String migrationId,
        String sourceGeneration,
        String sourceManifestDigest,
        String targetGeneration,
        int targetFormatVersion,
        String lastCompletedKey,
        long convertedRecords,
        String rollingDigest,
        MigrationPhase phase) {}
~~~

Checkpoint là metadata có version và checksum riêng. Khi đọc phải validate migration ID, source/target identity, phase hợp lệ, count không âm và digest đúng định dạng. lastCompletedKey là null khi chưa xử lý record nào. Không deserialize checkpoint tùy ý rồi tin mọi path trong đó; derive path từ store root và key đã validate.

## 11. Đặt interface cho các thành phần

Tách coordinator khỏi filesystem details:

~~~java
import java.io.IOException;
import java.util.List;

interface MigrationStorage {
    String currentGeneration() throws IOException;
    String currentManifestDigest() throws IOException;
    List<String> listKeys(
            String generation, String afterExclusive, int limit)
            throws IOException;
    LegacyRecord readV1(String generation, String key) throws IOException;
    void writeV2Idempotently(
            String targetGeneration,
            String key,
            CurrentRecord record,
            String operationId) throws IOException;
    VerificationReport verifyV2(String generation) throws IOException;
}

record VerificationReport(
        long recordCount,
        long invalidChecksums,
        long logicalMismatches,
        String logicalDigest) {
    boolean passed() {
        return invalidChecksums == 0 && logicalMismatches == 0;
    }
}

interface CheckpointStore {
    MigrationCheckpoint load(String migrationId) throws IOException;
    void saveAtomically(MigrationCheckpoint checkpoint) throws IOException;
}

interface GenerationPublisher {
    void savePreviousPointer(String migrationId) throws IOException;
    void publishCurrent(String migrationId, String targetGeneration)
            throws IOException;
    String readCurrentGeneration() throws IOException;
    String readPreviousGeneration(String migrationId) throws IOException;
    void restorePreviousPointer(String migrationId) throws IOException;
}

interface WriterGate {
    void pauseAndDrain() throws IOException;
    void enableWritesAfterCommit() throws IOException;
}
~~~

Các interface thể hiện hợp đồng cần có; implementation thật phải dùng Path/Files/FileChannel, codec, checksum và durability synchronizer. listKeys phải trả key theo thứ tự ổn định, chỉ lấy key lớn hơn afterExclusive; giá trị null biểu thị bắt đầu từ đầu. batchSize phải lớn hơn 0. Khi kiểm tra VerificationReport, coordinator còn phải so recordCount với số record nguồn trong manifest. GenerationPublisher chịu trách nhiệm ghi manifest immutable và đổi CURRENT. CheckpointStore dùng atomic temp-write/force/move/sync protocol tương tự repository.

## 12. Chuyển đổi theo batch

Không tải toàn bộ store vào RAM. Liệt kê key theo thứ tự ổn định và xử lý từng batch:

1. Đọc tối đa batchSize key sau cursor.
2. Đọc record nguồn bằng codec v1.
3. Kiểm tra key bên trong record khớp tên/metadata.
4. Chuyển đổi sang model v2.
5. Encode v2 và tính checksum.
6. Ghi target record theo atomic-write protocol.
7. Đọc lại target và xác minh checksum/schema.
8. Khi mọi record trong batch đã durable, lưu checkpoint với cursor cuối batch.

Nếu có 250 record đã hoàn tất và batch kế tiếp xử lý key TX-1043 đến TX-1100, checkpoint chỉ tiến đến TX-1100 sau khi toàn bộ output của batch được publish và sync theo policy.

## 13. Idempotency của từng record

Crash có thể xảy ra sau khi output đã được ghi nhưng trước khi checkpoint được cập nhật. Lần chạy tiếp theo sẽ đọc lại batch cũ. Vì vậy write target phải idempotent.

Một quy tắc phù hợp:

- Target path được derive xác định từ targetGeneration và key.
- Operation ID derive từ migrationId và key.
- Nếu target chưa có, ghi temp rồi publish.
- Nếu target đã có và checksum bằng expected digest, coi record đã hoàn tất.
- Nếu target đã có nhưng checksum khác, dừng migration và báo integrity conflict.

Không append record v2 vào một file log mỗi lần retry mà không có deduplication key. Không tạo tên target ngẫu nhiên mỗi lần chạy vì sẽ sinh duplicate.

## 14. Pseudocode xử lý một batch

~~~java
void migrateBatch(
        MigrationPlan plan,
        MigrationCheckpoint checkpoint,
        MigrationStorage storage,
        CheckpointStore checkpoints,
        RecordConverter converter) throws IOException {

    List<String> keys = storage.listKeys(
            plan.sourceGeneration(),
            checkpoint.lastCompletedKey(),
            plan.batchSize());

    if (keys.isEmpty()) {
        return;
    }

    String lastKey = checkpoint.lastCompletedKey();
    long converted = checkpoint.convertedRecords();
    String rollingDigest = checkpoint.rollingDigest();

    for (String key : keys) {
        LegacyRecord oldRecord =
                storage.readV1(plan.sourceGeneration(), key);
        if (!oldRecord.id().equals(key)) {
            throw new IOException("Source key mismatch: " + key);
        }

        CurrentRecord newRecord = converter.convert(oldRecord);
        storage.writeV2Idempotently(
                plan.targetGeneration(),
                key,
                newRecord,
                plan.migrationId() + ":" + key);

        lastKey = key;
        converted++;
        rollingDigest = updateDigest(rollingDigest, key, newRecord);
    }

    MigrationCheckpoint next = new MigrationCheckpoint(
            plan.migrationId(),
            plan.sourceGeneration(),
            plan.sourceManifestDigest(),
            plan.targetGeneration(),
            plan.targetFormatVersion(),
            lastKey,
            converted,
            rollingDigest,
            MigrationPhase.RUNNING);

    checkpoints.saveAtomically(next);
}
~~~

Đây là pseudocode; updateDigest phải dùng encoding canonical, thứ tự key ổn định và hash như SHA-256. Không dùng Object.hashCode() vì kết quả không phải digest bền vững qua JVM/version. Nếu save checkpoint lỗi, batch có thể được chạy lại; writeV2Idempotently bảo đảm output cũ được xác minh thay vì ghi trùng.

## 15. Ghi record v2 an toàn

Mỗi record target nên dùng temp nằm cùng directory với file đích:

1. Tạo temp duy nhất trong target directory.
2. Encode record v2 và checksum.
3. Ghi hết ByteBuffer, xử lý short write.
4. Force file theo policy.
5. Đóng channel.
6. Đọc/validate temp nếu cần.
7. Atomic move temp thành tên record đích.
8. Sync parent directory theo policy/capability.
9. Chỉ trả record durable khi protocol đạt.

Với target immutable, ưu tiên create-if-absent và xác minh nếu file đã tồn tại. Nếu provider không hỗ trợ atomic move hoặc semantics khi target tồn tại không đáp ứng contract, dừng và dùng implementation đã kiểm thử. Không fallback copy/delete một cách âm thầm.

Khi tạo generation directory và thư mục records, cũng phải đồng bộ directory cha theo durability policy trước khi checkpoint dựa vào các entry đó. Nếu provider không hỗ trợ directory sync bắt buộc, preflight phải dừng migration.

## 16. Lưu checkpoint cũng là một lần ghi bền vững

Checkpoint không được ghi bằng Files.write trực tiếp lên file đang dùng. Nếu crash giữa lúc truncate và write, lần chạy sau có thể mất cả cursor cũ lẫn cursor mới.

CheckpointStore nên:

- Serialize checkpoint có version và checksum.
- Ghi file temp duy nhất.
- Force temp file.
- Atomic replace checkpoint hiện tại.
- Sync directory theo durability policy.
- Chỉ báo save thành công sau khi protocol hoàn tất.

Nếu crash sau khi output batch đã durable nhưng trước checkpoint publish, lần chạy lại xử lý batch cũ theo idempotency. Nếu crash sau checkpoint publish, lần chạy sau bắt đầu từ cursor đã lưu.

## 17. Cursor phải gắn với source identity

Không lưu riêng lastCompletedKey. Cursor chỉ đúng khi:

- Source generation giống checkpoint.
- Source manifest digest giống checkpoint.
- Danh sách key có thứ tự ổn định.
- Source generation bất biến.
- Batch size hoặc cách phân trang không làm thay đổi thứ tự duyệt theo cách không được hỗ trợ.

Nếu thay source generation hoặc manifest digest, dừng resume và tạo migration mới. Không áp cursor của store A lên store B chỉ vì hai store có key giống nhau.

## 18. Kiểm tra target trước cutover

Sau khi hết key:

- Số record target bằng số record nguồn theo manifest.
- Không có key thiếu hoặc key ngoài dự kiến.
- Mỗi record v2 đọc được bằng codec v2.
- Checksum từng record hợp lệ.
- Logical field tương đương nguồn theo converter rule.
- Tổng amount/count/reference invariant không đổi.
- Digest toàn generation khớp giá trị tính độc lập.
- Manifest target khai báo đúng format version và generation.

Không chỉ so sánh byte digest của v1 với v2 vì format đã thay đổi. Cần so sánh logical projection: id, amount, thời điểm và các invariant nghiệp vụ.

Ví dụ báo cáo:

~~~text
sourceGeneration: g001-v1
targetGeneration: g002-v2-mig-2026-04
sourceRecords: 120000
targetRecords: 120000
missingRecords: 0
extraRecords: 0
invalidChecksums: 0
logicalMismatches: 0
verification: PASS
~~~

Verification report được lưu cùng migration metadata để có thể kiểm toán sau cutover.

## 19. Tạo manifest v2 bất biến

Manifest mô tả generation đã verify:

~~~yaml
manifestVersion: 1
storeId: ledger-store-01
generation: g002-v2-mig-2026-04
formatVersion: 2
recordCount: 120000
logicalDigest: 91...
createdByMigration: mig-2026-04
state: VERIFIED
~~~

Manifest phải được ghi vào tên immutable, force file và sync directory theo policy trước khi CURRENT tham chiếu đến nó. Không sửa manifest cũ tại chỗ. CURRENT chứa manifest ID và checksum để reader xác minh.

## 20. Chuẩn bị cutover

Trước khi thay CURRENT:

1. Ghi checkpoint phase VERIFIED.
2. Ghi manifest v2 immutable và force.
3. Lưu bản sao pointer cũ vào tên duy nhất như CURRENT.previous-mig-2026-04.
4. Force bản sao pointer và sync root directory.
5. Ghi checkpoint phase PREPARED.
6. Tạo CURRENT.next-mig-2026-04 trỏ manifest v2, có checksum.
7. Force file pointer tạm này.

Bản sao pointer cũ phải durable trước khi đổi CURRENT. Nó là đường lui nếu pointer mới bị mất hoặc hỏng trong cửa sổ cutover và chưa có write mới được chấp nhận.
Tên pointer tạm gắn với migration ID để recovery nhận diện đúng operation. Nếu file đã tồn tại sau crash, đọc và xác minh checksum/nội dung; chỉ tái sử dụng khi khớp plan, nếu không thì dừng để điều tra.

## 21. Publish CURRENT như commit point

Thao tác đổi CURRENT là điểm publish generation:

1. Atomic move CURRENT.next-mig-2026-04 thành CURRENT theo provider contract.
2. Sync root directory theo policy.
3. Lưu checkpoint phase COMMITTED.
4. Mở writer gate.

CURRENT phải trỏ đến manifest và generation đã verify. Không mở write gate ngay sau move trước khi directory sync và checkpoint commit hoàn tất.

Nếu atomic move không được hỗ trợ, dừng migration. Nếu move trả lỗi, không giả định chắc chắn CURRENT cũ còn nguyên; đọc lại CURRENT và reconcile dưới migration lock.

## 22. Quy tắc xử lý lỗi sau khi CURRENT đã đổi

Nếu directory sync hoặc checkpoint COMMITTED thất bại sau khi CURRENT đã trỏ đến v2, v2 có thể đã được reader nhìn thấy. Trả một kết quả như PUBLISHED_COMMIT_UNCONFIRMED kèm migration ID; không báo đơn giản là “chưa chuyển đổi”.

Writer gate vẫn đóng. Recovery sẽ đọc CURRENT:

- Nếu CURRENT trỏ v2 và manifest/generation hợp lệ, chạy lại directory sync theo policy REQUIRED, sau đó ghi checkpoint COMMITTED rồi mới mở writer.
- Nếu CURRENT còn trỏ v1, xác minh target v2 rồi thử cutover lại.
- Nếu CURRENT thiếu/hỏng, chỉ dùng pointer previous theo recovery rule và khi chắc chắn chưa có write nào được nhận sau cutover.

Không tự động rollback nếu migration đã COMMITTED và writer mới đã được mở. Khi đó có thể đã có dữ liệu v2 mới; rollback pointer về v1 có thể làm mất các write đó. Hãy dừng service và dùng quy trình restore/forward repair có kiểm soát.

## 23. Recovery khi process khởi động lại

Recovery phải chạy trước khi mở write traffic:

1. Lấy migration lock.
2. Đưa writer gate vào READ_ONLY/MAINTENANCE.
3. Đọc CURRENT và xác minh checksum.
4. Đọc checkpoint và validate source/target identity.
5. Đọc manifest được CURRENT tham chiếu.
6. Đối chiếu phase, pointer và generation.
7. Tiếp tục batch, hoàn tất cutover hoặc dừng để operator xử lý.
8. Chỉ mở writer sau khi store active đã được xác minh.

Không chọn generation bằng cách lấy thư mục có timestamp mới nhất. Timestamp không phải commit record và có thể sai do clock skew hoặc copy backup.

## 24. Ma trận phục hồi

| Checkpoint | CURRENT | Hành động |
|---|---|---|
| RUNNING | v1 | Resume batch từ cursor; output batch trước được xác minh idempotently |
| VERIFIED/PREPARED | v1 | Xác minh lại target/manifest rồi tiếp tục cutover |
| PREPARED | v2 | Validate v2; nếu hợp lệ ghi COMMITTED rồi mở writer |
| COMMITTED | v2 | Verify active generation rồi mở writer |
| COMMITTED | v1 | Inconsistent state; fail closed và điều tra durability contract |
| COMMITTED | thiếu/hỏng | Fail closed; không tự chọn generation bằng timestamp |
| Chưa COMMITTED | thiếu/hỏng | Dùng previous pointer chỉ khi chưa có write sau cutover; nếu không chắc, fail closed |
| Bất kỳ | v2 nhưng generation hỏng | Giữ nguyên artifacts, không mở write; restore/repair có kiểm soát |

Nếu CURRENT v2 hợp lệ nhưng checkpoint còn PREPARED vì crash trước khi ghi COMMITTED, recovery có thể hoàn tất commit sau khi verify. Nếu CURRENT v2 không hợp lệ, không được đánh dấu COMMITTED chỉ vì checkpoint nói target đã VERIFIED trước đó.

## 25. Phục hồi theo từng điểm crash

~~~text
Crash khi ghi record temp
    -> target record chưa publish
    -> bỏ temp hỏng hoặc ghi lại record

Crash sau publish record, trước checkpoint
    -> lần chạy sau đọc target, so checksum
    -> checksum đúng thì bỏ qua, checksum sai thì dừng

Crash sau checkpoint batch
    -> resume từ lastCompletedKey

Crash sau manifest v2, trước CURRENT
    -> CURRENT vẫn v1
    -> verify manifest/staging rồi tiếp tục cutover

Crash sau move CURRENT, trước directory sync
    -> sau restart CURRENT có thể là v1 hoặc v2
    -> đọc pointer, verify generation, reconcile; nếu là v2 thì sync root lại trước commit

Crash sau directory sync, trước checkpoint COMMITTED
    -> CURRENT v2
    -> verify v2, sync root lại theo policy, ghi COMMITTED

Crash sau COMMITTED, trước mở writer
    -> startup thấy CURRENT v2 + COMMITTED
    -> mở writer sau verification
~~~

Các tình huống trên giả định filesystem/provider thực hiện đúng guarantee đã được xác minh. Nếu provider vi phạm hoặc thiết bị báo force thành công nhưng dữ liệu vẫn mất, recovery phải dựa vào backup và integrity check, không thể chỉ dựa vào state machine.

## 26. Khi nào được rollback

Rollback an toàn nhất trước khi CURRENT đổi: xóa staging sau khi xác minh source v1 còn nguyên, hoặc giữ staging để điều tra.

Sau khi CURRENT đổi nhưng trước COMMITTED, writer gate vẫn đóng. Nếu target v2 không hợp lệ và previous pointer v1 còn hợp lệ, có thể phục hồi pointer về v1 theo protocol atomic/durable tương tự, ghi phase ABORTED và giữ artifacts để phân tích.

Sau COMMITTED và sau khi writer gate mở, không tự động rollback pointer. Hãy tạo migration ngược v2 → v1 nếu converter có thể biểu diễn đầy đủ dữ liệu, hoặc restore backup theo maintenance procedure. Rollback không phải chỉ là đổi tên thư mục.

## 27. Version compatibility và binary rollout

Trong lúc migration:

- Binary cũ chỉ đọc format v1.
- Binary migration đọc v1 và ghi v2 vào staging.
- Binary mới chỉ được mở write sau khi CURRENT v2 và format v2 được xác nhận.
- Không để binary cũ ghi vào v2 nếu nó không hiểu format.
- Giữ reader v1 trong tool recovery cho đến khi hết cửa sổ rollback.

Nếu cần rolling deployment không dừng write, phải có protocol expand-and-contract hoặc dual-write có journal/catch-up sequence. Đó là bài toán khác phức tạp hơn; không dùng quy trình pause-and-drain trong bài này như thể nó hỗ trợ online migration.

## 28. Fault injection tại các ranh giới

Tạo một FaultHook chỉ dùng trong test:

~~~java
enum MigrationFaultPoint {
    AFTER_TEMP_WRITE,
    AFTER_RECORD_PUBLISH,
    BEFORE_BATCH_CHECKPOINT,
    AFTER_BATCH_CHECKPOINT,
    AFTER_TARGET_VERIFIED,
    AFTER_MANIFEST_PUBLISH,
    AFTER_CURRENT_MOVE,
    AFTER_DIRECTORY_SYNC,
    AFTER_COMMITTED_CHECKPOINT
}

@FunctionalInterface
interface MigrationFaultHook {
    void hit(MigrationFaultPoint point) throws IOException;
}
~~~

Production inject no-op hook. Test inject hook ném exception hoặc dừng process tại điểm đã chọn. Không để endpoint công khai cho client điều khiển fault point trong production.

## 29. Bộ test tối thiểu

| Test | Cách tạo lỗi | Kết quả cần có |
|---|---|---|
| Crash giữa record | Dừng sau temp write | Record chưa publish; lần sau ghi lại |
| Crash sau record publish | Dừng trước checkpoint | Batch chạy lại, output được xác minh và không duplicate |
| Crash sau checkpoint | Dừng sau save | Resume từ cursor tiếp theo |
| Source manifest đổi | Sửa identity fixture | Migration từ chối resume |
| Target checksum sai | Làm hỏng một file v2 | Verification fail, CURRENT vẫn v1 |
| Crash sau manifest | Dừng trước CURRENT | CURRENT vẫn v1; có thể tiếp tục cutover |
| Crash sau CURRENT move | Dừng trước directory sync | Recovery đọc pointer thực tế và reconcile |
| Crash sau directory sync | Dừng trước COMMITTED | Verify v2, ghi COMMITTED |
| Hai migration process | Khởi chạy đồng thời | Chỉ một process lấy lock |
| Writer không pause | Cố ghi khi migration chạy | Write bị từ chối hoặc queue theo maintenance policy |
| Disk full | Làm fail temp/checkpoint write | Không tiến checkpoint, không publish dữ liệu thiếu |
| Backup restore | Hỏng staging rồi restore backup | Source generation phục hồi và verify thành công |

Mỗi test phải kiểm tra logical state cuối cùng, không chỉ exception. Một migration ném exception nhưng để CURRENT trỏ đến generation hỏng là test thất bại.

## 30. Test idempotency sau crash

Test quan trọng nhất cho batch:

1. Tạo source v1 có nhiều record.
2. Chuyển batch đầu và publish tất cả target record.
3. Tiêm crash trước khi checkpoint batch được lưu.
4. Khởi động coordinator mới với cùng migration ID.
5. Chạy lại batch đó.
6. Xác minh các target đã có được so checksum và bỏ qua.
7. Xác minh số record không tăng gấp đôi và rolling digest không thay đổi.

Lặp lại với crash sau mỗi record trong batch. Đây là cách chứng minh resume có tính idempotent ở cấp record và batch.

## 31. Test cutover và CURRENT

Test cutover cần xác minh thứ tự:

~~~text
target records durable
        |
        v
target manifest durable
        |
        v
previous pointer durable
        |
        v
CURRENT.next-mig-2026-04 durable
        |
        v
atomic move -> CURRENT
        |
        v
root directory sync
        |
        v
checkpoint COMMITTED
        |
        v
writer gate enabled
~~~

Dùng fake publisher/synchronizer để ghi event và assert thứ tự. Dùng integration test với filesystem thật để kiểm tra atomic move, replace semantics và directory sync capability. Không dùng unit test để tuyên bố chống mất điện.

## 32. Kiểm tra logical equivalence

Vì v1 và v2 có byte khác nhau, so sánh cần dựa trên dữ liệu đã decode:

- ID và số lượng record.
- Amount theo đơn vị minor currency.
- Timestamp sau chuẩn hóa.
- Quan hệ tham chiếu giữa record.
- Tổng hợp theo ngày/tháng.
- Record bị tombstone hoặc trạng thái xóa.
- Checksum của encoding v2.

Có thể tạo canonical projection cho cả hai format rồi hash theo key đã sort. Canonical encoding phải chỉ rõ charset UTF-8, byte order, cách biểu diễn null, số và timestamp; không dựa vào toString() mặc định.

## 33. Backup và restore khi migration thất bại

Giữ tối thiểu:

- Backup generation v1 đã verify.
- Manifest v1.
- Checkpoint migration.
- Manifest v2 nếu đã tạo.
- Target staging generation.
- CURRENT.previous pointer.
- Log và verification report.

Không xóa source v1 ngay sau khi v2 active. Chỉ cleanup sau rollback window, khi backup v2 đã được tạo và verify, và khi không còn reader giữ generation cũ.

Restore thử nghiệm vào root khác. Xác minh store ID, generation, record count, checksum và logical invariants trước khi đưa vào phục vụ.

## 34. Đo tiến độ và giới hạn tài nguyên

Theo dõi:

- Records total, converted, verified và failed.
- Last completed key.
- Bytes read/written.
- Batch duration.
- File force latency.
- Directory sync latency.
- Checkpoint save latency.
- Remaining disk space.
- Retry count.
- Current migration phase.

Batch size cân bằng throughput và chi phí lặp lại sau crash. Batch quá lớn làm checkpoint thưa và retry tốn kém; batch quá nhỏ làm tăng số lần force và cập nhật checkpoint. Đo trên filesystem mục tiêu để chọn giá trị.

## 35. Runbook khi migration bị gián đoạn

Khi process dừng:

1. Không xóa staging hoặc checkpoint.
2. Xác nhận không còn process migration giữ lock.
3. Giữ writer gate ở READ_ONLY.
4. Đọc CURRENT, manifest và checkpoint bằng tool có version tương thích.
5. Kiểm tra source manifest digest.
6. Xác minh target records đến cursor gần nhất.
7. Xác định có thể resume, abort hay cần restore backup.
8. Chạy recovery dưới exclusive migration lock.
9. Verify active generation trước khi mở write.
10. Lưu report gồm migration ID, phase cuối và các file lỗi.

Không chỉnh tay lastCompletedKey hoặc sửa CURRENT bằng text editor trong production. Nếu phải can thiệp thủ công, dùng recovery tool có validation, audit log và backup trước thao tác.

## 36. Bài tập thực hành

Thực hiện trên một store test riêng:

1. Tạo 1.000 record v1 với key sắp xếp ổn định.
2. Tạo manifest v1 và backup đã verify.
3. Viết converter v1 → v2 và test round-trip codec.
4. Tạo staging generation và chuyển batch 100 record.
5. Tiêm crash sau khi publish record thứ 60 nhưng trước checkpoint.
6. Restart migration cùng migration ID và xác minh batch chạy lại không tạo duplicate.
7. Tiêm crash sau checkpoint batch thứ ba; xác minh resume từ cursor.
8. Làm hỏng checksum một record v2; xác minh migration không chuyển CURRENT.
9. Chạy verification đầy đủ rồi publish manifest và CURRENT.
10. Tiêm crash sau CURRENT move nhưng trước COMMITTED; chạy recovery.
11. Xác minh CURRENT, manifest và toàn bộ logical projection v2.
12. Giữ source v1, tạo backup v2 và thử restore vào thư mục mới.

Kết quả cần nộp trong môi trường học tập là migration report, checkpoint cuối, manifest active, số record nguồn/đích, verification report và log các fault point đã thử. Không cần dùng dữ liệu production.

## 37. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
|---|---|
| Source safety | Generation v1 không thay đổi |
| Resume | Crash giữa batch có thể tiếp tục |
| Idempotency | Retry không tạo duplicate hoặc output khác |
| Checkpoint | Cursor chỉ tiến sau khi output batch durable |
| Integrity | Checksum và logical invariant được xác minh |
| Cutover | CURRENT chỉ trỏ generation đã verify |
| Recovery | Mọi crash point có hành động xác định hoặc fail closed |
| Concurrency | Migration lock và writer gate ngăn writer xung đột |
| Backup | Backup được đọc/restore thử thành công |
| Observability | Migration ID, phase, cursor và lỗi có thể truy vết |

## 38. Checklist trước khi kết thúc migration

- Backup nguồn đã được verify.
- Source generation và manifest digest khớp checkpoint.
- Writer gate đã pause và drain.
- Exclusive migration lock đang được giữ.
- Target record được ghi idempotently.
- Mỗi batch chỉ checkpoint sau khi output durable.
- Target generation qua checksum và logical verification.
- Manifest v2 immutable đã được force và publish.
- Previous pointer đã durable trước khi đổi CURRENT.
- CURRENT được atomic publish theo semantics provider đã kiểm thử.
- Directory sync đạt policy yêu cầu.
- Checkpoint COMMITTED được lưu bền vững.
- Writer gate chỉ mở sau commit.
- Source generation và backup được giữ qua rollback window.
- Recovery và restore test đã chạy thành công.

Chuyển đổi format an toàn là một migration có checkpoint và commit protocol, không phải vòng lặp đọc rồi ghi đè file. Giữ source generation bất biến, ghi target idempotently theo batch, lưu checkpoint sau khi output đã durable, xác minh toàn bộ logical state và chỉ đổi CURRENT ở bước cutover. Khi crash, recovery phải đối chiếu checkpoint với pointer và manifest thực tế; nếu trạng thái không thể chứng minh an toàn thì fail closed và giữ nguyên artifacts. Kết hợp backup, lock, writer gate, checksum và fault injection để có thể tiếp tục hoặc phục hồi mà không làm mất dữ liệu.
