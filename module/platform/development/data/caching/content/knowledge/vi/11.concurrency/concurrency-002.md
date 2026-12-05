# Vì sao kiểm tra rồi ghi có thể thực hiện nhiều lần tải nguồn

> **Chương:** Đồng thời  
> **Module:** `DATA_CACHING`

## 1. Một cache miss không có nghĩa chỉ có một lần truy vấn nguồn

Giả sử ứng dụng bán hàng lưu thông tin sản phẩm ở Redis để giảm độ trễ của API `GET /products/P42`. Khi cache không chứa sản phẩm, service sẽ đọc database rồi điền vào cache:

```text
value = cache.get(key)
if value == null:
    value = database.load(key)
    cache.put(key, value)
return value
```

Luồng này trông hợp lý khi chạy một request. Nhưng khi **hai hoặc nhiều request cùng đọc một key tại gần như cùng thời điểm**, cả hai có thể nhìn thấy cache miss **trước khi** bất kỳ request nào ghi được kết quả vào cache. Kết quả là hai request đều gọi database và đều `put` cùng một giá trị.

Đây là bài toán **check-then-act / check-then-write**: hành động tiếp theo được quyết định dựa trên trạng thái đã kiểm tra, nhưng trạng thái đó có thể thay đổi trước lúc hành động. Trong caching, race này thường gây **duplicate loads** hoặc **cache stampede** khi số request đồng thời lớn.

Trong module **DATA_CACHING**, mục tiêu giảm độ trễ và tải nguồn phải đi cùng tính đúng đắn, độ mới và dung lượng. Vì vậy, ngoài cache key, TTL, eviction, invalidation và chiến lược đọc/ghi, cần kiểm soát **số lần nạp nguồn trùng nhau** khi sử dụng Caffeine, Redis, Spring Cache hoặc nhiều instance ứng dụng.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mô tả chính xác cách race giữa `get` và `put` khiến nhiều request cùng nạp nguồn.
2. Phân biệt **thread-safe operations** với **atomic read–load–publish**.
3. Hiểu khái niệm **single-flight/request coalescing**, phạm vi một JVM và phạm vi phân tán.
4. Áp dụng `LoadingCache.get` / atomic loader cho Caffeine; xác định giới hạn của Spring `@Cacheable(sync = true)`.
5. Phác thảo giải pháp Redis nhiều instance với khóa có thời hạn, double-check, timeout, token và xử lý lỗi.
6. Tránh ghi giá trị cũ sau khi dữ liệu nguồn thay đổi, và giới hạn tải nguồn khi hàng nghìn **key khác nhau** cùng miss.
7. Đo số lần nạp trùng, p95/p99, tải nguồn, tỷ lệ lỗi và memory/connection pressure.

## 2. Race cơ bản: hai request cùng thấy miss

Giả sử cache ban đầu không chứa `product:P42`; A và B là hai request độc lập:

| Thời điểm | Request A | Request B | Trạng thái cache |
| --- | --- | --- | --- |
| `t0` | `GET product:P42` → miss | | Không có key |
| `t1` | | `GET product:P42` → miss | Vẫn không có key |
| `t2` | Gửi truy vấn DB | | Chưa có kết quả |
| `t3` | | Gửi truy vấn DB | Chưa có kết quả |
| `t4` | DB trả `v7`, A `SET` cache | | Có `v7` |
| `t5` | | DB trả `v7`, B `SET` cache | Có `v7` |

Có **2 cache miss và 2 lần đọc DB**, dù chỉ cần nạp một lần để làm đầy cache. Lưu lượng tăng làm hàng trăm request có thể cùng vào khoảng trống giữa `GET` và `SET`.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Cache
    participant DB as Nguồn dữ liệu
    A->>C: GET P42
    C-->>A: Miss
    B->>C: GET P42
    C-->>B: Miss
    par Nạp đồng thời
        A->>DB: load(P42)
        DB-->>A: v7
    and
        B->>DB: load(P42)
        DB-->>B: v7
    end
    A->>C: PUT P42=v7
    B->>C: PUT P42=v7
    Note over A,B: Nguồn đã bị truy vấn 2 lần
