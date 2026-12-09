# Cảnh báo sớm về dung lượng thấp và giới hạn tệp mở

## 1. Vì sao cần cảnh báo trước khi storage cạn?

File store có thể ngừng ghi trước khi ứng dụng mất khả năng đọc dữ liệu. Khi filesystem hết dung lượng, thao tác append, tạo temporary file, ghi manifest hoặc publish generation mới có thể thất bại. Khi số file descriptor chạm giới hạn, ứng dụng có thể không mở được file, socket, pipe hoặc channel mới dù ổ đĩa vẫn còn nhiều chỗ trống.

Hai sự cố này thường xuất hiện sau một giai đoạn tăng dần:

- Dung lượng tăng do dữ liệu nghiệp vụ, log, backup, snapshot hoặc file tạm.
- Inode cạn dù số byte còn trống.
- File bị xóa nhưng process vẫn giữ descriptor mở nên dung lượng chưa được giải phóng.
- Channel hoặc stream không được đóng, làm số descriptor tăng dần.
- Một target ngừng nhận dữ liệu khiến spool hoặc outbox tích tụ.
- Container chạm quota ephemeral storage dù host vẫn còn dung lượng.

Cảnh báo sớm cần phát hiện xu hướng trước khi thao tác ghi thất bại. Mục tiêu không chỉ là báo “disk còn ít”, mà còn trả lời filesystem hoặc process nào đang tiến gần giới hạn, tốc độ cạn nhanh đến đâu và cần xử lý phần nào.

## 2. Phân biệt các loại giới hạn lưu trữ

Không có một chỉ số free space duy nhất phản ánh mọi giới hạn:

| Giới hạn | Ý nghĩa | Dấu hiệu khi chạm ngưỡng |
| --- | --- | --- |
| Byte capacity | Tổng dung lượng block của filesystem/volume | Ghi file thất bại vì không còn block |
| Inode capacity | Số đối tượng file/directory có thể tạo | Không tạo được file dù còn byte |
| User/project quota | Phần dung lượng hoặc inode được cấp cho user/project | Một ứng dụng bị chặn trước khi filesystem đầy |
| Container ephemeral storage | Giới hạn storage tạm của container/pod | Container bị cảnh báo, eviction hoặc write failure |
| Process file descriptor limit | Số descriptor một process được phép mở | Process không mở được file/socket mới |
| System-wide file table | Tài nguyên file handle toàn hệ điều hành | Nhiều process có thể cùng bị ảnh hưởng |
| Application pool limit | Giới hạn channel/connection do ứng dụng đặt | Pool cạn dù OS còn descriptor |

Cần monitor từng loại theo đúng boundary. Free space của filesystem không cho biết user quota còn bao nhiêu; số descriptor của một process không cho biết system-wide file table còn bao nhiêu.

## 3. Theo dõi đúng filesystem chứa data root

Đừng chỉ đo ổ đĩa chứa thư mục làm việc hiện tại. File store có thể nằm trên mount riêng, volume gắn trong container hoặc một đường dẫn được mount lại.

Các nguyên tắc:

- Lấy đường dẫn data root từ cấu hình thực tế.
- Xác định filesystem/volume chứa đường dẫn đó.
- Theo dõi riêng từng data root, log root, temp root, backup staging và quarantine root.
- Ghi nhận mount identity, filesystem type và thời điểm lấy mẫu.
- Khi mount hoặc volume thay đổi, phát hiện identity mới thay vì tiếp tục so sánh số liệu cũ.

Một path con có thể nằm trên filesystem khác với parent. Vì vậy, cần đo từng path có thể ghi dữ liệu, đặc biệt là temp directory dùng cho atomic write và compaction.

## 4. Dung lượng khả dụng khác với dung lượng chưa cấp phát

Trên Java NIO, FileStore cung cấp các giá trị:

- total space: dung lượng tổng của filesystem.
- usable space: dung lượng hiện có thể dùng cho JVM theo provider.
- unallocated space: dung lượng chưa được cấp phát trên filesystem.

