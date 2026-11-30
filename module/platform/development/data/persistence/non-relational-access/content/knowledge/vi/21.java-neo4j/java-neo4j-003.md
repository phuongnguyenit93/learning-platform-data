# Giao dịch được quản lý và khả năng hàm xử lý được gọi lại

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Giải thích **managed transaction** của Neo4j Java Driver và lý do `Session.executeRead(...)` hoặc `Session.executeWrite(...)` có thể **gọi lại transaction callback nhiều lần** khi gặp lỗi có thể retry.
- Phân biệt transaction được quản lý, **explicit transaction** và **auto-commit query**, gồm phạm vi ACID, routing, điều kiện commit/rollback và cách tiêu thụ `Result`.
- Viết Java sử dụng `Driver`, `Session`, `TransactionContext`, prepared-style Cypher parameters và kết quả trả về là **DTO đã materialize**, không mang `Result` sống ra khỏi callback.
- Phân loại **một lần callback được chạy** với **một lần nghiệp vụ đã commit**; tránh các side effect ngoài Neo4j, random ID mới, biến đếm hoặc cache mutation không an toàn khi callback được gọi lại.
- Thiết kế **idempotency key, unique constraint, operation receipt**, kiểm tra fingerprint và quy trình đối soát khi kết quả commit chưa rõ.
- Xử lý timeout, lỗi transient, conflict, mất kết nối, deadlock, retry budget và lỗi nghiệp vụ theo đúng ý nghĩa.
- Nêu giới hạn của transaction Neo4j đối với Redis, Cassandra, MongoDB, message broker, email và các read model đồng bộ bất đồng bộ.
- Kiểm thử concurrent writers, callback retry, dữ liệu không bị ghi trùng, causal bookmark, cluster routing và lỗi trả lời sau commit.

## 1. Một transaction callback không nhất thiết chỉ chạy một lần

Module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** tìm hiểu Java truy cập MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá index, giao dịch, nhất quán, khả năng mở rộng và xử lý lỗi.

Trong chương **Java và Neo4j**, Neo4j Driver có một API rất tiện:

~~~java
try (var session = driver.session()) {
    String result = session.executeWrite(tx -> {
        // Chạy Cypher trong transaction do driver quản lý.
        return "done";
    });
}
~~~

Từ khóa quan trọng không phải chỉ là `executeWrite`, mà là **managed transaction**: driver quản lý việc bắt đầu transaction, thực hiện callback, commit hoặc rollback và **retry toàn bộ callback trong những trường hợp lỗi phù hợp** theo chính sách và giới hạn thời gian retry.

Vì thế, callback này:

~~~java
session.executeWrite(tx -> {
    graphUpdate(tx);
    sendWelcomeEmail();  // NGUY HIỂM!
    return true;
});
~~~

không an toàn. Nếu Neo4j báo lỗi có thể retry sau khi email đã gửi, driver có thể **chạy lại callback**, khiến email được gửi nhiều lần. Nếu Neo4j commit rồi mất phản hồi, ứng dụng cũng phải xử lý một kết quả chưa rõ, không mặc định DB chưa ghi.

### 1.1. Mô hình tinh thần đúng

~~~mermaid
sequenceDiagram
    participant J as Java service
    participant D as Neo4j Driver
    participant N as Neo4j
    J->>D: executeWrite(callback)
    D->>N: BEGIN transaction attempt 1
    D->>N: Cypher từ callback
    N-->>D: Transient/retryable failure
    D->>N: Rollback/cleanup attempt 1
    Note over D: Driver quyết định retry còn hợp lệ
    D->>N: BEGIN transaction attempt 2
    D->>N: Cypher từ callback được gọi lại
    N-->>D: Query OK
    D->>N: COMMIT
    N-->>D: Commit OK
    D-->>J: Kết quả callback attempt thành công
~~~

Sơ đồ diễn tả **một trường hợp có thể xảy ra**, không bảo đảm mọi lỗi đều được retry và không có nghĩa mọi lần thử trước đó đã rollback chắc chắn khi server mất kết nối.

### 1.2. Ba ý nghĩa không được đánh đồng

| Khái niệm | Câu hỏi trả lời | Không suy ra được |
| --- | --- | --- |
| **Callback invocation** | Java đã chạy đoạn lambda bao nhiêu lần? | Neo4j đã commit tương ứng bao nhiêu lần |
| **Transaction commit** | Một transaction Neo4j đã commit chưa? | Side effect HTTP/email đã chạy đúng một lần |
| **Business operation** | Lệnh nghiệp vụ `op-117` cần có hiệu ứng bao nhiêu lần? | Driver tự deduplicate theo operation ID |

**Một callback có thể chạy lại; dữ liệu Neo4j có thể được rollback ở một attempt; side effect ngoài database không tự rollback.** Do đó, transaction callback phải được thiết kế có thể gọi lại an toàn.

## 2. Ba cách thực thi Cypher từ Java Driver

### 2.1. So sánh tổng quan

| Cách | API minh họa | Phù hợp | Lưu ý |
| --- | --- | --- | --- |
| **Auto-commit query** | `session.run(cypher, params)` | Một query đơn giản | Commit gắn với lifecycle/result consumption; không tự bao nhiều câu query |
| **Explicit transaction** | `session.beginTransaction()` | Muốn tự quản lý commit/rollback và từng bước | App chịu trách nhiệm commit, rollback, timeout, retry |
| **Managed transaction** | `session.executeRead(tx -> ...)`, `executeWrite(tx -> ...)` | Logic nhiều Cypher cần transaction và retry được quản lý | Callback có thể được gọi lại; phải replay-safe |

Neo4j cũng có API cấp cao như `Driver.executableQuery(...)` trong những phiên bản Driver hiện đại. Nó có các tiện ích riêng về execution, routing, parameter, transaction management. Bài này tập trung vào **callback của managed transaction**, không xem mọi API execution có cùng contract.

### 2.2. Auto-commit: một query, lifecycle riêng

~~~java
try (var session = driver.session()) {
    var result = session.run("""
        MATCH (d:Device {key: $key})
        RETURN d.status AS status
        """, org.neo4j.driver.Values.parameters(
                "key", "factory-a|pump-07"));

    String status = result.single()
            .get("status").asString();
}
~~~

`session.run(...)` thực hiện một query trong **auto-commit transaction**. Đối với kết quả lazy, phải chú ý **tiêu thụ `Result` và lifecycle session**, không đóng session rồi mới cố iterate kết quả.

Không nên ghép:

~~~java
session.run("MATCH ... RETURN ...");
session.run("MATCH ... SET ...");
~~~

rồi mặc định hai query chạy trong **cùng một transaction ACID**. Nếu nghiệp vụ cần cùng commit/rollback, hãy dùng managed hoặc explicit transaction.

### 2.3. Explicit transaction: tự điều khiển kết thúc

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Transaction;
import org.neo4j.driver.Values;

final class ExplicitNeo4jExample {
    static void changeStatus(
            Driver driver, String deviceKey, String nextStatus) {

        try (Session session = driver.session();
             Transaction tx = session.beginTransaction()) {

            long changed = tx.run("""
                MATCH (d:Device {key: $key})
                SET d.status = $status
                RETURN count(d) AS changed
                """, Values.parameters(
                    "key", deviceKey,
                    "status", nextStatus))
                .single().get("changed").asLong();

            if (changed != 1) {
                throw new IllegalStateException(
                        "Expected exactly one device");
            }

            tx.commit();
        }
    }
}
~~~

Với explicit transaction, **ứng dụng quyết định** gọi `commit()`. Khi không commit và transaction bị đóng, phần việc chưa commit được rollback theo lifecycle/semantics tương ứng. App phải tự cài **retry khi phù hợp**, không giả định `beginTransaction` sẽ tự gọi lại lambda vì nó không có lambda managed.

Một `commit()` trả lỗi sau khi request đã gửi **không luôn chứng minh** commit thất bại. Phần xử lý kết quả chưa rõ vẫn cần idempotency/đối soát.

### 2.4. Managed transaction: driver quản lý attempts

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

final class ManagedNeo4jExample {
    static long countDevices(Driver driver, String tenantId) {
        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run("""
                    MATCH (d:Device {tenantId: $tenantId})
                    RETURN count(d) AS total
                    """, Values.parameters(
                            "tenantId", tenantId))
                  .single().get("total").asLong()
            );
        }
    }
}
~~~

Driver có thể bắt đầu transaction mới và gọi lại callback khi gặp lỗi retryable. **Không có bảo đảm callback chỉ chạy đúng một lần**.

### 2.5. Các tên API theo thế hệ Driver

Các ứng dụng cũ có thể dùng `readTransaction`/`writeTransaction`. Ở Neo4j Java Driver đời mới, ưu tiên `executeRead`/`executeWrite` theo API tương ứng và kiểm tra version migration. Không chỉ đổi tên method theo tìm-kiếm/thay-thế nếu mã cũ dựa vào hành vi/transaction config khác.

Các ví dụ Java trong bài lấy phong cách **Neo4j Java Driver 5/6 hiện đại**, dùng `org.neo4j.driver.*`; cần chọn dependency đồng bộ với phiên bản Neo4j server/Spring Data Neo4j đang triển khai.

## 3. Khởi tạo Driver, Session và transaction đúng phạm vi

### 3.1. Một Driver lâu sống, nhiều Session ngắn sống

