# Kiểm soát dung lượng log, heap dump và bản ghi chẩn đoán

## 1. Vì sao dung lượng chẩn đoán cần ngân sách riêng?

Log, heap dump, thread dump, JFR recording, core dump và file tạm đều hữu ích khi vận hành ứng dụng. Nhưng chúng có thể tăng rất nhanh, đặc biệt khi hệ thống gặp sự cố. Một heap dump có thể gần bằng dung lượng heap đang dùng hoặc lớn hơn tùy nội dung và định dạng; core dump có thể phản ánh phần lớn không gian địa chỉ tiến trình; log retry hoặc stack trace lặp có thể tăng hàng GB trong thời gian ngắn.

Nếu không đặt ngân sách và retention, hoạt động chẩn đoán có thể làm đầy filesystem, khiến ứng dụng không ghi được dữ liệu nghiệp vụ, không tạo được dump tiếp theo hoặc không khởi động được. Trong container, file tạm và log có thể cùng tiêu thụ ephemeral storage của container/node. Một volume dùng chung còn có thể khiến một service làm cạn dung lượng của service khác.

Trong module **RUNTIME_RESOURCE_MANAGEMENT**, dung lượng đĩa là tài nguyên runtime cần được cấp ngân sách, theo dõi và thu hồi. Phải quản lý đồng thời:

- Dung lượng byte còn trống trên từng filesystem/volume.
- Số inode hoặc số file còn có thể tạo.
- Kích thước log hiện tại, archive và file đang chờ nén.
- Dung lượng dự phòng để ghi heap dump, JFR, core dump hoặc thread dump.
- Dung lượng và tuổi của file tạm, file upload, file export và cache.
- Tốc độ ghi, latency I/O và ảnh hưởng tới workload đang chạy.

Mục tiêu là để chẩn đoán có thể diễn ra khi cần, nhưng không biến sự cố ứng dụng thành sự cố hết dung lượng lưu trữ.

## 2. Lập disk budget theo filesystem

Không nên lập một con số tổng cho toàn máy rồi giả định mọi file đều dùng chung dung lượng. Log, temporary directory, application data, container writable layer và volume mount có thể nằm trên các filesystem khác nhau, mỗi nơi có quota và giới hạn riêng.

Một mô hình ngân sách:

\[
D_{required} =
D_{active\ logs} + D_{archives} + D_{temp} +
D_{heap\ dumps} + D_{JFR} + D_{core} +
D_{application} + D_{headroom}
\]

Đây là mô hình lập kế hoạch, không phải công thức accounting của hệ điều hành. Cần lập bảng theo từng mount point và xác định filesystem nào chứa từng nhóm file.

| Nhóm file | Nguồn tăng dung lượng | Chính sách cần có |
|---|---|---|
| Active logs | Request, error, audit và debug logs | Rotation, giới hạn mức log, retention |
| Archived logs | File đã rotate, file nén | max history, total size cap, offload |
| Heap dump | OOM hoặc yêu cầu điều tra | Dự phòng theo heap size, giới hạn số bản |
| JFR recording | Profiling, incident capture | Thời lượng, max size, retention |
| Core dump | Crash native/JVM hoặc OS | Core limit, quota, quyền truy cập |
| Thread dump | Chụp thủ công hoặc automation | Số lần, kích thước, retention |
| Temp files | Upload, export, sort, cache | TTL, owner, cleanup và quota |
| Application data | File nghiệp vụ, index, spool | Quota và lifecycle riêng |

### 2.1. Dự phòng cho tình huống sự cố

Dung lượng bình thường không đủ để quyết định filesystem có an toàn hay không. Khi OOM hoặc crash, heap dump/core dump có thể cần nhiều GB ngay lập tức. Hãy ước lượng dung lượng theo cấu hình và workload thực tế, rồi giữ headroom đủ để ghi artifact lớn nhất cần thu thập.

Ví dụ giả định:

| Hạng mục | Dung lượng dự kiến |
|---|---:|
| Active logs | 2 GiB |
| Log archives sau nén | 8 GiB |
| Temp/export đang chạy | 4 GiB |
| Một heap dump | 6 GiB |
| JFR và thread dump | 1 GiB |
| Headroom vận hành | 5 GiB |
| Tổng ngân sách tham khảo | 26 GiB |

Các số trên chỉ minh họa cách cộng ngân sách. Heap dump thực tế có thể lớn hơn dự kiến, log compression có thể tạm thời cần chỗ cho cả file gốc lẫn file nén, và file tạm có thể tăng theo concurrency. Phải kiểm tra kích thước thật trong môi trường đại diện.

### 2.2. Headroom và thời gian tới ngưỡng đầy

Theo dõi không chỉ phần trăm sử dụng mà cả tốc độ tiêu thụ. Một volume còn 30% nhưng tăng 2 GiB mỗi phút có thể sắp đầy trước khi người vận hành kịp phản ứng.

Có thể ước lượng:

\[
T_{to\ full} \approx
\frac{D_{available} - D_{reserve}}{R_{growth}}
\]

Trong đó:

- \(D_{available}\) là dung lượng hiện còn.
- \(D_{reserve}\) là phần headroom phải giữ lại.
- \(R_{growth}\) là tốc độ tăng dung lượng theo byte/giây hoặc byte/giờ.

