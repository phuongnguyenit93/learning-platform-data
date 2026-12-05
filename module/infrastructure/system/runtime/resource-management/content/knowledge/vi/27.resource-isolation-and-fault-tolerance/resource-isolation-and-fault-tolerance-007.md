# Fallback có ngân sách CPU, bộ nhớ và thời gian

## 1. Fallback là một đường xử lý khác, cũng tiêu thụ tài nguyên

Fallback là hành vi thay thế khi operation chính không thể hoàn thành. Ví dụ service có thể trả dữ liệu cache cũ, response rút gọn, kết quả mặc định đã được nghiệp vụ cho phép hoặc chuyển sang một nguồn dự phòng. Fallback giúp một phần chức năng tiếp tục hoạt động khi dependency lỗi hoặc quá tải.

Nhưng fallback không miễn phí. Nó có thể thực hiện thêm phép tính, đọc cache, gọi dịch vụ khác, tạo response mới, giữ buffer và chiếm worker. Khi dependency chính đang lỗi, số request cần fallback thường tăng cùng lúc. Nếu fallback không có giới hạn, nó có thể tạo ra đợt tải thứ hai và làm cạn chính CPU, heap hoặc thread mà service cần để phục hồi.

Một fallback an toàn phải có ngân sách riêng cho:

- **CPU/work:** giới hạn độ phức tạp, số item, số phép tính hoặc concurrency được phép.
- **Memory:** giới hạn payload, buffer, object được tạo và tổng fallback đang hoạt động.
- **Time:** giới hạn thời gian chờ, thời gian thực thi và phần deadline còn lại.

Các ngân sách này cần được áp dụng ở cấp request và tổng thể service. Giới hạn riêng từng request vẫn có thể vượt capacity nếu hàng nghìn request cùng fallback.

## 2. Fallback phải có điều kiện nghiệp vụ rõ ràng

Không phải mọi lỗi đều phù hợp với fallback. Trước khi chọn phương án thay thế, hãy phân loại nguyên nhân:

| Tình huống | Fallback thường phù hợp? | Hướng xử lý |
|---|---|---|
| Timeout hoặc lỗi tạm thời của dependency đọc dữ liệu | Có thể | Trả cache cũ trong freshness window hoặc response rút gọn |
| Circuit breaker đang open | Có thể | Bỏ qua lời gọi chính và dùng fallback đã được giới hạn |
| Rate limit/quota | Có thể | Trả kết quả suy giảm hoặc từ chối nhanh; tránh gọi một dependency tương đương đang quá tải |
| Cache miss và source of truth không truy cập được | Tùy nghiệp vụ | Trả unavailable nếu không có dữ liệu thay thế hợp lệ |
| Validation/input error | Thường không | Trả lỗi đầu vào; fallback không sửa được request sai |
| Authentication/authorization failure | Không được bỏ qua kiểm tra | Fail closed, không trả dữ liệu mặc định có thể tiết lộ thông tin |
| Caller đã cancel hoặc deadline đã hết | Không | Dừng công việc và cleanup |
| Giao dịch có side effect với kết quả không rõ | Không retry/fallback mù | Dùng idempotency, truy vấn trạng thái hoặc reconciliation |

Fallback phải bảo toàn semantics. Ví dụ trả giá trị mặc định `0` cho một phép tính tài chính có thể bị hiểu là số liệu thật; trả tồn kho cũ có thể dẫn tới bán vượt số lượng; bỏ qua authorization có thể làm lộ dữ liệu. Khi không có phương án thay thế an toàn, trả lỗi rõ ràng tốt hơn tạo ra kết quả giả.

## 3. Phân biệt fallback, retry và failover

- **Retry:** thực hiện lại cùng operation sau lỗi, thường với backoff và retry budget.
- **Fallback:** trả kết quả hoặc hành vi thay thế khi operation chính không thể hoàn thành.
- **Failover:** chuyển sang instance/replica/region khác của cùng capability.
- **Degraded response:** giảm độ chi tiết hoặc freshness nhưng vẫn đáp ứng một phần nghiệp vụ.
- **Fail fast:** từ chối sớm khi không còn capacity hoặc không thể bảo đảm tính đúng đắn.

