# Khởi tạo Driver, tạo Session và quản lý tài nguyên đúng phạm vi

## 1. Một ứng dụng Java có thể dùng Neo4j đúng truy vấn nhưng sai vòng đời

Một API Java đọc các quan hệ khách hàng–sản phẩm bằng Cypher:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PURCHASED]->(p:Product)
RETURN p.id AS productId, p.name AS productName
ORDER BY productName
LIMIT $limit;
~~~

Query này có thể chạy đúng khi thử bằng Neo4j Browser, nhưng bản triển khai Java vẫn gặp lỗi nếu:

- Mỗi HTTP request lại tạo `Driver` mới, rồi bỏ quên việc đóng connection pool.
- Service giữ một `Session` trong field singleton và để nhiều thread gọi đồng thời.
- Trả đối tượng `Result` ra khỏi method rồi đóng session trước khi caller đọc các record.
- Không đóng transaction khi exception xảy ra, khiến tài nguyên/công việc tồn đọng.
- Dùng transaction function có cơ chế retry mà lại gửi email hoặc tăng bộ đếm ngoài Neo4j bên trong callback.
- Luôn truy cập qua một URI hoặc database không phù hợp topology, tạo read/write routing sai.
- Dồn hàng triệu kết quả vào `List` và làm đầy heap dù mỗi Cypher statement không sai.

Bài thuộc chương **Java và Neo4j** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module hướng dẫn cách ứng dụng Java truy cập các mô hình NoSQL document, key–value, wide-column và graph, sử dụng MongoDB, Redis, Cassandra, Neo4j và cân nhắc chọn driver, thiết kế đọc/ghi, index, nhất quán, giao dịch, mở rộng và xử lý lỗi. Nội dung trực tiếp ở đây là **khởi tạo Java Neo4j Driver, sử dụng Session và đóng đúng các tài nguyên liên quan**.

Sau khi học, bạn có thể:

1. Phân biệt vòng đời **`Driver` / connection pool / `Session` / `Transaction` / `Result`**.
2. Tạo một `Driver` dùng chung, xác thực và kiểm tra connectivity theo cấu hình triển khai.
3. Tạo `Session` ngắn hạn với database, access mode và causal bookmarks khi cần.
4. Viết `executeRead`, `executeWrite`, auto-commit và explicit transaction đúng ranh giới.
5. Chuyển record sang DTO trong lúc tài nguyên còn mở, tránh trả lazy result ra bên ngoài.
6. Thiết kế callback chịu được retry, dùng parameters và unique constraints để bảo vệ tính đúng.
7. Đặt timeout, quản lý pool, theo dõi lỗi, shutdown và kiểm thử tải/cạnh tranh.

> **Quy tắc nhớ nhanh:** Một `Driver` dùng chung cho ứng dụng; một `Session` mới cho mỗi đơn vị công việc ngắn; transaction nằm trong phạm vi session; `Result` phải được đọc/tiêu thụ trong khi transaction hoặc session tương ứng còn hợp lệ.

## 2. Bản đồ tài nguyên trong Java Neo4j Driver

### 2.1. Mối quan hệ giữa các đối tượng

~~~mermaid
flowchart TD
    APP["Java application lifecycle"]
    D["Driver — thread-safe, tái sử dụng"]
    P["Connection pool / routing metadata\nđược Driver quản lý"]
    REQ1["HTTP request A"]
    REQ2["HTTP request B"]
    S1["Session A — ngắn hạn"]
    S2["Session B — ngắn hạn"]
    T1["Transaction A"]
    T2["Transaction B"]
    R1["Result / Record"]
    R2["Result / Record"]
    DTO["Immutable DTO / response"]
    APP --> D --> P
    REQ1 --> S1
    REQ2 --> S2
    D -.-> S1
    D -.-> S2
    S1 --> T1 --> R1 --> DTO
    S2 --> T2 --> R2 --> DTO
~~~

| Đối tượng | Phạm vi nên dùng | Thread safety / trách nhiệm | Đóng khi nào? |
|---|---|---|---|
| `Driver` | Singleton theo ứng dụng/Neo4j cluster identity | Được thiết kế để dùng chung qua các thread; quản lý pool, routing, authentication | Khi ứng dụng shutdown hoặc thay cấu hình driver |
| Pool kết nối | Nội bộ `Driver` | Driver quản lý, không phải nơi app giữ từng socket | Đi cùng lifecycle driver |
| `Session` | Một request, một use case hoặc một đơn vị công việc ngắn | **Không** được chia sẻ giữa nhiều thread; giữ cấu hình database/access/bookmark | `try-with-resources` ngay trong method/service |
| Managed transaction | Trong `session.executeRead/executeWrite` | Driver quản lý commit/rollback/retry theo hợp đồng | Driver kết thúc khi callback hoàn tất hoặc gặp lỗi |
| Explicit `Transaction` | Trong một session và một nhánh xử lý có ranh giới rõ | Caller kiểm soát commit/rollback; tránh đưa qua thread khác | `try-with-resources` và commit/rollback chủ động |
| `Result` / `Record` | Trong phạm vi còn hiệu lực của query/transaction | Kết quả có thể được tải **theo nhu cầu**; có thể giữ tài nguyên stream/cursor | Tiêu thụ hoặc map trước khi đóng phạm vi tương ứng |
| DTO Java bất biến | Có thể trả sau khi session đã đóng | Chỉ gồm giá trị ứng dụng cần, không giữ handles lazy | Theo vòng đời request/consumer |

Một `Session` **không tương đương một TCP connection riêng cố định** trong suốt vòng đời và không nhất thiết tạo kết nối mạng tại thời điểm gọi `driver.session()`. Driver/pool có thể cấp phát hoặc mượn kết nối khi thực thi query; cách thực hiện cụ thể phụ thuộc API, routing và phiên bản.

### 2.2. Quan hệ vòng đời: nested scopes

~~~text
Application startup:
    create Driver
    verifyConnectivity()

For each HTTP request or bounded unit of work:
    try (Session session = driver.session(config)):
        session.executeRead(tx -> ... consume/map Result ...)
        or session.executeWrite(tx -> ... consume/map Result ...)
        return immutable DTO

Application shutdown:
    driver.close()
~~~

Điểm quyết định là *nguồn lực nào được chia sẻ* và *nguồn lực nào phải đóng nhanh*. Driver nên sống lâu để tận dụng connection pool; Session mới tạo thì rẻ về mặt abstraction nhưng cần đóng; Result không nên bị “rò” ra ngoài phạm vi.

## 3. Chọn URI, xác thực, database và cấu hình kết nối

### 3.1. URI routing và kết nối trực tiếp

Một số dạng URI thường gặp:

| URI dạng ví dụ | Ý nghĩa khái quát | Khi nào cân nhắc |
|---|---|---|
| `neo4j://host:7687` | Neo4j routing scheme | Cluster/topology có routing phù hợp, driver cần biết read/write servers |
| `neo4j+s://host:7687` | Routing với TLS và xác minh chứng chỉ theo chính sách hệ thống | Môi trường dùng chứng chỉ tin cậy, triển khai được cấu hình phù hợp |
| `bolt://host:7687` | Kết nối trực tiếp qua Bolt tới một endpoint | Neo4j đơn node hoặc hạ tầng trực tiếp có chủ đích |
| `bolt+s://host:7687` | Direct Bolt với TLS và xác minh chứng chỉ theo chính sách hệ thống | Endpoint trực tiếp cần mã hóa/xác thực |

Các URI chỉ là minh họa. Không lựa chọn URI dựa vào việc một cấu hình “có vẻ chạy” mà bỏ qua cluster routing, failover, load balancer, TLS, server version và chính sách triển khai thực.

**Lưu ý bảo mật:** Không đưa username/password trực tiếp vào source, query Cypher hoặc log. Sử dụng secret manager/environment/config được bảo vệ; triển khai production nên dùng TLS với validation chứng chỉ phù hợp. Không vô hiệu hóa xác thực chứng chỉ chỉ để vượt lỗi cấu hình.

### 3.2. Driver không biết query nên vào database nào nếu không được cấu hình rõ

Neo4j có khái niệm database trong DBMS. Nhiều môi trường có default database, nhưng không nên ngầm dựa vào database mặc định nếu business data phải được truy cập ở một database xác định.

~~~java
import org.neo4j.driver.SessionConfig;

SessionConfig sessionConfig = SessionConfig.builder()
        .withDatabase("commerce")
        .build();