~~~java
import java.time.Duration;
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Config;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jApplication implements AutoCloseable {
    private final Driver driver;

    public Neo4jApplication(
            String uri, String user, String password) {
        Config config = Config.builder()
                .withMaxTransactionRetryTime(
                        Duration.ofSeconds(15))
                .build();

        this.driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password), config);
        driver.verifyConnectivity();
    }

    public String getStatus(String deviceKey) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx ->
                    tx.run("""
                        MATCH (d:Device {key: $key})
                        RETURN d.status AS status
                        """, org.neo4j.driver.Values.parameters(
                            "key", deviceKey))
                        .single().get("status").asString());
        }
    }

    @Override
    public void close() {
        driver.close();
    }
}
~~~

`Driver` quản lý connection pool, metadata/routing và phù hợp chia sẻ giữa các yêu cầu. **`Session` không phải đối tượng nên dùng đồng thời từ nhiều thread**; tạo session cho một đơn vị công việc/transaction. Không tạo `Driver` mới cho mỗi HTTP request.

### 3.2. URI và định tuyến

| URI minh họa | Mục đích |
| --- | --- |
| `neo4j://host:7687` | Routing mode, driver có thể khám phá cluster và chọn server theo read/write |
| `neo4j+s://host:7687` | Routing kèm kết nối TLS đã xác thực theo chế độ hỗ trợ |
| `bolt://host:7687` | Kết nối trực tiếp đến địa chỉ Bolt |
| `bolt+s://host:7687` | Direct Bolt + TLS theo chế độ hỗ trợ |

Trong cluster, `executeRead` thường giúp driver chọn read routing phù hợp; `executeWrite` dùng đường ghi. Tuy nhiên **routing không chứng minh read có dữ liệu mới nhất theo mọi trường hợp**. Replica lag, bookmark, topology, sự cố kết nối và cấu hình đều quan trọng.

Không đưa username/password trực tiếp vào source. Dùng environment/secret manager, TLS và phân quyền database tối thiểu.

### 3.3. Chọn database tường minh

~~~java
SessionConfig config = SessionConfig.forDatabase("neo4j");
try (Session session = driver.session(config)) {
    // executeRead / executeWrite
}
~~~

Chọn database tường minh thường tốt hơn phụ thuộc user-home database khi ứng dụng multi-database. Nhưng **database name không thay tenant authorization**: nếu nhiều tenant cùng nằm trong một database, mỗi Cypher vẫn phải lọc tenant hoặc khóa định danh được đảm bảo thuộc đúng tenant.

### 3.4. Callback không được giữ Session/Transaction ra ngoài

Sai:

~~~java
var session = driver.session();
var holder = new java.util.concurrent.atomic.AtomicReference<
        org.neo4j.driver.Result>();

session.executeRead(tx -> {
    holder.set(tx.run("MATCH (d:Device) RETURN d"));
    return null;
});

// Sai: Result đã bị tách khỏi transaction callback.
var records = holder.get().list();
session.close();
~~~

`Result` là luồng/lazy cursor gắn với transaction/session. Khi callback kết thúc, driver cần commit/rollback/cleanup; dữ liệu chưa được materialize không còn một lifecycle an toàn để trả cho caller.

Đúng:

~~~java
record DeviceSummary(String key, String status) {}

java.util.List<DeviceSummary> listDevices(
        Session session, String tenantId) {
    return session.executeRead(tx ->
        tx.run("""
            MATCH (d:Device {tenantId: $tenantId})
            RETURN d.key AS key, d.status AS status
            ORDER BY d.key
            LIMIT 100
            """, org.neo4j.driver.Values.parameters(
                    "tenantId", tenantId))
          .list(r -> new DeviceSummary(
                  r.get("key").asString(),
                  r.get("status").asString()))
    );
}
~~~

Kết quả trả ra là `List<DeviceSummary>` đã materialize bằng giá trị Java thông thường. Dù vậy, **`.list()` trên query không có LIMIT** vẫn có thể gây bùng bộ nhớ; cần giới hạn query và kích thước response.

## 4. Cơ chế retry của managed transaction

### 4.1. Driver retry những gì?

Với `Session.executeRead`/`executeWrite`, driver quản lý attempts và có thể **thực hiện lại cả callback** khi xuất hiện một số lỗi được xác định là transient/retryable, trong ngân sách retry được cấu hình.

Ví dụ các tình huống có thể liên quan:

- Deadlock/lock contention theo mã lỗi transient phù hợp.
- Server không còn phục vụ yêu cầu theo routing/lifecycle.
- Kết nối bị đứt trong quá trình cần xác định lại server/transaction.
- Một số lỗi tạm thời theo phân loại của Driver/Server.

**Không có quy tắc “mọi exception đều retry”.** Lỗi Cypher sai cú pháp, constraint violation không phù hợp retry, lỗi authorization, lỗi mapping hoặc exception nghiệp vụ do callback ném thường không được chữa bằng cách chạy lại y nguyên.

### 4.2. `withMaxTransactionRetryTime` là budget, không phải cam kết số lần

~~~java
Config config = Config.builder()
    .withMaxTransactionRetryTime(Duration.ofSeconds(15))
    .build();
~~~

Nó thiết lập một ngân sách thời gian cho cơ chế retry của managed transaction. Nó **không** nói callback sẽ được gọi đúng ba lần, cũng **không** đồng nghĩa mỗi query trong Neo4j có timeout 15 giây.

Phải phân biệt:

| Tham số/giới hạn | Phạm vi |
| --- | --- |
| API deadline (HTTP/gRPC) | Thời gian caller còn cần kết quả |
| Driver managed transaction retry budget | Khoảng thời gian driver có thể thử lại khi phù hợp |
| Server transaction timeout | Giới hạn sống của transaction phía Neo4j |
| Query execution cost | Thời gian Cypher traverse/expand/aggregate thực tế |
| Connection acquisition/connect timeout | Thời gian lấy/mở connection |
| Retry của application | Một cơ chế độc lập, có thể nhân số attempts |

Nếu API có deadline 2 giây nhưng driver có retry budget 30 giây, code có thể tiếp tục làm việc sau khi caller đã hết thời gian. Cần thiết kế deadline tổng và hủy/cleanup khả thi theo API đang dùng.

### 4.3. Replay toàn callback, không chỉ query gây lỗi

~~~java
session.executeWrite(tx -> {
    tx.run("""
        MATCH (a:Account {key: $a})
        SET a.lastTouchedAt = datetime()
        """, org.neo4j.driver.Values.parameters(
                "a", "shop-a|account-1")).consume();

    tx.run("""
        MATCH (b:Account {key: $b})
        SET b.lastTouchedAt = datetime()
        """, org.neo4j.driver.Values.parameters(
                "b", "shop-a|account-2")).consume();
    return null;
});
~~~

Nếu attempt đầu bị rollback ở bước hai rồi driver retry, **cả bước một và hai** được chạy trong một attempt mới. Vì hai thao tác đều thuộc cùng một transaction, rollback của attempt trước bảo vệ dữ liệu Neo4j chưa commit. Nhưng nếu giữa hai query có HTTP call hoặc ghi Redis, **Neo4j không thể rollback side effect đó**.

### 4.4. Retry không phải “exactly once execution”

~~~text
Attempt 1 callback starts
  Cypher A OK
  Java log counter ++
  HTTP POST to billing OK
  Cypher B triggers retryable error
  Neo4j transaction rolled back

Attempt 2 callback starts
  Cypher A OK
  Java log counter ++
  HTTP POST to billing OK again
  Cypher B OK
  Neo4j commit
~~~

Kết quả: có thể chỉ **một commit trong Neo4j**, nhưng **hai lần gọi billing**. Không suy từ ACID transaction trong graph database rằng hành vi của toàn bộ hệ thống đã đạt exactly-once.

### 4.5. Timeout khi COMMIT có thể để lại kết quả chưa rõ

~~~mermaid
sequenceDiagram
    participant J as Java app
    participant N as Neo4j
    J->>N: BEGIN + CREATE receipt + SET count
    J->>N: COMMIT
    N->>N: Transaction đã commit
    N--xJ: ACK commit bị mất
    Note over J: Kết quả chưa rõ
    J->>N: Retry operation với cùng ID
    Note over J,N: Phải dùng uniqueness/receipt để tránh tác động kép
~~~

Không phải cứ driver nhận `ServiceUnavailableException` hoặc timeout thì có thể khẳng định transaction đã được rollback hoặc chưa từng commit. **Nếu kết quả commit không chắc chắn, idempotency ở cấp nghiệp vụ là tuyến phòng thủ quan trọng.**

## 5. Những side effect tuyệt đối không đặt tùy tiện trong callback

### 5.1. Danh sách rủi ro

| Hành động trong callback | Rủi ro khi callback gọi lại | Cách thay thế |
| --- | --- | --- |
| Gửi email/SMS | Gửi trùng | Outbox + worker có dedup |
| HTTP POST thanh toán | Thanh toán lặp | API idempotency key + workflow/saga |
| Publish Kafka/RabbitMQ | Event phát lặp/không khớp commit | Transactional outbox trong Neo4j hoặc nguồn phù hợp |
| `Redis INCRBY` | Counter tăng hai lần | Outbox/event-id dedup; không cập nhật trực tiếp trong callback |
| Ghi Cassandra counter | Cộng kép khi retry | Event ledger/dedup |
| `UUID.randomUUID()` làm operation ID | Mỗi attempt có ID khác | Tạo operation ID ổn định **trước** callback |
| `Instant.now()` làm business timestamp mỗi attempt | Hai attempts cùng command có timestamp khác | Quyết định thời gian nghiệp vụ ngoài callback khi cần ổn định |
| Ghi file/object storage | File thừa hoặc lệch DB | Staging + outbox/cleanup |
| Mutate `List`/`Map` ngoài callback | Bị append nhiều lần | Tạo accumulator **bên trong** callback hoặc chỉ dùng return value |
| Tăng metric “operation success” | Đếm attempts như successes | Ghi success sau khi executeWrite trả thành công |

