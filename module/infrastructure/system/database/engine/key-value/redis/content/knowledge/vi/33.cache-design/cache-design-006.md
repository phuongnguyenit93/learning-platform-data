# Cache stampede và phối hợp làm mới một khóa trong Redis

Trong thiết kế bộ nhớ đệm (cache design), một giá trị thường được nhiều request sử dụng nhưng chỉ cần truy vấn hệ thống nguồn một lần cho mỗi chu kỳ làm mới. **Cache stampede** xảy ra khi nhiều request cùng thấy một khóa hết hạn hoặc chưa tồn tại, rồi đồng loạt truy vấn database hoặc dịch vụ phía sau để tạo lại giá trị. Redis có khả năng xử lý nhiều thao tác đọc rất nhanh, nhưng việc hàng nghìn request cùng chuyển từ Redis sang database trong một khoảng ngắn có thể làm hệ thống nguồn quá tải.

Bài này tập trung vào **phối hợp làm mới một khóa cache**: tại một thời điểm, chỉ một tác nhân được chủ động tái tạo dữ liệu cho khóa đó; các tác nhân khác chờ có giới hạn, đọc dữ liệu còn dùng được hoặc nhận phản hồi quá tải theo chính sách. Nội dung nằm trong phạm vi học Redis như hệ thống khóa–giá trị có TTL, tính nguyên tử của lệnh, Lua script, cơ chế triển khai phân tán và ứng dụng Java.

## 1. Hiểu đúng hiện tượng stampede

Giả sử `product:{42}:data` chứa thông tin sản phẩm được đọc với tốc độ 2.000 request/giây. Truy vấn database để dựng lại bản ghi mất 250 ms. Khi khóa hết hạn và không có cơ chế phối hợp, lượng yêu cầu đồng thời có thể chuyển xuống database trong thời gian một lần truy vấn là:

```text
2.000 request/giây × 0,25 giây ≈ 500 truy vấn database
```

Con số 500 là ước lượng theo tốc độ đến đều và thời gian xử lý cố định. Trong thực tế, tranh chấp connection pool, timeout và retry còn có thể khiến thời gian truy vấn dài hơn, làm lượng request cùng chờ tăng thêm. Dù mỗi request có logic cache-aside đúng riêng lẻ, tổng thể hệ thống vẫn có thể mất ổn định.

Một luồng xảy ra điển hình:

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant R as Redis
    participant DB as Database
    A->>R: GET product:{42}:data
    B->>R: GET product:{42}:data
    R-->>A: nil (hết TTL)
    R-->>B: nil (hết TTL)
    A->>DB: SELECT product 42
    B->>DB: SELECT product 42
    DB-->>A: dữ liệu
    DB-->>B: dữ liệu
    A->>R: SET dữ liệu + TTL
    B->>R: SET dữ liệu + TTL
