# Lập hướng dẫn điều tra và xác minh trước khi cho phép ghi lại

Khi file store gặp lỗi, việc bật ghi trở lại quá sớm có thể biến một sự cố có thể phục hồi thành mất dữ liệu không thể đảo ngược. Một writer cũ vẫn chạy, một manifest chưa nhất quán, WAL bị thiếu đoạn, volume đang read-only hoặc dung lượng vẫn cạn đều có thể khiến lần ghi tiếp theo làm hỏng thêm trạng thái. Vì vậy, quyết định cho phép ghi lại phải dựa trên bằng chứng kỹ thuật và một quy trình có người chịu trách nhiệm, không dựa riêng vào việc process đã khởi động hoặc health check trả màu xanh.

Hướng dẫn điều tra cần trả lời được: điều gì đã xảy ra, writer nào còn quyền ghi, dữ liệu nào đã commit, recovery point nào hợp lệ, integrity đã được xác minh đến đâu, dependency nào còn thiếu và điều kiện nào phải đạt trước khi mở writer. Trong thời gian chưa đủ bằng chứng, giữ hệ thống ở read-only hoặc fenced state, bảo toàn log và file liên quan, thực hiện kiểm tra không phá hủy, rồi phục hồi trên staging/clone trước khi cutover.

Bài học thuộc module DATA_PERSISTENCE_FILE_PERSISTENCE: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Điều tra vận hành phải liên kết ghi nguyên tử, fsync/force, khóa liên tiến trình, kiểm soát toàn vẹn, crash recovery, backup và kiểm thử để tránh mở ghi khi store chưa an toàn.

Sau bài học, người học có thể:

- Thiết lập incident timeline và bảo toàn evidence trước khi sửa dữ liệu.
- Fence writer cũ và ngăn split-brain trước khi phục hồi.
- Phân loại lỗi filesystem, capacity, permission, lock, corruption và format.
- Kiểm tra store ở chế độ read-only mà không vô tình thay đổi dữ liệu.
- Xác minh CURRENT, manifest, generation, checksum, checkpoint và WAL.
- Phân biệt dữ liệu đã commit với file tạm hoặc trạng thái chưa rõ.
- Phục hồi trên staging/clone và kiểm tra invariant trước cutover.
- Đặt readiness gate, canary và điều kiện rollback trước khi mở ghi.
- Ghi audit trail cho quyết định mở lại writer.
- Dùng Java instrumentation và runbook để điều tra có thể lặp lại.

## 1. Nguyên tắc đầu tiên: giữ nguyên hiện trạng và chặn ghi

Khi phát hiện lỗi storage, ưu tiên đầu tiên là ngăn các thao tác có thể làm thay đổi hoặc ghi đè evidence:

- Chuyển service sang read-only/degraded mode nếu thao tác đó đã được thiết kế.
- Dừng hoặc fence writer theo quy trình vận hành.
- Chặn scheduler, compactor, cleanup và job migration có thể sửa file.
- Không xóa file .tmp, WAL, snapshot hoặc manifest chỉ vì chúng có vẻ cũ.
- Không chạy repair tool trên bản dữ liệu gốc trước khi có bản sao an toàn.
- Ghi lại thời điểm, người thao tác, lệnh và kết quả.

Read-only ở tầng API không đủ nếu process khác vẫn có thể mở file bằng quyền ghi. Cần xác định tất cả writer: JVM, worker nền, cron/job, process quản trị, replica promotion và công cụ ngoài ứng dụng.

Nếu không thể chứng minh mọi writer cũ đã dừng hoặc bị fence, chưa được phép mở writer mới.

## 2. Phân biệt containment, investigation, recovery và reopen

Một quy trình incident có bốn giai đoạn:

| Giai đoạn | Mục tiêu | Thao tác chính |
| --- | --- | --- |
| Containment | Ngăn hư hại tiếp diễn | Fence writer, giữ read-only, ngăn cleanup |
| Investigation | Thu thập bằng chứng và xác định trạng thái | Kiểm tra log, filesystem, manifest, WAL, checksum |
| Recovery | Tạo trạng thái hợp lệ có thể kiểm chứng | Restore/replay trên staging, validate, chuẩn bị cutover |
| Reopen | Cho phép ghi có kiểm soát | Fencing token mới, canary, mở dần traffic, giám sát |

