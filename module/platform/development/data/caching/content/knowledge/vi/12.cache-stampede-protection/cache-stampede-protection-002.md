# Hiện tượng nhiều khóa hết hạn gây quá tải nguồn (cache avalanche)

> **Chương:** Chống dồn tải  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Hiểu và phòng ngừa hiện tượng nhiều cache key đồng thời mất hiệu lực, tạo làn sóng truy cập database/upstream; kết hợp TTL, eviction, invalidation, cơ chế nạp, Redis, Caffeine và Spring Cache để bảo vệ độ trễ, tính đúng đắn và tài nguyên.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **cache avalanche** và phân biệt nó với **cache stampede ở một khóa nóng**, **cache penetration** và cache outage.
2. Ước lượng tải nguồn tăng đột biến khi tỷ lệ cache hit giảm, xác định ngưỡng tải mà database/upstream không còn phục vụ ổn định.
3. Phân tích những nguyên nhân khiến nhiều key hết hạn gần nhau: TTL đồng nhất, warm-up hàng loạt, deploy/version rotation, flush hàng loạt, eviction hoặc sự cố cache.
4. Thiết kế **TTL jitter**, refresh chủ động, nạp trước có giới hạn và cache nhiều tầng mà không vượt hợp đồng độ mới của dữ liệu.
5. Kết hợp **single-flight theo key** với **giới hạn tổng số load**, rate limit, bulkhead, circuit breaker, deadline và degradation có chủ ý.
6. Áp dụng nguyên lý với Caffeine, Redis, Spring Cache và đo hiệu quả qua cache miss burst, load concurrency, DB QPS, p95/p99, memory và stale age.

## 1. Cache avalanche là gì?

**Cache avalanche (thác lũ cache miss)** là tình huống một **tập nhiều key** cùng mất khả năng phục vụ giá trị hợp lệ trong một khoảng ngắn, khiến nhiều request phải đồng loạt truy vấn hoặc tính lại dữ liệu từ nguồn phía sau. Nếu lưu lượng mới vượt khả năng của database/API, sự cố có thể lan truyền từ cache sang connection pool, thread pool, queue, upstream và cuối cùng là toàn bộ ứng dụng.

Ví dụ một trang thương mại điện tử có nhiều key danh mục:

```text
catalog:tenant-42:category-001
catalog:tenant-42:category-002
catalog:tenant-42:category-003
...
catalog:tenant-42:category-200000
```

Một công việc warm-up ghi các key vào Redis vào khoảng 09:00 và đặt mọi key `EX 600`. Khoảng 09:10, nhiều key được truy cập lại sau khi hết TTL. Nếu các request này gọi database không có điều tiết, lượng truy vấn có thể tăng nhiều lần trong vài giây.

**Điểm cốt lõi:** đây là vấn đề của *tập key* và **tải nguồn tổng cộng**, không chỉ của một key bị nhiều người truy cập.

### Sơ đồ đường đi

```mermaid
flowchart TD
    A["Nhiều entry hết TTL gần nhau"] --> B["Cache hit rate giảm đột ngột"]
    B --> C["Nhiều request đồng thời cache miss"]
    C --> D["DB / API nhận lượng load lớn"]
    D --> E{"Nguồn còn đủ năng lực?"}
    E -- "Có" --> F["Load lại cache, phục hồi"]
    E -- "Không" --> G["Queue + latency + timeout tăng"]
    G --> H["Retry ồ ạt / thread pool cạn"]
    H --> I["Sự cố lan rộng"]
```

Avalanche có thể xảy ra dù Redis vẫn khỏe mạnh: Redis phản hồi `miss` đúng chính sách, nhưng lượng công việc chuyển xuống nguồn vượt khả năng hệ thống.

## 2. Phân biệt avalanche, stampede, penetration và cache outage

Các thuật ngữ này liên quan nhau nhưng biện pháp tối ưu không hoàn toàn giống nhau.

| Hiện tượng | Đặc trưng | Ví dụ | Biện pháp ưu tiên |
| --- | --- | --- | --- |
| **Cache stampede / hot-key breakdown** | Nhiều request cùng miss **một key nóng** và cùng load | 10.000 request đồng thời hỏi giá trị `homepage` | Single-flight theo key, refresh hot key, stale có giới hạn |
| **Cache avalanche** | **Nhiều key** hết hạn, bị xóa hoặc unavailable gần nhau | 100.000 product key đồng loạt đến TTL | TTL jitter, điều tiết tổng load, rollout/warm-up có giới hạn, bulkhead |
| **Cache penetration** | Request tới key không tồn tại/không cache được lặp đi lặp lại | Bot thử hàng triệu ID sản phẩm không tồn tại | Validate input, negative cache có TTL/quyền đúng, chặn abuse |
| **Cache outage** | Tầng cache không truy cập được hoặc bị reset | Redis failover/outage, cluster mất dữ liệu nóng | Fallback, tải nguồn có giới hạn, local cache khi phù hợp, recovery |
| **Eviction storm** | Nhiều key mất do thiếu capacity | Redis gần `maxmemory` đẩy key nóng ra | Sizing, admission, policy eviction và đo memory |

Có thể xảy ra nhiều hiện tượng **cùng lúc**: Redis downtime làm toàn bộ key không khả dụng, tất cả request miss, sau đó các hot key còn bị stampede. Khi điều tra, hãy xác định **phạm vi key bị ảnh hưởng**, **nguyên nhân miss** và **nguồn chịu tải**, không chọn biện pháp chỉ dựa vào tên gọi.

**Sai lầm hay gặp:** áp single-flight cho từng key rồi coi avalanche đã được xử lý. Nếu 50.000 key khác nhau cùng miss, single-flight vẫn có thể tạo **50.000 load khác nhau**. Muốn bảo vệ database phải có **giới hạn tổng công việc nạp**.

## 3. Ước lượng mức độ nguy hiểm bằng số liệu

Giả sử một API nhận 20.000 request/giây. Trong vận hành bình thường:

- Cache hit rate: 95%.
- Cache miss rate: 5%.
- Mỗi miss tạo một truy vấn DB đắt tương đương nhau để đơn giản hóa.
- DB có thể phục vụ ổn định tối đa 3.000 truy vấn loại này mỗi giây.

Tải DB từ cache miss bình thường:

\[
Q_{\text{normal}}=20.000\times(1-0{,}95)=1.000\ \text{query/s}
\]

Khi avalanche khiến tỷ lệ miss tăng lên 70%:

\[
Q_{\text{avalanche}}=20.000\times0{,}70=14.000\ \text{query/s}
\]

Tải yêu cầu lúc này gấp **14 lần** baseline và khoảng **4,7 lần** khả năng phục vụ ổn định 3.000 query/s.

