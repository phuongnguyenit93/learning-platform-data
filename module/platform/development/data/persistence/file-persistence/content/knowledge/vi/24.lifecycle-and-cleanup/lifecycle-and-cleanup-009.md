# Kiểm kê dung lượng và phát hiện tệp mồ côi

Một hệ thống lưu trữ bằng file cần biết dữ liệu đang chiếm bao nhiêu dung lượng, dung lượng còn lại có đáp ứng được tốc độ ghi hay không và những file nào không còn thuộc về một đối tượng hợp lệ. Nếu chỉ đếm file trong thư mục, ứng dụng dễ bỏ sót dữ liệu trong backup, temporary directory, quarantine, segment cũ hoặc file bị tham chiếu bởi metadata ở nơi khác. Nếu xóa ngay một file không thấy tham chiếu, cleanup có thể xóa nhầm dữ liệu đang ghi, đang được reader sử dụng hoặc chưa kịp commit metadata.

Kiểm kê dung lượng và phát hiện file mồ côi vì thế là hai công việc liên quan nhưng khác nhau. Kiểm kê đo trạng thái vật lý của filesystem và trạng thái logic của storage. Phát hiện orphan đối soát các file với nguồn dữ liệu chuẩn như manifest, index, catalog hoặc metadata store. Một file không được tham chiếu trong một lần quét chỉ là ứng viên; cần xác minh qua thời gian, bảo vệ các thao tác đồng thời và áp dụng quy trình quarantine trước khi xóa.

Bài học này trình bày cách dùng Java NIO để quét cây thư mục, đo dung lượng, phân loại file, đối soát metadata, quản lý orphan candidate, dọn dẹp an toàn, theo dõi tăng trưởng và kiểm thử crash/concurrency. Mục tiêu là giải phóng dung lượng có kiểm soát mà vẫn bảo vệ tính toàn vẹn và khả năng phục hồi của dữ liệu.

## 1. Kiểm kê dung lượng trả lời những câu hỏi nào?

Một inventory hữu ích cần trả lời:

- Có bao nhiêu file, directory, symbolic link và loại entry khác?
- Tổng logical size của file thường là bao nhiêu?
- File nào lớn nhất, thư mục nào tăng nhanh nhất?
- Filesystem còn tổng dung lượng, dung lượng khả dụng và dung lượng chưa cấp phát bao nhiêu?
- Dữ liệu nằm ở active store, temp, staging, quarantine, backup hay archive?
- Có bao nhiêu file không được metadata hiện hành tham chiếu?
- Có bao nhiêu orphan candidate đang chờ grace period, đang quarantine hoặc chờ xóa?
- Lần quét có bỏ qua file do permission, I/O error hoặc thay đổi đồng thời không?
- Tốc độ tăng trưởng dự kiến khi nào chạm ngưỡng cảnh báo hoặc hết dung lượng?

Không nên gộp tất cả thành một con số "disk used". Một số đo phục vụ capacity planning, một số đo phục vụ billing, một số đo phục vụ reconciliation và một số đo phục vụ cleanup. Mỗi metric cần có định nghĩa, phạm vi và thời điểm chụp rõ ràng.

## 2. Logical size, allocated size và dung lượng filesystem

Các khái niệm sau không tương đương:

| Số đo | Ý nghĩa | Nguồn thường dùng |
|---|---|---|
| Logical file size | Độ dài byte mà file biểu diễn | BasicFileAttributes.size() |
| Allocated size | Số block thực tế filesystem cấp cho file | Filesystem-specific attributes/tooling |
| Total space | Tổng dung lượng filesystem | FileStore.getTotalSpace() |
| Usable space | Dung lượng hiện có thể dùng cho process hiện tại | FileStore.getUsableSpace() |
| Unallocated space | Dung lượng chưa cấp phát theo provider | FileStore.getUnallocatedSpace() |
| Quota remaining | Dung lượng còn lại theo user/project quota | Hệ thống quota hoặc API nền tảng |

BasicFileAttributes.size() thường trả logical size. File sparse có thể có logical size rất lớn nhưng chỉ chiếm một phần block vật lý. File nén, deduplicated, reflink hoặc snapshot cũng khiến allocated size không thể suy ra bằng cách cộng logical size.

Hard link có thể khiến một inode được nhìn thấy qua nhiều path. Nếu cộng size theo từng path, inventory logical bytes có thể đếm cùng nội dung nhiều lần. Ngược lại, nếu chỉ đếm unique file object, cần identity đáng tin cậy; BasicFileAttributes.fileKey() có thể null, không ổn định giữa lần chạy hoặc chỉ có ý nghĩa trong provider hiện tại.

Không dùng logical size để khẳng định dung lượng vật lý đã sử dụng. Hãy đặt tên metric chính xác như logical_bytes, allocated_bytes hoặc filesystem_usable_bytes.

## 3. FileStore và giới hạn của phép đo dung lượng

