# Lựa chọn client Lettuce hoặc Jedis và tích hợp vòng đời trong Spring

## 1. Bối cảnh: vì sao chọn Redis client không chỉ là chọn tên thư viện?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java khám phá các cách truy cập NoSQL: MongoDB cho document, Redis cho key-value, Cassandra cho wide-column và Neo4j cho graph. Ở chương **Java và Redis**, bước đầu tiên là biết **chọn Lettuce hoặc Jedis và tổ chức vòng đời kết nối đúng trong Spring**.

Giả sử một hệ thống đơn hàng có MongoDB là nguồn dữ liệu gốc, còn Redis chứa các bản sao đọc nhanh:

- API lấy thông tin sản phẩm từ Redis trước, khi cache miss thì tải từ MongoDB.
- API đếm lượt truy cập theo cửa sổ thời gian.
- Một tác vụ background ghi cache theo sự kiện <code>ProductUpdated</code>.
- Một hệ thống Spring Boot chạy đồng thời nhiều HTTP request trên nhiều instance.

Ở ứng dụng nhỏ, cả Lettuce và Jedis đều có thể đáp ứng một lệnh đơn giản như <code>GET</code> hoặc <code>SET</code>. Nhưng cách chọn client ảnh hưởng trực tiếp đến **thread safety, connection reuse, blocking, pipeline, pool sizing, failover, shutdown và khả năng quan sát**. Những lỗi như đóng client sau mỗi request, dùng một Jedis connection thô cho nhiều thread hoặc blocking event loop có thể chỉ lộ ra khi tải tăng.

### Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt trách nhiệm của **Redis server**, **client library**, **Spring Data Redis** và **Spring Boot auto-configuration**.
2. So sánh Lettuce với Jedis theo API sync/async/reactive, threading, connection pool, standalone, Sentinel và Cluster.
3. Tạo client trực tiếp bằng Java, thực hiện <code>SET</code>/<code>GET</code> và giải phóng tài nguyên đúng thứ tự.
4. Hiểu vì sao <code>StatefulRedisConnection</code> thông thường của Lettuce có thể chia sẻ cho nhiều thread nhưng <code>Jedis</code> mượn từ pool không được dùng đồng thời ở nhiều thread.
5. Sử dụng <code>StringRedisTemplate</code>, <code>RedisTemplate</code> và <code>RedisConnectionFactory</code> như Spring-managed beans.
6. Cấu hình Redis URI, TLS, ACL, serializer, timeout, pool và cache TTL phù hợp use case.
7. Phân biệt timeout, failover, retry và kết quả ghi **chưa xác định** để tránh duplicate business effects.
8. Viết integration test với Redis thật và Testcontainers, kiểm tra resource leaks, concurrency và cache semantics.
9. Chọn hợp đồng nhất quán phù hợp giữa Redis và MongoDB/Cassandra/Neo4j mà không giả định transaction đa kho.

## 2. Kiến trúc: những tầng nào chịu trách nhiệm điều gì?

~~~mermaid
flowchart TD
    A["HTTP / Scheduled job / Event consumer"] --> B["Service"]
    B --> C["Repository hoặc cache adapter"]
    C --> T["StringRedisTemplate / RedisTemplate"]
    T --> F["RedisConnectionFactory"]
    F --> L["Lettuce hoặc Jedis"]
    L --> P["Connection / pool / topology"]
    P --> R[("Redis standalone / Sentinel / Cluster")]
~~~

Có hai đường sử dụng chủ yếu:

**Đường trực tiếp:** application tạo <code>RedisClient</code> của Lettuce hoặc <code>JedisPool</code>/<code>JedisPooled</code> của Jedis và tự điều phối lifecycle. Cách này hợp lý khi cần một API đặc thù của client, pipeline/stream handling riêng hoặc không dùng Spring Data Redis.

**Đường Spring Data Redis:** application viết code với <code>RedisTemplate</code>, <code>StringRedisTemplate</code>, Spring Cache hoặc repository abstraction; Spring giữ <code>RedisConnectionFactory</code> có backend Lettuce/Jedis. Phần lớn code nghiệp vụ không cần biết driver nằm dưới template là client nào.

| Tầng | Quyết định chính | Không tự bảo đảm |
|---|---|---|
| Redis server | Dữ liệu key-value, TTL, persistence, replication, cluster | ACID transaction với MongoDB |
| Lettuce/Jedis | Kết nối, protocol, API đồng bộ/bất đồng bộ, pool | Dữ liệu không thể mất sau mọi lỗi |
| Spring Data Redis | Template, serialization, transaction support trong Redis, cache integration | Một Redis connection cho mọi business transaction |
| Spring Boot | Cấu hình và vòng đời bean theo dependency/setting | Tự tối ưu pool/timeout cho mọi workload |
| Application | Ownership dữ liệu, key schema, TTL, idempotency, retry | Chính xác chỉ vì gọi <code>SET</code> thành công |

Cần luôn phân biệt **thread-safe client**, **thread-safe connection** và **thread-safe business operation**. Một connection có thể dùng đồng thời để gửi command, nhưng chuỗi “GET → kiểm tra Java → SET” vẫn dễ bị race nếu không có primitive Redis thích hợp.

## 3. Lettuce và Jedis: so sánh có điều kiện

| Tiêu chí | Lettuce | Jedis |
|---|---|---|
| Phong cách API chủ đạo | Sync, async và Reactive Streams | Sync/blocking phổ biến; API/capability mở rộng tùy version |
| Nền tảng I/O | Kiến trúc dựa trên Netty và I/O bất đồng bộ | Client đồng bộ trực quan; pooling cho concurrent calls |
| Kết nối cho lệnh thông thường | <code>StatefulRedisConnection</code> được thiết kế để có thể chia sẻ giữa các thread với điều kiện sử dụng phù hợp | Không chia sẻ một đối tượng <code>Jedis</code> connection thô đồng thời giữa thread |
| Tái sử dụng tài nguyên | <code>RedisClient</code>, connection và <code>ClientResources</code> (nếu cấu hình) | <code>JedisPool</code> hoặc <code>JedisPooled</code> làm chủ quản lý pool |
| Pool có bắt buộc? | Không bắt buộc cho mọi command thông thường; dùng pool khi cần connection độc lập | Pool là lựa chọn tiêu biểu khi nhiều thread cần mượn Jedis connection |
| Lệnh đặc biệt | Cần connection riêng hoặc quản lý riêng cho transaction state, Pub/Sub, blocking command tùy use case | Mượn dedicated connection phù hợp với transaction/Pub/Sub/blocking |
| Spring Data Redis | <code>LettuceConnectionFactory</code> | <code>JedisConnectionFactory</code> |
| Spring Boot tự cấu hình | Thường là lựa chọn mặc định khi dùng starter phù hợp | Thường cần bổ sung dependency và chọn client-type rõ ràng |
| Standalone, Sentinel, Cluster | Có API/cấu hình chuyên biệt | Có API/cấu hình chuyên biệt |
| Quyết định cuối | Khi cần async/reactive, chia sẻ kết nối thông thường, tích hợp Netty | Khi ứng dụng sync và đội ngũ ưu tiên API/pool của Jedis hoặc đã có nền tảng phù hợp |

Bảng trên phản ánh kiểu tích hợp điển hình, **không khẳng định tính năng của tất cả phiên bản luôn giống nhau**. Khi chọn thư viện, kiểm tra driver version, Redis server compatibility, TLS/auth, support Sentinel/Cluster, metrics, timeout và những command thực sự cần dùng.

### 3.1. Không chọn theo tuyên bố “Lettuce luôn nhanh hơn Jedis”

Hiệu năng thay đổi theo kích thước value, số round trip, network, serialization, concurrency, pipelining, Redis server CPU, pool sizing và workload. Một benchmark một thread với key nhỏ không chứng minh p99 của HTTP service nhiều instance.

Hãy bắt đầu từ **mô hình thực thi của ứng dụng**:

- Spring MVC/Servlet đồng bộ: hai client đều có thể phù hợp.
- Reactor/WebFlux/reactive end-to-end: API reactive phù hợp của Lettuce thường dễ tích hợp hơn; không gọi blocking Redis sync trên event loop.
- Worker xử lý job cần nhiều connection độc lập: đánh giá pool, connection ownership và tính năng theo loại lệnh.
- Đã dùng Spring Data Redis: ưu tiên khai báo backend ở cấu hình, viết domain adapter trên <code>RedisOperations</code>/<code>StringRedisTemplate</code> trừ khi có lý do kỹ thuật cần driver trực tiếp.

### 3.2. Phạm vi thread safety thường bị hiểu sai

**Lettuce:** một <code>StatefulRedisConnection</code> thông thường được thiết kế để có thể dùng bởi nhiều thread cho các lệnh thông thường; tuy nhiên transaction <code>MULTI/EXEC</code>, <code>WATCH</code>, các thao tác connection-scoped, blocking commands hoặc Pub/Sub cần phân tích connection ownership riêng. Đừng để hai luồng đan xen trạng thái transaction trên một connection chung.

**Jedis:** một đối tượng <code>Jedis</code> connection mượn từ pool phải được giữ riêng trong thời gian một thread/operation sử dụng rồi trả về pool. Pool có thể được nhiều thread cùng dùng. Trong các bản Jedis mới, abstraction <code>JedisPooled</code> cung cấp API dùng pool; không đồng nhất nó với việc cho nhiều thread gọi trên **cùng một Jedis connection thô**.

**Spring Data Redis:** <code>RedisTemplate</code> có thể chia sẻ sau khi cấu hình, nhưng một <code>RedisConnection</code> lấy từ factory không nên được giữ trong singleton rồi truyền đồng thời qua nhiều thread. Template quản lý cách mượn, bind và giải phóng connection theo operation/transaction tương ứng.

