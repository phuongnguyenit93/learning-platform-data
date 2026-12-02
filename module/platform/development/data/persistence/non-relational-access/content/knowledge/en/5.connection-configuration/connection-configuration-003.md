# Phân biệt client, session, kết nối vật lý và bộ kết nối dùng chung

## 1. Vấn đề: vì sao “mở kết nối đến NoSQL” là cách nói chưa đủ?

Trong ứng dụng Java, một câu như “mỗi request mở một kết nối MongoDB/Redis/Cassandra/Neo4j” có thể dẫn đến thiết kế không phù hợp. Các driver thường có nhiều lớp tài nguyên: **client hoặc driver cấp ứng dụng**, **session hoặc ngữ cảnh thao tác**, **kết nối mạng vật lý**, và **connection pool** quản lý kết nối để tái sử dụng. Tên gọi khác nhau giữa các hệ; đặc biệt, đối tượng tên `Session` không luôn có vòng đời giống nhau.

Bài học thuộc phần **Kết nối và cấu hình** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Khi ứng dụng Java truy cập kho tài liệu MongoDB, kho khóa–giá trị Redis, kho cột rộng Cassandra hay cơ sở dữ liệu đồ thị Neo4j, việc hiểu bốn lớp tài nguyên này giúp tránh tạo quá nhiều socket, rò rỉ tài nguyên, nghẽn pool, timeout và lỗi concurrency.

Sau khi học, bạn cần:

- Phân biệt **client**, **session**, **socket/connection vật lý**, **pool** và một lệnh truy vấn.
- Biết tài nguyên nào tạo **một lần cho ứng dụng** và tài nguyên nào nên tạo **cho từng công việc**.
- Hiểu vì sao `CqlSession` của Cassandra khác `ClientSession` của MongoDB và `Session` của Neo4j.
- Cấu hình pool/timeout và xử lý shutdown phù hợp cho ứng dụng Java.
- Nhận diện các triệu chứng cạn pool, rò rỉ session, nhiều kết nối thừa và retry khuếch đại tải.

## 2. Bốn khái niệm cần phân biệt

### 2.1. Client / driver handle

**Client** là đối tượng cấp cao được thư viện cung cấp để ứng dụng làm việc với hệ lưu trữ. Tùy driver, nó có thể quản lý topology, phân giải địa chỉ, xác thực, TLS, bộ đệm, connection pool, thread I/O và cơ chế retry.

Ví dụ:

- MongoDB Sync Driver: `MongoClient`.
- Redis Lettuce: `RedisClient` (hoặc `RedisClusterClient` trong mô hình cluster).
- Cassandra Java Driver: `CqlSession` **đồng thời là đối tượng cấp cao quản lý kết nối**.
- Neo4j Java Driver: `Driver`.

Những đối tượng này thông thường **được tái sử dụng trong nhiều request và nhiều luồng** theo hợp đồng thread safety của driver. Tạo client mới trong mỗi lời gọi HTTP dễ làm phát sinh handshake, pool mới, thread mới và tài nguyên nền không cần thiết.

### 2.2. Session / ngữ cảnh thao tác

**Session** không phải thuật ngữ có một định nghĩa chung trên mọi kho:

- Trong MongoDB, `ClientSession` là **ngữ cảnh logic** để liên kết các thao tác với session server và tùy chọn transaction, causal consistency, v.v. Nó không đồng nghĩa với một socket đang được mở cho toàn bộ vòng đời session.
- Trong Neo4j, `Session` là **ngữ cảnh công việc nhẹ** tạo từ `Driver`, sử dụng một hoặc nhiều giao dịch và mượn kết nối khi cần. Nó thường sống trong phạm vi một yêu cầu hoặc một nhóm thao tác liên quan.
- Trong Cassandra, `CqlSession` là **đối tượng cấp ứng dụng dài hạn**, tích hợp quản lý topology và các pool kết nối tới node. Dù có chữ “Session”, nó **không** phải session ngắn hạn cần tạo cho mỗi request.
- Trong Redis/Lettuce, lệnh thông thường có thể chạy qua `StatefulRedisConnection`; Redis không có một Java session transaction chung tương đương `ClientSession` MongoDB. Nếu cần chuỗi lệnh trong một `MULTI/EXEC` hay thao tác blocking, phải quản lý quyền sử dụng connection phù hợp.

Không nhầm session với **session đăng nhập của người dùng**. Session đăng nhập là dữ liệu nghiệp vụ, chẳng hạn khóa Redis `session:abc` có TTL; nó không phải Java driver session.

### 2.3. Kết nối vật lý (physical connection)

Kết nối vật lý là kênh truyền thực tế tới một endpoint, thường qua **TCP socket**, có thể được bảo vệ bằng TLS. Nó mang các byte của giao thức mạng và tiêu tốn tài nguyên ở client, hệ điều hành, gateway/proxy và server. Tùy driver, một kết nối có thể chạy nhiều yêu cầu nối tiếp hoặc đồng thời theo cơ chế protocol và multiplexing.

Một chuỗi thao tác không nhất thiết luôn sử dụng một socket; driver có thể chọn node, lấy kết nối từ pool, giải phóng để tái sử dụng, hoặc mở lại sau sự cố. Ngược lại, một kết nối có thể phục vụ nhiều thao tác của nhiều lời gọi ứng dụng nếu protocol và driver cho phép.

### 2.4. Connection pool (bộ kết nối dùng chung)

**Connection pool** là cơ chế giữ và quản lý **một nhóm kết nối** để các thao tác có thể mượn/tái sử dụng thay vì liên tục kết nối mới. Nó kiểm soát số lượng kết nối, tạo mới, thời gian chờ, tuổi/độ rảnh của kết nối và cách ứng phó với lỗi.

