# Thực thi Cypher có tham số và đọc Record

Một service Java nhận `customerId` từ API, tìm khách hàng trong Neo4j và trả danh sách đơn hàng. Cách viết thiếu an toàn là ghép thẳng input vào chuỗi Cypher: khi tên chứa dấu nháy truy vấn có thể lỗi, còn input cố ý có cú pháp Cypher có thể khiến điều kiện bị thay đổi. Cách viết bền vững là **giữ nguyên cấu trúc câu truy vấn, truyền dữ liệu qua parameters**, thực thi trong đúng session/transaction và **ánh xạ `Record`/`Value` sang DTO có kiểm tra kiểu, null và số dòng**.

Đây là chủ đề **“Thực thi Cypher có tham số và đọc Record”** thuộc chương **Java và Neo4j**, module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module hướng dẫn Java truy cập NoSQL document, key–value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j; đồng thời đánh giá thiết kế đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và lỗi. Trong Neo4j, truy vấn graph bằng Cypher hữu ích khi cần đi theo quan hệ, nhưng sự thuận tiện của graph không thay thế **ràng buộc định danh, phân quyền tenant, parameterization, giới hạn kết quả và quản lý transaction**.

Sau bài học, người học có thể:

- Viết Cypher có `$parameter` thay cho ghép chuỗi, hiểu tham số cho giá trị và giới hạn khi muốn động hóa nhãn, tên thuộc tính hoặc cấu trúc truy vấn.
- Tạo và quản lý `Driver`, `Session`, `TransactionContext` đúng vòng đời; phân biệt `executeRead`, `executeWrite` và auto-commit.
- Sử dụng `Result`, `Record`, `Value`; phân biệt `single()`, `list()`, `hasNext()/next()` và kiểm tra cardinality trước khi ánh xạ.
- Ánh xạ số, chuỗi, boolean, null, list, map, thời gian, node/relationship/path sang DTO Java; tránh phụ thuộc thứ tự cột, `toString()` hoặc ID nội bộ.
- Thiết kế query read/write theo `tenantId` và business key; dùng constraint, version và idempotency trong tình huống đồng thời/retry.
- Xử lý pagination, batch với `UNWIND`, timeout, kết quả ghi chưa rõ, kiểm thử integration và tối ưu query plan.

## 1. Từ Cypher đến DTO: đường đi của dữ liệu

Với Neo4j Java Driver 5.x/6.x theo API sync thông dụng, luồng đọc có thể hình dung:

```text
HTTP / service input
  |
  +-- Validate business ID, tenant, cursor, limit
  |
  v
Cypher text cố định + parameters (Map / Value)
  |
  v
Driver (tồn tại lâu dài) -> Session (mỗi đơn vị công việc)
  |
  +-- executeRead(tx -> tx.run(query, params))
  |
  v
Result: luồng các Record
  |
  +-- Record.get("alias"): Value
  +-- Kiểm tra null / kiểu / cardinality
  |
  v
DTO/domain view -> API response
```

Một số tầng dễ nhầm:

| Thành phần | Vai trò | Không nên hiểu là |
| --- | --- | --- |
| `Driver` | Quản lý pool, routing, cấu hình kết nối, xác thực | Một object mới tạo cho từng query |
| `Session` | Ngữ cảnh làm việc theo database/routing/bookmarks | Một transaction mặc định bao mọi request khác |
| `TransactionContext` | Thực thi nhóm câu lệnh trong transaction function | Kết nối độc lập đến MongoDB/Redis/Cassandra |
| `Result` | Kết quả có thể được tiêu thụ dần từ Cypher | Một `List<Record>` đã load hết vào RAM ngay lập tức |
| `Record` | Một dòng kết quả gồm các cột được trả | Node hay relationship tự động |
| `Value` | Giá trị có kiểu trong một cột | Luôn là `String` hoặc luôn có dữ liệu |
| DTO | Hợp đồng đầu ra ứng dụng | Phụ thuộc vào ID nội bộ, hình dạng graph không kiểm soát |

`Record` là **một dòng của kết quả**, không nhất thiết tương đương một node. Với `RETURN c.customerId AS customerId, count(o) AS orderCount`, một record có hai cột scalar. Với `RETURN c, r, o`, một record chứa các giá trị graph. Một query có thể trả **không dòng, một dòng hoặc nhiều dòng**; repository phải diễn đạt rõ kỳ vọng.

## 2. Cypher parameters: dữ liệu và cú pháp là hai thứ khác nhau

### 2.1. Cách viết sai: nối input vào truy vấn

```java
// KHÔNG dùng: input được đưa trực tiếp vào mã Cypher.
String query = "MATCH (c:Customer {customerId: '" +
    untrustedCustomerId + "'}) RETURN c";
var result = session.run(query);
```

Một giá trị chứa dấu `'` có thể làm câu lệnh sai cú pháp. Nguy hiểm hơn, nếu đầu vào nằm ở vị trí không được kiểm soát, attacker có thể thay đổi biểu thức/điều kiện của truy vấn. Không giải quyết bằng cách tự replace dấu nháy đơn: phải **tách giá trị dữ liệu khỏi chuỗi lệnh**.

### 2.2. Cách viết đúng: placeholder và binding

```cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
RETURN
  c.customerId AS customerId,
  c.displayName AS displayName;
```

Java:

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class SafeCustomerQuery {
    private final Driver driver;
    private final String database;

    public SafeCustomerQuery(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public String findName(String authorizedTenant, String customerId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    "MATCH (c:Customer {" +
                    " tenantId: $tenantId, customerId: $customerId }) " +
                    "RETURN c.displayName AS displayName",
                    Map.of(
                        "tenantId", authorizedTenant,
                        "customerId", customerId
                    )
                );
                if (!result.hasNext()) {
                    return null;
                }
                String name = result.next()
                    .get("displayName").asString();
                if (result.hasNext()) {
                    throw new IllegalStateException(
                        "Business key did not identify a unique customer");
                }
                return name;
            });
        }
    }
}
```

Ví dụ giả định tenant và ID đã được validate; `Map.of` không chấp nhận null. Trong production, lấy `authorizedTenant` từ **ngữ cảnh xác thực** chứ không tin một tham số tenant do người gọi tùy ý cung cấp. Query phải có index/unique constraint phù hợp với bộ khóa `(tenantId, customerId)`. Nếu `displayName` có thể null, `asString()` không phải mapper an toàn: cần kiểm tra `Value.isNull()` và quyết định fallback/DTO nullable. Những chủ đề này được xử lý bên dưới.

### Vì sao parameters giúp an toàn hơn?

- Cypher text mô tả **cấu trúc**: MATCH node/relationship, WHERE, RETURN, ORDER BY.
- `$tenantId`, `$customerId` mang **giá trị**, không phải đoạn Cypher cần phân tích cú pháp.
- Driver gửi giá trị theo các kiểu được Neo4j hỗ trợ, không yêu cầu Java escape chuỗi bằng tay.
- Một query shape ổn định có lợi cho việc quản lý plan/query cache trong phạm vi server hỗ trợ.

**Parameterization không thay thế authorization**. Query có tham số đúng nhưng không giới hạn tenant vẫn có thể đọc dữ liệu khách khác. Parameterization cũng không giúp một phép duyệt graph không có giới hạn trở nên rẻ.

## 3. Kiểu tham số: string, number, boolean, list, map, null và thời gian

Neo4j Java Driver chuyển các giá trị Java được hỗ trợ thành Cypher values. Ví dụ:

```java
import java.time.ZonedDateTime;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

