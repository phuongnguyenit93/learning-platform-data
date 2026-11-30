# Quản lý kết quả theo luồng và tránh giữ toàn bộ đồ thị trong bộ nhớ

Một ứng dụng Java có endpoint xuất lịch sử quan hệ giữa khách hàng, đơn hàng và sản phẩm từ Neo4j. Trên dữ liệu thử với vài chục node, đoạn mã `tx.run(cypher).list()` hoạt động bình thường. Khi production có hàng triệu kết quả, cùng một cách viết có thể đưa toàn bộ `Record`, `Node`, `Relationship` và các `Path` vào heap của JVM, gây GC kéo dài, `OutOfMemoryError` hoặc giữ transaction quá lâu. Nếu câu Cypher còn dùng `collect(p)` hay duyệt đường đi không giới hạn, bộ nhớ **phía database** cũng có thể cạn, ngay cả khi Java đọc `Result` từng record.

Bài học **“Quản lý kết quả theo luồng và tránh giữ toàn bộ đồ thị trong bộ nhớ”** thuộc chương **Java và Neo4j**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách ứng dụng Java truy cập các mô hình NoSQL document, key–value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j; thực hành lựa chọn driver, thiết kế đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Ở đây, chúng ta tập trung vào **Neo4j Java Driver** và toàn bộ đường dữ liệu từ Cypher tới JVM, HTTP response hoặc job xuất dữ liệu.

Sau bài học, người học có thể:

- Phân biệt **server-side query processing**, luồng `Result/Record` qua Bolt, **fetch size**, **buffering ở client** và bộ nhớ của DTO/application.
- Hiểu khi nào `Result.hasNext()/next()` phù hợp, khi nào `list()` hoặc `collect()` nguy hiểm và cách giữ `Session`/transaction mở trong đúng phạm vi tiêu thụ kết quả.
- Thiết kế API trả trang có giới hạn, thứ tự ổn định, cursor/keyset; không dùng `LIMIT` hoặc `SKIP` sai ngữ nghĩa.
- Ánh xạ từng `Record` sang DTO gọn, không giữ toàn bộ object graph và không trả nhầm thuộc tính nhạy cảm.
- Tổ chức batch export, checkpoint, idempotent sink, timeout/cancellation, reactive backpressure và xử lý lỗi khi đọc hàng triệu record.
- Kiểm thử giới hạn heap, số record đã đọc, trường hợp khách hàng có hàng triệu cạnh, retry/failover và việc API chỉ xem được dữ liệu tenant đã xác thực.

## 1. “Streaming” trong Neo4j có nhiều tầng

Có ít nhất bốn chỗ có thể giữ dữ liệu:

```text
Neo4j storage / indexes
       |
       v
Cypher execution operators
  Scan / Expand / Filter / Sort / Aggregate
       |
       | records produced by query
       v
Bolt protocol / server-client flow control
       |
       | batches requested according to driver fetch settings
       v
Neo4j Java Driver Result
  hasNext() / next() / Record / Value
       |
       +--> map one Record to a small DTO
       |
       +--> bounded List<Page> / output stream / checkpointed worker
```

**Không có mệnh đề “đọc từng Record nên query dùng O(1) bộ nhớ” cho mọi trường hợp.** Chi phí bộ nhớ phụ thuộc cả query plan: `ORDER BY` trên tập lớn, `collect`, `DISTINCT`, `Eager`, một số loại aggregation hoặc variable-length traversal có thể phải giữ trạng thái trung gian tại server trước khi trả record đầu tiên. Bên Java, method `Result.list()` hoặc việc lưu mỗi `Record` vào `ArrayList` sẽ giữ lại dữ liệu, dù Bolt truyền theo batch.

| Lớp | Có thể làm phình bộ nhớ | Cách kiểm soát |
| --- | --- | --- |
| **Cypher execution** | Traversal nổ số đường đi, sort/aggregation/grouping, `collect` | Query shape, index, bounded paths, filter sớm, phân trang |
| **Driver/Bolt** | Batch quá lớn, nhiều query in-flight, connection buffers | Fetch size, giới hạn concurrency, deadline |
| **Java mapping** | Giữ `Record`/`Node`/`Path` dài hạn, eager `list()` | DTO scalar nhỏ, xử lý từng record, bounded pages |
| **Business application** | Cache không giới hạn, tập dedup/merge khổng lồ, JSON response lớn | Cursor, stream sink có backpressure, checkpoint |
| **HTTP/messaging** | Buffer toàn response, retry khiến dữ liệu trùng, client chậm | Streaming có giới hạn, timeout, idempotent consumer, disconnect handling |

**Hai khái niệm cần tách:** “Driver cung cấp khả năng đọc Result từng record” là tính chất API; “end-to-end streaming với bộ nhớ có giới hạn và backpressure” là một thuộc tính **của toàn pipeline**, phải được thiết kế và kiểm chứng.

## 2. Result, Record, Value: API nào làm gì?

Neo4j Java Driver có `Result` đại diện cho các dòng Cypher còn chờ được tiêu thụ. Mỗi `Record` là **một dòng**; mỗi cột được truy cập qua `Value`. Một record có thể chứa scalar, list, map, node, relationship hoặc path.

Ví dụ truy vấn lấy các trường thật sự cần:

```cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN
    o.orderId AS orderId,
    o.createdAtMs AS createdAtMs,
    o.status AS status
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $limit;
```

Cách đọc tuần tự:

```java
Result result = tx.run(cypher, params);

while (result.hasNext()) {
    Record record = result.next();

    String id = record.get("orderId").asString();
    long timestamp = record.get("createdAtMs").asLong();
    String status = record.get("status").asString();

    // Ánh xạ / xử lý, không giữ lại Record vô hạn.
}
```

Đây là **snippet nằm trong callback transaction**, nơi `tx`, `cypher` và `params` đã được khai báo; cần import `org.neo4j.driver.Result` và `org.neo4j.driver.Record` trong file Java thực tế. Quan trọng là vòng lặp **tiêu thụ một record tại một thời điểm**. Nhưng nếu trong vòng lặp liên tục `records.add(record)` thì toàn bộ kết quả lại tồn tại trong bộ nhớ ứng dụng.

### Những API cần chọn theo cardinality

| API | Hành vi | Khi nào phù hợp |
| --- | --- | --- |
| `hasNext()/next()` | Tiêu thụ từng record | Kết quả nhiều dòng cần xử lý có giới hạn |
| `single()` | Kỳ vọng **đúng một** record | Lookup bằng unique key hoặc aggregate luôn có một dòng |
| `list()` / `list(mapper)` | Tiêu thụ và gom **toàn bộ** dòng còn lại vào List | Query có giới hạn nhỏ, hoặc kết quả đã biết bounded |
| `consume()` | Tiêu thụ phần kết quả còn lại và lấy summary | Không cần trả từng record; không phải “bỏ query chưa chạy” |
| `stream()` | Dạng Java Stream đọc các record theo driver | Chỉ dùng trong scope session/transaction sống, không `collect(toList())` không giới hạn |
| `keys()` | Danh sách tên cột | Kiểm tra alias/mapper, không phải dữ liệu row |