Nếu chênh lệch tải vào và tải xử lý không được giới hạn, số công việc chờ có thể tăng gần:

\[
14.000-3.000=11.000\ \text{query/s}
\]

Đây là ước lượng lý tưởng hóa, chưa tính các request bị từ chối, timeout, backpressure, query mix, kết nối đồng thời hoặc retry. Trong thực tế, queue vô hạn và retry có thể gây vòng phản hồi làm tình hình nặng hơn.

### Ba con số cần có trước khi chọn giải pháp

1. **Lưu lượng request tại giờ cao điểm** và phân bố theo endpoint/tenant.
2. **Sức chịu tải nguồn ở độ trễ chấp nhận được**, không chỉ QPS tối đa trước khi crash.
3. **Tỷ lệ miss theo thời gian ngắn** (cửa sổ 1–10 giây), không chỉ trung bình theo giờ.

Một hit rate 97% trên dashboard 5 phút vẫn có thể che một đợt miss burst 15 giây gây timeout nghiêm trọng. Đo p95/p99, QPS và số load đang chạy theo cửa sổ phù hợp với thời lượng sự cố.

## 4. Những nguyên nhân thường tạo avalanche

### 4.1. TTL đồng nhất khi tạo key đồng loạt

Một job nạp 100.000 key lúc 09:00 và gán `TTL = 600s` cho tất cả. Hạn hết gần nhau là nguyên nhân dễ nhận biết.

### 4.2. Triển khai version key mới

Release mới đổi từ `product:keyfmt-v3:*` sang `product:keyfmt-v4:*`. Mọi request mới tìm namespace chưa được làm nóng và tạo **cold miss** đồng loạt. Điều này tạo hiệu ứng avalanche dù key v3 cũ chưa hề hết hạn.

### 4.3. Invalidation phạm vi lớn

Một update hoặc lệnh quản trị xóa toàn bộ `catalog:*`, trong khi catalog có nhiều key đang nóng. Cache mất giá trị trong thời gian ngắn rồi dồn tải đọc vào database.

### 4.4. Redis restart, flush hoặc failover

Cache trở nên unavailable hoặc nhiều hot entry biến mất. Nếu ứng dụng lập tức bypass cache cho **mọi** request, nguồn có thể nhận lượng traffic trước đó được Redis chặn lại.

### 4.5. Eviction hàng loạt do thiếu dung lượng

Working set lớn hơn memory budget, đặc biệt khi rollout hai version song song hoặc một tenant tạo nhiều key ít tái sử dụng. Eviction các key nóng làm miss tăng, hệ thống tưởng rằng TTL có vấn đề dù nguyên nhân chính là capacity.

### 4.6. Dữ liệu phụ thuộc được đổi theo thế hệ

Khi chuyển `datasetGeneration = 41 → 42`, một tập kết quả tính toán theo generation 42 chưa tồn tại. Đây là cách bảo vệ tính đúng đắn, nhưng cần tính chi phí warm-up và backpressure khi rất nhiều key mới đồng thời được truy cập.

## 5. Timeline một đợt avalanche

```mermaid
sequenceDiagram
    participant Clients as Nhiều clients
    participant API as API replicas
    participant Redis as Redis
    participant DB as DB
    Note over Redis: 09:00 Nhiều key được nạp với TTL giống nhau
    Note over Redis: 09:10 Các key gần nhau hết hạn
    Clients->>API: GET nhiều product/category
    API->>Redis: GET K1, K2, K3, ...
    Redis-->>API: MISS hàng loạt
    API->>DB: LOAD K1, K2, K3, ...
    Note over DB: QPS / connection / queue tăng mạnh
    DB-->>API: Trả chậm hoặc timeout
    API-->>Clients: P95/P99 và tỷ lệ lỗi tăng
```

Ngay cả nếu mỗi key chỉ nạp **một lần**, số key cùng cần tải lại vẫn có thể vượt ngân sách DB. Nếu một key bị nhiều request tranh nhau trong lúc load, stampede theo key lại cộng thêm chi phí trùng lặp.

Cần xử lý **hai chiều đồng thời**:

- **Ngang theo key**: giới hạn tổng lượng key khác nhau được phép nạp cùng lúc.
- **Dọc trong một key**: không cho hàng nghìn request cùng nạp một key trùng nhau.

## 6. Tuyến phòng thủ thứ nhất: TTL jitter

**TTL jitter** là kỹ thuật làm phân tán hạn hết TTL của các entry thay vì cho tất cả cùng thời lượng cố định.

Nếu policy cho phép entry tồn tại tối đa 600 giây, có thể chọn TTL ngẫu nhiên trong khoảng:

\[
TTL_i = 600s - U(0,60s)
\]

Khi đó mỗi key có TTL từ 540 tới 600 giây. Jitter được **trừ khỏi TTL tối đa**, giúp không kéo dài thời hạn so với cấu hình 600 giây.

### Vì sao không luôn cộng jitter?

Ví dụ `TTL = 600s + random(0,60s)` tạo entry sống tới 660 giây. Nếu 600 giây là **hạn tối đa từ lúc cache put**, việc cộng jitter vượt hợp đồng. Với yêu cầu TTL tối thiểu thay vì giới hạn freshness, quy tắc có thể khác; phải định nghĩa ranh giới trước khi chọn phân bố.

TTL tối đa của cache **không tự là giới hạn staleness sau DB commit**. Nếu source đổi ngay khi entry được nạp, cả TTL 540–600 giây vẫn có thể quá dài cho nghiệp vụ yêu cầu cập nhật trong 5 giây. Invalidation/version vẫn cần nếu có cam kết độ mới ngắn.

### Lợi ích và giới hạn

Jitter làm các key đủ điều kiện hết hạn ở các mốc khác nhau. Tuy nhiên mức giảm đỉnh còn phụ thuộc:

- Số key thực sự được đọc lại.
- Phân bố traffic và mức độ hot/cold.
- Khoảng jitter và mức tương quan của các lần ghi.
- Tốc độ nạp lại từ nguồn và số lần load trùng cùng key.
- Các sự kiện không liên quan TTL như Redis outage hoặc flush toàn bộ.

Nếu 120.000 key *đều thực sự cần refill* và hạn hết được phân bố đều trong 120 giây, số key đến hạn trung bình gần:

\[
120.000/120 = 1.000\ \text{key/s}
\]

Đây chỉ là ước lượng số *thời điểm hết hạn*; không phải dự báo chính xác DB QPS. Key lạnh có thể không được đọc sau hạn, trong khi key nóng có thể bị miss đồng thời nhiều lần nếu không có single-flight.

## 7. Triển khai TTL jitter an toàn với Redis

Đoạn Java sau minh họa chính sách TTL **không vượt quá** một giới hạn đã chọn:

