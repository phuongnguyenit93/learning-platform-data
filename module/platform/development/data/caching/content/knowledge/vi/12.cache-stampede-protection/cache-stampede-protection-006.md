# Phân tán thời điểm hết hạn bằng TTL ngẫu nhiên

> **Chương:** Chống dồn tải  
> **Module:** DATA_CACHING

Giả sử ứng dụng khởi động và nạp trước 12.000 cache key trong vài giây, tất cả đều có TTL cố định **300 giây**. Khoảng năm phút sau, các key gần như cùng hết hạn. Nếu một đợt truy cập tiếp theo cần chúng, database hoặc API nguồn có thể phải phục vụ hàng nghìn lần nạp lại trong một khoảng rất ngắn. Đây là một dạng **dồn tải khi cache hết hạn đồng loạt** (*synchronized expiration*), góp phần tạo ra *cache stampede*.

Một kỹ thuật đơn giản là **TTL jitter**: thay vì đặt cùng một thời hạn cho mọi entry, ta lấy ngẫu nhiên một TTL trong một **khoảng đã kiểm soát**. Những entry được ghi cùng lúc sẽ có deadline khác nhau, làm giảm mức tập trung của cache miss và lượt tải nguồn.

Bài học thuộc **DATA_CACHING**, nơi thiết kế cache nhằm giảm độ trễ và tải nguồn dữ liệu nhưng vẫn giữ tính đúng đắn, độ mới và dung lượng. Trong chương **Chống dồn tải**, chúng ta học cách tính TTL ngẫu nhiên, chọn giới hạn phù hợp với nghiệp vụ, triển khai qua Redis, Caffeine và Spring Cache, rồi đo hiệu quả kết hợp với single-flight, invalidation, eviction và cache phân tán.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích vì sao **TTL cố định** của nhiều key được nạp cùng thời điểm dễ gây một đợt miss tập trung.
2. Phân biệt jitter **trừ bớt thời hạn**, jitter **đối xứng** và jitter **chỉ cộng thêm**, kể cả hệ quả đối với giới hạn độ cũ.
3. Tính khoảng TTL, deadline, TTL kỳ vọng và mức tăng tần suất tái nạp do jitter.
4. Chọn biên jitter dựa trên thời hạn độ mới, chi phí nguồn, đặc điểm hot/cold và phân phối thời điểm ghi cache.
5. Cấu hình TTL ngẫu nhiên theo entry với Redis và Caffeine, đồng thời hiểu giới hạn cấu hình mặc định của Spring Cache.
6. Giải thích vì sao TTL jitter **không thay thế** single-flight theo key, điều tiết tải, invalidation sau commit hoặc kiểm tra version.
7. Kiểm thử tính đúng đắn của phạm vi thời hạn, đo tải nguồn và đánh giá giảm đỉnh miss trong production.

## 2. Cache stampede có những hình thức nào?

**Cache stampede** là hiện tượng nhiều yêu cầu phải tải lại cùng lúc và làm nguồn dữ liệu quá tải hoặc tăng độ trễ. Cần tách hai trường hợp:

| Hiện tượng | Ví dụ | TTL jitter giúp được gì? |
| --- | --- | --- |
| **Nhiều key hết hạn đồng loạt** | 12.000 key được warm-up lúc 09:00, TTL 5 phút, đồng loạt miss gần 09:05. | **Có ích**: phân tán deadline của các key trên một khoảng thời gian. |
| **Nhiều request cùng miss một hot key** | 1.000 request cùng đọc `product:42` ngay sau khi entry hết hạn. | **Không giải quyết gốc rễ**: key đó vẫn chỉ có một deadline; cần single-flight/giới hạn nguồn. |
| **Một nhóm key bị invalidation đồng loạt** | Sửa bảng giá và tăng generation của toàn bộ nhóm sản phẩm. | Ít tác dụng trực tiếp: key bị vô hiệu hóa theo sự kiện, không phải do TTL. |
| **Cache trống sau restart/flush** | Hệ thống mất toàn bộ Redis hoặc triển khai mới rồi request cùng tải nguồn. | Không ngăn đợt miss đầu tiên; chỉ giúp phân tán **những lần hết hạn tiếp theo**. |
| **Nguồn lỗi rồi khách hàng retry hàng loạt** | 500 request cùng nhận timeout và retry cùng lúc. | TTL jitter **khác** retry jitter; cần backoff/circuit breaker/retry budget. |

Như vậy, TTL jitter là **một lớp bảo vệ** cho *correlated expiry across keys*. Dù áp dụng hoàn hảo, hệ thống vẫn phải có chính sách cho **same-key concurrency**, nguồn lỗi và cache miss do nguyên nhân khác.

## 3. Vấn đề của TTL cố định: minh họa trên trục thời gian

Giả sử mỗi entry có TTL sau ghi 300 giây và 6 key được tạo cùng thời điểm `t=0`:

~~~text
Thời điểm tính bằng giây:

                  t=0                              t=300
                   |                                 |
product:1       WRITE ------------------------------- EXPIRE
product:2       WRITE ------------------------------- EXPIRE
product:3       WRITE ------------------------------- EXPIRE
category:1      WRITE ------------------------------- EXPIRE
category:2      WRITE ------------------------------- EXPIRE
homepage        WRITE ------------------------------- EXPIRE

Nếu cả sáu key được hỏi ngay sau t=300 -> cùng MISS.
~~~

Trong hệ thống lớn, tình huống này thường xuất hiện khi:

- Cache được **prewarm** bằng một batch job.
- Nhiều key phát sinh sau một lần deploy/restart.
- Một job làm mới hàng nghìn key trên cùng lịch cron.
- Một đoạn code invalidation rồi ghi lại toàn bộ key theo cùng TTL.
- Hệ thống có các nhóm người dùng cùng mở trang/ứng dụng vào một mốc giờ.

Nếu dữ liệu nguồn phải xử lý nặng, spike miss có thể kéo theo tăng connection pool wait, queue, CPU, timeout. Các timeout lại dẫn đến retry, tạo vòng phản hồi khiến nguồn càng quá tải.

**Điểm tinh tế:** một key hết hạn **không tự động** tạo ngay một truy vấn nguồn. Truy vấn chỉ phát sinh khi có request/refresh cần key đó. Do vậy “nhiều deadline trùng nhau” là **điều kiện thuận lợi** cho dồn tải, không phải bằng chứng rằng số query nguồn chắc chắn bằng số key hết hạn.

## 4. TTL ngẫu nhiên là gì?

Với TTL cơ sở `B`, thay vì gán `TTL = B` cho mọi entry, ta chọn một giá trị ngẫu nhiên riêng khi entry được tạo hoặc cập nhật:

~~~text
TTL(entry) = choose_random_ttl(base = B, jitter_range = J)

