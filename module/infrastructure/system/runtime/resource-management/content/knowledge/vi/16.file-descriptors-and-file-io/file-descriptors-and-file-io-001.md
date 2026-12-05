# File descriptor, handle và giới hạn mở tệp của tiến trình

## 1. File descriptor là tài nguyên của tiến trình

Khi ứng dụng mở tệp, tạo socket, tạo pipe hoặc yêu cầu hệ điều hành cấp một số đối tượng I/O khác, tiến trình cần một tham chiếu để thao tác với đối tượng đó. Trên Unix và Linux, tham chiếu này thường được biểu diễn bằng một số nguyên không âm gọi là file descriptor (FD).

FD không phải nội dung tệp và cũng không phải đường dẫn. Nó là một chỉ số trong bảng descriptor của tiến trình, trỏ tới trạng thái mở do kernel quản lý. Ứng dụng dùng FD để đọc, ghi, truy vấn hoặc đóng tài nguyên.

Trong Java, ứng dụng thường không thao tác trực tiếp với số FD của hệ điều hành. Các lớp như InputStream, OutputStream, FileChannel, Socket và SocketChannel bọc tài nguyên native bên dưới. Dù không nhìn thấy số descriptor, mỗi stream, channel hoặc socket đang mở vẫn tiêu thụ tài nguyên của process và phải được đóng đúng lúc.

Trong module RUNTIME_RESOURCE_MANAGEMENT, FD và handle cần được quản lý cùng thread, heap, off-heap, socket, connection pool và buffer. Một process có thể còn nhiều heap nhưng vẫn không mở được tệp hoặc socket mới vì đã hết descriptor. Bài này tập trung vào FD, handle, trạng thái open-file description, vòng đời open/close, giới hạn per-process/toàn hệ thống, ngân sách tài nguyên và cách chẩn đoán leak.

## 2. FD, handle và open-file description

### 2.1. FD là chỉ số trong bảng của một process

Trên Unix/Linux, lời gọi open() thường trả về FD nhỏ nhất còn trống trong bảng descriptor của process. Ví dụ:

    int fd = open("/var/log/app.log", O_WRONLY | O_APPEND);

Giá trị fd chỉ có ý nghĩa trong process đang sở hữu descriptor đó. FD 12 của process A không nhất thiết trỏ tới cùng tài nguyên với FD 12 của process B.

Các FD chuẩn thường gặp:

| FD | Tên | Mục đích thường dùng |
|---:|---|---|
| 0 | stdin | Luồng đầu vào chuẩn |
| 1 | stdout | Luồng đầu ra chuẩn |
| 2 | stderr | Luồng lỗi chuẩn |
| 3 trở lên | Application descriptors | File, socket, pipe và tài nguyên khác |

Đây là quy ước phổ biến, không phải mọi process đều giữ đủ ba FD chuẩn trong suốt vòng đời.

### 2.2. Descriptor trỏ tới trạng thái mở do kernel quản lý

Trên Linux, có thể hình dung:

    Process descriptor table
        FD 5 --------+
                     |
                     v
               Open file description
               - current file offset
               - file status flags
                     |
                     v
               Kernel file object / inode

Open-file description chứa trạng thái của một lần mở file, chẳng hạn file offset và các status flags. Descriptor là tham chiếu từ bảng của process tới trạng thái mở đó.

Hai FD được tạo bằng dup() có thể cùng trỏ tới một open-file description và vì vậy chia sẻ file offset cùng một số trạng thái mở. Ngược lại, hai lần open() độc lập cùng một path thường tạo hai open-file description riêng, có offset riêng.

Cần phân biệt descriptor flags như FD_CLOEXEC với file status flags như O_APPEND. Descriptor flag gắn với từng FD; status flag thuộc open-file description và có thể được chia sẻ giữa các descriptor trỏ cùng trạng thái mở.

### 2.3. dup(), fork() và exec()

Các thao tác tạo thêm reference có thể làm tài nguyên vẫn mở sau khi một FD ban đầu được đóng:

