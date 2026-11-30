# Khởi tạo dữ liệu, cô lập bài kiểm thử và dọn tài nguyên

## 1. Mục tiêu của bài học

Khi kiểm thử Java kết nối MongoDB, Redis, Cassandra và Neo4j, việc tạo một vài bản ghi rồi chạy assertion thường khá đơn giản. Phần khó hơn là bảo đảm **mỗi bài kiểm thử nhìn thấy đúng trạng thái dữ liệu mà nó dự kiến**, không phụ thuộc vào bài chạy trước, không bị bài chạy song song làm thay đổi, và không để lại dữ liệu hoặc tiến trình ảnh hưởng lần chạy sau.

Trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, ta sử dụng các Java driver và cách đọc/ghi phù hợp với bốn mô hình NoSQL: document, key-value, wide-column và graph. Vì mỗi kho dữ liệu có cơ chế lưu trữ, truy vấn, transaction và quản lý tài nguyên khác nhau, một chiến lược dọn dữ liệu hiệu quả cho MongoDB chưa chắc đúng với Redis, Cassandra hoặc Neo4j.

Bài này giúp bạn:

1. Tạo **test fixture** có chủ đích, đủ nhỏ, tái lập được và thể hiện các quan hệ nghiệp vụ cần kiểm chứng.
2. Chọn mức **cô lập** phù hợp: theo container, database/keyspace, collection, namespace, tenant/test ID hoặc giao dịch.
3. Quản lý vòng đời Testcontainers, Java client, connection, session và tài nguyên bất đồng bộ.
4. Dọn tài nguyên **kể cả khi assertion thất bại**, không xóa nhầm dữ liệu của test khác hoặc môi trường khác.
5. Kiểm tra được tính độc lập khi chạy ngẫu nhiên thứ tự, lặp lại và chạy song song.
6. Phân biệt dữ liệu, schema, trạng thái cache và tài nguyên bên ngoài; một lệnh `DELETE` không nhất thiết đưa hệ thống về trạng thái ban đầu.

Đầu ra mong muốn là một bộ integration test chạy lặp lại được, có thời gian và phạm vi tài nguyên biết trước, phát hiện được cả lỗi truy vấn NoSQL lẫn lỗi quản lý vòng đời dữ liệu.

## 2. Ba khái niệm cần tách biệt

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Khởi tạo dữ liệu (setup/seed)** | Bài test cần dữ liệu ban đầu nào? | Tạo tenant A, hai đơn hàng thuộc tenant A và một đơn thuộc tenant B. |
| **Cô lập (isolation)** | Bài test có thể thấy/sửa dữ liệu của bài khác không? | Mỗi test dùng database MongoDB riêng hoặc `runId` riêng được lọc trong mọi truy vấn. |
| **Dọn tài nguyên (teardown/cleanup)** | Sau test còn những gì phải thu hồi? | Xóa document, key cache, graph node, keyspace test; đóng session/client; dừng container. |

Cô lập và cleanup **bổ sung cho nhau**: cleanup xử lý phần còn lại sau một bài; cô lập ngăn can thiệp trong lúc hai bài chạy đồng thời hoặc khi cleanup bị gián đoạn. Nếu chỉ dựa vào `@AfterEach` để xóa toàn bộ collection đang dùng chung, hai test chạy song song vẫn có thể phá dữ liệu của nhau trước khi bước cleanup bắt đầu.

Các tính chất quan trọng:

- **Độc lập thứ tự:** test B không cần chạy sau test A để có dữ liệu.
- **Có thể lặp lại:** chạy lần 1 hay lần 100 cho cùng kết quả với đầu vào/điều kiện giống nhau.
- **Cô lập lỗi:** thất bại của một test không làm các test sau thất bại dây chuyền.
- **Cô lập môi trường:** không xóa hoặc làm bẩn database phát triển, staging hay production.
- **Dễ chẩn đoán:** khi fail, có thể biết fixture, thao tác và dữ liệu nào liên quan.

## 3. Xác định cấp độ kiểm thử trước khi dựng fixture

Không phải bài test nào cũng cần khởi động đủ bốn kho NoSQL.

| Loại kiểm thử | Phụ thuộc và dữ liệu | Điều nên xác minh |
| --- | --- | --- |
| **Unit test** | Object/port giả lập hoặc in-memory model do test kiểm soát; không có database. | Rẽ nhánh nghiệp vụ, mapping thuần, validation, quy tắc chọn query. |
| **Repository/adapter integration test** | MongoDB/Redis/Cassandra/Neo4j thật theo phiên bản mục tiêu; fixture tối thiểu. | Query, codec, index/constraint, transaction, TTL, driver behavior, quyền hoặc consistency. |
| **Service integration test** | Một số kho dữ liệu thật và dependency liên quan; dữ liệu cô lập theo test. | Luồng service → adapter → client; xử lý lỗi và tương tác cache/database. |
| **End-to-end test** | Ứng dụng và môi trường tích hợp gần thực tế; tài nguyên có định danh riêng. | Hành vi qua HTTP/message, retry, đồng bộ bất đồng bộ và cleanup giữa nhiều hệ. |

**Test double** phù hợp cho thuật toán nghiệp vụ, nhưng không chứng minh một truy vấn Cypher, CQL hay BSON thật hoạt động đúng. Ngược lại, dựng một cụm NoSQL cho mọi unit test khiến bộ test chậm, dễ dao động và khó tìm lỗi. Chọn độ chân thực tương ứng với rủi ro muốn kiểm tra.

Với integration test, thường ưu tiên **Testcontainers** hoặc môi trường tạm cô lập để có database và driver thực sự. Cần pin phiên bản image/database phù hợp môi trường triển khai, không mặc định hình thức mock sẽ mô phỏng được behavior như TTL Redis, shard discovery MongoDB hoặc consistency Cassandra.

## 4. Vòng đời một bài integration test

```mermaid
flowchart TD
    A[Khởi động container / xác nhận endpoint test] --> B[Tạo schema, index và quyền test]
    B --> C[Trước mỗi test: cấp namespace, ID và thời gian giả định]
    C --> D[Seed fixture tối thiểu theo kịch bản]
    D --> E[Chạy hành động qua service/adapter/driver]
    E --> F[Assert kết quả và tác động lưu trữ]
    F --> G[AfterEach/finally: hủy task, xóa dữ liệu của test]
    G --> H[AfterAll: đóng client, session và dừng container]
```

