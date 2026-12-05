# Sử dụng kết nối, pool kết nối và giới hạn thời gian chờ

> **Chương:** Redis cho cache  
> **Module:** DATA_CACHING  
> **Trọng tâm:** Thiết kế đường kết nối từ ứng dụng đến Redis sao cho tái sử dụng tài nguyên, kiểm soát độ trễ và tải nguồn dữ liệu; phân biệt cách dùng Lettuce/Jedis, connection pooling, multiplexing và các loại timeout trong Caffeine–Redis–Spring Cache.

## Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích vòng đời một kết nối TCP tới Redis, chi phí thiết lập và lợi ích tái sử dụng kết nối.
2. Phân biệt **kết nối dùng chung có multiplexing** với **mượn một kết nối độc lập từ pool**, đặc biệt giữa Lettuce và Jedis.
3. Hiểu ý nghĩa của giới hạn pool như `maxTotal`, `maxIdle`, `minIdle`, `maxWait`, cũng như giới hạn connection thực tế ở Redis server.
4. Phân biệt **connect timeout**, **pool acquisition timeout**, **command/response timeout**, **request deadline** và timeout của source fallback.
5. Tính toán áp lực kết nối và in-flight command từ lưu lượng, latency và số replica mà không nhầm số command đồng thời với số TCP socket cần mở.
6. Thiết kế retry/backoff/circuit breaker, overload shedding và cách xử lý trạng thái **không biết lệnh đã được Redis thực thi hay chưa** sau timeout.
7. Áp dụng các nguyên tắc với Spring Data Redis, Lettuce, Jedis, Redis Cluster, Sentinel và Caffeine L1.
8. Đo và kiểm thử pool exhaustion, Redis chậm, reconnect storm, timeout, failover và tác động tới DB QPS, p95/p99 cùng tính đúng đắn của cache.

## 1. Vì sao Redis connection là một phần của thiết kế cache?

Cache giúp giảm độ trễ đọc bằng cách tránh những truy vấn nguồn tốn kém. Nhưng Redis không nằm trong heap của ứng dụng: mỗi `GET`/`SET` vẫn phải qua client, connection, network và Redis server.

Một cache hit trên Redis có thể chậm khi:

- Client đang chờ mượn connection từ pool.
- Kết nối chưa thiết lập nên cần TCP/TLS handshake.
- Redis server đang nhiều tác vụ và phải queue command.
- Request/response đang chịu network latency hoặc packet loss.
- Một value quá lớn làm tăng thời gian truyền, giải mã và giữ buffer.
- Redis đang failover, reshard hoặc client chưa cập nhật topology.
- Thread của ứng dụng bị chặn quá lâu rồi hết deadline HTTP.

Do đó, **cache hit rate cao không tự đồng nghĩa p99 thấp**. Đường truy cập Redis phải được thiết kế như một phần của ngân sách latency, memory và tải nguồn.

### Sơ đồ đường đọc

```mermaid
flowchart TD
    A["HTTP request"] --> B{"Caffeine L1 hit?"}
    B -- "Có" --> C["Trả snapshot hợp lệ"]
    B -- "Không" --> D["Redis client/connection"]
    D --> E{"Connection/command thành công?"}
    E -- "Có, Redis hit" --> F["Kiểm tra revision/TTL, populate L1"]
    F --> C
    E -- "Có, Redis miss" --> G["DB load trong source budget"]
    E -- "Timeout / connection error" --> H["Fallback có giới hạn / fail fast"]
    G --> I["Version-aware cache fill"]
    I --> C
    H --> J["Không biến lỗi Redis thành cache miss hàng loạt"]
```

Một client pool không giải quyết mọi vấn đề. Nó quản lý một loại tài nguyên — connection — trong khi vẫn phải kiểm soát **số command đang bay**, **độ dài queue**, **deadline** và **số truy vấn DB phát sinh khi Redis lỗi**.

## 2. Kết nối TCP có vòng đời và chi phí

Một kết nối tới Redis thường trải qua:

1. Resolve host/DNS nếu cần.
2. Mở TCP connection; thiết lập TLS nếu có.
3. Xác thực bằng ACL/credential và chọn cấu hình giao thức phù hợp.
4. Trao đổi nhiều command và response trên kết nối còn sống.
5. Phát hiện connection idle/stale, lỗi I/O hoặc Redis đóng kết nối.
6. Reconnect/reauthenticate theo policy; đóng connection khi shutdown.

```text
Application                 Redis server
     |                            |
     |--- TCP/TLS establish ----->|
     |--- AUTH / handshake ------>|
     |--- GET K1 ---------------->|
     |<------------- response ----|
     |--- GET K2 ---------------->|
     |<------------- response ----|
     |--- SET K3 ---------------->|
     |<------------- response ----|
     |--- close / reconnect ----->|
```

Nếu code tạo một connection mới cho mỗi request, ứng dụng phải trả lại nhiều chi phí setup; số socket/TLS session tăng, Redis có thêm client connections, và hệ thống dễ gặp reconnect storm.

**Tái sử dụng kết nối** giúp giảm setup overhead, nhưng cần giới hạn concurrency và biết thư viện client có cho dùng chung connection giữa nhiều thread hay không.

## 3. Một connection có thể xử lý nhiều command như thế nào?

Redis protocol cho phép nhiều command được gửi trên một kết nối. Tuy nhiên, cách client xử lý concurrency khác nhau:

- **Synchronous request/response:** code gửi lệnh và chờ response, thường làm luồng gọi bị chặn.
- **Asynchronous API:** trả một future/promise; thread ứng dụng có thể tiếp tục công việc khác.
- **Pipelining:** gửi nhiều command mà không đợi từng response; server vẫn xử lý các command đó.
- **Multiplexing:** client quản lý nhiều command đang bay trên cùng một native connection và ánh xạ response về từng caller, theo khả năng của driver.

```text
Một shared native connection với nhiều in-flight operations:

Thread A -- GET K1 --\
Thread B -- GET K2 ---+--> Client I/O --> TCP socket --> Redis
Thread C -- SET K3 --/         |             |
                              +-- response correlation
```

**Không đồng nhất multiplexing với Redis chạy mọi command song song trên một socket.** Redis vẫn phải xử lý các command theo cơ chế của nó; một lệnh nặng hoặc response lớn có thể tăng queue/head-of-line latency cho các lệnh khác.

Cũng không được suy rằng **1 TCP connection = chỉ 1 in-flight command**. Suy luận đó không đúng với một số client async như Lettuce có hỗ trợ multiplexing.

## 4. Lettuce và Jedis: khác biệt ảnh hưởng thiết kế pool

Hai client Java phổ biến có mô hình sử dụng khác nhau ở các API thông dụng.

| Khía cạnh | Lettuce | Jedis |
| --- | --- | --- |
| I/O model phổ biến | Dựa trên Netty, hỗ trợ synchronous, asynchronous, reactive | API lệnh đồng bộ trên connection; thư viện có thêm các API khác theo phiên bản |
| Dùng chung native connection | Có thể dùng chung connection cho nhiều thread với các command phù hợp | Một object `Jedis` đại diện connection không được mặc định chia sẻ cho nhiều thread |
| Multiplex nhiều command | Có, với connection/API phù hợp | Thường dùng pool để các thread có tài nguyên riêng khi thao tác đồng bộ |
| Pool cho GET/SET đơn giản | Không mặc nhiên bắt buộc | Thường là phương án an toàn thông dụng cho nhiều thread |
| Blocking/transaction/pubsub | Có trạng thái/semantics đặc biệt, thường nên dành connection thích hợp | Dùng connection riêng/borrow pool theo contract |
| Topology | Có cluster/sentinel-aware API | Có cluster/sentinel-aware API |
| Giới hạn quan trọng | Một shared connection không giới hạn queue/in-flight tự động | Pool quá nhỏ gây chờ; quá lớn gây socket/Redis overhead |

**Trọng điểm:** đừng chọn kích thước pool dựa trên một câu “Redis là single-threaded” hoặc “cứ mỗi HTTP thread phải có một connection” mà không xét **driver** và **cách gọi API**.

### Lettuce