- dup()/dup2()/dup3(): tạo descriptor khác trỏ tới cùng open-file description.
- fork(): child process kế thừa các descriptor đang mở theo semantics của hệ điều hành.
- exec(): thay image chương trình; descriptor có FD_CLOEXEC được đóng khi exec thành công, descriptor khác có thể tiếp tục tồn tại.

Khi một FD được close(), chỉ reference đó được đóng. Open-file description và tài nguyên kernel có thể còn sống nếu vẫn có descriptor khác hoặc process khác giữ reference.

Điều này giải thích vì sao một file hoặc pipe không kết thúc vòng đời chỉ vì một code path đã đóng descriptor mà nó nhìn thấy.

### 2.4. Handle là khái niệm rộng hơn

Nhiều nền tảng dùng thuật ngữ handle để chỉ một token đại diện cho đối tượng hệ điều hành. Trên Windows, HANDLE thường là giá trị opaque dùng cho file, process, thread, event, registry key và nhiều loại kernel object. Socket của Windows dùng SOCKET và có API đóng riêng như closesocket().

Java có thể bọc các native handle khác nhau tùy OS. Không nên coi mọi handle là một số FD POSIX hoặc áp dụng giới hạn RLIMIT_NOFILE của Linux cho Windows.

## 3. Những tài nguyên nào tiêu thụ file descriptor?

Tên gọi file descriptor dễ khiến người vận hành chỉ đếm file thường. Trên Linux, nhiều loại tài nguyên I/O khác cũng xuất hiện trong bảng FD.

| Tài nguyên | Ví dụ | Lý do cần descriptor |
|---|---|---|
| Regular file | Log, config, file upload | Đọc/ghi nội dung |
| Directory | Directory stream, watcher | Duyệt hoặc theo dõi thư mục |
| TCP/UDP socket | HTTP client, database connection | Giao tiếp mạng |
| Unix domain socket | IPC, local agent | Giao tiếp giữa process |
| Pipe/FIFO | Pipeline, process communication | Truyền byte giữa đầu đọc/ghi |
| epoll/eventfd | Event loop, notification | Theo dõi hoặc đánh thức I/O |
| inotify instance | File watcher trên Linux | Nhận sự kiện filesystem |
| Device file | Thiết bị hoặc pseudo-device | Truy cập giao diện kernel |
| memfd hoặc anonymous file | Bộ nhớ/file tạm trong kernel | Một số API dùng file descriptor làm handle |

Một số giới hạn khác có thể áp dụng riêng cho tài nguyên liên quan. Ví dụ, số watch trong một inotify instance có giới hạn riêng; tăng FD limit không tự động tăng giới hạn watch. Số thread, process, socket buffer và connection pool cũng có quota riêng.

## 4. Vòng đời của một descriptor

Một descriptor thường đi qua các giai đoạn:

1. Open/create: process yêu cầu kernel mở file, socket, pipe hoặc resource.
2. Acquire: API trả FD hoặc handle để process sử dụng.
3. Use: đọc, ghi, poll, accept, connect hoặc truyền descriptor.
4. Transfer/duplicate: descriptor có thể được dup, kế thừa hoặc gửi qua IPC.
5. Close: owner đóng descriptor khi không còn sử dụng.
6. Release: kernel giải phóng trạng thái mở khi không còn reference liên quan.

Vòng đời cần có owner rõ ràng. Code mở tài nguyên phải biết ai chịu trách nhiệm đóng, có chuyển ownership cho component khác hay không và đường cleanup khi khởi tạo thất bại.

### 4.1. Đóng đúng một lần và đúng owner

Nếu hai component cùng nghĩ mình sở hữu một descriptor hoặc wrapper, một component có thể đóng khi component còn lại vẫn đang sử dụng. Ngược lại, nếu không component nào nhận trách nhiệm đóng, descriptor bị leak.

Với API Java, cần xác định object nào sở hữu stream/channel và object nào chỉ mượn nó. Nếu một wrapper đóng underlying stream, các wrapper khác dùng cùng stream có thể trở nên invalid.