Pool **không phải** một socket duy nhất, cũng không mặc nhiên là một pool chung cho toàn bộ cụm: nhiều driver có pool theo server/node/endpoint; một client có thể quản lý nhiều pool.

### 2.5. Mối quan hệ giữa các lớp

```mermaid
flowchart TD
    A["Nhiều HTTP requests / jobs"] --> B["Application services"]
    B --> C["Shared client / driver handle"]
    C --> S["Session / operation context\n(nếu driver cần)"]
    S --> P["Pool / connection manager"]
    P --> N1["TCP/TLS connection 1"]
    P --> N2["TCP/TLS connection 2"]
    P --> N3["TCP/TLS connection N"]
    N1 --> DB[("Database endpoint(s)")]
    N2 --> DB
    N3 --> DB
```

Sơ đồ là mô hình khái niệm, **không phải đồ thị đối tượng đúng nguyên xi của mọi driver**. Ví dụ Cassandra quản lý pool ngay trong `CqlSession`, còn Lettuce có thể dùng một `StatefulRedisConnection` được chia sẻ cho nhiều lệnh mà không cần pool mượn/trả cho từng request.

## 3. Bảng so sánh nhanh theo bốn hệ NoSQL

| Hệ / Java driver | Tài nguyên dùng chung dài hạn | Ngữ cảnh ngắn hạn | Kết nối và pool | Lưu ý đặc biệt |
| --- | --- | --- | --- | --- |
| **MongoDB Java Sync Driver** | `MongoClient` | `ClientSession` khi cần session/transaction; không bắt buộc cho mỗi đọc đơn giản | `MongoClient` quản lý pool tới server trong topology | Không tạo `MongoClient` theo request; không chia sẻ `ClientSession` giữa các luồng |
| **Redis Lettuce** | `RedisClient` / `RedisClusterClient` | Thông thường dùng lệnh trên `StatefulRedisConnection`; tạo connection riêng khi cần cô lập | Connection có thể multiplex nhiều lệnh; pool **tùy trường hợp**, không luôn cần | Tránh dùng chung connection cho lệnh blocking, `MULTI/EXEC` từ các luồng không phối hợp hoặc Pub/Sub không phù hợp |
| **Cassandra Java Driver 4.x** | `CqlSession` | `BoundStatement` và thao tác truy vấn; không tạo `CqlSession` theo request | `CqlSession` quản lý topology và các connection pool theo node | Tên `CqlSession` dễ khiến hiểu nhầm là session ngắn hạn |
| **Neo4j Java Driver** | `Driver` | `Session` và `Transaction`, tạo cho công việc cụ thể | `Driver` quản lý connection pool; `Session` mượn kết nối khi thực hiện công việc | `Session` không thiết kế để chia sẻ sử dụng đồng thời giữa các luồng |

**Quy tắc vòng đời tổng quát:** tạo **client/driver dùng chung** lúc khởi tạo ứng dụng; tạo và đóng **ngữ cảnh ngắn hạn** gần công việc cần nó; để driver quản lý kết nối vật lý và pool theo cấu hình.

## 4. MongoDB: `MongoClient` khác `ClientSession`

### 4.1. Vòng đời và đường đi của một truy vấn

`MongoClient` là entry point của Java Sync Driver. Một instance thường dùng chung trong ứng dụng, có thông tin topology, monitoring, connection pool và các cấu hình truy cập. Lấy `MongoDatabase` hoặc `MongoCollection` từ client **không có nghĩa** là mở socket mới mỗi lần.

Một truy vấn bình thường có thể viết:

```java
// Được tạo một lần ở lớp cấu hình ứng dụng.
MongoClient mongoClient = MongoClients.create(mongoUri);
MongoCollection<Document> products = mongoClient
        .getDatabase("shop")
        .getCollection("products");

// Các request dùng lại products/mongoClient:
Document product = products.find(
        Filters.eq("_id", productId)
).first();

// Khi ứng dụng dừng: mongoClient.close();
```

Trong ví dụ, `mongoUri` là cấu hình lấy từ môi trường/secret manager. `MongoClient` có thể được dùng đồng thời từ nhiều thread theo API của driver; `MongoCollection` là handle cho namespace, không đại diện cho một socket độc quyền.

### 4.2. `ClientSession` là gì?

Dùng `ClientSession` khi cần nhóm các thao tác trong một session logic, đặc biệt với transaction:

```java
try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        products.updateOne(
            session,
            Filters.eq("_id", productId),
            Updates.set("name", newName)
        );

        auditCollection.insertOne(
            session,
            new Document("productId", productId)
                .append("action", "RENAMED")
        );
        return null;
    });
}
```

Trong đoạn này, transaction áp dụng **trong hệ MongoDB** với topology đáp ứng yêu cầu hỗ trợ; nó không bao gồm Redis hoặc Neo4j. Phải giữ transaction đủ ngắn, không gọi API mạng ngoài transaction callback để tránh thực hiện tác dụng phụ nhiều lần nếu callback được retry. Luồng xác định “có commit hay chưa” khi mạng lỗi cũng cần được xử lý theo chính sách transaction/idempotency.

`ClientSession` là đối tượng **không được dùng đồng thời tùy tiện giữa nhiều thread**. Đóng session sau khi kết thúc. Nó không nhất thiết khóa một connection vật lý suốt thời gian còn mở khi không có thao tác; cơ chế pin connection trong transaction còn phụ thuộc topology và đường đi của driver.

### 4.3. Pool của `MongoClient`

MongoDB driver thường có connection pool **cho từng server** mà client tương tác. Điều này khác “một pool duy nhất cho toàn cluster”. Server selection, số kết nối mở, chờ pool và timeout là các phần riêng của cấu hình.

Ví dụ cấu hình minh họa (MongoDB Java Sync Driver):