Một thứ tự vận hành gợi ý:

1. **Cấp tài nguyên nền** một lần theo class/suite khi hợp lý: container, schema, index, keyspace và client connection pool.
2. **Phân bổ phạm vi riêng** cho từng test trước khi ghi dữ liệu: database, run ID, tên key, partition key hoặc graph marker.
3. **Dựng fixture** theo điều kiện của chính test, chỉ tạo dữ liệu cần để chứng minh hành vi.
4. **Thực thi và assert** qua đúng đường sản phẩm sử dụng; không gọi trực tiếp driver trong assertion nếu mục tiêu là kiểm chứng service.
5. **Cleanup** dữ liệu theo namespace chính xác trong `@AfterEach`/`finally`, kể cả khi test thất bại. Khi setup có thể fail một phần, lưu dấu tài nguyên đã cấp để cleanup được.
6. **Đóng tài nguyên nền** ở cuối phạm vi dùng: cursor, session, client, executor, subscription và container theo cơ chế sở hữu.

Phải thiết kế cleanup **idempotent**: gọi hai lần có cùng tác dụng mong muốn, chẳng hạn xóa một document chưa tồn tại vẫn không tạo lỗi nghiệp vụ. Tuy nhiên, lỗi hạ tầng khiến cleanup không thực hiện được phải được ghi nhận thay vì bỏ qua âm thầm.

## 5. Chọn ranh giới cô lập

| Chiến lược | Ưu điểm | Giới hạn và lưu ý |
| --- | --- | --- |
| **Container riêng cho mỗi test** | Cô lập dữ liệu, tiến trình, cấu hình mạnh; dễ thử cấu hình lỗi. | Startup chậm và tốn RAM/CPU, đặc biệt với Cassandra. |
| **Container chung, database/keyspace riêng** | Tiết kiệm startup; cách ly schema và dữ liệu tốt nếu engine hỗ trợ. | Cần tạo/hủy schema; không phải DB nào cũng hỗ trợ database riêng hoặc được quyền tạo động. |
| **Container chung, collection/table riêng** | Cô lập thao tác ở cấp bảng/collection; dễ kiểm tra index riêng. | Cần tránh trùng tên, migration và lỗi bỏ sót collection phụ. |
| **Chung bảng, có `testRunId`/`tenantId`** | Nhanh và hỗ trợ chạy song song nếu mọi truy vấn đều scoped. | Một lệnh không lọc có thể nhìn dữ liệu của test khác; cleanup khó hơn; cần kiểm thử filter. |
| **Transaction rollback** | Thuận tiện ở DB/operation có hỗ trợ đầy đủ. | Không áp dụng đồng nhất cho Redis, Cassandra, Neo4j và MongoDB; transaction có phạm vi, cấu hình và điều kiện riêng. |
| **Xóa toàn bộ dữ liệu sau mỗi test** | Đơn giản khi tài nguyên dành riêng hoàn toàn cho một test. | Nguy hiểm trong môi trường dùng chung hoặc chạy song song, có thể xóa schema/index hoặc dữ liệu của test khác. |

**Quy tắc ra quyết định:** ưu tiên đơn vị cô lập mạnh nhất vẫn nằm trong ngân sách tốc độ/CI. Với test kiểm chứng xử lý lỗi, quyền hoặc migration, có thể cần container riêng. Với test repository lặp lại hàng trăm kịch bản, một container chung và database/namespace riêng thường hiệu quả hơn.

Không dựa vào việc test hiện “chưa chạy song song” để cho phép `FLUSHALL` hay `DROP DATABASE` trên một endpoint dùng chung. Cần bảo đảm endpoint và quyền xóa nằm trong môi trường test tách biệt ngay từ cấu hình.

## 6. Tạo fixture nhỏ, có chủ đích và tái lập

Một fixture tốt nói rõ *vì sao* mỗi bản ghi tồn tại. Giả sử kiểm tra API chỉ trả đơn hàng theo tenant:

| ID | Tenant | Chủ sở hữu | Trạng thái | Vai trò trong test |
| --- | --- | --- | --- | --- |
| `order-a1` | `tenant-a` | `user-a` | `NEW` | Kết quả cần được tìm thấy. |
| `order-a2` | `tenant-a` | `user-b` | `PAID` | Kiểm tra lọc theo owner nếu use case yêu cầu. |
| `order-b1` | `tenant-b` | `user-c` | `NEW` | Canary phát hiện truy vấn lọt dữ liệu tenant khác. |

Có thể tạo fixture bằng builder/factory:

```java
record OrderSeed(String id, String tenantId, String ownerId,
                 String status, Instant createdAt) {}

final class OrderFixtures {
    static OrderSeed order(String id, String tenant, String owner,
                           String status, Instant at) {
        return new OrderSeed(id, tenant, owner, status, at);
    }
}
```

Test phải chỉ rõ đối tượng được tạo, giá trị nào có ý nghĩa và bất biến được kiểm chứng. Factory giúp giảm lặp code nhưng **không nên tự sinh hàng chục bản ghi ẩn** khiến test khó hiểu. Nếu dùng dữ liệu ngẫu nhiên, lưu seed cố định hoặc ghi seed khi fail để tái hiện được.

### 6.1. Thời gian và ID phải được kiểm soát

Các lỗi khó tái hiện thường đến từ `Instant.now()`, timezone mặc định, ID random không ghi nhận hoặc TTL vừa hết trong lúc CI bị chậm. Ở tầng nghiệp vụ, inject `Clock`:

```java
Clock testClock = Clock.fixed(
    Instant.parse("2026-01-15T09:30:00Z"),
    ZoneOffset.UTC
);

// Service thực tế nhận Clock qua constructor.
// Tránh dùng System.currentTimeMillis() rải rác trong logic.
```

Dữ liệu timestamp sẽ ổn định, không phụ thuộc máy CI. Với ID, phân biệt hai nhu cầu: ID **dễ đọc, cố định trong phạm vi test** để assertion rõ ràng, và ID **namespace duy nhất giữa các test/suite** để tránh xung đột. Ví dụ `runId + ":order-a1"` kết hợp cả hai.