```

Với 500 request cùng truy vấn, database phải thực hiện nhiều công việc trùng nhau; thao tác `SET` cuối cùng còn có thể ghi đè dữ liệu vừa được một tác nhân khác làm mới.

Phân biệt các hiện tượng gần nhau:

| Hiện tượng | Nguyên nhân nổi bật | Cách bảo vệ ưu tiên |
| --- | --- | --- |
| **Cache stampede** (thundering herd) | Nhiều request cùng cache miss **một khóa**, thường là khóa nóng | Gom yêu cầu, khóa làm mới theo khóa, phục vụ dữ liệu cũ có kiểm soát |
| **Cache avalanche** | Nhiều khóa hết hạn gần cùng thời điểm hoặc Redis không sẵn sàng | TTL có độ lệch ngẫu nhiên, phân tán lịch làm mới, giới hạn tải lên nguồn |
| **Cache penetration** | Truy vấn liên tục các khóa không tồn tại ở nguồn | Negative caching với TTL ngắn, xác thực đầu vào, giới hạn request |
| **Hot key** | Một khóa nhận lượng đọc/ghi bất thường | Theo dõi lưu lượng, giảm tải đọc, phối hợp cập nhật và kiểm soát kích thước giá trị |

Một hot key đang còn TTL có thể phục vụ tốt; stampede xuất hiện vào thời điểm nó chuyển sang trạng thái miss. Vì vậy chỉ tăng hiệu năng Redis hoặc tăng thời gian sống của cache chưa giải quyết triệt để đỉnh tải tại lúc làm mới.

## 2. Xác định yêu cầu trước khi chọn giải pháp

Với mỗi loại dữ liệu, cần quyết định những giới hạn sau:

- **Độ mới yêu cầu:** giá, số dư, quyền truy cập hoặc trạng thái đơn hàng có thể đòi hỏi dữ liệu mới hơn thông tin danh mục sản phẩm.
- **Có cho phép trả dữ liệu cũ không:** có thể chấp nhận danh mục trễ 30 giây nhưng không chấp nhận cấp quyền bằng bản ghi đã bị thu hồi.
- **Thời gian truy vấn nguồn:** sử dụng p95/p99, bao gồm thời gian xếp hàng trong connection pool và mạng.
- **Mức tải nguồn chịu được:** một lần rebuild mỗi khóa, số khóa hết hạn đồng thời và giới hạn tổng QPS xuống database.
- **Quy mô triển khai:** một JVM hay nhiều instance/pod cần cùng phối hợp.
- **Chính sách lỗi:** khi làm mới thất bại, trả stale, chờ thêm, từ chối có hướng dẫn retry hay trả lỗi nghiệp vụ.

Ba lựa chọn chính thường kết hợp với nhau:

| Cơ chế | Hành vi khi có miss | Phạm vi phối hợp | Điểm đánh đổi |
| --- | --- | --- | --- |
| **Singleflight trong tiến trình** | Một lần load cho các request cùng khóa trên một JVM | Một process | Nhiều pod vẫn có thể cùng load |
| **Distributed lock theo khóa** | Một pod làm mới, pod khác chờ có giới hạn | Nhiều pod dùng chung Redis | Cần lease, owner token, timeout và xử lý lỗi |
| **Stale-while-revalidate (SWR)** | Trả bản cũ ngay, một tác nhân làm mới nền | Một hoặc nhiều pod tùy cơ chế khóa | Cần thời hạn stale rõ ràng, chấp nhận dữ liệu có độ trễ |

Thường nên **gom yêu cầu tại mỗi JVM**, kết hợp một cơ chế điều phối giữa các pod. Với dữ liệu chấp nhận stale, SWR giúp hầu hết request không bị treo chờ database.

## 3. Giao thức phối hợp dùng khóa Redis

Một khóa dữ liệu và một khóa làm mới riêng biệt:

```text
product:{42}:data          -> JSON sản phẩm, TTL khoảng 12–18 phút
product:{42}:refresh-lock  -> chuỗi token duy nhất, TTL 5 giây
```

`{42}` là **hash tag**. Trong Redis Cluster, hai khóa có cùng nội dung bên trong cặp ngoặc nhọn sẽ nằm cùng hash slot. Điều này cần thiết khi một Lua script thao tác nguyên tử trên cả khóa dữ liệu và khóa làm mới. Với sản phẩm khác, ví dụ `{43}`, hệ thống vẫn có thể phân phối khóa sang slot khác.

Quy trình cache-aside có khóa:

1. Đọc `data`. Nếu có và còn hợp lệ, trả ngay.
2. Nếu miss, thử giành quyền làm mới bằng lệnh nguyên tử `SET lockKey randomToken NX PX leaseMs`.
3. **Nếu giành được khóa**, đọc lại `data` lần nữa. Bước double-check này xử lý trường hợp giá trị đã được tác nhân khác cập nhật giữa lần đọc đầu và lúc giành khóa.
4. Nếu vẫn miss, chỉ chủ khóa gọi database. Sau khi load, ghi cache **chỉ khi token vẫn là chủ hiện tại**, rồi gỡ khóa trong cùng Lua script.
5. **Nếu không giành được khóa**, request chờ ngắn và đọc lại `data` theo khoảng nghỉ có jitter. Khi hết ngân sách chờ, dùng stale hợp lệ nếu có; nếu không, trả kết quả quá tải có kiểm soát thay vì cho mọi request tự truy vấn database.

```mermaid
flowchart TD
    A["Request đọc một khóa"] --> B{"Cache có dữ liệu hợp lệ?"}
    B -- Có --> C["Trả cache"]
    B -- Không --> D{"SET lock NX PX thành công?"}
    D -- Có --> E{"Double-check đã có dữ liệu?"}
    E -- Có --> F["Trả cache và nhả khóa"]
    E -- Không --> G["Load từ nguồn"]
    G --> H["Lua: kiểm tra token, publish, nhả khóa"]
    H --> I["Trả dữ liệu vừa load"]
    D -- Không --> J["Chờ có giới hạn + đọc lại"]
    J --> K{"Giá trị đã xuất hiện?"}
    K -- Có --> C
    K -- Không --> L["Stale hợp lệ hoặc phản hồi quá tải"]
