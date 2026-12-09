# Theo dõi số lượng tệp, dung lượng và tốc độ tăng trưởng

Một kho lưu trữ bằng tệp có thể hoạt động ổn định hôm nay nhưng dần gặp sự cố khi số lượng file tăng, dung lượng gần đầy hoặc tốc độ ghi vượt khả năng dọn dẹp. Ứng dụng có thể hết chỗ khi ghi journal, không tạo được file tạm để atomic replace, không hoàn tất snapshot, hoặc mất nhiều thời gian khi quét hàng triệu directory entry. Vì vậy, theo dõi số lượng tệp, dung lượng và tốc độ tăng trưởng là một phần của thiết kế độ tin cậy, không chỉ là việc xem ổ đĩa còn bao nhiêu GB.

Ba nhóm tín hiệu cần được theo dõi cùng nhau:

- **Số lượng tệp và thư mục:** cho biết quy mô namespace, số segment, file tạm, file orphan và áp lực lên thao tác duyệt thư mục.
- **Dung lượng:** cho biết kích thước dữ liệu logic, dung lượng filesystem còn khả dụng và mức headroom trước khi chạm giới hạn.
- **Tốc độ tăng trưởng:** cho biết dung lượng đang tăng nhanh hay chậm, thành phần nào tạo ra tăng trưởng và khi nào có thể hết chỗ nếu xu hướng tiếp tục.

Bài học thuộc module **DATA_PERSISTENCE_FILE_PERSISTENCE**: thiết kế lưu trữ dữ liệu bền vững bằng tệp trong Java qua Path, Files, định dạng bản ghi và tổ chức thư mục. Nội dung hướng dẫn cách xây dựng inventory, chọn metric, đo tăng trưởng, dự báo capacity, tạo cảnh báo và xử lý khi số liệu không đầy đủ.

## 1. Vì sao phải theo dõi số lượng tệp, dung lượng và tăng trưởng?

Một hệ thống file persistence thường có nhiều loại artifact:

- Data file chứa record.
- Append-only journal hoặc log segment.
- Index và metadata.
- Snapshot và manifest.
- File tạm phục vụ ghi an toàn.
- Backup staging và backup đã commit.
- File quarantine hoặc file chờ cleanup.

Mỗi loại có cách tăng trưởng và vòng đời khác nhau. Ví dụ, số lượng segment có thể tăng dù tổng dung lượng gần như không đổi; một compaction có thể làm dung lượng tạm thời tăng gấp đôi; một bug cleanup có thể tạo hàng triệu file zero-byte; một log lặp lỗi có thể tăng dung lượng nhanh hơn dữ liệu nghiệp vụ.

Nếu chỉ theo dõi phần trăm dung lượng ổ đĩa, các vấn đề sau có thể bị bỏ sót:

- Quá nhiều file nhỏ khiến directory scan hoặc mở file chậm.
- Hết inode trên filesystem dù vẫn còn byte trống.
- Thư mục staging chứa nhiều file tạm không được dọn.
- Backup hoặc snapshot tăng nhanh hơn dữ liệu chính.
- File dữ liệu logic nhỏ nhưng block allocation thực tế lớn.
- Tăng trưởng bất thường do retry loop hoặc log storm.
- Dung lượng còn trống đủ cho ghi thường nhưng không đủ cho compaction cần thêm không gian tạm.

Theo dõi ba nhóm tín hiệu giúp phân biệt vấn đề quy mô, vấn đề capacity và vấn đề tốc độ phát sinh dữ liệu.

## 2. Phân biệt số lượng file, kích thước file và dung lượng filesystem

Ba số liệu này có liên quan nhưng không thể thay thế nhau.

| Số liệu | Ý nghĩa | Cách lấy hoặc nguồn |
|---|---|---|
| File count | Số directory entry là file trong phạm vi quét | Inventory bằng Files.walkFileTree |
| Directory count | Số thư mục trong phạm vi quét | Inventory bằng FileVisitor |
| Logical bytes | Tổng kích thước logic của file | BasicFileAttributes.size hoặc Files.size |
| Filesystem total | Tổng dung lượng filesystem/provider báo cáo | FileStore.getTotalSpace |
| Filesystem usable | Dung lượng JVM có thể sử dụng theo provider | FileStore.getUsableSpace |
| Filesystem unallocated | Dung lượng chưa cấp phát theo provider | FileStore.getUnallocatedSpace |
| Inode usage | Mức sử dụng inode nếu filesystem có khái niệm này | OS exporter hoặc công cụ hệ điều hành |

Ví dụ, một file sparse có thể có logical size 10 GB nhưng chỉ chiếm một phần nhỏ block vật lý. Ngược lại, nhiều file nhỏ có thể tiêu tốn metadata và block allocation lớn hơn tổng kích thước nội dung.

Tổng logical bytes của file trong thư mục cũng không nhất thiết bằng số byte filesystem đã dùng. Filesystem journal, metadata, reserved blocks, snapshot, compression, deduplication, hard link và sparse file đều có thể tạo chênh lệch.

