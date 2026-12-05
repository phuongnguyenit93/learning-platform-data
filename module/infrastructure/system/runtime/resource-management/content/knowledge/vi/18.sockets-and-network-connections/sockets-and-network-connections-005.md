# Giới hạn kết nối đang mở và hàng đợi chấp nhận kết nối

## 1. Kết nối mạng cũng là tài nguyên hữu hạn

Một server có thể nhận nhiều kết nối TCP cùng lúc, nhưng mỗi kết nối đang được giữ thường tiêu thụ nhiều tài nguyên: socket/FD hoặc handle, kernel memory cho trạng thái TCP và buffer, object Java, buffer ứng dụng, TLS state, thread hoặc task đang xử lý. Nếu số kết nối tăng không giới hạn, process có thể hết file descriptor, cạn memory, tăng context switching hoặc làm dependency phía sau quá tải.

TCP listen backlog là một hàng đợi ở tầng kernel dành cho kết nối đang chờ ứng dụng accept. Nó giúp hấp thụ burst trong thời gian ngắn khi tốc độ kết nối đến cao hơn tốc độ accept. Backlog không phải giới hạn tổng số kết nối đã được ứng dụng chấp nhận và cũng không thay thế admission control ở tầng ứng dụng.

Trong module RUNTIME_RESOURCE_MANAGEMENT, giới hạn kết nối cần được tính cùng FD, thread, heap/off-heap, socket buffer, connection pool, CPU và giới hạn container. Bài này tập trung vào:

- Vòng đời một TCP connection từ SYN tới accept và close.
- Phân biệt active connection, accept queue và SYN backlog.
- Cách listen backlog được giới hạn bởi kernel.
- Cách đặt giới hạn số kết nối ứng dụng đang giữ.
- Lập ngân sách socket/FD/memory theo process, replica và host.
- Kết hợp accept loop với bounded executor, virtual threads và admission control.
- Xử lý overload, timeout, shutdown và quan sát hàng đợi.

## 2. Vòng đời một kết nối TCP tới server

Một kết nối TCP inbound trải qua các giai đoạn khái quát:

1. Client gửi SYN tới địa chỉ và port của server.
2. Kernel server xử lý yêu cầu bắt tay và gửi SYN-ACK.
3. Client gửi ACK hoàn tất bắt tay.
4. Kết nối đã thiết lập được đưa vào hàng đợi chờ accept theo semantics của hệ điều hành.
5. Server gọi accept() và nhận socket đại diện cho kết nối.
6. Ứng dụng xử lý giao thức, đọc/ghi dữ liệu và giữ socket trong thời gian cần thiết.
7. Một phía đóng kết nối; TCP đi qua các trạng thái đóng và giải phóng tài nguyên theo protocol.

Điểm quan trọng là kết nối có thể đã hoàn tất TCP handshake nhưng ứng dụng chưa gọi accept(). Nó đang chờ trong kernel accept queue. Sau khi accept() trả về, ứng dụng sở hữu socket mới và phải đóng socket khi phiên làm việc kết thúc.

### 2.1. Listener và accepted socket là hai tài nguyên khác nhau

Server thường giữ một listening socket gắn với local address/port. Mỗi lần accept thành công, kernel trả về một socket riêng cho connection đó.

Một listener có thể phục vụ hàng nghìn accepted sockets. Listener không biến thành socket của từng client; nó tiếp tục chờ accept connection tiếp theo.

Trong process, listener và mỗi accepted socket thường tiêu thụ descriptor/handle riêng. Vì vậy, giới hạn FD phải tính cả listener, accepted sockets, outbound sockets và các file/pipe khác.

### 2.2. Established không có nghĩa application đang xử lý

Có ít nhất ba nhóm cần phân biệt:

- Kết nối đang chờ hoàn tất handshake.
- Kết nối đã established nhưng còn nằm trong accept queue.
- Kết nối đã được accept và ứng dụng đang giữ socket.

