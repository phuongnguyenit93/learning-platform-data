# Nhận diện lỗi too many open files và truy tìm nguồn giữ descriptor

Lỗi **too many open files** xuất hiện khi một process không thể mở thêm file, socket, pipe hoặc một tài nguyên khác cần file descriptor. Trong Java, lỗi có thể xảy ra khi mở file, tạo socket, nhận kết nối mới hoặc khởi tạo một thành phần dùng tài nguyên hệ điều hành. Heap có thể vẫn còn nhiều bộ nhớ trống; nguyên nhân nằm ở giới hạn descriptor của process hoặc giới hạn file handle toàn hệ thống.

Một số descriptor được giữ lâu là hoàn toàn hợp lệ: listener của server, connection pool, file log, selector hoặc file cache. Vấn đề cần điều tra là descriptor tăng ngoài dự kiến, không được đóng sau khi công việc kết thúc hoặc bị giữ bởi một vòng đời không còn owner. Muốn tìm đúng nguồn, cần so sánh số descriptor theo thời gian, phân loại chúng theo file/socket/pipe và truy ngược nơi mở mà không đóng.

Bài học này giải thích descriptor là gì, phân biệt lỗi EMFILE và ENFILE, theo dõi giới hạn process, kiểm tra /proc và lsof, nhận diện các nguồn rò rỉ thường gặp trong Java, đồng thời thiết kế lifecycle và cảnh báo để tránh cạn descriptor trong production.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích file descriptor và các loại tài nguyên mà descriptor đại diện.
- Phân biệt giới hạn RLIMIT_NOFILE của process với giới hạn file handle toàn hệ thống.
- Nhận diện EMFILE và ENFILE từ lỗi too many open files.
- Theo dõi số descriptor đang mở và tỷ lệ sử dụng giới hạn bằng JVM metrics.
- Phân loại descriptor bằng /proc/<PID>/fd, lsof và ss.
- Truy tìm nguồn mở/đóng descriptor bằng syscall tracing khi cần.
- Nhận diện leak từ stream, channel, socket, selector, watcher, process pipe và driver.
- Dùng try-with-resources và ownership rõ ràng để bảo đảm close trên mọi đường đi.
- Phân biệt pool giữ kết nối hợp lệ với descriptor leak.
- Thiết kế baseline, alert, backpressure và quy trình xử lý sự cố.

## 1. File descriptor là gì?

Trên Unix/Linux, file descriptor (FD) là một số nguyên nhỏ mà process dùng để tham chiếu đến một tài nguyên đang mở. Descriptor thường đại diện cho:

- File thường.
- Socket TCP/UDP.
- Pipe hoặc FIFO.
- Terminal và standard input/output/error.
- Event descriptor như epoll, eventfd, timerfd.
- Inotify descriptor hoặc tài nguyên kernel khác.

Descriptor là một entry trong bảng descriptor của process. Entry tham chiếu đến open file description hoặc đối tượng kernel tương ứng. Nhiều descriptor có thể cùng tham chiếu đến một open file description, ví dụ sau dup() hoặc qua một số kiểu kế thừa process.

Ví dụ trên Linux:

~~~bash
ls -l /proc/<PID>/fd
~~~

Một process có thể hiển thị các liên kết như:

~~~text
0 -> /dev/null
1 -> /var/log/application.log
2 -> /var/log/application-error.log
3 -> /app/config/application.yml
4 -> socket:[1843921]
5 -> pipe:[1844010]
6 -> anon_inode:[eventpoll]
~~~

Các số 0, 1, 2 thường là standard input, standard output và standard error. Những số còn lại có thể là file, socket, pipe hoặc descriptor nội bộ do runtime/thư viện tạo.

Tên "open files" của giới hạn hệ điều hành mang nghĩa rộng hơn file thường. Một server có thể hết descriptor vì mở quá nhiều socket dù số file dữ liệu rất ít.

### Descriptor number không phải identity lâu dài

Kernel có thể tái sử dụng số FD sau khi descriptor cũ được đóng. Ví dụ FD 17 được đóng, lần mở tiếp theo có thể nhận lại số 17. Vì vậy, không dùng riêng con số FD để kết luận hai snapshot đang nói về cùng một tài nguyên.

Khi so sánh, cần xem thêm đường dẫn, socket inode, loại tài nguyên, process và thời điểm. Snapshot /proc/<PID>/fd chỉ phản ánh một thời điểm; descriptor có thể thay đổi ngay khi lệnh chạy.

## 2. Phân biệt EMFILE và ENFILE

Hai lỗi thường bị gộp chung thành "too many open files", nhưng phạm vi giới hạn khác nhau.

| Lỗi | Ý nghĩa | Phạm vi cần kiểm tra |
|---|---|---|
| EMFILE | Process đã đạt giới hạn số descriptor được phép mở | RLIMIT_NOFILE của process |
| ENFILE | Hệ thống đã cạn giới hạn file handle toàn cục | Kernel file handle usage và fs.file-max |

### EMFILE: process chạm RLIMIT_NOFILE

Trên Linux, mỗi process có soft limit và hard limit cho số file descriptor:

- **Soft limit:** giới hạn đang được áp dụng cho process.
- **Hard limit:** mức tối đa mà process có thể nâng soft limit lên nếu quyền cho phép.

Lệnh trong shell:

~~~bash
ulimit -Sn
ulimit -Hn
~~~

ulimit -n thường hiển thị soft limit. Process Java đã chạy kế thừa giới hạn từ môi trường lúc khởi động; thay đổi ulimit trong một shell khác không tự thay đổi giới hạn của process đang chạy.

Giới hạn này áp dụng ở cấp process; các thread trong cùng JVM dùng chung bảng descriptor của process. Tạo thêm Java thread không tạo một bảng FD độc lập cho mỗi thread.

