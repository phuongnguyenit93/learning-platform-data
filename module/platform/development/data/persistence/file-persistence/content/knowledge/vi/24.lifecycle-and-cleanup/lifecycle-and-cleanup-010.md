# Thiết kế chế độ kiểm tra trước khi thực hiện dọn dẹp

## 1. Vì sao cần kiểm tra trước khi xóa?

Dọn dẹp là thao tác có khả năng làm mất dữ liệu. Một file trông có vẻ cũ có thể vẫn được manifest tham chiếu, một segment tưởng là orphan có thể đang được reader sử dụng, hoặc một snapshot có thể là bản phục hồi duy nhất còn lại.

Nếu chương trình vừa tìm ứng viên vừa xóa ngay, người vận hành khó biết trước:

- Tệp nào sẽ bị tác động.
- Vì sao từng tệp được chọn.
- Tổng dung lượng có thể giải phóng.
- Có dữ liệu nào đang được reader, writer hoặc backup sử dụng không.
- Chính sách retention nào đã được áp dụng.
- Điều gì sẽ xảy ra nếu quá trình dừng giữa chừng.

**Chế độ kiểm tra (dry-run/check mode)** tách việc xác định ứng viên khỏi việc thực hiện thay đổi. Nó tạo một kế hoạch có thể xem xét, lưu lại và đối chiếu trước khi người vận hành cho phép thực thi.

Với hệ thống lưu trữ tệp trong Java, chế độ kiểm tra đặc biệt hữu ích cho việc dọn temporary file, orphan segment, snapshot hết hạn, log archive và generation cũ.

## 2. Phân biệt scan, plan, quarantine và delete

Không nên gộp mọi bước vào một lệnh cleanup duy nhất. Một quy trình rõ ràng có thể có bốn giai đoạn:

| Giai đoạn | Công việc | Có thay đổi dữ liệu mục tiêu? |
| --- | --- | --- |
| Scan | Duyệt metadata và thu thập trạng thái | Không chủ ý thay đổi nội dung |
| Plan | Áp dụng policy, phân loại và tạo báo cáo | Không |
| Quarantine | Chuyển ứng viên sang vùng cách ly | Có |
| Delete | Xóa vĩnh viễn sau thời gian chờ và xác minh | Có |

Dry-run chỉ thực hiện scan và plan. Nó không được rename, truncate, move, chmod, ghi marker hoặc xóa tệp mục tiêu.

Có thể cho phép ghi báo cáo ra stdout hoặc một report root riêng. Đây là side effect của báo cáo, cần được ghi rõ trong giao diện lệnh; nó không được thay đổi data root đang được kiểm tra.

## 3. Xác định hợp đồng của chế độ kiểm tra

Trước khi triển khai, cần viết rõ dry-run cam kết điều gì:

- Không xóa hoặc ghi đè file dữ liệu.
- Không di chuyển file sang thư mục quarantine.
- Không thay đổi manifest, index, retention marker hoặc trạng thái commit.
- Không thay đổi quyền truy cập hay timestamp do ứng dụng chủ động.
- Mọi ứng viên đều có kết quả và lý do phân loại.
- Lỗi không đọc được metadata được báo là unknown/blocked, không bị bỏ qua như thể file an toàn.
- Báo cáo nêu rõ thời điểm scan, policy version, data generation và phạm vi root.

Đọc metadata có thể làm filesystem cập nhật access time tùy cấu hình mount và provider. Java NIO không cung cấp một cam kết portable rằng mọi lần đọc đều không thay đổi bất kỳ metadata vật lý nào. Nếu yêu cầu kiểm tra tuyệt đối không làm thay đổi filesystem metadata, hãy dùng snapshot read-only hoặc môi trường mount được cấu hình phù hợp, rồi xác minh trên nền tảng triển khai.

## 4. Chọn chế độ chạy một cách tường minh

Không nên suy luận rằng lệnh cleanup thiếu tham số thì có nghĩa là cho phép xóa. Chọn chế độ rõ ràng:

~~~text
cleanup --dry-run
cleanup --write-plan plan-2026-12-09.json
cleanup --apply-plan plan-2026-12-09.json
cleanup --quarantine-expired
cleanup --delete-quarantined
~~~

Gợi ý hợp đồng CLI:

- Không có mode: mặc định dry-run hoặc báo thiếu mode.
- dry-run: chỉ scan và in báo cáo.
- write-plan: tạo plan artifact trong report root được cấu hình.
- apply-plan: yêu cầu plan ID cụ thể và kiểm tra lại toàn bộ điều kiện.
- quarantine: chỉ chuyển file đã được phê duyệt vào vùng cách ly.
- delete-quarantined: chỉ xóa các mục đã hết thời gian chờ.