Các nhóm này tiêu thụ tài nguyên ở những nơi khác nhau. Nếu accept queue tăng, accept loop có thể chậm hoặc bị block. Nếu accepted connection tăng, ứng dụng có thể giữ quá nhiều session, task hoặc socket. Nếu SYN queue tăng, vấn đề có thể nằm ở handshake, network hoặc SYN flood.

## 3. Listen backlog và accept queue

Khi server gọi listen(), nó yêu cầu kernel đưa socket vào trạng thái lắng nghe và cung cấp backlog. Backlog biểu thị sức chứa tối đa được yêu cầu cho các kết nối đã hoàn tất bắt tay nhưng đang chờ ứng dụng accept, theo semantics của hệ điều hành.

Trên Linux, tham số backlog của listen() giới hạn hàng đợi các kết nối đã established đang chờ accept. Giá trị thực tế bị giới hạn bởi net.core.somaxconn. Nếu ứng dụng yêu cầu lớn hơn somaxconn, kernel giới hạn xuống mức cấu hình cho phép.

### 3.1. Backlog không phải max connections

Giả sử backlog là 256. Điều đó không có nghĩa server chỉ có thể có 256 kết nối TCP. Sau khi accept(), socket rời accept queue và được ứng dụng giữ. Server có thể có hàng nghìn accepted connections nếu FD, memory, CPU và giới hạn ứng dụng cho phép.

Ngược lại, một server có thể đặt max active connections là 500 nhưng backlog chỉ 64. Khi accept loop tạm thời không theo kịp, một burst có thể làm accept queue đầy dù ứng dụng chưa đạt 500 active connections.

Hai giới hạn phục vụ hai mục tiêu khác nhau:

| Giới hạn | Bảo vệ điều gì? | Khi chạm ngưỡng |
|---|---|---|
| Listen backlog | Kết nối established đang chờ accept trong kernel | Kết nối mới có thể bị trì hoãn, retransmit, drop hoặc thất bại tùy OS/kernel |
| Max accepted connections | Socket mà ứng dụng đang giữ | Ứng dụng phải chờ, từ chối hoặc đóng connection mới |
| Worker/queue capacity | Công việc xử lý connection | Task bị queue, reject hoặc xử lý chậm |
| FD limit | Tổng descriptor của process | open/accept/socket có thể thất bại |
| System socket/kernel budget | Tài nguyên mạng toàn host | Nhiều process có thể bị ảnh hưởng |

### 3.2. Backlog là bộ đệm cho burst, không phải throughput

Tăng backlog có thể hấp thụ một đợt kết nối đến nhanh trong khi accept loop đang bận. Nó không làm server xử lý request nhanh hơn và không tăng capacity của database hoặc HTTP dependency.

Nếu backlog quá lớn, client có thể chờ lâu hơn trong queue thay vì nhận phản hồi quá tải sớm. Độ trễ tăng và tài nguyên kernel bị giữ lâu hơn. Chọn backlog dựa trên burst dự kiến, tốc độ accept và giới hạn latency, không chỉ chọn số lớn nhất.

## 4. SYN backlog khác accept queue

TCP handshake có trạng thái chưa hoàn tất và trạng thái đã hoàn tất. Trên Linux, hàng đợi SYN chưa hoàn tất được điều khiển riêng với accept queue.

- SYN backlog chứa yêu cầu kết nối đang ở giai đoạn handshake chưa hoàn tất.
- Accept queue chứa kết nối đã established nhưng đang chờ ứng dụng gọi accept().

net.ipv4.tcp_max_syn_backlog liên quan đến yêu cầu kết nối chưa hoàn tất trên Linux. net.core.somaxconn giới hạn backlog listen cho kết nối đã hoàn tất đang chờ accept.

SYN cookies có thể được kernel sử dụng trong một số điều kiện để giảm nhu cầu giữ trạng thái cho SYN request. Chúng không thay thế giới hạn accepted connections ở tầng ứng dụng.

Khi chẩn đoán, không kết luận accept loop chậm chỉ từ số liệu SYN queue cao. Cần phân biệt vấn đề handshake/network với việc ứng dụng không accept đủ nhanh.