```java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class CacheTtls {
    private CacheTtls() {}

    public static Duration jitteredBelow(
            Duration maxTtl,
            Duration maxJitter) {
        if (maxTtl.isZero() || maxTtl.isNegative()) {
            throw new IllegalArgumentException("maxTtl must be positive");
        }
        if (maxJitter.isNegative()) {
            throw new IllegalArgumentException("maxJitter must be non-negative");
        }

        long maxMs = maxTtl.toMillis();
        long jitterMs = maxJitter.toMillis();

        // Tránh TTL = 0 và tình huống mất độ phân giải < 1 ms.
        if (maxMs < 2L) {
            throw new IllegalArgumentException("TTL must be >= 2 ms");
        }

        long cap = Math.min(jitterMs, maxMs - 1L);
        long subtract = ThreadLocalRandom.current().nextLong(cap + 1L);
        return Duration.ofMillis(maxMs - subtract);
    }
}
```

Cách dùng với Spring Data Redis ở lớp adapter lưu cache trực tiếp:

```java
Duration ttl = CacheTtls.jitteredBelow(
    Duration.ofMinutes(10),
    Duration.ofSeconds(60)
);

// key/value do ứng dụng chuẩn hóa và serialize phù hợp.
redisTemplate.opsForValue().set(key, serializedValue, ttl);
```

**Những điều cần kiểm chứng:**

- `jitteredBelow` là ví dụ với độ phân giải mili giây, không xử lý mọi `Duration` cực lớn; production cần validate giới hạn SDK và overflow trước khi nhân/chuyển.
- `ThreadLocalRandom` phù hợp để rải tải, **không** dùng để tạo secret/token bảo mật.
- Lệnh ghi value và đặt TTL nên đi cùng một thao tác hỗ trợ expiry, tránh tình huống ghi key thành công nhưng không đặt TTL vì lỗi lệnh thứ hai.
- Chính sách này áp dụng tại nơi **ghi entry mới hoặc ghi đè**. Nếu còn writer cấu hình TTL cố định, key vẫn có thể hết hạn theo từng cụm.
- Trường hợp `maxJitter = 0` trả TTL cố định. Phải đo phân bố expire thực tế để xem jitter có đủ rộng không.

Nếu sử dụng `@Cacheable` của Spring Cache với `RedisCacheManager` cấu hình một TTL cố định cho cả nhóm, đừng mặc định code trên tự được gọi. Muốn TTL theo từng entry, cần adapter hoặc cơ chế TTL động mà phiên bản/provider hỗ trợ, cùng kiểm thử read/write/invalidate thực tế.

## 8. TTL jitter không thể thay thế capacity planning

Giả sử nguồn chỉ chịu được 300 lần nạp/giây. Rải 120.000 key trong 120 giây tạo trung bình 1.000 key đủ điều kiện hết hạn mỗi giây; với hot-key revisit, nguồn vẫn có thể quá tải.

Do đó cần xem jitter như một biện pháp **làm mượt nhu cầu nạp**, rồi thiết kế tổng giới hạn:

\[
Q_{\text{load allowed}}
\leq
Q_{\text{source safe budget}}
\]

Ngân sách nguồn phải tính cả các truy vấn nghiệp vụ **không đi qua cache**; không được dùng toàn bộ sức chịu tải DB cho refill.

Đặt admission/eviction hợp lý cũng quan trọng. Nếu cache dùng 50% bộ nhớ cho một triệu filter key chỉ đọc một lần, tăng TTL hoặc jitter chỉ kéo dài lãng phí. Thường cần chọn key có khả năng tái sử dụng, giới hạn số entry và chính sách loại bỏ thích hợp.

## 9. Tuyến phòng thủ thứ hai: nạp trước và refresh có điều tiết

**Prefetch/warm-up** nạp dữ liệu có khả năng được đọc nhiều trước khi lưu lượng lớn đến. **Refresh-ahead** làm mới một số hot key trước khi chúng hết hạn hoặc trước khi một đợt chuyển phiên bản.

Hai kỹ thuật có ích nếu được kiểm soát:

1. Chọn **hot key** theo truy cập thực tế, không tự nạp toàn bộ keyspace.
2. Phân bổ lịch làm mới có jitter, tránh cron đồng loạt tại mỗi replica.
3. Đặt giới hạn QPS và số load đồng thời ở DB/upstream.
4. Ưu tiên dữ liệu có giá trị cao và kích thước hợp lý.
5. Khi source lỗi/chậm, giảm tốc làm mới; không để job warm-up đẩy hết connection pool.
6. Publish kết quả có revision/generation guard để không ghi bản cũ đè bản mới.
7. Đảm bảo TTL sau refresh phù hợp hợp đồng độ mới, không cấp lại hiệu lực vô hạn.

### Refresh không nhất thiết chạy đúng lịch

Với Caffeine, `refreshAfterWrite` có cơ chế đánh dấu một entry **đủ điều kiện** làm mới khi được truy cập và có loader phù hợp; không nên coi nó là một cron bảo đảm quét/làm mới toàn bộ entry ở đúng giây N. Hành vi trả bản cũ trong lúc refresh hoặc khi refresh lỗi phải được kiểm tra theo API và version.

### Warm-up khi thay đổi cache key version

Một rollout từ `catalog:v3:*` sang `catalog:v4:*` có thể gây cold miss diện rộng. Thay vì để request đầu tiên tự nạp mọi key v4:

- Warm-up tập hot key v4 theo một batch scheduler.
- Chỉ chuyển traffic từng phần sau khi đủ điều kiện vận hành.
- Thử canary để quan sát hit rate và DB QPS.
- Giữ ngân sách phục hồi nguồn nếu rollback.
- Không giả định key v3 mới/đúng dùng được dưới schema v4.

Không nên nạp trước mọi tổ hợp tenant × locale × filter khi số tổ hợp quá lớn; chi phí này có thể chính là một avalanche do job chủ động tạo ra.

## 10. Tuyến phòng thủ thứ ba: single-flight theo key

Nếu nhiều request cùng miss **một** key, chỉ nên có một loader chính tạo kết quả và các caller còn lại dùng chung công việc đang chạy.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache / single-flight
    participant DB as DB
    A->>C: get(K)
    C->>DB: load(K)
    B->>C: get(K)
    C-->>B: chờ cùng kết quả đang nạp
    DB-->>C: trả giá trị K
    C-->>A: trả kết quả
    C-->>B: trả kết quả
```

Caffeine có API loader/atomic mapping phù hợp để tránh nhiều computation cùng key trong một cache instance, ví dụ:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<ProductKey, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(10))
    .recordStats()
    .build();

ProductDto product = cache.get(
    productKey,
    key -> repository.loadProduct(key)
);
```

