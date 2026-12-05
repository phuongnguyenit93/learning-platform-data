# Xác định hành vi ứng dụng khi cụm cache thay đổi cấu trúc

Một cụm Redis đang vận hành ổn định có thể thay đổi topology bất cứ lúc nào: thêm node để mở rộng dung lượng, chuyển hash slot sang node khác, thay primary sau sự cố, khởi động lại node khi bảo trì hoặc nâng cấp cấu hình mạng. Đối với ứng dụng đang dùng cache, các thay đổi đó không chỉ là việc của người quản trị hạ tầng. Một request có thể đang đi tới địa chỉ cũ, một key có thể chuyển quyền sở hữu sang shard khác, kết nối đang mở có thể bị đóng, và hàng nghìn cache miss có thể bất ngờ dồn về PostgreSQL.

**Bài toán là xác định trước hành vi ứng dụng khi cấu trúc cụm cache thay đổi**, thay vì chỉ trông chờ client library tự xử lý hoặc mặc định mọi lỗi Redis đều là cache miss. Ứng dụng cần biết khi nào **theo redirect**, khi nào **refresh topology**, khi nào **retry có giới hạn**, lúc nào **bỏ qua cache để đọc nguồn**, khi nào **trả lỗi thay vì dữ liệu không đáng tin**, và cách bảo vệ độ mới/nhất quán trong thời gian chuyển đổi.

Bài thuộc chương **Cache phân tán** của module **DATA_CACHING**. Mục tiêu của module là thiết kế cache để giảm độ trễ và tải nguồn, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán với **Redis, Caffeine và Spring Cache**, rồi đo hiệu quả vận hành. Ở đây chúng ta tập trung vào **topology changes** trong cache phân tán và hành vi của đường đọc/ghi dưới tải thật.

## 1. “Cụm cache thay đổi cấu trúc” có thể mang nhiều nghĩa

Không phải mọi thay đổi topology đều giống nhau:

| Tình huống | Điều thực sự thay đổi | Ứng dụng cần phản ứng |
| --- | --- | --- |
| **Scale-out** | Thêm node Redis, phân lại hash slot | Cập nhật sơ đồ slot → node và chấp nhận redirect tạm thời |
| **Scale-in** | Rút node, chuyển slot đi nơi khác | Không giữ cố định endpoint của node bị rút |
| **Resharding** | Một số slot di chuyển giữa các primary | Xử lý cả `ASK` và `MOVED` theo semantics của Redis Cluster |
| **Failover** | Replica được bầu làm primary thay node lỗi | Làm mới topology, xử lý kết nối mất và khả năng write/metadata chưa kịp đồng bộ |
| **Rolling restart/upgrade** | Một phần node tạm không sẵn sàng | Timeout, retry có giới hạn, không tạo cache stampede |
| **Đổi IP/DNS/endpoint** | Địa chỉ kết nối hoặc advertised address thay đổi | Redis Cluster client phải kết nối được tới địa chỉ node thực sự được quảng bá |
| **Partition hoặc mất quorum phù hợp** | Một phần cụm không thể phục vụ như bình thường | Không xem mọi lỗi là miss; định nghĩa degraded mode |
| **Đổi chính sách replication/read preference** | Đường đọc có thể tới replica thay vì primary | Đánh giá replication lag và freshness contract |
| **Đổi serializer/namespace theo deploy** | Hợp đồng key/value ứng dụng thay đổi, không nhất thiết topology vật lý | Schema version và rolling deployment tương thích |

Trong bài này, trọng tâm là **Redis Cluster** khi slot, node hoặc primary thay đổi. **Redis Sentinel** và một Redis đơn node có failover cũng đáng biết, nhưng không được đánh đồng chúng với cơ chế phân vùng hash slot của Redis Cluster.

### Ba tầng thay đổi cần tách

1. **Control plane:** hạ tầng quyết định node, slot, primary và endpoint nào hiện có.
2. **Client data plane:** ứng dụng gửi `GET`/`SET` tới địa chỉ nào; có theo redirect và làm mới topology không.
3. **Application semantics:** giá trị trả ra có còn hợp lệ không, lần cache put có an toàn khi retry không, và ứng dụng xử lý ra sao nếu cache tạm không sẵn sàng.

Một client Cluster tốt có thể giải quyết phần lớn **routing**, nhưng không thể tự quyết định **giá chốt đơn có được phép stale**, **Redis lỗi có nên trả `NOT_FOUND`**, hay **khi mất invalidation thì phải làm gì**.

## 2. Redis Cluster định vị key bằng hash slot

Redis Cluster sử dụng **16.384 hash slot**, đánh số từ `0` tới `16383`. Mỗi key được ánh xạ vào một slot dựa trên hàm băm và quy tắc **hash tag** của Redis. Cluster gán các slot cho primary; node có thể thay đổi khi reshard, scale hoặc failover.

Về mặt khái niệm:

\[
\text{slot}(key)=\text{CRC16}(\text{hash-key})\bmod 16384
\]

Trong đó `hash-key` là toàn bộ key hoặc phần **hash tag hợp lệ** nằm trong dấu `{...}` theo quy tắc Redis Cluster.

Ví dụ minh họa:

```text
catalog:product:t:A:id:p-42 -> slot S -> primary A
catalog:product:t:A:id:p-43 -> slot T -> primary B
catalog:product:t:B:id:p-42 -> slot U -> primary C
```

Không nên coi slot S, T, U ở trên là các **số slot thực tế**; chúng chỉ biểu diễn sự phân bố có thể xảy ra.

```mermaid
flowchart LR
    APP[API Cluster-aware Redis client] --> MAP[Local slot routing table]
    MAP -->|slot 0..5460| A[(Redis primary A)]
    MAP -->|slot 5461..10922| B[(Redis primary B)]
    MAP -->|slot 10923..16383| C[(Redis primary C)]
    A --> AR[(Replica A')]
    B --> BR[(Replica B')]
    C --> CR[(Replica C')]
```

Dải slot trên sơ đồ là một **cách phân bố minh họa**. Trong cụm thật, node không nhất thiết sở hữu một dải liên tục duy nhất và topology có thể đổi giữa hai request.

### Ứng dụng không nên tự chọn primary theo modulo số node

Một lỗi thiết kế:

```java
// KHÔNG NÊN: ứng dụng tự giả định node = hash(key) % số node.
int nodeIndex = Math.floorMod(key.hashCode(), redisNodeCount);
sendRequest(redisNodes.get(nodeIndex), key);
```

Khi thêm hoặc rút node, `redisNodeCount` đổi và rất nhiều key bị gửi sai địa chỉ. Redis Cluster đã có **hash slot và giao thức chuyển hướng**; nên dùng **cluster-aware client** để quản lý map slot → node thay vì tự xây quy tắc đi tới node bằng phép modulo đơn giản.

## 3. Client đã biết topology từ đâu?

Một Redis Cluster client thường bắt đầu với **một hoặc nhiều bootstrap endpoints**, lấy thông tin topology/slot ownership, lưu một **slot map cục bộ**, rồi định tuyến lệnh tới node đang sở hữu slot.

```text
Startup:
  seed endpoints -> lấy topology -> tạo slot map

GET key K:
  tính slot(K)
  tìm node owner hiện được client biết
  gửi GET tới node đó

Khi topology đổi:
  server có thể trả redirect hoặc lỗi tạm
  client làm mới map/điều hướng lại
```

Bootstrap endpoint **không nhất thiết là node sở hữu mọi key**. Client dùng nó để biết cụm, rồi có thể kết nối tới những địa chỉ node được trả về trong topology.

