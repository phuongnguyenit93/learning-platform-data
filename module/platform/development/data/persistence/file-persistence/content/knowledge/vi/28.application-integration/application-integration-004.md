# Kiểm tra dữ liệu và khả năng phục hồi khi khởi động

Một ứng dụng dùng file store không nên nhận request ghi ngay khi process vừa chạy. Dữ liệu có thể đang ở trạng thái dở dang vì lần chạy trước bị kill, mất điện hoặc hết dung lượng giữa một chuỗi thao tác. Pointer có thể đã được đổi nhưng log xác nhận chưa kịp ghi; record cuối có thể bị cắt cụt; index có thể cũ hơn segment; một generation đang ở trạng thái staging; hoặc process khác vẫn đang giữ quyền ghi.

Startup recovery là quy trình đưa store từ trạng thái chưa xác định về một trạng thái nhất quán mà ứng dụng có thể phục vụ an toàn. Quy trình cần khóa quyền recovery, kiểm tra metadata và dữ liệu, replay phần log đã commit, xử lý phần đuôi chưa hoàn chỉnh theo commit protocol, xác minh index và invariant, sau đó mới mở readiness cho traffic.

Điểm quan trọng là phân biệt **dữ liệu chưa commit do crash** với **dữ liệu đã commit nhưng bị hỏng**. Trường hợp đầu có thể được xử lý bằng cách bỏ phần đuôi chưa commit theo protocol. Trường hợp sau cần dừng, cách ly hoặc phục hồi từ bản sao tin cậy; không tự truncate để che giấu corruption.

## Mục tiêu và điều kiện hoàn tất startup

Trước khi nhận request, ứng dụng cần chứng minh:

- Store root đúng vị trí và có quyền truy cập theo policy.
- Chỉ một process được thực hiện startup recovery hoặc ghi độc quyền.
- CURRENT trỏ đến generation đã publish theo commit protocol.
- Manifest hợp lệ, tương thích format và tham chiếu đến các file tồn tại.
- Segment/snapshot có kích thước, sequence và checksum phù hợp.
- WAL/journal đã được replay đến durable commit boundary.
- Index phù hợp với dữ liệu nguồn hoặc đã được rebuild.
- Không còn transaction cần quyết định commit/abort.
- Các invariant quan trọng của store được xác minh.
- Trạng thái phục vụ được công bố sau khi tất cả bước bắt buộc thành công.

Nếu không chứng minh được một điều kiện, startup phải giữ store ở trạng thái unavailable hoặc read-only theo policy. Không mở ghi chỉ vì process đã khởi tạo xong object hoặc cổng HTTP đã bind thành công.

## Mô hình trạng thái startup

Một state machine giúp thể hiện rõ bước nào đã hoàn tất và bước nào được phép retry:

| Trạng thái | Công việc | Chuyển tiếp |
|---|---|---|
| NEW | Khởi tạo cấu hình và logger | LOCKING |
| LOCKING | Lấy process/store lock độc quyền | DISCOVERING |
| DISCOVERING | Đọc CURRENT, catalog và journal | VALIDATING |
| VALIDATING | Kiểm tra manifest, segment và checksum | RECOVERING |
| RECOVERING | Replay commit log, reconcile transaction | REBUILDING |
| REBUILDING | Kiểm tra hoặc dựng lại index/cache | VERIFYING |
| VERIFYING | Kiểm tra invariant và sequence | READY |
| DEGRADED_READ_ONLY | Chỉ cho phép thao tác đọc an toàn | READY hoặc FAILED |
| FAILED | Không phục vụ dữ liệu không đáng tin | Cần can thiệp hoặc retry có kiểm soát |

Ví dụ luồng:

~~~mermaid
flowchart TD
    A[Process starts] --> B[Acquire store lock]
    B --> C[Read CURRENT and catalog]
    C --> D[Validate manifest and files]
    D --> E[Recover committed journal records]
    E --> F[Validate or rebuild indexes]
    F --> G[Check store invariants]
    G --> H{All checks pass?}
    H -->|Yes| I[Mark READY]
    H -->|Read-only policy| J[Mark DEGRADED_READ_ONLY]
    H -->|No| K[Keep unavailable and report]
