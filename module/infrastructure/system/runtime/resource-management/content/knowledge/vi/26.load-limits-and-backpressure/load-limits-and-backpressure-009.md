# Tránh blocking trên event loop và thread xử lý tín hiệu

## 1. Vì sao blocking ở hai loại thread này nguy hiểm?

Event loop và thread chuyên nhận tín hiệu đều có vai trò điều phối. Chúng nhận sự kiện, xác định công việc cần làm rồi chuyển quyền xử lý cho thành phần phù hợp. Nếu một trong hai thread bị giữ quá lâu bởi I/O, lock, sleep hoặc phép tính nặng, những sự kiện khác phải chờ dù CPU hoặc các worker khác vẫn còn khả năng làm việc.

Với event loop, một thread có thể phục vụ nhiều socket, channel, timer và callback. Một thao tác blocking kéo dài trên loop có thể làm trễ hàng loạt connection cùng lúc. Với thread nhận tín hiệu, một handler bị block có thể làm chậm shutdown, reload cấu hình hoặc xử lý tín hiệu tiếp theo; trong một số môi trường native, gọi hàm không an toàn từ signal handler còn có thể làm process deadlock hoặc hỏng trạng thái runtime.

Trong module RUNTIME_RESOURCE_MANAGEMENT, các thread điều phối phải được quản lý cùng CPU, heap, off-heap, socket, file descriptor, connection pool và queue. Bài này tập trung vào cách giữ event loop và đường nhận tín hiệu ngắn, chuyển công việc sang executor có giới hạn, xử lý overload và thực hiện graceful shutdown trong deadline.

## 2. Event loop hoạt động như thế nào?

Event loop thường chạy một vòng lặp:
1. Chờ sự kiện I/O hoặc timer.
2. Nhận sự kiện đã sẵn sàng.
3. Gọi callback tương ứng.
4. Thực hiện phần xử lý ngắn, không blocking.
5. Quay lại chờ sự kiện tiếp theo.

Một event loop có thể quản lý nhiều channel. Vì callback thường chạy tuần tự trên cùng loop, callback A bị block 500 ms có thể khiến callback B, C và D không được chạy trong khoảng đó.

Mô hình này xuất hiện trong Java NIO Selector, Netty EventLoop, Vert.x, Reactor Netty, Node.js và nhiều runtime dùng reactor/proactor. Chi tiết API khác nhau nhưng nguyên tắc giống nhau: thread điều phối cần quay lại vòng lặp càng sớm càng tốt.

### 2.1. Event loop không phải worker pool

Event loop quyết định khi nào xử lý sự kiện và điều phối callback. Worker pool thực hiện công việc tốn thời gian hoặc blocking. Không nên dùng event loop như một thread nền tổng quát chỉ vì callback được gọi tại đó.

Một callback ngắn có thể parse header, kiểm tra state, cập nhật state machine và enqueue công việc. Query database, gọi HTTP đồng bộ, đọc file lớn hoặc nén payload nên được thực hiện ở executor phù hợp.

## 3. Event-loop latency và thời gian callback

Hai chỉ số quan trọng:
- Callback execution time: thời gian một callback chạy trên event loop.
- Event-loop lag: độ trễ giữa thời điểm loop dự kiến xử lý timer/event và thời điểm thực tế nó được xử lý.

Một callback chạy 20 ms có thể đã là dài nếu hệ thống cần latency vài mili giây. Không có một ngưỡng chung cho mọi ứng dụng; cần đặt budget theo SLO, throughput và số connection trên mỗi loop.

Ví dụ, nếu event loop xử lý 10.000 connection, một callback blocking 100 ms không chỉ làm chậm một request. Mọi channel được loop đó phục vụ có thể bị trễ.

Theo dõi p50/p95/p99 callback duration và loop lag. Average thấp có thể che một callback hiếm nhưng kéo dài nhiều giây.

## 4. Những thao tác thường vô tình blocking event loop

