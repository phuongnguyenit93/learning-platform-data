# Mô phỏng Redis lỗi và bảo vệ cơ sở dữ liệu khỏi quá tải

## 1. Mục tiêu bài thực hành

Trong **DATA_CACHING**, cache giúp **giảm độ trễ và tải nguồn dữ liệu** nhưng vẫn phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Bài thực hành này mô phỏng một sự cố phổ biến: Redis không thể phục vụ requests, ứng dụng chuyển sang đọc database, rồi chính database bị quá tải vì lưu lượng vốn được cache hấp thụ.

Bạn sẽ thực hành thiết kế và điều hành một kịch bản end-to-end gồm:

- Nhận biết Redis **ERROR/TIMEOUT** khác cache **MISS**.
- Tính mức tải database khi cache mất tác dụng và dự đoán điểm quá tải.
- Bảo vệ database bằng **bulkhead, concurrency limit, rate limit, circuit breaker, deadline và load shedding**.
- Xử lý cache stampede/thundering herd khi Redis hồi phục hoặc keys đồng loạt hết hạn.
- Giữ đúng **tenant scope, source version, invalidation và stale-data budget** khi dùng Caffeine L1 + Redis L2.
- Phục hồi theo từng bước, warm hot keys có giới hạn và đo lại SLO.
- Diễn tập các tình huống lỗi bằng test/proxy cô lập, không phá cache dùng chung.

Đây là bài **mô phỏng có hướng dẫn**. Các con số, ngưỡng, tên metric, Java snippets và topology là dữ liệu huấn luyện; phải đo và hiệu chỉnh theo hệ thống thực tế trước khi triển khai production.

## 2. Kết quả cần đạt

Sau bài này, người học có thể:

1. Phân biệt Redis không phản hồi, Redis trả MISS và source trả NOT_FOUND.
2. Tính source QPS theo HIT rate, traffic và số lần retry/coalescing.
3. Đặt giới hạn đồng thời và tốc độ gọi DB khi cache outage.
4. Giải thích vì sao fallback không giới hạn có thể biến lỗi Redis thành outage DB.
5. Chọn policy stale/bypass/fail-fast theo loại dữ liệu.
6. Dùng Caffeine local có kiểm soát và hiểu mỗi JVM có một bản sao riêng.
7. Dùng Spring Cache/Redis cache manager với TTL, error handling và key scope rõ.
8. Phát hiện stampede, hot key, TTL wave, connection pool exhaustion và source saturation.
9. Khôi phục Redis và traffic dần, không tạo cold-cache storm.
10. Định nghĩa tiêu chí kết thúc incident bằng số liệu về API, Redis, database và freshness.

## 3. Bối cảnh hệ thống mô phỏng

Một dịch vụ catalog có 8 replicas Spring Boot. Các API đọc chi tiết sản phẩm và danh sách phổ biến. Mỗi replica có Caffeine L1; Redis shared là L2; PostgreSQL là nguồn có thẩm quyền.

~~~mermaid
flowchart TD
    U["Clients / API Gateway"] --> A["8 Spring Boot replicas"]
    A --> L1{"Caffeine L1 per JVM"}
    L1 -->|"HIT"| R["Response"]
    L1 -->|"MISS"| L2{"Redis L2 shared"}
    L2 -->|"HIT"| F["Fill L1 with bounded TTL"]
    F --> R
    L2 -->|"MISS"| DB["PostgreSQL source"]
    L2 -->|"ERROR/TIMEOUT"| G{"Fallback policy"}
    G -->|"Permit + deadline"| DB
    G -->|"No permit / unsafe stale"| S["Fail fast / load shed"]
    DB --> P["Version-guarded cache fill"]
    P --> L2
    P --> L1
    W["Product update transaction"] --> DB
    DB --> O["Outbox / after-commit invalidation"]
    O --> L2
    O --> A
~~~

**Vai trò từng tầng:**

| Thành phần | Trách nhiệm | Giới hạn |
| --- | --- | --- |
| Caffeine L1 | Giảm round-trip Redis trong cùng JVM | Mỗi replica có bản sao và TTL riêng |
| Redis L2 | Cache dùng chung giữa replicas | Có thể timeout, failover, eviction hoặc mất kết nối |
| PostgreSQL | Nguồn dữ liệu có thẩm quyền | Có connection/QPS/CPU budget hữu hạn |
| API gateway | Deadline, admission và rate limits đầu vào | Không thay bulkhead ở source client |
| Outbox/event consumer | Phát invalidation sau commit | Có delivery lag/retry; không nguyên tử với mọi L1 |
| Metrics/tracing | Nhìn thấy tác động và tiến trình phục hồi | Phải phân biệt HIT/MISS/ERROR và tránh PII labels |

**Giả định quan trọng:** cache là bản sao có thể tái tạo. Redis outage không làm mất dữ liệu gốc trong PostgreSQL. Nếu ứng dụng đang dùng Redis làm distributed lock, session, queue hoặc dữ liệu có thẩm quyền thì đó là một sự cố khác, cần runbook riêng.

## 4. Workload và baseline trước sự cố

Sử dụng bộ số liệu giả định sau cho các phép tính:

| Chỉ số | Baseline |
| --- | ---: |
| API read traffic | 8.000 requests/s |
| Caffeine L1 HIT trên tổng requests | 70% |
| Redis L2 HIT trên số requests còn lại tới L2 | 75% |
| Source DB read QPS | 600 reads/s (xấp xỉ) |
| DB safe read budget | 1.200 reads/s |
| DB connection pool cho read path | 120 connections |
| Average source query duration | 40 ms |
| API target p95 | 150 ms |
| API target p99 | 300 ms |
| Source read deadline | 120 ms |
| Redis operation budget | 35 ms |
| Cache value TTL | 5 phút (ví dụ) |

Effective HIT của cả hai tầng:

\[
h=0.70+(1-0.70)\times0.75=0.925=92.5\%.
\]

Số requests tới DB theo mô hình đơn giản:

\[
Q_{\mathrm{DB}}=8000\times(1-0.925)=600\ \mathrm{reads/s}.
\]

DB safe budget 1.200 reads/s có khoảng dư cho workload khác, writes và biến động; **không có nghĩa toàn bộ 1.200 QPS được cấp riêng cho cache fallback**.

Để tránh nhầm, luôn ghi rõ mẫu số:
- L1 HIT / tất cả API reads.
- L2 HIT / requests đã MISS L1 và thực sự gọi Redis.
- Effective HIT / tất cả API reads.
- Source load QPS / số lần query thực tế tới DB.

Không cộng 70% + 75% thành 145%. Không lấy Redis server `keyspace_hits` chia cho HTTP requests nếu các requests có L1 HIT và bypass.

## 5. Kịch bản Redis outage

Lúc 10:00, Redis primary mất kết nối trong khi traffic vẫn ở 8.000 reads/s. Ứng dụng có cấu hình lỗi: Redis timeout bị xử lý như cache MISS và mọi request gọi database.

~~~text
10:00:00 Redis GET latency/error tăng.
10:00:05 Cache ERROR bị tính nhầm thành MISS.
10:00:10 8 replicas đồng loạt fallback PostgreSQL.
10:00:20 DB read QPS vượt safe budget.
10:00:30 Connection pool wait và query latency tăng.
10:00:45 API p99/5xx tăng, client/gateway bắt đầu retry.
10:01:00 Retry traffic tiếp tục khuếch đại tải DB.
~~~

Nếu Caffeine L1 còn hoạt động và vẫn HIT 70%, chỉ 30% traffic tới Redis. Nhưng nếu L1 cũng bị clear, restart, expire hoặc bypass, toàn bộ 8.000 requests có thể tới fallback. Vì vậy, bài thực hành sẽ chạy ít nhất hai biến thể:

- **Biến thể A:** Redis lỗi, L1 còn HIT theo baseline.
- **Biến thể B:** Redis lỗi đồng thời L1 cold/disabled/expired.

Không giả định hai biến thể có cùng source QPS.

## 6. Phân biệt HIT, MISS, ERROR và NOT_FOUND

Đây là điểm quyết định của bài thực hành:

| Kết quả | Ý nghĩa | Có gọi source không? | Có cache NOT_FOUND không? |
| --- | --- | --- | --- |
| L1 HIT | Có value local còn hợp lệ | Không | Không |
| L1 MISS | Không có entry local hợp lệ | Có thể gọi L2 | Không |
| Redis HIT | Redis trả value thành công | Không | Theo policy value |
| Redis MISS | Redis truy vấn thành công nhưng key không có | Có thể gọi source | Không mặc định |
| Redis ERROR/TIMEOUT | Không xác định được cache result | Theo fallback policy có giới hạn | **Không** |
| Source NOT_FOUND | Nguồn trả kết quả không tồn tại có thẩm quyền | Không cần đọc lại | Có thể negative-cache theo policy |
| Source ERROR/TIMEOUT | Không xác định được resource có tồn tại hay không | Retry/breaker theo policy | **Không** |

