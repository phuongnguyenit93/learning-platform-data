# Phân biệt khả năng hỗ trợ của client, Spring Data và cấu hình Redis

## 1. “Có phương thức Java” chưa đủ để kết luận Redis hỗ trợ tính năng

Trong một dự án Java sử dụng Redis, người phát triển có thể nhìn thấy phương thức `getAndExpire(...)` trong Spring Data Redis, đọc tài liệu Lettuce về `GETEX`, rồi cho rằng có thể dùng tính năng đó ngay. Nhưng khi chạy trên một Redis server cũ, hoặc trên một Redis Cluster với ACL chặn lệnh, thao tác có thể trả lỗi dù mã **biên dịch thành công**.

Đây là điểm chính của bài **“Phân biệt khả năng hỗ trợ của client, Spring Data và cấu hình Redis”** thuộc chương **Java và Redis**, module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát cách ứng dụng Java truy cập các mô hình NoSQL gồm document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j), đồng thời xem xét lựa chọn driver, thiết kế đọc/ghi, chỉ mục, consistency, transaction, scaling và error handling. Trong bài này ta tập trung vào **khả năng sử dụng Redis từ Java**.

Một chức năng Redis thật sự khả dụng khi nhiều điều kiện **đồng thời** được đáp ứng:

- **Redis engine** triển khai đúng lệnh/ngữ nghĩa cần thiết ở phiên bản đang chạy.
- **Cấu hình triển khai** cho phép lệnh: ACL, TLS, chế độ standalone/Sentinel/Cluster, module, memory/persistence và các giới hạn dịch vụ managed.
- **Redis Java client** (ví dụ Lettuce hoặc Jedis) có API hoặc cơ chế gửi lệnh tương ứng, tương thích protocol/topology và được cấu hình đúng.
- **Spring Data Redis**, nếu đang dùng, hỗ trợ abstraction cần thiết và ánh xạ đúng về client.
- **Ứng dụng** dùng đúng serializer, key schema, timeout, transaction/retry semantics và bảo đảm nghiệp vụ.

Mối quan hệ không phải “tầng trên hỗ trợ thì tầng dưới chắc chắn hỗ trợ”. Lệnh có trong server nhưng Spring Data chưa có abstraction tiện dụng; framework có API nhưng server hoặc ACL không cho thực thi; driver hoạt động với Redis standalone nhưng multi-key script không hợp lệ trên Redis Cluster.

Ví dụ cần phân biệt:

| Phát biểu | Có đủ để quyết định triển khai? | Thiếu bằng chứng gì? |
| --- | --- | --- |
| “IDE gợi ý `getAndExpire`” | Không | Spring Data version, lệnh thực, server version, ACL, topology |
| “Redis server trả `PING`” | Không | Lệnh cần dùng, quyền, bộ nhớ, trạng thái replication |
| “`SET` trả `OK`” | Không | TTL đã gắn? Persistence/replica có bảo đảm yêu cầu? |
| “Spring Boot đã tạo `RedisTemplate`” | Không | Connection factory, serializer, cấu hình cluster/TLS, transaction |
| “Lettuce kết nối Cluster được” | Không | Cross-slot, routing, multi-key, failover và quyền thực tế |
| “Redis Stack có JSON” | Chưa đủ | Phân phối/module/edition, command `JSON.*`, client API và ACL |

**Nguyên tắc thực hành:** xác nhận **khả năng xuyên suốt ba tầng** trước khi đưa một feature thành hợp đồng API; có integration test tại đúng loại deployment hoặc một môi trường tương đương.

## 2. Mô hình bốn tầng: ứng dụng → Spring Data → client → Redis

```mermaid
flowchart TD
    USE[Java business use case] --> SPR[Spring Data Redis / Spring Cache]
    SPR --> CLIENT[Lettuce or Jedis adapter]
    CLIENT --> TOPO[Standalone / Sentinel / Cluster / proxy]
    TOPO --> SERVER[Redis server and commands]
    SERVER --> CONFIG[ACL / TLS / modules / memory / persistence]
    USE --> DIRECT[Direct Redis Java client]
    DIRECT --> CLIENT
    CONFIG --> RESULT[Actual supported behavior]
```

Đường đi qua Spring Data là **tùy chọn**. Một ứng dụng dùng Lettuce/Jedis trực tiếp không cần Spring Data. Một ứng dụng Spring Data Redis vẫn phải có client/driver cụ thể và Redis server phù hợp. Spring Boot thường **tự cấu hình các bean** dựa trên dependencies/properties, nhưng Spring Boot không phải Redis server và cũng không phải bản thân giao thức Redis.

### 2.1. Vai trò từng thành phần

| Thành phần | Cung cấp gì? | Không tự cung cấp gì? |
| --- | --- | --- |
| Redis server | Các lệnh, cấu trúc dữ liệu, ACL, replication, persistence, eviction, cluster behavior | API Java hoặc Spring repositories |
| Redis Java client: Lettuce | Kết nối, mã hóa RESP, sync/async/reactive API theo phiên bản, routing/topology hỗ trợ | Thay đổi phiên bản Redis server hoặc bảo đảm business idempotency |
| Redis Java client: Jedis | API Java và quản lý kết nối phù hợp với phiên bản thư viện/topology | RedisJSON/RedisSearch có sẵn trên mọi server |
| Spring Data Redis | `RedisTemplate`, `StringRedisTemplate`, `ReactiveRedisTemplate`, repositories, serializers, cache abstraction, transaction/pipeline integration | Tự biến tất cả các lệnh thành transaction xuyên kho hoặc kích hoạt module server |
| Spring Boot | Starter, auto-configuration, properties, metrics/health khi tích hợp tương ứng | Lời hứa server version, ACL grant, HA hay RPO/RTO |
| Code ứng dụng | Schema key, version, TTL, read/write policy, error classification, retries | Đảm bảo đúng nếu các tầng dưới không đáp ứng |

Có thể dùng Spring Data cho 90% thao tác cache, và dùng trực tiếp Lettuce cho một lệnh mới framework chưa bọc thuận tiện. Nhưng đó phải là **quyết định chủ đích**, có adapter riêng, test và đường xử lý lỗi; đừng vô tình tạo hai pool kết nối lớn cùng quản lý vào một Redis node.

### 2.2. “Hỗ trợ” có nhiều mức

Với mỗi feature, nên ghi trạng thái theo các mức:

1. **Biên dịch được:** symbol tồn tại trong dependency.
2. **Kết nối được:** protocol/TLS/auth/topology đã bắt tay thành công.
3. **Lệnh được phép:** server hiểu command và ACL cho phép.
4. **Thực thi đúng ở topology:** cluster routing, key slots, replica roles, pipeline hoạt động phù hợp.
5. **Đúng ngữ nghĩa nghiệp vụ:** TTL, atomicity, durability, retry và consistency đáp ứng hợp đồng.
6. **Được vận hành:** có metric, cảnh báo, test failover và kịch bản downgrade/rollback.

Chỉ đạt cấp 1 hoặc 2 chưa chứng minh đạt cấp 5.

## 3. Một “capability contract” trước khi chọn API

Thay vì viết “ứng dụng hỗ trợ Redis 7” chung chung, hãy lập một **ma trận yêu cầu chức năng**. Từng use case cần tính năng nào và thiếu nó thì làm gì?

Ví dụ dịch vụ giao vận:

| Use case | Tính năng tối thiểu | Không có thì xử lý thế nào? |
| --- | --- | --- |
| Cache trạng thái đơn 3 phút | `SET` kèm `EX/PX`, `GET`, `DEL` | Không ghi cache, đọc nguồn MongoDB hoặc trả lỗi theo chính sách |
| Session sliding TTL | `GETEX` hoặc cơ chế đọc+đổi TTL nguyên tử tương đương | Dùng Lua phù hợp/phiên bản được kiểm thử, hoặc bỏ chế độ sliding |
| Đếm lượt truy cập có hạn | `INCR` và expiration được gắn đúng ranh giới | Không thực thi hai lệnh không nguyên tử rồi tự nhận là chính xác |
| Lock chống cache stampede | `SET NX PX` và release theo token | Có thể bỏ khóa nhưng giới hạn tải refill; không dùng lock đơn giản cho tiền |
| Consumer sự kiện | Streams: `XADD`, `XREADGROUP`, `XACK` | Chọn transport bền phù hợp, không đổi sang Pub/Sub nếu cần replay |
| Chạy logic atomically trên nhiều key | `EVAL` / Functions trong điều kiện đúng slot/ACL | Thiết kế lại key schema hoặc đặt thao tác trong một shard |
| Lưu JSON path | `JSON.GET`/`JSON.SET` nếu deployment có hỗ trợ | Dùng string JSON với app-side parse hoặc mô hình khác; không hứa query JSON path trên Redis core |
| Xóa key theo mẫu không khóa server | `SCAN` và xóa theo batch, cân nhắc `UNLINK` | Hạn chế kích thước/tiến độ, không dùng `KEYS *` bừa bãi |

Mỗi dòng nên ghi **cách kiểm tra**: command thực tế, server version yêu cầu, quyền ACL, cluster/sentinel test và kết quả mong đợi khi thiếu feature. Không nên đưa `COMMAND INFO` làm bước chặn bắt buộc khi ứng dụng production không có quyền truy cập lệnh này; sử dụng thông tin deployment/manifest được cung cấp và test trong môi trường kiểm soát.

### 3.1. Không hứa fallback khi fallback đổi tính đúng

Giả sử use case yêu cầu `GETEX` để **đọc và gia hạn thời gian phiên trong cùng một thao tác**. Fallback bằng:

```redis
GET session:S-101
EXPIRE session:S-101 1800
```

không tương đương hoàn toàn: giữa hai lệnh, key có thể bị xóa hoặc cập nhật, client có thể ngắt, và thao tác không được thực hiện như một lần đọc-gia hạn nguyên tử. Nếu nghiệp vụ chấp nhận điều đó, hãy công bố giới hạn. Nếu không, dùng Lua/script atomically khi được hỗ trợ, hoặc từ chối triển khai tính năng tới nơi chưa đáp ứng.

## 4. Bảng đối chiếu các tính năng Redis thường gặp

Bảng dưới là **bản đồ kiểm tra**, không phải khẳng định mọi tổ hợp version đều có hoặc mặc định được cấp quyền.

