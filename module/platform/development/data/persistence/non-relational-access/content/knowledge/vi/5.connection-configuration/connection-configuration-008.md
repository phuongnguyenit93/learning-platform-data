# Cấu hình môi trường phát triển, kiểm thử và triển khai

Một ứng dụng Java có thể kết nối MongoDB, Redis, Cassandra hoặc Neo4j thành công trên máy lập trình nhưng thất bại sau khi đưa lên CI hoặc production vì tên máy chủ khác nhau, thiếu TLS, secret không được cấp, sai datacenter, cạn pool kết nối hoặc hệ lưu trữ chưa sẵn sàng. Do đó, **cấu hình kết nối là một phần của kiến trúc truy cập dữ liệu**, ảnh hưởng trực tiếp đến tính đúng đắn, khả năng phục hồi, bảo mật và hiệu năng.

Bài học thuộc chương **Kết nối và cấu hình** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Phạm vi là cách ứng dụng Java tổ chức cấu hình theo môi trường cho bốn nhóm NoSQL: document (MongoDB), key–value (Redis), wide-column (Cassandra) và graph (Neo4j). Những quyết định về driver, đọc/ghi, chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi cần được kiểm tra trên các môi trường gần với thực tế triển khai.

Sau bài học, người học có thể:

- Phân biệt mục tiêu, vòng đời dữ liệu và cấu hình cần thiết ở **development**, **test/CI**, **staging** và **production**.
- Đưa endpoint, xác thực, TLS, timeout và pool ra khỏi mã nguồn; kiểm tra cấu hình bắt buộc khi khởi động.
- Khởi tạo và quản lý vòng đời client/driver Java phù hợp với MongoDB, Redis, Cassandra và Neo4j.
- Sử dụng dịch vụ cục bộ hoặc container tạm thời để kiểm thử tích hợp, tránh phụ thuộc một database dùng chung.
- Thiết kế quy trình triển khai có kiểm tra kết nối, quản lý secret, migration, quan sát lỗi và khôi phục.

## 1. Mỗi môi trường có mục tiêu khác nhau

| Môi trường | Mục tiêu | Dữ liệu và hạ tầng | Chính sách cấu hình điển hình |
| --- | --- | --- | --- |
| **Development (dev)** | Thử tính năng nhanh, có thể tái tạo | Dữ liệu giả, database local/container; có thể chỉ bật engine đang dùng | Endpoint local; log đủ chẩn đoán; credential riêng cho dev; có thể xóa và tạo lại dữ liệu |
| **Integration test/CI** | Chứng minh driver, mapper, truy vấn, index và retry hoạt động | Container hoặc database test cách ly cho từng job; fixture cố định | Endpoint cấp động; test tạo schema/index; timeout có giới hạn; dọn dữ liệu sau test |
| **Staging/pre-production** | Tập dượt triển khai, kiểm thử cấu hình, migration và hiệu năng đại diện | Cấu trúc gần production, dữ liệu tổng hợp hoặc đã ẩn danh | TLS, IAM/secret manager, phân quyền, giám sát, quy trình rollout tương tự production |
| **Production (prod)** | Phục vụ lưu lượng thật với SLO và yêu cầu bảo mật | Cluster có replica/backup, giám sát, kế hoạch mở rộng | TLS phù hợp, secret luân chuyển, pool/timeout đã đo, kết nối qua mạng được kiểm soát |

**Không dùng chung namespace dữ liệu/credentials giữa test và production.** Một test dọn toàn bộ collection, flush Redis hoặc tạo lại keyspace nếu nhầm endpoint có thể gây hư hại dữ liệu. Vì vậy, tài khoản CI cần bị giới hạn quyền vào tài nguyên test và môi trường triển khai cần xác nhận đích rõ ràng.

Điểm khác nhau giữa các môi trường nên nằm ở **giá trị cấu hình và hạ tầng**. Cùng một phiên bản ứng dụng cần thực hiện các quy tắc nghiệp vụ như nhau; không nên có nhánh mã “nếu prod thì bỏ validation” hay một đường ghi khác chưa được kiểm thử.

## 2. Nhóm cấu hình cần quản lý

Một cấu hình database thường có các nhóm sau:

| Nhóm | Thuộc tính ví dụ | Vì sao cần |
| --- | --- | --- |
| Định tuyến | URI, hostname, cổng, DNS, seed nodes, routing | Định vị đúng cluster và có thể tìm các node |
| Phạm vi dữ liệu | MongoDB database/collection, Redis prefix, Cassandra keyspace, Neo4j database | Tránh ghi nhầm tenant, môi trường hoặc ứng dụng |
| Xác thực | Username/password, token, TLS client certificate, IAM | Cấp quyền tối thiểu cho dịch vụ |
| Bảo mật đường truyền | TLS, truststore/CA, hostname verification | Xác minh máy chủ và bảo vệ dữ liệu truyền |
| Khả năng chịu lỗi | Connection timeout, request timeout, retry, backoff | Tránh chờ vô hạn, xác định hành vi khi kết quả ghi chưa rõ |
| Tài nguyên | Pool size, số kết nối, paging/fetch size, buffer | Tránh cạn tài nguyên cả ở client lẫn server |
| Hành vi dữ liệu | Read/write concern, consistency level, session, transaction | Đáp ứng yêu cầu nhất quán và tính nguyên tử |
| Vận hành | Log, metrics, tracing, health/readiness, shutdown | Phát hiện lỗi và triển khai an toàn |

Các giá trị cần cấu hình **từng phần theo workload**. Không có một con số timeout hoặc pool chung cho tất cả MongoDB, Redis, Cassandra và Neo4j. Tăng pool khi câu lệnh chậm có thể khiến server quá tải hơn.

### Phân biệt configuration, secret và state

- **Configuration:** endpoint, database name, pool size, timeout, feature flag; có thể ghi trong file cấu hình không chứa bí mật.
- **Secret:** password, token, private key; lấy từ biến môi trường được cấp bảo vệ, secret store hoặc workload identity và chỉ dùng tại nơi cần thiết.
- **State:** bản ghi, chỉ mục, keyspace, dữ liệu migration, backup; không được coi là cấu hình và không nên xóa bằng cách đổi profile.

Không để password thật trong `application.yml`, mã nguồn, image container, log, chuỗi lỗi hay cấu hình commit vào Git. Biến môi trường vẫn có thể bị lộ qua hệ quản trị, diagnostics hoặc quyền truy cập máy; dùng secret manager hoặc tệp mount có quyền hạn phù hợp khi có thể. **Không in toàn bộ MongoDB URI hoặc Redis URL** nếu chúng có chứa user/password.

## 3. Một hợp đồng cấu hình chung cho ứng dụng Java

Ứng dụng nên có điểm đọc cấu hình xác định, kiểm tra bắt buộc khi khởi động và chỉ khởi tạo driver cho những kho thực sự sử dụng. Ví dụ đối với adapter MongoDB:

```java
import java.time.Duration;
import java.util.Map;

public record MongoConnectionConfig(String uri, Duration requestTimeout) {
    public MongoConnectionConfig {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("APP_MONGO_URI is required");
        }
        if (requestTimeout == null || requestTimeout.isZero()
                || requestTimeout.isNegative()) {
            throw new IllegalArgumentException("APP_MONGO_TIMEOUT_MS must be positive");
        }
    }

    public static MongoConnectionConfig fromEnvironment(Map<String, String> env) {
        String uri = env.get("APP_MONGO_URI");
        String timeout = env.getOrDefault("APP_MONGO_TIMEOUT_MS", "5000");
        long millis;
        try {
            millis = Long.parseLong(timeout);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("APP_MONGO_TIMEOUT_MS is not a number", ex);
        }
        return new MongoConnectionConfig(uri, Duration.ofMillis(millis));
    }
}
```

Ứng dụng đọc:

```java
MongoConnectionConfig cfg = MongoConnectionConfig.fromEnvironment(System.getenv());
```

Ví dụ chỉ kiểm tra sự tồn tại và giá trị dương; adapter cần tiếp tục xác thực định dạng URI, chính sách TLS và các giới hạn vận hành phù hợp trước khi mở client. Thông báo lỗi chỉ nêu **tên biến**. Tránh đưa nguyên giá trị cấu hình chứa secret vào exception hoặc log.

Đối với Spring Boot, có thể sử dụng `@ConfigurationProperties` để bind và validate cấu hình có kiểu, rồi tạo Bean cho driver. Khi dùng Spring Data hoặc auto-configuration, kiểm tra đúng tên thuộc tính của **phiên bản framework** đang chạy để tránh vừa khởi tạo driver thủ công, vừa vô tình tạo thêm client/pool từ cơ chế tự động.

### Cấu hình bằng biến môi trường

Có thể định nghĩa nhóm tên nhất quán:

```text
# Chỉ những biến ứng dụng thực sự cần mới là bắt buộc
APP_MONGO_URI
APP_MONGO_DATABASE
APP_REDIS_URI
APP_REDIS_PREFIX
APP_CASSANDRA_CONTACT_POINTS
APP_CASSANDRA_LOCAL_DC
APP_CASSANDRA_KEYSPACE
APP_NEO4J_URI
APP_NEO4J_DATABASE
APP_NEO4J_USERNAME
APP_NEO4J_PASSWORD

# Ví dụ các giá trị điều chỉnh theo ứng dụng
APP_DATA_CONNECT_TIMEOUT_MS=3000
APP_DATA_REQUEST_TIMEOUT_MS=5000
APP_DATA_MAX_CONNECTIONS=30
```