Usable space có thể thấp hơn unallocated space do quyền, reserved blocks hoặc giới hạn của provider. Các giá trị này có thể không phản ánh đầy đủ quota riêng, thin provisioning hoặc giới hạn container.

Không nên tính free space bằng cách lấy total trừ kích thước thư mục do ứng dụng quản lý. Cách đó bỏ qua file khác, metadata filesystem, reserved blocks và file đã unlink nhưng vẫn đang mở.

## 5. Theo dõi inode riêng với byte capacity

Trên nhiều filesystem Unix, mỗi file hoặc directory cần inode. Một workload tạo hàng triệu file nhỏ có thể hết inode trước khi hết byte.

Ví dụ: cache, spool, segment nhỏ, temporary upload hoặc một file cho mỗi record có thể làm inode tăng nhanh.

Trên Linux:

~~~bash
df -hT /var/lib/app/data
df -i /var/lib/app/data
findmnt -T /var/lib/app/data
~~~

- df -hT cho biết dung lượng và filesystem type.
- df -i cho biết inode đã dùng và còn trống.
- findmnt -T xác định mount chứa path.

Inode semantics không giống nhau trên mọi filesystem. Windows thường không cung cấp một chỉ số inode tương đương để ứng dụng dùng theo cách portable. Hãy dùng công cụ giám sát phù hợp với nền tảng.

## 6. Quota và container có thể làm giới hạn nhỏ hơn filesystem

Một volume có thể còn hàng trăm GB nhưng process chỉ được dùng một quota nhỏ. Container cũng có thể bị giới hạn ephemeral storage bởi runtime hoặc orchestrator.

Cần theo dõi:

- User quota và group quota.
- Project quota nếu filesystem hỗ trợ.
- Persistent volume capacity và quota.
- Container writable layer.
- Kubernetes ephemeral-storage request/limit và mức sử dụng của pod/container.
- Dung lượng emptyDir, log container và image layer nếu chúng dùng chung giới hạn.
- Storage quota của dịch vụ hoặc nền tảng bên ngoài.

Không suy ra quota từ FileStore.getUsableSpace() trong mọi môi trường. Kiểm tra cả số liệu filesystem và số liệu quota/container từ control plane hoặc node agent.

## 7. Tính thời gian dự kiến đến khi cạn dung lượng

Một cảnh báo tốt cần kết hợp mức hiện tại và tốc độ tiêu thụ.

Giả sử:

- usableBytes là dung lượng còn có thể sử dụng.
- reserveBytes là phần dung lượng phải giữ lại cho recovery và hoạt động khẩn cấp.
- growthRateBytesPerSecond là tốc độ tăng sử dụng đã làm mượt.

Khi tốc độ tăng dương:

\[
timeToReserve = \frac{usableBytes - reserveBytes}{growthRateBytesPerSecond}
\]

Ví dụ: còn 40 GB, cần giữ lại 10 GB và đang tăng 1 GB mỗi giờ. Thời gian tới mức reserve còn khoảng 30 giờ.

Nếu growth rate bằng hoặc nhỏ hơn zero, không nên hiển thị ETA bằng một con số vô hạn; hãy ghi “chưa dự báo được” và tiếp tục theo dõi. ETA cần tính riêng cho từng volume và có khoảng tin cậy khi tốc độ tăng dao động mạnh.

## 8. Chọn ngưỡng cảnh báo theo cả phần trăm và số byte

Chỉ dùng phần trăm có thể bỏ lỡ volume nhỏ; chỉ dùng số GB có thể báo quá sớm trên volume lớn.

Một policy minh họa:

| Mức | Điều kiện ví dụ | Hành động |
| --- | --- | --- |
| Info | Free space giảm nhanh so với baseline | Theo dõi trend và growth source |
| Warning | Free dưới 20% hoặc ETA tới reserve dưới 24 giờ | Điều tra và lập kế hoạch giải phóng/mở rộng |
| Critical | Free dưới 10%, dưới absolute reserve hoặc ETA dưới 4 giờ | Incident và bảo vệ write path |
| Emergency | Không còn headroom cho commit/manifest/temp | Ngừng tác vụ không thiết yếu theo runbook |

