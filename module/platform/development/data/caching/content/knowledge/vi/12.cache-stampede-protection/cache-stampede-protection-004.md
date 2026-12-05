# Điểm nóng truy cập vào một khóa (hot key)

Hãy hình dung một chương trình khuyến mãi đang diễn ra: hàng chục nghìn người dùng cùng mở trang của **một sản phẩm duy nhất**. Dù ứng dụng đã có Redis, phần lớn request đều tìm tới **cùng một cache key**. Khi key còn hạn, Redis hoặc đường mạng tới một node có thể bị quá tải. Khi key hết TTL, nhiều request cùng thấy cache miss, dồn truy vấn về database và làm độ trễ tăng đột ngột. Đây là bài toán **điểm nóng truy cập vào một khóa**, thường gọi là **hot key**.

Bài thuộc chương **Chống dồn tải** của module **DATA_CACHING**. Ta sẽ học cách nhận diện và định lượng hot key, phân biệt hot key với cache stampede và hot shard, lựa chọn **local cache Caffeine, Redis, Spring Cache, single-flight, refresh, giới hạn đồng thời và phân tán tải**, rồi kiểm soát TTL, eviction, invalidation, tính nhất quán và dung lượng. Mục tiêu xuyên suốt là **giảm độ trễ và tải nguồn dữ liệu** mà vẫn giữ **tính đúng đắn, độ mới và khả năng vận hành**.

## 1. Hot key là gì?

Một **hot key** là khóa cache nhận lưu lượng truy cập lớn một cách bất thường so với những khóa còn lại hoặc vượt khả năng xử lý an toàn của thành phần phục vụ nó. Độ “nóng” không có ngưỡng cố định: 2.000 request/giây có thể nhẹ với một value nhỏ trong Caffeine nhưng là nút thắt với một payload lớn, một kết nối Redis chậm hoặc một backend phải tái tạo dữ liệu rất đắt.

Ví dụ:

```text
GET catalog:product:v3:t:shop-A:id:p-42   -> 12.000 lần/giây
GET catalog:product:v3:t:shop-A:id:p-43   ->     30 lần/giây
GET catalog:product:v3:t:shop-A:id:p-44   ->     18 lần/giây
...
```

Như vậy, tổng số key và tổng QPS của cache có thể không quá cao, nhưng **một key cụ thể** chiếm phần lớn tải. Các nguyên nhân:

- Một sản phẩm đang lên xu hướng, flash sale, bài viết hoặc cấu hình dùng chung cho mọi request.
- Một khóa “global” chứa danh sách chung, tỷ giá hoặc trạng thái ứng dụng.
- Bot hoặc client lỗi lặp lại cùng một ID với tần suất lớn.
- Đường code đặt key quá thô, gom nhiều dữ liệu thành **một khóa dùng chung**.
- Nhiều request cùng retry khi gặp lỗi, tự khuếch đại lưu lượng.
- Một key thường xuyên bị **invalidate hoặc expire**, khiến cùng dữ liệu được nạp lại liên tục.

### Phân biệt ba khái niệm liên quan

| Hiện tượng | Biểu hiện chính | Vì sao khác nhau? |
| --- | --- | --- |
| **Hot key** | Một khóa được truy cập rất thường xuyên | Có thể xảy ra ngay khi **cache hit 100%** |
| **Hot shard / hot node** | Một phân vùng hoặc node nhận tải vượt trội | Có thể do một hot key **hoặc nhiều key** cùng tập trung trên shard |
| **Cache stampede / thundering herd** | Nhiều request cùng cố nạp lại dữ liệu khi cache miss | Có thể do một hot key hết hạn, cũng có thể do **nhiều key** hết hạn đồng loạt |

**Kết luận:** stampede là một dạng bùng nổ tải khi miss; hot key là đặc tính **phân bố truy cập**. Sửa stampede bằng single-flight không có nghĩa đã khắc phục quá tải một Redis node khi cache liên tục hit.

## 2. Hai trạng thái của một hot key: còn hạn và hết hạn

### 2.1. Còn hạn: phần lớn request đều cache hit

```mermaid
flowchart LR
    C1[Client 1] --> API[API instances]
    C2[Client 2] --> API
    C3[Client N] --> API
    API --> R[(Redis shard S chứa hot key)]
    R --> API
```

Ở trạng thái này, database ít chịu tải nhưng Redis vẫn phải xử lý các lượt `GET`, truyền payload qua mạng, copy dữ liệu và để client deserialize. Nếu có 30 instance cùng nhận request và tất cả đều đọc Redis cho một key, Redis vẫn là **điểm tập trung**.

Vì vậy, khi hit rate rất cao nhưng Redis p99 vẫn tăng, hãy xem **QPS/key, bytes/key, Redis node CPU, network bandwidth, connection saturation và client latency** trước khi đổ lỗi cho database.

### 2.2. Hết hạn: nhiều request đồng thời cùng miss

```mermaid
sequenceDiagram
    participant A as API instance A
    participant B as API instance B
    participant C as Redis
    participant DB as Database
    A->>C: GET hot-key -> miss
    B->>C: GET hot-key -> miss
    A->>DB: SELECT product-42
    B->>DB: SELECT product-42
    DB-->>A: value
    DB-->>B: value
    A->>C: SET value EX 30
    B->>C: SET value EX 30
    Note over DB: Các request khác có thể cùng truy vấn
```

Nếu một request nạp nguồn mất 200 ms và hot key nhận 5.000 request/giây, **khoảng 1.000 request** có thể đến trong khoảng 200 ms đó. Không phải tất cả chắc chắn sẽ truy vấn database: network scheduling, hàng đợi và những response hoàn tất sớm có thể thay đổi kết quả. Nhưng ví dụ cho thấy **hàng trăm đến hàng nghìn lượt load cùng khóa** là một rủi ro thực tế nếu không có phối hợp.

### 2.3. Invalidation cũng có thể tạo stampede

Ngay cả khi TTL dài, một thao tác `ProductChanged` có thể `DEL` hot key đang được hàng nghìn client đọc. Cả cụm đồng thời gặp miss sau invalidation. Do đó, cần thiết kế bảo vệ đường tải lại cho **expire, invalidate, eviction và cache node failure**, không chỉ thời điểm TTL đạt 0.

## 3. Định lượng tải bằng QPS, kích thước và thời gian nạp

Hãy bắt đầu từ ba đại lượng:

- \(\lambda_k\): lưu lượng đọc đến key \(k\), đơn vị request/giây.
- \(S_k\): kích thước payload trung bình cho một hit, đơn vị byte.
- \(L_{\text{load}}\): thời gian đọc và tạo lại value từ nguồn, đơn vị giây.

### Băng thông cho một hot key

Nếu mọi request đều truy cập Redis và trả payload cỡ \(S_k\), băng thông **chỉ riêng value trả về** xấp xỉ:

\[
B_k \approx \lambda_k \times S_k
\]

Giả định \(\lambda_k = 8.000\) req/s, \(S_k = 4\) KiB:

\[
B_k = 8.000 \times 4\ \text{KiB/s}
= 31{,}25\ \text{MiB/s}
\]

Đây chỉ là **dữ liệu phản hồi**; chưa tính request, giao thức, TLS, replication, memory copy và băng thông trả lại từ API cho người dùng. Nếu value tăng lên 128 KiB, cùng QPS tạo khoảng **1.000 MiB/s** payload danh nghĩa, rất dễ vượt ngân sách mạng và CPU.

**Bài học:** hot key phụ thuộc cả **độ nóng truy cập** và **độ lớn payload**. Một key nhỏ và phổ biến có thể cache được tốt; một key lớn và phổ biến có thể phải thay đổi schema/projection hoặc đường phân phối.

### Tải đồng thời khi miss

Theo phép gần đúng Little's Law ở trạng thái ổn định:

\[
N_{\text{in-flight}} \approx \lambda_{\text{miss}} \times L_{\text{load}}
\]

Nếu 5.000 miss/s thực sự tạo load và mỗi load mất 0,2 s:

\[
N_{\text{in-flight}} \approx 5.000 \times 0{,}2 = 1.000
\]

Số này chỉ là **ước lượng khi luồng được duy trì ở điều kiện giả định**, không phải cam kết có đúng 1.000 truy vấn chạy cùng lúc. Khi DB nghẽn, `L_load` tăng, lượng in-flight và chờ có thể tiếp tục tăng — hình thành **vòng xoáy quá tải**.

### Ước tính lợi ích của local cache

Giả sử có **20 API instance**, mỗi instance nhận khoảng 400 req/s cho cùng hot key:

```text
Không L1:
  Redis nhận ~8.000 GET/s

Có Caffeine L1, hit ratio L1 thực tế 99%:
  Redis nhận ~8.000 × (1 - 0,99) = ~80 GET/s
```

Đây là phép tính giả định về **request tới Redis qua đường L1**, chưa tính refresh nền, invalidation hay các loại miss khác. Nó minh họa vì sao cache cục bộ là biện pháp mạnh với key cực nóng. Nhưng nếu L1 giữ dữ liệu cũ quá lâu, hiệu quả hit rate cao lại trở thành rủi ro về **độ mới**.

## 4. Nhận diện hot key từ dữ liệu vận hành

Không thể chỉ nhìn một biểu đồ `cache_hit_rate=99%` rồi kết luận cache ổn. Một cache có thể hit gần tuyệt đối nhưng một node Redis vẫn bị nghẽn vì một key.

### Dấu hiệu thường gặp

- Một hoặc vài Redis shard có CPU, network hoặc latency lớn hơn hẳn các shard khác.
- Tổng QPS và memory toàn cụm ở mức vừa phải nhưng p99 GET tăng mạnh tại thời điểm một sản phẩm lên xu hướng.
- Lưu lượng DB tăng đột biến đúng khi một key expire hoặc bị invalidate.
- Tỷ lệ cache miss **theo key** tăng trong một khoảng ngắn, dù hit rate tổng vẫn cao.
- Thread pool hoặc kết nối client ở một số API instance bị chờ nạp cùng một value.
- Request cùng ID tạo nhiều retry, timeout hoặc cùng lúc chờ một distributed lock.

### Đo nóng theo khoảng thời gian

Tối thiểu cần so:

- **Top key theo số GET trong cửa sổ 1 giây/10 giây/1 phút**, có biện pháp giới hạn và khử dữ liệu nhạy cảm.
- **Top key theo bytes trả về**, không chỉ số request.
- **Top key theo số lần load nguồn** và tổng thời gian load.
- **Tỷ lệ tải của key nóng trên tổng tải mỗi shard**.
- **p95/p99 latency khi hit và khi miss**, theo cache region.
- **Tốc độ tăng traffic** so với baseline, thay vì chỉ ngưỡng tuyệt đối.

Redis có các cách quan sát như thống kê phía ứng dụng, metrics node, sampling/tracing và công cụ phân tích key theo phiên bản/hạ tầng hỗ trợ. Không nên bật **MONITOR** lâu dài trên Redis production nhiều tải vì có thể phát sinh chi phí quan sát lớn và rủi ro lộ dữ liệu trong lệnh. `INFO commandstats` hoặc `INFO stats` là thống kê tổng lệnh, **không tự xác định được hot key cụ thể**.

**Thiết kế metric cẩn thận:** không gắn mỗi giá trị `productId`, `tenantId`, token hoặc tên key thô thành metric label thường trực vì cardinality có thể tăng không kiểm soát. Dùng top-K sampling có giới hạn, nhãn theo cache region/shard và log điều tra có phân quyền phù hợp.

## 5. Tìm nguyên nhân trước khi chọn giải pháp

| Biểu hiện | Nguyên nhân có thể | Ưu tiên kiểm tra |
| --- | --- | --- |
| Redis p99 cao dù hit rate gần 100% | Một key nhiều GET; value lớn; network/CPU giới hạn | QPS/key, bytes/key, node/slot tải |
| DB QPS tăng khi TTL hết | Nhiều caller đồng thời load cùng key | Số load/key, in-flight, single-flight |
| Redis bị nghẽn sau `DEL` | Invalidation làm lạnh một hot key | Luồng làm nóng lại và giới hạn nạp |
| L1 hit cao nhưng người dùng thấy giá trị cũ | TTL L1, fan-out invalidation lỗi, nguồn replica stale | Event-to-visible, revision, L1/L2 age |
| Một tenant gây ảnh hưởng tenant khác | Noisy neighbor, key scope sai hoặc quota thiếu | Phân bổ tải theo tenant, phân quyền |
| Thêm Redis shard nhưng vẫn nghẽn một shard | Một hot key vẫn nằm trên một hash slot | Redis Cluster slot mapping và key placement |
| Client retry hàng loạt sau timeout | Retry storm, thiếu backoff và circuit breaker | Retry rate, timeout, queue depth |
| API p99 tăng dù Redis nhanh | Deserialize, payload quá lớn, lock/GC tại ứng dụng | CPU, GC, serialization timing |

