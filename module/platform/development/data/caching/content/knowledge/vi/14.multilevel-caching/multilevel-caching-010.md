# Đo tỷ lệ trúng riêng từng tầng và tỷ lệ trúng tổng thể

## Mục tiêu học tập

Trong chương **Cache nhiều tầng** của module **DATA_CACHING**, bài học này tập trung vào việc **định nghĩa, thu thập và diễn giải tỷ lệ trúng cache ở từng tầng** và **tỷ lệ trúng tổng thể**. Mục đích là đánh giá liệu một hệ thống dùng **Caffeine L1**, **Redis L2** và nguồn dữ liệu có thực sự giảm độ trễ, tải nguồn và chi phí vận hành, đồng thời vẫn giữ tính đúng đắn và độ mới hay không.

Sau bài học, bạn có thể:

- Vẽ đúng đường đọc và xác định những request nào thực sự được đưa đến mỗi tầng cache.
- Phân biệt **L1 hit rate**, **L2 conditional hit rate**, **L2 absolute hit share** và **overall hit rate**; không cộng nhầm những tỷ lệ có mẫu số khác nhau.
- Tính tỷ lệ trúng tổng thể của hai hoặc nhiều tầng bằng số lượt hit/miss và công thức xác suất có điều kiện.
- Tách **logical cache lookup**, cache operation, lượt gọi nguồn, request API, refresh nền, single-flight và retry để tránh báo cáo sai.
- Thiết kế counters, histogram, traces, dashboard và cảnh báo phù hợp với Caffeine, Redis, Spring Cache.
- Tổng hợp đúng số liệu từ nhiều pod, tenant, vùng địa lý, khoảng thời gian và các loại cache.
- Phân tích tác động của cache hit rate lên **origin QPS**, latency p95/p99, memory, eviction, TTL, invalidation và yêu cầu freshness.
- Thiết kế thử nghiệm đo lường thực tế và nhận biết trường hợp một hit rate cao vẫn che giấu dữ liệu cũ hoặc lỗi nghiệp vụ.

## 1. Đường đọc cache nhiều tầng và đơn vị quan sát

Một mô hình phổ biến:

```text
API / Service
    |
    v
L1: Caffeine trong JVM
    | HIT  -> trả kết quả
    | MISS
    v
L2: Redis dùng chung giữa nhiều instance
    | HIT  -> trả kết quả, có thể populate L1
    | MISS
    v
Origin: Database / Search index / Remote API
    |
    +-> trả kết quả, có thể populate L2 rồi L1
```

```mermaid
flowchart TD
    A[Logical lookup bắt đầu] --> B{L1 Caffeine hit?}
    B -->|Có| C[Trả từ L1]
    B -->|Không| D{L2 Redis hit?}
    D -->|Có| E[Nạp L1 theo chính sách, trả từ L2]
    D -->|Không| F[Gọi nguồn dữ liệu]
    F --> G{Nguồn trả kết quả?}
    G -->|Có| H[Ghi các tầng theo TTL/version rồi trả]
    G -->|Lỗi| I[Fallback hoặc báo lỗi]
```

Bài học lấy **một logical cache lookup** làm đơn vị cơ sở: một lần ứng dụng muốn lấy **một kết quả logic** theo key và phải quyết định phục vụ từ tầng nào. Điều này khác với một HTTP request:

- Một HTTP request có thể tra **năm cache key**, do đó phát sinh năm logical lookups.
- Một logical lookup có thể phát sinh nhiều lệnh Redis nếu thao tác bao gồm đọc metadata, version hoặc generation.
- Một logical lookup bị miss có thể tạo **không, một hoặc nhiều origin calls** tùy single-flight, retry và fallback.
- Một refresh nền có thể đọc L2/nguồn **không phát sinh từ request người dùng**.

**Bước đầu tiên khi đo:** quyết định dashboard đang đo **lookup**, **API request** hay **origin RPC**. Không đổi qua lại các mẫu số khi diễn giải.

### 1.1. Tầng nào được hỏi ở mỗi lượt?

Với đường đọc tuần tự không có bypass:

1. Mọi logical lookup đều hỏi **L1**.
2. Chỉ những lookup **L1 miss** mới hỏi **L2**.
3. Chỉ những lookup **L1 miss và L2 miss** mới cần lấy dữ liệu từ **origin**.

Đó là lý do **mẫu số của hit rate L2 có điều kiện thường nhỏ hơn mẫu số L1**.

### 1.2. Các giả định của công thức cơ bản

Các công thức ở phần tiếp theo áp dụng khi:

- Mọi lookup đủ điều kiện đều đi qua L1 rồi mới đến L2 nếu miss.
- Mỗi tầng có kết quả **HIT hoặc MISS** (chưa xét lỗi, timeout, bypass).
- Mỗi logical lookup được đếm đúng **một lần**, không nhân lên vì retry.
- Kết quả hit ở tầng trước dừng đường tìm kiếm; không hỏi tiếp các tầng thấp hơn trong cùng phép đọc.
- Một MISS ở tất cả cache đi tới origin theo chính sách.

Nếu đường đọc có **parallel lookup**, stale fallback, cache bypass, circuit breaker hoặc L2 error, phải mở rộng trạng thái đếm và định nghĩa lại tỷ lệ cho rõ ràng, không ép dữ liệu thực vào công thức đơn giản.

## 2. Định nghĩa chuẩn cho hai tầng

Đặt các số đếm trong **cùng khoảng thời gian** và **cùng tập logical lookups**:

- `N`: tổng lượt lookup đủ điều kiện vào L1.
- `H1`: số lượt **L1 hit**.
- `M1`: số lượt **L1 miss**.
- `H2`: số lượt **L2 hit**, chỉ trong `M1` lượt được hỏi L2.
- `M2`: số lượt **L2 miss**.

Khi không có bypass/lỗi:

```text
N = H1 + M1
M1 = H2 + M2
```

### 2.1. L1 hit rate

```text
L1 hit rate = H1 / N
L1 miss rate = M1 / N = 1 - L1 hit rate
```

Tỷ lệ này trả lời: **trong toàn bộ lookup phải đi qua L1, có bao nhiêu phần trăm được đáp ứng ngay tại JVM?**

### 2.2. L2 conditional hit rate

```text
L2 conditional hit rate = H2 / M1
L2 conditional miss rate = M2 / M1
```

Đây là tỷ lệ **có điều kiện sau khi L1 đã miss**. Nó trả lời: **trong những lần thực sự phải hỏi Redis, Redis đáp ứng được bao nhiêu phần trăm?**

Nếu `M1 = 0`, mẫu số bằng không: trong cửa sổ đo **không có lookup nào tới L2**. L2 conditional hit rate khi đó là **không xác định (N/A)**, không phải 0% hay 100%.

### 2.3. L2 absolute hit share

```text
L2 absolute hit share = H2 / N
                      = (M1 / N) × (H2 / M1)
```

Tỷ lệ này trả lời: **trong tất cả lookup ban đầu, có bao nhiêu phần trăm thực sự được phục vụ từ Redis?**

**L2 conditional hit rate và L2 absolute hit share không phải một chỉ số.** Cả hai đều hữu ích, nhưng phải đặt tên và mẫu số rõ ràng.

### 2.4. Overall hit rate

Nếu một lookup được coi là **cache hit tổng thể** khi được phục vụ từ L1 **hoặc** L2:

```text
Overall cache hit rate = (H1 + H2) / N
                       = L1 hit rate + L2 absolute hit share
```

Tỷ lệ lookup phải xuống origin về mặt đường đi:

```text
Origin-path fraction = M2 / N
                     = 1 - overall hit rate
```