Một ứng dụng chỉ dùng MongoDB không cần yêu cầu biến Redis, Cassandra và Neo4j. Khóa cấu hình chung cũng không nhất thiết phải chuyển nguyên xi cho cả bốn driver: mỗi driver diễn giải timeout, pool và routing khác nhau; adapter phải ánh xạ rõ và giữ giới hạn phù hợp.

Trong trường hợp ứng dụng dùng profile, file cấu hình có thể tham chiếu biến môi trường:

```yaml
# Ví dụ cấu hình ứng dụng tự định nghĩa, không phải tên thuộc tính
# auto-configuration mặc định của bất kỳ framework nào.
app:
  data:
    mongodb:
      uri: ${APP_MONGO_URI}
      database: ${APP_MONGO_DATABASE}
    connect-timeout-ms: ${APP_DATA_CONNECT_TIMEOUT_MS:3000}
    request-timeout-ms: ${APP_DATA_REQUEST_TIMEOUT_MS:5000}
```

Giá trị `APP_MONGO_URI` phải được cấp ở môi trường dùng adapter MongoDB. Không cần ghi URI chứa mật khẩu trong YAML. Các giá trị `3000` và `5000` ở đây là **ví dụ để bắt đầu thử nghiệm**, cần đo lại theo latency, SLO, chính sách retry và khả năng chịu tải.

## 4. Cấu hình development: tái tạo được và không phụ thuộc máy cá nhân

Môi trường dev cần khởi tạo nhanh, cố định phiên bản dịch vụ và có cách xóa hoặc nạp lại dữ liệu giả. Có thể dùng Docker Compose cho các kho đang làm việc. Ví dụ dưới đây minh họa một stack **chỉ dành cho máy phát triển**, với MongoDB và Redis chạy mặc định; Cassandra và Neo4j được bật khi cần:

```yaml
# compose.dev.yml (minh họa; pin phiên bản cụ thể đã được kiểm thử
# trong dự án thay cho tag dạng major khi vận hành lâu dài)
services:
  mongo:
    image: mongo:7
    ports:
      - "127.0.0.1:27017:27017"

  redis:
    image: redis:7-alpine
    ports:
      - "127.0.0.1:6379:6379"

  cassandra:
    image: cassandra:5.0
    profiles: ["wide-column"]
    ports:
      - "127.0.0.1:9042:9042"

  neo4j:
    image: neo4j:5
    profiles: ["graph"]
    environment:
      NEO4J_AUTH: "none"
    ports:
      - "127.0.0.1:7474:7474"
      - "127.0.0.1:7687:7687"
```

Các dịch vụ trong ví dụ chạy **không có xác thực**, chỉ phù hợp với dữ liệu giả trên máy cá nhân đã bảo vệ và các cổng được bind vào loopback. Không sao chép cấu hình này sang staging/production hoặc host công khai. Cassandra và Neo4j có thể tiêu thụ nhiều bộ nhớ; chọn profile phù hợp chức năng đang phát triển.

Các lệnh sử dụng:

```bash
docker compose -f compose.dev.yml up -d
docker compose -f compose.dev.yml --profile wide-column up -d
docker compose -f compose.dev.yml --profile graph up -d
docker compose -f compose.dev.yml down
```

`down` dừng và xóa container/network do Compose tạo; với cấu hình không có volume lưu bền như ví dụ, dữ liệu container không được bảo đảm còn sau khi tạo lại container. Không dùng `down -v` với volume chứa dữ liệu cần giữ. Trong môi trường phát triển nghiêm túc, có thể khai báo named volumes và một lệnh reset dữ liệu giả có chủ đích.

### Phân biệt hostname từ máy host và từ container

| Ứng dụng Java chạy ở đâu? | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Trực tiếp trên máy lập trình | `localhost:27017` | `localhost:6379` | `localhost:9042` | `bolt://localhost:7687` |
| Container cùng mạng Compose | `mongo:27017` | `redis:6379` | `cassandra:9042` | `bolt://neo4j:7687` |
| CI/prod | Endpoint được cấp riêng | Endpoint được cấp riêng | Seed/contact points và datacenter phù hợp | Endpoint/routing cluster phù hợp |

`localhost` trong **container ứng dụng** là container đó, không phải container database. Đó là nguyên nhân phổ biến khiến cấu hình hoạt động khi chạy từ IDE nhưng thất bại khi container hóa ứng dụng.