Một callback có thể log **attempt diagnostic** ở mức debug nếu biết nó là attempt, nhưng không được ghi “order đã thanh toán thành công” trước khi transaction hoàn tất theo kết quả cuối.

### 5.2. Ví dụ sai với biến ngoài

~~~java
var visited = new java.util.ArrayList<String>();

var result = session.executeRead(tx -> {
    var rows = tx.run("""
        MATCH (d:Device {tenantId: $tenant})
        RETURN d.key AS key
        LIMIT 20
        """, org.neo4j.driver.Values.parameters(
                "tenant", "factory-a"));

    for (var row : rows.list()) {
        visited.add(row.get("key").asString());
    }
    return visited;
});
~~~

Nếu callback được gọi lần thứ hai, `visited` có thể chứa **trùng** key của attempt trước. Dù `executeRead` chỉ đọc graph, callback vẫn có side effect trên bộ nhớ Java.

Sửa:

~~~java
var result = session.executeRead(tx ->
    tx.run("""
        MATCH (d:Device {tenantId: $tenant})
        RETURN d.key AS key
        LIMIT 20
        """, org.neo4j.driver.Values.parameters(
                "tenant", "factory-a"))
      .list(r -> r.get("key").asString())
);
~~~

Mỗi attempt tạo một list **cục bộ**, driver trả lại chỉ kết quả của attempt thành công. Nếu là query lớn, vẫn cần phân trang hoặc streaming có lifecycle rõ, không trả list hàng triệu phần tử.

### 5.3. Chuẩn bị command bất biến trước khi vào callback

~~~java
record RegisterDeviceCommand(
        String operationId,
        String tenantId,
        String deviceId,
        String model,
        java.time.Instant requestedAt) {}

RegisterDeviceCommand command = new RegisterDeviceCommand(
        stableOperationIdFromRequest,
        trustedTenantId,
        validatedDeviceId,
        validatedModel,
        trustedRequestTimestamp);

session.executeWrite(tx -> {
    // Chỉ dùng command bất biến để thực hiện Cypher.
    // Không tạo operationId mới trong callback.
    return applyCommandInsideNeo4j(tx, command);
});
~~~

`applyCommandInsideNeo4j` là **hàm minh họa cần tự hiện thực**, không phải một API có sẵn của Driver. Mẫu thể hiện: validate và cố định `operationId`, fingerprint, thời gian nghiệp vụ, tenant scoping trước callback; trong callback chỉ đọc/ghi Neo4j và trả kết quả thuần.

### 5.4. Không “sửa” bằng catch-all rồi retry cả use case

~~~java
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        return session.executeWrite(tx ->
                writeGraphAndReturn(tx));
    } catch (Exception ex) {
        // Sai: có thể lặp cả callback trên mọi lỗi.
    }
}
~~~

Vòng lặp ngoài có thể **nhân** số lần thử với managed retry của driver và chạy lại khi outcome đã commit nhưng response mất. Không retry lỗi syntax, constraint, schema hay authorization. Nếu application cần retry ngoài, phải có **operation-level idempotency** và ngân sách tổng.

## 6. Viết một graph model có constraint bảo vệ khóa định danh

### 6.1. Mô hình thiết bị/nhà máy

~~~cypher
(:Tenant {id: "factory-a"})
(:Device {
    key: "factory-a|pump-07",
    tenantId: "factory-a",
    deviceId: "pump-07",
    status: "ACTIVE",
    version: 7,
    heartbeatCount: 120
})
(:Site {key: "factory-a|site-2"})

(Device)-[:LOCATED_AT]->(Site)
~~~

Đây là **mô tả graph**, không phải cú pháp `CREATE` có thể copy nguyên văn thành một statement thực thi.

Chọn khóa định danh **ổn định và không bị va chạm**. Nếu dùng nối `tenantId + "|" + deviceId`, ứng dụng phải validate/escape dấu `|` hoặc chọn khóa tổng hợp với quy tắc encoding không mơ hồ.

### 6.2. Unique constraint bảo vệ MERGE/CREATE

~~~cypher
CREATE CONSTRAINT device_key_unique IF NOT EXISTS
FOR (d:Device)
REQUIRE d.key IS UNIQUE;
~~~

~~~cypher
CREATE CONSTRAINT applied_command_id_unique IF NOT EXISTS
FOR (o:AppliedCommand)
REQUIRE o.id IS UNIQUE;
~~~

Đây là cấu hình schema nên triển khai qua migration có quản lý, sau khi kiểm tra dữ liệu hiện hữu. Với unique constraint trên `Device.key`, hai request cùng đăng ký một device không thể âm thầm tạo hai node cùng key nếu mọi writer tuân thủ schema.

**`MERGE` không thay thế unique constraint.** Với nhiều writer cạnh tranh, kết quả đúng và chi phí lock phụ thuộc index/constraint, concurrency và pattern của `MERGE`. Hãy bảo vệ business key bằng database constraint.

### 6.3. Cypher parameters không phải string concatenation

~~~java
tx.run("""
    MATCH (d:Device {key: $key, tenantId: $tenantId})
    RETURN d.status AS status
    """,
    org.neo4j.driver.Values.parameters(
        "key", deviceKey,
        "tenantId", tenantId));
~~~

Không dùng:

~~~java
// Phản ví dụ: ghép trực tiếp input vào query.
String cypher = "MATCH (d:Device {key: '" + inputKey
        + "'}) RETURN d";
~~~

Parameters tránh nhúng giá trị người dùng vào query, cải thiện an toàn và khả năng tái sử dụng plan. Đối với **label/property key động**, không nhận chuỗi Cypher tùy ý từ caller; dùng whitelist hoặc API/cú pháp động được hỗ trợ theo phiên bản, kèm authorization và đo query plan.

## 7. Managed write transaction cơ bản với kết quả đã materialize

### 7.1. Chuyển trạng thái đơn giản

~~~java
import java.util.OptionalLong;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

final class DeviceStatusNeo4jAdapter {
    private final Driver driver;

    DeviceStatusNeo4jAdapter(Driver driver) {
        this.driver = driver;
    }

    OptionalLong updateStatus(
            String tenantId,
            String deviceKey,
            String nextStatus) {

        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {

            return session.executeWrite(tx -> {
                var rows = tx.run("""
                    MATCH (d:Device {
                        key: $key, tenantId: $tenantId
                    })
                    SET d.status = $nextStatus,
                        d.updatedAt = datetime()
                    RETURN d.version AS version
                    """, Values.parameters(
                        "key", deviceKey,
                        "tenantId", tenantId,
                        "nextStatus", nextStatus))
                    .list();

                if (rows.isEmpty()) {
                    return OptionalLong.empty();
                }
                if (rows.size() != 1) {
                    throw new IllegalStateException(
                            "Device identity is not unique");
                }
                return OptionalLong.of(
                        rows.get(0).get("version").asLong());
            });
        }
    }
}
~~~

Trong callback chỉ có Neo4j write và Java local mapping. Nhưng ví dụ này **chưa** kiểm tra `expectedVersion` và transition; hai admin vẫn có thể thay status theo thứ tự transaction mà nghiệp vụ không mong muốn.

Đồng thời `datetime()` được thực thi tại Neo4j, mỗi attempt có thể khác nhau. Nếu business yêu cầu `requestedAt` là timestamp cố định của lệnh, đưa tham số bất biến từ Java thay vì mỗi attempt lấy thời gian mới.

### 7.2. Trả `OptionalLong.empty()` không có nghĩa connection lỗi

Khi query không `MATCH` được node, kết quả rỗng là một **kết quả hợp lệ**, có thể map thành not found hoặc forbidden theo scope/authorization contract. Nó **không** giống `ServiceUnavailableException` hay transaction timeout.

Trong API multi-tenant, không tiết lộ device của tenant khác có tồn tại; chọn lỗi trả ra dựa trên nguyên tắc bảo mật, không chỉ dựa vào số row Neo4j trả.

### 7.3. Khi cần cập nhật một quan hệ

~~~cypher
MATCH (d:Device {key: $deviceKey, tenantId: $tenantId})
MATCH (s:Site {key: $siteKey, tenantId: $tenantId})
MERGE (d)-[r:LOCATED_AT]->(s)
ON CREATE SET r.since = $assignedAt
RETURN d.key AS deviceKey, s.key AS siteKey
~~~

`MERGE` với pattern quan hệ có ý nghĩa theo schema và node đã bind. Khi trạng thái nghiệp vụ yêu cầu một device chỉ thuộc **một site hiện hành**, chỉ `MERGE` một cạnh mới **không xóa cạnh cũ** hoặc tự bảo vệ cardinality. Cần transaction chứa điều kiện/migration relation phù hợp và kiểm thử concurrent assignment.

Một transaction Neo4j bảo vệ những mutation **trong cùng graph database và transaction**, nhưng không tự đồng bộ Cassandra telemetry hoặc Redis cache về site.

## 8. Idempotency khi callback và cả request có thể bị phát lại

### 8.1. Hai vấn đề khác nhau

**Problem A — rollback then replay:** attempt đầu chưa commit, driver retry callback. Nếu mọi side effect đều là Cypher trong transaction, rollback giúp không tích lũy mutation từ attempt lỗi.