Đối với kiểm thử TTL thực của Redis, thời gian hết hạn do **Redis server** quyết định, `Clock.fixed` của Java không làm Redis TTL chạy nhanh hơn. Dùng TTL ngắn nhưng đủ khoảng dự phòng, timeout hữu hạn và Awaitility/polling phù hợp, hoặc tách unit test thời gian nghiệp vụ khỏi integration test expiration. Tránh `Thread.sleep(5000)` như mặc định cho mọi test.

### 6.2. Seed theo đúng đường nghiệp vụ cần kiểm tra

Khi test repository, có thể insert trực tiếp bằng driver/collection nếu muốn cô lập logic read path. Khi test luồng create, nên tạo input qua service/API và kiểm tra dữ liệu từ kho lưu trữ. **Không seed qua chính method đang được test nếu việc seed phụ thuộc vào hành vi method đó**; lỗi ở đường seed có thể che lỗi thực.

Sau setup, có thể kiểm tra invariant fixture (đúng số bản ghi, đúng tenant và index/constraint) trước khi thực hiện hành động chính. Khi assertion thất bại, thông điệp nên nêu rõ trường hợp test và giá trị kỳ vọng, tránh báo lỗi bí ẩn do fixture rỗng.

## 7. Testcontainers: môi trường tích hợp có vòng đời rõ ràng

**Testcontainers** giúp JUnit khởi chạy những container Docker tạm bằng image được pin version. Nó cung cấp địa chỉ host/port thực tế từ container đang chạy, thuận tiện để thực hiện test với driver thật.

Mẫu phụ thuộc khái niệm trong Maven (điều chỉnh version/BOM theo project hiện hành):

```xml
<!-- Test scope; version do BOM/test dependencies của dự án quản lý. -->
<dependency>
  <groupId>org.testcontainers</groupId>
  <artifactId>junit-jupiter</artifactId>
  <scope>test</scope>
</dependency>
<dependency>
  <groupId>org.testcontainers</groupId>
  <artifactId>mongodb</artifactId>
  <scope>test</scope>
</dependency>
```

Các version Testcontainers có thể thay đổi artifact/module hoặc API; kiểm tra bộ dependency thực tế của dự án. Phụ thuộc còn cần JUnit 5 và driver MongoDB. Với Redis có thể dùng `GenericContainer`, Cassandra/Neo4j có module chuyên dụng nếu hỗ trợ phiên bản đang dùng.

### 7.1. Chọn vòng đời container

- `@Container static` với `@Testcontainers`: container thường được JUnit extension khởi động và dùng chung giữa các method của class, rồi dừng theo lifecycle của extension.
- `@Container` trên field instance: có thể tạo container cho từng test instance/method, tốn startup hơn.
- Container tái sử dụng giữa nhiều test class/suite chỉ nên dùng khi có cơ chế quản lý vòng đời/cleanup rõ ràng; không trộn lẫn với Spring context đang cache mà không kiểm soát endpoint.
- Testcontainers reuse mode là lựa chọn phát triển riêng, **không phải mặc định bảo đảm cô lập CI**. Chỉ dùng khi đã chấp nhận và xử lý trạng thái tồn dư của container.

Không cố định `localhost:27017` hay `localhost:6379` trong test khi container có port được ánh xạ động. Lấy URI và mapped port qua API Testcontainers; CI có thể chạy nhiều build song song.

## 8. Ví dụ hoàn chỉnh: MongoDB + JUnit 5 với database riêng mỗi test

Đây là ví dụ integration test tối giản bằng MongoDB Java Driver và Testcontainers, phù hợp để chứng minh tạo fixture, cô lập và cleanup. Các import/phụ thuộc nên được bổ sung theo Testcontainers, MongoDB Java Driver và JUnit 5 đang dùng.

```java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.util.UUID;

import static org.junit.jupiter.api.Assertions.assertEquals;

@Testcontainers
class OrdersMongoIT {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer(
        DockerImageName.parse("mongo:7.0")
    );

    private MongoClient client;
    private String databaseName;
    private MongoCollection<Document> orders;

    @BeforeEach
    void setUp() {
        // Tên riêng cho từng test method, chỉ chứa chữ/số/_.
        databaseName = "it_" + UUID.randomUUID()
            .toString().replace("-", "");

        client = MongoClients.create(mongo.getReplicaSetUrl());
        orders = client.getDatabase(databaseName)
            .getCollection("orders");
    }

    @Test
    void readsOnlyOrdersForRequestedTenant() {
        orders.insertMany(java.util.List.of(
            new Document("_id", "a1")
                .append("tenantId", "tenant-a")
                .append("status", "NEW"),
            new Document("_id", "a2")
                .append("tenantId", "tenant-a")
                .append("status", "PAID"),
            new Document("_id", "b1")
                .append("tenantId", "tenant-b")
                .append("status", "NEW")
        ));

        long resultCount = orders.countDocuments(
            Filters.eq("tenantId", "tenant-a")
        );

        assertEquals(2L, resultCount);
    }

    @AfterEach
    void cleanUp() {
        try {
            if (client != null && databaseName != null) {
                client.getDatabase(databaseName).drop();
            }
        } finally {
            if (client != null) {
                client.close();
            }
        }
    }
}
```

Giải thích giới hạn của ví dụ:

1. Container MongoDB có vòng đời ở cấp class, nên tránh startup cho từng method. **Database test có tên duy nhất theo method**, hỗ trợ tách dữ liệu khi nhiều test chạy trên một container.
2. Method test tạo dữ liệu đầu vào rõ ràng; không cần dựa vào kết quả của method khác.
3. `@AfterEach` chỉ drop đúng database mà test tạo, trong `finally` vẫn đóng client. Cleanup có thể tiếp tục dù assertion ở method test thất bại.
4. Đoạn này kiểm tra predicate MongoDB ở mức driver; để kiểm thử **service/repository thực tế**, thay thao tác `countDocuments` bằng method của repository và assert kết quả theo tenant/owner.
5. Đây là **integration test đơn giản**, chưa có index, auth, transaction hoặc failover. Nếu môi trường thực cần replica set/sharding phức tạp hơn, lựa chọn topology tương ứng với mục tiêu test.
6. Khi CI bị kill đột ngột, `@AfterEach` có thể không chạy; container chuyên dụng cho suite và cơ chế thu hồi của Testcontainers giúp giảm tồn dư. Môi trường dùng chung vẫn cần chiến lược orphan cleanup riêng.