Các kiểu `ProductKey`/`ProductDto`/`repository` là phần của ứng dụng. `cache.get(key, mappingFunction)` phối hợp computation cho cùng key theo cơ chế provider ở **JVM đó**, nhưng không gộp miss giữa nhiều instance, không giải quyết 50.000 key khác nhau và không bảo đảm loader không block thread.

**Điểm quyết định:** single-flight là biện pháp cho *độ trùng tải cùng key*, còn avalanche cần thêm **giới hạn tổng tải cho các key khác nhau**.

## 11. Giới hạn tổng load: bulkhead, semaphore và queue hữu hạn

Nếu DB có ngân sách an toàn cho cache refill khoảng 500 request đang xử lý hoặc một số QPS đã đo, ứng dụng cần **backpressure** chứ không đẩy mọi miss xuống cùng lúc.

Một thiết kế cơ bản:

```text
Cache miss
   |
   +--> join existing in-flight load for this key (single-flight)
   |
   +--> nếu là key mới: acquire global/tenant load permit
             |
             +--> được phép -> load với timeout -> publish version-safe
             |
             +--> không được phép
                      -> stale nếu nghiệp vụ cho phép
                      -> fallback hợp lệ
                      -> hoặc trả lỗi nhanh / retry-after
```

### Những giới hạn hữu ích

| Giới hạn | Bảo vệ tài nguyên nào? |
| --- | --- |
| **Per-key single-flight** | Tránh nạp trùng một key |
| **Global in-flight cap** | Giới hạn số load khác key đang chạy trên một instance |
| **Per-tenant quota** | Tránh tenant có traffic tăng đột biến chiếm hết ngân sách |
| **Bounded executor queue** | Tránh hàng đợi vô hạn giữ request/Future/buffer |
| **DB connection pool limit** | Giữ số kết nối trong mức DB phục vụ được |
| **Rate limit/QPS token bucket** | Điều tiết số lần bắt đầu load mỗi giây |
| **Deadline và timeout** | Tránh giữ permit/connection quá lâu khi nguồn chậm |
| **Load shedding** | Từ chối có kiểm soát trước khi ứng dụng và nguồn đổ vỡ |

**Không đồng nhất giới hạn tại mỗi instance với giới hạn toàn hệ thống.** Nếu có 20 replica và mỗi replica cho phép 100 load đồng thời, tổng nguồn có thể nhận 2.000 load. Phải nhân với số replica ở trạng thái peak, trừ ngân sách cho truy vấn nguồn khác và điều chỉnh theo topology.

Với rate limit phân tán, bảo đảm tốc độ bắt đầu load tại cluster cần cơ chế phối hợp phù hợp; không chỉ dựa vào semaphore cục bộ. Một distributed lock theo key cũng không thay thế global QPS budget.

## 12. Lỗi source và phản hồi khi không còn capacity

Khi cache miss mà nguồn đã chạm giới hạn, có ba hướng chính:

1. **Trả dữ liệu stale có giới hạn**, chỉ khi nghiệp vụ cho phép.
2. **Dùng fallback đã được định nghĩa** như danh mục mặc định, kết quả rỗng đúng nghĩa nghiệp vụ hoặc nội dung từ snapshot đã được xác minh.
3. **Fail fast**: trả lỗi/HTTP 503 hoặc mã theo hợp đồng và tín hiệu retry thích hợp, thay vì giữ request trong queue vô hạn.

Không trả một giá trị tự đặt như `0` cho giá sản phẩm, `false` cho quyền truy cập hoặc “còn hàng” khi nguồn đang lỗi. Một fallback sai có thể gây thiệt hại nhiều hơn mất một phần availability.

### Circuit breaker và timeout

Circuit breaker giảm các lời gọi tới nguồn đang lỗi/chậm, giúp hệ thống có cơ hội hồi phục. Nhưng nó cần:

- Quy tắc đóng/mở/half-open và giới hạn số request thăm dò.
- Timeout tại tầng network/query, không chỉ timeout ở HTTP caller.
- Giải phóng permit/connection khi task hoàn tất hoặc thất bại.
- Retry với backoff có jitter và ngân sách tổng, không nhân tải lên nguồn.
- Không retry hàng loạt trên mọi replica cùng một chu kỳ.

Khi cache đang unavailable, “mọi request đi thẳng DB” là một lựa chọn nguy hiểm nếu DB không được thiết kế chịu toàn bộ traffic. Graceful degradation và load shedding là một phần thiết kế khả năng chịu lỗi.

## 13. Stale-while-revalidate: cứu latency nhưng cần hợp đồng độ mới

Một mô hình phổ biến:

- **Fresh TTL:** giá trị có thể trả trực tiếp khi còn mới theo policy.
- **Stale grace:** một khoảng ngắn cho phép trả bản cũ trong khi refresh đang chạy.
- **Absolute stale limit:** giới hạn cứng sau mốc nghiệp vụ nếu có.
- **Refresh loader:** chạy có giới hạn, không nạp cùng key nhiều lần.

Ví dụ bảng chính sách:

| Nhóm dữ liệu | Có được trả stale khi avalanche? | Điều kiện |
| --- | --- | --- |
| Nhãn danh mục giao diện | Có thể | Bản cũ trong ngưỡng cho phép, không có thay đổi quyền quan trọng |
| Gợi ý sản phẩm | Có thể | Có nhãn “gợi ý”, không được dùng để chốt giá/tồn kho |
| Giá hiển thị | Tùy hợp đồng | Bước giao dịch phải xác minh nguồn có thẩm quyền |
| Trạng thái phân quyền | Thường không an toàn | Không dùng bản đã quá hạn để cho phép truy cập |
| Hạn mức thanh toán/chốt đơn | Không dùng stale làm kết quả quyết định | Đọc/transaction có thẩm quyền hoặc fail closed |

**TTL không phải maximum source staleness.** Nếu DB thay đổi ngay sau khi cache được nạp, giá trị có thể cũ rất lâu trước khi đến fresh TTL. Một stale grace 30 giây cộng với TTL 600 giây không chứng minh dữ liệu chỉ cũ 30 giây sau commit.

Khi nguồn lỗi kéo dài, không được giữ stale vô hạn chỉ vì người dùng muốn API phản hồi nhanh. Mọi stale fallback phải có **điều kiện dừng rõ ràng** và được đo bằng stale-served count/age.

### Lưu ý cache L1 và L2

Caffeine L1 có thể nạp giá trị từ Redis L2 lúc Redis gần hết TTL, sau đó cấp một TTL L1 mới. Như vậy dữ liệu gốc được kéo dài tuổi phục vụ. Nếu muốn chặn tuổi entry qua nhiều tầng, phải truyền remaining TTL/deadline thích hợp và không cấp thêm một chu kỳ đầy đủ cho giá trị cũ. Nếu cần chặn độ stale so với DB, phải bổ sung revision/invalidation; remaining TTL chỉ nói về thời hạn Redis.