Các thao tác sau cần được xem xét kỹ nếu được gọi trực tiếp trong callback:

- JDBC hoặc ORM query đồng bộ.
- HTTP client đồng bộ, DNS lookup hoặc TLS handshake có thể blocking.
- File I/O đồng bộ, fsync hoặc đọc file lớn.
- Thread.sleep(), Future.get(), CompletableFuture.join().
- CountDownLatch.await(), Semaphore.acquire() hoặc BlockingQueue.take()/put().
- Lock contention trên synchronized hoặc ReentrantLock.
- Gọi logging appender đồng bộ khi disk/network chậm.
- Serialize, decompress, encrypt, hash hoặc regex trên payload lớn.
- Duyệt collection rất lớn hoặc thuật toán có cost không giới hạn.
- Chờ user input, remote response hoặc callback từ một thread khác.

Không phải mọi method có tên async đều chắc chắn non-blocking. Một API có thể thực hiện DNS, initialization hoặc serialization đồng bộ trước khi trả Future. Kiểm tra contract và profile đường thực thi thực tế.

### 4.1. Lock contention cũng là blocking

Một callback không gọi I/O vẫn có thể block khi chờ lock do thread khác giữ. Nếu lock owner đang gọi database hoặc thực hiện công việc dài, event loop bị kéo theo.

Ưu tiên state confinement: mỗi channel/session state chỉ được sửa trên event loop sở hữu nó. Nếu cần chia sẻ state, dùng message passing, immutable snapshot hoặc atomic operation ngắn thay vì lock lớn.

### 4.2. CPU-intensive cũng làm loop không phản hồi

Một vòng lặp tính toán không gọi API blocking vẫn chiếm CPU và không trả quyền điều khiển cho event loop. Compression, cryptography, image processing, parsing payload rất lớn và sort dữ liệu cần được offload sang CPU executor hoặc chia thành các chunk có giới hạn.

Không coi "không có I/O" là "không blocking".

## 5. Tách blocking I/O và CPU work

Dùng executor riêng theo loại công việc giúp một nhóm task không chiếm hết worker của nhóm khác:

- Event loop: điều phối I/O và callback ngắn.
- Blocking I/O executor: JDBC, filesystem hoặc client API đồng bộ.
- CPU executor: encode/decode, compression, cryptography và phép tính nặng.
- Scheduler: timer và delayed task; callback timer chỉ enqueue công việc.
- Signal/shutdown coordinator: điều phối lifecycle và cleanup.

Không dùng một pool duy nhất cho mọi thứ nếu workload có đặc tính khác nhau. Một loạt request database chờ connection có thể chiếm hết worker và làm chậm cả CPU task hoặc shutdown control.

### 5.1. Ví dụ bounded blocking executor

    ThreadPoolExecutor blockingIoExecutor =
        new ThreadPoolExecutor(
            16,
            16,
            0L,
            TimeUnit.MILLISECONDS,
            new ArrayBlockingQueue<>(256),
            new ThreadPoolExecutor.AbortPolicy()
        );

Pool có 16 worker và queue tối đa 256 task. Khi cả worker lẫn queue đều đầy, submit bị từ chối để ứng dụng có thể áp dụng backpressure.

Các con số chỉ là ví dụ. Chọn worker count theo giới hạn database, file descriptor, remote API, memory mỗi task và concurrency thực tế. Không tăng thread count chỉ vì event loop bị chậm.

### 5.2. CPU executor cần budget riêng

CPU-bound pool thường được giới hạn gần số core mà service được phép dùng, sau khi chừa capacity cho GC, runtime và các tác vụ hệ thống. Tăng worker quá nhiều có thể gây context switching và làm latency xấu hơn.

Container CPU quota quan trọng hơn số core của host. Đo throttling và CPU saturation trong đúng giới hạn container.

## 6. Offload công việc mà không chờ kết quả trên event loop

