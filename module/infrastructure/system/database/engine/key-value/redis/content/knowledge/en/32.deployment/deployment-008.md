# Cấu hình ứng dụng khi primary hoặc topology Redis thay đổi

Trong hệ thống Redis đang vận hành, **primary (master)** có thể thay đổi sau failover, bảo trì hoặc nâng cấp. Với Redis Cluster, một nhóm hash slot còn có thể chuyển sang node khác do failover hoặc resharding. Nếu ứng dụng Java chỉ giữ cố định một địa chỉ Redis, các lệnh ghi dễ gặp timeout, `READONLY` hoặc gửi đến node không còn sở hữu dữ liệu.

Bài học này thuộc chương **Triển khai** của module Redis: từ cấu trúc String, Hash, Set, Sorted Set và Streams, TTL, cache, giao dịch, replication đến clustering và Java client. Trọng tâm là **thiết lập kết nối và hành vi ứng dụng để thích ứng khi vai trò node hoặc sơ đồ phân bố dữ liệu thay đổi**.

Sau bài học, người học có thể:

- Phân biệt cách ứng dụng tìm primary trong Redis standalone, Redis Sentinel và Redis Cluster.
- Cấu hình Spring Boot/Lettuce để khám phá primary mới hoặc cập nhật sơ đồ hash slot.
- Xử lý kết nối cũ, timeout, redirect, retry và trường hợp không biết lệnh đã thực thi hay chưa.
- Kiểm thử failover, resharding và theo dõi khả năng phục hồi thực tế của ứng dụng.

## 1. Topology thay đổi nghĩa là gì đối với client?

**Topology** là tập hợp Redis node, vai trò primary/replica, địa chỉ kết nối và (với Cluster) ánh xạ hash slot đến node. Một thay đổi có thể xảy ra dù tên dịch vụ ứng dụng sử dụng không đổi.

| Kiểu triển khai | Ai xác định node nhận lệnh ghi? | Ứng dụng cần cấu hình | Điều có thể thay đổi |
|---|---|---|---|
| Standalone một node | Chính node đã cấu hình | Host/port hoặc endpoint do hạ tầng quản lý | IP/DNS, pod/container, node được thay thế; không có failover Redis tự động nếu chỉ có một node. |
| Primary + replica, không có Sentinel | Hệ thống vận hành hoặc dịch vụ quản lý bên ngoài | Endpoint theo vai trò hoặc cơ chế khám phá do hệ thống cung cấp | Node primary; địa chỉ replica. Client kết nối trực tiếp cố định sẽ không tự biết node mới. |
| Redis Sentinel | Các Sentinel công bố primary của một **master name** | Danh sách Sentinel, master name, xác thực và TLS tương ứng | Primary được promote, địa chỉ node và các kết nối đang mở. |
| Redis Cluster | Mỗi node biết cách phân bố **16.384 hash slot** | Nhiều seed node và **cluster-aware client** | Chủ sở hữu slot, vai trò primary, node được thêm/bớt hoặc reshard. |
| Redis có proxy/managed endpoint | Dịch vụ hoặc proxy công bố endpoint logic | Endpoint theo hợp đồng của nhà cung cấp, client mode thích hợp | Backend có thể đổi mà endpoint vẫn ổn định; khả năng che giấu redirect phụ thuộc dịch vụ. |

Một địa chỉ **seed** chỉ dùng để tìm topology lúc khởi động; nó không đồng nghĩa với địa chỉ duy nhất mà ứng dụng sẽ trao đổi dữ liệu lâu dài. Đặc biệt, một load balancer TCP chung trước các node Redis Cluster **không tự biến chúng thành một Redis endpoint duy nhất**: client còn phải định tuyến theo slot, trừ khi có proxy thực sự hỗ trợ giao thức Cluster.

```mermaid
flowchart TD
    A["Ứng dụng Java"] --> B{"Chế độ Redis?"}
    B -->|Sentinel| C["Hỏi Sentinel bằng master name"]
    C --> D["Kết nối primary hiện tại"]
    B -->|Cluster| E["Hỏi seed node lấy slot map"]
    E --> F["Định tuyến đến node giữ hash slot"]
    B -->|Managed endpoint| G["Theo cơ chế discovery/proxy của dịch vụ"]
    D --> H["Failover: kết nối lại và khám phá"]
    F --> I["MOVED/ASK: điều hướng và cập nhật topology"]
    G --> J["DNS/reconnect hoặc cơ chế do dịch vụ quy định"]
```

