# Rate limit, concurrency limit và bounded queue

Một service có thể bị quá tải dù mỗi request riêng lẻ đều hợp lệ. Khi tốc độ request đến cao hơn khả năng xử lý, công việc chờ tăng, thread và connection bị giữ lâu, heap chứa thêm payload và callback, rồi latency tăng khiến nhiều caller timeout và retry. Nếu hệ thống tiếp tục nhận mọi request, hàng đợi có thể phình tới khi JVM hoặc dependency cạn tài nguyên.

Ba cơ chế cơ bản giúp kiểm soát tải:

- **Rate limit:** giới hạn số lượng hoặc chi phí công việc được chấp nhận trong một khoảng thời gian.
- **Concurrency limit:** giới hạn số công việc đang thực thi đồng thời.
- **Bounded queue:** giới hạn số công việc được phép chờ trước khi thực thi.

Ba giới hạn này bảo vệ những phần khác nhau. Rate limit kiểm soát tốc độ đến; concurrency limit kiểm soát số resource đang bị chiếm; bounded queue giới hạn lượng công việc và bộ nhớ bị giữ khi tải đến vượt khả năng xử lý tức thời. Cần thêm byte budget, deadline, backpressure và load shedding để bảo vệ cả payload lớn và dependency chậm.

Trong phạm vi **RUNTIME_RESOURCE_MANAGEMENT**, bài học kết nối các giới hạn này với CPU, heap/off-heap, thread, socket, connection pool và queue. Mục tiêu là duy trì throughput có ích trong khi latency và tài nguyên vẫn nằm trong ngân sách.

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt rate limit, concurrency limit và queue capacity.
- Chọn fixed window, sliding window, token bucket hoặc leaky bucket.
- Thiết kế quota theo service, tenant, user và dependency.
- Giới hạn tác vụ đang chạy bằng semaphore hoặc bulkhead.
- Dùng bounded executor thay cho queue vô hạn.
- Tính queue capacity theo throughput và latency budget.
- Chọn chính sách khi queue đầy và hiểu rủi ro của từng rejection policy.
- Truyền backpressure qua HTTP, reactive streams, message broker và worker pool.
- Áp dụng deadline, timeout, retry budget và load shedding.
- Điều chỉnh giới hạn theo downstream capacity và resource budget.
- Hiểu giới hạn của virtual threads và adaptive concurrency.
- Theo dõi rejection, queue wait, in-flight work, heap và dependency pool.

## 1. Ba lớp giới hạn

Hãy hình dung một API nhận request, đưa công việc vào worker pool và gọi database:

~~~mermaid
flowchart TD
    A["Request đến"] --> B["Rate limiter"]
    B -->|Vượt quota| X["Reject sớm"]
    B -->|Được phép| C["Bounded admission queue"]
    C -->|Queue đầy| Z["Backpressure / load shedding"]
    C -->|Có chỗ| D["Worker sẵn sàng"]
    D --> E["Lấy concurrency permit"]
    E -->|Hết permit| Y["Wait có deadline hoặc reject"]
    E -->|Có permit| F["Thực thi operation"]
    F --> G["Downstream bulkhead"]
    G --> H["Database / HTTP service"]
    H --> I["Hoàn tất, trả permit"]
~~~

Rate limiter quyết định request có được vào hệ thống hay không. Queue giữ một lượng công việc chờ có giới hạn. Worker chỉ lấy concurrency permit khi bắt đầu thực thi operation; không giữ permit trong lúc task còn nằm trong queue. Khi queue đầy, hệ thống phải phản hồi overload hoặc truyền áp lực ngược về caller.

### 1.1. Bốn ngân sách nên được theo dõi

| Ngân sách | Đơn vị | Bảo vệ |
|---|---|---|
| Rate | Request/giây, operation/giây hoặc cost unit/giây | CPU, downstream throughput và quota |
| Concurrency | Số operation đang chạy | Thread, socket, connection, CPU và dependency |
| Queue | Số task đang chờ | Heap, latency và số callback/task giữ reference |
| Memory/bytes | Byte đang được giữ hoặc truyền | Heap, direct memory, network buffer và container memory |

Một giới hạn không thay thế giới hạn khác. Ví dụ, 100 request/giây vẫn có thể làm service quá tải nếu mỗi request mất 30 giây và giữ một connection. Ngược lại, concurrency 10 vẫn có thể nhận hàng triệu request/giờ nếu xử lý rất nhanh.

### 1.2. Overload là mất cân bằng giữa arrival và service rate

Gọi:

- \(\lambda\): tốc độ công việc đến, tính bằng operation/giây.
- \(\mu\): tốc độ hệ thống có thể hoàn tất, tính bằng operation/giây.
- \(L_q\): số công việc đang chờ.

Nếu trong thời gian dài \(\lambda > \mu\), queue sẽ tăng. Không có queue capacity hữu hạn nào có thể biến tải vượt năng lực thành ổn định; queue chỉ hấp thụ burst ngắn.

Khi queue đạt giới hạn, cần reject, slow down producer hoặc giảm lượng công việc nhận mới. Chờ vô hạn chỉ biến overload thành latency và memory retention.

## 2. Rate limit

Rate limit kiểm soát tốc độ chấp nhận công việc. Thường dùng cho API quota, tenant quota, login attempts, gửi email, gọi dịch vụ trả phí hoặc thao tác tiêu thụ nhiều CPU.

