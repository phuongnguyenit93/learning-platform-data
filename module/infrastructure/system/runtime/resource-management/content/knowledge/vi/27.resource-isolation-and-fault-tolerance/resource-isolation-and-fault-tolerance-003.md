# Cô lập tenant để hạn chế noisy neighbor

Trong hệ thống multi-tenant, nhiều tenant dùng chung một process, thread pool, connection pool, cache, heap, direct memory và network stack. Một tenant gửi tải tăng đột biến hoặc chạy tác vụ quá nặng có thể chiếm phần lớn tài nguyên dùng chung, khiến tenant khác tăng latency hoặc bị từ chối dù workload của họ vẫn bình thường. Hiện tượng một tenant làm suy giảm dịch vụ của tenant khác thường được gọi là **noisy neighbor**.

Cô lập tenant là cách phân bổ và giới hạn tài nguyên theo từng tenant để một tenant không thể chiếm toàn bộ capacity chung. Cần kết hợp quota riêng của tenant với quota toàn service, giới hạn pending work, scheduling công bằng, deadline, cancellation và quan sát theo tenant. Trong module **RUNTIME_RESOURCE_MANAGEMENT**, mục tiêu là giữ thread, CPU, heap, off-heap, socket, connection pool và queue trong ngân sách khi tải giữa các tenant không đồng đều.

## 1. Noisy neighbor hình thành như thế nào?

Giả sử một service có 100 worker và dùng chung một database pool 40 connection. Tenant A gửi một đợt batch lớn, tạo ra 80 operation chờ database. Nếu service không có tenant quota, phần lớn worker và connection có thể bị workload của A chiếm giữ. Request tương tác của tenant B và C phải chờ dù họ gửi ít request.

Noisy neighbor có thể xuất hiện ở nhiều tầng:

- Một tenant tạo quá nhiều request hoặc task đồng thời.
- Một tenant gửi payload lớn làm tăng heap và direct memory.
- Một tenant chạy CPU-heavy operation chiếm worker.
- Một tenant giữ connection hoặc stream quá lâu.
- Một tenant tạo quá nhiều cache key hoặc dữ liệu có TTL dài.
- Một tenant tạo nhiều retry khi dependency lỗi.
- Một tenant tạo backlog lớn trong queue dùng chung.

Không phải mọi chênh lệch tải đều là noisy neighbor. Vấn đề xuất hiện khi một tenant tiêu thụ tài nguyên vượt phần ngân sách dự kiến và làm giảm chất lượng phục vụ của tenant khác.

## 2. Cô lập tenant phải áp dụng theo từng loại tài nguyên

Một quota request/giây không đủ để bảo vệ mọi tài nguyên. Một request nhỏ và một request xử lý video có thể có chi phí CPU, memory và I/O rất khác nhau.

| Tài nguyên | Giới hạn có thể áp dụng |
|---|---|
| Request rate | Token bucket hoặc rate limiter theo tenant |
| Concurrent operations | Semaphore hoặc concurrency gate theo tenant |
| Pending tasks | Queue bounded theo tenant |
| CPU | Worker budget, task class và OS/container CPU quota |
| Heap | Giới hạn payload/in-flight bytes, page size, cache weight |
| Direct/off-heap memory | Byte budget và giới hạn buffer in-flight |
| Socket/connection | Concurrent connection/stream và pool acquisition |
| File descriptors | Giới hạn file operation và handle theo tenant |
| Cache | Quota entry/weight, TTL và eviction theo tenant |
| Retry | Per-tenant retry budget và concurrency cap |

Các giới hạn phải phản ánh chi phí thật của operation. Một tenant có thể ở dưới request-rate limit nhưng vẫn gây quá tải nếu mỗi request tạo ra nhiều task hoặc giữ connection lâu.

## 3. Phân biệt tenant identity với dữ liệu caller tự khai báo

Quota chỉ có ý nghĩa khi request được gắn đúng tenant. Tenant identity phải đến từ danh tính đã xác thực và được authorization layer kiểm tra.

Không tin một header hoặc query parameter do caller tự gửi nếu nó có thể được sửa để chọn tenant khác. Một luồng an toàn thường là:

1. Xác thực credential/token.
2. Lấy tenant identity từ claim hoặc mapping đã tin cậy.
3. Kiểm tra principal có quyền truy cập tenant đó.
4. Gắn tenant context vào request.
5. Dùng tenant context đã xác minh cho rate limit, concurrency gate, cache namespace và log.

Nếu tenant identity bị giả mạo, caller có thể dùng quota của tenant khác hoặc truy cập nhầm dữ liệu. Resource isolation và data isolation phải dựa trên cùng một tenant identity đáng tin cậy.

