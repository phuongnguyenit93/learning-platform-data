# Admission control trước khi cấp phát tài nguyên đắt đỏ

Trong module **RUNTIME_RESOURCE_MANAGEMENT – Quản lý tài nguyên runtime**, người học quản lý CPU, heap và off-heap, thread, file, socket, connection pool và bộ đệm; kiểm soát vòng đời cấp phát, thu hồi, timeout và giới hạn tải; đồng thời theo dõi chỉ số JVM/container để xử lý nghẽn hoặc rò rỉ. Một request có thể cần cấp phát buffer lớn, mở socket, mượn connection, tạo thread/task, giải nén payload hoặc gọi downstream. Nếu ứng dụng chỉ kiểm tra capacity sau khi đã tạo các resource này, overload đã xảy ra trước khi admission control kịp từ chối.

Admission control quyết định **có nhận một công việc mới hay không trước khi công việc đó chiếm tài nguyên đắt đỏ**. Nó dựa trên cost estimate, deadline, quota và capacity hiện tại; nếu chấp nhận thì reserve capacity và chuyển ownership reservation cho operation; nếu từ chối thì trả kết quả nhanh, không để payload hoặc resource tiếp tục bị giữ. Admission control phối hợp với rate limit, concurrency limit, bounded queue, backpressure và load shedding để bảo vệ toàn pipeline.

## 1. Admission control là gì?

Admission control là cổng quyết định nhận hoặc từ chối một operation trước khi cấp phát resource chính. Quyết định có thể xét:

- Request có hợp lệ, được xác thực và được phép thực hiện không?
- Payload/cost ước lượng có nằm trong giới hạn không?
- Còn byte budget, worker slot, connection slot, file descriptor và downstream capacity không?
- Deadline còn đủ thời gian hữu ích không?
- Tenant hoặc workload class còn quota không?
- Dependency có đang unhealthy hoặc circuit breaker đang mở không?

Kết quả nên rõ ràng: accepted kèm reservation token, rejected theo reason, hoặc deferred nếu hệ thống hỗ trợ chờ có giới hạn. Không trả `accepted` trước khi reservation thực sự thành công.

### Admission control đứng trước bước cấp phát

```text
Request headers / small metadata
          |
          v
Cheap validation + authentication
          |
          v
Estimate cost + check deadline
          |
          v
Admission / reserve budgets
          |
          +---- reject / defer / shed
          |
          v
Allocate buffers, task, socket, connection
          |
          v
Execute work with bounded concurrency
          |
          v
Complete / cancel / release reservation
```

Admission gate vẫn cần một lượng resource nhỏ để parse metadata và xác thực cơ bản. Mục tiêu là tránh tạo những resource lớn hoặc giữ resource lâu trước khi biết operation có capacity hay không.

## 2. Resource đắt đỏ là gì?

Chi phí phụ thuộc workload và runtime, nhưng thường gồm:

| Resource | Chi phí khi cấp phát hoặc giữ | Ví dụ admission guard |
|---|---|---|
| Heap buffer/object graph | Heap, allocation rate, GC pressure | Max body bytes, retained-byte budget |
| Direct/off-heap buffer | Native memory, allocator arena | Direct-memory quota, max in-flight buffers |
| Thread/task | Stack/state, scheduler và executor capacity | Worker/concurrency cap, bounded task queue |
| Socket/connection | FD, kernel buffer, ephemeral port, TLS state | Connection creation rate, pool capacity |
| Database/HTTP lease | Downstream slot và thời gian giữ connection | Per-destination semaphore, acquire timeout |
| File/temp storage | File descriptor, disk bytes, inode | Max open files, temp-disk quota |
| Decompression/parse | CPU, output bytes, object count | Expanded-byte, parser-depth, CPU budget |
| Retry/hedge | Duplicate network work và resource usage | Attempt/retry budget, hedge cap |

Không phải resource nào cũng cần một pool riêng. Admission control cần bảo vệ các điểm nghẽn thực tế, đặc biệt những resource có giới hạn bên ngoài JVM như database connections, sockets, broker sessions và disk.

## 3. Phân biệt admission control với các cơ chế gần nó

| Cơ chế | Câu hỏi chính | Giới hạn |
|---|---|---|
| Rate limiting | Trong một khoảng thời gian nhận bao nhiêu request? | Requests/second hoặc tokens/time |
| Concurrency limiting | Có bao nhiêu operation được chạy cùng lúc? | Active operations/leases |
| Queue bounding | Có bao nhiêu operation được phép chờ? | Queue items/bytes |
| Admission control | Operation này có được nhận với cost hiện tại không? | Một hoặc nhiều resource budgets |
| Backpressure | Làm sao báo upstream giảm tốc? | Demand/flow rate |
| Load shedding | Khi quá tải, bỏ workload nào trước? | Policy ưu tiên và overload state |
| Circuit breaker | Có nên gọi dependency đang lỗi không? | Dependency health/failure window |