### 2.1. Fixed window counter

Fixed window chia thời gian thành các cửa sổ cố định, ví dụ mỗi phút cho phép 600 request. Bộ đếm reset khi sang cửa sổ mới.

Ưu điểm:

- Dễ triển khai và dễ giải thích.
- Ít trạng thái.
- Phù hợp quota đơn giản theo phút/giờ/ngày.

Nhược điểm là burst ở ranh giới cửa sổ. Client có thể gửi 600 request ở cuối một phút và 600 request ngay đầu phút kế tiếp, tạo gần 1.200 request trong một khoảng thời gian rất ngắn.

### 2.2. Sliding window log

Lưu timestamp của từng request và loại timestamp cũ hơn cửa sổ hiện tại. Cách này giới hạn chính xác số request trong mọi cửa sổ trượt.

Nhược điểm là lưu trạng thái theo từng request; memory và thao tác cập nhật tăng theo lưu lượng. Nó phù hợp khi cần độ chính xác cao và volume vừa phải.

### 2.3. Sliding window counter

Kết hợp counter của cửa sổ hiện tại và cửa sổ trước, ước lượng số request trong cửa sổ trượt bằng trọng số thời gian. Cách này giảm state so với sliding log và giảm burst ở ranh giới so với fixed window.

Đây là xấp xỉ; cần hiểu độ chính xác và cách cập nhật nguyên tử nếu triển khai phân tán.

### 2.4. Token bucket

Token bucket cho phép burst có giới hạn. Bucket có capacity B token và được bổ sung với tốc độ r token/giây. Mỗi request tiêu thụ một hoặc nhiều token theo cost.

- Nếu đủ token, request được chấp nhận.
- Nếu thiếu token, request bị từ chối hoặc chờ tới deadline.
- Bucket đầy thì token bổ sung bị bỏ qua.

Token bucket kiểm soát tốc độ trung bình và giới hạn burst tối đa bằng bucket capacity. Đây là lựa chọn phổ biến cho API rate limit.

Ví dụ: capacity 100 token, refill 20 token/giây cho phép burst tối đa 100 operation sau một thời gian idle, rồi duy trì trung bình 20 operation/giây.

~~~java
final class TokenBucket {
    private final double capacity;
    private final double tokensPerNano;
    private double tokens;
    private long lastRefillNanos;

    TokenBucket(double capacity, double tokensPerSecond) {
        if (capacity <= 0 || tokensPerSecond <= 0) {
            throw new IllegalArgumentException("Limits must be positive");
        }
        this.capacity = capacity;
        this.tokensPerNano = tokensPerSecond / 1_000_000_000.0;
        this.tokens = capacity;
        this.lastRefillNanos = System.nanoTime();
    }

    synchronized boolean tryAcquire(double cost) {
        if (cost <= 0 || cost > capacity) {
            throw new IllegalArgumentException("Invalid request cost");
        }

        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastRefillNanos);
        tokens = Math.min(capacity, tokens + elapsed * tokensPerNano);
        lastRefillNanos = now;

        if (tokens < cost) {
            return false;
        }

        tokens -= cost;
        return true;
    }
}
~~~

Đây là limiter trong một JVM. Nó dùng monotonic clock để đo thời gian trôi qua và synchronized để bảo vệ state. Không tạo một bucket cho mỗi request; bucket phải có lifecycle và cardinality được kiểm soát.

### 2.5. Leaky bucket

Leaky bucket phát công việc ra theo tốc độ đều hơn. Request có thể được xếp vào hàng đợi và xử lý với tốc độ cố định. Cách này làm mượt burst nhưng cần queue capacity hữu hạn và deadline cho thời gian chờ.

Nếu queue đầy, phải reject hoặc truyền backpressure. Leaky bucket với queue vô hạn vẫn có thể giữ heap tới khi service hết bộ nhớ.

### 2.6. Chọn thuật toán

| Thuật toán | Burst | Độ chính xác | State/chi phí | Phù hợp |
|---|---|---|---|---|
| Fixed window | Có thể lớn ở ranh giới | Theo cửa sổ cố định | Thấp | Quota đơn giản |
| Sliding log | Bị giới hạn theo cửa sổ trượt | Cao | Cao theo request | Giới hạn chính xác |
| Sliding counter | Được làm mượt | Xấp xỉ | Thấp-vừa | API volume lớn |
| Token bucket | Cho phép burst có trần | Tốc độ trung bình + burst | Thấp | API và dependency quota |
| Leaky bucket | Làm mượt đầu ra | Tốc độ phát đều | Queue + scheduler | Điều tiết workload có thể chờ |

## 3. Rate limit theo phạm vi

Một API thường cần nhiều lớp quota:

- **Global:** bảo vệ toàn service hoặc backend.
- **Per dependency:** bảo vệ database, payment gateway, search service hoặc external API.
- **Per tenant/customer:** tránh một tenant chiếm hết capacity.
- **Per user/API key:** giới hạn hành vi của một caller.
- **Per operation class:** phân biệt read, write, export, report hoặc tác vụ CPU nặng.

### 3.1. Hierarchical limit

Một request có thể phải vượt qua nhiều bucket:

1. Global service budget.
2. Tenant quota.
3. User quota.
4. Operation-specific budget.
5. Dependency rate budget.

