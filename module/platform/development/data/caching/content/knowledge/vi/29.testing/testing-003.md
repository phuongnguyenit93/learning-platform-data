# Kiểm thử TTL bằng đồng hồ điều khiển được

## Mục tiêu học tập

Sau khi học bài này, bạn có thể:

- Giải thích TTL (*time-to-live*) trong cache, phân biệt **hết hạn vật lý** với **không còn được phép phục vụ** theo chính sách nghiệp vụ.
- Phân biệt đồng hồ thời gian thực `java.time.Clock` với bộ đo thời gian trôi qua `com.github.benmanes.caffeine.cache.Ticker`; chọn đúng điểm tiêm thời gian khi kiểm thử.
- Kiểm thử chính xác các thời điểm **trước hạn, đúng hạn, sau hạn** mà không dùng `Thread.sleep` hay phụ thuộc tốc độ máy CI.
- Viết `ManualClock` và `ManualTicker` nhỏ, thread-safe, để tái hiện `expireAfterWrite`, `expireAfterAccess`, soft/hard TTL và những race xảy ra trong refresh.
- Hiểu `@Cacheable`, `CaffeineCacheManager`, Redis `EX/PX/PTTL` và giới hạn của fake clock đối với Redis server.
- Thiết kế test cho stale-while-revalidate (SWR), stale-if-error (SIE), cache stampede, stale refill, version guard, negative caching và nhiều tầng Caffeine/Redis.
- Đặt kỳ vọng khác nhau cho unit, component, integration và chaos test; đo mức độ đúng, nguồn truy vấn, thời gian và số liệu hit/eviction.

## 1. Vì sao kiểm thử TTL thường chập chờn?

Trong module **DATA_CACHING**, cache key, TTL, eviction, invalidation, chống cache stampede và cache phân tán giúp giảm độ trễ và tải nguồn mà vẫn bảo toàn độ mới và tính đúng. Khi thực hành Caffeine, Redis và Spring Cache, bài kiểm thử thường gặp là:

```java
cache.put("p:42", product);
Thread.sleep(1001);
assertNull(cache.getIfPresent("p:42"));
```

Đoạn này trông dễ hiểu: TTL 1 giây, chờ 1.001 ms rồi kiểm tra. Nhưng nó có nhiều hạn chế:

- **Chậm:** hàng trăm test TTL có thể kéo dài CI thêm nhiều phút.
- **Không quyết định:** thread có thể bị pause do GC, scheduler hoặc máy CI quá tải; `sleep` chỉ đặt thời gian chờ *ít nhất* theo điều kiện môi trường.
- **Khó kiểm tra ranh giới:** không thể chờ chính xác `999.999.999 ns` rồi `1.000.000.000 ns` một cách đáng tin.
- **Khó tái hiện race:** muốn loader kết thúc ngay sau hard deadline hoặc sau invalidation, chỉ `sleep` không kiểm soát thứ tự thread và I/O.
- **Sai nguồn thời gian:** thay `Clock` của ứng dụng không tự đẩy TTL bên Redis server.
- **Sai kết luận:** cache có thể vẫn giữ key trong cấu trúc nội bộ sau khi nó **không còn trả qua lookup**; kiểm tra số entry thay vì khả năng phục vụ cho kết quả khác.

Một test TTL tốt cần **điều khiển thời gian**, **điều khiển sự kiện** và **xác định invariant**.

## 2. TTL không chỉ có một ý nghĩa

Một value được cache có thể mang nhiều hạn:

| Mốc | Ý nghĩa | Thường nằm ở đâu? |
| --- | --- | --- |
| **Time-to-live sau ghi** | Entry không còn được trả khi đã đủ thời gian tính từ lần ghi | Caffeine `expireAfterWrite`; Redis `PX` |
| **Time-to-idle** | Entry hết hạn khi đã lâu không có truy cập tương ứng | Caffeine `expireAfterAccess` |
| **Soft refresh deadline** | Nên bắt đầu làm mới; có thể trả bản cũ trong khi refresh | Logic ứng dụng; `refreshAfterWrite` có semantics riêng |
| **Hard business deadline** | Từ mốc này không được trả dữ liệu cũ | Envelope và read coordinator |
| **Business validity** | Quote/license/policy hết hiệu lực theo nghiệp vụ | Nguồn có thẩm quyền |
| **Physical retention** | Dữ liệu có thể còn trong cache/storage trước khi bị dọn | Caffeine/Redis memory, backup theo policy |

Chỉ một TTL ở Redis không tự thực thi những chính sách trên. Một snapshot tồn tại trong Redis nhưng `sourceVersion` thấp, tenant sai, hoặc đã vượt `businessValidUntil` vẫn phải bị từ chối.

### Một cache value có đầy đủ metadata

```java
public record ProductSnapshot(
    String tenantId,
    long productId,
    long sourceVersion,
    String title,
    Instant loadedAt,
    Instant softRefreshAt,
    Instant hardExpiresAt,
    Instant businessValidUntil
) {}
```

Đây là **DTO bất biến** dùng cho ví dụ. Trong thực tế, có thể còn locale, currency, schema version hoặc permission scope; nên tính những yếu tố đó vào key/authorization.

## 3. Đặt bất biến tại ba điểm thời gian

Giả sử một snapshot có:

```text
loadedAt      = 2026-12-05T10:00:00Z
softRefreshAt = 2026-12-05T10:01:00Z
hardExpiresAt = 2026-12-05T10:05:00Z
validUntil    = 2026-12-05T10:04:00Z
```

Một hợp đồng có thể là:

- `now < softRefreshAt`: **FRESH**, được phép phục vụ ngay nếu version/quyền phù hợp.
- `softRefreshAt <= now < min(hardExpiresAt, businessValidUntil)`: **SOFT_STALE**, chỉ phục vụ nếu đường đọc cho phép, đồng thời refresh hoặc fallback theo policy.
- `now >= min(hardExpiresAt, businessValidUntil)`: **INVALID**, không phục vụ nữa.
- `sourceVersion < minimumSourceVersion`: **INVALID**, dù còn ở trước soft deadline.
- Resource bị thu hồi hoặc caller không có quyền: **INVALID**, bất kể TTL còn bao lâu.

**Ranh giới thường dùng là nửa mở**: hợp lệ khi `now.isBefore(deadline)`, không hợp lệ ngay tại `now.equals(deadline)`. Nếu domain chọn quy ước khác, phải viết rõ và test nhất quán.

| Thời điểm kiểm tra | Kỳ vọng |
| --- | --- |
| `10:00:59.999999999Z` | Còn trước soft deadline |
| `10:01:00Z` | Bắt đầu vùng soft-stale |
| `10:03:59.999999999Z` | Còn trước business validity |
| `10:04:00Z` | Hết business validity; không được trả |
| `10:05:00Z` | Quá hard deadline, chắc chắn không trả |

Test cần kiểm tra đúng mốc **bằng hạn** chứ không chỉ “sau hạn 1 giây”.

## 4. Hai trục thời gian: Clock và Ticker

**`java.time.Clock`** cung cấp thời điểm trên trục lịch thực, như `Instant.now(clock)`. Nó phù hợp để so thời hạn tuyệt đối `validUntil`, thời điểm nguồn sinh snapshot, hoặc tuổi dữ liệu được công bố.

**`Ticker` của Caffeine** cung cấp số **nanosecond trôi qua** theo một trục tương đối. Nó phù hợp để kiểm tra retention như `expireAfterWrite(Duration)` hay `expireAfterAccess(Duration)`.

