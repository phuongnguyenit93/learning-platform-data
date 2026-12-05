# Tách cấu hình hạ tầng cache khỏi quy tắc nghiệp vụ

> **Học phần:** DATA_CACHING · **Chương:** Tích hợp Spring

Một nhóm đang xây dựng API tra cứu khóa học với Spring Boot. Để tăng tốc, họ thêm `@Cacheable` và Redis vào `CourseService`. Vài tháng sau, người dùng phàn nàn rằng khóa học mới tạo chưa xuất hiện, một tenant thấy metadata không đúng và mỗi lần đổi Redis TTL lại phải sửa code nghiệp vụ. Khi chuyển từ Caffeine sang Redis Cluster, nhóm tiếp tục phải sửa những method tính học phí, phân quyền và cập nhật khóa học. Vấn đề không chỉ là cấu hình Redis chưa tối ưu; **quy tắc nghiệp vụ và chi tiết hạ tầng cache đã bị trộn vào nhau**.

Thiết kế bền vững không có nghĩa “business code không bao giờ biết có cache”, mà là **phân biệt những điều kiện đúng đắn bắt buộc với lựa chọn kỹ thuật có thể thay đổi**. Ví dụ, “quyền truy cập bị thu hồi phải được kiểm tra đủ mới” là quy tắc bảo mật; “lưu bản sao ở Caffeine tối đa 15 giây và Redis tối đa 60 giây” là lựa chọn vận hành, chỉ hợp lệ nếu vẫn đáp ứng quy tắc bảo mật đó.

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu mà vẫn kiểm soát tính đúng đắn, độ mới và dung lượng, sử dụng cache key, TTL, eviction, invalidation, chống cache stampede, Caffeine, Redis và Spring Cache. Bài này tập trung vào **ranh giới giữa domain/application và infrastructure**: phân chia trách nhiệm, cấu hình qua Spring, xây cache adapter, tổ chức invalidation sau commit, kiểm thử thay provider và đo tác động.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **quy tắc nghiệp vụ**, **cache contract**, **cơ chế triển khai** và **tham số vận hành**.
2. Nhận diện anti-pattern khi entity/service nghiệp vụ phụ thuộc trực tiếp `RedisTemplate`, `Caffeine` hoặc tự dựng key String.
3. Thiết kế lớp domain, application/use case, cache port, source port và adapter Caffeine/Redis/Spring.
4. Đặt `@Cacheable` ở ranh giới phù hợp khi chính sách đơn giản; biết khi nào cần service cache-aside hoặc decorator.
5. Cấu hình CacheManager, TTL, max size, serializer và prefix qua Spring mà không để chúng quyết định thay quyền/consistency.
6. Giữ cache key đúng tenant, locale, projection và version; tránh self-invocation của Spring proxy.
7. Thiết kế invalidation sau DB commit, chống stale fill và giữ hard freshness deadline qua L1/L2.
8. Kiểm thử policy bằng unit test độc lập, adapter bằng integration test và toàn pipeline bằng fault-injection/metrics.

## 2. Phân biệt hai câu hỏi phải luôn tách

**Câu hỏi nghiệp vụ:** “Trong hoàn cảnh này, có được dùng một kết quả đã cache không?”

**Câu hỏi hạ tầng:** “Nếu được dùng, sẽ tìm/lưu/xóa entry đó bằng công nghệ và cấu hình nào?”

Ví dụ:

| Quyết định | Thuộc trách nhiệm nào? | Giải thích |
| --- | --- | --- |
| Người học có được xem khóa học này không? | **Business/security** | Không phụ thuộc Redis hay Caffeine |
| Client vừa cập nhật v43 có được nhận v42 không? | **Consistency contract** | Yêu cầu read-your-writes |
| Kết quả public có thể cũ tối đa 60 giây? | **Business/SLO** | Giới hạn tối đa cho freshness |
| Đặt Redis `SET ... EX 40` hay `PX 40000`? | **Infrastructure** | Cách hiện thực expiry vật lý |
| L1 Caffeine giữ tối đa 20.000 entry? | **Infrastructure/operations** | Ngân sách heap |
| DTO cần phân biệt tenant/locale? | **Data contract** | Các tham số ảnh hưởng representation |
| Prefix Redis dùng `course-public:v4:`? | **Cache schema/infrastructure** | Encoding của data contract vào key |
| Dữ liệu được phép stale-if-error không? | **Business/SLO** | Không thể quyết định chỉ từ Redis timeout |
| Redis unavailable thì fail closed hay bỏ qua cache? | **Business policy + reliability** | Hạ tầng thực hiện fallback trong giới hạn được phép |
| Chọn serializer JSON/CBOR/Protobuf? | **Infrastructure** | Phụ thuộc compatibility và chi phí |

**Nguyên tắc:** business đặt **giới hạn**, infrastructure chọn cách đạt giới hạn; cấu hình hạ tầng không được vô tình nới lỏng giới hạn nghiệp vụ.

### 2.1. TTL là ví dụ điển hình của ranh giới đôi

Giả sử metadata khóa học công khai cho phép bản sao cũ **tối đa 120 giây kể từ lần đọc nguồn được xác minh**. Đây là một **hard freshness budget**. DevOps cấu hình:

~~~yaml
app:
  cache:
    course-public:
      redis-ttl: 90s
      caffeine-ttl: 15s
      maximum-local-entries: 20000
~~~

Các con số minh họa. Việc Redis TTL 90 giây hay Caffeine 15 giây là lựa chọn kỹ thuật, **không đồng nghĩa** mọi value cũ dưới 120 giây đều đúng trong các trường hợp cần phiên bản mạnh hơn.

Nếu L1 đọc value đã 115 giây tuổi từ L2 rồi cấp TTL L1 thêm 15 giây, tuổi nguồn có thể thành 130 giây. Hạ tầng cần **giới hạn thời gian sống thực tế theo hard deadline** đã được policy xác định, không chỉ lấy TTL mới từ lúc đi vào L1.

### 2.2. Tách file cấu hình không đồng nghĩa tách kiến trúc

Chuyển string `redis://...` và `60s` vào `application.yml` là hữu ích nhưng chưa đủ nếu service vẫn có những đoạn:

~~~java
if (redis.opsForValue().get("course:" + id) != null) {
    // Bỏ qua kiểm tra quyền hoặc source version ở đây.
}
~~~

Ranh giới tốt đòi hỏi **dependency và luồng dữ liệu** đúng, không chỉ thay vị trí đặt literal.

## 3. Anti-pattern: một service làm tất cả

Ví dụ cố ý có vấn đề:

~~~java
@Service
public class CourseService {
    private final StringRedisTemplate redis;
    private final CourseRepository repository;

    public CourseView read(long tenantId, long userId, long courseId) {
        String key = "course:" + courseId;
        String json = redis.opsForValue().get(key);
        if (json != null) {
            return fromJson(json); // Không kiểm tra quyền/tenant/version.
        }

        authorization.checkAccess(tenantId, userId, courseId);
        CourseView value = repository.load(courseId);
        redis.opsForValue().set(key, toJson(value));
        redis.expire(key, Duration.ofMinutes(10)); // Hai lệnh.
        return value;
    }
}
~~~

Ngoài những method/field minh họa chưa khai báo, thiết kế trên có các lỗi độc lập:

1. **Key thiếu tenant và projection:** có thể trả dữ liệu nhầm phạm vi.
2. **Authorization nằm sau hit:** cache hit có thể bỏ qua kiểm tra quyền.
3. **Redis APIs lọt vào business service:** muốn đổi provider phải sửa đường nghiệp vụ.
4. **Serialization trộn với use case:** thay schema dễ phá business code.
5. **Không có freshness/version contract:** value stale có thể được phục vụ vô hạn theo giả định sai.
6. **Ghi SET và EXPIRE tách rời:** crash giữa hai lệnh có thể để key không TTL.
7. **Không kiểm soát lỗi Redis:** một outage có thể làm toàn bộ API lỗi hoặc đổ tải về DB.
8. **Không có invalidation rõ:** DB update không biết entry nào phải xóa.

Giải pháp không phải thêm `try/catch` quanh mọi Redis call, mà phải **thiết kế lại trách nhiệm** để business policy được kiểm thử độc lập, còn provider và những tình huống hạ tầng được cô lập sau một contract.

## 4. Kiến trúc đề xuất: domain, application, ports, adapters