**Problem B — commit succeeded, acknowledgement lost:** client không biết operation đã commit. Nếu gửi lại một lệnh `SET d.heartbeatCount = d.heartbeatCount + 1`, có nguy cơ **tăng thêm lần nữa**.

Vì thế, callback “không có HTTP/email” là **cần nhưng chưa đủ** cho những command không idempotent nếu request có thể được gửi lại sau outcome chưa rõ.

### 8.2. Operation ID phải ổn định

~~~text
operationId = heartbeat-factory-a-pump-07-event-550e8400...
tenantId    = factory-a
deviceKey   = factory-a|pump-07
action      = COUNT_HEARTBEAT
payloadHash = SHA-256 canonical payload
~~~

Một operation ID phải phân biệt **hai heartbeat hợp lệ khác nhau**, nhưng phải giống nhau khi cùng heartbeat bị retry. Nó không nên sinh bằng `UUID.randomUUID()` **bên trong callback**.

**Payload fingerprint** chặn việc tái sử dụng cùng operation ID cho payload khác. Không tin fingerprint caller tự khai; tính từ representation canonical và fields nghiệp vụ đáng tin cậy.

### 8.3. Ghi receipt và mutation trong một transaction

Tạo constraint `AppliedCommand.id IS UNIQUE` như mục 6 rồi thực hiện:

~~~cypher
MATCH (d:Device {key: $deviceKey, tenantId: $tenantId})
CREATE (op:AppliedCommand {
    id: $operationId,
    payloadHash: $payloadHash,
    deviceKey: $deviceKey,
    createdAt: datetime()
})
SET d.heartbeatCount = coalesce(d.heartbeatCount, 0) + 1
CREATE (op)-[:APPLIED_TO]->(d)
RETURN d.heartbeatCount AS heartbeatCount
~~~

Tất cả các thay đổi trên là mutation **trong một Neo4j transaction**. Nếu operation chưa từng tồn tại, nó có thể tạo receipt và tăng count; nếu hai writer cùng `operationId` tranh chấp, **unique constraint** ngăn cả hai transaction commit với hai receipt cùng ID.

Nếu device không `MATCH`, query không tạo receipt và không tăng count. Application cần phát hiện no-result và quyết định not found, không coi đó là “đã áp dụng”.

### 8.4. Java callback cho một operation cố định

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

record HeartbeatCommand(
        String operationId,
        String payloadHash,
        String tenantId,
        String deviceKey) {}

final class HeartbeatGraphWriter {
    private final Driver driver;

    HeartbeatGraphWriter(Driver driver) {
        this.driver = driver;
    }

    long applyNewOperation(HeartbeatCommand command) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {

            return session.executeWrite(tx -> {
                var records = tx.run("""
                    MATCH (d:Device {
                        key: $deviceKey,
                        tenantId: $tenantId
                    })
                    CREATE (op:AppliedCommand {
                        id: $operationId,
                        payloadHash: $payloadHash,
                        deviceKey: $deviceKey,
                        createdAt: datetime()
                    })
                    SET d.heartbeatCount =
                        coalesce(d.heartbeatCount, 0) + 1
                    CREATE (op)-[:APPLIED_TO]->(d)
                    RETURN d.heartbeatCount AS value
                    """, Values.parameters(
                        "deviceKey", command.deviceKey(),
                        "tenantId", command.tenantId(),
                        "operationId", command.operationId(),
                        "payloadHash", command.payloadHash()))
                    .list();

                if (records.size() != 1) {
                    throw new IllegalStateException(
                            "Device missing or invalid result");
                }
                return records.get(0)
                        .get("value").asLong();
            });
        }
    }
}
~~~

Ví dụ này giả định khóa operation đã được validate, constraint tồn tại và `d.heartbeatCount` được quản lý bằng query đồng bộ trong Neo4j. Nếu client gọi lại cùng `operationId` sau một lần commit, `CREATE op` sẽ gặp uniqueness conflict; transaction mới **không được cộng count lần hai**.

**Đây không phải trải nghiệm API hoàn chỉnh:** lớp trên chưa phân biệt duplicate cùng payload, duplicate khác payload và device missing. Sau uniqueness error hoặc outcome chưa rõ, application phải **đọc receipt theo `operationId`**, so khớp fingerprint/tenant và trả outcome phù hợp.

### 8.5. Đối soát receipt không được đoán

Một lookup:

~~~cypher
MATCH (op:AppliedCommand {id: $operationId})
RETURN op.payloadHash AS payloadHash,
       op.deviceKey AS deviceKey,
       op.createdAt AS createdAt
~~~

Trong một phiên làm việc khác với causal consistency thích hợp, nếu receipt tồn tại và hash khớp, ứng dụng có thể nhận biết lệnh đã được ghi nhận. Nếu ID trùng nhưng fingerprint khác, trả **idempotency conflict**, không chấp nhận một payload mới dưới operation ID cũ.

**Không thấy receipt trong một lần đọc ở replica trễ** chưa chắc chứng minh transaction đầu không commit. Với outcome chưa rõ, cần lựa chọn read consistency/bookmark/routing và chiến lược retry/đối soát có cận phù hợp; khi không thể phân xử, trả trạng thái `UNKNOWN/PENDING`, không tự tăng count lần nữa.

### 8.6. Unique constraint bảo vệ hiệu ứng, không tự bảo vệ retention

Nếu dọn `AppliedCommand` quá sớm, operation ID cũ có thể được dùng lại và tăng counter lần nữa. Cần retention cho receipt theo thời hạn client/job có thể replay. Với tài chính hoặc audit lâu dài, không coi TTL cache ngắn là bằng chứng idempotency vĩnh viễn.

Một request có thể mang **cùng `operationId` nhưng cố đổi `deviceKey`**; khi reconciliation, phải so sánh tenant, device, payloadHash và outcome, không chỉ `op.id`.

## 9. Managed read transaction cũng có thể được gọi lại

### 9.1. Callback chỉ đọc vẫn phải replay-safe

~~~java
var raw = session.executeRead(tx -> {
    var result = tx.run("""
        MATCH (d:Device {tenantId: $tenantId})
        RETURN d.key AS key
        ORDER BY d.key
        LIMIT 30
        """, Values.parameters(
            "tenantId", "factory-a"));
    return result.list(r -> r.get("key").asString());
});
~~~

Driver có thể retry read transaction khi gặp lỗi phù hợp. Nếu callback chứa:

~~~java
session.executeRead(tx -> {
    auditWriter.recordReadAttempt();
    sendPushNotification();
    return tx.run("RETURN 1 AS n")
            .single().get("n").asInt();
});
~~~

thì hai hành động đầu có thể chạy nhiều lần. Chỉ đọc graph **không có nghĩa lambda không có side effect ngoài graph**.

### 9.2. Pure function và local deterministic mapping

Thiết kế an toàn nhất:

~~~text
transaction callback:
  input: command/query bất biến, từ bên ngoài
  bên trong: tx.run(...) + ánh xạ DTO cục bộ
  output: DTO/primitive immutable
  external effects: không có
~~~

Không capture và mutate `Map<String, Device>` dùng chung, không chỉnh cache bên ngoài trong callback, không ghi log “completed” trước khi `executeRead/Write` trả xong.

### 9.3. Read callback không được trả lazy graph cursor

Sai:

~~~java
var result = session.executeRead(tx ->
        tx.run("MATCH (d:Device) RETURN d"));
~~~

Điều này có nguy cơ giữ `Result` gắn với transaction đã kết thúc. Hãy gọi `.list(mapper)`, `.single()` hoặc `.consume()` bên trong callback và chỉ trả DTO đã được materialize.

### 9.4. Tùy chọn pagination và chi phí graph expansion

~~~cypher
MATCH (d:Device {tenantId: $tenantId})
RETURN d.key AS key, d.status AS status
ORDER BY d.key
SKIP $offset
LIMIT $limit
~~~

`SKIP/LIMIT` dễ dùng nhưng **offset sâu** có thể tốn chi phí duyệt/sort; nó không đồng nghĩa graph traversal được giới hạn chỉ vào đúng 20 node. Với dữ liệu lớn và sort key ổn định, cân nhắc **seek/keyset pagination** có index phù hợp và cursor gắn với tenant/query signature.

Ví dụ:

~~~cypher
MATCH (d:Device {tenantId: $tenantId})
WHERE d.key > $afterKey
RETURN d.key AS key, d.status AS status
ORDER BY d.key ASC
LIMIT $limit
~~~

Để hiệu quả, cần index và query plan phù hợp; không chỉ thêm `WHERE d.key > ...` rồi khẳng định tối ưu. Nếu nhiều node có cùng giá trị sort, thêm khóa tie-breaker duy nhất.

## 10. Ranh giới graph transaction: Cypher, locks và tính đồng thời

### 10.1. ACID ở Neo4j không thay domain state machine

Một transaction có thể thay nhiều node/relationship và commit/rollback như một đơn vị trong Neo4j. Nhưng transaction thành công không có nghĩa:

- Người gọi có quyền chuyển thiết bị `DISABLED -> ACTIVE`.
- Một user được phép tạo quan hệ thuộc tenant khác.
- Một device chỉ có tối đa một quan hệ `LOCATED_AT` hiện hành.
- Một operation ID được chặn trùng nếu không có constraint tương ứng.

Database bảo đảm transaction semantics; application cần **invariants và constraints** để nói cái gì là hợp lệ.

### 10.2. Tăng bộ đếm và read–modify–write

Phản ví dụ:

~~~java
long current = session.executeRead(tx ->
        tx.run("""
            MATCH (d:Device {key: $key})
            RETURN d.heartbeatCount AS n
            """, Values.parameters("key", key))
            .single().get("n").asLong());

session.executeWrite(tx -> {
    tx.run("""
        MATCH (d:Device {key: $key})
        SET d.heartbeatCount = $newValue
        """, Values.parameters(
                "key", key,
                "newValue", current + 1)).consume();
    return null;
});
~~~

Hai client có thể cùng đọc `current=10`, tính `11`, rồi thay thành `11` hai lần, trong khi cần `12`. Không dùng hai managed transactions tách rời để bảo vệ một phép read–modify–write.

Một query có phép tăng ở phía database:

~~~cypher
MATCH (d:Device {key: $key})
SET d.heartbeatCount = coalesce(d.heartbeatCount, 0) + 1
RETURN d.heartbeatCount AS value
~~~

giúp database xử lý cập nhật trên node trong transaction cùng các cơ chế khóa. Tuy nhiên, **retry lại cùng một operation** sau kết quả commit chưa rõ vẫn có thể làm tăng hai lần nếu không dùng receipt/idempotency như mục 8.

### 10.3. Version guard cần kiểm thử cạnh tranh, không chỉ viết WHERE

Một mẫu đọc dễ hiểu:

~~~cypher
MATCH (d:Device {key: $key, tenantId: $tenantId})
WHERE d.version = $expectedVersion
  AND d.status = $expectedStatus
SET d.status = $nextStatus,
    d.version = d.version + 1
RETURN d.version AS newVersion
~~~

Đây thể hiện ý định optimistic update, nhưng việc nhiều transaction cùng đọc/ghi một node, thứ tự lấy lock, biểu thức cập nhật phụ thuộc property và re-evaluation cần được **kiểm chứng với Cypher planner/phiên bản Neo4j thực**. Đừng xem một `WHERE version = ?` riêng lẻ là bằng chứng đủ cho toàn bộ isolation model nếu invariant có rủi ro cao.

Với contention cao hoặc state machine nghiêm ngặt, cân nhắc:

1. Kết hợp node-level locking/conditional mutation theo cơ chế được Neo4j hỗ trợ và đã test.
2. Chỉ cho một service/partition owner quyết định trạng thái.
3. Dùng operation ID/unique constraints, đồng thời kiểm thử parallel writers thực.
4. Khi cần, chuyển invariant sang nguồn có transaction/constraint được thiết kế cho trường hợp đó.

### 10.4. Constraint và index ảnh hưởng cả đúng đắn lẫn hiệu năng

~~~cypher
CREATE CONSTRAINT device_key_unique IF NOT EXISTS
FOR (d:Device) REQUIRE d.key IS UNIQUE;
~~~

Unique constraint giúp lookup nhanh theo key và bảo vệ uniqueness. Nhưng một query:

~~~cypher
MATCH (d:Device {tenantId: $tenantId})
MATCH (d)-[:LOCATED_AT]->(s:Site)
RETURN s
~~~

vẫn có thể traverse rất nhiều node/quan hệ nếu tenant lớn. Dùng `EXPLAIN`/`PROFILE`, giới hạn hops, label, predicates, cardinality và paginate để tránh **graph expansion không có cận**.

## 11. `MERGE` không tự đồng nghĩa idempotent business workflow

### 11.1. `MERGE` là match hoặc create một pattern

~~~cypher
MERGE (d:Device {key: $key})
ON CREATE SET
    d.tenantId = $tenantId,
    d.deviceId = $deviceId,
    d.status = "ACTIVE",
    d.version = 0
RETURN d.key AS key
~~~

Lệnh này có thể giúp không tạo node trùng nếu khóa có unique constraint và input đúng. Nhưng:

- `MERGE` không đảm bảo đã kiểm tra authorization của `tenantId`.
- `ON MATCH SET d.counter = d.counter + 1` vẫn tăng mỗi lần retry.
- `MERGE (a)-[:REL]->(b)` không tự bảo vệ cardinality toàn graph nếu pattern không ràng buộc đầy đủ.
- `MERGE` trên nhiều thuộc tính mutable có thể tạo node mới ngoài ý muốn.

### 11.2. Phản ví dụ: `MERGE` rồi cộng

~~~cypher
MERGE (d:Device {key: $key})
ON CREATE SET d.heartbeatCount = 0
SET d.heartbeatCount = d.heartbeatCount + 1
RETURN d.heartbeatCount AS count
~~~

Cùng một HTTP command gửi hai lần sẽ cộng hai lần. **Uniqueness của node không đồng nghĩa uniqueness của event**.

Muốn mỗi heartbeat/event chỉ tính một lần, cần khóa riêng cho operation/event và unique constraint như `AppliedCommand.id`, hoặc một mô hình event ledger với dedup tương đương.

### 11.3. Operation fingerprint và chính sách mismatch

~~~text
Operation ID: req-117
Payload A: tenant=factory-a, device=pump-07, delta=1
Payload B: tenant=factory-a, device=pump-11, delta=100
~~~

Nếu hai payload dùng cùng `req-117`, không được chỉ nhìn receipt tồn tại rồi trả “đã thành công” cho B. Phải so sánh canonical fingerprint và trả **conflict** khi khác nhau.

Một operation cũng nên có retention phù hợp với cửa sổ replay, chủ sở hữu/tenant và kết quả đã commit. `AppliedCommand` là một **receipt node của graph**, không phải một idempotency system toàn cầu cho mọi downstream service nếu chúng không cùng dùng ID.

## 12. Kết quả giao dịch và xử lý exception

### 12.1. Phân biệt outcome nghiệp vụ với lỗi hạ tầng

| Trường hợp | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Match đúng và commit thành công | `executeWrite` trả DTO | Thành công |
| Không có Device theo tenant | Query trả 0 row | Not found/forbidden theo contract |
| Version không khớp | Conditional query không update | Conflict, không phải timeout |
| Unique constraint conflict | Operation ID hoặc business key trùng | Đọc receipt/đối soát hoặc báo conflict |
| Retryable transient error | Deadlock/server đang đổi role | Driver có thể retry trong budget |
| Cypher syntax/schema error | Query không hợp lệ | Fail, không retry nguyên request mãi |
| Authentication/authorization error | Credentials/role không đủ | Fail closed, cấu hình/quyền |
| Connectivity/timeout | Neo4j không phản hồi đúng hạn | Kết quả có thể chưa rõ nếu đã gửi write |
| Graph read `Result` bị dùng sau transaction | Lifecycle misuse | Sửa code trả DTO/primitive |
| Callback tự ném business exception | Trạng thái nghiệp vụ không hợp lệ | Transaction rollback, map domain error |

Không bắt mọi `Neo4jException` hoặc `Exception` rồi chuyển thành `Optional.empty()`. Một empty graph result và một database unavailable là hai trạng thái rất khác nhau.

### 12.2. Không chỉ dựa vào tên exception

Neo4j Driver có các exception groups như `Neo4jException`, `TransientException`, `ClientException`, `ServiceUnavailableException` và error code cụ thể theo Server/Driver. Khả năng retry là một **contract của driver và loại lỗi**, không chỉ một `instanceof` tự chế.

Ví dụ exception:

~~~java
try (var session = driver.session(
        org.neo4j.driver.SessionConfig.forDatabase("neo4j"))) {
    return session.executeWrite(tx ->
            performGraphMutation(tx));
} catch (org.neo4j.driver.exceptions.ClientException ex) {
    // Một số lỗi constraint/schema/permission thuộc loại này.
    // Phân biệt bằng code và ngữ cảnh; không retry vô điều kiện.
    throw ex;
} catch (org.neo4j.driver.exceptions.ServiceUnavailableException ex) {
    // Không mặc định ghi chưa xảy ra.
    // Đối soát operationId với read path phù hợp.
    throw ex;
}
~~~

`performGraphMutation` là **helper minh họa**. Không copy snippet như một chương trình compile-ready nếu chưa định nghĩa helper/kiểu trả. Khi dùng Driver 5/6, các method/type và danh mục error code có thể khác theo bản phát hành; nên kiểm chứng với dependency được khóa phiên bản.

### 12.3. Sai lầm: catch transient trong callback rồi coi là không có lỗi

~~~java
session.executeWrite(tx -> {
    try {
        tx.run("MATCH ... SET ...").consume();
        return true;
    } catch (RuntimeException ex) {
        return false; // Sai khi nuốt lỗi transaction/driver.
    }
});
~~~

Khi transaction đã rơi vào trạng thái lỗi, nuốt exception có thể khiến driver **không thấy lỗi cần retry**, hoặc callback trả một kết quả như thể hoàn tất. Thường hãy để lỗi hạ tầng được truyền tới managed transaction machinery; business conflict nên được mô tả bằng query/result rõ thay vì catch mọi exception.

### 12.4. Khi commit chưa rõ, ứng dụng không được nói chắc “FAILED”

~~~text
Graph command op-117:
  client gửi CREATE receipt + update node
  server commit
  network mất ACK

Java thấy timeout
~~~

API có thể trả `PENDING`/`UNKNOWN`, hoặc quyết định 5xx kèm operation ID để caller **tra cứu outcome**. Cách đặt mã HTTP phụ thuộc product contract, nhưng không nên tự tạo operation ID mới mỗi lần client retry.

Nếu hệ dùng asynchronous workflow, có thể lưu trạng thái command và cung cấp endpoint `/operations/{id}` để client nhận kết quả cuối. Điều này đòi **nguồn trạng thái đáng tin**, không chỉ bộ nhớ của Java instance.

