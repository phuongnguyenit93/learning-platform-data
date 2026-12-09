# Thu hồi thế hệ và phân đoạn dữ liệu cũ an toàn

File store thường tạo ra nhiều thế hệ dữ liệu (generation) và phân đoạn (segment) trong suốt vòng đời hoạt động. Một lần snapshot tạo generation mới; compaction thay các segment cũ bằng segment đã gom; migration tạo định dạng mới; backup và reader đang chạy có thể vẫn cần generation trước đó. Nếu xóa file chỉ vì nó không còn là file mới nhất hoặc đã quá một số ngày, ứng dụng có thể xóa nhầm dữ liệu mà reader, recovery, backup hoặc transaction vẫn đang tham chiếu.

**Thu hồi an toàn (safe reclamation)** là quy trình xác định dữ liệu nào không còn reachable từ bất kỳ trạng thái hợp lệ nào, chờ mọi reader/writer có thể còn sử dụng dữ liệu đó kết thúc, rồi mới xóa. Cần phân biệt ba thời điểm: dữ liệu không còn được chọn làm trạng thái hiện hành; dữ liệu không còn ai tham chiếu; và dữ liệu đã thực sự được phép xóa. Ba thời điểm này không nhất thiết xảy ra cùng lúc.

Một thiết kế đáng tin cậy kết hợp manifest/pointer, quan hệ tham chiếu giữa generation và segment, reader lease hoặc epoch, grace period, quyền sở hữu liên tiến trình và garbage collection hai pha. Quy trình phải có thể tiếp tục sau crash, không xóa nhầm file mới được publish và không phụ thuộc duy nhất vào thời gian sửa file.

## Vì sao không thể xóa file cũ ngay sau khi publish?

Giả sử CURRENT vừa được đổi từ gen-010 sang gen-011. Writer có thể nghĩ gen-010 đã cũ và xóa ngay. Nhưng một reader đã mở gen-010 trước thời điểm cutover có thể vẫn đang đọc index hoặc segment của generation đó. Nếu file bị xóa trong khi reader chưa hoàn tất:

- Trên một số hệ điều hành, handle đang mở vẫn đọc được sau khi unlink; nhưng lần mở tiếp theo của reader có thể thất bại.
- Trên Windows, xóa hoặc rename có thể bị từ chối khi handle đang mở tùy sharing mode.
- Reader có thể đang giữ pathname thay vì file handle.
- Một transaction recovery hoặc backup có thể chưa mở file nhưng vẫn cần nó.
- Snapshot mới có thể tham chiếu segment dùng chung với snapshot cũ.

Vì vậy, publish generation mới chỉ thay đổi trạng thái active. Nó không chứng minh generation cũ đã hết người dùng.

## Các khái niệm cần phân biệt

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Generation | Một phiên bản nhất quán của tập dữ liệu | gen-011 |
| Segment | File dữ liệu thuộc một hoặc nhiều generation | log-000087.dat |
| Manifest | Mô tả generation, file và quan hệ phụ thuộc | manifest-gen-011 |
| Root/current pointer | Chỉ đến generation đang active | CURRENT |
| Reference/reachability | Một trạng thái hợp lệ còn cần file | manifest, snapshot, backup |
| Reader lease | Bằng chứng reader còn sử dụng generation | lease reader-42 |
| Epoch | Số thế hệ tăng đơn điệu dùng để fencing | epoch 119 |
| Retired | Không còn active nhưng chưa được phép xóa | gen-010 |
| Reclaimable | Đã qua mọi điều kiện an toàn để xóa | gen-007 |

Một segment có thể được chia sẻ bởi nhiều generation. Ví dụ snapshot gen-011 có thể giữ nguyên các segment bất biến của gen-010 và chỉ thêm một segment mới. Khi đó, gen-010 không còn active nhưng một số segment của nó vẫn reachable từ gen-011. Thu hồi theo tên generation hoặc thư mục cha mà không xét tham chiếu sẽ xóa nhầm dữ liệu dùng chung.

## Mô hình thư mục và manifest

Một layout minh họa:

~~~text
store/
  CURRENT
  manifests/
    gen-010.manifest
    gen-011.manifest
  generations/
    gen-010/
      snapshot.bin
      index.bin
    gen-011/
      snapshot.bin
      index.bin
  segments/
    log-000087.dat
    log-000088.dat
    log-000089.dat
  gc/
    gc-epoch-119.plan
    gc-epoch-119.progress
  readers/
    reader-42.lease
~~~

Manifest nên ghi rõ:

- store ID và generation ID.
- parent/base generation nếu dùng incremental snapshot.
- danh sách segment ID và digest.
- file index, snapshot, catalog và metadata phụ thuộc.
- checkpoint sequence/offset.
- schema/format version.
- trạng thái publish và transaction ID.

Manifest cần được xác minh bằng checksum hoặc chữ ký theo threat model. Tên file không đủ để chứng minh nội dung thuộc generation nào. Nếu hai generation tham chiếu cùng segment, catalog phải biểu diễn quan hệ dùng chung hoặc GC phải tính reachability từ tất cả manifest còn giữ.

CURRENT nên được publish bằng protocol nguyên tử và bền vững đã định nghĩa cho storage engine. Garbage collector không được tự suy ra active generation từ file có timestamp mới nhất hoặc số thứ tự lớn nhất.

## Xác định reachability

Một file chỉ được xem là ứng viên thu hồi khi không còn đường tham chiếu từ bất kỳ root hợp lệ nào. Các root thường gồm:

- CURRENT và generation active.
- Generation trước còn trong rollback window.
- Snapshot đang được dùng để recovery.
- Backup hoặc replication checkpoint chưa hết retention.
- Migration đang chạy hoặc đã sẵn sàng commit.
- Transaction đang mở và journal cần replay.
- Reader lease/epoch còn hiệu lực.
- Export, restore hoặc scrub job đã pin generation.
- Legal hold hoặc retention policy yêu cầu giữ dữ liệu.

Có thể mô hình hóa manifest như đồ thị:

~~~text
              CURRENT
                 |
                 v
              gen-011 ---------> snapshot-011
                 |                    |
                 +-----> log-087 <----+
                 |
                 +-----> log-088

       rollback root
             |
             v
          gen-010 ---------> log-087
             |
             +------------> log-086

  reader lease reader-42 -----> gen-010
~~~

Trong ví dụ, log-087 vẫn reachable từ gen-011 và gen-010; log-086 chỉ reachable từ gen-010. Khi gen-010 hết rollback retention và reader-42 kết thúc, log-086 có thể trở thành ứng viên. log-087 vẫn phải giữ vì generation active đang dùng nó.

Thuật toán mark-and-sweep:

1. Thu thập tập root hợp lệ tại một GC epoch.
2. Duyệt manifest và dependency để đánh dấu mọi generation/file reachable.
3. Liệt kê file thuộc store nhưng không được đánh dấu.
4. Đưa các file đó vào candidate set, không xóa ngay.
5. Chờ grace period và xác minh reader/transaction pin.
6. Chụp lại root set hoặc kiểm tra epoch để phát hiện publish mới.
7. Chỉ xóa candidate nếu vẫn không reachable và không bị pin.

Nếu manifest hoặc catalog không đọc được, không được coi file bị thiếu khỏi đồ thị là orphan. Khi không thể xác định reachability, GC phải dừng hoặc chuyển sang chế độ chỉ thu thập báo cáo.

Không dùng reference count làm nguồn chân lý duy nhất. Crash có thể xảy ra sau khi tạo reference nhưng trước khi tăng count, hoặc sau khi xóa reference nhưng trước khi giảm count. Count bị lệch có thể làm leak dữ liệu hoặc xóa nhầm. Có thể dùng reference count để ưu tiên candidate, nhưng trước khi reclaim vẫn phải xác minh manifest/root graph và reader pin. Nếu format bảo đảm cập nhật reference count cùng transaction với manifest, nó vẫn cần được đối chiếu khi recovery.

## Hai pha: retire rồi reclaim

Không nên xóa ngay khi một generation rời CURRENT. Dùng hai pha:

### Pha 1: retire