**Lưu ý:** `M2/N` chỉ tương đương tỷ lệ lượt đi qua đường origin trong mô hình đơn giản. Nó **không luôn bằng số origin RPC thực tế trên mỗi logical lookup** nếu có single-flight, retry, L2 timeout, bypass hoặc refresh nền.

## 3. Ví dụ tính số liệu cụ thể

Trong 5 phút, một dịch vụ có **100.000 logical lookups** đi theo đường L1 → L2 → origin:

```text
Tổng lookup vào L1:               N  = 100.000
L1 hits:                          H1 =  70.000
L1 misses:                        M1 =  30.000

Trong 30.000 lookup hỏi L2:
L2 hits:                          H2 =  24.000
L2 misses:                        M2 =   6.000
```

| Chỉ số | Phép tính | Kết quả |
| --- | --- | ---: |
| **L1 hit rate** | `70.000 / 100.000` | **70%** |
| **L1 miss share** | `30.000 / 100.000` | 30% |
| **L2 conditional hit rate** | `24.000 / 30.000` | **80%** |
| **L2 absolute hit share** | `24.000 / 100.000` | **24%** |
| **Overall cache hit rate** | `(70.000 + 24.000) / 100.000` | **94%** |
| **Origin-path share** | `6.000 / 100.000` | **6%** |

Phân bổ đường phục vụ:

```text
100.000 logical lookups (100%)
|
+-- L1 Caffeine HIT : 70.000 (70% trên tổng)
|
+-- L1 MISS         : 30.000 (30% trên tổng)
      |
      +-- L2 Redis HIT: 24.000 (80% của L1 misses; 24% trên tổng)
      |
      +-- L2 MISS     :  6.000 (20% của L1 misses;  6% trên tổng)
            |
            +-- Đi đường origin
```

**Sai lầm điển hình:** lấy `70% + 80% = 150%` và gọi đó là overall hit rate. Hai tỷ lệ này **khác mẫu số**; chỉ có thể cộng `70% + 24% = 94%` khi cả hai cùng được biểu diễn trên mẫu số `N`.

### 3.1. Vì sao L2 hit rate cao chưa chắc đóng góp nhiều?

Nếu L1 hit rate là 99% thì chỉ 1% lookup tới L2. Dù Redis hit 90% số lookup đó:

```text
L2 absolute hit share = 1% × 90% = 0,9%
Overall hit rate      = 99% + 0,9% = 99,9%
```

Redis có **conditional hit rate 90%** nhưng chỉ phục vụ **0,9%** tổng lookup. Đánh giá chi phí vận hành Redis phải dựa trên tỷ lệ phục vụ thực, độ trễ, loại dữ liệu và khả năng giảm tải nguồn, không chỉ con số 90%.

### 3.2. Vì sao L1 hit rate thấp chưa chắc hệ thống thất bại?

Một instance vừa khởi động lại có thể có L1 hit 20% nhưng Redis L2 vẫn hit 95% trên các miss. Khi đó:

```text
Overall hit rate = 20% + (80% × 95%) = 96%
```

L1 đang lạnh, nhưng L2 vẫn bảo vệ nguồn. Độ trễ có thể tăng so với L1 hit vì cần network tới Redis; cần xem cả **latency** lẫn origin QPS.

## 4. Công thức xác suất có điều kiện

Ký hiệu:

- `h1 = P(HIT tại L1)`.
- `h2 = P(HIT tại L2 | MISS tại L1)`.

Khi đó:

```text
P(overall HIT)
 = P(L1 HIT) + P(L1 MISS và L2 HIT)
 = h1 + (1 - h1) × h2
```

Có thể viết tương đương:

```text
Overall hit rate = 1 - (1 - h1) × (1 - h2)
```

**Không cần giả định L1 và L2 là các biến cố độc lập.** `h2` ở đây đã là **xác suất có điều kiện** trong tập các lookup L1 miss. Vì vậy tích `(1 - h1)(1 - h2)` là ứng dụng quy tắc nhân của xác suất có điều kiện, không phải phép nhân xác suất độc lập của hai cache.

Nếu bạn lấy `h2` từ một benchmark Redis riêng không đại diện cho tập lookup **L1 miss trong production**, công thức có thể cho dự đoán sai. Workload thực đến Redis thường đã bị L1 lọc bớt hot keys, nên phân bố request khác phân bố API ban đầu.

### 4.1. Mở rộng ba tầng hoặc nhiều hơn

Với đường L1 → L2 → L3 → origin, đặt:

```text
h1 = P(HIT L1)
h2 = P(HIT L2 | MISS L1)
h3 = P(HIT L3 | MISS L1 và MISS L2)
```

Khi đó:

```text
Overall hit rate
  = h1
  + (1 - h1) × h2
  + (1 - h1) × (1 - h2) × h3

  = 1 - (1 - h1) × (1 - h2) × (1 - h3)
```

Với `k` tầng:

```text
Overall miss share = product của (1 - hi)
                     với hi là hit rate có điều kiện tại tầng i
Overall hit rate  = 1 - overall miss share
```

Đây là công thức **cho tuyến đọc tuần tự không bypass/lỗi**. Nếu request tra song song L1 và L2 rồi lấy kết quả trả về trước, hoặc có một cache chỉ áp dụng cho một số key, cần mô tả đường đi mới thay vì áp dụng mù quáng.

## 5. Ba câu hỏi đo lường khác nhau

Khi bàn về cache hiệu quả, thường có ba câu hỏi:

1. **Khả năng đáp ứng:** tầng nào trả về kết quả cho logical lookup?
2. **Tiết kiệm tài nguyên:** bao nhiêu origin RPC và bao nhiêu byte/CPU đã tránh được?
3. **Tính đúng đắn:** kết quả được trả có đáp ứng freshness và invariant nghiệp vụ không?

Hit rate thường trả lời **câu 1**, không tự động trả lời câu 2 và 3.

### 5.1. Cache hit không đồng nghĩa tránh một origin RPC

Ví dụ một request miss ở L1/L2, nhưng có single-flight đang nạp cùng key. Request đó chờ future của leader:

```text
100 logical lookups cùng key
100 L1 misses
100 L2 misses, nếu mỗi lookup tự hỏi Redis
1 origin RPC thực sự, nhờ single-flight phía sau L2
```

Có thể báo:

- `overall cache hit = 0%` theo định nghĩa hit **trực tiếp từ cache** trong giai đoạn này.
- `origin RPC = 1` thay vì 100, nhờ request coalescing.
- Một metric riêng `singleflight_joined_total = 99` để chứng minh số request đã chia sẻ loader.

Nếu dashboard chỉ nhìn cache hit, nó sẽ bỏ sót **lợi ích rất lớn của single-flight**; nếu gọi các waiter là “L2 hit” thì lại sai ý nghĩa của tầng Redis.

### 5.2. Một lookup có thể tạo nhiều origin attempts

Một request có thể timeout và retry hai lần. `M2` vẫn là **một cache miss logic**, nhưng origin nhận **hai hoặc ba lần gọi**, tùy số attempt.

Vì vậy:

```text
cache_origin_path_total
origin_rpc_attempts_total
origin_rpc_success_total
origin_rpc_retry_total
```

là những metric khác nhau. Không dùng số lượt request đi đường nguồn để suy trực tiếp source QPS khi có retry hoặc refresh nền.

### 5.3. Positive hit và negative hit

Cache có thể lưu **NOT_FOUND** đã xác minh với TTL ngắn. Đó vẫn là **cache hit theo ý nghĩa tránh truy vấn nguồn**, nhưng có thể muốn tách:

```text
cache_served_total{served_by="l1",result_type="found"}
cache_served_total{served_by="l1",result_type="not_found"}
```

Đừng coi lỗi Redis timeout hoặc database 503 là negative hit. Nếu metric gộp cả các lỗi thành “HIT”, hit rate có thể trông tốt trong lúc hệ thống trả sai.

