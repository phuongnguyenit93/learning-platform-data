# Giới hạn tốc độ và số yêu cầu đồng thời tới nguồn

## Mục tiêu học tập

Trong chương **Chống dồn tải** của module **DATA_CACHING**, bài học này hướng dẫn thiết kế các giới hạn để bảo vệ database, search engine hoặc API nguồn trước **cache stampede**, cache miss hàng loạt và các đợt làm mới dữ liệu đồng thời.

Sau bài học, bạn có thể:

- Phân biệt **giới hạn tốc độ** (*rate limiting*, số lượt cho phép trong một khoảng thời gian) với **giới hạn đồng thời** (*concurrency limiting*, số phép gọi đang chạy).
- Hiểu vì sao TTL, eviction, sự kiện invalidation và hot key có thể làm tải tới nguồn tăng đột biến, dù ứng dụng dùng cache.
- Kết hợp **single-flight**, token bucket, semaphore/bulkhead, hàng chờ có giới hạn, timeout và backpressure đúng thứ tự.
- Lựa chọn hạn mức theo **dịch vụ nguồn, tenant, endpoint, loại tải và phạm vi instance/cluster**.
- Tính sơ bộ từ **Little's Law**, tốc độ yêu cầu và thời gian phục vụ; nhận diện khi queue chỉ trì hoãn quá tải.
- Triển khai ví dụ minh họa với **Java, Caffeine, Redis và Spring Cache**, đồng thời hiểu giới hạn của local và distributed coordination.
- Đo duplicate loads, origin QPS, in-flight requests, thời gian chờ, phản hồi quá tải, p95/p99 và tính đúng đắn của dữ liệu sau fallback.

## 1. Cache stampede vẫn có thể xảy ra khi đã triển khai cache

Giả sử `product:SKU-123` là một hot key được đọc **500 lần/giây**. Khi key còn hiệu lực, hầu hết request là cache hit. Nhưng đúng lúc TTL hết hạn, có 200 request đến trước khi lần tải đầu tiên hoàn tất.

Nếu mỗi request đều chạy quy trình:

```text
cache.get(key)
  -> MISS
  -> database.load(key)
  -> cache.put(key, result)
```

thì database có thể nhận **nhiều phép truy vấn giống nhau cho cùng key**. Nếu hàng nghìn key cùng hết TTL hoặc một đợt invalidation làm lạnh cả nhóm query, vấn đề còn lớn hơn: nhiều key độc lập cùng gây tải mới.

```mermaid
flowchart TD
    A[Nhiều client request] --> B{Cache hit hợp lệ?}
    B -->|Có| C[Trả nhanh từ cache]
    B -->|Không| D[Miss hoặc refresh cần nguồn]
    D --> E{Không có giới hạn?}
    E -->|Có| F[Nhiều lượt gọi nguồn đồng thời]
    F --> G[Nguồn bị nghẽn, timeout, retry]
    G --> H[Càng nhiều request chờ, thêm áp lực]
    E -->|Không| I[Single-flight + rate/concurrency limits]
    I --> J[Chỉ số lượt nạp trong ngân sách]
    J --> K[Nguồn ổn định hơn]
```

Một câu hỏi quan trọng: **đơn vị nào cần giới hạn?** Trong bài này, đối tượng chính là **phép gọi nguồn được khởi tạo do cache miss hoặc refresh**, không phải mọi lần đọc cache. Nếu limiter nằm trước bước kiểm tra hit, request vốn được đáp ứng trong RAM cũng bị chặn, làm mất ý nghĩa của cache.

## 2. Rate limit và concurrency limit giải quyết hai chiều khác nhau

| Tiêu chí | Rate limiting | Concurrency limiting |
| --- | --- | --- |
| Khái niệm | Giới hạn số lượt được **khởi tạo** theo thời gian | Giới hạn số lượt **đang thực thi** cùng lúc |
| Đơn vị thường dùng | Lượt/giây, token/giây | Số in-flight calls, số permit |
| Ví dụ | Tối đa 300 lượt nạp nguồn/giây | Tối đa 24 lượt nạp đang chạy |
| Vấn đề xử lý | Bùng nổ số lượt bắt đầu, vượt quota/QPS nguồn | Quá nhiều connection, request chờ, bộ nhớ và CPU |
| Hành vi khi vượt | Chờ token có deadline hoặc từ chối/fallback | Chờ permit có deadline hoặc từ chối/fallback |
| Điều không bảo đảm | Số phép gọi đồng thời thấp nếu nguồn chậm | QPS luôn thấp nếu mỗi phép gọi cực nhanh |

### 2.1. Chỉ giới hạn rate có đủ không?

Không. Giả sử limiter cho phép 100 lượt/giây, nhưng database mất **3 giây** cho mỗi lượt do một sự cố. Trong trạng thái tương đối ổn định, có thể có khoảng:

```text
In-flight ≈ 100 lượt/giây × 3 giây = 300 lượt
```

300 lượt đang chạy có thể vượt số connection hoặc khả năng chấp nhận của nguồn, mặc dù rate chỉ 100 lượt/giây.

### 2.2. Chỉ giới hạn concurrency có đủ không?

Cũng không nhất thiết. Nếu nguồn trả mỗi truy vấn trong 2 ms, 20 permit có thể lần lượt được dùng rất nhanh:

```text
Throughput lý tưởng ≈ 20 / 0,002 = 10.000 lượt/giây
```

Một API nguồn có quota 500 lượt/giây vẫn có thể bị vượt quota. Cần rate budget nếu giới hạn nguồn được tính theo số request trong một khoảng thời gian.

**Quy tắc:** nhiều hệ thống cần **cả rate limit và concurrency limit**, đi cùng timeout và giới hạn hàng chờ.

## 3. Một mô hình định lượng để chọn ngân sách ban đầu

Ký hiệu:

- `λ`: số **lượt gọi nguồn thực sự được khởi tạo** mỗi giây.
- `W`: thời gian trung bình một lần gọi nguồn, tính bằng giây.
- `L`: số phép gọi nguồn đang chạy trung bình, trong hệ ổn định.

Theo **Little's Law**, trong điều kiện phù hợp:

```text
L = λ × W
```

Ví dụ có `λ = 600 lượt/giây` và `W = 0,08 giây`:

```text
L ≈ 600 × 0,08 = 48 lượt đang chạy trung bình
```

Nếu ngân sách kết nối hoặc xử lý nguồn chỉ cho phép **24 lượt đồng thời**, ta không thể duy trì 600 lượt/giây với `W` vẫn là 80 ms và chỉ 24 permit. Công suất lý tưởng ở giả định này khoảng:

```text
μ ≈ concurrency / serviceTime = 24 / 0,08 = 300 lượt/giây
```

