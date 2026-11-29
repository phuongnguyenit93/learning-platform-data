# RedisConnectionFactory, Lettuce và Jedis

## Mục tiêu và phạm vi

Trong chương **Spring Data Redis**, bài này giải thích vai trò của `RedisConnectionFactory` và cách Spring Data Redis dùng Lettuce hoặc Jedis để giao tiếp với Redis. Trọng tâm là phân biệt abstraction của Spring, Java client bên dưới, connection được cấp cho từng thao tác và tài nguyên mạng thực tế.

Sau bài học, bạn có thể:

- Mô tả đường đi từ service qua template, factory, driver tới Redis.
- Chọn Lettuce hoặc Jedis theo mô hình ứng dụng và khả năng của adapter.
- Cấu hình bằng Spring Boot hoặc bean thủ công mà không vô tình dùng sai factory.
- Quản lý đúng vòng đời, connection sharing, pooling và phạm vi thread safety.
- Chẩn đoán lỗi cấu hình trước khi tăng pool hoặc timeout theo phỏng đoán.

Ví dụ lấy **Spring Boot 3.5.x, Spring Data Redis 3.5.x và Java 17 trở lên** làm mốc minh họa. Đây là phạm vi API của bài, không phải khẳng định đó là phiên bản mới nhất. Dự án dùng thế hệ khác cần đối chiếu tài liệu cùng phiên bản, đặc biệt dependency, auto-configuration và lifecycle.

## 1. Bốn lớp cần phân biệt

```mermaid
flowchart TD
    A[Service nghiệp vụ] --> B[RedisTemplate hoặc StringRedisTemplate]
    B --> C[RedisConnectionFactory]
    C --> D1[LettuceConnectionFactory]
    C --> D2[JedisConnectionFactory]
    D1 --> E1[Lettuce client và connection native]
    D2 --> E2[Jedis client và pool/connection native]
    E1 --> F[Redis]
    E2 --> F
```

Trong một luồng reactive, tầng template và factory có các interface tương ứng như `ReactiveRedisTemplate` và `ReactiveRedisConnectionFactory`.

| Thành phần | Trách nhiệm chính |
|---|---|
| Service | Quy tắc nghiệp vụ, key, TTL và cách xử lý kết quả/lỗi |
| Template | Chuyển đổi dữ liệu, thực thi thao tác và quản lý connection theo cơ chế Spring |
| Connection factory | Cấp abstraction connection và cấu hình tích hợp driver |
| Driver Java | Protocol, I/O, connection native, reconnect và các khả năng riêng |
| Redis server | Thực hiện lệnh và quản lý cấu trúc dữ liệu/lưu bền theo cấu hình |

Không phải mọi bean có chữ “Redis” đều giữ cùng trách nhiệm. `RedisCacheManager` phục vụ abstraction cache; `RedisConnectionFactory` không tự quyết định một method có được cache hay không.

### RedisConnectionFactory có gì?

`RedisConnectionFactory` là factory thread-safe của Spring, có các phương thức lấy connection phù hợp và kế thừa `PersistenceExceptionTranslator`. Các phương thức quan trọng gồm `getConnection()`, `getClusterConnection()` và `getSentinelConnection()`. Xem [RedisConnectionFactory API 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/RedisConnectionFactory.html).

Factory giúp tầng trên làm việc với interface Spring thay vì trực tiếp phụ thuộc mọi API của Lettuce/Jedis. Tuy nhiên, abstraction chung không có nghĩa mọi driver hỗ trợ mọi tính năng giống nhau hoặc có cùng cách dùng tài nguyên.

### Factory không phải serializer

Key Java và object Java phải được chuyển thành byte theo một hợp đồng. Template và serializer xử lý phần đó. Nếu cùng một chuỗi key được hai template serialize khác nhau, chúng có thể truy cập hai key byte khác nhau dù dùng chung factory.

Chuyển từ Lettuce sang Jedis không tự sửa một lỗi serializer. Ngược lại, đổi serializer trong lúc đổi driver có thể làm khó xác định nguyên nhân dữ liệu “biến mất”.