## 6. Thiết kế trạng thái đếm rõ ràng

Một phép đọc không phải lúc nào cũng có đường đi `HIT/MISS` lý tưởng. Nên mô hình hóa hai loại thông tin **độc lập**:

- **Outcome của từng tầng đã được hỏi:** `hit`, `miss`, `error`, `timeout` hoặc `skipped` theo quy ước.
- **Nguồn phục vụ kết quả cuối:** `l1`, `l2`, `origin`, `stale_fallback`, `not_found`, `failure`, `bypass` theo hợp đồng.

Ví dụ:

| Đường đi | L1 outcome | L2 outcome | Nguồn phục vụ cuối | Lưu ý |
| --- | --- | --- | --- | --- |
| L1 hit | hit | Không hỏi | L1 | Không đếm L2 miss |
| L1 miss, L2 hit | miss | hit | L2 | Có thể populate L1 |
| L1 miss, L2 miss, DB success | miss | miss | Origin | Origin RPC có thể khác số logical miss |
| L1 miss, Redis timeout, DB success | miss | error | Origin | **Không** đánh đồng Redis error với Redis miss |
| Bypass cache theo chính sách | Không hỏi | Không hỏi | Origin/bypass | Phải thống nhất có đưa vào mẫu số `N` không |
| L1 có stale, nguồn quá tải | Có thể đọc stale | Có thể không hỏi | Stale fallback | Cần nhãn riêng và đo hard freshness |
| L1 miss, L2 miss, DB 503 | miss | miss | Failure | Không tính failure là cache hit |
| L1 có negative hit hợp lệ | hit | Không hỏi | L1 / NOT_FOUND | Positive và negative có thể tách nhãn |

### 6.1. Phải chọn mẫu số theo phạm vi

Có hai cách báo cáo hợp lý:

**Cách A — Eligible lookup hit rate:** chỉ lấy những logical lookup **đủ điều kiện và thực sự tham gia tuyến L1 → L2**. Đây là cách dùng cho công thức trong bài.

**Cách B — All logical reads hit share:** bao gồm cả request chủ động bypass cache. Khi đó báo thêm `bypass_total` và mẫu số tổng; không lấy công thức `1-(1-h1)(1-h2)` trừ khi các giá trị `h1,h2` đã được định nghĩa tương thích với tuyến bypass.

Cần ghi trên dashboard: *phạm vi thời gian, population, denominators, cách xử lý errors/bypass, đơn vị hit và nguồn dữ liệu metric*.

### 6.2. Một sơ đồ phân loại phục vụ

Với một request đã kết thúc, có thể yêu cầu một nhãn **mutually exclusive**:

```text
served_by = l1 | l2 | origin | stale_fallback | bypass | failure
```

Với tổng `N_all` lượt đọc logic có thể phân loại, tổng số theo các nhãn cuối cần bằng `N_all`. Đồng thời, `tier_lookups_total` đếm từng tầng được hỏi và **không cần cộng bằng N_all**, vì một lookup có thể hỏi cả L1 và L2.

Nếu dùng single-flight, một số response có thể đến từ kết quả được chia sẻ chứ không trực tiếp được lấy từ cache. Có thể thêm nhãn `resolution="joined_load"` ở metric riêng; không tự đổi cách tính hit rate của L1/L2.

## 7. Counters và histograms nên có

Một bộ telemetry gọn, với nhãn cardinality thấp:

| Metric minh họa | Nhãn an toàn | Ý nghĩa |
| --- | --- | --- |
| `cache_logical_lookups_total` | domain, environment | Số logical lookup vào read path |
| `cache_tier_lookups_total` | cache, tier, result | Lookup tại tầng được hỏi, phân biệt hit/miss/error |
| `cache_served_total` | cache, served_by, result_type | Nguồn cuối phục vụ kết quả |
| `cache_origin_rpc_total` | source, operation, outcome | Số RPC thực tế, gồm retry theo hợp đồng |
| `cache_singleflight_joined_total` | cache, source_group | Số lookup dùng chung loader đang chạy |
| `cache_refresh_total` | cache, reason, outcome | Refresh nền; tách khỏi nhu cầu người dùng |
| `cache_lookup_duration_seconds` | cache, served_by | Histogram độ trễ đầu-cuối logical lookup |
| `cache_tier_duration_seconds` | cache, tier, outcome | Histogram thời gian lookup tại L1/L2 |
| `cache_origin_duration_seconds` | source, operation | Histogram latency nguồn |
| `cache_evictions_total` | cache, tier, cause nếu có | Entry bị loại do sức chứa |
| `cache_invalidations_total` | cache, tier, scope | Chủ động làm mất hiệu lực |
| `cache_stale_served_total` | cache, domain | Dữ liệu stale đã thực sự được trả |
| `cache_memory_bytes` | cache, tier/instance | Bộ nhớ hoặc trọng số cache theo provider |

Các tên trên là **quy ước minh họa** của ứng dụng, không phải lời khẳng định tất cả được Caffeine, Redis hoặc Spring Cache xuất mặc định.

### 7.1. Không đưa key vào label

Không tạo:

```text
cache_tier_lookups_total{key="tenant-42:sku-SKU-123", ...}
```

Nếu có hàng triệu key, hệ thống metrics sẽ tạo cardinality rất lớn. Nên tổng hợp theo `cacheName`, `tier`, `region`, `operation`, nhóm tenant có cardinality kiểm soát. Key cụ thể có thể xuất hiện trong **log/trace lấy mẫu và đã xử lý thông tin nhạy cảm**.

### 7.2. Counter phải đếm tại đúng ranh giới

- Tăng `cache_logical_lookups_total` **một lần** khi bắt đầu một logical lookup đủ điều kiện.
- Với mỗi tầng được hỏi, ghi **một outcome cuối** theo ngữ nghĩa operation đã định.
- Ghi `cache_served_total` một lần cho kết quả đã phục vụ hoặc trạng thái thất bại cuối cùng.
- Ghi `cache_origin_rpc_total` **khi RPC thật sự bắt đầu**, hoặc tại một điểm thống nhất khác và ghi rõ quy ước; retry là lần gọi mới.
- Ghi refresh/prewarm ở metric riêng hoặc với `workload="background"`, không lẫn với request lookup nếu mục tiêu là user-visible hit ratio.

Với async cache, một phép gọi `get` có thể trả Future, còn dữ liệu hoàn tất sau. Cần biết đang đếm **cache hit của một value đã sẵn sàng** hay **reuse một in-flight Future**; chọn định nghĩa nhất quán.

## 8. Ví dụ Java: đo rõ L1 và L2 trên đường đọc

Ví dụ sau dùng **Micrometer** để ghi counter trong một dịch vụ có **Caffeine L1** và một interface Redis L2 rút gọn. Nó minh họa cách đếm theo **đường đi thực tế**. `RedisProductStore` và `ProductRepository` là các abstraction nghiệp vụ giả định, không phải API sẵn có trong Caffeine.