Nếu tiếp nhận 600 lượt/giây nhưng hoàn tất 300 lượt/giây, backlog có xu hướng tăng khoảng `300 lượt/giây` khi không có chính sách từ chối hoặc giảm tải.

**Giới hạn của phép tính:** đây là ước lượng dưới các giả định đơn giản, không phải cam kết throughput. Khi tải tăng, `W`, retry, phân bố latency, timeout và saturation của DB thường thay đổi. Hãy đo **p95/p99 và dấu hiệu quá tải** thay vì chỉ dùng latency trung bình.

### 3.1. Chọn nguồn ngân sách

Hạn mức có thể đến từ:

- Tài liệu quota của API nguồn hoặc SLA với chủ sở hữu dịch vụ.
- Giới hạn connection pool/database, CPU/I/O, query complexity và lock contention.
- Khả năng phục vụ còn lại khi workload khác đang dùng chung nguồn.
- Mức p95/p99 tối đa cho phép và tốc độ hồi phục sau outage.
- Số instance ứng dụng có thể đồng thời phát request.

Nếu nguồn chịu được tối đa 400 read/giây nhưng hệ thống khác dùng 100 read/giây, **không nên cấp hết 400 read/giây cho cache refresh**. Cần ngân sách riêng có headroom, đồng thời tiếp tục điều chỉnh bằng quan sát thực tế.

## 4. Đặt limiter đúng vị trí trong đường đọc cache

Một pipeline được thiết kế có chủ đích:

```mermaid
flowchart TD
    A[Request đọc dữ liệu] --> B[Kiểm tra quyền, chuẩn hóa cache key]
    B --> C{Cache hit và còn hợp lệ?}
    C -->|Có| D[Trả từ cache]
    C -->|Không| E[Đăng ký single-flight theo key]
    E --> F{Đã có loader đang chạy?}
    F -->|Có| G[Chờ kết quả chung trong deadline]
    F -->|Không| H[Loader leader]
    H --> I{Lấy concurrency permit?}
    I -->|Không| J[Fallback/từ chối theo chính sách]
    I -->|Có| K{Có rate token?}
    K -->|Không| L[Nhả permit rồi fallback/từ chối]
    K -->|Có| M[Gọi nguồn với timeout]
    M --> N{Kết quả hợp lệ?}
    N -->|Có| O[Ghi cache theo version/TTL]
    N -->|Không| P[Phân loại lỗi, không cache như FOUND]
    O --> Q[Nhả permit, hoàn tất future]
    P --> Q
    Q --> R[Leader và waiter nhận kết quả]
```

Luồng này minh họa **thứ tự không chờ** khi lấy token: lấy permit rồi thử lấy token ngay; nếu không có token, trả permit lập tức. Một hệ thống khác có thể đặt token trước permit. Điều bắt buộc là **không giữ permit trong khi xếp hàng chờ token lâu**, không leak permit khi lỗi, và chỉ đếm **lượt thực sự chuẩn bị gọi nguồn** theo hợp đồng.

### 4.1. Tại sao single-flight nên đứng trước limiter?

Với 200 request cùng miss một key:

- Không single-flight: limiter có thể thấy 200 yêu cầu tải dù chỉ cần một query.
- Có single-flight: một leader thực hiện query; 199 waiter dùng chung kết quả.

Limiter chỉ phải cân nhắc **một phép nạp nguồn**, và ta tránh dùng hết ngân sách vì các request trùng nhau.

Tuy nhiên, một single-flight local chỉ gộp trong phạm vi JVM/cache object tương ứng; nếu có 8 pod, cùng key có thể còn đến 8 phép nạp (hoặc nhiều hơn tùy đường đọc). Cần tính ngân sách ở phạm vi triển khai thực tế.

### 4.2. Một API có nhiều thao tác nguồn

Nếu loader thực hiện **ba database queries**, một rate token cho cả loader có thể không phản ánh đúng quota **theo query**. Cần chọn rõ:

- **Một token cho logical load:** hợp lý nếu nguồn quota theo load/transaction đã gộp.
- **Một token cho từng RPC/query:** hợp lý nếu nguồn quota mỗi operation.
- **Weighted token:** load đắt tốn nhiều token hơn theo cost estimate đáng tin.

Không tự kết luận “200 token/giây = 200 database query/giây” khi mỗi token kích hoạt nhiều query.

## 5. Token bucket: giới hạn tốc độ nhưng cho phép burst có kiểm soát

**Token bucket** giữ một số token tối đa `B` và bổ sung với tốc độ `r` token/giây.

- Một lượt gọi nguồn cần `k` token.
- Nếu đủ token, phép gọi được cho qua và trừ token.
- Nếu không đủ, hệ thống chờ có giới hạn hoặc từ chối.
- Khi không có request, token tích lại **tối đa B**, tạo khả năng hấp thụ burst ngắn.

Ví dụ:

```text
capacity = 100 tokens
refill   = 40 tokens/giây
cost     = 1 token/lượt nguồn

Sau thời gian nhàn rỗi: 100 token
Burst 80 lượt:       còn 20 token
Nếu đột ngột thêm 50 lượt:
    20 lượt có thể qua ngay
    30 lượt phải chờ/từ chối tùy chính sách
```

**Token bucket cho phép burst**, vì vậy tốc độ tại một thời điểm rất ngắn có thể vượt `r` trong khi vẫn tuân thủ ngân sách trung hạn. Nếu hợp đồng nguồn cấm vượt một ngưỡng trong **mọi cửa sổ rất ngắn**, phải chọn thuật toán/cấu hình tương thích hơn; token bucket không tự chứng minh tuân thủ mọi quota sliding window.

### 5.1. So sánh các thuật toán rate limit

| Cách | Đặc trưng | Giới hạn cần biết |
| --- | --- | --- |
| **Fixed window counter** | Đếm request trong một cửa sổ thời gian cố định | Có thể xuất hiện burst gấp đôi quanh ranh giới hai cửa sổ |
| **Sliding window** | Đánh giá lượt trong cửa sổ trượt | Có thêm bộ nhớ/tính toán, tùy cách xấp xỉ |
| **Token bucket** | Cho burst có capacity và bù token theo thời gian | Burst có thể quá lớn nếu đặt `B` sai |
| **Leaky bucket / paced scheduling** | Làm đều tốc độ xuất request | Có thể tăng thời gian chờ; cần bounded queue |
| **Adaptive limit** | Điều chỉnh dựa trên latency/errors/saturation | Cần thuật toán ổn định, tránh dao động khi hệ thống lỗi |

Ở giai đoạn đầu, token bucket và một số permit giới hạn đồng thời thường dễ triển khai, nhưng cần thử tải thực tế để xác định tham số.

## 6. Semaphore/bulkhead: giới hạn số phép gọi đang thực hiện