## 2. Khi dùng Redis Sentinel: kết nối bằng tên primary

Sentinel cung cấp failover tự động cho Redis **không chạy Redis Cluster**. Một nhóm primary/replica được đặt tên, ví dụ `appcache`. Ứng dụng khai báo **tên nhóm** cùng nhiều endpoint Sentinel, thay vì gắn địa chỉ của primary ban đầu trong file cấu hình.

Luồng kết nối điển hình:

1. Client Sentinel kết nối đến một Sentinel còn hoạt động, hỏi `SENTINEL get-master-addr-by-name appcache`.
2. Client nhận IP/port primary hiện tại, kết nối đến node dữ liệu; client tuân thủ Sentinel spec có thể xác thực vai trò bằng `ROLE`.
3. Khi primary lỗi và một replica được promote, kết nối cũ có thể bị đóng hoặc một số lệnh gặp lỗi.
4. Khi tái kết nối, Sentinel-aware client khám phá lại primary theo `appcache`, rồi gửi các lệnh mới đến địa chỉ đã cập nhật.

### 2.1. Ví dụ Spring Boot với Sentinel

Ví dụ cho ứng dụng dùng Spring Boot 3.x với `spring-boot-starter-data-redis` (Lettuce), cấu hình trong profile dành riêng cho Sentinel:

```yaml
# application-redis-sentinel.yml
spring:
  data:
    redis:
      sentinel:
        master: appcache
        nodes:
          - sentinel-a.internal:26379
          - sentinel-b.internal:26379
          - sentinel-c.internal:26379
      connect-timeout: 1s
      timeout: 2s
```

Ba hostname trên là ví dụ, cần thay bằng địa chỉ truy cập được từ mạng chạy ứng dụng. `master: appcache` phải **khớp với tên master mà Sentinel theo dõi**, không phải tên pod Redis. Tùy cấu hình ACL/TLS, cần cấp thông tin xác thực phù hợp cho **Sentinel** và **Redis data node**; không giả định hai nơi dùng cùng tài khoản. Lấy secret từ cơ chế quản lý bí mật của môi trường chạy, không đưa password vào tài liệu hoặc commit.

Trong Spring Data Redis, cấu hình tương ứng có thể tạo bằng Java:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.RedisSentinelConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;

@Configuration
public class SentinelRedisConfig {
    @Bean
    RedisConnectionFactory redisConnectionFactory() {
        RedisSentinelConfiguration sentinel = new RedisSentinelConfiguration()
                .master("appcache")
                .sentinel("sentinel-a.internal", 26379)
                .sentinel("sentinel-b.internal", 26379)
                .sentinel("sentinel-c.internal", 26379);

        // Với dự án thật: thêm ACL, TLS, timeout theo môi trường.
        return new LettuceConnectionFactory(sentinel);
    }
}
```

**Chọn một cách cấu hình**: với Spring Boot auto-configuration hoạt động bình thường, YAML đã đủ cho hầu hết trường hợp; khi tự định nghĩa `RedisConnectionFactory`, cần quản lý toàn bộ cấu hình liên quan trong bean đó. Đừng đồng thời duy trì một factory tự tạo và kỳ vọng mọi thuộc tính Boot tự động áp vào nó.

Kiểm tra bằng lệnh quản trị trong môi trường được phép:

```bash
redis-cli -h sentinel-a.internal -p 26379 \
  SENTINEL get-master-addr-by-name appcache