```java
import com.github.benmanes.caffeine.cache.Cache;
import io.micrometer.core.instrument.MeterRegistry;

public final class TieredProductReader {
    private final Cache<String, Product> l1;
    private final RedisProductStore l2;
    private final ProductRepository origin;
    private final MeterRegistry metrics;

    public TieredProductReader(
            Cache<String, Product> l1,
            RedisProductStore l2,
            ProductRepository origin,
            MeterRegistry metrics) {
        this.l1 = l1;
        this.l2 = l2;
        this.origin = origin;
        this.metrics = metrics;
    }

    public Product find(String canonicalKey) {
        count("cache.logical.lookups", "cache", "product");

        Product fromL1 = l1.getIfPresent(canonicalKey);
        if (fromL1 != null) {
            tier("l1", "hit");
            served("l1");
            return fromL1;
        }
        tier("l1", "miss");

        Product fromL2;
        try {
            fromL2 = l2.read(canonicalKey);
        } catch (RuntimeException failure) {
            tier("l2", "error");
            // Ví dụ chọn fallback sang nguồn, không gán Redis ERROR = MISS.
            return fetchOrigin(canonicalKey);
        }

        if (fromL2 != null) {
            tier("l2", "hit");
            l1.put(canonicalKey, fromL2);
            served("l2");
            return fromL2;
        }

        tier("l2", "miss");
        return fetchOrigin(canonicalKey);
    }

    private Product fetchOrigin(String key) {
        count("cache.origin.rpc", "source", "product_db");
        Product fresh = origin.load(key); // Nếu lỗi, caller xử lý; chưa đếm served.
        if (fresh != null) {
            // Ứng dụng thật cần policy khi ghi L2 lỗi, TTL, version, invalidation.
            l2.write(key, fresh);
            l1.put(key, fresh);
        }
        served("origin");
        return fresh;
    }

    private void tier(String tier, String result) {
        metrics.counter("cache.tier.lookups",
                "cache", "product", "tier", tier, "result", result)
                .increment();
    }

    private void served(String tier) {
        metrics.counter("cache.served",
                "cache", "product", "served_by", tier)
                .increment();
    }

    private void count(String metric, String tagKey, String tagValue) {
        metrics.counter(metric, tagKey, tagValue).increment();
    }
}
```

Trong Micrometer, ví dụ khai báo counter bằng tên dạng `cache.logical.lookups`; khi xuất qua registry Prometheus, tên metric thường được chuẩn hóa theo quy ước như `cache_logical_lookups_total`. **Tên thực tế phụ thuộc registry và cấu hình**, vì vậy phải kiểm tra endpoint metrics trước khi sử dụng các ví dụ truy vấn PromQL của bài.

**Lưu ý để không hiểu sai ví dụ:**

- `Product`, `RedisProductStore`, `ProductRepository` là thành phần giả định; cần triển khai và kiểm thử trong dự án thật.
- Code tập trung vào **đếm lượt**; chưa triển khai timeout, negative cache phân loại, session scope, version/fencing, double-check, single-flight hay histogram.
- `l2.write` lỗi sau khi origin trả kết quả có thể làm request lỗi trong code giản lược này; production cần chính sách ghi cache best-effort hoặc báo lỗi tương ứng và **đảm bảo đếm served đúng**.
- Nếu `origin.load` trả `null` là NOT_FOUND hợp lệ, `served("origin")` vẫn ghi nhận response từ nguồn; cần thêm `result_type="not_found"` nếu muốn phân tích positive/negative cache.
- Nếu origin ném exception, phải ghi metric failure riêng ở boundary xử lý lỗi cuối; không tính là cache hit.
- Nếu có nhiều request cùng miss và chia sẻ một Future, `cache_origin_rpc_total` phải được tăng ở **leader thật sự gọi nguồn**, không ở mọi follower.
- Cần ghi latency bằng Timer/histogram tại đúng boundary; đừng coi chỉ số counter là đầy đủ.

### 8.1. Caffeine load statistics khác metric đường đi

Caffeine `recordStats()` cho phép đọc thống kê như hit count, miss count, load success/failure và eviction trong phạm vi **cache object**. Ví dụ:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;

Cache<String, Product> l1 = Caffeine.newBuilder()
        .maximumSize(20_000)
        .recordStats()
        .build();

var stats = l1.stats();
long hits = stats.hitCount();
long misses = stats.missCount();
double hitRate = stats.hitRate();
```

Đây là thống kê **các thao tác lookup mà Caffeine quan sát được**, không tự động bằng tỷ lệ request API được phục vụ từ L1 nếu code có:

- Nhiều lookup mỗi HTTP request.
- Lookup nền do refresh/prewarm.
- Những đường đọc không đi qua cùng cache object.
- Cache name khác hoặc instance khác.
- Những thao tác kiểm tra metadata/cache có semantics khác.
- Thao tác dùng API khác nhưng không trùng với đơn vị logical lookup bạn định nghĩa.

Hãy so sánh `stats.requestCount()` hoặc hit+miss với bộ đếm logical lookup ở service. Nếu lệch lớn, đó có thể là khác biệt **đơn vị quan sát**, không nhất thiết là lỗi thư viện.

## 9. Redis: vì sao INFO keyspace_hits/keyspace_misses chưa đủ?

Redis `INFO stats` cung cấp các bộ đếm liên quan cache, chẳng hạn:

```text
INFO stats
  keyspace_hits
  keyspace_misses