| Tính năng/lệnh | Redis server | Java client | Spring Data Redis | Cần kiểm tra thêm |
| --- | --- | --- | --- | --- |
| `GET`, `SET`, `DEL` | Redis core cơ bản | Lettuce/Jedis thông dụng | `opsForValue`, `delete` | Serializer, timeout, quyền đọc/ghi |
| `SET ... EX/PX/NX` | Redis core | Client gửi `SET` với options hoặc `setex` | `opsForValue().set(..., Duration)`, `setIfAbsent` với TTL | TTL atomically, key scope, policy |
| `TTL`, `PTTL`, `PERSIST` | Redis core | API TTL/PTTL | `getExpire`, `persist` | -1/-2, loại dữ liệu, expiration |
| `GETEX` | Từ Redis 6.2 | API tùy phiên bản client | `ValueOperations.getAndExpire` ở phiên bản hỗ trợ | ACL: đây là command thay đổi TTL; read replica không là writer |
| `EXPIRE ... NX/XX/GT/LT` | Tùy chọn từ Redis 7.0 | API tùy client | Có thể cần native API nếu abstraction không bọc options | Version và điều kiện thực tế |
| `HEXPIRE` / hash-field TTL | Từ Redis 7.4 ở deployment hỗ trợ | API tùy release; có thể dùng native command | Không giả định có method trên mọi bản Spring Data | Chỉ field của hash; cluster/module/ACL |
| `XADD`/`XREADGROUP`/`XACK` | Redis Streams từ Redis 5.0 | Stream command API tùy version | `StreamOperations` và listener container | Consumer group, pending entries, persistence |
| `EVAL` / Lua script | Redis scripting | EVAL/script API | `RedisTemplate.execute(RedisScript, ...)` | ACL, cross-slot, script cache, no rollback on runtime error |
| `FUNCTION LOAD`/`FCALL` | Redis Functions từ Redis 7.0 | API tùy version | Không mặc định `RedisTemplate` có API cao cấp cho mọi chức năng | Quản lý library/function, ACL, topology |
| `JSON.GET`/`JSON.SET` | Phụ thuộc RedisJSON/Redis Stack/edition triển khai | Có thể cần client module API hoặc native command | Không phải tính năng core của `opsForValue` | Module/command discovery, quyền, schema |
| Redis Search commands | Phụ thuộc phân phối/edition/module Redis Search | Client/module API tùy version | Không có mapping chung tương đương mọi tính năng search | Index lifecycle, planner, phiên bản |
| Redis Pub/Sub | Redis core | API subscribe/pubsub | `RedisMessageListenerContainer`, reactive subscription | Không có durability/replay mặc định |
| Transactions `MULTI/EXEC` | Redis core | Transaction API | `SessionCallback` và cấu hình transaction support | Không là ACID transaction xuyên MongoDB/Redis |
| Pipelining | Redis protocol/client | Client pipeline/async | `executePipelined` | Batch gửi nhiều lệnh; **không** tự atomic |
| Redis Cluster | Server nodes được cấu hình Cluster | Client hỗ trợ cluster topology | `RedisClusterConfiguration` / connection factory | Hash slots, multi-key, DB 0, failover |
| Redis Sentinel | Sentinel + Redis master/replicas | Client hỗ trợ discovery/failover | `RedisSentinelConfiguration` | Sai master, retry, replica lag |
| TLS/ACL | Bật trong Redis hoặc managed service | Driver hỗ trợ TLS/auth | Cấu hình connection factory / Boot properties | Chứng chỉ, credentials, ACL command/key patterns |
| RESP3 | Redis 6+ và negotiation phù hợp | Client/protocol support tùy release | Phụ thuộc driver và Spring Data version | Negotiation và semantics một số kiểu reply |

Các mốc version mang tính **tối thiểu của tính năng Redis core** nơi nêu; khả năng chạy thực tế còn phụ thuộc product edition, ACL và client. Không sao chép bảng vào deployment manifest mà bỏ qua test với phiên bản đang dùng.

### 4.1. Cấu trúc dữ liệu cũng có phiên bản và giới hạn

Redis String, Hash, List, Set, Sorted Set và Stream có lệnh/ngữ nghĩa riêng. **Một object Java** được serialize thành JSON string không tự có truy vấn JSON path, chỉ mục hoặc thao tác update nested field trên Redis core. Cũng vậy, một Redis Hash với fields không tự hỗ trợ transaction nhiều key hoặc tìm kiếm theo mọi field.

Muốn truy vấn phức tạp theo nhiều thuộc tính, phải đánh giá:
- Có thực sự cần Redis cho use case đó không?
- Dữ liệu có thể tổ chức thành key schema/index phụ do ứng dụng duy trì không?
- Có module/edition hỗ trợ tìm kiếm JSON phù hợp không?
- Hay MongoDB/Cassandra/Neo4j mới là nguồn/thành phần đọc đúng loại truy vấn?

**Không ép Redis thành một document database chỉ vì Java có serializer cho POJO.**

## 5. Cấu hình Redis server ảnh hưởng tới những lệnh tưởng như đơn giản

Ngay cả `SET` cũng có thể thất bại vì RAM, ACL, replica role hoặc mạng.

### 5.1. ACL có thể chặn command hoặc key pattern

Redis ACL có thể giới hạn theo user, command categories, tên lệnh và key patterns. Ví dụ (minh họa, không chạy trên production khi chưa được phê duyệt):

```redis
ACL WHOAMI
ACL GETUSER app_user
COMMAND INFO GETEX
```

Tài khoản ứng dụng có thể không được phép gọi `ACL GETUSER` hoặc `COMMAND INFO`. Đó không chứng minh `GETEX` không tồn tại; chỉ chứng minh quyền introspection hạn chế. Trong production, cần **danh sách quyền đã khai báo** và test chính lệnh nghiệp vụ dưới cùng danh tính app.

Các lỗi thường gặp:

- `NOPERM`: command hoặc key pattern không được phép.
- `NOAUTH` / `WRONGPASS`: xác thực thất bại; không được fallback sang user đặc quyền.
- `READONLY`: ghi tới replica/read-only endpoint.
- `CROSSSLOT`: multi-key command/script truy cập các key ở khác hash slots trong Cluster.
- `OOM command not allowed`: memory policy/giới hạn bộ nhớ không cho ghi thêm.
- `ERR unknown command`: server/proxy không có command, command bị rename/disable, hoặc khác phiên bản.
- `MOVED` / `ASK`: trong Cluster, cần client routing/redirect phù hợp.

Không diễn giải các lỗi này như **cache miss**. `GET` trả `nil` khác với việc server từ chối `GET`; một lỗi mạng cũng không đồng nghĩa key không tồn tại.

### 5.2. Memory policy tạo ra “hỗ trợ lệnh nhưng không ghi được”

```conf
maxmemory 512mb
maxmemory-policy noeviction
```

Redis vẫn **hỗ trợ** `SET`, nhưng khi dataset chạm giới hạn, các lệnh đòi thêm RAM có thể bị từ chối. Nếu dùng `allkeys-lru`, `SET` có thể thành công nhưng một key khác bị evict, kể cả key không có TTL. Nếu dùng `volatile-lru` mà không có key với expiration, cũng có thể gặp OOM vì không có ứng viên evict.

Do đó capability contract của cache phải bao gồm:
- Có chấp nhận mất key trước TTL do eviction không?
- Nếu lệnh cache `SET` bị từ chối, API có thể trả dữ liệu nguồn mà bỏ qua cache không?
- Với session, rate limit, idempotency receipt: có thể mất key không, và nếu không thì lưu tại đâu?
- `maxmemory`, RSS, replication/AOF buffers và giới hạn container đã có headroom chưa?

Lệnh hỗ trợ ≠ cam kết dữ liệu sẽ luôn tồn tại.

### 5.3. Persistence và replication không được suy từ API Java

`SET` trả `OK` nghĩa là command được server xử lý theo mức tương ứng, **không có nghĩa mọi replica đã fsync** hoặc backup chứa dữ liệu. Cần đánh giá:
- RDB snapshot, AOF và `appendfsync`.
- Redis replication và thời điểm failover.
- `WAIT` (replica acknowledgment) và `WAITAOF` ở phiên bản/triển khai hỗ trợ.
- RPO/RTO và khả năng khôi phục qua restart/mất node/site.
- TTL, eviction hoặc deletion sau khi ghi được xác nhận.

Không dùng `RedisTemplate.opsForValue().set(...)` như một lời hứa transaction durably committed theo nghĩa của một kho khác.

## 6. Spring Boot, Spring Data Redis và client dependency là ba thứ khác nhau

Một ứng dụng có thể dùng:

```text
Spring Boot application
  + spring-boot-starter-data-redis
    + Spring Data Redis
    + Redis client implementation (commonly Lettuce by default)
      + Redis server endpoint
```

Spring Boot giúp khởi tạo `RedisConnectionFactory`, `RedisTemplate`/`StringRedisTemplate` theo phiên bản và auto-configuration. **Starter không cài Redis server**, không bật cluster hoặc TLS ở bên ngoài, cũng không thay phiên bản server của một managed service.

Ví dụ Gradle dependency (không gắn version riêng khi dùng BOM tương thích của Spring Boot):

```gradle
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-redis'
}
```

Khi chuyển sang Jedis, phải chọn dependency và connection factory tương ứng theo đúng Spring Boot release, tránh tự trộn driver không tương thích với Spring Data. Không chọn ngẫu nhiên “bản Lettuce mới nhất” nếu Spring Data đang sử dụng một API/binary contract cụ thể.

### 6.1. Ví dụ Spring Boot 3.x properties

```yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      timeout: 2s
      connect-timeout: 2s
      ssl:
        enabled: true
```

Cấu hình chỉ minh họa **standalone endpoint với TLS**; môi trường thật cần secrets/certificate trust và topology đúng. Với Spring Boot 2.x, prefix properties có thể khác (ví dụ `spring.redis`); hãy đối chiếu tài liệu phiên bản thật sự đang chạy. Không trộn các mảnh ví dụ YAML của nhiều đời Boot rồi mong mọi cấu hình được bind.

Nếu Redis endpoint **không bật TLS**, cấu hình `ssl.enabled: true` sẽ khiến handshake lỗi; nếu Redis yêu cầu TLS mà client không bật, cũng không thể kết nối thành công. TLS là điều kiện giao tiếp hai phía, không phải một annotation ở Spring service.

### 6.2. Không phải mọi bean tên `RedisTemplate` đều dùng cùng serializer

`StringRedisTemplate` thường phù hợp để thao tác key/value dạng chuỗi, trong khi một `RedisTemplate<String, Object>` có thể sử dụng serializer được cấu hình. Nếu hai service chia sẻ key nhưng có serializer khác, một bên có thể đọc ra bytes không hiểu, hoặc thậm chí không tìm đúng key.

Đối với các cache có schema quan trọng, nên thống nhất:
- Key prefix và cách encode tenant/ID.
- Format value và schema version.
- TTL và cơ chế refresh.
- Serializer cho key, value, hash key/value.
- Cách migrate dữ liệu cũ.
- Đường xử lý invalid format và trường dữ liệu nhạy cảm.