**Semaphore** quản lý `C` permit. Mỗi phép gọi nguồn phải lấy permit trước khi bắt đầu và **trả permit trong `finally`** khi phép gọi kết thúc hoặc thất bại.

```text
C = 3

Call A: lấy 1 permit -> đang chạy
Call B: lấy 1 permit -> đang chạy
Call C: lấy 1 permit -> đang chạy
Call D: không có permit -> chờ ngắn / từ chối / fallback
```

Bulkhead là nguyên tắc **cô lập ngân sách**: nguồn quan trọng này không được dùng hết worker/connection và gây nghẽn mọi nguồn khác.

### 6.1. Phạm vi permit

Có thể giới hạn:

- Theo **source service**: toàn bộ request đi tới pricing API.
- Theo **query class**: truy vấn tìm kiếm nặng so với tìm chi tiết bằng ID.
- Theo **tenant**: tránh một tenant dùng hết tài nguyên chung.
- Theo **priority**: request tương tác người dùng so với cache prewarm.
- Theo **instance**: mỗi pod có một semaphore; cần quy đổi ra tổng cluster.

Một semaphore global cho tất cả các dependency có thể tạo **head-of-line blocking**: search API chậm chiếm permit, khiến database catalog khỏe cũng không được gọi. Nên tách ngân sách theo nguồn hoặc nhóm truy vấn khi các đặc tính khác biệt rõ.

### 6.2. Chờ permit hay từ chối?

| Cách | Hợp khi nào | Rủi ro |
| --- | --- | --- |
| `tryAcquire()` không chờ | API tương tác có deadline ngắn, có fallback rõ | Tăng tỷ lệ từ chối trong burst |
| `tryAcquire(timeout)` | Có thể chờ một chút để giảm thất bại | Tăng p95/p99, phải quản lý deadline |
| Queue có giới hạn | Tác vụ nền/refresh có thể xếp hàng | Queue quá dài dẫn đến data stale, tốn RAM |
| Chờ vô hạn | Hiếm khi phù hợp cho request/refresh production | Treo request, tăng socket/heap, tăng thời gian phục hồi |

Một semaphore 32 permit chỉ bảo vệ **32 thao tác đồng thời của chính semaphore đó**. Nếu chạy 10 pod, mỗi pod có semaphore 32, tổng mức đồng thời lý thuyết có thể đạt **320**, chưa kể các hệ thống khác cùng gọi nguồn.

## 7. Giới hạn hàng chờ và backpressure

Limiter không thể biến một nguồn có năng lực 300 lượt/giây thành nguồn xử lý 600 lượt/giây bằng cách **đẩy mọi việc vào queue**.

Với tốc độ vào `λ`, tốc độ phục vụ `μ` và backlog `B`:

```text
Nếu λ > μ trong thời gian dài:
  B(t + Δt) ≈ B(t) + (λ - μ) × Δt

Ví dụ:
  λ = 600 lượt/giây
  μ = 300 lượt/giây
  Sau 60 giây: backlog tăng khoảng 18.000 lượt
```

18.000 yêu cầu chờ có thể tiêu tốn memory, làm mất deadline và gây **thundering herd** khi nguồn hồi phục.

### 7.1. Chính sách overload cần được thiết kế trước

Một số lựa chọn:

1. **Trả stale có giới hạn** (*stale-while-revalidate*) khi domain cho phép và entry chưa vượt hard freshness limit.
2. **Từ chối có kiểm soát**: `429 Too Many Requests` khi vượt quota của client/tenant; `503 Service Unavailable` khi tầng nguồn quá tải hoặc không phục vụ được, theo hợp đồng API.
3. **Thông báo retry** bằng `Retry-After` khi thích hợp; client phải tuân thủ backoff/jitter.
4. **Hạ ưu tiên prewarm/background refresh** trước request tương tác quan trọng.
5. **Bounded queue** cho tác vụ nền, có giới hạn số entry/byte và tuổi tối đa.
6. **Rate limit upstream** để giảm các request cùng hot key khi nguồn đang suy giảm.
7. **Circuit breaker** khi lỗi/timeout nguồn tăng mạnh để tránh tiếp tục thử không có ích.

**Không mặc định có stale là được phục vụ stale.** Trạng thái quyền, quyết định tồn kho, thanh toán và các phép tính cần đúng ngay có thể phải fail closed hoặc kiểm tra nguồn.

### 7.2. Timeout và retry không được làm bùng tải

Mỗi lượt retry là **một lần sử dụng ngân sách nguồn mới** nếu thực sự gọi lại. Phải áp dụng cùng rate/concurrency limit cho retry, cộng với:

- Tổng deadline của request từ đầu tới cuối.
- Số lần retry tối đa, chỉ thử lại lỗi tạm thời phù hợp.
- Exponential backoff có jitter để tránh mọi request retry cùng lúc.
- Idempotency key cho thao tác ghi nếu có rủi ro áp dụng trùng.
- Không retry vô hạn khi limiter từ chối: đó chỉ biến overload thành hàng chờ vô hình.

## 8. Ví dụ Java: bộ lọc tốc độ và số lượt gọi đồng thời

Một cách minh họa dùng **Caffeine** làm cache gần ứng dụng, **token bucket trong JVM** và **Semaphore** làm bulkhead. Đây là code học thuật: `Product`, `ProductRepository` và `OriginBusyException` là kiểu nghiệp vụ giả định; cần bổ sung dependency, mapping HTTP, metrics và cấu hình timeout trong dự án thật.

### 8.1. Token bucket tối giản trong JVM

```java
public final class LocalTokenBucket {
    private final double refillPerSecond;
    private final double capacity;
    private double tokens;
    private long lastNanos;

    public LocalTokenBucket(double refillPerSecond, double capacity) {
        if (!(refillPerSecond > 0.0) || !(capacity >= 1.0)
                || !Double.isFinite(refillPerSecond)
                || !Double.isFinite(capacity)) {
            throw new IllegalArgumentException("invalid rate/burst");
        }
        this.refillPerSecond = refillPerSecond;
        this.capacity = capacity;
        this.tokens = capacity;
        this.lastNanos = System.nanoTime();
    }

    public synchronized boolean tryConsumeOne() {
        long now = System.nanoTime();
        double elapsedSec = Math.max(0.0,
                (now - lastNanos) / 1_000_000_000.0);
        tokens = Math.min(capacity, tokens + elapsedSec * refillPerSecond);
        lastNanos = now;

        if (tokens < 1.0) {
            return false;
        }
        tokens -= 1.0;
        return true;
    }
}
```

`synchronized` ở đây chỉ bao bọc thao tác cập nhật token **rất ngắn trong RAM**, không bọc một database call. `System.nanoTime()` được dùng để đo khoảng thời gian trong tiến trình, tránh phụ thuộc giờ tường; code vẫn cần kiểm thử khi thời gian chạy rất dài hoặc quan hệ số học bị giới hạn.