~~~

`"commerce"` chỉ là tên database ví dụ; database phải tồn tại và tài khoản có quyền truy cập. Neo4j edition/triển khai khác nhau có giới hạn và chính sách quản lý database khác nhau. Trong môi trường chỉ có `neo4j`, thay bằng tên database đúng, không tự tạo thêm.

### 3.3. Parameterization không phải chọn tên label/database tùy ý từ client

Trong Cypher:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
RETURN c.name AS name;
~~~

`$tenantId` và `$customerId` là **tham số giá trị**, giúp tách dữ liệu khỏi cú pháp và thuận tiện tái sử dụng query plan. Tuy nhiên các cấu trúc như label, relationship type, property key hoặc database lựa chọn bằng cấu hình ứng dụng cần được kiểm soát qua allowlist/logic server; không nhận nguyên query Cypher hoặc biểu thức tùy ý từ HTTP request để ghép chuỗi.

## 4. Khởi tạo Driver đúng một lần và đóng có kiểm soát

### 4.1. Ví dụ Java 17 dùng Neo4j Java Driver

Đoạn dưới dùng API `org.neo4j.driver.*` phổ biến ở Neo4j Java Driver 5.x/6.x. Hãy khớp chính xác phiên bản dependency với môi trường dự án; các tùy chọn và mặc định có thể thay đổi theo phiên bản.

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

import java.util.Objects;
import java.util.concurrent.TimeUnit;

public final class Neo4jDriverProvider implements AutoCloseable {
    private final Driver driver;

    public Neo4jDriverProvider(
            String uri,
            String username,
            String password
    ) {
        Objects.requireNonNull(uri);
        Objects.requireNonNull(username);
        Objects.requireNonNull(password);

        Config config = Config.builder()
                .withMaxConnectionPoolSize(50)
                .withConnectionAcquisitionTimeout(
                        10, TimeUnit.SECONDS)
                .withConnectionTimeout(
                        5, TimeUnit.SECONDS)
                .withMaxTransactionRetryTime(
                        15, TimeUnit.SECONDS)
                .build();

        Driver created = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password), config);

        try {
            created.verifyConnectivity();
        } catch (RuntimeException ex) {
            created.close();
            throw ex;
        }
        this.driver = created;
    }

    public Driver driver() {
        return driver;
    }

    @Override
    public void close() {
        driver.close();
    }
}
~~~

**Giải thích:**

- `GraphDatabase.driver(...)` tạo một driver quản lý kết nối; không gọi lại cho mỗi query.
- `verifyConnectivity()` giúp **phát hiện sớm** cấu hình kết nối/xác thực không phù hợp, nhưng **không đảm bảo database luôn sẵn sàng trong tương lai**. Một instance có thể thành công lúc startup rồi mất network sau đó.
- Pool tối đa 50 kết nối và acquisition timeout 10 giây là **tham số minh họa**. Đặt theo concurrency, số request tối đa, DB workload và benchmark; không áp dụng cố định cho mọi service.
- `withConnectionTimeout` liên quan thiết lập kết nối; **không đồng nghĩa** deadline toàn bộ transaction hoặc HTTP request.
- `withMaxTransactionRetryTime` giới hạn khoảng thời gian retry của managed transactions theo chính sách driver; nó **không tự làm transaction idempotent**.
- Nếu verify thất bại, code đóng driver vừa tạo trước khi ném lỗi, tránh giữ tài nguyên trong đường startup lỗi.
- Các tài khoản/secret và URI phải được cung cấp từ nguồn an toàn. Đừng log password hoặc connection string chứa dữ liệu nhạy cảm.

### 4.2. Scope của ứng dụng khác với scope của HTTP request

~~~mermaid
sequenceDiagram
    participant Boot as Application startup
    participant D as Neo4j Driver
    participant A as Request A
    participant B as Request B
    participant DB as Neo4j server
    Boot->>D: Create once + verifyConnectivity
    par Concurrent requests
        A->>D: session()
        A->>DB: executeRead
        DB-->>A: DTO
        A->>D: close Session A
    and
        B->>D: session()
        B->>DB: executeWrite
        DB-->>B: outcome
        B->>D: close Session B
    end
    Boot->>D: close() at shutdown
~~~

`Driver` được chia sẻ giữa A và B vì thread-safe. `Session A` và `Session B` là **hai đối tượng tách biệt**, không được dùng như một session chung cho tất cả request.

### 4.3. Anti-pattern: tạo driver trong mỗi method

~~~java
// Không khởi tạo driver mới cho mỗi lần đọc.
public String badRead(String uri, String user, String password) {
    try (Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password));
         var session = driver.session()) {
        return session.run("RETURN 'ok' AS value")
                .single()
                .get("value")
                .asString();
    }
}
~~~

Ví dụ trên có đóng driver, nên không phải leak kéo dài, nhưng mỗi request vẫn phải thiết lập driver/pool và có thể tốn overhead đáng kể. Nếu quên `close()`, hậu quả còn nặng hơn: rò connection/socket và tài nguyên. Cách đúng là **tiêm driver dùng chung vào repository**.

## 5. Session: tạo cho từng đơn vị công việc, không chia sẻ giữa các luồng

### 5.1. Session mang cấu hình gì?

Session có thể gắn với:

- **Database** cần truy cập, ví dụ `commerce`.
- **Access mode** để driver định tuyến read/write (không phải cơ chế cấp quyền).
- **Bookmark hoặc bookmark manager** cho các yêu cầu đọc tiếp sau một lần ghi khi cần causal consistency.
- Các lựa chọn session-level được hỗ trợ bởi phiên bản driver.

~~~java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

SessionConfig config = SessionConfig.builder()
        .withDatabase("commerce")
        .withDefaultAccessMode(AccessMode.READ)
        .build();

try (Session session = driver.session(config)) {
    // Một phạm vi đọc, kết thúc sớm sau khi map sang DTO.
}
~~~

Access mode hướng dẫn driver định tuyến/query thích hợp trong topology. Nó **không phải ACL**: quyền thật sự phải được kiểm soát qua Neo4j authentication/authorization, ranh giới tenant ở ứng dụng và query. Nếu gọi write trong session cấu hình read, có thể thất bại do routing/transaction mode.

### 5.2. Tại sao session không nên là field của singleton service?

Sai:

~~~java
public final class BadGraphRepository {
    private final Session session;

    public BadGraphRepository(Driver driver) {
        // Session bị chia sẻ giữa mọi request.
        this.session = driver.session();
    }

    public long count() {
        return session.run("MATCH (n) RETURN count(n) AS total")
                .single()
                .get("total")
                .asLong();
    }
}
~~~

Với nhiều request song song, class này chia sẻ `Session` không thread-safe, dễ gây lỗi giao thoa transaction/result và làm session có vòng đời không xác định. Nếu repository là singleton (ví dụ Spring bean), **inject `Driver`, không inject `Session` singleton**.

Đúng:

~~~java
public final class BetterGraphRepository {
    private final Driver driver;

    public BetterGraphRepository(Driver driver) {
        this.driver = driver;
    }

    public long count() {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                    tx.run("MATCH (n) RETURN count(n) AS total")
                            .single()
                            .get("total")
                            .asLong());
        }
    }
}
~~~

Ở endpoint thực tế, tránh `MATCH (n)` toàn graph khi không có giới hạn tenant/domain; ví dụ count trên chỉ minh họa cách scoped session, không phải mẫu truy vấn multi-tenant production.

### 5.3. Tạo một session cho nhiều query có liên quan được không?

Có, nếu một **đơn vị công việc ngắn và có ranh giới rõ** cần nhiều query/transaction tuần tự. Nhưng không giữ một session suốt cả một phiên đăng nhập của người dùng hoặc qua nhiều HTTP requests chỉ để tiết kiệm dòng code.

Một use case có thể làm:

~~~text
Open session for one request
  executeRead(query A)
  executeRead(query B)
  compose DTO
Close session
~~~

Những query A/B độc lập **không tự là một snapshot nhất quán** chỉ vì dùng cùng session. Nếu nghiệp vụ yêu cầu đọc nhiều thứ trong **một transaction**, hãy đặt chúng vào một managed read transaction tương ứng; nếu cần bookmark giữa nhiều session thì xử lý riêng.

## 6. Managed transactions: `executeRead` và `executeWrite`

### 6.1. Tại sao nên dùng transaction functions?

Java Driver cho phép thực thi logic đọc/ghi qua callback:

