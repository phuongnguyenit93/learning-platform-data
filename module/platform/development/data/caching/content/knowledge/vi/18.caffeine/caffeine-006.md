# Cấu hình expireAfterWrite, expireAfterAccess và thời hạn tùy biến

## Mục tiêu học tập

Trong chương **Caffeine** của module **DATA_CACHING**, bài này hướng dẫn thiết kế chính sách **expiration** cho cache cục bộ trong JVM. Caffeine giúp giảm độ trễ và tải database/Redis khi dữ liệu được đọc nhiều, nhưng chọn sai thời hạn có thể khiến cache giữ dữ liệu quá cũ, gây tải nguồn theo từng đợt hoặc tiêu tốn bộ nhớ vô ích.

Sau bài học, bạn có thể:

- Giải thích cơ chế của `expireAfterWrite`, `expireAfterAccess` và `expireAfter(Expiry)`, cũng như thời điểm **đọc**, **ghi**, **thay value** ảnh hưởng đến expiration.
- Phân biệt **logical expiration** với **physical cleanup**, với refresh, capacity eviction và invalidation nghiệp vụ.
- Viết cấu hình Java cụ thể cho từng loại thời hạn; thiết kế `Expiry` cho FOUND/NOT_FOUND hoặc deadline riêng của từng entry.
- Tránh kéo dài độ mới nguồn sai cách khi nạp Caffeine L1 từ Redis L2.
- Dùng `Ticker` giả để kiểm thử ranh giới TTL, access reset, update reset và thời hạn tùy biến một cách xác định.
- Nhận diện các rủi ro về đồng thời, clock skew, loader trả `null`, cache stampede và giá trị cũ bị ghi lại sau invalidation.
- Cấu hình Caffeine trong Spring Cache, đo hit/miss, expiration/eviction, heap/GC, source QPS và p95/p99 để lựa chọn TTL theo SLO.
- Xác định khi nào TTL chỉ là biện pháp **giới hạn độ cũ tối đa** và khi nào hệ thống vẫn bắt buộc cần event invalidation hoặc kiểm tra nguồn có thẩm quyền.

## 1. TTL là gì trong cache JVM?

**Time to live (TTL)** là giới hạn thời gian một entry được coi còn hợp lệ theo chính sách đã cấu hình. Với Caffeine, expiration có thể dựa trên tuổi kể từ lần ghi, tuổi kể từ lần truy cập hoặc thời hạn do ứng dụng tự tính cho từng value.

Một đường đọc cơ bản:

```text
find(cacheKey)
    |
    +-- entry đang có và chưa hết hạn --> HIT, trả value
    |
    +-- entry không có / đã hết hạn --> MISS
                                        |
                                        +-- nạp từ Redis L2 hoặc nguồn
                                        +-- ghi Caffeine theo policy
                                        +-- trả value mới
```

Bản thân TTL **không xác nhận dữ liệu nguồn còn đúng**. Ví dụ sản phẩm được cache 5 phút nhưng giá thay đổi tại phút thứ nhất; cache vẫn có thể trả giá cũ trong khoảng còn lại nếu không có invalidation hoặc revalidation.

Hai câu hỏi phải được làm rõ:

1. **Khi nào entry phải ngừng được trả về từ Caffeine?**
2. **Khi nào ứng dụng cần làm mới value trước đó để giảm độ trễ miss?**

Câu hỏi 1 thuộc **expiration**; câu hỏi 2 có thể thuộc **refresh**, prefetch, event invalidation hoặc chiến lược cache-aside. Đừng dùng chúng như từ đồng nghĩa.

### 1.1. Ba kiểu thời hạn cần nhớ

| Chính sách | Mốc dùng để tính | Truy cập đọc có gia hạn? | Tình huống thường gặp |
| --- | --- | --- | --- |
| `expireAfterWrite` | Lần tạo hoặc cập nhật value | **Không** | Giới hạn tuổi từ lần cache ghi |
| `expireAfterAccess` | Lần truy cập gần nhất theo semantics cache | **Có** | Loại entry ít được sử dụng |
| `expireAfter(Expiry)` | Callback tính thời lượng riêng theo create/update/read | **Theo code callback** | Positive/negative TTL, business deadline, TTL theo value |

**Capacity limit** như `maximumSize` hoặc `maximumWeight` là một trục khác. Entry chưa hết TTL vẫn có thể bị loại vì áp lực dung lượng.

## 2. Mốc thời gian: chọn đúng thứ gì được coi là “mới”

Giả sử product v41 được đọc từ database ở `10:00:00`, đưa vào Redis L2 lúc `10:00:01`, rồi được populate Caffeine L1 lúc `10:04:00`.

```text
10:00:00  Source trả v41; dữ liệu được xác nhận
10:00:01  Redis L2 lưu v41
10:04:00  Một pod đọc L2, ghi v41 vào Caffeine L1
10:05:00  Đã 5 phút kể từ lần xác nhận nguồn
```

Nếu L1 có `expireAfterWrite(5 phút)`, nó tính mốc từ **10:04:00**, nên bản v41 có thể còn nằm trong L1 tới khoảng **10:09:00** nếu không có invalidation.

Nếu hợp đồng nghiệp vụ yêu cầu “dữ liệu được xác nhận từ nguồn không được quá 5 phút”, làm vậy là **reset sai tuổi dữ liệu**.

Hãy phân biệt:

- **Entry age:** thời gian từ lúc một entry được ghi vào **cache tier cụ thể**.
- **Source age/freshness age:** thời gian từ một mốc xác nhận phiên bản nguồn đáng tin.
- **Business deadline:** thời điểm tuyệt đối một value không còn được phép dùng, ví dụ giá khuyến mãi hết hiệu lực.
- **Retention budget:** thời gian còn nên giữ value để tiết kiệm memory, không nhất thiết bằng freshness deadline.

Caffeine dùng thời gian nội bộ để thực hiện expiration, nhưng **không tự biết** `sourceUpdatedAt`, `sourceVersion` hoặc deadline nghiệp vụ nếu ứng dụng không mang metadata đó vào value/chính sách.

## 3. `expireAfterWrite`: hết hạn sau một khoảng từ lần ghi

Cấu hình:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;

Cache<String, ProductSnapshot> products = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
```

Đây là **write-based expiration**: một entry hết hạn theo khoảng thời gian kể từ lúc được tạo hoặc được thay giá trị trong cache. Các lần đọc thông thường **không kéo dài write TTL**.

```text
T0    cache.put(K, v41)
T+3m  cache.getIfPresent(K) --> HIT
T+4m  cache.getIfPresent(K) --> HIT
T+5m+ cache.getIfPresent(K) --> MISS (hết hạn theo lần ghi)
```

Dù người dùng truy cập liên tục, key nóng vẫn không sống mãi nếu chỉ dùng `expireAfterWrite` và không có write/refresh.

### 3.1. Viết lại cùng key có thể khởi động tuổi mới

```text
T0    PUT(K, v41)
T+4m  PUT(K, v42)
T+8m  GET(K) --> còn trong 5 phút kể từ PUT thứ hai
T+9m+ GET(K) --> hết hạn nếu không có cập nhật khác
```

**Điểm cẩn trọng:** nếu một job định kỳ cứ `put(K, v41)` từ một bản dữ liệu cũ hoặc một bản sao Redis cũ, write TTL có thể được đặt lại dù **sourceVersion không tăng**. Caffeine không suy ra phiên bản nguồn mới hơn từ việc gọi `put`.

Vì vậy, đừng gọi “đã refresh dữ liệu nguồn” chỉ vì entry vừa được ghi lại vào L1. Một chiến lược cần freshness mạnh phải kiểm tra metadata nguồn/generation hoặc đặt hard deadline riêng.

### 3.2. Khi nào nên dùng?

- Cache-aside cho product detail, metadata, configuration có thời hạn đọc lặp lại được xác định.
- Hot key cần có **trần tuổi kể từ lần ghi** ngay cả khi traffic rất cao.
- Cache L1 phải định kỳ nhường cho L2/nguồn để kiểm tra lại theo chính sách.
- Trường hợp không cần TTL riêng cho mỗi value.

### 3.3. Điểm chưa giải quyết

`expireAfterWrite` không tự:

- Phát invalidation tức thì khi database commit.
- Ngăn nạp nguồn trùng khi nhiều request cùng miss sau TTL.
- Bảo đảm Redis L2 chứa phiên bản mới khi L1 hết hạn.
- Bảo đảm dữ liệu hết hạn được **thu hồi vật lý khỏi heap chính xác ngay thời điểm TTL**.
- Ngăn loader cũ ghi đè value mới khi có nhiều đường publish không phối hợp.

## 4. `expireAfterAccess`: hết hạn theo thời gian không được sử dụng

Cấu hình:

```java
Cache<String, SearchMetadata> metadata = Caffeine.newBuilder()
        .maximumSize(15_000)
        .expireAfterAccess(Duration.ofMinutes(3))
        .recordStats()
        .build();
