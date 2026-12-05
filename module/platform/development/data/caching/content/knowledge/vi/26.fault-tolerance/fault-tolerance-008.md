# Tránh dồn toàn bộ tải sang nguồn khi cache ngừng hoạt động

> **Module:** DATA_CACHING · **Chương:** Khả năng chịu lỗi
>
> Cache giúp API giảm độ trễ và số truy vấn đến database hoặc dịch vụ nguồn. Tuy nhiên, nếu Redis ngừng hoạt động, timeout tăng cao hoặc một vùng cache bị xóa hàng loạt, đường đọc “cache lỗi thì cứ gọi database” có thể biến sự cố cache thành **sự cố dây chuyền của toàn hệ thống**. Mục tiêu chịu lỗi không phải cố giữ mọi request thành công bằng mọi giá, mà là **bảo vệ nguồn có thẩm quyền**, ưu tiên luồng nghiệp vụ quan trọng, dùng bản sao cũ đúng chính sách và từ chối tải vượt khả năng bằng cách có kiểm soát. Caffeine, Redis và Spring Cache là công cụ; quyết định tải được phép đi đến nguồn phải xuất phát từ năng lực thực tế và freshness contract của nghiệp vụ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích hiện tượng **fallback storm / cache stampede toàn cụm** khi cache chết và vì sao cache miss, cache error, cache entry stale là các trạng thái khác nhau.
2. Tính gần đúng số lượt truy vấn nguồn tăng khi Redis/L2 không còn phục vụ traffic; xác định ngân sách source QPS, concurrency, CPU và connection pool trước khi thiết kế fallback.
3. Chọn chính sách **fail-open có giới hạn**, **stale-if-error có hard deadline**, **fail-closed** hoặc degraded response cho từng loại dữ liệu/endpoint.
4. Sử dụng timeout/deadline tổng thể, source bulkhead, bounded queue, rate limit, circuit breaker, single-flight và load shedding mà không nhân các tầng retry.
5. Giải thích giới hạn của semaphore local khi có nhiều JVM/pod, phân biệt per-key coalescing và global admission control.
6. Thiết kế pipeline Caffeine L1 → Redis L2 → source với đường dự phòng khi Redis lỗi nhưng không bỏ qua auth hoặc kiểm tra revision.
7. Xây chính sách lỗi cache cho Spring Cache (`CacheErrorHandler`) và biết khi nào cần điều phối trực tiếp để kiểm soát source budget.
8. Thiết kế khôi phục sau Redis failover/cold cache sao cho traffic không đồng thời tràn về DB.
9. Viết test/fault injection có kết quả xác định và đo metrics về request được phục vụ, từ chối có kiểm soát, dữ liệu stale và source load.

**Câu hỏi trung tâm:** Nếu Redis mất hoàn toàn trong 60 giây, database chịu nổi bao nhiêu yêu cầu, những yêu cầu nào đáng được phép vào nguồn, và những yêu cầu còn lại nhận phản hồi gì mà **không làm mất tính đúng đắn nghiệp vụ**?

## 2. Cơ chế thác tải từ sự cố cache

### 2.1. Trạng thái bình thường

Giả sử API có 10.000 lượt đọc/giây, 95% được Redis/Caffeine trả từ cache. Một phép tính lý tưởng đơn giản:

~~~text
Requests/second (RPS):              10.000
Cache hit ratio:                       95%
Cache miss ratio:                       5%
Source reads/second (ước tính):       500
~~~

Ước tính này giả định mỗi miss sinh **một** source read và chưa tính read amplification, hot-key coalescing, background refresh, query cost hoặc retry. Nó chỉ dùng để nhìn độ lớn của thay đổi.

### 2.2. Cache outage và tải nguồn

Khi Redis hết kết nối và Caffeine L1 không đủ cover các key:

~~~text
10.000 RPS - khả năng phục vụ còn lại ở L1
   |
   +-- Các request Redis GET timeout
   +-- Handler nuốt lỗi / fallback đọc DB
   +-- 10.000 RPS có thể cùng đổ về nguồn
   +-- DB pool, CPU, IOPS, transaction locks bão hòa
   +-- Query chậm hơn -> request giữ kết nối lâu hơn
   +-- Client/gateway retry -> tăng thêm lượt đọc
   +-- Ứng dụng timeout; cả endpoint không dùng cache cũng bị ảnh hưởng
~~~

~~~mermaid
flowchart TD
    A["Redis L2 outage"] --> B["Nhiều cache GET lỗi hoặc miss"]
    B --> C{"Có ngân sách fallback?"}
    C -->|"Không giới hạn"| D["Mọi request gọi DB/API nguồn"]
    D --> E["DB pool + CPU bão hòa"]
    E --> F["Latency và timeout tăng"]
    F --> G["Gateway/client retries"]
    G --> D
    C -->|"Có giới hạn"| H["Admission / bulkhead / rate limit"]
    H --> I["Ưu tiên tải quan trọng"]
    H --> J["Stale đã được phép hoặc degraded/503"]
    I --> K["Nguồn còn trong vùng vận hành"]
~~~

**Vấn đề không chỉ là số lượng request:** một cache hit có thể mất dưới 2 ms, còn fallback đọc một query join/aggregate 100–500 ms; cùng số request, thời gian giữ connection và CPU cao hơn rất nhiều. Do đó phải đo **độ nặng từng loại query**, không chỉ tổng QPS.

### 2.3. Little's Law giải thích vì sao pool cạn

Trong trạng thái gần ổn định, số công việc đồng thời xấp xỉ:

\[
L \approx \lambda W
\]

Với `λ` là lượt yêu cầu nguồn/giây và `W` là thời gian làm việc ở nguồn (giây). Ví dụ nếu 2.000 DB reads/s và mỗi read trung bình 0,1 s, lượng công việc in-flight xấp xỉ 200. Một pool chỉ có 30–40 connections có thể tạo hàng đợi và timeout dài trước khi chịu được tải đó. **Không suy pool size 200 là cách sửa đúng**: DB còn giới hạn CPU, IOPS, locks và băng thông.

### 2.4. Phân biệt bốn trạng thái đường đọc

| Trạng thái | Ý nghĩa | Có được coi là cache miss thông thường? |
| --- | --- | --- |
| **HIT_VALID** | Có value đáp ứng freshness và scope nghiệp vụ | Không cần fallback |
| **MISS** | Cache trả thành công nhưng chưa có key | Có thể load nguồn sau admission |
| **HIT_STALE** | Có value nhưng quá soft TTL/minimum revision hoặc hard age | Chỉ dùng nếu chính sách stale cho phép |
| **CACHE_UNAVAILABLE** | Không xác định value do Redis/Caffeine timeout/lỗi | Không được mặc định sinh NotFound hoặc gọi nguồn không giới hạn |

Ngoài ra `SOURCE_NOT_FOUND` phải là kết quả được nguồn đủ thẩm quyền xác nhận; `SOURCE_UNAVAILABLE` không được đổi thành `null`/`Optional.empty()` rồi ghi negative cache.

## 3. Khởi đầu bằng năng lực nguồn, không khởi đầu bằng catch exception

### 3.1. Lập bảng năng lực theo workload

| Đường nguồn | Baseline có cache | Ngưỡng an toàn đo được | Hành vi khi vượt |
| --- | --- | --- | --- |
| Product lookup by ID | 350 reads/s | Ví dụ 900 reads/s | Hạn chế admission, trả stale trong hard budget hoặc 503 |
| Product search/filter | 80 queries/s | Ví dụ 180 queries/s | Chỉ cho hot filter, giảm deep page, degraded |
| Report aggregate | 20 jobs/s | Ví dụ 35 jobs/s | Trả snapshot đã publish hoặc từ chối tạm |
| Payment/authorization check | Không dùng cache quyết định | Theo capacity riêng | **Bảo toàn quyền cho luồng quan trọng**, không chuyển sang cache sai |

Các số trên **chỉ là ví dụ học tập**; production phải đo từ load test, resource limits, peak traffic, query plans và SLO. Một nguồn có thể chịu 900 point lookups/s nhưng không chịu 900 full-table scans/s.

### 3.2. Phép tính admission đơn giản

Giả sử 10.000 requests/s, L1 còn phục vụ 30% khi Redis L2 lỗi, vậy có đến 7.000 requests/s cần fallback. Source chỉ có khả năng **thêm** 1.000 reads/s mà vẫn còn dư cho write path và các workloads khác.

~~~text
RPS toàn API:                           10.000
L1 hits trong outage:                 ~ 3.000
Ứng viên fallback:                    ~ 7.000
Source reads bổ sung an toàn:         ~ 1.000
Phần còn lại:                         ~ 6.000

Không thể hứa 10.000 thành công bằng cách
đưa toàn bộ 7.000 misses vào database.
~~~

Phần 6.000 requests/s cần được **chọn chính sách**: stale đã được phê duyệt, response tĩnh/degraded, chờ rất ngắn trong queue có giới hạn, hoặc từ chối sớm. Không biến những phản hồi này thành thông tin sai (ví dụ cho phép checkout từ cached inventory cũ).

### 3.3. Ngân sách phải tính cả các nguồn tải khác

Nguồn dùng chung cho writes, batch reconciliation, API khác và health checks. Nếu DB có ngưỡng bền vững 1.500 reads/s nhưng baseline đã chiếm 600, **fallback budget không phải 1.500**. Chừa headroom cho writes, lag recovery và traffic bất thường.

### 3.4. Định nghĩa mục tiêu an toàn

Một hợp đồng vận hành ví dụ:

~~~text
Khi Redis L2 không sẵn sàng:
- DB fallback: <= 700 reads/s bổ sung, theo benchmark thực.
- Source concurrency: <= 40 in-flight trên toàn service,
  phân bổ per pod và có chặn tải theo cụm nếu cần.
- Tổng latency budget API: 800 ms.
- Public catalog stale: <= hard age đã được business duyệt.
- Sensitive actions: không dùng stale allow/stock để chấp nhận lệnh.
- Khi hết budget: reject/degrade nhanh, có metrics và Retry-After
  nếu phù hợp, không để hàng đợi tăng vô hạn.
~~~

Ngân sách phải được thử ở **số replica/pod thực tế**, không chỉ một JVM. Đặt `Semaphore(40)` trong mỗi pod với 50 pods có thể cho đến 2.000 requests đồng thời, trái với mục tiêu 40 toàn cụm.

## 4. Mục tiêu chịu lỗi gồm cả đúng đắn, không chỉ availability

### 4.1. Phân loại theo nghiệp vụ

| Luồng | Khi cache lỗi | Khi nguồn cũng lỗi |
| --- | --- | --- |
| Trang catalog công khai | Đọc nguồn có giới hạn; có thể dùng local stale trong ngân sách | Stale-if-error có nhãn hoặc 503 tùy contract |
| Gợi ý và ranking | Bỏ qua recommendations, trả empty/partial **được khai báo** | Degraded UI, không khẳng định đây là danh sách đầy đủ |
| Dashboard analytics | Dùng snapshot đã publish có `asOf` | Hiển thị snapshot cũ **trong hard limit**, sau đó thông báo không khả dụng |
| Query giá tham khảo | Có thể giữ bản tham khảo có nhãn | Không dùng giá cũ để chốt thanh toán |
| Đặt giữ tồn kho | Cache chỉ hỗ trợ hiển thị | Không xác nhận reserve nếu source không bảo đảm atomic decision |
| Thanh toán/số dư | Đọc/giao dịch ở authority thích hợp | Không tự “cho qua” vì không kiểm chứng được |
| Thu hồi quyền/kiểm tra truy cập | Không dùng cached allow stale nếu contract yêu cầu revoke tức thì | Fail closed hoặc policy authority có failover đáng tin |
| Idempotency/lock/quota | Cache có thể là thành phần coordination, không phải best-effort | Dùng giao thức đảm bảo idempotency/fencing; không nuốt lỗi và tiếp tục mù |