**Không thêm distributed lock nếu vấn đề thực sự là Redis đang chịu quá nhiều cache hit.** Lock chỉ phối hợp khi cần load, không giảm số GET hit trên một key đang ở Redis. Ngược lại, thêm local cache có thể giảm GET Redis nhưng chưa chắc giải quyết được **hàng nghìn database load cùng lúc khi toàn bộ L1 và L2 đều miss**.

## 6. Phương án 1: single-flight cho cùng key trong một tiến trình

**Single-flight** nghĩa là tại một thời điểm, nhiều request cần nạp cùng một key sẽ **chia sẻ một công việc tải dữ liệu**, thay vì mỗi request tự truy vấn nguồn. Một request là **leader** thực hiện load; những request còn lại là **followers** đợi cùng kết quả.

```text
T=0ms: Request A miss -> leader, bắt đầu SELECT
T=4ms: Request B miss -> join A
T=9ms: Request C miss -> join A
T=120ms: SELECT hoàn tất -> A, B, C nhận cùng kết quả
```

Ưu điểm:

- Giảm số lượt load DB cho một key trong lúc miss.
- Giảm áp lực connection pool và chi phí serialize.
- Không yêu cầu lock phân tán nếu ứng dụng chỉ có một instance.

Nhược điểm:

- Leader chậm có thể khiến nhiều follower cùng bị chậm.
- Follower phải có **timeout, số lượng chờ và hủy chờ** rõ ràng.
- Không được chia sẻ dữ liệu thiếu quyền giữa các actor/tenant.
- Một instance khác **không tự chia sẻ** công việc load của instance này.

### Ví dụ với Caffeine

Caffeine có API nạp atomically cho một key trong phạm vi một cache instance:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(100_000)
    .expireAfterWrite(Duration.ofSeconds(15))
    .recordStats()
    .build();

ProductView loadProduct(String key, UUID tenantId, UUID productId) {
    // Tất cả request phải qua kiểm tra quyền trước khi tới đây.
    // Các chiều ảnh hưởng kết quả phải được đưa vào key đúng cách.
    return cache.get(key, ignored ->
        repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductView::from)
            .orElseThrow(ProductNotFoundException::new));
}
```

`cache.get(key, mappingFunction)` của Caffeine phối hợp việc tính giá trị cho **cùng key trong một instance**, tránh nhiều lời gọi mapping function trùng nhau đang diễn ra. Giá trị được cache nếu loader thành công theo hợp đồng. Nếu loader ném exception, không tự lưu một kết quả `NOT_FOUND` giả; ứng dụng phải quyết định negative caching và xử lý lỗi riêng.

**Lưu ý kỹ thuật:** ví dụ chỉ minh họa trọng tâm đồng thời; cần import, constructor và định nghĩa repository/DTO. Nếu dữ liệu có thể phụ thuộc vào quyền/actor, không được vô tình dùng key chung rồi trả nội dung cá nhân hóa cho người khác. Với `tenantId`, `productId` là đầu vào, key phải dùng phép tạo ổn định tương ứng. Cần kiểm tra quyền **trước** khi gọi cache vì cache hit có thể bỏ qua thân loader.

## 7. Spring Cache: `@Cacheable(sync = true)` giúp đến đâu?

Với phương thức nạp theo key:

```java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    @Cacheable(
        cacheNames = "productCardV3",
        key = "T(com.example.cache.Keys).product(#p0, #p1)",
        sync = true
    )
    public ProductCard read(UUID tenantId, UUID productId) {
        return repository.findByTenantIdAndId(tenantId, productId)
            .map(ProductCard::from)
            .orElseThrow(ProductNotFoundException::new);
    }
}
```

`sync = true` yêu cầu Spring phối hợp việc tính cùng key qua **cơ chế hỗ trợ của cache provider**. Nó có thể giảm duplicate loading trong một số triển khai; nhưng **không nên giả định** tự tạo một distributed lock xuyên nhiều API instance. Hiệu lực thực tế phụ thuộc `CacheManager`/provider và cách Spring truy cập method.

Một vài điểm cần kiểm tra trước khi dùng:

- Mỗi request phải đi qua **Spring cache proxy**. Self-invocation trong cùng bean có thể bỏ qua interceptor.
- Phạm vi đồng bộ phải được xác minh: một JVM, một cache instance hay thực sự phân tán?
- `sync=true` có các hạn chế về tổ hợp operation/cache theo Spring; không nên mặc định dùng cùng lúc mọi tùy chọn như `unless` hay nhiều cache name.
- TTL và eviction do provider quản lý, không phải do tham số `sync`.
- Phân quyền theo actor phải thực hiện ở lớp luôn chạy trên cả cache hit và miss.
- Khi loader lỗi, cần kiểm tra follower nhận lỗi gì và có xảy ra retry storm sau đó không.

**Kiểm thử với nhiều instance thật:** nếu 20 request ở một JVM chỉ tạo một database query nhưng 20 JVM vẫn tạo 20 query cho cùng key, đó là hành vi có thể chấp nhận hoặc cần thêm một tầng phối hợp, tùy năng lực của nguồn.

## 8. Phương án 2: distributed single-flight khi có nhiều instance

Khi toàn bộ API instance cùng miss ở Redis, single-flight cục bộ có thể giảm tải từ 1.000 request xuống 20 lượt load (nếu có 20 instance), nhưng nguồn vẫn nhận nhiều truy vấn cho **cùng key**. Nếu giá trị rất đắt để tái tạo, có thể cân nhắc **distributed lock hoặc leader coordination theo key**.

Luồng mong muốn:

```mermaid
flowchart TD
    A[Redis GET hot key] --> B{Cache hit?}
    B -->|Có| H[Trả giá trị hợp lệ]
    B -->|Không| C{Giành quyền load theo key}
    C -->|Leader| D[Đọc nguồn có timeout]
    D --> E[Kiểm tra version/freshness]
    E --> F[Cache put có điều kiện]
    F --> G[Giải phóng quyền an toàn]
    G --> H
    C -->|Follower| I[Chờ có giới hạn và đọc lại cache]
    I --> J{Giá trị đã sẵn sàng?}
    J -->|Có| H
    J -->|Không| K[Fallback, retry có backoff hoặc trả lỗi]