```

### 3.1. Vì sao phải dùng token và thời hạn lease?

Không nên dùng `SETNX` đơn độc rồi quên đặt TTL: process chết có thể để lại khóa vĩnh viễn. `SET ... NX PX ...` là **một lệnh nguyên tử** vừa xác lập quyền sở hữu vừa đặt thời hạn cho khóa.

Token nên là giá trị khó trùng, ví dụ UUID mới cho mỗi lần giành khóa. Không nhả khóa bằng `DEL` vô điều kiện. Kịch bản nguy hiểm:

1. Request A giành khóa với lease 5 giây và bị treo 6 giây.
2. Lease của A hết hạn; request B giành khóa mới.
3. A tiếp tục chạy, gọi `DEL lockKey` và vô tình xóa khóa của B.
4. Request C giành khóa, dẫn tới nhiều tác nhân cùng làm mới.

Nhả khóa phải so sánh token bằng Lua:

```lua
-- KEYS[1]: lock key; ARGV[1]: token do request sở hữu
if redis.call('GET', KEYS[1]) == ARGV[1] then
    return redis.call('DEL', KEYS[1])
end
return 0
```

Chỉ an toàn khi **ghi cache cũng kiểm tra quyền sở hữu**. Nếu A mất lease rồi trở lại với kết quả cũ, A không được ghi đè giá trị B vừa làm mới. Script phát hành dữ liệu:

```lua
-- KEYS[1]: data key
-- KEYS[2]: lock key (cùng hash slot với data key)
-- ARGV[1]: owner token
-- ARGV[2]: payload cache
-- ARGV[3]: TTL dữ liệu tính bằng mili giây, > 0
if redis.call('GET', KEYS[2]) ~= ARGV[1] then
    return 0
end
redis.call('SET', KEYS[1], ARGV[2], 'PX', ARGV[3])
redis.call('DEL', KEYS[2])
return 1
```

Script chạy nguyên tử trên Redis: hoặc tác nhân còn sở hữu khóa và ghi dữ liệu, hoặc không làm thay đổi cache. Cần cấu hình TTL của khóa theo thời gian load p99 cộng biên độ hợp lý. TTL quá ngắn làm nhiều tác nhân lần lượt giành quyền trong khi công việc cũ còn chạy; TTL quá dài làm recovery chậm khi chủ khóa chết. Các truy vấn có thời gian chạy không giới hạn cần timeout, hoặc cơ chế gia hạn lease có kiểm tra token.

**Giới hạn nhất quán:** khóa Redis với lease không thay thế giao dịch database. Trong môi trường failover, mất kết nối hoặc cập nhật dữ liệu nguồn đồng thời, vẫn có thể phát sinh thao tác trùng hay bản đọc cũ. Nếu nghiệp vụ yêu cầu thứ tự ghi nghiêm ngặt, cần kiểm tra version/fencing token ở nơi ghi dữ liệu có thẩm quyền, chẳng hạn điều kiện `WHERE version = expectedVersion` trong database. Lua so sánh token ở trên bảo vệ **cache khỏi chủ khóa hết hạn ghi đè**, không biến Redis lock thành cơ chế exactly-once cho mọi side effect.

## 4. Ví dụ Java: một khóa làm mới trên nhiều instance

Ví dụ sau dùng **Java 17+**, Spring Data Redis và `StringRedisTemplate`. Repository được biểu diễn bằng `Supplier<String>` trả về JSON sản phẩm, hoặc `null` nếu không có sản phẩm. Ứng dụng thực tế nên tách repository thành interface và dùng JSON serializer có schema rõ ràng. Ví dụ cố ý tập trung vào cơ chế phối hợp.

```java
import java.time.Duration;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;
import java.util.function.Supplier;