```

Access-based expiration thường thích hợp để loại entry **idle**. Một lần truy cập hợp lệ có thể làm entry được tính lại mốc “lần truy cập gần nhất”; do đó:

```text
T0    PUT(K, V)
T+2m  GET(K) -> HIT, đặt lại thời gian idle
T+4m  GET(K) -> HIT, lại đặt lại thời gian idle
T+7m+ không truy cập >3 phút -> MISS
```

### 4.1. Khác biệt với write TTL

| Tình huống | `expireAfterWrite(5m)` | `expireAfterAccess(5m)` |
| --- | --- | --- |
| Key được đọc mỗi phút, không ghi lại | Vẫn hết hạn sau ~5 phút kể từ lần ghi | Có thể tiếp tục sống do access liên tục |
| Key không ai đọc từ lúc put | Hết hạn sau ~5 phút | Hết hạn sau ~5 phút |
| Key nhận bản value mới ở phút 4 | Tuổi write-based được đặt lại | Lần ghi cũng là hoạt động ảnh hưởng access time |
| Muốn giới hạn độ cũ của hot key | Phù hợp hơn, nếu mốc ghi phản ánh độ mới | **Không đủ nếu dùng một mình** |
| Muốn thu hồi entry bỏ không | Có thể, nhưng dựa trên tuổi ghi | Thích hợp cho idle eviction |

**Rủi ro nghiệp vụ:** nếu giá, quyền truy cập hay tồn kho được cache với duy nhất `expireAfterAccess(15m)`, một hot key đọc liên tục có thể còn trong cache hàng giờ dù dữ liệu nguồn đổi. Access time là dấu hiệu mức độ sử dụng, **không phải bằng chứng nguồn vẫn mới**.

### 4.2. Khi nào phù hợp?

- Dữ liệu có tính dùng lại gần đây cao nhưng không cần giới hạn hard freshness chỉ dựa trên access.
- Metadata bất biến theo version hoặc key mang version nguồn trong tên.
- Dữ liệu hiếm đọc cần được dọn sớm khi idle.
- Kết hợp với write-based expiration hoặc cơ chế invalidation khác để bảo vệ freshness.

Nếu một entry được truy cập nhiều lần trong cùng khoảng rất ngắn, cách ghi metadata access có thể được tối ưu nội bộ. Không xây logic nghiệp vụ đòi mọi get cập nhật timestamp vật lý với độ chính xác tới từng nano.

## 5. Kết hợp `expireAfterWrite` và `expireAfterAccess`

Có thể sử dụng cả hai chính sách fixed expiration trong một cache:

```java
Cache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .expireAfterAccess(Duration.ofMinutes(2))
        .build();
```

Entry sẽ bị coi hết hạn nếu **bất kỳ điều kiện expiration đã cấu hình nào đến hạn**. Có thể hình dung mốc sớm nhất của:

```text
writeDeadline  = lastWrite + 5 phút
accessDeadline = lastAccess + 2 phút
effectiveDeadline = min(writeDeadline, accessDeadline)
```

### 5.1. Một timeline cụ thể

```text
T0      PUT(K, V)
T+1m    GET(K) -> HIT; access deadline dời tới T+3m
T+2m    GET(K) -> HIT; access deadline dời tới T+4m
T+3m    GET(K) -> HIT; access deadline dời tới T+5m
T+4m    GET(K) -> HIT; access deadline dời tới T+6m
T+5m+   GET(K) -> MISS do write-based TTL đã hết
```

Các lần đọc liên tục có thể giữ entry khỏi hết hạn vì idle, nhưng không ngăn trần write-based 5 phút.

### 5.2. Khi nào nên kết hợp?

Phù hợp nếu muốn:

- **Giới hạn tuổi tối đa kể từ khi ghi cache**.
- **Giải phóng sớm** những key bị bỏ không.
- Không phải viết callback tùy biến cho từng value.

Ví dụ cache settings: write TTL 30 phút, idle TTL 5 phút. Một key ít dùng sẽ biến mất sớm; key nóng vẫn phải được tải/ghi mới khi write TTL đến hạn.

Nếu cần FOUND TTL 5 phút nhưng NOT_FOUND TTL 20 giây, hai fixed policy dùng chung **không đáp ứng chính xác yêu cầu theo value**; nên dùng variable expiration hoặc các cache name khác nhau.

## 6. `expireAfter(Expiry)`: thời hạn tùy biến cho từng value

**Variable expiration** cho phép ứng dụng định nghĩa thời lượng sống của entry bằng ba callback:

```text
Expiry<K, V> (các callback chính):
  expireAfterCreate(K key, V value, long currentTime) -> long
  expireAfterUpdate(K key, V value, long currentTime,
                    long currentDuration) -> long
  expireAfterRead(K key, V value, long currentTime,
                  long currentDuration) -> long
```

Đây là **sơ đồ chữ ký rút gọn**, không phải mã Java dùng để khai báo lại interface. Khi triển khai, import `com.github.benmanes.caffeine.cache.Expiry` và override các phương thức thực của Caffeine.

Các callback trả về **thời lượng expiration tính bằng nanoseconds** theo hợp đồng API. Đơn vị này không phải milliseconds, và `currentTime` là thời gian nội bộ của cache tính bằng nano từ một mốc tùy ý — **không phải Unix epoch milliseconds**.

| Callback | Khi nào? | Đầu vào liên quan | Lựa chọn phổ biến |
| --- | --- | --- | --- |
| `expireAfterCreate` | Entry mới được đưa vào cache | Key, value, thời gian nội bộ | Chọn TTL ban đầu |
| `expireAfterUpdate` | Entry hiện có được cập nhật | Value mới, thời gian và duration hiện tại | Tính lại TTL theo trạng thái mới |
| `expireAfterRead` | Entry được đọc | Value hiện tại và remaining duration | Giữ thời hạn hiện tại hoặc gia hạn có chủ đích |

### 6.1. Dùng `currentDuration` đúng cách

`currentDuration` là **thời lượng còn lại** theo chính sách variable expiration, tính bằng nanoseconds theo thời điểm Caffeine gọi callback. Nó không phải `expireAt` tuyệt đối.

Nếu đọc entry không được phép gia hạn:

```java
@Override
public long expireAfterRead(
        String key,
        LookupResult value,
        long currentTime,
        long currentDuration) {
    return currentDuration;
}
```

Nếu muốn mô phỏng idle expiration riêng cho từng value, `expireAfterRead` có thể trả một duration mới có chủ đích. Nhưng với dữ liệu có hard deadline, hãy tránh vô tình cấp thêm toàn bộ TTL từ mỗi lần đọc.

### 6.2. Zero TTL và thời lượng quá dài

- Một duration **bằng 0** có nghĩa value cần hết hạn ngay theo policy.
- Duration phải không âm, hợp lệ trong phạm vi kiểu `long` và API.
- Thời lượng cực dài có thể tạo entry tồn tại quá lâu và che nguồn thay đổi.
- Khi đổi đơn vị bằng `TimeUnit`/`Duration`, kiểm tra overflow và ngữ nghĩa làm tròn.
- Không dùng thời gian hệ thống tuyệt đối để so trực tiếp với `currentTime` của Caffeine.

Nếu có deadline tuyệt đối ở nguồn, hãy tính **khoảng còn lại** từ clock đáng tin rồi trả về số nanoseconds phù hợp.

## 7. Ví dụ hoàn chỉnh: TTL FOUND và NOT_FOUND khác nhau

Một cơ chế cache chống **cache penetration** thường lưu một marker NOT_FOUND đã được xác minh để giảm những truy vấn tới key không tồn tại. Nhưng NOT_FOUND phải hết hạn nhanh vì entity có thể được tạo sau đó.

Giả định ứng dụng định nghĩa:

```java
public record LookupResult(
        boolean found,
        ProductSnapshot product,
        long sourceVersion
) {
    public static LookupResult notFound(long version) {
        return new LookupResult(false, null, version);
    }
}
```

Với record này, `product` chỉ null khi `found=false`. Các đường xử lý phải kiểm tra trạng thái; **không coi database timeout là NOT_FOUND**.

### 7.1. Caffeine variable TTL theo trạng thái

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.TimeUnit;

Cache<String, LookupResult> productCache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfter(new Expiry<String, LookupResult>() {
            private long ttl(LookupResult value) {
                return value.found()
                        ? TimeUnit.MINUTES.toNanos(5)
                        : TimeUnit.SECONDS.toNanos(20);
            }

            @Override
            public long expireAfterCreate(
                    String key, LookupResult value, long currentTime) {
                return ttl(value);
            }

            @Override
            public long expireAfterUpdate(
                    String key, LookupResult value,
                    long currentTime, long currentDuration) {
                return ttl(value);
            }

            @Override
            public long expireAfterRead(
                    String key, LookupResult value,
                    long currentTime, long currentDuration) {
                return currentDuration;
            }
        })
        .recordStats()
        .build();
```