## 14. Caffeine: variable expiration để rải thời điểm hết hạn

Khi cache được lưu dưới dạng object trong JVM, Caffeine cho phép chính sách expiry tùy biến. Ví dụ minh họa cách tạo TTL ngắn hơn tối đa 10 phút, giảm ngẫu nhiên không quá 60 giây:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

class JitteredExpiry implements Expiry<ProductKey, ProductDto> {
    private static final long MAX_NANOS =
        Duration.ofMinutes(10).toNanos();
    private static final long JITTER_NANOS =
        Duration.ofSeconds(60).toNanos();

    private long nextTtlNanos() {
        long jitter =
            ThreadLocalRandom.current().nextLong(JITTER_NANOS + 1);
        return MAX_NANOS - jitter;
    }

    @Override
    public long expireAfterCreate(
            ProductKey key, ProductDto value, long currentTime) {
        return nextTtlNanos();
    }

    @Override
    public long expireAfterUpdate(
            ProductKey key, ProductDto value,
            long currentTime, long currentDuration) {
        return nextTtlNanos();
    }

    @Override
    public long expireAfterRead(
            ProductKey key, ProductDto value,
            long currentTime, long currentDuration) {
        // Giữ thời hạn còn lại; đọc không kéo dài expiry.
        return currentDuration;
    }
}

Cache<ProductKey, ProductDto> cache = Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfter(new JitteredExpiry())
    .recordStats()
    .build();
```

**Giới hạn của ví dụ:**

- `ProductKey`/`ProductDto` là các kiểu ứng dụng; đây là mã minh họa trong bối cảnh có dependency Caffeine.
- Giá trị `MAX_NANOS` và `JITTER_NANOS` là policy ví dụ, không phải TTL áp dụng cho mọi nhóm dữ liệu.
- Expiry tùy biến chỉ giải quyết rải thời điểm **tại một instance**, không giới hạn tổng số DB load trên toàn cluster.
- Khi cache được put một giá trị v1 cũ do loader hoàn tất muộn, TTL mới có thể làm v1 tiếp tục được trả. Phải bảo vệ revision/generation tại đường populate.
- Cấu hình `maximumSize` bảo vệ số entry, chưa phải ngân sách byte heap; đo size/eviction/GC và cân nhắc weight nếu value chênh kích thước lớn.

## 15. Spring Cache: sync=true giải quyết việc gì?

Spring Cache có thuộc tính `sync=true` trên `@Cacheable` để yêu cầu phối hợp việc nạp cùng key thông qua cache provider hỗ trợ:

```java
@Cacheable(
    cacheNames = "product-details",
    key = "#tenantId + ':' + #productId + ':' + #locale",
    sync = true
)
public ProductDto getProduct(
        String tenantId, String productId, String locale) {
    return productRepository.load(tenantId, productId, locale);
}
```

**Không suy rộng hơn hợp đồng thực tế:**

- Hành vi phối hợp thực sự phụ thuộc `CacheManager` và implementation của cache được chọn. Cần test đúng provider.
- `sync=true` không tạo distributed lock giữa các JVM chỉ vì nhiều service instance cùng trỏ Redis.
- Nó ngăn được một số load trùng theo key nhưng không giới hạn số **key khác nhau** miss cùng lúc.
- Spring Cache không tự đặt TTL jitter, global load budget, stale grace hoặc version fencing.
- Cache key phải đủ tenant, locale, permission scope nếu những yếu tố này ảnh hưởng output; một hit sai tenant nguy hiểm hơn miss storm.

Nếu một bài toán dùng Spring Cache + Redis, có thể cần thêm một **loader coordinator** ở service hoặc gateway để kiểm soát tổng concurrency, QPS và fallback, thay vì trông đợi annotation cache tự bảo vệ database.

## 16. Redis: điều tra expiration và eviction burst

Redis cung cấp nhiều chỉ số giúp phân biệt avalanche do TTL với cache capacity hoặc outage:

```redis
INFO stats
INFO keyspace
INFO memory
INFO clients
PTTL catalog:v4:t42:category-17
```

Các trường hay quan sát gồm:

| Chỉ số | Diễn giải và lưu ý |
| --- | --- |
| `keyspace_hits` và `keyspace_misses` | Tổng số hit/miss của Redis; nên lấy **delta theo thời gian**, không đọc raw counter rồi kết luận |
| `expired_keys` | Tổng số key đã được Redis xử lý là expired; không nhất thiết khớp chính xác số request bắt đầu miss tại từng giây |
| `evicted_keys` | Số key bị loại do maxmemory/eviction; tăng mạnh gợi ý thiếu capacity |
| `used_memory` / `used_memory_rss` | Dataset và process memory; RSS có thể khác vì allocator/buffers |
| `connected_clients`, blocked clients | Dấu hiệu áp lực connection và vận hành |
| `PTTL key` | Thời gian còn lại của một key cụ thể theo ms; `-1` không có expiry, `-2` key không tồn tại |
| Latency Redis, CPU, command rate | Redis có bị quá tải hay vẫn trả miss nhanh? |
| Lượng key theo namespace/tenant | Phân biệt bản dữ liệu cũ, key mới và skew giữa nhóm |

**Cẩn thận khi đo:** đọc `PTTL` nhiều key bằng lệnh trực tiếp cũng tạo tải. Không dùng `KEYS *` trên production để thống kê key hết hạn. Nếu cần kiểm tra phân bố TTL, dùng sampling có ngân sách hoặc một công cụ quét có giới hạn; `SCAN` là cơ chế incremental nhưng không tạo snapshot bất biến.

Khi Redis `INFO stats` cho thấy `expired_keys` tăng, cần so thời điểm với request miss/DB QPS. Một sự cố cache outage có thể làm ứng dụng bỏ qua Redis và gây DB load cao mà Redis **không ghi nhận đầy đủ các miss** trong thời gian unavailable.

## 17. Kịch bản nhiều tầng: Redis khỏe nhưng DB vẫn quá tải

Một hệ thống có 8 instance Spring Boot, mỗi instance có Caffeine L1, dùng chung Redis L2. Nhiều key đang nóng ở L1 được nạp cùng đợt và hết TTL trong cùng phút.

Có ba khả năng:

1. **L1 miss nhưng Redis hit:** giảm tải cho DB; chủ yếu tăng lượt truy cập Redis và serialization.
2. **L1 miss, Redis cũng miss:** request tới DB; nếu nhiều key hết hạn ở cả hai tầng, avalanche nghiêm trọng.
3. **L1 miss, Redis unavailable:** ứng dụng lựa chọn đọc DB trực tiếp; nếu không giới hạn, DB chịu toàn bộ burst.

**Thiết kế bảo vệ:**

- Rải TTL hoặc thời điểm refresh giữa các L1 và trong Redis.
- Khi lấy từ L2, không cấp TTL L1 dài hơn ngân sách có thể chứng minh hợp lệ của value L2.
- Giới hạn total load sau khi L2 miss, không chỉ giới hạn từ L1.
- Dự phòng nguồn cho read path khi Redis unavailable bằng circuit breaker/bulkhead.
- Bảo đảm mỗi tenant không thể chiếm trọn pool refill.
- Khi DB commit thay đổi dữ liệu, invalidation/version phải truyền tới cả các tầng, tránh dùng TTL lớn làm lý do bỏ qua tính đúng đắn.

Nếu Redis là cache dùng chung, một L1 vẫn có thể phục vụ hot key trong outage **nếu giá trị còn đáp ứng hợp đồng độ mới**. Không dùng lại dữ liệu đã hết quyền truy cập hoặc quá hạn chỉ để bảo vệ availability.

## 18. Chống avalanche khi invalidation hàng loạt

Có những trường hợp việc xóa đồng thời là **đúng đắn**: chẳng hạn cấu hình phân quyền bị thay đổi hoặc một dataset mới được publish. Không thể chỉ kéo TTL dài thêm để tránh đợt miss.

Thay vì xóa toàn bộ và để các request dồn DB, có thể:

1. **Versioned key/generation:** reader mới dùng namespace mới; dữ liệu cũ hết hạn theo policy. Chuẩn bị warm-up cho hot key của generation mới.
2. **Invalidate theo phạm vi thực sự bị ảnh hưởng:** tránh xóa mọi tenant khi chỉ một tenant đổi.
3. **Rollout nhiều giai đoạn:** chuyển một tỷ lệ traffic sang namespace mới và theo dõi DB QPS.
4. **Rate-limited backfill:** dựng dần cache mới trước khi chuyển toàn bộ traffic, nhưng chỉ publish từ phiên bản nguồn đúng.
5. **Bounded load + fallback:** khi nguồn vượt ngân sách, giảm tốc hoặc từ chối có kiểm soát.
6. **Giữ các phiên bản bất biến cần thiết:** không xóa key cũ ngay nếu rollback hoặc lịch sử vẫn sử dụng chúng; điều này là quyết định vòng đời riêng.

**Không dọn namespace cũ bằng lệnh quét/xóa rộng đúng lúc đang chuyển traffic**, nếu điều đó tạo thêm miss và làm nguồn quá tải. Quản lý release, invalidation, warm-up và cleanup phải được phối hợp.

## 19. Ranh giới đúng đắn: stampede protection không tạo consistency

Ngăn nhiều request cùng gọi nguồn không bảo đảm kết quả được nạp **đúng phiên bản**.

Timeline:

```text
t0   Cache miss K; loader A đọc source revision 10
t1   Writer commit revision 11; invalidate K
t2   Loader A hoàn tất muộn, put revision 10 kèm TTL mới
t3   Các request sau hit revision 10, không gọi nguồn
```

Single-flight thậm chí khiến nhiều request **cùng nhận một kết quả cũ** nếu công việc đang chạy đã đọc snapshot lỗi thời. Các biện pháp cần đi cùng nhau:

- Key đủ tenant/locale/rulesVersion và các dependency ảnh hưởng output.
- Invalidation sau commit, với outbox/event nếu không được mất tín hiệu.
- Chặn loader/refresh cũ publish bằng revision/generation hoặc fencing phù hợp.
- Đường đọc xác minh minimum accepted revision ở nơi cần read-your-writes.
- Stale fallback chỉ dành cho dữ liệu được phép, có hạn và có cách phát hiện đã vượt hạn.

**Ưu tiên:** với phân quyền, số dư, chốt đơn hoặc tồn kho quyết định giao dịch, nguồn/transaction có thẩm quyền quan trọng hơn tỷ lệ cache hit và khả năng tránh timeout.

## 20. Phối hợp bảo vệ theo nhiều tầng

Một chiến lược khả thi có thứ tự ra quyết định:

```mermaid
flowchart TD
    A["Request với cache key chính xác"] --> B{"Fresh cache hit?"}
    B -- "Có" --> C["Trả giá trị hợp lệ"]
    B -- "Không" --> D{"Đang có in-flight load cho key?"}
    D -- "Có" --> E["Join load với deadline của request"]
    D -- "Không" --> F{"Còn budget nguồn / permit?"}
    F -- "Có" --> G["Bắt đầu load có timeout"]
    G --> H{"Source data hợp lệ và đúng revision?"}
    H -- "Có" --> I["Publish có version guard + TTL jitter"]
    I --> C
    H -- "Không" --> J["Fallback hoặc lỗi theo hợp đồng"]
    F -- "Không" --> K{"Có stale được phép?"}
    K -- "Có" --> L["Trả stale trong ngưỡng, không tái cấp TTL vô hạn"]
    K -- "Không" --> J
    E --> H
