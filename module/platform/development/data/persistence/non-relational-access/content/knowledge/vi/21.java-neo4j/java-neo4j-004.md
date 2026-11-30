# Định tuyến thao tác đọc hoặc ghi theo khả năng của driver

## 1. Vấn đề: cùng một câu Cypher nhưng có thể chạy ở máy khác nhau

Một ứng dụng Java sử dụng Neo4j có thể truy cập cùng một database qua nhiều member trong cluster. Một số member có thể phục vụ đọc, còn thao tác ghi phải đi theo tuyến được Neo4j hỗ trợ tới primary thích hợp. Nếu ứng dụng không chỉ rõ **ý định đọc hay ghi**, client có thể đưa quá nhiều truy vấn đọc tới hướng ghi hoặc phát lệnh tới một địa chỉ không có khả năng xử lý nó.

Giả sử dịch vụ gợi ý sản phẩm phải:

1. Đọc các quan hệ người dùng quan tâm sản phẩm.
2. Ghi một quan hệ mới khi có sự kiện người dùng theo dõi.
3. Ngay sau ghi, đọc lại graph để trả kết quả cho đúng người dùng.
4. Tiếp tục phục vụ khi một cluster member rời cụm.

Một thiết kế dễ mắc lỗi:

```java
try (Session session = driver.session()) {
    // Implicit transaction mặc định không phân biệt read/write
    var result = session.run(
        "MATCH (u:User {userId: $id})-[:FOLLOWS]->(p:Product) " +
        "RETURN p.sku AS sku",
        Map.of("id", userId)
    );
    return result.list();
}
```

Query ở đây là đọc thuần, nhưng nếu để chế độ mặc định của `Session.run()`, driver **không tự phân tích** câu Cypher để suy ra hướng đọc. Khi cấu hình routing phù hợp, query có thể bị đưa tới tuyến ghi thay vì được phân bố tới các thành viên phục vụ đọc.

Đây là nội dung của bài **“Định tuyến thao tác đọc hoặc ghi theo khả năng của driver”** trong chương **Java và Neo4j**, thuộc module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module học cách Java truy cập NoSQL gồm MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.

Mục tiêu:

- Phân biệt **URI routing `neo4j://`** với **kết nối trực tiếp `bolt://`**.
- Chọn `executeRead`, `executeWrite`, `Driver.executableQuery` hoặc `Session.run` đúng ngữ nghĩa.
- Hiểu `AccessMode.READ`, `RoutingControl.READ`, database selection và session lifecycle.
- Dùng **bookmarks** khi cần đọc được ghi trước đó qua các session/cluster member.
- Thiết kế callback chịu được retry, không nhân đôi side effect ngoài Neo4j.
- Kiểm thử routing, failover, concurrency và quyền truy cập, thay vì chỉ kiểm tra query chạy thành công trên một instance.

## 2. Hình dung routing trong Neo4j cluster

Trong triển khai nhiều member, driver có thể được cung cấp **routing table** theo database và thông tin vai trò của các member. Tùy topology và version, truy vấn đọc có thể đến những member hỗ trợ đọc, còn truy vấn ghi hướng tới primary/leader phù hợp.

```mermaid
flowchart LR
    APP["Java service"] --> DRIVER["Neo4j Java Driver"]
    DRIVER --> ROUTE["Routing table theo database"]
    ROUTE -->|READ| R1["Readable member A"]
    ROUTE -->|READ| R2["Readable member B"]
    ROUTE -->|WRITE| W["Writable primary"]
    W -. "Replication / cluster coordination" .-> R1
    W -. "Replication / cluster coordination" .-> R2
```

Sơ đồ mô tả ý tưởng, **không cam kết** mọi cluster có đúng một primary cho toàn hệ, hai secondary hay một công thức duy nhất. Vai trò còn phụ thuộc cách database được phân bổ, topology, bản Neo4j và các tính năng routing của triển khai.

Các khái niệm cần tách:

| Khái niệm | Ý nghĩa | Không nên suy ra |
| --- | --- | --- |
| **Read routing** | Gửi công việc chỉ đọc đến thành viên cho phép đọc | Mọi kết quả luôn mới nhất nếu không có causal context |
| **Write routing** | Đưa giao dịch ghi tới thành viên có khả năng ghi | Mọi giao dịch đều được commit dù mất kết nối |
| **Driver routing table** | Thông tin tuyến/members có thể cập nhật | Danh sách server là cố định mãi mãi |
| **Bookmark** | Token phụ thuộc nhân quả giữa các giao dịch | Transaction chung xuyên các database |
| **Transaction function** | Callback có thể được driver retry trên lỗi transient | Side effect ngoài Neo4j tự được rollback |
| **Read-only intent** | Tối ưu định tuyến/khai báo đặc tính thao tác | Cơ chế phân quyền bảo mật |
| **Write permission** | Quyền do database/role kiểm soát | Tự được cấp chỉ vì chọn `executeWrite` |

**Driver routing không phải database replication protocol.** Nó chọn đường gửi transaction; cluster/storage mới chịu trách nhiệm áp dụng và đồng bộ dữ liệu theo bảo đảm Neo4j hỗ trợ.

## 3. Neo4j URI: `neo4j://` và `bolt://` khác nhau ở đâu?

Driver dùng Bolt protocol cho giao tiếp với Neo4j, nhưng **scheme của connection URI** quyết định cách khám phá và định tuyến.

| URI scheme | Mục đích | Đặc điểm routing |
| --- | --- | --- |
| `neo4j://host:7687` | Kết nối có routing | Lấy thông tin routing từ server |
| `neo4j+s://host:7687` | Routing + TLS chứng chỉ được CA tin cậy | Phù hợp khi deployment yêu cầu secure routing |
| `neo4j+ssc://host:7687` | Routing + TLS chấp nhận chứng chỉ self-signed theo cơ chế driver | Chỉ chọn theo chính sách tin cậy và môi trường |
| `bolt://host:7687` | Kết nối trực tiếp host | Bỏ qua cơ chế client-side routing table |
| `bolt+s://host:7687` | Direct Bolt + TLS CA-signed | Không tự phân phối qua cluster |
| `bolt+ssc://host:7687` | Direct Bolt + cơ chế chứng chỉ self-signed | Rủi ro trust policy cần kiểm soát |

Các scheme có thể có giới hạn/tính năng mới ở phiên bản Neo4j sau này; danh sách trên tập trung vào các scheme thường gặp.

### 3.1. Neo4j routing URI không hứa cân bằng tải thần kỳ

Một URI `neo4j://` cho phép driver tương tác với routing table; khi cluster thay đổi, driver có thể làm mới thông tin. Nhưng:

- Seed hostname phải truy cập được.
- Các địa chỉ **advertised** trong routing table cũng phải reachable từ máy chạy Java.
- DNS, proxy/firewall, TLS certificate và container network phải đúng.
- Số connection, transaction duration, hot query và khả năng phục vụ của từng member vẫn quyết định latency.
- Một database có thể có ít reader hơn dự kiến do phân bổ vai trò hoặc member chưa sẵn sàng.

Dùng `neo4j://` là điều kiện triển khai routing **khi endpoint hỗ trợ**, không phải bằng chứng SLA/HA tự đạt.

### 3.2. Khi nào `bolt://` hợp lý?

`bolt://` có thể phù hợp khi:

- Phát triển local với một Neo4j instance.
- Cần nhắm một member cụ thể để chẩn đoán, theo quyền vận hành.
- Môi trường có yêu cầu routing phía server được cấu hình rõ.
- Một tích hợp đặc biệt yêu cầu kết nối trực tiếp, và ứng dụng chấp nhận quản lý hành vi khi member đó lỗi.

Nếu dùng `bolt://` tới **một replica không nhận ghi** rồi mong driver tự chọn primary khác theo routing table, giả định đó sai. Ngược lại, gửi toàn bộ traffic qua một `bolt://` primary có thể biến node đó thành điểm nghẽn và làm failover khó hơn.

### 3.3. Chọn scheme theo deployment, không tự đoán

Đối với Aura hoặc hạ tầng yêu cầu TLS, thường dùng URI được nhà cung cấp cung cấp, ví dụ `neo4j+s://...`. Không thay bằng `neo4j+ssc://` chỉ để “hết lỗi certificate” nếu chưa đánh giá bảo mật; lựa chọn trust scheme phải được phê duyệt.

## 4. Khởi tạo Driver đúng cách trong Java

Ví dụ dùng Neo4j Java Driver thuộc package `org.neo4j.driver`:

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public final class Neo4jConnectionExample {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USERNAME");
        String password = System.getenv("NEO4J_PASSWORD");

        try (Driver driver = GraphDatabase.driver(
                uri,
                AuthTokens.basic(user, password))) {
            driver.verifyConnectivity();
            System.out.println("Neo4j connectivity verified");
        }
    }
}
```

Cần validate cấu hình trước khi gọi driver; ví dụ giả định ba biến môi trường hợp lệ. **Không hardcode password** trong source, commit vào Git hoặc log URI chứa credential.

### 4.1. Driver thường là shared, session là ngắn hạn

- `Driver` giữ connection pool, routing state và hạ tầng tương ứng; tạo một lần theo lifecycle ứng dụng, **chia sẻ qua các thread**.
- `Session` nhẹ hơn nhưng **không được coi là thread-safe**; tạo theo unit of work/request và đóng khi xong.
- Một session có thể chạy nhiều transaction tuần tự, nhưng không dùng cùng session cho các giao dịch đồng thời ở nhiều thread.
- `Result` cần được xử lý/consume trong phạm vi transaction/session, không trả lazy result cho code chạy sau khi đóng resource.

### 4.2. `verifyConnectivity()` xác minh được những gì?

Nó giúp phát hiện sớm lỗi kết nối/chứng thực/tương thích cơ bản. Nó **không chứng minh** một read/write query cụ thể sẽ định tuyến đúng, mọi member đều reachable, quyền ghi là đủ, schema constraint tồn tại hay SLO sau failover được thỏa.

Integration tests nên thực sự chạy **cả giao dịch đọc và ghi** theo scheme/database dự kiến.

## 5. Mỗi session nên chỉ rõ database

Neo4j có thể hỗ trợ nhiều database tùy phiên bản/edition/deployment. Với Java Driver:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .build())) {

    // Các transaction dùng database đã chọn.
}
```

