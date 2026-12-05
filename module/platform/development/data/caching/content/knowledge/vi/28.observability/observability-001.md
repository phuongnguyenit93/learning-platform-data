# Theo dõi hit, miss, load, eviction và expiration

## Mục tiêu học tập

Trong chương **Quan sát hệ thống** của module **DATA_CACHING**, việc thêm cache chỉ thực sự thành công nếu có thể trả lời bằng số liệu: **bao nhiêu yêu cầu được phục vụ từ cache, bao nhiêu phải tải nguồn, vì sao entry biến mất, dữ liệu có quá hạn hay sai phiên bản không, và hệ thống có thật sự nhanh/rẻ hơn?**

Một dashboard “cache hit rate 95%” chưa đủ. Nó có thể che lấp việc Redis lỗi, Caffeine eviction liên tục, một nhóm truy vấn gần như luôn MISS, các request phải chờ loader, hoặc một entry đã hết hạn nghiệp vụ nhưng vẫn được backend báo có key. Bài này hướng dẫn theo dõi **HIT, MISS, LOAD, EVICTION, EXPIRATION** và những tín hiệu đi kèm ở nhiều tầng: **Caffeine cục bộ, Redis phân tán, Spring Cache và HTTP/CDN**.

Sau bài học, bạn có thể:

- Định nghĩa nhất quán **lookup, physical HIT/MISS, logical HIT, STALE, ERROR, BYPASS, LOAD, refresh, eviction, expiration và explicit invalidation**.
- Tính **hit rate riêng từng tầng**, tỷ lệ tránh gọi nguồn tổng thể và nguồn tải được tiết kiệm; không cộng các tỷ lệ phần trăm có mẫu số khác nhau.
- Hiểu vì sao **cache MISS không luôn bằng origin LOAD** khi có single-flight, batch load, negative cache, refresh hoặc retries.
- Đọc Caffeine `CacheStats` khi bật `recordStats()`; phân biệt `loadSuccessCount`, `loadFailureCount`, `evictionCount` và `RemovalCause`.
- Hiểu thời điểm Caffeine dọn entry hết hạn, tác động của `expireAfterWrite`, `expireAfterAccess`, `refreshAfterWrite` và giới hạn của `estimatedSize()`.
- Quan sát Redis qua `INFO stats`, `INFO keyspace`, `INFO memory`, `TTL/PTTL`; diễn giải `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` đúng phạm vi.
- Không nhầm Redis `expired_keys` với số logical expirations chính xác hoặc `evicted_keys` với explicit `DEL`.
- Ghi metrics an toàn bằng Micrometer/Actuator và instrumentation tại **cache adapter**, không gắn raw key/user/tenant có cardinality cao lên metric labels.
- Thiết kế dashboard, SLI/SLO, alerts và tracing để chẩn đoán **stampede, cache churn, stale data, backend errors, cold start và mất cân đối giữa các pod**.
- Kiểm thử thời gian/expiration có tính xác định, load failure, size eviction, invalidation, cache nhiều tầng và Redis outage.
- Ra quyết định tuning TTL, capacity, admission policy, single-flight và index/query optimization dựa trên dữ liệu.

## 1. Tại sao quan sát cache phức tạp hơn quan sát một Map?

Một ứng dụng có thể đọc qua các tầng:

```mermaid
flowchart LR
    A[HTTP request] --> B{Browser/CDN HIT?}
    B -->|Có| C[Trả representation]
    B -->|Không| D[Spring API]
    D --> E{Caffeine L1 HIT?}
    E -->|Có| F[Trả read DTO]
    E -->|Không| G{Redis L2 HIT?}
    G -->|Có| H[Populate L1]
    H --> F
    G -->|Không| I[Single-flight / origin limiter]
    I --> J[(Database hoặc API nguồn)]
    J --> K[Publish L2/L1]
    K --> F
```

Tại mỗi tầng, từ “HIT” có mẫu số và ý nghĩa khác nhau:

- Browser HIT: request có thể **không tới mạng**.
- CDN HIT: request có thể **không tới ứng dụng Spring**.
- Caffeine HIT: không phải gọi Redis.
- Redis HIT: không phải gọi database.
- Database LOAD: nguồn thực thi công việc, có thể gộp nhiều callers vào một loader.

Không thể lấy `cache hit` của Redis rồi coi đó là tỷ lệ toàn bộ user requests được phục vụ từ cache. Redis chỉ nhìn thấy những request đã **MISS Caffeine**, và CDN có thể chặn hàng triệu request trước đó.

### 1.1. Hai lớp số liệu cần tách

**Backend/provider metrics**: Caffeine ghi nhận lookup, load và removal; Redis ghi nhận dictionary hits/misses, expired/evicted keys, memory, commands. Chúng phản ánh **những gì provider đã thấy**.

**Logical/application metrics**: request đã được phục vụ từ value **đúng scope, còn hạn, đúng phiên bản**, hay bị reject vì stale/error; có bao nhiêu lần load authoritative source; người dùng thấy p95/p99 ra sao. Chúng phản ánh **ý nghĩa nghiệp vụ**.

Một physical HIT có thể vẫn là **logical STALE**. Ví dụ Redis trả payload Product v41, nhưng ứng dụng đã biết sourceVersion tối thiểu là v42; phải từ chối nó, không đếm là successful business HIT.

## 2. Định nghĩa từ vựng đo lường trước khi tạo dashboard

| Kết quả/sự kiện | Định nghĩa tại boundary | Đếm vào đâu? |
| --- | --- | --- |
| **LOOKUP** | Một lần hỏi một cache tier bằng logical key | `lookup_total` của tầng đó |
| **HIT** | Có value và đã qua kiểm tra validity của boundary | `lookup{result="hit"}` |
| **MISS** | Không có entry hợp lệ do chưa tồn tại/đã hết hạn theo provider | `lookup{result="miss"}` |
| **STALE_REJECTED** | Có bytes/value nhưng sai hard deadline/source revision/tenant/schema | `lookup{result="stale"}` riêng |
| **ERROR** | Timeout, connection failure, deserialize error, backend fault | `lookup{result="error"}` riêng |
| **BYPASS** | Chủ động không dùng cache theo policy/feature flag/security | `lookup{result="bypass"}` hoặc counter riêng |
| **LOAD_ATTEMPT** | Một loader bắt đầu tải authoritative source | `origin_load_started_total` |
| **LOAD_SUCCESS** | Loader hoàn thành hợp lệ | `origin_load_completed{result="success"}` |
| **LOAD_FAILURE** | Loader thất bại vì lỗi nguồn/timeout | `origin_load_completed{result="failure"}` |
| **REFRESH** | Làm mới value đã có theo policy | Counter refresh riêng nếu cần |
| **EVICTION_CAPACITY** | Entry bị loại vì giới hạn dung lượng/trọng số | `removal{cause="size"}` |
| **EXPIRATION** | Entry vượt expiry policy và bị loại/đánh dấu không hợp lệ | `removal{cause="expired"}`/logic riêng |
| **INVALIDATION** | Ứng dụng chủ động xóa để bảo vệ consistency | `invalidate_total` |
| **REPLACEMENT** | Value cũ bị thay bằng value mới | `removal{cause="replaced"}` nếu provider cho biết |

Các tên metric trong bài là **quy ước instrumentation minh họa**, không mặc định có trong Caffeine, Micrometer, Spring hoặc Redis. Tùy provider, một số nguyên nhân được gom hoặc chỉ nhận ra sau khi maintenance chạy.

### 2.1. Thống nhất “HIT” dùng để quyết định

Có thể lưu hai mức:

```text
storage_hit:
  provider trả object / Redis có bytes

valid_hit:
  identity/tenant/schemaVersion/sourceVersion/validUntil đều hợp lệ
  và quyền truy cập của caller được kiểm tra ở đúng boundary
```

Đối với dashboard hiệu quả và correctness, **valid HIT** thường đáng tin hơn. Đối với chẩn đoán backend memory, **storage HIT** vẫn có giá trị để biết số entry tồn tại.

### 2.2. ERROR không phải MISS

Một Redis GET timeout không chứng minh key không tồn tại. Nếu catch exception rồi trả `null` và ghi MISS:

- Hit rate bị giảm giả.
- Cache outage trông như eviction/cold start.
- Application có thể fallback database vô giới hạn.
- Incident khó được phát hiện.

Tách `HIT/MISS/STALE/ERROR/BYPASS` là ranh giới quan sát tối thiểu.

## 3. Vòng đời một cache entry và nơi các counters phát sinh

```mermaid
stateDiagram-v2
    [*] --> ABSENT
    ABSENT --> PRESENT: publish/load
    PRESENT --> PRESENT: lookup HIT
    PRESENT --> PRESENT: replace/refresh
    PRESENT --> EXPIRED: TTL/hard deadline tới hạn
    PRESENT --> EVICTED: capacity/weight pressure
    PRESENT --> INVALIDATED: explicit invalidation
    EXPIRED --> ABSENT: provider cleanup/read miss
    EVICTED --> ABSENT
    INVALIDATED --> ABSENT
    ABSENT --> PRESENT: reload
```

Đây là **sơ đồ logic**, không phải state machine bắt buộc ở mọi provider:

- Với Caffeine, expired entries có thể còn vật lý trong cấu trúc cho đến lần đọc/ghi/maintenance; đã không còn được xem là fresh.
- Với Redis, một key hết TTL có thể bị xóa bởi **lazy expiration** khi truy cập hoặc **active expiration** chạy nền.
- Eviction xảy ra do capacity/memory policy; một entry bị evict **trước TTL**.
- Explicit invalidation/`DEL` không phải expiration.
- Replacement/refresh có thể giữ key tồn tại nhưng thay value/sourceVersion.

**Một key bị xóa chỉ có một lần**, nhưng request ở các tầng có thể phát sinh nhiều sự kiện theo thời gian. Không suy “số MISS = số entry đã expire”.

## 4. Hit rate: công thức và bẫy mẫu số

Với một cache tier, giả sử chỉ tính các lượt lookup trả kết quả HIT/MISS hợp lệ:

\[
H = \frac{\text{hits}}{\text{hits}+\text{misses}}
\]

\[
M = 1-H
\]

Ví dụ:

```text
Caffeine L1:
  hits     = 8.000
  misses   = 2.000
  errors   = 0
  lookups  = 10.000

H_L1 = 8.000 / (8.000 + 2.000) = 80%
```

Nếu có 1.000 error, cần **báo error rate riêng**. Không tự chuyển errors thành misses rồi gọi hit rate là “tình trạng cache”; bản chất lỗi khác.

### 4.1. Khi mẫu số bằng 0

Một cache name không được gọi trong thời gian quan sát:

```text
hits=0, misses=0
```

Hit rate là **không xác định/N/A**, không phải 0% hay 100%. Dashboard có thể hiển thị “No data” hoặc có quy tắc toán học rõ; tránh biến mất traffic thành tín hiệu hiệu năng giả.

### 4.2. Không lấy average các hit-rate pod

Pod A:

```text
9.000 lookups, 8.100 hits -> 90%
```

Pod B:

```text
1.000 lookups, 100 hits -> 10%
```

Toàn fleet:

```text
(8.100+100) / (9.000+1.000) = 82%
```

Không lấy trung bình (90%+10%)/2 = 50% khi traffic khác nhau. **Cộng counters trước, rồi chia**; nếu dùng time-series, tổng `rate(hit)` và `rate(miss)` theo cùng cửa sổ.

## 5. Hit rate ở hai tầng Caffeine L1 và Redis L2

Giả sử một phút có 10.000 requests tới Spring:

```text
L1 lookups       10.000
L1 HITs           8.000
L1 MISSes         2.000

L2 lookups        2.000
L2 HITs           1.500
L2 MISSes           500
```

Các tỷ lệ đúng:

```text
L1 hit rate = 8.000 / 10.000 = 80%

L2 conditional hit rate
  = 1.500 / 2.000 = 75%

Overall cache-served rate
  = (8.000 + 1.500) / 10.000
  = 95%

Logical origin misses
  = 500 / 10.000 = 5%
```

Nếu xác suất HIT mỗi tầng trên đúng tập requests của tầng đó là `h1` và `h2`:

\[
H_{\text{overall}}=h_1+(1-h_1)h_2
\]

\[
P(\text{origin miss})=(1-h_1)(1-h_2)
\]

Đây là **mô hình đường đọc tuần tự** không có error/bypass/STALE, và mọi L2 MISS đều cần một logical origin lookup. Nó không tự nói số lệnh SQL thực tế.

### 5.1. Tại sao không cộng 80%+75%?

Vì mẫu số của Redis L2 **chỉ gồm 2.000 requests đã MISS L1**, không phải 10.000 requests ban đầu. 75% trên 2.000 là 1.500 HIT, tương đương 15% requests tới app.

### 5.2. CDN/browser làm thay đổi mẫu số thêm một lần nữa

Nếu CDN xử lý 90.000 requests và chỉ chuyển 10.000 requests tới Spring:

- App L1/L2 overall 95% vẫn chỉ nói về **10.000** requests tới app.
- Trên traffic client 100.000 requests, 90.000 CDN-served + 9.500 app-cache-served = 99.500 requests tránh nguồn theo ví dụ.
- Cần chú ý browser HIT có thể **không được ghi vào CDN logs**; client-side RUM hoặc network observation mới giúp hiểu thêm.
- Nếu request đã bị chặn bởi auth/gateway hoặc edge-specific failure, phải định nghĩa mẫu số chính xác trước khi tính.

## 6. MISS không đồng nghĩa LOAD

Một sai lầm phổ biến:

> “500 cache MISS nghĩa là database nhận 500 queries.”

Chưa chắc.

### 6.1. Những cơ chế làm lệch số đếm

- **Single-flight:** 500 callers MISS cùng key, chỉ một loader thực sự gọi nguồn.
- **Batch/MGET:** 100 logical misses có thể được xử lý bằng một batch query.
- **Negative cache:** HIT `NOT_FOUND` tránh nguồn nhưng không trả value FOUND.
- **Refresh-ahead:** có nguồn LOAD khi không có request MISS trực tiếp.
- **Retry:** một logical MISS có thể tạo nhiều source attempts.
- **Fallback:** lỗi Redis có thể kích hoạt source load dù không phải MISS.
- **Request canceled:** MISS nhưng chưa bắt đầu load do hết deadline.
- **Stale-while-revalidate:** một request nhận stale permitted value đồng thời kích hoạt background refresh.
- **Fan-out:** một logical request có thể truy cập nhiều cache keys và nhiều nguồn.

Do đó tách ít nhất:

```text
cache_lookup_total{tier,result}
origin_load_started_total{source,reason}
origin_load_completed_total{source,result}
origin_load_duration_seconds
singleflight_join_total{query_class}
refresh_started_total / refresh_completed_total
```

### 6.2. Tính “saved origin work” đúng

Một xấp xỉ đơn giản:

```text
estimated_saved_calls
≈ eligible_requests - observed_origin_loads
```

Chỉ có ý nghĩa khi **một request không cache tương ứng một source load**, không có batch/aggregations khác nhau và có baseline phù hợp. Trong production, có thể đo **origin QPS/CPU/IO trước–sau** theo cùng workload để đánh giá lợi ích thay vì tuyên bố mọi HIT đều tiết kiệm một query.

### 6.3. Load success/failure khác cache PUT success/failure

```text
Source load SUCCESS, Redis PUT ERROR
    -> Có kết quả nguồn hợp lệ cho request
    -> Source load success = 1
    -> Cache publish failure = 1

Source load ERROR
    -> Source load failure = 1
    -> Không được cache ERROR thành EMPTY result

Cache HIT, không gọi nguồn
    -> Source load = 0
```

Đếm đúng từng công đoạn giúp xác định lỗi nằm ở nguồn hay lớp cache publication.

## 7. Eviction, expiration và invalidation không phải một loại sự kiện

### 7.1. Eviction do dung lượng

Một cache có `maximumSize=1000` phải bỏ entry khi số entry/weight vượt policy. Provider chọn victim theo thuật toán, không nhất thiết entry cũ nhất.

**Tín hiệu:**

- Evictions do `SIZE` tăng nhanh.
- Hit rate giảm ở hot keys vì cache churn.
- Source LOAD tăng dù TTL còn dài.
- Heap/Redis capacity đạt ngưỡng.

### 7.2. Expiration do thời gian

Một entry vượt thời hạn:

```text
expireAfterWrite=60s
  -> 60s kể từ lần ghi/replace phù hợp

expireAfterAccess=60s
  -> 60s kể từ lần truy cập được provider tính

hard sourceValidUntil
  -> thời hạn nghiệp vụ gắn với snapshot nguồn
```

Expiration phản ánh **chính sách tuổi**, không chứng minh nguồn thực sự đã thay đổi.

### 7.3. Explicit invalidation

Một update Product v42 có thể gọi:

```java
cache.invalidate(productKey);
```

hoặc Redis `DEL key`. Đây là **chủ động vô hiệu hóa**, không phải expiration/size eviction. Nếu backend chỉ có counter tổng keys removed, cần app metric để biết nguyên nhân nghiệp vụ.

### 7.4. Replacement/refresh

Một loader hoặc writer có thể thay v41 bằng v42 **khi key vẫn tồn tại**. Đừng đếm replacement là MISS hoặc size eviction. Với refresh, có thể vẫn phục vụ snapshot cũ trong lúc loader mới chạy tùy provider; cần đo **refresh lag, sourceVersion và freshness**.

| Nguyên nhân | Đặc trưng | Hướng điều tra |
| --- | --- | --- |
| Size eviction | Working set vượt capacity | Value size, maxSize/maxWeight, admission |
| Expiration | Thời hạn policy/hard deadline | TTL, access/write pattern, source age |
| Explicit invalidate | Domain event/admin action | Write rate, event fan-out, lag |
| Replacement | Value mới cho cùng key | Refresh/update cadence, version races |
| Error/bypass | Không đọc được hoặc không được dùng cache | Backend health, policy, auth |
| Schema mismatch | Bytes có nhưng không decode được | Rolling deploy, serializer migration |

## 8. Caffeine CacheStats: các counters có sẵn

Caffeine cung cấp statistics qua `recordStats()`.

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.stats.CacheStats;
import java.time.Duration;

Cache<String, String> cache = Caffeine.newBuilder()
        .maximumSize(10_000)
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build();

String a = cache.get("SKU-123", key -> "Product v41");
String b = cache.get("SKU-123", key -> "Product v99");

CacheStats stats = cache.stats();

long hitCount = stats.hitCount();
long missCount = stats.missCount();
long loadSuccess = stats.loadSuccessCount();
long loadFailure = stats.loadFailureCount();
long evictions = stats.evictionCount();
long totalLoadNanos = stats.totalLoadTime();
double hitRate = stats.hitRate();
```

Với **đúng hai lời gọi `Cache.get`** trong ví dụ, nếu không có eviction/expiration hoặc cạnh tranh khác, có thể quan sát một MISS/load thành công và một HIT.

### 8.1. Ý nghĩa từng counter

| Caffeine CacheStats | Ý nghĩa thực tế |
| --- | --- |
| `requestCount()` | Số cache lookup được stats ghi nhận |
| `hitCount()` | Lookup provider trả entry |
| `missCount()` | Lookup provider không có entry hợp lệ |
| `hitRate()` | Tỷ lệ HIT theo provider counters; đọc semantics khi không có requests |
| `missRate()` | Tỷ lệ MISS theo provider counters |
| `loadSuccessCount()` | Số lần loading/refresh thành công được stats recorder ghi nhận |
| `loadFailureCount()` | Số lần loading/refresh thất bại được recorder ghi nhận |
| `totalLoadTime()` | Tổng thời gian loading theo nanoseconds trong stats |
| `averageLoadPenalty()` | Thời gian load trung bình được recorder tính |
| `evictionCount()` | Số removal được Caffeine xem là eviction |
| `evictionWeight()` | Tổng weight của entries bị evict khi có thông tin weight |

Các số liệu này **không phải business SLI** nếu code có validation ngoài cache, manual source calls hoặc các tầng khác.

### 8.2. Khi nào loadCount không phản ánh số source calls?

Ví dụ tự viết cache-aside:

```java
String value = cache.getIfPresent("SKU-123");
if (value == null) {
    value = source.load("SKU-123");
    cache.put("SKU-123", value);
}
```

`getIfPresent` ghi HIT/MISS, nhưng gọi `source.load` bên ngoài API loader của Caffeine; `loadSuccessCount()` **không tự biết** lần gọi đó. Nếu cần số lần nguồn được gọi, instrument ở `source.load`/repository boundary.

Tương tự, Redis L2 HIT rồi `cache.put` vào Caffeine không phải một Caffeine loader fetch từ DB.

### 8.3. Khi stats có thể bị đếm hai lần

Nếu code gọi `getIfPresent(key)` rồi trên MISS tiếp tục gọi `cache.get(key, loader)`, Caffeine có thể ghi **hai lần lookup** ở hai method. Trước khi giải thích hit rate, phải kiểm tra chính xác số lời gọi provider API và adapter behavior.

## 9. Caffeine RemovalCause: tách EXPIRED, SIZE và EXPLICIT

Một `evictionCount` tổng không cho biết entry mất vì đầy cache hay hết hạn. Caffeine cho phép quan sát removal cause qua listener:

```java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.RemovalCause;
import java.time.Duration;

Cache<String, ProductCard> cache = Caffeine.newBuilder()
        .maximumSize(5_000)
        .expireAfterWrite(Duration.ofSeconds(45))
        .recordStats()
        .removalListener((String key, ProductCard value,
                          RemovalCause cause) -> {
            // Instrument only low-cardinality cause, not key/value.
            telemetry.recordCacheRemoval(
                    "productById", "l1", cause.name());
        })
        .build();