## 5. Backlog trong Java ServerSocket và ServerSocketChannel

Java cho phép truyền backlog khi bind listener:

    ServerSocket server = new ServerSocket(port, backlog);

Hoặc với NIO:

    ServerSocketChannel channel = ServerSocketChannel.open();
    channel.bind(new InetSocketAddress(port), backlog);

Backlog là số kết nối chờ được yêu cầu cho listener. Giá trị thực tế phụ thuộc OS, network stack và provider. Nếu backlog bằng hoặc nhỏ hơn 0, implementation có thể dùng giá trị mặc định theo nền tảng.

Không coi tham số Java là bảo đảm rằng kernel sẽ cấp đúng chính xác số slot. Trên Linux, yêu cầu có thể bị cap bởi somaxconn. Trên nền tảng khác, semantics và giới hạn có thể khác.

### 5.1. Socket options không thay thế backlog

SO_RCVBUF và SO_SNDBUF điều khiển kích thước buffer nhận/gửi của socket theo semantics của hệ điều hành. Chúng không đặt max accepted connections và không thay thế listen backlog.

SO_REUSEADDR, SO_REUSEPORT và keepalive cũng giải quyết các vấn đề khác. Không tăng các socket option này như một cách chung để xử lý backlog đầy.

## 6. Giới hạn số kết nối đang mở ở tầng ứng dụng

Ứng dụng cần một giới hạn riêng cho số socket đã accept và đang được giữ. Có thể dùng semaphore, counter có kiểm soát hoặc connection manager.

Ví dụ:

    Semaphore connectionSlots = new Semaphore(500);

    if (!connectionSlots.tryAcquire()) {
        rejectConnection();
        return;
    }

    try {
        handleConnection(socket);
    } finally {
        connectionSlots.release();
    }

Ví dụ này minh họa một slot cho mỗi connection đang được xử lý. Trong code thực tế, phải đóng socket trước khi trả slot và phải bảo đảm slot được trả nếu executor từ chối task hoặc task bị hủy trước khi bắt đầu.

### 6.1. Permit đại diện accepted connection hay operation?

Cần xác định semantics:

- Nếu permit đại diện accepted connection, giữ permit suốt vòng đời socket, kể cả khi session idle.
- Nếu permit chỉ đại diện request đang xử lý, trả permit sau mỗi request nhưng socket keep-alive vẫn có thể mở lâu dài.
- Nếu permit đại diện worker slot, nó chỉ giới hạn công việc đang chạy; không giới hạn tổng socket idle.

Một server HTTP keep-alive có thể có ít request đang chạy nhưng rất nhiều socket đang mở. Vì vậy, concurrency request và số connection mở phải có metric/limit riêng.

### 6.2. Admission trước hay sau accept?

Có hai chiến lược:

**Acquire trước accept:** accept loop chỉ gọi accept khi còn slot. Khi hết slot, kernel accept queue hấp thụ burst. Client có thể chờ lâu hơn và queue có thể đầy.

**Accept rồi mới acquire:** server nhận socket, thử lấy permit; nếu không còn capacity thì đóng ngay hoặc trả lỗi protocol nếu có thể. Cách này làm backlog được rút nhanh hơn nhưng socket được tạo trong thời gian ngắn và process cần FD headroom.

Chọn theo mục tiêu: giữ kết nối chờ, từ chối sớm hay bảo vệ accept loop. Không để accept loop bị block lâu trong logic nghiệp vụ hoặc chờ dependency.

## 7. Lập ngân sách FD và socket

Mỗi accepted socket thường tiêu thụ một FD/handle trong process. Outbound socket cũng tiêu thụ một descriptor. Ngoài ra, process cần FD cho listener, log, config, pipe, event loop, file upload và diagnostic endpoint.

Một mô hình ngân sách:

    FD budget
      = listeners
      + max accepted sockets
      + outbound HTTP sockets
      + database connections
      + broker/cache sockets
      + files, logs, pipes and event loop
      + temporary and diagnostic descriptors
      + safety headroom

