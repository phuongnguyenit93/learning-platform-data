# RedisTemplate, StringRedisTemplate và các nhóm thao tác dữ liệu

## 1. Redis trong một ứng dụng Java có vai trò gì?

Redis là hệ thống lưu trữ dữ liệu theo khóa, cung cấp các cấu trúc như **String, Hash, List, Set, Sorted Set, Stream, Bitmap, HyperLogLog và Geo**. Điểm mạnh của Redis không chỉ nằm ở việc lưu giá trị nhanh; mỗi cấu trúc đi kèm **tập lệnh và ngữ nghĩa cập nhật riêng**. Một lệnh `INCR` có thể tăng bộ đếm trên server; `SADD` ngăn trùng một phần tử trong Set; `ZADD` cập nhật điểm xếp hạng; `XADD` thêm sự kiện vào Stream.

Khi làm việc bằng Java và Spring Data Redis, hai abstraction thông dụng là:

- **`RedisTemplate<K, V>`:** một template tổng quát, chuyển kiểu key/value Java sang byte thông qua `RedisSerializer`, cung cấp các nhóm `opsFor...`.
- **`StringRedisTemplate`:** biến thể chuyên dụng của RedisTemplate cho **key/value String**, dùng String serializer để dữ liệu đọc được dưới dạng văn bản.

Bài thuộc chương **Java và Redis** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách ứng dụng Java truy cập lưu trữ NoSQL gồm MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá driver, đọc/ghi, chỉ mục, consistency, transaction, mở rộng và xử lý lỗi. Riêng bài này tập trung vào cách dùng **Spring Data Redis template** và lựa chọn nhóm thao tác đúng ngữ nghĩa; các hệ khác được nhắc tới để xác định **nguồn dữ liệu có thẩm quyền** và giới hạn của cache/read model.

### 1.1. Kết quả cần đạt

Sau bài học, bạn có thể:

1. Chọn `StringRedisTemplate` hay `RedisTemplate<K,V>` dựa trên kiểu dữ liệu và hợp đồng serialization.
2. Cấu hình key/value/hash serializers có kiểm soát, hiểu vì sao hai template có thể “không thấy” cùng một key.
3. Thực hành nhóm API cho String, Hash, List, Set, Sorted Set và nhận biết trường hợp nên dùng Geo, HyperLogLog, Bitmap hoặc Stream.
4. Dùng TTL, `setIfAbsent`, pipeline, transaction và Lua script đúng giới hạn.
5. Xây cache-aside và projection có version, không nhầm cache miss với kết quả **NOT_FOUND** ở MongoDB nguồn.
6. Phân loại `null`, `false`, timeout, unknown outcome và duplicate event; kiểm thử kết nối, serializer, TTL và concurrency.

## 2. Từ đối tượng Java tới Redis bytes: hiểu luồng dữ liệu

~~~mermaid
flowchart LR
    A["Java service / repository"] --> T["RedisTemplate hoặc StringRedisTemplate"]
    T --> S["Key / Value / Hash serializers"]
    S --> C["RedisConnectionFactory: Lettuce/Jedis"]
    C --> W["RESP commands qua TCP/TLS"]
    W --> R[("Redis server / cluster")]
~~~

Redis lưu dữ liệu dưới dạng byte. Nhóm lệnh quyết định **kiểu dữ liệu Redis** của key, còn serializer quyết định **byte biểu diễn nội dung** của key, value, hash field và hash value.

Ví dụ hai thao tác có vẻ dùng cùng chuỗi key trong Java:

~~~java
stringRedisTemplate.opsForValue().set("order:42", "PAID");
objectRedisTemplate.opsForValue().get("order:42");
~~~

Nếu `objectRedisTemplate` dùng **JDK serializer cho key** còn `stringRedisTemplate` dùng UTF-8 text, hai template sẽ gửi **hai dãy byte key khác nhau** lên Redis. Kết quả đọc có thể là `null` dù key văn bản `order:42` đã tồn tại.

### 2.1. Bốn serializer cần đặc biệt chú ý

| Serializer | Đối tượng được mã hóa | Rủi ro nếu cấu hình khác |
|---|---|---|
| `keySerializer` | Redis key ở các lệnh thông thường | Không tìm được key dù cùng tên Java |
| `valueSerializer` | Value của String key hoặc kiểu value phù hợp | Dữ liệu đọc ra sai kiểu/không giải mã được |
| `hashKeySerializer` | Field name trong Redis Hash | `HGET` không thấy field hoặc xuất hiện field lạ |
| `hashValueSerializer` | Value của Redis Hash | Lỗi giải mã hash value, khác format giữa các service |

`RedisTemplate` mặc định thường sử dụng Java native serialization cho nhiều giá trị khi không cấu hình khác. **Không nên dựa vào mặc định này**, nhất là với dữ liệu do thành phần không tin cậy có thể ghi; Java native deserialization có rủi ro bảo mật và làm giảm khả năng tương tác với CLI/ứng dụng khác. Hãy cấu hình rõ serializer và kiểm thử byte format. `StringRedisTemplate` dùng string serializer nên các key/value text thông thường dễ quan sát.

**Lưu ý phiên bản:** Spring Data Redis 4.x có `JacksonJsonRedisSerializer` dựa trên Jackson 3; nhiều dự án Spring Data Redis 3.x dùng `Jackson2JsonRedisSerializer` dựa trên Jackson 2. Khi triển khai, chọn đúng serializer **được bản Spring Data và Spring Boot thực tế hỗ trợ**, không trộn import hoặc ObjectMapper từ hai thế hệ.

## 3. Khi nào chọn RedisTemplate, khi nào chọn StringRedisTemplate?

| Nhu cầu | Phương án đề xuất | Giải thích |
|---|---|---|
| Key và value đơn giản: counter, session token giả định, trạng thái text | `StringRedisTemplate` | Dễ dùng, đọc được với Redis CLI |
| Hash chứa các field text | `StringRedisTemplate.opsForHash()` | Kiểm soát field/value dưới dạng chuỗi |
| Cache DTO có schema ổn định | `RedisTemplate<String, OrderSummary>` với JSON serializer tường minh | Java nhận object đúng kiểu, nhưng phải quản lý schema version |
| Dữ liệu nhị phân nhỏ | Template với byte serializer hoặc API tương ứng | Tránh Base64 thừa nếu không cần JSON |
| Nhiều service ngôn ngữ khác nhau | String hoặc JSON/format liên thông có version | Tránh Java native serialization |
| Dữ liệu không đáng tin từ bên ngoài | Chỉ nhận/validate format an toàn | Không bật deserialize đa hình tùy ý |

**Một Redis key chỉ có một Redis data type tại mỗi thời điểm.** Nếu `order:42` là Hash, gọi `opsForValue().get("order:42")` sẽ gây lỗi kiểu, không tự ánh xạ Hash thành một String. Chọn key namespace để cấu trúc và ý định nhất quán.

## 4. Kết nối và cấu hình bằng Spring Boot

Với ứng dụng Spring Boot sử dụng Spring Data Redis, cấu hình phổ biến là `spring-boot-starter-data-redis`; Spring Boot thường cung cấp `RedisConnectionFactory` và `StringRedisTemplate` khi các điều kiện auto-configuration thỏa.

Ví dụ cấu hình **minh họa**:

~~~properties
spring.data.redis.host=redis.internal.example
spring.data.redis.port=6379
spring.data.redis.timeout=2s
# Với TLS, authentication, Sentinel hoặc Cluster:
# cấu hình thêm theo topology và phiên bản Spring Boot.
~~~

Hostname chỉ là placeholder. **Không đưa mật khẩu/credential thật vào file được commit**; dùng secret store, môi trường triển khai và TLS xác minh chứng chỉ khi truy cập qua mạng không tin cậy. Với Redis Cluster, cấu hình danh sách node/redirects theo client và hạn chế multi-key operation.

### 4.1. Spring Data Redis: connection factory và vòng đời

- **`RedisConnectionFactory`** quản lý cách tạo/thuê connection tới Redis. Lettuce là client phổ biến trong Spring Boot; Jedis có thể được sử dụng với cấu hình tương thích.
- **`RedisTemplate`** là đối tượng **dùng chung sau khi được cấu hình/khởi tạo**; tránh tạo template/connection factory mới ở mỗi HTTP request.
- **`StringRedisTemplate`** không có một Redis server riêng: nó dùng connection factory chung, khác biệt ở serialization.
- **Client timeout, command timeout, pool/concurrency và reconnect policy** ảnh hưởng p95/p99; chúng không thay đổi ngữ nghĩa atomic của lệnh Redis.
- **ReactiveRedisTemplate/ReactiveStringRedisTemplate** có publisher không blocking khi dùng đúng reactive client. Không gọi blocking template trong event loop.