**Fail-open trong cache read** nghĩa là cho request đi qua cache và **thử đường phục hồi an toàn**, không phải bỏ kiểm tra quyền hay chấp nhận hành động theo dữ liệu không được xác minh. **Fail-closed** ở luồng nguy hiểm có thể là từ chối hành động, không nhất thiết làm tê liệt mọi trang hiển thị.

### 4.2. Không được cache lỗi nguồn thành dữ liệu nghiệp vụ

~~~text
Redis GET timeout
    -> Spring method đọc DB
    -> DB timeout
    -> catch(Exception) return Optional.empty()
    -> @Cacheable cache "Missing"
    -> API 404 trong 60 giây
~~~

Đây là **lỗi kép**: vừa khiến nguồn quá tải, vừa biến thiếu sẵn sàng thành “không tồn tại”. Hãy tách typed outcomes: `Found`, `AuthoritativeNotFound`, `SourceUnavailable`, `CacheUnavailable`, `RejectedByBudget`. Phản hồi lỗi 503/timeout phải được biểu diễn đúng chứ không ghi negative cache.

## 5. Kiến trúc phòng vệ nhiều lớp

Không nên chỉ cấu hình một circuit breaker rồi coi hệ thống đã an toàn. Cần phân chia rõ **đối tượng được bảo vệ** và **vị trí kiểm soát**:

~~~mermaid
flowchart TD
    A["HTTP request + deadline"] --> B["Authentication + tenant validation"]
    B --> C["Caffeine L1: có bản hợp lệ?"]
    C -->|Hit đạt freshness| D["Trả response"]
    C -->|Miss/hard expired| E{"Redis circuit breaker đóng?"}
    E -->|Có| F["Redis GET với timeout ngắn"]
    E -->|Không| G["Fallback decision"]
    F -->|Hit hợp lệ| D
    F -->|Miss/error| G
    G --> H{"Business stale policy"}
    H -->|Có stale được duyệt| I["Phục vụ last-known-good trong hard age"]
    H -->|Không có| J["Global/per-pod source admission"]
    J -->|Admitted| K["Single-flight + source bulkhead"]
    J -->|Rejected| L["Degraded/503, không queue vô hạn"]
    K -->|Source OK| M["Trả authoritative result; cache fill best-effort"]
    K -->|Source timeout/error| N["Policy-specific fail/degrade"]
~~~

### 5.1. Những lớp bảo vệ có trách nhiệm khác nhau

| Lớp | Bảo vệ điều gì? | Không làm được gì một mình? |
| --- | --- | --- |
| Cache timeout | Không để thread treo trên Redis lâu | Không giảm tổng số fallback vào DB |
| Cache circuit breaker | Ngừng gọi Redis đang lỗi, giảm connection pressure | Có thể khiến tất cả request đi thẳng DB |
| Source rate limiter | Giới hạn **lượt** fallback trong một cửa sổ | Không chặn được truy vấn chậm chiếm hết pool nếu không có concurrency bound |
| Source bulkhead | Giới hạn **in-flight** source work | Không tự giới hạn throughput theo thời gian |
| Bounded queue | Tạo bộ đệm rất ngắn khi burst | Queue lớn biến thành latency/timeout storm |
| Single-flight per key | Gộp nhiều miss cùng key | Không bảo vệ hàng triệu key khác nhau; local JVM không gộp toàn cụm |
| Stale-if-error | Tiết kiệm source read, giữ UI trong outage | Không được dùng cho quyết định cần giá trị hiện hành |
| Request deadline | Tránh nhiều tầng mỗi nơi timeout riêng quá dài | Không tự ngăn quá tải nguồn khi traffic rất cao |
| Load shedding | Từ chối sớm để bảo vệ nguồn và dịch vụ khác | Không tăng năng lực DB; phải có contract UX phù hợp |

### 5.2. Thứ tự ưu tiên thực tế

Một luồng hợp lý: validate scope/auth → thử local cache hợp lệ → thử Redis trong timeout → chọn stale theo business contract → nếu cần source thì **xin phép admission trước** → gộp hot-key miss/bulkhead → gọi nguồn có deadline → chỉ cache kết quả hợp lệ → trả result hoặc lỗi rõ.

Thứ tự này có thể điều chỉnh: nếu cần read-your-writes, phải kiểm tra minimum revision trước khi tin local cache; nếu shared data nhạy cảm, stale fallback có thể bị vô hiệu. Đừng để phần tối ưu hóa bỏ qua điều kiện an toàn của request.

## 6. Timeout và tổng ngân sách thời gian

### 6.1. Không cộng những timeout độc lập một cách mù quáng

Giả sử API SLO yêu cầu p99 dưới 800 ms, nhưng:

~~~text
Redis connect timeout: 500 ms
Redis command retry: 2 x 500 ms
DB query timeout: 2.000 ms
Gateway retry: 3 attempts

Một logical request có thể giữ tài nguyên trong vài giây,
vượt xa ngân sách 800 ms.
~~~

Thiết kế với **deadline đầu-cuối**, ví dụ:

~~~text
Request deadline:         800 ms
Auth / validation:         20 ms
L1 lookup:                 dưới vài ms
L2 Redis attempt:          40 ms (một attempt minh họa)
Source fallback budget:   phần còn lại, trừ reserve response time
Response serialization:   reserve 20–30 ms
~~~

Số liệu ví dụ phải đo thực tế; không copy 40 ms cho hệ thống có RTT cross-region 80 ms. Một timeout thấp đến mức Redis liên tục bị cắt ngay cả khi khỏe sẽ tạo fallback storm nhân tạo.

### 6.2. Timeout không bằng hủy công việc đã bắt đầu

Khi client hết deadline, DB query có thể tiếp tục chạy nếu driver/request không hỗ trợ cancellation đúng cách. Do đó source admission kiểm soát **công việc thực tế còn in-flight**, không chỉ số requests còn mở ở HTTP layer. Test khi timeout và khi client disconnect để tránh “zombie queries” ăn pool.

### 6.3. Connection pool cần dành khả năng cho write path

Không để fallback catalog GET lấp toàn bộ DB pool dùng chung với checkout writes. Nếu có thể, tách read replicas/read pools, bulkheads, connection quotas hoặc dedicated read model, nhưng phải đo replica lag và tải DB primary. Tách pool giúp cô lập một phần, **không** tăng CPU/IOPS gốc của cùng database; cần resource isolation đủ thực.

## 7. Source bulkhead: giới hạn công việc đồng thời

### 7.1. Ví dụ Java 17 không chờ vô hạn

~~~java
// SourceOverloadedException.java
public final class SourceOverloadedException
        extends RuntimeException {
    public SourceOverloadedException(String message) {
        super(message);
    }
}
~~~

~~~java
// BoundedSourceReader.java
import java.util.concurrent.Semaphore;

public final class BoundedSourceReader<K, V> {
    public interface Loader<K, V> {
        V read(K key);
    }

    private final Semaphore permits;
    private final Loader<K, V> loader;

    public BoundedSourceReader(
            int maxInFlight, Loader<K, V> loader) {
        if (maxInFlight <= 0) {
            throw new IllegalArgumentException("maxInFlight must be positive");
        }
        this.permits = new Semaphore(maxInFlight);
        this.loader = loader;
    }

    public V read(K key) {
        if (!permits.tryAcquire()) {
            throw new SourceOverloadedException(
                    "No source-read concurrency capacity");
        }
        try {
            return loader.read(key);
        } finally {
            permits.release();
        }
    }
}
~~~

**Ý nghĩa:** Nếu đã có `maxInFlight` source reads trong JVM, request tiếp theo bị từ chối **trước khi** tiêu thụ DB connection hoặc chờ queue không giới hạn. `finally` bảo đảm giải phóng permit khi loader ném exception.

**Giới hạn quan trọng:**

- `Semaphore` chỉ giới hạn trong **một process**; 40 pods × 20 permits có thể cho 800 lượt đọc đồng thời.
- Không nên giữ permit qua network calls sau khi source work đã kết thúc hoặc quên release khi có nhánh exception.
- Source query timeout, cancellation, retry và connection pool vẫn phải cấu hình riêng.
- Nếu `loader.read` chặn mãi, permit vẫn bị chiếm; cần timeout thực ở tầng DB/driver.
- Nếu một hot key có nhiều requests đồng thời, dùng single-flight **trước/đồng thời với** bulkhead để tránh mỗi request tốn một permit.

### 7.2. Không dùng một bulkhead cho mọi source operation

Một catalog search có thể chậm gấp 20 lần lookup theo ID. Dùng pool/budget riêng cho critical writes và các query classes; hoặc cấp trọng số cho work units. Nếu chỉ dùng một semaphore toàn service, các query báo cáo có thể làm cạn permits dành cho lookup quan trọng.

### 7.3. Bounded queue khác semaphore chờ vô hạn

`tryAcquire(200, MILLISECONDS)` có thể giúp hấp thụ microburst khi còn deadline, nhưng nếu hàng nghìn requests cùng chờ 200 ms thì memory/thread overhead vẫn lớn. Queue phải có **số chỗ cố định, thời gian chờ tối đa và chính sách ưu tiên**. Khi đầy, reject ngay theo contract, không chuyển request sang một queue khác vô hạn.

## 8. Rate limit fallback theo tổng cụm và công bằng giữa workloads

### 8.1. Concurrency limit và rate limit bảo vệ các nguồn lực khác nhau

Một query nhanh mất 5 ms, một query chậm mất 500 ms. Semaphore 20 permits có thể cho throughput rất cao với query nhanh, nhưng DB có thể vẫn vượt ngưỡng CPU/IOPS. Bên cạnh concurrency bulkhead, dùng **token bucket hoặc rate limiter** để chặn số lượt fallback trong một khoảng.

| Kiểm soát | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Concurrency | 12 DB reads in-flight trên pod A | Ngăn chồng công việc đồng thời |
| Rate | 100 fallback reads/s trên pod A | Ngăn tổng số reads/s vượt budget local |
| Global quota | Tổng 800 fallback reads/s của 20 pods | Ngăn hệ thống scale pod làm nhân tải nguồn |
| Per tenant/category | Tenant A không lấy hết quota của B | Chống một khách hàng/loại query gây starvation |
| Priority reserve | Checkout reads/writes còn capacity khi catalog quá tải | Bảo vệ nghiệp vụ cốt lõi |

Không dựa vào rate limit duy nhất trên Redis **đang outage**: nếu token bucket dùng cùng Redis L2 và Redis mất kết nối, cơ chế cứu tải sẽ mất theo. Có thể dùng local deterministic budget + quota phân bổ từ control plane độc lập, gateway/load balancer có giới hạn đáng tin, hoặc cơ chế distributed rate limit có failure policy rõ. Nếu không có điều phối toàn cụm, dùng **giới hạn local bảo thủ** theo số pods cao nhất dự kiến.

### 8.2. Local token bucket Java minh họa