Chúng bổ sung cho nhau. Rate limit bảo vệ khỏi burst request, concurrency limit bảo vệ số operation đang hoạt động, queue cap giới hạn backlog, còn admission control kết hợp các tín hiệu này với cost và resource budget trước khi cấp phát.

## 4. Thiết kế pipeline admission theo nhiều lớp

Một request có thể qua các lớp theo thứ tự:

1. **Ingress guard:** giới hạn connection/request rate và header size ở gateway/server.
2. **Cheap validation:** kiểm tra method, route, content type, declared length và format metadata.
3. **Identity and policy:** xác thực, authorization và tenant quota.
4. **Cost estimation:** ước lượng bytes, CPU, số downstream calls, file hoặc connection cần dùng.
5. **Deadline check:** xác minh thời gian còn lại đủ cho queue, execution và response.
6. **Capacity reservation:** reserve count/bytes/concurrency cho operation.
7. **Resource acquisition:** chỉ sau khi accepted mới tạo buffer lớn, mở file, lấy connection hoặc submit task.
8. **Execution and cleanup:** theo dõi deadline/cancellation và release reservation khi ownership kết thúc.

Thứ tự có thể thay đổi theo security contract. Ví dụ, một rate limit rất nhẹ theo IP có thể chạy trước authentication để bảo vệ chính endpoint xác thực; tenant quota chỉ áp dụng sau khi biết identity. Không gọi remote dependency đắt tiền chỉ để quyết định có đủ capacity gọi remote dependency khác hay không.

## 5. Cheap validation trước khi cấp phát

Trước khi đọc toàn bộ body hoặc tạo object graph, chỉ parse phần cần thiết:

- HTTP method, route, content type và content encoding.
- Header length/format và declared content length nếu có.
- Tenant identity, authentication state và permission.
- Idempotency key hoặc operation type.
- Deadline/timeout metadata và giới hạn tối đa được phép.
- Các field nhỏ dùng để ước lượng cost.

`Content-Length` là hint, không phải bằng chứng về kích thước body thực tế. Request có thể dùng chunked transfer, HTTP/2 framing hoặc header không đáng tin. Vẫn phải đếm byte thực tế khi stream đọc và dừng nếu vượt cap.

Không parse JSON/XML lớn hoặc giải nén payload trước khi reserve budget cho expanded bytes, parser complexity và concurrency. Nếu cần đọc một phần body để xác định cost, giới hạn prefix bytes và thời gian đọc phần đó.

## 6. Xác thực và quota theo identity

Admission cần biết request nào đang tiêu thụ capacity. Các chiều quota có thể gồm:

- Global service quota để bảo vệ toàn process/fleet.
- Per-tenant quota để một tenant không chiếm hết capacity.
- Per-user hoặc API-key quota khi contract yêu cầu.
- Per-route/workload quota vì endpoint có cost khác nhau.
- Per-destination quota cho database, cache, broker hoặc HTTP service.

Không dùng IP làm identity duy nhất khi nhiều người dùng đi qua NAT hoặc proxy. Với request chưa xác thực, áp dụng một ingress limit nhẹ theo IP/network identity để bảo vệ parser/authentication; sau xác thực, chuyển sang quota theo principal/tenant.

Quota không thay thế authorization. Request hợp lệ về quota vẫn phải được kiểm tra quyền trước khi thực hiện operation.

## 7. Ước lượng cost của operation

Admission control cần cost estimate đủ bảo thủ để tránh nhận việc vượt budget. Cost có thể là vector thay vì một con số:

\[
cost(request) = (heapBytes, directBytes, cpuUnits, workerSlots, connectionSlots, fileSlots)
\]

Ví dụ:

| Operation | Cost cần ước lượng |
|---|---|
| GET metadata nhỏ | Một request slot, ít CPU, ít bytes |
| Upload file | Raw bytes, expanded bytes, temp disk, file handle |
| Image resize | Input bytes, decoded pixels, CPU, worker slot |
| Report export | Query concurrency, output bytes, disk, deadline |
| Fan-out API | Số downstream calls, connection/stream slots, response buffers |

Cost estimate không cần chính xác tuyệt đối nhưng phải có max bound và được hiệu chỉnh bằng telemetry. Với dữ liệu không tin cậy, dùng giới hạn bảo thủ và đếm thực tế trong lúc stream.

### Static cost và dynamic cost

- Static cost có thể biết từ route, operation type hoặc declared size.
- Dynamic cost chỉ biết sau khi đọc/parse một phần dữ liệu hoặc nhận phản hồi downstream.
- Khi dynamic cost tăng, operation cần reserve thêm trước khi cấp phát thêm resource; nếu không reserve được thì dừng hoặc chuyển sang chế độ bounded streaming.