Một timeout không có nghĩa key không tồn tại. Nếu `CacheErrorHandler` hoặc adapter biến Redis exception thành `null`, caller có thể không phân biệt được ERROR và MISS rồi làm database overload.

**Quy tắc:** chỉ cache kết quả âm khi source đã trả NOT_FOUND hợp lệ, có TTL ngắn và có invalidation khi INSERT/restore visibility. Không cache timeout, 5xx, connection refused hoặc lỗi deserialize thành NOT_FOUND.

## 7. Tính tải database khi Redis và L1 lỗi

Tính theo ba trường hợp:

**Baseline:** effective HIT 92,5%.

\[
Q_{\mathrm{DB,baseline}}=8000\times0.075=600.
\]

**Redis outage, L1 còn HIT 70%:** 30% requests phải fallback DB.

\[
Q_{\mathrm{DB,L1-only}}=8000\times0.30=2400.
\]

Mức này gấp:

\[
2400/600=4\ \text{lần baseline}
\]

và gấp 2 lần safe budget 1.200 reads/s.

**Redis outage, L1 cold hoặc disabled:** mọi request có thể fallback.

\[
Q_{\mathrm{DB,cold}}=8000\ \mathrm{reads/s}.
\]

Mức này gấp 13,33 lần baseline và 6,67 lần safe budget.

Đây là ước lượng khi mỗi request fallback tạo đúng một source read. Thực tế có thể:
- **Cao hơn** vì retries, nhiều queries trên một request, duplicate loaders và background refresh.
- **Thấp hơn** nhờ request coalescing, local cache hits, request rejection hoặc load shedding.
- Khác nhau theo query cost: 1.000 simple index lookups không tương đương 1.000 expensive joins.

Khi làm lab, đo **QPS thực tại DB**, không chỉ nhân traffic với một tỷ lệ cache giả định.

## 8. Little’s Law: pool exhaustion xảy ra nhanh thế nào?

Với source query duration trung bình 40 ms và 2.400 reads/s, số queries trung bình đang in-flight theo Little’s Law:

\[
L=\lambda W=2400\times0.040=96.
\]

Nếu DB pool có 120 connections, chỉ còn khoảng 24 connections cho biến động, writes, jobs và các request khác. Khi query latency tăng lên 100 ms:

\[
L=2400\times0.100=240.
\]

Nhu cầu concurrency ước tính vượt pool 120; requests phải chờ, hết deadline hoặc timeout. Pool wait tăng còn làm thời gian request dài hơn, khiến in-flight requests tích tụ.

Với 8.000 reads/s và 40 ms:

\[
L=8000\times0.040=320.
\]

Tăng pool lên 320 **không tự làm database xử lý nhanh hơn**. Nó có thể tăng concurrent queries và làm CPU/IO/locks quá tải nặng hơn. Pool size phải theo capacity của DB, không theo số lượng requests đang chờ.

## 9. Mục tiêu an toàn khi chạy mô phỏng

Các mục tiêu minh họa:

| Mục tiêu | Ngưỡng lab | Hành động khi vi phạm |
| --- | ---: | --- |
| Source DB read QPS | ≤ 1.000/s cho fallback | Shed requests/giảm admission |
| Source in-flight reads | ≤ 80 | Bulkhead từ chối permit mới |
| Source query p95 | ≤ 100 ms | Giảm tải, kiểm tra DB |
| API p95 | ≤ 150 ms nếu khả thi | Báo degraded, không retry vô hạn |
| API p99 | ≤ 300 ms nếu khả thi | Deadline/fail fast |
| Redis errors | Tách metric, không tính MISS | Breaker và incident |
| Stale public content | Trong hard stale budget được duyệt | Bypass stale khi vượt |
| Permission/checkout | Không dùng stale | Authoritative gate/fail closed |

Những con số này chỉ dùng cho workload của bài. Production cần xác định budget từ load test, DB capacity, SLO và workload khác. **Mục tiêu đầu tiên trong outage là giữ database dưới ngưỡng an toàn**, ngay cả khi một phần API phải trả 503 hoặc dữ liệu public stale trong policy.
## 10. Thiết kế fallback: bảo vệ nguồn trước khi gọi DB

Một đường fallback phải có **giới hạn cứng** ở ngay source client. Circuit breaker chỉ ngừng gọi backend đang lỗi; nó không tự giới hạn số requests chuyển xuống DB. Vì vậy cần kết hợp:

- **Bulkhead/semaphore:** giới hạn số source loads đồng thời.
- **Rate limiter:** giới hạn số source reads mỗi giây.
- **Request deadline:** không cho cache wait + source wait vượt ngân sách HTTP.
- **Circuit breaker:** ngừng gọi Redis liên tục khi đang fail; dùng half-open probes hữu hạn khi thử hồi phục.
- **Load shedding:** từ chối sớm khi hết permit/budget.
- **Single-flight:** gộp nhiều loads cùng key trong phạm vi hỗ trợ.
- **Bounded retries:** retry ít lần, có backoff/jitter và chỉ trong deadline còn lại.

~~~mermaid
flowchart TD
    A["Incoming read"] --> B{"L1 HIT?"}
    B -->|"Yes"| R["Return"]
    B -->|"No"| C{"Redis breaker permits?"}
    C -->|"Yes"| D["Redis GET within budget"]
    C -->|"No"| E["Treat as cache unavailable"]
    D --> F{"HIT / MISS / ERROR"}
    F -->|"HIT"| R
    F -->|"MISS"| G["Source admission"]
    F -->|"ERROR"| E
    E --> G
    G --> H{"Rate + bulkhead + deadline permit?"}
    H -->|"No"| I["Fail fast / load shed"]
    H -->|"Yes"| J["Authoritative source read"]
    J --> K["Version-guarded fill if safe"]
    K --> R
~~~

**Không để circuit breaker mở rồi bypass thẳng tới DB cho mọi request.** Nếu 8.000 requests/s đều đi qua một breaker Redis rồi gọi DB, DB vẫn nhận 8.000 QPS. Fallback admission là hàng rào riêng.

## 11. Chọn số permit từ capacity, không từ số replicas

Giả sử lab cho phép tối đa 80 source reads in-flight và 1.000 source reads/s. Nếu average query duration 40 ms:

\[
80/0.040=2000\ \mathrm{reads/s}
\]

là concurrency-limited theoretical throughput nếu query luôn giữ đúng 40 ms; rate limiter 1.000/s vẫn là giới hạn thấp hơn. Khi query duration tăng 100 ms, 80 permits chỉ tương đương 800 reads/s theo mô hình ổn định.

Một cấu hình minh họa:
- Global source budget: 1.000 reads/s.
- Per-instance concurrency: 10 permits × 8 replicas = 80.
- Per-instance rate budget: 125 reads/s × 8 = 1.000.
- Read deadline: 120 ms, gồm thời gian queue/borrow/query.
- DB pool: 120, nhưng chỉ cấp tối đa 80 permits cho cache fallback để dành capacity cho writes và workload khác.

**Cảnh báo:** per-instance limit không luôn bằng global limit. Nếu autoscaling từ 8 lên 20 replicas mà mỗi instance vẫn có 10 permits và 125 reads/s, global ceiling tăng lên 2.500 reads/s. Dùng một trong các cách:
- Global distributed rate limiter có semantics/availability được hiểu rõ.
- Dynamic per-instance budget dựa trên số replicas và capacity.
- Gateway/admission layer chung trước source.
- DB proxy/pooler hoặc source-side resource quota.

Không dùng Redis làm global rate limiter duy nhất nếu Redis đang là điểm lỗi của bài. Khi coordinator unavailable, cần local emergency ceiling bảo vệ DB.

## 12. Spring Boot: bulkhead và semaphore ở source boundary

Đặt giới hạn gần **nơi thực hiện DB query**, để mọi đường gọi đều chịu cùng budget. Ví dụ Java thuần dùng semaphore:

~~~java
public final class BoundedSourceReader {
    private final Semaphore permits = new Semaphore(10);
    private final ProductRepository repository;

    public BoundedSourceReader(ProductRepository repository) {
        this.repository = repository;
    }