## 2. Lettuce và Jedis qua Spring Data Redis

### 2.1. Bảng so sánh theo mốc của bài

| Khía cạnh | LettuceConnectionFactory | JedisConnectionFactory |
|---|---|---|
| Driver nền | Lettuce | Jedis |
| API imperative của Spring | Có | Có |
| `ReactiveRedisConnectionFactory` của Spring Data Redis 3.5 | Có | Không |
| Cách dùng tài nguyên điển hình | Native connection có khả năng multiplex; có cơ chế chia sẻ/pool tùy thao tác | Connection dành cho thao tác/ngữ cảnh, thường quản lý qua pool |
| Standalone/Sentinel/Cluster | Có cấu hình tương ứng | Có cấu hình tương ứng |
| Khi cần tính năng đặc thù | Kiểm tra adapter và phiên bản Lettuce | Kiểm tra adapter và phiên bản Jedis |

Khả năng của adapter được mô tả tại [Spring Data Redis Drivers 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/drivers.html). `LettuceConnectionFactory` thực hiện cả interface imperative và reactive, còn `JedisConnectionFactory` trong mốc này thực hiện factory imperative; xem [LettuceConnectionFactory](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/lettuce/LettuceConnectionFactory.html) và [JedisConnectionFactory](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/jedis/JedisConnectionFactory.html).

### 2.2. Driver async không làm RedisTemplate tự thành reactive

Lettuce có nền tảng I/O bất đồng bộ, nhưng gọi `StringRedisTemplate.opsForValue().get(...)` vẫn là lời gọi imperative chờ kết quả theo API đó.

Muốn xử lý reactive, dùng đúng `ReactiveRedisConnectionFactory`, reactive template và một luồng không blocking xuyên suốt. Không bọc một lời gọi blocking vào `Mono.just(...)` rồi coi là đã có I/O nonblocking.

`ReactiveRedisConnectionFactory` là interface riêng, không chỉ là một cờ trong `RedisConnectionFactory`. Xem [ReactiveRedisConnectionFactory 3.5](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/ReactiveRedisConnectionFactory.html).

### 2.3. Chọn theo nhu cầu thay vì định kiến tốc độ

Lettuce thường phù hợp khi ứng dụng cần reactive, mô hình multiplex hoặc các khả năng cụ thể của client. Jedis có thể phù hợp với ứng dụng imperative và đội đã có kinh nghiệm vận hành pool của nó.

Không kết luận driver nào luôn nhanh hơn từ một benchmark không cùng cấu hình. Cần so workload, pool, connection sharing, payload, pipeline, topology, timeout và cách xử lý lỗi. Nếu một phụ thuộc đích hoặc Redis server là nút thắt, đổi driver chưa chắc giải quyết được.

## 3. Cách A: để Spring Boot auto-configure

### 3.1. Khởi đầu với Lettuce

Trong dự án đã có parent hoặc BOM Spring Boot 3.5.x, thêm starter không tự pin các phiên bản con một cách rời rạc:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
</dependency>
```

Starter mặc định dùng Lettuce trong mốc Boot này. Boot có thể cung cấp factory và các template phù hợp theo điều kiện auto-configuration. Xem [Spring Boot 3.5 Redis support](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html#data.nosql.redis).

Ví dụ cấu hình local:

```yaml
spring:
  data:
    redis:
      client-type: lettuce
      host: 127.0.0.1
      port: 6379
      database: 0
      connect-timeout: 500ms
      timeout: 800ms
      client-name: learning-redis