Một key Redis không tự mang thông tin “đây là Java class X”. Chỉ vì Spring Data deserialize được ở một service không có nghĩa Lettuce/Jedis trực tiếp hoặc một service khác hiểu cùng bytes.

## 7. Lettuce, Jedis và abstraction Spring Data: chọn theo nhu cầu

### 7.1. Lettuce

Lettuce xây trên Netty và cung cấp API sync/async/reactive theo phiên bản. Một `RedisClient` có thể quản lý kết nối; những kết nối thích hợp có thể được dùng lại tùy mô hình concurrency và cách API gọi. Synchronous API vẫn **blocking đối với thread gọi**. Một client có async API không tự làm code Spring MVC blocking thành nonblocking.

Ví dụ Lettuce sync:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

final class LettuceBasic {
    static void sample(String uri) {
        RedisClient client = RedisClient.create(uri);

        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {

            RedisCommands<String, String> commands =
                connection.sync();

            // One command: write and set TTL atomically.
            String result = commands.setex(
                "cache:product:42", 120, "available"
            );
            String value = commands.get("cache:product:42");
            Long ttlSeconds = commands.ttl("cache:product:42");

            System.out.println(result + " " + value
                + " " + ttlSeconds);
        } finally {
            client.shutdown();
        }
    }
}
```

Ví dụ tạo client cho chương trình ngắn. Trong web service, không tạo/shutdown `RedisClient` mỗi request; quản lý lifecycle trong DI, cùng timeout và connection reuse phù hợp. URI phải đến từ cấu hình/secret management.

### 7.2. Jedis

Jedis cũng cung cấp Redis command API và cách quản lý kết nối/pool theo phiên bản. Khi đánh giá Jedis nên kiểm tra:
- Kiểu client đang dùng (`JedisPooled`, `JedisCluster` hoặc API tương ứng version).
- Cách quản lý pool/timeouts.
- Cluster topology refresh, MOVED/ASK và failover.
- Tính năng Streams/Functions/module API tại version cụ thể.
- Cách Spring Data Redis tích hợp Jedis qua `JedisConnectionFactory` nếu sử dụng framework.

Không dựa trên ví dụ API của Jedis 3.x để viết code cho 5.x/6.x, hoặc nhầm một phương thức của Lettuce sang Jedis: **tên lệnh Redis giống nhau không đồng nghĩa tên phương thức Java giống nhau**.

### 7.3. Chọn cấp API nhỏ nhất giải quyết đúng bài toán

| Bài toán | Gợi ý điểm bắt đầu |
| --- | --- |
| Cache `GET/SET EX/DEL` thông thường trong Spring Boot | `StringRedisTemplate` hoặc Spring Cache |
| Đọc/ghi Redis cấu trúc dữ liệu thông thường với typed mapping | `RedisTemplate` + serializer được thiết kế |
| Thao tác reactive đúng end-to-end | `ReactiveRedisTemplate` + Lettuce connection factory phù hợp |
| Pub/Sub trong Spring | `RedisMessageListenerContainer` hoặc reactive API theo stack |
| Streams consumer group trong Spring | `StreamOperations`, listener container theo phiên bản |
| Lệnh rất mới Spring Data chưa expose | Native Lettuce/Jedis command trong adapter có test, hoặc script/function nếu phù hợp |
| Điều khiển topology cụ thể / low-level | Client direct/connection factory được cấu hình rõ |
| Lấy một object bằng ID với nhiều query động | Cân nhắc Redis có thật là kho đọc phù hợp hay nên dùng MongoDB |

Không có lợi ích khi “ép mọi command đi qua repository” nếu `RedisRepository` không biểu diễn được yêu cầu semantic, hoặc khi framework abstraction làm mất các options cần kiểm soát.

## 8. Serializer và mapping: API có sẵn vẫn có thể đọc sai dữ liệu

Ví dụ Java gọi:

```java
redisTemplate.opsForValue().set("shipment:101", shipment);
```

Điều gì thực sự được lưu? Phụ thuộc serializer của `RedisTemplate`:
- Key được encode thành bytes thế nào?
- Value dùng String, JSON, JDK serialization hoặc codec khác?
- Class/package rename có phá khả năng đọc dữ liệu cũ không?
- Có ghi type metadata hoặc thông tin nhạy cảm ngoài ý muốn không?
- Một service dùng Lettuce trực tiếp có đọc được bytes ấy không?

### 8.1. Chiến lược an toàn cho cache chia sẻ

Một format value có version tường minh:

```json
{
  "schemaVersion": 2,
  "shipmentId": "S-101",
  "status": "DELIVERED",
  "sourceVersion": 43,
  "cachedAt": "2026-11-29T09:00:00Z"
}
```

Các service phải thống nhất JSON keys, charset, time format và quy tắc tương thích ngược. Có `sourceVersion` giúp quyết định một read model có đạt mức tối thiểu không; nhưng JSON field chỉ có ý nghĩa nếu nó được phát ra từ **nguồn có thẩm quyền** và pipeline bảo toàn thứ tự/version.

Không dùng JDK native serialization cho dữ liệu chưa tin cậy hoặc chia sẻ qua nhiều ngôn ngữ: khó kiểm soát schema và có rủi ro bảo mật khi deserialize không an toàn. JSON cũng không tự an toàn nếu một thư viện được cấu hình polymorphic typing không giới hạn; cần chọn schema/allowlist rõ ràng.

### 8.2. Redis Hash không tự là một relational/document query

`HashOperations.put("shipments:S-101", "status", "DELIVERED")` ghi field vào hash. Nó không làm Redis hỗ trợ arbitrary `WHERE status = ...` trên mọi hash. Nếu cần tìm theo status, ứng dụng phải duy trì index phụ có transaction/consistency thích hợp hoặc sử dụng hệ truy vấn được thiết kế cho mục đích đó.

Spring Data Redis repositories có mapping cho một số mô hình entity/hash và hỗ trợ cơ chế index theo metadata trong các trường hợp cụ thể. Nhưng khả năng ấy **không đồng nghĩa Redis core đã có query optimizer như MongoDB**, và cập nhật index phụ cần được kiểm tra khi TTL, eviction và thao tác ngoài repository xảy ra.

## 9. Feature detection: quan sát server và quyền mà không phụ thuộc introspection quyền cao

Trong môi trường test/quản trị được phép, một số lệnh hữu ích:

```redis
INFO server
INFO memory
INFO replication
INFO modules
COMMAND INFO GETEX
COMMAND INFO FCALL
MODULE LIST
ACL WHOAMI
CONFIG GET maxmemory
CONFIG GET maxmemory-policy
```

Chúng có thể bị chặn bởi ACL hoặc giới hạn của managed service. Không để startup ứng dụng **thất bại chỉ vì tài khoản tối thiểu không được phép đọc `CONFIG GET`**, nếu ứng dụng không cần lệnh đó để thực hiện nghiệp vụ.

Cách xây capability verification đáng tin hơn là phối hợp:

1. **Deployment contract**: vận hành công bố Redis version/edition, topology, module, memory policy và ACL.
2. **Client/library BOM**: khóa phiên bản Spring Boot/Spring Data/Lettuce/Jedis và liệt kê API sử dụng.
3. **Integration test**: chạy đúng lệnh với cùng user/endpoint/topology và kiểm tra semantics.
4. **Runtime readiness**: kiểm tra kết nối và các điều kiện tối thiểu mà ứng dụng thật sự cần, không đòi quyền admin.
5. **Observability**: nhận diện rõ lỗi command unsupported, NOPERM, CROSSSLOT, READONLY, OOM và timeouts.

Một lệnh `COMMAND INFO GETEX` trả metadata cho thấy server hiểu lệnh, **chưa** chứng minh user được phép thực thi nó, command hoạt động đúng qua proxy, hoặc mã Java dùng đúng endpoint. Với một hệ thống điều phối tới nhiều node, việc check chỉ **một node** có thể chưa đủ; đặc biệt khi đang rolling upgrade cluster.

### 9.1. Đừng phát hiện capability bằng cách bắt mọi lỗi rồi downgrade âm thầm

Ví dụ sai:

```java
try {
    return sessionStore.getAndExpire(sessionId, ttl);
} catch (Exception ex) {
    // Downgrade to non-atomic GET + EXPIRE.
    return sessionStore.getThenExpire(sessionId, ttl);
}
```

Lỗi có thể là `NOPERM`, timeout, network partition, Redis OOM hoặc server command không hỗ trợ. Một fallback chạy hai lệnh có thể **đổi semantics** mà caller không biết, hoặc làm trầm trọng thêm lỗi. Cần phân loại lỗi, xác định trước fallback có được phép và tương đương trong phạm vi hợp đồng hay không; với thao tác quan trọng, fail closed khi không có bảo đảm.

## 10. Trường hợp xuyên ba tầng: `GETEX` cho sliding session TTL

Yêu cầu nghiệp vụ: khi người dùng truy cập ứng dụng, đọc token phiên và gia hạn thời gian không hoạt động tới 30 phút; toàn bộ phiên có thể còn bị giới hạn tối đa 24 giờ kể từ đăng nhập.

Ở Redis, `GETEX key EX 1800` đọc và đặt lại expiry **trong cùng một lệnh**. Để sử dụng thành công:

| Tầng | Điều kiện |
| --- | --- |
| Redis server | Redis hỗ trợ `GETEX` (từ 6.2), endpoint là writable, ACL cho phép |
| Java client | Phiên bản client có lệnh `GETEX` hoặc native execution phù hợp |
| Spring Data Redis | Phiên bản hỗ trợ `ValueOperations.getAndExpire`; bean thực thi đúng driver |
| Application | Session key thuộc người dùng/tenant, TTL nằm trong hạn tuyệt đối, lỗi không bị hiểu là session absent |
| Deployment | TLS, auth, topology, failover, timeout phù hợp; không cho phép evict key nếu nghiệp vụ cấm |

### 10.1. API Spring Data Redis (ở release hỗ trợ)

```java
import java.time.Duration;
import java.util.Optional;

import org.springframework.data.redis.core.StringRedisTemplate;

final class SlidingSessionStore {
    private final StringRedisTemplate redis;

    SlidingSessionStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    Optional<String> readAndRefresh(
        String opaqueSessionKey,
        Duration idleTtl
    ) {
        if (idleTtl.isZero() || idleTtl.isNegative()) {
            throw new IllegalArgumentException("idleTtl");
        }

        // Spring Data Redis versions that support this operation
        // delegate to the corresponding server command.
        String token = redis.opsForValue()
            .getAndExpire(opaqueSessionKey, idleTtl);

        return Optional.ofNullable(token);
    }
}
```

`Optional.empty()` ở đây chỉ biểu diễn **server đã trả không có value** khi lời gọi thành công; Redis connectivity error, ACL denial, timeout, lỗi serializer hoặc command unsupported phải được xử lý **riêng**, không biến thành `Optional.empty()`.

Mã chưa thực thi hạn tuyệt đối 24 giờ. Trong ứng dụng thật, cần kiểm tra `absoluteExpiresAt` từ session record tin cậy và giới hạn TTL theo thời gian còn lại, hoặc thực hiện kiểm tra/refresh nguyên tử nếu session store cần bảo đảm không vượt hạn khi có concurrent requests.

### 10.2. Fallback Lua khi đã chấp nhận và kiểm thử

Nếu deployment không có `GETEX` nhưng cho phép `EVAL`, một script có thể cung cấp **đọc + đổi TTL nguyên tử ở phạm vi một key**:

```lua
-- KEYS[1] = session key
-- ARGV[1] = duration milliseconds, validated > 0
local value = redis.call('GET', KEYS[1])
if not value then
    return nil
end

redis.call('PEXPIRE', KEYS[1], tonumber(ARGV[1]))
return value
```

Tuy nhiên script không tự áp dụng hạn tuyệt đối của session và không giải quyết persistence/failover. Cần kiểm tra `EVAL` ACL, khả năng script chạy trong Redis Cluster, timeout và thư viện Spring Data hỗ trợ `RedisScript`. Nếu callback từ Java gặp network timeout sau khi script chạy, kết quả đọc có thể chưa tới Java; không được coi đó là key không tồn tại.

**Đừng “fallback” từ `GETEX` sang `GET` rồi `EXPIRE` mà tuyên bố hoàn toàn tương đương**, vì hai command không có ranh giới nguyên tử như một lệnh hoặc một script.


## 11. Pipelining, `MULTI/EXEC`, Lua và Functions không thay thế nhau

Bốn cơ chế này có thể xuất hiện trong Java client hoặc Spring Data Redis, nhưng giải quyết **bốn vấn đề khác nhau**.

| Cơ chế | Mục tiêu chính | Có atomic trên tập lệnh không? | Những giới hạn cần hiểu |
| --- | --- | --- | --- |
| **Pipelining** | Giảm round trips khi gửi nhiều command | **Không**; các lệnh không tự thành một transaction | Có thể áp dụng một phần khi lỗi; trả kết quả theo batch |
| **`MULTI/EXEC`** | Xếp lệnh rồi thực thi tuần tự như một transaction Redis | Không có lệnh client khác xen vào trong `EXEC`; không phải rollback SQL | Lỗi runtime ở một lệnh không tự rollback các lệnh khác |
| **Lua `EVAL`** | Tính toán và thay đổi dữ liệu atomically trong một lần script chạy | Script được thực thi atomically theo mô hình Redis | Script lỗi giữa chừng không tự rollback các thay đổi trước; có ràng buộc slot |
| **Redis Functions `FCALL`** | Đăng ký/chạy logic server-side được quản lý như library | Chạy theo ngữ nghĩa atomic execution của function | Cần Redis hỗ trợ Functions, ACL, triển khai library/version, cluster routing |

### 11.1. Pipelining của Spring Data Redis

Một ví dụ tối giản:

```java
import java.nio.charset.StandardCharsets;
import java.util.List;

import org.springframework.data.redis.connection.RedisConnection;
import org.springframework.data.redis.core.RedisCallback;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisPipelineExample {
    private final StringRedisTemplate redis;

    RedisPipelineExample(StringRedisTemplate redis) {
        this.redis = redis;
    }

    List<Object> writeThenRead(String key, String value) {
        byte[] k = key.getBytes(StandardCharsets.UTF_8);
        byte[] v = value.getBytes(StandardCharsets.UTF_8);

        return redis.executePipelined(
            (RedisCallback<Object>) connection -> {
                connection.stringCommands().set(k, v);
                connection.stringCommands().get(k);
                return null; // Pipeline callback returns null.
            }
        );
    }
}
```

`executePipelined` có thể trả danh sách các kết quả theo thứ tự của các lệnh, được giải mã theo serializer tương ứng. Nhưng **nó không bảo đảm nguyên tử**: nếu server nhận lệnh đầu mà kết nối lỗi trước lệnh hai, lệnh đầu có thể đã được áp dụng.

Trong Redis Cluster, pipelining qua nhiều slots còn phụ thuộc client phân luồng và routing. Không sao chép cách xử lý pipeline ở standalone sang Cluster mà không kiểm thử key distribution và kết quả từng lệnh.

### 11.2. Spring `@Transactional` không tự bao Redis trong cùng transaction với MongoDB

```java
@org.springframework.transaction.annotation.Transactional
public void changeOrderAndEvictCache(String id) {
    mongoRepository.updateStatus(id, "PAID");
    redisTemplate.delete("cache:order:" + id);
}
```

Code giả định hai adapter tồn tại. Annotation này **không đồng nghĩa** MongoDB update và Redis `DEL` đã tham gia **một distributed transaction**. Ngữ nghĩa `@Transactional` phụ thuộc transaction manager và resource; Spring Data Redis transaction support cũng cần cấu hình riêng cho các thao tác tương ứng, không phải mặc định mọi `RedisTemplate` command được đưa vào `MULTI/EXEC`.

Nếu cập nhật nguồn xong và cache invalidation lỗi, trạng thái hợp lý có thể là **source committed, cache invalidation pending**. Outbox/change-event với consumer idempotent thường rõ ràng hơn là giả định một annotation làm hai kho commit atomically.

### 11.3. `MULTI/EXEC` không có rollback giống quan hệ

Trong Redis:

```redis
MULTI
SET cache:order:101 "PAID"
INCR stats:paid-orders
EXEC
```

Các lệnh được enqueue rồi chạy khi `EXEC`; một lỗi runtime ở một lệnh không tự khôi phục các thay đổi trước đó theo cách transaction RDBMS rollback tất cả. `WATCH` hỗ trợ optimistic locking có điều kiện theo key, nhưng cũng cần xử lý retry/expiry/eviction đúng ngữ nghĩa.

Nếu Java timeout trong hoặc sau `EXEC`, **kết quả có thể chưa xác định**: server có thể đã thực thi cả batch dù response bị thất lạc. Không retry `INCR` tùy tiện chỉ vì không nhận `EXEC` response.

### 11.4. Spring Data Redis chạy Lua script

Ví dụ script **xóa một lock chỉ khi token chủ sở hữu khớp**, tránh việc một caller xóa lock đã hết hạn và chuyển sang chủ mới:

```java
import java.util.List;