`list()` **không xấu** khi query chỉ có tối đa 20 hoặc 100 record nhỏ. Nó nguy hiểm khi thiếu `LIMIT`, có hàng triệu rows, mỗi record chứa một path lớn hoặc được gọi trong vòng lặp tải tất cả các trang.

### Có cần `Record` sống sau transaction?

Nên **trả DTO scalar bất biến** ra khỏi transaction. Không để một `Result`/Java Stream còn đang pull records vượt ra khỏi callback mà transaction manager đã kết thúc hoặc session đã đóng. Dù một `Record` đơn lẻ đã được materialize có thể được giữ như một object Java, lưu một triệu `Record` để xử lý sau vẫn là sai mục tiêu bộ nhớ và làm lộ hình dạng dữ liệu Neo4j lên tầng API.

## 3. Quản lý vòng đời Driver, Session và transaction khi đọc dài

Một `Driver` thường được tạo một lần theo cấu hình database/identity, quản lý pool và routing. Một `Session` là ngữ cảnh theo **đơn vị công việc**; không chia sẻ nó tùy ý giữa nhiều request/thread đồng thời. Với Java Driver 5.x/6.x theo API sync:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jDriverFactory {
    public static Driver open(String uri, String user, String password) {
        Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(user, password)
        );
        try {
            driver.verifyConnectivity();
            return driver;
        } catch (RuntimeException ex) {
            driver.close();
            throw ex;
        }
    }
}
```

Một service có thể inject `Driver` singleton được Spring quản lý và tạo `Session` cho mỗi request hoặc mỗi page/job chunk:

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .withFetchSize(128)
            .build())) {

    var rows = session.executeRead(tx -> {
        var result = tx.run(
            "MATCH (o:Order {tenantId: $tenantId}) " +
            "RETURN o.orderId AS id LIMIT $limit",
            java.util.Map.of("tenantId", tenantId, "limit", 50)
        );
        var ids = new java.util.ArrayList<String>();

        while (result.hasNext()) {
            ids.add(result.next().get("id").asString());
        }
        return java.util.List.copyOf(ids);
    });
}
```

Đoạn mã này là **một đoạn bên trong class/method** đã có `driver`, `database` và `tenantId`. Nó trả tối đa 50 ID, đã ánh xạ **trong callback**. `withFetchSize(128)` là cấu hình hướng dẫn cách driver lấy kết quả theo batch, **không phải** giới hạn tổng số records trả hoặc giới hạn kích thước heap tuyệt đối.

### Điều không nên làm

```java
// SAI: trả Result còn phụ thuộc transaction/session đã hết vòng đời.
public Result unsafeQuery() {
    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run("MATCH (n) RETURN n"));
    }
}
```

Về mặt lifecycle, transaction callback đã kết thúc; `Result` chưa được tiêu thụ hết và session sẽ đóng. Driver có thể cần pull thêm records từ server khi caller gọi `next()`; hành vi không có hợp đồng streaming an toàn ngoài scope này. Query còn quét toàn graph, không tenant scope và không có giới hạn.

**Một ranh giới giao dịch phải sở hữu vòng đời tiêu thụ kết quả.** Với API list, đọc một trang bounded rồi đóng session. Với export dài, cân nhắc nhiều transaction/read pages nối bằng cursor thay vì giữ một transaction mở qua hàng triệu record và qua từng thao tác mạng chậm.

## 4. Fetch size không phải LIMIT, cũng không phải backpressure toàn hệ thống

Neo4j Driver dùng cơ chế pull/fetch theo protocol và cấu hình như `SessionConfig.withFetchSize(...)` trên những phiên bản hỗ trợ. Giả sử:

```text
Cypher query returns 1,000,000 rows
Fetch size configured: 128
Java code calls hasNext()/next()
```

Driver có thể yêu cầu/nhận các nhóm record cỡ phù hợp với cấu hình, thay vì cần giữ 1 triệu record trong JVM trước khi đọc. Nhưng:

1. **Số record của query không giảm**: muốn chỉ lấy 50 dòng phải dùng `LIMIT 50` với query shape đúng.
2. **Mỗi record vẫn có thể lớn**: một path dài có hàng nghìn phần tử có thể nặng hơn 128 DTO nhỏ.
3. **Bộ nhớ server không được giới hạn bởi fetch size**: `Sort`, aggregation hoặc `collect` có thể cần state trung gian rất lớn.
4. **Fetch size rất nhỏ** có thể tăng số vòng trao đổi và overhead; rất lớn có thể tăng client buffering.
5. **Nhiều query song song** có thể đồng thời giữ nhiều batch và làm tải heap vượt dự kiến.
6. **Network/application buffering** ở các tầng tiếp theo vẫn có thể phá mục tiêu end-to-end streaming.

Ví dụ minh họa:

| Fetch size | Số row toàn query | Kết luận phù hợp |
| --- | ---: | --- |
| 32 | 1.000.000 | Driver có thể lấy từng nhóm nhỏ nhưng tổng kết quả vẫn rất lớn |
| 128 | 1.000.000 | Cân bằng phải đo theo RTT, payload và mức đồng thời |
| 2.000 | 1.000.000 | Giảm số lượt fetch nhưng mỗi batch có thể tốn nhiều RAM |
| 128 + `LIMIT 50` | ≤ 50 | Tổng records có giới hạn ở query layer |
| 128 + `collect(allPaths)` | Có thể một record cực lớn | Fetch size không sửa được kích thước value server trả |

**Không có một fetch size tối ưu chung**. Đo P95/P99, heap, GC pauses, số row/record bytes, network RTT, pool wait và tải server; định nghĩa concurrency và SLO rồi chọn.

### Fetch size trong kết quả có một record lớn

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[:PLACED_BY]->(c)
RETURN collect(o) AS everyOrder;
```

Dù chỉ có **một `Record`**, cột `everyOrder` là list chứa mọi order. Driver vẫn phải materialize list value lớn; server cũng phải thu thập nó. **Một record không đồng nghĩa một lượng bộ nhớ nhỏ.**

## 5. Query shape: tránh tạo toàn đồ thị trong một kết quả

Một query có thể nổ dữ liệu ngay từ server trước khi Java có cơ hội “stream”.

### 5.1. Trả scalar thay vì node/path khi không cần

**Nên cho danh sách đơn:**

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN
    o.orderId AS orderId,
    o.status AS status,
    o.createdAtMs AS createdAtMs
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT 50;
```

