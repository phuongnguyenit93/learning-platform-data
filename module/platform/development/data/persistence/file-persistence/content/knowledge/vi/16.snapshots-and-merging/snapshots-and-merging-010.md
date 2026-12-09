# Xóa phân đoạn cũ sau khi không còn người đọc hoặc bản sao lưu phụ thuộc

Trong kho dữ liệu dạng tệp, snapshot và compaction thường tạo ra một thế hệ phân đoạn mới rồi chuyển index hoặc manifest sang thế hệ đó. Các segment cũ lúc này có thể không còn được dùng cho lần đọc mới, nhưng chưa chắc đã an toàn để xóa. Một reader có thể đã lấy vị trí cũ trước khi manifest đổi; một tiến trình khác có thể vẫn đang đọc segment; hoặc một bản backup/incremental backup vẫn tham chiếu đến segment đó.

Thu hồi segment là bước garbage collection của kho dữ liệu. Nó phải xác định rằng không còn reader đang sử dụng, không còn snapshot/backup cần dữ liệu, không còn manifest hay journal hợp lệ tham chiếu đến segment và thay đổi xóa có thể phục hồi sau crash. Xóa quá sớm có thể làm reader lỗi, khiến backup không restore được hoặc làm mất nguồn dữ liệu để dựng lại index.

Trong module **DATA_PERSISTENCE_FILE_PERSISTENCE**, việc xóa segment cũ liên quan trực tiếp đến tổ chức thư mục, Path/Files, khóa liên tiến trình, snapshot, manifest, backup và recovery. Bài học này xây dựng một quy trình thu hồi có kiểm soát cho các segment bất biến.

## 1. Vì sao không thể xóa ngay sau compaction?

Giả sử kho có hai segment cũ và một segment mới:

~~~text
store/
  segment-0007.dat
  segment-0008.dat
  segment-0009.dat
  manifest.json
~~~

Compaction đọc segment 0007 và 0008, sao chép các record còn hiệu lực sang segment 0009 rồi công bố manifest mới. Các lookup mới có thể đã trỏ sang 0009. Tuy nhiên:

- Reader bắt đầu trước khi manifest đổi có thể vẫn giữ offset trong 0007 hoặc 0008.
- Một process khác có thể đã mở segment cũ và đang đọc payload.
- Snapshot gần nhất có thể chỉ tham chiếu đến segment cũ thay vì chứa bản sao độc lập.
- Backup incremental có thể phụ thuộc vào segment cũ hoặc vào một backup cha chứa segment đó.
- Recovery sau crash có thể cần segment cũ nếu manifest mới chưa được commit đầy đủ.

Do đó, “manifest hiện tại không còn trỏ đến segment” chỉ là một điều kiện. Nó chưa đủ để chứng minh mọi dependency đã biến mất.

## 2. Phân biệt các loại tham chiếu

Trước khi xóa, cần biết những thành phần nào có thể giữ một segment sống:

| Loại tham chiếu | Ví dụ | Điều kiện để hết phụ thuộc |
|---|---|---|
| Reader đang hoạt động | Request đã resolve offset cũ | Reader hoàn tất và lease/handle được giải phóng |
| Manifest hiện hành | Manifest đang trỏ segment | Generation mới được commit và manifest không còn tham chiếu |
| Snapshot | Snapshot chỉ chứa checkpoint và tham chiếu segment | Snapshot mới chứa dữ liệu cần thiết hoặc snapshot cũ hết hạn |
| Backup độc lập | Backup đã sao chép đầy đủ bytes sang nơi khác | Backup được xác minh và chính sách retention cho phép |
| Backup dạng tham chiếu | Backup dùng hard link, deduplicated blob hoặc segment ID | Tất cả backup set còn hiệu lực đã bỏ tham chiếu |
| Incremental backup chain | Incremental phụ thuộc full backup hoặc incremental trước | Chuỗi restore còn hợp lệ mà không cần segment live |
| Journal/recovery | Journal hoặc transaction chưa hoàn tất nhắc đến segment | Transaction đã commit/rollback và checkpoint đã bao phủ |
| Công cụ vận hành | Repair, export hoặc audit đang đọc segment | Tác vụ hoàn tất và giải phóng lease |