### Lỗi mạng dễ gặp khi container hóa

Một Redis node có thể quảng bá địa chỉ `10.1.2.3:6379`, trong khi API chỉ truy cập được qua hostname/port khác. Ứng dụng kết nối được tới bootstrap endpoint nhưng **không kết nối được tới node được quảng bá**, dẫn tới timeout hoặc lỗi khi slot chuyển sang đó.

Cần kiểm tra:

- Địa chỉ/port mà Cluster quảng bá có **reachable từ mạng API** không?
- Có TLS, ACL/username/password phù hợp cho tất cả node không?
- DNS/service discovery và cấu hình routing có đổi khi failover không?
- Kubernetes/NAT/proxy có khiến địa chỉ Redis Cluster trả về khác địa chỉ client truy cập được không?
- Client library có hỗ trợ resolver hoặc cấu hình endpoint mapping cần thiết ở môi trường đó không?

**Không sửa bằng cách hardcode một node rồi chuyển tất cả lệnh qua nó**, trừ khi hạ tầng cung cấp một proxy Cluster có hợp đồng routing rõ ràng. Một node Redis Cluster không phải proxy tổng quát cho mọi slot.

## 4. Resharding: key đổi chỗ nhưng API không nên phải dừng

Giả sử slot chứa `catalog:product:t:A:id:p-42` ban đầu thuộc primary A. Hệ thống thêm primary D và chuyển slot đó từ A sang D để cân bằng tải.

```mermaid
sequenceDiagram
    participant APP as API / Redis Cluster client
    participant A as Old primary A
    participant D as New primary D
    Note over A,D: Slot S đang migrate A -> D
    APP->>A: GET key thuộc slot S
    A-->>APP: ASK slot S -> D (có thể trong giai đoạn chuyển)
    APP->>D: ASKING; GET key trên đúng kết nối
    D-->>APP: Value hoặc cache miss
    Note over A,D: Hoàn tất chuyển ownership slot S
    APP->>A: GET key theo slot map cũ
    A-->>APP: MOVED slot S -> D
    APP->>D: GET key
    D-->>APP: Kết quả
```

Điều quan trọng: **`ASK` và `MOVED` không cùng ý nghĩa**. Ứng dụng không nên tự viết một vòng lặp “gặp redirect thì gửi lại mãi” mà không hiểu sự khác biệt.

### `MOVED`: chủ sở hữu slot đã đổi

Một phản hồi Redis Cluster có dạng khái niệm:

```text
-MOVED 12345 10.0.0.24:6379
```

Nó cho biết **slot hiện nên được phục vụ ở node khác**. Client cần chuyển lệnh tới đúng endpoint và **cập nhật hoặc refresh routing table** theo cơ chế của thư viện.

Nếu client tiếp tục dùng map cũ, nó có thể bị `MOVED` nhiều lần, làm tăng round-trip và latency. Một client có adaptive/periodic topology refresh phù hợp sẽ học lại slot ownership.

### `ASK`: chuyển tiếp tạm khi slot đang được di chuyển

Một phản hồi khái niệm:

```text
-ASK 12345 10.0.0.24:6379
```

Trong quá trình migration, một số key có thể đã được chuyển nhưng **quyền sở hữu slot chưa chính thức đổi**. Client cần gửi `ASKING` rồi thực thi lệnh tương ứng tới node đích, **trên cùng kết nối** theo quy tắc Redis Cluster. Không nên lập tức coi `ASK` là bằng chứng phải thay toàn bộ map slot một cách vĩnh viễn.

Với Redis Cluster client đúng chuẩn, ứng dụng thường không phải tự gửi lệnh `ASKING`. Mục tiêu của developer là **chọn và cấu hình client hỗ trợ Redis Cluster**, giám sát redirect rate và kiểm thử resharding.

### `MOVED`/`ASK` có phải cache miss không?

**Không.** Chúng là thông tin routing, không phải kết luận key không tồn tại.

Sai:

```text
GET -> MOVED
catch exception -> return null
business layer -> coi null là NOT_FOUND
```

Đúng hơn:

```text
GET -> client theo redirect/refresh topology trong ngân sách
     -> nhận value hoặc nil hợp lệ
     -> nếu không thể truy cập sau budget, báo CACHE_UNAVAILABLE
     -> business layer áp fallback/consistency policy
```

## 5. Những lỗi khác khi topology đang chuyển đổi

Không phải mọi lỗi Redis đều là redirect có thể tự khắc phục:

| Tín hiệu/hiện tượng | Bối cảnh điển hình | Hành vi ứng dụng |
| --- | --- | --- |
| `MOVED` | Slot owner đổi | Client theo redirect, refresh topology |
| `ASK` | Slot đang migrate | Client gửi lệnh tới node tạm theo semantics `ASKING` |
| `TRYAGAIN` | Tình trạng tạm thời khi slot/keys đang chuyển hoặc thao tác không xử lý được ngay | Retry **có giới hạn** với backoff, không busy-loop |
| `CLUSTERDOWN` | Cluster chưa sẵn sàng phục vụ yêu cầu theo trạng thái cluster | Đánh dấu cache unavailable/degraded; tránh retry vô hạn |
| `READONLY` | Ghi vào node hiện không còn cho phép ghi, ví dụ role đã đổi | Refresh topology/kết nối; retry có kiểm soát theo độ an toàn của lệnh |
| Connection reset/timeout | Node restart, failover hoặc mạng gián đoạn | Kết quả một số lệnh có thể **không chắc đã thực thi**; xử lý retry/idempotency |
| `CROSSSLOT` | Lệnh multi-key sử dụng những key không cùng hash slot theo ràng buộc Cluster | **Lỗi thiết kế key/lệnh**, không chữa bằng retry |
| Authentication/TLS failure | Quyền, chứng chỉ hoặc endpoint không khớp | Sửa cấu hình/bảo mật; không retry vô hạn hoặc fallback âm thầm |
| Redis trả `nil` hợp lệ | Key vắng mặt tại node hợp lệ | **Cache miss thực sự**, có thể nạp nguồn theo policy |

**Cần phân loại lỗi**, không gộp tất cả vào `catch (Exception) { return null; }`. Nếu làm vậy, ứng dụng sẽ không phân biệt một key không tồn tại với Redis Cluster đang bị cô lập, dẫn đến negative caching sai, duplicate source loads và khó phát hiện sự cố.

### Vì sao phải giới hạn redirect?

Nếu topology biến động liên tục, client có thể đi từ endpoint A sang B, rồi sang C. Không giới hạn tổng số redirect/retry sẽ khiến một request treo lâu và tiêu thụ connection/thread.

Giới hạn hợp lý cần tính:

\[
T_{\text{cache-budget}}
\geq
T_{\text{connect}}
+ T_{\text{command attempts}}
+ T_{\text{redirect/refresh}}
\]

Đây là **khung lập ngân sách**, không phải công thức cộng đơn giản trong mọi cơ chế timeout. Phải dùng timeout **tổng của request** và đo end-to-end, tránh mỗi lượt retry được cấp lại toàn bộ timeout như một request mới.

## 6. Phân biệt đọc cache với ghi cache khi retry

Một client có thể tự retry một số lệnh sau redirect/lỗi mạng. Nhưng **không phải mọi lệnh đều an toàn để lặp vô điều kiện**.