## 4. Chọn mức cô lập phù hợp

Có nhiều mức cô lập:

| Mô hình | Cách tổ chức | Đặc điểm |
|---|---|---|
| Shared pool với quota | Mọi tenant dùng chung pool, có cap riêng | Tiết kiệm tài nguyên, cần scheduler công bằng |
| Partitioned pool | Chia pool/queue theo nhóm tenant hoặc workload class | Giảm ảnh hưởng chéo, tăng độ phức tạp |
| Dedicated resource | Tenant lớn có pool, worker hoặc instance riêng | Cô lập mạnh, chi phí cao |
| Dedicated deployment | Tách process/container hoặc cluster | Failure domain rõ hơn, vận hành tốn kém |

Không cần dedicated pool cho mọi tenant. Với số tenant lớn, tạo một thread pool và connection pool riêng cho từng tenant có thể làm tăng thread count, socket, idle connection và memory. Shared pool với quota phân cấp thường phù hợp hơn; tenant lớn hoặc có yêu cầu SLA riêng có thể được đưa vào partition hoặc deployment riêng.

## 5. Dùng quota phân cấp: tenant cap và global cap

Quota tenant giới hạn mức tiêu thụ của một tenant. Global cap giới hạn tổng tải mà service có thể nhận từ tất cả tenant.

Ví dụ:

- Global concurrency: 200 operation.
- Tenant A: tối đa 30 operation.
- Tenant B: tối đa 20 operation.
- Tenant C: tối đa 10 operation.
- Tenant khác: theo policy mặc định.

Tenant cap không được cộng thành quyền vượt global cap. Dù mỗi tenant đều còn quota riêng, service vẫn phải từ chối khi global capacity đã đầy.

Một mô hình admission thường cần kiểm tra cả hai giới hạn. Nếu tenant cap không còn chỗ, không được giữ global permit trong khi chờ tenant permit; nếu global cap không còn chỗ, caller không nên được nhận vào hệ thống chỉ vì tenant còn quota.

## 6. Ví dụ global và per-tenant concurrency gate

Ví dụ sau dùng admission fail-fast: caller chỉ được nhận nếu lấy được cả global permit và tenant permit ngay lập tức.

~~~java
final class TenantAdmission {
    private final Semaphore globalPermits =
            new Semaphore(200);

    private final Map<String, TenantLimit> tenantLimits;

    TenantAdmission(Map<String, TenantLimit> tenantLimits) {
        this.tenantLimits = Map.copyOf(tenantLimits);
    }

    Lease tryAcquire(String tenantId) {
        TenantLimit tenant = tenantLimits.get(tenantId);
        if (tenant == null) {
            throw new RejectedExecutionException(
                    "Tenant has no configured resource policy");
        }

        if (!globalPermits.tryAcquire()) {
            throw new RejectedExecutionException(
                    "Service concurrency capacity is full");
        }

        if (!tenant.permits().tryAcquire()) {
            globalPermits.release();
            throw new RejectedExecutionException(
                    "Tenant concurrency capacity is full");
        }

        return new Lease(globalPermits, tenant.permits());
    }
}

record TenantLimit(Semaphore permits) {}

final class Lease implements AutoCloseable {
    private final Semaphore global;
    private final Semaphore tenant;
    private final AtomicBoolean closed = new AtomicBoolean();

    Lease(Semaphore global, Semaphore tenant) {
        this.global = global;
        this.tenant = tenant;
    }

    @Override
    public void close() {
        if (closed.compareAndSet(false, true)) {
            tenant.release();
            global.release();
        }
    }
}
~~~

Ví dụ giả định tenant policy đã được nạp từ một registry có giới hạn và tenantId đã được xác thực. Nếu không lấy được tenant permit sau khi lấy global permit, code trả global permit ngay. Lease bảo đảm hai permit được trả đúng một lần.

Đây là fail-fast admission, không có hàng chờ. Nếu cần chờ, hãy đưa task vào bounded per-tenant queue và dùng một dispatcher để lấy global capacity khi worker sẵn sàng. Không block caller trong lúc đang giữ global permit để đợi tenant permit.

## 7. Không tạo registry tenant không giới hạn

Một lỗi phổ biến là dùng ConcurrentHashMap.computeIfAbsent() để tạo Semaphore, queue và metrics state cho mọi tenant ID nhìn thấy trong request.

Nếu tenant ID có thể đến từ input chưa xác thực hoặc số lượng tenant rất lớn, map có thể tăng vô hạn. Mỗi entry có thể giữ Semaphore, queue, counter, timer và metadata.