    public ProductSnapshot read(String tenantId, String productId,
                                Duration waitBudget) {
        boolean acquired;
        try {
            acquired = permits.tryAcquire(
                    waitBudget.toMillis(), TimeUnit.MILLISECONDS);
        } catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            throw new SourceOverloadedException("Interrupted waiting for source permit", ex);
        }

        if (!acquired) {
            throw new SourceOverloadedException("Source bulkhead is full");
        }

        try {
            return repository.load(tenantId, productId);
        } finally {
            permits.release();
        }
    }
}
~~~

Đây là ví dụ minh họa:
- Semaphore là **per instance**; nhân với số replicas để ra global concurrency tối đa.
- Wait budget phải nằm trong HTTP deadline còn lại; không block lâu.
- Permit bao trùm toàn bộ thời gian giữ source resource. Nếu repository trả reactive/async result, không release permit ngay khi method trả publisher; release khi operation thực sự complete/cancel.
- DB connection pool và bulkhead phải được phối hợp. Không đặt bulkhead 200 khi pool/DB chỉ chịu được 80 concurrent reads.
- Exception overload cần được map sang response có chủ đích (thường 503/429 tùy contract), không biến thành NOT_FOUND.

Một lựa chọn khác là Resilience4j Bulkhead/RateLimiter/CircuitBreaker. Cấu hình cần xác định:
- `maxConcurrentCalls`, `maxWaitDuration`.
- Rate limit theo đơn vị thời gian và refresh period.
- Failure/slow-call thresholds, open duration, half-open permitted calls.
- Retry count, retryable exceptions và jitter.
- Metric tags bounded theo source operation.

**Không xếp retry bên ngoài bulkhead mà không kiểm soát**: mỗi retry có thể xin permit mới và khuếch đại QPS. Thường retry phải nằm trong cùng deadline và admission policy.

## 13. Pseudocode tổng thể với remaining deadline

~~~java
ReadResult readProduct(ReadRequest request, Deadline deadline) {
    authorize(request);

    ProductSnapshot l1 = localCache.getIfPresent(request.key());
    if (l1 != null && l1.isFreshEnough()) {
        return ReadResult.hit("L1", l1);
    }

    CacheReadResult l2 = redisCache.getWithin(
            request.key(), deadline.remaining());

    if (l2.isHit()) {
        localCache.put(request.key(), l2.value(), boundedL1Ttl());
        return ReadResult.hit("L2", l2.value());
    }

    if (l2.isError()) {
        metrics.cacheError("L2");
        // ERROR không được đổi thành MISS; chỉ tiếp tục nếu fallback policy cho phép.
    }

    if (request.minimumVersion() != null) {
        // Không trả cache thấp hơn phiên bản caller yêu cầu.
    }

    if (!sourceRateLimiter.tryAcquire() ||
        !sourceBulkhead.tryAcquire(deadline.remaining())) {
        return failFastOrEligibleStale(request);
    }

    try {
        SourceSnapshot source = repository.loadWithVersion(request);
        cachePublisher.putIfCurrent(request.key(), source);
        return ReadResult.source(source);
    } finally {
        sourceBulkhead.release();
    }
}
~~~

Đây là pseudocode minh họa, không phải Java compile-ready: API `Deadline`, `CacheReadResult`, permit lifetime và release phải được hiện thực nhất quán. Trong code thật, nếu rate permit được cấp nhưng bulkhead không lấy được, không có tài nguyên nào cần release cho rate token (tùy limiter); nếu dùng reservation-based limiter thì phải hoàn tác theo API.

**Điểm cần giữ:**
- Authorization xảy ra trước cache HIT.
- ERROR và MISS là outcomes riêng.
- Mọi operation dùng **remaining deadline**, không reset timeout ở từng tầng.
- Source fallback chịu rate/concurrency limits.
- Cache fill có version guard.
- Permit được release đúng lúc operation hoàn tất.
- NOT_FOUND chỉ đến từ source result có thẩm quyền.

## 14. Circuit breaker: ngắt Redis calls nhưng vẫn kiểm soát fallback

Một breaker Redis có thể theo dõi timeout/connection errors. Khi OPEN:
- Không gửi mỗi request một Redis GET chắc chắn lỗi.
- Chuyển sang fallback policy đã được source-protected.
- Dùng half-open probe nhỏ để kiểm tra Redis.
- Đóng breaker khi đủ probes thành công và latency trở lại budget.

Một policy mẫu:

| State | Redis calls | Source fallback |
| --- | --- | --- |
| CLOSED | Theo request budget | Chỉ khi Redis MISS/ERROR theo policy |
| OPEN | Bypass Redis tạm thời | Vẫn qua source rate limiter + bulkhead |
| HALF_OPEN | Chỉ N probes đồng thời | Requests khác theo stale/fail-fast/source policy |
| RECOVERED | Traffic tăng dần | Giữ source protection trong warm-up |

**Không coi breaker OPEN là lý do để tắt mọi cache** nếu Caffeine L1 vẫn hợp lệ. Cũng không để mỗi replica tự mở/đóng breaker theo ngưỡng khác nhau mà không hiểu tổng source QPS. Một số instance có thể thấy Redis healthy trong khi node/slot khác vẫn lỗi.

## 15. Caffeine L1 khi Redis L2 lỗi

Caffeine local có thể tiếp tục giảm DB load khi Redis không khả dụng, nhưng chỉ với entries:
- Đã được nạp trước khi outage.
- Còn trong TTL/hard stale budget.
- Đúng tenant/visibility/locale scope.
- Không bị invalidation/revocation cần áp dụng ngay.
- Có schema/version tương thích với code đang chạy.

**Không clear Caffeine L1 ngay khi Redis lỗi** nếu entries public còn hợp lệ; điều đó có thể đẩy toàn bộ traffic xuống source. Nhưng cũng không giữ stale vô thời hạn để cứu HIT rate.

Một bảng policy minh họa:

| Dữ liệu | L1 trong Redis outage | Hành động |
| --- | --- | --- |
| Mô tả sản phẩm public | Có thể phục vụ trong hard stale budget | Gắn tuổi dữ liệu/đo stale |
| Danh mục public | Có thể nếu visibility/version hợp lệ | TTL và generation guard |
| Search page | Tùy index generation | Không dùng g7 dưới namespace g8 |
| Giá tham khảo | Tùy, phải phân biệt với giá chốt | Hiển thị timestamp nếu cần |
| Quyền/entitlement | Không dùng bản stale sau revoke | Authoritative check/fail closed |
| Checkout/inventory | Không dùng L1 để chốt quyết định | DB transaction/reservation |

Caffeine không tự nhận Redis DEL từ JVM khác. Nếu có invalidation fanout, cần theo dõi delivery lag và reconciliation; khi không thể chứng minh L1 còn đúng, bypass **riêng region liên quan** theo policy.

## 16. Cache stampede: một cache MISS có thể tạo nhiều DB queries

Khi Redis lỗi, L1 cold hoặc TTL đồng loạt hết hạn, nhiều requests có thể cùng tải một key. Giả sử một hot key nhận 2.000 requests/s trên 8 JVM; nếu mỗi request tự gọi DB, một key tạo 2.000 source reads/s dù database chỉ cần một snapshot.

Biện pháp kết hợp:
- **Single-flight per JVM:** chỉ một loader cho cùng key trong một instance.
- **Bounded global source concurrency:** giới hạn tổng loads qua các instances.
- **TTL jitter:** phân tán thời điểm expire.
- **Stale-while-revalidate:** chỉ với dữ liệu cho phép stale.
- **Prewarm hot set:** QPS/concurrency thấp, theo thứ tự ưu tiên.
- **Admission control:** không cache mọi query long-tail.
- **Versioned publish:** loader cũ không ghi đè generation mới.

Lock Redis có thể giảm duplicate loaders nhưng nếu Redis chính là thành phần đang lỗi, không dựa vào lock đó để bảo vệ DB. **Source bulkhead vẫn là hàng rào cuối**.

## 17. Single-flight và giới hạn ở nhiều JVM

Trong một JVM, một map of in-flight futures hoặc cache loader có thể gom cùng key. Nhưng 8 replicas có thể vẫn chạy tối đa 8 loaders cho cùng key (một loader mỗi replica). Nếu cần ít hơn, có thể dùng distributed coordination hoặc source-level query coalescing; phải cân nhắc failure modes.

~~~mermaid
flowchart TD
    A["Requests for same key"] --> B["JVM A single-flight"]
    A --> C["JVM B single-flight"]
    A --> D["JVM C single-flight"]
    B --> E["At most one loader in A"]
    C --> F["At most one loader in B"]
    D --> G["At most one loader in C"]
    E --> H["Global source bulkhead"]
    F --> H
    G --> H
    H --> I["DB capacity remains bounded"]
