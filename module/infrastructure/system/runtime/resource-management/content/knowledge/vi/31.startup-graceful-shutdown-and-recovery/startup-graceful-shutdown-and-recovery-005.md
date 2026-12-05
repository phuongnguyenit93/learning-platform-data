# Drain request và hàng đợi trong ngân sách shutdown

Graceful shutdown chỉ an toàn khi ứng dụng ngừng nhận công việc mới, cho công việc đã nhận cơ hội hoàn tất trong thời gian hữu hạn, xử lý phần còn lại theo chính sách rõ ràng và chỉ đóng resource sau khi không còn worker sử dụng chúng. Trong container, thời gian này bị giới hạn bởi termination grace period; nếu ứng dụng còn request hoặc task chạy khi hết hạn, orchestrator có thể gửi SIGKILL và process không còn cơ hội cleanup.

Drain request và drain queue là hai phần khác nhau. Request drain chờ các request đang xử lý kết thúc và ngăn request mới đi vào. Queue drain quyết định task/message đang chờ sẽ được chạy, persist, requeue, expire hay bỏ có kiểm soát. Không phải queue nào cũng cần về 0 trước khi process dừng: queue bền vững có thể chuyển phần chưa xử lý cho consumer khác; queue in-memory phải hoàn tất hoặc giải phóng ownership trước khi process thoát.

## 1. Ngân sách shutdown là deadline tổng

Khi nhận tín hiệu dừng, ứng dụng có một khoảng thời gian hữu hạn để hoàn tất công việc. Gọi thời hạn cuối là shutdown deadline. Mọi phase phải dùng chung deadline này, không được tự cấp lại timeout đầy đủ cho từng phase.

Một mô hình ngân sách:

~~~text
shutdown grace period
    = stop admission
    + endpoint/load-balancer propagation allowance
    + in-flight request drain
    + queue/task policy
    + resource cleanup
    + safety margin
~~~

Đây là cách chia ngân sách bảo thủ nếu các phase chạy tuần tự. Trong thực tế một số việc diễn ra song song, ví dụ EndpointSlice/LB cập nhật trong khi preStop hook đang chạy. Khi lập ngân sách, chỉ cộng các khoảng tuần tự; với khoảng chạy song song, dùng thời điểm kết thúc muộn nhất của chúng thay vì cộng trùng.

### 1.1. Ví dụ grace period 45 giây

Giả sử Kubernetes cấp 45 giây:

| Phase | Ngân sách minh họa |
| --- | ---: |
| Bắt đầu drain và ngừng admission | 1 giây |
| Propagation allowance cho endpoint/LB | 5 giây |
| Request đang chạy hoàn tất | 18 giây |
| Queue/task policy | 10 giây |
| Đóng client, pool và exporter | 5 giây |
| Safety margin | 6 giây |
| **Tổng** | **45 giây** |

Các số chỉ là ví dụ. Dùng latency p99/p99.9, thời gian xử lý task dài, broker semantics và thời gian cleanup đo được để chọn ngân sách thực tế.

### 1.2. Một deadline monotonic cho toàn bộ shutdown

Dùng System.nanoTime() để đo thời gian còn lại trong cùng process. Wall clock có thể bị điều chỉnh bởi NTP hoặc clock sync, trong khi deadline duration cần monotonic. Deadline phải được tạo tại thời điểm drain thực sự bắt đầu và giữ nguyên qua các callback shutdown tiếp theo; không reset deadline khi JVM nhận SIGTERM nếu preStop đã khởi động drain trước đó.

~~~java
// Ví dụ này giả định drain bắt đầu ngay khi grace period bắt đầu.
long shutdownDeadlineNanos =
        System.nanoTime() + TimeUnit.SECONDS.toNanos(45);

long remainingNanos() {
    return shutdownDeadlineNanos - System.nanoTime();
}
~~~

Trước mỗi phase, kiểm tra remaining time. Không gọi awaitTermination(30 seconds) sau khi đã tiêu 25 giây ở request drain nếu tổng grace period chỉ còn 20 giây.

### 1.3. Chừa safety margin

Không dùng hết grace period cho xử lý nghiệp vụ. Cần margin cho:
- Scheduling delay và GC pause.
- Container runtime/orchestrator overhead.
- Hook/handler latency.
- Close network/client resources.
- Log/metrics flush có giới hạn.
- Sai số giữa thời điểm signal đến và thời điểm ứng dụng bắt đầu xử lý.