~~~java
var dto = session.executeRead(tx -> {
    var result = tx.run(
            "MATCH (c:Customer {tenantId: $tenantId, id: $customerId}) " +
            "RETURN c.name AS name",
            java.util.Map.of(
                    "tenantId", tenantId,
                    "customerId", customerId));

    return result.single().get("name").asString();
});
~~~

Driver quản lý phạm vi transaction và có thể retry callback đối với một số lỗi tạm thời theo retry policy. Điều này giúp giảm boilerplate commit/rollback, nhưng cũng là lý do **callback không được thực hiện side effect ngoài Neo4j không an toàn khi lặp lại**.

Các điểm cần nhớ:

- Sử dụng `executeRead` cho đọc, `executeWrite` cho ghi để hỗ trợ định tuyến phù hợp.
- Callback có thể được gọi **nhiều lần** khi driver retry; không tạo email, HTTP charge, Redis `INCR` hoặc ID mới trong mỗi lần.
- Kết quả nên được map/consume **bên trong callback**, không trả `Result` lazy ra khỏi nó.
- Khi callback ném lỗi, driver xử lý transaction theo cơ chế của managed transaction và retry policy; không tự giả định mọi lỗi sẽ retry.
- Có deadline của ứng dụng, và transaction timeout riêng nếu SLA cần; không chỉ dựa vào max retry time.

### 6.2. Java repository đọc và map DTO trong phạm vi transaction

Thiết kế dữ liệu: node `:Customer` có `tenantId`, `id`; node `:Product` có `id`/`name`; quan hệ `:PURCHASED` nối khách tới sản phẩm.

~~~java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import java.util.List;
import java.util.Map;
import java.util.Objects;

public final class CustomerGraphReader {
    public record ProductSummary(String id, String name) {}

    private final Driver driver;
    private final String database;

    public CustomerGraphReader(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public List<ProductSummary> recentProducts(
            String authenticatedTenantId,
            String customerId,
            int limit
    ) {
        if (limit < 1 || limit > 50) {
            throw new IllegalArgumentException("limit must be 1..50");
        }
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(customerId);

        SessionConfig config = SessionConfig.builder()
                .withDatabase(database)
                .withDefaultAccessMode(AccessMode.READ)
                .build();

        String cypher =
                "MATCH (c:Customer {tenantId: $tenantId, id: $customerId}) " +
                "-[:PURCHASED]->(p:Product) " +
                "RETURN p.id AS productId, p.name AS productName " +
                "ORDER BY productName LIMIT $limit";

        try (Session session = driver.session(config)) {
            return session.executeRead(tx ->
                    tx.run(cypher, Map.of(
                            "tenantId", authenticatedTenantId,
                            "customerId", customerId,
                            "limit", limit))
                    .list(row -> new ProductSummary(
                            row.get("productId").asString(),
                            row.get("productName").asString())));
        }
    }
}
~~~

Đây là ví dụ đồng bộ sử dụng Neo4j Java Driver. `list(mapper)` materialize **tối đa limit=50** record trong callback, tạo DTO bất biến rồi mới đóng session. Với một tập lớn, không nên thay `LIMIT` bằng một `list()` không giới hạn; xem mục về streaming.

**Giới hạn của truy vấn:** Node `Product` có thể được chia sẻ nhiều tenant hoặc thuộc tenant riêng. Nếu dữ liệu sản phẩm có ranh giới tenant, cần thêm điều kiện `p.tenantId = $tenantId` hoặc mô hình phân quyền phù hợp. Việc lọc customer theo tenant chưa tự bảo đảm mọi node kề đều được phép hiển thị.

Nếu có nhiều quan hệ `PURCHASED` tới cùng một product, kết quả có thể trùng product; API cần định nghĩa rõ dùng `DISTINCT`/aggregation hay chấp nhận một dòng cho mỗi quan hệ. `recentProducts` ở ví dụ sắp theo tên để giữ query ngắn; nếu yêu cầu **“gần đây nhất”** thật sự thì phải lưu timestamp trên quan hệ/event và sort theo thời gian, không suy từ tên phương thức.

### 6.3. Ghi có điều kiện idempotency ở tầng dữ liệu

Nếu một đơn hàng có business ID ổn định, thiết kế ràng buộc duy nhất cho `(tenantId, orderId)`:

~~~cypher
CREATE CONSTRAINT order_business_key IF NOT EXISTS
FOR (o:Order) REQUIRE (o.tenantId, o.id) IS UNIQUE;
~~~

Ghi node đơn theo khóa ổn định:

~~~java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import java.util.Map;
import java.util.Objects;

public final class OrderGraphWriter {
    private final Driver driver;
    private final String database;

