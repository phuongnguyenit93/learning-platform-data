# Làm mới sớm theo xác suất hoặc mức độ phổ biến

## 1. Vì sao làm mới sớm giúp chống cache stampede?

Trong chương **Chống dồn tải** của module **DATA_CACHING**, mục tiêu không chỉ là giảm độ trễ và số lần đọc nguồn dữ liệu. Hệ thống còn phải giữ **tính đúng đắn, độ mới và dung lượng cache** khi có nhiều request đến cùng lúc, đặc biệt lúc một key phổ biến hết TTL.

Giả sử endpoint `GET /products/42/summary` đang được gọi **300 request/giây**. Giá trị trong Redis có TTL 120 giây. Khi key hết hạn đúng lúc lưu lượng cao, nhiều request có thể cùng gặp **cache miss** và cùng truy vấn database để tái tạo một giá trị giống nhau:

~~~text
11:59:59.900  Redis còn product:42 (TTL gần 0)
12:00:00.000  Entry hết hạn
12:00:00.001  Request A -> MISS -> DB.load(42)
12:00:00.002  Request B -> MISS -> DB.load(42)
12:00:00.003  Request C -> MISS -> DB.load(42)
...
12:00:00.080  Nhiều request đồng thời nạp cùng một sản phẩm
~~~

Đây là **cache stampede** (*thundering herd*). Nếu query nguồn mất khoảng 80 ms, với 300 request/giây và không có cơ chế gộp lần nạp, trong khoảng thời gian ổn định có thể xuất hiện xấp xỉ `300 × 0,08 = 24` lời gọi nguồn cùng hoạt động cho một key, chưa kể burst, retry và nhiều instance. Tất cả đều có thể chỉ tạo một value giống nhau.

**Làm mới sớm (early refresh)** chủ động khởi động việc tái tạo giá trị **trước khi nó hết hạn cứng**, trong khi người đọc vẫn có thể sử dụng bản cache hiện tại nếu chính sách độ mới cho phép. Hai ý tưởng chính:

- **Làm mới sớm theo xác suất:** mỗi lần đọc một key còn hiệu lực có một xác suất nhỏ kích hoạt refresh; xác suất thường tăng khi gần deadline.
- **Làm mới sớm theo mức độ phổ biến:** key được truy cập nhiều được ưu tiên refresh sớm hơn hoặc có ngân sách refresh cao hơn; key ít dùng có thể chờ đến lần truy cập tiếp theo.

Đây là cách **trải tải nạp lại theo thời gian và ưu tiên key có lợi ích tái sử dụng cao**. Tuy nhiên, xác suất không tự giới hạn số loader: khi nhiều request cùng thử, hệ thống vẫn cần single-flight, lock/lease hoặc bộ điều phối tương đương.

### Mục tiêu học tập

Sau bài học, bạn cần có khả năng:

1. Phân biệt **freshness deadline**, **soft refresh threshold**, **hard expiration**, **TTL jitter** và **eviction**.
2. Giải thích công thức probabilistic early refresh và tác động của `remaining TTL`, thời gian nạp nguồn, hệ số điều chỉnh.
3. Thiết kế ưu tiên refresh dựa trên tần suất truy cập gần đây, không làm tăng vô hạn cardinality hoặc RAM.
4. Kết hợp refresh với **single-flight**, giới hạn tải nguồn và xử lý nhiều JVM sử dụng Redis.
5. So sánh khả năng của **Caffeine**, **Spring Cache**, **Redis**, và đo hiệu quả bằng hit/miss, p95/p99, DB QPS, số refresh thất bại.

## 2. Khái niệm nền: một entry có thể đã đến lúc làm mới nhưng vẫn chưa hết hạn

Nên tách ba trạng thái:

| Trạng thái | Ý nghĩa | Hành vi thường dùng |
| --- | --- | --- |
| **Fresh** | Giá trị vẫn đủ mới theo hợp đồng và chưa đến thời điểm làm mới dự kiến | Trả cache hit |
| **Refresh-eligible** | Giá trị chưa hết hạn nhưng được phép chủ động nạp bản mới | Trả bản hiện tại nếu an toàn; kích hoạt refresh bất đồng bộ có kiểm soát |
| **Hard expired** | Không được dùng giá trị cũ theo chính sách hoặc entry đã bị xóa | Miss hoặc đi qua cơ chế fallback đã định, có single-flight |

Một entry minh họa có thể lưu:

~~~json
{
  "key": "product-summary:v2:tenant=t17:id=42",
  "dataRevision": 81,
  "generatedAt": "2026-12-05T02:00:00Z",
  "refreshEligibleAt": "2026-12-05T02:01:20Z",
  "hardExpiresAt": "2026-12-05T02:02:00Z",
  "value": {
    "name": "Bàn phím cơ",
    "availabilityLabel": "Còn hàng"
  }
}
~~~

Ở ví dụ này:

- Từ giây 0 đến giây 80, entry còn fresh và thường không cần refresh.
- Từ giây 80 đến giây 120, hệ thống **có thể** refresh sớm, nhưng vẫn phải tôn trọng điều kiện dữ liệu cũ được phép phục vụ.
- Sau giây 120, giá trị **không còn được phục vụ** nếu chính sách hard expiration nghiêm ngặt.

Hai mốc `refreshEligibleAt` và `hardExpiresAt` là thiết kế của ứng dụng; không nhất thiết là hai TTL tự động của một provider. **Không tăng TTL của một value cũ chỉ vì refresh đã bắt đầu.** Chỉ tạo TTL mới khi bản mới được nạp thành công và có tính đúng đắn.