```

Các bộ đếm này hữu ích để biết hoạt động keyspace của **Redis server/instance**, nhưng **không mặc định là L2 conditional hit rate của riêng dịch vụ và cache name đang nghiên cứu**.

Lý do:

- Nhiều ứng dụng/tenant có thể dùng chung Redis.
- Luồng refresh, health check, thử nghiệm, background job hoặc consumer khác cũng phát lệnh lookup.
- Một logical lookup có thể dùng nhiều lệnh như `GET`, `HGET`, `EXISTS` hoặc đọc metadata generation.
- Một số operation nhiều key có ngữ nghĩa đếm không giống đúng “một lookup nghiệp vụ”.
- Redis lỗi, timeout hoặc keyspace eviction không nhất thiết xuất hiện trong phân loại giống ứng dụng.
- Redis Cluster có nhiều node/shard; số đếm của một node không đại diện toàn cluster nếu không tổng hợp đầy đủ.

**Khuyến nghị:** đo L2 hit/miss ngay trong **adapter L2** theo logical lookup được hỏi Redis, đồng thời dùng `INFO stats` và `INFO memory` để kiểm tra sức khỏe/điều kiện hạ tầng.

### 9.1. Mẫu số Redis phải là lookup thực sự tới Redis

Ví dụ trong cửa sổ một phút:

```text
API logical lookups      = 50.000
L1 Caffeine hits         = 40.000
L1 misses / L2 attempts  = 10.000
L2 hits                  =  9.000
L2 misses                =  1.000
```

`L2 conditional hit rate = 9.000/10.000 = 90%`.

Nếu Redis server có `keyspace_hits=100.000` và `keyspace_misses=20.000` trong cùng kỳ, không tự dùng `100.000/(100.000+20.000)` để thay tỷ lệ L2 trên, vì các bộ đếm server có thể bao gồm **nhiều ứng dụng và nhiều lệnh lookup**.

### 9.2. Redis failure khác Redis miss

Nếu Redis timeout, code có thể fallback xuống database. Khi đó:

- `L2 result="error"`, không phải `miss`.
- Origin QPS vẫn tăng.
- Overall hit theo L1/L2 có thể giảm và SLA p99 xấu.
- Nếu chỉ đếm `H2/(H2+M2)` bỏ qua lỗi, **L2 hit rate có điều kiện trên các lookup thành công** có thể vẫn đẹp, dù Redis đang không phục vụ đáng tin.

Nên báo thêm **L2 availability/error rate** và định nghĩa hit rate theo population:

```text
L2 hit among successful attempts = H2 / (H2 + M2)
L2 hit among all L2 attempts     = H2 / (H2 + M2 + E2)
L2 error rate                    = E2 / (H2 + M2 + E2)
```

Hai tỷ lệ hit có mẫu số khác nhau, phải gắn nhãn phù hợp. Nếu `E2 > 0`, công thức overall hit đơn giản chỉ còn hợp lý khi sử dụng định nghĩa `h2` trên **mọi lượt L2 được hỏi**, không lẫn với hit rate loại trừ lỗi.

## 10. Spring Cache: annotation không tự thể hiện toàn bộ tuyến L1 → L2

Spring Cache cung cấp abstraction `Cache`, `CacheManager` và các annotation như `@Cacheable`. Nhưng khi muốn đo một hệ thống đa tầng, trước hết phải kiểm chứng **cấu hình thực sự điều khiển thứ tự lookup**.

Ví dụ:

```java
@Cacheable(cacheNames = "product-detail", key = "#tenantId + ':' + #sku")
public ProductDetail getProduct(String tenantId, String sku) {
    return repository.loadProduct(tenantId, sku);
}
```

Annotation này chỉ nêu **cache name/key và phương thức nguồn**. Nó **không tự chứng minh** có Caffeine L1 rồi Redis L2 theo cấu trúc mong muốn.

Các triển khai có thể:

- Dùng một `CaffeineCacheManager`: chỉ có local L1.
- Dùng một `RedisCacheManager`: chỉ có L2 Redis.
- Dùng một `CacheManager` tùy biến hoặc một service/adapter thực hiện tuyến L1 → L2 → origin.
- Dùng nhiều cache name/cấu hình tùy Spring, nhưng phải xác minh semantics đọc/ghi; **không mặc định mọi cấu hình nhiều cache name chính là một hệ thống cache đa tầng đúng như sơ đồ**.

Để đo riêng từng tầng, có thể:

1. Bọc adapter Caffeine và Redis bằng cùng bộ metric low-cardinality.
2. Đặt bộ đếm ngay trong dịch vụ điều phối lookup khi chưa có instrumentation phù hợp.
3. Kiểm thử đường gọi qua Spring proxy để chắc chắn `@Cacheable` thực sự được áp dụng.
4. Phân biệt dữ liệu được phục vụ từ cache và các lời gọi source bị tránh nhờ `sync = true` hoặc coalescing.

### 10.1. Các trường hợp dễ làm metric lệch

- **Self-invocation:** trong Spring proxy thông thường, lời gọi `this.getProduct(...)` từ cùng bean có thể bỏ qua cache interceptor.
- **Khác CacheManager:** metric Caffeine của một bean không phản ánh Redis cache được sử dụng ở bean khác.
- **Cache name trùng nhưng scope khác:** cùng tên `product-detail` có thể chứa key cho nhiều tenant/locale; cần thống nhất label và key schema.
- **Multiple cache lookups:** một method có thể được gọi nhiều lần trong cùng API request, không phải một logical lookup/HTTP request.
- **`@CacheEvict`:** đây là invalidation chủ động, không phải cache miss theo nghĩa request lookup.
- **`@Cacheable(sync=true)`:** phối hợp loader theo provider, không chứng minh chỉ một origin RPC trên toàn cluster.

Đừng đo bằng giả định từ annotation; hãy đo **đường code và provider thật**.

## 11. Tỷ lệ trúng và độ trễ: cùng cần báo cáo

Một cache có overall hit rate 94% vẫn có thể có p99 cao, vì **6% lookup đi đường nguồn** có độ trễ lớn.

Xét ví dụ đã có:

```text
L1 served share     = 70%
L2 served share     = 24%
Origin path share   =  6%
```

Giả sử độ trễ đầu-cuối **trung bình** của từng đường đi:

```text
L1 path:       1 ms
L2 path:       8 ms   (bao gồm cả L1 miss và Redis GET)
Origin path:  80 ms   (bao gồm cả các cache misses và DB load)
```

Một ước tính trung bình có trọng số:

```text
Mean latency
  = 0,70 × 1
  + 0,24 × 8
  + 0,06 × 80
  = 0,70 + 1,92 + 4,80
  = 7,42 ms
```

**Đây là số giả định minh họa**, chưa tính tải tăng, contention, serialization, network jitter và lỗi.

### 11.1. Không lấy p95/p99 theo trung bình trọng số của các percentile

Công thức trên áp dụng cho **giá trị trung bình** theo các phân nhánh với trọng số phù hợp. Nhưng:

```text
overall p99 != 0,70 × p99(L1)
             + 0,24 × p99(L2)
             + 0,06 × p99(origin)
```

Percentile của một phân bố hỗn hợp không bằng trung bình trọng số của percentiles thành phần. Cần thu thập histogram hoặc raw trace phù hợp và tính p95/p99 cho **toàn bộ logical lookup/API request**.

Với 6% lookup đi đường origin chậm, p95 của toàn tuyến **có thể** bị ảnh hưởng rõ rệt; mức ảnh hưởng thực tế tùy phân bố latency từng nhánh, không chỉ hit ratio.

### 11.2. Cần latency ở hai cấp

- **End-to-end logical lookup latency:** từ khi ứng dụng bắt đầu lấy dữ liệu đến lúc có kết quả hoặc lỗi.
- **Per-tier lookup latency:** thời gian một lần tra Caffeine, Redis hoặc nguồn.

Một lần L2 hit có latency Redis 4 ms nhưng end-to-end 7 ms do serialization, L1 lookup, kiểm tra generation và populate L1. Không thay latency toàn tuyến bằng latency riêng Redis.

### 11.3. Origin QPS là kết quả cần đối chiếu

Nếu L1 hit tăng từ 70% lên 85% trong khi L2 conditional hit giảm từ 80% xuống 60%, overall hit:

```text
Trước: 0,70 + 0,30 × 0,80 = 0,94 = 94%
Sau:   0,85 + 0,15 × 0,60 = 0,94 = 94%
```

Overall hit **không đổi**, nhưng:

- Số lookup vào Redis giảm từ 30% xuống 15%.
- Redis đóng góp từ 24% còn 9% tổng lookup.
- Origin-path share trong mô hình đơn giản vẫn 6%.
- Latency trung bình và tải Redis **có thể giảm** vì nhiều lookup được trả ngay ở L1.

**Chỉ nhìn overall hit rate sẽ bỏ sót lợi ích của L1.** Vì vậy phải theo dõi cả phân bổ phục vụ theo tầng và latency.

## 12. Nhiều instance: tổng hợp bằng tổng lượt, không lấy trung bình tỷ lệ

Giả sử có hai pod:

| Pod | Logical lookups | L1 hits | L1 hit rate |
| --- | ---: | ---: | ---: |
| A | 9.000 | 8.100 | 90% |
| B | 1.000 | 100 | 10% |
| **Tổng** | **10.000** | **8.200** | **82%** |

Nếu lấy trung bình đơn giản:

```text
(90% + 10%) / 2 = 50%   -- SAI cho toàn bộ traffic
```

Tỷ lệ đúng là:

```text
Fleet L1 hit rate
  = SUM(L1 hits trên mọi pod) / SUM(L1 lookups trên mọi pod)
  = 8.200 / 10.000
  = 82%
```

Với L2 conditional hit rate còn cần chú ý mẫu số:

```text
Fleet L2 conditional hit rate
  = SUM(L2 hits của mọi pod) / SUM(L2 attempts của mọi pod)