import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

public final class ProductCache {
    // Marker phải khác mọi JSON object hợp lệ do repository trả về.
    private static final String ABSENT = "__NO_SUCH_PRODUCT__";
    private static final Duration LOCK_LEASE = Duration.ofSeconds(5);
    private static final long WAIT_BUDGET_MS = 1_200L;

    private static final DefaultRedisScript<Long> PUBLISH_IF_OWNER = lua("""
        if redis.call('GET', KEYS[2]) ~= ARGV[1] then
            return 0
        end
        redis.call('SET', KEYS[1], ARGV[2], 'PX', ARGV[3])
        redis.call('DEL', KEYS[2])
        return 1
        """);

    private static final DefaultRedisScript<Long> RELEASE_IF_OWNER = lua("""
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """);

    private final StringRedisTemplate redis;

    public ProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String getProductJson(long productId, Supplier<String> loadFromDb) {
        // Hash tag giữ 2 khóa cùng slot trong Redis Cluster.
        String tag = "{" + productId + "}";
        String dataKey = "product:" + tag + ":data";
        String lockKey = "product:" + tag + ":refresh-lock";

        String cached = redis.opsForValue().get(dataKey);
        if (cached != null) {
            return decode(cached);
        }

        String token = UUID.randomUUID().toString();
        Boolean acquired = redis.opsForValue()
            .setIfAbsent(lockKey, token, LOCK_LEASE);

        if (Boolean.TRUE.equals(acquired)) {
            try {
                // Có thể đã có người làm mới trước thời điểm giành lock.
                String secondRead = redis.opsForValue().get(dataKey);
                if (secondRead != null) {
                    return decode(secondRead);
                }

                String loadedJson = loadFromDb.get();
                String payload = loadedJson == null ? ABSENT : loadedJson;
                // Key có dữ liệu: TTL ngẫu nhiên 12–18 phút.
                // Key không tồn tại: negative cache TTL ngắn 30 giây.
                long ttlMs = loadedJson == null
                    ? 30_000L
                    : ThreadLocalRandom.current()
                        .nextLong(12 * 60_000L, 18 * 60_000L + 1);

                // Nếu lease đã hết hạn, script trả 0 và KHÔNG ghi cache.
                Long published = redis.execute(
                    PUBLISH_IF_OWNER,
                    List.of(dataKey, lockKey),
                    token,
                    payload,
                    Long.toString(ttlMs)
                );

                // Kể cả published == 0, kết quả vừa truy vấn vẫn có thể
                // trả cho request hiện tại theo chính sách dữ liệu của API.
                return loadedJson;
            } finally {
                // An toàn cả khi script publish đã xóa lock.
                redis.execute(RELEASE_IF_OWNER, List.of(lockKey), token);
            }
        }

        // Request thua tranh chấp không tự gọi database.
        long deadline = System.nanoTime()
            + TimeUnit.MILLISECONDS.toNanos(WAIT_BUDGET_MS);
        while (System.nanoTime() < deadline) {
            String value = redis.opsForValue().get(dataKey);
            if (value != null) {
                return decode(value);
            }

            try {
                Thread.sleep(ThreadLocalRandom.current().nextLong(40, 81));
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new IllegalStateException("Interrupted while waiting for cache", e);
            }
        }

        // Ánh xạ thành HTTP 503/429 + Retry-After ở tầng API tùy ngữ cảnh.
        throw new CacheRefreshBusyException(
            "Product cache is being refreshed: " + productId
        );
    }