Failover có thể chỉ là một dạng fallback, nhưng gọi replica khác vẫn tiêu thụ network, connection và capacity của replica đó. Không xem failover là miễn phí hoặc mặc định an toàn khi các replica cùng phụ thuộc một database hay network path.

Không nối chuỗi retry rồi fallback rồi retry một lần nữa mà không có budget tổng. Mỗi attempt, queue wait, fallback computation và cleanup đều tiêu thụ deadline và resource.

## 4. Ngân sách tổng và ngân sách fallback

Một request có deadline và resource budget tổng. Primary path tiêu thụ một phần; fallback chỉ được dùng phần còn lại. Có thể mô hình hóa:

\[
T_{fallback} \le T_{remaining} - T_{cleanupReserve}
\]

\[
M_{fallback} \le M_{requestRemaining}
\]

\[
W_{fallback} \le W_{requestRemaining}
\]

Trong đó:

- `T_remaining`: thời gian còn lại trước deadline tổng.
- `T_cleanupReserve`: phần thời gian dự phòng để đóng resource, trả lease và hoàn tất response.
- `M_requestRemaining`: ngân sách memory còn lại của request hoặc operation.
- `W_requestRemaining`: ngân sách work còn lại, biểu diễn bằng đơn vị công việc/concurrency được phép.

Ngoài budget per-request, service cần giới hạn tổng fallback in-flight, tổng byte và tốc độ fallback. Nếu chỉ có per-request limit, số lượng request đồng thời vẫn có thể nhân ngân sách lên nhiều lần.

Một request không nên được cấp lại budget đầy đủ khi chuyển từ primary sang fallback. Fallback tiếp tục dùng deadline và quota của cùng operation.

## 5. Ngân sách CPU: giới hạn công việc thay vì giả định có thể cắt CPU tùy ý

Java không cung cấp một cơ chế portable để đặt giới hạn CPU time chính xác cho từng request rồi cưỡng bức dừng computation khi vượt ngưỡng. `ThreadMXBean` có thể đo CPU time của thread nếu JVM hỗ trợ và bật tính năng tương ứng, nhưng đo lường không phải admission control và không thể thay thế giới hạn thuật toán.

Trong thực tế, hãy kiểm soát CPU bằng các giới hạn có thể dự đoán:

- Giới hạn số record, item, row hoặc phần tử được xử lý trong fallback.
- Giới hạn số nhánh fan-out và độ sâu recursion.
- Dùng thuật toán bounded, tránh sort/scan toàn bộ dataset khi chỉ cần summary.
- Giới hạn số fallback task chạy đồng thời bằng bulkhead riêng.
- Dùng executor có worker count và queue capacity hữu hạn.
- Từ chối hoặc trả response rút gọn khi hết work budget.
- Chừa CPU headroom cho request quan trọng, health check và cleanup.

Ví dụ fallback thống kê có thể chỉ tính tổng số record trong một mẫu tối đa 1.000 phần tử thay vì quét hàng triệu record. Nếu nghiệp vụ không cho phép sample, fallback nên trả unavailable thay vì tiếp tục computation vượt ngân sách.

CPU quota của container hoặc cgroup giới hạn process/container ở mức tổng thể. Nó không tự tạo quota riêng cho fallback; cần application-level bulkhead, priority hoặc worker pool để giữ fallback không chiếm hết CPU của primary path.

## 6. Ngân sách memory: giới hạn cả một response và tổng in-flight

Fallback thường được gọi khi hệ thống đang chịu lỗi, nên tránh tạo thêm bản sao payload lớn. Ví dụ primary response đã có một `byte[]` 20 MiB; nếu fallback serialize lại thành `String`, sau đó tạo thêm byte array cho HTTP response, memory tạm có thể tăng nhiều lần so với payload ban đầu.

Hãy đặt các giới hạn:

- Maximum bytes của một fallback response.
- Maximum bytes hoặc số phần tử mà fallback đọc từ cache/storage.
- Maximum buffer count và chunk size.
- Maximum concurrent fallback operations.
- Tổng weighted bytes mà mọi fallback đang giữ.
- Maximum queue bytes nếu fallback cần chờ worker.

