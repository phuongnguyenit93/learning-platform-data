# Giới hạn số tác vụ đồng thời dù chi phí thread giảm

Virtual thread giảm chi phí duy trì thread cho nhiều tác vụ blocking, nhưng không làm tài nguyên downstream vô hạn. Mỗi tác vụ vẫn có thể giữ request context, payload, buffer, socket, connection và object graph trên heap. Vì vậy, ứng dụng cần giới hạn số tác vụ in-flight, số tác vụ dùng từng tài nguyên và lượng công việc đang chờ.

## 1. Phân biệt thread và tác vụ

Virtual thread được JVM lập lịch trên carrier platform thread. Khi virtual thread chờ ở thao tác blocking được hỗ trợ, nó có thể nhường carrier để tác vụ khác chạy. Điều này giảm số native thread cần duy trì, nhưng mỗi virtual thread đang sống vẫn giữ trạng thái và có thể giữ object trên heap.

Virtual thread được chuẩn hóa trong Java 21. Mô hình phổ biến là tạo một virtual thread cho mỗi task thay vì dùng pool để tái sử dụng virtual thread. Pool vẫn có thể cần cho platform thread hoặc CPU-bound work; giới hạn DB, HTTP và memory nên được đặt bằng admission control hoặc bulkhead theo tài nguyên.

Không phải mọi lời gọi blocking đều có thể nhường carrier trong mọi phiên bản JDK. Một số đoạn synchronized hoặc native/foreign call có thể pin virtual thread vào carrier tùy phiên bản và đường thực thi. Khi pinning kéo dài, carrier bị giữ và khả năng chạy các virtual thread khác giảm. Hãy kiểm tra JFR và tài liệu của đúng JDK đang triển khai; không dùng số virtual thread làm bằng chứng rằng carrier hoặc downstream còn capacity.

Cần phân biệt số virtual thread, số tác vụ in-flight và số tác vụ đang sử dụng một tài nguyên. Một request có thể đã được nhận nhưng đang chờ DB permit; nó vẫn giữ context và payload dù chưa dùng connection.

## 2. Admission control trước khi tạo task

JDK có executor tạo một virtual thread cho mỗi task. Executor này không phải fixed-size pool và không tự giới hạn số task đồng thời. Nếu submit mọi request không giới hạn, ứng dụng có thể tạo nhiều virtual thread và giữ quá nhiều payload.

~~~java
final class RequestDispatcher implements AutoCloseable {
    private final ExecutorService executor =
            Executors.newVirtualThreadPerTaskExecutor();
    private final Semaphore inFlight = new Semaphore(200);

    void submit(Request request) {
        if (!inFlight.tryAcquire()) {
            throw new ServiceOverloadedException();
        }

        try {
            executor.execute(() -> {
                try {
                    handle(request);
                } finally {
                    inFlight.release();
                }
            });
        } catch (RuntimeException failure) {
            inFlight.release();
            throw failure;
        }
    }

    @Override
    public void close() throws InterruptedException {
        executor.close();
    }
}
~~~

Permit được lấy trước khi tạo task, nhờ vậy giới hạn cả số công việc đang chạy lẫn số công việc đã được nhận. Nếu hết permit, tầng gọi có thể trả phản hồi quá tải sớm. Ví dụ không trình bày cancellation-before-start; nếu hệ thống cho phép hủy task trước khi body chạy, phải bảo đảm reservation được trả đúng một lần từ cả nhánh cancel và nhánh hoàn tất.

## 3. Giới hạn theo từng tài nguyên

Admission control bảo vệ tổng số request đang tồn tại. Semaphore riêng bảo vệ tài nguyên cụ thể, chẳng hạn DB hoặc một HTTP downstream.

~~~java
final Semaphore dbSlots = new Semaphore(30);

