# Xác định tệp còn được người đọc, chỉ mục hoặc bản sao lưu tham chiếu

Một tệp không còn được đường dẫn CURRENT trỏ trực tiếp tới chưa chắc đã có thể xóa. Reader có thể vẫn đang dùng generation cũ; index có thể lưu offset trỏ vào segment; backup có thể tham chiếu blob dùng chung; transaction đang prepare có thể chưa công bố manifest; một tiến trình restore có thể đang đọc snapshot. Nếu cleanup chỉ nhìn tên file, tuổi file hoặc thư mục hiện hành, nó có thể xóa dữ liệu vẫn còn cần thiết.

Để dọn dẹp an toàn, cần mô hình hóa quan hệ tham chiếu giữa manifest, generation, segment, blob, index, reader và backup. Các đối tượng còn sống bắt đầu từ những root được bảo vệ; mọi tệp có thể đi tới từ các root đó đều phải được giữ lại. Chỉ những artifact được chứng minh không còn reachable, không còn lease hoạt động và đã qua grace period mới đủ điều kiện thu hồi.

Bài học này trình bày cách xác định tệp còn được tham chiếu trong hệ thống lưu trữ bền vững bằng tệp trong Java. Trọng tâm là reference graph, reader pin/lease, index và backup roots, phối hợp publisher với garbage collector, xử lý lease stale, cleanup có thể chạy lại sau crash và kiểm thử để chứng minh không xóa nhầm dữ liệu.

## 1. Vì sao không thể xóa chỉ dựa trên CURRENT?

Giả sử CURRENT vừa được chuyển từ generation 40 sang generation 41:

~~~text
CURRENT -> generation-41

generation-40:
  accounts/A -> blob-A
  accounts/B -> blob-B

generation-41:
  accounts/A -> blob-C
  accounts/B -> blob-B
~~~

Generation 40 không còn là generation hiện hành, nhưng:

- Một reader bắt đầu trước khi CURRENT đổi có thể vẫn đang đọc generation 40.
- Một index đang hoạt động có thể chứa offset vào segment thuộc generation 40.
- Một backup có thể lưu manifest generation 40.
- Một snapshot phục vụ restore có thể chưa hoàn tất.

Nếu xóa generation 40 hoặc blob-A ngay sau khi đổi CURRENT, các consumer đó có thể hỏng giữa chừng. Việc không còn được CURRENT tham chiếu chỉ loại bỏ một root; nó không chứng minh mọi đường tham chiếu khác đã biến mất.

## 2. Phân biệt file, artifact và đối tượng logic

Một đường dẫn vật lý có thể đại diện cho nhiều vai trò:

| Đối tượng | Ví dụ | Quan hệ tham chiếu |
|---|---|---|
| Pointer | CURRENT | Trỏ tới manifest hiện hành |
| Manifest | generations/gen-41/manifest.json | Trỏ tới segment, blob và index |
| Segment | segments/seg-008.log | Chứa record hoặc tham chiếu blob |
| Blob | blobs/ab/abcdef... | Chứa nội dung bất biến |
| Index | indexes/index-41.bin | Trỏ tới generation/segment và offset |
| Reader lease | leases/reader-123 | Pin generation đang được đọc |
| Backup manifest | backups/backup-2026-12-09.json | Giữ generation và artifact cần restore |
| Transaction record | transactions/tx-9.json | Giữ candidate đang prepare hoặc commit |

Cleanup phải làm việc trên đối tượng logic và quan hệ tham chiếu. Một file chỉ là vật chứa bytes; điều quyết định có thể xóa hay không là còn root nào cần nó.

## 3. Reference graph và reachability

Có thể biểu diễn kho dữ liệu như một đồ thị có hướng:

~~~text
                         CURRENT
                            |
                            v
                    Manifest gen-41
                      /     |     \
                     v      v      v
                  Index   Segment  Blob-C
                    |        |
                    v        v
                 Segment  Blob-B

Reader lease gen-40 ----> Manifest gen-40
Backup manifest --------> Manifest gen-40
Transaction PREPARED ---> Candidate gen-42
~~~

Một artifact còn sống nếu có đường đi từ ít nhất một root hợp lệ tới artifact đó. Root là điểm bắt đầu có ý nghĩa vận hành, chẳng hạn:

- CURRENT hiện hành.
- Generation được reader pin.
- Backup đã commit và còn trong retention.
- Transaction đang hoạt động hoặc candidate cần recovery.
- Index đang được reader sử dụng.
- Snapshot/replication/export đang chạy.
- Restore job đã đăng ký nguồn dữ liệu.

Garbage collection (GC) đánh dấu tất cả node reachable từ các root rồi chỉ thu hồi node không được đánh dấu, sau khi xử lý các điều kiện đồng bộ và grace period.

## 4. Xác định root có thẩm quyền

Root phải đến từ metadata có giao thức cập nhật rõ ràng. Không suy ra root chỉ từ việc thư mục tồn tại.