Không gộp “process chạy lại” với “store đã phục hồi”. Một process có thể khởi động nhưng dữ liệu vẫn chưa nhất quán hoặc writer cũ vẫn còn hoạt động.

## 3. Xác định phạm vi và mức độ sự cố

Thu thập thông tin ban đầu:

- Store ID, volume/mount và thư mục gốc.
- Host, container/pod, JVM và phiên bản ứng dụng.
- Thời điểm lỗi đầu tiên, thời điểm phát hiện và thời điểm containment.
- API hoặc job bị ảnh hưởng.
- Lỗi đọc, ghi, force, close, rename, lock hay delete.
- Số tenant, record hoặc generation bị ảnh hưởng nếu xác định được.
- Có mất điện, restart, deploy, thay ACL, resize volume hoặc failover gần thời điểm đó không.

Phân loại mức độ theo tác động: chỉ mất khả năng ghi, không đọc được, corruption đã xác nhận, recovery point bị thiếu, hay nghi ngờ split-brain. Phân loại có thể thay đổi khi có evidence mới; không khẳng định nguyên nhân gốc quá sớm.

## 4. Lập incident timeline

Ghi timeline theo UTC hoặc một nguồn thời gian thống nhất:

| Mốc | Sự kiện cần ghi |
| --- | --- |
| T0 | Giao dịch/ghi cuối cùng được xác nhận commit |
| T1 | Lỗi I/O đầu tiên hoặc metric bất thường đầu tiên |
| T2 | Alert được phát hiện |
| T3 | Writer được chuyển read-only/fenced |
| T4 | Snapshot/evidence được bảo toàn |
| T5 | Recovery point được xác định |
| T6 | Restore/replay trên staging hoàn tất |
| T7 | Integrity và business invariant được xác minh |
| T8 | Canary và quyết định reopen |

Phân biệt timestamp từ log ứng dụng, OS và storage; đồng hồ giữa host có thể lệch. Dùng sequence/LSN/generation để xác định thứ tự dữ liệu, còn timestamp dùng để tương quan sự kiện.

## 5. Bảo toàn evidence trước khi điều tra sâu

Evidence có thể gồm:

- Application log và audit log.
- OS/system event log.
- Exception chain, stack trace và operation ID.
- File listing, size, timestamps và file attributes.
- CURRENT, manifest, checkpoint và WAL metadata.
- Backup catalog và checksum.
- Lock/lease metadata và writer identity.
- Cấu hình mount, quota, ACL và volume.

Lưu bản sao evidence ở vị trí độc lập với volume gặp lỗi. Ghi checksum cho bản sao và kiểm soát quyền truy cập. Không chỉnh sửa log gốc hoặc đổi tên file trên volume đang điều tra nếu chưa hiểu ảnh hưởng của thao tác đó.

Nếu có thể, tạo snapshot/storage-level copy theo quy trình đã được kiểm chứng. Snapshot không nhất quán hoặc copy trong khi writer còn hoạt động có thể chỉ ghi lại một trạng thái pha trộn; vì vậy phải ghi rõ cách tạo và giới hạn của evidence.

## 6. Fence writer cũ và ngăn split-brain

Trước khi cho writer mới hoạt động, cần chứng minh writer cũ không còn khả năng commit:

- Dừng process cũ hoặc thu hồi quyền truy cập ghi.
- Xác minh scheduler/worker nền đã dừng.
- Kiểm tra replica promotion và leader election.
- Thu hồi lease hoặc đánh dấu epoch cũ hết hiệu lực.
- Dùng fencing token/epoch tăng đơn điệu nếu store hỗ trợ.
- Chặn công cụ quản trị hoặc batch job có quyền ghi trực tiếp.

Một process cũ có thể bị pause do network/GC rồi tiếp tục chạy sau khi operator đã khởi động writer mới. Chỉ kiểm tra process list tại một host không đủ để loại trừ writer ở host khác.

Fencing token cần được kiểm tra tại commit boundary. Writer mang epoch cũ phải bị từ chối khi publish record/manifest, kể cả khi nó vẫn còn chạy và giữ file handle.