import org.springframework.data.redis.core.RedisScript;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisLockRelease {
    private static final String RELEASE_LUA = """
        if redis.call('GET', KEYS[1]) == ARGV[1] then
            return redis.call('DEL', KEYS[1])
        end
        return 0
        """;

    private final StringRedisTemplate redis;
    private final RedisScript<Long> releaseScript =
        RedisScript.of(RELEASE_LUA, Long.class);

    RedisLockRelease(StringRedisTemplate redis) {
        this.redis = redis;
    }

    long release(String key, String ownerToken) {
        Long released = redis.execute(
            releaseScript, List.of(key), ownerToken
        );
        if (released == null) {
            throw new IllegalStateException(
                "No Redis script result");
        }
        return released;
    }
}
```

Ví dụ dùng **Java text blocks** (Java 15+) và Spring Data Redis có `RedisScript` tương ứng. Không đưa `ownerToken` vào log/metric công khai. Lock này phục vụ tối ưu cạnh tranh cache refill; nó không phải cơ chế chứng minh thanh toán hay giữ tồn kho exactly once.

Khi script tác động nhiều key trên Redis Cluster, tất cả các key mà script truy cập phải được khai báo và thỏa **same hash slot**, theo các ràng buộc của Redis Cluster. Script cần biết trước phạm vi keys, không dùng cách tạo tên key tùy ý trong script rồi truy cập sang shard khác.

### 11.5. Functions không tương đương “Lua method có sẵn trong Spring”

Redis Functions (từ Redis 7.0 trong các triển khai hỗ trợ) cho phép đăng ký library rồi gọi `FCALL`. Nhưng:
- Java client phải có API tương ứng hoặc cách gửi native command.
- Spring Data Redis có thể không expose tất cả thao tác quản trị Functions ở release đang dùng.
- Quản lý `FUNCTION LOAD`, quyền ACL, rollout và naming/version là trách nhiệm của deployment.
- Functions chạy trên server và cần cùng quy tắc cluster/atomicity phù hợp; không biến lời gọi sang MongoDB/Neo4j thành một transaction.
- Tính bền/replication của function libraries chịu cơ chế Redis deployment; cần test restart và failover.

Không dùng `EVAL` chỉ để né quyền `FUNCTION LOAD` nếu policy của tổ chức yêu cầu vận hành qua library được review; và không đòi tài khoản ứng dụng có quyền nạp code server-side khi nó chỉ cần gọi function đã triển khai.

## 12. Redis Cluster: hỗ trợ topology ở driver không giải quyết multi-key semantics

Redis Cluster chia keyspace theo **16.384 hash slots**. Client thường định tuyến key tới node phụ trách slot, theo dõi topology và xử lý redirect `MOVED`/`ASK`. Một Java client có cluster support không đồng nghĩa mọi thao tác đa key từ standalone giữ nguyên ngữ nghĩa.

Ví dụ:

```redis
MGET customer:101:profile customer:102:profile
```

Nếu hai key nằm ở slot khác nhau, lệnh multi-key trên Cluster có thể bị từ chối theo quy tắc cross-slot, trừ khi client có logic **tách thao tác** thành nhiều command; nếu nó tách, kết quả không tự là một snapshot nguyên tử. Đừng suy rằng Spring Data `multiGet` có đảm bảo giao dịch đa shard.

### 12.1. Hash tags để đặt những key có quan hệ cùng slot

Ví dụ:

```text
cart:{TENANT-1:101}:items
cart:{TENANT-1:101}:version
cart:{TENANT-1:101}:receipt:OP-101
```

Phần trong `{...}` được dùng làm hash tag trong Redis Cluster theo cơ chế xác định slot, nên các key có **cùng tag** được bố trí cùng slot. Điều này giúp một script/transaction thực hiện nhiều key liên quan trong phạm vi hỗ trợ của Redis Cluster.

Tuy nhiên:
- Hash tag không tạo distributed transaction giữa các **tenant** khác nhau.
- Đặt mọi key vào cùng hash tag có thể dồn tải/bộ nhớ vào một slot, phá hiệu quả sharding.
- Hai key cùng slot nhưng không có kiểm soát key schema/TTL có thể gây mất dữ liệu khi eviction.
- Nếu Redis Cluster dùng proxy hoặc managed service, cần kiểm tra routing và giới hạn cụ thể.

### 12.2. Spring Data Redis cấu hình Cluster

Spring Data Redis có `RedisClusterConfiguration` và connection factory tương ứng. Khi Spring Boot được cấu hình dùng cluster nodes, Boot có thể tạo kết nối phù hợp với client đã chọn.

Không sử dụng `RedisStandaloneConfiguration` rồi trỏ vào một cluster node và tin rằng mọi `MOVED` đều được xử lý giống native cluster client. Cần xác minh:
- Đường kết nối tới **advertised node addresses** (đặc biệt trong Kubernetes/NAT).
- TLS và ACL áp dụng tới từng node/proxy.
- Tần suất/điều kiện topology refresh khi failover và resharding.
- Cách client xử lý multi-key, pipelining, scripting, Pub/Sub và Streams trong cluster.
- Chỉ dùng database index phù hợp: Redis Cluster thường làm việc với **database 0**, không dùng `SELECT` tới nhiều logical DB như standalone.

Các API Spring Data có thể chạy được cho standalone nhưng không có cùng chi phí hoặc tính khả dụng ở Cluster. Khi đổi topology, **phải chạy lại integration tests**, không chỉ đổi URL.

### 12.3. TTL và eviction theo shard

`maxmemory` và eviction chịu điều kiện từng node. Một shard nóng có thể evict nhiều key dù các shard khác còn RAM. Nếu key idempotency quan trọng nằm trong một memory pool dùng `allkeys-lru`, cluster routing không bảo vệ nó khỏi eviction.

Theo dõi `used_memory`, `evicted_keys`, `expired_keys`, latency và lỗi OOM **trên từng node**, không chỉ dashboard tổng.

## 13. Redis Sentinel: kết nối được master chưa có nghĩa failover an toàn

Sentinel giúp phát hiện master và chuyển vai trò trong deployment được cấu hình phù hợp. Client kết nối tới các Sentinel endpoints, khám phá master/replicas và có thể theo dõi thay đổi topology.

Spring Data Redis có `RedisSentinelConfiguration`; Lettuce và Jedis có cơ chế hỗ trợ Sentinel theo phiên bản. Nhưng cần kiểm tra:

1. Tên master logic và endpoints Sentinel đúng không?
2. Client có quyền auth tới **Sentinel** và **Redis data nodes** không? Đây có thể là hai lớp credentials khác nhau.
3. Client có reconnect và tìm master mới sau failover không?
4. Ghi đang thực hiện ngay lúc failover trả timeout/unknown outcome thế nào?
5. `readFrom` replica (nếu cấu hình) có gây đọc dữ liệu cũ so với yêu cầu nghiệp vụ không?
6. TTL, AOF/replication và RPO có phù hợp với những ghi đã được ACK không?

Không đánh đồng **Sentinel discovery** với **strong consistency**. Sentinel có thể giúp duy trì đường tới master mới, nhưng không làm async replication tự biến thành commit quorum với disk durability.

## 14. Streams và Pub/Sub: abstraction giống “message” nhưng bảo đảm khác

Redis có hai họ cơ chế dễ bị nhầm:

- **Pub/Sub**: phát thông báo cho subscriber đang kết nối; mặc định không có durable backlog/replay giống message queue.
- **Redis Streams**: ghi sự kiện có ID vào cấu trúc stream; hỗ trợ consumer groups, pending entries và acknowledgment, với retention/trimming và persistence theo Redis deployment.

| Yêu cầu | Pub/Sub | Streams |
| --- | --- | --- |
| Fan-out realtime khi subscriber online | Phù hợp | Có thể thực hiện theo mô hình consumer |
| Consumer offline rồi đọc bù | Không có log bền/replay mặc định | Có thể, khi entry còn được giữ |
| Consumer group chia việc | Không theo cùng mô hình | Có consumer groups |
| `XACK` xác nhận xử lý | Không | Có |
| Retention, trimming | Không có stream entry để trim | Phải cấu hình/chủ động quản lý |
| Exactly-once business effect | Không | **Không tự động**, dù có XACK |

### 14.1. Dùng Spring Data `StreamOperations`

Ví dụ ghi sự kiện với `StringRedisTemplate`:

```java
import java.util.Map;

import org.springframework.data.redis.connection.stream.RecordId;
import org.springframework.data.redis.core.StringRedisTemplate;

final class RedisEventPublisher {
    private final StringRedisTemplate redis;

    RedisEventPublisher(StringRedisTemplate redis) {
        this.redis = redis;
    }

    RecordId publishDelivery(String shipmentId, String eventId) {
        RecordId id = redis.opsForStream().add(
            "events:deliveries",
            Map.of(
                "eventId", eventId,
                "shipmentId", shipmentId,
                "eventType", "DELIVERED"
            )
        );
        if (id == null) {
            throw new IllegalStateException("No stream record ID");
        }
        return id;
    }
}
```

Một `RecordId` từ `XADD` là kết quả của Redis stream append theo ngữ nghĩa của lệnh, **không** là bằng chứng sự kiện đã được consumer xử lý, đã `XACK` hay đã sống sót qua mọi crash. Cần cấu hình AOF/replication/backup tương ứng với RPO của event.

Đối với consumer groups, phải xử lý:
- Tạo group ở trạng thái hợp lệ và quyền command.
- `XREADGROUP`, `XACK` sau khi effect nghiệp vụ được bảo vệ.
- Pending entries, consumer crash, reclaim (`XAUTOCLAIM`/`XCLAIM` tùy version) và event trùng.
- Retention (`XTRIM`) không xóa entry còn cần cho consumer theo hợp đồng.
- Không phụ thuộc `EXPIRE` trên **cả stream key** để xóa từng event đã xử lý.

### 14.2. Abstraction Spring có thể che một số chi tiết cần chọn

`StreamMessageListenerContainer` và `StreamOperations` rất tiện cho Java/Spring, nhưng ứng dụng vẫn phải xác định commit offset, thời điểm ACK, backpressure, consumer concurrency và poison messages. “Đã có stream listener” không tự là at-least-once đúng trong mọi failure path.

Nếu cần durable events về giao dịch quan trọng, cũng nên so sánh Redis Streams với broker chuyên dụng theo yêu cầu retention, multi-region durability, throughput, replay và vận hành. Không đổi Pub/Sub sang Streams chỉ vì hai API đều dùng từ “message”.

## 15. Reactive Redis: nonblocking chỉ khi cả luồng không chặn

Spring Data Redis có `ReactiveRedisTemplate` và `ReactiveStringRedisTemplate` trong stack tương ứng. API phản hồi `Mono`/`Flux`, thường dùng với Lettuce trong tích hợp Spring Data.

```java
import java.time.Duration;
import reactor.core.publisher.Mono;

import org.springframework.data.redis.core.ReactiveStringRedisTemplate;

final class ReactiveTrackingCache {
    private final ReactiveStringRedisTemplate redis;

    ReactiveTrackingCache(ReactiveStringRedisTemplate redis) {
        this.redis = redis;
    }

    Mono<String> get(String key) {
        // Empty Mono means Redis returned no value
        // only if operation completed successfully.
        return redis.opsForValue().get(key);
    }

    Mono<Boolean> put(String key, String value) {
        return redis.opsForValue().set(
            key, value, Duration.ofMinutes(3)
        );
    }
}
```

**Không làm thế này trong reactive request pipeline**:

```java
String status = reactiveRedis.opsForValue()
    .get(key)
    .block(); // Biến một đoạn reactive thành blocking.
```

Dùng `block()` trong event-loop làm giảm khả năng xử lý đồng thời và có thể gây nghẽn. Nếu nguồn fallback là một MongoDB client blocking hoặc xử lý CPU nặng, toàn luồng không tự trở nên nonblocking chỉ vì Redis dùng `Mono`; cần chọn kiến trúc và scheduler phù hợp.

### 15.1. `Mono.empty()` khác `Mono.error(...)`

Với `ReactiveStringRedisTemplate`:
- `Mono.just(value)`: Redis trả giá trị hợp lệ.
- `Mono.empty()`: Redis báo key/value vắng mặt theo ngữ nghĩa phép đọc.
- `Mono.error(...)`: lỗi kết nối, ACL, timeout, serializer hoặc server.

Không viết `onErrorResume(error -> Mono.empty())` cho mọi lỗi mà không công bố fallback: nó biến Redis outage thành cache miss và có thể tạo retry storm dồn xuống nguồn chính. Đối với tracking cache có nguồn tái tạo được, có thể chọn fallback có kiểm soát; với session hoặc receipt quan trọng cần **fail closed** theo yêu cầu.

### 15.2. Backpressure và pipeline

`Flux` không tự hạn chế số command được phát tới Redis nếu code dùng `flatMap` concurrency không giới hạn. Với hàng triệu key, phải giới hạn concurrency, batch size, deadline và payload; cần đo mức sử dụng connection buffers. Reactive cũng không làm `KEYS *` trở nên an toàn trên production.

## 16. Spring Cache: abstraction thuận tiện nhưng không hiểu mọi Redis command

Spring Cache cung cấp `@Cacheable`, `@CachePut`, `@CacheEvict` và `CacheManager`. Khi dùng `RedisCacheManager`, cache entries được lưu trên Redis theo cấu hình TTL/serializer.

Ví dụ:

```java
import java.time.Duration;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;

