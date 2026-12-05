# Vai trò Redis trong kiến trúc cache từ xa

## 1. Vì sao cần một cache nằm ngoài tiến trình ứng dụng?

Trong module **DATA_CACHING**, mục tiêu là giảm độ trễ và tải nguồn dữ liệu nhưng vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Khi một dịch vụ Spring Boot chạy trên nhiều JVM, mỗi tiến trình có thể tạo cache local bằng Caffeine. Cache này rất nhanh, nhưng dữ liệu và trạng thái của nó **chỉ thuộc JVM đang giữ cache**.

Giả sử một hệ thống thương mại điện tử có bốn instance API và database lưu thông tin sản phẩm:

~~~text
                +------------------------+
User requests --| Load balancer          |
                +------------------------+
                    |     |     |     |
                   JVM A JVM B JVM C JVM D
                    |     |     |     |
                    +-----+-----+-----+
                              |
                         Database
~~~

Nếu mỗi JVM có một cache local trống sau triển khai, cùng sản phẩm 42 có thể bị đọc từ DB nhiều lần. Một bản cập nhật trên JVM A cũng không tự làm mất hiệu lực bản sao trên JVM B, C và D.

**Redis** bổ sung một tầng cache truy cập qua mạng, nằm ngoài vòng đời của từng tiến trình ứng dụng. Nhiều JVM có thể dùng chung bộ key/value trong Redis, giảm đọc DB lặp lại và giảm sự phụ thuộc vào cache RAM của từng instance.

~~~mermaid
flowchart TD
    U[Người dùng] --> LB[Load balancer]
    LB --> A[Spring Boot JVM A]
    LB --> B[Spring Boot JVM B]
    LB --> C[Spring Boot JVM C]
    A --> R[(Redis cache dùng chung)]
    B --> R
    C --> R
    R -. Miss .-> DB[(Database nguồn)]
    A -. Nạp dữ liệu khi miss .-> DB
    B -. Nạp dữ liệu khi miss .-> DB
    C -. Nạp dữ liệu khi miss .-> DB
~~~

Sơ đồ mang tính khái niệm: Redis không tự truy vấn DB khi `GET` bị miss. **Ứng dụng** hoặc một tầng dịch vụ cache có nhiệm vụ đọc nguồn, ghi lại cache và kiểm soát invalidation.

### Mục tiêu bài học

Sau bài này, bạn có thể:

1. Nêu được Redis giải quyết vấn đề gì trong hệ thống **nhiều instance** và tại sao khác Caffeine local.
2. Thiết kế đường đọc/ghi **cache-aside** với Redis và database là nguồn chính thức.
3. Chọn cache key, payload, TTL, eviction và serialization phù hợp với tenant, locale, phiên bản dữ liệu.
4. Dùng Redis trong **Spring Cache** mà không nhầm `@Cacheable` với transaction hoặc consistency.
5. Hiểu chi phí network RTT, Redis Cluster/replication/failover và khả năng mất kết nối.
6. Áp dụng invalidation sau commit, chống cache stampede và tránh loader cũ ghi lại dữ liệu sai.
7. Đo hit/miss, latency p95/p99, Redis memory, DB QPS và chi phí để quyết định dùng Redis có thực sự có lợi.

## 2. Redis đứng ở đâu trong hệ phân cấp cache?

Redis là kho dữ liệu **in-memory network service** cung cấp cấu trúc dữ liệu và các thao tác qua giao thức mạng. Khi dùng Redis làm cache, hệ thống thường mong đợi truy cập nhanh hơn database hoặc một dịch vụ nguồn đắt tiền. Nhưng Redis **không nằm trong heap JVM** và một lệnh Redis vẫn phải đi qua client, kết nối mạng, xử lý tại server và nhận phản hồi.

| Tiêu chí | Caffeine L1 trong JVM | Redis cache từ xa | Database nguồn |
| --- | --- | --- | --- |
| Phạm vi chia sẻ | Một JVM/process | Nhiều process và service được phân quyền | Nguồn chính thức của dữ liệu |
| Chi phí đọc điển hình | Truy cập RAM local | RTT mạng + serialize/deserialize + Redis | Network + query/storage/transaction |
| Vòng đời | Tắt JVM thì mất nội dung local | Độc lập với JVM ứng dụng; phụ thuộc Redis deployment | Theo chính sách durability của DB |
| Giới hạn dung lượng | Heap và `maximumSize/maximumWeight` | `maxmemory`, eviction policy, quota ứng dụng | Storage và tài nguyên DB |
| Invalidation | Phải xóa từng cache local | Một thay đổi Redis nhìn thấy từ các client truy cập cùng key | Cập nhật dữ liệu qua transaction |
| Điểm yếu nổi bật | Nhân bản RAM, nhiều bản stale ở các JVM | RTT, lỗi mạng, failover, cache stampede | Đắt ở tải đọc lớn, query latency |
| Vai trò thường dùng | Near-cache của hot key | Shared L2 hoặc cache từ xa chính | Source of truth |

Redis có thể là **cache duy nhất** giữa API và database, hoặc **L2** phía sau Caffeine L1. Không phải mọi hệ thống đều cần cả hai tầng. Nếu Redis hit nhanh và traffic vừa phải, thêm Caffeine có thể làm tăng chi phí đồng bộ, heap và stale risk mà lợi ích không đủ lớn.

### 2.1. Redis là shared cache, không mặc định là nguồn sự thật

Sơ đồ cache-aside chuẩn:

~~~text
Client -> Spring Boot -> Redis GET(key)
                         |
               +---------+---------+
               |                   |
              HIT                 MISS
               |                   |
           Trả value          Đọc database
                                   |
                             Redis SET key TTL
                                   |
                               Trả value
~~~

Lệnh `GET` trên Redis trả **giá trị đã được ứng dụng lưu**; nó không biết truy vấn SQL nào tạo ra giá trị đó. Nếu Redis mất entry do TTL, eviction hoặc restart, ứng dụng phải **tải lại** từ nguồn đủ tin cậy.

**Không đưa duy nhất bản sao quan trọng vào Redis cache** rồi kỳ vọng luôn phục hồi được. Redis có khả năng persistence và replication theo cấu hình, nhưng vai trò “cache có thể mất” khác vai trò “primary database”; chọn mục tiêu durability phù hợp với loại dữ liệu.

### 2.2. Khi nào Redis đặc biệt hữu ích?

- Nhiều JVM cùng đọc một tập key hot và bạn muốn chia sẻ kết quả.
- Query DB hoặc API downstream đắt hơn đáng kể một Redis read.
- Response có thể cache theo một **cache key đúng phạm vi**, với TTL/điều kiện invalidation rõ ràng.
- Cache cần tồn tại qua rolling restart của các instance ứng dụng.
- Nhu cầu scale ứng dụng làm tổng heap local quá lớn hoặc gây duplicate DB load.

Redis **không mặc nhiên cải thiện mọi endpoint**. Nếu query nguồn rất rẻ, mạng tới Redis xa hoặc payload lớn, một Redis round trip cộng codec có thể không đáng lợi ích. Cần benchmark chứ không chỉ dựa vào tên công nghệ.