### 4.2. Close trong mọi đường thực thi

Tài nguyên cần được đóng dù xử lý thành công hay ném exception. Java nên dùng try-with-resources:

    try (InputStream input = Files.newInputStream(path)) {
        process(input);
    }

Với nhiều tài nguyên:

    try (InputStream input = Files.newInputStream(source);
         OutputStream output = Files.newOutputStream(target)) {
        copy(input, output);
    }

Java gọi close() khi rời khỏi block, kể cả khi body ném exception. Nếu close() cũng lỗi, lỗi đóng thường được ghi nhận dưới dạng suppressed exception trên lỗi chính.

Không dựa vào finalizer hoặc Cleaner để đóng file/socket có giới hạn. Thời điểm GC chạy không được bảo đảm và tài nguyên có thể bị giữ tới khi process gần hết FD.

### 4.3. Đóng wrapper có thể đóng underlying resource

BufferedInputStream, DataInputStream, Reader, Writer hoặc channel wrapper thường sở hữu hoặc đóng resource bên dưới theo hợp đồng API. Khi tạo nhiều wrapper quanh cùng stream, cần thống nhất component nào là owner và wrapper nào chỉ được mượn.

Tránh đóng cùng resource từ nhiều nơi mà không có giao thức ownership. Một số lớp close có thể idempotent, nhưng không nên dựa vào điều đó để che giấu lifecycle không rõ ràng.

## 5. Giới hạn số descriptor trên Linux

Linux có giới hạn FD cho từng process và giới hạn tài nguyên file ở cấp hệ thống.

### 5.1. RLIMIT_NOFILE: soft limit và hard limit

RLIMIT_NOFILE là giới hạn descriptor của một process:

- Soft limit: giới hạn đang có hiệu lực đối với process; process thường không thể vượt mức này khi mở FD mới.
- Hard limit: trần mà process không có quyền đặc biệt không thể tự nâng vượt qua.

Có thể xem giới hạn của shell hiện tại bằng:

    ulimit -Sn
    ulimit -Hn

Hai lệnh này cho biết limit của shell, không nhất thiết là limit của JVM service đang chạy. Process kế thừa limit từ môi trường khởi chạy và có thể có cấu hình khác.

Kiểm tra process cụ thể trên Linux:

    cat /proc/<pid>/limits

Tìm dòng Max open files để biết soft/hard limit của process đó.

### 5.2. Đếm FD đang mở

Có thể đếm descriptor của process:

    ls -1 /proc/<pid>/fd | wc -l

Danh sách này là snapshot tại thời điểm kiểm tra; FD có thể được mở/đóng trong lúc lệnh chạy. Không dùng một lần đếm đơn lẻ để kết luận leak.

Để xem đích của từng FD:

    ls -l /proc/<pid>/fd

Symlink có thể hiển thị path file, socket, pipe hoặc loại kernel object khác. Với file đã bị unlink nhưng còn mở, kết quả có thể chứa hậu tố deleted.

### 5.3. Giới hạn toàn hệ thống

Linux còn có giới hạn file handle ở cấp hệ thống, thường quan sát qua:

    cat /proc/sys/fs/file-max
    cat /proc/sys/fs/file-nr

file-max là ngưỡng file handle cấp hệ thống. file-nr thể hiện số file handle được cấp phát và các trường liên quan theo kernel version. Đây là accounting cấp host, khác với số FD của riêng một process.

Khi nhiều process cùng mở lượng lớn file/socket, hệ thống có thể chạm giới hạn toàn cục dù từng process chưa chạm RLIMIT_NOFILE.

### 5.4. EMFILE và ENFILE

Hai lỗi thường bị nhầm:

| Lỗi | Ý nghĩa thường gặp | Phạm vi |
|---|---|---|
| EMFILE | Process đã đạt giới hạn FD của chính nó | Per-process |
| ENFILE | Hệ thống đã cạn file table/file handle toàn cục | System-wide |