Vì vậy, cần theo dõi đồng thời inventory của ứng dụng và capacity của filesystem.

## 3. Số lượng file cần được phân loại

Một con số tổng duy nhất thường không đủ để chẩn đoán. Nên phân loại theo các nhóm có ý nghĩa vận hành:

| Nhóm | Ví dụ | Điều cần quan sát |
|---|---|---|
| Data | Record file, immutable segment | Số file, logical bytes, tốc độ tạo |
| Journal | Append log, WAL segment | Số segment, segment chưa compact, bytes |
| Index | Index page, lookup table | Số file, kích thước, rebuild backlog |
| Snapshot | Generation và manifest | Số generation, bytes, tuổi snapshot |
| Temporary | File pending, staging | Số lượng, bytes, tuổi lớn nhất |
| Backup | Full/incremental backup | Số generation, bytes, retention |
| Quarantine | File lỗi hoặc chờ điều tra | Số file, bytes, thời gian lưu |
| Unknown | File không thuộc loại đã biết | Số lượng và cảnh báo phân loại |

Tốt nhất phân loại dựa trên cấu trúc thư mục hoặc metadata do ứng dụng quản lý, thay vì chỉ dựa vào phần mở rộng file. File .tmp có thể là temp hợp lệ đang được ghi hoặc file mồ côi từ lần crash trước; cần transaction ID và trạng thái để phân biệt.

Không gộp file tạm đang active vào cùng chỉ số với file orphan cần cleanup. Nếu có thể, báo riêng số file pending đang hoạt động, số file stale và số file không rõ nguồn gốc.

## 4. File count ảnh hưởng tới hiệu năng như thế nào?

Số lượng file lớn có thể làm tăng chi phí ở nhiều lớp:

- Duyệt thư mục và xây dựng inventory mất nhiều thời gian.
- Lookup tên file có thể chậm khi directory quá lớn hoặc filesystem metadata bị phân mảnh.
- Startup recovery phải kiểm tra nhiều artifact.
- Backup cần xử lý nhiều file nhỏ, làm tăng metadata operation.
- Cleanup và retention job tạo nhiều lần stat/unlink.
- File watcher có thể quá tải bởi lượng sự kiện lớn.
- Quá nhiều file mở đồng thời có thể chạm giới hạn file descriptor/handle.

Cần phân biệt **số file đang tồn tại** với **số file descriptor đang mở**. File count là quy mô namespace; open handle count là tài nguyên runtime của process. Hai chỉ số có thể biến động độc lập.

Nếu format cho phép, gom nhiều record vào segment có kích thước mục tiêu và index theo offset có thể giảm số file. Nhưng segment quá lớn có thể làm tăng chi phí compaction, recovery và phạm vi khóa. Chọn kích thước theo workload và đo đạc.

## 5. Theo dõi dung lượng logic và dung lượng vật lý

### 5.1. Logical size

Logical size là kích thước mà file báo cáo cho nội dung của nó. Trong Java có thể lấy từ BasicFileAttributes.size hoặc Files.size.

Logical size phù hợp để:
- Ước tính dữ liệu ứng dụng đang quản lý.
- Theo dõi kích thước segment và snapshot.
- So sánh manifest với artifact đã lưu.
- Ước tính bytes cần copy khi backup theo file format.

### 5.2. Allocated size

Allocated size là lượng block hoặc storage thực tế được cấp phát cho file. Java NIO không cung cấp một API portable để đọc allocated size cho mọi filesystem.

Allocated size có thể khác logical size vì:
- Sparse file.
- Compression.
- Deduplication.
- Block size và metadata overhead.
- Copy-on-write.
- Hard link và reflink.
- Snapshot hoặc storage virtualization.

Nếu cần allocated size, lấy từ exporter hoặc công cụ hệ điều hành phù hợp và ghi rõ đơn vị, filesystem và cách tính.

### 5.3. Filesystem capacity

FileStore cung cấp tổng dung lượng, usable space và unallocated space theo provider. Đây là nguồn phù hợp để theo dõi headroom ở filesystem mà thư mục store nằm trên đó.

Cần nhớ rằng một thư mục con có thể nằm trên mount point khác. Không giả định FileStore của root bao phủ mọi thư mục con nếu hệ thống có nested mount. Hãy cấu hình và theo dõi từng storage root hoặc mount quan trọng riêng.

## 6. Kiểm kê file bằng Java NIO

Với kho có quy mô vừa, có thể dùng Files.walkFileTree và BasicFileAttributes để đếm file, thư mục và logical bytes. Mặc định walkFileTree không follow symbolic link nếu không truyền FOLLOW_LINKS.

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.FileVisitOption;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.EnumSet;

record Inventory(
    long regularFiles,
    long directories,
    long logicalBytes,
    long symbolicLinks,
    long otherEntries,
    long scanErrors,
    boolean overflow,
    boolean complete
) {}