Ví dụ minh họa:

| Nhóm | Số lượng dự kiến |
|---|---:|
| Listener và control sockets | 12 |
| Accepted inbound connections | 600 |
| Outbound HTTP connections | 160 |
| Database pool | 40 |
| Broker và cache | 50 |
| File, log, pipe, watcher | 80 |
| Tổng cơ sở | 942 |
| Headroom 30% | 283 |
| Ngân sách mục tiêu | 1.225 |

Đây chỉ là ví dụ tính toán. Đo peak FD thực tế và kiểm tra soft RLIMIT_NOFILE của đúng process. Không đặt max accepted connections sát bằng toàn bộ FD limit vì ứng dụng còn cần mở log, file tạm, socket outbound và tài nguyên phục hồi.

### 7.1. Tổng capacity theo replica

Nếu mỗi replica cho phép 600 accepted connections và autoscaling có thể chạy 8 replica, hệ thống có thể tạo tới 4.800 inbound connections, chưa kể outbound pool và các process khác.

Nếu dependency chỉ chịu được 1.000 request đồng thời, tăng số connection server không làm dependency có thêm capacity. Cần quota theo replica, admission toàn cục hoặc giới hạn ở gateway/load balancer.

### 7.2. FD limit và system-wide limit

Trên Linux, RLIMIT_NOFILE giới hạn FD của process. Hệ thống cũng có giới hạn file handle toàn cục. Mỗi container có thể có giới hạn kế thừa từ runtime hoặc node.

Kiểm tra process:

    cat /proc/<pid>/limits
    ls -1 /proc/<pid>/fd | wc -l

Không dùng ulimit của shell làm bằng chứng cho limit của JVM đang chạy. Cần đọc /proc/PID/limits của process thực tế.

## 8. Socket memory và chi phí của mỗi connection

Một connection không chỉ tốn một FD. Kernel cần giữ TCP state, send/receive buffers, timers và các cấu trúc liên quan. Ứng dụng có thể giữ thêm:

- Socket wrapper và connection metadata.
- TLS session state, cipher buffers và certificate context.
- HTTP parser, header và request state.
- Direct ByteBuffer hoặc pooled buffer.
- Authentication/session context.
- Timer, timeout task và tracing context.
- Thread hoặc virtual-thread continuation nếu mô hình xử lý gắn một task với mỗi connection.

Socket buffer có thể được điều chỉnh tự động và mức sử dụng thực tế phụ thuộc traffic. Đặt buffer quá lớn hoặc mở quá nhiều idle connection có thể tăng memory đáng kể.

Đừng ước lượng memory chỉ bằng heap object size. Theo dõi RSS, container memory, socket memory và direct/off-heap allocation khi workload tăng.

## 9. Giới hạn outbound connection và ephemeral port

Client mở outbound TCP connection thường dùng một local ephemeral port. Phạm vi port khả dụng bị giới hạn bởi OS và có thể bị ảnh hưởng bởi số destination, connection reuse, NAT và TIME_WAIT.

Khi mở nhiều kết nối ngắn tới cùng một đích, ứng dụng có thể gặp áp lực ephemeral port dù FD limit chưa cạn. TIME_WAIT là trạng thái TCP sau khi đóng, không đồng nghĩa socket FD của ứng dụng vẫn mở.

Các biện pháp thường dùng:

- Reuse HTTP/database connection qua pool.
- Đặt max pool size và idle timeout phù hợp.
- Tránh tạo client/pool mới cho từng request.
- Đặt connect/read timeout.
- Theo dõi số connection theo trạng thái và destination.
- Kiểm tra ephemeral port range và NAT/conntrack capacity ở môi trường triển khai.

Không nhầm lỗi bind/connect do cạn ephemeral port với EMFILE do process hết FD. Hai loại giới hạn cần chẩn đoán riêng.

## 10. Accept loop và bounded worker executor

Một accept loop nên làm ít việc: nhận socket, kiểm tra admission và chuyển giao cho worker. Không thực hiện database query, xử lý payload nặng hoặc chờ dependency ngay trên accept thread.