Các tỷ lệ trên chỉ là ví dụ. Ngưỡng thật phải dựa vào dung lượng cần cho compaction, snapshot, atomic replacement, tốc độ ghi cao điểm và thời gian cấp thêm volume.

Dùng điều kiện kết hợp để tránh cảnh báo giả do volume lớn nhưng còn nhiều GB, hoặc volume nhỏ có tỷ lệ còn trống cao nhưng không đủ cho một lần compaction.

## 9. Headroom phải tính cả temporary write và compaction

Một thao tác ghi nguyên tử thường tạo file tạm, force file tạm rồi mới rename/replace. Trong lúc đó, file cũ và file mới có thể cùng tồn tại.

Compaction có thể cần tạo segment mới trước khi segment cũ được phép xóa. Snapshot và backup staging cũng có thể làm dung lượng tăng tạm thời.

Headroom nên bao gồm:

- Kích thước write batch lớn nhất.
- Kích thước generation/segment mới khi compaction.
- Manifest và index staging.
- WAL growth trong thời gian compaction.
- Log và audit buffer.
- Khoảng trống cho recovery hoặc repair.
- Biên an toàn cho biến động tải.

Không đặt reserve bằng một con số tùy ý. Đo peak space amplification trong workload thực tế và dùng nó làm cơ sở cho capacity policy.

## 10. File đã xóa vẫn có thể chiếm dung lượng

Trên Unix, khi một process mở file rồi file bị unlink, directory entry biến mất nhưng inode và blocks vẫn được giữ cho đến khi descriptor cuối cùng đóng.

Vì vậy, df có thể báo filesystem gần đầy trong khi du không tìm thấy file tương ứng.

Có thể kiểm tra file đã unlink nhưng còn mở bằng:

~~~bash
lsof +L1
~~~

Nếu tìm thấy, xác định process giữ descriptor, lý do file bị unlink và cách đóng resource an toàn. Không kill process tùy tiện nếu nó đang ghi dữ liệu quan trọng; ưu tiên graceful shutdown hoặc rotation đúng protocol.

Đây là một lý do cần theo dõi đồng thời dung lượng và số descriptor.

## 11. File descriptor là gì và vì sao có giới hạn?

File descriptor là một handle nhỏ mà process dùng để tham chiếu tới tài nguyên mở, phổ biến gồm:

- File và directory.
- FileChannel, InputStream, OutputStream.
- Socket và network channel.
- Pipe.
- Một số thiết bị hoặc tài nguyên hệ điều hành.

Một process thường có giới hạn số descriptor riêng. Hệ điều hành cũng có giới hạn tài nguyên file table toàn cục. Khi chạm giới hạn, thao tác open có thể thất bại dù disk còn trống.

Trên Unix, lỗi thường gặp:

- EMFILE: process đã chạm giới hạn descriptor của chính nó.
- ENFILE: system-wide file table đã cạn.

Java thường bộc lộ tình huống này qua IOException hoặc lỗi mở channel/socket tùy provider. Không nên chỉ dựa vào chuỗi exception; cần thu thập OS metric và error counter.

## 12. Phân biệt process limit và system-wide limit

Trên Linux, có thể kiểm tra:

~~~bash
ulimit -n
cat /proc/<pid>/limits
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
~~~

- ulimit -n hiển thị giới hạn soft của shell hiện tại.
- /proc/<pid>/limits cho biết giới hạn process đang chạy.
- file-nr và file-max phản ánh trạng thái file table toàn hệ thống theo kernel.

Giá trị của shell không nhất thiết giống process do systemd, container runtime hoặc service manager khởi chạy. Kiểm tra đúng PID của ứng dụng.

Với systemd, cấu hình LimitNOFILE có thể ảnh hưởng process service. Với Docker, cần kiểm tra ulimit của container. Không tăng giới hạn mà không kiểm tra memory/kernel capacity và số lượng file/socket thực tế.

## 13. Đếm descriptor đang mở trên Linux

Một process Linux thường có thư mục /proc/<pid>/fd chứa symbolic link cho các descriptor hiện mở.

Ví dụ:

~~~bash
find /proc/<pid>/fd -mindepth 1 -maxdepth 1 -type l | wc -l
ls -l /proc/<pid>/fd
~~~

Số lượng này là ảnh chụp tại một thời điểm và có thể thay đổi ngay sau khi đọc. Không chạy scan liên tục với tần suất quá cao trên process có hàng trăm nghìn descriptor.

Để tìm file đã unlink nhưng còn mở, dùng lsof +L1. Để tìm nguồn mở descriptor, có thể kết hợp lsof, procfs, application metrics và thread/heap diagnostics.

## 14. Windows handle không đồng nghĩa với Unix file descriptor

Trên Windows, process sử dụng kernel handles cho nhiều loại object: file, process, thread, event, registry key và nhiều tài nguyên khác. Tổng handle count không phải số file đang mở.

Có thể quan sát tổng handle qua Performance Monitor, Process Explorer hoặc công cụ hệ thống. PowerShell có thể xem số handle tổng quát:

~~~powershell
Get-Process -Id 1234 | Select-Object Id, ProcessName, Handles
Get-Volume | Select-Object DriveLetter, FileSystemLabel, Size, SizeRemaining
~~~

Để biết file handle cụ thể, dùng công cụ như Process Explorer hoặc Sysinternals Handle với quyền phù hợp. Không áp dụng ngưỡng descriptor Linux trực tiếp cho Windows handle count.

Ứng dụng đa nền tảng nên xuất metric theo abstraction riêng: open file channels do ứng dụng quản lý, OS file descriptors trên Unix và OS handles trên Windows.

## 15. Những nguyên nhân phổ biến làm cạn descriptor

Một số nguyên nhân thường gặp:

- Không đóng InputStream, OutputStream hoặc FileChannel.
- Mở channel trong vòng lặp và chỉ đóng khi process dừng.
- Cache channel không giới hạn.
- WatchService hoặc directory watcher không được đóng.
- Socket retry tạo connection mới nhưng bỏ quên connection cũ.
- Thread bị kẹt giữ resource.
- Error path ném exception trước khi close.
- File rotation tạo file mới nhưng writer cũ vẫn giữ file đã unlink.
- Một request mở nhiều segment cùng lúc.
- Pool không có idle eviction hoặc giới hạn kích thước.

Theo dõi descriptor theo thời gian giúp phát hiện leak: số đang mở tăng đều dù throughput và số request đồng thời ổn định.

## 16. Đóng resource bằng try-with-resources

Java nên dùng try-with-resources cho resource implement AutoCloseable:

~~~java
import java.io.IOException;
import java.io.EOFException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class SegmentReader {
    static byte[] readHeader(Path path) throws IOException {
        ByteBuffer buffer = ByteBuffer.allocate(64);

        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            int zeroReads = 0;
            while (buffer.hasRemaining()) {
                int count = channel.read(buffer);
                if (count < 0) {
                    break;
                }
                if (count == 0) {
                    if (++zeroReads > 16) {
                        throw new IOException("Không có tiến triển khi đọc header");
                    }
                    Thread.yield();
                } else {
                    zeroReads = 0;
                }
            }
        }

        int length = buffer.position();
        if (length != 64) {
            throw new EOFException("Header bị cắt: cần 64 byte, đọc được " + length);
        }
        byte[] result = new byte[length];
        buffer.flip();
        buffer.get(result);
        return result;
    }
}
~~~

Try-with-resources bảo đảm close được gọi khi block kết thúc bình thường hoặc do exception. Nếu code cần giữ channel lâu dài, ownership phải rõ: component nào tạo, component nào đóng và khi nào channel bị loại khỏi pool.

Không nuốt IOException trong close mà không ghi nhận. Close failure có thể cho biết lỗi flush hoặc lỗi resource; xử lý theo durability contract.

## 17. Giới hạn số channel đang mở trong ứng dụng

Một file store có thể có hàng nghìn segment. Mở tất cả segment cùng lúc sẽ làm tăng descriptor, memory và kernel state.

Các cách kiểm soát:

- Chỉ mở channel khi cần.
- Dùng bounded cache cho segment thường truy cập.
- Có idle timeout và eviction.
- Đóng channel khi segment được retire và không còn reader.
- Giới hạn số file mở đồng thời theo workload.
- Dùng semaphore hoặc pool để backpressure.
- Không mở file descriptor trong constructor của object có lifetime không rõ.
- Đo cache hit/miss, open/close rate và số channel active.

Nếu eviction đóng channel đang được reader dùng, có thể gây lỗi đọc. Cần reference counting, lease hoặc lifecycle protocol để chỉ đóng khi không còn borrower.

## 18. Ví dụ Java đo dung lượng của một data root

Java NIO có thể lấy FileStore chứa một path:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;
import java.time.Clock;
import java.time.Instant;
import java.util.Objects;

record DiskSnapshot(
        String root,
        String storeName,
        String storeType,
        long totalBytes,
        long usableBytes,
        long unallocatedBytes,
        Instant sampledAt) {

    static DiskSnapshot read(Path configuredRoot, Clock clock)
            throws IOException {

        Objects.requireNonNull(configuredRoot, "configuredRoot");
        Objects.requireNonNull(clock, "clock");

        if (!configuredRoot.isAbsolute()) {
            throw new IOException("Data root phải là absolute path");
        }

        Path realRoot = configuredRoot.toRealPath();
        FileStore store = Files.getFileStore(realRoot);

        return new DiskSnapshot(
                realRoot.toString(),
                store.name(),
                store.type(),
                store.getTotalSpace(),
                store.getUsableSpace(),
                store.getUnallocatedSpace(),
                Instant.now(clock));
    }

    double usableRatio() {
        if (totalBytes <= 0) {
            return Double.NaN;
        }
        return (double) usableBytes / (double) totalBytes;
    }
}
~~~

Ví dụ này đo filesystem chứa data root đã tồn tại. Không dùng path tương đối hoặc một thư mục tạm bất kỳ để đại diện cho volume dữ liệu.

FileStore API không cung cấp metric inode portable và không thay thế kiểm tra quota/container. Cần bổ sung collector của hệ điều hành hoặc nền tảng.

## 19. Ví dụ Java phát hiện dung lượng thấp

Có thể kết hợp ngưỡng tuyệt đối và tỷ lệ:

~~~java
record DiskThreshold(long criticalFreeBytes, double criticalFreeRatio) {
    DiskThreshold {
        if (criticalFreeBytes < 0
                || criticalFreeRatio < 0.0
                || criticalFreeRatio > 1.0) {
            throw new IllegalArgumentException("Threshold không hợp lệ");
        }
    }
}

final class DiskAlertPolicy {
    static boolean isCritical(
            DiskSnapshot snapshot,
            DiskThreshold threshold) {

        if (snapshot.usableBytes() <= threshold.criticalFreeBytes()) {
            return true;
        }

        double ratio = snapshot.usableRatio();
        return !Double.isNaN(ratio)
                && ratio <= threshold.criticalFreeRatio();
    }
}
~~~

Đây chỉ là policy minh họa. Trong production, nên có các mức info/warning/critical, hysteresis để tránh alert bật tắt liên tục và thời gian duy trì ngưỡng trước khi phát cảnh báo.

Không tự động xóa dữ liệu chỉ vì dung lượng thấp. Cần runbook xác định loại dữ liệu được phép rotate, archive, compact hoặc cleanup.

## 20. Đo file descriptor bằng Unix MXBean trong Java

JDK trên Unix có extension để đọc số descriptor của process:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;

import com.sun.management.UnixOperatingSystemMXBean;

record DescriptorSnapshot(long openCount, long maxCount) {
    double utilization() {
        if (maxCount <= 0) {
            return Double.NaN;
        }
        return (double) openCount / (double) maxCount;
    }
}

final class DescriptorMonitor {
    static DescriptorSnapshot readUnixProcessDescriptors() {
        OperatingSystemMXBean bean =
                ManagementFactory.getOperatingSystemMXBean();

        if (bean instanceof UnixOperatingSystemMXBean unixBean) {
            return new DescriptorSnapshot(
                    unixBean.getOpenFileDescriptorCount(),
                    unixBean.getMaxFileDescriptorCount());
        }

        throw new UnsupportedOperationException(
                "Unix file descriptor MXBean không có trên nền tảng này");
    }
}
~~~