Map<String, Object> params = new HashMap<>();
params.put("tenantId", "T-1");
params.put("active", true);
params.put("minVersion", 7L);
params.put("customerIds", List.of("C-9", "C-10"));
params.put("cutoff", ZonedDateTime.now());
params.put("optionalNote", null);
params.put("criteria", Map.of("source", "crm"));
```

Các value types hữu ích là string, boolean, integer, floating-point, list, map và temporal types. Không tùy tiện truyền entity Java phức tạp như một property của node: **parameter có thể là map/list**, nhưng **Neo4j node/relationship properties** có những ràng buộc loại dữ liệu được phép lưu; không phải mọi map lồng nhau đều có thể đặt nguyên vào property.

### `Map.of(...)` và giá trị null

`Map.of(...)` trong Java từ chối cả key lẫn value null. Nếu field tùy chọn:

```java
Map<String, Object> params = new HashMap<>();
params.put("tenantId", tenantId);
params.put("customerId", customerId);
params.put("note", noteOrNull);
```

Trong Cypher:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
SET c.note = $note
RETURN c.customerId AS customerId;
```

Việc đặt property thành `null` thường tương đương **xóa property** trong Cypher. Không đồng nhất “không gửi field” với “gửi field null” trong API PATCH. Nếu cần phân biệt *missing* và *explicitly clear*, hãy đưa thêm một cờ chỉ thị có validate hoặc dựng query shape theo whitelist, thay vì để một null mặc định xóa dữ liệu.

### Bảo vệ kiểu số

Cypher integer thường được ánh xạ với `long` ở Java. Không dùng `int` mặc định cho số tiền tính theo đơn vị nhỏ hoặc ID có thể vượt 32-bit. Với các giá trị có yêu cầu độ chính xác thập phân, **không** coi floating point là loại dữ liệu tiền tệ chính xác; dùng integer minor units/scale được định nghĩa hoặc một mô hình lưu phù hợp. `asLong()` không nên gọi nếu dữ liệu thực tế là string chỉ “trông giống số”.

### Danh sách làm tham số

```cypher
MATCH (c:Customer)
WHERE c.tenantId = $tenantId
  AND c.customerId IN $customerIds
RETURN c.customerId AS customerId;
```

`$customerIds` là danh sách giá trị, không phải chuỗi sinh từ `"'C-9','C-10'"`. Giới hạn độ dài list ngay tại API: gửi hàng chục nghìn business IDs vào một query có thể tạo fan-out, memory và latency không chấp nhận được.

## 4. Những thành phần không nên coi là tham số dữ liệu

Parameters rất thích hợp cho **giá trị** trong `WHERE`, `SET`, `LIMIT`, `SKIP` và các biểu thức được phép. Nhưng không thể xem parameter như một cách chung để thay thế **mọi mảnh cú pháp** của Cypher.

**Sai về ý định:**

```cypher
// $orderField là một giá trị, không phải tên cột được chèn vào cú pháp.
MATCH (o:Order {tenantId: $tenantId})
RETURN o
ORDER BY $orderField;
```

Đặt `$orderField="createdAt"` không làm truy vấn tương đương `ORDER BY o.createdAt`: parameter ở đây là một giá trị, không tự biến thành biểu thức property access.

### Whitelist query shapes khi sort/filter động

Ví dụ Java:

```java
String orderBy = switch (requestedSort) {
    case "createdAt" -> "o.createdAt DESC, o.orderId ASC";
    case "total" -> "o.totalMinor DESC, o.orderId ASC";
    default -> throw new IllegalArgumentException("Unsupported sort");
};

String cypher =
    "MATCH (o:Order {tenantId: $tenantId}) " +
    "RETURN o.orderId AS orderId, o.status AS status " +
    "ORDER BY " + orderBy + " LIMIT $limit";
```

Ở đây, `orderBy` chỉ được chọn từ **các chuỗi hằng do server kiểm soát**; user input không được ghép trực tiếp thành Cypher fragment. Vẫn phải có index/plan phù hợp và giới hạn scope của danh sách. Một số phiên bản Neo4j hỗ trợ các dạng **dynamic labels/types** với cú pháp riêng; hỗ trợ và khả năng tận dụng index phụ thuộc phiên bản. Không tự giả định `MATCH (n:$label)` là cách tham số hóa label hợp lệ cho mọi deployment.

Ngoài ra, không ghép tên database, label, relationship type hoặc tên property do user truyền mà không whitelist/escape theo quy tắc của phiên bản. Nếu cần đa loại entity động, nên có tập query shapes được định nghĩa trước, dễ kiểm tra quyền hơn một query generator tùy ý.

## 5. Khởi tạo Driver một lần, Session theo đơn vị công việc

Đối với Neo4j Java Driver, `Driver` thường là đối tượng **sống lâu**, quản lý kết nối và routing. `Session` dùng cho một đơn vị công việc và không được chia sẻ đồng thời giữa các request/thread tùy ý.

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jConnectionFactory {
    public static Driver open(
            String uri, String username, String password) {
        if (uri == null || uri.isBlank()) {
            throw new IllegalArgumentException("NEO4J_URI is required");
        }
        Driver driver = GraphDatabase.driver(
            uri, AuthTokens.basic(username, password));

        try {
            driver.verifyConnectivity();
            return driver;
        } catch (RuntimeException exception) {
            driver.close();
            throw exception;
        }
    }
}
```

Dịch vụ Spring có thể đăng ký `Driver` làm singleton bean với shutdown hook/destroy method. Không ghi credential hoặc URI chứa secret vào log, không hardcode mật khẩu. URI `neo4j://` thường dùng routing phù hợp cluster, còn `bolt://` thường hướng tới direct connection; chọn scheme/TLS theo hướng dẫn deployment thay vì suy từ tên gọi. `verifyConnectivity()` là một smoke check, không chứng minh mọi query đọc/ghi và quyền database đều hợp lệ.

### Session theo database và access mode

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

public final class Neo4jSessionExamples {
    private final Driver driver;
    private final String database;