Token bucket trong JVM có ngân sách **theo instance**. Mười pod cùng cấu hình 200 token/giây có thể cùng cho tới khoảng **2.000 lượt/giây** trong điều kiện tương ứng, không phải quota cluster 200.

### 8.2. Caffeine loader chỉ gọi nguồn sau khi qua hai giới hạn

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.Semaphore;

public final class ProtectedProductLookup {
    private final Cache<String, Product> cache = Caffeine.newBuilder()
            .maximumSize(20_000)
            .expireAfterWrite(Duration.ofMinutes(2))
            .recordStats()
            .build();

    private final LocalTokenBucket rate = new LocalTokenBucket(200.0, 80.0);
    private final Semaphore sourceSlots = new Semaphore(24);
    private final ProductRepository repository;

    public ProtectedProductLookup(ProductRepository repository) {
        this.repository = repository;
    }

    public Product find(String canonicalKey) {
        // Caffeine nạp theo key nếu entry chưa có.
        return cache.get(canonicalKey, key -> loadWithLimits(key));
    }

    private Product loadWithLimits(String key) {
        if (!sourceSlots.tryAcquire()) {
            throw new OriginBusyException("source concurrency budget exhausted");
        }

        try {
            if (!rate.tryConsumeOne()) {
                throw new OriginBusyException("source rate budget exhausted");
            }

            // Repository phải có timeout, deadline và nguồn dữ liệu rõ ràng.
            return repository.loadByCanonicalKey(key);
        } finally {
            sourceSlots.release();
        }
    }
}
```

Giải thích:

- **Cache hit** không gọi `loadWithLimits` nên không tiêu token/permit.
- Caffeine `Cache.get(key, mappingFunction)` phối hợp phép nạp cùng key trong **cùng cache object/JVM**; các key khác có thể nạp song song trong giới hạn permit.
- Không có permit → trả lỗi quá tải; **không chờ vô hạn**. Điều này giữ hàng chờ ở mức ứng dụng/API, nhưng cần chính sách phản hồi phù hợp.
- Không có token → nhả permit qua `finally`. Trong ví dụ, hai giới hạn đều phải thỏa trước khi gọi nguồn.
- Nếu `repository.load...` trả `null`, Caffeine **không lưu null**, nên những đợt gọi sau vẫn có thể miss; negative caching cần một kiểu kết quả không null và TTL riêng khi nghiệp vụ cho phép.
- Một `tryAcquire` có thể thất bại trong lúc một call khác vừa trả permit; điều đó là bình thường với chiến lược từ chối nhanh.
- Không có cơ chế bảo đảm dữ liệu vừa nạp vẫn mới khi nguồn thay đổi trong lúc loader chạy; cần invalidation/version/generation tùy hợp đồng.

**Giới hạn concurrency không thay thế chính sách executor.** Một client database tự mở thêm task/future sau khi method trả về có thể khiến permit được trả **trước khi I/O thực sự kết thúc**. Khi đó phải gắn vòng đời permit với **completion của tác vụ nguồn**, kể cả timeout/hủy. Không đơn giản dùng `finally` quanh thao tác chỉ khởi tạo lời gọi bất đồng bộ.

### 8.3. Vì sao không đặt limiter trong mọi request API?

Nếu một cache có hit ratio 99%, 10.000 request/giây tương đương khoảng 100 cache miss/giây trong mô hình đơn giản. Giới hạn mọi API request ở 200/giây sẽ **chặn cả hàng nghìn cache hit rẻ**.

Nếu mục tiêu còn là bảo vệ API trước DDoS hoặc chống một client gửi request quá mức, có thể có **rate limit phía trước API** riêng. Nhưng đó là một ngân sách khác với **rate limit tới nguồn khi cache miss**; đừng trộn chỉ số và hành vi.

## 9. Một lưu ý: single-flight có thể tạo hàng đợi ngầm

Một loader theo key đang chậm có thể khiến hàng nghìn request chờ cùng một future hoặc lock nội bộ.

```text
Hot key K miss
    1 leader gọi database (đang chậm 3 giây)
    5.000 waiter chờ kết quả
```

Database chỉ thấy một lần load, nhưng ứng dụng vẫn giữ 5.000 request, có thể tiêu tốn thread/heap/socket và làm p99 tăng. Vì vậy cần thêm:

- **Số waiter tối đa** theo key hoặc request group.
- **Deadline** của request/waiter.
- Giới hạn tổng request đang chờ hoặc pre-admission tại gateway khi cần.
- Đường trả lỗi/stale phù hợp sau khi deadline vượt.
- Quy tắc cancellation: một waiter timeout **không nên tự hủy tác vụ chung** nếu các waiter khác vẫn cần, trừ khi hợp đồng xác định như vậy.

**Single-flight là kỹ thuật giảm nạp trùng, không phải giới hạn concurrency của toàn request pipeline.**

## 10. Phân bổ rate và concurrency trong hệ thống nhiều instance

Ví dụ hạ tầng:

```text
               Load balancer
             /      |       \
          Pod A    Pod B    Pod C
             \      |       /
              Redis L2 cache
                    |
                Product DB
