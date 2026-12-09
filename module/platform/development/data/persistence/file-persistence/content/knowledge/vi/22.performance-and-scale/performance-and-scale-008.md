# Đánh giá chi phí khi có nhiều tệp nhỏ hoặc thư mục rất lớn

## Mục tiêu của bài học

Lưu mỗi record vào một file riêng có vẻ đơn giản: tên file là key, nội dung file là value, và Java có thể dùng Path, Files hoặc FileChannel để đọc ghi. Nhưng khi số record tăng lên hàng triệu, chi phí không còn nằm chủ yếu ở số byte payload. Mỗi file còn kéo theo metadata, directory entry, thao tác mở/đóng, kiểm tra quyền, cấp phát block, backup, scan, cleanup và giới hạn file handle.

Một thư mục chứa hàng trăm nghìn hoặc hàng triệu file cũng có thể làm các thao tác liệt kê, backup, restore, deploy, antivirus scan và vận hành trở nên tốn kém. Hiệu năng phụ thuộc filesystem, thiết bị, cache, cách tổ chức thư mục và workload. Không có một ngưỡng file count duy nhất đúng cho mọi hệ thống.

Trong module DATA_PERSISTENCE_FILE_PERSISTENCE, cần đánh giá tổng chi phí lưu trữ bằng tệp chứ không chỉ benchmark một lần read/write. Bài học này giúp nhận diện khi nào nên giữ file riêng, khi nào cần chia thư mục, và khi nào nên gom nhiều record vào segment/container có index.

Bài học này trình bày:

- Metadata overhead và chi phí cố định trên mỗi file.
- Vì sao nhiều file nhỏ có thể tốn dung lượng và IOPS.
- Các chi phí khi một thư mục có rất nhiều entry.
- Ảnh hưởng của open/close, stat, directory scan, backup và delete.
- Cách sharding thư mục theo hash, key range hoặc thời gian.
- Khi nào nên đóng gói record vào segment/pack file.
- Java NIO patterns để duyệt thư mục và đọc theo batch.
- Cách benchmark, ước lượng capacity và quyết định layout.
- Các giới hạn về portability, file handles và durability.

Các ví dụ Java trong bài dùng Java 11 trở lên.

## 1. Chi phí không chỉ là số byte payload

Giả sử ứng dụng lưu một triệu record, mỗi record có 200 byte payload. Dung lượng payload tổng cộng chỉ khoảng 200 MB. Nếu mỗi record là một file riêng, hệ thống còn phải quản lý một triệu tên file và metadata tương ứng.

Chi phí thực tế có thể gồm:

- Directory entry chứa tên và tham chiếu tới file.
- Metadata file như inode hoặc record trong MFT tùy filesystem.
- Block allocation và phần dung lượng không sử dụng hết trong block cuối.
- Journal/metadata update khi tạo, rename hoặc xóa file.
- Open/close và kiểm tra permission.
- Cache pressure do nhiều metadata object.
- Backup catalog, restore manifest và replication bookkeeping.
- Quét virus, indexer và công cụ vận hành đi qua từng file.
- File handle và giới hạn số file đang mở.
- Chi phí đồng bộ metadata và directory entry khi cần durability.

Do đó, 200 MB payload không có nghĩa store chỉ cần 200 MB hoặc có thể xử lý như một file 200 MB.

## 2. Mô hình chi phí trên mỗi file

Một mô hình khái quát:

\[
TotalCost \approx PayloadCost + FileMetadataCost + DirectoryCost + OperationalCost
\]

Trong đó:

- PayloadCost: byte nội dung và block được cấp phát.
- FileMetadataCost: metadata cố định hoặc bán cố định cho mỗi file.
- DirectoryCost: chi phí duy trì, tìm kiếm và duyệt entry.
- OperationalCost: backup, scan, open/close, cleanup, replication và monitoring.

Mô hình này dùng để suy nghĩ và lập capacity estimate, không phải công thức chính xác cho mọi filesystem. Metadata có thể nằm trong inode table, MFT, B-tree, directory index hoặc cấu trúc khác; một số filesystem nén hoặc tối ưu metadata theo cách riêng.

## 3. Vì sao file nhỏ có thể chiếm nhiều dung lượng hơn payload?

Filesystem thường cấp phát theo block hoặc cluster. File có payload nhỏ hơn đơn vị cấp phát vẫn có thể chiếm một phần block tối thiểu, ngoài metadata.

Ví dụ minh họa:

| Payload mỗi file | Số file | Payload tổng | Nếu mỗi file chiếm ít nhất 4 KiB |
|---:|---:|---:|---:|
| 100 B | 1.000.000 | ~95,4 MiB | ~3,81 GiB |
| 1 KiB | 1.000.000 | ~976,6 MiB | ~3,81 GiB |
| 3 KiB | 1.000.000 | ~2,79 GiB | ~3,81 GiB |