Cassandra có thể quảng bá địa chỉ kết nối của node sau bước discovery; khi chạy khác mạng/container cần kiểm tra cấu hình quảng bá địa chỉ và route, không chỉ kiểm tra cổng `9042` có mở hay không. MongoDB replica set, Redis Cluster và Neo4j cluster cũng có cơ chế discovery/routing; endpoint seed truy cập được chưa đủ bảo đảm toàn bộ node được định tuyến đúng.

### Dữ liệu giả và bootstrap

Development cần các thao tác có thể lặp lại:

1. Tạo database/keyspace/constraint/index theo cơ chế migration/khởi tạo có kiểm soát.
2. Nạp fixture giả có kích thước đại diện: vài đơn hàng, key TTL, một số phân vùng theo thời gian và graph nhỏ.
3. Có cách reset namespace dev mà không động đến môi trường khác.
4. Giữ một README vận hành tại dự án về lệnh khởi động và biến môi trường; bài học này chỉ mô tả quy trình.

Không nên dựa vào thứ tự `docker compose up` như bằng chứng database đã sẵn sàng. Container ở trạng thái “running” có thể còn đang khởi tạo, đặc biệt với Cassandra. Dùng health check/readiness hoặc cơ chế retry kết nối có giới hạn.

## 5. Cấu hình kiểm thử: cách ly và sát hành vi driver

**Unit test** cho quy tắc nghiệp vụ/mapper thuần Java có thể dùng đối tượng trong bộ nhớ, không cần database. **Integration test** phải chạm đến driver và engine thật để phát hiện khác biệt về serialization, index, transaction, TTL, query, paging và lỗi kết nối.

Một chiến lược phổ biến:

- Mỗi test suite hoặc mỗi job CI sở hữu database/container tạm thời; không dùng chung tài khoản vào kho production.
- Endpoint của test được cấp động sau khi container sẵn sàng; không hardcode `localhost:27017` cho mọi runner.
- Fixture có dữ liệu bình thường và trường hợp khó: document thiếu field, key hết hạn, partition lớn, node có nhiều cạnh.
- Test thiết lập schema/constraint/index và dọn namespace có kiểm soát, không giả định database đã được chuẩn bị thủ công.
- Test concurrency và failure mode thiết yếu; không chỉ kiểm tra “ping thành công”.

### Ví dụ kiểm thử tích hợp MongoDB bằng Testcontainers

Đây là ví dụ JUnit 5 với Testcontainers MongoDB module; tên artifact/package có thể thay đổi theo major version Testcontainers, nên khóa phiên bản phụ thuộc tương thích của dự án:

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class MongoOrderRepositoryIT {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer("mongo:7");

    @Test
    void readsWrittenDocument() {
        try (MongoClient client = MongoClients.create(mongo.getReplicaSetUrl())) {
            var collection = client.getDatabase("orders_it")
                .getCollection("orders");

            collection.insertOne(new Document("_id", "O-101")
                .append("statusCode", "CREATED"));

            var doc = collection.find(new Document("_id", "O-101")).first();
            assertEquals("CREATED", doc.getString("statusCode"));
        }
    }
}
```

Test trên chứng minh kết nối và CRUD cơ bản; bài kiểm thử repository thực tế cần thêm tính đúng đắn của mapper, index, cập nhật theo phiên bản, lỗi và số lượng request. Testcontainers cần container runtime sẵn có trên CI. Phụ thuộc Maven/Gradle và API trong code phải được đồng bộ với version Testcontainers cùng driver được dự án chọn.

Với Redis, có thể dùng GenericContainer và cấu hình `RedisClient`/Lettuce hoặc Jedis từ host/port đã publish. Với Cassandra, cần đợi node sẵn sàng và tạo keyspace/schema trước test; kiểm tra `localDatacenter`, paging, timeout, conditional write nếu dùng. Với Neo4j, dùng Neo4j container module và chạy constraint/Cypher phục vụ bài test. Mỗi engine nên có integration test cho **query thật** mà adapter sử dụng.

### Test cần phân lớp và đặt kỳ vọng rõ

| Loại kiểm thử | Kiểm tra | Ví dụ |
| --- | --- | --- |
| Unit | Quy tắc và ánh xạ không cần IO | Domain `Order` từ chối trạng thái sai |
| Mapper/codec | Đọc và viết format, trường tùy chọn, schema cũ | BSON datetime và giá tiền không đổi nghĩa |
| Repository integration | Driver, index, truy vấn, transaction/conditional update | MongoDB update version; Cassandra query partition |
| Resilience integration | Timeout, mất kết nối, kết quả ghi không rõ, retry | Không tạo trùng lệnh thanh toán khi timeout |
| Performance/staging | SLO với tải và dữ liệu có phân phối đại diện | P99 đọc khi đồng thời có ghi và backup |

Không nên lạm dụng `Thread.sleep` để chờ database khởi động hoặc TTL hết hạn. Dùng readiness có timeout và kiểm tra điều kiện cuối cùng trong một khoảng giới hạn. Test TTL/phân tán có thể không quan sát kết quả chính xác tại một mili giây cố định.

## 6. Kết nối Java: tạo một lần, đóng đúng vòng đời

Driver là thành phần có kết nối mạng, thread và pool. Trong phần lớn ứng dụng, **client/driver/session nên được tạo theo vòng đời ứng dụng**, và request nghiệp vụ mượn tài nguyên từ pool. Tạo client mới cho mỗi HTTP request có thể gây tốn socket, handshake và thread.

| Engine | Đối tượng kết nối chính trong Java | Ví dụ quyết định cấu hình |
| --- | --- | --- |
| MongoDB | `MongoClient` của MongoDB Java Driver | Connection string, TLS, pool, server selection, read/write concern |
| Redis | `RedisClient` và `StatefulRedisConnection` của Lettuce hoặc client Jedis | Endpoint, TLS, timeout, topology; connection có thể dùng chung tùy API/client |
| Cassandra | `CqlSession` của DataStax/Apache Java Driver | Contact points, local datacenter, keyspace, TLS, request timeout, execution profile |
| Neo4j | `Driver` của Neo4j Java Driver, `Session`/transaction cho thao tác | Routing URI, auth, TLS, pool, database, transaction timeout |

Nhiều API và tên lớp thay đổi theo phiên bản; luôn căn chỉnh với bộ dependency đã khóa của ứng dụng. Bảng này mô tả **cách tổ chức vòng đời**, không bảo đảm các client của bốn hệ có cùng tính thread-safe hoặc cách chia sẻ session.

### MongoDB Java Driver

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;

import java.util.concurrent.TimeUnit;

public final class MongoClientFactory {
    public static MongoClient create(String uri) {
        MongoClientSettings settings = MongoClientSettings.builder()
            .applyConnectionString(new ConnectionString(uri))
            .applyToSocketSettings(s -> s.connectTimeout(3, TimeUnit.SECONDS))
            .applyToConnectionPoolSettings(p -> p.maxSize(30))
            .build();
        return MongoClients.create(settings);
    }
}
```