expiration_deadline(entry) = cache_write_time(entry) + TTL(entry)
~~~

Ví dụ chọn TTL từ **240 đến 300 giây**:

~~~text
product:1      -> 244 s
product:2      -> 292 s
product:3      -> 263 s
category:1     -> 278 s
category:2     -> 299 s
homepage       -> 251 s
~~~

Các key được ghi gần nhau nhưng hết hạn tại những thời điểm khác nhau:

~~~text
t=0           t=240             t=270             t=300
 |              |                 |                 |
 |  product:1 expires
 |                       homepage expires
 |                           product:3 expires
 |                                category:1 expires
 |                                         product:2 expires
 |                                           category:2 expires
~~~

Các con số ở trên chỉ minh họa một lần lấy mẫu. TTL **không được chọn lại ở mỗi lần đọc** nếu mục tiêu là giới hạn tuổi từ lần ghi; chọn lại theo mỗi lượt đọc sẽ tạo ngữ nghĩa gần với *expire after access* hoặc một dạng gia hạn TTL, có thể làm key nóng tồn tại quá lâu.

## 5. Ba cách tạo jitter và ranh giới độ mới

Gọi `B > 0` là TTL cơ sở, `J >= 0` là biên dao động tính bằng giây.

### 5.1. Jitter trừ bớt (subtractive jitter)

~~~text
TTL = B − U(0, J)
Khoảng TTL: [B − J, B]
~~~

Với `B = 300`, `J = 60`:

~~~text
TTL ∈ [240, 300] giây
TTL kỳ vọng nếu phân phối đều liên tục ≈ 270 giây
~~~

Đây thường là lựa chọn **dễ bảo vệ giới hạn tuổi tối đa**: không entry nào được gia hạn quá `B` chỉ vì jitter. Đánh đổi là entry hết hạn **sớm hơn trung bình**, làm tăng số lần nạp lại nếu key được đọc thường xuyên.

### 5.2. Jitter đối xứng (symmetric jitter)

~~~text
TTL = B + U(−J, +J)
Khoảng TTL: [B − J, B + J]
~~~

Với `B = 300`, `J = 30`, thời hạn trải từ 270 đến 330 giây. Trung bình vẫn khoảng 300 giây với phân phối đều, nhưng có entry sống **lâu hơn TTL cơ sở**.

Nếu yêu cầu độ mới quy định “không giữ bản sao quá 300 giây từ lần ghi”, phương án này **vi phạm giới hạn đó** khi TTL ngẫu nhiên lớn hơn 300. Khi có hard limit, phải chọn lại `B` hoặc chỉ dùng jitter trừ bớt.

### 5.3. Jitter chỉ cộng thêm (positive jitter)

~~~text
TTL = B + U(0, J)
Khoảng TTL: [B, B + J]
~~~

Nếu dùng `B = 300`, `J = 60` thì mọi entry sống tối thiểu 300 giây nhưng một số sống tới 360 giây. Phù hợp khi **300 giây là mức tối thiểu mong muốn cho tiết kiệm tải** và nghiệp vụ cho phép giữ dài hơn. Không nên dùng nếu 300 giây là **tuổi tối đa** chấp nhận.

| Kiểu jitter | Với B=300, J=60 | TTL trung bình (đều) | Có vượt 300 giây không? |
| --- | --- | --- | --- |
| Trừ bớt | 240–300 s | 270 s | **Không** |
| Đối xứng | 240–360 s | 300 s | **Có** |
| Chỉ cộng | 300–360 s | 330 s | **Có** |

**Không có cách lấy mẫu nào thay được hợp đồng nghiệp vụ.** Trước khi chọn, phải xác định rõ `B` đại diện cho **TTL chuẩn**, **giới hạn độ cũ tuyệt đối** hay **mục tiêu giảm tải**.

## 6. Jitter theo tỷ lệ phần trăm

Thay vì truyền `J` bằng giây, hệ thống có thể cấu hình tỷ lệ `α`, ví dụ `α = 0,20` (20%).

Với jitter trừ bớt:

~~~text
u = một mẫu ngẫu nhiên phân phối đều trong [0, 1]
TTL = B × (1 − α × u)

B = 300 s
α = 0,20
TTL ∈ [240 s, 300 s]
~~~

Ví dụ pseudocode:

~~~java
long sampleSubtractiveSeconds(long baseSeconds, double jitterFraction) {
    if (baseSeconds <= 0) throw new IllegalArgumentException("baseSeconds");
    if (jitterFraction < 0.0 || jitterFraction >= 1.0) {
        throw new IllegalArgumentException("jitterFraction");
    }
    double u = ThreadLocalRandom.current().nextDouble();
    long seconds = (long) Math.floor(
        baseSeconds * (1.0 - jitterFraction * u));
    return Math.max(1L, seconds);
}
~~~

Đoạn mã biểu đạt **TTL nguyên giây**; phép làm tròn có thể khiến min thực tế khác chút ít so với mô hình liên tục. Hệ thống nên xác nhận cả min/max sau làm tròn, không chỉ tính toán bằng số thực. Với các TTL rất lớn, cần kiểm tra phép biến đổi số/overflow theo giới hạn loại dữ liệu và backend.

**Không dùng** một mẫu `u` duy nhất cho **tất cả entry trong batch**, vì làm như vậy tất cả vẫn nhận cùng TTL. Mỗi entry cần một giá trị đủ độc lập hoặc một phương pháp phân bố key có chủ đích.

## 7. Tính toán mức độ phân tán tải: 12.000 key

Ta giả định:

1. Có **12.000 key** được ghi trong cùng một thời điểm.
2. Tất cả sẽ có request truy cập rất sớm sau khi hết hạn.
3. Mỗi key chỉ cần **một lượt nạp nguồn** nhờ có single-flight theo key.
4. TTL được chọn độc lập, gần đều trong khoảng 240–300 giây.

**TTL cố định 300 giây:** một số lượng lớn key có thể miss tập trung gần giây 300.

**Jitter đều trong 60 giây:** số deadline rơi vào một khoảng 1 giây có kỳ vọng:

\[
E[N_{1s}] = 12{,}000 \times \frac{1}{60} = 200
\]

Tức là có thể dàn các deadline trên khoảng một phút, thay vì tạo một “vách” deadline tại đúng mốc 300 giây. Các bucket thực tế sẽ dao động do lấy mẫu ngẫu nhiên; nếu request đến trễ hoặc có hot/cold skew, lượt nạp nguồn thực tế cũng không trùng với histogram deadline.

**Không được suy rằng nguồn chắc chắn chỉ chịu 200 QPS.** Phép tính chỉ là **số expiration kỳ vọng mỗi giây** theo giả định độc lập/phân phối đều. Thực tế còn phụ thuộc request rate, thời gian nạp, retry, số instance, capacity, refresh và single-flight.