- Publish generation mới.
- Đánh dấu generation cũ là RETIRED trong catalog/GC journal.
- Lưu thời điểm retire, epoch, manifest digest và lý do.
- Ngừng cấp reader lease mới cho generation cũ, trừ thao tác rollback/maintenance được cho phép.
- Giữ toàn bộ file để reader hiện tại kết thúc.

### Pha 2: reclaim

- Chờ grace period tối thiểu.
- Xác minh không còn reader lease, transaction pin hoặc backup/restore job.
- Tính lại reachability từ root set mới nhất.
- Tạo GC plan bền vững.
- Xóa từng file candidate theo plan.
- Ghi progress để cleanup có thể tiếp tục sau crash.
- Xác minh các root còn lại vẫn đọc được.

Pha retire là thay đổi trạng thái logic; pha reclaim là xóa vật lý. Tách hai pha giúp vận hành có thời gian quan sát, rollback hoặc điều tra trước khi mất dữ liệu cũ.

## Reader pin: làm sao biết reader đã dùng xong?

Reader thường mở generation ở một thời điểm rồi đọc nhiều file trong một khoảng thời gian. GC cần biết reader nào có thể còn tham chiếu dữ liệu cũ.

Các chiến lược phổ biến:

### Reader lease

Khi reader mở generation, nó đăng ký lease chứa:

- reader ID duy nhất.
- process ID/instance ID.
- generation ID hoặc epoch.
- thời điểm bắt đầu.
- heartbeat/expiry.
- thông tin fencing nếu có.

Khi reader đóng, nó xóa hoặc kết thúc lease. Nếu process crash, lease hết hạn sau một khoảng thời gian. Tuy nhiên, expiry chỉ an toàn nếu reader không thể tiếp tục sử dụng file sau khi lease hết hạn. Một process bị pause lâu có thể tỉnh lại sau khi GC đã xóa file.

Vì vậy, lease cần fencing: mỗi lease có token/epoch; trước khi tiếp tục thao tác có thể gây side effect, reader phải xác nhận token còn hợp lệ. Với reader chỉ đọc file bất biến, GC có thể dùng một protocol pin/unpin có lock mạnh hơn hoặc giữ handle mở, nhưng phải hiểu semantics của filesystem.

### Shared/exclusive lock

Reader giữ shared lock trên generation lock file; GC cần exclusive lock trước khi reclaim. Chỉ áp dụng nếu tất cả process tuân thủ cùng protocol và provider/FileStore hỗ trợ đúng semantics. FileLock là advisory, không chặn process bỏ qua lock; network filesystem có thể có hành vi khác.

### Epoch-based reclamation

Mỗi lần publish generation tăng epoch. Reader ghi nhận epoch tại lúc pin. GC chỉ thu hồi object đã retired ở epoch E khi mọi reader có epoch hoạt động lớn hơn E hoặc đã kết thúc. Đây là ý tưởng tương tự read-copy-update (RCU): writer publish phiên bản mới, reader cũ hoàn thành rồi mới reclaim phiên bản cũ.

Epoch phải được quản lý bền vững và đồng bộ giữa process. Không được coi một process chết chỉ vì heartbeat trễ nếu process đó có thể tiếp tục chạy và sử dụng handle cũ. Cần fencing token hoặc cơ chế supervisor chắc chắn dừng process cũ trước khi thu hồi.

## Grace period và clock

Grace period là khoảng chờ sau khi retire để các reader cũ có cơ hội hoàn tất. Nó hữu ích nhưng không phải bằng chứng duy nhất.

- Dùng monotonic clock trong một process để đo thời lượng; không dùng wall-clock thay đổi bởi NTP để tính timeout nội bộ.
- Lease lưu timestamp bền vững cần có quy tắc xử lý clock skew giữa máy.
- Không xóa chỉ vì file mtime cũ hơn N ngày.
- Nếu GC restart, thời điểm retire phải được lưu bền vững; nhưng vẫn cần xác minh lease và root set.
- Nếu reader không có deadline tối đa, grace period hữu hạn không thể chứng minh reader đã kết thúc.