    private static String decode(String payload) {
        return ABSENT.equals(payload) ? null : payload;
    }

    private static DefaultRedisScript<Long> lua(String source) {
        DefaultRedisScript<Long> script = new DefaultRedisScript<>();
        script.setScriptText(source);
        script.setResultType(Long.class);
        return script;
    }

    public static final class CacheRefreshBusyException
            extends RuntimeException {
        public CacheRefreshBusyException(String message) {
            super(message);
        }
    }
}
```

Ví dụ gọi từ service:

```java
String productJson = productCache.getProductJson(
    42L,
    () -> productRepository.fetchProductJson(42L)
);
```

Các điểm quan trọng khi tích hợp:

- `loadFromDb` phải chỉ **đọc hoặc dựng dữ liệu cache**, không thực hiện thanh toán, cộng tiền hay tạo đơn hàng. Lease có thể hết hạn khiến hơn một tiến trình load trong một số tình huống lỗi; tác vụ có side effect cần idempotency và ràng buộc nhất quán riêng.
- `WAIT_BUDGET_MS` (1.200 ms) và `LOCK_LEASE` (5 giây) chỉ là **giá trị minh họa**. Phải đo p99 thực tế; nếu nhiều lần load bình thường lâu hơn thời gian chờ, request thua khóa sẽ gặp 503/429 dù chủ khóa vẫn hoạt động.
- Việc trả `loadedJson` khi `published == 0` chỉ phù hợp nếu kết quả database còn có thể phục vụ request hiện tại. Với dữ liệu cần độ mới nghiêm ngặt, phải đọc lại phiên bản hiện hành hoặc báo retry.
- Marker không tồn tại cho phép cache kết quả `null` trong 30 giây. Không dùng marker này cho lỗi timeout/database: **lỗi truy vấn không có nghĩa bản ghi không tồn tại**.
- Cần đặt timeout cho database, kết nối Redis và API. Nếu Redis mất kết nối, không chuyển mặc định tất cả cache miss sang database vô giới hạn; dùng bulkhead, circuit breaker và giới hạn đồng thời để bảo vệ nguồn.
- Với nhiều request cùng khóa trong một JVM, có thể thêm `ConcurrentHashMap<Key, CompletableFuture<Value>>` để gom chúng lại trước khi đụng đến Redis. Phải xóa entry khỏi map khi future hoàn thành hoặc lỗi, tránh giữ kết quả vĩnh viễn ngoài TTL.

Ở tầng HTTP, chỉ nên phát `Retry-After` khi có chiến lược retry phù hợp và có jitter. Việc đồng loạt retry ngay khi nhận lỗi có thể tái tạo stampede ở một thời điểm khác.

## 5. Stale-while-revalidate: làm mới mà không bắt request chờ

Distributed lock theo cache miss phù hợp khi dữ liệu cũ không thể dùng hoặc khi giá trị chỉ được khởi tạo lần đầu. Với nội dung đọc nhiều và chấp nhận trễ một khoảng nhỏ, **stale-while-revalidate** (SWR) thường cho trải nghiệm tốt hơn.

Thay vì để Redis xóa dữ liệu ngay ở thời điểm cần làm mới, lưu thêm thời điểm hết hạn logic:

```json
{
  "value": {"id": 42, "name": "Bàn phím"},
  "freshUntilEpochMs": 1795942800000,
  "staleUntilEpochMs": 1795943100000
}
```

Các con số trên chỉ minh họa cấu trúc. Quy tắc sử dụng là:

| Trạng thái | Điều kiện theo đồng hồ hệ thống | Hành vi |
| --- | --- | --- |
| Fresh | `now < freshUntil` | Trả dữ liệu ngay, không làm mới |
| Stale còn được phép | `freshUntil ≤ now < staleUntil` | Trả dữ liệu cũ ngay; một tác nhân cố giành quyền refresh ở nền |
| Hết hạn cứng | `now ≥ staleUntil` hoặc Redis đã mất giá trị | Không tiếp tục trả stale; áp dụng đường cache miss có phối hợp |

TTL thực của key Redis nên bao phủ **toàn bộ cửa sổ stale**, có thể thêm một biên nhỏ cho vận hành; không đặt TTL thực đúng bằng `freshUntil` vì như vậy Redis sẽ xóa dữ liệu trước khi ứng dụng kịp phục vụ stale.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant S as Service
    participant R as Redis
    participant DB as Database
    U->>S: Đọc sản phẩm 42
    S->>R: GET data
    R-->>S: stale nhưng chưa hard-expire
    S-->>U: Trả stale ngay
    S->>R: SET refresh-lock token NX PX ...
    Note over S,R: Chỉ chủ khóa kích hoạt refresh nền
    S->>DB: Query phiên bản mới
    DB-->>S: Dữ liệu mới
    S->>R: Lua publish-if-owner
```