Một `StatefulRedisConnection` của Lettuce thông thường có thể được chia sẻ giữa nhiều thread cho các lệnh regular; driver điều phối đồng thời và response. Với transaction, blocking command, Pub/Sub hoặc những thao tác phụ thuộc trạng thái connection, phải xem tài liệu đúng phiên bản và thường dùng connection chuyên biệt/pool.

### Jedis

Với API Jedis đồng bộ truyền thống, một connection được mượn để một caller sử dụng, rồi **trả lại pool**. Dùng cùng một `Jedis` object từ nhiều thread có thể làm hỏng tương quan command/response hoặc vi phạm contract của client.

**Không quy mọi phiên bản của hai thư viện thành một quy tắc bất biến**; thư viện thay đổi API theo release. Cần xác minh đúng dependency đang dùng, đặc biệt với client cluster-aware và các tính năng async.

## 5. Khi nào thật sự cần connection pool?

Pool giúp tái sử dụng nhiều connection có vòng đời được quản lý:

```text
                 +---------------------------+
Thread 1 ------> | borrow connection A       |
Thread 2 ------> | borrow connection B       | --> Redis
Thread 3 --wait->| pool: total max = 2       |
                 +---------------------------+
                     return A/B after use
```

Pool phù hợp khi:

- API client/operation không an toàn để một object connection bị nhiều thread dùng đồng thời.
- Một số tác vụ cần giữ connection riêng trong transaction, Pub/Sub hay blocking read.
- Muốn giới hạn rõ số connection vật lý mà nhóm caller đồng thời mượn.
- Cần quản lý idle connection, validation và lifecycle theo policy thống nhất.

Pool **không mặc nhiên cần** với shared multiplexed connection cho GET/SET thông thường. Pool không tạo nhiều Redis shard và không làm một server có thêm CPU. Nhiều connection hơn có thể tăng tải và tăng memory buffers.

### Ba mô hình phải phân biệt

1. **Một shared multiplexed Lettuce connection:** nhiều caller, một hoặc ít TCP socket; số in-flight command có thể lớn.
2. **JedisPool:** nhiều caller mượn connection, mỗi borrowed connection có một ownership/lifecycle rõ.
3. **Pool các Lettuce connection:** hữu ích cho các operation yêu cầu trạng thái/connection riêng; không nên mặc định bật cho mọi read nếu một shared connection đã đạt SLO.

**Sai lầm phổ biến:** bật pool vì cho rằng “nhiều connection = nhanh”, rồi bỏ qua queue wait, Redis server CPU và command timeout.

## 6. Giải nghĩa tham số pool

Các pool Java thường có những khái niệm:

| Tham số | Ý nghĩa | Cạm bẫy |
| --- | --- | --- |
| `maxTotal` / `max-active` | Số connection có thể được pool cho mượn đồng thời/tổng active theo pool | Nhân với số pool và số replica |
| `maxIdle` | Số connection nhàn rỗi có thể giữ lại | Giữ quá nhiều socket/TLS session khi traffic thấp |
| `minIdle` | Số connection idle tối thiểu mà pool cố duy trì theo policy | Có thể gây prewarm/reconnect tăng tải |
| `maxWait` / `max-wait` | Thời gian caller được phép đợi khi pool không còn connection | Không thay thế Redis command timeout |
| `blockWhenExhausted` | Có chờ hay fail ngay khi pool hết capacity | Chờ quá lâu gây queue và request timeout |
| Validation | Kiểm tra connection khi borrow/return hoặc nền | Có thể thêm command/latency nếu quá thường xuyên |
| Eviction/idle maintenance | Loại connection idle/stale | Cấu hình sai gây churn/reconnect storm |

Tên và semantics chính xác phụ thuộc implementation pool, thư viện và phiên bản. **Một pool maxTotal=50 không có nghĩa Redis chỉ nhận tối đa 50 command đang bay** nếu tồn tại các shared connections/pools khác hoặc mỗi connection hỗ trợ nhiều in-flight command.

### Số lượng pool thực tế

Nếu có:

- 12 API replicas.
- Mỗi replica có một Jedis pool `maxTotal=40`.
- Mỗi replica có thêm một pool khác cho job nền `maxTotal=10`.

Số connection mà ứng dụng có thể mở từ các pool này trong tình huống tất cả active:

\[
12\times(40+10)=600\ \text{connections}
\]

Cộng thêm connection của monitoring, admin, replica, failover client, cluster topology và những ứng dụng khác. Redis server có giới hạn `maxclients` và giới hạn file descriptor; không lấy `maxclients` làm ngân sách duy nhất vì CPU, RAM và network có thể bão hòa từ trước.

## 7. Pool exhaustion: điều gì xảy ra khi hết connection?

Một tình huống:

```text
Pool maxTotal = 20
20 threads đã borrow connection
Thread 21...200 đến đồng thời
      |
      +-- block chờ connection trong maxWait
      +-- quá maxWait => lỗi acquire
      +-- caller có thể trả 503 hoặc fallback theo policy
```

Pool exhaustion không nhất thiết chứng minh Redis đang chậm. Có thể do:

- Thời gian mỗi caller giữ connection quá dài.
- Code quên trả connection.
- Caller dùng Redis connection rồi gọi DB/HTTP khác trước khi return.
- Transaction hoặc blocking operation giữ connection.
- Pool đặt quá nhỏ so với concurrency thực.
- Redis command chậm làm borrow duration tăng.
- Một đoạn code retry liên tục giữ/borrow connection nhiều lần.
- Tất cả replica cùng tăng tải sau deploy hoặc cache miss storm.

### Quy tắc thực dụng

**Giữ connection chỉ trong phạm vi Redis operation cần thiết.** Không giữ connection khi đang chờ một DB query, HTTP downstream hoặc làm việc CPU dài nếu không có yêu cầu transaction/connection state thật sự.

Giải phóng tài nguyên bằng cấu trúc rõ ràng như `try-with-resources` với Jedis.

## 8. Jedis: ví dụ mượn và trả connection an toàn

Ví dụ minh họa API pool thường gặp của Jedis; constructor/config có thể thay đổi giữa major versions, cần đối chiếu dependency thật:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import redis.clients.jedis.JedisPoolConfig;
import java.time.Duration;

JedisPoolConfig config = new JedisPoolConfig();
config.setMaxTotal(40);
config.setMaxIdle(12);
config.setMinIdle(4);
config.setBlockWhenExhausted(true);
config.setMaxWait(Duration.ofMillis(80));

try (JedisPool pool = new JedisPool(
        config, "redis.example.internal", 6379, 500)) {

    // Mỗi caller mượn một Jedis connection.
    try (Jedis jedis = pool.getResource()) {
        String value = jedis.get("product:t42:p17");
        handle(value);
    } // đóng Jedis resource để trả về pool theo contract.

} // Đóng pool khi service shutdown, không phải mỗi HTTP request.
```

**Cảnh báo quan trọng:** khối tạo/đóng `JedisPool` trong ví dụ chỉ minh họa vòng đời đầy đủ. **Trong service thật, pool phải là singleton/lifecycle-managed và được tái sử dụng**, không tạo một pool mới trong mỗi request. Bên trong mỗi request chỉ có đoạn `pool.getResource()` và try-with-resources.

Production cần thêm:

- TLS, ACL/secret từ cấu hình bảo mật, không hardcode.
- Client/network timeouts và retry policy theo phiên bản Jedis.
- Pool metrics và leak detection.
- Cluster/Sentinel-aware factory khi topology yêu cầu.
- Xử lý lỗi `JedisConnectionException`/pool acquisition đúng tầng thay vì chuyển mọi lỗi thành cache miss.

### Mã dịch vụ an toàn hơn về lifecycle

```java
public final class ProductRedisReader {
    private final JedisPool jedisPool;

    public ProductRedisReader(JedisPool jedisPool) {
        this.jedisPool = jedisPool; // bean singleton do ứng dụng quản lý
    }

