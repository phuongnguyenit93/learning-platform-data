# Khởi tạo client theo vòng đời ứng dụng và giải phóng khi dừng

Trong ứng dụng Java, mỗi request có thể cần đọc/ghi MongoDB, Redis, Cassandra hoặc Neo4j, nhưng **không nên tạo một database client mới cho mỗi request**. Client thường quản lý connection pool, topology, các luồng và tài nguyên nền. Ngược lại, session, cursor và connection mượn từ pool có thể cần được giải phóng ngay sau một thao tác. Chọn sai phạm vi của những đối tượng này dẫn đến kết nối tăng không kiểm soát, pool bị cạn, transaction chưa hoàn tất và lỗi khi ứng dụng dừng.

Bài học thuộc chương **Kết nối và cấu hình** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong bối cảnh Java truy cập các mô hình NoSQL document (MongoDB), key-value (Redis), wide-column (Cassandra) và graph (Neo4j), ta cần quản lý vòng đời client cùng với cấu hình kết nối, nhất quán, giao dịch, mở rộng và xử lý lỗi.

Sau bài này, bạn có thể:

- Phân biệt tài nguyên sống suốt **vòng đời ứng dụng** với tài nguyên thuộc **một request/giao dịch**.
- Khởi tạo và đóng các client MongoDB Java Driver, Lettuce/Jedis, Cassandra Java Driver và Neo4j Java Driver.
- Hiểu **khởi tạo đối tượng client** khác với **xác nhận kết nối hoạt động** như thế nào.
- Sử dụng try-with-resources, Spring Bean và Dependency Injection theo đúng quyền sở hữu.
- Lập kế hoạch **graceful shutdown** để công việc đang chạy kết thúc trước khi đóng database client.
- Kiểm thử cạn pool, rò rỉ cursor/session, timeout và trạng thái không chắc chắn sau khi ghi.

## 1. Quy tắc sở hữu: thành phần tạo và quản lý tài nguyên chịu trách nhiệm đóng

Một client chính có thể cần mở nhiều socket, làm mới thông tin về các node, xác thực và giữ connection pool. Nếu tạo mới trên từng request, ứng dụng vừa tăng độ trễ vừa làm server phải phục vụ nhiều kết nối không cần thiết.

Quy tắc thiết kế:

1. **Bootstrap hoặc application container** khởi tạo client và quyết định cấu hình/credential.
2. **Service/adapter** nhận client qua constructor hoặc Dependency Injection và dùng nó để đọc/ghi.
3. **Service/adapter** chỉ đóng tài nguyên ngắn hạn do chính nó mở hoặc mượn, chẳng hạn cursor, session hay connection từ pool.
4. **Bootstrap/container**, tức owner, đóng client dùng chung sau khi đã dừng các tác vụ phụ thuộc vào client.

~~~mermaid
flowchart TD
    A["Khởi động ứng dụng"] --> B["Đọc config và secret"]
    B --> C["Khởi tạo client dài hạn"]
    C --> D["Kiểm tra readiness nếu cần"]
    D --> E["Nhận request / message / job"]
    E --> F["Mở hoặc mượn tài nguyên ngắn hạn"]
    F --> G["Query / transaction / xử lý kết quả"]
    G --> H["Đóng hoặc trả tài nguyên ngắn hạn"]
    H --> E
    E -.->|"Nhận tín hiệu dừng"| I["Ngừng nhận việc mới"]
    I --> J["Drain hoặc hủy có kiểm soát in-flight work"]
    J --> K["Đóng client / pool dài hạn"]
    K --> L["Tiến trình kết thúc"]
~~~

**Một client dùng chung** nghĩa là một client cho cùng cấu hình kết nối trong phạm vi ứng dụng, chứ không có nghĩa toàn bộ các cluster và credential đều phải dùng chung một instance. Nếu ứng dụng truy cập nhiều cluster, tenant hoặc danh tính khác nhau, có thể cần nhiều client với owner riêng.

## 2. Client, connection, session và cursor khác nhau ra sao?

