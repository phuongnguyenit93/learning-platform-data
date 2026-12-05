# Thêm độ ngẫu nhiên vào TTL để tránh hết hạn đồng loạt

## 1. Vì sao cần ngẫu nhiên hóa TTL?

Trong hệ thống **DATA_CACHING**, cache giúp giảm độ trễ và tải lên nguồn dữ liệu chuẩn bằng cách giữ lại kết quả đã đọc hoặc tính toán. Tuy nhiên, nếu nhiều cache key được nạp gần như cùng lúc và đều có **time to live (TTL)** cố định, chúng cũng có thể hết hạn gần như cùng lúc. Khi các key đó tiếp tục được truy cập, nhiều yêu cầu sẽ đồng thời chuyển từ cache sang database hoặc API nguồn.

Hiện tượng nhiều key hết hạn cùng một đợt có thể tạo **expiration wave** (làn sóng hết hạn). Nó làm tăng tỷ lệ cache miss, thời gian đáp ứng và số lượt truy vấn nguồn trong một khoảng ngắn. **TTL jitter** là kỹ thuật thêm một lượng biến thiên có kiểm soát vào TTL của từng mục cache, để phân tán thời điểm hết hạn theo thời gian.

Ví dụ, một ứng dụng vừa triển khai có thao tác làm nóng **6.000 key** lúc 10:00:00. Với TTL cố định **120 giây**, các mục sẽ cùng đến thời điểm hết hạn vào khoảng 10:02:00. Nếu người dùng liên tục đọc các key đó, hệ thống có thể phải tải lại lượng lớn dữ liệu chỉ trong một đợt.

Nếu các key nhận TTL ngẫu nhiên trong khoảng **90–120 giây**, thời điểm hết hạn được phân tán từ khoảng 10:01:30 tới 10:02:00. Mỗi key vẫn có thời gian tồn tại hữu hạn, nhưng số key tới hạn trong cùng một thời điểm kỳ vọng thấp hơn.

~~~mermaid
flowchart LR
    subgraph F["TTL cố định"]
      F1["Nhiều key được nạp cùng lúc"] --> F2["Tất cả TTL = 120 giây"]
      F2 --> F3["Hết hạn tập trung"]
      F3 --> F4["Nhiều MISS và truy vấn nguồn cùng đợt"]
    end
    subgraph J["TTL có jitter"]
      J1["Nhiều key được nạp cùng lúc"] --> J2["Mỗi key được gán TTL khác nhau"]
      J2 --> J3["Hết hạn trải trên nhiều thời điểm"]
      J3 --> J4["Tải nạp lại được phân tán"]
    end
~~~

Điểm cần phân biệt: **TTL jitter giải quyết đồng bộ thời điểm hết hạn giữa nhiều key; nó không tự xử lý nhiều request cùng miss trên một key rất nóng**. Trường hợp sau là một dạng **cache stampede** cần phối hợp lượt tải, chẳng hạn single-flight, khóa phù hợp hoặc làm mới chủ động.

## 2. Bản chất của TTL: thời hạn của bản sao, không phải lịch cập nhật nguồn

Một bản sao được nạp tại thời điểm **t** với TTL **T** thì thường được xem là hết hạn khi tới khoảng **t + T** theo quy tắc của cache. Cache có thể dọn mục vật lý muộn hơn, nhưng thao tác đọc đúng chuẩn không nên coi giá trị đã hết hạn là hit.

Cần tách ba khái niệm:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **TTL** | Thời gian tồn tại tối đa của một lần ghi/nạp theo chính sách cache | Một mục được lưu 108 giây |
| **Expiration** | Mốc mục hết hạn và không còn dùng như bản sao hợp lệ | Giá trị nạp lúc 10:00 sẽ hết hạn khoảng 10:01:48 |
| **Eviction** | Loại mục do giới hạn tài nguyên hoặc chính sách dung lượng | Caffeine loại mục để duy trì giới hạn số entry; Redis có thể loại key dưới áp lực bộ nhớ |

Một key có thể bị eviction **trước khi** TTL kết thúc. Ngược lại, TTL hết hạn **không** có nghĩa cache bắt buộc chủ động tải phiên bản mới ngay lập tức: theo mô hình cache-aside, chỉ khi có lần đọc tiếp theo và miss, ứng dụng mới quay về nguồn chuẩn để nạp.

TTL cũng không tự bảo đảm dữ liệu mới nhất. Ví dụ bản sao nạp lúc 10:00 với TTL 120 giây, nguồn chuẩn đổi lúc 10:00:10 thì bản sao vẫn có thể cũ cho tới khi cache bị vô hiệu hóa hoặc hết hạn. Nếu nghiệp vụ yêu cầu nhìn thấy dữ liệu mới ngay sau ghi, cần thiết kế **invalidation sau commit**, phiên bản dữ liệu, cơ chế nhất quán phù hợp hoặc đọc nguồn chuẩn tại điểm quyết định.

Trong bài này, mục đích của jitter là phân tán **thời gian hết hạn tính từ lần ghi cache**, đồng thời phải giữ TTL trong giới hạn độ mới cho phép.

## 3. Cách tính TTL jitter

### 3.1. Jitter giảm xuống: giữ TTL không vượt quá ngưỡng trên

