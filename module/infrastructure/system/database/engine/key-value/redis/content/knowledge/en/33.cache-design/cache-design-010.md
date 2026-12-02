# Khóa nóng, cache nhiều tầng và client-side caching trong Redis

Redis có độ trễ thấp, hỗ trợ String, Hash, Set, Sorted Set, Streams và nhiều cơ chế TTL, lưu bền, replication, clustering. Nhưng đặt Redis ở giữa ứng dụng và cơ sở dữ liệu **không tự bảo đảm** hệ thống chịu được lượng truy cập lớn. Nếu phần lớn request cùng đọc một key, một node Redis vẫn có thể quá tải; nếu hàng nghìn instance cùng làm mới cache khi TTL hết, database phía sau có thể bị đánh sập.

Trong chương **Thiết kế bộ nhớ đệm**, bài học này tập trung vào ba kỹ thuật liên quan:

1. **Hot key (khóa nóng):** phát hiện và giảm tải các key nhận lượng truy cập bất thường.
2. **Multi-level cache (cache nhiều tầng):** dùng cache cục bộ gần ứng dụng trước khi truy cập Redis và nguồn dữ liệu gốc.
3. **Client-side caching với Redis:** tận dụng cơ chế Redis hỗ trợ thông báo invalidation để cache tại client có thể được làm mới khi dữ liệu thay đổi.

Mục tiêu không chỉ là tăng hit rate mà còn kiểm soát **độ cũ của dữ liệu, tải của từng tầng, tính đúng đắn khi ghi và khả năng phục hồi khi Redis gặp sự cố**.

## 1. Phân biệt hot key, big key và cache stampede

**Hot key** là key được truy cập rất thường xuyên so với các key khác. Key đó có thể chứa một String chỉ vài byte. **Big key** là key có giá trị hoặc số phần tử quá lớn, chẳng hạn Hash hàng triệu field hay Sorted Set khổng lồ. Một key có thể vừa nóng vừa lớn, nhưng hai vấn đề này có nguyên nhân và biện pháp xử lý khác nhau.

| Hiện tượng | Ví dụ | Tác động |
|---|---|---|
| Hot key khi đọc | `GET catalog:product:42` nhận 30.000 request/giây | CPU, băng thông và độ trễ trên một node có thể tăng mạnh, dù mỗi lệnh có độ phức tạp thấp. |
| Hot key khi ghi | `INCR api:counter:global` chạy liên tục | Tất cả thao tác cập nhật dồn vào cùng key; việc replica đọc thay primary không giải quyết áp lực ghi. |
| Big key | `SMEMBERS users:active` trên Set rất lớn | Phản hồi lớn, nhiều dữ liệu qua mạng, thời gian xử lý và bộ nhớ tạm tăng. |
| Cache stampede | Một key nổi tiếng hết TTL; 500 request cùng gọi database để tạo lại | Database bị tăng tải đột biến; các instance có thể tiếp tục đè ghi cùng một giá trị. |
| Cache penetration | Request liên tục hỏi ID không tồn tại, cache luôn miss | Hệ thống cứ truy cập database vì không cache kết quả “không có dữ liệu”. |
| Cache avalanche | Rất nhiều key hết TTL cùng một thời điểm hoặc Redis gặp sự cố | Lưu lượng lớn đồng thời đổ về tầng dữ liệu gốc. |

Redis Cluster có **16.384 hash slot** và phân phối các slot giữa primary. Tuy nhiên, **một key thuộc về một slot**, nên thêm shard không tự chia các lệnh của chính key đó qua nhiều primary. Chuyển slot chứa hot key sang node ít bận có thể giảm tải tạm thời, nhưng không làm biến mất điểm nóng nếu key vẫn chiếm phần lớn lưu lượng.

### 1.1. Chẩn đoán trước khi chọn giải pháp

Đừng chỉ nhìn CPU tổng của cả cluster. Cần phân biệt node nào đang nghẽn, lệnh nào tạo tải, bao nhiêu byte được truyền và số request thất bại.

Một số lệnh quan sát có thể dùng trong môi trường được cấp quyền:

```bash
redis-cli INFO stats
redis-cli INFO commandstats
redis-cli INFO cpu
redis-cli INFO memory
redis-cli SLOWLOG GET 20
redis-cli LATENCY DOCTOR
```

- `INFO commandstats` cho số lượt và thời gian xử lý theo **loại lệnh**, không cho biết key cụ thể. `SLOWLOG` chỉ ghi nhận thời gian thực thi lệnh ở server vượt ngưỡng cấu hình; không đo đầy đủ network I/O hoặc tổng độ trễ của request.
- `redis-cli --bigkeys` hỗ trợ tìm key lớn bằng quá trình quét. Chạy có kiểm soát trên tập dữ liệu lớn; không nhầm công cụ này với cách phát hiện key được truy cập nhiều.
- `redis-cli --hotkeys` sử dụng thông tin tần suất truy cập của chính sách eviction **LFU**, nên chỉ hữu ích khi Redis được cấu hình với chính sách LFU thích hợp; không đổi chính sách eviction trên production chỉ để dùng công cụ này.
- `MONITOR` cho phép quan sát lệnh đang thực thi nhưng có chi phí lớn, có thể làm lộ dữ liệu nhạy cảm và giảm hiệu năng. Tránh bật kéo dài trên production.
- Ở tầng ứng dụng hoặc proxy, lấy mẫu số lần truy cập theo **key pattern đã chuẩn hóa** (ví dụ `catalog:product:{id}`), đo tần suất theo key và tách read/write. Không đưa nguyên session ID, token hay PII vào metric label/log vì nguy cơ lộ dữ liệu và bùng nổ cardinality.