| Tài nguyên | Vai trò | Vòng đời điển hình | Cách giải phóng |
| --- | --- | --- | --- |
| **Client / Driver chính** | Quản lý cấu hình, routing, pool, luồng nền | Application singleton hoặc một instance theo cấu hình đích | **close()** hay **shutdown()** khi owner dừng |
| **Kết nối vật lý** | Socket tới server | Do driver/pool tái sử dụng | Thường để driver/pool quản lý |
| **Connection mượn từ pool** | Tạm giữ kết nối cho một tác vụ | Một thao tác hoặc đơn vị công việc | **close()** thường trả về pool, tùy API |
| **Session/transaction** | Lưu trạng thái truy cập/transaction | Một đơn vị công việc | Commit/rollback và đóng đúng API |
| **Cursor / result stream** | Duyệt kết quả, có thể giữ tài nguyên bên server | Trong khi thực sự tiêu thụ kết quả | Đóng khi dừng duyệt hoặc sau khi tiêu thụ |
| **Spring Template/Repository** | Trừu tượng hóa thao tác dữ liệu | Bean do Spring quản lý | Spring quản lý các dependency bên dưới |

Không thể suy rằng hai class có cùng tên **Session** hoặc **Connection** sẽ có cùng quy tắc thread safety. Hãy xem tài liệu của đúng driver và kiểu Java.

## 3. Ma trận vòng đời cho MongoDB, Redis, Cassandra và Neo4j

| Hệ quản trị | Thành phần dài hạn dùng chung | Thành phần nên có scope hẹp | Đóng khi nào? |
| --- | --- | --- | --- |
| **MongoDB** | **MongoClient**, thread-safe; MongoDatabase/MongoCollection là handle nhẹ | **MongoCursor**, **ClientSession** cho transaction/causal consistency | Đóng cursor/session sau dùng; **MongoClient.close()** khi ứng dụng dừng |
| **Redis + Lettuce** | **RedisClient**; có thể dùng chung **StatefulRedisConnection** cho các thao tác phù hợp | Connection chuyên dụng khi cần blocking/transaction/isolation | Đóng connection đang sở hữu, sau đó **RedisClient.shutdown()** |
| **Redis + Jedis** | **JedisPool** hoặc client pooled theo API/phiên bản | **Jedis** mượn từ pool cho một scope | Đóng Jedis mượn để trả về pool, sau đó đóng pool |
| **Cassandra** | **CqlSession** thread-safe, chia sẻ giữa request | Kết quả phân trang, các thao tác async cần hoàn thành trước khi đóng | **CqlSession.close()** sau khi công việc kết thúc |
| **Neo4j** | **Driver** thread-safe dùng chung | **Session** và transaction theo một đơn vị công việc, không chia sẻ Session tùy tiện giữa thread | Đóng session khi xong, đóng Driver khi ứng dụng dừng |

Trong Lettuce, **StatefulRedisConnection** có thể dùng chung cho nhiều lệnh thông thường theo đặc tính API, nhưng connection có trạng thái transaction, thao tác blocking hoặc pub/sub cần thiết kế riêng. Với Jedis truyền thống, **không chia sẻ một instance Jedis đang mượn qua nhiều thread**; mượn và trả về pool. Với Neo4j, Driver và Session có vòng đời khác nhau rõ rệt.

## 4. Khởi tạo client không bảo đảm database đã sẵn sàng

Một số client chỉ thực hiện giao tiếp mạng thực sự ở lệnh đầu tiên, hoặc khởi tạo connection theo cách bất đồng bộ. Ví dụ:

~~~java
MongoClient client = MongoClients.create(uri);
~~~

Đoạn mã này tạo MongoDB client, **không phải bằng chứng** rằng collection, quyền đọc/ghi, index, tính năng transaction hoặc failover đã hoạt động. Một lệnh kiểm tra cơ bản:

~~~java
client.getDatabase("admin")
    .runCommand(new org.bson.Document("ping", 1));
~~~

