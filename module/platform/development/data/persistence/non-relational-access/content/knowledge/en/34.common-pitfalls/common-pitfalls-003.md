# Mở client hoặc kết nối mới cho mỗi yêu cầu

## 1. Một lỗi nhỏ ở mã nguồn, một vấn đề lớn khi tăng tải

Một API Java đọc một document MongoDB có thể hoạt động hoàn toàn đúng ở môi trường phát triển, nhưng khi có vài trăm request đồng thời, độ trễ tăng mạnh và cơ sở dữ liệu xuất hiện hàng nghìn kết nối ngắn hạn. Nguyên nhân đôi khi chỉ là mỗi HTTP request lại gọi `MongoClients.create(...)`, thực hiện truy vấn, rồi `close()`. Với Redis, Cassandra hay Neo4j, cùng cách làm có thể phát sinh thêm handshake, authentication, khám phá topology, tạo pool, warm-up và dọn tài nguyên.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Dù API của từng driver khác nhau, nguyên tắc chung là:

> **Tài nguyên quản lý kết nối và topology thường có vòng đời dài hơn một request; tài nguyên gắn với một thao tác hoặc transaction thường có vòng đời ngắn.**

Không nên diễn giải thành “chỉ mở đúng một TCP connection cho toàn ứng dụng”. Một **client/driver** có thể quản lý **nhiều connection** qua pool và kết nối đến nhiều node. Cũng không nên chia sẻ bừa một session/cursor/connection mượn từ pool giữa các thread; mức độ thread-safe tùy đúng loại đối tượng.

Bài này giải thích chi phí của sai lầm, các cách khắc phục theo từng hệ NoSQL, cách cấu hình vòng đời trong Java/Spring Boot và phương pháp kiểm chứng dưới tải.

## 2. Phân biệt client, pool, connection, session và operation

| Tài nguyên | Chức năng | Vòng đời thường phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| Driver/client | Cấu hình endpoint, xác thực, topology, giao tiếp NoSQL | Một instance dài hạn cho mỗi cấu hình kết nối | Thường thread-safe nếu tài liệu driver xác nhận |
| Connection pool | Tái sử dụng connection, giới hạn đồng thời | Gắn với client hoặc pool dùng chung | Có giới hạn min/max, acquisition timeout, metrics |
| TCP/TLS connection | Kênh mạng đến một node | Tái sử dụng qua pool hoặc connection dài hạn | Có thể bị đóng do mạng/server; driver tự tạo lại |
| Session/transaction | Ngữ cảnh thực thi, consistency hoặc giao dịch | Tùy API: có loại dùng chung, có loại mỗi thao tác | Không suy từ tên “session” rằng mọi driver dùng giống nhau |
| Cursor/result stream | Duyệt một truy vấn và các batch kết quả | Một truy vấn; đóng khi không còn dùng | Có thể giữ tài nguyên server/client nếu bỏ dở |
| Prepared statement | Khuôn truy vấn được chuẩn bị để bind giá trị | Có thể tái sử dụng khi driver hỗ trợ | Bound statement/parameters tạo cho từng request |

Ví dụ sự khác biệt quan trọng:

- `MongoClient` của MongoDB Java Driver được thiết kế dùng chung, có pool và theo dõi topology; `ClientSession` dành cho giao dịch/ngữ cảnh cụ thể cần quản lý riêng.
- `JedisPool` được chia sẻ; một `Jedis` mượn từ pool được sử dụng và đóng/hoàn trả sau thao tác. Với Lettuce, `RedisClient` dùng chung và `StatefulRedisConnection` có thể chia sẻ cho các lệnh thông thường theo quy tắc thread-safety của thư viện.
- `CqlSession` của DataStax Java Driver 4 là đối tượng dùng chung, quản lý kết nối đến Cassandra; không tạo mới mỗi câu CQL.
- `Driver` của Neo4j Java Driver dùng chung; `Session` là đối tượng ngắn hạn, không chia sẻ giữa các thread, thường tạo cho từng đơn vị công việc.

Đây là khác biệt về **vòng đời tài nguyên**, không phải tên class. Cần đọc đúng hợp đồng thread-safety/lifecycle của phiên bản driver đang chạy.

## 3. Anti-pattern: khởi tạo client bên trong controller hoặc repository method

Ví dụ không phù hợp với MongoDB Sync Driver:

```java
@GetMapping("/orders/{id}")
public String getStatus(@PathVariable String id) {
    // Sai: mỗi HTTP request tạo một client và pool riêng.
    try (MongoClient client = MongoClients.create(mongoUri)) {
        Document order = client.getDatabase("orders")
            .getCollection("orders")
            .find(Filters.eq("orderId", id))
            .first();

        return order == null ? "NOT_FOUND" : order.getString("status");
    }
}
```

Đoạn code đóng client nên **không phải memory leak cổ điển**, nhưng vẫn có vấn đề:

1. Tạo cấu hình và pool mới cho mỗi request.
2. Có thể phát sinh DNS resolution, socket connect, TLS handshake và authentication.
3. Driver có thể cần tìm server phù hợp, cập nhật topology hoặc khởi tạo tài nguyên nền.
4. Sau khi truy vấn xong, `close()` đóng cả pool vừa tạo; lần sau làm lại.
5. Dưới tải đồng thời, nhiều client cùng mở kết nối làm tăng CPU, số socket, log và khả năng chạm giới hạn của database.
6. Số attempt, timeout và retry có thể tăng khi những lần khởi tạo liên tục tranh nhau tài nguyên.

Biến thể còn nguy hiểm hơn là tạo client nhưng **không bao giờ đóng**:

```java
// Sai: rò rỉ client, pool và tài nguyên nền.
MongoClient client = MongoClients.create(mongoUri);
return client.getDatabase("orders")
    .getCollection("orders")
    .find(Filters.eq("orderId", id))
    .first();
```