Không dùng một cờ mơ hồ như force để vừa bỏ qua kiểm tra vừa xóa. Nếu có thao tác override, cần quyền quản trị riêng, lý do audit và phạm vi giới hạn.

## 5. Xác định đối tượng nào được phép dọn

Mỗi loại dữ liệu cần lifecycle policy riêng. Ví dụ:

| Loại dữ liệu | Điều kiện có thể đủ để xem xét dọn |
| --- | --- |
| Temporary upload chưa hoàn tất | Quá timeout, không có upload session còn hoạt động |
| Staging file | Không được transaction/job nào tham chiếu và quá thời gian chờ |
| Orphan segment | Không nằm trong manifest/generation hợp lệ hoặc đang được build |
| Snapshot cũ | Đã có snapshot thay thế, hết retention và không bị pin |
| Log archive | Quá retention theo log policy và đã được backup nếu bắt buộc |
| Quarantine file | Hết grace period và không có legal hold |
| Cache file có thể dựng lại | Không được tiến trình nào sử dụng và có thể tái tạo |

Không dùng một ngưỡng tuổi duy nhất cho mọi loại tệp. Tuổi của file không chứng minh rằng file không còn giá trị.

## 6. Phân biệt eligible, keep và blocked

Một kế hoạch tốt không chỉ có hai trạng thái delete/skip. Nên có ít nhất ba trạng thái:

- **ELIGIBLE:** đáp ứng policy và có đủ bằng chứng để đưa vào kế hoạch dọn.
- **KEEP:** hợp lệ nhưng chưa đến hạn hoặc vẫn cần giữ.
- **BLOCKED:** không đủ bằng chứng, có lỗi, đang được sử dụng hoặc vi phạm ranh giới an toàn.

Ví dụ:

| Tình huống | Trạng thái | Lý do |
| --- | --- | --- |
| Temp file hết hạn, không có lease | ELIGIBLE | Đã quá TTL và không được tham chiếu |
| Snapshot còn trong retention | KEEP | Chưa đến ngày hết hạn |
| Segment được manifest hiện hành tham chiếu | KEEP | Vẫn là dữ liệu live |
| Không đọc được file attributes | BLOCKED | Không đủ bằng chứng |
| Đường dẫn chứa symlink không được phép | BLOCKED | Không thể xác minh phạm vi |
| Không biết file thuộc generation nào | BLOCKED | Metadata không đầy đủ |

Mặc định an toàn là fail closed: thiếu dữ liệu hoặc có lỗi thì không đưa file vào danh sách xóa.

## 7. Viết policy bằng điều kiện có thể giải thích

Một cleanup policy cần được version hóa và diễn đạt thành các điều kiện kiểm tra được:

1. Root nằm trong allowlist.
2. Đối tượng có loại file được policy quản lý.
3. Trạng thái lifecycle cho phép dọn.
4. Thời điểm hết hạn đã qua.
5. Không được manifest hiện hành tham chiếu.
6. Không thuộc generation đang được publish hoặc merge.
7. Không có reader pin, writer lease hoặc job đang hoạt động.
8. Backup bắt buộc đã hoàn tất và được xác minh.
9. Không có legal hold hoặc retention override.
10. Fingerprint hiện tại có thể được ghi nhận để revalidate khi apply.

Không suy ra điều kiện "không được tham chiếu" chỉ từ việc không tìm thấy file trong một thư mục. Phải dùng manifest/index hoặc metadata nguồn có thẩm quyền.

## 8. Dùng thời điểm và retention một cách nhất quán

Policy phải chỉ rõ timestamp nào có ý nghĩa:

- createdAt: thời điểm tạo.
- archivedAt: thời điểm chuyển sang archive.
- expiredAt: thời điểm được phép hết hạn.
- lastModifiedTime: thời điểm filesystem ghi nhận thay đổi cuối.
- lastAccessTime: thời điểm truy cập cuối nếu filesystem hỗ trợ.

Không dùng lastAccessTime làm căn cứ mặc định vì filesystem có thể tắt hoặc cập nhật access time không chính xác. lastModifiedTime cũng có thể thay đổi do copy, restore hoặc công cụ quản trị.

Nếu retention là 30 ngày kể từ archivedAt, hãy tính từ archivedAt trong metadata nghiệp vụ. Dùng Instant/UTC cho thời điểm và một Clock có thể inject để test. Quy định rõ điều kiện là nhỏ hơn hay nhỏ hơn/bằng cutoff.

Ví dụ: nếu expiredAt <= now thì đủ điều kiện về thời gian. Không tính "30 ngày" bằng giờ địa phương nếu policy thực chất là khoảng thời gian trôi qua.