**Quan trọng:** `drop()` chỉ an toàn vì `databaseName` do test tự tạo và client được trỏ vào container test đã xác nhận. Không sao chép logic drop database này vào một integration test dùng URI lấy từ môi trường không được bảo vệ.

### 8.1. Kết nối Spring Boot với container

Nếu test dùng Spring Data MongoDB, `@DynamicPropertySource` có thể đưa URI vào ApplicationContext thay vì hard-code:

```java
@SpringBootTest
@Testcontainers
class OrdersRepositorySpringIT {
    @Container
    static final MongoDBContainer mongo =
        new MongoDBContainer(DockerImageName.parse("mongo:7.0"));

    private static final String TEST_DB = "it_orders_"
        + UUID.randomUUID().toString().replace("-", "");

    @DynamicPropertySource
    static void configureMongo(DynamicPropertyRegistry registry) {
        registry.add("spring.data.mongodb.uri",
            () -> mongo.getReplicaSetUrl(TEST_DB));
    }

    // @Autowired repository và test cases...
    // Dọn document hoặc drop database riêng của class khi kết thúc.
}
```

Ví dụ giả định Spring Boot 3/Spring Test, Testcontainers và một cấu hình MongoDB dùng URI. Chi tiết property có thể thay đổi theo phiên bản framework. `TEST_DB` là **một database riêng theo class**; nếu nhiều method cùng dùng nó, cần setup/cleanup mỗi method và không cho test methods xóa toàn bộ dữ liệu trong khi chạy song song. Nếu dùng context caching giữa class nhưng endpoint/container thay đổi, cân nhắc `@DirtiesContext` ở phạm vi phù hợp hoặc một container có vòng đời không ngắn hơn ApplicationContext.

`@Transactional` không phải “nút reset” chung cho mọi NoSQL. MongoDB transactions đòi hỏi topology/cấu hình thích hợp và chỉ rollback thao tác thuộc đúng transaction; Redis writes, Cassandra operations và event ngoài luồng không tự rollback cùng transaction của MongoDB.

## 9. Redis: cô lập theo prefix và TTL, tránh xóa toàn server

Redis lưu dữ liệu theo keyspace; trong ứng dụng cache còn có TTL, eviction, Lua script, key pattern và trạng thái connection. Một bài test cache nên tạo key namespace riêng:

```text
it:<suiteId>:<testId>:orders:a1
it:<suiteId>:<testId>:orders:a2
it:<suiteId>:<testId>:cache:customer-5
```

Ví dụ kiểm thử Redis với Lettuce và một `GenericContainer` (đoạn rút gọn; import JUnit/Testcontainers/Lettuce tương ứng):

```java
@Testcontainers
class RedisCacheIT {
    @Container
    static final GenericContainer<?> redis = new GenericContainer<>(
        DockerImageName.parse("redis:7.2-alpine"))
        .withExposedPorts(6379);

    private RedisClient client;
    private StatefulRedisConnection<String, String> connection;
    private String prefix;
    private final Set<String> createdKeys = new HashSet<>();

    @BeforeEach
    void setUp() {
        String uri = "redis://" + redis.getHost() + ":"
            + redis.getMappedPort(6379);

        client = RedisClient.create(uri);
        connection = client.connect();
        prefix = "it:" + UUID.randomUUID() + ":";
    }

    @Test
    void cacheEntryCanBeRead() {
        String key = prefix + "order:a1";
        createdKeys.add(key); // Đăng ký cleanup trước thao tác ghi.
        connection.sync().setex(key, 600, "{\"status\":\"NEW\"}");

        assertEquals("{\"status\":\"NEW\"}",
            connection.sync().get(key));
    }

    @AfterEach
    void cleanUp() {
        try {
            if (connection != null) {
                for (String key : createdKeys) {
                    connection.sync().del(key);
                }
            }
        } finally {
            createdKeys.clear();
            if (connection != null) connection.close();
            if (client != null) client.shutdown();
        }
    }
}
```

Mỗi test có prefix riêng; mọi key được tạo phải được theo dõi hoặc tìm và dọn trong phạm vi của chính test. Trong hệ thống thực, adapter có thể tạo thêm key phụ như index, lock, counter hoặc invalidation marker; phải đưa chúng vào hợp đồng cleanup. Đặt TTL hữu hạn để giảm nguy cơ key còn mãi khi tiến trình test bị kill; **TTL không thay thế việc cleanup thành công**.

Tránh `FLUSHALL`/`FLUSHDB` nếu có bất kỳ khả năng Redis được chia sẻ hoặc test chạy song song. Ngay cả Redis container riêng của một test class cũng cần cân nhắc khi các method chạy đồng thời. Với Redis Cluster, prefix không nhất thiết làm các key nằm cùng hash slot; dùng hash tag có chủ đích nếu API multi-key yêu cầu, đồng thời tránh tạo hot slot không cần thiết.

**Kiểm thử TTL:** assert logic cache và expiration bằng công cụ polling có timeout, không hard-code rằng Redis sẽ xóa chính xác từng mili-giây. Phân biệt key “hết hạn về mặt logic” với thời điểm reclaim bộ nhớ bên trong Redis.

## 10. Cassandra: keyspace, partition và schema agreement

Cassandra có khái niệm **keyspace**, **table**, **partition key**, replication, consistency level, TTL/tombstone và quy trình đồng bộ schema. Vì vậy, việc xóa hàng loạt không giống MongoDB hay Redis.

### 10.1. Keyspace riêng theo suite/class

Trên Cassandra test container độc lập, có thể tạo keyspace riêng cho mỗi class hoặc suite:

```sql
CREATE KEYSPACE it_abc123
WITH replication = {
  'class': 'SimpleStrategy',
  'replication_factor': 1
};

CREATE TABLE it_abc123.events_by_tenant (
    tenant_id text,
    test_run_id text,
    event_id uuid,
    state text,
    PRIMARY KEY ((tenant_id, test_run_id), event_id)
);
```

Keyspace `it_abc123` là tên do test tạo từ tập ký tự an toàn, **không ghép trực tiếp tên do user nhập**. Tên keyspace/table là identifier CQL, không bind theo cách bind giá trị trong prepared statement. Nên tạo từ whitelist quy tắc và giữ danh sách tài nguyên đã cấp.