~~~java
// LocalTokenBucket.java
public final class LocalTokenBucket {
    private final double capacity;
    private final double refillTokensPerSecond;
    private double tokens;
    private long lastNanos;

    public LocalTokenBucket(
            int capacity, double refillTokensPerSecond) {
        if (capacity <= 0 || refillTokensPerSecond <= 0) {
            throw new IllegalArgumentException("Invalid token bucket");
        }
        this.capacity = capacity;
        this.refillTokensPerSecond = refillTokensPerSecond;
        this.tokens = capacity;
        this.lastNanos = System.nanoTime();
    }

    public synchronized boolean tryTake() {
        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastNanos);
        double replenished =
                elapsed / 1_000_000_000.0 * refillTokensPerSecond;
        tokens = Math.min(capacity, tokens + replenished);
        lastNanos = now;
        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }
}
~~~

Ví dụ này chỉ là **bucket local một process**, cho burst tối đa `capacity` và tốc độ trung bình `refillTokensPerSecond`. Nó không thay thế global limiter, không hứa giới hạn cứng trong mọi thời điểm khi có nhiều pods và không tự ưu tiên từng query/tenant. Trong ứng dụng Java/Spring thật, có thể dùng Resilience4j RateLimiter hoặc thư viện đã có, nhưng vẫn phải xác định chính xác **source resource nào** được bảo vệ.

### 8.3. Phân bổ theo số pods tối đa, không theo số hiện tại

Nếu DB có fallback budget 800 reads/s và HPA có thể scale tới 40 pods, local budget 20 reads/s/pod là một cách phân bổ **bảo thủ** theo tổng 800, chưa kể burst đồng bộ giữa pods. Chia 800 cho 10 pods hiện tại rồi để 40 pods scale tự do sẽ tạo mức 3.200 reads/s. Với HPA/autoscaling, cấu hình rate/concurrency budget phải cập nhật an toàn theo tổng số instances và các workloads cùng dùng DB.

### 8.4. Admission trước retry

Nếu một request được source admission rồi driver retry 3 lần, **một token request có thể tạo ba queries nguồn**. Cần giới hạn **attempts hoặc work units thực sự**, không chỉ HTTP calls. Một lựa chọn là không retry expensive reads trong outage, hoặc tính retries vào cùng deadline/quota. Driver/gateway retry cũng cần được đưa vào phép đo.

### 8.5. Bảo vệ công bằng

Một tenant có thể tạo rất nhiều unique query keys và liên tục miss. Nếu admission FIFO, tenant đó chiếm nguồn khiến mọi người khác bị từ chối. Chia quota theo tenant class/priority/query cost; giới hạn unique key cardinality và deep pagination. Không để cached query key chứa dữ liệu nhạy xuất hiện trong metric labels hoặc response lỗi.

## 9. Circuit breaker cho cache: tốt nhưng dễ chuyển sự cố sang DB

### 9.1. Trạng thái đóng/mở/thử lại

~~~mermaid
stateDiagram-v2
    [*] --> Closed
    Closed --> Open: Lỗi cache vượt ngưỡng
    Open --> HalfOpen: Hết thời gian chờ
    HalfOpen --> Closed: Probe đủ thành công
    HalfOpen --> Open: Probe tiếp tục thất bại
~~~

Trong `Closed`, request được phép thử Redis; khi lỗi vượt ngưỡng, `Open` bỏ Redis; `HalfOpen` thử một số request giới hạn để xem Redis phục hồi. Đây là **mô hình tổng quát**, chi tiết do implementation/config điều khiển.

### 9.2. Circuit breaker Redis không có nghĩa bỏ qua source limiter

Một sai lầm phổ biến:

~~~text
if (redisBreaker.isOpen()) {
    return repository.findById(id);  // fallback không giới hạn
}
~~~

Khi Redis breaker `Open`, mọi request đi DB. Vì vậy phải có source admission **sau** cache attempt/breaker decision. Trạng thái `Open` nên đi kèm traffic shaping/load shedding, không coi là giấy phép tải nguồn.

### 9.3. Phân biệt cache breaker và source breaker

| Breaker | Đo lỗi của ai? | Hành động khi Open |
| --- | --- | --- |
| Redis breaker | Redis command timeout/connect failure | Bỏ các calls tới Redis, lựa chọn nguồn/stale theo quota |
| DB/source breaker | DB/service downstream timeout, pool errors | Không gọi tiếp nguồn trong thời gian phục hồi; trả stale/degraded/503 theo business |
| Feature-specific breaker | Search engine/remote suggestions | Tắt phần gợi ý thay vì tê liệt checkout |

Không gom cả Redis exception và DB exception vào một breaker duy nhất nếu bạn cần chẩn đoán và bảo vệ đúng tài nguyên.

### 9.4. Half-open phải hạn chế số probe

Sau khi Redis phục hồi, nếu 10.000 requests cùng chạy vào `HalfOpen`, Redis vừa hồi có thể lại quá tải. Chỉ cho **số lượng probe hạn chế**, chuyển về Closed từ từ, có random jitter khi nhiều pods. Cân nhắc việc reset connections/routing/topology sau failover; không cho toàn bộ traffic quay lại trong một lần tick.

### 9.5. Không mở breaker chỉ vì cache miss

Cache miss là kết quả nghiệp vụ của cache lookup, **không phải lỗi Redis**. Nếu đo miss như exception rồi mở circuit, hệ thống sẽ chuyển sang DB dù Redis khỏe. Tương tự một lỗi serialization do codec không tương thích là loại khác network transient; phải đo/alert và khắc phục schema thay vì retry liên tục.

## 10. Single-flight ngăn nhiều request cùng key đổ về nguồn

Khi 3.000 requests cùng cần product 982 và cache miss, chỉ nên có **một hoặc ít source loads có điều phối** theo key, thay vì 3.000 bản sao cùng query DB.

### 10.1. Tác dụng và giới hạn

~~~text
Không single-flight:
  500 requests key=A -> ~500 loader calls

Single-flight trong một JVM:
  500 requests key=A -> ~1 loader call + nhiều waiters

Nhiều pods:
  20 JVMs x 1 loader cho key=A -> có thể ~20 loader calls
~~~

Local single-flight giảm trùng lặp theo hot key, nhưng không giới hạn **tổng số distinct keys** đang miss; những keys khác nhau vẫn có thể làm DB cạn pool. Phải kết hợp source bulkhead và rate limit.

### 10.2. Ví dụ Caffeine LoadingCache

~~~java
// CatalogCardCache.java
import com.github.benmanes.caffeine.cache.CacheLoader;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

public final class CatalogCardCache {
    private final LoadingCache<String, CatalogCard> local;

    public record CatalogCard(
            String key, String title, long revision) {}

    public CatalogCardCache(
            BoundedSourceReader<String, CatalogCard> boundedSource) {
        CacheLoader<String, CatalogCard> loader =
                boundedSource::read;
        this.local = Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build(loader);
    }

    public CatalogCard get(String key) {
        return local.get(key);
    }
}
~~~

Với Caffeine `LoadingCache`, việc tính load cho **cùng key** được điều phối trong cache instance; các keys khác nhau vẫn có thể load đồng thời. Khi loader/source error, không thay bằng empty DTO hoặc cached `NotFound` giả. Ví dụ trên chỉ nói local Caffeine, **không** tự phối hợp các JVM hay thay đường Redis L2. Thông số `maximumSize`/`expireAfterWrite` là minh họa; memory footprint và freshness phải đo.

### 10.3. Khi Redis outage, distributed lock cũng có thể outage

Một hệ thống định dùng Redis lease để chỉ một pod load DB cho hot key. Nhưng nếu **cùng Redis** vừa chết, distributed lock cũng không lấy được. Không xây khả năng cứu tải phụ thuộc hoàn toàn vào cache đang hỏng. Nên luôn có local single-flight + per-pod source limits và một global-budget/fallback độc lập đủ bảo thủ.

### 10.4. Không để waiters chờ vô hạn

Một loader hot key bị treo có thể giữ hàng nghìn waiters. Cần deadline, cancellation policy, bounded queues/waiter count hoặc request-level rejection. Dùng single-flight không có nghĩa cho phép waiter count tăng vô hạn. Nếu một cached value vượt hard stale limit, không được âm thầm cho mọi waiter nhận stale chỉ để giảm lỗi.

## 11. Stale-if-error có kiểm soát: cứu UI, không cứu sai giao dịch

### 11.1. Giữ “last-known-good” khác với giữ một entry fresh

Một Caffeine L1 thông thường có `expireAfterWrite(30s)`: sau 30 giây, entry bị xem hết hạn và có thể bị loại, nên **không chắc còn giá trị cũ** để phục vụ trong sự cố Redis. Nếu business cho phép stale-if-error tới 5 phút, cần một chiến lược giữ **bản sao cuối cùng đáng tin** độc lập với cache fresh:

~~~text
Fresh cache:
  TTL ngắn, phục vụ khi còn fresh và đạt revision contract.

Last-known-good store:
  Chỉ giữ các snapshot đã xác thực từ nguồn/cache đáng tin,
  bounded size, retention lớn hơn hard stale window có chủ đích.
  Khi outage: chỉ phục vụ nếu snapshot age <= hard max age.

Authorization:
  Bắt buộc kiểm tra theo request trước khi dùng cả hai nơi.
~~~

**Không dùng retention TTL làm hard stale age**: một last-known-good object có thể được ghi lại nhiều lần từ Redis stale và reset `cachedAt`, trong khi dữ liệu nguồn không đổi nhiều giờ. Hard age nên tính từ `sourceSnapshotAsOf`/revision/generation đáng tin với đúng data scope.

### 11.2. Soft TTL, hard age và stale policy

| Mốc | Ý nghĩa | Hành vi |
| --- | --- | --- |
| Trước soft TTL | Snapshot hợp lệ theo cache policy | Trả ngay, không tải nguồn |
| Qua soft TTL nhưng chưa tới hard limit | Cần revalidate/refresh; có thể giữ làm dự phòng | Chỉ stale nếu business cho phép; source load bounded |
| Qua hard limit | Snapshot cũ quá mức đã duyệt | Không trả, dù Redis/DB đang lỗi |
| Source minimum revision lớn hơn cached revision | Caller có write mới cần đọc tối thiểu revision đó | Không dùng bản cũ dù age nhỏ |
| Quyền bị thu hồi hoặc sensitive decision | Snapshot stale allow không hợp lệ theo policy | Authoritative read hoặc fail closed |

### 11.3. Kịch bản fail-open khác stale-if-error

**Fail-open GET** thường là bỏ qua cache và **gọi nguồn**. **Stale-if-error** là trả bản đã lưu khi một số dependency không khả dụng, tránh nguồn load nếu được nghiệp vụ duyệt. Hai cơ chế có thể kết hợp:

~~~text
Redis lỗi, local fresh value còn hợp lệ -> trả local fresh.
Redis lỗi, last-good còn trong hard budget -> có thể trả stale.
Redis lỗi, không có bản phù hợp -> xin source admission.
Source admission từ chối -> degraded/503, không đổ tràn DB.
Source trả timeout -> stale-if-error chỉ theo contract.
~~~

Với dữ liệu cần chứng thực hiện hành, ngay cả local fresh có tuổi 1 giây cũng có thể không đủ. Không áp stale-if-error cho cached permission allow/checkout stock.

### 11.4. Không tái ghi last-known-good một cách vô hạn

Một trường hợp nguy hiểm:

~~~text
T0  Source snapshot rev41 được tạo.
T1  Redis outage; Caffeine giữ rev41.
T2  App mỗi lần trả stale lại put rev41 vào lastGood.
T3  lastGood TTL liên tục được làm mới.
T4  Sau 2 giờ hệ thống vẫn cho rằng rev41 còn trong "5 phút".
~~~

Không refresh tuổi **nguồn** của snapshot khi chỉ phục vụ lại nó. Chỉ cập nhật `sourceSnapshotAsOf` nếu **nguồn authority thực sự tạo/chứng minh snapshot mới**. Dùng clock đáng tin, clock-skew handling và per-dataset generation; nếu không biết snapshot age, fail safe theo nghiệp vụ.

### 11.5. Stale-while-revalidate không cho phép background flood

Khi có bản cũ được phép dùng, một request có thể kích hoạt refresh bất đồng bộ. Nhưng 10.000 requests cùng kích hoạt refresh sẽ lại tạo stampede. Giới hạn **một refresh/key/JVM**, tổng số refresh đang chạy, source tokens và deadlines; có jitter/backoff. Khi refresh lỗi, ghi metric nhưng không lặp refresh mỗi request không giới hạn.

### 11.6. Chấp nhận trả lỗi sớm hơn trả sai

Nếu data scope không được phục vụ stale, và không còn source admission, có thể trả `503 Service Unavailable`/`Retry-After` phù hợp. **Không** trả JSON rỗng để giả kết quả “không có sản phẩm”, không cho phép hành động và không dùng cached deny/allow ngoài policy.

## 12. Ví dụ Java: tuyến fallback có policy và ngân sách

Mẫu sau minh họa đường đọc **public catalog**; không dùng nó cho authorization, pricing cuối cùng hoặc inventory reservation. Các thành phần Spring/Redis thật được nối qua interface để unit test có thể gây lỗi có kiểm soát.

### 12.1. Value chứa provenance của snapshot

~~~java
// CatalogSnapshot.java
import java.time.Instant;

public record CatalogSnapshot(
        long tenantId,
        long productId,
        String locale,
        long revision,
        Instant sourceSnapshotAsOf,
        String title
) {}
~~~

~~~java
// CatalogKey.java
public record CatalogKey(
        long tenantId, long productId, String locale
) {}
~~~

### 12.2. Cache ports, source port và chính sách đọc

~~~java
// RedisCatalogPort.java
import java.util.Optional;

public interface RedisCatalogPort {
    // Optional.empty(): cache lookup thành công, không có key.
    // RuntimeException: Redis không thể xác minh kết quả.
    Optional<CatalogSnapshot> get(CatalogKey key);
    void put(CatalogKey key, CatalogSnapshot value);
}
~~~

~~~java
// CatalogSourcePort.java
public interface CatalogSourcePort {
    // Throw khi DB lỗi. NotFound phải dùng typed result riêng
    // trong production, không được biến source error thành null.
    CatalogSnapshot readFromAuthority(
            CatalogKey key, long minimumRevision);
}
~~~

~~~java
// CatalogReadPolicy.java
import java.time.Duration;

public record CatalogReadPolicy(
        Duration maximumSourceSnapshotAge,
        long minimumRevision,
        boolean allowStaleOnFailure
) {
    public CatalogReadPolicy {
        if (maximumSourceSnapshotAge.isNegative()
                || minimumRevision < 0) {
            throw new IllegalArgumentException("Invalid policy");
        }
    }
}
~~~

Trong production, `sourceSnapshotAsOf` phải phản ánh đúng nội dung value: nếu dữ liệu aggregate nhiều tables có độ mới khác nhau, một timestamp sản phẩm không đại diện cho mọi field. `minimumRevision` có ý nghĩa trong cùng domain/scope được nguồn quản lý; không so các version của những hệ thống không cùng ordering.

### 12.3. Bảo vệ nguồn trước khi chạm database

~~~java
// ProtectedCatalogSource.java
public final class ProtectedCatalogSource {
    public record SourceRead(
            CatalogKey key, long minimumRevision) {}

    private final LocalTokenBucket rate;
    private final BoundedSourceReader<SourceRead, CatalogSnapshot> bulkhead;

    public ProtectedCatalogSource(
            LocalTokenBucket rate,
            BoundedSourceReader<SourceRead, CatalogSnapshot> bulkhead) {
        this.rate = rate;
        this.bulkhead = bulkhead;
    }

    public CatalogSnapshot read(
            CatalogKey key, long minimumRevision) {
        // Admission nhanh; kết hợp thêm global quota nếu cần.
        if (!rate.tryTake()) {
            throw new SourceOverloadedException(
                    "Fallback rate budget exhausted");
        }
        return bulkhead.read(new SourceRead(key, minimumRevision));
    }
}
~~~

Đây là ví dụ **bảo vệ local**. Source loader được inject vào `BoundedSourceReader` phải gọi `CatalogSourcePort.readFromAuthority(input.key(), input.minimumRevision())`; không được bỏ qua minimum revision trong khi chuyển tiếp. Các read operations phải được đo lường và phân chia quotas theo nhiều loại query, tenant và số pods tối đa; implementation source cần timeout tại driver và bảo đảm minimum revision khi trả value.

### 12.4. Orchestrator Caffeine → Redis → bounded source

~~~java
// SourceUnavailableException.java
public final class SourceUnavailableException
        extends RuntimeException {
    public SourceUnavailableException(String message) {
        super(message);
    }
}
~~~

~~~java
// CatalogAccessGuard.java
public interface CatalogAccessGuard {
    void requireReadAccess(long principalId, long tenantId);
}
~~~

~~~java
// ResilientCatalogReader.java
import com.github.benmanes.caffeine.cache.Cache;
import java.time.Clock;
import java.time.Duration;

public final class ResilientCatalogReader {
    private final Cache<CatalogKey, CatalogSnapshot> localFresh;
    private final Cache<CatalogKey, CatalogSnapshot> lastKnownGood;
    private final RedisCatalogPort redis;
    private final ProtectedCatalogSource source;
    private final CatalogAccessGuard guard;
    private final Clock clock;

    public ResilientCatalogReader(
            Cache<CatalogKey, CatalogSnapshot> localFresh,
            Cache<CatalogKey, CatalogSnapshot> lastKnownGood,
            RedisCatalogPort redis,
            ProtectedCatalogSource source,
            CatalogAccessGuard guard,
            Clock clock) {
        this.localFresh = localFresh;
        this.lastKnownGood = lastKnownGood;
        this.redis = redis;
        this.source = source;
        this.guard = guard;
        this.clock = clock;
    }

    public CatalogSnapshot read(
            long principalId,
            CatalogKey key,
            CatalogReadPolicy policy) {

        // Luôn chạy trên cả HIT và MISS.
        guard.requireReadAccess(principalId, key.tenantId());

        CatalogSnapshot fromL1 = localFresh.getIfPresent(key);
        if (usable(fromL1, key, policy)) {
            return fromL1;
        }

        boolean redisFailed = false;
        try {
            var fromL2 = redis.get(key);
            if (fromL2.isPresent()) {
                CatalogSnapshot snapshot = fromL2.get();
                if (usable(snapshot, key, policy)) {
                    localFresh.put(key, snapshot);
                    // Chỉ giữ last-known-good có provenance đúng.
                    lastKnownGood.put(key, snapshot);
                    return snapshot;
                }
            }
        } catch (RuntimeException cacheError) {
            // Thực tế phải ghi metrics theo cache error family.
            redisFailed = true;
        }

        // Khi Redis đang lỗi, ưu tiên phục vụ local snapshot
        // đã được business cho phép, tiết kiệm nguồn.
        if (redisFailed && policy.allowStaleOnFailure()) {
            CatalogSnapshot stale = lastKnownGood.getIfPresent(key);
            if (usable(stale, key, policy)) {
                return stale;
            }
        }

        try {
            CatalogSnapshot loaded =
                    source.read(key, policy.minimumRevision());
            if (!usable(loaded, key, policy)) {
                throw new SourceUnavailableException(
                        "Source snapshot violates freshness contract");
            }

            localFresh.put(key, loaded);
            lastKnownGood.put(key, loaded);

            try {
                redis.put(key, loaded);  // best-effort cache fill
            } catch (RuntimeException cacheWriteError) {
                // Metric + alert, không làm hỏng result nguồn.
            }
            return loaded;
        } catch (SourceOverloadedException
                 | SourceUnavailableException e) {
            // Không nuốt các lỗi khác như NotFound/AccessDenied.
            if (policy.allowStaleOnFailure()) {
                CatalogSnapshot stale = lastKnownGood.getIfPresent(key);
                if (usable(stale, key, policy)) {
                    return stale;
                }
            }
            throw e;
        }
    }

    private boolean usable(
            CatalogSnapshot snapshot,
            CatalogKey key,
            CatalogReadPolicy policy) {
        if (snapshot == null
                || snapshot.sourceSnapshotAsOf() == null
                || snapshot.tenantId() != key.tenantId()
                || snapshot.productId() != key.productId()
                || !snapshot.locale().equals(key.locale())
                || snapshot.revision() < policy.minimumRevision()) {
            return false;
        }

        Duration age = Duration.between(
                snapshot.sourceSnapshotAsOf(), clock.instant());
        return !age.isNegative()
                && age.compareTo(
                        policy.maximumSourceSnapshotAge()) <= 0;
    }
}
~~~

### 12.5. Đọc đúng các giả định của ví dụ

Ví dụ có chủ ý **không triển khai** toàn bộ hệ thống production. Khi dùng thực tế cần:

1. **Chỉ áp cho public catalog:** kiểm tra quyền ở `CatalogAccessGuard` trước hit; với permission-sensitive snapshot không cho stale allow khi không xác minh được quyền.
2. **Cấu hình hai Caffeine caches độc lập:** `localFresh` có TTL ngắn; `lastKnownGood` retention dài hơn hard age nhưng bounded size/weight. Không “refresh cachedAt” khi trả bản cũ.
3. **Biết rõ source provenance:** `sourceSnapshotAsOf` và `revision` phải đến từ snapshot hợp lệ; không dùng thời điểm Redis fill như thời điểm DB commit.
4. **Kiểm soát lỗi source:** adapter DB chỉ đổi **transport/unavailable errors** thành `SourceUnavailableException`. Authoritative NotFound và AccessDenied phải đi theo kết quả/exception riêng; không bị `catch` fallback sang stale 200.
5. **Chặn nguồn trước loader:** `ProtectedCatalogSource` giới hạn local rate và concurrency. Cần bổ sung source timeout, cancellation, global budget, per-tenant fairness, retries và metrics.
6. **Kiểm tra race khi PUT Redis:** một loader cũ có thể hoàn tất sau writer invalidation. Dùng versioned key/epoch hoặc revision fence trước production, không chỉ `redis.put(key,loaded)` vô điều kiện.
7. **Đúng deadline:** ví dụ không truyền request deadline, nên chưa bảo đảm latency SLO; cần tích hợp timeout/cancellation ở HTTP/Redis/DB layers.
8. **Không cho source nil giả:** `readFromAuthority` không được trả `null` khi DB timeout; danh mục cho phép NotFound phải có typed result và negative-cache policy riêng.
9. **Cách cấu hình bean:** các class trong đoạn là những file độc lập trong package phù hợp; sử dụng dependency Caffeine và Java 17, cùng Spring ở tầng controller/service khi ghép ứng dụng.