Nếu deadline hết, process có thể bị kill ngay sau đó. Không lên kế hoạch cleanup ở đúng millisecond cuối.

## 2. Vòng đời termination trong Kubernetes

Khi Pod bị xóa hoặc rollout, Kubernetes bắt đầu termination flow:
1. Pod chuyển sang trạng thái terminating và endpoint được cập nhật để ngừng nhận traffic mới theo cơ chế service/endpoints.
2. Grace period bắt đầu đếm.
3. preStop hook chạy nếu được cấu hình.
4. Sau khi preStop hoàn tất, container runtime gửi SIGTERM tới process chính.
5. Ứng dụng thực hiện graceful shutdown trong phần thời gian còn lại.
6. Khi grace period hết, process còn chạy có thể bị SIGKILL.

### 2.1. preStop tiêu thụ cùng grace period

terminationGracePeriodSeconds không phải thời gian chờ sau preStop. Đồng hồ grace period bắt đầu trước khi preStop hook chạy. Vì vậy, một preStop hook ngủ 20 giây trong grace period 30 giây chỉ còn khoảng 10 giây cho phần shutdown sau SIGTERM.

Không cấu hình preStop delay dài mà không tính vào ngân sách. Nếu dùng hook để gọi endpoint drain nội bộ, endpoint đó nên bắt đầu drain nhanh và hook chỉ chờ khoảng propagation cần thiết đã được đo.

Nếu preStop chỉ chờ rồi mới để JVM nhận SIGTERM, application shutdown handler phải dùng phần grace period còn lại, không được cấp lại toàn bộ terminationGracePeriodSeconds. Một cách triển khai là để preStop gọi endpoint nội bộ bắt đầu drain và ghi lại monotonic deadline ngay từ đầu; khi SIGTERM đến, handler tiếp tục cùng deadline đó. Nếu không có endpoint khởi động sớm, cấu hình budget tại SIGTERM phải trừ đi allowance tối đa đã dành cho preStop.

### 2.2. Endpoint removal có độ trễ

Readiness false và EndpointSlice update giúp ngừng đưa request mới tới Pod, nhưng propagation qua kube-proxy, ingress, service mesh, external load balancer hoặc client-side discovery có thể không tức thời.

Một số request có thể đến trong lúc route cache chưa cập nhật. Vì vậy:
- Readiness false là tín hiệu discovery.
- Admission gate trong application là hàng rào cuối cùng.
- Server connector có thể cần ngừng accept connection mới.
- Existing keep-alive/HTTP2 connection vẫn có thể gửi request hoặc stream mới nếu server không xử lý drain.

Không dựa duy nhất vào readiness probe để bảo đảm không có request mới.

### 2.3. Readiness và liveness có vai trò khác nhau

Khi bắt đầu drain:
- Đặt readiness false để Pod không còn được chọn cho traffic mới.
- Giữ liveness hoạt động bình thường trong thời gian drain.
- Không làm liveness fail chỉ vì ứng dụng đang shutdown, nếu điều đó khiến kubelet restart process ngoài kế hoạch.
- Health endpoint phục vụ readiness/liveness phải tiếp tục phản hồi đủ nhanh trong giai đoạn cần thiết.

Readiness false không có nghĩa process đã ngừng chạy. Ứng dụng vẫn cần hoàn tất request và queue theo policy.

### 2.4. PID 1 phải chuyển tiếp signal

Trong container, process chính thường nhận SIGTERM. Nếu entrypoint là shell wrapper không dùng exec hoặc không có init phù hợp, signal có thể không được chuyển tiếp đúng tới JVM.

Dùng exec-form entrypoint hoặc init process như tini khi cần. Kiểm tra thực tế rằng SIGTERM đến JVM/application shutdown coordinator; đừng chỉ dựa trên việc Pod bắt đầu terminating.

## 3. Bắt đầu drain ở application

Ứng dụng cần một trạng thái admission rõ ràng, ví dụ ACCEPTING và DRAINING.

Khi chuyển sang DRAINING:
- Từ chối công việc mới.
- Không nhận thêm task vào executor hoặc queue in-memory.
- Dừng producer/scheduler tạo task nền.
- Đánh dấu readiness false.
- Cho phép request/task đã được chấp nhận tiếp tục trong budget.
- Ghi nhận shutdown deadline và nguyên nhân dừng.

### 3.1. Admission gate phải nguyên tử

Có race nếu một thread kiểm tra accepting=true, trong khi thread shutdown chuyển sang false, rồi request vẫn tăng in-flight count sau khi drain đã bắt đầu.