    public Neo4jSessionExamples(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public long countOrders(String authorizedTenant) {
        SessionConfig config = SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> tx.run(
                "MATCH (o:Order {tenantId: $tenantId}) " +
                "RETURN count(o) AS total",
                Map.of("tenantId", authorizedTenant)
            ).single().get("total").asLong());
        }
    }
}
```

Ví dụ sử dụng `Map.of(...)` và đã khai báo import tương ứng. Bài học trình bày các khối mã tách biệt để làm rõ API; khi đưa vào dự án cần gộp import và thành phần theo class thực tế.

`withDefaultAccessMode(READ)` là hint/routing cho session phù hợp cluster/driver, **không phải cơ chế phân quyền**. Đọc hoặc ghi cuối cùng vẫn phải dùng account privileges, tenant filters và transaction mode đúng.

### Không giữ Session toàn ứng dụng

`Driver` có thể được tái sử dụng để xử lý nhiều request. `Session` thì nên tạo theo mỗi đơn vị công việc, đóng bằng try-with-resources. Không giữ một `Session` singleton rồi cho nhiều HTTP request thực hiện song song, cũng không trả về một `Result` còn phụ thuộc session đã đóng.

## 6. Result và Record: hiểu số dòng trước khi ánh xạ

Một query Cypher có thể trả:

- Không dòng: entity không tồn tại, không thỏa filter hoặc thiếu quyền theo chính sách.
- Một dòng: lookup bằng business key duy nhất, hoặc aggregation `count(...)`.
- Nhiều dòng: liệt kê danh sách node/relationship/path.

`Result` là đối tượng truy cập luồng kết quả, còn `Record` là **một hàng** với các cột có tên. Đừng chọn mapper chỉ vì “trong dữ liệu mẫu hiện có một dòng”.

### `single()`, `hasNext()/next()` và `list()`

| API | Ý nghĩa thực dụng | Rủi ro nếu dùng sai |
| --- | --- | --- |
| `result.single()` | Yêu cầu đúng **một** record; nếu không đúng sẽ phát sinh lỗi theo driver | Không phù hợp lookup optional hoặc danh sách |
| `result.hasNext()` / `result.next()` | Tiêu thụ dần, có thể phát hiện không có dữ liệu | Quên kiểm tra dòng thứ hai khi kỳ vọng unique |
| `result.list(mapper)` | Nạp toàn bộ records còn lại vào một Java list và map | Tốn memory nếu query không giới hạn |
| `result.consume()` | Tiêu thụ hết và trả query summary | Không biến execution summary thành chứng minh business write đã commit |
| `result.keys()` | Tên các cột kết quả theo thứ tự | Không nên thiết kế API phụ thuộc vào vị trí cột |
| `record.get("alias")` | Lấy một cột theo alias | Alias phải ổn định và đúng chính tả |
| `record.get(index)` | Lấy cột theo vị trí | Dễ hỏng khi thay đổi thứ tự RETURN |

### Lookup optional: kiểm tra đúng 0 hoặc 1

```java
import java.util.Map;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;

public static String optionalCustomerName(
        org.neo4j.driver.TransactionContext tx,
        String tenantId, String customerId) {

    Result result = tx.run(
        "MATCH (c:Customer {" +
        " tenantId: $tenantId, customerId: $customerId }) " +
        "RETURN c.displayName AS displayName",
        Map.of("tenantId", tenantId, "customerId", customerId)
    );

    if (!result.hasNext()) {
        return null;
    }
    Record row = result.next();

    if (result.hasNext()) {
        throw new IllegalStateException(
            "Duplicate business key; verify unique constraint");
    }

    var name = row.get("displayName");
    return name.isNull() ? null : name.asString();
}
```

Trả `null` trong snippet là để minh họa optional value. Ở tầng domain, thường nên trả `Optional<CustomerView>` hoặc một kiểu kết quả phân biệt `NOT_FOUND` và `FOUND_WITH_NULL_PROPERTY`. Ngoài ra, trong đồ thị nhiều tenant, phải xem một kết quả 0 dòng có nghĩa **không tồn tại trong scope caller**; không được tự tiết lộ entity của tenant khác thông qua thông báo lỗi.

### `single()` khi query luôn có một dòng

```cypher
MATCH (o:Order {tenantId: $tenantId})
RETURN count(o) AS orderCount;
```

Aggregation `count(o)` không có grouping trả một record với số đếm (kể cả 0). Khi đó `result.single().get("orderCount").asLong()` phù hợp về mặt cardinality. Nhưng một truy vấn `MATCH ... RETURN o` có thể trả nhiều dòng, và `single()` khi đó là lựa chọn sai.

## 7. Value: kiểm tra kiểu và null trước khi chuyển sang Java

Một `Record` chứa các `Value` của Neo4j. Các phương thức thường dùng gồm:

| Cypher/Neo4j value | Java Driver API | Lưu ý |
| --- | --- | --- |
| String | `asString()` | Không tự xử lý null; giá trị cần đúng kiểu |
| Integer | `asLong()`, đôi khi `asInt()` | Chú ý tràn 32-bit |
| Float | `asDouble()` | Không mặc định thích hợp cho tiền tệ |
| Boolean | `asBoolean()` | Phân biệt null và false |
| List | `asList()` hoặc `asList(mapper)` | Kiểm tra số lượng, kiểu phần tử và memory |
| Map | `asMap()` | Giá trị trả về có thể lồng, kiểu không đồng nhất |
| Node | `asNode()` | Property graph, ID nội bộ không phải business ID |
| Relationship | `asRelationship()` | Loại quan hệ, properties, endpoints |
| Path | `asPath()` | Có thể rất dài; cần hạn chế path length |
| Date/time | `asLocalDate()`, `asLocalDateTime()`, `asZonedDateTime()` theo type | Không biến mọi datetime thành UTC string thiếu timezone |

### Phân biệt null và giá trị mặc định

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;

public record CustomerRow(
    String customerId,
    String displayName,
    Long lastPurchaseMinor
) {
    public static CustomerRow from(Record row) {
        Value id = row.get("customerId");
        Value name = row.get("displayName");
        Value amount = row.get("lastPurchaseMinor");

        if (id.isNull()) {
            throw new IllegalStateException("Missing customer business ID");
        }

        return new CustomerRow(
            id.asString(),
            name.isNull() ? null : name.asString(),
            amount.isNull() ? null : amount.asLong()
        );
    }
}
```

Trong ví dụ, `Long` nullable có ý nghĩa **không có giá trị ghi nhận**; `0L` là một giá trị thật. Đừng dùng `asLong(0L)` cho mọi trường nullable nếu điều đó làm mất sự khác biệt giữa “chưa có giao dịch” và “tổng bằng 0”.

Nếu một alias không được truy vấn trả về, `row.get("alias")` và phương thức đọc tiếp theo có thể tạo lỗi khác tùy API/driver; thiết kế query với alias tường minh, test mapper tương ứng, không nuốt mọi lỗi mapping rồi trả `null`.

### Dùng alias rõ ràng

**Nên:**

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
RETURN
  o.orderId AS orderId,
  o.status AS status,
  o.version AS version,
  o.totalMinor AS totalMinor;