Một kiểu lỗi khác là giữ client trong thuộc tính instance của controller nhưng controller được tạo **mới cho mỗi request** bởi một factory tùy chỉnh. Vấn đề thực tế là **phạm vi sống của đối tượng**; tên biến `globalClient` không bảo đảm nó thật sự là singleton.

### 3.1. Dấu hiệu nhận biết khi vận hành

| Hiện tượng | Giải thích có thể xảy ra | Điều cần kiểm chứng |
|---|---|---|
| Database báo số connection tăng đột biến theo RPS | Mỗi request mở client hoặc pool mới | Log số lần tạo client; sockets theo PID |
| p95/p99 cao trong khi query đơn giản | Thời gian mở connection/topology chiếm phần lớn | Phân tách connection acquisition và query time |
| Nhiều TLS handshake/auth cùng thời điểm | Không tái sử dụng kết nối | Client/driver pool metrics, server connection logs |
| CPU JVM cao, GC nhiều | Tạo nhiều client, buffer, thread và object ngắn hạn | Allocation profiling, thread count |
| Timeout lúc traffic tăng, query plan vẫn tốt | Pool/connection startup hoặc server cạn connection | Tỷ lệ lỗi connect, pool wait và socket errors |
| Redeploy làm nhiều node DB quá tải | Mỗi Pod đồng loạt tạo pool/connection | So sánh startup rate, readiness và pool warm-up |
| Tăng pool size không cải thiện goodput | DB đã quá tải hoặc mở quá nhiều client | Offered load, goodput, DB CPU/queue |

Các dấu hiệu trên không đủ để chẩn đoán một mình. Query chậm, index thiếu, lỗi mạng và quá tải database có thể cho triệu chứng tương tự; cần trace theo từng pha để xác định nguyên nhân.

## 4. Vì sao chi phí kết nối bị khuếch đại dưới tải?

Một request dùng client mới có thể trải qua chuỗi:

```mermaid
sequenceDiagram
    participant U as HTTP client
    participant A as Java API
    participant C as NoSQL client/driver
    participant D as Database
    U->>A: GET /orders/123
    A->>C: Tạo client mới
    C->>D: TCP/TLS, auth, khám phá topology
    D-->>C: Sẵn sàng
    A->>C: Thực thi truy vấn
    C->>D: Read
    D-->>C: Kết quả
    C-->>A: Trả document
    A->>C: Đóng client/pool
    A-->>U: HTTP response
```

Khi chia sẻ client, phần tạo/kết nối/topology được phân bổ qua nhiều request; mỗi operation lấy hoặc tái sử dụng kết nối thích hợp từ pool. Pool cũng thực hiện reconnect khi một connection hỏng, nên “dùng chung client” **không đồng nghĩa kết nối TCP không bao giờ thay đổi**.

Một phép tính giả định:

```text
Lưu lượng API:                 300 request/giây
Mỗi request tạo 1 client:      300 lần khởi tạo client/giây
Thời gian khởi tạo giả định:   100 ms = 0,1 giây

Số khởi tạo cùng đang diễn ra xấp xỉ:
300 × 0,1 = 30 lần khởi tạo đồng thời
```

Theo định luật Little trong một giai đoạn ổn định, `L ≈ λ × W`. Con số 30 chỉ minh họa số hoạt động khởi tạo chồng nhau trong giả định, **không** phải số connection thực tế: mỗi client có thể mở nhiều connection hoặc chưa mở socket tại thời điểm tạo object. Nếu khởi tạo bị chậm đến 500 ms khi hệ thống suy giảm, số hoạt động chờ có thể tăng thêm, làm nghẽn request thread và tăng tail latency.

Chỉ số cần tối ưu là **goodput** (số thao tác nghiệp vụ hoàn tất đúng và đúng hạn), không phải chỉ giảm số lần gọi constructor.

## 5. Quy tắc sở hữu và vòng đời tài nguyên

Một cấu trúc ứng dụng Java có thể hình dung:

```mermaid
flowchart TB
    A[Ứng dụng khởi động] --> B[DI container tạo client/pool]
    B --> C[Service và repository nhận client dùng chung]
    C --> D[Request 1: mượn connection hoặc mở session ngắn hạn]
    C --> E[Request 2: mượn connection hoặc mở session ngắn hạn]
    C --> F[Request N: mượn connection hoặc mở session ngắn hạn]
    D --> G[Đóng cursor/session, trả connection về pool]
    E --> G
    F --> G
    G --> H[Client/pool vẫn sống phục vụ request kế]
    H --> I[Khi ứng dụng shutdown: đóng client/pool]
```

Ba nguyên tắc triển khai:

1. **Khởi tạo tài nguyên dùng chung đúng một lần trên mỗi application instance và mỗi cấu hình kết nối.** Spring Boot thường dùng singleton bean; ứng dụng Java thuần dùng đối tượng được tạo ở bootstrap rồi inject vào các service.
2. **Đóng tài nguyên được mượn cho một request hoặc transaction.** Redis `Jedis` từ pool, Neo4j `Session` và MongoDB cursor/session cần được đóng theo hợp đồng driver.
3. **Chỉ đóng client/pool dùng chung khi ứng dụng dừng**, hoặc khi thay cấu hình và thực hiện chuyển giao có kiểm soát. Không gọi `sharedClient.close()` trong endpoint.

Với ứng dụng đa tenant, nhiều cluster hoặc nhiều credential, có thể cần **nhiều client dùng chung được quản lý**, mỗi client gắn với cấu hình hợp lệ. Không vì quy tắc singleton mà ép tất cả tenant dùng một credential hoặc tạo client mới theo từng request. Nếu phải tạo client theo tenant, dùng cache/bộ quản lý vòng đời có giới hạn, eviction, quota và đóng tài nguyên rõ.

## 6. MongoDB: dùng chung MongoClient, chỉ tạo query/cursor theo thao tác

### 6.1. Cấu hình bằng Spring Boot

