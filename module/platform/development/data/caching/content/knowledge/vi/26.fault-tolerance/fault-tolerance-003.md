# Đặt giới hạn thời gian chờ cho kết nối và thao tác

## 1. Vì sao cache cũng cần timeout?

Trong **DATA_CACHING**, chúng ta thiết kế cache để **giảm độ trễ và tải nguồn dữ liệu** mà vẫn kiểm soát **tính đúng đắn, độ mới và dung lượng**. Caffeine, Redis và Spring Cache giúp tăng tốc khi hoạt động bình thường; nhưng khi một cache chậm hoặc đứt kết nối, nó cũng có thể trở thành điểm nghẽn làm cả ứng dụng mất khả năng phục vụ.

Giả sử API dùng cache-aside:

~~~text
GET /api/products/42
  -> Spring Cache / Redis GET product:42
      HIT  -> trả sản phẩm
      MISS -> SELECT database -> ghi cache -> trả sản phẩm
~~~

Nếu Redis GET mất 2 ms, lợi ích rất rõ. Nhưng khi Redis mất kết nối và client cứ đợi:

- Request threads/async pending commands dồn lại, khiến HTTP p95/p99 tăng.
- Connection pool hoặc hàng đợi chạm giới hạn, ảnh hưởng cả request khác.
- Các request hết hạn cùng lúc có thể đồng loạt fallback database, gây **cache stampede**.
- Retry thiếu ngân sách tạo **retry storm**, khuếch đại tải Redis và database.
- Một lệnh ghi đã được Redis thực thi nhưng client timeout trước khi nhận ACK tạo kết quả **không chắc chắn**; retry mù có thể tạo dữ liệu sai.

**Đặt timeout không chỉ là gán một con số.** Cần xác định timeout bắt đầu từ đâu, bao phủ giai đoạn nào, ai dừng công việc còn chạy, trường hợp nào được phép retry/fallback và còn bao nhiêu thời gian trong **deadline của request**.

> **Bất biến:** Cache MISS, cache ERROR và nguồn không có dữ liệu là ba trạng thái khác nhau. Timeout phải giúp ứng dụng thất bại có kiểm soát, không biến lỗi kết nối thành kết quả `NOT_FOUND` được cache lại.

## 2. Những loại timeout cần phân biệt

| Loại giới hạn | Giai đoạn áp dụng | Điều nó không tự bảo đảm |
| --- | --- | --- |
| DNS/topology-discovery | Tìm hostname/địa chỉ master hoặc cluster topology | Không bao trùm toàn bộ command |
| **Connection timeout** | TCP connect tới Redis node | Không giới hạn GET/SET trên kết nối sẵn có |
| TLS/handshake timeout | TLS và thiết lập kênh an toàn | Không luôn dùng cùng giới hạn TCP |
| **Pool acquisition timeout** | Đợi một connection rảnh trong pool | Không giới hạn thời gian Redis thực thi |
| **Command/response timeout** | Chờ kết quả Redis GET/SET/DEL/EVAL | Không chứng minh server chưa xử lý khi client timeout |
| **Socket read timeout** | Một thao tác đọc socket, tùy driver | Không nhất thiết bao gồm command queue và decode |
| **Cache-operation deadline** | Tổng một lookup/fill/invalidate trong application | Không tự hủy I/O không hỗ trợ cancellation |
| **HTTP request deadline** | Toàn xử lý request từ gateway/server | Không tự lan xuống Redis/DB clients |
| **Source/database timeout** | SQL/search query khi cache MISS/ERROR | Không giới hạn số request cùng fallback |
| **Retry budget** | Tổng thời gian/số lần thử của operation | Không thay per-attempt timeout |

Những tên như `timeout`, `commandTimeout`, `socketTimeout`, `readTimeout`, `connectTimeout` khác semantics giữa **Lettuce, Jedis, Spring Data Redis, Spring Boot, Sentinel và Cluster**, thậm chí giữa các phiên bản. Phải xác minh với đúng stack ứng dụng.

## 3. Một request đi qua nhiều điểm chờ

~~~mermaid
sequenceDiagram
    participant U as HTTP client
    participant S as Spring service
    participant P as Connection pool/client
    participant R as Redis
    participant DB as Database
    U->>S: GET /products/42
    S->>P: Mượn hoặc tạo connection
    Note over S,P: pool/connect/TLS budget
    P-->>S: Connection sẵn
    S->>R: GET product:42
    Note over S,R: command/response budget
    alt HIT
        R-->>S: Cached value
        S-->>U: 200
    else MISS
        R-->>S: nil
        S->>DB: SELECT authoritative product
        DB-->>S: Product
        S-->>U: 200
    else Timeout/Error
        Note over S: Khác MISS và NOT_FOUND
        S->>DB: Bounded fallback nếu policy cho phép
        DB-->>S: Product hoặc lỗi
        S-->>U: 200 hoặc 503 theo contract
    end
~~~

DNS, TCP, TLS, authentication, discovery, queue wait, Redis execution, network transfer và deserialize có thể nằm ở các thời đoạn khác nhau. Một timeout ở một giai đoạn không phải deadline bao phủ mọi giai đoạn còn lại.

**Đo thời gian từ lúc application bắt đầu cache operation đến khi có kết quả**, không chỉ thời gian command ở phía Redis server.

## 4. Chia ngân sách từ HTTP SLO và deadline tổng

Giả sử endpoint có deadline **300 ms**. Phân bổ **minh họa**, chưa phải tham số production:

| Công việc | Ngân sách |
| --- | ---: |
| Auth, routing, validation | 25 ms |
| Cache lookup, gồm connect/queue/response khi có | Tối đa 40 ms |
| Fallback database | Tối đa 170 ms |
| Serialization/response | 25 ms |
| Dự phòng scheduler/network/queue | 40 ms |
| **Tổng** | **300 ms** |

Một caller không nên tự cho mỗi dependency thêm toàn bộ 300 ms. Dùng **absolute deadline** truyền qua các tầng.

\[
T_{\mathrm{remaining}}(t)=\max(0,D_{\mathrm{absolute}}-t)
\]

Khi bắt đầu một attempt:

\[
T_{\mathrm{attempt}}=
\min(T_{\mathrm{configured}},T_{\mathrm{remaining}}-\text{response reserve})
\]

Dùng **monotonic clock** để đo thời gian elapsed/remaining trong một process; wall-clock có thể bị chỉnh. Nếu ngân sách đã hết, không tạo thêm retry hoặc command không còn ích lợi.

Ví dụ:

~~~text
Total deadline: 300 ms
Auth/router:     25 ms
Redis attempt:   38 ms
Remaining:      237 ms
Response reserve:40 ms
DB budget:      <=197 ms và không vượt DB timeout riêng
~~~

Trên cache HIT, không cần DB. Trên MISS/ERROR, DB phải dùng **phần deadline còn lại**, không mặc định bắt đầu lại đồng hồ.

## 5. Connection timeout: giới hạn mở TCP, không giới hạn lệnh

**Connection timeout** giảm thời gian kẹt khi client mở TCP connection đến Redis host/port mà tuyến mạng không phản hồi. Nó giúp khi:

- Node Redis chết, IP cũ còn được client dùng.
- Firewall silently drops packets hoặc có network partition.
- Redis Cluster/Sentinel failover cần reconnect.
- Nhiều Spring Boot replicas cold-start và đồng loạt tạo connection.
- Ứng dụng chuyển vùng/availability zone làm RTT thay đổi.

~~~mermaid
flowchart LR
    A["Redis client"] --> B["DNS/topology"]
    B --> C["TCP connect"]
    C --> D["TLS/HELLO/AUTH"]
    D --> E["GET/SET/DEL"]
    E --> F["Receive/decode"]
    C -. "connect timeout" .-> X["Connect failure"]
    E -. "command timeout" .-> Y["Operation failure"]
~~~

Connection có thể mở trong 5 ms, nhưng Redis CPU bận hay network trễ khiến GET chờ thêm 500 ms. Ngược lại, DNS hoặc TLS có thể chờ ngoài giới hạn TCP nếu client chỉ cấu hình connect timeout. Cần **application deadline** bao ngoài.