| Lệnh/tình huống | Retry có thể an toàn không? | Điểm cần xem xét |
| --- | --- | --- |
| `GET` | Thường có thể retry ở mức cache | Có thể thấy value đã đổi giữa các lần; vẫn phải kiểm tra freshness |
| `EXISTS`/`TTL` | Thường có thể retry | Kết quả có thể thay đổi hợp lệ do thời gian/eviction |
| `DEL` một key | Tác động xóa thường idempotent | Xóa event cũ có thể làm rơi giá trị mới, gây miss không cần thiết |
| `SET key value EX ...` | Lặp cùng payload có thể hợp lệ nhưng **reset TTL** và có thể ghi đè bản mới | Cần source revision/CAS nếu có writer đồng thời |
| `INCR`/`DECR` | **Không** tự an toàn để retry khi không rõ server đã thực thi | Có thể tăng/giảm hai lần |
| `LPUSH`/`RPUSH` | Có thể thêm phần tử trùng | Cần idempotency/dedup |
| Lua script thay đổi nhiều field | Phụ thuộc logic script | Thiết kế replay-safe hoặc token/idempotency |
| Giành distributed lock với `SET NX` | Không thể coi timeout là “không lấy được lock” | Có thể đã giành lock nhưng mất response; cần token và logic owner |
| Release lock | Chỉ xóa khi khớp owner token | Không được xóa lock của holder mới |

Một lệnh `SET` trả timeout sau khi network gián đoạn có thể đã được **thực thi tại server** nhưng client chưa nhận response. Do đó:

- **Không tự retry mọi write trong một vòng lặp chung**.
- Khi dữ liệu cache có revision, dùng **put-if-fresh/CAS nguyên tử** để không ghi lùi.
- Nếu retry có thể gia hạn TTL, xác định hard deadline từ lần nguồn được xác minh; không âm thầm biến bản cũ thành mới.
- Với side effect không idempotent, dùng **idempotency key**, đọc lại trạng thái hoặc chuyển trách nhiệm sang nguồn có thẩm quyền.
- Giữ riêng metric **cache timeout/unknown result** và **cache miss**.

**Redis là cache, không nên là nơi duy nhất quyết định giao dịch nghiệp vụ quan trọng.** Nếu Redis mất một increment trong failover hoặc nhận duplicate increment, kết quả không thể tự coi là giao dịch DB đáng tin cậy.

## 7. Failover: role thay đổi khác với di chuyển slot có kế hoạch

Trong resharding có kế hoạch, slot chuyển từ primary A sang D. Trong **failover**, primary có thể không còn phục vụ; một replica được chọn thành primary mới theo cơ chế/quorum của deployment.

```mermaid
sequenceDiagram
    participant API as API / Cluster client
    participant OLD as Primary A (cũ)
    participant NEW as Replica A' -> Primary
    participant SRC as PostgreSQL
    API->>OLD: GET key
    OLD--xAPI: Connection reset / timeout
    Note over OLD,NEW: Cluster phát hiện sự cố và thay role
    API->>NEW: Kết nối/refresh topology theo client
    NEW-->>API: Value, nil hoặc lỗi tạm
    Note over API: Kiểm tra bản cache và freshness; fallback có giới hạn
    API->>SRC: Chỉ load nếu policy cho phép và cần
```

Trong Redis replication thông thường, bản sao giữa primary và replica có thể **bất đồng bộ**. Khi failover, một số write gần thời điểm sự cố có thể **chưa được replica mới nhận đủ**. Vì vậy, không thể mặc định mọi `SET`/`DEL` đã nhận ACK trước đó đều luôn tồn tại sau mọi kiểu failover.

### Hệ quả cho cache

1. **Value có thể biến mất:** key từng hit trở thành miss sau failover.
2. **Value cũ có thể xuất hiện:** nếu thao tác cập nhật/invalidation chưa được lưu qua replica đã được chọn, hệ thống có thể thấy trạng thái lùi so với primary cũ.
3. **TTL có thể thay đổi quan sát thực tế:** không coi một timeout hoặc failover là bằng chứng key chắc chắn còn hạn hoặc đã bị xóa.
4. **Đường kết nối cần được tái lập:** connection pool và topology map cũ có thể sai.
5. **L1 Caffeine không tự biết failover:** value local vẫn tồn tại và có thể stale nếu hạ tầng invalidation bị gián đoạn.

Các rủi ro trên càng quan trọng nếu dùng Redis để lưu **version floor, tombstone hoặc generation**. Nếu mốc phiên bản “đã biết revision 18” bị mất do eviction/failover, một reader mang revision 17 có thể lại được chấp nhận. Với yêu cầu nhất quán chặt, phải dùng **nguồn/version registry đủ bền và đáng tin** hoặc đối soát với nguồn trước khi phục vụ.

### Không hứa zero-downtime tuyệt đối

Topology refresh, reconnect và failover có thể làm tăng lỗi/latency trong một cửa sổ. Một thiết kế tốt nhằm **giới hạn thời gian gián đoạn, số lượt retry và tải fallback**, chứ không giả định cơ chế Cluster biến tất cả chuyển đổi thành thao tác vô hình không có thất bại.

## 8. Redis Cluster, Sentinel và proxy: chọn đúng kiểu client

Các kiểu triển khai có mô hình discovery khác nhau:

| Kiểu triển khai | Cách tìm endpoint/owner | Client phù hợp |
| --- | --- | --- |
| Redis đơn node | Một endpoint cố định hoặc được quản lý | Redis standalone client |
| Redis primary + replica qua Sentinel | Sentinel theo dõi role và giúp tìm primary hiện hành | Client hỗ trợ Sentinel hoặc endpoint failover của hạ tầng |
| Redis Cluster | Key → hash slot → node, redirect `MOVED`/`ASK` | **Cluster-aware Redis client** |
| Managed Redis qua proxy có hợp đồng riêng | Proxy có thể che giấu routing/role | Theo đúng tài liệu và hành vi proxy, kiểm thử failover |

**Không dùng nhầm standalone client trỏ vào một Redis Cluster node** rồi cho rằng node đó phục vụ mọi key. Khi request đi vào slot do node khác sở hữu, client thiếu Cluster support có thể ném exception thay vì theo redirect.

Cũng không nên dùng cấu hình Sentinel để mong nhận cơ chế slot redirect của Redis Cluster: Sentinel chủ yếu giải quyết discovery primary cho một nhóm replication, không thay cho phân vùng 16.384 slot.

Các dịch vụ managed có thể cung cấp endpoint và topology abstraction riêng. Ứng dụng cần xác định **hợp đồng thật của môi trường đó** thay vì đoán từ tên sản phẩm.

## 9. Spring Boot với Redis Cluster: cấu hình client có nhận biết topology

Spring Data Redis thường dùng Lettuce hoặc Jedis làm driver. Đối với Redis Cluster, cần cấu hình **cluster nodes/bootstrap, authentication/TLS, timeout, redirect budget** và cơ chế **topology refresh** theo khả năng client.

Ví dụ minh họa Spring Data Redis + Lettuce (API có thể thay đổi theo phiên bản thư viện dự án):

```java
import java.time.Duration;
import java.util.List;

import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisClusterConfiguration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
class RedisClusterConfig {

    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        // Bootstrap endpoints phải reachable từ API.
        var cluster = new RedisClusterConfiguration(
            List.of("cache-0.internal:6379",
                    "cache-1.internal:6379",
                    "cache-2.internal:6379"));
        cluster.setMaxRedirects(5);

        var refresh = ClusterTopologyRefreshOptions.builder()
            .enablePeriodicRefresh(Duration.ofSeconds(30))
            .enableAllAdaptiveRefreshTriggers()
            .build();

        var clientOptions = ClusterClientOptions.builder()
            .topologyRefreshOptions(refresh)
            .maxRedirects(5)
            .build();

        var clientConfig = LettuceClientConfiguration.builder()
            .clientOptions(clientOptions)
            .commandTimeout(Duration.ofMillis(300))
            .build();

        return new LettuceConnectionFactory(cluster, clientConfig);
    }
}
```