Kiểm tra trạng thái và đăng ký request đang chạy phải là một thao tác đồng bộ/atomic. Ví dụ dùng lock chung cho cả hai bước:

~~~java
final class RequestAdmission {
    private final Object lock = new Object();
    private boolean accepting = true;
    private int inFlight = 0;

    boolean tryEnter() {
        synchronized (lock) {
            if (!accepting) {
                return false;
            }
            inFlight++;
            return true;
        }
    }

    void leave() {
        synchronized (lock) {
            inFlight--;
            if (inFlight == 0) {
                lock.notifyAll();
            }
        }
    }

    void beginDrain() {
        synchronized (lock) {
            accepting = false;
            lock.notifyAll();
        }
    }
}
~~~

Đây là phần lõi minh họa. Code production cần bảo đảm leave chỉ được gọi đúng một lần cho mỗi lần tryEnter thành công, kể cả exception, async completion và cancellation.

### 3.2. Gắn ownership với request lifecycle

Sau khi admission gate chấp nhận request, request được tính là in-flight cho đến khi:
- Response hoàn tất và server đã kết thúc xử lý.
- Async callback hoàn tất.
- Stream được đóng/cancel.
- Request bị hủy và underlying operation đã dừng sử dụng resource.

Không giảm in-flight chỉ vì controller method đã trả về nếu servlet async, reactive publisher hoặc background continuation vẫn đang chạy.

Dùng wrapper/lease có idempotent completion để tránh decrement hai lần khi callback success và cancellation race nhau.

### 3.3. Từ chối request mới có chủ đích

Khi DRAINING:
- Trả 503 Service Unavailable hoặc status phù hợp với contract.
- Có thể gửi Retry-After nếu caller có thể retry an toàn.
- Không nhận request body lớn rồi mới reject nếu server/protocol cho phép từ chối sớm.
- Không retry vô hạn từ client.
- Không đưa request mới vào queue chỉ để chờ shutdown kết thúc.

Nếu request đã bắt đầu trên connection keep-alive hoặc HTTP/2, server cần áp dụng semantics phù hợp để từ chối stream mới nhưng cho stream hiện tại hoàn tất.

## 4. Drain request đang chạy

Request drain là chờ số in-flight giảm về 0 hoặc đến một deadline nhỏ hơn shutdown deadline.

### 4.1. Chờ trong một phần ngân sách

Không chờ request vô hạn. Dùng request drain deadline:

~~~text
requestDrainDeadline
    = min(shutdownDeadline, now + requestDrainBudget)
~~~

Request có deadline nghiệp vụ riêng thì deadline hiệu lực là giá trị nhỏ nhất giữa:
- Request deadline.
- Shutdown deadline.
- Timeout phase/dependency còn lại.

Một request không được phép kéo dài quá shutdown deadline chỉ vì lúc đầu nó được chấp nhận.

### 4.2. Request dài và streaming

Các loại request cần policy riêng:
- Upload/download lớn.
- Server-Sent Events.
- WebSocket.
- Long polling.
- HTTP/2 streaming.
- Streaming database cursor.
- Response body được gửi từng chunk.

Có thể cho stream hoàn tất nếu còn đủ budget; nếu không, gửi terminal signal/close theo protocol và giải phóng resource. Không giữ kết nối mãi chỉ vì request được mở trước lúc drain.

### 4.3. Async và reactive request

Theo dõi lifecycle đến terminal signal:
- Servlet AsyncListener onComplete/onError/onTimeout.
- Reactive Publisher complete/error/cancel.
- CompletableFuture completion/cancellation.
- WebSocket close handshake.
- Callback từ HTTP client hoặc database driver.

Cancellation của Future hoặc Publisher không nhất thiết dừng operation nền ngay lập tức. Chỉ release connection, buffer hoặc semaphore permit sau khi operation thật sự ngừng dùng chúng.

### 4.4. Request không thể hoàn tất trước deadline

Khi request drain budget hết:
1. Ngừng chờ request mới.
2. Gửi cancellation/interruption theo API.
3. Đóng/cancel stream nếu contract cho phép.
4. Chờ worker dừng trong phần cleanup budget.
5. Ghi nhận request bị force-cancel và resource còn pending.
6. Không giả vờ request đã hoàn tất nếu underlying work vẫn chạy.

Nếu một operation không hỗ trợ cancellation, cần giới hạn timeout từ trước và thiết kế dependency call để nó không thể giữ process vô hạn.