Dùng một `MongoClient` dùng chung; đóng khi shutdown. URI production có thể dùng DNS seed list hoặc nhiều host, kèm `tls=true`, authentication database và các tùy chọn phù hợp. `connectTimeout` ở ví dụ trên chỉ kiểm soát một pha kết nối; còn **server selection timeout, thời gian thực thi yêu cầu và deadline ở application** phải được cân nhắc riêng. `maxSize=30` là giá trị minh họa, không phải kích thước pool khuyến nghị chung.

### Redis (ví dụ Lettuce)

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.RedisURI;
import io.lettuce.core.api.StatefulRedisConnection;

import java.time.Duration;

public final class RedisConnectionExample {
    public static void run(String redisUrl) {
        RedisURI uri = RedisURI.create(redisUrl);
        RedisClient client = RedisClient.create(uri);
        client.setDefaultTimeout(Duration.ofSeconds(3));

        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            String value = connection.sync().get("demo:key");
            System.out.println(value == null ? "Key missing" : "Key exists");
        } finally {
            client.shutdown();
        }
    }
}
```

Đây là ví dụ vòng đời độc lập. Với ứng dụng server, tạo `RedisClient` và connection phù hợp lúc startup thay vì mỗi request gọi `create()/connect()/shutdown()`. URI `redis://` thường dùng kết nối không TLS; `rediss://` dùng TLS khi client/server hỗ trợ. Với Redis Cluster cần client/topology cấu hình cho cluster, không giả định một endpoint standalone đủ để xử lý `MOVED`/failover. TTL và key prefix theo môi trường cũng phải nằm trong thiết kế.

### Cassandra Java Driver

```java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public final class CassandraSessionFactory {
    public static CqlSession create(
            String host, int port, String localDc) {
        return CqlSession.builder()
            .addContactPoint(new InetSocketAddress(host, port))
            .withLocalDatacenter(localDc)
            .build();
    }
}
```

Đoạn ví dụ chỉ kết nối node local hoặc test: production thường cần nhiều contact point/endpoint quản lý cluster, authentication, TLS và cấu hình cloud provider thích hợp. `localDc` phải khớp datacenter thực sự của cluster; sai tên có thể dẫn đến lỗi kết nối hoặc chọn sai node. Keyspace có thể chọn ở `session` hoặc ghi trong câu CQL theo thiết kế; migration tạo keyspace/schema nên là bước có kiểm soát.