Ping thành công chỉ chứng minh yêu cầu kiểm tra kết nối được phục vụ tại thời điểm đó. Tương tự, Redis có **PING**, Neo4j Driver có **verifyConnectivity()**, và Cassandra có thể xác nhận khả năng kết nối qua tạo session/thao tác thích hợp. Đối với ứng dụng cần transaction, consistency hoặc truy vấn đặc thù, vẫn phải có kiểm thử chức năng riêng.

### Chọn chính sách startup

| Chính sách | Khi nào phù hợp? | Điểm cần lưu ý |
| --- | --- | --- |
| **Fail-fast** | Database bắt buộc cho mọi chức năng; muốn phát hiện endpoint/credential sai sớm | Lỗi ngắn hạn có thể gây vòng restart; phải giới hạn timeout và retry |
| **Khởi động tiến trình rồi readiness báo chưa sẵn sàng** | Muốn cho tiến trình chạy để quan sát và tự phục hồi khi DB trở lại | Health check không nên tạo tải bất thường; phải ngừng nhận traffic khi chưa sẵn sàng |
| **Lazy initialization** | Database chỉ dùng bởi chức năng tùy chọn hoặc rất ít gọi | Request đầu có thể chậm hoặc gặp lỗi muộn; xử lý đồng thời khởi tạo |

**Readiness** dùng để quyết định có nhận request mới; **liveness** đánh giá tiến trình còn hoạt động. Không nên mặc định mỗi lần database tạm mất kết nối là kill/restart ứng dụng, vì có thể gây thêm tải lên database đang gặp sự cố.

## 5. Java thuần: MongoClient sống cùng chương trình

Ví dụ tự chứa dưới đây sử dụng MongoDB Java Driver đồng bộ. **main** tạo client và sở hữu trách nhiệm đóng; **CustomerStore** nhận client và chỉ sử dụng.

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

public final class MongoApp {
    public static void main(String[] args) {
        String uri = System.getenv("MONGODB_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu MONGODB_URI");
        }

        // Owner đóng client khi chương trình kết thúc hoặc lỗi.
        try (MongoClient client = MongoClients.create(uri)) {
            client.getDatabase("admin")
                .runCommand(new Document("ping", 1));
            CustomerStore store = new CustomerStore(client);
            System.out.println(store.findEmail("cus-42"));
        }
    }
}

final class CustomerStore {
    private final MongoCollection<Document> collection;

    CustomerStore(MongoClient client) {
        this.collection = client
            .getDatabase("shop")
            .getCollection("customers");
    }

    String findEmail(String id) {
        Document doc = collection.find(eq("_id", id)).first();
        return doc == null ? null : doc.getString("email");
    }
}
~~~

**CustomerStore không gọi client.close()** vì nó không sở hữu client. **try-with-resources** trong **main** đóng client cả khi một truy vấn phát sinh lỗi. Với service HTTP chạy lâu, owner không phải từng method HTTP mà là quá trình khởi động/DI container và shutdown của ứng dụng.

Mẫu sau cần tránh trong request handler:

~~~java
// Sai phạm vi lifecycle cho một web service chạy lâu:
try (MongoClient client = MongoClients.create(uri)) {
    return client.getDatabase("shop")
        .getCollection("customers")
        .find(eq("_id", id))
        .first();
}
~~~

Nó tạo rồi đóng client và pool liên tục theo từng request. **Try-with-resources không sai**; vấn đề là mở tài nguyên dài hạn ở scope quá hẹp. Đối với một tool CLI chạy một lần, try-with-resources quanh client là hoàn toàn phù hợp.

### Cursor và transaction có scope riêng

Khi duyệt dữ liệu MongoDB, có thể dùng **MongoCursor**:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor = collection.find().iterator()) {
    while (cursor.hasNext()) {
        process(cursor.next());
    }
}
~~~

Ở đây giả sử **collection** đã được inject và **process(Document)** là hàm xử lý từng document. Đóng cursor giúp giải phóng tài nguyên ngay cả khi dừng duyệt trước khi hết kết quả. Tương tự, **ClientSession** phải được đóng đúng phạm vi transaction; việc đóng client toàn ứng dụng không thay cho việc quản lý session ngắn hạn.