Bảng chỉ minh họa internal fragmentation khi giả định allocation unit 4 KiB. Dung lượng thực còn phụ thuộc compression, sparse file, filesystem, metadata và cách tính dung lượng của công cụ hệ điều hành.

Đừng lấy kích thước file cộng lại rồi kết luận đó là dung lượng store sẽ chiếm trên thiết bị. Hãy đo cả logical size và allocated size.

## 4. Metadata overhead tăng theo số lượng file

Ngay cả file rỗng cũng cần metadata và directory entry. Nếu một ứng dụng tạo nhiều file marker, lock, progress hoặc record nhỏ, metadata có thể trở thành phần đáng kể.

Ví dụ store có:

- 2 triệu record file.
- 2 triệu sidecar checksum.
- 2 triệu sidecar metadata.
- 50.000 file tạm do retry hoặc crash.
- Hàng nghìn file backup chunk.

Số lượng đối tượng filesystem có thể lớn hơn nhiều lần số record logic.

Một cách giảm overhead là nhúng metadata nhỏ vào record header hoặc manifest/pack index thay vì tạo nhiều sidecar file, nếu format và update protocol cho phép.

## 5. Chi phí tìm file trong thư mục lớn

Để mở một file theo path, filesystem phải phân giải các thành phần đường dẫn. Directory có thể dùng cấu trúc tuyến tính, hash hoặc cây cân bằng tùy implementation. Không nên giả định lookup luôn là O(1), cũng không nên mặc định mọi filesystem phải scan toàn bộ thư mục.

Dù directory lookup có index, thư mục lớn vẫn có thể gây:

- Nhiều metadata page cần đọc.
- Cache miss trong directory index.
- Directory enumeration chậm.
- Tooling hiển thị/listing bị chậm.
- Backup/restore phải xử lý nhiều entry.
- Contention khi nhiều process tạo/xóa file cùng một directory.
- Chi phí quản lý tên và collision.

Cần benchmark trên filesystem và nền tảng triển khai thật. Kết quả trên NTFS, ext4, XFS, APFS hoặc network filesystem có thể khác đáng kể.

## 6. Directory lookup và directory enumeration là hai workload khác nhau

Mở một file đã biết tên khác với liệt kê mọi file trong thư mục.

- Point lookup: resolve một tên cụ thể.
- Enumeration: đọc lần lượt toàn bộ directory entries.
- Recursive walk: duyệt nhiều thư mục con và file.
- Filtered scan: enumeration cộng kiểm tra metadata hoặc nội dung từng file.

Một directory index tốt có thể làm point lookup hiệu quả nhưng không khiến enumeration miễn phí. Khi backup hoặc cleanup cần đi qua mọi entry, tổng công việc vẫn tăng theo số đối tượng cần xem xét.

Benchmark phải mô phỏng đúng loại thao tác. Đừng dùng thời gian Files.exists cho một file đã biết để đại diện cho thời gian backup toàn bộ thư mục.

## 7. Open/close file có chi phí cố định

Mỗi lần mở file có thể yêu cầu:

- Resolve path.
- Kiểm tra quyền và loại file.
- Tạo file descriptor/handle trong process.
- Tạo hoặc lấy channel object.
- Cập nhật reference và cache metadata.
- Đồng bộ với lifecycle/rotation nếu store quản lý file.

Nếu record chỉ có 80 byte nhưng mỗi lookup mở rồi đóng file riêng, chi phí open/close có thể lớn hơn thời gian đọc payload.

Có thể cân nhắc giữ channel mở cho tập file hoạt động thường xuyên, nhưng cần quản lý:

- File descriptor limit.
- Rotation và file replacement.
- Invalidation khi generation thay đổi.
- Đóng channel khi shutdown.
- LRU hoặc giới hạn cache channel.
- Lock và quyền truy cập giữa process.

Không giữ mọi file trong một triệu file mở cùng lúc.

## 8. File descriptor và handle limits

Mỗi file đang mở tiêu thụ tài nguyên hệ điều hành. Trên Unix-like systems có giới hạn descriptor theo process/user; Windows quản lý handle theo cơ chế riêng. Container và service manager cũng có thể đặt giới hạn.

Một channel cache không giới hạn có thể dẫn tới lỗi mở file khi tải tăng. Dùng bounded cache và theo dõi:

- Open channels hiện tại.
- Peak open channels.
- Open failures.
- Channel eviction count.
- Thời gian mở file.
- Số lần reopen.
- Số handle theo process nếu hệ điều hành cung cấp.

Đừng tăng giới hạn hệ điều hành trước khi kiểm tra leak hoặc thiết kế cache không giới hạn. Tăng limit có thể trì hoãn nhưng không loại bỏ nguyên nhân.