Nếu một bucket từ chối, không được giữ token đã lấy ở các bucket trước. Có thể dùng reservation/rollback hoặc thiết kế một admission coordinator nguyên tử khi các quota phải nhất quán chặt.

Nếu các bucket nằm ở nhiều hệ thống khác nhau, thao tác rollback cũng có thể thất bại. Cần chọn thứ tự kiểm tra để giảm reservation lãng phí và xác định mức quota nào là hard limit.

### 3.2. Cost-based rate limiting

Không phải request nào cũng có chi phí bằng nhau. Một endpoint trả 1 KB có thể nhẹ hơn endpoint export 200 MB hoặc query nhiều bảng.

Gán cost unit theo:

- CPU estimate.
- Số row/document cần đọc.
- Payload bytes.
- Số downstream call.
- Loại operation hoặc mức ưu tiên.

Ví dụ, request đọc metadata tiêu thụ 1 token, report lớn tiêu thụ 20 token. Cost model cần được đo và cập nhật theo workload; không gán trọng số chỉ dựa trên cảm giác.

### 3.3. Multi-replica rate limit

Local token bucket trên mỗi replica không tạo global limit. Nếu mỗi replica được cấu hình 100 request/giây và service có 10 replica, tổng lý thuyết có thể đạt 1.000 request/giây.

Các lựa chọn:

- Chia quota global thành quota cục bộ theo số replica, chấp nhận quota chưa dùng có thể bị lãng phí.
- Dùng centralized/distributed atomic counter hoặc token bucket.
- Dùng quota lease: cấp từng replica một lượng token trong khoảng thời gian rồi cấp lại.
- Chấp nhận overshoot có giới hạn và thiết kế backend chịu được.

Centralized limiter tăng độ nhất quán nhưng thêm network hop và một dependency mới. Phải có timeout, fallback và policy khi limiter backend lỗi: fail-open, fail-closed hoặc local emergency budget.

### 3.4. Fairness và tenant isolation

Global limit bảo vệ service nhưng không ngăn tenant lớn chiếm hết quota. Kết hợp per-tenant quota, weighted fair queue hoặc reserved capacity cho tenant quan trọng.

Không tạo một limiter object không giới hạn cho mỗi user ID. Dùng store có eviction/TTL, giới hạn số key hoặc quota theo nhóm. Tránh để key do caller điều khiển làm tăng cardinality vô hạn.

## 4. Concurrency limit

Concurrency limit giới hạn số operation đang thực thi tại một thời điểm. Nó hữu ích khi mỗi operation giữ thread, socket, database connection, native handle hoặc một lượng bộ nhớ đáng kể.

### 4.1. Semaphore

Semaphore có N permit; mỗi operation lấy một permit trước khi dùng resource và trả permit sau khi hoàn tất.

~~~java
Semaphore permits = new Semaphore(12);

Result execute(Request request) throws Exception {
    if (!permits.tryAcquire(100, TimeUnit.MILLISECONDS)) {
        throw new OverloadedException("Concurrency limit reached");
    }

    try {
        return callDependency(request);
    } finally {
        permits.release();
    }
}
~~~

tryAcquire với deadline tránh giữ request thread vô hạn. Permit phải được trả trong finally trên cả success, exception và cancellation cleanup.

Không release permit ngay khi caller timeout nếu operation nền vẫn đang giữ connection hoặc tiếp tục chạy. Permit gắn với lifecycle thực tế của operation, không chỉ lifecycle của HTTP request.

### 4.2. Đặt concurrency limit ở đúng resource boundary

Ví dụ:

- Permit quanh database query để giới hạn query đồng thời.
- Permit quanh HTTP call để giới hạn request tới một dependency.
- Permit quanh CPU-heavy operation để giới hạn số tác vụ cạnh tranh CPU.
- Permit quanh native allocation lớn để giới hạn tổng allocation đang hoạt động.

Không giữ một global permit trong lúc operation chờ một resource khác lâu hơn cần thiết nếu điều đó làm giảm capacity cho workload độc lập. Đặt permit ở đoạn thực sự tiêu thụ resource cần bảo vệ.

### 4.3. Bulkhead theo dependency

Bulkhead tách capacity của các dependency hoặc operation class. Nếu payment service chậm, các request payment chỉ chiếm payment permits; chúng không được phép chiếm hết worker/connection budget dành cho health check hoặc đọc dữ liệu khác.

Mỗi bulkhead cần:

- Max concurrent operations.
- Acquire timeout/deadline.
- Queue policy nếu có chờ.
- Metrics riêng.
- Cancellation/cleanup rõ.

Không đặt mọi dependency vào một semaphore global duy nhất nếu capacity và latency khác nhau.

### 4.4. Fair semaphore và fairness

Semaphore có thể dùng chế độ fair để ưu tiên thread chờ lâu hơn, nhưng fairness có thể giảm throughput và không giải quyết quota giữa tenant. Fairness ở cấp request thường cần queue hoặc scheduler có policy rõ.

Nếu request có deadline ngắn, FIFO tuyệt đối có thể khiến request ngắn bị kẹt sau request dài. Có thể phân nhóm theo priority/deadline, nhưng phải tránh starvation và bảo đảm giới hạn từng nhóm.

## 5. Bounded queue

Queue hấp thụ burst ngắn giữa tốc độ đến và tốc độ xử lý. Queue capacity hữu hạn bảo đảm số task chờ không vượt ngân sách bộ nhớ và latency.