Ngữ nghĩa:

- Khi tạo entry FOUND: TTL là **5 phút**.
- Khi tạo entry NOT_FOUND: TTL là **20 giây**.
- Khi value thay đổi trạng thái hoặc version qua `put`: tính lại TTL theo value mới.
- Khi chỉ đọc: **không làm mới remaining TTL** vì trả `currentDuration`.
- Cache vẫn cần `maximumSize` để không giữ vô hạn lượng key được tạo trong TTL.

### 7.2. Vấn đề với NOT_FOUND

```text
T0    Database xác nhận SKU-999 không tồn tại.
T0    Cache lưu NOT_FOUND với TTL 20 giây.
T+5s  Một thao tác CREATE tạo SKU-999 thành công.
T+6s  Client đọc SKU-999.
```

Nếu không invalidation, client có thể tiếp tục nhận NOT_FOUND trong khoảng còn lại. **TTL ngắn chỉ thu hẹp cửa sổ sai**, không loại bỏ hoàn toàn. Nếu SLA yêu cầu thấy CREATE ngay sau commit, hãy phát invalidation hoặc dùng nguồn có thẩm quyền tại đường đọc cần thiết.

Không đưa các trạng thái `SOURCE_TIMEOUT`, `PERMISSION_DENIED` hoặc `RATE_LIMITED` vào marker NOT_FOUND chỉ vì loader không trả value.

### 7.3. Vì sao trả `null` từ loader không tương đương negative cache?

Với `Cache.get(key, mappingFunction)`, một mapping function trả `null` sẽ không lưu entry có value null. Các request sau tiếp tục miss; nếu key không tồn tại bị truy cập liên tục, nguồn có thể bị gọi lại.

Để cache kết quả âm cần wrapper không-null như `LookupResult` ở trên, cùng TTL và chính sách invalidation phù hợp.

## 8. Variable TTL dựa trên deadline nguồn, không reset “tuổi dữ liệu”

Một tình huống quan trọng trong hệ thống **Caffeine L1 + Redis L2**: cache L2 trả payload đã được xác nhận từ nguồn trước đó, và L1 không được cấp lại toàn bộ thời hạn chỉ vì mới nhận value.

Giả sử:

```json
{
  "sku": "SKU-123",
  "sourceVersion": 42,
  "priceVnd": 1090000,
  "validUntilEpochMillis": 1796443500000
}
```

`validUntilEpochMillis` là **deadline giả định** của bản dữ liệu theo hợp đồng hệ thống, không nhất thiết là thời gian kết thúc chương trình khuyến mãi. Ứng dụng có thể mang metadata này từ nguồn/L2 vào cache value L1.

### 8.1. Thiết kế value bất biến với deadline

```java
public record CachedPrice(
        String sku,
        long sourceVersion,
        long priceVnd,
        long validUntilEpochMillis
) {}
```

Một `Expiry` dùng `Clock` có thể tính TTL còn lại, giới hạn bởi trần TTL cục bộ:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Clock;
import java.time.Duration;
import java.util.concurrent.TimeUnit;

Clock clock = Clock.systemUTC();
long localMaxTtlMillis = Duration.ofMinutes(2).toMillis();

Cache<String, CachedPrice> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfter(new Expiry<String, CachedPrice>() {
            private long remainingTtlNanos(CachedPrice value) {
                long remainingMillis = Math.max(
                        0L, value.validUntilEpochMillis() - clock.millis());
                long ttlMillis = Math.min(
                        localMaxTtlMillis, remainingMillis);
                return TimeUnit.MILLISECONDS.toNanos(ttlMillis);
            }

            @Override
            public long expireAfterCreate(
                    String key, CachedPrice value, long currentTime) {
                return remainingTtlNanos(value);
            }

            @Override
            public long expireAfterUpdate(
                    String key, CachedPrice value,
                    long currentTime, long currentDuration) {
                return remainingTtlNanos(value);
            }

            @Override
            public long expireAfterRead(
                    String key, CachedPrice value,
                    long currentTime, long currentDuration) {
                return currentDuration;
            }
        })
        .build();
```

**Điểm cốt lõi:** khi L1 nhận lại một `CachedPrice` đã cũ 4 phút và chỉ còn 1 phút trước hard deadline, entry L1 được cấp **tối đa 1 phút**, không phải 2 phút hay 5 phút mới từ hiện tại.

### 8.2. Không nhầm `currentTime` trong `Expiry` với Unix epoch

`currentTime` do Caffeine đưa cho callback là mốc dựa trên ticker/đồng hồ đơn điệu nội bộ. **Không làm phép trừ `validUntilEpochMillis - currentTime`**. Một bên là epoch milliseconds, bên kia là nanoseconds với mốc tùy ý.

Ví dụ dùng `Clock.systemUTC()` để tính khoảng cách tới deadline Unix. Trong production:

- Clock của các pod có thể lệch; cần chọn nguồn deadline và độ dự phòng phù hợp.
- Nếu clock nhảy tiến/lùi sau khi duration được đặt, Caffeine không tự kiểm tra lại deadline tuyệt đối trên mỗi read khi callback chỉ trả currentDuration.
- Nếu dữ liệu là yêu cầu bảo mật/giao dịch nghiêm ngặt, kiểm tra deadline ở **điểm ra quyết định** hoặc dùng một version/fencing protocol, không chỉ tin TTL.
- Với deadline xa bất thường, phải xử lý overflow của phép trừ epoch milliseconds hoặc đặt giới hạn TTL bảo thủ.
- Nếu deadline đã qua, `TTL=0`; logic trả cache hit không được dựa vào value này.

### 8.3. Vì sao dùng sourceVersion cùng TTL?

Hai entry có thể còn thời hạn nhưng thuộc **hai phiên bản khác nhau**. Ví dụ database commit v43 trong khi L1 v42 còn TTL 30 giây.

TTL giới hạn tuổi theo một quy tắc; `sourceVersion` giúp nhận biết bản mới/cũ để xử lý invalidation, conditional update và kết quả refresh ngoài thứ tự. **Không dùng timestamp ghi L1 làm version nghiệp vụ**.

## 9. Thời hạn theo dữ liệu: chiến lược thiết kế trước khi viết `Expiry`

Không phải mọi value cần TTL giống nhau. Một bảng quyết định:

| Data domain | Đặc tính | Chính sách Caffeine gợi ý | Cần lưu ý |
| --- | --- | --- | --- |
| Product detail | Đọc nhiều, cập nhật tương đối thường | Write TTL + event invalidation | Không phục vụ giá sai quá hard SLA |
| Search metadata | Nhiều key, truy cập không đều | Access TTL + capacity | Hot key vẫn cần freshness riêng |
| Negative lookup | Key có thể sớm được tạo | Variable TTL ngắn cho NOT_FOUND | CREATE/RESTORE invalidation |
| Configuration snapshot | Ít đổi nhưng quan trọng | Write TTL vừa phải + event version | Có thể cần bypass cho thay đổi khẩn cấp |
| Giá khuyến mãi có deadline | Validity kết thúc tại giờ cụ thể | Variable TTL theo remaining deadline | Clock skew; validate giao dịch |
| Danh sách kết quả tìm kiếm | Kết quả lớn, churn và rank thay đổi | TTL ngắn/variable + key version | Cache danh sách, trang và facet cần invalidation |
| Permission / entitlement | Yêu cầu đúng đắn cao | TTL rất thận trọng hoặc không cache quyết định | Không kéo dài quyền sai nhờ access TTL |
| Dữ liệu bất biến theo content hash | Key mang version/hash | Có thể ưu tiên access eviction/capacity | Nguồn vẫn cần kiểm tra quyền và deadline riêng |

### 9.1. Chọn TTL bằng freshness budget

Đặt:

- `Fmax`: mức dữ liệu cũ tối đa được nghiệp vụ chấp nhận.
- `Linvalidation`: độ trễ invalidation có thể xảy ra.
- `Lreplica`: độ trễ nguồn đọc từ replica/index phụ.
- `Cskew`: ngân sách lệch đồng hồ nếu có deadline tường.

Một TTL cục bộ không nên được chọn độc lập với các yếu tố trên. Ví dụ với giá có `Fmax=30 giây`, không thể chỉ gắn `expireAfterAccess(10 phút)` rồi cho rằng có invalidation là đủ nếu thông báo có thể bị bỏ lỡ.

**Đừng biến một công thức ngón tay cái thành bảo đảm mạnh:** nếu yêu cầu read-after-write ngay lập tức, cần giao thức đọc/ghi/version tại nguồn phù hợp, không thể suy từ TTL nhỏ.

### 9.2. TTL theo risk profile

Một số value có thể được phép stale 5 phút, trong khi kết quả quyết định giao dịch cần kiểm tra tức thời. Có thể tách hai cache name/đường đọc, dù chúng truy cập cùng dữ liệu nguồn:

- Đường hiển thị gợi ý: ưu tiên latency và có stale budget.
- Đường quyết định thanh toán/phân quyền: kiểm tra nguồn có thẩm quyền hoặc version/current state.

Một phương thức cache tiện lợi không nên làm mờ sự khác biệt về hợp đồng nghiệp vụ.

## 10. So sánh expiration, refresh và invalidation

Ba cơ chế có vai trò khác nhau:

| Cơ chế | Khi nào trigger? | Có thể còn phục vụ value cũ? | Đảm bảo không được suy ra |
| --- | --- | --- | --- |
| **Expiration** | Entry vượt hạn theo policy | Lookup mới không được coi expired value là HIT hợp lệ | Không biết database đổi khi nào |
| **Refresh** | Trigger làm mới theo cấu hình/hoạt động đọc | Có thể trong lúc refresh, tùy loading cache semantics | Không đảm bảo nguồn đã có version mới |
| **Invalidation** | Sự kiện nghiệp vụ hoặc API chủ động xóa | Reader khác/L1 khác có thể còn value nếu chưa nhận event | Không tạo transaction xuyên DB, broker và cache |

### 10.1. Ví dụ `refreshAfterWrite`

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<String, ProductSnapshot> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .refreshAfterWrite(Duration.ofMinutes(4))
        .expireAfterWrite(Duration.ofMinutes(5))
        .build(key -> repository.loadSnapshot(key));
```