@Configuration
class CacheConfiguration {
    @Bean
    RedisCacheManager cacheManager(
        RedisConnectionFactory factory
    ) {
        RedisCacheConfiguration defaults =
            RedisCacheConfiguration.defaultCacheConfig()
                .entryTtl(Duration.ofMinutes(5))
                .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
            .cacheDefaults(defaults)
            .build();
    }
}
```

Điều này cung cấp TTL mặc định cho cache dùng manager trên, nhưng **không đồng nghĩa** mọi key do Lettuce trực tiếp hoặc `RedisTemplate` ghi đều có TTL 5 phút. Cũng không tạo read-your-writes: một cache hit có thể trả phiên bản cũ sau khi nguồn MongoDB đã cập nhật.

### 16.1. Một `@Cacheable` không tự bảo đảm đủ mới

```java
@org.springframework.cache.annotation.Cacheable(
    cacheNames = "productCards",
    key = "#tenantId + ':' + #productId"
)
public ProductCard findProduct(
    String tenantId,
    String productId
) {
    return productSource.load(tenantId, productId);
}
```

`ProductCard` và `productSource` là thành phần ứng dụng minh họa. Vận hành thực tế cần:
- `tenantId` lấy từ identity được xác thực, không tin vào tham số do caller giả mạo.
- Không cache giá/ tồn kho để quyết định thanh toán nếu bản cũ có thể gây sai invariant.
- Invalidate/refresh khi nguồn thay đổi; không chỉ dựa vào TTL như bằng chứng đủ mới.
- Giới hạn cache size/RAM, định nghĩa eviction và ứng phó khi Redis lỗi.
- Tránh nhiều instance đồng thời cache-fill gây stampede.
- Kiểm soát cache key/version/serializer khi thay đổi code.

### 16.2. Transaction-aware cache không thay distributed transaction

Spring Cache có những tùy chọn tương tác với transaction synchronization ở tầng framework, nhưng chúng không làm Redis cache mutation và MongoDB transaction commit nguyên tử xuyên database. Cần thiết kế outbox hoặc workflow cập nhật cache sau commit có thể retry, và coi lag của projection/cache là một thuộc tính được công bố.

## 17. RedisJSON, Search và những feature phụ thuộc edition/module

Một lỗi thiết kế là đánh đồng **JSON serialization** với **RedisJSON commands**.

- `StringRedisTemplate.opsForValue().set(key, "{\"x\":1}")` ghi **String JSON** vào Redis.
- `JSON.SET`/`JSON.GET` thao tác **JSON document path** chỉ khả dụng khi Redis deployment hỗ trợ các lệnh tương ứng qua module/distribution/edition.
- Redis Search có tập lệnh/index/query khác và không phát sinh chỉ vì Java client có một method `search`.

Ví dụ hai cách:

```redis
SET product:42 "{\"id\":42,\"price\":250000}"
GET product:42
```

So với deployment có RedisJSON:

```redis
JSON.SET product:42 $ '{"id":42,"price":250000}'
JSON.GET product:42 $.price
```

Câu thứ hai sẽ thất bại trên Redis core không hỗ trợ `JSON.*` hoặc nếu ACL không cho phép; các đường dẫn JSONPath và kết quả trả về còn có ngữ nghĩa riêng.

### 17.1. Kiểm tra ba tầng cho một module command

| Tầng | Câu hỏi |
| --- | --- |
| Redis server | Distribution/managed service đã bật RedisJSON/Redis Search? Command hiện hữu? |
| ACL/module | Tài khoản ứng dụng được phép `JSON.GET`/`JSON.SET`, index read/write theo phạm vi? |
| Java client | Lettuce/Jedis phiên bản này có API module chuyên dụng hay phải gửi custom command? |
| Spring Data Redis | Có abstraction đủ cho lệnh cần dùng? Nếu không, adapter native có test đúng không? |
| Application | Dữ liệu là Redis String hay RedisJSON document? Schema, mapping và TTL của key là gì? |
| Operations | Module index/RAM/quota, backup/restore và rolling upgrade được hỗ trợ không? |

**Không** giả định mọi Redis managed service hay Redis phiên bản mới đều có bộ lệnh module giống nhau. Các nhà cung cấp có thể gói Redis, Redis Stack hoặc Redis-compatible service với mức hỗ trợ command khác nhau. Cần xác minh hợp đồng sản phẩm và chạy integration test.

### 17.2. Khi Spring Data không có một API cao cấp

Có thể dùng native Lettuce/Jedis command trong adapter riêng, với các điều kiện:

1. Chính lệnh có mặt ở Redis server.
2. Client cho phép gửi command với codec/RESP đúng.
3. ACL và topology cho phép.
4. Không làm rò rỉ client internals qua domain interface.
5. Có test mã trả lỗi/timeout và schema decoding.
6. Có phương án upgrade hoặc disable feature khi deployment khác.

Không “dùng `execute(StringRedisTemplate... )` bất kỳ” mà bỏ qua output serialization và thread safety; một native command thiếu codec đúng có thể chạy nhưng nhận dữ liệu sai kiểu.

### 17.3. Feature được phát hành mới không phải lúc nào cũng phù hợp use case

Hash-field expiration (`HEXPIRE` ở Redis 7.4+ hỗ trợ) có thể giúp giữ TTL riêng cho field của một Redis Hash, nhưng không biến mọi member của List/ZSet/Stream thành đối tượng có TTL riêng. Redis Functions giảm một số vấn đề quản lý scripts nhưng không tự làm callback thanh toán bên ngoài idempotent.

Với những feature mới, ưu tiên thử nghiệm:
- Lệnh thực, giá trị trả và tình huống lỗi.
- Compatibility với client và Spring Data version đang dùng.
- Cluster/Sentinel/failover.
- Persistence và replication.
- ACL và observability.
- Migrations từ mô hình cũ.

Nếu một feature chỉ giúp giảm vài dòng Java nhưng buộc upgrade toàn bộ Redis Cluster và thay ACL nhạy cảm, cần so sánh lợi ích/chi phí thay vì dùng ngay.


## 18. Thiết kế adapter Java theo contract thay vì theo tên thư viện

Domain service không nên hỏi “Lettuce có method `getex` không?” tại mỗi request. Nó nên diễn đạt **ngữ nghĩa nghiệp vụ**, còn adapter đảm bảo điều kiện kỹ thuật để thực thi.

```java
import java.time.Duration;
import java.util.Optional;

record SessionKey(String value) {}
record SessionValue(String token, long absoluteExpiresAtEpochMs) {}

interface SessionAccessPort {
    // Bảo vệ sliding timeout và absolute expiry
    // theo hợp đồng được định nghĩa và kiểm thử.
    Optional<SessionValue> readAndRefresh(
        SessionKey key, Duration idleDuration
    );
}

interface CachePort {
    Optional<String> read(String key);
    void putWithTtl(
        String key, String value, Duration ttl
    );
    void invalidate(String key);
}
```

Hai port có yêu cầu khác nhau:

- `CachePort` phục vụ dữ liệu **tái tạo được**: cache miss hợp lệ; Redis outage có thể dẫn tới fallback nguồn.
- `SessionAccessPort` phục vụ phiên có quy tắc bảo mật: đọc+gia hạn phải đúng hạn và quyền; nếu Redis lỗi có thể phải từ chối tạm thời, không trả “không có session” giả.

**Adapter không được tự downgrade semantics.** Nếu một deployment không có `GETEX` và cũng không được chạy Lua tương đương, adapter nên từ chối khởi tạo hoặc công bố feature unavailable thay vì dùng hai lệnh không nguyên tử mà vẫn giữ cùng method name.

### 18.1. Capability manifest để tránh suy đoán theo tên version

Một contract môi trường minh họa (không phải file mới cần tạo trong nhiệm vụ):

```yaml
redisCapabilities:
  topology: cluster
  minimumRedisVersion: "7.0"
  required:
    - set-with-expiration
    - getex
    - stream-consumer-groups
  optional:
    - server-side-functions
  disabled:
    - arbitrary-json-module-commands
    - hash-field-expiration
  operational:
    applicationAclCanUseGetex: true
    applicationAclCanUseEval: false
    crossSlotWritesAllowed: false
    nonEvictableReceiptsStoredElsewhere: true
```

Manifest là **contract triển khai**, không tự là cấu hình Redis. Trường `minimumRedisVersion` không thay thế kiểm tra ACL, module, proxy và rollout; nhóm `disabled` có thể xuất phát từ chính sách tổ chức dù server hiểu command.

Deployment pipeline nên so khớp manifest với artifact Java (BOM, client driver, Spring Data) và chạy smoke/integration tests cùng permissions. Trong rolling upgrade, không bật tính năng chỉ có trên một phần nodes cho tới khi đủ điều kiện trên toàn tuyến request.

### 18.2. Không dùng feature flags để bỏ qua bất biến nghiệp vụ

Feature flag hữu ích khi tắt optional cache, chuyển serializer hoặc chọn giữa hai read paths. Nhưng nếu nghiệp vụ cần ghi lặp an toàn, **không được tắt idempotency** khi Redis tạm thời không hỗ trợ script. Thiếu capability có thể khiến **use case không khả dụng**; đó đôi khi là lựa chọn đúng hơn một API trả success nhưng phá invariant.

## 19. Phân loại lỗi xuyên các tầng: tính năng thiếu, key thiếu và kết quả chưa rõ

Một lỗi Redis có thể đi qua nhiều lớp:

```text
Redis server -> RESP error reply / network failure
             -> Lettuce/Jedis exception
             -> Spring Data exception translation
             -> repository/cache adapter
             -> application result / HTTP response