# Thay HOST/PORT bằng địa chỉ vừa được Sentinel trả về.
redis-cli -h primary-host.internal -p 6379 ROLE
```

Sau failover, địa chỉ do `SENTINEL get-master-addr-by-name` trả về có thể khác. Không dùng kết quả câu lệnh trên để ghi cứng lại IP mới vào mã ứng dụng: client phải **tự làm discovery mỗi khi cần kết nối lại**.

**Giới hạn:** failover cần thời gian phát hiện lỗi, bầu chọn và cấu hình lại. Trong khoảng chuyển tiếp có thể có lỗi tạm thời; không có cam kết kết nối liên tục hay mọi lệnh ghi đều thành công. Replication thông thường là bất đồng bộ, vì vậy lệnh ghi đã được primary cũ xác nhận vẫn có nguy cơ không xuất hiện trên primary mới nếu chưa được sao chép kịp.

## 3. Khi dùng Redis Cluster: cập nhật hash slot và node

Redis Cluster sử dụng **16.384 hash slot**. Mỗi key được ánh xạ vào một slot; client tương thích Cluster dùng sơ đồ slot → primary để gửi lệnh đến node thích hợp. Khi một primary bị thay thế hoặc đang chuyển slot, sơ đồ lưu ở client có thể tạm thời lỗi thời.

Hai loại redirect quan trọng:

| Phản hồi | Ý nghĩa | Hành vi đúng của client Cluster |
|---|---|---|
| `MOVED <slot> <host:port>` | Slot đã thuộc node khác, thay đổi có tính dài hạn. | Gửi lại đến đích và cập nhật slot map; thường nên làm mới topology để phản ánh thay đổi nhiều slot. |
| `ASK <slot> <host:port>` | Slot đang được chuyển giữa node nguồn và đích; chỉ lệnh này cần đi sang đích. | Gửi `ASKING` trước lệnh được chuyển hướng; **không** thay đổi lâu dài slot map chỉ vì ASK. |
| `TRYAGAIN` / `CLUSTERDOWN` | Cluster chưa thể xử lý lệnh trong trạng thái hiện tại. | Áp dụng chính sách timeout/retry có giới hạn theo tính an toàn của thao tác; phát cảnh báo khi kéo dài. |
| `CROSSSLOT` | Lệnh nhiều key không đáp ứng yêu cầu cùng hash slot. | Sửa thiết kế key hoặc lệnh; retry nguyên lệnh không giải quyết lỗi. |

Lettuce và các client **cluster-aware** được hỗ trợ sẽ xử lý `MOVED`/`ASK` theo giao thức. Không tự phân tích các lỗi này ở tầng business nếu driver đã thực hiện định tuyến. Redis Cluster chỉ hỗ trợ logical database `0`; không cấu hình `SELECT 1` như triển khai standalone.

### 3.1. Ví dụ Spring Boot với Redis Cluster

```yaml
# application-redis-cluster.yml
spring:
  data:
    redis:
      cluster:
        nodes:
          - redis-a.internal:6379
          - redis-b.internal:6379
          - redis-c.internal:6379
        max-redirects: 5
      connect-timeout: 1s
      timeout: 2s
```

Đây là **seed node**, không phải danh sách primary cố định. Client sẽ khám phá các node/slot thực tế. Mỗi hostname/IP mà Cluster công bố trong topology và redirect phải truy cập được từ ứng dụng; cấu hình `cluster-announce-ip`/`cluster-announce-hostname`, NAT, DNS, routing, TLS và firewall có thể ảnh hưởng đến điều này.

Trong Kubernetes, việc ứng dụng truy cập thành công một Service địa chỉ đơn **chưa chứng minh** nó sẽ truy cập được từng node mà Redis Cluster công bố. Hãy kiểm tra từ bên trong pod ứng dụng. Tương tự, nếu dịch vụ managed cung cấp endpoint riêng hoặc proxy, cần sử dụng chế độ client mà nhà cung cấp quy định; không mặc định mọi endpoint đều thay thế được cluster-aware discovery.

### 3.2. Bật topology refresh với Lettuce

Lettuce nhận redirect khi thao tác với Cluster. Để giảm khoảng thời gian giữ sơ đồ cũ sau failover/reshard, có thể bật **adaptive refresh** (khi thấy redirect, reconnect liên tục, node chưa biết, v.v.) và **periodic refresh** (làm mới theo chu kỳ). Ví dụ với API Lettuce 6.x/phiên bản tương thích:

```java
import io.lettuce.core.RedisURI;
import io.lettuce.core.cluster.RedisClusterClient;
import io.lettuce.core.cluster.api.StatefulRedisClusterConnection;
import io.lettuce.core.cluster.ClusterClientOptions;
import io.lettuce.core.cluster.ClusterTopologyRefreshOptions;
import java.time.Duration;
import java.util.List;