Xem giới hạn thực tế của JVM:

~~~bash
cat /proc/<PID>/limits
~~~

Tìm dòng Max open files. Đây là bằng chứng trực tiếp hơn việc chỉ nhìn cấu hình shell.

Ở Java, lỗi có thể xuất hiện dưới dạng IOException/FileSystemException khi mở file hoặc SocketException khi tạo/accept socket. Thông báo văn bản thường có cụm Too many open files; nếu cần phân biệt EMFILE/ENFILE, đối chiếu syscall hoặc errno ở log hệ điều hành.

### ENFILE: giới hạn toàn hệ thống

Linux có giới hạn file handle ở cấp kernel. Có thể kiểm tra:

~~~bash
cat /proc/sys/fs/file-max
cat /proc/sys/fs/file-nr
~~~

file-max là giới hạn file handle toàn hệ thống. file-nr cung cấp số liệu allocation hiện tại và giới hạn theo kernel. Cấu trúc hiển thị có thể khác theo phiên bản kernel; hãy dùng tài liệu của hệ điều hành để diễn giải các cột.

Nếu nhiều process cùng mở lượng lớn file/socket, hệ thống có thể chạm giới hạn toàn cục dù từng process chưa đạt RLIMIT_NOFILE.

### Không suy luận từ heap

OutOfMemoryError: Java heap space là lỗi cấp phát heap Java. OutOfMemoryError: unable to create native thread thường liên quan tài nguyên thread/native. Lỗi too many open files lại liên quan descriptor. Chúng có thể xuất hiện cùng lúc khi hệ thống quá tải, nhưng cần kiểm tra đúng giới hạn thay vì chỉ tăng -Xmx.

## 3. Descriptor gắn với vòng đời tài nguyên

Một descriptor thường được tạo khi ứng dụng mở tài nguyên và được giải phóng khi tài nguyên được đóng. Ví dụ:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return input.readAllBytes();
}
~~~

Khi block kết thúc bình thường hoặc do exception, close() được gọi tự động. Nếu không đóng, descriptor có thể tồn tại lâu hơn công việc đã tạo nó.

Các API Java thường liên quan đến descriptor:

| API/tài nguyên | Tài nguyên hệ điều hành có thể giữ | Điểm kết thúc cần có |
|---|---|---|
| Files.newInputStream, FileInputStream | File descriptor | Đóng stream |
| Files.newOutputStream, FileOutputStream | File descriptor | Flush khi cần rồi đóng |
| FileChannel | File descriptor/channel | Đóng channel |
| Socket, ServerSocket | Socket descriptor | Đóng socket/listener |
| SocketChannel, ServerSocketChannel | Socket descriptor | Đóng channel |
| DatagramSocket, DatagramChannel | Socket descriptor | Đóng socket/channel |
| Selector | Native selector/epoll resource | Đóng selector |
| WatchService | Native watch resource | Đóng watcher |
| DirectoryStream | Directory handle | Đóng stream |
| ZipFile, JarFile | File handle và metadata native | Đóng archive |
| Process streams | Pipe/handle tới process con | Đóng stdin/stdout/stderr theo ownership |
| JDBC connection | Socket tới database hoặc tài nguyên driver | Trả connection về pool/đóng theo hợp đồng |

Một object Java còn tham chiếu không nhất thiết tương đương một descriptor đang mở, và ngược lại. Ví dụ connection pool có thể giữ socket lâu dài để tái sử dụng; đây là hành vi có chủ đích nếu pool có giới hạn và owner.

### GC không thay thế close

Không dựa vào garbage collection để đóng file/socket đúng thời điểm. Object không còn được tham chiếu có thể chỉ được thu hồi ở một chu kỳ GC tương lai; thời điểm đó không đáp ứng yêu cầu lifecycle của descriptor.

Cleaner/finalization hoặc cơ chế thu hồi dự phòng của thư viện không thay thế ownership và close tường minh. Khi resource không còn cần, đóng nó ở đúng scope.

## 4. Dấu hiệu của descriptor leak

Một descriptor leak thường có các dấu hiệu:

- Số descriptor tăng theo số request hoặc theo thời gian.
- Tải đã giảm nhưng descriptor không trở về baseline.
- Mỗi chu kỳ xử lý file/socket để lại thêm một nhóm descriptor.
- Số socket ở trạng thái CLOSE_WAIT tăng và kéo dài.
- lsof cho thấy nhiều file cùng pattern hoặc nhiều socket tới một dependency.
- Lỗi mở file/accept bắt đầu xuất hiện khi descriptor count tiến gần soft limit.
- Restart process làm số descriptor giảm về mức thấp rồi tăng lại theo thời gian.

Một số dấu hiệu không tự chứng minh leak:

- Descriptor count tăng khi server warm-up rồi ổn định.
- Connection pool giữ số socket cố định sau khi đạt maximum size.
- Log appender giữ file log đang hoạt động.
- Selector giữ một descriptor cho cả vòng đời event loop.
- Nhiều file descriptor là expected theo số client đồng thời.
- Số TCP TIME_WAIT cao sau khi socket đã đóng; trạng thái TIME_WAIT của TCP không có nghĩa process vẫn giữ FD.

Điều quan trọng là so sánh descriptor count với workload, pool size, baseline và thời gian sống của tài nguyên.

## 5. Những nguồn giữ descriptor phổ biến trong Java

### Stream không được đóng

Đoạn code dễ gây leak:

~~~java
InputStream input = Files.newInputStream(path);
return parse(input);
~~~

Nếu parse ném exception hoặc caller quên đóng stream, descriptor có thể bị giữ lại.

Cách an toàn:

~~~java
try (InputStream input = Files.newInputStream(path)) {
    return parse(input);
}
~~~