### Chi phí tăng do TTL ngắn hơn

Nếu một key luôn được đọc và phải nạp lại sau mỗi lần hết hạn, TTL cố định 300 giây cho nhịp tái nạp lý tưởng khoảng một lần/300 giây. Với jitter trừ bớt đều 240–300 giây, thời hạn trung bình là 270 giây.

~~~text
Nhịp nạp lý tưởng với TTL cố định: 1 / 300 s
Nhịp nạp xấp xỉ với TTL jitter:   1 / 270 s
Tỷ số: 300 / 270 ≈ 1,111
~~~

Nghĩa là nhịp nạp có thể tăng khoảng **11,1%** trong mô hình idealized này. Đây là đánh đổi: **giảm đỉnh tải bằng cách chấp nhận một ít công việc tái nạp sớm hơn**. Với key lạnh, không có request sau expiration thì không nhất thiết phát sinh lần tải nào.

## 8. Chọn biên jitter dựa trên giới hạn độ mới

Giả sử dữ liệu sản phẩm được phép giữ tối đa 5 phút từ lần cache ghi nếu không có invalidation. Ta đặt:

~~~text
max_ttl = 300 s
min_ttl = 240 s
TTL random trong [min_ttl, max_ttl]
~~~

Như vậy jitter **không làm kéo dài quá 300 giây**. Nhưng đây mới là hạn tuổi **kể từ khi ghi vào cache**, chưa chắc là tuổi thật của dữ liệu nguồn. Nếu loader đọc replica chậm hoặc snapshot cũ, value được ghi lại lúc `t` có thể đã cũ tại thời điểm đó. Nếu cần giới hạn theo **tuổi dữ liệu nguồn**, phải lưu timestamp/version nguồn và kiểm tra phù hợp.

### Quy trình đặt thông số

1. **Xác định SLO độ mới:** người dùng chấp nhận bản sao cũ tối đa bao lâu, tính từ sự kiện nguồn nào?
2. **Đặt max TTL:** phải không vượt biên chấp nhận nếu TTL là lớp bảo vệ chính, chưa kể độ trễ nguồn.
3. **Chọn độ rộng jitter:** đủ phân tán batch expiration nhưng không làm lượt tái nạp trung bình tăng quá mạnh.
4. **Đặt min TTL hợp lý:** tránh entry bị hết hạn quá sớm trong khi chưa đủ thời gian để tái sử dụng.
5. **Phân nhóm cache:** product detail, search page, summary và negative result có thời hạn và chi phí riêng.
6. **Đo trên lưu lượng thực:** xem origin peak QPS, p95/p99, hit rate, memory, số value cũ và incident.

Nếu dữ liệu có thay đổi cần thấy gần tức thời, phải có **invalidation/update sau commit**, event/outbox hoặc version barrier. TTL jitter **không đảm bảo** request sau khi người dùng vừa ghi dữ liệu sẽ đọc được bản mới.

## 9. Độc lập giữa các key và tránh tái đồng bộ

Để giảm tương quan thời điểm hết hạn, cần quan tâm không chỉ công thức jitter mà còn **nơi và khi nào lấy mẫu**.

### 9.1. Lấy mẫu riêng khi entry được ghi

~~~text
Đúng:
  put(keyA) -> random TTL A
  put(keyB) -> random TTL B
  put(keyC) -> random TTL C

Sai:
  random TTL = 271 s (một lần ở đầu batch)
  put(keyA, 271)
  put(keyB, 271)
  put(keyC, 271)
~~~

Trong trường hợp sai, 3 key vẫn có deadline gần như trùng nhau. Tính ngẫu nhiên của một con số **không có tác dụng phân tán** nếu dùng chung số đó cho cả batch.

### 9.2. Không lấy mẫu lại khi đọc nếu muốn expire-after-write

Nếu mỗi lượt GET tự đặt lại TTL ngẫu nhiên:

~~~text
GET key -> SET/EXPIRE TTL random mới
~~~

thì một key nóng có thể sống mãi nhờ các lần truy cập. Đây là hành vi kiểu **sliding TTL / time-to-idle**, không phải TTL sau ghi. Nếu cần vừa giữ key nóng vừa buộc làm mới sau tuổi tối đa, phải kết hợp **deadline cứng từ lần ghi** với idle TTL hoặc version nguồn.

### 9.3. Random trên mỗi key hay jitter ổn định theo hash?

Có thể dùng **mẫu ngẫu nhiên mỗi lần ghi**, hoặc tính một độ lệch **ổn định từ hash(key, generation)**:

- Lấy mẫu mới mỗi lần ghi: đơn giản, các vòng refresh có thể phân bố lại deadline.
- Hash ổn định theo key: giúp phân bố tái lập, tiện kiểm thử và hạn chế hai instance dùng khác seed; nhưng khi cùng key được refresh ở các thời điểm khác nhau, deadline vẫn phụ thuộc thời gian ghi.
- Hash không phải công cụ bảo mật; phải dùng hàm/phân bố có tính đồng đều phù hợp, tránh chọn vài giá trị bucket quá ít gây tụ cụm.

Dù chọn kiểu nào, thử nghiệm phân phối thực tế rất quan trọng; **nhiều entry không tự đồng nghĩa các deadline độc lập** nếu ứng dụng dùng cùng biến global, cùng seed theo giây hoặc cùng một batch offset.

## 10. Redis: đặt TTL ngẫu nhiên trong cùng lệnh SET

Redis hỗ trợ đặt expiration khi ghi:

~~~redis
# Ví dụ ba lần ghi với TTL được tính riêng cho từng key.
SET tenant:acme:product:42 '{"id":42,"version":9}' EX 247
SET tenant:acme:product:43 '{"id":43,"version":5}' EX 292
SET tenant:acme:product:44 '{"id":44,"version":6}' EX 265

TTL tenant:acme:product:42
PTTL tenant:acme:product:43
~~~

`SET ... EX n` đặt value và TTL bằng **một lệnh Redis**, tránh cửa sổ value mới được công bố nhưng chưa có expiration nếu làm `SET` rồi `EXPIRE` riêng. `TTL` trả thời gian còn lại theo giây và `PTTL` theo mili giây; cả hai thay đổi theo thời gian đo, không phải giá trị mẫu ban đầu.

### Java với StringRedisTemplate

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;
import org.springframework.data.redis.core.StringRedisTemplate;

public final class JitteredRedisWriter {
    private final StringRedisTemplate redis;

    public JitteredRedisWriter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    // Mẫu riêng mỗi lần ghi, giới hạn [240, 300] giây.
    private Duration ttlForProduct() {
        long seconds =
            ThreadLocalRandom.current().nextLong(240, 301);
        return Duration.ofSeconds(seconds);
    }