**Không nên cho cùng API:**

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH p=(o:Order)-[:PLACED_BY]->(c)
RETURN collect(p) AS allPaths;
```

Query thứ hai có thể gom một số lượng path rất lớn và trả về những node/relationship properties mà client không cần. Với graph projection từ MongoDB hoặc Cassandra, đừng biến Neo4j thành cách tải toàn bộ read model vào một Java object duy nhất.

### 5.2. Variable-length paths cần giới hạn số hop và loại quan hệ

```cypher
MATCH p=(start:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})-[:FOLLOWS*1..3]->(other:Customer)
WHERE other.tenantId = $tenantId
RETURN p
LIMIT 50;
```

Đã giới hạn 1–3 hops và 50 paths trả về. Nhưng nếu một node có degree cực lớn, số path tiềm năng vẫn tăng nhanh; `LIMIT` **không bảo đảm** server chỉ duyệt 50 paths hoặc không tốn memory. Những intermediate nodes cũng có thể thuộc tenant khác nếu graph tồn tại cross-tenant edges; cần policy kiểm tra **cả đường đi**, không chỉ điểm đầu/cuối.

Nếu use case chỉ cần ID của node đích, trả `other.customerId` thay vì `p`. Nếu cần thống kê độ dài đường đi, có thể trả scalar `length(p)` theo query phù hợp. Cần đánh giá index cho node bắt đầu, cardinality của quan hệ và giới hạn thời gian.

### 5.3. Các operator có thể làm streaming bớt hiệu quả

| Cypher pattern/operator | Rủi ro cần lưu ý |
| --- | --- |
| `ORDER BY` trên hàng triệu rows | Sort có thể giữ nhiều dữ liệu trước khi trả trang |
| `DISTINCT` trên tập lớn | Dedup có thể cần state đáng kể |
| `collect(...)` | Tập hợp nhiều giá trị vào một list |
| `count(...)`/aggregation | Có thể cần duyệt lượng lớn dữ liệu trước khi trả một dòng |
| `UNWIND` từ list tham số quá lớn | Client đã phải tạo list lớn trước khi gửi; server xử lý nhiều rows |
| `MATCH p=(a)-[*]->(b)` | Tổ hợp paths có thể nổ nếu thiếu bound |
| `OPTIONAL MATCH` nhiều nhánh 1:N | Nhân số dòng trung gian nếu join shape không kiểm soát |
| `RETURN n` | Chuyển toàn bộ properties thay vì DTO field được whitelist |

Dùng `EXPLAIN` trên query và `PROFILE` ở môi trường thích hợp để xem plan, rows, dbHits và memory. `PROFILE` **thực thi query**; không áp dụng vô tư cho câu viết/xóa dữ liệu production.

## 6. Trang kết quả bounded: ví dụ Java đọc Record rồi trả DTO

Với API web, lựa chọn an toàn thường là trả một **trang nhỏ**, chẳng hạn 20–100 đơn, thay vì mở stream vô hạn nối trực tiếp vào response của từng client.

Schema dự kiến có:

```cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

Đọc một trang danh sách trong tenant:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderPageReader {
    private final Driver driver;
    private final String database;

    public Neo4jOrderPageReader(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public List<OrderRow> firstPage(
            String authorizedTenant, int requestedLimit) {

        if (authorizedTenant == null || authorizedTenant.isBlank()) {
            throw new IllegalArgumentException("tenantId required");
        }
        int limit = Math.max(1, Math.min(requestedLimit, 100));

        SessionConfig config = SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .withFetchSize(128)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    "MATCH (o:Order {tenantId: $tenantId}) " +
                    "RETURN o.orderId AS orderId, " +
                    "o.createdAtMs AS createdAtMs, " +
                    "o.status AS status " +
                    "ORDER BY o.createdAtMs DESC, o.orderId ASC " +
                    "LIMIT $limit",
                    Map.of(
                        "tenantId", authorizedTenant,
                        "limit", limit
                    )
                );

                List<OrderRow> rows = new ArrayList<>(limit);
                while (result.hasNext()) {
                    Record row = result.next();
                    rows.add(new OrderRow(
                        row.get("orderId").asString(),
                        row.get("createdAtMs").asLong(),
                        row.get("status").asString()
                    ));
                }
                return List.copyOf(rows);
            });
        }
    }

    public record OrderRow(
        String orderId, long createdAtMs, String status
    ) {}
}
```

Đặc điểm của ví dụ:

- `Result` được tiêu thụ hoàn toàn **bên trong** transaction callback và session scope.
- Kết quả đã ánh xạ thành `OrderRow` chỉ có ba trường scalar, không trả node/relationship thô.
- `LIMIT` được giới hạn ở server; `ArrayList` có dung lượng tối đa theo trang nếu query đúng.
- `authorizedTenant` là tenant backend xác thực/ủy quyền, không phải giá trị được tin trực tiếp từ client.
- `createdAtMs` là một **integer timestamp** có hợp đồng thống nhất giữa nguồn và graph; nếu dữ liệu dùng Neo4j `datetime`, phải đổi mapper/kiểu cho phù hợp.
- Kết quả một trang không tự chứng minh query nhanh; `ORDER BY` có thể sort nhiều order nếu index/plan không phù hợp.

**Không biến đoạn mã thành export nhiều triệu bản ghi** bằng cách đổi `LIMIT 100` thành `LIMIT 10000000` hoặc gọi `list()` không bound. Nếu API cần chuyển trang, bổ sung cursor/keyset.

## 7. Phân trang: SKIP/LIMIT và keyset/cursor

### 7.1. Vì sao SKIP lớn không phải giải pháp dài hạn?

Một API có thể dùng:

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN o.orderId AS orderId
ORDER BY o.createdAtMs DESC, o.orderId ASC
SKIP $offset
LIMIT $limit;
```

Khi `offset=1_000_000`, server có thể phải xử lý/loại bỏ rất nhiều hàng trước khi trả 20 hàng. Hơn nữa, nếu đơn mới được thêm vào giữa hai lần request, thứ tự theo offset có thể dịch chuyển dẫn đến lặp/thiếu record. `SKIP` phù hợp cho các trang nông với dữ liệu nhỏ, không phải cursor ổn định cho lịch sử lớn.

### 7.2. Keyset theo thứ tự có khóa phụ duy nhất

Dùng thứ tự `(createdAtMs DESC, orderId ASC)`. Nếu trang trước kết thúc ở `(1700001000000, "O-017")`, trang sau cần các bản ghi đứng **sau** tuple đó:

```cypher
MATCH (o:Order {tenantId: $tenantId})
WHERE
    o.createdAtMs < $lastCreatedAtMs
    OR (
        o.createdAtMs = $lastCreatedAtMs
        AND o.orderId > $lastOrderId
    )
RETURN
    o.orderId AS orderId,
    o.createdAtMs AS createdAtMs,
    o.status AS status
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $fetchLimit;
```