## 6. Redis với Lettuce: phân biệt RedisClient và connection

Một client Lettuce quản lý tài nguyên nền; connection có thể dùng chung cho những lệnh phù hợp hoặc được cấp riêng khi cần isolation.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisApp {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu REDIS_URI");
        }

        RedisClient client = RedisClient.create(uri);
        try (StatefulRedisConnection<String, String> connection =
                 client.connect()) {
            System.out.println(connection.sync().ping());
            connection.sync().setex("session:42", 1800, "active");
        } finally {
            client.shutdown();
        }
    }
}
~~~

Ví dụ chương trình ngắn kết thúc theo thứ tự **đóng StatefulRedisConnection → shutdown RedisClient**. Trong API server, owner giữ RedisClient và connection lâu dài khi phù hợp, còn request chỉ gọi thao tác. Nếu một tác vụ cần transaction trạng thái riêng hoặc blocking commands, không nên tự động cho nó dùng cùng connection chia sẻ với mọi request. Phải xem các đặc tính của Lettuce và chính sách pooling phù hợp.

Một điểm về semantics: client sống lâu không tự bảo đảm thao tác **SETEX** đã bền vững theo yêu cầu. Khả năng persistence, replication, failover và ghi của Redis engine phụ thuộc cấu hình. Sau timeout, thử lại lệnh không idempotent cần có chính sách nghiệp vụ.

## 7. Redis với Jedis: mượn và trả connection

Ví dụ sử dụng **JedisPool** truyền thống:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;
import java.net.URI;

public final class JedisApp {
    public static void main(String[] args) {
        String uri = System.getenv("REDIS_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("Thiếu REDIS_URI");
        }

        try (JedisPool pool = new JedisPool(URI.create(uri))) {
            try (Jedis jedis = pool.getResource()) {
                System.out.println(jedis.ping());
            } // close() trả resource đã mượn về pool.
        } // Đóng pool sau khi mọi tác vụ đã kết thúc.
    }
}
~~~

Constructor và khả năng cấu hình URI tùy phiên bản Jedis; cần chọn phiên bản tương thích với TLS/auth của hệ triển khai. Nguyên tắc không đổi: **JedisPool sống theo vòng đời ứng dụng**, mỗi phần việc mượn một **Jedis** và trả về pool bằng **close()**, kể cả khi exception xảy ra. Quên trả connection có thể làm pool cạn và khiến request tiếp theo phải chờ hoặc timeout.

## 8. Cassandra: CqlSession được dùng chung qua nhiều câu truy vấn

**CqlSession** của Apache Cassandra Java Driver là thành phần dài hạn quản lý metadata cluster và kết nối tới node. Nó được thiết kế để dùng chung qua các thread, thay vì tạo mới trong từng truy vấn CQL.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import java.net.InetSocketAddress;

public final class CassandraApp {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("datacenter1")
                .build()) {

            PreparedStatement select = session.prepare(
                "SELECT event_id FROM activity.events_by_user "
                    + "WHERE user_id = ?"
            );
            ResultSet rows =
                session.execute(select.bind("user-42"));
            rows.forEach(row ->
                System.out.println(row.getUuid("event_id"))
            );
        }
    }
}
~~~

Mã giả định đã có keyspace **activity**, bảng **events_by_user** có **user_id** là partition key thích hợp, **event_id** là UUID và local datacenter thật mang tên **datacenter1**. Với môi trường khác cần cấu hình contact point, datacenter, TLS và xác thực. **PreparedStatement** nên được chuẩn bị và tái sử dụng theo query thường dùng; không cần tạo CqlSession mới để prepare.

**CqlSession.close()** phải diễn ra sau khi các thao tác đang dùng session đã hoàn tất hoặc được hủy theo chính sách. Với kết quả phân trang và async, không được đóng session khi vẫn còn yêu cầu lấy trang hoặc future đang chạy. Driver không tự sửa thiết kế partition key hoặc consistency level sai.