    public OrderGraphWriter(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public String ensureOrderNode(
            String authenticatedTenantId,
            String stableOrderId
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(stableOrderId);

        String cypher =
                "MERGE (o:Order {tenantId: $tenantId, id: $orderId}) " +
                "ON CREATE SET o.status = 'NEW' " +
                "RETURN o.id AS id";

        var config = SessionConfig.builder()
                .withDatabase(database)
                .withDefaultAccessMode(AccessMode.WRITE)
                .build();

        try (Session session = driver.session(config)) {
            return session.executeWrite(tx ->
                    tx.run(cypher, Map.of(
                            "tenantId", authenticatedTenantId,
                            "orderId", stableOrderId))
                    .single()
                    .get("id")
                    .asString());
        }
    }
}
~~~

Với ràng buộc uniqueness phù hợp, `MERGE` theo một business key ổn định có thể giúp tránh tạo **hai node cùng khóa** khi request bị phát lại. Nhưng không kết luận rằng mỗi lần chạy chỉ thực hiện mọi hiệu ứng đúng một lần:

- Nếu callback còn có `SET o.counter = o.counter + 1`, retry có thể tăng không đúng ý định.
- Nếu gửi email, thanh toán hoặc publish event trong callback, driver có thể gọi lại callback khi gặp lỗi retryable.
- Nếu hai writer cùng thay `status` hoặc những quan hệ khác, cần kiểm tra version/precondition hoặc thiết kế một nguồn có thẩm quyền cho state.
- `MERGE` không thay thế constraint trong tình huống concurrency có thể tạo node trùng.

Code trên chỉ bảo đảm cấu trúc graph theo khóa; nó **không phải** giao dịch nguyên tử với nguồn đơn hàng MongoDB, cache Redis hoặc projection Cassandra.

## 7. Auto-commit, managed transaction và explicit transaction

| Cách dùng | API khái quát | Ai commit/rollback? | Đặc điểm cần nhớ |
|---|---|---|---|
| Auto-commit | `session.run(cypher, params)` | Driver/server trong chế độ implicit | Cần tiêu thụ kết quả để biết query hoàn thành; không có managed transaction retry callback |
| Managed read | `session.executeRead(tx -> ...)` | Driver | Chọn đường đọc; callback có thể được retry theo policy |
| Managed write | `session.executeWrite(tx -> ...)` | Driver | Chọn đường ghi; cẩn thận idempotency và external side effects |
| Explicit | `session.beginTransaction()` | Ứng dụng | Caller phải commit/rollback/close trong scope rõ ràng; không tự có retry callback |

### 7.1. Auto-commit phù hợp query độc lập, vẫn phải consume

~~~java
try (Session session = driver.session()) {
    var result = session.run(
            "MATCH (n:Product {id: $id}) RETURN n.name AS name",
            Map.of("id", productId));

    String name = result.single().get("name").asString();
    result.consume(); // Khi cần buộc hoàn tất/summary ở phạm vi này.
    // Session được đóng ở cuối try.
}
~~~

Với auto-commit, cần hiểu lúc nào kết quả đã được **consume hoàn toàn**, khi nào câu lệnh đang stream và khi nào server/driver xác nhận xong. Đừng trả thành công ghi chỉ sau `session.run(WRITE_QUERY)` nếu ứng dụng chưa hoàn tất/consume kết quả hoặc chưa xác minh transaction hoàn tất theo API. Lệnh `Result.single()` có thể tiêu thụ phần kết quả liên quan, nhưng quy tắc cần áp dụng nhất quán theo loại query và phiên bản driver.

### 7.2. Explicit transaction cho nhiều câu lệnh cùng ranh giới

~~~java
import org.neo4j.driver.Session;
import org.neo4j.driver.Transaction;

try (Session session = driver.session(
        SessionConfig.builder().withDatabase(database).build());
     Transaction tx = session.beginTransaction()) {

    tx.run(
        "MATCH (o:Order {tenantId: $tenantId, id: $orderId}) " +
        "SET o.reviewed = true",
        Map.of("tenantId", tenantId, "orderId", orderId))
        .consume();

    tx.run(
        "MATCH (o:Order {tenantId: $tenantId, id: $orderId}) " +
        "RETURN o.reviewed AS reviewed",
        Map.of("tenantId", tenantId, "orderId", orderId))
        .consume();

    tx.commit();
}
~~~

Hai câu lệnh nằm trong cùng explicit transaction. Nếu cần giá trị `reviewed` thì phải đọc/map kết quả trước `commit`/`close`; đoạn này chỉ minh họa transaction scope, không sử dụng giá trị trả về.

**Chú ý:** Với explicit transaction, ứng dụng điều khiển commit và tự quyết định retry khi an toàn. Nếu một lỗi xuất hiện trước commit, việc đóng transaction chưa commit sẽ bảo đảm đường cleanup theo driver, nhưng **không được tự khẳng định outcome của commit sau timeout**. Một mất kết nối lúc commit có thể khiến client không biết server đã commit hay chưa.

### 7.3. Không trộn transaction scopes một cách tùy tiện

Tránh những mẫu như mở explicit transaction rồi gọi `session.executeWrite(...)` bên trong cùng luồng xử lý và kỳ vọng nó dùng chung transaction. Đừng mở một transaction dài qua việc gọi HTTP sang service khác hoặc chờ người dùng xác nhận UI; thời gian đó có thể giữ lock/connection, tăng contention và timeout.

Nếu cần orchestrate nhiều hệ dữ liệu, chia thành các bước giao dịch nhỏ, idempotent và có reconciliation/outbox, thay vì giữ một Neo4j transaction xuyên cả MongoDB và Redis.

## 8. `Result` có thể đọc theo luồng: map dữ liệu khi scope còn hiệu lực

### 8.1. Sai khi trả `Result` ra khỏi method

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;

public Result badQuery(Driver driver) {
    try (Session session = driver.session()) {
        return session.run("MATCH (n:Product) RETURN n");
    } // Session đã đóng khi caller bắt đầu đọc Result.
}
~~~

`Result` có thể tải record theo nhu cầu và phụ thuộc transaction/session cùng kết nối liên quan. Caller có thể gặp lỗi vì scope đã đóng hoặc server đang xử lý stream chưa được tiêu thụ. **Không thiết kế repository trả raw `Result` rồi để controller iterate sau khi session kết thúc.**

Đúng: map dữ liệu sang DTO trong phạm vi transaction:

~~~java
public List<String> productNames(Driver driver, String database) {
    try (Session session = driver.session(
            SessionConfig.builder().withDatabase(database).build())) {
        return session.executeRead(tx -> tx.run(
                "MATCH (p:Product) RETURN p.name AS name " +
                "ORDER BY name LIMIT 20")
                .list(record -> record.get("name").asString()));
    }
}
~~~

`List` ở đây được giới hạn 20 phần tử. Nếu query có thể trả hàng triệu record, không gọi `result.list()` không giới hạn; dùng phân trang hoặc streaming có kiểm soát.

### 8.2. `single`, `list`, `next` và `consume` không thay thế nhau

| Phương thức | Tình huống phù hợp | Điểm cần nhớ |
|---|---|---|
| `result.single()` | Query phải trả đúng một record | Thất bại nếu không có hoặc có nhiều hơn một record theo contract |
| `result.list(mapper)` | Tập nhỏ đã giới hạn `LIMIT` và byte budget | Materialize vào heap Java |
| `result.hasNext()/next()` | Duyệt tuần tự trong phạm vi còn mở | Cần đóng scope, xử lý cancel và stop |
| `result.consume()` | Cần hoàn tất result, lấy summary/counters | Không thể coi result còn record để đọc sau khi consume |

Một lookup có thể trả `Optional`:

~~~java
try (Session session = driver.session()) {
    return session.executeRead(tx -> {
        var result = tx.run(
                "MATCH (p:Product {id: $id}) " +
                "RETURN p.name AS name LIMIT 1",
                Map.of("id", productId));
        return result.hasNext()
                ? java.util.Optional.of(
                        result.next().get("name").asString())
                : java.util.Optional.<String>empty();
    });
}
~~~

Đừng biến lỗi kết nối thành `Optional.empty()`. “Không có node” là một kết quả hợp lệ; lỗi driver, timeout hoặc lỗi quyền là vấn đề khác.

### 8.3. Không trả trực tiếp `Node`/`Record` làm hợp đồng API

Một node Neo4j có thể chứa nhiều label/property nội bộ, bao gồm dữ liệu không nên được expose và những field thay đổi theo schema. Nên chọn thuộc tính cần thiết rồi map DTO:

~~~java
record CustomerDto(String id, String displayName) {}

return session.executeRead(tx ->
        tx.run(
            "MATCH (c:Customer {tenantId: $tenantId, id: $id}) " +
            "RETURN c.id AS id, c.displayName AS displayName",
            Map.of("tenantId", tenantId, "id", customerId))
        .list(row -> new CustomerDto(
                row.get("id").asString(),
                row.get("displayName").asString())));
~~~

DTO ổn định tách API khỏi Neo4j metadata. Nếu field có thể null/missing, kiểm tra `Value.isNull()` và chọn policy riêng, không gọi `asString()` rồi mong default luôn đúng.

### 8.4. Streaming nhiều kết quả vẫn phải xét retry và heap

Ví dụ cho một job export nội bộ (snippet nằm trong method có `exportSink`, `driver`, `database`, `tenantId`):

~~~java
try (Session session = driver.session(
        SessionConfig.builder()
                .withDatabase(database)
                .withDefaultAccessMode(AccessMode.READ)
                .build())) {
    session.executeRead(tx -> {
        var result = tx.run(
            "MATCH (p:Product {tenantId: $tenantId}) " +
            "RETURN p.id AS id, p.name AS name ORDER BY id",
            Map.of("tenantId", tenantId));
        while (result.hasNext()) {
            var row = result.next();
            exportSink.write(
                    row.get("id").asString(),
                    row.get("name").asString());
        }
        return null;
    });
}
~~~

**Cảnh báo:** `executeRead` có thể retry callback và khiến các dòng xuất ra `exportSink` bị ghi lặp! Với sink không idempotent, không dùng mẫu này như production implementation. Cần **checkpoint/dedup, job phân trang hoặc explicit/auto-commit read với lifecycle phù hợp**, đồng thời kiểm soát cancellation và tính nhất quán snapshot khi dữ liệu đổi. Duyệt cursor không đồng nghĩa có backpressure tự động nếu bạn đưa record vào một queue không giới hạn.

## 9. Connection pool và thread safety

### 9.1. Pool là một nguồn lực có giới hạn

`Driver` quản lý connection pool, giúp tái sử dụng socket và định tuyến tới server phù hợp. Khi concurrent query vượt năng lực pool/server, request có thể chờ connection hoặc hết thời gian acquisition.

~~~mermaid
flowchart LR
    R["HTTP workers: 200 requests"]
    D["Shared Driver"]
    P["Connection pool\nmax size có giới hạn"]
    N["Neo4j cluster"]
    R --> D --> P --> N
    W["Chờ acquire hoặc timeout"]
    P -.-> W
~~~

Pool size 50 chỉ là một ngưỡng cấu hình, **không có nghĩa server xử lý tối ưu 50 query đồng thời**. Số connection, thời gian giữ và CPU/query cost cần đo cùng nhau.

### 9.2. Timeout nào điều khiển điều gì?

| Timeout / giới hạn | Phạm vi | Không bảo đảm |
|---|---|---|
| Connection timeout | Thiết lập kết nối theo cấu hình driver | Không giới hạn duration transaction |
| Connection acquisition timeout | Đợi mượn connection từ pool | Không chứng minh query đã đến server |
| Transaction timeout | Xử lý transaction theo khả năng driver/server | Không thay tổng deadline HTTP và serialize |
| Max transaction retry time | Khoảng retry managed callback theo policy | Không tự tạo idempotency |
| HTTP request deadline | Tổng thời gian caller đợi | Không tự cancel mọi query đã gửi |
| Concurrency limit | Số công việc đồng thời được chấp nhận | Không thay authorization hoặc index |

Với API có SLA hai giây, không thể đặt acquisition timeout 30 giây rồi mong mọi request kết thúc dưới hai giây. Hãy chia ngân sách deadline cho pool, query và response; có telemetry riêng khi queue/timeout.

### 9.3. Vì sao transaction phải ngắn?

Transaction dài có thể giữ connection, lock, memory và công việc đang xử lý, khiến request khác chờ và tăng chi phí retry. Tránh:

~~~text
begin Neo4j transaction
   gọi payment API 5 giây
   chờ Redis lock 3 giây
   gửi email xác nhận
   update graph
commit
~~~

Thay vào đó, commit phần dữ liệu Neo4j trong phạm vi ngắn; phối hợp external services qua workflow/outbox và idempotency. Không giữ transaction qua thời gian tương tác của người dùng hoặc các network call không được kiểm soát.

### 9.4. Kiểm tra nguyên nhân khi pool cạn

1. Có bao nhiêu `Driver` thật sự được tạo trong một process?
2. Session/Result/Transaction có được đóng ở đường exception không?
3. Một query chậm có giữ connection quá lâu vì plan/lock xấu?
4. Tổng số Java application instances đang mở bao nhiêu kết nối?
5. Neo4j server có nghẽn CPU, page cache, heap, disk hoặc transaction lock?
6. URI/routing có chọn đúng server read/write không?

Chỉ tăng pool size sau khi biết bottleneck. Tăng từ 50 lên 500 có thể đẩy queue vào server mà không tăng throughput, thậm chí làm p99 tệ hơn.

## 10. Dependency Injection và shutdown an toàn

### 10.1. Spring nên sở hữu một bean Driver

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class Neo4jConfig {
    @Bean(destroyMethod = "close")
    public Driver neo4jDriver(
            @Value("${neo4j.uri}") String uri,
            @Value("${neo4j.username}") String username,
            @Value("${neo4j.password}") String password
    ) {
        Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password));
        try {
            driver.verifyConnectivity();
            return driver;
        } catch (RuntimeException failure) {
            driver.close();
            throw failure;
        }
    }
}
~~~

