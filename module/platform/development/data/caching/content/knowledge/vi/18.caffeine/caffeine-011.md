# Kiểm thử thời gian bằng Ticker thay vì chờ thực

> **Chương:** Caffeine  
> **Module:** `DATA_CACHING`

## 1. Vì sao kiểm thử TTL bằng `Thread.sleep` thường là một ý tưởng tệ?

Giả sử ứng dụng dùng **Caffeine** để cache chi tiết sản phẩm trong JVM:

```java
Cache<String, ProductView> products = Caffeine.newBuilder()
    .maximumSize(10_000)
    .expireAfterWrite(Duration.ofMinutes(5))
    .build();
```

Bạn muốn xác minh rằng `P42` còn được trả trước khi đủ 5 phút và không còn được trả sau khi hết hạn. Một cách làm trực giác là:

```java
cache.put("P42", product);
Thread.sleep(Duration.ofMinutes(5).toMillis());
assertNull(cache.getIfPresent("P42"));
```

Test này có một số vấn đề:

- **Rất chậm:** mỗi bài test TTL chờ thật nhiều giây/phút. Hàng chục trường hợp khiến CI chậm và khó bảo trì.
- **Dễ flaky:** scheduler, GC, CPU contention và thời điểm thực thi assertion có thể lệch khỏi ngưỡng kỳ vọng.
- **Khó kiểm tra sát biên:** muốn thử 4 phút 59 giây, 5 phút đúng ngưỡng, rồi 5 phút + 1 ns là bất khả thi bằng `sleep` thông thường.
- **Không cô lập logic:** test đang phụ thuộc đồng hồ thực và lịch chạy thread thay vì quy tắc expiration.
- **Khó mô phỏng chuỗi dài:** “sau hai giờ truy cập xen kẽ” không nên làm test chạy hai giờ.

Caffeine cho phép cấu hình một nguồn thời gian trừu tượng là **`Ticker`**, dùng để đo tuổi entry. Thay đồng hồ hệ thống bằng một ticker điều khiển được trong test, bạn có thể **tiến thời gian hàng phút chỉ bằng một lệnh**, không chờ ngoài đời.

Trong module **DATA_CACHING**, chúng ta học cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; thực hành **Caffeine, Redis, Spring Cache** để giảm độ trễ và tải nguồn nhưng vẫn giữ tính đúng đắn, độ mới và dung lượng. Kiểm thử bằng Ticker giúp kiểm chứng **ngữ nghĩa thời gian của Caffeine local**, nhưng không tự kiểm thử thời gian trên Redis server hoặc giao thức consistency nhiều JVM.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `Ticker.read()` và sự khác biệt giữa **thời lượng đơn điệu** với **wall-clock time**.
2. Viết một `ManualTicker` an toàn bằng `AtomicLong`, truyền qua `Caffeine.ticker(...)`.
3. Test `expireAfterWrite`, `expireAfterAccess` và sự tương tác giữa hai policy mà không dùng `sleep`.
4. Phân biệt **entry đã hết hạn logic** với **entry đã được thu hồi vật lý**; dùng `cleanUp()` đúng mục đích.
5. Test loader sau expiration, reset TTL khi `put`, negative entry và per-entry expiry.
6. Hiểu cách test `refreshAfterWrite` mà không mặc định refresh hoàn tất ngay khi ticker tiến.
7. Tích hợp ticker vào Caffeine qua Spring Cache trong test, tránh nhầm phạm vi proxy/local.
8. Nhận diện giới hạn của thời gian giả khi kiểm thử concurrency, async, Redis và tính đúng đắn dữ liệu.

## 2. `Ticker` là gì?

`Ticker` là một interface Caffeine cung cấp giá trị thời gian cho các policy dựa trên **thời lượng trôi qua**:

```java
import com.github.benmanes.caffeine.cache.Ticker;

// Ý tưởng của interface:
public interface Ticker {
    long read(); // giá trị thời gian theo nanosecond
}
```

Đoạn trên minh họa chữ ký, **không phải yêu cầu tự khai báo lại interface của Caffeine**. Trong ứng dụng thật, dùng `com.github.benmanes.caffeine.cache.Ticker` của thư viện.

Điểm quan trọng:

- Đơn vị là **nanosecond** trong một thang thời gian tương đối.
- Ticker thường dựa trên đồng hồ đơn điệu để **so sánh khoảng thời gian**, không nhằm cung cấp ngày giờ lịch.
- Caffeine lấy các mẫu `read()` để xác định tuổi entry; không phải mỗi nanosecond là một lần callback.
- Trong production, thường để thư viện dùng ticker hệ thống mặc định.
- Trong test, truyền một ticker tự điều khiển để mô phỏng thời gian trôi qua **không chờ thực**.

### 2.1. Phân biệt Ticker, Clock và Scheduler

| Thành phần | Dùng cho | Không nên nhầm |
| --- | --- | --- |
| `Ticker` của Caffeine | Tính khoảng thời gian cho expiry/refresh policy | `Instant.now()`, ngày giờ hoặc múi giờ |
| `java.time.Clock` | Lấy ngày/giờ, `Instant`, business timestamp | Ticker mặc định của Caffeine |
| `System.nanoTime()` | Mốc thời gian tương đối để đo elapsed time | Unix timestamp hoặc thời điểm tuyệt đối |
| `Thread.sleep` | Chờ thời gian thật trong thread | Cách điều khiển TTL deterministic |
| `ScheduledExecutorService` | Chạy tác vụ theo lịch thực thi | Động cơ thời gian nội bộ của Ticker |
| Caffeine `Scheduler` | Hỗ trợ một số công việc maintenance theo lịch nếu cấu hình | Một lần `ticker.advance` có thể tự kích hoạt mọi task |

**Ticker không phải đồng hồ lịch**. Không dùng kết quả `read()` để tạo HTTP header `Date`, tính ngày hết hạn hợp đồng hay so sánh timestamp trong database. Với yêu cầu nghiệp vụ như “đến 00:00 theo múi giờ”, cần `Clock` và test riêng.

### 2.2. Sơ đồ: thay thời gian thực bằng thời gian giả

```mermaid
flowchart LR
    A[Test tạo cache] --> B[Caffeine builder nhận ManualTicker]
    B --> C[Put entry P42]
    C --> D[Advance ticker +4 phút]
    D --> E[Assert còn hit]
    E --> F[Advance ticker +2 phút]
    F --> G[Assert logical miss]
    G --> H[Không cần sleep thực]
```