Nếu API trả stream cho caller, phải quy định rõ caller nhận ownership và bắt buộc close. Một API có thể đóng resource bên trong trước khi trả dữ liệu đã đọc; không trả một stream đã đóng.

### Stream trả về từ Files

Các API như Files.lines(), Files.list(), Files.walk() và Files.find() trả về Stream có thể giữ file/directory resource. Stream cần được đóng:

~~~java
try (Stream<String> lines = Files.lines(path)) {
    return lines.filter(this::isRelevant).toList();
}
~~~

Việc terminal operation chạy xong không tự thay thế lời gọi close cho các stream này. Dùng try-with-resources ngay cả khi pipeline kết thúc bình thường.

Stream.toList() có từ Java 16. Với JDK cũ hơn, dùng collect(Collectors.toList()) hoặc cách thu thập tương ứng.

### Socket và server accept

Mỗi socket được tạo hoặc accept thành công có thể giữ một descriptor. Socket accepted cần được đóng sau khi xử lý:

~~~java
try (ServerSocket server = new ServerSocket(port)) {
    while (!Thread.currentThread().isInterrupted()) {
        try (Socket client = server.accept()) {
            handle(client);
        }
    }
}
~~~

Ví dụ đơn giản xử lý tuần tự. Server thực tế có thể dispatch socket sang worker, nhưng khi chuyển ownership phải bảo đảm worker đóng socket trong mọi đường thành công, lỗi và cancellation. Không đóng socket ở thread accept nếu worker vẫn đang sử dụng.

### Channel, Selector và WatchService

NIO có thể giữ descriptor native ngay cả khi code không trực tiếp tạo FileInputStream.

~~~java
try (Selector selector = Selector.open();
     ServerSocketChannel server = ServerSocketChannel.open()) {
    server.configureBlocking(false);
    server.register(selector, SelectionKey.OP_ACCEPT);
    runEventLoop(selector, server);
}
~~~

Selector và channel có vòng đời riêng. Nếu một component tạo selector cho mỗi request nhưng không đóng, descriptor có thể tăng. Event loop thường sở hữu một selector dùng lâu dài; đây là resource hợp lệ nếu component đóng nó khi shutdown.

Tương tự, WatchService cần được đóng khi không còn theo dõi thư mục.

### ZipFile, JarFile và classloader

Archive có thể giữ file handle trong khi đọc entry. Đóng ZipFile/JarFile khi xong. Các plugin/classloader có thể mở JAR và sống lâu hơn module nếu undeploy không cleanup đúng. Khi điều tra, kiểm tra cả file JAR đang mở và vòng đời classloader/plugin.

### Process và pipe

ProcessBuilder.start() có thể tạo pipe cho stdin/stdout/stderr. Nếu ứng dụng không đọc hoặc đóng các stream đúng cách, pipe và process con có thể tồn tại lâu hơn dự kiến.

~~~java
Process process = new ProcessBuilder("tool", "--version")
    .redirectOutput(ProcessBuilder.Redirect.DISCARD)
    .redirectError(ProcessBuilder.Redirect.DISCARD)
    .start();

try (OutputStream stdin = process.getOutputStream()) {
    // Ghi input nếu command cần; kết thúc scope để gửi EOF.
}

if (!process.waitFor(5, TimeUnit.SECONDS)) {
    process.destroy();
    if (!process.waitFor(1, TimeUnit.SECONDS)) {
        process.destroyForcibly();
        process.waitFor(1, TimeUnit.SECONDS);
    }
}

if (process.isAlive()) {
    logWarning("Child process did not terminate before the deadline");
}
~~~

Ví dụ dùng ProcessBuilder.Redirect.DISCARD (JDK 9+) để không tạo pipe stdout/stderr cần drain. Nếu cần giữ output, phải đọc stdout và stderr đồng thời hoặc redirect chúng vào file/consumer phù hợp; nếu chỉ chờ process trong khi pipe đầy, child có thể bị block. Khi timeout, destroy() yêu cầu dừng process; nếu không kết thúc, destroyForcibly() được yêu cầu và caller vẫn cần chờ/ghi nhận trạng thái kết thúc.

### JDBC và connection pool

Một JDBC connection thường gắn với socket tới database. Connection.close() trên connection pool thường trả connection về pool, không nhất thiết đóng socket vật lý. Vì vậy:

- Số descriptor tăng đến mức pool maximum rồi ổn định có thể là bình thường.
- Số connection đang active tăng và không giảm có thể do connection leak.
- Pool tạo mới liên tục hoặc mỗi request tạo pool riêng có thể làm descriptor tăng mạnh.
- Một query bị treo có thể giữ connection và socket lâu hơn dự kiến.

Theo dõi pool active/idle/pending, acquisition timeout, leak detection của pool và số socket thực tế. Không so sánh descriptor count với số request; một request có thể dùng nhiều socket hoặc không dùng socket nào.

### HTTP client và connection manager

HTTP client thường quản lý socket pool và keep-alive. Tạo một client/pool mới cho mỗi request có thể làm tăng socket và descriptor. Dùng client có owner rõ ràng và tái sử dụng theo lifetime phù hợp; đóng client/connection manager khi owner kết thúc nếu API cung cấp close/shutdown.

Đừng đóng shared HTTP client từ một request đơn lẻ. Request có thể cancel exchange của mình; application owner mới quyết định đóng client dùng chung.

## 6. Dùng try-with-resources để bảo đảm close

Các kiểu Java resource phổ biến implement AutoCloseable hoặc Closeable. Try-with-resources giúp close tự động khi block kết thúc, kể cả khi có exception:

~~~java
try (InputStream input = Files.newInputStream(inputPath);
     OutputStream output = Files.newOutputStream(outputPath)) {

    input.transferTo(output);
}
~~~