**Điểm học tập:** Mọi request phải đi qua quyết định **“có được dùng bản cũ?”** và **“còn ngân sách để đọc nguồn?”** trước khi fallback. Một đoạn `try { return redis.get() } catch (...) { return repository.get() }` ngắn không đủ cho hệ thống chịu tải.

## 13. Spring Cache và CacheErrorHandler: thuận tiện nhưng không phải quota manager

Spring Cache giúp tách caching concerns khỏi logic business. Tuy nhiên, lỗi Redis trong `@Cacheable` có thể khiến request thất bại theo mặc định; một `CacheErrorHandler` tự chọn fail-open có thể khiến Spring chạy method (đường cache lookup thường), **nhưng không tự giới hạn lượt gọi DB**.

### 13.1. Bốn thao tác lỗi khác nhau

~~~java
import org.springframework.cache.Cache;
import org.springframework.cache.interceptor.CacheErrorHandler;

public final class CatalogCacheErrorHandler
        implements CacheErrorHandler {

    private boolean isBestEffortRead(Cache cache) {
        return "publicCatalogCards".equals(cache.getName());
    }

    @Override
    public void handleCacheGetError(
            RuntimeException error, Cache cache, Object key) {
        // Ghi metric cache=get,error; không log raw key.
        if (!isBestEffortRead(cache)) {
            throw error;
        }
        // Ở đường cache lookup bình thường, cho phép tiếp tục
        // đến method/source, nhưng source vẫn PHẢI có admission.
    }

    @Override
    public void handleCachePutError(
            RuntimeException error,
            Cache cache, Object key, Object value) {
        if (!isBestEffortRead(cache)) {
            throw error;
        }
        // Bỏ cache fill lỗi với value best-effort.
    }

    @Override
    public void handleCacheEvictError(
            RuntimeException error, Cache cache, Object key) {
        // Eviction failure có thể làm stale sau commit:
        // cần detect + repair, không nuốt tùy tiện.
        throw error;
    }

    @Override
    public void handleCacheClearError(
            RuntimeException error, Cache cache) {
        // Clear có thể partial, cần reconciliation.
        throw error;
    }
}
~~~

Mẫu trên nhấn mạnh **sự khác biệt GET/PUT với EVICT/CLEAR**. Trong production, thêm metrics và xử lý lỗi sau DB commit cho invalidation; throw lỗi eviction không rollback được giao dịch DB đã commit. Chưa triển khai outbox/reconciliation tức chưa có bảo đảm tính đúng đắn đầy đủ.

### 13.2. Đăng ký đúng qua CachingConfigurer

~~~java
import org.springframework.cache.annotation.CachingConfigurer;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.interceptor.CacheErrorHandler;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
public class CatalogCachingConfig implements CachingConfigurer {
    @Override
    public CacheErrorHandler errorHandler() {
        return new CatalogCacheErrorHandler();
    }
}
~~~

Một bean implement `CacheErrorHandler` bất kỳ không phải lúc nào được Spring dùng tự động; hãy xác minh cấu hình caching infrastructure. Nếu có nhiều managers, chọn đúng region và cache manager. Đừng dùng một allowlist “public” cho DTO chứa permission-sensitive fields.

### 13.3. Hạn chế của @Cacheable(sync=true)

Với `@Cacheable(sync=true)`, Spring có thể dùng `Cache.get(key, Callable)`, khác đường non-sync. Lỗi do cache provider, lỗi loader và exception wrapping `Cache.ValueRetrievalException` có thể có semantics riêng; **không suy handler nuốt GET error thì chắc chắn loader chạy lại**. Test đúng provider/version và đừng dùng annotation làm lớp bảo đảm source quotas. Đặt source bulkhead/rate limiter **trong loader service mà mọi miss phải đi qua**, hoặc viết orchestration rõ như mục 12.

### 13.4. Spring Cache không ngăn self-invocation

Một method gọi `this.loadCached()` trong cùng bean có thể bỏ qua caching proxy; cả hit/miss/handler sẽ không hoạt động như dự tính. Test qua `ApplicationContext` và tách façade → cached reader bean. Đồng thời, xác thực/authorization và min-revision gate phải chạy cả khi cache hit, không chỉ bên trong `@Cacheable` method body.

## 14. Khôi phục sau outage: Redis “healthy” chưa có nghĩa hệ thống an toàn

### 14.1. Ba giai đoạn khác nhau

~~~text
Giai đoạn A — Redis outage:
  GET lỗi, breaker mở, một phần traffic vào L1/stale/source.

Giai đoạn B — Redis kết nối lại nhưng cache rỗng/cold:
  GET thành công nhưng phần lớn MISS.
  Source vẫn nhận tải lớn khi các key được nạp lại.

Giai đoạn C — Cache dần warm:
  Hit ratio cải thiện, source fallback giảm.
  Nhưng còn cần xác minh value revision/TTL và L1 nhất quán.
~~~

Một breaker chỉ nhìn Redis network failure có thể đóng ngay ở giai đoạn B và gửi rất nhiều requests tới Redis. Redis hoạt động nhưng nhiều keys đều miss, **source stampede tiếp tục xảy ra**. Không tắt source admission ngay khi Redis `PING` trả lời OK.

### 14.2. Quay lại bình thường theo từng nấc

~~~mermaid
flowchart TD
    A["Redis endpoint healthy"] --> B["Half-open giới hạn probes"]
    B --> C{"Latency/error rate đạt ngưỡng?"}
    C -->|Không| D["Backoff + tiếp tục degraded mode"]
    C -->|Có| E["Bắt đầu cache refill có điều khiển"]
    E --> F["Ưu tiên hot keys / traffic quan trọng"]
    F --> G["Theo dõi cache hit + source QPS"]
    G --> H{"Nguồn và Redis ổn định?"}
    H -->|Chưa| I["Giữ source limits / giảm refill speed"]
    I --> G
    H -->|Rồi| J["Bỏ chế độ incident theo chính sách"]
~~~

**Đừng** cho 50 pods cùng quét/warm toàn bộ product IDs trên startup, làm DB nhận traffic gấp 50 lần. Nếu cần prewarm, dùng producer coordinator hoặc distributed work queue độc lập với Redis outage, concurrency global bound và thứ tự theo hot-key popularity. Có thể warm một tập rất nhỏ, phần còn lại để traffic thực nạp với single-flight/admission.

### 14.3. TTL jitter và admission sau warmup

Nếu mọi key được tạo lại trong cùng một phút với TTL cố định 60 giây, chúng có thể hết hạn đồng loạt vào phút kế tiếp. Dùng TTL jitter phù hợp (không làm vượt freshness hard limit) và warmup có pacing để tránh tạo **làn sóng thứ hai** sau khi phục hồi.

### 14.4. Khôi phục các phiên bản cũ có nguy cơ ghi lùi

Trong outage, một loader local có thể giữ snapshot rev41 trong khi DB đã rev42. Khi Redis phục hồi, không được đẩy lại last-known-good rev41 vào Redis một cách vô điều kiện. Cache refill nên đến từ nguồn/snapshot revision đáng tin hoặc dùng versioned key/revision fence. Nếu một outbox event `rev42` đang pending, phải áp đúng thứ tự hoặc dùng monotonic generation.

### 14.5. Khôi phục L1 của các pods

Một pod có Caffeine L1 stale vẫn phục vụ cache hit mà không hỏi Redis vừa phục hồi. Cần hard TTL, revision reconciliation, durable invalidation event hoặc bypass theo min revision. Redis phục hồi không làm tất cả Caffeine entries tự đổi; CDN/browser cũng có freshness riêng.

### 14.6. Đừng quên distributed coordination state

Nếu Redis chỉ là cache derived data, có thể rebuild từ DB. Nhưng nếu cùng cluster còn chứa state idempotency, locks, rate limiter hoặc queue cần durability, sau outage **không tự coi chúng có thể rebuild an toàn**. Cần phân loại Redis workload, kiểm tra persistence/failover/replication semantics và tránh để thao tác cache best-effort lấn sang state điều phối mang side effects.

## 15. Phản hồi API khi hết ngân sách nguồn

### 15.1. Không dùng một status code cho mọi kết quả

| Tình huống | Phản hồi phù hợp theo contract |
| --- | --- |
| Catalog có last-good được phép dùng | Trả 200 với snapshot và metadata/as-of/degraded signal nếu API đã công bố |
| Endpoint có thể thiếu recommendations | Trả phần nội dung chính và `recommendationsUnavailable=true` hoặc bỏ widget rõ ràng |
| Fallback vượt source admission | Trả lỗi tạm thời như 503/429 theo ý nghĩa và cách gateway áp; cân nhắc `Retry-After` |
| DB nguồn không khả dụng, không có stale hợp lệ | 503 hoặc lỗi downstream được map phù hợp, không 404 |
| Product thực sự không tồn tại tại nguồn | 404/typed NotFound theo contract, không suy từ cache timeout |
| Quyền không thể kiểm chứng | Từ chối thao tác theo policy, không trả cached allow cũ |
| Mutation đã commit DB, cache eviction lỗi | Phân biệt outcome của mutation với invalidation repair; tránh retry side effects |

**Chọn 429 hay 503 có ý nghĩa:** 429 thường nói caller đang vượt một chính sách giới hạn, 503 thường nói dịch vụ tạm không sẵn sàng. Không giả mỗi 503 luôn có `Retry-After` hoặc rằng mọi client sẽ tuân thủ nó; phải giới hạn client/gateway retries và thêm jitter.

### 15.2. Ví dụ metadata cho degraded public response

~~~json
{
  "product": {
    "id": 982,
    "title": "Bàn làm việc"
  },
  "freshness": {
    "mode": "LAST_KNOWN_GOOD",
    "sourceRevision": 41,
    "sourceSnapshotAsOf": "2026-12-05T03:00:00Z",
    "isDegraded": true
  }
}
~~~

Schema minh họa. Nếu client không hỗ trợ field này, cần thiết kế tương thích thay vì âm thầm đổi `200` body từ fresh sang stale nhưng UI vẫn gắn nhãn “cập nhật tức thì”. Không để token/PII lọt vào diagnostics; không dùng snapshot timestamp không có nguồn xác thực.

### 15.3. Retry-After và tránh đồng bộ retry

~~~http
HTTP/1.1 503 Service Unavailable
Retry-After: 3
Content-Type: application/json
Cache-Control: no-store

{"code":"TEMPORARILY_UNAVAILABLE","retryable":true}
~~~

`Retry-After: 3` là ví dụ; client cần exponential backoff + jitter và tổng số attempts có giới hạn. Với `Cache-Control: no-store` trên response lỗi, tránh HTTP/CDN tự lưu một thông báo thất bại theo cách không mong muốn. Không dùng `Retry-After` để đề nghị hàng chục nghìn clients retry cùng thời điểm mà không có jitter.

### 15.4. Tránh HTTP cache biến một sự cố thành lỗi kéo dài

Cache HTTP/CDN có policy riêng. Một response 503 không nên được lưu không chủ đích và phục vụ lại sau khi Redis/DB đã hồi; tương tự, một response stale 200 cần Cache-Control/ETag/Vary đúng với độ mới và biến thể. Nếu browser còn fresh, Redis đã invalidated không có nghĩa browser gọi origin ngay. Kiểm tra toàn đường L1→L2→HTTP theo freshness contract.

## 16. Metrics và SLO trong chế độ degraded