~~~mermaid
flowchart TD
    HTTP["HTTP / controller"] --> App["Application use case: CourseReadService"]
    App --> Security["Authorization / consistency policy"]
    App --> CachePort["CourseCachePort (interface)"]
    App --> SourcePort["CourseSourcePort (interface)"]
    CachePort --> RedisAdapter["Redis cache adapter"]
    CachePort --> LocalAdapter["Caffeine cache adapter hoặc L1+L2 decorator"]
    SourcePort --> DBAdapter["PostgreSQL/source adapter"]
    RedisAdapter --> Redis["Redis Cluster"]
    LocalAdapter --> Caffeine["Caffeine JVM"]
    DBAdapter --> DB["PostgreSQL"]
    Config["Spring @Configuration + Properties"] -.-> RedisAdapter
    Config -.-> LocalAdapter
~~~

Đây là một biến thể của **Ports and Adapters / Hexagonal Architecture**. Tên lớp chỉ mang tính minh họa, không bắt buộc mọi dự án tạo đúng số interface như sơ đồ. Mục tiêu là **chiều phụ thuộc**:

~~~text
domain/application -> interface mà application cần
infrastructure      -> triển khai interface bằng Redis/Caffeine/Spring
composition root    -> ghép implementation qua dependency injection
~~~

Application không cần import `org.springframework.data.redis.*`, `com.github.benmanes.caffeine.*` hoặc biết cách Redis phân chia hash slot. Domain entity không nên biết `RedisCacheConfiguration` hay TTL unit của provider.

### 4.1. Không phải lớp nào cũng cần abstract

Một service chỉ có một local Caffeine cache nhỏ có thể dùng Spring Cache annotation gọn hơn một mạng interface phức tạp. Tách bằng port đặc biệt có giá trị khi:

- Có yêu cầu đổi provider, multi-tier hoặc cần giả lập lỗi Redis.
- Business cần freshness/negative policy khó diễn đạt bằng annotation.
- Multiple modules cùng dùng cache nhưng có contract khác nhau.
- Code nghiệp vụ đã chứa nhiều branch cho Redis, serializer và key prefix.

**Không tạo abstraction chỉ để che tên Redis nhưng vẫn lộ chi tiết Redis trong interface**, như `String getRawJson(String redisKey)` cho business domain. Interface nên mô tả **mục đích của use case**.

## 5. Domain contract: bản sao nào được phép dùng?

Domain/application cần biết điều kiện chấp nhận một bản sao mà không biết nó đến từ Redis, Caffeine hay memory map.

Ví dụ mô hình dữ liệu, Java 17+:

~~~java
public record CourseQuery(
    long tenantId,
    long courseId,
    String locale,
    Long requiredMinVersion
) {}

public record AuthenticatedActor(String subjectId) {}

public record CachedCourse(
    CourseView value,
    long sourceVersion,
    Instant loadedAt,
    Instant hardExpiresAt
) {}

public interface CourseFreshnessPolicy {
    boolean mayUseCache(CourseQuery query);
    boolean mayServe(
        CourseQuery query, CachedCourse entry, Instant now);
    boolean mayStore(
        CourseQuery query, CourseView sourceValue);
    Instant hardDeadline(
        CourseView sourceValue, Instant sourceReadAt);
}
~~~

`CourseView` là DTO miền minh họa; `Instant` thuộc Java Time. Policy chịu trách nhiệm **quy tắc hợp lệ của dữ liệu**, không tính mã Redis, Redis TTL hay maxSize.

### 5.1. Ví dụ policy cho metadata công khai

~~~java
public final class PublicCoursePolicy implements CourseFreshnessPolicy {
    private static final Duration MAX_AGE = Duration.ofSeconds(120);

    @Override
    public boolean mayUseCache(CourseQuery query) {
        return query.requiredMinVersion() == null;
    }

    @Override
    public boolean mayServe(
            CourseQuery query, CachedCourse entry, Instant now) {
        if (!now.isBefore(entry.hardExpiresAt())) {
            return false;
        }
        Long minVersion = query.requiredMinVersion();
        return minVersion == null
            || entry.sourceVersion() >= minVersion;
    }

    @Override
    public boolean mayStore(
            CourseQuery query, CourseView sourceValue) {
        return sourceValue != null && sourceValue.isPublic();
    }

    @Override
    public Instant hardDeadline(
            CourseView sourceValue, Instant sourceReadAt) {
        return sourceReadAt.plus(MAX_AGE);
    }
}
~~~

`isPublic()` là method miền giả định. Policy trên chỉ là ví dụ **cho nội dung công khai**; nó không tự bảo đảm bản sao còn công khai khi permission bị thay đổi sau lần nạp. Trong hệ cần thu hồi quyền tức thời, phải dùng một đường kiểm tra/epoch/invalidation có bảo đảm tương ứng.

### 5.2. Deadline và source version là dữ liệu nghiệp vụ

Một entry:

~~~json
{
  "tenantId": 17,
  "courseId": 735,
  "sourceVersion": 42,
  "loadedAt": "2026-01-12T09:00:00Z",
  "hardExpiresAt": "2026-01-12T09:02:00Z",
  "value": {"title": "Thiết kế cache"}
}
~~~

cho phép adapter kiểm tra tuổi nguồn sau khi dữ liệu đi từ Redis sang Caffeine. **Không dùng thời gian SET vào Redis hoặc thời gian đọc L2 như thay thế loadedAt của nguồn** nếu việc đó có thể kéo dài tuổi dữ liệu trái policy.

### 5.3. Policy bất biến với provider, nhưng có thể thay theo nghiệp vụ

Một thay đổi từ “metadata công khai chấp nhận stale 120s” sang “chấp nhận tối đa 30s” là **thay đổi contract**. Nó có thể cần xóa entry cũ hoặc đổi namespace/epoch; chỉ đổi cấu hình Redis TTL cho lần SET mới **không làm các entry đã lưu trước đó lập tức biến mất**.

## 6. Application ports: nói về ý định, không về Redis commands

Ví dụ cache port dành riêng cho projection:

~~~java
public interface CourseCachePort {
    Optional<CachedCourse> find(CourseQuery query);

    void put(
        CourseQuery query,
        CachedCourse value,
        Instant hardExpiresAt);

    void invalidate(long tenantId, long courseId);
}

public interface CourseSourcePort {
    CourseView readConsistently(CourseQuery query);
}

public interface CourseAuthorization {
    void checkCanRead(AuthenticatedActor actor, CourseQuery query);
}
~~~

Contract của `CourseCachePort.put` **không cần lộ** `SET EX`, `StringRedisTemplate`, Redis connection hay codec. Ngược lại, nó thể hiện thông tin application cần: key theo query, value có metadata, deadline không được vượt.

### 6.1. Tại sao không trả raw JSON?

Nếu port trả JSON String, business service phải biết serializer/schema, null sentinel và error encoding. Port trả **một kiểu dữ liệu miền có hợp đồng** giúp test đơn giản hơn; adapter quyết định JSON/CBOR/Protobuf hoặc Java object local.

### 6.2. Phân biệt miss với lỗi hạ tầng

~~~text
find(query) trả Optional.empty()
  -> Cache không có entry được phép dùng.

Redis connection timeout
  -> Lỗi hạ tầng, không tự biến thành domain NOT_FOUND.

Source xác nhận course không tồn tại
  -> Domain outcome riêng, không là Redis error.
~~~

Một implementation có thể chọn **fail-open cache miss rồi đọc nguồn** nếu business cho phép, nhưng phải giới hạn concurrency và phản hồi khi source không chịu được tải. Với security-critical decision, lỗi cache và lỗi nguồn có thể đòi **fail closed**, không phải tự phục vụ stale.

### 6.3. Một interface không tự bảo đảm consistency

Nếu `find` trả v41 vừa bị thu hồi quyền, application vẫn cần `mayServe` và/hoặc kiểm tra authorization trước khi return. Nếu loader cũ gọi `put` sau commit v42, adapter phải có version/generation fencing nếu đó là yêu cầu contract. Không biến “port che hạ tầng” thành lý do bỏ qua race.

## 7. Application service điều phối đường đọc

Ví dụ khái niệm không phụ thuộc Spring cache provider:

~~~java
public final class CourseReadUseCase {
    private final CourseCachePort cache;
    private final CourseSourcePort source;
    private final CourseAuthorization auth;
    private final CourseFreshnessPolicy policy;
    private final Clock clock;