## 7. Không xóa lock file để xử lý lock bị kẹt

Khi thấy lock file cũ, không xóa ngay. Lock file có thể là đối tượng mà process khác đang giữ handle; xóa rồi tạo file mới cùng tên có thể khiến hai process khóa hai đối tượng khác nhau.

Điều tra:

- Process/host nào giữ lock.
- Lock là OS-level FileLock hay lease trong metadata.
- Lock có owner ID, heartbeat và expiry không.
- Process có còn sống hoặc đang bị pause không.
- Filesystem có hỗ trợ lock semantics đã giả định không.
- Có stale lease do crash hay network partition không.

Chỉ thu hồi lease theo protocol có fencing và bằng chứng owner cũ không còn quyền commit. Không suy luận “file lock tồn tại nên process còn sống” hoặc “timestamp cũ nên lock chắc chắn stale”.

## 8. Kiểm tra filesystem và volume ở chế độ không phá hủy

Trước khi đọc sâu dữ liệu, xác minh môi trường:

- Path root có trỏ đúng volume/store dự kiến không.
- Volume có đang mounted và đúng filesystem type không.
- Mount có bị chuyển read-only không.
- Free bytes, usable space, inode/metadata capacity và quota còn đủ không.
- ACL/owner/mode có thay đổi không.
- Có lỗi I/O, reset thiết bị, disconnect hoặc network timeout không.
- FileStore/provider và mount options có khác lần triển khai trước không.

Ưu tiên API đọc metadata và công cụ giám sát đã được phê duyệt. Không chạy lệnh sửa filesystem, remount read-write, format, fsck repair hoặc xóa file để “thử xem đã hoạt động chưa” trên volume gốc trong giai đoạn investigation.

## 9. Phân loại lỗi filesystem

| Nhóm | Dấu hiệu | Hướng điều tra |
| --- | --- | --- |
| Missing path | NoSuchFileException | Xác minh parent, mount, rename và cleanup |
| Permission | AccessDeniedException | Owner, ACL, service account, mount policy |
| Capacity | ENOSPC/EDQUOT hoặc IOException tương ứng | Blocks, inode, quota, temp volume |
| I/O failure | IOException, device/network errors | OS log, device, remote server |
| Lock conflict | OverlappingFileLockException hoặc timeout | Owner, protocol, process/host |
| Atomic move unsupported | AtomicMoveNotSupportedException | Source/target FileStore, provider |
| Corruption | Checksum/framing mismatch | Bảo toàn file, xác định generation và backup |
| Format mismatch | Version/class/codec không hỗ trợ | Runtime/schema compatibility |

Không dựa duy nhất vào message string để phân loại. Ghi exception type, cause chain, operation, path đã làm sạch thông tin nhạy cảm và môi trường.

## 10. Kiểm tra capacity và quyền trước khi cân nhắc phục hồi

Một store có thể đọc được nhưng không còn khả năng ghi vì volume đầy hoặc mount read-only. Đừng bật ghi rồi mới phát hiện:

- Temp file không thể tạo.
- WAL không thể append hoặc force.
- Manifest mới không thể publish.
- Directory metadata không thể cập nhật.
- Quota riêng của service account đã hết.

Kiểm tra dung lượng ở tất cả FileStore mà staging, active data, WAL, backup và temp sử dụng. FileStore.getUsableSpace() chỉ là quan sát tại thời điểm kiểm tra, không phải reservation.

Nếu lỗi capacity chưa được xử lý, tiếp tục read-only. Không xóa WAL hoặc snapshot cũ để lấy chỗ trước khi xác minh dependency và retention.

## 11. Đọc metadata theo thứ tự an toàn

Đối với file store có manifest/generation, thứ tự kiểm tra nên là:

1. Xác minh store ID và format header.
2. Đọc CURRENT/pointer ở chế độ read-only.
3. Xác minh manifest được CURRENT tham chiếu.
4. Xác minh generation và file path nằm trong store root.
5. Kiểm tra kích thước, checksum và format version.
6. Xác định checkpoint/applied sequence.
7. Xác định WAL range cần thiết và tính liên tục.
8. Kiểm tra dependency như index, schema và encryption key.