Với dữ liệu lớn, stream theo chunk có kích thước cố định thay vì materialize toàn bộ vào heap. Nếu fallback trả stale cache, ưu tiên value immutable và tránh copy toàn bộ object graph. Nếu phải transform, tính cả source và destination buffer cùng lúc trong peak budget.

Cache weight là ước lượng, không phải heap retained size chính xác. Cần hiệu chỉnh bằng profiler và dành headroom cho object metadata, allocator và các request đang giữ reference sau khi cache entry bị evict.

## 7. Weighted memory budget cho fallback

Với payload có kích thước khác nhau, đếm số operation không đủ. Có thể reserve byte budget trước khi tạo response hoặc buffer. Ví dụ bộ đếm fail-fast:

```java
final class FallbackByteBudget {
    private final long limit;
    private final AtomicLong reserved = new AtomicLong();

    FallbackByteBudget(long limit) {
        if (limit <= 0) throw new IllegalArgumentException("limit must be positive");
        this.limit = limit;
    }

    Lease tryReserve(long bytes) {
        if (bytes <= 0 || bytes > limit) return null;
        for (;;) {
            long current = reserved.get();
            if (bytes > limit - current) return null;
            if (reserved.compareAndSet(current, current + bytes)) {
                return new Lease(this, bytes);
            }
        }
    }

    private void release(long bytes) {
        long remaining = reserved.addAndGet(-bytes);
        if (remaining < 0) throw new IllegalStateException("Budget released twice");
    }

    static final class Lease implements AutoCloseable {
        private final FallbackByteBudget owner;
        private final long bytes;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(FallbackByteBudget owner, long bytes) {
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

Sử dụng:

```java
FallbackByteBudget.Lease lease = byteBudget.tryReserve(estimatedBytes);
if (lease == null) {
    throw new RejectedExecutionException("Fallback byte budget exhausted");
}

try (lease) {
    Response response = buildFallbackResponseWithinLimit();
    writeResponseToClient(response); // Consume payload before releasing the lease.
}
```

Đây là budget admission ở tầng ứng dụng. `estimatedBytes` phải tính theo allocation/retained charge dự kiến và có hệ số headroom; nếu allocator làm tròn theo size class, reserve theo mức thực tế hoặc cộng overhead. Ví dụ ghi response trong scope để lease còn sống suốt thời gian payload được tiêu thụ. Nếu method trả một response object giữ payload ra ngoài, ownership của lease phải được chuyển cùng response wrapper và release khi response được ghi xong/đóng; không đóng ngay khi method return. Với stream bất đồng bộ, stream owner release lease khi stream đóng hoặc bị cancel.

Ví dụ dùng `degradedSmallResponse()` khi hết budget chỉ an toàn nếu response rút gọn có semantics hợp lệ và bản thân nó không cần quota đã cạn. Nếu không có fallback nhỏ hơn, reject nhanh.

## 8. Ngân sách concurrency và bulkhead riêng cho fallback

Fallback nên có giới hạn concurrency tách khỏi primary path để một đợt lỗi không chiếm hết worker/connection. Ví dụ:

```java
final class FallbackGate {
    private final Semaphore permits;

    FallbackGate(int maxConcurrent) {
        if (maxConcurrent <= 0) throw new IllegalArgumentException();
        this.permits = new Semaphore(maxConcurrent);
    }

    Lease tryAcquire() {
        if (!permits.tryAcquire()) return null;
        return new Lease(permits);
    }

    static final class Lease implements AutoCloseable {
        private final Semaphore permits;
        private final AtomicBoolean closed = new AtomicBoolean();

        private Lease(Semaphore permits) { this.permits = permits; }