Result queryDatabase(Query query)
        throws InterruptedException, SQLException {
    if (!dbSlots.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new ServiceOverloadedException();
    }

    try (Connection connection = dataSource.getConnection()) {
        return executeQuery(connection, query);
    } finally {
        dbSlots.release();
    }
}
~~~

Acquire permit trước khi lấy connection giúp tránh giữ connection trong lúc chờ semaphore. Connection pool vẫn cần giới hạn riêng, acquisition timeout và cleanup. Với nhiều downstream, dùng bulkhead riêng để một dependency chậm không chiếm hết permit của dependency khác.

Semaphore mặc định không đảm bảo fairness. Có thể dùng fair semaphore khi thứ tự chờ quan trọng, nhưng fairness có thể ảnh hưởng throughput. Dù chọn kiểu nào, không chờ permit vô hạn.

## 4. CPU-bound và I/O-bound

Virtual thread không làm CPU-bound task chạy vượt số core. Tác vụ nén, mã hóa hoặc tính toán nặng vẫn cần concurrency gần năng lực CPU được cấp. Có thể chuyển phần tính toán sang executor platform thread hữu hạn và bounded queue.

I/O-bound task có thể có concurrency cao hơn số core vì nhiều thread đang chờ. Tuy nhiên, số lượng vẫn bị giới hạn bởi memory/task, connection pool, socket, quota downstream và deadline. Không tăng concurrency chỉ vì thread nhẹ hơn.

## 5. Giới hạn backlog và thời gian chờ

Nếu tạo virtual thread rồi để tất cả chờ semaphore, waiter vẫn có thể tăng không giới hạn. Vì vậy cần admission control trước khi tạo task, bounded queue nếu cần xếp hàng và giới hạn tổng byte được giữ.

~~~text
Queue memory ≈ queued task count × retained bytes per task
~~~

Đặt deadline cho thời gian chờ admission, permit, connection và I/O. Khi request hết deadline, không tiếp tục chờ hoặc retry công việc đã mất giá trị. Cancellation là tín hiệu yêu cầu dừng; chỉ trả permit khi operation thực sự ngừng sử dụng tài nguyên.

## 6. Concurrency limit khác rate limit

Semaphore giới hạn số tác vụ đồng thời. Rate limiter giới hạn số lần bắt đầu trong một đơn vị thời gian. Bounded queue giới hạn số task chờ; deadline giới hạn thời gian task còn giá trị. Một service thường cần phối hợp cả bốn.

## 7. Ngân sách toàn fleet

Semaphore trong một JVM chỉ giới hạn một replica. Tổng concurrency đến dependency có thể xấp xỉ:

~~~text
total concurrency = replica count × per-instance permits
~~~

Tính cả autoscaling và rolling deployment. Nếu DB chỉ cấp một số slot hữu hạn, per-instance permit phải được tính từ maximum replica count và phần budget dành cho service khác; khi cần quota chính xác toàn cục, có thể dùng coordinator hoặc distributed limiter với local safety cap.

## 8. Quan sát

Theo dõi in-flight task, permit active/available, rejection, wait time, task age, queue depth, DB connection active/pending, HTTP latency, CPU throttling, heap live set và RSS. Tách thời gian chờ admission, DB permit, connection acquisition, query, HTTP và CPU processing để tìm đúng nút thắt.

## 9. Thiết kế bulkhead theo dependency

Mỗi dependency có năng lực và đặc tính latency khác nhau. Một semaphore toàn cục có thể khiến dịch vụ chậm chiếm hết permit dù các dependency khác vẫn còn capacity. Bulkhead tách ngân sách theo nhóm tài nguyên để sự cố ở một nơi không kéo theo toàn bộ service.

Ví dụ, service có thể dành quota riêng cho DB chính, API thanh toán, API tìm kiếm và CPU executor. Các con số phải được xác định từ quota, connection pool, latency và SLO. Không tạo một semaphore cho mọi URL hoặc key có cardinality lớn; chính cấu trúc quản lý quota cũng cần giới hạn và cleanup.