## 4. Chuẩn bị dependency Java

### 4.1. Dùng Lettuce trực tiếp

Maven minh họa:

~~~xml
<dependency>
  <groupId>io.lettuce</groupId>
  <artifactId>lettuce-core</artifactId>
  <version>6.5.0.RELEASE</version>
</dependency>
~~~

Gradle:

~~~groovy
dependencies {
    implementation("io.lettuce:lettuce-core:6.5.0.RELEASE")
}
~~~

Version chỉ là **ví dụ thuộc dòng Lettuce 6.x**, không phải khẳng định bản mới nhất. Chọn bản tương thích Java, Netty và Redis server; theo dependency management/BOM nếu dùng Spring Boot.

### 4.2. Dùng Jedis trực tiếp

~~~xml
<dependency>
  <groupId>redis.clients</groupId>
  <artifactId>jedis</artifactId>
  <version>5.2.0</version>
</dependency>
~~~

~~~groovy
dependencies {
    implementation("redis.clients:jedis:5.2.0")
}
~~~

Đây cũng chỉ là ví dụ phiên bản; có khác biệt API giữa Jedis cũ, JedisPooled và UnifiedJedis ở các dòng phát hành. Không copy API của bản cũ vào bản mới mà không đối chiếu dependency và Javadoc của bản đang dùng.

### 4.3. Trong Spring Boot dùng Spring Data Redis

~~~xml
<dependency>
  <groupId>org.springframework.boot</groupId>
  <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
~~~

Starter thường kéo theo Lettuce và Spring Data Redis với các phiên bản được quản lý. Nếu muốn Jedis, cần bổ sung dependency Jedis và chọn backend tương ứng; không cần đưa cả hai driver vào service nếu không dùng.

### 4.4. Mỗi bài code thuộc một đường tích hợp

Nếu code dùng <code>RedisClient</code> và <code>RedisCommands</code>, đó là Lettuce trực tiếp. Nếu code dùng <code>JedisPool</code>, đó là Jedis trực tiếp. Nếu code dùng <code>StringRedisTemplate</code>, Spring Data quyết định backend thông qua factory. Không import lẫn kiểu operation của hai client vào một repository rồi cho rằng có thể cast qua lại.

## 5. URI, TLS, Redis ACL và cấu hình truy cập

Các dạng endpoint minh họa:

~~~text
redis://localhost:6379
redis://app_user:REDACTED@redis.internal:6379/0
rediss://app_user:REDACTED@redis.internal:6380/0
~~~

<code>redis://</code> thường chỉ kết nối TCP không dùng TLS; <code>rediss://</code> biểu thị kết nối TLS ở những client hỗ trợ cú pháp này. Cần kiểm tra cipher, CA trust, hostname verification và network policy. Không tắt certificate verification để xử lý lỗi production.

Redis phiên bản hỗ trợ ACL có username/password. Để quản lý secret an toàn:

- Dùng secret manager hoặc biến môi trường được kiểm soát.
- Không in nguyên URI có mật khẩu trong log.
- Nếu secret có ký tự đặc biệt trong URI, encode đúng theo quy tắc URI.
- Cấp đúng quyền command và key patterns cho từng dịch vụ.
- Tách môi trường dev/staging/prod, không để container test vô tình truy cập Redis production.
- Chọn database index phù hợp với deployment; Redis Cluster có giới hạn và cách tổ chức logical database khác standalone, không mặc định <code>/1</code> dùng được trong mọi cluster.

Không giả định Redis xác thực thành công nghĩa là mọi command/keys đều được phép. <code>AUTH</code>/<code>HELLO</code> và quyền thực hiện <code>SET</code>, <code>SCAN</code>, <code>FLUSHDB</code> là các vấn đề khác nhau. Tài khoản ứng dụng bình thường không nên có quyền chạy command phá hủy toàn database.

## 6. Lettuce trực tiếp: client, connection và commands

Lettuce có ba tầng quan trọng:

~~~text
RedisClient
  -> StatefulRedisConnection<K,V>
       -> RedisCommands<K,V>     sync()
       -> RedisAsyncCommands<K,V> async()
       -> RedisReactiveCommands<K,V> reactive()
~~~

Ví dụ một chương trình Java đồng bộ:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class LettuceHello {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create("redis://localhost:6379");

        try (StatefulRedisConnection<String, String> connection =
                     client.connect()) {

            RedisCommands<String, String> redis =
                    connection.sync();

            redis.set("demo:welcome", "hello");
            String value = redis.get("demo:welcome");

            System.out.println(value);
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ở đây <code>RedisClient</code> quản lý cấu hình và tài nguyên, <code>StatefulRedisConnection</code> là kết nối đã mở tới Redis, còn <code>sync()</code> cung cấp facade lệnh đồng bộ. Gọi <code>connection.close()</code> (qua try-with-resources) trước khi <code>client.shutdown()</code> tránh rò rỉ tài nguyên.

### 6.1. Vì sao không tạo RedisClient trong mỗi HTTP request?

Một RedisClient mới có thể tạo Netty resources, timer, connection, handshake và cơ chế reconnect mới. Với hàng nghìn request, cách này gây quá tải, tăng latency và khó shutdown an toàn. Thông thường nên tạo một client theo lifecycle application và quản lý các connection cần thiết theo use case.

### 6.2. Một StatefulRedisConnection thường có thể dùng chung

Với command GET/SET thông thường, Lettuce connection được thiết kế để có thể được nhiều thread dùng đồng thời; các lời gọi đồng bộ sẽ chờ kết quả riêng. Tuy nhiên:

- Không dùng một shared connection cho các thao tác có **trạng thái per-connection** như <code>MULTI</code>/<code>EXEC</code>/<code>WATCH</code> khi nhiều thread có thể đan xen.
- Không để blocking command giữ connection chung làm nghẽn luồng thao tác khác.
- Không dùng chung kết nối Pub/Sub/transaction/long-running stream listener theo giả định mọi API đều như GET.
- Không biến concurrency của connection thành bảo đảm atomicity cho chuỗi GET-then-SET ở Java.

### 6.3. Sync, async và reactive

Đồng bộ:

~~~java
String value = connection.sync().get("cache:product:P-101");
~~~

Bất đồng bộ:

~~~java
import io.lettuce.core.RedisFuture;
import java.util.concurrent.TimeUnit;

RedisFuture<String> result =
        connection.async().get("cache:product:P-101");

// Minh họa đợi có giới hạn. Trong code async thực,
// nên compose callback/future thay vì block trên event loop.
String value = result.get(2, TimeUnit.SECONDS);
~~~

Reactive:

~~~java
import reactor.core.publisher.Mono;

Mono<String> value =
        connection.reactive().get("cache:product:P-101");
~~~

Đoạn reactive giả định dependency Reactor phù hợp và connection còn sống tới khi subscription hoàn tất. API reactive không tự xử lý backpressure bên ngoài hoặc làm business flow chính xác nếu upstream/downstream đang blocking.

**Cảnh báo quan trọng:** một lời gọi <code>future.get()</code> hoặc <code>sync().get()</code> block thread hiện tại. Không gọi nó trên chính Netty event-loop hoặc thread reactor event loop rồi kỳ vọng service vẫn non-blocking.

## 7. Jedis trực tiếp: mượn connection từ pool

Với Jedis truyền thống, một đối tượng <code>Jedis</code> kết nối không nên được chia sẻ đồng thời giữa các thread. Dùng <code>JedisPool</code> cho nhiều worker:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public class JedisHello {
    public static void main(String[] args) {
        try (JedisPool pool = new JedisPool(
                "localhost", 6379)) {

            try (Jedis jedis = pool.getResource()) {
                jedis.set("demo:welcome", "hello");
                String value = jedis.get("demo:welcome");
                System.out.println(value);
            } // Trả resource về pool.
        } // Đóng pool khi chương trình kết thúc.
    }
}
~~~

Trong service web, <code>JedisPool</code> sống cho toàn application, còn mỗi operation dùng <code>try-with-resources</code> để mượn và trả connection. Một request không được gọi <code>pool.close()</code> khi còn các request khác cần pool.

### 7.1. JedisPooled

Các dòng Jedis mới cung cấp abstraction như <code>JedisPooled</code> để thao tác qua pool:

~~~java
import redis.clients.jedis.JedisPooled;

public class JedisPooledHello {
    public static void main(String[] args) {
        try (JedisPooled redis =
                     new JedisPooled("localhost", 6379)) {
            redis.set("demo:welcome", "hello");
            System.out.println(redis.get("demo:welcome"));
        }
    }
}
~~~

Cần xác nhận constructor, URI/auth/TLS, timeout và cách đóng của **phiên bản Jedis cụ thể**. Không nhầm <code>JedisPooled</code> có thể chia sẻ với <code>Jedis</code> connection thô có thể chia sẻ: chính abstraction pool chịu trách nhiệm cấp connection riêng cho từng thao tác.

### 7.2. Pitfall: giữ Jedis resource trong singleton

~~~java
// ANTI-PATTERN: nhiều request cùng dùng raw Jedis instance.
class UnsafeCache {
    private final Jedis jedis;

    UnsafeCache(JedisPool pool) {
        this.jedis = pool.getResource();
    }

    String get(String key) {
        return jedis.get(key);
    }
}
~~~

Class này giữ một Jedis resource rất lâu, không trả connection về pool và có nguy cơ nhiều thread dùng đồng thời. Đúng hơn là inject pool, rồi mượn resource ngay trong phương thức:

~~~java
class JedisCache {
    private final JedisPool pool;

    JedisCache(JedisPool pool) {
        this.pool = pool;
    }

    String get(String key) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.get(key);
        }
    }
}
~~~