Với mỗi test, dùng `test_run_id` riêng và truy vấn đầy đủ partition key. Khi cleanup, có thể xóa partition của test hoặc drop cả keyspace khi class kết thúc. Việc xóa nhiều row/partition qua CQL có thể tạo **tombstone**, làm ảnh hưởng tới phép đo hiệu năng sau đó. Nếu mục tiêu là benchmark/tombstone behavior, cần một môi trường dữ liệu riêng được tái tạo có kiểm soát thay vì chạy benchmark trên keyspace vừa trải qua hàng nghìn lần xóa.

### 10.2. Tạo schema và chờ hệ thống sẵn sàng

Sau lệnh DDL, test cần chắc rằng cluster đã sẵn sàng xử lý query trước khi seed. Với cụm nhiều node, phải tính **schema agreement** và trạng thái node; chỉ mở được socket CQL chưa chứng minh mọi table/index đã có trên các node.

Khi dùng Java Driver, một `CqlSession` thường được tái sử dụng trong phạm vi phù hợp, đóng khi xong suite/class. Không mở/đóng session cho từng bản ghi; không chia sẻ session rồi đổi mutable default keyspace bừa bãi giữa các test. Query nên chỉ rõ keyspace hoặc dùng session được cấu hình đúng ngữ cảnh.

### 10.3. Những điều khiến cleanup Cassandra dễ sai

- `TRUNCATE table` xóa dữ liệu **toàn bảng**, không phù hợp khi nhiều test dùng chung bảng hoặc keyspace.
- `DELETE` theo khóa không chứng minh tất cả dữ liệu liên quan của test đã bị xóa nếu test còn ghi vào nhiều bảng/materialized views.
- TTL cũng có thể tạo tombstone; không phải cách reset dữ liệu tức thời và sạch chi phí.
- Thay đổi consistency level hoặc topology có thể khiến đọc/ghi ngay sau cleanup quan sát khác nhau tùy điều kiện.
- Nếu test có batch async write, cần hoàn tất/cancel các write trước teardown để tránh chúng ghi ngược vào partition vừa dọn.

Nếu keyspace dùng riêng hoàn toàn cho một class, `DROP KEYSPACE` ở `@AfterAll` có thể đơn giản hơn việc xóa từng row; nhưng thao tác DDL có chi phí, cần đợi các client ngừng sử dụng và bảo đảm không có test khác vẫn tham chiếu nó.

## 11. Neo4j: tạo đồ thị và xóa đúng subgraph của test

Neo4j lưu node, relationship và property. Fixture thường cần **một đồ thị nhỏ nhưng đúng cấu trúc** thay vì một tập document độc lập. Ví dụ:

```cypher
CREATE (u:TestUser {
  id: $userId, testRunId: $testRunId
})
CREATE (p:TestProject {
  id: $projectId, testRunId: $testRunId
})
CREATE (u)-[:TEST_MEMBER_OF]->(p)
```

Khi kiểm tra query về thành viên dự án, cần có cả ca dương và ca âm như user khác không có relationship. Thực thi qua `Driver`/`Session` thật và tham số Cypher; không lấy ID từ fixture của test chạy trước.

Cleanup trong một graph **dành riêng cho test**, khi mọi node của subgraph đều gắn `testRunId`:

```cypher
MATCH (n)
WHERE n.testRunId = $testRunId
DETACH DELETE n
```

`DETACH DELETE` xóa cả relationship gắn với node được chọn. Vì vậy, **chỉ dùng khi graph fixture hoàn toàn tách biệt**, không tạo cạnh từ node test tới node dùng chung hoặc dữ liệu cần giữ lại. Nếu có quan hệ ngoài phạm vi, cleanup phải được thiết kế rõ ràng theo tập ID/node/relationship sở hữu bởi test; không chạy `MATCH (n) DETACH DELETE n` trên graph có thể chia sẻ.

Một số Neo4j edition/triển khai hỗ trợ nhiều database, nhưng không được giả định tính năng này luôn sẵn có. Khi không có database riêng, dùng nhãn và property namespace rõ ràng, test container độc lập hoặc graph hoàn toàn chuyên dụng.

**Tài nguyên cần đóng:** `Result`/stream phải được tiêu thụ hoặc đóng đúng API, `Session` đóng sau mỗi thao tác test, `Driver` có thể sống ở phạm vi class/suite và phải đóng khi kết thúc. Đừng thực hiện cleanup khi transaction khác của test vẫn mở. Khi muốn kiểm thử transaction rollback, dùng transaction Neo4j rõ ràng; không dựa vào rollback của một kho khác để xóa graph.

## 12. Kiểm thử luồng dùng nhiều kho dữ liệu

Một use case có thể đồng thời ghi MongoDB, cập nhật cache Redis, phát sự kiện sang Cassandra và ghi quan hệ Neo4j. **Cleanup từng kho không phải một transaction phân tán.** Nếu test fail sau khi chỉ hai trong bốn bước ghi thành công, teardown vẫn phải tìm và thu hồi các tài nguyên đã tạo.

```mermaid
sequenceDiagram
    participant T as JUnit test
    participant M as MongoDB
    participant R as Redis
    participant C as Cassandra
    participant N as Neo4j
    T->>T: Cấp testRunId duy nhất
    T->>M: Seed order trong database test
    T->>R: Ghi cache key với prefix test
    T->>C: Ghi event vào partition test
    T->>N: Tạo node + relationship test
    T->>T: Thực thi workflow, assert
    Note over T: finally / AfterEach
    T->>N: Xóa subgraph thuộc testRunId
    T->>C: Xóa partition hoặc keyspace test
    T->>R: Xóa các key đã tạo
    T->>M: Drop database/collection test
    T->>T: Đóng client, session, executor
```

Thứ tự cleanup phụ thuộc quan hệ nghiệp vụ và asynchronous jobs đang chạy. Một thiết kế thực tế thường cần **quiescence** trước: đợi job/event của test kết thúc hoặc cancel chúng, tắt nguồn tạo ghi mới, rồi dọn dữ liệu. Nếu cleanup trước khi consumer xử lý xong, consumer có thể tái tạo Redis key hoặc document sau teardown.