Test không làm đồng hồ hệ điều hành nhảy 6 phút; nó chỉ thay giá trị trả về từ ticker được truyền cho **cache cụ thể**.

## 3. Tạo `ManualTicker` nhỏ, rõ nghĩa và an toàn cho test

Nếu dự án không muốn thêm dependency test chuyên dụng, có thể viết một helper nhỏ trong **test source set**:

```java
import com.github.benmanes.caffeine.cache.Ticker;
import java.time.Duration;
import java.util.Objects;
import java.util.concurrent.atomic.AtomicLong;

public final class ManualTicker implements Ticker {
    private final AtomicLong nanoseconds = new AtomicLong();

    @Override
    public long read() {
        return nanoseconds.get();
    }

    public void advance(Duration duration) {
        Objects.requireNonNull(duration, "duration");
        if (duration.isNegative()) {
            throw new IllegalArgumentException("Ticker must not go backwards");
        }
        long delta = duration.toNanos();
        nanoseconds.updateAndGet(current -> Math.addExact(current, delta));
    }
}
```

**Vì sao code này phù hợp với test?**

1. `read()` trả một `long` theo đơn vị nanosecond.
2. `advance` cộng thời lượng trong `Duration`, không sleep.
3. `AtomicLong` cho phép test nhiều thread đọc/tiến thời gian mà không tạo data race ở biến ticker.
4. Không cho lùi thời gian, tránh vi phạm giả định monotonic elapsed time.
5. `Math.addExact` báo lỗi nếu tràn số thay vì âm thầm wrap-around trong helper test.

### 3.1. Mỗi test nên có ticker và cache riêng

```java
ManualTicker ticker = new ManualTicker();

Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(30))
    .build();
```

Không dùng một `static ManualTicker` chia sẻ giữa toàn bộ JUnit test suite nếu các test chạy song song: test A có thể tiến thời gian khiến test B thất bại. Tạo ticker/cache mới trong từng test, hoặc cô lập fixture theo test instance và lifecycle rõ ràng.

### 3.2. Lưu ý về nanoseconds

`Duration.ofSeconds(2).toNanos()` bằng `2_000_000_000L`. Không tự dùng `ticker.advance(2)` với ý định 2 giây nếu API nhận nanosecond. Helper nhận `Duration` giúp tránh nhầm giây/millisecond/nanosecond.

Giá trị khởi đầu 0 của ticker là hợp lệ với một đồng hồ thời lượng tương đối. Chỉ **hiệu giữa hai lần đọc** có ý nghĩa; không cần khởi tạo bằng số nanosecond từ epoch.

## 4. Test `expireAfterWrite` không chờ thực

`expireAfterWrite(Duration)` làm entry không còn hợp lệ khi đã trôi qua thời lượng từ **lần ghi/tạo/thay mới liên quan** theo policy. Một lượt đọc hit bình thường **không kéo dài** tuổi tính từ lần ghi.

### 4.1. JUnit 5: trước và sau ngưỡng

```java
import static org.junit.jupiter.api.Assertions.*;

import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import org.junit.jupiter.api.Test;

class ExpireAfterWriteTest {

    @Test
    void valueExpiresAfterWriteWithoutSleeping() {
        ManualTicker ticker = new ManualTicker();
        Cache<String, String> cache = Caffeine.newBuilder()
            .ticker(ticker)
            .expireAfterWrite(Duration.ofMinutes(5))
            .build();

        cache.put("P42", "version-7");
        assertEquals("version-7", cache.getIfPresent("P42"));

        ticker.advance(Duration.ofMinutes(4));
        ticker.advance(Duration.ofSeconds(59));
        assertEquals("version-7", cache.getIfPresent("P42"));

        ticker.advance(Duration.ofSeconds(2));
        assertNull(cache.getIfPresent("P42"));
    }
}
```

Thời gian giả cuối cùng là **5 phút 1 giây** kể từ `put`. Assertion đầu chứng minh entry tồn tại trước TTL; assertion cuối chứng minh không còn được trả sau TTL. Test chạy nhanh vì **không có `Thread.sleep`**.

### 4.2. Có nên kiểm tra đúng sát nanosecond?

Có thể viết:

```java
ticker.advance(Duration.ofMinutes(5).minusNanos(1));
assertNotNull(cache.getIfPresent("P42"));

ticker.advance(Duration.ofNanos(2));
assertNull(cache.getIfPresent("P42"));
```

Đây là ví dụ **nằm trong một test mới**, sau một `put` tại thời điểm 0. Các số liệu trước/sau ngưỡng có ích khi muốn xác minh policy chi tiết; trong test nghiệp vụ, thường nên kiểm tra **cách ngưỡng một khoảng rõ ràng** để không phụ thuộc những chi tiết làm tròn nội bộ/provider version không thiết yếu.

**Đừng lồng hai ví dụ nối tiếp vào cùng một ticker đã được advance vượt TTL** rồi mong assertion đầu ở ví dụ thứ hai còn đúng. Mỗi ví dụ giả định fixture độc lập.

### 4.3. Đọc không làm gia hạn TTL của `expireAfterWrite`

```text
t = 0s:    put P42
t = 20s:   get P42 → hit
t = 40s:   get P42 → hit
t = 61s:   get P42 → miss nếu expireAfterWrite=60s
```

Kể cả có nhiều request đọc ở giây 20 hoặc 40, mốc hết hạn vẫn tính từ lần ghi ở giây 0. Nếu nghiệp vụ muốn gia hạn theo lần truy cập cuối, đó là **`expireAfterAccess`**.

## 5. Test `expireAfterAccess`: đọc sẽ kéo dài tuổi entry

`expireAfterAccess(Duration)` giữ entry nếu nó được truy cập gần đây theo các thao tác được provider coi là access. Phép `getIfPresent` hợp lệ cập nhật thời điểm truy cập; nếu sau đó không truy cập trong đủ thời lượng, entry hết hạn.

### 5.1. JUnit 5: sliding expiration

```java
@Test
void accessExtendsExpirationWindow() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterAccess(Duration.ofSeconds(10))
        .build();

    cache.put("P42", "v7");

    ticker.advance(Duration.ofSeconds(9));
    assertEquals("v7", cache.getIfPresent("P42")); // access ở t=9

    ticker.advance(Duration.ofSeconds(9));
    assertEquals("v7", cache.getIfPresent("P42")); // access ở t=18

    ticker.advance(Duration.ofSeconds(11));
    assertNull(cache.getIfPresent("P42"));         // t=29, 11s không access
}
```