```java
MongoClientSettings settings = MongoClientSettings.builder()
    .applyConnectionString(new ConnectionString(mongoUri))
    .applyToConnectionPoolSettings(pool -> pool
        .maxSize(40)
        .maxWaitTime(2, TimeUnit.SECONDS))
    .applyToSocketSettings(socket -> socket
        .connectTimeout(3, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS))
    .build();

MongoClient mongoClient = MongoClients.create(settings);
```

Các con số ở trên chỉ để minh họa, **không phải cấu hình chuẩn nên sao chép cho mọi môi trường**. Khi chọn pool size, hãy xét số replica ứng dụng, số endpoint mà client sẽ dùng, tải song song và giới hạn kết nối phía server. Cần phân biệt `maxWaitTime` chờ một kết nối rảnh với `connectTimeout` khi thiết lập socket và `readTimeout` khi chờ I/O. Driver còn có các timeout khác, chẳng hạn server selection; lỗi ở giai đoạn nào cần được quan sát riêng.

## 5. Redis/Lettuce: `RedisClient` và `StatefulRedisConnection`

### 5.1. Tại sao Redis không phải lúc nào cũng cần pool lớn?

Lettuce cung cấp `RedisClient` để quản lý tài nguyên chung và tạo các `StatefulRedisConnection`. Với các lệnh Redis thông thường, Lettuce cho phép **dùng chung một connection an toàn giữa nhiều thread theo hợp đồng API**, đồng thời xử lý nhiều lệnh đang chờ qua connection đó. Do đó, tạo một pool có hàng trăm connection **chỉ vì có hàng trăm request** có thể không đem lại lợi ích.

```java
// Khởi tạo một lần:
RedisClient redisClient = RedisClient.create(redisUri);
StatefulRedisConnection<String, String> connection =
        redisClient.connect();

RedisCommands<String, String> commands = connection.sync();

// Các request bình thường có thể dùng lại kết nối:
String cached = commands.get("product:" + productId);

// Khi dừng ứng dụng, đóng theo thứ tự:
connection.close();
redisClient.shutdown();
```

`RedisClient` không phải “một connection”. Nó quản lý tài nguyên để tạo và vận hành connection. `StatefulRedisConnection` đại diện cho kênh giao tiếp có trạng thái với Redis; nếu connection gặp sự cố, Lettuce có thể quản lý reconnect theo cấu hình.

### 5.2. Khi nào cần connection riêng hoặc pool?

Dùng connection tách biệt hoặc pool khi thao tác có thể ảnh hưởng đến trạng thái/phạm vi sử dụng connection:

- **Blocking commands** như `BLPOP` có thể giữ connection trong trạng thái chờ, ảnh hưởng các lệnh khác đi chung đường.
- **Transaction `MULTI/EXEC`** gắn chuỗi lệnh với trạng thái của connection; nhiều luồng đan xen lệnh trên cùng connection có thể phá ranh giới transaction.
- **Pub/Sub** có chế độ và connection chuyên biệt (Lettuce có API tương ứng), không nên xem như connection dùng cho GET/SET thông thường.
- **Tải hoặc đặc tính latency đặc biệt** có thể cần nhiều connection để cách ly nhóm công việc; quyết định này nên dựa trên đo đạc.

Ví dụ cấu trúc logic:

```text
RedisClient (shared)
├── normalCommandsConnection  -> GET/SET thông thường
├── pubSubConnection          -> SUBSCRIBE/PUBLISH workflow phù hợp
└── boundedPool               -> thao tác blocking/transaction cần cô lập
```

Nếu sử dụng Apache Commons Pool cho Lettuce, phải **mượn và trả connection về pool** đúng hợp đồng của pool; gọi `close()` trực tiếp trên một connection mượn rồi nghĩ rằng nó tự được trả về có thể sai tùy wrapper/cách tạo pool. Không tự động chọn pool trước khi hiểu cách driver multiplex lệnh.

### 5.3. Timeout và đồng thời

Phân biệt ba trường hợp: không kết nối được Redis, hết thời gian chờ lệnh, và bị nghẽn phía ứng dụng do quá nhiều lệnh gửi đồng thời. Một connection có thể xử lý nhiều yêu cầu không có nghĩa là throughput hay bộ nhớ hàng đợi vô hạn.

Cần đặt giới hạn số yêu cầu đang chờ, timeout phù hợp, cơ chế reconnect và **backpressure**. Khi Redis chỉ là cache, một số use case có thể bỏ qua lỗi cache để đọc từ nguồn dữ liệu gốc; khi Redis sở hữu session đăng nhập hay bộ đếm quan trọng, chính sách thất bại có thể nghiêm ngặt hơn.

## 6. Cassandra: `CqlSession` thực chất là client dài hạn

### 6.1. Khác biệt về tên gọi

Trong Cassandra Java Driver 4.x, `CqlSession` là đối tượng bao gồm cấu hình, metadata cluster, kết nối và thực thi CQL. Nó **gần với `MongoClient` hay Neo4j `Driver` hơn** là `ClientSession` của MongoDB.

Tạo `CqlSession` theo từng HTTP request khiến driver phải thiết lập tài nguyên cluster và connection không cần thiết. Một session dùng chung được thiết kế để thực thi nhiều truy vấn đồng thời.

```java
// Khởi tạo một lần khi ứng dụng chạy:
CqlSession cqlSession = CqlSession.builder()
        .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
        .withLocalDatacenter("datacenter1")
        .withKeyspace(CqlIdentifier.fromCql("shop"))
        .build();

// Từ nhiều request, dùng lại cqlSession:
PreparedStatement prepared = cqlSession.prepare(
        "SELECT product_id FROM views_by_device_day " +
        "WHERE device_id = ? AND event_day = ? LIMIT ?"
);

BoundStatement statement = prepared.bind(
        deviceId,
        LocalDate.parse("2026-11-29"),
        50
);

ResultSet result = cqlSession.execute(statement);

// Lúc tắt ứng dụng:
cqlSession.close();
```