Mẫu cơ bản:
1. Event loop xác thực nhanh và lấy dữ liệu cần thiết.
2. Submit blocking/CPU work sang executor.
3. Worker thực hiện công việc.
4. Worker gửi kết quả về event loop.
5. Event loop cập nhật state và ghi response qua API non-blocking.

Ví dụ khái niệm:

    void onRequest(Request request) {
        try {
            blockingIoExecutor.execute(() -> {
                try {
                    Result result = repository.load(request.id());
                    eventLoop.execute(() -> sendResponse(result));
                } catch (Exception failure) {
                    eventLoop.execute(() -> sendFailure(failure));
                }
            });
        } catch (RejectedExecutionException rejected) {
            sendOverloadedResponse(); // Phải dùng API ghi non-blocking và outbound buffer có giới hạn.
        }
    }

Callback onRequest không gọi get() hoặc join() để đợi worker. Khi worker hoàn tất, kết quả được đưa về event loop để thao tác với channel đúng thread ownership.

Trong code thực tế, cần xử lý trường hợp event loop đã shutdown trước khi worker gửi kết quả về; khi đó cleanup result/resource thay vì để reference hoặc buffer bị rò rỉ.

### 6.1. Không truyền mutable state tùy tiện

Khi offload, request object có thể chứa ByteBuffer, pooled object, channel state hoặc mutable collection. Phải xác định ownership:
- Copy phần dữ liệu nhỏ cần thiết sang immutable command.
- Hoặc chuyển lease/resource sang worker và chỉ return sau completion.
- Không để event loop và worker cùng sửa một ByteBuffer.
- Không đóng channel/resource từ worker nếu framework yêu cầu thao tác trên event loop.

Chuyển thread cũng là chuyển trách nhiệm quản lý lifecycle nếu resource được chuyển giao.

## 7. Queue và rejection phải có giới hạn

Offload blocking work không giải quyết overload nếu executor có unbounded queue. Queue có thể giữ hàng triệu Runnable, mỗi task giữ request context, payload và object graph, làm heap tăng cho tới khi GC không còn cứu được.

Dùng:
- Bounded queue.
- Maximum worker concurrency.
- Admission control trước submit.
- Queue wait deadline.
- Rejection policy rõ.
- Per-dependency semaphore hoặc bulkhead.
- Giới hạn payload/retained bytes.

Không dùng CallerRunsPolicy cho task được submit từ event loop nếu task có thể blocking. Policy này chạy task ngay trên thread gọi execute(), tức event loop có thể bị kéo vào blocking work đúng lúc executor đã quá tải.

### 7.1. Khi queue đầy

Khi executor từ chối:
- Trả 429/503 hoặc lỗi overload theo API contract.
- Tạm dừng đọc thêm nếu protocol/framework hỗ trợ pause/resume.
- Giảm producer rate hoặc giới hạn số request đang outstanding.
- Drop task best-effort nếu nghiệp vụ cho phép.
- Persist công việc durable nếu cần bảo đảm không mất.

Không block event loop bằng cách chờ queue có chỗ. Rejection phải được xử lý nhanh.

### 7.2. Queue capacity là memory budget

Ước lượng:

    retained queue memory ≈ queued task count × average retained bytes per task

Một task có thể giữ request body, trace context, buffer và reference tới session. Queue 10.000 task không nhất thiết nhỏ nếu mỗi task giữ 100 KiB.

Đo heap histogram/retained size, đặt byte budget nếu task size biến động và tránh capture toàn bộ request object trong lambda.

## 8. Backpressure ở event loop

Backpressure giúp producer giảm tốc khi downstream không còn capacity. Các cách thường dùng:
- Pause socket reads hoặc tắt autoRead trong framework.
- Chỉ request thêm item từ upstream khi consumer sẵn sàng.
- Dùng bounded queue và reject nhanh.
- Giới hạn outstanding request theo connection.
- Dùng high/low water mark cho outbound buffer.
- Trả Retry-After hoặc overload response.
- Dùng token bucket hoặc rate limit theo tenant.