    public void cacheProduct(String cacheKey, String json) {
        redis.opsForValue().set(cacheKey, json, ttlForProduct());
    }
}
~~~

`nextLong(240, 301)` lấy các số nguyên từ **240 đến 300** (301 là cận trên loại trừ). Các giá trị này chỉ minh họa; cấu hình thật phải phụ thuộc nhóm dữ liệu. Với service có nhiều tenant, `cacheKey` phải bao gồm đúng tenant/quyền/thuộc tính quyết định nội dung.

### Cần lưu ý gì khi dùng Redis?

- `GET` thông thường **không gia hạn TTL**. Nếu ứng dụng dùng `GETEX ... EX ...` hoặc gọi `EXPIRE` trên mỗi lượt đọc, chính sách có thể trở thành **sliding TTL**; jitter khi ghi không còn là deadline duy nhất.
- `SET key newValue` không kèm `EX`/`PX` hoặc `KEEPTTL` có thể làm mất expiration cũ. Nếu muốn jitter sau **mỗi lần ghi lại**, phải gán TTL mới có chủ đích.
- Redis có **active/lazy expiration**; thời điểm key bị xóa vật lý không nhất thiết trùng chính xác deadline. Nhưng request sau khi TTL đã qua không nên coi value hết hạn là hit hợp lệ.
- `maxmemory` và `maxmemory-policy` có thể loại key **trước khi TTL kết thúc**. Nếu dùng `volatile-ttl`, những key có TTL ngắn hơn còn có thể được ưu tiên eviction, làm kết quả phân phối miss khác mô hình chỉ xét thời gian.
- Nếu Redis cluster/replica hoặc có Caffeine L1, hiệu quả jitter và mức stale phải xét **từng tầng cache**.

## 11. Caffeine: per-entry TTL với Expiry

`expireAfterWrite(Duration.ofMinutes(5))` của Caffeine đặt **một thời hạn cố định** cho cả cache. Nếu cần TTL riêng cho mỗi entry, Caffeine cung cấp **`Expiry<K,V>`** để quyết định thời gian còn hiệu lực khi tạo, cập nhật hoặc truy cập.

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class ProductLocalCache {
    static long randomTtlNanos() {
        long seconds =
            ThreadLocalRandom.current().nextLong(240, 301);
        return Duration.ofSeconds(seconds).toNanos();
    }

    final Cache<String, ProductDto> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfter(new Expiry<String, ProductDto>() {
            @Override
            public long expireAfterCreate(
                    String key, ProductDto value, long currentTime) {
                return randomTtlNanos();
            }

            @Override
            public long expireAfterUpdate(
                    String key, ProductDto value,
                    long currentTime, long currentDuration) {
                return randomTtlNanos();
            }

            @Override
            public long expireAfterRead(
                    String key, ProductDto value,
                    long currentTime, long currentDuration) {
                return currentDuration;
            }
        })
        .recordStats()
        .build();
}
~~~

### Tại sao ba callback khác nhau?

1. `expireAfterCreate` lấy TTL ngẫu nhiên khi entry lần đầu xuất hiện.
2. `expireAfterUpdate` lấy TTL mới nếu entry được **thay thế/cập nhật**. Điều này mô phỏng expire-after-write có jitter.
3. `expireAfterRead` trả lại `currentDuration` để **không gia hạn deadline** chỉ vì cache hit.

`Expiry` diễn đạt **thời gian còn lại** bằng nanosecond theo API Caffeine; `currentDuration` là thời hạn còn lại phù hợp tại thời điểm callback. Nếu trả TTL ngẫu nhiên mới ở `expireAfterRead`, key sẽ có thể được gia hạn trên mỗi lượt đọc — một chính sách khác.

**Lưu ý:** constructor và tên `ProductDto` ở đây là giả định của ứng dụng. Đây là ví dụ cho cache trong **một JVM**, không có thông báo invalidation tự động tới instance khác. `maximumSize` có thể eviction sớm, nên TTL jitter **không phải lời hứa entry tồn tại trọn khoảng**.

## 12. Spring Cache: hiểu đúng cấu hình tĩnh và TTL theo entry

Spring Cache tách annotation (khi nào cache) khỏi provider (TTL/eviction thật sự). Với Caffeine:

~~~java
@Cacheable(cacheNames = "productDetails", key = "#p0 + ':' + #p1")
public ProductDto getProduct(String tenantId, Long id) {
    return repository.loadDetail(tenantId, id);
}
~~~

Nếu `CaffeineCacheManager` được cấu hình `expireAfterWrite(5 phút)` thì **mọi entry** của cache name đó dùng cùng mức hết hạn sau ghi. Muốn jitter theo entry, cần cấu hình manager bằng **custom `Expiry`** như ở mục trước; chỉ đặt `@Cacheable` không tự tạo ngẫu nhiên.

Với `RedisCacheManager`, cấu hình thông dụng:

~~~java
RedisCacheConfiguration config =
    RedisCacheConfiguration.defaultCacheConfig()
        .entryTtl(Duration.ofMinutes(5));

RedisCacheManager manager =
    RedisCacheManager.builder(redisConnectionFactory)
        .cacheDefaults(config)
        .build();
~~~

`entryTtl(Duration.ofMinutes(5))` là **TTL cố định** cho cấu hình đó, không tự có jitter cho từng cache write. Tùy **phiên bản Spring Data Redis**, có thể có API TTL động theo entry (chẳng hạn `TtlFunction`) hoặc custom writer/adapter. Khi không chắc phiên bản hỗ trợ, một đường cache-aside rõ ràng dùng `StringRedisTemplate.opsForValue().set(key, value, sampledTtl)` thường dễ giải thích và kiểm thử hơn.

**Ranh giới cần lưu ý:** nếu hệ thống vừa dùng `@Cacheable` với RedisCacheManager vừa dùng một đường SET thủ công có TTL ngẫu nhiên, hãy bảo đảm cả hai ghi cùng loại key theo **cùng chính sách**. Nếu một đường ghi vẫn dùng 300 giây cố định, các entry đi qua đường đó có thể tiếp tục đồng loạt hết hạn.

## 13. Gắn TTL jitter vào đúng điểm của cache-aside

Luồng cache-aside điển hình:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Cache service
    participant K as Redis / Caffeine
    participant DB as Source
    C->>S: GET product 42
    S->>K: GET key
    K-->>S: MISS
    Note over S: Single-flight theo key nếu cần
    S->>DB: SELECT product 42
    DB-->>S: Value version 9
    Note over S: Chọn TTL ngẫu nhiên theo policy
    S->>K: SET key=value với TTL đã chọn
    K-->>S: OK
    S-->>C: Value version 9