Ví dụ cho MongoDB Java Sync Driver:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import java.util.Objects;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class MongoConfiguration {

    @Bean(destroyMethod = "close")
    MongoClient mongoClient() {
        String uri = Objects.requireNonNull(
            System.getenv("MONGODB_URI"),
            "MONGODB_URI must be configured"
        );
        return MongoClients.create(uri);
    }
}
```

Container tạo bean một lần trong application context mặc định và gọi `close()` khi shutdown. Nếu Spring Boot/Spring Data MongoDB đã **tự cấu hình `MongoClient`**, nên inject bean sẵn có thay vì tạo thêm pool trùng lặp.

Repository/service nhận client qua constructor:

```java
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Projections.include;

import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import java.util.Optional;
import org.bson.Document;
import org.springframework.stereotype.Service;

@Service
class OrderReader {
    private final MongoCollection<Document> orders;

    OrderReader(MongoClient client) {
        this.orders = client.getDatabase("orders")
            .getCollection("orders");
    }

    Optional<String> readStatus(String orderId) {
        Document found = orders.find(eq("orderId", orderId))
            .projection(include("status"))
            .first();

        return found == null
            ? Optional.empty()
            : Optional.ofNullable(found.getString("status"));
    }
}
```

`MongoCollection` là handle cấu hình truy vấn có thể giữ cùng service; thao tác đọc trả kết quả riêng. Không chia sẻ một `MongoCursor` hoặc `ClientSession` cho nhiều thread cùng lúc.

### 6.2. Cursor và transaction có vòng đời riêng

Khi duyệt nhiều bản ghi:

```java
try (var cursor = orders.find(eq("status", "NEW"))
        .batchSize(100)
        .iterator()) {

    while (cursor.hasNext()) {
        Document order = cursor.next();
        processOrder(order);
    }
}
```

Việc đóng cursor hữu ích khi không duyệt hết hoặc có lỗi. Với transaction, tạo `ClientSession` theo phạm vi công việc, quản lý `commit/abort` phù hợp và đóng sau khi hoàn thành. **Không lấy một session đang trong transaction làm biến singleton**, vì ngữ cảnh và vòng đời của nó khác `MongoClient`.

### 6.3. Cân nhắc pool và topology

- MongoDB driver có thể quản lý pool theo server trong topology; một `MongoClient` **không nhất thiết tương đương một TCP connection**.
- `maxPoolSize`, `minPoolSize`, thời gian chờ lấy connection, connect timeout, server selection timeout và heartbeat phải được cân nhắc theo workload.
- Tăng `maxPoolSize` không chữa được query thiếu index, server quá tải hoặc quá nhiều client tạo song song.
- Khi primary thay đổi hoặc network lỗi, client dài hạn có cơ chế theo dõi topology và reconnect; tạo client mới liên tục có thể làm giai đoạn failover nặng hơn.
- Kiểm tra driver metrics/command monitoring, connection pool events và thời gian chờ thay vì chỉ nhìn request latency.

## 7. Redis: JedisPool khác với Jedis và Lettuce connection

### 7.1. Sai lầm khi tạo kết nối Jedis trực tiếp mỗi request

```java
// Sai với tải API: kết nối trực tiếp mới được tạo cho mỗi request.
try (Jedis jedis = new Jedis(redisHost, redisPort)) {
    return jedis.get("product:" + productId);
}
```

Dù `close()` được gọi, socket vẫn bị tạo và dọn liên tục. Với Jedis, một phương án phổ biến là giữ **JedisPool** dùng chung rồi mượn connection ngắn hạn.

```java
import redis.clients.jedis.JedisPool;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class RedisConfiguration {

    @Bean(destroyMethod = "close")
    JedisPool jedisPool() {
        String host = System.getenv("REDIS_HOST");
        return new JedisPool(host, 6379); // Minh họa môi trường nội bộ.
    }
}
```

Mỗi thao tác mượn resource:

```java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import java.util.Optional;

class ProductCache {
    private final JedisPool pool;

    ProductCache(JedisPool pool) {
        this.pool = pool;
    }

    Optional<String> read(String productId) {
        try (Jedis jedis = pool.getResource()) {
            return Optional.ofNullable(
                jedis.get("product:" + productId)
            );
        } // Jedis.close() trả connection về pool.
    }
}
```

Đoạn `JedisPool(host, 6379)` chỉ minh họa lifecycle, chưa thể dùng nguyên trạng trong production nếu Redis yêu cầu TLS, authentication, Cluster/Sentinel, connection timeout hoặc topology đặc thù. Khi dùng pool, cần cấu hình max total, max idle, thời gian chờ lấy connection, validation và chỉ số pool theo phiên bản Jedis.

**Không chia sẻ một `Jedis` instance thông thường cho nhiều thread.** Pool mới là đối tượng dùng chung; mỗi thread/request mượn và trả resource. Nếu quên đóng một `Jedis` đã mượn, pool có thể cạn và các request khác chờ hoặc timeout.

### 7.2. Lettuce có mô hình khác

Với Lettuce, `RedisClient` hoặc `RedisClusterClient` là đối tượng dài hạn; `StatefulRedisConnection` được thiết kế thread-safe cho nhiều thao tác thông thường và có thể dùng chung theo cách driver cho phép. Không bắt buộc tạo một connection cho từng request chỉ vì code sử dụng Redis.

Ví dụ minh họa với Lettuce đồng bộ:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

// Khởi tạo một lần ở bootstrap/DI; đóng khi ứng dụng dừng.
final class ProductRedisGateway implements AutoCloseable {
    private final RedisClient client;
    private final StatefulRedisConnection<String, String> connection;

    ProductRedisGateway(String redisUri) {
        this.client = RedisClient.create(redisUri);
        try {
            this.connection = client.connect();
        } catch (RuntimeException ex) {
            client.shutdown();
            throw ex;
        }
    }

    String read(String productId) {
        return connection.sync().get("product:" + productId);
    }

    @Override
    public void close() {
        try {
            connection.close();
        } finally {
            client.shutdown();
        }
    }
}
```