Vì thứ tự ngày giảm dần, record có timestamp **nhỏ hơn** nằm sau cursor; với timestamp bằng nhau, `orderId` **lớn hơn** nằm sau do orderId tăng dần. Đây là một bất biến cần test, nhất là ở ranh giới timestamp trùng.

**Điều kiện đúng:** `orderId` phải duy nhất trong tenant và cùng collation/kiểu so sánh có quy ước ổn định. Nếu `createdAtMs` có null hoặc thay đổi sau khi tạo, cần sửa mô hình/cursor. Nếu query còn lọc theo `status` hay customer, cursor phải gắn với chính filter đó; đổi filter giữa các trang sẽ thay đổi tập kết quả.

### 7.3. Java repository có next cursor và lookahead

Ví dụ đầy đủ, tạo **hai query shape cố định** để trang đầu không phải nhét một điều kiện `$cursor IS NULL` vào mọi request:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jKeysetOrders {
    private static final String FIRST =
        "MATCH (o:Order {tenantId: $tenantId}) " +
        "RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs, " +
        "o.status AS status " +
        "ORDER BY o.createdAtMs DESC, o.orderId ASC " +
        "LIMIT $fetchLimit";

    private static final String NEXT =
        "MATCH (o:Order {tenantId: $tenantId}) " +
        "WHERE o.createdAtMs < $lastCreatedAtMs " +
        "OR (o.createdAtMs = $lastCreatedAtMs " +
        "AND o.orderId > $lastOrderId) " +
        "RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs, " +
        "o.status AS status " +
        "ORDER BY o.createdAtMs DESC, o.orderId ASC " +
        "LIMIT $fetchLimit";

    private final Driver driver;
    private final String database;

    public Neo4jKeysetOrders(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public Page read(
            String authorizedTenant, Cursor after, int pageSize) {
        if (authorizedTenant == null || authorizedTenant.isBlank()) {
            throw new IllegalArgumentException("tenantId required");
        }
        int limit = Math.max(1, Math.min(pageSize, 100));
        int fetchLimit = limit + 1; // One lookahead row for hasMore.

        Map<String, Object> params = new HashMap<>();
        params.put("tenantId", authorizedTenant);
        params.put("fetchLimit", fetchLimit);

        if (after != null) {
            if (after.orderId() == null || after.orderId().isBlank()) {
                throw new IllegalArgumentException("Invalid cursor");
            }
            params.put("lastCreatedAtMs", after.createdAtMs());
            params.put("lastOrderId", after.orderId());
        }

        SessionConfig config = SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .withFetchSize(128)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    after == null ? FIRST : NEXT, params);

                List<OrderRow> rows = new ArrayList<>(fetchLimit);
                while (result.hasNext()) {
                    Record row = result.next();
                    rows.add(new OrderRow(
                        row.get("orderId").asString(),
                        row.get("createdAtMs").asLong(),
                        row.get("status").asString()
                    ));
                }

                boolean hasMore = rows.size() > limit;
                if (hasMore) {
                    rows.remove(rows.size() - 1); // Remove lookahead.
                }

                Cursor next = hasMore
                    ? new Cursor(rows.get(rows.size() - 1).createdAtMs(),
                                 rows.get(rows.size() - 1).orderId())
                    : null;

                return new Page(List.copyOf(rows), next);
            });
        }
    }

    public record Cursor(long createdAtMs, String orderId) {}
    public record OrderRow(
        String orderId, long createdAtMs, String status
    ) {}
    public record Page(List<OrderRow> items, Cursor nextCursor) {}
}
```

Trong ví dụ, query trả không quá `pageSize+1` record, do đó object Java trong một lần đọc có giới hạn. `Cursor` ở đây là **đối tượng nội bộ**; khi đưa cursor ra HTTP, phải mã hóa/ký và gắn với tenant, filter, thứ tự, thời hạn. Không cho client sửa cursor để vượt quyền hoặc trộn cursor giữa các truy vấn.

**Lưu ý:** ví dụ giả định tất cả `Order` có `orderId`, `createdAtMs`, `status` đúng kiểu và `orderId` bất biến. Với dữ liệu legacy thiếu field, mapper cần xử lý lỗi/đối soát; không ngầm bỏ hàng rồi báo số liệu đầy đủ.

### 7.4. Keyset không tự tạo snapshot nhất quán qua nhiều request

Trang 1 và trang 2 là hai giao dịch đọc ở **hai thời điểm khác nhau**. Nếu một order bị sửa `createdAtMs` hoặc deleted, các trang có thể thiếu/đổi thứ tự; nếu order mới được thêm, nó có thể không nằm trong những trang cũ. Với export cần một “tập dữ liệu cố định”, phải có:

- Watermark/cutoff ổn định, ví dụ chỉ lấy record được tạo trước `exportStartedAt` và không đổi khóa sort.
- Chính sách soft delete/update khi đang xuất.
- Cách chống trùng bằng business key và checkpoint; có thể cần audit/reconcile sau export.
- Nếu yêu cầu snapshot thực sự bất biến trong thời gian dài, cân nhắc cơ chế snapshot/export hoặc kiến trúc chuyên dụng thay vì giữ một transaction Neo4j suốt hàng giờ.

## 8. Pagination với graph traversal nhiều quan hệ

Khách hàng có một triệu order relationships. Query:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $limit;
```

Trả ít record cho Java, nhưng database có thể phải **duyệt nhiều relationship và sort** trước khi lấy top-N. Unique constraint trên `Customer(tenantId,customerId)` giúp tìm đúng khách, **không mặc nhiên tối ưu** việc sắp xếp tất cả đơn kề một node degree cao.

Một số hướng thiết kế:

1. Nếu danh sách đơn theo khách là API trọng yếu, bổ sung **access-path/index/read model** phù hợp (ví dụ khóa customer/tenant và timestamp trên `Order`) nếu nghiệp vụ cho phép.
2. Bắt đầu từ `Order` đã được index phù hợp thay vì mở rộng toàn bộ cạnh của customer hot rồi sort; thử query shape và kiểm tra plan.
3. Giữ graph traversal cho use case quan hệ thực sự cần thiết, có giới hạn theo hop/loại cạnh.
4. Dùng mô hình summary/bucket theo thời gian cho quan hệ lịch sử cực lớn nếu phù hợp.
5. Đo worst-case khách có degree cao, không chỉ khách trung bình.

Một query bắt đầu từ Order:

```cypher
MATCH (o:Order {
    tenantId: $tenantId,
    customerId: $customerId
})
WHERE o.createdAtMs < $cutoff
RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $limit;
```

Nó đòi `Order.customerId` được lưu **như property dẫn xuất** và index/query shape phù hợp; đây là trade-off denormalization để phục vụ một đường đọc quan trọng. Đừng copy property tràn lan nếu không có chiến lược cập nhật và kiểm soát dữ liệu lệch. Kiểm tra index bằng `EXPLAIN/PROFILE`; không tự kết luận query thứ hai luôn nhanh hơn.