- `refreshAfterWrite(4m)` làm entry **đủ điều kiện** để refresh sau thời gian này; với loading cache, lượt truy cập có thể kích hoạt refresh, không phải cron tự chạy chính xác mỗi 4 phút.
- Caffeine có thể tiếp tục trả value đang có khi refresh đang diễn ra theo ngữ nghĩa loading cache.
- `expireAfterWrite(5m)` là giới hạn expiration của entry theo clock ghi, không phải lệnh “luôn refresh thành công trước phút thứ năm”.
- Nếu nguồn timeout/throw, chính sách fallback, giữ value cũ và cảnh báo phải tuân theo freshness SLA.
- Nếu nguồn trả v41 từ replica đã trễ, một refresh hoàn tất vẫn có thể mang dữ liệu cũ; cần `sourceVersion`/fencing khi yêu cầu.

**Không thay tên `expireAfterWrite` bằng `refreshAfterWrite` trong đầu:** một cái quyết định thời điểm entry không còn hợp lệ, một cái điều phối nạp lại dữ liệu.

### 10.2. Kết quả refresh cũ đến sau update

```text
T1 Refresh A lấy Product v41 rồi chậm.
T2 DB commit Product v42.
T3 Event consumer invalidation key.
T4 Refresh A hoàn tất, cố công bố v41.
```

Một cache có TTL đúng vẫn có thể bị **stale refill** nếu các writer/callback không dùng cùng giao thức.

Tùy provider và luồng cập nhật, hãy thiết kế:

- Candidate mang version từ cùng snapshot nguồn.
- Conditional publish theo version/generation tại nơi ghi.
- Invalidation có thể replay, không bỏ sót event.
- Đường đọc quan trọng kiểm tra nguồn hoặc version tối thiểu.

**Expiry callback không phải nơi thực hiện transaction chống ghi lùi.** Nó chỉ quyết định thời lượng entry hợp lệ sau khi được cache chấp nhận.

## 11. Logical expiration và physical cleanup không cùng thời điểm

Một entry đến hạn ở T+60s có thể **không còn được trả như hit** nhưng node chứa entry vẫn có thể tồn tại tạm thời trong cấu trúc Caffeine trước khi maintenance thu hồi.

```text
T0     PUT(K, V), TTL=60s
T+60s  Entry không còn hợp lệ về logic
T+70s  Ít traffic: một số metadata có thể chưa được dọn vật lý
T+80s  GET(K) -> MISS, maintenance xử lý tùy hoạt động
```

Caffeine thực hiện bảo trì expiration trong quá trình hoạt động cache, không cam kết quét toàn bộ key đúng từng nano. Với cache rất ít traffic, có thể cấu hình scheduler để thúc đẩy cleanup.

### 11.1. `Scheduler.systemScheduler()`

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Scheduler;

var cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(java.time.Duration.ofSeconds(60))
        .scheduler(Scheduler.systemScheduler())
        .build();
```

`Scheduler.systemScheduler()` phụ thuộc khả năng scheduling của Java runtime/Caffeine đang dùng. Scheduler giúp xử lý **prompt expiration**, nhưng không hứa:

- Cleanup chính xác tại giây thứ 60 đến từng nanosecond.
- JVM GC lập tức thu hồi mọi byte của value.
- Callback invalidation được gửi tới tất cả pod.
- Giá trị đã trả trước đó tự biến mất khỏi reference của caller.
- Nguồn được tự động cập nhật cho lần lookup tiếp theo.

### 11.2. `Cache.cleanUp()`

`cache.cleanUp()` yêu cầu cache thực hiện các việc maintenance đang chờ. Hữu ích để xác minh dọn entry trong test và một số tình huống vận hành có chủ đích.

**Không gọi `cleanUp()` ở mỗi request** chỉ để thấy size giảm ngay, vì có thể thêm CPU/contention và không cải thiện tính đúng đắn của lookup. Hãy đo maintenance/heap và dùng scheduler hoặc worker vận hành phù hợp khi cần.

### 11.3. Size không nhất thiết giảm đồng bộ

`estimatedSize()` là số entry **ước lượng**, có thể bị ảnh hưởng bởi maintenance đang chờ. Trong test TTL, dùng:

1. `getIfPresent(key) == null` để kiểm chứng entry đã hết hạn về logic.
2. `cleanUp()` rồi quan sát `estimatedSize()` nếu cần xác minh cleanup.

Không dùng `estimatedSize()==0` ngay chính xác sau bước tăng fake clock làm thước đo duy nhất của expiration.

## 12. `maximumSize` và TTL là hai giới hạn độc lập

TTL không kiểm soát đỉnh dung lượng tuyệt đối. Một cache có 100.000 request đến **100.000 key khác nhau** trong một giây vẫn có thể giữ 100.000 entry trước khi TTL 5 phút hết.

Kết hợp:

```java
Cache<String, ProductSnapshot> bounded = Caffeine.newBuilder()
        .maximumSize(30_000)
        .expireAfterWrite(Duration.ofMinutes(5))
        .recordStats()
        .build();