### 5.1. Vì sao queue vô hạn nguy hiểm?

Khi backend chậm, worker xử lý ít hơn tốc độ request đến. Queue vô hạn tiếp tục nhận task, giữ:

- Request object và payload.
- CompletableFuture, callback và tracing context.
- Session, security context và metadata.
- Buffer, stream và reference tới connection.
- Timer, deadline và cancellation token.

Heap tăng, GC chạy nhiều hơn và latency queue wait dài hơn. Request có thể hết deadline trước khi worker bắt đầu, nhưng task vẫn nằm trong queue nếu không được loại bỏ.

### 5.2. Bounded ThreadPoolExecutor

~~~java
ThreadPoolExecutor executor = new ThreadPoolExecutor(
        8,
        8,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(64),
        new ThreadPoolExecutor.AbortPolicy());
~~~

Pool này có tối đa 8 worker và 64 task chờ. Khi worker và queue đều đầy, AbortPolicy ném RejectedExecutionException để caller xử lý overload.

Không dùng LinkedBlockingQueue không chỉ định capacity cho workload không giới hạn. Queue mặc định gần như không giới hạn có thể biến overload thành heap exhaustion.

### 5.3. Chọn queue capacity từ latency budget

Queue lớn không tự động tăng throughput. Nó chỉ cho phép chờ lâu hơn.

Theo Little's Law:

\[
L_q = \lambda W_q
\]

Trong đó:

- \(L_q\): số task trung bình đang chờ.
- \(\lambda\): throughput được chấp nhận trong trạng thái ổn định.
- \(W_q\): thời gian chờ trung bình trong queue.

Nếu service có thể hoàn tất 200 task/giây và queue wait budget là 100 ms:

\[
Q \approx 200 \times 0.1 = 20
\]

20 task là một điểm tham khảo cho số task chờ trung bình ở tải ổn định, không phải capacity tối đa bắt buộc. Capacity thực tế cần dựa trên burst, p95/p99 wait, kích thước task và số task đã hết deadline.

Một ước lượng khác: với C worker, thời gian xử lý trung bình S giây, service capacity lý thuyết gần \(C/S\) task/giây nếu không có bottleneck khác. Queue capacity cho latency budget Wq có thể bắt đầu từ:

\[
Q_{\max} \le \frac{C}{S} \times W_q
\]

Sau đó kiểm tra bằng load test và điều chỉnh theo phân bố service time, không chỉ dùng average.

### 5.4. Queue theo byte

Queue capacity 100 task không đủ nếu task có payload khác kích thước. Cần giới hạn cả:

- Số task.
- Tổng payload bytes.
- Tổng estimated retained bytes sau deserialize.
- Số stream/buffer đang mở.
- Thời gian tối đa task được phép nằm chờ.

Với payload lớn, dùng weighted semaphore hoặc byte budget. Reserve trước khi nhận/đưa task vào queue và release sau khi mọi consumer đã ngừng giữ dữ liệu.

## 6. Chính sách khi queue đầy

Queue đầy là tín hiệu hệ thống đã hết khả năng hấp thụ thêm burst. Rejection policy quyết định áp lực được truyền về đâu.

| Chính sách | Hành vi | Rủi ro/cách dùng |
|---|---|---|
| Abort/reject | Từ chối ngay | Caller phải xử lý 429/503, retry có backoff |
| Caller runs | Thread submit tự chạy task | Có thể truyền backpressure lên producer; nguy hiểm trên event loop/callback thread |
| Block submitter | Chờ queue có chỗ | Có thể giữ request thread và gây thread starvation |
| Drop newest | Bỏ task mới | Chỉ phù hợp dữ liệu có thể mất và policy rõ |
| Drop oldest | Bỏ task cũ nhất | Có thể làm mất công việc quan trọng hoặc phá thứ tự |
| Coalesce | Gộp task tương đương | Phù hợp refresh/cache update cùng key |
| Persist/defer | Ghi ra durable queue | Thêm I/O và lifecycle; cần giới hạn disk/broker capacity |

### 6.1. CallerRunsPolicy

CallerRunsPolicy chạy task trên thread gọi execute(). Nó có thể làm chậm producer và tạo backpressure tự nhiên.

Không dùng tùy tiện trên:

- Netty/event-loop thread.
- Servlet/container callback thread quan trọng.
- RabbitMQ callback thread đang nhận delivery.
- Thread giữ lock hoặc resource cần worker khác để giải phóng.

Nếu task chạy đồng bộ trên những thread này, một operation chậm có thể chặn cả event loop hoặc channel delivery.

Trong Java, CallerRunsPolicy cũng không chạy task nếu executor đã shutdown; task có thể bị bỏ qua mà không ném rejection. Nếu cần bảo đảm caller luôn biết task chưa được nhận, dùng AbortPolicy hoặc rejection handler tùy chỉnh có kiểm tra shutdown.

### 6.2. Không dùng Discard một cách âm thầm

DiscardPolicy và DiscardOldestPolicy có thể làm mất task mà caller không biết. Nếu drop được cho phép, cần xác định task nào có thể mất, phát metric, log có kiểm soát và phản hồi phù hợp cho caller.

### 6.3. Rejection phải cleanup

Nếu task đã reserve semaphore permit, byte budget, buffer hoặc lease trước khi submit, rejection phải trả lại mọi reservation. Không để rejected task giữ tài nguyên như thể nó vẫn đang chạy.