```

Đây là cấu hình minh họa cho môi trường học không xác thực. Môi trường thật cần lấy username/password, TLS và endpoint từ cấu hình/bí mật phù hợp.

Các đơn vị `ms` được ghi rõ. Thời gian kết nối và thời gian đọc/lệnh không phải một deadline chung cho toàn request. Tên và ý nghĩa property cần đối chiếu tại [Spring Boot 3.5 application properties](https://docs.spring.io/spring-boot/3.5/appendix/application-properties/index.html).

### 3.2. Service dùng template, không tự tạo client mỗi request

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Service;

import java.time.Duration;

@Service
public class GreetingStore {
    private final StringRedisTemplate redis;

    public GreetingStore(StringRedisTemplate redis) {
        this.redis = redis;
    }

    public void save(String userId, String greeting) {
        redis.opsForValue().set(
            "demo:greeting:" + userId,
            greeting,
            Duration.ofMinutes(5)
        );
    }

    public String find(String userId) {
        return redis.opsForValue().get("demo:greeting:" + userId);
    }
}
```

`find` có thể trả `null` khi key không tồn tại. Mất kết nối hoặc lỗi lệnh cần được xử lý riêng theo hợp đồng ứng dụng, không mặc định biến thành cache miss.

Template được inject và dùng lại. Service không cần tạo `RedisClient`, `Jedis` hoặc factory cho từng lần gọi. Đặt TTL cùng thao tác ghi cũng giúp tránh khoảng lỗi giữa ghi giá trị và đặt hạn ở hai bước riêng.

### 3.3. Chọn Jedis rõ ràng

Một phương án dependency cho ứng dụng imperative là bỏ Lettuce khỏi starter và thêm Jedis:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-redis</artifactId>
    <exclusions>
        <exclusion>
            <groupId>io.lettuce</groupId>
            <artifactId>lettuce-core</artifactId>
        </exclusion>
    </exclusions>
</dependency>
<dependency>
    <groupId>redis.clients</groupId>
    <artifactId>jedis</artifactId>
</dependency>
```

Giữ version theo bộ dependency được Boot quản lý, rồi chọn:

```yaml
spring:
  data:
    redis:
      client-type: jedis
      host: 127.0.0.1
      port: 6379
      connect-timeout: 500ms
      timeout: 800ms
      jedis:
        pool:
          enabled: true
          max-active: 16
          max-idle: 8
          min-idle: 0
          max-wait: 200ms
```

Pool cần dependency Commons Pool phù hợp; kiểm tra dependency tree thực tế, nhất là khi dự án đã loại dependency bắc cầu. `max-wait` giới hạn lúc chờ mượn connection khi pool cạn, khác với timeout của thao tác Redis. Các giá trị 16/8/200 ms chỉ minh họa, không phải kích thước pool chung cho mọi ứng dụng.

Nếu cả Lettuce và Jedis cùng có trên classpath vì một lý do có chủ đích, không dựa vào phỏng đoán driver được chọn. Kiểm tra property, factory bean và báo cáo điều kiện auto-configuration. Một class hiện diện trong dependency tree không chứng minh ứng dụng đang dùng class đó để kết nối.

## 4. Cách B: cấu hình factory bằng bean thủ công

Dùng cách này khi cần điều khiển rõ môi trường Redis, client options hoặc nhiều factory. Các ví dụ Lettuce và Jedis dưới đây là **hai phương án thay thế** cho cấu hình một factory; không bật đồng thời cả hai chỉ để chạy một template mặc định.

### 4.1. LettuceConnectionFactory

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisConnectionFactory;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceClientConfiguration;
import org.springframework.data.redis.connection.lettuce.LettuceConnectionFactory;
import org.springframework.data.redis.core.StringRedisTemplate;

import java.time.Duration;

@Configuration(proxyBeanMethods = false)
public class LettuceRedisConfig {
    @Bean
    public LettuceConnectionFactory redisConnectionFactory() {
        RedisStandaloneConfiguration server =
            new RedisStandaloneConfiguration("127.0.0.1", 6379);
        server.setDatabase(0);

        LettuceClientConfiguration client = LettuceClientConfiguration.builder()
            .commandTimeout(Duration.ofMillis(800))
            .shutdownTimeout(Duration.ofMillis(100))
            .build();

        return new LettuceConnectionFactory(server, client);
    }

    @Bean
    public StringRedisTemplate stringRedisTemplate(
            RedisConnectionFactory redisConnectionFactory) {
        return new StringRedisTemplate(redisConnectionFactory);
    }
}
```