```

- `maximumSize` giới hạn **số entry mục tiêu**; Caffeine có cơ chế capacity eviction khi cần.
- `expireAfterWrite` giới hạn tuổi theo lần ghi.
- Entry chưa hết hạn vẫn có thể bị loại vì dung lượng.
- Entry hết hạn vẫn có thể nằm tạm trong cấu trúc nội bộ trước cleanup.

Nếu value size khác nhau rất mạnh, cân nhắc `maximumWeight` và `weigher` thay vì chỉ giới hạn số entry. **Weight là đơn vị do ứng dụng quy ước**, không tự là số byte heap thật.

### 12.1. Không bỏ qua heap/GC

Một entry còn sống giữ object graph của value và key, có thể làm live heap tăng. Cần đo:

- Used heap, GC pause/throughput, RSS/container memory.
- Entry count/weighted size (nếu theo dõi được).
- Hit rate, eviction cause và số lượng key nóng.
- Redis QPS hoặc origin QPS tăng khi eviction.
- p95/p99 của application; cache hit cao không bảo đảm p99 tốt nếu GC bị ảnh hưởng.

### 12.2. TTL dài hơn không phải lúc nào cũng rẻ hơn

TTL dài có thể tăng hit rate nhưng:

- Giữ value ít dùng lâu hơn, tăng memory.
- Tăng thời gian stale nếu không có invalidation.
- Giữ dữ liệu âm NOT_FOUND lâu, che resource mới.
- Làm cache chứa nhiều version/key group cũ.
- Giảm source QPS nhưng tăng GC/network/serializer cost.

Quyết định TTL phải **đồng thời xem latency, source QPS, RAM và độ mới**.

## 13. Caffeine L1 và Redis L2: thời hạn phải phối hợp

Trong một hệ thống nhiều tầng:

```mermaid
flowchart TD
    A[API đọc key K] --> B{Caffeine L1 còn hợp lệ?}
    B -->|HIT| C[Trả value từ JVM]
    B -->|MISS| D{Redis L2 hit và version hợp lệ?}
    D -->|HIT| E[Tính remaining hard TTL]
    E --> F[Populate Caffeine L1 với thời hạn không vượt deadline]
    F --> C
    D -->|MISS| G[Single-flight/load source có giới hạn]
    G --> H[Nhận snapshot kèm version/deadline]
    H --> I[Ghi L2 rồi L1 theo chính sách consistency]
    I --> C
```

### 13.1. TTL L1 không nên vượt TTL nguồn đã cam kết

Ví dụ:

```text
T0   Origin trả Product v42, source freshness deadline = T0+5m
T+4m Redis L2 trả v42 cho pod mới
Pod L1 configure fixed expireAfterWrite(5m)
T+8m Pod có thể vẫn HIT v42 nếu không có invalidation
```

Nếu SLA là tối đa 5 phút kể từ T0, fixed TTL như vậy **vượt hợp đồng**. Có hai cách thiết kế:

1. Mang `validUntil` vào value L1, dùng `Expiry` để cấp **remaining TTL**, như phần 8.
2. Nếu không cần TTL per-entry, có thể có cơ chế **kiểm tra deadline ở đường đọc** và từ chối stale; tính chi phí network/CPU của kiểm tra đó.

Không đơn giản dùng `TTL_L1 <= TTL_L2` rồi cho rằng source freshness được giữ. TTL L2 cũng có thể đã chạy một phần trước lúc L1 populate.

### 13.2. Redis và Caffeine không chung đồng hồ expiration

- Redis `EXPIRE/PEXPIRE` có trạng thái TTL theo key trong Redis.
- Caffeine expiration diễn ra theo ticker/time policy của **mỗi JVM**.
- Hai tầng có thể dùng deadline nguồn chung nhưng vẫn có độ lệch, network delay và eviction riêng.
- Redis key có thể bị evict vì memory trước TTL; Caffeine entry cũng vậy theo capacity.
- Không suy rằng “Redis đã hết hạn” sẽ tự loại entry tương ứng trên mọi Caffeine L1.

Khi tính remaining TTL từ Redis, cần xác định **mốc deadline tuyệt đối đáng tin**, không chỉ lấy mỗi lần Redis hit rồi cấp lại một TTL đầy đủ cho L1.

### 13.3. Invalidation phân tán vẫn cần

Khi DB commit v43, L1 của nhiều pod không tự biết thay đổi. Có thể áp:

- Event invalidation có khả năng replay và xử lý trùng.
- L1 TTL bảo thủ theo mức stale cho phép.
- Source-version/generation check khi nghiệp vụ cần.
- Bypass/revalidation tại nguồn ở bước quyết định quan trọng.

Caffeine L1 là cache cục bộ; Spring `@CacheEvict` trên một pod không phải lệnh xóa mọi Caffeine trên cluster nếu thiếu cơ chế phân phối.

## 14. Spring Cache: cấu hình TTL nằm ở provider

`@Cacheable` giúp mô tả cache name và key:

```java
@Cacheable(
    cacheNames = "product-detail",
    key = "#tenantId + ':' + #sku"
)
public ProductSnapshot loadProduct(String tenantId, String sku) {
    return repository.loadSnapshot(tenantId, sku);
}
```

**Annotation này không tự định nghĩa expiration.** Khi dùng `CaffeineCacheManager`, TTL được cấu hình qua Caffeine builder hoặc cache instance đăng ký với manager.

### 14.1. Ví dụ Spring Java config

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.cache.caffeine.CaffeineCacheManager;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import java.time.Duration;

@Configuration
@EnableCaching
public class CacheConfiguration {

    @Bean
    CacheManager caffeineCacheManager() {
        CaffeineCacheManager manager = new CaffeineCacheManager(
                "product-detail");
        manager.setCaffeine(Caffeine.newBuilder()
                .maximumSize(20_000)
                .expireAfterWrite(Duration.ofMinutes(5))
                .recordStats());
        return manager;
    }
}
```

Nếu `product-detail` cần variable `Expiry` nhưng một cache khác chỉ cần access TTL, cần **các cache configuration/profile riêng** theo CacheManager/cơ chế đăng ký phù hợp. Không mong `@Cacheable` tự chọn TTL theo payload trừ khi provider được cấu hình để làm vậy.

### 14.2. Những điểm dễ hiểu sai

- Spring Cache abstraction không tự xếp L1 Caffeine trước Redis L2; cần thiết kế tầng điều phối hoặc cache adapter rõ ràng.
- `@Cacheable(sync = true)` có thể yêu cầu đồng bộ loader cùng key trong phạm vi provider hỗ trợ, nhưng không phải distributed single-flight mặc định.
- Trong proxy-based interception, lời gọi `this.loadProduct(...)` từ cùng bean có thể **không đi qua cache interceptor**.
- `@CacheEvict` là invalidation, không tự bảo đảm transaction DB + cache hoặc cross-pod invalidation.
- Variable `Expiry` thường yêu cầu value chứa đủ metadata deadline; nhiều dữ liệu null/Optional/serialization khác nhau cần kiểm thử.
- Cấu hình Caffeine/Redis/Spring thay đổi theo version; kiểm tra provider và behavior thật trước khi gắn metrics/dashboard.

## 15. Đồng thời khi TTL hết hạn: tránh cache stampede

Giả sử một hot key được đọc 1.000 request/giây, TTL 60 giây. Khi hết hạn, nhiều luồng có thể cùng thấy miss trước khi một loader ghi value mới.

```text
T0   K hết hạn
T1   200 request đồng thời hỏi K
T2   Nếu code GET -> DB -> PUT không điều phối:
     rất nhiều request có thể cùng gọi DB
```

### 15.1. Sử dụng atomic loading theo key

Với Caffeine:

```java
ProductSnapshot value = productCache.get(
        canonicalKey,
        key -> repository.loadSnapshot(key));
```

`Cache.get(key, mappingFunction)` cung cấp cơ chế tính value cho key một cách nguyên tử trong **một cache object**, tránh nhiều mapping computation đồng thời cho cùng key trong phạm vi đó.

**Không suy ra:**

- Chỉ có một loader trên toàn cluster nhiều pod.
- Có hạn mức tổng đồng thời cho **những key khác nhau**.
- Loader chắc chắn lấy được bản mới nhất từ nguồn.
- Kết quả null được cache thành negative entry.
- Waiter không bao giờ bị timeout khi loader bị treo.

### 15.2. TTL jitter và hard deadline

Nếu 10.000 entry cùng được prewarm, fixed TTL 300 giây khiến nhiều key hết hạn gần nhau, tạo origin burst. Có thể dùng variable TTL với jitter có kiểm soát:

```text
TTL tối đa theo nghiệp vụ = 300 giây
Chọn TTL cho từng entry trong khoảng 270–300 giây
```

Như vậy các key có thể hết hạn phân tán hơn, **không làm tăng tuổi vượt 300 giây**. Jitter nên được chọn ổn định/đúng scope, tránh phụ thuộc vào random mỗi lần đọc gây reset vô nghĩa.

Nếu code `Expiry` tính random TTL tại `expireAfterRead`, một hot key có thể bị gia hạn hoặc rút ngắn bất thường theo mỗi request. Thường nên chọn jitter **khi create/update**, rồi trả `currentDuration` khi read.

TTL jitter **không thay thế** single-flight, rate limit hoặc concurrency limit; invalidation theo sự kiện vẫn có thể làm lạnh hàng loạt key cùng lúc.

### 15.3. Stale-while-revalidate chỉ khi được phép

Một soft TTL có thể kích hoạt refresh trước hard TTL, đồng thời phục vụ value cũ trong giới hạn hợp đồng. Nhưng với quyền truy cập, thanh toán hay tồn kho tại điểm quyết định, serve-stale có thể không được phép.