Không dựa vào estimate thấp rồi để operation tiếp tục allocate vô hạn. Estimate là điểm bắt đầu; hard limit tại từng stage mới là hàng rào cuối.

## 8. Per-request limit và aggregate limit

Per-request limit ngăn một operation đơn lẻ tiêu thụ quá nhiều resource. Aggregate limit ngăn nhiều operation hợp lệ cùng lúc làm cạn tài nguyên.

Ví dụ mỗi upload được phép tối đa 64 MiB expanded bytes. Nếu 100 upload đồng thời cùng đạt cap, service có thể cần hơn 6 GiB chỉ cho expanded payload. Cần đồng thời:

- Max bytes cho một request.
- Max concurrent uploads.
- Aggregate in-flight expanded bytes.
- Per-tenant upload quota.
- Temp disk quota và max open files.
- Deadline và idle-read timeout.

Không nhân per-request cap với concurrency tối đa mà không kiểm tra headroom heap/container. Tính cả buffer copy, parsed object graph, active work và memory nền.

## 9. Reserve capacity trước khi cấp phát

Quy trình reserve nên có ownership rõ:

1. Tính cost estimate.
2. Thử reserve tất cả budget bắt buộc.
3. Nếu bất kỳ budget nào không đủ, rollback các reservation đã lấy và reject/defer.
4. Nếu thành công, trả về một admission token.
5. Chuyển token cùng operation/task qua các layer.
6. Release token khi resource không còn được giữ, kể cả error, timeout, cancellation hoặc rejection.

Không chỉ đọc metric `usedBytes` rồi so sánh với limit, sau đó mới tăng counter. Hai request đồng thời có thể cùng thấy capacity còn trống và cùng allocate vượt giới hạn. Check và reserve phải là một thao tác nguyên tử.

## 10. Byte budget với reservation token

Ví dụ budget đơn giản, dùng synchronized để check-and-reserve nguyên tử và token có thể close idempotent:

```java
import java.util.concurrent.atomic.AtomicBoolean;

final class ByteBudget {
    private final long limit;
    private long used;

    ByteBudget(long limit) {
        if (limit <= 0) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    synchronized Reservation tryReserve(long bytes) {
        if (bytes <= 0) throw new IllegalArgumentException("bytes must be positive");
        if (bytes > limit - used) return null;
        used += bytes;
        return new Reservation(this, bytes);
    }

    private synchronized void release(long bytes) {
        if (bytes > used) throw new IllegalStateException("budget underflow");
        used -= bytes;
    }

    static final class Reservation implements AutoCloseable {
        private final ByteBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Reservation(ByteBudget owner, long bytes) {
            this.owner = owner;
            this.bytes = bytes;
        }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) owner.release(bytes);
        }
    }
}
```

`tryReserve()` trả `null` khi budget không còn đủ. Token đại diện cho phần capacity đã giữ; owner đóng token đúng một lần khi payload/resource không còn được giữ. Kiểm tra `bytes > limit - used` tránh phép cộng `used + bytes` bị overflow. Đây là budget trong một process; không tự giới hạn tổng của nhiều replica.

### Resize reservation khi đọc streaming

Nếu kích thước thực tế lớn hơn estimate, reserve phần tăng thêm trước khi đọc/allocate chunk tiếp theo. Nếu reserve thất bại, dừng stream và cleanup. Không cập nhật counter sau khi đã cấp phát chunk lớn mà không có capacity.

## 11. Atomic admission cho nhiều loại resource

Một operation có thể cần đồng thời byte budget, worker slot và connection slot. Nếu reserve từng loại riêng, cần rollback khi một bước sau thất bại.

```text
estimate cost
    |
    v
reserve byte budget
    | failure -> reject
    v
reserve worker permit
    | failure -> release bytes -> reject
    v
reserve destination permit
    | failure -> release worker + bytes -> reject
    v
return composite admission token
```

Giữ thứ tự acquire nhất quán giữa các caller để giảm deadlock risk. Nếu nhiều budget có lock riêng, không giữ lock qua network call hoặc resource creation. Với yêu cầu atomic mạnh trên nhiều budget, dùng một coordinator/lock quản lý quyết định hoặc một reservation object có rollback đầy đủ; không giả vờ các lần reserve rời rạc là transaction nguyên tử.

Ví dụ pseudo-code:

```java
AdmissionToken tryAdmit(Cost cost) {
    ByteBudget.Reservation bytes = byteBudget.tryReserve(cost.heapBytes());
    if (bytes == null) return null;

    if (!workerSlots.tryAcquire()) {
        bytes.close();
        return null;
    }

    if (!destinationSlots.tryAcquire()) {
        workerSlots.release();
        bytes.close();
        return null;
    }

    return new AdmissionToken(bytes, workerSlots, destinationSlots);
}
```