```

### Một lock có thời hạn trong Redis

Ví dụ pseudocode Redis:

```redis
SET loadlock:{t-A:p-42} "unique-random-owner-token" NX PX 3000
```

`NX` chỉ cho phép lấy lock nếu key chưa tồn tại, còn `PX 3000` đặt thời hạn 3 giây. Mỗi holder cần token riêng khó đoán để tránh xóa nhầm lock của người khác. Khi hoàn tất, **không** làm `DEL lockKey` vô điều kiện; dùng kiểm tra token và xóa nguyên tử:

```lua
-- release_lock_if_owner.lua
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Cơ chế này tránh request A xóa lock do B giành được sau khi lock A hết hạn. Nhưng nó **không ngăn A tiếp tục ghi giá trị cũ sau khi lock hết hạn**.

### Vì sao lock thôi vẫn có thể sai?

```text
T0  A lấy lock, đọc DB rev 10; bị treo 4 giây
T1  Lock A hết hạn ở giây thứ 3
T2  B lấy lock, đọc DB rev 11; ghi cache rev 11
T3  A tỉnh dậy, ghi cache rev 10
=> Stale overwrite nếu không có version guard
```

Vì vậy, khi có yêu cầu không ghi lùi, cần **source revision + put-if-newer/CAS nguyên tử** hoặc **fencing token được downstream kiểm tra**. Token sở hữu lock **không tự đồng nghĩa** revision nghiệp vụ. Ngoài ra:

- Lock TTL phải có ngân sách, nhưng timeout không bảo đảm worker cũ đã dừng.
- Khi leader crash, follower cần timeout và phương án phục hồi.
- Follower không nên busy-loop `GET` Redis; dùng backoff/jitter và giới hạn chờ.
- Redis lỗi có thể tạo nhiều request cùng fallback; đặt **giới hạn tải nguồn**.
- Distributed lock phức tạp và có chi phí, chỉ dùng nếu lợi ích đo được lớn hơn rủi ro.

**Redis Cluster:** nếu script/transaction dùng cả lock key và value key, hai key phải cùng hash slot nếu cần thao tác nguyên tử nhiều key. Có thể dùng hash tag chứa tenant + product ID đã chuẩn hóa. Không tạo một hash tag chung cho toàn bộ tenant gây hot slot.

## 9. Phương án 3: giữ bản nóng tại Caffeine L1

Nếu hot key đang **hit liên tục** trong Redis, biện pháp hiệu quả thường là giảm số lượt GET tới Redis bằng **cache cục bộ**:

```text
Request -> Caffeine L1 -> Redis L2 -> DB
               ^ hit tại đây, không cần network Redis
```

L1 có thể cải thiện độ trễ và phân tán QPS ra nhiều JVM. Ví dụ có 20 instance, mỗi instance giữ cùng một bản 4 KiB thì tổng payload chỉ khoảng 80 KiB chưa tính overhead, đổi lại giảm mạnh lưu lượng GET L2 nếu hit rate cao.

Nhưng phải trả giá về **độ mới và dung lượng**:

- Mỗi instance lưu bản riêng và có TTL riêng.
- Một lệnh `DEL` ở Redis **không xóa** giá trị cũ trên Caffeine L1.
- Một node offline có thể bỏ lỡ event invalidation.
- Một L1 miss có thể nạp bản cũ từ Redis L2 nếu L2 chưa bị xóa.
- Nếu data được cá nhân hóa, L1 key phải có phạm vi tương ứng, không dùng value chung cho mọi actor.
- Payload lớn bị nhân lên theo số instance, làm tăng heap và GC.

### Khi nào L1 nên có TTL ngắn hơn L2?

Thường dùng TTL ngắn ở L1 và TTL dài hơn ở L2 để giới hạn thời gian node giữ bản cục bộ. Tuy nhiên, **L1 có thể nạp lại bản cũ từ L2 và bắt đầu TTL mới**, nên không lấy `min(TTL_L1, TTL_L2)` làm giới hạn độ cũ toàn hệ thống.

Nếu nghiệp vụ yêu cầu hard freshness deadline, truyền metadata như `validatedAt`/`hardExpiresAt` từ lần xác minh nguồn, không gia hạn khi copy từ L2. Với thay đổi quan trọng, cần **broadcast invalidation hoặc generation/revision check** ngoài TTL.

## 10. Invalidation cho hot key: xóa đúng nhưng không tạo dồn tải mới

Khi một sản phẩm được cập nhật, invalidate là cần thiết để không tiếp tục trả nội dung cũ. Nhưng với hot key 10.000 GET/s, **xóa key ngay trong giờ cao điểm** có thể tạo một đợt miss lớn.

Không vì sợ stampede mà **bỏ invalidation** đối với dữ liệu đòi hỏi độ mới. Thay vào đó, thiết kế đường chuyển đổi có kiểm soát:

1. Writer commit thay đổi ở nguồn, tăng revision.
2. Event sau commit thông báo đối tượng đã đổi.
3. Invalidation hoặc chuyển **generation/versioned key** theo chính sách.
4. Dùng single-flight hoặc prewarm có kiểm soát để chỉ một số loader tạo bản mới.
5. Cho request tiếp theo lấy bản đạt revision tối thiểu, hoặc trả response theo mức freshness được phép.
6. Bảo đảm request cũ không ghi lại phiên bản thấp sau invalidation.

### Versioned key và pointer

```text
catalog:product:{t-A:p-42}:rev:17
catalog:product:{t-A:p-42}:rev:18
catalog:product:{t-A:p-42}:currentRevision -> 18
```

Giá trị theo revision có thể bất biến, giúp người đọc không ghi đè rev mới bằng rev cũ trên cùng key. Nhưng **pointer currentRevision phải được cập nhật không đi lùi**, reader phải biết revision hiện hành theo đúng độ mới yêu cầu, và key cũ cần TTL/cleanup để không tăng memory vô hạn.

Việc dùng versioned key có thể cho phép **prewarm rev 18 trước khi chuyển pointer**, nếu nguồn đã commit và hợp đồng cho phép; tuy nhiên không nên giả định đây là thao tác nguyên tử xuyên database, Redis và Caffeine. Nếu tính nhất quán mạnh là bắt buộc, phải có điều kiện phiên bản và ranh giới kiểm tra thực sự.

### Ghi đè có điều kiện thay vì “last SET wins”