### 4.2. Service Java dùng StringRedisTemplate

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

@Service
public class GreetingStore {
    private final StringRedisTemplate redis;

    public GreetingStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String userId, String message) {
        // userId phải được chuẩn hóa/ủy quyền ở application boundary.
        String key = "greeting:user:" + userId;
        redis.opsForValue().set(key, message, Duration.ofMinutes(5));
    }

    public String get(String userId) {
        return redis.opsForValue().get("greeting:user:" + userId);
    }
}
~~~

`get` có thể trả `null` vì key chưa có, hết TTL hoặc bị eviction. Nó **không phải bằng chứng** user không tồn tại trong database có thẩm quyền. Lỗi truy cập Redis được Spring Data phản ánh qua exception thích hợp, không được biến mọi exception thành `null`.

## 5. Cấu hình RedisTemplate cho một DTO

Để cache một tóm tắt đơn hàng có cấu trúc rõ ràng, có thể dùng JSON serializer typed. Ví dụ **Spring Data Redis 4.x**:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.core.RedisTemplate;
import org.springframework.data.redis.serializer.JacksonJsonRedisSerializer;
import org.springframework.data.redis.serializer.RedisSerializer;

record OrderSummary(
    String orderId,
    String status,
    long sourceVersion
) {}

@Configuration
class OrderRedisConfiguration {
    @Bean("orderSummaryRedisTemplate")
    RedisTemplate<String, OrderSummary> orderSummaryRedisTemplate(
        RedisConnectionFactory factory
    ) {
        RedisTemplate<String, OrderSummary> template =
            new RedisTemplate<>();
        template.setConnectionFactory(factory);
        template.setKeySerializer(RedisSerializer.string());
        template.setValueSerializer(
            new JacksonJsonRedisSerializer<>(OrderSummary.class)
        );
        template.setHashKeySerializer(RedisSerializer.string());
        template.setHashValueSerializer(RedisSerializer.string());
        template.afterPropertiesSet();
        return template;
    }
}
~~~

Khi đang dùng **Spring Data Redis 3.x**, đối chiếu với `Jackson2JsonRedisSerializer<OrderSummary>` và Jackson 2 theo tài liệu bản đó. Đừng đổi serializer khi dữ liệu cũ vẫn còn trong Redis mà chưa xác định **khả năng đọc ngược, schema và phương án xóa/cache warm-up**.

Tại sao đặt `hashKeySerializer`/`hashValueSerializer` rõ dù template này chủ yếu đọc value? Vì template cho phép nhiều nhóm lệnh và một service có thể vô tình gọi `opsForHash`. Trong code thật, **mỗi nhóm dữ liệu nên có template/adapter phù hợp**; không dùng serializer value kiểu `OrderSummary` để giải mã các field String của Hash nếu chưa có hợp đồng riêng.

### 5.1. Ghi và đọc DTO với TTL

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.RedisTemplate;

final class OrderSummaryCache {
    private final RedisTemplate<String, OrderSummary> redis;

    OrderSummaryCache(
        RedisTemplate<String, OrderSummary> redis
    ) {
        this.redis = redis;
    }

    void put(OrderSummary summary) {
        String key = "cache:order:" + summary.orderId();
        redis.opsForValue().set(
            key, summary, Duration.ofMinutes(2)
        );
    }

    OrderSummary get(String orderId) {
        return redis.opsForValue().get("cache:order:" + orderId);
    }
}
~~~

Tóm tắt được cache theo version **không nên là nguồn quyết định đơn đã thanh toán hay chưa**; MongoDB Order Service vẫn có quyền xác nhận trạng thái. Đối với nhiều tenant, key và kiểm tra quyền phải mang phạm vi tenant theo chính sách dữ liệu, không chỉ ghép untrusted `orderId`.

### 5.2. Phân biệt serialization và Redis data type

Một JSON object lưu bằng `opsForValue().set` vẫn là **Redis String data type chứa bytes JSON**, không phải Redis Hash. Để truy cập từng field bằng `HGET/HSET`, phải thực sự dùng `opsForHash`, hoặc sử dụng một Redis module được cài đặt riêng (ví dụ RedisJSON) với API tương thích.

Không kỳ vọng `opsForHash().get("cache:order:42","status")` đọc được JSON String chỉ vì JSON có field `status`.

## 6. Đặt key name và TTL trước khi viết thao tác

Một quy ước minh họa:

~~~text
cache:order:T-01:O-1024         -> String JSON, TTL 2 phút
order:status:T-01:O-1024        -> Hash, TTL theo nghiệp vụ
counter:login:T-01:2026-11-29   -> String integer, TTL 48 giờ
set:product:BOOK-01:tags        -> Set
rank:campaign:autumn            -> Sorted Set
queue:notification:demo         -> List (chỉ khi chấp nhận giới hạn)
stream:orders                    -> Stream
geo:stores                       -> Geo / sorted set encoding
hll:daily-users:2026-11-29      -> HyperLogLog
~~~

**Cần thống nhất data type theo namespace.** Redis không quản lý schema tương ứng với từng prefix giúp bạn; ứng dụng phải bảo vệ qua convention, test và monitoring.

### 6.1. TTL không tự đi kèm mọi kiểu lưu

~~~java
import java.time.Duration;
import java.util.concurrent.TimeUnit;
import org.springframework.data.redis.core.StringRedisTemplate;

final class TtlInspector {
    private final StringRedisTemplate redis;

    TtlInspector(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void writeWithExpiry(String key, String value) {
        redis.opsForValue().set(
            key, value, Duration.ofMinutes(10)
        );
    }

    Long remainingSeconds(String key) {
        return redis.getExpire(key, TimeUnit.SECONDS);
    }
}
~~~

Trong Redis, lệnh `TTL` có các giá trị đặc biệt: `-2` thường nghĩa key không tồn tại, `-1` nghĩa key tồn tại nhưng không có hạn hết hạn; giá trị không âm là thời gian còn lại. API Java có thể trả wrapper `Long` hoặc giá trị khác khi thao tác được queue/pipeline tùy ngữ cảnh. **Không tự coi `null` luôn là TTL đã hết.**

Lưu ý **TTL nằm trên key**, không phải mặc định trên từng field Hash hay phần tử Set/List. Việc ghi lại key bằng các lệnh khác nhau có thể giữ hoặc xóa TTL theo ngữ nghĩa lệnh Redis cụ thể; luôn kiểm tra rule trước khi dựa vào TTL cho giới hạn phiên hoặc cache.

### 6.2. Cân nhắc key cardinality và dữ liệu cá nhân

Không đặt raw token, mật khẩu, email, số điện thoại hoặc thông tin nhạy cảm trong key vì key dễ lộ qua log/metrics/administration tools. ID nhận từ client cần validate ký tự, độ dài và tenant, tránh biến key namespace thành chỗ ghi tùy ý. Dùng suffix/phiên bản key có chủ đích khi thay đổi schema.

## 7. String / ValueOperations: cache, cờ và bộ đếm

Nhóm `opsForValue()` tương ứng nhiều lệnh trên Redis String như `GET`, `SET`, `INCR`, `DECR` và các lệnh điều kiện.

| Spring Data Redis | Tư duy Redis | Ngữ nghĩa |
|---|---|---|
| `get(key)` | `GET` | Đọc bytes/value; key không có thường trả null |
| `set(key,value)` | `SET` | Ghi/ghi đè value, tác động TTL theo ngữ nghĩa lệnh |
| `set(key,value,Duration)` | `SET ... EX/PX` | Ghi value với thời hạn |
| `setIfAbsent(key,value,Duration)` | `SET ... NX ...` | Chỉ tạo khi key chưa tồn tại, atomic theo lệnh |
| `setIfPresent(key,value)` | `SET ... XX` | Chỉ ghi khi key đang tồn tại |
| `increment(key)` | `INCR` | Tăng giá trị số nguyên trên Redis |
| `increment(key,delta)` | `INCRBY` | Tăng theo delta hợp lệ |
| `decrement(key)` | `DECR` | Giảm số nguyên |
| `multiGet(keys)` | `MGET` | Lấy nhiều String key, có thể có kết quả null |

### 7.1. Tạo-if-absent không phải cứ trả false là lỗi hạ tầng

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.StringRedisTemplate;

final class OneTimeMarkerStore {
    private final StringRedisTemplate redis;

    OneTimeMarkerStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    boolean markIfAbsent(String eventId) {
        Boolean applied = redis.opsForValue().setIfAbsent(
            "seen:event:" + eventId,
            "1",
            Duration.ofHours(12)
        );
        if (applied == null) {
            // Null có thể xuất hiện trong ngữ cảnh pipeline/transaction.
            throw new IllegalStateException("No immediate Redis result");
        }
        return applied;
    }
}
~~~

Trong một call thông thường có kết quả được trả về, `true` là đã tạo key; `false` là key đã tồn tại. Timeout/connection failure không tương đương với `false`. Sau timeout, **có thể lệnh đã áp dụng** nhưng client chưa nhận ACK; thiết kế cần giữ event ID và có cách đối soát.

**Cảnh báo:** một marker `SET NX` có TTL không đủ làm idempotency bền vững cho thanh toán hoặc outbox xuyên database, vì Redis có thể mất marker khi TTL hết, eviction hoặc failover. Nếu hiệu ứng nghiệp vụ ở MongoDB hoặc payment provider, hãy lưu idempotency receipt trong **phạm vi nguồn có transaction** khi cần.

### 7.2. Counter: một lệnh atomic nhưng retry có thể nhân đôi

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

final class PageViewCounter {
    private final StringRedisTemplate redis;

    PageViewCounter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    long countVisit(String pageId) {
        Long result = redis.opsForValue().increment(
            "stats:page:" + pageId
        );
        if (result == null) {
            throw new IllegalStateException("No immediate count");
        }
        return result;
    }
}
~~~

`INCR` tự nó là thao tác nguyên tử trên server, nhưng nếu request bị timeout sau khi tăng và application **gửi lại INCR**, bộ đếm có thể tăng hai lần. Nếu chỉ cần số lượt xem xấp xỉ, có thể chấp nhận trùng theo đặc tả; nếu cần đếm đúng theo event duy nhất, cần thiết kế dedup riêng.

Tránh dùng Value String chứa JSON trên cùng key rồi gọi `increment`: Redis sẽ báo lỗi kiểu/giá trị không phải số. Với cùng một key, mọi writer phải nhất trí format.

## 8. HashOperations: thay đổi từng field mà không thay cả object

Redis Hash phù hợp cho đối tượng nhỏ có nhiều field, đặc biệt khi ứng dụng cần `HGET`/`HSET` từng trường:

~~~text
key: order:status:T-01:O-1024
  status        -> PAID
  sourceVersion -> 8
  source        -> mongodb
~~~

Ví dụ:

~~~java
import java.util.Map;
import org.springframework.data.redis.core.StringRedisTemplate;

final class OrderStatusHash {
    private final StringRedisTemplate redis;

    OrderStatusHash(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void putFields(String key, String status, long version) {
        redis.opsForHash().putAll(key, Map.of(
            "status", status,
            "sourceVersion", Long.toString(version)
        ));
    }

    String getStatus(String key) {
        Object value = redis.opsForHash().get(key, "status");
        return value == null ? null : value.toString();
    }

    Map<Object, Object> allFields(String key) {
        return redis.opsForHash().entries(key);
    }
}
~~~

`putAll` giúp ghi nhiều field vào Hash trong một thao tác tương ứng với `HSET` nhiều cặp field/value theo phiên bản hỗ trợ, nhưng **không tự bảo vệ expected version**. Một consumer nhận sự kiện v7 sau v8 vẫn có thể ghi đè status nếu không kiểm tra.

### 8.1. Tăng một field

~~~java
Long next = redis.opsForHash().increment(
    "stats:product:BOOK-01", "views", 1L
);
~~~

Nhóm Hash có thể chứa số dưới dạng string bytes để Redis xử lý bằng `HINCRBY`. Mọi writer phải thống nhất field này là số nguyên hợp lệ. **Đừng trộn Java object serialization với field số dạng text** trong cùng namespace rồi mong lệnh `HINCRBY` tự hiểu.

### 8.2. Khi nào không nên dùng Hash?

- Cần truyền nguyên một snapshot JSON có schema riêng, ít thao tác field → String JSON có thể đơn giản.
- Cần nhiều bản ghi lồng nhau/array phức tạp → Hash chỉ có field/value, không tự trở thành document database.
- Cần cập nhật hai Hash keys cùng một transaction với MongoDB → Hash không giải quyết transaction xuyên hai kho.
- Cần giữ lịch sử mọi trạng thái → Hash dạng latest-state không phải event log; cân nhắc Stream hoặc nguồn sự kiện.

## 9. ListOperations: danh sách có thứ tự, stack và queue đơn giản

Redis List giữ thứ tự phần tử theo vị trí; các lệnh điển hình là `LPUSH`, `RPUSH`, `LPOP`, `RPOP`, `LRANGE`.

~~~java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;

final class SimpleWorkList {
    private final StringRedisTemplate redis;

    SimpleWorkList(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void enqueue(String task) {
        redis.opsForList().rightPush("list:work:demo", task);
    }

    String dequeue() {
        return redis.opsForList().leftPop("list:work:demo");
    }

    List<String> previewFirstTen() {
        return redis.opsForList().range("list:work:demo", 0, 9);
    }
}
~~~

`RPUSH` thêm bên phải, `LPOP` lấy bên trái → hàng đợi FIFO theo thứ tự đã thêm, trong điều kiện không có thao tác khác làm thay đổi thứ tự.

**Giới hạn quan trọng:** khi worker lấy phần tử bằng `LPOP`, phần tử bị xóa ngay khỏi List. Nếu worker chết trước khi xử lý xong, hệ không tự có ACK/redelivery như một durable queue. Với tác vụ cần quản lý **pending, consumer group, ACK và claim**, Redis Streams thường phù hợp hơn. Nếu vẫn chọn List, phải thiết kế processing list, thao tác chuyển atomic và recovery, không chỉ gọi `leftPop`.

`range(key, 0, -1)` đọc cả danh sách có thể gây response lớn và block thời gian đáng kể; ưu tiên giới hạn kết quả và quan sát memory usage.

## 10. SetOperations: phần tử duy nhất, không bảo đảm thứ tự

Redis Set thích hợp cho tag, quan hệ membership hoặc tập khóa cần loại trùng **trong phạm vi một key**:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

final class ProductTags {
    private final StringRedisTemplate redis;

    ProductTags(StringRedisTemplate redis) {
        this.redis = redis;
    }

    long addTag(String productId, String tag) {
        Long added = redis.opsForSet().add(
            "set:product:" + productId + ":tags",
            tag
        );
        if (added == null) {
            throw new IllegalStateException("No immediate result");
        }
        return added; // 1 nếu mới thêm, 0 nếu đã tồn tại.
    }

    boolean hasTag(String productId, String tag) {
        Boolean present = redis.opsForSet().isMember(
            "set:product:" + productId + ":tags", tag
        );
        return Boolean.TRUE.equals(present);
    }
}
~~~

`SADD` cùng member lặp lại thường trả 0, **không phải duplicate-key exception**. Nếu mục tiêu là “đảm bảo sản phẩm có tag”, thêm trùng có thể được coi là idempotent success. Tuy nhiên **Set không có thứ tự duyệt ổn định**: `members` không được dùng như một API pagination có thứ tự. Với tập lớn, xem xét `SSCAN` và các giới hạn của scan cursor (có thể thấy trùng/thay đổi khi collection bị cập nhật).

Các phép giao/hợp/hiệu (`SINTER`/`SUNION`/`SDIFF`) hữu ích cho membership nhưng có thể tốn CPU/memory trên Set rất lớn. Đừng vô tình tải hàng triệu phần tử về JVM trong mỗi request.

## 11. ZSetOperations: xếp hạng theo score

**Sorted Set (ZSet)** chứa member duy nhất và một score số thực cho mỗi member. Nó thích hợp cho leaderboard, top-N và lịch sử hoạt động có điểm sắp thứ tự.

~~~java
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;

final class Leaderboard {
    private final StringRedisTemplate redis;