### Expiration, eviction, invalidation khác early refresh

- **Expiration/TTL** đặt ranh giới tuổi bản ghi; không biết dữ liệu nguồn vừa thay đổi hay chưa.
- **Eviction** giải phóng dung lượng theo chính sách như LRU, LFU hoặc Window TinyLFU; key có thể bị loại dù chưa hết TTL.
- **Invalidation** được kích hoạt khi nguồn cập nhật và cần chặn sử dụng bản cũ, thường sau DB commit.
- **Early refresh** nạp giá trị mới **trước khi hết hạn dự kiến**, dựa trên request/độ phổ biến/chi phí.

Early refresh không thay thế invalidation. Nếu giá, tồn kho hoặc quyền truy cập đã thay đổi và yêu cầu cập nhật ngay, không thể chờ một xác suất refresh rồi coi dữ liệu cũ là đúng.

## 3. Làm mới sớm theo xác suất: ý tưởng và công thức

### 3.1. Xác suất tăng khi gần thời điểm hết hạn

Giả sử:

- `t`: thời điểm hiện tại.
- `T`: thời điểm hard expiration của entry hiện có.
- `r = T - t`: thời gian còn lại đến expiration, cùng đơn vị.
- `δ` (*delta*): thời gian gần đây để **nạp/tính lại** value từ nguồn, ví dụ 200 ms.
- `β > 0` (*beta*): hệ số điều chỉnh độ chủ động refresh.

Một dạng công thức **Probabilistic Early Recalculation** thường được diễn đạt:

~~~text
U ~ Uniform(0, 1),  0 < U < 1

refresh nếu:
    t - β × δ × ln(U) >= T

Tương đương:
    -β × δ × ln(U) >= r

Với r > 0:
    P(refresh ở lần request này)
        = exp( -r / (β × δ) )
~~~

Vì `ln(U)` âm khi `0 < U < 1`, biểu thức `-ln(U)` dương. Khi thời gian còn lại `r` lớn, xác suất gần 0; khi `r` tiến về 0, xác suất tiến gần 1. `β` càng lớn hoặc tác vụ nạp càng tốn thời gian (`δ` lớn), khả năng refresh sớm càng cao.

**Lưu ý:** đây là **xác suất cho mỗi lần kiểm tra/request**, không có nghĩa chỉ một request trong toàn cụm sẽ thực hiện reload. Nếu một key nhận 1.000 request/giây, ngay cả xác suất rất nhỏ cũng có thể kích hoạt nhiều request cùng lúc. Bởi vậy cần **single-flight hoặc distributed coordination**.

### 3.2. Ví dụ số để hiểu xác suất

Giả sử `δ = 200 ms` và `β = 1`:

| TTL còn lại (`r`) | Xác suất mỗi lần kiểm tra `exp(-r / 200 ms)` |
| --- | ---: |
| 2.000 ms | Khoảng 0,0045% |
| 1.000 ms | Khoảng 0,67% |
| 500 ms | Khoảng 8,21% |
| 200 ms | Khoảng 36,79% |
| 50 ms | Khoảng 77,88% |

Với `β = 5`, cùng `δ = 200 ms` thì thời gian đặc trưng `β × δ` là 1.000 ms: refresh được kích hoạt sớm hơn. Nếu hệ thống muốn bắt đầu làm mới **hàng chục giây** trước expiration mà DB query chỉ mất vài mili giây, công thức theo riêng thời gian nạp có thể tạo cửa sổ quá hẹp. Khi đó cần điều chỉnh hệ số, bổ sung **cửa sổ refresh dự kiến** hoặc chọn cơ chế dựa trên độ phổ biến.

Không suy ra β lý tưởng chỉ từ một bảng. Phân bố request, thời gian đọc nguồn, giới hạn stale, độ trễ Redis và số instance quyết định mức hợp lý.

### 3.3. Ví dụ Java tính xác suất

Mã thuần Java minh họa việc quyết định có nên refresh; hàm **không tự thực thi refresh**:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.concurrent.ThreadLocalRandom;

public final class ProbabilisticRefreshPolicy {

    public boolean shouldRefresh(
            Instant now,
            Instant hardExpiresAt,
            long lastLoadMillis,
            double beta) {

        if (beta <= 0.0 || !Double.isFinite(beta)) {
            throw new IllegalArgumentException("beta must be finite and positive");
        }

        long remainingMillis =
            Duration.between(now, hardExpiresAt).toMillis();

        if (remainingMillis <= 0) {
            return true; // Hết hạn: chuyển sang đường miss/fallback an toàn.
        }

        double delta = Math.max(1L, lastLoadMillis);
        double probability =
            Math.exp(-remainingMillis / (beta * delta));

        return ThreadLocalRandom.current().nextDouble() < probability;
    }
}
~~~

Trong ứng dụng thực, không dùng kết quả `true` sau hard expiration để **trả stale**. Ở thời điểm đó phải đi qua đường miss/fallback và cơ chế gộp lần nạp. `lastLoadMillis` nên được đo từ các lần recomputation gần đây với giới hạn min/max; nếu chỉ lấy một mẫu ngẫu nhiên bất thường thì xác suất có thể biến động mạnh. Có thể dùng EWMA hoặc p95 phù hợp, đồng thời quan sát chi phí DB.

Trong test, nên **tiêm nguồn random và Clock** thay vì gọi trực tiếp `ThreadLocalRandom`, để ép các trường hợp xác suất thấp/cao một cách tất định.