```

### 2.1. Vì sao cache thread-safe vẫn gặp vấn đề?

Redis xử lý từng lệnh theo semantics nguyên tử của chính nó. Các thao tác đơn lẻ như `GET` và `SET` có thể thực thi an toàn, nhưng **hai lệnh không tự hợp thành một transaction bao trùm thao tác đọc database**.

Tương tự, một `ConcurrentHashMap` có `get` và `put` thread-safe vẫn không làm **chuỗi** `get → load DB → put` trở thành nguyên tử. A và B đều có thể nhận `null` trong những thời điểm khác nhau, rồi cùng load.

Đây là khác biệt:

- **Từng thao tác an toàn khi đồng thời:** cấu trúc dữ liệu không bị hỏng.
- **Cả quá trình chỉ nạp một lần cho key:** phải có cơ chế điều phối từ lúc quyết định tải đến khi công bố kết quả.

### 2.2. Số bản sao cache không được dùng làm đồng bộ

Nếu một key chỉ có một phiên bản `v7` thì hai lần tải có thể cho **cùng dữ liệu**. Nhưng việc đó vẫn tốn CPU, kết nối DB, network và thời gian chờ. Nguy hiểm hơn, nếu nguồn thay đổi trong lúc các loader chạy, A có thể nhận `v7` và B nhận `v8`, rồi thứ tự `put` muộn có thể khiến cache giữ `v7`.

Vì vậy vấn đề có hai mặt:

1. **Hiệu năng:** duplicate loads, cache stampede, timeout nguồn.
2. **Tính đúng đắn:** một loader cũ có thể ghi đè kết quả mới hơn khi thiếu version/invalidation guard.

## 3. Cache stampede có thể lớn đến mức nào?

Giả sử một hot key được đọc **1.000 request/giây**, thời gian đọc nguồn trung bình **150 ms**, và trong một khoảng ngắn key bị hết hạn hoặc vừa bị xóa. Nếu mỗi request miss đều gọi nguồn, trong khoảng 150 ms trước khi lần nạp đầu tiên hoàn thành, có thể có xấp xỉ:

```text
Miss đồng thời sơ bộ ≈ 1.000 request/s × 0,15 s = 150 request
```

Đây là mô hình đồng đều, không phải cam kết tải thực tế. Một burst có thể khiến số request đồng thời cao hơn. Nếu DB nhận 150 truy vấn trùng cho cùng sản phẩm, latency nguồn có thể tăng, kéo dài cửa sổ miss và tạo thêm truy vấn: **vòng khuếch đại**.

### 3.1. Minh họa sự khuếch đại

```mermaid
flowchart TD
    A[Hot key hết hạn hoặc bị eviction] --> B[Nhiều request cùng thấy cache miss]
    B --> C[Mỗi request gọi nguồn]
    C --> D[Connection pool / CPU nguồn tăng tải]
    D --> E[Truy vấn lâu hơn, tăng timeout]
    E --> F[Cửa sổ chưa có cache entry kéo dài]
    F --> B
```

Đặc biệt nguy hiểm khi:

- Một đợt triển khai làm **cache local lạnh** đồng loạt.
- Nhiều key được nạp cùng lúc và hết TTL gần như đồng thời.
- Invalidation sau thay đổi dữ liệu phổ biến khiến nhiều người dùng đọc lại ngay.
- Một Redis instance hoặc mạng bị lỗi khiến toàn bộ traffic rơi về database.
- Lỗi nguồn làm loader thất bại, nên không có giá trị hợp lệ được cache để chặn lượt miss tiếp theo.

TTL dài có thể giảm số lần cache miss, nhưng **không giải quyết race cho lần miss xảy ra**, đồng thời có thể làm bản cũ tồn tại quá lâu. Cần tách vấn đề **tần suất miss** và **số lần tải nguồn trên mỗi đợt miss**.

## 4. Cách tránh tải trùng trong một JVM: single-flight

**Single-flight** (còn gọi request coalescing) nghĩa là trong một phạm vi đồng bộ xác định, nhiều request cùng muốn tải **một key** được ghép vào **một công việc đang chạy**. Một request làm leader gọi nguồn; những request khác đợi kết quả tương ứng thay vì tự gọi nguồn.

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Loading cache
    participant DB as Database
    A->>C: get(P42)
    C->>DB: load(P42) - leader
    B->>C: get(P42)
    Note over C: B chờ kết quả load cùng key
    DB-->>C: v7
    C-->>A: v7
    C-->>B: v7
    Note over A,B: Chỉ một lần load P42 trong phạm vi cache này
```

**Lợi ích:** giảm duplicate loads trên hot key, bảo vệ nguồn và tránh nhiều lượt `put` cạnh tranh nhau. **Chi phí:** request follower phải chờ kết quả, và cả nhóm có thể chịu lỗi của cùng một loader. Hơn nữa, single-flight cùng key không giới hạn số **key khác nhau** được nạp đồng thời.

### 4.1. Caffeine `LoadingCache`

Caffeine là cache trong JVM hỗ trợ loader cho `get(key)`:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;

import java.time.Duration;

public final class ProductReadService {
    private final LoadingCache<String, ProductView> products;