UnixOperatingSystemMXBean là extension của JDK, không phải API Java SE portable cho mọi hệ điều hành. Trên Windows, dùng OS collector/PerfMon hoặc native integration phù hợp và phân biệt total handles với file handles.

Khi đóng gói module Java tùy chỉnh, cần bảo đảm module jdk.management được đưa vào runtime image. Nếu không, collector có thể không hoạt động dù ứng dụng chính vẫn chạy.

## 21. Theo dõi system-wide file table

Process có thể còn xa giới hạn riêng nhưng hệ điều hành đã gần cạn file table.

Trên Linux:

- file-nr cho biết số file handle đã cấp phát và các trường liên quan theo kernel.
- Trên Linux, file-nr có ba trường: số handle đã cấp phát, số handle đã cấp phát nhưng đang rảnh và giới hạn tối đa. Collector có thể ước tính số đang dùng bằng trường thứ nhất trừ trường thứ hai; cần giữ nguyên dữ liệu thô để chẩn đoán theo kernel version.
- file-max là giới hạn file handle toàn hệ thống.
- EMFILE thường chỉ process limit.
- ENFILE thường chỉ system-wide limit.

Nếu nhiều service cùng mở nhiều file/socket, lỗi có thể xuất hiện ở nhiều process cùng lúc. Khi đó chỉ tăng LimitNOFILE cho một service không giải quyết được gốc vấn đề.

Theo dõi cả process utilization và system-wide utilization. Giới hạn và semantics khác nhau theo kernel, container và nền tảng.

## 22. Bộ metrics nên thu thập

Một bộ metric tham khảo:

| Metric | Loại | Ý nghĩa |
| --- | --- | --- |
| storage_total_bytes | Gauge | Dung lượng tổng của volume |
| storage_usable_bytes | Gauge | Dung lượng khả dụng |
| storage_unallocated_bytes | Gauge | Dung lượng chưa cấp phát |
| storage_used_ratio | Gauge | Tỷ lệ dung lượng đã dùng |
| storage_inode_free | Gauge | Inode còn trống nếu nền tảng hỗ trợ |
| storage_quota_remaining_bytes | Gauge | Quota còn lại |
| storage_growth_bytes_per_second | Gauge | Tốc độ tăng sử dụng |
| storage_time_to_reserve_seconds | Gauge | Thời gian tới reserve |
| process_open_fds | Gauge | Descriptor đang mở trên Unix |
| process_max_fds | Gauge | Giới hạn descriptor process |
| process_fd_utilization | Gauge | Tỷ lệ descriptor đã dùng |
| process_open_handles | Gauge | Tổng handle process trên Windows |
| system_file_handles_in_use | Gauge | File handle đang dùng toàn hệ thống; Linux collector tính từ file-nr |
| system_file_handles_max | Gauge | Giới hạn file table toàn hệ thống nếu nền tảng hỗ trợ |
| file_open_failures_total | Counter | Lỗi mở file/channel |
| too_many_open_files_total | Counter | Lỗi EMFILE/ENFILE được phân loại |
| app_active_file_channels | Gauge | Channel do ứng dụng quản lý |
| file_channel_open_total | Counter | Tổng lần mở channel |
| file_channel_close_total | Counter | Tổng lần đóng channel |

Metric không có trên nền tảng cần được đánh dấu unsupported/absent, không giả lập giá trị zero. Ghi rõ đơn vị, nguồn collector, scrape interval và giới hạn độ chính xác.

## 23. Alert theo dung lượng và tốc độ tăng

Một alert rule nên phối hợp:

- Free bytes dưới absolute reserve.
- Free percentage dưới ngưỡng.
- Inode free thấp.
- Quota remaining thấp.
- ETA tới reserve ngắn.
- Growth rate tăng đột biến.
- Volume không còn thay đổi số liệu dù ứng dụng vẫn ghi.
- Mount chuyển read-only hoặc filesystem báo lỗi I/O.