~~~

**Đặt jitter tại bước ghi cache**, không phải ở câu query database. Trường hợp request sau miss không được chọn làm leader cần **chờ kết quả tải chung**, không tự thực hiện lại query chỉ vì nó cũng có một RNG.

Một đoạn pseudocode rõ ràng:

~~~java
Result getCached(String key) {
    Result cached = cache.get(key);
    if (cached != null) return cached;

    return flights.call(key, () -> {
        Result secondRead = cache.get(key);
        if (secondRead != null) return secondRead;

        Result loaded = source.load(key);
        if (loaded.isCacheable()) {
            Duration ttl = policy.jitteredTtl(loaded.kind());
            cache.put(key, loaded, ttl);
        }
        return loaded;
    });
}
~~~

`flights`, `Result`, `cache.put` và `policy` là abstraction minh họa, không phải API chuẩn của Redis/Caffeine. Đường thực thi phải xử lý timeout, lỗi nguồn, cache write error, quyền truy cập và race khi nguồn thay đổi. Việc lấy mẫu TTL ngẫu nhiên **không** sửa được vấn đề một loader cũ ghi phiên bản cũ sau invalidation.

## 14. Một hot key vẫn cần single-flight

Ví dụ `product:42` nhận 1.000 request/giây. Dù TTL được rút ngẫu nhiên từ 240–300 giây, khi key này hết hạn thì **tất cả request trong khoảng nạp lại** đều có thể miss.

Nếu phép tải nguồn mất 80 ms, không có gộp tải, số request đi vào khoảng đó có thể xấp xỉ:

\[
1{,}000\ \text{request/s} \times 0.08\ \text{s} = 80\ \text{request}
\]

Đây là ước lượng trực giác theo lưu lượng đồng đều, không phải giới hạn cứng. **TTL jitter không làm 80 request này có deadline khác nhau**, bởi chúng đều truy cập **cùng một entry**.

Nên kết hợp:

| Biện pháp | Bảo vệ chủ yếu |
| --- | --- |
| **TTL jitter** | Dàn expiration của nhiều key được nạp cùng lúc. |
| **Single-flight theo key** | Gộp các request cùng miss **một key** trong một tiến trình/provider. |
| **Giới hạn concurrent loads** | Không để quá nhiều key khác nhau cùng tải làm nghẽn nguồn. |
| **Timeout/backpressure** | Bảo vệ nguồn và tài nguyên caller khi tải chậm/lỗi. |
| **Refresh trước hạn** | Chủ động dời chi phí nạp, tránh chuyển tất cả sang request vừa gặp miss. |
| **Stale-while-revalidate** | Trả tạm bản cũ trong lúc làm mới **nếu nghiệp vụ cho phép**. |
| **Circuit breaker / retry jitter** | Ngăn vòng lặp retry đồng bộ khi nguồn đang lỗi. |

Single-flight cục bộ không tự bảo đảm chỉ một leader ở **toàn cụm**. Nếu cần phối hợp giữa nhiều instance, phải dùng cơ chế phân tán phù hợp và xử lý lock lease, crash, timeout, fencing; không mặc định Redis dùng chung đã tự gộp các lượt nạp nguồn.

## 15. TTL jitter khác refresh jitter và retry jitter

Ba kỹ thuật đều có chữ “jitter” nhưng áp dụng cho **sự kiện khác nhau**:

| Loại | Thời điểm lấy mẫu | Mục tiêu |
| --- | --- | --- |
| **TTL jitter** | Khi cache entry được ghi/refresh theo policy. | Phân tán lúc entry hết hạn. |
| **Refresh schedule jitter** | Khi lên lịch làm mới nền. | Phân tán thời điểm gọi nguồn chủ động, ngay cả trước expiration. |
| **Retry backoff jitter** | Sau một lần gọi nguồn/Redis thất bại. | Tránh nhiều client retry cùng thời điểm. |

Không nên giải thích “đã random TTL” rồi bỏ retry policy. Nếu 1.000 client cùng nhận lỗi và đều retry sau đúng 100 ms, TTL jitter chẳng giúp giảm đợt retry đó.

### Một kết hợp điển hình

~~~text
Giới hạn tuổi entry: 300 giây.
Jitter expiration: TTL ∈ [240, 300] giây.
Refresh chủ động: có thể lên lịch riêng trước TTL theo load budget.
Source retry: exponential backoff + jitter + retry budget.
Tải cùng key: single-flight.
Tải nhiều key: global concurrency limit.
~~~

Refresh không nhất thiết tự động chạy khi TTL qua; nhiều cache chỉ làm refresh khi có request truy cập đủ điều kiện. Cần xác định **thời điểm refresh bắt đầu, có giữ old value hay không và khi lỗi thì xử lý gì**. Không suy rằng có refresh đồng nghĩa dữ liệu luôn mới.

## 16. Độ mới, version và transaction quan trọng hơn việc phân tán deadline

Một bản ghi nguồn thay đổi lúc 10:02 nhưng cache entry lúc 10:00 được chọn TTL 289 giây. Tới gần 10:04, cache có thể vẫn trả dữ liệu cũ nếu không invalidate. TTL jitter **không phát hiện database đã commit giá trị mới**.

Với dữ liệu có yêu cầu freshness:

1. **Sau commit** thay đổi nguồn, invalidate hoặc update các cache key phụ thuộc.
2. Nếu dùng event/outbox bất đồng bộ, chấp nhận và đo khoảng **commit-to-invalidation lag** hoặc dùng đường đọc có barrier khi cần.
3. Nếu loader đang tải bản cũ khi invalidation xảy ra, cần generation/version/fencing để tránh **stale repopulation**.
4. Với read-your-writes, một request có minVersion không được trả bản cache thấp hơn, dù TTL chưa hết.
5. Với cache danh sách/search, xét dependency theo predicate và membership, không chỉ key chi tiết.

Jitter còn có thể làm **kéo ngắn thời gian sống** của bản sao (subtractive jitter), giảm một số cơ hội đọc cũ; nhưng đó là hệ quả thống kê, **không phải cơ chế nhất quán được chứng minh**.

## 17. TTL ngẫu nhiên trong hệ thống nhiều tầng và nhiều instance

Một ứng dụng có thể dùng:

~~~text
Request -> Caffeine L1 (mỗi JVM) -> Redis L2 (dùng chung) -> Database
~~~

TTL được tính riêng ở mỗi tầng:

- **L1 Caffeine:** expiration cục bộ, có thể jitter để tránh nhiều entry trong một JVM hết hạn đồng loạt.
- **L2 Redis:** expiration chia sẻ, jitter để phân tán miss về database khi Redis key hết hạn.
- **Database:** lượt truy vấn thực chỉ xuất hiện nếu các tầng bên trên đều không có value đủ điều kiện.