Một request nạp rev 17 có thể hoàn tất sau lần cập nhật rev 18. Redis/Caffeine không tự so thứ tự sourceRevision trên `put`. Hãy dùng CAS/fencing phù hợp hoặc version floor để ngăn stale fill. Đặc biệt, chỉ so với value đang tồn tại **không đủ** nếu key vừa bị `DEL` và không còn thông tin phiên bản tối thiểu.

## 11. Soft TTL và refresh trước hạn cho key cực nóng

Một cách giảm stampede là nạp lại **trước khi key hết hạn hoàn toàn**, thường gọi là *refresh-ahead* hoặc *stale-while-revalidate* theo thiết kế cụ thể.

Giả sử:

```text
validatedAt = 10:00:00
softTTL     = 20 giây
hardTTL     = 30 giây

10:00:00–10:00:20 -> phục vụ bản hiện có
10:00:20–10:00:30 -> leader được phép refresh; có thể phục vụ stale
                      nếu chính sách nghiệp vụ cho phép
sau 10:00:30      -> không được phục vụ bản cũ nữa
                      nếu hard deadline được áp dụng nghiêm
```

```mermaid
flowchart TD
    A[GET hot key] --> B{Đã quá hard deadline?}
    B -->|Có| C[Không dùng bản cũ; đợi nguồn đủ mới hoặc trả lỗi]
    B -->|Không| D{Đã quá soft TTL?}
    D -->|Chưa| E[Trả cache hit]
    D -->|Rồi| F[Thử nạp lại, tối đa một leader]
    F --> G[Trả bản cũ nếu còn được phép trong lúc refresh]
```

Cách này giúp hàng nghìn reader không cùng chờ một lần refresh, nhưng có giới hạn:

- **Soft TTL** chỉ là thời điểm *được thử làm mới*, không bảo đảm nguồn đã được đọc đúng lúc đó.
- Nếu refresh thất bại, không được gia hạn **hard deadline** chỉ vì có traffic.
- Khi nguồn thay đổi trước hạn, invalidation vẫn cần nếu TTL không đáp ứng freshness SLO.
- Một request refresh từ replica trễ có thể tạo lại bản cũ; cần source revision/generation nếu cần.
- Refresh quá thường xuyên cho nhiều key có thể gây **background load** lớn dù hit rate đẹp.

### Caffeine `refreshAfterWrite` khác expire

Caffeine có `refreshAfterWrite` cho `LoadingCache` có loader phù hợp; refresh thường được kích hoạt khi có truy cập sau ngưỡng và có thể phục vụ bản cũ trong lúc refresh. `expireAfterWrite` xác định thời điểm mục không còn được dùng như hit hợp lệ.

```java
LoadingCache<String, ProductView> cache = Caffeine.newBuilder()
    .maximumSize(50_000)
    .refreshAfterWrite(Duration.ofSeconds(20))
    .expireAfterWrite(Duration.ofSeconds(30))
    .build(key -> authoritativeProductReader.load(key));
```

Mã minh họa này cần import và định nghĩa loader. `refreshAfterWrite(20s)` **không** bảo đảm bản mới được tải tại đúng giây thứ 20; cần kiểm tra latency/timeout và việc nguồn đọc có đủ mới không. Nếu yêu cầu hard deadline từ lần xác minh nguồn, một chỉ tiêu `expireAfterWrite` đơn lẻ có thể chưa đủ khi refresh từ dữ liệu stale hoặc qua nhiều tầng.

## 12. TTL jitter: chống đồng loạt hết hạn, nhưng không chữa hot key hit

**TTL jitter** phân tán thời điểm hết hạn của nhiều key được tạo cùng lúc:

```text
Thay vì mọi key cùng TTL=60s:
  key-1: 51s
  key-2: 56s
  key-3: 59s
  ...
```

Nếu ngân sách độ mới yêu cầu TTL tối đa 60 giây, jitter nên được chọn **không vượt 60 giây**. Tránh cộng ngẫu nhiên 0–15 giây vào hạn cứng nếu có cam kết tuổi tối đa.

Jitter hữu ích với **nhiều key** cùng được prewarm hoặc invalidate theo đợt. Nhưng nếu **chỉ một hot key** nhận 10.000 GET/s, việc đổi TTL từ 60 thành 54 giây không giảm lượng GET trong lúc hit và không tự coalesce các miss của key đó. Cần kết hợp local cache/single-flight/refresh tùy nguyên nhân.

### Jitter và hiệu quả thực tế

Nếu TTL ngắn hơn làm giảm hit rate, jitter có thể gây **nhiều miss hơn** so với TTL cố định dài; phải đo tải nguồn trong khoảng giờ cao điểm và p95/p99, thay vì chỉ nhìn biểu đồ expire “phân tán hơn”.

## 13. Hot key trong Redis Cluster: thêm shard không tự chia key

Redis Cluster ánh xạ mỗi key vào một **hash slot**, rồi ánh xạ slot tới một node/shard. Với một key đơn lẻ, **một bản ghi key thông thường nằm ở một slot**. Thêm node có thể phân tán **nhiều key** nhưng **không tự tách một key** thành nhiều bản phục vụ đọc độc lập trên các node.

```text
                   Redis Cluster
hot-key --slot S--> Node A (12.000 GET/s)
other keys --------> Node B (1.000 GET/s)
other keys --------> Node C (900 GET/s)
```

Nếu Node A quá tải vì hot key, thêm Node D rồi reshard các slot khác không mặc nhiên làm 12.000 GET/s của hot key được chia đều.

### Những hướng có thể cân nhắc

**1. Cache cục bộ trước Redis:** thường là biện pháp đơn giản nhất cho hot key nhỏ, nhiều hit và cùng nội dung giữa request.

**2. Đưa truy vấn đọc sang bản sao được phép dùng:** tùy mô hình Redis, có thể định tuyến một số lượt đọc tới replica khi chấp nhận độ trễ replication và có cách kiểm soát tính nhất quán. Replica không phù hợp nếu đọc bắt buộc phải phản ánh ghi mới ngay.

**3. Chủ động sao chép value thành nhiều key vật lý:** ví dụ:

```text
popular:v4:product:p-42:copy:0
popular:v4:product:p-42:copy:1
popular:v4:product:p-42:copy:2
popular:v4:product:p-42:copy:3
```