## 3. Cache-aside với Redis: đường đọc và ba loại kết quả

### 3.1. Đường đọc chi tiết

~~~mermaid
sequenceDiagram
    participant API as Spring Boot
    participant R as Redis
    participant DB as Database
    API->>R: GET product-card:t17:42
    alt Cache hit
        R-->>API: ProductCard đã serialize
        API->>API: Decode, kiểm tra ngữ cảnh nếu cần
    else Cache miss
        R-->>API: nil
        API->>DB: SELECT product 42, tenant t17
        DB-->>API: ProductCard rev 11
        API->>R: SET key value EX 120
        R-->>API: OK
    end
~~~

Nên phân biệt ít nhất:

| Kết quả | Ý nghĩa | Hành vi |
| --- | --- | --- |
| **HIT** | Redis có value và hợp đồng cho phép sử dụng | Decode/validate, trả value |
| **MISS** | Key không tồn tại, hết hạn hoặc đã bị loại | Đọc nguồn, thử populate, trả kết quả |
| **ERROR/TIMEOUT** | Redis không trả lời đáng tin cậy | Áp timeout/circuit breaker, giới hạn fallback |
| **STALE/INVALID** | Value còn trong Redis nhưng không đủ mới hoặc sai schema/scope | Bỏ qua, invalidate hoặc refresh theo chính sách |

**Redis GET thành công không chứng minh value đúng với database hiện tại.** Độ mới phụ thuộc TTL, đường invalidation, revision, replication và source consistency.

### 3.2. Một cache miss không nhất thiết là lỗi

Một key chưa từng được đọc hoặc vừa expired nên trả MISS là bình thường. Vấn đề nằm ở **tỷ lệ miss, chi phí nạp nguồn và burst**. Nếu 200 request cùng miss một hot key sau eviction, chúng có thể tạo 200 lần query DB nếu không gộp loader.

Vì vậy, đánh giá Redis cache bằng **cache hit rate + DB QPS + API p95/p99 + freshness**, không tối đa hit rate bằng mọi giá.

### 3.3. Xử lý dữ liệu không tồn tại

Nếu `SELECT` trả “không có sản phẩm”, ứng dụng có thể:

- Không cache: mỗi request invalid ID lại gọi DB.
- **Negative caching** bằng một marker riêng trong TTL ngắn, ví dụ “NOT_FOUND”.
- Ghi null/empty value theo hợp đồng thư viện.

Negative caching có lợi khi ID không tồn tại được yêu cầu nhiều, nhưng cần tránh biến **NOT_FOUND** của tenant A thành kết quả cho tenant B. Khi sản phẩm mới được tạo, phải invalidate marker liên quan. Không cache lỗi 500/timeouts như thể đó là một NOT_FOUND hợp lệ.

## 4. Đường ghi: database là nguồn chính, Redis phải theo kịp

Ví dụ writer cập nhật sản phẩm:

~~~text
BEGIN DB transaction
  UPDATE products
  SET name = "Bàn phím B", revision = revision + 1
  WHERE tenant_id = "t17" AND id = 42
COMMIT SUCCESS

Sau commit:
  DEL product-card:v2:t17:42
  invalidate category/search projections phụ thuộc
~~~

**Evict sau commit** tránh việc một request miss trong lúc transaction chưa commit rồi nạp bản cũ trở lại. Tuy nhiên, **commit và DEL là hai thao tác ở hai hệ thống khác nhau**, không tự nằm trong một transaction nguyên tử.

### 4.1. Vì sao xóa cache sau commit vẫn chưa đủ trong mọi race?

Một reader có thể:

~~~text
R1: Redis GET -> MISS
R1: DB SELECT -> rev10; tạm dừng
W1: DB COMMIT -> rev11
W1: Redis DEL key -> thành công
R1: Redis SET key rev10 -> cache bị hồi sinh bản cũ
~~~

Đây là **stale-fill race**. Với dữ liệu có freshness yêu cầu nghiêm, dùng **cache generation/revision guard**, versioned key hoặc compare-and-set có điều kiện ở nơi chia sẻ; không để loader cũ `SET` vô điều kiện sau invalidation.

Eviction/TTL giảm thời gian giữ bản cũ nhưng không tự chặn stale-fill. Cần tính cả trường hợp **DB replica lag**: loader khởi động sau generation mới vẫn có thể đọc revision cũ từ replica.

### 4.2. Khi writer crash giữa commit và invalidation

~~~text
DB COMMIT rev11 -> thành công
JVM crash
Redis DEL chưa chạy
~~~

Redis có thể tiếp tục chứa rev10. Nếu tính đúng đắn yêu cầu invalidation không mất, cân nhắc **transactional outbox**: ghi thay đổi DB và event trong cùng transaction, relay/CDC phát event bền vững, consumer retry và áp dụng invalidation idempotent. Outbox không làm DB và Redis trở thành một transaction nguyên tử; cần theo dõi **commit-to-invalidation lag**.

Với thông tin có quyền truy cập đã thu hồi, giá chốt giao dịch hoặc tồn kho quyết định đơn hàng, đôi khi phải dùng nguồn/trạng thái authoritative trực tiếp thay vì tin một cache bất đồng bộ.

## 5. Thiết kế cache key: tránh cache trùng và rò dữ liệu

Redis không hiểu ngữ nghĩa của `product 42`, `tenant t17`, `locale vi-VN` hay quyền truy cập. Ứng dụng phải tự thiết kế key ổn định và đủ các chiều làm value khác đi.

Một mẫu:

~~~text
<application>:<cache-name>:<schema-version>:<scope>:<identifier>:<variant>

shop:product-card:v2:tenant=t17:id=42:lang=vi-VN
shop:category-list:v2:tenant=t17:category=7:sort=newest:page=0
~~~

**Tính chất của key tốt:**

1. **Không va chạm giữa tenant:** cùng product ID ở hai tenant không chia sẻ value.
2. **Chứa ngữ cảnh thực sự ảnh hưởng response:** locale, currency, feature variant, permission context nếu projection phụ thuộc chúng.
3. **Không chứa entropy vô ích:** timestamp, traceId hoặc random nonce trên mỗi request làm hit rate gần 0.
4. **Không lộ thông tin nhạy cảm:** tránh JWT, email, token trong key/log; canonicalize ID.
5. **Có schema version khi thay cấu trúc value:** deploy mới không deserialize nhầm payload cũ.
6. **Cân nhắc cardinality:** page/filter tùy ý có thể tạo rất nhiều key và chiếm dung lượng.
7. **Có đường invalidation:** biết key chi tiết và nhóm danh sách/search nào chịu ảnh hưởng khi dữ liệu đổi.

Redis có các key dạng binary-safe; quy ước dễ quan sát bằng chuỗi là thiết kế của ứng dụng. `SCAN` có thể hỗ trợ kiểm tra dần trong vận hành, nhưng không nên dùng `KEYS *` trên Redis lớn để quét rồi invalidate tràn lan; có thể gây block và tăng load.