## 13. Bookmarks và causal consistency giữa các Session

### 13.1. Vì sao đọc sau ghi có thể thấy dữ liệu cũ?

Trong Neo4j cluster, một transaction ghi có thể commit tại writer; một session đọc khác có thể được định tuyến tới read replica/server ở trạng thái khác. Nếu không có thông tin causal thích hợp, việc đọc ngay có thể chưa thấy write theo kỳ vọng của request.

~~~text
Session A executeWrite:
    cập nhật d.status=DISABLED
    commit

Session B executeRead:
    định tuyến đến read server
    có thể cần causal bookmark để chờ lịch sử ghi phù hợp
~~~

### 13.2. Bookmarks là dấu mốc nhân quả

Neo4j Driver hỗ trợ **bookmarks** nhằm duy trì quan hệ nhân quả giữa các session/transaction. Ý tưởng:

1. Transaction A commit.
2. Driver lấy bookmark mô tả tiến độ tương ứng.
3. Session B được tạo với bookmark A (theo API/version phù hợp).
4. Database đảm bảo các điều kiện causal visibility áp dụng cho phiên tiếp theo, hoặc phải chờ/báo lỗi theo timeout.

Bookmarks **không phải timestamp đồng hồ**, không phải ID node và không phải chứng cứ rằng mọi read replica đã đồng bộ tức thì.

### 13.3. Phạm vi cùng session khác nhiều request độc lập

Trong cùng Session, driver quản lý bookmark/transaction sequencing theo cơ chế tương ứng. Nhưng hai HTTP requests có thể đến **hai Java instances**, mỗi bên mở session mới. Nếu cần read-your-writes xuyên requests, hãy truyền/duy trì causal context theo API bookmark manager, session config hoặc cơ chế tương đương được hỗ trợ.

Không serialize raw bookmark thành một token công khai không có cơ chế bảo vệ nếu có nguy cơ lộ topology/metadata hoặc bị sửa. Xác định expiry, mapping user/tenant và cách validate; bookmark không phải quyền truy cập.

### 13.4. Không nhầm bookmark với transaction xuyên hệ

Một bookmark Neo4j chỉ giúp Neo4j causal chain. Nó không nói rằng:

- Redis cache đã invalidated.
- Cassandra telemetry table đã nhận event.
- MongoDB source đã commit cùng operation.
- Kafka consumer đã hoàn tất.

Nếu graph được cập nhật theo event từ hệ khác, application cần **source version/event watermark và reconciliation** để biết độ mới của graph projection.

## 14. Cypher nhiều bước trong một callback

### 14.1. Ví dụ tạo quan hệ kèm kiểm tra tồn tại

Một use case đưa thiết bị vào site:

~~~java
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

record Assignment(String deviceKey, String siteKey) {}

final class DeviceAssignmentService {
    private final Driver driver;

    DeviceAssignmentService(Driver driver) {
        this.driver = driver;
    }

    Optional<Assignment> assign(
            String tenantId, String deviceKey,
            String siteKey, String assignedAt) {

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var rows = tx.run("""
                    MATCH (d:Device {
                        key: $deviceKey, tenantId: $tenantId
                    })
                    MATCH (s:Site {
                        key: $siteKey, tenantId: $tenantId
                    })
                    MERGE (d)-[r:LOCATED_AT]->(s)
                    ON CREATE SET r.since = datetime($assignedAt)
                    RETURN d.key AS deviceKey,
                           s.key AS siteKey
                    """, Values.parameters(
                        "tenantId", tenantId,
                        "deviceKey", deviceKey,
                        "siteKey", siteKey,
                        "assignedAt", assignedAt))
                    .list();

                return rows.isEmpty()
                        ? Optional.empty()
                        : Optional.of(new Assignment(
                            rows.get(0).get("deviceKey").asString(),
                            rows.get(0).get("siteKey").asString()));
            });
        }
    }
}
~~~

Ví dụ **chỉ tạo cạnh nếu chưa có đúng pattern này**. Nó không bảo đảm device chỉ có một `LOCATED_AT` đến đúng một site, vì cạnh cũ đến site khác vẫn có thể tồn tại. Business invariant này cần transaction/query cụ thể hơn và concurrent test.

### 14.2. Xóa cạnh cũ rồi tạo cạnh mới: transaction cùng database

~~~cypher
MATCH (d:Device {key: $deviceKey, tenantId: $tenantId})
MATCH (s:Site {key: $siteKey, tenantId: $tenantId})
OPTIONAL MATCH (d)-[old:LOCATED_AT]->(:Site)
DELETE old
CREATE (d)-[r:LOCATED_AT {since: $assignedAt}]->(s)
RETURN d.key AS deviceKey, s.key AS siteKey
~~~

Query cho thấy có thể sửa nhiều relationships trong một transaction. Nhưng:

- Nếu concurrent assignments cùng device, cần xác minh lock/serialization hoặc ownership để không tạo hai cạnh hiện hành.
- Điều kiện `OPTIONAL MATCH` có thể match nhiều old relationships; phải hiểu cardinality và query plan.
- Khóa `Device.key` và `Site.key` phải unique, tenant scope cần nhất quán.
- `assignedAt` nên là giá trị đã chuẩn hóa, kiểu Neo4j temporal phù hợp; ví dụ trên truyền param minh họa, trong code thực dùng `datetime($assignedAt)` nếu input là ISO string.

Một transaction bao nhiều bước có thể làm tăng thời gian giữ lock. Không đặt network I/O hoặc xử lý CPU dài trong callback.

### 14.3. Transaction callback trả DTO, không trả graph handle

~~~java
record AssignmentResult(
        String deviceKey, String siteKey,
        java.time.OffsetDateTime effectiveAt) {}
~~~

Khi lấy `Node`, `Relationship`, `Path` từ `Record`, có thể map thành DTO domain trong callback. Không mang một object giả định có thể lazy-load quan hệ sau transaction rồi bất ngờ gọi session đã đóng.

## 15. Hiệu năng của transaction: giảm thời gian giữ lock

### 15.1. Anti-pattern xử lý dữ liệu lớn trong callback

~~~java
session.executeWrite(tx -> {
    var rows = tx.run("MATCH (d:Device) RETURN d").list();
    for (var row : rows) {
        expensiveCpuWork(row);
        callExternalService(row);
    }
    return rows.size();
});
~~~

Vấn đề:

- Query đọc toàn graph không giới hạn.
- Callback giữ transaction trong lúc xử lý CPU/HTTP.
- Driver có thể retry và làm lại tác vụ nặng.
- External calls có thể xảy ra nhiều lần và không rollback được.
- Memory lớn do `.list()` unbounded.

### 15.2. Chuẩn bị ngoài, ghi bên trong

Một luồng an toàn hơn:

~~~text
1. Java validate tenant/command, parse input và tính immutable payload.
2. Java đọc dữ liệu cần thiết theo query có giới hạn nếu phù hợp.
3. Java chuẩn bị operationId/payloadHash ổn định.
4. executeWrite:
     - MATCH theo khóa có index/constraint
     - kiểm tra/áp mutation Neo4j ngắn
     - tạo receipt/outbox trong cùng graph transaction
     - trả primitive/DTO
5. Sau executeWrite success:
     - phát metrics success theo business operation
     - worker độc lập thực hiện external side effect có dedup
~~~

Nếu bước 2 đọc dữ liệu để ra quyết định invariant có thể thay đổi bởi writer khác, phải **kiểm tra lại trong transaction** hoặc dùng lock/version phù hợp. Việc chuẩn bị ngoài callback không cho phép đọc một snapshot rồi ghi vô điều kiện.

### 15.3. `EXPLAIN` và `PROFILE`

~~~cypher
EXPLAIN
MATCH (d:Device {key: $key})
MATCH (d)-[:LOCATED_AT]->(s:Site)
RETURN s.key AS siteKey
~~~

`EXPLAIN` phân tích plan mà không thực thi mutation/query theo nghĩa thông thường. `PROFILE` thực thi query và cung cấp runtime statistics; **đừng chạy `PROFILE` với lệnh ghi trên production chỉ để xem plan**, vì query vẫn có side effect.

Các tín hiệu cần quan sát:

- Có index seek từ `Device.key`/`Site.key` không?
- `NodeByLabelScan`, `AllNodesScan` hoặc expansion quá rộng?
- `dbHits`, số rows trung gian, sort/aggregation cost?
- Thời gian giữ lock và transaction time?
- Retry attempts, deadlocks và memory?

### 15.4. Transaction quá dài không tự nhanh hơn

Gom 100.000 mutation vào một managed callback khiến:

- Lock kéo dài.
- Memory transaction state tăng.
- Khi transient error cuối transaction, driver có thể phải chạy lại khối công việc lớn.
- Deadline của API khó kiểm soát.

Hãy chia batch có cận, dùng operation ID/checkpoint khi tiến trình cần tiếp tục sau lỗi. Khi dữ liệu cần transaction toàn khối, cần xác định khả năng thực hiện và SLO; không hi sinh business invariant chỉ vì muốn tách batch.

## 16. Khi ứng dụng còn dùng Spring Data Neo4j

### 16.1. Hai tầng transaction khác nhau

Ứng dụng Spring có thể dùng:

- **Neo4j Java Driver trực tiếp:** `Driver`, `Session`, `executeRead`/`executeWrite`.
- **Spring Data Neo4j:** repository/templates và `@Transactional` qua transaction manager tương ứng.