## 7. Backpressure

Backpressure làm chậm hoặc dừng producer khi consumer không còn capacity. Mục tiêu là giữ hệ thống trong giới hạn ổn định thay vì nhận hết rồi thất bại muộn.

### 7.1. Synchronous backpressure

Với lời gọi đồng bộ:

- Chờ acquire permit trong thời gian hữu hạn.
- Trả 429 nếu caller vượt quota.
- Trả 503 nếu service/dependency đang quá tải.
- Gửi Retry-After khi có thể đưa ra thời điểm retry hợp lý.
- Không giữ request thread chờ queue vô hạn.

429 thường biểu thị caller hoặc tenant vượt quota; 503 biểu thị service tạm thời không có capacity. API contract có thể quy định khác, nhưng phải nhất quán để client retry đúng cách.

### 7.2. Asynchronous backpressure

Với reactive streams, consumer yêu cầu một lượng item bằng demand. Publisher không nên phát vượt demand đã được yêu cầu. Khi consumer xử lý xong, nó yêu cầu thêm item.

~~~java
subscription.request(8);
~~~

Ví dụ yêu cầu tối đa 8 item ban đầu. Khi xử lý xong một item, subscriber có thể yêu cầu thêm một item. Không gọi request(Long.MAX_VALUE) nếu muốn duy trì backpressure.

Trong pipeline bất đồng bộ, mỗi operator có thể có prefetch/buffer riêng. Tổng pending phải tính qua mọi stage, không chỉ buffer đầu tiên.

### 7.3. Network backpressure

Nếu consumer không đọc socket nhanh, receive buffer của hệ điều hành có thể đầy và TCP window giảm, khiến sender chậm lại. Tuy nhiên, nếu ứng dụng vẫn đọc hết dữ liệu rồi đẩy vào queue vô hạn, TCP backpressure không còn bảo vệ heap của ứng dụng.

Chỉ tiếp tục đọc khi có capacity downstream hoặc dùng bounded buffer/streaming. Cần phân biệt kernel socket buffer với application buffer.

### 7.4. Message broker backpressure

RabbitMQ prefetch giới hạn delivery unacked; Kafka consumer có thể pause partition khi số record đang xử lý đạt budget; SQS consumer giới hạn receive batch và visibility lifecycle. Mỗi broker có semantics riêng, nhưng mục tiêu chung là không nhận nhiều message hơn số task và byte budget có thể giữ.

### 7.5. Backpressure phải truyền qua toàn pipeline

Một API có thể có:

1. HTTP request queue.
2. Application executor queue.
3. Cache loader queue.
4. Database connection pool.
5. Downstream service queue.

Nếu mỗi tầng có queue riêng lớn, một request có thể chờ ở nhiều nơi và tổng latency vượt deadline. Chọn queue budget theo end-to-end deadline, tránh cộng dồn nhiều queue vô hạn.

## 8. Deadline và thời gian chờ

Mỗi request nên có deadline tổng. Các bước acquire permit, queue wait, connection acquire và downstream call phải tiêu thụ cùng ngân sách thời gian.

Ví dụ:

- Request deadline còn 300 ms.
- Queue wait dự kiến tối đa 50 ms.
- Acquire database connection tối đa 40 ms.
- Query và xử lý cần phần thời gian còn lại.

Nếu task nằm trong queue lâu tới mức deadline đã hết, loại bỏ task trước khi worker bắt đầu. Không tiêu tốn CPU/connection cho công việc không còn giá trị với caller.

Dùng monotonic clock để đo elapsed time trong process. Khi truyền deadline qua service boundary, dùng protocol deadline hoặc remaining timeout theo contract; tránh so sánh wall-clock không đồng bộ mà không tính clock skew.

### 8.1. Queue timeout

Task nên có enqueue timestamp/deadline. Worker khi lấy task kiểm tra deadline còn lại:

- Còn đủ thời gian: bắt đầu xử lý.
- Hết deadline: mark expired, cleanup reservation và không gọi dependency.

Queue có thể cần cơ chế xóa task expired hoặc worker bỏ qua task hết hạn. Chỉ bỏ qua khi dequeue vẫn giữ slot/byte reservation đúng cách.

### 8.2. Acquire timeout không phải operation timeout

Acquire timeout giới hạn thời gian chờ permit/connection. Operation timeout giới hạn thời gian gọi dependency sau khi acquire thành công. Cần cấu hình riêng và truyền remaining deadline để tổng không vượt SLO.

## 9. Retry và overload amplification

Retry có thể tăng tải đúng lúc hệ thống đã quá tải. Nếu 1.000 request timeout rồi mỗi request retry 3 lần, backend có thể nhận tới 4.000 attempt cho cùng một lượng công việc ban đầu.

Quy tắc:

- Chỉ retry lỗi tạm thời và operation idempotent hoặc có idempotency key.
- Dùng exponential backoff và jitter.
- Giới hạn số lần retry và retry budget tổng.
- Tôn trọng Retry-After.
- Không retry khi deadline đã hết.
- Không giữ concurrency permit trong lúc ngủ chờ backoff.
- Đặt retry ở một layer có ownership rõ; tránh retry lồng ở mọi layer.

### 9.1. Retry budget