Khi open(), socket(), accept() hoặc API liên quan thất bại với EMFILE, tăng giới hạn của process có thể là một phần giải pháp nhưng trước hết cần tìm lý do descriptor đang bị giữ.

Nếu gặp ENFILE, cần xem tổng tải file handle trên host và các process khác. Chỉ tăng RLIMIT_NOFILE của một process không giải quyết được giới hạn toàn hệ thống.

## 6. Cấu hình giới hạn cho service và container

Giới hạn của process được thiết lập từ môi trường khởi chạy. Thay đổi trong shell sau khi JVM đã chạy không tự động thay đổi limit của process đó.

### 6.1. systemd

Với service chạy dưới systemd, cấu hình LimitNOFILE trong unit hoặc override phù hợp. Có thể kiểm tra cấu hình hiệu lực bằng:

    systemctl show <service-name> -p LimitNOFILE

Sau khi thay đổi unit, cần reload cấu hình và restart service theo quy trình vận hành. Xác minh lại /proc/<pid>/limits sau khi process mới khởi động.

### 6.2. Container runtime

Docker có thể đặt nofile ulimit khi tạo container, ví dụ qua cấu hình runtime hoặc tùy chọn --ulimit nofile=soft:hard. Giá trị thực tế cần được kiểm tra bên trong process/container.

Trong Kubernetes, limit có thể phụ thuộc container runtime, node configuration và cách workload được khởi chạy. Không giả định khai báo CPU/memory resources trong Pod tự động đặt RLIMIT_NOFILE. Hãy kiểm tra limit của process trong container đang chạy.

### 6.3. Không đặt giới hạn quá lớn một cách mù quáng

Tăng nofile có thể giúp một service có nhiều socket/file hợp lệ, nhưng cũng cho phép process tiêu thụ nhiều kernel resource hơn. Nếu host có nhiều replica, tổng số descriptor có thể vượt khả năng hệ thống.

Đặt limit dựa trên capacity host, số process, số replica tối đa, connection pool và headroom. Đồng thời giới hạn ở tầng ứng dụng để process không thể tạo số kết nối hoặc file không kiểm soát.

## 7. Lập ngân sách FD cho một ứng dụng

Đừng chỉ lấy số file log đang mở để đặt limit. Hãy liệt kê mọi nhóm descriptor có thể tồn tại đồng thời.

Một mô hình:

    FD budget
      = standard descriptors
      + log and application files
      + inbound sockets
      + outbound sockets
      + database connections
      + message broker connections
      + pipes and event-loop descriptors
      + file watchers and temporary resources
      + diagnostic/control descriptors
      + safety headroom

Ví dụ minh họa cho một JVM service:

| Nhóm | Số FD dự kiến |
|---|---:|
| stdin/stdout/stderr và control | 10 |
| Log, config và file thường | 30 |
| HTTP inbound sockets | 300 |
| Outbound HTTP connections | 180 |
| Database pool | 40 |
| Broker và cache connections | 50 |
| Pipe, event loop, watcher | 30 |
| File upload và temporary work | 60 |
| Tổng cơ sở | 700 |
| Headroom 40% | 280 |
| Ngân sách mục tiêu | 980 |

Các số chỉ để minh họa cách lập ngân sách. Cần đo số FD thực tế trong peak traffic và khi deploy/rotation. Nếu cấu hình soft limit là 1.024, ngân sách 980 có thể quá sát vì workload có burst và tài nguyên tạm.

### 7.1. Tính theo số replica

Nếu mỗi replica có thể mở 700 FD và hệ thống chạy tối đa 8 replica, tổng số FD ở cấp host/cluster có thể lên tới 5.600, chưa tính sidecar, agent và process khác.

Cần xác định replica có nằm trên cùng node hay phân tán. Giới hạn per-process áp dụng riêng từng JVM, còn system-wide limit được chia sẻ bởi process trên host.

### 7.2. Connection pool nhân với số dependency