## 9. File metadata cache và OS page cache

Có nhiều lớp cache:

- Application cache giữ record/index/channel.
- JVM heap giữ object metadata.
- OS page cache giữ data page.
- Filesystem cache giữ directory/inode/MFT metadata.
- Thiết bị có cache riêng.

Một lần đọc file có thể nhanh vì metadata và nội dung đã nằm trong cache. Khi dataset lớn hơn RAM hoặc sau restart, chi phí có thể khác.

Phải phân biệt warm-cache và cold-ish workload. Đóng FileChannel không nhất thiết xóa OS cache. Đừng gọi một lần benchmark warm-cache là disk performance.

## 10. Nhiều file nhỏ làm tăng chi phí backup

Backup theo file có thể cần xử lý mỗi đối tượng:

1. Enumerate directory entry.
2. Read attributes.
3. Mở file.
4. Copy payload.
5. Tính checksum.
6. Ghi catalog/metadata.
7. Đóng file.

Với file nhỏ, thời gian xử lý metadata và open/close có thể vượt thời gian copy byte. Một triệu file 100 byte có thể mất nhiều thời gian hơn một file lớn có cùng tổng payload.

Backup incremental cũng cần nhận diện file nào thay đổi. Nếu catalog dựa vào metadata timestamp, độ phân giải timestamp và semantics filesystem có thể ảnh hưởng khả năng phát hiện thay đổi. Dùng manifest/generation hoặc change log khi cần tính nhất quán mạnh.

## 11. Restore và cleanup có thể còn đắt hơn backup

Restore hàng triệu file cần tạo directory entries, allocate metadata và ghi payload. Cleanup phải enumerate rồi delete từng file hoặc subtree.

Những thao tác này có thể:

- Tạo metadata write amplification.
- Tăng thời gian phục hồi sau sự cố.
- Kéo dài maintenance window.
- Tạo nhiều cơ hội gặp permission error hoặc file đang bị mở.
- Làm antivirus/indexer hoạt động nhiều.
- Tạo nhiều partial state nếu process crash.

Một format đóng gói thành segment có thể giúp copy/delete theo số lượng ít hơn, nhưng cần index và recovery protocol cho record bên trong.

## 12. Sidecar files làm nhân số đối tượng

Một record có thể có:

~~~text
customer-42.data
customer-42.idx
customer-42.sha256
customer-42.lock
customer-42.meta
~~~

Nếu mỗi record có năm file, một triệu record tạo ra năm triệu đối tượng. Một số sidecar có thể được thay bằng header/trailer trong data record, manifest theo batch hoặc index chung.

Tuy nhiên, gộp metadata vào file cũng làm update và atomicity phức tạp hơn. Hãy so sánh tổng chi phí với nhu cầu consistency, không chỉ giảm file count bằng mọi giá.

## 13. Khi nào file riêng vẫn phù hợp?

File riêng có ưu điểm:

- Dễ định danh và kiểm tra một record.
- Có thể atomic replace từng object.
- Hỏng một file không nhất thiết ảnh hưởng record khác.
- Dễ phân quyền hoặc lưu trữ theo object.
- Backup/restore chọn lọc đơn giản khi số lượng vừa phải.
- Có thể dùng tool hệ điều hành để quan sát.

File riêng phù hợp khi:

- Số record không quá lớn theo workload đã đo.
- Record tương đối lớn.
- Tỷ lệ truy cập theo key cao và cần độc lập.
- Update/replace từng object thường xuyên.
- Directory có sharding hợp lý.
- Backup/cleanup đã được kiểm thử ở quy mô mục tiêu.

Không nên chuyển sang container chỉ vì thấy file count lớn mà chưa đo bottleneck thực tế.

## 14. Sharding thư mục để giới hạn số entry mỗi thư mục

Một cách tổ chức phổ biến là chia file vào nhiều thư mục con dựa trên hash của key.

Ví dụ:

~~~text
store/
  records/
    00/
    01/
    02/
    ...
    ff/
~~~

Dùng hai ký tự hex đầu của hash sẽ tạo tối đa 256 shard. Với một triệu record phân bố đều, trung bình khoảng 3.906 file mỗi shard.

Số thực tế phụ thuộc phân phối key và hash. Nếu key có pattern hoặc hash không tốt, shard có thể mất cân bằng.

Sharding làm giảm số entry trong mỗi thư mục nhưng không làm giảm tổng số file, metadata hoặc chi phí backup toàn store.

## 15. Chọn số shard

Nếu có N file và S shard cân bằng, số file trung bình mỗi shard là:

\[
FilesPerShard \approx \frac{N}{S}
\]

Ví dụ N = 4.000.000:

| Số shard | Trung bình file/shard |
|---:|---:|
| 256 | 15.625 |
| 1.024 | 3.906 |
| 4.096 | 977 |
| 16.384 | 244 |

S nhiều hơn làm directory nhỏ hơn nhưng tăng số thư mục, metadata directory và độ sâu path. Không có giá trị S tối ưu chung. Hãy đo enumeration, lookup, backup và khả năng vận hành.

## 16. Shard theo hash, range hay thời gian?

| Chiến lược | Ưu điểm | Hạn chế |
|---|---|---|
| Hash prefix | Phân bố tương đối đều nếu hash tốt | Khó scan một key range |
| Key range | Scan range thuận tiện | Hot range có thể lệch tải |
| Time bucket | Retention theo ngày/tháng dễ | Hot partition ở bucket hiện tại |
| Tenant/customer | Dễ cô lập và backup theo tenant | Tenant lớn gây shard nóng |
| Hybrid | Kết hợp truy vấn và vận hành | Quy tắc phức tạp hơn |

Chọn shard key theo truy vấn và lifecycle dữ liệu. Nếu phần lớn thao tác là lookup theo customer ID, hash customer ID có thể hợp lý. Nếu thường xuyên xóa dữ liệu theo tháng, time bucket có lợi cho retention.

## 17. Dùng hash ổn định để tạo đường dẫn

Không dùng String.hashCode() làm định danh lâu dài nếu format cần ổn định giữa nhiều implementation hoặc ngôn ngữ. Có thể dùng hash đã định nghĩa trong format, chẳng hạn SHA-256 hoặc một hash ổn định được version hóa.

Ví dụ minh họa tạo shard từ byte đầu SHA-256:

~~~java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static String shardFor(String key) {
    try {
        byte[] digest = MessageDigest.getInstance("SHA-256")
            .digest(key.getBytes(StandardCharsets.UTF_8));

        return String.format("%02x", digest[0] & 0xff);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 không có trong runtime", e);
    }
}
~~~

Nếu thay đổi hash algorithm hoặc cách normalize key, shard mapping thay đổi. Hãy lưu shard scheme/version trong metadata và có migration plan nếu cần đổi.

## 18. Không để tên key trực tiếp điều khiển path

Key do người dùng cung cấp có thể chứa slash, backslash, dấu chấm hoặc ký tự đặc biệt. Không nối key trực tiếp vào path.

Dùng encoding/ID an toàn hoặc hash key, sau đó giữ key gốc bên trong record để xác minh. Khi mở file, vẫn resolve dưới root và kiểm tra symbolic link/path traversal.

Shard hash không thay thế kiểm tra path. Tên file vẫn có thể bị thay thế hoặc directory bị sửa bởi process khác.

## 19. Tổ chức nhiều cấp thư mục

Với số file rất lớn, có thể dùng nhiều cấp:

~~~text
records/
  a4/
    2f/
      a42f...data
~~~

Hai cấp 256 x 256 tạo 65.536 bucket lý thuyết. Nhưng nhiều bucket rỗng cũng tốn metadata và làm tree khó quản lý. Chỉ tạo shard directory khi cần, hoặc dùng fixed partitioning nếu hệ thống có lý do vận hành rõ.

Cân bằng giữa số entry mỗi thư mục, số thư mục tổng, độ sâu path và chi phí recursive scan.

## 20. Directory fan-out và recursive scan

Khi chia shard, backup/cleanup phải duyệt cây thư mục. Nếu số shard quá lớn, chi phí mở từng thư mục con và đọc attributes cũng tăng.

Một directory tree có thể giảm độ lớn mỗi directory nhưng làm tăng:

- Số lần mở directory.
- Số metadata lookup.
- Số entry cần xử lý tổng cộng.
- Độ sâu traversal.
- Số lỗi có thể phát sinh ở từng subtree.

Hãy đo cả thời gian enumerate toàn store, không chỉ point lookup trong một shard.

## 21. Directory layout cần hỗ trợ retention

Nếu dữ liệu có lifecycle theo thời gian, tổ chức theo bucket có thể giúp xóa nguyên một subtree khi hết retention:

~~~text
store/
  by-month/
    2026-10/
    2026-11/
    2026-12/
~~~

Xóa cả thư mục có thể ít thao tác hơn xóa từng record, nhưng chỉ an toàn khi toàn bộ nội dung bucket đã hết reader, backup và reference. Không dùng directory name làm bằng chứng rằng mọi file trong đó đều hết hạn.

Với immutable segment, retention theo generation/segment thường dễ xác minh hơn xóa từng object tùy ý.

## 22. Khi nào nên gom nhiều record vào một segment?

Nếu record rất nhỏ và truy cập theo key, có thể đóng gói nhiều record vào một segment:

~~~text
store/
  segments/
    seg-000001.data
    seg-000002.data
    seg-000003.data
  manifests/
    manifest-0042
  CURRENT