Các tín hiệu cần theo dõi gồm Redis ops/giây theo node, network ingress/egress, CPU, hit/miss, p95/p99 latency, số kết nối, độ trễ database, tốc độ tạo key và số lỗi timeout. Khi cùng một key dẫn đầu lưu lượng, hãy xác minh dữ liệu đó **thật sự cần giữ nguyên một bản sao duy nhất** hay có thể phục vụ từ các tầng đọc.

## 2. Các cách giảm tải hot key

Không có một kỹ thuật phù hợp với mọi hot key. Quyết định phụ thuộc vào **đọc hay ghi, kích thước value, mức chấp nhận dữ liệu cũ và giới hạn nhất quán**.

| Cách tiếp cận | Phù hợp | Chi phí hoặc giới hạn |
|---|---|---|
| **L1 in-process cache** với TTL ngắn | Key đọc thường xuyên, ít thay đổi, có thể chịu stale vài giây | Bản sao nằm trên mỗi instance, cần giới hạn bộ nhớ và chính sách invalidation. |
| **Request coalescing / singleflight** | Nhiều request đồng thời miss cùng key | Giảm các truy vấn trùng lặp **trong một instance**; nhiều instance vẫn có thể cùng tải từ Redis/DB. |
| **Stale-while-revalidate** | Dữ liệu đọc chấp nhận cũ trong một khoảng ngắn | Phải đặt giới hạn stale và chạy refresh có kiểm soát. |
| **Đọc từ replica** | Read-heavy, chấp nhận replication lag | Replication thường bất đồng bộ; dữ liệu đọc có thể cũ và áp lực trên primary không biến mất với các lệnh ghi. |
| **Precompute/materialized view** | Dữ liệu tổng hợp đắt đỏ như bảng xếp hạng | Cần pipeline cập nhật; phải có chiến lược nếu refresh thất bại. |
| **Tách hoặc nhân bản key đọc** | Hot key vẫn quá tải sau khi thêm cache gần ứng dụng | Phải đồng bộ nhiều bản sao; dễ làm phát sinh dữ liệu lệch và chi phí ghi. |
| **Rate limiting, load shedding** | Truy cập bất thường, spike hoặc client không đáng tin | Cần chính sách ưu tiên request; có thể phải từ chối hoặc trả dữ liệu cũ. |

**Ví dụ:** sản phẩm đang khuyến mại có JSON 3 KB và nhận 30.000 lượt đọc/giây. Nếu mỗi request đều `GET` từ cùng một primary, Redis có thể phải trả khoảng **90 MB/giây dữ liệu payload** (chưa tính giao thức, TLS, mạng). Cache L1 có hit rate 95% sẽ giảm số lần đọc Redis xuống khoảng **1.500 lượt/giây**, tương đương khoảng 4,5 MB/giây payload, trong điều kiện lưu lượng và phân phối request giả định như trên. Số thực tế phải đo vì hit rate có thể khác nhau giữa các instance.

### 2.1. Đặc biệt lưu ý hot key ghi

Không giải quyết `INCR global:views` bằng cách cho mỗi instance cập nhật một bản sao thiếu kiểm soát rồi xem đó là cùng một counter. Nếu nghiệp vụ chỉ cần thống kê gần đúng, có thể **shard counter**:

```text
views:article:42:part:00
views:article:42:part:01
views:article:42:part:02
...
views:article:42:part:15
```

Mỗi request chọn một phần dựa trên hash/nguồn ngẫu nhiên phù hợp, thao tác `INCR` chỉ trên phần đó; định kỳ cộng các phần để hiển thị tổng. Đổi lại, kết quả tổng không còn cập nhật tức thời, thao tác đọc phức tạp hơn và phải xử lý phần thiếu khi node lỗi. Trong Redis Cluster, các phần cần được phân tán **qua slot khác nhau**; đừng gán chung một hash tag khiến chúng cùng slot. Đối với số dư, tồn kho, thanh toán hoặc counter cần chính xác tuyệt đối, chọn nơi ghi có cam kết nhất quán phù hợp rồi mới tính phương án cache.

## 3. Kiến trúc cache nhiều tầng L1 – L2 – nguồn dữ liệu

Mô hình thường gặp ở ứng dụng Java:

```mermaid
flowchart TD
    R["HTTP request"] --> A["L1: Caffeine / cache trong JVM"]
    A -->|"Hit"| H["Trả kết quả"]
    A -->|"Miss"| B["L2: Redis"]
    B -->|"Hit"| C["Ghi L1 TTL ngắn"]
    C --> H
    B -->|"Miss"| D["Nguồn dữ liệu: database / dịch vụ"]
    D --> E["Tạo dữ liệu cache, đặt TTL + jitter"]
    E --> F["Ghi Redis L2"]
    F --> G["Ghi L1"]
    G --> H
```