```

Nếu mỗi pod có:

```text
originSlots = 24
originRate  = 200 lượt/giây
```

thì tổng ngân sách lý thuyết khi cả ba pod cùng hoạt động có thể là:

```text
Concurrent loads ≈ 3 × 24 = 72
Origin starts/s   ≈ 3 × 200 = 600
```

Đây là **trần kết hợp đơn giản**, trước khi tính cache hit, single-flight, Redis L2 và mức tải thực. Khi autoscale từ 3 lên 9 pod, nếu không đổi hạn mức mỗi pod, tổng ngân sách có thể tăng **gấp ba**.

### 10.1. Các cách phân bổ ngân sách

| Thiết kế | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Chia quota đều `global/N` cho mỗi pod | Đơn giản, không cần coordinator mỗi request | Scale động/N thay đổi; pod nhàn rỗi giữ ngân sách không sử dụng |
| Shared distributed rate limiter | Có thể thực thi quota toàn nhóm | Thêm network/dependency; Redis/broker outage ảnh hưởng admission |
| Gateway/edge giới hạn request | Giảm tải đầu vào từ client | Không thấy mọi cache miss/refresh nội bộ |
| Queue tập trung cho refresh | Kiểm soát worker và tốc độ gọi nguồn | Thêm độ trễ và backlog; cần durable queue nếu có cam kết |
| Adaptive limits theo pod + global cap | Linh hoạt theo saturation | Phức tạp, phải chống dao động và overshoot |

Nếu một API nguồn cung cấp **hard quota** cho toàn bộ cluster, một limiter cục bộ có thể không đủ. Ngược lại, nếu nguồn chỉ bị nghẽn theo **connection pool riêng mỗi pod**, một distributed rate limit không thay được semaphore cục bộ.

### 10.2. Fairness giữa tenant, endpoint và ưu tiên

Một tenant có thể làm lạnh hàng triệu key, chiếm hết ngân sách làm người dùng của tenant khác chờ. Có thể thiết kế:

- **Global budget:** không vượt khả năng nguồn.
- **Per-tenant budget:** một tenant không dùng hết tài nguyên chung.
- **Per-endpoint/query-class budget:** truy vấn tìm kiếm nặng không đẩy tất cả read-by-id.
- **Background budget:** prewarm/refresh sử dụng phần còn lại, ưu tiên thấp hơn request tương tác.

Một request có thể phải qua **nhiều tầng hạn mức**. Để tránh deadlock/giữ permit lâu, cần một thứ tự lấy tài nguyên nhất quán và trả lại ngay nếu bước sau thất bại. Đặc biệt, **rate token đã tiêu thụ** thường không hoàn lại dễ dàng sau khi tác vụ lỗi: semantics phải nêu rõ token đếm *attempt* hay *successful call*.

## 11. Redis: giới hạn tốc độ chia sẻ giữa nhiều instance

Redis có thể lưu trạng thái limiter theo scope, ví dụ:

```text
origin-rate:{catalog-prod}:tenant-42:pricing-read
origin-rate:{catalog-prod}:global-read
```

Để có quyết định admission nhất quán, một script Lua có thể kiểm tra và cập nhật **trạng thái của một bucket key** nguyên tử tại Redis. Mã minh họa token bucket với thời gian của Redis server:

```lua
-- KEYS[1]: bucket state key
-- ARGV[1]: capacity (>= 1)
-- ARGV[2]: refill tokens per second (> 0)
-- ARGV[3]: cost of this attempt (> 0)
-- ARGV[4]: state TTL in milliseconds (> 0)

local capacity = tonumber(ARGV[1])
local rate = tonumber(ARGV[2])
local cost = tonumber(ARGV[3])
local ttlMs = tonumber(ARGV[4])

if not capacity or not rate or not cost or not ttlMs
   or capacity < 1 or rate <= 0 or cost <= 0
   or cost > capacity or ttlMs <= 0 then
    return redis.error_reply("invalid bucket arguments")
end

local t = redis.call("TIME")
local nowMs = tonumber(t[1]) * 1000
    + math.floor(tonumber(t[2]) / 1000)

local state = redis.call("HMGET", KEYS[1], "tokens", "tsMs")
local tokens = tonumber(state[1]) or capacity
local previous = tonumber(state[2]) or nowMs
local elapsedMs = math.max(0, nowMs - previous)

tokens = math.min(capacity, tokens + elapsedMs * rate / 1000)

local allowed = 0
local retryMs = 0
if tokens >= cost then
    tokens = tokens - cost
    allowed = 1
else
    retryMs = math.ceil((cost - tokens) * 1000 / rate)
end

redis.call("HSET", KEYS[1], "tokens", tostring(tokens),
                         "tsMs", tostring(nowMs))
redis.call("PEXPIRE", KEYS[1], ttlMs)
return {allowed, retryMs}
```

### 11.1. Điều script minh họa và không bảo đảm

- Với một bucket key trên Redis, phép đọc/thay đổi trạng thái diễn ra nguyên tử trong phạm vi server/slot.
- Sử dụng `TIME` phía Redis giảm sai lệch giữa đồng hồ các pod; vẫn cần kiểm tra độ chính xác, failover, giới hạn số học và cơ chế clock của hạ tầng.
- `capacity` giới hạn burst; `rate` là tốc độ bù token. `retryMs` là ước lượng thời gian thiếu token khi không có request khác.
- TTL của trạng thái limiter phải đủ dài so với thời gian nạp đầy bucket và chính sách idle; nếu key hết TTL, request sau coi như bucket **đầy trở lại**.
- Script này là **một bucket**. Nếu cùng request phải tuân thủ cả global quota và tenant quota, hai lần gọi độc lập không tạo một quyết định nguyên tử xuyên cả hai bucket. Có thể cần Lua multi-key **cùng hash slot** hoặc kiến trúc điều phối khác.
- Redis Cluster yêu cầu các key tham gia một script multi-key thuộc slot được hỗ trợ. Đừng đặt toàn bộ workload nóng vào một hash tag duy nhất mà không tính hot slot.
- Rate limiting là admission control, không bảo đảm sau khi được cấp token thì source call sẽ thành công; timeout và lỗi không hoàn token theo mặc định.
- Khi Redis không khả dụng, phải có **fail-open/fail-closed policy** được quyết định trước. Với hard quota hoặc nguy cơ sập nguồn, tiếp tục cho mọi lượt qua có thể nguy hiểm.

Cần thử nghiệm và kiểm tra tính tương thích với phiên bản Redis, chính sách persistence/failover, replay script và quy mô key trong môi trường dự kiến; đây không phải cấu hình production hoàn chỉnh.

### 11.2. Redis rate limit không tự bảo vệ số in-flight

Redis biết đã cho phép bao nhiêu **lượt bắt đầu**, nhưng một database call có thể kéo dài lâu sau khi token bị trừ. Cần semaphore cục bộ và/hoặc cơ chế distributed concurrency permit phù hợp.

Một distributed concurrency semaphore cần tính tới **lease expiration, worker crash, thu hồi permit, owner token và fencing**. Một counter `INCR` khi bắt đầu rồi `DECR` khi kết thúc không tự an toàn: crash có thể làm rò permit; TTL của counter có thể reset sai khi vẫn còn tác vụ đang chạy.

Nhiều ứng dụng chọn **global rate limiter + concurrency local theo pod với trần tổng được tính toán** thay vì xây distributed semaphore phức tạp, miễn là đáp ứng được ngân sách nguồn và yêu cầu vận hành.

## 12. Caffeine: cache hit, loader synchronization và giới hạn nguồn

Caffeine có thể hỗ trợ **gộp nạp cùng key trong cache object** qua `Cache.get(key, mappingFunction)`, giảm duplicate loads nội bộ. Nhưng:

- Nó không tự quản lý **hard origin QPS budget** của toàn cluster.
- `maximumSize` và `expireAfterWrite` kiểm soát dung lượng/tuổi entry, **không giới hạn số database calls trên một giây**.
- Một hot key bị eviction có thể khiến loader bị gọi lại; cache capacity và eviction ảnh hưởng trực tiếp tải tới nguồn.
- Caffeine local trong nhiều pod không chia sẻ in-flight loader. Nếu dùng L2 Redis, cần đánh giá trình tự L1 miss → L2 miss → source để không gọi nguồn không cần thiết.

Ví dụ chi tiết:

```text
Client
  -> Caffeine L1 (HIT: return)
  -> Redis L2    (HIT: populate L1, return)
  -> single-flight loader / admission
  -> rate + concurrency budgets
  -> database
  -> populate L2, then L1 (theo version/TTL policy)