### 5.1. Key dài cũng có chi phí

Nếu 1 triệu entry có key dài 200 byte thay vì 60 byte, riêng phần key thô đã chênh:

~~~text
1.000.000 × (200 - 60) bytes
    = 140.000.000 bytes
    ≈ 133,5 MiB
~~~

Đây **chưa tính** Redis metadata/allocator. Đừng rút gọn key bằng cách bỏ tenant hoặc version bắt buộc chỉ để tiết kiệm RAM. Nên chuẩn hóa các phần thừa, giữ key có ý nghĩa và đo thực tế.

## 6. TTL, expiration và eviction: ba quyết định khác nhau

### 6.1. TTL giới hạn thời gian sống của entry

Ví dụ:

~~~redis
SET shop:product-card:v2:t17:42 "{\"name\":\"Bàn phím A\",\"revision\":10}" EX 120
TTL shop:product-card:v2:t17:42
GET shop:product-card:v2:t17:42
~~~

`EX 120` chỉ định TTL 120 giây kể từ lần SET đó. `TTL` trả thời gian còn lại tính bằng giây (có giá trị đặc biệt cho key không tồn tại hoặc không có expiration). Redis có thể xóa entry hết hạn theo cơ chế chủ động và thụ động; một key hết hạn có thể chưa giải phóng vật lý ngay nhưng không nên được phục vụ như dữ liệu còn hạn.

Không suy rằng “TTL 120 giây” có nghĩa value được cập nhật sau tối đa 120 giây kể từ **DB commit** trong mọi trường hợp: loader có thể đọc replica cũ, sự kiện invalidation có thể mất và một value cũ có thể bị ghi muộn sau evict rồi bắt đầu TTL mới.

### 6.2. Expiration và eviction không giống nhau

| Cơ chế | Nguyên nhân | Hệ quả |
| --- | --- | --- |
| **Expiration** | TTL kết thúc | Key không được phục vụ; có thể load lại |
| **Eviction** | Redis cần bộ nhớ theo `maxmemory-policy` | Key bị loại dù TTL còn |
| **Invalidation** | Ứng dụng biết dữ liệu nguồn thay đổi | Xóa/version hóa key phụ thuộc |
| **Refresh** | Ứng dụng chủ động nạp bản mới | Có thể thay entry/TTL khi nạp thành công |

Một key hot có thể bị evicted sớm khi Redis thiếu RAM. Một key còn TTL 1 giờ vẫn có thể stale ngay khi DB đổi. Không dùng eviction để thay thế invalidation.

### 6.3. `maxmemory` và chính sách eviction

Một cấu hình minh họa cho **Redis instance chuyên dùng làm cache**:

~~~conf
maxmemory 512mb
maxmemory-policy allkeys-lru
~~~

Một số policy thường gặp:

| Policy | Ý nghĩa khái quát | Khi nào cân nhắc |
| --- | --- | --- |
| `allkeys-lru` | Chọn key theo cách gần đúng LRU trong toàn bộ key | Cache thuần, key truy cập không đồng đều |
| `allkeys-lfu` | Xét tần suất truy cập gần đúng | Hot set lặp lại theo thời gian |
| `volatile-lru` | Chỉ cân nhắc các key có TTL | Redis trộn dữ liệu có và không có TTL, cần hiểu rủi ro |
| `volatile-ttl` | Ưu tiên key có thời gian hết hạn sớm hơn trong tập có TTL | Khi policy phù hợp việc hy sinh key gần hạn |
| `noeviction` | Không tự loại key để chừa chỗ cho ghi mới | Khi không thể chấp nhận evict, phải xử lý write error |

Redis eviction là chính sách gần đúng/triển khai theo phiên bản; không nên giả định `allkeys-lru` chọn **đúng key lâu không dùng nhất** tuyệt đối. Redis `maxmemory` cũng **không phải giới hạn RSS/container cứng**: allocator fragmentation, replication/AOF buffers và các cấu trúc khác cần headroom.

Nếu Redis đang lưu cả dữ liệu **không được phép mất** lẫn cache có thể evict, cần tách trách nhiệm/instance hoặc đặt policy phù hợp; không đổi `allkeys-lru` tùy tiện trên Redis đang được dùng làm persistence.

### 6.4. Jitter khi nhiều key được tạo cùng lúc

Nếu 50.000 key đều được SET TTL đúng 120 giây trong một đợt preload, chúng có thể hết hạn gần đồng thời. Thêm **TTL jitter** có kiểm soát giúp dàn trải thời điểm miss:

~~~text
TTL hiệu dụng = TTL cơ sở ± jitter
Ví dụ TTL cơ sở 120 giây, jitter tối đa 10 giây.
~~~

Nhưng không được kéo dài TTL vượt **freshness bound**. Với ràng buộc cứng 120 giây, có thể chỉ giảm TTL ngẫu nhiên thay vì tăng. Jitter không ngăn stampede trên **một hot key duy nhất**.

## 7. Dạng dữ liệu và serialization: tối ưu key/value đúng chỗ

Redis hỗ trợ String, Hash, List, Set, Sorted Set và các cấu trúc khác. Khi dùng làm cache ứng dụng, không nhất thiết mọi dữ liệu phải lưu JSON String; chọn cách biểu diễn theo **access pattern, atomicity, payload size, TTL và chi phí cập nhật**.

| Dạng Redis | Ví dụ | Lợi ích | Cần chú ý |
| --- | --- | --- | --- |
| String | Serialized `ProductCard` | Đọc/ghi toàn DTO đơn giản; SET với TTL | Thay một field có thể phải ghi lại payload |
| Hash | Các field `name`, `revision` | Lấy/sửa field riêng qua HGET/HSET | TTL đặt ở **key hash**, không mặc nhiên cho từng field |
| Set | Membership của nhóm hoặc reverse index | SADD/SMEMBERS/SREM | Membership cũng chiếm RAM; phải duy trì nhất quán |
| Sorted Set | Ranking, score hoặc hot-key leaderboard | Range/query theo score | Phải cập nhật score, memory/command cost |
| List/Stream | Queue hoặc event history trong thiết kế riêng | Có cơ chế thao tác dạng chuỗi sự kiện | Không biến cache value thành event log vô hạn |

**Một value trả qua GET có thể là một projection được serialize** bằng JSON/binary. Tránh lưu nguyên object ORM hoặc payload chứa thông tin nhạy cảm không cần thiết; dùng immutable DTO đã được kiểm tra quyền và version.

### 7.1. Serialize/deserialize cũng tiêu tốn thời gian

Một lần Redis GET có thể gồm:

~~~text
1. Lấy connection/queue tại client
2. Encode key thành bytes
3. Gửi lệnh qua mạng
4. Redis xử lý GET
5. Nhận payload
6. Decode JSON/binary thành DTO
7. Validate schema/revision nếu cần
~~~

Redis server xử lý command trong vài phần thời gian không chứng minh client-observed latency cũng nhỏ như thế. Nén payload giảm network bytes khi value lớn, nhưng tăng CPU/allocations; kiểm tra p95/p99, memory và bandwidth bằng benchmark trước khi áp dụng.