```

**Tránh** phụ thuộc cột tên `o.status` hoặc cấu trúc `RETURN o` cho một DTO vốn chỉ cần bốn trường. Alias đơn giản và ổn định giúp mapper dễ test, dễ phiên bản hóa; trả đúng trường cần thiết cũng giảm bề mặt lộ dữ liệu.

## 8. Một repository đọc hoàn chỉnh với DTO và business key

Ví dụ này sử dụng Java 17+ record và API sync của Neo4j Java Driver. Trong schema dự kiến có constraint:

```cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

Một repository:

```java
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

import org.neo4j.driver.AccessMode;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderReader {
    private final Driver driver;
    private final String database;

    public Neo4jOrderReader(Driver driver, String database) {
        this.driver = Objects.requireNonNull(driver);
        this.database = Objects.requireNonNull(database);
    }

    public Optional<OrderView> findOne(
            String authorizedTenant, String orderId) {
        requireKey(authorizedTenant, "tenantId");
        requireKey(orderId, "orderId");

        SessionConfig config = SessionConfig.builder()
            .withDatabase(database)
            .withDefaultAccessMode(AccessMode.READ)
            .build();

        try (Session session = driver.session(config)) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                    "MATCH (o:Order {" +
                    " tenantId: $tenantId, orderId: $orderId }) " +
                    "RETURN o.orderId AS orderId, " +
                    " o.status AS status, o.version AS version, " +
                    " o.totalMinor AS totalMinor",
                    Map.of(
                        "tenantId", authorizedTenant,
                        "orderId", orderId
                    )
                );

                if (!result.hasNext()) return Optional.empty();
                Record row = result.next();

                if (result.hasNext()) {
                    throw new IllegalStateException(
                        "Multiple orders for one business key");
                }
                return Optional.of(new OrderView(
                    row.get("orderId").asString(),
                    row.get("status").asString(),
                    row.get("version").asLong(),
                    row.get("totalMinor").asLong()
                ));
            });
        }
    }

    private static void requireKey(String v, String name) {
        if (v == null || v.isBlank()) {
            throw new IllegalArgumentException(name + " is required");
        }
    }

    public record OrderView(
        String orderId, String status, long version, long totalMinor
    ) {}
}
```

**Giới hạn minh họa:** đoạn mã giả định những trường trả về là bắt buộc và lưu đúng kiểu. Production cần kiểm tra account privileges, quyền tenant ở service, schema version, null fields, hành vi khi database không truy cập được và format lỗi ở API. `totalMinor` dùng integer số tiền nhỏ nhất, tránh làm tròn floating point.

Nếu nguồn chuẩn của Order nằm trong MongoDB và Neo4j chỉ là graph projection, method phải được đặt tên/thiết kế phù hợp contract **độ mới**: `findOne` ở graph có thể không phản ánh trạng thái vừa cập nhật trong MongoDB. Không suy từ việc truy vấn có tham số là dữ liệu luôn nhất quán giữa các kho.

## 9. Trả danh sách Record: giới hạn kết quả, thứ tự và traversal

Truy vấn graph có thể trả rất nhiều dòng khi một customer liên kết với hàng chục nghìn order. Đừng `list()` toàn bộ mà không giới hạn.

Ví dụ lấy tối đa 20 đơn gần nhất:

```cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN
  o.orderId AS orderId,
  o.status AS status,
  o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.orderId ASC
LIMIT $limit;
```

Việc kiểm tra tenant **ở cả Customer và Order** giúp tránh trả quan hệ bắc cầu nhầm tenant. Đó vẫn chưa thay thế authorization của caller; backend phải suy ra `tenantId` hợp lệ từ identity của request.

Java:

```java
import java.util.List;
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jCustomerOrdersReader {
    private final Driver driver;
    private final String database;

    public Neo4jCustomerOrdersReader(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public List<OrderPreview> latest(
            String authorizedTenant, String customerId, int requestedLimit) {
        int limit = Math.max(1, Math.min(requestedLimit, 100));

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeRead(tx ->
                tx.run(
                    "MATCH (c:Customer {" +
                    " tenantId: $tenantId, customerId: $customerId }) " +
                    "MATCH (o:Order)-[:PLACED_BY]->(c) " +
                    "WHERE o.tenantId = $tenantId " +
                    "RETURN o.orderId AS orderId, o.status AS status " +
                    "ORDER BY o.createdAt DESC, o.orderId ASC " +
                    "LIMIT $limit",
                    Map.of("tenantId", authorizedTenant,
                           "customerId", customerId, "limit", limit)
                ).list(row -> new OrderPreview(
                    row.get("orderId").asString(),
                    row.get("status").asString()
                ))
            );
        }
    }

    public record OrderPreview(String orderId, String status) {}
}
```

`limit` là tham số giá trị nguyên. Mã trả một list được giới hạn theo `LIMIT`, không trả `Result` còn đang mở sau khi session đóng. Tuy nhiên, nếu có **nhiều relationship `PLACED_BY` trùng** tới cùng Order, query có thể trả order trùng. Nếu invariant yêu cầu một kết quả mỗi order, sửa mô hình quan hệ/constraint hoặc dùng `DISTINCT` có cân nhắc chi phí và kiểm tra ngữ nghĩa.

### Vì sao OFFSET/SKIP lớn có thể đắt?

`SKIP $offset LIMIT $limit` có thể buộc server duyệt và loại nhiều row trước khi trả trang sâu, nhất là khi traversal/sort phức tạp. Với danh sách lớn, **keyset/cursor pagination** theo cặp `(createdAt, orderId)` có thể hiệu quả hơn nếu query shape và plan hỗ trợ. Cursor phải gắn với tenant, filter, order, giới hạn và có bảo vệ chống chỉnh sửa; không mặc định nhiều trang đọc ở các thời điểm khác nhau là một snapshot bất biến.

### LIMIT không sửa traversal không có giới hạn

Một query như `MATCH p=(a)-[*]->(b) RETURN p LIMIT 20` có thể phải khám phá rất nhiều path trước khi chọn 20. Hạn chế số hop, loại relationship, điểm bắt đầu có index, direction và cardinality trước khi dựa vào `LIMIT`. Không cho client tự chỉ định độ dài path không giới hạn trong query generator.

## 10. Ánh xạ list, map, Node, Relationship và Path

### 10.1. List scalar

Cypher:

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
OPTIONAL MATCH (o:Order)-[:PLACED_BY]->(c)
WHERE o.tenantId = $tenantId
RETURN
  c.customerId AS customerId,
  collect(DISTINCT o.orderId) AS orderIds;
```

Java:

```java
import java.util.List;
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;

Record row = result.single(); // Trong callback còn mở Result/transaction.
List<String> orderIds = row.get("orderIds").asList(Value::asString);
```

Đây là snippet minh họa trong một transaction đang hoạt động, có biến `result` phù hợp; không phải một class Java tự chạy riêng. `collect` có thể tạo **list khổng lồ** khi khách có hàng trăm nghìn đơn: chỉ dùng khi kích thước được giới hạn, còn lại phân trang rows và xử lý luồng theo chính sách backpressure. Với `OPTIONAL MATCH` không tìm được Order, `collect` thường loại null; kiểm tra đúng behavior của query thực tế.

### 10.2. Map projection

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
RETURN
  c {
    .customerId,
    .displayName,
    .tier
  } AS customer;
```

