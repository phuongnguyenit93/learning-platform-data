# Cô lập key và dọn dữ liệu khi test chạy song song

Một integration test dùng Redis có thể chạy xanh khi thực hiện riêng lẻ nhưng đỏ thất thường trên CI: test A ghi `cart:customer-1` đúng lúc test B cũng dùng khóa đó; bài test C gọi `FLUSHDB` và xóa cache của worker khác; dữ liệu TTL còn sót làm request sau đọc nhầm; hoặc consumer bất đồng bộ ghi lại key sau khi `@AfterEach` đã cleanup. Đây thường không phải lỗi ngẫu nhiên của Redis mà là lỗi **quyền sở hữu state, thiết kế key và vòng đời tài nguyên**.

**Cô lập key và dọn dữ liệu khi test chạy song song** là thiết kế sao cho mỗi test invocation có một phạm vi Redis rõ ràng, không vô tình chia sẻ key với invocation khác, không xóa dữ liệu mình không sở hữu và biết khi nào những producer/consumer liên quan đã hoàn thành. Bài thuộc chương **Cache và Redis** của học phần `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`. Học phần thực hành kiểm thử tích hợp API, service, database, messaging và phụ thuộc ngoài với JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu để chạy ổn định trong CI.

Sau bài học, người học có thể chọn mô hình cô lập Redis, thiết kế key prefix theo test run/worker/invocation, cleanup bằng registry hoặc `SCAN` theo quyền sở hữu, kiểm TTL và Spring Cache, cũng như kiểm cache invalidation, distributed lock, Redis Streams, rate limiting và các race giữa nhiều worker.

## 1. Tình huống lỗi: hai test cùng dùng một Redis key

Một service có Redis key giá hàng:

```text
prices::sku-001 = 120000
TTL = 10 phút
```

Test A chuẩn bị giá khuyến mãi `90000`, còn test B chuẩn bị giá thường `120000`. Khi cả hai dùng Redis chung:

```mermaid
sequenceDiagram
    participant A as CI Worker A
    participant R as Redis dùng chung
    participant B as CI Worker B
    A->>R: SET prices::sku-001 = 90000
    B->>R: SET prices::sku-001 = 120000
    A->>R: GET prices::sku-001
    R-->>A: 120000
    A-->>A: FAIL dù logic của A không đổi
    A->>R: FLUSHDB trong cleanup
    B->>R: GET prices::sku-001
    R-->>B: nil
    B-->>B: FAIL vì A xóa dữ liệu của B
```

Có hai bug riêng: **key collision** do ghi trùng key và **cleanup collision** do xóa state không thuộc test. Bỏ chạy song song hoặc thêm `Thread.sleep` chỉ che đi lỗi thiết kế, không sửa nguyên nhân.

| Dạng state | Ví dụ | Cơ chế nhiễu |
|---|---|---|
| String cache | `price:sku-001` | Giá trị ghi đè |
| Hash cart | `cart:customer-1` | Field/TTL/`DEL` chung |
| Set/Sorted Set | `online-users` hoặc `ratelimit:ip` | Count, score và member nhiễu |
| Lock | `lock:tenant-1:sku-1` | Worker khác bị chặn hoặc release nhầm |
| Stream | `orders-stream` | Event và consumer group dùng chung |
| Pub/Sub | `orders-events` | Subscriber nhận event ngoài test |
| Idempotency | `idem:request-1` | Request độc lập bị coi là retry |
| Spring Cache | `prices::sku-001` | Key vật lý khác key mà test tưởng |
| Background worker | Ghi key sau xử lý event | Dữ liệu xuất hiện lại sau cleanup |

## 2. Bốn lớp cô lập phải được phân biệt

- **Key isolation:** tên Redis key của hai invocation độc lập không trùng ngoài ý muốn.
- **Data cleanup:** test xóa đúng key hoặc state thuộc quyền sở hữu của mình.
- **Lifecycle isolation:** Redis instance, Spring context và các producer/consumer có vòng đời phù hợp.
- **Time isolation:** TTL, retry, expiration và async operations không tạo kết quả phụ thuộc scheduling tình cờ.

| Cơ chế | Giải quyết | Chưa giải quyết |
|---|---|---|
| UUID trong key | Va chạm giữa invocation | Dọn state, background jobs |
| Prefix riêng | Giới hạn phạm vi thao tác theo ownership | Code vẫn ghi key cố định không có prefix |
| Container riêng | Keyspace và config instance độc lập | Logic cache invalidation sai |
| `@AfterEach` | Cleanup ở lifecycle test thông thường | JVM bị kill hoặc writer chạy trễ |
| TTL | Giảm rác khi cleanup không chạy | Làm sạch ngay tại kết thúc test |
| `SCAN` theo prefix | Tìm các key thuộc một namespace | Snapshot nhất quán trong lúc có ghi đồng thời |
| `@Transactional` trên test DB | Rollback một số thay đổi PostgreSQL | Redis `SET`/`DEL` độc lập |
| `@DirtiesContext` | Loại Spring context khỏi cache | Không xóa Redis key đã commit |

Không được kết luận “test isolated” chỉ vì đã thêm một suffix random; phải xác minh **mọi Redis write path** của test thực sự dùng namespace đó.

## 3. Thiết kế key schema theo quyền sở hữu

Định dạng cơ bản:

```text
<application>:<environment>:<feature>:<scope>:<business-key>
```

Ví dụ production:

```text
checkout:prod:prices:tenant-42:sku-001
checkout:prod:cart:tenant-42:customer-101
checkout:prod:idem:tenant-42:request-abc
```

Ví dụ trong test:

```text
it:checkout:<invocation-id>:prices:tenant-42:sku-001
it:checkout:<invocation-id>:cart:tenant-42:customer-101
it:checkout:<invocation-id>:idem:tenant-42:request-abc
```

Trong CI có nhiều worker, có thể thêm thông tin để truy lỗi:

```text
it:checkout:<run-id>:<worker-id>:<invocation-id>:<feature>:<key>
```

| Thành phần | Ý nghĩa | Lưu ý |
|---|---|---|
| Application | Chủ sở hữu feature | Không dùng một prefix cho mọi app |
| Environment | Chỉ định test/dev/prod | Không trỏ test tới prefix production |
| Run ID | Lượt CI | Giúp quan sát, không phải nguồn duy nhất bảo đảm uniqueness |
| Worker ID | Shard/runner | Một worker vẫn chạy nhiều invocations |
| Invocation ID | Một lần chạy test | Sinh UUID mới cho mỗi invocation |
| Feature | Cache, cart, lock, stream | Cô lập các nhóm state có lifecycle khác |
| Business key | Tenant/order/SKU trong scenario | Có thể được chia sẻ có chủ đích trong một scenario |

**Quan trọng:** khi hai actor trong **cùng test** cố ý tranh chấp một cart hoặc lock, họ phải dùng **cùng invocation prefix và cùng business key**. Khi đó test mới kiểm được race thật. Hai scenario khác nhau dùng invocation khác nhau.