Nếu cả hai resource được mở thành công, chúng được đóng theo thứ tự ngược với thứ tự khai báo. Nếu mở resource thứ hai thất bại, resource thứ nhất vẫn được đóng.

InputStream.transferTo() và InputStream.readAllBytes() có từ Java 9. Với JDK cũ hơn, dùng vòng lặp đọc buffer.

### Quy tắc khi viết API trả resource

Một method trả InputStream, FileChannel, Socket hoặc DirectoryStream cần nói rõ ai sở hữu resource:

- **Method owns:** method mở và đóng resource trước khi trả kết quả.
- **Caller owns:** method mở rồi chuyển ownership cho caller; caller bắt buộc close.
- **Borrowed:** caller chỉ mượn resource; không được đóng nếu owner/pool quản lý vòng đời.

Ví dụ method trả stream và caller sở hữu:

~~~java
InputStream openDocument(Path path) throws IOException {
    return Files.newInputStream(path);
}

try (InputStream document = openDocument(path)) {
    consume(document);
}
~~~

Không trả một resource đang mở mà không có hợp đồng ownership. Không giữ resource trong field static hoặc cache vô hạn nếu không có eviction/close policy.

### Close trong mọi đường lỗi

Một lỗi thường gặp là chỉ đóng ở cuối đường thành công:

~~~java
InputStream input = Files.newInputStream(path);
Result result = parse(input);
input.close();
return result;
~~~

Nếu parse ném exception, close không được chạy. Try-with-resources xử lý đúng trường hợp này.

Nếu resource được chuyển ownership cho một component khác, chỉ component nhận ownership mới đóng. Không để cả hai bên cùng giả định bên kia sẽ close.

## 7. Đếm descriptor trong process Linux

Trên Linux, mỗi process có thư mục /proc/<PID>/fd. Mỗi entry tương ứng một descriptor đang mở tại thời điểm quan sát.

Đếm số entry:

~~~bash
find /proc/<PID>/fd -mindepth 1 -maxdepth 1 -type l | wc -l
~~~

Liệt kê descriptor và target:

~~~bash
ls -l /proc/<PID>/fd
~~~

Đọc target của một descriptor:

~~~bash
readlink /proc/<PID>/fd/<FD>
~~~

Đếm là snapshot và có thể thay đổi giữa các lệnh. Nếu process đóng/mở descriptor trong khi kiểm tra, kết quả có thể lệch nhẹ. Cần so sánh nhiều lần trong khoảng thời gian phù hợp.

### Phân biệt FDSize với số descriptor đang mở

Trong /proc/<PID>/status có trường FDSize. Đây là kích thước bảng descriptor đã được cấp phát, không phải số descriptor đang mở. Không dùng FDSize thay cho open descriptor count.

Số descriptor đang mở có thể được đếm từ /proc/<PID>/fd hoặc đọc bằng công cụ quản lý process phù hợp.

### Container và PID namespace

Trong container, PID nhìn thấy bên trong có thể khác PID trên host. Đường dẫn /proc/<PID>/fd phải dùng PID trong đúng PID namespace mà procfs đang hiển thị. Nếu quan sát từ host, cần ánh xạ đúng process/container trước khi kết luận.

Quyền truy cập /proc có thể bị giới hạn bởi user, namespace, ptrace policy hoặc security profile.

## 8. Dùng lsof để phân loại descriptor

lsof liệt kê file đang mở bởi process. Với một JVM:

~~~bash
lsof -nP -p <PID>
~~~

Ý nghĩa tùy chọn:

- -n: không phân giải địa chỉ IP thành hostname.
- -P: không phân giải port thành tên service.
- -p: lọc theo PID.

Có thể xem nhanh các descriptor:

~~~bash
lsof -nP -p <PID> | head -n 40
~~~

lsof giúp phân biệt:

- File thường và file log.
- Socket TCP/UDP.
- Pipe.
- File đã bị unlink nhưng process vẫn mở.
- JAR/archive và file dữ liệu.
- Descriptor nội bộ như eventpoll/inotify.

Lệnh có thể tốn thời gian với process có rất nhiều FD; tránh chạy liên tục ở tần suất cao khi process đang gần giới hạn. Nếu container không cài lsof, dùng /proc/<PID>/fd hoặc chạy công cụ từ host với quyền phù hợp.

### Phân loại socket

lsof có thể hiển thị địa chỉ local/remote và trạng thái socket. Có thể kết hợp:

~~~bash
ss -tanp
~~~

Hoặc lọc theo process/port tùy phiên bản ss:

~~~bash
ss -tanp | grep '<PID>'
~~~

Cần chú ý:

- ESTABLISHED có thể là connection đang được ứng dụng sử dụng hoặc giữ trong pool.
- CLOSE_WAIT thường cho biết peer đã đóng phía gửi nhưng ứng dụng local chưa đóng socket; đây là tín hiệu cần kiểm tra lifecycle.
- TIME_WAIT là trạng thái TCP sau khi socket đã đóng ở tầng ứng dụng; nó không đồng nghĩa process còn giữ descriptor.
- LISTEN thường là server socket có chủ đích.
- SYN_SENT/SYN_RECV phản ánh trạng thái thiết lập kết nối, không tự chứng minh FD leak.

Một số trạng thái TCP được quản lý ở kernel sau khi descriptor đã đóng. Không cộng số dòng TIME_WAIT để suy ra open FD count của JVM.

## 9. Truy tìm file đã bị xóa nhưng vẫn mở

Trên Unix, xóa directory entry không nhất thiết giải phóng dữ liệu file nếu process vẫn giữ descriptor mở. lsof có thể hiển thị target kèm (deleted).

Tìm file đã unlink nhưng vẫn được process mở:

~~~bash
lsof -nP +L1 -p <PID>
~~~

Tình huống này có thể làm dung lượng đĩa chưa được thu hồi dù file không còn xuất hiện trong thư mục. Khi descriptor cuối cùng đóng, kernel mới có thể giải phóng dữ liệu file.