Một segment chỉ đủ điều kiện thu hồi khi tất cả loại tham chiếu bắt buộc đã được giải quyết.

## 3. Vòng đời của một segment

Không nên chuyển trực tiếp từ “đang dùng” sang “xóa”. Một vòng đời có thể gồm:

~~~text
ACTIVE
  |
  v
SEALED
  |
  v
SNAPSHOTTED / REPLACED
  |
  v
RETIRED
  |
  v
ELIGIBLE_FOR_GC
  |
  v
DELETED
~~~

- **ACTIVE:** writer có thể append record.
- **SEALED:** segment đã đóng; không nhận thêm record và có metadata cuối cùng.
- **SNAPSHOTTED / REPLACED:** dữ liệu cần giữ đã được đưa vào snapshot hoặc segment generation mới và có commit xác định.
- **RETIRED:** không còn được chọn cho lookup mới; reader cũ vẫn có thể sử dụng.
- **ELIGIBLE_FOR_GC:** không còn reader, backup, snapshot, manifest hay recovery dependency cần giữ segment.
- **DELETED:** entry segment đã được gỡ khỏi namespace và việc xóa được ghi nhận theo durability policy.

Trạng thái phải được lưu trong manifest/catalog hoặc có thể tái dựng từ log. Không chỉ dựa vào tên file hay thời gian sửa đổi.

## 4. Snapshot phải được commit trước khi thu hồi segment

Snapshot thường lưu trạng thái đã dựng đến một sequence/checkpoint N. Các segment chứa thay đổi đến N chỉ có thể được cân nhắc thu hồi nếu snapshot thực sự chứa đủ dữ liệu cần thiết để phục hồi trạng thái đó.

Quy trình tạo snapshot an toàn:

1. Chọn checkpoint N đã commit.
2. Dựng trạng thái nhất quán tại N.
3. Serialize snapshot cùng schema version, checkpoint sequence và checksum.
4. Ghi snapshot vào tệp tạm, force nội dung theo durability policy.
5. Công bố snapshot generation mới.
6. Cập nhật manifest/catalog để tham chiếu snapshot mới.
7. Xác minh snapshot có thể đọc và giải mã.
8. Chỉ sau đó mới đánh giá các segment cũ có thể được thay thế.

Nếu crash trước khi manifest công bố snapshot, snapshot tạm hoặc generation mới có thể là orphan. Các segment nguồn vẫn phải còn để recovery dựng lại. Nếu xóa segment trước khi snapshot được commit và kiểm tra, kho có thể mất dữ liệu.

Một snapshot chỉ chứa trạng thái hiện tại có thể không thay thế được lịch sử nghiệp vụ. Nếu yêu cầu audit hoặc replay lịch sử, phải giữ log/backup theo retention riêng dù snapshot đã bao phủ checkpoint.

## 5. Manifest và generation xác định dữ liệu đang được dùng

Manifest có thể liệt kê snapshot, segment hiện hành và checkpoint:

~~~json
{
  "generation": 42,
  "checkpointSequence": 8500,
  "snapshot": "snapshot-000042.dat",
  "segments": [
    {"id": "segment-0012", "state": "SEALED", "firstSequence": 8501, "lastSequence": 9100},
    {"id": "segment-0013", "state": "ACTIVE", "firstSequence": 9101, "lastSequence": null}
  ]
}
~~~

Khi compaction hoàn tất, manifest generation mới có thể bỏ các segment cũ và thêm segment mới. Manifest cần được ghi theo quy trình thay thế an toàn; các generation cũ nên được giữ đủ lâu để reader đã resolve manifest cũ hoàn tất.

Không xóa segment chỉ vì manifest mới không liệt kê nó. Reader có thể đang dùng manifest generation trước. Hãy kết hợp generation pin/lease hoặc cơ chế epoch để biết reader cũ đã rời khỏi generation đó.

## 6. Reader lease bảo vệ segment đang được đọc

Một reader thường thực hiện:

1. Đọc manifest hiện hành.
2. Tra index để lấy segment ID và offset.
3. Mở segment.
4. Đọc và giải mã record.
5. Đóng channel.