Spring quản lý lifecycle bean và gọi `close()` khi context dừng. **Nếu ứng dụng đã dùng Spring Boot Neo4j Starter/Spring Data Neo4j và driver được framework tạo**, đừng tự tạo một driver/pool trùng lặp không cần thiết. Chọn rõ một nơi sở hữu driver.

### 10.2. Không tạo driver trong controller

~~~java
// Anti-pattern: khởi tạo driver và connection pool trên mỗi HTTP request.
@GetMapping("/products")
public List<ProductDto> list() {
    try (Driver driver = GraphDatabase.driver(uri, auth)) {
        return repositoryUsing(driver).list();
    }
}
~~~

Ngược lại, repository là singleton có thể inject `Driver` qua constructor và tạo `Session` mới trong từng method bằng `try-with-resources`.

### 10.3. Shutdown có thứ tự

Khi service nhận shutdown:

1. Ngừng nhận request mới hoặc chuyển readiness theo runtime.
2. Để request đang chạy hoàn tất trong giới hạn graceful shutdown.
3. Dừng background job để không có code bắt đầu session mới.
4. Đóng driver **sau** các đơn vị công việc đang phụ thuộc vào nó.
5. Theo dõi các write có outcome chưa rõ khi process dừng.

Không đóng driver ở cuối một method vì những request khác đang chia sẻ driver sẽ bị ảnh hưởng. Ngược lại, không giữ JVM sống vô hạn vì transaction không có deadline.

## 11. Bookmarks và causal consistency giữa các session

### 11.1. Vì sao read-after-write cần thiết kế?

Neo4j cluster có thể định tuyến write và read tới những servers khác nhau. Sau khi session A commit, session B đọc từ server khác có thể cần **causal dependency** để không quan sát dữ liệu ở mốc cũ hơn giao dịch vừa hoàn tất.

~~~mermaid
sequenceDiagram
    participant A as HTTP write request
    participant D as Neo4j Driver
    participant W as Write server
    participant R as Read server
    participant B as HTTP read request
    A->>D: executeWrite Session A
    D->>W: Write transaction
    W-->>D: Commit + bookmark
    D-->>A: Bookmark / causal context
    B->>D: Session B kèm causal dependency
    D->>R: Read sau bookmark cần quan sát
    R-->>B: Kết quả thỏa mốc đã cam kết
~~~

Bookmarks diễn đạt quan hệ causal giữa các transaction. Nếu session tiếp theo được cấu hình với bookmark hoặc một bookmark manager phù hợp, driver/server có thể chờ trạng thái đúng dependency trong phạm vi topology và driver hỗ trợ.

### 11.2. Phân biệt cùng Driver, cùng Session và cùng transaction

- **Cùng Driver:** dùng chung pool/routing, không phải cùng một transaction.
- **Cùng Session:** nhiều transaction tuần tự có thể dùng chung session, nhưng không tự biến nhiều transaction thành một snapshot.
- **Bookmark:** biểu thị dependency từ transaction đã hoàn thành sang transaction khác, kể cả session khác.
- **Một read transaction:** có semantics riêng cho nhiều query trong cùng transaction.

Không đưa bookmark như một token cấp quyền; không cho caller chỉnh sửa tùy ý bookmark hoặc trộn dependency của tenant khác. Nếu service stateless cần read-your-writes xuyên request, thiết kế cách truyền/bookmark manager theo phiên bản driver đang chạy và xác minh trong integration test.

### 11.3. Bookmark Neo4j không tự làm projection bắt kịp nguồn MongoDB

~~~text
POST /orders/O-108 -> commit MongoDB
Event/outbox chưa được consumer xử lý
GET graph -> Neo4j chưa có Order O-108
~~~

Bookmark Neo4j chỉ liên quan các transaction Neo4j mà bookmark theo dõi. Nó **không buộc một consumer chưa chạy phải nhận event từ MongoDB**, không giúp Redis/Cassandra projection đồng bộ. Với kiến trúc nhiều kho, cần event checkpoint/lag và read barrier trên projection hoặc đọc nguồn có thẩm quyền khi cần.

## 12. Lỗi, timeout và write outcome chưa rõ

### 12.1. Lỗi không có record khác lỗi không truy cập được Neo4j

| Loại lỗi hoặc tình huống | Ý nghĩa | Hướng xử lý |
|---|---|---|
| Query trả 0 record | Không có kết quả khớp theo query đã hoàn tất | Trả not found/empty list theo quyền và hợp đồng |
| `ClientException` | Query, quyền, dữ liệu hoặc cách gọi API không hợp lệ theo loại lỗi | Sửa query/input/quyền, không retry nguyên request vô hạn |
| `TransientException` | Lỗi được phân loại tạm thời | Driver có thể retry managed transaction theo policy |
| `ServiceUnavailableException` | Không thể truy cập dịch vụ Neo4j trong tình huống hiện tại | Kiểm tra topology/network, circuit breaker/retry có giới hạn |
| `SessionExpiredException` | Phiên/kết nối không còn dùng được theo điều kiện driver | Có thể cần session/transaction mới, xử lý outcome và retry |
| Acquisition timeout | Không lấy được connection từ pool trong deadline | Kiểm tra concurrency, leaks và slow query |
| Transaction/query timeout | Không hoàn tất trong ngân sách cho phép | Cân nhắc index, query plan, limit, SLA; có thể là unknown write |
| Client mất kết nối lúc commit | Có thể chưa biết transaction đã commit hay chưa | Đối soát theo khóa/request ID, không nhân đôi side effect |

Các exception và phân loại thực tế thay đổi theo driver/version và ngữ cảnh; đoạn này chỉ nêu **hướng phân loại**, không phải một danh sách mọi class trong thư viện. Không gom tất cả thành `Optional.empty()` hoặc mã HTTP 404 vì làm sai nghĩa.

### 12.2. Managed retry không tự có exactly-once

~~~mermaid
sequenceDiagram
    participant API as Java request
    participant D as Driver callback
    participant DB as Neo4j server
    API->>D: executeWrite(callback)
    D->>DB: MERGE Order by stable key
    DB-->>D: Retryable failure / uncertain response
    D->>D: Callback có thể được chạy lại
    D->>DB: MERGE same stable key
    Note over API,DB: Constraint + business ID ổn định giúp tránh node trùng
~~~

Trong callback:

~~~java
session.executeWrite(tx -> {
    tx.run(
            "MERGE (o:Order {tenantId: $tenantId, id: $id})",
            Map.of("tenantId", tenantId, "id", orderId))
            .consume();
    paymentGateway.charge(card, amount); // Sai: external effect.
    return null;
});
~~~