Không chờ semaphore bằng acquire() trên event loop. Có thể kiểm tra permit không blocking bằng tryAcquire(); nếu không có permit thì từ chối, pause hoặc schedule lại theo policy.

### 8.1. High/low water mark

Khi outbound buffer vượt high water mark, ngừng nhận thêm dữ liệu hoặc giảm tốc producer. Khi buffer giảm dưới low water mark, tiếp tục đọc. Khoảng hysteresis tránh bật/tắt liên tục quanh một ngưỡng.

Water mark cần phù hợp với memory budget, số connection và kích thước message. Một outbound queue không giới hạn có thể gây heap/off-heap exhaustion dù event loop không hề block.

### 8.2. Không đẩy backpressure sang thread quan trọng

Nếu event loop bị queue đầy, không chuyển vấn đề sang signal thread hoặc shutdown thread bằng cách bắt chúng chờ. Control path cần capacity riêng để có thể pause, cancel hoặc shutdown khi data path quá tải.

## 9. Timer callback cũng phải ngắn

Timer thường được thực thi bởi scheduler thread hoặc event loop. Nếu callback timer gọi HTTP đồng bộ, quét database hoặc xử lý CPU nặng, các timer khác có thể chạy muộn.

Timer callback nên:
- Kiểm tra deadline/state nhanh.
- Enqueue work vào executor bounded.
- Cập nhật next due time.
- Return ngay.

Không schedule vô hạn một timer mới cho mỗi tick khi tick trước chưa kết thúc. Dùng periodic scheduling có semantics rõ hoặc coalesce tick bị lỡ.

## 10. Thread nhận tín hiệu là gì?

Thread xử lý tín hiệu có thể chỉ một trong các mô hình sau:

1. **Asynchronous OS signal handler:** hàm được hệ điều hành gọi khi signal đến, có thể ngắt thread đang chạy.
2. **Dedicated signal-wait thread:** thread chờ signal đồng bộ, ví dụ dùng sigwait hoặc signalfd, rồi chuyển yêu cầu tới application.
3. **Framework lifecycle callback:** JVM hoặc framework nhận tín hiệu shutdown rồi gọi shutdown hook/listener.
4. **Application control thread:** thread nhận lệnh pause, reload, drain hoặc terminate từ control plane.

Các mô hình này có giới hạn khác nhau. Đặc biệt, native asynchronous signal handler có quy tắc async-signal-safe rất nghiêm ngặt; không thể coi nó như một callback Java thông thường.

## 11. Async signal handler phải làm tối thiểu

Trong POSIX, signal handler có thể chạy bất đồng bộ tại thời điểm process đang ở giữa một thao tác khác. Nhiều hàm thư viện không async-signal-safe vì có thể dùng lock hoặc state nội bộ. Gọi chúng trong handler có thể deadlock hoặc làm hỏng dữ liệu.

Không thực hiện trong native signal handler:
- printf/fprintf hoặc logging framework.
- malloc/free hoặc cấp phát object.
- Mutex lock/unlock, condition wait.
- JDBC, HTTP, file operation phức tạp.
- Java API, callback framework hoặc Future.
- Chờ thread khác, join hoặc sleep.
- Cleanup nhiều resource hoặc gọi destructor phức tạp.

Handler chỉ nên ghi nhận tín hiệu bằng thao tác tối thiểu được nền tảng bảo đảm an toàn, ví dụ đặt cờ volatile sig_atomic_t hoặc ghi một byte vào self-pipe/eventfd bằng async-signal-safe write. Sau đó trả về để thread bình thường thực hiện phần việc còn lại.

Ví dụ C minh họa:

    static volatile sig_atomic_t stop_requested = 0;
    static int wakeup_fd;

    void on_sigterm(int signo) {
        int saved_errno = errno;
        stop_requested = 1;
        (void) write(wakeup_fd, "S", 1);
        errno = saved_errno;
    }