Grace period cần lớn hơn thời gian reader tối đa theo policy cộng headroom, nhưng nếu không thể giới hạn thời gian reader, hãy dùng lock/pin có thể kiểm chứng thay vì chỉ dựa vào thời gian.

## Khóa GC và phối hợp nhiều process

Hai garbage collector cùng chạy có thể tạo plan dựa trên root set khác nhau, rồi một collector xóa file mà collector kia vừa cần. Writer cũng có thể publish manifest trong lúc GC đang mark.

Cần một protocol phối hợp:

1. GC lấy lock/coordinator token để chỉ một collector điều khiển sweep.
2. Writer publish generation theo transaction ID và epoch tăng đơn điệu.
3. GC chụp root set ở epoch E.
4. GC đánh dấu reachability và ghi plan chứa epoch E.
5. Trước khi xóa, GC kiểm tra epoch hiện tại và root set không có tham chiếu mới tới candidate.
6. Nếu có publish mới hoặc lease mới có thể pin candidate, hủy/recompute plan.
7. GC chỉ xóa khi còn quyền sở hữu/fencing token hợp lệ.

Một cách đơn giản là writer và GC dùng cùng một coordinator lock quanh publish và quyết định sweep. Không giữ lock độc quyền trong toàn bộ thời gian đọc/ghi file dài nếu điều đó làm dừng workload; có thể chụp snapshot root set rồi xác minh lại ngay trước mỗi batch delete.

Điểm đồng bộ cuối phải bao trùm cả thao tác revalidate và delete candidate: writer không được publish một manifest mới tham chiếu candidate ở giữa hai thao tác này. Có thể giữ coordinator lock trong một batch delete ngắn, hoặc dùng fencing/epoch protocol đảm bảo writer chỉ được tham chiếu object còn ở trạng thái LIVE. Chỉ kiểm tra epoch, nhả lock rồi mới xóa là chưa đủ vì writer có thể publish ngay sau lần kiểm tra.

FileLock trên lock file ổn định có thể phối hợp process trên local filesystem, nhưng lock file không nên bị xóa/recreate khi đang dùng. Mọi writer/GC phải tuân thủ. Với nhiều host hoặc network share, dùng coordinator có fencing hoặc storage service duy nhất.

## GC journal: làm cho cleanup có thể tiếp tục sau crash

Xóa nhiều file là một chuỗi thao tác không nguyên tử. Process có thể dừng sau khi xóa một nửa candidate. Journal cần ghi:

- GC run ID và epoch.
- root set digest hoặc manifest version.
- candidate path/ID và expected file identity/digest.
- lý do file không còn reachable.
- trạng thái PLANNED, DELETE_STARTED, DELETED hoặc SKIPPED.
- thời điểm và lỗi nếu có.

Ví dụ:

~~~text
GC_BEGIN run=gc-119 epoch=119 rootsDigest=...
MARK_DONE run=gc-119 files=1204
CANDIDATE run=gc-119 file=log-086.dat expectedGeneration=gen-010
DELETE_STARTED run=gc-119 file=log-086.dat
DELETED run=gc-119 file=log-086.dat
GC_PAUSED run=gc-119 reason=process_restart
~~~

Khi restart:

- Đọc journal đến record cuối hoàn chỉnh.
- Lấy lại GC lock/fencing token.
- Xác minh epoch và root set hiện tại.
- Với DELETE_STARTED, kiểm tra file còn tồn tại và vẫn là đúng candidate.
- Nếu file đã biến mất, ghi DELETED; nếu file còn nhưng không còn an toàn để xóa, ghi SKIPPED và tính lại reachability.
- Tiếp tục các candidate còn lại.

Cleanup cần idempotent: chạy lại không xóa nhầm file mới cùng tên. Vì thế candidate nên định danh bằng generation/file ID và fileKey/digest khi có thể, không chỉ bằng pathname.

## Ví dụ Java: pin generation bằng lock file

