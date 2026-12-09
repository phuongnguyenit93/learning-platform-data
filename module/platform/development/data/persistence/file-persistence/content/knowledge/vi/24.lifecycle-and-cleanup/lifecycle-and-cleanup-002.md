# Thiết kế chính sách thời hạn lưu và điều kiện xóa

Một kho dữ liệu bền vững không chỉ cần biết cách ghi và đọc record. Nó còn phải biết dữ liệu nào cần giữ, giữ trong bao lâu, khi nào đủ điều kiện xóa, và làm sao chứng minh việc xóa đã hoàn tất. Nếu chỉ xóa theo tuổi file hoặc theo dung lượng ổ đĩa, ứng dụng có thể xóa nhầm dữ liệu còn được tham chiếu, vi phạm legal hold, làm hỏng khả năng recovery hoặc khiến dữ liệu xuất hiện trở lại sau khi restore backup.

Chính sách retention và cleanup phải được thiết kế như một phần của storage protocol. Chính sách cần xác định nguồn thời gian, phạm vi dữ liệu, điều kiện giữ lại, điều kiện xóa, thời gian chờ, cách ghi tombstone, thứ tự xóa các bản sao và cách retry khi lỗi. Việc xóa phải có thể giải thích, kiểm toán và thực hiện lặp lại an toàn.

Bài này xây dựng một quy trình từ phân loại dữ liệu đến purge vật lý cho kho file trong Java. Các ví dụ tập trung vào file/record do ứng dụng quản lý; nguyên tắc tương tự áp dụng cho segment, snapshot, index, journal và object store.

## 1. Phân biệt retention, expiration và deletion

Ba khái niệm thường bị gộp nhưng có ý nghĩa khác nhau:

| Khái niệm | Ý nghĩa |
|---|---|
| Retention | Khoảng thời gian hoặc điều kiện dữ liệu phải được giữ |
| Expiration | Thời điểm dữ liệu không còn được phép dùng như dữ liệu hiện hành hoặc hết hạn theo policy |
| Deletion | Quy trình loại bỏ dữ liệu khỏi hệ thống, có thể gồm soft delete, purge, replica và backup |

Một record có thể đã hết hạn nhưng chưa được purge vì đang có legal hold, đang được reader tham chiếu hoặc cần chờ grace period. Ngược lại, một record có thể được soft-delete ngay khi người dùng yêu cầu, nhưng byte vẫn được giữ trong thời gian khôi phục.

Đừng coi việc ẩn record khỏi API là xóa vật lý. Cũng đừng coi việc xóa file nguồn là hoàn tất nếu index, snapshot, backup hoặc replica vẫn giữ nội dung.

## 2. Xác định đối tượng và phạm vi retention

Trước khi đặt thời hạn, phải biết chính xác policy áp dụng cho đối tượng nào:

- Record nghiệp vụ.
- File payload hoặc blob.
- Segment chứa nhiều record.
- Journal/WAL và checkpoint.
- Index dẫn xuất có thể rebuild.
- Snapshot hoặc generation.
- Temporary file và upload chưa hoàn tất.
- Backup, replica và bản export.
- Log vận hành và audit record.

Một file segment có thể chứa record thuộc nhiều tenant hoặc có thời hạn lưu khác nhau. Không thể xóa cả segment chỉ vì một record đã hết hạn. Có thể cần compaction để tạo segment mới chỉ chứa record còn hiệu lực, sau đó publish generation mới và thu hồi segment cũ theo lease.

Phân biệt dữ liệu chuẩn với dữ liệu dẫn xuất. Index và cache thường có thể rebuild từ nguồn chuẩn; journal có thể cần giữ tới khi checkpoint an toàn; audit record có thể có retention dài hơn record nghiệp vụ. Không áp một TTL duy nhất cho toàn bộ thư mục.

## 3. Phân loại dữ liệu trước khi đặt thời hạn

Tạo một data inventory với các thuộc tính tối thiểu:

| Thuộc tính | Câu hỏi |
|---|---|
| Data class | Đây là record, blob, journal, index, backup hay log? |
| Owner | Thành phần hoặc tenant nào chịu trách nhiệm? |
| Purpose | Dữ liệu được dùng cho nghiệp vụ nào? |
| Created time | Thời điểm tạo có đáng tin cậy không? |
| Retention basis | Thời hạn tính từ lúc tạo, kết thúc giao dịch hay sự kiện khác? |
| Retain until | Thời điểm sớm nhất có thể xem xét xóa? |
| Hold | Có legal hold, investigation hold hoặc operational pin không? |
| References | Có record, index, snapshot hay job nào còn trỏ tới? |
| Replicas | Có bản sao hoặc backup ở đâu? |
| Deletion method | Soft delete, tombstone, compaction hay purge? |
| Audit | Cần giữ bằng chứng xóa trong bao lâu? |

Ví dụ các nhóm:

| Nhóm dữ liệu | Retention basis có thể dùng | Cleanup |
|---|---|---|
| Upload tạm chưa hoàn tất | Thời điểm tạo upload session | Xóa sau timeout và kiểm tra lease |
| Cache có thể tái tạo | Thời điểm tạo hoặc lần xác minh cuối | Evict theo quota/TTL |
| Record nghiệp vụ đã đóng | Thời điểm đóng hoặc kết thúc quan hệ | Soft delete rồi purge theo policy |
| Journal | Checkpoint/transaction đã được snapshot | Truncate hoặc archive khi recovery không còn cần |
| Index dẫn xuất | Generation nguồn đã xác minh | Rebuild rồi thay generation |
| Backup | Ngày tạo và retention tier | Expire theo backup policy và hold |
| Audit trail | Sự kiện được ghi nhận | Append-only retention riêng |

Thời hạn thực tế phải do owner nghiệp vụ, bảo mật và vận hành xác định theo yêu cầu áp dụng. Kỹ sư storage cần triển khai đúng policy được phê duyệt và ghi rõ nguồn policy; không tự suy diễn thời hạn pháp lý từ tên data class.

## 4. Chọn mốc thời gian làm căn cứ

Không phải timestamp nào cũng thích hợp để tính retention:

- Created time: phù hợp dữ liệu được giữ theo tuổi kể từ lúc tạo.
- Closed/completed time: phù hợp hồ sơ chỉ bắt đầu tính thời hạn sau khi giao dịch kết thúc.
- Last activity time: phù hợp session hoặc dữ liệu hết hạn khi không còn hoạt động, nhưng phải định nghĩa activity nào được tính.
- Superseded time: phù hợp generation hoặc phiên bản đã bị thay thế.
- Event time: thời điểm nghiệp vụ xảy ra, cần phân biệt với thời điểm hệ thống nhận sự kiện.

Không dùng file modification time làm nguồn chân lý duy nhất. Copy, restore, antivirus, đồng bộ hoặc công cụ vận hành có thể thay đổi mtime mà không thay đổi tuổi nghiệp vụ. Dùng metadata được lưu cùng record hoặc manifest có kiểm soát.

Timestamp nên lưu theo UTC và định dạng không nhập nhằng. Nếu policy dùng “90 ngày”, phải xác định là 90 × 24 giờ hay 3 tháng theo lịch. Hai cách có kết quả khác nhau quanh tháng ngắn, DST và timezone. Đối với thời hạn theo lịch, dùng ngày và timezone nghiệp vụ được định nghĩa; đối với duration cố định, dùng instant UTC.

## 5. Version hóa policy retention

Policy cần có ID/version, ngày hiệu lực, data class và owner phê duyệt. Lưu policy version đã áp dụng cùng metadata hoặc deletion request để sau này giải thích vì sao một record được xem là hết hạn.

Khi policy thay đổi, xác định rõ nó áp dụng cho dữ liệu mới hay cả dữ liệu đang tồn tại. Không tự động rút ngắn retention của record cũ chỉ vì cấu hình hiện tại đổi; việc áp dụng hồi tố cần được phê duyệt, đánh giá impact và tạo audit event. Tăng retention có thể yêu cầu giữ lại dữ liệu đã nằm trong hàng đợi purge, vì vậy worker phải đọc policy version và hold mới nhất trước khi xóa.

## 6. Tính thời điểm được phép xóa

Một mô hình đơn giản:

~~~text
retainUntil = retentionStart + retentionDuration
purgeEligibleAt = max(retainUntil, softDeletedAt) + gracePeriod
~~~

Nếu record được soft-delete trước khi hết retention, payload vẫn phải được giữ tới khi hết retention; grace period bắt đầu từ thời điểm muộn hơn giữa retainUntil và softDeletedAt. Nếu record chỉ được soft-delete sau khi hết retention, grace period bắt đầu từ softDeletedAt.

Nhưng thời gian chỉ là một điều kiện. Có thể biểu diễn điều kiện xóa:

~~~text
purgeEligible(record, now) =
    record.state == PURGE_PENDING
    AND now >= record.purgeEligibleAt
    AND record.legalHold == false
    AND record.operationalPin == false
    AND record.activeReferences == 0
    AND record.activeLeases == 0
    AND record.transactionState is terminal
    AND record.recoveryDependency == false
~~~

Trong hệ thống thực tế, một số điều kiện cần được kiểm tra ở thời điểm claim và kiểm tra lại ngay trước purge. Không dựa vào một kết quả eligibility cũ nếu record có thể được pin hoặc tham chiếu lại trong lúc cleanup đang chạy.

Có thể dùng `Clock` để tính eligibility theo thời gian có thể kiểm soát trong test:

~~~java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

final class RetentionRules {
    record RetentionPolicy(
            String version,
            Duration retention,
            Duration gracePeriod) {
        RetentionPolicy {
            if (version == null || version.isBlank()) {
                throw new IllegalArgumentException("Policy version is required");
            }
            Objects.requireNonNull(retention);
            Objects.requireNonNull(gracePeriod);
            if (retention.isNegative() || gracePeriod.isNegative()) {
                throw new IllegalArgumentException("Durations must not be negative");
            }
        }
    }