Đây là minh họa POSIX, không phải mã Java. File descriptor cần được thiết lập trước; đầu ghi của self-pipe nên được cấu hình non-blocking. Nếu pipe đầy, write có thể trả EAGAIN; handler có thể bỏ byte wakeup vì cờ stop_requested vẫn giữ yêu cầu shutdown để control loop quan sát. Không dùng pipe blocking trong handler vì chính thao tác thông báo có thể làm handler bị treo.

### 11.1. Vì sao không gọi logging trong handler?

Logging có thể lấy mutex, cấp phát buffer, format chuỗi hoặc ghi file/network. Nếu signal ngắt đúng lúc thread khác đang giữ lock logging, handler gọi lại logging có thể chờ chính lock đó và deadlock.

Ghi nhận cờ hoặc byte wakeup; thread bình thường mới log chi tiết.

## 12. Dedicated signal-wait thread

Một cách phổ biến trong chương trình native là block các signal cần nhận ở các thread thông thường rồi dùng một thread riêng gọi sigwait. Signal được nhận trong context đồng bộ của thread đó, không ngắt ngẫu nhiên giữa một đoạn critical section.

Mô hình:

    main thread:
        block SIGTERM and SIGINT
        create workers and signal thread

    signal thread:
        wait for signal with sigwait
        publish shutdown command
        return to wait or exit

Các signal cần được block trong thread tạo trước khi tạo worker để mask được kế thừa đúng. Chi tiết phụ thuộc POSIX platform và runtime.

Dedicated signal thread có thể chờ signal khi idle; đó là mục đích của nó. Sau khi nhận signal, thread không nên tự chạy cleanup dài, gọi remote API hoặc chờ toàn bộ worker. Nó nên chuyển yêu cầu cho shutdown coordinator rồi quay về trạng thái kết thúc/đợi theo lifecycle.

### 12.1. Không dùng signal thread làm worker tổng quát

Nếu signal thread vừa nhận signal vừa xử lý database, gửi email, drain queue hoặc đóng hàng trăm socket tuần tự, tín hiệu tiếp theo và điều khiển shutdown có thể bị trì hoãn.

Giữ thread này chỉ làm control handoff. Cleanup được thực hiện ở coordinator/worker chuyên trách với deadline và giới hạn concurrency.

## 13. Java và tín hiệu shutdown của JVM

Trong ứng dụng Java, JVM tự quản lý một số OS signal. SIGTERM thường khởi động quá trình shutdown của JVM và chạy các shutdown hook đã đăng ký. Shutdown hook là thread Java chạy trong giai đoạn shutdown; nó không giống native asynchronous signal handler.

Có thể đăng ký hook:

    Runtime.getRuntime().addShutdownHook(
        new Thread(() -> {
            shutdownCoordinator.requestStop();
            shutdownCoordinator.awaitTermination(shutdownDeadline);
        })
    );

Trong ứng dụng thực tế, ưu tiên lifecycle API của framework đang dùng để phối hợp server, executor, scheduler và resource pool. Tránh dựa vào internal API không được hỗ trợ như cơ chế signal riêng của JVM. awaitTermination trong ví dụ là thao tác chờ có deadline trên shutdown hook thread, không phải trên event loop hay native signal handler; nó phải kết thúc trước termination grace period và có fallback khi cleanup không hoàn tất.

SIGKILL không thể bị bắt hoặc xử lý bằng shutdown hook. Container orchestrator thường gửi SIGTERM trước rồi sau một termination grace period có thể buộc dừng process; ứng dụng phải hoàn tất cleanup trong thời gian được cấp.

### 13.1. Shutdown hook không nên deadlock

Các shutdown hook có thể chạy đồng thời và không có thứ tự thực thi được bảo đảm giữa các hook. Nếu hook A giữ lock rồi chờ hook B, trong khi hook B cần lock của A, shutdown có thể treo.