Có thể thiết kế `FixtureScope implements AutoCloseable` với danh sách cleanup actions được đăng ký ngay khi cấp tài nguyên. Chạy hành động cleanup ở **thứ tự ngược chiều tạo phụ thuộc**, tiếp tục các bước khác khi một bước lỗi và tổng hợp lỗi cleanup thành báo cáo. Không nuốt exception teardown vì sẽ khiến dữ liệu rác lan sang các test sau.

### 12.1. Ví dụ scope quản lý cleanup

```java
final class FixtureScope implements AutoCloseable {
    private final Deque<AutoCloseable> actions = new ArrayDeque<>();

    void onCleanup(AutoCloseable action) {
        actions.push(action);
    }

    @Override
    public void close() throws Exception {
        Exception first = null;

        while (!actions.isEmpty()) {
            try {
                actions.pop().close();
            } catch (Exception ex) {
                if (first == null) {
                    first = ex;
                } else {
                    first.addSuppressed(ex);
                }
            }
        }

        if (first != null) {
            throw first;
        }
    }
}
```

Cách dùng khái niệm:

```java
try (FixtureScope fixture = new FixtureScope()) {
    // Cấp namespace, client, dữ liệu...
    // fixture.onCleanup(() -> deleteOnlyThisTestsKeys());
    // fixture.onCleanup(() -> dropOnlyThisTestsDatabase());
    // Assert nghiệp vụ.
}
```

Lệnh `push` nghĩa là action đăng ký **sau** sẽ được chạy **trước**. Đăng ký cleanup ngay khi tạo tài nguyên thành công, để setup thất bại nửa chừng vẫn có thể thu hồi những gì đã tạo. Tránh đăng ký drop DB trước khi hoàn tất đóng task/client còn ghi vào DB; thứ tự nên thể hiện phụ thuộc thật.

Dùng `try-with-resources` cũng giúp giữ exception của test làm lỗi chính và đưa lỗi cleanup thành suppressed exception khi có thể. Trong `@AfterEach` độc lập, hệ thống test cũng có cơ chế tổng hợp lỗi; không cố nuốt hoặc thay lỗi chỉ để test “xanh”.

## 13. Kiểm thử bất đồng bộ, retry và eventual consistency

Các luồng NoSQL có thể có read replica, async cache invalidation, event consumer, CDC, materialized view, TTL và retry. Một test dễ bị flaky nếu gọi write rồi lập tức assert rằng mọi thành phần đã nhìn thấy dữ liệu cuối cùng.

**Phân biệt ba kỳ vọng:**

1. **Read-your-writes** của chính connection/transaction theo semantics được hỗ trợ.
2. **Hội tụ cuối cùng** sau khi consumer hoặc replica cập nhật.
3. **Bất biến phải luôn đúng**, ví dụ không bao giờ trả đơn hàng tenant khác dù cache còn cũ.

Với hành vi bất đồng bộ, dùng **eventually assertion có timeout hữu hạn**. Ví dụ với Awaitility:

```java
await()
    .atMost(Duration.ofSeconds(10))
    .pollInterval(Duration.ofMillis(100))
    .untilAsserted(() ->
        assertEquals("DELIVERED",
            orderReadModel.findStatus(trustedTenantId, orderId))
    );
```

Chỉ sử dụng kiểu polling này cho thuộc tính thật sự **eventually consistent**. Không biến mọi assertion thành `await` vì sẽ che lỗi logic tức thời và kéo dài thời gian phát hiện. Timeout cần phù hợp SLA, không kéo lên nhiều phút chỉ vì CI đôi khi chậm; nếu cần tăng, trước tiên đo queue/consumer, retry và độ trễ môi trường.

Trước cleanup, phải bảo đảm background work đã hoàn tất hoặc bị cancel và không còn quyền ghi dữ liệu của test. Nếu consumer retry sau khi dữ liệu xóa, có thể tái sinh fixture. Với test container dành riêng cho một test, việc dừng producer/consumer rồi hủy container có thể đáng tin cậy hơn cố xóa dữ liệu từng kho.

## 14. Chạy song song: nguy cơ cạnh tranh dữ liệu và tài nguyên

**Cô lập theo ID** chỉ thực sự hiệu quả nếu mọi thao tác đọc, ghi, xóa, cập nhật và cleanup đều tuân thủ phạm vi đó. Các kiểu cạnh tranh thường gặp:

- Hai test cùng dùng `order-001` hoặc `tenant-a` làm khóa trong collection/bảng dùng chung.
- Một test gọi `deleteAll()`, `TRUNCATE`, `FLUSHDB` hoặc `MATCH (n) DETACH DELETE n` trong khi test khác đang đọc.
- `@BeforeAll` của hai class cùng tạo index/schema có tên trùng, một class drop trước khi class kia xong.
- Spring ApplicationContext cache dùng endpoint container đã dừng hoặc property từ class trước.
- Executor/job thuộc test A tiếp tục ghi sau khi test A teardown, làm bẩn phạm vi test B.
- Port cố định khiến CI concurrent builds tranh nhau một service.

Các chiến lược kiểm soát:

1. Namespace riêng ở đúng granularity; dùng ID được tạo ở test hoặc suite, có quy tắc truy vấn scoped.
2. Cấp database/keyspace/graph riêng nếu có thể, hoặc dùng container riêng cho các kịch bản có thao tác destructive.
3. Khi chỉ có một tài nguyên dùng chung nhưng cleanup ở cấp toàn bảng, đặt test **chạy tuần tự có chủ đích** và ghi chú lý do. Đừng trông chờ thứ tự thực thi ngầm.
4. Nếu dùng `@TestInstance(PER_CLASS)` hoặc field mutable chung, kiểm tra thread safety; fixture `Set`/`List` dùng trong teardown phải thuộc riêng từng test.
5. Giới hạn số container Cassandra/Neo4j khởi động đồng thời theo ngân sách CPU/RAM của CI để tránh timeout giả.
6. Chạy lặp lại với thứ tự khác và cấu hình parallel thật, không chỉ một lần chạy tuần tự trên laptop.

**Isolation của DB transaction không thay thế isolation của test.** Transaction bảo vệ một số thao tác theo semantics database, nhưng test vẫn có thể tranh cache, queue, index, schema hoặc tài nguyên nền.

## 15. Chặn nguy cơ cleanup nhầm môi trường