Một thiết kế fail-open không có metric có thể tạo **HTTP 200 cao nhưng DB p99 tăng và cache data stale**. Vì vậy phải đo ít nhất bốn chiều: availability, source safety, freshness và cost.

### 16.1. Các tín hiệu quan trọng

| Tầng | Metric | Ý nghĩa |
| --- | --- | --- |
| HTTP | RPS, 2xx/4xx/5xx, degraded 200, p95/p99 | Người dùng thấy gì khi fallback hoặc bị từ chối? |
| Caffeine L1 | Hits, misses, stale served, hard-age rejects, load count | Local cache còn bảo vệ bao nhiêu traffic? |
| Redis | GET/PUT timeout, connection failures, breaker state, hit/miss | Redis đang lỗi hay chỉ cold cache? |
| Source admission | Rate tokens used/rejected, bulkhead permits, in-flight/queue | Bao nhiêu request được phép chạm nguồn? |
| Source | QPS thực tế, CPU, pool usage, IOPS, query p95/p99 | Có vượt năng lực nguồn an toàn không? |
| Retry | Attempts/request theo driver/service/gateway | Retry amplification có đang xảy ra? |
| Coalescing | Loaders per key, waiter count, duplicate work avoided | Hot-key stampede đã được giảm chưa? |
| Business | Minimum revision violations, stale age, NotFound correctness | Fallback có trả kết quả đúng hợp đồng không? |
| Cache recovery | Redis warm hit ratio, prewarm QPS, source misses sau reconnect | Có làn sóng miss thứ hai không? |
| Event pipeline | CDC/outbox lag, invalidation failures, L1 epoch discrepancy | Cache đã hội tụ sau commit chưa? |

### 16.2. Đặt điều kiện thành công đúng

Ví dụ acceptance criteria khi Redis outage (chỉ minh họa):

~~~text
Source total QPS <= measured safe budget for each query class.
Source in-flight <= configured global/pod bound.
No accepted checkout/permission action from stale data.
Public catalog stale returned only within hard age.
No DB/source timeout incorrectly turned into 404.
Cache outage recovery does not cause a second DB overload.
No unbounded thread/request queue growth.
API degraded/rejected behavior is visible in metrics.
~~~

Một outage có thể làm tỷ lệ 503 tăng trong ngắn hạn mà thiết kế **vẫn đúng** nếu nhờ từ chối sớm, hệ thống bảo vệ nguồn và các luồng thiết yếu còn hoạt động. Một thiết kế “100% HTTP 200” nhưng DB mất khả dụng toàn cụm sau 30 giây là kết quả tệ hơn.

### 16.3. Độ mới và tải phải đo cùng nhau

Khi bật stale-if-error, source QPS giảm nhưng snapshot age có thể tăng. Khi tắt stale, snapshot đúng hơn nhưng load tăng. Hãy đặt **hai giới hạn đồng thời**: source safety budget và maximum staleness per workflow. Nếu không thể thỏa cả hai, degrade/reject theo ưu tiên nghiệp vụ; không che đi trade-off bằng một metric trung bình.

### 16.4. Đừng ghi nhãn cardinality không giới hạn

Sử dụng các nhãn hữu hạn như `workflow`, `layer`, `error_type`, `fallback_outcome`, `provider`, `pool`. Không đưa raw cache key, user ID, arbitrary query string, tenant ID vô hạn, token hay JSON value vào Prometheus/Micrometer labels. Dùng sampled traces/structured logs có redaction để điều tra key cụ thể.

## 17. Kiểm thử outage: chứng minh DB không bị dồn tải

Đoạn code và kiểm thử ở các mục trước là **ví dụ đào tạo**, chưa được build trong STEP 4. Để phát hành, cần integration tests trên Spring/Caffeine/Redis/DB version thực, đồng thời fault injection và load test với traffic đại diện.

### 17.1. Unit test semaphore từ chối trước khi gọi loader

~~~java
// BoundedSourceReaderTest.java (JUnit 5)
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

class BoundedSourceReaderTest {
    @Test
    void rejectsSecondCallWhileOneSourceReadIsInFlight()
            throws Exception {
        CountDownLatch started = new CountDownLatch(1);
        CountDownLatch release = new CountDownLatch(1);
        AtomicInteger calls = new AtomicInteger();

        BoundedSourceReader<String, String> reader =
                new BoundedSourceReader<>(1, key -> {
                    calls.incrementAndGet();
                    started.countDown();
                    try {
                        if (!release.await(2, TimeUnit.SECONDS)) {
                            throw new IllegalStateException(
                                    "Test source was not released");
                        }
                    } catch (InterruptedException e) {
                        Thread.currentThread().interrupt();
                        throw new IllegalStateException(e);
                    }
                    return "source-value";
                });

        Thread first = new Thread(() -> reader.read("A"));
        first.start();
        assertTrue(started.await(2, TimeUnit.SECONDS));

        try {
            assertThrows(SourceOverloadedException.class,
                    () -> reader.read("B"));
            assertEquals(1, calls.get());
        } finally {
            release.countDown();
            first.join(2_000);
        }
        assertFalse(first.isAlive());
    }
}
~~~

Test dùng `CountDownLatch` để kiểm soát lịch và ngưỡng timeout **chỉ nhằm tránh treo test**, không dùng `Thread.sleep(...)` để hy vọng trùng lịch race. Nó chứng minh một JVM không cho gọi loader thứ hai khi permit đã bị chiếm; không chứng minh global source quota hoặc DB throughput bền vững.

### 17.2. Test Spring Cache không làm fallback vô hạn

Một fake `Cache` có thể ném lỗi khi `get`; `@Cacheable` với `CacheErrorHandler` cho phép bỏ qua GET error rồi gọi method. Nhưng loader phải đi qua `ProtectedCatalogSource`. Kịch bản:

~~~text
Cache provider: mọi GET ném RuntimeException.
Business loader: nhận 1.000 concurrent requests.
Source budget: 10 in-flight/pod và token budget phù hợp.

Phải xác minh:
  - Handler nhận GET errors và không giả key NotFound.
  - Source.read thực tế không vượt maxInFlight.
  - Các request vượt budget được reject/degrade, không chờ vô hạn.
  - Lỗi source không bị cache thành Missing.
  - Lỗi cache PUT không làm mất result đã lấy đúng từ nguồn.
  - EVICT/CLEAR failures vẫn có đường alert/repair.
~~~

Trong `@Cacheable(sync=true)`, cần test riêng với `Cache.get(key, Callable)` trên đúng provider; không giả các callback có đường đi giống hệt non-sync. Không kiểm tra qua đối tượng Java tự `new` mà bỏ Spring AOP proxy.

### 17.3. Kiểm thử Redis outage theo từng pha

| Pha | Tác động giả lập | Kỳ vọng đo được |
| --- | --- | --- |
| Bình thường | Redis healthy, hit ratio cao | DB baseline và p99 ổn định |
| Timeout tăng | 30–80% Redis calls bị chậm | Cache timeout/breaker, source budget không bị nhân |
| Redis mất kết nối | 100% GET cache lỗi | Last-good trong hard age, source bounded, reject sớm |
| L1 không có value | Cold pod mới bắt đầu | Không bùng loader/gateway retry vượt DB budget |
| DB cũng chậm | Source latency tăng 10 lần | Bulkhead/queue bảo vệ pool, không zombie query |
| Redis reconnect | Endpoint healthy nhưng keyspace cold | Prewarm có pacing, quota source vẫn giữ |
| Redis warm dần | Hit rate tăng | Hạ degraded mode có điều kiện, không dội traffic |
| CDN/browser stale | HTTP response vẫn fresh | Không tuyên bố data globally fresh chỉ vì Redis hồi |

### 17.4. Test một hot key và nhiều distinct keys

~~~text
Case HOT:
  5.000 requests đồng thời cho product A.
  Kiểm tra single-flight giảm số loader calls/key.
  Waiter count/deadline phải bounded.

Case WIDE:
  5.000 requests cho 5.000 product IDs khác nhau.
  Single-flight không giúp gộp; source rate/concurrency
  phải giới hạn; số request bị shed đo rõ.
~~~

Kiểm thử chỉ hot key có thể khiến hệ thống trông rất tốt nhưng thất bại trước các filter/search queries có cardinality cao. Cũng cần test tenant fairness để một client tạo keys ngẫu nhiên không chiếm toàn bộ DB fallback quota.

### 17.5. Test stale-if-error đúng hard limit

~~~java
// Pseudocode test oracle cho ResilientCatalogReader.
// Clock cố định, in-memory Caffeine fake và fake Redis lỗi.
// Với snapshotAsOf = now - 4 minutes:
//   policy.maxAge=5m, allowStale=true -> có thể dùng.
// Với snapshotAsOf = now - 6 minutes:
//   policy.maxAge=5m -> không được dùng.
// Với snapshot revision=41, minRevision=42:
//   không được dùng dù age=1s.
// Khi accessGuard deny:
//   tuyệt đối không trả cached value.
// Khi source đã xác nhận NotFound:
//   không trả stale Found tùy tiện.
~~~

Phải dùng `Clock.fixed` hoặc injected clock để tạo trường hợp ranh giới chính xác; test cũng nên xử lý timestamp tương lai/clock skew. Khi API có stale-if-error, xác minh client nhận metadata `isDegraded`/`sourceSnapshotAsOf` đúng và browser/CDN không kéo dài stale ngoài contract.

### 17.6. Test timeout không làm mất permit hoặc tạo zombie work

Mô phỏng loader ném exception, timeout từ DB driver, thread interrupt và client cancel. Xác minh permit được giải phóng trong `finally`, không có request chờ vô hạn và nguồn thực sự dừng/có giới hạn số công việc sau client deadline. Đừng coi `CompletableFuture.orTimeout` tự hủy câu SQL đang chạy; cần hiểu driver/network behavior.

### 17.7. Test với nhiều pods và HPA

~~~text
Source safe fallback limit: 800 reads/s toàn cụm.
Pods ban đầu: 10; HPA scale tới: 40.

Nếu local budget = 80/pod:
  40 pods x 80 = 3.200 reads/s -> sai.

Nếu local budget tính theo max pods = 20/pod:
  40 pods x 20 = 800 reads/s (chưa tính bursts/retries).

Cần kiểm tra:
  Quota thực tế, autoscale, uneven traffic, shared DB clients,
  source retry attempts, per-tenant fairness và headroom.
~~~

Nếu có global limiter, thử trường hợp limiter/control plane mất kết nối. Failure policy của limiter không được tự biến thành unlimited DB fallback. Đừng dùng Redis đang outage làm **duy nhất** cơ chế điều phối cứu tải.

### 17.8. Test race invalidate và snapshot revision

~~~text
Reader A: cache miss, DB SELECT rev41, barrier trước cache PUT.
Writer B: DB COMMIT rev42, invalidate cache key/epoch.
Reader A: tiếp tục PUT rev41.
Reader C: GET yêu cầu minimumRevision=42.

Kỳ vọng:
  - Không phục vụ rev41 cho C.
  - Nếu dùng versioned key, A ghi vào namespace epoch41.
  - Nếu dùng fence, không được ghi đè rev42 bằng rev41.
  - Không đổ toàn bộ traffic sang primary để kiểm tra từng key
    nếu nghiệp vụ chỉ cần bounded stale.
~~~

Một bản code có source limiter nhưng ghi lùi cache vẫn có thể đáp ứng p99 tốt mà **trả sai dữ liệu**; hiệu quả và correctness phải kiểm thử độc lập.