Dùng một coordinator idempotent để điều phối thứ tự lifecycle. Tránh nhiều hook độc lập cùng đóng một resource hoặc cùng chờ một executor theo cách không rõ ownership.

### 13.2. Hook cần có deadline

JVM có thể chờ hook hoàn tất trong quá trình shutdown. Hook chờ vô hạn vào database, HTTP hoặc thread đang deadlock có thể khiến process không kết thúc đúng grace period.

Dùng deadline tổng, timeout cho từng bước và fallback khi dependency không phản hồi. Không giả định shutdown hook có thể cứu process khỏi SIGKILL hoặc host crash.

## 14. Handoff tín hiệu mà không mất control command

Control signal như shutdown, pause hoặc reload có thể đến lúc data queue đã đầy. Nếu chỉ enqueue vào cùng bounded queue với hàng triệu request, command quan trọng có thể bị reject hoặc chờ rất lâu.

Dùng control path riêng:
- Atomic state/flag cho shutdown request.
- Dedicated control queue có capacity dự trữ.
- Eventfd/self-pipe cho native loop.
- Framework lifecycle dispatcher.
- Coalesce nhiều tín hiệu tương đương thành một state transition.

Shutdown là trạng thái, không nhất thiết là một item cần giữ cho mỗi lần SIGTERM. Nhiều SIGTERM có thể được gộp thành một yêu cầu stop; signal thứ hai có thể kích hoạt policy tăng mức độ khẩn cấp nếu ứng dụng định nghĩa rõ.

Không để signal thread block vô hạn khi publish control event. Nếu queue đầy, atomic shutdown flag vẫn phải được quan sát bởi coordinator.

## 15. Graceful shutdown theo state machine

Một lifecycle có thể gồm:

    RUNNING
       |
       | shutdown requested
       v
    QUIESCING
       |
       | stop new admission
       v
    DRAINING
       |
       | deadline reached or work complete
       v
    CLOSING_RESOURCES
       |
       v
    TERMINATED

Ý nghĩa:
- RUNNING: nhận request và schedule task.
- QUIESCING: đánh dấu instance không nhận traffic mới, dừng producer/scheduler.
- DRAINING: chờ task đang chạy hoàn tất trong giới hạn.
- CLOSING_RESOURCES: đóng pool, socket, file và executor theo ownership.
- TERMINATED: kết thúc process.

Mọi transition nên idempotent. Nếu hai nguồn cùng yêu cầu shutdown, chỉ một coordinator sở hữu tiến trình cleanup; caller khác chỉ quan sát trạng thái hiện tại.

## 16. Trình tự graceful shutdown

Một trình tự tham khảo:

1. Nhận shutdown signal và đặt state STOPPING bằng atomic transition.
2. Đánh dấu readiness false để load balancer ngừng gửi request mới.
3. Ngừng nhận connection/request mới hoặc pause listener.
4. Dừng scheduler tạo task mới và hủy delayed task không cần chạy.
5. Dừng producer/consumer theo policy; không ack công việc chưa hoàn tất.
6. Drain in-flight request/task trong deadline.
7. Gửi cancellation cho operation còn lại khi deadline gần hết.
8. Đợi operation thực sự dừng trước khi return buffer/socket/lease.
9. Đóng HTTP/JDBC pool, file/channel và executor theo thứ tự dependency.
10. Flush telemetry/log có giới hạn rồi kết thúc.

Thứ tự cụ thể phụ thuộc framework. Ví dụ, có thể cần giữ database pool mở trong lúc drain request đang chạy; đóng pool quá sớm sẽ làm các request đó thất bại. Lập dependency graph để đóng resource sau khi consumer của nó đã dừng.

### 16.1. Phân bổ shutdown deadline

Nếu orchestrator cho 30 giây, không cấp 30 giây cho từng bước nối tiếp. Dùng một deadline tổng, ví dụ:
- 3 giây để ngừng admission và cập nhật readiness.
- 20 giây để drain.
- 5 giây để đóng resource và flush telemetry.
- 2 giây dự phòng.