Các nguyên nhân thường gặp:

- Log file được rotate/xóa nhưng appender vẫn ghi vào file cũ.
- File tạm bị xóa trước khi stream/channel đóng.
- Process giữ file dữ liệu lâu hơn lifetime nghiệp vụ.
- Một thư viện mở file nhưng không đóng sau khi hoàn tất.

Không xóa thêm file hoặc restart ngay khi chưa hiểu owner; xác định process/descriptor, xác minh file và cơ chế log rotation trước khi xử lý.

## 10. Theo dõi descriptor bằng JVM metrics

Trên các JVM Unix có hỗ trợ, com.sun.management.UnixOperatingSystemMXBean cung cấp:

- getOpenFileDescriptorCount(): số descriptor đang mở.
- getMaxFileDescriptorCount(): giới hạn descriptor tối đa mà JVM nhìn thấy.

Ví dụ:

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.OperatingSystemMXBean;
import com.sun.management.UnixOperatingSystemMXBean;

public final class FileDescriptorMetrics {
    public void report() {
        OperatingSystemMXBean bean =
            ManagementFactory.getOperatingSystemMXBean();

        if (bean instanceof UnixOperatingSystemMXBean unix) {
            long open = unix.getOpenFileDescriptorCount();
            long max = unix.getMaxFileDescriptorCount();

            double ratio = max > 0
                ? (double) open / max
                : Double.NaN;

            System.out.printf(
                "openFD=%d maxFD=%d ratio=%.3f%n",
                open, max, ratio
            );
        }
    }
}
~~~

Pattern matching instanceof trong ví dụ cần Java 16+. Với JDK cũ hơn, dùng cast sau khi kiểm tra instanceof theo cú pháp tương ứng. Interface thuộc API quản lý mở rộng của JDK; khả năng hỗ trợ phụ thuộc OS/JVM.

Nếu dùng exporter metrics, kiểm tra tên metric thực tế. Không giả định mọi exporter đều dùng cùng tên hoặc cùng đơn vị.

### Đo xu hướng, không chỉ giá trị tức thời

Thu thập định kỳ:

- Open descriptor count.
- Max descriptor count.
- Tỷ lệ open/max.
- Delta descriptor count trong mỗi khoảng.
- Request rate và in-flight requests.
- Số socket/connection trong từng pool.
- File watcher, selector và process count nếu ứng dụng có.
- Lỗi open/accept và timeout.

Nếu descriptor count tăng theo tải rồi ổn định, đó có thể là pool hoặc concurrency bình thường. Nếu count tăng theo từng chu kỳ và không giảm khi tải kết thúc, cần tìm nguồn giữ.

Không chạy System.gc() để cố đóng descriptor. GC không phải lifecycle manager và không bảo đảm close tại thời điểm cần.

## 11. Nhận diện leak bằng chuỗi thời gian

Một quy trình kiểm tra có kiểm soát:

1. Khởi động ứng dụng và chờ warm-up.
2. Ghi baseline descriptor count cùng số socket/pool.
3. Chạy workload có số request hoặc số file xác định.
4. Ghi descriptor count khi tải cao.
5. Ngừng tải và chờ request/task kết thúc.
6. Ghi lại count sau khi hệ thống idle.
7. Lặp lại workload giống nhau nhiều lần.
8. So sánh phần tăng còn lại sau mỗi chu kỳ.

Ví dụ:

| Thời điểm | Open FD | Request in-flight | Nhận xét |
|---|---:|---:|---|
| Baseline | 120 | 0 | Mức nền sau warm-up |
| Sau 10.000 request | 420 | 300 | Tăng khi tải cao |
| Sau idle | 125 | 0 | Gần mức nền |
| Chu kỳ 2 sau tải | 430 | 300 | Tương tự chu kỳ 1 |
| Chu kỳ 2 sau idle | 128 | 0 | Không có xu hướng tăng đáng kể |

Đây là mẫu có thể là bình thường.

Mẫu khác:

| Thời điểm | Open FD | Request in-flight | Nhận xét |
|---|---:|---:|---|
| Baseline | 120 | 0 | Mức nền |
| Chu kỳ 1 sau idle | 180 | 0 | Còn lại 60 FD |
| Chu kỳ 2 sau idle | 240 | 0 | Tăng thêm 60 |
| Chu kỳ 3 sau idle | 300 | 0 | Tiếp tục tăng |
| Chu kỳ 4 sau idle | 360 | 0 | Xu hướng tăng đều |

Mẫu thứ hai đáng nghi vì descriptor còn lại tăng theo từng chu kỳ dù request đã kết thúc. Cần phân loại descriptor còn mở để tìm loại tài nguyên và owner.

### Phân biệt leak với pool/cache

Một connection pool có thể tăng số socket đến maxPoolSize rồi giữ chúng để tái sử dụng. Đây là plateau có chủ đích. Nếu pool không có giới hạn hoặc mỗi request tạo pool mới, descriptor count có thể tăng liên tục.

Cần đối chiếu count với:

- Pool maximum/active/idle.
- Số listener và selector.
- Số file log/JAR/watchers.
- Số process con và pipe.
- Số request đồng thời.
- Số socket đang ở ESTABLISHED/CLOSE_WAIT.

## 12. Truy tìm nguồn mở và đóng bằng syscall tracing

Nếu snapshot chỉ cho biết descriptor đang tồn tại mà chưa tìm ra code mở nó, có thể trace syscall ở Linux.

Ví dụ dùng strace gắn vào process:

~~~bash
strace -f -tt -T -yy \
  -e trace=openat,close,socket,accept,accept4,pipe,pipe2,dup,dup2,dup3 \
  -p <PID> -o /tmp/fd-trace.log