Nếu test nhầm `expireAfterWrite` với `expireAfterAccess`, nó có thể cho kết quả sai tại giây 18. Việc chủ động ghi lại thời điểm access giúp test dễ đọc hơn nhiều so với sleep ngắt quãng.

### 5.2. Test không có lượt đọc nào

```java
@Test
void valueExpiresWhenNeverAccessed() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterAccess(Duration.ofSeconds(10))
        .build();

    cache.put("P42", "v7");
    ticker.advance(Duration.ofSeconds(11));
    assertNull(cache.getIfPresent("P42"));
}
```

Lần `getIfPresent` ở giây 11 **không hồi sinh** một entry đã quá hạn. Nó được phân loại như miss. Trạng thái hết hạn không phải một dấu “đọc lại để kéo dài bất kể đã chết”.

### 5.3. Cần test theo nghiệp vụ, không theo mọi API phụ trợ

Đừng vô tình đọc key trong **setup assertion** nếu policy là expire-after-access: một `getIfPresent` “để kiểm tra đã put thành công” có thể **làm mới thời điểm access**. Hãy viết timeline có ý thức; nếu cần quan sát không chạm vào key, dùng dữ liệu setup hoặc metric phù hợp, không giả định mọi thao tác quan sát là side-effect-free đối với access time.

## 6. `put` mới, hai policy cùng lúc và thời gian theo key

### 6.1. Ghi lại cùng key có thể reset mốc `expireAfterWrite`

```java
@Test
void newWriteStartsNewWriteExpirationWindow() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(10))
        .build();

    cache.put("P42", "v7");                     // t=0
    ticker.advance(Duration.ofSeconds(8));
    cache.put("P42", "v8");                     // t=8

    ticker.advance(Duration.ofSeconds(3));     // t=11
    assertEquals("v8", cache.getIfPresent("P42"));

    ticker.advance(Duration.ofSeconds(8));     // t=19
    assertNull(cache.getIfPresent("P42"));      // 11s từ lần put v8
}
```

Một lần **ghi value mới** làm reset mốc viết theo `expireAfterWrite`; một lần **đọc** đơn thuần không làm vậy. Đây là khác biệt quan trọng khi cache được cập nhật bởi refresh hoặc invalidation.

### 6.2. Khi cấu hình cả `expireAfterWrite` và `expireAfterAccess`

Ví dụ:

```java
Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(60))
    .expireAfterAccess(Duration.ofSeconds(15))
    .build();
```

Entry phải đáp ứng **cả hai điều kiện**: không quá 60 giây từ lần ghi và không quá 15 giây từ lần access gần nhất. Điều kiện nào hết hạn trước thì entry trở thành miss.

```text
t=0:  put
t=10: get → hit, reset access window đến t≈25
t=26: get → miss (dù chưa đạt 60s từ lúc ghi)
```

Nếu đọc mỗi 10 giây liên tục, expire-after-access liên tục được kéo dài, nhưng entry vẫn hết hạn theo **trần 60 giây từ write**. Cần test riêng hai đường vì nếu chỉ test TTL tổng sẽ dễ chọn policy không đúng ý.

### 6.3. Không suy tuổi của P42 từ tuổi P99

Mỗi entry có mốc write/access riêng. Nếu `P42` được nạp ở t=0 còn `P99` ở t=8, cùng TTL 10 giây thì tại t=11:

- `P42` đã quá hạn.
- `P99` vẫn trong TTL.

Test nên dùng nhiều key để chắc rằng implementation không vô tình dùng một timestamp chung hoặc một thread cleanup quét sai.

## 7. Hết hạn logic khác thu hồi bộ nhớ vật lý

Một trong những hiểu nhầm thường gặp: sau khi ticker tiến qua TTL, `estimatedSize()` phải **ngay lập tức** bằng 0.

Không hẳn. Caffeine có thể **không trả một entry đã hết hạn khi đọc**, trong khi việc dọn cấu trúc dữ liệu vật lý được tiến hành bởi maintenance trong các hoạt động thích hợp. Vì vậy có hai câu hỏi khác nhau:

1. **Ngữ nghĩa đọc:** entry đã hết hạn có còn được trả như cache hit hay không?
2. **Bộ nhớ/maintenance:** entry đã bị loại khỏi cấu trúc và listener có chạy chưa?

### 7.1. Test contract của đường đọc

```java
@Test
void expiredValueIsNotReturnedEvenBeforeExplicitCleanup() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(5))
        .build();

    cache.put("P42", "v7");
    ticker.advance(Duration.ofSeconds(6));

    assertNull(cache.getIfPresent("P42"));
}
```

Không cần chờ scheduler ngoài đời để kiểm tra entry không còn usable khi **đọc**.

### 7.2. Test maintenance khi thực sự cần

```java
@Test
void cleanupRemovesExpiredEntries() {
    ManualTicker ticker = new ManualTicker();
    Cache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(5))
        .build();

    cache.put("P42", "v7");
    cache.put("P99", "v1");
    ticker.advance(Duration.ofSeconds(6));

    cache.cleanUp(); // ép xử lý maintenance còn tồn đọng
    assertEquals(0L, cache.estimatedSize());
}
```

`cache.cleanUp()` hữu ích cho bài test cần chủ động thực thi maintenance. Nhưng **không gọi `cleanUp()` vào mọi request production** chỉ để ép kích thước bằng ngay ngưỡng kỳ vọng: nó có chi phí, có thể làm giảm throughput.

### 7.3. Removal listener có thể bất đồng bộ

Nếu cache có `removalListener` để log hoặc thu hồi tài nguyên, callback có thể được chạy qua executor theo cấu hình. Test ngay sau `ticker.advance(...)` rồi đòi callback đã chạy là **một giả định sai**; thời gian giả không bắt buộc làm task executor chạy.

Với test callback:

- Có thể cấu hình executor điều khiển được trong test và chạy các task đã queue.
- Gọi maintenance khi phù hợp.
- Đồng bộ hoặc chờ một **tín hiệu hoàn tất có deadline ngắn**, không sleep dài để đoán.
- Phân biệt removal cause **`EXPIRED`** và **`SIZE`** / các nguyên nhân khác.

**Đừng gán `estimatedSize`, removal listener count và logical hit/miss cho cùng một thời điểm tuyệt đối** nếu chưa điều khiển/đồng bộ maintenance.

## 8. Test `LoadingCache` tự nạp lại sau expiration

`LoadingCache` kết hợp lookup và loader. Khi key hết hạn, lần `get` kế tiếp có thể kích hoạt load lại. Sử dụng ticker để chứng minh **đúng số lần gọi nguồn**, không chờ thời gian thực.