Không tự tạo CURRENT hoặc manifest mặc định nếu thiếu. Thiếu metadata có thể là bằng chứng publish bị ngắt giữa chừng; cần recovery protocol để xác định generation hợp lệ.

## 12. Phân biệt file committed, prepared và orphan

Một thư mục có thể chứa:

- File generation đang được manifest hiện hành tham chiếu.
- File staging đang được writer chuẩn bị.
- File đã force nhưng chưa publish.
- File orphan sau crash.
- File retired nhưng còn reader/backup dependency.
- File quarantine đang chờ cleanup.

Không xóa file chỉ vì không thấy trong CURRENT. Manifest cũ, backup catalog, WAL hoặc reader lease có thể còn phụ thuộc file đó.

Ghi inventory gồm file ID, generation, size, checksum, trạng thái tham chiếu và nguồn metadata. Nếu không thể xác định trạng thái, đánh dấu UNKNOWN và giữ nguyên file.

## 13. Xác minh manifest và CURRENT

Kiểm tra:

- CURRENT có đúng định dạng, sequence và checksum.
- Manifest có cùng store ID và version tương ứng.
- Mọi file được manifest tham chiếu đều tồn tại.
- Kích thước và checksum khớp metadata.
- Không có path traversal hoặc symlink ngoài policy.
- Generation được publish theo commit protocol.
- Manifest không trỏ đến file staging chưa hoàn chỉnh.

Nếu CURRENT bị hỏng, không tự chọn manifest có timestamp mới nhất. Dùng journal/commit record và recovery rules để tìm commit point hợp lệ. Timestamp có thể sai do clock skew hoặc file copy.

## 14. Xác minh WAL và recovery point

Để xác định recovery point:

- Tìm checkpoint/snapshot hợp lệ gần nhất.
- Xác minh sequence/LSN của checkpoint.
- Kiểm tra WAL bắt đầu đúng sequence kế tiếp.
- Kiểm tra segment ID và thứ tự liên tục.
- Xác minh checksum từng segment hoặc block.
- Tìm commit record cuối cùng có thể replay.
- Xác định archive/replication lag và gap.

Một WAL file tồn tại không có nghĩa toàn bộ segment hợp lệ. Segment bị truncate hoặc checksum sai có thể buộc recovery lùi về checkpoint trước đó.

Ghi lại recovery point được chọn và actual RPO ước tính. Không tuyên bố RPO đạt nếu chưa kiểm tra tính liên tục và khả năng replay.

## 15. Kiểm tra checksum và framing

Checksum giúp phát hiện thay đổi byte, còn framing giúp xác định record boundary. Khi điều tra:

- Xác minh header/magic và format version.
- Kiểm tra length không âm và nằm trong giới hạn.
- Kiểm tra checksum theo block/record/file.
- Phát hiện record bị cắt giữa chừng.
- Kiểm tra sequence tăng đúng theo protocol.
- Phân biệt corruption với schema version chưa hỗ trợ.

Checksum không chứng minh nguồn gốc file nếu checksum lưu cạnh file cũng có thể bị sửa. Với backup từ nguồn ngoài, cần manifest hoặc chữ ký được xác minh bằng trust root độc lập.

## 16. Xác minh invariant ở mức logic nghiệp vụ

File có checksum đúng vẫn có thể chứa dữ liệu logic không hợp lệ. Cần kiểm tra invariant phù hợp:

- Record ID duy nhất trong phạm vi cần thiết.
- Sequence/transaction ID không bị lặp hoặc nhảy sai.
- Quan hệ tham chiếu giữa record hợp lệ.
- Tổng/đếm đối soát khớp.
- Trạng thái giao dịch không ở trạng thái trung gian ngoài dự kiến.
- Index trỏ đến record tồn tại.
- Checkpoint không vượt log đã xác minh.

Nếu không có định nghĩa invariant, không thể kết luận store sẵn sàng ghi chỉ từ việc parser đọc hết file.

## 17. Không sửa dữ liệu gốc trong giai đoạn investigation

Các thao tác sau có thể phá evidence:

- Xóa file tạm hoặc WAL.
- Chạy compaction/merge.
- Ghi lại manifest.
- Tạo file rỗng để thay file thiếu.
- Chạy migration tại chỗ.
- Rebuild index đè lên index cũ.
- Chạy repair tool không có bản sao.

Ghi kết quả điều tra vào incident record hoặc evidence store độc lập. Nếu cần thử sửa, clone dữ liệu sang staging và ghi lại chính xác tool/version/parameters.

## 18. Phục hồi trên staging hoặc clone

Quy trình phục hồi an toàn:

1. Chọn backup/snapshot và WAL range dựa trên evidence.
2. Tạo staging volume độc lập.
3. Restore bản sao vào staging.
4. Replay WAL theo thứ tự và protocol.
5. Kiểm tra checksum, schema, manifest và invariant.
6. Chạy smoke test đọc.
7. Thử transaction kiểm soát trên staging.
8. Đo thời gian và ghi actual recovery point.
9. Chụp evidence của kết quả.

Không dùng bản staging làm active cho đến khi có quyết định cutover. Bản gốc cần được giữ lại theo retention/incident policy để đối chiếu hoặc thử recovery khác.

## 19. Kiểm tra dependency trước cutover

Store có thể phụ thuộc:

- JDK/runtime và phiên bản ứng dụng.
- Schema/codec/serializer.
- Encryption key và key-encryption key.
- Backup catalog và credential.
- Index hoặc dictionary.
- WAL archive và checkpoint metadata.
- Filesystem mount, quota và quyền service account.
- Network, DNS hoặc remote storage.

Nếu key không có, backup không giải mã được. Nếu runtime mới không đọc được format cũ, restore thành công về byte chưa đủ để mở service. Dependency phải được xác minh trong staging.

## 20. Phân biệt repair, restore và forward recovery

| Phương án | Khi dùng | Rủi ro cần đánh giá |
| --- | --- | --- |
| Repair tại chỗ | Có tool được hỗ trợ và bản sao bảo toàn | Có thể thay đổi evidence hoặc loại bỏ record |
| Restore backup | File nguồn bị mất/hỏng hoặc không thể tin cậy | Mất dữ liệu sau recovery point |
| Restore + WAL replay | Cần phục hồi đến điểm mới hơn snapshot | Log gap, sai thứ tự, replay không idempotent |
| Rebuild derived index | Record gốc còn hợp lệ | Index rebuild có thể thiếu invariant nếu source không đủ |
| Forward recovery | Có log/replica hợp lệ để tiến tới state mới | Có thể lặp side effect nếu protocol không idempotent |

Chọn phương án dựa trên evidence, RPO/RTO và business impact. Không chạy nhiều phương án sửa trên cùng một bản gốc rồi khó xác định kết quả nào là authoritative.

## 21. Quyết định recovery point và dữ liệu có thể mất

Ghi rõ:

- Incident time.
- Latest verified recovery point.
- Checkpoint sequence.
- WAL/archive range được replay.
- Segment bị thiếu hoặc không hợp lệ.
- Transaction cuối cùng chắc chắn đã commit.
- Transaction cần đối soát hoặc nhập lại.
- Actual RPO và mức độ tin cậy của phép tính.

Nếu có giao dịch acknowledged nằm sau recovery point, cần quy trình reconciliation nghiệp vụ. Không tự tạo lại giao dịch bằng cách suy đoán từ log ứng dụng nếu chưa có idempotency key và bằng chứng commit.

## 22. Kiểm tra writer gate trước khi mở

Writer gate nên có trạng thái tường minh:

    CLOSED / FENCED
       |
       v
    INVESTIGATION
       |
       v
    RECOVERY_VALIDATED
       |
       v
    CANARY
       |
       v
    OPEN

Mọi chuyển trạng thái cần actor, timestamp, incident ID và bằng chứng. OPEN không phải trạng thái mặc định sau khi process restart.

Gate phải được áp dụng ở mọi đường ghi: API, background worker, scheduler, batch import, admin tool và process khác. Một cờ boolean trong một JVM không ngăn process khác ghi trực tiếp vào cùng file store.

## 23. Fencing token và epoch mới

Sau failover hoặc recovery, cấp epoch/fencing token mới cao hơn token cũ. Mỗi commit cần xác minh token còn hiệu lực theo protocol của store.