~~~

Ý nghĩa:

- openat: mở file.
- close: đóng descriptor.
- socket/accept/accept4: tạo hoặc nhận socket.
- pipe/pipe2: tạo pipe.
- dup/dup2/dup3: nhân bản descriptor.
- -tt: timestamp.
- -T: thời gian syscall.
- -yy: cố hiển thị thông tin target của descriptor.
- -f: theo dõi thread/process con theo khả năng của strace.

Chạy trong một khoảng ngắn, tái hiện workload nhỏ rồi dừng trace. Cần quyền ptrace phù hợp; production có thể chặn attach. Tracing syscall có overhead và log có thể lớn, nên không bật kéo dài trên process đang chịu tải cao.

Đọc trace để tìm:

- Nhiều syscall mở/socket nhưng không có close tương ứng.
- Một code path mở lặp lại mỗi request.
- Lỗi open/accept với EMFILE hoặc ENFILE.
- File/socket được mở bởi child process.
- Descriptor được duplicate và không được đóng ở một nhánh.

strace cho biết syscall và thời điểm, nhưng không tự ánh xạ mọi syscall về dòng Java. Kết hợp timestamp, thread dump, JFR, application log hoặc profiler để tìm call path.

## 13. Đối chiếu FD leak với thread, task và connection pool

Một descriptor thường được giữ bởi một operation hoặc component. Những chỉ số sau giúp khoanh vùng:

| Chỉ số tăng cùng open FD | Khả năng cần kiểm tra |
|---|---|
| Thread count tăng | Mỗi worker có thể mở socket/file hoặc giữ resource |
| In-flight request tăng | Request chưa hoàn tất có thể giữ descriptor hợp lệ |
| Connection pool active/pending tăng | Connection không được trả về hoặc query bị treo |
| Process count tăng | Child process và pipe còn mở |
| Selector/WatchService count tăng | Component tạo watcher/selector lặp lại |
| CLOSE_WAIT tăng | Ứng dụng chưa đóng socket sau khi peer đóng |
| File (deleted) tăng | File rotate/xóa nhưng descriptor chưa đóng |
| Native memory tăng | Có thể liên quan thư viện native; không tự chứng minh FD leak |

Một thread bị kẹt có thể giữ socket mở. Vì vậy, khi tìm FD tăng, lấy thread dump để xem worker đang chờ ở API nào và ai sở hữu resource. Nhưng không phải mọi FD đều gắn với một thread; listener, selector và shared client có thể được component quản lý độc lập.

## 14. Xử lý EMFILE ở server

Một server có thể gặp EMFILE khi gọi accept() để nhận kết nối mới. Nếu code lập tức retry liên tục, server có thể tạo vòng lặp lỗi nóng, tiêu thụ CPU và làm log tăng nhanh.

Hướng xử lý:

1. Ghi nhận lỗi và open FD count.
2. Giảm admission hoặc tạm dừng accept/retry theo backoff.
3. Tìm descriptor có thể đóng an toàn, chẳng hạn resource tạm hoặc connection đã hết lifetime.
4. Kiểm tra pool, socket và file leak.
5. Không đóng tùy tiện descriptor mà worker khác đang dùng.
6. Khi còn headroom, khôi phục accept có kiểm soát.
7. Điều tra nguyên nhân gốc trước khi chỉ nâng limit.

Một số server native dùng reserve descriptor để xử lý tình huống EMFILE ở accept path. Đây là kỹ thuật chuyên biệt, không nên tự triển khai trong Java application nếu không hiểu đầy đủ server/runtime contract. Với ứng dụng Java, ưu tiên giới hạn connection, đóng resource đúng và xử lý backoff phù hợp.

Nếu gặp ENFILE, tăng giới hạn riêng của process có thể không giải quyết được vì kernel đã chạm giới hạn toàn hệ thống. Cần xác định process nào đang sử dụng nhiều file handle và đánh giá tải toàn host.

## 15. Nâng giới hạn descriptor có phải là cách sửa?

Tăng RLIMIT_NOFILE có thể cần thiết nếu tải hợp lệ vượt mức cấu hình hiện tại. Nhưng tăng limit không sửa được leak; nó chỉ kéo dài thời gian trước khi lỗi xuất hiện.

Trước khi tăng:

- Đo baseline và peak open FD trong tải hợp lệ.
- Xác định descriptor tăng do pool/concurrency hợp lệ hay leak.
- Kiểm tra memory và kernel resource budget.
- Xem giới hạn process, service manager và container runtime.
- Xác nhận ứng dụng có backpressure và maximum connection.
- Đặt headroom cho spike, log, health check và thao tác vận hành.

### systemd

Với service chạy bằng systemd, có thể kiểm tra cấu hình hiện tại:

~~~bash
systemctl show <service-name> -p LimitNOFILE
~~~

Trong unit file, cấu hình có thể nằm dưới [Service]:

~~~ini
[Service]
LimitNOFILE=65535
~~~

Sau khi thay đổi unit, cần reload systemd và restart service theo quy trình vận hành để process mới nhận limit. Xác minh lại bằng /proc/<PID>/limits; không chỉ dựa vào file cấu hình.

Lệnh reload unit thường dùng là systemctl daemon-reload; chỉ restart service theo quy trình được phê duyệt sau khi xác nhận thay đổi.

### Shell launch

Nếu ứng dụng được khởi động từ shell, soft/hard limit của shell có thể được truyền cho process con:

~~~bash
ulimit -Sn 65535
java -jar application.jar
~~~

Lệnh phải chạy trong cùng shell trước khi khởi động JVM. Chạy ulimit sau khi JVM đã chạy không thay đổi limit của process hiện tại.

### Container