### Trường hợp L1 và L2 hết hạn khác nhau

Nếu L1 còn version 8 với TTL dài nhưng Redis L2 đã hết hạn/tải version 9, request hit L1 vẫn có thể nhận version 8. Ngược lại, nếu L1 hết hạn sớm và Redis còn version 9, request miss L1 nhưng **hit L2**, không gây truy vấn database.

Đừng coi “jitter Redis 60 giây” là giảm tất cả lượt miss trong hệ thống đúng 60 giây: L1, load balancer, warm-up và traffic skew làm thay đổi phân phối. Cần đo **L1 hit, L2 hit, origin miss** tách riêng.

Nếu tăng tỷ lệ instance làm nhiều L1 cùng warm-up, chúng có thể có các deadline ngẫu nhiên khác nhau, nhưng khi L2 miss chung, nhiều instance vẫn có thể đồng thời nạp nguồn. Single-flight trong mỗi JVM không đủ nếu source capacity rất hạn chế và có hàng chục replica ứng dụng.

## 18. Mỗi nhóm dữ liệu nên có một khoảng jitter riêng

Không nên áp một TTL 240–300 giây cho mọi dữ liệu. Ví dụ:

| Cache group | TTL ví dụ | Gợi ý jitter | Lưu ý |
| --- | --- | --- | --- |
| **Product detail** | 5 phút tối đa | Trừ bớt trong 60 giây | Invalidate khi giá/tồn kho hiển thị đổi; không dùng TTL cho quyết định tồn kho giao dịch. |
| **Category/search page** | 2 phút tối đa | Trừ bớt trong 20 giây | Một thay đổi membership/sort có thể ảnh hưởng nhiều key; cần generation/invalidation. |
| **Homepage gợi ý** | 10 phút tối đa | Trừ bớt trong 2 phút | Có thể cân nhắc refresh chủ động để tránh giao diện chậm. |
| **Negative cache ABSENT** | 30 giây tối đa | Trừ bớt trong 6 giây | Phải xóa khi đối tượng được tạo; không cache timeout như không tồn tại. |
| **Lookup bất biến có version** | Có thể dài hơn | Biên nhỏ hoặc không cần | Key gắn version và capacity có thể quan trọng hơn jitter. |
| **Quyền, hạn mức, tồn kho quyết định** | Phụ thuộc hợp đồng nhất quán | Không dùng jitter làm bảo đảm chính | Phải xác minh nguồn có thẩm quyền/phiên bản khi cần. |

Đây là **các ví dụ minh họa**, không phải số TTL production được đề xuất chung. Cần xác định đặc điểm nguồn, chi phí nạp, độ mới cho phép, tần suất ghi và các phương thức invalidation trước khi chốt.

### Giá trị rỗng và lỗi tải

**Negative cache** là một entry hợp lệ nếu nguồn xác nhận `ABSENT`. Nó vẫn có TTL và có thể dùng jitter để phân tán lượt kiểm tra lại, nhưng nên giữ hạn đủ ngắn vì đối tượng mới có thể được tạo.

**Lỗi tải** như database timeout hoặc 503 **không phải** `ABSENT`. Không được đưa lỗi nguồn vào cache với TTL dài như một giá trị nghiệp vụ chỉ để “giảm stampede”. Nếu cần failure dampening, dùng circuit breaker hoặc lỗi tạm thời có thời hạn, thông báo rõ và có điều kiện phục hồi.

## 19. Dung lượng, eviction và cache churn

TTL trừ bớt làm entry hết hạn sớm hơn, có thể:

- Giảm số entry còn sống tại một thời điểm nếu truy cập ít.
- Tăng số lần nạp lại cho key được dùng đều đặn.
- Thay đổi áp lực memory và phân phối eviction.
- Tăng CPU serialize, Redis SET và thao tác ghi cache.

Với Caffeine, `maximumSize`/`maximumWeight` có thể loại entry **trước TTL ngẫu nhiên**. Với Redis, `maxmemory-policy` có thể tạo eviction sớm; nếu dùng `volatile-ttl`, key còn TTL ngắn có thể bị ưu tiên loại khi thiếu bộ nhớ. Khi xảy ra eviction quá nhiều, biểu đồ expiration đẹp **không có nghĩa origin QPS đã giảm**.

Đặt jitter quá rộng, chẳng hạn một số entry chỉ sống 2 giây trong khi source load mất 1 giây, có thể tạo **cache churn**: vừa ghi xong lại nhanh miss và lặp truy vấn. Đặt jitter quá hẹp có thể ít giúp phân tán deadline. Tuning phải xét khoảng tái sử dụng thực tế và số key đang hoạt động.

### Key nóng và key lạnh không mang cùng chi phí

Nếu một key hiếm khi được đọc, hết hạn sớm hơn không nhất thiết gây nguồn load. Nếu một key cực nóng, mỗi lần hết hạn đều có khả năng bị đọc ngay và sinh source load. Do đó, phân bố expiration theo **số key** không hoàn toàn đại diện cho phân bố **tải nguồn**. Với hệ thống lệch hot/cold, phải cân trọng số theo read rate và cost của từng key group khi đánh giá.

## 20. Thử nghiệm với đồng hồ giả và RNG có thể kiểm soát

Code tạo TTL ngẫu nhiên thường khó test nếu chỉ gọi RNG toàn cục. Nên đưa logic lấy mẫu vào một thành phần nhỏ có thể thay thế trong unit test.

~~~java
import java.time.Duration;
import java.util.random.RandomGenerator;

public final class JitterPolicy {
    private final RandomGenerator random;
    private final long minSeconds;
    private final long maxSeconds;

    public JitterPolicy(
            RandomGenerator random, long minSeconds, long maxSeconds) {
        if (minSeconds <= 0 || maxSeconds < minSeconds) {
            throw new IllegalArgumentException("Invalid TTL range");
        }
        this.random = random;
        this.minSeconds = minSeconds;
        this.maxSeconds = maxSeconds;
    }

    public Duration nextTtl() {
        if (minSeconds == maxSeconds) {
            return Duration.ofSeconds(minSeconds);
        }
        // Giả định maxSeconds đủ nhỏ để maxSeconds + 1 không overflow.
        long seconds = random.nextLong(
            minSeconds, maxSeconds + 1);
        return Duration.ofSeconds(seconds);
    }
}
~~~

`RandomGenerator` là interface Java 17. Trong test có thể truyền một RNG với seed cố định hoặc một fake trả chuỗi giá trị đã biết. Khi giá trị TTL có thể sát `Long.MAX_VALUE`, cần thiết kế cách lấy mẫu không tính `maxSeconds + 1` bị overflow; với TTL vài giây tới vài ngày ví dụ trên không gặp trường hợp đó.