## 9. Không xóa dữ liệu còn được tham chiếu

Đối với storage engine có manifest, segment, snapshot hoặc append-only log, việc kiểm tra tham chiếu là điều kiện quan trọng nhất.

Một file chỉ có thể xem là orphan khi:

- Không nằm trong manifest hiện hành.
- Không được snapshot được giữ lại tham chiếu.
- Không nằm trong manifest đang chuẩn bị publish.
- Không thuộc merge/compaction job đang chạy.
- Không được reader hoặc backup job pin.
- Không được transaction/recovery journal tham chiếu.

Scan phải đọc một snapshot nhất quán của metadata. Nếu manifest đổi giữa lúc scan, kết quả có thể trộn hai generation và đánh dấu nhầm file đang dùng.

Hãy lưu generation ID hoặc commit sequence mà scan đã quan sát để người review biết phạm vi của kết luận.

## 10. Pin snapshot hoặc khóa trong lúc scan

Có hai cách phổ biến để giữ trạng thái tham chiếu nhất quán:

**Pin snapshot:** lấy manifest hiện hành một lần, giữ generation ID và commit sequence trong toàn bộ lần scan. Reader/writer tiếp tục hoạt động theo protocol, còn plan được hiểu là kết quả trên snapshot đã pin.

**Lấy lock đọc:** dùng read lock hoặc shared FileLock nếu mọi process tham gia tuân thủ giao thức. Lock bảo vệ metadata khỏi thay đổi trong thời gian scan.

Không giữ lock dài hơn cần thiết. Với kho lớn, scan có thể kéo dài; pin generation bất biến thường ít ảnh hưởng writer hơn. Nếu metadata mutable, phải dùng lock hoặc version check trước/sau scan.

FileLock là advisory và phụ thuộc filesystem/provider. Nó không bảo vệ khỏi process không tuân thủ lock protocol.

## 11. Giới hạn phạm vi root và kiểm tra path

Cleanup chỉ được phép tác động trong một tập root được cấu hình trước. Không nhận đường dẫn root tùy ý từ tham số do người dùng không tin cậy cung cấp.

Các nguyên tắc:

- Root phải là absolute path.
- Chuẩn hóa path trước khi so sánh.
- Xác định real path của root theo policy.
- Từ chối root trùng hoặc nằm trong public root, release root hay system root.
- Dùng Path.startsWith(Path) để so sánh theo thành phần, không so sánh chuỗi.
- Không cho phép path tương đối thoát khỏi root.
- Ghi root identity vào plan để revalidate lúc apply.

Không dựa vào một phép normalize() duy nhất để chống symlink. Path con có thể chứa symbolic link hoặc parent directory có thể bị thay thế sau bước kiểm tra.

## 12. Không đi theo symbolic link khi scan

Khi duyệt cây thư mục, mặc định không đi theo symbolic link. Symlink cần được phân loại riêng:

- Link trỏ ra ngoài root: BLOCKED.
- Link trỏ vào root khác: BLOCKED hoặc KEEP theo policy, không tự follow.
- Link hỏng: BLOCKED.
- Link không thể xác minh: BLOCKED.

Java Files.walkFileTree() không đi theo symbolic link nếu không truyền FOLLOW_LINKS. Trong visitFile, kiểm tra BasicFileAttributes.isSymbolicLink() trước khi chấp nhận file thường.

Không dùng Files.walk(root) rồi xóa đệ quy mà không kiểm soát link. Nếu một parent bị thay thành symlink giữa scan và apply, thao tác dựa trên đường dẫn cũ có thể tác động ngoài root.

## 13. Fingerprint để nhận diện file đã scan

Plan cần lưu bằng chứng nhận diện đối tượng tại thời điểm scan. Một fingerprint có thể gồm:

- Relative path.
- File type.
- File key nếu provider hỗ trợ.
- Size.
- Last modified time.
- Generation/record ID.
- SHA-256 digest khi cần xác minh nội dung.
- Policy và metadata version đã dùng để phân loại.

Size và mtime chỉ là tín hiệu, không phải bằng chứng nội dung không đổi. File key có thể không tồn tại hoặc bị tái sử dụng sau khi xóa. Với dữ liệu bất biến, generation ID và manifest digest thường là bằng chứng tốt hơn.

Nếu file có thể bị sửa tại chỗ, cân nhắc hash nội dung trong scan hoặc khi apply. Với file lớn, chi phí đọc hash cần được đo và có thể dùng immutable generation thay thế.

## 14. Tạo plan artifact có thể review

Plan nên là một artifact bất biến, có ID và policy version:

~~~json
{
  "planVersion": 1,
  "planId": "cleanup-2026-12-09-001",
  "createdAt": "2026-12-09T04:00:00Z",
  "rootId": "file-store-prod",
  "rootGeneration": "gen-000042",
  "policyId": "orphan-segment-retention",
  "policyVersion": 3,
  "mode": "DRY_RUN",
  "eligibleCount": 12,
  "keepCount": 38,
  "blockedCount": 2,
  "eligibleBytes": 73400320,
  "candidates": [
    {
      "relativePath": "segments/segment-000011.dat",
      "decision": "ELIGIBLE",
      "reason": "NOT_REFERENCED_AND_RETENTION_EXPIRED",
      "sizeBytes": 1048576,
      "fileKey": "provider-file-key",
      "lastModified": "2026-11-01T08:00:00Z"
    }
  ]
}
~~~

Không ghi secret, plaintext key hoặc nội dung nhạy cảm vào plan. Nếu path có thông tin riêng tư, report cần quyền truy cập hạn chế và thời gian lưu riêng.

Plan artifact nên được ghi vào report root, không ghi vào data root đang scan. Nếu plan được dùng để apply, cần bảo vệ integrity bằng chữ ký/HMAC hoặc lưu ở nơi chỉ pipeline quản trị có quyền sửa.

## 15. Báo cáo phải giải thích vì sao từng file được chọn

Không chỉ in "12 files will be deleted". Mỗi mục nên có:

- Path tương đối.
- Loại dữ liệu.
- Quyết định ELIGIBLE/KEEP/BLOCKED.
- Mã lý do ổn định.
- Thời điểm hết hạn và cutoff.
- Size và tổng dung lượng.
- Generation/manifest đã đối chiếu.
- Bằng chứng backup/lease nếu policy yêu cầu.
- Fingerprint để apply revalidate.

Ví dụ reason code:

| Reason code | Diễn giải |
| --- | --- |
| RETENTION_NOT_EXPIRED | Chưa đến hạn |
| REFERENCED_BY_MANIFEST | Còn được manifest tham chiếu |
| ACTIVE_READER_PIN | Reader còn pin |
| ACTIVE_WRITER_LEASE | Writer/job còn hoạt động |
| BACKUP_NOT_VERIFIED | Backup chưa xác minh |
| LEGAL_HOLD | Có yêu cầu giữ |
| SYMLINK_REJECTED | Symlink không được phép |
| ATTRIBUTES_UNREADABLE | Không đọc được metadata |
| ELIGIBLE_ORPHAN | Orphan đã xác minh và hết retention |

Reason code ổn định giúp dashboard, audit và test không phụ thuộc vào câu văn tự do.

## 16. Ví dụ mô hình dữ liệu cho CleanupPlan

Ví dụ Java 17 dùng record để mô tả plan và candidate. Đây là mô hình dữ liệu; serializer phải có schema version và giới hạn kích thước đầu vào khi đọc plan từ file.

~~~java
import java.time.Instant;
import java.util.List;

enum CleanupDecision {
    ELIGIBLE,
    KEEP,
    BLOCKED
}

record FileFingerprint(
        String fileKey,
        long sizeBytes,
        Instant lastModified,
        String sha256) {
}

record CleanupCandidate(
        String relativePath,
        CleanupDecision decision,
        String reasonCode,
        FileFingerprint fingerprint) {
}

record CleanupPlan(
        int planVersion,
        String planId,
        Instant createdAt,
        String rootId,
        String rootGeneration,
        String policyId,
        int policyVersion,
        List<CleanupCandidate> candidates) {
    CleanupPlan {
        candidates = List.copyOf(candidates);
    }
}
~~~

Không dùng object plan trực tiếp làm quyền xóa. Plan chỉ là kết quả scan; apply phải kiểm tra chữ ký/quyền phê duyệt, policy version, root identity và fingerprint một lần nữa.

Nếu cần tương thích Java 11, thay record bằng class bất biến có constructor kiểm tra và defensive copy cho collection.

## 17. Ví dụ policy chỉ phân loại, không xóa

Policy nên trả về quyết định và lý do, không thực hiện I/O phá hủy:

~~~java
import java.time.Clock;
import java.time.Instant;

record RetentionMetadata(
        Instant expiresAt,
        boolean referenced,
        boolean pinned,
        boolean legalHold,
        boolean backupVerified) {
}

record PolicyResult(
        CleanupDecision decision,
        String reasonCode) {
}

final class CleanupPolicy {
    private final Clock clock;

    CleanupPolicy(Clock clock) {
        this.clock = clock;
    }