Các con số chỉ minh họa. Mỗi bước dùng thời gian còn lại của deadline tổng; không bắt đầu bước cleanup mới nếu đã hết budget.

## 17. Cancellation và resource cleanup

Khi task bị cancel:
- Dừng tạo thêm child task/attempt.
- Gửi cancellation token hoặc interrupt nếu API hỗ trợ.
- Không giả định Future.cancel(true) làm I/O dừng ngay.
- Chờ completion/termination acknowledgement trong deadline.
- Return connection, buffer lease, file descriptor và semaphore permit sau khi operation ngừng dùng chúng.
- Đóng hoặc invalidate resource nếu trạng thái không còn an toàn.

Một event loop không nên chờ cancellation hoàn tất bằng join/get. Coordinator có thể theo dõi completion bất đồng bộ và tiếp tục khi các worker báo đã dừng.

### 17.1. Không cleanup resource từ signal handler

Signal handler không biết resource nào đang được thread khác sử dụng và không có đủ context để đóng an toàn. Hãy chuyển yêu cầu shutdown cho owner của resource hoặc lifecycle coordinator. Ownership vẫn phải được tôn trọng trong quá trình cleanup.

## 18. Tránh blocking trên thread xử lý tín hiệu và control plane

Thread nhận tín hiệu không nên:
- Chờ database hoặc HTTP response.
- Gọi DNS hoặc TLS handshake.
- Chạy migration hoặc flush hàng triệu record.
- Đợi một executor có thể đang phụ thuộc vào chính signal thread.
- Chờ lock do worker đang dừng giữ.
- Gọi System.exit lồng trong shutdown hook.
- Chờ vô hạn để queue có chỗ chứa control command.

Nó nên ghi nhận signal, phát control event và để coordinator thực hiện lifecycle. Nếu dùng sigwait thread, chờ signal khi idle là bình thường; điều cần tránh là biến đoạn xử lý sau khi nhận signal thành một công việc blocking dài.

## 19. Quan sát event loop và signal path

Metric nên có:
- Event-loop lag p50/p95/p99.
- Callback execution duration và callback vượt budget.
- Số callback đang pending.
- Blocking detector/warning count nếu framework hỗ trợ.
- Worker executor active, queue depth và rejection.
- Offload task wait time và processing time.
- Số event loop bị CPU saturation.
- Số control/signal event nhận được và handoff latency.
- Thời gian từng giai đoạn shutdown.
- In-flight task còn lại khi shutdown deadline gần hết.
- Resource close timeout và cleanup failure.
- Thread count, CPU throttling, heap/RSS và direct memory.

Không log mọi callback hoặc signal ở mức INFO trong tải cao; logging đồng bộ có thể tự trở thành nguồn blocking. Dùng histogram/counter và sampled trace.

### 19.1. Thread dump và profiling

Khi event loop lag tăng:
- Lấy thread dump để tìm loop thread đang ở method nào.
- Xem thread có BLOCKED, WAITING hoặc RUNNABLE kéo dài không.
- Profile CPU để tìm callback compute-heavy.
- Xem lock owner và dependency wait.
- Đối chiếu executor queue, DB pool pending và outbound buffer.

Khi shutdown treo, ghi nhận coordinator đang ở state nào, hook/thread nào chưa kết thúc và resource nào chưa close. Không chỉ tăng termination grace period mà không tìm nguyên nhân.

## 20. Kiểm thử không blocking và shutdown