## 9. Neo4j: Driver có scope ứng dụng, Session có scope thao tác

**Neo4j Driver** có thể dùng chung giữa thread; **Session** không được chia sẻ tùy tiện giữa các thread. Mỗi request/unit of work có thể mở session, chạy query hoặc transaction và đóng session khi tiêu thụ kết quả.

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import java.util.List;

public final class Neo4jApp {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");
        if (uri == null || user == null || password == null) {
            throw new IllegalStateException("Thiếu cấu hình Neo4j");
        }

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password))) {
            driver.verifyConnectivity();
            System.out.println(findContacts(driver, "user-42"));
        }
    }

    static List<String> findContacts(Driver driver, String personId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (p:Person {id: $id})-[:KNOWS]->(f:Person) "
                        + "RETURN f.id AS id",
                    Values.parameters("id", personId)
                ).list(row -> row.get("id").asString())
            );
        }
    }
}
~~~

Session được đóng sau khi transaction tiêu thụ kết quả; Driver chỉ đóng cuối vòng đời chương trình. Với server, Driver nên do bootstrap hoặc DI container sở hữu. **verifyConnectivity()** giúp phát hiện lỗi kết nối tại startup nhưng không kiểm chứng mọi câu Cypher, quyền truy cập hay hiệu năng traversal.

Lưu ý với API transaction có retry của Neo4j: callback có thể được driver thực thi lại khi lỗi transient. Không thực hiện tác dụng phụ bên ngoài database bên trong callback (như gửi email, thu tiền) trừ khi đã có quy tắc idempotency/đối soát.

## 10. Spring Boot: ApplicationContext quản lý client

Trong ứng dụng Spring Boot, các starter/auto-configuration phù hợp có thể tạo các bean như **MongoClient**, **RedisConnectionFactory**, **CqlSession** hoặc **Neo4j Driver**, tùy module và phiên bản được dùng. Các **MongoTemplate**, **StringRedisTemplate**, repository và adapter nhận dependency theo cơ chế injection. Khi ApplicationContext dừng, Spring quản lý lifecycle của những bean do nó sở hữu.

Không nên vừa bật auto-configuration phù hợp vừa tạo thêm client riêng ở mỗi service. Trước khi tự khai báo bean, hãy kiểm tra framework đã sở hữu client nào và cấu hình của nó.

### Ví dụ tự đăng ký MongoClient dưới dạng bean

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;

@Configuration(proxyBeanMethods = false)
public class MongoClientConfiguration {
    @Bean(destroyMethod = "close")
    MongoClient mongoClient(Environment environment) {
        String uri =
            environment.getRequiredProperty("app.mongodb.uri");
        return MongoClients.create(uri);
    }
}
~~~

Bean mặc định có **singleton scope** trong một ApplicationContext; khi context đóng, Spring gọi **close()** theo cấu hình. Adapter dùng client mà không đóng:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.springframework.stereotype.Repository;

@Repository
public class CustomerMongoAdapter {
    private final MongoCollection<Document> customers;

    public CustomerMongoAdapter(MongoClient client) {
        this.customers = client.getDatabase("shop")
            .getCollection("customers");
    }

    // Các method đọc/ghi sử dụng customers.
    // Không gọi client.close() tại đây.
}
~~~

Khi dùng Spring Data Redis, **RedisConnectionFactory** thường quản lý connection; ứng dụng dùng **RedisTemplate** không cần tự tạo RedisClient cho từng service. Nếu tự tạo Lettuce RedisClient bean, phải cấu hình cách gọi **shutdown()** phù hợp. Với Cassandra CqlSession hay Neo4j Driver, có thể tự khai báo bean và destroy callback thích hợp nếu cần cấu hình đặc biệt. **Không tự đóng tài nguyên thuộc sở hữu của một component khác.**

### Graceful shutdown của Spring Boot

Một cấu hình minh họa:

~~~yaml
server:
  shutdown: graceful

spring:
  lifecycle:
    timeout-per-shutdown-phase: 30s
~~~