    Leaderboard(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void recordScore(String campaignId, String customerId, double score) {
        redis.opsForZSet().add(
            "rank:campaign:" + campaignId, customerId, score
        );
    }

    Set<String> topTen(String campaignId) {
        return redis.opsForZSet().reverseRange(
            "rank:campaign:" + campaignId, 0, 9
        );
    }
}
~~~

Nhóm phương thức còn có `range`, `rangeByScore`, `reverseRank` và `incrementScore`. Một member có **một score hiện tại**; `ZADD` cập nhật score của member đã có, không thêm thêm một bản ghi member trùng.

### 11.1. Score không phải số tiền chính xác

Score Redis Sorted Set là số thực double; không dùng nó để lưu tiền cần độ chính xác thập phân hoặc số nguyên vượt phạm vi biểu diễn chính xác. Nếu dùng timestamp millisecond như score, phải xét giới hạn biểu diễn, timezone và tie-break. Với nhiều member cùng score, thứ tự theo member bytes/lexicographic của Redis có thể ảnh hưởng kết quả; định nghĩa thứ tự ứng dụng cần rõ.

### 11.2. Khi dùng ZSet thay List?

- **List:** thứ tự đến trước/sau, push/pop, không xếp hạng theo score.
- **ZSet:** truy vấn theo score/rank và lấy top-N. Thêm/cập nhật score có chi phí khác List.
- **Stream:** lưu chuỗi event với ID và cơ chế consumer groups, không thay thế bằng leaderboard.

## 12. Các nhóm thao tác khác: Geo, HyperLogLog, Bitmap

### 12.1. GeoOperations

Redis Geo lưu tọa độ trong cấu trúc tương thích sorted set và hỗ trợ tìm kiếm theo vị trí. Spring Data Redis cung cấp `opsForGeo()`:

~~~java
import org.springframework.data.geo.Point;
import org.springframework.data.redis.core.StringRedisTemplate;

final class StoreGeoIndex {
    private final StringRedisTemplate redis;

    StoreGeoIndex(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void addStore(String storeId, double longitude, double latitude) {
        redis.opsForGeo().add(
            "geo:stores",
            new Point(longitude, latitude),
            storeId
        );
    }
}
~~~

Kinh độ/latitude phải được validate theo giới hạn và hệ tọa độ được Redis hỗ trợ; Redis Geo phù hợp cho một số tìm kiếm khoảng cách, không thay thế hệ GIS tổng quát. Khi đọc kết quả gần nhất, chọn đúng Redis version/API (ví dụ GEOSEARCH) và kiểm tra bán kính, đơn vị, sort/limit.

### 12.2. HyperLogLogOperations

HyperLogLog ước lượng **số lượng phần tử khác nhau** với bộ nhớ nhỏ; không lưu đầy đủ danh sách ID để sau này lấy ra:

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;

final class UniqueVisitEstimator {
    private final StringRedisTemplate redis;

    UniqueVisitEstimator(StringRedisTemplate redis) {
        this.redis = redis;
    }

    Long estimateUniqueUsers(String day, String userId) {
        String key = "hll:daily-users:" + day;
        redis.opsForHyperLogLog().add(key, userId);
        return redis.opsForHyperLogLog().size(key);
    }
}
~~~

`PFADD` / `PFCOUNT` dùng ước lượng, **không thích hợp** khi nghiệp vụ cần tập user chính xác, quyền truy cập hoặc thanh toán theo từng người. Không lưu PII thô trong key/metrics; xem xét hash/identifier đã xử lý theo chính sách.

### 12.3. Bitmap/bit operations

Redis String có thao tác bit để đánh dấu cờ theo offset:

~~~java
String key = "bitmap:feature-enabled:demo";
redis.opsForValue().setBit(key, 3, true);
Boolean enabled = redis.opsForValue().getBit(key, 3);
~~~

Bitmap có thể hiệu quả cho tập cờ lớn và offset hữu hạn, nhưng một offset quá lớn có thể làm key phình to. Phải validate miền offset, mô hình ID và giới hạn kích thước. `BITCOUNT` đếm bit được bật, nhưng không tương đương HyperLogLog.

## 13. StreamOperations: event log, consumer groups và ACK

**Redis Streams** dùng các entry có ID và danh sách field/value. Chúng khác List ở chỗ hỗ trợ **consumer group**, theo dõi entry đã giao nhưng chưa được ACK và cơ chế đọc lại/claim để xử lý sau khi worker lỗi. Streams vẫn cần thiết kế retention, persistence, idempotency và recovery; không tự biến Redis thành hệ thống exactly-once xuyên database.

### 13.1. Ghi event bằng Java

~~~java
import java.util.Map;
import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.connection.stream.StringRecord;
import org.springframework.data.redis.connection.stream.StreamRecords;
import org.springframework.data.redis.core.StringRedisTemplate;

final class OrderEventPublisher {
    private final StringRedisTemplate redis;

    OrderEventPublisher(StringRedisTemplate redis) {
        this.redis = redis;
    }

    RecordId publish(String eventId, String orderId, long version) {
        StringRecord record = StreamRecords.string(Map.of(
            "eventId", eventId,
            "orderId", orderId,
            "sourceVersion", Long.toString(version),
            "eventType", "OrderStatusChanged"
        )).withStreamKey("stream:orders");
        return redis.opsForStream().add(record);
    }
}
~~~

`opsForStream().add(record)` gửi entry vào Stream và trả ID Redis của entry nếu thành công. **Redis Stream ID** và **domain eventId** là hai danh tính khác nhau: Stream ID giúp điều hướng/ACK trong Stream; eventId định danh sự kiện nghiệp vụ và giúp deduplicate giữa các lần publish/retry.

Nếu MongoDB đã commit thay đổi đơn nhưng tiến trình Java chết trước lời gọi `publish`, event sẽ mất khỏi Redis. Khi nguồn là MongoDB và cần phát sự kiện đáng tin, hãy ghi **MongoDB outbox trong cùng transaction** rồi relay tới Redis Stream sau commit, thay vì dual-write trực tiếp.

### 13.2. Consumer group: từ XREADGROUP tới XACK

Ví dụ CLI chỉ để diễn giải cơ chế:

~~~redis
XGROUP CREATE stream:orders order-indexers $ MKSTREAM
XREADGROUP GROUP order-indexers worker-a COUNT 10 BLOCK 2000 STREAMS stream:orders >
XACK stream:orders order-indexers 1710000000000-0
XPENDING stream:orders order-indexers
~~~

- `XGROUP CREATE ... $ MKSTREAM` tạo group bắt đầu từ **các entry mới sau thời điểm tạo group**; nếu cần xử lý lại lịch sử, chọn starting ID khác theo quy trình replay.
- `XREADGROUP ... >` đọc các entry mới được giao cho group, với thông tin pending entry khi đã giao nhưng chưa ACK.
- `XACK` đánh dấu một entry đã xử lý theo group; ID trong ví dụ chỉ là placeholder.
- `XPENDING` giúp quan sát entry còn pending; cơ chế `XCLAIM`/`XAUTOCLAIM` có thể dùng để chuyển quyền xử lý entry bị kẹt theo điều kiện hỗ trợ.

Chỉ ACK sau khi consumer đã lưu hiệu ứng được phép **một cách idempotent** ở đích hoặc ghi bền trạng thái cần thiết. Nếu worker ghi Redis projection rồi chết trước ACK, entry có thể được gửi lại. Consumer phải nhận diện duplicate và tránh ghi lùi version hoặc lặp side effect.

### 13.3. Stream retention và failure mode

| Vấn đề | Hệ quả | Thiết kế |
|---|---|---|
| Không giới hạn kích thước Stream | RAM tăng liên tục | Trimming/retention có chính sách, giám sát pending |
| Trim quá sớm | Consumer chậm mất dữ liệu chưa xử lý | Định nghĩa replay window và quan sát lag |
| Consumer crash trước ACK | Entry pending, có thể được claim xử lý lại | Idempotent consumer và retry |
| Publish thành công nhưng ACK mất | Producer có thể publish duplicate | Domain eventId, dedup ở consumer |
| Poison event | Worker retry mãi không tiến | Quarantine/DLQ có kiểm soát |
| Failover hoặc persistence chưa phù hợp | Có rủi ro mất event chưa bền | Chọn topology/persistence/SLO và đối soát nguồn |

Các phép đọc Stream và API `StreamMessageListenerContainer`/`StreamReceiver` có cấu hình khác nhau theo imperative/reactive stack. Đừng suy rằng nghe Stream cũng giống Pub/Sub; Stream cho phép giữ entry và pending theo semantics riêng.

## 14. Redis Pub/Sub khác Redis Streams như thế nào?

Redis Pub/Sub cung cấp mô hình publish/subscribe theo channel. Khi subscriber không kết nối/không nhận được message đúng lúc, **Pub/Sub không lưu một hàng đợi bền cho subscriber đó**. Nó phù hợp với thông báo tức thời chấp nhận mất khi offline, không phù hợp làm bằng chứng duy nhất cho thanh toán hoặc event nghiệp vụ bắt buộc lưu.

| Khía cạnh | Pub/Sub | Streams |
|---|---|---|
| Địa chỉ | Channel | Stream key |
| Lưu lại message để đọc sau | Không theo semantics Pub/Sub thông thường | Có cho tới khi entry bị xóa/trim và dữ liệu còn bền |
| Consumer group / ACK | Không | Có |
| Replay | Không mặc định | Có theo ID/retention, khi dữ liệu còn |
| Đối tượng phù hợp | Tín hiệu live, invalidation best-effort | Work/event log cần pending/redelivery có thiết kế |

Spring Data Redis có các abstraction cho Pub/Sub như `RedisMessageListenerContainer`. Với tín hiệu invalidation, cần xác định rõ yêu cầu chịu mất: nếu mất một notification có thể khiến cache sai lâu, phải kết hợp TTL/version hoặc cơ chế cập nhật bền; đừng dùng Pub/Sub đơn độc để hứa cache luôn đúng.

## 15. BoundOperations và các view của RedisTemplate

Khi thao tác nhiều lần trên **cùng key**, Spring Data Redis cung cấp `boundValueOps`, `boundHashOps`, `boundListOps`, `boundSetOps` và `boundZSetOps`. Chúng giúp giảm lặp truyền key và làm code theo đúng Redis data type.

~~~java
import java.time.Duration;
import org.springframework.data.redis.core.BoundValueOperations;
import org.springframework.data.redis.core.StringRedisTemplate;

final class SimpleSessionFlag {
    private final StringRedisTemplate redis;