    public CourseReadUseCase(
            CourseCachePort cache,
            CourseSourcePort source,
            CourseAuthorization auth,
            CourseFreshnessPolicy policy,
            Clock clock) {
        this.cache = cache;
        this.source = source;
        this.auth = auth;
        this.policy = policy;
        this.clock = clock;
    }

    public CourseView read(CourseQuery query, AuthenticatedActor actor) {
        auth.checkCanRead(actor, query); // Phải thực thi kể cả cache hit.

        if (policy.mayUseCache(query)) {
            Optional<CachedCourse> entry = cache.find(query);
            if (entry.isPresent()
                    && policy.mayServe(query, entry.get(), clock.instant())) {
                return entry.get().value();
            }
        }

        CourseView fresh = source.readConsistently(query);

        if (policy.mayUseCache(query) && policy.mayStore(query, fresh)) {
            Instant loadedAt = clock.instant();
            Instant deadline = policy.hardDeadline(fresh, loadedAt);
            CachedCourse envelope = new CachedCourse(
                fresh, fresh.sourceVersion(), loadedAt, deadline);
            cache.put(query, envelope, deadline);
        }
        return fresh;
    }
}
~~~

`AuthenticatedActor` phải đến từ phiên đăng nhập/security context đã được xác minh, không phải một `subjectId` do client tự khai báo. Ví dụ giả định `CourseView.sourceVersion()` tồn tại và `readConsistently` đáp ứng hợp đồng yêu cầu. Code này biểu diễn **phân trách nhiệm**, chưa phải cache-aside concurrency-safe hoàn chỉnh: cần single-flight, xử lý lỗi Redis, bảo đảm loadedAt phản ánh thời điểm dữ liệu nguồn được xác minh, cùng protection chống stale fill khi có writer đồng thời.

### 7.1. Một điều quan trọng: permission phải đứng ngoài cached method

Việc gọi `auth.checkCanRead(query)` trước `cache.find(query)` bảo đảm người gọi đi qua bước kiểm tra quyền. Nếu auth check dựa vào một permission cache khác, permission cache cũng phải có freshness và invalidation contract riêng.

### 7.2. Khi nào bỏ qua cache?

`policy.mayUseCache(query)` có thể trả false khi request có `requiredMinVersion` hoặc yêu cầu strong consistency. Khi đó source port phải thực sự đọc primary/replica đã xác minh version. “Bỏ qua cache” **không đồng nghĩa** “nguồn chắc chắn đủ mới”.

### 7.3. Cache put nên là best-effort hay bắt buộc?

Với metadata public tái tạo được, lỗi cache put có thể được ghi metric rồi vẫn trả source result nếu an toàn; nhưng với Redis timeout chưa xác định outcome, adapter cần logging, retry budget và fencing phù hợp. Không đặt `catch (Exception) { return staleCache; }` như một fallback mặc định cho quyền/thanh toán.

## 8. Adapter hạ tầng: biến deadline thành TTL vật lý

Phần Redis adapter chịu trách nhiệm:

- Tạo canonical Redis key từ các trường đã được định nghĩa trong contract.
- Serialize/deserialize envelope có schema version.
- Gọi Redis `GET`, `SET ... EX/PX` và invalidation thích hợp.
- Giới hạn TTL theo **hardExpiresAt**, cấu hình vận hành và TTL tối thiểu cho phép.
- Phân biệt cache miss, decode error, timeout và stale envelope.
- Đo latency, failure, bytes, TTL remaining, memory và rate.

### 8.1. Tính TTL hiệu lực

~~~text
remainingBusinessLifetime = hardExpiresAt - now
configuredRedisTtl        = 90s

effectiveTtl = min(remainingBusinessLifetime, configuredRedisTtl)

Nếu effectiveTtl <= 0:
    KHÔNG PUT, không SET EX 0.
Ngược lại:
    SET key envelope EX/PX effectiveTtl trong một lệnh.
~~~

Nếu TTL hoạt động ở đơn vị mili giây và phần còn lại cực ngắn, adapter phải tránh làm tròn thành 0 hoặc làm tròn lên vượt deadline. Khi độ mới nghiêm ngặt, không nên dựa vào expiry vật lý duy nhất: **envelope vẫn mang hardExpiresAt** và đường đọc kiểm tra.

### 8.2. Ví dụ adapter Redis cho một key String

~~~java
public final class RedisCourseCacheAdapter implements CourseCachePort {
    private final StringRedisTemplate redis;
    private final CourseCacheCodec codec;
    private final CourseCacheKeyFactory keys;
    private final Duration maxRedisTtl;
    private final Clock clock;

    @Override
    public Optional<CachedCourse> find(CourseQuery query) {
        String key = keys.redisKey(query);
        String encoded = redis.opsForValue().get(key);
        if (encoded == null) {
            return Optional.empty();
        }
        CachedCourse entry = codec.decode(encoded);
        if (!clock.instant().isBefore(entry.hardExpiresAt())) {
            return Optional.empty();
        }
        return Optional.of(entry);
    }

    @Override
    public void put(
            CourseQuery query,
            CachedCourse entry,
            Instant hardExpiresAt) {
        Duration remaining = Duration.between(clock.instant(), hardExpiresAt);
        Duration ttl = minPositive(remaining, maxRedisTtl);
        if (ttl.isZero() || ttl.isNegative()) {
            return;
        }
        redis.opsForValue().set(
            keys.redisKey(query), codec.encode(entry), ttl);
    }

    @Override
    public void invalidate(long tenantId, long courseId) {
        // Xóa các projection/key cụ thể theo dependency index,
        // KHÔNG dùng một pattern wildcard không kiểm soát.
    }
}
~~~

Đây là **bản phác thảo kiến trúc**, không phải class copy-paste: constructor, `minPositive`, code `invalidate`, schema codec và exception mapping cần được hiện thực. Đặc biệt, `put` ở đây chưa có **sourceVersion/generation compare-and-set** và việc tính TTL phía client không thay kết quả clock/expiry bên Redis. Những bảo đảm đó cần được thêm nếu use case đòi hỏi.

### 8.3. Nếu cần atomic conditional put

Nếu A đọc v41 chậm rồi B commit v42 và invalidate, A có thể `SET v41 EX 90` sau B. `SET EX` bảo đảm value + TTL nguyên tử, **không so version**. Adapter cần dùng Redis Lua/Function hoặc giao thức atomic compare-and-set/fencing tương ứng, với minVersion/generation có thẩm quyền. Khi key trống, CAS chỉ so với entry đang tồn tại **không ngăn v41 thắng**; phải có generation/minVersion độc lập hoặc nguồn đọc đủ mới.

## 9. Configuration properties: thông số vận hành nằm ngoài business

Trong Spring Boot, có thể tạo một cấu hình typed:

~~~java
import java.time.Duration;
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.cache.course-public")
public record CourseCacheSettings(
    Duration redisTtl,
    Duration caffeineTtl,
    long maximumLocalEntries
) {}
~~~

Trong ứng dụng Spring Boot phù hợp, record được bind từ external configuration khi đăng ký bằng `@EnableConfigurationProperties` hoặc configuration properties scanning.

~~~java
@Configuration
@EnableConfigurationProperties(CourseCacheSettings.class)
class CourseCacheInfrastructureConfig {
    // Khai báo Caffeine/Redis beans ở đây.
}
~~~

~~~yaml
app:
  cache:
    course-public:
      redis-ttl: 90s
      caffeine-ttl: 15s
      maximum-local-entries: 20000
~~~

### 9.1. Đừng nhét policy nghiệp vụ vào một magic number

Nếu source có hard max age 120 giây, không phải ai đổi `redis-ttl: 90s` thành `redis-ttl: 600s` cũng được phép nới freshness lên 600 giây. Adapter phải dùng TTL **nhỏ hơn hoặc bằng hard deadline**. Config validation có thể từ chối giá trị âm, quá lớn hoặc không thể đáp ứng policy.

### 9.2. Những thông số có thể externalize

| Nhóm | Ví dụ | Cần kiểm soát |
| --- | --- | --- |
| Connection | Redis hosts, TLS, timeout | Secrets/TLS không nằm trong code |
| Capacity | Caffeine max size/weight, Redis memory budget | Heap/evictions |
| Expiration | Redis TTL, L1 TTL, jitter | Không vượt hard freshness |
| Serializer | JSON schema, compression | Backward compatibility |
| Retry/fallback | Cache operation timeout, retry count | Không tạo retry storm |
| Executor | Pool size, queue limit | Không tăng DB connections vô hạn |
| Observability | Metrics sampling, tracing | Tránh full-key/cardinality |
| Rollout | Feature flag, cache version | Không bật old schema lại vô ý |