Nếu không nêu database, driver/server có thể cần xác định **home database** cho user, gây thêm round trip và phụ thuộc cấu hình. Nêu database tường minh thường tốt hơn cho predictability và routing table theo database.

### 5.1. Routing table có thể gắn với database

Không nên giả định một bảng router/reader/writer áp dụng giống hệt cho mọi database. Trong cluster multi-database, các database có thể được hosted trên những member khác nhau.

Một lệnh thực thi nhầm database có thể:

- Không thấy node mong muốn dù data tồn tại ở database khác.
- Lỗi do database không online trên member đó.
- Dùng role/permission khác dự kiến.
- Truy cập dataset thuộc tenant sai nếu app ánh xạ database name không an toàn.

### 5.2. Đừng thay database bằng cách nối động `USE` vào Cypher

Nếu project cần multi-database, ưu tiên `withDatabase(...)` hoặc `QueryConfig.withDatabase(...)` thay vì xây string `"USE " + userInput`. `USE` trong Cypher còn có điều kiện về server-side routing/composite database và khả năng thực thi.

Database name là **thông tin cấu hình/whitelist**, không phải chuỗi tùy ý do HTTP request gửi. Nếu có đa tenant, phải xác thực ánh xạ tenant → database được phép.

## 6. `executeRead`: giao dịch đọc có định tuyến đúng ý định

Pattern nên dùng cho query chỉ đọc:

```java
import java.util.Map;
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public static List<String> findFollowedSkus(
    Driver driver,
    String userId
) {
    try (Session session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        return session.executeRead(tx ->
            tx.run("""
                MATCH (u:User {userId: $userId})
                      -[:FOLLOWS]->(p:Product)
                RETURN p.sku AS sku
                ORDER BY sku
                """, Map.of("userId", userId))
                .list(record -> record.get("sku").asString())
        );
    }
}
```

Chọn `executeRead` để driver biết transaction chỉ đọc và, khi có routing cluster, có thể chọn thành viên đáp ứng read access. Trong single-instance, kết quả chức năng thường giống, nhưng việc khai báo intent vẫn giúp code rõ nghĩa.

### 6.1. Đừng dùng `executeRead` cho query có tác dụng ghi

Cypher có thể vừa đọc vừa ghi:

```cypher
MATCH (u:User {userId: $userId})
SET u.lastSeenAt = datetime()
RETURN u.userId AS userId
```

Dù bắt đầu bằng `MATCH` và có `RETURN`, đây là **write query**. Phải chọn `executeWrite`. Không phân loại read/write bằng cách kiểm tra string bắt đầu bằng `MATCH` hay kết thúc bằng `RETURN`.

Các procedure/plugin có thể có side effects; việc phân loại phải dựa vào ngữ nghĩa thật của query và quyền của procedure, không chỉ tên clause đầu tiên.

### 6.2. Read route không hứa “luôn dùng secondary”

Một read transaction có thể được phục vụ bởi **bất kỳ member đọc được** theo routing policy, bao gồm primary trong một số topology. Đừng viết test rằng mọi `executeRead` bắt buộc phải chạy trên “replica #2”; hãy test **vai trò/routing behavior được hỗ trợ**.

### 6.3. `list()` tải toàn bộ kết quả vào bộ nhớ

Ví dụ trên hợp lý khi danh sách SKU nhỏ. Với graph lớn, `list()` có thể tạo memory pressure. Dùng projection, `LIMIT`, paging có chủ đích và streaming trong phạm vi transaction. `executeRead` không tự áp giới hạn response.

## 7. `executeWrite`: ghi tại tuyến được Neo4j hỗ trợ

Ví dụ tạo hoặc cập nhật quan hệ follow:

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.SessionConfig;

public static void follow(
    Driver driver,
    String userId,
    String productId
) {
    try (var session = driver.session(
            SessionConfig.builder()
                .withDatabase("neo4j")
                .build())) {

        session.executeWriteWithoutResult(tx -> {
            tx.run("""
                MATCH (u:User {userId: $userId})
                MATCH (p:Product {productId: $productId})
                MERGE (u)-[:FOLLOWS]->(p)
                """, Map.of(
                    "userId", userId,
                    "productId", productId
                )).consume();
        });
    }
}
```

`executeWriteWithoutResult` là lựa chọn gọn khi callback không cần trả giá trị Java. Nếu cần trả một DTO hoặc `ResultSummary`, dùng `executeWrite(tx -> { ...; return value; })`.

### 7.1. Vì sao phải `consume()`?

Một `Result` có thể được xử lý lazy. Trong transaction function, đọc/consume kết quả và summary giúp xác định query đã được xử lý trong phạm vi callback trước khi trả ra; với write query cần xem counters/error và đảm bảo commit được điều phối đúng.

Không trả `Result` từ callback rồi cố duyệt sau khi transaction kết thúc:

```java
// Anti-pattern: Result không nên thoát khỏi transaction callback.
var result = session.executeRead(
    tx -> tx.run("MATCH (n) RETURN n")
);
```

Thay vào đó, map `Record` thành DTO/value trong callback.

### 7.2. `MERGE` không tự đảm bảo mọi business uniqueness

`MERGE` có thể hữu ích để tránh tạo cùng pattern khi nó đã tồn tại theo điều kiện Cypher. Nhưng nếu cần đảm bảo uniqueness node ID khi nhiều request cạnh tranh, phải có **constraint** trên property định danh:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.userId IS UNIQUE;
```

Constraint áp dụng vào database đã chọn; tên constraint và quyền schema cần được quản lý bằng migration, không tạo trong mỗi HTTP request.

Với quan hệ có định danh riêng, thiết kế identity/constraint phù hợp; đừng xem một `MERGE` trên pattern nhiều node không có constraint là lời hứa chống trùng tuyệt đối ở mọi tình huống.

### 7.3. Write route không phải quyền ghi

`executeWrite` định tuyến theo intent, **không cấp quyền**. Nếu user/role Neo4j không có quyền tạo/sửa quan hệ, lệnh phải lỗi dù đi tới primary. Phân quyền bằng Neo4j roles/privileges và authorization ở ứng dụng, không chỉ chọn route.

## 8. `executeRead`/`executeWrite` tự override mode mặc định

Một session có thể cấu hình:

```java
import org.neo4j.driver.AccessMode;
import org.neo4j.driver.SessionConfig;

var sessionConfig = SessionConfig.builder()
    .withDatabase("neo4j")
    .withDefaultAccessMode(AccessMode.READ)
    .build();
```

Điều này hữu ích cho những query chạy theo **implicit/explicit transaction** dùng default mode. Tuy nhiên trong Java Driver hiện đại:

- `Session.executeRead(...)` **chỉ định read access cho giao dịch đó**.
- `Session.executeWrite(...)` **chỉ định write access cho giao dịch đó**.
- Hai hàm managed transaction này **override default access mode** của session theo bản chất read/write.

Không lập luận rằng vì session có `AccessMode.READ`, mọi lệnh trong `executeWrite` sẽ đi theo read route; mode của transaction function mới quyết định đường đi.

### 8.1. Khi nào mode mặc định quan trọng?

Khi gọi:

```java
session.run("MATCH (p:Product) RETURN p.productId");
```

đây là **implicit transaction**, driver không tự parse query để xác định write hay read. Default mode session quyết định hướng router cho trường hợp này, nên cần cấu hình READ nếu chắc chắn chỉ đọc.

Với explicit transaction `beginTransaction()`, cũng cần hiểu default mode và API/config ở phiên bản dùng.

### 8.2. Nếu session READ thực hiện write?

Thông thường write query đi vào read mode có thể bị server từ chối trên member chỉ đọc, nhưng đây **không phải security boundary**. Không xem READ mode là biện pháp ngăn một người dùng nguy hiểm sửa dữ liệu.

Cần database privileges, validation, giới hạn procedure và authorization thật.

## 9. `Driver.executableQuery()`: đơn giản nhưng phải chọn routing cho read

Neo4j Java Driver hiện đại cung cấp cách chạy một query trực tiếp:

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.QueryConfig;
import org.neo4j.driver.RoutingControl;

public static long countProducts(Driver driver) {
    var result = driver.executableQuery("""
            MATCH (p:Product)
            RETURN count(p) AS total
            """)
        .withConfig(
            QueryConfig.builder()
                .withDatabase("neo4j")
                .withRouting(RoutingControl.READ)
                .build()
        )
        .execute();

    return result.records().get(0).get("total").asLong();
}
```

`executableQuery()` đơn giản khi một query không cần phối hợp nhiều statement trong cùng transaction. **Mặc định query hướng ghi nếu không cấu hình routing**, kể cả khi Cypher chỉ là `MATCH...RETURN`.

### 9.1. Write query bằng executableQuery

```java
var result = driver.executableQuery("""
        MATCH (p:Product {productId: $id})
        SET p.name = $name
        RETURN p.productId AS id
        """)
    .withParameters(Map.of(
        "id", "P-101",
        "name", "Áo navy"
    ))
    .withConfig(
        QueryConfig.builder()
            .withDatabase("neo4j")
            .build()
    )
    .execute();