## 5. Drain hàng đợi in-memory

Queue in-memory không tồn tại sau khi process bị kill. Mọi task chưa chạy phải được xử lý bằng một trong các chính sách:
- Chạy xong trước deadline.
- Persist sang durable store/queue.
- Requeue về broker/owner.
- Cancel và cleanup nếu task không còn giá trị.
- Drop có kiểm soát nếu semantics cho phép mất.

Không mặc định rằng shutdown tốt nghĩa là queue phải về 0. Với batch backlog lớn, cố chạy hết có thể vượt grace period và làm process bị SIGKILL trước khi cleanup.

### 5.1. Dừng producer trước khi drain consumer

Nếu producer vẫn submit task trong khi queue đang drain, queue có thể không bao giờ về 0.

Trình tự:
1. Đóng admission cho task mới.
2. Dừng scheduler/periodic producer.
3. Dừng message poller hoặc listener nhận thêm message.
4. Chờ producer đang chạy hoàn tất thao tác submit hiện tại.
5. Drain task đã được chấp nhận.
6. Xử lý task còn lại khi hết budget.

Đảm bảo các callback không tiếp tục tạo task mới trong lúc shutdown.

### 5.2. Phân loại task trong queue

| Loại task | Policy shutdown phù hợp |
| --- | --- |
| Request đã nhận, deadline ngắn | Hoàn tất trong request drain budget hoặc cancel |
| Task nghiệp vụ durable | Persist/requeue để instance khác xử lý |
| Task batch có checkpoint | Lưu checkpoint rồi tiếp tục ở lần chạy sau |
| Cache refresh/recompute | Có thể bỏ nếu có thể tái tạo |
| Metrics/debug task | Có thể drop theo policy |
| Scheduled periodic task | Ngừng schedule lần tiếp theo |
| Cleanup task bắt buộc | Ưu tiên chạy trong cleanup budget |
| Retry delayed task | Giữ trong durable retry queue hoặc cancel theo deadline |

Mỗi task cần có owner, deadline, idempotency semantics và quy tắc cleanup.

### 5.3. Ưu tiên theo deadline và giá trị

Nếu không đủ thời gian chạy mọi task:
- Ưu tiên task gần deadline nhưng còn đủ thời gian thực thi.
- Ưu tiên task có side effect đã bắt đầu và cần hoàn tất/rollback.
- Persist task durable có thể tiếp tục ở instance khác.
- Drop task ephemeral không còn giá trị.
- Không ưu tiên chỉ theo FIFO nếu task cũ đã hết deadline và giữ queue phía sau.

Priority policy phải tránh starvation của nhóm task quan trọng và được kiểm thử dưới backlog lớn.

### 5.4. Queue bounded và byte budget

Theo dõi cả:
- Queue depth.
- Pending payload bytes.
- Oldest task age.
- Estimated processing time.
- Number of running tasks.
- Number of tasks có thể persist/requeue.

Queue count nhỏ vẫn có thể giữ payload lớn. Khi drain, payload chưa xử lý vẫn giữ heap/direct memory; persist hoặc drop phải giải phóng reference/reservation đúng owner.

## 6. Drain Executor trong Java

ExecutorService có hai bước quan trọng:
- shutdown(): ngừng nhận task mới, cho task đã submit tiếp tục chạy.
- shutdownNow(): yêu cầu interrupt worker đang chạy và trả về các task chưa bắt đầu trong queue.

shutdownNow() không bảo đảm task đang chạy đã dừng. Nó cũng không tự cleanup resource mà các Runnable chưa bắt đầu đang sở hữu.

### 6.1. Mẫu shutdown có deadline

~~~java
executor.shutdown();

long remaining = shutdownDeadlineNanos - System.nanoTime();
if (remaining > 0
        && executor.awaitTermination(
                remaining, TimeUnit.NANOSECONDS)) {
    return;
}

List<Runnable> neverStarted = executor.shutdownNow();
cleanupNeverStartedTasks(neverStarted);
~~~

Đây là cấu trúc minh họa. Code thật cần xử lý InterruptedException, giữ lại interrupt status, và tính remaining time sau mỗi phase. Không truyền timeout cố định mới vào awaitTermination nếu tổng deadline đã gần hết.

### 6.2. Task trả về từ shutdownNow()

Các Runnable được trả về là task chưa bắt đầu. Nếu chúng giữ:
- ByteBuf hoặc direct buffer.
- File handle.
- Connection lease.
- Semaphore permit.
- Byte reservation.
- Temporary file.
- Native resource.