Đăng ký `ProductRedisGateway` ở phạm vi singleton (hoặc để DI container quản lý trực tiếp client/connection) và gọi `close()` khi ứng dụng dừng. Với blocking commands, giao dịch hoặc trường hợp cần isolation, dùng connection riêng theo khuyến nghị driver; không trộn các thao tác giữ connection lâu vào đường dùng chung.

Cần phân biệt Lettuce single-node và cluster, cách driver quản lý kết nối đến các node, reconnect và cơ chế pooling khi thực sự cần nhiều connection độc lập.

### 7.3. Sai lầm với pipeline và Redis transaction

Pool đủ lớn không bảo đảm lệnh chạy nhanh nếu:

- Mỗi request gửi hàng trăm lệnh tuần tự thay vì dùng batch/pipeline hợp lý.
- Connection bị giữ lâu do `BLPOP`, stream consumer, transaction hoặc Lua script nặng.
- Một hot key tạo nghẽn trên một Redis node.
- Timeout/retry gửi lại lệnh ghi không idempotent như `INCR` sau khi kết quả thực thi chưa xác định.

Nên tách connection cho công việc blocking, giới hạn đồng thời và kiểm soát retry; tránh quy mọi lỗi Redis thành “thiếu connection”.

## 8. Cassandra: CqlSession không phải transaction session ngắn hạn

### 8.1. Anti-pattern

```java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

// Sai: tạo CqlSession và pool/topology mới trên mỗi HTTP request.
try (CqlSession session = CqlSession.builder()
        .addContactPoint(new InetSocketAddress(host, 9042))
        .withLocalDatacenter(localDc)
        .build()) {

    var statement = SimpleStatement.newInstance(
        "SELECT status FROM orders_by_id WHERE order_id = ?",
        orderId
    );
    return session.execute(statement).one();
}
```

Ví dụ đã bind tham số thay vì ghép chuỗi CQL, nhưng **vẫn sai ở vòng đời CqlSession**. Session có bước khởi tạo metadata, thiết lập kết nối và quản lý pool; tạo mới mỗi request rất tốn kém. Với câu lệnh chạy thường xuyên, nên chuẩn bị `PreparedStatement` một lần và bind giá trị cho từng request như ví dụ sau.

### 8.2. Khởi tạo một lần và tái sử dụng prepared statement

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class CassandraConfiguration {
    @Bean(destroyMethod = "close")
    CqlSession cqlSession() {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress("cassandra.internal", 9042))
            .withLocalDatacenter("dc1")
            .build();
    }
}
```

Repository:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import java.util.Optional;
import java.util.UUID;

class CassandraOrderReader {
    private final CqlSession session;
    private final PreparedStatement selectById;

    CassandraOrderReader(CqlSession session) {
        this.session = session;
        this.selectById = session.prepare(
            "SELECT status FROM orders_by_id WHERE order_id = ?"
        );
    }

    Optional<String> readStatus(UUID orderId) {
        var row = session.execute(selectById.bind(orderId)).one();
        return row == null
            ? Optional.empty()
            : Optional.ofNullable(row.getString("status"));
    }
}
```

`CqlSession` có thể được dùng chung giữa các thread theo hợp đồng driver; `PreparedStatement` cũng được tái sử dụng và tạo `BoundStatement` theo từng thao tác. Session được đóng khi ứng dụng dừng. Ví dụ giả định bảng `orders_by_id` thực sự có partition key `order_id` kiểu UUID và cột `status text`.

Cassandra cần lưu ý:

- Driver có kết nối đến các node và quản lý node availability/load balancing.
- Request timeout, pool limits và speculative execution/retry làm thay đổi tải vật lý, không chỉ latency.
- Không tăng số session để che giấu query sai partition key hoặc thiếu replica đáp ứng consistency level.
- Cấu hình session theo data center, authentication, TLS và application profile; không tạo session cho từng partition/tenant một cách tùy tiện.

## 9. Neo4j: Driver dùng chung, Session ngắn hạn

### 9.1. Sai lầm phổ biến

```java
// Sai: mỗi request mở một Driver mới và đóng ngay sau truy vấn.
try (Driver driver = GraphDatabase.driver(
        neo4jUri,
        AuthTokens.basic(username, password))) {
    try (Session session = driver.session()) {
        return session.run("RETURN 1 AS ok").single()
            .get("ok").asInt();
    }
}
```

`Driver` quản lý connectivity, routing và connection pool. Khởi tạo/đóng liên tục khiến driver phải thiết lập lại phần lớn công việc này.

### 9.2. Quản lý Driver và Session theo đúng vòng đời

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
class Neo4jConfiguration {
    @Bean(destroyMethod = "close")
    Driver neo4jDriver() {
        return GraphDatabase.driver(
            System.getenv("NEO4J_URI"),
            AuthTokens.basic(
                System.getenv("NEO4J_USER"),
                System.getenv("NEO4J_PASSWORD")
            )
        );
    }
}
```

Một session ngắn hạn cho một thao tác:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import java.util.Optional;

class GraphOrderReader {
    private final Driver driver;

    GraphOrderReader(Driver driver) {
        this.driver = driver;
    }

    Optional<String> customerName(String customerId) {
        try (var session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {

            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (c:Customer {customerId: $id}) " +
                    "RETURN c.name AS name",
                    Map.of("id", customerId)
                );
                return result.hasNext()
                    ? Optional.of(result.next().get("name").asString())
                    : Optional.empty();
            });
        }
    }
}
```

Đây là nguyên tắc quan trọng của Neo4j: **Driver thread-safe, Session không dùng đồng thời qua nhiều thread**. Session cần được đóng sau unit of work để trả tài nguyên về pool. Transaction nên có vòng đời ngắn và query trả kết quả được tiêu thụ đầy đủ trong phạm vi transaction/session.