```

Nếu trong code thực tế dùng Caffeine `get` bọc toàn bộ đường nạp L2 và nguồn, thì việc gộp theo key tại JVM có thể diễn ra trước Redis. Nhưng phải tránh vô tình **tính một Redis lookup cache hit như một lượt origin database**; định nghĩa rõ bộ đếm và cấp limit cho từng dependency.

### 12.1. Negative caching và lỗi nguồn

Nếu key thực sự không tồn tại, một kết quả `NOT_FOUND` đã xác minh có thể dùng TTL riêng ngắn để ngăn penetration. Nhưng:

- Không lưu `TIMEOUT`, `RATE_LIMITED` hoặc `DATABASE_ERROR` như `NOT_FOUND`.
- Không giữ NOT_FOUND quá lâu nếu resource có thể sớm được tạo.
- Invalidation sau CREATE/RESTORE phải xử lý marker âm.
- Trong Caffeine, `null` không được lưu như value thông thường; cần marker/kiểu kết quả không null.

Nếu limiter từ chối loader, đừng cache giá trị “không tìm thấy” chỉ vì chưa đọc được nguồn. Phân biệt trạng thái **SOURCE_BUSY** với **NOT_FOUND** trong API và telemetry.

## 13. Spring Cache: đồng bộ loader không phải bulkhead nguồn

`@Cacheable(sync = true)` có thể yêu cầu CacheManager/provider phối hợp các phép tải đồng thời của cùng cache entry:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku",
    sync = true
)
public ProductDetail load(String tenantId, String sku) {
    return protectedRepository.load(tenantId, sku);
}
```

`protectedRepository` có thể là tầng triển khai **rate limit, concurrency permit, timeout và retry** ở nơi phát sinh origin RPC. Điểm cần hiểu:

- `sync=true` **không** tự đặt hạn mức QPS/connection của database.
- Nó phụ thuộc khả năng và phạm vi đồng bộ của provider; không coi là distributed single-flight trên mọi pod.
- Nếu cache name, key hoặc tenant scope sai, các request độc lập có thể chia sẻ nhầm entry hoặc cùng nạp không cần thiết.
- Các ràng buộc khi dùng `sync=true` trong Spring Cache cần kiểm tra theo phiên bản/configuration thực tế.
- Với cơ chế proxy thông thường, self-invocation `this.load(...)` có thể bỏ qua cache interceptor.
- `@CacheEvict` xử lý invalidation, không tự cập nhật source rate budget hoặc loại bỏ mọi race với loader.

Có thể đặt limiter ở repository/client gọi nguồn để bảo đảm **mọi caller**, không chỉ một method `@Cacheable`, đều dùng chung chính sách bảo vệ. Nhưng không áp global DB limit lên các operation không cùng quota một cách tùy tiện; phân loại theo dependency và chi phí.

## 14. Refresh, soft TTL và stale fallback có giới hạn

Để giảm burst do hard expiration, có thể tách:

- **Soft TTL:** thời điểm nên bắt đầu làm mới.
- **Hard TTL:** thời điểm không còn được phép phục vụ bản cũ theo hợp đồng.
- **Background refresh:** một worker làm mới theo key, có rate và concurrency budget riêng.

Ví dụ:

```text
Soft TTL: 4 phút
Hard TTL: 5 phút

0–4 phút:        trả cache hit bình thường
4–5 phút:        có thể trả stale và khởi động refresh có điều phối
Sau 5 phút:     không phục vụ stale nếu vượt hard freshness limit
```

Từ phút 4 tới 5, nhiều request có thể cùng kích hoạt refresh nếu không có single-flight. Hãy giới hạn refresh concurrency và rate **như mọi phép đọc nguồn khác**. Không cho background refresh chiếm hết permit khiến request bắt buộc đọc mới bị đói tài nguyên.

Một số domain không cho phép stale vì dữ liệu là điều kiện giao dịch hoặc quyền. Khi đó hard TTL có thể buộc chờ/đọc nguồn hoặc từ chối an toàn; **không vượt ranh giới độ mới để tăng hit ratio**.

### 14.1. TTL jitter giúp phân tán, không thay limit

Nếu 10.000 key được warm cùng lúc và có TTL 300 giây, chúng có thể hết hạn gần cùng mốc. Jitter trong khoảng `270–300 giây` có thể phân tán một phần tải nếu 300 giây là **giới hạn độ mới tối đa**.

Nhưng:

- Một hot key đơn lẻ vẫn có thể tạo stampede khi hết hạn.
- Đường invalidation theo sự kiện có thể xóa cả nhóm ngay lập tức, không phụ thuộc TTL.
- Jitter cộng thêm thời gian **vượt 300 giây** có thể vi phạm hard freshness limit nếu không được phép.
- Jitter không giới hạn origin QPS hoặc in-flight calls. Vẫn cần limiter/circuit breaker.

## 15. Không để background prewarm và refresh cạnh tranh thiếu công bằng

Một job prewarm có thể nạp 50.000 key lúc triển khai và làm hết token/permit của request người dùng. Nếu cả hai đi cùng budget mà không có ưu tiên, hệ thống có thể đạt tỷ lệ cache hit cao sau warm nhưng trải nghiệm người dùng trong lúc warm lại xấu.

Gợi ý phân chia:

```text
Nguồn catalog: 300 calls/s có thể dùng cho cache loaders

Interactive mandatory miss: ngân sách ưu tiên
Background refresh:       ngân sách thấp hơn
Bulk prewarm:              rate nhỏ, có thể tạm dừng khi nguồn tải cao
```

Đây là ví dụ chính sách; cần thống nhất tổng trần giữa các nhóm. Hệ thống có thể dùng queue ưu tiên, token riêng, quota tối đa hoặc reservation. Nếu cần fairness mạnh, tránh trường hợp một tenant/priority group liên tục giành mọi permit.

Tốt hơn hết, đặt **một budget toàn nguồn** và các giới hạn con tương thích, rồi kiểm thử khi có cache lạnh, deploy rolling, source outage và autoscaling.

## 16. Circuit breaker và overload response: không biến hạn mức thành lỗi dữ liệu

Limiter chỉ ra “hiện chưa có ngân sách gọi nguồn”, không chứng minh data không tồn tại.