thì owner phải cleanup hoặc persist/requeue chúng. Không bỏ qua danh sách trả về.

Nếu task wrapper chứa resource ownership, nên có phương thức cancelBeforeStart/cleanupBeforeRun idempotent để cleanup đúng một lần.

### 6.3. Task đang chạy phải tự cleanup

shutdownNow() thường gửi interrupt tới worker. Task phải:
- Kiểm tra interrupt hoặc cancellation token.
- Dùng timeout cho blocking I/O.
- Hủy query/request bằng API tương ứng.
- Cleanup trong finally sau khi operation dừng.
- Không swallow InterruptedException mà tiếp tục chạy như không có gì.

Không đóng resource từ shutdown thread khi worker vẫn đang sử dụng nó.

### 6.4. Không block vô hạn trong shutdown hook

Shutdown hook chạy trong thời gian grace period và có thể cạnh tranh với các hook khác. Hook nên điều phối phase, dùng deadline chung và tránh chờ vô hạn. Nếu framework đã quản lý graceful shutdown, tích hợp vào lifecycle framework thay vì tạo một hook song song có thể đóng resource sai thứ tự.

## 7. Queue bền vững và message broker

Với queue bền vững, mục tiêu là bảo đảm message chưa hoàn tất vẫn có thể được xử lý sau khi instance dừng.

### 7.1. Dừng nhận message mới

Khi drain:
- Ngừng poll hoặc cancel consumer subscription.
- Pause partition/consumer nếu broker hỗ trợ.
- Không tăng prefetch.
- Chờ callback đang chạy đến trạng thái terminal.
- Giữ connection/channel đủ lâu để ack/nack hoặc commit kết quả.
- Chỉ đóng broker client sau khi quyết định message chưa xử lý.

### 7.2. Ack sau khi side effect hoàn tất

Không ack message trước khi business operation được commit bền vững, trừ khi hệ thống có protocol đảm bảo khác.

Nếu shutdown xảy ra:
- Đã commit side effect và chưa ack: broker có thể redeliver; consumer cần idempotency/deduplication.
- Chưa commit side effect: rollback/cancel và để message redeliver.
- Kết quả commit không xác định: dùng idempotency key hoặc reconciliation trước khi xử lý lại.

Ack sớm để giảm unacked count có thể làm mất message khi process bị kill ngay sau đó.

### 7.3. RabbitMQ

Với RabbitMQ:
- Cancel consumer để ngừng delivery mới.
- Chờ message đang xử lý hoàn tất trong budget.
- Ack sau khi xử lý thành công.
- Nack/requeue hoặc để unacked được requeue khi channel/connection đóng theo policy.
- Đảm bảo consumer idempotent vì redelivery có thể xảy ra.

Không requeue tức thời một message poison liên tục trong lúc shutdown; dùng retry policy/delay queue/dead-letter phù hợp.

### 7.4. Kafka

Với Kafka:
- Ngừng nhận batch mới và pause partition khi bắt đầu drain.
- Hoàn tất các record đang xử lý trong thời gian cho phép.
- Commit offset chỉ tới vị trí liên tục đã xử lý thành công theo partition.
- Không commit vượt qua record đang xử lý hoặc chưa hoàn tất.
- Xử lý rebalance/revoke callback đúng deadline.
- Nếu không kịp, để record được đọc lại sau rebalance/restart và bảo đảm consumer idempotent.

Nếu xử lý song song trong một partition, không thể commit offset cao hơn chỉ vì record sau hoàn thành trước record trước. Cần theo dõi contiguous completed offset.

### 7.5. SQS và visibility timeout

Với queue dùng visibility timeout:
- Dừng receive message mới.
- Hoàn tất hoặc cancel message đang xử lý.
- Chỉ delete sau khi side effect hoàn tất.
- Nếu không hoàn tất, để visibility timeout hết hoặc điều chỉnh theo policy để message được giao lại.
- Đảm bảo idempotency vì delivery có thể lặp.

Không delete message chỉ để giảm backlog khi shutdown.

### 7.6. Durable backlog không cần drain về 0

Khi có nhiều replica, instance đang dừng không cần xử lý toàn bộ backlog của queue. Nó cần ngừng nhận việc mới, hoàn tất hoặc bàn giao an toàn các message đã nhận. Backlog durable còn lại được consumer khác tiếp tục xử lý.