Thời gian 30 giây chỉ là ví dụ; cần căn theo tải, độ dài request và termination grace period của môi trường triển khai. Khi hỗ trợ graceful shutdown, web server ngừng nhận request mới và chờ xử lý hiện tại theo chính sách. Nhưng **message consumer, scheduler, background worker, CompletableFuture hoặc reactive stream** không tự động được bảo đảm hoàn tất chỉ bằng cấu hình HTTP: phải tích hợp chúng vào lifecycle và xác định cách drain.

Nếu worker vẫn đang chạy khi Spring bắt đầu destroy MongoClient hoặc CqlSession, các thao tác có thể lỗi vì client đã đóng. Hãy quản lý phụ thuộc và thứ tự lifecycle để **ngừng worker trước, đóng client sau**.

## 11. Shutdown một service chạy lâu theo thứ tự nào?

Khi ứng dụng nhận tín hiệu dừng (ví dụ SIGTERM), một quy trình nên gồm:

1. **Ngừng nhận việc mới:** chuyển readiness theo cơ chế triển khai, dừng poll message hoặc HTTP listener; tính đến độ trễ cập nhật load balancer.
2. **Drain công việc đang xử lý:** chờ có giới hạn các HTTP request, batch, message và async task đã bắt đầu.
3. **Hoàn tất transaction/cursor:** commit hoặc rollback đúng trạng thái; đóng ClientSession, Neo4j Session, MongoCursor và trả connection mượn về pool.
4. **Đóng tài nguyên dài hạn:** đóng các connection/pool mà ứng dụng sở hữu, gọi **close()** hay **shutdown()** trên MongoClient, RedisClient, CqlSession, Neo4j Driver theo API.
5. **Kết thúc tiến trình:** kiểm tra trạng thái xử lý, metric/log đóng tài nguyên; đảm bảo không còn công việc phụ thuộc vào client đã đóng.

~~~mermaid
sequenceDiagram
    participant O as Orchestrator
    participant A as Java App
    participant W as Worker / Request
    participant C as DB Client
    participant DB as Database
    O->>A: SIGTERM
    A->>A: Ngừng nhận công việc mới
    A->>W: Chờ hoặc hủy có kiểm soát
    W->>C: Giao dịch / query cuối
    C->>DB: Thao tác
    DB-->>C: Kết quả
    W->>W: Đóng session, cursor, borrowed connection
    W-->>A: Đã hoàn tất
    A->>C: close() / shutdown()
    C-->>A: Giải phóng tài nguyên
    A-->>O: Thoát tiến trình
~~~

Không nên chờ vô hạn. Nếu task dài hơn thời gian shutdown cho phép, cần thiết kế **checkpoint**, xử lý message có thể lặp lại, retry có idempotency hoặc cơ chế bù trừ. Với thao tác ghi, timeout hay mất kết nối có thể xảy ra **sau khi server đã thực hiện lệnh**; retry mù quáng có thể gây dữ liệu trùng.

## 12. Các lỗi startup, timeout và reconnect

| Tình huống | Việc cần làm | Điều không nên giả định |
| --- | --- | --- |
| Client tạo được nhưng không truy vấn được | Xác minh DNS/network/TLS/auth, chọn node, quyền truy cập và timeout | Constructor trả về không chứng minh DB sẵn sàng |
| Startup lỗi sau khi tạo một số client | Đóng các tài nguyên đã khởi tạo trước đó bằng try/finally hoặc lifecycle container | Tiến trình thoát sẽ luôn dọn tài nguyên đúng cách |
| Pool cạn khi có tải | Kiểm tra pool wait, connection đang mượn, code quên close, truy vấn chậm | Chỉ cần tăng pool size là hết vấn đề |
| Timeout trong lúc ghi | Phân loại thao tác và xác minh trạng thái khi có thể; thiết kế idempotency | Timeout nghĩa là server chưa ghi |
| Database failover | Để driver cập nhật topology/reconnect theo khả năng; giới hạn retry và timeout | Tự reconnect bảo đảm mọi request đúng một lần |
| Credential được xoay vòng | Đánh giá cơ chế refresh hoặc tạo client mới có kiểm soát, drain client cũ | Đổi biến môi trường sẽ cập nhật mọi kết nối đang sống |
| Client đã đóng nhưng worker còn chạy | Kiểm tra thứ tự shutdown và in-flight tasks | Đóng pool trước worker không ảnh hưởng request |