```

Tên exception cụ thể có thể thay đổi khi đi qua framework. Phải phân loại theo **bằng chứng**, **lệnh đã gửi**, **mức độ có thể retry** và **ý nghĩa của key**.

| Lỗi/sự kiện | Kết luận có căn cứ | Hướng xử lý |
| --- | --- | --- |
| `GET` trả nil thành công | Key không hiện diện trên đường đọc này | Cache miss hợp lệ; không suy vì sao mất |
| `ERR unknown command` | Endpoint không hỗ trợ/nhận biết command ở cấu hình này | Xem version, proxy/module, manifest; không retry mù |
| `NOPERM` | ACL không cho command hoặc key pattern | Sửa quyền tối thiểu, không fallback tài khoản admin |
| `NOAUTH`/`WRONGPASS` | Xác thực không hợp lệ | Kiểm tra credentials/secret, không trả cache miss |
| `CROSSSLOT` | Multi-key không đúng slot | Sửa key schema/routing hoặc thay contract |
| `READONLY` | Ghi tới replica/read-only endpoint | Refresh routing, retry an toàn theo deadline |
| `OOM` khi ghi | Redis không chấp nhận tăng bộ nhớ | Cache có thể bỏ ghi; state quan trọng phải báo lỗi |
| Connection timeout | Có thể không đủ bằng chứng về kết quả write | Phân biệt read retry và unknown write outcome |
| Timeout sau `EVAL`/`EXEC`/`XADD` | Lệnh có thể đã chạy nhưng ACK thất lạc | Idempotency/receipt và đối soát |
| Lỗi serializer/decode | Dữ liệu khác bytes/schema mong đợi | Báo lỗi dữ liệu, không coi key absent |
| `MOVED`/`ASK` | Node đang thay đổi ownership slot | Cluster-aware routing, giới hạn redirect/retry |

### 19.1. Không chuyển mọi exception thành `Optional.empty()`

Ví dụ sai:

```java
Optional<String> unsafeRead(String key) {
    try {
        return Optional.ofNullable(
            redis.opsForValue().get(key)
        );
    } catch (Exception ex) {
        return Optional.empty();
    }
}
```

Redis outage hoặc ACL bị thu hồi sẽ trông giống **cache miss hợp lệ**; nếu nguồn dữ liệu chính cũng chậm, hệ thống có thể tạo cache stampede hoặc báo “không có đơn” sai.

Với dữ liệu cache có thể tái tạo, có thể chọn fallback:

```java
String readTracking(String key, String shipmentId) {
    try {
        String cached = redis.opsForValue().get(key);
        if (cached != null) {
            return cached;
        }
    } catch (org.springframework.dao.DataAccessException error) {
        // Record a controlled cache-degradation metric.
        // Do not log secrets or all key names.
    }

    // AuthoritativeStore must apply authorization,
    // freshness and timeout requirements.
    return authoritativeStore.loadTracking(shipmentId);
}
```

`redis` và `authoritativeStore` là dependencies minh họa. Đường fallback chỉ phù hợp khi **Redis là cache** và nguồn đủ độ mới, có kiểm tra tenant/quyền. Không áp dụng cùng mẫu để bỏ qua lỗi session, OTP, rate limiter bắt buộc hoặc receipt.

### 19.2. Write timeout là kết quả chưa xác định, không mặc định thất bại

```text
t0 Java sends INCRBY counter 1.
t1 Redis increments the value.
t2 Response is lost between Redis and Java.
t3 Java times out.
t4 Java retries INCRBY counter 1.
t5 The counter is now incremented twice.
```

Không thể sửa bằng “bật retry 3 lần” ở client. Nếu thao tác không idempotent, cần lưu `operationId` và biên nhận cùng hiệu ứng trong ranh giới phù hợp, hoặc thay mô hình dữ liệu.

Một ứng dụng sử dụng Spring Data Redis nhưng còn ghi MongoDB/Cassandra/Neo4j cũng không thể suy toàn bộ workflow thành công chỉ từ một Redis acknowledgment. Cần outbox/Saga/consumer idempotent khi có event và side effect ngoài nguồn.

### 19.3. Spring Cache có thể che lỗi hạ tầng nếu error handler quá rộng

`CacheErrorHandler` cho phép kiểm soát cách cache failures ảnh hưởng ứng dụng. Nhưng “bỏ qua mọi lỗi Redis” chỉ phù hợp cho cache có thể mất mà không sai nghiệp vụ. Với dữ liệu phân quyền, hạn mức hoặc state duy nhất, bỏ qua lỗi ghi/đọc có thể không an toàn. Phải phân loại **theo cache name và use case**, không chỉ exception type.

## 20. Kiểm thử tương thích thực tế: ba tầng thay vì mock một API

Mock `RedisTemplate` có thể chứng minh code gọi đúng method, nhưng **không chứng minh Redis deployment hiểu command, app ACL cho phép hay Cluster xử lý các key đúng slot**.

Các lớp thử nghiệm:

1. **Unit tests:** TTL policy, feature fallback, validation, retry budget, mapping lỗi.
2. **Integration tests server thực:** Redis version/distribution/edition tương ứng, dùng app ACL và client thật.
3. **Topology tests:** standalone, Sentinel hoặc Cluster theo production, có chuyển vai trò/redirect.
4. **Contract tests Spring Data:** `RedisTemplate`/`ReactiveRedisTemplate` và direct client xử lý đúng cùng dữ liệu.
5. **Security tests:** TLS, ACL allow/deny, key patterns, serializer, tenant scope.
6. **Recovery tests:** restart, replica lag, AOF/RDB, TTL/receipt sau failover.
7. **Negative tests:** command unsupported, NOPERM, OOM, CROSSSLOT, timeout được phân loại rõ.

### 20.1. Ma trận test

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| C01 | Spring Data ghi `SET EX` trên Redis | Giá trị đúng, `TTL` không phải -1 |
| C02 | `getAndExpire` trên Redis 6.2+ và ACL cho phép | Đọc và gia hạn TTL |
| C03 | `getAndExpire` trên Redis thiếu `GETEX` | Lỗi capability hoặc fallback được phê duyệt |
| C04 | Redis có `GETEX` nhưng ACL từ chối | Phân loại NOPERM, không báo cache miss |
| C05 | Endpoint là replica read-only | `GET` có thể chạy, `GETEX` có thể bị từ chối |
| C06 | Plain `SET` thay key có TTL | Test phát hiện TTL bị xóa |
| C07 | `TTL` trả -1/-2 | Phân biệt no-expiration với missing |
| C08 | `noeviction` đầy RAM | Lệnh thêm bộ nhớ có thể báo OOM |
| C09 | `allkeys-lru` thiếu RAM | Có thể mất key không TTL do eviction |
| C10 | `MULTI/EXEC` gặp command runtime error | Không giả định rollback toàn bộ |
| C11 | Pipeline mất kết nối sau lệnh đầu | Có thể áp dụng một phần |
| C12 | Lua với key cùng slot trong Cluster | Chạy đúng theo key schema |
| C13 | Lua với keys ở slots khác nhau | CROSSSLOT rõ ràng |
| C14 | Resharding tạo `MOVED`/`ASK` | Client refresh route trong deadline |
| C15 | Sentinel failover khi `SET` | Unknown outcome được đối soát khi cần |
| C16 | Stream consumer crash trước `XACK` | Consumer idempotent khi event được giao lại |
| C17 | Pub/Sub subscriber offline | Không giả định replay khi reconnect |
| C18 | Server không có RedisJSON | `JSON.GET` unsupported, không nhầm String JSON |
| C19 | Server có RedisJSON nhưng user thiếu quyền | Phân biệt NOPERM với thiếu module |
| C20 | Hai service dùng serializer khác nhau | Detect incompatibility, không trả dữ liệu sai |
| C21 | Reactive `Mono.empty` và `Mono.error` | Lỗi không thành cache miss giả |
| C22 | Cache fill cũ sau invalidation | Không dùng cache cũ ở use case yêu cầu RYW |
| C23 | App user không được `COMMAND INFO` | Vẫn hoạt động theo manifest/test |
| C24 | Rolling upgrade có server versions trộn | Chỉ bật feature sau khi mọi route đủ điều kiện |
| C25 | Receipt dưới policy eviction | Phát hiện mất marker có thể gây duplicate |
| C26 | Restart/failover với key TTL | Tách expiration hợp lệ khỏi mất dữ liệu chưa bền |
| C27 | MongoDB commit, Redis cache update lỗi | Không tuyên bố giao dịch hai kho rollback atomically |
| C28 | Tenant A và tenant B dùng cache | Không có cross-tenant access |

### 20.2. Thử nghiệm trên Redis thật của môi trường test

Có thể dùng Testcontainers hoặc một Redis service disposable phù hợp. Quan trọng hơn việc “đã chạy container” là:
- Đúng server version/distribution/edition cần kiểm chứng.
- Đúng Redis user/ACL/TLS và topology, hoặc có test riêng đầy đủ.
- Kiểm tra kết quả **và lỗi**, không chỉ thao tác trả thành công.
- Có assertions cho TTL, serializer, script/transaction và failover.
- Không cần mở `CONFIG SET` hoặc `FLUSHALL` cho user production chỉ để dễ test.

Ví dụ assertion với Spring Data Redis:

```java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import org.junit.jupiter.api.Test;
import org.springframework.data.redis.core.StringRedisTemplate;

class RedisContractTest {
    private final StringRedisTemplate redis;

    RedisContractTest(StringRedisTemplate redis) {
        this.redis = redis;
    }

    @Test
    void setWithTtlDoesNotCreatePermanentKey() {
        String key = "test:ttl:OP-101";
        redis.opsForValue().set(
            key, "value", Duration.ofSeconds(30)
        );

        Long ttl = redis.getExpire(key);

        assertNotNull(ttl);
        assertTrue(ttl >= 0L);
        assertNotEquals(-1L, ttl);
    }
}
```

Đoạn code minh họa assertions; một integration test thật cần test runner/Spring context hoặc constructor injection phù hợp. Key phải riêng theo test run và được dọn; **không chạy trên production**. Dùng TTL đủ dài so với thời gian test để tránh flaky assertions.

### 20.3. Mock xanh chưa chứng minh endpoint hỗ trợ feature

Một mock có thể khiến `getAndExpire` luôn trả `"session"`, nhưng Redis thật trả `ERR unknown command` hoặc `NOPERM`. Một contract test đúng cần kiểm tra:

```text
Actual Redis server/distribution
  + actual application ACL
  + actual client implementation
  + actual Spring Data version
  + actual connection factory/serializer
  -> expected behavior of the business operation