Hạ tầng cũng cần có **giới hạn cấu hình hợp lệ**, ví dụ TTL lớn bất thường, âm hoặc zero không được silently biến thành “lưu vĩnh viễn”.

### 9.3. Secrets không thuộc business configuration

Redis password, TLS certificate, access token nên lấy từ secret manager/environment phù hợp, không hardcode vào source hay log nguyên văn. Production connection pool và Redis endpoint phải được áp dụng theo môi trường, nhưng business outcome **không được thay đổi** chỉ vì endpoint được đổi.

## 10. Spring Cache annotation: giải pháp gọn khi policy đơn giản

Không phải mọi endpoint cần custom port. Với metadata **thật sự công khai**, key có đầy đủ phạm vi và TTL provider đáp ứng freshness SLO, `@Cacheable` là lựa chọn thực dụng:

~~~java
@Service
public class PublicCatalogCacheFacade {
    private final PublicCourseSource source;

    @Cacheable(
        cacheNames = "coursePublicV4",
        key = "#tenantId + ':' + #locale + ':' + #courseId",
        unless = "#result == null"
    )
    public CourseView findPublic(
            long tenantId, String locale, long courseId) {
        return source.loadPublic(tenantId, locale, courseId);
    }
}
~~~

Bean facade này thuộc tầng **application/integration boundary**, không đặt `@Cacheable` lên entity miền. Controller hoặc use case phải kiểm tra điều kiện truy cập cần thiết **trước khi gọi facade**, nếu result không thực sự public.

### 10.1. Điều gì được tách ra?

- **Business:** `PublicCourseSource` chỉ trả public projection theo hợp đồng.
- **Cache declaration:** một method facade nói “result này có thể cache với key và điều kiện”.
- **Provider policy:** `CacheManager` quyết định Redis/Caffeine, TTL, serializer, capacity.
- **Monitoring:** cache operation được đo theo cache name/provider.

Vẫn có **một mức coupling tới Spring annotation** ở lớp facade; điều đó chấp nhận được nếu quy mô và yêu cầu đơn giản. Nếu nhiều quy tắc phức tạp nằm trong SpEL, nên chuyển sang service/port rõ hơn.

### 10.2. Condition và unless không phải business engine

~~~java
@Cacheable(
    cacheNames = "coursePublicV4",
    key = "#tenantId + ':' + #courseId",
    condition = "#minVersion == null",
    unless = "#result == null"
)
public CourseView read(long tenantId, long courseId, Long minVersion) {
    return source.readMeetingVersion(tenantId, courseId, minVersion);
}
~~~

`condition` đánh giá trước lookup để bypass cache khi yêu cầu minVersion; `unless` đánh giá sau method để không put null. Nhưng **unless không xác minh cache hit**, source vẫn phải đáp ứng minVersion, và nếu key thiếu locale/projection thì annotation không cứu được.

### 10.3. Cân nhắc sync=true

`@Cacheable(sync=true)` có thể yêu cầu provider phối hợp loader cùng key trong một cache instance, nhưng Spring Cache **không hỗ trợ `unless` khi `sync=true`** theo giới hạn operation này. Không đặt hai thuộc tính cùng lúc với kỳ vọng Spring sẽ tự kết hợp. Nếu cần vừa single-flight vừa veto result, dùng loader/cache service explicit với hợp đồng rõ và test concurrency.

## 11. Spring configuration: CacheManager thuộc infrastructure

Ví dụ Caffeine manager:

~~~java
@Configuration
@EnableCaching
class LocalCacheConfig {

    @Bean("courseLocalCacheManager")
    CacheManager courseLocalCacheManager(CourseCacheSettings settings) {
        CaffeineCacheManager manager =
            new CaffeineCacheManager("coursePublicLocalV4");
        manager.setCaffeine(Caffeine.newBuilder()
            .maximumSize(settings.maximumLocalEntries())
            .expireAfterWrite(settings.caffeineTtl())
            .recordStats());
        return manager;
    }
}
~~~

Đoạn minh họa dùng Spring Cache integration cho Caffeine; cần import/bean phù hợp và bảo đảm package/dependencies. `maximumSize` giới hạn số entry xấp xỉ theo chính sách eviction, **không phải** giới hạn chính xác heap bytes.

Ví dụ Redis manager:

~~~java
@Configuration
class RedisCacheConfig {

    @Bean("courseRedisCacheManager")
    RedisCacheManager courseRedisCacheManager(
            RedisConnectionFactory factory,
            CourseCacheSettings settings) {
        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(settings.redisTtl())
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(config)
            .build();
    }
}
~~~

Ví dụ tạo **một RedisCacheManager**. Nếu hệ đồng thời có Caffeine/Redis manager, phải đặt tên/qualifier/resolver phù hợp cho từng facade; không giả định Spring biết nên chọn manager nào.

### 11.1. Một bean cho tất cả cache name chưa chắc đủ

Search result, permission decision, negative lookup và public metadata có freshness/capacity khác nhau. Nếu mọi cache name cùng TTL 120 giây, negative entry có thể bị giữ quá lâu. Cấu hình per-cache name hoặc một adapter riêng phù hợp với domain contract hơn:

~~~text
coursePublicV4: TTL 90s, null disabled
courseSearchPageV3: TTL 20s, generation-based key
confirmedNotFoundV1: TTL 10s, policy riêng
permissionDecision: không dùng cache chung nếu security SLO không cho phép
~~~

Giá trị chỉ để minh họa. TTL vật lý thấp không thay requirement invalidation khi dữ liệu nhạy cảm thay đổi.

### 11.2. CompositeCacheManager không tự là L1 → L2

`CompositeCacheManager` thường tìm một `Cache` theo tên trong các manager và trả về cache đầu tiên phù hợp. Nó **không tự thực hiện** “lookup Caffeine → lookup Redis → DB → fill hai tầng” theo cách một nhiều tầng cache cần. Muốn đa tầng thật, dùng decorator/service/cache implementation có sequencing, TTL và invalidation được kiểm thử.

### 11.3. Không đặt CacheManager vào domain

Đừng viết `CourseRulesService` tiêm `RedisCacheManager` để gọi `getCache`/`evict` trong mỗi business branch. Việc wiring provider chỉ thuộc composition root/adapters; domain service có thể phát ra quyết định hoặc sự kiện nghiệp vụ rồi để application phối hợp cache update.

## 12. Key generation là lớp contract quan trọng

Một key cache phải phân biệt mọi input ảnh hưởng representation. Ví dụ:

~~~text
course-public:v4:tenant=17:locale=vi:id=735
course-search:v3:tenant=17:category=42:sort=latest:p=0:size=50
~~~

Các thành phần thường cần:

- Tenant/region nếu nguồn hoặc quyền phân vùng theo tenant.
- Locale/currency/timezone nếu representation thay đổi.
- Public/private projection và schema version.
- Filters, sort, page/size và query contract.
- Source version/generation khi policy dựa trên dependency.

### 12.1. KeyFactory thay cho string concatenation rải rác

~~~java
public interface CourseCacheKeyFactory {
    String redisKey(CourseQuery query);
}

public final class CanonicalCourseKeyFactory
        implements CourseCacheKeyFactory {
    @Override
    public String redisKey(CourseQuery query) {
        return "course-public:v4:tenant=" + query.tenantId()
            + ":locale=" + normalizeLocale(query.locale())
            + ":id=" + query.courseId();
    }
}
~~~

`normalizeLocale` cần triển khai chuẩn hóa/escape và validation; với key tùy ý có dấu phân tách, cần encoding chống va chạm. Không dùng raw username, access token hoặc dữ liệu nhạy cảm trong Redis key vì key có thể xuất hiện trong log/trace.

### 12.2. Một cache name không tự bảo đảm key được phân vùng

`@Cacheable(cacheNames="course")` không khiến result cô lập theo tenant nếu `key="#courseId"`. Khi CacheManager thêm prefix, nó thường chỉ thêm cache name/namespace, không tự thêm tenant. Phải kiểm thử **hai tenant cùng courseId** với representation khác nhau.

### 12.3. Key version và serializer version