Java NIO cung cấp FileStore:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void reportFileStore(Path storageRoot) throws IOException {
    Path root = storageRoot.toRealPath();
    FileStore store = Files.getFileStore(root);

    long total = store.getTotalSpace();
    long usable = store.getUsableSpace();
    long unallocated = store.getUnallocatedSpace();

    System.out.println("store=" + store);
    System.out.println("total_bytes=" + total);
    System.out.println("usable_bytes=" + usable);
    System.out.println("unallocated_bytes=" + unallocated);
}
~~~

getUsableSpace() gần với câu hỏi "process này có thể ghi thêm bao nhiêu?" hơn getUnallocatedSpace(), nhưng kết quả vẫn có thể thay đổi ngay sau khi đọc. Filesystem quota, reserved blocks, container volume, network filesystem và provider có thể làm semantics khác nhau. Không dùng giá trị này như một reservation hay guarantee rằng lần ghi kế tiếp chắc chắn thành công.

Nếu storage root có mount point hoặc volume riêng bên dưới, một lần gọi getFileStore(root) không mô tả tất cả filesystem con. Khi quét cây, cần xác định có đi qua FileStore khác hay không và thống kê riêng theo store nếu đó là ranh giới capacity.

## 4. Định nghĩa phạm vi inventory

Trước khi quét, xác định root và phạm vi:

- Active data: file đang được ứng dụng sử dụng.
- Staging: file đang upload/import hoặc chờ validate.
- Temporary: file trung gian, temp write, spill file.
- Quarantine: file đã bị cách ly, chờ hết retention.
- Backup: bản sao phục hồi, snapshot export và archive.
- Metadata: manifest, index, catalog, journal, deletion ledger.
- Runtime: lock file, pid file, cache hoặc file telemetry.

Không cộng tất cả vào một tổng mà không phân loại. Ví dụ backup có thể nằm trên volume khác, temp file có thể được tính vào active volume nhưng không phải dữ liệu user, còn quarantine vẫn tiêu thụ dung lượng dù đã biến mất khỏi catalog.

Một inventory record nên có:

- Root ID và FileStore ID.
- Thời điểm bắt đầu/kết thúc scan.
- Scan epoch hoặc snapshot generation.
- Số entry theo loại.
- Logical bytes theo loại.
- Số lỗi và số entry chưa quan sát được.
- Trạng thái hoàn tất hay partial.
- Phiên bản chương trình/format tạo inventory.

Inventory partial không được trình bày như một phép đo đầy đủ. Nếu một thư mục không đọc được, tổng logical bytes là lower bound, không phải tổng thực tế.

## 5. Quét cây thư mục bằng walkFileTree

Files.walkFileTree() phù hợp để duyệt cây theo visitor. Mặc định nó không theo symbolic link; chỉ khi truyền FOLLOW_LINKS thì visitor mới đi theo link directory. Với inventory và orphan scan, thường nên giữ mặc định để tránh vòng lặp và thoát khỏi root qua symlink.

Ví dụ sau đếm directory, file thường, symbolic link, entry khác và logical bytes. Nó không cố tính allocated bytes:

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;

final class InventoryStats {
    long directories;
    long regularFiles;
    long symbolicLinks;
    long otherEntries;
    long logicalBytes;
    long errors;
    boolean overflow;
    boolean partial;

    void addLogicalBytes(long size) {
        try {
            logicalBytes = Math.addExact(logicalBytes, size);
        } catch (ArithmeticException ex) {
            logicalBytes = Long.MAX_VALUE;
            overflow = true;
        }
    }
}