Nếu compaction đổi manifest giữa bước 2 và 3, garbage collector có thể thấy segment cũ không còn được manifest mới tham chiếu và xóa nó trước khi reader mở tệp. Để tránh race này, reader phải đăng ký dependency trước khi GC có thể thu hồi segment.

Reader lease là thông tin cho biết một reader hoặc một tiến trình đang sử dụng segment/generation. Lease có thể được triển khai bằng:

- Reference count trong một service duy nhất quản lý mọi reader.
- Lease file riêng cho từng process/request.
- Lock trên một file lease ổn định trong thời gian đọc.
- Epoch/RCU-style grace period: GC đợi mọi reader đã quan sát generation cũ đi qua một ranh giới an toàn.

Lease phải được đăng ký trước khi reader sử dụng vị trí vật lý và chỉ giải phóng sau khi reader không còn truy cập segment.

## 7. Tránh race giữa đăng ký reader và garbage collector

Chỉ có một danh sách lease là chưa đủ nếu reader có thể đăng ký đúng lúc GC đang kiểm tra danh sách. Cần một cơ chế đồng bộ hóa việc đăng ký và quyết định retire/delete.

Một giao thức đơn giản dùng coordination lock:

~~~text
Reader:
  lấy coordination lock
  đọc manifest và xác nhận segment còn được phép đọc
  tạo lease cho segment/generation
  nhả coordination lock
  đọc dữ liệu
  lấy coordination lock
  giải phóng lease
  nhả coordination lock

Garbage collector:
  lấy coordination lock
  đánh dấu segment RETIRED, ngăn reader mới đăng ký
  kiểm tra lease hiện có
  nếu còn lease: hoãn xóa
  nếu không còn lease và không có backup dependency: đủ điều kiện tiếp tục
  nhả coordination lock sau khi quyết định đã được ghi nhận
~~~

Điểm quan trọng là reader mới không thể đăng ký sau khi segment đã được đánh dấu RETIRED, còn reader cũ phải đăng ký lease trước khi nhả coordination lock. Nhờ đó, GC không bỏ sót một reader đang chuẩn bị mở segment.

Coordination lock có thể là ReentrantLock trong một JVM kết hợp FileLock trên lock file ổn định để phối hợp nhiều process. Mọi reader và GC phải dùng cùng giao thức, cùng thứ tự lấy khóa và xử lý OverlappingFileLockException trong JVM.

## 8. Lease file và xử lý process chết

Trong hệ thống nhiều process, lease file có thể giúp GC nhận biết reader còn hoạt động. Mỗi reader hoặc mỗi process tạo một lease riêng:

~~~text
store/
  locks/
    gc.lock
  leases/
    segment-0012/
      reader-<process-nonce>-<lease-id>.lock
~~~

Một quy trình có thể dùng coordination lock để bảo vệ việc tạo/xóa lease file. Reader tạo file bằng CREATE_NEW, mở channel và giữ FileLock độc quyền trên lease file trong thời gian sử dụng segment. GC lấy coordination lock rồi thử khóa từng lease file:

- Nếu tryLock trả null hoặc vùng khóa đang bị giữ, lease đang hoạt động.
- Nếu tryLock ném OverlappingFileLockException vì lease thuộc một reader trong cùng JVM, cũng phải xem lease là đang hoạt động; không được coi ngoại lệ này là bằng chứng lease đã stale.
- Nếu khóa thành công, không còn process giữ lease đó; GC có thể xác minh metadata và dọn lease file cũ.
- Nếu gặp lỗi I/O hoặc filesystem không xác định được trạng thái, xem segment là chưa an toàn để xóa và thử lại sau.

Lease file phải có ID duy nhất, không tái sử dụng tên theo PID đơn thuần. PID có thể được tái sử dụng sau khi process kết thúc. Có thể lưu process start identity, host identity, nonce và segment generation để chẩn đoán.

FileLock có semantics phụ thuộc filesystem và có thể mang tính advisory. Trong cùng JVM cần khóa nội bộ để tránh OverlappingFileLockException. Với filesystem mạng hoặc nhiều host, cần kiểm thử failover và cân nhắc fencing token; một lease cũ không được phép tiếp tục ghi sau khi quyền sở hữu đã chuyển sang process khác.