| Tình huống | Hành vi có thể phù hợp | Cần tránh |
| --- | --- | --- |
| Cache hit hợp lệ | Trả trực tiếp | Vẫn tiêu origin token |
| Miss và chưa có permit | Trả 503 hoặc stale hợp lệ | Chờ vô hạn, retry nóng |
| Client vượt quota | Trả 429 theo hợp đồng | Cache lỗi như NOT_FOUND |
| DB timeout | Circuit breaker/backoff, fail-safe | Mọi waiter retry ngay cùng lúc |
| Refresh nền vượt budget | Hoãn/bỏ refresh, giữ giá trị trong hard TTL nếu được phép | Dùng hết capacity của lượt đọc quan trọng |
| L1 miss nhưng L2 hit | Trả L2, nạp L1 theo chính sách | Tính là nguồn DB miss nếu budget đang bảo vệ DB |
| Nguồn trả 404 thật | Negative cache có TTL riêng nếu phù hợp | Nhầm 404 xác thực với source overload |
| Source trả dữ liệu cũ sau update | Version/generation/invalidation | Coi cache load thành công là dữ liệu luôn mới |

Circuit breaker dựa trên lỗi/độ trễ nguồn nên có chính sách thử phục hồi (*half-open*) giới hạn số probe. Đừng để mọi request đồng loạt thử lại khi breaker mở lại.

### 16.1. Fail-open hay fail-closed khi limiter Redis lỗi?

- Nếu phải **bảo vệ một hard quota hoặc tránh làm sập database**, fail-closed hoặc fallback với hạn mức cục bộ rất bảo thủ có thể phù hợp.
- Nếu dịch vụ chỉ dùng limiter như tối ưu và nguồn còn headroom, một fallback cục bộ có giới hạn có thể giữ tính sẵn sàng.
- Nếu lỗi limiter xảy ra, **phải đo/cảnh báo**, không âm thầm cho qua vô hạn.
- Không nhầm lỗi rate limiter với lỗi xác thực/không tồn tại dữ liệu.

## 17. Quan sát hệ thống: metric phải đo đúng tầng

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| **Cache hit ratio L1/L2** | Đã tránh được bao nhiêu request nguồn? |
| **Logical misses / unique-key loads** | Miss có được single-flight thành ít lượt gọi nguồn? |
| **Duplicate load rate** | Bao nhiêu lần nguồn phải nạp cùng key trong một đợt? |
| **Origin calls started/s** | Tốc độ thực sự vào DB/API sau admission là bao nhiêu? |
| **Origin in-flight / permit utilization** | Có đạt concurrency cap và gây bão chờ? |
| **Rate denied / concurrency denied** | Phân biệt thiếu token với hết permit |
| **Limiter wait time p50/p95/p99** | Hạn mức làm tăng latency bao nhiêu? |
| **Origin latency p50/p95/p99 và timeout rate** | Nguồn đang chậm đi hay phục hồi? |
| **Pending waiters / queue depth / oldest age** | Có hàng đợi ngầm hoặc tác vụ nền bị kẹt? |
| **Fallback stale / rejected / 429 / 503** | UX và hành vi quá tải có đúng hợp đồng? |
| **Retry count, breaker open, half-open probes** | Có tạo retry storm hay probe quá nhiều? |
| **Cache expiration/invalidation/eviction** | Miss vì TTL, cập nhật hay thiếu RAM? |
| **Stale data violations** | Dữ liệu được trả có vi phạm hard freshness không? |
| **Per-tenant fairness** | Tenant nào đang chiếm quá nhiều budget? |
| **Memory and old-key count** | Cache và in-flight registry có gây áp lực bộ nhớ? |

Khi tổng hợp số lượt, cần phân biệt **request client**, **cache lookup**, **cache miss**, **leader load** và **origin RPC**. Chúng không cùng một đơn vị.

Không dùng từng cache key, user ID hoặc operation ID làm metric label trong hệ thống cardinality cao. Dùng nhóm domain/tenant tier/endpoint class; lưu ID chi tiết trong log/trace có sampling và kiểm soát quyền.

### 17.1. Ví dụ phân tích định lượng

Giả sử sau một lần invalidation nhóm:

- 1.200 client request/giây.
- 50% cache hit tại L1/L2.
- Còn 600 logical misses/giây.
- Single-flight giảm xuống 120 distinct loader attempts/giây.
- Origin limiter có ngân sách 150 lượt/giây và 20 in-flight calls.

Nếu source latency trung bình 80 ms, số in-flight kỳ vọng để phục vụ 120 lượt/giây khoảng:

```text
L ≈ λ × W = 120 × 0,08 = 9,6 calls
```

Tức ngân sách 20 in-flight có headroom theo **giả định nguồn chưa nghẽn**. Nhưng nếu latency tăng lên 250 ms, nhu cầu trung bình:

```text
L ≈ 120 × 0,25 = 30 calls
```

đã vượt 20 permit và sẽ có request bị chờ/từ chối. **Rate dưới 150 vẫn chưa đủ bảo vệ concurrency**. Cần quan sát hai chiều độc lập.

## 18. Ma trận kiểm thử và fault injection

| Trường hợp | Điều kiện PASS |
| --- | --- |
| Cache hit L1 hoặc L2 | Không dùng token/permit của origin DB nếu không cần gọi DB |
| 200 request miss cùng key | Chỉ số loader nằm trong phạm vi single-flight đã cam kết |
| 200 request miss 200 key khác nhau | Không vượt concurrency/rate ngân sách, không serialize bởi một global lock vô lý |
| Không còn rate token | Không gọi nguồn; trả fallback/reject theo hợp đồng |
| Hết semaphore permit | Không rò permit, không có wait không giới hạn |
| Loader trả exception | Future/waiter nhận lỗi; permit trả lại; không cache lỗi thành FOUND |
| Loader trả NOT_FOUND | Chỉ negative cache khi xác thực, TTL và invalidation đúng |
| Redis limiter mất kết nối | Fail-open/fail-closed/fallback theo chính sách đã định và có cảnh báo |
| Autoscale từ 3 lên 10 pod | Global origin cap không bị vượt ngoài thiết kế |
| Nguồn chậm từ 80 ms lên 2 giây | In-flight cap giữ số call đang chạy; không tạo hàng chờ vô tận |
| Source timeout đồng loạt | Retry có limit/backoff/jitter, không gây tải nhân đôi |
| Redis L2 hit sau L1 miss | Không tính nhầm thành DB load |
| Job prewarm chạy cùng request thật | Background không chiếm hết budget tương tác |
| Key bị invalidation giữa lúc loader chạy | Không ghi lại value cũ như mới; version/generation được bảo vệ |
| Nhiều tenant cùng dùng nguồn | Không có tenant lấn át toàn bộ ngân sách ngoài chính sách |
| TTL của nhiều key hết đồng loạt | Origin QPS, p99 và số lượng bị reject nằm trong mức đã đo |
| Distributed rate limit nhiều bucket | Global + tenant quotas đúng theo hợp đồng, tránh double-charge không rõ |
| Queue full hoặc request quá deadline | Có backpressure; không giữ queue task vô hạn |

### 18.1. Một kịch bản thử tải có thể thực hiện