### Neo4j Java Driver

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jDriverFactory {
    public static Driver create(String uri, String user, String password) {
        return GraphDatabase.driver(uri, AuthTokens.basic(user, password));
    }
}
```

`Driver` dùng chung theo vòng đời ứng dụng; session và transaction được tạo theo thao tác, rồi đóng đúng cách. Trong cluster, `neo4j://` dùng routing, còn cấu hình URI TLS được chọn theo hạ tầng, chẳng hạn `neo4j+s://` với chứng chỉ phù hợp. Khác biệt giữa URI routing và direct cần được xác nhận theo topology; không thay đổi scheme bằng suy đoán. Khi triển khai, gọi kiểm tra kết nối có deadline và định danh database đích trong thao tác/query service.

## 7. Bảo mật kết nối giữa các môi trường

### TLS và xác minh máy chủ

Kết nối production nên đáp ứng chính sách TLS của tổ chức hoặc nhà cung cấp dịch vụ. Cần:

- Cấp CA/truststore phù hợp cho client Java; kiểm tra hostname của endpoint với chứng chỉ.
- Với mTLS, cấp client certificate và private key qua secret store hoặc mount có quyền hạn hạn chế.
- Không vô hiệu hóa xác minh chứng chỉ để “cho chạy được” trong staging/prod.
- Kiểm tra việc xoay vòng chứng chỉ/secret, thời điểm client tái kết nối và cách xử lý khi credential hết hạn.
- Xem URI và error log trước khi ghi để loại bỏ username/password, token và thông tin nhạy cảm.

Các engine có hình thức cấu hình riêng:

| Engine | Điểm bảo mật cần xác nhận |
| --- | --- |
| MongoDB | TLS và trust chain, auth source/mechanism phù hợp, quyền theo database/collection |
| Redis | `rediss://` hoặc cấu hình TLS tương ứng, ACL/quyền key/command và chính sách Redis Cluster |
| Cassandra | SSL/TLS trên native protocol, authentication, quyền keyspace/table, datacenter/seed config |
| Neo4j | URI scheme và TLS policy, username/password hoặc cơ chế auth hỗ trợ, quyền database/role |

Không đưa một mật khẩu toàn quyền vào mọi workload. Dịch vụ chỉ đọc nên dùng account có quyền đọc tương ứng; job migration có thể dùng account riêng có quyền thay đổi schema. Nếu dùng shared cluster, prefix/keyspace/database không thay thế kiểm soát quyền ở server.

### Các profile phải từ chối cấu hình nguy hiểm

Một số guardrail có thể kiểm tra khi khởi động:

- Nếu `ENVIRONMENT=prod` và endpoint trỏ về `localhost` hoặc dùng phương thức auth không phù hợp, thất bại sớm.
- Bắt buộc có database/keyspace và tên môi trường; không dùng database mặc định do quên cấu hình.
- Nếu bật TLS, yêu cầu chain chứng chỉ hợp lệ; không cho phép `trustAll` trong deployment.
- Không log toàn bộ configuration object khi lỗi validation.
- Dùng network policy/firewall/allowlist chặn đường kết nối không được cấp quyền.

Guardrail là lớp bảo vệ bổ sung, không thay thế quyền mạng, IAM, bí mật và kiểm tra triển khai.

## 8. Timeout, connection pool và retry phải phù hợp với SLO

Một yêu cầu API có thể đi qua nhiều bước:

```text
API deadline (ví dụ 800 ms)
  ├── lấy connection từ pool
  ├── chọn node / DNS / handshake (nếu cần)
  ├── thực thi lệnh trên database
  └── nhận và xử lý kết quả
```

Mỗi pha có timeout riêng tùy driver. Tổng thời gian chờ, retry và backoff phải **nằm trong deadline của request** hoặc tuân theo chính sách xử lý bất đồng bộ có chủ đích. Ví dụ application deadline 800 ms nhưng driver request timeout 5 giây sẽ làm nhiều request chờ quá lâu nếu không có timeout từ phía application.

**Pool:** theo dõi số kết nối đang dùng, thời gian chờ pool, số lỗi cấp phát và tài nguyên server. Không đặt pool bằng số HTTP request tối đa nếu database không thể phục vụ chừng đó truy vấn đồng thời.

**Retry:** phân biệt lỗi kết nối tạm thời, timeout đọc, lỗi auth/TLS (không nên retry vô hạn), và lỗi ghi có kết quả không xác định. Với một lệnh như `INCR` Redis hoặc ghi một sự kiện không có khóa idempotency, chạy lại sau timeout có thể thực hiện tác dụng phụ hai lần. Cần dùng operation ID, conditional update, idempotency key hoặc đọc lại trạng thái theo semantics nghiệp vụ trước khi retry. Driver có thể có retry mặc định; phải biết policy đó trước khi thêm retry ở tầng ứng dụng để tránh nhân số lần thử.