Ước lượng này cần dùng tốc độ tăng theo cửa sổ phù hợp và tính cả burst. Nếu growth rate bằng 0 hoặc âm, không diễn giải kết quả như một bảo đảm. Dùng cảnh báo theo cả ngưỡng tuyệt đối, phần trăm và thời gian dự kiến tới full.

## 3. Theo dõi dung lượng và inode

Dung lượng byte và inode là hai giới hạn khác nhau. Filesystem có thể còn nhiều GB nhưng không tạo thêm file được vì inode đã cạn, đặc biệt khi ứng dụng tạo hàng triệu file nhỏ hoặc temp file không được cleanup.

Trên Linux, các lệnh chẩn đoán thường dùng:

~~~bash
df -h
df -i
du -xhd1 /var/log
du -xhd1 /tmp
find /var/log -type f -printf '%s %p\n' | sort -nr | head
~~~

Ý nghĩa:

- **df -h** xem dung lượng block theo filesystem.
- **df -i** xem inode còn lại.
- **du** tìm thư mục tiêu thụ dung lượng.
- Lệnh liệt kê file lớn giúp tìm artifact bất thường, nhưng cần cẩn thận với mount point và quyền truy cập.

Trên Windows, có thể kiểm tra volume bằng công cụ quản trị storage hoặc PowerShell:

~~~powershell
Get-Volume
Get-ChildItem -LiteralPath 'C:\app\logs' -File -Recurse |
    Sort-Object Length -Descending |
    Select-Object -First 20 FullName, Length
~~~

Các lệnh chỉ là ví dụ theo nền tảng. Trong production, cần dùng công cụ có quyền phù hợp, giới hạn phạm vi quét và tránh chạy truy vấn filesystem quá nặng trong lúc hệ thống đang quá tải.

### 3.1. Theo dõi theo mount point

Dashboard nên có một dòng riêng cho mỗi filesystem quan trọng:

- Total bytes và available bytes.
- Used percentage và reserved/headroom.
- Inode used/available.
- Tốc độ tăng theo thời gian.
- I/O throughput, latency và queue depth nếu có.
- Top directory hoặc file category theo dung lượng.

Không cộng dung lượng của các mount point thành một con số rồi bỏ qua quota riêng. Một filesystem log đầy không thể dùng phần trống của filesystem data nếu hai mount độc lập.

### 3.2. Dung lượng trống không đồng nghĩa I/O khỏe

Filesystem còn nhiều chỗ nhưng storage latency có thể rất cao do IOPS saturation, writeback hoặc thiết bị lỗi. Ngược lại, I/O có thể nhanh nhưng dung lượng sắp đầy.

Theo dõi cả dung lượng, inode và I/O latency. Với log ghi đồng bộ hoặc heap dump lớn, write latency cao có thể làm request chậm hoặc kéo dài thời gian xử lý OOM.

## 4. Log rotation và retention

Log file tăng liên tục nếu không có rotation. Rotation chia log thành các file theo thời gian hoặc kích thước để giới hạn file active và hỗ trợ retention.

Một chính sách log thường có:

- Max size của file active.
- Chu kỳ rotate theo thời gian.
- Số bản archive hoặc số ngày giữ.
- Tổng dung lượng tối đa của archive.
- Nén archive và giới hạn số tác vụ nén đồng thời.
- Quy tắc xóa hoặc offload file cũ.
- Hành vi khi filesystem gần đầy hoặc không ghi được.

### 4.1. Rotation theo kích thước và thời gian

Rotation theo thời gian dễ đối chiếu sự kiện với ngày/giờ. Rotation theo kích thước tránh một file tăng vô hạn khi traffic đột biến. Kết hợp hai điều kiện giúp kiểm soát tốt hơn.

Ví dụ cấu hình minh họa cho Logback:

~~~xml
<appender name="ROLLING" class="ch.qos.logback.core.rolling.RollingFileAppender">
    <file>/var/log/my-service/application.log</file>
    <rollingPolicy class="ch.qos.logback.core.rolling.SizeAndTimeBasedRollingPolicy">
        <fileNamePattern>/var/log/my-service/application.%d{yyyy-MM-dd}.%i.log.gz</fileNamePattern>
        <maxFileSize>100MB</maxFileSize>
        <maxHistory>14</maxHistory>
        <totalSizeCap>5GB</totalSizeCap>
    </rollingPolicy>
    <encoder>
        <pattern>%date %-5level [%thread] %logger - %msg%n</pattern>
    </encoder>
</appender>
~~~

Cấu hình cần được kiểm tra theo phiên bản Logback và cấu trúc appender thực tế. **maxHistory** giới hạn lịch sử theo chu kỳ, còn **totalSizeCap** đặt giới hạn tổng archive theo contract của rolling policy. Các bản archive đang được nén hoặc file active vẫn cần tính trong disk budget.

Không đặt giới hạn archive bằng đúng headroom cần cho heap dump. Hai nhóm file phải có quota hoặc reserve đủ độc lập.

### 4.2. Rotation do ứng dụng và rotation bên ngoài

Có hai cách thường gặp:

- **Application-managed rotation:** logging framework tự rotate file mà nó quản lý.
- **External rotation:** hệ điều hành hoặc agent đổi tên/xoay file, ví dụ logrotate.

Không nên để cả hai cơ chế cùng quản lý một file nếu chưa thiết kế rõ. External rotation trên Unix có thể rename file đang mở; process tiếp tục ghi qua file descriptor cũ cho tới khi đóng/mở lại. File đã rename có thể vẫn tăng và không còn xuất hiện dưới tên active. Trên Windows, hành vi rename/delete file đang mở thường khác và có thể bị từ chối tùy sharing mode.