**Đây là cấu hình để học các khái niệm**, không phải bộ thông số mặc định cho mọi deployment. Cần tích hợp TLS/credentials qua secret management, test đúng phiên bản Spring Data Redis/Lettuce đang chạy, đặt connect/socket timeout và kiểm tra các option mà driver thực sự hỗ trợ. Nếu `RedisConnectionFactory` đã do Spring Boot tự cấu hình, thêm một bean có thể thay thế/ảnh hưởng auto-configuration; phải điều chỉnh theo ứng dụng.

### Hai kiểu topology refresh

- **Periodic refresh:** client cập nhật thông tin topology theo chu kỳ, giúp học lại các slot owner thay đổi ngay cả khi ít redirect.
- **Adaptive/event-driven refresh:** client kích hoạt refresh khi gặp các tín hiệu topology phù hợp như redirect hoặc tình trạng kết nối; cần cấu hình chống refresh storm.

Không phải mọi yêu cầu đều nên gọi một lệnh lấy toàn bộ topology. Việc refresh liên tục khi cụm chập chờn có thể tạo **tải điều khiển dư thừa**. Chọn khoảng và trigger theo cơ chế throttle của client, rồi đo redirect/topology refresh trên traffic thật.

### Tách Cluster client configuration khỏi chiến lược cache

`RedisCacheManager`, `@Cacheable` và TTL cache region dùng Redis thông qua connection factory. Chúng **không tự quyết định** ứng dụng nên làm gì khi cache unavailable, không tự làm Redis thành nguồn giao dịch chính và không tự xử lý freshness/độ đúng nghiệp vụ.

Sự phân công nên rõ:

1. **Driver:** Cluster routing, redirect, connection, TLS, timeout.
2. **Cache adapter:** phân loại lỗi, TTL, serialization, admission, version guard, metrics.
3. **Business service:** fallback/read-your-writes, phân quyền, quyết định khi nào phải dùng nguồn có thẩm quyền.

## 10. Một trạng thái cache miss phải khác cache unavailable

Đường đọc cache-aside cần **hai nhánh khác nhau**:

```mermaid
flowchart TD
    A[GET qua Cluster-aware client] --> B{Kết quả truy cập?}
    B -->|Value hợp lệ| C[Kiểm tra revision/TTL/quyền rồi trả]
    B -->|Redis nil thực sự| D[Cache miss]
    B -->|Redirect/temporary failure| E[Driver retry/refresh topology trong budget]
    E --> F{Đã có kết quả?}
    F -->|Có| B
    F -->|Hết budget| G[Cache unavailable]
    D --> H[Load nguồn có single-flight/giới hạn]
    G --> I{Nghiệp vụ cho phép fallback?}
    I -->|Có| H
    I -->|Không| J[Trả lỗi/degraded response theo policy]
    H --> K[Chỉ nạp cache nếu an toàn]
    K --> L[Trả dữ liệu nguồn hợp lệ]
```

Cả **miss** lẫn **unavailable** có thể khiến ứng dụng đọc nguồn, nhưng chúng phải có **metrics và giới hạn tải khác nhau**. Nếu Redis bị outage mà 20.000 request/giây cùng bypass xuống PostgreSQL, DB có thể sập dù cache “chỉ là tối ưu”.

### Lập ngân sách fallback

Giả sử:

```text
Traffic API:          12.000 request/giây
L1 Caffeine hit:      80%
Redis L2 requests:     2.400 request/giây

Redis tạm unavailable:
  Nếu mọi L1 miss đều bypass thẳng -> ~2.400 req/s xuống DB
  Nếu DB chỉ chịu an toàn 300 req/s -> phải có giới hạn
```

Đó là ví dụ định lượng: trong thực tế request có thể tạo nhiều truy vấn SQL, và hit rate L1 có thể thay đổi khi cache không được refresh.

Giải pháp gồm **single-flight theo key, bulkhead/semaphore, hàng chờ có trần, timeout, rate limit, retry budget và ưu tiên endpoint**. Với nội dung hiển thị có thể cho phép stale **trong hard deadline**; với giá cuối/tồn kho giao dịch hoặc quyền nhạy cảm, không dùng bản stale để ra quyết định.

## 11. Khi topology đổi, có nên làm lạnh toàn bộ cache?

**Thông thường không.** Thêm node hoặc di chuyển slot không phải một thay đổi nghiệp vụ của dữ liệu nguồn. Nếu một key vẫn tồn tại và hợp lệ sau resharding, ứng dụng không cần xóa nó chỉ vì slot đổi nơi sở hữu.

Điều cần làm:

- **Làm mới routing table**, chứ không tự động invalidate mọi business key.
- **Giữ TTL và metadata freshness** theo hợp đồng, nếu value còn hợp lệ.
- Theo dõi số miss/eviction thực tế do quá trình migration/failover.
- Phân phối lại workload hoặc canary topology changes để tránh đột biến.
- Nếu phát hiện cache state **không còn đáng tin** (ví dụ lost invalidation, mất version floor, data rollback sau failover), xử lý bằng **reconciliation/generation** với phạm vi phù hợp, thay vì giả định mọi key đều đúng.

### Khi nào cần chủ động đổi generation?

Ví dụ sau một sự cố nghiêm trọng, ứng dụng xác định một số key có thể chứa dữ liệu trước một loạt cập nhật đã commit nhưng invalidation đã bị mất. Có thể chuyển namespace:

```text
catalog:product:v3:gen:81:t:A:id:p-42
catalog:product:v3:gen:82:t:A:id:p-42
```

Reader mới chỉ dùng generation 82; các key generation 81 hết hạn theo retention. Nhưng pointer/generation hiện hành phải được lưu và đọc bằng cơ chế đáng tin với mức nhất quán đã chọn. Nếu generation pointer ở chính Redis bị rollback sau failover, đổi generation **chưa đủ** để bảo vệ cam kết mạnh.

**Không tăng generation toàn hệ thống để chữa một `MOVED` bình thường.** Nó có thể làm lạnh hàng triệu key, tăng DB QPS và phá hiệu quả cache một cách không cần thiết.

## 12. Multi-key command và atomicity khi slot đổi

Ứng dụng cache đôi khi cần xử lý nhiều key cùng lúc: value và version floor, value và lock, hoặc một số trường liên quan.

Trong Redis Cluster, các thao tác multi-key cần **tuân thủ ràng buộc hash slot** của lệnh/transaction/script. Ví dụ:

```text
product:{t-A:p-42}:value
product:{t-A:p-42}:floor
product:{t-A:p-42}:refresh-lock
```

Cùng hash tag `{t-A:p-42}` nên ba key thường được ánh xạ vào **cùng slot** theo quy tắc Cluster, tạo điều kiện dùng Lua/transaction nhiều key theo giới hạn Redis.

Ngược lại:

```text
product:t-A:p-42:value
product:t-A:p-42:floor
```

Hai key không có hash tag **không được bảo đảm** cùng slot, dù tên gần giống nhau.

### Cảnh báo quan trọng