```

Không lấy trung bình `L2 conditional hit rate` giữa các pod theo trọng số **tổng API requests** khi các pod có tỷ lệ L1 miss rất khác nhau. Phải dùng **số L2 attempts** làm trọng số, hoặc tốt nhất tính từ tổng counters.

### 12.1. Cùng tổng hit rate có thể che bất bình đẳng lưu lượng

Một pod mới rolling deploy có L1 hit thấp có thể bị traffic đổ vào sau khi cache lạnh. Nếu chỉ xem fleet 90%, sự cố p99 ở pod mới có thể bị che khuất.

Nên theo dõi hai cấp:

- **Fleet view:** tổng counters có trọng số theo traffic.
- **Per-instance/zone view:** xác định cold start, mất kết nối Redis, lệch quota, eviction hoặc cache size khác cấu hình.

Không tạo hàng triệu series theo từng key. Instance/zone là label có cardinality hữu hạn và có giá trị vận hành.

## 13. Time window và tốc độ: tránh tỷ lệ giả do cộng số tích lũy

Một bộ đếm như `cache_tier_lookups_total` là **counter tăng dần**. Nếu từ lúc start pod có:

```text
hitCount  = 10.000.000
missCount =  1.000.000
```

thì `10M/11M` là hit rate **tích lũy từ lúc counter bắt đầu**, không nhất thiết phản ánh 5 phút gần nhất.

Nên tính tỷ lệ trên **các delta cùng cửa sổ**, ví dụ 5 phút. Với hệ giám sát hỗ trợ Prometheus, ý tưởng:

```promql
sum(rate(cache_tier_lookups_total{tier="l1",result="hit"}[5m]))
/
sum(rate(cache_tier_lookups_total{tier="l1",result=~"hit|miss"}[5m]))
```

L2 conditional hit rate:

```promql
sum(rate(cache_tier_lookups_total{tier="l2",result="hit"}[5m]))
/
sum(rate(cache_tier_lookups_total{tier="l2",result=~"hit|miss"}[5m]))
```

Hai biểu thức **chỉ phù hợp nếu** app đã xuất metrics với đúng tên/nhãn và cách đếm như bài định nghĩa. Khi L2 có error, cần thêm tỷ lệ error hoặc một tỷ lệ hit bao gồm error trong mẫu số `hit|miss|error` để không báo kết quả sai lệch.

Overall hit dựa trên served counters và eligible logical lookups:

```promql
sum(rate(cache_served_total{served_by=~"l1|l2"}[5m]))
/
sum(rate(cache_logical_lookups_total[5m]))
```

**Chú ý:** nếu `cache_served_total` và `cache_logical_lookups_total` có tập label khác nhau, dashboard phải chọn cùng domain, environment, loại request và population. Cần loại trừ hoặc phân loại bypass/background theo đúng quy ước; các biểu thức trên mang tính minh họa, không phải query production có thể sao chép mà không kiểm tra.

### 13.1. Mẫu số 0 và traffic thấp

Nếu trong 5 phút không có lượt hỏi L2, hiển thị `N/A` cho L2 conditional hit rate. Nếu chỉ có hai lookup, một hit và một miss, tỷ lệ 50% **rất nhiễu**; không nên mở cảnh báo mức nghiêm trọng chỉ từ hai sample.

Kết hợp **minimum traffic threshold**, cửa sổ đủ dài, tỷ lệ lỗi/latency và số lần thay đổi để báo động hợp lý.

### 13.2. Counter reset và rolling deploy

Pod restart làm counter reset. Dùng công cụ tính **rate/increase có xử lý counter reset** phù hợp, đồng thời chú ý:

- Pod/instance mới có L1 lạnh và tỷ lệ miss cao ban đầu.
- Số pod hoạt động thay đổi giữa các cửa sổ.
- Traffic/campaign thay đổi làm phân bố hot key khác trước.
- Counter không đồng bộ từ các nguồn metric có độ trễ scrape khác nhau.

So sánh hit rate phải có cùng population và bối cảnh; nếu không, một đợt deploy có thể bị diễn giải thành thuật toán eviction “kém hơn”.

## 14. Warmup, eviction, TTL và invalidation tác động thế nào?

### 14.1. Cold start của L1

Khi một JVM mới lên:

1. Caffeine local trống → L1 misses tăng.
2. Redis L2 vẫn giữ dữ liệu → L2 conditional hit thường có thể cao.
3. Overall hit có thể vẫn tốt, nhưng Redis QPS tăng tạm thời.
4. L1 dần ấm lên → L1 hit rate tăng, lượng hỏi Redis giảm.

Đừng gộp giai đoạn warmup vào một benchmark so chính sách L1 nếu mục đích là steady-state hit ratio; hoặc hãy báo cả hai giai đoạn tách biệt.

### 14.2. TTL khác nhau giữa các tầng

Ví dụ L1 TTL 30 giây, L2 TTL 5 phút. Sau 30 giây:

- L1 miss, L2 có thể hit.
- L1 được populate lại.
- Origin không bị gọi.

Nhưng TTL dài ở L2 **không bảo đảm giá trị còn đúng**. Nếu database thay đổi, cần invalidation, version/revalidation hoặc giới hạn độ mới riêng. Khi populate L1 từ L2, phải kiểm tra giá trị có còn hợp lệ và **không kéo dài tuổi dữ liệu vượt hard freshness** chỉ vì vừa được copy.

### 14.3. Eviction do thiếu RAM

Nếu Caffeine `maximumSize` quá nhỏ, hot set không vừa, L1 miss nhiều → Redis QPS cao. Nếu Redis chịu eviction mạnh, L2 hit giảm → source QPS tăng.

Quan sát cùng lúc:

```text
L1 hit rate, L1 eviction count, L1 size/weight
L2 conditional hit rate, Redis evicted_keys, used_memory
Origin RPC QPS, cache lookup latency, p95/p99
```

Một L1 hit rate thấp do working set lớn không thể sửa chỉ bằng tăng TTL nếu giới hạn dung lượng vẫn làm entry rời cache sớm.

### 14.4. Invalidation theo nhóm

Xóa nhiều entry khi dữ liệu thay đổi có thể khiến cả L1 lẫn L2 lạnh cùng lúc. Hit rate giảm ngay sau invalidation có thể là **đánh đổi đúng để giữ độ mới**.

Cần tách miss do:

- **Expiration** theo TTL.
- **Capacity eviction**.
- **Business invalidation**.
- **Cold start**.
- **Key version/generation change**.

Provider không phải lúc nào cũng xuất đầy đủ “lý do miss” trực tiếp; có thể cần telemetry ở tầng orchestrator hoặc event pipeline. Đừng tự gán mọi miss là do TTL.

## 15. Tỷ lệ hit theo byte và chi phí nguồn

Hai cache có cùng request hit ratio có thể tiết kiệm tài nguyên rất khác nhau.

Ví dụ:

- 90 lượt hit cho mỗi value 1 KiB.
- 10 lượt miss cho mỗi value 1 MiB.

Request hit rate:

```text
90 / (90 + 10) = 90%
```

Nhưng **byte hit ratio** trong mô hình dữ liệu thuần:

```text
Bytes served from cache = 90 × 1 KiB  = 90 KiB
Bytes served total      = 90 KiB + 10 × 1024 KiB = 10.330 KiB