Đây là pseudocode; `AdmissionToken.close()` phải release destination permit, worker permit và byte reservation đúng một lần. Nếu submit task bị reject, caller đóng token. Khi task chạy, token ownership chuyển cho worker và được đóng trong `finally` sau khi operation thực sự kết thúc.

### Resource acquisition thất bại sau khi đã accepted

Reservation chỉ bảo đảm capacity đã được giữ, không bảo đảm socket/connection/file sẽ tạo thành công. Nếu bước acquire sau admission thất bại, đóng admission token và cleanup mọi resource đã tạo trước đó. Không giữ worker slot hoặc byte quota trong lúc retry chờ backoff; nếu retry cần capacity mới, kiểm tra deadline và reserve lại theo policy. Không giữ một connection lease khi operation chỉ đang chờ retry.

## 12. Concurrency limit bằng semaphore

Semaphore giới hạn số operation đang giữ một resource class:

```java
import java.util.concurrent.Semaphore;

final class DestinationGate {
    private final Semaphore permits;

    DestinationGate(int maxConcurrent) {
        if (maxConcurrent <= 0) throw new IllegalArgumentException();
        permits = new Semaphore(maxConcurrent);
    }

    boolean tryEnter() {
        return permits.tryAcquire();
    }

    void leave() {
        permits.release();
    }
}
```

Dùng `tryAcquire()` để quyết định nhanh và trả overload nếu hết permit; hoặc dùng timeout có giới hạn nếu chờ là một phần contract. Không block event loop hoặc request thread không được phép block. Permit phải được giữ cho tới khi operation kết thúc thật, không release chỉ vì caller ngừng chờ.

Chỉ gọi `leave()` nếu operation đã acquire permit. Trong code production, bọc permit trong token `AutoCloseable` hoặc giữ cờ ownership để tránh release khi chưa acquire hay release hai lần.

Với destination khác nhau, dùng gate riêng theo dependency. Một gate global có thể khiến một dependency chậm chiếm hết permit và chặn các dependency khỏe.

## 13. Rate limit bằng token bucket

Token bucket giới hạn tốc độ nhận operation mới:

- Bucket có capacity `B` token.
- Token được refill theo rate `R` token/giây.
- Mỗi request tiêu thụ một hoặc nhiều token theo cost.
- Nếu không đủ token, reject hoặc chờ trong một giới hạn rõ ràng.

Bucket cho phép burst tối đa gần `B`, nhưng rate dài hạn bị giới hạn bởi `R`. Với operation có cost khác nhau, dùng weighted token: upload lớn hoặc report nặng tiêu thụ nhiều token hơn GET nhỏ.

Token bucket trong JVM chỉ giới hạn process đó. Nếu có `N` replica, tổng rate có thể xấp xỉ `N × R`; cần chia quota theo replica hoặc dùng global limiter/gateway/dependency enforcement khi cần fleet-wide cap.

## 14. Rate, concurrency và queue giải quyết các vấn đề khác nhau

Ví dụ dependency xử lý được 100 operation/giây nhưng mỗi operation mất 2 giây. Nếu nhận 100/giây ổn định, số operation active trung bình có thể gần 200 theo Little's Law. Rate limit 100/giây không ngăn concurrency tăng khi latency tăng.

Ngược lại, concurrency cap 50 có thể bảo vệ số operation active nhưng nếu request đến nhanh, queue không giới hạn vẫn tích lũy. Vì vậy thường cần:

- Rate cap để điều tiết burst/arrival rate.
- Concurrency cap để bảo vệ active resource.
- Queue cap để giới hạn waiting work.
- Byte budget để giới hạn payload/object retained.
- Deadline để loại work đã hết giá trị.

## 15. Admission theo deadline

Không nhận operation chỉ vì còn capacity nếu deadline đã quá ngắn để hoàn thành. Admission nên kiểm tra:

- Thời gian queue/acquire dự kiến.
- Thời gian xử lý tối thiểu hữu ích.
- Downstream latency budget.
- Retry/response/cleanup reserve.

Nếu `remainingDeadline <= estimatedQueueWait + minimumUsefulExecution + responseReserve`, nên reject/defer sớm. Sau khi accepted, mỗi hop tiếp tục dùng deadline còn lại; không reset timeout ở từng layer.

Deadline do caller gửi phải được validate và clamp theo maximum service budget. Dùng monotonic clock trong process; không truyền `System.nanoTime()` qua network. Khi operation hết hạn, cancel work và chỉ release resource khi consumer đã dừng thật sự.