    PolicyResult evaluate(RetentionMetadata metadata) {
        if (metadata == null || metadata.expiresAt() == null) {
            return new PolicyResult(
                    CleanupDecision.BLOCKED, "RETENTION_METADATA_MISSING");
        }
        if (metadata.legalHold()) {
            return new PolicyResult(CleanupDecision.KEEP, "LEGAL_HOLD");
        }
        if (metadata.referenced()) {
            return new PolicyResult(
                    CleanupDecision.KEEP, "REFERENCED_BY_MANIFEST");
        }
        if (metadata.pinned()) {
            return new PolicyResult(CleanupDecision.KEEP, "ACTIVE_PIN");
        }
        if (!metadata.backupVerified()) {
            return new PolicyResult(
                    CleanupDecision.BLOCKED, "BACKUP_NOT_VERIFIED");
        }
        if (metadata.expiresAt().isAfter(Instant.now(clock))) {
            return new PolicyResult(
                    CleanupDecision.KEEP, "RETENTION_NOT_EXPIRED");
        }
        return new PolicyResult(
                CleanupDecision.ELIGIBLE, "RETENTION_EXPIRED_AND_UNREFERENCED");
    }
}
~~~

Policy không gọi Files.delete(), Files.move() hoặc thay đổi metadata. Nhờ inject Clock, test có thể cố định thời điểm và kiểm tra ranh giới expiresAt một cách lặp lại được.

Trong ứng dụng thật, RetentionMetadata phải đến từ nguồn có thẩm quyền như manifest, lease registry và backup inventory; không được tạo các cờ này bằng phỏng đoán từ tên file.

## 18. Scanner chỉ đọc metadata và thu thập ứng viên

Một scanner có thể dùng Files.walkFileTree() mà không bật FOLLOW_LINKS:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;

final class CleanupScanner {
    static List<CleanupCandidate> scan(Path configuredRoot)
            throws IOException {

        if (configuredRoot == null || !configuredRoot.isAbsolute()) {
            throw new IOException("Data root phải là absolute path");
        }
        if (Files.isSymbolicLink(configuredRoot)) {
            throw new IOException("Data root không được là symbolic link");
        }

        Path root = configuredRoot.toRealPath();
        List<CleanupCandidate> candidates = new ArrayList<>();

        Files.walkFileTree(root, new SimpleFileVisitor<>() {
            @Override
            public FileVisitResult visitFile(
                    Path file,
                    BasicFileAttributes attrs) {

                Path relative = root.relativize(file);

                if (attrs.isSymbolicLink() || !attrs.isRegularFile()) {
                    candidates.add(new CleanupCandidate(
                            relative.toString(),
                            CleanupDecision.BLOCKED,
                            "UNSUPPORTED_FILE_TYPE",
                            null));
                    return FileVisitResult.CONTINUE;
                }

                Object providerFileKey = attrs.fileKey();
                FileFingerprint fingerprint = new FileFingerprint(
                        providerFileKey == null ? null : providerFileKey.toString(),
                        attrs.size(),
                        attrs.lastModifiedTime().toInstant(),
                        null);

                // Policy/manifest lookup được thực hiện ở bước plan.
                candidates.add(new CleanupCandidate(
                        relative.toString(),
                        CleanupDecision.BLOCKED,
                        "REQUIRES_POLICY_EVALUATION",
                        fingerprint));

                return FileVisitResult.CONTINUE;
            }

            @Override
            public FileVisitResult visitFileFailed(
                    Path file,
                    IOException error) {
                Path relative = root.relativize(file);
                candidates.add(new CleanupCandidate(
                        relative.toString(),
                        CleanupDecision.BLOCKED,
                        "ATTRIBUTES_UNREADABLE",
                        null));
                return FileVisitResult.CONTINUE;
            }
        });

        return List.copyOf(candidates);
    }
}
~~~

Ví dụ trên không xóa hoặc di chuyển file. Mọi file thường vẫn ở trạng thái BLOCKED cho đến khi bước plan tra manifest, retention, lease và backup rồi mới phân loại. Điều này giúp scanner không vô tình biến "đã nhìn thấy file" thành "được phép xóa".

Với kho lớn, không giữ toàn bộ candidates trong heap. Ghi plan theo batch vào report staging hoặc dùng database/index chuyên dụng, nhưng report phải có commit marker để phân biệt plan hoàn chỉnh với plan bị dừng giữa chừng.

## 19. Revalidate khi apply, không tin plan cũ tuyệt đối

Giữa dry-run và apply có thể xảy ra:

- File bị thay thế bằng file khác cùng tên.
- Segment được manifest mới tham chiếu.
- Reader bắt đầu pin snapshot.
- Backup job chưa hoàn tất hoặc bị đánh dấu lỗi.
- Retention policy được cập nhật.
- Root được mount lại hoặc trỏ tới volume khác.