| Root | Bằng chứng cần có | Khi được bỏ root |
|---|---|---|
| CURRENT | Pointer hợp lệ, manifest digest khớp | Sau khi pointer mới được công bố và xác minh |
| Reader | Lease/pin còn hiệu lực | Reader kết thúc và lease được thu hồi an toàn |
| Index | Index manifest đang active hoặc được pin | Index mới được publish và reader cũ kết thúc |
| Backup | Backup catalog/manifest đã commit | Hết retention và không có restore/hold |
| Transaction | Journal state chưa terminal hoặc recovery đang cần | COMMITTED/ABORTED đã xác minh và cleanup được phép |
| Replication/export | Job hoặc checkpoint còn hoạt động | Đích đã xác minh và job hoàn tất |

Nếu không có một catalog đáng tin để xác định root, hãy dừng cleanup tự động hoặc chỉ dọn vùng staging có ownership chắc chắn. Đoán root có thể biến GC thành thao tác xóa dữ liệu hợp lệ.

## 5. Manifest phải mô tả đầy đủ tham chiếu

Manifest nên liệt kê mọi artifact cần để đọc generation:

~~~json
{
  "manifestVersion": 1,
  "generation": "gen-41",
  "parentGeneration": "gen-40",
  "segments": [
    {
      "path": "segments/seg-008.log",
      "sha256": "..."
    }
  ],
  "blobs": [
    {
      "id": "ab/abcdef...",
      "size": 4096,
      "sha256": "abcdef..."
    }
  ],
  "index": {
    "path": "indexes/index-41.bin",
    "generation": "gen-41",
    "sha256": "..."
  }
}
~~~

Reader không nên tự liệt kê thư mục rồi đoán file nào thuộc generation. Nó chỉ đọc các artifact được manifest xác nhận. GC cũng đi theo danh sách này để đánh dấu reachability.

Manifest cần version, checksum, giới hạn số entry và quy tắc path. Nếu một artifact có thể tham chiếu artifact khác, schema phải thể hiện cạnh đó rõ ràng.

## 6. Blob dùng chung giữa nhiều generation

Với content-addressed storage, nhiều manifest có thể cùng trỏ tới một blob:

~~~text
gen-40 manifest ----+
                    +----> blob-B
gen-41 manifest ----+
                    |
backup manifest ----+
~~~

Blob-B chỉ được xóa khi không còn generation, backup, transaction, index hoặc reader nào cần nó. Không xóa blob theo thư mục generation sở hữu nó trước đây, vì blob có thể đã được dùng chung.

Tên blob thường là digest của nội dung. Khi GC đánh dấu, cần xác minh ID và path theo format; không nhận path tùy ý từ manifest mà chưa kiểm tra nó nằm trong root dữ liệu.

## 7. Reader phải pin generation trước khi sử dụng

Một reader thường làm:

1. Đọc CURRENT.
2. Mở manifest.
3. Đọc segment và blob.

Nếu GC chạy giữa bước 1 và bước 3, generation cũ có thể bị xóa trước khi reader kịp mở file. Vì vậy, reader cần đăng ký pin một cách phối hợp với GC.

Quy tắc là: đăng ký pin trước khi GC có thể kết luận generation không còn root. Reader giữ pin trong suốt thời gian sử dụng snapshot, sau đó mới giải phóng.

~~~text
Reader                         GC
------                         --
Acquire coordination lock
Read CURRENT
Create and lock lease
Release coordination lock
Use generation
                               Acquire coordination lock
                               Enumerate active leases
                               Mark pinned generations
                               Sweep unmarked artifacts
                               Release coordination lock
Release reader lease
~~~

Nếu reader đọc CURRENT trước rồi mới đăng ký lease mà không có khóa phối hợp, có một khoảng race: GC có thể xóa generation ở giữa hai thao tác.

## 8. Reader lease cần chứa thông tin gì?

Lease nên ghi metadata đủ để GC biết nó pin đối tượng nào:

~~~json
{
  "leaseVersion": 1,
  "leaseId": "reader-7c2",
  "processId": "pid-8421",
  "generation": "gen-40",
  "manifestSha256": "...",
  "createdAt": "2026-12-09T04:00:00Z",
  "heartbeatAt": "2026-12-09T04:02:00Z"
}
~~~

Các trường:

- leaseId: định danh duy nhất của lần đọc.
- processId hoặc instanceId: hỗ trợ chẩn đoán.
- generation: snapshot đang được pin.
- manifest digest: xác định chính xác nội dung generation.
- createdAt và heartbeatAt: hỗ trợ giám sát lease.
- leaseVersion: version metadata.

Không ghi secret hoặc dữ liệu nghiệp vụ vào lease. File lease chỉ là metadata điều phối, không thay thế manifest hoặc checksum của dữ liệu.

## 9. FileLock cho lease dài hạn

Một cách triển khai trên filesystem là tạo một file lease riêng và giữ FileLock trên file đó trong suốt thời gian reader dùng generation. GC thử lấy lock:

- Nếu không lấy được lock, lease đang được process hợp tác giữ; coi generation là pinned.
- Nếu lấy được lock, không có holder còn giữ lock theo protocol; GC có thể xác minh lease stale.