Khi pool bão hòa, thread có thể chờ checkout connection hoặc nhận lỗi theo timeout/pool policy. Pool càng lớn không phải càng tốt: Redis server có giới hạn kết nối, CPU và mức concurrency chấp nhận được.

## 8. Thứ tự sở hữu và đóng tài nguyên (resource ownership)

Trước khi tạo bean, cần trả lời **ai tạo tài nguyên, ai đóng và khi nào**.

| Kiểu tích hợp | Tài nguyên sở hữu lâu dài | Mỗi request làm gì? | Khi shutdown |
|---|---|---|---|
| Lettuce trực tiếp, kết nối thông thường chia sẻ | Một RedisClient và connection có vòng đời rõ | Gọi facade sync/async/reactive phù hợp | Đóng connection, sau đó shutdown client |
| Lettuce với pool connection đặc thù | RedisClient + pool/connection provider | Mượn và trả connection chuyên dụng | Dừng nhận traffic, đóng connection/pool, shutdown client |
| JedisPool trực tiếp | Một JedisPool | Mượn Jedis trong try-with-resources rồi trả lại | Đóng pool khi mọi worker đã dừng |
| JedisPooled | Một JedisPooled bean | Gọi API qua abstraction có pool | Đóng abstraction/pool ở application shutdown |
| Spring Data Redis | RedisConnectionFactory + templates và driver backend | Inject StringRedisTemplate/RedisTemplate; template quản lý connection | Spring đóng các bean do container sở hữu |

Một nguyên tắc: **các tài nguyên có ownership khác nhau thì không được đóng thay nhau**. Repository không đóng <code>RedisConnectionFactory</code>; một request không shutdown RedisClient singleton; một worker Jedis không giữ raw Jedis resource mãi sau khi method đã trả.

### 8.1. Vòng đời ở startup

~~~mermaid
sequenceDiagram
    participant Spring as Spring application
    participant Client as Client / factory
    participant Pool as Connection or pool
    participant Redis as Redis server

    Spring->>Client: Khởi tạo bean
    Client->>Pool: Tạo hoặc chuẩn bị resource
    Spring->>Client: Inject vào adapter
    Spring->>Client: Thực hiện command / health check
    Client->>Redis: PING hoặc GET
    Redis-->>Client: Kết quả hoặc lỗi
    Spring->>Spring: Chấp nhận traffic khi readiness đạt
~~~

Việc **tạo bean** không chứng minh mạng Redis reachable. Lệnh PING hoặc thao tác đọc/ghi thực mới kiểm tra đường kết nối và ACL tương ứng. PING thành công vẫn không chứng minh quyền ghi key, TTL hay failover behavior như mong đợi.

### 8.2. Vòng đời ở shutdown

~~~text
1. Đánh dấu service không còn nhận traffic mới
2. Đợi request/consumer đang chạy thoát theo deadline
3. Đóng kết nối/worker đặc biệt như Pub/Sub, stream reader
4. Trả các connection Jedis mượn từ pool
5. Đóng pool / Lettuce connection theo owner
6. Shutdown RedisClient và các ClientResources riêng nếu owned
7. Kết thúc process
~~~

Nếu tự tạo <code>ClientResources</code> Lettuce rồi truyền vào nhiều RedisClient, phải phân biệt owner để không shutdown resource chia sẻ khi một client khác còn sử dụng. Các tài nguyên do Spring quản lý thường được đóng qua bean destruction callback, không cần repository gọi thủ công.

## 9. Tích hợp Lettuce trực tiếp bằng Spring bean

Ví dụ dành cho ứng dụng muốn dùng API Lettuce **trực tiếp**, thay vì chỉ dùng RedisTemplate. Với Spring Boot 3.x, có thể khai báo configuration properties cho URI (ví dụ tên <code>app.redis.uri</code> được cung cấp từ cấu hình an toàn):

~~~java
import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "app.redis")
public record RedisAccessProperties(String uri) {}
~~~

Trong ví dụ thực, nên thêm validation và cơ chế secret management phù hợp. Bean setup:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(RedisAccessProperties.class)
public class NativeLettuceConfig {

    @Bean(destroyMethod = "shutdown")
    RedisClient nativeRedisClient(RedisAccessProperties props) {
        return RedisClient.create(props.uri());
    }

    @Bean(destroyMethod = "close")
    StatefulRedisConnection<String, String> nativeRedisConnection(
            RedisClient nativeRedisClient) {
        return nativeRedisClient.connect();
    }
}
~~~

Cách này tạo một <code>RedisClient</code> và một connection theo vòng đời Spring; khi context đóng, Spring gọi destruction callbacks theo thứ tự phụ thuộc bean thông thường. Đừng gọi <code>nativeRedisClient.shutdown()</code> trong từng request.

Nếu cùng lúc Spring Boot cũng tạo <code>LettuceConnectionFactory</code> cho RedisTemplate, có thể tồn tại **hai bộ client/connection resources**. Cần cân nhắc tái sử dụng Spring Data hoặc tách đường truy cập trực tiếp có chủ đích, tránh lãng phí connection mà không nhận biết.

### 9.1. Adapter dùng connection bean

~~~java
import io.lettuce.core.api.StatefulRedisConnection;
import org.springframework.stereotype.Repository;

@Repository
public final class LettuceCounterAdapter {
    private final StatefulRedisConnection<String, String> connection;

    public LettuceCounterAdapter(
            StatefulRedisConnection<String, String> connection) {
        this.connection = connection;
    }

    public long increment(String key) {
        return connection.sync().incr(key);
    }
}
~~~

Đây là command atomic trên **một key Redis** theo ngữ nghĩa Redis, nhưng không idempotent dưới retry sau timeout. Vì ứng dụng có thể nhận lỗi sau khi server đã tăng, một sự kiện có thể bị đếm hai lần nếu caller retry mà không có operation ID/deduplication.

Không dùng connection chung cho transaction state <code>MULTI/EXEC</code> giữa các thread; nên tách connection được sở hữu riêng khi cần các chuỗi connection-scoped.

### 9.2. Cấu hình JedisPool bean thủ công

Nếu chọn **Jedis trực tiếp**, có thể để Spring sở hữu pool:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import redis.clients.jedis.JedisPool;

@Configuration
public class NativeJedisConfig {

    @Bean(destroyMethod = "close")
    JedisPool nativeJedisPool() {
        return new JedisPool("localhost", 6379);
    }
}
~~~

Host/port ở đây là **local demo**; production phải lấy từ configuration/secret, có TLS/ACL/timeouts/pool tuning và topology tương ứng. Repository inject pool, mượn Jedis trong mỗi phương thức và trả về bằng try-with-resources.

Không tạo bean Lettuce native và Jedis native đồng thời chỉ để “dự phòng” nếu không có use case thật; điều đó có thể tạo connection pools dư thừa và nhiều cấu hình security bị lệch.

## 10. Spring Data Redis: ưu tiên abstraction khi nghiệp vụ không cần API riêng

Trong một ứng dụng Spring Boot dùng <code>spring-boot-starter-data-redis</code>, Spring thường cấu hình <code>RedisConnectionFactory</code> và các template khi có dependency phù hợp.

Các interface và lớp chính:

| Spring Data Redis | Vai trò |
|---|---|
| <code>RedisConnectionFactory</code> | Cấp connection theo driver backend |
| <code>LettuceConnectionFactory</code> | Backend Lettuce |
| <code>JedisConnectionFactory</code> | Backend Jedis |
| <code>StringRedisTemplate</code> | RedisTemplate chuyên key/value dạng chuỗi |
| <code>RedisTemplate&lt;K,V&gt;</code> | Redis operations với serializers do application chọn |
| <code>ValueOperations</code> | GET/SET, increment, compare-and-set qua API phù hợp |
| <code>HashOperations</code> | Truy cập Redis hashes |
| <code>ListOperations</code> | List push/pop |
| <code>SetOperations</code> | Redis set membership |
| <code>ZSetOperations</code> | Redis sorted set |
| <code>RedisCacheManager</code> | Spring Cache abstraction với Redis backend |

### 10.1. StringRedisTemplate: một lựa chọn dễ kiểm soát

~~~java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Repository;

import java.time.Duration;

@Repository
public final class ProductCacheAdapter {
    private final StringRedisTemplate redis;

    public ProductCacheAdapter(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void put(String id, String json) {
        redis.opsForValue().set(
                "catalog:v1:product:" + id,
                json,
                Duration.ofMinutes(5));
    }

    public String findJson(String id) {
        return redis.opsForValue().get(
                "catalog:v1:product:" + id);
    }

    public void evict(String id) {
        redis.delete("catalog:v1:product:" + id);
    }
}
~~~

Ví dụ lưu **JSON string đã được serialize ở lớp khác**. StringRedisTemplate dùng serializers chuỗi thích hợp, giúp key/value dễ quan sát bằng Redis CLI hơn so với Java native serialization mặc định của một số cấu hình RedisTemplate.

Khi cache miss, <code>get()</code> trả null. Nhưng timeout, authentication error hoặc network failure không nên bị bắt bừa thành null nếu nghiệp vụ cần phân biệt **cache miss bình thường** với **Redis unavailable**.

### 10.2. Spring Data template có thể chia sẻ giữa nhiều thread

<code>StringRedisTemplate</code> và <code>RedisTemplate</code> có thể được dùng chung sau khi cấu hình; chúng điều phối connection qua factory. Tuy nhiên, **không giữ một <code>RedisConnection</code> low-level vào singleton** rồi chia sẻ trên nhiều thread.

Đặc biệt, <code>LettuceConnectionFactory</code> có chính sách chia sẻ native Lettuce connection cho các thao tác non-blocking thông thường tùy cấu hình; với blocking/transaction commands hoặc pooling, Spring Data có những đường xử lý riêng. Không suy từ khả năng chia sẻ native connection của Lettuce rằng mọi Spring RedisConnection đều an toàn để dùng đồng thời.

### 10.3. RedisTemplate và serializers

Nếu dùng <code>RedisTemplate&lt;String, Object&gt;</code>, phải chọn serializers cho **key, value, hash key và hash value**. Java native serialization có thể khó tương thích, khó xem bằng redis-cli, có rủi ro khi schema thay đổi và không nên dùng cho dữ liệu không đáng tin cậy mà thiếu chính sách bảo mật phù hợp.

Một mẫu đơn giản là dùng <code>StringRedisTemplate</code> và <code>ObjectMapper</code> **được cấu hình rõ ràng** ở adapter:

~~~java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.data.redis.core.StringRedisTemplate;
import java.time.Duration;

record ProductView(String id, String name, long priceCents) {}

final class JsonProductCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper mapper;