- **L1 – local cache:** bộ nhớ trong process, thường dùng Caffeine. Truy cập rất nhanh, không cần mạng; mỗi instance có tập dữ liệu và vòng đời riêng. Số instance tăng thì **tổng bộ nhớ L1** cũng tăng.
- **L2 – Redis:** chia sẻ giữa các instance, giảm truy vấn database. Redis giữ TTL, có thể làm cache trung tâm và hỗ trợ tracking/invalidation. Khi Redis Cluster reshard hoặc failover, client phải có cấu hình kết nối và topology discovery phù hợp.
- **Nguồn dữ liệu gốc:** database hoặc dịch vụ được phép trả dữ liệu authoritative. Redis trong mô hình cache-aside là một bản sao; dữ liệu quan trọng phải có nơi lưu và khôi phục theo yêu cầu nghiệp vụ.

### 3.1. Đọc theo cache-aside

1. Kiểm tra L1 theo key và version/namespace nếu có.
2. Nếu miss L1, đọc L2 Redis. Nếu hit, có thể ghi vào L1 với TTL ngắn hơn TTL còn lại của dữ liệu nếu cần ràng buộc tuổi dữ liệu.
3. Nếu miss L2, đọc nguồn gốc; khi hợp lệ, ghi L2 và L1. Với dữ liệu không tồn tại, quyết định có **negative cache** hay không.
4. Nếu Redis/database chậm hoặc lỗi, tuân theo deadline, circuit breaker và chính sách fallback; không phát retry không giới hạn.

Trong hệ thống có nhiều process, **cache L1 của instance A không tự biết L1 của instance B đã thay đổi**. TTL là cơ chế chặn tuổi dữ liệu đơn giản; invalidation rút ngắn khoảng stale khi update xuất hiện.

### 3.2. Hit rate và chi phí từng tầng

Giả sử có 50.000 request/giây, tỷ lệ hit L1 toàn hệ thống 97% và tỷ lệ hit L2 trên **những lần đã miss L1** là 95%:

```text
Lưu lượng vào Redis ≈ 50.000 × (1 - 0,97) = 1.500 request/giây
Lưu lượng vào database ≈ 1.500 × (1 - 0,95) = 75 request/giây
```

Đây là phép tính kỳ vọng dưới giả định mọi request cần đúng một lần lookup và không có refresh/prefetch/retry. Khi thiết kế, cộng thêm tải từ invalidation, kiểm tra sức khỏe, dữ liệu lớn, lỗi và các request cache miss đồng thời. Đo **L1 hit ratio, L2 hit ratio trên số miss L1, và database QPS** thành các metric riêng; chỉ một hit rate chung có thể che giấu việc Redis hoặc DB quá tải.

## 4. TTL, invalidation và vấn đề dữ liệu cũ

Cache nhanh nhưng sai dữ liệu có thể gây lỗi nghiệp vụ. Với dữ liệu giá, trạng thái sản phẩm, phân quyền, giỏ hàng hay tồn kho, cần định nghĩa rõ **tối đa được cũ bao lâu** trước khi đặt TTL.

| Chính sách | Cách hoạt động | Khi nên dùng |
|---|---|---|
| TTL ngắn | L1 tự hết hạn sau một thời gian | Dữ liệu đọc nhiều, thay đổi chậm; chấp nhận stale trong thời gian TTL. |
| TTL + jitter | Thêm thời gian ngẫu nhiên vào TTL từng key | Hạn chế hàng loạt key hết hạn cùng lúc; không đồng nhất dữ liệu cũ cho mọi nghiệp vụ. |
| Event-driven invalidation | Khi cập nhật thành công, gửi thông báo xóa/làm mới cache | Cần phản ứng nhanh với thay đổi; thông báo có thể trễ hoặc mất nếu kênh không bền vững. |
| Redis server-assisted tracking | Redis gửi thông báo về key có thay đổi đến client đã theo dõi | Giảm stale trong điều kiện kết nối và tracking hoạt động; cần chính sách khi mất thông báo. |
| Versioned/immutable cache key | Version trở thành một phần key, update tạo bản mới | Hạn chế việc bản dữ liệu cũ đè lên bản mới; cần quản lý con trỏ version và vòng đời key cũ. |
| Read-through với xác nhận version | Kiểm tra version trước khi chấp nhận dữ liệu vừa nạp | Phù hợp khi có nguồn version đáng tin và cần tránh race khi refill. |

### 4.1. Vì sao “ghi DB rồi DEL cache” vẫn có race?

Xét hai request cùng key `catalog:product:42`:

```text
T1 Reader: cache miss, bắt đầu đọc bản cũ từ database
T2 Writer: commit bản mới vào database
T2 Writer: DEL catalog:product:42 ở Redis
T1 Reader: nhận kết quả đọc cũ và SET lại bản cũ vào Redis
```

Cache đã bị xóa nhưng sau đó lại bị lấp bằng dữ liệu cũ. Redis không hỏng; trình tự hai luồng hợp lệ nhưng chiến lược invalidation chưa giải quyết cạnh tranh.

Giải pháp thực tế có nhiều mức bảo đảm:

- Với dữ liệu không quá nhạy, **TTL hữu hạn + invalidation sau commit + theo dõi stale** có thể đủ; phải chấp nhận khả năng cũ trong một khoảng thời gian.
- Dùng **version dữ liệu** từ nguồn gốc để ngăn một lần refill với version cũ ghi đè version mới. Có thể lưu version trong value và dùng thao tác so sánh/ghi có điều kiện nguyên tử ở Redis; việc đọc nguồn version cũng phải đúng ngữ nghĩa cần bảo đảm.
- Dùng key gắn version, ví dụ `catalog:product:42:v17`. Cơ chế công bố version hiện tại phải được đồng bộ với commit và có cách làm mới; chỉ đổi tên key không tự tạo strong consistency.
- Với dữ liệu quan trọng, phối hợp transaction/outbox, cơ chế ghi có điều kiện hoặc nguồn dữ liệu mạnh hơn thay vì hứa hẹn cache luôn đúng ngay sau mọi cập nhật.

**Cần phân biệt hai thứ:** xóa cache sau khi giao dịch DB commit là một thao tác tốt để giảm cửa sổ stale, nhưng **không phải một giao dịch nguyên tử** bao trùm Redis và DB. Nếu mạng mất đúng lúc xóa cache, một event outbox bền vững có thể giúp retry invalidation; trong thời gian đó vẫn cần TTL và giám sát.

### 4.2. Negative caching và stale-while-revalidate

Với ID không tồn tại, có thể lưu sentinel riêng (ví dụ `{"missing":true}`) trong **TTL rất ngắn**. Phân biệt “không tồn tại” với lỗi timeout/Redis unavailable; tuyệt đối không cache lỗi hệ thống như một kết quả “không có dữ liệu”. Nếu ID vừa được tạo, negative cache vẫn có thể trả sai cho đến khi hết TTL hoặc bị invalidation.

Stale-while-revalidate dùng hai hạn:

- **Soft TTL:** hết hạn thì kích hoạt refresh nền (giới hạn một tác vụ làm mới cho mỗi key), nhưng có thể trả dữ liệu cũ trong lúc chờ.
- **Hard TTL:** vượt quá ngưỡng thì không được tiếp tục trả dữ liệu cũ; request phải đọc nguồn phù hợp hoặc trả lỗi theo chính sách.

Ví dụ trang danh mục có thể chấp nhận stale 5 giây; trạng thái thu hồi quyền truy cập hoặc giá trị liên quan thanh toán thường không nên dựa vào cache stale theo cách này.

## 5. Ví dụ Java: L1 Caffeine, L2 Redis và database