### Mối quan hệ trùng làm tăng số record

Nếu một `Order` có hai relationship `PLACED_BY` tới cùng `Customer`, query traversal có thể trả hai record cho cùng một đơn. `LIMIT 20` khi đó giới hạn **20 dòng kết quả traversal**, không nhất thiết là 20 đơn khác nhau. Cần sửa data integrity ở nguồn; `DISTINCT` có thể giúp hiển thị nhưng có chi phí dedup và không thay thế ràng buộc nghiệp vụ.

## 9. Stream ra HTTP hay xuất file: phải giữ backpressure và giới hạn tài nguyên

Một API `GET /orders/export` có thể muốn gửi nhiều bản ghi dạng NDJSON/CSV. Có ba chiến lược chính:

| Chiến lược | Phù hợp | Rủi ro |
| --- | --- | --- |
| **Trả trang bounded** | API web thông thường | Client phải chuyển trang; cursor semantics cần rõ |
| **Đọc từng Record trong một transaction rồi ghi stream** | Export ngắn, sink nhanh và được giám sát | Transaction giữ lâu nếu client chậm; disconnect/side effect khó xử lý |
| **Job export theo các trang có checkpoint** | Hàng triệu record, dễ retry/resume | Cần event ID, watermark, thứ tự, đối soát và nơi lưu checkpoint |

Với lượng dữ liệu lớn, job theo trang thường là lựa chọn dễ kiểm soát hơn:

```text
Export command (exportId, tenant, filter, watermark)
      |
      v
Read page 1 from Neo4j (<= 500 small DTOs)
      |
      v
Write page to sink with idempotent IDs
      |
      v
Ack sink, save checkpoint(cursor, exportId, page/offset)
      |
      v
Read next page ...
      |
      +-- Failure -> resume from durable checkpoint
                       with dedup/reconciliation
```

### Pseudocode Java cho job có checkpoint

```java
Cursor cursor = checkpointStore.load(exportId);

while (true) {
    Page page = repository.readPage(
        authorizedTenant, exportWatermark, cursor, 500);

    if (page.items().isEmpty()) {
        checkpointStore.markCompleted(exportId);
        break;
    }

    // Sink phải định danh dòng theo exportId + businessId/version,
    // hoặc có một protocol ghi có thể resume mà không nhân bản.
    sink.writeAndConfirm(exportId, page.items());

    // Lưu checkpoint sau khi sink xác nhận.
    checkpointStore.save(exportId, page.nextCursor());

    if (page.nextCursor() == null) {
        checkpointStore.markCompleted(exportId);
        break;
    }
    cursor = page.nextCursor();
}
```

Đây là **pseudocode** minh họa giao thức; `Cursor`, `Page`, `checkpointStore`, `sink` là các abstraction của ứng dụng, không phải class sẵn có trong Java Driver. Nếu worker chết **sau khi sink ghi nhưng trước checkpoint**, trang có thể được ghi lại. Vì vậy cần **idempotent sink**, object names/record IDs ổn định hoặc protocol ghi chunk/commit để chống trùng; thứ tự lưu checkpoint một mình không tạo exactly-once xuyên Neo4j và object storage.

### Vì sao không gửi email/Kafka trong executeRead callback?

Managed transaction function như `session.executeRead(tx -> ...)` có thể được driver gọi lại khi gặp một số transient failures. Nếu callback đồng thời phát email hoặc ghi Kafka từng record, một lần retry có thể **phát lại side effect**. Ngoài ra, nếu HTTP client ngắt kết nối giữa một transaction dài, kết quả chưa được nhận trọn nhưng giao dịch có thể đã được thực thi một phần về mặt đọc và sink đã gửi một phần.

Hướng an toàn: callback **chỉ đọc và map một trang bounded**, sau khi callback thành công mới đưa trang cho sink có idempotency. Nếu cần streaming trực tiếp vì latency/memory, phải định nghĩa cancellation, retry, partial response và cơ chế tách rời side effects từ transaction.

## 10. Reactive streaming và backpressure: hiểu hợp đồng, không trộn API

Neo4j Java Driver có các giao diện đồng bộ, async và reactive theo phiên bản driver; Spring Data Neo4j có thể bổ sung repository/reactive abstraction tùy starter và version. **Không** suy ra rằng một method trả `Flux<Record>` luôn giữ bộ nhớ có giới hạn: source phải thực sự hỗ trợ nhu cầu downstream, query phải không materialize khối lớn, và các operators trong Java không được thu thập hết dữ liệu.

```text
Reactive Neo4j record publisher
             |
             v
map(record -> DTO)
             |
             v
filter small/cheap
             |
             v
limitRate / bounded buffering / sink with demand
             |
             v
HTTP NDJSON or async export consumer
```

Các lỗi dễ gặp:

- `collectList()` hoặc `buffer(Integer.MAX_VALUE)` trên stream hàng triệu record làm mất ưu điểm streaming.
- `flatMap(...)` với concurrency cao có thể tạo hàng nghìn truy vấn Neo4j độc lập (N+1), tăng connection pool pressure.
- `publishOn(...)`/scheduler không tự làm phép đọc server nhanh hơn; cần đo overhead/chuyển luồng.
- Ngắt subscription mà không close/terminate session/transaction đúng cách có thể giữ tài nguyên tới timeout.
- Backpressure ở Reactor **không** giới hạn số intermediate rows mà một `ORDER BY/collect` tại server đã tạo.
- Nếu dùng imperative `session.executeRead` rồi bọc `Flux.fromIterable(result.list())`, toàn bộ kết quả đã được load vào RAM **trước** khi có backpressure.

### Vòng đời reactive phải bao quanh subscription

Một design đúng đảm bảo:

1. Tạo session khi subscription bắt đầu, không mở tại lúc dựng pipeline rồi để đó.
2. Query, records và DTO mapping nằm trong scope quản lý session/transaction tương ứng.
3. Khi hoàn tất, lỗi hoặc cancel, đóng/giải phóng session và tài nguyên.
4. Không subscribe phụ bên trong mapper, không chia sẻ một session giữa nhiều subscription độc lập.
5. Có giới hạn concurrency, request rate, timeout tổng, retry policy và kích thước buffer.
6. Với callback có retry, không đưa side effect không idempotent vào trong cùng callback.

Đây là yêu cầu thiết kế độc lập với cú pháp cụ thể. **Tên API reactive** giữa những nhánh driver/framework có thể khác; khi triển khai hãy dùng đúng dependency/phiên bản đã chọn và integration test cancellation/resource cleanup, không sao chép một snippet không tương thích.

### Async cũng không tự đồng nghĩa streaming