Vì vậy apply phải kiểm tra lại:

1. Plan ID và integrity.
2. Root ID/real path và filesystem identity.
3. Policy version còn được phép áp dụng.
4. Manifest generation và commit sequence.
5. File vẫn tồn tại, là regular file và nằm trong root.
6. Fingerprint còn khớp.
7. Không có reference, lease, pin hoặc legal hold mới.
8. Backup requirement vẫn đạt.
9. Approval còn hiệu lực và đúng scope.

Nếu bất kỳ điều kiện nào thay đổi, chuyển mục đó thành STALE/BLOCKED và không xóa. Không cố "best effort" xóa phần còn lại mà không báo cáo rõ.

## 20. Tách phê duyệt khỏi quyền lập kế hoạch

Người hoặc process có quyền scan không nhất thiết có quyền xóa dữ liệu. Có thể tách vai trò:

| Vai trò | Quyền |
| --- | --- |
| Scanner | Đọc metadata và tạo plan |
| Reviewer | Xem candidate, reason, dung lượng và policy |
| Approver | Phê duyệt plan ID/scope |
| Executor | Quarantine hoặc delete plan đã được phê duyệt |
| Auditor | Đọc report và sự kiện, không sửa dữ liệu |

Approval nên gắn với plan hash, root ID, policy version và expiry time. Nếu plan thay đổi dù chỉ một candidate, hash phải thay đổi và approval cũ không còn hiệu lực.

Với cleanup tự động, approval có thể là policy approval được cấu hình trước. Tuy nhiên executor vẫn phải revalidate từng file ngay trước khi thay đổi.

## 21. Quarantine trước khi xóa vĩnh viễn

Đối với dữ liệu có giá trị, không nên xóa ngay sau apply. Có thể chuyển file đủ điều kiện vào vùng quarantine riêng:

~~~text
data-root/
  segments/
  manifests/

/var/lib/acme-quarantine/
  cleanup-plan-001/
    segment-000011.dat
    quarantine-manifest.json
~~~

Quarantine cần:

- Root riêng, không được public.
- Quyền ghi/đọc hạn chế.
- Cùng filesystem nếu cần atomic move.
- Manifest ghi nguồn, đích, plan ID, fingerprint và thời điểm.
- Grace period rõ ràng.
- Quy trình restore có kiểm tra collision và integrity.
- Backup/retention policy phù hợp.

Nếu Files.move(..., ATOMIC_MOVE) không được provider hỗ trợ hoặc source/target khác filesystem, không âm thầm fallback sang copy-delete nếu policy yêu cầu atomicity. Hãy báo lỗi và giữ file nguồn.

## 22. Xóa vĩnh viễn sau grace period

Permanent delete là bước riêng, có mức phê duyệt cao hơn quarantine. Trước khi xóa cần xác minh:

- Grace period đã hết.
- Không có restore request hoặc legal hold.
- Quarantine manifest hợp lệ.
- Fingerprint của file quarantine khớp.
- Backup hoặc yêu cầu retention đã được đáp ứng.
- Plan delete hiện tại vẫn được phê duyệt.
- Audit log có thể ghi nhận kết quả.

Không tuyên bố secure erase chỉ vì gọi Files.delete(). Filesystem, SSD wear leveling, snapshot, journal và backup có thể vẫn giữ bản sao vật lý. Nếu cần crypto-shredding hoặc media sanitization, đó là quy trình riêng theo nền tảng và chính sách bảo mật.

## 23. Xử lý race condition và nhiều process

Một dry-run có thể hoàn toàn đúng ở thời điểm scan nhưng không còn đúng lúc apply. Để hạn chế race:

- Dùng immutable generation và manifest pointer nếu kiến trúc hỗ trợ.
- Dùng lock protocol giữa writer, reader và cleanup executor.
- Pin generation trong lúc plan và giữ retention đến khi plan hết hiệu lực.
- Revalidate ngay trước move/delete.
- Dùng thư mục cha có quyền ghi hạn chế để ngăn thay thế path.
- Không theo symlink.
- Dùng SecureDirectoryStream nếu provider hỗ trợ thao tác tương đối an toàn với directory handle.
- Với nhiều process, dùng lock file ổn định và FileLock; mọi process phải tuân thủ.

Không giữ một lock độc quyền toàn kho trong nhiều giờ chỉ để scan. Ưu tiên snapshot/pin, sau đó lấy lock ngắn ở thời điểm apply. Nếu không thể chứng minh an toàn, đánh dấu candidate BLOCKED.

## 24. Idempotence và phục hồi khi executor bị dừng