Managed transaction có thể được driver retry khi gặp lỗi transient phù hợp. Vì vậy callback trong `executeRead`/`executeWrite` không nên chứa side effect không idempotent ở hệ ngoài, như gửi email hoặc thanh toán, nếu chưa có cơ chế chống lặp.

## 10. Bảng tóm tắt vòng đời theo driver

| Hệ | Đối tượng nên dùng chung | Đối tượng nên tạo/đóng theo công việc | Lỗi thường gặp |
|---|---|---|---|
| MongoDB | `MongoClient`, các handle database/collection | Cursor, `ClientSession`/transaction | Tạo `MongoClient` mỗi request; không đóng cursor khi dừng sớm |
| Redis với Jedis | `JedisPool`/pool manager | `Jedis` được mượn, transaction/pipeline theo phạm vi | Tạo `new Jedis` trực tiếp hoặc quên trả resource; chia sẻ một Jedis giữa thread |
| Redis với Lettuce | `RedisClient` hoặc `RedisClusterClient`; connection thông thường theo quy tắc driver | Connection riêng cho blocking/transaction/isolation | Tạo client/connection mỗi request; trộn blocking với traffic dùng chung |
| Cassandra | `CqlSession`, `PreparedStatement` | Bound statement và kết quả từng query | Tạo `CqlSession`/prepare mỗi request |
| Neo4j | `Driver` | `Session`, transaction và result theo công việc | Tạo `Driver` mỗi request hoặc dùng một Session chung cho nhiều thread |

Tên API và cấu hình có thể khác theo driver version. Khi dùng Spring Data, reactive repository hoặc managed connector, hãy kiểm tra framework đã cấp và quản lý những đối tượng nào để tránh tạo duplicate pool.

## 11. Pool sizing: lớn hơn không luôn tốt hơn

Một pool nhỏ hơn nhu cầu có thể khiến request phải đợi. Một pool quá lớn hoặc quá nhiều Pod có thể đẩy database tới giới hạn socket, memory và công suất truy vấn. Đừng tăng max connections ngay khi thấy timeout.

### 11.1. Ước lượng từ công việc thực tế

Theo định luật Little:

```text
Số thao tác DB đồng thời (trung bình) ≈ request DB/giây × thời gian giữ kết nối (giây)

Ví dụ:
300 DB operations/giây × 0,040 giây ≈ 12 operations đang chạy trung bình.
```

Con số 12 là trung bình cho một luồng tải giả định; không phải kích thước pool tối ưu mặc định. Cần thêm biên độ cho burst, phân bố độ trễ tail, transaction dài, nhiều workload và cách driver phân bổ connection đến các node.

Ví dụ khác: một service có 20 Pod, mỗi Pod cấu hình pool tối đa 50 connection tới cùng một database endpoint. **Giới hạn cấu hình tiềm năng** là 20 × 50 = 1.000 connection, chưa tính admin, monitoring và các pool khác. Số connection thực tế không nhất thiết đạt 1.000; với MongoDB/Cassandra/cluster client, topology cũng ảnh hưởng số pool và cách phân bổ. Phải đọc đúng semantics của driver và quan sát phía database.

### 11.2. Các tham số cần nhìn cùng nhau

| Tham số | Khi đặt sai | Cách đo |
|---|---|---|
| Max connections/pool | Quá nhỏ thì queue; quá lớn có thể quá tải DB | Pool active/idle/wait, DB connections |
| Min idle/min pool size | Quá lớn khi scale-out gây connect storm | Socket count sau rollout, thời gian warm-up |
| Connection acquisition timeout | Quá dài giữ request; quá ngắn làm lỗi dưới burst có thể hấp thụ | Pool wait p95/p99, timeout |
| Connect/TLS timeout | Treo lâu khi node không liên lạc | Connect error và duration |
| Request/query timeout | Giữ connection lâu khi query chậm | DB latency, request deadline |
| Idle/lifetime/reconnect policy | Connection cũ/hỏng hoặc reconnect liên tục | Reset/reconnect rate |
| Retry/speculative attempt | Tải DB tăng khi có lỗi hoặc tail latency | Physical attempts per logical request |

Thiết kế timeout phải theo **ngân sách thời gian đầu-cuối của API**: thời gian chờ pool + mỗi attempt + backoff + tạo response không được vượt deadline nghiệp vụ. Pool acquisition chậm có thể là triệu chứng DB thật sự quá tải; retry ngay ở tầng service sẽ tăng số request đang chờ.

### 11.3. Không biến pool thành hàng đợi vô hạn

Khi pool cạn, có ba hướng cơ bản: đợi trong giới hạn hợp lý, từ chối/shed load có kiểm soát, hoặc tăng năng lực thật sau khi đo. Giới hạn số request đang chờ giúp ngăn request timeout hàng loạt và memory tăng vô hạn.

Không coi “mỗi request một client” là một cách né giới hạn pool. Nó chỉ **ẩn giới hạn đồng thời bằng cách tạo thêm pool** và đẩy quá tải xuống database.

## 12. Thread safety, async và transaction

### 12.1. Dùng chung đối tượng không đồng nghĩa chia sẻ mọi trạng thái

Một đối tượng client thread-safe có thể cho phép nhiều thread gọi lệnh đồng thời. Nhưng những trạng thái sau phải thuộc đúng công việc:

- Transaction context và session/connection không thread-safe.
- Cursor, page iterator, streaming subscription và buffer kết quả.
- Tham số nghiệp vụ, tenant ID, request deadline và trace context.
- Lệnh blocking dùng connection lâu hoặc transaction nhiều bước.
- Retry callback có side effect hoặc ghi dữ liệu không idempotent.

Nếu giữ session/transaction quá lâu, pool có thể cạn ngay cả khi số request thấp. Code chỉ đọc một trang cũng có thể giữ cursor trong lúc chạy tác vụ CPU nặng; nên giới hạn việc giữ tài nguyên database.

### 12.2. Reactive không tự chữa lỗi mở client liên tục