public final class ClusterGateway implements AutoCloseable {
    private final RedisClusterClient client;
    private final StatefulRedisClusterConnection<String, String> connection;

    public ClusterGateway() {
        List<RedisURI> seeds = List.of(
                RedisURI.create("redis://redis-a.internal:6379"),
                RedisURI.create("redis://redis-b.internal:6379"),
                RedisURI.create("redis://redis-c.internal:6379"));

        client = RedisClusterClient.create(seeds);

        ClusterTopologyRefreshOptions refresh = ClusterTopologyRefreshOptions.builder()
                .enableAllAdaptiveRefreshTriggers()
                .enablePeriodicRefresh(Duration.ofSeconds(30))
                .build();

        ClusterClientOptions options = ClusterClientOptions.builder()
                .topologyRefreshOptions(refresh)
                .build();
        client.setOptions(options);
        connection = client.connect();
    }

    public String read(String key) {
        // Driver định tuyến key theo hash slot hiện hành.
        return connection.sync().get(key);
    }

    @Override
    public void close() {
        connection.close();
        client.shutdown();
    }
}
```

Đoạn mã tập trung vào **refresh topology**. Môi trường thật cần thêm TLS (`rediss://` khi phù hợp), xác thực ACL, thời gian chờ, xử lý exception, logging và quản lý lifecycle. Tạo `RedisClusterClient`/kết nối dùng chung theo vòng đời ứng dụng, không tạo một client cho từng HTTP request. `30 giây` là giá trị ví dụ cần đo và điều chỉnh; refresh quá thường xuyên cũng tạo lưu lượng điều khiển. Cần kiểm tra API tương ứng với phiên bản Lettuce đang dùng.

Nếu ứng dụng dùng Spring Boot và `RedisTemplate`, thay vì tự tạo `ClusterGateway`, có thể cấu hình tùy biến client của Boot (phụ thuộc phiên bản được chọn) để cấp `ClusterClientOptions` có topology refresh; tránh hai bộ client chạy song song không cần thiết.

### 3.3. Nhiều key, Lua và transaction khi resharding

Cluster yêu cầu các lệnh đa key hoặc thao tác nguyên tử liên quan nhiều key nằm trong **cùng slot**. Có thể sử dụng **hash tag** để nhóm key:

```text
order:{492}:state
order:{492}:items
order:{492}:events
```

Phần `{492}` khiến các key trên có cùng hash slot. Với Redis Cluster, `MULTI/EXEC`, script Lua và nhiều lệnh đọc/ghi nhiều key cần được thiết kế phù hợp giới hạn slot; chia lại shard có thể tạm thời phát sinh lỗi mà client phải phản ứng. Không dùng cùng một hash tag cho **tất cả** key, vì sẽ dồn tải lên một slot, mất lợi ích phân tán.

Script được cache trên từng Redis node. Khi primary thay đổi hoặc node mới xuất hiện, `EVALSHA` có thể trả về `NOSCRIPT`; cơ chế dùng script của ứng dụng phải có khả năng tải lại script hợp lệ. Kể cả khi client tự định tuyến chính xác, một giao dịch nhiều bước ở tầng Java vẫn không tự trở thành giao dịch phân tán qua các shard.

## 4. Cấu hình thời gian chờ, reconnect và retry

Hai điều kiện phải được tách rõ:

1. **Ứng dụng biết lệnh chắc chắn chưa được gửi đi**, chẳng hạn chưa kết nối được đến bất kỳ Redis node nào.
2. **Ứng dụng không biết lệnh đã chạy hay chưa**, chẳng hạn lệnh đã đi qua socket nhưng phản hồi bị mất vì kết nối đứt. Trường hợp thứ hai đặc biệt quan trọng đối với lệnh có tác dụng phụ.

Do đó, tự động kết nối lại **không có nghĩa là tự động phát lại mọi lệnh**. Một số driver có hàng đợi hoặc cơ chế replay khi reconnect; cần đọc kỹ chính sách mặc định và cấu hình sao cho phù hợp yêu cầu dữ liệu và thời hạn request. Đừng kết hợp hàng đợi không giới hạn với vòng retry ở nhiều tầng.