Dù repository test chỉ dùng endpoint tạm theo thiết kế, cấu hình CI có thể thay đổi hoặc biến môi trường có thể bị ghi đè. Một lệnh `DROP DATABASE`, `FLUSHALL` hoặc `DROP KEYSPACE` phải được bảo vệ bằng thiết kế, ví dụ:

- Test tạo container trong chính run và lấy URI/mapped port từ container đó; không lấy URI tùy ý từ profile chung cho integration test destructive.
- Tên database/keyspace bắt đầu bằng prefix kiểm soát (`it_...`) và được tạo trong test run, không chấp nhận tên từ HTTP request.
- Credential test giới hạn trong vùng test; không dùng secret production hoặc quyền admin production.
- Với môi trường test dùng chung, cleanup chỉ xóa đúng ID/keyspace đã cấp, không dùng lệnh toàn hệ thống.
- Nếu metadata sở hữu tài nguyên không rõ, **dừng và báo lỗi** thay vì đoán tên để xóa.
- Trong pipeline, gắn nhãn/id của run vào tài nguyên ngoài (topic, queue, bucket, index, database) để có thể tìm và dọn orphan sau khi job bị kill.

Dữ liệu fixture phải dùng tài khoản, đơn hàng và định danh **giả**. Nếu cần hình dạng/độ phân phối giống production, sinh dữ liệu tổng hợp hoặc dữ liệu đã được xử lý theo quy định, không copy nguyên bản PII/token/credential từ production vào test logs hay seed files.

## 16. Dọn tài nguyên: không chỉ xóa bản ghi

Một test kết thúc đúng cần xem các nhóm tài nguyên:

| Loại tài nguyên | Ví dụ | Phải đóng/dọn thế nào? |
| --- | --- | --- |
| Dữ liệu | MongoDB documents, Redis keys, Cassandra partitions, Neo4j nodes/relationships | Xóa theo phạm vi test hoặc hủy database/keyspace/container thuộc test. |
| Schema/index | Collections, tables, indexes, constraints, temporary keyspaces | Hủy ở cuối cấp sở hữu, không làm mất schema của test đang chạy. |
| Client | `MongoClient`, Lettuce `RedisClient`, Cassandra `CqlSession`, Neo4j `Driver` | Đóng đúng lifecycle; không mở client mới cho từng row hoặc để thread pool bên trong còn sống. |
| Connection/session | Redis connection, Neo4j `Session`/`Transaction`, cursor/result | Đóng khi dùng xong, nhất là khi test exception hoặc stream chưa tiêu thụ. |
| Async | Executor, CompletableFuture, scheduled retry, subscriber, consumer | Chờ/cancel và shutdown theo timeout; tránh tác vụ chạy sau cleanup. |
| Container | MongoDB/Redis/Cassandra/Neo4j test instances | Để Testcontainers extension/lifecycle manager dừng khi owner kết thúc. |
| Quan sát/log | Trace exporter, log sink, in-memory metric registry | Flush/close khi cần; không để state dùng chung ảnh hưởng assertion test khác. |

Ví dụ với Neo4j driver:

```java
try (Session session = driver.session()) {
    String userId = session.executeRead(tx ->
        tx.run("""
            MATCH (u:TestUser {id: $id, testRunId: $run})
            RETURN u.id AS id
            """, Map.of("id", userIdUnderTest, "run", testRunId))
          .single().get("id").asString()
    );

    assertEquals(userIdUnderTest, userId);
}

// Driver được đóng tại phạm vi sở hữu (class/suite).
```

`try-with-resources` đóng session ngay cả khi assertion ném exception. Với connection/cursor Cassandra và MongoDB, sử dụng API đóng tương ứng khi trả về stream/result lazy. Không đóng client singleton đang được test khác sử dụng.

## 17. Tổ chức test suite để dễ bảo trì

Một cấu trúc logic có thể như sau (minh họa, không bắt buộc tổ chức thư mục cụ thể):

```text
test-support/
  ContainerEnvironment        # Khởi động và công bố endpoint test
  TestNamespace               # Tạo ID/database/keyspace/prefix riêng
  MongoFixtures               # Seed documents và chỉ mục test
  RedisFixtures               # Seed cache keys + track TTL/cleanup
  CassandraFixtures           # Keyspace/table và partition fixtures
  GraphFixtures               # Node/relationship graph nhỏ
  FixtureScope                # Đăng ký cleanup theo ownership
tests/
  OrdersMongoIT               # Repository/query semantics
  OrdersCacheIT               # Redis cache behavior
  OrdersTimelineIT            # Cassandra partition/consistency
  RelationshipGraphIT         # Neo4j traversal/transaction
  OrderWorkflowIT             # Multi-store end-to-end flow
```

Tách **test infrastructure helper** khỏi **fixture nghiệp vụ**. Helper biết start container, tạo namespace, cleanup; fixture nghiệp vụ biết tạo “order pending thuộc tenant A”. Nếu gom tất cả vào một class test base rất lớn, việc test vô tình kéo theo đủ bốn database sẽ làm suite chậm và che phụ thuộc.

Nên dùng annotation/tag để chạy nhóm test tốn tài nguyên trong CI phù hợp, ví dụ `integration`, `slow` hoặc `multi-store`. Cần thống nhất dependency version với production driver để tránh “test chạy trên driver khác”.

## 18. Các lỗi phổ biến và hướng sửa