## 16. Tenant fairness và noisy-neighbor protection

Global budget bảo vệ service nhưng không bảo đảm công bằng. Một tenant gửi nhiều request lớn có thể chiếm hết byte budget và worker slots.

Áp dụng:

- Per-tenant request rate và concurrency.
- Per-tenant in-flight bytes.
- Per-tenant maximum payload/cost.
- Reserved capacity cho critical tenant/workload nếu hợp đồng yêu cầu.
- Weighted fair scheduling hoặc queue class riêng có giới hạn.
- Aging để task ưu tiên thấp không bị starvation kéo dài.

Không tạo một queue/limiter vô hạn cho mỗi tenant. Số lượng tenant lớn cũng là resource; dùng shared accounting với key eviction có kiểm soát hoặc hệ thống quota tập trung.

## 17. Priority và workload classes

Chia workload theo cost/criticality giúp load shedding có trật tự:

| Class | Ví dụ | Hành vi khi gần overload |
|---|---|---|
| Critical synchronous | Xác nhận giao dịch, thao tác người dùng cốt lõi | Giữ headroom; reject có kiểm soát nếu hết capacity |
| Normal synchronous | Đọc/ghi API thông thường | Áp quota và deadline chuẩn |
| Bulk/background | Export, batch, reindex, thumbnail | Giới hạn concurrency thấp, defer khi cần |
| Best effort | Refresh cache, prefetch, speculative work | Drop/coalesce trước khi ảnh hưởng request chính |

Priority phải có policy rõ và không để critical work vượt mọi hard limit. Dành headroom cho critical traffic nhưng vẫn bảo vệ CPU, heap và dependency khỏi một workload không kiểm soát.

## 18. Load shedding và phản hồi overload

Khi capacity không còn, có thể từ chối sớm thay vì nhận request rồi để nó timeout muộn:

- HTTP 429 thường phù hợp với quota/rate limit theo client hoặc tenant.
- HTTP 503 thường phù hợp khi service tạm thời không có capacity.
- HTTP 413 phù hợp khi payload vượt giới hạn kích thước.
- RPC status tương ứng cần theo API contract; không ánh xạ mọi lỗi admission thành một status chung.

`Retry-After` chỉ nên gửi khi có thể ước lượng thời điểm thử lại an toàn. Không khuyến khích caller retry ngay; tài liệu API nên yêu cầu exponential backoff và jitter. Tránh trả chi tiết nội bộ như pool size, heap usage hoặc dependency credentials.

### Reject nhanh cũng là một kết quả có giá trị

Reject sớm giải phóng caller khỏi việc chờ vô ích và giữ capacity cho request có khả năng hoàn thành. Nhưng rejection phải quan sát được bằng metric và có semantics rõ: client có thể retry, phải giảm payload, hay cần chuyển sang async workflow.

## 19. Backpressure từ downstream về upstream

Nếu consumer không theo kịp producer, cần truyền tín hiệu giảm tốc:

- HTTP ingress: stop reading body, giới hạn concurrent request hoặc trả 429/503.
- Reactive Streams: chỉ request thêm phần tử khi có downstream demand.
- Message broker: giảm prefetch, pause partition/consumer hoặc giảm số in-flight message.
- Executor: `offer()` vào bounded queue và reject khi đầy.
- Upload streaming: dừng đọc khi không reserve được byte budget.

Backpressure hiệu quả khi được truyền sớm. Nếu gateway đã buffer toàn bộ body rồi mới báo service hết capacity, memory cost đã phát sinh ở gateway.

Không block event loop khi chờ capacity. Dùng async admission, bounded wait hoặc reject. Chỉ block trên worker thread được thiết kế cho blocking operation.

## 20. Resource pools và downstream admission

Trước khi mở socket hoặc lấy connection, kiểm tra capacity theo destination:

- Pool active/idle/pending và acquisition wait.
- Số connection/stream tối đa phía server.
- Connection creation rate và handshake concurrency.
- Timeout/deadline còn lại.
- Circuit breaker state và dependency error rate.

Không tạo một client/connection mới cho mỗi request nếu thư viện được thiết kế để tái sử dụng client. Admission token có thể giữ destination permit cho tới khi request hoàn tất; connection lease chỉ được lấy sau khi operation được accepted.

Với HTTP/2/gRPC, một TCP connection có thể multiplex nhiều stream; giới hạn stream concurrency và connection count là hai budget khác nhau. Với client broker, lifecycle thường là client dùng chung và library quản lý connection nội bộ; tuân theo contract của thư viện.

## 21. CPU admission và container CPU throttling

CPU-bound work cần admission theo số worker/CPU capacity. Tạo nhiều task hơn số core không làm throughput tăng vô hạn; nó có thể tăng context switching, queue wait và GC.