    public ProductReadService(ProductRepository repository) {
        this.products = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(30))
            .recordStats()
            .build(productId -> repository.loadView(productId));
    }

    public ProductView findById(String productId) {
        return products.get(productId);
    }
}
```

`ProductView` và `ProductRepository` là các kiểu của ứng dụng; repository phải được implement với timeout và quy tắc đọc nguồn phù hợp. Khi nhiều thread cùng gọi `get("P42")` trên **cùng một LoadingCache instance**, Caffeine phối hợp việc tải key đó thay vì mỗi thread tự load.

Một số chi tiết quan trọng:

- `LoadingCache` có cơ chế nạp khi miss, không buộc service viết cặp `getIfPresent`/`put`.
- Nếu key đang được load, request khác cùng key có thể chờ kết quả thay vì gọi repository lần nữa.
- Nếu source load lỗi, caller nhận lỗi theo API; không tự giả định exception sẽ được cache như một giá trị.
- Caffeine không lưu `null` như một entry bình thường. Nếu nguồn không có bản ghi, cần định nghĩa `Optional`/negative caching nếu muốn tránh lặp load cho 404.
- `maximumSize` giới hạn entry, `expireAfterWrite` giới hạn tuổi theo thời gian; chúng **không thay thế** timeout hoặc giới hạn loader.
- Một JVM có một cache local; **JVM khác có cache khác**, không được gộp vào cùng single-flight.

### 4.2. Vì sao `getIfPresent` rồi `put` vẫn sai ngay cả với Caffeine?

```java
ProductView getProduct(String id) {
    ProductView cached = cache.getIfPresent(id);
    if (cached != null) {
        return cached;
    }

    ProductView loaded = repository.loadView(id);
    cache.put(id, loaded);
    return loaded;
}
```

Đoạn mã trên dùng hai thao tác an toàn, nhưng **khoảng trống giữa chúng vẫn tồn tại**. Nên dùng `LoadingCache.get` hoặc loader atomic do cache provider hỗ trợ, thay vì tự ghép cặp.

### 4.3. Atomic map computation và giới hạn sử dụng

Với `ConcurrentHashMap.computeIfAbsent`, việc tính giá trị cho cùng key được điều phối theo hợp đồng của cấu trúc map; Caffeine `Cache.get(key, mappingFunction)` cũng cung cấp lookup-and-compute nguyên tử cho key trong cache instance.

```java
ProductView getProduct(String id) {
    return cache.get(id, repository::loadView);
}
```

Đây là ví dụ Caffeine `Cache<K,V>.get(K, Function)`, không phải Redis `GET`. Hàm loader vẫn cần có deadline, không gọi chính cache/key theo cách đệ quy nguy hiểm, và không làm tác vụ không idempotent nếu thực thi lại có thể gây side effect.

Trong map computation đồng bộ, thao tác nạp chậm có thể giữ những request khác đang đợi key; không nên đặt các công việc dài hoặc dễ deadlock trong đoạn computation mà không kiểm soát.

### 4.4. Không khóa toàn bộ cache để tải một key

Một giải pháp đơn giản nhưng kém hiệu quả là dùng một global mutex quanh mọi lượt cache miss:

```text
lock(globalCacheLock)
if cache miss: load from DB
unlock(globalCacheLock)
```

Điều này làm **key P42 chặn cả key P99** không liên quan. Thay vào đó ưu tiên coalescing **theo key**, rồi kết hợp giới hạn tổng số loader đồng thời qua semaphore/bulkhead. Hai mục tiêu khác nhau:

- **Per-key single-flight:** giảm các lần nạp trùng cùng key.
- **Global concurrency limit:** ngăn 10.000 key khác nhau cùng miss làm quá tải nguồn.

## 5. Nhiều instance: khóa trong JVM không đủ

Giả sử hệ thống chạy **bốn JVM Spring Boot**, mỗi JVM có một Caffeine `LoadingCache` riêng. Khi cả bốn JVM cùng miss `P42`, mỗi cache local có thể chọn một leader và tất cả **bốn leader vẫn cùng gọi database**.

```text
JVM A  LoadingCache(P42) ─┐
JVM B  LoadingCache(P42) ─┤
JVM C  LoadingCache(P42) ─┼──→ Database, có thể nhận 4 lần load P42
JVM D  LoadingCache(P42) ─┘
```

Không có lỗi trong Caffeine ở ví dụ này: phạm vi single-flight **chỉ là từng cache instance**. Tương tự, `synchronized`, `ReentrantLock` hay `ConcurrentHashMap` trong JVM A không bảo vệ tiến trình B.

### 5.1. Redis dùng chung cũng chưa tự gộp loader

Các ứng dụng có thể cùng tra một key qua Redis:

```text
A: GET product:P42 → nil
B: GET product:P42 → nil
A: đọc DB
B: đọc DB
A: SET product:P42
B: SET product:P42
```

Một Redis cache chung **chia sẻ giá trị sau khi nó đã được ghi**, nhưng lệnh `GET` trả miss không tự tạo một loader duy nhất. Cần thêm **coordination tại ứng dụng hoặc một hệ thống hỗ trợ single-flight phân tán** nếu workload thực sự đòi hỏi.

## 6. Một mẫu điều phối miss qua Redis

Mục tiêu: chỉ một ứng dụng được quyền thử load cho key trong một cửa sổ; các ứng dụng khác **đợi có giới hạn**, kiểm tra lại cache và tránh đồng thời gửi toàn bộ truy vấn vào nguồn.

### 6.1. Luồng leader và follower

```mermaid
flowchart TD
    A[GET data key] --> B{Cache hit?}
    B -- Có --> C[Trả entry theo hợp đồng]
    B -- Miss --> D[Thử lấy quyền load với SET lock NX PX]
    D --> E{Lấy được lock?}
    E -- Có: leader --> F[Đọc lại cache sau khi có lock]
    F --> G{Đã có entry?}
    G -- Có --> H[Trả entry, release lock]
    G -- Không --> I[Load nguồn có deadline]
    I --> J[Ghi cache có bảo vệ version/TTL]
    J --> K[Release lock bằng token của mình]
    K --> L[Trả kết quả hợp lệ]
    E -- Không: follower --> M[Đợi với jitter và deadline]
    M --> N[Kiểm tra lại cache hoặc retry quyền load có giới hạn]
    N --> B