`row.get("customer").asMap()` trả về map các value được chuyển sang kiểu Java tương ứng. Nếu muốn domain DTO có type safety, dùng key cụ thể và kiểm tra type/null thay vì gửi toàn map thô ra API. Map projection là dữ liệu kết quả, không phải object entity Spring/JPA tự quản lý.

### 10.3. Trả Node và Relationship

```cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
MATCH (o:Order)-[r:PLACED_BY]->(c)
RETURN o AS orderNode, r AS link, c AS customerNode
LIMIT 1;
```

Java bên trong callback:

```java
import org.neo4j.driver.Record;
import org.neo4j.driver.types.Node;
import org.neo4j.driver.types.Relationship;

Record row = result.single();
Node customer = row.get("customerNode").asNode();
Relationship relation = row.get("link").asRelationship();

String businessId = customer.get("customerId").asString();
String relationType = relation.type();
```

`Node`/`Relationship` có property access và ID phần tử của Neo4j. **Không sử dụng `id(n)`/`elementId(n)` làm business key bền vững** trao đổi với MongoDB, Redis hoặc dịch vụ khác; dùng các property định danh nghiệp vụ ổn định, ví dụ `(tenantId, customerId)`. Trường hợp dùng nhiều label và relationship types động, phải whitelist để tránh vượt quyền hoặc truy vấn bất ngờ.

### 10.4. Path

```cypher
MATCH p = (c:Customer {tenantId: $tenantId, customerId: $customerId})
          -[:FOLLOWS*1..3]->(other:Customer)
WHERE other.tenantId = $tenantId
RETURN p AS path
LIMIT 10;
```

Có thể gọi `row.get("path").asPath()` rồi duyệt nodes/relationships theo Neo4j Java Driver. Không trả toàn bộ path có properties nhạy cảm trực tiếp ra HTTP. Path có thể chứa node/cạnh thuộc những tenant trung gian khác dù **hai đầu mút** đều cùng tenant; nếu business yêu cầu isolation nghiêm ngặt, phải hạn chế và kiểm tra **toàn bộ đường đi** hoặc thiết kế graph sao cho cross-tenant edges không thể xuất hiện ngoài policy.

## 11. Thời gian và các kiểu đặc biệt: kiểm soát timezone và dữ liệu rỗng

Cypher hỗ trợ nhiều loại temporal: `date`, `localdatetime`, `datetime`, `time`, `duration`, v.v. Java Driver trả type tương ứng chứ không phải luôn string ISO.

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
RETURN
  o.createdAt AS createdAt,
  date(o.createdAt) AS createdDate;
```

Java minh họa khi `createdAt` được lưu là Neo4j `DateTime`:

```java
import java.time.LocalDate;
import java.time.ZonedDateTime;
import org.neo4j.driver.Record;
import org.neo4j.driver.Value;

public static ZonedDateTime readCreatedAt(Record row) {
    Value value = row.get("createdAt");
    if (value.isNull()) {
        throw new IllegalStateException("createdAt is required");
    }
    return value.asZonedDateTime();
}
```

Nếu dữ liệu gốc dùng `localdatetime`, cần `asLocalDateTime()`. Không gắn UTC tùy ý cho một local timestamp không chứa timezone. Nếu dùng `datetime()`, định nghĩa rõ timestamp mang offset/zone nào và cách so sánh giữa các service. Với một field lưu kiểu string từ dữ liệu legacy, `asZonedDateTime()` không phải phép parse string tự động; cần migration hoặc parse có validation.

Neo4j còn có spatial point types. Chúng chỉ nên được đưa vào DTO sau khi xác định CRS, tọa độ và quy ước serialization; đừng coi một point là map `lat/long` bất kỳ rồi bỏ qua CRS.

## 12. Ghi Cypher có tham số: MERGE, optimistic update và xử lý Record

Một update quan trọng cần bảo vệ **business key + expectedVersion** thay vì đọc rồi ghi từ hai request độc lập.

### 12.1. Conditional update

```cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
WHERE o.status = $expectedStatus
  AND o.version = $expectedVersion
SET
  o.status = $newStatus,
  o.version = o.version + 1,
  o.updatedAt = datetime()
RETURN
  o.orderId AS orderId,
  o.status AS status,
  o.version AS newVersion;
```

Java:

```java
import java.util.Map;
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderStateWriter {
    private final Driver driver;
    private final String database;

    public Neo4jOrderStateWriter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public Optional<TransitionReceipt> tryAdvance(
            String tenantId, String orderId,
            String expectedStatus, long expectedVersion,
            String newStatus) {
        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                var result = tx.run(
                    "MATCH (o:Order {" +
                    " tenantId: $tenantId, orderId: $orderId }) " +
                    "WHERE o.status = $expectedStatus " +
                    "AND o.version = $expectedVersion " +
                    "SET o.status = $newStatus, " +
                    "o.version = o.version + 1, " +
                    "o.updatedAt = datetime() " +
                    "RETURN o.orderId AS orderId, " +
                    "o.status AS status, o.version AS newVersion",
                    Map.of(
                        "tenantId", tenantId,
                        "orderId", orderId,
                        "expectedStatus", expectedStatus,
                        "expectedVersion", expectedVersion,
                        "newStatus", newStatus
                    )
                );
                if (!result.hasNext()) return Optional.empty();
                Record row = result.single();
                return Optional.of(new TransitionReceipt(
                    row.get("orderId").asString(),
                    row.get("status").asString(),
                    row.get("newVersion").asLong()
                ));
            });
        }
    }

    public record TransitionReceipt(
        String orderId, String status, long newVersion
    ) {}
}
```

`Optional.empty()` ở đây chỉ biểu diễn **không có dòng được update**: có thể không tồn tại order, sai tenant, sai trạng thái hoặc version conflict. Application cần phân loại theo hợp đồng API và quyền caller. Các input string phải được validate trước `Map.of` và trước khi dùng làm khóa. Trong ví dụ, business transition nào được phép phải được kiểm tra ở tầng domain, không cho client chọn tùy ý `newStatus`.

### 12.2. Tạo node idempotent bằng MERGE và constraint

```cypher
CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

```cypher
MERGE (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
ON CREATE SET
  o.status = $initialStatus,
  o.version = 1,
  o.createdAt = datetime()
RETURN o.orderId AS orderId, o.version AS version;
```

`MERGE` nên dựa vào **khóa bất biến**; không đưa `status` hay `displayName` vào pattern định danh. Unique constraint bảo vệ cạnh tranh tạo node cùng business key. Nó **không** tự kiểm tra payload khác nhau hoặc bảo vệ hai request có cùng operation ID nhưng ý định khác. Nếu cần exactly-once business effect, cần idempotency marker và kiểm tra payload/version trong một transaction phù hợp.