Ví dụ sau sử dụng Spring Boot, Spring Data Redis, Caffeine và repository cung cấp JSON sản phẩm. L1 có thời gian sống **2 giây**, L2 có TTL **90–119 giây** với jitter; chọn thời gian này chỉ để minh họa một danh mục sản phẩm cho phép dữ liệu cũ rất ngắn.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductCacheService {
    private final StringRedisTemplate redis;
    private final CatalogRepository repository;

    private final Cache<Long, String> l1 = Caffeine.newBuilder()
            .maximumSize(10_000)
            .expireAfterWrite(Duration.ofSeconds(2))
            .build();

    public ProductCacheService(
            StringRedisTemplate redis, CatalogRepository repository) {
        this.redis = redis;
        this.repository = repository;
    }

    public String findJson(long productId) {
        // Cache.get thực thi một mapping function cho cùng key ở một thời điểm.
        return l1.get(productId, this::loadFromRedisOrDatabase);
    }

    private String loadFromRedisOrDatabase(Long productId) {
        String key = "catalog:product:" + productId;
        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            return cached;
        }

        String json = repository.findProductJsonById(productId);
        if (json == null) {
            return null; // Ví dụ này chưa negative-cache kết quả không tồn tại.
        }

        long seconds = 90 + ThreadLocalRandom.current().nextInt(30);
        redis.opsForValue().set(key, json, Duration.ofSeconds(seconds));
        return json;
    }

    // Gọi khi event cập nhật sản phẩm đã được xử lý thành công.
    public void invalidateLocally(long productId) {
        l1.invalidate(productId);
    }
}
```

`CatalogRepository` là giao diện của tầng dữ liệu trong ứng dụng, có phương thức `findProductJsonById(long)`. Đoạn mã chỉ minh họa **read path và cấu hình TTL**, không tự giải quyết race refill và nhất quán giữa nhiều instance. Trong triển khai thật, cần thêm:

- Invalidation tại Redis khi update đã commit, cùng thông báo đến các L1 khác hoặc cơ chế client tracking; khi nhận event liên quan key, gọi `invalidateLocally`.
- Chiến lược chống refill cũ (version/conditional write) nếu dữ liệu không được phép stale theo TTL đã chọn.
- Timeout, circuit breaker, fallback có kiểm soát khi Redis lỗi; tránh mọi instance ồ ạt truy vấn database. Nếu Redis `GET`/`SET` lỗi, ví dụ hiện tại sẽ ném exception theo hành vi mặc định của client.
- Bound bộ nhớ cho value lớn, metrics L1 eviction/hit/miss, phân tách namespace/tenant, hỗ trợ serialization ổn định. `maximumSize(10_000)` giới hạn số entry theo cơ chế ước lượng, không giới hạn chính xác số byte bộ nhớ.
- Phân biệt TTL Redis còn lại khi nạp từ L2 vào L1. Nếu L2 key gần hết hạn hoặc có quy tắc hết hạn nghiệp vụ, L1 tuyệt đối không được kéo dài tính hợp lệ của dữ liệu quá giới hạn cho phép.

**Điểm đáng chú ý:** Caffeine giúp gom các lần load đồng thời cho **cùng key trong một JVM** khi dùng `Cache.get(key, mappingFunction)`. Nếu có 20 instance, các instance vẫn có thể cùng miss. Khi mức cache stampede vượt khả năng chịu của Redis/DB, cần thêm giới hạn concurrency ở tầng dùng chung hoặc chiến lược stale-while-revalidate.

## 6. Redis server-assisted client-side caching

Từ **Redis 6**, server hỗ trợ **client-side caching** qua lệnh `CLIENT TRACKING`. Redis có thể thông báo khi những key client đang cache bị sửa/xóa, nhờ đó client xóa bản L1 và lấy lại dữ liệu ở lần đọc sau.

Khác với cơ chế client tự subscribe vào một kênh sự kiện nghiệp vụ, Redis tracking dựa trên các key được truy cập và các thay đổi mà Redis xử lý. Cơ chế này **gửi invalidation**, không tự chuyển value mới vào cache và không tự cập nhật mọi cache trong ứng dụng.

### 6.1. Tracking mặc định theo từng key

Với RESP3, server có thể gửi **push message** chứa invalidation trên kết nối client. Ví dụ thử trong môi trường phát triển với hai terminal:

Terminal A:

```bash
redis-cli -3
```

Trên kết nối A:

```redis
CLIENT TRACKING ON
GET catalog:product:42
```

Terminal B sử dụng kết nối khác:

```redis
SET catalog:product:42 "{\"name\":\"Bản mới\"}"
```

Khi có thay đổi, Redis gửi thông báo invalidation cho client đang theo dõi key (cách công cụ hiển thị push message phụ thuộc client và chế độ tương tác). Client cần tự loại entry `catalog:product:42` khỏi L1 trước lần dùng tiếp theo.

**Lưu ý:** ví dụ giả định kết nối A đang hoạt động và Redis có hỗ trợ RESP3. Chỉ bật `CLIENT TRACKING ON` ở mức giao thức không làm một `HashMap` hay Caffeine cache tự xử lý invalidation. Ứng dụng cần driver hỗ trợ đọc push message, callback xóa cache và quản lý lifecycle của kết nối tracking.

### 6.2. Ba cách theo dõi phổ biến

| Chế độ | Ví dụ lệnh | Ý nghĩa và đánh đổi |
|---|---|---|
| Theo dõi mặc định | `CLIENT TRACKING ON` | Redis theo dõi key client truy cập để gửi invalidation; server phải lưu trạng thái theo dõi. |
| Opt-in | `CLIENT TRACKING ON OPTIN` rồi `CLIENT CACHING YES` trước lệnh đọc muốn track | Chỉ track những lần đọc được đánh dấu; phù hợp khi ứng dụng chỉ cache một tập key. |
| Broadcast theo prefix | `CLIENT TRACKING ON BCAST PREFIX catalog:` | Redis gửi invalidation cho các key có prefix phù hợp, không cần biết client đã đọc key nào; có thể tạo nhiều thông báo hơn. |

Với `OPTIN`, `CLIENT CACHING YES` áp dụng cho lệnh tiếp theo trên **cùng kết nối**. Nếu dùng connection pool, pipeline hoặc multiplexing, logic chọn lệnh nào được track phải được driver thực hiện đúng thứ tự; không tự chạy `CLIENT CACHING YES` ở một kết nối rồi đọc key trên kết nối khác.

`BCAST` hữu ích khi mọi instance cache các key có cùng prefix nhưng số client/key lớn. Tuy nhiên, broadcast thông báo về cả những key instance chưa cache; prefix quá rộng như `user:` có thể tạo lượng invalidation lớn và tốn tài nguyên mạng. Thiết kế prefix theo nhóm dữ liệu cụ thể, tránh gộp các tenant hoặc dữ liệu có độ nhạy khác nhau một cách tùy tiện.

### 6.3. RESP2, RESP3 và kết nối nhận thông báo

- **RESP3:** invalidation có thể được gửi bằng push message trên kết nối đang chạy lệnh; driver phải hỗ trợ parse và dispatch callback.
- **RESP2:** thường dùng một kết nối riêng `SUBSCRIBE __redis__:invalidate`, lấy client ID của kết nối nhận, rồi bật tracking ở kết nối thực hiện lệnh với `CLIENT TRACKING ON REDIRECT <client-id>`. Kết nối nhận thông báo phải được duy trì; một subscription mất kết nối không tự phát lại các invalidation đã bỏ lỡ.
- **Redirect/tracking lifecycle:** thay connection, reconnect, failover hoặc đổi node Redis Cluster có thể yêu cầu đăng ký tracking lại theo các kết nối mới. Không giả định chỉ bật một lần lúc startup là đủ vĩnh viễn.

Redis Cluster có nhiều node xử lý các key khác nhau. Client tracking phải được tổ chức phù hợp với những kết nối và node có chứa key; cấu hình một seed node rồi cho rằng mọi invalidation của cả cluster sẽ đi qua một kết nối duy nhất là không đúng.

### 6.4. Invalidation không tương đương strong consistency

Các thông báo invalidation là cơ chế hữu ích để giảm dữ liệu cũ nhưng **không phải nhật ký sự kiện bền vững**, không tự đảm bảo exactly-once và không thay thế transaction ứng dụng. Tình huống có thể xảy ra:

1. Client đọc value cũ từ Redis, đang chuẩn bị đưa value vào L1.
2. Redis cập nhật key và gửi invalidation.
3. Callback xóa entry L1 trước khi luồng đọc kịp ghi value cũ vào.
4. Luồng đọc ghi value cũ trở lại L1 **sau khi callback đã xóa**.

Nếu không phối hợp giữa **cache-fill** và **invalidation**, hệ thống vẫn phục vụ stale dù thông báo đã đến đúng lúc.

Một thiết kế phòng vệ có thể dùng **generation counter** cho mỗi key trong L1:

```text
read(key):
    g0 = generation[key]
    value = read_redis(key)
    if generation[key] != g0:
        # Có invalidation khi đang fetch, không chấp nhận bản vừa lấy.
        retry_with_bound_or_return_without_caching()
    else:
        cache_l1_if_generation_still_equals(key, g0, value)