```

Khóa là **tối ưu hóa điều phối**, không tự biến DB và Redis thành một transaction nhất quán mạnh. Cần kiểm tra mọi lỗi mạng, timeout, TTL lock và trường hợp leader chết.

### 6.2. Tạo khóa có lease

Redis hỗ trợ:

```redis
SET load-lock:product:P42 <unique-token> NX PX 5000
```

Trong đó:

- `NX`: chỉ ghi nếu lock key chưa tồn tại.
- `PX 5000`: lock có thời hạn 5 giây trong ví dụ, tránh bị giữ mãi nếu leader chết.
- `unique-token`: token ngẫu nhiên đủ mạnh/độc nhất cho **mỗi lần giành lock**, dùng để tránh release nhầm lock của người khác.

**Đừng chỉ dùng `DEL lockKey` để thả khóa**. Một leader có thể hết lease, một leader khác nhận lock mới; leader cũ gọi `DEL` sẽ vô tình xóa lock mới.

Trên Redis hỗ trợ script, một mẫu unlock là **so sánh token và xóa atomically**:

```lua
-- KEYS[1] = lock key; ARGV[1] = token của leader hiện tại
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Script này giúp tránh xóa lock của leader khác, nhưng không ngăn **leader cũ ghi dữ liệu sau khi lease hết**. Nếu có thay đổi nguồn trong khi load, phải kiểm soát thứ tự bằng version/generation, fencing hoặc conditional cache write.

### 6.3. Vì sao double-check sau khi giành khóa?

Giả sử A nhận lock trước và nạp `P42`; B chờ. Đến khi B giành được lock, cache đã có giá trị. Nếu B **không tra lại cache**, B lại đọc DB không cần thiết dù hệ thống đã phối hợp.

Thứ tự đúng:

```text
1. get key → miss
2. acquire per-key load lock
3. get key lần nữa (double-check)
4. chỉ load nguồn nếu lần 3 vẫn miss
5. publish có TTL/version guard
6. release lock bằng token
```

Tất cả bước cần xử lý thời hạn: đọc Redis sau khi lock cũng có thể lỗi; không giữ lock quá lâu để chờ mạng vô hạn.

### 6.4. Follower đợi bao lâu?

Follower không được spin `GET` liên tục trong vòng lặp bận:

- Đợi với backoff ngắn và jitter; có thể kết hợp thông báo nếu thiết kế hỗ trợ.
- Dùng **deadline theo request** và giới hạn tổng số vòng thử; request vượt deadline phải xử lý theo hợp đồng (timeout, trả lỗi hoặc fallback được cho phép).
- Không cho tất cả follower đồng loạt fallback DB lúc hết 5 giây, vì sẽ tái tạo stampede ở thời điểm khác.
- Nếu có dữ liệu cũ và nghiệp vụ **cho phép stale**, cân nhắc stale-while-revalidate với hard TTL rõ ràng, không phục vụ stale tùy tiện.

### 6.5. Leader mất kết nối hoặc load lâu hơn lease

Một mẫu lỗi quan trọng:

```text
T0: A lấy lock có lease 5s
T1: A bắt đầu đọc DB, mất 7s
T5: lock hết hạn, B lấy lock mới
T6: B đọc DB v8 và ghi cache v8
T7: A nhận DB v7 từ replica chậm rồi ghi cache v7  ← ghi lùi
```

Đây không chỉ là duplicate load mà còn là lỗi nhất quán. **Token của khóa chỉ giúp xác minh quyền unlock; nó không tự chặn một writer cũ ghi muộn.** Cần kiểm tra generation/fencing token hoặc version nguồn bằng cách ghi cache có điều kiện nguyên tử, đồng thời xác định mọi writer đều đi qua cùng protocol.

Nếu dùng fencing token **tăng đơn điệu theo thứ tự cấp quyền**, nơi nhận ghi phải từ chối token thấp hơn token đã chấp nhận; một UUID ngẫu nhiên dùng cho unlock **không phải fencing token có thứ tự**. Nếu dữ liệu nguồn có version tin cậy, có thể dùng version của bản ghi để chặn ghi lùi; vẫn phải xử lý trường hợp invalidation xóa cả version guard khỏi cache.

### 6.6. Distributed lock không bảo đảm đúng tuyệt đối

Redis lock với `SET NX PX` là một cơ chế thường dùng để **giảm tải trùng**, nhưng:

- Lock có thể mất khi Redis lỗi/failover; đặc tính an toàn phụ thuộc topology và giao thức.
- Lease hết hạn khi loader còn chạy khiến có hơn một leader.
- Chỉ một key lock không tạo transaction nguyên tử với database.
- Một số request không tuân thủ lock có thể ghi cache trực tiếp.
- Follower có thể hết hạn chờ dù leader đang tải thành công.

Với workload không quá nóng, **chấp nhận một số load lặp** nhưng giới hạn tổng concurrent loader có thể đơn giản và tin cậy vận hành hơn một cơ chế lock phức tạp. Chọn giải pháp dựa trên số đo tải, SLO và correctness, không theo mục tiêu “toàn hệ thống không bao giờ có hai load” nếu giao thức không thật sự bảo đảm.

## 7. Spring Cache và `@Cacheable(sync = true)`