Các timeout cần phân biệt: **connect timeout**, **server selection/discovery timeout**, **acquire-from-pool timeout** và **request/command timeout**. Tên gọi và hành vi khác nhau theo driver. Đặt giới hạn dựa trên ngân sách độ trễ thực tế, kết hợp metrics như p95/p99, pool wait và tỷ lệ retry. Pool quá lớn có thể gây tải lên DB; pool quá nhỏ gây nghẽn ở Java.

### Vấn đề đặc thù async/reactive

Khi một API trả về **CompletableFuture**, **CompletionStage**, **Mono**, **Flux** hoặc Publisher, việc method Java kết thúc **không đồng nghĩa thao tác database đã hoàn tất**. Không đóng client khi future/stream vẫn còn in-flight. Trình tự dừng phù hợp là ngừng tạo tác vụ mới, chờ completion/cancel theo chính sách và đóng tài nguyên sau cùng. Tránh chạy lệnh DB blocking trực tiếp trên event-loop.

## 13. Kiểm chứng vòng đời bằng các tình huống thực tế

| Bài kiểm tra | Điều cần quan sát |
| --- | --- |
| 10.000 request liên tiếp trên cùng instance | Số client và socket không tăng theo số request |
| Tải đồng thời gần cao điểm | Pool wait và số connection đạt trạng thái ổn định, không tăng vô hạn |
| Exception giữa transaction/query | Session/cursor/borrowed connection được đóng hoặc trả lại |
| Duyệt nửa chừng rồi hủy | Cursor/result không giữ tài nguyên vượt scope |
| Database ngắt kết nối ngắn | Timeout hữu hạn, retry có giới hạn, ứng dụng phục hồi theo chính sách |
| SIGTERM giữa request | Dừng nhận việc mới; request được hoàn tất/hủy đúng quy ước trước khi đóng client |
| Startup thất bại giữa chừng | Các client đã tạo được giải phóng; lỗi không bị che mất |

Theo dõi **pool active/idle**, số kết nối đang mở, thời gian chờ pool, thread nền, request in-flight, session/transaction chưa đóng, số lần reconnect và lỗi **client closed**. Kết hợp metric ở Java và database để tách bạch rò rỉ tài nguyên ở ứng dụng với nghẽn tại server.

### Ví dụ lỗi phổ biến với Neo4j Session

~~~java
// LỖI: không đóng Session khi truy vấn hoặc xử lý kết quả lỗi.
Session session = neo4jDriver.session();
return session.run(
    "MATCH (p:Person) RETURN count(p) AS total"
).single().get("total").asLong();
~~~

Sửa bằng scope rõ:

~~~java
try (Session session = neo4jDriver.session()) {
    return session.run(
        "MATCH (p:Person) RETURN count(p) AS total"
    ).single().get("total").asLong();
}
~~~

Ở đây **neo4jDriver** là client do owner bên ngoài khởi tạo. Method chỉ chịu trách nhiệm đóng session của mình, kể cả khi exception xảy ra.

## 14. Lựa chọn theo môi trường triển khai

| Môi trường | Vòng đời phù hợp |
| --- | --- |
| Tool CLI chạy một lần | Tạo client ở **main**, dùng try-with-resources, đóng khi lệnh xong |
| REST API Spring Boot | Client/connection factory dạng bean ứng dụng, inject vào adapter, graceful shutdown |
| Message consumer chạy liên tục | Client dùng chung; dừng nhận message, xử lý in-flight và xác nhận message phù hợp rồi đóng |
| Batch job nhiều vòng | Khởi tạo client trước vòng lặp; dùng lại cho nhiều batch; đóng sau khi toàn bộ batch/future hoàn tất |
| Nhiều cluster hoặc nhiều credential | Các client được đặt tên và sở hữu riêng; mỗi client có vòng đời rõ |
| Serverless có runtime tái sử dụng | Tận dụng client giữa invocation nếu nền tảng/driver cho phép nhưng chịu được runtime kết thúc bất ngờ |