| Tiêu chí | `java.time.Clock` | Caffeine `Ticker` |
| --- | --- | --- |
| API | `instant()`, `millis()`, timezone | `read()` trả `long` nanoseconds |
| Trục | Wall-clock, có thể đổi do NTP/chỉnh giờ | Elapsed time theo implementation |
| Thường dùng cho | `validUntil`, hard deadline tuyệt đối, sự kiện | TTL nội bộ Caffeine, time-to-idle |
| Cách giả lập | `Clock.fixed`, custom `Clock` | Inject `Ticker` tự tăng giá trị |
| Mức kiểm soát | Ứng dụng dùng Clock đã inject | Caffeine instance được dựng với ticker |
| Không điều khiển | Redis server TTL, Caffeine ticker mặc định | Redis TTL, thời gian `Instant.now()` của code khác |

**Không thay `Clock.systemUTC()` trong test rồi mong `Caffeine.expireAfterWrite` chạy theo.** Nếu Caffeine đang dùng ticker hệ thống, thời gian của nó vẫn trôi theo runtime thật.

### Tại sao không dùng wall-clock để đo elapsed TTL?

Giả sử một admin/NTP làm thời gian hệ thống nhảy lùi 30 giây. Nếu một TTL được tính bằng `Instant.now() - lastWrittenAt`, việc nhảy lùi có thể gia hạn value ngoài dự kiến. Ticker monotonic (theo nguồn thời gian nó sử dụng) thích hợp hơn cho elapsed duration. Ngược lại, một quote hết hạn tại thời điểm UTC tuyệt đối vẫn cần wall-clock/business time và chiến lược clock skew.

## 5. Thiết kế khả năng tiêm thời gian trước khi viết test

Để test không phụ thuộc môi trường, ứng dụng cần **chủ động nhận nguồn thời gian qua dependency injection**:

```mermaid
flowchart TD
    T[Test] --> MC[ManualClock]
    T --> MT[ManualTicker]
    T --> EX[Deterministic executor]
    MC --> P[Read policy: soft/hard/business deadline]
    MT --> C[Caffeine expiration]
    EX --> R[Refresh and async callbacks]
    P --> CO[Read coordinator]
    C --> CO
    R --> CO
    CO --> DB[Fake or controlled source]
```

Các trường hợp phải tách:

1. **TTL logic của ứng dụng:** inject `Clock`.
2. **Expiration của Caffeine:** inject `Ticker` khi dựng cache.
3. **Async refresh/retry:** inject `Executor` hoặc scheduler có khả năng điều khiển.
4. **TTL Redis thật:** không thể fast-forward chỉ bằng `Clock` trong JVM; cần integration test với Redis server/đường connection tương ứng.
5. **Transaction/invalidation:** dùng controllable event ordering hoặc transaction test phù hợp.

Một test chỉ điều khiển `Clock` nhưng refresh chạy trên thread pool thực và Redis hết hạn bằng server clock vẫn có thể chập chờn.

## 6. Viết ManualClock thread-safe cho unit test

```java
import java.time.Clock;
import java.time.Duration;
import java.time.Instant;
import java.time.ZoneId;
import java.time.ZoneOffset;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicReference;

public final class ManualClock extends Clock {
    private final AtomicReference<Instant> now;
    private final ZoneId zone;

    public ManualClock(Instant initial) {
        this(new AtomicReference<>(Objects.requireNonNull(initial)),
             ZoneOffset.UTC);
    }

    private ManualClock(AtomicReference<Instant> now, ZoneId zone) {
        this.now = now;
        this.zone = Objects.requireNonNull(zone);
    }

    @Override
    public ZoneId getZone() {
        return zone;
    }

    @Override
    public Clock withZone(ZoneId newZone) {
        return new ManualClock(now, newZone); // Chia sẻ state, đổi view.
    }

    @Override
    public Instant instant() {
        return now.get();
    }

    public void advance(Duration duration) {
        if (duration.isNegative()) {
            throw new IllegalArgumentException("No backward advance");
        }
        now.updateAndGet(t -> t.plus(duration));
    }

    public void set(Instant instant) {
        now.set(Objects.requireNonNull(instant));
    }
}
```

Code này dùng để **kiểm thử ứng dụng**, không phải thay thế đồng hồ hệ thống của tất cả thư viện. `AtomicReference` cho phép nhiều thread thấy các giá trị nhất quán; vẫn phải đồng bộ thứ tự sự kiện khi test concurrency.

Trong production, inject Clock thật qua một bean:

```java
@Configuration
class TimeConfiguration {
    @Bean
    Clock clock() {
        return Clock.systemUTC();
    }
}
```

Test có thể tạo `ManualClock` trực tiếp hoặc override đúng bean `Clock` trong Spring test context. Đừng rải `Instant.now()` không tham số khắp business code nếu cần test TTL có thể điều khiển.

## 7. Dùng Clock.fixed để test predicate không cần mutation

Nếu test chỉ có một thời điểm, `Clock.fixed` đủ và giảm mutable state:

```java
Instant instant = Instant.parse("2026-12-05T10:04:00Z");
Clock clock = Clock.fixed(instant, ZoneOffset.UTC);
assertEquals(instant, Instant.now(clock));
```

Lợi ích:

- Không có `sleep`.
- Không cần scheduler.
- Kết quả lặp lại như nhau khi máy CI bận hoặc không.
- Test có thể tạo từng `Clock.fixed` tại **just-before**, **at-boundary**, **just-after** để khẳng định logic.

Khi cần mô phỏng **cùng một coordinator** qua nhiều lần đọc/refresh, dùng `ManualClock` tiến lên từng bước.

## 8. Test hard deadline trong domain policy

```java
public final class ProductFreshness {
    private final Clock clock;

    public ProductFreshness(Clock clock) {
        this.clock = clock;
    }

    public boolean canServe(
            ProductSnapshot snapshot,
            String expectedTenant,
            long minVersion) {
        Instant now = clock.instant();
        return snapshot != null
            && snapshot.tenantId().equals(expectedTenant)
            && snapshot.sourceVersion() >= minVersion
            && now.isBefore(snapshot.hardExpiresAt())
            && now.isBefore(snapshot.businessValidUntil());
    }

    public boolean isFresh(ProductSnapshot snapshot) {
        return clock.instant().isBefore(snapshot.softRefreshAt());
    }
}
```

Một JUnit Jupiter test:

```java
@Test
void hardDeadlineIsExclusive() {
    Instant base = Instant.parse("2026-12-05T10:00:00Z");
    ManualClock clock = new ManualClock(base);
    ProductFreshness freshness = new ProductFreshness(clock);
    ProductSnapshot snap = new ProductSnapshot(
        "t9", 42L, 17L, "Bàn",
        base,
        base.plusSeconds(60),
        base.plusSeconds(300),
        base.plusSeconds(240)
    );

    clock.advance(Duration.ofSeconds(239));
    assertTrue(freshness.canServe(snap, "t9", 17L));

    clock.advance(Duration.ofSeconds(1));
    assertFalse(freshness.canServe(snap, "t9", 17L));
    // 10:04:00 = businessValidUntil, dù hard đến 10:05.
}
```

Nên test thêm:

- `minimumVersion=18` làm v17 bị từ chối từ đầu.
- Tenant `t10` không được dùng snapshot `t9`.
- `isFresh` chuyển từ true sang false đúng tại soft deadline.
- Khi `hardExpiresAt` sớm hơn `businessValidUntil`, hard deadline thắng.
- Giá trị `null`, timezone UTC và timestamp precision (ns/ms) nếu codec truncates.

**Lưu ý bảo mật:** hàm chỉ kiểm tra tenant ID và version, **không chứng minh caller có quyền hiện hành**; authorization thực tế cần một bước ngoài cache theo policy.

## 9. Clock điều khiển cho TTL tương đối không có Caffeine

Không phải TTL nào cũng thuộc thư viện. Một implementation cache-aside đơn giản có thể lưu `expiresAt`:

```java
public record CachedValue<T>(T value, Instant expiresAt) {
    public boolean isValid(Clock clock) {
        return clock.instant().isBefore(expiresAt);
    }
}

static <T> CachedValue<T> cacheFor(
        T value, Duration ttl, Clock clock) {
    if (ttl.isNegative() || ttl.isZero()) {
        throw new IllegalArgumentException("TTL must be positive");
    }
    return new CachedValue<>(value, clock.instant().plus(ttl));
}
```