    JsonProductCache(StringRedisTemplate redis, ObjectMapper mapper) {
        this.redis = redis;
        this.mapper = mapper;
    }

    void put(ProductView value) throws Exception {
        String json = mapper.writeValueAsString(value);
        redis.opsForValue().set(
                "catalog:v1:product:" + value.id(),
                json,
                Duration.ofMinutes(5));
    }

    ProductView find(String id) throws Exception {
        String json = redis.opsForValue().get(
                "catalog:v1:product:" + id);
        if (json == null) {
            return null;
        }
        return mapper.readValue(json, ProductView.class);
    }
}
~~~

Trong production, phân biệt exception do lỗi Redis với lỗi parse JSON, và chọn cách xử lý phù hợp. Đặt schema version trong key hoặc payload; không cho client gửi class name để Jackson deserialize thành kiểu bất kỳ. Tránh cấu hình polymorphic default typing không giới hạn trên dữ liệu đến từ nguồn không tin cậy.

## 11. Spring Boot chọn Lettuce hoặc Jedis

Ví dụ cấu hình Spring Boot 3.x dùng Lettuce:

~~~yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: localhost
      port: 6379
      connect-timeout: 2s
      timeout: 2s
~~~

Ví dụ chuyển backend sang Jedis nếu đã bổ sung dependency tương ứng:

~~~yaml
spring:
  data:
    redis:
      client-type: jedis
      host: localhost
      port: 6379
      connect-timeout: 2s
      timeout: 2s
~~~

Các key này là ví dụ cho Spring Boot 3.x; khi dùng Boot major khác, phải kiểm tra tên property và precedence của URI/host/port, các cấu hình Sentinel/Cluster và TLS. **Chuyển client-type không đổi ngữ nghĩa Redis server**, nhưng có thể thay đổi pool, timeout, metrics và hành vi connection.

### 11.1. Vì sao thường không cần tự khai báo LettuceConnectionFactory?

Nếu Spring Boot đã auto-configure đúng factory, việc khai báo thêm một factory không chủ đích có thể khiến auto-configuration back off, tạo hai factory, sai template injection hoặc mất setting từ application configuration. Trước khi tự tạo factory, kiểm tra use case cần customizer/pool/SSL đặc biệt hay không.

Khi tự khai báo Spring bean:

- Spring quản lý lifecycle, init/destroy callbacks.
- Chỉ một factory được chọn cho các template trừ khi cần multiple Redis connections có qualifier rõ.
- Các test phải dùng factory của test environment, không vô tình nối prod.
- Không gọi <code>destroy()</code> hay <code>shutdown()</code> của factory trong business method.

### 11.2. Khi ứng dụng cần nhiều Redis endpoints

Ví dụ một Redis dùng cache và một Redis khác dùng counter nghiệp vụ. Có thể cấu hình **hai connection factories và hai template có tên/qualifier riêng**, cùng key namespace, serializer, TTL và health check riêng. Không để <code>@Primary</code> tình cờ định tuyến một repository sang endpoint sai.

Nếu chỉ có một Redis deployment, tránh phức tạp hóa bằng nhiều factory không cần thiết. Đa endpoint không tự tạo transaction chung hay bảo đảm cross-Redis consistency.

## 12. Kết nối pool và lựa chọn cấu hình phù hợp workload

### 12.1. Vì sao Jedis thường cần pool?

Một raw Jedis connection không nên được nhiều thread sử dụng đồng thời. Khi một service có nhiều HTTP worker, pool cho phép mỗi operation mượn connection riêng, rồi trả lại. Pool quản lý giới hạn concurrent connections và thời gian chờ.

Các khái niệm pool:

| Thông số | Ý nghĩa | Rủi ro khi đặt sai |
|---|---|---|
| maxTotal / max-active | Số connection tối đa được cấp cùng lúc | Quá thấp gây chờ; quá cao làm quá tải Redis |
| maxIdle | Số connection idle có thể giữ | Quá lớn lãng phí tài nguyên |
| minIdle | Số connection idle tối thiểu duy trì theo chính sách | Quá cao giữ connection không cần |
| maxWait / max-wait | Thời gian đợi lấy connection | Quá dài tăng p99 request; quá ngắn báo lỗi khi burst |
| Test on borrow / validation | Kiểm tra connection trước khi dùng trong những cấu hình áp dụng | Validation quá nặng tăng latency |
| Close resource | Trả Jedis connection về pool | Rò rỉ dẫn tới cạn pool |

Pool là cơ chế quản lý tài nguyên, không thay Redis retry, server capacity hoặc bảo đảm dữ liệu.

### 12.2. Lettuce có cần pool không?

Không phải lúc nào cũng cần. Đối với lệnh GET/SET thông thường, một Lettuce StatefulRedisConnection có thể xử lý lệnh của nhiều thread, với kiến trúc I/O non-blocking bên dưới. Tuy nhiên pool có thể hợp lý nếu:

- Dùng transaction/watch có trạng thái per-connection.
- Có blocking commands hoặc luồng subscriber/stream consumer chuyên dụng.
- Cần giới hạn concurrency hoặc các connection với cấu hình/ACL khác nhau.
- Spring Data Redis chọn pooling vì yêu cầu cụ thể.

Không bật pool Lettuce chỉ vì “Jedis cũng có pool” rồi cho rằng hiệu năng chắc chắn tăng. Pool tạo thêm tài nguyên và thời gian checkout; đo throughput, latency p95/p99 và connection usage.

### 12.3. Spring Boot pool configuration minh họa

Nếu sử dụng Lettuce pooling với dependency Commons Pool 2 phù hợp:

~~~yaml
spring:
  data:
    redis:
      client-type: lettuce
      lettuce:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 0
          max-wait: 2s
~~~

Giá trị chỉ để thảo luận. Việc tính max-active phải xét **số pod, số worker, loại command và số Redis node**. 20 pod × 16 connections không tự có nghĩa hệ thống chỉ mở đúng 320 socket trong mọi topology, vì còn kết nối quản lý/failover/cluster và pool theo loại node.

### 12.4. Pool saturation và backpressure

Nếu Redis chậm, mỗi request giữ connection lâu hơn, pool checkout wait tăng, nhiều request đợi và p99 xấu đi. Tăng pool quá mạnh có thể đẩy nhiều concurrent commands vào Redis làm server càng chậm.

Đôi khi biện pháp tốt là:

- Giảm query/command time hoặc gộp round trips.
- Dùng caching hợp lý và TTL.
- Đặt bounded concurrency, bulkhead/circuit breaker hoặc fail-fast khi cache optional.
- Tối ưu Redis workload, key size, pipeline và server capacity.
- Đo pool wait và Redis latency thay vì chỉ tăng maxTotal.

## 13. Timeout: không phải mọi timeout là một

| Timeout / giới hạn | Giai đoạn | Điều cần hiểu |
|---|---|---|
| TCP connect timeout | Thiết lập kết nối | Không bao phủ thời gian lệnh đã gửi |
| Redis command timeout | Đợi phản hồi lệnh | Có thể timeout khi server đã thực thi |
| Pool max-wait | Chờ checkout connection | Không phải server command timeout |
| Sentinel/Cluster topology timeout | Tìm node/failover/redirect | Không phải transaction deadline |
| HTTP request deadline | Tổng thời gian còn lại của client | Cần phân bổ budget cho Redis + source DB |
| Application retry budget | Số lần thử và backoff | Có thể nhân tổng thời gian khi có retry nhiều tầng |

Ví dụ: Redis command timeout sau 2 giây không chứng minh <code>INCR</code> không xảy ra. Nếu lệnh đã gửi đến Redis và response mất, client không chắc kết quả. Tự retry <code>INCR</code> có thể cộng hai lần.

### 13.1. Redis GET và cache optional

Khi Redis dùng thuần cache, lỗi đọc có thể cho phép **fallback** sang MongoDB theo hợp đồng, nhưng:

- Phải giới hạn tải fallback để tránh cache stampede.
- Không được nuốt mọi lỗi rồi báo “cache miss” trong observability.
- Tách metric cache miss bình thường và Redis unavailable.
- Với API quan trọng, deadline tổng và tải của MongoDB phải được bảo vệ.

### 13.2. Redis chứa dữ liệu authoritative

Nếu Redis là nguồn dữ liệu duy nhất cho một tính năng, fallback “không có giá trị” có thể mất dữ liệu nghiệp vụ. Khi đó cần chiến lược durability, backup, replication, idempotency và xử lý lỗi khác với một cache có thể tạo lại. Quyết định phải xuất phát từ **vai trò của dữ liệu**, không từ tên công nghệ.

### 13.3. Retry không được vô hạn

Retry có thể hữu ích khi lỗi kết nối tạm thời, nhưng cần backoff, jitter, deadline và budget. Không cho Spring Retry, Redis driver, HTTP client và event consumer cùng retry không giới hạn vì các tầng đó có thể nhân số lần thực thi và làm tình trạng overload nặng thêm.