```

Lưu ý sơ đồ mang tính khái niệm: nhánh join in-flight nhận kết quả/exception của load đã chạy; nó không được publish cùng kết quả một lần nữa. Các deadline và timeout của request chờ **không nên hủy nhầm công việc chung** đang được request khác sử dụng.

Khi không còn permit và chỉ có giá trị cũ **quá hạn**, không được trả stale trái hợp đồng. Hệ thống phải chấp nhận phản hồi lỗi có chủ đích để tránh sai dữ liệu.

## 21. SLO, metric và cảnh báo

Avalanche được phát hiện tốt nhất qua **tương quan nhiều chỉ số** hơn là một biểu đồ hit rate.

| Metric | Câu hỏi cần trả lời |
| --- | --- |
| `cache_hits_total / cache_misses_total` | Miss rate thay đổi bao nhiêu trong 1–10 giây? |
| `cache_expired_total` | Nhiều entry có đến hạn cùng lúc không? |
| `cache_evicted_total` | Có eviction storm do capacity không? |
| `cache_load_started_total` | Có bao nhiêu công việc nạp thực sự bắt đầu? |
| `cache_inflight_loads` | Bao nhiêu key đang được nạp đồng thời? |
| `cache_coalesced_waiters_total` | Single-flight đang gom bao nhiêu request cùng key? |
| `cache_load_rejected_total` | Bao nhiêu miss không được cấp permit hoặc bị load shedding? |
| `cache_load_queue_wait_seconds` | Job đang chờ executor/source bao lâu? |
| `cache_load_duration_seconds` | Thời gian nạp key p50/p95/p99 |
| `db_query_qps / db_active_connections` | Nguồn có gần vượt safe budget không? |
| `db_timeout_total / retry_total` | Sự cố có gây retry amplification không? |
| `api_latency_p95/p99 / error_rate` | Người dùng thấy độ trễ và lỗi bao nhiêu? |
| `stale_served_total / stale_age_seconds` | Có đánh đổi tính đúng đắn để giảm tải không? |
| `cache_memory / eviction / cardinality` | Capacity có đang là nguyên nhân sâu xa không? |

Với Redis, `expired_keys` và `evicted_keys` là counter ở cấp server, không mặc định tách theo cache name. Với Caffeine, một số stats sẵn có nhưng queue wait, rejected loads hoặc stale age thường phải instrument trong service.

**Tránh metric label theo raw key**, user ID hoặc query string; cardinality cao gây tốn bộ nhớ hệ thống quan sát và có thể lộ dữ liệu nhạy cảm.

### SLO ví dụ

- p99 latency của endpoint đọc không vượt 500 ms trong tải đã công bố.
- Khi 70% key đồng thời miss, DB refill QPS vẫn dưới ngân sách an toàn 2.000/s.
- Tỷ lệ request bị quá tải được xử lý bằng fallback/503 rõ ràng, không làm cạn connection pool.
- Giá trị stale chỉ được trả cho nhóm dữ liệu đã cho phép và không vượt giới hạn độ mới.

Đây là các ngưỡng **minh họa**, phải hiệu chỉnh theo hệ thống thật. Nên có cảnh báo trước khi DB connection saturation, timeout và retry cùng tăng mạnh.

## 22. Kiểm thử avalanche bằng tình huống có kiểm soát

Chỉ test một hot key không đủ. Cần tạo **nhiều key khác nhau cùng miss** dưới lưu lượng có giới hạn để đo cơ chế bảo vệ.

| Kịch bản | Cách tạo trong môi trường test | Điều cần kiểm chứng |
| --- | --- | --- |
| Hàng nghìn key cùng TTL | Nạp 10.000 key trong một khoảng ngắn, cho hết hạn đồng thời | Đỉnh load nguồn, queue và p99 |
| TTL jitter | Nạp cùng tập key với TTL rải | Phân bố expire, mức giảm miss burst |
| Nhiều key cold sau release | Chuyển sang keyfmt-v2 chưa có dữ liệu | Warm-up/rollout và source budget |
| Single-flight cùng key | Gửi 100 request đồng thời cho một hot key | Số load thực tế trong mỗi instance |
| Nhiều key khác nhau | Gửi request cho 5.000 key cùng miss | Global concurrency cap có hoạt động? |
| Redis unavailable | Chặn Redis trong một phần bài test | Không chuyển toàn bộ traffic thẳng DB ngoài ngân sách |
| Redis memory đầy | Ép eviction trong môi trường riêng | Nhận diện miss do eviction, không nhầm TTL |
| DB chậm 10 lần | Fault injection vào loader | Deadline, queue bound và circuit breaker hoạt động |
| Stale fallback | Ngừng upstream khi cache có bản cũ | Chỉ nhóm dữ liệu được phép trả stale |
| Writer update giữa load | Commit revision mới trước khi loader cũ hoàn tất | Không publish revision cũ |
| Nhiều replica | Chạy N instance cùng miss tập key | Tổng DB QPS vẫn dưới budget cluster |
| Tenant traffic đột biến | Một tenant tạo rất nhiều key mới | Quota/bulkhead bảo vệ tenant khác |
| Phục hồi sau sự cố | Cho DB/Redis hoạt động trở lại | Warm-up không tạo sóng tải thứ hai |

**Quy tắc an toàn thử tải:** đặt giới hạn RPS, thời gian, số key và cơ chế dừng. Không gây cache flush hoặc tạo tải đột biến trên production chỉ để mô phỏng avalanche.

### Đo đúng tác dụng của từng biện pháp

So sánh ít nhất ba cấu hình trên cùng workload:

1. TTL cố định, không điều tiết.
2. TTL jitter + single-flight theo key.
3. TTL jitter + single-flight + global load budget và fallback phù hợp.

Ghi đồng thời miss burst, p95/p99, DB QPS, in-flight loads, request error/stale và memory. Nếu chỉ đo hit rate trung bình, có thể bỏ qua chính lợi ích bảo vệ khi nguồn gặp đỉnh.

## 23. Runbook khi avalanche đang xảy ra

Khi thấy DB QPS và API latency cùng tăng:

1. **Xác nhận dấu hiệu:** hit/miss theo cửa sổ ngắn, expired/evicted counters, lỗi Redis, deploy mới, invalidation hàng loạt, cache key version.
2. **Phân loại nguyên nhân:** TTL đồng loạt, Redis outage, cache lạnh, eviction hoặc source slowdown; một sự cố có thể có nhiều nguyên nhân.
3. **Bảo vệ nguồn trước:** kích hoạt rate limit, bulkhead, queue bound, load shedding và circuit breaker đã chuẩn bị.
4. **Kiểm soát retry:** giảm retry đồng loạt, dùng backoff/jitter, ngăn các request hết deadline vẫn tiếp tục tạo tải.
5. **Chỉ trả stale theo chính sách:** dữ liệu hiển thị có thể degrade; quyết định thanh toán/phân quyền phải theo nguồn hoặc fail closed.
6. **Tạm dừng các tác nhân tạo thêm miss:** bulk invalidation không bắt buộc, warm-up quá nhanh, cleanup namespace đang chạy.
7. **Phục hồi có điều tiết:** làm nóng hot key theo batch, tăng dần traffic, không bật tất cả loader cùng lúc.
8. **Theo dõi hậu quả:** DB connection, p99, Redis memory, cache hit recovery và stale age; chỉ gỡ giới hạn khi nguồn đã ổn định.
9. **Điều tra gốc rễ:** TTL histogram, thay đổi key format, sai capacity, cron trùng nhịp, lỗi event hay thiếu per-tenant quota.

Không nên tăng timeout một cách mù quáng. Timeout dài hơn khi nguồn vốn quá tải có thể chỉ giữ thêm thread, connection và queue, khiến sự cố kéo dài.

## 24. Bài thực hành: bảo vệ API danh mục đa tenant

Một dịch vụ danh mục có:

- Lưu lượng giờ cao điểm 12.000 request/giây.
- Redis L2 với 240.000 key, nhiều key được warm-up cùng lúc; TTL cố định 10 phút.
- 12 replica Spring Boot, mỗi replica có Caffeine L1.
- Bình thường 90% request được phục vụ từ cache (tổng L1/L2), tức khoảng 1.200 request/giây cần nguồn.
- Database có thể phục vụ ổn định tối đa 3.000 query cache-refill/giây sau khi trừ tải nghiệp vụ khác.
- Khi các key cùng expire, tổng miss rate tăng lên 60% trong một khoảng ngắn.
- Một số category có thể cũ tối đa 30 giây sau cập nhật nguồn; giá sản phẩm khi chốt đơn phải xác minh nguồn có thẩm quyền.

### Câu hỏi

1. Tải nguồn lý thuyết từ cache miss là bao nhiêu trong trạng thái bình thường và lúc avalanche?
2. Đỉnh miss sau expiry gấp mấy lần tải bình thường và bao nhiêu lần safe budget 3.000 QPS?
3. Nếu rải hạn hết 240.000 key trong 120 giây, trung bình có bao nhiêu key đến hạn mỗi giây khi giả định phân bố đều? Vì sao kết quả không phải DB QPS chính xác?
4. Nếu Caffeine dùng single-flight cho mỗi key, liệu đã đủ bảo vệ database chưa?
5. Thiết kế giới hạn tổng load khi có 12 replica và database chỉ dành 3.000 QPS cho refill.
6. Chọn chính sách stale cho danh mục và cho quyết định chốt đơn; TTL 10 phút có đáp ứng độ mới 30 giây sau update không?
7. Khi Redis failover khiến request bỏ qua cache, ứng dụng nên phản hồi thế nào để tránh DB sụp đổ?
8. Hãy chọn ít nhất tám metric và ba test để chứng minh phương án đã giảm avalanche.

### Đáp án gợi ý

**Câu 1 — QPS:**

\[
Q_{\text{normal}}=12.000\times(1-0{,}90)=1.200/s
\]

\[
Q_{\text{avalanche}}=12.000\times0{,}60=7.200/s
\]

**Câu 2 — Tỷ lệ:** avalanche tạo tải nguồn gấp **6 lần** bình thường và **2,4 lần** ngân sách an toàn 3.000 QPS.

**Câu 3 — Phân tán thời điểm hết hạn:**

\[
240.000/120=2.000\ \text{key/s}
\]

Đó là số key *đến hạn trung bình* theo giả định, không phải lượng load DB thực. Một key lạnh có thể không được đọc lại; một hot key có thể gây nhiều request đồng thời; ngoài ra còn có baseline miss không liên quan expiry. Cần đo workload và thêm giới hạn QPS.

**Câu 4 — Single-flight:** chỉ giảm truy vấn trùng cho **cùng key trong phạm vi cache instance**, không chặn hàng nghìn key khác nhau và không tự phối hợp tất cả replica.

**Câu 5 — Ngân sách:** dùng global refill QPS budget dưới 3.000, dành headroom cho workload khác và burst. Nếu chỉ đặt per-replica limit, phải tính nhân 12 khi tất cả replica chạy; có thể kết hợp quota per-tenant, bounded concurrency, load shedding và cơ chế điều phối phân tán phù hợp.

**Câu 6 — Freshness:** TTL 10 phút không bảo đảm 30 giây sau DB update. Cần event invalidation/revision hoặc read path xác minh nguồn trong giới hạn. Trả stale danh mục chỉ trong điều kiện đã cho phép; bước chốt đơn không dùng giá/tồn kho stale làm quyết định.

**Câu 7 — Redis outage:** không đẩy toàn bộ 12.000 request/s xuống DB nếu DB chỉ chịu 3.000 QPS refill. Giới hạn tải, dùng local cache còn hợp lệ, fallback có chủ đích hoặc fail fast; phục hồi dần và monitor nguồn.

**Câu 8 — Metric/test:** cache hit/miss theo cửa sổ ngắn, expired/evicted, in-flight loads, coalesced waiters, rejected loads, DB QPS/connections, request p95/p99, timeout/retry, memory và stale age. Test đồng loạt expire 10.000 key, nhiều key miss cùng lúc trên 12 replica, Redis unavailable, DB chậm và loader cũ hoàn tất sau commit.

## 25. Checklist triển khai chống cache avalanche

- [ ] Đã phân biệt nhiều key cùng miss với một hot key bị stampede.
- [ ] Có số liệu peak RPS, baseline hit rate và safe load budget của nguồn.
- [ ] Biết các key được tạo cùng nhịp do warm-up, cron, rollout hoặc bulk invalidation.
- [ ] TTL jitter có phân bố được đo và không vượt hard expiry nếu đó là yêu cầu.
- [ ] Có kế hoạch warm-up/refresh hot key theo batch và giới hạn QPS.
- [ ] Có single-flight cho cùng key với phạm vi rõ ràng.
- [ ] Có global/per-tenant limit cho các key khác nhau đồng thời miss.
- [ ] Thread pool và queue hữu hạn; có timeout, backoff, circuit breaker và load shedding.
- [ ] Redis outage không dẫn tới bypass toàn bộ traffic không có giới hạn.
- [ ] TTL, eviction và cache key version được đánh giá cùng capacity planning.
- [ ] Stale fallback có whitelist dữ liệu, hạn sử dụng và tiêu chí dừng.
- [ ] Có revision/generation guard để ngăn loader cũ đặt lại TTL cho giá trị lỗi thời.
- [ ] Có cơ chế phối hợp L1 Caffeine, Redis L2 và Spring Cache thật sự được kiểm thử.
- [ ] Có metric về miss burst, DB QPS, load concurrency, error, latency và stale age.
- [ ] Đã thử cả cold start, hàng loạt expiry, invalidation, Redis outage và rollout version mới.
- [ ] Có runbook, ngưỡng tạm dừng warm-up/invalidation và quy trình phục hồi có điều tiết.

## Kết luận

**Cache avalanche là sự kiện nhiều cache key mất hiệu lực trong một thời gian ngắn, khiến tải đọc/tính dữ liệu đổ dồn xuống nguồn phía sau.** Nó khác với stampede của một hot key: giảm load trùng cho từng key là cần thiết nhưng chưa đủ khi hàng nghìn key độc lập cùng miss.

Một kiến trúc chịu tải tốt kết hợp **TTL jitter, refresh/warm-up có điều tiết, single-flight theo key, global load budget, backpressure, fallback đúng ngữ nghĩa và đo lường theo thời gian ngắn**. Bên cạnh đó, TTL/eviction và khả năng phục hồi chỉ có ý nghĩa khi cache key đúng, invalidation/revision bảo vệ dữ liệu không bị stale quá hạn, và hệ thống không dùng giá trị cache thay cho nguồn có thẩm quyền trong quyết định quan trọng.

Khi áp dụng Caffeine, Redis và Spring Cache, hãy xác minh bằng thử tải nhiều key và tình huống lỗi thực tế: giảm đỉnh DB QPS, ổn định p95/p99, giữ bộ nhớ/queue trong ngân sách và không đánh đổi tính đúng đắn hoặc độ mới để đạt hit rate cao.