Timeout quá ngắn tạo false failures/reconnect storm khi RTT/TLS có biến động; quá dài giữ request không cần thiết. Chọn theo percentile, geography và SLO thay vì copy một giá trị trên mạng.

## 6. Command timeout: đợi GET/SET/DEL hoặc Lua có giới hạn

**Command timeout** giúp ứng dụng không chờ vô hạn khi Redis bận, network gián đoạn hoặc hàng đợi pending commands lớn.

~~~text
t=0ms    App gọi Redis SET K=V
t=4ms    Driver gửi command
t=8ms    Redis thực thi SET thành công
t=12ms   Gói ACK bị mất trên mạng
t=80ms   Client command timeout
~~~

**Client timeout không chứng minh Redis chưa xử lý SET.** Một server-side write có thể đã thành công dù client nhận lỗi timeout. Không được đồng nhất timeout với rollback hoặc cancellation thành công.

- GET timeout: có thể xem xét bounded fallback nguồn, không cache timeout thành NOT_FOUND.
- SET snapshot timeout: trạng thái ghi **unknown**; retry chỉ khi bảo đảm version/idempotency.
- DEL timeout: cũng có thể đã xóa, nhưng client không biết; cần theo dõi/reconcile invalidation.
- INCR/LPUSH/XADD/EVAL có side effect: retry mù có thể áp dụng thao tác hai lần.
- MULTI/EXEC hoặc script timeout từ phía client không nhất thiết dừng transaction/script đã tới Redis.

Thực hiện retry theo **ngữ nghĩa lệnh**, không phải cứ thấy `TimeoutException` là gửi lại.

## 7. Socket timeout không luôn là deadline hoàn thành command

Một số Redis drivers đồng bộ có **socket read timeout**, thường giới hạn đợi dữ liệu của hoạt động I/O. Đó có thể là **inactivity timeout**, khác absolute deadline từ lúc method được gọi đến khi toàn bộ result được deserialize.

- Jedis và những client dùng socket đồng bộ có cấu hình socket/read timeout.
- Lettuce dùng Netty và mô hình command execution bất đồng bộ; `commandTimeout` không tương đương trực tiếp `Socket.setSoTimeout()`.
- Chờ trong client queue hoặc borrow connection có thể nằm ngoài socket read interval.
- TLS, DNS, authentication, reconnect và topology discovery cần kiểm tra riêng.
- Redis server `timeout` cho **idle client connection** không thay client-side deadline của một GET/SET.

**Kiểm thử thật với phiên bản driver đang dùng**: chặn Redis response, làm full pool, giả lập network blackhole rồi đo wall-clock của cache operation.

## 8. Pool-acquisition timeout: có thể kẹt trước Redis command

Nếu ứng dụng dùng pool, hết connection rảnh sẽ khiến caller chờ borrow.

~~~text
Pool active connections: 32/32
Waiting requests:        200
Redis command timeout:   100 ms
Pool borrow timeout:     chưa cấu hình hoặc rất dài
~~~

Một method có thể **chờ 3 giây trong pool rồi mới bắt đầu command 100 ms**. Vì vậy command timeout nhỏ không đảm bảo HTTP request nhanh.

Hướng thiết kế:

1. Giới hạn max connections và **max-wait/pool acquisition timeout**.
2. Theo dõi active/idle/waiters, thời gian borrow và connection leaks.
3. Đặt bulkhead tại application để giới hạn request đang tranh connection.
4. Tránh tạo connection mới cho mỗi request nếu Redis client có cơ chế chia sẻ/multiplex.
5. Lettuce mặc định có thể dùng shared connection cho nhiều thao tác; không mặc định mọi ứng dụng đều cần pooling.
6. Nếu pool đầy, fail fast có kiểm soát; đừng cho tất cả callers cùng tràn xuống database.

## 9. Client command queue, backpressure và giới hạn tải

Giả sử ứng dụng đẩy 12.000 commands/s vào Redis nhưng node chỉ xử lý ổn định khoảng 8.000 commands/s:

~~~text
Incoming Redis commands:  12,000 / s
Sustainable throughput:    8,000 / s
Excess queued:             4,000 / s
Five seconds of overload: ~20,000 extra queued commands
~~~

Đây là mô hình đơn giản không tính rejection/cancellation. Tăng command timeout từ 100 ms lên vài giây chỉ làm queue giữ nhiều pending commands hơn, **không tăng throughput Redis**.

Cần:

- Bounded concurrency và pending commands, backpressure rõ.
- Không chạy `SCAN`/scripts nặng hoặc cache clear hàng loạt tranh tài nguyên với hot GET không kiểm soát.
- Theo dõi latency từ caller gồm queue/serialization/network/server.
- Giảm large values và số round trips; pipelining/batching giảm RTT nhưng **không tạo atomicity**.
- Dùng circuit breaker, rate limit và budget fallback thay vì chỉ tăng timeout.
- Quan sát Redis CPU, memory/eviction, network, client pending queue và app thread wait.

Timeout là một **giới hạn chờ**; capacity, backpressure và admission mới là công cụ ngăn overload.

## 10. Ba giới hạn quan trọng của một Redis request

Với đường Redis cache lookup, nên đặt ít nhất ba ngân sách độc lập:

~~~text
HTTP request deadline
└── Cache-operation budget (total)
    ├── Connection acquisition/connect/handshake budget
    ├── Redis command/response budget
    └── Deserialization/return-to-caller budget
~~~

Một số thao tác đã có connection nên bỏ qua connect; một số phải chờ pool hoặc topology discovery. Nếu `commandTimeout=100ms` và connect timeout `200ms`, tổng một attempt có thể vượt 100 ms nếu command timeout **chỉ áp dụng khi lệnh chạy**.

**Đừng coi phép cộng số cấu hình là bảo đảm tuyệt đối.** Theo từng driver, có giai đoạn chồng lấp hoặc những hoạt động khác ngoài phạm vi timeout. Cách chắc chắn hơn là **đặt deadline ở cấp lời gọi** và đo tổng wall-clock.

Khi Redis chỉ là lớp tăng tốc, một chiến lược có thể là:

- Cache lookup có deadline nhỏ và thất bại nhanh để giữ thời gian cho nguồn.
- Connection/pool waits phải được giới hạn riêng, vì chờ connection không tạo giá trị nghiệp vụ.
- DB/source fallback có deadline **từ phần còn lại của request**, không dùng toàn bộ SLO ban đầu.
- Các request quá hạn không được sinh thêm retry hoặc prewarm vô ích.
- Một lỗi mạng kéo dài kích hoạt circuit breaker để giảm tranh tài nguyên; nhưng circuit breaker không thay timeout.

## 11. Spring Boot: cấu hình timeout cho Redis bằng application.yml

Trong một số dòng **Spring Boot 3.x sử dụng Spring Data Redis**, có thể khai báo:

~~~yaml
spring:
  data:
    redis:
      host: redis.internal.example
      port: 6379
      connect-timeout: 150ms
      timeout: 250ms
      client-type: lettuce
~~~

Trong cấu hình tương ứng, `connect-timeout` thường giới hạn việc tạo connection còn `timeout` là mức timeout cho thao tác đọc/Redis operations mà Spring Boot truyền đến client. **Tên, cách bind và semantics phải được kiểm tra theo chính xác phiên bản Spring Boot và driver đang chạy**; đừng copy từ dự án khác rồi kết luận đã bao phủ pool, DNS, TLS và tổng HTTP deadline.

Ví dụ trên là **giá trị giả định**. `host` là tên minh họa; mật khẩu/credential/TLS phải quản lý riêng bằng secret/connection configuration đúng môi trường. Không đưa password vào tài liệu hoặc log.

Nếu dùng Redis Sentinel hoặc Cluster, cấu hình topology cũng khác. Không đặt `host` standalone và mặc định client tự phát hiện mọi node. Kiểm tra driver có topology-aware reconnect và hiệu lực timeout khi failover.

### Nếu có pooling của Lettuce

Khi thực sự bật pool, một cấu hình mang tính minh họa:

~~~yaml
spring:
  data:
    redis:
      lettuce:
        pool:
          max-active: 32
          max-idle: 16
          min-idle: 2
          max-wait: 60ms
~~~