- `MGET`/`MSET` nhiều key trên các slot khác nhau không thể được coi là một thao tác nguyên tử xuyên shard. Một số client có thể hỗ trợ tách thành nhiều lệnh per-slot, nhưng kết quả **không tự có tính nguyên tử chung**.
- Redis Lua script đọc/ghi nhiều key trong Cluster phải đáp ứng ràng buộc slot/key declaration của Redis; không giả định script có thể thao tác xuyên mọi node.
- `WATCH`/`MULTI`/`EXEC` không tạo giao dịch atomic xuyên nhiều shard.
- Dùng **một hash tag cho toàn bộ tenant** để gom mọi key vào một slot có thể tạo **hot slot**, làm mất lợi ích phân tán.
- Khi slot đang migrate, kể cả các lệnh multi-key cùng slot vẫn có thể gặp lỗi tạm như `TRYAGAIN` nếu các key liên quan đang nằm ở trạng thái chuyển; client/app cần retry có giới hạn.

### Atomicity của version guard

Một mẫu cache cần:

```text
onSourceCommit(rev=18):
  atomic:
    floor = max(floor, 18)
    if value.revision < floor: delete value

onCacheFill(candidate=rev17):
  atomic:
    if candidate.revision < floor: reject
    else if candidate.revision < value.revision: reject
    else: put
```

Nếu floor và value không cùng slot hoặc floor bị mất khi failover, tính đúng đắn không còn như dự định. Đối với dữ liệu có yêu cầu nhất quán mạnh, có thể cần giữ revision nguồn tại nơi bền vững hơn cache, hoặc yêu cầu reader xác minh ở nguồn. **Topology routing đúng không tự làm phiên bản đúng.**

## 13. Cache L1 Caffeine có hỗ trợ hay cản trở khi Redis đổi topology?

Một L1 Caffeine ở từng JVM có thể giúp ứng dụng **ít phụ thuộc Redis trong một cửa sổ ngắn**: request hit L1 không cần đi tới Redis khi cluster đang reshard hoặc failover.

```text
Client -> Caffeine L1 -> Redis Cluster L2 -> PostgreSQL
             |
             +-- hit: không cần Redis network
```

Nhưng L1 cũng mang lại rủi ro:

1. Một writer commit và gửi invalidation qua Redis Pub/Sub, trong lúc Redis failover thông báo có thể bị bỏ lỡ ở vài node.
2. Một instance giữ value cũ trong heap dù Redis đã có bản mới.
3. Một instance vừa khởi động lại không có L1 và dồn nhiều GET sang Redis đang chập chờn.
4. Một value L2 gần hết TTL được nạp vào L1 và vô tình **reset hard age** từ nguồn.
5. Một request cũ có thể ghi lại value L1 sau khi một sự kiện invalidation mới đã đến.

### TTL cục bộ không được kéo dài hạn nguồn

Giả sử Redis L2 nạp phiên bản 17 ở T=0 với hard deadline T=60. T=55, L1 miss, lấy value từ L2 rồi đặt `expireAfterWrite(20s)`. Nếu không giữ metadata, L1 có thể trả bản cũ ở T=70.

Nên giữ envelope:

```json
{
  "schemaVersion": 3,
  "sourceRevision": 17,
  "validatedAt": "2026-12-05T03:00:00Z",
  "hardExpiresAt": "2026-12-05T03:01:00Z",
  "payload": {
    "tenantId": "A",
    "productId": "p-42",
    "priceMinor": 250000
  }
}
```

Mỗi tầng kiểm tra `hardExpiresAt` theo policy, không reset khi copy. Lưu ý **tuổi tính từ lần xác nhận nguồn** cũng chưa bảo đảm nguồn không thay đổi ngay sau đó; invalidation/revision vẫn cần cho freshness SLO.

### Không tự giả định Caffeine được broadcast

Một sự kiện Kafka tới **một consumer trong cùng consumer group** không tự lan tới tất cả Caffeine instance. Pub/Sub có thể fan-out cho subscriber đang kết nối nhưng không phải kênh bền vững bảo đảm node offline cũng nhận. Khi topology Redis thay đổi, phải có chính sách **L1 TTL, generation check, reconnect/reconciliation hoặc cơ chế phát event bền vững** tùy độ mới nghiệp vụ.

## 14. Invalidation khi topology đổi: yêu cầu quan trọng hơn redirect

Giả sử writer commit giá mới ở PostgreSQL và một consumer thực hiện `DEL` trên Redis Cluster. Đúng lúc đó slot của key đang chuyển từ node A sang node D.

```mermaid
sequenceDiagram
    participant W as Writer
    participant DB as PostgreSQL
    participant E as Invalidation consumer
    participant A as Redis primary A
    participant D as Redis primary D
    W->>DB: UPDATE price + COMMIT rev=18
    E->>A: DEL product key
    A-->>E: ASK/MOVED/temporary error
    E->>D: Retry/redirect theo Cluster client
    D-->>E: Xóa thành công hoặc xác nhận key vắng
    E->>E: Chỉ ack event sau khi xử lý đủ
```

Nếu consumer gặp `MOVED` rồi **bỏ qua sự kiện** và vẫn ack, cache có thể giữ giá cũ tới TTL, thậm chí lâu hơn nếu TTL bị đặt sai. Cần thiết kế:

- Consumer dùng **cluster-aware client** như reader.
- Retry/budget phù hợp cho **idempotent invalidation**, không retry vô hạn.
- **Ack/commit offset sau khi xử lý thành công** theo hợp đồng pipeline.
- Khi lỗi lâu hoặc event không hợp lệ, đưa vào retry queue/DLQ/quarantine và có **runbook khôi phục**, không âm thầm bỏ qua.
- Với nhiều key phụ thuộc, invalidation một phần cần **retry idempotent** và ghi nhận key/region còn thiếu.
- Giữ TTL/hard deadline fallback nếu sự kiện đến trễ, nhưng không dùng TTL để tuyên bố đã đạt độ mới chặt.

**Một kết quả `DEL` trả 0 không nhất thiết là lỗi:** key có thể đã hết hạn, bị eviction hoặc được xóa trước. Nhưng không được suy luận “đã xóa đúng mọi bản sao L1” từ con số 0 đó.

### Race cần kiểm tra sau reshard

Reader A đọc DB rev 17 trước khi writer commit rev 18. Consumer sau commit invalidates key; reader A hoàn tất chậm rồi `SET` rev 17 vào owner mới. Routing có thể hoàn toàn đúng nhưng **giá trị vẫn sai**.

Vì vậy, topology handling và **version-aware cache put** là hai lớp bảo vệ độc lập. Không lẫn “đã theo `MOVED` thành công” với “đã ghi đúng revision”.

## 15. Scale-out và scale-in: điều gì thay đổi ở ứng dụng?

### Khi scale-out

Hạ tầng thêm primary và chuyển một phần slot sang node mới. Ứng dụng có thể thấy:

- Tăng `MOVED`/`ASK` trong thời gian migration.
- Redis GET/SET latency p95/p99 tạm tăng do redirect/network.
- Một số lệnh multi-key có thể cần retry có giới hạn.
- Kết nối tới node mới được tạo; DNS/TLS/ACL phải hoạt động.
- Phân bố CPU, network, memory giữa các node thay đổi.
- Dữ liệu nóng có thể vẫn tập trung ở một slot dù thêm node.

**Không mặc định scale-out khiến một hot key được chia sang nhiều primary.** Một key thông thường vẫn thuộc một slot; L1 hoặc thay đổi cách biểu diễn/phân phối có thể phù hợp hơn.

### Khi scale-in

Node sắp rút phải chuyển slot đi nơi khác theo quy trình hạ tầng. Nếu API vẫn hardcode endpoint cũ, các request có thể tiếp tục thất bại sau khi node rời cụm.

Cần:

1. Dùng bootstrap nodes hoặc endpoint discovery đủ dự phòng.
2. Cho phép client refresh topology/connection pool.
3. Đo error rate tới endpoint sắp rút.
4. Thử reshard trước khi shutdown node.
5. Đảm bảo số nguồn/replica còn lại đủ cho availability policy.
6. Giới hạn cache fallback khi traffic dồn sang node mới.