Cố drain toàn bộ broker backlog có thể làm một instance shutdown kéo dài, cạnh tranh với replica mới và tăng tải downstream.

## 8. Ước lượng queue drain trong ngân sách

Queue drain cần dựa trên tốc độ hoàn tất thực tế và thời gian còn lại, không dựa riêng queue depth.

### 8.1. Ước lượng sơ bộ

Với task tương đối đồng nhất:

~~~text
estimated drain time
    ≈ pending task count
      / effective completion rate
~~~

Nếu có 600 task, 20 worker và mỗi task trung bình 200 ms, throughput lý thuyết là:

~~~text
20 / 0.2 = 100 tasks/second
600 / 100 = 6 seconds
~~~

Đây chỉ là ước lượng lý tưởng. Tail latency, downstream quota, task dependency, queue scheduling và cleanup có thể làm thời gian thực tế dài hơn.

### 8.2. Dùng percentile và deadline

Không dùng average duration một mình. Ước lượng bằng p95/p99, số worker thực sự hoạt động và capacity downstream. Nếu task có deadline riêng, bỏ hoặc persist task đã hết hạn thay vì chạy chúng chỉ để làm queue depth về 0.

### 8.3. Không tăng concurrency vô hạn khi shutdown

Tăng worker để drain nhanh có thể:
- Làm database/HTTP dependency quá tải.
- Tạo thêm connection pending.
- Tăng CPU và memory pressure.
- Làm request đang chạy của instance khác chậm.
- Gây retry amplification.

Giữ bulkhead và downstream quota trong suốt shutdown. Có thể ưu tiên task cleanup/durable commit, nhưng không vượt capacity dependency.

### 8.4. Queue budget riêng cho từng loại

Một shutdown budget có thể chia:
- HTTP in-flight request.
- Business task queue.
- Broker unacked messages.
- Scheduled/maintenance tasks.
- Cleanup/flush queue.

Mỗi queue có policy khác nhau. Không để batch queue dùng hết thời gian dành cho request hoặc cleanup bắt buộc.

## 9. Thứ tự shutdown theo ownership

Đóng resource theo dependency graph. Producer phải dừng trước consumer; consumer/worker phải hoàn tất trước khi dependency mà chúng dùng bị đóng.

Một trình tự tổng quát:
1. Đánh dấu readiness false.
2. Đóng admission cho request/task mới.
3. Ngừng ingress/listener/poller nhận việc mới.
4. Dừng scheduled producer và retry scheduler.
5. Chờ request và task đang chạy hoàn tất trong budget.
6. Drain hoặc persist/requeue queue còn lại.
7. Cancel task chưa thể hoàn tất và cleanup phần tử chưa chạy.
8. Chờ worker dừng sử dụng dependency.
9. Shutdown executor theo thứ tự dependency.
10. Đóng HTTP/JDBC/broker clients, connection pools và native resources.
11. Flush telemetry trong budget còn lại.
12. Ghi shutdown result và thoát trước hard deadline.

### 9.1. Giữ dependency sống cho đến khi worker dừng

Không đóng JDBC pool trong khi task còn query. Không đóng HTTP client khi worker còn đọc response body. Không release ByteBuf khi callback còn parse dữ liệu. Không shutdown executor downstream khi upstream task vẫn có thể submit continuation vào đó.

Dừng producer/upstream trước; giữ downstream executor và resource sống cho đến khi upstream quiesce. Sau đó mới drain và đóng downstream.

### 9.2. Shared resource có owner rõ

Component chỉ mượn executor/client được inject không nên tự shutdown resource shared. Application lifecycle owner mới đóng nó sau khi mọi consumer đã dừng.

Mỗi resource cần quy định:
- Owner.
- Borrower.
- Điều kiện transfer ownership.
- Thời điểm release.
- Hành vi khi task bị cancel trước khi chạy.
- Hành vi khi process shutdown.

## 10. Deadline propagation và cancellation

Shutdown deadline là deadline cha của mọi request/task đang chạy. Khi bắt đầu shutdown, remaining budget của operation phải bị giới hạn bởi shutdown deadline.

~~~text
effective operation deadline
    = min(original operation deadline, shutdown deadline)
~~~

Trước mỗi phase:
- Kiểm tra remaining time.
- Giới hạn connect/read/query timeout theo phần còn lại.
- Không bắt đầu retry nếu không còn đủ thời gian.
- Không bắt đầu task queue mới khi drain budget không còn.
- Gửi cancellation trước khi hard deadline tới đủ lâu để cleanup.