Giả sử **T_max** là TTL lớn nhất được phép cấu hình và **J** là biên độ jitter. Mỗi lần nạp key, lấy một số ngẫu nhiên **X** trong đoạn từ 0 tới J:

\[
X \sim U(0,J), \qquad T_{\text{actual}} = T_{\max} - X
\]

Trong đó **U** biểu diễn phân phối đều. Khi thực thi bằng số giây nguyên, có thể lấy ngẫu nhiên đều trên các giá trị nguyên từ 0 đến J, bao gồm cả hai đầu. Điều kiện cơ bản:

\[
0 \le J < T_{\max}
\]

Với **T_max = 120 giây**, **J = 30 giây**:

\[
T_{\text{actual}} \in [90,120]\ \text{giây}
\]

Mỗi key được gán một TTL khi **SET / put / load**; các lần **GET** không tự lấy lại số ngẫu nhiên, trừ khi hệ thống cố ý sử dụng chính sách hết hạn theo truy cập.

**Tại sao chọn giảm xuống?** Nếu TTL tối đa 120 giây đã được chọn từ giới hạn độ cũ của dữ liệu, cộng ngẫu nhiên lên tới 150 giây sẽ kéo dài tuổi bản sao vượt ngân sách dự kiến. Jitter giảm xuống giữ TTL cấu hình không vượt 120 giây, đổi lại một số key hết hạn sớm hơn.

Lưu ý: ngay cả TTL 120 giây cũng không tự chứng minh giới hạn độ cũ thực tế là 120 giây kể từ lúc nguồn chuẩn thay đổi. Cuộc đua đọc/ghi có thể nạp lại giá trị cũ sau invalidation; hệ thống nhiều tầng còn có bản sao chưa được xóa. Giới hạn về độ mới của nghiệp vụ cần được kiểm chứng trên **toàn bộ đường dữ liệu**.

### 3.2. Jitter cộng lên: chỉ dùng nếu được phép kéo dài TTL

Một phương án khác là:

\[
T_{\text{actual}} = T_{\min} + U(0,J)
\]

Khi đó TTL trong khoảng từ **T_min** đến **T_min + J**. Cách này phù hợp nếu **T_min** thật sự là TTL tối thiểu và mọi giá trị trong khoảng cao hơn đều được nghiệp vụ chấp nhận.

Nếu **T_min** đang được hiểu là “TTL tối đa được phép” thì cách cộng sẽ làm sai yêu cầu độ mới. Trước khi áp dụng, phải gọi đúng tên ngưỡng: **mốc tối đa của tuổi cache**, **TTL mục tiêu** hay **mốc tối thiểu**.

### 3.3. Jitter đối xứng quanh TTL mục tiêu

Nếu **T_target** là TTL mong muốn trung bình và nghiệp vụ cho phép cả ngắn hơn lẫn dài hơn:

\[
T_{\text{actual}} = T_{\text{target}} + U(-J,+J)
\]

Ví dụ quanh 120 giây với J = 15 giây sẽ tạo khoảng 105–135 giây. Cách này giữ trung bình gần mức mục tiêu nhưng **không phù hợp** nếu 120 giây là ngưỡng tối đa cứng.

### 3.4. Chọn phân phối và đơn vị thời gian

Phân phối **đều (uniform)** thường đủ để bắt đầu vì dễ giải thích, quan sát và kiểm thử. Có thể sử dụng phân phối khác nếu tải truy cập hoặc thời hạn nghiệp vụ đòi hỏi, nhưng cần đánh giá cả phân phối TTL thực tế chứ không chỉ tên thuật toán.

Nếu có **N** key được tạo gần cùng lúc và jitter trải đều qua **W** giây, số key *đến hạn* kỳ vọng trong mỗi giây xấp xỉ:

\[
E[\text{key hết hạn/giây}] \approx \frac{N}{W}
\]

Với 6.000 key và cửa sổ rải khoảng 30 giây, kỳ vọng gần **200 key tới hạn mỗi giây** thay vì tập trung 6.000 key ở một mốc. Đây **không phải** số query DB/giây được bảo đảm: mỗi key chỉ gây tải nguồn nếu có request sau khi hết hạn, và một key nóng có thể gây nhiều lượt tải trùng nhau nếu không có cơ chế gom request.

Phân phối đều là kết quả thống kê, không đảm bảo mỗi giây chính xác bằng nhau. Với ít key, jitter ngẫu nhiên có thể vẫn tạo cụm; với nhiều key, phân bố thường mượt hơn.

## 4. Lựa chọn biên độ jitter mà không phá yêu cầu độ mới

**Jitter là một đánh đổi có chủ ý:** phạm vi càng rộng thì các key càng ít có nguy cơ hết hạn đồng loạt, nhưng TTL trung bình cũng thay đổi và hit rate có thể giảm.

Với công thức jitter giảm xuống và phân phối đều liên tục, TTL trung bình:

\[
E[T_{\text{actual}}] = T_{\max} - \frac{J}{2}
\]

Nếu **T_max = 120 giây**, **J = 30 giây**, TTL trung bình xấp xỉ **105 giây**, giảm **12,5%** so với TTL cố định 120 giây. Điều này **không tương đương** hit rate giảm 12,5% vì hit rate còn phụ thuộc phân bố truy cập theo key, eviction, nạp lại và các lần invalidation.