        @Override
        public void close() {
            if (closed.compareAndSet(false, true)) permits.release();
        }
    }
}
```

Gate này fail-fast nên không tạo hàng đợi waiter mới. Nếu cần chờ, phải giới hạn riêng waiter count và dùng remaining deadline; timeout một mình không giới hạn số thread đang chờ.

Permit phải theo operation thực tế. Nếu caller timeout nhưng worker vẫn chạy, caller không được release permit sớm. Worker hoặc resource owner giữ lease đến khi fallback dừng và cleanup hoàn tất. Với async task bị reject trước khi bắt đầu, caller/coordinator vẫn sở hữu lease và phải release vì task sẽ không chạy `finally`.

Bulkhead fallback nên có executor/queue riêng nhưng không được vượt tổng process budget. Tách pool không tạo thêm CPU hay memory; nó chỉ phân bổ capacity có sẵn và bảo vệ primary path khỏi fallback chiếm hết quota.

Giới hạn bulkhead thường áp dụng trong một JVM. Nếu có 10 replica và mỗi replica cho phép 6 fallback đồng thời, fleet có thể tạo tới 60 fallback operation. Hãy tính `replicas × perProcessLimit`, kể cả rollout overlap và autoscaling, rồi so với capacity của fallback dependency. Nếu dependency chỉ chịu được 24 request đồng thời, giới hạn mỗi replica cần được đặt thấp hơn hoặc có quota/admission control ở gateway/service dùng chung.

## 9. Ngân sách thời gian: dùng remaining deadline

Fallback chỉ nên chạy nếu còn đủ thời gian để thực hiện và trả response. Ví dụ request có deadline 1 giây, primary đã mất 780 ms. Nếu cần 80 ms để cleanup và 40 ms để serialize/send response, fallback còn tối đa khoảng 100 ms.

Quy tắc:

1. Dùng deadline tổng đo bằng monotonic clock trong process.
2. Tính `remaining = deadline - now` sau khi primary thất bại.
3. Trừ cleanup/response reserve.
4. Chọn fallback timeout không vượt phần còn lại.
5. Không enqueue fallback nếu queue wait có thể vượt budget.
6. Khi deadline hết, cancel fallback và các child operation.
7. Chỉ trả resource permit sau khi operation thực sự dừng.

Không đặt timeout fallback độc lập dài hơn request deadline. Không schedule retry/fallback khác khi phần budget còn lại không đủ cho minimum useful work.

## 10. Ví dụ deadline helper và timeout fallback

Ví dụ helper dùng `System.nanoTime()` cho budget hữu hạn:

```java
final class RequestDeadline {
    private final long endNanos;

    private RequestDeadline(long endNanos) { this.endNanos = endNanos; }

    static RequestDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException("budget must be positive");
        }
        long nanos = budget.toNanos();
        if (nanos <= 0 || nanos > Long.MAX_VALUE / 2) {
            throw new IllegalArgumentException("budget is too large");
        }
        return new RequestDeadline(System.nanoTime() + nanos);
    }

    long remainingNanos() {
        return Math.max(0L, endNanos - System.nanoTime());
    }
}
```

`Duration.toNanos()` có thể ném `ArithmeticException` với duration quá lớn; production code nên validate/catch. Không truyền `endNanos` qua network vì `nanoTime()` chỉ có ý nghĩa trong clock domain của process hiện tại. Khi qua service boundary, truyền deadline timestamp hoặc remaining budget theo protocol, sau đó chuyển thành monotonic deadline cục bộ.

Ví dụ quyết định có chạy fallback:

```java
long remaining = deadline.remainingNanos();
long cleanupReserve = Duration.ofMillis(40).toNanos();
long maxFallback = Duration.ofMillis(150).toNanos();
long usable = Math.min(maxFallback, remaining - cleanupReserve);

if (usable <= 0) {
    throw new TimeoutException("No time budget left for fallback");
}