Cancellation cần cooperative:
- Interrupt worker khi API hỗ trợ.
- Gọi cancel/close trên HTTP request, JDBC statement hoặc broker operation.
- Dừng producer phát thêm work.
- Chờ worker thực sự dừng.
- Cleanup trong owner cuối cùng sử dụng resource.

Caller timeout hoặc Future.cancel không tự chứng minh operation nền đã dừng.

## 11. Spring Boot và server graceful shutdown

Framework có thể hỗ trợ graceful shutdown, nhưng phải hiểu lifecycle phase và phiên bản.

Ví dụ cấu hình Spring Boot ở các phiên bản hỗ trợ graceful shutdown:

~~~properties
server.shutdown=graceful
spring.lifecycle.timeout-per-shutdown-phase=20s
~~~

Các phiên bản Spring Boot khác nhau có thể có defaults và semantics khác nhau. Kiểm tra tài liệu đúng version, embedded server và lifecycle beans đang dùng.

Cần xác minh:
- Readiness chuyển false khi shutdown bắt đầu.
- Server ngừng nhận request mới theo behavior của connector.
- Request đang chạy được cho thời gian hoàn tất có giới hạn.
- Async/reactive request được tính đến terminal state.
- Lifecycle timeout không vượt Kubernetes grace period còn lại.
- Các bean executor/client được đóng đúng thứ tự.

Không cấu hình framework phase timeout 30 giây nếu Kubernetes chỉ còn 20 giây grace period sau preStop.

## 12. Observability cho shutdown drain

Mỗi phase nên có metric và log để biết process đang drain hay bị mắc kẹt.

### 12.1. Metrics

Theo dõi:
- shutdown_started_total.
- shutdown_phase_duration_seconds theo phase hữu hạn.
- shutdown_deadline_remaining_seconds.
- shutdown_forced_total.
- requests_in_flight.
- requests_rejected_during_drain_total.
- requests_cancelled_during_shutdown_total.
- executor_active_tasks.
- executor_queue_depth và queue_bytes.
- tasks_completed_during_shutdown_total.
- tasks_cancelled_before_start_total.
- tasks_persisted_or_requeued_total.
- broker_unacked_messages.
- broker_poll_paused.
- connection_pool_active/pending.
- resource_cleanup_failures_total.
- shutdown_flush_failures_total.

Không đưa request ID, task ID hoặc message ID vào metric labels. Dùng log/trace để truy vết từng operation.

### 12.2. Logs theo phase

Ghi:
- Shutdown signal nhận lúc nào.
- Shutdown deadline và grace period.
- Readiness/admission state transition.
- In-flight count tại mỗi phase.
- Queue depth/age/bytes.
- Task/message completed, cancelled, persisted hoặc requeued.
- Executor termination result.
- Dependency close result.
- Remaining time trước mỗi phase.
- Lý do phải force shutdown.

Log có structured fields và timestamp UTC. Không log payload nhạy cảm hoặc credential.

### 12.3. Alert và runbook

Cảnh báo khi:
- Shutdown phase thường xuyên vượt budget.
- Pod bị SIGKILL sau graceful shutdown attempt.
- Queue task bị mất hoặc cleanup failure tăng.
- Broker unacked messages không giảm hoặc redelivery tăng bất thường.
- Request drain thường xuyên timeout.
- Connection pool bị đóng khi vẫn còn borrower.

Runbook cần chỉ rõ phase bị mắc, queue/resource owner và hành động an toàn.

## 13. Kiểm thử graceful shutdown

Không chỉ test happy path. Kiểm thử:
- Không có traffic.
- Request ngắn và request gần hết deadline.
- Request streaming/async.
- HTTP keep-alive và HTTP/2 stream mới.
- Request đến đúng lúc readiness chuyển false.
- Executor queue đầy.
- Task đang chạy bị interrupt.
- Task queued giữ resource nhưng chưa bắt đầu.
- Producer submit trong lúc shutdown.
- Broker message đang xử lý và chưa ack.
- Kafka partition revoke khi có record chạy song song.
- Database chậm hoặc connection acquire pending.
- Shutdown khi disk gần đầy.
- preStop hook chậm.
- SIGTERM đến PID 1.
- Hết grace period và forced termination.

### 13.1. Kiểm tra không nhận việc mới

Sau khi admission đóng:
- Request mới bị reject nhanh.
- Không tăng in-flight count.
- Không enqueue task mới.
- Broker poller không nhận message mới.
- Scheduled producer không tạo lần chạy tiếp theo.