Khi triển khai bất đồng bộ, request chỉ **đưa tác vụ refresh vào executor/queue có giới hạn** rồi trả stale. Worker thực hiện double-check, lock và publish. Không khởi tạo một thread cho mỗi request; đặt giới hạn số job, deduplicate theo khóa và xử lý khi hàng đợi đầy. Nếu làm mới thất bại, giữ stale đến `staleUntil`, ghi nhận lỗi và retry theo backoff có jitter. Khi quá hạn cứng, hệ thống cần từ chối hoặc truy vấn nguồn có kiểm soát theo chính sách độ mới.

Lưu ý rằng SWR không phù hợp mặc định với số dư tài khoản, quyền truy cập vừa bị thu hồi và thông tin có hệ quả tài chính hoặc bảo mật. Quy tắc độ mới phải xuất phát từ nghiệp vụ.

## 6. Các biện pháp giảm xác suất và mức độ stampede

### TTL có jitter và refresh-ahead

Nếu 50.000 khóa cùng được tạo bởi một job lúc 12:00 và cùng TTL 15 phút, chúng có thể hết hạn đồng loạt lúc 12:15. Thay vào đó, rải TTL quanh thời gian mục tiêu, ví dụ ngẫu nhiên trong khoảng 12–18 phút. **Jitter làm giảm đồng bộ hết hạn giữa nhiều khóa**, nhưng không ngăn các request cùng lao vào **một khóa rất nóng**; trường hợp đó vẫn cần singleflight, lock hoặc SWR.

Với khóa nóng đã biết, một job có thể chủ động làm mới trước hạn (*refresh-ahead*). Job vẫn phải dùng cùng quy trình giành quyền và kiểm tra version để tránh tranh chấp với request hoặc tác nhân refresh khác. Không lập lịch làm mới mọi khóa lạnh: chi phí làm mới có thể vượt lợi ích cache.

### Negative caching và chống retry dồn dập

Với khóa chưa tồn tại ở database, cache một marker ngắn hạn (ví dụ 30 giây) để những request cùng tìm một ID sai không dồn xuống nguồn. Phân biệt rõ `not found` với lỗi kết nối hoặc timeout. Đối với request chờ, sử dụng khoảng nghỉ có jitter và deadline; nếu đã chờ quá ngân sách thì áp dụng backpressure, không cho phép hàng nghìn thread tiếp tục giữ kết nối hoặc retry liên tục.

### Giới hạn tải tại nhiều tầng

Một khóa theo từng ID chỉ giải quyết tranh chấp của chính ID đó. Nếu hàng nghìn ID hết hạn gần nhau, các chủ khóa vẫn có thể cùng đánh vào database. Thêm semaphore giới hạn số lần rebuild đồng thời, connection-pool budget và rate limit xuống nguồn. Khi nguồn đã quá tải, ưu tiên stale trong cửa sổ cho phép hoặc phản hồi quá tải theo hợp đồng API.

## 7. Các race condition và lỗi phải tính đến