### 3.1. Sinh prefix an toàn

```java
String invocationId = UUID.randomUUID().toString();

String prefix = "it:checkout:" + invocationId + ":";
String key = prefix + "cart:customer-1";
```

UUID chuẩn sử dụng tập ký tự phù hợp cho Redis glob-pattern. Không nối trực tiếp email, số điện thoại, token hoặc giá trị CI tùy ý vào prefix sẽ được dùng cho cleanup. `SCAN MATCH` sử dụng wildcard như `*`, `?` và dấu ngoặc vuông: một input chứa những ký tự này có thể khiến pattern xóa nhầm.

Nếu muốn thêm run/worker ID, hãy validate hoặc encode chúng, và **vẫn sinh invocation UUID riêng**. Không dùng timestamp millisecond, test class name hay worker ID làm cơ chế uniqueness duy nhất.

### 3.2. Không phải mọi state nằm ở một String key

| Redis type | Đơn vị chứa state | Cách cô lập |
|---|---|---|
| String | Key | Prefix key |
| Hash | Key + fields | Prefix hash key, không chỉ field |
| List/Set/Sorted Set | Key + members | Prefix container key |
| Stream | Stream key + entries/group metadata | Prefix stream, group/consumer theo scenario |
| Lock | Lock key + owner token | Prefix lock key và kiểm token khi release |
| Rate limiter | Counter/window key | Scope theo identity/tenant đúng contract |
| Pub/Sub | Channel + subscribers | Prefix channel và kiểm lifecycle subscription |

Ví dụ `HSET cart:customer-1 testA 2` và `HSET cart:customer-1 testB 5` tuy khác hash fields nhưng vẫn nằm trong cùng key. `DEL cart:customer-1`, TTL và `HLEN` của hai test có thể tác động nhau. Hãy đổi thành hai **hash keys** khác nhau nếu không có nhu cầu chia sẻ.

## 4. Chọn Redis chung, logical DB hay container riêng?

**Container riêng cho test class/suite** giúp có Redis engine thật, keyspace độc lập và khả năng phá hủy có kiểm soát. Nó thích hợp với test fault injection, thay cấu hình server hoặc cần kiểm production-style key cố định. Chi phí là container startup và tài nguyên CI.

**Redis dùng chung với namespace per invocation** phù hợp với suite chạy song song nếu tất cả write/read/cleanup paths dùng prefix độc lập và producers được dừng trước cleanup. TTL đóng vai trò lớp bảo vệ khi test chết bất thường.

**Logical DB index** trong Redis standalone có thể tách keys, nhưng không phải phương án phổ quát: Redis Cluster thường chỉ dùng DB 0 và không hỗ trợ `SELECT` như standalone; DB index cũng không tách CPU, memory hay quyền truy cập. Không coi logical DB như ranh giới bảo mật.

| Tình huống | Chiến lược nên cân nhắc |
|---|---|
| Unit test business rule | Fake/Mockito, không cần Redis |
| Kiểm Redis SET/TTL/Hash thật | Redis Testcontainers |
| Nhiều CI workers dùng Redis test chung | Namespace per invocation và cleanup theo owner |
| Fault injection, `FLUSHDB`, config global | Redis disposable riêng |
| Redis Cluster multi-key/slot routing | Cluster-compatible test environment |
| Rate limiter theo IP dùng chung | Tách identity hoặc test contention có chủ đích |

## 5. TTL là phương án thu hồi dự phòng

Ví dụ:

```redis
SET it:checkout:<invocation>:cart:customer-1 "qty=2" EX 600
TTL it:checkout:<invocation>:cart:customer-1
```

Với Spring Data Redis:

```java
template.opsForValue().set(
    key,
    "qty=2",
    Duration.ofMinutes(10)
);
```

TTL hữu ích khi JVM bị kill và `@AfterEach` không chạy. Nhưng nó không thay thế cleanup:

- Key vẫn tồn tại trước khi hết hạn, nên nếu tên trùng vẫn gây collision.
- TTL không cam kết xóa đúng lúc test kết thúc.
- Redis kiểm expiry khi truy cập và qua cơ chế dọn chủ động; memory usage vật lý không nhất thiết giảm tức thì.
- Một số operation có thể giữ/đổi/xóa TTL; phải kiểm workflow thực.
- Lock, idempotency, rate limiter và cache có TTL **nghiệp vụ** khác nhau, không thể lấy một giá trị chung tùy ý.

Ví dụ xác minh có expiry mà không đòi chính xác từng giây:

```java
Long ttl = template.getExpire(key, TimeUnit.SECONDS);

assertThat(ttl).isNotNull();
assertThat(ttl).isGreaterThan(0L);
```

`TTL` trả `-2` khi key không tồn tại và `-1` khi key tồn tại nhưng không có expiry. Không assert `ttl == 600` sau khi đã có network latency và thời gian trôi.

Nếu cần test key hết hạn, dùng polling hữu hạn như Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(5))
    .untilAsserted(() ->
        assertThat(template.hasKey(key)).isFalse()
    );
```

Đoạn này đòi key đã được đặt **TTL ngắn dành riêng cho test** và thư viện Awaitility. Không dùng `Thread.sleep` cứng để chờ những sự kiện bất đồng bộ.

## 6. Cleanup bằng danh sách key đã tạo

Khi test biết chính xác key nào do nó tạo, nên đăng ký ownership trước khi ghi.

```java
final class RedisKeyFixture {
    private final StringRedisTemplate redis;

    private final String prefix =
        "it:checkout:" + UUID.randomUUID() + ":";

    private final Set<String> ownedKeys = new LinkedHashSet<>();

    RedisKeyFixture(StringRedisTemplate redis) {
        this.redis = redis;
    }

    String put(String logicalName, String value, Duration ttl) {
        String key = prefix + logicalName;
        ownedKeys.add(key);

        redis.opsForValue().set(key, value, ttl);
        return key;
    }