```

`ProductCard` và `telemetry` là types/thành phần của ứng dụng; listener trên đây có mục đích minh họa.

Các nguyên nhân phổ biến:

| RemovalCause | Giải thích | Có phải eviction theo capacity? |
| --- | --- | --- |
| `SIZE` | Bị đẩy do giới hạn dung lượng/weight | Có |
| `EXPIRED` | Hết hạn theo expiry policy | Không |
| `EXPLICIT` | Gọi invalidate/remove chủ động | Không |
| `REPLACED` | Value cũ được thay | Không |
| `COLLECTED` | Entry key/value bị GC thu hồi nếu cache cấu hình weak/soft references phù hợp | Không phải size eviction |

**Caffeine `CacheStats.evictionCount()` có thể bao gồm các removals mà provider đánh dấu là eviction như expiration, size hoặc collected.** Để phân biệt nguyên nhân, dùng listener/metric cause riêng; không gắn nhãn mọi evictionCount là “cache đầy”.

### 9.1. Listener không phải synchronous audit log

Removal listener có thể được thực thi bất đồng bộ theo executor/provider configuration. Vì vậy:

- Callback không nhất thiết xảy ra ngay tại thời điểm deadline.
- Event có thể đến trễ so với user request.
- Không đặt network I/O blocking hoặc serialize payload lớn trong listener.
- Không dùng callback như guarantee để xóa bí mật ở mọi bản sao.
- Nếu telemetry pipeline mất sự kiện, đếm removal cause có thể thiếu.
- Không đặt raw cache key/value vào metric labels/traces.

Với nghiệp vụ cần audit invalidation chính xác, instrument **domain invalidation command/event** riêng thay vì dựa hoàn toàn vào local removal callback.

## 10. Expiration của Caffeine: thời gian hết hạn không phải thời gian cleanup

Một entry có `expireAfterWrite(30s)`:

```text
T0: PUT key=A
T+30s: vượt policy freshness
T+45s: không có read/write/maintenance
T+46s: lookup A -> MISS, cleanup có thể xảy ra
```

Từ T+30s, value đã hết hạn theo policy, nhưng điều đó **không có nghĩa `RemovalCause.EXPIRED` đã được gửi đúng T+30s**.

### 10.1. Các cơ chế kích hoạt cleanup

Caffeine thực hiện công việc bảo trì theo hoạt động cache và cơ chế scheduling đã cấu hình. Việc xác định thời điểm listener nhận EXPIRED phụ thuộc workload/executor/scheduler.

Do đó:

- Không lấy timestamp callback làm nguồn chân lý cho “entry hết hạn lúc nào”.
- Không tạo alert “expirationCount bằng 0 → TTL không hoạt động” nếu cache ít hoạt động.
- Test thời gian bằng ticker/controlled clock và cache operations thay vì `Thread.sleep` không ổn định.
- `estimatedSize()` là ước lượng; không bảo đảm phản ánh ngay mọi entry expired đang chờ cleanup.
- Không dùng `cleanUp()` trên mọi request chỉ để đếm expired entries; có thể làm overhead tăng.

### 10.2. ExpireAfterAccess và dữ liệu nóng

`expireAfterAccess(5m)` cho phép một hot entry được giữ khi có lượt truy cập liên tục. Nếu dữ liệu nguồn cần hard age ≤5 phút, **expireAfterAccess không đủ**. Cần `validUntil`/`sourceVersion` hoặc expiry policy có hard deadline.

### 10.3. RefreshAfterWrite khác ExpireAfterWrite

Với LoadingCache có `refreshAfterWrite`:

- Entry có thể đủ điều kiện refresh sau khoảng thời gian cấu hình.
- Một request có thể nhận value cũ trong lúc refresh đang tiến hành, tùy semantics/provider.
- Refresh có load thành công/thất bại mà không nhất thiết gây cache MISS.
- Nếu domain cho phép stale-while-refresh, theo dõi `refresh_started`, `refresh_failure`, `stale_served` và source age.
- Nếu refresh không được kích hoạt do không có traffic, `refreshAfterWrite` không tự có nghĩa refresh định kỳ mọi key đúng thời điểm.

**Phân biệt “entry đã đến tuổi refresh” với “entry bị expire và không được phục vụ”.**

## 11. Đo thời hạn nguồn, không chỉ TTL provider

Một value có thể giữ metadata:

```json
{
  "schemaVersion": 3,
  "sourceVersion": 42,
  "generatedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:01:00Z",
  "payload": {"sku": "SKU-123", "priceMinor": 1090000}
}
```

Cache backend có thể báo HIT cho key, nhưng application phải reject nếu:

- `now >= validUntil`.
- `sourceVersion` thấp hơn watermark/generation bắt buộc.
- `schemaVersion` không được hỗ trợ.
- Identity/tenant/visibility scope không khớp.
- Authorization của caller không cho phép.

### 11.1. Quan sát các quyết định application-level

```text
app_cache_lookup_total{
  cache="productById",
  tier="redis_l2",
  result="storage_hit"
}

app_cache_validation_total{
  cache="productById",
  reason="hard_ttl_expired"
}