Cần có tenant registry được quản lý:

- Tenant đã provision hoặc được xác thực mới có policy.
- Có policy mặc định bounded cho tenant nhỏ nếu phù hợp.
- Giới hạn số policy active trong process.
- Xóa state chỉ khi không còn active lease, waiter hoặc task pending.
- Không evict state đang có borrower/operation.
- Metrics không tạo label riêng cho mọi tenant nếu cardinality quá lớn.

Không xóa một TenantLimit khỏi map trong lúc operation đang giữ semaphore của nó rồi tạo một Semaphore mới cho cùng tenant. Hai gate khác nhau có thể cùng cấp permit và làm tenant vượt quota.

## 8. Per-tenant rate limit khác concurrency limit

Rate limit giới hạn số lần bắt đầu operation trong một đơn vị thời gian. Concurrency limit giới hạn số operation đang chạy cùng lúc.

Ví dụ tenant có rate limit 100 request/giây nhưng mỗi request mất 5 giây. Số operation in-flight có thể lên đến hàng trăm nếu không có concurrency cap.

Ngược lại, concurrency cap 10 không giới hạn số request/giây nếu mỗi operation hoàn tất trong vài millisecond.

Thường cần cả hai:

- Rate limit bảo vệ tốc độ nhận việc.
- Concurrency limit bảo vệ số operation đang giữ tài nguyên.
- Queue limit bảo vệ backlog.
- Deadline bảo vệ thời gian sống của request.

## 9. Token bucket theo tenant

Token bucket cho phép một tenant có tốc độ trung bình xác định và burst hữu hạn. Mỗi request tiêu thụ một token; token được bổ sung theo tốc độ cấu hình.

Một policy có thể có:

- Refill rate: số token được thêm mỗi giây.
- Burst capacity: số token tối đa có thể tích lũy.
- Cost: số token một request tiêu thụ.
- Retry behavior: từ chối, trả Retry-After hoặc defer khi hết token.

Với workload có chi phí khác nhau, request nặng có thể tiêu thụ nhiều token hơn request nhẹ. Việc tính cost cần dựa trên tín hiệu đáng tin cậy và giới hạn trên; không để caller tự khai báo cost nhỏ hơn thực tế.

Token bucket nên tồn tại trong registry có lifecycle rõ. Với nhiều replica, local token bucket chỉ giới hạn mỗi process; tổng rate có thể tăng theo số replica.

## 10. Per-tenant queue phải bounded

Nếu chỉ giới hạn active concurrency nhưng mọi task đều được enqueue vào một queue dùng chung, một tenant vẫn có thể chiếm phần lớn pending slots.

Có thể dùng:

- Queue bounded riêng cho từng tenant.
- Queue riêng theo tenant class hoặc workload class.
- Một shared queue có quota số phần tử trên mỗi tenant.
- Scheduler có per-tenant pending budget và chọn task công bằng.

Queue per-tenant cần có capacity hữu hạn, maximum age và chính sách khi đầy. Khi queue tenant đầy, reject hoặc drop chỉ theo semantics của công việc. Không dùng một queue unbounded cho từng tenant vì tổng memory vẫn không có giới hạn.

## 11. Queue riêng không tự bảo đảm fairness

Giả sử tenant A và B có hai queue riêng, nhưng dispatcher luôn lấy hết task từ A trước khi lấy B. A vẫn có thể chiếm worker dù queue đã được phân chia.

Cần scheduler chọn tenant tiếp theo theo một policy:

- Round robin: lần lượt phục vụ tenant có task.
- Weighted round robin: tenant có trọng số cao nhận nhiều lượt hơn.
- Deficit round robin: tính cost của task và phân phối service theo credit.
- Priority class: phân biệt interactive, batch và background nhưng vẫn có quota trong từng class.

Fairness phải xét cả số lượng task lẫn chi phí xử lý. Một task batch 2 phút không tương đương một task đọc cache 2 ms.

## 12. Weighted fair scheduling

Weighted fair scheduling phân bổ năng lực theo trọng số. Ví dụ tenant A có weight 2, B có weight 1; khi cả hai đều có backlog, A có thể nhận khoảng gấp đôi lượt phục vụ theo policy.

Trọng số không phải quyền vô hạn. Global capacity vẫn là giới hạn trên, và tenant vẫn có concurrency cap riêng.

Nếu task có cost khác nhau, dùng weighted fair queueing hoặc deficit round robin để tính service cost thay vì chỉ đếm số task. Với tác vụ khó ước lượng, có thể dùng thời gian CPU/I/O đo được từ lịch sử để điều chỉnh cost, nhưng cần tránh để tenant tự khai báo một cost thấp.