```

Không dùng một Redis image khác hẳn production rồi tuyên bố đã xác minh Redis Cluster/ACL/proxy production.


## 21. Nâng cấp Redis/Spring: version trùng khớp là bài toán cả hệ thống

Quá trình nâng cấp có thể gồm những thay đổi **độc lập**:

1. Nâng Spring Boot/BOM.
2. Nâng Spring Data Redis.
3. Nâng Lettuce/Jedis.
4. Nâng Redis server hoặc đổi managed Redis-compatible service.
5. Chuyển topology standalone → Sentinel/Cluster.
6. Đổi ACL, TLS, certificates hoặc credentials.
7. Bật module/Functions/RESP3/command mới.
8. Đổi serializer/schema key, TTL hoặc `maxmemory-policy`.

Nâng Redis server không tự khiến Spring Data cũ có method mới; nâng client Java không tự nâng server. Khi cập nhật dependency, hãy kiểm tra bảng compatibility của **chính Spring Boot release đang dùng** thay vì ghép thủ công các major versions bất kỳ.

### 21.1. Quy trình rollout có thể kiểm chứng

1. Ghi lại capability manifest, lệnh đang sử dụng và RPO/RTO của từng nhóm key.
2. Kiểm tra dependency graph của Boot–Spring Data–Lettuce/Jedis.
3. Khóa server baseline và topology mục tiêu, kiểm tra ACL/modules.
4. Chạy positive/negative tests trên môi trường có cấu hình tương đương.
5. Nâng từng tầng theo kế hoạch; đừng dùng command mới trước khi mọi đường request đáp ứng.
6. Theo dõi command errors, redirects, reconnects, read/write p95/p99, evictions/OOM.
7. Xác định rollback cho binaries, serializer, Redis scripts/Functions và cache schema.
8. Kiểm tra failover/recovery, không chỉ `PING`.
9. Cập nhật hợp đồng triển khai và runbook sau khi rollout.

### 21.2. Feature gate nên mô tả capability, không chỉ version string

Ví dụ:

```text
Feature: SESSION_SLIDING_EXPIRY
Required command: GETEX or tested atomic alternative
Required permissions: GETEX on session:* keys
Required route: writable key owner
Required client API: Spring Data getAndExpire tested
Business rule: absolute session deadline still enforced
Fallback: fail closed when atomic expiry cannot be guaranteed
```

Một câu “Redis >= 7” **không** chứng minh có RedisJSON, không chứng minh ACL cho `FUNCTION LOAD` và không chứng minh proxy xử lý `GETEX` đúng. Hãy gắn flag với **hành vi đã kiểm thử**.

### 21.3. Rollback serializer/schema cần chuẩn bị trước

Nếu Java mới ghi cache JSON schema 3 mà Java cũ chỉ đọc schema 2, rollback binary có thể khiến cache không giải mã được. Một chiến lược tương thích:

- Reader mới chấp nhận cũ/mới trước khi writer bắt đầu ghi format mới.
- Có `schemaVersion` hoặc key prefix version khi cần.
- Giới hạn TTL của cache format cũ để thay đổi diễn ra có kiểm soát.
- Không `FLUSHALL` toàn hệ chỉ để sửa lỗi serializer; có thể xóa nhầm session/state của workload khác.
- Nếu Redis là nguồn có thẩm quyền, cần migration/rollback có thể khôi phục, không chỉ thay binary.

Với feature mới như hash-field expiration, rollback xuống server không hỗ trợ có thể thay đổi semantics; cần kế hoạch migration riêng hoặc giữ mức server baseline đủ cao.

## 22. Quan sát trạng thái chạy thực tế, không chỉ health-check

Những tín hiệu nên đo:

| Nhóm | Chỉ số | Mục tiêu |
| --- | --- | --- |
| Kết nối | Connect errors, TLS/auth failures, reconnect count | Nhận diện lỗi network/certificate/credentials |
| Lệnh | Unknown command, NOPERM, CROSSSLOT, READONLY | Phát hiện mismatch server/client/ACL/topology |
| Topology | MOVED/ASK, topology refresh, failover counts | Giám sát routing chất lượng |
| Hiệu năng | Command p50/p95/p99, connection wait, timeouts | Phân biệt chậm pool/mạng/server |
| Bộ nhớ | `used_memory`, `used_memory_rss`, `evicted_keys`, `expired_keys` | Memory pressure và chính sách dữ liệu |
| Cache | Hit/miss, source fallback rate, cache fill errors | Redis có giảm tải nguồn thực tế không? |
| Streams | Pending entries, consumer lag/idle, reclaim | Sự kiện chưa được xử lý hoặc ACK |
| Scripts/Functions | Script errors, latency, unknown outcomes | Phát hiện lỗi tác dụng từng phần hoặc timeout |
| Durability | Replication, AOF/RDB, restore test | ACK sống qua failure model theo hợp đồng? |
| Schema | Decode errors theo schema/serializer version | Lỗi tương thích khi rollout |
| Nghiệp vụ | Duplicate effects, RYW violations, session expiry anomalies | Đo correctness, không chỉ availability |

Không đặt raw Redis keys, session tokens, credentials hay operation IDs làm metric labels có cardinality cao. Log đối soát phải có masking, quyền truy cập và retention phù hợp.

### 22.1. Cache miss khác cache error

Một dashboard báo “cache hit ratio giảm” nhưng không có metric lỗi Redis có thể che outage: adapter đang biến mọi exception thành nil. Hãy tách `cache_miss` khi server trả không có key thành công với `cache_error` khi không nhận response hợp lệ.

Trong Java cần phân biệt:
- `missing`: không có dữ liệu trên đường đọc.
- `expired/evicted`: suy từ metrics/policy/log phù hợp, không chỉ từ `GET=nil`.
- `rejected`: ACL/command/slot/OOM có bằng chứng.
- `unavailable`: kết nối hoặc server selection không thành công.
- `unknown write outcome`: lệnh ghi có thể đã chạy nhưng phản hồi bị mất.

Những trạng thái này dẫn tới hành vi khác nhau tùy use case.

## 23. Bài thực hành: cùng ứng dụng Java, ba môi trường Redis

Một hệ thống giao vận dùng MongoDB làm nguồn có thẩm quyền cho đơn, Cassandra lưu lịch sử scan và Neo4j làm graph projection. Redis dùng để cache tracking và quản lý session.

Dịch vụ Java dùng Spring Boot, Spring Data Redis và Lettuce, cần:
- `opsForValue().getAndExpire` cho session sliding TTL.
- `@Cacheable` cho product cards.
- `XADD`/consumer groups cho sự kiện tracking.
- Lua script thao tác lock/key version.
- RedisJSON để cập nhật một JSON path khi module có sẵn.

Các môi trường:

| Môi trường | Redis setup | Đặc điểm |
| --- | --- | --- |
| DEV | Redis standalone mới, user gần quyền admin | Các command đã thử đều hoạt động |
| STAGING | Redis Cluster, ACL hạn chế, không có RedisJSON | Script với hai key khác slot bị CROSSSLOT, `JSON.GET` thiếu |
| PROD | Redis Cluster qua managed/proxy, policy `allkeys-lru` | App user không có quyền introspection `COMMAND INFO`; cache và session có nguy cơ dùng chung pool |

**Bài tập:**

1. Lập capability matrix cho từng feature trên server/edition, client, Spring Data, ACL và topology.
2. Giải thích vì sao `PING` ở staging không chứng minh `GETEX` hoặc Lua hai key chạy được.
3. Viết `SessionAccessPort` và adapter Spring Data dùng `getAndExpire`; khi server thiếu `GETEX` cần fallback nào, giới hạn gì?
4. Đề xuất hash tag cho các key cùng cart/session, tránh cho mọi tenant dồn một hash slot.
5. Phân loại dữ liệu được phép `allkeys-lru` evict và dữ liệu idempotency/session không được mất tùy hợp đồng.
6. Thiết kế Streams consumer với eventId, `XACK` sau khi effect được bảo vệ và logic xử lý lặp.
7. Phân biệt Redis String chứa JSON với RedisJSON command; đề xuất phương án khi staging không có module.
8. Tạo tối thiểu 10 integration tests cho GETEX, ACL, CROSSSLOT, serializer, Streams, OOM, failover, JSON/module và timeout.
9. Nếu production không cho `CONFIG GET` hoặc `COMMAND INFO`, chứng minh contract triển khai bằng cách nào mà không xin thêm admin permission?
10. Trong rollout Boot mới, làm sao giữ khả năng rollback dữ liệu theo serializer cũ?
11. Nếu MongoDB đã commit đơn nhưng Redis cache bị OOM, API trả kết quả thế nào và đồng bộ cache sau đó ra sao?
12. Khi `INCRBY` timeout, cách nào tránh tăng counter hai lần nếu client retry?

**Tiêu chí đạt:** câu trả lời phải chỉ ra **server command, ACL, topology, Java client, Spring Data abstraction, codec, cấu hình vận hành và ngữ nghĩa nghiệp vụ**. Không được dùng test standalone/admin làm bằng chứng đã kiểm tra Cluster/ACL production.

## 24. Checklist lựa chọn một tính năng Redis trong ứng dụng Java

Trước khi phát hành:

1. **Use case:** lệnh nào, độ mới, atomicity, TTL, durability nào thật sự cần?
2. **Server:** version/edition/distribution/module/managed service hiểu command?
3. **ACL:** user ứng dụng có đúng quyền command/key pattern theo least privilege?
4. **Topology:** standalone, Sentinel, Cluster hoặc proxy; có ràng buộc slot/replica/failover?
5. **Client:** Lettuce/Jedis version, RESP, TLS, timeout, pooling và cluster refresh phù hợp?
6. **Spring Data Redis:** abstraction hỗ trợ ở bản này chưa; Spring Boot BOM tương thích?
7. **Codec:** String, JSON, Hash, schema version, key prefix và cách encode tenant/ID?
8. **Tính nguyên tử:** pipeline, `MULTI/EXEC`, Lua/Functions và `@Transactional` khác nhau như thế nào?
9. **Fallback:** thiếu lệnh có cách khác **tương đương về contract** hay phải fail closed?
10. **Memory:** `maxmemory`, eviction, TTL, OOM có thể làm mất key quan trọng không?
11. **Persistence:** AOF/RDB/replication/backup có đáp ứng RPO/RTO cho dữ liệu không?
12. **Nhất quán:** Redis là cache hay nguồn có thẩm quyền; có version/watermark và rebuild được?
13. **Lỗi được phân loại:** nil, NOPERM, unknown command, CROSSSLOT, READONLY, OOM, timeout?
14. **Write retry:** command không idempotent có operation ID và biên nhận khi ACK bị mất?
15. **Integration test thực:** đúng ACL/topology/server và mapping framework, không chỉ mock?
16. **Rollout/rollback:** mixed versions, serializer, schema, scripts/Functions/module có đường quay lại?
17. **Quan sát:** latency, redirects, memory, expired/evicted keys, Streams lag và domain invariants?
18. **Bảo mật:** TLS, certificate validation, secrets và key patterns không lộ PII?
19. **Giới hạn tài nguyên:** batch size, concurrency, backpressure, Lua runtime và deadline?
20. **Contract triển khai:** khi thiếu feature, ứng dụng tắt optional function, degrade có kiểm soát hay từ chối?

### 24.1. Tài liệu kỹ thuật tham khảo theo phiên bản

- [Redis Commands](https://redis.io/docs/latest/commands/): cú pháp, lịch sử phiên bản và kết quả command.
- [Redis Configuration](https://redis.io/docs/latest/operate/oss_and_stack/management/config/): memory, persistence, ACL và tùy chọn server.
- [Redis Cluster Specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, redirects, giới hạn multi-key.
- [Lettuce Reference](https://redis.github.io/lettuce/): sync/async/reactive, cluster, connection behavior.
- [Jedis Project](https://github.com/redis/jedis): Java client và API theo release.
- [Spring Data Redis Reference](https://docs.spring.io/spring-data/redis/reference/): RedisTemplate, repositories, Streams, scripting, transactions, cache, reactive.
- [Spring Boot NoSQL Support](https://docs.spring.io/spring-boot/reference/data/nosql.html): auto-configuration và properties theo Boot release.

Các đường dẫn tài liệu có thể thay đổi; luôn kiểm tra **đúng release** và thử trong môi trường của dự án. Tài liệu không thay thế integration test với endpoint, ACL và topology thực.

**Kết luận:** tính năng Redis khả dụng từ Java là **giao của ba điều kiện: Redis server và cấu hình triển khai, Redis Java client, và Spring Data Redis/Spring Boot nếu dùng**. Một API tồn tại trong IDE chỉ chứng minh một phần; tính năng sẵn sàng khi server cho phép lệnh, client định tuyến/giải mã đúng và ứng dụng giữ được contract về TTL, atomicity, consistency, durability và lỗi. Thiết kế tốt luôn có **capability manifest, integration tests theo topology/ACL và hành vi rõ ràng khi thiếu hỗ trợ**.