## 9. Không dựa duy nhất vào timeout để kết luận reader đã chết

Một lease có heartbeat quá hạn có thể thuộc reader bị treo, máy đang sleep, network bị gián đoạn hoặc process bị pause dài. Nếu xóa segment chỉ vì heartbeat cũ, reader có thể thức dậy và tiếp tục dùng location đã bị thu hồi.

Nếu dùng TTL lease, cần:

- Có owner identity và fencing token tăng đơn điệu.
- Gia hạn lease trước hạn với khoảng an toàn.
- Dùng thời gian đơn điệu trong phạm vi process cho deadline nội bộ; không so sánh timestamp từ nhiều máy như một đồng hồ tuyệt đối.
- Khi lease hết hạn, ngăn owner cũ tiếp tục truy cập hoặc ghi bằng fencing/version check.
- Có khoảng grace period và quan sát tình trạng hệ thống trước khi thu hồi.

Với kho local, FileLock trên lease file có thể giúp xác định handle còn được giữ; với hệ phân tán, cần một giao thức lease/fencing mạnh hơn. Không dùng một timestamp tùy ý làm bằng chứng duy nhất rằng reader đã rời đi.

## 10. Backup có thể còn phụ thuộc vào segment như thế nào?

Không phải backup nào cũng độc lập với kho live. Có nhiều mô hình:

| Mô hình backup | Quan hệ với segment live |
|---|---|
| Full copy độc lập | Backup chứa bản sao bytes riêng; sau khi xác minh, thường không cần giữ file nguồn vì lý do restore của backup đó |
| Hard link hoặc reflink | Backup có thể chia sẻ block hoặc inode/storage object với file nguồn; xóa tên nguồn không nhất thiết giải phóng dữ liệu vật lý, nhưng cần hiểu semantics filesystem |
| Deduplicated backup | Catalog có thể trỏ đến blob/chunk dùng chung; segment nguồn không được xóa nếu blob vẫn là dependency duy nhất |
| Incremental backup | Bản incremental có thể phụ thuộc full backup hoặc các incremental trước |
| Backup catalog tham chiếu segment ID | Restore cần segment hoặc bản sao tương ứng còn tồn tại |
| Snapshot của volume | Snapshot có thể giữ block cũ theo cơ chế copy-on-write; vòng đời phụ thuộc hệ thống snapshot |

Catalog backup nên ghi rõ backup set nào cần segment, snapshot generation nào, checkpoint sequence nào và backup cha nào. Garbage collector phải hỏi catalog hoặc hệ thống backup trước khi xóa.

## 11. Kiểm tra backup dependency chain

Một incremental backup thường không tự đủ để restore. Ví dụ:

~~~text
Full backup B0
   |
   +--> Incremental B1
           |
           +--> Incremental B2
                   |
                   +--> Incremental B3
~~~

Nếu B3 phụ thuộc B2, B2 phụ thuộc B1 và B1 phụ thuộc B0, xóa B0 có thể làm cả chuỗi không thể restore. Trước khi xóa segment hoặc backup object, cần xác định:

1. Backup set còn trong retention.
2. Các backup con còn phụ thuộc backup cha.
3. Dữ liệu segment đã được copy độc lập hay chỉ được tham chiếu.
4. Checksum và manifest backup đã được xác minh.
5. Có thể restore thử đến checkpoint cần thiết.

Nếu một backup đã được xác minh nhưng còn phụ thuộc blob deduplicated dùng chung, không xóa blob cho đến khi reference count của tất cả backup set bằng 0. Nếu backup là bản sao độc lập hoàn chỉnh, có thể bỏ dependency vào segment live sau khi catalog xác nhận bản sao hợp lệ.

## 12. Backup pin và retention

Backup pin là một tham chiếu giữ dữ liệu không bị GC xóa trong thời hạn nhất định. Pin có thể được lưu trong backup catalog:

~~~text
backupId: backup-2026-12-09-01
segmentId: segment-0012
checkpoint: 9100
retentionUntil: 2027-03-09T00:00:00Z
state: VERIFIED
~~~