API async có thể trả `CompletionStage` hoặc một result cursor theo version. Nếu callback gọi phương thức materialize mọi record thành list rồi mới hoàn tất future, heap vẫn tăng theo tổng dữ liệu. Kiểm soát **số lượng request đồng thời và mức materialization** quan trọng hơn việc chỉ đổi tên từ sync sang async.

## 11. Timeout, cancellation, retry và “đã gửi một phần kết quả”

### 11.1. Khi API response mới gửi được một phần

Ví dụ HTTP NDJSON:

```text
{"orderId":"O-1","status":"PAID"}
{"orderId":"O-2","status":"PAID"}
<connection closed before O-3>
```

Client chỉ nhận một phần kết quả. Server không thể “thu hồi” hai dòng đã gửi. Vì thế:

- Cần có **cursor/continuation token**, `exportId` hoặc offset của hệ thống sink để resume.
- Không cam kết “trả toàn bộ hoặc không trả gì” khi đã bắt đầu streaming HTTP.
- Dữ liệu đã gửi có thể được xử lý lặp khi client retry; consumer cần dedup nếu dùng vào nghiệp vụ.
- Lỗi ở dòng thứ 50 không nên được diễn giải thành một phản hồi 200 đầy đủ mà không có tín hiệu partial response.
- Với API cần semantics đơn giản và hợp đồng chặt, trả page bounded thường dễ xử lý hơn stream HTTP mở rất lâu.

### 11.2. Khi đang chờ Result.next()

Driver có thể phát sinh network/driver/client exception hoặc query timeout khi fetch batch tiếp theo. Phải phân biệt:

| Tình huống | Kết luận hợp lệ | Chính sách |
| --- | --- | --- |
| Query đọc không trả record | Không có dữ liệu trong phạm vi filter, hoặc lỗi logic query | Trả trang rỗng nếu query thực sự hoàn tất thành công |
| Fetch page sau bị timeout | Kết quả trang đang đọc **chưa hoàn chỉnh** | Không trả một trang đã bị cắt như thành công; retry page/checkpoint nếu an toàn |
| Query bị cancel khi client ngắt | Response chưa hoàn chỉnh; tài nguyên phải đóng | Propagate cancel, close session, dừng xử lý |
| Managed read callback retry | Có thể đọc lại cùng tập hoặc một trạng thái mới | Callback không side effects; watermark/cursor khi cần |
| Database failover giữa export | Lịch đọc có thể bị gián đoạn hoặc thay đổi thời điểm quan sát | Resume và đối soát theo business ID/version |
| Cypher chứa write nhưng bị gọi nhầm qua read path | Routing/permission/transaction semantics không phù hợp | Tách read/write query và API rõ ràng |

**Không** bắt exception trong `while(result.hasNext())` rồi trả danh sách đã đọc được nếu hợp đồng API yêu cầu một trang đầy đủ. Khi fail, một page có thể phải bị bỏ và đọc lại; nếu đã ghi sang sink, việc đọc lại phải có idempotency.

### 11.3. Managed transaction retry và mốc nhất quán

`executeRead` có thể retry callback trong những tình huống driver coi là tạm thời. Nếu tại lần thử đầu đã đọc 100 records và ghi chúng ra bên ngoài, lần retry có thể đọc và ghi lại. Ngoài ra, snapshot giữa các lần thử có thể khác do dữ liệu được cập nhật. Vì vậy:

- Giữ transaction callback thuần đọc/map trang nhỏ.
- Chỉ publish/page-ack **sau khi** callback trả thành công.
- Dùng mốc thời gian/watermark hoặc version nếu cần lịch sử nhất quán.
- Nếu yêu cầu một snapshot cố định xuyên nhiều ngày, giải pháp thường phải nằm ở thiết kế export/nguồn dữ liệu thay vì chỉ một `Session` dài.

## 12. Bộ nhớ ngoài List: DTO, bản đồ, cache, JSON và graph object

Một số vấn đề RAM đến từ những thứ người lập trình không gọi là “list kết quả”:

| Anti-pattern | Vì sao tốn bộ nhớ | Cách sửa |
| --- | --- | --- |
| `result.list()` không có `LIMIT` | Gom mọi record ở JVM | Trang bounded, iterator trong transaction |
| `collect(n)` hoặc `collect(p)` ở Cypher | Server tạo list lớn và trả cột value lớn | Trả rows scalar, pagination |
| Giữ `Node`/`Path` trong cache | Retain properties và references lớn | Cache DTO rất nhỏ theo key/version, có eviction |
| `objectMapper.writeValueAsString(allRows)` | Tạo một JSON string lớn trước khi gửi | NDJSON/page streaming có giới hạn |
| `Flux.collectList()` không bound | Tất cả item vẫn vào RAM | Map từng item; bounded buffer |
| `groupingBy(...)` toàn export | Hash map theo mọi customer/tenant | Group có giới hạn hoặc aggregate ở hệ chuyên dụng |
| `distinct()` toàn lịch sử tại Java | Set giữ mọi ID | Sửa data integrity, keyset, dedup theo chunk nếu được |
| N+1 queries trong mapper | Một record tạo nhiều Result mới | Query shape/batch lookup có giới hạn |
| Không close session sau lỗi | Pool/resource không được giải phóng đúng | try-with-resources hoặc reactive cleanup |
| Đồng thời 100 export full graph | Mỗi export có batch/transaction/buffer riêng | Job queue, admission control, concurrency cap |

**Tránh lưu `Result` trong field** của singleton service; nó có trạng thái tiêu thụ theo session/query. Với method mapper, tránh side effect hoặc cache toàn bộ object graph rồi hy vọng GC tự thu hồi ngay.

### Ước lượng bộ nhớ theo worst-case

Một quy tắc dự toán để review:

```text
estimated_client_working_set ≈
    active_queries
    × (driver_prefetch_records × avg_record_bytes
       + application_buffer_records × avg_dto_bytes)
    + JSON/sink buffers + heap overhead

server_memory != client_memory
server_memory depends on query operators and workload
```

Đây là **công thức ước lượng**, không phải bảo đảm chính xác của driver. Record có nested list, path hoặc string rất dài có thể làm trung bình đánh lừa; cần test P95/P99 về kích thước record và kịch bản xấu nhất.

## 13. Chỉ mục, EXPLAIN và PROFILE: stream không thể sửa query plan sai

Một query trả 20 record nhưng phải duyệt hàng triệu node/relationships sẽ vẫn chậm dù Java không giữ nhiều dữ liệu. Với lookup theo business key, tạo constraint theo tenant nếu chưa có:

```cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;

CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

Với danh sách `Order` theo thời gian, một index có thể đáng thử:

```cypher
CREATE INDEX order_tenant_created_id IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.createdAtMs, o.orderId);
```

Index này không được xem là phép màu: query planner có thể vẫn cần sort, filter hoặc traversal tùy điều kiện và phiên bản Neo4j. Cần chạy `EXPLAIN`/`PROFILE` và benchmark thật; đồng thời tính chi phí index khi ghi.

Ví dụ:

```cypher
EXPLAIN
MATCH (o:Order {tenantId: $tenantId})
RETURN o.orderId AS orderId, o.createdAtMs AS createdAtMs
ORDER BY o.createdAtMs DESC, o.orderId ASC
LIMIT $limit;
```

Các tín hiệu quan sát:

- **IndexSeek/NodeUniqueIndexSeek/NodeIndexScan** so với `NodeByLabelScan`, `AllNodesScan`.
- Số rows dự đoán và rows thực sau `MATCH`, `Expand`, `Filter`, `Sort`.
- `dbHits`, memory/sort operators và lượng data transfer.
- Cardinality của node degree cao, số relationships/path trung gian.
- P95/P99 latency trong Java, heap, GC, pool queue, fetch round-trips.
- Số row trả về, trung bình và tối đa byte/DTO, concurrency của export jobs.

`PROFILE` thực thi câu query; chỉ dùng trên read query hoặc môi trường kiểm thử khi không muốn đụng dữ liệu. Query plan khác nhau theo server version, data distribution và index state, nên phải kiểm lại sau migration/nâng cấp.

## 14. Cấu hình tài nguyên và observability ở service Java

Một chính sách vận hành nên có:

1. **Max page size**: ví dụ 100 cho API tương tác; 500 cho job nếu benchmark chứng minh phù hợp.
2. **Fetch size**: thử 64/128/512 trên dữ liệu đại diện thay vì dùng một giá trị toàn hệ không đo.
3. **Max concurrent reads/exports**: queue và backpressure rõ ràng, không để mỗi HTTP request mở một full-graph scan.
4. **Query timeout/deadline**: ngắn cho API, dài hơn có giới hạn cho batch; không dùng transaction mở vô thời hạn.
5. **Session lifecycle**: try-with-resources, close khi lỗi/cancel; đảm bảo driver được đóng lúc shutdown.
6. **Result size budgets**: giới hạn rows, property projection, path hops, depth, bytes/row.
7. **Retry policy**: chỉ retry khi an toàn, có jitter/deadline và không nhân side effect bên ngoài transaction.
8. **Checkpoint/watermark**: bắt buộc cho export lâu, kết hợp idempotent sink và đối soát.
9. **Tenant scope**: kiểm tra authorization trước khi mở query và trong cả hai đầu mút của traversal nếu phù hợp.
10. **Monitoring**: theo query name, status, size bucket và latency; không log dữ liệu cá nhân hay query parameter nhạy cảm.

### Metrics và logs

| Metric / field | Theo dõi gì | Lưu ý |
| --- | --- | --- |
| `neo4j_read_page_latency_seconds` | P50/P95/P99 khi đọc một trang | Label theo query type, không theo customerId |
| `neo4j_records_consumed_total` | Số records đã đọc theo query shape | Không nhầm với records thực sự có nghĩa nghiệp vụ |
| `neo4j_active_sessions` / pool wait | Mức đồng thời, nghẽn connection | Theo datasource/role đã chuẩn hóa |
| `neo4j_export_chunks_total` | Số chunk đã xác nhận ở sink | Phân biệt retry và commit |
| `neo4j_export_retry_total` | Retry theo nguyên nhân | Không che failed/unknown thành success |
| `neo4j_stream_cancel_total` | Client ngắt hoặc job cancel | Xác minh cleanup tài nguyên |
| `neo4j_result_mapping_errors_total` | Sai kiểu/null/alias | Có thể cần schema migration |
| `neo4j_graph_fanout_rows` | Số row trước/sau traversal | Giúp phát hiện node degree bất thường |
| `jvm_gc_pause_seconds` / heap | Áp lực client memory | Đo chung với query latency |

Không đưa `tenantId`, `customerId`, `orderId` hoặc cursor vào **metric labels có cardinality cao**. Trong structured logs có kiểm soát truy cập, có thể giữ correlation/operation ID đã làm sạch, số records, query fingerprint và mốc checkpoint; không log raw `Record.toString()` hoặc properties chứa PII.

## 15. Kiểm thử streaming với dữ liệu lớn, lỗi và concurrency

Unit test chỉ map một `Record` không chứng minh streaming giữ RAM có giới hạn. Cần integration test trên Neo4j bản dùng thật, với dữ liệu phân bố gần production và có phương pháp quan sát memory/server plan.

| Kịch bản | Bố trí test | Oracle/kết quả cần xem |
| --- | --- | --- |
| Trang 20 records | Có ≥ 100 Order trong tenant | JVM chỉ giữ danh sách tối đa 20 record DTO |
| Lookahead 21 | `pageSize=20`, dữ liệu có 21 bản | Trả 20 và nextCursor; trang hai không lặp bản thứ 20 |
| Bằng timestamp | Nhiều Order cùng `createdAtMs` | `orderId` tách thứ tự, không mất record ở mép trang |
| Khác tenant | Hai tenant cùng `orderId` | Không trả đơn tenant khác |
| Page size quá lớn | Caller gửi 1 triệu | Request bị cap theo chính sách; không cấp phát list một triệu |
| List không giới hạn | Anti-pattern `result.list()` trên dữ liệu nhiều | Test phát hiện tăng RAM; không dùng ở đường production |
| Path fan-out | Node có hàng nghìn cạnh/var-length path | Đo số records và dbHits; giới hạn hops/type |
| Một record rất lớn | `collect(allOrders)` | Phát hiện RAM server/client lớn dù fetch size nhỏ |
| Fetch size nhỏ/lớn | 32, 128, 2.000 với cùng query | Benchmark throughput, round-trip, memory |
| Client dừng giữa stream | HTTP disconnect/cancel sau 10 record | Session/transaction được cleanup; response không coi complete |
| Query lỗi giữa page | Thả network connection sau khi fetch một phần | Không trả partial page thành success |
| Export crash sau sink | Sink ghi chunk rồi worker chết trước checkpoint | Resume không tạo duplicate nhờ idempotent sink |
| Export crash trước sink | Worker chết ngay sau đọc page | Resume đọc lại page, không bỏ record |
| Driver managed retry | Inject transient error đúng loại | Không phát email/Kafka hai lần trong callback |
| Dữ liệu đến khi phân trang | Thêm Order mới giữa page 1 và page 2 | Cursor/watermark semantics đã công bố |
| Record thiếu kiểu | `createdAtMs` null/string | Mapper báo lỗi có kiểm soát, không silently skip |
| Read model lag | Neo4j cập nhật trễ so với MongoDB | Contract dữ liệu mới nhất không bị hứa sai |
| Pool/concurrency | N job export song song | Không vượt giới hạn heap/pool và SLO |
| Graph read after failover | Cluster test được cấp phép | Cursor/bookmark/retry/freshness phù hợp, hoặc báo unknown |

### Một test pagination có thể tái lập

```text
Seed vào Neo4j (tenant=T-1):
  (createdAtMs=300, orderId=O-1)
  (createdAtMs=300, orderId=O-2)
  (createdAtMs=300, orderId=O-3)
  (createdAtMs=200, orderId=O-4)
  (createdAtMs=100, orderId=O-5)