Nếu dùng external rotation, cấu hình cơ chế reopen signal hoặc logger reopen phù hợp. Nếu framework tự quản lý rotation, không cho công cụ bên ngoài xóa file đang được appender giữ mở.

### 4.3. Compression cũng tiêu thụ dung lượng

Khi nén archive, file gốc và file nén có thể cùng tồn tại trong một khoảng thời gian. Nếu nhiều file được nén đồng thời, peak disk usage có thể lớn hơn dung lượng archive cuối cùng.

Giới hạn số tác vụ nén, đặt thư mục staging cùng filesystem nếu cần atomic rename, và chỉ xóa file gốc sau khi file nén hoàn tất, được xác minh và đóng. Nếu nén thất bại, giữ hoặc chuyển file gốc theo policy; không xóa dữ liệu duy nhất còn lại.

### 4.4. Kiểm soát log volume từ ứng dụng

Rotation không sửa được việc ứng dụng ghi log quá nhiều. Cần:

- Chọn log level theo môi trường và loại component.
- Tránh log nguyên payload hoặc stack trace lặp trong retry loop.
- Rate-limit hoặc aggregate log lặp khi dependency lỗi.
- Dùng sampling cho log debug có tần suất cao.
- Không bỏ log audit/security bắt buộc chỉ để giảm dung lượng.
- Tránh recursive logging khi appender gặp lỗi ghi file.

Khi disk full, logger ghi lỗi ra chính logger có thể tạo vòng lặp. Nên có fallback an toàn như stderr hoặc telemetry ngoài volume bị lỗi, với giới hạn tần suất và không làm request thread block vô hạn.

## 5. Heap dump: artifact lớn và nhạy cảm

Heap dump giúp phân tích object graph, retained size, memory leak và trạng thái heap tại một thời điểm. Nó có thể rất lớn và chứa dữ liệu nhạy cảm như token, session, email, payload request hoặc thông tin nghiệp vụ.

HotSpot có thể tự tạo heap dump khi OutOfMemoryError:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/diagnostics/heap
~~~

Có thể yêu cầu dump thủ công bằng công cụ của JDK:

~~~bash
jcmd <pid> GC.heap_dump /var/diagnostics/heap/heap-incident.hprof
~~~

Cú pháp và khả năng cụ thể phụ thuộc JDK/vendor/version; kiểm tra trợ giúp của jcmd trên runtime đang chạy. Heap dump có thể tạo pause đáng kể, gây I/O lớn và cần dung lượng gần với dữ liệu heap được dump. Không đặt đường dẫn vào filesystem nhỏ hoặc volume đã gần đầy.

### 5.1. Dự phòng dung lượng cho heap dump

Trước khi bật tự động dump trong production, xác định:

- Xmx và heap occupancy thường gặp.
- Kích thước dump thực tế từ workload đại diện.
- Có bao nhiêu JVM/container có thể dump cùng lúc.
- Dump có được tạo trên local ephemeral storage hay persistent volume.
- Có cần copy/offload dump sang nơi lưu trữ riêng không.
- Giới hạn retention và quy trình xóa sau phân tích.

Nếu nhiều replica OOM đồng thời, tất cả có thể cố ghi dump vào cùng volume. Một heap dump đơn lẻ có thể vừa đủ chỗ nhưng nhiều dump đồng thời sẽ làm volume đầy. Cần quota, giới hạn số dump và quy trình điều phối incident.

### 5.2. Heap dump path và quyền truy cập

Đặt heap dump vào thư mục diagnostics riêng, có quyền truy cập giới hạn. Không lưu dump trong thư mục public, web root hoặc volume được chia sẻ rộng rãi. Cần encryption at rest và access audit theo chính sách dữ liệu của tổ chức.

Tên file nên có service, instance, timestamp và incident ID không chứa dữ liệu cá nhân. Ví dụ:

~~~text
heap-checkout-api-pod-a1b2-2026-12-04T103000Z.hprof
~~~

Không ghi heap dump vào cùng filesystem mà ứng dụng cần để ghi database journal hoặc critical state nếu hết dung lượng có thể làm hỏng hoạt động nghiệp vụ.

### 5.3. Dump lỗi hoặc thiếu chỗ

Nếu dump bị gián đoạn do disk full, file có thể không hoàn chỉnh và không phân tích được. Không tự động retry liên tục: retry heap dump có thể tiếp tục tiêu thụ CPU, I/O và dung lượng trong lúc JVM đang OOM.

Ghi nhận rõ trạng thái dump thành công/thất bại, dung lượng còn lại và lỗi. Chỉ giữ artifact đã hoàn tất theo quy trình; file dở dang phải được đánh dấu và cleanup sau khi xác nhận không còn writer nào sử dụng.

## 6. JFR recording, thread dump và core dump

### 6.1. Java Flight Recorder

JFR thường nhỏ hơn heap dump nhưng recording kéo dài hoặc event volume cao vẫn có thể tạo file lớn. Có thể giới hạn thời lượng và dung lượng recording.

Ví dụ:

~~~bash
jcmd <pid> JFR.start name=incident settings=profile duration=5m maxsize=256m filename=/var/diagnostics/jfr/incident.jfr
~~~

Hoặc dump recording đang chạy:

~~~bash
jcmd <pid> JFR.dump name=incident filename=/var/diagnostics/jfr/incident-snapshot.jfr
~~~