## 13. Dành capacity cho traffic quan trọng

Một tenant lớn có thể chiếm toàn bộ global permits dù tenant cap đã giới hạn. Nếu mọi tenant khác cùng gửi tải, không có capacity còn lại cho traffic quan trọng.

Một số lựa chọn:

- Reserved capacity cho interactive request.
- Worker hoặc queue riêng cho control-plane/health operations.
- Giới hạn riêng cho batch và background task.
- Per-tenant cap thấp hơn global cap đủ để giữ headroom.
- Admission ưu tiên theo class nhưng có starvation protection.

Không dùng reserved capacity để che giấu một quota tenant sai. Đo tỷ lệ sử dụng và điều chỉnh reservation theo SLA, không để reserve quá lớn làm lãng phí capacity.

## 14. Cô lập thread pool và executor

Thread pool dùng chung là một failure domain. Nếu task của một tenant block lâu, nó có thể chiếm worker và làm task của tenant khác chờ.

Các lựa chọn:

- Executor riêng cho workload class hoặc nhóm tenant.
- Shared executor với per-tenant admission và fair scheduler.
- Separate pools cho CPU-bound và blocking I/O.
- Bounded queue, bounded worker count và rejection policy.
- Timeout/cancellation cho task chờ dependency.

Không tạo thread pool riêng cho từng tenant nếu tenant count lớn. Số thread, stack memory, scheduler overhead và context switching có thể vượt lợi ích cô lập. Với tenant lớn, có thể dùng dedicated pool hoặc deployment riêng theo ngưỡng rõ ràng.

## 15. CPU isolation

CPU-heavy task cần concurrency budget theo CPU quota và đặc điểm workload. Nếu tenant A có thể submit vô hạn task nén, mã hóa hoặc xử lý ảnh, nó có thể làm tăng CPU utilization và kéo dài latency của tenant khác.

Trong JVM, Semaphore và executor giới hạn số task đồng thời nhưng không tạo CPU quota cứng cho từng tenant. OS scheduler, cgroups/container CPU quota hoặc process isolation mới cung cấp lớp kiểm soát CPU mạnh hơn.

Ở tầng ứng dụng:

- Tách CPU-bound khỏi blocking I/O worker.
- Đặt per-tenant concurrency cap.
- Giới hạn task cost hoặc input size.
- Dùng bounded queue và deadline.
- Đo CPU time theo workload/tenant nếu có instrumentation phù hợp.
- Cancel task không còn deadline hoặc không còn giá trị.

Không tăng worker count khi CPU quota đã bão hòa. Điều đó có thể làm context switching và queueing tăng mà throughput không tăng.

## 16. Heap isolation bằng giới hạn dữ liệu in-flight

JVM heap thường là vùng nhớ dùng chung trong một process. Không có một heap limit độc lập tự động cho từng tenant chỉ vì ứng dụng đã có tenant ID.

Có thể kiểm soát gián tiếp bằng:

- Maximum request/body size theo tenant.
- Số request đang parse đồng thời.
- Bytes in-flight theo tenant.
- Page size và batch size.
- Cache weight và entry count.
- Giới hạn số object giữ trong queue.
- Streaming thay vì đọc toàn bộ payload vào heap.

Một tenant gửi ít request nhưng payload cực lớn vẫn có thể tiêu thụ heap đáng kể. Vì vậy, count-based quota cần kết hợp byte-based budget.

## 17. Weighted byte permits

Với payload có kích thước khác nhau, một permit cho mỗi request không đủ. Có thể quy đổi memory budget thành đơn vị byte hoặc chunk.

Ví dụ, gate cho phép tối đa 64 MiB payload đang xử lý. Request có body 8 MiB tiêu thụ 8 MiB budget; request 1 MiB tiêu thụ 1 MiB.

Cần bảo đảm:

- Đo kích thước trước khi cấp phát toàn bộ payload nếu có thể.
- Reject body vượt maximum riêng.
- Reserve budget trước khi đọc hoặc buffer dữ liệu.
- Release đúng số byte khi body lifecycle kết thúc.
- Xử lý cancellation và partial read.
- Tránh overflow khi cộng bytes hoặc đổi đơn vị.

Nếu body được streaming, có thể cấp và trả budget theo chunk thay vì giữ toàn bộ body trong memory.

## 18. Direct memory và pooled buffer