| Nhóm thao tác | Ví dụ | Lưu ý khi retry sau timeout |
|---|---|---|
| Đọc | `GET`, `HGET`, `ZRANGE` | Có thể thử lại có giới hạn nếu nghiệp vụ chịu được dữ liệu thay đổi giữa hai lần đọc. |
| Ghi đặt giá trị | `SET cache:key payload EX 60` | Ghi lại có thể chấp nhận với cùng nội dung, nhưng TTL sẽ được tính lại; cần xem xét kỳ vọng nghiệp vụ. |
| Ghi tăng/đẩy/xếp hàng | `INCR`, `LPUSH`, `XADD`, `ZINCRBY` | Retry mù có thể tạo hai lần tăng, hai phần tử hoặc hai sự kiện. Cần idempotency key/định danh duy nhất và quy trình xác nhận trạng thái. |
| Khóa phân tán | `SET lock:key token NX PX 10000` | Failover có thể làm mất trạng thái khóa do replica chưa nhận đủ dữ liệu. Không dựa vào khóa Redis thông thường làm bảo đảm tuyệt đối cho giao dịch quan trọng. |
| Consumer Stream | `XREADGROUP`, `XACK` | Consumer cần thiết kế xử lý lại, kiểm tra pending/claim và tính idempotent; failover không bảo đảm exactly-once. |

**Ví dụ tác dụng phụ:** một request gọi `INCR orders:counter`, Redis đã tăng số đếm nhưng kết nối đứt trước khi ứng dụng nhận phản hồi. Nếu ứng dụng retry vô điều kiện, counter có thể tăng hai lần. Nếu đây là nghiệp vụ thanh toán/đơn hàng, cần dùng mã giao dịch duy nhất, lưu kết quả idempotent tại nguồn có độ bền phù hợp và đối chiếu với trạng thái authoritative; không coi Redis cache là nơi duy nhất bảo đảm chính xác.

Các tham số cấu hình phải dựa trên SLO của dịch vụ và thời gian failover đo được:

| Tham số | Mục đích | Nguyên tắc lựa chọn |
|---|---|---|
| **Connect timeout** | Giới hạn thời gian thiết lập TCP/TLS đến một endpoint. | Không để một node chết chặn request vô hạn; tính đến độ trễ liên vùng và TLS. |
| **Command timeout** | Giới hạn thời gian chờ lệnh/response. | Phân biệt thao tác nhanh và lệnh chặn như `XREAD BLOCK`; gắn với request deadline. |
| **Retry budget** | Số lần/thời gian có thể thử lại. | Dùng exponential backoff kèm jitter, giới hạn tổng thời gian, tránh retry storm khi nhiều instance cùng reconnect. |
| **Max redirects** | Số lần client được theo `MOVED`/`ASK`. | Đặt ngưỡng hữu hạn; nếu vượt ngưỡng, log/metric để phát hiện topology không ổn định. |
| **Topology refresh** | Cập nhật slot map và địa chỉ node. | Kết hợp adaptive + periodic phù hợp; giám sát số lần redirect và refresh. |
| **DNS cache TTL** | Quy định thời gian JVM/OS giữ IP đã resolve. | Nếu endpoint đổi IP, bảo đảm TTL hữu hạn và driver thực sự resolve lại khi reconnect; xác minh với cơ chế DNS/service discovery của môi trường. |
| **Pool/connection lifecycle** | Hạn chế dùng kết nối cũ hoặc tạo quá nhiều kết nối. | Đánh giá pooling theo loại thao tác; sau lỗi, tránh tái sử dụng kết nối đã mất hiệu lực. |

Giá trị `connect-timeout: 1s` và `timeout: 2s` trong ví dụ YAML chỉ mang tính minh họa. Với ứng dụng có SLO ngắn, thời hạn của mọi lần retry phải nằm trong deadline của yêu cầu. Đối với cache, nên có cách hạ cấp hợp lý (ví dụ đọc nguồn dữ liệu chính nếu được phép) khi Redis chưa phục hồi; không tạo thêm tải không kiểm soát lên database phía sau.

## 5. Các thay đổi topology ảnh hưởng đến chức năng ứng dụng

### 5.1. Primary mới và tính nhất quán dữ liệu