Những thuộc tính pool chỉ có hiệu lực khi dependencies/configuration **thực sự sử dụng pooling**, và cách cấp/multiplex connection của Lettuce có thể khác Jedis. Xác nhận runtime đang dùng pool nào và đo pool wait; đừng cho rằng `max-active=32` luôn có nghĩa chỉ 32 Redis commands concurrent.

**Tuning:** `connect-timeout=150ms`, `timeout=250ms`, `max-wait=60ms` ở đây **không thể coi là một cache operation chỉ tốn 250ms**, vì một số wait có thể nối tiếp. Phải có upper deadline bao ngoài.

## 12. Java/Spring Data Redis: cấu hình Lettuce tường minh

Nếu cần kiểm soát chi tiết bằng Java, có thể xây `LettuceConnectionFactory`:

~~~java
@Configuration
public class RedisClientConfiguration {
    @Bean
    public RedisConnectionFactory redisConnectionFactory() {
        RedisStandaloneConfiguration server =
                new RedisStandaloneConfiguration(
                        "redis.internal.example", 6379);

        SocketOptions sockets = SocketOptions.builder()
                .connectTimeout(Duration.ofMillis(150))
                .build();

        ClientOptions options = ClientOptions.builder()
                .socketOptions(sockets)
                .build();

        LettuceClientConfiguration client =
                LettuceClientConfiguration.builder()
                        .commandTimeout(Duration.ofMillis(250))
                        .clientOptions(options)
                        .build();

        return new LettuceConnectionFactory(server, client);
    }
}
~~~

Các classes tương ứng nằm trong Spring Data Redis và Lettuce, ví dụ `RedisStandaloneConfiguration`, `LettuceConnectionFactory`, `LettuceClientConfiguration`, `io.lettuce.core.ClientOptions`, `io.lettuce.core.SocketOptions` và `java.time.Duration`; imports được lược bỏ để tập trung vào timeout.

- `SocketOptions.connectTimeout`: kết nối TCP.
- `commandTimeout`: giới hạn chờ hoàn tất Redis command theo client configuration.
- Không nên đồng thời tạo nhiều `RedisConnectionFactory` beans và mặc định mọi `RedisTemplate`, `CacheManager` đang dùng đúng bean. Cần kiểm tra wiring và `@Qualifier` khi nhiều backend.
- Code chỉ mô tả **standalone** Redis. Khi dùng Sentinel hoặc Cluster phải thay phần topology, không coi factory này hỗ trợ failover phân tán chỉ vì có timeout.
- Nếu Redis dùng TLS, AUTH/ACL, DNS đặc biệt hoặc custom reconnect, cấu hình bổ sung là bắt buộc; các bước này có thể ảnh hưởng tổng operation latency.
- `commandTimeout` không phải giới hạn execution CPU trên server và không tự hủy command đã được Redis nhận.

**Khi có Spring Boot auto-configuration, thường nên ưu tiên property configuration đơn giản nếu đủ yêu cầu.** Tự định nghĩa factory có thể thay đổi cách Boot cấu hình Redis; phải kiểm tra connection/serializer/transaction/pool như production.

## 13. Jedis: tách connection timeout và socket timeout

Một số ứng dụng chọn **Jedis** làm Redis driver đồng bộ. Tên cấu hình thường được hiểu theo hướng:

~~~text
connectionTimeoutMillis: giới hạn TCP connect
socketTimeoutMillis:     giới hạn chờ socket read/write theo API client
pool.maxWait:            giới hạn mượn connection từ pool (nếu dùng)
~~~

Ví dụ ý tưởng Java:

~~~java
DefaultJedisClientConfig jedisConfig =
        DefaultJedisClientConfig.builder()
                .connectionTimeoutMillis(150)
                .socketTimeoutMillis(250)
                .build();
~~~

Các API builder phụ thuộc **phiên bản Jedis**; khi nối vào Spring Data Redis, phải dùng `JedisConnectionFactory` và `JedisClientConfiguration` tương thích phiên bản, không đưa thẳng `DefaultJedisClientConfig` vào một overload Spring không tồn tại.

**Điểm cần kiểm tra bằng fault injection:** một command có thể chịu pool wait trước rồi TCP/socket waits sau. Hãy đo tổng thời gian `RedisTemplate.opsForValue().get(...)` khi connection không sẵn, Redis không trả response và network bị blackhole.

Không ép một timeout cực nhỏ cho mọi command: `GET` hot 1 KiB và một `MGET` lớn hàng MB có latency profile khác. Cách tốt hơn là giữ cache values bounded, timeout phù hợp từng loại workload và tối ưu payload/command.

## 14. Redis Sentinel và Cluster: timeout khi failover khác timeout bình thường

Trong Redis Sentinel hoặc Cluster, có những giai đoạn:

1. Client phát hiện connection tới primary bị lỗi.
2. Driver tìm primary/master mới hoặc làm mới cluster topology.
3. DNS/network/TLS tới node mới, xác thực nếu cần.
4. Command được retry, fail fast hoặc trả lỗi tùy client.
5. Cache loader/fallback ở application phản ứng với timeout/miss/error.

~~~mermaid
sequenceDiagram
    participant S as Spring application
    participant L as Lettuce/Jedis
    participant O as Old Redis primary
    participant T as Sentinel/Cluster topology
    participant N as New primary
    S->>L: GET key
    L->>O: Command
    O--xL: Connection lost
    L->>T: Discover topology
    T-->>L: New primary/route
    L->>N: Connect + retry nếu policy cho phép
    N-->>L: Value hoặc error
    L-->>S: Kết quả trong budget hoặc timeout
~~~

**Kết nối TCP tới node mới** cần connect timeout; **discovery/failover** cần upper deadline tổng; **lệnh chờ kết quả** cần command timeout. Redis Cluster `MOVED`/`ASK` và Redis Sentinel failover có cơ chế driver riêng; không thay chúng bằng vòng lặp fallback ngẫu nhiên giữa các Redis nodes.

Redis replication thường **bất đồng bộ**: sau failover, primary mới có thể thiếu một write cache đã được primary cũ ACK. Timeout ngắn không sửa việc mất ghi hoặc stale data; đối với dữ liệu cần tính đúng đắn, database/source version vẫn có thẩm quyền.

Trong giai đoạn chuyển primary, một lệnh ghi gửi nhầm tới replica ở chế độ **read-only** có thể nhận lỗi Redis **`READONLY`**. Đây là lỗi route/topology hoặc quyền ghi, **không phải cache MISS**. Client phải cập nhật topology/reconnect theo driver, chỉ retry trong deadline còn lại và không gửi vô hạn tới node cũ.

**Không để 100 requests cùng thực hiện vô hạn topology refresh/reconnect.** Theo dõi reconnect attempts, driver event loop, topology refresh latency, READONLY/MOVED errors, số lệnh pending và request p99 trong failover.

## 15. Phân biệt cache MISS, TIMEOUT và NOT_FOUND

Ba kết quả có semantics rất khác:

~~~text
Redis HIT(product:v8)    -> Có giá trị cached; vẫn chịu freshness policy.
Redis MISS(nil)          -> Không có entry; có thể load nguồn và cache-fill.
Redis ERROR/TIMEOUT      -> Không biết entry có hay không; cache backend lỗi.
DB NOT_FOUND             -> Nguồn có thẩm quyền xác nhận không có entity.
~~~

**Không viết:**

~~~java
try {
    return redisGet(key);
} catch (Exception e) {
    return null; // Sai nếu null được hiểu là NOT_FOUND.
}
~~~

Nếu `null` từ lỗi cache bị đưa vào negative cache hay HTTP `404`, người dùng có thể nhận “không tồn tại” dù nguồn còn dữ liệu.

Một mô hình phân loại ý nghĩa:

~~~java
sealed interface CacheLookup<T> {
    record Hit<T>(T value) implements CacheLookup<T> {}
    record Miss<T>() implements CacheLookup<T> {}
    record Failure<T>(Throwable cause) implements CacheLookup<T> {}
}
~~~

Một `Failure` có thể khiến service **bypass cache và đọc nguồn với budget**, hoặc trả `503 Service Unavailable` nếu nguồn không thể bảo vệ/độ mới không được phép. `Miss` có thể kích hoạt loader, còn `NOT_FOUND` chỉ được kết luận sau lookup nguồn thành công theo quyền truy cập.