### 7.2. Version schema và tương thích triển khai

Nếu `ProductCard v1` không có trường currency nhưng `v2` yêu cầu nó, một JVM mới có thể giải mã sai value cũ hoặc dùng default không đúng. Có thể:

- Đưa `v2` vào cache name/key prefix.
- Dùng DTO/serializer version và backward-compatibility có kiểm chứng.
- Chấp nhận đợt miss có giới hạn khi chuyển key version.
- Đặt TTL/cleanup cho namespace cũ, không quét `KEYS` rộng để xóa toàn Redis.

Không dùng Java native serialization của đối tượng tùy ý từ nguồn không tin cậy; lựa chọn serializer phải cân bằng an toàn, schema evolution, hiệu năng và khả năng vận hành.

## 8. Spring Boot và Redis CacheManager: từ annotation đến Redis

Spring Cache abstraction cho phép khai báo caching ở service method; **RedisCacheManager** hiện thực các thao tác cache bằng Redis thay vì giữ value ngay trong Java heap. Một cấu hình minh họa cho **một cache chỉ lưu `ProductCard`**:

~~~java
@Configuration
@EnableCaching
public class RedisCacheConfig {

    @Bean
    public CacheManager productCardCacheManager(
            RedisConnectionFactory connectionFactory) {

        RedisSerializer<ProductCard> serializer =
            new Jackson2JsonRedisSerializer<>(ProductCard.class);

        RedisCacheConfiguration config =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(2))
                .disableCachingNullValues()
                .computePrefixWith(name -> "shop:v2:" + name + "::")
                .serializeValuesWith(
                    RedisSerializationContext.SerializationPair
                        .fromSerializer(serializer));

        return RedisCacheManager.builder(connectionFactory)
            .withInitialCacheConfigurations(
                Map.of("productCard", config))
            .disableCreateOnMissingCache()
            .build();
    }
}
~~~

Ví dụ giả định có Spring Boot/Spring Data Redis và các import tương ứng. API có thể khác giữa các phiên bản; cần đối chiếu đúng version dùng trong dự án. Ở đây chỉ khai báo cache `productCard` để typed serializer không giải mã nhầm DTO của cache khác. Nếu có nhiều cache name và nhiều value types, cấu hình riêng theo cache hoặc một serializer/schema strategy đã được xem xét an toàn.

Điểm cần hiểu:

- `entryTtl(Duration.ofMinutes(2))` tạo TTL cho các entry được manager lưu; TTL không thay thế invalidation sau database commit.
- `disableCachingNullValues()` tránh cache null qua manager này; negative caching phải thiết kế marker riêng nếu cần.
- `computePrefixWith(...)` phân vùng cache name/schema, giảm nguy cơ đụng key giữa các ứng dụng.
- Serializer typed cần phù hợp với DTO thực, định dạng và phiên bản schema; không dùng kiểu deserialize đa hình từ payload không tin cậy mà thiếu giới hạn type.
- Bean RedisCacheManager là cache **từ xa**; app vẫn cần kết nối, credential, timeout, SSL/TLS nếu môi trường yêu cầu.

### 8.1. Đọc service với `@Cacheable`

~~~java
@Service
public class ProductQueryService {
    private final ProductRepository repository;

    public ProductQueryService(ProductRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheManager = "productCardCacheManager",
        cacheNames = "productCard",
        key = "#p0 + ':' + #p1",
        unless = "#result == null"
    )
    public ProductCard getCard(String trustedTenant, long productId) {
        return repository.findCard(trustedTenant, productId);
    }
}
~~~

Với `trustedTenant = "t17"` và `productId = 42`, phần key do SpEL sinh là `t17:42`; manager sẽ còn áp cache prefix/serializer trước khi gửi Redis. **Không tự ghép prefix lần thứ hai** khi evict hoặc khi dùng `StringRedisTemplate` theo cách thủ công.

Các ràng buộc:

- Tenant phải đến từ authentication/authorization đáng tin; parameter không phải bằng chứng người gọi được phép đọc.
- Cache hit có thể **bỏ qua method body**; mọi kiểm tra quyền cần xảy ra cả trên đường hit, ví dụ trước khi gọi method được cache hoặc ở tầng đọc.
- Proxy-based Spring caching có thể bị **bỏ qua qua self-invocation** từ chính bean chứa method.
- `sync = true` có thể điều phối việc nạp cùng key tùy provider, nhưng không tự tạo distributed lock/transaction để bảo vệ mọi JVM.
- Nếu object cache bị sửa sau khi trả ra, hiệu ứng phụ thuộc serializer và tầng cache; tốt nhất dùng immutable DTO và tránh mutate shared state.

### 8.2. Khi nào không dùng annotation đơn giản?

`@Cacheable` rất phù hợp cho một method đọc với cache key và TTL rõ ràng. Nhưng khi ứng dụng cần **batch MGET**, nhiều projection trong một request, generation/revision guarded put, multi-tier L1+L2 hoặc giới hạn loader toàn cụm, một **cache service/adapter chuyên dụng** thường dễ kiểm soát hơn.

Không mặc định khai báo cả `CaffeineCacheManager` và `RedisCacheManager` trong `CompositeCacheManager` là có cache hai tầng. Composite chọn manager cung cấp cache theo tên, **không tự** thực hiện L1→L2→DB, populate nhiều tầng hoặc invalidation tới các JVM.

## 9. Độ trễ mạng: một Redis HIT không bằng truy cập RAM local

Một request Redis có thể chịu:

~~~text
T_get_from_client =
    connection acquisition / queue wait
  + encode command
  + network request RTT component
  + Redis server queue / execution
  + network response transfer
  + decode value
~~~

Nếu endpoint gọi 10 Redis GET **tuần tự**, dù cả 10 đều hit, ứng dụng phải chờ nhiều lần trao đổi với mạng. Với RTT thử nghiệm giả định 2 ms, riêng 10 lượt chờ mạng có thể xấp xỉ 20 ms, chưa tính serialization, server queue và application code.

### 9.1. MGET khi nhiều key đã biết

~~~redis
MGET shop:product-card:v2:t17:42 shop:product-card:v2:t17:43
~~~

`MGET` trả kết quả theo đúng thứ tự key đầu vào, bao gồm nil cho key không tồn tại. Một command thay nhiều GET tuần tự có thể giảm số lượt chờ mạng. Nhưng:

- Value tổng lớn gây bandwidth và codec cost.
- Một MGET **không phải** snapshot transaction nhất quán với database.
- Trong **Redis Cluster**, key trong multi-key command thường phải cùng hash slot; client có thể cần phân nhóm hoặc chọn pipeline/GET riêng.
- Một key bị miss trong batch cần đường fallback batch DB có giới hạn, không khởi chạy hàng nghìn DB reads đồng thời.

### 9.2. Pipelining không phải một transaction

~~~text
Client gửi GET keyA
Client gửi GET keyB
Client gửi GET keyC
Client nhận response A, B, C theo kết quả command
~~~