Ví dụ phần reader:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class ReaderLease implements AutoCloseable {
    private final FileChannel channel;
    private final FileLock lock;

    private ReaderLease(FileChannel channel, FileLock lock) {
        this.channel = channel;
        this.lock = lock;
    }

    static ReaderLease acquire(Path leasePath) throws IOException {
        FileChannel channel = FileChannel.open(
                leasePath,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
        try {
            FileLock lock = channel.lock();
            return new ReaderLease(channel, lock);
        } catch (IOException | RuntimeException failure) {
            channel.close();
            throw failure;
        }
    }

    @Override
    public void close() throws IOException {
        try {
            lock.release();
        } finally {
            channel.close();
        }
    }
}
~~~

Đây là phần giữ lock, chưa phải toàn bộ giao thức. Reader phải tạo lease và ghi metadata dưới coordination lock trước khi sử dụng generation; file lease phải được tạo với tên duy nhất. Khi close, reader giải phóng lock rồi đóng channel; sau đó GC mới có thể thu hồi file lease stale theo quy trình.

FileLock có tính phụ thuộc provider và filesystem. Trong cùng JVM, một lần tryLock chồng lấn có thể ném OverlappingFileLockException thay vì trả null; GC phải coi trường hợp này là lease đang hoạt động. Mọi process phải tuân thủ cùng protocol. Advisory lock không chặn một chương trình tùy ý sửa hoặc xóa file. Với network filesystem hoặc provider không bảo đảm lock liên tiến trình, dùng coordinator khác hoặc giữ generation theo retention bảo thủ; không giả định FileLock hoạt động giống nhau trên mọi mount.

Ví dụ GC kiểm tra một lease:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.channels.OverlappingFileLockException;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static boolean isLeaseActive(Path leasePath) throws IOException {
    try (FileChannel channel = FileChannel.open(
            leasePath,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        try {
            FileLock probe = channel.tryLock();
            if (probe == null) {
                return true;
            }
            probe.release();
            return false;
        } catch (OverlappingFileLockException activeInThisJvm) {
            return true;
        }
    }
}
~~~

GC phải giữ coordination lock trong lúc kiểm tra lease và quyết định có thể bỏ root hay không. Nếu tryLock ném IOException hoặc provider không cho xác minh, xem lease là UNKNOWN và giữ generation. Khi lock probe thành công, lease không còn holder theo protocol; chỉ xóa lease metadata sau khi đã xác minh transaction/reader không còn hoạt động. Tên lease phải duy nhất và không được tái sử dụng.

## 10. Coordination lock giữa reader và GC

Reader lease chỉ an toàn nếu quá trình tạo lease được phối hợp với GC. Có thể dùng một stable coordination lock:

1. Reader lấy coordination lock.
2. Reader đọc CURRENT và xác minh pointer/manifest.
3. Reader tạo lease file duy nhất, ghi generation và digest, force metadata cần thiết.
4. Reader lấy lease lock.
5. Reader nhả coordination lock.
6. Reader sử dụng generation.
7. Khi xong, reader nhả lease lock và đóng channel.

GC:

1. Lấy cùng coordination lock.
2. Liệt kê lease file đã đăng ký.
3. Thử lấy từng lease lock.
4. Lease đang bị giữ được xem là active root.
5. Lease stale được xác minh và xử lý theo policy.
6. Đánh dấu graph từ tất cả roots.
7. Sweep trong khi vẫn giữ quyền loại trừ các thay đổi root hoặc xác minh lại trước từng batch.

Coordination lock phải có đường dẫn ổn định, không được rename hoặc xóa trong lúc process có thể giữ nó. Nếu dùng FileLock, cần local mutex trong JVM để tránh các thread cùng lấy overlapping lock.

## 11. Reader pin khi dùng memory-mapped file

MappedByteBuffer có vòng đời khác FileChannel. Đóng channel không unmap mapping ngay; buffer có thể tiếp tục giữ vùng file-backed memory cho tới khi không còn reachable và GC xử lý.

Nếu reader dùng memory mapping:

- Giữ reader lease trong suốt thời gian mapping có thể được truy cập.
- Không giải phóng lease chỉ vì request đã trả response nếu buffer còn được giữ trong cache hoặc view.
- Không truncate generation cũ khi mapping còn sống.
- Không giả định gán null sẽ unmap ngay trong Java 21.
- Nếu không thể xác định mapping đã kết thúc, giữ generation hoặc dùng FileChannel read/write cho luồng cần cleanup xác định.

Lease là cam kết ở tầng ứng dụng. Nó chỉ đúng khi mọi buffer/view đều nằm trong phạm vi lifetime được lease bảo vệ.

## 12. Index có thể giữ tham chiếu tới dữ liệu gốc

Index thường không chứa payload mà chứa khóa, offset, segment ID hoặc blob ID:

~~~text
index-41:
  account-A -> segment-8, offset 1200
  account-B -> segment-8, offset 9400
~~~

Nếu index-41 còn được reader sử dụng, segment-8 phải còn tồn tại. Nếu index được rebuild từ generation mới, index cũ có thể được bỏ sau khi reader pin của nó kết thúc.

Index manifest nên ghi:

- Generation dữ liệu mà index được xây từ đó.
- Segment/blob IDs được tham chiếu.
- Index schema version.
- Checksum.
- Trạng thái BUILDING, PUBLISHED hoặc RETIRED.

Không dùng index của generation 41 để truy cập generation 42 chỉ vì tên khóa giống nhau. Index và data snapshot phải cùng generation hoặc có mapping tương thích được xác minh.

## 13. Index rebuildable không có nghĩa dữ liệu gốc có thể xóa

Nếu index có thể tái tạo, GC có thể xóa index cũ khi không còn reader dùng nó. Nhưng các segment mà index trỏ tới vẫn cần giữ nếu:

- Reader cũ đang dùng index đó.
- Backup cần segment.
- Một generation được giữ để rollback.
- Recovery hoặc audit cần lịch sử.

Nếu index là artifact dẫn xuất và không còn root, có thể bỏ index trước. Việc xóa index không tự động làm các segment trở thành rác nếu có root khác tham chiếu chúng.

## 14. Backup là một root độc lập

Backup manifest phải giữ các artifact cần thiết để restore:

~~~text
backup-2026-12-09
  -> manifest gen-40
       -> segment-8
       -> blob-A
       -> blob-B
       -> index metadata (nếu cần)
~~~

Backup đã hoàn tất và còn trong retention là root, kể cả khi CURRENT đã chuyển qua nhiều generation mới. GC phải đọc backup catalog/manifest và đánh dấu mọi artifact cần restore.

Backup chỉ là root sau khi được công bố là complete. Một backup đang chạy cần transaction/lease riêng để pin source generation từ lúc bắt đầu đọc tới khi backup manifest được commit.

## 15. Quy trình backup an toàn với GC

Backup nên:

1. Lấy coordination lock.
2. Đọc CURRENT và xác minh manifest.
3. Tạo backup lease pin generation cùng manifest digest.
4. Nhả coordination lock.
5. Sao chép segment/blob hoặc tạo snapshot theo cơ chế hỗ trợ.
6. Xác minh checksum, kích thước và danh sách tham chiếu.
7. Ghi backup manifest vào staging.
8. Force và công bố backup manifest.
9. Đánh dấu backup COMPLETE trong catalog.
10. Giải phóng source lease sau khi backup hoàn chỉnh.

Nếu backup thất bại giữa chừng, lease phải được giữ cho tới khi job được xác định abort và artifact staging được xử lý. Không để GC xóa source chỉ vì backup file đã được tạo một phần.

Backup ở storage khác vẫn là root logic trong catalog backup. Nếu backup tự chứa toàn bộ bytes, source lease chỉ cần tồn tại trong lúc copy và xác minh; sau khi backup COMPLETE, GC ở volume nguồn không cần giữ các source blob chỉ vì bản backup ngoài volume còn retention. Nếu backup dùng chung content-addressed blob hoặc tham chiếu trực tiếp tới file nguồn, các blob/file đó vẫn là root cho tới khi backup hết retention hoặc được chuyển sang bản sao tự chứa. Catalog phải ghi rõ backup là self-contained hay shared-reference để GC chọn đúng.

## 16. Backup retention và legal hold

Một backup có thể hết hạn theo lịch nhưng vẫn cần được giữ do:

- Legal hold hoặc yêu cầu audit.
- Restore incident đang mở.
- Bản backup được chọn làm mốc kiểm thử.
- Replication chưa xác nhận.
- Quy trình đối soát sau rollback.

Catalog nên có trạng thái RETAINED, EXPIRED, HELD, RESTORING và DELETING. GC chỉ bỏ backup root khi policy cho phép và không có hold hoặc restore lease.

Không suy ra backup đã hết hạn chỉ từ tên file hoặc timestamp. Quyết định phải dựa trên metadata catalog có thẩm quyền.

## 17. Transaction đang prepare cũng là root

Writer có thể đã ghi một số blob nhưng chưa công bố manifest. Những blob đó chưa được CURRENT tham chiếu, nhưng transaction vẫn cần chúng để tiếp tục commit hoặc recovery.

Transaction root có thể gồm:

- Transaction ID.
- Candidate generation.
- Staged manifest.
- Blob IDs đã ghi.
- Commit intent.
- Checkpoint và journal range.

GC phải đọc transaction journal hoặc registry để giữ artifact của transaction chưa terminal. Chỉ sau khi transaction được xác nhận COMMITTED, ABORTED hoặc bị recovery quyết định dứt khoát mới bỏ root.

Không cleanup staging dựa trên tuổi file. Một compaction có thể chạy nhiều giờ và file tạm cũ vẫn đang được ghi.

## 18. Mark-and-sweep cho kho dữ liệu

Thuật toán tổng quát:

~~~text
1. Acquire GC coordination lock
2. Collect authoritative roots
3. Mark every artifact reachable from roots
4. Record mark epoch and candidate set
5. Verify roots have not changed
6. Sweep only unmarked, eligible artifacts
7. Persist GC result
8. Release lock
~~~

Mark duyệt manifest, index, backup và transaction metadata theo đồ thị. Sweep chỉ xóa artifact thuộc namespace GC quản lý, không xóa file lạ hoặc file chưa nhận diện.

Với kho lớn, mark set có thể được lưu ngoài heap hoặc theo partition. Dù dùng Bloom filter để tối ưu, quyết định xóa cuối cùng cần tránh false negative; Bloom filter có false positive thì chỉ giữ thừa, nhưng false negative có thể xóa nhầm dữ liệu.

## 19. Vì sao cần hai pha hoặc grace period?

Một lần mark có thể chụp trạng thái trong khi root thay đổi. Ví dụ, backup mới được tạo sau khi GC đọc backup catalog nhưng trước khi GC xóa blob. Nếu không có coordination, blob mới được backup tham chiếu có thể bị xóa.

Các biện pháp:

- Khóa coordination trong lúc thu thập roots và sweep.
- Hoặc mark theo epoch, sau đó kiểm tra lại roots dưới lock trước khi xóa.
- Hoặc đưa artifact unmarked vào quarantine trước, chờ grace period rồi mới xóa.
- Mọi thao tác tạo root mới phải đăng ký root trước khi đọc hoặc tham chiếu artifact.

Grace period bảo vệ trước các thay đổi vừa xảy ra và các reader chưa được quan sát do protocol lỗi thời. Nó không thay thế việc đồng bộ root; chỉ chờ lâu không sửa được race condition nếu reader có thể đăng ký pin sau khi GC đã xóa file.

## 20. Hai vòng GC và quarantine

Một policy thận trọng có thể dùng hai vòng:

~~~text
GC cycle N:
  artifact unmarked
       |
       v
  move to quarantine / record candidate
       |
       v
  wait grace period
       |
       v
GC cycle N+1:
  re-read all roots
  verify still unreferenced
       |
       v
  delete
~~~

Quarantine có thể là trạng thái metadata hoặc thư mục riêng trên cùng filesystem. Nếu rename vào quarantine, thao tác đó cũng cần phối hợp với reader/publisher và không được làm mất khả năng recovery.

Nếu file đang được tham chiếu trở lại trước khi xóa, phải khôi phục trạng thái hoặc giữ lại. Với immutable content-addressed blob, có thể bỏ candidate khỏi quarantine và tiếp tục dùng nếu path/digest còn hợp lệ.

## 21. Tránh race giữa publisher và GC

Publisher và GC cùng thay đổi reference graph. Giao thức cần quy định:

- Publisher ghi artifact trước khi manifest tham chiếu.
- Publisher đăng ký transaction root dưới coordination lock hoặc cập nhật root version theo protocol trước khi tạo artifact.
- Publisher force và xác minh artifact trước khi publish.
- CURRENT/manifest được công bố theo commit protocol.
- GC nhìn thấy transaction root cho tới khi commit/abort terminal.
- GC không xóa artifact đang được transaction chuẩn bị.

Một global coordination lock đơn giản giúp dễ chứng minh correctness nhưng có thể giảm concurrency. Có thể rút ngắn critical section bằng cách mark ngoài lock, sau đó lấy lock và xác minh lại toàn bộ root set/candidate trước khi sweep. Cần dùng epoch hoặc version để phát hiện thay đổi trong thời gian mark.

Quy tắc này áp dụng cho mọi loại root: reader lease, backup, restore, replication/export job, index đang publish và transaction. Nếu một thành phần tạo root mà không đi qua coordination gate hoặc không tăng root version có thể xác minh, GC không thể biết một tham chiếu mới vừa xuất hiện. Trong trường hợp đó, không được sweep candidate dựa trên root snapshot cũ.

## 22. Đếm tham chiếu hay mark-and-sweep?

Hai cách thường dùng:

| Cách | Ưu điểm | Rủi ro |
|---|---|---|
| Reference counting | Có thể biết số tham chiếu nhanh | Counter lệch sau crash hoặc cập nhật không cùng transaction |
| Mark-and-sweep | Tính lại từ root và manifest; không phụ thuộc counter tích lũy | Cần scan metadata và có thể tốn thời gian |
| Hybrid | Counter hỗ trợ tối ưu, mark xác minh định kỳ | Cần giữ thuật toán reconciliation |

Nếu dùng reference count, tăng/giảm counter phải cùng transaction với việc công bố/xóa manifest. Nếu process crash giữa hai thao tác, count có thể sai. Không xóa blob chỉ vì counter bằng 0 nếu counter chưa được đối chiếu với root graph.

Mark-and-sweep thường dễ kiểm chứng hơn cho kho file có manifest bất biến. Reference count có thể dùng để tối ưu, còn mark định kỳ làm nguồn xác minh.

## 23. Java: kiểm tra path nằm trong root quản lý

GC chỉ được xóa artifact trong thư mục do ứng dụng quản lý. Path từ manifest cần được kiểm tra trước khi resolve:

~~~java
import java.io.IOException;
import java.nio.file.Path;

static Path resolveManagedPath(
        Path storageRoot, String relativePath) throws IOException {

    Path root = storageRoot.toAbsolutePath().normalize();
    Path relative = Path.of(relativePath);

    if (relative.isAbsolute()) {
        throw new IOException("Manifest path không được absolute");
    }

    Path resolved = root.resolve(relative).normalize();
    if (!resolved.startsWith(root) || resolved.equals(root)) {
        throw new IOException("Path thoát khỏi storage root");
    }
    return resolved;
}
~~~

Kiểm tra normalize/startsWith chưa xử lý hết symbolic link hoặc TOCTOU. Với storage có rủi ro path bị sửa, giới hạn quyền ghi thư mục, từ chối symlink theo policy và kiểm tra file identity trước khi xóa. Không dùng path do người dùng cung cấp trực tiếp trong GC.

## 24. Java: xóa artifact theo cách idempotent

Sau khi đã chứng minh artifact không còn reachable và đủ điều kiện xóa:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

static boolean deleteIfPresent(Path managedFile)
        throws IOException {
    return Files.deleteIfExists(managedFile);
}
~~~

deleteIfExists giúp thao tác có thể chạy lại nếu file đã bị xóa trong lần trước. Nhưng nó không tự xác minh ownership, reachability hoặc loại file. Các kiểm tra đó phải xảy ra trước khi gọi.

Nếu xóa một generation directory, cần xử lý nội dung theo thứ tự và ghi tiến trình cleanup để recovery tiếp tục sau crash. Không xóa thư mục chỉ vì tên generation nhỏ hơn CURRENT.

## 25. Xóa theo manifest và thứ tự dependency

Với một generation không còn root:

1. Đánh dấu generation là RETIRED trong GC metadata.
2. Xác minh không có reader lease, backup, index hoặc transaction tham chiếu.
3. Xác minh manifest không còn root.
4. Xóa index riêng của generation nếu nó không được root khác dùng.
5. Xóa segment riêng nếu không được manifest khác dùng.
6. Xóa blob chỉ sau khi mark toàn bộ root graph.
7. Xóa manifest/generation directory cuối cùng.
8. Ghi GC completion record.

Với blob dùng chung, không xóa theo thứ tự thư mục generation. Blob chỉ được xử lý trong sweep toàn kho sau khi mark mọi manifest.

Nếu process dừng giữa bước 4 và 7, lần chạy sau đọc GC metadata và tiếp tục. Mỗi thao tác delete phải idempotent.

## 26. Xử lý lease stale

Lease file còn tồn tại không đồng nghĩa reader còn sống. Process có thể crash và để lại file lease. Ngược lại, timestamp heartbeat cũ không đủ chứng minh process đã chết: process có thể bị pause, máy có thể mất tải hoặc heartbeat bị trễ.

Các lựa chọn:

- FileLock giữ trong suốt reader lifetime; GC thử lock để kiểm tra holder.
- Lease có heartbeat và fencing token, với timeout được chọn theo giới hạn pause/clock của môi trường.
- Coordinator trung tâm quản lý lease và session.
- Giữ generation lâu hơn nếu không thể xác định chắc lease đã chết.

Không xóa lease chỉ vì heartbeat cũ hơn một ngưỡng tùy ý nếu reader vẫn có thể đang dùng dữ liệu.

## 27. Fencing token cho lease có timeout

Nếu dùng lease timeout, mỗi lần cấp lease cần có token tăng đơn điệu hoặc epoch. Reader phải kiểm tra token khi thực hiện thao tác có thể gây ảnh hưởng tới storage; một reader cũ thức dậy sau timeout không được phép tiếp tục publish hoặc ghi.

Ví dụ metadata:

~~~json
{
  "leaseId": "reader-7c2",
  "generation": "gen-40",
  "fencingToken": 8821,
  "expiresAt": "2026-12-09T04:10:00Z"
}
~~~

Fencing token giúp phát hiện holder cũ trong các protocol có điểm kiểm tra token. Nó không tự ngăn một reader chỉ đọc file cũ tiếp tục chạy. Với reader lease dùng để bảo vệ file khỏi GC, cần cơ chế xác nhận liveness đủ mạnh hoặc grace/retention bảo thủ.

## 28. Reader đang chạy lâu

Một truy vấn hoặc export có thể giữ snapshot nhiều giờ. Có thể:

- Giới hạn thời gian tối đa của reader.
- Gia hạn lease theo heartbeat.
- Pin generation cho tới khi stream/response đóng.
- Chuyển reader sang snapshot mới tại boundary an toàn nếu nghiệp vụ cho phép.
- Giữ generation cũ theo retention tối đa.

Không tự động hết hạn lease khi reader vẫn đang stream dữ liệu. Nếu cần hủy reader, phải có cancellation protocol và xác minh nó đã ngừng truy cập file trước khi bỏ pin.

## 29. Backup restore cũng cần pin

Restore có thể chạy lâu và đọc backup ngoài đường request thông thường. Trước khi bắt đầu:

1. Đánh dấu backup là RESTORING hoặc tạo restore lease.
2. Pin backup manifest và mọi blob/segment được tham chiếu.
3. Kiểm tra checksum và key availability.
4. Restore vào root riêng.
5. Xác minh generation hoàn chỉnh.
6. Công bố root mới theo protocol.
7. Giải phóng restore lease.

Nếu restore thất bại, giữ source backup theo retention. Cleanup không được xóa artifact chỉ vì backup đã chuyển sang trạng thái đang restore hoặc file đã được copy một phần.

## 30. Replication và export

Một replication job có thể giữ source generation cho tới khi đích xác nhận đã nhận và xác minh đầy đủ. Export job có thể đọc segment trong thời gian dài để tạo archive.

Đăng ký job root trước khi đọc:

- Source generation và manifest digest.
- Destination ID.
- Checkpoint/sequence đã truyền.
- Trạng thái RUNNING, VERIFIED hoặc FAILED.
- Thời điểm và owner.

Chỉ giải phóng root khi destination xác nhận đủ artifact và checkpoint. Nếu job resume sau restart, root phải được phục hồi từ journal hoặc catalog.

## 31. GC theo epoch

Để tránh giữ global lock trong suốt một lần scan lớn, có thể dùng GC epoch:

1. Dưới coordination lock, tạo epoch E và snapshot root version.
2. Nhả lock, scan graph và ghi mark set cho E.
3. Lấy lại coordination lock.
4. Kiểm tra root version chưa thay đổi hoặc re-mark phần thay đổi.
5. Xác minh candidate không được root mới tham chiếu.
6. Chuyển candidate sang quarantine.
7. Ghi epoch hoàn tất.
8. Xóa quarantine sau grace period và vòng xác minh kế tiếp.

Mọi thao tác tạo root hoặc publish generation phải tăng root version hoặc ghi metadata mà GC có thể phát hiện. Nếu không có version đáng tin, GC phải quét lại toàn bộ roots dưới lock trước khi xóa.

## 32. GC crash recovery

GC cũng có thể dừng giữa chừng. Lưu metadata theo từng batch:

~~~json
{
  "gcRunId": "gc-2026-12-09-03",
  "epoch": 120,
  "phase": "QUARANTINE",
  "rootVersion": 991,
  "lastProcessedArtifact": "blobs/ab/abcdef...",
  "candidateCount": 420,
  "deletedCount": 0
}
~~~

Các phase:

- SCAN: thu thập roots và mark graph.
- VERIFY: kiểm tra candidate và root version.
- QUARANTINE: chuyển artifact sang trạng thái chờ xóa.
- DELETE: xóa artifact đã qua grace period.
- COMPLETE: ghi nhận kết quả.

Khi restart, không tiếp tục xóa chỉ dựa trên candidate list cũ. Đọc lại roots, xác minh epoch/version và bỏ khỏi danh sách mọi artifact đã được tham chiếu trở lại. Nếu không thể xác minh, giữ artifact.

## 33. Không dùng timestamp làm bằng chứng duy nhất

Các quy tắc như “xóa mọi file cũ hơn 7 ngày” không đủ an toàn:

- Backup có thể còn được retention giữ.
- Reader có thể giữ snapshot lâu hơn 7 ngày.
- Transaction prepare có thể bị pause.
- Timestamp có thể bị chỉnh hoặc khác giữa process.
- File mới có thể chứa tham chiếu tới blob cũ.

Timestamp chỉ nên là điều kiện phụ sau khi đã chứng minh không còn reference và lease. Dựa trên manifest, transaction state, backup catalog và reader pin làm nguồn quyết định.

## 34. Retention policy

Retention xác định root nào còn được giữ và trong bao lâu:

| Artifact | Chính sách ví dụ |
|---|---|
| CURRENT generation | Luôn giữ |
| Previous generations | Giữ tối thiểu N generation hoặc T ngày |
| Reader-pinned generation | Giữ tới khi lease kết thúc |
| Backup | Giữ theo lịch và legal hold |
| Transaction PREPARED/COMMITTING | Giữ tới recovery quyết định |
| Index cũ | Giữ tới khi reader cũ kết thúc hoặc rebuild hoàn tất |
| Quarantine | Giữ qua grace period và ít nhất một vòng GC xác minh |
| Orphan staging | Chỉ xóa sau khi transaction owner được xác minh terminal |

Retention phải có giới hạn để capacity không tăng vô hạn. Khi volume gần đầy, không bỏ qua reader pin hoặc backup hold; hãy giảm admission, mở rộng capacity hoặc thực hiện runbook retention đã được phê duyệt.

## 35. Quyền truy cập và bảo vệ path

GC có quyền xóa dữ liệu nên cần giới hạn:

- Chỉ thao tác trong root được cấu hình.
- Từ chối absolute path và path traversal.
- Không theo symbolic link ra ngoài root.
- Kiểm tra loại file và file identity trước khi xóa.
- Dùng thư mục riêng cho staging, lease, quarantine và blob.
- Không nhận lệnh xóa trực tiếp từ dữ liệu manifest chưa xác minh.
- Ghi audit cho mỗi batch xóa.

Một process khác có thể thay file giữa lúc kiểm tra và delete (TOCTOU). Giảm rủi ro bằng quyền thư mục, immutable naming, coordination lock và API thao tác file an toàn theo nền tảng. Không tuyên bố normalize path đơn thuần loại bỏ mọi symlink race.

## 36. Quan sát hoạt động cleanup

Metric nên bao gồm:

| Metric | Ý nghĩa |
|---|---|
| gc_marked_artifacts | Số artifact reachable |
| gc_candidate_artifacts | Số artifact không được mark |
| gc_quarantined_artifacts | Số artifact trong quarantine |
| gc_deleted_artifacts | Số artifact đã xóa |
| gc_bytes_reclaimed | Byte được thu hồi |
| gc_duration | Thời gian một GC run |
| active_reader_leases | Số reader pin đang hoạt động |
| stale_reader_leases | Số lease đã xác minh stale |
| pinned_generations | Số generation đang được pin |
| backup_roots | Số backup còn giữ |
| transaction_roots | Số transaction chưa terminal |
| gc_revalidation_failures | Số candidate bị loại khi revalidate |
| orphan_bytes | Dung lượng staging/orphan đã phân loại |

Log cần có gcRunId, epoch, rootVersion, artifact ID, lý do giữ/xóa và kết quả. Tránh log nội dung payload hoặc secret. Có thể lấy mẫu log cho artifact hợp lệ nhưng phải ghi đầy đủ mọi lỗi và quyết định xóa bất thường.

## 37. Kiểm thử reference graph

Các test nên có:

- Generation hiện hành giữ toàn bộ blob được manifest tham chiếu.
- Generation cũ được reader pin vẫn được giữ sau khi CURRENT đổi.
- Reader đăng ký pin đồng thời với GC không bị mất race.
- Index cũ đang được reader dùng giữ segment liên quan.
- Index đã retired và không còn reader có thể được cleanup.
- Backup còn retention giữ generation/blob cũ.
- Backup đang chạy giữ source trước khi copy hoàn tất.
- Restore lease giữ backup artifact trong suốt restore.
- Transaction PREPARED giữ candidate blob.
- Transaction ABORTED đã xác minh cho phép cleanup candidate.
- Blob dùng chung giữa hai generation không bị xóa khi một generation hết retention.
- Lease stale được xác định bằng lock/coordinator protocol.
- GC chạy hai lần cho kết quả idempotent.
- Crash giữa quarantine và delete có thể recovery.
- Root mới xuất hiện giữa mark và sweep được phát hiện.
- Manifest chứa path traversal hoặc symlink bị từ chối.
- GC không xóa file ngoài storage root.
- Reader memory-mapped giữ pin cho tới khi mapping không còn được sử dụng.

Test concurrency nên dùng nhiều thread và nhiều process nếu môi trường hỗ trợ. Một test tuần tự không chứng minh coordination lock ngăn được race.

## 38. Quy trình cleanup đề xuất

Một lần GC an toàn có thể thực hiện:

1. Lấy stable coordination lock hoặc bắt đầu một GC epoch có root version.
2. Đọc và xác minh CURRENT.
3. Thu thập reader leases, index manifests, backup catalog, transaction journal và restore/replication jobs.
4. Xác minh từng root và các digest liên quan.
5. Duyệt reference graph và đánh dấu manifest, segment, blob, index cần giữ.
6. Tạo candidate set cho artifact chưa được mark.
7. Revalidate root version và lease trước khi quarantine.
8. Chuyển candidate sang quarantine hoặc ghi candidate epoch.
9. Chờ grace period theo policy.
10. Chạy vòng mark mới và xác minh candidate vẫn unreachable.
11. Xóa artifact theo batch, ghi tiến trình để có thể tiếp tục sau crash.
12. Ghi GC completion, bytes reclaimed và lỗi.
13. Nhả coordination lock.

Nếu bất kỳ root hoặc lease nào không thể xác minh, giữ artifact liên quan và báo cảnh báo. GC nên ưu tiên giữ thừa hơn xóa nhầm dữ liệu.

## Kết luận

Một tệp chỉ đủ điều kiện cleanup khi không còn đường tham chiếu từ bất kỳ root hợp lệ nào. CURRENT, reader lease, index, backup, transaction, restore và replication đều có thể giữ dữ liệu sống. Reader phải pin generation trước khi sử dụng; backup phải đăng ký source trước khi copy và phân biệt bản sao tự chứa với backup dùng chung blob; publisher phải giữ transaction root cho tới khi commit/abort được xác minh. GC đánh dấu theo reference graph, phối hợp với các thao tác tạo root, revalidate trước khi sweep và dùng quarantine/grace period để tăng khả năng phục hồi. Timestamp, tên file hoặc việc generation không còn hiện hành không đủ làm bằng chứng xóa. Khi không thể xác minh lease hoặc root, hãy giữ artifact và điều tra thay vì xóa mạo hiểm.