```

Mặc định hướng WRITE phù hợp query có `SET`. Có thể đặt `withRouting(RoutingControl.WRITE)` tường minh nếu API/version và style của dự án cần, nhưng không bắt buộc chỉ để chọn write route mặc định.

### 9.2. Kết quả của executableQuery

`execute()` trả kết quả có `records()` và `summary()`; truy vấn đếm có thể lấy dòng đầu, còn create/update có thể kiểm tra counters của summary.

**Không suy từ `summary.counters().containsUpdates()==false` rằng đây là query đã được driver tự route READ**; hướng routing được quyết định từ cấu hình trước khi thực thi.

### 9.3. Bookmarks được quản lý tự động ở phạm vi hỗ trợ

`Driver.executableQuery()` có cơ chế bookmark manager mặc định trong các phiên bản driver hỗ trợ, giúp các lệnh thực thi tiếp theo phối hợp causal order theo contract. Khi trộn `executableQuery` với sessions hoặc bỏ bookmark manager, phải hiểu cách nối causal context (mục sau), không ngầm giả định mọi transaction độc lập có causal ordering.

## 10. `Session.run()`: implicit transaction và những giới hạn dễ quên

Ví dụ:

```java
try (var session = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .withDefaultAccessMode(AccessMode.READ)
            .build())) {

    var result = session.run(
        "MATCH (p:Product) RETURN p.productId AS id LIMIT 20"
    );

    var ids = result.list(r -> r.get("id").asString());
}
```

`Session.run()` khởi tạo implicit/auto-commit transaction. Driver **không tự parse query để biết READ/WRITE**; nếu không chỉ mode, đường mặc định thường hướng WRITE.

### 10.1. Phải consume kết quả để biết query đã hoàn tất

```java
var summary = session.run(
    "CREATE (n:ImportMarker {key: $key})",
    Map.of("key", "M-101")
).consume();
```

Nếu không consume records/summary của implicit transaction, ứng dụng có thể gặp thời điểm commit không như mong đợi khi session đóng hoặc khi có query tiếp theo. Với write cần bảo đảm rõ ràng, managed transaction thường là lựa chọn đơn giản hơn.

### 10.2. Implicit transaction không có cùng retry contract với managed

Các phiên bản Neo4j Java Driver có khác biệt về retry của implicit transaction; ví dụ tài liệu driver hiện đại có mô tả một lần retry đặc biệt cho những lỗi được server gắn nhãn idempotent. **Không giả định mọi implicit query được retry như managed transaction function** hoặc ngược lại không bao giờ được retry.

Nếu tính đúng đắn phụ thuộc số attempts, kiểm tra phiên bản driver 5.x/6.x và lỗi được server/driver coi là idempotent.

### 10.3. Khi nào implicit là cần thiết?

Một số Cypher workflow như `CALL { ... } IN TRANSACTIONS` có yêu cầu riêng và được chạy qua implicit transaction theo tài liệu Neo4j. Không bọc mọi thao tác này vào `executeWrite` chỉ vì đó là best practice chung.

Cần đọc rõ giới hạn transaction của cú pháp đang dùng và đảm bảo result consumption, batch size, retry, bookmark và write routing đúng.

## 11. Managed transaction, explicit transaction và implicit transaction

| Cơ chế | API | Route | Retry | Dùng khi |
| --- | --- | --- | --- | --- |
| Managed read | `Session.executeRead` | READ | Driver có thể retry callback khi transient | Một hoặc nhiều read query trong một transaction |
| Managed write | `Session.executeWrite` | WRITE | Driver có thể retry callback | Ghi cần atomicity trong Neo4j |
| Simple managed query | `Driver.executableQuery` | WRITE mặc định, READ nếu cấu hình | Driver xử lý retry theo contract | Một Cypher ngắn |
| Implicit auto-commit | `Session.run` | Theo default access mode | Hạn chế/phiên bản cụ thể | Import/Cypher yêu cầu implicit |
| Explicit transaction | `Session.beginTransaction` | Theo session/default mode | Ứng dụng tự điều khiển, không tự có managed callback retry | Commit/rollback có điều kiện, nhiều bước đặc biệt |

### 11.1. Explicit transaction viết thế nào?

```java
try (var session = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .withDefaultAccessMode(AccessMode.WRITE)
            .build())) {

    try (var tx = session.beginTransaction()) {
        tx.run("""
            MERGE (u:User {userId: $userId})
            ON CREATE SET u.createdAt = datetime()
            """, Map.of("userId", "U-101")).consume();

        tx.run("""
            MERGE (p:Product {productId: $id})
            """, Map.of("id", "P-101")).consume();

        tx.commit();
    }
}
```

Nếu xảy ra exception trước `commit()`, explicit transaction chưa commit sẽ được rollback theo cơ chế driver/server khi đóng/abort; ứng dụng phải phân loại trường hợp **mất ACK ở pha commit**, không mặc định chắc chắn chưa ghi.

### 11.2. Managed transaction thường dễ giữ retry logic đúng hơn

`executeRead/executeWrite` tạo transaction, xử lý callback, commit hoặc rollback và có thể retry khi lỗi transient. Vì callback có thể được gọi lại, cần giữ nó không gây side effect ngoài Neo4j.

Không khẳng định “một transaction function chỉ chạy đúng một lần”.

### 11.3. Read/write mode theo transaction, không phải tên service

Một service có method `getAndTouch(...)` có thể vừa đọc vừa cập nhật lastSeenAt. Tên method có “get” không biến nó thành read-only; toàn bộ unit of work cần route WRITE.

## 12. Bookmarks: đọc được ghi trước đó dù transaction sau dùng session khác

Một ứng dụng ghi quan hệ `FOLLOWS` rồi ngay lập tức gửi một request đọc để trả gợi ý. Nếu request đọc đến member chưa thấy thay đổi mới, người dùng có thể thấy “đã theo dõi” nhưng danh sách chưa cập nhật.

Neo4j sử dụng **bookmarks** để phối hợp causal consistency: một transaction có bookmark từ transaction trước có thể đợi cho tới khi trạng thái cần thiết đã được áp dụng trước khi thực hiện công việc tiếp theo.

```mermaid
sequenceDiagram
    participant C as Java client
    participant P as Writable member
    participant R as Readable member
    C->>P: executeWrite CREATE/MERGE follow
    P-->>C: Commit + bookmark B
    C->>R: executeRead with bookmark B
    Note over R: Chờ trạng thái từ B sẵn sàng
    R-->>C: Kết quả đã thấy follow
```

Đây là minh họa về causal dependency, không phải lời hứa mọi query trên mọi member đều truy cập snapshot mới nhất toàn hệ khi **không mang bookmark**.

### 12.1. Trong cùng một Session, bookmark được nối tự động

Ví dụ:

```java
try (var session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (u:User {userId: $userId})
            """, Map.of("userId", "U-101")).consume();
    });

    boolean exists = session.executeRead(tx ->
        tx.run("""
            MATCH (u:User {userId: $userId})
            RETURN count(u) > 0 AS found
            """, Map.of("userId", "U-101"))
            .single()
            .get("found")
            .asBoolean()
    );
}
```

Session quản lý chuỗi transaction theo causal ordering được driver hỗ trợ. `executeRead` của transaction sau vẫn là **READ route**, không bắt buộc luôn về primary; bookmark giúp reader đợi dữ liệu cần thiết.

### 12.2. Giữa hai Session độc lập, chuyển bookmark tường minh

Ví dụ Neo4j Java Driver hiện đại:

```java
import java.util.Set;
import org.neo4j.driver.Bookmark;
import org.neo4j.driver.SessionConfig;

Set<Bookmark> committedBookmarks;

try (var writer = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    writer.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (:User {userId: $userId})
            """, Map.of("userId", "U-101")).consume();
    });

    committedBookmarks = writer.lastBookmarks();
}

try (var reader = driver.session(
        SessionConfig.builder()
            .withDatabase("neo4j")
            .withBookmarks(committedBookmarks)
            .build())) {

    var users = reader.executeRead(tx ->
        tx.run("""
            MATCH (u:User {userId: $id})
            RETURN u.userId AS id
            """, Map.of("id", "U-101"))
            .list(r -> r.get("id").asString())
    );
}
```

Điểm quan trọng:

- Lấy `lastBookmarks()` **sau khi transaction ghi đã hoàn tất**.
- Gửi bookmark sang session đọc có quan hệ nhân quả, thay vì tin rằng mọi session độc lập đều nối vào nhau.
- Với nhiều transaction phụ thuộc nhau, có thể cần hợp nhất bookmarks theo API được hỗ trợ.
- Không dùng bookmark để bảo đảm dữ liệu trong **MongoDB, Redis hoặc Cassandra** đã đồng bộ.
- Không đồng nhất bookmark với khóa pessimistic, transaction ID có thể tự phân tích hay event ID nghiệp vụ.

### 12.3. Bookmark không phải linearizability toàn bộ ứng dụng

Causal consistency mang ý nghĩa “transaction B phải thấy những thay đổi mà nó phụ thuộc”. Nó không tự bảo đảm B thấy **mọi** concurrent write của mọi client trên toàn cụm hoặc có snapshot toàn hệ tại cùng một thời điểm.

Nếu nghiệp vụ cần serializable workflow hoặc kiểm soát xung đột, cần transaction và constraints/locks/phiên bản thích hợp trong **ranh giới Neo4j**, không chỉ bookmark.

### 12.4. Bookmark có thể tạo thêm độ trễ

Reader phải đợi trạng thái phụ thuộc được áp dụng tại member phục vụ. Trong cluster lag cao, reader có thể tăng latency hoặc timeout dù read query bản thân đơn giản.

Nếu use case chỉ là analytics không đòi read-your-writes, không ép mọi luồng đọc phải chờ bookmark mới nhất toàn công ty. Chọn consistency contract theo business.

## 13. Bookmark manager của `executableQuery()`

Ở các phiên bản Java Driver hiện đại, `Driver.executableQuery()` quản lý bookmarks mặc định, phù hợp với các lời gọi liên tiếp cần causal order.

```java
driver.executableQuery("""
        MERGE (:User {userId: $id})
        """)
    .withParameters(Map.of("id", "U-201"))
    .withConfig(
        QueryConfig.builder()
            .withDatabase("neo4j")
            .build()
    )
    .execute();