Ví dụ giả định bảng `shop.views_by_device_day` đã tồn tại và contact point/datacenter hợp lệ. Trong hệ thực tế, cấu hình nên lấy từ cấu hình an toàn và metadata cluster; **prepared statement dùng lại** giữa các lần gọi thay vì prepare trong từng request nếu cùng câu CQL. `BoundStatement` nên được tạo cho từng tập tham số, tránh chia sẻ đối tượng có trạng thái không phù hợp.

### 6.2. Cassandra quản lý kết nối thế nào?

`CqlSession` theo dõi topology, chọn node điều phối và dùng pool connection đến các node theo cấu hình. Do đó, một `CqlSession` có thể quản lý nhiều socket; “session” trong tên **không có nghĩa là giữ đúng một kết nối mạng**.

Điều cần cấu hình/quan sát:

- Local datacenter và chính sách phân phối yêu cầu; tránh gửi ngẫu nhiên truy vấn xuyên vùng khi không có chủ đích.
- Số kết nối/in-flight requests cho mỗi node, giới hạn queue và pool behavior theo phiên bản driver.
- Request timeout, consistency level theo thao tác, retry policy và khả năng idempotent của câu CQL.
- Hot partition hoặc truy vấn quét không phù hợp: thêm connection **không sửa được** mô hình partition key sai.

**Chú ý về giao dịch:** một lời gọi `execute` không tương đương transaction ACID đa bảng trong RDBMS. Consistency level `LOCAL_QUORUM`, `ONE` hay `ALL` nói về số replica đáp ứng trong một thao tác, không phải cách tạo transaction xuyên MongoDB/Cassandra/Neo4j.

## 7. Neo4j: `Driver` dài hạn, `Session` ngắn hạn

### 7.1. Đường đi của một thao tác

Neo4j Java Driver có `Driver` dùng lại và `Session` tạo cho một nhóm công việc, đặc biệt để thực thi transaction function. Session nhẹ hơn Driver; tạo rồi đóng theo phạm vi công việc thường là mẫu phù hợp.

```java
// Tạo một lần:
Driver driver = GraphDatabase.driver(
        neo4jUri,
        AuthTokens.basic(username, password)
);

// Mỗi request/công việc:
try (Session session =
        driver.session(SessionConfig.forDatabase("neo4j"))) {
    List<String> relatedIds = session.executeRead(tx ->
        tx.run(
            "MATCH (p:Product {id: $id})-[:RELATED_TO]->(q:Product) " +
            "RETURN q.id AS relatedId LIMIT 20",
            Map.of("id", productId)
        ).list(record -> record.get("relatedId").asString())
    );

    relatedIds.forEach(System.out::println);
}

// Khi ứng dụng dừng:
driver.close();
```

Khi query chạy, driver tìm node phù hợp, mượn connection từ pool và thực hiện giao thức Bolt/TLS theo cấu hình. `Session` không tương đương một socket vật lý cố định cho mọi thao tác. **Không chia sẻ `Session` cho các luồng đồng thời**; dùng `Driver` chung, tạo session riêng.

### 7.2. Vì sao `executeRead`/`executeWrite` khác việc tự quản lý transaction?

Managed transaction function cho phép driver thực hiện cơ chế retry đối với một số lỗi phù hợp. Vì callback có thể chạy lại, nó nên chỉ chứa thao tác được kiểm soát trong transaction; không gửi email, trừ tiền qua API ngoài, hay phát sự kiện ngoài cơ sở dữ liệu trực tiếp trong callback.

Một cấu hình connection pool minh họa:

```java
Config neo4jConfig = Config.builder()
        .withMaxConnectionPoolSize(50)
        .withConnectionAcquisitionTimeout(3, TimeUnit.SECONDS)
        .build();

Driver driver = GraphDatabase.driver(
        neo4jUri,
        AuthTokens.basic(username, password),
        neo4jConfig
);
```

Giới hạn pool và thời gian chờ lấy connection phải đo theo độ đồng thời, truy vấn dài, giới hạn server và số ứng dụng. Với URI routing, driver có thể kết nối nhiều thành viên cluster theo thông tin routing, nên một pool size cấu hình **không đơn giản bằng tổng số connection của cả hệ**.

## 8. So sánh vòng đời bằng hai cách viết Java

### 8.1. Cách dễ gây quá tải: khởi tạo tài nguyên lớn trong request

```java
// ANTI-PATTERN: minh họa, không dùng trong ứng dụng thực tế
public Product loadProduct(String productId) {
    try (MongoClient client = MongoClients.create(mongoUri)) {
        return mapProduct(
            client.getDatabase("shop")
                  .getCollection("products")
                  .find(Filters.eq("_id", productId))
                  .first()
        );
    }
}
```

Nếu 500 request đồng thời đều tạo `MongoClient` mới, ứng dụng có thể tạo hàng trăm topology monitor, các pool và kết nối mở mới. Điều này tăng độ trễ kết nối, nguy cơ cạn tài nguyên và khó kiểm soát giới hạn tại database.

### 8.2. Hướng phù hợp: dependency injection, một chủ sở hữu vòng đời

```java
public final class MongoProductRepository {
    private final MongoCollection<Document> products;

    public MongoProductRepository(MongoClient mongoClient) {
        this.products = mongoClient
                .getDatabase("shop")
                .getCollection("products");
    }

    public Optional<Document> findById(String id) {
        return Optional.ofNullable(
            products.find(Filters.eq("_id", id)).first()
        );
    }
}

// Tầng application bootstrap tạo MongoClient một lần,
// inject cho các repository và đóng khi ứng dụng shutdown.
```