Điều này ngăn writer cũ tiếp tục publish sau khi bị pause hoặc mất kết nối rồi hoạt động lại. Nếu storage layer không kiểm tra token, fencing chỉ ở tầng orchestration có thể chưa đủ để ngăn stale process ghi.

Không tái sử dụng epoch cũ sau restart. Ghi token trong metadata bền vững và kiểm tra nó tại commit boundary.

## 24. Readiness gate trước khi cho phép ghi

Tối thiểu cần xác minh:

- Không còn writer cũ có thể commit.
- Store ID và volume đúng môi trường.
- CURRENT/manifest/generation hợp lệ.
- Checksum và record framing đạt mức kiểm tra đã quy định.
- WAL/checkpoint liên tục đến recovery point được phê duyệt.
- Business invariant và reconciliation đạt.
- Dung lượng, inode/quota và permission đủ cho workload.
- Lock protocol hoạt động.
- Backup mới hoặc rollback point đã được tạo/đảm bảo theo policy.
- Alert, dashboard và on-call owner sẵn sàng.
- Fencing token mới đã được áp dụng.

Nếu một điều kiện bắt buộc chưa đạt hoặc chưa có bằng chứng, giữ gate đóng. Ghi rõ exception được ai phê duyệt nếu nghiệp vụ chấp nhận một degraded mode.

## 25. Canary write có kiểm soát

Sau khi readiness gate đạt, không nhất thiết mở toàn bộ traffic ngay. Có thể:

1. Mở một writer canary với quyền và phạm vi giới hạn.
2. Dùng record test hoặc transaction có idempotency key được kiểm soát.
3. Xác minh write, force, read-back và checksum.
4. Kiểm tra WAL/manifest/sequence sau commit.
5. Theo dõi latency, I/O error, force failure và lock wait.
6. Tăng dần tỷ lệ writer nếu tất cả metric ổn định.

Không ghi record giả vào dữ liệu nghiệp vụ production nếu chưa có cách cô lập và xóa/đối soát an toàn. Canary phải có kế hoạch cleanup và audit trail.

## 26. Tiêu chí dừng canary và rollback

Dừng canary và đóng writer gate nếu:

- Có checksum hoặc invariant failure.
- Commit trả thành công nhưng read-back không thấy record theo contract.
- Force/close/publish thất bại.
- Lock conflict hoặc stale writer xuất hiện.
- WAL gap hoặc sequence bất thường.
- Disk/quota gần ngưỡng không an toàn.
- Error rate hoặc latency vượt ngưỡng.
- Replica/backup lag vượt ngân sách.

Rollback không nhất thiết là trỏ về snapshot cũ rồi bỏ các commit mới. Phải xác định canary đã commit gì và có cần forward recovery/reconciliation không. Không xóa record canary hoặc WAL bằng tay để “quay lui”.

## 27. Java: kiểm tra store ở chế độ read-only