Trong reactive Java, việc tạo driver bên trong mỗi subscription hoặc mỗi signal có thể làm vấn đề tệ hơn vì một logical request có nhiều lần subscribe/retry.

Ví dụ anti-pattern về ý tưởng:

```java
// Pseudocode: tránh tạo client mới cho mỗi subscribe.
Mono.defer(() -> createNewDatabaseClientAndRead(id));
```

Thay vào đó, cấp reactive client dùng chung qua dependency injection và quản lý vòng đời subscription/cursor đúng hợp đồng driver. Không chặn event loop bằng query đồng bộ nếu không có chiến lược thực thi phù hợp.

### 12.3. Session không được lẫn với connection của pool

Với Neo4j, `Session` là đối tượng ngắn hạn và không thread-safe; mỗi request tạo session là **đúng** khi `Driver` được dùng chung. Với Cassandra, `CqlSession` là đối tượng dùng chung; mỗi request tạo `CqlSession` là **sai về vòng đời thông thường**. Tương tự, mượn `Jedis` từ pool mỗi request là đúng, nhưng tạo `JedisPool` mỗi request là sai.

Do đó, khi review code, câu hỏi chính xác là: **“Đang tạo đối tượng thuộc loại nào, ai sở hữu nó, ai đóng nó, và driver quản lý connection ở đâu?”**

## 13. Graceful shutdown, startup và health check

### 13.1. Khởi động

Client và pool thường được tạo ở startup; một số driver tạo socket lazily khi query đầu tiên chạy. Vì vậy, **bean được tạo thành công không tự chứng minh database sẵn sàng**.

- Nếu ứng dụng bắt buộc có database để nhận traffic, readiness nên phản ánh điều kiện thực sự cần.
- Tránh làm startup treo vô hạn khi database tạm thời không sẵn sàng; có timeout và khả năng retry có kiểm soát.
- Nếu nhiều Pod rollout cùng lúc, cấu hình min idle/warm-up và lịch triển khai để tránh cùng tạo quá nhiều connection.
- Không dùng lệnh ghi nặng hoặc quét dữ liệu trong probe định kỳ.

### 13.2. Shutdown

Khi nhận SIGTERM hoặc tiến trình dừng theo kế hoạch:

1. Chuyển readiness sang không nhận request mới nếu kiến trúc hỗ trợ.
2. Cho phép request/transaction đang xử lý hoàn thành trong grace period.
3. Đóng cursor/session và giải phóng tài nguyên được mượn.
4. Đóng client/pool dùng chung **một lần** ở cuối vòng đời ứng dụng.

Spring container có thể gọi `destroyMethod="close"`; không đóng tài nguyên sớm trong controller. Nếu một service chia sẻ client với nhiều component, **component tạo và sở hữu client** phải chịu trách nhiệm đóng, tránh component khác đóng khiến tất cả request đang chạy bị lỗi.

### 13.3. Health check nên đo đúng tín hiệu

Liveness không nên bị đánh DOWN chỉ vì một dependency NoSQL mất kết nối ngắn hạn. Readiness phụ thuộc vào hợp đồng phục vụ thực tế; một service còn phục vụ cache có thể vẫn cho phép một phần traffic. Bất kể quyết định readiness, phải có metrics về pool, connection acquisition, failed command, retry và thời gian phục hồi.

Đừng tạo client mới bên trong mỗi health probe: 100 Pod kiểm tra readiness mỗi 10 giây đã có thể tạo thêm 10 client/giây chỉ từ probe, trước cả traffic người dùng.

## 14. Đo đạc để xác minh đã sửa đúng lỗi

Một thay đổi từ “client per request” sang “shared client/pool” phải được kiểm chứng bằng **hành vi thực tế**, không chỉ vì code ngắn hơn.

| Chỉ số | Trước sửa có thể thấy | Kỳ vọng sau sửa nếu bottleneck là kết nối |
|---|---|---|
| Số lần tạo client | Xấp xỉ số logical requests | Gần số lần khởi động/reconfigure application instance |
| TCP/TLS handshakes/s | Tăng cùng request rate | Giảm và chủ yếu xuất hiện khi warm-up/reconnect |
| Pool active/idle/wait | Nhiều pool sống ngắn, khó quan sát | Pool ổn định, thấy được mức dùng và chờ |
| DB connection count | Dao động rất lớn hoặc tăng bất thường | Ổn định theo Pod và topology, dưới ngân sách |
| API p95/p99 latency | Có thể bao gồm chi phí tạo client | Giảm nếu chi phí tạo client đáng kể |
| Goodput | Giảm khi tải tăng dù query nhỏ | Tăng hoặc ổn định hơn trong cùng offered load |
| JVM threads/heap/GC | Nhiều object và tài nguyên nền ngắn hạn | Giảm chi phí quản lý client |
| Connect/acquisition timeout | Tăng trong failover và spike | Ít timeout do khởi tạo, nhưng vẫn cần xử lý lỗi DB thật |

Không kỳ vọng tất cả chỉ số đều cải thiện giống nhau. Nếu database đang nghẽn bởi scan/sort hoặc thiếu index, tái sử dụng client có thể giảm overhead kết nối nhưng không cứu query plan.

### 14.1. So sánh trước và sau theo cùng workload

Thiết kế thử nghiệm:

1. Seed cùng tập dữ liệu, index và topology; tránh đọc từ cache ở một lần chạy nhưng bỏ cache ở lần khác.
2. Dùng công cụ tạo tải theo **arrival rate cố định**, chẳng hạn 50, 100, 200, 400 requests/giây; ghi nhận mức tải thật được phát ra.
3. Chạy baseline với code cũ trong môi trường test cô lập, thu p50/p95/p99, error rate, pool wait, sockets, DB CPU.
4. Triển khai shared client/pool, dùng cùng cấu hình và workload để so sánh.
5. Thử pha có một node chậm/failover để xem client dài hạn cập nhật topology, reconnect và timeout.
6. Test thời gian shutdown và việc đóng tài nguyên, đảm bảo không có request mới sau drain.
7. Nếu p95 giảm nhưng error rate tăng, không kết luận thành công: xem lại giới hạn pool, offered load và ngân sách deadline.