### 9.1. Acquire theo thứ tự nhất quán

Khi một request cần nhiều tài nguyên, thứ tự acquire/release có thể ảnh hưởng deadlock và utilization. Tránh giữ tài nguyên đắt tiền trong lúc chờ tài nguyên khác.

Nếu task cần DB permit và DB connection, thường acquire permit trước rồi mới lấy connection. Khi query hoàn tất, trả connection và permit ngay, sau đó mới gọi HTTP nếu không còn cần DB. Nếu giữ connection trong suốt thời gian gọi HTTP, connection pool bị chiếm trong lúc không làm việc với DB.

Nếu nhiều đường code acquire nhiều semaphore theo thứ tự khác nhau, có thể tạo chu trình chờ. Chuẩn hóa thứ tự acquire hoặc tránh giữ nhiều permit cùng lúc nếu không cần thiết.

### 9.2. Permit theo số lượng hay theo trọng số?

Semaphore thông thường cấp mỗi task một permit. Cách này phù hợp khi các task có chi phí tương đương. Nếu payload hoặc query có kích thước khác biệt lớn, một task nhỏ và một task rất lớn không nên luôn tiêu thụ cùng ngân sách memory.

Có thể dùng weighted admission controller: task khai báo số byte ước lượng hoặc đơn vị tài nguyên cần giữ; controller chỉ nhận khi tổng trọng số còn trong budget. Weight cần được tính bảo thủ và trả lại khi task hoàn tất. Với payload không đáng tin cậy, phải giới hạn kích thước đầu vào trước khi cấp phát.

## 10. Bounded backlog và định luật Little

Admission control cần quyết định cả việc chờ. Nếu hết permit mà mọi caller tiếp tục tạo virtual thread rồi chờ, số waiter vẫn có thể tăng. Virtual thread parked không giữ carrier platform thread theo cách thông thường, nhưng vẫn có thể giữ stack state, context, payload và các reference khác.

| Hành vi khi hết capacity | Ưu điểm | Chi phí/rủi ro |
| --- | --- | --- |
| Từ chối ngay | Không tạo backlog mới; latency dễ dự đoán | Caller nhận lỗi quá tải và có thể retry |
| Chờ có timeout | Hấp thụ burst ngắn | Waiter vẫn giữ memory và deadline |
| Xếp vào bounded queue | Kiểm soát số task chờ rõ ràng | Queue giữ payload; cần policy khi đầy và khi task hết hạn |

Không có lợi ích khi để nhiều virtual thread chờ vô thời hạn chỉ để tránh trả lỗi quá tải. Cần giới hạn waiter và tuổi của task.

### 10.1. Dùng Little's Law để hiểu concurrency

Định luật Little mô tả quan hệ giữa số công việc trung bình, tốc độ đến và thời gian ở trong hệ thống:

~~~text
L = arrival rate × time in system
~~~

Nếu service nhận trung bình 100 request/giây và mỗi request ở trong hệ thống 0,2 giây, số request đồng thời trung bình xấp xỉ 20. Nếu thời gian xử lý tăng lên 2 giây mà tốc độ đến không đổi, concurrency trung bình có thể tăng lên khoảng 200.

Công thức mô tả hệ thống ổn định với các giả định phù hợp. Nếu tốc độ đến liên tục lớn hơn tốc độ hoàn tất, backlog không có trạng thái ổn định và tiếp tục tăng. Tăng queue capacity chỉ kéo dài thời gian trước khi quá tải xuất hiện.

### 10.2. Tính memory cho waiter

Một ước lượng ban đầu:

~~~text
memory held by waiters
    ≈ waiting task count × retained bytes per task
~~~

Cần tính payload, context, collection và object graph được giữ bởi mỗi task. Nếu nhiều task cùng tham chiếu một object dùng chung, không cộng object đó nhiều lần. Hãy đo retained heap bằng heap dump và profiler thay vì chỉ lấy shallow size của Runnable.