~~~

Single-flight giảm duplicate work cho **cùng key trong phạm vi một process**; bulkhead bảo vệ DB khỏi tổng số keys/loaders trên toàn fleet. Hai cơ chế bổ sung nhau.

## 18. TTL jitter và refresh scheduling

Nếu 100.000 entries được ghi cùng đợt với TTL đúng 300 giây, chúng có thể hết hạn gần nhau. Một jitter minh họa:

\[
TTL_{\mathrm{effective}}=TTL_{\mathrm{base}}+U(-j,+j)
\]

Trong đó \(U\) là phân bố ngẫu nhiên đều, \(j\) là biên jitter được chọn sao cho **thời gian sống ngắn nhất vẫn nằm trong freshness budget**.

Ví dụ base 300 giây, jitter ±30 giây tạo TTL khoảng 270–330 giây. Không áp jitter khiến entry sống **lâu hơn hard freshness limit**. Với permission/price-sensitive data, TTL không thay invalidation/authoritative check.

Không jitter ngẫu nhiên độc lập giữa các tầng theo cách làm L1 giữ value lâu hơn L2/source budget. Khi fill L1 từ L2, TTL L1 nên bị giới hạn bởi **remaining freshness age**, không đơn giản luôn là 30 giây mới.

## 19. Negative caching và cache penetration

Một client có thể gửi liên tục các product IDs không tồn tại, khiến Redis MISS và DB query lặp. Negative caching có thể giảm tải nhưng phải phân biệt:
- Source trả **NOT_FOUND có thẩm quyền**.
- Source timeout/DB error.
- Request không được authorize.
- Resource mới được INSERT hoặc visibility thay đổi.

Policy minh họa:
- Chỉ cache marker NOT_FOUND có TTL ngắn (ví dụ 10–20 giây trong lab).
- Key phải chứa tenant/scope nếu tồn tại phụ thuộc tenant.
- INSERT/restore product phải invalidate negative entry.
- Không cache 401/403/5xx/timeout thành NOT_FOUND.
- Rate limit các ID/query bất thường ở edge.
- Không log raw user input nếu có thể chứa dữ liệu cá nhân.

Negative cache giảm penetration nhưng **không thay validation và authorization**. Một key thiếu tenant có thể khiến NOT_FOUND của tenant A che mất record hợp lệ của tenant B.
## 20. Cấu hình Spring Cache/Redis cho regions có TTL rõ

Spring Cache là abstraction cho annotation và cache managers; nó **không tự định nghĩa fallback policy khi Redis outage**. Cần cấu hình region allowlist, TTL, serializer và error handling theo version Spring Boot/Spring Data Redis đang dùng.

Ví dụ minh họa với Spring Data Redis:

~~~java
@Configuration
@EnableCaching
public class CacheConfiguration {
    @Bean("redisCacheManager")
    CacheManager redisCacheManager(RedisConnectionFactory connectionFactory) {
        RedisCacheConfiguration base =
            RedisCacheConfiguration.defaultCacheConfig()
                .disableCachingNullValues()
                .computePrefixWith(name -> "dc:prod:catalog:" + name + "::");

        Map<String, RedisCacheConfiguration> regions = Map.of(
            "productDetailV3", base.entryTtl(Duration.ofMinutes(5)),
            "catalogSearchPageV5", base.entryTtl(Duration.ofSeconds(45)),
            "categoryCountV2", base.entryTtl(Duration.ofSeconds(30))
        );

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(regions)
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

Lưu ý:
- Region names là **allowlist hữu hạn**, không lấy từ HTTP input.
- Prefix môi trường/service phải lấy từ config được validate; ví dụ hardcode `prod` chỉ để minh họa.
- TTL là policy cho entries mới theo cache manager; đổi config không nhất thiết rút ngắn TTL của entries cũ đã tồn tại.
- Cần cấu hình serializer/schema an toàn và tương thích; ví dụ trên chưa cấu hình serializer production.
- `disableCreateOnMissingCache()` phụ thuộc Spring Data Redis version; xác minh API thực tế.
- Prefix không tạo quota memory độc lập trong Redis.

Trong service, chỉ định manager tường minh:

~~~java
@Cacheable(
    cacheNames = "productDetailV3",
    cacheManager = "redisCacheManager",
    key = "@productCacheKeys.forProduct(#p0, #p1)",
    unless = "#result == null"
)
public ProductSnapshot read(String trustedTenant, String productId) {
    return repository.load(trustedTenant, productId);
}
~~~

Đoạn code minh họa yêu cầu bean `productCacheKeys` canonicalize trusted tenant scope và product ID. Authorization phải diễn ra trước cached method; một cache HIT có thể bỏ qua method body.

## 21. Caffeine L1: giữ policy local và memory bounded

Một cấu hình Caffeine minh họa:

~~~java
@Bean("caffeineLocalManager")
CacheManager caffeineLocalManager() {
    CaffeineCacheManager manager = new CaffeineCacheManager();
    manager.setCacheNames(List.of(
        "productHotLocalV3",
        "publicFeatureLocalV1"
    ));
    manager.setCaffeine(Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofSeconds(30))
        .recordStats());
    manager.setAllowNullValues(false);
    return manager;
}
~~~

Các điểm cần xác minh:
- `maximumSize(5_000)` là giới hạn entry count theo eviction policy, **không phải 5.000 bytes**.
- `expireAfterWrite(30s)` áp dụng cho cache instance trong mỗi JVM.
- 8 replicas có thể giữ 8 bản sao local; heap cost nhân theo replicas và overlap values.
- Nếu mỗi region cần TTL/capacity khác nhau, không dùng một builder chung rồi tưởng từng region có policy riêng. Cấu hình native caches hoặc managers phù hợp.
- `recordStats()` cần được nối vào metrics; không tự tạo HTTP p99.
- L1 invalidation phải có fanout/reconciliation nếu freshness contract yêu cầu.

Không bật L1 cho mọi search query chỉ vì đã có Caffeine. Query cardinality cao có thể gây churn, GC và giữ các trang ít được dùng.

## 22. Xử lý CacheErrorHandler: phân loại lỗi và không nuốt lỗi nghiệp vụ

Spring `CacheErrorHandler` có thể giúp định nghĩa behavior khi cache backend lỗi. Nhưng **nuốt mọi exception** rồi tiếp tục source fallback không đủ an toàn: phải có source bulkhead/rate limit và phân biệt operation/read/write.

Pseudocode khái niệm:

~~~java
public final class BoundedCacheErrorHandler implements CacheErrorHandler {
    @Override
    public void handleCacheGetError(
            RuntimeException exception, Cache cache, Object key) {
        metrics.cacheError(cache.getName(), "get");
        if (isExpectedBackendUnavailable(exception)) {
            // Cho caller chuyển sang fallback đã được admission-controlled.
            return;
        }
        throw exception;
    }

    @Override
    public void handleCachePutError(
            RuntimeException exception, Cache cache,
            Object key, Object value) {
        metrics.cacheError(cache.getName(), "put");
        // Read path có thể trả source result, nhưng phải ghi nhận put failure.
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException exception, Cache cache, Object key) {
        metrics.cacheError(cache.getName(), "evict");
        // Không giả định invalidation đã thành công.
        throw new CacheInvalidationUnavailableException(exception);
    }