app_cache_validation_total{
  cache="productById",
  reason="source_version_old"
}
```

Tên metric và label syntax trên là ví dụ thiết kế. Với một hệ đếm, nên định nghĩa rõ **một request được gắn bao nhiêu outcome** để tránh cộng double count: có thể dùng `provider.lookup` và `app.validation` là hai series tách biệt.

### 11.2. Remaining hard TTL qua L2 → L1

```text
L2 result generated at T0, valid until T0+60s.
Pod mới lấy Redis ở T0+55s.
```

Nếu Caffeine L1 cấp lại TTL 60s, L1 có thể phục vụ value quá tuổi nguồn 55 giây.

```text
remaining = max(0, validUntil - now)
l1_ttl = min(local_max_ttl, remaining)
```

Metrics nên có `hard_deadline_rejected_total`, `source_age_seconds` hoặc histogram theo nhóm cache, nhưng không gắn key/user vào labels.

## 12. Spring Cache: số liệu của annotation và provider có thể khác nhau

Spring `@Cacheable` sử dụng cache abstraction. Mỗi invocation có thể:

1. Bị skip caching vì `condition`.
2. Gọi cache provider lookup.
3. HIT → return cached value, **không gọi method body**.
4. MISS → thực thi method body và có thể put.
5. Bỏ put vì `unless` hoặc exception.
6. Tạo nhiều lookup nếu method có nhiều cacheNames/cache resolver.

### 12.1. Code ví dụ

```java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogReadService {
    private final CatalogRepository repository;

    public CatalogReadService(CatalogRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "productById",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductView product(String tenantId, String sku) {
        return repository.loadProduct(tenantId, sku);
    }
}
```

`CatalogRepository` và `ProductView` là application types; key nối dấu `:` chỉ an toàn nếu IDs được validate/encode để tránh delimiter collision. Với multi-tenant phải auth trước read method và value đúng scope.

### 12.2. Có thể lệch ở đâu?

- `condition=false`: method chạy nhưng provider không có LOOKUP. Không phải cache MISS.
- `unless=true`: method chạy sau MISS nhưng result không được lưu; lần sau có thể lại MISS.
- Exception: method ném lỗi; không được đếm như negative cache HIT.
- `this.product(...)` self-invocation trong proxy mode có thể bỏ qua interceptor.
- Cache adapter gọi `Cache.get` nhiều lần có thể sinh lookup counts nhiều hơn invocation counts.
- Một method có nhiều cacheNames có thể tạo nhiều provider requests.

Để đo business hit rate, instrument ở use-case/cache adapter hoặc xác minh actual provider semantics qua integration test.

### 12.3. Chú ý authorization

Đặt authorization/audit bắt buộc trong thân method `@Cacheable` có thể khiến chúng **không chạy khi HIT**. Security check cần ở tầng luôn thực thi; cache metrics cao không thể được xem là bằng chứng correctness.

## 13. Cấu hình Caffeine với Spring Boot/Micrometer

Một cấu hình minh họa khi dùng Spring Cache và Caffeine:

```yaml
spring:
  cache:
    type: caffeine
    cache-names:
      - productById
      - productSearchPage
    caffeine:
      spec: maximumSize=10000,expireAfterWrite=120s,recordStats
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
```

Cần dependencies/cấu hình Spring Boot Actuator, Micrometer registry/Prometheus exporter phù hợp và quyền truy cập endpoint. Không công khai `/actuator/metrics` hay `/actuator/prometheus` ra internet mà thiếu policy/segmentation.

### 13.1. Tên meters phụ thuộc version và binding

Micrometer thường hỗ trợ bind cache metrics như:

```text
cache.gets
cache.puts
cache.evictions
cache.size
cache.load ...
```

Nhưng **meter names, tags và availability khác nhau theo Micrometer/Spring Boot/provider/registry versions**. Không hardcode tên từ tài liệu lý thuyết rồi giả định chúng đã xuất hiện trong deployment.

Kiểm tra:

- Caffeine cache đã bật `recordStats()` hay chưa.
- Cache bean đã được tạo và registered với metrics binder.
- Cache names được cấu hình tĩnh hay tạo động sau khi binder chạy.
- Có nhiều CacheManager hoặc CompositeCacheManager không.
- Registry export/endpoint security có đúng không.
- Actuator endpoint cho thấy meters nào thật sự được bind.
- Có double instrumentation khi vừa dùng binder vừa tự thêm counters không.

### 13.2. Cache tạo động dễ không có metrics

Một `CaffeineCacheManager` tạo cache name sau thời điểm auto-binding có thể không có meters như các cache đã đăng ký sớm. Khi cần quan sát, nên khai báo cache names/caches rõ hoặc đăng ký metrics cho cache mới theo framework setup.

### 13.3. Cache manager khác nhau phải được phân biệt

Trong ứng dụng có cả Caffeine và Redis:

```text
cache_name=productById, provider=caffeine, tier=l1
cache_name=productById, provider=redis, tier=l2
```

Cùng tên cache không có nghĩa same object. Dashboard cần `provider/tier`; nếu không, dễ vô tình cộng hai lookup counters cho một logical request.

## 14. Tự instrument tại boundary bằng Micrometer

Khi dùng cache adapter có outcomes cụ thể, nên đo ở vị trí quyết định HIT/MISS/ERROR.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.concurrent.TimeUnit;

public final class CacheTelemetry {
    private final MeterRegistry registry;

    public CacheTelemetry(MeterRegistry registry) {
        this.registry = registry;
    }

    public void lookup(String cache, String tier, String result) {
        registry.counter(
                "app.cache.lookup",
                "cache", cache,
                "tier", tier,
                "result", result).increment();
    }

    public void originLoad(
            String source, String result, long elapsedNanos) {
        registry.counter(
                "app.cache.origin.load",
                "source", source,
                "result", result).increment();

        Timer.builder("app.cache.origin.duration")
                .tag("source", source)
                .tag("result", result)
                .publishPercentileHistogram()
                .register(registry)
                .record(elapsedNanos, TimeUnit.NANOSECONDS);
    }

    public void removal(String cache, String cause) {
        registry.counter(
                "app.cache.removal",
                "cache", cache,
                "cause", cause).increment();
    }
}
```

Điểm mạnh:

- Nhất quán tên, labels và result enum trong application.
- Giữ labels có cardinality thấp.
- Tách `result=error` khỏi `result=miss`.
- Đo duration nguồn độc lập với lookup.
- Thêm `sourceVersion`/hard deadline validity counters ở cùng adapter nếu cần.

Giới hạn:

- Đây là instrumentation **tự định nghĩa**; không tự xuất hiện nếu chưa gọi các methods.
- Tạo timer builder trên mỗi request có overhead; trong ứng dụng traffic lớn có thể pre-register meters theo fixed label combinations.
- `result` phải thuộc allowlist hữu hạn, không được gán raw exception messages.
- Nếu source load fail trước khi telemetry ghi, cần `try/finally`/catch phù hợp để không bỏ sót duration và failure.
- Không double count cùng event nếu Caffeine binder đã thu thập loại sự kiện đó với cùng mục đích.

## 15. Ví dụ adapter: phân biệt L1 HIT, L2 HIT, MISS và ERROR

Pseudocode kiến trúc:

```text
readProduct(tenant, sku):
    authorizeCaller(tenant, sku)
    key = canonicalKey(tenant, sku)

    local = caffeine.getIfPresent(key)
    if local != null:
        if valid(local, tenant, sku):
            count(l1, HIT)
            return local.value
        count(l1, STALE)
    else:
        count(l1, MISS)

    try:
        shared = redis.get(key)
        if shared == null:
            count(l2, MISS)
        else if valid(shared, tenant, sku):
            count(l2, HIT)
            populateL1WithRemainingDeadline(shared)
            return shared.value
        else:
            count(l2, STALE)
    catch RedisException:
        count(l2, ERROR)
        applyCircuitBreakerAndOriginBudget()

    result = singleFlight(key, () ->
        originBulkhead(authoritativeSource.load(key)))
    countOriginLoadOnlyForActualLoader()

    validateVersionAndDeadline(result)
    conditionalPublishL2AndL1(result)
    return result
```

Các hàm `valid`, `singleFlight`, `countOriginLoadOnlyForActualLoader` là pseudocode do ứng dụng phải triển khai.

### 15.1. Đếm ở nơi duy nhất và giữ mẫu số ổn định

Định nghĩa mỗi tier nhận **một outcome cuối** cho mỗi lookup theo protocol:

```text
l1: HIT | MISS | STALE | ERROR | BYPASS
l2: HIT | MISS | STALE | ERROR | BYPASS
```

Nếu một valid source result được phục vụ sau Redis ERROR, vẫn ghi **L2 ERROR**, không đổi thành MISS để dashboard đẹp hơn.

### 15.2. Security metrics không thay authorization

Nếu cached value sai tenant/schema, ghi `validation_rejected{reason="scope_mismatch"}` và không trả value. Đừng gắn tenant ID thật/user ID vào metric labels; nếu cần điều tra, dùng trace được phân quyền và redacted.

### 15.3. Bỏ qua hit rate khi error quá cao

Nếu Redis báo 99% HIT cho những calls thành công nhưng 40% calls timeout, service vẫn gặp vấn đề nghiêm trọng. Dashboard cần vẽ **lookup error rate** cạnh hit rate; không “tính hit trên các calls thành công rồi che thất bại”.

## 16. Redis INFO stats: đọc các bộ đếm đúng cách

Redis cung cấp counters tổng qua lệnh:

```redis
INFO stats
```

Những fields thường gặp:

```text
keyspace_hits:...
keyspace_misses:...
expired_keys:...
evicted_keys:...
total_commands_processed:...
instantaneous_ops_per_sec:...
```

Ý nghĩa:

| Field | Ý nghĩa gần đúng ở Redis server | Không nên suy ra |
| --- | --- | --- |
| `keyspace_hits` | Số lần lookup key thành công ở dictionary | App logical HIT hợp lệ của riêng một cache |
| `keyspace_misses` | Số lần lookup key không có | Số HTTP requests MISS hoặc DB loads |
| `expired_keys` | Số keys được Redis xóa vì expiration | Số keys vượt TTL đúng tại thời điểm deadline |
| `evicted_keys` | Số keys bị Redis loại vì memory eviction | Số keys bị `DEL` hoặc hết TTL |
| `total_commands_processed` | Commands Redis xử lý | Số logical cache reads |
| `instantaneous_ops_per_sec` | Tốc độ commands được server ước lượng | App QPS riêng một service |

Những counters này **thường là cumulative kể từ lần khởi động/counter reset**, và phạm vi là **một Redis server/node**, không phải một namespace/tier ứng dụng nếu nhiều services cùng dùng Redis.

### 16.1. Redis overall keyspace hit rate không phải cache hit rate của service

Nếu Redis cùng phục vụ:

- Product GET/SET từ service A.
- Session store từ service B.
- SET/ZSET và Lua scripts của service C.
- Queue hoặc counters từ service D.

`keyspace_hits/keyspace_misses` phản ánh tổng key lookups trong server. Không thể suy hit rate riêng `productById` nếu không có application-level instrumentation hoặc cache-namespace-aware exporter phù hợp.

### 16.2. Lấy rates từ counters thay vì xem giá trị tuyệt đối

Giả sử:

```text
T0: keyspace_hits=120000, keyspace_misses=30000
T1: keyspace_hits=122000, keyspace_misses=30500

delta HIT  = 2000
delta MISS = 500

Window HIT rate = 2000 / (2000 + 500) = 80%
```

Không lấy tỷ lệ của cumulative counters trên nhiều ngày để kết luận **5 phút gần nhất** ổn. Cần delta/rate theo window, đặc biệt khi cấu hình/workload vừa thay đổi.

## 17. Redis INFO keyspace, memory và TTL

```redis
INFO keyspace
INFO memory
INFO stats
TTL catalog:prod:product:SKU-123
PTTL catalog:prod:product:SKU-123
```

`INFO keyspace` có thể cho các dòng dạng:

```text
db0:keys=120000,expires=100000,avg_ttl=95000
```

Ý nghĩa:

- `keys`: số keys hiện có trong logical Redis database theo thống kê.
- `expires`: số keys có expiration metadata.
- `avg_ttl`: TTL trung bình ước lượng của keys có expiry, theo đơn vị Redis hiển thị (thường milliseconds).
- Không có nghĩa mỗi key đều sẽ tồn tại tới deadline.
- Redis Cluster phân chia keyspace theo nodes; cần quan sát đúng node/shard.

### 17.1. TTL/PTTL trả gì?

Theo Redis semantics thông dụng:

```text
TTL key = -2   -> key không tồn tại
TTL key = -1   -> key tồn tại nhưng không có expire
TTL key >= 0   -> còn thời gian, đơn vị giây

PTTL tương tự nhưng đơn vị milliseconds
```

Một value cache dùng để giảm tải nguồn mà **vô tình không có TTL** có thể tồn tại tới khi eviction/invalidation; nên có kiểm thử policy về `TTL=-1` cho các nhóm bắt buộc phải expire.

### 17.2. Lấy mẫu TTL an toàn

Không chạy `KEYS cache:*` trên production quy mô lớn chỉ để lấy TTL histogram. Các lựa chọn:

- Instrument remaining TTL ngay khi application PUT/GET.
- Lấy mẫu bounded các keys từ nguồn có kiểm soát.
- Dùng `SCAN` có rate limit cho điều tra khi cần, hiểu nó không phải snapshot và có duplicates.
- Phân tích `INFO keyspace` ở cấp node để phát hiện xu hướng.
- Không đưa raw sensitive keys lên dashboard/log.

### 17.3. Memory là phần quan trọng của expiration/eviction diagnosis

Theo dõi:

```text
used_memory
used_memory_peak
used_memory_rss
maxmemory
mem_fragmentation_ratio
evicted_keys
expired_keys
allocator / replication / AOF impacts theo topology
```

Không chỉ nhìn `used_memory/maxmemory`: Redis memory phụ thuộc allocator, replication/persistence buffers và chính sách `maxmemory`. Eviction có thể tăng trước khi operator nhìn thấy RAM OS “đầy”.

## 18. Redis expiration: lazy, active và các giới hạn quan sát

Khi `SET key value EX 60`:

- Key có deadline do Redis quản lý.
- Nếu key được truy cập sau deadline, Redis có thể xóa nó theo **lazy expiration**.
- Redis cũng chủ động tìm/xóa expired keys theo các vòng **active expiration**.
- Thời điểm `expired_keys` tăng là khi Redis thực hiện xóa, **không nhất thiết đúng giây key vượt TTL**.

### 18.1. Vì sao expired_keys không bằng số request MISS?

Một key có thể expire nhưng không ai truy cập lại. Một key được truy cập 100 lần sau khi đã bị xóa có thể tạo nhiều misses mà chỉ có **một key expiration**.

```text
T0: SET A EX 10
T+10s: A hết hạn
T+12s: Redis xóa A, expired_keys +1
T+13s: 100 GET A -> 100 misses
```

**Không tính “expiration rate = expired_keys / misses” như tỷ lệ nghiệp vụ phổ quát.**

### 18.2. Redis keyspace notifications

Redis có thể phát notifications cho một số sự kiện keyspace/keyevent khi cấu hình `notify-keyspace-events` phù hợp, ví dụ expired/evicted.

Nhưng:

- Pub/Sub notification **không phải durable event log**.
- Có thể mất khi subscriber disconnect/lag.
- Event expired phản ánh **xóa key**, không đảm bảo đúng deadline trên đồng hồ.
- Hệ Redis Cluster cần hiểu node/shard subscriptions.
- Bật quá nhiều notifications có chi phí.
- Không dùng notifications như nguồn duy nhất bảo đảm xóa dữ liệu, revoke permission hoặc business invalidation.

Nếu cần durable invalidation, dùng domain events/outbox hoặc cơ chế có retry/reconciliation theo SLA.

## 19. Redis eviction: đo memory pressure, không nhầm với TTL

Redis eviction phụ thuộc `maxmemory` và `maxmemory-policy`, ví dụ những nhóm policy như allkeys/volatile/noeviction tùy phiên bản/cấu hình.

### 19.1. Evicted_keys tăng gợi ý gì?

- Memory demand vượt budget và Redis đang phải thu hồi keys.
- Hot set bị cạnh tranh với one-off query results.
- TTL có thể quá dài đối với capacity.
- Payload có thể quá lớn.
- Một service khác cùng Redis node đang chiếm dung lượng.
- Keyspace có high cardinality hoặc không có TTL.

**Không kết luận đơn giản “TTL quá ngắn” từ `evicted_keys` cao**. Eviction và expiration khác nguyên nhân.

### 19.2. Khi eviction tăng nhưng HTTP p99 chưa xấu

Redis L2 có thể evict, nhưng Caffeine L1 vẫn nóng. Điều này có thể tạm che giấu nguy cơ:

- Pod mới khởi động sẽ MISS L1 và Redis, dồn sang DB.
- Redis failover/reshard có thể đổi hit distribution.
- Eviction làm origin LOAD tăng khi hot keys quay lại.

Giám sát **L2 eviction, L1 hit, origin QPS, cold pod load** cùng nhau; đừng chờ user-facing p99 xấu rồi mới hành động.

### 19.3. noeviction cũng có failure mode

Với policy không evict, Redis có thể từ chối một số write gây tăng memory khi đạt limit. Khi đó `evicted_keys` có thể thấp/0 nhưng **cache writes lỗi**. Cần theo dõi Redis command errors, write failures, memory và `maxmemory`, không coi “evicted_keys=0” là luôn khỏe.

### 19.4. Explicit DEL không phải eviction

`DEL key` vì ProductChanged cần được ghi nhận bởi **application invalidation counter**. Redis `evicted_keys` không phải nơi đếm việc xóa chủ động.

## 20. Counter reset, pod restart và Redis Cluster

Metrics loại counter thường là **đơn điệu trong vòng đời process**. Khi process restart, chúng có thể về 0; failover hoặc exporter reset cũng có thể thay series.

### 20.1. Dùng rate/increase có chú ý resets

Với Prometheus, ví dụ trên metric do ứng dụng/exporter cung cấp:

```promql
sum by (cache, tier, result) (
  rate(app_cache_lookup_total[5m])
)
```

`rate` được thiết kế để tính tốc độ counters qua cửa sổ và xử lý reset khi có đủ samples. Không lấy `value(now)-value(5m ago)` một cách ngây thơ qua restart rồi thấy số âm.

### 20.2. Redis Cluster: node nào đang được đo?

Mỗi Redis node/shard có:

- `keyspace_hits`/`keyspace_misses` riêng.
- `expired_keys`/`evicted_keys` riêng.
- Memory/CPU/commands riêng.

Khi aggregate toàn cụm:

- Phải biết node role, master/replica, traffic route.
- Không double count replication/internal commands như user cache operations.
- Reshard/failover có thể đổi phân bố keys và counters.
- Một shard bị hot không nhất thiết lộ rõ trong average toàn cluster.

Với một ứng dụng chỉ cần đo logical cache read, instrumentation ở **client adapter** thường đáng tin và dễ gắn cache name hơn là suy từ Redis server totals.

### 20.3. Caffeine per-pod stats cũng reset

Một `CacheStats` snapshot ở Pod A không theo cùng vòng đời Pod B. Khi rollout 30 pods:

- Hit rate tạm thời giảm vì pod mới lạnh.
- Tổng entries/evictions ở fleet thay đổi.
- Dashboard cần biết deployment/version/pod age nhưng tránh label cardinality không cần thiết.
- Có thể xây panel hit ratio theo canary vs stable deployment để phát hiện regression.

## 21. Histograms và percentiles: HIT tốt nhưng p99 vẫn xấu

Cache latency nên đo ít nhất ba đường:

```text
L1 HIT latency
L2 HIT latency (network + deserialize)
MISS latency (lookup + queue + source + publish)
```

Và đo **end-to-end request p95/p99**.

### 21.1. Ví dụ giá trị giả định

```text
L1 HIT:       0,2 ms
L2 HIT:       3 ms
Origin MISS:  200 ms
Hit overall:  95%
```

Mean có thể nhìn tốt, nhưng 5% requests trên đường 200 ms vẫn chi phối một số phân vị cao. Không tính p99 chung bằng cách cộng/trộn có trọng số hai p99 riêng; percentiles không cộng tuyến tính.

### 21.2. Theo dõi origin LOAD chứ không chỉ LOOKUP

Một dashboard hợp lý có:

- `cache.get.duration` p50/p95/p99 từng tier.
- `origin.load.duration` p50/p95/p99 theo nguồn.
- `origin.load.inflight` và bulkhead rejection.
- `cache.put.duration` và write error.
- `app.request.duration` p50/p95/p99.
- `db.connection.wait`, Redis connection/command wait.
- Event invalidation lag.

Nếu Redis HIT nhanh nhưng deserialize payload 2 MiB chậm, chỉ đo Redis command time sẽ bỏ sót chi phí thật.

### 21.3. Histogram có chi phí

Không bật high-cardinality histograms cho từng key. Chọn cache names/query classes hữu hạn, buckets phù hợp với SLO và sampling traces có kiểm soát. Nếu một metric không có traffic, dashboard phải thể hiện “no observations”, không coi nanoseconds 0 là p99 tốt.

## 22. Kiến trúc dashboard có ý nghĩa vận hành

Một dashboard cache tốt không chỉ có một biểu đồ hit rate.

### 22.1. Nhóm A — Tác động tới người dùng

- API QPS, success/error rate và p50/p95/p99.
- Cache-enabled vs baseline/canary request latency.
- Fraction requests served validly, stale fallback rate.
- Quan sát auth/tenant isolation và data correctness errors.

### 22.2. Nhóm B — Hiệu quả cache theo tier

- L1/L2/edge lookup outcomes và **conditional hit rates**.
- Overall origin-avoided ratio trên tập requests hợp lệ.
- Hit rate theo cache name/query class, không chỉ global.
- Distinct keys, hot-key skew, one-off rate và value size.
- Negative cache HIT vs positive HIT nếu nghiệp vụ cần.

### 22.3. Nhóm C — Sinh/mất entries

- Load success/failure/refresh QPS.
- Load latency, source inflight và coalesced waiters.
- Caffeine removal cause `SIZE`/`EXPIRED`/`EXPLICIT`.
- Redis `expired_keys`/`evicted_keys` rates.
- App invalidation total/lag và sourceVersion reject.
- Cache entry count/estimatedSize/memory/TTLs.

### 22.4. Nhóm D — Khả năng chịu lỗi

- Redis timeout/connection errors, circuit breaker state.
- Origin QPS/CPU/IO, JDBC pool wait.
- Stampede/bulkhead rejected/retry attempts.
- Cold start/warmup time.
- Load/refresh errors sau deployment.
- Replication/failover/cluster node health.

### 22.5. Nhóm E — Chi phí và quyền riêng tư

- Heap/GC, Redis memory/CPU/network, CDN egress/origin requests.
- Cache payload bytes và serialization overhead.
- Metrics label cardinality.
- Stale/permission/cross-tenant violations.
- Không đưa PII/raw keys vào logs, traces hoặc dashboard.

## 23. Ví dụ PromQL: tỷ lệ hit theo tầng

Giả sử ứng dụng export các metrics tự định nghĩa với tên sau khi Prometheus normalization là `app_cache_lookup_total`:

```promql
sum by (cache, tier) (
  rate(app_cache_lookup_total{result="hit"}[5m])
)
/
sum by (cache, tier) (
  rate(app_cache_lookup_total{result=~"hit|miss"}[5m])
)
```

**Điều kiện:** mỗi tier lookup được ghi một outcome và raw metric labels đúng như ví dụ. Với error/stale/bypass nhiều, vẽ các tỷ lệ đó **riêng**; không xem tỷ lệ trên success-only samples là overall availability.

### 23.1. Error rate

```promql
sum by (cache, tier) (
  rate(app_cache_lookup_total{result="error"}[5m])
)
/
sum by (cache, tier) (
  rate(app_cache_lookup_total{result=~"hit|miss|stale|error"}[5m])
)
```

### 23.2. Logical stale-rejection rate

```promql
sum by (cache, tier) (
  rate(app_cache_lookup_total{result="stale"}[5m])
)
/
sum by (cache, tier) (
  rate(app_cache_lookup_total{result=~"hit|miss|stale|error"}[5m])
)
```

### 23.3. Đếm actual source loads

```promql
sum by (source, result) (
  rate(app_cache_origin_load_total[5m])
)
```

Với LOAD, nhớ tách attempt, completion, success/failure; không dùng một series vừa ghi start vừa ghi completion khiến số liệu bị đếm đôi.

### 23.4. Tránh chia cho 0

Khi mẫu số bằng 0, panel nên biểu thị N/A/không có traffic. PromQL có thể xuất NaN/không có series tùy phép toán; **đừng dùng thủ thuật thay bằng 100%** khiến người vận hành tưởng cache hoạt động tuyệt vời.

## 24. SLI/SLO và cảnh báo: tránh “HIT < 90% là báo động”

Một cache hot product và một cache arbitrary search query có khả năng tái sử dụng khác nhau. Không thể đặt cùng một “hit rate target 90%” cho mọi cache.

### 24.1. SLI hữu ích

| SLI | Ý nghĩa | Cần phân biệt |
| --- | --- | --- |
| Valid cache-served ratio | Trả dữ liệu hợp lệ không gọi nguồn | Scope/TTL/version đúng |
| Cache lookup error rate | Lỗi backend/decoder | Khác MISS |
| Origin load rate | Áp lực thực tới nguồn | Refresh/retries/single-flight |
| API latency p95/p99 | Tác động đến người dùng | Bao gồm cache & queue |
| Stale-served ratio | Phục vụ dữ liệu vượt SLA | Stale rejected khác stale served |
| Invalidation lag | Source commit đến khi các tầng thấy thay đổi | Nhiều pods/edge |
| Eviction pressure | Thải entries vì memory | Size vs TTL expiry |
| Load failure ratio | Source load failures | Không bao gồm provider cache miss |
| Redis memory headroom | Capacity còn lại | Eviction/noeviction behavior |
| Negative-cache correctness | NOT_FOUND không che CREATE/revoke | TTL/invalidations |

### 24.2. Cảnh báo theo nguyên nhân và hậu quả

Một số ví dụ điều kiện **cần hiệu chỉnh theo baseline**:

- Redis error rate tăng **và** origin QPS tăng mạnh.
- L1 HIT giảm đột ngột ngay sau deploy, đi kèm DB pool wait.
- Caffeine SIZE removals tăng, memory gần budget, origin LOAD tăng.
- Redis eviction rate tăng trên một shard và L2 hit giảm.
- Load failure hoặc p99 nguồn tăng khi cache churn.
- Invalidation lag vượt business freshness budget.
- Stale-served hoặc cross-tenant violation xuất hiện (ưu tiên correctness/security).
- Error budget cho API bị tiêu nhanh hơn SLO cho phép.

Không đặt ngưỡng “expired_keys quá cao ⇒ lỗi” không có context; một workload TTL ngắn và traffic lớn có thể expire đúng thiết kế.

### 24.3. Alert phải hướng người vận hành đến hành động

Một alert tốt gợi ý:

```text
Triệu chứng: origin QPS tăng x4 trong 10 phút.
Liên quan: L2 errors tăng, L1 stable.
Khả năng: Redis degraded -> nhiều fallback.
Hành động: kiểm tra Redis nodes/client timeouts,
           kích hoạt source limiter, kiểm tra circuit breaker.
```

Không bắt người trực tìm nguyên nhân từ 50 panels không được tổ chức.

## 25. Chẩn đoán HIT thấp: đừng tăng TTL ngay

Một hit rate thấp có nhiều nguyên nhân:

| Quan sát đi kèm | Giả thuyết | Hướng thử |
| --- | --- | --- |
| Distinct keys rất cao, mỗi key một request | Workload one-off | Admission policy, không cache mọi query |
| Nhiều raw URL variants tương đương | Key không canonical | Chuẩn hóa filter/sort/default |
| Caffeine SIZE removals tăng | Capacity quá nhỏ hoặc values lớn | Weight/heap profiling, hot-set size |
| EXPIRED removals tăng và lặp read cách TTL | TTL quá ngắn so với reuse | Điều chỉnh trong freshness SLA |
| Invalidation QPS rất lớn | Writes làm cache luôn lạnh | Narrow invalidation, versioned groups |
| Redis evicted_keys tăng | Memory pressure/other services | Maxmemory, shard, payload, namespace |
| Deployment/pod churn cao | L1 liên tục cold | Redis L2, rollout/warmup, per-pod age |
| Cache ERROR cao | Backend sự cố | Circuit, timeout, client pool, health |
| Spring `@Cacheable` không intercept | Self-invocation/config sai | Integration test proxy/bean |
| Rất nhiều `condition=false` | Cache được bypass chủ động | Đo bypass, review policy |
| Negative result không cache | Requests nonexistent lặp | Negative TTL nếu domain cho phép |
| Query result lớn, TTL ngắn | Chi phí PUT lớn ít reuse | Selective caching hoặc tối ưu nguồn |

### 25.1. Thứ tự chẩn đoán

1. Có đủ LOOKUP samples không?
2. Errors/STALE/BYPASS tăng hay MISS thật tăng?
3. Tầng nào có miss? L1, L2, CDN?
4. Entry mất vì capacity, expiration, invalidation hay process restart?
5. Query key reuse có thật không?
6. Source version/TTL có buộc hết hạn đúng SLA không?
7. Tuning có làm source QPS/latency tốt hơn mà không tạo stale không?

**Không kéo dài TTL chỉ để hit rate đẹp** khi dữ liệu giá, quyền hoặc trạng thái nghiệp vụ có yêu cầu độ mới nghiêm.

## 26. Hit rate cao nhưng hệ thống vẫn có thể tệ hơn

### 26.1. HIT cao, payload quá lớn

Redis trả 1 MiB JSON cho nhiều requests; SQL query nguồn chỉ vài ms nhưng Redis GET + network + decode + heap allocation làm p99 tăng. Hit rate cao không chứng minh chi phí tổng thấp.

### 26.2. HIT cao, value stale

Một Caffeine entry dùng `expireAfterAccess` và luôn được đọc có thể sống rất lâu dù nguồn đã cập nhật. `HIT=99%` là chỉ số kỹ thuật đẹp nhưng **freshness SLO thất bại**.

### 26.3. HIT cao, quyền bị bỏ qua

`@Cacheable` method kiểm tra authorization trong thân method bị skip trên HIT, dẫn tới rò rỉ dù API trả 200 nhanh. Metrics cache không chứng minh an toàn.

### 26.4. HIT cao, cache chỉ phục vụ subset nhỏ

90% user requests đã được CDN phục vụ, Spring chỉ nhận 10%. Redis HIT 99% trên subset đó không nói gì về frontend latency hay origin bytes nếu response build tốn CPU ngoài Redis.

### 26.5. HIT cao, LOAD failures bị ẩn

Một custom adapter catch timeout và trả stale fallback không được phép nhưng ghi HIT. Phải instrument **logical stale-served** và policy outcome, không dùng “provider returned value” làm kết quả cuối cùng.

## 27. Load duration, queue wait và cache stampede

Một request MISS có thể gồm:

```text
Cache L1 lookup:          0,2 ms
Cache L2 lookup:          2,0 ms
Single-flight wait:     120,0 ms
Origin bulkhead wait:     0,0 ms (follower không acquire)
Source load:             50,0 ms (chỉ loader)
Serialization:            1,0 ms
```

Nếu chỉ đo duration bên trong loader, phần lớn người dùng vẫn chờ 120 ms mà dashboard “load 50 ms” không giải thích được.

### 27.1. Metrics nên tách

- `singleflight_join_total`.
- `singleflight_wait_duration_seconds`.
- `origin_load_attempt_total`.
- `origin_load_inflight`.
- `bulkhead_rejected_total` và `bulkhead_wait_duration_seconds`.
- `source_execution_duration_seconds`.
- `cache_write_duration_seconds` và failures.
- End-to-end API latency.

### 27.2. Cùng key vs nhiều key

Khi 1.000 requests cùng key MISS:

- Caffeine `Cache.get(key, loader)` có thể coalesce loader trong một instance.
- Nhiều pods vẫn có thể sinh nhiều loaders nếu Redis L2 cũng MISS.
- Origin LOAD có thể nhỏ hơn MISS nhiều lần.
- Waiter count có thể cao và tạo queue/caller pressure.

Khi 1.000 requests **mỗi request key khác**, single-flight không giúp; cần origin concurrency/rate limit và query admission.

### 27.3. Thời điểm LOAD bị lỗi

Ghi failure count và duration khi loader throw/timeout. Đừng cache exception thành “NOT_FOUND” trừ khi domain có explicit negative result từ authoritative source.

## 28. Negative caching và kết quả rỗng cần metric riêng

`NOT_FOUND` từ nguồn có thể được cache ngắn để tránh request lặp tới ID không tồn tại. Nhưng không nên gộp các outcomes sau:

```text
FOUND
NOT_FOUND
EMPTY_QUERY_RESULT
FORBIDDEN
SOURCE_TIMEOUT
CACHE_ERROR
BULKHEAD_REJECTED
```

### 28.1. Có thể quan sát những gì?

- `negative_cache_hit_total`: những request được phục vụ bằng marker NOT_FOUND hợp lệ.
- `negative_cache_miss_total`: marker không tồn tại.
- `negative_cache_created_total`: source xác nhận NOT_FOUND.
- `negative_cache_invalidated_total`: CREATE/RESTORE hoặc TTL.
- `source_error_total`: timeout/error, **không được ghi thành negative cache**.

### 28.2. Negative HIT cao chưa chắc tốt

Một endpoint liên tục truy vấn random IDs có thể đạt nhiều negative cache entries nhưng ít reuse; memory churn tăng và Redis eviction đẩy hot values. Cần đo **negative key reuse, rate, TTL và cardinality**.

### 28.3. Security boundary

FORBIDDEN không tự đồng nghĩa NOT_FOUND. Nếu hai users có quyền khác nhau, shared negative marker thiếu principal/visibility scope có thể lộ existence hoặc che dữ liệu hợp lệ. Metrics không được ghi raw user/resource IDs trong labels.

## 29. Theo dõi invalidation và dữ liệu cũ ghi đè

Một timeline:

```mermaid
sequenceDiagram
    participant A as Loader A
    participant DB as Source DB
    participant W as Writer
    participant C as Redis/Caffeine
    A->>DB: Read Product v41
    DB-->>A: Snapshot v41
    Note over A: A chậm xử lý
    W->>DB: Commit Product v42
    W->>C: Invalidate/publish v42
    A->>C: Put v41 muộn
    Note over C: Nếu unconditional put, cache có thể lùi v41
```

Metrics nên tách:

- `domain_change_committed_total`.
- `cache_invalidation_event_received_total`.
- `cache_invalidation_applied_total`.
- `cache_invalidation_failed_total`.
- `cache_invalidation_lag_seconds`.
- `cache_publish_rejected{reason="older_source_version"}`.
- `cache_stale_rejected_total`.
- `cache_stale_served_total` nếu policy cho phép và cần audit.

### 29.1. Version regression không được suy chỉ từ hit rate

Caffeine/Redis provider HIT không biết `sourceVersion`; application phải validate. Khi một key đã bị DEL, value version nằm **chỉ trong key đã mất** không đủ chống stale resurrection, có thể cần generation/watermark/tombstone.

### 29.2. Event lag và độ mới

Với transactional outbox, đo delay:

```text
DB commit timestamp -> outbox dispatch
dispatch -> invalidation consumer receive
receive -> Redis/L1/edge apply
apply -> reader thật sự nhìn version mới
```

Chỉ đo thời gian consumer nhận event chưa chứng minh **tất cả pods** đã invalidated. SLO freshness có thể cần kiểm tra bằng synthetic probes/canary read, version-aware sampled validation hoặc test chủ động.

### 29.3. Expiration không thay invalidation

Ngay cả khi TTL 30 giây, một permission revoked cần hiệu lực ngay không được chỉ trông vào `expired_keys` tăng sau 30 giây. Expiration là fallback giới hạn stale theo policy, không phải nguồn chân lý về authorization.

## 30. Đo lợi ích kinh tế thay vì theo đuổi HIT tuyệt đối

Cache tiết kiệm công việc nguồn nhưng thêm chi phí:

```text
Source calls avoided
+ Origin CPU/IO latency saved
- Cache lookup/network/serialization cost
- Cache writes + memory + eviction/GC
- Invalidation/refill/refresh costs
- Operational complexity
```

### 30.1. Ví dụ workload giả định

```text
Requests:                 1.000/s
Cache HIT:                   40%
HIT path cost:               2 ms
MISS path cost:            100 ms
Optimized SQL without cache: 12 ms
```

Mean cache:

```text
T_cache = 0,40×2 + 0,60×100 = 60,8 ms
```

Không cache, query tối ưu: khoảng **12 ms** theo giả định. Hit rate 40% chưa đủ để cache-only thắng về latency trung bình trong ví dụ, chưa tính memory/invalidation.

Đổi lại với 50.000 QPS và cùng 100 hot keys, cache có thể tiết kiệm rất nhiều nguồn dù query từng lần đã tối ưu; phải đo cả origin capacity.

### 30.2. Một dashboard chi phí tối thiểu

- Origin calls/s, DB CPU/IO và connection wait.
- Cache tiers read/write QPS, memory, network bytes.
- API p95/p99 và error/retry rates.
- Value bytes p50/p95 và số keys/cardinality.
- Invalidation/expiration/eviction, refresh overhead.
- Stale/permission correctness.
- Chi phí Redis/compute/CDN theo đơn vị usage nếu có.

Không dùng hit rate như KPI duy nhất cho việc “cache có đáng tiền”.

## 31. Kiểm thử metrics của Caffeine với ticker điều khiển

Kiểm thử `Thread.sleep(10000)` dễ chậm và flaky. Caffeine hỗ trợ ticker giúp mô phỏng thời gian:

```java
import static org.junit.jupiter.api.Assertions.*;
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import java.time.Duration;
import java.util.concurrent.atomic.AtomicLong;
import org.junit.jupiter.api.Test;

class CacheStatsTest {
    @Test
    void countsMissHitAndTimeExpiry() {
        AtomicLong nowNanos = new AtomicLong();

        Cache<String, String> cache = Caffeine.newBuilder()
                .ticker(nowNanos::get)
                .expireAfterWrite(Duration.ofSeconds(10))
                .recordStats()
                .build();

        assertEquals("v1",
                cache.get("A", key -> "v1"));   // MISS + LOAD
        assertEquals("v1",
                cache.get("A", key -> "v2"));   // HIT

        assertEquals(1, cache.stats().missCount());
        assertEquals(1, cache.stats().hitCount());
        assertEquals(1, cache.stats().loadSuccessCount());

        nowNanos.set(Duration.ofSeconds(11).toNanos());

        assertNull(cache.getIfPresent("A"));    // Expired -> MISS
        cache.cleanUp();                         // Drain maintenance

        assertEquals(2, cache.stats().missCount());
    }
}
```

### 31.1. Điều test này không khẳng định

- Không xác nhận callback EXPIRED được gửi đúng tại giây thứ 10.
- Không bảo đảm mọi Caffeine build/version có cùng thứ tự listener scheduling.
- Không kiểm tra Redis/HTTP/Spring interceptor.
- Không khẳng định nguồn được tải lần thứ hai; sau `getIfPresent` trả `null`, ví dụ chưa gọi loader mới.
- Không kiểm tra `RemovalCause.SIZE`, phải có test capacity riêng.

### 31.2. Test eviction theo size

Để kiểm tra `SIZE`, tạo cache có maxSize nhỏ, đưa nhiều keys vào và gọi `cleanUp()`; nhưng eviction policy của Caffeine không mặc định FIFO. Test nên kiểm tra **capacity/removal cause có xảy ra theo điều kiện đủ**, không assert một key cụ thể chắc chắn bị đẩy.

Nếu listener async, chờ event bằng synchronization có timeout thay vì `Thread.sleep` tùy ý.

## 32. Integration test: Spring Cache, Redis và multi-tier

### 32.1. Đường Spring proxy

- Lấy `@Cacheable` bean từ Spring `ApplicationContext`.
- Call hai lần cùng key; verify repository invocation count.
- Kiểm tra provider counters được ghi khi `recordStats` bật.
- Thử `condition=false` và `unless=true` để thấy số requests khác nhau.
- Thử self-invocation để minh họa interceptor bị bypass khi dùng proxy mode thông thường.
- Auth/authorization trên HIT vẫn chạy khi thiết kế đúng.

### 32.2. Redis lookup và TTL

- `SET key EX`, xác nhận `PTTL` dương gần expected range.
- Sau expiry, `GET` MISS; không đòi `expired_keys` tăng đúng thời điểm wall-clock.
- `DEL` chủ động không bị gán label EXPIRED.
- Dưới maxmemory test sandbox, mô phỏng eviction và đọc `evicted_keys` theo node.
- Redis timeout phải ghi ERROR, không MISS hoặc NOT_FOUND.
- Phục hồi sau reconnect không làm reset app-level sourceVersion policy.

### 32.3. Multi-tier readback

Với 100 requests mẫu, bảo đảm:

```text
L1 HIT               70
L1 MISS              30
L2 HIT trên MISS     24
L2 MISS               6
Overall cache served 94
Origin logical misses 6
```

Kiểm tra `origin_load_started` có thể **không bằng 6** nếu single-flight/batch/refill; test phải dựa vào protocol thực tế. Không tự động cố ép mọi số đếm bằng nhau.

### 32.4. Stale rejection

- Redis trả envelope có `validUntil` quá khứ → storage HIT nhưng logical STALE.
- SourceVersion thấp hơn watermark → reject, không phục vụ stale.
- L2 value chỉ còn 2 giây deadline → L1 không được cấp TTL mới 60 giây.
- Cache schema/version sai → decode error/validation rejection riêng.
- Tenant mismatch → security reject, không thành valid HIT.

## 33. Ma trận cảnh báo và fault injection

| Kịch bản | Tín hiệu cần thấy | Kết quả mong muốn |
| --- | --- | --- |
| Pod Caffeine mới khởi động | L1 MISS tăng, L2 HIT có thể tăng | Origin QPS trong budget |
| L1 maximumSize giảm 10× | SIZE removal tăng | Nhìn thấy cache churn, đánh giá memory |
| TTL giảm từ 120s xuống 10s | EXPIRED/LOAD tăng theo workload | Freshness tốt hơn, source cost được biết |
| Redis maxmemory pressure | `evicted_keys` tăng | Alert capacity, không nhầm TTL |
| Redis timeout 100% | ERROR tăng, không giả MISS | Circuit/bulkhead/fallback bảo vệ nguồn |
| Redis noeviction memory full | Write error tăng | Không đòi evicted_keys phải tăng |
| 1.000 callers cùng key | Single-flight joins tăng | Origin actual load nhỏ hơn callers |
| 1.000 distinct keys | Source concurrency tăng tới cap | Backpressure, không quá tải |
| Source errors | Load failure counter tăng | Không cache ERROR thành EMPTY |
| Expired key chưa được truy cập | Có thể chưa có callback | Không gắn SLO vào callback time |
| Manual ProductChanged invalidation | Invalidation event tăng | Không ghi nhầm là expiration |
| Loader v41 put sau v42 | Publish rejected/old-version metric | Không phục vụ stale |
| Permission revoked | Auth denied trên cached value | Không leak dù cache HIT |
| CDN header sai `public` | Security test fail | Stop/purge shared caching |
| L2 TTL near zero copied L1 | Logical validation/hard TTL | Không kéo dài source age |
| Schema rollout old/new pods | Decode/validation counters | Fail-safe, migration rõ |
| Cache metrics exporter restart | Counter reset handled | Rates đúng, không báo âm |
| Redis Cluster reshard | Per-node skew quan sát | Fleet tổng được hiểu đúng |
| High-cardinality filters | Distinct keys ↑, HIT ↓ | Selective admission/query optimization |
| Queue/connection wait tăng | Source/load p99 ↑ | Origin limiter/tuning |

### 33.1. Fault injection phải đo hệ quả

Không đủ chỉ xác nhận “Redis timeout xảy ra”. Cần đo:

- Cache ERROR, retries, source QPS/latency.
- Active origin loads, bulkhead rejection.
- API p95/p99, 5xx/503 và user-impact.
- Recovery time khi Redis trở lại.
- Có phục vụ stale/forbidden data hay không.
- Metrics có bảo toàn phân loại outcomes không.

## 34. Runbook chẩn đoán khi cache hit rate bất ngờ giảm

Giả sử `productById` L1 hit rate từ 92% xuống 54% trong 10 phút:

**Bước 1 — Xác thực metric.** Cùng cacheName? Provider bind có bị reset? Pod count tăng? Có config `recordStats` thay đổi? LOOKUP denominator có ổn?

**Bước 2 — Kiểm tra error vs MISS.** Nếu Redis error tăng, đây là backend incident. Nếu Caffeine misses tăng nhưng Redis HIT ổn, có thể L1 cold/eviction/TTL.

**Bước 3 — So eviction và expiration.** `RemovalCause.SIZE` tăng → xem capacity/entry sizes. `EXPIRED` tăng → xem TTL/access pattern. Explicit invalidation tăng → xem write rate/event fan-out.

**Bước 4 — Xem key reuse.** Query parameter change, schema key version, locale/tenant scope hoặc rolling deployment có tạo keys mới không? Không rút gọn key chỉ để tăng hit rồi làm cross-tenant leak.

**Bước 5 — Xem source.** Origin LOAD QPS/latency, DB pool wait và CPU có tăng? Nếu single-flight vẫn hoạt động, MISS tăng không nhất thiết tăng origin calls tương ứng.

**Bước 6 — Kiểm tra correctness.** Có sourceVersion/validUntil mismatch? Không “sửa” hit rate bằng cách bỏ validation hoặc tăng TTL vô hạn.

**Bước 7 — Can thiệp có kiểm soát.** Tăng capacity, điều chỉnh admission/TTL trong SLA, sửa canonical key, deploy Redis L2 hoặc tối ưu SQL. So sánh trước–sau bằng cùng workload.

### 34.1. Runbook khi `evicted_keys` Redis tăng

1. Kiểm tra Redis node/shard, role và `maxmemory-policy`.
2. Theo dõi `used_memory`, `used_memory_peak`, RSS, fragmentation.
3. Xác định service/cache namespace tạo write/large values.
4. Xem TTL=-1, high-cardinality queries, negative cache bùng nổ.
5. Kiểm tra hot key churn và L2 hit changes.
6. Xem origin QPS/cold pod behavior.
7. Giảm payload, admission, TTL trong SLA, thêm capacity/shards nếu phù hợp.
8. Đảm bảo control state/generation không bị eviction làm sai correctness.

### 34.2. Runbook khi `expired_keys` tăng

1. Đây có phải TTL policy bình thường không?
2. Workload gần đây có thêm nhiều unique keys không?
3. App có đang liên tục PUT lại entry TTL ngắn không?
4. Cache hit và origin LOAD có xấu đi không?
5. Event invalidation/source freshness yêu cầu TTL ngắn không?
6. Đừng tăng TTL nếu điều đó làm phục vụ giá/quyền stale.

## 35. Những ngộ nhận thường gặp

| Ngộ nhận | Hiểu đúng |
| --- | --- |
| “Cache hit rate 95% là hệ thống tốt” | Cần p95/p99, origin QPS, memory, freshness và security |
| “Redis keyspace_hits là HIT riêng service của tôi” | Là Redis server/node lookups của nhiều clients |
| “L1 80% + L2 75% = 155%” | Mẫu số khác; overall 95% trong ví dụ |
| “500 MISS = 500 DB queries” | Single-flight, batch, retries, refresh làm khác |
| “Cache LOAD là Redis SET” | Source loading và cache publishing là hai bước |
| “EvictionCount của Caffeine chỉ là SIZE” | Có thể gồm nhiều causes được provider xem là eviction |
| “Expired callback đúng tại giây TTL hết” | Cleanup/notification có thể trễ |
| “expired_keys là số keys vừa đến deadline” | Đếm keys thực sự bị Redis xóa do expiry |
| “evicted_keys gồm cả DEL và TTL” | Eviction là memory-driven, khác expire/DEL |
| “Redis TTL=-1 nghĩa đã hết hạn” | -1 là key có tồn tại nhưng không có expire |
| “HIT physical luôn là valid HIT” | Có thể stale, sai tenant/schema/version |
| “@Cacheable luôn gọi method body” | HIT có thể bypass method body |
| “Caffeine recordStats tự đo mọi source calls” | Manual load ngoài API loader không được tự ghi |
| “Redis INFO keyspace thay ứng dụng instrumentation” | Không biết cache name/tenant/business validity |
| “Không có EXPIRED event nên không có expiration” | Có thể chưa maintenance/cleanup |
| “Tăng TTL luôn tăng hiệu quả đúng” | Có thể làm stale giá/quyền, vi phạm SLA |
| “Cache lỗi là MISS” | ERROR khác key không tồn tại |
| “Negative NOT_FOUND là ERROR” | Negative result là kết quả nguồn hợp lệ khác timeout |
| “Counter giảm sau restart là giảm traffic” | Counters reset; tính rate/increase |
| “Average pod hit rate là fleet hit rate” | Phải cộng hits/requests trước |
| “Một high-cardinality key làm metric label tốt hơn” | Có thể nổ time-series và lộ PII |
| “Single-flight giải quyết mọi stampede” | Chỉ coalesce same-key, không nhiều keys khác nhau |
| “CDN HIT xuất hiện trong Spring actuator” | CDN HIT không tới Spring |
| “Timeout Redis = NOT_FOUND” | Lỗi hạ tầng, không được cache kết quả âm giả |
| “TTL L1 thấp hơn L2 nên chắc đúng” | L1 copy value cũ vẫn có thể kéo dài source deadline |
| “Eviction=0 nghĩa memory khỏe” | noeviction có thể dẫn tới write failures |
| “Tối ưu HIT cần bỏ sourceVersion validation” | Không được đánh đổi correctness |

## 36. Checklist đưa cache observability vào production

1. Đã định nghĩa `HIT/MISS/STALE/ERROR/BYPASS` bằng contract rõ?
2. Có tách provider physical HIT và application logical HIT?
3. Có metrics theo `cache_name`, `tier`, `provider`, `result` với label cardinality thấp?
4. Có đo `origin_load_started/completed` độc lập khỏi MISS?
5. Có đo single-flight joins/waiters và refresh?
6. Có ghi duration của Redis GET, decode, source load, cache PUT, end-to-end request?
7. Caffeine đã `recordStats()` và caches đã bind metrics?
8. Có removal cause `SIZE/EXPIRED/EXPLICIT/REPLACED` nếu cần?
9. Có hiểu Caffeine lazy cleanup và listener timing?
10. Có quan sát Redis `keyspace_hits/misses` đúng node và không nhầm thành service-level?
11. Có `expired_keys/evicted_keys` rate, `maxmemory`/`used_memory`/RSS và write errors?
12. Có giám sát TTL=-1 ngoài policy và hard source deadline?
13. Có tính L1 conditional, L2 conditional và overall hit đúng mẫu số?
14. Có phân biệt browser/CDN traffic không đến backend?
15. Có per-pod/fleet ratios bằng tổng counts và resets?
16. Có metrics cho negative cache và source errors riêng?
17. Có đo invalidation lag, sourceVersion publish rejection và stale served?
18. Có origin QPS/CPU/DB connection pool wait để đo công việc được tiết kiệm?
19. Có dashboard hot vs long-tail queries, payload bytes và admission?
20. Có SLO correctness/security độc lập với hit rate?
21. Có test lỗi Redis, L1 cold, memory pressure, time expiry và stampede?
22. Có test Spring proxy/self-invocation và annotation condition/unless?
23. Có data privacy review: không log raw keys/tokens/PII trong metrics/traces?
24. Có alert gắn với runbook cụ thể, không chỉ threshold HIT cố định?
25. Có thể tắt cache/bypass an toàn nếu observability phát hiện stale vi phạm?
26. Có baseline/canary trước khi thay TTL/capacity/serializer?
27. Có đủ synthetic checks để phát hiện cache HIT trái quyền hoặc sai tenant?

## 37. Bài tập tình huống tổng hợp

Một nền tảng bán hàng có 10 pod Spring Boot, Caffeine L1 mỗi pod, Redis L2 dùng chung, PostgreSQL và CDN public. Nhóm vận hành báo “cache hit rate 95%, hệ thống khỏe”. Dữ liệu từ 5 phút:

```text
Requests đến Spring:                 100.000
Caffeine L1 lookups:                 100.000
Caffeine L1 HIT:                      70.000
Caffeine L1 MISS:                     30.000

Redis L2 lookups:                     30.000
Redis L2 HIT:                         24.000
Redis L2 MISS:                         6.000

Origin loads actually started:         3.500
Origin load failures:                    100
Redis timeout errors:                    500 (được log riêng)
Caffeine SIZE removal events:          4.000
Caffeine EXPIRED removal events:       1.200
Caffeine explicit invalidations:       2.500
Redis expired_keys delta:             8.000
Redis evicted_keys delta:             5.000
```

Các triệu chứng khác:

- Sau deploy, Caffeine HIT giảm từ 90% còn 70%.
- Một shard Redis có memory gần ngưỡng và nhiều arbitrary search keys.
- Một số cache key bị Redis trả HIT nhưng `validUntil` đã quá hạn.
- API p99 tăng trong lúc Redis timeout, DB pool wait tăng.
- Một Redis `DEL` xảy ra khi ProductPriceChanged nhưng dashboard gọi nó là “expired”.
- Một permission value ALLOW còn trong Caffeine sau khi admin revoke.
- Micrometer tags có raw email, SKU và user ID.
- Đội đề xuất tăng TTL mọi cache từ 30 giây lên 30 phút.

### 37.1. Câu hỏi

1. Tính hit rate của Caffeine L1.
2. Tính conditional hit rate của Redis L2.
3. Tính overall cache-served ratio trên 100.000 requests tới Spring, bỏ qua các trường hợp ERROR/STALE riêng được mô tả.
4. Vì sao không cộng hai phần trăm hit rate?
5. Vì sao 6.000 Redis MISS nhưng chỉ 3.500 origin loads started không nhất thiết là lỗi instrumentation?
6. Những cơ chế nào có thể làm origin LOAD khác MISS?
7. Nếu 100 origin loads fail, tỷ lệ failure trên 3.500 attempts là bao nhiêu?
8. Redis timeout phải ghi outcome nào, vì sao không là MISS?
9. `SIZE` và `EXPIRED` của Caffeine khác nhau ở đâu?
10. `CacheStats.evictionCount` có nhất thiết bằng 4.000 SIZE removals không?
11. Tại sao Redis `expired_keys` 8.000 không có nghĩa 8.000 request MISS?
12. Vì sao `evicted_keys` tăng đáng chú ý dù TTL vẫn còn?
13. Redis `DEL` do ProductChanged phải đếm vào event nào?
14. Nếu Redis key trả HIT nhưng source hard deadline quá khứ, tính là valid HIT được không?
15. Caffeine `recordStats()` có tự đếm một nguồn load thủ công ngoài `cache.get(key, loader)` không?
16. Nếu source load bắt đầu khi cache MISS nhưng PUT Redis lỗi, đếm source success thế nào?
17. Nếu CDN phục vụ 900.000 requests trước Spring, các hit rates trên áp dụng cho mẫu số nào?
18. Fleet hit rate có được lấy trung bình đơn giản từ 10 pods không?
19. Metrics nào giúp xác định L1 bị cold do rolling deployment thay vì vì TTL?
20. Metrics nào giúp phân biệt Redis expiration và memory pressure?
21. Vì sao không tăng TTL mọi cache lên 30 phút chỉ để tăng HIT?
22. Permission ALLOW còn trong Caffeine sau revoke thuộc vấn đề gì? HIT rate có giúp phát hiện không?
23. Vì sao raw email hoặc token không được dùng làm metric labels?
24. Hãy đề xuất sáu panels chính cho cache dashboard.
25. Hãy đề xuất năm cảnh báo có ý nghĩa nguyên nhân+hậu quả.
26. Nêu bốn test Caffeine expiry/removal và bốn test Redis/failure.
27. Viết công thức HIT tổng cho hai tầng từ `h1` và `h2`.
28. Đề xuất một runbook khi evicted_keys Redis tăng đột ngột.
29. Khi source loader v41 ghi sau v42, cần instrumentation nào?
30. Hãy đề xuất phép đo để xác nhận cache thật sự giảm chi phí database, không chỉ đẹp về tỷ lệ HIT.

### 37.2. Gợi ý đối chiếu

1. `70.000/100.000 = 70%`.
2. `24.000/30.000 = 80%`.
3. `(70.000+24.000)/100.000 = 94%` theo mô hình lookup sạch. Nếu 500 Redis ERROR nằm trong 30.000 lookups thì tập dữ liệu tổng hợp này **chưa nhất quán cho một bảng outcome đầy đủ**; cần xác minh các counters và không gán lỗi thành MISS để làm số đẹp.
4. L2 nhận riêng tập L1 MISS, có mẫu số 30.000 thay vì 100.000.
5. Single-flight, batch queries, cancellation/bulkhead, negative entries hoặc measurement windows; cần kiểm tra protocol.
6. Single-flight, batching, retries, refresh-ahead, fallback khi ERROR, request cancellation.
7. `100/3500≈2,86%` của load attempts theo giả định mỗi started load có completion trong window; nếu còn in-flight, cần matched completions denominator.
8. `ERROR` vì backend không xác nhận key không tồn tại.
9. SIZE vì capacity/weight; EXPIRED vì thời hạn policy và cleanup.
10. Không. Provider stats có thể gộp các removal causes như expiry/collected, callback timing có thể lệch.
11. expired_keys đếm keys bị xóa do expiration, không đếm mỗi request miss.
12. Redis `maxmemory` pressure, payload/high-cardinality keys, competing workloads.
13. Explicit `invalidation_total` hoặc domain event, không phải expiration.
14. Không; storage HIT nhưng logical STALE_REJECTED.
15. Không. Source gọi bên ngoài loader API cần instrumentation riêng.
16. Source load SUCCESS, Redis publication ERROR riêng.
17. Mẫu số `100.000` requests tới Spring; CDN HIT không xuất hiện trong app metrics.
18. Không; cộng HIT và LOOKUP của toàn pods rồi chia.
19. Pod age/restart/deployment, L1 size/estimatedSize, L2 hit, origin QPS.
20. Redis expired_keys/evicted_keys rates, memory/maxmemory, TTL distribution, write errors.
21. Có thể vi phạm data freshness, permission revocation, tăng stale và memory use.
22. Integrity/security revocation failure; cần sourceVersion/policyEpoch, invalidation lag, auth-on-hit tests; HIT rate không đủ.
23. Data leakage và time-series cardinality cao; dùng low-cardinality classes, redacted traces.
24. API p95/p99; per-tier HIT/MISS/ERROR; origin LOAD/QPS; removal causes/TTL; Redis memory/evictions; stale/invalidation lag.
25. Redis ERROR+origin QPS surge; L1 MISS+DB wait; Redis eviction+memory pressure; stale-served; invalidation lag vượt SLA.
26. Caffeine: ticker expiration, load stats, size removal cause, explicit invalidate; Redis: TTL -1/-2, expiry miss, outage ERROR, memory eviction/cluster monitoring.
27. `h1+(1-h1)h2`; nếu không có errors/bypass và các assumptions đúng.
28. Xem shard, policy, memory/RSS, keys/payloads, high-cardinality traffic, origin QPS, admission/capacity, version control safety.
29. `cache_publish_rejected{reason=older_source_version}`, sourceVersion watermark, stale regression tests và trace event latency.
30. So origin SQL QPS/CPU/IO/connection waits, API p95/p99, Redis/Caffeine memory/network và correctness trước–sau trên cùng workload/canary.

## Ghi nhớ

**HIT/MISS/LOAD/EVICTION/EXPIRATION là những chỉ số khác nhau**: lookup HIT/MISS đo tái sử dụng value tại một tầng; LOAD đo việc thực sự tải nguồn; EVICTION đo entry bị loại vì capacity/other provider causes; EXPIRATION phản ánh vòng đời thời gian; explicit INVALIDATION là quyết định ứng dụng. Trong hệ **Caffeine L1 → Redis L2 → database**, hit rate của L2 là **conditional trên L1 MISS**, tỷ lệ tổng phải tính theo cùng mẫu số request, và một MISS không nhất thiết bằng một source call vì single-flight, batch, refresh, retry và error. **Caffeine `CacheStats`** cần `recordStats()` và nên kết hợp `RemovalCause` khi cần phân biệt SIZE/EXPIRED/EXPLICIT. **Redis `keyspace_hits/misses`, `expired_keys` và `evicted_keys`** là counters cấp server/node, không tự là metrics theo cache name hay business validity; expiration có thể được thực hiện trễ và memory eviction khác `DEL`. **Quan sát đúng** phải có outcomes HIT/MISS/STALE/ERROR/BYPASS, origin LOAD success/failure/duration, TTL/hard deadline, invalidation lag, sourceVersion, capacity/memory, API p95/p99 và security checks. Tối ưu cache không phải làm hit rate cao nhất: mục tiêu là **giảm độ trễ, giảm tải nguồn và giữ dữ liệu đúng, mới và an toàn trong vận hành**.