~~~

Mỗi segment chứa nhiều frame. Index ánh xạ key/sequence tới segment ID và offset. Một file lớn có thể amortize metadata và open/close cost trên nhiều record.

Lợi ích:

- Ít file hơn.
- Ít directory entry và metadata object.
- Backup/copy/delete theo segment.
- Đọc tuần tự hiệu quả.
- Dễ áp dụng append-only log và immutable generation.

Đánh đổi:

- Cần framing và index.
- Một lỗi trong segment có thể ảnh hưởng nhiều record.
- Random lookup cần seek hoặc cache.
- Compaction/rotation phức tạp.
- Retention theo record riêng khó hơn.
- Segment lớn làm tăng chi phí restore hoặc rewrite.

## 23. Pack file và index sidecar

Một pack file có thể chứa nhiều object:

~~~text
pack-0007.data:
  header
  record-1
  record-2
  record-3
  ...
  footer
~~~

Index riêng:

~~~text
key -> packId, offset, length
~~~

Index cần được build và publish cùng generation của pack. Không dùng index cũ nếu pack đã được rewrite vì offset thay đổi.

Một manifest nên chứa pack ID, size, digest, record count, sequence range và index reference. Reader xác minh manifest trước khi đọc pack.

## 24. Chọn kích thước segment

Segment quá nhỏ làm file count và metadata overhead tăng. Segment quá lớn làm rotation, backup, compaction và recovery tốn kém hơn.

Các yếu tố:

- Tổng dữ liệu và tốc độ append.
- Kích thước record.
- Read pattern tuần tự/ngẫu nhiên.
- Thời gian scan và restore chấp nhận được.
- Dung lượng disk headroom cho compaction.
- Retention window.
- Số reader giữ segment cũ.
- Index memory budget.
- Khả năng upload/backup theo chunk.

Không có kích thước segment phổ quát. Hãy chọn target size và hard limit riêng; kiểm thử bằng workload và failure scenarios.

## 25. Nhiều record trong segment cần framing

Mỗi record cần ranh giới rõ:

~~~text
+---------+---------+----------+---------+---------+
| Magic   | Length  | Sequence | Payload | CRC32C  |
+---------+---------+----------+---------+---------+
~~~

Reader cần validate length trước allocation, checksum sau khi đọc đủ frame và sequence theo policy. EOF giữa frame cuối có thể là tail chưa hoàn chỉnh; corruption giữa segment cần được báo rõ.

Không dùng newline delimiter nếu payload có thể chứa newline mà không có escaping/versioned encoding.

## 26. Append-only segment giảm metadata churn

Với file riêng, mỗi update có thể tạo file mới, replace file cũ hoặc sửa metadata nhiều lần. Append-only segment gom nhiều update vào một số file đang hoạt động.

Một quy trình:

1. Writer append frame vào active segment.
2. Ghi log/record theo WAL contract.
3. Force theo durability policy.
4. Khi đạt threshold, seal segment.
5. Tạo segment mới.
6. Cập nhật manifest/CURRENT theo protocol.
7. Compaction hợp nhất segment cũ khi phù hợp.

Append-only giúp giảm số file đang được tạo liên tục nhưng không loại bỏ nhu cầu quản lý segment, index và retention.

## 27. Compaction giảm số file nhưng có write amplification

Compaction đọc nhiều segment rồi ghi output mới. Nó giảm số segment cần lookup nhưng tạo thêm I/O và cần disk space tạm thời.

Đo:

- Input bytes.
- Output bytes.
- Records kept/dropped.
- Duration và throughput.
- Read/write amplification.
- Số segment trước/sau.
- Disk headroom.
- Reader pin age.
- Lock duration khi publish.

Không chạy compaction quá dày đến mức maintenance chiếm hết I/O. Cũng không để backlog quá lớn khiến lookup fan-out tăng liên tục.

## 28. Java: duyệt directory với DirectoryStream

DirectoryStream cho phép duyệt entry mà không bắt buộc nạp toàn bộ danh sách tên vào một collection:

~~~java
import java.io.IOException;
import java.nio.file.DirectoryStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.LinkOption;

static void scanDirectory(Path directory) throws IOException {
    try (DirectoryStream<Path> entries =
             Files.newDirectoryStream(directory, "*.data")) {

        for (Path entry : entries) {
            if (Files.isRegularFile(entry, LinkOption.NOFOLLOW_LINKS)) {
                inspect(entry);
            }
        }
    }
}
~~~

Luôn đóng DirectoryStream bằng try-with-resources. DirectoryStream không bảo đảm snapshot nhất quán khi directory thay đổi đồng thời. Kết quả enumeration có thể phụ thuộc provider.

## 29. Java: Files.list và Files.walk phải đóng stream