Dùng hysteresis: ví dụ chỉ clear warning khi free space vượt ngưỡng phục hồi cao hơn ngưỡng kích hoạt một khoảng đủ lớn. Điều này tránh cảnh báo bật tắt liên tục quanh ranh giới.

Alert phải gắn với mount/path cụ thể. Một volume đầy không nên bị che bởi số trung bình của tất cả volume.

## 24. Alert theo file descriptor và handle

Các tín hiệu quan trọng:

- process_fd_utilization vượt ngưỡng.
- Số descriptor tăng đều qua nhiều chu kỳ.
- Open rate cao hơn close rate kéo dài.
- EMFILE hoặc ENFILE xuất hiện.
- FileChannel/connection pool đạt capacity.
- System-wide file table gần giới hạn.
- Windows handle count tăng bất thường hoặc open-file collector báo gần ngưỡng.

Ví dụ ngưỡng warning 70% và critical 85% có thể dùng làm điểm bắt đầu, nhưng cần căn cứ vào peak concurrency, burst và số descriptor dự phòng cho log, metrics, network và recovery.

Đừng chờ tới 100%. Ứng dụng cần descriptor để ghi log và báo lỗi; nếu cạn hoàn toàn, chính cơ chế quan sát cũng có thể bị ảnh hưởng.

## 25. Chẩn đoán dung lượng thấp

Khi alert dung lượng xuất hiện:

1. Xác định đúng mount/volume chứa path bị ảnh hưởng.
2. So sánh total, usable, unallocated và quota.
3. Kiểm tra inode.
4. Xem growth rate và ETA.
5. Tìm thư mục tăng nhanh theo loại dữ liệu.
6. Kiểm tra log, temp, backup staging, quarantine và compaction output.
7. Kiểm tra file đã unlink nhưng còn mở.
8. Xác minh có mount chuyển read-only hoặc I/O error không.
9. Dự báo headroom cho commit/compaction tiếp theo.
10. Chọn hành động theo retention và cleanup policy.

Không xóa file segment chỉ vì nó lớn hoặc cũ. Phải kiểm tra manifest, reader pin, backup và sync acknowledgement trước khi cleanup.

## 26. Chẩn đoán file descriptor tăng cao

Khi descriptor utilization tăng:

1. Xác định process và giới hạn soft/hard.
2. Đo số descriptor theo thời gian.
3. Liệt kê descriptor đang mở và loại resource.
4. Tìm file đã unlink còn mở.
5. Kiểm tra thread/request bị kẹt.
6. Kiểm tra stream/channel/socket có close đúng không.
7. Kiểm tra channel cache và connection pool.
8. Đối chiếu open/close counters.
9. Kiểm tra system-wide file table.
10. Xác định thay đổi release hoặc tải gây ra xu hướng.

Nếu descriptor tăng theo số request và không giảm sau khi request hoàn tất, nghi ngờ leak. Nếu descriptor ổn định nhưng gần limit, có thể capacity planning chưa đủ.

## 27. Vận hành trên Linux, Windows và container

Linux:

~~~bash
df -hT /var/lib/app/data
df -i /var/lib/app/data
findmnt -T /var/lib/app/data
ulimit -n
cat /proc/<pid>/limits
find /proc/<pid>/fd -mindepth 1 -maxdepth 1 -type l | wc -l
cat /proc/sys/fs/file-nr
cat /proc/sys/fs/file-max
lsof +L1
~~~

Windows PowerShell:

~~~powershell
Get-Volume | Select-Object DriveLetter, FileSystemLabel, Size, SizeRemaining
Get-Process -Id 1234 | Select-Object Id, ProcessName, Handles
~~~

Container:

- Kiểm tra volume mount thực tế từ bên trong container.
- Kiểm tra ephemeral storage quota và writable layer.
- Kiểm tra limit do runtime/orchestrator áp dụng.
- Đối chiếu số liệu trong container với node.
- Không giả định df bên trong container phản ánh quota riêng.