### 12.3. Đừng dùng query summary thay cho outcome nghiệp vụ

`ResultSummary.counters()` có thể cho biết các dạng thay đổi graph (nodes created, properties set...). Nhưng **không** đủ để xác định vì sao `MATCH` không tìm được node; hoặc chứng minh transaction đã commit nếu mới chỉ gọi `consume()` trong callback và commit chưa hoàn tất. Đường ghi quan trọng nên trả **Record receipt** có business key/version hoặc kiểu kết quả hợp đồng.

## 13. executeRead, executeWrite, auto-commit và transaction retries

Neo4j Java Driver có hai kiểu thường dùng:

- **Managed transaction**: `session.executeRead(tx -> ...)` và `session.executeWrite(tx -> ...)`. Driver quản lý begin/commit, có thể retry transaction function trong một số transient failure theo policy.
- **Auto-commit transaction**: gọi `session.run(query, params)` trực tiếp. Thích hợp cho thao tác đơn giản trong những trường hợp được thiết kế, nhưng cần đảm bảo consume result và hiểu commit/error behavior.

### Tại sao nên ánh xạ DTO ngay trong transaction callback?

```java
try (Session session = driver.session(
        SessionConfig.forDatabase(database))) {
    return session.executeRead(tx -> {
        return tx.run(
            "MATCH (o:Order {tenantId: $tenantId}) " +
            "RETURN o.orderId AS orderId LIMIT $limit",
            Map.of("tenantId", tenantId, "limit", 50)
        ).list(row -> row.get("orderId").asString());
    });
}
```

Đoạn snippet đặt trong một method có `driver`, `database`, `tenantId` và kiểu trả phù hợp. Nó trả `List<String>` đã ánh xạ **trước khi transaction/session đóng**.

Không làm như sau:

```java
// SAI về lifecycle: Result có thể còn phụ thuộc tx/session đã đóng.
Result queryOrders() {
    try (Session session = driver.session()) {
        return session.executeRead(tx ->
            tx.run("MATCH (o:Order) RETURN o LIMIT 100"));
    }
}
```

Một `Result` còn streaming không nên vượt ranh giới transaction đã kết thúc; code này còn không hạn chế tenant. Hãy trả DTO/list/paged response, hoặc dùng cơ chế stream/reactive được quản lý vòng đời rõ ràng theo API tương ứng.

### Transaction callback có thể được gọi lại

Ví dụ sai:

```java
session.executeWrite(tx -> {
    tx.run("MERGE (o:Order {orderId: $id})",
        Map.of("id", orderId)).consume();

    paymentGateway.charge(card, amount); // Side effect ngoài Neo4j!
    return null;
});
```

Khi driver retry callback do một lỗi transient, `paymentGateway.charge(...)` có thể chạy lại. Đồng thời Neo4j transaction không thể rollback lệnh thu tiền ở gateway. Hãy gọi hệ thống ngoài **ngoài callback** theo một protocol nghiệp vụ có idempotency/outbox/saga, không đặt side effect không idempotent bên trong transaction function.

### Timeout không chứng minh write chưa ghi

```text
T0  Java gửi Cypher update.
T1  Neo4j áp dụng thay đổi và xử lý commit.
T2  Phản hồi bị mất / network timeout.
T3  Java thấy exception.
T4  Client có thể không biết commit đã thành công hay chưa.
```

Nếu retry `CREATE (:OrderPaidEvent {...})` với ID mới, có thể tạo trùng sự kiện. Cần stable `operationId`, business key unique, record marker và đối soát khi commit outcome không rõ. Một query read-only có thể retry dễ hơn, nhưng vẫn cần deadline/backoff và bảo vệ cluster khỏi retry storm.

### Causal consistency

Trong Neo4j cluster, dùng transaction/bookmarks theo semantics Java Driver để phục vụ yêu cầu **read-your-writes** khi chuyển node/session. Chỉ tham số hóa Cypher không đảm bảo replica vừa đọc đã có thay đổi từ một writer khác. Nếu đọc sau ghi ở instance khác, cần protocol truyền bookmark hoặc minimum version hợp lệ theo kiến trúc, không mặc định read routing luôn thấy bản mới.

## 14. UNWIND: truyền batch dữ liệu qua một tham số thay vì N query

Khi nhận một nhóm event/order nhỏ, gửi từng query theo vòng lặp có thể tạo N round-trips. Cypher `UNWIND` giúp chuyển một list parameter thành nhiều dòng pipeline:

```cypher
UNWIND $orders AS row
MERGE (o:Order {
  tenantId: row.tenantId,
  orderId: row.orderId
})
ON CREATE SET
  o.createdAt = datetime(),
  o.status = row.status,
  o.version = row.version
RETURN o.orderId AS orderId;
```

Java:

```java
import java.util.List;
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jOrderBatchWriter {
    private final Driver driver;
    private final String database;

    public Neo4jOrderBatchWriter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public List<String> createMissing(
            List<Map<String, Object>> validatedRows) {
        if (validatedRows.size() > 500) {
            throw new IllegalArgumentException("Batch too large");
        }

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx ->
                tx.run(
                    "UNWIND $orders AS row " +
                    "MERGE (o:Order {" +
                    " tenantId: row.tenantId, orderId: row.orderId }) " +
                    "ON CREATE SET o.status = row.status, " +
                    "o.version = row.version, o.createdAt = datetime() " +
                    "RETURN o.orderId AS orderId",
                    Map.of("orders", validatedRows)
                ).list(r -> r.get("orderId").asString())
            );
        }
    }
}
```

`validatedRows` là dữ liệu đã được xác thực từ service; mỗi row phải có business keys hợp lệ, không null và không thuộc tenant ngoài quyền. List phải được giới hạn trước khi cấp phát; 500 chỉ là **ngưỡng minh họa**, không phải giới hạn chuẩn Neo4j. Với các operation có side effects, batch không tự cung cấp idempotency theo event ID hoặc exactly-once; cần schema và protocol.

**Điều cần tránh:** một batch rất lớn có thể dùng nhiều bộ nhớ, giữ transaction lâu và làm tăng contention. Nếu cần triệu records, hãy chia chunk có checkpoint và quan sát kết quả từng chunk. Nếu toàn batch phải all-or-nothing, kiểm chứng giới hạn transaction; nếu không, định nghĩa rõ partial completion và reconciliation.

### Duplicate keys ngay trong batch

Nếu `$orders` có hai row cùng `(tenantId, orderId)` nhưng khác `status`, `MERGE` sẽ match cùng node; `ON CREATE SET` chỉ xảy ra khi mới tạo, còn bản nào thắng hoặc bị bỏ qua tùy query và thứ tự. Application cần dedup/validate **theo business key** trước khi gửi, quy định cách giải quyết payload xung đột, không đẩy trách nhiệm đó cho `MERGE` một cách mơ hồ.