    enum CleanupState {
        ACTIVE,
        DELETE_REQUESTED,
        SOFT_DELETED,
        PURGE_PENDING,
        PURGING,
        PURGE_RETRY,
        HELD,
        PURGED
    }

    record CleanupMetadata(
            CleanupState state,
            String policyVersion,
            Instant retentionStart,
            Instant softDeletedAt,
            boolean legalHold,
            boolean operationalPin,
            int activeReferences,
            int activeLeases,
            boolean transactionTerminal,
            boolean recoveryDependency) {}

    static boolean purgeEligible(
            CleanupMetadata metadata,
            RetentionPolicy policy,
            Clock clock) {
        Objects.requireNonNull(metadata);
        Objects.requireNonNull(policy);
        Objects.requireNonNull(clock);
        if (metadata.state() != CleanupState.PURGE_PENDING
                || !policy.version().equals(metadata.policyVersion())
                || metadata.retentionStart() == null
                || metadata.softDeletedAt() == null) {
            return false;
        }
        if (metadata.activeReferences() < 0 || metadata.activeLeases() < 0) {
            throw new IllegalArgumentException("Reference counts must not be negative");
        }

        Instant retainUntil = metadata.retentionStart().plus(policy.retention());
        Instant graceStartsAt = retainUntil.isAfter(metadata.softDeletedAt())
            ? retainUntil : metadata.softDeletedAt();
        Instant purgeAt = graceStartsAt.plus(policy.gracePeriod());

        return !clock.instant().isBefore(purgeAt)
            && !metadata.legalHold()
            && !metadata.operationalPin()
            && metadata.activeReferences() == 0
            && metadata.activeLeases() == 0
            && metadata.transactionTerminal()
            && !metadata.recoveryDependency();
    }
}
~~~

Đây là bộ kiểm tra eligibility, chưa thay thế atomic claim và lần kiểm tra cuối ngay trước purge. Trong hệ thống thật, reference count cần được xác minh theo catalog authoritative; một bộ đếm stale không đủ để cho phép xóa.

## 7. Grace period và soft delete

Grace period là khoảng chờ giữa lúc record bị đánh dấu xóa và lúc purge vật lý. Nó hữu ích để:

- Cho phép người dùng hoặc operator khôi phục do thao tác nhầm.
- Chờ các reader, upload hoặc transaction đang chạy kết thúc.
- Đồng bộ tombstone tới index và replica.
- Cho phép job cleanup chạy lại sau lỗi.
- Tách thao tác nghiệp vụ khỏi I/O xóa chậm.

Soft delete thường ghi trạng thái và timestamp vào metadata:

~~~text
ACTIVE
  -> DELETE_REQUESTED
  -> SOFT_DELETED
  -> PURGE_PENDING
  -> PURGING
  -> PURGED
~~~

Không chỉ đổi tên file thành hậu tố .deleted rồi coi như đã xóa. Trạng thái soft delete cần được lưu bền vững trong metadata hoặc tombstone để restart không làm record trở lại ACTIVE.

Nếu record được restore trong grace period, phải có thao tác restore rõ ràng, kiểm tra hold và revision, sau đó chuyển về trạng thái hợp lệ. Không xóa tombstone cũ mà không ghi audit event phục hồi.

## 8. State machine cho cleanup

Một state machine giúp xử lý retry và crash:

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> DELETE_REQUESTED: policy hoặc yêu cầu xóa
    DELETE_REQUESTED --> HELD: hold/reference/lease còn tồn tại
    HELD --> DELETE_REQUESTED: hold gỡ; yêu cầu được đánh giá lại
    HELD --> PURGE_PENDING: hold gỡ; tiếp tục checkpoint purge
    DELETE_REQUESTED --> SOFT_DELETED: yêu cầu được chấp nhận; retention/hold đã kiểm tra
    SOFT_DELETED --> RESTORED: restore trong grace period
    RESTORED --> ACTIVE
    SOFT_DELETED --> PURGE_PENDING: purgeEligibleAt tới; dependency đã kiểm tra
    PURGE_PENDING --> PURGING: worker claim
    PURGING --> PURGED: mọi bước purge đã xác minh
    PURGING --> PURGE_RETRY: lỗi có thể retry
    PURGE_RETRY --> PURGING: retry sau backoff
    PURGING --> HELD: hold mới hoặc dependency mới
~~~

Vì HELD có thể được đi vào từ nhiều trạng thái, metadata cần lưu `resumeState` hoặc checkpoint tương đương. Khi hold được gỡ, chỉ quay về DELETE_REQUESTED nếu chưa soft-delete; nếu đã purge một phần thì tiếp tục từ PURGE_PENDING/PURGE_RETRY theo checkpoint.

Các trạng thái phải có semantics rõ:

- DELETE_REQUESTED: có yêu cầu hoặc policy yêu cầu xóa, chưa khẳng định đủ điều kiện.
- HELD: tạm dừng vì hold hoặc dependency; lưu lý do và chủ thể đặt hold.
- SOFT_DELETED: không còn được dùng trong read path thông thường.
- PURGE_PENDING: đã hết grace period và sẵn sàng được worker claim.
- PURGING: worker đang thực hiện các bước xóa có lease.
- PURGE_RETRY: có lỗi, giữ checkpoint để tiếp tục.
- PURGED: nội dung chính đã được xóa theo phạm vi policy; trạng thái này không tự khẳng định mọi backup đã hết retention.

Không xóa metadata ngay khi xóa payload. Giữ tombstone hoặc audit record đủ lâu để ngăn dữ liệu cũ được nhập lại từ backup, replica hoặc retry muộn.

Nếu hold xuất hiện sau khi một số bước purge đã hoàn tất, trạng thái HELD phải giữ checkpoint và đánh dấu phạm vi đã xóa một phần. Khi hold được gỡ, worker xác minh lại dependencies rồi tiếp tục từ checkpoint; không chuyển record về ACTIVE hoặc giả định có thể khôi phục các byte đã xóa.

## 9. Legal hold và operational pin

Legal hold là điều kiện giữ dữ liệu bất kể retention timer đã hết. Operational pin có thể được dùng khi:

- Đang điều tra incident.
- Một migration hoặc export đang sử dụng dữ liệu.
- Snapshot/recovery cần giữ generation cũ.
- Có job đang đọc một blob dài hạn.
- Một transaction chưa kết thúc.

Hold cần có owner, lý do, phạm vi, thời điểm tạo và sự kiện gỡ hold. Không dùng một boolean không rõ nguồn gốc nếu hệ thống cần audit. Có thể có nhiều hold cùng lúc; gỡ một hold không được gỡ các hold còn lại.

Eligibility phải kiểm tra hold ở cả bước claim lẫn bước purge. Nếu hold được tạo sau khi worker claim nhưng trước khi xóa payload, worker phải dừng trước thao tác không thể đảo ngược.

## 10. Tham chiếu và dependency

Một file không được xóa chỉ vì tuổi của nó đã vượt retention nếu còn dependency:

- Index entry trỏ tới segment/offset.
- Manifest hoặc CURRENT pointer trỏ tới generation.
- Record nghiệp vụ trỏ tới blob.
- Backup catalog cần file làm nguồn restore.
- Snapshot đang được reader lease giữ.
- Một transaction hoặc compaction job chưa hoàn tất.

Phải xác định quan hệ nào là authoritative. Nếu reference count có thể sai do crash hoặc bug, hãy xác minh bằng catalog/manifest hoặc reconciliation job trước purge.

Đối với segment chứa nhiều record, có thể đánh dấu record hết hạn trong index rồi compaction sang generation mới. Chỉ xóa segment cũ sau khi generation mới được publish, validate và không còn reader lease. Không xóa trực tiếp byte giữa file nếu format dựa vào offset hoặc index.

## 11. Tombstone ngăn dữ liệu sống lại

Giả sử record X bị xóa ở generation 19. Một backup generation 18 vẫn chứa X. Nếu restore backup mà không có tombstone xóa sau generation 18, record X có thể xuất hiện trở lại.

Tombstone là bằng chứng bền vững rằng một key hoặc version đã bị xóa:

~~~text
key = customer/42/document/7
deletedAt = 2026-12-09T04:00:00Z
deleteRevision = 19
reason = RETENTION_EXPIRED
~~~

Khi restore hoặc replay backup, hệ thống áp tombstone có revision mới hơn dữ liệu cũ. Chỉ compact tombstone khi mọi backup, replica, export và consumer có thể mang dữ liệu cũ đã hết retention hoặc đã được chứng minh không thể tái nhập.

Tombstone không nhất thiết giữ payload. Nó giữ key/version, revision, thời điểm và bằng chứng xóa tối thiểu theo policy.

## 12. Thứ tự xóa các lớp dữ liệu

Một quy trình purge có thể gồm:

1. Đánh dấu record không còn được phục vụ.
2. Ghi tombstone bền vững.
3. Loại reference khỏi catalog/index hoặc publish generation index mới.
4. Chờ reader lease, transaction và snapshot không còn phụ thuộc.
5. Xóa payload/segment hoặc đánh dấu để compaction.
6. Xóa bản sao dẫn xuất có thể rebuild.
7. Lập lịch xử lý replica và backup theo policy riêng.
8. Ghi audit event kết quả, lỗi và phạm vi chưa hoàn tất.

Thứ tự cụ thể tùy storage protocol. Không xóa payload trước khi có tombstone bền vững nếu restore có thể mang payload cũ trở lại mà không biết nó đã bị xóa.

## 13. Backup và replica có retention riêng

Xóa record khỏi active store không đồng nghĩa record đã biến mất khỏi backup. Backup thường có retention theo snapshot, không theo từng record. Một yêu cầu xóa có thể chỉ được phản ánh trong backup khi snapshot cũ hết hạn hoặc khi backup được rewrite theo quy trình riêng.