Container có thể kế thừa giới hạn từ runtime/host hoặc service manager. Không giả định cấu hình shell trong container là nguồn duy nhất. Kiểm tra /proc/<PID>/limits từ đúng PID namespace và cấu hình runtime/orchestrator của môi trường triển khai.

Giới hạn descriptor là một phần của ngân sách hệ điều hành; nâng nó cần xem xét số process/container cùng host và giới hạn file handle toàn cục.

## 16. Đặc thù Windows

File descriptor và các lệnh /proc, lsof, ulimit, strace là mô hình/chẩn đoán Unix/Linux. Trên Windows, Java dùng OS handles; lỗi và công cụ quan sát khác nhau. Có thể dùng Process Explorer, Windows Performance Monitor hoặc công cụ handle của Sysinternals để xem handle count và loại handle.

Các API Java như try-with-resources, InputStream.close(), Socket.close() và FileChannel.close() vẫn là cách quản lý portable. Khác biệt nằm ở cách OS biểu diễn, giới hạn và công cụ chẩn đoán.

Không dùng RLIMIT_NOFILE để mô tả giới hạn handle của Windows.

## 17. Metrics và cảnh báo

Một dashboard hữu ích nên có:

### Process/JVM

- Open file descriptor count.
- Maximum descriptor count.
- Open/max ratio.
- Descriptor delta theo phút.
- Số lỗi EMFILE/ENFILE.
- Process uptime và restart count.

### File/socket

- Số file descriptor theo loại.
- Số socket theo trạng thái TCP.
- Số file (deleted) nhưng vẫn mở.
- Số file log, JAR, watcher và selector.
- Số child process/pipe.

### Dependency/pool

- Connection pool active/idle/pending/max.
- HTTP connection count và request in-flight.
- Socket acquisition/connection timeout.
- Task đang giữ resource lâu hơn ngưỡng.

### Alert theo xu hướng

Có thể cảnh báo khi:

- Open/max ratio duy trì cao trong nhiều chu kỳ.
- Open FD tăng liên tục khi request rate không tăng.
- Descriptor count sau idle không trở về baseline.
- CLOSE_WAIT hoặc file (deleted) tăng kéo dài.
- Pool active chạm max cùng acquisition timeout.
- EMFILE hoặc ENFILE xuất hiện.
- Open FD tăng cùng số thread/process con hoặc selector.

Các tỷ lệ như 70% để warning hay 85% để critical chỉ là điểm khởi đầu minh họa. Chọn ngưỡng theo baseline, peak hợp lệ, headroom và thời gian cần để xử lý. Tránh alert chỉ từ một spike ngắn hoặc chỉ từ peak count lịch sử.

## 18. Quy trình điều tra too many open files

Khi lỗi xuất hiện trong production, đi theo thứ tự:

1. **Xác định lỗi:** lấy exception và syscall/error code; phân biệt EMFILE với ENFILE nếu có.
2. **Xác định process:** đúng PID, container và namespace.
3. **Đọc limit:** /proc/<PID>/limits, soft/hard Max open files.
4. **Đếm open FD:** /proc/<PID>/fd hoặc JVM UnixOperatingSystemMXBean.
5. **Phân loại:** dùng lsof -nP -p <PID> và /proc/<PID>/fd để xem file/socket/pipe.
6. **Nhóm theo owner:** log, listener, connection pool, HTTP client, selector, process pipe, JAR.
7. **So với workload:** request, in-flight, pool active/idle, thread và process count.
8. **So với thời gian:** chụp lại sau idle và sau một chu kỳ workload giống nhau.
9. **Trace khi cần:** dùng strace ngắn hạn để xác định open/close syscall.
10. **Sửa lifecycle:** thêm close/ownership, giới hạn pool, timeout và backpressure.
11. **Kiểm thử:** lặp workload và xác nhận descriptor count đạt plateau.
12. **Điều chỉnh limit:** chỉ sau khi hiểu mức sử dụng hợp lệ và headroom.

Nếu host báo ENFILE, mở rộng điều tra ra các process khác và file handle toàn hệ thống. Không chỉ tập trung vào JVM đang phát lỗi.

## 19. Ví dụ: truy tìm stream leak trong batch job

Giả sử một batch job đọc từng file trong thư mục. Sau mỗi lần chạy, open FD tăng thêm khoảng 200.

Code có lỗi:

~~~java
for (Path path : files) {
    InputStream input = Files.newInputStream(path);
    processFile(input);
}
~~~

Nếu processFile không sở hữu hoặc đóng stream, mỗi vòng lặp để lại một descriptor.

Cách sửa:

~~~java
for (Path path : files) {
    try (InputStream input = Files.newInputStream(path)) {
        processFile(input);
    }
}
~~~

Quy trình xác minh:

1. Ghi open FD count trước batch.
2. Chạy batch với số file cố định.
3. Chờ tất cả task xử lý hoàn tất.
4. Ghi open FD count sau batch.
5. Lặp lại vài chu kỳ.
6. Kiểm tra /proc/<PID>/fd hoặc lsof xem file descriptor nào còn giữ.
7. Xác nhận số FD trở về baseline hoặc plateau được thiết kế.

Nếu batch chạy song song, mỗi task cần sở hữu stream của file nó đọc và đóng trong chính task đó. Không đóng stream ở parent khi child vẫn đang xử lý.

## 20. Ví dụ: connection pool không phải lúc nào cũng là leak

Giả sử service dùng pool tối đa 40 database connections. Sau warm-up, open FD tăng từ 90 lên 130 rồi ổn định. lsof cho thấy khoảng 40 socket tới database.

Đây có thể là pool đã tạo đủ connection và giữ chúng để tái sử dụng. Để xác nhận:

- Pool maximum thực tế là 40.
- Active/idle count nằm trong giới hạn.
- Connection count không tăng qua các chu kỳ tải.
- Connection được trả về pool sau request.
- Pool shutdown đóng connection khi application dừng.