Executor có thể crash sau khi chuyển một số file vào quarantine. Apply cần có thể chạy lại mà không xóa nhầm hoặc xử lý hai lần.

Mỗi candidate nên có state:

~~~text
PLANNED
  |
  v
REVALIDATED
  |
  v
QUARANTINED
  |
  v
VERIFIED
  |
  v
DELETED
~~~

Các trạng thái lỗi như STALE, BLOCKED hoặc FAILED phải được ghi riêng. Khi retry:

- Nếu file nguồn còn và đích chưa có, thực hiện bước move sau revalidate.
- Nếu nguồn mất nhưng quarantine target tồn tại và fingerprint khớp, xác minh trạng thái thay vì move lần nữa.
- Nếu cả hai tồn tại hoặc cả hai mất, dừng để reconcile.
- Không dùng tên đích có thể ghi đè file quarantine trước đó.
- Mỗi transition phải có audit event và plan/candidate ID.

Một operation ID ổn định giúp phát hiện retry của cùng một hành động.

## 25. Giới hạn tốc độ và tác động vận hành

Cleanup có thể tạo tải I/O lớn, tranh chấp lock hoặc làm đầy quarantine. Nên giới hạn:

- Số file scan mỗi batch.
- Số byte hash trong một khoảng thời gian.
- Số move/delete đồng thời.
- Tổng byte quarantine.
- Thời gian giữ lock.
- Số KMS/backup/reference lookups nếu policy phụ thuộc dịch vụ ngoài.
- Thời gian chạy và số lần retry.

Có thể ưu tiên file nhỏ, file đã hết hạn lâu hoặc vùng ít tải, nhưng thứ tự phải được ghi vào plan. Không để cleanup cạnh tranh với workload ghi dữ liệu quan trọng trong giờ cao điểm mà không có giới hạn.

## 26. Báo cáo, audit và metrics

Một báo cáo dry-run tối thiểu nên có:

~~~text
Plan: cleanup-2026-12-09-001
Mode: DRY_RUN
Root: file-store-prod
Generation: gen-000042
Policy: orphan-segment-retention v3

Scanned: 1,284
Eligible: 12 files / 70 MiB
Keep: 1,250 files
Blocked: 22 files
Estimated reclaimable bytes: 73,400,320
Mutations to data root: 0
~~~

Metrics hữu ích:

| Metric | Ý nghĩa |
| --- | --- |
| cleanup_scan_files_total | Số file đã scan |
| cleanup_eligible_files | Số ứng viên đủ điều kiện |
| cleanup_blocked_files | Số file bị chặn |
| cleanup_estimated_bytes | Dung lượng dự kiến giải phóng |
| cleanup_scan_duration | Thời gian scan |
| cleanup_plan_age | Tuổi của plan |
| cleanup_stale_candidates_total | Candidate không còn khớp lúc apply |
| cleanup_quarantined_files_total | Số file đã cách ly |
| cleanup_deleted_files_total | Số file đã xóa |
| cleanup_failures_total | Số lỗi theo giai đoạn |

Audit event nên có actor, plan ID, policy version, candidate ID, reason, fingerprint, operation, kết quả và timestamp. Không ghi nội dung file hoặc secret vào report.

## 27. Kiểm thử dry-run và cleanup executor

| Tình huống | Điều cần xác minh |
| --- | --- |
| Chạy dry-run trên thư mục mẫu | Không có file mục tiêu bị thay đổi nội dung hoặc xóa |
| File chưa hết retention | KEEP với reason đúng |
| File được manifest tham chiếu | KEEP |
| File đang có reader pin | KEEP hoặc BLOCKED |
| File có legal hold | KEEP |
| Không đọc được attributes | BLOCKED |
| Root không hợp lệ | Dừng trước khi scan |
| Symlink trỏ ra ngoài | Không follow và không xóa target |
| File thay đổi sau plan | Apply đánh dấu STALE |
| Manifest đổi generation | Apply revalidate và chặn mục còn được tham chiếu |
| Plan bị sửa | Integrity/approval check thất bại |
| Policy version thay đổi | Yêu cầu plan mới hoặc approval mới |
| Crash giữa quarantine | Retry không ghi đè và không mất file |
| Quarantine target đã tồn tại | Không ghi đè; reconcile |
| Atomic move không hỗ trợ | Báo lỗi theo policy, không fallback âm thầm |
| Grace period chưa hết | Không permanent delete |
| Backup chưa xác minh | BLOCKED |
| Nhiều process cleanup | Lock protocol ngăn xử lý trùng |
| Report root đầy | Không làm thay đổi data root |