Xem xét:

- CPU utilization và container CPU throttling.
- Worker utilization và runnable queue.
- Task service time và CPU time.
- GC pause/allocation rate.
- Số core quota thực tế của container, không chỉ host core count.

Không chỉ dựa vào CPU percentage tức thời: CPU thấp có thể do thread đang chờ I/O hoặc connection pool, trong khi queue vẫn tăng. Kết hợp CPU với queue age, downstream latency và active resource count.

## 22. Admission thích ứng theo tín hiệu tải

Admission policy có thể giảm capacity khi hệ thống tiến gần saturation:

- Giảm concurrency khi p95/p99 downstream tăng.
- Giảm upload/parse admission khi heap headroom hoặc GC pressure xấu.
- Giảm connection creation khi handshake latency/error tăng.
- Dừng background work khi request queue/latency vượt ngưỡng.
- Khôi phục dần sau cooldown khi metrics ổn định.

Controller cần hysteresis, smoothing và min/max bound để tránh bật/tắt liên tục. Không điều chỉnh permit count quá nhanh theo một sample nhiễu. Giữ hard safety limit cố định ngay cả khi adaptive controller bị lỗi.

### Tránh feedback loop với autoscaling

Autoscaler có thể tạo thêm replica khi CPU/queue tăng. Mỗi replica mới lại warm-up pool, tạo connection và tăng downstream load. Admission budget phải tính aggregate fleet, rollout surge và autoscaling maximum; không giả định mỗi replica có thể tự sử dụng toàn bộ quota dependency.

## 23. Distributed admission và fleet-wide quotas

Per-process limit dễ triển khai nhưng aggregate capacity tăng theo replica count. Ví dụ 20 replica mỗi replica cho phép 10 connection create đồng thời có thể tạo tới 200 connection attempts toàn fleet.

Chiến lược fleet-wide:

- Chia quota dependency thành per-instance share dựa trên replica count và headroom.
- Dùng gateway/proxy hoặc dependency-side quota nếu có.
- Dùng distributed token bucket/coordinator khi cần quota gần chính xác.
- Điều chỉnh quota theo số replica khi autoscaling/deploy.
- Dùng deployment pacing và startup jitter để phân tán warm-up.

Distributed limiter là dependency mới: cần timeout, fallback policy, observability và behavior khi limiter unavailable. Fail-open có thể gây overload; fail-closed có thể làm service ngừng nhận traffic. Quyết định theo mức criticality và giới hạn local fallback.

## 24. Admission khi kích thước request chưa biết

Không phải request nào cũng khai báo chính xác cost. Với streaming body hoặc archive, dùng progressive admission:

1. Reserve một mức tối thiểu trước khi bắt đầu đọc.
2. Đếm bytes thực tế theo chunk.
3. Trước khi nhận chunk tiếp theo, reserve phần byte tăng thêm.
4. Nếu không reserve được, pause upstream hoặc reject và close stream.
5. Sau decompression/decoding, áp expanded/decoded budget riêng.
6. Khi parser tạo object hoặc output file, áp count/disk budget tương ứng.

Không dùng một reservation cho compressed input rồi mặc định đã cover expanded output. Mỗi representation có budget riêng; nếu buffer nhiều stage cùng tồn tại, tính cả phần retained đồng thời.

## 25. Idempotency và duplicate admission

Caller có thể retry khi response admission bị mất trên đường truyền. Nếu operation đã được accepted nhưng caller không nhận được response, request gửi lại có thể tạo duplicate work.

Với operation có side effect:

- Dùng idempotency key hoặc operation ID.
- Lưu trạng thái accepted/running/completed theo contract.
- Duplicate request trả về trạng thái hiện có hoặc join cùng operation, không reserve capacity lần nữa.
- Expire idempotency record theo retention policy có giới hạn.
- Không dùng key do client gửi mà thiếu scope/tenant binding.

Idempotency record cũng tiêu thụ storage; đặt TTL, cardinality và byte quota. Admission phải xác định duplicate trước khi reserve resource lớn nếu có thể.

## 26. Circuit breaker kết hợp admission

Circuit breaker bảo vệ một dependency đang lỗi; admission control bảo vệ capacity tổng thể. Trước khi lấy connection/submit request:

1. Kiểm tra deadline và local capacity.
2. Kiểm tra destination breaker state.
3. Nếu breaker open, fail fast hoặc defer theo contract.
4. Nếu half-open, chỉ cấp số probe nhỏ.
5. Reserve destination concurrency/rate permit.
6. Thực hiện call và cập nhật breaker theo kết quả.

Không để mọi replica đồng loạt chuyển half-open và gửi probe. Probe cũng cần rate/concurrency budget. Circuit breaker không thay thế connection pool limit hoặc global admission cap.