Direct memory, Netty ByteBuf hoặc buffer pool có thể nằm ngoài heap nhưng vẫn là tài nguyên process dùng chung. Tenant quota theo số request không phản ánh lượng direct memory mỗi request giữ.

Cần kiểm soát:

- Số buffer in-flight.
- Tổng bytes đang giữ.
- Maximum frame/body size.
- Buffer retention time.
- Queue chứa pooled buffer.
- Ownership và release khi discard/cancel.
- Allocator/direct memory metrics.

Không dùng một counter chỉ đếm buffer nếu buffer có kích thước khác nhau. Byte budget và ownership cleanup phải đi cùng nhau.

## 19. Socket và connection isolation

Socket và connection thường có giới hạn ở cấp process, OS hoặc pool. Một tenant có thể mở nhiều long-lived stream hoặc giữ nhiều connection khiến tenant khác không lấy được slot.

Có thể áp dụng:

- Per-tenant concurrent connection/stream cap.
- Global socket/connection cap.
- Idle timeout và maximum lifetime.
- Maximum request/stream duration.
- Per-tenant rate limit cho reconnect.
- Cleanup khi client cancel hoặc disconnect.

Không tạo một connection pool riêng cho mỗi tenant nếu số tenant lớn. Pool count, idle connection, maintenance thread và socket descriptor sẽ tăng theo tenant count.

## 20. Connection pool dùng chung với quota tenant

Một connection pool có global maximum 40. Nếu tenant A được phép mượn cả 40 connection, tenant B có thể không còn slot.

Có thể thêm per-tenant active lease cap ở trước pool, ví dụ A tối đa 12, B tối đa 8, còn phần capacity khác được chia theo policy. Global pool vẫn giữ maximum 40.

Per-tenant cap nên nhỏ hơn hoặc bằng phần ngân sách đã phân bổ, và phải tính cả connection được giữ bởi batch job, health check và internal operation. Khi caller trả lease, permit tenant và pool connection phải được release theo đúng lifecycle.

Không giữ connection trong lúc chờ một dependency khác hoặc trong thời gian retry backoff. Trả connection sớm khi phase sử dụng đã kết thúc.

## 21. Cô lập database workload

Một database dùng chung có thể bị tenant noisy neighbor gây ảnh hưởng qua query nặng, scan lớn hoặc transaction giữ lock lâu.

Ở tầng ứng dụng:

- Giới hạn concurrent query theo tenant.
- Giới hạn query timeout và transaction deadline.
- Đặt maximum page size và batch size.
- Giới hạn transaction duration.
- Tách read-heavy và write-heavy workload nếu cần.
- Theo dõi connection wait, query latency và lock wait theo tenant/workload class.
- Không retry query không an toàn hoặc transaction chưa rõ kết quả.

Database cũng cần cơ chế riêng như resource group, workload management hoặc connection limit nếu sản phẩm hỗ trợ. App-level semaphore không thay thế quota và isolation ở database server.

## 22. Cô lập HTTP downstream

Một tenant có thể tạo nhiều call tới cùng downstream hoặc một downstream chậm riêng cho tenant đó. Dùng per-tenant và global gate để giới hạn concurrency, đồng thời đặt timeout cho pool acquire, connect, response và body.

Cần phân biệt:

- Tenant cap: giới hạn request của một tenant.
- Dependency cap: giới hạn tổng request tới downstream.
- Connection pool cap: giới hạn transport connection.
- Rate limit: giới hạn request bắt đầu theo thời gian.
- Retry budget: giới hạn attempt bổ sung.

Nếu mọi tenant dùng chung một HTTP client, giữ connection pool bounded và thêm quota ở tầng request. Nếu dependency có quota riêng theo tenant, phản ánh quota đó trong policy thay vì chỉ dùng global limit.

## 23. Cache isolation

Một tenant có thể tạo hàng triệu cache key hoặc giữ value lớn khiến cache dùng chung đẩy dữ liệu của tenant khác ra ngoài.

Các biện pháp:

- Namespace key theo tenant đã xác thực.
- Quota entry count hoặc weight theo tenant.
- Maximum value size.
- TTL và eviction policy.
- Giới hạn cache miss fan-out.
- Coalesce cùng một key đang load.
- Theo dõi hit ratio, eviction và bytes theo tenant class.

Không tạo cache map hoặc scheduler vô hạn cho tenant ID tùy ý. Nếu cache chứa resource đóng được, removal path cần retire/close theo ownership contract; không chỉ xóa key.

## 24. Per-tenant retry và timeout budget

Một tenant đang lỗi có thể tạo nhiều retry và chiếm capacity của tenant khác. Cần đặt:

- Per-tenant max attempts.
- Per-tenant retry budget hoặc retry ratio.
- Global retry budget cho dependency.
- Per-tenant concurrency cap cho retry.
- Deadline tổng cho logical request.
- Backoff và jitter.
- Idempotency cho operation có side effect.

Khi tenant A hết retry budget, không để retry của A tiếp tục tiêu thụ global worker hoặc connection. Retry traffic có thể có queue/worker class riêng với giới hạn nhỏ hơn request đầu tiên.

## 25. Deadline và cancellation giúp giải phóng quota

Một request đã hết deadline không nên tiếp tục giữ waiter slot, connection lease hoặc buffer nếu operation có thể dừng an toàn.

Truyền deadline qua queue và downstream. Khi deadline hết:

1. Ngừng bắt đầu phase mới.
2. Gửi cancellation tới operation đang chạy nếu API hỗ trợ.
3. Đợi owner thực sự dừng truy cập resource.
4. Release tenant/global permits.
5. Cleanup body, buffer, connection và task metadata.
6. Ghi nhận timeout/cancellation theo tenant class.

Caller timeout không chứng minh task đã dừng. Không release permit chỉ vì Future wrapper hoàn tất timeout nếu transport operation vẫn còn chiếm capacity.

## 26. Bulkhead theo tenant và dependency

Bulkhead cô lập một phần capacity để lỗi hoặc tải cao ở một nhóm không lan ra toàn hệ thống.

Có thể kết hợp nhiều lớp:

- Per-tenant concurrency gate.
- Per-dependency global gate.
- Separate executor cho CPU-bound và blocking I/O.
- Queue bounded theo tenant hoặc workload class.
- Retry bulkhead.
- Connection pool và stream limit.

Nếu tenant A làm một dependency chậm, gate của A có thể đầy và reject A sớm trong khi tenant B vẫn còn quota. Nếu dependency toàn cục cũng đang lỗi, global gate và circuit breaker bảo vệ service khỏi nhận thêm tải từ tất cả tenant.

## 27. Circuit breaker theo tenant hay theo dependency?

Circuit breaker theo tenant có thể cô lập một tenant có lỗi đặc thù, nhưng tạo nhiều state và cardinality. Circuit breaker theo dependency phản ánh tình trạng endpoint chung, nhưng có thể mở cho mọi tenant khi chỉ một tenant gây lỗi.

Chọn phạm vi theo failure domain:

- Lỗi credential/config riêng tenant: breaker hoặc health state theo tenant nếu số tenant và lifecycle được quản lý.
- Dependency endpoint chung bị lỗi: breaker theo dependency.
- Quota server áp dụng theo tenant: rate limit/breaker theo tenant key.
- Lỗi toàn service: global breaker/load shedding.

Không tạo breaker vô hạn cho tenant bất kỳ. Registry breaker cần giới hạn cardinality, expiry an toàn và không xóa state đang có operation active.

## 28. Failure isolation khi một tenant gửi payload lỗi hoặc quá lớn

Một payload lớn hoặc malformed có thể làm parser tiêu thụ CPU/heap hoặc ném exception lặp lại. Cần giới hạn trước khi parse sâu:

- Maximum compressed và decompressed size.
- Maximum nesting/depth hoặc số phần tử.
- Parse concurrency.
- Per-tenant malformed request rate.
- CPU/time budget cho validation.
- Maximum temporary buffer size.

Không để một request lỗi lặp lại tạo log/stack trace vô hạn. Ghi nhận số liệu có giới hạn và áp dụng rate limit cho cảnh báo.

## 29. Dynamic quota và adaptive admission

Quota cố định dễ hiểu và ổn định, nhưng có thể không phù hợp khi tenant có burst hoặc dependency thay đổi capacity.

Dynamic quota có thể dựa trên:

- SLA hoặc plan của tenant.
- Capacity hiện tại của dependency.
- Số replica và tổng global budget.
- Latency p95/p99.
- Error rate và queue age.
- Tải CPU/memory.
- Reserved capacity cho traffic quan trọng.

Khi điều chỉnh quota, cần giới hạn tốc độ thay đổi và có minimum/maximum. Không tăng quota chỉ vì queue đang đầy; nếu dependency bão hòa, tăng quota sẽ khuếch đại overload.

Khi giảm quota dưới số permit đang được giữ, không thu hồi permit đang active một cách cưỡng bức. Chặn acquire mới cho đến khi active count giảm về mức mới.

## 30. Local quota và distributed quota

Semaphore trong JVM chỉ giới hạn một process. Nếu có 8 replica và mỗi replica cho tenant A 20 operation, tổng tenant A có thể đạt 160 operation.