Client chọn một copy theo hash ổn định hoặc cơ chế phân tải. Các key không dùng cùng hash tag nếu muốn rải slot; phải kiểm tra slot thực tế. Phương án này **tăng bộ nhớ và chi phí ghi/invalidation**, đồng thời tạo nguy cơ các copy có revision/TTL khác nhau. Cần áp dụng versioned payload, đồng bộ invalidation/update và cơ chế phục hồi trước khi dùng.

**4. Thay đổi cách lưu/đường phân phối:** nếu là nội dung công khai hoặc blob lớn, CDN/edge cache, object storage, streaming hay snapshot đã phát hành có thể phù hợp hơn một Redis hot key.

Không nên dùng **random key suffix** cho mọi GET mà không có cơ chế quản lý copy; client có thể đọc một bản cũ khác nhau ở mỗi lần, khiến việc quan sát và invalidation khó khăn.

## 14. Dữ liệu dẫn xuất và chọn hot key đúng phạm vi

Hot key đôi khi là dấu hiệu thiết kế khóa quá tổng quát:

```text
catalog:all-products         -> danh sách toàn bộ catalog khổng lồ
catalog:top-products         -> nội dung dùng chung toàn hệ thống
catalog:price:t:A:id:p-42    -> một giá trị giá nhỏ
```

Nếu một key chứa dữ liệu quá lớn, chỉ nhân bản key có thể **nhân bản chi phí**. Thay vì vậy:

- Chia danh sách bằng **pagination/cursor** và chỉ cache trang thường đọc.
- Cache **projection** phù hợp với endpoint, không đính mọi chi tiết/review vào một summary.
- Phân vùng theo tenant, locale, nhóm dữ liệu nếu **đầu ra thực sự khác nhau**.
- Với kết quả tổng hợp phổ biến, cân nhắc **materialized view** hoặc precompute có revision/TTL.
- Không tách khóa theo một chiều tùy ý mà làm mất khả năng dùng chung; việc chia phải phản ánh ngữ nghĩa và nhu cầu truy cập.

**Cẩn thận với bảo mật:** nếu dữ liệu khác nhau theo actor hoặc quyền, việc dùng một hot key chung có thể làm lộ dữ liệu. Kiểm tra quyền phải chạy ở ranh giới bắt buộc cho cả cache hit và miss. Key nên gồm những chiều ảnh hưởng kết quả như tenant và phân vùng quyền phù hợp, nhưng không đưa token hoặc PII thô vào key/log.

## 15. Backpressure và rate limiting: nguồn dự phòng không vô hạn

Ngay cả khi đã có Redis và single-flight, **khả năng chịu tải của nguồn** vẫn hữu hạn. Một hot key có thể không cache được (payload quá lớn), cache đang lỗi hoặc loader liên tục timeout. Lúc đó, việc cho mọi request xuống DB có thể làm dịch vụ đổ vỡ lan rộng.

Các biện pháp bảo vệ:

1. **Bounded concurrency:** giới hạn số load nguồn đang chạy toàn service và theo key.
2. **Bounded waiter queue:** số follower chờ leader có trần; request vượt trần được trả lỗi thích hợp hoặc degraded response theo nghiệp vụ.
3. **Timeout cho từng chặng:** cache GET, lock acquisition, DB query, refresh và response.
4. **Retry với exponential backoff + jitter:** không retry đồng thời bằng khoảng cố định, có tổng ngân sách retry.
5. **Rate limiting theo actor/tenant/key:** không để bot hoặc client lỗi chiếm toàn bộ tài nguyên.
6. **Circuit breaker/bulkhead:** khi nguồn lỗi hoặc bão hòa, tránh cho mọi request tiếp tục cố tải.
7. **Degrade mode có chủ đích:** với dữ liệu tham khảo, có thể phục vụ bản stale trong hard deadline; với quyết định nhạy cảm, trả lỗi thay vì dùng bản quá cũ.

**Không coi rate limiting là thay thế cache.** Nó bảo vệ nguồn khỏi quá tải nhưng có thể làm giảm availability đối với người dùng. Nên chọn giới hạn dựa trên năng lực DB thực đo, độ ưu tiên nghiệp vụ và mục tiêu p95/p99 latency.

### Tránh retry storm

```text
1.000 request cùng miss
  -> 1.000 DB timeout
  -> mỗi request retry 3 lần ngay lập tức
  -> tổng số attempt có thể tăng lên 4.000
```

Nếu còn các lớp HTTP gateway/client cũng tự retry, lưu lượng có thể bị nhân nhiều lần. Chỉ nên **một hoặc vài lớp có trách nhiệm retry rõ ràng**; áp timeout tổng, giới hạn attempt và dùng backoff/jitter.

## 16. Negative hot key: khi mọi người cùng hỏi một ID không tồn tại

Một key không có giá trị dương vẫn có thể cực nóng, ví dụ bot liên tục gọi một mã sản phẩm không tồn tại:

```text
GET product:t:A:id:bad-id -> 10.000 request/s -> DB NOT_FOUND
```

Có thể dùng **negative caching** cho kết quả vắng mặt **đã được nguồn có thẩm quyền xác nhận**, với TTL ngắn và sentinel rõ ràng:

```json
{
  "kind": "NOT_FOUND",
  "schemaVersion": 1
}
```

Cần phân biệt:

- **NOT_FOUND:** nguồn hợp lệ xác nhận tài nguyên không tồn tại theo phạm vi truy vấn.
- **FORBIDDEN:** actor không được phép đọc; không được biến thành dấu âm dùng chung gây sai quyền.
- **TIMEOUT/ERROR:** không có kết luận tài nguyên vắng mặt.
- **CACHE_MISS:** cache chưa có một mục hợp lệ, phải kiểm tra nguồn.

Negative cache có thể giảm truy vấn nguồn khi cùng ID sai được lặp lại, nhưng nếu dữ liệu **vừa được tạo**, dấu âm phải được invalidated hoặc hết TTL sớm. Với một yêu cầu đọc cũ, dấu âm vẫn có thể được nạp **sau** sự kiện tạo; cần giới hạn độ mới hoặc revision/generation phù hợp.

Nếu client tạo hàng triệu ID ngẫu nhiên, cache mọi kết quả âm sẽ **làm phình số key**. Kết hợp kiểm tra cú pháp, quota, TTL ngắn, admission control và rate limit; negative cache không phải “chứa mọi yêu cầu sai”.

## 17. Cache hit nhanh nhưng dữ liệu cũ: trade-off đặc biệt của hot key