### Negative caching phải có chính sách riêng

Nếu API cần cache “không có sản phẩm” để chống cache penetration, dùng một trạng thái `NotFound` rõ ràng với TTL ngắn và invalidation khi entity mới xuất hiện. Không cache database timeout, permission denied hoặc index unavailable thành NotFound.

## 16. Spring Cache và CacheErrorHandler: chính sách lỗi phải tường minh

Khi method được annotate `@Cacheable`, cache lookup đi qua abstraction Spring. Cơ chế `CacheErrorHandler` cho phép ứng dụng kiểm soát một số lỗi từ `Cache.get/put/evict/clear`.

**Default error handler thường ném lại lỗi**; nếu custom handler lựa chọn bỏ qua lỗi GET, interceptor có thể tiếp tục gọi method nguồn như một cache miss trên đường xử lý. Nhưng việc đó có thể gây tải lớn khi Redis cùng lỗi cho mọi request.

Các lựa chọn theo operation:

| Operation thất bại | Chiến lược khả dĩ | Điều không được suy |
| --- | --- | --- |
| GET | Fail fast hoặc bounded fallback nguồn | GET timeout = key không tồn tại |
| PUT | Có thể coi cache là tối ưu phụ và ghi log/retry hợp đồng | PUT chắc chắn không chạy trên server |
| EVICT | Retry/outbox/reconciliation khi độ mới quan trọng | Nguồn commit xong tức mọi cache đã xóa |
| CLEAR | Cân nhắc cảnh báo/điều phối riêng | Clear một manager tự xóa mọi JVM/CDN |

**CacheErrorHandler không tự tạo circuit breaker, deadline hay backpressure.** Bắt lỗi rồi im lặng có thể làm hệ thống “tạm thời chạy được” nhưng che đi stale reads và mất invalidation. Metric về lỗi cache phải phân biệt loại lỗi và tác động ở từng cache name/backend.

Nếu thay đổi các policy này, cần kiểm thử với **backend Redis thật hoặc failure-injected Cache decorator**. Không chỉ unit-test một `@Cacheable` trên ConcurrentMapCache rồi kết luận timeout Redis production đã được xử lý.

## 17. Fallback có giới hạn: tránh cứu cache bằng cách phá database

Khi Redis unavailable, đường fallback nguồn cần cân bằng availability và correctness:

~~~mermaid
flowchart TD
    R["Request"] --> C{"Circuit breaker/cache budget"}
    C -->|"Cho thử"| G["Redis GET trong deadline"]
    C -->|"Open"| F{"Source fallback budget còn?"}
    G -->|"HIT"| H["Trả value, xét freshness"]
    G -->|"MISS"| F
    G -->|"TIMEOUT/ERROR"| F
    F -->|"Còn, concurrency cho phép"| D["Query authoritative source"]
    F -->|"Không"| E["Fail fast 503/429 theo policy"]
    D -->|"Found"| X["Trả kết quả; cache fill tùy recovery policy"]
    D -->|"Not found"| N["404/negative policy"]
    D -->|"Error"| E
~~~

**Đường fallback là một đường chịu tải riêng**. Khi Redis có hit rate 95%, database có thể được sizing cho 5% requests. Nếu Redis outage, bất ngờ chuyển 100% requests sang database có thể phá cả hệ thống.

Cần:

- Bounded DB connection pool/source concurrency.
- Bulkhead, rate limit, request shed và circuit breaker với thời gian hồi phục phù hợp.
- Retry budget cho DB riêng, không lặp nhiều lần sau khi cache timeout.
- Cơ chế giảm tải như stale-if-error **chỉ khi nghiệp vụ chấp nhận stale**.
- Metrics về fallback QPS, source saturation và p99 để biết chính sách đang bảo vệ hay làm hỏng nguồn.

**Ví dụ:** cache HIT 90% ở 10.000 requests/s tương ứng khoảng 1.000 source reads/s trong mô hình đơn giản. Redis outage có thể đẩy lên 10.000 source reads/s, tăng **10 lần**, chưa tính retry hay stampede. Không có bulkhead, cache timeout nhỏ vẫn có thể gây outage database.

## 18. Timeout ở HTTP/gateway, Redis và DB phải phối hợp

Một HTTP gateway có deadline 500 ms nhưng Spring service dùng Redis command timeout 2 giây là sai thứ tự ngân sách: gateway đã đóng response trước khi Redis client bỏ cuộc.

Cần kiểm soát tại ít nhất các ranh giới:

~~~text
Client request deadline
  -> API gateway / ingress timeout
  -> Spring HTTP service deadline
  -> Cache lookup/connect/pool/command timeout
  -> Database/search client timeout
  -> HTTP response write budget
~~~

**Đừng để timeout ở upstream dài hơn vô hạn** hoặc bằng đúng deadline HTTP mà không chừa thời gian serialize/response. Tuy nhiên, không áp một công thức kiểu “mọi tầng dưới luôn phải timeout nhỏ hơn tầng trên 10 ms” mà bỏ qua concurrent work và retry; hãy đo và tính deadline còn lại tại lúc gọi.

Phân biệt các cơ chế:

- `@Transactional(timeout=...)` hoặc DB statement timeout giúp giới hạn **transaction/query**, không trực tiếp thay Redis connect/command timeout.
- `CompletableFuture.orTimeout(...)` có thể làm future timeout nhưng **không bảo đảm hủy I/O Redis** đã chạy; một số implementation vẫn tiêu thụ connection và tài nguyên.
- Reactor `.timeout(...)` dừng đường reactive subscriber theo hợp đồng, nhưng **không tự chứng minh command phía Redis đã bị thu hồi**.
- Servlet async timeout/gateway timeout không tự đóng mọi downstream command.
- Nếu sử dụng request context deadline, cần bảo đảm propagation qua executor/thread/reactive context và cập nhật mỗi retry.

**Bảo đảm có thể kiểm thử** là request trả lỗi hoặc fallback đúng hạn và backend resources không tích tụ vô hạn sau khi caller đã đi khỏi.

## 19. Retry sau timeout: idempotency mới quyết định an toàn

Sau khi một Redis operation timeout, trạng thái có thể là:

~~~text
A. Command chưa tới Redis.
B. Command đã tới nhưng chưa thực thi.
C. Command đã thực thi; response chưa tới client.
D. Command thành công nhưng client timeout vì queue/network.
~~~

**Client timeout không phải rollback.** Cách retry phụ thuộc semantics:

| Operation | Retry khi timeout | Cảnh báo |
| --- | --- | --- |
| `GET` | Có thể khi còn deadline | Retry làm tăng tải/latency |
| `DEL K` | Tương đối idempotent về trạng thái vắng key | DEL muộn có thể xóa một entry mới được fill |
| `SET K V EX ttl` | Chỉ khi V còn đúng và version guard phù hợp | Snapshot cũ có thể đè mới; làm mới TTL |
| `INCR` | **Không retry mù** | Có thể tăng hai lần |
| `LPUSH`, `XADD` | Không retry mù | Duplicate event |
| `EVAL` có side effect | Cần request ID/idempotency | Script có thể đã chạy |
| `MULTI/EXEC` | Không coi timeout = rollback | Không rõ client đã nhận kết quả EXEC chưa |

Trước retry phải hỏi: còn **deadline**, lỗi có transient, lệnh có **idempotency theo source version**, backend có đang quá tải, và retry có bù được chi phí? Với một GET cache, **một attempt ngắn rồi bounded fallback** thường dễ kiểm soát hơn nhiều attempts trước khi gọi DB.

### Retry amplification

Nếu driver thử ba lần và service cũng tự thử ba lần, một request có thể dẫn tới:

\[
N_{\mathrm{attempts}}\le3\times3=9.
\]

Nếu gateway còn retry toàn HTTP request, tải khuếch đại thêm. Chọn một tầng chịu trách nhiệm retry chính, đặt total elapsed-time budget, bounded backoff + jitter, và đo số attempts thực tế. Với invalidation sau commit, **outbox/reconciliation** đáng tin hơn chặn request để liên tục DEL cho tới khi Redis hồi phục.

## 20. Circuit breaker: fail fast khi Redis liên tục lỗi