Khi thay JSON DTO hoặc codec, dùng prefix v4 hoặc envelope có schemaVersion. Rolling deploy nhiều instance có thể đọc cùng Redis; nếu một bản Spring cũ deserialize value mới mà không hiểu, hit có thể làm API lỗi. Kế hoạch migration phải có **dual-read/dual-write được kiểm soát**, TTL old namespace và rollback.

## 13. L1 Caffeine, L2 Redis và đường nhiều tầng rõ ràng

~~~mermaid
sequenceDiagram
    participant API as Application
    participant L1 as Caffeine L1
    participant L2 as Redis L2
    participant DB as Source DB
    API->>L1: find(K)
    alt L1 hit và hợp freshness
        L1-->>API: Envelope
    else L1 miss
        L1->>L2: get(K)
        alt L2 hit và hợp freshness
            L2-->>L1: Envelope
            L1-->>API: Envelope
        else L2 miss
            L2->>DB: Load K có consistency contract
            DB-->>L2: Versioned envelope
            L2-->>L1: Conditional fill / TTL cap
            L1-->>API: Result
        end
    end
~~~

Đây là pipeline cần được hiện thực **tường minh**, không tự xuất hiện khi khai báo hai bean CacheManager.

### 13.1. Tách responsibilities của các tầng

| Tầng | Quyết định triển khai | Không được tự quyết |
| --- | --- | --- |
| Caffeine L1 | Local object/future, size, short TTL, stats | Bỏ qua security hoặc kéo dài hard age |
| Redis L2 | Shared bytes, serializer, TTL, connection timeout | Ghi đè source version mới bằng bản cũ |
| Source adapter | Primary/replica routing, query timeout | Trả replica quá cũ khi cần minVersion |
| Application | Chọn read/refresh/invalidate và fallback | Ép provider sửa business policy |
| Domain policy | Freshness, scope, authorization decisions | Redis host, Caffeine maxSize |

### 13.2. Đồng bộ invalidation

Khi DB commit v43 và Redis xóa key v42, Caffeine L1 ở instance B **vẫn có thể giữ v42**. Cần event fan-out, TTL dự phòng, generation check hoặc validation theo consistency requirement. Không coi Redis `DEL` là invalidation tức thời ở tất cả JVM.

### 13.3. Không tự reset TTL khi copy

~~~text
L2 envelope loadedAt=09:00, hardExpiresAt=09:02.
09:01:55 L1 đọc envelope từ Redis.
Nếu L1 đặt TTL 30s từ 09:01:55 -> có thể serve tới 09:02:25.
Hợp đồng cho phép tới 09:02 -> TTL L1 thực <= 5s.
~~~

Adapter L1 phải tính `min(configuredL1Ttl, hardExpiresAt-now)` và kiểm tra envelope khi đọc nếu độ mới quan trọng.

## 14. @Cacheable và Spring proxy là chi tiết integration

Spring Cache annotations thường chạy qua interceptor/proxy. Ví dụ:

~~~java
@Service
class CourseCatalogFacade {
    @Cacheable(cacheNames="coursePublicV4", key="#courseId")
    public CourseView load(long courseId) {
        return source.load(courseId);
    }

    public CourseView loadFromSameBean(long courseId) {
        return this.load(courseId); // Self-invocation bypass proxy thường gặp.
    }
}
~~~

Nếu code gọi `this.load` trong cùng bean, `@Cacheable` thường không được intercept theo proxy mode, dẫn tới cache miss liên tục. Một unit test gọi `new CourseCatalogFacade()` cũng không chạy cache annotation. Để kiểm thử, gọi qua **Spring-managed bean/proxy** hoặc lựa chọn programmatic cache service cho use case cần tự gọi nội bộ.

### 14.1. Chọn bean facade làm ranh giới

Controller/use case có thể gọi `CoursePublicCacheFacade` qua proxy; facade gọi source service không có annotation. Đây là một cách giữ business logic testable, nhưng luôn xác nhận authorization nằm **trước cached facade**, không đặt nó chỉ trong method bị skip trên hit.

### 14.2. Condition/unless không thay cache policy đầy đủ

`condition` chạy trước lookup, `unless` có thể veto put sau khi method chạy. Một result đã hit **không được xét lại qua unless trên result mới**. Khi cần hard age/permission/minVersion check trên **mọi lần đọc**, một cache port/service rõ ràng đáng tin hơn expression hậu invocation đơn thuần.

### 14.3. Async cache có vòng đời riêng

Spring Framework/CacheManager phiên bản phù hợp có thể hỗ trợ `CompletableFuture`/reactive adaptation, nhưng không suy rằng mọi `@Cacheable` trả future đều dùng Caffeine `AsyncLoadingCache`. Kiểm tra provider, thread pool, cancellation, `sync=true` và test. Gọi `join()` ngay trong HTTP handler vẫn có thể block thread dù cache API trả future.

## 15. Invalidation thuộc nghiệp vụ, thực thi ở hạ tầng

Khi đổi tên course 735, nghiệp vụ biết những projection nào bị ảnh hưởng:

~~~text
CourseUpdated(tenant=17, courseId=735, version=43)
  -> exact object cache key
  -> category page/count nếu membership hoặc sort thay đổi
  -> search result dependencies nếu cần
  -> Caffeine L1 instances / Redis L2
~~~

**Business/application** xác định **đối tượng và dependency** phải invalidate; **adapter** biết cách `evict`, `DEL`, bump generation hoặc gửi event. Không để domain service đi tìm Redis keys bằng `KEYS course:*`.

### 15.1. Event/outbox là ranh giới giữa DB và cache

~~~mermaid
sequenceDiagram
    participant W as Command handler
    participant DB as DB transaction
    participant O as Outbox publisher
    participant C as Cache invalidation consumer
    W->>DB: UPDATE course, version=43
    W->>DB: INSERT CourseChanged event
    DB-->>W: COMMIT
    O->>C: CourseChanged v43 (có thể retry/duplicate)
    C->>C: Invalidate exact/group keys
~~~

Outbox đưa **ý định phát event** vào transaction nguồn, giúp hồi phục khi process crash sau commit. Nhưng event có thể đến trễ, lặp hoặc mất kết nối tạm; consumer phải idempotent, đo invalidation lag và có phương án sửa trạng thái nếu queue gián đoạn.

### 15.2. TransactionAwareCacheManagerProxy có giới hạn

Trong Spring, một số cache manager/wrapper hỗ trợ trì hoãn thao tác put/evict tới after-commit khi có Spring-managed transaction. Đây là **tính năng integration** đáng cân nhắc, nhưng không phải atomic transaction Redis–PostgreSQL:

- Không đảm bảo cache update được phát lại sau crash giữa DB commit và Redis operation.
- Không bảo đảm callback sau commit đến được mọi Caffeine L1.
- Không tự chặn loader đọc snapshot v42 rồi put sau invalidate v43.

Với yêu cầu reliability cao, transactional outbox, retry và version/generation fencing thường cần thiết ngoài transaction awareness.

### 15.3. Không chỉ dùng @CacheEvict mặc định để suy sau commit

`@CacheEvict(beforeInvocation=false)` đánh giá eviction sau **method invocation thành công** theo caching interceptor; thứ tự interceptor với `@Transactional` có thể khiến Redis evict trước hoặc sau DB commit tùy cấu hình. Kiểm tra sequence trong integration test, không suy từ chữ “after method” rằng chắc chắn “after commit”.

## 16. Chống stale fill là hợp đồng liên tầng

Ví dụ race:

~~~text
T0 Loader A đọc v41 từ read replica.
T1 Writer B COMMIT primary v42.
T2 Invalidation DEL Redis key và bump generation.
T3 Loader A hoàn tất, Redis SET v41 EX 90.
T4 Reader C lấy v41, dù replica đã bắt kịp v42.
~~~

Việc Redis SET kèm TTL là nguyên tử **trong Redis**, không chứng minh value đủ mới. Hai cơ chế cần phân biệt:

1. **SourceVersion CAS:** không cho incoming version thấp hơn version hiện hành ghi đè.
2. **Generation/minVersion fence:** không cho loader từ vòng đời cũ điền vào **key trống sau invalidation**.

### 16.1. Vì sao CAS chỉ với value đang tồn tại chưa đủ?

Sau `DEL`, key trống nên không có version để so; loader v41 có thể thắng `SET NX`. Cần một **thông tin có thẩm quyền** về generation hoặc required minimum source version nằm ngoài entry vừa xóa, hoặc route đọc tới nguồn đủ mới. Adapter thực hiện atomic conditional write, application/domain cung cấp yêu cầu.