Ví dụ k6 cho API read-only, dùng môi trường thử nghiệm:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    reads: {
      executor: 'constant-arrival-rate',
      rate: 200,
      timeUnit: '1s',
      duration: '5m',
      preAllocatedVUs: 100,
      maxVUs: 400,
    },
  },
};

export default function () {
  const res = http.get(
    __ENV.API_URL + '/orders/known-order',
    { timeout: '2s' }
  );
  check(res, { 'status 200': (r) => r.status === 200 });
}
```

Theo dõi `dropped_iterations`: nếu load generator không phát đủ request, không thể kết luận hệ thống chịu được đủ 200 requests/giây. Đồng thời xem connection count từ database và số lần tạo client trong ứng dụng; k6 chỉ thấy HTTP, không thấy số database attempts ẩn bên trong.

## 15. Kiểm thử vòng đời và concurrency

Không cần viết test chỉ để xác nhận có annotation `@Bean`, nhưng cần kiểm tra những hành vi dễ gây lỗi dưới tải.

### 15.1. Bộ test theo mục tiêu

| Test | Thiết lập | Bằng chứng đạt |
|---|---|---|
| T1: Shared client | Khởi tạo app, gửi nhiều request song song | Client/pool không được tạo theo mỗi request |
| T2: Borrow/return | Gửi lệnh Jedis thành công và ném exception có kiểm soát | Resource luôn được trả pool; active count giảm |
| T3: Session scope | Gửi nhiều request Neo4j đồng thời | Mỗi operation có session phù hợp, không chia sẻ session sai cách |
| T4: Connection exhaustion | Giới hạn pool thấp và tạo tải cao | Request chờ có timeout hoặc bị từ chối có kiểm soát; không mở pool mới |
| T5: Network timeout | Một node không phản hồi | Driver báo lỗi, reconnect/failover theo policy, không leak |
| T6: Shutdown | Tạo request đang chạy rồi SIGTERM | Drain có giới hạn, đóng client một lần, không crash loop |
| T7: Rollout scale-out | Tăng số Pod nhanh trong test | Connection count nằm trong ngân sách, không vượt DB limit |
| T8: Retry | Tạo lỗi tạm thời cho đọc và ghi | Retry được đo/giới hạn, ghi không bị thực thi lặp ngoài ý muốn |

### 15.2. Phát hiện client được tạo theo request

Một cách hữu ích là đưa **client factory** vào lớp bootstrap và ghi metric `nosql_client_created_total` chỉ khi tạo client. Trong môi trường test, gửi 1.000 request song song rồi kiểm tra số lần tạo client gắn với số **application instance/cấu hình**, không gắn với 1.000 request. Giới hạn số lần khởi tạo kỳ vọng phải tính thêm các client riêng phục vụ analytics/admin nếu thực sự có.

Mã giả:

```text
bootApplication()
initialCount = nosql_client_created_total

sendConcurrentRequests(1000)