```java
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.util.concurrent.atomic.AtomicInteger;

@Test
void expiredEntryIsLoadedAgainOnNextGet() {
    ManualTicker ticker = new ManualTicker();
    AtomicInteger sourceCalls = new AtomicInteger();

    LoadingCache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .expireAfterWrite(Duration.ofSeconds(10))
        .recordStats()
        .build(key -> "v" + sourceCalls.incrementAndGet());

    assertEquals("v1", cache.get("P42"));
    assertEquals("v1", cache.get("P42"));
    assertEquals(1, sourceCalls.get());

    ticker.advance(Duration.ofSeconds(11));
    assertEquals("v2", cache.get("P42"));
    assertEquals(2, sourceCalls.get());
}
```

Đây là test **số loader invocation trong cùng instance**. Nếu `repository` có retry/fan-out, một loader invocation chưa chắc tương ứng một SQL/API request. Nếu một service có bốn JVM, có thể có bốn independent local loaders khi cùng key lạnh.

### 8.1. Vì sao không nên dùng `getIfPresent` để test auto-load?

`getIfPresent("P42")` kiểm tra cache mà **không khởi tạo loader** của `LoadingCache`. Muốn xác minh “sau expiration, lần đọc của API nạp lại”, phải gọi `get` theo read-through path. Nếu test chỉ gọi `getIfPresent`, bạn có thể xác minh miss nhưng không kiểm thử hành vi nạp lại.

### 8.2. Test nguồn lỗi không nên dựa vào sleep

Một loader có thể ném exception hoặc timeout. Không cần đợi TTL thật để mô phỏng vòng lặp:

```text
t=0: cache.get(P42) → loader trả v1
t=11s giả: entry hết hạn
cache.get(P42) → loader throw error
→ assert caller nhận error hoặc fallback theo hợp đồng
→ assert không cache lỗi timeout thành NOT_FOUND
```

Caffeine không tự quyết định “khi DB lỗi, trả stale bao lâu là hợp lệ”. Đó là **policy nghiệp vụ** phải được thiết kế, có hard freshness limit và thử riêng.

## 9. Test `refreshAfterWrite`: tiến ticker không đồng nghĩa refresh đã hoàn tất

`refreshAfterWrite(Duration)` khác `expireAfterWrite`:

- **Expire:** entry không còn là hit hợp lệ khi quá tuổi; lần đọc sau có thể load mới.
- **Refresh:** một entry đủ tuổi trở thành **eligible để refresh**, thường được kích hoạt bởi một lượt đọc trong `LoadingCache`; giá trị cũ có thể tiếp tục được phục vụ khi reload đang chạy.
- Đổi thời gian giả **chỉ thay tuổi được nhìn thấy**; nó không buộc thread/executor đã chạy, network request đã hoàn tất hoặc value mới đã được publish.

### 9.1. Timeline cần kiểm thử

```text
t=0:    load P42 → v7
t=29s:  get P42 → v7, chưa đủ tuổi refresh 30s
t=31s:  get P42 → có thể trả v7 và kích hoạt refresh
t=31s+: loader refresh hoàn tất → v8
get sau hoàn tất → v8
```

Trong implementation có refresh bất đồng bộ, assertion `get` ngay sau khi tăng ticker phải được viết theo **contract trả giá trị cũ trong lúc refresh**, không tự yêu cầu v8 phải xuất hiện trước khi executor chạy.

### 9.2. Điều khiển executor trong bài test thay vì sleep

Một executor hàng đợi đơn giản:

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

    void runAll() {
        Runnable task;
        while ((task = tasks.poll()) != null) {
            task.run();
        }
    }
}
```

Sử dụng trong test **đơn luồng** (không dùng `ArrayDeque` này như một queue thread-safe):

```java
@Test
void refreshHappensOnlyAfterExecutorRuns() {
    ManualTicker ticker = new ManualTicker();
    ManualExecutor executor = new ManualExecutor();
    AtomicInteger versions = new AtomicInteger();

    LoadingCache<String, String> cache = Caffeine.newBuilder()
        .ticker(ticker)
        .executor(executor)
        .refreshAfterWrite(Duration.ofSeconds(30))
        .build(key -> "v" + versions.incrementAndGet());

    assertEquals("v1", cache.get("P42"));
    ticker.advance(Duration.ofSeconds(31));

    // Lượt đọc khiến entry trở thành ứng viên refresh.
    String current = cache.get("P42");
    assertEquals("v1", current);

    // Cho phép các tác vụ refresh/maintenance đang queue chạy.
    executor.runAll();
    assertEquals("v2", cache.get("P42"));
}
```

Mẫu này minh họa việc **điều khiển cả ticker lẫn executor** để kiểm thử một implementation Caffeine với synchronous loader và refresh theo executor đã cung cấp. Khi tích hợp phiên bản/provider khác, hoặc loader trả `CompletableFuture`, cần đợi **completion signal/future** tương ứng và xác minh trạng thái cuối; không giả định mọi async callback sẽ chạy chỉ bởi một lần `runAll()` nếu chúng còn được schedule ở nơi khác.

### 9.3. Refresh cần version/consistency guard riêng

Một refresh có thể nạp bản dữ liệu từ replica chậm (v7) sau khi database đã commit v8. Ticker giúp mô phỏng **lúc nào refresh có thể bắt đầu**, không bảo đảm **giá trị refresh mới hơn nguồn**. Ứng dụng có thể cần sourceVersion, invalidation, generation hoặc conditional publish tùy hợp đồng.

## 10. Per-entry expiration: positive và negative có TTL khác nhau

Không phải entry nào cũng nên sống cùng một thời lượng. Ví dụ:

- Sản phẩm tồn tại: TTL 5 phút.
- ID được DB xác nhận không tồn tại: negative cache TTL 15 giây, vì có thể được tạo mới.

Caffeine hỗ trợ policy **`Expiry<K,V>`** để đặt thời lượng theo entry. Một ví dụ:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;

import java.time.Duration;
import java.util.Optional;

Expiry<String, Optional<String>> expiry = new Expiry<>() {
    @Override
    public long expireAfterCreate(
            String key, Optional<String> value, long currentTime) {
        return value.isPresent()
            ? Duration.ofMinutes(5).toNanos()
            : Duration.ofSeconds(15).toNanos();
    }

    @Override
    public long expireAfterUpdate(
            String key, Optional<String> value,
            long currentTime, long currentDuration) {
        return expireAfterCreate(key, value, currentTime);
    }

    @Override
    public long expireAfterRead(
            String key, Optional<String> value,
            long currentTime, long currentDuration) {
        return currentDuration;
    }
};

ManualTicker ticker = new ManualTicker();
Cache<String, Optional<String>> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfter(expiry)
    .build();
```