## 4. Làm mới sớm theo mức độ phổ biến

### 4.1. Key nóng, ấm và lạnh không có cùng lợi ích refresh

Giả sử cùng TTL 2 phút nhưng workload khác nhau:

| Nhóm key | Lưu lượng minh họa | Hướng xử lý |
| --- | --- | --- |
| **Hot** | 50–300 request/giây/key | Ưu tiên refresh sớm, single-flight, giới hạn lịch nạp |
| **Warm** | 1–50 request/giây/key | Refresh theo xác suất hoặc khi gần soft deadline |
| **Cold** | Ít hơn 1 request/giây/key | Thường không refresh chủ động; đợi lần truy cập sau |
| **Không còn được truy cập** | 0 request/giây | Để entry hết TTL/eviction; không đốt tài nguyên làm mới |

Các ngưỡng trên **chỉ là ví dụ để thực hành**, không phải chuẩn cho mọi hệ thống. Nên dựa trên request rate và chi phí nạp thực, không dựa vào tổng số hit tích lũy từ ngày triển khai.

### 4.2. Đo popularity trong một cửa sổ gần đây

Có thể ước lượng số request cho mỗi key bằng:

- **Sliding window** trong 30–120 giây, nếu chỉ theo dõi một tập key hạn chế.
- **EWMA (Exponentially Weighted Moving Average)** để giảm dao động do burst nhất thời.
- **Bộ đếm gần đúng hoặc heavy-hitter tracking** nếu cardinality của key rất lớn.
- **Đo ở tầng thực hiện quyết định refresh**: nếu mỗi JVM có counter local, số liệu của một instance không phản ánh tổng số request toàn cụm.

Một key từng nổi tiếng một tháng trước nhưng hiện không ai đọc **không nên được refresh mãi**. Làm mới theo mức độ phổ biến cần chính sách tự suy giảm/loại khỏi danh sách hot key.

Ví dụ tính rate thô:

~~~text
Key product:42:
  9.000 requests trong 60 giây gần đây
  -> 150 requests/giây

Key product:51:
  12 requests trong 60 giây gần đây
  -> 0,2 requests/giây
~~~

Lợi ích của một lần refresh sớm thường tăng theo **số request tương lai sẽ tái sử dụng kết quả** và độ đắt của một cache miss. Tuy nhiên, popularity cao không tự chứng minh dữ liệu có thể được phép stale: giá và tồn kho có thể cần đọc nguồn ở bước nghiệp vụ quyết định.

### 4.3. Ưu tiên theo lợi ích và chi phí

Một cách lập luận vận hành:

~~~text
expectedMissCost(key)
    ≈ estimatedRequestsNearExpiry
      × costPerMiss
      × missProbabilityWithoutRefresh

refreshBenefit(key)
    ≈ expectedMissCost(key) - costOfEarlyRefresh
~~~

Đây là **mô hình quyết định định tính/ước lượng**, không phải công thức dự báo chính xác cho mọi hệ thống. Khi có single-flight hoàn hảo, một đợt miss không gây mỗi request một DB query, nên `costPerMiss` phải tính cả latency chờ, tải connection pool và khả năng fallback. Đo bằng trace request và benchmark thay vì áp đặt công thức.

Khi ngân sách refresh hữu hạn, ưu tiên hot key có miss đắt, refresh thất bại sẽ gây tác động lớn, và value hợp lệ còn đủ thời gian phục vụ. Không dành toàn bộ CPU/DB connections cho một vài hot key đến mức starve các request còn lại.

## 5. Kết hợp xác suất, cửa sổ refresh và popularity

Một thiết kế thực tế có thể gồm:

1. Entry có `softRefreshAt` và `hardExpiresAt` theo chính sách độ mới.
2. Khi request đến trước `softRefreshAt`, trả cache hit bình thường.
3. Sau `softRefreshAt` nhưng trước hard expiry, tính xác suất refresh dựa trên TTL còn lại và `δ`, có thể điều chỉnh theo độ phổ biến.
4. Nếu phép thử kích hoạt, chỉ **một loader cho mỗi key** được chạy trong phạm vi đã định.
5. Trong lúc refresh, reader tiếp tục nhận bản hiện tại **chỉ khi bản đó chưa vượt hard expiration và không bị invalidation bắt buộc**.
6. Refresh thành công mới ghi entry mới, cập nhật timestamp/revision và TTL theo chính sách.
7. Nếu refresh lỗi, giữ entry đang hợp lệ tới hard deadline, ghi nhận lỗi/backoff. Sau hard expiry, chọn fallback an toàn có giới hạn tải.

~~~mermaid
flowchart TD
    A[Request đến] --> B{Cache entry có tồn tại?}
    B -- Không --> M[Miss: single-flight và đọc nguồn]
    B -- Có --> C{Đã hard expired hoặc bị invalidation?}
    C -- Có --> M
    C -- Không --> D{Đã đến cửa sổ làm mới?}
    D -- Không --> H[Trả cache hit]
    D -- Có --> E[Xác suất theo TTL / popularity]
    E --> F{Có nên refresh?}
    F -- Không --> H
    F -- Có --> G{Giành được quyền single-flight?}
    G -- Không --> H
    G -- Có --> R[Bắt đầu refresh có kiểm soát]
    R --> H
    R --> Q[Kiểm tra revision/generation rồi put nếu hợp lệ]
    M --> N[Load và populate có guard]
~~~