Có thể dùng IoC container như Spring để tạo singleton bean có cơ chế destroy/close, hoặc quản lý vòng đời bằng mã bootstrap thuần Java. Mục tiêu là **một nơi sở hữu việc đóng tài nguyên**, tránh adapter nào cũng gọi `close()` lên client dùng chung.

### 8.3. Resource ownership trong cùng ứng dụng

| Tài nguyên | Thông thường ai sở hữu? | Thường đóng khi nào? |
| --- | --- | --- |
| Mongo `MongoClient` | Application bootstrap / DI container | Shutdown ứng dụng |
| Mongo `ClientSession` | Use case hoặc adapter thực hiện transaction | Khi công việc/transaction hoàn tất |
| Lettuce `RedisClient` | Application bootstrap | Shutdown ứng dụng |
| Lettuce `StatefulRedisConnection` dùng chung | Redis adapter / infrastructure | Shutdown hoặc tái cấu hình |
| Redis connection mượn từ pool | Phạm vi lệnh cần cô lập | Trả về pool khi hoàn tất |
| Cassandra `CqlSession` | Application bootstrap | Shutdown ứng dụng |
| Neo4j `Driver` | Application bootstrap | Shutdown ứng dụng |
| Neo4j `Session`/transaction | Repository/use case | Sau transaction/công việc |
| Cursor, stream, result resource cần đóng | Nơi mở tài nguyên | Ngay sau sử dụng, theo API driver |

Không dùng một quy tắc `try-with-resources` cho tất cả đối tượng “Session”: đặt `CqlSession` trong try-with-resources của *mỗi request* sẽ khiến việc dùng chung bị phá vỡ, trong khi `ClientSession` MongoDB hay `Session` Neo4j cần đóng sau công việc.

## 9. Pool không làm truy vấn nhanh vô hạn

### 9.1. Khi không có connection rảnh

Một request có thể phải chờ vì pool đạt giới hạn, chưa mở đủ kết nối, server bận hoặc query dài giữ tài nguyên. Tăng max pool size đôi khi giúp giảm thời gian chờ, nhưng cũng có thể làm database nhận nhiều truy vấn đồng thời hơn khả năng xử lý.

Các pha thường gặp của một thao tác:

```mermaid
flowchart LR
    A["Request"] --> B["Acquire / select connection"]
    B --> C["Send command"]
    C --> D["Server executes"]
    D --> E["Read response"]
    E --> F["Release / reuse connection"]
```

Không phải driver nào cũng có bước mượn và trả kết nối cho **từng lệnh** giống nhau. Với Lettuce shared connection, nhiều command có thể đang đi qua cùng channel; với MongoDB và Neo4j, pool đóng vai trò nổi bật ở bước acquire.

### 9.2. Các loại timeout khác nhau

| Timeout / giới hạn | Ý nghĩa | Triệu chứng thường gặp |
| --- | --- | --- |
| **Connect timeout** | Chờ thiết lập socket tới endpoint | Không thể kết nối, lỗi mạng/firewall |
| **Connection acquisition / pool wait timeout** | Chờ có connection phù hợp từ pool | Pool đầy, connection leak, query giữ connection lâu |
| **Server selection / routing timeout** | Chờ tìm node đủ điều kiện nhận lệnh | Topology không sẵn sàng, primary mất, định tuyến sai |
| **Command/read/request timeout** | Giới hạn thời gian thao tác hoặc I/O theo driver | Server chậm, truy vấn tốn kém, lỗi mạng |
| **Application deadline** | Ngân sách tổng cho request nhiều bước | Các dependency tiêu tốn hết ngân sách end-to-end |
| **Idle/lifetime policy** | Chính sách nghỉ hoặc tuổi tối đa kết nối | Quá nhiều socket tồn tại, connection hết hạn bất ngờ |

Tên và phạm vi timeout khác nhau theo driver và phiên bản. Một timeout không nhất thiết bao trùm toàn bộ vòng đời của một use case. Ví dụ tăng thời gian chờ pool không giải quyết được lỗi chọn node hay một query CQL thiếu partition key.

### 9.3. Ước lượng quy mô kết nối

Giả sử một ứng dụng có **12 replica**, mỗi replica được cấu hình tối đa **40 kết nối đến một endpoint**. Nếu tất cả đạt trần đồng thời tại cùng endpoint, số connection từ ứng dụng đến endpoint đó có thể xấp xỉ:

```text
12 application replicas × 40 connections/replica
= 480 connections đến endpoint
```

Nếu driver duy trì nhiều pool theo nhiều node, tổng socket của ứng dụng có thể cao hơn. Công thức này chỉ minh họa trần cấu hình tại một endpoint, **không** khẳng định driver sẽ mở đủ 480 socket hay mọi endpoint đều có pool bằng nhau. Cần cộng thêm kết nối từ dịch vụ khác, công cụ giám sát, job nền và quản trị, đồng thời xem giới hạn của server, proxy và hệ điều hành.

Tăng pool từ 40 lên 100 trên 12 replica làm trần tại endpoint tăng từ 480 lên 1.200. Nếu backend vốn đã nghẽn CPU/disk hoặc chờ khóa, mở thêm connection có thể làm độ trễ tệ hơn. Việc chọn pool nên bắt đầu từ đo throughput, số thao tác đồng thời, thời gian giữ kết nối và giới hạn hạ tầng.

## 10. Những lỗi thiết kế phổ biến

### 10.1. Tạo client theo từng request

**Biểu hiện:** số kết nối và thread tăng khi tải cao, latency có nhiều đỉnh, server nhận handshake liên tục.