**Điểm cần chú ý:**

- Ba callback được dùng trong những thời điểm **create / update / read** khác nhau. `currentDuration` đại diện thời lượng còn lại theo semantics provider tại thời điểm callback.
- Trả `currentDuration` ở `expireAfterRead` giúp **không gia hạn TTL chỉ vì một lần đọc**.
- Với negative `Optional.empty()`, TTL 15 giây là **minh họa**; giá trị thật dựa vào nhu cầu tạo mới/độ mới.
- `Expiry` hoạt động theo Ticker của cache, vì thế có thể test bằng cách advance 16 giây rồi kiểm tra entry negative miss.
- Không dùng `null` như một value cache thông thường trong Caffeine.

### 10.1. JUnit cho positive và negative entries

Với cache cấu hình như trên:

```java
cache.put("missing", Optional.empty());
cache.put("present", Optional.of("v7"));

ticker.advance(Duration.ofSeconds(16));
assertNull(cache.getIfPresent("missing"));
assertEquals(Optional.of("v7"), cache.getIfPresent("present"));

ticker.advance(Duration.ofMinutes(5));
assertNull(cache.getIfPresent("present"));
```

Test này chỉ dùng ticker, không sleep. Nhưng việc một ID mới được thêm vào DB trong lúc negative entry còn sống vẫn có thể tạo 404 tạm thời; **invalidation sau INSERT** hoặc version/read-your-writes phải được thiết kế ở ứng dụng.

### 10.2. Test policy mà không nhầm ngữ nghĩa

Nếu ứng dụng muốn “mỗi lần đọc positive gia hạn thêm 5 phút” thì ví dụ `expireAfterRead` ở trên **không làm điều đó**. Bạn phải trả một duration mới phù hợp, hoặc dùng `expireAfterAccess` khi semantics đồng nhất.

Nếu muốn “5 phút từ lúc ghi bất kể có bao nhiêu request”, nên giữ duration còn lại trên read. Với code test, hãy viết rõ timeline và khẳng định policy thực sự mong muốn trước khi đưa vào production.

## 11. Ticker và concurrency: thời gian giả không thay thế điều khiển thread

Khi 50 thread cùng miss một key và bạn muốn biết Caffeine có single-flight hay không, `ManualTicker` giúp kiểm soát tuổi entry nhưng **không bảo đảm thread A/B chạy vào cache đúng lúc**.

Sơ đồ test hai mục tiêu độc lập:

```text
Trục thời gian:
  ticker.advance(11s) → entry hết hạn logic

Trục đồng thời:
  chặn loader đầu bằng latch
  xác nhận các caller khác đã thực sự vào lookup
  thả latch
  kiểm tra số sourceCalls và kết quả
```

Với concurrency test, dùng `CountDownLatch`, `CyclicBarrier`, semaphore hoặc test scheduler phù hợp để điều khiển **thứ tự thực thi**, rồi mới dùng ticker để điều khiển **tuổi entry**.

### 11.1. Một cách test bị đánh lừa

```java
Future<String> a = pool.submit(() -> cache.get("P42"));
Future<String> b = pool.submit(() -> cache.get("P42"));
assertEquals("v1", a.get());
assertEquals("v1", b.get());
assertEquals(1, sourceCalls.get());
```

Trong test này, thread B có thể **chưa thực sự bắt đầu** cho đến khi A nạp xong; kết quả `sourceCalls==1` chưa chứng minh được có tranh chấp. Cần chặn loader, xác nhận B đã vào cùng read path và giữ đồng thời cho đến khi được mở latch. Fake ticker không tạo ra tình huống concurrent miss thay bạn.

### 11.2. Không advance ticker tùy tiện khi loader đang chạy

Trong một test kết hợp thời gian giả và thread thật, nếu advance thời gian **trong lúc loader chưa hoàn tất**, mốc bắt đầu TTL và callback có thể xảy ra ở thời điểm khác dự đoán. Cần:

1. Xác định thời điểm kỳ vọng cache bắt đầu tính tuổi entry (thường sau một lần ghi/load thành công).
2. Chặn/thả loader bằng synchronization có kiểm soát.
3. Sau khi xác nhận load đã hoàn tất, mới advance ticker để kiểm tra expiry.
4. Tránh dựa vào thứ tự chạy thread không được bảo đảm.

Mục tiêu là test **đúng contract**, không ép implementation chạy theo một lịch ngẫu nhiên rồi gọi đó là độ tin cậy.

## 12. Ticker không điều khiển những thứ nào?

| Thành phần | ManualTicker có điều khiển trực tiếp không? | Cách kiểm thử phù hợp |
| --- | --- | --- |
| Caffeine `expireAfterWrite` | **Có**, khi cache dùng ticker đã inject | `ticker.advance` + `getIfPresent` |
| Caffeine `expireAfterAccess` | **Có** | Timeline nhiều lần đọc |
| Caffeine per-entry `Expiry` | **Có**, trong policy dùng ticker | Positive/negative TTL độc lập |
| Refresh eligibility theo `refreshAfterWrite` | **Có** về tuổi entry | Thêm executor/future control cho completion |
| Caffeine cleanup/scheduled maintenance | **Không tự bắt mọi task chạy ngay** | `cleanUp()`, manual executor/scheduler khi cần |
| `Thread.sleep` hoặc OS scheduling | Không | Latch, future, executor control |
| Database/query latency | Không | Stub/controlled fake source hoặc integration test |
| Redis server TTL/PEXPIRE | **Không** | Redis thật/Testcontainers hoặc server test có kiểm soát |
| `Instant.now()` trong code nghiệp vụ | **Không** | Inject `java.time.Clock` riêng |
| Kafka/outbox retry delay | Không | Scheduler/clock của chính component đó |
| Caffeine trên JVM B | Không, trừ khi B nhận ticker phù hợp | Integration test nhiều process |
| Network timeout, connection pool | Không | Fault injection, timeout test, bounded waits |

### 12.1. Ví dụ sai về Redis

```text
Redis: SET product:P42 v7 EX 60
JVM A: ticker.advance(Duration.ofHours(2))

Kết luận "Redis key đã hết TTL" → SAI
```

TTL của Redis được Redis server tính theo **thời gian của chính Redis**, không theo Ticker của cache Caffeine trong JVM. Test unit dùng ticker **không thể thay thế** integration test của Redis `TTL/PTTL`, failover hoặc replication lag.