Test:

```java
ManualClock clock =
    new ManualClock(Instant.parse("2026-12-05T00:00:00Z"));
CachedValue<String> value =
    cacheFor("hello", Duration.ofSeconds(10), clock);

clock.advance(Duration.ofNanos(9_999_999_999L));
assertTrue(value.isValid(clock));

clock.advance(Duration.ofNanos(1));
assertFalse(value.isValid(clock));
```

Đây là **logical TTL check**, không tự xóa entry khỏi Map/Redis. Nếu code đồng thời dùng Caffeine expireAfterWrite để loại entry vật lý, phải cấu hình và kiểm thử **cả hai nguồn thời gian** nếu chúng có vai trò khác nhau.

## 10. Viết ManualTicker cho Caffeine

Caffeine nhận `Ticker` qua builder `ticker(...)`. Một implementation tối giản:

```java
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;

public final class ManualTicker implements Ticker {
    private final AtomicLong nanos = new AtomicLong();

    @Override
    public long read() {
        return nanos.get();
    }

    public void advance(Duration delta) {
        if (delta.isNegative()) {
            throw new IllegalArgumentException("No backward advance");
        }
        nanos.updateAndGet(n ->
            Math.addExact(n, delta.toNanos()));
    }
}
```

- `Ticker.read()` trả elapsed nanoseconds dạng `long`, không phải Unix epoch milliseconds.
- `ManualTicker` của bài chỉ phù hợp với test phạm vi thời gian không overflow và `Duration.toNanos()` hợp lệ; production Caffeine dùng ticker thực.
- Không đi lùi ticker để mô phỏng đồng hồ hệ thống nhảy lùi; dùng `Clock` khác hoặc injection riêng cho kịch bản wall-clock skew.
- Dùng **một ticker instance** chung cho đúng cache được test, không tạo ticker mới trước mỗi lookup.

## 11. Test expireAfterWrite chính xác tại ranh giới

```java
@Test
void expiresExactlyAfterWriteTtl() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(5))
        .build();

    cache.put("p:42", "v17");

    ticker.advance(Duration.ofNanos(4_999_999_999L));
    assertEquals("v17", cache.getIfPresent("p:42"));

    ticker.advance(Duration.ofNanos(1));
    assertNull(cache.getIfPresent("p:42"));

    // cleanUp() chỉ cần khi test sự kiện maintenance/size/listener.
    cache.cleanUp();
}
```

Caffeine coi entry đã đủ elapsed lifetime là expired đối với lookup hợp lệ; không cần chờ background maintenance để test `getIfPresent` trả `null`. Tuy nhiên cleanup/eviction listener/`estimatedSize()` có semantics bảo trì riêng và có thể cần `cleanUp()` để test trạng thái **dọn vật lý**.

### Tránh assertion dựa trên số entry ngay sau khi ticker tăng

```java
ticker.advance(Duration.ofMinutes(10));
assertEquals(0, cache.estimatedSize()); // Có thể không ổn định trước maintenance.
```

Caffeine có thể dọn expired entries trong lúc thao tác hoặc background maintenance; `estimatedSize()` không nhất thiết phản ánh tức thời những entry đã không thể được đọc. Nếu cần xác minh removal listener, dùng `cleanUp()` và executor có thể kiểm soát, sau đó kiểm tra nguyên nhân removal theo API thực.

## 12. Test expireAfterAccess: mỗi lần đọc có thể gia hạn

TTL kiểu idle khác kiểu after-write:

```java
@Test
void accessExtendsIdleDeadline() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterAccess(Duration.ofSeconds(10))
        .build();
    cache.put("k", "value");

    ticker.advance(Duration.ofSeconds(9));
    assertEquals("value", cache.getIfPresent("k"));
    // Đọc thành công có thể gia hạn idle expiry theo semantics access.

    ticker.advance(Duration.ofSeconds(9));
    assertEquals("value", cache.getIfPresent("k"));

    ticker.advance(Duration.ofSeconds(10));
    assertNull(cache.getIfPresent("k"));
}
```

Nếu dùng `expireAfterAccess` để áp **hard business deadline**, cache nóng có thể được gia hạn mãi, vi phạm độ mới tối đa. Muốn không vượt hard TTL, cần **logical deadline bất biến** trong value và kiểm tra ở mỗi read, hoặc composition với after-write/hard constraint thích hợp.

### Phân biệt một thay đổi quan trọng

- `expireAfterWrite`: cập nhật `put` thường đặt lại write-age của entry.
- `expireAfterAccess`: truy cập hợp lệ tác động tới idle-age.
- `refreshAfterWrite`: **không phải expiration**; sau eligibility, Caffeine có thể tiếp tục trả value cũ trong khi refresh đang diễn ra.

Không suy “refreshAfterWrite=1 phút” nghĩa entry bị evict đúng 1 phút.


## 13. TTL vật lý và hạn phục vụ có thể khác nhau

Một Catalog API muốn:

- Bắt đầu refresh sau 1 phút.
- Cho phép stale tối đa 5 phút nếu nguồn lỗi.
- Không phục vụ sau business validity 4 phút.
- Caffeine chỉ giữ entry vật lý trong 7 phút để có candidate khi fallback.

Một ví dụ:

```java
ManualClock clock = new ManualClock(
    Instant.parse("2026-12-05T10:00:00Z"));
ManualTicker ticker = new ManualTicker();

Cache<Long, ProductSnapshot> local = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofMinutes(7))
    .build();
```

Điều kiện **có thể đọc** do `ProductFreshness.canServe` kiểm tra. Khi test tiến cả Clock và Ticker:

```text
T+2 phút: Caffeine còn entry; nghiệp vụ có thể trả soft-stale.
T+4 phút: Caffeine vẫn có entry; businessValidUntil chạm hạn => REJECT.
T+5 phút: hardExpiresAt cũng đã hết, vẫn REJECT.
T+7 phút: Caffeine expire vật lý.
```

Một test sai là chỉ dùng `cache.getIfPresent(...) != null` để quyết định value còn hợp lệ. Caffeine trả reference có thể vẫn khác null khi **ứng dụng phải từ chối** theo hạn nghiệp vụ.

### Đừng reset hạn nguồn khi đi qua nhiều tầng

Lần GET Redis tại 10:03 không làm `loadedAt=10:00` thành 10:03. Nếu tạo một DTO mới có `hardExpiresAt=now+5m` ở mỗi lần copy Redis → Caffeine, cùng dữ liệu cũ có thể sống mãi qua các chu kỳ L1 warm-up.

Hãy giữ `loadedAt/softRefreshAt/hardExpiresAt/businessValidUntil` là metadata được mang theo snapshot, không tái tính bằng thời điểm cache hit.

## 14. Kịch bản stale-while-revalidate cần thêm một executor điều khiển được

SWR có ít nhất hai đường:

```mermaid
sequenceDiagram
    participant R as Reader
    participant C as Caffeine
    participant X as Refresh executor
    participant O as Origin
    R->>C: Read after softRefreshAt
    C-->>R: Trả snapshot cũ hợp lệ
    C->>X: Schedule refresh once/key
    X->>O: Load source
    O-->>X: Snapshot phiên bản mới
    X->>C: Guarded put nếu còn hợp lệ
    R->>C: Read tiếp theo
    C-->>R: Snapshot mới
```

`ManualTicker` hoặc `ManualClock` chỉ điều khiển **khi nào refresh được phép xảy ra**, không tự điều khiển việc task async **đã chạy xong chưa**.

Nếu test vừa tăng ticker rồi lập tức assert value mới mà không đồng bộ completion, CI có thể thất bại ngẫu nhiên.

### Deterministic executor cho test nhỏ