Các test nên bao gồm:
- Gọi callback với fake blocking repository và xác nhận event loop vẫn xử lý event khác.
- Làm CPU task kéo dài và xác nhận nó chạy trên CPU executor.
- Làm executor queue đầy và xác nhận event loop reject/pause nhanh, không CallerRuns.
- Giữ lock ở worker rồi xác nhận callback không chờ lock đó.
- Tạo outbound buffer vượt high water mark và kiểm tra pause/resume.
- Gửi nhiều shutdown signal và xác nhận coordinator chỉ chạy một lifecycle.
- Gửi signal khi control/data queue đầy; shutdown vẫn được ghi nhận.
- Cancel trước start và trong lúc chạy; resource chỉ cleanup sau khi worker dừng.
- Shutdown khi DB/HTTP dependency chậm; mỗi bước tôn trọng deadline.
- Kiểm tra task đang chạy được drain, task tương lai bị cancel theo policy.
- Process restart/SIGTERM trong container và đo thời gian tới TERMINATED.
- Dùng stress test để kiểm tra event-loop lag, memory và rejection dưới overload.

Dùng latch, fake clock và controllable executor để tạo race có thể lặp lại. Không dùng sleep dài để đoán thứ tự thread.

## 21. Những lỗi thường gặp

1. Gọi JDBC/HTTP/file I/O đồng bộ trên event loop.
2. Dùng Future.get(), join(), sleep hoặc blocking queue trong callback.
3. Chạy compression/crypto/parse payload lớn trên loop.
4. Chờ lock do worker giữ trong lúc gọi dependency.
5. Offload sang unbounded executor queue.
6. Dùng CallerRunsPolicy từ event loop.
7. Truyền pooled buffer qua thread mà không chuyển ownership.
8. Cho worker sửa channel state không đúng event loop owner.
9. Chạy blocking work trong timer callback.
10. Gọi logging, allocation hoặc mutex trong native async signal handler.
11. Dùng signal thread làm worker cleanup tổng quát.
12. Chờ signal thread join chính nó hoặc chờ executor phụ thuộc vào nó.
13. Cho shutdown control event dùng chung queue data đã đầy.
14. Nghĩ SIGTERM và SIGKILL có cùng khả năng xử lý.
15. Đóng connection pool trước khi drain request đang dùng nó.
16. Chờ shutdown hook vô hạn vào dependency.
17. Gọi nhiều cleanup song song mà không có owner/state machine.
18. Return buffer/socket trước khi operation thực sự dừng.

## 22. Checklist thiết kế và vận hành

Trước khi đưa event loop và signal path vào production, hãy xác nhận:

- Callback event loop chỉ làm việc ngắn và có execution budget.
- Blocking I/O được chuyển sang executor phù hợp.
- CPU-intensive work có pool và concurrency budget riêng.
- Executor queue bounded, có rejection policy không chạy blocking work trên event loop.
- Backpressure có pause/resume, admission limit hoặc overload response.
- Không chờ lock, Future, semaphore hoặc queue blocking trên event loop.
- Timer callback chỉ điều phối, không chạy công việc dài.
- Mutable buffer/resource có ownership rõ khi chuyển thread.
- Native async signal handler chỉ dùng thao tác async-signal-safe tối thiểu.
- Dedicated signal-wait thread chỉ handoff control command.
- JVM shutdown dùng lifecycle API/hook được hỗ trợ.
- Shutdown control path vẫn hoạt động khi data queue đầy.
- Graceful shutdown có state machine và deadline tổng.
- Cancellation chỉ cleanup sau khi operation thực sự dừng.
- Resource đóng theo dependency order và đúng owner.
- Có metric event-loop lag, callback duration, executor queue/rejection và shutdown stage.
- Có test blocking injection, queue saturation, signal storm, cancellation race và shutdown deadline.

Event loop và thread nhận tín hiệu là control path có ít capacity nhưng ảnh hưởng tới toàn hệ thống. Giữ callback ngắn, chuyển I/O và CPU work sang executor bounded, xử lý overload bằng backpressure/rejection và không để signal handler thực hiện cleanup phức tạp. Khi có shutdown, ghi nhận yêu cầu nhanh rồi để coordinator dừng admission, drain task và đóng resource trong một deadline tổng. Cách này bảo vệ latency, thread, heap, socket, connection pool và khả năng kết thúc process có trật tự.