Nếu worker queue không giới hạn, server có thể accept hàng trăm nghìn socket rồi giữ chúng trong queue, tiêu thụ FD và memory dù chưa xử lý. Dùng bounded queue và giới hạn tổng số connection đã accept nhưng chưa hoàn tất.

Ví dụ dưới đây dùng semaphore để giới hạn tổng số task connection đang chạy hoặc đang chờ. Worker queue có capacity hữu hạn:

    int workerCount = 64;
    int queueCapacity = 128;
    Semaphore inFlight = new Semaphore(workerCount + queueCapacity);

    ThreadPoolExecutor workers = new ThreadPoolExecutor(
        workerCount,
        workerCount,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy()
    );

    while (!server.isClosed()) {
        Socket accepted = server.accept();

        if (!inFlight.tryAcquire()) {
            closeQuietly(accepted);
            recordConnectionRejected();
            continue;
        }

        ConnectionTask task = new ConnectionTask(accepted, inFlight);
        try {
            workers.execute(task);
        } catch (RejectedExecutionException rejected) {
            task.discardBeforeRun();
            recordExecutorRejected();
        }
    }

ConnectionTask cần sở hữu socket và permit. Một implementation có thể quản lý ownership như sau:

    final class ConnectionTask implements Runnable {
        private final Socket socket;
        private final Semaphore slots;
        private final AtomicBoolean permitReleased = new AtomicBoolean();

        ConnectionTask(Socket socket, Semaphore slots) {
            this.socket = socket;
            this.slots = slots;
        }

        @Override
        public void run() {
            try (Socket connection = socket) {
                handleConnection(connection);
            } catch (IOException failure) {
                recordConnectionFailure(failure);
            } finally {
                releasePermitOnce();
            }
        }

        void discardBeforeRun() {
            closeQuietly(socket);
            releasePermitOnce();
        }

        private void releasePermitOnce() {
            if (permitReleased.compareAndSet(false, true)) {
                slots.release();
            }
        }
    }

run() đóng socket trước khi trả permit. discardBeforeRun() chỉ được gọi cho task chắc chắn chưa bắt đầu, chẳng hạn task bị executor từ chối hoặc task được trả về từ shutdownNow(). AtomicBoolean ngăn cùng một task trả permit hai lần nếu cleanup bị gọi lặp. closeQuietly cần ghi nhận lỗi đóng theo chính sách logging/metrics của service.

Khi shutdownNow() trả các task đang chờ, duyệt danh sách và gọi discardBeforeRun() cho từng ConnectionTask. Task đang chạy không nằm trong danh sách này; chúng phải phản hồi interrupt/cancellation và tự đi qua finally.

Ví dụ này giới hạn task connection đang chạy cộng với task đã được queue. Nếu connection sống lâu, worker thread bị giữ trong toàn bộ session; mô hình này phù hợp với connection handling có thời gian sống được kiểm soát. Với hàng nghìn session lâu dài, cân nhắc NIO/event loop hoặc framework async và đặt max active connections riêng.

### 10.1. Không dùng unbounded executor queue

Executors.newFixedThreadPool() thường dùng hàng đợi không giới hạn. Nếu producer accept nhanh hơn worker xử lý, queue tăng và giữ Runnable, socket, payload cùng object graph.

Dùng ThreadPoolExecutor với ArrayBlockingQueue hoặc một queue có giới hạn. Khi queue đầy, rejection policy phải đóng socket và trả permit; không để socket bị bỏ quên.

### 10.2. CallerRunsPolicy có thể làm nghẽn accept loop

Nếu dùng CallerRunsPolicy, khi worker queue đầy, thread submit có thể chạy task trực tiếp. Nếu thread submit chính là accept loop, nó sẽ xử lý connection nặng thay vì tiếp tục accept, làm backlog tăng và accept queue có thể đầy.