    void cleanup() {
        if (!ownedKeys.isEmpty()) {
            redis.delete(ownedKeys);
        }
    }
}
```

Cần các imports `StringRedisTemplate`, `UUID`, `LinkedHashSet`, `Set`, `Duration`. `RedisTemplate.delete(Collection<K>)` chỉ xóa những key đã ghi nhận, không quét toàn Redis.

**Ưu điểm:** danh sách xóa rõ ràng, có thể kiểm audit, không dùng wildcard. **Giới hạn:** không tự biết key do service, cache manager hoặc background consumer sinh ra; nếu process chết cứng, cleanup Java không chạy. Đối với key không do helper tạo, phải có cách thu thập ownership hoặc dùng prefix scan được kiểm soát.

Trước khi xóa key đến từ nguồn bên ngoài helper, kiểm lại:

```java
if (!key.startsWith(prefix)) {
    throw new IllegalArgumentException(
        "Refusing to delete a key outside this test"
    );
}
```

Không tin một adapter có thể trả về tên Redis key bất kỳ rồi xóa nó mà không kiểm chứng.

## 7. `@AfterEach` không phải lá chắn cho mọi lỗi

JUnit Jupiter thường gọi `@AfterEach` sau test method theo lifecycle thông thường, kể cả khi assertion fail. Nhưng nó không bảo đảm chạy khi tiến trình bị kill, máy mất điện, CI job bị hủy cưỡng bức hoặc code tạo background writer không kết thúc.

Vì vậy cần kết hợp:

1. Đăng ký key ownership trước mỗi write.
2. Chờ các async operations thuộc invocation hoàn tất.
3. Dọn đúng registry/prefix trong `@AfterEach`.
4. Có TTL hoặc container teardown cho trường hợp cleanup không chạy.
5. Ghi rõ lỗi cleanup, tránh để exception cleanup che exception gốc.
6. Không dùng Redis key count toàn instance làm bằng chứng test đã dọn sạch.

## 8. `SCAN` theo prefix khi application sinh nhiều key

Spring Cache, rate limiter hoặc consumer có thể tạo key trong ứng dụng khiến fixture không thể ghi nhận từng key. Khi **tất cả** key của một invocation có prefix riêng, có thể quét rồi xóa theo prefix.

- `KEYS pattern` có thể block Redis server đáng kể khi keyspace lớn; không dùng làm cleanup mặc định trên instance shared.
- `SCAN` duyệt tăng dần bằng cursor, giảm thời gian chặn cho một lệnh nhưng không tạo snapshot nguyên tử.
- `SCAN MATCH prefix*` dùng glob pattern; prefix phải an toàn, không chứa wildcard từ input tùy ý.
- Kết quả `SCAN` có thể lặp key; khi keyspace thay đổi trong lúc quét, không nên suy ra tập kết quả là snapshot đầy đủ.
- `UNLINK` loại key khỏi keyspace và giải phóng memory bất đồng bộ ở Redis; `DEL` phù hợp cho ít key nhỏ.

```redis
SCAN 0 MATCH it:checkout:<invocation-id>:* COUNT 200
UNLINK it:checkout:<invocation-id>:cart:customer-1
```

`SCAN` trả cursor mới và key list; phải tiếp tục cho đến khi cursor trả 0. `COUNT` chỉ là gợi ý, không bảo đảm số key/trang.

### 8.1. Helper Spring Data Redis

```java
import java.nio.charset.StandardCharsets;
import java.util.ArrayList;
import java.util.List;

import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.RedisCallback;

final class RedisNamespaceCleanup {

    private final StringRedisTemplate redis;

    RedisNamespaceCleanup(StringRedisTemplate redis) {
        this.redis = redis;
    }

    void unlinkNamespace(String prefix) {
        if (!prefix.matches("it:checkout:[a-f0-9-]{36}:")) {
            throw new IllegalArgumentException(
                "Unsafe namespace for cleanup"
            );
        }

        redis.execute((RedisCallback<Void>) connection -> {
            ScanOptions options = ScanOptions.scanOptions()
                .match(prefix + "*")
                .count(200)
                .build();

            List<byte[]> batch = new ArrayList<>(100);

            try (Cursor<byte[]> cursor = connection.scan(options)) {
                while (cursor.hasNext()) {
                    byte[] raw = cursor.next();
                    String key = new String(
                        raw, StandardCharsets.UTF_8
                    );

                    if (!key.startsWith(prefix)) {
                        continue;
                    }

                    batch.add(raw);
                    if (batch.size() >= 100) {
                        connection.unlink(
                            batch.toArray(new byte[0][])
                        );
                        batch.clear();
                    }
                }
            }

            if (!batch.isEmpty()) {
                connection.unlink(batch.toArray(new byte[0][]));
            }
            return null;
        });
    }
}
```

Helper **chỉ** chấp nhận `it:checkout:<UUID>:`, giả định keys UTF-8 và Redis/Spring Data Redis hỗ trợ `SCAN` và `UNLINK`. Nếu Redis Cluster có nhiều nodes, phạm vi scan phụ thuộc driver/node; không mặc định một cursor trên một node thấy toàn cluster.

### 8.2. `SCAN` không giải quyết writer đang chạy

```mermaid
sequenceDiagram
    participant T as JUnit cleanup
    participant R as Redis
    participant W as Async consumer
    T->>R: SCAN + UNLINK key hiện có
    W->>R: SET key mới cùng namespace
    T-->>T: Cleanup kết thúc
    Note over R: Key mới vẫn tồn tại
```

Thứ tự nên là: đợi/dừng producer và consumer thuộc invocation, xác minh side effect cuối, cleanup registry/prefix, rồi kiểm lại state trong phạm vi cần thiết. TTL/container teardown là lớp bảo vệ cuối khi job chết.

## 9. Vì sao không dùng `FLUSHDB` hoặc `FLUSHALL`?

`FLUSHDB` xóa toàn bộ key trong logical DB hiện tại; `FLUSHALL` xóa key trên các logical DB của Redis instance theo semantics tương ứng. Nếu Redis được nhiều worker dùng chung, hai lệnh này có thể phá data của các worker khác hoặc môi trường ngoài test.

```java
// KHÔNG chạy trên Redis dùng chung:
// connection.flushDb();
// connection.flushAll();
```

Ngay cả khi có prefix riêng, `FLUSHDB` vẫn xóa **mọi prefix**. Chỉ cân nhắc các lệnh destructive trên instance/container được cấp riêng, xác minh endpoint và ownership, không có worker khác. Khi container disposable riêng, hủy container cuối bài thường đơn giản hơn.

## 10. JUnit + Spring TestContext + Redis Testcontainers

Để kiểm Redis thật, dùng `GenericContainer` với image Redis. Ví dụ hướng tới Spring Boot 3.x, JUnit Jupiter, Spring Data Redis và Testcontainers API tương thích.

### 10.1. Dependencies minh họa

```kotlin
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-data-redis")

    testImplementation("org.springframework.boot:spring-boot-starter-test")
    testImplementation("org.testcontainers:junit-jupiter")
    testImplementation("org.testcontainers:testcontainers")
}

tasks.withType<Test>().configureEach {
    useJUnitPlatform()
}
```

Tọa độ minh họa theo Testcontainers Java 1.x; ở major version mới có thể khác, cần chọn dependency tương thích. Runner CI cần Docker/container runtime đủ quyền. Image Redis nên được pin version phù hợp.

### 10.2. Test với namespace riêng cho từng method

```java
import static org.assertj.core.api.Assertions.assertThat;

import java.time.Duration;
import java.util.LinkedHashSet;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.TimeUnit;

import org.junit.jupiter.api.*;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.SpringBootConfiguration;
import org.springframework.boot.autoconfigure.EnableAutoConfiguration;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