Cần phân biệt lệnh **read-only/idempotent** như GET, SET cùng giá trị với TTL/điều kiện có thể có tác dụng phụ, và lệnh **không idempotent** như INCR, LPUSH, XADD (nếu ID không ổn định). Khi có kết quả chưa xác định, cần operation ID hoặc thiết kế đối soát.

## 14. Redis topology: standalone, Sentinel và Cluster

### 14.1. Standalone

Redis một node phù hợp dev hoặc dịch vụ được chấp nhận rủi ro tương ứng. Một node duy nhất là điểm lỗi nếu không có replication/backup/recovery plan. Spring Boot cấu hình host/port đơn giản thường nhắm tới mode này.

### 14.2. Sentinel

Sentinel giám sát primary/replicas và hỗ trợ phát hiện/failover trong cấu hình phù hợp. Client phải biết Sentinel endpoints, master name và cơ chế refresh master endpoint, thay vì cố gắng giữ IP primary cũ sau failover.

Ví dụ cấu hình Boot cho một môi trường Sentinel:

~~~yaml
spring:
  data:
    redis:
      client-type: lettuce
      sentinel:
        master: mymaster
        nodes: sentinel-a:26379,sentinel-b:26379,sentinel-c:26379
~~~

Trong môi trường thật, xác thực Redis và Sentinel có thể khác nhau. Không mặc định một mật khẩu Redis đủ cho mọi endpoint; TLS/firewall và placement các Sentinel node cũng cần kiểm tra.

### 14.3. Redis Cluster

Redis Cluster phân vùng key theo hash slots, cho phép scale/shard nhưng có giới hạn với multi-key commands, transaction và scripts. Client cần hiểu topology, redirect <code>MOVED</code>/<code>ASK</code> và khả năng cập nhật địa chỉ node.

Ví dụ cấu hình Boot:

~~~yaml
spring:
  data:
    redis:
      client-type: lettuce
      cluster:
        nodes: redis-a:6379,redis-b:6379,redis-c:6379
        max-redirects: 5
~~~

Chỉ sử dụng một trong các cấu hình standalone/Sentinel/Cluster theo topology thật. Đừng gộp lẫn Sentinel và Cluster dưới một giả định failover giống nhau.

### 14.4. Hash tags trong Redis Cluster

Các key có hash tag giống nhau, ví dụ:

~~~text
cart:{cust-01}:items
cart:{cust-01}:version
cart:{cust-01}:updatedAt
~~~

có thể được đặt vào cùng hash slot để hỗ trợ một số thao tác multi-key hợp lệ. Nhưng điều này không tự tạo distributed transaction, và gom quá nhiều key vào một slot có thể gây hotspot. Không khuyến khích dùng hash tag một cách máy móc cho mọi key.

### 14.5. Failover và dữ liệu đang ghi

Redis replication thường bất đồng bộ; ngay cả khi client nhận ACK từ primary, một failover có thể khiến dữ liệu chưa đến replica được chọn bị mất theo failure model. Không suy từ “client tự reconnect” rằng mọi ghi đã xác nhận sẽ survive failover.

Lettuce/Jedis có cơ chế xử lý connection và topology theo chế độ tương ứng; vẫn phải test network partition, failover, retry và unknown outcome với cấu hình Redis thực tế.

## 15. Key schema, TTL và serialization là hợp đồng ứng dụng

Một Redis key không có schema bắt buộc từ server, nhưng application vẫn cần schema **ổn định và có version**:

~~~text
catalog:v1:product:P-101
order-view:v2:tenant-a:ord-1001
rate-limit:v1:tenant-a:login:hashed-client
session:v1:opaque-session-id
~~~

Không đặt email/password/access token thô trong key; key có thể xuất hiện trong log, dashboard và công cụ vận hành. Nếu nhận ID từ input, kiểm tra hợp lệ và giới hạn chiều dài.

### 15.1. Key naming và tenant isolation

Một key <code>order-view:ord-1001</code> thiếu tenant có thể va chạm hoặc lộ dữ liệu nếu ID không duy nhất toàn cục. Dùng namespace tenant từ **identity đáng tin**, không lấy từ tham số do người dùng tự gửi. Chỉ đặt tenant trong key không thay authorization của endpoint.

### 15.2. TTL phải được chọn theo khả năng chấp nhận stale

~~~java
redis.opsForValue().set(
        "catalog:v1:product:P-101",
        json,
        Duration.ofMinutes(5));
~~~

TTL làm key có thể biến mất theo cơ chế Redis. Nó **không chứng minh** dữ liệu gốc đã bị xóa; chỉ là chính sách cache. Nếu TTL hết ngay khi request tới, có thể cache miss và cần fallback. Nếu Redis có eviction policy khi gần giới hạn memory, key có thể bị xóa **trước TTL**.

Nếu nghiệp vụ yêu cầu token hết hạn chính xác, API cần tự kiểm tra <code>expiresAt</code>, không chỉ dựa vào Redis TTL/eviction như bằng chứng cho mọi kịch bản bảo mật.

### 15.3. Không đánh đổi schema version để “đọc được object Java”

Key phiên bản <code>catalog:v1</code> cho phép triển khai schema mới bên cạnh key cũ, giảm rủi ro parse payload không tương thích. Với JSON, nên có hợp đồng field, kiểu tiền, timestamp và null/missing. Với JDK serialization, class evolution/serialVersionUID và nguy cơ deserialize dữ liệu không tin cậy khiến vận hành khó hơn.

### 15.4. Serializer giữa các service phải nhất quán

Nếu service A ghi key bằng <code>StringRedisTemplate</code> và service B dùng RedisTemplate với JDK serializer mặc định, B có thể không đọc được A dù cả hai đều gọi <code>GET</code>. Tương tự hash field serializer và key serializer phải tương thích. Đừng chỉ kiểm tra command success; test **đọc–ghi vòng tròn giữa chính các adapter sẽ sử dụng dữ liệu**.

## 16. Spring Cache abstraction và vòng đời cache

Với tính năng cache đơn giản, Spring Cache cho phép application không viết trực tiếp mọi Redis GET/SET.

~~~java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CatalogService {
    private final ProductSource source;

    public CatalogService(ProductSource source) {
        this.source = source;
    }

    @Cacheable(cacheNames = "catalog-v1", key = "#productId")
    public ProductView find(String productId) {
        return source.fetchProduct(productId);
    }
}
~~~

Muốn annotation hoạt động, cần bật caching, cấu hình một CacheManager phù hợp và đảm bảo Spring AOP proxy áp dụng với lời gọi qua Spring bean (self-invocation có thể bypass proxy).

~~~java
import org.springframework.cache.annotation.EnableCaching;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableCaching
class CacheConfiguration {}
~~~

TTL có thể được cấu hình qua <code>RedisCacheManager</code>:

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.cache.RedisCacheConfiguration;
import org.springframework.data.redis.cache.RedisCacheManager;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import java.time.Duration;

@Configuration
class RedisCacheManagerConfig {

    @Bean
    RedisCacheManager cacheManager(
            RedisConnectionFactory factory) {

        RedisCacheConfiguration defaults =
                RedisCacheConfiguration.defaultCacheConfig()
                    .entryTtl(Duration.ofMinutes(5))
                    .disableCachingNullValues();

        return RedisCacheManager.builder(factory)
                .cacheDefaults(defaults)
                .build();
    }
}
~~~

Đây là cấu hình đơn giản; serializer của cache value, key prefix, null caching, per-cache TTL, transaction awareness và failover phải được chọn rõ cho production.

### 16.1. Hành vi @Cacheable không tự nhất quán với MongoDB

Nếu nguồn sản phẩm là MongoDB và một service cập nhật sản phẩm, cache có thể stale cho tới TTL hoặc đến khi bị invalidate. <code>@CacheEvict</code> ở cùng service có thể hữu ích nhưng **không giải quyết hoàn toàn** cửa sổ lỗi “MongoDB commit, Redis evict thất bại”.

Nếu dữ liệu quan trọng, cân nhắc outbox event từ MongoDB, consumer xóa/cập nhật cache, version guard và reconciliation. Không kỳ vọng annotation cache tạo transaction giữa MongoDB và Redis.

### 16.2. Cache stampede

Khi một key hot hết TTL, nhiều request có thể cùng đọc nguồn, làm MongoDB quá tải. Cân nhắc TTL jitter, local request coalescing, giới hạn concurrency, stale-while-revalidate có điều kiện hoặc warm-up. Không áp dụng distributed lock ngây thơ mà thiếu timeout, token ownership/fencing và hiểu biết failover.

## 17. Đường xử lý với lỗi Redis: cache optional hay dữ liệu gốc?

Giả sử application đọc cache:

~~~mermaid
flowchart TD
    A["HTTP request"] --> B["GET Redis"]
    B -->|Hit| C["Dùng cache value"]
    B -->|Miss| D["Đọc MongoDB nguồn"]
    B -->|Timeout / unavailable| E{"Cache có optional?"}
    E -->|Có| F["Fallback có giới hạn"]
    E -->|Không| G["Báo lỗi / xử lý recovery"]
    D --> H["SET cache với TTL"]
    F --> H
    H --> I["Trả dữ liệu"]
    C --> I
~~~

Một hệ chỉ dùng Redis làm cache có thể chọn fallback khi lỗi, nhưng phải **phân biệt miss và infrastructure failure** trong log/metric. Hạn chế concurrency fallback và đặt deadline để MongoDB không chịu bão tải khi Redis gặp sự cố.

Nếu Redis giữ dữ liệu gốc duy nhất, fallback “coi như không có dữ liệu” có thể tạo sai nghiệp vụ. Khi đó phải đánh giá AOF/RDB, replication/failover, backup, restoration và idempotency cụ thể, không chỉ thêm try/catch.

### 17.1. Retry sau timeout: vì sao INCR khác GET?