    public String find(String redisKey) {
        try (Jedis jedis = jedisPool.getResource()) {
            return jedis.get(redisKey);
        }
    }
}
```

Không đưa object `Jedis` đã borrow vào một field singleton rồi dùng trực tiếp từ nhiều HTTP threads. Pool mới là đối tượng dùng chung; **connection đang mượn có owner rõ trong phạm vi gọi**.

## 9. Lettuce: một shared connection cho các lệnh regular

Ví dụ API Lettuce cơ bản với client được quản lý vòng đời:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

// Trong khởi tạo ứng dụng, không thực thi mỗi request.
RedisClient client =
    RedisClient.create("redis://redis.example.internal:6379");

StatefulRedisConnection<String, String> connection =
    client.connect();

// RedisCommands thông thường có thể dùng qua shared connection
// theo semantics client; service cần kiểm soát deadline và load budget.
RedisCommands<String, String> commands = connection.sync();

String value = commands.get("product:t42:p17");

// Trong shutdown hook / bean destroy, không ở cuối mỗi GET:
connection.close();
client.shutdown();
```

Code trên minh họa mô hình lifecycle. Không chứa TLS/password/timeout vì những cấu hình đó phải được đặt rõ theo môi trường và sẽ được minh họa ở phần sau.

### Vì sao shared connection không đồng nghĩa không có contention?

- Mỗi command vẫn tạo pending work và cần Redis xử lý.
- Một Redis node có thể nghẽn CPU/network dù application chỉ mở vài socket.
- Response lớn hoặc lệnh nặng có thể ảnh hưởng các command khác.
- Async queue và memory buffer có thể tăng khi caller gửi nhanh hơn tốc độ server trả.
- Một lỗi connection có thể ảnh hưởng nhiều in-flight commands cùng lúc.

**Quan trọng:** số TCP connections thấp không có nghĩa số operation đồng thời thấp. Để chống overload với Lettuce, cần metrics/giới hạn **in-flight requests, pending queue, per-tenant demand** và retry, không chỉ một pool maxTotal.

## 10. Những thao tác nên có connection riêng

Có những command hoặc mode có semantics đặc biệt:

| Loại thao tác | Vì sao cần cân nhắc connection riêng? |
| --- | --- |
| Blocking Redis commands như `BLPOP`, `XREAD BLOCK` | Có thể giữ connection trong trạng thái chờ, không phù hợp mọi luồng regular GET/SET |
| Redis transaction `MULTI/EXEC` | Có state gắn với connection và chuỗi command cần được kiểm soát |
| Pub/Sub | Connection chuyển vào mode/subscription workflow, không dùng tùy tiện như GET/SET thông thường |
| Long-running scripts/commands | Có thể làm tăng latency Redis node, dù mở connection riêng không xóa server-side contention |
| Một số pipeline/stateful flow | Cần bảo đảm command ordering, response association và ownership |

**Kết luận:** dùng chung connection khi client/provider cho phép và thao tác không phụ thuộc session state; dành connection riêng/pooled khi semantics yêu cầu. Không dùng quy tắc “cứ có nhiều thread là pool tất cả”.

### Vì sao transaction là trường hợp đặc biệt?

Nếu hai thread cùng dùng một connection đang ở trạng thái `MULTI`, command của thread này có thể bị lẫn vào transaction hoặc sequence của thread kia nếu không quản lý isolation đúng.

Thao tác Redis có state cần **exclusive ownership** đúng thời điểm; đồng thời nhớ Redis transaction không biến DB transaction thành một distributed transaction nguyên tử.

## 11. Năm loại timeout phải đặt đúng tên

Một yêu cầu đọc cache có thể gặp nhiều mốc chờ khác nhau:

| Timeout / deadline | Bắt đầu đo khi nào? | Ngăn điều gì? |
| --- | --- | --- |
| **DNS/connect timeout** | Khi cần kết nối mới tới Redis node | Không chờ vô hạn để establish TCP |
| **TLS/handshake timeout** | Khi thương lượng giao thức/bảo mật | Handshake treo hoặc không hoàn tất |
| **Pool acquire timeout** | Khi caller muốn borrow một connection | Chờ pool đã cạn quá lâu |
| **Command/response timeout** | Sau khi command được gửi hoặc bắt đầu chờ kết quả theo driver | Redis/network/queue kéo dài |
| **End-to-end request deadline** | Từ khi API nhận request hoặc request có deadline | Các bước cộng dồn vượt SLA của caller |

Ngoài ra có:

- Timeout của **DB fallback** hoặc một downstream API khác.
- Timeout của **background refresh** tách khỏi deadline của caller.
- Timeout của **circuit breaker/ratelimit queue**.
- Idle timeout do **Redis server** hoặc network/load balancer thực hiện.
- Timeout của transaction/blocking command với semantics riêng.

**Một con số `redis.timeout=2s` không diễn giải được tất cả mốc này.** Mỗi library có property và phạm vi áp dụng riêng; cần kiểm tra đúng version.

## 12. Connect timeout chỉ phát huy khi thực sự connect

Một connection đang tái sử dụng không cần TCP handshake cho mỗi GET. Vì vậy:

- **Connect timeout** chủ yếu có tác dụng khi tạo mới/reconnect connection.
- **Command timeout** tác động tới chờ kết quả command sau khi đã có connection theo semantics client.
- **Pool acquire timeout** xảy ra trước khi caller được dùng connection borrowed.
- **Request deadline** bao trùm tổng thời gian.

Một Redis command chậm **không tự là connect timeout**, và một pool exhausted **không đồng nghĩa server không phản hồi GET**.

### Ví dụ cấu hình sai

```text
API deadline: 300 ms
Pool acquire maxWait: 500 ms
Redis command timeout: 2.000 ms
DB fallback timeout: 1.000 ms
```

Ngay cả trước fallback, ứng dụng có thể tiếp tục chờ nhiều lần thời gian mà caller đã bỏ cuộc. Khi tải cao, những task quá hạn tiếp tục giữ thread/connection, tạo self-amplifying queue.

**Thiết kế đúng:** phân bổ ngân sách từ tổng deadline, không chọn timeout từng tầng độc lập rồi cộng lại vượt SLO.

## 13. Xây dựng deadline budget cho một request

Giả sử một HTTP API đặt **hard deadline 400 ms** để trả dữ liệu hợp lệ hoặc lỗi có chủ đích.

Ví dụ ngân sách định hướng:

| Công đoạn | Ngân sách tối đa nếu cần đi qua | Ghi chú |
| --- | ---: | --- |
| Parse/auth/key/freshness check | 20 ms | Bao gồm kiểm tra scope |
| Pool acquire | 30 ms | Có thể không dùng với shared Lettuce |
| Redis command | 100 ms | Bao gồm chờ command/response theo client |
| DB fallback | 180 ms | Chỉ nếu nguồn còn ngân sách và được phép |
| Serialize response + margin | 70 ms | Headroom cho queue và network cuối |

Tổng ví dụ:

\[
20 + 30 + 100 + 180 + 70 = 400\ \mathrm{ms}
\]

**Không đọc bảng như năm timeout cấu hình độc lập.** Đây là tối đa cho *một tuyến xử lý giả định*; mỗi bước cần lấy **thời gian còn lại của deadline chung**. Nếu Redis đã tốn 120 ms hoặc source không có capacity, ứng dụng không thể tiếp tục cấp 180 ms rồi hy vọng response dưới 400 ms.

Một cách kiểm soát:

```text
deadline = requestStart + 400ms

before borrow:
  if remaining <= guard: fail/fallback

before redis:
  redisBudget = min(redisTimeoutPolicy, remaining - responseMargin)

after redis timeout:
  if remaining < fallbackRequiredBudget: fail fast

before DB fallback:
  acquire source permit
  query with deadline inherited from remaining
```

Với service sử dụng nhiều thư viện, phải bảo đảm timeout ở tầng client thực sự được truyền xuống network/DB. Chỉ timeout Future ở HTTP controller có thể **không hủy** tác vụ blocking đang chạy bên dưới.

## 14. Công thức ước lượng số lệnh đang bay

Little’s Law cho một hệ thống ổn định:

\[
L \approx \lambda W
\]

Trong đó:

- `L`: trung bình số command/request đang xử lý hoặc chờ trong ranh giới đo.
- `λ`: throughput command đi qua ranh giới đó mỗi giây.
- `W`: tổng thời gian command ở trong ranh giới đó.

Giả sử 8.000 Redis operations/s, thời gian ở trong client/server/network trung bình 12 ms:

\[
L \approx 8.000\times0{,}012=96
\]

Trung bình có khoảng **96 operations in-flight** theo giả định đo.