Ví dụ chẩn đoán metadata mà không mở channel ghi:

    static StoreInspection inspectReadOnly(Path root, Path manifest)
            throws IOException {

        Path normalizedRoot = root.toAbsolutePath().normalize();
        if (!Files.isDirectory(
                normalizedRoot, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Store root không phải directory hợp lệ");
        }

        FileStore fileStore = Files.getFileStore(normalizedRoot);
        BasicFileAttributes attrs = Files.readAttributes(
            manifest,
            BasicFileAttributes.class,
            LinkOption.NOFOLLOW_LINKS
        );

        if (!attrs.isRegularFile()) {
            throw new IOException("Manifest không phải regular file");
        }

        long size = attrs.size();
        if (size <= 0 || size > MAX_MANIFEST_BYTES) {
            throw new IOException("Manifest size ngoài giới hạn");
        }

        byte[] bytes = Files.readAllBytes(manifest);
        return parseAndInspect(fileStore, bytes);
    }

Đây là ví dụ rút gọn. Production code phải xác minh manifest nằm dưới root theo policy chống traversal/symlink, giới hạn kích thước trước khi cấp phát, xử lý race giữa attributes và open, và không giả định readAllBytes phù hợp với file lớn. Có thể dùng FileChannel READ và streaming parser.

## 28. Java: đo và ghi nhận từng bước điều tra

Duration nên đo bằng System.nanoTime(); timestamp sự kiện dùng Instant:

    static <T> T inspectStage(
            String stage,
            Callable<T> action) throws Exception {

        Instant startedAt = Instant.now();
        long start = System.nanoTime();
        try {
            T result = action.call();
            metrics.recordStage(
                stage,
                Duration.ofNanos(System.nanoTime() - start),
                "SUCCESS"
            );
            audit.record(stage, startedAt, Instant.now(), "SUCCESS");
            return result;
        } catch (Exception e) {
            metrics.recordStage(
                stage,
                Duration.ofNanos(System.nanoTime() - start),
                "FAILED"
            );
            audit.record(stage, startedAt, Instant.now(), "FAILED");
            throw e;
        }
    }

Không ghi payload nhạy cảm vào audit. Ghi operation ID, store/generation ID, outcome và checksum đã tính. Metrics implementation phải thread-safe và không làm chậm quá trình containment.

## 29. Các lệnh và thao tác phải có phê duyệt riêng

Những thao tác có thể thay đổi hoặc phá hủy dữ liệu cần được kiểm soát:

- Remount volume read-write.
- Filesystem repair hoặc journal replay ở tầng OS.
- Xóa/rename file gốc.
- Sửa CURRENT/manifest thủ công.
- Truncate hoặc bỏ qua WAL segment.
- Chạy compaction/migration.
- Thay ACL/owner trên cây dữ liệu.
- Promote replica hoặc đổi leader.
- Bật writer gate.

Runbook phải nêu người phê duyệt, precondition, backup/evidence trước thao tác, lệnh chính xác, expected result và rollback. Không chạy lệnh sửa chữa chỉ vì nó là bước thường thấy trong một hướng dẫn chung; phải phù hợp filesystem và failure mode cụ thể.

## 30. Theo dõi sau khi mở lại ghi

Trong giai đoạn sau reopen, theo dõi sát:

- Write success/error và commit latency.
- Force/close latency và failure.
- Lock wait, lease renewal và fencing rejection.
- WAL growth/archive lag.
- Manifest version và generation publish.
- Checksum/integrity alert.
- Free space, inode/quota và temp usage.
- Backup age và restore readiness.
- Replica lag và reader errors.
- Business reconciliation và duplicate transaction.

Đặt cửa sổ quan sát sau canary và sau khi mở toàn bộ traffic. Không kết thúc incident chỉ vì vài request đầu tiên thành công; cần xác minh hệ thống chịu được tải và background jobs mà không tái xuất hiện lỗi.

## 31. Runbook điều tra theo thứ tự

Một trình tự thao tác có thể dùng:

1. Ghi incident ID, thời điểm và phạm vi ảnh hưởng.
2. Đóng writer gate và fence mọi writer cũ.
3. Tạm dừng cleanup, compaction, migration và scheduler.
4. Bảo toàn application/OS/storage logs và metadata.
5. Xác minh host, mount, FileStore, permission, quota và capacity.
6. Đọc CURRENT/manifest/checkpoint ở chế độ read-only.
7. Xác minh file tồn tại, size, checksum, format và dependency.
8. Kiểm tra WAL continuity và recovery point.
9. Tạo staging/clone và restore/replay.
10. Kiểm tra business invariant, dependency và recovery target.
11. Phê duyệt readiness gate và cấp fencing token mới.
12. Chạy canary, quan sát, rồi mở dần writer.
13. Theo dõi hậu phục hồi và hoàn thiện incident report.

Nếu bất kỳ bước nào phát hiện evidence mâu thuẫn, quay lại investigation; không bỏ qua bước để giữ tiến độ.

## 32. Ma trận bằng chứng trước khi reopen

| Hạng mục | Evidence cần có | Điều kiện đạt |
| --- | --- | --- |
| Writer fencing | Process/lease/epoch inventory | Không có stale writer có thể commit |
| Filesystem | Mount/FileStore/permission/capacity | Đúng volume, đủ quyền và tài nguyên |
| Manifest | CURRENT, manifest, generation IDs | Metadata commit nhất quán |
| Integrity | Checksum, framing, record count | Đạt policy kiểm tra |
| WAL | Checkpoint, sequence, segment chain | Replay liên tục đến recovery point |
| Business state | Reconciliation/invariants | Không có sai lệch chưa giải thích |
| Dependencies | Keys, schema, runtime, backup catalog | Đủ để đọc/ghi và phục hồi |
| Concurrency | Lock protocol, fencing token | Writer mới được bảo vệ |
| Operations | Alert, owner, runbook, backup | Có thể phát hiện và xử lý lỗi tái diễn |
| Canary | Write/read-back/force evidence | Commit bền vững theo contract |

Mỗi hàng cần owner và link tới evidence trong incident record. “Đã kiểm tra” không đủ nếu không ghi kết quả, phạm vi và thời điểm.

## 33. Điều kiện không được mở ghi

Giữ writer gate đóng nếu có một trong các điều kiện:

- Chưa fence được writer cũ hoặc chưa loại trừ split-brain.
- Không xác định được store/volume authoritative.
- CURRENT/manifest không nhất quán và chưa có recovery decision.
- WAL có gap chưa giải thích hoặc recovery point chưa được phê duyệt.
- Checksum/invariant thất bại.
- Encryption key/schema/runtime cần thiết chưa sẵn sàng.
- Volume vẫn read-only, đầy, lỗi I/O hoặc quota chưa xử lý.
- Lock/fencing protocol chưa hoạt động.
- Restore chỉ mới chạy trên bản gốc hoặc chưa được xác minh.
- Canary thất bại hoặc chưa có người chịu trách nhiệm quyết định.

Nếu nghiệp vụ cần đọc, có thể duy trì read-only/degraded service theo policy. Không cho phép ghi chỉ để xóa alert hoặc làm dashboard xanh.

## 34. Ghi nhận quyết định và hậu kiểm

Incident record nên có:

- Timeline và phạm vi.
- Nguyên nhân đã xác minh và giả thuyết chưa xác minh.
- Writer/fencing inventory.
- Evidence và checksum.
- Recovery point, actual RPO và actual RTO.
- Restore/replay command và version tool.
- Kết quả integrity/business validation.
- Canary operation ID và kết quả read-back.
- Người phê duyệt reopen và thời điểm.
- Giám sát sau reopen.
- Follow-up để loại bỏ nguyên nhân gốc.

Không ghi secret, encryption key hoặc toàn bộ dữ liệu khách hàng vào incident report. Bảo vệ quyền đọc evidence theo chính sách bảo mật.

## 35. Checklist trước khi cho phép ghi lại

- [ ] Incident được ghi nhận và timeline có mốc rõ.
- [ ] Writer gate đã đóng trong thời gian điều tra.
- [ ] Writer cũ và job nền đã bị fence.
- [ ] Evidence/log/metadata đã được bảo toàn.
- [ ] Volume, mount, FileStore, permission, quota và capacity đã xác minh.
- [ ] CURRENT/manifest/generation được xác minh.
- [ ] Checksum, framing và format version đạt.
- [ ] Checkpoint/WAL chain và recovery point được xác minh.
- [ ] Business invariant và reconciliation đạt.
- [ ] Restore/replay đã thử trên staging/clone.
- [ ] Encryption key, runtime, schema và backup dependency sẵn sàng.
- [ ] Lock protocol và fencing token mới hoạt động.
- [ ] Readiness gate được owner phê duyệt.
- [ ] Canary write/read-back/force đạt và có audit.
- [ ] Rollback/stop criteria được xác định.
- [ ] Alert, dashboard và on-call owner sẵn sàng.

Chỉ cho phép ghi lại khi có bằng chứng rằng writer cũ đã bị fence, recovery point và metadata nhất quán, integrity cùng business invariant đạt, dependency và filesystem đã sẵn sàng, và canary chứng minh commit hoạt động theo durability contract. Nếu bằng chứng còn thiếu hoặc mâu thuẫn, tiếp tục read-only và điều tra trên bản sao. Quy trình này giúp tránh việc một lần khởi động lại tưởng như thành công lại ghi đè evidence, nhân đôi giao dịch hoặc làm hỏng dữ liệu đã có thể phục hồi.