Policy cần nói rõ:

- Backup nào có thể chứa dữ liệu đã bị xóa?
- Backup giữ tối đa bao lâu?
- Có immutable/WORM retention hoặc legal hold không?
- Khi restore, tombstone được replay từ đâu?
- Có cần selective purge hoặc crypto-erasure không?
- Ai xác nhận xóa trên replica và bản export?

Không hứa rằng purge active file lập tức xóa mọi bản sao nếu backup retention không hỗ trợ điều đó. Báo cáo trạng thái theo từng lớp: active store, replica, backup, cache, export và audit. Với crypto-erasure, phải chứng minh key chỉ dùng cho đúng phạm vi dữ liệu và không còn bản sao key có thể giải mã; xóa một key dùng chung không phải xóa chọn lọc.

## 14. Dọn journal và checkpoint

Journal không được xóa chỉ vì file cũ. Một segment journal chỉ có thể được archive hoặc reclaim khi:

- Mọi transaction trong segment đã được xử lý theo recovery protocol.
- Checkpoint mới đã được force và xác minh.
- Không còn transaction đang tham chiếu log sequence trong segment.
- Snapshot/backup cần thiết đã được xác nhận.
- Recovery có thể bắt đầu từ checkpoint còn giữ.
- Không còn reader hoặc replication consumer cần replay segment đó.

Xác định safe truncation LSN bằng protocol, không dựa vào mtime hoặc tên file. Nếu có nhiều replica/consumer, safe point thường phụ thuộc consumer chậm nhất còn được yêu cầu duy trì.

## 15. Dọn index và cache

Index và cache thường là dữ liệu dẫn xuất nhưng vẫn có thể đang được reader sử dụng:

- Đánh dấu generation cũ là retired.
- Publish index generation mới.
- Giữ index cũ cho reader lease.
- Chỉ reclaim sau khi lease hết và có thể rebuild từ source đã xác minh.
- Ghi checksum/generation của index mới để recovery không dùng nhầm.

Cache có thể dùng TTL hoặc quota eviction, nhưng eviction không được xóa nguồn chuẩn. Nếu cache chứa dirty write chưa được flush, nó không còn là cache thuần và phải tuân theo durability protocol.

## 16. Temporary file và upload dở dang

Temporary file cần namespace riêng và lifecycle rõ:

~~~text
store/
  staging/
    upload-<id>.part
  active/
  quarantine/
  trash/
~~~

Không xóa file staging chỉ dựa vào tuổi nếu upload session còn active. Dùng upload state, lease hoặc heartbeat có timeout. Khi process chết, lease hết hạn mới cho phép cleanup claim file.

Trước khi xóa:

- Kiểm tra không có session đang sở hữu file.
- Kiểm tra file không được publish vào manifest.
- Xác minh không có transaction đang commit.
- Dùng grace period để xử lý timeout/retry của client.
- Ghi audit nếu file có payload nhạy cảm hoặc dung lượng lớn.

Nếu upload đã hoàn tất nhưng DB/catalog publish chưa rõ kết quả, đọc lại trạng thái theo idempotency key trước khi xóa. Không xóa object chỉ vì client nhận timeout.

## 17. Dọn file an toàn trong Java

Cleanup phải giới hạn trong root được quản lý. Không nối trực tiếp tên file do người dùng cung cấp vào đường dẫn và gọi delete. Cần chuẩn hóa path, từ chối path thoát root, không follow symlink và kiểm tra file type.

Ví dụ xóa một file candidate đã được policy chọn:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