final class InventoryVisitor extends SimpleFileVisitor<Path> {
    private long files;
    private long directories;
    private long logicalBytes;
    private long symbolicLinks;
    private long otherEntries;
    private long scanErrors;
    private boolean overflow;

    private void addBytes(long value) {
        try {
            logicalBytes = Math.addExact(logicalBytes, value);
        } catch (ArithmeticException ex) {
            logicalBytes = Long.MAX_VALUE;
            overflow = true;
        }
    }

    @Override
    public FileVisitResult preVisitDirectory(
            Path dir, BasicFileAttributes attrs) {
        directories++;
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {
        if (attrs.isSymbolicLink()) {
            symbolicLinks++;
        } else if (attrs.isRegularFile()) {
            files++;
            addBytes(attrs.size());
        } else {
            otherEntries++;
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(Path file, IOException error) {
        scanErrors++;
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult postVisitDirectory(
            Path dir, IOException error) {
        if (error != null) {
            scanErrors++;
        }
        return FileVisitResult.CONTINUE;
    }

    Inventory result() {
        boolean complete = scanErrors == 0 && !overflow;
        return new Inventory(
            files, directories, logicalBytes, symbolicLinks,
            otherEntries, scanErrors, overflow, complete
        );
    }
}

final class InventoryScanner {
    static Inventory scanInventory(Path root) throws IOException {
        Path normalized = root.toAbsolutePath().normalize();

        if (Files.isSymbolicLink(normalized)
                || !Files.isDirectory(normalized, LinkOption.NOFOLLOW_LINKS)) {
            throw new IOException("Storage root không phải thư mục hợp lệ");
        }

        InventoryVisitor visitor = new InventoryVisitor();
        Files.walkFileTree(
            normalized,
            EnumSet.noneOf(FileVisitOption.class),
            Integer.MAX_VALUE,
            visitor
        );
        return visitor.result();
    }
}
~~~

Ví dụ dùng record nên cần Java 16 trở lên; với Java 11, thay Inventory bằng lớp bất biến. Visitor tiếp tục sau lỗi ở từng entry và trả scanErrors để caller biết inventory có đầy đủ hay không.

directories bao gồm cả storage root vì preVisitDirectory được gọi cho root. File count là số regular-file entry, không phải số file descriptor đang mở.

Đây là một lượt quét best-effort, không phải snapshot nhất quán. File có thể được tạo, xóa hoặc thay đổi trong lúc quét. Nếu scanErrors lớn hơn 0 hoặc overflow là true, không được công bố số liệu như một tổng đầy đủ. Hãy giữ lại lần scan complete gần nhất và xuất trạng thái lần scan hiện tại riêng.

## 7. Không follow symbolic link khi kiểm kê mặc định

Follow symbolic link có thể khiến inventory:
- Đi ra ngoài storage root.
- Đếm dữ liệu ngoài phạm vi quản lý.
- Lặp qua vòng symlink.
- Đếm cùng dữ liệu nhiều lần.
- Truy cập filesystem hoặc mount point không dự kiến.

Vì vậy, inventory thông thường nên đếm symbolic link như một loại entry riêng và không đi theo nó. Nếu nghiệp vụ cần kiểm kê target, làm thành một bước riêng với policy rõ và kiểm tra root/permission.

Hard link là trường hợp khác: nhiều tên file có thể trỏ tới cùng nội dung. Inventory theo directory entry sẽ đếm nhiều tên và cộng logical size nhiều lần. BasicFileAttributes.fileKey có thể giúp nhận diện file trên một số provider, nhưng có thể null, không portable và không phải định danh bền vững. Nếu cần số liệu unique object hoặc allocated bytes, dùng công cụ filesystem chuyên biệt.

## 8. Đo capacity bằng FileStore

Java có thể đọc capacity của filesystem chứa storage root:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.FileStore;

record CapacitySample(
    String storeName,
    String storeType,
    long totalBytes,
    long usableBytes,
    long unallocatedBytes,
    double usableRatio
) {}

final class CapacityReader {
    static CapacitySample readCapacity(Path root) throws IOException {
        FileStore store = Files.getFileStore(root);
        long total = store.getTotalSpace();
        long usable = store.getUsableSpace();
        long unallocated = store.getUnallocatedSpace();

        double ratio = total > 0
            ? (double) usable / (double) total
            : 0.0;

        return new CapacitySample(
            store.name(),
            store.type(),
            total,
            usable,
            unallocated,
            ratio
        );
    }
}
~~~

usableBytes phản ánh dung lượng JVM có thể sử dụng theo provider; unallocatedBytes là dung lượng chưa cấp phát theo provider. Hai giá trị có thể khác nhau do quota, reserved space hoặc quyền truy cập, và có thể bằng nhau tùy filesystem.

Không dùng totalBytes trừ logicalBytes để suy ra dung lượng vật lý đã dùng. LogicalBytes là tổng kích thước file ứng dụng nhìn thấy; total/usable là số liệu filesystem. Chúng có phạm vi và semantics khác nhau.

## 9. Metric tối thiểu cần có

Một bộ metric cơ bản cho mỗi storage root có thể gồm:

| Metric | Loại | Ý nghĩa |
|---|---|---|
| storage_files | Gauge | Số regular file hiện có |
| storage_directories | Gauge | Số directory |
| storage_logical_bytes | Gauge | Tổng logical bytes |
| storage_temp_files | Gauge | Số file tạm |
| storage_orphan_files | Gauge | Số file được xác định là orphan |
| storage_file_store_total_bytes | Gauge | Tổng capacity filesystem |
| storage_file_store_usable_bytes | Gauge | Capacity còn usable |
| storage_file_store_unallocated_bytes | Gauge | Capacity chưa cấp phát |
| storage_file_create_total | Counter | Tổng số lần tạo file |
| storage_file_delete_total | Counter | Tổng số lần xóa file |
| storage_bytes_written_total | Counter | Tổng bytes ứng dụng đã ghi |
| storage_bytes_deleted_total | Counter | Tổng bytes logic đã xóa |
| storage_inventory_scan_seconds | Histogram | Phân bố thời gian quét |
| storage_inventory_scan_errors_total | Counter | Lỗi trong các lần scan |
| storage_inventory_last_success_timestamp | Gauge | Thời điểm scan complete gần nhất |
| storage_growth_bytes_per_second | Gauge | Tốc độ tăng trưởng ước tính |

Các tên trên là gợi ý. Khi tích hợp Micrometer, Prometheus hoặc hệ thống metric khác, thống nhất naming convention, đơn vị và semantics.

## 10. Gauge, counter và histogram khác nhau thế nào?

- **Gauge:** giá trị có thể tăng hoặc giảm, ví dụ số file hiện tại, usable bytes hoặc logical bytes.
- **Counter:** chỉ tăng theo thời gian, ví dụ tổng bytes ghi, tổng file tạo hoặc số lỗi scan.
- **Histogram:** phân bố của một đại lượng theo nhiều lần đo, ví dụ thời gian scan hoặc kích thước file được tạo.

Không dùng counter cho dung lượng hiện tại vì cleanup có thể làm dung lượng giảm. Không dùng gauge cho tổng số lần tạo file nếu muốn tính rate qua nhiều lần scrape; counter phù hợp hơn.

Counter có thể reset khi process restart. Hệ thống metric cần xử lý reset theo semantics của counter và không nhầm reset thành tăng trưởng âm. Với bytes_written_total, chỉ cộng số byte đã được write hoàn tất theo định nghĩa của metric; nếu cần đo dữ liệu đã được xác nhận bền vững, tạo metric riêng tại điểm force/commit thành công.

## 11. Theo dõi tốc độ tăng trưởng

Tốc độ tăng trưởng dung lượng trong một khoảng thời gian:

\[
GrowthRate = \frac{Size(t_2)-Size(t_1)}{t_2-t_1}
\]

Nếu size tính bằng byte và thời gian tính bằng giây, kết quả là bytes/second.

Ví dụ:
- Lúc 08:00: 120 GB.
- Lúc 12:00: 124 GB.
- Tăng 4 GB trong 4 giờ.
- Tốc độ trung bình là 1 GB/giờ.

Có thể tính theo ngày hoặc tuần để giảm nhiễu. Nên theo dõi nhiều cửa sổ:
- 5 phút hoặc 15 phút để phát hiện burst.
- 1 giờ để quan sát tải trong ngày.
- 24 giờ để thấy tăng trưởng theo ngày.
- 7 ngày hoặc 30 ngày để phục vụ capacity planning.

Một khoảng ngắn có thể bị ảnh hưởng bởi compaction hoặc cleanup. Một khoảng quá dài có thể che giấu sự cố tăng trưởng mới xảy ra.

## 12. Net growth khác gross write rate

Net growth là mức thay đổi dung lượng đang lưu:

~~~text
Net growth = Current logical bytes - Previous logical bytes
~~~

Gross write rate là tổng lượng byte ứng dụng ghi trong khoảng thời gian, kể cả dữ liệu sau đó bị xóa hoặc ghi đè.

Ví dụ:
- 100 GB được append.
- 80 GB segment cũ được compact và xóa.
- Dung lượng ròng chỉ tăng 20 GB.
- Gross write vẫn là 100 GB hoặc lớn hơn tùy cách đo.

Hai số liệu trả lời câu hỏi khác nhau:
- Net growth giúp dự báo thời điểm đầy kho.
- Gross write giúp ước tính write workload, băng thông, wear và lượng dữ liệu backup phải xử lý.

Nên đo cả bytes written counter và logical bytes inventory nếu hệ thống cần capacity planning lẫn workload diagnosis.

## 13. Tính growth rate từ hai lần inventory

Ví dụ tính tốc độ tăng trưởng từ hai sample:

~~~java
import java.time.Duration;
import java.time.Instant;

final class GrowthCalculator {
    static double growthBytesPerSecond(
            long previousBytes,
            Instant previousAt,
            long currentBytes,
            Instant currentAt) {

        if (previousBytes < 0 || currentBytes < 0) {
            throw new IllegalArgumentException("Dung lượng không được âm");
        }

        Duration elapsed = Duration.between(previousAt, currentAt);
        if (elapsed.isZero() || elapsed.isNegative()) {
            throw new IllegalArgumentException("Khoảng thời gian không hợp lệ");
        }

        double seconds = elapsed.getSeconds()
            + elapsed.getNano() / 1_000_000_000.0;

        double deltaBytes = (double) currentBytes - (double) previousBytes;
        return deltaBytes / seconds;
    }
}
~~~

Giá trị âm có thể xảy ra khi compaction, retention hoặc cleanup làm logical bytes giảm. Không ép giá trị âm về zero trong dữ liệu gốc vì điều đó làm mất thông tin. Khi dự báo time-to-reserve của filesystem, chỉ dùng tốc độ giảm usable space dương và đủ ổn định.

Hai sample phải thuộc cùng storage root, cùng phạm vi phân loại và cùng đơn vị. Không lấy sample logical bytes ở lần đầu rồi so với allocated bytes ở lần sau.

## 14. Làm mượt dữ liệu tăng trưởng

Một lần quét có thể tạo biến động lớn do:
- Backup vừa hoàn tất.
- Compaction thay nhiều segment.
- Retention job xóa dữ liệu cũ.
- Snapshot tạm được tạo rồi giải phóng.
- File tạm được tạo trong lúc scan.
- Lượt scan trước không đầy đủ.

Không nên dự báo capacity dựa trên một cặp sample duy nhất. Có thể dùng:
- Moving average.
- Exponential moving average.
- Median của growth rate theo ngày.
- Percentile tăng trưởng theo giờ cao điểm.
- Seasonal baseline theo ngày trong tuần.

Lưu cả raw sample và smoothed rate để operator biết số dự báo được tạo từ dữ liệu nào. Không làm mượt đến mức che khuất một burst nguy hiểm.

## 15. Dự báo thời gian tới khi chạm ngưỡng capacity

Để dự báo thời điểm filesystem chạm ngưỡng, nên dùng tốc độ giảm của usable space trên cùng FileStore. Nếu usable space hiện tại là U, mức reserve cần giữ là H và usable space đang giảm với tốc độ dương R:

\[
TimeToReserve \approx \frac{U-H}{R}
\]

Nếu chỉ có tốc độ tăng logical bytes của ứng dụng, phép tính chỉ là ước lượng sơ bộ: logical bytes không bao gồm toàn bộ metadata, snapshot, block allocation và dữ liệu của tiến trình khác. Không trộn logical growth rate với filesystem usable bytes rồi coi kết quả là dự báo chính xác.

Ví dụ:
- Usable space còn 300 GB.
- Mức reserve cần giữ là 50 GB.
- Usable space giảm trung bình 10 GB/ngày.
- Dự báo tuyến tính khoảng 25 ngày tới khi chạm reserve.

Đây là ước tính, không phải cam kết. Dự báo cần xét:
- Dung lượng dành riêng cho compaction.
- Snapshot copy-on-write có thể tăng khi source thay đổi.
- Backup staging cần thêm dung lượng.
- Reserved blocks và quota.
- Tăng trưởng theo mùa hoặc giờ cao điểm.
- Dữ liệu cũ có được retention xóa đúng hạn không.

Nên dự báo thời gian chạm ngưỡng vận hành, ví dụ khi usable space còn 15%, thay vì đợi tới zero.

## 16. Theo dõi headroom và dung lượng dự phòng

Headroom là dung lượng cần giữ để hệ thống tiếp tục vận hành trong khi xử lý dữ liệu mới và công việc nền.

Cần ước tính riêng cho:
- Ghi record bình thường.
- Append journal tới lần checkpoint tiếp theo.
- Atomic replace cần temp file và target cũ cùng tồn tại trong một khoảng.
- Compaction cần đọc segment cũ và ghi segment mới.
- Snapshot copy-on-write cần giữ block cũ.
- Backup staging cần chỗ cho artifact chưa publish.
- Recovery cần không gian để rebuild index hoặc quarantine file lỗi.

Một kho có 10% free space chưa chắc đủ nếu compaction cần thêm 40% dung lượng của segment lớn nhất. Headroom nên được tính theo thao tác tốn chỗ nhất và quy mô tối đa đã cam kết.

Có thể đặt một reserve nội bộ cho hoạt động khẩn cấp, nhưng không giả định reserved capacity của filesystem luôn dành riêng cho ứng dụng. Phải xác minh semantics của hệ điều hành và quota.

## 17. Theo dõi số lượng file tạm và orphan

File tạm là một phần bình thường của safe replace, compaction và backup staging. Rủi ro xuất hiện khi file tạm tồn tại lâu hơn trạng thái transaction cho phép.

Các metric nên có:
- Số file temp hiện tại.
- Tổng logical bytes của temp.
- Tuổi của file temp cũ nhất.
- Số file temp theo trạng thái pending/active/stale.
- Số lần cleanup thành công và thất bại.
- Số file orphan được quarantine.

Không xóa file chỉ vì tên có hậu tố .tmp hoặc tuổi vượt một ngưỡng. File có thể thuộc transaction đang chạy. Cần đối chiếu transaction ID, lock, journal hoặc manifest để xác định file không còn được tham chiếu.

Một file orphan đã xác định nên chuyển qua quy trình quarantine hoặc cleanup có audit, thay vì xóa ngay nếu cần điều tra crash.

## 18. Theo dõi journal và segment backlog

Với append-only log, các chỉ số hữu ích gồm:
- Số segment đang active.
- Số segment đã sealed nhưng chưa compact.
- Tổng bytes của segment chưa checkpoint.
- Sequence cuối đã commit.
- Sequence cuối đã được snapshot.
- Tuổi segment cũ nhất chưa được xử lý.
- Tốc độ append bytes/second.
- Tốc độ compaction bytes/second.
- Chênh lệch giữa tốc độ append và tốc độ compaction.

Nếu tốc độ append lớn hơn tốc độ compaction trong thời gian dài, backlog và dung lượng sẽ tăng. Cần cảnh báo trước khi journal chiếm hết headroom.

Không chỉ theo dõi tổng journal bytes. Một số segment rất cũ có thể bị kẹt do reference, snapshot hoặc lỗi cleanup dù tổng bytes chưa lớn.

## 19. Theo dõi backup và snapshot riêng

Không gộp dung lượng backup vào logical bytes của primary. Theo dõi riêng:
- Snapshot count.
- Snapshot bytes hoặc changed-block usage nếu provider cung cấp.
- Snapshot age.
- Backup generation count.
- Full/incremental dependency chain.
- Backup bytes theo ngày.
- Backup retention expiry.
- Backup staging bytes.
- Backup verify failures.
- Thời gian hoàn tất backup.
- Restore test gần nhất và kết quả.

Snapshot copy-on-write có thể tăng dung lượng theo lượng block thay đổi kể từ lúc chụp. Một snapshot cũ nhưng ít thay đổi có thể nhỏ; snapshot mới nhưng workload ghi nhiều có thể tăng nhanh. Theo dõi cả tuổi và dung lượng snapshot.

## 20. Theo dõi inode và giới hạn ngoài dung lượng byte

Một filesystem có thể hết inode trước khi hết byte. Điều này thường gặp khi ứng dụng tạo rất nhiều file nhỏ.

Khi hết inode, thao tác tạo file mới có thể thất bại dù FileStore vẫn báo usable bytes đáng kể. Java NIO portable không có API chung để đọc inode usage trên mọi nền tảng.

Cần lấy inode metrics từ OS exporter hoặc công cụ của filesystem khi nền tảng hỗ trợ. Trên Windows, khái niệm và giới hạn khác POSIX; theo dõi các giới hạn tương đương của volume, directory và quota.

Ngoài inode, cần theo dõi:
- File descriptor/handle đang mở.
- Quota của user hoặc project.
- Giới hạn dung lượng volume.
- Số file trong một directory nếu workload nhạy với directory size.
- Giới hạn của object storage hoặc backup service.

## 21. Thiết kế metric không tạo cardinality quá lớn

Không tạo một time series cho từng file hoặc từng record. Nếu mỗi file có label riêng, số series có thể tăng theo số file và làm hệ thống monitoring trở thành bottleneck.

Nên dùng label có tập giá trị hữu hạn:
- storage_root: primary, journal, backup.
- artifact_kind: data, index, temp, snapshot.
- environment: dev, staging, production.
- node hoặc instance theo số lượng triển khai có giới hạn.

Tránh label:
- full_path.
- file_name.
- record_id.
- request_id.
- user-provided string không giới hạn.

Nếu cần điều tra một file cụ thể, ghi path hoặc artifact ID vào structured log/audit event có sampling và retention phù hợp, không đưa vào metric label.

## 22. Chu kỳ quét và chi phí inventory

Quét toàn bộ cây file mỗi giây là cách tốn kém và có thể làm tăng tải metadata trên chính kho đang được theo dõi.

Có thể kết hợp:
- Event counter cập nhật khi ứng dụng tạo/xóa file.
- Inventory scan định kỳ để đối chiếu counter.
- Scan sâu theo lịch ít thường xuyên hơn.
- Scan theo từng partition hoặc generation.
- Kiểm kê riêng thư mục temp, quarantine và staging.
- OS exporter cho filesystem capacity và inode.

Event counter nhanh nhưng có thể lệch khi process crash sau khi thay đổi file mà chưa cập nhật metric. Inventory scan giúp reconcile nhưng tốn chi phí và không nhất quán tuyệt đối khi writer hoạt động.

Chọn chu kỳ theo quy mô kho, chi phí metadata và tốc độ tăng trưởng. Lưu scan duration để biết bản thân hoạt động monitoring có đang trở nên quá nặng.

## 23. Đảm bảo số liệu scan không bị hiểu nhầm

Một inventory result nên có:
- Scan start time.
- Scan finish time.
- Scan duration.
- Root đã quét.
- Số file và bytes.
- Số lỗi truy cập.
- Overflow flag.
- Trạng thái complete.
- Số liệu lần scan complete gần nhất.

Nếu một phần thư mục không đọc được, số file trả về chỉ là partial count. Không ghi đè authoritative gauge bằng số partial mà không gắn trạng thái. Nếu scan bị dừng giữa chừng, operator phải biết số liệu không đầy đủ.

Scan trong khi writer đang hoạt động có thể thấy file ở các thời điểm khác nhau. Với dữ liệu cần số liệu chính xác theo generation, hãy quét generation bất biến hoặc manifest đã commit thay vì toàn bộ thư mục đang biến đổi.

## 24. Dashboard capacity nên trả lời câu hỏi vận hành

Một dashboard hữu ích cần giúp operator trả lời:
- Còn bao nhiêu usable bytes trên từng storage root?
- Có bao nhiêu file và logical bytes theo artifact kind?
- Tốc độ tăng trưởng 1 giờ, 24 giờ và 7 ngày là bao nhiêu?
- Time-to-threshold còn bao lâu?
- Temp/orphan file có tăng bất thường không?
- Journal backlog có tăng nhanh hơn compaction không?
- Snapshot và backup có chiếm phần lớn dung lượng không?
- Lần inventory gần nhất có complete không?
- Scan duration và scan error có tăng không?
- Inode hoặc quota có sắp chạm giới hạn không?

Một layout dashboard có thể chia:
1. Capacity summary theo filesystem.
2. File count và logical bytes theo loại artifact.
3. Growth rate và forecast.
4. Temp/orphan/journal backlog.
5. Snapshot/backup retention.
6. Inventory health và scan errors.

Luôn hiển thị đơn vị rõ ràng: bytes, KiB, MiB, GiB hoặc TiB. Không trộn GB thập phân với GiB nhị phân trong cùng biểu đồ mà không ghi nhãn.

## 25. Thiết kế cảnh báo theo ngưỡng và xu hướng

Cảnh báo chỉ dựa vào phần trăm đầy có thể đến quá muộn nếu tăng trưởng nhanh. Nên kết hợp:
- Absolute usable bytes.
- Usable percentage.
- Time-to-threshold.
- Growth anomaly.
- File count growth.
- Inode/quota usage.
- Scan completeness và age.

Ví dụ ngưỡng minh họa:

| Mức | Điều kiện ví dụ | Hành động |
|---|---|---|
| Warning | Usable dưới 25% hoặc dự báo chạm reserve trong 14 ngày | Kiểm tra trend, retention và kế hoạch tăng capacity |
| High | Usable dưới 15% hoặc dự báo chạm reserve trong 7 ngày | Kiểm tra journal, backup, snapshot và cleanup |
| Critical | Usable dưới 8% hoặc dự báo chạm reserve trong 24 giờ | Kích hoạt quy trình capacity khẩn cấp |
| Monitoring failure | Không có scan complete quá 2 chu kỳ | Điều tra quyền truy cập, scan timeout hoặc lỗi exporter |

Các ngưỡng chỉ là ví dụ. Cần hiệu chỉnh theo dung lượng lớn nhất, thời gian cấp thêm storage, thời gian compaction và mức reserve cần cho recovery.

Cảnh báo nên có hysteresis hoặc thời gian duy trì để tránh bật/tắt liên tục quanh ngưỡng. Nhưng với nguy cơ hết chỗ trong vài phút, không trì hoãn cảnh báo chỉ để giảm noise.

## 26. Phát hiện tăng trưởng bất thường

Có thể phát hiện:
- File count tăng nhanh nhưng bytes tăng ít: có thể tạo quá nhiều file nhỏ.
- Bytes tăng nhanh nhưng file count ổn định: file log hoặc segment lớn đang tăng.
- Temp bytes tăng kéo dài: transaction bị treo hoặc cleanup lỗi.
- Journal bytes tăng nhưng snapshot/checkpoint không tiến triển: backlog.
- Backup bytes tăng đột biến: retention, deduplication hoặc backup scope thay đổi.
- Logical bytes giảm mạnh: cleanup/compaction lớn hoặc scan không đầy đủ.
- Usable bytes giảm nhanh hơn logical bytes tăng: snapshot, metadata, file khác hoặc filesystem activity ngoài store.

Đặt alert theo rate và baseline phù hợp với chu kỳ nghiệp vụ. Trước khi kết luận leak, kiểm tra scan completeness, mount boundary và thay đổi cấu hình retention.

## 27. Dự báo capacity và lập kế hoạch mở rộng

Capacity planning cần trả lời:
- Khi nào chạm reserve?
- Bao lâu để cấp thêm storage?
- Có thể giảm dung lượng bằng retention/compaction không?
- Có thể di chuyển partition sang volume khác không?
- Backup và snapshot có đang chiếm nhiều hơn dự kiến?
- Sau khi mở rộng, có cần tăng throughput hoặc IOPS không?

Dự báo tuyến tính chỉ phù hợp khi workload tương đối ổn định. Với tăng trưởng theo mùa hoặc theo chiến dịch, dùng peak window và kịch bản tải.

Nên lập ít nhất ba kịch bản:
- Normal: growth rate trung bình.
- Busy: growth rate ở percentile cao hoặc giờ cao điểm.
- Worst credible: burst đã quan sát hoặc mức tải tối đa được cam kết.

Không chờ filesystem đầy mới mở rộng. Quy trình provisioning có lead time, cần kiểm thử mount, permission, backup path và capacity mới trước khi chuyển dữ liệu.

## 28. Quy trình xử lý cảnh báo dung lượng

Khi cảnh báo xuất hiện:

1. Xác định storage root và filesystem thực tế.
2. Kiểm tra usable bytes, total bytes, quota và inode.
3. Kiểm tra inventory scan có complete không.
4. So sánh file count và logical bytes với các sample trước.
5. Phân rã theo data, journal, index, temp, snapshot và backup.
6. Xem growth rate và time-to-reserve.
7. Kiểm tra job compaction, backup, retention và cleanup.
8. Xác định file đang active hay orphan trước khi xóa.
9. Thực hiện cleanup hoặc mở rộng theo runbook đã duyệt.
10. Xác minh usable space và business operation sau xử lý.
11. Ghi incident, nguyên nhân và hành động phòng ngừa.

Không xóa journal, manifest hoặc snapshot chỉ vì chúng chiếm nhiều dung lượng. Chúng có thể cần cho recovery hoặc là dependency của backup chain.

## 29. Kiểm thử hệ thống monitoring

Monitoring cũng cần được kiểm thử:

- Tạo file và xác minh file count tăng.
- Ghi thêm bytes và xác minh logical bytes tăng.
- Xóa file và xác minh số liệu giảm ở lần inventory tiếp theo.
- Tạo symlink và xác minh scanner không đi ra ngoài root.
- Tạo file unreadable và xác minh scanErrors tăng, complete=false.
- Mô phỏng overflow hoặc giới hạn counter.
- Tạo file tạm active và orphan để kiểm tra phân loại.
- Thực hiện compaction và xác minh net growth có thể âm.
- Làm đầy test volume hoặc quota có kiểm soát để kiểm tra alert.
- Ngắt quyền đọc một thư mục để xác minh cảnh báo monitoring failure.
- Kiểm tra time-to-reserve với usable-space consumption âm, zero và dương.
- Kiểm tra dashboard không hiển thị partial scan như số liệu chính thức.

Không thử làm đầy filesystem production để kiểm tra cảnh báo. Dùng volume test, quota test hoặc metric injection.

## 30. Những nguyên tắc cần giữ trong mã nguồn

- Theo dõi file count, directory count, logical bytes và filesystem capacity riêng.
- Phân loại data, journal, index, temp, snapshot, backup và quarantine.
- Không coi logical bytes là allocated bytes.
- Không follow symbolic link khi inventory mặc định.
- Gắn trạng thái complete và scan error với mọi kết quả inventory.
- Không thay authoritative metrics bằng partial scan.
- Theo dõi usable space, unallocated space, inode và quota khi nền tảng hỗ trợ.
- Đo gross write rate cùng net growth.
- Tính time-to-reserve dựa trên trend đủ ổn định.
- Giữ headroom cho atomic replace, compaction, snapshot và recovery.
- Theo dõi temp/orphan và journal backlog riêng.
- Không tạo metric label theo từng file hoặc record.
- Dùng event counters kết hợp inventory reconciliation.
- Kiểm thử scan duration, permission failure và alert behavior.
- Chỉ cleanup file sau khi xác định trạng thái transaction và dependency.
- Định kỳ rà lại capacity forecast so với tăng trưởng thực tế.

Theo dõi số lượng tệp cho biết quy mô namespace và áp lực metadata; theo dõi dung lượng cho biết headroom mà filesystem còn cung cấp; theo dõi tốc độ tăng trưởng giúp dự báo khi nào hệ thống chạm ngưỡng vận hành. Khi kết hợp inventory có trạng thái đầy đủ, metric theo loại artifact, capacity từ FileStore/OS, growth trend và cảnh báo theo time-to-reserve, ứng dụng có thể phát hiện sớm file leak, journal backlog, snapshot phình to và nguy cơ hết chỗ trước khi thao tác ghi hoặc recovery thất bại.