    @Override
    public void handleCacheClearError(
            RuntimeException exception, Cache cache) {
        metrics.cacheError(cache.getName(), "clear");
        throw new CacheInvalidationUnavailableException(exception);
    }
}
~~~

Đây là skeleton minh họa; interface signatures, imports, nullability và exception policy phụ thuộc Spring version. Đặc biệt:
- GET error có thể được cho phép fallback **chỉ khi** source admission còn permit.
- PUT error sau khi source read thành công không nhất thiết phải làm API fail, nhưng phải metric/log và có reconciliation phù hợp.
- EVICT/CLEAR error sau update có thể làm freshness không đạt; cần version gate, retry/outbox hoặc bypass affected region.
- Không được trả `NOT_FOUND` vì Redis GET lỗi.
- Không được để một `CacheErrorHandler` return bình thường biến cache ERROR thành MISS mà không có metric/outcome riêng.

## 23. Cache invalidation sau source commit

Một flow an toàn thường là:
1. Ghi DB trong transaction.
2. Ghi outbox event trong **cùng transaction**.
3. Commit.
4. Consumer xử lý event idempotent, invalidate Redis hoặc advance generation.
5. Fanout tới L1 instances hoặc L1 dùng version/short TTL/reconciliation.
6. Probes xác nhận mọi read path trong consistency contract hội tụ.

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant O as Outbox
    participant R as Redis
    participant L as Caffeine L1 fleet
    W->>DB: UPDATE + INSERT outbox event
    DB-->>W: COMMIT
    O->>R: Invalidate / advance generation
    R-->>O: ACK
    O->>L: Fanout invalidation/version
    Note over L: Offline JVM cần reconciliation khi quay lại
~~~

`@CacheEvict(beforeInvocation=false)` chỉ mô tả timing tương đối với method invocation; nó **không tự bảo đảm after DB commit**. Outbox giảm nguy cơ mất event sau crash nhưng không làm Redis và tất cả Caffeine instances thành một transaction nguyên tử.

Khi invalidation bị lỗi trong outage:
- Đối với public bounded-stale data, có thể áp policy stale trong hard budget.
- Đối với permission/checkout, bypass cache hoặc fail closed/authoritative read.
- Không xóa cache diện rộng khi DB đang yếu.
- Không đánh dấu outbox delivered khi chưa đạt điều kiện xử lý.

## 24. Observability: dashboard phải trả lời được “DB đang bị bảo vệ chưa?”

Một dashboard lab cần các panel sau:

| Tầng | Metrics |
| --- | --- |
| API | request rate, 5xx, p95/p99, timeout, rejected/load-shed |
| Caffeine L1 | HIT/MISS/eviction/load latency, estimated size, JVM heap/GC |
| Redis L2 | GET/SET/DEL rate, HIT/MISS/ERROR, command p95/p99, reconnect/pool wait |
| Source admission | permits in use, rejected permits, rate limiter remaining/denied |
| PostgreSQL | reads/s, active queries, pool wait, query p95/p99, CPU/IO, lock waits |
| Invalidation | outbox pending, oldest event age, consumer lag, failures/retries |
| Freshness | source/cache version mismatch, stale serve count/age, index generation |
| Rollout | application version, cache schema/region version, breaker state |

Metric names minh họa:

~~~text
app.cache.read.total{cache,layer,outcome}
app.cache.read.duration{cache,layer,outcome}
app.cache.error.total{cache,layer,operation,error_class}
app.source.read.total{source,outcome}
app.source.inflight{source}
app.source.admission.denied{source,reason}
app.source.rate_limited{source}
app.db.pool.pending
app.db.query.duration{query_family}
app.cache.stale_serve.total{cache,policy}
app.cache.invalidation.lag{cache}
app.cache.outbox.pending{event_family}
app.breaker.state{dependency}
~~~

Dùng labels bounded như `cache`, `layer`, `operation`, `outcome`, `error_class`, `query_family`. **Không dùng raw key, tenant ID, user ID, email hoặc query string** làm labels. Nếu muốn điều tra hot key, dùng sampling/diagnostic tooling có kiểm soát thay vì tạo hàng triệu time series.

Với histogram, gộp buckets trên fleet rồi tính p95/p99. Không lấy trung bình p99 của 8 replicas. Luôn xem **DB QPS và saturation cạnh cache ERROR/MISS**; nếu breaker mở nhưng DB QPS tăng không giới hạn, source protection chưa hoạt động.

## 25. Prometheus query minh họa

Giả sử app đã publish counter `app_source_read_total` với label `outcome`:

**Source read rate:**

~~~promql
sum(rate(app_source_read_total[1m]))
~~~

**Tỷ lệ source admission bị từ chối:**

~~~promql
sum(rate(app_source_admission_denied_total[5m]))
/
clamp_min(sum(rate(app_source_admission_attempt_total[5m])), 0.001)
~~~

**p99 source query duration nếu có classic histogram:**

~~~promql
histogram_quantile(
  0.99,
  sum by (le, query_family) (
    rate(app_db_query_duration_seconds_bucket[5m])
  )
)
~~~

**Cache ERROR rate theo layer:**

~~~promql
sum by (cache, layer) (
  rate(app_cache_error_total[5m])
)
~~~

Tên series thực tế phụ thuộc Micrometer naming convention và exporter. Query chỉ chạy đúng nếu instrumentation xuất đúng counters/histogram labels; xác minh qua `/actuator/prometheus` trong môi trường lab.
## 26. Chuẩn bị môi trường thực hành an toàn

Thực hành trên **local hoặc staging cô lập** với dữ liệu giả. Không làm Redis production mất kết nối, không chạy load test lên DB dùng chung và không dùng dữ liệu khách hàng thật.

Thành phần tối thiểu:
- Một service Spring Boot có endpoint đọc product/list.
- Caffeine L1 có thể bật/tắt theo feature flag lab.
- Redis L2 có thể inject latency/connection failure qua proxy test.
- Redis cô lập có thể khởi tạo bằng Docker Compose hoặc Testcontainers; không kết nối shared Redis.
- PostgreSQL với dataset synthetic và connection pool có quan sát.
- Load generator có rate/concurrency giới hạn.
- Dashboard/API metrics và log đã redacted.
- Một nút điều khiển mô phỏng outage/restore.

Trước khi chạy:
1. Xác nhận endpoint chỉ trỏ tới local/staging.
2. Ghi baseline: HTTP rate/p95/p99/5xx, L1/L2 outcomes, DB QPS/pool wait/CPU.
3. Xác định **source safe budget** và stop thresholds.
4. Chuẩn bị rollback flags và cách dừng load generator.
5. Kiểm tra dataset không chứa PII và không dùng secrets production.
6. Đảm bảo DB có giới hạn connection và load test có hard ceiling.

### Dataset và key design

Tạo dữ liệu giả với:
- 100.000 product records.
- 10 tenant scopes giả.
- 20% hot products nhận 80% traffic (Zipf-like distribution).
- 70% requests là product detail, 30% search/category pages.
- Một nhóm IDs không tồn tại để thử penetration/negative cache.

Entry key phải gồm trusted tenant scope và business dimensions thực sự ảnh hưởng kết quả. Ví dụ:

~~~text
productDetailV3:
  HMAC(trustedTenant + visibilityVersion + productId)

catalogSearchPageV5:
  HMAC(trustedTenant + filter + sort + page + indexGeneration)
~~~

Không lấy raw tenant do client gửi làm authorization. Key fingerprint giúp giảm lộ raw dimensions, nhưng source method vẫn phải xác minh quyền.

## 27. Load generator: cố định workload để so sánh công bằng

Một script k6 minh họa với rate cố định:

~~~javascript
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    catalog_read: {
      executor: "constant-arrival-rate",
      rate: 800,
      timeUnit: "1s",
      duration: "3m",
      preAllocatedVUs: 100,
      maxVUs: 200,
    },
  },
  thresholds: {
    http_req_failed: ["rate<0.02"],
    http_req_duration: ["p(95)<150", "p(99)<300"],
  },
};

// 429/503 do admission/load shedding là response dự kiến trong lab.
http.setResponseCallback(http.expectedStatuses(200, 404, 429, 503));

export default function () {
  const tenant = "tenant-lab-03";
  const productId = chooseHotOrColdProduct();
  const url = "http://localhost:8080/api/tenants/" + tenant + "/products/" + productId;
  const response = http.get(url);
  check(response, {
    "response is expected": (r) => [200, 404, 429, 503].includes(r.status),
  });
}
~~~

Đây là skeleton: `chooseHotOrColdProduct()` cần được triển khai để tạo phân bố workload mong muốn. Endpoint chỉ là ví dụ; dùng auth giả an toàn và đo riêng tỷ lệ 429/503 vì đó là load shedding, không phải successful business response. `http.expectedStatuses` chỉ giúp k6 không tính các status đã chọn vào `http_req_failed`; hãy giữ counter riêng để đánh giá tỷ lệ requests bị shed. K6 thresholds phải được điều chỉnh theo lab.

Rate 800 req/s trong script là **mức thu nhỏ 1/10** so với ví dụ 8.000 req/s ở baseline lý thuyết. Khi scale lab, tăng rate từng nấc và giữ source stop thresholds; không nhảy thẳng lên tải lớn.

Để giữ cùng tỷ lệ overload khi chạy ở 800 req/s, scale các budget theo cùng hệ số 1/10: DB safe budget khoảng **120 reads/s**, cache fallback cap khoảng **100 reads/s**, source in-flight tối đa **8**, DB pool lab khoảng **12 connections** và để lại 4 connections cho workload khác. Với 8 replicas, có thể đặt một permit và khoảng 12 reads/s mỗi instance (tổng 8 permits, 96 reads/s), hoặc dùng global admission tương đương. Baseline source dự kiến khoảng 60 reads/s; Redis outage/L1 warm có thể cần 240 reads/s; L1 cold có thể cần 800 reads/s. Như vậy load shedding vẫn được kích hoạt mà không cần bắn 8.000 req/s vào một DB nhỏ.