### 12.2. Ví dụ sai về timestamp nghiệp vụ

```java
if (Instant.now().isAfter(order.expiresAt())) {
    // ...
}
```

Nếu code kiểm tra `Instant.now()` trực tiếp, tiến `ManualTicker` không khiến đơn hàng hết hạn. Muốn test quyết định theo ngày/giờ, inject `Clock` vào service và tạo clock test riêng. Có thể phải phối hợp **Ticker cho cache** và **Clock cho nghiệp vụ**, nhưng không dùng một biến nanosecond giả làm Unix timestamp.

## 13. Spring Cache: inject ticker qua CacheManager trong test

Một phương thức dùng Spring Cache:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(cacheNames = "products", key = "#p0")
    public ProductView read(String id) {
        return repository.load(id);
    }
}
```

`ProductView` và `ProductRepository` là kiểu của ứng dụng; cần `@EnableCaching`, Spring Cache và cấu hình CacheManager thực.

Trong test, tạo một CaffeineCacheManager dùng **ManualTicker**:

```java
import com.github.benmanes.caffeine.cache.Caffeine;
import org.springframework.cache.CacheManager;
import org.springframework.cache.caffeine.CaffeineCacheManager;

static CacheManager testCacheManager(ManualTicker ticker) {
    CaffeineCacheManager manager =
        new CaffeineCacheManager("products");
    manager.setCaffeine(
        Caffeine.newBuilder()
            .ticker(ticker)
            .maximumSize(1_000)
            .expireAfterWrite(Duration.ofSeconds(10))
            .recordStats()
    );
    return manager;
}
```

Phương thức trên là **helper nằm trong một test class/configuration**; còn cần đăng ký bean CacheManager này trong Spring test context và dùng mock/stub repository.

### 13.1. Kịch bản integration test mong đợi

```text
1. Tạo Spring context với @EnableCaching và CacheManager test.
2. Gọi ProductService.read("P42") qua bean được Spring quản lý.
3. Verify repository.load("P42") gọi lần 1.
4. Gọi lại read("P42"), verify repository vẫn chỉ gọi 1 lần.
5. ticker.advance(Duration.ofSeconds(11)).
6. Gọi read("P42") lần nữa.
7. Verify repository.load("P42") được gọi lần 2.
8. Kiểm tra API/result và stats nếu cần.
```

**Không gọi `this.read("P42")` từ chính bean trong chế độ Spring proxy thông thường** rồi coi annotation chắc chắn được áp dụng. Self-invocation có thể bỏ qua caching advice. Gọi từ bean khác hoặc từ Spring-managed proxy trong test.

### 13.2. Không làm rò ticker test vào production

Trong test, dùng fixture riêng hoặc `@TestConfiguration`/profile test chỉ tạo `CaffeineCacheManager` đã inject ticker giả. Production nên dùng Caffeine builder đúng chính sách với ticker mặc định hoặc ticker được giám sát phù hợp. Không đặt `ManualTicker` làm singleton production: thời gian sẽ không tiến nếu không ai gọi `advance`, làm entry sống mãi theo mắt cache.

### 13.3. Một nhầm lẫn về Spring Cache provider

Nếu `@Cacheable` thực tế dùng **RedisCacheManager** thì inject ticker vào một Caffeine khác **không ảnh hưởng TTL Redis**. Test cần xác nhận CacheManager đang được sử dụng bởi annotation, không chỉ tạo một instance Caffeine rồi để nó nằm ngoài đường gọi.

## 14. Đo hit/miss và expiration đúng cách trong test

Caffeine có `recordStats()` để thu thập một số thống kê:

```java
Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(10))
    .recordStats()
    .build();

cache.put("P42", "v7");
cache.getIfPresent("P42");       // hit
ticker.advance(Duration.ofSeconds(11));
cache.getIfPresent("P42");       // miss