~~~mermaid
stateDiagram-v2
    [*] --> CLOSED
    CLOSED --> OPEN: Lỗi/slow calls vượt ngưỡng
    OPEN --> HALF_OPEN: Hết recovery wait
    HALF_OPEN --> CLOSED: Probe thành công
    HALF_OPEN --> OPEN: Probe lỗi
~~~

- **CLOSED:** cho phép gọi Redis, đo success/failure/slow calls.
- **OPEN:** không tiếp tục chờ Redis cho mỗi request; gọi bounded source fallback hoặc trả lỗi theo policy.
- **HALF_OPEN:** chỉ cho ít probes được giới hạn, không flood khi Redis vừa hồi phục.

**Circuit breaker không thay timeout:** nếu calls không kết thúc, breaker có thể không nhận signals kịp thời. Ngược lại, **timeout không thay breaker:** nếu Redis đang down, mỗi caller vẫn tốn hàng chục/hàng trăm ms trước khi fallback.

Cấu hình phải phân biệt:

- `nil` từ Redis GET là **MISS bình thường**, không phải lỗi để mở breaker.
- `RedisConnectionFailureException`, timeout hoặc network exception có thể là failure.
- Authentication/serialization/config error thường không được cứu bằng retry liên tục.
- Breaker của Redis GET không nên trộn với breaker của DB critical write.
- Đo OPEN duration, half-open failures, suppressed calls, reconnect và source fallback traffic.

## 21. Bulkhead bảo vệ database khi cache chết

Giả sử 5.000 requests/s, Redis HIT 90%, database bình thường nhận khoảng 500 reads/s trong mô hình đơn giản. Nếu Redis outage, cache miss/error có thể làm **5.000 reads/s** tràn xuống DB — tăng 10 lần dù timeout Redis chỉ 50 ms.

~~~mermaid
flowchart LR
    A["HTTP requests"] --> R{"Redis cache/circuit"}
    R -->|"HIT"| H["Trả nhanh"]
    R -->|"MISS/ERROR"| B{"Source bulkhead"}
    B -->|"Cho phép"| D["Database với deadline"]
    B -->|"Hết slot/budget"| E["503/429 hoặc stale nếu được phép"]
    D -->|"Found"| S["Trả kết quả"]
~~~

Bảo vệ nguồn:

1. Concurrency semaphore và bounded queue cho source queries.
2. DB connection pool/statement timeout có giới hạn.
3. Rate limit/budget theo endpoint hoặc request class.
4. Không retry DB quá hạn hay khi pool đã saturation.
5. Cân nhắc bỏ trường phụ trợ như facets/count đắt khi degrade nếu sản phẩm cho phép.
6. Stale fallback **chỉ** cho loại dữ liệu được phép cũ.
7. Phân loại overload, cache MISS, DB NOT_FOUND và lỗi backend rõ ràng.

**Timeout bảo vệ thời gian từng caller, bulkhead bảo vệ năng lực của nguồn.**

## 22. Cache stampede khi Redis timeout hoặc TTL hết

~~~mermaid
sequenceDiagram
    participant A as JVM A
    participant B as JVM B
    participant R as Redis
    participant D as Database
    A->>R: GET hotKey
    B->>R: GET hotKey
    R--xA: Timeout
    R--xB: Timeout
    A->>D: Fallback SELECT hotKey
    B->>D: Fallback SELECT hotKey
    D-->>A: Snapshot
    D-->>B: Snapshot
~~~

Khi nhiều callers cùng MISS hoặc Redis ERROR, cần:

- **Local single-flight** theo key trong mỗi JVM, ví dụ Caffeine atomic `get(key, loader)` hoặc `@Cacheable(sync=true)` với provider hỗ trợ.
- **Distributed per-key coordination** chỉ khi đo thấy nạp trùng nguồn gây tải đáng kể; lease phải có TTL, token-safe release và fencing/version guard nếu dữ liệu nhạy.
- **Bounded source concurrency** để Redis outage không biến thành DB outage, vì distributed lock ở Redis có thể cũng unavailable khi Redis lỗi.
- **TTL jitter** để nhiều key không hết hạn cùng lúc.
- **Canonical cache key đủ tenant/scope**, để không gom các query khác quyền.
- Không khóa toàn cục mọi key vì một hot key chậm sẽ làm các query khác không tiến được.

## 23. Caffeine local không có TCP timeout, nhưng loader vẫn phải có deadline

Caffeine lưu object trong JVM, nên một cache HIT cơ bản không đợi TCP Redis. Nhưng khi MISS, loader có thể gọi DB/HTTP/search index và bị chậm.

~~~java
LoadingCache<String, ProductSnapshot> cache =
        Caffeine.newBuilder()
                .maximumSize(10_000)
                .expireAfterWrite(Duration.ofSeconds(30))
                .build(key -> repository.load(key));
~~~

Nếu `repository.load(key)` block vô hạn, `cache.get(key)` cũng có thể block. Vì vậy:

- Đặt DB/query/socket timeout và absolute operation deadline cho loader.
- Giới hạn source concurrency và điều phối cùng hot key trong từng JVM.
- Caffeine local single-flight **không bao phủ nhiều JVM**.
- Không cache exception/timeout thành `NOT_FOUND`.
- Kiểm tra `refreshAfterWrite`, async reload và version semantics nếu dùng.
- Đặt `maximumSize`/`maximumWeight` để không làm heap/GC gây latency bất thường.

Một Caffeine L1 giữ bản cũ có thể dùng làm fallback Redis lỗi **chỉ khi freshness/authorization policy cho phép**.

## 24. Stale-if-error là một hợp đồng nghiệp vụ riêng

Khi Redis TIMEOUT, application có thể muốn dùng `lastKnownGood`:

~~~text
Cache ERROR/TIMEOUT
  -> Nếu business allows stale và staleAge <= approved budget:
       trả last-known-good snapshot, ghi metric về stale serve
  -> Nếu không:
       bounded authoritative source fallback hoặc trả 503
~~~

**Caffeine entry đã expired có thể không còn truy xuất bằng `getIfPresent`.** Muốn phục vụ bản stale phải có thiết kế giữ snapshot cuối hợp lệ riêng, hoặc cache policy có chủ đích; không tự giả định expired entries vẫn đọc được.

| Dữ liệu | Stale fallback | Rủi ro |
| --- | --- | --- |
| Mô tả sản phẩm công khai | Có thể trong thời gian ngắn | Hiển thị tên/ảnh cũ |
| Feature flag không nhạy | Có thể theo version/SLO | Có flag cần tắt khẩn cấp |
| Tin/bài viết công khai | Có thể | Xóa nội dung vi phạm phải được ưu tiên |
| Tồn kho để hiển thị | Chỉ tham khảo | Không dùng để quyết định giữ hàng |
| Giá chốt/số dư | Không dùng để quyết định | Sai giao dịch |
| Quyền vừa bị thu hồi | Thường không | Nguy cơ security |

**HTTP `stale-if-error`** là directive cho HTTP caches trong điều kiện protocol cho phép, không phải cấu hình Redis/Caffeine tự động. Một Spring Cache cache entry không tự đọc HTTP `Age` hoặc `Cache-Control`.

## 25. Timeout khi invalidation sau commit

Sau khi database commit v8, ứng dụng thường phải xóa hoặc cập nhật cache và thông báo tới các tầng liên quan:

~~~text
Database COMMIT v8
  -> Redis EVICT product:42
  -> Caffeine L1 invalidation trên các JVM có liên quan
  -> CDN purge nếu HTTP response được cache
~~~

Redis DEL timeout **không cho biết chắc DEL đã chạy hay chưa**. Nếu xóa không thành công, dữ liệu cũ có thể tiếp tục được phục vụ sau commit; nếu retry quá muộn, nó có thể xóa một value mới vừa được nạp.

Cần:

1. Đảm bảo thời điểm invalidation sau commit thật, ví dụ AFTER_COMMIT event hoặc transaction-aware cache manager phù hợp.
2. Với nghiệp vụ không được mất event, dùng **transactional outbox**, consumer idempotent, retry/reconciliation.
3. Theo dõi failure và lag của từng cache backend; Redis DEL không tự xóa Caffeine của JVM khác hoặc CDN.
4. Bảo vệ loader đến muộn bằng generation hoặc version-aware conditional publish.
5. Không cho Redis retry kéo dài toàn HTTP deadline khi DB đã commit; xử lý bất đồng bộ với cơ chế tin cậy khi cần.