Nếu có soft/hard TTL riêng, đừng gán chúng tùy tiện cho `expireAfterAccess` và `expireAfterWrite`: chúng đo **hai loại thời gian khác nhau**. Hãy dùng value metadata/trạng thái và chiến lược refresh rõ ràng.

## 16. Vấn đề kỹ thuật: mutable value, expiry callback và đồng hồ

### 16.1. Value nên bất biến

Nếu value chứa một `List` mutable và code khác sửa list sau khi `put`, Caffeine không tự gọi lại `expireAfterUpdate`. Nếu chính sách TTL dựa vào field bị mutate tại chỗ, expiration có thể không còn phản ánh trạng thái mới.

Thực hành tốt:

- Dùng immutable record/value cho snapshot.
- Khi data đổi, tạo instance mới rồi `put`/conditional update.
- Không sửa version/deadline ngầm trong object đang cache.
- Nếu cache lưu một collection lớn, bảo đảm không giữ reference ngoài ý muốn làm tăng heap hoặc gây data race.

### 16.2. Callback `Expiry` nên nhanh, xác định và không block

`Expiry` được Caffeine gọi khi thao tác cache cần tính expiration. Nếu callback:

- Gọi database/HTTP API.
- Chờ Redis lock.
- Serialize object lớn.
- Ghi log đồng bộ với payload đầy đủ.

thì chính thao tác cache rẻ có thể bị kéo dài và phát sinh contention. **TTL policy nên dựa trên metadata có sẵn**, không chạy một workflow phân tán từ callback.

### 16.3. Monotonic ticker và wall clock là hai vai trò khác

- Caffeine `Ticker` cung cấp nanoseconds từ mốc tùy ý, phù hợp tính thời lượng.
- `Clock` hoặc Instant/epoch timestamp dùng cho deadline tuyệt đối từ nguồn.
- Không trừ `System.nanoTime()` cho `Instant.now().toEpochMilli()`.
- Nếu test có fake ticker nhưng callback lấy `System.currentTimeMillis()` thật, test variable deadline **không hoàn toàn deterministic**.
- Khi dùng time-based business logic, inject một `Clock` testable và kiểm tra mốc deadline ở đường quyết định nếu yêu cầu mạnh.

### 16.4. Độ chính xác thực tế của thời điểm hết hạn

Không kỳ vọng mọi thread quan sát thời gian tuyệt đối giống nhau tới từng nano; thời điểm bắt đầu thao tác, ticker resolution, maintenance và trạng thái concurrent có thể ảnh hưởng. Test cần rõ **trước deadline**, **sau deadline**, và điều kiện đồng thời chứ không phụ thuộc một race tại đúng mốc nano.

## 17. Kiểm thử với `Ticker` giả: không dùng `Thread.sleep`

Caffeine có `Ticker` để cho phép test điều khiển thời gian expiration. Chờ `Thread.sleep(300_000)` vừa chậm vừa không ổn định do scheduler, GC và tải máy.

Ví dụ sau dùng Java + JUnit 5 giả định dự án đã có dependencies Caffeine/JUnit:

```java
import static org.junit.jupiter.api.Assertions.*;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CaffeineExpiryTest {
    private final AtomicLong nowNanos = new AtomicLong();

    private Ticker testTicker() {
        return nowNanos::get;
    }

    private void advanceSeconds(long seconds) {
        nowNanos.addAndGet(TimeUnit.SECONDS.toNanos(seconds));
    }

    @Test
    void writeTtlIsNotExtendedByReads() {
        Cache<String, String> cache = Caffeine.newBuilder()
                .expireAfterWrite(Duration.ofSeconds(10))
                .ticker(testTicker())
                .build();

        cache.put("K", "v1");
        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(5); // Tổng 11 giây sau lần ghi.
        assertNull(cache.getIfPresent("K"));
    }

    @Test
    void accessTtlIsExtendedByHits() {
        Cache<String, String> cache = Caffeine.newBuilder()
                .expireAfterAccess(Duration.ofSeconds(10))
                .ticker(testTicker())
                .build();

        cache.put("K", "v1");
        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(11);
        assertNull(cache.getIfPresent("K"));
    }

    @Test
    void combinedPoliciesUseEarlierDeadline() {
        Cache<String, String> cache = Caffeine.newBuilder()
                .expireAfterWrite(Duration.ofSeconds(20))
                .expireAfterAccess(Duration.ofSeconds(8))
                .ticker(testTicker())
                .build();

        cache.put("K", "v1");
        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(6);
        assertEquals("v1", cache.getIfPresent("K"));

        advanceSeconds(9); // 21 giây từ lần ghi, dù mới đọc ở giây 12.
        assertNull(cache.getIfPresent("K"));
    }
}
```

### 17.1. Vì sao những test này ổn định hơn sleep?

- `Ticker` không phụ thuộc thời gian thực.
- Trong test write TTL, một lần get giữa kỳ không làm mốc hết hạn thay đổi.
- Trong test access TTL, mỗi hit làm mốc idle được tính lại.
- Test combined xác minh **write deadline** vẫn chặn entry dù access gần đây.

### 17.2. Kiểm tra physical cleanup riêng

```java
nowNanos.addAndGet(TimeUnit.SECONDS.toNanos(30));
cache.cleanUp();
long afterMaintenance = cache.estimatedSize();
```

Đoạn trên chỉ minh họa thêm vào một test có biến `cache` và `nowNanos` trong scope; nó không phải phương thức độc lập. Hãy kiểm tra logical expiration bằng `getIfPresent` trước, sau đó dùng `cleanUp()` khi muốn xác minh entry đã được bảo trì loại bỏ.

**Không lấy `estimatedSize()` trước maintenance làm bằng chứng entry còn hợp lệ**.

## 18. Kiểm thử variable TTL và điều kiện update

Một test cần chứng minh FOUND 5 phút và NOT_FOUND 20 giây không bị gia hạn bởi read.