    SimpleSessionFlag(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void activate(String sessionId) {
        BoundValueOperations<String, String> value =
            redis.boundValueOps("session:active:" + sessionId);
        value.set("1", Duration.ofMinutes(15));
    }
}
~~~

Bound operations **không khóa key**, không tự gộp nhiều lệnh thành transaction và không thay đổi concurrency. Chúng chỉ là một API tiện lợi cho nhóm lệnh của key đó.

Một số mã phiên/session yêu cầu bảo mật cao không nên tự xây trên một cờ Redis đơn giản: cần chính sách authentication, refresh/rotation/revocation và failover phù hợp. TTL chỉ giúp quản lý vòng đời key, không thay thế authentication.

## 16. Pipeline: giảm round trip, không tự tạo transaction

Pipelining gửi nhiều lệnh Redis mà không đợi phản hồi từng lệnh trước khi gửi tiếp. Điều này có thể giảm overhead network round trip khi cần làm nhiều thao tác độc lập.

~~~mermaid
sequenceDiagram
    participant J as Java Service
    participant R as Redis Server
    Note over J,R: Không pipeline
    J->>R: SET A
    R-->>J: OK
    J->>R: SET B
    R-->>J: OK
    Note over J,R: Pipeline
    J->>R: SET C
    J->>R: SET D
    R-->>J: OK C
    R-->>J: OK D
~~~

### 16.1. `executePipelined` bằng StringRedisTemplate

~~~java
import java.nio.charset.StandardCharsets;
import java.util.List;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

final class PipelineCounterSeed {
    private final StringRedisTemplate redis;

    PipelineCounterSeed(StringRedisTemplate redis) {
        this.redis = redis;
    }

    List<Object> seed() {
        return redis.executePipelined(
            (RedisCallback<Object>) connection -> {
                for (int i = 0; i < 5; i++) {
                    byte[] key = ("demo:counter:" + i)
                        .getBytes(StandardCharsets.UTF_8);
                    byte[] value = "0".getBytes(StandardCharsets.UTF_8);
                    connection.stringCommands().set(key, value);
                }
                return null; // executePipelined yêu cầu callback trả null.
            }
        );
    }
}
~~~

Ở ví dụ trên, callback dùng **low-level RedisConnection** nên thao tác nhận byte[] đã encode; lệnh thực thi qua connection được template cấp. `executePipelined` trả danh sách kết quả sau khi pipeline kết thúc. Chi tiết serializer giải mã các response phụ thuộc template và dạng lệnh.

**Pipeline không phải atomic batch**: worker khác có thể xen lệnh giữa các command trong pipeline, và nếu kết nối mất giữa chừng, có thể chỉ một phần lệnh được server xử lý. Nó cũng không tự đảm bảo các lệnh đã được lưu bền khi failover.

### 16.2. Khi nào pipeline có ích?

- Nạp nhiều key cache **độc lập**, có giới hạn batch size.
- Đọc/ghi các thống kê không cần tất cả cập nhật như một giao dịch.
- Giảm số vòng network trong một API có nhiều Redis commands.

Không dùng pipeline để xây thao tác “kiểm tra version rồi ghi” gồm hai lệnh có thể bị xen ngang. Với CAS, dùng một lệnh điều kiện, Lua script hoặc transaction có `WATCH` phù hợp.

## 17. Redis transaction: MULTI/EXEC/WATCH và giới hạn

Redis hỗ trợ `MULTI`, `EXEC`, `DISCARD` và `WATCH`. Trong một transaction Redis, các command sau `MULTI` được queue để chạy khi `EXEC`; các command được thực thi theo thứ tự mà không có command client khác xen vào giữa chuỗi thực thi `EXEC` tương ứng.

~~~redis
MULTI
HSET order:status:demo status PAID
HINCRBY order:status:demo sourceVersion 1
EXEC
~~~

Điều này **không đồng nghĩa rollback ACID kiểu database quan hệ**: nếu một command trong transaction Redis gặp lỗi khi thực thi, Redis không tự khôi phục tất cả tác động của những command khác đã chạy. Phải hiểu command validation, dữ liệu hiện tại và đặc tả transaction của Redis.

### 17.1. WATCH cho optimistic concurrency

~~~redis
WATCH order:status:demo
HGET order:status:demo sourceVersion
# Client kiểm tra version mong đợi.
MULTI
HSET order:status:demo status PAID
HINCRBY order:status:demo sourceVersion 1
EXEC
~~~

Nếu key được watch bị một writer khác sửa theo điều kiện khiến transaction không thể commit, `EXEC` không thực hiện nhóm lệnh. Client cần nhận diện aborted transaction, tải lại dữ liệu và retry **có giới hạn**.

Mã CLI chỉ diễn giải luồng; ở Java, các thao tác `WATCH → đọc → MULTI → EXEC` phải ở **cùng connection**, nên Spring Data Redis có `SessionCallback`. Không gọi các lệnh trên những connection được lấy ngẫu nhiên qua nhiều template invocations rồi mặc định cùng transaction.

### 17.2. Spring `@Transactional` không biến Redis thành transaction MongoDB

`RedisTemplate` **không mặc định tự tham gia** mọi Spring-managed transaction. Khi muốn tham gia giao dịch Redis trong ngữ cảnh Spring phù hợp, cần cấu hình transaction support cho template, ví dụ `setEnableTransactionSupport(true)`, đồng thời hiểu connection binding và transaction manager thực tế.

Kể cả khi application có `@Transactional` của MongoDB và Redis template đã bật transaction support, **điều đó không tạo một distributed ACID transaction phối hợp giữa MongoDB và Redis**. Khi cần phát cache event sau MongoDB commit, dùng outbox và xử lý projection/idempotency thay vì dựa vào việc hai API đều nằm trong một phương thức có annotation.

**Hạn chế Redis Cluster:** multi-key operation, script hoặc transaction phải tuân thủ yêu cầu hash slot/cross-slot của command liên quan. Nếu cần các key cùng slot, có thể dùng Redis hash tags có kiểm soát, ví dụ `order:{O-42}:status` và `order:{O-42}:version`. Việc dùng hash tag tập trung quá nhiều hot keys vào một slot cũng có thể gây mất cân bằng tải.

## 18. Lua script: kiểm tra–ghi nguyên tử theo version

Giả sử Redis Hash là projection trạng thái mới nhất của một đơn:

~~~text
key = order:status:T-01:O-1024
status = PENDING
sourceVersion = 7
~~~

Hai lệnh `HGET version` rồi `HSET status` tách biệt có **race condition**. Với Redis, có thể thực hiện check-and-update trên **một key trong Lua script**:

~~~lua
-- KEYS[1] = Redis Hash key
-- ARGV[1] = expectedVersion dạng chuỗi
-- ARGV[2] = nextStatus
if redis.call('EXISTS', KEYS[1]) == 0 then
    return -1
end
local current = redis.call('HGET', KEYS[1], 'sourceVersion')
if current == false then
    return -2
end
if current ~= ARGV[1] then
    return 0
end
redis.call('HINCRBY', KEYS[1], 'sourceVersion', 1)
redis.call('HSET', KEYS[1], 'status', ARGV[2])
return 1
~~~

Kết quả: `1` = đã cập nhật; `0` = version không khớp; `-1` = key thiếu; `-2` = field version thiếu. Các dạng lỗi dữ liệu khác như field version không chứa số nguyên hợp lệ sẽ gây **Redis error**, không phải condition-not-met.

### 18.1. Gọi script với StringRedisTemplate

~~~java
import java.util.List;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.script.DefaultRedisScript;

final class RedisOrderCas {
    private static final String SCRIPT_TEXT = """
        if redis.call('EXISTS', KEYS[1]) == 0 then return -1 end
        local old = redis.call('HGET', KEYS[1], 'sourceVersion')
        if old == false then return -2 end
        if old ~= ARGV[1] then return 0 end
        redis.call('HINCRBY', KEYS[1], 'sourceVersion', 1)
        redis.call('HSET', KEYS[1], 'status', ARGV[2])
        return 1
        """;