### 13.2. Kiểm tra không mất work

Với durable work:
- Message đã commit side effect thì ack/commit đúng.
- Message chưa commit được redeliver.
- Offset không vượt qua record chưa xử lý.
- Retry/deduplication ngăn side effect lặp.
- Queue persisted/requeue có ownership và deadline rõ.

### 13.3. Kiểm tra cleanup đúng một lần

Với task chưa chạy:
- Cleanup hook được gọi đúng một lần.
- Byte reservation và permit được release.
- Temporary file được xóa hoặc transfer ownership.
- Buffer không double-release.

Với task đang chạy:
- Worker dừng trước khi resource bị close.
- Connection/stream không bị release trong khi I/O còn sử dụng.
- Interrupt status được giữ đúng.
- Cleanup failure được ghi nhận.

## 14. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Dùng toàn bộ grace period cho request drain | Không còn thời gian đóng resource | Chia budget và giữ safety margin |
| Nghĩ preStop nằm ngoài grace period | SIGKILL đến trước cleanup | Tính preStop vào termination grace period |
| Chỉ readiness false | Request vẫn có thể đến qua route/connection cũ | Thêm application admission gate |
| Đóng listener nhưng không track async work | Worker tiếp tục dùng client/resource | Track đến terminal completion |
| Drain queue đến 0 bằng mọi giá | Shutdown vượt deadline | Persist/requeue/drop theo semantics |
| Producer vẫn submit khi drain | Queue không bao giờ cạn | Dừng producer trước consumer drain |
| shutdownNow rồi bỏ qua Runnable trả về | Leak payload/permit/lease | Cleanup hoặc transfer task chưa chạy |
| Coi interrupt là operation đã dừng | Close resource khi worker vẫn dùng | Chờ cancellation completion |
| Ack message trước side effect | Mất work khi process bị kill | Ack sau durable completion |
| Commit Kafka offset vượt record chưa xong | Mất record chưa xử lý | Commit contiguous completed offset |
| Đóng pool trước executor | Worker dùng resource đã đóng | Drain worker rồi close dependency |
| Tăng concurrency để drain nhanh | Quá tải downstream | Giữ bulkhead và capacity limit |
| Shutdown hook chờ vô hạn | Bị SIGKILL giữa cleanup | Dùng deadline chung |
| Không tính async callback/continuation | Task mới xuất hiện sau khi queue drain | Stop upstream và giữ downstream sống |
| Không có metrics shutdown | Không biết phase nào tiêu thời gian | Metrics/log theo phase |

## 15. Checklist drain request và queue

- [ ] Biết termination grace period thực tế của workload.
- [ ] Tính preStop vào cùng grace period.
- [ ] Có một shutdown deadline monotonic dùng chung.
- [ ] Có safety margin cho scheduling và cleanup.
- [ ] Readiness false trước khi drain request.
- [ ] Application admission gate đóng nguyên tử.
- [ ] Existing keep-alive/HTTP2/streaming request có policy.
- [ ] Async/reactive request được track đến terminal state.
- [ ] Request deadline không vượt shutdown deadline.
- [ ] Dừng producer, scheduler và broker poller trước queue drain.
- [ ] Queue in-memory có policy complete/persist/requeue/cancel/drop.
- [ ] Queue durable giữ semantics ack/commit/idempotency.
- [ ] Kafka offset chỉ commit tới vùng xử lý liên tục hoàn tất.
- [ ] Task chưa chạy từ shutdownNow được cleanup.
- [ ] Task đang chạy tự dừng và cleanup trước khi resource bị đóng.
- [ ] Dependency còn sống đến khi borrower cuối cùng dừng.
- [ ] Shared executor/client chỉ được owner shutdown.
- [ ] Shutdown metrics, logs và runbook có đủ thông tin.
- [ ] Kiểm thử burst, queue full, broker redelivery và hết grace period.

Graceful shutdown không có nghĩa là cố hoàn tất mọi công việc đang tồn tại. Nó có nghĩa là ngừng nhận thêm việc, sử dụng một deadline tổng để hoàn tất phần có thể hoàn tất, và bàn giao hoặc hủy phần còn lại theo semantics của từng loại queue. Khi request drain, queue policy, cancellation, ownership và resource close cùng dùng một shutdown budget, process có thể dừng có trật tự mà không giữ connection/buffer vô thời hạn, không ack work chưa commit và không để cleanup bị cắt ngang bởi hard deadline.