Lệnh và option phụ thuộc JDK. Kiểm tra trợ giúp JFR của jcmd và tài liệu runtime trước khi dùng. Với recording liên tục, cấu hình max size, retention hoặc repository directory phù hợp; không để recording mặc định ghi vô hạn vào filesystem không được giám sát.

### 6.2. Thread dump

Thread dump thường nhỏ hơn heap dump nhưng chụp lặp lại quá thường xuyên, đặc biệt với nhiều virtual thread, có thể tạo file lớn. Dùng số lượng snapshot có chủ đích và khoảng cách đủ để so sánh tiến triển.

Ví dụ trên JDK hỗ trợ:

~~~bash
jcmd <pid> Thread.dump_to_file -format=plain /var/diagnostics/threads/threads-01.txt
~~~

Nếu cần phân tích virtual thread ở quy mô lớn, dùng định dạng dump phù hợp JDK thay vì giả định mọi thread dump truyền thống đều chứa toàn bộ virtual thread. Đặt giới hạn số bản và xóa theo retention.

### 6.3. Core dump

Core dump có thể rất lớn vì chứa trạng thái bộ nhớ tiến trình tại thời điểm crash. Dung lượng phụ thuộc kích thước address space, cấu hình core limit, OS và cách dump được lọc.

Cần xác định:

- Core dump được ghi ở đâu và process nào chịu trách nhiệm.
- Core size limit và giới hạn dung lượng volume.
- Chính sách đặt tên, retention và upload.
- Có loại trừ mapping hoặc vùng memory nào theo cấu hình OS hay không.
- Quyền truy cập, encryption và thời hạn lưu.
- Hành vi khi không đủ chỗ ghi core.

Không bật core dump vô hạn trên node/container có ephemeral storage nhỏ. Core dump có thể chứa secrets tương tự heap dump.

## 7. Temp file và vòng đời cleanup

Temp file thường được tạo trong upload, export, sort, unpack, compile, report generation hoặc ghi file thay thế an toàn. Nếu không có ownership và cleanup policy, temp file có thể tồn tại sau khi request hoàn tất, sau crash hoặc sau khi pod bị terminate.

Một temp file cần có:

- Owner/component tạo file.
- Thời điểm tạo và mục đích.
- Thư mục chứa và quota.
- Trạng thái đang ghi, hoàn tất hay chờ publish.
- TTL/retention.
- Quy tắc cleanup khi success, failure, cancellation và process restart.

### 7.1. Tạo temp file bằng Java NIO

Dùng API tạo file tạm để tránh tự tạo tên file dựa trên timestamp hoặc counter dễ đụng nhau:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

Path createTemp(Path tempDirectory) throws IOException {
    return Files.createTempFile(
        tempDirectory,
        "checkout-export-",
        ".tmp");
}
~~~

Thư mục temp nên được cấu hình rõ ràng theo service hoặc workload. Không mặc định rằng property **java.io.tmpdir** có dung lượng đủ lớn hoặc nằm trên filesystem riêng. Trong container, thư mục này có thể nằm trong writable layer hoặc volume ephemeral.

Tạo temp file trong thư mục chỉ cho service truy cập. Quyền file/directory nên theo nguyên tắc least privilege; nếu cần POSIX permission cụ thể, dùng FileAttribute khi tạo và kiểm tra hỗ trợ của filesystem/provider.

### 7.2. Cleanup bằng try/finally

Nếu file chỉ cần tồn tại trong thời gian một thao tác, xóa trong finally:

~~~java
Path temp = Files.createTempFile(tempDirectory, "export-", ".tmp");

try {
    generateExport(temp);
    uploadOrConsume(temp);
} finally {
    Files.deleteIfExists(temp);
}
~~~

Ví dụ này chỉ phù hợp khi mọi consumer đã hoàn tất trước khi finally chạy. Nếu file được bàn giao cho task bất đồng bộ khác, ownership phải được chuyển rõ ràng và file chỉ được xóa sau khi consumer cuối cùng kết thúc.

Nếu cleanup thất bại, ghi metric/log có giới hạn và để janitor xử lý sau. Không nuốt lỗi cleanup một cách im lặng.

### 7.3. Vì sao deleteOnExit không đủ?

**File.deleteOnExit()** chỉ đăng ký xóa khi JVM kết thúc bình thường theo cơ chế shutdown hook. Nó không bảo đảm cleanup khi process bị kill -9, crash, node mất điện hoặc container bị loại bỏ đột ngột.

Trong server sống lâu, đăng ký hàng triệu file với deleteOnExit còn giữ metadata đăng ký trong bộ nhớ JVM cho đến khi process kết thúc. Không dùng nó như chiến lược temp file lifecycle cho request hoặc batch workload lớn.

### 7.4. Cleanup khi process restart

Cleanup lúc shutdown không đủ vì shutdown có thể không chạy. Cần một janitor chạy khi service khởi động hoặc định kỳ, nhưng phải tránh xóa file đang được process khác sử dụng.

Một chính sách an toàn có thể dựa trên:

- Prefix riêng cho component.
- Thư mục riêng cho mỗi instance hoặc job.
- File metadata/manifest ghi owner, creation time và state.
- TTL lớn hơn thời gian chạy tối đa hợp lệ.
- Lock/lease hoặc trạng thái active để phân biệt file đang dùng.
- Xóa theo batch có giới hạn, không quét/xóa toàn bộ một lúc.