    private final StringRedisTemplate redis;
    private final DefaultRedisScript<Long> script;

    RedisOrderCas(StringRedisTemplate redis) {
        this.redis = redis;
        this.script = new DefaultRedisScript<>();
        this.script.setScriptText(SCRIPT_TEXT);
        this.script.setResultType(Long.class);
    }

    long update(String key, long expectedVersion, String newStatus) {
        Long code = redis.execute(
            script,
            List.of(key),
            Long.toString(expectedVersion),
            newStatus
        );
        if (code == null) {
            throw new IllegalStateException("No script outcome");
        }
        return code;
    }
}
~~~

Ví dụ Java 17+ sử dụng text block. Trong ứng dụng thực, **đăng ký `DefaultRedisScript` thành bean dùng chung** để giảm việc khởi tạo/tính SHA mỗi request. Template truyền `KEYS` qua key serializer và `ARGV` qua value serializer; vì vậy `StringRedisTemplate` phù hợp khi key và args là text.

**Cảnh báo quan trọng:** Lua chạy atomic theo khả năng thực thi của Redis trên server, nhưng nếu script gặp lỗi sau một lệnh ghi, Redis **không rollback các lệnh đã thực hiện trước đó**. Script đặt `HINCRBY` trước `HSET` để lỗi kiểu số không xảy ra sau khi status đã được ghi; vẫn cần validate schema và không thực hiện nhiều tác dụng phụ phức tạp không kiểm soát. Khi timeout sau `EVAL`, client vẫn có thể **UNKNOWN_OUTCOME**. Version guard giúp tránh một số ghi lặp, nhưng không xác định chắc ai đã thực hiện lần trước.

### 18.2. Redis projection mới nhất khác command trên nguồn

Một consumer nhận `OrderPaid(version=8)` thường muốn **chỉ áp dụng event mới hơn** thay vì yêu cầu expected version đúng bằng 7; khi event v8 tới trước v7, quy tắc phù hợp là `incomingVersion > currentVersion`, không phải cứ đòi version tăng đúng 1 nếu read model được phép nạp snapshot mới. Timeline/audit cần quy tắc khác để không mất event.

Script phía trên minh họa CAS kiểu command; với latest-state projection nên thay guard bằng **compare incoming sourceVersion lớn hơn** và update status/version cùng một script hoặc lệnh atomic. Nếu event có thể thiếu khoảng version và nghiệp vụ yêu cầu thứ tự đầy đủ, cần phát hiện gap/replay.

## 19. Cache-aside, stale read và nguồn có thẩm quyền

Trong module, giả sử **MongoDB** là nguồn trạng thái đơn hàng; Redis giữ cache tóm tắt; Cassandra giữ timeline; Neo4j chứa read model quan hệ. Một thao tác đọc cache-aside:

~~~mermaid
sequenceDiagram
    participant API as Java Order API
    participant RED as Redis cache
    participant M as MongoDB source
    API->>RED: GET cache:order:O-1024
    alt Cache hit và đủ mới
        RED-->>API: OrderSummary
    else Cache miss / stale
        RED-->>API: null hoặc v7
        API->>M: Read authoritative order
        M-->>API: PAID, v8
        API->>RED: Cache v8 với TTL
    end
~~~

### 19.1. Cache miss không có nghĩa tài nguyên không tồn tại

Nếu `get` trả `null`:

- Key chưa được tạo.
- TTL đã hết.
- Redis đã evict key do chính sách memory.
- Writer dùng serializer/namespace khác nên đang đọc **byte key khác**.
- Projection chưa nhận event mới.

Vì vậy, một `GET /orders/{id}` cần **404 có thẩm quyền** không được trả 404 chỉ vì Redis miss. Phải đọc từ nguồn có thẩm quyền hoặc theo read policy đã công bố.

### 19.2. Cache-aside có race khi hai request cùng nạp dữ liệu

~~~text
T1 Reader A đọc MongoDB version 7
T2 Writer B commit MongoDB version 8
T3 Reader C đọc MongoDB version 8, ghi Redis v8
T4 Reader A ghi Redis v7 (nếu không có version guard)
~~~

Kết quả Redis bị **lùi về v7** dù nguồn đã là v8. Chỉ dùng TTL ngắn không ngăn sai lệch tức thời; hãy lưu `sourceVersion` và áp dụng **conditional write** tại Redis hoặc invalidation đúng quy tắc. Một thao tác `SET` vô điều kiện là nguy hiểm nếu nhiều reader cùng populate cache.

### 19.3. Trả kết quả ngay sau command

Nếu POST thanh toán trả `status=PAID,version=8` từ MongoDB commit, giao diện có thể dùng kết quả này thay vì GET lại cache v7. Nếu GET sau đó cần mức bảo đảm **read-your-writes**, truyền `minVersion=8` và chỉ nhận Redis nếu cache đạt version tương ứng; nếu chưa, fallback/đợi có giới hạn hoặc trả trạng thái chờ theo contract.

Redis cache không thay thế MongoDB source trong các quyết định thanh toán, chuyển trạng thái hoặc quyền truy cập đòi tính đúng mạnh.

### 19.4. Cache stampede và negative caching

Một hot key hết TTL có thể khiến nhiều request cùng fallback về MongoDB:

- Dùng TTL có jitter để tránh hàng loạt key hết hạn cùng lúc.
- Có thể áp dụng single-flight/local coalescing cho một instance hoặc chiến lược refresh phù hợp.
- Negative caching cho not found **chỉ khi read policy cho phép**, với TTL ngắn và cơ chế invalidation khi resource mới xuất hiện.
- Không dùng khóa Redis với TTL rồi tự xem đó là distributed lock hoàn chỉnh cho side effect quan trọng; nếu dùng lease/fencing, cần giao thức rõ.

## 20. Phân loại kết quả và lỗi Redis trong Java

Kết quả Redis không luôn được biểu diễn bằng exception. Một số phép kiểm tra hợp lệ trả `null` hoặc `false`:

| Trường hợp | Tín hiệu thường gặp | Diễn giải đúng |
|---|---|---|
| `GET` key không có | `null` | Cache miss/key absent ở read path đó |
| `HGET` field không có | `null` | Field absent, có thể key cũng absent |
| `SET NX` không tạo | `false` | Key đã tồn tại tại lúc thực thi được xác nhận |
| `SADD` member đã có | `0` | Không có member mới |
| `ZADD` member đang có | Result phụ thuộc lệnh/semantics | Có thể update score chứ không phải thêm member mới |
| `LPOP` List rỗng | `null` | Không có phần tử để pop |
| Pipeline/transaction đang queue | Kết quả tức thời có thể `null` | Chưa phải kết quả lệnh sau khi pipeline/EXEC hoàn tất |
| Connection/TLS/auth timeout | Exception Spring Data/driver | Lỗi hạ tầng, không được biến thành miss |
| Wrong Redis data type | Redis error được ánh xạ thành exception | Dùng sai nhóm lệnh/schema, không phải not found |
| Timeout sau lệnh ghi | Exception, outcome chưa chắc | Có thể server đã áp dụng, cần idempotency |

### 20.1. Không bắt tất cả RuntimeException để trả null

~~~java
// PHẢN VÍ DỤ — KHÔNG dùng trong production.
try {
    return redis.opsForValue().get(key);
} catch (RuntimeException failure) {
    return null; // Sai: timeout bị coi thành cache miss.
}
~~~

Nếu đọc cache gặp lỗi, application có thể chọn **fallback về nguồn** cho chức năng được phép degrade, nhưng phải ghi nhận `CACHE_UNAVAILABLE` trong telemetry và bảo vệ nguồn khỏi thundering herd. Không để fallback vô hạn gây quá tải MongoDB khi Redis mất toàn cụm.

### 20.2. Retry phải theo ngữ nghĩa thao tác

| Thao tác | Retry có an toàn tuyệt đối không? | Vì sao |
|---|---|---|
| `GET`, `HGET` | Thường retry bounded được khi lỗi tạm thời | Không có side effect ghi nhưng vẫn tốn deadline |
| `SET key same value` | Có thể idempotent về bytes value | TTL, concurrency và side effect khác cần xét |
| `INCR`, `HINCRBY` | **Không** khi cần đếm đúng | Lặp có thể tăng hai lần |
| `LPOP` | **Không** | Có thể lấy/phá hủy một phần tử rồi mất response |
| `XADD` | **Không** nếu mỗi lần tạo entry ID mới | Duplicate events khi mất ACK |
| CAS script theo version | Chặn một số replay nhưng outcome vẫn có thể không rõ | Retry có thể trả version conflict do lần trước |
| Consumer ACK | Phải phối hợp hiệu ứng idempotent | ACK lặp và redelivery có ngữ nghĩa riêng |

Khi caller không biết lệnh đã chạy hay chưa, lưu/tái sử dụng **commandId/eventId** ở phạm vi nguồn thích hợp và thực hiện reconciliation thay vì retry mù.

## 21. Performance, cluster và vận hành

### 21.1. Độ trễ end-to-end khác thời gian server xử lý lệnh

Redis nhanh không có nghĩa một endpoint luôn nhanh. Độ trễ còn gồm **connection acquisition, TLS, serialization JSON, số round trip, network RTT, blocking calls và contention ở key nóng**. Đo p50/p95/p99, throughput và timeout theo operation; so sánh `GET` đơn với Lua script, `SMEMBERS` lớn, `ZRANGE` sâu hoặc hàng nghìn command cùng request.

### 21.2. Đừng dùng KEYS để khám phá dữ liệu lớn ở production

`KEYS pattern` có thể gây công việc lớn trên server khi keyspace rộng. Dùng `SCAN` hoặc API scan cursor khi cần duyệt từng phần; chú ý SCAN **không tự tạo snapshot bất biến** khi keyspace đang đổi và có thể có kết quả trùng trong một số tình huống.

Các thao tác lấy toàn bộ nội dung như `SMEMBERS`, `HGETALL`, `LRANGE 0 -1` hoặc `ZRANGE` không giới hạn có thể trả khối lượng lớn. Cần bound size, cursor/range và giới hạn API.

### 21.3. Redis Cluster và multi-key commands

Redis Cluster chia keyspace theo **hash slot**. Với nhiều multi-key operations, transaction và script, các key phải tương thích cùng slot; nếu không Redis có thể trả `CROSSSLOT`. Dùng hash tag có chủ đích cho một nhóm key phải phối hợp nhưng không dồn toàn hệ vào một slot.

Replication/failover Redis có thể bất đồng bộ; một primary xác nhận ghi **không có nghĩa tất cả replica đã theo kịp**, và các bảo đảm độ bền phụ thuộc persistence/replication policy. Với dữ liệu nguồn có yêu cầu độ bền cao, đừng coi Redis cache là nguồn duy nhất chỉ vì template trả thành công.

### 21.4. Bộ metric gợi ý

| Metric | Điều cần theo dõi |
|---|---|
| `redis_command_latency_p95/p99` | Thời gian nhóm GET/SET/HGET/SCRIPT/STREAM |
| `redis_timeout_total` | Lỗi timeout, tách read/write |
| `redis_pool_wait` | Chờ connection, busy connections |
| `cache_hit_ratio` | Mức tải được cache hấp thụ |
| `cache_stale_read_total` | Lần đọc không đạt minVersion |
| `redis_evicted_keys` | Áp lực bộ nhớ làm mất key cache |
| `redis_memory_used` | Tăng trưởng RAM, fragment và TTL coverage |
| `stream_pending_count` | Consumer chậm/không ACK |
| `stream_oldest_pending_age` | Thời gian entry pending lâu nhất |
| `consumer_redelivery_total` | Duplicate/retry trong workflow |
| `crossslot_error_total` | Multi-key operation không hợp topology |
| `serialization_failure_total` | Schema/codec không tương thích |

Không dùng raw `userId`, `orderId`, `eventId` làm metric labels; dùng nhãn hữu hạn như `operation`, `result`, `serializer`, `dataType` và `databaseRole`. Trace/log có kiểm soát truy cập mới phù hợp để điều tra một key cụ thể.

## 22. Kiểm thử serialization, TTL, cấu trúc dữ liệu và concurrency

### 22.1. Vì sao test mock không đủ?

Mock `StringRedisTemplate` có thể kiểm tra tên method được gọi, nhưng không chứng minh Redis thật sẽ:

- Lưu key/value thành byte như mong muốn.
- Từ chối phép `GET` trên một Hash key.
- Áp dụng `SET NX` atomic khi hai writer cùng chạy.
- Đếm TTL đúng và hết hạn key.
- Thực thi Lua/CAS không bị xen lệnh.
- Báo `CROSSSLOT` trong Redis Cluster.
- Có pending/redelivery và `XACK` như thiết kế.

Tích hợp nên dùng Redis test instance hoặc container cô lập, đúng phiên bản/topology phù hợp; không dùng dữ liệu production làm nơi test eviction/failover.

### 22.2. Ví dụ kiểm tra tương thích String serializer

~~~java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;

import static org.junit.jupiter.api.Assertions.assertEquals;

@SpringBootTest
class RedisStringTemplateIT {
    @Autowired StringRedisTemplate redis;