```java
import java.util.ArrayDeque;
import java.util.Queue;
import java.util.concurrent.Executor;

final class ManualExecutor implements Executor {
    private final Queue<Runnable> tasks = new ArrayDeque<>();

    @Override
    public void execute(Runnable task) {
        tasks.add(task);
    }

    int pendingTasks() {
        return tasks.size();
    }

    void runNext() {
        Runnable task = tasks.remove();
        task.run();
    }

    void runAll() {
        while (!tasks.isEmpty()) {
            runNext();
        }
    }
}
```

Implementation này **chỉ dùng trong test chạy single-thread**. Nếu nguồn đồng thời chạy thực sự trên nhiều threads, hãy dùng một thread-safe queue hoặc test scheduler tương thích; không dùng `ArrayDeque` không đồng bộ rồi giả an toàn cho concurrency test.

Một abstraction refresh đơn giản:

```java
public interface RefreshScheduler {
    void refresh(String key);
}
```

Test setup có thể inject `ManualExecutor`, assert trước `runAll()` bản cũ vẫn được phục vụ, sau khi `runAll()` mới kiểm tra version mới.

### Không bắt buộc Caffeine làm mọi phần SWR

`refreshAfterWrite` của Caffeine có semantics riêng với `LoadingCache/AsyncLoadingCache`; nếu policy có `softRefreshAt` và `hardExpiresAt` theo source, một read coordinator riêng có thể dễ test hơn. Khi dùng Caffeine native refresh, cần xây fixture với `CacheLoader.reload(...)` và executor xác định để hiểu lúc nào old value được dùng và lúc nào reload hoàn tất.

## 15. Kịch bản test SWR với thứ tự sự kiện tường minh

Giả sử version 17 ở cache:

```text
Setup:
  clock=10:00:00, ticker=0
  soft=10:01, hard=10:05
  source.latestVersion=18
  manualExecutor.pending=0

T0: read
  expected v17 fresh
  expected refresh calls=0

Advance clock/ticker to 10:01:00.
T1: read
  expected v17 soft-stale nếu policy cho phép
  expected refresh tasks pending=1

T2: đọc thêm 100 lần cùng key (không chạy executor)
  expected v17, pending vẫn=1 nếu có single-flight
  expected source calls chưa tăng

T3: run refresh task
  expected source load v18 đúng 1 lần
  expected version guard chấp nhận v18

T4: read
  expected v18 fresh
  expected metadata loadedAt/hard deadline của v18 chính xác
```

Các assertion làm rõ **vòng đời**. Không dùng `Thread.sleep(100)` để “đợi task” nếu đã có manual executor; dùng `runNext/runAll` hoặc Future/CountDownLatch có timeout nếu phải test đồng thời thật.

### Một rủi ro phải test thêm

Nếu refresher lấy v18 nhưng bị giữ trước `cache.put`, writer khác đã commit v19 và invalidate, refresher v18 **không được ghi lùi v19**. Kiểm soát đồng hồ **chưa đủ**; cần điều khiển thứ tự event và version/CAS guard.

## 16. Stale-if-error: tăng đồng hồ ngay trong lúc chờ lỗi

Với SIE, snapshot có thể hợp lệ **trước khi gọi nguồn** nhưng hết hạn **trong thời gian timeout**.

```text
10:04:59.900  Reader có v17, hard=10:05:00.
10:04:59.910  Reader thử load nguồn.
10:05:00.010  Source trả timeout.
10:05:00.011  Nếu chỉ check TTL trước khi thử nguồn:
              sẽ sai khi fallback v17.
10:05:00.011  Đúng: check Clock lần nữa => REJECT.
```

Test không cần chờ 100 ms thật. Một fake source có thể tăng `ManualClock` trong method:

```java
final class TimeoutAfterDeadlineSource {
    private final ManualClock clock;

    TimeoutAfterDeadlineSource(ManualClock clock) {
        this.clock = clock;
    }

    ProductSnapshot load(long productId) {
        clock.advance(Duration.ofMillis(200));
        throw new TransientSourceException("Simulated timeout");
    }
}
```

Read coordinator nên:

1. Kiểm tra candidate và chính sách trước khi gọi nguồn.
2. Thử nguồn với deadline/bulkhead hữu hạn.
3. Chỉ catch các lỗi transient đã xác định.
4. **Lấy lại `clock.instant()` sau khi nguồn lỗi.**
5. Chỉ serve stale khi `now < min(hardExpiresAt, businessValidUntil)`, version/quyền vẫn hợp lệ.
6. Nếu hết hạn, fail/defer; không tự gia hạn TTL của bản cũ.

Đừng catch mọi exception rồi trả stale: source trả `NOT_FOUND` có thẩm quyền hoặc `FORBIDDEN` phải được xử lý như tín hiệu nghiệp vụ, không là một transient timeout.

## 17. Kiểm thử Spring Cache với Caffeine có ticker giả

Một integration test dùng Spring Cache abstraction cần kiểm tra đường gọi **qua Spring proxy**. Ý tưởng cấu hình test:

```java
@TestConfiguration
@EnableCaching
class CacheTestConfiguration {
    @Bean
    ManualTicker manualTicker() {
        return new ManualTicker();
    }

    @Bean
    CaffeineCacheManager caffeineCacheManager(ManualTicker ticker) {
        CaffeineCacheManager manager = new CaffeineCacheManager(
            "catalog");
        manager.setCaffeine(Caffeine.newBuilder()
            .ticker(ticker)
            .expireAfterWrite(Duration.ofSeconds(5))
            .recordStats());
        return manager;
    }
}
```

Service:

```java
@Service
class CatalogLookup {
    private final CatalogRepository source;

    CatalogLookup(CatalogRepository source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "catalog",
               key = "#tenantId + ':' + #productId")
    public ProductView get(String tenantId, long productId) {
        return source.load(tenantId, productId);
    }
}
```

Kịch bản JUnit với Spring bean `catalogLookup` được lấy từ context và mock/spy `source`:

```java
@Test
void cacheableUsesConfiguredTicker() {
    ProductView first = catalogLookup.get("t9", 42L);
    ProductView second = catalogLookup.get("t9", 42L);
    verify(source, times(1)).load("t9", 42L);

    ticker.advance(Duration.ofSeconds(5));

    ProductView afterTtl = catalogLookup.get("t9", 42L);
    verify(source, times(2)).load("t9", 42L);
}
```

Các đoạn là **mẫu cần ghép với @SpringBootTest/@Import hoặc test slice đúng phiên bản Spring**, imports/fields và test fixture tự định nghĩa. Điểm quan trọng là cache manager **của test context thật sự dùng `ManualTicker`**; đừng tạo một Caffeine cache thử riêng nhưng service lại dùng RedisCacheManager ngoài cấu hình test.

### Các bẫy Spring AOP

- `this.get(...)` (self-invocation) ở proxy mode thông thường có thể bỏ qua `@Cacheable`; test gọi trực tiếp `this` không xác minh cache production.
- `@Cacheable(sync = true)` phụ thuộc khả năng `Cache` implementation để đồng bộ load per key; không tạo một distributed lock toàn cụm.
- Nếu có nhiều `CacheManager` beans, phải chọn đúng bean được service sử dụng và không để test ngẫu nhiên chọn primary khác.
- Với `@Transactional` và `@CacheEvict`, advice order/post-commit semantics cần test riêng; fake ticker không làm Redis và DB commit cùng lúc.
- `@Cacheable` hit có thể bỏ qua method body: authorization bắt buộc không được chỉ đặt trong body đó.

## 18. Redis TTL do Redis server quản lý, không phải Java Clock

Redis hỗ trợ `SET key value EX seconds`, `PX milliseconds`, `EXPIRE`, `PEXPIRE` và đọc TTL bằng `TTL`/`PTTL` (tùy lệnh và version).

Ví dụ minh họa trong Redis test namespace:

```redis
SET test:ttl:42 "v17" PX 5000
PTTL test:ttl:42
```

Hành vi `PTTL`:

| Kết quả | Ý nghĩa |
| --- | --- |
| Số dương | Thời gian còn lại tính bằng milliseconds, tại thời điểm server trả |
| `-1` | Key tồn tại nhưng không có expiration |
| `-2` | Key không tồn tại (đã hết hạn hoặc chưa từng có) |
| `0` | Có thể sát thời điểm hết hạn; không nên assert chính xác mốc milli ở kiểm thử end-to-end |

**`ManualClock.advance(5s)` trong ứng dụng không làm Redis key có PX 5000 hết hạn.** Redis dùng thời gian và cơ chế expiration trên server; TTL thực có thể phụ thuộc đồng hồ server, scheduling, network latency và replication/failover.

### Unit test Redis protocol khác integration test thời gian thực

- **Unit test:** fake `RedisCachePort` trả các trạng thái expected, dùng `ManualClock` để test business hard deadline; không cần Redis thật.
- **Integration test Redis:** khởi chạy Redis test server/container phù hợp version, dùng TTL ngắn nhưng đủ headroom; đo `PTTL` trong khoảng dung sai và xác minh trạng thái, không đặt `sleep(5001)` trong hàng trăm unit tests.
- **Race/failover test:** fault injection và quan sát lại sourceVersion/guard; không dùng `Thread.sleep` làm cơ chế duy nhất để lập lịch sự kiện.

Nếu một test yêu cầu Redis key thật hết hạn hoàn toàn, có thể phải chờ bằng **bounded polling theo thời gian server**, chấp nhận đây là integration test phụ thuộc thời gian thật. Không gọi test đó là deterministic virtual-time test.

## 19. Viết assertion PTTL đúng với dung sai

Một test kết nối Redis thật có thể:

1. `SET test:ttl:42 v17 PX 5000`.
2. Gọi `PTTL test:ttl:42` ngay sau khi SET trả về.
3. Assert `0 < remainingMillis <= 5000` trong môi trường test không bị trì hoãn quá lâu; tăng TTL hoặc không assert lower bound nếu đường mạng/CI có thể chậm quá 5 giây.
4. Xác minh key namespace/credential phù hợp; không dùng production.
5. Với TTL đã quá, assert `GET == null` hoặc `PTTL == -2` bằng bounded polling.

**Không assert `PTTL == 5000`:** giữa SET và PTTL luôn có thời gian trôi qua, ngay cả khi hai lệnh đi trong cùng process. Đo/ước lượng khoảng thời gian hai đầu nếu cần giới hạn chính xác.

### Kiểm tra semantics khi update value

Redis có các khác biệt quan trọng cần test theo operation dùng thực:

- `SET key value` thông thường có thể **xóa thời hạn cũ** nếu không kèm lựa chọn giữ TTL.
- `SET ... KEEPTTL` giữ thời hạn theo lệnh/server version hỗ trợ.
- `EXPIRE/PEXPIRE` đặt lại thời hạn khi được gọi.
- `PERSIST` bỏ expiration.
- Thao tác update phụ thuộc phiên bản/lệnh có thể giữ hoặc xóa TTL theo semantics Redis; không suy tất cả mutation đều reset TTL.
- `PTTL -1` là **cờ cảnh báo** nếu key đáng lẽ phải hết hạn; metric/test phải phát hiện.

Thực hành Spring Data Redis nên xác minh TTL sau `put` và `putIfAbsent` theo đúng RedisCacheManager/RedisCacheWriter implementation đã triển khai, không chỉ giả định từ annotation.

## 20. Nhiều tầng Caffeine + Redis: không được tạo lại hạn dùng

Tình huống:

```text
Source snapshot:
  loadedAt 10:00
  hardExpiresAt 10:05

Redis L2:
  GET vào 10:04; snapshot đã 4 phút tuổi.

Caffeine L1:
  Nếu gọi put với expireAfterWrite=5 phút,
  key vật lý có thể còn đến 10:09.

Ứng dụng:
  PHẢI từ chối ngay 10:05 dựa trên snapshot.hardExpiresAt.
```

Test nên điều khiển hai thứ độc lập:

- `ManualClock` tới 10:05 để kiểm tra domain eligibility.
- `ManualTicker` tới 1 phút để kiểm tra L1 retention từ lúc copy Redis.

Nếu L1 vẫn còn value vật lý nhưng policy đã từ chối, đó có thể là **đúng**. Không sửa test bằng cách reset `hardExpiresAt` theo L1 put.

### Nếu muốn TTL vật lý bằng thời gian còn lại

Có thể tính `remaining = max(0, hardExpiresAt - now)` để chọn physical retention khi put, dùng variable expiration/expiry per entry nếu cache implementation phù hợp. Nhưng:

- Với Caffeine `expireAfterWrite` cố định, một cache shared không tự có per-key expiry time.
- Khi clock/ticker khác nguồn, phải xác định precision và drift.
- Logic expiration tại `get` vẫn phải enforce business deadline nếu correctness quan trọng.
- Redis `PEXPIRE` theo TTL còn lại không thay thế server-side authoritative clock cho quote có hiệu lực tuyệt đối.
- Nếu `remaining<=0`, không nên put/serve value.

Unit test cần cả case value được nạp lúc mới và value được nạp từ L2 khi gần hết hạn.

## 21. Negative caching phải được kiểm thử riêng

Một negative entry như `NOT_FOUND` có thể có TTL ngắn hơn positive value:

```text
Positive product TTL = 5 phút
Negative NOT_FOUND TTL = 10 giây
```

Một test deterministic:

```text
T=0    GET unknown id → source NOT_FOUND, lưu negative.
T=9s   GET same id → negative cache hit (nếu policy cho phép).
T=10s  Negative TTL hết; source được hỏi lại.
T=11s  Nguồn có thể trả FOUND nếu item vừa được tạo.
```

**Không dùng một positive cache value cũ để phủ nhận `NOT_FOUND` có thẩm quyền.** Test phải thể hiện rõ source result type (`Found/NotFound/TransientFailure`), chứ không bắt mọi exception rồi fallback stale. Với permission denial/revoke, không đơn giản dùng negative TTL thay thế kiểm tra quyền cần cập nhật ngay.

Nếu negative entry không có payload positive, metric byte hit ratio nên tách population negative, không gán arbitrary value size để làm đẹp ratio.

## 22. TTL jitter cần random có thể kiểm soát

TTL jitter giúp tránh hàng nghìn hot keys cùng hết hạn:

```text
Base TTL = 60 giây
Jitter ngẫu nhiên = 0..10 giây
Effective TTL = 60..70 giây
```

Nếu test dùng `ThreadLocalRandom` trực tiếp, không thể đoán chính xác hạn của entry. Tách nguồn random thành interface/supplier được inject:

```java
public interface JitterSeconds {
    long next();
}

public final class TtlJitter {
    private final JitterSeconds jitter;

    public TtlJitter(JitterSeconds jitter) {
        this.jitter = jitter;
    }

    public Duration compute() {
        long addition = jitter.next();
        if (addition < 0 || addition > 10) {
            throw new IllegalArgumentException("invalid jitter");
        }
        return Duration.ofSeconds(60 + addition);
    }
}
```

Trong test:

```java
TtlJitter ttl = new TtlJitter(() -> 7L);
assertEquals(Duration.ofSeconds(67), ttl.compute());
```

**Caveat thiết kế:** nếu domain hard deadline là 60 giây, không được cộng jitter khiến một value được phục vụ sau 60 giây. Khi hard cap cố định, nên dùng jitter làm **refresh mềm sớm hơn** hoặc chọn TTL không vượt hard cap, không tạo thời hạn ngoài phạm vi được phép.


## 23. Kiểm thử stale refill: TTL còn đúng vẫn có thể sai phiên bản