final class ManagedFileDeletion {
    static boolean deleteManagedFile(Path configuredRoot, Path relativePath)
            throws IOException {
        Path root = configuredRoot.toRealPath();
        if (relativePath.isAbsolute() || relativePath.getRoot() != null) {
            throw new IOException("Relative path is required");
        }
        for (Path part : relativePath) {
            if (part.toString().equals("..")) {
                throw new IOException("Parent traversal is not allowed");
            }
        }
        Path candidate = root.resolve(relativePath).normalize();

        if (!candidate.startsWith(root) || candidate.equals(root)) {
            throw new IOException("Candidate is outside the managed root");
        }

        Path parent = candidate.getParent();
        if (parent == null) {
            throw new IOException("Candidate parent escapes the managed root");
        }

        Path current = root;
        for (Path part : root.relativize(parent)) {
            current = current.resolve(part);
            BasicFileAttributes parentAttrs;
            try {
                parentAttrs = Files.readAttributes(
                    current,
                    BasicFileAttributes.class,
                    LinkOption.NOFOLLOW_LINKS);
            } catch (NoSuchFileException missingParent) {
                return false;
            }
            if (!parentAttrs.isDirectory() || parentAttrs.isSymbolicLink()) {
                throw new IOException("Parent must be a managed directory without symlinks");
            }
        }
        if (!parent.toRealPath().startsWith(root)) {
            throw new IOException("Candidate parent escapes the managed root");
        }

        BasicFileAttributes attrs;
        try {
            attrs = Files.readAttributes(
                candidate,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
        } catch (NoSuchFileException alreadyAbsent) {
            return false;
        }
        if (!attrs.isRegularFile() || attrs.isSymbolicLink()) {
            throw new IOException("Only managed regular files may be deleted");
        }

        return Files.deleteIfExists(candidate);
    }
}
~~~

Đây là ví dụ kiểm tra cơ bản, không phải hàng rào chống mọi race. Nếu một actor không tin cậy có thể thay directory entry giữa lúc kiểm tra và delete, vẫn tồn tại TOCTOU. Giới hạn quyền ghi vào managed root, đồng bộ cleanup bằng lock/lease và ưu tiên thao tác tương đối qua SecureDirectoryStream khi provider hỗ trợ. Không follow symlink trong recursive walk; chỉ xóa symlink như một entry nếu policy cho phép, tuyệt đối không đi theo target của nó.

Không nhận một absolute path tùy ý từ record rồi xóa. Lưu ID tương đối hoặc object key theo grammar đã kiểm tra, và resolve bên trong root cố định.

## 18. Xóa thư mục và cây file

Để xóa cây file, cần walk từ leaf lên parent và không follow symbolic link:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

final class ManagedTreeDeletion {
    static void deleteTreeWithoutFollowingLinks(Path tree) throws IOException {
        Files.walkFileTree(tree, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(
                    Path file, BasicFileAttributes attrs) throws IOException {
                Files.deleteIfExists(file);
                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult postVisitDirectory(
                    Path dir, IOException error) throws IOException {
                if (error != null) {
                    throw error;
                }
                Files.deleteIfExists(dir);
                return FileVisitResult.CONTINUE;
            }
        });
    }
}
~~~

Hàm trên chỉ minh họa visitor không theo link mặc định. Trước khi gọi, caller phải xác minh cây nằm dưới managed root, được claim độc quyền và không chứa file đang hoạt động. Trong production, cần xử lý giới hạn số entry, lỗi giữa chừng, audit và retry. Không gọi hàm này với path lấy trực tiếp từ input người dùng.

Nếu cleanup chạy trên thư mục có writer khác, file có thể được tạo lại trong lúc walk. Dùng một thư mục quarantine đã được tách khỏi active namespace hoặc lock/lease bảo vệ toàn bộ cây trước khi purge.

## 19. Quarantine trước khi purge

Với file store, có thể chuyển candidate sang quarantine trước khi xóa:

1. Claim candidate bằng lock/lease.
2. Kiểm tra lại eligibility và references.
3. Ghi tombstone hoặc trạng thái DELETE_PENDING bền vững.
4. Atomic move file sang thư mục quarantine trên cùng filesystem.
5. Force file/directory theo durability contract.
6. Giữ trong grace period ngắn để rollback hoặc kiểm tra.
7. Purge file trong quarantine.
8. Ghi trạng thái PURGED.

Atomic move không đảm bảo cross-filesystem. Nếu source và quarantine khác filesystem, move có thể thất bại hoặc phải copy/delete; không coi đó là atomic. Khi cần giữ nguyên durability, dùng cùng filesystem và kiểm thử ATOMIC_MOVE trên provider thực tế.

Quarantine không thay thế tombstone. Sau restore, file cũ có thể được đưa lại từ backup; tombstone vẫn cần để ngăn phục hồi nhầm.

## 20. Cleanup worker có thể chạy lặp lại

Worker nên xử lý theo batch nhỏ:

~~~text
for each candidate:
    claim candidate with lease
    re-read current metadata
    if hold/reference/lease exists:
        release claim and record HELD
        continue
    persist DELETE_PENDING or tombstone
    perform one idempotent purge step
    persist checkpoint
    retry transient failures with backoff
    release claim
~~~

Mỗi bước phải chịu được crash:

- Crash trước tombstone: record vẫn active, job có thể đánh giá lại.
- Crash sau tombstone trước xóa payload: retry tiếp tục xóa.
- Crash sau xóa payload trước cập nhật trạng thái: deleteIfExists hoặc HEAD/checksum xác nhận không còn payload rồi tiếp tục.
- Crash sau xóa index trước xóa segment: reconciliation hoàn tất phần còn lại.

Không giữ một transaction/lock khổng lồ cho toàn bộ hàng triệu file. Claim theo record, segment hoặc partition, đặt lease timeout, giới hạn batch và checkpoint sau từng đơn vị bền vững.

## 21. Idempotency và retry

Cleanup phải idempotent: chạy hai lần không làm hỏng trạng thái và không xóa dữ liệu mới. Để đạt điều đó:

- Mỗi deletion request có ID duy nhất.
- Gắn deletion request với record revision hoặc generation cụ thể.
- Không dùng key có thể được tái sử dụng cho một object mới.
- Xác minh revision trước purge.
- Ghi checkpoint theo từng artifact.
- Phân loại lỗi transient/permanent.
- Dùng exponential backoff có jitter và giới hạn retry.
- Giữ lỗi permanent trong quarantine/dead-letter để operator xử lý.

Nếu tên file được tái sử dụng, cleanup job cũ có thể xóa nhầm file mới tạo cùng pathname. Dùng generation/UUID hoặc content-addressed name, và kiểm tra file identity/revision trước khi xóa.

## 22. Phối hợp nhiều cleanup worker

Nhiều worker có thể cùng thấy một candidate. Dùng claim atomic:

- Database: update trạng thái bằng compare-and-set theo revision.
- File store: lock file ổn định hoặc atomic create claim marker bằng CREATE_NEW.
- Object store: conditional write theo ETag/version nếu provider hỗ trợ.

Claim cần owner ID, lease expiry và fencing token/revision tăng đơn điệu. Worker cũ đã hết lease không được tiếp tục xóa sau khi worker mới nhận claim. Trước mỗi thao tác phá hủy, kiểm tra fencing token hiện tại.

File lock thường advisory và phụ thuộc filesystem. Nếu nhiều host cùng cleanup qua NFS/SMB, kiểm thử semantics lock/lease; nếu không thể chứng minh an toàn, chỉ chạy một cleanup coordinator hoặc dùng database làm nơi claim.

## 23. Quản lý quota và cleanup theo áp lực dung lượng

Retention là policy về dữ liệu cần giữ; quota eviction là policy xử lý thiếu tài nguyên. Không được xóa dữ liệu bắt buộc giữ chỉ vì volume gần đầy.

Khi dung lượng vượt ngưỡng:

1. Cảnh báo sớm theo free bytes, inode và growth rate.
2. Dừng hoặc throttle workload tạo dữ liệu tạm không cần thiết.
3. Dọn cache/rebuildable data theo policy.
4. Archive hoặc compact dữ liệu đủ điều kiện.
5. Mở rộng volume hoặc chuyển tier nếu cần.
6. Chỉ purge dữ liệu nghiệp vụ khi retention eligibility đạt.

Tách ngưỡng cảnh báo, ngưỡng throttle và ngưỡng emergency. Nếu chỉ bắt đầu cleanup khi volume đã đầy, chính cleanup có thể không còn đủ dung lượng để tạo temp file, manifest hoặc compaction output.

## 24. Audit trail cho deletion

Một deletion event nên ghi:

- Deletion request ID.
- Data class và record/object ID đã mask phù hợp.
- Policy/version đã áp dụng.
- Retention basis và retain-until.
- Người hoặc service yêu cầu.
- Hold/reference check result.
- Thời điểm soft delete, quarantine và purge.
- Artifact/replica/backup scope đã xử lý.
- Kết quả, lỗi và retry count.
- Worker ID và correlation ID.

Audit log nên append-only hoặc được bảo vệ khỏi chỉnh sửa/xóa bởi cùng worker cleanup. Không ghi payload nhạy cảm vào log chỉ để chứng minh đã xóa.

## 25. Metric và cảnh báo

Theo dõi:

| Metric | Mục đích |
|---|---|
| eligible_candidates | Số candidate đủ điều kiện |
| held_candidates | Số candidate bị hold/reference/lease |
| delete_queue_age | Tuổi của request chờ xử lý lâu nhất |
| purge_success_total | Số artifact purge thành công |
| purge_failure_total | Số lỗi purge theo loại |
| purge_retry_total | Số retry |
| bytes_reclaimed | Dung lượng đã thu hồi |
| quarantine_bytes | Dung lượng đang chờ purge |
| tombstone_lag | Độ trễ đồng bộ tombstone tới consumer |
| backup_expiry_lag | Độ trễ tới khi backup cũ hết retention |

Không chỉ đo số file đã xóa. Một job có thể báo thành công nhưng không giải phóng dung lượng do file vẫn được giữ bởi snapshot, hard link, replica hoặc open handle. Đo cả logical bytes, physical bytes và backlog.

## 26. Lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Xóa theo mtime | Xóa nhầm file vừa restore/copy hoặc giữ sai thời hạn | Dùng retention metadata có nguồn |
| Chỉ kiểm tra tuổi file | Bỏ qua legal hold và reference | Kiểm tra toàn bộ eligibility predicate |
| Xóa payload trước tombstone | Restore có thể làm dữ liệu sống lại | Persist tombstone trước purge |
| Xóa record metadata ngay | Mất bằng chứng và không retry được | Giữ tombstone/audit |
| Xóa segment chứa record còn hiệu lực | Mất nhiều record hơn dự kiến | Compaction và generation publish |
| Recursive delete theo user path | Path traversal hoặc symlink escape | Root containment, no-follow và quyền hạn chế |
| Không có lease/claim | Hai worker xóa cùng artifact hoặc race với reader | Atomic claim và fencing |
| Cleanup chỉ chạy một lần | Crash giữa chừng để lại trạng thái không rõ | Idempotent state machine và retry |
| Coi backup đã xóa cùng active store | Không đáp ứng retention/erasure | Policy riêng cho backup và restore tombstone |
| Cleanup chỉ khi disk full | Không còn headroom để compaction | Cảnh báo và dọn theo quota sớm |

## 27. Kiểm thử retention và deletion

Test cần bao gồm:

| Kịch bản | Kết quả mong đợi |
|---|---|
| Record chưa tới retainUntil | Không đủ điều kiện xóa |
| Record hết hạn nhưng có legal hold | Chuyển HELD, không purge |
| Record hết hạn nhưng còn reference | Không purge |
| Reader lease còn hoạt động | Cleanup chờ hoặc retry |
| Hold được tạo sau khi worker claim | Worker dừng trước purge |
| Crash sau tombstone | Retry xóa payload, không phục hồi ACTIVE |
| Crash sau payload delete trước status update | Retry xác minh payload vắng mặt rồi hoàn tất |
| Restore backup cũ | Tombstone ngăn record đã xóa sống lại |
| Symlink trỏ ra ngoài root | Cleanup không đi theo target |
| Relative path chứa .. | Bị từ chối |
| File được thay thế giữa check và delete | Lock/permission/SecureDirectoryStream ngăn race theo threat model |
| Hai worker claim cùng candidate | Chỉ một worker có fencing token hợp lệ |
| Object store timeout sau delete | Retry kiểm tra version/state trước khi kết luận |
| Backup còn trong retention | Report active purge hoàn tất nhưng backup scope vẫn pending |
| Volume gần đầy | Cleanup ưu tiên cache/temp hợp lệ và giữ headroom |

Kiểm thử cả thời gian bằng clock có thể điều khiển thay vì sleep dài. Kiểm thử timezone, DST, tháng ngắn và timestamp thiếu/null. Integration test cần chạy trên filesystem và object store adapter thực tế để xác minh lock, rename, delete và consistency.

## 28. Checklist trước khi bật cleanup production

- Mỗi data class có owner, purpose và retention basis?
- Nguồn timestamp có đáng tin cậy và timezone rõ ràng?
- Policy phân biệt retention, expiration, soft delete và purge?
- Legal hold và operational pin có owner/audit?
- Eligibility kiểm tra references, leases, transaction và recovery dependencies?
- Grace period có phù hợp với nhu cầu restore?
- Tombstone được ghi bền vững trước purge?
- Backup, replica, export và audit có policy riêng?
- Journal chỉ reclaim sau safe checkpoint/LSN?
- Cleanup path được giới hạn trong managed root và không follow symlink?
- Claim/lease/fencing ngăn worker cũ hoặc worker trùng?
- Retry idempotent và có dead-letter cho lỗi permanent?
- Có dry-run, rate limit, batch size và emergency stop?
- Audit và metric phân biệt active store với backup/replica?
- Có test crash ở từng bước và restore backup cũ?

## 29. Dry-run và rollout chính sách

Không bật purge toàn bộ dữ liệu ngay sau khi viết policy. Triển khai theo từng bước:

1. **Inventory-only:** chỉ liệt kê candidate và lý do; không đổi metadata hoặc file.
2. **Dry-run:** tính eligibility, dự kiến dung lượng thu hồi, số hold/reference và các ngoại lệ.
3. **Review:** owner xác nhận data class, retention basis, grace period và số lượng candidate bất thường.
4. **Canary:** chạy trên một tenant/partition hoặc một nhóm file được kiểm soát.
5. **Soft-delete:** bật state transition nhưng chưa purge payload.
6. **Purge giới hạn:** bật purge với batch nhỏ, rate limit và emergency stop.
7. **Mở rộng:** tăng dần scope sau khi metric, audit và restore test đạt.

Dry-run phải dùng cùng predicate với production cleanup nhưng không thực hiện claim lâu dài, rename, tombstone hoặc delete. Report nên ghi policy version, thời điểm đánh giá, số candidate theo trạng thái, dung lượng dự kiến, số bị hold và lý do không đủ điều kiện.

Nếu số candidate tăng đột biến, timestamp thiếu, reference count âm hoặc tỷ lệ purge lỗi vượt ngưỡng, tự động dừng job và yêu cầu operator review. Không tự nới retention để giải phóng dung lượng.

## Kết luận

Chính sách thời hạn lưu phải bắt đầu từ data class, owner, purpose và mốc thời gian đáng tin cậy. Một record chỉ đủ điều kiện xóa khi đã hết retention và grace period, không còn legal hold, reference, lease, transaction hoặc dependency recovery. Ghi tombstone bền vững trước purge để dữ liệu không sống lại sau restore; giữ backup và replica theo policy riêng; dùng state machine, claim/fencing và retry idempotent để cleanup chịu được crash. Với file system, giới hạn mọi thao tác trong managed root, không follow symlink và kiểm soát race giữa kiểm tra với xóa. Theo dõi backlog, bytes thu hồi và phạm vi backup chưa hết hạn. Xóa đúng là một quy trình có bằng chứng và thứ tự, không phải một lệnh delete chạy theo tuổi file.