Byte hit ratio = 90 / 10.330 ≈ 0,87%
```

Nếu đo **đúng các byte payload phục vụ người dùng**, cache hit 90% theo request nhưng chỉ tiết kiệm khoảng 0,87% byte payload được lấy từ nguồn trong mô hình này. Kết luận thực tế còn tùy source query cost, compression, bộ nhớ cache và chi phí tính toán chứ không chỉ số byte.

### 15.1. Không phải miss nào cũng tốn như nhau

Một miss đọc danh mục có query join phức tạp có thể tiêu 500 ms database, trong khi miss đọc trạng thái đơn giản có thể tiêu 3 ms. Vì vậy ngoài hit rate, có thể đo:

- **Origin cost saved** ước tính theo loại truy vấn.
- **Origin CPU/IO/QPS** thực tế.
- **Value size / byte hit ratio**.
- **Cache memory/serialization cost**.
- **Network bytes tới Redis và nguồn**.
- **Tail latency** của request user-visible.

Một chương trình tối ưu cache đúng có thể tăng hit rate vừa phải nhưng giảm đáng kể tải truy vấn đắt, hoặc ngược lại tăng hit rate không làm origin cost giảm tương ứng.

## 16. Freshness và tính đúng đắn: hit cao không đồng nghĩa tốt

Một hệ thống có thể báo **99,99% overall cache hit rate** vì đặt TTL rất dài, nhưng trả giá và tồn kho đã thay đổi. Với dữ liệu có yêu cầu mới trong 30 giây, đây có thể là hệ thống **không đáp ứng hợp đồng** dù metrics hit trông xuất sắc.

### 16.1. Ba lớp chất lượng cần cùng đo

| Trục chất lượng | Metric | Câu hỏi |
| --- | --- | --- |
| **Hiệu năng** | Cache hit rate, lookup latency, p95/p99 | Cache có làm API nhanh hơn? |
| **Giảm tải** | Origin calls/s, retry, CPU/IO, bytes | Cache có thực sự bảo vệ nguồn? |
| **Đúng đắn/độ mới** | Stale served, invalidation lag, version regression | Dữ liệu có còn đủ đúng và đủ mới? |

**Không tối ưu một con số hit bằng cách kéo dài TTL vượt SLA nghiệp vụ.**

### 16.2. Hai tầng có thể giữ phiên bản khác nhau

Giả sử:

```text
L1 Caffeine pod A: Product v41
L2 Redis:          Product v42
Database:          Product v42
```

Nếu L1 hit, không hỏi L2, ứng dụng có thể trả v41. Metric L1 hit vẫn tăng, nhưng đó là **stale hit**.

Đường invalidation phải phối hợp L1 và L2, hoặc reader phải kiểm tra generation/version theo yêu cầu. Nếu dùng broadcast event, cần biết thông báo có thể bị bỏ lỡ khi pod offline. TTL L1 ngắn giúp giới hạn tuổi nhưng không tự tạo strong consistency.

### 16.3. L2 hit có thể là negative result

Nếu Redis lưu NOT_FOUND từ trước khi một entity được tạo, L2 hit nhưng trả kết quả sai sau CREATE nếu negative marker chưa được invalidation. Do đó tách positive/negative và đo:

- Negative cache hit rate.
- Tỷ lệ false NOT_FOUND theo kiểm chứng từ nguồn.
- Độ trễ invalidation sau CREATE/RESTORE.
- TTL riêng cho negative cache.

**Hit rate phải đi với freshness.** Các cache provider không tự suy ra phụ thuộc nghiệp vụ.

## 17. Dashboard và điều kiện cảnh báo

Một dashboard đa tầng nên trả lời tối thiểu:

1. **Tổng số logical lookups/giây** và số request thực đi qua mỗi tầng.
2. **L1 hit rate** trên số lookup L1.
3. **L2 conditional hit rate** trên số lượt hỏi L2, kèm **L2 error rate**.
4. **L2 absolute hit share** trên tổng logical lookup.
5. **Overall hit rate** trên logical lookup đủ điều kiện.
6. **Origin RPC QPS**, origin latency/timeout và retry.
7. **Độ trễ toàn tuyến p50/p95/p99** theo served_by.
8. **L1/L2 eviction, memory, TTL và invalidation**.
9. **Stale served/invalidation lag** và kiểm tra version.
10. **Per-instance/region/tenant tier** để phát hiện hotspot và bất bình đẳng.

### 17.1. Ví dụ cảnh báo có điều kiện

Không cần dùng một ngưỡng chung cho mọi hệ thống. Có thể định nghĩa:

- L1 hit rate giảm mạnh **đồng thời Redis QPS tăng**: kiểm tra eviction, cold pod, TTL hoặc key cardinality.
- L2 conditional hit rate giảm **đồng thời origin QPS tăng**: kiểm tra Redis memory/eviction, invalidation, Redis lỗi hoặc thay đổi access pattern.
- Overall hit rate giữ nguyên nhưng p99 tăng: xem Redis latency, nguồn chậm, lock wait, network hoặc tỷ trọng served_by.
- L2 error rate tăng: cảnh báo riêng cho Redis; đừng để mẫu số chỉ gồm hit/miss che lỗi.
- Hit rate cao nhưng stale served vượt budget: đây là **cảnh báo correctness**, không phải thành công cache.
- Tỷ lệ không ổn định do mẫu số quá nhỏ: yêu cầu thêm điều kiện traffic tối thiểu.

Cảnh báo cần kết hợp `rate`, `increase`, lỗi, latency và thời gian duy trì sự cố, tránh mở alert vì một giây không có request.

## 18. Hướng chẩn đoán dựa trên số liệu

| Quan sát | Những nguyên nhân nên điều tra | Dữ liệu cần đối chiếu |
| --- | --- | --- |
| L1 hit giảm, L2 hit có điều kiện cao | L1 cold start, TTL ngắn, size thiếu | Pod restart, eviction, working set, Caffeine stats |
| L1 hit cao, L2 ít được hỏi | L1 đáp ứng phần lớn request | L2 absolute share, memory/chi phí Redis |
| L1 tốt, L2 conditional hit giảm | Redis eviction, key mismatch, invalidation | Redis used_memory, evicted_keys, TTL |
| L1 thấp, L2 thấp, origin QPS cao | Cold cache cả hai tầng, workload quét, churn | Key cardinality, invalidation, traffic shape |
| Overall hit cao, p99 vẫn xấu | Origin slow tail, Redis latency, lock wait | Histograms theo served_by, source latency |
| Redis keyspace hits cao nhưng L2 hit thấp | Redis đang phục vụ workload khác/metadata | App adapter counters, server INFO, keyspace mix |
| Hit cao nhưng dữ liệu stale | Invalidation/TTL/version sai | Stale served, sourceVersion, event lag |
| Origin QPS thấp hơn số L2 misses rất nhiều | Single-flight giảm duplicate load | In-flight joined, loader attempts |
| Origin QPS cao hơn số L2 misses | Retry, refresh nền, bypass, L2 lỗi | Origin RPC attempts, background metrics |
| Fleet hit tốt nhưng một pod chậm | Traffic lệch, L1 cold, lỗi cục bộ | Per-pod counters, region/instance p99 |

Một dấu hiệu không tự xác định nguyên nhân. Ví dụ **L2 hit rate giảm** có thể do L1 tốt lên và giữ lại hot keys khiến tập request rơi xuống L2 trở nên khó phục vụ hơn; cần xem **L2 attempts** và **L2 absolute hit share** trước khi kết luận Redis “kém đi”.

## 19. Kiểm thử số liệu và thực nghiệm

### 19.1. Kiểm thử counter bằng tập lookup xác định

Tạo một harness giả lập có:

```text
100 logical lookups:
  60 L1 HIT
  40 L1 MISS -> L2
      30 L2 HIT
      10 L2 MISS -> origin