Với key cực nóng, **một sai lệch nhỏ có thể tác động tới rất nhiều request**. Nếu một sản phẩm có 20.000 GET/s và giá bị stale 5 giây, về mặt lưu lượng có thể có tới 100.000 lượt đọc trong khoảng đó. Không thể vì hit rate đẹp mà bỏ qua hậu quả nghiệp vụ.

Chọn cách phục vụ theo loại dữ liệu:

| Loại giá trị | Có thể phục vụ stale? | Thiết kế thường cân nhắc |
| --- | --- | --- |
| Mô tả/bài viết công khai | Có thể trong giới hạn công bố | L1 + L2, refresh sớm, invalidation và hard deadline |
| Giá hiển thị tham khảo | Có thể với thời gian ngắn | Event invalidation, revision, hiển thị ghi chú giá cuối tại checkout |
| Giá cuối khi thanh toán | Không dựa riêng vào cache stale | Xác minh tại nguồn/quote có thẩm quyền |
| Tồn kho hiển thị | Có thể theo SLO đã định | Cache để xem, ghi giữ hàng tại DB |
| Quyền truy cập cần thu hồi ngay | Không coi cache là bảo đảm duy nhất | Đường kiểm tra quyền có thẩm quyền |
| Một bảng cấu hình tắt tính năng khẩn cấp | Phụ thuộc yêu cầu an toàn | Version/generation hoặc đường kiểm tra đủ mới; không mặc định TTL dài |

**Hot key protection phải song hành với consistency.** Một hệ thống có thể đã ngăn stampede nhưng vẫn làm cả cụm cùng phục vụ dữ liệu cũ sau khi đã commit bản mới.

## 18. Đo hiệu quả và vận hành hot key

Sau khi đưa vào production, nên đo **hiệu quả giảm dồn tải** và **độ đúng**, không chỉ hit rate:

| Chỉ số | Mục đích |
| --- | --- |
| `hot_key_topk_requests` qua sampling/aggregation | Key nào nhận nhiều lượt GET nhất trong cửa sổ đo? |
| `hot_key_topk_bytes` | Key nào tốn băng thông hoặc serialize nhiều nhất? |
| `l1_hit_rate`, `l2_hit_rate` | Local cache có giảm GET Redis không? |
| `source_loads_per_key` theo top-K có giới hạn | Một lần expire có dẫn tới nhiều DB query trùng key? |
| `singleflight_leader_count` / `joined_waiters` | Bao nhiêu request được gộp vào một load? |
| `inflight_loads`, `waiter_queue_length` | Có đang tạo hàng chờ quá lớn? |
| `redis_node_cpu/network/latency` | Một shard có nghẽn dù hit rate cao? |
| `redis_evicted_keys`, `expired_keys` | Cache miss do dung lượng hay TTL? |
| `cache_refresh_failures` / refresh duration | Refresh có theo kịp traffic/nguồn? |
| `commit_to_visible_lag` và stale-read sampling | L1/L2 có giữ giá trị cũ quá cam kết không? |
| `source_qps` và p95/p99 latency | Đường bảo vệ có thực sự giảm tải backend? |
| Retry, timeout, rate-limit rejection | Có dấu hiệu retry storm hoặc client gây tải bất thường không? |

**Không gắn key thô làm label vô hạn.** Có thể dùng top-K theo cửa sổ ngắn, hash có kiểm soát và phân loại theo cache region, shard/tenant tier; lưu trace điều tra chi tiết ở nơi có quyền truy cập và retention phù hợp.

### Runbook khi một hot key gây sự cố

1. **Xác nhận đang nghẽn ở đâu:** Redis GET hit, DB load khi miss, serialize tại API hay client retry?
2. **Kiểm tra key đúng và mức độ an toàn:** đây là dữ liệu công khai, dữ liệu tenant hay kết quả cá nhân hóa?
3. **Bảo vệ nguồn ngay:** giới hạn concurrent load, coalescing, timeout/backoff, rate limit theo chính sách.
4. **Nếu Redis đang nghẽn vì hit:** bật/tăng local cache có TTL/freshness phù hợp, giảm payload hoặc dùng đường phân phối chuyên dụng.
5. **Nếu DB đang nghẽn vì miss:** single-flight, refresh sớm có kiểm soát, prewarm có chọn lọc và xử lý invalidation.
6. **Kiểm tra độ mới:** phiên bản hiện hành, event invalidation, replica lag, L1/L2, stale-fill; không đánh đổi tính đúng đắn bằng cách phục vụ stale vô hạn.
7. **Canary và đo lại:** Redis QPS, DB QPS, p95/p99 latency, memory và commit-to-visible; rollback nếu vượt ràng buộc.

Không thay đổi TTL hàng loạt hoặc `FLUSHALL` Redis khi chưa đánh giá tác động; xóa toàn bộ cache có thể tạo **miss storm lớn hơn** sự cố ban đầu.

## 19. Ma trận kiểm thử hot key

| Tình huống | Kết quả mong đợi |
| --- | --- |
| Một key nhận 10.000 GET/s khi cache còn hạn | Không nghẽn Redis/API vượt SLO; đo bytes và p99 |
| Key hết TTL khi 1.000 request tới cùng lúc | Số lượt DB load được gộp/giới hạn, không tạo 1.000 truy vấn |
| 20 API instance cùng miss | Không ngộ nhận local single-flight là global; đo tổng source loads |
| Leader loader timeout | Waiter nhận timeout/fallback có giới hạn; không đợi vô hạn |
| Lock Redis hết hạn trước khi loader kết thúc | Worker cũ không ghi đè bản mới; release chỉ đúng owner token |
| Redis Cluster hot shard | Thêm shard không mặc định chia một key; có số liệu slot/node |
| Redis GET hit nhưng value 128 KiB | Quan sát network, CPU, GC; không kết luận cache hit là miễn phí |
| Invalidate hot key sau UPDATE | Dữ liệu mới xuất hiện theo SLO, DB không bị stampede |
| Caffeine instance bỏ lỡ invalidation | TTL/hard deadline hoặc revision bảo vệ độ mới |
| Refresh từ replica chưa kịp đồng bộ | Không đặt lại hard deadline bằng một bản cũ |
| TTL jitter cho nhiều key | Giảm peak miss mà không vượt giới hạn freshness |
| Stale-while-revalidate khi nguồn lỗi | Không phục vụ bản quá hard deadline |
| Negative hot key vừa được CREATE | Dấu `NOT_FOUND` được xóa/hết hạn phù hợp; không che bản ghi mới |
| Bot gửi hàng triệu ID khác nhau | Giới hạn cardinality, rate và dung lượng cache |
| Actor tenant B gọi key của tenant A | Không dùng chung payload hoặc vượt quyền |
| Redis sập và toàn bộ request fallback | DB được bảo vệ bởi bulkhead/rate limit/degrade policy |
| Canary bật 4 bản sao cho hot key | Invalidation/TTL/revision đồng nhất giữa các copy |
| Spring `@Cacheable(sync=true)` trên nhiều node | Đo phạm vi đồng bộ thực tế, không giả định chỉ có một DB load toàn cụm |