**Cách sửa:** ứng dụng khởi tạo client một lần theo cấu hình/tenant phù hợp, inject cho adapter và đóng khi shutdown. Nếu ứng dụng nhiều tenant với thông tin xác thực khác nhau, cần thiết kế lifecycle và giới hạn số client chủ động; không mặc định tạo một client cho mỗi request.

### 10.2. Giữ session/transaction quá lâu

**Biểu hiện:** pool đợi lâu, transaction timeout, request treo hoặc memory tăng.

**Cách sửa:** tạo MongoDB `ClientSession`/Neo4j `Session` gần phạm vi thao tác, giữ transaction ngắn, tiêu thụ kết quả cần thiết và đóng tài nguyên trong `finally` hoặc `try-with-resources`. Tránh giữ transaction mở trong lúc gọi hệ thống ngoài.

### 10.3. Nhầm `CqlSession` là session ngắn hạn

**Biểu hiện:** tạo `CqlSession.builder().build()` trong mỗi phương thức repository, socket đến các node Cassandra tăng, ứng dụng tốn nhiều thời gian khởi tạo.

**Cách sửa:** tạo một `CqlSession` dùng chung và đóng khi tắt ứng dụng; chuẩn bị câu CQL đã dùng lặp lại, giới hạn độ đồng thời.

### 10.4. Chia sẻ ngữ cảnh transaction giữa các luồng

**Biểu hiện:** lệnh thuộc giao dịch khác nhau đan xen, trạng thái transaction sai hoặc driver báo lỗi dùng đồng thời.

**Cách sửa:** session/transaction ngắn hạn thuộc về một đơn vị công việc rõ ràng. Với Lettuce, dành connection riêng cho transaction hay blocking operation cần isolation; với Neo4j/MongoDB, không chia sẻ session ngắn hạn giữa các thread.

### 10.5. Retry nhiều tầng khuếch đại tải

**Biểu hiện:** driver retry, adapter retry, service retry, API gateway cũng retry làm số yêu cầu lên database tăng vọt.

**Cách sửa:** xác định tầng sở hữu retry, giới hạn số lần/backoff/jitter, dự trù tổng deadline. Với ghi, phân biệt lỗi chắc chắn chưa thực thi và lỗi có thể đã commit; dùng idempotency key/điều kiện version cho thao tác cần an toàn.

### 10.6. Tăng pool che vấn đề truy vấn

**Biểu hiện:** query Neo4j duyệt hàng triệu cạnh, MongoDB thiếu index hoặc Cassandra có hot partition; cứ tăng connection nhưng p99 vẫn tăng.

**Cách sửa:** quan sát execution plan, index, partition key, độ rộng kết quả và concurrency; xác định nút thắt ở DB trước khi thay pool.

## 11. Quan sát hệ thống: kiểm tra điều gì để biết cấu hình tốt?

Cần theo dõi cả **ứng dụng Java** lẫn **database/server**:

| Nhóm | Chỉ số hoặc tín hiệu | Ý nghĩa |
| --- | --- | --- |
| Client startup | Lỗi URI, DNS, TLS, authentication, cluster discovery | Ứng dụng có thực sự sẵn sàng kết nối không? |
| Connection lifecycle | Kết nối hiện hữu, tạo mới, đóng, lỗi kết nối | Có churn/rò rỉ hoặc network bất ổn không? |
| Pool | Số connection đang dùng/rảnh/đợi, thời gian chờ acquire | Pool có chạm giới hạn và làm request đợi không? |
| Operation | P50/P95/P99 latency theo lệnh, timeout, tỉ lệ lỗi | Truy vấn nào tạo độ trễ? |
| Retry | Số lần retry, loại lỗi được retry, tổng thời gian retry | Tải có bị nhân lên khi hệ thống sự cố không? |
| Server | CPU, memory, I/O, active queries, locks hoặc saturation | Nghẽn ở client hay server? |
| NoSQL đặc thù | Mongo slow queries; Redis command latency; Cassandra hot partition; Neo4j graph traversal cost | Chẩn đoán đúng mô hình truy cập |

Không phải driver nào cũng cung cấp cùng tên metric hoặc cấu hình instrument giống nhau. Có thể dùng listener/metrics của driver và hệ quan sát như Micrometer/OpenTelemetry nếu phù hợp. Tránh đưa `userId` hoặc `productId` làm tag metric vì cardinality tăng không giới hạn.

### 11.1. Tình huống chẩn đoán

Ứng dụng có 8 replica. P99 đọc sản phẩm từ MongoDB tăng từ 80 ms lên 2 giây sau khi triển khai tính năng báo cáo.

Quy trình phân tích có thể là:

1. Kiểm tra lỗi **server selection**, **pool wait** và **command timeout** riêng.
2. Đối chiếu số kết nối đang dùng và thời gian acquire với truy vấn chậm ở server.
3. Xem báo cáo có giữ cursor/transaction lâu hoặc quét thiếu index không.
4. Nếu database CPU/I/O đã bão hòa, tối ưu truy vấn hoặc chuyển tải phù hợp trước khi tăng pool.
5. Nếu pool đạt trần nhưng database còn dư năng lực, cân nhắc tăng dần giới hạn và đo lại p95/p99, mức kết nối ở mọi replica.

Không thể suy ra “cứ timeout là cần tăng pool”; mỗi thời điểm lỗi có nguyên nhân khác nhau.

## 12. Bảo mật và khả năng sẵn sàng

Vòng đời kết nối còn là bề mặt bảo mật và vận hành:

- **Credentials:** lấy từ secret manager hoặc biến môi trường được kiểm soát; không hard-code hoặc ghi đầy đủ URI chứa mật khẩu vào log.
- **TLS:** bật xác minh chứng chỉ/hostname theo môi trường; đừng tắt kiểm tra chứng chỉ để “chữa” lỗi kết nối.
- **Least privilege:** mỗi adapter/service dùng quyền nhỏ nhất cần thiết. Các kho Redis, MongoDB, Cassandra, Neo4j có mô hình quyền khác nhau.
- **Rotation:** lên kế hoạch thay credential và chứng chỉ; xác định client/pool có cần tái tạo hoặc reconnect để nhận thông tin mới không.
- **Startup readiness:** client có thể được tạo trước khi network connection thực sự thành công hoặc trước khi chọn được node. Nếu ứng dụng cần sẵn sàng truy vấn mới được nhận traffic, hãy có health check có giới hạn chi phí và timeout.
- **Shutdown có trật tự:** dừng nhận request/job mới, cho phép tác vụ đang chạy hoàn tất trong deadline, đóng session/connection thuộc adapter rồi đóng client/driver. Consumer cần checkpoint/ACK đúng thời điểm để không mất hoặc xử lý trùng không kiểm soát.
- **Suy giảm có chủ đích:** Redis cache tạm lỗi có thể fallback MongoDB tùy use case; Cassandra lưu sự kiện hoặc Neo4j graph tạm lỗi cần quyết định queue, retry, thông báo hoặc giảm chức năng theo hợp đồng ứng dụng.

Một startup health check thành công không đảm bảo kết nối sẽ luôn khỏe; mạng, topology và tài nguyên có thể thay đổi trong lúc ứng dụng đang chạy.

## 13. Ví dụ thiết kế hoàn chỉnh cho dịch vụ Java

Một dịch vụ sản phẩm vừa dùng MongoDB làm nguồn chính, Redis làm cache, Cassandra để ghi sự kiện xem và Neo4j để đọc gợi ý. Cấu trúc vòng đời đề xuất:

```mermaid
flowchart TB
    Boot["Application Bootstrap / DI container"]
    Boot --> MongoClient["MongoClient singleton"]
    Boot --> Lettuce["RedisClient + shared connection(s)"]
    Boot --> Cql["CqlSession singleton"]
    Boot --> Driver["Neo4j Driver singleton"]

    API["HTTP requests / background jobs"] --> App["Application services"]

    App --> MP["Mongo Product Adapter"]
    App --> RP["Redis Cache Adapter"]
    App --> CP["Cassandra Event Adapter"]
    App --> NP["Neo4j Recommendation Adapter"]

    MP --> MongoClient
    RP --> Lettuce
    CP --> Cql
    NP --> Driver

    MongoClient --> M[("MongoDB pools")]
    Lettuce --> R[("Redis channels")]
    Cql --> C[("Cassandra node pools")]
    Driver --> N[("Neo4j pool")]
```

### 13.1. Quản lý vòng đời bằng bootstrap Java

Đoạn mã sau minh họa thứ tự tạo và đóng tài nguyên. URI, mật khẩu và các setting cụ thể phải được cung cấp từ cấu hình an toàn; các class repository và service là phần ứng dụng tự xây dựng.

```java
public final class DataClients implements AutoCloseable {
    private final MongoClient mongo;
    private final RedisClient redis;
    private final StatefulRedisConnection<String, String> redisConnection;
    private final CqlSession cassandra;
    private final Driver neo4j;

    public DataClients(
        MongoClient mongo,
        RedisClient redis,
        StatefulRedisConnection<String, String> redisConnection,
        CqlSession cassandra,
        Driver neo4j
    ) {
        this.mongo = mongo;
        this.redis = redis;
        this.redisConnection = redisConnection;
        this.cassandra = cassandra;
        this.neo4j = neo4j;
    }

    public MongoClient mongo() { return mongo; }
    public RedisCommands<String, String> redisCommands() {
        return redisConnection.sync();
    }
    public CqlSession cassandra() { return cassandra; }
    public Driver neo4j() { return neo4j; }

    @Override
    public void close() {
        // Ví dụ đơn giản: ứng dụng cần quản lý lỗi close từng tài nguyên.
        neo4j.close();
        cassandra.close();
        redisConnection.close();
        redis.shutdown();
        mongo.close();
    }
}
```

Đoạn này chủ yếu minh họa **quyền sở hữu tài nguyên**; implementation production cần xử lý nếu việc khởi tạo thất bại giữa chừng và nếu một lần `close()` ném exception thì các tài nguyên còn lại vẫn được đóng. Ví dụ nếu dùng Spring/Quarkus, có thể giao lifecycle cho container thay vì tạo một holder riêng.

Một controller chỉ gọi application service; repository/adapter nhận các handle đã khởi tạo qua constructor. Không cho controller gọi `CqlSession.builder()` hay `MongoClients.create()` trong mỗi request.

### 13.2. Dùng session ngắn hạn đúng vị trí

Dù client/driver được dùng chung, phiên làm việc Neo4j và MongoDB có thể được tạo trong adapter khi thực hiện use case:

```java
// Trong adapter Neo4j:
public List<String> related(String productId) {
    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run(
                "MATCH (p:Product {id: $id})-[:RELATED_TO]->(r:Product) " +
                "RETURN r.id AS id LIMIT 20",
                Map.of("id", productId)
            ).list(record -> record.get("id").asString())
        );
    }
}

// Trong adapter MongoDB khi cần transaction:
public void updateWithAudit(String id, String value) {
    try (ClientSession session = mongo.startSession()) {
        session.withTransaction(() -> {
            products.updateOne(session,
                Filters.eq("_id", id),
                Updates.set("name", value));
            audits.insertOne(session,
                new Document("productId", id));
            return null;
        });
    }
}
```