Nếu driver retry callback, `paymentGateway.charge(...)` có thể chạy nhiều lần. Neo4j driver chỉ quản lý transaction trên Neo4j, **không quản lý** payment API, email, Redis counter hoặc sự kiện gửi ra ngoài. Thay bằng ledger/outbox, worker idempotent và một bước reconcile kết quả bên ngoài.

### 12.3. Timeout sau commit: không tự giả định rollback

Khi server đã commit nhưng response bị mất, client không thể đơn giản kết luận query chưa chạy. Một retry `MERGE` với **stable order ID** và uniqueness constraint có thể tránh tạo trùng node, nhưng nếu callback tạo một `randomUUID()` mới mỗi lần thì lần retry có thể ghi node thứ hai.

Vì vậy:

- Tạo request/business identifier trước khi bước retry có thể bắt đầu.
- Tách business identifier khỏi Neo4j internal node ID; internal IDs không nên là định danh lâu dài của API.
- Tạo uniqueness constraint theo business key; không trông chờ `MERGE` một mình khi có contention.
- Đối với `SET o.version = o.version + 1` hoặc tạo relationship/event, cần cân nhắc CAS/version và dedup theo request ID.
- Nếu không phân biệt được commit outcome, trả trạng thái `UNKNOWN` hoặc pending/reconcile thay vì giả vờ chắc chắn chưa ghi.

### 12.4. TransactionConfig cho deadline và metadata

Neo4j Java Driver hỗ trợ thiết lập transaction timeout/metadata theo API phiên bản tương ứng:

~~~java
import org.neo4j.driver.TransactionConfig;
import java.time.Duration;
import java.util.Map;

TransactionConfig txConfig = TransactionConfig.builder()
        .withTimeout(Duration.ofSeconds(3))
        .withMetadata(Map.of(
                "component", "recommendations",
                "operation", "read-products"))
        .build();
~~~

Đoạn mã chỉ tạo `TransactionConfig`, sau đó phải truyền vào managed hoặc explicit transaction API phù hợp. Metadata nên nhỏ, không chứa PII, mật khẩu, access token hoặc payload. **Timeout transaction không thay thế** deadline tổng HTTP request và thời gian chờ pool. Đừng đặt transaction timeout vô hạn để che một query thiếu index.

## 13. Sync, async và reactive: scope tài nguyên khác nhau

### 13.1. Sync cho request ngắn và dữ liệu có giới hạn

~~~text
try (Session session = driver.session()) {
    DTO = session.executeRead(tx -> mapAndReturnValue(tx));
}
~~~

Phù hợp với Java servlet/request thread khi có limit và concurrency hợp lý. Với web framework reactive dùng event loop, không chạy I/O blocking của sync driver trực tiếp trên event loop; hãy dùng API bất đồng bộ/reactive tương ứng hoặc offload đúng cách.

### 13.2. Async/Reactive phải đóng khi công việc thực sự kết thúc

Anti-pattern:

~~~text
open async/reactive session
start future/publisher
close session ngay khi method return
return future/publisher chưa hoàn tất
~~~

Nếu work còn đang chạy khi session đóng, query có thể lỗi. Với async future, dọn tài nguyên trong completion/failure handler; với reactive publisher, scope nên gắn vào subscription, terminal signal và cancellation theo API cụ thể. Không sao chép nguyên cú pháp sync `try-with-resources` rồi giả định pipeline reactive đã kết thúc khi tạo được `Publisher`.

Session/transaction không mặc định thread-safe. Dù `Driver` dùng chung được, đừng chạy `parallelStream()` trên cùng một `Session` hoặc chia một transaction cho nhiều thread. Khi đọc song song, mỗi worker có session riêng nhưng phải giới hạn concurrency theo pool/server.

### 13.3. Reactive không tự xử lý mọi vấn đề memory

Reactive stream có thể hỗ trợ backpressure, nhưng gọi `collectList()` trên hàng triệu record vẫn có thể làm đầy heap. Đặt limit, phân trang theo khóa, bounded buffer và cancellation ngay ở tầng query/workflow. Mọi cách truy cập đều cần hợp đồng về kết quả và timeout.

## 14. Multi-tenant, quyền truy cập và database selection

### 14.1. Session không tự lọc tenant

Một database có thể lưu graph của nhiều tenant. Ví dụ:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
RETURN c.displayName AS displayName;
~~~

`tenantId` phải từ ngữ cảnh xác thực/ủy quyền của server. Session không tự thêm điều kiện tenant vào tất cả query. Với traversal qua relationship tới node khác, cần bảo đảm node/relationship đích thuộc phạm vi được xem, đặc biệt khi graph có dữ liệu dùng chung.

### 14.2. Shared database và database-per-tenant

| Mô hình | Lợi ích | Điều phải cân nhắc |
|---|---|---|
| Shared database | Có thể tiết kiệm quản lý và hỗ trợ graph chung | Tenant predicate, authZ, index, tránh path traversal lộ dữ liệu |
| Database riêng cho tenant | Tăng tách biệt logic khi edition/deployment hỗ trợ | Database lifecycle, mapping, số database, routing/quyền |
| Neo4j deployment riêng cho workload nhạy cảm | Isolation và resource scheduling rõ hơn | Chi phí, vận hành, đồng bộ giữa hệ |

Không dùng tên database lấy trực tiếp từ header client để mở bất kỳ database nào. Nếu routing theo tenant, server phải kiểm tra quyền và có allowlist ánh xạ tenant → database.

### 14.3. Principal dùng cho Driver nên có quyền tối thiểu

Không cấp tài khoản admin cho API chỉ cần đọc graph. Nếu nhiều service có quyền khác nhau, cần thiết kế credentials/role hoặc cơ chế được driver/server hỗ trợ theo deployment. Việc lưu `tenantId` trong key/node chỉ là mô hình dữ liệu, **không tự tạo ACL**.

## 15. Observability: phát hiện rò rỉ tài nguyên và query chậm

### 15.1. Nhóm metric quan trọng

| Nhóm | Cần trả lời |
|---|---|
| Pool acquisition wait | Có request nào đợi connection quá lâu không? |
| Connection count/active sessions | Có tạo nhiều Driver hoặc quên đóng Session? |
| Read/write p50/p95/p99 | Latency tăng ở query hay ở hàng đợi phía Java? |
| Managed retries | Callback bị retry bao nhiêu lần, vì lỗi nào? |
| Query timeouts và cancellations | Query nào vượt deadline, client nào bỏ ngang? |
| Lock contention | Transaction nào giữ lock lâu hoặc tranh chấp node nóng? |
| Server CPU, heap, page cache | Nút thắt nằm ở server hay mạng? |
| Result count và response bytes | Có query rất nhiều record/DTO khiến heap tăng? |
| Routing/leader changes | Lỗi tập trung vào một node/DC hoặc quá trình failover? |
| Unknown write outcomes | Bao nhiêu request phải reconcile/idempotency? |

Đây là danh sách câu hỏi cần đo, **không** khẳng định tất cả metric được expose với cùng tên ở mọi driver/server edition. Không đưa raw tenant/user IDs hoặc query parameters chứa PII thành metric labels cardinality cao.

### 15.2. `EXPLAIN` và `PROFILE` để xem kế hoạch truy vấn

~~~cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
      -[:PURCHASED]->(p:Product)
RETURN p.id AS productId
LIMIT 50;
~~~

`EXPLAIN` xem kế hoạch mà không thực thi phần dữ liệu theo semantics thông thường. `PROFILE` thực thi query và cung cấp số liệu thật; phải thận trọng khi query có ghi hoặc làm việc với dataset production. Kiểm tra cardinality, index use, DB hits, traversal/fan-out và sort.

~~~cypher
CREATE INDEX customer_lookup IF NOT EXISTS
FOR (c:Customer) ON (c.tenantId, c.id);
~~~

Nếu business key cần unique, chỉ tạo index lookup **không thay** uniqueness constraint. Và `LIMIT 50` không có nghĩa server chỉ xem 50 node nếu graph expansion/sort trước limit rất lớn.

### 15.3. Phân biệt pool leak với slow query

Khi acquisition timeout tăng:

1. Có bao nhiêu Driver được tạo cho cùng Neo4j?
2. Session/transaction/result có được đóng trong cả đường success/exception/cancel không?
3. Query plan có scan lớn hoặc path explosion?
4. Có transaction giữ lock dài không?
5. Số application instances và tổng concurrent requests có vượt công suất DB?
6. URI routing có chọn đúng servers?