**Late-loader race:**

~~~text
T0 Reader A GET Redis MISS; đọc DB v7 rồi bị pause.
T1 Writer B COMMIT DB v8.
T2 Writer B EVICT Redis key.
T3 Reader A tỉnh lại, SET key=v7 sau khi eviction.
~~~

Timeout nhỏ không chặn race này. Có thể dùng version namespace hoặc fencing/atomic compare-and-set theo source version. Với query/list cache, **dataset/index generation** thường cần thiết hơn một product version đơn lẻ.

## 26. Pipelining, batching và Lua: timeout không bảo đảm rollback

| Cách gọi | Ưu điểm | Khi timeout |
| --- | --- | --- |
| `MGET` | Ít round trips cho nhiều keys cùng khả năng truy cập | Payload lớn làm response chậm |
| Pipeline nhiều `SET` | Giảm RTT | Một số lệnh có thể đã chạy dù chưa nhận replies |
| `MULTI/EXEC` | Transaction Redis trong phạm vi hỗ trợ | Client timeout không có nghĩa EXEC chưa xảy ra |
| `EVAL` / Lua | Xử lý logic atomically trên một node | Script nặng có thể block server, client timeout không tự dừng |
| Parallel commands | Giảm elapsed time khi độc lập | Tăng pending commands và server load |

Đặt **batch size, payload, concurrency, command deadline** theo workload. Redis Cluster ràng buộc hash slot đối với các multi-key operations; lỗi `CROSSSLOT` là lỗi thiết kế key/routing, **không thể sửa bằng tăng timeout hay retry**.

Không nhầm **batching** với **parallelism** hoặc **atomicity**. Pipeline timeout giữa chừng không thể là bằng chứng rollback các SET đã được Redis thực hiện.

## 27. Metrics và alert: đo thời gian request thực sự tiêu thụ

Một request có thể chậm ở những chỗ Redis server không hề chậm:

~~~text
DNS/discovery       30 ms
Pool wait           80 ms
Client queue       150 ms
Network transfer    25 ms
Redis CPU execution  2 ms
Decode/scheduling   13 ms
Application work    20 ms
-------------------------
Total              320 ms
~~~

Nếu chỉ nhìn Redis `SLOWLOG`, server command execution 2 ms có vẻ ổn. Nhưng người dùng phải chờ 320 ms.

| Metric | Phải đo gì? | Cách dùng |
| --- | --- | --- |
| Cache operation duration | Wall-clock GET/PUT/EVICT | So p95/p99 với cache budget |
| Connection establish/errors | DNS, TCP, TLS nếu instrumented | Phát hiện reconnect/network |
| Pool wait/active/idle | Borrow latency/waiters | Phát hiện pool exhaustion |
| Client pending commands | Queue depth/age | Phát hiện overload |
| Redis driver command duration | Client-side command time | Đối chiếu server CPU/network |
| Timeout by stage | connect, borrow, command, request | Không gộp tất cả thành lỗi duy nhất |
| Circuit breaker state | OPEN/HALF_OPEN và số probes | Theo dõi fail fast/recovery |
| Retry attempts | Redis attempts per logical request | Phát hiện retry amplification |
| Source fallback QPS | DB/search traffic sau cache failure | Bảo vệ nguồn |
| Source pool saturation | Active/waiters/queue | Phát hiện outage lan sang DB |
| Stale-read/version mismatch | Dữ liệu cũ sau write | Bảo vệ correctness |
| HTTP p95/p99/5xx | End-to-end SLO | Đánh giá kết quả thực tế |

**Không dùng raw cache key, user ID hoặc token làm metric label**: cardinality sẽ bùng nổ và có rủi ro lộ dữ liệu. Dùng cache name, endpoint class, Redis node/region, operation và failure class chuẩn.

### Vì sao mean latency dễ đánh lừa?

Nếu 99% GET nhanh 2 ms còn 1% mất 500 ms, average có thể chỉ vài ms nhưng HTTP p99/p99.9 rất xấu. Không đặt timeout chỉ từ mean; xem tail percentiles, failure injection, Redis failover và tác động của false timeouts tới retry/fallback.

## 28. Java: deadline dựa trên đồng hồ đơn điệu

Một helper tính **thời gian còn lại** trong một JVM:

~~~java
import java.time.Duration;

public final class OperationDeadline {
    private final long expiresAtNanos;

    private OperationDeadline(long expiresAtNanos) {
        this.expiresAtNanos = expiresAtNanos;
    }

    public static OperationDeadline after(Duration budget) {
        if (budget.isNegative() || budget.isZero()) {
            throw new IllegalArgumentException(
                    "Budget must be positive");
        }
        return new OperationDeadline(
                System.nanoTime() + budget.toNanos());
    }

    public Duration remaining() {
        long nanos = expiresAtNanos - System.nanoTime();
        return Duration.ofNanos(Math.max(0L, nanos));
    }

    public boolean expired() {
        return remaining().isZero();
    }
}
~~~

`System.nanoTime()` thích hợp tính elapsed time trong process, không phải UTC timestamp truyền giữa các host. Nếu truyền deadline xuyên HTTP/gRPC, cần quy tắc deadline/remaining budget rõ và tính tới clock skew; không tự biến một con số nanoTime ở JVM A thành thời điểm của JVM B.

Helper này **không tự hủy Redis/DB I/O**. Mỗi client phải có timeout/cancellation phù hợp, và application phải kiểm tra lại remaining budget **trước mỗi retry và source fallback**.

~~~text
requestDeadline = 300ms
reserveResponse = 40ms
redisAttemptBudget = min(40ms, remaining - reserveResponse)
if time left permits:
    Redis GET
    HIT -> return
    MISS -> source query within remaining deadline
    ERROR -> bounded fallback only if source policy permits
else:
    fast failure; don't spawn another attempt
~~~

Nếu remaining âm hoặc không đủ response reserve, đừng làm phép tính timeout âm rồi để driver tự quyết định vô hạn.

## 29. Async/reactive timeout không nhất thiết ngắt lệnh ở server

Trong một dịch vụ WebFlux:

~~~java
Mono<ProductSnapshot> loaded =
        redisRead(key)
                .timeout(Duration.ofMillis(80))
                .onErrorResume(
                        TimeoutException.class,
                        ignored -> boundedSourceRead(key));
~~~

`redisRead` và `boundedSourceRead` là methods trả `Mono` do ứng dụng cung cấp; cần imports Reactor và `TimeoutException` phù hợp. Fallback vẫn phải có **circuit/bulkhead/remaining deadline**, không cứ một timeout là spawn source query vô hạn.

`Mono.timeout()` có thể lỗi và hủy subscriber theo Reactor semantics, nhưng không chứng minh command đã tới Redis bị rollback. `CompletableFuture.orTimeout()` cũng có thể làm future timeout mà underlying I/O vẫn đang chạy. Gateway trả 504 không đồng nghĩa mọi Redis/DB pending calls đã được giải phóng.

Không block event loop bằng synchronous `get()` tùy tiện. Chọn sync/reactive API theo application stack, kiểm tra cancellation propagation và đo resource cleanup trong fault injection.

## 30. Những môi trường deployment cần đo riêng

| Môi trường | Rủi ro | Điều kiểm tra |
| --- | --- | --- |
| Redis standalone cùng AZ | Pool saturation, server queue, network glitch | GET p99 và borrow wait |
| Redis Sentinel | Primary failover, reconnect, discover master | Recovery time và attempts |
| Redis Cluster | MOVED/ASK, topology refresh, hot slot | Route/slot, pending commands |
| Multi-region Redis | RTT lớn, TLS, packet loss | Percentiles theo region |
| Kubernetes | Pod churn, DNS, cold-start storms | Connection/reconnect rates |
| 8 Spring Boot replicas | Concurrent MISS và source amplification | Source QPS, bulkhead |
| Caffeine L1 | Loader blocking, heap/GC, stale per JVM | Loader time, cache size |
| CDN + origin | Edge purge, origin request bursts | HTTP deadline, origin QPS |
| Heavy Lua/batch jobs | Redis event loop bị chặn | SLOWLOG, server CPU/p99 |