Lệnh và trường số liệu khác nhau theo hệ điều hành. Dùng đúng PID, đúng container và đúng mount namespace khi điều tra.

## 28. Tăng giới hạn có phải lúc nào cũng là giải pháp?

Tăng dung lượng hoặc nofile limit có thể giúp khôi phục dịch vụ, nhưng không sửa leak hay vòng đời file sai.

Trước khi tăng giới hạn, cần biết:

- Tài nguyên nào đang tăng và vì sao.
- Peak usage dự kiến sau khi tăng tải.
- Kernel/process có đủ memory và resource không.
- Các service khác có bị ảnh hưởng không.
- Có thể giảm số file/channel đang mở bằng pooling hoặc lazy open không.
- Có thể rotate/compact/archive theo policy không.
- Cần tăng quota hay mở rộng volume thật sự?

Nếu tăng nofile, cập nhật đúng boundary: systemd service, container runtime hoặc process manager. Sau thay đổi, restart/reload theo cách phù hợp và xác minh limit của PID thực tế.

Không dùng việc tăng limit để che một descriptor leak chưa được xử lý.

## 29. Runbook xử lý cảnh báo

Một runbook vận hành có thể gồm:

1. Xác định alert là byte capacity, inode, quota, descriptor hay system-wide file table.
2. Xác định service, PID, mount, container và data root.
3. Kiểm tra mức hiện tại, xu hướng và ETA.
4. Đánh giá các thao tác sắp cần headroom như compaction, snapshot và atomic publish.
5. Nếu disk thấp, dừng tác vụ không thiết yếu theo policy; giữ nguyên dữ liệu live.
6. Nếu descriptor cao, tìm resource owner và xử lý graceful.
7. Chỉ cleanup dữ liệu đã đủ điều kiện theo manifest, retention, backup và sync policy.
8. Nếu cần mở rộng volume hoặc limit, thực hiện qua quy trình quản trị.
9. Theo dõi metric sau hành động và xác minh có headroom trở lại.
10. Ghi nguyên nhân, dung lượng/descriptor đã giải phóng và biện pháp ngăn tái diễn.

Không xóa file đang mở hoặc kill process ghi dữ liệu chỉ để làm alert biến mất. Không tắt logging hoặc integrity check khi storage đang cạn mà chưa có phương án thay thế.

## 30. Checklist trước khi đưa cảnh báo vào production

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Đo đúng filesystem của data root chưa? | Mount/store identity |
| Có đo usable và unallocated không? | FileStore/OS metrics |
| Có theo dõi inode không? | Collector theo filesystem |
| Có theo dõi quota/container limit không? | Quota và orchestrator metrics |
| Có reserve cho atomic write/compaction không? | Peak space amplification |
| Có growth rate và ETA không? | Time series ổn định |
| Có theo dõi file đã unlink còn mở không? | Diagnostic runbook |
| Có đo descriptor process không? | JMX/procfs/OS collector |
| Có theo dõi system-wide file table không? | Kernel metrics |
| Windows handle có phân biệt file handle không? | OS collector phù hợp |
| Có metric open/close và active channel không? | Instrumentation ứng dụng |
| Có cảnh báo trước 100% không? | Warning/critical headroom |
| Có hysteresis và alert theo từng volume không? | Alert rules |
| Có kiểm thử descriptor leak và disk-full không? | Failure test |
| Runbook có bảo vệ dữ liệu live không? | Cleanup/retention checks |
| Đã xác minh limit sau deploy chưa? | PID/container runtime evidence |

Cảnh báo dung lượng thấp và giới hạn file mở cần theo dõi đúng tài nguyên mà file store thực sự sử dụng: byte capacity, inode, quota, container storage, descriptor của process và file table toàn hệ thống. Khi đo thêm tốc độ tăng, thời gian tới reserve, open/close rate và lỗi EMFILE/ENFILE; đặt ngưỡng theo headroom cần cho atomic write, compaction và recovery; rồi gắn cảnh báo với runbook có kiểm tra retention và ownership, hệ thống có thể xử lý sớm trước khi storage hoặc file handle exhaustion làm gián đoạn đường ghi và khả năng phục hồi.