### 16.2. Primary/replica routing thuộc source adapter

Application truyền `requiredMinVersion`; source adapter chọn primary hoặc chờ replica tới commit watermark có timeout phù hợp. Application không cần biết tên replica cụ thể, nhưng vẫn chịu trách nhiệm không trả v41 khi contract yêu cầu v42.

### 16.3. Không cache 404 giả

Replica chưa replay CREATE có thể trả 0 dòng dù primary đã có record. Một negative cache được ghi với TTL 30 giây sẽ kéo dài sự sai khác. Chỉ negative cache **confirmed not found** với TTL ngắn và invalidation lúc CREATE; lỗi Redis/DB timeout không phải NOT_FOUND.

## 17. Đổi provider không được đổi kết quả nghiệp vụ

Một cache adapter tốt có thể đổi:

~~~text
InMemoryCourseCacheAdapter
     |
CaffeineCourseCacheAdapter
     |
RedisCourseCacheAdapter
     |
TieredCourseCacheDecorator
~~~

mà application vẫn giữ cùng contract `CourseCachePort`. Tuy nhiên các provider có semantics khác nhau:

| Khác biệt | Caffeine | Redis | Điều cần chuẩn hóa |
| --- | --- | --- | --- |
| Địa điểm lưu | JVM local | Remote shared | Multi-instance visibility |
| Value | Java object | Bytes/serializer | Schema, null/negative outcome |
| TTL | Expiry theo cache policy | EX/PX server expiry | Business hard deadline |
| Eviction | maxSize/weight/expire | maxmemory/TTL | Miss bình thường, không mất source |
| Atomic load | Per-key API của local cache | Không tự coalesce cross-JVM | Stampede, loader coordination |
| Invalidation | Local instance | Redis key/shared | Fan-out, generation |
| Failure | Heap/GC pressure | Network/cluster outage | Error/fallback budget |

**Tính thay thế được là thay cách lưu nhưng giữ hành vi hợp lệ**, không phải che đi mọi khác biệt. Adapter contract cần ghi rõ các điều không thể hứa giống nhau, ví dụ invalidation across JVM và atomic version fencing.

### 17.1. Không “test pass” chỉ vì cache hit cùng giá trị

Một in-memory fake có thể luôn trả đúng v42, nhưng Redis thật có timeout, serializer mismatch, replica lag hoặc key TTL khác. Test contract với fake cần được bổ sung integration test trên Redis/Caffeine thật để xác minh semantics quan trọng.

## 18. Feature flag và rollout: bật/tắt cache có hợp đồng

Một flag `app.cache.course-public.enabled` có thể chọn đường đọc cache-aside hoặc bypass cache. Nhưng toggle phải có semantics rõ:

- Khi disabled, source port vẫn được gọi với consistency requirement đúng.
- Cached values cũ **không tự biến mất**; nếu policy thay đổi, cần invalidate/đổi namespace.
- Nếu Redis outage, fallback sang DB phải có **bulkhead/rate limit**, không làm DB gục do toàn traffic đồng loạt bypass.
- Nếu rollout tăng dần cache usage, cold start có thể tạo stampede; cân nhắc prewarm/hit-rate stabilization.
- Không dùng flag cấu hình để tắt kiểm tra quyền bắt buộc.

### 18.1. Cấu hình từ môi trường có thể thay đổi trong lúc chạy?

Spring `@ConfigurationProperties` thường được bind lúc khởi động; muốn thay đổi động cần cơ chế refresh/config/flag riêng, không tự giả định file YAML thay đổi là bean lập tức nhận giá trị mới. Với TTL dynamic, phải kiểm tra điều gì xảy ra với **các entry đã được lưu trước đó**.

### 18.2. Đổi TTL không hồi tố

Nếu Redis key được SET EX 600 rồi application config đổi TTL thành 90 giây, key cũ có thể vẫn còn theo expiry đã được ghi. Cần migration/invalidation nếu không được phép phục vụ tới hạn cũ. Một TTL option ở lần cache put mới không sửa cached entries đã tồn tại.

### 18.3. Schema migration

Với DTO v4 không tương thích DTO v3:

~~~text
Release A: đọc/ghi course-public:v3:...
Release B: đọc/ghi course-public:v4:...
Rollout:  cả hai phiên bản có thể cùng tồn tại trong lúc chuyển.
Cleanup:  v3 tự hết TTL nếu mọi writer v3 đã ngừng.
~~~

Nếu rollback B → A cần chắc rằng v3 còn hợp lệ hoặc A có thể đọc nguồn để nạp lại; **không** trông chờ Redis vẫn giữ mọi key v3. Tránh quét `KEYS course:*` và xóa rộng trong lúc hệ đang chạy.

## 19. Observability tách khỏi business policy

Không muốn domain code chứa những dòng:

~~~java
redisCommandTimer.record(...);
micrometerCounter.increment("cache_hit_" + courseId);
~~~

Adapter có thể ghi nhận latency/bytes/errors/cache outcomes; application có thể đo **source avoidance, freshness violations** và chính sách bypass/veto. Mọi metric cần một mẫu số/đơn vị rõ.

| Metric | Thuộc trách nhiệm | Tác dụng |
| --- | --- | --- |
| `cache_lookup_total` hit/miss/error | Adapter | Đánh giá hiệu quả cache |
| `cache_put_total`/failure | Adapter | Kiểm tra đường ghi |
| `cache_operation_duration_seconds` | Adapter | Redis/Caffeine latency |
| `cache_payload_bytes` | Adapter | Big key và serialization |
| `cache_l1_eviction_total` | Adapter Caffeine | Dung lượng heap/TTL |
| `redis_memory_used_bytes` | Infrastructure | Capacity/eviction |
| `redis_timeout_total` | Adapter | Network/cluster issue |
| `cache_eligibility_total` | Application/policy | Có bao nhiêu request được cache |
| `cache_bypass_total` | Application/policy | Strong read/bypass |
| `cache_stale_response_total` | Application/SLO | Có vi phạm freshness? |
| `stale_fill_rejected_total` | Publish adapter | Có loader cũ đến sau update? |
| `db_source_reads_total` | Source adapter | Cache có giảm tải nguồn? |
| `api_request_duration_seconds` | HTTP/application | p50/p95/p99 thực |
| `invalidation_lag_seconds` | Event pipeline | Commit → bản cache hết hợp lệ |

Tên metric là **minh họa**, không khẳng định Spring/Caffeine/Redis tự phát mọi chỉ số. Ví dụ `recordStats()` chỉ hỗ trợ một phần metric của Caffeine; số lần bypass theo policy và stale-fill rejects thường phải instrument riêng.

### 19.1. Tránh metric cardinality cao

Không tạo một label cho từng courseId/tenantId/userId/key. Dùng cache name, tier, operation, outcome, size bucket; khi debug hot key, dùng sampling có quyền truy cập phù hợp và không log token/PII.

### 19.2. Đánh giá tổng thể, không chỉ hit ratio

Giả sử:

~~~text
10.000 GET/s, hit ratio 95% -> xấp xỉ 500 source reads/s
10.000 GET/s, hit ratio 50% -> xấp xỉ 5.000 source reads/s
~~~

Đó là phép tính minh họa nếu mỗi miss đi nguồn; thực tế còn L1/L2, coalescing, negative cache và retries. Khi tắt Redis vì sự cố, cần tính nguồn có chịu được mức tăng miss hay không; một “fallback thành công” ở API có thể là overload ở DB.

## 20. Cách test ranh giới mà không cần Redis trong unit test

Domain policy và application flow nên có **unit tests không cần Spring context/Redis**. Ví dụ fake cache:

~~~java
final class FakeCourseCache implements CourseCachePort {
    private final Map<String, CachedCourse> values = new HashMap<>();
    int findCalls;
    int putCalls;

    @Override
    public Optional<CachedCourse> find(CourseQuery q) {
        findCalls++;
        return Optional.ofNullable(values.get(key(q)));
    }

    @Override
    public void put(CourseQuery q, CachedCourse value, Instant deadline) {
        putCalls++;
        values.put(key(q), value);
    }

    @Override
    public void invalidate(long tenantId, long courseId) {
        // Test chỉ một projection: cần enumerate đúng keys theo contract.
    }
}
~~~