@Testcontainers
@SpringBootTest(
    classes = RedisIsolationIT.TestApplication.class,
    webEnvironment = SpringBootTest.WebEnvironment.NONE
)
class RedisIsolationIT {

    private static final int REDIS_PORT = 6379;

    @Container
    static final GenericContainer<?> redis =
        new GenericContainer<>(
            DockerImageName.parse("redis:7.4-alpine")
        ).withExposedPorts(REDIS_PORT);

    @DynamicPropertySource
    static void connection(DynamicPropertyRegistry properties) {
        properties.add("spring.data.redis.host", redis::getHost);
        properties.add(
            "spring.data.redis.port",
            () -> redis.getMappedPort(REDIS_PORT)
        );
    }

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApplication {}

    @Autowired
    StringRedisTemplate template;

    private String prefix;
    private final Set<String> ownedKeys = new LinkedHashSet<>();

    @BeforeEach
    void setup() {
        prefix = "it:checkout:" + UUID.randomUUID() + ":";
    }

    @AfterEach
    void cleanup() {
        if (!ownedKeys.isEmpty()) {
            template.delete(ownedKeys);
        }
    }

    String owned(String logicalName) {
        String key = prefix + logicalName;
        ownedKeys.add(key);
        return key;
    }

    @Test
    void valueIsStoredWithTtl() {
        String key = owned("cart:customer-1");
        template.opsForValue().set(
            key, "qty=2", Duration.ofMinutes(5)
        );

        assertThat(template.opsForValue().get(key))
            .isEqualTo("qty=2");

        Long ttl = template.getExpire(key, TimeUnit.SECONDS);
        assertThat(ttl).isNotNull().isPositive();
    }

    @Test
    void deletingAnOwnedKeyLeavesAnotherKeyIntact() {
        String a = owned("owner-a:price:sku-001");
        String b = owned("owner-b:price:sku-001");

        template.opsForValue().set(a, "90000");
        template.opsForValue().set(b, "120000");

        template.delete(a);

        assertThat(template.opsForValue().get(a)).isNull();
        assertThat(template.opsForValue().get(b))
            .isEqualTo("120000");
    }
}
```

Khung trên kiểm Redis SET/GET/TTL/DEL qua container thật, với mapped port động và per-method namespace. Nó chưa chứng minh `@Cacheable` thật sự dùng Redis, hay background consumer không tạo key sau cleanup. Khi class dùng `@TestInstance(PER_CLASS)` đồng thời, không được chia sẻ fields `prefix` và `ownedKeys` không có đồng bộ; JUnit mặc định thường tạo instance per-method.

### 10.3. Container lifecycle so với Spring context cache

`@Container static` do Testcontainers JUnit extension quản lý thường sống trong một test class, còn Spring TestContext có thể cache `ApplicationContext` qua nhiều classes. Nếu context cached giữ RedisConnectionFactory tới mapped port của container đã dừng, lớp sau có thể nhận `Connection refused`.

```mermaid
sequenceDiagram
    participant A as Test Class A
    participant R as Redis container
    participant C as Spring context cache
    participant B as Test Class B
    A->>R: Start Redis port P1
    A->>C: Tạo connection factory dùng P1
    A->>R: Test class xong, container dừng
    B->>C: Reuse context
    B-->>B: Kết nối port P1 bị từ chối
```

Chọn container sống đủ lâu cho cached context, hoặc không dùng lại context đã trỏ tới container dừng. `@DirtiesContext` không cleanup key và có chi phí startup; không lạm dụng để chữa mọi lỗi lifecycle.

## 11. Spring Cache: logical key và physical Redis key khác nhau

Với Spring Cache abstraction, annotation định nghĩa **cache name** và **logical key**; RedisCacheManager còn có prefix và serializer quyết định key vật lý.

```java
@Service
class PriceService {

    private final PriceRepository repository;