Pipelining giảm **số lần client chờ phản hồi trước khi gửi lệnh tiếp**. Redis vẫn thực hiện các command, và chúng **không tự trở thành một transaction nguyên tử**. Khi nhiều key ở các slot/node khác nhau, cần Redis Cluster-aware client định tuyến phù hợp.

Tránh pipeline/batch không giới hạn: buffer, bytes trên mạng và hàng chờ command có thể làm p99 tăng, kể cả khi số RTT giảm.

### 9.3. Hãy đo từ ứng dụng, không chỉ từ Redis server

Một Redis server xử lý GET rất nhanh nhưng client thấy 20 ms có thể do:

- Chờ connection pool hoặc event loop client.
- RTT liên vùng, network congestion, packet retransmission.
- TLS/proxy/sidecar overhead.
- Payload lớn và deserialize nặng.
- Redis Cluster MOVED/ASK redirect, failover hoặc queue.
- CPU/GC của JVM khi nạp lại value.

**Percentile của tổng request không bằng tổng percentile của từng Redis call.** Dùng trace end-to-end và histogram theo nhánh cache để tìm critical path.

## 10. Redis deployment: một node, replication, Sentinel và Cluster

Redis hoạt động như dịch vụ từ xa nên kiến trúc của **Redis deployment** ảnh hưởng trực tiếp tới availability, độ trễ và cách xử lý miss/failover. Cần phân biệt các mô hình phổ biến:

| Kiểu triển khai | Đặc điểm chính | Ưu tiên hoặc giới hạn |
| --- | --- | --- |
| Một Redis instance | Đơn giản, một không gian key trên một node | Dễ vận hành thử nghiệm, nhưng một điểm lỗi |
| Primary và replica | Replica nhận cập nhật từ primary, có thể hỗ trợ đọc theo cấu hình | Replication thường **bất đồng bộ**, replica có thể lag |
| Redis Sentinel | Giám sát và hỗ trợ failover cho triển khai primary/replica | High availability, không tự sharding key |
| Redis Cluster | Chia key theo hash slot trên nhiều primary, có thể có replica/failover | Scale dữ liệu/tải; client phải cluster-aware |

### 10.1. Replication không biến cache thành strongly consistent store

Khi primary ghi một cache entry rồi replica chưa bắt kịp, một read được định tuyến tới replica có thể thấy **entry cũ** hoặc chưa thấy entry mới. Failover trong cửa sổ chưa replication đầy đủ cũng có thể làm một số cập nhật cache mới không còn ở primary được bầu.

Đối với **cache có thể tái tạo**, mất entry có thể chấp nhận như MISS, nếu database nguồn vẫn đúng và application có bounded reload. Tuy nhiên, **hồi sinh value stale** sau failover mới nguy hiểm hơn một miss. Thiết kế key/revision, nguồn đọc và invalidation cho consistency contract cụ thể.

Không coi việc bật persistence AOF/RDB hoặc lệnh xác nhận replication là một transaction thống nhất giữa DB nguồn và Redis. Redis cache vẫn không tự biết dữ liệu nghiệp vụ nào đã commit.

### 10.2. Redis Cluster và hash slot

Redis Cluster phân bố key theo slot. Một số thao tác multi-key hoặc script cần tất cả key liên quan ở **cùng hash slot**. Có thể dùng Redis hash tags:

~~~text
product:{t17:42}:summary
product:{t17:42}:price
product:{t17:42}:epoch
~~~

Chuỗi `{t17:42}` khiến các key trên cùng slot; hữu ích cho lệnh nhiều key hoặc script kiểm tra generation rồi put nguyên tử trong cùng slot. Nhưng nếu dùng `{tenant=t17}` cho **mọi key** của một tenant rất lớn, có thể tạo **hot slot** và làm phân phối tải không đều. Hash tag là công cụ cần cân đối, không phải quy tắc bắt buộc cho mọi key.

Khi di chuyển slot hoặc failover, client có thể gặp `MOVED`/`ASK`; cần cluster-aware client, topology refresh, timeout và retry có giới hạn. Không tự retry vô hạn trong API latency budget.

### 10.3. Cache cần kế hoạch cho sự cố Redis

Nếu Redis không trả lời, một thiết kế đơn giản “catch exception, query DB” có thể biến 10.000 Redis requests/giây thành 10.000 DB requests/giây và làm database sập theo.

Cần:

1. **Timeout** Redis ngắn hợp lý so với request deadline.
2. **Retry budget** hạn chế, có backoff/jitter khi thực sự nên retry.
3. **Circuit breaker** khi Redis không sẵn sàng để tránh mọi request chờ timeout dài.
4. **Bulkhead/concurrency limit** cho đường DB fallback.
5. **Single-flight** cùng key và cơ chế điều phối load toàn cụm khi cần.
6. Phân loại dữ liệu **có thể phục vụ stale giới hạn** và dữ liệu **bắt buộc đọc nguồn đủ mới**.
7. Bài thử failover, network partition, timeout và burst miss trước khi production.

Không “fail open” bằng dữ liệu quyền truy cập bị thu hồi hoặc giá chính thức đã stale ngoài hợp đồng.

## 11. Invalidation nhiều instance: Redis L2 và các bản Caffeine L1

Khi Redis là cache **dùng chung duy nhất**, lệnh DEL trên Redis làm những lần GET tiếp theo của các JVM cùng dùng key thấy MISS (giả sử không có loader ghi lại bản cũ và replication consistency phù hợp). Nhưng nếu mỗi JVM còn có Caffeine L1:

~~~text
JVM A: Caffeine L1 has product 42, rev10
JVM B: Caffeine L1 has product 42, rev10
Redis L2: product 42, rev10

Writer A: DB COMMIT rev11 -> Redis DEL product42

JVM B: Caffeine L1 HIT rev10
        (không hỏi Redis nên không biết Redis đã xóa)
~~~

**Evict Redis L2 không tự invalidate Caffeine L1.** Cần một chiến lược:

- **Publish invalidation tới mọi JVM** để chúng evict key local.
- Dùng L1 TTL có giới hạn đủ thấp theo freshness contract.
- Lưu/cache **generation/revision**, đọc lại watermark đủ mới khi cần.
- Khi subscriber mất kết nối, **tạm không tin vào L1** và replay/đối soát/clear có kiểm soát.
- Không dùng L1 cho dữ liệu không thể bảo đảm độ mới theo nghiệp vụ.

### 11.1. Redis Pub/Sub: nhanh nhưng không replay

~~~redis
PUBLISH cache:invalidate "{\"tenant\":\"t17\",\"id\":42,\"rev\":11}"
SUBSCRIBE cache:invalidate
~~~

Redis Pub/Sub phát trực tiếp tới subscriber đang kết nối; subscriber offline **không nhận lại** thông báo cũ khi reconnect. Vì vậy dùng Pub/Sub làm kênh thông báo nhanh là được, nhưng nếu **bỏ lỡ event là không chấp nhận được**, cần stream/broker bền vững, revision check hoặc clear/đối soát an toàn khi reconnect.