Chỉ tăng pool size khi có bằng chứng. Tăng số connection có thể dời hàng đợi vào server mà không tăng throughput.

## 16. Kiểm thử vòng đời Driver, Session và transaction

### 16.1. Unit test và integration test có mục tiêu khác nhau

**Unit test** giúp xác minh input validation, DTO mapping, query parameters và xử lý phân loại exception. Có thể mock repository hoặc những abstraction do ứng dụng sở hữu.

**Integration test** mới chứng minh:

- Driver kết nối thực sự tới Neo4j với URI/TLS/credentials/database phù hợp.
- Session và transaction hoạt động khi có nhiều request đồng thời.
- Constraint và `MERGE` xử lý đúng key trùng.
- Read/write routing, bookmark và failover hoạt động theo topology thật.
- Pool acquisition timeout, cancellation và shutdown không để rò rỉ tài nguyên.
- Query/transaction đã commit hay chưa khi response đến client bị ngắt.

Không nên kết luận driver thread-safe/session lifecycle đúng chỉ từ việc mock `session.executeRead(...)` trả giá trị giả.

### 16.2. Ví dụ integration test tạo Driver một lần

Ví dụ JUnit 5 dưới đây dựa trên một Neo4j test database có sẵn; credentials phải là tài khoản **chỉ dành cho môi trường thử**.

~~~java
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.Test;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import static org.junit.jupiter.api.Assertions.assertEquals;

public class Neo4jLifecycleIT {
    private static Driver driver;

    @BeforeAll
    static void openOnce() {
        String uri = System.getenv("TEST_NEO4J_URI");
        String user = System.getenv("TEST_NEO4J_USER");
        String password = System.getenv("TEST_NEO4J_PASSWORD");
        if (uri == null || user == null || password == null) {
            throw new IllegalStateException(
                    "Missing Neo4j test environment");
        }
        driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password));
        driver.verifyConnectivity();
    }

    @AfterAll
    static void closeOnce() {
        if (driver != null) {
            driver.close();
        }
    }

    @Test
    void twoIndependentSessionsWork() {
        var config = SessionConfig.builder()
                .withDatabase("neo4j")
                .build();

        for (int i = 0; i < 2; i++) {
            try (Session session = driver.session(config)) {
                long value = session.executeRead(tx ->
                        tx.run("RETURN 42 AS value")
                                .single()
                                .get("value")
                                .asLong());
                assertEquals(42L, value);
            }
        }
    }
}
~~~

`"neo4j"` là **database ví dụ**. Dùng database test thật của deployment. Không dùng tài khoản test có quyền ghi production. Test này chứng minh tạo và đóng hai session tuần tự trên một driver, **chưa chứng minh** concurrency cao hay failover.

### 16.3. Kiểm thử concurrency và tài nguyên

Một kịch bản stress test nhỏ:

~~~text
Given:
  1 Driver dùng chung, pool size có giới hạn.
  N worker threads, mỗi worker tạo Session riêng.

When:
  Mỗi worker executeRead một query có LIMIT 20,
  map DTO trong callback, đóng Session.

Then:
  Không có lỗi do dùng cùng Session ở hai thread.
  Session count/connection usage ổn định sau tải.
  Throughput và p95/p99 nằm trong ngân sách.
  Không có tăng liên tục số connections sau nhiều vòng test.
~~~

Tăng tải từng bước (ví dụ 10, 50, 100, 200 concurrent operations) và quan sát pool acquisition. Không tạo 10.000 thread chỉ để “chứng minh driver chịu được”; nên dùng bounded executor/rate limit gần workload production.

### 16.4. Kiểm thử callback bị gọi lại

Thay vì hy vọng lỗi tạm thời xảy ra đúng lúc, thiết kế transaction callback chỉ gồm **Cypher và xử lý dữ liệu cục bộ có thể phát lại**, rồi dùng test/fault injection để đánh giá:

1. Callback được kích hoạt lại sau lỗi đủ điều kiện retry.
2. Business ID giữ nguyên giữa các lần.
3. `MERGE` với uniqueness constraint không tạo node trùng.
4. Không có side effect ngoài Neo4j bên trong callback.
5. Khi client mất ACK sau commit, repository/API có cách đối soát trạng thái theo ID.

Nếu cần thử sự cố network sau commit, môi trường test phải có công cụ làm mất response **sau khi server đã ghi**, không chỉ throw exception trước khi gửi query.

### 16.5. Ma trận test quan trọng

| Tình huống | Cách thử | Kết quả mong đợi |
|---|---|---|
| Startup với URI sai | Trỏ tới endpoint không tồn tại | `verifyConnectivity` báo lỗi; driver được đóng |
| Authentication/TLS sai | Credentials/cert không hợp lệ | Fail đúng, không log secret |
| Driver được dùng chung | N request qua cùng bean | Không tạo N pool mới |
| Session mỗi request | Hai thread gọi repository đồng thời | Không chia sẻ session/transaction object |
| Exception trong callback | Query throw | Transaction scope được dọn, session đóng |
| Đọc có 0 record | Lookup key không tồn tại | Empty/Optional theo hợp đồng, không phải lỗi hạ tầng |
| `single()` có nhiều record | Tạo dữ liệu trùng khi thiếu constraint | Phát hiện dữ liệu sai kỳ vọng, sửa schema |
| Result bị trả ngoài session | Anti-pattern cố ý ở test | Phát hiện lỗi lifecycle; repository thật trả DTO |
| Không consume write result | Auto-commit write bị bỏ dở/không xác nhận | Đảm bảo completion/summary trước khi trả success |
| Callback retry | Inject lỗi retryable | Không charge/email/publish hai lần |
| Timeout lúc commit | Mất response sau write | Unknown outcome được reconcile, stable ID giữ nguyên |
| Pool cạn | Số request lớn, query chậm | Có acquisition deadline, không treo vô hạn |
| Read-after-write giữa sessions | Cluster có read/write routing | Bookmark/causal dependency theo hợp đồng |
| Request bị cancel | Client hủy trong lúc đọc | Không tiếp tục kéo dữ liệu vô hạn |
| Graph expansion lớn | Node nhiều neighbors | Query có limit/filter, heap không phình vô hạn |
| Shutdown khi có request | Dừng app trong lúc đang xử lý | Không tạo session sau khi driver đóng |
| Multi-tenant traversal | Dữ liệu tenant A/B có cạnh chung | Không lộ nodes/edges ngoài quyền |
| Ghi MongoDB → Neo4j async | Delay consumer | API không hứa bookmark làm projection bắt kịp |

## 17. Anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách thay thế |
|---|---|---|
| Tạo `GraphDatabase.driver()` trong mỗi request | Lãng phí pool/handshake, dễ leak | Một driver dùng chung theo app lifecycle |
| Đóng Driver sau mỗi query | Request khác mất kết nối | Đóng khi shutdown, sau khi dừng công việc |
| Giữ `Session` trong singleton repository | Không thread-safe, giao thoa result/transaction | Driver singleton, Session ngắn hạn |
| Một Session dùng bởi `parallelStream()` | Lỗi concurrency khó tái hiện | Session độc lập cho mỗi worker |
| Trả `Result` ra ngoài `try (Session...)` | Result không còn scope hợp lệ | Map thành DTO trong transaction/session |
| Gọi `result.list()` không limit | Heap tăng, GC/OOM | Query LIMIT, pagination, bounded streaming |
| Dùng `session.run` rồi không consume write | Không chắc query đã hoàn tất đúng | Consume summary/record hoặc managed write |
| Gửi email/thanh toán bên trong `executeWrite` | Callback retry gây hiệu ứng lặp | Outbox/workflow idempotent ngoài callback |
| Tạo ID ngẫu nhiên trong callback | Retry sinh thực thể trùng | Stable business ID trước callback + constraint |
| Chỉ dùng `MERGE` và tin không bao giờ trùng | Cạnh tranh/schema khác có thể gây bất ngờ | Unique constraint, query theo business key đúng |
| Mở transaction rồi chờ external API | Giữ lock/connection lâu, pool starvation | Transaction ngắn, orchestration bên ngoài |
| Dùng default database tùy môi trường | Đọc nhầm database hoặc lỗi quyền | `SessionConfig.withDatabase(...)` |
| Dùng access mode như một ACL | Có thể hiểu sai khả năng phân quyền | AuthZ và tenant filter độc lập |
| Không xem bookmark khi cần RYW | Session sau có thể thấy mốc cũ | Causal dependency theo driver/topology |
| Chỉ tăng pool size khi query chậm | Che slow query/leak, p99 có thể xấu hơn | EXPLAIN/PROFILE, measure acquire wait |
| Coi timeout là write chắc chắn rollback | Có thể retry nhân đôi state/effects | Stable IDs, reconciliation |
| Trộn MongoDB/Redis/Neo4j trong một Neo4j tx | Không có distributed ACID tự động | Outbox, saga, idempotency |
| Log URI mật khẩu hoặc raw params | Lộ thông tin | Secrets/config đúng, redaction |