assert noNewUnmanagedClientWasCreated()
assert allBorrowedResourcesReturned()
assert poolActiveReturnsToSteadyState()
assert errorRateAndLatencyWithinExpectedBudget()
```

Đây là kiểm tra hành vi và tài nguyên. Không cần ép metric bằng đúng 1 cho mọi topology, vì một ứng dụng có thể chủ động quản lý nhiều pool khác nhau. Nếu framework tự tạo client, hãy đo trực tiếp lifecycle của bean hoặc pool thay vì thêm constructor tự chế.

### 15.3. Test exception path

Lỗi thường chỉ lộ khi có exception:

```java
try (Jedis jedis = jedisPool.getResource()) {
    String value = jedis.get(key);
    validate(value); // Có thể ném exception.
    return value;
} // Vẫn đóng/hoàn trả connection khi validate thất bại.
```

Với Neo4j, dùng `try (Session session = driver.session())` và đảm bảo result/transaction được xử lý trong phạm vi session. Với MongoDB, đóng cursor hoặc ClientSession trong mọi đường ra; không dựa vào GC để giải phóng tài nguyên đúng hạn.

## 16. Sai lầm liên quan nhưng khác nguyên nhân

| Trường hợp | Có phải “mở client mỗi request”? | Hướng xử lý |
|---|---|---|
| Shared client, query thiếu index | Không | Phân tích query plan và index |
| Shared pool nhưng quên `close()` resource Jedis | Không; là leak pool | Try-with-resources, metrics active/leak |
| Một Neo4j Session singleton cho toàn API | Không; sai thread-safety/vòng đời | Driver singleton, Session per work |
| Cassandra `CqlSession` tạo mỗi request | Có | Session chung, prepare trước |
| Retry 5 lần khi DB quá tải | Không | Deadline, backoff, retry budget và load shedding |
| Redis pipeline giữ connection quá lâu | Không | Giới hạn batch, dành connection riêng |
| Mỗi tenant tạo một MongoClient không giới hạn | Có dạng mở rộng | Client registry có quota, eviction và lifecycle |
| Tăng max pool cho mọi Pod không tính số Pod | Không | Connection budget toàn cụm |
| Dùng client đã `close()` sau hot reload | Không; lifecycle bị quản lý sai | Đồng bộ việc thay cấu hình, đóng old pool sau drain |
| API tạo mới client trong health check | Có | Dùng client đã quản lý, probe nhẹ |

## 17. Bài thực hành: sửa Order API chạy với bốn hệ NoSQL

**Bối cảnh:** Một ứng dụng Spring Boot có bốn đường truy cập:

- `GET /orders/{id}` đọc MongoDB.
- `GET /cache/products/{id}` đọc Redis.
- `GET /events/{orderId}` đọc Cassandra.
- `GET /recommendations/{customerId}` truy vấn Neo4j.

Mã ban đầu có anti-pattern: mỗi endpoint tự khởi tạo driver/client, thực hiện một truy vấn rồi đóng. Trong môi trường 10 Pod, p99 tăng khi request rate vượt 500 requests/giây và database báo nhiều kết nối.

### 17.1. Công việc cần thực hiện

1. Xác định với từng endpoint đối tượng **client/pool cần tái sử dụng** và đối tượng nào phải tạo/đóng cho một request.
2. Chuyển các client sang singleton bean hoặc thành phần bootstrap có vòng đời rõ; mọi service nhận qua dependency injection.
3. MongoDB: tái sử dụng `MongoClient`, projection đúng nhu cầu, đóng cursor nếu dừng duyệt sớm.
4. Redis: chọn JedisPool và try-with-resources hoặc Lettuce connection theo đặc tính workload; tách lệnh blocking.
5. Cassandra: tái sử dụng `CqlSession` và `PreparedStatement`, bind tham số mỗi request.
6. Neo4j: tái sử dụng `Driver` nhưng tạo/đóng `Session` cho mỗi đơn vị công việc.
7. Đặt connection/pool budget theo số Pod, timeout chờ pool, truy vấn, retry và khả năng database.
8. Gắn các metrics client-created, connection active/idle/wait, reconnect, command latency, request p95/p99 và error rate.
9. Kiểm chứng qua test exception, concurrent requests, failover và graceful shutdown.

### 17.2. Kịch bản đo minh họa

| Giai đoạn | Offered load | Điều kiện | Câu hỏi kiểm chứng |
|---|---:|---|---|
| A | 50 RPS | Mọi node khỏe | Chi phí khởi tạo có xuất hiện ngay cả khi tải thấp? |
| B | 200 RPS | Mọi node khỏe | Kết nối và p95 có tăng theo RPS? |
| C | 500 RPS | Mọi node khỏe | Có cạn pool, queue tăng hoặc server chạm limit? |
| D | 200 RPS | Một node chậm/failover | Client dùng chung có reconnect và trả lỗi đúng hạn không? |
| E | 200 RPS | Graceful rolling deployment | Có connection storm khi Pod mới được tạo không? |

Giữ dữ liệu, truy vấn, index, số Pod và arrival rate tương đương giữa bản cũ và bản sửa. Không kết luận “đã tối ưu” nếu chỉ tăng pool limit khiến server có thêm việc đang chờ mà goodput vẫn giảm.

### 17.3. Các câu hỏi kiểm tra hiểu bài

1. Vì sao tạo `MongoClient` mỗi request dù có try-with-resources vẫn gây tốn tài nguyên?
2. Tại sao `JedisPool` dùng chung nhưng đối tượng `Jedis` mượn từ pool cần đóng sau thao tác?
3. Vì sao không áp dụng quy tắc “Session per request” giống nhau cho Neo4j `Session` và Cassandra `CqlSession`?
4. Nếu 30 Pod cùng dùng pool tối đa 100 connection, cần kiểm tra giới hạn nào ở database?
5. Khi thấy `pool_wait_p99` tăng, vì sao mở thêm client không phải lời giải bền vững?
6. Điều gì xảy ra nếu một component gọi `sharedDriver.close()` trong lúc các component khác còn xử lý request?
7. Vì sao một test chỉ với một request tuần tự không phát hiện rò rỉ resource hoặc tạo pool quá nhiều?

**Tiêu chí nghiệm thu:** Vòng đời client/pool được quản lý ở cấp ứng dụng, session/resource ngắn hạn được trả đúng, số lần tạo client không tăng theo request count, goodput và p95/p99 được đo dưới cùng tải, các lỗi mạng/timeout không gây leak hoặc tạo pool không kiểm soát.

## 18. Checklist cho code review

- [ ] Không có `new MongoClient/MongoClients.create`, `new JedisPool`, `CqlSession.builder().build()` hoặc `GraphDatabase.driver` trong method xử lý request.
- [ ] Client/pool dùng chung được cấu hình từ bootstrap/DI và đóng khi ứng dụng shutdown.
- [ ] Không tạo bean trùng nếu framework đã tự cấu hình client.
- [ ] Redis `Jedis` borrowed được đóng trong `try-with-resources`; không chia sẻ instance sai thread-safety.
- [ ] MongoDB cursor và ClientSession được đóng đúng phạm vi sử dụng.
- [ ] Cassandra CqlSession và prepared statement được tái sử dụng đúng cách.
- [ ] Neo4j Driver được dùng chung; Session/transaction chỉ sống trong một đơn vị công việc.
- [ ] Pool size, acquisition timeout và deadline được đặt theo workload và số Pod.
- [ ] Retry/circuit breaker không biến dependency outage thành connect storm.
- [ ] Có metrics về connection count, pool wait, reconnect, errors và latency tail.
- [ ] Health check không tạo client mới và không gây query storm.
- [ ] Graceful shutdown cho phép drain rồi mới đóng shared client.
- [ ] Có integration/load test chứng minh sửa lỗi và không phát sinh leak.

## 19. Ghi nhớ

Lỗi **mở client hoặc kết nối mới cho mỗi yêu cầu** thường bị che giấu ở môi trường ít tải: code chạy đúng nhưng làm lại handshake, authentication, topology discovery và tạo pool liên tục. Cách sửa phụ thuộc đúng tầng tài nguyên: giữ client/driver/pool dùng chung, còn resource giao dịch hoặc mượn từ pool phải được đóng đúng thời điểm.

Với Java truy cập MongoDB, Redis, Cassandra và Neo4j, hãy kiểm tra **vòng đời, thread safety, giới hạn pool và số kết nối toàn cụm** trước khi tối ưu timeout hay tăng pool size. Đo độ trễ, goodput, connection acquisition, reconnect và tài nguyên database dưới tải thực tế để chứng minh hệ thống đã bớt chi phí kết nối và phục hồi ổn định hơn khi xảy ra lỗi.