FallbackGate.Lease lease = fallbackGate.tryAcquire();
if (lease == null) throw new RejectedExecutionException("Fallback full");
try (lease) {
    Response response = runFallback(Duration.ofNanos(usable));
    writeResponseToClient(response);
}
```

`runFallback()` phải có API timeout/cancel riêng và giữ lease cho tới khi computation thật sự dừng. Ví dụ ghi response trong scope để minh họa thời gian giữ gate. Nếu method chỉ timeout caller nhưng task vẫn chạy, ví dụ đồng bộ này cần được thay bằng operation handle quản lý ownership tới khi worker hoàn tất. Nếu trả stream hoặc future còn giữ resource, chuyển lease cho owner bất đồng bộ và chỉ release sau khi operation kết thúc.

## 11. Fallback từ stale cache

Một lựa chọn phổ biến là trả dữ liệu cache cũ khi source of truth tạm thời không truy cập được. Cách này phù hợp khi nghiệp vụ chấp nhận độ trễ dữ liệu và có giới hạn stale age rõ ràng.

Mỗi cached value nên có metadata:

- `loadedAt` hoặc `sourceVersion`.
- `freshUntil`: thời điểm dữ liệu được xem là fresh.
- `staleUntil`: thời điểm cuối cùng được phép trả stale.
- `schemaVersion` và provenance của dữ liệu.
- Tenant/authorization scope nếu value phụ thuộc quyền truy cập.

Quyết định:

| Trạng thái | Hành vi |
|---|---|
| Fresh | Trả cache bình thường |
| Stale nhưng chưa quá `staleUntil` và nghiệp vụ cho phép | Trả stale, đánh dấu metadata stale và refresh có giới hạn |
| Quá `staleUntil` | Không trả; dùng fallback khác hợp lệ hoặc unavailable |
| Cache miss | Dùng primary/loader trong deadline; nếu source lỗi thì fail theo policy |
| Caller không được quyền đọc | Không dùng cache để bypass authorization; trả lỗi quyền |

Không coi cache hit là bằng chứng dữ liệu còn hợp lệ về nghiệp vụ. Ví dụ giá giao dịch, quyền truy cập hoặc trạng thái thanh toán có thể không được phép stale dù cache vẫn có value.

## 12. Fallback không được tạo cache stampede

Khi primary source lỗi, nhiều request cùng lúc có thể yêu cầu refresh stale entry. Nếu mỗi request tự gọi refresh, fallback lại tạo một burst tới source đang suy giảm.

Biện pháp:

- Single-flight theo key để chỉ một refresh cùng key chạy trong process.
- Global loader bulkhead cho các key khác nhau.
- Bounded queue và waiter cap.
- Jitter thời gian refresh để tránh đồng loạt hết hạn.
- Giới hạn refresh rate và tổng bytes tải về.
- Trả stale value trong freshness window nếu nghiệp vụ cho phép.
- Dừng refresh khi circuit breaker open hoặc retry budget hết.

Single-flight chỉ gộp cùng key trong phạm vi cơ chế đó; nhiều key vẫn có thể tạo nhiều refresh. Với nhiều replica, mỗi JVM có single-flight riêng nên tổng tải fleet có thể lớn hơn giới hạn một process.

## 13. Fallback không được gọi lại dependency đang hỏng

Một fallback thường thất bại nếu nó phụ thuộc vào cùng tài nguyên vừa lỗi. Ví dụ database connection pool cạn nhưng fallback lại truy vấn database khác qua cùng pool; HTTP primary timeout nhưng fallback gọi một endpoint khác trên cùng host và connection pool.

Hãy kiểm tra dependency graph:

- Fallback có gọi lại dependency primary không?
- Hai endpoint có chung database, network, DNS, credential hoặc connection pool không?
- Fallback có dùng executor/queue riêng nhưng vẫn chia sẻ CPU/memory process không?
- Fallback có làm tăng tải lên một dependency đã gần saturation không?
- Khi fallback fail, hệ thống có dừng hay lại gọi fallback cấp hai?

Không thiết kế chuỗi fallback vô hạn. Một request nên có một đường degraded path rõ ràng và một kết quả cuối: trả stale/partial/default hợp lệ hoặc fail fast.

## 14. Fallback nhiều tầng và nguy cơ khuếch đại tải

Giả sử primary A timeout. Fallback B gọi service C; C lại timeout và gọi fallback D. Một request có thể tạo nhiều operation thay vì một. Khi tải lớn, tổng số lời gọi và worker tăng theo fan-out.

Thiết kế an toàn:

- Đặt maximum fallback depth, thường chỉ cho phép một tầng thay thế.
- Dùng một request deadline chung cho tất cả tầng.
- Mỗi dependency có concurrency/rate budget riêng.
- Không retry cùng dependency từ fallback nếu đã bị circuit breaker chặn.
- Không chạy speculative/hedged call nếu request đã gần hết budget hoặc dependency đang quá tải.
- Ghi nhận fallback chain và lý do dừng.

Nếu nghiệp vụ bắt buộc fallback nhiều tầng, mô hình hóa rõ dependency graph và tổng work/memory/time budget trước khi triển khai.

## 15. Fallback CPU-bound và I/O-bound cần policy khác nhau

CPU-bound fallback dùng CPU để tính toán. Ví dụ tính summary từ cache hoặc tạo response rút gọn. Giới hạn bằng worker count, work unit, kích thước input và thuật toán có độ phức tạp dự đoán được.

I/O-bound fallback chờ một dependency hoặc storage khác. Giới hạn bằng connection pool riêng, acquire timeout, request timeout, số request in-flight và deadline. Không tăng thread vô hạn chỉ vì operation chủ yếu chờ I/O.

Một fallback có thể vừa CPU vừa I/O, ví dụ tải file dự phòng rồi giải nén/transform. Khi đó cần budget cho network concurrency, bytes đang tải, decompressed bytes, CPU transform và tổng thời gian.

## 16. Ưu tiên và reserve capacity cho primary path

Fallback không nên chiếm toàn bộ capacity còn lại. Service có thể dành phần lớn worker/CPU/memory cho primary path và một phần nhỏ cho fallback, health check, cleanup và control plane.

Ví dụ một service có 40 worker slots có thể dành tối đa 28 cho primary, 6 cho fallback, phần còn lại cho maintenance/health/other work. Đây chỉ là ví dụ; sizing phải dựa trên load test và dependency capacity.

Một fallback bulkhead riêng không đủ nếu primary và fallback cùng dùng chung executor không giới hạn, buffer pool hoặc connection pool. Kiểm tra cả shared resources và đặt tổng process cap.

Priority scheduling có thể giúp request quan trọng được xử lý trước, nhưng cần tránh starvation cho lớp thấp hơn. Dùng quota/weighted fairness và đo queue wait theo class.

## 17. Circuit breaker và fallback budget

Circuit breaker có thể ngăn gọi primary dependency khi tỷ lệ lỗi vượt ngưỡng. Khi circuit open, request đi thẳng tới fallback mà không tạo thêm primary call.

Tuy nhiên:

- Circuit breaker không giới hạn số fallback đang chạy.
- Half-open probe cần concurrency rất nhỏ để kiểm tra phục hồi.
- Fallback có thể làm overload cache/replica khác.
- Circuit breaker state có thể khác nhau giữa các replica.
- Khi circuit đóng lại, traffic primary có thể tăng đột ngột.

Kết hợp circuit breaker với fallback gate, byte budget, deadline và rate limit. Khi fallback budget cạn, fail fast hoặc trả degraded response rẻ hơn nếu có; không tạo thêm queue chờ không giới hạn.

## 18. Phân biệt fallback thành công với primary thành công

Client hoặc caller cần biết response có được tạo từ fallback hay không khi điều đó ảnh hưởng semantics. Có thể dùng metadata nội bộ/HTTP header có kiểm soát:

- `degraded=true` hoặc response mode.
- `dataAge`/`staleAt` cho dữ liệu stale.
- `source=cache`/`source=replica` ở telemetry nội bộ.
- `fallbackReason` dưới dạng mã lỗi chuẩn hóa.

Không nhất thiết phơi bày chi tiết nội bộ hoặc tên dependency ra public response. Nhưng log/trace/metrics phải phân biệt primary success, fallback success, fallback rejection và fallback failure.

Không trả HTTP 200 với body mặc định nếu client sẽ hiểu đó là kết quả chính xác và không có metadata để phân biệt. Status code và response contract phải phản ánh mức đảm bảo dữ liệu thực tế.

## 19. Fallback và dữ liệu nhạy cảm

Fallback không được nới lỏng authentication, authorization hoặc tenant isolation. Stale cache phải giữ nguyên scope key và quyền truy cập; cache key thiếu tenant/user dimension có thể trả dữ liệu của người khác.

Đối với dữ liệu nhạy cảm:

- Không dùng global default chứa thông tin cá nhân.
- Không trả cache value nếu quyền hiện tại không được xác minh theo policy.
- Không log payload hoặc token trong fallback error.
- Không lấy dữ liệu từ replica/region có classification hoặc residency khác nếu chưa được phép.
- Không dùng stale value nếu nghiệp vụ yêu cầu trạng thái mới nhất.

Fallback phải fail closed khi không thể xác minh quyền hoặc tính toàn vẹn. Tính sẵn sàng không được đánh đổi bằng việc trả nhầm dữ liệu.

## 20. Kiểm thử ngân sách fallback

Một bộ test nên xác minh cả điều kiện được phép fallback và giới hạn tài nguyên:

1. Primary transient failure và stale value còn trong freshness window: trả stale theo contract.
2. Stale value vượt `staleUntil`: không trả dữ liệu cũ.
3. Authorization/validation failure: không chạy fallback để bỏ qua lỗi.
4. Caller cancel/deadline hết: fallback không bắt đầu hoặc được cancel ngay.
5. Fallback gate đầy: reject nhanh, không tạo waiter không giới hạn.
6. Byte budget đầy: không cấp phát payload lớn; chọn response nhỏ hợp lệ hoặc reject.
7. Payload quá kích thước: từ chối trước khi tạo bản sao/giải nén lớn.
8. CPU work limit đạt trần: dừng computation ở checkpoint hoặc trả partial response theo policy.
9. Fallback worker timeout: caller ngừng chờ nhưng permit chỉ release khi worker thực sự dừng.
10. Executor reject trước khi task bắt đầu: reservation được cleanup bởi caller/coordinator.
11. Nhiều request cùng fallback: concurrency và aggregate bytes không vượt budget.
12. Nhiều key stale đồng thời: refresh single-flight theo key và global bulkhead vẫn hoạt động.
13. Circuit open: primary không bị gọi; fallback vẫn chịu budget.
14. Fallback phụ thuộc cùng primary pool: test phát hiện correlated failure và không tạo vòng lặp.
15. Fallback chain vượt depth: request kết thúc theo policy.
16. Response stale/default được đánh dấu đúng và không bị hiểu là fresh.
17. Soak test khi primary liên tục lỗi: CPU, heap, queue, thread và connection ổn định.

Dùng latch/barrier để tạo nhiều request đồng thời, fake clock cho deadline và controllable fallback operation để xác minh permit lifetime. Đo peak bytes và in-flight trong lúc test, không chỉ kiểm tra trạng thái sau khi tất cả request kết thúc.

## 21. Metrics và cảnh báo

Theo dõi primary và fallback riêng:

| Metric | Ý nghĩa |
|---|---|
| `fallback_requested_total` | Số lần fallback được yêu cầu |
| `fallback_started_total` | Số fallback thực sự bắt đầu |
| `fallback_success_total` | Số fallback trả kết quả hợp lệ |
| `fallback_failure_total` | Số fallback thất bại |
| `fallback_rejected_total` | Số fallback bị từ chối do hết budget/capacity |
| `fallback_in_flight` | Số fallback đang chạy |
| `fallback_queue_depth` | Số task đang chờ fallback worker |
| `fallback_queue_wait` | Thời gian chờ worker/permit |
| `fallback_duration` | Thời gian thực thi fallback |
| `fallback_bytes_reserved` | Tổng byte budget đang reserve |
| `fallback_response_bytes` | Kích thước response fallback |
| `fallback_work_units` | Số item/record/operation được xử lý |
| `fallback_deadline_exceeded_total` | Số fallback không kịp deadline |
| `fallback_stale_served_total` | Số lần trả stale data |
| `fallback_depth_exceeded_total` | Số lần chặn fallback chain quá sâu |
| `primary_circuit_open_total` | Số lần primary circuit đang open |

Đối chiếu với CPU utilization/throttling, heap used/committed, direct memory, allocation rate, GC pause, thread count, executor queue, connection pool active/pending và downstream latency.

Đặt cảnh báo khi fallback rate tăng cùng primary failure, fallback in-flight gần trần, byte budget bị dùng kéo dài, fallback rejection tăng, response size hoặc duration p99 vượt ngưỡng, CPU throttling/GC tăng hoặc stale age gần `staleUntil`.

Không dùng request ID, user ID hoặc key tùy ý làm metric label. Dùng fallback mode, reason code, dependency name và workload class có cardinality hữu hạn.

## 22. Những sai lầm thường gặp

- **Coi fallback là miễn phí:** nó vẫn dùng CPU, memory, thread và I/O. Có budget riêng.
- **Chỉ giới hạn từng request:** nhiều request đồng thời vẫn làm tổng tải vượt capacity. Có global bulkhead và byte budget.
- **Fallback gọi lại dependency đang hỏng:** tạo vòng lỗi và tăng tải. Kiểm tra dependency graph.
- **Retry rồi fallback rồi retry tiếp:** nhân số operation. Dùng một deadline và retry budget chung.
- **Fallback không có timeout riêng:** worker giữ resource vô hạn. Dùng remaining deadline.
- **Caller timeout rồi release permit:** worker có thể vẫn chạy. Resource owner release sau cleanup thực tế.
- **Dùng queue vô hạn cho fallback:** backlog giữ payload và request context. Queue bounded hoặc fail fast.
- **Chỉ giới hạn số task:** payload lớn vẫn có thể làm cạn heap. Giới hạn bytes và response size.
- **Dùng `ThreadMXBean` làm CPU quota:** đây là công cụ đo, không phải cơ chế cưỡng bức giới hạn portable. Dùng work bound và bulkhead.
- **Trả stale data không có tuổi tối đa:** dữ liệu cũ vô hạn. Đặt freshness/stale window theo nghiệp vụ.
- **Fallback mặc định bỏ qua authorization:** có thể lộ dữ liệu hoặc tenant khác. Fail closed.
- **Đóng resource khi caller ngừng chờ dù worker còn dùng:** gây lỗi concurrent. Theo dõi ownership và lease.
- **Fallback chain không giới hạn:** một request tạo nhiều request phụ. Giới hạn depth và tổng budget.
- **Không phân biệt fallback success trong metrics:** không biết service đang suy giảm. Theo dõi primary/fallback riêng.

## 23. Checklist thiết kế

- Fallback có hợp lệ về semantics và freshness không?
- Đã phân biệt lỗi transient, permanent, validation, authorization và cancellation chưa?
- Có work/CPU proxy limit như số item, fan-out và worker concurrency không?
- Có giới hạn response bytes, buffer bytes và tổng in-flight fallback bytes không?
- Có fallback bulkhead và bounded executor queue không?
- Có global/per-tenant quota khi nhiều request cùng fallback không?
- Fallback timeout có bị giới hạn bởi remaining deadline và cleanup reserve không?
- Permit/byte lease có được giữ tới khi worker/consumer thực sự dừng không?
- Async task bị reject/cancel trước start có cleanup reservation không?
- Fallback có phụ thuộc cùng resource đang lỗi không?
- Có chặn retry/fallback recursion và fallback depth không?
- Stale cache có `freshUntil`, `staleUntil`, version và authorization scope không?
- Response có thể hiện rõ degraded/stale semantics cho caller không?
- Có fail closed khi không thể xác minh quyền hoặc tính đúng đắn không?
- Metrics có fallback rate, in-flight, bytes, work units, duration và rejection không?
- Đã test overload, source failure, deadline, cancellation và soak test chưa?

## 24. Kết luận

Fallback giúp service duy trì một phần chức năng khi operation chính lỗi, nhưng nó cũng là một workload mới. Fallback phải có điều kiện nghiệp vụ rõ ràng và ngân sách riêng cho work/CPU, memory, concurrency và thời gian. Giới hạn per-request cần đi cùng global bulkhead, byte budget và queue bounded để nhiều request cùng fallback không làm cạn process.

Hãy dùng remaining deadline thay vì timeout độc lập, giới hạn số item/fan-out và kích thước response, reserve memory trước khi tạo payload lớn, và chỉ release permit khi operation thực sự dừng. Stale cache cần freshness window và authorization scope; fallback không được gọi lại dependency đang hỏng hoặc tạo chuỗi retry/fallback vô hạn. Khi không còn budget hoặc không có kết quả thay thế an toàn, fail fast với semantics rõ ràng. Theo dõi fallback riêng với primary để biết service đang phục hồi hay chỉ đang chuyển overload sang một đường khác.