## 27. Cancellation và cleanup sau khi accepted

Accepted operation phải có owner cho mọi reservation/resource:

- Byte reservation release khi payload không còn được giữ.
- Worker permit release khi task thực sự kết thúc.
- Connection lease return/evict sau khi downstream call dừng.
- Socket/file/temp resource đóng theo lifecycle.
- Timer/future/callback cleanup khi complete/cancel.
- Task bị reject sau reserve phải rollback ngay.

Timeout/cancel request không đồng nghĩa operation đã dừng. Không release permit hoặc buffer trong khi worker vẫn dùng. Với async task, reservation token phải được chuyển cùng task; nếu executor từ chối hoặc shutdown loại task khỏi queue, cleanup path phải release token cho task chưa chạy.

## 28. Observability cho admission control

Theo dõi decision và resource budget theo route, workload class, tenant tier và destination; tránh label có cardinality vô hạn như raw user ID hoặc full URL.

| Metric | Ý nghĩa |
|---|---|
| Admission accepted/rejected | Tỷ lệ quyết định theo reason |
| Rejection reason | Rate, bytes, concurrency, deadline, breaker, tenant quota |
| Resource budget used/limit | Byte, worker, socket, connection, file slots |
| Reservation age | Reservation bị giữ lâu bất thường |
| Active/queued operations | Work đang chạy và đang chờ |
| Estimated vs actual cost | Độ chính xác của cost model |
| Queue wait and oldest age | Áp lực backlog |
| Pool acquire wait/pending | Thiếu connection/stream slot |
| CPU, heap, GC, RSS/direct memory | Headroom runtime |
| Downstream latency/error | Capacity và sức khỏe dependency |
| Cancellation/release failures | Cleanup và ownership bất thường |

### Cảnh báo hữu ích

- Rejection tăng liên tục cùng queue age hoặc p99 latency tăng.
- Byte budget gần đầy dù queue count thấp.
- Reservation age cao hoặc used budget không giảm sau completion.
- Admission accepted cao nhưng downstream timeout/retry tăng.
- CPU throttling/GC pressure tăng cùng active concurrency.
- Connection pool pending tăng hoặc file descriptor gần giới hạn.
- Một tenant chiếm tỷ lệ lớn global budget.
- Adaptive controller dao động liên tục hoặc distributed limiter unavailable.

## 29. Quy trình điều tra khi admission từ chối nhiều request

1. Xác định rejection reason và workload class bị ảnh hưởng.
2. Xem budget nào chạm giới hạn: bytes, workers, connections, files, CPU hoặc deadline.
3. So sánh accepted/rejected với queue wait, active work và downstream throughput.
4. Kiểm tra reservation age và release path để tìm quota leak.
5. Xem per-tenant fairness và request cost distribution.
6. Kiểm tra autoscaling/rollout có làm aggregate connection creation tăng không.
7. Phân biệt dependency saturation với local admission cap quá thấp.
8. Nếu tăng cap, tính headroom heap/container và downstream max connections trước.
9. Load test ở burst, steady-state và dependency-degraded scenarios.
10. Chỉ điều chỉnh một nhóm budget mỗi lần và quan sát latency/error/resource usage.

Không tăng giới hạn chỉ để làm rejection biến mất. Admission có thể đang bảo vệ một dependency hoặc container đã chạm capacity; cần xác định bottleneck và throughput bền vững trước khi thay đổi.

## 30. Kiểm thử admission và overload

Test nên bao gồm:

1. Request nhỏ và lớn ở ngay dưới/trên per-request cap.
2. Nhiều request hợp lệ cùng reserve để xác minh không vượt aggregate budget.
3. Hai caller cạnh tranh permit ở thời điểm gần nhau để kiểm tra atomicity.
4. Multi-resource reserve thất bại ở từng bước và xác minh rollback.
5. Executor reject/shutdown sau khi reservation đã cấp.
6. Timeout/cancellation trong lúc operation đang dùng resource.
7. Client retry duplicate request với cùng idempotency key.
8. Tenant lớn gửi burst trong khi tenant nhỏ cần capacity.
9. Downstream chậm, 429/503, circuit open và half-open probes.
10. Autoscaling tăng/giảm replica và fleet-wide quota.
11. Body chunked hoặc declared length sai; stream dừng khi byte budget đầy.
12. CPU throttling, GC pressure, direct memory và FD headroom thấp.
13. Adaptive controller nhận metric nhiễu hoặc metric bị mất.
14. Distributed limiter timeout/unavailable và fallback behavior.

Đo accepted/rejected, throughput, p95/p99, memory peak, active concurrency, queue age, pool wait và cleanup. Xác minh reservation count/bytes trở về baseline sau success, error, reject, timeout, cancellation và shutdown.