    @Test
    void valueCanBeReadBack() {
        String key = "test:redis:hello";
        try {
            redis.opsForValue().set(
                key, "xin-chao", Duration.ofSeconds(30)
            );
            assertEquals("xin-chao", redis.opsForValue().get(key));
        } finally {
            redis.delete(key);
        }
    }
}
~~~

Đây là **integration test skeleton**: cần Redis test instance đã cấu hình, test isolation, key namespace riêng cho từng execution để tránh cạnh tranh và môi trường Spring Boot đúng phiên bản. Nó **chưa được chạy** trong bước soạn nội dung này.

### 22.3. Ma trận kiểm thử cần có

| Bài thử | Kỳ vọng |
|---|---|
| String template SET/GET text | Redis CLI nhìn thấy bytes text đúng format |
| Typed RedisTemplate JSON round-trip | Đọc lại DTO đúng schema/version, không còn Java serialization |
| Hai template khác keySerializer | Chứng minh key byte khác và nguyên nhân cache miss |
| Value có TTL | Key hết hạn; phân biệt -1/-2 của TTL |
| Hai client `SET NX` cùng key | Một lần tạo thành công, lần kia bị từ chối |
| `INCR` retry sau mất ACK | Có nguy cơ đếm lặp; ứng dụng phản ánh chính sách |
| Hash field thiếu/key thiếu | `HGET` không bị suy nhầm thành lỗi hạ tầng |
| Lua CAS version 7 | Một update thành công; snapshot cũ không ghi đè |
| Lua field version sai kiểu | Exception dữ liệu không bị đổi thành conflict |
| List `LPOP` và crash | Phát hiện yêu cầu pending/recovery nếu dùng làm queue |
| Set add trùng | Member không nhân đôi; return count được diễn giải đúng |
| Sorted Set score cùng member | Member được cập nhật score thay vì thêm duplicate |
| Stream consumer crash trước ACK | Có pending/redelivery; consumer idempotent |
| Cache populate v7 sau v8 | Version guard ngăn cache rollback |
| Redis downtime | Fallback giới hạn, không biến technical error thành 404 |
| Cluster cross-slot | Multi-key command/script bị từ chối khi key khác slot |

### 22.4. Kiểm thử idempotency cần hai điểm lỗi

**Điểm A:** server đã áp dụng lệnh nhưng ACK trả cho Java bị mất. **Điểm B:** consumer đã ghi hiệu ứng vào Redis hoặc kho đích nhưng ACK broker/Stream chưa được gửi. Đây là hai cách message/command bị thực thi lại; một test chỉ gọi `setIfAbsent` hai lần tuần tự chưa đủ chứng minh ứng dụng xử lý được cả hai.

## 23. Bài tập thực hành: thiết kế Redis adapter cho Order Service

**Bối cảnh:** dịch vụ Java lưu đơn có thẩm quyền trong MongoDB. Redis phục vụ:

- Cache tóm tắt đơn cho màn hình.
- Hash lưu `status` và `sourceVersion` cho một số truy vấn nhanh.
- Set lưu tag của sản phẩm.
- Sorted Set lưu top khách hàng theo điểm.
- Stream làm kênh cập nhật read model; Cassandra giữ timeline, Neo4j giữ quan hệ mua hàng.

### Yêu cầu

1. Viết cấu hình `StringRedisTemplate` và một `RedisTemplate<String,OrderSummary>` có serializer key/value tường minh. Mô tả **byte format** của từng template.
2. Tạo key `cache:order:T-01:O-42` chứa JSON `OrderSummary(status=PAID,sourceVersion=8)` với TTL 2 phút. Thử đọc key đó bằng một template key serializer khác và giải thích kết quả.
3. Dùng `opsForValue().setIfAbsent` với TTL để đánh dấu một event đã thấy. Phân biệt `true`, `false` và **timeout**. Vì sao marker Redis chưa đủ làm idempotency cho payment?
4. Dùng Hash lưu `status` và `sourceVersion`. Viết Lua CAS cập nhật trạng thái nếu expectedVersion còn đúng, rồi thử hai writer đồng thời.
5. Dùng `opsForList` tạo FIFO demo. Giải thích điều xảy ra khi worker chết **sau LPOP trước khi xử lý**; so sánh với Streams.
6. Dùng `opsForSet` thêm tag `gift` hai lần. Kết quả lần hai có phải exception không?
7. Dùng `opsForZSet` lưu một leaderboard và lấy top 10. Nếu hai khách cùng score, cần kiểm tra tie-break thế nào?
8. Dùng `StreamRecords.string` phát event `OrderPaid` gồm `eventId` và `sourceVersion`; mô tả cách consumer group ACK và xử lý redelivery.
9. Giả sử MongoDB đã có version 8 còn Redis version 7. Thiết kế `GET /orders/O-42?minVersion=8` và đường fallback an toàn.
10. Khi event version 7 đến **sau** version 8, viết nguyên tắc cập nhật Redis latest-state để không lùi trạng thái. Cassandra timeline có được bỏ event version 7 không?
11. Dùng `executePipelined` seed 100 key độc lập. Giải thích vì sao pipeline không phải transaction và batch size nên bị giới hạn.
12. Lập metric và integration tests cho TTL, serializer mismatch, Redis timeout sau lệnh ghi, script lỗi schema, cache stampede và Stream redelivery.

### Hướng giải và tiêu chí đánh giá

- **Template/serializer:** key của StringRedisTemplate là UTF-8 string; DTO dùng serializer JSON tường minh theo Spring Data version. Cần test round-trip trên Redis thật.
- **SET NX:** một lệnh điều kiện atomic trên một key; `false` là điều kiện không thỏa, không phải lỗi mạng; timeout có thể là unknown outcome.
- **Hash CAS:** dùng `KEYS[1]`, `ARGV` trong Lua; kiểm tra sourceVersion và cập nhật status/version trong một script. Với latest-state, dùng quy tắc **incomingVersion mới hơn**.
- **List/Stream:** List pop không cung cấp ACK/durable pending theo mặc định; Stream consumer group có pending và ACK nhưng vẫn cần idempotent consumer.
- **Cache consistency:** cache miss hoặc version cũ không chứng minh MongoDB thiếu đơn; fallback nguồn và dùng TTL/invalidation theo SLO.
- **Projection:** Redis latest-state chỉ giữ bản mới; Cassandra timeline phải lưu các event lịch sử hợp lệ theo eventId, không xóa mọi event cũ chỉ vì đã nhận v8.
- **Performance:** pipeline giảm RTT nhưng không atomic, tránh tải nguyên Hash/Set/List quá lớn; đo p95/p99, memory, backlog và lỗi serialization.

## 24. Checklist khi triển khai Spring Data Redis

1. **Mục đích:** Redis là cache, nguồn có thẩm quyền, rate limiter, leaderboard hay event transport? Đã công bố mức consistency/durability chưa?
2. **Template:** chọn `StringRedisTemplate` hay `RedisTemplate<K,V>` theo format rõ ràng?
3. **Serializer:** key/value/hashKey/hashValue đều được cấu hình tường minh, có test cross-service?
4. **Version API:** Spring Data Redis 3.x/4.x, Jackson 2/3 và driver Lettuce/Jedis đã tương thích?
5. **Key namespace:** có tenant scope, định danh an toàn, data type ổn định, giới hạn cardinality?
6. **TTL:** key nào cần hạn; tạo/update có giữ hay xóa TTL; test -1/-2 và eviction?
7. **Value:** `GET/SET/INCR` có đúng kiểu bytes; retry counter đã xét duplicate?
8. **Hash:** field serializers và schema được thống nhất; nhiều lệnh HGET/HSET có cần CAS?
9. **List:** có cần ACK/recovery? Nếu có, List pop đơn thuần có đủ không?
10. **Set:** không suy Set có thứ tự; dùng SCAN/range và giới hạn dữ liệu lớn?
11. **ZSet:** score double có phù hợp; tie-break và top-N đúng nghiệp vụ?
12. **Geo/HLL/Bitmap:** có hiểu tính xấp xỉ, phạm vi offset hoặc giới hạn tọa độ?
13. **Stream:** có eventId, consumer group, pending, ACK, replay, retention và poison handling?
14. **Pipeline/transaction:** đã phân biệt batch giảm RTT với nhóm lệnh atomic; connection/SessionCallback đúng?
15. **Lua:** script có validate dữ liệu, xử lý error/unknown outcome, giới hạn số key/slot?
16. **Cache:** read source, invalidation, cache stampede, negative caching và minVersion có hợp đồng rõ?
17. **Cluster/HA:** cross-slot, failover, replica lag, persistence và topology được kiểm thử?
18. **Errors:** phân biệt null/false/0 với exception và timeout không xác định kết quả?
19. **Security:** TLS, credential, key/PII, deserialization, log redaction và phân quyền Redis ACL?
20. **Operations:** p95/p99, pool wait, memory, evictions, hit ratio, Stream lag và error rate?
21. **Testing:** có integration test Redis thật, concurrent writers, script, TTL, serializer và crash/retry?

## 25. Ghi nhớ

**`StringRedisTemplate`** là lựa chọn thuận tiện cho các key/value text; **`RedisTemplate<K,V>`** cung cấp khả năng ánh xạ kiểu Java linh hoạt hơn, nhưng yêu cầu **serializer nhất quán**. Redis không biết POJO của bạn; key, value và hash fields cuối cùng đều là bytes, còn data type Redis quyết định nhóm lệnh có thể thực hiện.

Hãy chọn **`opsForValue`, `opsForHash`, `opsForList`, `opsForSet`, `opsForZSet`** theo đúng ngữ nghĩa thay vì biến mọi dữ liệu thành JSON String. Khi cần, áp dụng **Geo, HyperLogLog, Bitmap, Streams**, nhưng nhớ rằng thứ tự, uniqueness, độ chính xác, ACK và retention **khác nhau giữa các cấu trúc**.

Redis có thể thực thi **lệnh đơn atomic**, Lua script, transaction và pipeline; song chúng **không tạo transaction xuyên MongoDB, Cassandra, Neo4j hoặc dịch vụ ngoài**. Thiết kế key namespace, TTL, version, idempotency, fallback và quan sát lỗi ngay từ đầu. Một Redis adapter tốt không chỉ đọc/ghi nhanh: nó phải **đúng kiểu dữ liệu, rõ serialization, chống được cập nhật sai thứ tự và phục hồi được khi timeout, failover hoặc consumer xử lý lặp**.

### Tài liệu tham khảo chính thức

- [Spring Data Redis – Working with Objects through RedisTemplate](https://docs.spring.io/spring-data/redis/reference/redis/template.html)
- [Spring Data Redis – Redis Streams](https://docs.spring.io/spring-data/redis/reference/redis/redis-streams.html)
- [Spring Data Redis – Redis Transactions](https://docs.spring.io/spring-data/redis/reference/redis/transactions.html)
- [Spring Data Redis – Pipelining](https://docs.spring.io/spring-data/redis/reference/redis/pipelining.html)
- [Spring Data Redis – Scripting](https://docs.spring.io/spring-data/redis/reference/redis/scripting.html)
- [Spring Data Redis – RedisTemplate API](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/core/RedisTemplate.html)
- [Spring Data Redis – JacksonJsonRedisSerializer API (4.x)](https://docs.spring.io/spring-data/redis/docs/current/api/org/springframework/data/redis/serializer/JacksonJsonRedisSerializer.html)