Để kiểm chứng "dry-run không ghi dữ liệu", so sánh inventory, file size, digest, manifest generation và các metadata liên quan trước/sau. Kiểm thử trên đúng filesystem/provider; unit test trên temporary directory không thay thế được test tích hợp với volume production-like.

## 28. Các lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
| --- | --- | --- |
| Dry-run thực hiện delete rồi báo cáo | Không còn cơ hội review | Scan/plan phải tách khỏi executor |
| Dùng tuổi file làm điều kiện duy nhất | Xóa file vẫn được tham chiếu | Kiểm tra manifest, pin và lifecycle metadata |
| Lỗi đọc metadata bị bỏ qua | Ứng viên không rõ trạng thái bị xóa | Fail closed, đánh dấu BLOCKED |
| Không ghi policy version | Không giải thích được quyết định cũ | Version hóa policy và plan |
| Apply plan quá cũ | Xóa file đã thay đổi trạng thái | Revalidate fingerprint và references |
| Tin size/mtime là identity | File thay nội dung có thể bị nhầm | Dùng generation/file identity/digest phù hợp |
| Follow symlink | Xóa ngoài root | Không follow link và bảo vệ parent |
| Không có quarantine | Khó phục hồi xóa nhầm | Quarantine và grace period |
| Dùng fallback copy-delete | Có thể để lại trạng thái dở | Fail nếu atomicity là yêu cầu |
| Một lock cho toàn bộ thời gian scan | Chặn writer lâu | Snapshot/pin và lock ngắn khi apply |
| Xóa key/backup trước retention | Không thể phục hồi | Phối hợp cleanup với backup/key lifecycle |
| Báo cáo chỉ có tổng số | Không audit được từng quyết định | Reason code và candidate fingerprint |

## 29. Quy trình vận hành đề xuất

Một quy trình có thể đưa vào lịch vận hành:

1. Chọn root ID và policy version.
2. Pin snapshot hoặc lấy metadata view nhất quán.
3. Scan theo allowlist, không follow symlink.
4. Đọc manifest, lease, backup và retention metadata.
5. Phân loại từng candidate thành ELIGIBLE, KEEP hoặc BLOCKED.
6. Tạo plan bất biến với root generation, policy version và fingerprint.
7. Xuất báo cáo cho reviewer.
8. Phê duyệt plan ID/hash và thời hạn.
9. Khi apply, xác minh approval, root và policy.
10. Revalidate từng candidate ngay trước thao tác.
11. Move candidate vào quarantine bằng giao thức an toàn.
12. Xác minh quarantine và ghi audit.
13. Chờ grace period.
14. Chạy plan delete riêng và revalidate lần cuối.
15. Xóa, ghi kết quả và giữ report theo audit retention.

Nếu bất kỳ bước nào không thể chứng minh điều kiện an toàn, dừng candidate đó và báo rõ lý do. Không tự mở rộng scope để cố đạt một con số dung lượng giải phóng.

## 30. Checklist trước khi bật cleanup tự động

| Câu hỏi | Kết quả cần có |
| --- | --- |
| Dry-run có mặc định không? | Không có mode thì không xóa |
| Scan và apply có tách biệt không? | Plan là artifact độc lập |
| Root có allowlist không? | Không nhận path tùy ý |
| Policy có version không? | Quyết định tái lập được |
| Có phân loại KEEP/BLOCKED không? | Unknown không trở thành eligible |
| Có kiểm tra manifest và pin không? | Không xóa dữ liệu còn tham chiếu |
| Có fingerprint không? | Apply nhận biết file đã thay đổi |
| Có revalidate lúc apply không? | Plan cũ không được tin tuyệt đối |
| Có phê duyệt theo plan hash không? | Approval gắn với đúng phạm vi |
| Có quarantine và grace period không? | Có đường phục hồi |
| Có xử lý symlink/TOCTOU không? | Không thoát khỏi root |
| Có lock và idempotence không? | Nhiều process/retry an toàn |
| Có giới hạn I/O và dung lượng không? | Cleanup không làm nghẽn storage |
| Report/audit có đủ lý do không? | Từng candidate giải thích được |
| Đã test crash và filesystem thực tế chưa? | Có bằng chứng trước production |

Chế độ kiểm tra trước dọn dẹp biến thao tác xóa thành một quyết định có thể xem xét và kiểm chứng. Scan thu thập trạng thái, policy phân loại, plan ghi lại bằng chứng, reviewer phê duyệt và executor revalidate trước khi thay đổi. Khi mặc định fail closed, không đi theo symlink, tôn trọng manifest/lease/backup, dùng quarantine và ghi audit, hệ thống có thể dọn dữ liệu hết vòng đời mà vẫn bảo vệ khả năng phục hồi khi trạng thái thay đổi hoặc tiến trình gặp sự cố.