~~~text
T0 client gửi INCR counter
T1 Redis áp dụng INCR
T2 mạng làm mất response
T3 Java thấy timeout
T4 Java retry INCR
=> counter có thể tăng hai lần
~~~

<code>GET</code> thường có thể retry theo cách không thay state, còn <code>INCR</code> thay state mỗi lần. Các lệnh có TTL hoặc điều kiện NX cũng cần phân tích semantic/idempotency cụ thể. Kết quả chưa xác định phải được theo dõi; nếu nghiệp vụ đòi chính xác, dùng operation ID và một cách ghi nhận duy nhất hoặc thiết kế lại ownership.

### 17.2. Reconnect không là replay an toàn

Lettuce có cơ chế reconnect tự động ở những chế độ thích hợp; Jedis/pool cũng có logic tạo/mượn connection theo cấu hình. Tuy vậy, reconnect **không chứng minh** command cũ đã thành công hay thất bại. Không bật retry/replay mọi write mù quáng trong service chỉ vì Redis connection vừa hồi phục.

## 18. Atomic command, pipeline và transaction: đừng nhầm thread safety với tính nguyên tử nghiệp vụ

Dù chọn Lettuce hay Jedis, hai command Redis riêng biệt có thể bị command khác chen vào:

~~~text
Worker A: GET counter = 5
Worker B: GET counter = 5
Worker A: SET counter = 6
Worker B: SET counter = 6
Expected 7, actual 6.
~~~

**Không sửa lỗi này bằng cách thêm connection pool.** Pool có thể làm hai worker có hai connection riêng, nhưng race ở Redis vẫn tồn tại. Nếu cần tăng counter, dùng lệnh atomic của Redis:

~~~java
long value = connection.sync().incr("stats:v1:page-views");
~~~

hoặc với Spring Data:

~~~java
Long value = redis.opsForValue()
        .increment("stats:v1:page-views");
~~~

Cần xem kiểu trả về <code>Long</code> có thể null trong một số chế độ giao dịch/pipeline Spring Data Redis; không unbox vô điều kiện nếu logic chạy trong context ấy.

### 18.1. SET có TTL trong cùng command

Nếu muốn một key có thời hạn, tốt hơn là yêu cầu Redis đặt key và TTL bằng thao tác được hỗ trợ trong một lệnh phù hợp thay vì:

~~~text
SET token value
EXPIRE token 60
~~~

nếu khoảng giữa hai command có thể bị lỗi khiến key không có TTL như dự tính.

Với Lettuce:

~~~java
import io.lettuce.core.SetArgs;

String response = connection.sync().set(
        "auth:v1:attempt:opaque-id",
        "1",
        SetArgs.Builder.ex(60).nx());
~~~

<code>NX</code> chỉ đặt khi key chưa tồn tại, <code>EX</code> đặt thời gian sống theo semantics lệnh SET. Tuy nhiên, một lock/rate-limit/token nghiệp vụ cần thiết kế logic đầy đủ; không coi <code>SET NX EX</code> là thuật toán distributed lock hoàn hảo dưới failover/partition.

Với Spring Data:

~~~java
Boolean created = redis.opsForValue().setIfAbsent(
        "auth:v1:attempt:opaque-id",
        "1",
        Duration.ofSeconds(60));
~~~

Kết quả <code>Boolean</code> cần được xử lý theo context Spring Data; nếu lệnh đi qua pipeline/transaction, một số API có thể trả null đến khi lệnh được thực thi/flush theo cơ chế tương ứng.

### 18.2. Pipeline giảm round trip nhưng không phải một transaction

Pipelining gửi nhiều command với ít round trips hơn, có thể tăng throughput cho nhiều thao tác độc lập. Nhưng pipeline **không đồng nghĩa atomicity**: không bảo đảm command khác không quan sát trạng thái trung gian, không tự rollback toàn bộ khi một command lỗi.

Ngoài ra, nếu gửi hàng triệu command vào pipeline, memory của client/server và hàng đợi response có thể tăng mạnh. Chia batch, giới hạn backpressure và đo số byte khi sử dụng.

### 18.3. MULTI/EXEC, WATCH và Lua scripts

Redis hỗ trợ <code>MULTI/EXEC</code> để gom command theo semantics transaction Redis; <code>WATCH</code> hỗ trợ optimistic concurrency trên key. Những công cụ này hoạt động trong phạm vi Redis, cần connection ownership phù hợp và **không rollback toàn bộ lệnh đã thực thi thành công khi một lệnh riêng xảy ra lỗi runtime trong EXEC** theo kiểu ACID transaction của RDBMS.

Lettuce shared connection không phù hợp để nhiều thread đan xen một transaction vì transaction state gắn với connection. Jedis cũng cần dùng một resource mượn riêng cho chuỗi lệnh đó. Spring Data Redis có cơ chế transaction support nhưng phải cấu hình và hiểu thread-bound connection; không giả định mọi <code>RedisTemplate</code> call tự ở cùng transaction.

Lua script có thể thực thi các bước theo cơ chế nguyên tử của Redis trong phạm vi phù hợp, nhưng script không làm MongoDB hay HTTP payment service tham gia transaction. Ở Redis Cluster, các key trong script/transaction còn chịu ràng buộc hash slot.

### 18.4. Redis Cluster và multi-key

Không giả định hai key bất kỳ trên hai slot có thể được cập nhật nguyên tử cùng nhau bằng một command. Nếu cần multi-key operation trong một slot, hash tag có thể giúp đặt key liên quan cùng slot, nhưng có thể tạo hotspot. Nếu bất biến cần phối hợp giữa nhiều nguồn dữ liệu độc lập, cân nhắc chuyển ownership về một nguồn transaction phù hợp hoặc thiết kế workflow idempotent/eventual.

## 19. Giám sát, health check và truy vết tài nguyên

Một service Redis khỏe không chỉ có <code>PING</code> thành công. Cần quan sát độ trễ, lỗi, tải, pool saturation và khả năng đồng bộ dữ liệu.

| Lớp | Metric / dấu hiệu | Điều cần hỏi |
|---|---|---|
| Application | Cache hit, miss, fallback, stale read, data mismatch | Có đang dùng Redis đúng vai trò không? |
| Java client | Redis command latency p50/p95/p99, timeout, reconnect, in-flight | Driver có nghẽn hoặc mất kết nối không? |
| Jedis pool | Active, idle, waiters, borrow wait, exhausted count | Có resource leak hoặc pool quá nhỏ không? |
| Lettuce | Command completion/reconnect, event-loop load, connection count | Có blocking event-loop hoặc queue quá lớn không? |
| Spring Data | RedisConnectionFactory failures, serializer errors, cache operation failures | Template đã chọn đúng backend/config chưa? |
| Redis server | Connected clients, blocked clients, latency, memory, eviction, CPU | Server có quá tải hoặc hot key không? |
| Sentinel/Cluster | Failover, topology changes, slot migration, redirects | Client có cập nhật được topology không? |
| Data durability | RDB/AOF persistence errors, replication lag, backup/restore | Dữ liệu có thể giữ/khôi phục theo RPO không? |

### 19.1. Actuator health và readiness

Spring Boot Actuator có thể cung cấp Redis health indicator khi điều kiện cấu hình phù hợp. Health dựa trên Redis command cơ bản hữu ích để phát hiện connection/auth problems, nhưng **không chứng minh** tất cả key patterns, quyền ghi, TTL, HA hay business invariant hoạt động.

Với một dịch vụ mà Redis **chỉ là cache optional**, nếu Redis unavailable có thể vẫn phục vụ từ nguồn chính, cần cân nhắc readiness có nên đánh dấu toàn service không sẵn sàng hay không. Nếu Redis là dependency bắt buộc, policy khác có thể đúng. Không để health check tạo vòng restart vô ích khi Redis gặp sự cố tạm thời.

### 19.2. Resource lifecycle metrics

Một lỗi dùng JedisPool dễ thấy qua active connections tăng đều nhưng không giảm về idle sau request. Với Lettuce, tạo RedisClient trong mỗi request có thể làm số thread, event loop resources hoặc số connection tăng dần. Quan sát cả server <code>connected_clients</code> và tài nguyên của JVM/Netty.

### 19.3. Log an toàn

Có thể log loại command, operation type, duration bucket, outcome và correlation ID; **không** log password, raw Redis URI, session token, PII hoặc giá trị key nhạy cảm. Tránh dùng từng user ID/order ID làm metric label vì cardinality cao; dùng trace/log có kiểm soát truy cập khi cần điều tra.

## 20. Test với Redis thật bằng Testcontainers

Unit test với mock <code>StringRedisTemplate</code> có thể kiểm tra key được tạo đúng, nhưng không chứng minh TTL, serializer, type mismatch, Jedis pool hoặc Lettuce connection thực hoạt động.

### 20.1. JUnit 5 + Spring Boot + Testcontainers

Ví dụ Spring Boot 3.x với Testcontainers:

~~~java
import org.junit.jupiter.api.Test;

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

import java.time.Duration;
import java.util.concurrent.TimeUnit;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
@SpringBootTest(classes = RedisIntegrationTest.TestApp.class)
class RedisIntegrationTest {

    @SpringBootConfiguration
    @EnableAutoConfiguration
    static class TestApp {}

    @Container
    static final GenericContainer<?> REDIS =
            new GenericContainer<>(
                DockerImageName.parse("redis:7.2-alpine"))
                .withExposedPorts(6379);

    @DynamicPropertySource
    static void redisProperties(DynamicPropertyRegistry r) {
        r.add("spring.data.redis.host", REDIS::getHost);
        r.add("spring.data.redis.port",
              REDIS::getFirstMappedPort);
    }

    @Autowired
    StringRedisTemplate template;