| Cấu hình minh họa | Khoảng TTL có thể nhận | TTL trung bình xấp xỉ | Đánh đổi |
| --- | --- | --- | --- |
| 120 giây, J = 0 | 120 giây | 120 giây | Không phân tán mốc hết hạn |
| 120 giây, J = 12 giây | 108–120 giây | 114 giây | Biến thiên nhỏ, giảm TTL trung bình ít |
| 120 giây, J = 30 giây | 90–120 giây | 105 giây | Phân tán rộng hơn, có thêm lượt nạp sớm |
| 120 giây, J = 60 giây | 60–120 giây | 90 giây | Có thể tăng miss đáng kể với dữ liệu ít được truy cập |

Các con số là ví dụ tính toán, **không phải** khuyến nghị đặt J cố định cho mọi hệ thống.

Trình tự quyết định hợp lý:

1. Xác định loại dữ liệu, nguồn chuẩn, quy tắc khi nguồn thay đổi và **mức độ cũ được phép**.
2. Chọn **T_max** không vượt giới hạn TTL phù hợp với nghiệp vụ; nếu cần nhất quán mạnh, không dựa vào TTL để quyết định tính đúng đắn.
3. Ước lượng quy mô các key cùng được nạp: sau deployment, warm-up, import dữ liệu, khởi động nhiều node hoặc cùng thời điểm kết thúc một đợt refresh.
4. Chọn J thử nghiệm vừa đủ phân tán mốc hết hạn, luôn giữ **T_min = T_max - J > 0**.
5. Đo phân bố TTL, hit/miss, tốc độ tải nguồn và độ trễ người dùng; điều chỉnh theo kết quả thay vì suy ra từ công thức đơn lẻ.

Không nên dùng jitter lớn tùy ý với dữ liệu có TTL rất ngắn: jitter 25 giây trên TTL 30 giây có thể làm nhiều mục gần như không được tái sử dụng. Các mục có yêu cầu freshness hoặc độ an toàn khác nhau nên có **chính sách TTL riêng**, chẳng hạn cache chi tiết sản phẩm, danh sách tổng hợp và kết quả “không tìm thấy”.

## 5. Thêm jitter ở đâu trong luồng cache-aside?

Điểm tự nhiên nhất để gán TTL jitter là **lúc ghi giá trị vào cache sau một cache miss**, không phải mỗi lần đọc:

~~~mermaid
sequenceDiagram
    autonumber
    participant U as Bên gọi
    participant S as Dịch vụ
    participant C as Cache
    participant D as Nguồn chuẩn
    U->>S: Đọc product:tenant7:42
    S->>C: GET key
    alt Cache HIT
      C-->>S: Bản sao còn hạn
      S-->>U: Trả kết quả
    else Cache MISS
      C-->>S: Không có giá trị hợp lệ
      S->>D: Đọc dữ liệu chuẩn
      D-->>S: Giá trị mới
      S->>S: TTL = 120 - random(0..30) giây
      S->>C: SET key, value, TTL
      S-->>U: Trả kết quả
    end
~~~

Pseudocode độc lập với công nghệ:

~~~text
function ttlWithJitter(maxTtlSeconds, jitterSeconds):
    require maxTtlSeconds > 0
    require 0 <= jitterSeconds < maxTtlSeconds
    offset = randomIntegerInclusive(0, jitterSeconds)
    return maxTtlSeconds - offset

function readProduct(key):
    value = cache.get(key)
    if value exists and is valid:
        return value

    fresh = sourceOfTruth.load(key)
    if fresh exists:
        ttl = ttlWithJitter(120, 30)
        cache.set(key, fresh, ttl)
    return fresh
~~~

Trong mô hình này, nếu hai request cùng miss và tải một key đồng thời, chúng vẫn có thể cùng truy vấn DB; TTL jitter không giải quyết race đó. Để giảm miss trùng cùng key, bổ sung single-flight, khóa với timeout, cơ chế load đồng bộ của cache provider hoặc bảo vệ nguồn chuẩn theo nhu cầu.

### Jitter theo từng key hay theo từng lần ghi?

**Ngẫu nhiên mỗi lần ghi** là lựa chọn dễ hiểu: mỗi lần tạo/refresh giá trị sẽ lấy lại TTL. Cùng key ở hai lần nạp có thể nhận TTL khác nhau. Với hệ thống có nhiều key, cách này đủ tốt để giảm đồng bộ hóa do nạp hàng loạt.

**Jitter ổn định theo key** có thể tính một độ lệch từ hash của key rồi dùng lại qua các lần nạp. Cách này cho phép tái lập TTL dự kiến khi debug và không cần sinh số ngẫu nhiên ở mỗi lần ghi. Tuy nhiên:

- Nếu các key có phân bố hash kém hoặc số key ít, thời điểm hết hạn vẫn có thể tập trung.
- Nếu chỉ có một key rất nóng, độ lệch cố định của key không giải quyết nhiều request miss cùng lúc.
- Nếu dữ liệu thường được nạp lại hàng loạt ở cùng mốc, hash tốt có thể phân tán theo key; nếu các lần nạp xảy ra độc lập, độ ngẫu nhiên mỗi lần ghi cũng hiệu quả.