### 18.1. Một bộ test bằng fake ticker

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.*;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class VariableExpirationTest {

    @Test
    void foundAndNotFoundHaveDifferentTtl() {
        AtomicLong clock = new AtomicLong();
        Ticker ticker = clock::get;

        Cache<String, Boolean> cache = Caffeine.newBuilder()
                .ticker(ticker)
                .expireAfter(new Expiry<String, Boolean>() {
                    long ttl(Boolean found) {
                        return found
                                ? TimeUnit.MINUTES.toNanos(5)
                                : TimeUnit.SECONDS.toNanos(20);
                    }

                    @Override
                    public long expireAfterCreate(
                            String key, Boolean value, long now) {
                        return ttl(value);
                    }

                    @Override
                    public long expireAfterUpdate(
                            String key, Boolean value,
                            long now, long currentDuration) {
                        return ttl(value);
                    }

                    @Override
                    public long expireAfterRead(
                            String key, Boolean value,
                            long now, long currentDuration) {
                        return currentDuration;
                    }
                })
                .build();

        cache.put("FOUND", true);
        cache.put("NOT_FOUND", false);

        clock.addAndGet(TimeUnit.SECONDS.toNanos(21));
        assertEquals(Boolean.TRUE, cache.getIfPresent("FOUND"));
        assertNull(cache.getIfPresent("NOT_FOUND"));

        clock.addAndGet(TimeUnit.MINUTES.toNanos(5));
        assertNull(cache.getIfPresent("FOUND"));
    }
}
```

`Boolean` ở đây chỉ mô phỏng FOUND/NOT_FOUND cho test TTL. Trong hệ thật, value cần bao gồm payload/metadata nguồn, và status phải được mô hình hóa rõ thay vì dùng boolean khi có nhiều kết quả như permission denied hoặc timeout.

### 18.2. Test update reset TTL có chủ đích

Ví dụ:

```text
T0    PUT(K, FOUND)      -> TTL 5 phút
T+4m  PUT(K, NOT_FOUND)  -> TTL theo value mới là 20 giây
T+4m15s GET(K)          -> vẫn thấy NOT_FOUND
T+4m25s GET(K)          -> MISS
```

Thử thêm tình huống NOT_FOUND → FOUND và xác minh TTL 5 phút được áp cho value mới. **Đừng suy trạng thái nguồn chỉ từ cache operation**: nếu sự kiện DELETE/CREATE thực tế xảy ra, các luồng phải phối hợp invalidation/version để không ghi lùi.

### 18.3. Test hard deadline

Với `CachedPrice.validUntilEpochMillis`:

1. Inject một `Clock` cố định và một fake `Ticker` cùng xuất phát từ một mốc có thể kiểm soát.
2. Đặt deadline nguồn cách 30 giây.
3. Populate L1; ứng dụng phải chỉ cấp tối đa 30 giây.
4. Tiến cả hai clock phù hợp, xác nhận MISS sau deadline.
5. Populate lại từ L2 khi deadline nguồn **đã qua** phải được từ chối hoặc có TTL bằng 0.
6. Thử clock skew giữa pod, deadline quá xa và value thuộc version cũ.

Một fake ticker riêng **không điều khiển `Clock.systemUTC()`** của callback; inject clock testable để kiểm thử deterministic.

## 19. Ma trận kiểm thử đồng thời, lỗi và vận hành

| Tình huống | Kết quả cần xác minh |
| --- | --- |
| `expireAfterWrite(10s)`, read ở giây 6 | Hit ở 6 giây; miss sau 10 giây từ lần ghi |
| `expireAfterAccess(10s)`, hit mỗi 6 giây | Entry còn hit do idle được reset |
| Kết hợp write 20s, access 8s | Entry hết sau 20s dù access thường xuyên |
| FOUND 5m, NOT_FOUND 20s | TTL riêng đúng; read không gia hạn nếu policy trả currentDuration |
| Thay FOUND bằng NOT_FOUND | Callback update áp TTL mới |
| `null` từ loader | Không tự cache một NOT_FOUND entry |
| Cache vừa expire nhưng ít traffic | Logical miss đúng; cleanup có thể xảy ra sau |
| Scheduler đang bật | Dọn kịp hơn theo đo đạc, không hứa hard real-time |
| Capacity pressure trước TTL | Entry có thể evict trước expiration; không coi là lỗi |
| L1 nhận value L2 cũ 4/5 phút | Remaining TTL tối đa 1 phút theo hard deadline |
| CREATE sau negative cache | Invalidation hoặc TTL ngắn tránh giữ NOT_FOUND sai |
| Event cập nhật nguồn khi entry còn TTL | Đường invalidation/version giữ freshness SLA |
| Refresh cũ hoàn tất sau event v42 | Không cho stale refill vượt rào version/generation |
| 100 request đồng thời khi hot key expire | Kiểm tra duplicate origin loads, single-flight và waiter |
| Nhiều pod dùng Caffeine local | Mỗi pod có TTL/size riêng; không mặc định event lan qua JVM |
| Key đã bị evict vì RAM | Redis/source load tăng có giới hạn |
| Callback `Expiry` mất nhiều thời gian | Đo latency cache hit/miss, tối ưu callback |
| Clock có sai lệch lớn | Không serve value quá hard deadline tại quyết định quan trọng |
| Micrometer/Stats sau restart | Tính rate từ delta counter, không trộn lifetime khác nhau |
| Refresh thất bại / DB timeout | Không cache lỗi như FOUND hoặc NOT_FOUND |
| Test fake ticker kết hợp scheduler thật | Hiểu được hai cơ chế thời gian khác phạm vi |

### 19.1. Các kiểm thử phi chức năng

- **Load test:** chạy với working set nóng/lạnh, đo tỷ lệ hit khi TTL thay đổi.
- **Capacity test:** cache có hàng trăm nghìn key trong cửa sổ TTL, xác minh heap/RSS không vượt SLO.
- **Failure injection:** Redis L2 timeout, DB chậm, invalidation trễ, pod restart.
- **Version race:** refresh A v41 chậm, DB commit v42, refresh B công bố v42, A hoàn tất sau; reader không được nhận bản cũ ngoài hợp đồng.
- **Hot-key expiration:** tạo nhiều request tới cùng key tại ranh giới TTL, đo origin QPS và queue.
- **Data freshness check:** đối chiếu sample key với nguồn để phát hiện stale served, không chỉ xem hit rate.

Một TTL được coi là “tốt” khi nó đạt **freshness SLO và latency/resource budget**, không phải khi mọi test đều có cache hit.

## 20. Đo hiệu quả expiration trong production

### 20.1. Caffeine stats và removal causes

Ví dụ:

```java
var stats = productCache.stats();

long hits = stats.hitCount();
long misses = stats.missCount();
long evictions = stats.evictionCount();
double hitRate = stats.hitRate();
long estimatedEntryCount = productCache.estimatedSize();
```

Cần bật `recordStats()` để nhận stats phù hợp. Đây là **thống kê của cache object trong JVM**, không tự là tỷ lệ request API được phục vụ từ cache.

Khi một entry bị loại, có thể dùng `removalListener` để theo dõi `RemovalCause.EXPIRED`, `SIZE`, `EXPLICIT`, `REPLACED`, `COLLECTED` theo ngữ nghĩa Caffeine. Callback là telemetry bổ sung, **không phải event bus transaction đáng tin**. Đừng gọi network hoặc thực hiện workflow lâu trong listener.

### 20.2. Những metric nên đi cùng TTL

| Chỉ số | Giúp trả lời |
| --- | --- |
| **L1 hit/miss ratio** | Chính sách expiration có giữ được hot set? |
| **L1 EXPIRED removals** | Bao nhiêu entry hết hạn theo thời gian? |
| **L1 SIZE evictions** | Capacity có gây mất entry sớm hơn TTL không? |
| **Cache entry count/weight** | Đang giữ bao nhiêu dữ liệu? |
| **Remaining TTL / value age sampled** | Value được phục vụ có gần hard deadline không? |
| **Redis L2 conditional hit rate** | L1 miss có được L2 hấp thụ? |
| **Origin QPS/load latency** | TTL có gây tăng tải nguồn? |
| **Single-flight joined / duplicate loads** | Expiration đồng loạt có gây stampede? |
| **API latency p50/p95/p99** | Hit nhiều hơn có cải thiện UX? |
| **JVM heap used / GC pauses** | TTL dài có tạo memory pressure? |
| **Invalidation lag / stale served** | Dữ liệu có đạt giới hạn độ mới? |
| **Refresh success/failure** | Có nhiều task refresh lặp hoặc lỗi không? |

Một cache có hit rate 99% nhưng phục vụ giá cũ vượt SLA vẫn **không đạt yêu cầu**. Ngược lại, TTL thận trọng có hit rate thấp hơn nhưng đúng dữ liệu và bảo vệ nguồn trong giới hạn có thể là lựa chọn phù hợp.

### 20.3. Bảng phân tích TTL giả lập

Các số sau là **mô hình thử nghiệm giả định**, không phải benchmark Caffeine:

| TTL L1 | L1 hit rate | Redis reads/s | Origin calls/s | Stale vượt SLA? | GC pause p99 |
| --- | ---: | ---: | ---: | --- | ---: |
| 10 s | 68% | 3.200 | 120 | Không | 18 ms |
| 30 s | 82% | 1.800 | 90 | Không | 20 ms |
| 120 s | 91% | 900 | 70 | Có nếu SLA 30 s | 23 ms |
| 600 s | 96% | 400 | 50 | Có | 35 ms |

Nếu hard freshness SLA là **30 giây**, hai hàng 120 s và 600 s không thể được chọn chỉ vì hit rate cao. Trong 10 s và 30 s, cần xem p99/heap, invalidation và chi phí để quyết định.

### 20.4. Chọn TTL bằng dữ liệu

1. Đo baseline với TTL ngắn và capacity cố định.
2. Chia workload theo key/domain/value size.
3. Tăng từng mức TTL trong **ngưỡng freshness cho phép**.
4. Giữ số pod, traffic và source capacity tương đương.
5. Đo hit/miss, origin QPS, heap/GC, p95/p99 và stale served.
6. Xác nhận expired vs capacity eviction không bị lẫn.
7. Thử cold start, hot-key expiry, Redis outage, DB slow và invalidate.
8. Tính **lợi ích biên** của việc tăng TTL thay vì tối đa hóa hit rate.

## 21. Những lỗi phổ biến khi cấu hình Caffeine expiration

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Chỉ dùng `expireAfterAccess` cho dữ liệu giá biến động | Hot key có thể sống quá lâu | Write TTL/hard deadline + invalidation |
| Coi `expireAfterWrite` tính từ thời điểm source commit | Copy L2→L1 reset tuổi nguồn | Mang deadline nguồn và TTL còn lại |
| Tăng TTL sau mỗi cache hit | Có thể giữ value không bao giờ expire | Giữ `currentDuration` khi read nếu cần hard deadline |
| So `Expiry.currentTime` với Unix epoch | Sai đơn vị và sai mốc thời gian | Dùng injected `Clock` cho deadline, ticker cho duration |
| Dùng milliseconds như nanoseconds | TTL sai 1.000.000 lần | Dùng `TimeUnit` hoặc `Duration` conversion |
| Chỉ đặt expiration không đặt capacity | Quá nhiều key cùng trong TTL làm tràn heap | `maximumSize`/`maximumWeight` |
| Dùng `maximumWeight` như heap bytes chính xác | Cấu hình không phản ánh object overhead | Calibrate weigher + đo heap/GC |
| Gọi DB/API trong callback `Expiry` | Tăng contention, đẩy latency lên cao | Callback ngắn, dùng metadata của value |
| Dùng `Thread.sleep` để test TTL dài | Test chậm, không ổn định | `Ticker` giả và `Clock` inject |
| Đánh đồng expiration với physical cleanup | Kết luận sai về size/memory ngay tại deadline | Test logical miss, rồi `cleanUp()` |
| Gọi `cleanUp()` trong mỗi request | Maintenance overhead không cần thiết | Scheduler/bảo trì phù hợp |
| Coi `refreshAfterWrite` là hard TTL | Phục vụ dữ liệu cũ quá hạn | Expiration/hard deadline riêng |
| Cache `null` để chống penetration | Caffeine không giữ null theo loader thông thường | Wrapper NOT_FOUND với TTL riêng |
| Cache timeout như NOT_FOUND | Trả sai khi nguồn đang hỏng | Phân loại outcome nguồn |
| Không invalidation khi CREATE/DELETE | Negative/positive entry stale | Event/version/tombstone |
| Coi local Caffeine là cache phân tán | Nhiều pod trả các phiên bản khác nhau | L1 invalidation + L2/source protocol |
| Dùng số entry làm byte memory | Không phản ánh value size | Weigher/heap profiling |
| Quên source QPS khi TTL nhỏ | Expiration gây stampede | Single-flight, limiter, jitter |
| Đo lifetime stats thay 5 phút gần nhất | Dashboard sai cửa sổ | Delta counters cùng population |
| Tối ưu hit rate nhưng bỏ SLO độ mới | Trả dữ liệu cũ dù latency đẹp | Đánh giá correctness trước |

## 22. Bài tập tình huống

Một dịch vụ **catalog** chạy 6 pod, mỗi pod dùng Caffeine L1 với Redis L2 dùng chung. Dữ liệu sản phẩm có thể đổi giá trong ngày, và business yêu cầu màn hình giá không được cũ quá **5 phút** so với lần xác nhận nguồn hợp lệ. Một loại metadata ít đổi có thể để idle 10 phút; kết quả NOT_FOUND cho SKU mới được phép giữ tối đa **15 giây**.

Cấu hình hiện tại:

```java
Cache<String, LookupResult> cache = Caffeine.newBuilder()
        .maximumSize(50_000)
        .expireAfterAccess(Duration.ofMinutes(10))
        .build();