Kiểm thử TTL không đủ để chống một reader bắt đầu nạp dữ liệu cũ trước khi writer commit, nhưng ghi cache **sau khi writer đã invalidate**:

```mermaid
sequenceDiagram
    participant R as Reader cũ
    participant DB as Source
    participant W as Writer
    participant C as Cache / Version gate
    R->>C: GET key MISS
    C-->>R: MISS
    R->>DB: Load snapshot v17
    DB-->>R: v17
    Note over R: Pause trước PUT
    W->>DB: COMMIT v18
    W->>C: Advance floor v18 và invalidate
    R->>C: Thử PUT v17 muộn
    C-->>R: REJECT, candidate thấp hơn floor
```

Nếu writer chỉ `DEL key`, sau DEL loader cũ vẫn có thể `SET v17` vào key rỗng. Cần **version floor/tombstone** sống độc lập payload hoặc generation phù hợp. Một đồng hồ điều khiển được giúp chọn thời điểm, nhưng **thứ tự commit/put** phải được điều khiển riêng.

### Local model cho một key trong một JVM

```java
public record CacheState(
    long minimumVersion,
    ProductSnapshot value
) {}

public final class LocalVersionGate {
    private final AtomicReference<CacheState> state =
        new AtomicReference<>(new CacheState(0L, null));

    public void onCommit(long version) {
        state.updateAndGet(old -> {
            long floor = Math.max(old.minimumVersion(), version);
            ProductSnapshot kept = old.value();
            if (kept != null && kept.sourceVersion() < floor) {
                kept = null;
            }
            return new CacheState(floor, kept);
        });
    }

    public boolean tryStore(ProductSnapshot candidate) {
        CacheState after = state.updateAndGet(old -> {
            if (candidate.sourceVersion() < old.minimumVersion()) {
                return old;
            }
            if (old.value() != null
                    && old.value().sourceVersion()
                      > candidate.sourceVersion()) {
                return old;
            }
            return new CacheState(old.minimumVersion(), candidate);
        });
        return after.value() == candidate;
    }

    public CacheState snapshot() {
        return state.get();
    }
}
```

Đây là mẫu **một key trong một process**, với `AtomicReference` từ `java.util.concurrent.atomic`. Trong Redis multi-instance, phải thực hiện guard nguyên tử tại sink hoặc protocol tương đương; local atomic check không ngăn một JVM khác ghi v17. Với Redis Cluster, multi-key Lua/CAS cần hash-slot hợp lệ và phải xét replication/failover của version floor.

Test deterministic:

```java
@Test
void staleLoaderCannotRefillAfterCommit() {
    LocalVersionGate gate = new LocalVersionGate();
    Instant t0 = Instant.parse("2026-12-05T10:00:00Z");
    ProductSnapshot stale = new ProductSnapshot(
        "t9", 42L, 17L, "Bàn v17",
        t0, t0.plusSeconds(60),
        t0.plusSeconds(300), t0.plusSeconds(300));

    // Reader đã có candidate v17 nhưng chưa put.
    gate.onCommit(18L);
    assertFalse(gate.tryStore(stale));
    assertEquals(18L, gate.snapshot().minimumVersion());
    assertNull(gate.snapshot().value());

    // Event cũ tới sau không hạ mốc.
    gate.onCommit(17L);
    assertEquals(18L, gate.snapshot().minimumVersion());
}
```

`after.value() == candidate` trong mô hình chỉ phân biệt đúng một object được thử lưu; production cần định nghĩa outcome bằng version/payload hoặc CAS result, không dùng reference identity làm bằng chứng bất biến.

## 24. Dùng latch để sắp thứ tự thread, không dùng sleep

Khi cần nhiều thread thật, có thể kết hợp `CountDownLatch` và `Future`:

```java
CountDownLatch sourceRead = new CountDownLatch(1);
CountDownLatch allowPut = new CountDownLatch(1);

Future<?> reader = pool.submit(() -> {
    ProductSnapshot candidate = source.load("p:42");
    sourceRead.countDown();
    if (!allowPut.await(2, TimeUnit.SECONDS)) {
        throw new AssertionError("Timed out at test barrier");
    }
    versionGate.tryStore(candidate);
    return null;
});

assertTrue(sourceRead.await(2, TimeUnit.SECONDS));
writer.commitAndAdvanceFloor(18L);
allowPut.countDown();
reader.get(2, TimeUnit.SECONDS);
assertFalse(cacheMayServeVersion(17L));
```

`pool`, `source`, `writer`, `versionGate` và `cacheMayServeVersion` là fixture cần triển khai. **Các timeout 2 giây chỉ là chốt chống treo test**, không mô phỏng TTL hay thay đổi business clock. Barrier giúp bảo đảm một thứ tự sự kiện có thể tái hiện thay vì hi vọng `sleep(100)` sẽ rơi đúng thời điểm.

Với 100 requests đồng thời một hot key, dùng barrier ở trước load và đếm số `originLoadCount` thực. Một cache có single-flight có thể ghi nhiều lookup misses nhưng chỉ gọi nguồn một lần theo key/JVM; `@Cacheable(sync=true)` không tự tạo single-flight toàn Redis cluster.

## 25. Retry/backoff cần một scheduler ảo, không chỉ Clock

Giả sử nguồn tạm lỗi và retry sau 100, 200, 400 ms. Nếu test `Thread.sleep(700)`, CI chậm và không biết lần retry bắt đầu chính xác lúc nào.

Thiết kế scheduler có thể inject:

```java
public interface TaskSchedulerPort {
    void schedule(Duration delay, Runnable action);
}
```

Trong production, adapter dùng `ScheduledExecutorService` hoặc reactive scheduler. Test dùng fake scheduler lưu tasks với `dueNanos`, advance virtual time rồi chạy đúng tasks đến hạn.

```text
T=0 ms    Load đầu fail, schedule retry +100ms.
T=99 ms   Chưa có retry.
T=100 ms  Retry 1 fail, schedule retry +200ms.
T=299 ms  Chưa có retry 2.
T=300 ms  Retry 2 thành công.
T>300 ms  Không còn retry đang chạy.
```

Một `ManualClock` không tự khiến `ScheduledExecutorService` thực thi delayed tasks. Khi dùng Reactor, công cụ virtual time của Reactor Test cần pipeline gắn scheduler mà virtual time có thể kiểm soát; không giả mọi thư viện dùng cùng clock.

Test cần assert cả **retry budget**, **overall request deadline**, **source bulkhead** và **hard TTL check lại sau timeout**. Không được để retry kéo dài đến lúc snapshot stale hết hiệu lực rồi vẫn trả snapshot ấy.

## 26. Lệch đồng hồ, nhảy giờ và đổi đơn vị

Đồng hồ điều khiển được còn giúp test các tình huống thời gian bất thường:

| Tình huống | Rủi ro | Kiểm thử |
| --- | --- | --- |
| JVM wall-clock nhảy lùi | TTL tính bằng `Instant.now-lastWritten` bị kéo dài | Elapsed TTL dùng monotonic Ticker |
| JVM wall-clock nhảy tới | Business validity bị coi là hết sớm | Test policy drift/clock synchronization |
| A nhanh hơn B 2s | Hai JVM quyết định stale khác nhau | Định nghĩa drift budget; route authority khi cần |
| Timestamp nanoseconds → Redis milliseconds | Làm tròn lên có thể gia hạn quá hard limit | Test boundary và rounding bảo thủ |
| UTC ↔ local timezone/DST | So sai `validUntil` | Lưu/so `Instant` ở boundary |
| Replica failover lùi version | Clock đúng nhưng sourceVersion cũ | Test version guard và reconciliation |

### Chuyển Duration sang Redis PX

`Duration.toMillis()` bỏ phần lẻ dưới millisecond. Nếu còn `500_000 ns` trước hard deadline, chuyển thành `0 ms`: phải quyết định **không put/serve hoặc expire ngay**, không tự làm tròn lên 1ms rồi kéo dài khỏi hard deadline.