## 18. Runbook ứng phó Redis/cache outage mà không làm DB sập

### 18.1. Trước sự cố: chuẩn bị ngân sách và đường lui

1. **Đo baseline và safe capacity:** công bố ngưỡng DB/source QPS, in-flight, connection pool, p95/p99, query classes và headroom cho writes.
2. **Chia traffic theo mức quan trọng:** catalog, search, dashboard, checkout, permission và batch jobs không dùng cùng budget không giới hạn.
3. **Thử các modes:** Redis timeout/partition, Redis empty cache, source slow, CDC lag, L1 stale, HPA scale-out, gateway retry.
4. **Đặt guardrails:** deadline, breaker, source admission, queue bound, single-flight, stale hard limit và shedding.
5. **Định nghĩa người chịu trách nhiệm:** product owner quyết định dữ liệu được phép cũ; DB/on-call chịu safe capacity; security duyệt fail-closed path.
6. **Có cấu hình giảm tải độc lập:** feature flags/cache bypass/throttle không phụ thuộc Redis đang lỗi để bật.

### 18.2. Khi Redis bắt đầu timeout

~~~text
Signal:
  redis_get_error_ratio tăng
  cache_latency_p99 tăng
  source_fallback_started tăng

Action:
  Xác nhận lỗi cache GET chứ không phải cache miss.
  Kiểm tra Redis network/CPU/topology, app pool, serialization.
  Bật bounded fallback + soft/hard stale policies đã được duyệt.
  Giảm retry amplification ở driver/gateway.
  Theo dõi DB source QPS/concurrency ngay lập tức.
~~~

Không giải quyết bằng cách **tăng Redis timeout vô hạn**: làm vậy giữ threads lâu hơn và làm nguồn fallback trễ. Cũng không đơn giản giảm timeout xuống cực thấp khiến Redis khỏe bị cắt request và tạo nguồn miss giả.

### 18.3. Khi DB bắt đầu tiệm cận ngưỡng an toàn

Giữ ưu tiên cho writes và các reads bắt buộc có thẩm quyền. Giảm admission cho catalog/search, tạm ngừng những refresh/backfill không khẩn cấp, trả stale với nhãn **chỉ cho workflow đã phê duyệt**; nếu không có stale hợp lệ, shed load nhanh. Đừng âm thầm chuyển “không thể load recommendations” thành “không có sản phẩm tồn tại”, hay “không truy cập được quyền” thành “được phép”.

### 18.4. Khi cả Redis và DB/source đều không sẵn sàng

Không có một fallback chung bảo đảm mọi API hoạt động. Public static pages có thể được phục vụ từ một bản snapshot đã publish với hard age; read/transaction sensitive phải fail closed hoặc từ chối. HTTP/CDN cũng có policy stale riêng, cần bảo đảm không phục vụ thông tin user-specific chéo tenant. Lưu ý kiểm tra lại sau sự cố vì stale cached values có thể bị out-of-date lâu hơn thời điểm Redis mất kết nối.

### 18.5. Khi Redis thông báo đã hồi phục

**Không tắt breaker/source quota ngay lập tức.** Kiểm tra hit ratio, keyspace capacity, Redis memory, cache write errors và nguồn miss; thăm dò HalfOpen có giới hạn, đưa traffic trở lại từng nấc. Prewarm một tập hot keys có điều phối, không quét toàn DB trên mỗi pod. Theo dõi DB p99 và source rate trong giai đoạn cache cold.

### 18.6. Khi cache đã warm nhưng vẫn có stale

Đối chiếu revision/epoch của những key quan trọng, các pod Caffeine L1 và HTTP cache. Invalidation event bị mất, read replica lag hoặc loader cũ ghi sau eviction có thể tạo stale dù Redis không còn báo lỗi. Giải quyết theo source of truth/version; không chỉ reset cache toàn cụm nếu việc clear sẽ gây miss storm lần nữa.

### 18.7. Hậu kiểm và cải thiện

Ghi lại:

| Câu hỏi hậu kiểm | Bằng chứng cần có |
| --- | --- |
| Bao nhiêu requests thực sự vào source? | DB QPS/attempts, pool saturation, retry counts |
| Guardrails nào hoạt động? | Rate limiter rejects, bulkhead in-flight, breaker transitions |
| Có lỗi correctness/security không? | Stale violations, authorize decisions, false 404 |
| Người dùng thấy gì? | API 200 degraded/503, p95/p99, duration |
| Có làn sóng source load sau recovery? | Cold hit ratio, warmup rate, DB QPS sau reconnect |
| Điều phối đa pod có đúng? | Caffeine age/revision per pod, epoch/CDC lag |
| Outage có vượt budget đã phê duyệt? | Commit-to-visible, snapshot age, last-good hard age |

Không dùng kết luận “Redis outage kéo dài 2 phút nhưng tỷ lệ 200 vẫn 99%” để chứng minh thành công nếu nguồn DB cạn tài nguyên sau đó, hoặc ứng dụng trả stale vượt quy định.

## 19. Tình huống thực hành và cách chẩn đoán

### A. Redis chết, catch-all fallback làm DB quá tải

Application có 8.000 GET/s, Redis hit 96%. Developer thêm `catch(Exception) { return repository.find(...) }` để API không báo lỗi. Khi Redis outage, DB tăng từ vài trăm reads/s lên nhiều nghìn, pool timeout và cả endpoint ghi bị ảnh hưởng.

**Phân tích:** Fail-open không giới hạn tạo cascading failure. Cần cache timeout ngắn trong deadline, bounded source admission, source circuit breaker, load shedding và stale-if-error **chỉ với dữ liệu được duyệt**. Đo source attempts thực, không chỉ HTTP success.

### B. Circuit breaker mở khiến source nhận toàn traffic

Redis breaker chuyển `Open` rồi logic service đi thẳng DB cho mọi request mà không xin token.

**Phân tích:** Breaker Redis bảo vệ **Redis**, không bảo vệ **DB**. Fallback vẫn phải qua rate limiter, bulkhead và ưu tiên workload. Test outage với breaker mở, không chỉ test breaker có chuyển state đúng.

### C. 20 pods mỗi pod cho 100 fallback reads/s

DB chỉ chịu thêm 500 reads/s. Dev cấu hình mỗi pod limiter 100 reads/s, xem test một pod thành công. Khi 20 pods chạy, tổng có thể 2.000 reads/s.

**Phân tích:** Local quotas nhân theo số pods. Phân bổ theo **max HPA replicas** hoặc dùng global source budget độc lập; thử autoscale, uneven traffic, driver retries và shared workloads.

### D. Local single-flight tốt nhưng keys đều khác nhau

5.000 requests cùng đọc product A được coalesce thành một loader/JVM. Sau khi Redis outage, 5.000 requests lại đọc 5.000 random product IDs và DB vẫn quá tải.

**Phân tích:** Single-flight bảo vệ hot-key stampede, không bảo vệ nguồn trước **wide-key miss storm**. Cần aggregate rate/concurrency budget, query admission, cache admission policy và chống cache key pollution.

### E. Stale cache tồn tại nhưng Caffeine đã expire

Đội đặt Caffeine TTL 30 giây và thông báo “khi Redis lỗi, trả stale tối đa 5 phút”. Thực tế `getIfPresent` sau 30 giây không còn entry, mọi request fallback DB.

**Phân tích:** Fresh cache expiration và last-known-good retention là hai chính sách khác nhau. Nếu muốn stale-if-error, cần store dự phòng có hard-age riêng và bounded memory, hoặc snapshot publish ngoài hạ tầng lỗi. Không reset source snapshot age khi phục vụ lại stale.

### F. Stale-if-error biến thành “stale forever”

Code khi trả snapshot rev41 từ local cache luôn `put` lại cùng snapshot, reset entry TTL 5 phút. Redis outage kéo dài hai giờ, API vẫn xem value là “còn dưới 5 phút”.

**Phân tích:** Không tính độ cũ từ lần re-cache. Giữ `sourceSnapshotAsOf`/revision có nguồn đáng tin và kiểm tra hard limit trước mỗi lần phục vụ. Quá hạn thì reject/degrade theo contract.

### G. Catalog stale được dùng làm quyết định thanh toán

Trang sản phẩm giữ giá 899.000 đồng từ cache; pricing authority đã đổi giá. Checkout lấy chính cached value để tính tổng tiền.

**Phân tích:** Giá hiển thị có thể stale theo business policy, nhưng giá thanh toán phải đến từ quote/authority được xác minh. Nguồn pricing lỗi thì không tự chốt số tiền chỉ từ local fallback snapshot.

### H. Permission allow stale sau khi revoke

Admin thu hồi quyền tại DB, Redis outage và Caffeine L1 giữ `canApprove=true`. Service quyết định dùng last-good để giữ availability và chấp nhận hành động.

**Phân tích:** Đây là lỗi security, không phải fail-open cache an toàn. Thực hiện authoritative policy check hoặc fail closed; tách vùng cache quyền khỏi public catalog và không cho global stale-if-error override.

### I. Redis phục hồi nhưng nguồn còn bị dồn tải

Redis primary trả lời lại, nhưng keyspace gần rỗng. Circuit breaker đóng, phần lớn GET thành cache miss và hàng nghìn loader chạy đồng thời.

**Phân tích:** Phục hồi kết nối không đồng nghĩa phục hồi hit rate. Giữ source quota trong giai đoạn cold cache, prewarm có pacing, ưu tiên hot keys, theo dõi DB QPS/p99 rồi mới hạ degraded mode.

### J. Hết hạn đồng loạt gây làn sóng thứ hai

Sau restart, 100.000 keys được nạp trong một khoảng 10 giây và tất cả có TTL 60 giây. Đúng phút sau, chúng hết hạn đồng loạt làm DB tăng tải lần hai.

**Phân tích:** Dùng TTL jitter/refresh pacing khi contract cho phép, coalesce hot keys và giới hạn loader. Không chọn TTL rất dài để tránh tải nếu làm vượt freshness SLO.

### K. Source request timeout nhưng DB vẫn còn query đang chạy

HTTP request bị timeout sau 800 ms, nhưng JDBC query vẫn chiếm connection thêm 10 giây vì driver không cancel đúng. API throughput giảm dù số active requests đã nhỏ.

**Phân tích:** Deadline ứng dụng không đồng nghĩa dừng công việc ở DB. Cấu hình query/network timeout, kiểm thử cancellation, quan sát active SQL sessions, đảm bảo bulkhead permit phản ánh công việc còn tồn tại.

### L. Redis timeout bị coi là cache miss và lưu Missing

Cache GET ném lỗi, service catch mọi exception rồi trả `Optional.empty()`, sau đó negative-cache `Missing`. Mọi request trong một phút nhận 404 cho sản phẩm đang tồn tại.

**Phân tích:** Tách cache error, cache miss, authoritative NotFound và source unavailable. Không cache negative result từ lỗi transport hoặc replica lag. Khi CREATE, invalidate các negative keys liên quan.

### M. Global rate limit phụ thuộc chính Redis vừa hỏng

DB fallback được giới hạn bằng một Lua token bucket trên Redis cluster dùng làm cache. Khi Redis outage, rate-limit lookup cũng lỗi; code có default “allow all” để tránh chặn requests.

**Phân tích:** Cơ chế cứu tải phải chịu được lỗi của chính cache. Dùng local conservative limit, distributed quota ngoài failure domain, hoặc failure policy reject/degrade rõ; không cho limiter failure biến thành unlimited fallback.