var stats = cache.stats();
assertEquals(1L, stats.hitCount());
assertEquals(1L, stats.missCount());
```

Đoạn code trên giả định một cache mới, **không có lookup nào khác trước đó**. Nếu setup, logging, helper hoặc test assertion bổ sung gọi `getIfPresent`, bộ đếm sẽ thay đổi. Với một `LoadingCache.get`, miss có thể đi kèm load; `loadSuccessCount`/`loadFailureCount` là thống kê loader theo provider, **không tự chứng minh số SQL/API downstream calls thực**.

### 14.1. Raw hit không đủ kết luận tính đúng đắn

Một entry có TTL 10 giây vẫn có thể mang dữ liệu nguồn quá cũ ngay ở giây 1. `Ticker` chỉ giúp test tuổi lưu trong cache; nó **không tự tạo sourceVersion hay phát invalidation** khi DB đổi.

Nếu yêu cầu read-after-write:

- Test DB/source đổi từ `v7` sang `v8` trước khi entry hết TTL.
- Gọi invalidation đúng sau commit hoặc kiểm tra min-version trong read path.
- Verify không trả `v7` khi nghiệp vụ yêu cầu `v8`.
- Test loader cũ và invalidation race bằng latches, không dùng fake time như lời giải cho tính nhất quán.

### 14.2. Cache stampede không được giải quyết bằng tăng TTL trong test

Sau khi advance ticker khiến hot key hết TTL, 100 request cùng đến có thể tạo tải nguồn lớn nếu code dùng `getIfPresent → repository.load → put`. Caffeine `LoadingCache.get` hoặc `Cache.get(key, loader)` hỗ trợ atomic lookup-and-compute **trong cùng JVM**, nhưng tổng số key lạnh, tổng loader concurrency và nhiều JVM vẫn cần giới hạn tải/fallback riêng.

**Mục tiêu của Ticker là làm test deterministic về thời gian**, không phải ngăn stampede trên production. Khi cần test stampede, phối hợp ticker với concurrency control và đo `origin QPS`.

## 15. Những kiểm thử thường cần sau khi thay TTL policy

| Test | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| `expireAfterWrite` trước TTL | `put`; advance ít hơn TTL | Hit hợp lệ |
| `expireAfterWrite` sau TTL | Advance vượt TTL | `getIfPresent` trả miss |
| Đọc nhiều lần với `expireAfterWrite` | Đọc ở t=2, t=5; kiểm tra sau write TTL | Read không gia hạn mốc write |
| `expireAfterAccess` | Đọc sát ngưỡng, rồi đọc sau một khoảng idle | Read trong hạn gia hạn; idle quá hạn → miss |
| Ghi lại cùng key | `put v7`, advance, `put v8` | Mốc write mới áp dụng cho v8 |
| Cả write và access expiration | Một ngưỡng đến trước | Entry hết hạn khi một điều kiện vi phạm |
| Loading cache | Hit, advance quá TTL, `get` | Loader chạy lại một lần trong luồng tuần tự |
| Negative TTL | `Optional.empty` TTL ngắn | Hết hạn trước positive |
| Refresh eligibility | Vượt refresh time | Refresh được kích hoạt theo policy khi đọc |
| Refresh completion | Manual executor/future | Giá trị mới được publish sau task hoàn tất, không chỉ vì ticker advance |
| Cleanup | Advance vượt TTL; `cleanUp` | Kích hoạt bảo trì, kiểm tra physical removal phù hợp |
| Removal listener | Có executor riêng | Callback được quan sát sau khi queue chạy/đồng bộ |
| TTL theo key | Key A nạp trước key B | A hết hạn trước B |
| Spring Cache | Gọi Spring proxy với test CacheManager | Repository được gọi lại sau expiry |
| Redis L2 | Test với Redis thật | Ticker JVM không làm đổi `TTL/PTTL` của Redis |
| Invalidation race | Writer commit khi loader cũ đang chạy | Không ghi/serve bản cũ trái consistency contract |
| Parallel test | Ticker/cache tách từng test | Không ảnh hưởng thời gian nhau |

### 15.1. Test quanh biên có cần thật nhiều nanosecond?

Không phải test nào cũng cần kiểm tra chính xác ở `TTL−1ns`. Đối với một lớp cache, thường đủ ba trạng thái: **chưa hết hạn**, **vừa vượt ngưỡng**, **đã viết mới/reset TTL**. Test cực sát biên hữu ích khi bạn xây policy expiry tùy biến hoặc cần chứng minh semantics chính xác; cần ghi rõ các giả định về độ phân giải và phiên bản provider.

### 15.2. Kiểm soát tài nguyên test

Không để executor/fixture tồn tại xuyên test khiến có tác vụ refresh cũ tương tác với ticker mới. Với async tests:

- Dùng executor riêng cho mỗi test.
- Điều khiển queue hoặc completion futures.
- Cleanup/shutdown executor khi kết thúc.
- Không cho việc chờ completion không giới hạn làm CI treo.
- Tránh assert thứ tự callback dựa trên scheduler OS.

## 16. Một bài tập mô phỏng timeline không dùng sleep

Một cache Caffeine có:

```java
Cache<String, String> cache = Caffeine.newBuilder()
    .ticker(ticker)
    .expireAfterWrite(Duration.ofSeconds(30))
    .expireAfterAccess(Duration.ofSeconds(12))
    .build();