Chọn một chiến lược có thể kiểm thử và dùng nhất quán. Không được vô tình lấy một giá trị ngẫu nhiên **một lần khi khởi động ứng dụng** rồi áp cho mọi key: đó chỉ là TTL cố định mới của instance, có thể vẫn khiến tất cả mục của instance hết hạn đồng loạt.

## 6. Redis: đặt TTL ngẫu nhiên cho từng key

Redis hỗ trợ TTL ở mức **key**. Khi cache-aside nạp dữ liệu, dịch vụ có thể tính TTL trước rồi truyền vào lệnh ghi:

~~~redis
SET product:v1:tenant7:42 '{"id":42,"name":"Sản phẩm mẫu"}' EX 108
TTL product:v1:tenant7:42
~~~

Ở đây **108** là một TTL được lấy mẫu từ khoảng 90–120 giây. Lệnh **TTL** trả về thời gian còn lại tính bằng giây; kết quả sẽ giảm theo thời gian. Trong ứng dụng, cần đặt **giá trị và TTL cùng một thao tác có hỗ trợ expiration** để tránh tình huống ghi được key nhưng quên đặt thời hạn.

Với Java và **Spring Data Redis**, có thể tạo một hàm chọn TTL rồi dùng **StringRedisTemplate**:

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class CacheTtlPolicy {
    private CacheTtlPolicy() {}

    // Ví dụ: TTL tối đa 120 giây, jitter giảm xuống tối đa 30 giây.
    public static Duration ttlWithNegativeJitter(
            long maxTtlSeconds, long jitterSeconds) {
        if (maxTtlSeconds <= 0
                || jitterSeconds < 0
                || jitterSeconds >= maxTtlSeconds) {
            throw new IllegalArgumentException("Invalid TTL/jitter bounds");
        }
        long offset = ThreadLocalRandom.current()
                .nextLong(jitterSeconds + 1);
        return Duration.ofSeconds(maxTtlSeconds - offset);
    }
}
~~~

~~~java
// Nằm ở nhánh cache miss sau khi đã đọc được ProductDto từ nguồn chuẩn.
// redisTemplate là StringRedisTemplate; json là chuỗi đã serialize hợp lệ.
String key = "product:v1:" + tenantId + ":" + productId;
Duration ttl = CacheTtlPolicy.ttlWithNegativeJitter(120, 30);
redisTemplate.opsForValue().set(key, json, ttl);
~~~

Phương thức trên tạo TTL nguyên trong đoạn **[90, 120] giây**. Dòng ghi Redis có hạn dùng ngay trong thao tác SET. Code minh họa tập trung vào TTL; đường đọc, serialize, auth, invalidation, xử lý lỗi và chống nạp trùng cần được triển khai theo hợp đồng dữ liệu của ứng dụng.

### Redis có sẵn TTL nhưng không tự chọn jitter

Các lệnh Redis như **EXPIRE** hoặc **SET với EX/PX** nhận thời hạn do caller truyền vào. Nếu mọi caller luôn truyền cùng một TTL, Redis vẫn có thể gặp làn sóng hết hạn. Jitter thường được tính ở ứng dụng, trong middleware cache hoặc ở lớp ghi cache phù hợp.

Khi dùng Redis làm cache nhiều instance, một key dùng chung nhận TTL từ lần ghi thực tế được chấp nhận cuối cùng. Nếu nhiều instance cùng miss và ghi, việc dùng jitter độc lập không loại bỏ race ghi đè giá trị, cũng không đảm bảo bản sao mới nhất. Hệ thống cần kiểm soát đồng thời và quyền sở hữu dữ liệu chuẩn.

Với các kết quả **không tồn tại (negative caching)**, có thể dùng TTL ngắn hơn và jitter riêng để tránh cùng lúc hết hạn nhiều key vô hiệu. Không cache lỗi timeout/500 như thể nguồn chuẩn khẳng định bản ghi không tồn tại.

## 7. Caffeine: TTL ngẫu nhiên trong bộ nhớ tiến trình

**Caffeine** phù hợp cho cache cục bộ trong mỗi JVM. Chính sách **expireAfterWrite(Duration)** đặt một TTL chung tính từ lần ghi, nên nếu yêu cầu *mỗi entry có TTL khác nhau*, cần dùng **variable expiration** thông qua **Expiry**.

Ví dụ:

~~~java
import com.github.benmanes.caffeine.cache.Cache;
import com.github.benmanes.caffeine.cache.Caffeine;
import com.github.benmanes.caffeine.cache.Expiry;
import java.util.concurrent.ThreadLocalRandom;
import java.util.concurrent.TimeUnit;

Expiry<Object, Object> jitteredExpiry = new Expiry<>() {
    private long nextTtlNanos() {
        long seconds = ThreadLocalRandom.current().nextLong(90, 121);
        return TimeUnit.SECONDS.toNanos(seconds);
    }

    @Override
    public long expireAfterCreate(Object key, Object value, long currentTime) {
        return nextTtlNanos();
    }

    @Override
    public long expireAfterUpdate(
            Object key, Object value, long currentTime, long currentDuration) {
        return nextTtlNanos();
    }

    @Override
    public long expireAfterRead(
            Object key, Object value, long currentTime, long currentDuration) {
        return currentDuration;
    }
};