## 15. Hiệu năng, query plan và kiểm soát dữ liệu trả về

Parameter binding giúp mã an toàn hơn, nhưng query vẫn có thể chậm do thiếu index/constraint, traversal nổ số dòng, sort và collect lớn.

### Index/constraint theo business key

```cypher
CREATE CONSTRAINT customer_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE;

CREATE CONSTRAINT order_key IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
```

Khi truy vấn bắt đầu từ customer/order theo tuple khóa trên, unique lookup có thể cung cấp điểm vào tốt. Không tạo thêm một index trùng hoàn toàn constraint đó mà không có lý do; unique constraint đã có cơ chế index phù hợp theo semantics Neo4j.

### EXPLAIN, PROFILE và các chỉ số

```cypher
EXPLAIN
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
MATCH (o:Order)-[:PLACED_BY]->(c)
RETURN o.orderId AS orderId
LIMIT 20;
```

`EXPLAIN` cho kế hoạch mà không chạy query. `PROFILE` thực thi query và tạo thống kê; không `PROFILE` những truy vấn ghi nhạy cảm trên production chỉ để xem plan. Khi thử từ Java, cung cấp đúng parameter shape hoặc dùng môi trường test.

| Dấu hiệu | Ý nghĩa |
| --- | --- |
| Unique/index seek | Có dùng đường lookup phù hợp không? |
| NodeByLabelScan / AllNodesScan | Có phải quét nhiều node vì thiếu key/index? |
| Estimated vs actual rows | Planner có đánh giá sai cardinality không? |
| Expand / VarLengthExpand | Traversal 1:N hoặc nhiều hop có bùng nổ kết quả không? |
| Sort / Eager / aggregation | Query cần giữ bao nhiêu rows/bytes trung gian? |
| `dbHits`, rows, memory | Đường query có phù hợp tải thực không? |
| P95/P99 latency ở Java | Round-trip và queue/pool đóng góp bao nhiêu? |

### Không trả toàn bộ graph ra API

Một `RETURN c` có thể lộ thuộc tính nhạy cảm nếu serializer tự xuất mọi property. Với API công khai, ưu tiên scalar aliases/DTO có whitelist field. Không log `Record.toString()` hoặc `Value.toString()` toàn phần trong production: chúng có thể chứa email, địa chỉ, token hoặc quan hệ nhạy cảm. Khi cần trace, ghi query name, latency, số row và operation ID đã làm sạch, không log payload.

### Tham số không phải phép tối ưu thay schema

Một query `MATCH (o:Order) WHERE o.status = $status RETURN o` vẫn có thể quét lượng dữ liệu lớn dù `$status` được bind đúng. Để tối ưu, cần index/filter/graph traversal có chọn lọc, giới hạn kết quả và dữ liệu thực tế; parameterization chỉ giải quyết **một lớp** vấn đề.

## 16. Lỗi Java/Neo4j: phân loại trước khi retry

| Biểu hiện | Nguyên nhân thường gặp | Hành động nên cân nhắc |
| --- | --- | --- |
| Không có record | Entity không tồn tại trong scope/không thỏa filter | Trả NOT_FOUND hoặc empty theo API; không coi là outage |
| `single()` gặp nhiều record | Query cardinality sai hoặc uniqueness thiếu | Đánh dấu data-integrity error; kiểm tra constraint |
| `ValueException` hoặc lỗi chuyển kiểu | Cột null/sai kiểu/alias sai theo mapping | Sửa schema, migration hoặc mapper; không retry mù |
| Syntax/query error | Cypher sai cú pháp hoặc sai phiên bản | Sửa query; không retry vô hạn |
| Constraint violation | Tạo node/relationship trùng business key | So business key/payload; phân biệt replay và conflict |
| Authorization failure | User DB thiếu quyền hoặc tenant filter không đúng | Sửa quyền/query, không trả dữ liệu ngoài scope |
| Transient transaction error | Lock contention/routing/leadership hoặc lỗi thoáng qua | Retry theo policy driver với callback idempotent |
| Result/network timeout | Không biết server đã xử lý tới đâu | Nếu write, giữ UNKNOWN đến khi đối soát |
| Database unavailable/routing failure | Cluster/node/endpoint hoặc TLS/auth/config | Có deadline/backoff, giám sát failover |
| Out-of-memory do `list()` | Query không LIMIT hoặc collect/path quá lớn | Đổi query/paging, không chỉ tăng heap |

Không bắt mọi exception rồi trả một chuỗi rỗng: nó làm mất khác biệt giữa “khách không tồn tại”, “query sai” và “server không phục vụ”. Với update, một lỗi sau commit có thể là **kết quả chưa xác định**, nên caller không được suy diễn rằng transaction rollback.

### Một hợp đồng kết quả minh họa

```java
public sealed interface UpdateOutcome
        permits UpdateOutcome.Applied,
                UpdateOutcome.NotMatched,
                UpdateOutcome.Unknown {
    record Applied(String businessId, long newVersion)
            implements UpdateOutcome {}
    record NotMatched(String reasonCode)
            implements UpdateOutcome {}
    record Unknown(String operationId)
            implements UpdateOutcome {}
}
```

`NotMatched` có nghĩa query đã thực thi và không có dòng thỏa điều kiện; không lẫn với exception của Neo4j hoặc mất kết nối. `Unknown` cần một đường tra cứu theo `operationId`/nguồn, không phải trạng thái “failed chắc chắn”.

## 17. Test từ truy vấn đến Record: không chỉ mock Driver

Một unit test mapper có thể dùng record/value giả lập, nhưng để chứng minh driver, Cypher, constraint và transaction thật sự khớp, cần integration test Neo4j phiên bản tương ứng.

### Ma trận kiểm thử