**Không kết luận cần 96 TCP connections.** Với multiplexing, nhiều operation có thể cùng đi trên một native connection. Với Jedis synchronous pool, connection borrowed bị giữ trong thời gian command nên concurrency borrowed gần với số operation đồng thời, cộng thời gian caller giữ connection khác.

### Khi latency tăng

Nếu vì Redis/network chậm, thời gian tăng từ 12 ms lên 90 ms nhưng throughput vẫn 8.000/s trong một khoảng:

\[
L \approx 8.000\times0{,}09=720
\]

Có thể có khoảng 720 công việc đang bay hoặc chờ. Nếu app không có backpressure, pending operations tăng nhanh, làm heap/queue/p99 xấu đi.

**Giả định của công thức:** ổn định trong cửa sổ đo, throughput và latency cùng ranh giới. Ở burst hoặc overload, không dùng trung bình này làm giới hạn peak tuyệt đối.

## 15. Tính kích thước pool không dựa duy nhất vào số HTTP threads

Giả sử một instance dùng Jedis:

- Đỉnh 1.500 Redis GET/s.
- Borrow duration p95: 15 ms.
- Mỗi request có thể thực hiện hơn một GET, nhưng lượt gọi đã được quy đổi thành Redis GET/s.
- Pool chỉ phục vụ regular GET, không có job giữ connection dài.
- Có 10 instance cùng đi vào một Redis shard.

Trung bình connection đang borrowed theo giả định:

\[
1.500 \times 0{,}015 = 22{,}5
\]

Đây là tính từ **p95 borrow duration**, nên không phải ước lượng toán học chính xác của mean concurrency; chỉ là phép nhẩm để thấy quy mô. Cần dùng **mean borrow duration** cho Little’s Law và đo peak active/queue thực khi chọn maxTotal.

Có thể khởi đầu bằng một giới hạn vừa phải, ví dụ 32–48 per instance, rồi benchmark. Nhưng:

\[
10 \times 48=480
\]

Chưa tính client khác, cluster per-node connection và replica. Mở pool nhiều hơn không bảo đảm giảm Redis queue latency; có thể chỉ cho phép nhiều work hơn dồn vào server.

### Phương pháp sizing có kiểm chứng

1. Đo peak command rate **mỗi node và mỗi instance**.
2. Đo borrow duration mean/p95/p99 và active connection count.
3. Ước lượng concurrency trung bình, đo peak dưới burst.
4. Chọn maxTotal có headroom vừa đủ; đặt maxWait theo request deadline.
5. Giới hạn in-flight Redis requests/source fallback độc lập.
6. Chạy load test; theo dõi pool wait, Redis p99, connected clients, app threads/GC.
7. Tăng/giảm bằng số đo, không lấy một hệ số cố định cho mọi triển khai.

## 16. Pool acquire timeout và overload shedding

Một pool có thể được cấu hình:

```text
maxTotal = 32
maxWait = 40ms
blockWhenExhausted = true
```

Khi 32 connection đang borrowed:

- Caller mới có thể chờ tối đa 40 ms để mượn tài nguyên.
- Nếu hết thời gian, báo **pool acquisition failure** thay vì mặc định coi Redis key không tồn tại.
- Đường xử lý có thể trả lỗi nhanh, dùng L1 còn hợp lệ hoặc fallback có hạn, tùy nghiệp vụ.
- Không retry borrow vô hạn, vì sẽ biến một hàng đợi ngắn thành hàng đợi dài.

### Phân biệt overload với lỗi mạng

| Dấu hiệu | Nguyên nhân có thể | Hành động điều tra |
| --- | --- | --- |
| Pool wait tăng, Redis command latency bình thường | Pool quá nhỏ, leak, caller giữ connection lâu | Active/idle/waiters, borrow duration, leak |
| Pool wait tăng cùng Redis p99 | Redis/network chậm làm connection bị giữ lâu | Command/queue/network và server CPU |
| Connect timeout tăng | DNS/firewall/TLS/new connection/reconnect | Connectivity, handshake, topology |
| Redis GET timeout nhưng pool không chờ | Server/network/large response/queue | Command latency, packet loss, bandwidth |
| 503 tăng khi Redis outage | Circuit breaker/load shedding hoạt động | Kiểm tra source DB có được bảo vệ không |
| DB QPS tăng khi Redis timeout | Ứng dụng bypass cache | Global fallback budget và stale policy |

**Pool exhaustion là tín hiệu cần quan sát, không phải lý do tự động nhân đôi pool.** Việc tăng pool khi Redis đã nghẽn thường kéo thêm request tới nút đang quá tải.

## 17. Lettuce: cấu hình connect và command timeout

Ví dụ Java minh họa cho standalone Redis sử dụng Lettuce:

```java
import io.lettuce.core.ClientOptions;
import io.lettuce.core.RedisClient;
import io.lettuce.core.SocketOptions;
import io.lettuce.core.api.StatefulRedisConnection;
import java.time.Duration;

RedisClient client =
    RedisClient.create("redis://redis.example.internal:6379");

// Giới hạn thời gian thiết lập TCP connection mới.
SocketOptions socketOptions = SocketOptions.builder()
    .connectTimeout(Duration.ofSeconds(1))
    .build();

client.setOptions(ClientOptions.builder()
    .socketOptions(socketOptions)
    .build());

// Default command timeout cho các API phù hợp với client.
client.setDefaultTimeout(Duration.ofMillis(250));

// Khởi tạo kết nối một lần theo lifecycle của ứng dụng.
StatefulRedisConnection<String, String> connection = client.connect();

try {
    String value = connection.sync().get("product:t42:p17");
    handle(value);
} finally {
    // Chỉ thực hiện khi bean/service shutdown.
    connection.close();
    client.shutdown();
}
```

**Lưu ý:** các API/options trên cần đối chiếu theo phiên bản Lettuce được pin. Production có thể cấu hình `TimeoutOptions`, TLS/ACL, reconnect, adaptive topology refresh và per-command deadline theo framework thay vì dùng code khởi tạo trực tiếp.

### Command timeout không bảo đảm undo thao tác

Nếu Redis đã nhận `SET` nhưng response về chậm quá 250 ms, caller có thể thấy timeout **dù Redis đã ghi thành công**. Không tự suy từ timeout rằng command chưa thực thi.

Đặc biệt, với `INCR`, list push hoặc update có side effect, retry một lệnh đã chạy có thể làm thay đổi trạng thái lần thứ hai.

## 18. Spring Boot: ví dụ cấu hình Redis và Lettuce pool

Với các phiên bản Spring Boot dùng namespace `spring.data.redis`, có thể thấy cấu hình kiểu:

```yaml
spring:
  data:
    redis:
      host: redis.example.internal
      port: 6379
      client-type: lettuce
      connect-timeout: 1s
      timeout: 250ms
      lettuce:
        pool:
          enabled: true
          max-active: 32
          max-idle: 12
          min-idle: 2
          max-wait: 40ms
```

Đây là **ví dụ cấu hình cần xác minh bằng metadata của đúng Spring Boot version**, không phải cấu hình bắt buộc cho mọi project.

Các lưu ý:

1. Một số release Spring Boot dùng namespace `spring.redis`, release khác dùng `spring.data.redis`. Không copy property mà không kiểm tra version.
2. Pool Lettuce có thể cần dependency pool tương ứng và có phạm vi áp dụng khác nhau tùy cấu hình/provider.
3. Nếu Spring Data Redis dùng shared native connection cho regular commands, cấu hình pool **không nhất thiết biến mỗi GET thành một lần borrow từ pool**.
4. `connect-timeout` và `timeout` là hai thứ khác nhau; xác minh mapping vào client thực.
5. Trong Redis Cluster, cấu hình seed nodes, topology refresh, timeouts, TLS và auth khác với standalone host/port.
6. Các secret phải lấy từ secret manager/env/config phù hợp, không đưa password vào source code hoặc log.
7. Mỗi Spring application context/replica có thể có connection factory riêng; nhân giới hạn theo số instance.

### Đừng xem pool là feature “miễn phí”

Bật pool cho Lettuce chỉ vì bài benchmark dùng Jedis có thể không mang lại lợi ích nào cho regular GET/SET, thậm chí tăng tài nguyên. Đo active/waiting borrowers và physical connections mới xác định được đường dùng pool thật.