### Bộ test quan trọng

1. **Giới hạn:** 10.000 lần sample đều nằm trong khoảng cấu hình, không có TTL 0 hoặc âm.
2. **Biên min/max:** fake RNG tạo được giá trị thấp nhất và cao nhất; kiểm tra tính bao gồm cận theo đúng hợp đồng.
3. **Mỗi entry được sample riêng:** khi nạp batch, xác minh TTL có biến thiên thay vì tất cả cùng một giá trị dùng chung.
4. **Đọc cache không gia hạn deadline:** với expire-after-write, GET không gọi lại RNG hoặc `EXPIRE`.
5. **Update cache chủ động:** entry được ghi lại phải nhận TTL mới theo chính sách, không vô tình mất TTL.
6. **Rollback/invalidation:** cache không công bố bản chưa commit; TTL random không làm mất event invalidate.
7. **Single-flight:** nhiều request cùng miss hot key vẫn chỉ có một leader trong phạm vi được bảo vệ.
8. **Phân phối:** kiểm tra histogram sample bằng tiêu chí thống kê có dung sai, tránh assert đòi các bucket bằng nhau tuyệt đối.

### Test Redis

~~~text
Given: min TTL 240s, max TTL 300s.
When: ghi 1.000 key mới, mỗi key dùng một mẫu TTL riêng.
Then:
  TTL/độ lệch ghi nhận nằm trong biên có sai số thời gian hợp lý.
  Thống kê TTL được chọn khi SET có phân bố trải đều đủ rộng.
  GET thường không làm mới deadline.
  Request sau expire nhận MISS theo semantics Redis.
~~~

Không dùng `TTL key` sau một khoảng thời gian khác nhau cho từng key rồi diễn giải nó trực tiếp là phân bố **TTL ban đầu**; thời gian từ `SET` tới lúc đo phải được tính hoặc tốt hơn là **ghi log/metric của TTL đã chọn ở đường write**.

## 21. Đo hiệu quả đúng cách trên production

Theo dõi cả **mức phân tán deadline** và **chi phí thực tế của cache miss**:

| Chỉ số | Mục đích |
| --- | --- |
| `cache_ttl_selected_seconds` (histogram) | Kiểm tra khoảng TTL thực tế, phát hiện code vẫn ghi TTL cố định. |
| `cache_expiration_events_total` / ước lượng | Thấy các nhóm thời điểm hết hạn; phụ thuộc khả năng provider. |
| `cache_hit_total`, `cache_miss_total` | So sánh tỷ lệ trúng/miss theo nhóm dữ liệu. |
| `origin_load_total`, origin QPS | Đo tải nguồn **thật**, không chỉ số key hết hạn. |
| **Origin QPS p95/peak** theo cửa sổ ngắn | Xem đỉnh tải sau warm-up/cron có hạ xuống không. |
| `origin_load_duration` và error/timeout rate | Xem áp lực nạp giảm hay làm nguồn xử lý chậm hơn. |
| `singleflight_leader_total`, `join_total` | Có bao nhiêu request đồng thời được gộp theo key. |
| `refresh_total` và refresh failures | Phân biệt tải chủ động với tải do miss. |
| Cache entry count, memory, eviction count | Jitter có gây churn hoặc thay đổi áp lực dung lượng. |
| API p50/p95/p99 latency | Người dùng có được lợi về độ trễ không. |
| Stale hit/version mismatch/invalidation lag | Độ mới không bị đánh đổi để giảm tải. |

**Đặc biệt:** đo **origin load thực phát sinh** và **mức đỉnh theo giây**, không kết luận thành công chỉ vì histogram TTL nhìn đều. Một đợt invalidation, Redis eviction hay frontend traffic burst có thể tiếp tục gây nguồn load lớn không liên quan tới expiration.

Không thêm toàn bộ cache key, user ID, tenant ID không giới hạn hoặc payload làm metric label; cardinality cao có thể phá vỡ hệ thống quan sát và rò thông tin. Có thể tổng hợp theo cache group, service, region và loại thao tác.

### A/B thực nghiệm

Thử trên cùng phân khúc traffic/nguồn:

~~~text
Nhóm A: TTL cố định 300s.
Nhóm B: TTL uniform 240..300s.

So sánh:
- Số lượt tải nguồn trên mỗi giờ.
- Đỉnh tải nguồn trong cửa sổ 1s / 10s.
- Cache hit/miss, latency p95/p99.
- Error rate/timeout khi nguồn áp lực.
- Số entry còn sống, eviction và age của dữ liệu.
~~~

Thời điểm warm-up, tần suất ghi, số key, lượng request và capacity phải đủ tương đồng để không nhầm thay đổi lưu lượng với tác dụng jitter. Nên đo cả lúc mới khởi động và lúc steady state; jitter có thể hiệu quả mạnh với batch warm-up nhưng ít khác biệt nếu key vốn đã được tạo rải rác.

## 22. Các lỗi triển khai thường gặp

1. **Lấy một TTL ngẫu nhiên cho cả batch:** vô tình tiếp tục đồng bộ deadline, chỉ dịch mốc.
2. **Mỗi GET lại chọn TTL mới:** thay expire-after-write thành sliding TTL, khiến key nóng có thể không hết hạn.
3. **Dùng jitter cộng/đối xứng khi TTL cơ sở là max freshness:** một số entry sống quá giới hạn.
4. **Biên quá rộng làm TTL cực ngắn:** hit rate giảm, cache churn và tải nguồn tăng.
5. **Dùng cùng seed theo thời gian ở nhiều process:** chuỗi pseudo-random có thể tương quan; nên dùng RNG phù hợp hoặc hash theo key/generation đã kiểm chứng.
6. **Chọn TTL 0/âm sau làm tròn:** backend có thể xem là không hợp lệ hoặc có semantics khác kỳ vọng.
7. **Redis SET quên expiration:** key có thể mất TTL; cơ chế jitter không còn tác dụng.
8. **Một nhánh @Cacheable vẫn ghi TTL tĩnh:** cache được tạo từ đường khác lại hết hạn đồng loạt.
9. **Tưởng TTL jitter chống stampede của hot key:** vẫn cần single-flight.
10. **Tưởng TTL jitter chữa retry storm:** vẫn cần backoff, jitter retry, circuit breaker và retry budget.
11. **Đo expiration thay vì origin load:** key hết hạn nhưng không ai đọc thì không tạo truy vấn.
12. **Quên read replica và transaction:** cache miss có thể nạp một bản dữ liệu stale nếu nguồn đọc chưa đạt version.
13. **Bỏ qua eviction khi bộ nhớ đầy:** entry có thể bị loại sớm hơn TTL được chọn.
14. **Không phân biệt negative cache và lỗi:** timeout không phải dữ liệu vắng mặt.
15. **Không kiểm tra đa tầng:** Redis jitter không tự đồng bộ với deadline Caffeine của các instance.