Spring Cache có annotation `@Cacheable`:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#productId", sync = true)
    public ProductView getProduct(String productId) {
        return repository.loadView(productId);
    }
}
```

Ý nghĩa: yêu cầu cache provider đồng bộ việc tính giá trị cho cùng key khi cache miss, **nếu provider hỗ trợ**. Với một số provider local như Caffeine, cơ chế lookup có loader có thể giúp gộp miss đồng thời trong phạm vi một cache.

Cần nhớ:

- `sync = true` là **hint/khả năng dựa trên Cache implementation**, không phải cam kết “chỉ một truy vấn DB trong toàn cluster”.
- Nếu dùng Redis qua `RedisCacheManager`, phải kiểm tra chính xác phiên bản/provider, cấu hình locking/non-locking và hành vi thực bằng bài test nhiều instance; **không được mặc định** đây là distributed mutex có fencing.
- `@Cacheable` do Spring proxy intercept. Khi gọi phương thức `getProduct` từ **chính cùng object/bean** trong cấu hình proxy thông thường, interception có thể bị bỏ qua.
- Trong Spring Cache, `sync=true` có các giới hạn kết hợp annotation (ví dụ chỉ một cache, không đi cùng `unless` trong các trường hợp thông dụng); hãy xác nhận với phiên bản Spring đang dùng.
- Nếu kết quả loader là `null`, missing hoặc exception, cần thiết kế và kiểm thử cách cache provider xử lý thay vì giả định cache 404/lỗi tự động.

### 7.1. Không nhầm `@Cacheable` với native Redis read-through

Redis `GET` không biết cách gọi `ProductRepository`. Spring Cache hoặc adapter ứng dụng kiểm tra cache, gọi method khi miss rồi `put` kết quả. Việc gộp concurrent miss là một lớp trách nhiệm khác với việc lưu giá trị trong Redis.

### 7.2. Khi Spring Cache chưa đủ điều phối

Nếu có nhiều JVM, hot key gây stampede trên nguồn, có thể:

1. Giữ `@Cacheable`/Caffeine cho đường hit local và tính năng đơn giản.
2. Thêm adapter phân tán gộp load có giới hạn, hoặc chuyển sang kiến trúc một Redis L2 dùng chung và chấp nhận một số load lặp.
3. Giới hạn số load nguồn, timeout và retry.
4. Dùng outbox/invalidation/version khi dữ liệu ghi thay đổi, không coi single-flight là giải pháp consistency.

## 8. Không chỉ trùng lượt tải: race giữa loader và cập nhật nguồn

Giả sử A bắt đầu load `v7`, B cập nhật DB thành `v8` rồi xóa cache, sau đó A ghi `v7` muộn:

```text
A: read miss → DB.load(v7) ──────────────────────┐
B: DB.commit(v8) → cache.invalidate(P42)         │
A: cache.put(P42, v7) ←──────────────────────────┘
C: cache hit v7, dù DB đang v8
```

Single-flight giảm số lần load trùng nhau **trong một phạm vi**, nhưng **không tự ngăn** một loader đã chạy trước khi invalidation ghi lại bản cũ. Các biện pháp cần xét:

- `version` tăng đơn điệu trong dữ liệu nguồn, cache envelope có version, conditional update nguyên tử.
- Generation/fencing khi invalidation để loader của thế hệ cũ không thể xuất bản vào thế hệ mới.
- Versioned key và con trỏ “phiên bản hiện hành” đáng tin cậy; dọn phiên bản cũ đúng retention.
- Với thao tác yêu cầu độ mới nghiêm ngặt, bypass cache/kiểm tra nguồn có thẩm quyền.
- Nếu dữ liệu đã xóa, dùng **tombstone có version** để ngăn giá trị đã xóa xuất hiện lại.

**Một lần `DEL` không bảo đảm cache sẽ luôn giữ bản mới**. Cần giải quyết cả thứ tự loader, nguồn replica và sự kiện invalidation tới từng cache instance.

### 8.1. Cẩn thận khi ghi cache bằng `SETNX`

Một số thiết kế dùng `SET key value NX` sau khi load để “chỉ cho một người ghi”, nhưng:

- Hai request vẫn có thể **đều đọc DB** trước khi một `SET NX` thành công.
- `NX` chỉ kiểm tra key đang tồn tại hay không, không so version.
- Sau `DEL`, một loader cũ có thể là người `SET NX` đầu tiên, khiến dữ liệu cũ được giữ.

Do đó `SETNX` ở **bước ghi kết quả** không thay thế per-key coordination và version guard.

## 9. Lỗi nguồn, kết quả không tồn tại và retry

### 9.1. Loader lỗi làm tăng nguy cơ thundering herd

Khi loader gặp timeout hoặc HTTP 5xx, cache thường không nhận giá trị hợp lệ. Những request sau tiếp tục thấy miss và gọi nguồn; nếu mỗi request retry ba lần, một đợt lỗi có thể biến thành bão truy vấn.

Nên áp dụng:

- Timeout rõ ràng cho từng downstream, deadline tổng request.
- Backoff + jitter, retry có giới hạn; không retry vô hạn.
- Global bulkhead/semaphore hạn chế số loader khác key đồng thời.
- Circuit breaker khi nguồn đang lỗi; trả lỗi phù hợp hoặc stale **chỉ khi nghiệp vụ cho phép**.
- Theo dõi số request chờ một leader, lỗi loader và số lần tải trùng.

### 9.2. Negative caching có chọn lọc

Một key sản phẩm không tồn tại (`404`) bị hàng nghìn request đọc lặp lại có thể gây nhiều miss. Có thể cache một **kết quả NOT_FOUND rõ ràng** trong TTL ngắn, nếu nghiệp vụ cho phép và dữ liệu mới tạo có cơ chế invalidation.

Không đồng nhất `NOT_FOUND` với timeout hoặc lỗi DB; một lỗi kết nối **không chứng minh** sản phẩm không tồn tại. Một tombstone khi delete có version còn mang ý nghĩa khác: nó giúp từ chối loader cũ tái công bố bản đã xóa.

### 9.3. Follower không nên phá hợp đồng khi leader thất bại

Nếu leader load lỗi, các follower đang chờ sẽ nhận lỗi/đường xử lý tương ứng. Không tự trả dữ liệu cũ ngoài hard TTL chỉ để endpoint trả HTTP 200. Với giá thanh toán, tồn kho và quyền truy cập, lỗi nguồn có thể buộc phải từ chối thay vì trả stale.

## 10. Công thức ước lượng tải và lợi ích của single-flight

Đặt:

- `R`: request/giây tới một hot key trong khoảng cache rỗng.
- `L`: thời gian tải nguồn (giây).
- `N`: số request đến trong cửa sổ trước khi kết quả đầu tiên được cache.

```text
N ≈ R × L
```

Ví dụ `R = 1.000/s` và `L = 0,15s` cho khoảng `N ≈ 150`. **Nếu không điều phối**, có thể phát sinh gần 150 lượt load trùng trong tình huống các request đều đến trước khi cache có dữ liệu. **Với single-flight hiệu quả trong một phạm vi**, một nhóm follower cùng key có thể dùng một load. Tải nguồn thực tế vẫn chịu ảnh hưởng của số JVM, số key khác nhau, retry, timeout, TTL lock và burst.

### 10.1. Hit ratio không kể hết câu chuyện

Giả sử trong một phút có 60.000 request vào key P42 và chỉ có một đợt 150 request cùng miss khi key vừa hết hạn:

- Nếu 150 request tự tải, nguồn nhận tới 150 truy vấn cho một đợt làm đầy.
- Nếu 150 request cùng một single-flight, nguồn có thể chỉ nhận một truy vấn.
- Khi đã warm, phần còn lại đều hit, nên **tổng hit ratio có thể cao ở cả hai mô hình**.

Vì vậy cần theo dõi **origin calls per miss episode**, **loader in-flight**, **số lượt duplicate load** và **p95/p99 vào lúc hết hạn**; chỉ nhìn hit rate không đủ để phát hiện stampede.

### 10.2. Không suy p99 từ latency trung bình

Cache hit 2 ms, miss 120 ms, hit rate 98%:

```text
Latency trung bình ≈ 0,98 × 2 + 0,02 × 120 = 4,36 ms
```

Đây chỉ là **trung bình có trọng số**. p99 có thể nằm trong nhóm miss, và khi load bị nghẽn vì stampede, p99 có thể cao hơn rất nhiều. Không cộng percentile của hai nhóm theo trọng số để suy ra percentile đầu cuối.

## 11. Đo lường và quan sát đồng thời

| Nhóm chỉ số | Cần đo | Cách diễn giải |
| --- | --- | --- |
| Cache | Hit/miss, expired, evicted, current size/weight | Miss bắt nguồn từ cold, TTL, eviction hay invalidation |
| Loader | Total loads, success/failure, load duration p95/p99 | Bao nhiêu lần thật sự đi tới nguồn |
| Đồng thời | In-flight loads theo key/tổng, follower wait count/duration | Single-flight có gộp hiệu quả và có gây hàng đợi lâu không |
| Redis lock (nếu dùng) | Acquire success/contended, lease expired, unlock token mismatch | Lock quá ngắn hoặc quá tranh chấp |
| Nguồn | Origin QPS, DB connection active, CPU, timeout, queue wait | Stampede có làm nguồn quá tải không |
| Tính nhất quán | Source/served version, stale write rejected, invalidation delay | Việc gộp load có gây đọc bản cũ hoặc ghi lùi không |
| Tài nguyên | JVM heap/GC, Redis memory/network, thread pool | Giới hạn không chỉ ở nguồn DB |

**Cardinality của metric:** Không gắn trực tiếp mọi cache key hoặc user ID vào label Prometheus vì có thể tạo hàng triệu time series. Dùng namespace, nhóm dữ liệu, outcome và sampling/trace có kiểm soát; key nhạy cảm không được đưa nguyên văn vào log.

### 11.1. Một metric tự xây dựng để phát hiện duplicate load

```text
loader_started_total{cache="products"}      = 250
cache_miss_requests_total{cache="products"} = 4.000
loader_inflight{cache="products"}           = 6
singleflight_waiters{cache="products"}      = 40
```

Các con số là minh họa. Không suy đơn giản rằng `4.000 − 250` đều là lượt được gộp, vì miss có thể đến từ các key khác nhau hoặc kết quả đã được điền bởi request khác. Cần trace/sample theo **miss episode** hoặc theo key có cardinality giới hạn để đo chính xác mức lặp.

## 12. Ma trận kiểm thử race và stampede

| Kiểm thử | Cách mô phỏng | Kỳ vọng |
| --- | --- | --- |
| Hai thread cùng key | Chặn loader bằng latch, cho A và B miss cùng lúc | Với single-flight trong cùng instance, một load thực sự |
| 100 thread cùng key | Đồng bộ điểm bắt đầu, source load chậm | Số lượt load không tăng tuyến tính với số request |
| 100 key khác nhau | Tạo miss cho nhiều key | Global concurrency limit vẫn bảo vệ nguồn |
| Bốn JVM cùng key | Khởi tạo cache local lạnh đồng loạt | Nhận rõ giới hạn per-JVM; có điều phối phân tán nếu yêu cầu |
| Redis lock có lease ngắn | Giữ leader chạy quá TTL lock | Không xóa lock của leader mới; không ghi lùi version |
| Follower chờ hết deadline | Giữ leader timeout/treo | Follower xử lý timeout đúng hợp đồng, không spin vô hạn |
| Loader trả 404 | Nhiều request tới key không tồn tại | Negative caching có chủ đích, không cache nhầm lỗi 5xx |
| DB timeout/5xx | Chặn nguồn trong load test | Không gây retry storm hay làm đầy cache bằng lỗi |
| Invalidation giữa load | A đọc v7, B commit v8 + invalidate, A ghi muộn | Không công bố v7 trái hợp đồng; version/fencing guard |
| Key nóng hết hạn hàng loạt | Cho TTL đồng pha và burst | p99, origin QPS, connection pool trong ngân sách |
| Redis outage | Mất kết nối cache đúng lúc peak | Fallback có bulkhead/rate limit; không làm DB sập |
| Cache L1/L2 cùng miss | Làm lạnh cả hai tầng | Đo số load nguồn và cách gộp theo tầng |

### 12.1. Kiểm thử đồng thời bằng `CountDownLatch`

Phác thảo JUnit để làm rõ nguyên tắc kiểm thử một Caffeine loader; code dưới đây **minh họa ý tưởng**, cần đưa vào class test và thêm imports, executor cleanup và timeout đầy đủ:

```java
AtomicInteger dbCalls = new AtomicInteger();
CountDownLatch loaderEntered = new CountDownLatch(1);
CountDownLatch releaseLoader = new CountDownLatch(1);