Nếu Spring đã mở một transaction theo `Neo4jTransactionManager`, không tự tạo session/managed transaction riêng ở giữa rồi mặc định nó **tham gia cùng Spring transaction**. Điều đó có thể tạo hai transaction không thống nhất, vượt khỏi transaction boundary mà Spring đang quản lý.

### 16.2. Retry ở Spring khác retry của Driver

Ví dụ service:

~~~java
@org.springframework.transaction.annotation.Transactional
public void assignDevice(String deviceKey, String siteKey) {
    // Các thao tác Spring Data Neo4j repository/template.
}
~~~

Đoạn này định nghĩa transaction boundary theo Spring, **không tự có nghĩa** Spring sẽ gọi lại method theo cùng cơ chế `Session.executeWrite` của driver. Nếu thêm `@Retryable` hoặc một vòng retry bên ngoài, nó có lifecycle, exception mapping và transaction boundary riêng cần kiểm chứng.

Không xếp `@Transactional`, `@Retryable`, `executeWrite` và external side effect chồng lên nhau mà không vẽ sơ đồ attempts và xác định **ai thực sự retry cái gì**.

### 16.3. Reactive và asynchronous APIs có contract riêng

Neo4j Driver có các API async/reactive tùy version; Spring Data Neo4j cũng có các abstraction tương ứng. Nguyên tắc callback có thể retry và side effect không rollback vẫn áp dụng khi dùng managed retry, nhưng **signature API, session lifecycle, cancellation và publisher subscription** khác bản synchronous.

Đừng copy một callback blocking vào event-loop reactive rồi coi nó an toàn; callback thực hiện blocking HTTP, blocking filesystem hoặc synchronous DB call có thể làm nghẽn luồng. Cần xây pipeline với backpressure và resource lifecycle tương ứng.

## 17. Đồng bộ Neo4j với MongoDB, Redis, Cassandra: không có ACID xuyên kho

### 17.1. Một transaction Neo4j không điều phối database khác

Ví dụ hệ thống:

~~~text
MongoDB      -> hồ sơ thiết bị authoritative
Neo4j        -> quan hệ thiết bị/site/nhân viên
Redis        -> cache trạng thái và membership
Cassandra    -> telemetry theo thời gian
~~~

Khi callback Neo4j thành công, **không đồng nghĩa** Redis đã invalidated hoặc Cassandra đã ghi event. Nếu callback chứa:

~~~java
session.executeWrite(tx -> {
    updateNeo4jRelationship(tx);
    redisClient.del(cacheKey);
    mongoClient.updateOne(...);
    return null;
});
~~~

thì khi Neo4j retry, Redis/MongoDB có thể đã thay đổi, còn graph transaction trước bị rollback. Đây là một anti-pattern xuyên kho.

### 17.2. Outbox và idempotent consumer

Một hướng kiến trúc:

~~~mermaid
flowchart LR
    A[Java Command Handler] --> N[(Neo4j transaction)]
    N --> G[Graph mutation + Operation receipt]
    N --> O[Outbox node trong cùng database]
    O --> P[Outbox publisher/CDC]
    P --> M[(MongoDB projection)]
    P --> R[(Redis cache)]
    P --> C[(Cassandra telemetry)]
~~~

**Nếu Neo4j là nguồn có thẩm quyền** của một use case, tạo outbox record trong cùng graph transaction và để publisher riêng gửi event. Publisher có thể gửi event lặp sau crash, nên consumer cần operation ID/version/dedup.

**Nếu MongoDB là nguồn có thẩm quyền**, nên ghi MongoDB và outbox tại nguồn trước, rồi để Neo4j là read projection. Không tạo hai “source of truth” cạnh tranh chỉ vì hai database đều có transaction riêng.

### 17.3. Transactional outbox không tự có exactly-once delivery

Một publisher có thể:

~~~text
Gửi event E-117 sang Redis consumer -> OK
Publisher crash trước khi mark outbox delivered
Restart -> gửi E-117 lần nữa
~~~

Consumer phải idempotent theo `eventId` và `version`, hoặc kiểm tra trạng thái đã áp dụng. Với graph projection, giữ tombstone/generation khi xóa node để event cũ không tạo lại quan hệ đã bị thu hồi.

### 17.4. Saga và compensation

Một workflow có thể cần:

1. Ghi thiết bị vào MongoDB.
2. Gắn quan hệ site ở Neo4j.
3. Cập nhật cache Redis.
4. Phát audit event.

Không có một managed transaction Neo4j bao cả bốn bước. Khi cần workflow nhiều dịch vụ, xây **saga/state machine** với idempotency, retry có cận và compensation được định nghĩa rõ. Compensation không phải rollback tuyệt đối: email đã gửi hoặc một thiết bị vật lý đã mở khóa có thể không “undo” được.

## 18. Kiểm thử khả năng callback bị gọi lại

### 18.1. Unit test phải mô phỏng replay chứ không chỉ success

Một test chỉ mock:

~~~text
session.executeWrite(callback) -> gọi callback đúng một lần
~~~

không kiểm tra tình huống nguy hiểm nhất. Hãy tạo một **test harness** có thể:

1. Chạy callback lần đầu trong transaction giả định bị rollback.
2. Chạy lại callback với cùng command ID/inputs.
3. Khẳng định không gửi email/HTTP bên trong callback.
4. Khẳng định không append vào list/metric success bên ngoài.
5. Kiểm tra kết quả Java từ attempt được chọn.

Không cần gây lỗi thực tế để kiểm tra tính thuần của **business callback logic**, nhưng mock không thay test database.

### 18.2. Unit test về local mutable state

Ví dụ một hàm thuần mapping list:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.junit.jupiter.api.Test;

class CallbackReplaySafetyTest {
    static List<String> mapKeys(List<String> raw) {
        return raw.stream()
                .map(String::trim)
                .filter(s -> !s.isEmpty())
                .toList();
    }

    @Test
    void repeatedEvaluationDoesNotAccumulateState() {
        List<String> input = List.of(" pump-07 ", " pump-11 ");

        List<String> attempt1 = mapKeys(input);
        List<String> attempt2 = mapKeys(input);

        assertEquals(List.of("pump-07", "pump-11"), attempt1);
        assertEquals(attempt1, attempt2);
        assertNotSame(attempt1, attempt2);
    }
}
~~~

Đây chỉ là **unit test cho việc không dùng shared mutable accumulator**, chưa chứng minh Neo4j Driver tự retry trong một tình huống cụ thể hoặc commit/rollback đúng.

### 18.3. Integration test trên Neo4j thực

Một bộ integration test nên có:

| Kịch bản | Kết quả cần xác minh |
| --- | --- |
| `executeRead` trả DTO | Kết quả không phụ thuộc session sau khi đóng |
| `executeWrite` đổi property và tạo relation | Cùng commit, không partial trong DB |
| Callback ném business exception | Neo4j rollback transaction |
| Invalid query/constraint | Lỗi rõ, không map thành empty |
| Hai writers tạo cùng Device key | Unique constraint bảo vệ không trùng |
| Hai writers tạo cùng AppliedCommand ID | Chỉ một receipt và hiệu ứng count tối đa một |
| Retry sau commit-ACK-lost được mô phỏng | App đối soát receipt, không tăng lại |
| Same operation ID, different payloadHash | Conflict, không trả success giả |
| Driver transient/deadlock retry | Callback có thể được gọi lại, không có side effect ngoài |
| Session dùng khác thread | Không chia sẻ session đồng thời |
| Read trên cluster với bookmark | Causal read phù hợp khi chuyển session |
| Multiple relationships đến Site | Test invariant một site hiện hành |
| Query 1 triệu devices | LIMIT/index/plan, không trả list vô hạn |
| Graph export/batch | Bound work, checkpoint và retry |
| Outbox publisher replay | Downstream idempotent |

### 18.4. Ví dụ kiểm thử uniqueness/idempotency

Ghi một `operationId` cố định hai lần:

~~~text
Seed:
  Device factory-a|pump-07: heartbeatCount = 0

Apply command op-117, payloadHash=H:
  Device.heartbeatCount = 1
  AppliedCommand{id=op-117, payloadHash=H} tồn tại

Apply lại command op-117, payloadHash=H:
  Bị chặn bởi unique constraint hoặc phục hồi qua receipt
  Device.heartbeatCount vẫn = 1

Apply op-117 với payloadHash=OTHER:
  Idempotency mismatch/conflict
  Device.heartbeatCount vẫn = 1
~~~

Để test đúng, tạo schema constraint trước test, dùng database riêng/Testcontainers Neo4j và kiểm tra **count thực trong graph** sau mỗi attempt. Không xóa sạch database chung của người khác để reset fixture.

### 18.5. Fault injection có kiểm soát

Ở môi trường test được cấp phép, có thể mô phỏng:

- Driver mất kết nối sau khi request được gửi.
- Server bị chuyển role/failover trong managed transaction.
- Deadlock giữa hai transaction cập nhật cùng tập node theo thứ tự khác nhau.
- Transaction timeout do query dài.
- Publisher crash sau khi gửi outbox nhưng trước khi xác nhận.

Test phải kiểm tra **outcome và invariants**, không chỉ “driver ném exception đúng tên”. Một lần fault injection không thể tái tạo chính xác mọi phân nhánh commit-ack-lost; vẫn cần idempotency-by-design.

## 19. Tình huống tổng hợp: chuyển vị trí thiết bị an toàn

### 19.1. Bối cảnh

Một hệ thống nhiều nhà máy có:

- `(:Device)` với `key`, `tenantId`, `status`, `version`.
- `(:Site)` với `key`, `tenantId`.
- Quan hệ `(Device)-[:LOCATED_AT]->(Site)`.
- MongoDB là nguồn thông tin thiết bị được phê duyệt.
- Redis giữ cache `device -> site`.
- Cassandra giữ telemetry.