GC chỉ được bỏ qua pin khi:

- Backup đã hết retention theo chính sách.
- Không còn backup con cần backup này.
- Restore chain vẫn hợp lệ sau khi bỏ pin.
- Nếu cần, đã có một backup thay thế được xác minh.

Không tự động bỏ pin chỉ vì file backup không thấy trong thư mục hiện tại; catalog có thể quản lý object ở volume hoặc dịch vụ backup khác. Nếu catalog không truy cập được, hành vi an toàn là trì hoãn xóa segment có dependency chưa xác định.

## 13. Điều kiện đủ để xóa một segment

Một segment có thể được đánh dấu ELIGIBLE_FOR_GC khi tất cả điều kiện cần thiết đều đúng:

1. Segment đã SEALED và không còn writer append.
2. Manifest hiện hành không tham chiếu segment.
3. Snapshot/checkpoint đã thay thế dữ liệu cần giữ từ segment và snapshot đã được commit, xác minh.
4. Journal/recovery không còn transaction chưa hoàn tất cần segment.
5. Không có reader lease hoặc reader generation còn hoạt động.
6. Không có backup pin hoặc backup chain còn phụ thuộc segment.
7. Không có export, repair hoặc audit task đang dùng segment.
8. Chính sách retention và legal hold cho phép thu hồi.
9. Thay đổi trạng thái retire/GC đã được ghi nhận bền vững theo durability policy.

Chỉ một điều kiện sai hoặc chưa xác định cũng đủ để hoãn GC. Việc trì hoãn xóa thường rẻ hơn việc mất khả năng phục hồi.

## 14. Quy trình garbage collection theo hai pha

Nên tách việc quyết định retire khỏi việc xóa vật lý:

**Pha A — Retire**

1. Lấy khóa điều phối GC.
2. Xác minh segment đã được thay thế trong manifest generation đã commit.
3. Đánh dấu segment RETIRED để reader mới không đăng ký lease vào đó.
4. Ghi generation và sequence liên quan vào catalog.
5. Công bố thay đổi manifest/catalog theo durability policy.
6. Nhả khóa.

**Pha B — Reclaim**

1. Lấy khóa điều phối GC.
2. Kiểm tra lại reader lease.
3. Kiểm tra backup pins, backup dependency chain và legal hold.
4. Kiểm tra snapshot, manifest và journal không còn tham chiếu.
5. Nếu có dependency, giữ segment ở RETIRED và thử lại sau.
6. Nếu không có dependency, ghi trạng thái DELETING hoặc GC intent.
7. Xóa segment và đồng bộ directory entry theo khả năng nền tảng nếu yêu cầu.
8. Ghi nhận DELETED và cập nhật catalog/manifest.
9. Dọn metadata lease/pin đã hết hạn theo quy trình riêng.

Kiểm tra lại ở pha B là cần thiết vì dependency có thể thay đổi giữa thời điểm retire và thời điểm reclaim. Nếu có thể tạo backup mới từ segment RETIRED, backup creation phải lấy cùng khóa điều phối hoặc kiểm tra trạng thái để không tạo dependency sau khi GC đã quyết định xóa.

## 15. Thứ tự xóa và cập nhật manifest

Xóa file và cập nhật manifest là hai thao tác filesystem riêng. Crash có thể xảy ra giữa chúng:

| Thứ tự | Rủi ro |
|---|---|
| Xóa segment trước, rồi mới cập nhật manifest | Manifest vẫn trỏ đến file không tồn tại |
| Xóa segment rồi crash trước ghi GC result | Recovery không biết thao tác xóa đã hoàn tất hay chưa |
| Gỡ segment khỏi manifest trước, rồi crash trước khi xóa | File mồ côi còn trên đĩa; có thể dọn lại sau |

Một cách an toàn là ghi GC intent/retired generation trước, công bố manifest không còn dùng segment, rồi mới xóa vật lý. Nếu crash sau khi manifest đổi nhưng trước delete, file còn lại là orphan có thể được nhận diện và dọn sau. Nếu crash sau delete, GC intent cho biết file được phép biến mất và recovery có thể hoàn tất cập nhật trạng thái.