## 19. Spring Data Redis: shared native connection cần hiểu đúng

Trong nhiều cấu hình Spring Data Redis với Lettuce, `LettuceConnectionFactory` có thể chia sẻ native connection cho các lệnh không blocking, trong khi dùng kết nối khác cho blocking/transactional operations.

Điều đó giải thích vì sao:

- 200 HTTP threads dùng `RedisTemplate` không nhất thiết mở 200 TCP sockets.
- `RedisTemplate` có thể an toàn để share ở mức service khi được cấu hình đúng, nhưng không nên giữ một low-level stateful `RedisConnection` sử dụng sai lifecycle.
- Một phần operation có thể dùng pool và phần khác dùng shared connection.
- Việc đếm tổng Redis clients không luôn phản ánh trực tiếp max-active của pool.
- Cần kiểm tra implementation `LettuceConnectionFactory`, provider flags và instrumentation trên version thực.

Một số cấu hình cho phép tắt chia sẻ native connection; điều này thay đổi nhu cầu pool. Không khuyến nghị thay một property “cho chắc” nếu chưa đo được vấn đề.

### Bean singleton phù hợp

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;
import java.time.Duration;

@Service
public class RedisProductCache {
    private final StringRedisTemplate redis;

    public RedisProductCache(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public String find(String key) {
        return redis.opsForValue().get(key);
    }

    public void put(String key, String payload) {
        redis.opsForValue().set(key, payload, Duration.ofMinutes(5));
    }
}
```

`StringRedisTemplate` có thể được inject và tái sử dụng; thao tác GET/SET do connection factory điều phối. **Đây chưa phải kiến trúc production đầy đủ**: cần key scope, serializer, versioned envelope, timeout/circuit breaker và invalidation phù hợp.

**Không gọi `new RedisClient()`/`new JedisPool()` mỗi lần xử lý request** khi Spring đã có factory/bean chung quản lý vòng đời.

## 20. Timeout Redis server khác timeout ở client

Redis có thể có các cấu hình liên quan client lifecycle, ví dụ:

- `maxclients`: giới hạn số client connections được server chấp nhận theo cấu hình/tài nguyên.
- `timeout` của Redis server: idle client timeout theo semantics server, **không** phải giới hạn mỗi `GET` mất tối đa bao lâu.
- `tcp-keepalive`: cơ chế kiểm tra kết nối còn sống trên TCP theo cấu hình.
- Giới hạn network/file descriptors và resource/container.
- Client output buffer limits cho một số loại clients theo nhóm.

Đừng nhầm:

```text
Spring app: redis command timeout = 250ms
Redis server: timeout = 0 / idle policy
Redis server: maxclients = ...
```

**Server idle timeout không thể thay client deadline.** Ngay cả nếu Redis không tự đóng connection idle, ứng dụng vẫn cần giới hạn thời gian chờ response và cơ chế reconnect khi network hỏng.

### TLS và heartbeat

TLS có thêm handshake CPU/latency khi tạo kết nối, thường làm tái sử dụng càng có ích. Keepalive và heartbeat giúp phát hiện connection chết trong một số điều kiện nhưng **không bảo đảm phát hiện tức thì** mọi partial network failure. Command timeout, retry budget và health check vẫn cần thiết.

## 21. Redis Cluster: một pool không nhất thiết tương ứng một node

Redis Cluster chia keyspace thành 16.384 hash slot và nhiều primary. Một cluster-aware client theo dõi slot map và có thể duy trì kết nối tới **nhiều Redis nodes**.

Khi đọc:

```text
GET product:t42:p17
      |
cluster-aware client -> owner(slot(key))
                            |
                            +--> Redis primary A/B/C
```

Nếu topology thay đổi:

- `MOVED` cho biết owner khác; driver có thể cập nhật slot map.
- `ASK` liên quan trạng thái migration tạm thời và cần protocol tương ứng.
- Các node có thể thay đổi sau failover/reshard.
- Client có thể tạo thêm connection cho node mới và đóng connection cũ.
- Một lệnh có thể phải retry/redirect nên latency vượt một RTT.

**Đừng chia Redis Cluster clients theo `hash(key)%nodeCount` trong business code** rồi tự chèn connection pool nếu driver đã hỗ trợ slot routing.

### Cấu hình pool và số node

Giả sử cluster có 6 primary/replica nodes và ứng dụng có 20 API replicas. Số physical connections phụ thuộc driver, topology refresh, read routing, dedicated connections và pool per node. Không thể lấy “max-active=32” nhân 20 rồi khẳng định toàn cluster chắc chắn chỉ có 640 sockets nếu có nhiều underlying pools/nodes.

Hãy đo `connected_clients` theo từng Redis node và client-side connection metrics thay vì phỏng đoán từ một property.

## 22. Sentinel/failover: reconnect storm và recovery

Khi Redis primary lỗi:

1. Client đang kết nối có thể gặp I/O error hoặc timeout.
2. Sentinel/Cluster chuyển topology hoặc bầu primary mới theo cơ chế triển khai.
3. Client khám phá endpoint/slot owner mới.
4. Nhiều application instances cố reconnect gần nhau.
5. Connection pool và background refresh có thể đồng loạt tạo traffic.
6. Cache miss/fallback có thể dồn tải sang DB.

```mermaid
sequenceDiagram
    participant API as 20 API replicas
    participant Redis as Redis primary
    participant Coord as Sentinel/Cluster
    participant DB as Database
    Redis--xAPI: Kết nối lỗi/timeout
    Coord->>Coord: Phát hiện và chuyển vai
    API->>Coord: Discover topology mới
    Coord-->>API: Primary/slot map mới
    API->>Redis: Reconnect và tiếp tục GET
    Note over API,DB: Fallback phải bị giới hạn, không nạp DB toàn tải
```

### Biện pháp cần chuẩn bị

- Cluster/Sentinel-aware client thật sự, không chỉ một IP cố định.
- Connect/command timeouts rõ ràng.
- Reconnect backoff + jitter phù hợp library.
- Giới hạn số retry/redirect để tránh retry storm.
- Bounded pool/executor/command queue.
- Circuit breaker và global DB fallback budget.
- Graceful degradation cho nhóm dữ liệu được phép.
- Metrics về reconnect, topology refresh, command error và DB QPS.

**Redis failover không làm DB transaction và cache transaction trở thành nguyên tử.** Redis replication có thể bất đồng bộ; nguồn nghiệp vụ vẫn là nơi cần bảo vệ consistency.

## 23. Timeout và trạng thái “không biết đã ghi hay chưa”

Một ví dụ quan trọng:

```text
Client ---- SET K v12 ----> Redis
Client <--- (response bị mất / tới quá muộn)
Client báo TIMEOUT
Redis có thể đã lưu K=v12
```

Hai điều đúng đồng thời:

- Caller **không có bằng chứng** thao tác thành công.
- Redis có thể **đã thực thi** command.

### Đường GET

Timeout GET thường có thể retry trong giới hạn nếu key read an toàn, nhưng retry làm tăng tải Redis. Với read-after-write, cần mang minimum revision để không nhận giá trị cũ từ đường fallback.

### Đường SET cache value

Một PUT của **immutable versioned snapshot** có thể được retry theo chính sách idempotent/version-aware nếu không làm ghi lùi. Nhưng `SET K oldPayload` retry sau khi writer mới ghi K có thể gây lỗi consistency.

### Đường INCR/LPUSH hoặc side effect

Retry mù một lệnh đã thực thi có thể tăng counter hoặc thêm item **hai lần**. Dùng operation ID/idempotency key hoặc giao thức có kiểm soát nếu hệ thống thực sự dùng Redis cho các thao tác đó.

### Redis command timeout không tự rollback

Không coi mọi timeout là “operation failed with no effect”, đặc biệt đối với write. Nếu cache update không chắc, có thể invalidate có điều kiện/reconcile theo source revision thay vì cố overwrite bằng dữ liệu chưa biết mới hay cũ.

## 24. Retry: đặt ngân sách, không nhân traffic

Một retry policy không đúng có thể biến Redis chậm tạm thời thành sự cố diện rộng.

Ví dụ:

- 10.000 requests/s.
- Mỗi request khi timeout retry thêm hai lần.
- Tất cả timeout xảy ra trong một cửa sổ ngắn.

Tải lệnh cố gắng gửi có thể tăng tới:

\[
10.000 \times (1+2)=30.000\ \mathrm{attempts/s}
\]

Chưa tính reconnect, refresh job hoặc DB fallback. Khi server đang nghẽn, lượng tải thêm này có thể kéo dài sự cố.

### Quy tắc retry hữu ích

1. Chỉ retry lỗi được phân loại là có thể phục hồi.
2. Giới hạn số lần và tổng deadline, không chỉ timeout mỗi attempt.
3. Dùng exponential backoff có jitter khi phù hợp; không sleep trong shared I/O event loop.
4. Có **global retry budget**, tránh mọi caller đồng thời retry.
5. Không retry non-idempotent writes khi outcome unknown mà thiếu idempotency.
6. Phân biệt cache GET failure và DB source failure.
7. Khi circuit breaker mở, không tiếp tục thử đều từ mọi thread.
8. Đo retry attempt rate, số request cuối cùng thành công và load amplification.

**Không cấp 3 × 200 ms timeout cho một request chỉ có 300 ms deadline.** Những retry tiếp tục sau khi caller đã bỏ đi thường chỉ làm tăng queue.

## 25. Circuit breaker, bulkhead và fallback không được sai nghiệp vụ

Trong DATA_CACHING, Redis chủ yếu giúp tăng hiệu năng. Khi Redis không phục vụ được, ứng dụng có vài lựa chọn:

| Loại dữ liệu | Khi Redis timeout | Điều kiện |
| --- | --- | --- |
| Danh mục hiển thị | Dùng Caffeine L1 còn hợp lệ, hoặc fallback có giới hạn | Không vượt tuổi stale cho phép |
| Gợi ý sản phẩm | Trả gợi ý mặc định hoặc tạm thiếu gợi ý | Không tạo kết quả giả như giá/thanh toán |
| Giá khi chốt đơn | Đọc nguồn giao dịch có thẩm quyền hoặc từ chối | Không dùng giá cache cũ làm quyết định cuối |
| Phân quyền truy cập | Fail closed hoặc kiểm tra nguồn đáng tin | Không cho phép vì “cache unreachable” |
| Cấu hình ít thay đổi | Có thể dùng snapshot được xác nhận còn hợp lệ | Có generation/min revision nếu cần |

### Bulkhead cho DB fallback

Giả sử Redis trước đó có hit rate 95% trên 20.000 RPS. Bình thường DB xử lý khoảng:

\[
20.000\times0{,}05=1.000\ \mathrm{reads/s}
\]

Nếu Redis outage và app cho mọi request đi DB, nhu cầu có thể tiến gần 20.000/s — gấp 20 lần baseline. Connection pool Redis hay lệnh retry không bảo vệ được DB trước lựa chọn fallback đó.

Cần giới hạn source fallback, load shedding, response có lỗi rõ và stale chỉ cho nhóm được phép; kết hợp Caffeine L1 để giảm ảnh hưởng nếu dữ liệu local vẫn hợp lệ.

## 26. Không block Netty event-loop bằng công việc nặng

Lettuce sử dụng cơ chế I/O dựa trên Netty. Nếu ứng dụng nhận callback trên event-loop rồi làm các thao tác blocking hoặc CPU rất nặng:

- Response của các command khác có thể bị xử lý chậm.
- Command timeout tăng dù Redis server đang khỏe.
- Pending queue và heap buffer tăng.
- p95/p99 có thể xấu đi theo nhiều endpoint cùng lúc.

### Anti-pattern khái niệm

```java
redisAsync.get(key).thenApply(value -> {
    // Không nên block JDBC / Thread.sleep / parsing CPU nặng
    // trên execution context mà không biết nó chạy ở đâu.
    return repository.loadExpensiveDetail(value);
});
```

Completion stage không tự bảo đảm đoạn lambda chạy trên thread pool dành cho blocking work. Với logic blocking, dùng executor chuyên biệt có giới hạn hoặc API non-blocking thật sự:

```java
redisAsync.get(key).thenApplyAsync(
    value -> repository.loadExpensiveDetail(value),
    boundedBlockingExecutor
);
```

Đây là ví dụ ý tưởng; `redisAsync`/`boundedBlockingExecutor` là dependency ứng dụng. Async wrapper chuyển công việc blocking sang executor, không làm DB tự non-blocking.

**Không sử dụng `join()` trong chính pool mà Future con cần để chạy**, vì có thể tạo starvation deadlock khi pool đầy.

## 27. Pool leak và long-held connection

Một pool có `maxTotal=40` ban đầu đủ, nhưng sau vài giờ API bắt đầu timeout acquire. Nguyên nhân có thể là **connection leak**.

Ví dụ sai:

```java
Jedis jedis = pool.getResource();
String value = jedis.get(key);
if (value == null) {
    return null; // quên close / return connection
}
jedis.close();
return value;
```

Nếu một nhánh return/exception quên trả connection, active borrowed count tăng dần cho tới khi hết pool.

Cách đúng:

```java
try (Jedis jedis = pool.getResource()) {
    return jedis.get(key);
}
```

### Điều tra leak

- Đo active/idle/waiting pool metrics.
- Theo dõi borrow duration p95/p99 và thời điểm tạo connection.
- Tìm đường giữ connection rồi gọi DB/RPC ngoài Redis.
- Kiểm tra exception path, cancellation path và test long-running tasks.
- Dùng leak diagnostics của pool nếu có và bật với overhead phù hợp.
- Không tăng maxTotal để che leak; điều đó chỉ kéo dài thời gian trước khi sụp.

Đối với shared Lettuce, vấn đề tương tự có thể là **pending command/Future leak** chứ không phải borrowed connection leak: mỗi connection vẫn còn nhưng queue và retained references tăng.

## 28. Redis server metrics để đối chiếu client

Một số lệnh vận hành hữu ích:

```redis
INFO clients
INFO stats
INFO commandstats
INFO memory
CLIENT LIST
SLOWLOG GET 10
LATENCY LATEST
```

Không nên chạy mọi lệnh với tần suất cao hoặc in ra dữ liệu nhạy cảm trên production; đặc biệt `CLIENT LIST` có thể chứa địa chỉ/metadata client và gây overhead khi có rất nhiều connections.

| Metric/dữ liệu | Diễn giải |
| --- | --- |
| `connected_clients` | Số client đang kết nối tới node Redis; gồm nhiều loại client |
| `blocked_clients` | Số client bị block bởi một số blocking commands; không phải mọi pending app request |
| `rejected_connections` | Kết nối bị từ chối; kiểm tra maxclients/file descriptors/resources |
| Commandstats theo command | Thống kê số lần gọi và CPU ở cấp Redis command; không tự tính network round-trip |
| `instantaneous_ops_per_sec` | Mức operations ước lượng thời điểm, không thay peak histogram |
| Used memory/RSS | Áp lực capacity/allocator, buffer và dataset |
| SLOWLOG | Thời gian **server thực thi lệnh**, không gồm toàn bộ network, pool wait, deserialize |
| LATENCY metrics | Giúp tìm một số loại stall/latency server-side |
| Client-side connect/reconnect count | Phân biệt reconnect storm với Redis server chậm |
| Client pool active/idle/waiting | Tìm pool exhaustion, leak hoặc pool không dùng |
| Command queue/in-flight | Biết multiplexed connection có bị backlog không |
| API p95/p99 và DB QPS | Đánh giá ảnh hưởng end-to-end và fallback |

**Không nhìn một `SLOWLOG` trống rồi kết luận Redis client timeout là “ảo”.** Command có thể mất thời gian ở pool, network, queue, TLS, DNS hoặc app event-loop, những chặng không được SLOWLOG phản ánh.

## 29. Observability: cần đo ở cả client và server

Một bộ metric thực dụng cho Spring Boot và Redis:

| Metric ứng dụng | Câu hỏi vận hành |
| --- | --- |
| `redis_connect_attempts_total` | Có reconnect storm không? |
| `redis_connect_failures_total` | Connect/TLS/auth lỗi bao nhiêu? |
| `redis_pool_active / idle / waiting` | Pool có thực đang được dùng và cạn không? |
| `redis_pool_acquire_seconds` | Mất bao lâu để borrow? |
| `redis_commands_inflight` | Có bao nhiêu operation đang bay qua Lettuce? |
| `redis_command_latency_seconds` | p50/p95/p99 theo command/cache group |
| `redis_command_timeouts_total` | Timeout theo loại GET/SET, cluster node |
| `redis_redirects_total` | MOVED/ASK có tăng sau reshard/failover không? |
| `redis_retry_attempts_total` | Retry có nhân tải không? |
| `redis_bulkhead_rejected_total` | Bao nhiêu request bị shed trước Redis? |
| `cache_l1_hits / l2_hits / misses` | Bao nhiêu request thật sự tới Redis? |
| `cache_stale_served_total` | Fallback có trả bản cũ không? |
| `db_fallback_attempts_total` | Khi Redis lỗi, DB có bị chuyển tải đột ngột? |
| `db_pool_active / query_latency` | DB còn sức chịu tải không? |
| `api_latency_p95_p99 / error_rate` | Kết quả cuối cho người dùng |

Đừng gắn raw Redis key, user ID, thông tin tenant cá nhân hoặc payload vào label metrics — cardinality có thể rất lớn và làm lộ dữ liệu. Dùng nhóm cache, command type, endpoint class và failure category.

### Gắn trace span theo tầng

Một trace có thể bao gồm:

```text
HTTP GET /products/17               145 ms
  cache L1 lookup                      0.2 ms
  redis pool wait                      8 ms
  redis GET                            95 ms
  source fallback (not attempted)
  response mapping                    12 ms
```

Khi có số liệu như vậy, có thể ưu tiên giảm pool contention hoặc Redis command latency, thay vì đổi TTL/serializer vô căn cứ.

## 30. Chi phí network, pool và TLS trên nhiều replica

Một thiết kế “mỗi thread một connection” có thể tốn:

- Socket/file descriptors trên Redis và ứng dụng.
- TLS handshake và session state.
- Kernel buffers, Netty/client buffers, Redis per-client memory.
- Background heartbeat/health checks.
- Reconnect traffic khi deploy hàng loạt hoặc Redis failover.

Giả sử 20 API replicas × 100 TCP sockets/replica = **2.000 connections** trước khi tính monitoring và các ứng dụng khác. Nếu mỗi node Redis giới hạn kết nối hoặc CPU còn thấp, mở 2.000 sockets không có nghĩa thông lượng Redis tốt hơn 200 sockets.

Cũng cần phân biệt:

- **Physical socket count**.
- **Active borrowed pool connections**.
- **In-flight Redis commands**.
- **Source DB connections khi fallback**.

Bốn con số này không bằng nhau. Tối ưu một con số có thể chuyển nút thắt sang con số khác.

## 31. Bài thực hành: sizing kết nối và deadline

Giả sử một dịch vụ gồm:

- 12 replica Spring Boot.
- Caffeine L1 hit 80% request.
- Tổng API traffic đỉnh: 18.000 RPS.
- Redis L2 phục vụ các request L1 miss.
- Redis command response trung bình 10 ms, p99 80 ms.
- Một phương án Jedis pool cho phép 24 connection/replica.
- Request HTTP deadline 350 ms.
- Đường DB fallback khi Redis unavailable cần trung bình 120 ms; DB chỉ chịu an toàn **2.000 fallback reads/s**.
- Redis có thể failover và làm command timeout tăng trong 20–60 giây.

### Câu hỏi

1. Có khoảng bao nhiêu request/s đi tới Redis L2 khi không có bypass khác?
2. Theo Little’s Law, bao nhiêu Redis operations trung bình đang bay trên toàn ứng dụng nếu 10 ms là mean cho cùng ranh giới đo?
3. Mười hai pool `maxTotal=24` có tổng tối đa bao nhiêu borrowed connections? Đây có phải số Redis operations in-flight tối đa trong kiến trúc dùng shared Lettuce không?
4. Với deadline 350 ms, vì sao đặt Redis command timeout 500 ms và pool acquire timeout 500 ms là sai?
5. Nếu Redis outage và toàn bộ traffic L1 miss chuyển thẳng DB, mức yêu cầu DB là bao nhiêu? Có vượt safe budget 2.000/s không?
6. Với Jedis, một method không dùng try-with-resources có thể gây triệu chứng gì sau hàng nghìn request?
7. Nếu command `SET K rev42` timeout, có thể khẳng định Redis chưa lưu rev42 không?
8. Nếu mỗi API replica đồng thời mở 50 connection khi Redis failover vừa hoàn tất, cluster có thể gặp loại burst nào?
9. Vì sao một shared Lettuce connection có thể phục vụ nhiều thread mà không cần mỗi HTTP worker mượn một socket?
10. Cần đo những metric nào để phân biệt pool exhaustion với Redis server-side latency?

### Gợi ý đối chiếu

**1. L2 demand:**

\[
Q_{\text{L2}}=18.000\times(1-0{,}80)=3.600/s
\]

**2. Trung bình in-flight:**

\[
L\approx3.600\times0{,}010=36\ \text{operations}
\]

Đây là mean nếu một request L2 miss/hit tương ứng một operation theo giả định; thực tế có thể thêm commands cho TTL, locks hoặc metrics.

**3. Tổng pool capacity:**

\[
12\times24=288\ \text{borrowed connections}
\]

Không đồng nhất 288 với in-flight commands của Lettuce multiplexing. Cũng không bảo đảm Redis có thể xử lý 288 operations đồng thời với SLO mong muốn.

**4. Deadline:** chỉ chờ một tầng đã có thể vượt 350 ms. Chọn budget pool wait/command/fallback trong deadline chung cùng response margin.

**5. DB fallback:** khoảng 3.600/s ở thời điểm ban đầu, lớn hơn safe budget 2.000/s **1,8 lần**. Cần source bulkhead, stale hợp lệ hoặc fail fast; khi L1 hết hạn hit rate có thể còn giảm nữa.

**6. Pool leak:** borrowed active tăng, idle giảm, waiters/timeout acquire tăng; cuối cùng hầu hết request lỗi dù Redis có thể đang khỏe.

**7. Timeout SET:** không. Redis có thể đã xử lý command và chỉ response bị mất/chậm. Retry cần version/idempotency phù hợp.

**8. Reconnect storm:** 12 × 50 = 600 connection attempts có thể tới gần nhau, gây TCP/TLS/auth overhead, server/client queue và command retries.

**9. Lettuce:** thư viện quản lý nhiều command đang bay trên một native connection cho regular operations; không có nghĩa mọi lệnh không có contention.

**10. Metrics:** pool active/idle/waiting/acquire latency, borrowed duration, connect/reconnect, Redis command latency và server CPU/ops/SLOWLOG/clients, API p99 và DB QPS.

## 32. Kiểm thử bắt buộc trước triển khai

| Kịch bản | Cách tạo ở test/staging | Kỳ vọng |
| --- | --- | --- |
| Kết nối healthy | Warm-up connections, GET/SET bình thường | p50/p95/p99 trong SLO |
| Pool hết capacity | Giữ đủ borrowed Jedis trong test có giới hạn | Caller mới fail/wait theo maxWait, không treo vô hạn |
| Leak | Cố tình không return trong test cô lập | Metric chỉ ra active tăng, test bắt lỗi |
| Redis không kết nối được | Chặn TCP endpoint | Connect timeout và circuit breaker đúng |
| Redis trả response chậm | Network fault injection/latency proxy | Command timeout, không vượt HTTP deadline |
| Redis timeout sau SET | Delay/drop response sau khi server nhận write | Không assume write chưa thực thi |
| Reconnect storm | Restart/failover Redis test cluster | Backoff, max connections, DB load budget |
| MOVED/ASK trong reshard | Thay slot owner ở cluster test | Driver update routing, retry có giới hạn |
| Jedis borrowed nhiều thread | Concurrent test có pool | Mỗi caller sở hữu resource, không share Jedis object |
| Lettuce shared async GET | Nhiều request cùng lúc | In-flight command được đo; queue bounded |
| Blocking command | Dùng connection dedicated trong test | Không cản regular GET/SET qua shared path |
| Executor bị bão hòa | Thêm các callback blocking | Không block event-loop, fail theo policy |
| TLS/auth failure | Credential sai hoặc cert không hợp lệ | Fail rõ, không log secret |
| Redis key miss | Redis trả nil thật | Đọc DB có hạn, phân biệt transport timeout |
| Redis lỗi + DB chậm | Disable Redis, tăng DB latency | Không bypass toàn tải; shed/fallback hợp lệ |
| L1 Caffeine gần hết TTL | Nhiều request L1 miss một lúc | Redis/DB không bị stampede không giới hạn |
| Multi-JVM load | 12 replicas theo traffic đỉnh | Tổng connection và DB fallback đúng ngân sách |
| Request cancel | Caller hết deadline khi command đang chạy | Không leak pool resource/Future/connections |
| Source update race | Redis SET timeout hoặc loader cũ hoàn tất muộn | Revision/generation không bị ghi lùi |

**Không thử failover gây mất khả dụng trên production chỉ để đo thời gian reconnect.** Dùng staging hoặc fault injection được kiểm soát, có giới hạn lưu lượng và cơ chế dừng.

## 33. Runbook khi Redis timeout tăng

Khi API p99 tăng và nhiều request báo Redis lỗi:

1. **Xác định loại timeout:** connect, pool acquire, command, caller deadline hay downstream DB.
2. **Kiểm tra quy mô:** xảy ra trên một pod, một Redis node/slot hay toàn cluster?
3. **Đo pool:** active/idle/waiters, borrow time, leak, số connection thực.
4. **Đo command:** p95/p99, in-flight/pending, large payload, pipelining, retry.
5. **Kiểm tra server:** `INFO clients/stats/commandstats`, CPU/memory, latency, network.
6. **Kiểm tra topology:** failover, Sentinel, MOVED/ASK, node address, TLS/auth, DNS.
7. **Kiểm tra app event-loop:** callback nặng, thread starvation, pool queue, GC pauses.
8. **Bảo vệ nguồn ngay:** giới hạn DB fallback, circuit breaker, load shedding.
9. **Giảm retry amplification:** hạ retry budget hoặc tạm vô hiệu retry gây hại theo runbook.
10. **Không tăng pool/timeout mù:** chỉ khi dữ liệu chứng minh pool thiếu và Redis còn capacity.
11. **Phục hồi dần:** reconnect và warm-up có jitter/backpressure; theo dõi p99 và DB QPS.
12. **Hậu kiểm:** xác định root cause; bổ sung test, dashboard và deadline propagation.

**Dấu hiệu hữu ích:** nếu server Redis có latency thấp nhưng app p99 cao, hãy tập trung vào pool wait, network, connection setup, decode hoặc executor. Nếu `SLOWLOG`/CPU server cũng tăng, cần điều tra command nặng, hotspot hoặc capacity.

## 34. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách làm phù hợp hơn |
| --- | --- | --- |
| Tạo connection hoặc pool cho mỗi GET | Handshake/TLS churn, socket overhead | Singleton lifecycle + reuse |
| Dùng cùng object Jedis từ nhiều thread | Vi phạm ownership/concurrency contract | Borrow từ pool, try-with-resources |
| Bắt buộc pool cho mọi Lettuce GET | Tăng tài nguyên có thể không cần | Hiểu shared native connection/multiplexing |
| Coi maxTotal pool là max in-flight Redis commands | Đánh giá sai áp lực thật | Đo queue/in-flight riêng |
| Tăng maxTotal khi Redis đã bão hòa | Đẩy thêm work tới server | Backpressure và root-cause analysis |
| Pool maxWait dài hơn HTTP deadline | Request hết hạn vẫn giữ thread chờ | Deadline propagation |
| Chỉ đặt connect timeout | GET đang kết nối sẵn vẫn có thể treo | Command/response timeout |
| Coi Redis server idle timeout là command timeout | Không bảo vệ request | Cấu hình timeout tại client |
| Retry mọi command sau timeout | Nhân tải, có thể lặp side effect | Retry budget + idempotency |
| Biến Redis timeout thành NOT_FOUND | Cache sai dữ liệu nghiệp vụ | Phân biệt MISS/ERROR/UNKNOWN |
| Chuyển mọi Redis error thành DB query | Database avalanche khi Redis outage | Bounded fallback, circuit breaker |
| Block JDBC trong Netty callback | Event-loop stall, p99 tăng | Executor blocking riêng có giới hạn |
| Giữ Jedis borrowed trong khi chờ DB | Pool exhausted dù Redis khỏe | Scope borrow thật ngắn |
| Pool minIdle quá lớn ở mọi replica | Reconnect storm/TLS overhead | Capacity và warm-up có điều tiết |
| Dùng client standalone cho Redis Cluster | MOVED/ASK không xử lý đúng | Cluster-aware driver |
| Chỉ nhìn SLOWLOG để suy timeout | Bỏ qua pool/network/queue | Metrics end-to-end |
| Không xử lý SET timeout unknown | Dễ overwrite stale hoặc retry sai | Revision-aware/idempotent publication |
| Log password/Redis payload khi lỗi | Rò rỉ thông tin | Sanitized log và secret management |

## 35. Checklist cấu hình kết nối Redis cho cache

- [ ] Đã biết Redis topology: standalone, Sentinel hay Cluster, gồm primary/replica nào.
- [ ] Đã chọn client/version phù hợp với synchronous/async/reactive workload.
- [ ] Lettuce shared connection và Jedis borrowed connection được dùng đúng ownership.
- [ ] Không tạo RedisClient/JedisPool/connection factory mỗi request.
- [ ] Chỉ bật pool khi API/connection state hoặc benchmark cho thấy có lợi.
- [ ] Có `maxTotal`/`maxWait` phù hợp với số replica, số pool và peak concurrency.
- [ ] Pool metrics active/idle/waiters/borrow duration đã được gắn.
- [ ] Đã đặt connect timeout, command timeout và HTTP deadline độc lập, có ngân sách chung.
- [ ] Đã xét TLS/auth/DNS/idle disconnect và reconnect lifecycle.
- [ ] Có backpressure cho in-flight commands, không chỉ giới hạn số socket.
- [ ] Retry chỉ cho lỗi phù hợp, có backoff/jitter và tổng retry budget.
- [ ] Timeout write được xử lý như outcome unknown nếu chưa xác nhận.
- [ ] Redis ERROR không bị chuyển thành cache MISS hoặc NOT_FOUND.
- [ ] Source DB fallback có global budget và circuit breaker/load shedding.
- [ ] L1 Caffeine hit/miss và Redis L2 hit/miss được đo theo đúng mẫu.
- [ ] Connection stateful/blocking/transaction/PubSub dùng connection phù hợp.
- [ ] Lettuce event-loop không chạy công việc blocking/CPU nặng vô hạn.
- [ ] Cluster client xử lý MOVED/ASK, failover và topology refresh.
- [ ] Không log raw Redis payload, password, key nhạy cảm hoặc user IDs trong metric.
- [ ] Có metric Redis command p95/p99, reconnect, queue, server client count, DB QPS.
- [ ] Đã test pool exhausted, connect timeout, command timeout, Redis failover và retries.
- [ ] Đã test deadline/cancellation, source update race và Redis SET timeout unknown.
- [ ] Có runbook phân loại timeout và bảo vệ nguồn trước khi tăng pool.

## Kết luận

**Kết nối Redis là tài nguyên và đường truyền, không phải chi tiết triển khai có thể bỏ qua khi thiết kế cache.** Pool giúp tái sử dụng connection trong những client/operation cần mượn tài nguyên độc lập; còn Lettuce thường có thể chia sẻ native connection cho regular commands và multiplex nhiều công việc. Vì thế không có một “kích thước pool chuẩn” áp dụng cho mọi ứng dụng.

Để giữ DATA_CACHING nhanh, đúng và có khả năng phục hồi, hãy **phân biệt connect/pool-acquire/command timeout với deadline của toàn request; đo cả số connection lẫn in-flight commands; giới hạn retry và source fallback; xử lý timeout write như trạng thái chưa chắc chắn; và kiểm chứng bằng load test cùng fault injection**. Khi kết hợp đúng với Caffeine L1, Redis L2, Spring Cache và revision/invalidation, hệ thống có thể giảm độ trễ và tải nguồn mà vẫn kiểm soát tính đúng đắn, độ mới và chi phí vận hành.