on_invalidation(key):
    atomically:
        generation[key] += 1
        remove_l1(key)
```

Phép **kiểm tra generation và ghi L1** phải phối hợp nguyên tử với việc tăng generation/xóa L1; nếu chỉ kiểm tra rồi ghi riêng biệt, race vẫn tồn tại. Pseudocode này là mô hình kiểm soát local race, chưa giải quyết trường hợp **client bỏ lỡ invalidation vì mất kết nối**.

Khi phát hiện mất kết nối nhận invalidation, thay primary, chuyển node hoặc không thể khôi phục trạng thái tracking đáng tin cậy, lựa chọn an toàn là **xóa cache L1 liên quan hoặc vô hiệu hóa generation cũ, thiết lập tracking lại trước khi tiếp tục tin vào các entry hiện có**. Dùng TTL giới hạn làm hàng rào bổ sung. Nếu ứng dụng đòi hỏi đọc nhất quán mạnh, thiết kế phải có bước đọc/xác nhận từ nguồn authoritative thay vì chỉ trông vào tracking.

## 7. Cơ chế invalidation nên chọn theo yêu cầu dữ liệu

Redis hỗ trợ Pub/Sub, keyspace notifications, Streams và client tracking, nhưng chúng phục vụ các mục đích khác nhau:

| Kênh | Thông tin mang theo | Có thể mất sự kiện khi subscriber offline? | Phù hợp |
|---|---|---|---|
| `CLIENT TRACKING` | Key bị invalidation (client tự xóa local copy) | Có; cần phục hồi trạng thái cache khi reconnect | Cache đọc Redis ở L1, giảm stale. |
| Pub/Sub nghiệp vụ | Event do ứng dụng phát ra, có thể chứa ID/version | Có; Pub/Sub không lưu backlog cho subscriber offline | Đồng bộ cache best-effort, chấp nhận TTL làm lớp bảo vệ. |
| Keyspace notifications | Event Redis cho thao tác key, khi đã bật cấu hình tương ứng | Có; không bền vững, thêm overhead | Quan sát/tiện ích hoặc invalidation best-effort. |
| Redis Streams / outbox | Event có ID; consumer group có thể quản lý đọc lại/pending | Có khả năng phát lại trong giới hạn retention và vận hành; vẫn cần idempotency | Quy trình cập nhật cache cần khả năng truy hồi và retry. |

Ngay cả dùng Streams, nếu event được tạo sau khi database đã commit bằng một thao tác độc lập, vẫn có thể có khoảng trống khi process chết trước khi phát event. **Transactional outbox** ghi bản ghi event cùng giao dịch database là phương án cho hệ thống cần đảm bảo sự kiện cập nhật không bị quên. Consumer invalidation cũng phải idempotent và xử lý lại an toàn.

**Chọn mức bảo đảm theo nhóm dữ liệu**:

- Danh mục sản phẩm, bài viết, cấu hình ít thay đổi: L1 TTL ngắn + Redis L2 + invalidation best-effort thường hiệu quả.
- Bảng xếp hạng Sorted Set: có thể cache snapshot top-N với TTL ngắn; khi điểm thay đổi nhiều, cân nhắc mức stale chấp nhận thay vì invalidate toàn bộ mỗi lần `ZINCRBY`.
- Set/Hash có thay đổi thường xuyên: cache toàn bộ có thể tốn bộ nhớ và tạo invalidation liên tục; cân nhắc cache field hoặc kết quả query được định danh rõ ràng.
- Stream chứa sự kiện nghiệp vụ: không đặt L1 như nguồn sự thật của `XREADGROUP`, pending state hay acknowledgment; hành vi consumer cần do Redis và quy trình xử lý sự kiện điều khiển.
- Session, phân quyền, số dư, tồn kho: cần xác định tính đúng đắn và thời gian thu hồi hiệu lực; một tầng cache cục bộ không kiểm soát có thể làm lộ quyền cũ hoặc bán vượt tồn.

## 8. Chống cache stampede ở nhiều tầng

Giảm tải hot key bằng L1 có thể chuyển vấn đề sang **thời điểm hết hạn**: hàng nghìn instance cùng miss rồi đổ dồn vào Redis hoặc database. Nên kết hợp nhiều cơ chế:

1. **TTL jitter:** phân tán mốc hết hạn của các key; đặc biệt hữu ích cho batch pre-warm hoặc cache được tạo cùng lúc.
2. **Singleflight cục bộ:** nhiều request cùng key trong một JVM chờ chung kết quả load, thay vì cùng tạo truy vấn.
3. **Giới hạn concurrency dùng chung:** khi miss L2, chỉ một nhóm nhỏ tiến hành refresh; các request khác chờ có giới hạn hoặc nhận bản stale có chính sách.
4. **Soft/hard TTL:** phục vụ bản cũ trong khoảng an toàn và làm mới nền; tránh quá nhiều refresh khi lưu lượng tăng.
5. **Backoff, circuit breaker và load shedding:** khi Redis hoặc database suy giảm, cắt sớm hoặc trả fallback thích hợp để giữ hệ thống còn hoạt động.

Ví dụ coordination đơn giản ở Redis:

```redis
SET lock:catalog:product:42 <random-token> NX PX 5000
```

Chỉ bên nhận `OK` được phép tạo lại cache trong thời gian lock còn hiệu lực. Các bên khác có thể chờ **có timeout và jitter**, dùng bản stale hợp lệ hoặc trả lỗi. Khi thả lock phải **so sánh token rồi mới xóa** bằng thao tác nguyên tử (thường dùng Lua), tránh xóa lock mà tiến trình khác đã nhận sau khi lock cũ hết hạn.

Lock TTL chỉ là cơ chế phối hợp hữu hạn: nếu làm mới mất hơn 5 giây, có thể xuất hiện hai tác vụ cùng chạy; nếu process chết, lock tự hết hạn. Với **cache regeneration** có thể chấp nhận việc tính lại nhiều lần nhưng cần tránh kết quả cũ ghi đè mới. Với thao tác kinh doanh đòi hỏi exclusivity nghiêm ngặt, Redis lock đơn giản không thay thế được thiết kế giao dịch/đồng bộ phù hợp.

## 9. Giám sát cache nhiều tầng và client-side caching

Một thay đổi chỉ được coi là hiệu quả nếu giảm tải **đúng chỗ** và không làm tăng lỗi dữ liệu.

| Nhóm metric | Cần quan sát |
|---|---|
| L1 | Hit/miss theo key pattern, eviction count, kích thước cache, bộ nhớ JVM/GC, tuổi dữ liệu và số lần invalidate. |
| L2 Redis | Hit/miss, ops/s theo node, CPU, network bytes, p95/p99 latency, connection count, memory, evictions, số redirect khi cluster đổi topology. |
| Tracking/invalidation | Số event đã nhận, độ trễ nhận/xử lý, lần mất kết nối, lần xóa toàn bộ cache vì reconnect, lượng event theo prefix. |
| Nguồn dữ liệu | Query/s, latency, connection pool, số lần load đồng thời, lỗi và mức tải đột biến. |
| Đúng đắn | Tỷ lệ stale được phát hiện bằng sampling/version, lỗi negative cache, dữ liệu bị trả quá hard TTL, số request bị fallback. |
| Hiệu năng hệ thống | p50/p95/p99 response time, error rate, throughput, tỷ lệ request bị timeout hoặc load shedding. |

Tránh gắn từng raw key vào metric label ở quy mô hàng triệu key. Có thể theo dõi **top-K hot key có kiểm soát** trong một bảng phân tích riêng, đồng thời giữ metric vận hành theo namespace hoặc nhóm nghiệp vụ. Đối với ứng dụng nhiều tenant, cần theo dõi tải theo tenant để một tenant tạo hot key không làm giảm chất lượng của tenant khác.

### Kịch bản diễn tập tối thiểu

Giả sử có 10 instance Java, Redis Cluster ba primary, database chứa thông tin sản phẩm. Một sản phẩm nổi bật tăng lên 30.000 GET/giây.

1. **Baseline:** đo ops/s trên primary giữ key, p99 ứng dụng, băng thông Redis, database QPS và hit rate của cache hiện tại.
2. **Bật L1 TTL 2 giây:** đo lại hit L1, tải Redis và bộ nhớ JVM. Kiểm tra liệu dữ liệu cũ 2 giây có phù hợp sản phẩm này không.
3. **Kích hoạt invalidation:** cập nhật giá sản phẩm, kiểm tra thời gian để cả 10 instance thôi trả value cũ. Mô phỏng một instance mất kết nối nhận event rồi reconnect; xác minh cache được xóa/đồng bộ theo chính sách.
4. **Kích hoạt stampede:** làm nhiều entry hết TTL gần đồng thời. Đo số truy vấn database trùng lặp và tác dụng của singleflight/soft TTL.
5. **Mô phỏng lỗi Redis:** chặn tạm kết nối trên staging. Xác nhận circuit breaker/deadline ngăn hàng nghìn request cùng dồn vào database và hệ thống phục hồi sau khi kết nối trở lại.
6. **Đánh giá đúng đắn:** so sánh JSON, version, TTL, hit rate, cache miss và p99 với SLO. Không chỉ nhìn throughput mà bỏ qua stale/độ chính xác dữ liệu.

**Kỳ vọng:** Sau tối ưu, Redis xử lý ít request hơn, database không bị đỉnh tải bất thường, các thay đổi dữ liệu phản ánh theo thời hạn chấp nhận và lỗi kết nối không khiến L1 giữ stale vô thời hạn.

## 10. Những sai lầm thường gặp

| Sai lầm | Vì sao gây vấn đề | Hướng xử lý |
|---|---|---|
| Tăng số shard để xử lý một hot key | Một key vẫn thuộc một slot/primary. | L1, precompute, replica read khi chấp nhận stale hoặc phân tách dữ liệu đúng ngữ nghĩa. |
| Chỉ cache Redis, mọi request vẫn đi qua một key | Redis có thể trở thành điểm nghẽn CPU/băng thông. | L1 cache gần ứng dụng và đo hit rate. |
| TTL không giới hạn vì đã có Pub/Sub hoặc tracking | Mất thông báo khi disconnect có thể để stale vô hạn. | TTL có trần và xóa cache khi mất trạng thái tracking đáng tin. |
| Tin rằng invalidation đã đến thì không còn race | Luồng đọc có thể ghi bản cũ sau khi callback xóa. | Generation/version và phối hợp atomic giữa fill/invalidate. |
| Dùng `GET` → `SET` vô điều kiện cho cache cần đúng version | Reader cũ có thể ghi đè kết quả reader mới. | Conditional write, versioned key hoặc mô hình consistency phù hợp. |
| Retry mọi thao tác Redis khi timeout | Có thể làm tăng đột biến tải, tác dụng phụ bị lặp với ghi. | Retry budget, backoff/jitter, idempotency, deadline. |
| Bật tracking trên pool mà không quản lý kết nối | Tracking gắn với kết nối cụ thể; lệnh và invalidation có thể lệch nhau. | Sử dụng hỗ trợ chính thức của driver và lifecycle rõ ràng. |
| Cache mọi dữ liệu trong JVM không giới hạn | Bộ nhớ và GC tăng, eviction kém, gây OOM khi thêm instance. | Bounded cache theo kích thước/byte, theo dõi value size và GC. |
| Cache trạng thái xác thực dài hạn | Quyền bị thu hồi vẫn được sử dụng. | TTL phù hợp yêu cầu bảo mật, invalidation đáng tin hoặc kiểm tra authoritative. |

## 11. Bài tập áp dụng

Một hệ thống thương mại điện tử dùng Spring Boot và Redis Cluster để cache thông tin sản phẩm, Set danh mục và Sorted Set bảng xếp hạng. Mỗi đợt flash sale có khoảng 40.000 request/giây tập trung vào một sản phẩm; cache Redis đang đặt TTL 10 phút. Khi hết TTL, database nhận hàng nghìn truy vấn đồng thời. Thông tin sản phẩm có thể cũ tối đa **3 giây**, nhưng trạng thái tồn kho cần độ chính xác cao hơn.

Hãy thiết kế giải pháp và chỉ rõ:

1. Phân biệt đâu là hot key, đâu là big key, cách đo từ metrics ứng dụng/Redis mà không thu thập raw ID nhạy cảm.
2. Chọn L1/L2, TTL, jitter và singleflight. Nếu dùng Caffeine, giải thích tại sao mỗi JVM có hit rate riêng.
3. Chọn `CLIENT TRACKING` theo key, `OPTIN` hoặc `BCAST PREFIX`; cách nhận invalidation khi Redis Cluster có nhiều node và khi client mất kết nối.
4. Mô tả race giữa read refill và write invalidation; đưa ra cơ chế generation/version hoặc nêu rõ stale tối đa có thể chấp nhận.
5. Tách cache sản phẩm khỏi logic tồn kho: nêu nguồn authoritative của tồn kho và cách tránh bán vượt khi Redis failover.
6. Lập bảng đo trước/sau: Redis QPS, DB QPS, L1 hit rate, p99, lượng stale, số invalidation bỏ lỡ và thời gian phục hồi.

Một thiết kế hợp lệ có thể dùng L1 TTL tối đa 1–2 giây, L2 Redis có TTL dài hơn với jitter, invalidation khi giá sản phẩm thay đổi và hard TTL để chặn stale. Nạp lại sản phẩm qua singleflight, có rate limit khi database suy giảm. Với tồn kho, không dùng cache sản phẩm làm cơ sở duy nhất để trừ hàng; cập nhật/kiểm tra tại hệ thống giao dịch authoritative và xử lý idempotency.

**Tiêu chí đạt:** Thí nghiệm tái hiện được hot key và stampede, chứng minh lưu lượng Redis/DB giảm sau thay đổi, kết quả đọc không vượt mức stale 3 giây trong phạm vi cam kết, đồng thời nêu rõ giới hạn nhất quán trong mất mạng và failover.

## Tài liệu tham khảo

- [Redis — Client-side caching](https://redis.io/docs/latest/develop/reference/client-side-caching/): `CLIENT TRACKING`, RESP3, invalidation, `BCAST` và `OPTIN`.
- [Redis — CLIENT TRACKING](https://redis.io/docs/latest/commands/client-tracking/): cú pháp và lựa chọn theo dõi key.
- [Redis — Key eviction](https://redis.io/docs/latest/develop/reference/eviction/): LFU/LRU và các chính sách quản lý bộ nhớ.
- [Redis — Redis Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): slot mapping, giới hạn phân phối một key.
- [Caffeine — User guide](https://github.com/ben-manes/caffeine/wiki): cache trong JVM, eviction, expiration và cơ chế load.