Redis replication thường **bất đồng bộ**. Một primary có thể trả về thành công trước khi replica nhận đủ lệnh ghi; khi replica được promote, một phần thay đổi mới nhất có thể bị mất. Client tự reconnect đúng node **không loại bỏ** rủi ro này.

Xem lại yêu cầu của từng nhóm dữ liệu:

- **Cache String/Hash/Set**: chấp nhận miss, làm mới cache, xử lý lỗi khi invalidate; tránh diễn giải cache miss thành “dữ liệu nghiệp vụ không tồn tại”.
- **Sorted Set bảng xếp hạng**: có thể cần dựng lại điểm/định dạng từ nguồn authoritative nếu dữ liệu bị lùi.
- **TTL và session**: key có thể hết hạn hoặc mất sau failover; ứng dụng cần xử lý session không tìm thấy và không phụ thuộc vào một thời hạn chính xác tuyệt đối ở thời điểm chuyển primary.
- **Redis Streams**: sự kiện ghi gần thời điểm failover có thể không có trên primary mới; consumer có thể xử lý lặp khi kết nối hoặc ack gián đoạn. Với sự kiện quan trọng, dùng nguồn sự kiện bền vững hoặc thiết kế outbox/idempotency phù hợp.

Lệnh `WAIT` hoặc cơ chế đồng bộ bổ sung có thể giảm xác suất mất dữ liệu trong một số điều kiện, nhưng không biến Redis replication thành giao dịch đồng thuận bảo đảm mọi ghi vẫn còn sau mọi loại failover. Hãy xác định mức mất dữ liệu có thể chấp nhận và thử tình huống thực tế.

### 5.2. Replica reads và dữ liệu cũ

Nếu ứng dụng dùng `ReadFrom.REPLICA_PREFERRED` hoặc chế độ đọc replica của driver, dữ liệu đọc có thể chậm hơn primary. Trong lúc chuyển vai trò, tuyến đọc có thể thay đổi. Các luồng cần **read-after-write** hoặc so sánh phiên bản nên ưu tiên đọc primary hoặc sử dụng thiết kế nhất quán tương ứng.

Không coi `READONLY` là một “lỗi mạng chung”. Khi một write bị gửi đến node giờ là replica, có thể nhận lỗi kiểu `READONLY You can't write against a read only replica`. Đó là tín hiệu cần xác định lại primary hoặc kiểm tra cấu hình định tuyến. Trong Redis Cluster còn có lệnh `READONLY` dành cho client được phép đọc replica; lệnh này khác với thông báo lỗi khi ghi nhầm replica.

### 5.3. Pub/Sub, blocking commands và kết nối dài

Một kết nối Pub/Sub hoặc lệnh blocking như `XREAD BLOCK` có thể bị cắt khi failover. Reconnect thành công không tự khôi phục những thông điệp Pub/Sub đã phát trong thời gian mất kết nối. Ứng dụng phải quản lý việc đăng ký lại, health của consumer, timeout, consumer group, pending entries và cơ chế phát lại phù hợp.

Với connection pool, có thể gặp tình trạng socket còn được ứng dụng giữ nhưng node đã đổi vai trò hoặc mất kết nối. Driver cần xác thực/reconnect theo cơ chế hỗ trợ; tránh giữ riêng `Socket` hoặc một địa chỉ primary đã resolve trong cache ứng dụng rồi bỏ qua discovery của driver.

## 6. DNS, bảo mật và vận hành trong môi trường triển khai