| Hiện tượng | Nguyên nhân thường gặp | Hướng xử lý |
| --- | --- | --- |
| Test pass riêng nhưng fail khi chạy cả suite | Trùng ID, fixture phụ thuộc thứ tự, cleanup rộng, context cache lẫn dữ liệu. | Namespace riêng, chạy thứ tự ngẫu nhiên, kiểm tra cleanup và lifecycle context. |
| Test đầu pass, test sau nhận thêm bản ghi | Dữ liệu cũ chưa xóa, task async ghi sau teardown, Redis TTL chưa hết. | Dọn đúng namespace; chặn producer/job trước cleanup; assert trạng thái ban đầu. |
| Redis test chỉ fail trong CI parallel | `FLUSHDB` xóa dữ liệu class khác hoặc key prefix trùng. | Prefix riêng và track key; Redis container riêng cho destructive tests. |
| Cassandra test timeout sau tạo table | Schema chưa sẵn sàng, cụm quá tải hoặc session/consistency chưa đúng. | Chờ readiness/schema agreement có timeout; giới hạn container startup đồng thời. |
| Neo4j test mất node của test khác | Cleanup `DETACH DELETE` chọn node không thuộc fixture. | Chỉ xóa subgraph test, không tạo cạnh với shared node. |
| Spring test gặp connection refused ở class thứ hai | Cached context giữ URI của container đã stop. | Đồng bộ lifecycle container-context, `@DirtiesContext` khi hợp lý. |
| Test TTL lúc pass lúc fail | Sleep cố định, timeout sát TTL, phụ thuộc clock server. | Poll có timeout, điều chỉnh TTL, tách thời gian nghiệp vụ khỏi expiration thực. |
| Fixture quá lớn, test rất chậm | Seed dữ liệu ngẫu nhiên không cần thiết, khởi động container mỗi method. | Fixture tối thiểu; chia lớp unit/integration; tái sử dụng container trong phạm vi an toàn. |
| Cleanup báo lỗi che mất assertion | Teardown ném exception mới, log thiếu thông tin đầu tiên. | Dùng scope/finally, tổng hợp suppressed failures và lưu nguyên nhân ban đầu. |
| Test xóa nhầm database ngoài CI | URI cấu hình sai, drop không kiểm tra ownership. | Endpoint chỉ từ container test, prefix/credential test, guard fail closed. |

## 19. Quy trình kiểm chứng chất lượng một bộ test

Sau khi có fixture và cleanup, hãy kiểm chứng chính **hạ tầng test**:

1. Chạy riêng từng test với dữ liệu mới hoàn toàn.
2. Chạy toàn bộ class nhiều lần để phát hiện thứ tự phụ thuộc.
3. Chạy class theo thứ tự đảo và thử parallel ở mức CI thực tế.
4. Cố tình làm một assertion fail; xác nhận `@AfterEach` vẫn dọn tài nguyên và lỗi gốc hiển thị.
5. Cố tình tạo lỗi giữa quá trình setup; xác minh các tài nguyên đã tạo vẫn được ghi nhận và thu hồi.
6. Giả lập async write chậm; xác nhận task bị chặn/cancel trước cleanup và không tái tạo dữ liệu.
7. Kiểm tra không còn các namespace, key, document, node hoặc keyspace thuộc run sau khi suite kết thúc thành công.
8. So sánh thời gian startup, CPU/RAM và số container với ngân sách CI; nếu tối ưu, giữ nguyên mức cô lập quan trọng.

**Một bài test pass chưa chứng minh nó sạch.** Hãy đo số lượng dữ liệu còn sót và số tài nguyên còn mở, đồng thời chạy thử một suite mới trên môi trường vừa dùng để phát hiện side effect.

### 19.1. Checklist review test

| Câu hỏi review | Điều mong đợi |
| --- | --- |
| Fixture của test có đủ và dễ đọc không? | Chỉ có bản ghi liên quan, dữ liệu tạo trong chính test hoặc factory rõ ràng. |
| ID/time/random có thể tái hiện không? | Clock được kiểm soát, random seed/namespace được quản lý. |
| Test có phụ thuộc kết quả test khác không? | Không; chạy thứ tự bất kỳ vẫn đạt. |
| Mọi thao tác cleanup có đúng phạm vi không? | Không có lệnh xóa toàn hệ thống trên nguồn dùng chung. |
| Có thao tác async còn chạy lúc teardown không? | Không; đã quiesce/cancel theo chính sách. |
| Có đóng đúng client/session/container không? | Resource có owner/lifecycle rõ ràng. |
| Nếu fail setup/cleanup thì có thông báo không? | Có lỗi chẩn đoán và không lặng lẽ để state bẩn. |
| Bộ test có thật sự kiểm chứng driver/DB cần thiết không? | Integration test dùng database thật, unit test chỉ dùng fake khi hợp lý. |

## 20. Bài tập thực hành

**Bối cảnh:** hệ thống Java dùng MongoDB lưu đơn hàng, Redis cache trạng thái, Cassandra lưu sự kiện và Neo4j giữ quan hệ thành viên nhóm. Một số integration test đang chia sẻ cùng database và gọi `deleteAll()` ở cuối mỗi method. Khi CI chạy song song, test thỉnh thoảng không tìm thấy đơn hàng vừa tạo.

Thiết kế lại bộ test theo các yêu cầu:

1. Chọn cấp độ kiểm thử cho `OrderRepository`, `OrderCache`, `EventTimelineRepository` và `TeamMembershipGraph`. Giải thích test nào dùng driver thật và test nào có thể chỉ dùng fake.
2. Dùng Testcontainers để cấp ít nhất MongoDB và Redis; lấy URI/port động; không cấu hình endpoint production.
3. Viết fixture có `tenant-a`, `tenant-b` và các đơn hàng có owner khác nhau. Dùng namespace/database riêng để test chạy song song không can thiệp nhau.
4. Với Redis, tạo cache key có prefix test và TTL; kiểm tra hit/miss và bảo đảm chỉ xóa key thuộc test.
5. Với Cassandra, thiết kế keyspace hoặc partition riêng, xác minh query theo partition key, rồi cleanup không tạo ảnh hưởng tới test khác. Giải thích tác động tombstone/TTL.
6. Với Neo4j, tạo một đồ thị nhỏ user–project và test query quan hệ; xóa đúng subgraph theo `testRunId` mà không xóa node bên ngoài.
7. Tạo kịch bản luồng kết hợp nhiều kho, thêm một assertion fail có chủ ý và một async write bị chậm; chứng minh cleanup vẫn thu hồi dữ liệu, không để job ghi lại sau teardown.
8. Chạy bộ test lặp lại, đổi thứ tự và thử parallel; ghi nhận thời gian, các namespace còn sót và các tài nguyên không được đóng.

**Tiêu chí hoàn thành:** mỗi test tự tạo dữ liệu cần thiết, cô lập khỏi test khác và môi trường thật; dữ liệu NoSQL, schema, session và container được quản lý theo vòng đời có owner rõ ràng; cleanup chạy an toàn kể cả khi test fail; các trường hợp chạy lặp, đảo thứ tự và song song vẫn có kết quả nhất quán mà không cần dọn thủ công giữa các lần chạy.