Có ba hướng:

- Chia local quota theo maximum replica count để giữ global budget gần đúng.
- Dùng centralized/distributed rate limiter hoặc quota coordinator.
- Để downstream enforce quota toàn cục và dùng local gate làm lớp bảo vệ bổ sung.

Distributed quota có network latency và dependency riêng; nếu coordinator lỗi, cần policy fail-open hay fail-closed theo mức độ quan trọng. Với tài nguyên rất nhạy cảm, downstream enforcement thường là lớp cuối cùng đáng tin cậy.

## 31. Không dùng tenant ID làm metric label vô hạn

Metric label theo từng tenant có thể tạo cardinality rất lớn. Mỗi tenant có thể sinh nhiều time series cho mỗi metric và label combination, làm Prometheus hoặc backend metrics tốn memory/CPU.

Thay vào đó:

- Dùng tenant tier, region, workload class hoặc bounded cohort làm label.
- Theo dõi top-N tenant qua log/trace hoặc bảng tổng hợp có giới hạn.
- Dùng sampling cho tenant-level diagnostic.
- Giới hạn số tenant được xuất metric chi tiết.
- Không đưa tenant ID, user ID hoặc request ID vào label nếu cardinality không được kiểm soát.

Tenant identity vẫn có thể xuất hiện trong log/trace có kiểm soát và quyền truy cập phù hợp, nhưng cần tránh ghi payload hoặc thông tin nhạy cảm.

## 32. Metrics để phát hiện noisy neighbor

Theo dõi resource usage theo tenant hoặc tenant class:

| Metric | Ý nghĩa |
|---|---|
| tenant_requests_total | Request nhận theo tenant class |
| tenant_rate_limited_total | Request bị rate limit |
| tenant_active_operations | Operation đang chạy |
| tenant_pending_tasks | Task đang chờ |
| tenant_queue_wait_seconds | Thời gian chờ |
| tenant_rejected_total | Admission bị từ chối |
| tenant_inflight_bytes | Bytes payload/buffer đang giữ |
| tenant_connection_leases | Connection/stream đang mượn |
| tenant_cpu_time_seconds | CPU time ước lượng/đo được |
| tenant_retry_attempts_total | Retry attempts |
| tenant_deadline_exceeded_total | Request vượt deadline |
| tenant_cache_weight | Cache weight do tenant chiếm |
| global_capacity_available | Capacity còn lại toàn service |

Tên metric là gợi ý. Với tenant-level metrics chi tiết, dùng sampling hoặc bounded top-N; dashboard tổng thể nên dùng label có cardinality thấp.

## 33. Phân tích noisy neighbor theo nhiều tín hiệu

Một tenant có request count cao chưa chắc là noisy neighbor nếu mỗi request rất nhẹ. Cần kết hợp:

- Request rate và concurrency.
- Average/p95/p99 operation duration.
- CPU time hoặc CPU-heavy task count.
- Bytes in-flight và payload size.
- Connection hold time.
- Queue age và rejection.
- Retry rate.
- Cache weight và eviction.
- Tỷ lệ lỗi của dependency.

So sánh mức tiêu thụ với quota và service objective. Một tenant liên tục dùng gần 100% quota có thể là tải hợp lệ nhưng cần plan capacity; tenant vượt quota gây rejection là overload đã được kiểm soát; nếu latency tenant khác tăng cùng lúc thì cần kiểm tra shared resource saturation.

## 34. Kiểm thử cô lập tenant

Test isolation phải chạy nhiều tenant đồng thời, không chỉ test một tenant riêng lẻ.

Các kịch bản:

1. Tenant A đạt concurrency cap, B vẫn acquire được phần quota của B.
2. Tenant A làm đầy queue, B vẫn được nhận theo capacity riêng.
3. Tổng tải các tenant chạm global cap, admission từ chối theo policy.
4. Tenant A gửi payload lớn, byte budget của A bị giới hạn.
5. Tenant A retry liên tục, retry budget của B không bị tiêu thụ.
6. Một dependency chung chậm, global bulkhead/circuit breaker hoạt động.
7. Tenant ID không hợp lệ hoặc chưa xác thực không tạo policy state.
8. Tenant registry đạt giới hạn không tăng memory vô hạn.
9. Quota giảm khi đang có operation active không phá lease hiện tại.
10. Autoscaling tăng replica không làm vượt global budget ngoài dự kiến.
11. Cancellation/timeout trả đúng permit và buffer.
12. Fair scheduler không để tenant nhỏ bị starvation trong thời gian dài.