Request pageSize=2:
  page1 -> [O-1, O-2], nextCursor=(300,O-2)
  page2 -> [O-3, O-4], nextCursor=(200,O-4)
  page3 -> [O-5], nextCursor=null

Assert:
  5 unique order IDs, no duplicates/skips
  stable order createdAtMs DESC, orderId ASC
  each returned row belongs to tenant=T-1
```

Từng page dùng một query có `LIMIT 3` để lookahead. Test phải xác nhận đúng thứ tự tie-break và pointer; nếu muốn consistency qua cập nhật/xóa/chèn, thêm test với watermark/cursor version và nêu rõ những gì không được bảo đảm.

### Tiêu chí PASS/FAIL/INCONCLUSIVE

- **PASS:** invariant rõ ràng được chứng minh (đúng số dòng, không lộ tenant, bounded heap trong kịch bản đo, retry không nhân effect, cleanup hoàn chỉnh).
- **FAIL:** thấy memory tăng không giới hạn, duplicate/skip trái hợp đồng, session leak, query không dùng giới hạn hoặc dữ liệu ngoài quyền.
- **INCONCLUSIVE:** fault injection không mô phỏng đúng lỗi, không đủ dấu vết để biết sink đã ACK chunk hoặc dữ liệu thay đổi giữa các lần đọc mà test không có watermark.

Không chạy full-graph benchmark hay kill leader trên cluster production dùng chung. Một Neo4j container đơn node có thể kiểm tra mapping/pagination/heap; để xác minh routing, bookmark/causal read và failover cần topology đúng.

## 16. Bài tập: xuất đồ thị khách–đơn lớn mà không tràn heap

Một hệ thống Java có:

- MongoDB làm nguồn chuẩn cho `Order` và outbox, Redis làm cache, Cassandra lưu lịch sử theo partition.
- Neo4j nhận projection chứa `Customer`, `Order`, `Product`, `PLACED_BY` và `CONTAINS`.
- Tenant `T-1` có 500.000 Order; một khách cực lớn có 150.000 Order; mỗi Order có nhiều Product relationships.
- API `GET /customers/{id}/orders` trả 20 đơn mới nhất, có next cursor.
- Job `exportOrders(exportId, tenantId)` xuất toàn bộ Order metadata của một tenant, có thể bị gián đoạn và phải resume.
- Một số trường hợp Neo4j projection chậm hơn MongoDB trong vài giây; client có thể ngắt mạng giữa response.

**Yêu cầu:**

1. So sánh bộ nhớ server/client của `RETURN collect(o)` và `RETURN o.orderId, o.status LIMIT 20`. Vì sao fetch size nhỏ không sửa được `collect`?
2. Viết Java với `Driver` singleton, `SessionConfig.withFetchSize(...)`, `session.executeRead`, vòng `hasNext()/next()` và DTO nhỏ. Không trả `Result` ra khỏi callback.
3. Thiết kế keyset pagination theo `createdAtMs DESC, orderId ASC`, với lookahead row và next cursor gắn tenant/filter.
4. Với customer có 150.000 relationships, thử hai query shapes: traversal từ Customer và lookup từ Order có index. Dùng `EXPLAIN/PROFILE` để đo DB hits và sort; không kết luận chỉ từ số DTO trả về.
5. Định nghĩa giới hạn `maxPageSize`, `maxConcurrentExports`, memory budget, query deadline, maximum path length và mức tải có thể chấp nhận.
6. Thiết kế export theo từng page/chunk với `exportId`, watermark, cursor, sink idempotent và checkpoint. Phân tích hai điểm crash: sau sink trước checkpoint và sau checkpoint trước khi client nhận ACK.
7. Đánh giá việc dùng Reactor `Flux` và backpressure: chỉ ra tại sao `collectList()`, unbounded `flatMap` và mở session ngoài subscription có thể làm mất lợi ích.
8. Thiết kế xử lý khi HTTP trả 10 dòng rồi connection đóng, hoặc khi driver timeout ở lần fetch batch thứ ba. Kết quả API có coi thành công không?
9. Viết test timestamp trùng, tenant khác, page có đúng 20 item, result mapping null/sai kiểu, client cancel, replay chunk và graph fan-out.
10. Giải thích vì sao Neo4j streaming không làm MongoDB/Redis/Cassandra commit chung, và làm thế nào xác định sự kiện projection mới nhất qua watermark/event version.

**Gợi ý đối chiếu:**

- **Streaming của Driver** giảm nhu cầu giữ toàn bộ `Result` trong JVM khi đọc từng record; **fetch size** điều chỉnh nhóm pull chứ không giới hạn số records hoặc server-side aggregation.
- **Bounded query/page** là nền tảng cho API web: `MATCH/WHERE` đúng tenant và filter, `ORDER BY` có tie-break, `LIMIT pageSize+1` và cursor ổn định, mapper chỉ nhận scalar DTO.
- **Export lâu** nên chạy theo chunk/checkpoint với sink chống trùng thay vì giữ một transaction qua nhiều giờ; lưu checkpoint **sau** sink xác nhận và chuẩn bị cho replay do crash.
- **Reactive backpressure** cần xuyên toàn pipeline; `Flux` bọc một `List` khổng lồ không phải streaming thật, và cancellation phải giải phóng session/transaction.
- **Query plan** vẫn quan trọng: traversal 1:N, sort và `collect` có thể làm server tốn RAM trước khi Java nhận dòng đầu; test với dữ liệu khách hot chứ không chỉ số trung bình.
- **Consistency** giữa MongoDB nguồn và Neo4j projection là trách nhiệm của event propagation/reconciliation, không phải của `SessionConfig.withFetchSize`.

**Điểm cần nhớ:** để tránh giữ toàn bộ đồ thị trong bộ nhớ, phải kiểm soát **từng lớp** từ Cypher query shape, cardinality, traversal và sort đến Bolt fetch size, cách Java tiêu thụ `Result`, DTO buffers, HTTP/sink và lifecycle transaction. `Result.hasNext()/next()` không đủ nếu query trả một `collect` khổng lồ; `LIMIT` không đủ nếu server phải duyệt cả graph; `Flux` không đủ nếu pipeline dùng `collectList()`. Thiết kế đúng là **đường đọc có giới hạn, cursor ổn định, resource cleanup, checkpoint/idempotency và kiểm chứng bằng benchmark/fault test thực tế**.