Ví dụ dưới đây minh họa một protocol đơn giản trên FileStore hỗ trợ shared/exclusive FileLock. Reader lấy shared lock trước khi sử dụng generation; GC lấy exclusive lock không chờ. Nếu lock không lấy được, GC hoãn reclaim. Tất cả reader và GC phải dùng cùng lock file ổn định.

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class GenerationLease implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;

    private GenerationLease(FileChannel channel, FileLock lock) {
        this.channel = channel;
        this.lock = lock;
    }

    static GenerationLease acquireReader(Path lockPath)
            throws IOException {
        FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE);
        try {
            FileLock lock = channel.lock(0L, Long.MAX_VALUE, true);
            return new GenerationLease(channel, lock);
        } catch (IOException | RuntimeException failure) {
            channel.close();
            throw failure;
        }
    }

    static boolean canReclaim(Path lockPath) throws IOException {
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE)) {
            try (FileLock lock = channel.tryLock()) {
                return lock != null;
            } catch (java.nio.channels.OverlappingFileLockException busy) {
                return false;
            }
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

Ví dụ này chỉ phù hợp khi provider hỗ trợ shared lock và mọi process tuân thủ. Trên một số provider, shared lock có thể được chuyển thành exclusive hoặc không được hỗ trợ; tryLock có thể ném OverlappingFileLockException trong cùng JVM. Trong ứng dụng thực, cần bắt lỗi provider cụ thể và không diễn giải lỗi I/O thành “không còn reader”.

Lock file phải được tạo một lần trong thư mục quản lý tin cậy và giữ nguyên identity. Không xóa lock file khi reader hoặc GC có thể đang mở nó; nếu xóa rồi tạo lại, hai process có thể khóa hai file object khác nhau với cùng pathname.

Ví dụ giả định lock file đã được provision cùng generation. Nếu lock file bị thiếu, open phải thất bại và GC giữ nguyên dữ liệu để điều tra; không tự tạo lại bằng CREATE vì một process khác có thể vẫn đang giữ handle đến lock file cũ đã bị unlink. Trong cùng JVM, Java cũng không cho các FileLock chồng lấn trên cùng file, kể cả shared lock; hãy dùng một shared lock cấp process với bộ đếm reader trong JVM, hoặc một coordinator nội bộ để nhiều reader cùng pin generation dưới một lock duy nhất.

Protocol đơn giản này khóa toàn bộ generation. Nếu cần khóa theo segment, dùng một lock file ổn định cho mỗi segment hoặc một coordinator theo ID. Đừng mở lock trên chính data file rồi xóa data file khi lock còn giữ nếu OS không cho phép unlink/rename như mong đợi.

## Ví dụ Java: xóa candidate có kiểm tra

Đoạn code sau minh họa các điều kiện cơ bản trước khi xóa một file candidate. Nó không thay thế GC coordinator, root revalidation hoặc SecureDirectoryStream trong threat model có attacker sửa thư mục đồng thời.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.Objects;

record ReclaimCandidate(
    Path path,
    Object expectedFileKey,
    long expectedSize
) {}

final class CandidateDeleter {
    static boolean deleteIfUnchanged(
            Path trustedRoot,
            ReclaimCandidate candidate) throws IOException {

        Path root = trustedRoot.toRealPath();
        Path path = candidate.path().toAbsolutePath().normalize();
        if (!path.startsWith(root) || path.equals(root)) {
            throw new IOException("Candidate nằm ngoài storage root");
        }

        rejectSymlinkComponents(root, root.relativize(path));
        BasicFileAttributes attrs = Files.readAttributes(
            path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
        if (!attrs.isRegularFile() || attrs.isSymbolicLink()) {
            throw new IOException("Candidate không phải regular file");
        }
        if (attrs.size() != candidate.expectedSize()
                || candidate.expectedFileKey() == null
                || !Objects.equals(
                    attrs.fileKey(), candidate.expectedFileKey())) {
            throw new IOException("Candidate đã thay đổi");
        }

        // Caller phải giữ GC lock và xác minh lại reachability ngay trước đây.
        Files.delete(path);
        return true;
    }
}
~~~

Đây là ví dụ kiểm tra bổ sung, không chống TOCTOU: pathname có thể bị thay giữa readAttributes và delete. Với thư mục có thể bị attacker sửa, dùng thao tác delete tương đối trên SecureDirectoryStream đã mở và kiểm soát quyền parent. Trong production, trước khi delete cần xác minh candidate vẫn không reachable, không có lease/pin và GC token còn hợp lệ. Nếu bất kỳ kiểm tra nào không thể thực hiện, giữ file lại.

Ví dụ cũng giả định thư mục candidate chỉ do service tin cậy quản lý. rejectSymlinkComponents là kiểm tra pathname nên vẫn có race; với threat model cho phép process khác thay parent directory đồng thời, chỉ dùng nó để phát hiện sai cấu hình và chuyển sang delete tương đối qua directory handle đã pin.

## Xóa generation có shared segment

Khi một generation bị retire, không được xóa toàn bộ thư mục segment mà nó từng tham chiếu. Thực hiện:

1. Đọc manifest của tất cả generation còn được giữ.
2. Tính tập segment ID còn reachable.
3. Đọc manifest generation retire để lấy segment riêng của nó.
4. Chỉ đánh dấu candidate những segment không nằm trong tập reachable.
5. Xác minh backup/rollback retention không còn cần segment.
6. Xóa candidate theo GC plan.
7. Sau cùng mới xóa snapshot/index/manifest của generation retire nếu không còn root nào tham chiếu.

Nếu manifest generation retire là nguồn duy nhất để biết segment nào cần cleanup, giữ manifest cho đến khi GC journal ghi nhận hoàn tất. Không xóa metadata trước khi hoàn tất sweep.

## Retention, backup và legal hold

Retention policy là một phần của root set, không chỉ là cron xóa file cũ. Ví dụ:

- Giữ 3 generation gần nhất.
- Giữ snapshot cuối mỗi ngày trong 30 ngày.
- Giữ backup tuần trong 12 tuần.
- Giữ generation đang phục vụ reader hoặc migration.
- Giữ dữ liệu có legal hold đến khi được giải phóng rõ ràng.

Các mốc này chỉ là ví dụ. Cần phân biệt retention theo thời gian với reachability. Một generation 60 ngày tuổi vẫn phải giữ nếu CURRENT hoặc backup đang tham chiếu; một segment 2 ngày tuổi có thể reclaim nếu đã chứng minh không còn reference và policy cho phép.

Backup ở một volume khác có thể có catalog riêng. Nếu backup chỉ là hard link hoặc reflink đến file nguồn, xóa nguồn có thể có semantics khác tùy filesystem; phải xác minh cách snapshot/clone được triển khai. Không giả định copy-on-write clone, hard link và bản copy độc lập có cùng vòng đời.

## Khi nào GC phải dừng?

GC nên fail closed và giữ file khi:

- CURRENT hoặc manifest không đọc/không xác thực được.
- Root set có thể thay đổi nhưng không lấy được lock/fencing token.
- Không biết reader lease còn sống hay process bị pause.
- Epoch hoặc journal mâu thuẫn.
- Candidate fileKey/size/digest không khớp plan.
- File path có symlink, junction hoặc mount ngoài policy.
- Backup/restore/replication chưa xác nhận xong.
- Có transaction hoặc migration chưa commit.
- FileStore báo lỗi hoặc delete trả lỗi không phân loại được.

Không xóa file chỉ vì GC không đọc được metadata. Không diễn giải missing lease file là reader đã kết thúc nếu lease protocol chưa đảm bảo tính bền vững và fencing.

## Metrics và vận hành

Theo dõi ít nhất:

- Số generation/segment ACTIVE, RETIRED, CANDIDATE và RECLAIMED.
- Tổng byte có thể thu hồi và byte đã xóa.
- Tuổi của candidate lâu nhất.
- Số reader lease đang hoạt động và lease quá hạn.
- Số GC run bị pause, retry hoặc fail.
- Thời gian mark, revalidate, sweep và cleanup.
- Số file bị skip do file identity thay đổi.
- Số byte được giữ do rollback/backup/legal hold.
- Dung lượng trống và tốc độ tăng dữ liệu.

Không chỉ cảnh báo khi disk gần đầy. Nếu GC liên tục bị reader pin hoặc manifest lỗi, dung lượng có thể tăng dần đến khi hết chỗ. Cảnh báo theo candidate age, reclaimable bytes và GC progress giúp phát hiện sớm.

## Kiểm thử crash và race

Các ca kiểm thử quan trọng:

1. Reader pin gen-010, writer publish gen-011; GC không xóa gen-010 khi lease còn hiệu lực.
2. Reader kết thúc; GC sau grace period tính lại reachability và reclaim gen-010.
3. gen-011 vẫn tham chiếu log-087 từ gen-010; GC giữ log-087.
4. Rollback window còn hiệu lực; generation cũ vẫn được giữ.
5. Backup hoặc migration đang pin segment; GC không xóa segment.
6. Crash sau retire nhưng trước GC plan; restart có thể tạo plan mới.
7. Crash sau DELETE_STARTED nhưng trước DELETED; restart xác minh file rồi tiếp tục idempotent.
8. Crash giữa sweep; các file đã xóa không làm hỏng lần chạy lại.
9. Writer publish generation mới trong lúc mark; epoch mismatch khiến GC revalidate/restart.
10. Hai GC process cùng chạy; lock/fencing chỉ cho một process sweep.
11. Lease hết hạn trong khi reader bị pause; fencing ngăn reader cũ tiếp tục dùng dữ liệu đã reclaim.
12. Candidate pathname bị thay bằng symlink hoặc file khác; deleter từ chối.
13. FileKey không có hoặc thay đổi; GC giữ candidate để điều tra.
14. CURRENT hoặc manifest hỏng; GC dừng, không suy đoán orphan.
15. Disk full hoặc permission denied trong cleanup; journal cho phép retry.
16. Windows không cho xóa file đang mở; GC hoãn và thử lại sau khi handle đóng.
17. Network filesystem có lock semantics khác; integration test xác minh hoặc policy tắt GC tự động.

Sau mỗi fault injection, restart process và xác minh mọi generation reachable vẫn đọc được, checksum khớp, CURRENT trỏ đúng generation và GC journal có thể tiếp tục.

## Quy trình thu hồi an toàn

1. **Chụp root set:** đọc CURRENT, manifest, backup, migration, transaction và reader pin.
2. **Tính reachability:** đánh dấu generation, segment và metadata còn được tham chiếu.
3. **Retire:** ghi nhận generation không còn active cùng epoch và manifest digest.
4. **Chờ grace period:** cho reader cũ hoàn tất theo policy.
5. **Fence và khóa:** lấy GC ownership, xác minh writer/reader protocol.
6. **Revalidate:** chụp lại root set, lease và epoch trước sweep.
7. **Giữ publish barrier:** đồng bộ với writer trong lúc revalidate và xóa từng batch để không có reference mới chen vào.
8. **Tạo plan:** ghi candidate ID, file identity, expected metadata và trạng thái.
9. **Sweep từng batch:** xóa qua directory handle an toàn nếu cần, ghi progress bền vững.
10. **Xác minh:** kiểm tra root còn lại và các file shared vẫn tồn tại.
11. **Hoàn tất metadata:** chỉ xóa manifest/index cũ khi không còn dependency.
12. **Theo dõi:** báo cáo reclaimable bytes, skipped files, lease và GC lag.

## Kết luận

Thu hồi generation và segment cũ an toàn là bài toán reachability và đồng bộ vòng đời reader, không phải bài toán xóa file theo tuổi. Hãy coi CURRENT, rollback, backup, migration, transaction và reader lease là các root; đánh dấu toàn bộ dependency trước khi tạo candidate. Tách retire khỏi reclaim, dùng grace period cùng lock/epoch/fencing có thể kiểm chứng, và ghi GC journal để sweep tiếp tục idempotent sau crash. Nếu manifest, lease, file identity hoặc quyền sở hữu không rõ ràng, giữ file và dừng GC. Chỉ xóa khi candidate vẫn không reachable ngay trước thao tác delete và mọi reader/writer có thể sử dụng nó đã được fence hoặc xác nhận kết thúc.