Với server, AbortPolicy hoặc một rejection handler đóng socket và ghi metric thường dễ kiểm soát hơn. Không dùng CallerRunsPolicy nếu việc chạy task trên accept thread có thể chặn nhận connection.

## 11. Virtual threads không loại bỏ connection limit

Virtual threads giảm chi phí thread cho workload blocking I/O, nhưng không tăng capacity của socket, FD, kernel memory, TLS, database hoặc downstream service.

Một virtual thread-per-connection server vẫn có thể tạo quá nhiều socket và giữ quá nhiều session. Cần giới hạn:
- Số accepted sockets.
- Số request đang xử lý.
- Số outbound connections.
- Số operation tới từng dependency.
- Memory cho session và buffer.
- Thời gian idle và tổng lifetime của connection.

Không tạo một virtual thread cho mỗi kết nối rồi giả định JVM sẽ tự bảo vệ tài nguyên. Thread rẻ hơn không làm socket miễn phí.

## 12. Timeout và idle connection

Một client có thể mở TCP connection nhưng không gửi dữ liệu hoặc giữ keep-alive quá lâu. Nếu server không đặt timeout, socket và session state có thể bị giữ vô hạn.

Các timeout cần phân biệt:

- Accept timeout hoặc thời gian chờ connection mới nếu server framework hỗ trợ.
- Read timeout cho socket blocking.
- Request/header timeout để tránh slowloris.
- Idle keep-alive timeout.
- Write timeout hoặc deadline gửi dữ liệu.
- Session lifetime tối đa.
- Graceful shutdown deadline.

Java Socket.setSoTimeout() đặt timeout cho thao tác read blocking trên Socket; nó không phải timeout tổng của request và không tự giới hạn idle connection nếu code không thực hiện read. Với NIO hoặc async server, dùng timer/deadline của framework.

Đặt timeout quá thấp có thể ngắt client hợp lệ; quá cao có thể cho phép slow client giữ connection và buffer lâu. Dựa trên protocol, latency và SLA.

## 13. Xử lý overload và chính sách từ chối

Khi max connection hoặc worker capacity đầy, server cần một hành vi rõ ràng:

| Chính sách | Cách hoạt động | Đánh đổi |
|---|---|---|
| Stop accepting tạm thời | Để kernel backlog hấp thụ burst | Client chờ; queue có thể đầy |
| Accept rồi close | Nhận socket và đóng ngay khi hết slot | Từ chối nhanh, tạo ít công việc ứng dụng |
| Protocol-level reject | Accept, đọc tối thiểu và trả 429/503 hoặc lỗi protocol | Cần đủ capacity để tạo response |
| Bounded application queue | Giữ số task chờ hữu hạn | Tăng latency trong giới hạn |
| Backpressure upstream | Gateway/producer giảm tốc | Cần hỗ trợ từ upstream |

Không giữ socket đã accept trong queue vô hạn. Không retry connection ngay lập tức từ client nếu server đang quá tải; điều đó có thể tạo reconnect storm. Có thể dùng exponential backoff và jitter ở client, hoặc Retry-After ở protocol phù hợp.

Nếu server chỉ accept rồi close, client có thể thấy reset hoặc EOF thay vì HTTP status. Muốn trả HTTP 503, server cần đủ tài nguyên để parse request và gửi response ngắn; ngay cả đường từ chối cũng phải có giới hạn.

## 14. Graceful shutdown và connection drain

Khi deploy hoặc shutdown, server cần ngừng nhận connection mới và xử lý các connection hiện tại theo deadline.

Một trình tự:

1. Đánh dấu instance không nhận traffic mới ở load balancer/readiness.
2. Ngừng accept connection mới và đóng listening socket để đánh thức accept() nếu đang block.
3. Ngừng submit task mới vào executor.
4. Cho request/connection đang hoạt động hoàn tất trong grace period.
5. Đóng connection idle hoặc session vượt deadline.
6. Gọi shutdown() cho executor và chờ termination.
7. Nếu quá deadline, gọi shutdownNow() và cleanup các task đang chờ chưa chạy.
8. Đóng socket, channel, selector và resource còn lại.
9. Ghi nhận connection chưa drain được và shutdown timeout.