var result = driver.executableQuery("""
        MATCH (u:User {userId: $id})
        RETURN u.userId AS id
        """)
    .withParameters(Map.of("id", "U-201"))
    .withConfig(
        QueryConfig.builder()
            .withDatabase("neo4j")
            .withRouting(RoutingControl.READ)
            .build()
    )
    .execute();
```

Ví dụ một lời gọi WRITE rồi READ qua executableQuery. Chính sách bookmark manager cụ thể cần đối chiếu với version và cách app tổ chức concurrency.

### 13.1. Trộn executableQuery và session cần chia sẻ causal context

Khi một workflow dùng `driver.executableQuery()` cho ghi nhưng `driver.session()` cho đọc, có thể dùng bookmark manager tương ứng:

```java
var config = SessionConfig.builder()
    .withDatabase("neo4j")
    .withBookmarkManager(
        driver.executableQueryBookmarkManager()
    )
    .build();

try (var session = driver.session(config)) {
    var result = session.executeRead(tx ->
        tx.run("MATCH (u:User) RETURN count(u) AS n")
            .single().get("n").asLong()
    );
}
```

Điều này giữ cùng mô hình causal context cho những luồng công việc dùng chung manager theo API driver. Không chia sẻ manager vô điều kiện giữa tenant/workload nếu điều đó khiến request không liên quan phải chờ nhau và tăng latency.

### 13.2. Không tự xem bookmark là token xác thực

Bookmark không chứng minh người dùng được phép xem dữ liệu. Không thay validation/authorization bằng việc nhận một chuỗi bookmark từ client và tin rằng client có quyền truy cập bất kỳ database nào mà bookmark liên quan.

Dữ liệu phản hồi vẫn phải bảo đảm tenant/role và không leak database metadata không cần thiết.

### 13.3. Không phát tán bookmark vượt giới hạn workflow

Nếu bookmark được lưu/chuyển xuyên request, cần contract về vòng đời, gắn database/tenant, giới hạn kích thước/tính hợp lệ theo API và bảo vệ khỏi giả mạo. Trong nhiều ứng dụng, dùng cùng session hoặc manager nội bộ đơn giản hơn việc biến bookmark thành public API.

## 14. Cùng một workflow có cả đọc lẫn ghi: route WRITE và gom transaction

Một use case “follow sản phẩm nếu user đủ điều kiện” cần:

1. Tìm user và product.
2. Kiểm tra trạng thái/tồn tại.
3. Tạo quan hệ.
4. Trả về thông tin xác nhận.

Đây là **một write transaction**, không phải “đọc rồi ghi” tách thành hai transaction khi cần bảo vệ bất biến.

```java
public record FollowResult(
    String userId,
    String productId,
    boolean linked
) {}