Test các trường hợp `1 ns`, `999.999 ns`, `1 ms`, `999 ms`, `1 s`, zero, negative và overflow. `Ticker.read()` là elapsed nanoseconds, **không phải Unix epoch milliseconds**.

Nếu deadline có ý nghĩa pháp lý, thanh toán hoặc phân quyền, một JVM clock không tự trở thành nguồn quyết định giao dịch; source owner phải xác nhận theo hợp đồng.

## 27. Test pyramid: từng tầng kiểm tra một bảo đảm

| Mức | Nguồn thời gian | Điều kiểm chứng |
| --- | --- | --- |
| Unit business | `Clock.fixed/ManualClock` | soft/hard/validUntil/minVersion và tenant |
| Unit Caffeine | `ManualTicker` | expireAfterWrite/Access, physical expiry |
| Component Spring | Test context + fake ticker | `@Cacheable` qua proxy và đúng cache manager |
| Component refresh | ManualExecutor/virtual scheduler | SWR/SIE, backoff và coalescing |
| Integration Redis | Redis server clock thật | SET PX, PTTL, -1/-2, overwrite TTL |
| Integration DB/events | Controlled commit/barriers | Post-commit invalidation, stale refill |
| Chaos/soak | Fault injection và clocks thực | Failover, long outage, degraded SLO |

**Không dùng Redis integration test để assert ranh giới 1 nanosecond.** Dùng fake time unit test cho điều kiện chính xác; dùng Redis integration để xác minh giao thức thực và khoảng TTL hợp lý.

### Những điều kiện Spring test phải thỏa

- Bean `Clock` dùng đúng fake instance được test điều khiển.
- `CaffeineCacheManager` thực sự gắn `ManualTicker`.
- Test gọi service qua Spring proxy, không self-invocation bypass `@Cacheable`.
- Cache instance và ticker không dùng chung không reset giữa các tests chạy song song.
- Redis test namespace tách hoàn toàn production; không tùy ý thay đổi clock của Redis thật.
- Test `@TransactionalEventListener(AFTER_COMMIT)` có transaction **commit thật**; test tự rollback có thể làm callback không chạy.
- Nếu cần kiểm tra maintenance listener của Caffeine, gọi `cleanUp()` và kiểm soát executor/callback thay vì suy từ `estimatedSize()`.

## 28. Ma trận kịch bản kiểm thử TTL bắt buộc

| Case | Sự kiện | Điều kiện PASS |
| --- | --- | --- |
| Fresh just before soft | `softAt - 1ns` | Không refresh không cần thiết |
| Exactly soft | `softAt` | Chuyển sang soft-stale/refresh eligibility |
| Before hard | `hardAt - 1ns` | Có thể serve nếu domain cho phép |
| Exactly hard | `hardAt` | Không serve |
| Exactly business validity | `validUntil` | Không serve dù physical TTL còn |
| ExpireAfterWrite | `ticker = TTL` | `getIfPresent` không trả value |
| ExpireAfterAccess | Read ở `TTL-1` | Gia hạn idle TTL, không gia hạn business deadline |
| Refresh pending | Async task chưa chạy | Vẫn đúng old/new behavior |
| Refresh fails | Source transient timeout | SIE chỉ nếu còn eligible stale |
| Timeout crosses hard | Lỗi xảy ra sau hard | Recheck TTL trước khi fallback |
| NOT_FOUND | Source xóa resource | Không phục hồi cached positive |
| Version floor | Candidate v17, required v18 | Không trả v17 |
| Cross tenant | t9 value, t10 request | Không rò data |
| Stale refill | Writer v18, loader v17 PUT muộn | Guard từ chối |
| Event đảo thứ tự | Event v19 rồi v18 | Floor không giảm |
| Redis rehydration | L2 v17 gần hard | L1 không reset hạn nguồn |
| Redis PTTL -1 | Key đáng lẽ có expiration | Phát hiện cấu hình/update làm mất TTL |
| Redis PTTL -2 | Key không tồn tại | Không coi là value size=0 |
| Negative TTL | NOT_FOUND rồi resource được tạo | Sau hạn đọc lại nguồn |
| Clock drift | Hai JVM lệch thời gian | Behavior phù hợp drift policy |
| Jitter injected | Random fake 7s | Effective TTL theo cấu hình |
| Stampede | 100 concurrent misses | Source loads bounded |
| Long outage | Nguồn down qua hard deadline | Stale serve kết thúc |
| Cache recovery | Nguồn mới v18 | Không giữ v17 vô hạn |
| Capacity eviction | Value bị đuổi trước TTL | Miss được phân loại eviction |

Không chỉ assert `cache.estimatedSize()==0` hay “test HTTP 200”: cần assert **value/version trả về**, số lần gọi nguồn, thời gian hạn, đúng tenant/quyền và bất biến nghiệp vụ.

## 29. Observability: TTL test nên bảo vệ metric vận hành

| Metric | Mục đích |
| --- | --- |
| `cache_valid_hit_total` | Lookup đúng freshness/tenant/version |
| `cache_physical_expired_total` | Lượt lookup phát hiện hết TTL vật lý |
| `cache_soft_stale_served_total` | SWR phục vụ stale |
| `cache_stale_if_error_served_total` | SIE được dùng vì lỗi nguồn |
| `cache_hard_deadline_rejected_total` | Bản quá hard bị từ chối |
| `cache_business_expired_rejected_total` | `validUntil` kết thúc trước physical TTL |
| `cache_version_rejected_total` | Under minimumSourceVersion |
| `cache_loader_started_total` | Số lần load nguồn thật |
| `cache_loader_coalesced_total` | Số refresh trùng được gộp |
| `cache_refresh_failure_total` | Sự cố background reload |
| `cache_stale_refill_rejected_total` | Loader cũ bị chặn sau commit |
| `redis_pttl_no_expiry_total` | Key thiếu TTL ngoài ý định |
| `source_qps` / `source_latency_p99` | TTL/load ảnh hưởng nguồn thế nào |
| `api_p95_p99_latency` | Người dùng có hưởng lợi không |

Tên metric là **đề xuất**, không phải tất cả tên đã có sẵn trong Caffeine/Micrometer/Redis. Eviction listener có thể chạy sau thời điểm logical expiry vì maintenance, nên không dùng listener-count làm oracle cho khả năng phục vụ ở đúng nano giây boundary.

Tránh raw key, tenant/customer ID, token trong metric labels không giới hạn; dùng namespace, tier, reason và endpoint class đã kiểm soát cardinality.


## 30. Bài tập thực hành: TTL ba tầng và một lần ghi lùi

Một hệ thống Catalog triển khai **8 Spring Boot instances**, Caffeine L1 mỗi JVM, Redis L2 dùng chung và PostgreSQL làm nguồn chuẩn. Tất cả Product snapshots có `sourceVersion` và metadata do Catalog owner định nghĩa.

```text
T0 = 2026-12-05T10:00:00Z

Product 42 của tenant t9:
  sourceVersion      = 17
  loadedAt           = T0
  softRefreshAt      = T0 + 60s
  hardExpiresAt      = T0 + 300s
  businessValidUntil = T0 + 240s

Caffeine L1:
  expireAfterWrite = 7 phút kể từ lúc put

Redis L2:
  SET ... PX 420000 (7 phút vật lý)

Public catalog:
  Có thể dùng soft-stale/SIE nếu đúng quyền và trước deadline.

Checkout:
  Không dùng cached stock/price hint để quyết định giao dịch.
```

**Timeline:**