Nếu open FD tăng 40, 80, 120 sau mỗi chu kỳ trong khi mỗi request lại tạo một pool mới, đó là dấu hiệu owner/lifecycle của pool sai. Cần tìm nơi tạo DataSource/client và đảm bảo một owner quản lý pool theo lifetime phù hợp.

## 21. Kiểm thử descriptor leak

Một test tốt nên đo resource thực tế thay vì chỉ assert object Java đã bị GC.

Kịch bản:

- Chụp số FD baseline.
- Mở và đóng N file/socket theo workload.
- Lặp lại nhiều vòng.
- Chờ task hoàn tất.
- Chụp số FD sau mỗi vòng.
- Xác nhận count đạt plateau trong biên độ cho phép.
- Tạo đường lỗi có exception và cancellation để xác minh close vẫn chạy.
- Kiểm tra socket/connection pool và child process pipe.
- Kiểm tra shutdown để xác nhận shared resource được đóng.

Trên Linux, test integration có thể lấy count từ /proc/self/fd của chính test process hoặc dùng UnixOperatingSystemMXBean. Tránh dùng System.gc() làm bước bắt buộc trước khi đo; mục tiêu là xác nhận close tường minh.

Cũng cần phân biệt descriptor nền của test framework, logging và runtime với descriptor do code đang kiểm thử tạo ra. Chụp baseline sau warm-up và dùng workload lặp lại để loại nhiễu.

## 22. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Chỉ tăng ulimit | Leak vẫn tồn tại, lỗi xuất hiện muộn hơn | Xác định nguồn giữ FD trước |
| Nghĩ open files chỉ là file thường | Bỏ sót socket, pipe, selector và event FD | Phân loại toàn bộ descriptor |
| Dựa vào GC để close | Thời điểm close không xác định | try-with-resources và ownership |
| Không đóng Stream từ Files.lines/walk | File/directory resource bị giữ | Đóng Stream trong try-with-resources |
| Mỗi request tạo HTTP client/pool | Socket tăng theo request | Tái sử dụng client có owner |
| Đóng connection pool từ borrower | Ảnh hưởng component khác | Chỉ owner đóng pool |
| Coi TIME_WAIT là FD leak | Đếm nhầm TCP state đã không còn FD process | Kiểm tra open FD riêng |
| Bỏ qua CLOSE_WAIT | Socket có thể chưa được app đóng | Truy stack và lifecycle socket |
| Chỉ chụp một snapshot | Không thấy xu hướng tăng/plateau | Đo qua nhiều chu kỳ |
| Chạy lsof/strace liên tục | Tăng overhead khi sự cố | Dùng snapshot/tracing có giới hạn |
| Dùng FDSize làm open FD count | Đọc sai kích thước bảng descriptor | Đếm /proc/<PID>/fd |
| Đóng shared resource khi task còn chạy | Worker dùng descriptor đã đóng hoặc được tái sử dụng | Chờ consumer kết thúc rồi cleanup |

## 23. Checklist vận hành

- [ ] Đã phân biệt EMFILE và ENFILE.
- [ ] Đã kiểm tra soft/hard RLIMIT_NOFILE của đúng process.
- [ ] Đã đọc /proc/<PID>/limits thay vì chỉ xem ulimit của shell.
- [ ] Đã đo open FD count và max FD count.
- [ ] Không nhầm FDSize với số descriptor đang mở.
- [ ] Đã phân loại file, socket, pipe, selector và descriptor nội bộ.
- [ ] Đã kiểm tra CLOSE_WAIT, file (deleted) và socket tới dependency.
- [ ] Đã đối chiếu connection pool active/idle/max.
- [ ] Đã kiểm tra Stream, Channel, Socket, Selector, WatchService và Process streams.
- [ ] Mọi resource có owner và close point rõ ràng.
- [ ] API trả resource có hợp đồng ownership cho caller.
- [ ] Cancellation không đóng resource khi task vẫn đang sử dụng.
- [ ] Có baseline sau warm-up và theo dõi sau khi workload idle.
- [ ] Có alert theo open/max ratio và xu hướng tăng.
- [ ] Có backpressure/timeout khi pool hoặc descriptor gần cạn.
- [ ] Dùng lsof/strace có giới hạn và đánh giá overhead.
- [ ] Chỉ tăng limit sau khi đã hiểu nhu cầu hợp lệ và headroom.
- [ ] Đã kiểm thử đường exception, cancellation và shutdown.

## Kết luận

Too many open files thường là dấu hiệu process hoặc kernel không còn descriptor để cấp phát. EMFILE hướng đến giới hạn của process; ENFILE hướng đến giới hạn file handle toàn hệ thống. Descriptor có thể đại diện cho file, socket, pipe, selector hoặc nhiều tài nguyên khác, vì vậy chỉ đếm file dữ liệu sẽ bỏ sót nguyên nhân.

Để truy tìm nguồn giữ, hãy đo open FD count và limit theo thời gian, phân loại /proc/<PID>/fd bằng lsof, đối chiếu socket/pool/process và dùng syscall tracing ngắn hạn khi cần. Trong Java, ưu tiên try-with-resources, ownership rõ ràng và cleanup ở mọi đường exception/cancellation. Connection pool và selector có thể giữ descriptor hợp lệ; điều cần phát hiện là mức tăng không có giới hạn hoặc không trở về plateau sau khi công việc kết thúc.

Tăng giới hạn chỉ phù hợp khi tải hợp lệ cần thêm headroom. Nó không thay thế việc đóng resource, giới hạn concurrency, đặt timeout và quản lý vòng đời. Khi mỗi file, socket, channel, process pipe và pool có owner cùng điểm đóng xác định, ứng dụng giảm nguy cơ cạn descriptor và giữ được khả năng tiếp nhận công việc trong production.