Để so sánh các lần chạy:
- Giữ request rate, dataset, hot-key distribution và thời gian chạy giống nhau.
- Đánh dấu thời điểm bật/tắt L1, Redis failure, breaker và fallback cap.
- Ghi DB QPS và query duration song song.
- Không thay TTL, cache size và concurrency cùng lúc; mỗi thí nghiệm nên thay một nhóm biến.
- Dừng test nếu source vượt stop threshold hoặc hệ test không còn ổn định.

## 28. Kịch bản 0 — Đo baseline khi cache khỏe

1. Bật L1 và Redis L2.
2. Xóa/warm cache **chỉ trong môi trường lab** theo kịch bản đã định.
3. Chạy workload cố định 3 phút.
4. Chờ cache warm-up, rồi ghi riêng cửa sổ steady-state.
5. Thu thập:
   - Effective HIT, L1 HIT, Redis HIT/MISS/ERROR.
   - DB read QPS và active query concurrency.
   - HTTP p50/p95/p99/5xx.
   - Redis GET p95/p99, memory và evictions.
   - Caffeine stats, heap/GC.
6. Xác minh tổng source reads gần mô hình dự kiến nhưng không yêu cầu trùng tuyệt đối.

Bảng ghi kết quả:

| Metric | Baseline observed | Expected / note |
| --- | --- | --- |
| API request rate | Điền số đo | 800 req/s trong lab |
| L1 HIT ratio | Điền số đo | Phụ thuộc hot set |
| Redis HIT ratio trên L1 MISS | Điền số đo | Không dùng toàn API làm mẫu số |
| Effective HIT | Điền số đo | Mục tiêu minh họa khoảng 90%+ |
| DB source reads/s | Điền số đo | So với ước lượng |
| DB active queries | Điền số đo | Phải dưới source budget |
| API p95/p99 | Điền số đo | So SLO lab |
| Redis GET p99 | Điền số đo | So operation budget |

Không tự điền số liệu dự đoán vào cột observed. Một kết quả khác kỳ vọng là dữ liệu cần điều tra, không phải lỗi của phép đo.

## 29. Case study — Redis lỗi, L1 vẫn còn HIT

**Mục tiêu:** kiểm tra fallback không vượt DB budget khi một phần requests vẫn được Caffeine hấp thụ.

Thao tác trong môi trường lab:
1. Giữ L1 warm với TTL còn hiệu lực.
2. Dùng proxy test chặn kết nối tới Redis hoặc trả timeout; không tắt Redis dùng chung.
3. Giữ request rate cố định.
4. Quan sát Redis ERROR, L1 HIT, source QPS, source permits và HTTP outcomes.
5. Xác minh ERROR không bị đếm thành MISS.
6. Xác minh source reads bị giới hạn ở budget, dù requests vượt budget vẫn tiếp tục tới API.
7. Khôi phục Redis nhưng chưa mở full traffic ngay.

Kết quả mong đợi:
- L1 HIT vẫn trả các entries đủ freshness/authorization.
- L1 MISS đi tới fallback **có admission control**.
- Khi hết permit, request fail fast hoặc trả stale nếu policy cho phép.
- DB QPS không vượt stop threshold.
- Không có NOT_FOUND giả do Redis timeout.

## 30. Kịch bản 2 — Redis lỗi đồng thời L1 cold

**Mục tiêu:** kiểm tra tình huống xấu hơn: tất cả replicas vừa restart hoặc L1 đã expire.

1. Giữ Redis unavailable qua proxy.
2. Tắt L1 hoặc khởi động replicas với cache local rỗng.
3. Chạy cùng load profile, nhưng đặt stop threshold cho DB.
4. Quan sát bulkhead/rate limiter denial, source QPS, pool wait và HTTP 503/429.
5. Nếu DB chạm stop threshold, dừng generator ngay; không tiếp tục để “lấy thêm số liệu”.
6. So với kịch bản L1 warm để lượng hóa giá trị của L1.

Kỳ vọng:
- Source QPS bị chặn ở mức fallback budget, không chạy theo toàn bộ request rate.
- Một phần requests bị shed; đó là hành vi bảo vệ có chủ đích.
- Không có retry amplification.
- API p99 có thể xấu hoặc tỷ lệ 503 tăng, nhưng DB vẫn ở trong vùng an toàn.
- Dashboard phân biệt requests bị từ chối do admission với lỗi source thực.

**Câu hỏi:** Nếu 8 replicas mỗi replica có 10 permits, tổng concurrency tối đa là bao nhiêu? Nếu autoscale lên 16 replicas mà không đổi config, giới hạn tổng tăng thành bao nhiêu? Trả lời bằng phép nhân, rồi đề xuất cách giữ global budget.

## 31. Kịch bản 3 — Retry storm và timeout kéo dài

**Mục tiêu:** chứng minh timeout/retry có thể giữ thread và làm outage nặng thêm.

Chạy hai thí nghiệm trong test proxy:
- A: Redis connection refused ngay.
- B: TCP connection được chấp nhận nhưng response bị trì hoãn vượt deadline (silent blackhole/slow response).

So sánh:
- Connection error rate vs command timeout.
- Pool borrow wait và pending commands.
- HTTP threads/in-flight requests.
- Attempts trên một logical request.
- Source QPS sau khi breaker mở.

Không bật retry vô hạn. Thí nghiệm retry policy có thể so:
- Retry count = 0.
- Một retry với backoff+jitter trong remaining deadline.
- Retry ở nhiều tầng (chỉ mô phỏng bằng số liệu hoặc cấu hình test được phê duyệt).

Nếu retries ở gateway, service và Redis driver cùng hoạt động, số attempts có thể nhân chéo. Vẽ request path và tính **maximum attempts per logical request** trước khi bật.

## 32. Kịch bản 4 — Hot key và cache stampede khi Redis hồi phục

**Mục tiêu:** quan sát cold key sau outage và nhiều replicas cùng refresh.

1. Chọn một synthetic hot product.
2. Làm key miss/expire trong lab.
3. Gửi concurrent requests tới cả 8 replicas.
4. Chạy lần lượt:
   - Không coalescing.
   - Single-flight mỗi JVM.
   - Single-flight + source bulkhead.
   - Có TTL jitter/prewarm giới hạn.
5. Đo loader executions, DB QPS, p95/p99, waiter count và stale publish rejected.

Kết quả cần thấy:
- Single-flight local giảm duplicate loads trong từng JVM, không gom toàn fleet thành một loader.
- Bulkhead giới hạn tổng DB concurrency.
- Jitter giảm đồng bộ expiry; không bảo đảm không có stampede.
- Prewarm không được vượt source budget.
- Version guard ngăn loader cũ publish sau source update.

Nếu lock Redis cũng bị outage, không được phụ thuộc distributed lock để bảo vệ DB. Bulkhead/rate limit tại source vẫn phải hoạt động độc lập.

## 33. Kịch bản 5 — Stale data và invalidation trong lúc outage

**Mục tiêu:** kiểm tra cache correctness khi DB update thành công nhưng Redis invalidation chưa chạy.

1. Product P42 hiện ở source version 7 và cache version 7.
2. Tạm dừng consumer invalidation trong lab.
3. Commit update version 8 và ghi outbox event.
4. Đọc qua L1/L2; ghi nhận nơi nào vẫn trả v7.
5. Bật policy theo data class:
   - Public description: chỉ trả stale trong hard budget nếu hợp đồng cho phép.
   - Permission/checkout: authoritative read hoặc fail closed.
6. Cho consumer xử lý event; xác minh Redis và các L1 instances hội tụ.
7. Tạo late-loader race: loader đọc v7 bị pause, writer commit v8/invalidate, rồi loader tiếp tục publish.
8. Xác minh version/generation guard từ chối fill v7.

**Không coi DEL ACK là bằng chứng toàn fleet đã mới.** Probes cần đi qua nhiều application instances và kiểm tra version.

## 34. Kịch bản 6 — Redis recovery và gradual traffic ramp

Redis đã phục hồi kết nối không có nghĩa tất cả cache entries đã warm hoặc nguồn DB đã sẵn sàng. Hãy phục hồi theo các bước:

1. Kiểm tra Redis primary/Cluster topology, reconnect và command latency.
2. Giữ source fallback budget trong khi xác minh Redis.
3. Chạy một số half-open probes có giới hạn.
4. Bật lại L2 traffic cho một phần requests/replicas.
5. Quan sát Redis errors, GET p99, source QPS và DB pool wait.
6. Warm top hot keys theo danh sách đo được, giới hạn concurrency/rate.
7. Tăng traffic theo các nấc, ví dụ 5% → 25% → 50% → 100%, chỉ khi từng nấc ổn định.
8. Xác minh TTL jitter/admission và không có expiry wave ngay sau warm-up.
9. Kiểm tra outbox lag, source version, Caffeine L1 stale và Redis memory.
10. Chỉ giảm source protection sau khi cache và DB đều ổn định trong cửa sổ quan sát.

Không reset mọi L1 cùng lúc; không gọi `FLUSHALL` để “làm sạch cache” sau outage. Nếu namespace/serializer không tương thích, dùng versioned namespace và cutover có kiểm soát.
## 35. Ma trận kết quả cần so sánh

Sau các kịch bản, điền bảng theo số đo thực tế:

| Scenario | L1 HIT | Redis state | Source QPS | Source in-flight | API p99 | 5xx/429/503 | Correctness |
| --- | --- | --- | ---: | ---: | ---: | ---: | --- |
| Baseline | Warm | Healthy | Observed | Observed | Observed | Observed | PASS/FAIL |
| Redis outage | Warm | ERROR | Observed | Observed | Observed | Observed | PASS/FAIL |
| Redis + L1 cold | Cold | ERROR | Observed | Observed | Observed | Observed | PASS/FAIL |
| Retry storm | Warm/Cold | Slow/ERROR | Observed | Observed | Observed | Observed | PASS/FAIL |
| Hot key expiry | Partial | Healthy | Observed | Observed | Observed | Observed | PASS/FAIL |
| Invalidation paused | Warm | Healthy | Observed | Observed | Observed | Observed | PASS/FAIL |
| Recovery ramp | Warming | Recovering | Observed | Observed | Observed | Observed | PASS/FAIL |

**Không so sánh chỉ một con số.** Ví dụ API p99 giảm nhưng DB QPS vượt safe budget là thất bại về bảo vệ nguồn. HIT tăng nhưng stale reads tăng là thất bại correctness. 503 tăng có thể là hành vi load shedding đúng nếu nó giữ source ổn định; cần ghi rõ tỷ lệ và tác động người dùng.

## 36. Bài tập tính toán và đáp án tham khảo

Dùng baseline ở phần 4:

- Traffic \(R=8000\) requests/s.
- L1 HIT \(h_1=0.70\).
- L2 HIT trên L1 misses \(h_2=0.75\).
- Source safe budget \(B=1200\) reads/s.

**Bài 1 — Tính effective HIT và source QPS.**

\[
h=h_1+(1-h_1)h_2=0.70+0.30\times0.75=0.925.
\]

\[
Q_{\mathrm{DB}}=R(1-h)=8000\times0.075=600.
\]

**Đáp án:** effective HIT 92,5%; source khoảng 600 reads/s theo giả định một request MISS tạo một source read.

**Bài 2 — Redis outage, L1 còn HIT.**

\[
Q_{\mathrm{DB}}=8000(1-0.70)=2400.
\]

**Đáp án:** 2.400 reads/s, gấp 4 lần baseline và gấp 2 lần safe budget. Cần shed/limit ít nhất phần vượt ngân sách; không chuyển tất cả requests xuống DB.

**Bài 3 — Redis outage, L1 cold.**

\[
Q_{\mathrm{DB}}=8000.
\]

**Đáp án:** 8.000 reads/s, gấp 13,33 lần baseline và 6,67 lần safe budget.

**Bài 4 — 8 replicas mỗi replica 10 permits.**

\[
C_{\mathrm{fleet}}=8\times10=80.
\]

Nếu autoscale lên 16 replicas mà không đổi local config:

\[
C_{\mathrm{fleet}}=16\times10=160.
\]

**Đáp án:** global concurrency tăng gấp đôi. Cần chia budget theo số replicas hoặc có admission point chung/source-side quota.

**Bài 5 — Little’s Law với query duration 100 ms.**

\[
L=\lambda W=1000\times0.1=100.
\]

**Đáp án:** 1.000 reads/s ở 100 ms cần khoảng 100 queries in-flight trung bình. Nếu chỉ cấp 80 permits, throughput ổn định sẽ thấp hơn hoặc queue/reject tăng.

**Bài 6 — Retry amplification.**

Một logical request thử Redis 2 lần ở driver, 2 lần ở service và 2 lần ở gateway theo kiểu retry lồng nhau có thể tạo tối đa \(2\times2\times2=8\) attempts ở trường hợp mỗi tầng thực hiện hai attempts tổng cộng. Phải phân biệt “2 retries” với “2 attempts”: nếu mỗi tầng có 2 retries cộng 1 lần đầu, upper bound là \(3^3=27\) attempts. Cách đúng là tính trên toàn call graph và deadline, không đọc một con số retry riêng lẻ.

## 37. Stop conditions: khi nào phải dừng bài lab?

Người điều phối phải dừng hoặc giảm load ngay khi một trong các điều kiện sau xảy ra:
- DB read QPS vượt hard stop threshold đã đặt.
- DB CPU/IO, active connections, pool wait hoặc lock wait vượt giới hạn lab.
- HTTP requests in-flight tăng liên tục và không giảm.
- Test generator tạo rate cao hơn dự định do VU ramp/iteration behavior.
- Redis proxy/network fault tác động nhầm endpoint ngoài môi trường cô lập.
- Có dấu hiệu dữ liệu thật/secret/PII xuất hiện trong log hoặc dashboard.
- Không thể xác định source of truth hoặc không biết rollback feature flag.
- Stale data vượt hard budget hoặc có cross-tenant/unauthorized result.
- Người trực mất quyền quan sát/điều khiển load generator.

**Stop không phải thất bại.** Dừng đúng lúc chứng minh admission control và incident commander đang bảo vệ hệ thống. Ghi lại metric tại thời điểm dừng, nguyên nhân và điều kiện để chạy lại với workload thấp hơn.

## 38. Runbook tóm tắt cho người trực

~~~text
TRIGGER:
  Redis GET ERROR/TIMEOUT tăng, HTTP p99/5xx tăng hoặc DB QPS vượt baseline.

1. XÁC NHẬN TÁC ĐỘNG
  - Xác định APIs, cache regions, replicas, tenants (qua dữ liệu đã redacted).
  - So HTTP rate/p95/p99/5xx, Redis errors và DB QPS/pool wait.
  - Phân biệt Redis ERROR với cache MISS và source NOT_FOUND.

2. BẢO VỆ DATABASE
  - Bật/giữ source bulkhead và global/local rate ceilings.
  - Mở Redis breaker nếu cần, nhưng không bỏ source admission.
  - Dừng prewarm/refresh không thiết yếu.
  - Giảm retry; giữ absolute request deadline.
  - Load shed khi không còn permit.

3. BẢO VỆ CORRECTNESS
  - Không serve stale cho permission/checkout/balance.
  - Public stale chỉ trong hard budget đã duyệt.
  - Kiểm tra source version, invalidation lag, L1 replicas.
  - Không biến timeout thành NOT_FOUND.

4. PHỤC HỒI
  - Xác minh Redis topology/driver reconnect.
  - Half-open probes hữu hạn.
  - Ramp traffic dần và warm hot set có budget.
  - Theo dõi source QPS, cache HIT/MISS/ERROR và freshness.

5. ĐÓNG INCIDENT
  - API SLO ổn trong cửa sổ quan sát.
  - DB/source dưới safe budget.
  - Redis errors/retries/pool wait ổn định.
  - Outbox/L1/version probes hội tụ.
  - Temporary flags có owner và expiry.
~~~

Trong incident thật, dùng runbook chính thức của tổ chức, quyền và quy trình escalation hiện hành. Bảng trên là bản rút gọn để diễn tập.

## 39. Tiêu chí Definition of Recovered

Không kết thúc incident chỉ vì `PING` trả `PONG`. Cần chứng minh đồng thời:

| Nhóm | Điều kiện phục hồi |
| --- | --- |
| API | p95/p99, 5xx và timeout trở lại SLO trong cửa sổ ổn định |
| Redis | Topology ổn, client reconnect, GET/SET latency và errors trong budget |
| Caffeine | L1 instances hoạt động theo policy; không có stale vượt contract |
| PostgreSQL | QPS, active queries, pool wait, CPU/IO dưới safe budget |
| Admission | Bulkhead/rate limiter không bị bypass; rejected requests trở về mức hợp lý |
| Correctness | Không cross-tenant HIT, source version/generation đúng |
| Invalidation | Outbox lag/retries được xử lý; event không làm generation lùi |
| Recovery | Traffic ramp hoàn tất; prewarm/refresh có giới hạn |
| Operations | Flags tạm có owner, thời điểm revert và expiry rõ |