**Redis Streams** giữ lịch sử có ID và có thể đọc lại trong phạm vi retention, nhưng consumer group phân phối message cho các consumer trong **cùng group**, không tự broadcast tới tất cả JVM. Hệ có nhiều L1 cần chọn cơ chế fan-out và checkpoint phù hợp; không nhầm work queue với notification broadcast.

### 11.2. Redis L2 cũng cần chính sách độ mới

Một listener nhận event và evict Caffeine L1 không chứng minh Redis L2 đã được xóa, nhất là khi writer crash sau DB commit hoặc listener chỉ xóa local. Xác định **ai chịu trách nhiệm invalidate L2**, cách phục hồi nếu side effect lỗi, và cách đảm bảo mọi reader nhìn thấy version hiện hành.

Với dữ liệu nhóm/search, sự kiện update có thể cần xóa **key chi tiết và những danh sách chứa bản ghi ở trạng thái trước/sau**. Chỉ xóa product detail chưa đủ nếu chuyển category hoặc filter.

## 12. Cache stampede: Redis shared không tự bảo đảm chỉ một loader

Một Redis MISS được mọi JVM nhìn thấy theo cách dùng chung, nhưng nếu không điều phối, mỗi JVM vẫn có thể tự query DB cho cùng key. Redis **không tự chạy source loader** cho `GET` bị miss.

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant R as Redis
    participant D as Database
    A->>R: GET hot-key
    B->>R: GET hot-key
    R-->>A: MISS
    R-->>B: MISS
    A->>D: SELECT hot-key
    B->>D: SELECT hot-key
    D-->>A: value
    D-->>B: value
    A->>R: SET value TTL
    B->>R: SET value TTL
~~~

Vấn đề lớn hơn nếu mỗi JVM có hàng chục thread loader đồng thời và tất cả cùng miss sau TTL hoặc invalidation. Kết quả là **cache stampede**, DB pool saturation, allocation churn và tail latency p99 spike.

### 12.1. Các cơ chế giảm dồn tải

| Biện pháp | Giải quyết | Giới hạn |
| --- | --- | --- |
| Single-flight local | Gộp những loader cùng key trong một JVM | Không tự bao phủ các JVM khác |
| Distributed loader coordination | Giảm số loader trên toàn cụm | Lock/lease cần timeout, fencing |
| TTL jitter | Tránh nhiều key hết hạn cùng lúc | Không tự chặn stampede một hot key |
| Early refresh | Làm mới key trước hard expiry | Có thể tạo refresh storm nếu thiếu budget |
| Bounded DB fallback | Bảo vệ source khi Redis lỗi | Có thể phải trả lỗi/fail fast |
| Negative caching hợp lý | Tránh DB query lặp với key không tồn tại | Cần invalidation và TTL ngắn |

Một distributed lock trên Redis như:

~~~redis
SET lock:product:t17:42 owner-token-123 NX PX 3000
~~~

chỉ là ví dụ cơ bản về **giành quyền nạp tạm thời**. Khi release lock, phải so owner token trước khi xóa (qua script nguyên tử phù hợp), vì lease có thể đã hết hạn và người khác nhận quyền. Lock cũng không tự chặn **leader cũ tỉnh lại và put snapshot stale**: cần generation/revision guard hoặc fencing ở nơi ghi.

### 12.2. Không phục vụ stale tùy tiện khi nguồn quá tải

Stale-while-revalidate và stale-if-error có thể giúp giảm request chờ, nhưng chỉ khi loại dữ liệu cho phép một cửa sổ stale **được xác định rõ**. Với trạng thái quyền truy cập, giá chốt thanh toán hoặc tồn kho giao dịch, nguồn nghiệp vụ đáng tin cậy phải giữ vai trò quyết định.

## 13. Bảo mật và phân quyền: shared cache không có nghĩa là dữ liệu công khai

Redis là dịch vụ mạng. Khi chuyển value từ heap JVM sang cache dùng chung, bên nào có thể đọc value phụ thuộc **network boundary, credentials, ACL và security policy của ứng dụng**.

### 13.1. Những nguyên tắc triển khai

1. **Không public Redis trực tiếp ra Internet**; dùng private networking, firewall/security groups và giới hạn các client được phép truy cập.
2. **Authentication và ACL** theo nhu cầu; không dùng một tài khoản quản trị Redis chung cho mọi dịch vụ nếu không cần.
3. **TLS** khi hạ tầng/chính sách yêu cầu, xác minh certificate phù hợp; không bỏ qua kiểm tra kết nối an toàn tùy tiện.
4. **Giới hạn quyền command và keyspace** theo ứng dụng khi khả thi; Redis ACL không thay thế authorization nghiệp vụ.
5. **Không lưu token, mật khẩu, PII không cần thiết** trong key/value/log. Nếu phải cache nội dung nhạy cảm, đặt TTL, quyền truy cập, retention và mã hóa phù hợp.
6. **Tránh lệnh vận hành nguy hiểm** như `FLUSHALL`, `FLUSHDB`, cấu hình Redis hoặc quét toàn bộ key trong quyền của tài khoản ứng dụng.
7. **Đặt quota/rate limit và ngân sách bộ nhớ** để một ứng dụng không đẩy entry của ứng dụng khác ra ngoài bằng eviction.
8. **Giám sát truy cập và lỗi**: authentication failure, kết nối bất thường, thời gian phản hồi và key cardinality.

Một tenant ID nằm trong key vẫn không đủ nếu API cho phép người dùng truyền tenant ID của người khác. **Phạm vi cache key phải được suy ra từ ngữ cảnh đã xác thực**, và các đường cache hit cũng phải tuân thủ kiểm tra quyền.

### 13.2. Không biến lỗi nguồn thành cache miss bình thường

| Tình huống | Cách phân loại | Hướng xử lý |
| --- | --- | --- |
| Redis không có key | MISS | Đọc nguồn nếu được phép, thử populate |
| Redis timeout/disconnect | ERROR | Áp timeout, retry budget, bounded fallback |
| Payload sai schema | INVALID CACHE VALUE | Bỏ entry/refresh theo chính sách, ghi metric |
| DB trả không có bản ghi | NOT_FOUND | Có thể negative cache đúng tenant/TTL |
| DB timeout hoặc lỗi 5xx | SOURCE ERROR | Không cache như NOT_FOUND hợp lệ |
| Không có quyền xem | FORBIDDEN | Không lấy value từ cache tenant/user khác |

**Redis không trả lời** khác với **Redis trả nil**. Nếu gộp cả hai thành MISS rồi mở đường DB load không hạn chế, sự cố Redis có thể nhanh chóng làm nghẽn database.

## 14. Vận hành Redis cache: chỉ số nào chứng minh nó có ích?

Một cache có hit rate 99% vẫn có thể kéo API p99 lên cao nếu Redis qua mạng xa, client pool nghẽn hoặc 1% MISS phải đọc DB rất chậm. Cũng có thể hit rate cao nhưng dữ liệu stale do invalidation mất.

### 14.1. Nhóm metric cần theo dõi