**Không copy một timeout từ local Docker cho multi-region production.** Timeout phải phù hợp SLO endpoint, đường mạng, kích thước response và percentile. Một giới hạn quá nhỏ tạo false failures và retry storm; quá dài làm request giữ thread/connection, xấu tail latency và che quá tải.

## 31. Ma trận kiểm thử timeout, failover và tải nguồn

**Chỉ test Redis GET trả dữ liệu đúng chưa đủ.** Cần dựng điều kiện lỗi có kiểm soát và quan sát **thời gian end-to-end, attempts, connection cleanup, source amplification và tính đúng đắn**.

| Tình huống thử | Cách tạo điều kiện | Điều phải xác minh |
| --- | --- | --- |
| Redis trả HIT nhanh | Warm cache, hoạt động bình thường | Đúng value/version, latency thấp |
| Redis trả MISS | Xóa key hợp lệ | Gọi nguồn và cache-fill theo policy |
| TCP connect blackhole | Proxy/firewall test silently drop packets | Connect timeout và request deadline có hiệu lực |
| Connection refused | Ngắt Redis listener test | Fail fast, retry/breaker có giới hạn |
| Redis command không có response | Network fault proxy giữ/trễ response | Command timeout, không giữ pending vô hạn |
| Pool exhausted | Giữ mọi connection pool trong test | Pool borrow wait có max-wait; không kẹt lâu |
| DNS/topology delay | Inject delay/error ở discovery | Tổng request vẫn tuân deadline |
| TLS handshake delay | Fault injection trên TLS path | Connect/TLS/total deadline được kiểm chứng |
| Sentinel primary failover | Kill/restart primary trong test cluster | Topology reconnect có giới hạn, không retry storm |
| Cluster MOVED/ASK | Di chuyển slot/topology | Driver route lại; không coi topology error là NOT_FOUND |
| Redis slow Lua command | Lệnh test có độ trễ được kiểm soát | Client timeout không giả định server rollback |
| Network ACK loss sau SET | Drop response sau khi server đã nhận | Retry không ghi stale hoặc lặp side effect |
| Redis outage + nhiều callers | Cùng hot key trên nhiều JVM | DB fallback QPS được giới hạn |
| Cache invalidation timeout | Redis DEL fails sau DB commit | Outbox/retry/observability, không coi như đã hội tụ |
| Late loader | Reader v7 pause, writer v8 commit + evict | Không đè namespace/version mới |
| Recovery half-open | Redis hồi phục sau outage | Chỉ số lượng probes hữu hạn rồi phục hồi |
| Source timeout khi fallback | DB chậm hơn remaining deadline | Không tiếp tục cố hoàn thành quá request deadline |

Dùng **network fault proxy**, Redis test container/cluster test hoặc fault-injection infrastructure đã được kiểm soát. Không bắn lệnh chặn Redis production để mô phỏng timeout. Các bài test concurrency nên dùng **barrier/latch/fake clock** để ổn định thứ tự thay vì sleep ngẫu nhiên.

### Thứ tự kiểm thử timeout quan trọng

Một test có thể khởi tạo Redis connection trước, sau đó mới chặn network; nó kiểm tra **command timeout**, **không kiểm tra connect timeout**. Một test pool exhaustion phải tạo contention **ở pool** thay vì cố làm server Redis chậm. Nếu proxy lỗi trả RST ngay, đó là connection reset, **không phải trường hợp silent timeout**.

Vì vậy, mỗi test phải xác định được giai đoạn thực tế bị chặn, không chỉ assert exception có chữ “timeout”.

## 32. Ví dụ benchmark: hiệu năng bình thường và chịu lỗi

Giả sử một Spring Boot API có **5.000 requests/s**, Redis HIT 90%, database ổn định khoảng 500 reads/s, HTTP deadline **300 ms**. Đây là mô hình minh họa dùng để xây test, **không phải thông số đề xuất cho mọi hệ thống**.

### A. Ngân sách thiết kế

| Hạng mục | Ngân sách tối đa theo đường MISS/ERROR |
| --- | ---: |
| Auth/validation | 25 ms |
| Redis cache operation tổng | 50 ms |
| DB fallback | 160 ms |
| Serialization/HTTP response reserve | 35 ms |
| Scheduling/queue margin | 30 ms |
| **Tổng** | **300 ms** |

Trong đường cold-connect, cache operation 50 ms có thể dự trù ví dụ pool 8 + TCP 15 + command 22 + decode 5 ms. Đây **chỉ là một phép chia phục vụ thí nghiệm**. Đừng áp 15 ms connect timeout trên mạng nhiều vùng có RTT không tương thích; nếu thực tế connect cần lâu hơn, phải điều chỉnh kiến trúc, budget, connection reuse hoặc SLO.

### B. Phép tính fallback khi Redis lỗi

Bình thường:

\[
Q_{\mathrm{DB}}\approx5000(1-0.90)=500\ \mathrm{reads/s}.
\]

Redis outage, nếu mọi request fallback không giới hạn:

\[
Q_{\mathrm{DB}}\approx5000\ \mathrm{reads/s},
\]

gấp **10 lần** bình thường, chưa kể retry hay stampede. Cho dù cache command timeout chỉ 50 ms, DB vẫn có thể bị quá tải.

Một chiến lược bảo vệ:

1. Redis breaker mở sau khi đo thấy lỗi liên tục (ngưỡng theo SLO).
2. Cho một nhóm GET có thể stale trong ngân sách; không áp cho giao dịch chính xác.
3. Giới hạn nguồn bằng bulkhead/rate limit được sizing theo năng lực thực.
4. Requests không thể xử lý đúng hạn bị shed/fail fast thay vì tạo queue không giới hạn.
5. Chỉ nhận một lượng probes hạn chế khi Redis hồi phục.
6. Khi breaker đóng lại, tránh mọi instances đồng loạt warm toàn bộ keys.

**Đo cả availability lẫn correctness:** không coi response 200 từ bản stale vượt SLA là thành công, và không đếm 404 giả do cache TIMEOUT thành MISS hợp lệ.

## 33. Những anti-pattern khi đặt timeout

| Anti-pattern | Vì sao nguy hiểm | Cách sửa |
| --- | --- | --- |
| Chỉ đặt `connect-timeout` | Command trên connection sẵn có vẫn chờ | Command deadline riêng |
| Chỉ đặt `commandTimeout` | Pool/DNS/TLS có thể chờ ngoài thời hạn | Operation/request deadline tổng |
| HTTP deadline ngắn hơn Redis timeout | Work vẫn chạy sau khi caller bỏ đi | Lan truyền remaining deadline |
| Retry vô hạn tới khi Redis hồi phục | Retry storm, vượt SLO | Bounded attempts/elapsed budget |
| Retry `INCR` sau timeout | Có thể tăng hai lần | Idempotency token/nguồn chuẩn |
| Timeout = cache MISS | Che lỗi, đẩy tải và false NOT_FOUND | Phân loại HIT/MISS/ERROR |
| Fallback DB không giới hạn | Redis outage biến thành DB outage | Bulkhead/circuit breaker |
| Nuốt mọi cache evict exception | Cache stale lâu và khó phát hiện | Outbox/retry/lag metrics |
| `sync=true` coi là distributed lock | Nhiều JVM vẫn nạp trùng | Đo duplicate loads, coordination phù hợp |
| Tăng pool và timeout cùng lúc khi p99 cao | Che saturation, tốn memory/threads | Quan sát queue/bottleneck trước |
| Timeout quá ngắn cho mọi payload | False timeouts và reconnect storm | Phân loại workload, bounded values |
| Timeout quá dài để “an toàn” | Tail latency xấu, resource retention | Fail fast theo SLO |
| Async future timeout = server đã dừng | Side effect có thể đã xảy ra | Idempotency/version và cancellation test |
| Redis failover = chắc chắn không mất cache write | Replication bất đồng bộ | Source/version authoritative |
| Dựa stale cache cho quyền/giữ hàng | Vi phạm correctness/security | Đọc nguồn xác thực |
| Caffeine GET nhanh nên loader không cần timeout | MISS vẫn block nguồn | Deadline/DB timeout cho loader |
| Chỉ đo Redis server SLOWLOG | Bỏ qua client pool/queue/network | Wall-clock và stage metrics |
| Tăng timeout để xử lý CROSSSLOT | Lỗi key placement, không phải chậm | Sửa key/slot/command design |