Với payload lớn, có thể đọc/stream dữ liệu theo batch nhỏ, lưu tạm ngoài heap có quota hoặc chỉ giữ identifier thay vì toàn bộ payload. Storage ngoài heap cũng phải có TTL, giới hạn dung lượng và cleanup.

## 11. Kết hợp concurrency limit, rate limit và deadline

Ba cơ chế này giải quyết ba khía cạnh khác nhau:

- Concurrency limit giới hạn số công việc đang hoạt động cùng lúc.
- Rate limit giới hạn số công việc được bắt đầu trong một khoảng thời gian.
- Deadline giới hạn thời gian một công việc còn được phép tiêu thụ tài nguyên.

Một API có thể chịu 50 request đồng thời nhưng chỉ cho phép 200 request mỗi giây. Nếu request rất nhanh, rate limit là yếu tố quyết định. Nếu request chậm, concurrency limit bảo vệ số tác vụ đang tồn tại. Deadline ngăn request chờ quá lâu và giữ context sau khi caller đã bỏ cuộc.

### 11.1. Đặt timeout theo ngân sách tổng

Giả sử request có deadline tổng 500 ms. Không nên cho phép từng bước chờ 500 ms độc lập, vì admission wait 500 ms cộng DB wait 500 ms và HTTP timeout 500 ms sẽ khiến request vượt xa deadline.

Thay vào đó, tính thời gian còn lại bằng monotonic clock và truyền phần còn lại cho từng thao tác:

~~~java
long deadline = System.nanoTime()
        + TimeUnit.MILLISECONDS.toNanos(500);

long remainingNanos() {
    return deadline - System.nanoTime();
}
~~~

Ví dụ chỉ minh họa cách lưu deadline trong một scope đồng bộ. Trong ứng dụng thực tế, deadline nên là dữ liệu của request context và được truyền đến DB, HTTP client, semaphore và các task con. Khi thời gian còn lại không đủ, dừng trước khi bắt đầu thao tác mới.

### 11.2. Retry có thể phá vỡ giới hạn

Khi downstream chậm, retry ngay lập tức có thể tạo thêm request mới trong lúc request cũ vẫn chưa được xác nhận dừng. Điều này làm concurrency thực tế vượt ngân sách dự kiến.

Retry cần có số lần tối đa, backoff, jitter và deadline. Nếu request cũ vẫn đang chạy hoặc chưa chắc đã dừng, đừng giải phóng permit rồi tạo một operation khác có thể trùng side effect. Với operation không idempotent, cần idempotency key hoặc giao thức xác nhận phù hợp.

## 12. Giới hạn CPU-bound work riêng

Virtual thread giúp mô hình hóa blocking task dễ dàng, nhưng không làm tăng số core. Nếu task dành phần lớn thời gian tính toán, tạo thêm virtual thread chỉ tăng số runnable task tranh CPU.

Các tác vụ CPU-bound thường nên được chuyển sang executor có số worker hữu hạn, gần với CPU capacity dành cho nhóm công việc đó. Queue phải bounded và rejection phải được xử lý. Không để request I/O tạo vô hạn tác vụ CPU trong một executor khác.

~~~java
int processors = Runtime.getRuntime().availableProcessors();
int cpuWorkers = Math.max(1, processors - 1);

ExecutorService cpuExecutor =
        Executors.newFixedThreadPool(cpuWorkers);
~~~

Ví dụ là điểm bắt đầu, không phải công thức tối ưu. Cần tính CPU quota/cpuset, GC, JIT, web server và các pool khác. Trong container, số processor JVM nhìn thấy và CPU quota thực tế cần được đối chiếu.

Có thể dùng semaphore để giới hạn đoạn CPU critical section, nhưng nếu nhiều virtual thread được tạo trước rồi cùng chờ semaphore, waiter vẫn giữ heap. Với luồng công việc CPU-bound có thể dự đoán, bounded CPU executor thường thể hiện queue và worker budget rõ hơn.