**Circuit breaker/backpressure:** khi database đang lỗi, giới hạn request đợi và không xếp hàng vô hạn. Trả lỗi thích hợp hoặc giảm chức năng thay vì đẩy toàn bộ lưu lượng trở lại database ngay khi phục hồi.

## 9. Cấu hình triển khai: từ staging đến production

Một quy trình deploy có thể thực hiện như sau:

1. **Chuẩn bị tài nguyên:** xác định database/keyspace, node/cluster, DNS, cổng, quyền mạng, TLS và credential cho đúng môi trường; không cấp quyền vượt nhu cầu.
2. **Cấp cấu hình:** ứng dụng nhận endpoint, secret và policy từ hệ điều phối, secret manager hoặc môi trường runtime. Image/application artifact được build một lần và triển khai với cấu hình khác nhau.
3. **Kiểm tra dependency:** validate biến bắt buộc, DNS, auth/TLS và kết nối đến đúng database. Không nhầm lẫn “TCP mở” với “query thực hiện được”.
4. **Migration có kiểm soát:** tạo index MongoDB, Redis key design/TTL policy, Cassandra keyspace/table, Neo4j constraint/index bằng job hoặc quy trình tương thích phiên bản. Không để mọi pod tự động chạy DDL cạnh tranh lúc startup.
5. **Rollout từng phần:** deploy canary hoặc rolling; bảo đảm schema cũ và mới có thể cùng được đọc/ghi trong giai đoạn chuyển tiếp. Theo dõi latency, lỗi và cạn pool.
6. **Kiểm tra sau deploy:** smoke query đúng quyền, metrics, logs, trạng thái read replica và khả năng rollback. Nếu migration không tương thích, rollback code đơn lẻ có thể không đủ.
7. **Bảo trì:** backup/restore drill, xoay credential, cập nhật CA/certificate, kiểm tra phiên bản driver với phiên bản server, điều chỉnh pool/timeout theo telemetry.

### Liveness và readiness

- **Liveness** trả lời liệu process còn hoạt động; không nên luôn phụ thuộc vào việc database nhất thời mất kết nối, tránh restart hàng loạt khi kho dữ liệu gặp sự cố.
- **Readiness** trả lời liệu instance có thể nhận tải; có thể kiểm tra những dependency thực sự bắt buộc, có timeout và tránh truy vấn quá tốn kém.
- **Startup** dành cho khởi động dài hoặc làm ấm cần có giới hạn; không thay thế migration độc lập.

Ví dụ, ứng dụng chỉ đọc cache Redis nhưng có đường fallback sang MongoDB có thể vẫn sẵn sàng khi Redis lỗi; ứng dụng chỉ ghi sự kiện Cassandra và không có hàng đợi bền có thể phải báo chưa sẵn sàng. Quyết định phụ thuộc chức năng và SLO chứ không phải cứ ping tất cả database rồi cho `DOWN`.

### Quan sát và phân loại lỗi

| Biểu hiện | Nguyên nhân thường gặp | Kiểm tra đầu tiên |
| --- | --- | --- |
| `Connection refused` ở local | Sai hostname/port, container chưa chạy, bind nhầm mạng | Host/container network, port mapping, readiness |
| Không bắt tay TLS | CA không được tin, sai hostname, scheme/protocol không khớp | URI, truststore, chứng chỉ và tên DNS |
| Authentication failed | Sai secret, auth source, role chưa cấp | Secret mount, account và quyền tối thiểu |
| Cassandra không chọn được node | Sai contact point, local DC, topology quảng bá | Local datacenter, node discovery, route |
| MongoDB server selection timeout | Không tìm được server phù hợp, node lỗi hoặc topology sai | DNS, replica set/routing, TLS và driver logs đã lọc secret |
| Redis `MOVED`/cluster error | Dùng client standalone hoặc cấu hình topology chưa đúng | Redis Cluster client và endpoint seed |
| Neo4j routing/database error | Sai URI scheme, database, cluster routing, quyền truy cập | URI, DB name, credentials, routing và query |
| Pool wait và P99 tăng | Tải vượt giới hạn hoặc câu truy vấn chậm | Pool metrics, query plan, server saturation |
| Sau deploy có lỗi parse dữ liệu | Schema/codec thay đổi không tương thích | Migration, schema version, rollback strategy |