Một cấu hình timeout chạy tốt ở trạng thái bình thường có thể thất bại hoàn toàn dưới network partition. **Phải test cả điều kiện bất lợi, không chỉ cấu hình thành công.**

## 34. Checklist trước khi phát hành

~~~yaml
# Checklist kiến trúc, không phải cấu hình Spring Boot có thể chạy trực tiếp.
service: DATA_CACHING
chapter: Khả năng chịu lỗi
topic: Đặt giới hạn thời gian chờ cho kết nối và thao tác
request:
  absoluteDeadline: defined-per-endpoint
  remainingBudget: propagated-before-fallback-and-retry
  responseReserve: positive
redis:
  driver: lettuce-or-jedis-explicit
  connectTimeout: measured
  commandTimeout: measured
  poolBorrowTimeout: bounded-if-pooling
  tlsAndDiscovery: included-in-operation-budget
  pendingCommandQueue: bounded
  sentinelOrCluster: topology-aware-if-used
retry:
  totalElapsedTime: bounded
  attempts: bounded
  sideEffectIdempotency: required
  operationUnknownOutcome: handled
cache:
  missVsError: distinct
  invalidation: after-source-commit
  put: version-aware-when-needed
  localCaffeineLoader: bounded
fallback:
  sourceConcurrency: bounded
  sourceTimeout: within-remaining-deadline
  staleResponse: only-if-business-allows
reliability:
  breakerAndBulkhead: configured-where-needed
  outboxForCriticalInvalidation: when-required
  failover: tested
monitoring:
  - connection-and-command-timeouts
  - pool-wait-and-pending-queue
  - api-p95-p99
  - cache-hit-miss-errors
  - retry-amplification
  - source-fallback-qps
  - stale-read-and-invalidation-lag
~~~

Các câu hỏi phải trả lời được:

1. **SLO/deadline của endpoint là gì?** Timeout Redis có chừa thời gian cho DB fallback và HTTP response không?
2. **Timeout nào kiểm soát TCP connect?** DNS/TLS/discovery có được bao bởi tổng deadline không?
3. **Timeout nào kiểm soát một Redis GET/SET?** Nó bắt đầu từ lúc queue hay lúc command được gửi?
4. **Nếu connection pool hết**, caller chờ bao lâu và điều gì xảy ra khi hết max-wait?
5. **Driver có pooling hay shared connection?** Có đang cấu hình pool thực sự được sử dụng không?
6. **Nếu Redis TIMEOUT**, có phân biệt error, miss và NOT_FOUND ở cả controller và metrics?
7. **Khi Redis trả ACK thất lạc**, retry của SET/DEL/INCR có an toàn không?
8. **Có bao nhiêu tầng retry** (driver, service, gateway)? Total attempts tối đa là bao nhiêu?
9. **Breaker mở rồi**, database nhận tối đa bao nhiêu requests/s và đồng thời bao nhiêu queries?
10. **Caffeine loader chờ nguồn** có deadline riêng không? Có tạo single-flight trên từng JVM không?
11. **Redis primary failover** có khiến requests chờ vượt HTTP deadline hoặc mất cache writes không?
12. **After-commit invalidation timeout** được retry/reconcile ở đâu? Có log/metric lag không?
13. **Stale fallback** có bị dùng cho quyền truy cập, giá chốt hoặc số dư không?
14. **Đã test network blackhole khác connection refused** chưa?
15. **Có đo end-to-end p99**, pending command queue, pool wait và source QPS dưới outage chưa?
16. **Đã kiểm thử late-loader** và side effects chưa, thay vì chỉ assert một HTTP 200?

## 35. Câu hỏi tự kiểm tra

1. Connection timeout khác command timeout về giai đoạn được giới hạn thế nào?
2. Vì sao `commandTimeout=100ms` chưa đủ đảm bảo một request chỉ chờ Redis 100ms?
3. Pool acquisition timeout quan trọng khi nào?
4. `Socket read timeout` và absolute operation deadline có luôn tương đương không?
5. Tại sao cần tính remaining deadline trước khi fallback DB?
6. HTTP deadline 300ms, auth 25ms và Redis 40ms đã dùng; còn bao nhiêu thời gian trước khi trừ reserve?
7. Client Redis SET timeout có khẳng định server chưa ghi dữ liệu không? Vì sao?
8. Lệnh `INCR` có an toàn để retry mù sau timeout không?
9. Tại sao DEL retry có thể xóa một entry mới nạp?
10. Driver có 3 retries và service có 3 retries, một logical operation có thể tạo bao nhiêu attempts?
11. Cache MISS, CACHE ERROR/TIMEOUT và DB NOT_FOUND khác nhau thế nào?
12. Default CacheErrorHandler và custom error policy có thể làm gì khi Redis GET lỗi?
13. Circuit breaker giải quyết vấn đề nào mà timeout đơn lẻ không giải quyết?
14. Bulkhead bảo vệ DB khi Redis outage như thế nào?
15. Vì sao `@Cacheable(sync=true)` trên Caffeine không tự bảo đảm một loader toàn cụm?
16. Một entry Caffeine đã expired có chắc còn đọc được để stale fallback bằng `getIfPresent` không?
17. Redis Sentinel failover cần tính những giai đoạn nào ngoài command timeout?
18. Redis Cluster `CROSSSLOT` có phải lỗi transient có thể retry bằng timeout lớn hơn không?
19. Vì sao Redis replication bất đồng bộ ảnh hưởng data freshness sau failover?
20. Lua script timeout ở client có chứng minh script đã bị Redis hủy không?
21. `Mono.timeout` và `CompletableFuture.orTimeout` có bảo đảm command server bị rollback không?
22. Với 5.000 requests/s và HIT 90%, nguồn nhận bao nhiêu QPS trước/sau Redis outage theo mô hình đơn giản?
23. Vì sao SLOWLOG thấp mà Redis GET ở client vẫn có p99 cao?
24. Thiết kế một fault-injection test phân biệt TCP connect blackhole với pool exhaustion.
25. Nếu DB COMMIT v8 rồi DEL Redis timeout, chọn cơ chế nào để không mất invalidation?
26. Làm sao chặn reader v7 bị pause ghi lại cache sau writer v8?
27. Khi nào nên trả stale public description, khi nào nên trả 503 hoặc đọc nguồn authoritative?
28. Hãy đề xuất ngân sách cache, source và response dựa trên HTTP deadline đã cho, rồi giải thích phép đo cần thiết trước deploy.

## 36. Kết luận: timeout là một ngân sách, không phải một con số đơn lẻ

**Đặt giới hạn thời gian chờ cho kết nối và thao tác** là phần cơ bản của **khả năng chịu lỗi** khi dùng Redis, Caffeine và Spring Cache. **Connect timeout** giới hạn mở kết nối; **command/response timeout** giới hạn chờ một lệnh; **pool-acquisition timeout** giới hạn chờ connection; còn **absolute request deadline** đặt trần thời gian mà toàn đường xử lý được phép tiêu thụ.

Khi Redis lỗi, application phải phân biệt **MISS, ERROR và NOT_FOUND**, tránh retry thiếu idempotency, giới hạn fallback để không làm hỏng database và theo dõi pool/queue/p99. Timeout **không chứng minh Redis đã rollback**, không tự chặn late loader, không xóa Caffeine ở JVM khác và không giải quyết replication lag; những vấn đề này cần version/invalidation, outbox và chính sách consistency riêng.

Trong **DATA_CACHING**, hãy bắt đầu từ **SLO nghiệp vụ**, chọn các timeout theo stack và tải đo được, đưa mọi attempt dưới deadline còn lại, bảo vệ nguồn bằng bulkhead/circuit breaker và kiểm thử failover, network blackhole, stale-read và retry amplification.

**Một hệ cache chịu lỗi tốt không chỉ phản hồi nhanh khi HIT: nó còn biết dừng đúng hạn, giữ nguồn sống và bảo đảm các quyết định nghiệp vụ không dựa trên trạng thái cache thiếu tin cậy.**