API:

~~~text
POST /tenants/me/devices/pump-07/assign-site
{
  "siteId": "site-2",
  "expectedVersion": 7,
  "operationId": "op-117"
}
~~~

Yêu cầu:

1. Không được gán device của tenant A sang site của tenant B.
2. Mỗi device chỉ được có một site hiện hành.
3. Retry HTTP cùng `operationId` không gây gán lặp hoặc phát event lặp không kiểm soát.
4. Nếu Neo4j tạm lỗi, driver có thể retry managed callback.
5. Redis và MongoDB không mặc nhiên nằm trong transaction Neo4j.
6. Phải phân biệt conflict, not found, timeout và outcome chưa rõ.

### 19.2. Thiết kế đề xuất

~~~text
Application boundary:
  - Authenticate + authorize tenant.
  - Parse, validate site/device IDs.
  - Generate stable operation ID/fingerprint.
  - Load authority state/version where needed.

Neo4j managed transaction:
  - Resolve Device/Site by scoped unique keys.
  - Check and protect version/relationship invariant.
  - Apply graph mutation.
  - CREATE unique AppliedCommand receipt.
  - CREATE outbox event in same transaction.
  - Return immutable DTO only.

After successful return:
  - Return result to client.
  - Outbox worker publishes event to Redis/MongoDB projection.
  - Consumers deduplicate by operation/version.

If timeout/commit unknown:
  - Query receipt with correct causal/routing policy.
  - Same fingerprint -> recover recorded outcome.
  - Different fingerprint -> conflict.
  - Still unknown -> expose PENDING/UNKNOWN, do not fake failure.
~~~

### 19.3. Các câu hỏi

1. Tại sao `session.executeWrite(tx -> sendEmail(); graphUpdate(tx))` không an toàn?
2. Driver retry một callback có nghĩa commit từ attempt đầu đã thành công hay thất bại?
3. `executeRead` có thể gọi lại callback không?
4. Nếu Java tăng `AtomicInteger attempts` trong callback, có nên dùng giá trị đó làm business counter không?
5. `MERGE (d:Device {key:...})` có đảm bảo một HTTP operation cộng counter chỉ một lần không?
6. Unique constraint cho `AppliedCommand.id` giúp gì khi client retry sau timeout?
7. Unique ID trùng nhưng payload khác cần xử lý thế nào?
8. `executeWrite` có tự commit Redis và Cassandra cùng Neo4j không?
9. Tại sao không nên trả `Result` trực tiếp từ callback?
10. `neo4j://` và `bolt://` có cùng ý nghĩa routing trong cluster không?
11. Bookmarks bảo vệ điều gì, và không bảo vệ điều gì?
12. Tại sao tăng `withMaxTransactionRetryTime` không chữa được một query `MATCH` mở rộng toàn graph?
13. Một query `SKIP 100000 LIMIT 20` có chắc chắn rẻ không?
14. Một request neo4j timeout có nên map thành `Optional.empty()` không?
15. Làm sao đảm bảo một device chỉ có một `LOCATED_AT` khi hai người quản trị sửa đồng thời?

### 19.4. Gợi ý lời giải

- **Câu 1:** callback có thể được gọi lại, email không rollback; nên dùng outbox/worker idempotent.
- **Câu 2:** không thể kết luận chỉ từ việc retry; phải xét loại lỗi và khả năng commit outcome chưa rõ, bảo vệ bằng idempotency.
- **Câu 3:** có, managed read transaction cũng có thể retry lỗi phù hợp.
- **Câu 4:** không; nó có thể đếm số attempts thay vì operations thành công.
- **Câu 5:** không; `MERGE` bảo vệ existence pattern, còn phép cộng vẫn chạy lại khi operation replay.
- **Câu 6:** chặn duplicate receipt/commit với cùng ID và giúp đối soát; cần kiểm tra fingerprint.
- **Câu 7:** trả idempotency conflict, không cho payload B nhận kết quả của A.
- **Câu 8:** không; Neo4j transaction chỉ bảo vệ dữ liệu Neo4j trong phạm vi transaction, external stores cần workflow.
- **Câu 9:** `Result` gắn với transaction/session, phải materialize DTO/primitive trước khi callback kết thúc.
- **Câu 10:** `neo4j://` dùng routing; `bolt://` là direct connection theo driver semantics.
- **Câu 11:** causal progress giữa Neo4j sessions; không bảo đảm Redis/MongoDB/Cassandra đã cập nhật.
- **Câu 12:** retry budget chỉ điều khiển lỗi có thể retry, không làm Cypher scan/traverse bớt dữ liệu.
- **Câu 13:** không; offset sâu có thể vẫn duyệt/sort nhiều rows.
- **Câu 14:** không; timeout là dependency failure hoặc unknown write outcome, không phải not found.
- **Câu 15:** cần lock/version/conditional graph mutation đã kiểm thử concurrency, constraint định danh và/hoặc một owner serialize decisions; chỉ `MERGE` cạnh chưa đủ.

### 19.5. Mở rộng tình huống

Giả sử `op-117` đã commit vào Neo4j nhưng response mất. Lần retry mới `operationId=op-118` vì controller tự sinh UUID mới. Hãy mô tả vì sao **mọi unique constraint dựa trên `op-118` không phát hiện được** đây là cùng request của user.

Tiếp đó, giả sử receipt `op-117` còn nhưng event `DeviceAssigned(version=8)` được publisher gửi hai lần, trong khi event `DeviceRemoved(version=9)` đã được consumer Redis xử lý trước đó. Làm sao dùng **version/generation/tombstone** để không tái tạo quan hệ cache đã bị xóa? Vì sao một callback Neo4j retry-safe vẫn chưa đủ làm toàn bộ pipeline exactly-once?

## 20. Checklist khi dùng managed transaction trong Java/Neo4j

1. **Biết rõ dùng `executeRead` hay `executeWrite`** và ảnh hưởng đến routing.
2. **Không giả định callback được chạy đúng một lần.**
3. **Không đặt HTTP/email/Redis/Cassandra/MongoDB side effect trong callback** rồi trông chờ rollback.
4. **Cố định `operationId`, payloadHash, tenant và thời gian nghiệp vụ trước callback** nếu các giá trị phải ổn định khi replay.
5. **Giữ callback ngắn**, không xử lý CPU nặng hoặc blocking external I/O.
6. **Chỉ chạy Neo4j transaction work và mapping cục bộ** trong callback.
7. **Materialize `Result` thành DTO/primitive** trước khi callback kết thúc.
8. **Dùng một Driver lâu sống, Session ngắn sống**, không share Session concurrent giữa threads.
9. **Chọn database tường minh** khi cần, không nhầm database scope với tenant authorization.
10. **Dùng Cypher parameters**, tránh ghép chuỗi user input.
11. **Có unique constraints cho business keys và operation IDs** khi tính đúng đắn yêu cầu.
12. **Không coi `MERGE` là business idempotency cho các phép tăng/side effects**.
13. **Phân biệt commit success, conflict, not found và outcome unknown**.
14. **Không retry all exceptions mù quáng** ngoài managed transaction.
15. **Đặt retry budget, query timeout và API deadline tương thích**.
16. **Hiểu driver/bookmark routing** khi cần read-your-writes qua nhiều sessions.
17. **Kiểm thử contention, deadlock và điều kiện version/cardinality trên graph thật**.
18. **Không giả định Neo4j transaction kéo theo Redis/Cassandra/MongoDB**; dùng outbox/saga.
19. **Consumer downstream có dedup/version** vì publisher thường có thể gửi lại event.
20. **Đo latency, retries, locks, transaction duration, plan và memory**.
21. **Giới hạn graph expansion, SKIP/LIMIT và response size** theo query pattern.
22. **Không dùng kết quả lỗi thành `Optional.empty()`** hoặc “đã áp dụng = false” nếu chưa biết.
23. **Tách Spring `@Transactional` với managed driver retries** khi cùng ứng dụng dùng hai abstraction.
24. **Có chính sách operation receipt retention và reconciliation** khi ACK commit mất.
25. **Chạy integration test với Neo4j phù hợp phiên bản và topology**, không coi mock là bằng chứng về retry/ACID.

## Kết luận

**Managed transaction** trong Neo4j Java Driver giúp Java code gọn hơn vì Driver quản lý transaction lifecycle và **có thể chạy lại toàn bộ transaction callback** trước những lỗi được xem là retryable. Đổi lại, callback phải được thiết kế **replay-safe**: không gây side effect ngoài Neo4j, không dựa vào mutable state dùng chung, không tạo operation ID mới mỗi lần thử và phải materialize kết quả trước khi transaction đóng. Transaction Neo4j có thể commit/rollback các mutation graph cùng nhau, nhưng **không tự đảm bảo một HTTP command chỉ có tác động đúng một lần**, đặc biệt khi ACK commit thất lạc. Với phép ghi không idempotent, hãy dùng **operation ID ổn định, unique constraint, receipt/fingerprint và đường đối soát kết quả chưa rõ**. Khi cần cập nhật Redis, Cassandra, MongoDB hoặc gửi message, chọn **outbox, idempotent consumer hoặc saga** thay vì nhét ngoại tác vào callback. Một giải pháp Java/Neo4j đáng tin cậy cần kết hợp managed retries, transaction boundary, causal bookmarks, concurrency testing, query plan và giới hạn tài nguyên theo đúng hợp đồng nghiệp vụ.