LoadingCache<String, String> cache = Caffeine.newBuilder()
    .maximumSize(1_000)
    .build(key -> {
        dbCalls.incrementAndGet();
        loaderEntered.countDown();
        if (!releaseLoader.await(2, TimeUnit.SECONDS)) {
            throw new IllegalStateException("loader timeout in test");
        }
        return "value:" + key;
    });

ExecutorService pool = Executors.newFixedThreadPool(2);
Future<String> a = pool.submit(() -> cache.get("P42"));
loaderEntered.await(2, TimeUnit.SECONDS);
Future<String> b = pool.submit(() -> cache.get("P42"));

releaseLoader.countDown();
assertEquals("value:P42", a.get(2, TimeUnit.SECONDS));
assertEquals("value:P42", b.get(2, TimeUnit.SECONDS));
assertEquals(1, dbCalls.get());
pool.shutdownNow();
```

Ví dụ cho thấy cách giữ loader chưa hoàn tất để hai request có thể cùng nhắm một key. Bài test production nên bảo đảm B thực sự đã bắt đầu trước khi thả loader nếu muốn kiểm tra contention một cách quyết định, dùng latch/ready signal riêng; nếu B chạy sau khi A hoàn tất, test vẫn PASS nhưng không chứng minh có tranh chấp.

Đối với Redis nhiều instance, chạy integration test qua **ít nhất hai tiến trình thực**, không chỉ hai thread trong cùng JVM. Log số lần repository thực sự được gọi và thời gian của từng đợt miss; bảo đảm test luôn dọn đúng key/lock trong namespace riêng.

### 12.2. Tách kiểm thử hiệu năng với kiểm thử correctness

Nếu đo thấy chỉ một load DB, vẫn có thể sai dữ liệu khi một loader cũ chạy qua thời điểm cập nhật nguồn. Ngược lại, nếu có hai load DB nhưng kết quả và QPS vẫn nằm trong SLO, hệ thống có thể chấp nhận giải pháp đơn giản hơn.

Tiêu chí cần định trước:

- **Load amplification:** số lần đọc nguồn trên một đợt miss/hot key.
- **Latency:** p95/p99 cuối API, thời gian follower chờ.
- **Safety:** không ghi hoặc trả version cũ hơn hợp đồng; không dùng lock token sai.
- **Capacity:** concurrent source loads, connection pool, Redis command QPS, heap/GC.
- **Recovery:** người dùng nhận phản hồi hợp lệ khi leader chết, lock hết lease hoặc nguồn lỗi.

## 13. Checklist triển khai

- [ ] Chỉ rõ phạm vi cache: một thread, một JVM, một cụm hay nhiều vùng.
- [ ] Không giả định `get` rồi `put` nguyên tử chỉ vì từng API thread-safe.
- [ ] Dùng loader atomic/single-flight khi có hot key cần gộp request.
- [ ] Có giới hạn số loader **khác key** đồng thời và deadline cho nguồn.
- [ ] Nếu có Redis lock, dùng `SET NX PX`, token riêng và compare-and-delete lúc release.
- [ ] Có double-check cache sau khi giành quyền tải.
- [ ] Có cách xử lý lease hết giữa chừng và writer cũ: version/fencing, không chỉ token unlock.
- [ ] Follower chờ có timeout và không đồng loạt phá khóa/fallback DB.
- [ ] Tách 404 hợp lệ với timeout/5xx; cache negative có TTL và invalidation.
- [ ] Có chính sách TTL, eviction, invalidation và xử lý loader bị thay đổi version.
- [ ] Kiểm tra hiệu lực thật của Spring `@Cacheable(sync=true)` và CacheManager/provider.
- [ ] Thử nhiều JVM, cold start, TTL đồng pha, Redis outage và nguồn bị chậm.
- [ ] Đo hit/miss, source calls, follower wait, p99, version và tài nguyên.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Redis `GET` và `SET` đều là thao tác an toàn. Vì sao `GET → DB.load → SET` vẫn có thể gọi DB nhiều lần?

*Gợi ý:* Hai request có thể cùng đọc miss trước khi request đầu tiên hoàn tất load và ghi cache. Từng lệnh an toàn không khiến toàn chuỗi nguyên tử.

**Câu 2.** Một Caffeine `LoadingCache` trên bốn JVM có bảo đảm cả cụm chỉ gọi DB một lần cho key P42 khi cả bốn JVM cùng miss không?

*Gợi ý:* Không; mỗi instance có thể có một leader riêng. Cần phối hợp ở phạm vi lớn hơn nếu thật sự cần.

**Câu 3.** Vì sao `SET key value NX` sau khi tải DB không loại bỏ duplicate loads?

*Gợi ý:* Các request đã gọi nguồn trước lúc cạnh tranh `SET NX`; nó chỉ điều phối việc ghi vào key hiện tồn tại hay chưa.

**Câu 4.** Leader A giữ Redis lock 5 giây, load mất 8 giây. B lấy lock sau giây thứ 5. Tại sao A không được gọi `DEL lockKey` đơn thuần?

*Gợi ý:* A có thể xóa lock mới của B. Dùng token compare-and-delete; để ngăn ghi muộn vẫn cần version/fencing.

**Câu 5.** `@Cacheable(sync = true)` của Spring có đồng nghĩa với distributed lock an toàn và tuyến tính hóa với database không?

*Gợi ý:* Không. Tác dụng phụ thuộc provider/scope và không giải quyết atomicity với DB hoặc lỗi leader sau khi hết lease.

**Câu 6.** Nếu 1.000 request/giây đến một hot key, một load mất 150 ms, số request có thể đến trong cửa sổ nạp là khoảng bao nhiêu?

*Gợi ý:* `1.000 × 0,15 = 150` request trong mô hình đồng đều; nếu không gộp, có thể có nhiều load trùng.

**Câu 7.** Single-flight theo key đã hoạt động, nhưng hệ thống miss 10.000 key khác nhau cùng lúc. Vì sao nguồn vẫn có nguy cơ quá tải?

*Gợi ý:* Single-flight không gộp **key khác nhau**. Cần bulkhead/semaphore, timeout, admission và rate limit phù hợp.

**Câu 8.** DB commit v8 và invalidate cache, loader A bắt đầu trước đó muốn ghi v7. Điều gì còn thiếu nếu hệ thống đã có single-flight?

*Gợi ý:* Single-flight không tự phối hợp với writer/invalidation. Cần version guard, generation/fencing hoặc đường đọc có thẩm quyền.

**Câu 9.** Nên chọn một global lock hay lock theo key để giảm tải trùng? Khi nào còn cần giới hạn global concurrency?

*Gợi ý:* Per-key tránh chặn các key không liên quan; global concurrency limit vẫn bảo vệ nguồn khi quá nhiều key khác nhau miss.

## Ghi nhớ

**Kiểm tra cache rồi tải nguồn rồi ghi cache không phải một thao tác nguyên tử**. Nhiều request cùng nhìn thấy miss sẽ cùng gọi DB trước khi entry mới được điền, gây duplicate loads, cache stampede và đôi khi ghi lùi phiên bản. Caffeine `LoadingCache.get` và các API loader nguyên tử có thể **gộp miss cùng key trong một JVM**; Redis dùng chung không tự gộp những loader ở nhiều instance. Spring `@Cacheable(sync = true)` phụ thuộc khả năng và phạm vi của provider.

Để thiết kế cache bền vững trong **DATA_CACHING**, hãy phân biệt **single-flight theo key** với **giới hạn tổng số loader**, đặt deadline và retry có kiểm soát, bảo vệ Redis lock bằng token/lease và version/fencing khi cần, đồng thời kiểm chứng cả **độ mới của kết quả**. Thành công không chỉ là hit rate cao: phải giảm **origin QPS, load amplification và p95/p99** mà không làm sai dữ liệu hay vượt ngân sách CPU, connection pool và bộ nhớ.