Không được để recovery tự động đưa một segment đã retire trở lại active chỉ vì file vẫn tồn tại. Trạng thái logic phải đến từ manifest/catalog/journal có generation, không phải sự hiện diện của path.

## 16. Xóa bằng Files và xử lý lỗi

Java NIO cung cấp Files.delete và Files.deleteIfExists:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;

static boolean deleteRetiredSegment(Path segment) throws IOException {
    try {
        Files.delete(segment);
        return true;
    } catch (NoSuchFileException exception) {
        return false;
    }
}
~~~

Đoạn code chỉ minh họa thao tác xóa. Nó không kiểm tra reader lease, backup pin, manifest hay journal; không được gọi trực tiếp trong một GC production nếu chưa qua các bước eligibility.

Files.delete có thể ném IOException nếu tệp đang mở hoặc bị khóa theo semantics của hệ điều hành, quyền không đủ, filesystem read-only hoặc thiết bị gặp lỗi. Trên một số hệ thống POSIX, unlink có thể bỏ tên tệp trong khi process đang mở vẫn đọc qua handle; trên Windows, việc xóa có thể bị từ chối tùy share mode. Không dựa vào khác biệt này để bỏ qua reader lease.

Nếu delete thất bại, giữ trạng thái DELETING/RETRY_PENDING và thử lại sau khi phân loại lỗi. Không xóa manifest/GC intent theo cách khiến hệ thống quên một tệp cần thu hồi.

## 17. Directory durability sau khi xóa

Xóa segment làm thay đổi entry của thư mục cha. FileChannel.force trên nội dung segment không làm bền vững thao tác unlink. Java SE không có API khả chuyển chuyên biệt để force directory entry trên mọi nền tảng.

Nếu durability policy yêu cầu thay đổi namespace phải tồn tại sau mất điện, cần cơ chế directory sync theo nền tảng, ví dụ native fsync trên directory descriptor ở môi trường POSIX. Trên Windows và filesystem khác, cần implementation tương ứng và kiểm thử. Nếu không có hỗ trợ, công bố rõ chế độ best-effort hoặc không cho GC xác nhận xóa bền vững.

Khi delete đã thành công nhưng directory sync thất bại, trạng thái vật lý sau crash chưa được xác nhận theo policy. GC nên giữ intent để lần khởi động sau kiểm tra lại: nếu file còn thì tiếp tục xóa; nếu file đã mất thì xác minh catalog và hoàn tất commit. Không báo xóa bền vững khi bước cần thiết chưa thành công.

## 18. Ví dụ kiểm tra eligibility

Có thể biểu diễn các dependency bằng một đối tượng kết quả:

~~~java
record SegmentDependencies(
        boolean activeWriter,
        boolean activeReader,
        boolean currentManifestReference,
        boolean snapshotReference,
        boolean backupReference,
        boolean recoveryReference,
        boolean legalHold) {

    boolean canReclaim() {
        return !activeWriter
                && !activeReader
                && !currentManifestReference
                && !snapshotReference
                && !backupReference
                && !recoveryReference
                && !legalHold;
    }
}
~~~

Đây là mô hình quyết định, không phải nguồn trạng thái tự xác thực. Các boolean phải được lấy từ catalog/manifest/lease đã đọc dưới giao thức đồng bộ thích hợp. Nếu một nguồn dependency không truy cập được hoặc kết quả chưa rõ, không được chuyển nó thành false theo mặc định. Ví dụ dùng record class nên yêu cầu Java 16 trở lên.

Ví dụ kiểm tra trước khi lập GC intent:

~~~java
static void requireReclaimable(SegmentDependencies dependencies)
        throws IOException {
    if (dependencies == null || !dependencies.canReclaim()) {
        throw new IOException("Segment vẫn còn dependency hoặc trạng thái chưa rõ");
    }
}
~~~

Hàm này chỉ kiểm tra một snapshot của trạng thái. Trong hệ thống nhiều process, phải giữ coordination lock hoặc dùng generation/fencing để bảo đảm dependency không xuất hiện mới giữa lúc kiểm tra và lúc xóa.

## 19. Backup mới và GC phải phối hợp

Một race có thể xảy ra:

1. GC kiểm tra segment không có backup pin.
2. Backup job bắt đầu và ghi catalog tham chiếu segment.
3. GC xóa segment.
4. Backup hoàn tất với một tham chiếu không còn dữ liệu.

Để ngăn race, backup creation và GC phải dùng cùng cơ chế điều phối:

- Backup đăng ký pin trước khi đọc segment.
- GC đánh dấu RETIRED và chặn pin mới nếu segment đã qua ranh giới không cho phép.
- Nếu backup bắt đầu trước retire, pin phải được nhìn thấy trong eligibility check.
- Nếu backup cần segment đã RETIRED, phải từ chối hoặc lấy một bản sao/nguồn khác đã được xác minh.
- Pin chỉ được giải phóng sau khi backup set và dependency catalog đã commit.

Không chỉ ghi pin sau khi backup hoàn tất. Khi đó GC có thể xóa segment trong lúc backup đang đọc.

## 20. Reader generation và grace period

Thay vì theo dõi từng file descriptor, có thể dùng epoch/generation:

- Mỗi manifest publication có generation tăng đơn điệu.
- Reader ghi nhận generation khi bắt đầu và đăng ký đang hoạt động trong epoch đó.
- GC retire segment ở generation G.
- Không xóa cho đến khi không còn reader nào đang ở generation nhỏ hơn hoặc bằng G.

Đây là ý tưởng tương tự read-copy-update (RCU). Reader mới chỉ sử dụng generation mới; reader cũ được phép hoàn tất với segment cũ. Grace period kết thúc khi mọi reader cũ đã rời epoch.

Nếu process chết, registry cần nhận biết reader không còn hoạt động bằng lock/lease hoặc cơ chế heartbeat có fencing. Không xóa reader registration chỉ dựa vào timeout ngắn vì process có thể bị pause hoặc máy bị treo tạm thời.

## 21. Quan sát và vận hành GC

GC nên có số liệu để phát hiện segment bị giữ lâu:

- Số segment ở ACTIVE, SEALED, RETIRED, ELIGIBLE và DELETING.
- Dung lượng đang chờ thu hồi.
- Tuổi của segment RETIRED lâu nhất.
- Số reader lease còn hoạt động theo segment/generation.
- Backup pin và thời điểm hết retention.
- Lý do trì hoãn GC: reader, backup, snapshot, legal hold, manifest hoặc lỗi I/O.
- Số lần delete retry và lỗi directory sync.

Log vận hành nên ghi segment ID, generation, checkpoint, GC intent ID và lý do quyết định. Không ghi payload nhạy cảm của record vào log chẩn đoán.

GC nên xử lý theo batch giới hạn để tránh xóa hàng nghìn tệp cùng lúc gây tải metadata hoặc I/O đột biến. Có thể ưu tiên segment cũ nhất đã đủ điều kiện, nhưng tuổi tệp không thay thế điều kiện eligibility.

## 22. Kiểm thử thu hồi segment

Các trường hợp nên kiểm tra:

1. Segment đã retire và không có reader/backup dependency thì được thu hồi.
2. Reader giữ lease khiến GC hoãn xóa.
3. Reader đăng ký lease đồng thời với GC; không có cửa sổ bị bỏ sót.
4. Reader process crash; lease được xác minh là không còn hoạt động rồi dọn.
5. Backup pin còn hiệu lực khiến GC hoãn xóa.
6. Incremental backup chain còn phụ thuộc backup cha.
7. Backup copy độc lập đã được xác minh thì dependency vào segment live được giải phóng theo catalog.
8. Snapshot chưa commit khiến segment nguồn vẫn được giữ.
9. Crash sau retire nhưng trước delete.
10. Crash sau delete nhưng trước GC result/manifest update.
11. Directory sync lỗi sau delete.
12. Manifest generation cũ còn reader đang sử dụng.
13. Legal hold hoặc export job giữ segment.
14. Files.delete thất bại do quyền, read-only volume hoặc handle đang mở.
15. GC chạy lại nhiều lần không xóa nhầm segment mới hoặc tái sử dụng ID.
16. Restore backup sau khi segment live đã được thu hồi.