```

Một tình huống:

```text
T0    Database/Redis L2 có Product v41.
T+4m  Một pod đọc v41 từ L2, ghi lại vào Caffeine L1.
T+4m10s L1 tiếp tục được truy cập mỗi giây.
T+5m  Đến hard freshness deadline của bản v41.
T+6m  Pod vẫn tiếp tục trả L1 HIT nếu chỉ dựa trên access TTL.
```

**Câu hỏi:**

1. Vì sao `expireAfterAccess(10m)` không đáp ứng hard freshness của giá 5 phút?
2. Nếu chuyển sang `expireAfterWrite(5m)` trên L1, việc populate L1 ở T+4m có tự giải quyết vấn đề không? Vì sao?
3. Trong tình huống trên, L1 tối đa nên giữ v41 thêm bao lâu sau T+4m nếu deadline nguồn là T+5m?
4. Cần metadata gì trong cache value để variable `Expiry` tính remaining TTL?
5. Khi `Expiry.expireAfterRead` trả `currentDuration`, có gia hạn TTL không?
6. Khi `Expiry.expireAfterRead` trả toàn bộ 5 phút sau mỗi read, rủi ro gì với hot key?
7. Nếu muốn NOT_FOUND TTL 15 giây còn FOUND tối đa 5 phút, có thể giải quyết bằng `expireAfterWrite(5m)` chung không?
8. Trình bày ngắn cách viết `expireAfterCreate`, `expireAfterUpdate` và `expireAfterRead` cho FOUND/NOT_FOUND.
9. Nếu NOT_FOUND được lưu ở T0 nhưng CREATE thành công ở T+3s, cần cơ chế nào để thấy sản phẩm ngay thay vì đợi TTL?
10. Một entry expired về logic ở T+60s có nhất thiết làm used heap giảm ngay không?
11. `Ticker` giúp test expiration như thế nào? Tại sao cần inject thêm `Clock` nếu policy dựa vào epoch deadline?
12. Nếu 10.000 key cùng hết TTL, cần cơ chế gì để bảo vệ database?
13. `refreshAfterWrite(4m)` có bảo đảm bản v41 không còn được trả sau hard deadline 5m không?
14. Capacity `maximumSize(50_000)` giúp điều gì và không thể kiểm soát trực tiếp điều gì?
15. Với 6 pod, local Caffeine `invalidate(key)` ở pod A có tự xóa key trên B–F không?
16. Bạn sẽ đo những metric nào để chứng minh TTL mới giảm stale mà không làm origin QPS và p99 vượt ngưỡng?

**Gợi ý đối chiếu:**

- Access TTL được gia hạn do lượt truy cập; hot key có thể được giữ lâu hơn nguồn cho phép.
- Fixed write TTL bắt đầu từ lúc L1 ghi ở T+4m, có nguy cơ kéo dài tới T+9m; không biết deadline nguồn nếu không mang metadata.
- Remaining TTL đúng chỉ khoảng **1 phút**, theo hard deadline T+5m.
- Mang `sourceVersion`, `validUntil`/hard expiry, trạng thái FOUND/NOT_FOUND và phạm vi key đúng.
- Trả `currentDuration` giữ thời hạn còn lại, không cấp mới TTL.
- Có thể biến access thành gia hạn vĩnh viễn, vượt freshness budget.
- Không. Cần variable expiration hoặc tách cache với thời hạn riêng.
- Create: FOUND 5m/NOT_FOUND 15s; Update: tính lại theo value mới; Read: trả currentDuration hoặc giới hạn theo deadline, không reset tùy tiện.
- Event invalidation sau CREATE/RESTORE, hoặc kiểm chứng nguồn cho đường đọc yêu cầu mạnh.
- Không. Logical expiration và physical cleanup/GC khác thời điểm.
- Fake `Ticker` kiểm tra duration không cần sleep; `Clock` testable cho epoch deadline và clock skew.
- Single-flight theo key, concurrency/rate limit tới nguồn, TTL jitter trong hard deadline và queue bounded.
- Không. Refresh eligibility và expiration là khác nhau; cần hard TTL/deadline và kiểm thử behavior.
- Max entry count bảo vệ cardinality tương đối, không đo heap bytes chính xác hoặc bảo đảm freshness.
- Không. Mỗi pod có cache object riêng; cần event/generation/invalidation đa instance.
- Đo stale served, source-version lag, EXPIRED removals, L1 hit, Redis L2 hit, origin QPS, loader concurrency, heap/GC và p95/p99.

## Ghi nhớ

**Caffeine có ba cách điều khiển thời hạn phổ biến:** `expireAfterWrite` giới hạn tuổi theo lần ghi, `expireAfterAccess` loại entry không được dùng một khoảng thời gian, còn `expireAfter(Expiry)` cho phép quyết định TTL tại create/update/read dựa trên value và metadata nghiệp vụ. Write TTL không được gia hạn bởi các lần đọc, nhưng access TTL **có thể khiến hot key sống lâu**; khi kết hợp hai fixed policy, entry hết hạn nếu một trong hai deadline đến trước. Với variable TTL, hiểu đúng `currentDuration` theo **nanoseconds** và không nhầm `Ticker.currentTime` với Unix epoch. Đặc biệt trong **Caffeine L1 – Redis L2**, không cấp lại toàn bộ thời hạn khi copy một value nguồn đã cũ; dùng **remaining hard TTL**, version và invalidation theo chính sách. Logical expiration khác cleanup vật lý; `Scheduler` và `cleanUp()` giúp bảo trì nhưng không phải timer giao dịch thời gian thực. Hãy kiểm thử bằng fake `Ticker` và đánh giá đồng thời **hit rate, origin QPS, heap/GC, p95/p99 và freshness** để chọn TTL có lợi mà vẫn đúng dữ liệu.