## 13. Ngân sách toàn fleet và quota dùng chung

Semaphore trong một JVM không bảo vệ quota toàn hệ thống. Nếu mỗi replica có 30 permit và service chạy 10 replica, tổng concurrency có thể đạt khoảng 300.

Khi đặt per-instance limit, cần tính:
- Maximum replica count khi autoscaling.
- Replica cũ và mới cùng chạy trong rolling deployment.
- Tác vụ nền, scheduler và retry.
- Các service khác cùng dùng DB hoặc API.
- Reserve cho admin, health check và xử lý sự cố.

Nếu dependency có quota toàn cục cứng, có thể phân bổ quota cho mỗi replica theo maximum replica count hoặc dùng distributed limiter. Distributed limiter cần xử lý coordinator failure, network partition và lease hết hạn; nên có local safety cap để một instance không tạo tải vô hạn khi coordinator gặp sự cố.

Nếu quota được chia động theo replica count, cần xử lý thay đổi replica không đồng bộ. Một instance mới không nên nhận quota trước khi quota tổng được điều chỉnh an toàn.

## 14. Cancellation và vòng đời permit

Permit đại diện cho quyền sử dụng tài nguyên. Trả permit quá sớm có thể làm hệ thống cấp quyền mới trong khi operation cũ vẫn đang chạy; giữ permit quá lâu làm giảm capacity và có thể tạo starvation.

### 14.1. Task đã bắt đầu

Nếu task đã chạy, đặt release trong finally bao quanh đúng đoạn sử dụng tài nguyên. Nếu task gọi DB rồi chuyển sang HTTP, DB permit nên được trả sau query thay vì giữ đến hết request.

### 14.2. Task bị hủy trước khi bắt đầu

Nếu permit được lấy trước khi submit để giới hạn in-flight tasks, cancellation có thể xảy ra trước khi task body chạy. Khi đó finally trong body không được thực thi. Hãy quản lý reservation bằng trạng thái idempotent để nhánh cancel-before-start và nhánh task completion không thể release hai lần hoặc quên release.

### 14.3. Task bị interrupt nhưng vẫn dùng resource

Interrupt không đảm bảo mọi thư viện native hoặc I/O đều dừng ngay. Không trả permit chỉ vì Future đã nhận cancel. Phải xác nhận operation đã kết thúc hoặc API client đã đóng/cancel request theo hợp đồng. Nếu không, số operation thực tế có thể vượt số permit được cấp.

### 14.4. Shutdown

Khi service shutdown:
1. Ngừng nhận request/task mới.
2. Không cấp thêm admission permit.
3. Chờ task đang chạy trong một khoảng thời gian có giới hạn.
4. Hủy task còn lại theo policy và deadline.
5. Chờ operation thực sự dừng trước khi trả permit/resource.
6. Đóng executor, connection pool và resource owner theo đúng thứ tự.

Shutdown của executor không thay thế việc đóng connection hoặc native buffer do ứng dụng sở hữu. Mỗi tài nguyên vẫn cần owner và lifecycle riêng.

## 15. Metrics và chẩn đoán quá tải

Theo dõi không chỉ số virtual thread mà cả trạng thái tài nguyên và thời gian chờ. Một số metric hữu ích:

| Nhóm | Metric | Câu hỏi cần trả lời |
| --- | --- | --- |
| Admission | Accepted, rejected, active permits, wait duration | Service có nhận quá nhiều request không? |
| Task | In-flight count, task age, completion rate | Công việc có bị giữ lâu hoặc không hoàn tất không? |
| Semaphore | Acquire latency, timeout, active permits | Tài nguyên nào đang là nút thắt? |
| DB pool | Active, idle, pending, acquisition timeout | Có đang chờ connection hay query chậm? |
| HTTP | In-flight, request rate, latency, 429/5xx | Downstream có throttling hoặc lỗi không? |
| Queue | Depth, oldest age, enqueue/dequeue rate | Backlog có tăng liên tục không? |
| CPU | Usage, throttling, run queue, CPU task duration | Có oversubscription hoặc quota không? |
| Memory | Heap live set, allocation rate, RSS, direct/native usage | Task đang giữ quá nhiều object hoặc native buffer? |
| Deadline | Deadline exceeded, timeout theo từng bước | Request đang mất thời gian ở đâu? |

availablePermits() là snapshot tại thời điểm gọi. Số waiter mà synchronizer cung cấp thường chỉ mang tính ước lượng; không dùng nó làm điều kiện correctness. Hãy ghi metric ở điểm acquire/release và đo thời gian chờ thực tế.

### 15.1. Tách latency theo từng giai đoạn

Một request có thể mất 800 ms nhưng chỉ dùng CPU 20 ms. Phần còn lại có thể là chờ admission, DB permit, connection, query hoặc HTTP. Nếu chỉ nhìn tổng latency, dễ kết luận sai rằng cần thêm virtual thread.

Ghi riêng:
- Admission wait.
- DB permit wait.
- Connection acquisition.
- Query execution.
- HTTP permit wait và HTTP duration.
- CPU processing.
- Serialization và response write.

Khi một bước chiếm phần lớn latency, điều chỉnh đúng tài nguyên hoặc dependency đó. Không tăng concurrency toàn cục nếu nút thắt nằm ở một pool cụ thể.

## 16. Kiểm thử giới hạn dưới tải

Giới hạn concurrency cần được kiểm chứng bằng tải đại diện và tải quá mức. Các tình huống nên kiểm thử:

- Burst ngắn vượt admission capacity.
- Tốc độ đến duy trì cao hơn tốc độ hoàn tất.
- DB connection pool cạn hoặc query chậm.
- HTTP downstream trả 429, 503 hoặc timeout.
- Payload có kích thước lớn và phân bố lệch.
- Task bị interrupt hoặc cancel trước khi bắt đầu.
- Task lỗi sau khi đã acquire nhiều permit.
- Autoscaling tăng replica và rolling deployment.
- Shutdown khi còn task đang chờ hoặc đang sử dụng native resource.

Khi benchmark, ghi throughput, p95/p99, rejection, permit wait, queue age, heap live set, RSS và downstream utilization. Chạy đủ lâu để quan sát trạng thái ổn định, không chỉ đo một burst ngắn. Giới hạn tốt là mức đáp ứng SLO với headroom, không phải mức tạo throughput cao nhất trong một lần chạy.

## 17. Nguyên tắc thực hành

- Giới hạn tổng tác vụ in-flight trước khi tạo virtual thread.
- Dùng semaphore/bulkhead riêng cho DB, HTTP và tài nguyên hữu hạn.
- Giới hạn cả waiter và backlog; virtual thread parked vẫn có thể giữ heap.
- Đặt timeout và deadline cho mọi lần chờ tài nguyên.
- Dùng bounded queue hoặc từ chối sớm khi không còn capacity.
- Giới hạn CPU-bound work theo CPU khả dụng.
- Tính concurrency trên toàn fleet, bao gồm autoscaling và rollout surge.
- Trả permit khi task thực sự kết thúc; xử lý cancellation-before-start.
- Đo memory, queue age, wait time và downstream utilization dưới tải đại diện.

Virtual thread làm concurrency dễ mở rộng hơn, nhưng không làm DB, CPU, memory hay downstream vô hạn. Admission control bảo vệ tổng công việc; semaphore bảo vệ từng tài nguyên; bounded backlog và deadline ngăn tác vụ chờ tích lũy. Phối hợp các giới hạn này giúp tận dụng virtual thread mà vẫn giữ hệ thống trong ngân sách tài nguyên.