Sơ đồ mô tả **refresh không chặn đường hit** trong phạm vi được phép. Nó không có nghĩa một refresh chạy song song được phép ghi trả bản cũ sau khi writer đã invalidated key.

### 5.1. Một chính sách xác suất theo cửa sổ dễ điều chỉnh

Ngoài công thức ở phần 3, có thể dùng một hàm đơn giản cho cửa sổ dài hơn:

~~~text
r = max(0, hardExpiresAt - now)
W = độ dài cửa sổ refresh sớm, W > 0

Nếu r >= W:
    p = 0
Ngược lại:
    proximity = 1 - r/W     # tăng từ 0 đến 1 khi gần hard expiry
    p = min(pMax, baseRate × popularityFactor × proximity^gamma)
~~~

Ở đây `pMax` chặn xác suất trên mỗi hit, `gamma > 0` điều chỉnh độ dốc, `popularityFactor` phản ánh độ phổ biến đã chuẩn hóa. Ví dụ một key hot có thể dùng `W = 30 giây`, key warm dùng 10 giây, key cold không refresh sớm. Đây là **mô hình tự thiết kế để thực hành**, không phải công thức chuẩn bắt buộc của Redis/Caffeine.

**Bẫy:** Nếu một key có 1.000 hit/giây và `p = 1%`, trung bình khoảng 10 request/giây có thể thử giành quyền refresh. Vì vậy, xác suất chỉ quyết định **khi nào thử**, còn single-flight/lease và cooldown quyết định **có cho thực thi thêm một refresh hay không**.

### 5.2. Tránh tự tạo lịch refresh với mọi key

Không nên mở một timer riêng cho từng key nếu có hàng triệu key. Hướng nhẹ hơn:

- **Refresh on access**: quyết định khi có request; key không được đọc không tạo tải nền.
- **Scheduled refresh chỉ cho hot set nhỏ**: worker giữ một danh sách hot key có giới hạn, giảm ưu tiên theo thời gian.
- **Admission control**: một value hiếm dùng hoặc quá lớn có thể không cần cache/refresh.
- **Budget toàn hệ thống**: giới hạn số refresh đồng thời, refresh/giây và DB QPS dành cho refresh.

## 6. Single-flight: xác suất không thay thế điều phối nạp

### 6.1. Trong một JVM

**Single-flight** nghĩa là tại một thời điểm chỉ có một tác vụ nạp/refresh cho một key, còn các request khác dùng kết quả đang có hoặc chờ cùng tác vụ theo chính sách.

Mã giả để tách **refresh decision** và **refresh execution**:

~~~text
onCacheHit(entry, key):
    if entry.hardExpired:
        return loadOnMissWithSingleFlight(key)

    if refreshPolicy.shouldRefresh(entry, popularity(key)):
        if inFlight.tryAcquire(key) and refreshBudget.tryAcquire():
            submitBackgroundTask(() -> {
                try:
                    fresh = loadFromTrustedSource(key)
                    guardedPublish(key, entry.generation, fresh)
                finally:
                    refreshBudget.release()
                    inFlight.release(key)
            })

    return entry.value  # chỉ nếu entry còn hợp lệ để phục vụ
~~~

Cần chú ý:

- `tryAcquire(key)` phải nguyên tử và không được để nhiều thread cùng nghĩ rằng mình là leader.
- Khi submit task vào executor thất bại, cũng phải **giải phóng quyền** đã chiếm; thực tế cần đặt khối try/finally bao cả xử lý submit.
- Có giới hạn queue/executor và timeout cho loader; không tạo unbounded thread khi hot key tăng đột biến.
- Nếu làm mới thất bại, áp dụng **cooldown/backoff**, tránh request tiếp theo kích hoạt ngay một loạt refresh lỗi.
- `guardedPublish` phải kiểm tra data revision hoặc cache generation: một refresh bắt đầu trước invalidation không được ghi đè value mới.
- Nếu hard expiration đã qua, không trả entry cũ chỉ vì có một refresh đang chạy; trừ khi đã có chính sách **stale-if-error/stale-while-revalidate** rõ ràng và hợp đồng cho phép.

### 6.2. Cạnh tranh giữa nhiều JVM

Mỗi JVM có thể có một leader riêng cho cùng key. Nếu hệ có 10 instance, single-flight local có thể vẫn tạo **10 lần nạp DB đồng thời**. Khi nguồn không chịu được, cần điều phối phân tán, ví dụ:

~~~text
Redis:
SET lock:product:t17:42 <unique-owner-token> NX PX <lease-ms>
~~~

Instance giành lock thực hiện refresh; các instance khác có thể trả entry đang còn hợp lệ hoặc chờ có timeout. Khi hoàn tất, release lock **chỉ nếu token còn khớp**, thường bằng Lua script so sánh token rồi xóa. Không thực hiện `DEL lockKey` vô điều kiện, vì lease có thể hết hạn và người khác đã giành lock mới.

**Distributed lock không tự bảo vệ tính mới.** Nếu loader A giữ lock, bị pause đến khi lease hết hạn, loader B giành lock mới rồi ghi phiên bản mới, A tỉnh lại vẫn có thể ghi bản cũ. Cần **fencing token, revision hoặc generation guard** ngay khi publish value.

Khi kết hợp lock và Redis Cluster, cần thiết kế các key cùng hash slot nếu thao tác Lua có nhiều key. Không nhét JWT, mật khẩu, email hoặc thông tin nhạy cảm vào tên lock/cache key.

## 7. Caffeine: refreshAfterWrite hữu ích nhưng không phải xác suất