~~~java
try (java.util.stream.Stream<Path> paths = Files.list(directory)) {
    paths.forEach(this::inspectSafely);
}
~~~

Recursive walk:

~~~java
try (java.util.stream.Stream<Path> paths = Files.walk(root, 4)) {
    paths.filter(path -> Files.isRegularFile(
            path,
            java.nio.file.LinkOption.NOFOLLOW_LINKS))
         .forEach(this::inspectSafely);
}
~~~

Files.walk mặc định không theo symbolic links trừ khi chỉ định option tương ứng. Không bật FOLLOW_LINKS trên store không tin cậy nếu chưa có cycle detection và root confinement.

Các stream này giữ tài nguyên directory traversal; luôn close. Đừng gom hàng triệu Path vào List nếu có thể xử lý từng entry.

## 30. Java: xử lý lỗi theo từng entry

Trong directory lớn, một file permission denied không nên làm mất toàn bộ báo cáo nếu policy cho phép tiếp tục. Nhưng cũng không được bỏ qua âm thầm.

~~~java
try (DirectoryStream<Path> entries = Files.newDirectoryStream(directory)) {
    for (Path entry : entries) {
        try {
            inspect(entry);
        } catch (IOException e) {
            reportFailure(entry, e);
        }
    }
}
~~~

Report cần đếm số file thành công, thất bại và bị bỏ qua. Nếu file bắt buộc không đọc được, kết quả store validation phải là incomplete/error chứ không phải PASS.

## 31. Java: đọc nhiều record bằng một channel

Với segment chứa nhiều frame, mở channel một lần rồi đọc nhiều offset thay vì mở/đóng file cho mỗi record.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

try (FileChannel channel = FileChannel.open(
        segment,
        java.nio.file.StandardOpenOption.READ)) {

    for (IndexEntry entry : batch) {
        if (entry.length() < 0 || entry.length() > MAX_RECORD_BYTES) {
            throw new IOException("Record length vượt giới hạn");
        }
        if (entry.offset() < 0
                || entry.offset() > channel.size() - entry.length()) {
            throw new IOException("Offset nằm ngoài segment");
        }

        ByteBuffer buffer = ByteBuffer.allocate(entry.length());
        readFully(channel, buffer, entry.offset());
        buffer.flip();
        decodeAndVerify(buffer);
    }
}
~~~

Đây là minh họa; implementation thực tế cần kiểm tra offset/length overflow, sắp xếp hoặc nhóm offset để tối ưu access pattern và giới hạn tổng memory của batch.

Positional read không thay đổi channel position, hữu ích khi nhiều reader chia sẻ channel có synchronization phù hợp. Không chia sẻ một ByteBuffer mutable giữa nhiều thread.

## 32. Batching directory operations

Khi scan nhiều file:

- Gom metadata checks theo batch nếu API/workload cho phép.
- Giới hạn số file đang mở.
- Xử lý từng entry thay vì giữ toàn bộ Path.
- Dùng bounded worker pool cho checksum.
- Tránh tạo một thread cho mỗi file.
- Điều tiết tốc độ để không làm nghẽn foreground workload.
- Ghi report theo batch thay vì log mỗi file thành một dòng console.

Parallel scan có thể tăng throughput trên thiết bị có khả năng xử lý song song, nhưng cũng có thể làm seek, metadata contention và cache thrashing tăng. Benchmark tuần tự và song song riêng.

## 33. Tạo file nhỏ an toàn

Nếu vẫn cần file riêng, tạo file bằng tên duy nhất và tùy chọn CREATE_NEW để tránh ghi đè file đã tồn tại:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void createRecord(Path path, byte[] encoded)
        throws IOException {

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {

        ByteBuffer buffer = ByteBuffer.wrap(encoded);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written <= 0) {
                throw new IOException("Ghi record không tiến triển");
            }
        }
        channel.force(true);
    }
}
~~~

Ví dụ chỉ minh họa một file. Nếu record cần xuất hiện qua manifest hoặc index, phải ghi file hoàn chỉnh và force trước khi publish metadata tham chiếu tới nó. Cần xử lý directory durability theo nền tảng nếu durability contract yêu cầu chống mất điện.

## 34. Đo chi phí directory và file count

Benchmark cần ghi:

- Tổng file và directory count.
- Entries trung bình/max mỗi directory.
- Thời gian point lookup.
- Thời gian enumerate một directory.
- Thời gian recursive scan toàn store.
- Thời gian open/close.
- Thời gian stat/readAttributes.
- Thời gian create/delete/rename.
- File descriptor/handle peak.
- Metadata cache warm/cold condition.
- Backup/restore duration.
- CPU, I/O wait và thiết bị utilization.