    PriceService(PriceRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "prices",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public BigDecimal priceFor(String tenantId, String sku) {
        return repository.loadPrice(tenantId, sku);
    }
}
```

`#p0` và `#p1` là arguments, không phụ thuộc compiler parameter-name metadata. Với prefix mặc định thường gặp của RedisCacheManager:

```text
Cache name: prices
Logical key: tenant-42:sku-001
Physical Redis key: prices::tenant-42:sku-001
```

Nếu test gọi `DEL tenant-42:sku-001`, nó có thể **không xóa** entry thực, vì entry có prefix `prices::`.

| Thành phần | Ví dụ | Kiểm ở đâu |
|---|---|---|
| Cache name | `prices` | Annotation/configuration |
| Logical cache key | `tenant-42:sku-001` | SpEL hoặc `KeyGenerator` |
| Prefix | `checkout:it:prices::` | `RedisCacheConfiguration` |
| Physical Redis key | `checkout:it:prices::tenant-42:sku-001` | Redis key schema |
| Value bytes | JSON/JDK serialized object | Redis value serializer |

`StringRedisTemplate` hữu ích để inspect keys UTF-8 nhưng không có nghĩa mọi cache **value** được serialize thành plain string; Spring Cache có thể dùng JDK/JSON serializer khác.

### 11.1. Thiếu tenant trong key là lỗi nghiêm trọng

Nếu service gọi `priceFor(tenantId, sku)` nhưng key chỉ là `sku`, tenant B có thể nhận giá của tenant A. Test nên tạo hai tenant với cùng SKU và giá khác nhau, gọi bean qua Spring proxy rồi assert đúng hai kết quả.

```java
@Test
void cacheKeysSeparateTenants() {
    String tenantA = prefix + "tenant-A";
    String tenantB = prefix + "tenant-B";
    String sku = "book-01";

    when(repository.loadPrice(tenantA, sku))
        .thenReturn(new BigDecimal("90.00"));
    when(repository.loadPrice(tenantB, sku))
        .thenReturn(new BigDecimal("120.00"));

    assertThat(priceService.priceFor(tenantA, sku))
        .isEqualByComparingTo("90.00");
    assertThat(priceService.priceFor(tenantA, sku))
        .isEqualByComparingTo("90.00");
    assertThat(priceService.priceFor(tenantB, sku))
        .isEqualByComparingTo("120.00");

    verify(repository, times(1))
        .loadPrice(tenantA, sku);
    verify(repository, times(1))
        .loadPrice(tenantB, sku);
}
```

Ví dụ giả định repository Mockito được inject phù hợp, `PriceService` là Spring bean có caching được bật, CacheManager trỏ Redis thật và test cleanup đúng physical keys. Nếu dùng `ConcurrentMapCacheManager`, bài test chỉ kiểm in-memory cache. Nếu gọi method qua `this.priceFor(...)` cùng instance, proxy-based caching có thể không intercept; phải gọi bean qua Spring-managed proxy.

### 11.2. Prefix của CacheManager theo application/environment

Có thể cấu hình rõ:

```java
@Bean
RedisCacheManager cacheManager(
        RedisConnectionFactory factory) {

    String applicationPrefix = "checkout:it:";

    RedisCacheConfiguration config =
        RedisCacheConfiguration.defaultCacheConfig()
            .computePrefixWith(
                cacheName -> applicationPrefix + cacheName + "::"
            )
            .entryTtl(Duration.ofMinutes(10))
            .disableCachingNullValues();

    return RedisCacheManager.builder(factory)
        .cacheDefaults(config)
        .build();
}
```

Đây là khung cho Spring Data Redis version hỗ trợ API tương ứng. Trong ứng dụng thực, prefix nên được cấp từ cấu hình environment và cache schema version, không hardcode `it` trong production.

**Không đổi một singleton CacheManager prefix sau mỗi test method** nếu context được chia sẻ song song. Per-invocation isolation nên đến từ business key/tenant fixture đã được scope, hoặc context/container riêng; không mutate global configuration giữa các test concurrent.

### 11.3. Không phải test nào cũng cần ngăn va chạm bằng cách đổi production key semantics

Nếu production intentionally caches `prices::sku-001` globally, thêm invocation token vào cache key để mỗi test có key riêng sẽ làm test **không còn kiểm** global cache collision behavior. Có thể:

- Dùng Redis container riêng để giữ exact production key schema.
- Giữ per-test namespace ở **test configuration prefix** với context tách biệt.
- Tách một số test thật kiểm global cross-request behavior trong container riêng.
- Giữ các test độc lập chạy parallel trên namespace khác.

Thiết kế test phải giữ nguyên rủi ro nghiệp vụ cần phát hiện, không loại bỏ race chỉ để suite xanh.

## 12. Cache hit/miss, eviction và TTL cần nhiều assertion

| Mục tiêu | Cách quan sát |
|---|---|
| Cache miss lần đầu | Repository/source of truth được gọi |
| Cache hit lần tiếp | Repository không bị gọi thêm và trả đúng value |
| Cache scope | Tenant/ID khác trả value tương ứng |
| Eviction | Physical key bị xóa hoặc giá mới được ghi theo policy |
| TTL | Key có expiry đúng phạm vi và sau đó miss |
| Serialization | DTO vẫn đọc được khi app/context khác truy cập |
| Redis down | Fallback/error path theo contract |
| Cache stampede | Đồng thời nhiều callers không phá invariant/độ tải dự kiến |

Chỉ kiểm `assertThat(cache.get(...)).isNotNull()` chưa chứng minh service dùng cache thật; một local in-memory cache hoặc stub cũng có thể pass. Hãy xác định RedisConnectionFactory, keyspace và call count khi bài test nhắm vào Redis.

Khi cache lưu mutable object, dùng cùng reference trong Mockito có thể tạo “cache hit giả”. Kiểm round-trip serialization/deserialize khi đó là mục tiêu, và không phụ thuộc Java reference identity nếu cached value đã được serialize.

## 13. Cache invalidation phải được kiểm qua transaction boundary

Redis không tự nằm trong database transaction PostgreSQL do `@Transactional` trên service tạo. Xóa cache **trước DB commit** có thể sinh race:

```mermaid
sequenceDiagram
    participant A as Writer transaction
    participant DB as PostgreSQL
    participant R as Redis
    participant B as Reader
    A->>DB: UPDATE price=120000, chưa commit
    A->>R: DEL price key trước commit
    B->>R: GET = miss
    B->>DB: SELECT giá cũ 90000
    B->>R: SET cache=90000
    A->>DB: COMMIT giá mới
    Note over R: Cache vẫn có giá cũ
```

Một test chỉ kiểm Redis key bị xóa ngay sau `@CacheEvict` mà không kiểm committed DB state sẽ bỏ sót inconsistency.

Các giải pháp cần đánh giá theo consistency contract:

- Invalidate sau transaction commit thành công qua transaction synchronization/`@TransactionalEventListener(AFTER_COMMIT)`.
- Dùng transactional outbox để publish invalidation và retry/idempotency.
- Versioned cache keys hoặc compare-version để chống event cập nhật đến sai thứ tự.
- TTL để giới hạn stale window nếu nghiệp vụ chấp nhận, **không bảo đảm consistency ngay lập tức**.
- Quan sát lỗi invalidate và có recovery plan.

### 13.1. Test transaction rollback có thể che lỗi

```java
@Test
@Transactional
void updatesPriceAndInvalidatesCache() {
    // Nếu Spring test transaction rollback mặc định,
    // AFTER_COMMIT listener không chạy.
}
```

Để kiểm invalidation **sau commit**, cần:

1. Không để một test-managed transaction bao ngoài làm mất commit của service.
2. Gọi service qua Spring bean/proxy với transaction boundary đúng.
3. Chờ transaction hoàn tất và event async được xử lý nếu có.
4. Đọc committed row từ transaction mới ở PostgreSQL.
5. Đọc Redis/cache bằng client thật để kiểm stale entry không còn theo contract.
6. Dọn cả database fixture lẫn Redis keys sở hữu.

`@DirtiesContext` không xóa Redis entry hoặc rollback transaction đã commit.

## 14. Thử race trong một invocation, không che bằng namespace

Để kiểm tồn kho SKU cuối cùng khi hai request cùng đến, **hai actors** phải dùng chung logical key trong cùng invocation:

```text
Test invocation: it:checkout:<UUID>:
  Actor A reserve(sku-001, request-A)
  Actor B reserve(sku-001, request-B)

Redis lock: it:checkout:<UUID>:lock:sku-001
PostgreSQL stock row: tenant/test scope + sku-001
```

Nếu mỗi actor có một invocation khác nhau, hai request không còn tranh chấp và test xanh giả.

### 14.1. Khung test đồng thời có điều phối

- Seed một stock row và commit.
- Tạo hai client hoặc hai transaction/threads độc lập.
- Dùng `CountDownLatch`, barrier hoặc hook test để đưa hai actors tới điểm tranh chấp.
- Phát lệnh đồng thời, đợi kết quả với timeout hữu hạn.
- Query committed state trong PostgreSQL và state Redis sau xử lý.
- Assert không oversell, không double booking và không giữ lock không cần thiết.
- Ngừng worker/consumer, cleanup theo ownership.

Không dùng `Thread.sleep(100)` để “hy vọng” xảy ra race. Testcontainers cung cấp Redis/DB thật nhưng không tự tạo lịch tranh chấp; người viết test phải thiết kế điều phối.

## 15. Distributed lock: key, owner token và TTL

Một distributed lock thường có key đại diện tài nguyên:

```text
lock:checkout:tenant-42:sku-001
```

Hai scenario độc lập không nên share key đó; hai actors tranh chấp cùng tài nguyên trong một scenario phải share.

### 15.1. Acquire lock bằng `SET NX` có TTL

```java
String lockKey = prefix + "lock:sku-001";
String ownerToken = UUID.randomUUID().toString();

Boolean acquired = template.opsForValue().setIfAbsent(
    lockKey,
    ownerToken,
    Duration.ofSeconds(20)
);

assertThat(acquired).isTrue();
```

TTL giúp ngăn khóa kẹt vĩnh viễn khi owner chết. Nhưng nếu owner làm việc lâu hơn TTL, lock có thể hết hạn và owner khác giành quyền trước khi chủ cũ hoàn tất.

### 15.2. Không release lock bằng `DEL` vô điều kiện

Nếu owner A giữ lock, TTL hết, owner B tạo lock mới cùng key, A gọi `DEL lockKey` sẽ xóa khóa của B. Cần so token trước khi xóa bằng thao tác nguyên tử, ví dụ Lua:

```lua
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Spring Data Redis:

```java
DefaultRedisScript<Long> release = new DefaultRedisScript<>();
release.setScriptText("""
    if redis.call('GET', KEYS[1]) == ARGV[1] then
        return redis.call('DEL', KEYS[1])
    end
    return 0
    """);
release.setResultType(Long.class);

Long deleted = template.execute(
    release,
    Collections.singletonList(lockKey),
    ownerToken
);
```

Đoạn này cần imports `DefaultRedisScript`, `Collections` và template có serializer phù hợp. Token giúp tránh xóa lock của owner khác; nó **không** giải quyết mọi vấn đề khi lock TTL hết giữa một critical section. Với tính đúng nghiêm ngặt, cần đánh giá fencing token/sequence và sự bảo vệ tại resource cuối (ví dụ PostgreSQL).

Cleanup namespace sau test chỉ nên xóa lock khi chắc chắn các actors trong invocation đã dừng. Không dùng wildcard cleanup để xóa một lock key chung mà worker khác có thể đang giữ.

## 16. Redis Streams, consumer groups và Pub/Sub

Stream key chứa entries và metadata liên quan consumer groups/pending messages. Nếu test A và B share stream/group, consumer có thể đọc event của test khác.

```text
it:checkout:<invocation-A>:stream:orders
it:checkout:<invocation-B>:stream:orders
```

Nếu test cố ý kiểm hai consumers cạnh tranh trong một group, hãy dùng **cùng stream/group trong một invocation**, với consumer names riêng.

Trình tự lifecycle phù hợp:

1. Tạo stream/group có ownership rõ.
2. Khởi động consumer và chờ nó ready.
3. Publish event có `eventId`/`correlationId` riêng.
4. Chờ side effect cuối trong DB/Redis bằng polling có timeout.
5. Bảo đảm consumer đã ack/stop hoặc hủy subscription.
6. Dọn stream/group nếu thuộc ownership và không còn consumer hoạt động.
7. Cleanup downstream state theo event ID.

Redis Pub/Sub không giữ message cho subscriber chưa sẵn sàng như stream; nếu publish trước subscribe thì message có thể bị mất. Namespace channel chỉ ngăn cross-test contamination, không thay thế readiness coordination.

### 16.1. Nếu consumer ghi lại key sau cleanup?

Test vừa xóa `reservation:<id>` nhưng consumer retry xong lại `SET` key đó. Đây không phải lỗi `DEL`; test đã dọn state **trước khi mọi writer kết thúc**. Đừng thêm scan loop vô hạn. Hãy chờ trạng thái cuối, dừng/release consumers hoặc chuyển sang container riêng khi lifecycle không thể điều khiển.

## 17. Rate limiting và idempotency: scope theo identity đúng contract

### Rate limiter

Nếu key chỉ dựa vào client IP và bốn CI workers cùng NAT IP, tất cả có thể cùng tăng counter, gây HTTP 429 bất ngờ. Khi đang kiểm API bình thường, dùng authenticated identity/tenant/test scope được contract hỗ trợ hoặc environment tách biệt. Khi cố ý kiểm limit **theo cùng IP**, cho actors dùng một bucket trong cùng scenario.

### Idempotency

```text
Idempotency-Key: idem-<invocation-id>
```

- Một logical request retry nhiều lần phải **giữ nguyên** idempotency key.
- Hai logical requests độc lập phải dùng key khác.
- Mỗi test invocation/worker phải có namespace khác.
- TTL của idempotency key là phần behavior cần kiểm, không tự đổi tùy ý.
- Nếu Redis write fail sau DB commit, cần kiểm chính sách retry/reconciliation.

Sinh UUID mới trên **mỗi retry** làm test không còn kiểm idempotency thực.

## 18. Redis TTL và thời gian ảo của Reactor/JUnit

Redis đo TTL bằng thời gian của Redis server. `VirtualTimeScheduler` của Reactor hoặc fake `Clock` trong Java **không tăng tốc** Redis expiration thật.

Phân tầng:

| Loại test | Cách dùng thời gian |
|---|---|
| Unit TTL policy | Fake clock/injected time khi thích hợp |
| Redis key expiration | TTL ngắn có kiểm soát + bounded polling |
| Reactor retry/backoff | StepVerifier virtual time khi không có I/O thật |
| Redis lock contention | TTL, owner token, đồng bộ hai actors |
| Kafka/Redis Stream consumer | Đợi state cuối với timeout; không sleep cố định |
| Performance/latency | Đo trên môi trường tài nguyên xác định, không assert mốc millisecond tùy tiện |

Không để một test chờ vô hạn khi Redis hoặc consumer không trả kết quả. Timeout phải đủ cho CI nhưng vẫn giúp phát hiện lỗi thật.

## 19. PostgreSQL rollback không rollback Redis

`@Transactional` trong Spring Data JPA quản lý database transaction theo cấu hình; Redis command độc lập đã chạy không tự rollback chỉ vì PostgreSQL transaction rollback.

```text
BEGIN PostgreSQL
    INSERT order
    UPDATE inventory
    SET Redis cache key
ROLLBACK PostgreSQL

Redis key có thể vẫn tồn tại.
```

Các assertion cần tách:

| Ranh giới | Điều phải kiểm |
|---|---|
| PostgreSQL | Không có row committed sau rollback |
| Redis | Không có stale state hoặc có compensation đúng policy |
| Outbox | Không có event record committed trái contract |
| Broker/consumer | Không có side effect trái contract |
| Lock | Owner không giữ lock quá lifecycle cho phép |

Redis pipeline không tự tạo transaction rollback như PostgreSQL; `MULTI/EXEC`, Lua và các lệnh atomic có semantics riêng. Không suy rằng mọi mutation được hoàn tác tự động nếu một command/script gặp lỗi sau khi đã thay đổi state.

## 20. Thiết kế parallel CI theo ownership, không theo số worker

Một quy ước có thể dùng:

```text
Application: checkout
Environment: it
Run ID: CI pipeline run
Worker ID: shard/container worker
Invocation ID: UUID mới cho mỗi test invocation

Prefix:
it:checkout:<safe-run>:<safe-worker>:<UUID>:
```

Nếu dùng run/worker ID bên ngoài, cần validate hoặc encode thành ký tự an toàn trước khi tạo Redis glob patterns. Với code ví dụ cleanup ở mục 8, hãy dùng **prefix đúng cấu trúc UUID** mà helper chấp nhận; một helper viết cho `it:checkout:<UUID>:` không được sử dụng trực tiếp với prefix dài hơn mà không cập nhật validation.

### 20.1. Ma trận quyền cleanup

| Chủ sở hữu | Được xóa | Không được xóa |
|---|---|---|
| Test invocation | Key đã tạo hoặc có prefix invocation | Key của invocation khác |
| Test class | State trong Redis/container riêng được cấp cho class | Shared Redis ngoài class |
| CI worker | Namespace/instance mà worker được cấp và có bằng chứng ownership | Namespace của worker khác |
| CI job teardown | Resource riêng do job cấp phát | Redis service dùng chung với job còn chạy |
| Operator quản trị | Resource theo runbook đã duyệt | Không xóa toàn hệ thống chỉ vì test fail |

Đừng chạy một cleanup job xóa `it:*` trong khi nhiều pipeline runs có thể chồng nhau. Nếu cần dọn rác mồ côi, dùng TTL, owner leases hoặc cơ chế xác định run không còn hoạt động, giới hạn scope và lưu audit log.

### 20.2. Khi nào serialize thay vì parallel?

Các test chỉ cần Redis reads/writes có namespace riêng có thể chạy song song nếu hạ tầng đủ capacity. Một số test cần chạy tuần tự hoặc container riêng:

- Thay Redis config/ACL hoặc bật/tắt persistence.
- Fault injection, restart/kill Redis, network chaos.
- Các test gọi `FLUSHDB`/`FLUSHALL` trên disposable instance.
- Các test cần một logical global rate-limit/lock state thật.
- Benchmark latency/throughput yêu cầu tài nguyên ổn định.
- Một tác vụ thay global Java singleton hoặc test infrastructure shared state.

Tắt toàn bộ parallel chỉ vì vài test phá hoại global state thường làm CI chậm mà không giải quyết key ownership.

## 21. Ma trận kiểm thử Redis integration

| ID | Scenario | Assertion quan trọng |
|---|---|---|
| R01 | Hai invocations cùng customer ID | Physical keys khác nhau |
| R02 | Cleanup invocation A | A mất key, B vẫn đọc được key |
| R03 | Redis String TTL | TTL dương và expiry đúng policy |
| R04 | Hash cart hai invocations | Field và key không nhiễu |
| R05 | Spring Cache miss/hit | Repository được gọi đúng số lần |
| R06 | Hai tenants cùng SKU | Không trả nhầm giá cross-tenant |
| R07 | Price update + eviction | Key đúng bị xóa/refresh sau commit |
| R08 | Rollback DB transaction | Không có cache state trái contract |
| R09 | Redis down | Fallback hoặc error đúng chính sách |
| R10 | Lock owner A/B | A không release lock của B |
| R11 | Lock TTL hết trong khi owner còn chạy | Có cơ chế chống stale owner phù hợp |
| R12 | Hai actors tranh chấp cùng SKU | Invariant tồn kho không bị phá |
| R13 | Rate limit trên IP chung | Không nhiễu giữa tests bình thường |
| R14 | Retry cùng idempotency key | Không tạo hai logical orders |
| R15 | Redis Streams dùng group | Không nhận event worker khác |
| R16 | Pub/Sub subscribe trước publish | Event nhận đúng correlation ID |
| R17 | Consumer async + cleanup | Không có key được ghi lại sau dọn |
| R18 | JUnit assertion fail giữa chừng | Cleanup sở hữu vẫn được gọi theo lifecycle |
| R19 | CI hard kill | TTL/container teardown hạn chế rác |
| R20 | Spring context reuse | Không trỏ tới Redis container đã dừng |
| R21 | Test 4 worker song song | Không phụ thuộc thứ tự chạy |
| R22 | Cache serializer/key schema | Bytes/physical key đúng contract |
| R23 | Redis Cluster multi-key behavior | Same-slot/transaction constraints phù hợp |
| R24 | Pub/Sub/Stream duplicate | Idempotency và count cuối đúng |

Không cần dựng PostgreSQL và broker cho mọi case Redis thuần. Chỉ thêm hạ tầng thật khi test đang xác minh một ranh giới liên quan.

## 22. Chẩn đoán lỗi chỉ xuất hiện khi chạy cả suite

| Triệu chứng | Nguyên nhân có thể | Kiểm tra |
|---|---|---|
| Chạy riêng xanh, song song sai value | Trùng key/tenant/ID | Log prefix và namespace owner |
| Key biến mất giữa test | Worker khác gọi `DEL`/`FLUSHDB` | Kiểm cleanup paths |
| Test mới đọc cache cũ | Key cố định/CacheManager reused | Kiểm Redis physical key, TTL |
| `Connection refused` khi chuyển test class | Container dừng, context vẫn cached | Vòng đời RedisConnectionFactory |
| TTL không như kỳ vọng | Write path làm thay đổi expiry | Kiểm `TTL` sau từng operation |
| Response 429 bất ngờ | Các workers share bucket rate limit | Kiểm identity/IP/tenant key |
| Redis còn key sau `@AfterEach` | Consumer vẫn ghi hoặc fixture thiếu registry | Kiểm async lifecycle, `SCAN` đúng prefix |
| `SCAN` không xóa hết | Cursor chưa duyệt hết hoặc key mới xuất hiện | Ngừng producers, quét/verify lại |
| Cache không được dùng | `@EnableCaching` thiếu hoặc gọi self-invocation | Kiểm Spring proxy và CacheManager |
| A release làm B mất lock | `DEL` không so token | Compare-and-delete, kiểm owner |
| Broker consumer thấy event test khác | Stream/channel/group dùng chung | Namespace và correlation IDs |
| Redis test rất chậm | Shared instance thiếu CPU/memory | Metrics/connection pool/timeout |
| DB rollback nhưng Redis giữ key | Redis không ở DB transaction | Kiểm deferred invalidation/compensation |

### 22.1. Thu bằng chứng mà không lộ dữ liệu nhạy cảm

Nên ghi run/worker/invocation ID, loại key, TTL policy, connection endpoint thuộc **test infrastructure**, thông tin context/container lifetime, lỗi cleanup và correlation ID. Tránh in raw session token, giá trị cache chứa PII, mật khẩu Redis hoặc full request body nhạy cảm.

Một số lệnh điều tra trên **Redis test**:

```redis
TYPE it:checkout:<invocation>:cart:customer-1
TTL it:checkout:<invocation>:cart:customer-1
SCAN 0 MATCH it:checkout:<invocation>:* COUNT 100
```

Không dùng những câu lệnh này như lý do để đọc/xóa dữ liệu của một Redis environment không thuộc quyền sở hữu.

## 23. Bài thực hành: sửa suite Redis flaky

**Bối cảnh:** Checkout có Spring Cache `prices`, Redis Hash cart, idempotency key của POST order, distributed lock theo tenant/SKU, và consumer ghi trạng thái reservation. CI có bốn workers chia sẻ Redis test instance. Một số bài test cũ dùng `@AfterEach flushDb()`.

### 23.1. Thiết kế namespace

```text
it:checkout:<invocation>:price:<tenant>:<sku>
it:checkout:<invocation>:cart:<customer>
it:checkout:<invocation>:idem:<request-id>
it:checkout:<invocation>:lock:<tenant>:<sku>
it:checkout:<invocation>:reservation:<order-id>
it:checkout:<invocation>:stream:orders
```

Nếu dùng Spring CacheManager, kiểm physical key prefix thêm cache name/serializer; không chỉ thay một string trong test fixture.

### 23.2. Chia bài test

**Nhóm A — Redis operations:** dùng GenericContainer Redis, StringRedisTemplate, TTL, String/Hash, cleanup ownership. Không cần PostgreSQL.

**Nhóm B — Cache/business:** dùng Spring context có RedisCacheManager thật; kiểm hit/miss, tenant isolation và eviction; thêm PostgreSQL khi kiểm nhất quán sau commit.

**Nhóm C — Parallel/async:** hai actors tranh chấp cùng lock trong một invocation, hai invocations độc lập không tranh chấp; consumer hoàn tất trước cleanup; test destructive dùng container riêng.

### 23.3. Given–When–Then

```text
Given:
  Invocation A có prefix it:checkout:<UUID-A>:
  Invocation B có prefix it:checkout:<UUID-B>:
  Cả hai dùng cùng logical SKU, nhưng là hai tests độc lập.

When:
  A ghi key A:price:sku-001 = 90000 với TTL.
  B ghi key B:price:sku-001 = 120000 với TTL.
  A và B đọc giá trị của mình.
  A chỉ cleanup những key thuộc namespace A.

Then:
  A đọc đúng 90000 trước cleanup.
  B đọc đúng 120000 cả trước và sau cleanup A.
  Không còn key A khi không có writer A đang chạy.
  Những key B vẫn tồn tại cho đến khi B tự cleanup.
```

### 23.4. Câu hỏi tự đánh giá

1. Vì sao UUID trong Java fixture chưa đủ nếu `@Cacheable` vẫn tạo key cố định?
2. Vì sao `FLUSHDB` xóa dữ liệu của worker khác dù key prefixes khác nhau?
3. Redis standalone logical DB khác Redis container riêng ở điểm nào?
4. TTL giúp gì khi CI bị kill; nó không thay thế cleanup vì sao?
5. Vì sao `SCAN` phải duyệt hết cursor và không thể coi là snapshot?
6. Vì sao cần đợi consumer xong trước khi xóa namespace?
7. Hash field có prefix riêng nhưng hash key dùng chung có thật sự isolated?
8. Tại sao Spring Cache logical key có thể khác Redis physical key?
9. Vì sao rollback PostgreSQL không tự rollback Redis `SET`?
10. Invalidate trước DB commit có thể tạo stale cache theo thứ tự race nào?
11. Vì sao `DEL lockKey` không bảo đảm chỉ release lock của owner cũ?
12. Khi nào hai actors phải cố ý dùng chung lock key?
13. Vì sao rate limit theo IP có thể ảnh hưởng các CI workers dùng NAT?
14. Retry idempotency phải dùng lại key hay tạo key mới?
15. Spring cached context có thể gây lỗi gì khi Redis container của lớp trước dừng?
16. Khi nào phải dùng Redis Cluster test thay vì một Redis standalone container?

## 24. Checklist trước khi bật parallel CI

- [ ] Mỗi invocation có owner token và namespace riêng.
- [ ] Run/worker IDs được validate/encode khi dùng trong key hoặc `SCAN MATCH`.
- [ ] Hai actors trong cùng scenario chia sẻ business key khi test yêu cầu contention thật.
- [ ] Spring CacheManager prefix, key generator và serializers đã được xác định.
- [ ] Không gọi `FLUSHDB` hoặc `FLUSHALL` trên Redis dùng chung.
- [ ] Không dùng `KEYS` cho cleanup thường xuyên trên keyspace shared.
- [ ] Cleanup ưu tiên registry keys; `SCAN` theo prefix chỉ khi cần và có giới hạn.
- [ ] `SCAN` duyệt hết cursor, không giả định snapshot, kiểm ownership trước `UNLINK`.
- [ ] Các producer/consumer của invocation đã dừng hoặc hoàn tất trước cleanup.
- [ ] TTL được đặt đúng policy và test có cách thu hồi nếu JVM chết.
- [ ] Redis Hash/List/Set/Stream có prefix ở container key, không chỉ member/field.
- [ ] Distributed lock có owner token, release nguyên tử, tính đến TTL hết hạn.
- [ ] Rate limiter/idempotency keys không vô tình dùng chung giữa workers.
- [ ] DB transaction rollback không bị hiểu nhầm là rollback Redis.
- [ ] Cache invalidation sau commit và async messaging có test ranh giới riêng.
- [ ] Redis container và Spring context cache có lifecycle tương thích.
- [ ] Test destructive/fault injection dùng Redis disposable riêng.
- [ ] Redis/DB/broker fixtures được dọn theo ownership, không xóa tài nguyên khác.
- [ ] Timeout hữu hạn, không chờ Redis TTL/consumer bằng sleep cố định.
- [ ] Không log secret, session token, PII hoặc full values nhạy cảm.
- [ ] Test chạy độc lập, trong suite, lặp lại và song song không phụ thuộc thứ tự.
- [ ] Tên test phản ánh đúng Redis, Spring Cache, DB commit hay consumer boundary được kiểm.

## Kết luận

**Cô lập Redis cho integration test không dừng ở việc gắn UUID vào một key.** Cần quản lý toàn bộ key schema và ownership, biết Spring Cache tạo physical keys như thế nào, sử dụng TTL có chủ đích, cleanup không vượt namespace và đồng bộ vòng đời producer/consumer với thời điểm dọn dữ liệu. `FLUSHDB` trên Redis chung, `KEYS` quét toàn keyspace hoặc release lock không kiểm owner có thể khiến một test độc lập phá hỏng cả suite.

Hãy dùng Redis Testcontainers và JUnit/Spring TestContext để kiểm thao tác thật; bổ sung PostgreSQL/transaction và messaging khi phạm vi yêu cầu. Khi **mỗi invocation sở hữu state riêng**, các actor trong cùng scenario chia sẻ key có chủ đích, và cleanup được thực hiện sau khi công việc async kết thúc, bộ integration test Redis sẽ vừa phát hiện được những race nghiệp vụ cần kiểm vừa tránh nhiễu giữa các worker chạy song song trong CI.