Đây là cách ứng dụng **chịu được thay đổi topology**, không phải nhiệm vụ yêu cầu app tự ra lệnh thêm/xóa Redis node.

## 16. Khi failover xảy ra giữa một lệnh ghi

Xét một cache update:

```text
T0 API gửi SET key=rev18 EX 60 tới primary A
T1 Primary A đã có thể xử lý SET
T2 Connection mất, API không nhận response
T3 Replica A' được promote
T4 API retry đến A'
```

Có ít nhất hai khả năng:

- `SET` chưa được A xử lý: retry có thể là lần ghi đầu.
- `SET` đã được A xử lý nhưng response mất: retry là **ghi lặp**, có thể reset TTL hoặc ghi một version không còn mới.

Nếu A' chưa nhận thay đổi từ A trước failover, bản cache tại primary mới có thể không chứa rev18. Đây là **vấn đề độ bền/replication của cache**, không nên bị nhầm với transaction đã commit trong PostgreSQL.

### Quy tắc an toàn cho ứng dụng

- **Không dùng Redis cache write ACK làm bằng chứng giao dịch nghiệp vụ đã commit.**
- Với put dữ liệu có version, dùng CAS/floor nếu cần ngăn version thấp ghi đè.
- Không gia hạn hard deadline từ nguồn chỉ vì một retry `SET`.
- Khi không biết chắc kết quả thao tác side effect, dùng idempotency hoặc đọc/xác minh lại.
- Khi version floor ở Redis có thể mất sau failover, **đánh giá lại cam kết nhất quán** và có phương án khôi phục.
- Không thực hiện quyết định cuối cùng như chốt giá/tồn kho từ một Redis entry chưa được xác minh theo hợp đồng nghiệp vụ.

Với cache-aside đọc thuần, nếu Redis không phản hồi, một phương án hợp lý có thể là đọc nguồn với giới hạn tải; dữ liệu nguồn vẫn có thẩm quyền. Nhưng chỉ an toàn khi **fallback kiểm soát được tải** và không vi phạm yêu cầu response latency/freshness.

## 17. Đường xử lý lỗi của cache nên có budget và outcome rõ

Một API có thể định nghĩa một hợp đồng nội bộ:

```java
public sealed interface CacheLookup<T>
        permits CacheHit, CacheMiss, CacheUnavailable {}

public record CacheHit<T>(T value) implements CacheLookup<T> {}
public record CacheMiss<T>() implements CacheLookup<T> {}
public record CacheUnavailable<T>(String reason)
        implements CacheLookup<T> {}
```

Ý tưởng chính: **`CacheMiss` và `CacheUnavailable` là hai trạng thái khác nhau**. Ví dụ Java trên có thể cần điều chỉnh generic/sealed type theo phiên bản Java và coding standard, nhưng giúp tránh việc mọi exception bị đổi thành `null`.

### Pseudocode đường đọc với nguồn có thẩm quyền

```text
readProduct(actor, tenantId, productId, minRevision):
    authorize(actor, tenantId, productId)
    key = normalizedKey(tenantId, productId)

    result = redisClusterLookup(key, totalBudget=300ms)

    if result is CacheHit and
       result.version >= minRevision and
       freshnessPolicy.allows(result):
        return result.value

    if result is CacheMiss:
        return loadWithSingleFlightFromSource(key, minRevision)

    if result is CacheUnavailable:
        if policy.allowsFallback and sourceBulkhead.hasCapacity:
            return loadWithSingleFlightFromSource(key, minRevision)
        return SERVICE_UNAVAILABLE_OR_DEGRADED_RESULT

    # Hit nhưng revision/TTL không đạt:
    return loadFromSourceWithRequiredConsistency(key, minRevision)
```

**Timeout 300ms chỉ là ví dụ**, không phải một ngưỡng chuẩn. Hệ thống phải điều chỉnh theo SLO; đồng thời tổng ngân sách của nhiều lần retry/redirect không được vượt deadline của request.

Nếu nguồn lỗi:

- Với metadata hiển thị, có thể phục vụ stale **trong giới hạn đã công bố** nếu được phép.
- Với dữ liệu tài chính/quyền nhạy cảm, **trả lỗi** thay vì dùng bản quá hạn để quyết định.
- Không negative-cache một **timeout**, `CLUSTERDOWN` hoặc `MOVED` như `NOT_FOUND`.
- Không coi cache unavailable là cớ mở hàng nghìn kết nối DB đồng thời.

## 18. Cache key và hash tag khi topology đổi

Một key tốt cần vừa đúng nghiệp vụ vừa phù hợp Redis Cluster:

```text
catalog:prod:product:v3:t:tenant-A:id:p-42
catalog:prod:product:v3:t:tenant-B:id:p-42
```

Key nên thể hiện service, environment, schema version, tenant và ID cùng các chiều ảnh hưởng kết quả.

Nếu có hai key cần **thao tác nguyên tử cùng slot**:

```text
catalog:prod:product:v3:{t-A:p-42}:data
catalog:prod:product:v3:{t-A:p-42}:revisionFloor
```

**Hash tag là công cụ đặt chung slot, không phải cơ chế đồng bộ nghiệp vụ.** Nó chỉ giúp hai key cùng route tới một slot; nếu muốn atomically compare-and-set, vẫn cần script/transaction phù hợp và xử lý failure.

### Những lỗi thiết kế key thường bộc lộ khi reshard

1. Đặt mọi key có `{tenant-A}`, khiến tenant nóng bị dồn vào **một slot**.
2. Dùng `MGET` theo danh sách ID khác slot rồi nhận `CROSSSLOT`.
3. Dùng Lua script truy cập key phát sinh không được khai báo/quản lý đúng khi chạy trong Cluster.
4. Thay đổi key schema mà không version, client phiên bản cũ giải mã nhầm payload mới.
5. Chỉ invalidation `product:id` mà quên list/search/summary dẫn xuất.
6. Dùng key không có tenant khiến data từ tenant khác được trả cho cùng ID.
7. Dùng key thô chứa token/PII và đưa toàn bộ key vào metrics/log.

Những lỗi này không nhất thiết do topology đổi **tạo ra**, nhưng resharding/failover dễ khiến chúng bộc lộ qua đường lỗi hoặc điều kiện concurrency trước đó chưa được thử.

## 19. Kích thước value và hot shard khi topology biến động

Một hot key có thể nhận hàng chục nghìn GET/giây. Trong Redis Cluster, thêm primary giúp phân tán **nhiều key**, nhưng một key đơn lẻ vẫn nằm trong một slot tại một primary. Nếu payload 128 KiB và có 5.000 GET/s:

\[
B \approx 5.000\times128\text{ KiB/s}
\approx 625\text{ MiB/s}
\]

Đó mới chỉ là payload trả về, chưa tính protocol, replication, TLS và data copy ở client. Khi reshard, vị trí **hot shard** có thể chuyển từ node A sang node D, nhưng bản thân tải trên hot key **không biến mất**.

Giải pháp tùy nút thắt:

| Vấn đề | Giải pháp cần đánh giá |
| --- | --- |
| Redis node quá tải vì **hit hot key** | Caffeine L1, giảm payload, CDN nếu phù hợp, read replica khi chấp nhận consistency |
| DB quá tải vì **miss hot key** | Single-flight, refresh có giới hạn, distributed coordination khi cần |
| Value quá lớn | Projection, pagination, object storage, admission byte limit |
| Nhiều key đồng thời hết TTL sau migration | TTL jitter, giới hạn concurrency và refresh scheduling |
| Một tenant chiếm phần lớn tài nguyên | Quota, phân vùng chính sách, key scope và rate limit |
| Redis shard CPU tăng khi adaptive topology refresh quá dày | Điều chỉnh throttle/periodic refresh, không query topology trên mọi GET |