Retry budget giới hạn tỷ lệ hoặc số attempt retry so với request gốc trong một khoảng thời gian. Khi budget hết, trả lỗi thay vì tiếp tục khuếch đại tải.

### 9.2. Circuit breaker và load shedding

Circuit breaker ngăn gọi dependency liên tục khi lỗi/latency tăng. Load shedding loại bỏ công việc ít quan trọng trước khi service cạn tài nguyên.

Có thể ưu tiên:

- Health/control plane và request quan trọng.
- Traffic trả phí hoặc tenant có reserved capacity.
- Read đơn giản trước export/report nặng.
- Request còn đủ deadline trước request gần hết hạn.

Priority phải có fairness hoặc quota riêng để nhóm thấp không bị starvation vô hạn.

## 10. Giới hạn tải cho CPU và I/O

Không phải mọi operation cần cùng concurrency.

### 10.1. CPU-bound

CPU-bound task dùng nhiều CPU trong thời gian thực thi. Tăng worker vượt số core hữu ích có thể làm context switching, cache miss và latency tăng.

Đặt CPU worker pool theo số core/CPU quota và đo CPU utilization, run queue, throttling trong container. Không dùng một pool lớn để xử lý cả CPU-heavy và blocking I/O nếu một nhóm có thể chiếm hết worker.

### 10.2. I/O-bound

I/O-bound task thường chờ network hoặc disk. Có thể có nhiều operation đồng thời hơn số core, nhưng vẫn phải giới hạn socket, connection pool, file descriptor, remote concurrency và memory.

Không đặt concurrency chỉ dựa trên số thread có thể tạo. Dependency capacity thường là giới hạn chặt hơn.

### 10.3. Connection pool là một concurrency limit khác

Nếu service có 20 database connections, 100 worker cùng query sẽ khiến 80 worker chờ acquire connection. Nếu queue/threads không có giới hạn, chúng giữ heap và deadline trong khi chờ.

Đặt application concurrency gần capacity thực tế của connection pool và các workload khác đang dùng pool. Dùng acquire timeout ngắn hơn deadline còn lại. Không tăng connection pool nếu database đã bão hòa.

### 10.4. Virtual threads không loại bỏ giới hạn tài nguyên

Virtual threads làm chi phí tạo và chờ thread thấp hơn trong nhiều workload blocking I/O. Nhưng chúng không tăng vô hạn database connections, remote API capacity, heap, socket hay CPU.

Dùng semaphore/bulkhead để giới hạn operation tới dependency ngay cả khi dùng virtual threads. Tránh tạo hàng triệu virtual thread cùng giữ payload hoặc chờ một queue không giới hạn.

## 11. Adaptive concurrency limit

Giới hạn tĩnh dễ vận hành nhưng có thể quá thấp khi hệ thống còn dư capacity hoặc quá cao khi dependency suy giảm. Adaptive concurrency điều chỉnh số operation đồng thời dựa trên tín hiệu latency/queue.

Một cách tiếp cận:

- Theo dõi latency baseline và latency hiện tại.
- Nếu latency tăng liên tục khi concurrency cao, giảm limit.
- Nếu latency ổn định và có headroom, tăng limit từ từ.
- Giới hạn min/max và tốc độ thay đổi.
- Không phản ứng quá mạnh với một spike đơn lẻ.

### 11.1. AIMD

Additive Increase, Multiplicative Decrease:

- Khi hệ thống ổn định, tăng limit từng bước nhỏ.
- Khi phát hiện congestion, nhân limit với hệ số nhỏ hơn 1.

Ví dụ, limit 20 tăng lên 21 sau một khoảng ổn định; khi latency vượt ngưỡng, giảm còn 16. Đây chỉ là ví dụ, không phải cấu hình mặc định.

### 11.2. Tín hiệu congestion

Có thể kết hợp:

- p95/p99 latency tăng so với baseline.
- Queue wait tăng.
- Timeout/rejection tăng.
- Downstream pool wait tăng.
- CPU throttling hoặc GC pause tăng.
- Remote service trả 429/503.

Chỉ dùng CPU thấp không có nghĩa còn capacity; service có thể đang chờ database hoặc network.

### 11.3. Giới hạn adaptive vẫn cần hard cap

Adaptive controller có thể sai khi metric nhiễu hoặc dependency thay đổi. Luôn có hard max theo connection, socket, memory và remote quota. Giới hạn adaptive không được vượt hard cap.

## 12. Queue discipline và fairness

FIFO đơn giản nhưng có thể gây head-of-line blocking nếu task đầu hàng chờ rất lâu. Priority queue giúp task quan trọng chạy sớm nhưng có thể làm task thấp bị starvation.

Các lựa chọn:

- FIFO cho workload đồng nhất.
- Priority queue cho nhóm có mức quan trọng khác nhau.
- Weighted fair queue cho nhiều tenant.
- Separate queue/bulkhead cho workload có latency và resource profile khác nhau.
- Coalescing cho task cùng key có thể gộp.

Mỗi queue vẫn phải bounded. Nếu có nhiều queue, tổng capacity và worker budget phải được tính chung.

### 12.1. Không để một tenant chiếm hết queue

Đặt quota theo tenant, giới hạn in-flight và fair scheduling. Nếu tenant A gửi burst lớn, tenant B vẫn cần một phần capacity được bảo đảm.

### 12.2. Queue không phải nơi lưu công việc lâu dài