Với Java/Spring, **Caffeine** hỗ trợ refresh value sau một khoảng thời gian kể từ lần ghi, thường kích hoạt khi có request truy cập entry đủ điều kiện. Đây là một cách **refresh on access theo thời điểm**, không phải công thức probabilistic early recomputation.

Ví dụ Java sử dụng `LoadingCache`:

~~~java
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.LoadingCache;
import java.time.Duration;

LoadingCache<ProductKey, ProductView> cache =
    Caffeine.newBuilder()
        .maximumSize(10_000)
        .refreshAfterWrite(Duration.ofSeconds(60))
        .expireAfterWrite(Duration.ofMinutes(2))
        .recordStats()
        .build(key -> repository.loadProductView(key));
~~~

Giải thích:

- `refreshAfterWrite(60 s)` làm entry trở nên **eligible** cho refresh sau 60 giây. Không có nghĩa Caffeine tự chạy một timer quét và nạp tất cả key đúng mốc 60 giây.
- Khi có truy cập kích hoạt refresh, Caffeine có thể phục vụ **giá trị hiện tại trong khi việc reload chạy bất đồng bộ** theo hành vi API/provider; nếu reload thành công, bản mới được đưa vào cache.
- `expireAfterWrite(2 phút)` tạo giới hạn tuổi theo write; entry có thể bị expired khi chưa có refresh thành công, và request cần qua đường miss/load.
- `maximumSize` kiểm soát số entry, `recordStats` giúp quan sát hit/miss/load/eviction.
- Phải kiểm tra **tương tác giữa refresh và invalidation** trong phiên bản thư viện đang dùng, nhất là khi yêu cầu độ mới nghiêm ngặt: không chỉ dựa vào refresh để bảo vệ toàn bộ race với writer.

**Không nhầm Caffeine refresh-after-write với TTL của Redis.** Redis key expiration không tự biết cách gọi database để làm mới value. Nếu dùng Redis làm L2, cần một đường refresh tại ứng dụng/worker và chính sách đồng bộ giữa nhiều instance.

### 7.1. Spring Cache abstraction có giới hạn nào?

Spring Cache thuận tiện qua `@Cacheable`, `@CacheEvict` và `@CachePut`. Ví dụ:

~~~java
@Cacheable(cacheNames = "productSummary",
           key = "#p0 + ':' + #p1")
public ProductSummary getSummary(String tenantId, long productId) {
    return repository.findSummary(tenantId, productId);
}
~~~

Tuy nhiên, `@Cacheable` **không tự cung cấp** xác suất refresh, popularity tracking, cooldown, worker budget hoặc distributed lease. Có thể dùng Caffeine LoadingCache cấu hình qua loader phù hợp, hoặc xây một service cache có logic early refresh riêng.

`@Cacheable(sync = true)` có thể giảm số loader khi miss cho provider hỗ trợ, nhưng **không tự phối hợp toàn cụm**, và không thể ghép `unless` trong cùng annotation. Khi có Caffeine L1 + Redis L2, việc khai báo cả hai `CacheManager` không tự tạo tầng read-through/refresh đồng bộ.

## 8. Redis: TTL, khóa refresh và các vấn đề phân tán

Một entry Redis có thể chứa metadata:

~~~text
product-summary:v2:t17:42
    value
    dataRevision
    generatedAt
    hardExpiresAt
    refreshEligibleAt
    lastLoadDurationMs
~~~

Lưu ý Redis có **TTL vật lý của key** và ứng dụng có thể có **hardExpiresAt logic trong payload**. Chọn cách kết hợp nhất quán:

- Nếu Redis xóa key đúng tại hard expiry, entry không còn để thực hiện refresh-on-hit ở thời điểm đó. Early refresh phải khởi động **trước khi TTL vật lý về 0**.
- Nếu muốn giữ bản stale trong một khoảng `stale-while-revalidate`, phải cố tình duy trì payload lâu hơn soft deadline và kiểm tra hard deadline trước khi trả nó.
- Đặt Redis TTL dài hơn hard deadline để phục vụ stale trong các trường hợp được phép **không** có nghĩa được phép dùng stale vô hạn. Reader phải tuân thủ deadline của dữ liệu.
- Nếu một refresh đang chạy và event invalidation của DB commit, kết quả refresh chỉ được publish khi còn hợp lệ theo **revision/generation**. Khóa phân tán chỉ chống nạp trùng, không chặn stale-fill race.

### 8.1. Dùng expiration jitter để giảm đồng bộ hóa

Nếu một triệu key được tạo cùng lúc với TTL đúng 120 giây, nhiều key có thể đồng loạt hết hạn. Thêm một độ lệch nhỏ vào TTL:

~~~text
effectiveTTL = baseTTL + randomJitter
Ví dụ: base=120s, jitter ngẫu nhiên từ -10s đến +10s.
~~~

Jitter giúp phân tán **thời điểm hết hạn**, nhưng:

- Không làm thay đổi nhu cầu single-flight cho **một hot key duy nhất**.
- Không được kéo TTL vượt mức stale tối đa mà nghiệp vụ cho phép. Nếu freshness SLO chặt, chỉ dùng jitter một chiều giảm TTL hoặc điều chỉnh hard deadline sao cho không vi phạm.
- TTL không thay thế invalidation sau DB commit.

Kết hợp hợp lý là **TTL jitter giữa nhiều key + probabilistic early refresh hoặc refresh hot key + single-flight theo key + giới hạn tải nguồn**.