```

Với thao tác:

```text
t=0:  put P42=v7
t=8:  get P42
t=15: get P42
t=26: get P42
t=31: get P42
```

**Câu hỏi:** Những lần đọc nào là hit/miss nếu chỉ dùng cache này, không tự động nạp lại ở lần miss? Vì sao?

**Phân tích:**

1. t=8: hit. Tuổi từ write 8 giây, idle từ put 8 giây, đều dưới ngưỡng.
2. t=15: hit. Idle từ lần đọc t=8 là 7 giây; tuổi write 15 giây.
3. t=26: hit. Idle từ t=15 là 11 giây; tuổi write 26 giây.
4. t=31: miss. Dù chỉ 5 giây từ lần đọc t=26, đã quá **30 giây từ write ở t=0**. `expireAfterWrite` đặt trần không được vượt.

**Bài mở rộng:** Sau khi miss ở t=31, nếu `put P42=v8` tại t=31, thì lần đọc t=40 có hit không? Có — nếu không có thay đổi khác, vì mới 9 giây từ write và idle 9 giây; một lần `put` mới đặt lại cả mốc liên quan theo policy.

## 17. Tối ưu hiệu năng và chi phí test suite

Một test có `Thread.sleep(30_000)` để chờ entry hết hạn thực không chỉ chậm mà còn làm thời gian CI tăng theo số test:

```text
40 test × 30 giây chờ = 1.200 giây = 20 phút,
chưa tính startup JVM, Spring context và setup.
```

Với ticker giả, các bước advance gần như tức thì; **thời gian thật còn lại** chủ yếu là tạo cache, chạy assertion, loader fake, khởi tạo Spring context và I/O thực nếu có.

Nhưng giảm thời gian chạy không đồng nghĩa loại bỏ integration tests:

| Loại test | Nên dùng ticker? | Mục tiêu |
| --- | --- | --- |
| Unit test expiration Caffeine | **Có** | Nhanh, deterministic, kiểm tra mốc tuổi |
| Unit test per-entry Expiry | **Có** | Positive/negative TTL, callback policy |
| Test refresh với async executor | Có, **kèm điều khiển executor/future** | Eligibility và completion |
| Test concurrency | Có thể, **kèm latches/barriers** | Race và số loader đúng |
| Spring test CaffeineCacheManager | Có, inject ticker test | Xác minh wiring/annotation/expiration |
| Redis TTL integration test | **Không dùng ticker JVM để thay server time** | Kiểm tra Redis EX/PEXPIRE/PTTL thực |
| Cache Cluster failover/network | Không đủ | Đo timeout/replica lag/fallback |
| Performance benchmark/JMH | Ticker giả chỉ khi mục tiêu là policy | Latency/throughput thật phải đo bằng thời gian thực |

**Phân tầng kiểm thử:** dùng ticker để loại bỏ chờ không cần thiết trong unit tests; giữ một bộ integration/load tests đại diện để kiểm chứng wiring, network, GC, Redis, failover và p95/p99.

## 18. Những sai lầm thường gặp

**Sai lầm 1: “TTL 5 phút thì unit test phải ngủ 5 phút.”** Caffeine hỗ trợ inject `Ticker`, có thể advance thời gian ngay trong test.

**Sai lầm 2: “Ticker.read() là Unix timestamp theo milliseconds.”** Nó biểu diễn thời gian tương đối bằng nanoseconds; không dùng cho ngày giờ lịch.

**Sai lầm 3: “Advance ticker sẽ xóa ngay mọi entry vật lý.”** Expiration logic và maintenance khác nhau; `getIfPresent` có thể miss trước khi physical cleanup.

**Sai lầm 4: “Đã advance past refresh interval thì source đã reload xong.”** Refresh eligibility khác completion; cần điều khiển executor/future.

**Sai lầm 5: “`expireAfterAccess` và `expireAfterWrite` giống nhau.”** Một bên kéo dài khi có access, một bên theo mốc write.

**Sai lầm 6: “Một lần đọc luôn làm reset TTL.”** Chỉ đúng với policy phù hợp, không đúng với `expireAfterWrite` thông thường.

**Sai lầm 7: “ManualTicker cũng làm Redis EX 60 hết hạn.”** Redis TTL dùng thời gian server, không phụ thuộc ticker Caffeine.

**Sai lầm 8: “Inject ticker vào Caffeine nhưng Spring đang dùng RedisCacheManager vẫn có tác dụng.”** Test phải inject vào provider thật sự phục vụ cache name.

**Sai lầm 9: “FakeTicker thay thế CountDownLatch cho test race.”** Thời gian giả không bảo đảm thứ tự thực thi của thread.

**Sai lầm 10: “`estimatedSize` chưa giảm nghĩa entry chưa expire.”** Entry có thể đã logical miss nhưng maintenance chưa dọn.

**Sai lầm 11: “Dùng clock test chung static cho mọi test sẽ nhanh hơn.”** Các test song song có thể ảnh hưởng lẫn nhau; cần fixture độc lập.

**Sai lầm 12: “Stats hit/miss đủ kiểm chứng source freshness.”** Ticker không so version DB; phải test invalidation và consistency riêng.

**Sai lầm 13: “`Thread.sleep(50)` chắc chắn đợi được async refresh.”** Scheduler/CI tải cao khiến sleep flaky; nên chờ completion có deadline hoặc manual executor.

**Sai lầm 14: “Để ManualTicker trong production không sao.”** Không advance thì entry có thể không già đi theo cache; production cần ticker hệ thống đúng semantics.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao `Thread.sleep` làm test TTL vừa chậm vừa dễ flaky?

*Gợi ý:* Chờ thời gian thật và phụ thuộc OS scheduling, GC/CI tải; khó kiểm tra sát mốc.

**Câu 2.** `Ticker.read()` trả đơn vị gì? Có nên so trực tiếp với `Instant.now()` không?

*Gợi ý:* Nanoseconds tương đối; không phải wall-clock timestamp.

**Câu 3.** Entry được `put` tại t=0, `expireAfterWrite(30s)`, đọc tại t=29 rồi t=31. Lần đọc t=31 có hit không?

*Gợi ý:* Không; đọc t=29 không reset write time.

**Câu 4.** Với `expireAfterAccess(10s)`, get tại t=9 rồi t=18, sau đó t=29. Trạng thái ở t=29 là gì?

*Gợi ý:* Miss, vì đã 11 giây không có access kể từ t=18.

**Câu 5.** Sau khi `ticker.advance(6s)` với TTL 5s, `estimatedSize` vẫn báo 1. Có thể xảy ra không?

*Gợi ý:* Có; logical expiration không đồng nghĩa physical removal ngay. Test `getIfPresent` và dùng `cleanUp` nếu cần maintenance.

**Câu 6.** Vì sao không thể assert refresh xong ngay sau khi tăng ticker qua `refreshAfterWrite`?

*Gợi ý:* Ticker chỉ thay tuổi; tác vụ reload có thể ở queue/future chưa chạy.

**Câu 7.** `LoadingCache.get` và `getIfPresent` khác nhau ra sao khi key đã hết hạn?

*Gợi ý:* `get` có thể gọi loader; `getIfPresent` chỉ kiểm tra hiện có, trả miss.

**Câu 8.** Làm sao test negative cache 15 giây mà không sleep?

*Gợi ý:* Cache `Optional.empty` với `Expiry`/TTL phù hợp, advance 16 giây rồi assert miss.

**Câu 9.** Vì sao `ManualTicker` không giúp test expiration của Redis server?

*Gợi ý:* Redis giữ và tính TTL theo đồng hồ của Redis, không theo ticker JVM.

**Câu 10.** Test hai thread cùng miss một key cho kết quả một source call, nhưng không dùng latches. Kết quả đã đủ chứng minh single-flight chưa?

*Gợi ý:* Chưa. Thread thứ hai có thể bắt đầu sau khi thread đầu hoàn tất, không có overlap thật.

**Câu 11.** Trong Spring Cache test, sau khi advance ticker repository vẫn không được gọi lại. Bạn sẽ kiểm tra những gì?

*Gợi ý:* CacheManager đang dùng Caffeine hay Redis, ticker đã inject đúng instance chưa, `@EnableCaching` và proxy/self-invocation, cache key/cửa sổ test.

**Câu 12.** Tiến fake ticker 1 giờ nhưng code `Instant.now()` không đổi. Có phải bug của Caffeine không?

*Gợi ý:* Không. Ticker là elapsed time của cache; business wall clock phải inject `java.time.Clock` riêng.

**Câu 13.** Khi dùng cả `expireAfterWrite(30s)` và `expireAfterAccess(12s)`, request đọc ở t=8, t=15, t=26 và t=31 sau put t=0. Tại sao t=31 miss?

*Gợi ý:* Mốc write 30 giây là giới hạn tối đa, dù gần đây có access.

## Ghi nhớ

**Kiểm thử TTL trong Caffeine nên điều khiển thời gian qua `Ticker`, không chờ bằng `Thread.sleep`.** Tạo một `ManualTicker` trả nanoseconds đơn điệu, inject qua `Caffeine.newBuilder().ticker(ticker)`, rồi `advance(Duration)` để kiểm tra trạng thái **trước và sau expiration** trong milliseconds chạy test thay vì chờ hàng phút. `expireAfterWrite` không được gia hạn bởi read; `expireAfterAccess` có thể được gia hạn bởi access; kết hợp cả hai thì entry phải đáp ứng cả hai giới hạn.

**Đừng đánh đồng tiến thời gian với hoàn tất công việc nền.** Expiration logic khác dọn bộ nhớ; `cleanUp()` và removal listener cần được kiểm tra với maintenance/executor thích hợp. `refreshAfterWrite` chỉ tạo điều kiện refresh, còn kết quả mới cần loader/executor/future hoàn tất. Ticker không điều khiển Redis TTL, `Instant.now()`, network hay concurrency race. Trong **DATA_CACHING**, hãy dùng Ticker cho unit test nhanh và lặp lại được, nhưng vẫn kiểm thử Spring Cache wiring, tính đúng đắn của invalidation/version, cache stampede, Redis integration, **p95/p99, origin QPS và memory/GC** ở đúng tầng để tối ưu cache **mà không phục vụ dữ liệu sai**.