Metrics quan trọng gồm số request theo operation, latency P50/P95/P99, pool đang dùng/chờ, timeout, retry, lỗi auth/TLS, số kết nối và mức tải cluster. Đừng gắn toàn bộ URI hoặc key nhạy cảm làm label metrics vì có thể tăng cardinality và lộ dữ liệu. Với truy vấn, log dạng đã loại bỏ tham số nhạy cảm.

## 10. Một kịch bản xuyên môi trường

Giả sử dịch vụ Java có API đọc đơn hàng từ MongoDB và cache tóm tắt tại Redis:

```text
Development:
  - MongoDB/Redis bằng Compose và dữ liệu giả
  - APP_MONGO_URI trỏ localhost nếu chạy từ IDE
  - APP_REDIS_URI=redis://localhost:6379

Integration test:
  - Testcontainers tạo MongoDB/Redis tạm thời
  - Test inject URI/port động, tạo index và fixture
  - Kiểm tra cache miss, cache hit, TTL và khi Redis lỗi

Staging:
  - URI riêng được cấp từ secret store
  - TLS, xác thực, replica/cluster giống phương án production
  - Test failover, dữ liệu giả với phân bố kích thước gần thực tế

Production:
  - URI/secret riêng, hạn chế quyền; backup và giám sát
  - MongoDB là nguồn trạng thái của đơn, Redis chỉ là cache
  - Timeout và pool được đo dưới lưu lượng thực
```

Luồng `GET /orders/{id}` có thể tìm Redis trước, cache miss thì đọc MongoDB, rồi cập nhật cache theo TTL. Nếu Redis không sẵn sàng, phải định nghĩa fallback; nếu MongoDB không sẵn sàng, không được trả một bản cache quá cũ cho hành động nghiệp vụ đòi hỏi trạng thái mới nhất. Tương tự, `PATCH /orders/{id}/status` cần kiểm soát cập nhật đồng thời ở kho nguồn và xử lý invalidation cache sau khi ghi; cập nhật cache lỗi không có nghĩa trạng thái nguồn chưa được ghi.

Chỉ triển khai Cassandra hoặc Neo4j nếu có truy vấn phù hợp với chúng. Khi thêm engine mới, phải cập nhật ma trận cấu hình, test tích hợp, migration, credentials, observability và phương án khôi phục; không nên chỉ thêm một dependency và URI.

## 11. Bài tập thực hành

Một hệ thống Java thu thập thông tin giao hàng có ba chức năng: lưu trạng thái hiện tại trong MongoDB, cache vị trí mới nhất trong Redis và lưu lịch sử sự kiện lớn ở Cassandra. Một chức năng đề xuất tuyến vận chuyển dựa vào quan hệ điểm giao nhận đang được nghiên cứu với Neo4j.

**Yêu cầu:**

1. Đề xuất ma trận cấu hình theo dev, CI, staging, prod: endpoint, database/keyspace, TLS, account/quyền, pool, timeout và cách cấp secrets.
2. Trong dev, ứng dụng chạy bằng IDE; trong CI ứng dụng chạy trong container. Nêu hostname/URI phù hợp và lý do không thể dùng chung `localhost` cho mọi trường hợp.
3. Viết test tích hợp bảo đảm một sự kiện đã ghi có thể đọc theo khóa truy vấn; thêm test xử lý trường hợp mất kết nối và retry trùng.
4. Nêu sự khác nhau giữa probe kiểm tra process và probe kiểm tra khả năng phục vụ ghi sự kiện.
5. Xác định những thay đổi cần có trước khi bật Neo4j trong production: tài khoản, TLS, index/constraint, query plan, timeout và giám sát.

**Gợi ý đối chiếu:** trong dev có thể dùng các container local và dữ liệu giả; CI cấp URI động qua Testcontainers và tạo schema riêng. Staging dùng auth/TLS và topology gần production, còn production dùng secret manager, account giới hạn quyền, rollout từng phần và monitoring. MongoDB `MongoClient`, Cassandra `CqlSession` và Neo4j `Driver` có vòng đời gắn với ứng dụng; Redis client/connection được quản lý tương ứng. Việc ghi sự kiện phải có event ID để nhận diện retry, đặc biệt khi timeout khiến kết quả commit chưa rõ. Readiness của service ghi sự kiện chỉ PASS nếu đường ghi bắt buộc có thể hoạt động hoặc có hàng đợi bền được thiết kế để chịu gián đoạn.

**Điểm cần nhớ:** cấu hình NoSQL đúng gồm **đúng đích dữ liệu, đúng quyền, đúng cách kết nối và đúng hành vi khi lỗi**. Dev phải dễ tái tạo, test phải cách ly và kiểm chứng truy vấn thật, staging phải kiểm tra đường triển khai, còn production phải có secret/TLS, giới hạn tài nguyên, telemetry và quy trình khôi phục đã chuẩn bị.