```

Kỳ vọng:

```text
L1 hit rate             = 60/100 = 60%
L2 conditional hit rate = 30/40  = 75%
L2 absolute hit share   = 30/100 = 30%
Overall hit rate        = 90/100 = 90%
Origin-path share       = 10/100 = 10%
```

Kiểm tra số đếm bằng phép cộng:

```text
N  = H1 + M1
M1 = H2 + M2
N  = H1 + H2 + M2
```

Các đẳng thức này chỉ dùng cho kịch bản thuần hit/miss không bypass/lỗi. Trong production, cần thêm nhánh exception, timeout và fallback.

### 19.2. Ma trận kiểm thử

| Tình huống | Điều cần PASS |
| --- | --- |
| L1 hit | Đếm một L1 hit, không đếm L2 lookup/origin call |
| L1 miss, L2 hit | Đếm L1 miss và L2 hit, served_by=L2 |
| Miss cả hai tầng | Đếm L1 miss, L2 miss và origin path |
| L2 timeout, fallback DB | L2 result=error, origin call tăng, không tạo L2 miss giả |
| Origin retry ba lượt | Một logical miss nhưng origin RPC attempts có thể là ba |
| Single-flight 100 followers | Origin RPC không bị nhân 100 lần; followers có metric riêng |
| Request chủ động bypass cache | Population và bypass labels rõ, không làm sai denominator |
| Refresh/prewarm không từ user | Tách khỏi user-visible hit rate hoặc có label workload |
| Negative cache hit | Có thể tách not_found khỏi FOUND, không cache lỗi nguồn như NOT_FOUND |
| L1 mới restart | Cold start hiện trên per-pod metrics, fleet dùng tổng counter |
| Redis nhiều ứng dụng cùng dùng | Không dùng INFO global làm app-specific L2 hit |
| Redis Cluster nhiều node | Aggregation cùng scope, không bỏ qua shard |
| L1 TTL ngắn hơn L2 | L1 miss/L2 hit hợp lý, không kéo dài freshness sai |
| Eviction L2 sau áp lực RAM | L2 misses tăng và origin QPS tăng có căn cứ |
| Invalidation nhiều tầng | Hit rate có thể giảm nhưng freshness phải đạt SLA |
| Traffic 0 ở L2 | L2 conditional hit rate hiển thị N/A, không chia 0 |
| Một pod ít traffic | Fleet weighted rate đúng, không bình quân pod hit % |
| p95/p99 toàn tuyến | Tính từ histogram của toàn tuyến, không average per-tier quantile |
| Độ mới bị vi phạm | Stale hit được ghi nhận, không được che bởi hit rate |

### 19.3. Thử tải trong môi trường kiểm soát

1. Bắt đầu với cache lạnh, cố định số pod, giới hạn RAM và TTL.
2. Tạo workload có hot set và cold keys được biết trước.
3. Đo `N, H1, M1, H2, M2` và xác nhận công thức.
4. Cho L1 warm; kiểm tra L1 hit tăng, L2 attempts giảm.
5. Giảm L1 capacity để tạo eviction; đo thay đổi L2 absolute share và Redis QPS.
6. Tạo Redis L2 timeout; xem L2 error rate và origin fallback.
7. Bật single-flight; đếm loader attempts và origin RPC độc lập với miss.
8. Inject database update và invalidation; kiểm tra stale served và lag.
9. Scale số pod/traffic lệch; kiểm tra tổng hợp từ counters.
10. So sánh p95/p99, CPU, byte traffic và chi phí nguồn khi điều chỉnh cấu hình.

Không coi việc đạt 99% hit là bằng chứng tối ưu nếu source QPS, p99 hoặc stale violations không được đo cùng lúc.

## 20. Bài tập tình huống

Dịch vụ catalog có Caffeine L1 trên **4 pod**, Redis L2 dùng chung và database. Trong một cửa sổ 10 phút, mỗi pod nhận số logical lookup khác nhau:

| Pod | Lookup vào L1 | L1 hit | L1 miss / lượt vào L2 | L2 hit | L2 miss |
| --- | ---: | ---: | ---: | ---: | ---: |
| A | 50.000 | 45.000 | 5.000 | 4.000 | 1.000 |
| B | 30.000 | 21.000 | 9.000 | 7.200 | 1.800 |
| C | 15.000 | 9.000 | 6.000 | 5.100 | 900 |
| D | 5.000 | 1.000 | 4.000 | 3.200 | 800 |
| **Tổng** | **100.000** | **76.000** | **24.000** | **19.500** | **4.500** |

Giả định các lookup đều qua L1 rồi L2 nếu miss, không lỗi/bypass, và các giá trị đo đều thuộc **cùng population**.

**Câu hỏi:**

1. L1 hit rate của toàn fleet là bao nhiêu?
2. L2 conditional hit rate toàn fleet là bao nhiêu?
3. L2 absolute hit share toàn fleet là bao nhiêu?
4. Overall hit rate và origin-path share là bao nhiêu?
5. Vì sao không được lấy trung bình đơn giản bốn tỷ lệ L1 hit của từng pod?
6. Pod nào có L1 hit thấp nhất? Có thể đưa ra những giả thuyết nào, cần đo thêm gì?
7. Nếu Redis timeout ở 1.000 lượt L1 miss và các lượt đó fallback tới DB thành công, có nên ghi 1.000 lượt này là L2 miss không?
8. Nếu 4.500 logical miss ở hai tầng nhưng single-flight chỉ tạo 1.000 origin RPC, tỷ lệ `origin RPC / logical lookup` là bao nhiêu? Nó có bằng `origin-path share` không?
9. Nếu một job prewarm chạy 10.000 phép Redis GET ngoài luồng người dùng, nên tính nó vào hit rate user-visible như thế nào?
10. Nếu L1 TTL quá dài làm 5.000 request trả bản giá cũ, chỉ số 95% overall hit có đủ chứng minh hệ thống đúng không?
11. Nếu p99 origin là 600 ms và p99 L1 là 1 ms, có thể tính p99 toàn hệ thống bằng trung bình trọng số không?
12. Hãy đề xuất 6–8 metric cho một dashboard đủ phân tích hit rate, tốc độ và correctness.

**Gợi ý đối chiếu:**

- `L1 hit = 76.000/100.000 = 76%`.
- `L2 conditional hit = 19.500/24.000 = 81,25%`.
- `L2 absolute hit share = 19.500/100.000 = 19,5%`.
- `Overall hit = (76.000 + 19.500)/100.000 = 95,5%`; `origin-path share = 4.500/100.000 = 4,5%`.
- Các pod có traffic khác nhau; phải dùng **tổng hits/tổng lookups**, không trung bình phần trăm.
- Pod D có L1 hit `1.000/5.000 = 20%`. Cần xem cold start, cache size, TTL, eviction, key distribution, deployment và số lookups.
- Không: đây là **L2 error**, không phải MISS hợp lệ; cần đếm riêng và đo origin fallback.
- `1.000/100.000 = 1%` origin RPC trên logical lookup; khác `4,5%` origin-path share vì request coalescing.
- Tách refresh/prewarm khỏi lookup phục vụ user hoặc gắn nhãn nguồn workload phù hợp; không trộn chúng vào mẫu số user-visible.
- Không: cần đo stale served, invalidation lag, source version và hard freshness SLA.
- Không: percentile của hỗn hợp phân bố phải được tính từ histogram/quan sát đầu-cuối tương ứng.
- Có thể chọn logical lookup QPS, L1 hit rate, L2 conditional/absolute hit, overall hit, origin RPC QPS, p95/p99, L2 errors, eviction/memory và stale violations.

## Ghi nhớ

**Điều khó nhất khi đo cache nhiều tầng là chọn đúng mẫu số.** L1 hit rate thường tính trên toàn bộ lookup vào L1, còn L2 conditional hit rate tính **chỉ trên các lượt L1 miss thực sự hỏi L2**. Để cộng các tầng, phải đổi L2 về tỷ lệ tuyệt đối trên tổng lookup: `overall = h1 + (1 - h1) × h2`, với `h2` là hit rate có điều kiện. Đo cả **L2 absolute share** để thấy Redis thực sự phục vụ bao nhiêu lưu lượng, và tổng hợp theo **số hits/tổng attempts**, không lấy trung bình phần trăm của các pod. Tách cache hits, negative hits, L2 errors, bypass, single-flight, refresh nền và origin retries để tránh đọc nhầm số liệu; đối chiếu Caffeine stats và Redis INFO với instrumentation của ứng dụng. Cuối cùng, hit rate chỉ phản ánh một phần hiệu quả: cần đồng thời theo dõi **origin QPS, latency p95/p99, memory/eviction, TTL/invalidation và độ mới/tính đúng đắn** trước khi tối ưu hoặc kết luận một tầng cache có ích.