Mã trên là hai phương thức độc lập của hai adapter, không có nghĩa cả hai cùng chạy trong một transaction. Để đồng bộ thay đổi MongoDB sang Neo4j, cần cơ chế riêng (ví dụ outbox + consumer) và quy tắc eventual consistency, idempotency, replay.

## 14. Bài tập thực hành và tự kiểm tra

### Bài tập 1: Nhận diện đối tượng

Cho các khai báo sau:

```java
MongoClient mongo = MongoClients.create(mongoUri);
ClientSession mongoSession = mongo.startSession();
RedisClient redis = RedisClient.create(redisUri);
StatefulRedisConnection<String, String> redisConn = redis.connect();
CqlSession cassandra = CqlSession.builder().build();
Driver neo4j = GraphDatabase.driver(neo4jUri, auth);
Session neo4jSession = neo4j.session();
```

Hãy phân loại từng biến thành **tài nguyên dùng chung dài hạn**, **ngữ cảnh ngắn hạn**, **connection có trạng thái**, hoặc **đối tượng tự quản lý pool**. Chỉ ra đối tượng nào được thiết kế cho truy cập đồng thời và đối tượng nào cần tránh chia sẻ giữa thread.

**Đáp án gợi ý:**

- Dài hạn: `mongo`, `redis`, `cassandra` và `neo4j`.
- Ngắn hạn: `mongoSession` và `neo4jSession`.
- `redisConn` là connection có trạng thái; có thể dùng chung cho lệnh thông thường theo hợp đồng Lettuce nhưng cần tách khi dùng blocking/transaction đặc biệt.
- `mongo`, `cassandra`, `neo4j` quản lý connection pool/topology theo driver; `redis` quản lý tài nguyên client, còn cách dùng nhiều connection/pool tùy tải và loại thao tác.

### Bài tập 2: Phân tích một sự cố

Hệ Java nhận 400 request đồng thời; mỗi request làm:

```java
try (CqlSession session = CqlSession.builder().build()) {
    return session.execute(statement);
}
```

Sau khi traffic tăng, database xuất hiện nhiều connection mới, độ trễ request tăng mạnh.

**Hãy giải thích lỗi thiết kế và cách sửa.** Hướng giải: `CqlSession` là client dài hạn; tạo theo request gây chi phí khởi tạo topology/pool và socket. Tạo một `CqlSession` trong bootstrap, dùng lại giữa request, chuẩn bị statement một lần và giới hạn số truy vấn đang chờ. Tiếp tục kiểm tra partition key, consistency level và tải server vì việc dùng chung session không tự chữa mọi vấn đề hiệu năng.

### Bài tập 3: Chọn chính sách pool

Có 10 replica Java và mỗi replica được phép mở tối đa 60 connection đến một MongoDB endpoint. Hãy ước lượng trần số connection từ nhóm replica đến endpoint đó; giải thích vì sao đây chưa phải tổng socket của toàn hệ và chưa chứng minh rằng pool size là hợp lý.

**Đáp án:** `10 × 60 = 600` connection theo trần lý thuyết *tại endpoint đang xét*. Còn các endpoint khác, monitoring, traffic của ứng dụng khác, cấu hình min/max pool và cách driver lựa chọn server. Phải đo thời gian acquire, p95/p99 latency, tải database và trạng thái pool trước khi quyết định số 60.

### Bài tập 4: Thiết kế lifecycle

Viết pseudocode hoặc Java để:

1. Khởi tạo một MongoClient và một Neo4j Driver duy nhất trong ứng dụng.
2. Inject cho repository; MongoDB read không cần `ClientSession` nếu không có yêu cầu session đặc biệt.
3. Với use case Neo4j, mở `Session` trong `try-with-resources` theo request.
4. Khi shutdown, dừng nhận tác vụ mới rồi đóng các client/driver dùng chung.
5. Mô tả xử lý khi Neo4j pool hết connection và khi MongoDB transaction đã commit nhưng client nhận timeout.

Câu cuối cần phân biệt **pool acquisition timeout** với **kết quả ghi chưa rõ**: trường hợp đầu phải giảm tải/điều chỉnh pool hoặc tối ưu query; trường hợp sau cần kiểm tra idempotency/phiên bản nghiệp vụ trước khi lặp.

## 15. Ghi nhớ

- **Client/driver dài hạn** là điểm bắt đầu và quản lý tài nguyên kết nối. Dùng lại `MongoClient`, `RedisClient`, `CqlSession`, `Neo4j Driver` theo vòng đời ứng dụng.
- **Session không có nghĩa thống nhất:** Mongo `ClientSession` và Neo4j `Session` thường ngắn hạn; Cassandra `CqlSession` là client dài hạn; Redis/Lettuce thường thao tác qua `StatefulRedisConnection`.
- **Kết nối vật lý** là socket TCP/TLS, tốn tài nguyên và có thể được tái sử dụng. **Connection pool** quản lý một nhóm connection, thường theo endpoint/node; đừng coi một client hay session luôn tương ứng một socket.
- **Lettuce không mặc định cần pool lớn cho GET/SET thường:** shared connection có thể multiplex; dùng kết nối cô lập cho blocking, transaction hoặc tình huống trạng thái riêng.
- **Timeout có nhiều giai đoạn:** connect, server selection, pool wait, command/read và deadline ứng dụng. Chẩn đoán đúng thời điểm lỗi trước khi tăng pool hoặc tăng timeout.
- **Tài nguyên lớn thuộc bootstrap; tài nguyên ngắn hạn thuộc phạm vi công việc.** Đóng đúng nơi tạo/chịu trách nhiệm, tránh transaction dài và không chia sẻ session không an toàn giữa các thread.
- **Đo trước khi tối ưu:** p95/p99 latency, pool wait, connection churn, retry, tải server và truy vấn/index/partition giúp xác định nguyên nhân hiệu năng.