Đây là pseudo-implementation; method `key(q)` và invalidate phải được bổ sung để fake phục vụ test thực. Quan trọng là **test business không cần khởi động Redis**.

### 20.1. Ví dụ assertions về policy

~~~text
Given: query.requiredMinVersion = 43
Then:  mayUseCache(query) = false
And:   source port được gọi với requiredMinVersion = 43

Given: cached sourceVersion=42, hardExpiresAt=10:02
When:  now=10:03
Then:  mayServe(...) = false

Given: cached sourceVersion=44, hardExpiresAt=10:02
When:  now=10:01 và request yêu cầu minVersion=43
Then:  mayServe(...) có thể true nếu mọi policy khác thỏa
~~~

Dùng `Clock.fixed` trong Java test thay vì `Thread.sleep` để kiểm tra deadline ổn định. Nếu policy đã chỉ cho cache khi minVersion null, test case thứ ba chỉ kiểm chứng **predicate mayServe** chứ không có nghĩa application sẽ lookup khi minVersion khác null.

### 20.2. Test authorization trên hit

~~~text
Arrange: fake cache có entry public/private theo scope.
Act: user không có quyền gọi read(query) và cache sẽ hit.
Assert: auth.checkCanRead chạy, request bị từ chối;
        cached value không bị trả ra.
~~~

Đây là test quan trọng hơn việc xem Redis GET có nhanh hay không. Với Spring Cache facade, authorization phải nằm trước facade được cache.

## 21. Integration test Spring và provider thật

Một lớp kiểm thử riêng xác nhận wiring:

~~~java
@SpringBootTest
class CourseCacheWiringTest {
    @Autowired
    @Qualifier("courseLocalCacheManager")
    CacheManager localManager;

    @Test
    void localCacheIsConfigured() {
        assertNotNull(localManager.getCache("coursePublicLocalV4"));
    }
}
~~~

Ví dụ cần import JUnit 5/Spring Test và bean thực; không kiểm tra Redis bằng fake nếu mục tiêu là semantics Redis. Dùng môi trường Redis dành riêng cho test hoặc Testcontainers theo cấu hình dự án, không chạy test `clear()` trên shared production cache.

### 21.1. Test Redis TTL và serialization

~~~text
1. PUT entry có hardExpiresAt gần và config Redis TTL dài hơn.
2. Đọc PTTL trên một key test cô lập; TTL phải dương, không vượt
   giới hạn còn lại trong sai số phù hợp.
3. GET qua adapter, verify sourceVersion/tenant/locale/schemaVersion.
4. Thử payload schema cũ, codec error, Redis timeout và key đã expired.
5. Xác nhận lỗi Redis không bị chuyển thành confirmed NOT_FOUND.
~~~

`PTTL` là thời gian còn lại đo sau thời gian đã trôi qua; không assert chính xác số mili giây ban đầu. Khi cần cập nhật value và TTL cùng lúc, xác nhận adapter dùng một Redis SET với EX/PX/Duration chứ không SET rồi EXPIRE riêng.

### 21.2. Test Caffeine size/expiry

Với Caffeine, có thể kiểm thử bằng fake ticker phù hợp API version để không đợi thời gian thật. Kiểm tra eviction, source load count, concurrency và L1 TTL không vượt hard deadline của envelope. Không biến `maximumSize(20000)` thành giả định “chỉ dùng tối đa X MB heap”.

### 21.3. Test Spring proxy

Nếu dùng annotation, phải gọi method **qua bean Spring**; `this.cachedMethod()` trong cùng bean thường bypass cache interceptor. Test gọi hai lần cùng key và đếm source calls để phát hiện proxy/caching manager cấu hình sai.

## 22. Ma trận kiểm thử correctness và resilience

| Ca | Tạo điều kiện | Kỳ vọng |
| --- | --- | --- |
| Domain test không Redis | Fake cache + fixed clock | Policy chạy độc lập Spring |
| Cấu hình local | L1 manager bean | Đúng name, max size, expiry |
| Cấu hình Redis | Redis manager bean | TTL/serializer/prefix đúng |
| Multiple CacheManagers | Caffeine + Redis cùng app | Qualifier/resolver được chọn đúng |
| Cache key tenant | Hai tenant cùng courseId | Không chia sẻ nhầm value |
| Locale/projection | Cùng course khác locale | Representation tách biệt |
| Authorization trên hit | Cache có entry, user mất quyền | Auth vẫn được thực hiện |
| Read-your-writes | Client cần minVersion=43 | Bypass/validate cache, nguồn đủ mới |
| Hard deadline | L2 cũ, L1 mới nạp | Không gia hạn tuổi nguồn |
| Negative cache | Source confirmed not found | TTL riêng và invalidation khi CREATE |
| Redis timeout | L2 unavailable | Không biến thành domain NOT_FOUND |
| Redis mass outage | Tất cả instance bypass | DB bulkhead/concurrency limit |
| Caffeine eviction | Working set vượt maxSize | Cache miss bình thường, nguồn an toàn |
| Hot key burst | 100 requests cùng key | Coalescing/source load budget |
| Multiple JVM | Nhiều L1 miss cùng lúc | Không nhầm local single-flight với distributed |
| SourceVersion race | Loader A v41, commit v42 | Fencing chặn stale fill |
| Redis empty after DEL | Loader cũ đến muộn | Generation/minVersion bảo vệ |
| DB rollback | CachePut trước commit | Không lộ data chưa commit |
| After-commit event delay | Outbox consumer chậm | Có lag metric và freshness policy |
| Duplicate event | Event delivered twice | Invalidation idempotent |
| Self-invocation | this.cachedMethod() | Test nhận ra proxy bị bypass |
| Schema rolling deploy | v3/v4 chạy đồng thời | Không deserialize sai format |
| Toggle cache off | Feature flag disabled | Dùng nguồn đúng, không bùng DB |
| Big key | Result DTO rất lớn | Admission/size policy và QPS được đo |
| Redis Cluster reshard | Slot owner đổi | Client xử lý redirect, bounded retry |
| Permission revoke | L1+L2 còn ALLOWED cũ | Không serve trái security SLO |

### 22.1. Test race cần hai luồng thật

Một unit test chỉ mock `repository.load()` trả v41 rồi v42 **chưa chứng minh** race qua transaction DB/cache. Đặt barrier giữa lúc loader đọc snapshot và lúc publish; writer commit và invalidate giữa hai thời điểm, sau đó thả loader. Assert cache cuối cùng không trả value trái required version.

### 22.2. Không coi fixture fake là provider contract

Fake cache có thể lưu null hoặc put tức thời, trong khi RedisCacheManager có serializer, TTL, transaction awareness và network error; Caffeine có eviction/in-flight coalescing. Test từng semantics quan trọng trên **provider thực**.

## 23. Khi nào chọn annotation, khi nào chọn port?

| Bối cảnh | `@Cacheable` facade | Explicit cache port/service |
| --- | --- | --- |
| Public lookup đơn giản, TTL cố định | **Phù hợp** | Có thể quá nặng |
| Chỉ cần cache result khác null | `unless` gọn | Không bắt buộc |
| Read-your-writes theo minVersion | Có thể bypass bằng condition | **Rõ ràng hơn** khi logic nhiều bước |
| Multiple tiers L1/L2 | Annotation đơn lẻ không đủ | **Phù hợp** với decorator |
| TTL per-result/hard deadline | Phụ thuộc provider/custom | **Rõ ràng hơn** |
| Version fence/stale fill | Không đủ một annotation | **Cần protocol tường minh** |
| Cache stampede xuyên JVM | sync=true không đủ | Có thể phối hợp lease/bulkhead |
| Domain test độc lập framework | Annotation ở facade vẫn ổn | **Dễ test rõ ràng** |
| Authorization nhạy cảm | Phải đặt ngoài cache facade | **Thường phù hợp** để kiểm soát hit |
| Migration Redis ↔ Caffeine | Đổi CacheManager có thể đủ | Đổi adapter/DI rõ ràng |

Đây là công cụ chọn cách thiết kế, không có một mô hình duy nhất đúng. **Tối giản khi đơn giản, tường minh khi consistency và concurrency phức tạp.**

## 24. Bài tập tình huống: tách Spring Service đang phụ thuộc Redis

Nền tảng học trực tuyến có:

- 8 Spring Boot instances; mỗi JVM có Caffeine L1, Redis Cluster làm L2.
- PostgreSQL primary/replica; API metadata public nhận 12.000 GET/s.
- TTL Redis 120 giây, L1 30 giây; nghiệp vụ yêu cầu **tuổi bản sao tối đa 120 giây tính từ nguồn**.
- Một số request có `requiredMinVersion` sau khi admin cập nhật.
- Một số endpoint trả permission-dependent DTO; quyền có thể bị thu hồi ngay.
- Cache-aside hiện nằm trong `CourseService` với `StringRedisTemplate`, dùng key `course:{id}` và `SET` rồi `EXPIRE`.
- Sau DB commit, code tự `redis.delete("course:" + id)`; chưa phát event tới các JVM L1.

Nhóm muốn thay mọi thứ bằng `@Cacheable(cacheNames="course")` trên chính method `CourseService.read()` và chỉ cấu hình:

~~~yaml
spring:
  cache:
    type: redis
  data:
    redis:
      timeout: 200ms
~~~

Họ cho rằng như vậy đã “tách hạ tầng khỏi nghiệp vụ”, nên không cần thay key, không cần sourceVersion hoặc invalidation xuyên JVM.

**Câu hỏi:**

1. Nêu ít nhất sáu vấn đề của thiết kế ban đầu và phương án thay thế.
2. Những quyết định nào thuộc domain policy, application và Redis/Caffeine infrastructure?
3. Thiết kế `CourseCachePort` có thể được test độc lập Redis thế nào?
4. Key nào phù hợp cho public metadata theo tenant/locale/schema? Permission DTO có nên dùng cùng key không?
5. Nếu L1 nạp từ Redis khi value đã 110 giây tuổi, TTL L1 còn tối đa bao lâu?
6. Vì sao `@Cacheable` trên method có authorization ở bên trong có thể gây lộ dữ liệu?
7. Request cần `requiredMinVersion=43` có thể được xử lý bằng condition hay port như thế nào?
8. Lý do một Redis CacheManager và Caffeine CacheManager không tự tạo pipeline hai tầng?
9. Nếu writer commit v43 rồi loader cũ đọc replica v42, vì sao Redis DEL không đủ?
10. Khi Redis outage, tại sao fallback trực tiếp tất cả 12.000 GET/s về DB là nguy hiểm?
11. Đề xuất checklist rollout, tám metric và sáu test để chứng minh thay đổi đúng.

### 24.1. Gợi ý lời giải

**1.** Key thiếu tenant/locale, auth có thể bị bỏ qua trên hit, Redis API trộn trong service, TTL SET+EXPIRE không nguyên tử, sourceVersion không được xét, L1 không được invalidate, replica lag gây stale fill, provider errors/fallback không có budget. Thêm annotation đơn lẻ không sửa các contract này.

**2.** Domain: freshness, quyền, điều kiện nhận result; application: luồng read/put/invalidate, requiredMinVersion, coordination; infrastructure: Redis/Caffeine beans, serializer, TTL vật lý, maxSize, connection timeout, retry/metrics.

**3.** Port trả `Optional<CachedCourse>` có `find/put/invalidate`; unit test policy dùng fake cache + fixed clock, còn Redis/Caffeine semantics được test riêng bằng provider thật.

**4.** Ví dụ `course-public:v4:tenant=17:locale=vi:id=735`. Không dùng chung với private/permission-sensitive view; luôn kiểm tra quyền ở đường chạy kể cả hit.

**5.** Còn **tối đa 10 giây** theo hard age 120 giây, có thể ít hơn do clock/TTL provider. Đặt L1 TTL 30 giây mà không cap sẽ vượt deadline.

**6.** Cache hit làm Spring bỏ qua method; authorization đặt trong method bị bỏ qua. Đặt auth trước facade/port, không cache shared permission results khi không có freshness phù hợp.

**7.** Với annotation đơn giản, `condition="#requiredMinVersion == null"` bypass eventual cache; source phải đáp ứng version. Với port, `mayUseCache`/`mayServe` kết hợp source routing và minVersion rõ ràng.

**8.** Hai CacheManager beans không tự compose lookup/write-through L1→L2. Cần decorator hoặc cache implementation có flow/TTL/invalidation.

**9.** DEL làm key trống; loader cũ vẫn có thể SET v42 với TTL mới sau invalidation. Cần version/generation fencing, đọc nguồn đủ mới và conditional publish.

**10.** Cache outage có thể biến 12.000 GET/s thành DB reads/s, vượt connection pool/CPU. Cần bulkhead, deadline, bounded concurrency và fail policy theo nghiệp vụ.

**11.** Metric: L1/L2 hit/miss, source loads, Redis RTT/errors, payload bytes, API p95/p99, DB pool wait/QPS, stale response, invalidation lag, rejected stale fill. Test: tenant isolation, auth on hit, hard deadline, minVersion, Redis outage, multi-JVM L1 invalidation, DB rollback, replica lag, stale fill, Spring proxy, schema migration.

## 25. Checklist trước khi tách cấu hình hạ tầng cache

~~~text
Domain đã định nghĩa dữ liệu nào được phép cache và mức độ mới chưa?
Redis TTL/TTL L1 có được cap theo hard business deadline không?
Business service còn import RedisTemplate/Caffeine mà không cần thiết không?
Cache port có mô tả ý định nghiệp vụ thay vì Redis commands không?
Domain policy có unit test không cần Spring context/Redis không?
Cache key đã chứa tenant, locale, projection, schema version chưa?
Authorization có chạy trên cả cache hit và cache miss không?
Permission decision có freshness/security SLO riêng không?
Đã phân biệt NOT_FOUND, cache miss và lỗi cache/source chưa?
Adapter có serialize value kèm sourceVersion/loadedAt/hardExpiresAt không?
Redis put có value+TTL nguyên tử và tránh TTL zero/negative không?
Đường cache put có version/generation fence nếu yêu cầu không?
Loader từ replica cũ có thể ghi sau DB commit/invalidate không?
Source adapter có biết cách đáp ứng requiredMinVersion/commit watermark không?
Caffeine L1 có giữ hard freshness khi nạp từ Redis L2 không?
Redis DEL có cần fan-out tới toàn bộ L1 instances không?
DB transaction và cache invalidation có after-commit/outbox phù hợp không?
Consumer invalidation có idempotent và retry/dead-letter/reconciliation không?
@Cacheable có nằm ở facade phù hợp, không bỏ qua authorization không?
Spring self-invocation có bypass caching interceptor không?
@Cacheable sync=true có xung đột unless trong cấu hình không?
CacheManager/CacheResolver có chọn đúng Caffeine hay Redis không?
CompositeCacheManager có bị hiểu nhầm thành multi-tier cache không?
ConfigurationProperties có validate TTL, maxSize và timeout không?
Secrets/TLS/Redis endpoints có tách khỏi source code không?
Có kế hoạch schema-version và rolling deployment/rollback không?
Cache feature flag disabled có làm DB quá tải hoặc sai consistency không?
TTL mới có được áp dụng hồi tố cho key cũ hay cần migration không?
Metrics có hit/miss, bypass, stale, Redis RTT, DB QPS, API p99 không?
Metrics/log có tránh full-key userId/tenant high-cardinality không?
Đã test domain fake, Redis integration và Caffeine TTL/eviction chưa?
Đã test authorization-hit, replica lag, stale fill và multi-JVM chưa?
Đã xác định source capacity, bulkhead và circuit breaker khi outage chưa?
Rollout có canary, baseline, abort thresholds và trách nhiệm ownership chưa?
~~~

**Ghi nhớ:** **Tách hạ tầng cache khỏi nghiệp vụ** không chỉ là chuyển Redis host/TTL vào `application.yml`. Domain phải sở hữu **quy tắc về quyền, tính đúng đắn và độ mới**; application điều phối **khi nào đọc nguồn, nhận cache, publish hoặc invalidate**; Spring/Caffeine/Redis adapter xử lý **key encoding, serializer, TTL vật lý, maxSize, connection, retry và metrics**. `@Cacheable` phù hợp cho trường hợp đơn giản, còn **cache port/decorator tường minh** phù hợp khi cần multi-tier, sourceVersion, hard deadline, failure policy và concurrency. Kiến trúc tốt cho phép đổi provider mà không đổi kết quả nghiệp vụ, nhưng vẫn đòi **cache key đúng phạm vi, invalidation theo commit, chống stale fill, hạn chế cache stampede và đo p95/p99 cùng tải nguồn**.