### N. HPA scale-out nhân local fallback capacity

Autoscaler tăng từ 8 tới 48 pods do CPU cao. Mỗi pod có `Semaphore(50)`, số read source in-flight được phép tăng từ tối đa 400 lên 2.400 khi DB đang yếu.

**Phân tích:** Tính quota theo số pods tối đa và tổng connection budget; autoscaling ứng dụng không thể tự scale database tương ứng. Theo dõi source attempts/concurrency toàn cụm; giữ reserved capacity cho writes.

### O. Retry ở driver, application và gateway cùng hoạt động

Một Redis GET lỗi sinh 2 Redis attempts, một DB source fallback lỗi sinh 3 DB attempts, gateway retry nguyên HTTP request thêm 2 lần; số operations thật cao hơn nhiều so với request count.

**Phân tích:** Có một retry budget/deadline **đầu-cuối**, giới hạn từng layer, thêm backoff+jitter và chỉ retry operation idempotent/replay-safe. Source admission phải tính các attempts thực, không chỉ một token cho logical request rồi retry vô hạn.

### P. Last-known-good từ replica stale đã được “làm mới”

DB primary đã rev42, read replica chậm 30 giây còn rev41. Redis outage khiến service nạp lại rev41 từ replica rồi ghi `cachedAt=now` và cho rằng snapshot mới.

**Phân tích:** Cache entry age không phải source snapshot age. Nếu workflow đòi revision42, route primary/đợi replica theo deadline; không ghi dữ liệu nguồn cũ vào namespace/version mới. Stale policy cần đo từ source commit hoặc snapshot đáng tin.

### Q. Client Retry-After không có jitter

Service trả 503 với `Retry-After: 3` cho 100.000 clients. Tất cả cùng retry đúng giây thứ ba và Redis/DB mới hồi lại tiếp tục bị quá tải.

**Phân tích:** Server nên có admission/throttling; client/gateway có backoff + jitter và số lần retry giới hạn. Không dựa vào một header để giải quyết một lượng retries đồng bộ.

### R. Một tenant làm nghẽn quota của tất cả tenants

Tenant A gửi query filters ngẫu nhiên, gây miss ở hàng chục nghìn distinct keys, chiếm hầu hết source fallback tokens. Tenant B không đọc được product detail dù chỉ có 20 requests/s.

**Phân tích:** Cần tenant/query-class fairness, query input/cost limits, admission cho cache, tránh deep-page queries không cần thiết và reserve quota cho luồng trọng yếu. Không đưa raw tenant identifiers hoặc cache keys vào metric labels cardinality cao.

### S. Redis L2 được sửa nhưng Caffeine L1 vẫn stale

Sau external UPDATE và Redis invalidation, pod A còn cached entry rev41 trong Caffeine. Redis đã nạp rev42, nhưng pod A hit L1 và không hỏi Redis.

**Phân tích:** Mỗi L1 có TTL/revision/invalidation riêng. Dùng durable event/reconciliation/hard-age và test multi-pod; Redis recovery không tự đồng bộ local caches. Với read-your-writes cần minRevision/bypass rõ.

### T. Source breaker mở cho cả catalog và checkout

Một DB read breaker dùng chung toàn service mở do catalog search overload, khiến cả checkout writes/permission checks đều bị từ chối mặc dù một dedicated transaction pool có thể còn capacity.

**Phân tích:** Chia failure domain theo query class, source pools, transaction criticality và breaker scope phù hợp. Source admission cho catalog phải dành headroom cho writes, nhưng không giả tách breaker logic có thể cứu DB CPU nếu tất cả vẫn dùng một hạ tầng không tách tải.

## 20. Checklist: không dồn toàn bộ tải sang nguồn

### 20.1. Hiểu nguồn và chọn giới hạn

- [ ] Đã đo **safe source QPS/concurrency**, CPU/IOPS/connection pool theo query class, không ước đoán từ số pods.
- [ ] Đã tính nguồn tải còn lại sau **mất Redis 100%** và **khi Redis hoạt động nhưng cache cold**.
- [ ] Đã để headroom cho writes, critical reads, batch/replication và sự kiện bất thường.
- [ ] Đã xác định số pods tối đa khi HPA scale, không nhân local quotas vượt global budget.
- [ ] Đã phân chia budgets theo tenant/workload, ngăn search/report lấn source của checkout.
- [ ] Đã tính cả retries và background refresh/prewarm vào source load thực.

### 20.2. Bảo vệ nguồn khi cache miss/error

- [ ] Cache timeout đủ thấp theo deadline **nhưng không khiến Redis khỏe bị cắt vô cớ**.
- [ ] Cache GET error được phân biệt với cache miss và authoritative NotFound.
- [ ] Circuit breaker Redis Open vẫn phải đi qua source admission, không bật unlimited fallback.
- [ ] Có source concurrency bulkhead và rate limiter; queue/waiters đều bounded.
- [ ] Cơ chế quota cứu tải vẫn an toàn khi Redis không sẵn sàng.
- [ ] Single-flight gộp hot-key loads; source budget xử lý cả wide-key misses.
- [ ] Retry budget, backoff/jitter, cancellation và DB query timeout được đo đầu-cuối.
- [ ] Khi hết ngân sách nguồn, request được reject/degrade rõ, không chờ vô hạn.
- [ ] Critical writes/authoritative decisions không bị cache fallback best-effort làm sai invariant.

### 20.3. Stale và tính đúng đắn nghiệp vụ

- [ ] Business owner đã duyệt luồng nào được stale-if-error, luồng nào phải fail closed.
- [ ] Soft TTL và hard stale age được phân biệt; last-known-good storage có retention/capacity đủ.
- [ ] Hard stale age dựa trên provenance snapshot có thẩm quyền, không phải chỉ thời điểm cache put.
- [ ] Serving stale không làm reset source snapshot timestamp hoặc kéo dài hard age.
- [ ] Access guard/tenant scope chạy **trước** local cache hit và stale fallback.
- [ ] Read-your-writes/minimum revision được thực thi khi caller vừa ghi.
- [ ] Không dùng cached permission allow, checkout price/stock hoặc coordination state để quyết định khi source không thể xác minh.
- [ ] Redis/source errors không bị chuyển thành `Optional.empty()`/404/negative cache giả.
- [ ] Eviction failures, stale repopulation và multi-pod L1 lag có cơ chế version/epoch/repair.

### 20.4. Phục hồi Redis và cache capacity

- [ ] Redis healthy probes không bị coi là toàn bộ keyspace đã warm.
- [ ] Half-open breaker có probe limit và jitter để nhiều pods không reconnect đồng loạt.
- [ ] Prewarm có điều phối, source budget và ưu tiên hot keys; không chạy full warmup ở mỗi pod.
- [ ] Source limiter vẫn bật trong giai đoạn Redis cold cache, chỉ giảm giới hạn incident khi source ổn định.
- [ ] TTL jitter/refresh pacing giảm stampede ở chu kỳ tiếp theo mà không vượt freshness hard limit.
- [ ] Không replay source snapshots cũ vào Redis sau recovery khi revision/epoch đã đổi.
- [ ] Có hard TTL/reconciliation cho Caffeine L1 ở pod từng mất invalidation event.
- [ ] Có memory/eviction capacity cho Redis/Caffeine trong thời gian nhiều generations cùng tồn tại.
- [ ] Phân loại Redis derived cache và Redis state coordination (lock/idempotency/quota) trước khi lập kế hoạch rebuild.

### 20.5. Spring, kiểm thử và giám sát

- [ ] `CacheErrorHandler` có policy theo cache name/operation; không nuốt mọi GET/PUT/EVICT/CLEAR vô điều kiện.
- [ ] `@Cacheable(sync=true)` được test theo provider/version thật, không mặc định fail-open sẽ gọi source như non-sync.
- [ ] Source bulkhead và rate limits được đặt trong loader path của mọi request, không chỉ controller happy path.
- [ ] Test qua Spring proxy/ApplicationContext thay vì tự gọi bean `new` rồi nghĩ AOP đã chạy.
- [ ] Test Redis timeout, hard outage, cold recovery, DB timeout và nguồn có replay/retries.
- [ ] Test hot-key và wide-key storm, queue capacity, permit release và source cancellation.
- [ ] Test đa pod/HPA với global budget, limiter dependency failure và tenant fairness.
- [ ] Test stale max age/min revision, missing vs unavailable, permission revocation và transaction correctness.
- [ ] Đo API p95/p99, Redis error/hit/miss, source QPS/concurrency, admission rejects, retries và stale violations.
- [ ] Metrics/logs dùng labels hữu hạn, không ghi PII, secrets hoặc raw cache keys.
- [ ] Runbook có owner, thresholds, rollout/rollback, chế độ degraded và điều kiện phục hồi chính xác.

### 20.6. Bốn câu hỏi trước khi đưa fallback vào production

1. **Nếu Redis biến mất ngay bây giờ, tối đa bao nhiêu lượt đọc sẽ tới DB?** Con số đó đã tính đủ pods, retries, refresh và query cost chưa?
2. **Khi hết source budget, hệ thống sẽ làm gì?** Có thể trả stale có giới hạn, bỏ recommendations, hay phải trả 503/fail closed? Có câu trả lời riêng cho từng nghiệp vụ không?
3. **Khi Redis kết nối lại nhưng rỗng, điều gì ngăn làn sóng miss thứ hai?** Admission, paced warmup, TTL jitter và global quotas đã sẵn sàng chưa?
4. **Làm sao chứng minh vừa giữ nguồn sống vừa trả đúng dữ liệu?** Có metrics về source QPS, p99, stale age/revision, security decisions và test lỗi thực tế không?

### 20.7. Bản tóm tắt quyết định

~~~text
Redis healthy + cache hit hợp lệ
  -> Trả nhanh, không gọi nguồn.

Redis lỗi, last-known-good được phép và trong hard age
  -> Có thể trả degraded/stale có nhãn, không gọi nguồn.

Không có value hợp lệ và business cần đọc nguồn
  -> Admission (global/local rate + concurrency) trước.
     Được phép: loader đúng revision, deadline, limited retries.
     Bị chặn: từ chối/degrade nhanh, không queue vô hạn.

Source cũng lỗi
  -> Không tạo false NotFound hoặc stale authorization.
     Trả stale chỉ nếu contract cho phép; nếu không fail closed.

Redis vừa phục hồi nhưng cold
  -> Giữ source budget, warm từng bước, theo dõi miss storm.

Hệ thống trở về bình thường
  -> Xác minh nguồn QPS, cache freshness và L1/L2/HTTP hội tụ.
~~~

**Ghi nhớ:** Một cache có thể khiến hệ thống nhanh hơn nhiều lần nhưng cũng che giấu năng lực giới hạn của database. Khi cache ngừng hoạt động, **fail-open không giới hạn là đường ngắn nhất từ lỗi Redis sang lỗi toàn hệ thống**. Hãy đo và giữ ngân sách nguồn bằng deadline, rate limit, bulkhead, single-flight, load shedding và phục vụ stale **chỉ khi nghiệp vụ cho phép**. Ngay cả sau khi Redis phục hồi, vẫn cần bảo vệ nguồn trước cache cold và tránh stale fill. Một thiết kế DATA_CACHING đạt yêu cầu khi giảm độ trễ/tải nguồn mà **không đánh đổi tính đúng đắn, độ mới, dung lượng và khả năng hoạt động của các luồng nghiệp vụ quan trọng**.