Trong ứng dụng đã có Dependency Injection, không cần tự tạo một **global mutable singleton** mới chỉ để giữ MongoClient hoặc Neo4j Driver. Ranh giới quan trọng là **ai sở hữu, ai được dùng và khi nào đóng**.

## 15. Bài tập tự kiểm tra

**Tình huống 1.** Mỗi HTTP request gọi **MongoClients.create(...)** trong try-with-resources. Mã có đóng client nhưng vẫn bị tăng độ trễ và số socket. Nguyên nhân và cách sửa là gì?

**Tình huống 2.** Ba service cùng được inject **Neo4j Driver**. Mỗi method mở **Session** và đóng khi xong. Có nên đóng Driver sau từng method hoặc lưu một Session trong singleton service không?

**Tình huống 3.** Worker dùng **JedisPool.getResource()** rồi thoát do exception mà không gọi close cho Jedis. Vì sao pool có thể bị cạn?

**Tình huống 4.** Consumer Cassandra nhận SIGTERM và đóng CqlSession khi các future ghi vẫn còn chạy. Rủi ro gì phát sinh?

**Tình huống 5.** MongoClient tạo được nhưng lệnh ping thất bại. Điều gì được chứng minh? Nếu mọi endpoint đều cần MongoDB, readiness nên phản ánh thế nào?

**Tình huống 6.** Sau Redis failover, ứng dụng mất phản hồi lệnh **INCR**. Có nên retry vô hạn vì client hỗ trợ reconnect không?

**Tình huống 7.** Ứng dụng dùng **StringRedisTemplate** nhưng mỗi service cũng tạo RedisClient riêng. Cần điều tra các ownership và pool nào?

### Gợi ý trả lời

1. Mỗi request đang tạo và hủy pool mới. Chuyển client về bootstrap hoặc singleton bean, inject vào adapter và chỉ đóng khi ứng dụng dừng.
2. Driver sống theo application và được đóng bởi owner khi dừng. Session ngắn hạn, không chia sẻ tùy tiện qua nhiều thread.
3. Resource không trả về pool nên các request tiếp theo chờ hoặc timeout. Dùng try-with-resources cho Jedis mượn.
4. Các ghi đang chạy có thể lỗi hoặc trạng thái commit chưa chắc chắn. Ngừng nhận message mới, xử lý/drain future, xác nhận hoặc retry theo idempotency, rồi đóng session.
5. Khởi tạo client không chứng minh database khả dụng. Ping thất bại cho thấy kiểm tra sẵn sàng chưa đạt; nếu DB bắt buộc, readiness thường không nên báo ready.
6. Không. **INCR** không idempotent; lệnh có thể đã thực thi dù phản hồi bị mất. Cần cơ chế tránh lặp hoặc quyết định nghiệp vụ khi trạng thái không chắc chắn.
7. Xác minh RedisConnectionFactory do Spring tạo, số connection/pool, component sở hữu RedisClient, lý do cần truy cập trực tiếp và thứ tự đóng.

## Ghi nhớ

**Client chính sống theo ứng dụng; session, cursor hoặc connection mượn sống theo đơn vị công việc.** MongoClient, RedisClient/JedisPool, CqlSession và Neo4j Driver thường được tái sử dụng. Trong Spring, ưu tiên client do ApplicationContext quản lý và đóng ở giai đoạn destroy; trong Java thuần, owner dùng try-with-resources hoặc try/finally đúng phạm vi. Khi dừng service, hãy ngừng nhận công việc mới, hoàn thành hoặc hủy có kiểm soát các thao tác đang chạy, giải phóng tài nguyên ngắn hạn rồi mới đóng client dài hạn. Quy tắc này giúp ứng dụng NoSQL duy trì ổn định khi tải cao, failover hoặc triển khai phiên bản mới.