Cache<String, ProductDto> cache = Caffeine.newBuilder()
        .maximumSize(20_000)
        .expireAfter(jitteredExpiry)
        .recordStats()
        .build();
~~~

**expireAfterCreate** lấy mẫu khi entry được nạp mới; **expireAfterUpdate** lấy mẫu lại khi giá trị được cập nhật; **expireAfterRead** giữ thời gian còn lại, thay vì cố ý kéo dài TTL sau mỗi hit. Dùng chính sách variable expiration này thay cho một chính sách expire-after-write cố định trong cùng cache.

Caffeine không đảm bảo mọi JVM có cùng nội dung hoặc cùng TTL. Khi hệ thống chạy nhiều instance, key tương ứng ở instance A và B có thể được nạp tại các thời điểm khác nhau và nhận TTL khác nhau. Jitter giúp phân tán hạn cục bộ, nhưng **không truyền invalidation qua node**.

Mục bị eviction do **maximumSize** cũng có thể biến mất trước khi TTL hết hạn; giới hạn bộ nhớ và TTL là hai cơ chế độc lập. Hãy theo dõi eviction, hit rate và bộ nhớ từng instance để kiểm tra việc giảm TTL trung bình có gây nhiều lần tải lại không cần thiết hay không.

## 8. Spring Cache: phân biệt TTL cấu hình và TTL theo từng entry

**Spring Cache** cung cấp các annotation như **@Cacheable**, **@CachePut** và **@CacheEvict** để diễn tả luồng truy cập cache, nhưng ý nghĩa TTL cụ thể do **CacheManager/cache provider** quyết định. Đặt annotation **@Cacheable** không tự thêm jitter.

Ví dụ, một cấu hình Redis cache với TTL cố định:

~~~java
RedisCacheConfiguration defaults =
        RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofSeconds(120));
~~~

Cấu hình trên áp TTL **120 giây** cho các entry sử dụng cấu hình đó; nếu nhiều entry được tạo cùng lúc, hiện tượng hết hạn đồng loạt vẫn có thể xảy ra.

Để có TTL jitter **trên từng entry**, có các hướng triển khai:

| Cách tiếp cận | Có thể gán TTL riêng mỗi lần ghi? | Lưu ý |
| --- | --- | --- |
| Tự ghi qua **RedisTemplate** với Duration đã lấy mẫu | **Có** | Dễ kiểm soát lệnh SET và TTL; cần tự tổ chức luồng cache-aside |
| Sử dụng **Caffeine Expiry** trong cache backend | **Có** | TTL riêng cho entry nhưng chỉ áp dụng trong một JVM |
| Tùy biến **Cache/CacheManager** hoặc backend ghi cache | **Có, nếu được hỗ trợ** | Giữ cách dùng Spring Cache, nhưng phải kiểm tra API/version và đường put thực tế |
| **RedisCacheConfiguration.entryTtl(Duration)** cố định | **Không**, nếu chỉ dùng cấu hình Duration này | Phù hợp khi mọi entry cùng TTL |

Một số phiên bản Spring Data Redis hỗ trợ cấu hình thời hạn thông qua **TTL function** để quyết định TTL khi ghi. Nếu chọn hướng này, phải đối chiếu phiên bản đang dùng, kiểu cache value/key được truyền tới function và hành vi của cache manager. Không nên gắn một cấu hình RedisTemplate ngẫu nhiên ở nơi khác rồi mặc định các lệnh ghi do **@Cacheable** thực hiện cũng sẽ nhận jitter: chúng có thể đi qua đường ghi khác.

Đối với nhiều cache name, có thể dùng các chính sách khác nhau. Ví dụ, cache **productDetail** có TTL tối đa 120 giây với jitter 30 giây; cache **notFound** có TTL tối đa 15 giây với jitter 5 giây; cache **permissionDecision** có thể không được phép dùng TTL dài hoặc phải kiểm tra trực tiếp nguồn có thẩm quyền.

## 9. Những trường hợp jitter vẫn chưa đủ

### 9.1. Nhiều yêu cầu cùng miss một key nóng

Giả sử chỉ có **một key** chứa danh sách sản phẩm phổ biến và có hàng nghìn request/giây. Dù TTL của key được chọn ngẫu nhiên, tới lúc key hết hạn, hàng trăm request có thể đồng thời gặp miss. Điều này vẫn tạo **cache stampede**:

~~~mermaid
flowchart TD
    A["Key nóng hết hạn"] --> B["Nhiều request cùng MISS"]
    B --> C["Cùng lúc gọi nguồn chuẩn"]
    C --> D["Tăng QPS, latency và timeout"]
    B --> E["Single-flight / khóa có thời hạn"]
    E --> F["Một lượt nạp chính; request khác chờ hoặc dùng kết quả"]
~~~

Các kỹ thuật bổ trợ:

- **Single-flight/request coalescing:** tại một tiến trình, gom yêu cầu tải cùng key. Caffeine loading cache có thể cung cấp cơ chế phối hợp nạp trong phạm vi tiến trình.
- **Khóa phân tán có thời hạn:** khi nhiều instance dùng Redis, cân nhắc khóa theo key để giới hạn nạp đồng thời. Thiết kế phải xử lý tiến trình chết, timeout và trường hợp lock holder chậm, đồng thời kiểm tra lại cache sau khi lấy khóa.
- **Làm mới trước hạn/refresh-ahead:** nạp lại key nóng trước khi tất cả request phải chờ, với cơ chế chống refresh trùng.
- **Stale-while-revalidate:** tạm trả giá trị cũ trong cửa sổ cho phép trong lúc một luồng làm mới; chỉ phù hợp khi nghiệp vụ chấp nhận dữ liệu cũ và có **hard expiry** hoặc giới hạn tuổi dữ liệu rõ ràng.
- **Giới hạn tải nguồn:** timeout, rate limiting, circuit breaker, hàng đợi nạp hoặc cơ chế giảm tải phù hợp để tránh cascade khi cache miss đột biến.

Jitter nên là **một lớp bảo vệ**, không phải cơ chế duy nhất để đảm bảo hệ thống chịu được những đợt miss lớn.

### 9.2. Cold start, khởi động hàng loạt hoặc nạp dữ liệu ban đầu

TTL jitter chỉ phân tán **thời điểm các mục đã tồn tại sẽ hết hạn**. Nó không ngăn việc hàng chục instance cùng khởi động, cùng phát yêu cầu làm nóng cache hoặc cùng truy vấn DB khi cache trống. Với cold start, cần giới hạn tốc độ warm-up, chia batch, điều phối loader và cân nhắc preload một số key quan trọng.

### 9.3. Cache nhiều tầng

Nếu đường đọc là **Caffeine L1 → Redis L2 → database**, cả L1 và L2 đều có TTL/eviction riêng. Jitter ở L2 nhưng tất cả L1 dùng TTL cố định vẫn có thể khiến nhiều JVM cùng miss L1; ngược lại, L1 TTL ngắn quá có thể gây nhiều truy cập Redis dù database không bị tải.

Cần quyết định ở tầng nào có rủi ro hết hạn đồng loạt đáng kể, rồi gán jitter theo tầng phù hợp. Invalidation từ nguồn chuẩn phải bao phủ các bản sao cần thiết; jitter không thay thế việc xóa cache khi dữ liệu thay đổi.

## 10. Lựa chọn chính sách cho dữ liệu cụ thể

Không nên áp cùng một khoảng TTL cho tất cả key. Mỗi nhóm dữ liệu cần có chính sách độc lập theo tốc độ thay đổi, mức độ dùng chung và hậu quả nếu cũ:

| Loại dữ liệu | TTL jitter có ích khi nào? | Cần bảo vệ thêm |
| --- | --- | --- |
| Danh mục sản phẩm, cấu hình hiển thị | Nhiều key được nạp/làm nóng cùng đợt, đọc nhiều | Invalidation khi quản trị viên sửa nội dung |
| Danh sách top-N hoặc kết quả tổng hợp | Cùng lịch refresh, nhiều key theo bộ lọc | Single-flight hoặc refresh có điều phối cho key rất nóng |
| Kết quả API của dịch vụ khác | Nguồn bị giới hạn QPS, nhiều key cùng tuổi | Timeout, rate limit, retry có giới hạn và chính sách stale fallback |
| Kết quả “không tìm thấy” | Nhiều key sai hoặc hiếm khi có dữ liệu | Negative cache TTL ngắn; không cache lỗi tạm thời như 404 |
| Quyền truy cập, phiên đăng nhập | Thường **không** chọn jitter như biện pháp chính | Kiểm tra hiệu lực, thu hồi quyền, giới hạn phiên và yêu cầu an ninh |
| Giá thanh toán, tồn kho để chốt đơn | Cache tham khảo có thể dùng, **không** được coi là nguồn quyết định duy nhất | Xác nhận bằng nguồn chuẩn/giao dịch ở thời điểm chốt |

Đặc biệt lưu ý key theo tenant/người dùng: jitter không giải quyết vấn đề **phân vùng dữ liệu**. Key vẫn phải gồm các chiều ngữ nghĩa như tenant, ngôn ngữ, bộ lọc, phiên bản dữ liệu hoặc những tham số làm thay đổi kết quả. Không dùng token hoặc thông tin nhạy cảm nguyên văn trong key/log.

## 11. Đo hiệu quả thay vì chỉ nhìn phân phối TTL

Hiệu quả mong muốn của jitter là **giảm các đỉnh miss và tải nguồn trong những khoảng ngắn**, trong khi không làm giảm hiệu năng tổng thể hoặc tăng tuổi dữ liệu vượt quy định. Cần đo **trước và sau** với tải gần thực tế.

| Nhóm đo | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| TTL thực tế | Phân phối TTL khi ghi, tỷ lệ theo các bucket | Xác nhận mọi entry có TTL trong khoảng dự kiến |
| Cache | Hit rate, misses/giây, evictions, load count | Kiểm tra đổi TTL có tạo thêm miss quá mức không |
| Nguồn dữ liệu | Queries/giây, p95/p99 truy vấn, connection pool, throttling | Quan sát các đỉnh tải khi nhiều key hết hạn |
| Dịch vụ | p50/p95/p99 latency, error/timeout rate, CPU | Đảm bảo trải nghiệm người dùng thực sự tốt hơn |
| Độ mới | Tuổi dữ liệu trả về, invalidation lag, stale read | Tránh việc giảm spike nhưng vẫn phục vụ dữ liệu sai |
| Cache phân tán | Redis latency, command rate, network traffic | Phát hiện đỉnh tải bị chuyển sang tầng Redis |