Nếu công việc có thể chờ nhiều phút/giờ, dùng durable broker hoặc persistent workflow store với retention và quota riêng. In-memory executor queue chỉ dành cho thời gian chờ ngắn và công việc có deadline trong process.

## 13. Các pattern admission control

### 13.1. Reject fast

Khi không có rate token hoặc concurrency permit, từ chối ngay. Phù hợp API latency thấp và caller có thể retry có backoff.

### 13.2. Wait briefly

Chờ permit trong một khoảng nhỏ, bounded bởi request deadline. Nếu hết thời gian, reject. Không dùng blocking wait trên event-loop.

### 13.3. Queue bounded

Chấp nhận burst nhỏ vào queue có capacity. Khi đầy, reject hoặc truyền backpressure.

### 13.4. Degrade

Trả dữ liệu cache/stale được phép, bỏ field không thiết yếu, giảm chất lượng report hoặc chuyển sang chế độ read-only nếu nghiệp vụ cho phép.

### 13.5. Shed by priority

Loại request nặng hoặc ít quan trọng trước. Cần metrics riêng để biết nhóm nào bị shed và bảo đảm fairness.

## 14. Ví dụ kết hợp rate, concurrency và queue

Một API gọi dịch vụ báo cáo có thể đặt:

- Token bucket 30 cost unit/giây cho tenant.
- Global rate 200 request/giây.
- Tối đa 12 report đang chạy.
- Queue tối đa 24 report đang chờ.
- Mỗi report có deadline 2 giây.
- Payload/input size tối đa 1 MiB.

Luồng admission:

1. Xác thực tenant và request size.
2. Kiểm tra global và tenant rate quota.
3. Kiểm tra deadline còn đủ cho queue + xử lý.
4. Reserve một queue slot hữu hạn. Concurrency permit chỉ được lấy khi worker bắt đầu operation, không lấy trước khi task chờ trong queue.
5. Submit vào bounded executor.
6. Worker kiểm tra deadline lần nữa trước khi gọi dependency.
7. Gọi downstream với bulkhead và timeout riêng.
8. Khi worker lấy task khỏi executor queue, queue slot được giải phóng để nhận task tiếp theo. Worker chỉ trả concurrency permit và byte reservation sau khi operation kết thúc và không còn giữ payload/buffer.
9. Nếu bị reject, trả 429 hoặc 503 cùng mã lỗi và Retry-After khi phù hợp.

Không được giữ queue slot hoặc concurrency permit nếu submit thất bại. Nếu request timeout khi còn queued, remove/cancel task hoặc để worker bỏ qua và cleanup byte reservation; queue slot phải được giải phóng khi task bị loại khỏi queue.

## 15. Observability

Theo dõi từng lớp giới hạn để biết điểm nghẽn nằm ở đâu:

| Metric | Ý nghĩa |
|---|---|
| Accepted/rejected rate | Tốc độ request được nhận và từ chối |
| Tokens available | Số token còn lại theo bucket |
| Rate limit decisions | Số lần từ chối theo tenant/operation |
| Active concurrency | Operation đang chạy |
| Permit wait time | Thời gian chờ concurrency permit |
| Queue depth/capacity | Số task chờ và giới hạn |
| Queue wait p50/p95/p99 | Thời gian task nằm trong queue |
| Queue rejection count | Số task bị từ chối do queue đầy |
| Task expiry count | Task hết deadline trước khi chạy |
| In-flight bytes | Tổng payload/buffer đang được giữ |
| Worker utilization | Mức sử dụng worker |
| Downstream pool active/pending | Connection đang dùng và caller chờ |
| CPU, throttling, GC pause | Áp lực runtime/container |
| Retry and circuit state | Tải phát sinh do retry và trạng thái dependency |
| Shed/degraded request count | Công việc bị loại hoặc giảm chất lượng |

### 15.1. Dấu hiệu queue quá lớn

- Queue depth tăng nhưng throughput không tăng.
- Queue wait chiếm phần lớn end-to-end latency.
- Nhiều task hết deadline trước khi chạy.
- Heap tăng theo queue depth.
- Khi backend phục hồi, queue drain tạo thêm burst.

### 15.2. Dấu hiệu concurrency quá cao

- Downstream pool wait tăng.
- Remote service trả 429/503 hoặc latency tăng.
- Socket/file descriptor usage cao.
- CPU context switching hoặc GC tăng.
- Throughput không tăng dù active workers tăng.

### 15.3. Dấu hiệu rate limit quá thấp

- Rejection tăng dù worker và dependency còn headroom.
- Queue luôn rỗng và worker utilization thấp.
- Caller bị throttle ở thời điểm tải bình thường.

Điều chỉnh dựa trên load test và SLO, không chỉ tăng limit khi thấy rejection.

## 16. Kiểm thử overload và backpressure

Kiểm thử phải chứng minh hệ thống giữ được giới hạn khi arrival rate vượt service capacity.

Các tình huống:

- Arrival thấp hơn capacity: không có rejection bất thường.
- Burst ngắn vượt rate: token bucket cho phép đúng burst budget.
- Sustained overload: active concurrency không vượt max.
- Queue đầy: rejection có kiểm soát, heap không tăng vô hạn.
- Backend chậm: permit wait và queue wait bị giới hạn bởi deadline.
- Một tenant flood: tenant khác vẫn có reserved/fair capacity.
- Task hết deadline trong queue: worker không gọi dependency cho task hết hạn.
- Executor reject: semaphore và byte permit được trả lại.
- Caller cancel: operation cleanup đúng, không release permit quá sớm.
- Retry storm: retry budget và backoff ngăn khuếch đại tải.
- Virtual threads: số operation tới dependency vẫn nằm trong hard concurrency cap.
- Multi-replica: local quota không vượt global budget quá mức đã chấp nhận.
- Shutdown: queue và task đang chạy được drain/cancel theo deadline.

## 17. Các lỗi thường gặp

- **Chỉ rate limit:** request rate thấp nhưng operation chậm vẫn làm concurrency tăng.
- **Chỉ concurrency limit:** queue chờ vô hạn vẫn giữ heap.
- **Chỉ bounded queue:** producer có thể liên tục đẩy task và làm queue luôn đầy.
- **Dùng queue lớn để tăng throughput:** latency và memory tăng mà service rate không đổi.
- **Dùng blocking acquire trên event loop:** chặn cả event loop.
- **CallerRuns trên callback thread:** làm chậm nhận I/O hoặc broker delivery.
- **Không cleanup khi rejection:** permit, buffer hoặc lease bị leak.
- **Release permit khi caller timeout:** operation nền vẫn chiếm resource.
- **Retry mọi lỗi:** overload được khuếch đại.
- **Local quota coi như global quota:** nhiều replica nhân tổng rate.
- **Limiter key cardinality vô hạn:** limiter tự trở thành memory leak.
- **Chỉ giới hạn số task:** payload lớn làm byte budget vượt.
- **Virtual threads không cần concurrency limit:** downstream vẫn hữu hạn.
- **Adaptive limit không có hard cap:** controller có thể vượt resource budget.
- **Không có fairness:** một tenant chiếm toàn bộ worker/queue.
- **Không đo queue wait:** chỉ nhìn queue depth nên bỏ lỡ latency.

## 18. Quy trình thiết kế load limit

**1. Đo service capacity.** Xác định throughput ổn định và p95/p99 latency khi CPU, memory và dependency còn trong SLO.

**2. Xác định hard resource budgets.** Tính worker, connection, socket, file descriptor, heap/direct memory và downstream quota.

**3. Đặt concurrency limit.** Đặt ở resource boundary và theo từng dependency/operation class.

**4. Đặt rate limit.** Chọn thuật toán theo burst, quota window và phạm vi global/tenant/user.

**5. Đặt queue capacity.** Tính từ sustainable throughput và queue wait budget; giữ queue ngắn và bounded.

**6. Đặt byte budget.** Giới hạn payload, buffer và object graph đang chờ/đang xử lý.

**7. Chọn overload policy.** Reject, wait briefly, coalesce, degrade hoặc shed theo priority.

**8. Truyền deadline và backpressure.** Không giữ request/task sau khi deadline hết; không block event loop.

**9. Giới hạn retry.** Backoff, jitter, retry budget và circuit breaker.

**10. Kiểm thử burst và sustained overload.** Xác minh limit không vượt và recovery không tạo queue-drain storm.

**11. Theo dõi và điều chỉnh.** Dùng queue wait, rejection, active concurrency, resource usage và SLO để thay đổi từng bước.

## 19. Checklist vận hành

- [ ] Rate limit, concurrency limit và queue capacity được cấu hình riêng.
- [ ] Rate limiter có scope global, tenant/user hoặc operation phù hợp.
- [ ] Token bucket có burst capacity và refill rate rõ ràng.
- [ ] Local limiter không bị nhầm với global quota qua nhiều replica.
- [ ] Limiter state/cardinality có giới hạn.
- [ ] Concurrency permit đặt đúng resource boundary.
- [ ] Permit được release sau cleanup thực tế, kể cả exception/cancellation.
- [ ] Executor worker count và queue capacity đều hữu hạn.
- [ ] Queue capacity phù hợp latency budget và payload size.
- [ ] Có byte budget cho payload/buffer đang chờ.
- [ ] Rejection policy không làm mất task âm thầm.
- [ ] CallerRuns/Blocking không chạy trên event-loop hoặc callback thread quan trọng.
- [ ] Backpressure được truyền qua các stage trong pipeline.
- [ ] Queue task có deadline và task hết hạn được loại trước khi gọi dependency.
- [ ] Downstream bulkhead không vượt connection/API capacity.
- [ ] Retry có backoff, jitter, deadline và retry budget.
- [ ] Có load shedding/fallback cho overload.
- [ ] Virtual threads vẫn nằm sau concurrency limit.
- [ ] Adaptive limit luôn nằm trong hard resource cap.
- [ ] Metrics bao gồm rate, concurrency, queue wait, rejection, bytes và downstream pool.
- [ ] Đã kiểm thử burst, sustained overload, tenant fairness, cancellation và shutdown.

Rate limit kiểm soát tốc độ đến, concurrency limit kiểm soát số operation đang chiếm tài nguyên, còn bounded queue giới hạn công việc được phép chờ. Ba cơ chế phải đi cùng byte budget, deadline và overload policy. Khi queue đầy, hệ thống cần từ chối hoặc truyền backpressure thay vì tiếp tục giữ task trong heap. Đo queue wait, active concurrency, rejection, downstream pool và memory giúp điều chỉnh các giới hạn theo năng lực thực tế mà vẫn giữ latency trong SLO.