public static FollowResult followIfPresent(
    Driver driver,
    String userId,
    String productId
) {
    try (var session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {

        return session.executeWrite(tx -> {
            var result = tx.run("""
                MATCH (u:User {userId: $userId})
                MATCH (p:Product {productId: $productId})
                MERGE (u)-[:FOLLOWS]->(p)
                RETURN u.userId AS userId,
                       p.productId AS productId
                """, Map.of(
                    "userId", userId,
                    "productId", productId
                ));

            if (!result.hasNext()) {
                return new FollowResult(
                    userId, productId, false
                );
            }

            var row = result.single();
            return new FollowResult(
                row.get("userId").asString(),
                row.get("productId").asString(),
                true
            );
        });
    }
}
```

`false` ở đây nghĩa là **không có đầy đủ endpoints match theo query**, không nói được user hay product nào thiếu nếu không đọc thêm. `MERGE` trên pattern phù hợp tạo link nếu chưa có; uniqueness IDs cần constraint.

### 14.1. Đừng tách READ rồi WRITE khi bất biến phải nguyên tử

Anti-pattern:

```text
Session A (READ): kiểm tra user chưa follow
Session B (WRITE): CREATE follow
```

Hai clients có thể cùng thấy chưa follow và tạo quan hệ trùng nếu không bảo vệ bằng constraint/pattern/locking phù hợp. Nếu correctness phụ thuộc check-and-create, phải đưa điều kiện và mutation vào transaction/model được Neo4j bảo đảm, và thiết kế uniqueness.

### 14.2. Những bước không thuộc Neo4j đừng bỏ vào callback

Không gửi email, publish Kafka hoặc ghi Redis trong `executeWrite(tx -> ...)`. Driver có thể retry **toàn bộ callback** khi gặp lỗi transient; side effect bên ngoài Neo4j không tự rollback theo transaction graph, có thể xảy ra hai lần.

Nếu cần outbox/event, cân nhắc ghi event record trong Neo4j cùng transaction nếu thiết kế hỗ trợ, sau đó publisher idempotent gửi đi. Với nguồn sự thật ở MongoDB, dùng outbox của nguồn thích hợp thay vì đòi Neo4j và MongoDB cùng commit.

## 15. Managed transaction có thể retry callback

Tài liệu driver nhấn mạnh:

- `executeRead` và `executeWrite` tạo managed transaction.
- Khi gặp lỗi được coi là **transient**, driver có thể chạy lại callback theo chính sách retry/time budget.
- Không bảo đảm callback chỉ được gọi đúng một lần.
- Khi hết khả năng retry, exception được đưa ra cho ứng dụng.

### 15.1. Một callback chỉ chứa thao tác Neo4j an toàn hơn

```java
try (var session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    session.executeWriteWithoutResult(tx -> {
        tx.run("""
            MERGE (p:Product {productId: $id})
            ON CREATE SET p.createdAt = datetime()
            SET p.name = $name
            """, Map.of(
                "id", "P-101",
                "name", "Áo navy"
            )).consume();
    });
}
```

Ngay cả khi driver retry, code tránh gửi side effect ngoài database từ callback. Tuy nhiên mutation cố định `SET p.name=$name` **không tự là idempotent theo business khi có writer khác xen vào**: một retry muộn có thể ghi đè tên mới hơn.

### 15.2. Anti-pattern: gửi email trong executeWrite

```java
// KHÔNG NÊN:
session.executeWrite(tx -> {
    tx.run("""
        MERGE (:Order {orderId: $orderId})
        """, Map.of("orderId", orderId)).consume();

    emailService.sendOrderCreated(orderId);
    return null;
});
```

Nếu transaction được retry hoặc rollback sau email, người dùng có thể nhận thông báo **cho một order chưa commit** hoặc nhận thông báo lặp.

Thay bằng transaction graph có operation ID/event record và pipeline dispatch có đối soát. Khi side effect cần exactly-once business effect, idempotency key ở consumer/nhà cung cấp ngoài vẫn quan trọng.

### 15.3. Retry không phải bằng chứng commit chưa xảy ra

Có lỗi xảy ra **sau khi server đã commit nhưng trước khi Java nhận ACK**. Nếu adapter trả failure rồi gửi lại một command có ID mới, có thể tạo duplicate.

Ngay cả khi driver có retry nội bộ, application retry bên ngoài phải giữ **business operation ID** ổn định và có cách xác minh kết quả.

### 15.4. `executeRead` cũng cần callback không có side effect

Một read callback bị retry có thể làm code Java bị gọi nhiều lần. Không tăng counter nội bộ, trừ quota, gửi analytics hoặc mutate global state trong callback mà coi đó là “chỉ một lần”.

## 16. Idempotency và constraint: write routing không ngăn trùng dữ liệu

Routing giải quyết **đưa transaction tới đúng loại member**. Nó không thay mô hình định danh, uniqueness hoặc xử lý duplicate.

Giả sử có hai request đồng thời cùng tạo user `U-101`. Nếu dùng:

```cypher
CREATE (:User {userId: 'U-101'});
```

mà không có uniqueness constraint, có thể tạo hai node cùng `userId`.

### 16.1. Đặt constraint trên định danh

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User)
REQUIRE u.userId IS UNIQUE;
```

Tạo qua migration được kiểm soát quyền, không phải trong mỗi transaction nghiệp vụ.

Khi có constraint, `MERGE (u:User {userId:$id})` là pattern quen thuộc để tìm hoặc tạo node theo business ID.

### 16.2. Không xem MERGE luôn là “exactly once”

`MERGE` có điều kiện match/create dựa trên pattern. Nếu phần property trong pattern không ổn định, một lần retry với payload khác có thể tạo khác biệt. Nếu pattern nhiều node/relationship, schema và concurrency có thể tạo duplicate ngoài ý định khi thiếu constraint/lock.

Nên:

- Xác định business ID ổn định.
- Đặt uniqueness constraint phù hợp.
- Với một **intent** quan trọng, dùng `operationId` và record kết quả.
- Retry cùng ID và payload đã xác minh; phát hiện ID trùng nhưng intent khác.
- Không tạo ID random bên trong retry callback nếu use case cần replay đúng một request.

### 16.3. Tự tạo UUID trong callback có nguy cơ

```java
// RỦI RO:
session.executeWriteWithoutResult(tx -> {
    String newId = java.util.UUID.randomUUID().toString();
    tx.run("""
        CREATE (:Order {orderId: $id})
        """, Map.of("id", newId)).consume();
});
```

Nếu callback chạy lại do transient failure, `newId` có thể khác giữa attempts. Có thể tạo duplicate business entity hoặc khó xác minh intent đã commit. Sinh ID/operationId **trước callback** và giữ ổn định qua mọi attempt.

## 17. Đọc từ secondary: freshness, bookmarks và SLA

Lợi ích của read routing là phân bố truy vấn đọc. Đánh đổi có thể liên quan:

- Replica/member đọc chưa áp dụng write mới nhất.
- Độ trễ đồng bộ và khối lượng graph traversal lớn.
- Chờ bookmark khi đọc phụ thuộc một giao dịch ghi vừa commit.
- Member có khả năng đọc chưa chắc có cùng latency/cache warm state.
- Routing/discovery có chi phí dưới failover.

### 17.1. Những kiểu đọc có yêu cầu khác nhau

| Đọc gì? | Yêu cầu freshness | Gợi ý |
| --- | --- | --- |
| Danh sách sản phẩm gợi ý chung | Có thể chấp nhận chậm ít lâu | READ routing, đo projection age |
| Trang “vừa theo dõi thành công” | Cần thấy chính follow vừa ghi | Bookmark/same-session causal read |
| Cấu hình cấp quyền tài khoản | Có thể đòi freshness nghiêm | Ranh giới transaction/consistency mạnh hơn |
| Batch analytics lịch sử | Có thể cần snapshot semantics | Thiết kế query/transaction chuyên biệt |
| Query phục vụ quyết định ghi | Read phải phù hợp transactional invariant | Gom read+write trong WRITE transaction |

Đừng dùng một global config “tất cả query đọc đi secondary, không bao giờ chờ” nếu business có cả các loại đọc đòi causal consistency.

### 17.2. Bookmark và failover

Khi driver định tuyến một read với bookmark, member phục vụ có thể cần đợi trạng thái được truyền đến. Nếu member không còn reachable hoặc timeout, application phải xử lý lỗi/timeout theo policy, **không xóa bookmark để lấy một kết quả cũ mà UI đang đòi thấy dữ liệu mới**.

Nếu nghiệp vụ cho phép stale read, có thể chọn đường đọc không phụ thuộc bookmark và ghi rõ hợp đồng đó.

### 17.3. Không suy từ “read route” ra tuyến vật lý cố định

Neo4j có thể cho phép primary trả read, hoặc dùng server-side routing/proxy theo cấu hình. Vì vậy test nên kiểm tra **logical routing/role** và khả năng phục vụ, không hardcode rằng IP read phải khác IP write trong mọi deployment.

## 18. Failover: khi primary thay đổi trong lúc ứng dụng ghi

Một cluster có thể đổi leader/primary do restart, mạng, bảo trì hoặc sự cố. Với `neo4j://`, driver có thể làm mới routing table và chuyển transaction tới member thích hợp theo quy tắc hỗ trợ.

```mermaid
sequenceDiagram
    participant App as Java service
    participant D as Neo4j driver
    participant Old as Old primary
    participant New as New primary
    App->>D: executeWrite operationId=op-701
    D->>Old: RUN + COMMIT
    Old--xD: Kết nối đứt
    Note over D,App: Không tự biết COMMIT đã nhận ACK hay chưa
    D->>New: Khám phá lại tuyến ghi / retry theo policy
    New-->>D: Kết quả hoặc lỗi
    D-->>App: Success / transient failure / uncertain outcome
```

Khi một lệnh đang thực thi, lỗi có thể rơi vào các giai đoạn khác nhau:

1. **Trước khi gửi:** có bằng chứng chưa commit, có thể retry theo policy.
2. **Sau khi server nhận nhưng trước ACK:** chưa biết mutation đã commit.
3. **Đang commit:** có thể không rõ kết quả.
4. **Sau ACK hoàn tất:** có thể xem thành công theo contract Neo4j/cluster đã cấu hình.

Driver routing/retry cải thiện availability, nhưng không thay **application idempotency**.

### 18.1. Dùng đúng URI để có cluster discovery

Nếu Java kết nối `bolt://old-primary:7687`, khi primary cũ chết, nó vẫn nhắm host đó (trừ routing proxy phía ngoài). Với `neo4j://...`, routing table giúp tìm member phù hợp nếu seed/discovery/reachable addresses và cluster cho phép.

Không kết luận chỉ cần đổi scheme là mọi sự cố sẽ được xử lý; cần thử DNS/TLS/proxy, advertised addresses, election time và retry budget.

### 18.2. Đừng retry vô hạn khi không có writable member

Nếu cluster không có thành viên có khả năng ghi hoặc không đạt quorum, việc cố gửi lại tới các reader có thể chỉ tạo load và lỗi. Ứng dụng nên trả lỗi tạm không sẵn sàng, giới hạn retry/deadline, không giả lập thành công.

### 18.3. TransientError khác validation/permission error

Driver có thể retry lỗi transient được phân loại hợp lệ; không nên tự retry khi:

- Cypher syntax sai.
- Constraint violation vì business duplicate thật.
- Unauthorized/forbidden.
- Dữ liệu đầu vào vi phạm validation.
- Không có database hoặc schema theo deployment.

Error classifier phải dựa trên exception/code/status được hỗ trợ, không match chuỗi thông báo tự do.

## 19. Transaction atomicity khác thao tác đọc rồi ghi tách rời

Neo4j hỗ trợ transactions ACID trong phạm vi database/khả năng của phiên bản. Nếu một transaction gồm:

```cypher
MATCH (u:User {userId: $userId})
MATCH (p:Product {productId: $productId})
MERGE (u)-[:FOLLOWS]->(p)
SET u.lastFollowAt = datetime()
```

và mọi lệnh nằm trong **một Neo4j transaction**, commit/rollback áp dụng theo transaction đó.

Khác với:

```text
Tx 1 READ: user exists
Tx 2 WRITE: add follow
Tx 3 WRITE: update timestamp
```

Ba transaction độc lập có thể có trạng thái trung gian sau lỗi.

### 19.1. Ghi rồi đọc trong một transaction: route WRITE

Một use case tạo order graph và trả quan hệ mới có thể dùng `executeWrite` và đọc ngay trong callback:

```java
var result = session.executeWrite(tx -> {
    return tx.run("""
        MATCH (u:User {userId: $userId})
        MATCH (p:Product {productId: $productId})
        MERGE (u)-[:BOUGHT]->(p)
        RETURN u.userId AS userId, p.productId AS productId
        """, Map.of(
            "userId", userId,
            "productId", productId
        )).single();
});
```

Về mặt driver, callback trả `Record` đã materialize là có thể dùng khi dữ liệu là scalar values; với node/relationship object cần cân nhắc lifetime của transaction và mapping thành DTO để tránh phụ thuộc resources, đồng thời không trả `Result` lazy. Thực hành tốt: convert sang một record/domain DTO trong callback.

### 19.2. Đừng dùng bookmark thay transaction cần atomicity

Bookmark chỉ đảm bảo **thứ tự nhân quả giữa những transaction** được phối hợp; nó không làm cho ba transaction độc lập ở trên commit all-or-nothing.

### 19.3. Neo4j transaction không bao Redis/MongoDB/Cassandra

Nếu trong cùng service method Java:

```text
Neo4j: create relationship
MongoDB: insert event
Redis: invalidate cache
Cassandra: append activity
```

thì Neo4j transaction không tự rollback các thay đổi của ba hệ kia. Dùng transactional outbox ở **authoritative store** có khả năng hỗ trợ, saga/compensation/idempotent consumers và projection versioning theo yêu cầu.

## 20. Spring Data Neo4j: đánh dấu read-only đúng chỗ

Nhiều ứng dụng không gọi trực tiếp `Driver` mọi nơi mà dùng Spring Data Neo4j (SDN), `Neo4jRepository`, `Neo4jClient` hoặc `Neo4jTemplate`.

Ở các phiên bản SDN hiện đại, một số repository method đọc dựng sẵn được đánh dấu read-only; custom queries và service transactions có thể cần khai báo riêng.

Ví dụ:

```java
import org.springframework.data.neo4j.repository.Neo4jRepository;
import org.springframework.data.neo4j.repository.query.Query;
import org.springframework.transaction.annotation.Transactional;

public interface ProductGraphRepository
        extends Neo4jRepository<ProductNode, String> {

    @Transactional(readOnly = true)
    @Query("""
        MATCH (p:Product {productId: $productId})
        RETURN p
        """)
    ProductNode findOneForView(String productId);
}
```

`ProductNode` là entity ánh xạ theo Spring Data Neo4j do dự án định nghĩa. Code cần mapping/cấu hình và kiểm chứng generated query/transaction trong phiên bản SDN thực tế.

### 20.1. Vì sao `@Transactional(readOnly = true)` quan trọng?

Nếu custom `@Query` không có read-only intent, tầng Spring Data có thể vận hành theo default write-mode để hỗ trợ query có thể ghi. Đánh dấu read-only cho phương thức **thật sự chỉ đọc** cho phép tầng SDN/driver chọn read routing hợp lý theo behavior của version.

**Không** đánh dấu read-only cho phương thức Cypher có `MERGE`, `CREATE`, `SET`, `DELETE`, procedure ghi hoặc side effect khác.

### 20.2. Service transaction ngoài cùng có thể quyết định context

Nếu service gọi nhiều repository methods trong một `@Transactional` outer scope, việc transaction đó readOnly hay write ảnh hưởng unit of work. Một method bên trong annotate read-only không nhất thiết tạo transaction routing READ mới nếu nó tham gia outer write transaction.

Cần kiểm tra propagation và Neo4jTransactionManager thực tế, không chỉ nhìn annotation ở một method.

### 20.3. `@Transactional` không phải toàn cục khi có nhiều transaction manager

Một Spring Boot application có thể đồng thời dùng MongoDB, Neo4j, Cassandra và RDBMS. Nếu có nhiều transaction managers, phải biết annotation nào gắn với **Neo4j transaction manager** và tài nguyên nào tham gia.

Không suy rằng một @Transactional bao Neo4j + MongoDB + Redis thành transaction phân tán; mỗi kho có boundary riêng nếu không có một cơ chế phối hợp đã được thiết kế rõ.

### 20.4. Spring Data giữ causal bookmarks theo ngữ cảnh được hỗ trợ

SDN có cơ chế bookmark management cho các chuỗi transaction tương ứng, nhưng **không mặc định mọi request HTTP độc lập** có một causal chain toàn hệ. Khi cần read-your-writes qua async jobs hoặc giữa tiến trình, thiết kế causal token/operation ID phù hợp và kiểm chứng thực tế.

## 21. Định tuyến read/write trong kiến trúc application

Đưa intent vào ranh giới method/service thay vì phân tích chuỗi Cypher bằng regex.

Một hướng thiết kế:

```java
public interface GraphReadPort {
    List<String> followedProductIds(String userId);
}

public interface GraphWritePort {
    void follow(String userId, String productId);
}
```

Adapter:

```text
GraphReadPort   -> executeRead / RoutingControl.READ
GraphWritePort  -> executeWrite / RoutingControl.WRITE
```

Ưu điểm:

- Code review nhận biết command nào phải ghi.
- Metrics read/write tách được.
- Retry/idempotency policy gắn với write intents.
- Test read/write route rõ mục đích.
- Không vô tình chạy query read-only trên primary vì đường mặc định.

### 21.1. Tránh một hàm `runCypher(String query)` cho mọi use case

Anti-pattern:

```java
public List<Map<String, Object>> execute(String cypher) {
    // Không biết query là read, write, schema, procedure...
    return runAndCollect(cypher);
}
```

Một API generic mất khả năng phân quyền, tối ưu routing, deadline và idempotency. Nếu cần một query executor chung cho tooling, hãy yêu cầu **declared query intent**, whitelist và giới hạn quyền rõ ràng.

### 21.2. Tên command không đủ để nhận dạng

`findAndMarkViewed` không phải read-only vì có side effect. `MERGE` cũng là write dù chỉ “lấy hoặc tạo” node. Một `CALL procedure` có thể ghi dữ liệu dù truy vấn bắt đầu bằng `CALL` hoặc `MATCH`.

Đọc code Cypher, quyền procedure và kết quả mong muốn là nguồn xác định mode.

## 22. Bảo mật: read routing không thay role READ

Phân biệt hai lớp:

- **Routing:** driver chọn nơi gửi transaction.
- **Authorization:** Neo4j xác định user/role được làm gì trên database/node/relationship/properties.

Không dùng `SessionConfig.withDefaultAccessMode(READ)` như biện pháp bảo vệ endpoint public khỏi các câu Cypher ghi. Với database/proxy/server-side routing tùy cấu hình, một thao tác được gửi read mode không nên được xem là một lệnh cấm bảo mật chắc chắn.

Cần:

1. Tài khoản/role riêng cho read-only service khi phù hợp.
2. Không cho application role quyền schema/admin không cần thiết.
3. Parameterize values; không nối tên node/user ID vào Cypher.
4. Giới hạn nhãn/relationship types nếu query builder dynamic.
5. Kiểm tra tenant/owner trong query và authorization layer.
6. Mã hóa transport bằng URI/TLS được deployment yêu cầu.
7. Không log password/token hoặc raw sensitive properties.
8. Kiểm soát các procedure có side effects và quyền thực thi.
9. Tách secrets cho production/dev và quản lý rotation.
10. Audit những lệnh write/schema có rủi ro lớn.

### 22.1. Query parameter và Cypher injection

Không:

```java
String cypher =
    "MATCH (u:User {userId: '" + userInput + "'}) RETURN u";
```

Dùng:

```java
tx.run("""
    MATCH (u:User {userId: $userId})
    RETURN u.userId AS id
    """, Map.of("userId", userInput));
```

Bind values giúp tách query structure và data. Nếu query cần dynamic relationship type/label, không luôn có thể dùng parameter ở mọi cú pháp/version; hãy dùng whitelist hoặc cú pháp dynamic được hỗ trợ và test theo Neo4j version.

### 22.2. Routing theo tenant/database phải validate

Nếu app chọn database theo tenant, đừng đặt:

```java
.withDatabase(httpRequest.getParameter("database"))
```

mà không xác thực mapping tenant → database. Tên database là **đích của dữ liệu**, không chỉ một filter hiển thị.

## 23. Hiệu năng: read routing giúp gì và không giúp gì?

Khai báo read routing đúng có thể giúp phân phối read-heavy workload ra các thành viên phục vụ đọc, giảm áp lực trên tuyến ghi. Nhưng performance phụ thuộc thêm query plan, index, graph density và kích thước kết quả.

| Vấn đề | Routing có giúp không? | Biện pháp khác cần thiết |
| --- | --- | --- |
| Mọi query READ bị gửi WRITE mặc định | Có thể giảm tải tuyến ghi | Dùng `executeRead` hoặc `RoutingControl.READ` |
| Một `MATCH` không có index cho identity | Không sửa được query plan | Constraint/index, `PROFILE`/`EXPLAIN` |
| Traversal fan-out quá lớn | Chỉ phân bổ chi phí | Giới hạn depth, cardinality, query model |
| Client gọi mỗi node một query | Không tự loại N+1 queries | Cypher `UNWIND`/batch + mapping |
| Transaction READ kéo dài | Có thể chiếm connection lâu | Stream/consume đúng, giới hạn transaction |
| Replica chưa bắt kịp bookmark | Có thể tăng độ trễ causal read | Theo dõi lag và chọn SLO phù hợp |
| Writer/leader bận do nhiều updates | READ routing giảm một phần read load | Cải thiện write model/transaction batching |
| Connection pool đầy | Không tự mở rộng pool | Backpressure, close session/result, capacity |
| Hot relationship pattern | Không chữa contention | Identity/uniqueness/locking model |

### 23.1. Chọn index trước khi tăng số reader

Ví dụ find theo user ID:

```cypher
MATCH (u:User {userId: $userId})
RETURN u.userId;
```

Nên có uniqueness constraint hoặc index phù hợp trên `:User(userId)` khi đây là identity lookup phổ biến. Cần dùng `EXPLAIN`/`PROFILE` trên dữ liệu gần production để xác minh index scan/seek và cardinality, thay vì phỏng đoán query nhanh vì có routing.

### 23.2. Đừng dùng `list()` cho graph trả hàng triệu node

Một transaction callback:

```java
return session.executeRead(tx ->
    tx.run("MATCH (n) RETURN n").list()
);
```

có thể làm materialize một lượng dữ liệu khổng lồ trong JVM. Khi UI cần 50 kết quả, hãy thiết kế pagination/cursor hoặc truy vấn theo identity, không tải cả database rồi cắt Java list.

### 23.3. `UNWIND` giúp giảm số round trips khi ghi hàng loạt

Thay vì một transaction/query cho từng event:

```cypher
UNWIND $events AS event
MATCH (u:User {userId: event.userId})
MATCH (p:Product {productId: event.productId})
MERGE (u)-[:FOLLOWS]->(p);
```

Trong Java, truyền `List<Map<String,Object>>` có giới hạn kích thước qua `Map.of("events", chunk)`. Cần chunk để bảo vệ transaction memory/time và tránh hotspot; `UNWIND` không tự khiến side effects exactly once khi retry/duplicate events.

### 23.4. Routing không bảo đảm cân bằng tải tuyệt đối

Các reader không nhất thiết nhận số request bằng nhau. Driver có routing policy, member availability, connection pool, transaction lifetime và cache khác nhau. Đo **per-member traffic** cùng application throughput, không chỉ số “read mode” trên code.

## 24. Connection pool, session concurrency và timeout

Một `Driver` thường quản lý connection pool; session borrow connection khi cần rồi trả lại khi transaction/result hoàn tất.

Các nguyên tắc:

1. Tạo một Driver có lifecycle theo application, không tạo mới mỗi request.
2. Mỗi concurrent unit of work có **session riêng**; không chia Session qua threads.
3. Dùng try-with-resources để đóng session kể cả khi exception.
4. Consume result và đóng transaction đúng lúc.
5. Giới hạn số transaction đang chạy; không tạo vô hạn futures.
6. Chọn timeout/transaction timeout/retry time budget theo SLA.
7. Theo dõi connection acquisition time, pool utilization và active transactions.
8. Nếu gặp timeout, không tự suy transaction đã rollback khi commit ACK có thể đã mất.

### 24.1. Ví dụ TransactionConfig

```java
import java.time.Duration;
import java.util.Map;
import org.neo4j.driver.TransactionConfig;

var txConfig = TransactionConfig.builder()
    .withTimeout(Duration.ofSeconds(5))
    .withMetadata(Map.of(
        "operation", "findFollowedProducts",
        "component", "graph-read-service"
    ))
    .build();

try (var session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    var skus = session.executeRead(tx ->
        tx.run("""
            MATCH (u:User {userId: $userId})
                  -[:FOLLOWS]->(p:Product)
            RETURN p.productId AS id
            """, Map.of("userId", userId))
            .list(r -> r.get("id").asString()),
        txConfig
    );
}
```

`withMetadata` có thể hỗ trợ truy vết transaction ở server. Chỉ gửi metadata **không chứa PII/secrets** và không tạo hàng triệu label/cardinality khác nhau.

### 24.2. Timeout khác transaction retry timeout

Driver có thể có chính sách thời gian retry managed transaction; server transaction timeout còn giới hạn công việc của transaction đang chạy. HTTP deadline phía ngoài cần được tính vào **end-to-end budget**; nếu API gateway đã timeout nhưng database vẫn xử lý, application phải có idempotency/đối soát phù hợp.

Không tăng `maxTransactionRetryTime` vô hạn để chữa cluster mất leader kéo dài.

### 24.3. ResultSummary dùng làm observability, không chỉ success flag

Từ `Result.consume()` hoặc kết quả `executableQuery()` có thể nhận summary/counters. Các số như `nodesCreated`, `relationshipsCreated` hoặc `containsUpdates()` hữu ích để quan sát mutation.

Nhưng không suy rằng “nodesCreated=0” là thất bại: `MERGE` có thể match node đã tồn tại và không tạo node mới. Với use case create-only hoặc uniqueness conflict, cần transaction/constraint/operation ID và policy outcome riêng.

## 25. Lỗi driver: chọn retry/reconcile dựa trên bằng chứng

Những nhóm lỗi cần tách:

| Tình huống | Ứng xử thích hợp |
| --- | --- |
| Syntax/invalid Cypher | Sửa code/query, không retry như lỗi mạng |
| Validation/constraint violation | Map lỗi nghiệp vụ khi có bằng chứng |
| Authentication/authorization failure | Lỗi bảo mật/cấu hình, không đổi route để lách |
| No writable member/cluster unavailable | Bounded retry hoặc trả service unavailable |
| Connection lost trước/đang commit | Có thể UNKNOWN, cần đối soát |
| SessionExpired/transient routing issue | Để managed transaction retry khi phù hợp, giới hạn time budget |
| Read query không có result | Không có record match theo query, khác timeout |
| Read mode gặp write query | Sai intent/routing hoặc permission/config; sửa code |
| Bookmark wait quá hạn | Không mặc định dữ liệu không tồn tại, có thể replica lag |

### 25.1. Phân loại Neo4jException theo code/status

Các phiên bản Java Driver có nhóm exception như `Neo4jException`, `ServiceUnavailableException`, `SessionExpiredException` và các mã lỗi do server trả. Nếu dùng:

```java
try {
    return readGraph(driver, userId);
} catch (org.neo4j.driver.exceptions.Neo4jException e) {
    String code = e.code();
    // Map code vào nhóm lỗi có chủ đích.
    throw e;
}
```

hãy dùng **mã lỗi/status được hỗ trợ** thay vì phân loại bằng so sánh văn bản thông báo. Error code/GQL status có thể khác theo Neo4j version, cần test tương thích.

### 25.2. Không tự làm retry loop vô hạn quanh managed transaction

Anti-pattern:

```java
while (true) {
    try {
        session.executeWrite(tx -> performWrite(tx));
        break;
    } catch (Exception ignored) {
        // Gây retry storm, nuốt cả lỗi validation.
    }
}
```

Bên trong managed transaction, driver đã có cơ chế retry cho một số transient errors. Retry phía application phải biết **retry owner**, deadline, số attempts, backoff/jitter và operation ID.

### 25.3. Không biến write timeout thành “chưa ghi”

```text
Client gửi CREATE relationship
Server COMMIT
Network ngắt trước ACK
Client thấy exception
```

Nếu gửi lại `CREATE` với relationship ID mới, có thể tạo duplicate. Nếu dùng `MERGE`/constraint/idempotency key, có thể giảm rủi ro nhưng vẫn phải phân biệt outcome “đã có vì chính intent” với “đã có từ intent khác”.

### 25.4. Error boundary nên có kết quả rõ ràng

Ví dụ:

```java
public enum GraphWriteOutcome {
    APPLIED,
    ALREADY_APPLIED,
    CONFLICT,
    NOT_FOUND,
    REJECTED,
    UNKNOWN
}

public record GraphCommandResult(
    String operationId,
    GraphWriteOutcome outcome,
    String safeErrorCode
) {}
```

Không phải mọi use case đều cần sáu trạng thái. Nhưng khi có retry/failover, một Boolean `success=false` thường không đủ để phân biệt conflict với outcome chưa rõ.

## 26. Kiểm thử routing trên cluster thật hoặc môi trường tương đương

Unit tests mock `driver.session()` chỉ chứng minh ứng dụng gọi đúng API, **không** chứng minh cluster đã route tới nơi phù hợp.

Ma trận:

| Kịch bản | Điều cần xác minh |
| --- | --- |
| URI `neo4j://`, cluster khỏe | Driver khám phá routing table theo cấu hình |
| URI `bolt://`, host cố định | Không giả định client routing sang host khác |
| `executeRead` từ Java | Query đọc thành công ở READ route |
| `executeWrite` từ Java | Ghi thành công ở WRITE route |
| `executableQuery()` không cấu hình READ | Mặc định WRITE, dù Cypher MATCH |
| `executableQuery()` `RoutingControl.READ` | Read route được lựa chọn |
| `Session.run()` default WRITE | Không tự parse Cypher thành READ |
| `Session.run()` với `AccessMode.READ` | Read-only implicit transaction theo session mode |
| `executeWrite` trong session READ-default | Managed write override session default |
| `executeRead` trong session WRITE-default | Managed read override session default |
| Query WRITE bị cố chạy ở READ | Xử lý lỗi/permission, không coi READ là ACL |
| Session A ghi, Session B đọc không bookmark | Đo hành vi stale read theo failure/lag model |
| Session B có bookmark từ A | Đảm bảo causal dependency theo contract |
| Mix executableQuery + Session | Chia sẻ bookmark manager khi cần |
| Primary rời cluster giữa write | Routing refresh và retry outcome |
| Connection mất khi commit | Không báo sai rollback; idempotency/reconcile |
| Reader không theo kịp bookmark | Đo wait/timeout, không trả missing data giả |
| Wrong database name | Phát hiện lỗi/schema mismatch trước trả thành công |
| Advertised address không reachable | Kết nối seed có thể thành công nhưng routing fail |
| TLS hostname/cert mismatch | Fail close, không tự bỏ TLS |
| Session dùng đồng thời nhiều threads | Test tránh data race bằng session-per-task |
| Slow query / large result | Có backpressure, không materialize vô hạn |
| Spring @Transactional(readOnly=true) | Đường SDN thực hiện READ routing phù hợp |
| Spring outer WRITE transaction | Inner read không tự biến transaction ngoài thành READ |
| Neo4j role read-only | Không có quyền write kể cả cố WRITE route |
| Multi-store workflow | Không có giả định commit Neo4j đồng nghĩa Redis/MongoDB commit |

### 26.1. Đo tuyến phục vụ mà không hardcode server name

Tùy driver/server version, có thể quan sát `ResultSummary.server().address()` hoặc driver/debug logs và metrics theo cluster member. Một test integration có thể ghi lại server đã phục vụ transaction READ/WRITE, sau đó đối chiếu với topology/role hiện hành.

Không assert “read phải được phục vụ bởi địa chỉ X cố định”; read route có thể đi qua primary hoặc secondary, và driver refresh theo trạng thái cụm.

### 26.2. Kiểm thử causal consistency

Một test có ba bước:

1. Session A ghi một node/relationship với ID duy nhất.
2. Lấy bookmark sau commit.
3. Session B với bookmark chạy `executeRead`, xác minh thấy dữ liệu mới.

Đo cả latency, chờ propagation và lỗi khi member phục vụ đọc chậm.

### 26.3. Chaos test failover có operation IDs

Tạo một tập operation ID:

```text
op-001, op-002, ..., op-500
```

Ghi có xác nhận từng ID, ngắt primary ở các điểm khác nhau rồi kiểm tra số operations đã ACK và các operations UNKNOWN. Nếu thấy một attempt có thể đã commit nhưng client timeout, retry phải dùng cùng operation ID, không tạo random ID mới.

### 26.4. Test callback side effects

Đặt một fake email publisher bên trong managed transaction ở môi trường test và mô phỏng transient retry để **chứng minh thiết kế sai có thể gọi publisher nhiều lần**; sau đó di chuyển side effect ra workflow/outbox có idempotency và test lại.

Không cần gây lỗi trên production hoặc tự sát hệ thống để chứng minh.

## 27. Tình huống thực hành

### Bài tập A: 90% traffic là đọc, nhưng primary quá tải

Service chỉ chạy `MATCH ... RETURN` qua `session.run()` mặc định. Cluster có nhiều readable members nhưng CPU primary cao.

**Yêu cầu:** xác định nguyên nhân có thể và sửa Java API.

**Gợi ý:** implicit transaction mặc định WRITE routing, driver không parse Cypher. Chuyển sang `executeRead` hoặc session `AccessMode.READ`, hoặc `executableQuery` với `RoutingControl.READ`. Kiểm tra index/plan trước khi kết luận routing là nguyên nhân duy nhất.

### Bài tập B: `bolt://` tới host cũ sau failover

Production cấu hình `bolt://node-a:7687` dù có cluster. Node A chết; Java liên tục báo unavailable.

**Yêu cầu:** giải thích vì sao driver không tự khám phá primary mới theo client routing table.

**Gợi ý:** `bolt://` direct connection. Dùng URI `neo4j://` và seed/routing config được cluster hỗ trợ, kiểm tra advertised addresses và TLS, diễn tập failover.

### Bài tập C: READ ngay sau WRITE không thấy dữ liệu

Session A ghi follow thành công; Session B độc lập query qua READ route nhưng chưa thấy relationship.

**Yêu cầu:** phân tích và đề xuất causal control.

**Gợi ý:** bookmark từ A → B, hoặc dùng cùng session/chung BookmarkManager. Nếu UI đòi read-your-writes, không tự bỏ bookmark để lấy stale result nhanh hơn.

### Bài tập D: Write query trong `executeRead`

Một service gọi:

```cypher
MATCH (u:User {userId:$id})
SET u.lastSeenAt=datetime()
RETURN u
```

nhưng bọc bằng `executeRead`.

**Gợi ý:** query có mutation dù bắt đầu MATCH. Dùng WRITE transaction; không coi route READ là security rule.

### Bài tập E: Email được gửi hai lần

Callback `executeWrite` tạo order node và gọi email service trước khi callback trả. Driver retry transaction do lỗi transient.

**Gợi ý:** callback có thể chạy lại. Không gửi side effect ngoài Neo4j trong callback; dùng outbox/operation ID/idempotent dispatch.

### Bài tập F: Bookmark có làm mọi read luôn mới nhất?

Một client có bookmark sau khi ghi A. Một client khác vừa commit B đồng thời; reader với bookmark A thực hiện query.

**Gợi ý:** bookmark bảo đảm causal dependency liên quan A, không mặc nhiên chứng minh đã thấy mọi write B không có quan hệ nhân quả.

### Bài tập G: Một Spring @Query đọc bị chạy hướng ghi

Repository có custom `@Query` đọc nhưng không đánh dấu `@Transactional(readOnly=true)`, server logs cho thấy traffic đọc dồn vào write member.

**Gợi ý:** kiểm tra SDN default transaction semantics và outer service transaction; đánh dấu readOnly ở phương thức/service đúng mức, verify behavior trên cluster/version thật.

### Bài tập H: URI TLS không hợp lệ

Ứng dụng có URI secure `neo4j+s://...` nhưng gặp chứng chỉ lỗi. Một developer đề nghị đổi sang `neo4j://` cho nhanh.

**Gợi ý:** sai giải pháp bảo mật. Xác minh hostname/cert chain, thời hạn cert, trust store, scheme theo provider; không bỏ encryption/authentication chỉ để vượt một sự cố cấu hình.

### Bài tập I: Ghi quan hệ và cập nhật Redis cache

Neo4j commit follow thành công, Redis invalidation thất bại.

**Gợi ý:** không có transaction chung. Dùng versioned projection/invalidation retry, outbox hoặc reconciliation; không rollback Neo4j bằng giả định từ lỗi Redis.

### Bài tập J: Kết quả timeout khi commit không rõ

Java gửi transaction tạo relationship mới, mất ACK. Application retry và mỗi lần dùng một random event ID mới.

**Gợi ý:** nguy cơ duplicate. Giữ operation ID/business key cố định, uniqueness constraint và kiểm tra intent/reconcile; driver routing không giải quyết idempotency.

## 28. Checklist code review Neo4j read/write routing

1. **Connection URI là `neo4j://` hay `bolt://`?** Có đúng deployment và yêu cầu routing?
2. **TLS** dùng scheme được phê duyệt? Không bypass certificate validation?
3. **Advertised addresses** và DNS có reachable từ pods/clients?
4. Có xác định rõ **database** bằng SessionConfig/QueryConfig không?
5. Driver có lifecycle singleton và verify connectivity ở startup hợp lý không?
6. Session có ngắn hạn, đóng đúng và không chia nhiều threads không?
7. Query thuần đọc có dùng `executeRead`/`RoutingControl.READ` không?
8. Query ghi có dùng `executeWrite`/write route đúng không?
9. Có ai mặc định rằng `Session.run` tự phân tích Cypher để route READ không?
10. Có ai mặc định `Driver.executableQuery` tự route READ không?
11. Query bắt đầu `MATCH` nhưng có `SET/MERGE/CREATE/DELETE` hay procedure ghi?
12. Có dùng `readOnly` như quyền bảo mật thay vì Neo4j roles không?
13. Có cần **read-your-writes** giữa transactions/sessions không?
14. Nếu có, bookmark/BookmarkManager được truyền đúng và có test không?
15. Có chấp nhận read replica lag ở các endpoint phù hợp không?
16. Transaction callback có thể retry không? Có side effect ngoài database?
17. ID/operationId có giữ cố định qua các lần retry/failover không?
18. Có uniqueness constraint thích hợp cho `MERGE`/business key không?
19. Có dùng managed transaction cho work unit cần atomicity trong Neo4j không?
20. Có trường hợp cần implicit transaction như `CALL IN TRANSACTIONS` không?
21. Kết quả `Result` được consume/map trước khi đóng session/transaction?
22. Có giới hạn result size/fetch/page/transaction timeout?
23. Retry policy nhiều tầng có bounded deadline và backoff không?
24. Application có phân biệt `CONFLICT`, `NOT_FOUND`, `UNKNOWN`, unavailable?
25. Spring Data custom read methods đã đánh dấu `@Transactional(readOnly=true)` đúng mức?
26. Spring transaction managers của Neo4j/MongoDB/RDBMS có được phân biệt?
27. Có ghi metric per-member read/write traffic và failover latency?
28. Có test cluster thật cho routing, bookmark, failover và quyền không?
29. Có kiểm soát tenant/database selection và Cypher parameters?
30. Có hiểu Neo4j transaction không bao Redis, Cassandra, MongoDB không?

## 29. Tóm tắt quyết định

| Nhu cầu | API/mode ưu tiên | Lưu ý |
| --- | --- | --- |
| Một query đọc đơn giản | `driver.executableQuery(... RoutingControl.READ)` | Cấu hình database tường minh |
| Một unit đọc nhiều câu Cypher | `session.executeRead(...)` | Driver route READ và có managed retry |
| Một unit ghi nhiều câu Cypher | `session.executeWrite(...)` | Atomic trong Neo4j, callback retry-safe |
| Callback ghi không trả giá trị | `executeWriteWithoutResult(...)` | Không side effect ngoài Neo4j |
| Read implicit query | `Session.run(...)` với `AccessMode.READ` | Consume result, retry semantics khác |
| Ghi implicit cần cú pháp đặc thù | `Session.run(...)` ở WRITE mode | Hiểu transaction behavior |
| Explicit transaction điều khiển commit | `beginTransaction` | Tự xử lý error/retry |
| Read-your-writes giữa sessions | `lastBookmarks` + `withBookmarks` | Có thể tăng read latency |
| Mix executableQuery và sessions | Chia sẻ BookmarkManager khi cần | Không nối causal chain một cách ngẫu nhiên |
| Spring Data Neo4j read query | `@Transactional(readOnly=true)` phù hợp | Xác minh outer transaction và version |
| Direct host debugging | `bolt://` | Không tự khám phá cluster read/write routing |
| Cluster-aware normal app | `neo4j://` / `neo4j+s://` theo deployment | Routing table, advertised address, TLS |

## 30. Ghi nhớ

- **`neo4j://` khác `bolt://`**: scheme Neo4j dùng khả năng routing/discovery, Bolt scheme kết nối trực tiếp host.
- **`executeRead` và `executeWrite` tuyên bố ý định transaction**, giúp driver chọn đúng read/write route trong cluster.
- **`Session.run()` và `Driver.executableQuery()` không parse Cypher để tự biết query chỉ đọc**; cần READ mode/routing rõ khi sử dụng.
- **Session default mode không override managed transaction mode**: `executeRead`/`executeWrite` chọn mode tương ứng.
- **Read route không nhất thiết là một secondary cố định**; topology/cluster policy quyết định member phục vụ.
- **Read-your-writes cần causal context khi qua nhiều session**; dùng bookmarks hoặc bookmark manager theo version và workflow.
- **Bookmark không phải linearizable snapshot cho toàn ứng dụng**, càng không là transaction xuyên nhiều kho.
- **Managed transaction callback có thể chạy lại**; không gửi email/Kafka/Redis side effect trong callback.
- **Routing không giải quyết duplicate, validation hay authorization**; dùng constraints, operation ID, database roles và retry/reconciliation.
- **Driver dùng chung được, Session không nên chia qua threads**; consume Result và đóng resource đúng cách.
- **Spring Data Neo4j cần read-only transaction ở những query thực sự đọc** để khai thác khả năng route, nhưng không dùng readOnly như security control.
- **Cluster failover có thể khiến commit outcome chưa rõ**; giới hạn retry, giữ idempotency và test trên topology thật.

## 31. Nguồn tham khảo theo phiên bản

Bài dùng thuật ngữ và API của Neo4j Java Driver hiện đại (đặc biệt các phương thức thường gặp trong dòng 5.x/6.x). Trước khi đưa mã vào production, phải đối chiếu phiên bản dependency/server của dự án:

- [Neo4j Java Driver Manual — Connection and clustering](https://neo4j.com/docs/java-manual/current/connect/)
- [Neo4j Java Driver Manual — Connection URI, routing and TLS](https://neo4j.com/docs/java-manual/current/connect-advanced/)
- [Neo4j Java Driver Manual — Query with executableQuery](https://neo4j.com/docs/java-manual/current/query-simple/)
- [Neo4j Java Driver Manual — Managed transactions and access modes](https://neo4j.com/docs/java-manual/current/transactions/)
- [Neo4j Java Driver Manual — Implicit transaction/Session.run](https://neo4j.com/docs/java-manual/current/query-advanced/)
- [Neo4j Java Driver Manual — Bookmarks and causal consistency](https://neo4j.com/docs/java-manual/current/bookmarks/)
- [Neo4j Java Driver Manual — Performance recommendations](https://neo4j.com/docs/java-manual/current/performance/)
- [Neo4j Java Driver Manual — Upgrade notes between driver generations](https://neo4j.com/docs/java-manual/current/upgrade/)
- [Spring Data Neo4j Reference — FAQ: read-only transactions and cluster](https://docs.spring.io/spring-data/neo4j/reference/faq.html)
- [Neo4j Operations Manual — Cluster routing](https://neo4j.com/docs/operations-manual/current/clustering/setup/routing/)

Đặc biệt, API bookmarks và retry của implicit transaction có thay đổi giữa các dòng driver. Không copy một phương thức từ driver 6.x vào dự án 4.x mà không kiểm tra tương thích. **Bài hoàn thành bước viết Knowledge; kiểm thử trên cluster thật và vòng Content QA học thuật được thực hiện ở giai đoạn tiếp theo của quy trình module.**