| Test | Dữ liệu/tình huống | Oracle |
| --- | --- | --- |
| Parameter string có dấu nháy | `customerId` có ký tự đặc biệt hợp lệ | Query không hỏng cú pháp; dữ liệu vẫn được xem là value |
| Payload cố ý chứa Cypher | Input giống cú pháp truy vấn | Không thay đổi WHERE/CREATE ngoài ý định |
| Tenant isolation | Customer ID giống nhau ở T-1 và T-2 | Chỉ trả bản ghi của tenant được xác thực |
| Không tìm thấy entity | Lookup key không tồn tại | Optional.empty/NOT_FOUND, không ném lỗi vì dùng `single()` sai |
| Nhiều record trái kỳ vọng | Duplicate nodes từ dữ liệu legacy | Mapper phát hiện; constraint migration xử lý |
| Field null/missing | `displayName` vắng, `version` vắng | Không silently cast lỗi hoặc lấy default sai |
| Type mismatch | `version` lưu string thay vì integer | Báo mapping/schema error rõ |
| Số vượt `int` | Long lớn | `asLong()` giữ giá trị, không overflow |
| Thời gian có timezone | `datetime` + `localdatetime` | Mapping đúng loại và timezone policy |
| List/map/nodes/path | Query trả nested values | DTO kiểm soát kích thước/trường |
| Lookup 1:N | Customer có nhiều order | `list()` trả đúng và có giới hạn |
| Dynamic sort | Input field không nằm trong whitelist | Reject, không ghép fragment tùy ý |
| MERGE replay | Gọi cùng business key nhiều lần | Chỉ một node trong scope constraint |
| Hai writer cùng version | Concurrent conditional updates | Không hai state transitions cùng expectedVersion được công nhận |
| UNWIND có duplicate | Hai row cùng key nhưng khác payload | Prevalidation/conflict policy xử lý |
| Timeout sau write | Chặn response ở proxy test | UNKNOWN; không retry side effect mù |
| executeWrite callback retry | Inject transient error phù hợp | Không gửi email/charge ngoài DB trong callback |
| Session lifecycle | Đọc sau đóng session/result chưa consume | Test phát hiện và sửa bằng map DTO trong callback |
| Index/EXPLAIN | Tải dữ liệu đủ lớn | Query plan sử dụng đường lookup phù hợp |
| Causal read | Ghi rồi đọc trên node/session khác | Hợp đồng bookmark/causal context được kiểm chứng |

### Các bước integration test gợi ý

1. Dựng Neo4j test database/version phù hợp, tạo unique constraint trên `(tenantId, customerId)` và `(tenantId, orderId)`.
2. Seed hai tenant có cùng business ID nhưng tên/status khác.
3. Thử `findOne` với input bình thường, input có dấu nháy/ký tự Unicode và null/missing.
4. Tạo hai writer đồng thời dùng cùng `expectedVersion`, điều phối bằng barrier trong harness nếu cần.
5. Assert chỉ một phép chuyển trạng thái hợp lệ được công nhận; đọc lại source sau transaction kết thúc.
6. Test `executeRead` trả DTO đã map, không để `Result` sống ngoài session.
7. Tiêm lỗi network sau write/commit, ghi operationId và trạng thái kiểm chứng; không coi timeout là rollback.
8. Dùng `EXPLAIN`/metrics trên phân phối node/relationship đại diện, đo P95/P99 và memory.

**Không** tiến hành failover/kill leader trên database production dùng chung. Test đơn node giúp chứng minh parameter binding/Record mapping/constraints, còn routing, bookmarks và failover cần topology phù hợp. Khi không đủ bằng chứng về kết quả commit, test phải ghi **INCONCLUSIVE** thay vì báo PASS/FAIL tùy suy đoán.

## 18. Tình huống tổng hợp: Java đọc graph đơn hàng và đồng bộ từ MongoDB

Một hệ thống có:

- MongoDB là nguồn chuẩn cho đơn hàng và outbox event.
- Redis giữ cache, Cassandra lưu lịch sử sự kiện theo partition.
- Neo4j là graph projection lưu `Customer`, `Order` và `PLACED_BY`.
- Mỗi tenant có `customerId` và `orderId` riêng, có thể trùng ID với tenant khác.
- Event từ outbox có thể bị phát lại, đến trễ, đến đảo thứ tự; dữ liệu graph có thể chậm hơn MongoDB.

API cần hỗ trợ:

```text
GET /customers/{customerId}/orders?limit=20
GET /orders/{orderId}
POST /internal/graph/apply-order-event
```

### Bài tập

1. Viết hai constraints `customer_key` và `order_key` theo bộ `(tenantId, businessId)`. Nêu lý do không sử dụng `elementId(n)` làm ID truyền sang service khác.
2. Viết Cypher có tham số cho `GET /orders/{id}`, trả `orderId`, `status`, `version`, `totalMinor` dưới các alias cố định. Không ghép input.
3. Viết Java Neo4j Driver code dùng `executeRead`, `Record.get("alias")`, `asLong()`, `asString()` và `Optional.empty()`; phân biệt no row và mapping error.
4. Viết query `Customer → Order` có tenant scope ở cả hai node, sort theo `createdAt`, giới hạn tối đa 20 row. Khi relationship trùng, giải thích ảnh hưởng đến count/trang.
5. Chọn cách ánh xạ `createdAt` kiểu Neo4j datetime sang Java temporal với timezone policy, không parse mù như string.
6. Thiết kế transaction `executeWrite` dùng `MERGE` theo business key và `AppliedEvent(eventId)` unique marker; giải thích replay với cùng event ID nhưng payload hash khác.
7. Viết một batch `UNWIND $orders`, giới hạn số row và phát hiện duplicate business key trong batch.
8. Đề xuất một dynamic sort API an toàn: whitelist `createdAt`/`totalMinor`, không ghép user-supplied Cypher fragment.
9. Lập test cho injection, null, sai kiểu, hai writer, timeout sau commit, stale graph read và read-your-writes theo bookmark.
10. Giải thích vì sao Neo4j query đọc đúng `status="PAID"` không tự chứng minh MongoDB/Redis/Cassandra đã đồng bộ trong cùng transaction; đề xuất watermark/reconciliation từ nguồn.

### Gợi ý đối chiếu

- **Query parameters** được dùng cho mọi giá trị do caller cung cấp; dynamic structural choices được chọn từ các query templates/whitelist đã định nghĩa.
- **Driver** là tài nguyên sống lâu; **Session** theo đơn vị công việc, transaction function giữ `Result` trong scope và trả DTO đã ánh xạ.
- **Record** là một hàng; `single()` chỉ dùng khi kỳ vọng đúng một hàng, `list()` phải có giới hạn, `Value.isNull()` trước khi gọi typed accessor cho field tùy chọn.
- **Unique constraints** bảo vệ business identity theo tenant; `MERGE` chỉ dùng các key bất biến và event marker/version giúp phân biệt replay, out-of-order updates.
- **Unknown write outcome** không được hiểu là rollback; query idempotency marker hoặc nguồn trước khi quyết định retry. Một consumer Neo4j thành công chỉ bảo vệ transaction trong Neo4j, không tạo ACID xuyên MongoDB/Redis/Cassandra.
- **Performance** cần index vào business key, kiểm tra graph fan-out, sort và list size; EXPLAIN/PROFILE trên dữ liệu đại diện thay vì chỉ tin query chạy được.

**Điểm cần nhớ:** trong Java Neo4j, **Cypher có tham số** bảo vệ ranh giới giữa *cấu trúc truy vấn* và *giá trị dữ liệu*, còn **`Result → Record → Value → DTO`** xác định cách ứng dụng hiểu kết quả có kiểu và số dòng. Cần đặt cả hai trong đúng session/transaction, kiểm soát business key/tenant, retry và mức độ mới của graph. Một câu truy vấn an toàn chỉ được xem là đúng khi **không lộ dữ liệu, không ánh xạ sai, không nhân hiệu lực và đáp ứng yêu cầu nghiệp vụ dưới concurrency và failure**.