    @Test
    void canReadWriteAndExpireKey() {
        String key = "it:v1:product:P-101";

        template.opsForValue().set(
                key, "sample", Duration.ofMinutes(1));

        assertEquals(
                "sample",
                template.opsForValue().get(key));

        Long ttl = template.getExpire(
                key, TimeUnit.SECONDS);

        assertNotNull(ttl);
        assertTrue(ttl >= 0);

        template.delete(key);
    }
}
~~~

Image tag và dependency cần được pin theo security/CI policy; ví dụ không khẳng định Redis 7.2 là bản mới nhất. Testcontainers cần Docker runtime, các artifact JUnit Jupiter và dependency tương ứng. Nếu ứng dụng có thêm các <code>@Configuration</code> hoặc custom connection factory, bảo đảm test dùng factory được cấu hình cho container chứ không truy cập Redis prod.

### 20.2. Vì sao không cố dùng sleep chính xác để test TTL?

Redis expiration là kết quả xử lý theo semantics server và có thể được phát hiện khi đọc key hoặc qua cơ chế dọn nền. Test nên:

1. Ghi key với TTL ngắn.
2. Kiểm tra TTL đang tồn tại và value đúng.
3. Poll trong deadline phù hợp để xác minh key không còn được trả.
4. Không khẳng định đúng một mili giây sau hạn key phải bị xóa vật lý.

Với security session, test thêm logic API không chấp nhận token đã quá <code>expiresAt</code>, bất kể key có còn trên server trong thời gian ngắn hay không.

### 20.3. Kiểm thử Jedis pool

Tạo một <code>JedisPool</code> cho test, chạy nhiều worker đồng thời, mỗi worker mượn <code>Jedis</code> trong try-with-resources và trả về. Kiểm tra:

- Không dùng một Jedis resource ở hai thread.
- Active connections trở lại mức ổn định sau test.
- Khi pool nhỏ, có bounded wait/failure đúng policy.
- Hủy request giữa chừng không làm rò connection.
- Test đóng pool sau khi các worker dừng, không trong khi còn resource đang được dùng.

### 20.4. Kiểm thử Lettuce connection shared

Tạo một <code>RedisClient</code> và connection thử nghiệm rồi chạy concurrent GET/SET/INCR thông thường. Cần phân biệt:

- Lệnh INCR ở Redis không mất update nội bộ một key khi nhiều worker cùng tăng.
- Chuỗi GET rồi SET ở Java **có thể** lost update, không phải lỗi thread safety của Lettuce.
- Không chạy <code>MULTI/EXEC</code> của nhiều thread trên shared connection như một bài kiểm chứng “transaction an toàn”.
- Đóng connection/client sau khi mọi future/worker đã hoàn tất.

## 21. Fault injection: kết nối, failover và timeout

Một bài test “PING thành công” không đủ. Thiết kế ma trận:

| Sự cố | Kỳ vọng với client/application | Bằng chứng |
|---|---|---|
| Redis chưa chạy khi startup | Factory/client báo lỗi ở command hoặc readiness theo chính sách | Connection exception, server selection/connect timeout |
| Redis dừng giữa GET | Cache optional fallback có giới hạn | Request deadline, miss/error metric tách biệt |
| Redis dừng sau INCR nhưng trước ACK | Outcome chưa xác định; không retry bừa | Operation ID, counter readback và log |
| Pool Jedis cạn connection | Timeout checkout hoặc backpressure | Active/idle/wait stats |
| Lettuce async bị chặn event loop | Tail latency tăng hoặc stalled I/O | Thread dump, event-loop/command metrics |
| Sentinel failover | Client cập nhật primary và phục hồi trong deadline | Failover log, reconnect, dữ liệu đọc lại |
| Redis Cluster MOVED/ASK | Cluster-aware client định tuyến lại theo topology | Redirect metrics, slot map |
| Replica lag hoặc data loss khi failover | Không tự khẳng định write đã durable | ACKed operation IDs và recovered data |
| Redis cache bị flush trên test | Rebuild từ MongoDB nguồn | Độ trễ fallback và tải nguồn |
| Key serializer lệch giữa service | Không đọc được value cũ | Cross-service round-trip test |
| Spring app shutdown | Không rò resources, không close khi còn request hợp lệ | Logs, pool/client close metrics |

Fault injection phải chạy trong môi trường cô lập, **không** cố ý tắt Redis production để thử. Nếu cần kiểm tra network partition/cluster migration, chuẩn bị topology test phản ánh production.

### 21.1. Thử latency và ngân sách deadline

Giả sử HTTP deadline tổng 1,5 giây nhưng Redis command timeout 3 giây, ứng dụng có thể giữ request lâu hơn deadline của caller. Phân bổ budget rõ:

~~~text
HTTP total deadline = 1500 ms
  + Redis lookup = 150 ms tối đa cho cache optional
  + Source DB fallback = 900 ms
  + Transform/network margin = 450 ms
~~~

Đây là ví dụ thiết kế, không phải ngưỡng khuyến nghị chung. Khi Redis unavailable, circuit breaker/bulkhead có thể tránh mọi request cùng đợi hết timeout rồi mới fallback. Phải cân nhắc khả năng source DB chịu tải fallback.

### 21.2. Unknown outcome khi failover

Một <code>SET</code> hoặc <code>INCR</code> có thể được primary áp dụng trước khi client nhận kết quả, rồi failover xảy ra. Sau failover, trạng thái ở replica mới có thể khác tùy replication/durability và failure model. Đừng suy từ exception hoặc retry success rằng lệnh đã được áp dụng đúng một lần ở toàn hệ.

Với dữ liệu có bất biến nghiêm ngặt, chọn một nguồn sự thật có transaction phù hợp và cơ chế đồng bộ/đối soát thay vì tin vào reconnect của Redis client.

## 22. Bảng quyết định: chọn Lettuce, Jedis hay Spring Data abstraction?

| Yêu cầu | Lựa chọn nên xem xét | Điều cần xác minh |
|---|---|---|
| Spring MVC đơn giản với String GET/SET | <code>StringRedisTemplate</code>, backend mặc định Lettuce hoặc Jedis phù hợp | TTL, serializer, error policy |
| Ứng dụng reactive end-to-end | Lettuce reactive / ReactiveRedisTemplate | Không blocking event loop; subscription/lifecycle |
| Direct async commands và composition future | Lettuce async | Future completion, backpressure, timeout, reconnect |
| Legacy sync code dùng Jedis và pool đã vận hành tốt | Giữ Jedis/JedisPooled nếu phù hợp | Version, pool leak, failover, support |
| Nhiều HTTP thread, muốn API sync Jedis rõ ràng | JedisPool hoặc JedisPooled | Mượn/trả resource, maxTotal, maxWait |
| Đa số nghiệp vụ cần cache annotations | Spring Cache + RedisCacheManager | TTL, key prefix, invalidation, AOP proxy |
| Redis Cluster nhiều slot | Redis Cluster-aware driver qua Spring Data hoặc trực tiếp | MOVED/ASK, hash slots, multi-key limits |
| Sentinel failover | Client/connection factory Sentinel-aware | Master name, ACL/TLS, failover timing |
| Redis transaction state hoặc blocking command | Dedicated connection/pool theo use case | Không chia sẻ connection có state giữa threads |
| Dữ liệu nguyên tử xuyên MongoDB và Redis | Không chọn theo tên client; xem outbox/saga/ownership | Atomicity boundary, idempotency, reconciliation |

### 22.1. Một ADR minh họa

> **Bối cảnh:** Spring Boot Order Service chạy trên Spring MVC, Redis chỉ là cache sản phẩm và order summary; MongoDB giữ dữ liệu gốc. Dịch vụ cần hàng nghìn request đồng thời, ít command đặc biệt, TTL năm phút và fallback được kiểm soát.
>
> **Quyết định:** Dùng <code>spring-boot-starter-data-redis</code> với Lettuce backend theo dependency management, inject singleton <code>StringRedisTemplate</code>; key có namespace/version và serializer chuỗi/JSON rõ. Spring quản lý factory, client và shutdown. Không tạo RedisClient trong từng request.
>
> **Không cam kết:** Redis cache không giữ dữ liệu gốc; không có transaction giữa Redis và MongoDB; timeout của SET không chứng minh command chưa áp dụng.
>
> **Rủi ro và biện pháp:** Redis outage → fallback có giới hạn + metrics; cache stale → TTL, event invalidation từ outbox; reconnect/failover → bounded timeout, retry có phân loại; serializer drift → versioned keys và integration test.
>
> **Khi xem xét lại:** Nếu phải dùng blocking commands, transaction/watch hoặc dòng xử lý reactive, đánh giá dedicated connections, Lettuce native API hoặc Jedis theo workload thực.

Một quyết định khác dùng Jedis cũng hợp lý nếu hệ sinh thái, driver version, vận hành pool và nhu cầu đồng bộ ủng hộ nó. Bài học không nhằm tuyên bố một thư viện thắng trong mọi bối cảnh.

## 23. Checklist triển khai và vận hành

### 23.1. Client và lifecycle

- [ ] Chọn backend và version tương thích với Redis server/JDK/Spring Boot.
- [ ] Có một owner rõ ràng cho client/factory và connection pool.
- [ ] Không tạo client mới theo từng HTTP request.
- [ ] Jedis resource mượn từ pool luôn được trả bằng try-with-resources.
- [ ] Lettuce shared connection chỉ dùng cho những thao tác phù hợp.
- [ ] Dùng connection riêng cho transaction state, blocking command hoặc Pub/Sub khi cần.
- [ ] Spring singleton templates/factory được container quản lý và đóng khi shutdown.
- [ ] Không tạo thêm native client chỉ vì auto-configuration đã tạo một factory mà không nhận ra.

### 23.2. Kết nối và hiệu năng