## 31. Ví dụ tổng hợp: API xử lý upload và gọi downstream

Một endpoint nhận file, giải nén, parse metadata rồi gửi kết quả tới object storage và một service indexing. Thiết kế admission có thể:

1. Gateway giới hạn request rate, header và raw body maximum.
2. Service xác thực principal và kiểm tra tenant upload quota bằng metadata nhỏ.
3. Ước lượng cost theo declared size nhưng coi đây là hint; tạo raw-byte streaming guard.
4. Reserve expanded-byte budget, parser worker slot và temp-disk quota trước khi giải nén.
5. Đọc/decompress theo chunk; reserve thêm trước mỗi chunk và dừng khi vượt limit.
6. Khi parse xong, release phần byte reservation không còn giữ; giữ worker slot cho tới khi processing hoàn tất.
7. Trước object storage/indexing call, reserve destination concurrency và kiểm tra deadline/circuit breaker.
8. Nếu downstream capacity hết, backpressure hoặc defer durable job có quota; không giữ connection lease trong lúc chờ.
9. Khi bất kỳ bước nào thất bại/cancel, đóng stream, xóa temp file và release token đúng owner.
10. Theo dõi expanded bytes, parser duration, admission reason, storage pool wait, indexing latency và tenant usage.

Endpoint chỉ trả accepted khi tất cả capacity bắt buộc đã được reserve hoặc operation đã được ghi vào durable workflow theo contract. Nếu chỉ một downstream phụ trợ best-effort bị quá tải, policy có thể cho phép tiếp tục với partial state; điều này phải được định nghĩa rõ và không được giữ resource vô hạn.

## 32. Checklist review

Khi review admission control, hãy kiểm tra:

1. Quyết định admission diễn ra trước buffer lớn, socket, connection lease, task và parser allocation chưa?
2. Có cheap validation/authentication trước các thao tác đắt đỏ không?
3. Cost estimate có bao gồm heap, direct memory, CPU, worker, connection, file và downstream work không?
4. Có per-request cap lẫn aggregate cap không?
5. Count, byte, rate, concurrency và queue limits có được phân biệt không?
6. Check-and-reserve có atomic; multi-resource failure có rollback không?
7. Reservation token có owner và release đúng một lần ở mọi đường success/error/reject/cancel/shutdown không?
8. Dynamic cost có thể reserve thêm trước khi allocate thêm không?
9. Deadline và queue/pool wait có được tính trước khi accept không?
10. Có per-tenant quota, fairness và workload priority không?
11. Overload response có semantics rõ và retry guidance an toàn không?
12. Backpressure có truyền về upstream trước khi payload bị buffer toàn bộ không?
13. Destination pool, circuit breaker và fleet-wide quota có phối hợp không?
14. Adaptive admission có hysteresis và hard safety bound không?
15. Metrics có accepted/rejected reason, budget usage, reservation age và cleanup failure không?
16. Test có xác minh atomicity, rollback, cancellation và overload behavior không?

## 33. Những điểm cần ghi nhớ

- Admission control quyết định có nhận operation trước khi cấp phát resource đắt đỏ.
- Đặt gate sau các bước cheap validation cần thiết nhưng trước buffer lớn, task, socket, connection lease và xử lý CPU nặng.
- Cost thường là vector: heap/direct bytes, CPU, worker, connection, file và downstream capacity.
- Per-request cap không thay thế aggregate cap; nhiều request hợp lệ vẫn có thể làm cạn tài nguyên.
- Check-and-reserve phải nguyên tử để tránh race; multi-resource reservation cần rollback khi một bước thất bại.
- Reservation token phải theo operation ownership và release đúng một lần sau completion/cancel/reject.
- Rate limit, concurrency limit, queue cap, byte budget và deadline giải quyết các vấn đề khác nhau.
- Dùng tenant quota/fairness để tránh noisy neighbor; dùng workload class để shed best-effort trước critical work.
- Reject/backpressure sớm tốt hơn nhận payload rồi để timeout muộn.
- Per-process limit nhân theo replica count; dependency quan trọng có thể cần fleet-wide quota.
- Circuit breaker bảo vệ dependency lỗi nhưng không thay thế admission/resource cap.
- Theo dõi admission reason, budget usage, reservation age, queue/pool wait, CPU/heap/FD và downstream health.

Admission control có hiệu quả khi quyết định được đưa ra trước allocation, dựa trên cost và capacity thật, rồi giữ reservation trong suốt ownership của operation. Kết hợp rate/concurrency/byte budgets, deadline, fairness và backpressure giúp service hấp thụ burst có giới hạn, từ chối công việc không thể hoàn thành và bảo vệ CPU, heap, socket, connection pool cùng các dependency downstream.