Test nhiều process phải chạy trên filesystem mục tiêu. Test bằng hai thread trong một JVM không đủ để chứng minh FileLock/lease phối hợp giữa process. Kill process cũng không mô phỏng đầy đủ mất điện hoặc cache thiết bị.

## 23. Các lỗi thường gặp

| Lỗi | Hệ quả | Cách xử lý |
|---|---|---|
| Xóa segment ngay sau compaction | Reader cũ không đọc được | Dùng lease/epoch và grace period |
| Chỉ kiểm tra manifest mới | Bỏ sót reader generation cũ | Theo dõi reader pin hoặc lease |
| Xóa trước khi snapshot commit | Mất nguồn để recovery | Commit và xác minh snapshot trước |
| Không xét incremental backup chain | Backup không thể restore | Kiểm tra dependency graph và retention |
| Tạo backup pin sau khi copy xong | GC có thể xóa trong lúc backup đang đọc | Đăng ký pin trước khi đọc |
| Dùng PID làm lease ID duy nhất | PID reuse làm nhận diện sai | Dùng nonce và process start identity |
| Xóa lease theo timeout đơn giản | Có thể xóa segment của reader đang pause | Dùng lock/fencing hoặc TTL có quy tắc an toàn |
| Dựa vào Files.delete thành công để kết luận directory durable | Namespace có thể chưa được sync theo policy | Directory sync theo nền tảng |
| Xóa lock file điều phối | Process có thể khóa các file object khác nhau | Giữ coordination lock file ổn định |
| Bỏ qua lỗi catalog/backup | Xóa khi dependency chưa rõ | Fail closed và retry sau |

## 24. Checklist thiết kế

- [ ] Segment đã sealed và không còn writer append.
- [ ] Snapshot mới đã commit, xác minh checksum và checkpoint.
- [ ] Manifest generation mới không còn tham chiếu segment.
- [ ] Reader cũ đã rời generation hoặc giải phóng lease.
- [ ] Reader mới bị chặn đăng ký vào segment đã retired.
- [ ] Không có journal/recovery transaction cần segment.
- [ ] Backup catalog đã xác nhận không còn pin hoặc dependency chain.
- [ ] Backup thay thế đã được restore test nếu policy yêu cầu.
- [ ] Không có legal hold, export, repair hoặc audit task đang dùng segment.
- [ ] GC intent được ghi nhận trước thao tác xóa.
- [ ] Delete và directory durability được xử lý theo nền tảng.
- [ ] Lỗi delete/sync để lại trạng thái có thể retry và recovery.
- [ ] GC idempotent và không xóa nhầm generation mới.
- [ ] Có metrics, log lý do trì hoãn và kiểm thử nhiều process.

## 25. Tự kiểm tra

1. Vì sao manifest mới không còn tham chiếu segment vẫn chưa đủ để xóa?
2. Reader lease giải quyết race nào giữa lookup và compaction?
3. Vì sao reader phải đăng ký lease trước khi mở hoặc dùng segment?
4. Backup full copy khác hard link/deduplicated backup ở dependency như thế nào?
5. Vì sao incremental backup chain có thể giữ backup cha sống lâu hơn retention riêng của nó?
6. Những điều kiện nào phải đúng trước khi segment đạt ELIGIBLE_FOR_GC?
7. Vì sao nên tách retire và physical reclaim thành hai pha?
8. Nếu delete thành công nhưng directory sync thất bại, GC cần xử lý ra sao?
9. Fencing token giúp ngăn stale reader/owner như thế nào?
10. Vì sao không nên dùng timestamp hoặc PID đơn lẻ để quyết định lease đã chết?

Chỉ xóa segment cũ sau khi mọi dependency đã được giải quyết: reader cũ đã rời generation, snapshot thay thế đã commit, manifest và journal không còn tham chiếu, backup chain vẫn restore được và không có tác vụ vận hành đang dùng dữ liệu. Tách retire khỏi reclaim, đăng ký reader/backup pin trước khi sử dụng, rồi ghi GC intent trước khi xóa giúp thao tác có thể phục hồi sau crash. Khi trạng thái dependency không rõ, giữ segment và thử lại sau là lựa chọn an toàn hơn xóa sớm.