Một ứng dụng có thể có nhiều pool: database primary, read replica, HTTP client, Redis, broker và service discovery. Mỗi pool có capacity riêng và mỗi connection/socket có thể tiêu thụ FD.

Tổng ngân sách cần cộng theo cấu hình tối đa của từng pool, không chỉ lấy pool lớn nhất. Cần tính cả connection đang mở khi pool idle nếu implementation giữ socket để tái sử dụng.

### 7.3. Headroom cho hoạt động vận hành

Dành FD cho log rotation và file mới, health check, metrics exporter, admin endpoint, deploy/reload, file tạm, kết nối phục hồi sau network failure và công cụ chẩn đoán được phép.

Không dùng hết soft limit trong trạng thái bình thường. Khi process chạm trần, ngay cả thao tác mở log hoặc tạo socket phục hồi cũng có thể thất bại.

## 8. File descriptor và Java I/O

Java cung cấp các abstraction để mở và đóng tài nguyên mà không buộc ứng dụng quản lý số FD native trực tiếp.

### 8.1. Files và stream

Ví dụ đọc file:

    try (BufferedReader reader =
             Files.newBufferedReader(path, StandardCharsets.UTF_8)) {
        String line;
        while ((line = reader.readLine()) != null) {
            process(line);
        }
    }

Files.newBufferedReader() tạo reader gắn với file. Khi close(), reader đóng stream và underlying file resource theo hợp đồng API.

Các API tương tự gồm Files.newInputStream(), Files.newOutputStream(), Files.lines() và DirectoryStream. Với API trả về Stream hoặc DirectoryStream, cần đóng khi hoàn tất:

    try (Stream<String> lines = Files.lines(path)) {
        lines.forEach(this::process);
    }

Không giả định terminal operation trên Stream tự động đóng file-backed stream. Hãy dùng try-with-resources.

### 8.2. FileChannel

FileChannel cung cấp thao tác đọc/ghi, vị trí, truncate, force và mapping. Channel cần được đóng:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {
        ByteBuffer buffer = ByteBuffer.allocate(8192);
        while (channel.read(buffer) >= 0) {
            buffer.flip();
            consume(buffer);
            buffer.clear();
        }
    }

FileChannel có thể được chia sẻ hoặc wrap theo API; cần hiểu close của channel ảnh hưởng tới underlying resource và các view liên quan như thế nào.

### 8.3. Socket và channel

Socket, ServerSocket, DatagramSocket, SocketChannel và ServerSocketChannel đều sở hữu tài nguyên hệ điều hành. Dùng try-with-resources hoặc lifecycle của client/server framework để đóng chúng.

Một connection pool có thể giữ socket mở sau khi request hoàn tất. Đó là hành vi hợp lệ nếu pool sở hữu và quản lý connection. Không đóng socket sau mỗi request nếu client pool yêu cầu tái sử dụng; thay vào đó, trả connection về pool theo API.

### 8.4. API bất đồng bộ

AsynchronousFileChannel hoặc asynchronous socket operation có thể tiếp tục dùng tài nguyên sau khi method khởi tạo đã trả về. Owner phải giữ channel sống trong suốt operation và đóng sau khi các completion handler không còn cần nó.

Không đóng channel chỉ vì caller đã timeout nếu callback hoặc operation vẫn đang dùng tài nguyên, trừ khi API quy định close là cơ chế hủy và code xử lý completion/error tương ứng.

## 9. File descriptor leak trong Java

FD leak xảy ra khi ứng dụng mở file/socket/channel nhưng không đóng, hoặc reference giữ resource sống lâu hơn dự kiến.

Nguyên nhân thường gặp:

- Thiếu try-with-resources.
- Exception xảy ra trước khi close.
- File-backed Stream không được đóng.
- Socket/HTTP response body không được consume hoặc close theo hợp đồng client.
- Connection lấy từ pool không được trả.
- WatchService hoặc DirectoryStream không được đóng.
- Async callback giữ channel sau khi request kết thúc.
- Native library mở FD nhưng không cung cấp/được gọi API close.
- Thread hoặc cache giữ object wrapper làm resource không được thu hồi.