static InventoryStats scanTree(Path configuredRoot) throws IOException {
    Path root = configuredRoot.toRealPath();
    InventoryStats stats = new InventoryStats();

    Files.walkFileTree(root, new SimpleFileVisitor<Path>() {
        @Override
        public FileVisitResult preVisitDirectory(
                Path dir, BasicFileAttributes attrs) {
            stats.directories++;
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFile(
                Path file, BasicFileAttributes attrs) {
            if (attrs.isSymbolicLink()) {
                stats.symbolicLinks++;
            } else if (attrs.isRegularFile()) {
                stats.regularFiles++;
                stats.addLogicalBytes(attrs.size());
            } else {
                stats.otherEntries++;
            }
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult visitFileFailed(Path file, IOException error) {
            stats.errors++;
            stats.partial = true;
            return FileVisitResult.CONTINUE;
        }

        @Override
        public FileVisitResult postVisitDirectory(
                Path dir, IOException error) {
            if (error != null) {
                stats.errors++;
                stats.partial = true;
            }
            return FileVisitResult.CONTINUE;
        }
    });

    return stats;
}
~~~

Đây là inventory đơn giản, không tạo danh sách mọi path trong heap. Với cây rất lớn, hãy stream kết quả sang file report hoặc accumulator theo partition thay vì giữ hàng triệu Path trong collection.

Nếu visitor bỏ qua lỗi, phải lưu danh sách lỗi hoặc ít nhất đếm và đánh dấu scan partial. Không được coi errors > 0 là inventory hoàn chỉnh. Trong production, có thể ghi riêng path, exception class và thời điểm lỗi vào error report có giới hạn kích thước.

## 6. Không theo symbolic link khi kiểm kê mặc định

Với walkFileTree() không có FOLLOW_LINKS:

- Symlink đến file được báo như một entry symbolic link.
- Symlink đến directory không làm visitor đi vào cây đích.
- Symlink loop không gây traversal vô hạn do không theo link.

Nếu cần đo target của symlink, thực hiện như một inventory riêng có policy rõ ràng. Không tự động theo mọi link trong active storage. Target có thể ở ngoài root, trên volume khác hoặc trùng với một file đã được đếm qua path khác.

Khi đọc attributes bằng Files.readAttributes(), dùng LinkOption.NOFOLLOW_LINKS nếu muốn đo entry link thay vì target. Files.size(path) thường theo symbolic link; hãy chọn API theo semantics cần đo.

## 7. Dung lượng lớn và overflow

Tổng byte có thể vượt Long.MAX_VALUE nếu inventory bao gồm nhiều filesystem hoặc dữ liệu giả lập rất lớn. Dùng Math.addExact() để phát hiện overflow thay vì cộng rồi để số âm hoặc sai.

Các lựa chọn:

- Giữ long và cờ overflow; khi overflow, báo metric saturated/unknown.
- Dùng BigInteger nếu cần tổng chính xác trên nhiều volume.
- Tính riêng từng FileStore rồi tổng hợp ở tầng reporting.

Đừng âm thầm bỏ file khi cộng size thất bại. Đếm file vẫn phải giữ chính xác trong giới hạn số lượng; nếu số lượng cũng có thể overflow, cần metric saturation tương tự.

## 8. Inventory không phải snapshot nhất quán

walkFileTree() duyệt filesystem đang thay đổi. Trong lúc scan:

- File có thể được tạo sau khi thư mục đã được duyệt.
- File có thể bị xóa trước khi visit.
- File có thể đổi kích thước giữa lúc attributes được đọc và lúc report hoàn tất.
- Directory có thể được rename.
- Writer có thể publish generation mới.

Vì vậy một lần scan trực tiếp không phải snapshot nhất quán. Có các cách:

| Cách | Ưu điểm | Hạn chế |
|---|---|---|
| Pause writer | Dễ diễn giải kết quả | Có downtime hoặc write pause |
| Filesystem snapshot | Quan sát một trạng thái cố định | Phụ thuộc nền tảng và thao tác vận hành |
| Immutable generation | Reader pin generation, writer publish generation mới | Cần quản lý generation và retention |
| Scan live + reconciliation | Không cần dừng writer | Phải chấp nhận race và xác minh lại candidate |

Với capacity dashboard, live scan có thể đủ nếu báo rõ thời điểm và tính gần đúng. Với orphan deletion, cần protocol mạnh hơn: snapshot/epoch, lease, revision hoặc hai lần xác minh cách nhau một grace period.

## 9. Đối soát filesystem với metadata

Filesystem chỉ biết path và file object; metadata store biết object nào còn hợp lệ và file nào được tham chiếu. Để phát hiện orphan, cần chọn một nguồn dữ liệu chuẩn.

Ví dụ nguồn tham chiếu:

- Manifest liệt kê segment và generation hiện hành.
- Index ánh xạ object ID đến storage key.
- Catalog chứa trạng thái object và revision.
- Journal chứa record commit.
- Backup catalog quản lý bản backup.
- Lease registry ghi reader/writer đang pin file.

Một file chỉ được coi là orphan khi không được bất kỳ nguồn tham chiếu hợp lệ nào trong phạm vi đã định nghĩa sử dụng. Nếu file còn được backup, replication hoặc legal hold tham chiếu, nó không phải candidate để xóa khỏi namespace đó.

Tạo hai tập hợp khái niệm:

~~~text
Referenced keys (metadata snapshot S)
              |
              v
       compare with
              ^
              |
Observed files (filesystem scan)

Observed - Referenced = orphan candidates
Referenced - Observed = missing-file candidates
~~~

Hai phía đều quan trọng. File không được tham chiếu có thể là orphan; metadata trỏ đến file không tồn tại là missing data và cần cảnh báo/recovery, không phải cleanup.

## 10. Dùng logical storage key thay vì path tự do

Metadata nên tham chiếu storage key ổn định, chẳng hạn object ID hoặc segment ID, rồi storage layer tự ánh xạ key sang path dưới root. Không để metadata tùy ý lưu absolute path có thể trỏ ra ngoài root.

Một key có thể được map thành:

~~~text
objects/ab/cd/abcdef012345.blob
~~~

Nếu hash hoặc ID được chia shard thành thư mục con, hàm mapping phải deterministic và giới hạn alphabet. Mọi thao tác đọc/ghi/xóa vẫn đi qua storage resolver có containment check; key từ metadata không mặc nhiên an toàn nếu metadata có thể bị hỏng hoặc import từ nguồn khác.

Không dùng display filename làm storage key. Tên hiển thị có thể trùng, đổi hoặc chứa ký tự đặc biệt; object ID nên bất biến và không do người dùng tự chọn tùy ý.

## 11. Phân loại file trước khi kết luận orphan

Một file quan sát được nên được phân loại:

| Trạng thái | Ý nghĩa | Hành động |
|---|---|---|
| REFERENCED | Có tham chiếu hợp lệ | Giữ |
| ACTIVE_WRITE | Đang được tạo hoặc cập nhật | Giữ, đợi commit |
| READER_PINNED | Có reader đang dùng | Giữ đến khi nhả lease |
| TEMPORARY | File trung gian còn trong TTL | Giữ hoặc xử lý theo temp policy |
| BACKUP/ARCHIVE | Thuộc catalog backup/retention | Giữ theo policy backup |
| QUARANTINED | Đã tách khỏi namespace active | Chờ retention và xác minh |
| ORPHAN_CANDIDATE | Chưa thấy tham chiếu, chưa đủ điều kiện xóa | Quét lại sau grace period |
| MISSING_REFERENCE_TARGET | Metadata trỏ đến file không thấy | Cảnh báo và recovery |
| UNKNOWN | Không phân loại được do lỗi hoặc thiếu metadata | Giữ và điều tra |

Không biến mọi file không nhận dạng thành orphan. File lock, manifest tạm, journal chưa checkpoint, export đang chạy hoặc file do phiên bản cũ tạo có thể không theo naming convention hiện tại.

## 12. Vì sao file tạm có thể bị nhận nhầm là orphan?

Một writer có thể tạo file theo trình tự:

1. Tạo temp file.
2. Ghi payload.
3. Force file.
4. Xác minh checksum.
5. Publish file hoặc cập nhật manifest.
6. Commit metadata.

Giữa bước 1 và bước 6, file có thể chưa xuất hiện trong metadata snapshot. Nếu cleanup quét đúng lúc đó, nó có thể kết luận file không có tham chiếu.

Các biện pháp:

- Đặt temp file trong namespace riêng, không quét như active data.
- Ghi transaction ID/owner ID và creation time trong metadata sidecar hoặc tên file nội bộ.
- Có lease/lock để cleanup biết writer đang hoạt động.
- Chỉ xét file cũ hơn một grace period đủ dài.
- Writer commit metadata theo protocol rõ ràng trước khi file được coi là published.
- Cleanup kiểm tra lại trạng thái trước quarantine.

Thời gian file cũ không tự chứng minh file mồ côi. Một upload chậm, process tạm dừng hoặc batch lớn có thể giữ file lâu hơn TTL dự kiến.

## 13. Tạo inventory tham chiếu từ metadata snapshot

Để đối soát, đọc metadata tại một epoch hoặc revision nhất quán. Ví dụ một catalog có thể cung cấp:

~~~java
interface CatalogSnapshot extends AutoCloseable {
    long epoch();
    java.util.Set<String> referencedStorageKeys() throws IOException;
    @Override
    void close() throws IOException;
}
~~~

CatalogSnapshot là abstraction của ứng dụng, không phải API Java chuẩn. Snapshot phải đảm bảo tập key phản ánh cùng một thời điểm logic. Nếu catalog đọc từng trang mà writer cập nhật giữa chừng, tập tham chiếu có thể thiếu key hoặc trộn hai revision.

Nếu metadata store không hỗ trợ snapshot transaction, có thể:

- Dùng generation manifest immutable.
- Chụp watermark/sequence rồi replay delta.
- Tạm khóa thao tác publish trong thời gian ngắn.
- Chạy reconciliation nhiều vòng và chỉ cleanup candidate ổn định.

Lưu epoch của catalog cùng scan ID để có thể giải thích vì sao một file được đánh dấu candidate.

## 14. So sánh key và path có kiểm soát

Không so sánh chuỗi absolute path từ metadata với chuỗi do scan tạo ra. Chuẩn hóa storage key theo một format logic, ví dụ:

- Chỉ dùng lowercase hex hoặc alphabet allowlist.
- Dùng slash / làm separator logic bất kể host OS.
- Không có . hoặc .. component.
- Không chứa drive prefix, UNC hoặc absolute root.
- Canonicalize trước khi ghi metadata và trước khi đối soát.

Khi map key sang Path, dùng root đã cấu hình và Path API; không ghép chuỗi path tùy tiện. Nếu storage key bị sai format, phân loại UNKNOWN và không xóa file theo key đó.

## 15. Hai loại sai lệch cần báo riêng

Reconciliation tạo ra ít nhất hai nhóm:

### Observed but unreferenced

File tồn tại trong cây nhưng không có key tương ứng trong metadata snapshot. Đây là orphan candidate, có thể do:

- Writer crash trước khi commit metadata.
- Metadata đã xóa nhưng file chưa được cleanup.
- File temp còn sót.
- Backup/legacy file nằm sai namespace.
- Metadata snapshot không nhất quán.

### Referenced but missing

Metadata có key nhưng filesystem không có file tương ứng. Đây là lỗi integrity hoặc recovery:

- File bị xóa nhầm.
- Storage volume không mount.
- Scan thiếu quyền hoặc gặp I/O error.
- Metadata publish trước khi file durable.
- File nằm ở generation/partition khác.

Không tự tạo file rỗng để chữa missing reference. Hãy xác minh backup, replica, journal hoặc generation trước khi repair.

## 16. Quy trình phát hiện orphan nhiều vòng

Một quy trình bảo thủ:

1. Chụp catalog snapshot S và lấy tập storage key hợp lệ.
2. Quét filesystem, tạo danh sách observed file cùng attributes.
3. Tính observed minus referenced.
4. Loại temp, active lease, backup, quarantine, file mới và namespace không thuộc scan.
5. Ghi candidate với path/key, size, mtime, fileKey nếu có, scan epoch và scan ID.
6. Chờ grace period.
7. Chạy scan thứ hai với snapshot mới.
8. Xác minh candidate vẫn tồn tại, vẫn không có tham chiếu và không có lease.
9. Claim candidate bằng lock/CAS để chỉ một cleanup worker xử lý.
10. Chuyển candidate vào quarantine.
11. Sau retention period, xác minh lần cuối rồi xóa.

Hai lần scan giảm rủi ro false positive nhưng không thay thế lock/lease và consistency protocol. Một writer có thể bắt đầu sau lần scan thứ hai; cleanup vẫn cần đồng bộ với writer trước thao tác quarantine.

## 17. State machine cho orphan cleanup

~~~text
OBSERVED
   |
   v
ORPHAN_CANDIDATE
   |  grace period + second scan
   v
VERIFIED
   |  acquire cleanup claim
   v
QUARANTINED
   |  retention expires + final check
   v
DELETED

Any uncertainty -> HOLD / UNKNOWN
New valid reference -> REFERENCED
~~~

Mỗi transition cần idempotent và có timestamp. Nếu process crash:

- Trước quarantine: candidate được scan lại.
- Sau quarantine nhưng trước khi cập nhật ledger: tìm file trong quarantine theo operation ID và reconcile.
- Sau ledger update nhưng trước physical delete: retry delete.
- Sau delete nhưng trước ledger update: kiểm tra file không còn rồi hoàn tất state.

Không đánh dấu DELETED trước khi xác nhận thao tác xóa hoàn tất. Nếu file biến mất do lỗi khác, ghi nhận trạng thái và nguyên nhân riêng.

## 18. Quarantine trước khi xóa

Quarantine là vùng cách ly trong cùng storage policy, nơi file đã bị loại khỏi namespace active nhưng vẫn có thể phục hồi trong một khoảng thời gian.

Lợi ích:

- Tách quyết định "không còn active" khỏi quyết định "xóa vĩnh viễn".
- Có cơ hội rollback khi reconciliation sai.
- Có thể quan sát số byte chờ xóa.
- Giảm nguy cơ cleanup làm mất dữ liệu ngay lập tức.

Nếu dùng move, source và quarantine destination nên ở cùng filesystem. Chỉ coi move là atomic khi provider hỗ trợ ATOMIC_MOVE và thao tác thực sự thành công. Không giả định move giữa hai volume là atomic.

Quarantine cần:

- Root riêng, không nằm trong cây active scan.
- Metadata gắn original key, candidate ID, epoch, size, mtime, fileKey và reason.
- Permission chặt, không phục vụ file cho user.
- Retention rõ ràng.
- Không theo symlink khi move/delete.
- Capacity alert riêng vì quarantine vẫn tiêu thụ dung lượng.

## 19. Kiểm tra lại file identity trước khi quarantine

Attributes lúc scan có thể cũ. Trước khi move, kiểm tra lại:

- Path vẫn nằm dưới storage root.
- Entry vẫn là regular file theo policy.
- Size và last-modified time có phù hợp với observation không.
- fileKey có khớp nếu provider cung cấp ổn định không.
- Candidate ID vẫn đang được cleanup worker sở hữu.
- Metadata snapshot mới nhất vẫn không tham chiếu key.
- Không có active writer/reader lease.

fileKey không phải định danh portable. Nếu null hoặc không ổn định, không được giả định size + mtime chứng minh chắc chắn cùng một file object. Dùng storage generation, opaque ID, lock/lease hoặc directory-relative operation để bảo vệ.

Nếu attributes khác observation, chuyển candidate về HOLD và scan lại. Không cố move "file mới" chỉ vì nó xuất hiện cùng path.

## 20. Phối hợp với writer và reader

Cleanup và writer cần cùng một protocol. Một ví dụ lifecycle:

~~~text
Writer:
  reserve object ID / acquire write lease
  create temp file
  write + force + validate
  commit catalog reference
  publish immutable file
  release lease

Cleanup:
  snapshot catalog
  scan candidate
  wait grace period
  acquire cleanup claim
  verify no writer/reader lease and no catalog reference
  quarantine
  release claim
~~~

Thứ tự publish cụ thể phụ thuộc storage design. Nếu catalog reference được commit trước khi file publish, reader có thể thấy reference đến file chưa tồn tại. Nếu file publish trước metadata, orphan scanner có thể thấy file chưa được tham chiếu. Hãy dùng transaction marker, staging namespace hoặc generation manifest để recovery biết trạng thái nào đã commit.

Reader dài hạn có thể pin generation hoặc acquire lease. Cleanup chỉ xóa khi không còn reader pin. Timeout lease cần heartbeat và fencing token để process cũ không tiếp tục ghi sau khi lease đã được cấp cho process mới.

## 21. Lock và claim cleanup

Không để hai cleanup worker cùng xử lý một candidate. Có thể dùng:

- Database/Catalog compare-and-set từ VERIFIED sang QUARANTINING.
- Lock file ổn định theo candidate ID.
- Lease trong metadata store có owner, expiry và fencing token.
- Single cleanup coordinator theo partition.

Claim phải được commit nguyên tử. Nếu chỉ đọc state rồi ghi state ở hai thao tác riêng, hai worker có thể cùng claim. FileLock là advisory và phụ thuộc filesystem/provider; mọi writer liên quan phải tuân thủ cùng protocol.

Không đặt lock trên chính file sẽ bị move/delete. Dùng lock object hoặc ledger ổn định nằm ngoài namespace candidate.

## 22. Xóa file bằng Java NIO

Với file đã được xác minh và không còn race theo threat model:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static void deleteVerifiedRegularFile(Path file) throws IOException {
    BasicFileAttributes attrs = Files.readAttributes(
            file, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
    if (!attrs.isRegularFile()) {
        throw new IOException("Expected a regular file");
    }
    Files.delete(file);
}
~~~

Đây chỉ là ví dụ tối thiểu. Giữa readAttributes() và Files.delete(), entry vẫn có thể bị thay. Với đối thủ có thể sửa directory đồng thời, dùng SecureDirectoryStream.deleteFile(relativeName) trên directory handle đã mở hoặc cơ chế OS tương đương. Nếu provider không hỗ trợ và permission không loại bỏ race, không dùng hàm này cho cleanup nhạy cảm.

Files.delete() xóa directory entry; nó không bảo đảm ghi đè nội dung, xóa mọi hard link hoặc xóa block vật lý khỏi SSD. Xóa file cũng không đồng nghĩa dữ liệu biến mất khỏi backup, snapshot, replica hay cache.

## 23. Dọn directory rỗng

Sau khi xóa file, có thể có directory rỗng còn lại. Chỉ xóa directory nếu:

- Directory nằm trong cleanup root cho phép.
- Không phải root hoặc mount point được bảo vệ.
- Không chứa entry nào khác.
- Không phải directory đang được writer tạo file.
- Không phải symlink.

Files.delete(directory) sẽ thất bại nếu directory không rỗng trên provider thông thường; không cần tự kiểm tra empty rồi mới delete nếu mục tiêu là thao tác best effort, nhưng phải xử lý DirectoryNotEmptyException. Tránh recursive delete trên một path chưa được xác minh vì nó có thể đi theo link nếu code traversal cấu hình sai.

## 24. Temporary file và stale temp cleanup

Temp file cần policy riêng:

- Temp naming convention có transaction ID.
- Creation timestamp hoặc metadata sidecar.
- Writer lease/heartbeat.
- TTL lớn hơn thời gian upload/write/compaction tối đa dự kiến.
- Quy tắc phục hồi temp sau crash.

Không xóa file chỉ vì tên kết thúc bằng .tmp. Một writer có thể vẫn đang ghi hoặc đang chờ publish. Với temp file cũ hơn TTL:

1. Kiểm tra không còn lease.
2. Kiểm tra owner process/job nếu có.
3. Xác minh transaction chưa commit hoặc không thể resume.
4. Đánh dấu candidate.
5. Quarantine.
6. Xóa sau retention.

Temp file chứa dữ liệu chưa commit có thể cần recovery thay vì delete. Ví dụ temp snapshot hoàn chỉnh nhưng CURRENT chưa được cập nhật có thể là generation có thể publish lại.

## 25. Segment cũ và compaction

Append-only log, snapshot và index có thể để lại segment cũ sau compaction. Một segment chỉ được coi là orphan khi manifest hiện hành và mọi generation còn được pin không tham chiếu nó.

Quy trình:

- Chụp manifest generation hiện tại.
- Xác định segment thuộc generation nào.
- Kiểm tra retention/reader pin.
- Kiểm tra backup hoặc replication còn cần segment.
- Đánh dấu obsolete.
- Chờ grace period.
- Quarantine rồi delete.

Không xóa segment chỉ vì index mới không còn trỏ trực tiếp đến nó; replay, recovery checkpoint hoặc backup incremental có thể còn phụ thuộc segment đó.

## 26. Backup và snapshot không phải orphan

Backup có thể không được catalog active tham chiếu nhưng vẫn cần thiết để phục hồi. Duy trì backup catalog riêng với:

- Backup ID, scope và thời điểm.
- Base snapshot và incremental chain.
- Retention expiry.
- Encryption/key ID.
- Integrity verification status.
- Legal hold hoặc retention lock.

Reconciliation phải kiểm tra catalog backup và policy retention trước khi đưa file vào cleanup. Không dùng một catalog active duy nhất để quyết định xóa mọi file trong toàn bộ volume.

## 27. Đo tăng trưởng và dự báo dung lượng

Inventory theo thời gian cho phép tính:

- Tăng logical bytes mỗi giờ/ngày.
- Tăng file count và directory count.
- Tỷ lệ active/temp/quarantine/backup.
- Tốc độ tạo orphan candidate.
- Tỷ lệ cleanup thành công.
- Dung lượng usable còn lại theo FileStore.

Ước lượng thời gian đến ngưỡng:

\[
T_{\text{remaining}} =
\frac{B_{\text{usable}} - B_{\text{reserve}}}
     {R_{\text{growth}}}
\]

Trong đó B_usable là dung lượng có thể dùng, B_reserve là phần dự phòng vận hành và R_growth là tốc độ tăng byte mỗi đơn vị thời gian. Nếu R_growth bằng 0 hoặc âm, không chia để đưa ra thời gian hữu hạn; hãy báo "chưa dự báo được từ xu hướng hiện tại".

Đây là dự báo tuyến tính, không phải guarantee. Workload có thể tăng đột biến, compaction tạo temporary amplification, backup chạy theo lịch hoặc filesystem quota thay đổi.

## 28. Ngưỡng cảnh báo và budget

Thiết lập budget theo từng namespace:

| Namespace | Metric | Ngưỡng gợi ý |
|---|---|---|
| Active data | Usable space, logical bytes, growth rate | Warning/critical theo SLO và thời gian bổ sung capacity |
| Temp/staging | Bytes, oldest age, active lease count | Cảnh báo file cũ không có lease |
| Quarantine | Bytes, oldest candidate age | Cảnh báo backlog vượt retention/budget |
| Backup | Bytes, restore-point count, chain health | Cảnh báo backup tăng hoặc thiếu restore point |
| Metadata/index | Bytes, rebuild cost, generation count | Cảnh báo index phình hoặc generation cũ bị pin |

Ngưỡng phần trăm filesystem chỉ là một tín hiệu. Cần tính dung lượng tuyệt đối còn lại, tốc độ tăng, thời gian provision volume và dung lượng cần cho compaction/restore.

Không đặt cleanup tự động ở mức critical mà không giữ reserve. Khi volume gần đầy, compaction hoặc atomic replacement có thể cần dung lượng tạm lớn hơn file đích.

## 29. Inventory report và metric

Metric nên có label giới hạn cardinality:

- storage_root_id
- filesystem_id hoặc volume_id
- namespace
- entry_type
- scan_status

Không dùng full path hoặc object ID làm label metric vì cardinality có thể tăng không giới hạn và lộ thông tin. Chi tiết từng file nên nằm trong report hoặc audit store có access control.

Các metric hữu ích:

- inventory_scan_duration_seconds
- inventory_scan_errors_total
- inventory_files_total
- inventory_logical_bytes
- filesystem_total_bytes
- filesystem_usable_bytes
- orphan_candidates_total
- orphan_candidate_bytes
- quarantined_files_total
- quarantined_bytes
- cleanup_deleted_files_total
- cleanup_failed_total
- oldest_orphan_candidate_age_seconds
- missing_reference_targets_total
- active_writer_leases
- pinned_generation_count

Đính kèm scan ID, epoch, startedAt, completedAt và partial flag trong report. Nếu scan lỗi giữa chừng, không ghi đè inventory cuối cùng đã biết là complete bằng một report partial mà không phân biệt.

## 30. Phân trang và scale cho cây file lớn

Với hàng triệu hoặc hàng tỷ file:

- Chia scan theo partition/shard directory.
- Lưu checkpoint theo partition.
- Giới hạn concurrency để không làm nghẽn metadata server.
- Stream kết quả, không giữ toàn bộ Path trong heap.
- Dùng Bloom filter hoặc sorted key merge khi tập reference quá lớn; xác minh candidate cuối bằng nguồn chuẩn.
- Chạy scan incremental dựa trên journal/event nếu có, nhưng định kỳ vẫn cần full reconciliation.

Bloom filter có false positive: nó có thể nói "có thể được tham chiếu" khi thực tế không có. Điều này chỉ làm giữ dư file, an toàn hơn false negative. Không dùng Bloom filter một mình để quyết định xóa; candidate phải được xác minh bằng exact lookup.

Sorted merge giữa danh sách metadata key và danh sách observed key có thể tiết kiệm RAM nếu cả hai đã được sắp thứ tự theo cùng canonical key. Nếu filesystem traversal không tạo thứ tự ổn định, cần sort theo partition hoặc external sort.

## 31. Xử lý lỗi trong inventory

Các lỗi thường gặp:

| Lỗi | Ý nghĩa | Phản ứng |
|---|---|---|
| AccessDeniedException | Không đủ quyền đọc entry/directory | Đánh dấu scan partial, sửa permission |
| NoSuchFileException | Entry biến mất trong lúc scan | Ghi race event; không tự coi là orphan |
| FileSystemLoopException | Symlink loop khi theo link | Không theo link mặc định; báo riêng nếu xảy ra |
| IOException | I/O hoặc provider failure | Retry có giới hạn, giữ scan partial |
| FileSystemException | Lỗi filesystem cụ thể | Ghi reason và path ID an toàn |
| ArithmeticException | Tổng byte overflow | Saturate hoặc chuyển BigInteger |

Không catch Exception rồi bỏ qua. Nếu một lỗi khiến một phần cây không được quan sát, orphan deletion phải dừng cho partition đó. Thiếu dữ liệu quan sát không thể chứng minh file khác là orphan.

## 32. Crash recovery của cleanup

Cleanup cần chịu được crash ở mọi bước. Ghi state transition bền vững theo operation ID:

~~~text
candidate discovered
       |
       v
claim recorded
       |
       v
move to quarantine
       |
       v
quarantine location recorded
       |
       v
retention elapsed
       |
       v
final verification
       |
       v
delete
       |
       v
DELETED recorded
~~~

Nếu crash sau move nhưng trước khi ledger cập nhật, recovery scan quarantine để tìm operation ID hoặc original key. Nếu crash sau delete nhưng trước khi ghi DELETED, retry sẽ thấy file không còn; kiểm tra state và hoàn tất ledger idempotently.

Quarantine metadata nên được ghi trước hoặc cùng protocol với move để có thể nhận diện file sau restart. Nếu metadata và file nằm trên hai filesystem khác nhau, không có atomic transaction chung; cần journal/intent record và recovery state machine.

## 33. Không nhầm orphan cleanup với secure deletion

Orphan cleanup thường chỉ gỡ bỏ directory entry và giải phóng block theo semantics filesystem. Nó không đảm bảo dữ liệu nhạy cảm bị ghi đè hoặc không thể phục hồi:

- SSD có wear leveling và over-provisioning.
- Snapshot/reflink/dedup có thể giữ block.
- Backup/replica có bản sao.
- Journal hoặc copy-on-write filesystem có thể giữ phiên bản cũ.
- Cloud/network storage có retention riêng.

Nếu yêu cầu là xóa an toàn hoặc crypto-erasure, cần một lifecycle riêng cho encryption key, backup retention và provider. Không mô tả Files.delete() là secure erase.

## 34. Kiểm thử inventory và orphan detection

### Inventory correctness

- File thường có logical size đúng.
- File rỗng được đếm nhưng đóng góp 0 byte.
- Directory và symlink được phân loại đúng.
- Symlink đến directory không làm traversal đi ra ngoài root.
- Permission denied làm scan partial.
- File bị xóa trong lúc scan không làm crash toàn bộ report.
- Overflow được phát hiện.
- Hard link và sparse file được giải thích đúng trong report.
- Nhiều FileStore được thống kê riêng theo policy.

### Reconciliation correctness

- File có metadata reference được giữ.
- File không có reference trở thành candidate, chưa bị xóa ngay.
- Metadata trỏ đến file thiếu tạo missing-file alert.
- Active writer lease ngăn candidate transition.
- Reader pin ngăn quarantine/delete.
- Backup catalog và retention giữ file backup.
- Candidate mới xuất hiện lại trong snapshot mới thì chuyển về REFERENCED.
- Scan partial không được phép cleanup partition.

### Crash/concurrency

- Writer tạo temp trong lúc inventory quét.
- Writer commit metadata trong grace period.
- Hai cleanup worker cùng claim một candidate.
- Crash trước/sau quarantine move.
- Crash trước/sau delete ledger update.
- Candidate path bị thay bằng symlink.
- File size/mtime/fileKey thay đổi sau observation.
- Restore backup có tham chiếu đến generation cũ.
- Volume gần đầy trong lúc quarantine hoặc compaction.

Test cleanup nên dùng temporary directory và fixture riêng. Không chạy destructive test trên storage đang phục vụ thật.

## 35. Checklist vận hành

- Root và namespace inventory được định nghĩa rõ.
- Phân biệt logical size, allocated size và filesystem capacity.
- Ghi rõ FileStore, quota và container limitations.
- Quét mặc định không theo symlink.
- Report scan partial và mọi lỗi traversal.
- Có scan ID, epoch, timestamp và schema cho inventory.
- Metadata snapshot là nguồn tham chiếu chuẩn.
- Đối soát cả observed-unreferenced và referenced-missing.
- Loại temp, backup, lease, pinned generation và legal hold khỏi cleanup.
- Orphan cần grace period và lần xác minh thứ hai.
- Cleanup claim nguyên tử, có owner và fencing token nếu cần.
- Quarantine trước khi xóa vĩnh viễn.
- Quarantine có retention, capacity budget và recovery metadata.
- Revalidate identity và reference ngay trước khi quarantine/delete.
- Writer và reader tuân thủ cùng lifecycle protocol.
- Cleanup state machine idempotent và crash-recoverable.
- Không coi delete là secure erase.
- Có metric, alert, capacity forecast và dry-run report.
- Có test symlink, race, partial scan, crash và volume pressure.

Kiểm kê dung lượng cho biết storage đang dùng tài nguyên ở đâu; đối soát metadata cho biết file nào còn thuộc về dữ liệu hợp lệ. Một file không được tham chiếu trong một lần scan chỉ là orphan candidate, bởi nó có thể đang ghi, chờ commit, được reader pin hoặc thuộc backup. Hãy dùng snapshot/epoch nhất quán, grace period, lease hoặc lock, claim nguyên tử và quarantine trước khi xóa. Báo riêng scan partial, missing reference và orphan candidate; giữ lại mọi trạng thái chưa chắc chắn. Với quy trình này, cleanup có thể giải phóng dung lượng theo cách lặp lại được, có audit và phục hồi được sau crash.