Một bài test hữu ích là **cố tình làm loader chậm 500 ms**, cho nhiều request cùng truy cập một hot key vừa hết hạn, rồi kiểm tra số lần repository được gọi. Sau đó lặp lại với **nhiều instance**, Redis timeout, event invalidation và leader crash. Số lượt load không chỉ phụ thuộc QPS, mà cả thời gian xử lý, giới hạn waiter và cơ chế điều phối.

## 20. Bài tập thiết kế: flash sale với hot key

Một hệ thống có:

```text
20 API instance
GET /products/p-42: 12.000 request/giây
Redis Cluster: 3 primary, hot key p-42 ở shard A
Product summary: 6 KiB
Caffeine L1 hiện tại: chưa có
Redis L2 TTL: 30 giây
DB nạp product summary: 180 ms mỗi lần
Sau cập nhật giá: phải thấy giá tham khảo mới trong <= 5 giây
Checkout: phải xác minh giá cuối tại nguồn có thẩm quyền
```

Một lần `ProductChanged` xóa hot key tại T0. Nhiều API cùng nhận request và cùng truy vấn DB. Đồng thời, người quản trị bật một chương trình khuyến mãi mới làm giá đổi liên tục.

**Câu hỏi:**

1. Tính băng thông payload Redis danh nghĩa cho 12.000 GET/s nếu tất cả đều hit và mỗi value 6 KiB.
2. Trong 180 ms nạp nguồn, khoảng bao nhiêu request có thể đến nếu tốc độ 12.000 req/s không đổi?
3. Nếu bật Caffeine L1 với 99% hit trên mỗi instance, số GET/s tới Redis còn xấp xỉ bao nhiêu?
4. Vì sao `@Cacheable(sync=true)` trên mỗi instance chưa chắc khiến toàn cụm chỉ tải DB một lần?
5. Nên dùng distributed lock hay local cache để giải quyết **(a) Redis nghẽn khi hit** và **(b) DB nghẽn khi miss**? Có thể cần kết hợp gì?
6. Nếu lock giữ 300 ms nhưng loader chậm 700 ms, stale overwrite có thể xảy ra ra sao?
7. Thiết kế TTL/soft refresh/hard deadline thế nào để đáp ứng “giá tham khảo mới trong 5 giây” khi có replication lag?
8. Nếu Redis Cluster có thêm 2 node, vì sao vẫn có thể tồn tại hot shard?
9. Metric nào chứng minh giải pháp hiệu quả và vẫn đáp ứng độ mới?
10. Vì sao quyết định **chốt giá** không được lấy Redis/Caffeine làm nguồn cuối cùng dù hit rate 99,99%?

### Gợi ý tính toán

- Băng thông value: \(12.000 \times 6\ \text{KiB/s} = 72.000\ \text{KiB/s} \approx 70{,}3\ \text{MiB/s}\), chưa gồm overhead mạng.
- Trong 180 ms có khoảng \(12.000 \times 0{,}18 = 2.160\) request đến theo giả định tải đều; **không mặc định tất cả đều xuống DB** nếu có coalescing.
- Nếu hit rate Caffeine L1 thật sự 99% trên toàn bộ request này, Redis nhận khoảng \(12.000 \times 0{,}01 = 120\) GET/s qua đường L1, chưa tính refresh/invalidation khác.
- Local cache giảm tải **GET hit ở Redis**; single-flight/coordination giảm **source load khi miss**. Chọn theo số liệu thực.
- Độ mới 5 giây cần phân bổ ngân sách event, L1, L2, replica và refresh; nếu không thể xác minh nguồn kịp hạn, **không tiếp tục trả giá cũ như giá đã được bảo đảm**.

### Checklist trước khi vận hành

- [ ] Đã phân biệt hot key, hot shard và cache stampede.
- [ ] Có số liệu top-K request/bytes/load theo key và theo Redis shard trong cửa sổ ngắn.
- [ ] Đã đo hit/miss ở L1 và L2, không chỉ hit rate tổng.
- [ ] Có single-flight/giới hạn nguồn khi hot key miss, timeout và waiter budget.
- [ ] Nếu dùng distributed lock, có owner token, TTL, xử lý leader crash và version guard.
- [ ] L1 giảm GET Redis nhưng có TTL/invalidation/consistency hợp lý.
- [ ] Không xem thêm Redis shard là cách tự chia một hot key.
- [ ] Refresh/jitter không vượt hard freshness deadline và không gây background load quá mức.
- [ ] Đã kiểm soát size, tenant scope, phân quyền, negative cache và key cardinality.
- [ ] Có benchmark/canary cho hit storm, miss storm, cache failure, invalidate và replay.
- [ ] Có runbook giảm tải và rollback dựa trên Redis QPS, DB QPS, p99 và stale-read SLO.

## Kết luận

**Hot key là điểm tập trung truy cập vào một khóa, không chỉ là vấn đề cache miss.** Khi key đang hit, Redis node, mạng và CPU client vẫn có thể bị quá tải; khi key hết hạn hoặc bị invalidation, hàng nghìn request có thể cùng truy vấn nguồn và gây cache stampede. Giải pháp cần chọn theo nút thắt thực: **Caffeine L1 để giảm GET Redis**, **single-flight/distributed coordination để giảm load trùng**, **refresh, jitter và backpressure để kiểm soát dồn tải**, hoặc thay đổi cách phân phối/biểu diễn cho key quá lớn. Đồng thời phải giữ **TTL, invalidation, version guard, tenant isolation và hard freshness deadline** phù hợp với nghiệp vụ. Đánh giá bằng **QPS/key, bytes/key, tải từng shard, số source loads, latency p95/p99 và độ trễ phản ánh thay đổi**, không chỉ bằng cache hit rate.