### 9.1. Vì sao GC không đủ?

Một object Java có thể giữ FileInputStream hoặc SocketChannel. Nếu object vẫn reachable, GC không thể thu hồi wrapper. Ngay cả khi object không còn reachable, việc thu hồi native resource qua cơ chế fallback không diễn ra ngay và không được dùng thay explicit close.

Tài nguyên kernel có giới hạn hữu hạn. Một leak nhỏ theo mỗi request có thể tích lũy tới khi process chạm EMFILE.

### 9.2. Leak có thể xuất hiện theo thời gian

Ví dụ, mỗi request mở một file upload nhưng chỉ đóng khi thành công. Nếu 1% request ném exception trước close và tải là 500 request/giây, số FD bị giữ có thể tăng dần đáng kể.

Hãy đo số FD theo thời gian và đối chiếu với request rate, lỗi, deploy, file upload và connection pool. Tăng FD theo tải rồi giảm khi tải hạ có thể là workload bình thường; tăng liên tục dù tải ổn định hoặc giảm là dấu hiệu cần điều tra.

## 10. Chẩn đoán FD exhaustion trên Linux

### 10.1. Xác nhận process có chạm giới hạn không

Kiểm tra:

    cat /proc/<pid>/limits
    ls -1 /proc/<pid>/fd | wc -l

So sánh số FD hiện mở với Max open files. Đừng nhầm limit của shell với limit của JVM process.

### 10.2. Phân loại descriptor

Dùng:

    ls -l /proc/<pid>/fd

Có thể thấy path file log hoặc config, socket:[inode], pipe:[inode], anon_inode:[eventpoll] hoặc loại anonymous inode khác, và file có hậu tố deleted.

Đếm theo nhóm giúp xác định số socket tăng, file upload bị giữ hay event-loop resource tăng.

### 10.3. Dùng lsof

Lệnh phổ biến:

    lsof -p <pid>

Có thể lọc theo loại hoặc path để xem process giữ file/socket nào. Một số hệ thống production không cài lsof; /proc/<pid>/fd là nguồn thay thế trên Linux.

Để tìm file đã bị xóa nhưng vẫn mở, tìm các entry có deleted trong output. File đã unlink vẫn chiếm tài nguyên và dung lượng cho tới khi descriptor cuối cùng đóng.

### 10.4. Theo dõi open/close theo thời gian

strace có thể quan sát các syscall liên quan:

    strace -f -p <pid> -e trace=openat,close,dup,dup2,dup3,socket,accept4,pipe2,eventfd2,inotify_init1,epoll_create1

Dùng trong cửa sổ điều tra có kiểm soát vì tracing có thể tạo overhead và lượng log lớn. Nếu thấy open tăng nhưng close không tương xứng, thu hẹp theo thread, syscall và đường code.

Không chạy tracing kéo dài trên production mà chưa đánh giá tác động và dữ liệu nhạy cảm trong đường dẫn file.

## 11. Phân biệt leak với tải hợp lệ và resource pooling

Không phải mọi FD tăng đều là leak.

| Mẫu quan sát | Khả năng | Cách xác minh |
|---|---|---|
| Socket count tăng cùng số request đang chạy rồi giảm | Concurrency bình thường | Đối chiếu active request và connection |
| Socket count ổn định ở mức pool max | Connection pool giữ connection để reuse | Kiểm tra pool size và idle connection |
| FD tăng qua mỗi deploy và không giảm | Leak hoặc cleanup thiếu | So sánh process, thread, loader và file path |
| Deleted file vẫn xuất hiện trong /proc/PID/fd | File đã unlink nhưng còn mở | Tìm owner và close path |
| File FD tăng cùng batch processing rồi giảm | Workload tạm thời | So sánh batch size và peak concurrency |
| EMFILE nhưng FD count thấp hơn dự kiến | Limit thực tế thấp hoặc race/namespace | Kiểm tra /proc/PID/limits và thời điểm snapshot |
| ENFILE | Có thể cạn giới hạn toàn hệ thống | Kiểm tra file-nr, file-max và process khác |