1. `T+59.999s`: request đọc Product 42.
2. `T+60.000s`: 100 request đồng thời đọc key, nguồn vẫn khỏe.
3. `T+120s`: nguồn timeout; Caffeine A còn snapshot v17.
4. `T+239.999s`: Redis trả v17 cho JVM B vừa restart.
5. `T+240.000s`: business validity hết hiệu lực.
6. `T+241s`: nguồn tiếp tục lỗi.
7. `T+250s`: writer commit Product v18, event invalidation tới cache.
8. Một loader đã đọc v17 trước commit nhưng bị pause rồi mới thử PUT.
9. `T+300s`: hard deadline của v17 kết thúc.
10. `T+420s`: retention 7 phút của một entry được put đúng T0 có thể hết.
11. Một request đòi `minimumSourceVersion=18` nhưng Redis replica còn v17.
12. Redis failover xảy ra khi version marker chưa chắc đã replicate.

**Yêu cầu thực hành:**

1. Viết `ProductFreshness.canServe` theo tenant, sourceVersion, hard deadline, business validity.
2. Dùng `ManualClock` assert tại `T+239.999s` còn hợp lệ và `T+240.000s` phải từ chối.
3. Dùng `ManualTicker` xác nhận `expireAfterWrite` ở đúng 7 phút kể từ `put`; không `sleep(420000)`.
4. Giải thích vì sao B nạp L2 v17 vào L1 tại `T+239.999s` **không được đặt lại** `hardExpiresAt`.
5. Với 100 requests lúc soft deadline, dùng executor/latch để chứng minh refresh per-key được coalesced/bounded.
6. Giữ refresh task chưa chạy, kiểm tra response trước và sau khi task chạy.
7. Khi source timeout ở `T+241s`, SIE phải làm gì với cached v17?
8. Tạo test writer commit v18 sau khi reader đã load v17; làm sao version floor/generation chặn v17 PUT muộn?
9. Gửi event v18 trước v17; floor có được giảm không?
10. Test `PTTL` trên Redis thật: vì sao Java `ManualClock.advance` không thay đổi PX?
11. Test Redis `SET` không kèm TTL trên một key đã có PX: assert gì với `PTTL=-1`?
12. Nếu app B chậm hơn A 3 giây, bất biến nào bị đe dọa, khi nào phải hỏi source?
13. Viết Spring component test gọi bean `@Cacheable` qua proxy và sử dụng `ManualTicker` của `CaffeineCacheManager`.
14. Test negative cache TTL 10 giây khi một item mới được publish.
15. Phân biệt vì sao Catalog GET có thể serve stale nhưng Checkout không xác nhận mua dựa vào bản tồn kho cached.
16. Đề xuất test CI nào là unit với fake time, test nào là integration với Redis clock thật.
17. Đề xuất dashboard gồm valid hit, hard rejects, source load count, Redis TTL anomalies và API p99.

### Đáp án đối chiếu

| Tình huống | Kỳ vọng |
| --- | --- |
| `T+59.999s` | Vẫn fresh nếu version/tenant/quyền hợp lệ |
| `T+60.000s` | Đến soft deadline; có thể SWR và coalesced refresh |
| `T+239.999s` | Chưa qua business validity; Catalog có thể dùng stale hợp lệ |
| `T+240.000s` | `now == businessValidUntil`, **không serve v17** |
| `T+241s` | Nguồn timeout không cho phép gia hạn dữ liệu đã hết hiệu lực |
| `T+250s` | Writer v18 nâng version floor; loader v17 bị từ chối |
| `T+300s` | Hard deadline cũng đã hết, không serve |
| `T+420s` | Physical expiration nếu value được put ở T0 và không bị write lại |
| Replica v17 dưới required v18 | Chờ/đọc nguồn đủ mới hoặc fail/defer, không hạ version |
| Checkout | Authority kiểm tra giá, quyền và tồn kho; không tin TTL của cached hint |

Với Redis, `PX 420000` bắt đầu tính từ **lúc lệnh SET chạy trên Redis server**, không nhất thiết đúng T0 nguồn đã load. Nếu test muốn ràng buộc hạn business theo T0, phải so `businessValidUntil/hardExpiresAt` trong application, không lấy timestamp của Redis PUT làm nguồn chân lý.

## 31. Checklist để kiểm thử TTL đáng tin

- [ ] Phân biệt soft refresh, hard business deadline, physical retention và time-to-idle.
- [ ] Đã xác định ranh giới đúng hạn là invalid hay còn valid theo hợp đồng.
- [ ] Code nghiệp vụ nhận `Clock` injectable thay vì gọi `Instant.now()` cố định.
- [ ] Caffeine instance cần test nhận `ManualTicker` qua builder.
- [ ] Unit test tại `deadline - 1ns`, `deadline` và `deadline + 1ns`.
- [ ] Không dùng `Thread.sleep` để chứng minh chính xác TTL.
- [ ] Dùng latch/Future với timeout cho concurrency coordination, không dùng chúng làm đồng hồ TTL.
- [ ] Async refresh, retry/backoff sử dụng manual executor/virtual scheduler kiểm soát được.
- [ ] Có test `expireAfterWrite`, `expireAfterAccess` và `refreshAfterWrite` đúng semantics.
- [ ] Không suy physical entry còn nghĩa là data được phép phục vụ.
- [ ] Đã test soft-stale/SIE và không serve stale sau hard/business deadline.
- [ ] Khi source timeout qua deadline, policy phải **kiểm tra lại giờ** trước fallback.
- [ ] Source `NOT_FOUND` và `FORBIDDEN` được phân loại khác transient failure.
- [ ] Test sourceVersion/requiredVersion và không cho snapshot v17 phục vụ khi cần v18.
- [ ] Test tenant và authorization scope không bị bypass khi cache hit.
- [ ] Có test reader load cũ, writer commit mới, reader PUT muộn.
- [ ] Version floor không bị hạ bởi event trễ/lặp hoặc cache deletion.
- [ ] L1 nhận snapshot từ L2 không reset thời điểm loadedAt/hardExpiresAt.
- [ ] Spring test gọi `@Cacheable` qua proxy và đúng cache manager đã inject ticker.
- [ ] Spring `AFTER_COMMIT` test thực hiện commit thật nếu cần, không mặc định rollback toàn test.
- [ ] Redis test dùng server time thật, PTTL bounds và `-1/-2`, không dựa vào Java fake Clock.
- [ ] Kiểm tra `SET` overwrite giữ hay xóa TTL trong workflow thực.
- [ ] Test Duration ns→ms không làm tròn lên ngoài hard cap.
- [ ] Clock skew, timezone, DST, wall-clock jump có chính sách rõ và được test.
- [ ] TTL jitter lấy nguồn random có thể inject và không vượt hard business cap.
- [ ] Hot-key refresh được single-flight/bounded; đếm source calls thật.
- [ ] Fake clocks/tickers không gây phụ thuộc thứ tự giữa tests chạy song song.
- [ ] Redis outage/failover không làm hạ requiredVersion hoặc mở quyền phục vụ stale sai.
- [ ] Có metric valid hit, TTL reject, stale serve, loader calls, eviction và source p99.
- [ ] Unit suite chạy nhanh; chỉ integration/chaos tests thật sự cần wall-clock mới chờ thời gian thực.

## Kết luận

**Kiểm thử TTL bằng đồng hồ điều khiển được giúp xác nhận chính xác điều kiện hết hạn mà không phải chờ thời gian thật.** Trong DATA_CACHING, hãy dùng `java.time.Clock` cho hạn tuyệt đối và `Caffeine Ticker` cho thời gian trôi qua; dùng executor/scheduler điều khiển được để kiểm thử refresh, retry và race. Kiểm tra **ngay trước, đúng tại và ngay sau** soft/hard deadline, đồng thời test tenant, sourceVersion, stale-if-error và invalidation. **Java fake Clock không điều khiển TTL của Redis server**: cần integration test `PTTL` riêng với dung sai. Cuối cùng, cache còn value vật lý không đồng nghĩa được phép phục vụ; quyền, thời hạn nghiệp vụ và bất biến tại nguồn có thẩm quyền luôn quan trọng hơn một kết quả cache HIT.