**Không dùng distributed lock để giải quyết 5.000 cache hit/giây** nếu không có miss: lock không làm giảm số lượt GET của key còn hạn.

## 20. Quan sát topology và tác động tới người dùng

Cần theo dõi **cả Redis Cluster, client library và ứng dụng**. Một metric “Redis up = 1” là chưa đủ.

| Tầng | Metric/tín hiệu | Câu hỏi cần trả lời |
| --- | --- | --- |
| **Cluster** | `cluster_state`, số slot được gán, node role, node unreachable | Cụm có phục vụ theo kỳ vọng không? |
| **Cluster** | Slot distribution, resharding progress, failover event | Key đang chuyển đi đâu, còn bao lâu? |
| **Redis node** | CPU, network, `used_memory`, `evicted_keys`, latency | Có node mới trở thành hot shard không? |
| **Client** | `MOVED`/`ASK` count/rate | Routing map có bị stale hoặc migration kéo dài? |
| **Client** | Topology refresh attempts/success/failure | Client có học được owner mới không? |
| **Client** | Connection reset, timeout, `TRYAGAIN`, `CLUSTERDOWN`, `READONLY`, `CROSSSLOT` | Lỗi tạm hay lỗi thiết kế? |
| **Client** | Redirect/retry count và budget exhausted | Request có mắc trong vòng lặp chuyển hướng không? |
| **Cache** | Hit/miss/unavailable phân biệt | Redis chập chờn có bị ghi nhận sai thành miss không? |
| **Cache** | `cache_put_rejected_older_total`, revision gap | Có stale loader sau failover/reshard không? |
| **L1** | Hit ratio, entry age, invalidation delivery, reconnect | Caffeine có làm che lỗi Redis nhưng giữ dữ liệu cũ? |
| **Source** | DB QPS, source p95/p99, bulkhead rejection | Fallback có gây thảm họa tải nguồn không? |
| **User** | API p95/p99, 5xx/degraded rate, commit-to-visible | Khách hàng bị ảnh hưởng bao nhiêu? |

**Không gắn mọi cache key/tenant ID làm metric label**; cardinality vô hạn có thể phá hệ thống quan sát. Với hot key, dùng top-K sampling theo khoảng thời gian, hash/ẩn danh phù hợp và trace điều tra có kiểm soát quyền.

### Cần đo từng giai đoạn

```text
T0 bắt đầu resharding/failover
T1 Cluster cập nhật slot/primary
T2 Client học topology mới
T3 Tỷ lệ MOVED/ASK/timeout trở về baseline
T4 Cache hit và DB QPS ổn định
T5 Độ mới người dùng đáp ứng SLO
```

**T2 không đồng nghĩa T5.** Routing đúng chưa chứng minh mọi cache entry đúng revision. Khi giá trị quan trọng, cần sampling so source revision hoặc theo dõi commit-to-visible qua đường đọc thực tế.

## 21. Runbook khi cụm Redis thay đổi cấu trúc

### Trước khi scale/reshard có kế hoạch

1. **Ghi nhận baseline:** traffic, hit/miss, Redis/DB QPS, node CPU/memory, p95/p99, event lag, freshness SLO.
2. **Xác minh client cluster-aware:** bootstrap, slot routing, `ASK`/`MOVED`, max redirect, adaptive/periodic refresh.
3. **Kiểm tra mạng:** mọi node được quảng bá đều reachable từ app, TLS/ACL/secret đúng.
4. **Kiểm tra multi-key:** key hash tag, Lua, `MGET`, lock/floor và giới hạn cross-slot.
5. **Đặt giới hạn fallback:** DB QPS budget, concurrency, timeout, retry/backoff, circuit breaker.
6. **Chuẩn bị rollback:** nếu lỗi tăng, giảm/bật guard tải nguồn và phối hợp hạ tầng dừng thao tác hoặc phục hồi theo runbook.
7. **Kiểm tra L1 coherence:** TTL, invalidation fan-out và khả năng bỏ lỡ sự kiện.

### Trong lúc chuyển topology

- Theo dõi redirect rate, timeout, `TRYAGAIN` và topology refresh.
- Không tự động xóa toàn bộ cache khi thấy `MOVED`.
- Không tăng retry vô hạn để “chờ cluster ổn”.
- Nếu có quá nhiều miss/fallback, áp giới hạn nguồn trước khi DB quá tải.
- Nếu mất quyền truy cập một số slot, coi đó là **cache degraded/unavailable**, không biến thành false `NOT_FOUND`.
- Giữ đường quyết định nhạy cảm dựa trên nguồn có thẩm quyền; nếu không xác minh được thì trả lỗi theo policy.
- Khi consumer invalidation lỗi, **không ack bỏ sự kiện** nếu hợp đồng cần bảo đảm xử lý.

### Sau khi chuyển xong

1. Xác nhận client đã học slot owner và redirect/error trở về ngưỡng bình thường.
2. Đo cache hit/miss, eviction, memory và hot shard sau phân bố mới.
3. Đo DB QPS/source latency, tránh “hết Redis lỗi nhưng DB vẫn stampede”.
4. Kiểm tra L1 invalidation/reconnect, version gap và commit-to-visible.
5. Đối soát các sự kiện invalidation lỗi hoặc bị hoãn.
6. Kiểm tra không có duplicate side effects từ retry các lệnh không idempotent.
7. Cập nhật công suất và bài học từ sự cố/diễn tập.

## 22. Ma trận kiểm thử resiliency và consistency

| Tình huống | Hành vi mong đợi |
| --- | --- |
| Slot của một key chuyển A → D khi GET | Client theo `ASK`/`MOVED`, không coi redirect là `NOT_FOUND` |
| Client còn routing table cũ sau reshard | Adaptive/periodic refresh hoặc redirect giúp học owner mới |
| 100 slot đang được chuyển | Lệnh có redirect/backoff trong budget, API không treo vô hạn |
| Multi-key `MGET` trải nhiều slot | Ứng dụng/driver xử lý đúng semantics hoặc từ chối; không kỳ vọng atomic cross-slot |
| Lua cần value+floor nhưng khác slot | Test fail đúng, sửa hash tag/thiết kế; không retry vô nghĩa |
| Redis Cluster node mới quảng bá IP không reachable | Phát hiện lỗi mạng qua client, không giả cache miss |
| Primary mất khi GET | Retry/failover có budget; sau budget áp fallback giới hạn |
| Primary mất sau khi `SET` đã chạy nhưng trước ACK | Không mặc định chưa ghi; retry an toàn theo revision/idempotency |
| `INCR` timeout sau khi server có thể đã thực thi | Không retry vô điều kiện gây tăng trùng |
| Failover mất Redis invalidation gần đây | Có cách khôi phục/giới hạn stale theo freshness contract |
| Version floor ở Redis biến mất | Không cam kết monotonic vượt khả năng bảo vệ, có phương án xác minh nguồn |
| Consumer gặp `MOVED` lúc `DEL` | Theo redirect, ack sau khi xử lý đúng |
| Một Caffeine instance không nhận invalidation | TTL/generation/reconciliation giới hạn stale theo SLO |
| Redis unavailable trên toàn cụm | DB được bảo vệ bằng single-flight/bulkhead/rate limit |
| Redis recovery tạo cold miss storm | Có hạn mức tải, prewarm chọn lọc và retry có jitter |
| Hot key chuyển sang node mới | Theo dõi hot shard, node CPU/network và p99 |
| Cache value 5 MiB được nhân lên nhiều L1 | Admission/weight giữ trong RAM budget |
| Client dùng Redis standalone cho Redis Cluster | Test phát hiện redirect không được xử lý |
| Bootstrapping qua một node đã rút khỏi cluster | Có bootstrap dự phòng/discovery phù hợp |
| Rolling deploy thay serializer | Key version/schema tránh đọc nhầm value cũ |
| Read replica Redis/DB chưa theo kịp | Không coi bản cũ như đáp ứng `minRevision` |
| Quota/ACL thay đổi khi cluster thêm node | Tất cả node cần chính sách quyền/kết nối đúng |
| TLS certificate hoặc DNS thay khi failover | Client phát hiện kết nối sai, có alert và runbook |
| Event invalidation bị replay sau topology switch | Xóa idempotent/guard revision không làm cache đi lùi |