1. Khởi động cache lạnh, ghi lại baseline **không limiter**, chỉ trong môi trường kiểm thử có bảo vệ nguồn.
2. Tạo 1.000 request/giây, trong đó 70% vào 10 hot key, phần còn lại vào nhiều key thưa.
3. Bật single-flight, đo số **origin loads thực tế** và số waiter.
4. Bật token bucket, thay `r` và `B`, đo rate denied, burst và tail latency.
5. Bật semaphore, thử `C=8,16,32`, đo p95/p99, timeout và DB saturation.
6. Cố ý làm nguồn chậm 10 lần và kiểm tra queue, retry, backpressure, stale fallback.
7. Scale số instance, xác minh **tổng ngân sách** chứ không chỉ mỗi pod.
8. Chèn invalidation trong lúc loader đang chạy, kiểm tra tính đúng đắn/version sau refill.

Chỉ kết luận giải pháp tốt nếu **độ trễ và tải nguồn giảm theo mục tiêu** mà không khiến dữ liệu quá cũ, tỉ lệ từ chối không kiểm soát được hoặc hàng chờ tăng vô hạn.

## 19. Bài tập tình huống

Dịch vụ danh mục sản phẩm chạy **6 pod**, mỗi pod có Caffeine L1 và dùng chung Redis L2. Source là một API có giới hạn vận hành **900 read/giây** và nhóm muốn không quá **120 call đang chạy trên toàn cluster**. Khi triển khai bản mới, 3.000 key cùng mất hiệu lực và ứng dụng nhận khoảng 4.000 client request/giây.

Nhóm đề xuất:

```text
Mỗi pod:
- Token bucket 300 token/giây, burst 200
- Semaphore 30 permit
- Không có single-flight
- Hàng chờ không giới hạn khi thiếu permit
- Retry ngay 3 lần khi timeout
```

**Câu hỏi:**

1. Vì sao chỉ giới hạn client request ở 4.000/giây không cho biết thực tế source nhận bao nhiêu call?
2. Với 6 pod, rate limit 300/pod cho tổng trần kết hợp khoảng bao nhiêu lượt/giây? Có phù hợp ngân sách 900/giây không?
3. Với 6 pod, semaphore 30/pod cho tổng trần kết hợp bao nhiêu in-flight? Có phù hợp ngân sách 120 không?
4. Vì sao cần single-flight khi rất nhiều request miss cùng một key nóng?
5. Vì sao hàng chờ vô hạn có thể khiến p99 và bộ nhớ xấu đi dù source QPS không tăng?
6. Nếu source mất 0,1 giây/lần và cần 900 calls/giây, nhu cầu concurrent trung bình theo Little's Law là bao nhiêu?
7. Nếu source latency tăng thành 0,3 giây, nhu cầu concurrent sẽ thay đổi thế nào? Hạn mức 120 có đủ duy trì 900 calls/giây theo giả định giản lược không?
8. Nếu một cache hit ở Redis L2, nó có nên tiêu token rate limit của API nguồn không?
9. Khi hết permit, có thể trả stale của giá khuyến mãi đã qua deadline tuyệt đối không? Vì sao?
10. Nếu Redis distributed limiter lỗi, nhóm cần quyết định trước điều gì?
11. Tại sao retry ngay ba lần khi timeout có thể làm tình trạng nguồn quá tải nghiêm trọng hơn?
12. Chọn các metric cần theo dõi để biết nguồn được bảo vệ nhưng người dùng vẫn có trải nghiệm chấp nhận được.

**Gợi ý đối chiếu:**

- Client request có thể cache hit hoặc miss; single-flight còn gộp nhiều miss thành một lượt nguồn. Cần đếm **origin calls started** thực tế.
- `6 × 300 = 1.800 starts/giây`, vượt ngân sách 900 nếu các pod dùng hết quota; còn burst khiến đỉnh ngắn hạn lớn hơn.
- `6 × 30 = 180 in-flight`, vượt mục tiêu 120. Nếu chia đều và quy mô ổn định, có thể bắt đầu thử khoảng 150 token/giây và 20 permit mỗi pod, nhưng khi autoscale cần điều phối lại.
- Single-flight theo key tránh nhiều phép nạp giống nhau, không thay giới hạn tổng lượt nguồn.
- Queue không giới hạn khiến backlog, heap, socket và thời gian chờ tăng; request có thể hết deadline trước khi được xử lý.
- Với 900 lượt/giây và 100 ms: `L ≈ 900 × 0,1 = 90`.
- Với 300 ms: `L ≈ 900 × 0,3 = 270`, vượt 120; công suất lý tưởng với 120 permit và 300 ms chỉ khoảng `400 lượt/giây`. Phải giảm admission, phục vụ stale hợp lệ hoặc tăng năng lực nguồn.
- L2 hit không gọi API nguồn nên không tiêu nguồn token, trừ khi đó là một ngân sách khác áp riêng cho Redis.
- Không. Hard business deadline không được vượt vì hết permit; phải fail-safe hoặc đọc nguồn theo hợp đồng.
- Xác định fail-closed, fail-open bảo thủ, fallback cục bộ có giới hạn và cảnh báo theo yêu cầu hard quota.
- Retry không backoff có thể nhân số call đúng lúc nguồn kém nhất; cần rate/concurrency budget chung, deadline, jitter và retry có giới hạn.
- Quan sát origin QPS/in-flight, limiter denied, cache hit/miss, single-flight dedup, wait time, queue age, p95/p99, 429/503, timeout, stale violations và memory.

## Ghi nhớ

**Giới hạn tốc độ** kiểm soát số lượt nạp nguồn được bắt đầu theo thời gian; **giới hạn đồng thời** kiểm soát số lượt đang chạy. Hai giới hạn bổ sung cho nhau, không thể thay thế. Hãy đặt admission sau cache hit và single-flight để chỉ giới hạn **công việc thật sự tới nguồn**, dùng token bucket hoặc cơ chế rate phù hợp cùng semaphore/bulkhead, queue có giới hạn, timeout và backpressure. Với hệ thống nhiều pod, phải tính **ngân sách tổng cluster**, phân bổ công bằng theo tenant/loại tải và quyết định fail-open/fail-closed khi distributed limiter lỗi. Caffeine và Spring Cache giúp gộp loader theo phạm vi provider; Redis có thể lưu limiter chia sẻ nhưng không tự tạo distributed concurrency safety. TTL, invalidation, negative caching, stale fallback và version vẫn cần thiết để bảo đảm **độ mới và tính đúng đắn**. Cuối cùng, chỉ coi giải pháp thành công khi đo được **origin QPS, in-flight calls, duplicate loads, p95/p99, tỷ lệ từ chối, hàng chờ, memory và freshness** trong cả tình huống bình thường lẫn lúc nguồn suy giảm.