## 18. Bài tập thực hành và đáp án định hướng

### Bài tập 1 — Chọn tài nguyên nào sống lâu

Một API tạo driver, session và transaction trong mỗi request, rồi đóng tất cả sau khi trả response. Phần nào nên thay đổi?

**Đáp án:** Driver nên sống lâu và dùng chung (ví dụ bean singleton) để tái sử dụng connection pool; Session và transaction vẫn là phạm vi ngắn được đóng sau mỗi đơn vị công việc. Không giữ Session singleton để “tối ưu thêm”.

### Bài tập 2 — Vì sao Session không thread-safe?

Một Spring service có field `private final Session session`. Hai HTTP requests song song gọi `session.run(...)`. Điều gì sai?

**Đáp án:** Session chứa trạng thái transaction/result/connection quản lý theo một đơn vị công việc và không được thiết kế để dùng đồng thời. Inject Driver và mở session riêng trong từng method.

### Bài tập 3 — Lazy result bị đóng sớm

Repository:

~~~java
public Result query() {
    try (Session session = driver.session()) {
        return session.run("MATCH (p:Product) RETURN p");
    }
}
~~~

Controller dùng `result.list()` sau khi method trả về. Sửa thế nào?

**Đáp án:** Map DTO/list có giới hạn ngay khi Session đang mở, rồi trả immutable DTO. Với stream lớn, dùng API stream/resource scope có lifecycle gắn với consumer, hoặc phân trang và checkpoint.

### Bài tập 4 — Auto-commit có bắt buộc đọc result?

Ứng dụng gọi `session.run("CREATE ...")` rồi ngay lập tức trả HTTP 201 mà chưa tiêu thụ kết quả. Có thể kết luận commit đã hoàn tất không?

**Đáp án:** Không nên kết luận từ việc tạo được `Result`. Phải đợi query hoàn tất và consume summary/kết quả hoặc dùng managed `executeWrite`; quản lý lỗi/timeout và outcome chưa rõ.

### Bài tập 5 — Payment bị gửi hai lần

`executeWrite` callback chạy Cypher và gọi payment API. Driver retry callback sau lỗi tạm thời. Vì sao có thể charge hai lần?

**Đáp án:** Callback có thể chạy lại; transaction retry chỉ quản lý Neo4j, không rollback external charge. Dùng transaction ngắn và một workflow/outbox có idempotency key ở payment service.

### Bài tập 6 — `MERGE` có cần constraint?

Hai worker cùng chạy `MERGE (o:Order {tenantId, id})` nhưng database chưa có uniqueness constraint cho business key. Có nên hứa tuyệt đối chỉ có một node?

**Đáp án:** Không. Cần tạo uniqueness constraint và kiểm thử concurrency, cùng key ổn định. `MERGE` không thay toàn bộ bảo đảm schema/uniqueness hoặc chống duplicate effect ngoài Neo4j.

### Bài tập 7 — Read-your-writes ở cluster

Session A ghi vào write server, session B đọc qua read routing. Khi nào cần bookmark?

**Đáp án:** Khi contract cần session B quan sát transaction đã commit của A, phải thiết kế causal dependency bằng bookmark/bookmark manager theo driver/topology, hoặc chọn giải pháp phù hợp. Cùng Driver không tự là một transaction duy nhất.

### Bài tập 8 — Projection MongoDB sang Neo4j chưa bắt kịp

Đơn hàng đã commit MongoDB và event đang chờ consumer. Ứng dụng dùng Neo4j bookmark nhưng graph vẫn thiếu đơn. Có phải bookmark hỏng?

**Đáp án:** Chưa chắc. Bookmark chỉ theo dõi các Neo4j transactions; event chưa tới Neo4j nên không có graph mutation tương ứng. Cần outbox checkpoint/read barrier trên projection hoặc đọc nguồn MongoDB khi yêu cầu dữ liệu mới.

### Bài tập 9 — Pool size và latency

Pool tăng từ 50 lên 500 nhưng p99 xấu hơn. Nguyên nhân có thể là gì?

**Đáp án:** Server có thể bị overload bởi nhiều query đồng thời; slow queries/lock contention vẫn còn. Đo acquisition wait, query plan, DB CPU/heap/page cache và concurrency trước khi tăng giới hạn.

### Bài tập 10 — Bảo mật multi-tenant

Cypher lọc `Customer` theo tenant A nhưng trả mọi `Product` kề qua `PURCHASED`, gồm sản phẩm nội bộ tenant B. Phải sửa gì?

**Đáp án:** Định nghĩa chính sách quyền cho node/relationship đích, bổ sung predicate/đường traversal hợp lệ hoặc cách cô lập dữ liệu. SessionConfig không tự thực hiện tenant authorization.

## 19. Checklist trước khi đưa Neo4j Driver vào production

1. **Driver ownership:** Có đúng một nơi tạo/quản lý Driver cho cùng cấu hình/cluster, không tạo mỗi HTTP request?
2. **Startup:** URI/TLS/credentials được lấy từ cấu hình an toàn, `verifyConnectivity()` và cleanup đường fail đã được xử lý?
3. **Database:** `SessionConfig.withDatabase(...)` có chọn đúng database và quyền; không tin database name tùy ý từ client?
4. **Session scope:** Mỗi đơn vị công việc tạo Session riêng, đóng bằng `try-with-resources`, không chia sẻ giữa các thread?
5. **Transaction scope:** Đọc dùng `executeRead`, ghi dùng `executeWrite` khi phù hợp; explicit transaction có commit/rollback/close rõ?
6. **Result lifecycle:** Kết quả được map/consume trước khi đóng session/transaction; không trả lazy `Result` ra khỏi phạm vi?
7. **Data volume:** Query có LIMIT, tham số hóa, page/byte budget, tránh materialize kết quả vô hạn?
8. **Retry safety:** Callback managed transaction có idempotent, không gọi email/payment/Redis counter ngoài Neo4j?
9. **Uniqueness:** Có business key ổn định và constraint cho `MERGE`/ghi cạnh tranh?
10. **Consistency:** Có cần bookmark/causal dependency giữa sessions, và đã phân biệt Neo4j transaction với projection lag từ MongoDB?
11. **Timeout:** Có ngân sách cho acquire, query/transaction, retries và HTTP deadline; caller cancel có dừng công việc?
12. **Pooling:** Max connections/concurrency được đo theo workload thật; có quan sát pool wait, leaks, failover/routing?
13. **Authorization:** Tenant, node/relationship traversal, database selection và principal quyền tối thiểu đã được kiểm soát?
14. **Observability:** Có p95/p99, retries, query plans, lock wait, timeout và unknown write outcomes?
15. **Shutdown:** Dừng request mới, hoàn tất/timeout các request cũ rồi mới đóng Driver?
16. **Testing:** Có integration test session lifecycle, concurrency, mất ACK, callback retry, bookmarks và multi-tenant traversal trên cluster thử?

**Kết luận:** Trong ứng dụng Java dùng Neo4j, **`Driver` nên được chia sẻ dài hạn vì quản lý pool và routing; `Session` là đơn vị ngắn hạn, không thread-safe; transaction và `Result` phải được xử lý, đóng và đọc trong phạm vi thích hợp**. `executeRead`/`executeWrite` giúp driver quản lý transaction và có thể retry, nhưng callback phải chịu được phát lại. Cấu hình database, access mode, parameterized Cypher, uniqueness constraint, bookmarks, timeout và graceful shutdown quyết định tính đúng và khả dụng của hệ thống. Nếu Neo4j là graph projection từ MongoDB, Redis hoặc Cassandra, vòng đời tài nguyên đúng vẫn chưa thay thế được **idempotency, event checkpoint và nhất quán xuyên kho**.