Chạy với nhiều quy mô, ví dụ 10 nghìn, 100 nghìn, 1 triệu và vài triệu entry, tùy giới hạn môi trường. Không ngoại suy tuyến tính từ một điểm duy nhất.

## 35. Benchmark so sánh file riêng với segment

Dùng cùng logical dataset và workload để so sánh:

| Tiêu chí | File riêng | Segment/pack |
|---|---|---|
| File count | Cao | Thấp hơn |
| Metadata overhead | Theo từng record | Theo segment và index |
| Point lookup | Open file theo key | Index + seek |
| Sequential scan | Nhiều file open/read | Đọc tuần tự segment |
| Update một record | Replace file độc lập | Append/tombstone/compaction |
| Backup | Nhiều entry | Ít file lớn hơn |
| Retention | Xóa object riêng | Retention theo segment/compaction |
| Corruption blast radius | Thường hẹp hơn | Có thể ảnh hưởng nhiều record |
| Index complexity | Có thể đơn giản | Thường cao hơn |

Benchmark cần đo latency p50/p95/p99, throughput, I/O calls, bytes, force count, file count, disk allocated size và backup/restore time. Không chỉ so sánh tốc độ lookup.

## 36. Ước lượng capacity trước khi triển khai

Một estimate sơ bộ:

\[
FileCount = RecordCount \times FilesPerRecord + AuxiliaryFiles
\]

\[
PayloadBytes = RecordCount \times AveragePayloadBytes
\]

\[
EstimatedAllocatedBytes \approx
RecordCount \times AverageAllocatedBytesPerFile
+ MetadataAndDirectoryOverhead
\]

Với segment:

\[
SegmentCount \approx
\left\lceil \frac{TotalEncodedBytes}{TargetSegmentBytes} \right\rceil
\]

Các công thức chỉ cho ước lượng ban đầu. AverageAllocatedBytesPerFile phải lấy từ phép đo trên filesystem đích, không suy ra chỉ từ payload size.

Cần cộng thêm staging, backup, compaction output, temporary files và rollback retention. Khi migration/compaction chạy, source và output có thể cùng tồn tại.

## 37. Đánh giá cost của directory tree

Một layout tốt không chỉ tối ưu lookup. Hãy đánh giá:

- Tổng số directory.
- Độ sâu path.
- Số entry trung bình và lớn nhất.
- Phân phối entry giữa shard.
- Số shard rỗng.
- Tốc độ tạo directory mới.
- Chi phí recursive enumeration.
- Khả năng backup theo subtree.
- Khả năng xóa theo retention bucket.
- Độ phức tạp vận hành và restore.

Nếu một shard có số file gấp 100 lần shard khác, có thể hash distribution hoặc shard key không phù hợp. Đo phân phối thực tế thay vì chỉ nhìn số shard cấu hình.

## 38. Các yếu tố nền tảng làm kết quả khác nhau

Kết quả phụ thuộc:

- Filesystem và version.
- Operating system.
- Local SSD, HDD, network share hay virtual disk.
- Mount options và journaling mode.
- Directory indexing implementation.
- Antivirus/indexer/backup agent.
- Page cache và metadata cache.
- File size distribution.
- Concurrent create/delete/read.
- Permission và ACL checks.
- JVM version và garbage collection.

Ghi môi trường benchmark đầy đủ. Một con số từ laptop developer không phải cam kết hiệu năng của server production.

## 39. Khi nào nên chuyển từ file riêng sang pack/segment?

Dấu hiệu cần đánh giá chuyển đổi:

- File count tăng nhanh hơn record count do sidecar.
- Backup/restore mất phần lớn thời gian ở metadata/open/close.
- Directory enumeration trở thành bottleneck.
- File descriptor churn cao.
- Disk allocated size lớn hơn payload nhiều lần.
- Lookup mở rất nhiều file nhỏ.
- Tooling và retention không thể vận hành ở quy mô hiện tại.

Trước khi chuyển, kiểm tra liệu sharding, bounded channel cache, batch operations hoặc metadata consolidation có đủ giải quyết vấn đề không.

Nếu chuyển sang segment, phải thiết kế index, framing, checksum, rotation, compaction, reader snapshot và recovery. Giảm số file không được đánh đổi bằng mất khả năng phục hồi.

## 40. Migration từ file riêng sang segment

Một kế hoạch chuyển đổi an toàn:

1. Chụp source manifest hoặc snapshot bất biến.
2. Pin source files trong suốt migration.
3. Tạo staging segment mới.
4. Đọc record theo batch và ghi frame có checksum.
5. Xây index từ key tới segment/offset/length.
6. Đối chiếu record count và invariant nghiệp vụ.
7. Force data/index/manifest.
8. Publish generation mới qua CURRENT.
9. Reader mới dùng segment; reader cũ tiếp tục dùng file riêng.
10. Giữ source trong rollback window.
11. Thu hồi source sau khi hết reader, backup và rollback reference.