## 23. Tình huống thực hành

### Bài A — Chọn khoảng TTL để không vượt mức 5 phút

Yêu cầu: cache chi tiết được phép giữ tối đa 300 giây từ lần ghi. Hãy chọn một công thức jitter có độ rộng 60 giây và tính TTL kỳ vọng.

**Gợi ý:** `TTL = 300 − U(0,60)`; khoảng 240–300 giây, trung bình 270 giây nếu phân phối đều liên tục. Công thức đối xứng `300 + U(−60,60)` **không** phù hợp với hard max 300 giây.

### Bài B — TTL có thực sự giảm 500 request cùng miss?

Một key `homepage` nhận 500 request cùng lúc sau khi hết hạn. Jitter chọn TTL 273 giây cho entry đó. Tại sao nguồn vẫn có thể nhận hàng trăm truy vấn?

**Gợi ý:** jitter chỉ quyết định **một deadline cho một entry**. Các request vẫn cùng miss một key; cần gộp tải theo key, refresh có kiểm soát hoặc stale fallback nếu cho phép.

### Bài C — Batch chọn ngẫu nhiên sai cách

Code chạy:

~~~java
long ttl = ThreadLocalRandom.current().nextLong(240, 301);
for (String key : keys) {
    redis.opsForValue().set(key, payload(key), Duration.ofSeconds(ttl));
}
~~~

Đã có jitter chưa? Vấn đề gì còn lại?

**Gợi ý:** có một số TTL ngẫu nhiên cho cả batch nhưng **không phân tán các key trong batch**. Chuyển phép lấy mẫu vào vòng lặp hoặc dùng hàm lấy mẫu theo key.

### Bài D — Caffeine và Spring Cache

Ứng dụng dùng `@Cacheable` với `CaffeineCacheManager.expireAfterWrite(5m)`. Developer chỉ thêm hàm `randomTtl()` vào repository nhưng không gọi khi ghi cache. Điều gì xảy ra?

**Gợi ý:** vẫn là TTL cố định 5 phút. Cần nối TTL per-entry vào provider, ví dụ `Expiry`, hoặc thay đường điền cache theo thiết kế rõ ràng.

### Bài E — Dữ liệu nguồn thay đổi sau 30 giây

Key được cache tại 10:00 với TTL ngẫu nhiên 285 giây. Database commit giá mới tại 10:00:30. Có thể coi bản cache chắc chắn đúng tới hết TTL không?

**Gợi ý:** không; TTL không phát hiện nguồn thay đổi. Cần invalidate/update sau commit, version hoặc giới hạn freshness theo yêu cầu.

### Bài F — Đánh đổi tổng tải

Một nhóm hot key có TTL cố định 300 giây, đổi thành jitter uniform 240–300 giây. Ước lượng tỷ lệ tăng tần suất nạp trung bình theo mô hình mỗi lần hết hạn đều được truy cập lại ngay.

**Gợi ý:** `300 / 270 ≈ 1,111`, tức tăng khoảng **11,1%** lượt tái nạp trong mô hình đơn giản; đánh đổi này có thể chấp nhận nếu peak QPS giảm đáng kể.

### Bài G — Khi nào TTL jitter không cần thiết?

Các key chỉ được tạo ngẫu nhiên xuyên suốt ngày, giá trị bất biến theo version, ít trùng thời điểm hết hạn, nguồn rất rẻ. Jitter có chắc cần thiết?

**Gợi ý:** không. Nếu expiration đã được phân tán, thêm jitter có thể tăng churn mà ít giảm đỉnh tải. Hãy đo trước.

## 24. Checklist thiết kế và vận hành

- [ ] Xác định liệu đang có **nhiều key hết hạn cùng thời điểm**, hay **nhiều request miss một hot key**.
- [ ] Đo timestamp nạp cache, histogram expiration và **origin load peak**.
- [ ] Đặt **max TTL** theo độ mới cho phép; chọn trừ bớt jitter nếu không được vượt ngưỡng.
- [ ] Đặt **min TTL** đủ lâu để tránh cache churn và tái nạp quá sớm.
- [ ] Lấy mẫu riêng theo **entry/lần ghi**, không dùng chung một số cho toàn batch.
- [ ] Đảm bảo RNG hoặc hash tạo phân bố đủ rộng, không tương quan ngoài ý muốn.
- [ ] Đối với expire-after-write, không làm mới TTL trên mỗi lượt GET.
- [ ] Với Redis, ghi value + TTL **trong cùng lệnh** khi có thể; không để mất expiration.
- [ ] Với Caffeine, dùng `Expiry`/cấu hình phù hợp nếu cần per-entry TTL.
- [ ] Với Spring Cache, xác minh provider/phiên bản có TTL động hoặc kiểm soát đường ghi.
- [ ] Phân loại TTL theo cache group, có chính sách riêng cho negative result.
- [ ] Kết hợp single-flight theo key và giới hạn concurrent loads; không dựa vào jitter một mình.
- [ ] Có retry backoff, timeout, circuit breaker cho nguồn lỗi kéo dài.
- [ ] Xử lý invalidation sau commit, stale repopulation và read-your-writes khi cần.
- [ ] Theo dõi L1/L2, memory/eviction, source load, p95/p99, stale hit và lỗi.
- [ ] Kiểm thử cận TTL, phân phối, các nhánh ghi khác nhau và concurrency.

## Tổng kết

**TTL ngẫu nhiên (TTL jitter)** là cách chọn **thời gian sống khác nhau cho từng cache entry**, nhằm giảm hiện tượng nhiều key được tạo cùng lúc rồi **hết hạn đồng loạt**. Với dữ liệu có giới hạn tuổi tối đa, **jitter trừ bớt** như `TTL = 300 − U(0,60)` giúp phân tán deadline trong 240–300 giây mà không kéo dài quá 5 phút từ lần ghi cache. Đánh đổi là TTL trung bình ngắn hơn và có thể tăng số lượt tái nạp. Redis có thể gán TTL ngẫu nhiên bằng `SET ... EX` hoặc API ghi có `Duration`; Caffeine hỗ trợ per-entry TTL bằng `Expiry`; Spring Cache cần cấu hình provider/đường ghi phù hợp. Kỹ thuật này **không thay thế** single-flight cho hot key, refresh, giới hạn tải, retry backoff, invalidation sau commit hay kiểm tra version. Hãy xác nhận giá trị thực bằng **đỉnh tải nguồn, hit/miss, p95/p99, bộ nhớ và độ mới của dữ liệu**, thay vì chỉ nhìn các TTL đã được ngẫu nhiên hóa.