Đo latency p95/p99 theo tenant class và global resource usage. Test một tenant riêng lẻ không thể phát hiện noisy neighbor.

## 35. Các lỗi thiết kế thường gặp

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Chỉ có global limit | Tenant lớn có thể chiếm toàn bộ capacity | Thêm per-tenant quota |
| Chỉ có per-tenant limit | Tổng tải vượt global capacity | Kết hợp global cap |
| Tenant ID lấy từ header không tin cậy | Bypass quota hoặc truy cập sai tenant | Lấy từ identity đã xác thực |
| Queue dùng chung không fairness | Một tenant chiếm pending slots | Per-tenant queue/quota và fair scheduler |
| Tạo pool riêng cho mọi tenant | Thread/socket/idle connection tăng theo tenant count | Shared pool với lease cap hoặc partition có giới hạn |
| Semaphore nhưng không waiter cap | Caller chờ tăng vô hạn | Bounded waiter admission |
| Count quota cho payload khác kích thước | Tenant giữ quá nhiều memory | Byte-weighted budget |
| Chỉ giới hạn request rate | Operation chậm làm in-flight tăng | Thêm concurrency và deadline |
| Local quota coi như global | Tổng quota tăng theo replica | Phân bổ theo replica hoặc distributed enforcement |
| Metric label theo mọi tenant | Cardinality explosion | Bounded cohort/top-N |
| Evict tenant state đang active | Hai gate cùng tồn tại, quota bị bypass | Retire state sau khi hết lease/waiter |
| Retry không có tenant budget | Một tenant lỗi tạo retry storm | Per-tenant và global retry budget |
| Tăng quota khi dependency bão hòa | Overload lan rộng | Kiểm tra downstream headroom trước |

## 36. Quy trình thiết kế tenant isolation

1. **Xác thực tenant identity:** lấy từ principal/claim đã xác minh.
2. **Lập bản đồ resource:** CPU, heap, direct memory, queue, thread, socket, pool và cache.
3. **Định nghĩa global budget:** capacity tối đa service được phép sử dụng.
4. **Định nghĩa tenant quota:** rate, concurrency, pending tasks và bytes in-flight.
5. **Chọn isolation level:** shared pool, partitioned pool hoặc dedicated resource.
6. **Chọn scheduler:** round robin, weighted fair hoặc deficit round robin nếu có backlog.
7. **Gắn deadline/cancellation:** không để task hết hạn tiếp tục giữ capacity.
8. **Quản lý state:** registry tenant bounded, lifecycle và eviction an toàn.
9. **Phối hợp resilience:** bulkhead, circuit breaker, retry budget và load shedding.
10. **Quan sát và kiểm thử:** metrics theo tenant class, top-N diagnostics và multi-tenant load test.

## 37. Checklist review

- [ ] Tenant identity đến từ authentication/authorization đã xác minh.
- [ ] Có cả global capacity cap và per-tenant quota.
- [ ] Rate limit, concurrency limit, queue limit và byte budget được phân biệt.
- [ ] Pending queue có capacity và maximum age.
- [ ] Scheduler không để tenant tải lớn chiếm hết worker hoặc queue.
- [ ] CPU-bound và blocking I/O có worker budget phù hợp.
- [ ] Heap/direct memory có byte/in-flight budget.
- [ ] Socket, connection và stream có global lẫn tenant cap phù hợp.
- [ ] Shared connection pool có quota borrower theo tenant.
- [ ] Cache có namespace, weight/entry limit và TTL.
- [ ] Retry có per-tenant và global budget cùng deadline.
- [ ] Timeout/cancellation cleanup đúng owner và trả permit.
- [ ] Tenant registry/breaker/cache state có cardinality hữu hạn.
- [ ] Local quota được tính theo replica; global enforcement có chủ sở hữu.
- [ ] Quota thay đổi không đóng cưỡng bức resource đang được sử dụng.
- [ ] Metrics không tạo tenant label cardinality không giới hạn.
- [ ] Có test nhiều tenant cùng tải và kiểm tra p95/p99 isolation.

Cô lập tenant cần cả giới hạn riêng và giới hạn toàn service. Per-tenant quota ngăn một tenant chiếm quá nhiều capacity; global cap bảo vệ dependency và process; bounded queue cùng scheduler công bằng giữ backlog trong ngân sách. Hãy gắn quota với tenant identity đã xác thực, tính cả bytes và thời gian giữ resource, quản lý registry có giới hạn và kiểm thử nhiều tenant đồng thời để phát hiện noisy neighbor trước khi nó ảnh hưởng tới các tenant còn lại.