Nếu một điều kiện chưa đo được, ghi **chưa xác minh**. Không thay bằng nhận định “cảm giác đã ổn”.

## 40. Phân vai cho game day

Một buổi diễn tập có thể có các vai:

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Điều phối severity, quyết định stop/ramp và checkpoint |
| Application on-call | Đọc HTTP/cache metrics, thao tác feature flags đã chuẩn bị |
| Redis operator | Xác minh topology, client errors, memory và recovery |
| Database operator | Theo dõi QPS, active sessions, pool/CPU/IO và stop threshold |
| Data owner | Xác nhận source version, freshness và invalidation correctness |
| Observer/scribe | Ghi timeline, metric snapshots, quyết định và bài học |

Người điều phối nên đưa sự kiện theo từng mốc, không tiết lộ trước toàn bộ kịch bản. Người học phải nói rõ **hành động, lý do, giới hạn an toàn và metric dùng để xác minh** trước mỗi thay đổi.

## 41. Những anti-pattern trong Redis outage

| Anti-pattern | Vì sao nguy hiểm? | Hướng xử lý |
| --- | --- | --- |
| Redis ERROR bị coi là MISS | Mọi request fallback, source QPS bùng nổ | Outcome riêng, bounded fallback |
| Bypass cache không có bulkhead | DB nhận full request rate | Source admission và load shedding |
| Tăng DB pool ngay khi quá tải | Nhiều concurrent queries hơn | Giữ concurrency theo DB capacity |
| Retry vô hạn | Amplification và giữ threads | Deadline, retry bounded+jitter |
| Breaker Redis mở nhưng fallback unlimited | DB vẫn bị flood | Breaker + source bulkhead/rate limit |
| Clear toàn L1/L2 khi Redis lỗi | Cold cache và stampede | Giữ entries còn hợp lệ; scoped bypass |
| Dùng stale cho quyền/checkout | Sai quyền hoặc quyết định giao dịch | Authoritative read/fail closed |
| Coi Redis PING thành phục hồi API | Bỏ qua driver, DB và freshness | Definition of Recovered nhiều tầng |
| Prewarm toàn bộ dataset sau outage | DB overload lần hai | Hot set + budget + gradual ramp |
| Lấy p99 trung bình giữa replicas | Percentile sai | Merge histogram buckets |
| Metric label chứa raw key/tenant | PII và cardinality explosion | Bounded labels/sampling |
| Tăng TTL để che lỗi invalidation | Stale window kéo dài | Fix event/version protocol |
| Lấy Redis lock làm hàng rào duy nhất | Lock outage vẫn gây stampede | Source-side limits độc lập |

## 42. Checklist kết thúc bài thực hành

~~~yaml
# Checklist kết quả lab; không phải cấu hình production.
service: DATA_CACHING
chapter: Thực hành tổng hợp
topic: Mô phỏng Redis lỗi và bảo vệ cơ sở dữ liệu khỏi quá tải
environment:
  isolated: true
  syntheticData: true
  stopThresholds: configured
  loadGenerator: bounded
baseline:
  l1L2HitRatios: measured
  sourceQps: measured
  dbPoolAndQueryLatency: measured
  apiP95P99AndErrors: measured
outage:
  redisErrorDistinctFromMiss: verified
  l1WarmScenario: completed
  l1ColdScenario: completed
  retryAmplification: measured
protection:
  sourceBulkhead: enforced
  rateLimit: enforced
  absoluteDeadline: enforced
  circuitBreaker: tested
  loadShed: tested
  globalBudgetAcrossReplicas: reviewed
correctness:
  tenantScope: checked
  stalePolicyByDataClass: checked
  sourceVersionAndGeneration: checked
  invalidationAndOutboxLag: checked
  lateLoaderRace: tested
recovery:
  halfOpenProbe: bounded
  gradualTrafficRamp: measured
  hotKeyWarmup: bounded
  dbCapacity: stable
  definitionOfRecovered: verified
evidence:
  dashboardSnapshots: saved
  incidentTimeline: recorded
  stopConditions: respected
  followUpOwners: assigned
~~~

## 43. Câu hỏi tự kiểm tra và quiz

1. Vì sao Redis ERROR/TIMEOUT không phải cache MISS?
2. Phân biệt cache MISS, source NOT_FOUND và source ERROR.
3. Với L1 HIT 70%, Redis HIT 75% trên L1 misses, effective HIT là bao nhiêu?
4. 8.000 requests/s với effective HIT 92,5% tạo khoảng bao nhiêu source reads/s?
5. Khi Redis lỗi nhưng L1 còn HIT 70%, DB QPS có thể tăng lên bao nhiêu?
6. Nếu cả L1 và L2 đều cold, source QPS tối đa lý thuyết là bao nhiêu?
7. Vì sao phép tính QPS đơn giản có thể thấp hơn số query thật?
8. Dùng Little’s Law để tính concurrency với 2.400 reads/s và 40 ms latency.
9. Vì sao tăng DB connection pool có thể làm sự cố nặng hơn?
10. Bulkhead khác rate limiter ở điểm nào?
11. Circuit breaker OPEN có tự giới hạn source fallback không?
12. Vì sao per-instance permit cần xem xét số replicas/autoscaling?
13. Vì sao phải dùng absolute deadline thay timeout độc lập ở từng tầng?
14. Retry ở gateway, service và driver có thể khuếch đại attempts thế nào?
15. Caffeine L1 còn hữu ích gì khi Redis L2 lỗi?
16. Khi nào không được trả stale từ L1?
17. Vì sao Redis DEL không tự xóa Caffeine trên mọi JVM?
18. Single-flight trong một JVM có giới hạn gì khi có 8 replicas?
19. TTL jitter giảm hiện tượng nào và có thể gây stale vượt hard budget không?
20. Negative cache chỉ nên được tạo từ loại source result nào?
21. CacheErrorHandler return bình thường có thể gây nhầm lẫn gì?
22. Vì sao PUT failure khác EVICT failure về tác động correctness?
23. Outbox giải quyết nguy cơ nào và không làm các cache layers nguyên tử ra sao?
24. Đo effective HIT với hai tầng bằng mẫu số nào?
25. Vì sao không lấy trung bình p99 từ từng replica?
26. Khi nào nên dừng load test dù chưa hoàn thành thời lượng?
27. Redis PING thành công đã đủ để đóng incident chưa?
28. Những metric nào cần theo dõi trong gradual recovery?
29. Nếu 8 replicas mỗi replica có 10 permits, concurrency toàn fleet là bao nhiêu?
30. Autoscale lên 16 replicas mà giữ 10 permits/instance thì global ceiling đổi ra sao?
31. Phân biệt hot key với thundering herd.
32. Vì sao không phụ thuộc distributed lock Redis khi Redis đang outage?
33. Làm sao kiểm tra late loader không ghi lại source version cũ?
34. Tại sao source generation của search index phải queryable trước khi cache fill?
35. Viết Definition of Recovered gồm API, Redis, DB và correctness.
36. Hãy giải thích vì sao 503 có thể là kết quả bảo vệ hệ thống đúng đắn trong lúc outage.

## 44. Kết luận: bảo vệ nguồn dữ liệu là một phần của thiết kế cache

**Mô phỏng Redis lỗi và bảo vệ cơ sở dữ liệu khỏi quá tải** kết nối các chủ đề cache key, TTL, Caffeine, Redis, Spring Cache, cache stampede, invalidation, observability và vận hành. Khi Redis không khả dụng, ứng dụng không được mặc định mọi request là MISS rồi chuyển hết xuống database. **Source admission, bulkhead, rate limit, deadline, breaker và load shedding** phải giữ tải nguồn trong budget.

Caffeine L1 có thể tiếp tục phục vụ những entries còn hợp lệ, nhưng mỗi JVM có bản sao riêng và cần freshness/authorization policy. Khi Redis hồi phục, cache cold và TTL wave có thể tạo stampede lần nữa; hãy dùng gradual ramp, bounded hot-set warmup và version-guarded publish. Với dữ liệu nhạy hoặc cần đúng tức thì, authoritative read/fail closed quan trọng hơn HIT rate.

Một buổi diễn tập đạt yêu cầu khi người học **đo được baseline, dự báo source QPS, tạo Redis outage có kiểm soát, chứng minh DB không vượt safe budget, giữ đúng dữ liệu, rồi phục hồi bằng evidence**. Đừng kết luận thành công chỉ vì Redis trả PONG hay cache HIT tăng; hãy xác minh API SLO, DB capacity, invalidation lag, stale reads và hành vi trên mọi replicas.