Nếu shutdownNow() trả về task chưa chạy, task wrapper cần có API cleanup để đóng socket và trả permit đã reserve. finally bên trong run() không được chạy cho task chưa bắt đầu.

Không đóng shared listener hoặc socket của component khác nếu service không sở hữu chúng. Ownership của listener, accepted socket và worker executor phải rõ.

## 15. Cấu hình backlog và giới hạn trên Linux

Các tham số thường được xem xét:

- net.core.somaxconn: giới hạn trên cho listen backlog được kernel chấp nhận.
- net.ipv4.tcp_max_syn_backlog: giới hạn liên quan tới SYN request chưa hoàn tất.
- RLIMIT_NOFILE: giới hạn FD per-process.
- net.ipv4.ip_local_port_range: phạm vi ephemeral port cho outbound connection.
- Conntrack/NAT capacity: giới hạn theo môi trường network nếu có state tracking.

Kiểm tra một số giá trị:

    sysctl net.core.somaxconn
    sysctl net.ipv4.tcp_max_syn_backlog
    sysctl net.ipv4.ip_local_port_range
    cat /proc/<pid>/limits

Thay đổi sysctl ảnh hưởng host hoặc namespace tùy tham số và runtime. Trong container, không phải mọi sysctl đều được phép đặt từ Pod; một số phải cấu hình ở node hoặc runtime. Thực hiện thay đổi theo chính sách vận hành và đo tác động.

### 15.1. Backlog của framework và kernel phải khớp

Nếu ứng dụng yêu cầu backlog 2.000 nhưng somaxconn là 512, Linux có thể cap xuống 512. Tăng backlog trong code mà không xem kernel limit có thể không tạo khác biệt.

Một số framework có cấu hình riêng cho accept backlog hoặc số worker accept. Đối chiếu cấu hình framework với giá trị thực tế của kernel và quan sát queue khi tải tăng.

### 15.2. Không tăng SYN backlog để chữa accepted connection leak

Nếu process giữ quá nhiều accepted sockets, tăng tcp_max_syn_backlog không giải quyết được. Cần giảm active connection limit, timeout idle, worker backlog hoặc sửa connection leak. Điều chỉnh đúng queue đang bão hòa.

## 16. Quan sát và chẩn đoán kết nối

Các metric hữu ích:

- Số listening sockets và accepted sockets.
- Active connections theo listener, protocol và endpoint.
- Số connection đang chờ xử lý trong application queue.
- Số lần accept, accept error và connection rejection.
- Accept queue occupancy và backlog drops/overflows nếu hệ điều hành cung cấp.
- Số SYN_RECV, ESTABLISHED, CLOSE_WAIT, TIME_WAIT.
- FD utilization và process soft limit.
- Socket memory, send/receive queue.
- Worker active count, queue depth và task rejection.
- Connect latency, handshake latency, request latency và idle duration.
- Connection pool active/idle/pending.
- Shutdown drain duration và số connection chưa đóng.

### 16.1. Lệnh chẩn đoán Linux

Một số lệnh thường dùng:

    ss -lnt
    ss -s
    ss -tan state established
    ss -tan state syn-recv
    ss -tan state time-wait
    ss -tanp
    cat /proc/net/sockstat
    ls -1 /proc/<pid>/fd | wc -l

Với listening socket, ss -lnt có thể hiển thị số connection trong Recv-Q và backlog tối đa trong Send-Q theo định dạng của iproute2. Đọc cùng trạng thái listener và phiên bản công cụ; đừng diễn giải các cột như số active connections của ứng dụng.

ss -tanp giúp xem socket và process sở hữu khi quyền hệ thống cho phép. /proc/net/sockstat cung cấp accounting socket ở cấp network namespace/host tùy môi trường.

### 16.2. Dấu hiệu accept queue đầy

Nếu accept queue thường xuyên gần backlog tối đa và tăng trong lúc traffic burst, accept loop có thể không xử lý kịp. Kiểm tra CPU, GC pause, thread blocking, executor rejection và thời gian từ accept tới dispatch.