Ví dụ đo trong môi trường thử nghiệm: đồng thời nạp 6.000 key có lượt truy cập định kỳ, rồi so sánh:

1. **Baseline:** TTL cố định 120 giây, giữ nguyên eviction, lượng request và kích thước dữ liệu.
2. **Jitter:** TTL trong khoảng 90–120 giây, giữ những điều kiện tải còn lại càng giống baseline càng tốt.
3. **Quan sát:** histogram thời điểm hết hạn/miss, QPS nguồn trong từng khoảng 1–5 giây, p95/p99 của request và tổng số lượt đọc nguồn.
4. **Đối chứng:** thử một key rất nóng để xác nhận jitter đơn độc không ngăn stampede; thử thêm single-flight hoặc refresh-ahead.
5. **Giới hạn:** thực hiện thay đổi nguồn chuẩn giữa lúc cache còn hạn và xác minh hành vi invalidation, tránh kết luận hệ thống đúng chỉ vì cache hit nhiều.

Nếu sau khi thêm jitter, đỉnh query nguồn giảm nhưng **tổng query trong 10 phút tăng rất mạnh**, phải xem lại biên độ J, TTL trung bình hoặc chính sách eviction. Nếu miss tăng vì giá trị bị loại khỏi bộ nhớ trước TTL, chỉnh jitter đơn thuần có thể không giải quyết được gốc vấn đề.

### Một phép tính giúp đọc đúng số liệu

Giả sử mỗi lần miss tốn **35 ms** để tải nguồn và một cache hit tốn **2 ms** (đều là số giả định). Với 90% hit và 10% miss:

\[
\text{Latency trung bình lý tưởng} \approx 0{,}9 \times 2 + 0{,}1 \times 35 = 5{,}3\ \mathrm{ms}
\]

Nhưng nếu 10% miss xảy ra tập trung vào một khoảng ngắn, p99 tại khoảng đó có thể tăng rất mạnh do nguồn chuẩn bị nghẽn. Jitter nhắm tới **phân bố theo thời gian** của miss và tải nguồn, không chỉ số trung bình toàn bộ thời gian đo.

Không gắn key riêng lẻ, user ID hoặc tenant ID có cardinality cao thành metric label. Dùng nhãn như **cache name**, loại kết quả **HIT/MISS**, tier và nhóm TTL. Khi log cần debug, tránh in giá trị nhạy cảm hoặc token truy cập.

## 12. Các lỗi triển khai TTL jitter thường gặp

| Lỗi | Điều gì xảy ra? | Cách sửa |
| --- | --- | --- |
| Tính **một số ngẫu nhiên lúc startup** và dùng cho mọi key | Các key cùng nạp trong instance vẫn hết hạn đồng loạt | Lấy mẫu riêng cho từng entry hoặc chọn độ lệch ổn định riêng theo key |
| Cộng jitter vào một TTL vốn đã là giới hạn tối đa | Có thể giữ bản sao lâu hơn mức độ mới cho phép | Dùng jitter giảm xuống hoặc đặt rõ TTL mục tiêu/giới hạn trên |
| Tính lại TTL ngẫu nhiên trên **mọi GET** | Biến thành gia hạn theo truy cập, làm key nóng sống rất lâu | Chỉ lấy mẫu lúc ghi/nạp nếu chính sách là TTL tính từ lần ghi |
| Jitter quá rộng trên TTL nhỏ | Hit rate thấp, nhiều truy vấn nguồn hơn | Giảm J hoặc phân nhóm dữ liệu theo TTL riêng |
| Ghi giá trị rồi mới đặt TTL bằng hai thao tác độc lập | Lỗi giữa hai thao tác có thể tạo key không hết hạn | Dùng thao tác SET kèm expiration hoặc cơ chế ghi nguyên tử tương đương |
| Cho rằng jitter chống được mọi stampede | Một key nóng hết hạn vẫn làm nhiều request đồng thời miss | Bổ sung single-flight, refresh-ahead hoặc phối hợp phân tán |
| Chỉ rải TTL ở L2, bỏ qua những đợt miss đồng bộ ở L1 | Redis vẫn có đỉnh tải, hoặc nhiều node cùng gọi nguồn | Đo theo từng tầng và điều chỉnh nơi thực sự nghẽn |
| Dùng jitter thay cho invalidation | Bản sao cũ vẫn được trả tới khi hết hạn | Vô hiệu hóa sau commit và xử lý race đọc/ghi |
| Dùng một TTL cho dữ liệu thường và lỗi 500 | Cache lỗi tạm thời, làm sự cố kéo dài | Tách chính sách kết quả hợp lệ, not-found và lỗi hệ thống |

Một lỗi tinh vi nữa là **đặt TTL cố định mới cho toàn bộ key khi refresh đồng loạt**. Nếu batch refresh dùng cùng một timestamp, cùng TTL và cùng nhóm key, làn sóng hết hạn lại xuất hiện. Hãy lấy mẫu TTL ngay tại bước ghi của **từng key**, kể cả khi ghi trong batch.

## 13. Tình huống thực hành: giảm đỉnh đọc DB sau warm-up