| Tình huống | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Hai request miss cùng lúc | Cả hai xuống database | `SET NX PX`, double-check sau khi giành khóa |
| Chủ khóa chết trước khi ghi cache | Khóa có thể chặn refresh | Lease tự hết hạn; request sau có thể giành quyền |
| Load chậm hơn lease | Chủ cũ ghi đè kết quả chủ mới | Lua publish kiểm tra token; timeout hoặc gia hạn lease có kiểm tra sở hữu |
| Redis failover hoặc mạng phân đoạn | Có thể có tác nhân tin rằng mình đang sở hữu khóa | Xem lock là phối hợp best effort; dùng version/fencing ở hệ thống nguồn nếu cần |
| Database trả lỗi | Nhầm lỗi thành kết quả “không tồn tại” | Chỉ negative-cache `not found` đã xác nhận |
| Request thua khóa chờ vô hạn | Hết thread, tăng latency dây chuyền | Deadline, backoff có jitter, stale hợp lệ hoặc từ chối có kiểm soát |
| Cập nhật dữ liệu nguồn khi đang rebuild | Bản snapshot cũ có thể ghi cache sau khi dữ liệu đã thay đổi | Version trên payload, CAS/version check, hoặc phối hợp invalidate theo version |
| Nhiều khóa cùng hard-expire | Database vẫn bị bão hòa dù mỗi khóa chỉ một loader | TTL jitter, refresh-ahead chọn lọc, bulkhead toàn cục |

Đặc biệt chú ý cuộc đua giữa **write/invalidate** và **cache rebuild**:

```text
T1: Loader đọc database: product.version = 7
T2: API sửa sản phẩm trong database: version = 8
T3: API DEL cache
T4: Loader (vẫn đang có lock refresh) SET cache version = 7
```

Token khóa refresh không ngăn được tình huống này vì loader vẫn có thể sở hữu khóa hợp lệ. Nếu cần đảm bảo cache không đi lùi phiên bản, một cách là lưu `version` trong payload và chỉ phát hành khi phiên bản mới không nhỏ hơn phiên bản đang có, đồng thời đồng bộ đường ghi/invalidate theo version. Trường hợp giá trị cache bị `DEL` ở T3, chỉ so sánh với **giá trị đang có trong cache** chưa đủ để biết phiên bản mới nhất ở database; thiết kế cần nguồn version có thẩm quyền hoặc một giao thức phối hợp với đường ghi. Một lựa chọn khác là chấp nhận độ trễ nhất định, TTL đủ ngắn và dùng cơ chế invalidation đáng tin cậy. Mức nhất quán phải được định nghĩa trước khi triển khai.

## 8. Quan sát và kiểm thử hành vi chịu tải

Tỷ lệ hit trung bình không đủ để phát hiện stampede: hệ thống có thể đạt 99% hit ratio nhưng vẫn làm database quá tải đúng vào một đỉnh hết hạn. Theo dõi theo loại khóa và theo khoảng thời gian ngắn:

| Chỉ số | Câu hỏi cần trả lời |
| --- | --- |
| `cache_hit_total`, `cache_miss_total`, `stale_served_total` | Có bao nhiêu request dùng fresh, miss hoặc stale? |
| `refresh_started_total`, `refresh_completed_total`, `refresh_failed_total` | Tần suất load nguồn và tỷ lệ refresh lỗi? |
| `lock_contended_total`, `lock_acquired_total` | Có nhiều request cùng tranh một khóa? |
| `publish_not_owner_total` | Có thường xuyên mất lease trước lúc ghi cache? |
| `refresh_duration_ms` (p50/p95/p99) | Lease và ngân sách chờ có phù hợp độ trễ nguồn? |
| `cache_wait_duration_ms`, `refresh_busy_total` | Người dùng phải chờ hoặc bị từ chối bao lâu? |
| DB QPS, active connections, queue depth | Có giảm được tải và không chuyển nghẽn từ Redis sang database? |
| `stale_age_ms`, số lần vượt hard TTL | Có vi phạm yêu cầu độ mới dữ liệu? |