### 8.2. Lỗi Redis, lock timeout và refresh thất bại

Cần một chính sách rõ cho từng trạng thái:

| Tình huống | Hành vi có thể dùng | Điều phải tránh |
| --- | --- | --- |
| Redis timeout khi đọc cache | Fallback có giới hạn tới nguồn, hoặc trả lỗi kiểm soát | Mọi request cùng đổ vào DB không giới hạn |
| Không giành được refresh lock | Trả hit còn hợp lệ hoặc chờ leader với timeout | Đánh dấu refresh thành công dù không làm gì |
| Loader lỗi | Giữ bản còn hạn, ghi failure và backoff | Tăng hard TTL của value cũ không theo chính sách |
| Leader crash khi giữ lease | Chờ lease hết, retry có jitter, kiểm tra token | Treo vĩnh viễn hoặc xóa lock của leader mới |
| Refresh trả revision cũ | Từ chối put bằng revision/generation guard | Ghi đè bản mới trong Redis/L1 |
| Redis bị eviction vì hết RAM | Điều phối miss theo key, kiểm soát tải nguồn | Tin rằng early refresh sẽ ngăn mọi eviction |

## 9. Freshness, invalidation và stale-fill race

Probabilistic refresh giải quyết **khi nào nên bắt đầu recomputation**, chứ không giải quyết hoàn toàn **value nào còn được phép ghi hoặc trả về**.

### 9.1. Invalidation sau commit có thể xảy ra khi đang refresh

~~~text
R1: bắt đầu early refresh product 42, đọc DB revision 10
W1: cập nhật product 42 và COMMIT revision 11
W1: evict / nâng generation cho product 42
R1: hoàn tất, cố put revision 10 vào cache
~~~

Nếu không có guard, refresh sớm có thể **làm cache sai** dù mục tiêu ban đầu là tránh stampede. Giải pháp tùy yêu cầu:

1. Value có `dataRevision` tăng đơn điệu từ DB.
2. Mỗi key/nhóm có `cacheGeneration`; writer tăng generation sau commit.
3. Loader ghi nhớ generation lúc bắt đầu, dùng thao tác nguyên tử để xác nhận generation chưa đổi trước khi put.
4. Khi cần, so sánh `loadedRevision >= requiredRevision` để ngăn đọc replica cũ.
5. Nếu bị từ chối, bỏ kết quả và retry có giới hạn; không tự kéo dài TTL của bản cũ.

**Single-flight không thay thế version guard.** Nó giảm nhiều loader cùng chạy nhưng một loader duy nhất vẫn có thể trả snapshot cũ sau khi writer commit.

### 9.2. Đừng hiểu sai stale-while-revalidate

*Stale-while-revalidate* thường cho phép phục vụ một bản cũ trong một **cửa sổ stale có giới hạn** trong lúc làm mới bất đồng bộ. Đây là lựa chọn nghiệp vụ, không phải luôn an toàn.

Với mô tả sản phẩm công khai, một cửa sổ stale ngắn có thể chấp nhận được. Với quyền truy cập đã bị thu hồi, giá chốt thanh toán hoặc tồn kho chính thức, có thể không được phép tiếp tục phục vụ bản cũ. Kiểm tra authorization ở nguồn tin cậy; đừng dựa vào cache key, TTL hoặc refresh xác suất để thực thi quyền.

### 9.3. Xử lý event invalidation trễ hoặc bị mất

Nếu writer DB commit nhưng process crash trước khi evict Redis, early refresh chưa chắc phát hiện ngay: cache hiện có vẫn có thể trả bản cũ cho tới lúc refresh/TTL. Khi cần bền vững qua crash, cân nhắc **transactional outbox** ghi sự kiện cùng transaction DB, relay có retry, consumer idempotent và đối soát.

Nếu event đến trễ hoặc sai thứ tự, không cho bản refresh revision thấp ghi đè bản mới. Với các nhóm danh sách, event phải mang đủ thông tin để invalidate cả phụ thuộc **trước và sau** cập nhật; không chỉ kiểm revision của một sản phẩm rồi bỏ hết sự kiện cũ.

## 10. Thiết kế ngân sách refresh để không tự tạo stampede mới

Cả probabilistic early refresh và popularity-aware refresh đều có thể chuyển một “đỉnh miss tại thời điểm TTL” thành một “đỉnh refresh sớm” nếu không giới hạn số loader.

### 10.1. Những giới hạn thực thi cần có

| Giới hạn | Tác dụng |
| --- | --- |
| **One in-flight refresh/key** | Ngăn nhiều request cùng refresh một entry trong phạm vi được hỗ trợ |
| **Global refresh concurrency** | Giới hạn số truy vấn refresh đồng thời |
| **Refresh requests/giây** | Tránh bão refresh khi nhiều key gần hết hạn |
| **Cooldown sau success/failure** | Không refresh lặp ngay sau lần vừa làm hoặc vừa lỗi |
| **Executor queue có giới hạn** | Tránh tăng heap và thread vô hạn khi tải cao |
| **Per-tenant quota nếu cần** | Tránh một tenant nóng chiếm toàn bộ ngân sách |
| **Admission theo lợi ích** | Không tốn công refresh key ít khả năng được đọc lại |
| **Timeout và fallback** | Không giữ in-flight marker hoặc lease vô thời hạn |

Một hot key có thể nhận 300 request/giây, nhưng **số refresh thực tế** nên gần với nhu cầu cập nhật của value và hợp đồng độ mới, không tăng tỷ lệ thuận theo số hit. Sau refresh thành công, cập nhật deadline và trạng thái cooldown để các request kế tiếp không kích hoạt lại ngay.