Giả sử dịch vụ danh mục chạy trên **8 instance Spring Boot**, dùng **Caffeine** để giảm độ trễ trên từng JVM và **Redis** làm cache chia sẻ. Sau một đợt cập nhật lớn, một công việc warm-up nạp 20.000 key sản phẩm gần cùng lúc. TTL Redis đang cố định 180 giây và một số key nóng được Caffeine nạp thêm.

**Triệu chứng:** khoảng ba phút sau warm-up, Redis xuất hiện nhiều miss trên các key vừa hết hạn; DB tăng QPS và p99 của API tăng. Lượng yêu cầu trung bình không đổi.

**Thiết kế thử nghiệm:**

1. Xác nhận từ log/metric rằng đỉnh miss trùng với mốc hết hạn, loại trừ lỗi Redis, eviction do thiếu bộ nhớ hoặc một đợt traffic tăng bất thường.
2. Phân loại dữ liệu sản phẩm theo mức cũ được phép; giữ TTL Redis tối đa 180 giây, thử **J = 30 giây** để TTL mỗi key nằm trong **[150,180]**.
3. Đặt jitter theo mỗi lần ghi Redis trong đường cache-aside và warm-up; không thêm ngẫu nhiên ở mỗi GET.
4. Với key rất nóng, dùng cơ chế gom lượt tải khi miss để một key không gây nhiều query DB.
5. Nếu L1 Caffeine cũng có làn sóng hết hạn, cân nhắc variable expiration ở L1 với ngân sách TTL riêng; không mặc định L1 phải cùng TTL với L2.
6. Kiểm tra invalidation khi cập nhật sản phẩm, key theo tenant/locale và đường ghi sau commit. TTL mới không được coi là giải pháp duy nhất cho dữ liệu mới.
7. So sánh đỉnh misses/giây, p99 API, QPS DB và tổng số miss trước/sau. Nếu chỉ số vận hành chưa cải thiện hoặc hit rate giảm quá nhiều, thu hẹp J hoặc chọn cách làm mới khác.

**Kỳ vọng hợp lý:** mốc hết hạn của các key được phân tán hơn, nhờ đó giảm xác suất xuất hiện đỉnh miss đồng thời. Không được hứa một mức giảm QPS cố định khi chưa đo; số miss thực tế phụ thuộc độ nóng của từng key và cách cache nạp lại.

### Tự kiểm tra hiểu bài

1. Có 5.000 key cùng nạp với TTL 60 giây. Vì sao việc chia mỗi key thành TTL từ 45 tới 60 giây có thể giảm đỉnh tải? Có đảm bảo không key nào cùng hết hạn không?
2. Nếu nghiệp vụ yêu cầu TTL không vượt 90 giây, công thức **90 + random(0..20)** có phù hợp không? Nên đổi thế nào?
3. Vì sao một key có hàng nghìn lượt đọc mỗi giây vẫn cần single-flight ngay cả khi TTL của nó được chọn ngẫu nhiên?
4. Redis được gán jitter nhưng Caffeine trên mọi instance vẫn dùng cùng TTL: những đỉnh tải nào có thể còn tồn tại?
5. Một lần cập nhật DB xảy ra khi cache còn 40 giây TTL. Jitter có bảo đảm người dùng nhìn thấy giá trị vừa cập nhật không?
6. Sau khi thêm jitter, hit rate giảm nhẹ nhưng QPS cực đại của DB giảm đáng kể. Cần xem thêm chỉ số nào trước khi quyết định giữ cấu hình?

## 14. Ghi nhớ khi đưa vào vận hành

Để triển khai TTL jitter có chủ đích, một nhóm có thể thống nhất một hợp đồng cache đơn giản:

~~~yaml
# Ví dụ mô tả thiết kế, không phải file cấu hình Spring trực tiếp
cache: product-summary
sourceOfTruth: product-service
scope: system-wide
keyDimensions: [schemaVersion, tenantId, productId, locale]
ttlPolicy:
  strategy: uniform-negative-jitter
  maxTtlSeconds: 120
  jitterSeconds: 30
  resultRangeSeconds: [90, 120]
applyJitterOn: cache-write
invalidation: after-source-commit
stampedeProtection: single-flight-for-hot-keys
observe:
  - ttl-distribution
  - misses-per-second
  - source-query-rate
  - request-p99
  - invalidation-lag
~~~

**TTL jitter có nhiệm vụ phân tán thời điểm hết hạn; TTL và invalidation kiểm soát vòng đời bản sao; eviction kiểm soát dung lượng; single-flight và các biện pháp điều phối bảo vệ nguồn chuẩn khi nhiều request cùng miss.** Các cơ chế bổ trợ cho nhau, không cơ chế nào tự thay thế toàn bộ cơ chế còn lại.

Với **Caffeine**, cân nhắc chính sách **Expiry** khi cần TTL khác nhau theo entry. Với **Redis**, truyền TTL đã lấy mẫu ở thao tác ghi key. Với **Spring Cache**, xác định chính xác cache provider và đường ghi thực tế trước khi cho rằng TTL jitter được áp dụng. Khi triển khai, luôn đo tải nguồn, độ trễ người dùng và độ mới của dữ liệu để bảo đảm cache vừa nhanh, vừa đúng, vừa sử dụng tài nguyên hiệu quả.