Nếu writer tiếp tục hoạt động, cần pause writes, replay change log sau high-water mark hoặc dual-write có transaction protocol. Không copy một lượt rồi cutover nếu write mới có thể bị mất.

## 41. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Đánh giá chỉ theo payload bytes | Thiếu dung lượng và thời gian metadata | Đo allocated size và file count |
| Một file cho mọi sidecar | Nhân số đối tượng filesystem | Gộp metadata theo batch/record format |
| Một thư mục chứa mọi file | Enumeration và vận hành khó mở rộng | Shard theo key/workload |
| Tạo quá nhiều shard rỗng | Directory tree phình to | Chọn fan-out có đo lường |
| Dùng hash không ổn định | Key chuyển shard giữa phiên bản | Version hóa shard scheme |
| Giữ mọi channel mở | Cạn handle/descriptor | Bounded channel cache |
| Files.walk không đóng stream | Rò tài nguyên directory | try-with-resources |
| Đọc all paths vào List | Tốn heap theo file count | Stream/DirectoryStream và xử lý từng entry |
| Gọi Java read là device IOPS | Kết luận sai về thiết bị | Đo từng tầng riêng |
| Gộp record không có index/checksum | Lookup và recovery khó | Framing, index và manifest |
| Segment quá lớn | Restore/compaction lâu | Chọn target/hard limit theo workload |
| Segment quá nhỏ | File count và metadata overhead vẫn cao | Tăng target size có kiểm thử |
| Xóa source ngay sau migration | Mất rollback và reader cũ lỗi | Pin và retention |
| Benchmark chỉ warm cache | Đánh giá sai cold workload | Đo nhiều cache state |

## 42. Quy trình ra quyết định

Khi đánh giá một layout lưu trữ:

1. Đếm record, file, directory và sidecar hiện tại.
2. Đo payload size và allocated size.
3. Đo point lookup, enumeration, open/close, stat và delete.
4. Đo backup/restore và cleanup ở quy mô mục tiêu.
5. Tách logical operations, Java calls và OS/device metrics.
6. Xác định bottleneck là metadata, data I/O, cache, lock hay tooling.
7. Thử sharding nếu vấn đề tập trung ở directory fan-out.
8. Thử batching/channel reuse nếu open/close churn cao.
9. Thử pack/segment nếu per-file overhead chi phối.
10. Thiết kế migration generation, index, checksum và recovery trước khi chuyển.
11. Chạy benchmark và fault-injection test trên filesystem đích.
12. Giữ source/backup cho tới khi target qua validation và rollback window.

## Checklist thiết kế

Trước khi chọn lưu mỗi record thành file riêng hay gom vào segment, hãy xác nhận:

- Đã đo file count và directory entry distribution chưa?
- Đã so sánh payload bytes với allocated bytes chưa?
- Sidecar có làm nhân số file không?
- Point lookup và directory enumeration đã được benchmark riêng chưa?
- Open/close và metadata calls có chiếm tỷ lệ đáng kể không?
- File handle cache có giới hạn không?
- Backup, restore, cleanup và antivirus scan đã được tính đến chưa?
- Shard key có phù hợp với query và retention không?
- Hash/shard scheme có version hóa không?
- Directory tree có quá sâu hoặc quá nhiều shard rỗng không?
- Pack/segment có framing, index và checksum không?
- Segment size có cân bằng rotation, restore và compaction không?
- Reader snapshot và CURRENT publication có rõ ràng không?
- Migration có giữ source và replay write mới không?
- Có benchmark trên filesystem/OS production không?
- Có fault-injection và restore test trước khi xóa source không?

## Kết luận

Nhiều file nhỏ có thể làm metadata, directory entry, open/close, backup và cleanup trở thành chi phí lớn hơn payload. Một thư mục rất lớn có thể làm enumeration và vận hành chậm, nhưng tác động point lookup phụ thuộc cấu trúc filesystem và cache. Vì vậy phải đo riêng lookup, scan, metadata operations, allocated size và các tác vụ vận hành.

Sharding giúp giới hạn số entry trong mỗi thư mục nhưng không giảm tổng số file. Pack/segment giảm số đối tượng filesystem và tận dụng đọc tuần tự, đổi lại cần framing, index, checksum, rotation, compaction và recovery chặt chẽ. File riêng vẫn phù hợp khi số lượng và workload đã được kiểm chứng.

Quyết định nên dựa trên benchmark cùng dataset, access pattern, durability policy và filesystem triển khai thật. Nếu cần chuyển layout, hãy tạo generation mới, xác minh output, cutover qua manifest/CURRENT và giữ source cho reader, backup và rollback. Như vậy tối ưu file count không làm suy yếu tính bền vững của dữ liệu.