### 10.2. Backpressure khi nguồn chậm

Nếu DB đang quá tải, `lastLoadDurationMs` tăng, khiến xác suất early refresh theo công thức ở phần 3 **cũng tăng**. Nếu không có budget, chính sách có thể tạo vòng phản hồi xấu: DB chậm → refresh sớm nhiều hơn → DB càng chậm.

Cần áp dụng backpressure: giảm số refresh đồng thời, ưu tiên hot key quan trọng, hoãn refresh không khẩn cấp, giữ entry còn hiệu lực, giới hạn retry và tránh tăng độ stale ngoài hợp đồng. Dữ liệu bắt buộc fresh có thể cần fail closed hoặc đường đọc nhất quán riêng.

## 11. Đo lường: làm sao biết early refresh thực sự có ích?

### 11.1. Chỉ số cần thu thập

| Nhóm | Chỉ số | Câu hỏi |
| --- | --- | --- |
| Hit/miss | Cache hit rate theo L1/L2, cold miss rate | Có ít request phải chờ nạp nguồn hơn không? |
| Refresh | `refresh_started_total`, `refresh_success_total`, `refresh_failed_total` | Có nạp lại hiệu quả không? |
| Coalescing | `singleflight_leader_total`, `singleflight_suppressed_total` | Đã gộp được bao nhiêu nỗ lực refresh? |
| Tải nguồn | DB reads/giây, concurrent loads, pool saturation | Bão truy vấn ở TTL còn xảy ra không? |
| Latency | API p50/p95/p99, miss latency, refresh duration | Tail latency cải thiện hay tệ đi? |
| Freshness | Stale reads vượt SLO, tuổi dữ liệu tại thời điểm trả | Có làm giá trị cũ bị phục vụ quá hạn không? |
| Dung lượng | Redis used memory, eviction, Caffeine heap, entry count | Refresh có làm tăng RAM/old generation không? |
| Vận hành | Lock contention, lease expiry, retry, executor rejection | Điều phối có tạo nút thắt mới không? |
| Popularity | Số hot key, tốc độ thay đổi hot set | Bộ đếm có theo kịp workload không? |

Trong Redis, `keyspace_hits` và `keyspace_misses` là bộ đếm ở cấp Redis instance, không phải metric riêng của ứng dụng khi Redis dùng chung. Tính rate bằng chênh lệch trong từng khoảng đo và instrument thêm ở service. Với Caffeine, có thể bật `recordStats()` để quan sát hit/miss/load/eviction theo cache.

Đừng dùng `productId` hoặc `eventId` làm metric label cho mọi key: cardinality có thể cực lớn. Chỉ giữ chi tiết theo key trong trace/log điều tra được kiểm soát, và không log dữ liệu nhạy cảm.

### 11.2. Ví dụ so sánh ba cấu hình

Giữ cùng workload: 300 request/giây tập trung vào product 42, TTL 120 giây, DB load khoảng 80 ms, ba JVM phục vụ; các con số **chỉ là dữ liệu giả định cho bài thực hành**.

| Cấu hình | Khi gần hết TTL | Điều cần đo |
| --- | --- | --- |
| A: TTL thuần, không coalescing | Sau hard expiry, nhiều request đồng thời miss | Concurrent DB loads, API p99, DB QPS |
| B: TTL + single-flight | Mỗi phạm vi lock giảm số loader sau miss | Lượt DB load, thời gian các request chờ |
| C: TTL + early refresh + single-flight + budget | Nạp bản mới trước hard expiry khi có traffic | Số hit liên tục, refresh overhead, stale reads |

Cấu hình C **không mặc nhiên thắng**: refresh quá sớm làm tăng số lần đọc nguồn và có thể chiếm tài nguyên dù hit rate đã cao. Dùng biểu đồ p95/p99, DB QPS, refresh/s và bộ nhớ để xác định điểm cân bằng, thay vì chỉ nhìn hit rate tổng.

### 11.3. Các chỉ số cảnh báo

- Refresh thất bại liên tục nhưng request vẫn được trả dữ liệu vượt hard deadline.
- Một key có hàng chục refresh đang chạy trên các JVM dù đã có single-flight local.
- DB QPS tăng **trước thời điểm TTL** sau khi bật thuật toán xác suất.
- Số key hot được theo dõi hoặc timer riêng tăng không giới hạn.
- Redis lock lease hết hạn rồi loader cũ ghi đè revision mới.
- L1 Caffeine còn trả dữ liệu cũ sau khi Redis L2 đã được invalidated theo chính sách.

## 12. Kiểm thử probabilistic refresh và concurrency

Không nên dùng test “chạy may rủi” rồi mong một request trúng xác suất. Hãy **kiểm soát Clock, RNG, loader và barrier** để chủ động kiểm tra từng nhánh.