Nếu SYN_RECV tăng nhưng accept queue không tăng tương ứng, điều tra handshake, packet loss, firewall, SYN flood và network path.

### 16.3. Dấu hiệu accepted connection quá nhiều

Nếu số ESTABLISHED và FD count tăng nhưng accept queue thấp, ứng dụng có thể đã accept nhiều connection rồi giữ chúng quá lâu. Kiểm tra idle timeout, keep-alive, session lifecycle, close path và connection owner.

CLOSE_WAIT tăng thường gợi ý peer đã đóng nhưng ứng dụng chưa đóng socket local. TIME_WAIT thường là trạng thái TCP sau khi đóng; nó không đồng nghĩa ứng dụng vẫn giữ FD mở.

## 17. Những lỗi thường gặp

1. Coi listen backlog là giới hạn tổng số kết nối đang mở.
2. Nhầm accept queue với SYN backlog.
3. Tăng backlog nhưng không tăng khả năng accept hoặc xử lý.
4. Dùng worker queue không giới hạn và giữ socket trong queue.
5. Không có max accepted connections ở tầng ứng dụng.
6. Dùng request concurrency làm đại diện cho số keep-alive socket.
7. Không tính accepted sockets, outbound sockets và pool vào FD budget.
8. Đặt max connection bằng RLIMIT_NOFILE mà không chừa headroom.
9. Dùng CallerRunsPolicy khiến accept thread xử lý công việc nặng.
10. Dùng virtual threads rồi bỏ qua socket memory và dependency limits.
11. Không đặt read/header/idle timeout.
12. Không cleanup socket khi executor reject hoặc task bị cancel trước khi chạy.
13. Gọi shutdownNow() nhưng bỏ qua các task chưa bắt đầu được trả về.
14. Nhầm TIME_WAIT với FD leak hoặc nhầm CLOSE_WAIT với connection bình thường.
15. Điều chỉnh tcp_max_syn_backlog khi vấn đề thực sự nằm ở accept queue.
16. Đặt sysctl trong container mà không kiểm tra tham số có được phép áp dụng không.

## 18. Quy trình thiết kế và review

Khi thiết kế server hoặc điều tra connection exhaustion, hãy xác nhận:

1. Xác định loại listener và protocol đang sử dụng.
2. Phân biệt SYN backlog, accept queue, accepted connection và application work queue.
3. Đặt backlog theo burst và latency mục tiêu.
4. Kiểm tra giới hạn somaxconn và SYN backlog trên hệ điều hành.
5. Đặt max accepted connections độc lập với backlog.
6. Tính FD budget gồm listener, inbound, outbound, pools, files và headroom.
7. Tính socket memory, TLS/session state và buffer theo số connection.
8. Giới hạn executor queue và định nghĩa rejection policy.
9. Cleanup socket/permit khi accept admission fail, executor reject hoặc task bị hủy trước start.
10. Đặt timeout cho handshake, request, read, keep-alive và idle session.
11. Với virtual threads, vẫn giới hạn socket và dependency concurrency.
12. Tính tổng connection theo số replica tối đa và quota downstream.
13. Thiết kế graceful drain và cleanup pending task khi shutdown.
14. Theo dõi accept queue, connection state, FD, socket memory và worker queue.
15. Kiểm thử burst, slow client, connection leak, overload, reconnect storm và shutdown.
16. Đối chiếu hành vi trên OS/container/network stack triển khai thực tế.

Giới hạn kết nối cần được thiết kế theo nhiều lớp. Listen backlog hấp thụ burst ngắn trước khi ứng dụng accept; admission control giới hạn số socket ứng dụng thực sự giữ; bounded worker queue giới hạn công việc chờ; FD, memory và network budget bảo vệ process cùng host. Khi các giới hạn này được tính đồng bộ và có metric riêng, server có thể từ chối tải vượt capacity một cách có kiểm soát thay vì để connection, FD và memory tăng không giới hạn.