Connection pool thường giữ socket mở có chủ đích. Không đóng mọi connection idle chỉ để làm FD count giảm nếu điều đó làm mất hiệu quả pool. Cần so với cấu hình max, idle timeout và capacity tổng.

## 12. Xử lý EMFILE và ENFILE

### 12.1. Khi gặp EMFILE

Các bước xử lý:

1. Xác nhận process và soft/hard RLIMIT_NOFILE.
2. Đếm và phân loại FD đang mở.
3. Xác định nhóm tăng bất thường: socket, file, pipe, watcher hay native resource.
4. Kiểm tra log, upload, connection pool và async task lifecycle.
5. Khắc phục đường không đóng hoặc giới hạn concurrency.
6. Chỉ tăng limit nếu workload hợp lệ cần capacity lớn hơn và host còn đủ headroom.
7. Restart có kiểm soát nếu process không còn khả năng phục hồi, đồng thời giữ bằng chứng chẩn đoán.

Một số server dùng kỹ thuật dự phòng như giữ sẵn một FD để có thể accept một connection rồi đóng ngay khi gặp EMFILE. Đây là kỹ thuật giảm tác động trong một số server loop, không phải cách sửa leak. Ứng dụng Java thường nên dựa vào framework/server đã xử lý tình huống này.

### 12.2. Khi gặp ENFILE

Kiểm tra file handle cấp hệ thống, số process trên node và các workload khác. Có thể một process khác đang giữ lượng lớn file/socket.

Phối hợp với quản trị node để đánh giá system-wide limit và kernel capacity. Không tăng giới hạn toàn hệ thống nếu chưa hiểu tổng memory/kernel resource và số process có thể tiêu thụ.

### 12.3. Trả lỗi có kiểm soát

Khi không thể mở file hoặc socket mới, ứng dụng nên trả lỗi retryable phù hợp, không retry ngay vô hạn, giảm admission/concurrency nếu dependency hoặc FD budget đã bão hòa, giữ log/metrics tối thiểu và tránh mở thêm diagnostic file không cần thiết.

## 13. Windows handle và khác biệt nền tảng

Trên Windows, HANDLE là giá trị opaque đại diện nhiều loại kernel object. File handle, process handle, thread handle, event và registry key có thể cùng được phản ánh trong handle count của process. Socket dùng SOCKET và Winsock API.

Do đó:

- Handle count của process không tương đương số file descriptor POSIX.
- RLIMIT_NOFILE và EMFILE/ENFILE là khái niệm POSIX/Linux, không áp dụng trực tiếp.
- CloseHandle() và closesocket() có hợp đồng riêng.
- Một số Java API che giấu khác biệt này nhưng vẫn cần close object đúng lifecycle.

Có thể dùng Process Explorer, Handle hoặc công cụ hệ điều hành tương ứng để xem handle đang mở và đối tượng được giữ. Trên Windows, xem riêng handle count, file handles và socket resources nếu công cụ hỗ trợ.

## 14. Theo dõi và cảnh báo

Các metric nên có:

- Số FD/handle đang mở theo process.
- Soft/hard limit và tỷ lệ sử dụng FD.
- Số socket theo trạng thái nếu có thể đo.
- Số connection active/idle trong từng pool.
- Số file stream/channel đang mở theo component.
- Số open/close và lỗi mở tài nguyên.
- Số lỗi EMFILE/ENFILE hoặc lỗi tương đương.
- Số file deleted nhưng còn mở.
- Số task đang giữ resource và thời gian giữ.
- Số watcher, pipe và event-loop descriptor.

Một cảnh báo có thể dựa trên tỷ lệ:

    FD utilization = open FD / soft limit

Ngưỡng cảnh báo cần dựa trên baseline và headroom. Ví dụ, cảnh báo khi vượt 70% trong một khoảng thời gian hoặc tăng liên tục dù traffic không tăng. Không chỉ cảnh báo khi đạt 100%, vì khi đó process có thể đã không mở được log hoặc socket phục hồi.