| Nhóm | Metric hoặc phép đo | Mục đích |
| --- | --- | --- |
| Cache path | L1 hit, L2 hit, miss, error theo cache name | Phân biệt đường nhanh/chậm |
| API | p50/p95/p99, timeout, 5xx | Trải nghiệm thực |
| Redis client | GET/SET/MGET duration, pool wait, retries | RTT từ JVM, không chỉ server time |
| Redis server | CPU, `used_memory`, `used_memory_rss`, fragmentation | Sức khỏe và dung lượng |
| Keyspace | `keyspace_hits`, `keyspace_misses`, `expired_keys`, `evicted_keys` | Cache expiry/eviction ở cấp node |
| Nguồn | DB read QPS, query p95/p99, pool saturation | Số query thực được tiết kiệm |
| Consistency | Commit→invalidation lag, stale-read SLO, stale-fill rejected | Cache có đúng và đủ mới? |
| Stampede | Loader concurrency, single-flight suppressed, fallback QPS | Burst miss có làm nguồn quá tải? |
| Cluster/HA | Replica lag, failover, MOVED/ASK, connection resets | Định tuyến và rủi ro stale |
| Chi phí | Redis RAM, network bytes/s, L1 heap, refresh QPS | Tối ưu không chỉ latency |

Redis `keyspace_hits` và `keyspace_misses` là bộ đếm ở **cấp Redis instance**, không tự phản ánh hit rate của `productCard` trong một hệ nhiều ứng dụng. Instrument ở cache adapter để tách **cache name/tier/outcome**, đếm cả lỗi; tránh label metric có cardinality cao như `productId` và `eventId`.

### 14.2. Lệnh quan sát hữu ích

~~~redis
INFO stats
INFO memory
INFO clients
INFO commandstats
SLOWLOG GET 10
MEMORY USAGE shop:product-card:v2:t17:42
TTL shop:product-card:v2:t17:42
~~~

`MEMORY USAGE` giúp ước lượng memory của **một key Redis**, không phải thao tác nên chạy cho mọi GET. `SLOWLOG` cho biết thời gian Redis xử lý những lệnh chậm phía server theo cấu hình, **không đo toàn bộ RTT, chờ connection và codec của client**. `MONITOR` có overhead cao và có thể lộ dữ liệu; chỉ dùng rất thận trọng trong môi trường được phép.

### 14.3. Phân tích trace end-to-end

~~~text
GET /products/42/overview            108 ms
  auth/route                           3 ms
  Redis GET productCard                7 ms
    wait for client connection         5 ms
    network/command                    2 ms
  DB fallback                         83 ms
    connection wait                   50 ms
    SQL query                         33 ms
  codec + response                    15 ms
~~~

Các con số là **minh họa**, không phải kết quả benchmark. Với trace này, Redis server nhanh không đủ làm API nhanh; DB pool wait là thành phần lớn. Dùng histogram có đủ request, bao gồm timeout/error, để tính percentile toàn API. **Không lấy trung bình p99 theo các JVM để tạo p99 toàn cụm**; phải gộp raw samples hoặc histogram compatible.

### 14.4. Một phép tính tránh tải nguồn

Giả sử có 2.000 GET API/giây, trước Redis mỗi GET phải query DB một lần. Sau khi cache, đo được 95% HIT theo ứng dụng:

~~~text
Baseline DB reads ≈ 2.000/giây

Sau cache, nếu mỗi MISS gọi DB đúng một lần:
    DB reads ≈ 2.000 × 5% = 100/giây

Số lượt DB read tránh được ≈ 1.900/giây
~~~

Đây là **ước lượng theo giả định**, không tính joins, batch queries, retry hoặc duplicate loaders. Phải kiểm tra bằng DB QPS thực, Redis memory/CPU/network bytes và API p95/p99. **Tối đa hit rate bằng TTL quá dài** không phải tối ưu hợp lệ nếu stale reads vượt yêu cầu nghiệp vụ.

### 14.5. Alert theo tác động người dùng

Ưu tiên cảnh báo dựa trên:

- API timeout/5xx, tỷ lệ request vượt latency SLO.
- DB QPS/pool wait tăng sau cache miss/Redis outage.
- Redis client latency tăng, connection errors và retry storm.
- `evicted_keys` tăng trong khi hit rate giảm hoặc Redis memory sát ngưỡng.
- Cache invalidation lag hoặc stale reads vượt freshness SLO.
- Một Redis node/slot nóng bất thường so với các node còn lại.

Điều tra bằng **cả application metrics và Redis metrics**, không chỉ một chỉ số server.

## 15. Kiểm thử: Redis HIT chưa có nghĩa hệ thống đã đúng

Một bộ kiểm thử thực tế phải bao phủ cache hit, miss, exception, TTL, memory pressure, multi-instance và sự thay đổi dữ liệu khi loader đang chạy. **Không chỉ assert rằng `@Cacheable` khiến repository được gọi ít lần**.

| Kịch bản | Cách thử | Kỳ vọng |
| --- | --- | --- |
| Cold cache | Redis trống | Đọc DB đủ mới và populate đúng key/TTL |
| Hit lại cùng key | Gửi hai GET trong cùng scope | Giảm truy vấn DB không cần thiết |
| Hai tenant trùng ID | t17 và t18 cùng có product 42 | Không chia sẻ value hoặc quyền |
| Cache schema update | DTO v2 gặp entry v1 | Không deserialize sai và không lộ dữ liệu |
| TTL expiry | Chờ/điều khiển TTL trong test | Entry hết hạn không được trả ngoài hợp đồng |
| Memory eviction | Redis test gần `maxmemory` | Miss/fallback an toàn, không coi eviction là DB corruption |
| Invalid ID | Nhiều request tới ID không tồn tại | Negative caching đúng tenant/TTL, không cache timeout |
| Commit rồi invalidate | Writer commit rev11 | Các key detail/nhóm cần thiết mất hiệu lực |
| Rollback transaction | Update DB thất bại/rollback | Không dùng cache để công bố bản chưa commit |
| Stale-fill sau evict | Loader rev10 bị pause; commit rev11 + evict rồi resume | Guard từ chối put rev10 |
| Replica lag | Read replica trả rev thấp hơn requiredRevision | Không populate dữ liệu cũ vào generation mới |
| Concurrent hot miss | 100 GET cùng key | Duplicate DB loads được giới hạn |
| Redis timeout | Ngắt kết nối | Retry có budget, fallback không phá DB |
| Redis failover | Chuyển primary ở staging | Client reconnect, không retry vô hạn |
| L1 bỏ lỡ invalidation | JVM B offline khi A phát event | B không trả stale vượt SLO khi phục hồi |
| Cross-slot MGET | Multi-key trên Redis Cluster khác slot | Client xử lý theo thiết kế, không tự giả định một round trip |
| Payload lớn | Một entry vài trăm KiB | Giới hạn bytes/batch, codec và memory được đo |
| Nhiều JVM prewarm | Các node cùng khởi động | Tải DB toàn cụm không nhân vô hạn |

### 15.1. Dùng barrier để ép stale-fill

Không thể chứng minh một race chỉ bằng hai thread ngẫu nhiên. Sử dụng `CountDownLatch` để ép thứ tự:

~~~java
CountDownLatch loadedOld = new CountDownLatch(1);
CountDownLatch allowPublish = new CountDownLatch(1);

// Đường preload/loader trong test:
long observedGeneration =
    cacheCoordinator.currentGeneration("t17", 42L);
ProductCard old = repository.loadFromPrimary("t17", 42L);

loadedOld.countDown(); // Đã đọc snapshot và generation cũ.

if (!allowPublish.await(5, TimeUnit.SECONDS)) {
    throw new AssertionError("Loader did not resume");
}

boolean accepted = cacheCoordinator.putIfGenerationMatches(
    "t17", 42L, observedGeneration, old);
~~~

Thread điều phối:

~~~text
1. Chờ loadedOld với timeout.
2. Writer cập nhật DB rev11 và COMMIT thật.
3. Xác nhận Redis invalidation/generation đã thay đổi.
4. Cho allowPublish.countDown().
5. Assert accepted == false và request sau đọc phiên bản hợp lệ.
~~~

`cacheCoordinator` là adapter do ứng dụng định nghĩa; `putIfGenerationMatches` phải **kiểm tra và put nguyên tử** ở nơi chia sẻ, ví dụ một Redis Lua script với các key cùng hash slot nếu dùng Redis Cluster. Đoạn code là khung test, không phải class Java chạy độc lập.

Với Spring integration test, method test có `@Transactional` thường tự rollback, khiến listener `@TransactionalEventListener(AFTER_COMMIT)` không chạy. Dùng transaction commit thật bằng `TransactionTemplate` hoặc cơ chế tương đương để kiểm chứng thứ tự.

### 15.2. Đo benchmark theo những trạng thái khác nhau

Dùng cùng workload và dữ liệu khi so sánh:

~~~text
A. Không cache, chỉ DB
B. Redis cache-aside
C. Redis + MGET/pipeline phù hợp Cluster
D. Caffeine L1 + Redis L2, có chiến lược invalidation
~~~

Thu thập API p50/p95/p99, DB QPS, Redis client RTT/QPS, cache hit/miss theo ứng dụng, network bytes, Redis memory, GC và stale read. Thử riêng:

- **Warm steady-state** với hot/cold key rõ ràng.
- **Cold start** và đợt deploy nhiều JVM.
- **TTL boundary** khi nhiều key hết hạn.
- **Burst read/write** và các lần cập nhật đồng thời.
- **Redis timeout/failover/replica lag**.
- **L1 subscriber mất event** nếu dùng near-cache.
- **Memory pressure/eviction** và payload kích thước lớn.

Không trộn các giai đoạn rồi kết luận từ average latency duy nhất. Nếu request timeout bị loại khỏi histogram, p99 của successful requests có thể trông đẹp giả.

## 16. Bài thực hành tổng hợp: thiết kế Redis làm cache từ xa

Xây một dịch vụ nhỏ với Spring Boot, database làm nguồn chính thức và Redis là shared cache:

~~~text
Product(id, tenantId, name, categoryId, revision)
GET   /products/{id}
GET   /categories/{id}/products
PATCH /products/{id}/name
PATCH /products/{id}/category
~~~

### Các bước thực hiện

1. **Đo baseline:** chạy không cache, đo DB query QPS và API p95/p99 trên hot/warm/cold key.
2. **Thiết kế key:** chứa tenant ID, resource ID, schema version và locale/filter nếu ảnh hưởng value; không lộ token/PII.
3. **Thêm Redis cache-aside:** định nghĩa DTO, serializer, TTL, MISS/ERROR và negative caching rõ.
4. **Viết đường ghi an toàn:** commit DB rồi invalidate detail và danh sách/search phụ thuộc, kể cả **category cũ và mới**.
5. **Thử sự cố mất event:** writer crash sau commit nhưng trước Redis DEL; dùng outbox/retry hoặc xác minh version theo freshness contract.
6. **Chống stale-fill:** loader bắt đầu trước invalidation không được put snapshot cũ vào generation mới.
7. **Thử concurrent miss:** cùng một hot key trên nhiều JVM; dùng single-flight/budget để không dồn DB.
8. **So chi phí mạng:** benchmark N GET tuần tự với MGET/pipeline trên key thực, xét ràng buộc Redis Cluster.
9. **Giới hạn memory:** cấu hình Redis cache instance, TTL, eviction policy và đo `used_memory`, `evicted_keys`, key cardinality.
10. **Thử nhiều tầng:** thêm Caffeine L1 có giới hạn dung lượng, cơ chế invalidation L1 và chế độ khi mất kết nối Pub/Sub.
11. **Fault injection:** Redis timeout, retry budget, failover, replica lag và payload lớn; kiểm tra source fallback không bị flood.
12. **Viết báo cáo:** so API p99, DB QPS, Redis client latency, memory/network cost và freshness; chọn kiến trúc theo số đo, không theo độ phổ biến công nghệ.

### Câu hỏi tự kiểm tra

- Redis chia sẻ được điều gì giữa nhiều JVM mà Caffeine local không tự chia sẻ?
- Một Redis `GET` bị miss có tự gọi SQL hay không?
- Tại sao Redis cache không nên mặc định là source of truth?
- Vì sao key chỉ có product ID có thể sai trong hệ nhiều tenant?
- `maxmemory` có phải hard limit của RSS/container memory không?
- TTL, eviction và invalidation giải quyết ba vấn đề khác nhau thế nào?
- Vì sao evict sau commit vẫn có thể bị loader cũ put lại dữ liệu cũ?
- Nếu JVM crash sau DB commit và trước evict, outbox giúp ở bước nào?
- `@Cacheable` có tự cung cấp distributed lock và transaction với DB không?
- Khi nào dùng MGET và khi nào cần pipeline? Có ràng buộc gì ở Redis Cluster?
- Redis replica lag có thể làm sai độ mới của cache ở đâu?
- Vì sao Redis Pub/Sub không replay message cho subscriber offline?
- Redis L2 đã evict key, tại sao JVM khác vẫn có thể hit Caffeine L1 cũ?
- Khi Redis không sẵn sàng, tại sao fallback mọi request xuống DB có thể gây outage dây chuyền?
- Metrics nào cho thấy Redis **thực sự** giảm p99/DB QPS mà không tăng stale reads?

**Kết luận:** Trong kiến trúc cache từ xa, **Redis là tầng dùng chung qua mạng** giúp nhiều JVM tái sử dụng kết quả đọc và giảm tải nguồn dữ liệu. Lợi ích này đi kèm **RTT, serialization, memory/eviction, failover, invalidation bất đồng bộ và cache stampede**. Dùng Redis đúng nghĩa là thiết kế cache key, TTL, quyền truy cập, consistency, đường populate và xử lý lỗi — không chỉ thêm `@Cacheable`. Khi theo dõi API p95/p99, DB QPS, Redis latency, memory và freshness cùng nhau, hệ thống DATA_CACHING mới giảm độ trễ và tải nguồn mà vẫn bảo vệ tính đúng đắn, độ mới và dung lượng.