Các bài test nên chạy **trên Redis Cluster thật hoặc môi trường gần giống**, với nhiều API instance và traffic liên tục. Mock in-memory không thể chứng minh đúng `ASK`/`MOVED`, slot migration, connection reset hoặc chuyển role.

## 23. Bài tập thiết kế: Redis Cluster scale-out trong flash sale

Một hệ thống có:

```text
API: 16 instance Spring Boot
Caffeine L1: TTL 10s, giới hạn 128 MiB/instance
Redis Cluster L2: 3 primary + replicas, TTL 60s
PostgreSQL: nguồn có thẩm quyền

Traffic:
  GET product-card: 12.000 req/s
  90% request tập trung vào 100 product hot keys
  Một số endpoint đọc category-page và price-view

Yêu cầu:
  Giá hiển thị: 99% thay đổi nhìn thấy trong 10s sau commit
  Giá chốt đơn: xác minh tại nguồn có thẩm quyền
  Redis failover/reshard không được làm DB quá tải

Kế hoạch:
  Thêm 2 Redis primary, chuyển một phần slot khỏi node A
  Trong quá trình: MOVED/ASK tăng, vài Redis client timeout
  Một writer commit product p-42 rev 18 đúng lúc slot chuyển
  Consumer invalidation gặp redirect
```

### Câu hỏi

1. Vì sao một **standalone Redis client** chỉ nối node A không phải lựa chọn phù hợp cho Redis Cluster?
2. `MOVED` khác `ASK` ở điểm nào? Với `ASK`, tại sao không cập nhật map slot vĩnh viễn ngay lập tức?
3. Khi Redis trả `TRYAGAIN`, retry policy nên có các giới hạn nào?
4. Nếu consumer gặp redirect khi `DEL p-42`, có được ack event trước khi invalidation thực sự hoàn tất không?
5. Nếu lệnh `SET rev=18` timeout do failover, ứng dụng có biết chắc Redis chưa thực thi không? Retry nên kiểm soát gì?
6. Tại sao `MOVED` không đồng nghĩa `NOT_FOUND`? Việc nhầm lẫn dẫn đến lỗi nghiệp vụ nào?
7. Khi 10% traffic L1 miss trong lúc Redis unavailable, có thể có bao nhiêu lượt request/giây cố bypass xuống nguồn? Nên đặt giới hạn nguồn ra sao?
8. Nếu L1 vẫn có rev 17 dù Redis L2 đã invalidated, làm sao đáp ứng độ mới 10 giây?
9. Nếu value và revision floor được lưu hai key, hash tag nên thiết kế thế nào để có thể atomically compare?
10. Nếu Redis Cluster thêm node, một hot key có tự chia GET ra hai node không? Nếu không, giải pháp nào phù hợp hơn?
11. Những tín hiệu nào giúp phân biệt “client routing chưa kịp refresh” với “DB chậm do cache miss storm”?
12. Sau scale-out, cần đo gì để xác nhận **routing ổn định và dữ liệu đủ mới**, thay vì chỉ Redis cluster state=ok?

### Gợi ý tính toán

Nếu L1 hit 90% trên 12.000 req/s thì khoảng:

\[
12.000\times(1-0{,}90)=1.200\text{ req/s}
\]

có thể đi tới Redis L2. Nếu Redis unavailable và mọi request này **tự động** bypass xuống DB, nguồn có nguy cơ nhận khoảng **1.200 lượt load/giây**, trước cả retry và những chặng truy vấn phụ. Cần single-flight, bulkhead/rate limit và fallback theo mục tiêu nghiệp vụ, **không mở vô hạn tải nguồn**.

Với p-42, consumer nên dùng Cluster client để theo `ASK`/`MOVED`; khi lỗi còn kéo dài thì retry/backoff và giữ event chưa được hoàn thành. Caffeine L1 phải có TTL/invalidation hoặc version check riêng. Khi đọc giá chốt đơn, cache chỉ là hint, **không phải nguồn xác minh cuối cùng**.

### Checklist nghiệm thu

- [ ] Client đúng Redis Cluster mode, có bootstrap endpoints dự phòng.
- [ ] Phân biệt `MOVED`, `ASK`, `TRYAGAIN`, `CLUSTERDOWN`, `READONLY`, timeout và `CROSSSLOT`.
- [ ] Topology refresh và redirect limit được cấu hình/kiểm thử.
- [ ] Mọi địa chỉ node được quảng bá đều reachable; TLS/ACL đúng.
- [ ] Không biến cache unavailable thành `NOT_FOUND` hoặc negative cache.
- [ ] Retry budget gồm cả redirect và timeout, không tạo request treo vô hạn.
- [ ] Cache write có version/idempotency khi có nguy cơ replay.
- [ ] Multi-key và Lua tuân thủ hash slot; không tự giả định atomic cross-shard.
- [ ] Invalidation sau commit phải đi qua Cluster client và xử lý retry/ack đúng.
- [ ] Caffeine L1 không tự giả đã được invalidated chỉ vì Redis `DEL`.
- [ ] Hard age và minRevision được kiểm tra theo freshness policy.
- [ ] Khi Redis outage, có giới hạn fallback DB và anti-stampede.
- [ ] Đo node CPU/network, MOVED/ASK, topology refresh, retries, cache unavailable.
- [ ] Đo API p95/p99, DB QPS, cache hit/miss và commit-to-visible.
- [ ] Có diễn tập scale-out, scale-in, failover và rollback.

## Kết luận

**Thay đổi cấu trúc cụm cache là sự kiện hạ tầng bình thường, nhưng hành vi ứng dụng trong lúc đó phải được thiết kế và kiểm thử chủ động.** Redis Cluster có thể di chuyển slot, đổi primary hoặc tạm không phục vụ; client cần **định tuyến theo slot, xử lý đúng `MOVED`/`ASK`, làm mới topology, reconnect và retry có giới hạn**. Ứng dụng phải phân biệt **cache miss thực sự** với **cache unavailable**, không lặp vô điều kiện những thao tác có side effect và không để fallback làm quá tải nguồn.

Quan trọng hơn, **routing đúng không bảo đảm dữ liệu đúng**. Invalidation có thể bị trì hoãn, một request cũ có thể ghi cache sau khi slot chuyển, version floor có thể mất khi failover và Caffeine L1 có thể tiếp tục giữ bản cũ. Kết hợp **source revision/CAS khi cần, TTL/hard deadline, invalidation sau commit, anti-stampede, giới hạn dung lượng và giám sát commit-to-visible** mới giúp cache phân tán thay đổi topology mà vẫn phục vụ ứng dụng trong giới hạn độ mới và độ trễ đã cam kết.