Hạn chế gắn nhãn metric bằng **ID khóa tùy ý** vì cardinality cực lớn. Nên đo theo loại key, dịch vụ, trạng thái và theo dõi top hot keys bằng log/sampling hoặc công cụ chuyên dụng.

Kịch bản kiểm thử có giá trị:

1. **Burst cùng khóa:** xóa một khóa rồi gửi 200–1.000 request đồng thời từ nhiều pod; trong điều kiện bình thường chỉ kỳ vọng khoảng một lần truy vấn nguồn cho chu kỳ làm mới, đồng thời đo p99 latency và số request bị quá ngân sách chờ.
2. **Crash:** dừng process đang giữ khóa trước khi publish; xác minh lease hết hạn và request sau tiếp tục làm mới được.
3. **Hết lease:** cố tình để loader A chạy quá lease, cho B làm mới; xác minh A không ghi đè cache của B và không xóa khóa B.
4. **Negative cache:** cho nhiều request cùng tìm ID không tồn tại; kiểm tra marker, TTL ngắn và không cache lỗi database.
5. **Redis lỗi và database chậm:** giả lập ngắt kết nối/timeout; xác minh giới hạn đồng thời, deadline và hành vi fallback.
6. **Cập nhật đồng thời:** sửa dữ liệu nguồn trong khi một loader đang rebuild; kiểm tra hợp đồng version/invalidation đã chọn.
7. **Redis Cluster:** xác minh hai key dùng trong Lua cùng hash slot; thử script trên cluster thật hoặc môi trường tương đương.

Không đặt mục tiêu “mỗi cache miss luôn đúng một truy vấn” trong mọi tình huống lỗi. Lease expiration, process crash và retry có thể tạo thêm lần load; mục tiêu thực tế là **giảm truy vấn trùng lặp khi hoạt động bình thường, giới hạn sự khuếch đại khi xảy ra lỗi và bảo vệ tính nhất quán đã cam kết**.

## 9. Gợi ý chọn giải pháp theo tình huống

| Nhu cầu | Thiết kế đề xuất |
| --- | --- |
| Một ứng dụng Java duy nhất, dữ liệu load nhanh | Singleflight cục bộ + TTL có jitter |
| Nhiều pod cùng đọc một khóa nóng, không cho phép stale | Singleflight cục bộ + Redis lock theo khóa + double-check + bounded wait |
| Trang danh mục đọc nhiều, có thể stale 1–5 phút | SWR với soft/hard TTL + refresh nền có giới hạn + Redis lock |
| Sản phẩm không tồn tại thường bị truy vấn lặp | Negative caching TTL ngắn + giới hạn truy vấn |
| Hàng nghìn khóa có thể cùng hết hạn | TTL jitter + bulkhead giới hạn số lần rebuild toàn hệ thống |
| Dữ liệu cần nhất quán mạnh khi cập nhật | Version/transaction tại hệ thống nguồn; cache chỉ là bản sao và refresh phải tuân thủ giao thức version |

### Bài tập vận dụng

Thiết kế cache cho API `GET /products/{id}` chạy trên 8 pod, một sản phẩm bán chạy nhận 3.000 request/giây, thời gian đọc database p99 là 400 ms và người dùng chấp nhận giá trị danh mục cũ tối đa 60 giây. Hãy xác định soft TTL, hard TTL, thời hạn lease, cách phát hành dữ liệu có token, ngân sách chờ khi cache hoàn toàn trống và giới hạn số tác vụ refresh đồng thời. Sau đó mô phỏng hai lỗi: chủ khóa bị dừng giữa chừng, và database cập nhật sản phẩm trong lúc loader đang chạy. Giải thích kết quả mong đợi dựa trên dữ liệu stale, ownership và version.

Một thiết kế tốt giúp database nhận **ít công việc tái tạo trùng nhau**, giữ độ trễ đọc ổn định lúc hết TTL và làm rõ điều gì xảy ra khi khóa làm mới hoặc nguồn dữ liệu gặp sự cố.