- **DNS/Kubernetes:** địa chỉ pod thay đổi thường xuyên. Sử dụng DNS ổn định và discovery đúng chế độ; kiểm tra JVM DNS cache, thời gian TTL, việc driver resolve lại và khả năng node Cluster công bố địa chỉ truy cập được. Đừng thay thế topology Cluster bằng một Service cân bằng tải ngẫu nhiên giữa các shard.
- **TLS và ACL:** khi node mới được thêm hoặc replica được promote, ứng dụng phải xác thực được với node mới. Đồng bộ chính sách ACL/chứng thư theo quy trình triển khai; kiểm tra CA trust, tên máy/SNI và quyền lệnh cần thiết. Retry kết nối không thể sửa lỗi `WRONGPASS`/`NOAUTH`.
- **Readiness:** trạng thái process “đang chạy” chưa chắc chứng minh mọi shard đều truy cập được. Đặt readiness theo năng lực phục vụ giao dịch thiết yếu, dùng probe có giới hạn thời gian; cân nhắc không biến một lỗi Redis ngắn thành vòng khởi động lại toàn bộ dịch vụ.
- **Rolling deployment:** ứng dụng mới phải nhận đúng cấu hình mode, seed và secret trước khi nhận lưu lượng. Với Cluster, các kết nối đến shard mới đôi khi được mở lazily; có thể warm-up có kiểm soát ở startup để tránh độ trễ ở request đầu tiên.
- **Giám sát:** thu thập reconnect, error/timeout, `MOVED`/`ASK`, thời gian cập nhật topology, tỷ lệ lỗi theo node/shard, độ trễ p95/p99, số lệnh retry, kích thước hàng đợi, replica lag và thời gian dịch vụ phục hồi sau failover.

Các lỗi nên được phân loại để xử lý đúng:

| Tín hiệu | Nghi ngờ chính | Hướng kiểm tra |
|---|---|---|
| `MOVED` lặp lại quá nhiều | Slot map lỗi thời, refresh thất bại hoặc topology liên tục đổi | Driver cluster mode, seed, reachability của node công bố, refresh events. |
| `ASK` tăng khi reshard | Các slot đang migrate | Tiến độ migrate, client hỗ trợ `ASKING` và giới hạn redirect. |
| `READONLY` khi ghi sau failover | Ghi đến node đã bị demote | Sentinel discovery/connection cache, địa chỉ primary hiện tại. |
| `Connection refused`/timeout đến node mới | Sai hostname/IP công bố, ACL mạng, DNS, firewall hoặc node chưa sẵn sàng | Kiểm tra từ mạng ứng dụng đến từng endpoint. |
| `NOAUTH`/`WRONGPASS`, TLS handshake failure | Credentials/certificates không khớp node mới | Quản lý secret, ACL, truststore, SNI và thời hạn chứng chỉ. |
| `CROSSSLOT` sau chuyển từ standalone sang Cluster | Thiết kế đa key trải nhiều slot | Đặt hash tag phù hợp hoặc thay đổi luồng thao tác. |
| `NOSCRIPT` sau promote | Script chưa có trong cache của node mới | Cho phép script manager nạp lại và chạy theo quy tắc an toàn. |

## 7. Diễn tập khi primary hoặc topology thay đổi

Một thiết lập có failover tự động chỉ đáng tin khi **kiểm thử từ góc nhìn ứng dụng**, vì Redis phục hồi vai trò primary không đồng nghĩa request Java đã thành công. Dùng staging có topology, dữ liệu và chính sách kết nối gần sản xuất; không chạy lệnh dừng node hoặc reshard trên production nếu chưa có quy trình thay đổi được duyệt.

| Kịch bản thử nghiệm | Thao tác có kiểm soát | Bằng chứng mong đợi |
|---|---|---|
| Sentinel primary failover | Promote replica bằng quy trình Sentinel đã chuẩn bị trong staging | App phát hiện mất kết nối, discovery lại primary, ghi/đọc tiếp tục; không phải sửa IP thủ công. |
| Redis Cluster primary failover | Chuyển primary của một shard trong staging | Cluster-aware client làm mới slot map, thao tác trên shard đó phục hồi trong thời gian đo được. |
| Cluster resharding | Di chuyển nhóm slot giữa hai primary | `ASK`/`MOVED` được xử lý; không có vòng redirect vô hạn hoặc `CROSSSLOT` ngoài dự kiến. |
| Node thay IP/DNS | Thay endpoint theo mô hình triển khai | Kết nối mới resolve đúng, các node công bố địa chỉ truy cập được. |
| Redis trả lời chậm/mất mạng | Mô phỏng timeout/packet loss có giới hạn | Retry có trần, request timeout theo deadline; không có retry storm hay pool cạn kiệt. |
| Mất kết nối sau khi gửi ghi | Ngắt kết nối đúng cửa sổ phản hồi của `INCR`, `XADD` hoặc thao tác nghiệp vụ | Không nhân đôi tác dụng phụ nhờ cơ chế idempotency/đối chiếu được thiết kế. |

Quy trình kiểm thử:

1. Ghi baseline: topology, mốc primary, thời gian trả lời, tỷ lệ lỗi, backlog Stream, trạng thái replica lag và dữ liệu mẫu.
2. Phát luồng tải có đọc và ghi với **request ID**; ghi nhận lệnh đã gửi, kết quả ứng dụng đã nhận và trạng thái cuối trong Redis.
3. Kích hoạt một thay đổi duy nhất ở staging; quan sát driver log/metrics trong suốt quá trình.
4. Đo **thời gian ngừng phục vụ ở tầng ứng dụng**, số request lỗi, số redirect, thời gian cập nhật topology và độ trễ trước/sau.
5. Đối chiếu dữ liệu: sự kiện trùng, lệnh tăng đếm, bản ghi bị mất, TTL, consumer pending và tính toàn vẹn nghiệp vụ.
6. Kiểm tra ứng dụng phục hồi sau khi đưa node/đường mạng trở lại, không giữ kết nối cũ hỏng hoặc lặp retry không giới hạn.

### Ví dụ diễn giải một lần thử

Một dịch vụ Java lưu session bằng String có TTL 30 phút, Hash giỏ hàng và Stream `orders`. Redis Cluster có ba primary. Khi một primary bị thay thế trong staging:

- Trước thay đổi, client đọc được dữ liệu trên cả ba shard; các lệnh `SET`/`HSET`/`XADD` chạy với thời gian phản hồi ổn định.
- Trong chuyển đổi, một số request timeout hoặc nhận redirect. Driver nhận sơ đồ mới, kết nối đến primary mới và tiếp tục xử lý.
- Những request ghi có trạng thái **không rõ đã thực thi hay chưa** phải được đối chiếu bằng request ID/idempotency; `XADD` không được phát lại mù.
- Sau thay đổi, kiểm tra dữ liệu giỏ hàng, session theo TTL và consumer Stream; số lệnh lỗi và thời gian phục hồi phải đáp ứng SLO đã thống nhất.

Một phép kiểm tra sức khỏe chỉ chạy `PING` đến một seed node sẽ bỏ sót lỗi ở các shard khác. Bài kiểm thử cần tạo truy cập có chủ đích đến những nhóm key thuộc nhiều slot, đồng thời xác minh kết quả ở tầng nghiệp vụ.

## 8. Checklist trước khi đưa cấu hình vào sản xuất

1. Xác định chính xác chế độ Redis: standalone, Sentinel, Cluster hay managed/proxy. Ứng dụng dùng driver tương ứng.
2. Sentinel có nhiều endpoint và master name chính xác; Cluster có seed node đa dạng, slot map và refresh phù hợp.
3. Địa chỉ node được khám phá và trả về qua redirect truy cập được từ mạng ứng dụng; TLS/ACL/DNS hoạt động sau thay primary.
4. Connect timeout, command timeout, retry budget và max redirects hữu hạn; không bật retry mù cho lệnh có tác dụng phụ.
5. Multi-key/Lua/transaction thiết kế đúng hash slot; ứng dụng không giả định replication là đồng bộ tuyệt đối.
6. Monitoring thể hiện số lần reconnect, redirect, lỗi theo shard và thời gian phục hồi; có cảnh báo khi vượt SLO.
7. Đã diễn tập failover/reshard và ghi lại tác động đến dữ liệu String, Hash, Set, Sorted Set, Streams và TTL theo nhu cầu thực tế.

## Tài liệu tham khảo

- [Redis — Sentinel client specification](https://redis.io/docs/latest/develop/reference/sentinel-clients/): khám phá primary, kiểm tra role và tái kết nối.
- [Redis — High availability with Sentinel](https://redis.io/docs/latest/operate/oss_and_stack/management/sentinel/): bầu chọn primary và trạng thái failover.
- [Redis — Cluster specification](https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/): hash slots, `MOVED`, `ASK` và chuyển slot.
- [Redis — Lettuce production usage](https://redis.io/docs/latest/develop/clients/lettuce/produsage/): timeout, topology refresh, DNS và warm-up.
- [Spring Data Redis — Connection modes](https://docs.spring.io/spring-data/redis/reference/redis/connection-modes.html): cấu hình Redis standalone, Sentinel và Cluster.