| Tình huống | Cách thử | Điều phải đúng |
| --- | --- | --- |
| Còn xa hard expiry | Inject `now` và RNG phù hợp | Đa số không trigger theo xác suất đã tính |
| Gần hard expiry | Cố định `U` để xác suất trigger | Request thử refresh khi đủ điều kiện |
| Hai request cùng trigger | Dùng `CountDownLatch` chặn loader | Chỉ một leader refresh trong phạm vi single-flight |
| Hard expiry khi refresh đang chạy | Tiến Clock vượt deadline | Không trả bản đã quá hạn nếu hợp đồng không cho phép |
| Refresh lỗi | Loader ném exception | Không thay entry cũ bằng lỗi, có backoff và metric |
| DB chậm đột biến | Tăng `δ` mô phỏng | Refresh budget không bị phá do xác suất tăng |
| Key cold | Không gửi request trong thời gian dài | Không tạo refresh nền không cần thiết |
| Hot key trên ba JVM | Các JVM cùng thử refresh | Distributed coordination giới hạn lượt nạp nguồn |
| Lease hết hạn | Pause leader A, để B nhận lock | A không ghi bản cũ sau khi tỉnh lại |
| DB commit giữa load/put | Barrier sau DB đọc, invalidation rồi thả loader | Guard từ chối stale-fill |
| Redis epoch bị reset | Mô phỏng metadata mất | Không tái sử dụng generation cũ không an toàn |
| Event invalidation mất | Dừng consumer sau commit | Có TTL/retry/replay hoặc đường đọc an toàn theo SLO |
| Cache theo tenant/locale | Trùng ID khác tenant hoặc biến thể ngôn ngữ | Không refresh/put nhầm phạm vi dữ liệu |
| TTL jitter | Tạo nhiều key cùng lúc | Hard deadline không bị kéo dài quá chính sách |

Ví dụ dùng `CountDownLatch` để ép stale-fill:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

// Chạy trong thread refresh:
ProductView fresh = repository.loadFromPrimary("t17", 42L);
loadedOld.countDown();

if (!allowPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Timed out waiting to publish");
}

// Thread điều phối đã commit DB revision mới + invalidation.
// Phải dùng guardedPut; bản đọc cũ không được ghi đè.
cacheCoordinator.guardedPut("t17", 42L, fresh);
~~~

Đây là **khung test**; trong integration test cần chủ động tổ chức thread và transaction, truyền `expectedGeneration` từ lúc bắt đầu load. Test method có `@Transactional` mặc định rollback trong Spring Test có thể khiến listener `AFTER_COMMIT` không chạy; hãy dùng transaction có commit thực để kiểm chứng thứ tự.

## 13. Bài thực hành cuối: chọn giữa xác suất và mức độ phổ biến

Xây một dịch vụ nhỏ:

~~~text
Product(id, tenantId, name, revision)
GET   /products/{id}
PATCH /products/{id}/name
~~~

Dùng Caffeine trong một JVM, sau đó thử nhiều instance với Redis. Xây ba biến thể cùng một workload:

1. **TTL thuần:** cache-aside `expireAfterWrite`/Redis TTL, có giới hạn dung lượng và baseline latency/DB QPS.
2. **Probabilistic early refresh:** dùng xác suất `exp(-r / (βδ))` hoặc chính sách theo cửa sổ có RNG được tiêm; chạy refresh bất đồng bộ, single-flight theo key, executor có giới hạn.
3. **Popularity-aware:** duy trì request rate gần đây và ưu tiên refresh hot key; cold key chờ request sau, có giới hạn số key theo dõi và quota.
4. **Đảm bảo đúng đắn:** invalidation chỉ sau commit, revision/generation guard, không trả stale quá hard deadline, test loader cũ put sau update.
5. **Thử hệ phân tán:** nhiều JVM, Redis lock có owner token và lease, failover/timeout, L1 stale, backoff và retry.
6. **Báo cáo:** so sánh p50/p95/p99, hit/miss, refresh/giây, concurrent DB reads, cache memory, freshness và số lần reject stale publish.

### Câu hỏi tự đánh giá

- Tại sao cùng một hot key có thể gây stampede ngay khi TTL hết?
- Công thức `P = exp(-r / (βδ))` thay đổi thế nào khi `r`, `β` hoặc `δ` tăng?
- Nếu xác suất refresh mỗi hit là 1% và có 1.000 hit/giây, liệu chỉ một loader sẽ chạy không?
- Vì sao nên dùng popularity trong **cửa sổ gần đây** thay vì tổng hit mọi thời điểm?
- Key lạnh có cần một timer refresh riêng không? Tại sao?
- `refreshAfterWrite` trong Caffeine có phải refresh đúng theo đồng hồ mà không cần request không?
- Tại sao Spring `@Cacheable` không tự cung cấp probabilistic refresh?
- TTL jitter giải quyết stampede của nhiều key hay chắc chắn chặn stampede một hot key?
- Khi distributed lock hết lease, cơ chế nào chặn leader cũ ghi đè value mới?
- Vì sao một refresh nạp trước invalidation cần generation/revision guard?
- Làm sao đo rằng refresh sớm giảm p99/DB QPS thay vì chỉ làm tăng số lần load?
- Nếu dữ liệu là quyền truy cập vừa bị thu hồi, có thể chờ random refresh để cập nhật không?

**Kết luận:** Làm mới sớm theo xác suất hoặc độ phổ biến giúp **phân tán thời điểm nạp và ưu tiên những bản cache có giá trị tái sử dụng cao**, từ đó giảm nguy cơ cache stampede khi TTL đến hạn. Nhưng đây là chính sách **quyết định khi nào thử refresh**, không phải cơ chế bảo đảm chỉ một loader hoặc bảo đảm dữ liệu mới. Kết hợp single-flight/distributed coordination, TTL và invalidation hợp lý, revision guard, giới hạn tải nguồn và chỉ số vận hành để đạt mục tiêu DATA_CACHING: giảm độ trễ và tải nguồn mà vẫn bảo vệ tính đúng đắn, độ mới và dung lượng.