Tách hai loại cấu hình:

- `RedisStandaloneConfiguration` mô tả môi trường Redis: host, port, database, xác thực.
- `LettuceClientConfiguration` mô tả hành vi client: command timeout, TLS, client resources, read routing và các lựa chọn tương ứng.

Nguồn API: [LettuceClientConfiguration](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/lettuce/LettuceClientConfiguration.html).

Bean trả kiểu cụ thể `LettuceConnectionFactory`, còn tầng sử dụng có thể inject interface. Việc công bố kiểu bean đầy đủ cũng giúp container nhận diện các interface như reactive factory khi cần cấu hình liên quan.

### 4.2. JedisConnectionFactory với pool có giới hạn

Ví dụ thay thế cần Jedis và Commons Pool 2 tương thích trong dependency:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.data.redis.connection.RedisStandaloneConfiguration;
import org.springframework.data.redis.connection.jedis.JedisClientConfiguration;
import org.springframework.data.redis.connection.jedis.JedisConnectionFactory;
import redis.clients.jedis.JedisPoolConfig;

import java.time.Duration;

@Configuration(proxyBeanMethods = false)
public class JedisRedisConfig {
    @Bean
    public JedisConnectionFactory redisConnectionFactory() {
        RedisStandaloneConfiguration server =
            new RedisStandaloneConfiguration("127.0.0.1", 6379);

        JedisPoolConfig pool = new JedisPoolConfig();
        pool.setMaxTotal(16);
        pool.setMaxIdle(8);
        pool.setMinIdle(0);
        pool.setMaxWait(Duration.ofMillis(200));

        JedisClientConfiguration client = JedisClientConfiguration.builder()
            .connectTimeout(Duration.ofMillis(500))
            .readTimeout(Duration.ofMillis(800))
            .usePooling()
            .poolConfig(pool)
            .build();

        return new JedisConnectionFactory(server, client);
    }
}
```

Có thể cấp factory này cho một `StringRedisTemplate` như phương án Lettuce. API client configuration được mô tả tại [JedisClientConfiguration](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/jedis/JedisClientConfiguration.html); các giới hạn pool dùng API [Commons Pool](https://commons.apache.org/proper/commons-pool/apidocs/org/apache/commons/pool2/impl/BaseObjectPoolConfig.html).

Ở mô hình Sentinel/Cluster, pool có thể tồn tại theo các node hoặc cơ chế topology của driver. Không diễn giải `maxTotal=16` của một cấu hình thành tối đa 16 socket cho toàn bộ hệ thống gồm nhiều JVM và nhiều node.

### 4.3. Bean thủ công không tự đọc mọi property của Boot

Nếu factory tự tạo host `127.0.0.1` trong code như ví dụ, đổi `spring.data.redis.host` không tự thay host đó. Cần chủ động bind property hoặc nhận cấu hình được quản lý rồi xây factory.

Khi cung cấp bean riêng, các điều kiện auto-configuration tương ứng có thể lùi lại. Quy tắc của factory, template và các bean khác không nhất thiết cùng một điều kiện. Ví dụ Boot có quy tắc riêng theo tên bean `redisTemplate`. Xem [Boot Redis customization](https://docs.spring.io/spring-boot/3.5/reference/data/nosql.html).

Nếu chỉ cần tùy chỉnh nhỏ mà vẫn muốn Boot quản lý, đánh giá các customizer được Boot cung cấp thay vì thay toàn bộ factory. Sau đó xác minh bean thực tế đang được dùng.

## 5. Thread safety: factory, template và connection không giống nhau

### 5.1. Các phạm vi khác nhau

| Đối tượng | Cách sử dụng phù hợp |
|---|---|
| `RedisConnectionFactory` | Dùng như bean dùng chung theo thiết kế Spring |
| `RedisTemplate` đã cấu hình | Dùng chung; không thay cấu hình tùy tiện khi đang phục vụ |
| `RedisConnection` của Spring | Không giữ dùng chung giữa nhiều thread |
| Native connection | Tuân theo driver; không suy từ nó sang wrapper Spring |

Spring Data Redis nêu rõ `RedisConnection`, kể cả `LettuceConnection`, không thread-safe. Nó có thể giữ trạng thái pipeline hoặc transaction. Native Lettuce connection có khả năng chia sẻ không làm wrapper Spring tự thread-safe. Xem [Drivers 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/drivers.html).

### 5.2. Mẫu sai: giữ một connection trong singleton service

```java
// Không dùng như connection chung của mọi request.
private final RedisConnection sharedConnection;
```

Nếu service lấy connection một lần trong constructor rồi dùng ở mọi thread, có thể vừa giữ tài nguyên quá lâu vừa chia sẻ trạng thái không an toàn. Dùng template hoặc callback theo phạm vi thao tác.

### 5.3. Dùng RedisCallback cho thao tác thấp

```java
import org.springframework.data.redis.core.RedisCallback;