- [ ] TLS, ACL, host/DNS và network policy đáp ứng yêu cầu.
- [ ] Timeout connect/command/pool và deadline HTTP không mâu thuẫn.
- [ ] Pool max/idle/wait dựa trên số pod và workload, không dựa trên cảm giác.
- [ ] Có bounded concurrency và fallback policy khi Redis optional.
- [ ] Key namespace/version, serializer và TTL có contract rõ.
- [ ] Test Redis Cluster/Sentinel nếu production thực sự sử dụng.
- [ ] Theo dõi latency, errors, reconnect, pool wait, server memory và evictions.

### 23.3. Tính đúng đắn dữ liệu

- [ ] Phân biệt cache miss với Redis unavailable.
- [ ] Không dùng GET-then-SET để thực hiện counter update đồng thời.
- [ ] Không retry INCR, LPUSH hoặc side effect khác vô điều kiện sau timeout.
- [ ] Multi-command transaction không bị đan xen trên shared connection.
- [ ] TTL/eviction không được coi là xác nhận dữ liệu gốc đã bị xóa.
- [ ] Có cách đồng bộ Redis với MongoDB qua event/invalidation và đối soát khi cần.
- [ ] Không tuyên bố exactly-once hoặc durability vượt failure model.
- [ ] Test Redis thật, cạnh tranh đồng thời, shutdown và fault injection.

## 24. Bài thực hành: xây ProductCachePort với hai backend

**Đề bài:** một Java service có MongoDB là nguồn sự thật của catalog, Redis cache sản phẩm đã serialize JSON với TTL năm phút. Viết cùng một contract ứng dụng và hai adapter để so sánh **Lettuce** và **Jedis**, sau đó tích hợp với Spring Data Redis.

### Phần A — Contract

~~~java
import java.time.Duration;
import java.util.Optional;

public interface ProductCachePort {
    Optional<String> getJson(String productId);

    void putJson(
            String productId,
            String json,
            Duration ttl);

    void evict(String productId);
}
~~~

Quy ước key <code>catalog:v1:product:{id}</code>, kiểm tra <code>productId</code>, không chứa PII/credentials. Phải xác định behavior khi Redis unavailable: cache optional → fallback và metric; key miss → Optional.empty.

### Phần B — Lettuce adapter

1. Tạo một RedisClient, connection phù hợp theo lifecycle Spring.
2. Dùng <code>connection.sync()</code> cho GET/SET với TTL trong demo MVC, hoặc async/reactive nếu kiến trúc cần.
3. Không shutdown client trong repository method.
4. Test nhiều thread cùng GET/SET trên connection thông thường.
5. Nếu dùng transaction/watch, chuyển sang connection riêng và ghi rõ lý do.

### Phần C — Jedis adapter

1. Tạo một JedisPool duy nhất và inject vào adapter.
2. Mỗi method mượn Jedis trong try-with-resources.
3. Đặt pool sizing và max wait có kiểm chứng, không hard-code production host.
4. Test đồng thời nhiều request, đảm bảo active connections không tăng vĩnh viễn.
5. Thử pool exhaustion và phân biệt timeout checkout với Redis command timeout.

### Phần D — Spring Data Redis

1. Dùng Spring Boot starter với Lettuce mặc định hoặc client-type explicit.
2. Inject <code>StringRedisTemplate</code> và triển khai lại ProductCachePort.
3. Chọn JSON serializer có schema/version rõ và TTL theo use case.
4. Nếu dùng Spring Cache, thêm <code>@EnableCaching</code>, <code>@Cacheable</code> và RedisCacheManager với TTL; test self-invocation proxy.
5. Đưa Redis host/port, TLS/ACL, timeout ra external configuration và quản lý secrets.

### Phần E — Tạo lỗi có chủ đích

- Tắt Redis test trước một cache GET rồi quan sát fallback có giới hạn.
- Làm Redis mất kết nối giữa lúc INCR và nhận response; giải thích unknown outcome.
- Gửi nhiều request vượt Jedis pool maxTotal và đo pool wait.
- Dùng một raw Jedis connection trên nhiều thread trong ví dụ **chỉ để nhận diện anti-pattern**, không dùng code không an toàn trong production.
- Chạy thao tác MULTI/EXEC có state trên connection dành riêng; giải thích vì sao không dùng shared Lettuce connection đa thread.
- Đổi serializer giữa hai adapter và kiểm tra khả năng đọc key cũ.
- Giả lập cache miss hàng loạt, đo tải MongoDB nguồn.
- Khởi động/dừng Spring context lặp lại trong test, kiểm tra client/pool được đóng.

### Phần F — Báo cáo kết quả

| Tiêu chí | Bằng chứng cần nộp |
|---|---|
| Client selection | ADR so sánh sync/async/reactive và thread safety |
| Lifecycle | Ai tạo, ai đóng RedisClient, connection, JedisPool |
| Connection reuse | Số connection, latency, checkout wait |
| Spring integration | RedisConnectionFactory, StringRedisTemplate, cấu hình backend |
| Serialization | Key namespace, JSON round-trip, schema version |
| TTL | Redis expiration và kiểm tra cache miss |
| Resilience | Timeout/fallback/reconnect/unknown outcome |
| Concurrency | GET-then-SET race so với INCR; pool thread safety |
| Topology | Standalone/Sentinel/Cluster theo deployment |
| Testing | Integration test Redis thật và fault injection |
| Multi-store consistency | MongoDB source-of-truth, invalidation/rebuild |

**Tiêu chí đạt:** hệ thống có thể thay backend Lettuce/Jedis ở adapter mà không làm thay đổi contract nghiệp vụ, quản lý pool/connection đúng ownership, không rò tài nguyên sau request/shutdown, xử lý TTL/serialization an toàn và cung cấp bằng chứng đo lường thay vì chọn client theo cảm tính.

## 25. Câu hỏi tự đánh giá

1. Lettuce và Jedis khác nhau như thế nào về phong cách đồng bộ, bất đồng bộ và reactive?
2. Vì sao một Lettuce RedisClient thường nên tồn tại theo lifecycle ứng dụng?
3. Một StatefulRedisConnection thông thường có thể chia sẻ giữa nhiều thread cho mọi loại command hay không?
4. Vì sao MULTI/EXEC hoặc WATCH không phù hợp trên shared connection có nhiều thread đan xen?
5. JedisPool khác raw Jedis connection về thread safety ở đâu?
6. Try-with-resources trên một Jedis resource mượn từ pool có ý nghĩa gì?
7. JedisPooled có giống việc chia sẻ một raw Jedis connection không?
8. RedisTemplate/StringRedisTemplate có thể dùng chung giữa các request không? RedisConnection low-level thì sao?
9. Nếu Spring Boot đã auto-configure RedisConnectionFactory, khi nào nên tự tạo factory khác?
10. Cấu hình client-type trong Spring Boot ảnh hưởng tầng nào và không thay đổi điều gì ở Redis server?
11. Khi nào nên chọn Lettuce reactive thay vì gọi sync() trên WebFlux event-loop?
12. Pool wait khác command timeout và connect timeout thế nào?
13. Pool max-active lớn có luôn làm p99 giảm không? Vì sao?
14. Trong Redis Cluster, MOVED/ASK và hash slots ảnh hưởng client ra sao?
15. Vì sao dùng Redis Sentinel cần master name và endpoints phù hợp?
16. Vì sao client reconnect thành công không chứng minh command đã ghi trước đó được áp dụng đúng một lần?
17. SET NX EX giải quyết vấn đề nào, và không chứng minh distributed lock an toàn dưới mọi failover ở đâu?
18. GET-then-SET có thể gây lost update dù Redis command đơn lẻ là atomic không?
19. INCR atomic có idempotent dưới retry sau timeout không?
20. Pipelining khác MULTI/EXEC ở semantics nào?
21. Vì sao JSON/key serializer cần đồng nhất giữa các service?
22. TTL và eviction có nghĩa dữ liệu ở MongoDB cũng bị xóa không?
23. Khi Redis là cache optional, tại sao không nên đếm Redis unavailable như cache miss bình thường?
24. Spring Cache @Cacheable có tự giải quyết cache invalidation sau MongoDB commit không?
25. Vì sao một Jedis connection được lưu trong singleton repository là anti-pattern?
26. Những metric nào cho biết JedisPool đang bị leak?
27. Vì sao test mock StringRedisTemplate không thể chứng minh TLS, serializer, TTL và pool lifecycle?
28. Nếu Redis cache fail, cách fallback nào tránh gây cache stampede lên MongoDB?
29. Khi Redis là nguồn duy nhất của dữ liệu, chính sách persistence/backup cần thay đổi thế nào?
30. Vì sao không tồn tại “một client Redis tối ưu cho mọi kiến trúc Java”?

**Kết luận:** Lettuce và Jedis đều có thể là lựa chọn tốt cho Java kết nối Redis nếu được dùng **đúng mô hình concurrency và vòng đời tài nguyên**. Lettuce phù hợp khi cần sync/async/reactive trên kiến trúc Netty và có thể chia sẻ connection cho những lệnh thông thường; Jedis phù hợp với API đồng bộ và mô hình mượn–trả connection qua pool. Trong ứng dụng Spring, <code>RedisConnectionFactory</code> và <code>StringRedisTemplate</code> giúp tách code nghiệp vụ khỏi client backend, còn Spring container chịu trách nhiệm tạo và đóng tài nguyên. Quyết định cuối phải dựa trên topology, workload, timeout, serializer, TTL, failover và test thực tế, không chỉ tên thư viện. Dù chọn client nào, Redis vẫn không tự tạo giao dịch chung với MongoDB, Cassandra hay Neo4j; tính đúng đắn xuyên kho đòi hỏi hợp đồng nhất quán, idempotency và khả năng phục hồi riêng.