Không xóa chỉ vì file có phần mở rộng .tmp. Có thể có file đang được upload hoặc file nghiệp vụ dùng suffix đó.

## 8. Ghi file tạm rồi publish

Một pattern phổ biến là ghi vào temp file rồi move sang tên chính sau khi hoàn tất. Nó tránh để reader nhìn thấy file đích ở trạng thái đang ghi dở, nếu filesystem hỗ trợ atomic move.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

void publish(Path target, String content) throws IOException {
    Path directory = target.toAbsolutePath().getParent();
    Path temp = Files.createTempFile(directory, ".publish-", ".tmp");
    boolean moved = false;

    try {
        byte[] bytes = content.getBytes(StandardCharsets.UTF_8);

        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        Files.move(temp, target, StandardCopyOption.ATOMIC_MOVE);
        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

Các điểm cần hiểu:

- Temp file được tạo trong cùng thư mục để tăng khả năng cùng filesystem.
- Ghi được lặp đến khi ByteBuffer hết dữ liệu.
- Force yêu cầu đồng bộ nội dung và metadata của file tạm.
- Atomic move yêu cầu namespace update nguyên tử nếu provider hỗ trợ.
- Nếu atomic move không được hỗ trợ, thao tác có thể ném AtomicMoveNotSupportedException; không tự động bỏ atomic option rồi tuyên bố vẫn có cùng bảo đảm.
- Nếu target đã tồn tại, semantics thay thế khi kết hợp atomic move phụ thuộc provider; ví dụ dùng target mới chưa tồn tại. Cần thiết kế riêng nếu phải atomic replace file hiện hữu.
- Force file không tự bảo đảm directory entry sau mất điện; yêu cầu đó có thể cần cơ chế native/platform-specific.
- Finally xóa temp nếu publish thất bại, nhưng nếu process bị kill thì janitor vẫn cần xử lý file sót.

Đây là pattern minh họa cho file publish. Với dữ liệu quan trọng, cần protocol recovery và kiểm thử trên filesystem thật.

## 9. Dung lượng tạm trong upload, export và xử lý archive

Temp storage thường tăng theo concurrency và kích thước dữ liệu, không chỉ theo số request.

Một ước lượng ban đầu:

\[
D_{temp,peak} \approx
N_{concurrent} \times S_{temp,per\ task} + D_{stale}
\]

Trong đó \(N_{concurrent}\) là số tác vụ đồng thời, \(S_{temp,per\ task}\) là dung lượng temp cực đại mỗi task và \(D_{stale}\) là file sót từ task thất bại hoặc process cũ.

Ví dụ, 20 export đồng thời, mỗi export cần 500 MiB staging, có thể cần khoảng 10 GiB trước khi tính headroom và stale files. Nếu export nén hoặc giải nén, cần tính cả input, output và staging cùng tồn tại.

### 9.1. Giới hạn upload trước khi ghi temp

Kiểm tra Content-Length nếu có nhưng không chỉ dựa vào header vì request streaming/chunked có thể không khai báo hoặc khai báo sai. Đếm byte thực tế khi nhận và dừng khi vượt giới hạn.

Giới hạn cần áp dụng ở nhiều tầng:

- Max upload size theo request.
- Max số upload đồng thời.
- Max tổng dung lượng staging.
- Max thời gian upload và idle timeout.
- Max số file và archive entry.
- Max kích thước sau giải nén để tránh archive bomb.
- Quota theo tenant hoặc người dùng nếu phù hợp.

Khi vượt giới hạn, hủy request, đóng stream và xóa temp file theo ownership. Không tiếp tục ghi vào filesystem rồi mới kiểm tra dung lượng sau khi đã cạn.

### 9.2. Giới hạn export và batch job

Export lớn nên ghi theo stream/chunk thay vì giữ toàn bộ nội dung trong heap. Tuy nhiên, streaming ra temp file vẫn tiêu thụ disk. Cần giới hạn số export đồng thời, TTL của kết quả, dung lượng mỗi file và tổng staging.

Nếu người dùng tải file sau khi job hoàn tất, xác định thời gian giữ artifact và cách xóa sau khi tải hoặc hết hạn. Không giữ file vô hạn chỉ vì không biết client đã tải xong hay chưa.

## 10. Log và temp file trong container

Trong container, các vị trí như /tmp, application working directory và stdout/stderr có thể có storage semantics khác nhau.

- Ghi file trong writable layer có thể tiêu thụ ephemeral storage của container/node.
- **emptyDir** thường là storage tạm gắn với vòng đời Pod; loại medium và quota ảnh hưởng cách accounting.
- **emptyDir** dùng memory medium tiêu thụ memory budget, không phải disk budget thông thường.
- Persistent volume có quota, capacity và lifecycle riêng.
- Log stdout/stderr có thể được runtime/agent thu thập và lưu ở tầng node; ứng dụng không trực tiếp quản lý retention của file log đó.
- Heap dump trong container cần volume mount có đủ dung lượng và quyền ghi.

Trong Kubernetes, có thể đặt ephemeral-storage request/limit và giới hạn size cho volume tạm theo cấu hình hỗ trợ. Khi vượt limit hoặc node pressure, container/Pod có thể bị eviction. Chi tiết accounting phụ thuộc runtime, filesystem layout và phiên bản Kubernetes; không suy luận từ dung lượng trong container filesystem đơn lẻ.

### 10.1. Chọn nơi lưu diagnostics

Ưu tiên một đường dẫn diagnostics được mount có quota và retention riêng. Không đặt heap dump cạnh database data hoặc file quan trọng nếu cùng volume có thể bị lấp đầy.

Nếu dump được offload lên object storage, hãy giới hạn số upload đồng thời, timeout, retry và local staging. Chỉ xóa local artifact sau khi upload được xác nhận và checksum/metadata đã được kiểm tra theo policy.

### 10.2. Log stdout hay file?

Trong môi trường container, ghi log ra stdout/stderr thường giúp runtime hoặc log agent quản lý collection và rotation. Tuy nhiên, dung lượng vẫn bị tiêu thụ ở node hoặc backend logging; ứng dụng cần phối hợp retention và quota ở tầng platform.

Nếu ghi file trong container, cần xác định ai rotate, ai thu thập, ai xóa và file nằm trên filesystem nào. Tránh vừa ghi file vừa ghi stdout cùng toàn bộ nội dung nếu không có nhu cầu rõ ràng vì có thể nhân đôi dung lượng.

## 11. Memory-mapped file và dung lượng đĩa

Memory mapping ánh xạ một vùng file vào không gian địa chỉ của process. Nó không tạo một bản sao file mới chỉ vì ứng dụng gọi map. Dung lượng file trên filesystem vẫn được tính theo kích thước file; các trang file-backed được nạp vào RAM/page cache khi được truy cập.

Cần phân biệt:

- **Disk usage:** kích thước file và block filesystem đang cấp phát.
- **Virtual address space:** vùng địa chỉ process dành cho mapping.
- **Resident pages/page cache:** trang file-backed hiện có trong RAM.
- **Temporary mapped file:** file tạm vẫn chiếm dung lượng đĩa cho tới khi xóa và filesystem thu hồi block.
- **Deleted-but-open file:** file đã bị unlink khỏi directory nhưng descriptor/mapping còn mở; block có thể vẫn bị giữ cho tới khi handle cuối cùng đóng.

Vì vậy, xóa tên file không phải lúc nào cũng giải phóng ngay dung lượng nếu process còn giữ file descriptor hoặc mapping. Trên Linux, có thể thấy tình huống file bị xóa nhưng vẫn mở qua **lsof +L1** hoặc kiểm tra **/proc/<pid>/fd**; công cụ tương đương phụ thuộc hệ điều hành.

### 11.1. Mapped file và page cache

Một file 10 GiB có thể được map mà không làm toàn bộ 10 GiB trở thành resident ngay. Nhưng file vẫn chiếm disk blocks và working set được truy cập có thể làm page cache/RSS tăng.

Không tính mapped file hai lần trong disk budget chỉ vì nó được map. Đồng thời, không bỏ qua disk usage của file backing. Nếu ứng dụng tạo file mapping tạm, phải cleanup file sau khi mọi mapping/handle không còn sử dụng.

### 11.2. Xóa file đang được map

Trên Unix-like systems, unlink một file đang mở có thể xóa directory entry nhưng dữ liệu vẫn tồn tại cho đến khi mọi descriptor/mapping liên quan được giải phóng. Trên Windows, xóa hoặc rename file đang mở có thể bị chặn tùy sharing mode.

Không dùng unlink như một cơ chế portable để giải phóng mapped temp file ngay lập tức. Đóng/unmap theo lifecycle của API, rồi xóa file theo semantics của nền tảng. Với MappedByteBuffer truyền thống, unmap không có API portable rõ ràng; với MemorySegment/Arena trên JDK hiện đại, scope đóng giúp quản lý vòng đời mapping tường minh hơn.

## 12. Xử lý khi filesystem gần đầy hoặc đã đầy

Ứng dụng cần hành vi có kiểm soát khi write thất bại do hết dung lượng. Không phải mọi lỗi ghi đều là ENOSPC; có thể gặp quota exceeded, inode exhaustion, permission error hoặc I/O error.

Một quy trình ứng dụng:

1. Dừng hoặc từ chối các công việc tạo file không thiết yếu.
2. Giữ khả năng ghi dữ liệu critical và log cảnh báo tối thiểu nếu còn nơi lưu.
3. Không retry ghi liên tục trong vòng lặp.
4. Dừng tạo heap dump/JFR lặp lại nếu filesystem đã hết chỗ; ghi nhận capture failure.
5. Cleanup temp file chỉ thuộc ownership của component và chắc chắn không còn được sử dụng.
6. Offload hoặc xóa archive theo retention đã phê duyệt.
7. Phát cảnh báo qua kênh không phụ thuộc filesystem đang đầy.
8. Khôi phục admission khi dung lượng và inode đã về mức an toàn.

Không xóa log audit hoặc dữ liệu nghiệp vụ chỉ để giải phóng chỗ nếu chưa có policy. Không xóa file đang được process khác ghi hoặc đang được phân tích. Cần ghi lại file nào được dọn, vì sao và bao nhiêu dung lượng đã thu hồi.

### 12.1. Tránh logging failure loop

Khi appender không ghi được log, một số cấu hình có thể liên tục báo lỗi qua logger. Nếu lỗi appender lại được gửi qua chính appender đó, có thể tạo vòng lặp hoặc tiêu thụ CPU.

Thiết kế fallback có giới hạn:

- Thông báo lỗi ra stderr hoặc kênh độc lập.
- Rate-limit thông báo lặp.
- Không log nguyên stack trace cho mỗi lần write thất bại.
- Có metric cho appender failure và dropped log.
- Xác định log nào có thể drop và log nào cần durable audit path riêng.

### 12.2. Không dựa vào kiểm tra dung lượng trước khi ghi

API như **FileStore.getUsableSpace()** hữu ích cho telemetry và admission heuristic, nhưng kết quả có thể thay đổi ngay sau khi đọc. Nhiều thread/process có thể cùng thấy còn chỗ rồi cùng ghi vượt quota.

Luôn xử lý lỗi thật từ write/flush/force. Nếu cần reserve dung lượng cho dump hoặc transaction, thiết kế quota/reservation ở tầng ứng dụng hoặc storage; không chỉ dựa vào một lần gọi getUsableSpace().

## 13. Retention, cleanup và offload

Retention nên dựa trên loại artifact và mục đích sử dụng. Log audit, application log, heap dump, JFR và temp export không nên có cùng thời gian lưu mặc định.

| Artifact | Retention gợi ý theo policy | Điều kiện xóa |
|---|---|---|
| Debug logs | Ngắn | Đã qua cửa sổ điều tra |
| Application logs | Theo yêu cầu vận hành | Đã được thu thập/backup nếu cần |
| Audit/security logs | Theo chính sách tổ chức | Được phép xóa theo compliance policy |
| Heap dump | Theo incident và access policy | Đã phân tích/offload, hết thời hạn |
| JFR recording | Theo nhu cầu profiling | Đã lưu kết quả hoặc hết thời hạn |
| Thread dump | Ngắn, theo incident | Đã hoàn tất điều tra |
| Temp upload/export | TTL ngắn | Consumer hoàn tất hoặc job hết hạn |
| Core dump | Theo incident/security policy | Đã phân tích và offload an toàn |

### 13.1. Offload artifact

Upload dump hoặc log archive sang object storage giúp giải phóng local disk nhưng có thể tạo thêm temp file và I/O. Cần:

- Giới hạn số upload đồng thời.
- Retry có backoff và deadline.
- Checksum hoặc size verification.
- Encryption in transit và at rest.
- Quyền truy cập tối thiểu.
- Xóa local file chỉ sau khi xác nhận upload thành công.
- Có retention ở cả local và remote.

Không xóa file local chỉ vì upload request đã trả accepted nếu backend chưa xác nhận object đã được lưu bền vững theo contract.

### 13.2. Cleanup an toàn theo ownership

Janitor chỉ nên xóa file nằm trong namespace nó sở hữu. Kiểm tra path canonical/normalized để tránh xóa ngoài thư mục gốc khi có path traversal hoặc symlink. Không follow symlink một cách vô điều kiện.

Đối với job đang chạy, dùng lock/lease hoặc manifest để tránh cleanup file active. Nếu lease hết hạn, xác minh owner/process không còn hoạt động theo cơ chế của hệ thống trước khi xóa.

## 14. Quan sát dung lượng diagnostics

Các metric cần được phân nhóm theo volume và loại artifact:

| Metric | Ý nghĩa |
|---|---|
| filesystem_available_bytes | Byte còn dùng được |
| filesystem_used_ratio | Tỷ lệ block đã sử dụng |
| filesystem_inode_available | Inode còn lại |
| directory_size_bytes | Dung lượng thư mục theo category |
| active_log_bytes | Kích thước log active |
| archived_log_bytes | Tổng dung lượng archive |
| temp_file_count | Số temp file |
| temp_file_bytes | Tổng dung lượng temp |
| temp_file_oldest_age | Tuổi temp file cũ nhất |
| diagnostic_dump_bytes | Dung lượng heap/JFR/core/thread dump |
| diagnostic_capture_failures | Số lần capture thất bại |
| log_write_failures | Số lỗi ghi log |
| cleanup_deleted_bytes | Dung lượng cleanup thu hồi |
| disk_io_latency | Latency I/O của volume |

Dùng label bounded như service, volume, artifact type và instance group. Không tạo một metric series cho mỗi file path hoặc request ID.

### 14.1. Cảnh báo nhiều mức

Một policy ví dụ:

- **Warning:** filesystem vượt ngưỡng sử dụng hoặc headroom thấp hơn reserve.
- **Critical:** thời gian dự kiến tới full thấp hơn thời gian phản ứng vận hành.
- **Emergency:** write bắt đầu thất bại, inode cạn hoặc volume critical không còn khả năng ghi.

Ngưỡng phải dựa trên tốc độ tăng và artifact lớn nhất có thể xuất hiện. Nếu một heap dump cần 8 GiB, cảnh báo critical ở mức còn 1 GiB là quá muộn.

### 14.2. Dashboard và log correlation

Khi incident xảy ra, cần liên kết:

- Thời điểm OOM/crash và heap dump creation.
- Log rotation và archive compression.
- Temp file creation/cleanup.
- Filesystem usage và inode trend.
- JFR recording start/stop.
- Pod/container restart hoặc eviction.
- Storage I/O latency và write failures.

Timestamp, instance ID và incident ID nên nhất quán giữa log, metric và artifact metadata.

## 15. Kiểm thử disk pressure và cleanup

Không đợi production đầy đĩa mới biết cleanup có hoạt động. Dùng filesystem/quota riêng trong test để tạo tình huống gần đầy hoặc hết dung lượng mà không ảnh hưởng máy chủ khác.

Các kịch bản:

1. Log đạt max size và rotate liên tục.
2. Archive compression chạy đồng thời với nhiều rotation.
3. Heap dump cần dung lượng lớn hơn phần còn trống.
4. JFR recording đạt max size hoặc hết duration.
5. Core dump bị giới hạn bởi quota.
6. Temp upload bị hủy giữa chừng.
7. Process crash trước finally cleanup.
8. Janitor chạy khi một temp file còn active.
9. Inode hết dù dung lượng byte còn nhiều.
10. Volume bị read-only hoặc I/O error.
11. Object storage offload thất bại và retry.
12. Nhiều replica cùng tạo diagnostics trong một incident.

Kiểm tra rằng ứng dụng không retry vô hạn, không xóa file đang dùng, không báo dump thành công khi file dở và vẫn có thể phát cảnh báo qua kênh độc lập.

## 16. Những sai lầm thường gặp

- **Chỉ theo dõi phần trăm disk:** bỏ sót inode exhaustion và tốc độ tăng.
- **Để log không rotation:** một file active có thể tăng vô hạn.
- **Chỉ đặt maxHistory mà không có total size cap:** archive lớn vẫn có thể vượt budget.
- **Nén nhiều archive đồng thời:** file gốc và file nén cùng tồn tại, gây peak usage.
- **Ghi heap dump vào volume nhỏ:** OOM dump có thể làm đầy volume.
- **Cho phép mọi replica dump đồng thời:** một incident có thể tạo disk storm.
- **Không bảo vệ dump:** heap/core dump có thể chứa secrets và dữ liệu cá nhân.
- **Dùng deleteOnExit làm cleanup chính:** không xử lý crash/kill và giữ registry trong heap.
- **Xóa mọi file .tmp theo tuổi:** có thể xóa file active hoặc file do component khác sở hữu.
- **Giả định close/unlink giải phóng ngay mapped file:** handle/mapping còn sống có thể giữ block.
- **Coi getUsableSpace() là reservation:** dung lượng có thể thay đổi trước lúc ghi.
- **Không tính ephemeral storage container:** pod có thể bị eviction dù host còn dung lượng ở volume khác.
- **Chỉ test process kill để chứng minh durability:** kernel vẫn có thể ghi page cache sau khi process dừng.
- **Log lỗi appender qua chính appender bị lỗi:** có thể tạo failure loop.
- **Không có retention/offload:** diagnostics tích tụ lâu dài.
- **Không đo thời gian tới full:** cảnh báo có thể đến quá muộn.

## 17. Checklist quản lý log, dump và temp files

- [ ] Lập disk budget riêng theo từng filesystem/volume.
- [ ] Dự phòng dung lượng cho heap dump, core dump và JFR lớn nhất.
- [ ] Theo dõi byte trống, inode, growth rate và I/O latency.
- [ ] Cấu hình log rotation theo size/time và total archive cap.
- [ ] Chọn một owner rõ ràng cho rotation: application hoặc external agent.
- [ ] Tính peak usage khi nén archive.
- [ ] Giới hạn số lần và số replica tạo diagnostics đồng thời.
- [ ] Đặt heap dump/JFR/core vào diagnostics volume có quota và quyền riêng.
- [ ] Bảo vệ dump bằng encryption, access control và retention.
- [ ] Dùng temp directory có owner, quota, TTL và cleanup policy.
- [ ] Cleanup theo namespace/lease; không xóa file active.
- [ ] Không dựa vào deleteOnExit hoặc getUsableSpace() như cơ chế bảo đảm.
- [ ] Giới hạn upload/export concurrency và kích thước thực tế.
- [ ] Kiểm tra ephemeral storage và eviction behavior của container.
- [ ] Xử lý disk full, inode exhaustion và log appender failure.
- [ ] Offload có checksum; chỉ xóa local sau xác nhận.
- [ ] Kiểm thử crash, cancellation, quota và cleanup trên volume riêng.

## 18. Nguyên tắc áp dụng

- Disk space, inode và I/O capacity là các giới hạn riêng cần theo dõi.
- Lập budget cho active logs, archives, temp files, heap dump, JFR, core dump và headroom theo từng volume.
- Log rotation phải có size/time limit, retention và total size cap.
- Compression cần được tính cả file gốc, file nén và concurrency.
- Heap dump và core dump có thể rất lớn, nhạy cảm và cần nơi lưu có quota riêng.
- JFR/thread dump cũng cần giới hạn duration, size và retention.
- Temp file phải có owner, TTL, cleanup khi success/failure/cancellation và janitor cho crash.
- File tạm được publish bằng atomic move cần cùng filesystem và phải kiểm tra provider semantics.
- Memory mapping không tạo bản sao file nhưng backing file vẫn chiếm disk; unlink có thể chưa giải phóng block khi handle/mapping còn mở.
- Container ephemeral storage có thể gây eviction độc lập với dung lượng persistent volume.
- Khi disk gần đầy, dừng công việc không thiết yếu, tránh retry loop và giữ kênh cảnh báo độc lập.
- Kiểm thử disk pressure, inode exhaustion, dump failure và cleanup trước khi triển khai.

Kiểm soát dung lượng log, heap dump và bản ghi chẩn đoán là một phần của quản lý tài nguyên runtime. Khi có disk budget, rotation/retention, temp file ownership và quy trình capture có giới hạn, ứng dụng vẫn thu thập được bằng chứng khi xảy ra sự cố mà không làm cạn filesystem hoặc tạo thêm outage do chính hoạt động chẩn đoán gây ra.