String reply = redisTemplate.execute(
    (RedisCallback<String>) connection -> connection.ping()
);
```

Trong ví dụ, `redisTemplate` là template đã được inject. Template cấp và giải phóng connection theo cơ chế của nó. Callback không cần tự đóng connection được nhận, không trả connection ra ngoài để dùng sau callback.

Khi truy cập low-level command, cần chú ý byte/serialization. `StringRedisTemplate` và `RedisTemplate<String, Object>` không tự làm mọi callback low-level hiểu cùng một format.

Cách quản lý connection của template được mô tả tại [RedisTemplate API](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/RedisTemplate.html).

### 5.4. Nếu thực sự lấy connection trực tiếp

Một thao tác độc lập ngoài ngữ cảnh transaction có thể dùng phạm vi đóng rõ:

```java
try (RedisConnection connection = factory.getConnection()) {
    String pong = connection.ping();
}
```

Nếu cần tham gia connection đang được Spring gắn với transaction, dùng template hoặc cơ chế `RedisConnectionUtils` đúng cách. Không tự lấy/đóng một connection khác rồi kỳ vọng nó thuộc cùng transaction. Xem [RedisConnectionUtils](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/core/RedisConnectionUtils.html).

## 6. Lettuce sharing khác Jedis pooling

### 6.1. Wrapper mới không nhất thiết là socket mới

Theo mặc định của `LettuceConnectionFactory`, mỗi lần `getConnection()` tạo wrapper `LettuceConnection`, nhưng nhiều wrapper có thể dùng chung một native connection cho thao tác thông thường. Đóng wrapper không đóng shared native connection đó.

Các thao tác blocking và transaction cần connection riêng theo cơ chế provider để không chia sẻ trạng thái không phù hợp. Nếu tắt `shareNativeConnection`, cách cấp connection thay đổi. Chi tiết nằm trong [LettuceConnectionFactory API](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/lettuce/LettuceConnectionFactory.html).

Vì vậy, đếm số lần gọi `getConnection()` không tự cho ra số socket đang mở.

### 6.2. Thêm pool Lettuce không có nghĩa mọi GET mượn một socket riêng

Spring có `LettucePoolingClientConfiguration` để thêm pooling ở tầng driver. Nhưng khi native sharing vẫn bật, các thao tác thông thường còn có thể tiếp tục dùng shared native connection theo thiết kế factory.

Cần xác định pool phục vụ đường nào: connection chuyên dụng, transaction, blocking hay mọi thao tác sau khi đổi sharing. Xem [LettucePoolingClientConfiguration](https://docs.spring.io/spring-data/redis/docs/3.5.0/api/org/springframework/data/redis/connection/lettuce/LettucePoolingClientConfiguration.html).

Không tăng pool chỉ vì có nhiều thread Java. Với multiplex, nhiều request có thể đi qua ít connection hơn, nhưng vẫn có command queue, giới hạn server và chi phí response.

### 6.3. Pool Jedis cần được cấp và trả đúng

Pool giảm việc mở/đóng connection vật lý liên tục và điều phối tài nguyên giữa các thao tác. Template giúp thực hiện phần cấp/trả theo integration Spring. Nếu dùng native Jedis ngoài template, cần tuân theo vòng đời của chính native API.

Khi pool cạn, cần kiểm tra thời gian giữ connection, transaction/blocking operation và leak, rồi mới xem kích thước. Pool lớn hơn có thể đẩy nhiều tải đồng thời hơn vào Redis và không chữa một lệnh đang chậm.

### 6.4. Tách workload có trạng thái

Luồng request đọc cache nhanh, worker blocking, transaction dài và Pub/Sub có nhu cầu tài nguyên khác nhau. Không đặt một cấu hình timeout/pool chung rồi giả định mọi loại thao tác cùng phù hợp.

Spring có cơ chế tích hợp để tách một số connection theo thao tác, nhưng ứng dụng vẫn cần giới hạn số worker, deadline và ownership. Một abstraction thuận tiện không thay thế thiết kế tài nguyên.

## 7. Vòng đời của factory và tài nguyên native

### 7.1. Để container quản lý bean

Factory được khai báo là bean cần được khởi tạo và khởi động theo lifecycle trước khi cấp connection. Container cũng cần dừng và hủy tài nguyên khi ứng dụng kết thúc. Các factory ở mốc 3.5 có các interface lifecycle tương ứng.

Không gọi `destroy()` sau từng request. Cũng không tạo một factory thủ công trong một method rồi quên hủy pool, event loop hoặc connection native của nó.

| Giai đoạn | Việc cần đúng |
|---|---|
| Tạo cấu hình | Endpoint, credentials, topology, client options và pool được chốt |
| Khởi tạo/khởi động | Factory và tài nguyên native sẵn sàng theo lifecycle |
| Phục vụ | Template dùng factory đã được quản lý |
| Dừng nhận việc | Không tiếp tục phát request mới vào tài nguyên sắp đóng |
| Hủy | Đóng connection, pool/client/resources thuộc ownership tương ứng |

Trong các ví dụ `@Bean`, Spring gọi lifecycle cần thiết; không cần tự gọi `afterPropertiesSet()` theo thói quen ngay trong method bean. Nếu tạo đối tượng ngoài container, người tạo phải chịu trách nhiệm đầy đủ theo API của phiên bản đó.

### 7.2. Khởi động thành công chưa chứng minh mọi đường đã khỏe

Một số connection được tạo hoặc dùng theo nhu cầu. Bean tồn tại trong context không có nghĩa mọi shard, replica, credential hoặc đường network đã được kiểm chứng.

PING giúp xác minh một phần đường kết nối, nhưng không chứng minh mọi lệnh cần thiết đều có ACL phù hợp, mọi node Cluster truy cập được hoặc mọi kết quả đọc đáp ứng freshness. Cần một kế hoạch kiểm tra theo workload thật.

## 8. Standalone, Sentinel và Cluster là các cấu hình khác nhau

| Cấu hình Spring | Mục đích |
|---|---|
| `RedisStandaloneConfiguration` | Kết nối standalone theo cấu hình tương ứng |
| `RedisSentinelConfiguration` | Tìm primary qua Sentinel và tên master được giám sát |
| `RedisClusterConfiguration` | Bootstrap topology Redis Cluster và routing theo slot |
| `RedisStaticMasterReplicaConfiguration` | Mô tả các endpoint master/replica cố định cho khả năng tương ứng |

Khả năng hỗ trợ và giới hạn theo driver được mô tả tại [Connection Modes 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/connection-modes.html).

Ví dụ Sentinel ở mức cấu hình môi trường:

```java
RedisSentinelConfiguration sentinel = new RedisSentinelConfiguration()
    .master("mymaster")
    .sentinel("127.0.0.1", 26379)
    .sentinel("127.0.0.1", 26380);