~~~

Mỗi chuyển trạng thái nên có event log và thời gian đo được. Nếu process restart giữa RECOVERING, lần chạy sau phải đọc journal/checkpoint để tiếp tục idempotent, không dựa vào biến trạng thái trong RAM của process cũ.

## Khóa store trước khi recovery

Recovery có thể truncate log, cập nhật checkpoint, rebuild index hoặc publish generation. Hai process chạy đồng thời có thể replay cùng record, xóa cùng file hoặc ghi đè CURRENT. Vì vậy, lấy startup lock trước khi đọc và sửa metadata recovery.

Một số nguyên tắc:

- Lock file được provision trong thư mục quản lý tin cậy và có identity ổn định.
- Không xóa rồi tạo lại lock file trong khi process khác có thể giữ handle.
- Mọi writer, recovery tool, backup tool và maintenance job phải tuân thủ cùng protocol.
- Nếu lock đang bận, process thứ hai chờ theo deadline hoặc dừng khởi động; không tự bỏ qua.
- Ghi instance ID, process ID, lock resource và fencing epoch vào log.
- FileLock thường là advisory; nó không chặn process không tuân thủ protocol.

### Ví dụ Java: lấy startup lock độc quyền

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class StoreStartupLock implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;

    private StoreStartupLock(FileChannel channel, FileLock lock) {
        this.channel = channel;
        this.lock = lock;
    }

    static StoreStartupLock acquire(Path precreatedLockFile)
            throws IOException {
        FileChannel channel = FileChannel.open(
            precreatedLockFile,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
        try {
            FileLock lock = channel.tryLock();
            if (lock == null) {
                throw new IOException("Store đang được process khác sử dụng");
            }
            return new StoreStartupLock(channel, lock);
        } catch (OverlappingFileLockException busyInThisJvm) {
            try {
                channel.close();
            } catch (IOException closeFailure) {
                busyInThisJvm.addSuppressed(closeFailure);
            }
            throw new IOException(
                "Store đã có owner trong cùng JVM", busyInThisJvm);
        } catch (IOException | RuntimeException | Error failure) {
            try {
                channel.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    @Override
    public void close() throws IOException {
        try {
            if (lock.isValid()) {
                lock.release();
            }
        } finally {
            channel.close();
        }
    }
}
~~~

Ví dụ fail-fast nếu lock bận. Nếu hệ thống cần chờ, thêm deadline và polling có giới hạn, đồng thời log wait duration. Không dùng CREATE để âm thầm tạo lock file khi thiếu; thiếu lock file là lỗi provisioning hoặc integrity cần xử lý. Với nhiều host hoặc network filesystem, xác minh semantics của FileLock hoặc dùng coordinator có fencing token.

## Thứ tự kiểm tra khi mở store

Sau khi lấy lock, thực hiện kiểm tra theo thứ tự:

1. Xác minh storage root, FileStore, ownership và quyền truy cập.
2. Đọc CURRENT bằng parser có giới hạn kích thước.
3. Kiểm tra pointer có format/version/checksum hợp lệ.
4. Đọc manifest được CURRENT tham chiếu.
5. Xác minh store ID, generation ID, schema version và manifest digest.
6. Kiểm tra mọi path trong manifest nằm trong storage root theo policy.
7. Kiểm tra file được tham chiếu tồn tại, đúng loại và có kích thước hợp lý.
8. Kiểm tra checksum hoặc digest của snapshot/segment theo mức cần thiết.
9. Đọc journal/WAL và xác định durable checkpoint, commit sequence.
10. Replay phần đã commit còn thiếu.
11. Reconcile transaction/publish outcome chưa rõ.
12. Kiểm tra index; rebuild nếu index chỉ là dữ liệu dẫn xuất.
13. Xác minh invariant cuối cùng và mở readiness.

Không dùng timestamp mới nhất để chọn generation thay CURRENT. Nếu CURRENT không hợp lệ, chỉ chọn fallback khi catalog/manifest có bằng chứng generation đó đã commit và policy cho phép rollback. Nếu không có bằng chứng, dừng và báo lỗi thay vì đoán.

## Kiểm tra CURRENT và manifest

CURRENT là điểm vào của một generation. Pointer nên chứa ít nhất:

- magic và version.
- store ID.
- generation ID.
- manifest digest hoặc ID.
- epoch/sequence của lần publish.
- checksum của pointer.

Manifest mô tả file thuộc generation:

| Trường | Ý nghĩa |
|---|---|
| storeId | Kho dữ liệu mà manifest thuộc về |
| generationId | Generation duy nhất |
| parentGeneration | Generation nền nếu có |
| schemaVersion | Phiên bản record/schema |
| checkpointSequence | Sequence đã được chốt |
| segments | ID, tên logic, size và digest từng segment |
| snapshot/index | File snapshot và index liên quan |
| transactionId | Transaction publish generation |
| manifestDigest | Digest của nội dung manifest |

Trước khi mở file theo tên trong manifest, xác thực path và giới hạn kích thước. Manifest là dữ liệu trên đĩa, không phải cấu hình tin cậy. Không cho phép tên tuyệt đối, path traversal hoặc symlink vượt storage root.

Nếu manifest có checksum sai, file bị thiếu hoặc schema version không được hỗ trợ, phân loại rõ lỗi. Không tự tạo manifest mới rỗng hoặc trỏ sang generation có số lớn hơn.

## Kiểm tra dữ liệu vật lý

Mỗi file được manifest tham chiếu nên được kiểm tra theo vai trò:

- **Header:** magic, version, flags và length.
- **File size:** không nhỏ hơn header/record đã khai báo; không vượt giới hạn policy.
- **Digest/checksum:** kiểm tra theo manifest hoặc theo từng block/record.
- **Sequence range:** min/max sequence phù hợp checkpoint và các segment liền kề.
- **Generation ownership:** segment thuộc store/generation được phép tham chiếu.
- **Dependency:** file snapshot/index không trỏ đến segment đã bị thu hồi.

Có thể dùng kiểm tra nhanh khi startup và chạy scrub đầy đủ nền sau khi READY. Tuy nhiên, các file cần cho recovery hoặc commit gần nhất phải được xác minh trước khi cho phép ghi. Nếu bỏ qua checksum của segment chưa đọc, cần ghi rõ đó là lazy verification và giữ khả năng chuyển store sang read-only khi phát hiện lỗi.

## Phân biệt tail chưa hoàn chỉnh với corruption đã commit

Đây là quyết định quan trọng nhất trong recovery log. Một lần crash có thể xảy ra khi writer mới ghi được một phần header, payload hoặc checksum. Nếu protocol ghi commit marker sau khi dữ liệu được force, phần byte sau durable commit boundary có thể là phần chưa commit.

Quy tắc:

- EOF đúng ranh giới record và không còn dữ liệu cần replay: kết thúc scan bình thường.
- EOF giữa record cuối, nằm sau durable commit boundary và không có commit marker bền vững: có thể bỏ suffix chưa commit theo protocol.
- Checksum sai trong record thuộc vùng đã commit: corruption; dừng recovery hoặc dùng repair/backup.
- Checksum sai ở record cuối nhưng commit status không xác định: không tự truncate; chuyển sang reconcile hoặc repair.
- Corruption ở giữa log: không bỏ qua record lỗi để replay record phía sau.

Chỉ truncate đến offset đã biết chắc là commit boundary bền vững. Không lấy offset cuối cùng parser đọc được làm ranh giới an toàn. Nếu format không có commit marker/checkpoint đủ rõ để phân biệt record committed và uncommitted, thiết kế format/recovery chưa có cơ sở an toàn để tự truncate.

### Ví dụ timeline

~~~text
offset 0       record 100 committed
offset 128     record 101 committed
offset 256     record 102 header + partial payload
offset 310     process crashes

Durable checkpoint = sequence 101, offset 256
Recovery:
  - verify record 100 and 101
  - detect incomplete suffix after offset 256
  - truncate only to offset 256 if commit protocol proves record 102 is uncommitted
  - continue from sequence 102
~~~

Nếu checkpoint đã ghi sequence 102 committed nhưng record 102 checksum sai, không được truncate về 256. Đó là dữ liệu được tuyên bố đã commit nhưng hiện không thể xác minh; cần dừng và phục hồi từ nguồn tin cậy.

## Replay WAL hoặc journal

WAL/journal giữ các thay đổi cần áp dụng sau snapshot/checkpoint. Một record log thường có:

- sequence hoặc LSN tăng đơn điệu.
- transaction ID.
- loại record: BEGIN, DATA, COMMIT, ABORT hoặc checkpoint.
- payload length có hard limit.
- checksum.
- commit marker hoặc trạng thái commit được ghi bền vững.

Recovery cần:

1. Xác định checkpoint bền vững từ manifest/journal metadata.
2. Bắt đầu scan từ offset đã xác minh.
3. Kiểm tra framing, length, sequence và checksum từng record.
4. Gom record theo transaction ID.
5. Chỉ apply transaction có commit record hợp lệ và bền vững.
6. Bỏ transaction chưa commit theo protocol.
7. Ghi checkpoint mới sau khi replay hoàn tất và force metadata cần thiết.
8. Đảm bảo replay idempotent nếu process crash giữa chừng.

Không replay record chỉ vì nó xuất hiện trong file. Một record DATA có thể đã được ghi nhưng transaction chưa COMMIT. Không bỏ qua sequence gap hoặc transaction commit không đầy đủ.

## Idempotency và checkpoint recovery

Recovery có thể bị crash lần nữa. Vì vậy, apply một transaction cần có cách xác định nó đã được áp dụng hay chưa:

- Dùng sequence/LSN và checkpoint monotonic.
- Dùng transaction ID duy nhất.
- Ghi applied-through sequence sau khi thay đổi dữ liệu và index đã bền vững theo protocol.
- Nếu thao tác apply có thể chạy lại, thiết kế nó idempotent.
- Không tăng checkpoint trước khi data/index cần thiết đã force.

Ví dụ thứ tự an toàn:

~~~text
read committed transaction T at sequence 501
apply T to recovered state
force recovered data/index
write checkpoint = 501
force checkpoint metadata
~~~

Nếu crash trước checkpoint, recovery có thể apply lại T; do đó apply phải idempotent hoặc có dedup bằng transaction ID. Nếu checkpoint được force trước dữ liệu, crash có thể khiến checkpoint nói T đã apply trong khi data chưa bền vững.

## Reconcile transaction và publish outcome chưa rõ

Một atomic move hoặc rename có thể thành công ở filesystem nhưng process nhận lỗi hoặc crash trước khi ghi event hoàn tất. Startup phải đọc trạng thái bền vững để quyết định:

| CURRENT | Manifest target | Journal | Hành động |
|---|---|---|---|
| Trỏ source | Target hợp lệ ở staging | Chưa commit | Bỏ staging hoặc tiếp tục theo transaction policy |
| Trỏ target | Target hợp lệ và transaction khớp | Commit đã ghi | Ghi nhận publish hoàn tất |
| Trỏ target | Manifest thiếu/hỏng | Mâu thuẫn | Dừng, read-only/repair |
| Trỏ source | Target đã commit nhưng chưa publish | Transaction intent hợp lệ | Tiếp tục publish nếu protocol cho phép |
| Không đọc được | Bất kỳ | Bất kỳ | Không đoán; phục hồi pointer từ journal/catalog tin cậy |

Không chạy lại migration/publish bằng transaction ID mới trước khi reconcile transaction cũ. Nếu kết quả chưa rõ, retry không idempotent có thể tạo generation trùng hoặc làm mất generation đã commit.

## Kiểm tra và dựng lại index

Index thường là dữ liệu dẫn xuất từ snapshot/log. Nếu format cho phép rebuild, có thể:

1. Kiểm tra index header, version và digest.
2. So sánh checkpoint/index generation với data generation.
3. Nếu index hợp lệ, mở index.
4. Nếu index thiếu hoặc cũ, tạo index mới trong staging từ nguồn dữ liệu bền vững.
5. Force index mới và metadata.
6. Publish index bằng manifest/generation update theo protocol.
7. Giữ index cũ cho đến khi generation mới được xác minh.

Không rebuild index trực tiếp đè lên file hiện hành. Crash giữa rebuild có thể làm cả index cũ và mới đều không dùng được. Dùng temp file hoặc generation staging, rồi publish sau khi hoàn tất.

Nếu index là nguồn dữ liệu chính chứ không phải dữ liệu dẫn xuất, không được tự rebuild từ record khác. Khi đó index corruption là lỗi integrity cần repair/restore.

## Ví dụ Java: điều phối startup recovery

Đoạn code sau minh họa thứ tự gọi các bước. Các interface đại diện cho thành phần của storage engine; mỗi bước phải có implementation kiểm tra checksum, durability và idempotency theo format thực tế.

~~~java
import java.io.IOException;
import java.nio.file.Path;

enum StoreState {
    NEW,
    LOCKING,
    LOCKED,
    DISCOVERING,
    VALIDATING,
    VALIDATED,
    RECOVERING,
    RECOVERED,
    REBUILDING,
    INDEX_READY,
    VERIFYING,
    READY,
    DEGRADED_READ_ONLY,
    FAILED,
    CLOSED
}

record CurrentPointer(
    String storeId,
    String generationId,
    String manifestDigest,
    long epoch
) {}

record RecoveryReport(
    long checkpointBefore,
    long checkpointAfter,
    long committedRecordsApplied,
    long uncommittedTailBytesDiscarded
) {}

record RecoveryResult(
    CurrentPointer effectiveCurrent,
    RecoveryReport report
) {}

record IndexResult(
    CurrentPointer effectiveCurrent,
    boolean rebuilt
) {}

interface StoreComponents {
    CurrentPointer readAndValidateCurrent() throws IOException;
    void validateManifestAndFiles(CurrentPointer current) throws IOException;
    RecoveryResult replayCommittedJournal(CurrentPointer current)
        throws IOException;
    IndexResult validateOrRebuildIndex(
        CurrentPointer current, RecoveryReport report)
        throws IOException;
    void verifyStoreInvariants(CurrentPointer current) throws IOException;
}

final class StoreStartup implements AutoCloseable {
    private final Path lockFile;
    private final StoreComponents components;
    private volatile StoreState state = StoreState.NEW;
    private StoreStartupLock heldLock;

    StoreStartup(Path lockFile, StoreComponents components) {
        this.lockFile = lockFile;
        this.components = components;
    }

    StoreState state() {
        return state;
    }

    synchronized void start() throws IOException {
        if (state != StoreState.NEW) {
            throw new IllegalStateException("Startup đã được gọi");
        }

        try {
            state = StoreState.LOCKING;
            // Giữ lock cho toàn bộ vòng đời store, không chỉ riêng recovery.
            heldLock = StoreStartupLock.acquire(lockFile);
            state = StoreState.LOCKED;
            state = StoreState.DISCOVERING;

            CurrentPointer current =
                components.readAndValidateCurrent();
            state = StoreState.VALIDATING;
            components.validateManifestAndFiles(current);
            state = StoreState.VALIDATED;

            state = StoreState.RECOVERING;
            RecoveryResult recovered =
                components.replayCommittedJournal(current);
            current = recovered.effectiveCurrent();
            RecoveryReport report = recovered.report();
            // Recovery có thể reconcile và chuyển sang generation khác.
            components.validateManifestAndFiles(current);
            state = StoreState.RECOVERED;

            state = StoreState.REBUILDING;
            IndexResult indexResult =
                components.validateOrRebuildIndex(current, report);
            current = indexResult.effectiveCurrent();
            // Index rebuild có thể publish metadata/generation mới.
            components.validateManifestAndFiles(current);
            state = StoreState.INDEX_READY;

            state = StoreState.VERIFYING;
            components.verifyStoreInvariants(current);
            state = StoreState.READY;
        } catch (IOException | RuntimeException | Error failure) {
            state = StoreState.FAILED;
            if (heldLock != null) {
                try {
                    heldLock.close();
                } catch (IOException releaseFailure) {
                    failure.addSuppressed(releaseFailure);
                } finally {
                    heldLock = null;
                }
            }
            throw failure;
        }
    }

    // Gọi khi ứng dụng đóng store; lock được giữ trong toàn bộ thời gian READY.
    @Override
    public synchronized void close() throws IOException {
        try {
            if (heldLock != null) {
                heldLock.close();
            }
        } finally {
            heldLock = null;
            state = StoreState.CLOSED;
        }
    }
}
~~~

Đây là skeleton điều phối. StoreStartup giữ process lock sau khi đạt READY và chỉ nhả khi ứng dụng đóng store; nếu nhả ngay khi start() trả về, process khác có thể bắt đầu recovery trong lúc process đầu vẫn đang phục vụ. Readiness nên được suy ra từ state READY của coordinator, không bật chỉ vì HTTP server đã khởi động. Nếu có policy read-only, hãy biểu diễn thành kết quả rõ ràng và chỉ mở các route đọc an toàn. Mỗi phase cần log operation ID và thời lượng; recovery trả về effectiveCurrent để các bước index/invariant dùng đúng generation sau reconcile hoặc publish.

Lock trong ví dụ là exclusive process lock cho một store owner có quyền ghi. Nếu kiến trúc cho phép nhiều process chỉ đọc, chúng cần reader lease hoặc shared-lock protocol riêng; writer/GC phải tôn trọng các reader pin đó. Khi shutdown, hạ readiness trước, dừng nhận request, đóng các channel/index rồi mới nhả process lock.

## Readiness và liveness của ứng dụng

Liveness trả lời process có còn chạy hay không. Readiness trả lời instance đã sẵn sàng nhận traffic hay chưa. Hai tín hiệu không nên dùng thay nhau:

- Trong LOCKING, VALIDATING hoặc RECOVERING: liveness có thể healthy nhưng readiness phải false.
- Khi READY: readiness true nếu store có thể phục vụ theo contract.
- Khi DEGRADED_READ_ONLY: chỉ route request đọc được hỗ trợ; readiness cho write phải false.
- Khi FAILED: không nhận request đọc/ghi có thể làm sai dữ liệu.

Nếu framework web khởi động trước store, endpoint health không được báo ready chỉ vì HTTP server đã bind port. Gắn readiness vào state của storage engine và expose lý do unavailable mà không tiết lộ path hoặc dữ liệu nhạy cảm.

Với ứng dụng Spring, có thể thực hiện startup recovery trong lifecycle component trước khi mở traffic hoặc giữ readiness state false cho đến khi coordinator hoàn tất. Tránh chạy recovery song song trong nhiều callback khác nhau.

## Phục hồi file tạm và generation staging

Sau crash có thể còn:

- Temp file từ atomic replace.
- Generation staging chưa publish.
- Manifest BUILDING.
- Backup staging chưa VERIFIED.
- Index rebuild tạm.
- GC plan đang chạy.

Không xóa mọi file có suffix .tmp một cách mù quáng. Đối chiếu journal/transaction ID và tuổi/owner chỉ là tín hiệu phụ; cần xác định file có thuộc transaction đang được resume không. File không được tham chiếu có thể được đưa vào quarantine hoặc cleanup sau khi store đã READY và GC protocol xác nhận không còn reference.

Nếu CURRENT trỏ generation mới nhưng staging marker chưa được xóa, đây có thể là crash sau publish. Startup cần reconcile transaction trước khi cleanup. Nếu generation staging có commit intent hợp lệ nhưng chưa publish, có thể tiếp tục theo policy; nếu thiếu manifest hoặc checksum, giữ lại để điều tra.

## Thời gian khởi động và recovery budget

Startup recovery cũng cần mục tiêu vận hành:

- RTO từ process start đến READY.
- Thời gian lấy lock.
- Thời gian đọc/verify CURRENT và manifest.
- Bytes/records cần scan và replay.
- Thời gian rebuild index.
- Thời gian verify invariant.
- Số byte tail chưa commit bị bỏ.

Nếu full checksum scan làm startup vượt RTO, có thể tách thành kiểm tra bắt buộc và scrub nền, nhưng không được bỏ kiểm tra những file cần thiết cho consistency hoặc commit boundary. Có thể dùng manifest digest, per-segment checksum và verified checkpoint để giới hạn scan; phải ghi rõ phạm vi verification trì hoãn.

Đừng tối ưu startup bằng cách bỏ replay WAL hoặc đánh dấu READY trước khi recovery xong. Hãy giảm lượng công việc cần làm bằng checkpoint/snapshot tốt hơn, index có thể rebuild theo batch, hoặc startup scan song song trên các file bất biến nếu thứ tự dependency cho phép.

## Logging và metrics trong startup

Mỗi phase nên có:

- startupId/operationId và instanceId.
- storeId, generationId, transactionId.
- state trước/sau.
- startedAt, duration và outcome.
- checkpoint trước/sau.
- records/bytes scanned, replayed hoặc discarded.
- index rebuilt hay reused.
- errorCode và failure phase.

Metrics hữu ích:

| Metric | Mục đích |
|---|---|
| storage_startup_duration_seconds | Thời gian từ process start đến READY |
| storage_startup_phase_duration_seconds | Thời gian từng phase |
| storage_recovery_records_total | Số record replay |
| storage_recovery_bytes_scanned_total | Lượng dữ liệu scan |
| storage_recovery_tail_bytes_discarded_total | Byte suffix chưa commit được loại bỏ |
| storage_index_rebuild_duration_seconds | Thời gian rebuild index |
| storage_startup_failures_total | Startup failure theo phase/error code |
| storage_startup_lock_wait_seconds | Thời gian chờ startup lock |

Không dùng generation ID hoặc operation ID làm metric label nếu cardinality không được giới hạn. Đưa ID chi tiết vào logs.

## Kiểm thử khả năng phục hồi khi khởi động

Tạo store fixture có manifest, segment, journal và index. Sau đó mô phỏng crash tại từng điểm ghi/force/publish:

1. Store mới hoàn toàn; startup khởi tạo theo policy.
2. CURRENT và manifest hợp lệ; startup đạt READY.
3. CURRENT thiếu hoặc checksum sai; startup không mở ghi.
4. Manifest thiếu segment; startup báo lỗi rõ ràng.
5. Segment có checksum sai; không trả record sai cho caller.
6. WAL có record committed hợp lệ; startup replay đúng một lần.
7. WAL có transaction BEGIN/DATA nhưng không có COMMIT; startup bỏ transaction chưa commit.
8. Tail record bị cắt giữa header/payload/CRC sau durable checkpoint; chỉ truncate suffix nếu protocol chứng minh chưa commit.
9. Record đã commit bị checksum sai; startup FAILED hoặc repair, không truncate.
10. Corruption nằm giữa log; startup dừng tại corruption, không skip record.
11. Index thiếu; rebuild vào staging và publish an toàn.
12. Index cũ hơn data generation; rebuild hoặc từ chối theo policy.
13. Crash sau apply transaction nhưng trước checkpoint; replay lại không tạo duplicate.
14. Crash sau CURRENT move nhưng trước event completed; reconcile từ CURRENT/journal.
15. Hai process startup đồng thời; chỉ một process lấy lock và recovery.
16. Lock file thiếu hoặc permission sai; startup fail rõ ràng.
17. Generation staging không có commit intent; không tự chọn làm current.
18. File tạm còn lại sau crash; cleanup không xóa file đang được transaction hợp lệ tham chiếu.
19. Restore từ backup rồi startup; schema, index và WAL được kiểm tra theo thứ tự.
20. Disk full hoặc I/O error giữa recovery; store không báo READY.

Sau mỗi fault injection, chạy startup lần nữa để chứng minh recovery idempotent. Xác minh record count, sequence, checksum, CURRENT, manifest dependency và index query. Test không chỉ assert process không crash; phải chứng minh dữ liệu sau recovery đúng.

## Chẩn đoán startup failure

| Triệu chứng | Nguyên nhân có thể | Hành động |
|---|---|---|
| Lock busy | Instance khác đang chạy hoặc process cũ còn sống | Kiểm tra owner, không xóa lock file tùy tiện |
| CURRENT invalid | Pointer bị ghi dở hoặc corruption | Reconcile journal/catalog hoặc restore |
| Manifest mismatch | Publish không hoàn tất hoặc file bị thay | Xác minh transaction và digest |
| Missing segment | GC/cleanup sai hoặc backup thiếu file | Dừng, xác định dependency, restore/repair |
| Truncated tail | Crash giữa append | Chỉ loại suffix chưa commit theo checkpoint |
| CRC mismatch ở committed record | Data corruption | Read-only, replica/backup hoặc repair |
| Index stale | Index chưa theo kịp generation | Rebuild nếu index là dữ liệu dẫn xuất |
| Recovery lặp mãi | Checkpoint không tiến hoặc replay không idempotent | Kiểm tra commit protocol và progress |
| Startup quá lâu | WAL lớn, nhiều file hoặc rebuild tốn thời gian | Tối ưu checkpoint/snapshot và đo phase |

Không tự động chuyển sang generation cũ chỉ vì generation hiện tại khó mở. Fallback phải được xác minh và có policy rõ về lượng dữ liệu có thể mất; ghi nhận target sequence và RPO dự kiến trước khi thực hiện.

## Checklist trước khi mở traffic

- [ ] Store lock đã được acquire và owner được ghi nhận.
- [ ] CURRENT parse được và trỏ đến generation đã commit.
- [ ] Manifest digest/schema version hợp lệ.
- [ ] Mọi file bắt buộc được tham chiếu đều tồn tại và nằm trong root.
- [ ] Header, length, checksum và sequence được xác minh theo policy.
- [ ] WAL/journal đã replay đến durable commit boundary.
- [ ] Transaction chưa commit được xử lý theo protocol.
- [ ] Committed corruption không bị truncate hoặc bỏ qua.
- [ ] Index đã được xác minh hoặc rebuild/publish an toàn.
- [ ] Invariant và record count quan trọng đạt.
- [ ] Orphan/temp cleanup không tác động file đang được tham chiếu.
- [ ] Readiness chỉ bật sau khi store đạt trạng thái READY.
- [ ] Startup result, phase duration và recovery outcome được log/metric.

## Kết luận

Kiểm tra dữ liệu và phục hồi khi khởi động phải là một protocol có thứ tự, có khóa và có thể chạy lại sau crash. Acquire store lock trước khi sửa metadata; xác minh CURRENT, manifest và file dependency; replay chỉ transaction đã commit; chỉ loại tail chưa hoàn chỉnh khi durable checkpoint chứng minh nó chưa commit; rebuild index trong staging; rồi kiểm tra invariant trước khi mở readiness. Nếu gặp corruption đã commit, pointer/manifest mâu thuẫn hoặc không xác định được commit boundary, giữ store unavailable hoặc read-only và chuyển sang reconcile/repair. Startup chỉ được báo READY khi dữ liệu có thể được phục vụ theo đúng durability contract.