### 14.1. Metric theo component

Nếu mọi FD chỉ được đo ở cấp process, khó xác định owner. Có thể instrument wrapper quản lý file/socket hoặc pool để ghi số resource đang mở theo component.

Tránh label có cardinality cao như full file path hoặc request ID. Dùng component name, resource type và pool name; chi tiết path có thể nằm trong log có kiểm soát.

### 14.2. Đối chiếu với các tài nguyên khác

FD exhaustion có thể cùng xuất hiện với thread leak hoặc connection pool saturation. Theo dõi song song thread count, heap/off-heap và RSS, connection pool active/pending/idle, request concurrency và queue depth, CPU/I/O wait, container memory và node-level resource pressure.

Một process mở quá nhiều socket có thể tăng FD, kernel memory, socket buffer và số task chờ cùng lúc.

## 15. Những sai lầm thường gặp

1. Chỉ đếm regular file và quên socket, pipe, eventfd hoặc watcher.
2. Nghĩ FD là đường dẫn hoặc nội dung file.
3. Nghĩ close một FD luôn đóng open-file description ngay cả khi descriptor khác còn tham chiếu.
4. Dùng limit của shell để kết luận limit của JVM process.
5. Nhầm EMFILE với ENFILE.
6. Tăng nofile mà không tìm FD leak hoặc tính capacity host.
7. Dùng GC/Cleaner thay cho close xác định.
8. Quên đóng Files.lines(), DirectoryStream hoặc stream file-backed.
9. Đóng socket sau mỗi request dù connection pool cần giữ để reuse.
10. Trả connection pool không đúng API hoặc giữ response body chưa đóng.
11. Đóng channel trong khi async operation còn dùng.
12. Không tính tổng FD theo số pool và replica.
13. Bỏ qua file đã deleted nhưng descriptor vẫn mở.
14. Chỉ xem một snapshot thay vì xu hướng theo thời gian.
15. Chạy strace/lsof tracing quá lâu mà không đánh giá overhead.
16. Áp dụng giới hạn Linux trực tiếp cho Windows HANDLE.

## 16. Quy trình review và vận hành

Khi thiết kế hoặc điều tra FD, hãy xác nhận:

1. Liệt kê loại tài nguyên có thể mở: file, socket, pipe, watcher, event loop và native handle.
2. Xác định owner của mỗi stream/channel/socket.
3. Dùng try-with-resources hoặc lifecycle close rõ ràng.
4. Kiểm tra mọi nhánh exception, timeout, cancellation và shutdown.
5. Xác định wrapper nào đóng underlying resource.
6. Kiểm tra async operation không dùng resource sau khi close.
7. Đọc RLIMIT_NOFILE thực tế của process.
8. Kiểm tra system-wide file handle capacity trên Linux.
9. Lập budget theo pool size, peak concurrency, replica và headroom.
10. Đặt admission/concurrency limit để không mở quá nhiều resource đồng thời.
11. Theo dõi open count, close count, utilization và lỗi EMFILE/ENFILE.
12. Khi nghi leak, phân loại /proc/PID/fd hoặc dùng lsof để tìm nhóm tăng.
13. Dùng syscall tracing có kiểm soát để xác định open/close không cân bằng.
14. Kiểm thử tải đỉnh, deploy, log rotation, upload và shutdown.
15. Xác minh FD count ổn định sau khi workload kết thúc.

File descriptor và handle là tài nguyên hữu hạn của process. Quản lý đúng đòi hỏi biết loại tài nguyên nào đang mở, ai sở hữu nó và khi nào phải đóng. Hãy tính giới hạn theo tổng file, socket, pipe, watcher và connection pool; kiểm tra limit thực tế của process; và theo dõi xu hướng open/close. Khi FD budget gắn với admission control và lifecycle rõ ràng, ứng dụng tránh được EMFILE/ENFILE và giữ khả năng phục hồi khi tải tăng.