LettuceConnectionFactory factory =
    new LettuceConnectionFactory(sentinel, clientConfiguration);
```

Đây là đoạn tạo đối tượng để đưa vào bean được quản lý, không phải factory sẵn sàng dùng ngay ngoài lifecycle. Cần cấu hình xác thực Redis và Sentinel theo đúng môi trường.

Không dùng `RedisStandaloneConfiguration` trỏ ngẫu nhiên vào một node Cluster rồi kỳ vọng mọi lệnh nhiều key hoặc redirect tự có cùng semantics như cluster-aware factory. Không dùng logical database khác 0 như cách tách dữ liệu khi topology Cluster không hỗ trợ cách đó.

Đọc replica cũng là một hợp đồng riêng: routing đọc có thể giảm tải nhưng trả dữ liệu cũ do replication bất đồng bộ. Không bật `REPLICA_PREFERRED` cho mọi thao tác chỉ để giảm latency mà chưa xem read-your-writes và các quyết định nghiệp vụ.

## 9. Nhiều factory: phải nối đúng template

Một ứng dụng có thể dùng Redis khác nhau cho session và catalog. Khi đó, nên đặt tên bean và qualifier rõ ràng:

```java
@Bean("sessionRedis")
StringRedisTemplate sessionRedis(
        @Qualifier("sessionFactory") RedisConnectionFactory factory) {
    return new StringRedisTemplate(factory);
}

@Bean("catalogRedis")
StringRedisTemplate catalogRedis(
        @Qualifier("catalogFactory") RedisConnectionFactory factory) {
    return new StringRedisTemplate(factory);
}
```

Đoạn này giả định đã có hai factory bean được cấu hình và quản lý. Cần import `Bean`, `Qualifier`, `StringRedisTemplate` và `RedisConnectionFactory` tương ứng.

Tầng dùng cũng phải chọn đúng template:

```java
public CatalogService(@Qualifier("catalogRedis") StringRedisTemplate redis) {
    this.redis = redis;
}
```

`@Primary` có thể đặt một lựa chọn mặc định khi phù hợp, nhưng không thay việc chỉ rõ những đường dữ liệu khác nhau. Với nhiều factory, kiểm tra cả cache manager, repository, listener và health component dùng factory nào.

Một lỗi nguy hiểm là cấu hình đúng hai factory nhưng mọi template vẫn nhận cùng một factory mặc định. Test chỉ thấy GET/SET chạy được có thể không phát hiện dữ liệu đã đi sai cụm.

## 10. Transaction, pipeline và native API vẫn cần semantics riêng

### 10.1. Một factory không làm nhiều thao tác tự dùng cùng session

Gọi lần lượt `multi`, các lệnh ghi và `exec` trên nhiều lời gọi template mà không thiết kế phạm vi connection có thể sai với điều mong muốn. Spring Data Redis cung cấp `SessionCallback` khi cần một phạm vi dùng cùng connection.

Mặc định template không tự tham gia mọi transaction Spring. Bật transaction support có tác động tới connection binding và thời điểm thực thi, nhưng cũng không tạo distributed transaction nguyên tử giữa Redis và một database khác. Xem [Redis Transactions 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/transactions.html).

### 10.2. Pipeline không phải transaction

Pipeline giảm chờ giữa nhiều lệnh, có kết quả thu thập theo cơ chế template/driver. Nó không làm toàn bộ nhóm lệnh trở thành một thao tác nghiệp vụ nguyên tử. Các giới hạn Cluster và khả năng driver cần được đối chiếu; xem [Pipelining 3.5](https://docs.spring.io/spring-data/redis/reference/3.5/redis/pipelining.html).

### 10.3. Native API làm tăng phụ thuộc driver

`getNativeConnection()` dành cho tình huống cần khả năng cụ thể. Kiểu đối tượng trả về và vòng đời có thể khác giữa adapter. Không cast dựa trên suy đoán rằng mọi native connection Lettuce hoặc Jedis có cùng lớp.

Nếu truy cập native API, ghi rõ driver/phiên bản, ownership và cách xử lý lỗi. Không vừa để template quản lý tài nguyên vừa tự đóng tài nguyên native dùng chung trong callback.

## 11. Chẩn đoán theo từng lớp

| Triệu chứng | Kiểm tra trước |
|---|---|
| Không có factory bean | Starter, classpath client, điều kiện auto-configuration, bean thủ công |
| Có nhiều factory không chọn được | Qualifier, Primary và dependency injection tại từng template |
| Property thay đổi nhưng endpoint không đổi | Factory thủ công có bind property không, profile/environment nào đang có hiệu lực |
| Không inject được reactive factory | Adapter thực tế có hỗ trợ reactive trong phiên bản đang dùng không? |
| Pool cạn | Connection đang giữ ở đâu, có leak, blocking hoặc transaction kéo dài không? |
| Command timeout | Tải Redis, network, command queue, payload và callback; không chỉ pool size |
| Không đọc thấy key đã ghi | Cụm/database đúng chưa, key serializer và read routing có khớp không? |
| Sau failover vẫn lỗi | Topology configuration, node address, client refresh và credential |
| Shutdown còn thread/connection | Ownership factory/client/resources, lifecycle và workload chưa dừng |

Exception được đưa về hệ thống `DataAccessException` giúp tầng ứng dụng xử lý nhất quán hơn, nhưng cần giữ nguyên nhân gốc để chẩn đoán. Không coi mọi `DataAccessException` là lỗi tạm thời để retry.

Timeout của một thao tác ghi vẫn có thể là kết quả chưa rõ: server đã ghi nhưng phản hồi bị mất. Việc Spring dịch exception không làm thao tác tự rollback hoặc tự idempotent.

## 12. Bài thực hành và tiêu chí hoàn tất

Thực hiện trên môi trường Redis thử nghiệm riêng:

1. Tạo ứng dụng Boot với starter mặc định. Xác định factory thực tế và template đang dùng nó.
2. Ghi một String có TTL bằng `StringRedisTemplate`, đọc lại và kiểm tra key bằng công cụ ngoài Java.
3. Chuyển sang Jedis theo cấu hình dependency/property, giữ nguyên service và serializer. Kiểm tra lại dữ liệu và TTL.
4. Tạo một bean factory thủ công rồi thay property Boot để quan sát cấu hình nào có hiệu lực. Sau đó bind rõ cấu hình muốn sử dụng.
5. Tạo hai factory và hai template có qualifier, ghi vào hai môi trường/namespace thử nghiệm để kiểm tra routing đúng.
6. Với pool nhỏ, tạo tải có kiểm soát để quan sát chờ mượn và từ chối. Đo thời gian giữ tài nguyên trước khi tăng pool.
7. Dừng ứng dụng và xác minh tài nguyên thuộc ownership đã được đóng.
8. Mô tả tại sao một singleton factory hoặc template có thể dùng chung nhưng một `RedisConnection` wrapper không nên giữ chung cho mọi thread.

Một cấu hình hoàn chỉnh cần trả lời được:

```text
Factory nào đang được tạo, bởi Boot hay code thủ công?
Driver và bộ phiên bản nào đang được dùng?
Topology, endpoint và quyền truy cập nào có hiệu lực?
Template nào nối với factory nào, dùng serializer gì?
Connection thông thường, blocking và transaction được cấp thế nào?
Pool/queue/timeout giới hạn ở đâu?
Ai sở hữu việc khởi tạo, dừng và hủy tài nguyên?
```

Khi các câu hỏi này rõ, việc chọn Lettuce hay Jedis trở thành một quyết định có thể kiểm tra. Factory là điểm nối giữa Spring và driver; tính đúng của dữ liệu, tài nguyên và luồng xử lý vẫn phải được thiết kế ở đúng lớp của nó.