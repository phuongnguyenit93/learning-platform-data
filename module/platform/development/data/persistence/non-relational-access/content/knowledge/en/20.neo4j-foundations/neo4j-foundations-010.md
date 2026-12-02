# Giao dịch khi cập nhật nhiều đỉnh hoặc quan hệ có liên quan

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — tìm hiểu cách ứng dụng Java truy cập và thiết kế dữ liệu NoSQL dạng document, key-value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j; đánh giá chỉ mục, tính nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi.  
> **Chương:** Neo4j căn bản. Bài này tập trung vào **transaction khi một thao tác nghiệp vụ phải cập nhật nhiều node và relationship liên quan**: làm tất cả cùng commit hoặc cùng rollback **trong một Neo4j database**, giữ quy tắc cardinality, xử lý cạnh tranh, retry và trạng thái chưa rõ sau timeout.

Một nhân viên được chuyển từ nhóm A sang nhóm B. Đồ thị có `(:Employee)-[:MEMBER_OF]->(:Team)` và node `Employee` chứa `currentTeamId`. Nếu Java xóa cạnh cũ trong transaction thứ nhất, tạo cạnh mới trong transaction thứ hai, rồi cập nhật property trong transaction thứ ba, ứng dụng có thể crash ở giữa. Khi đó graph có thể không còn cạnh nào, có hai cạnh, hoặc property chỉ sai nhóm. **Cùng một ý định nghiệp vụ phải có một ranh giới commit rõ ràng**.

Neo4j hỗ trợ transaction có tính nguyên tử trên các node, relationship và property được sửa trong cùng database. Nhưng transaction không tự suy ra quy tắc “một nhân viên chỉ có một nhóm”, không tự biến `MERGE` thành uniqueness constraint cho mọi cạnh, và **không commit nguyên tử cùng MongoDB, Redis, Cassandra hay email/payment**. Bài học phân biệt những gì Neo4j bảo đảm với những gì Java service phải thiết kế thêm.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích được **ACID** trong một Neo4j transaction và lý do cần nhóm các thay đổi node/relationship liên quan.
2. Phân biệt một Cypher statement, auto-commit transaction, **managed transaction** và **explicit transaction** trong Java Driver.
3. Thực hiện thao tác nhiều bước trong **cùng transaction**, kiểm tra kết quả, commit hoặc rollback khi thiếu endpoint hay vi phạm invariant.
4. Dùng `MATCH`/`MERGE`/`CREATE`/`DELETE`/`DETACH DELETE` đúng ý định, kết hợp uniqueness constraints và business identity.
5. Phân biệt **atomicity** với **đúng đắn khi có hai writers đồng thời**, hiểu khóa, optimistic version và tranh chấp trên một node neo (anchor).
6. Viết code Java Driver với `Session.executeWrite`, `executeRead`, `beginTransaction`, parameter binding và quản lý session đúng vòng đời.
7. Phân loại lỗi transient, stale version, constraint conflict và **unknown commit outcome** khi response bị mất; không lặp side effect bên ngoài trong callback được retry.
8. Chọn outbox/idempotency/reconciliation khi một workflow còn phải cập nhật MongoDB, Redis, Cassandra hoặc hệ thống bên ngoài.
9. Đo và kiểm thử rollback, race condition, deadlock, tenant isolation, thao tác xóa và chi phí transaction lớn.

## 2. Bài toán dẫn nhập: một thay đổi liên quan tới nhiều thành phần graph

Xét graph quản lý nhiệm vụ:

```mermaid
flowchart LR
    T["Task task-104\nversion=7\nstatus=ACTIVE"] -->|"ASSIGNED_TO"| A["Project project-A"]
    B["Project project-B"]
```

Yêu cầu nghiệp vụ:

> Chuyển `Task task-104` từ project A sang project B, đồng thời cập nhật `Task.version` và `Task.updatedAt`. Sau khi xử lý thành công, Task phải có **đúng một** cạnh `ASSIGNED_TO` trỏ tới một Project thuộc cùng tenant.

Một cách thực hiện sai:

```text
TX1: DELETE (task)-[:ASSIGNED_TO]->(project-A)  => COMMIT
TX2: CREATE (task)-[:ASSIGNED_TO]->(project-B)  => COMMIT
TX3: SET task.version=8, task.updatedAt=now     => COMMIT
```

Nếu TX2 thất bại, không có rollback cho TX1 đã commit. Nếu TX3 thất bại, graph có cạnh mới nhưng metadata version vẫn cũ. Nếu hai Java instances xử lý chuyển nhóm cùng lúc, chúng có thể tạo cạnh tới **hai project khác nhau** nếu không có quy tắc đồng thời.

Thay vào đó:

```text
BEGIN TRANSACTION
  xác định Task theo (tenantId, id)
  xác định target Project theo (tenantId, id)
  giữ khóa/thỏa điều kiện version theo hợp đồng
  xóa cạnh ASSIGNED_TO cũ
  tạo cạnh ASSIGNED_TO mới
  cập nhật Task.version và updatedAt
  kiểm tra kết quả cuối
COMMIT

Nếu có lỗi trước commit => ROLLBACK toàn bộ thay đổi trong TX.
```

**Điều cốt lõi:** Commit nguyên tử không thay thế việc **kiểm tra business invariant**, và câu “rollback khi lỗi” chỉ áp dụng cho những thao tác **thực sự nằm trong cùng transaction**.

## 3. ACID trong Neo4j có nghĩa gì?

Neo4j là một graph database có transactions. Trong phạm vi một transaction được hỗ trợ trong cùng database:

| Thuộc tính | Ý nghĩa thực hành | Không được suy ra |
| --- | --- | --- |
| **Atomicity** | Các thay đổi của transaction được commit hoặc rollback như một đơn vị | Ghi Redis và gửi email cũng cùng rollback |
| **Consistency** | Các ràng buộc database và quy tắc thực thi được bảo vệ theo semantics của engine | Mọi invariant tùy ý của domain đều tự được kiểm tra |
| **Isolation** | Transaction có cơ chế cô lập và khóa để phối hợp truy cập đồng thời | Mọi cách ghép `MATCH` + `SET` đều an toàn như serializable business transaction |
| **Durability** | Khi commit được xác nhận theo cấu hình database, trạng thái được duy trì theo chính sách của Neo4j | Không bao giờ mất dữ liệu trong mọi kịch bản phá hủy, backup hoặc cross-region |

Neo4j thường triển khai mức cô lập theo chính sách giao dịch **read-committed** và sử dụng khóa khi ghi; không nên tự quảng bá toàn bộ transaction là **serializable** cho mọi mẫu đọc rồi ghi. Cần xem phiên bản/runtime cụ thể, đặc biệt các thao tác đọc trạng thái rồi quyết định cập nhật ở statement khác.

### 3.1. Transaction boundary là ranh giới quan trọng nhất

Trong một transaction, bạn có thể:

- Tạo nhiều node.
- Tạo/xóa nhiều relationship.
- Đổi labels và properties.
- Xóa một node cùng những relationship liên quan, nếu dùng thao tác phù hợp.
- Kiểm tra các giá trị đọc, quyết định commit hay rollback.

Nhưng transaction này thuộc về **một Neo4j database cụ thể**. Nếu workflow gồm hai Neo4j databases độc lập hoặc thêm MongoDB/Redis/Cassandra, không được hứa commit nguyên tử xuyên chúng chỉ bằng cách mở một Java method có `@Transactional` hoặc gọi hai driver liên tiếp.

### 3.2. ACID không đồng nghĩa retry tự an toàn

Một transaction có thể đã commit, nhưng kết nối bị đứt trước khi Java nhận phản hồi. Client thấy timeout, **không thể tự suy rằng rollback đã xảy ra**. Nếu retry là một HTTP request mới dùng ID mới, vẫn có thể tạo duplicate node/event, dù từng Neo4j transaction riêng lẻ đều atomic.

## 4. Schema và ràng buộc trước khi viết transaction

Dùng graph:

```mermaid
flowchart LR
    E["Employee\n(tenantId, id)\nversion"] -->|"MEMBER_OF"| T["Team\n(tenantId, id)"]
    K["Task\n(tenantId, id)\nversion"] -->|"ASSIGNED_TO"| P["Project\n(tenantId, id)"]
```

Khóa nghiệp vụ:

- `Task` duy nhất theo `(tenantId, id)`.
- `Project` duy nhất theo `(tenantId, id)`.
- Một Task đang hoạt động có **đúng một** quan hệ `ASSIGNED_TO` theo domain.
- Hai endpoint của mỗi cạnh thuộc cùng tenant (trừ trường hợp cross-tenant được ủy quyền theo chính sách khác).

### 4.1. Uniqueness constraints cho node

```cypher
CREATE CONSTRAINT task_tenant_id IF NOT EXISTS
FOR (t:Task)
REQUIRE (t.tenantId, t.id) IS UNIQUE;

CREATE CONSTRAINT project_tenant_id IF NOT EXISTS
FOR (p:Project)
REQUIRE (p.tenantId, p.id) IS UNIQUE;
```

Cú pháp ví dụ áp dụng cho các phiên bản Neo4j hỗ trợ composite uniqueness constraints; edition và version cụ thể phải được xác minh trong hệ thống. Khởi tạo constraints ở **schema migration**, không chạy trên mỗi HTTP request. Constraint có thể không được tạo nếu dữ liệu hiện tại đã trùng; phải xử lý dữ liệu cũ trước.

### 4.2. Constraint node không tự bảo vệ cardinality của relationship

Giả sử cả Task và Project đều unique:

```cypher
MATCH (t:Task {tenantId: "tenant-a", id: "task-104"})
MATCH (p1:Project {tenantId: "tenant-a", id: "project-A"})
MATCH (p2:Project {tenantId: "tenant-a", id: "project-B"})
CREATE (t)-[:ASSIGNED_TO]->(p1)
CREATE (t)-[:ASSIGNED_TO]->(p2);
```

Mỗi endpoint vẫn unique, nhưng Task có **hai cạnh** `ASSIGNED_TO`. Nếu domain chỉ cho phép một, cần giao thức cập nhật bảo vệ invariant. Một constraint trên `Task.id` không tự tạo ràng buộc “chỉ một cạnh outbound type X”.

### 4.3. Dữ liệu test khởi tạo

```cypher
MERGE (t:Task {tenantId: "tenant-a", id: "task-104"})
ON CREATE SET t.status = "ACTIVE", t.version = 7;

MERGE (a:Project {tenantId: "tenant-a", id: "project-A"})
ON CREATE SET a.name = "Dự án A";

MERGE (b:Project {tenantId: "tenant-a", id: "project-B"})
ON CREATE SET b.name = "Dự án B";

MATCH (t:Task {tenantId: "tenant-a", id: "task-104"})
MATCH (a:Project {tenantId: "tenant-a", id: "project-A"})
MERGE (t)-[:ASSIGNED_TO]->(a);
```

Chỉ chạy fixture trong môi trường test. `MERGE` giúp tránh tạo cùng pattern một cách vô thức trong những trường hợp thông thường, nhưng với concurrent writers và đặc biệt quy tắc cạnh duy nhất theo domain, **vẫn cần constraint/protocol/kiểm thử cạnh tranh phù hợp**.

## 5. Một câu lệnh Cypher nhiều thay đổi cũng là một transaction

Để nối một Customer và Order rồi cập nhật trạng thái Order:

```cypher
MATCH (c:Customer {tenantId: $tenantId, id: $customerId})
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
MERGE (c)-[:PLACED]->(o)
SET o.status = "CONFIRMED",
    o.updatedAt = datetime()
RETURN o.id AS orderId, o.status AS status;
```

Các mệnh đề trong cùng statement được thực thi như một đơn vị giao dịch, theo transaction mà nó thuộc về. Khi chạy một statement độc lập trong auto-commit mode, đơn vị commit là statement đó. Nếu statement được gọi bên trong explicit/managed transaction, nó tham gia vào transaction **đang mở** thay vì tự commit riêng.

**Lưu ý quan trọng:** Nếu `MATCH` không tìm thấy Customer hoặc Order, query có thể trả **0 record mà không ném exception**. Vì vậy, không coi “Cypher chạy không lỗi” là bằng chứng hai endpoints đã tồn tại hoặc edge đã được tạo. Java phải kiểm tra result count hoặc dùng `single()`/logic domain để coi thiếu endpoint là thất bại.

### 5.1. Một statement so với nhiều statement

| Cách chạy | Phạm vi atomicity | Khi nào phù hợp |
| --- | --- | --- |
| Một Cypher statement độc lập | Những thay đổi trong statement đó | Một thao tác graph biểu đạt gọn bằng Cypher |
| Nhiều `session.run(...)` auto-commit | Mỗi statement là ranh giới riêng | Chỉ khi các bước thực sự độc lập |
| Nhiều `tx.run(...)` trong **một** transaction | Tất cả statement nằm trong một commit/rollback | Quy trình nhiều bước có kiểm tra ở Java |
| `session.executeWrite(callback)` | Driver quản lý transaction cho callback | Luồng nghiệp vụ cần commit/rollback và retry transient có kiểm soát |
| `session.beginTransaction()` | Ứng dụng tự commit/rollback | Cần điều khiển thủ công ranh giới và kết quả |

**Không có quy tắc “càng nhiều statement càng an toàn”.** Khi có thể diễn đạt cùng invariant thành một statement rõ ràng, cách này thường dễ kiểm soát hơn. Khi cần đọc/validate/chọn nhánh bằng Java, dùng transaction explicit/managed nhưng phải quản lý locks và race.

## 6. Java Neo4j Driver: thiết lập vòng đời kết nối

Ví dụ dùng API Neo4j Java Driver theo phong cách hiện đại `org.neo4j.driver`. Dependency/driver version phải tương thích với Neo4j server; cấu hình TLS, database và connection pool từ môi trường.

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

String uri = System.getenv("NEO4J_URI");
String user = System.getenv("NEO4J_USER");
String password = System.getenv("NEO4J_PASSWORD");

if (uri == null || user == null || password == null) {
    throw new IllegalStateException("Missing Neo4j configuration");
}

try (Driver driver =
        GraphDatabase.driver(uri, AuthTokens.basic(user, password))) {

    driver.verifyConnectivity();

    try (Session session = driver.session(
            SessionConfig.forDatabase("neo4j"))) {
        // Chạy query/transaction trong phạm vi session này.
    }
}
```

- `Driver` sở hữu connection pool, thường tạo **một instance cho vòng đời ứng dụng**.
- `Session` là phạm vi đơn vị công việc và **không được chia sẻ giữa các threads**.
- Dùng `SessionConfig.forDatabase(...)` để tránh query nhầm database khi hệ có nhiều database.
- Không tự hardcode secrets, không log mật khẩu, URI chứa credential hoặc payload nhạy cảm.
- `verifyConnectivity()` chỉ kiểm tra kết nối sớm; **không chứng minh** mọi query có đủ quyền đọc/ghi các label/database cụ thể.

## 7. Managed transaction: executeWrite và executeRead

Neo4j Java Driver hỗ trợ managed transaction callback:

```java
import java.util.Map;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    String status = session.executeWrite(tx -> tx.run(
        """
        MATCH (o:Order {tenantId: $tenantId, id: $orderId})
        SET o.status = $status,
            o.updatedAt = datetime()
        RETURN o.status AS status
        """,
        Map.of(
            "tenantId", tenantId,
            "orderId", orderId,
            "status", "CONFIRMED"
        )
    ).single().get("status").asString());
}
```

Callback chạy trong một transaction do driver quản lý. Nếu callback hoàn thành bình thường, driver thực hiện commit theo cơ chế của nó; nếu callback ném exception trước commit, transaction được rollback. Với lỗi transient phù hợp chính sách, driver **có thể retry toàn bộ callback**.

### 7.1. Quy tắc cho callback có thể retry

- Chỉ gọi thao tác Neo4j hoặc logic thuần có thể chạy lại **an toàn** trong callback.
- Dùng ID và tham số nghiệp vụ **ổn định giữa các lần gọi callback**.
- Không gửi email, gọi payment gateway, publish Redis hoặc ghi file từ callback rồi mặc nhiên coi chúng sẽ rollback.
- Nếu callback cần tạo UUID/operation ID, thường tạo **bên ngoài** callback và truyền vào.
- Không giữ/tham chiếu `Result` chưa tiêu thụ sau khi transaction kết thúc; trả DTO hoặc giá trị đã materialize.
- Phân biệt lỗi **xung đột nghiệp vụ** do app chủ động ném với lỗi **transient** mà driver được phép retry; không retry mọi loại lỗi một cách mù quáng.

### 7.2. executeRead là phạm vi đọc

Định nghĩa DTO để trả ra khỏi transaction, thay vì giữ `Result` chưa được tiêu thụ:

```java
record TaskView(String id, long version, String projectId) {}
```

Ánh xạ tường minh các giá trị trả về và xử lý property tùy chọn:

```java
try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    TaskView view = session.executeRead(tx -> {
        var record = tx.run(
            """
            MATCH (t:Task {tenantId: $tenantId, id: $taskId})
            OPTIONAL MATCH (t)-[:ASSIGNED_TO]->(p:Project)
            RETURN t.id AS taskId,
                   t.version AS version,
                   p.id AS projectId
            """,
            Map.of("tenantId", tenantId, "taskId", taskId)
        ).single();

        return new TaskView(
            record.get("taskId").asString(),
            record.get("version").asLong(),
            record.get("projectId").isNull()
                ? null
                : record.get("projectId").asString()
        );
    });
}
```

Với ràng buộc “Task có đúng một project”, `OPTIONAL MATCH` có thể trả **nhiều records** nếu graph đã bị lỗi cardinality. `single()` khi ấy sẽ phát hiện số record không đúng thay vì lặng lẽ chọn một cạnh ngẫu nhiên. Không dựa vào `executeRead` để bảo vệ một read–modify–write tiếp theo ở transaction **khác**.

## 8. Managed transaction nhiều bước: chuyển Task từ Project A sang B

Đây là ví dụ trung tâm. Bất biến:

- Task, Project B phải tồn tại và có cùng `tenantId`.
- `Task.version` ban đầu là `expectedVersion` của request.
- Sau commit, Task có **đúng một** cạnh `ASSIGNED_TO` tới Project B.
- Nếu Project B thiếu hoặc version đã đổi, **không có thay đổi nào được giữ lại**.
- Mỗi request có `operationId` ổn định để đối soát khi kết quả commit chưa rõ.

### 8.1. Cách viết Java trong một executeWrite

```java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Record;

record AssignmentResult(
    String taskId, String projectId, long newVersion
) {}

final class TaskAssignments {
    private final Driver driver;
    private final String database;

    TaskAssignments(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    AssignmentResult reassign(
        String tenantId,
        String taskId,
        String targetProjectId,
        long expectedVersion
    ) {
        long expectedNext = Math.addExact(expectedVersion, 1L);
        Map<String, Object> args = Map.of(
            "tenantId", tenantId,
            "taskId", taskId,
            "projectId", targetProjectId
        );

        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {

            return session.executeWrite(tx -> {

                // Bước 1: ghi ngay vào Task để lấy write lock
                // trên cùng node neo; tăng version trong DB.
                var versionRows = tx.run(
                    """
                    MATCH (t:Task {
                      tenantId: $tenantId, id: $taskId
                    })
                    SET t.version = t.version + 1
                    RETURN t.version AS newVersion
                    """, args
                ).list();

                if (versionRows.size() != 1) {
                    throw new IllegalStateException(
                        "Task not found or duplicate identity"
                    );
                }
                long newVersion = versionRows.get(0)
                    .get("newVersion").asLong();

                if (newVersion != expectedNext) {
                    throw new IllegalStateException(
                        "Stale task version"
                    );
                }

                // Bước 2: Project đích phải tồn tại.
                var projectRows = tx.run(
                    """
                    MATCH (p:Project {
                      tenantId: $tenantId, id: $projectId
                    })
                    RETURN p.id AS id
                    """, args
                ).list();

                if (projectRows.size() != 1) {
                    throw new IllegalStateException(
                        "Target project not found"
                    );
                }

                // Bước 3: xóa tất cả cạnh assignment cũ.
                tx.run(
                    """
                    MATCH (t:Task {
                      tenantId: $tenantId, id: $taskId
                    })-[old:ASSIGNED_TO]->(:Project)
                    DELETE old
                    """, args
                ).consume();

                // Bước 4: tạo cạnh mới và cập nhật metadata.
                Record result = tx.run(
                    """
                    MATCH (t:Task {
                      tenantId: $tenantId, id: $taskId
                    })
                    MATCH (p:Project {
                      tenantId: $tenantId, id: $projectId
                    })
                    CREATE (t)-[:ASSIGNED_TO {
                      assignedAt: datetime()
                    }]->(p)
                    SET t.updatedAt = datetime()
                    RETURN t.id AS taskId, p.id AS projectId
                    """, args
                ).single();

                return new AssignmentResult(
                    result.get("taskId").asString(),
                    result.get("projectId").asString(),
                    newVersion
                );
            });
        }
    }
}
```

**Đây là một ví dụ có chủ ý khóa node neo `Task` bằng thao tác `SET t.version = t.version + 1` trước khi xử lý các relationship.** Neo4j phải phối hợp các writes trên node đó; hai writers tuân thủ giao thức này sẽ tranh khóa trên cùng `Task`, giúp tránh trường hợp mỗi writer đọc trạng thái cũ rồi tự tạo cạnh khác mà không biết nhau.

Nếu bước 2, 3 hoặc 4 thất bại và callback ném exception, transaction rollback cả việc tăng version ở bước 1. Nếu expectedVersion sai, exception ở bước 1 cũng dẫn tới rollback. Không tự bắt exception trong callback rồi trả “thành công”, vì như vậy driver có thể commit các thay đổi đã thực hiện trước đó.

**Điều kiện áp dụng:** Tất cả writers sửa assignment phải đi qua cùng giao thức; nếu một service khác tạo relationship `ASSIGNED_TO` bằng câu `CREATE` không khóa/kiểm tra `Task`, invariant vẫn có thể bị phá. Ví dụ cũng không bao gồm authorization, idempotency ledger và domain exception mapping đầy đủ — những phần này phải bổ sung trong sản phẩm.

### 8.2. Vì sao không chỉ làm một MATCH rồi MERGE cạnh?

Một câu:

```cypher
MATCH (t:Task {tenantId: $tenantId, id: $taskId})
MATCH (p:Project {tenantId: $tenantId, id: $projectId})
MERGE (t)-[:ASSIGNED_TO]->(p);
```

chỉ xử lý **mẫu cạnh giữa hai endpoints đó**. Nó không xóa cạnh cũ tới project A. Kể cả nếu không tạo thêm bản sao cạnh B, Task vẫn có thể mang hai assignments A và B. Hợp đồng phải nói rõ “thêm membership” hay “chuyển ownership độc quyền”; hai thao tác không cùng semantics.

### 8.3. Vì sao tăng version trước khi kiểm tra?

Nếu Java làm:

```text
MATCH task, đọc version=7, đọc cạnh cũ
... nhiều xử lý phía Java ...
DELETE old và CREATE new
SET t.version=8
```

hai writers có thể cùng đọc version 7 trước khi bất kỳ writer nào lấy write lock. Việc kiểm tra stale version **sau khi đã có write lock trên anchor** và dùng phép tăng dựa trên property hiện tại giúp trình tự dễ kiểm soát hơn. Tuy vậy, không coi pattern là phép màu bảo đảm serializable cho mọi query; phải kiểm thử contention với driver/database version đang dùng.

**Chú ý:** Nếu version có thể null, biểu thức `t.version + 1` không phù hợp. Schema/migration phải khởi tạo version kiểu integer cho mọi Task trước khi dùng pattern này.

## 9. Explicit transaction: tự commit hoặc rollback

Khi cần điều khiển thời điểm commit tường minh, Java Driver có `Session.beginTransaction()`.

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Transaction;
import java.util.Map;

try (Session session = driver.session(
        SessionConfig.forDatabase("neo4j"))) {

    try (Transaction tx = session.beginTransaction()) {

        var customer = tx.run(
            """
            MATCH (c:Customer {
              tenantId: $tenantId, id: $customerId
            })
            RETURN c.id AS id
            """,
            Map.of("tenantId", tenantId, "customerId", customerId)
        ).single();

        tx.run(
            """
            MATCH (c:Customer {
              tenantId: $tenantId, id: $customerId
            })
            MATCH (o:Order {
              tenantId: $tenantId, id: $orderId
            })
            MERGE (c)-[:PLACED]->(o)
            SET o.status = "CONFIRMED"
            """,
            Map.of(
                "tenantId", tenantId,
                "customerId", customerId,
                "orderId", orderId
            )
        ).consume();

        tx.commit();
    }
}
```

Điểm cần nhớ:

- `commit()` là điểm yêu cầu database commit transaction.
- Nếu code ném exception và transaction đóng khi chưa commit, phần ghi chưa commit được rollback theo API/lifecycle.
- Nếu exception xảy ra **trong khi commit** hoặc mất kết nối khi chờ ACK, trạng thái commit có thể **chưa xác định** ở client; không tự khẳng định rollback.
- Với explicit transaction, ứng dụng tự chịu trách nhiệm retry nếu cần; managed transaction có hỗ trợ retry lỗi transient theo policy.
- `consume()` bảo đảm result của một statement được xử lý đầy đủ trong phạm vi transaction. Đừng bỏ qua result rồi nhầm thời điểm statement hoàn thành.
- Ví dụ ở trên kiểm tra Customer tồn tại, nhưng statement thứ hai vẫn cần kiểm tra rằng Order tồn tại để không trả thành công giả. Mã production phải kiểm tra summary counters hoặc `RETURN` có đúng một dòng.

### 9.1. Khi nào chọn managed hay explicit?

| Điều kiện | Managed `executeWrite` | Explicit `beginTransaction` |
| --- | --- | --- |
| Nhiều bước với callback Java | Phù hợp, ít boilerplate | Phù hợp khi cần điều khiển sâu |
| Commit/rollback do ai quản lý | Driver theo callback | Ứng dụng chủ động |
| Retry transient | Driver có thể retry callback | Ứng dụng tự thiết kế retry |
| Nguy cơ side effect trong transaction | Callback có thể chạy lại, phải tránh | Vẫn không được trộn external side effect vào transaction |
| Thực thi dài, tương tác người dùng | Không nên giữ mở lâu | Cũng không nên giữ transaction chờ người dùng |
| Phạm vi database | Một Neo4j database | Một Neo4j database |

Mặc định hợp lý cho service API là **managed transaction với callback ngắn, idempotent ở tầng logic**, chỉ dùng explicit khi có lý do cụ thể.

## 10. Transaction rollback khi thiếu endpoint hoặc lỗi giữa chừng

Một yêu cầu cần cập nhật ba thành phần:

```text
Task.version: 7 -> 8
Task -[:ASSIGNED_TO]-> Project A  (xóa)
Task -[:ASSIGNED_TO]-> Project B  (tạo)
```

Nếu Project B không tồn tại:

- Không được xóa assignment A rồi kết thúc.
- Không được tăng version thành 8.
- API trả trạng thái không tồn tại/xung đột theo policy.
- Một lần đọc mới phải thấy nguyên trạng trước transaction.

### 10.1. Lỗi logic trong callback phải ném exception

```java
return session.executeWrite(tx -> {
    tx.run("MATCH (t:Task {id:$id}) SET t.version = t.version + 1",
           Map.of("id", taskId)).consume();

    if (!targetIsAllowed) {
        // Ném exception để toàn bộ tx rollback.
        throw new IllegalArgumentException(
            "Target project not authorized"
        );
    }

    // Các lệnh khác...
    return result;
});
```

`targetIsAllowed` phải được xác định từ nguồn authorization tin cậy. Trong production, việc kiểm tra quyền cần diễn ra trước thay đổi khi có thể, nhưng **điều kiện cuối cùng dựa trên dữ liệu graph** cũng phải được kiểm soát dưới cùng transaction để tránh TOCTOU.

### 10.2. Không che lỗi bằng kết quả mặc định

Sai:

```java
session.executeWrite(tx -> {
    tx.run("MATCH (t:Task {id:$id}) SET t.version=t.version+1",
           Map.of("id", taskId)).consume();

    try {
        doRelatedGraphMutation(tx);
    } catch (Exception ignored) {
        return "OK"; // Lỗi bị nuốt; có thể commit phần đầu.
    }
    return "OK";
});
```

Nếu business effect liên quan chưa hoàn tất, callback phải ném exception hoặc chủ động rollback theo cơ chế phù hợp. Đừng dùng trạng thái “OK” khi chỉ một phần việc xong.

## 11. Atomicity không tự giải quyết hai writers đồng thời

Hai request cùng muốn chuyển `Task task-104`:

```text
A muốn chuyển sang Project B; expectedVersion=7
B muốn chuyển sang Project C; expectedVersion=7
```

Nếu cả hai dùng giao thức tăng/kiểm tra version dưới write lock trên Task, tối đa một request từ version 7 có thể hoàn tất, request còn lại nhận stale-version conflict. Nếu bỏ điều kiện version và chỉ “xóa mọi cạnh rồi tạo một cạnh” trong transaction, kết quả cuối có thể vẫn là một cạnh, nhưng **request thua có thể tưởng rằng nó cũng chuyển thành công theo ý định**. Đó là **lost update ở mức nghiệp vụ**.

### 11.1. Ba lớp bảo vệ khác nhau

| Cơ chế | Bảo vệ gì? | Chưa bảo vệ gì? |
| --- | --- | --- |
| Transaction atomicity | Không giữ một nửa thay đổi của cùng transaction | Không tự phân biệt hai yêu cầu cạnh tranh |
| Unique constraints | Không tạo node trùng theo business key đã ràng buộc | Không tự giới hạn số edge outbound theo domain |
| Lock/optimistic version | Điều phối writers cùng một anchor và phát hiện state cũ | Không tự chống retry của chính operation sau ACK mất |
| Operation ID/idempotency | Nhận diện cùng yêu cầu gửi lại | Không tự làm commit nguyên tử sang store khác |
| Outbox/reconciliation | Phục hồi hậu xử lý đa hệ | Không tạo distributed ACID transaction |

### 11.2. Lock của database khác distributed lock ngoài database

Neo4j có cơ chế khóa để phối hợp transactions trong database. Nếu Java dùng Redis lock như một lớp bổ sung, không thể mặc định nó thay thế lock/constraint trên Neo4j: Redis lease có thể hết hạn, worker cũ có thể tiếp tục chạy, Redis failover có thể ảnh hưởng quyền sở hữu. Với invariant nằm trong graph, **điều kiện cập nhật và ràng buộc gần dữ liệu** cần là lớp bảo vệ chính.

### 11.3. Deadlock và thứ tự lấy khóa

Hai transactions cập nhật A rồi B và B rồi A có thể chờ nhau:

```text
TX1: giữ write lock Node A; cần Node B
TX2: giữ write lock Node B; cần Node A
```

Neo4j có cơ chế phát hiện/giải quyết deadlock bằng cách abort một transaction theo semantics của engine. Ứng dụng cần có retry policy với backoff/jitter cho lỗi phù hợp, **không** bắt mọi exception rồi retry vô hạn. Khi biết cần sửa nhiều nodes, lấy khóa theo **thứ tự ID ổn định** có thể giảm xung đột, nhưng thứ tự khóa thực tế của query planner cũng phải được kiểm chứng; không coi sắp xếp input là bảo đảm tuyệt đối.

## 12. MERGE, CREATE, uniqueness và cạnh trùng

### 12.1. MERGE trên identity của node

```cypher
MERGE (t:Task {tenantId: $tenantId, id: $taskId})
ON CREATE SET t.version = 0,
              t.status = "ACTIVE"
RETURN t.id;
```

`MERGE` tìm pattern trước, tạo nếu chưa có. Nó không có nghĩa “upsert tự động nhất quán trong mọi race” khi không có constraint; đặt uniqueness constraint trên `Task(tenantId,id)`, rồi xử lý xung đột nếu nhiều writers cùng tạo.

### 12.2. MERGE relationship không thay bảo vệ “một assignment duy nhất”

```cypher
MATCH (t:Task {tenantId: $tenantId, id: $taskId})
MATCH (p:Project {tenantId: $tenantId, id: $projectId})
MERGE (t)-[:ASSIGNED_TO]->(p);
```

Đoạn này tránh một số trường hợp lặp cùng pattern đã khớp, nhưng vẫn có thể để cạnh khác tới Project khác. Trong race, phải xem lock behavior/constraints của mô hình thay vì mặc định `MERGE` làm mọi cạnh unique theo endpoints.

### 12.3. CREATE relationship cần quyết định idempotency

```cypher
MATCH (t:Task {tenantId: $tenantId, id: $taskId})
MATCH (p:Project {tenantId: $tenantId, id: $projectId})
CREATE (t)-[:ASSIGNED_TO]->(p);
```

Mỗi lần chạy đều có ý định tạo relationship mới. Nếu request timeout rồi retry mà không có operation identity, có thể có duplicate edge. Dùng `CREATE` khi muốn **một thực thể liên kết mới có identity riêng**, hoặc dùng `MERGE`/ràng buộc theo đúng hợp đồng.

### 12.4. Khi nên dùng node trung gian

Một relationship có nhiều metadata, history và vòng đời riêng (ví dụ membership có `membershipId`, role, hiệu lực, người duyệt) có thể phù hợp mô hình:

```mermaid
flowchart LR
    E["Employee"] -->|"HAS_MEMBERSHIP"| M["Membership\nid=m-42\nversion=3"]
    M -->|"OF_TEAM"| T["Team"]
```

Có thể tạo uniqueness constraint trên `Membership(tenantId,id)` và quản lý membership như một aggregate/node thực sự. Cách này không tự xóa nhu cầu transaction, nhưng làm explicit identity và dễ kiểm tra lifecycle hơn so với một edge không có business ID.

## 13. Delete nhiều cạnh và xóa node trong cùng transaction

Một thao tác nghỉ việc có thể yêu cầu:

1. Đặt `Employee.active=false`.
2. Xóa các cạnh `MEMBER_OF`.
3. Tạo một `DeactivationEvent`/audit node.
4. Không xóa các quan hệ lịch sử bắt buộc giữ.

Ví dụ một statement:

```cypher
MATCH (e:Employee {tenantId: $tenantId, id: $employeeId})
OPTIONAL MATCH (e)-[m:MEMBER_OF]->(:Team)
DELETE m
SET e.active = false,
    e.updatedAt = datetime()
CREATE (event:DeactivationEvent {
  tenantId: $tenantId,
  id: $eventId,
  employeeId: $employeeId,
  occurredAt: datetime()
})
CREATE (e)-[:HAS_EVENT]->(event)
RETURN e.id AS employeeId, event.id AS eventId;
```

**Đây là ví dụ khái niệm**: khi `OPTIONAL MATCH` khớp nhiều membership, mỗi dòng có thể khiến phần `CREATE` chạy nhiều lần, dẫn đến **nhiều event nodes cùng ID nghiệp vụ** hoặc conflict constraint. Không dùng nguyên statement này khi Employee có nhiều membership. Trong code thật, **tách bước xóa đa cạnh và tạo một event thành các statements trong một transaction**, hoặc viết một Cypher query gom cardinality thành một dòng (ví dụ subquery/aggregation theo version) trước khi tạo event.

### 13.1. Một mẫu an toàn hơn cho nhiều cạnh

```cypher
// Statement 1 trong cùng transaction:
MATCH (e:Employee {tenantId: $tenantId, id: $employeeId})
OPTIONAL MATCH (e)-[m:MEMBER_OF]->(:Team)
WITH e, collect(m) AS memberships
FOREACH (r IN memberships | DELETE r)
SET e.active = false, e.updatedAt = datetime()
RETURN e.id AS employeeId;
```

Sau khi đã xác minh một Employee được match, statement thứ hai trong **cùng transaction** tạo một audit event với `eventId` ổn định. Cách tách giúp không tạo một event cho mỗi edge. Cần hiểu semantics của `collect(null)` và dữ liệu đầu vào; nếu phiên bản/cấu trúc khó bảo đảm một dòng, nên dùng Java transaction với kiểm tra số lượng record.

### 13.2. DELETE và DETACH DELETE

```cypher
MATCH (e:Employee {tenantId: $tenantId, id: $employeeId})
DELETE e;
```

Thông thường không xóa được node còn relationships. Muốn xóa cả node và toàn bộ edges nối vào:

```cypher
MATCH (e:Employee {tenantId: $tenantId, id: $employeeId})
DETACH DELETE e;
```

`DETACH DELETE` **không tự xóa node ở phía bên kia**, nhưng xóa **mọi relationship** nối vào Employee, có thể phá history/invariant khác. Đây không phải “xóa an toàn”; phải chọn giữa hard delete/soft delete, kiểm soát tenant, quyền và retention.

**Không chạy `DETACH DELETE` với filter rộng** chỉ để “dọn lỗi quan hệ”. Từng quan hệ có thể thuộc nhiều workflow khác nhau.

## 14. Timeout và unknown commit outcome

Ba thời điểm lỗi khác nhau:

```mermaid
sequenceDiagram
    participant C as Client
    participant J as Java API
    participant N as Neo4j
    C->>J: Reassign Task, opId=R42
    J->>N: BEGIN + mutations
    N-->>J: Statements handled
    J->>N: COMMIT
    N->>N: Commit thành công
    N--xJ: Response commit bị mất
    J-->>C: Timeout / UNKNOWN
    C->>J: Retry cùng opId R42
    J->>N: Đối soát operation state
    N-->>J: Đã áp dụng / chưa rõ / xung đột
```

Nếu lỗi xảy ra **trước khi gửi bất cứ lệnh ghi nào**, ứng dụng có thể biết chưa có effect. Nếu transaction đã gửi lệnh nhưng **chưa commit** và được rollback xác định, có thể biết chưa commit. Nhưng nếu exception hoặc mất kết nối xảy ra **trong lúc commit**, không được coi mọi timeout là rollback.

### 14.1. Vì sao version chưa đủ để đối soát?

`Task.version` tăng từ 7 lên 8 có thể do:

- Chính operation R42 đã commit.
- Một request cạnh tranh R99 đã thắng.
- Một migration/service khác tuân thủ cùng quy ước version.
- Một writer bỏ qua hợp đồng version và gây ra dữ liệu không đáng tin.

Nếu chỉ thấy version 8, không thể kết luận R42 đã được áp dụng. Cần operation identity/result ledger ở nguồn sự thật khi API đòi trả chính xác kết quả của retry.

### 14.2. Retry callback và retry request là hai chuyện khác nhau

- **Driver-managed transaction retry**: driver có thể chạy lại callback sau một số lỗi transient theo chính sách, với cùng tham số đầu vào.
- **HTTP client retry**: một yêu cầu mới đi vào service, có thể đến instance khác, sau timeout của request trước.
- **Message redelivery**: worker xử lý cùng event vì chưa ACK hoặc vì broker gửi lại.

Cả ba đều có thể làm code Java chạy lại. Một transaction atomic không tự bảo vệ business effect khỏi việc **có hai transaction hợp lệ khác nhau cùng tạo cùng một thứ**. Dùng `operationId`, constraints và result replay.

## 15. Idempotency: dùng operation ID ổn định

Một ví dụ schema dành cho operation ledger bên trong Neo4j:

```cypher
CREATE CONSTRAINT operation_tenant_id IF NOT EXISTS
FOR (op:Operation)
REQUIRE (op.tenantId, op.id) IS UNIQUE;
```

Một operation có thể chứa:

```text
Operation:
  tenantId: tenant-a
  id: R42
  payloadHash: ...
  state: APPLIED
  resultTaskId: task-104
  resultVersion: 8
  createdAt: ...
```

Trong một transaction điều khiển nghiệp vụ:

1. Tìm operation theo `(tenantId, operationId)`.
2. Nếu đã `APPLIED` và payload hash giống nhau, **trả kết quả đã lưu**, không chạy lại mutation.
3. Nếu trùng ID nhưng payload khác, trả conflict.
4. Nếu chưa có, dùng constraint để claim operation theo giao thức chống race.
5. Thực hiện thay đổi Task và relationship.
6. Ghi `Operation.state=APPLIED` và kết quả trong **cùng transaction Neo4j**.
7. Commit. Nếu transaction rollback, không còn effect và không được để claim “đã hoàn tất” đứng độc lập.

### 15.1. MERGE một operation nhưng không kiểm tra state là chưa đủ

```cypher
MERGE (op:Operation {tenantId: $tenantId, id: $operationId})
ON CREATE SET op.payloadHash = $payloadHash;
```

Câu lệnh chỉ tạo/tìm node theo key. Nó không tự nói có được chạy business mutation tiếp hay không. Nếu app gọi lại cùng operation ID rồi vẫn thực hiện `CREATE` relationship, vẫn có thể duplicate. Cần kiểm tra **state và fingerprint** trước khi quyết định chạy lại.

### 15.2. Một operation có thể bị race khi hai instances cùng nhận retry

Nếu cả hai Java instances không thấy node `Operation` rồi cùng tạo, uniqueness constraint sẽ ngăn cả hai commit các node Operation trùng theo key; nhưng một caller có thể nhận constraint error/transient error. Ứng dụng phải **đối soát/retry đúng loại**, không mặc định “lỗi nghĩa là business chưa chạy”.

Có thể thiết kế giao thức serialization bằng thao tác ghi có lock trên operation node/aggregate anchor; phải kiểm thử hai requests đồng thời với cùng operation ID và khác payload.

## 16. Outbox: transaction Neo4j không bao trùm MongoDB/Redis/Cassandra

Giả sử Neo4j là nguồn sự thật của membership và Redis lưu cache membership. Một cách nguy hiểm:

```text
1. Neo4j COMMIT: Task.assignedTo = Project B
2. Java crash
3. Redis SET cache chưa chạy
```

Nếu đảo thứ tự:

```text
1. Redis SET cache = Project B
2. Neo4j transaction rollback
3. Cache nói B, graph vẫn A
```

Một phương án thường dùng là **transactional outbox** trong chính Neo4j:

```mermaid
flowchart LR
    A["Java API"] -->|"Một Neo4j transaction"| N["Update Task + Edge"]
    N --> O["Create OutboxEvent"]
    O --> W["Outbox worker"]
    W --> R["Redis cache"]
    W --> C["Cassandra projection"]
    W --> M["MongoDB read model"]
```

- Trong **một Neo4j transaction**, cập nhật graph và tạo `OutboxEvent` với `eventId` duy nhất.
- Worker đọc event chưa gửi, publish sang transport/kho đích.
- Worker có thể crash sau khi publish nhưng trước khi đánh dấu event hoàn tất; **sẽ publish lại**.
- Consumer phải dedupe theo `eventId` và xử lý out-of-order theo `aggregateVersion` nếu cần.
- Không nói outbox tạo transaction phân tán; nó tạo **khả năng phục hồi có chủ đích** sau commit nguồn sự thật.

### 16.1. Source of truth phải được thống nhất

Nếu MongoDB là nguồn sự thật của Order còn Neo4j chỉ là graph projection, **không** đặt transaction graph làm commit quyết định “Order đã thanh toán”. Lúc đó, transaction MongoDB/outbox phát event, consumer cập nhật Neo4j idempotent. Neo4j có thể tạm thời lag và cần reconciliation/backfill.

### 16.2. Không gửi external side effect trong executeWrite

```java
// Anti-pattern:
session.executeWrite(tx -> {
    tx.run("...", params).consume();
    paymentGateway.charge(card, amount);
    return "OK";
});
```

Nếu Neo4j commit/transaction được retry sau một lỗi transient hoặc callback ném exception sau charge, payment có thể chạy **nhiều lần** trong khi graph chỉ commit một trạng thái. Hãy tách side effect bên ngoài khỏi transaction và dùng idempotency key do payment provider hỗ trợ hoặc quy trình saga/outbox với kết quả đối soát.

## 17. Causal consistency, bookmarks và Neo4j cluster

Trong cluster, ứng dụng có thể cần bảo đảm **read-your-writes** khi chuyển request đọc sang session khác/instance khác. Neo4j Driver có cơ chế **bookmarks** để gắn quan hệ nhân quả giữa các transactions khi cấu hình/routing phù hợp.

Khái niệm:

```text
Session A: executeWrite -> commit -> bookmark B
Session B: tạo với bookmark B -> executeRead
=> Driver/server phối hợp đọc sau mốc commit được chỉ định
   theo semantics và topology hỗ trợ.
```

Cần phân biệt:

- **Bookmark** hỗ trợ causal ordering/visibility giữa sessions theo hợp đồng driver.
- Bookmark **không phải** business operation ID.
- Bookmark không làm MongoDB hoặc Redis cùng có snapshot với Neo4j.
- Bookmark không thay thế optimistic version hoặc khóa bảo vệ concurrent writers.
- Nếu dùng routing/leader/follower, cần chọn access mode, database và topology đúng; đọc từ một replica chưa theo kịp có thể khác kỳ vọng nếu không dùng cơ chế consistency phù hợp.

Driver API quản lý bookmarks có chi tiết khác nhau theo version; dùng bookmark manager/session config đã kiểm chứng trong dependency hiện hành thay vì tự tạo chuỗi bookmark.

## 18. Transaction dài, graph lớn và hiệu năng

Transaction càng rộng càng có thể:

- Giữ nhiều locks lâu hơn, làm request khác chờ.
- Tăng memory cho trạng thái chưa commit và tập kết quả trung gian.
- Gây deadlock/timeout khi nhiều jobs cập nhật các node giao nhau.
- Tăng chi phí commit, log, replication và phục hồi.
- Tạo fan-out lớn nếu query traversal không giới hạn.
- Khi thất bại, rollback một lượng công việc lớn.

### 18.1. Không trộn truy vấn không giới hạn với mutation hàng loạt

Ví dụ nguy hiểm:

```cypher
MATCH (n)-[r]->()
DELETE r;
```

Câu này có phạm vi cực rộng và có thể ảnh hưởng phần lớn graph; một transaction lớn không làm nó trở nên “an toàn”. Nên lọc bằng tenant/label/business ID và chia job theo các tập định danh rõ ràng, đo số node/edge được sửa và có kế hoạch khôi phục.

### 18.2. Chia batch đúng phạm vi invariant

Nếu cần migrate 10 triệu node độc lập, có thể chia thành transactions nhỏ theo batch. Nhưng nếu một invariant yêu cầu **tất cả thay đổi của một aggregate** commit cùng nhau, đừng chia giữa aggregate đó chỉ để giảm latency. Chọn đơn vị batch theo **phạm vi cần atomicity**.

Các công cụ Cypher như `CALL { ... } IN TRANSACTIONS` có thể xử lý theo batch trên các phiên bản hỗ trợ, nhưng nó chủ động chia thành nhiều transactions, **không** là một transaction atomic cho toàn bộ khối dữ liệu. Tùy command/driver, không được chạy một lệnh quản lý transaction theo batch trong một explicit transaction không tương thích. Kiểm tra version và cơ chế chạy phù hợp.

### 18.3. EXPLAIN và PROFILE

```cypher
EXPLAIN
MATCH (t:Task {tenantId: $tenantId, id: $taskId})
      -[:ASSIGNED_TO]->(p:Project)
RETURN p.id;
```

`EXPLAIN` cho kế hoạch dự kiến; `PROFILE` thực sự thực thi query để thu thống kê và **có thể gây ghi** nếu query chứa `CREATE`/`SET`/`DELETE`. Không dùng `PROFILE` lên mutation production chỉ để xem plan mà không có kiểm soát.

Các tín hiệu cần xem:

- `NodeIndexSeek` so với scan lớn khi tìm endpoint.
- `Expand`/relationship traversal và số rows trung gian.
- DB hits, memory, sort, số node/relationship touched.
- Transaction latency p50/p95/p99 từ Java, lock waits, retry count, deadlock/timeout.
- Resource của cluster, logs và báo cáo kết quả transaction.

Một transaction cập nhật đúng một Task nhưng duyệt toàn bộ relationship đến hàng triệu nodes trước khi xác định Task vẫn có thể rất chậm. Bắt đầu từ business key có index/constraint, giới hạn loại cạnh và phạm vi traversal.

## 19. Lỗi cần phân loại ở tầng Java

| Tình huống | Dấu hiệu | Hành động phù hợp |
| --- | --- | --- |
| Không tìm thấy endpoint | Query `MATCH` trả 0 record | Rollback, trả 404/validation theo hợp đồng |
| Version đã đổi | Version sau lock khác expected | Rollback, báo conflict/409 hoặc 412 |
| Unique constraint conflict | Lỗi schema khi tạo node/operation trùng | Đối soát business ID/payload, không cấp ID mới vô điều kiện |
| Hai writers tranh Task | Lock wait, timeout, deadlock hoặc conflict | Retry có giới hạn cho lỗi transient, giữ invariant |
| Syntax/type error | Cypher sai/parameter sai kiểu | Sửa code/schema, không retry vô hạn |
| Unauthorized | Thiếu quyền database hoặc sai tenant | Từ chối, không tăng quyền tự động |
| Transaction callback ném exception trước commit | Rollback theo driver | Không ghi “đã hoàn tất” |
| Commit timeout/connection drop | Outcome có thể chưa rõ | Đối soát bằng operation ID/result ledger |
| Session/driver unavailable | Không tới database | Circuit breaker/backoff, trả trạng thái phù hợp |
| Cross-store step lỗi sau Neo4j commit | Redis/MongoDB/Cassandra chưa cập nhật | Outbox/retry/idempotency/reconciliation |
| Query fan-out quá lớn | Nhiều rows/DB hits, p99 tăng | Giới hạn traversal, index, điều chỉnh model |
| Delete rộng | Nhiều edges bị xóa do `DETACH DELETE` | Kiểm soát phạm vi, audit và restore policy |

**Không có một catch `Exception` duy nhất trả `HTTP 500 + retry` cho mọi trường hợp.** Version conflict không phải outage; thiếu node không phải lỗi network; timeout lúc commit khác lỗi validation; query không trả record chưa chắc đã ném exception.

### 19.1. Transaction summary không thay kết quả nghiệp vụ

Các counters cho biết database đã tạo/xóa bao nhiêu nodes/relationships hoặc đặt bao nhiêu properties; chúng không chứng minh một nghiệp vụ có đúng một assignment nếu query pattern có thể tác động tới nhiều edges. Cần kiểm tra **hình dạng graph sau commit** theo invariant, đặc biệt trong test và reconciliation.

## 20. Kiểm thử giao dịch nhiều node/relationship

Không thể chỉ mock `TransactionContext`/`Session` rồi kết luận atomicity. Cần integration tests với Neo4j được cấu hình như môi trường dự kiến, có constraints và concurrent writers.

| Test case | Thao tác | Kết quả kỳ vọng |
| --- | --- | --- |
| Chuyển Task thành công | Task A → Project B, version đúng | Chỉ còn một `ASSIGNED_TO` tới B, version tăng một |
| Target project thiếu | Có Task nhưng không có Project B | Rollback: vẫn tới A, version giữ nguyên |
| Task thiếu | Chuyển một ID không tồn tại | Không tạo Task ngầm, không tạo cạnh |
| Sai tenant | Task tenant A, Project tenant B | Không nối xuyên tenant; transaction không commit |
| Stale version | expected=7 nhưng Task đã 8 | Không xóa cạnh hiện có; trả conflict |
| Hai writers đồng thời | Cùng expectedVersion=7, target B/C | Tối đa một request từ version 7 commit |
| Writer bypass protocol | Writer C tạo edge không lock Task | Test phát hiện khả năng phá cardinality |
| Failure sau xóa cạnh | Inject exception trước tạo cạnh mới | Rollback: cạnh cũ còn nguyên |
| Failure sau tăng version | Inject exception trước commit | Version không bị tăng vĩnh viễn |
| Multi-edge dữ liệu cũ | Task có hai cạnh assignment | Transaction sửa sạch hoặc phát hiện violation theo policy |
| Duplicate CREATE | Gọi tạo node/edge hai lần | Constraint/idempotency xử lý, không tạo duplicate bất hợp lệ |
| MERGE thiếu endpoint | MATCH 0 record | Không báo thành công giả |
| Managed transaction retry | Inject transient error | Callback không gọi payment/email hai lần |
| Timeout trong COMMIT | Mất ACK sau commit thật | UNKNOWN → đối soát theo operation ID |
| Duplicate operationId | Hai retries cùng ID/hash | Kết quả được replay, không mutate lại |
| OperationId khác payload | Reuse ID với target khác | Conflict, không ghi đè |
| Neo4j + Redis failure | Graph commit, Redis unreachable | Outbox pending, consumer cập nhật sau |
| Neo4j + MongoDB projection lag | Event đến trễ | Reconciliation, không coi graph là toàn hệ đã đồng bộ |
| Deadlock | Hai transactions khóa A/B ngược nhau | Một bên abort/retry; không để partial graph |
| Large graph | Task/Project là supernode | Lock wait, fan-out, p95/p99 vẫn dưới SLO |
| DETACH DELETE | Xóa node còn nhiều edges | Xóa đúng phạm vi, nodes lân cận còn nguyên |
| Read-after-write cluster | Session B đọc theo bookmark | Nhìn trạng thái theo causal contract mong muốn |

### 20.1. Test concurrency với barrier

```text
Given:
  Task task-104 version=7
  (task-104)-[:ASSIGNED_TO]->(project-A)

When:
  Writer 1 muốn chuyển sang project-B, expectedVersion=7
  Writer 2 muốn chuyển sang project-C, expectedVersion=7
  Hai writers bắt đầu tại cùng barrier

Then:
  chỉ một writer được xác nhận thành công
  final.version == 8
  COUNT { (task)-[:ASSIGNED_TO]->(:Project) } == 1
  project cuối là B hoặc C theo winner
  writer thua không thấy các thay đổi riêng đã commit
```

Chạy nhiều lần và ghi metric contention, không chỉ test A rồi B tuần tự. Sau đó thêm writer thứ ba không tuân giao thức để chứng minh vì sao **thống nhất protocol của mọi writers** là điều kiện bắt buộc.

### 20.2. Test rollback giữa hai câu lệnh

```text
BEGIN
  Task.version += 1
  DELETE old ASSIGNED_TO
  THROW exception
ROLLBACK

Verify:
  version vẫn là 7
  old edge vẫn tồn tại
  new edge không tồn tại
```

Để kiểm tra chính xác, dùng query đọc mới sau khi transaction đã đóng/rollback. Không chỉ nhìn object Java đã thay đổi trong memory.

### 20.3. Test unknown commit outcome

Dùng proxy lỗi/chaos trên staging để chặn phản hồi commit hoặc đóng kết nối ở thời điểm được kiểm soát. Mục tiêu không phải ép Neo4j “luôn commit”, mà chứng minh API **không báo chắc chắn chưa ghi** khi outcome chưa rõ và không chạy lại cùng operationId như business request mới.

## 21. Bài tập thực hành

**Bối cảnh:** Hệ quản lý dự án Java lưu Task, Project, Employee trong Neo4j. MongoDB lưu document công việc gốc, Redis cache assignment, Cassandra lưu activity log theo query pattern. Hãy nêu hệ nào là source of truth cho assignment trước khi chọn transaction boundary.

### Bài tập A — Thiết kế graph và invariant

Vẽ:

```text
Employee (tenantId, id)
Task (tenantId, id, status, version)
Project (tenantId, id)
Employee -[:OWNS]-> Task
Task -[:ASSIGNED_TO]-> Project
```

Yêu cầu: một Task có đúng một assignment, có thể có một owner theo domain. Xác định labels/types, business keys, constraints và quy tắc authorization. Giải thích **node uniqueness** chưa đủ để cấm hai edges `ASSIGNED_TO` tới hai Projects khác nhau.

### Bài tập B — Một transaction nhiều thay đổi

Viết Cypher/Java Driver chuyển Task từ A sang B:

1. Tìm Task theo tenant+ID và kiểm tra version.
2. Xác minh B tồn tại và cùng tenant.
3. Xóa cạnh assignment cũ.
4. Tạo cạnh mới, cập nhật version và timestamp.
5. Trả Task/version mới khi commit; rollback khi bất kỳ bước nào không thỏa.

Giải thích vì sao ba lần `session.run(...)` riêng biệt không phù hợp nếu mỗi lần là một auto-commit transaction.

### Bài tập C — Managed vs explicit transaction

Cài đặt cùng nghiệp vụ bằng:

- `session.executeWrite(tx -> ...)`.
- `try (Transaction tx = session.beginTransaction())` với `tx.commit()`.

So sánh vòng đời, rollback, transient retry và trách nhiệm quản lý resource. Inject exception sau khi xóa cạnh và chứng minh version/cạnh cũ còn nguyên.

### Bài tập D — Concurrency và stale write

Cho hai workers cùng muốn cập nhật một Task version 7. Viết test với barrier và policy lock/version. Phân tích trường hợp writer thứ ba dùng `MERGE (task)-[:ASSIGNED_TO]->(projectC)` mà không tuân protocol. Đề xuất biện pháp bảo vệ ở service, quyền database hoặc mô hình dữ liệu.

### Bài tập E — Operation ID, unknown commit và outbox

Giả lập Neo4j đã commit assignment và outbox event, nhưng Java mất phản hồi. Client retry cùng operation ID:

- Làm sao phân biệt request trước đã hoàn tất với writer khác?
- Vì sao chỉ nhìn `Task.version=8` là chưa đủ?
- Unique constraint trên `Operation(tenantId,id)` giúp gì và chưa giúp gì?
- Redis cache chưa cập nhật thì worker nào tiếp tục, có thể publish lại không?
- Cách consumer dùng eventId/version để không cập nhật cache về trạng thái cũ?

### Bài tập F — Hiệu năng transaction

Tạo 100 workers cập nhật các Tasks độc lập rồi lặp lại với 100 workers tranh **cùng một Task**. Đo transaction p50/p95/p99, lock wait, retry, conflict, deadlock và throughput. Dùng `EXPLAIN`/`PROFILE` có kiểm soát để xác định nơi bắt đầu query, expansion/fan-out và số rows. Giải thích vì sao thêm nodes vào cluster không chắc làm tăng throughput vô hạn trên một anchor bị tranh chấp.

**Tiêu chí chấm:** Bài làm phải có transaction boundary rõ; minh chứng rollback nhiều nodes/edges; xử lý thiếu endpoint và stale version; dùng Java Driver đúng; phân biệt database atomicity với multi-store eventual consistency; có test concurrency, commit timeout và idempotent replay.

## 22. Checklist trước khi đưa giao dịch Neo4j vào production

- [ ] Đã xác định invariant nghiệp vụ và **phạm vi một Neo4j database** cần commit cùng nhau.
- [ ] Các node/relationship/properties được cập nhật trong **một transaction** nếu phải all-or-nothing.
- [ ] Dùng `MATCH`/`MERGE`/`CREATE` đúng ý định; kiểm tra 0 result và duplicate pattern.
- [ ] Có uniqueness constraints theo business keys, không phụ thuộc `elementId` làm ID dài hạn.
- [ ] Cardinality của relationship có protocol bảo vệ, không suy từ node uniqueness.
- [ ] Tenant/authorization được xác minh ở mọi endpoint và action trong graph.
- [ ] Callback `executeWrite` ngắn, tham số ổn định và không chứa external side effect không idempotent.
- [ ] Đã chọn managed/explicit transaction và hiểu ai chịu trách nhiệm commit/rollback/retry.
- [ ] Có khóa/optimistic version/anchor update khi nhiều writers có thể cạnh tranh.
- [ ] Tất cả writers tuân thủ cùng giao thức; không cho phép đường ghi bypass invariant.
- [ ] Lỗi validation/không tìm thấy/stale version ném exception để rollback nếu đã có thay đổi.
- [ ] Không nuốt lỗi rồi return thành công khiến transaction commit nửa chừng.
- [ ] Khi mất ACK commit, phân loại UNKNOWN và đối soát theo operation ID/result ledger.
- [ ] Operation ID/fingerprint ổn định, constraints ngăn duplicate và logic replay kết quả gốc.
- [ ] Không tự coi Neo4j transaction là giao dịch phân tán với MongoDB, Redis, Cassandra và email/payment.
- [ ] Dùng outbox/CDC/saga/reconciliation khi cần phục hồi các projection hoặc side effects sau commit.
- [ ] Bookmarks/causal consistency dùng đúng khi đọc sau ghi qua nhiều sessions trong cluster.
- [ ] Mọi transaction có giới hạn thời gian, query shape chọn lọc, không duyệt graph lớn không kiểm soát.
- [ ] Có kế hoạch batch cho migration, không chia nhỏ giữa các bước cần atomicity.
- [ ] `DELETE`/`DETACH DELETE` có filter chặt, kiểm tra tác động tới edges và retention.
- [ ] Có test rollback, race, duplicate, stale version, transient retry, deadlock và unknown commit.
- [ ] Theo dõi transaction latency p95/p99, lock waits, conflicts, retries, DB hits, memory và errors.
- [ ] Có chính sách backup/restore và quyền tối thiểu; transaction không thay thế disaster recovery.

**Tiêu chí hoàn thành:** Khi một nghiệp vụ cần thay đổi **nhiều node hoặc relationship liên quan**, bạn phải giải thích được **(1)** những thay đổi nào nằm trong cùng transaction Neo4j, **(2)** vì sao một lỗi giữa chừng không được để lại trạng thái nửa vời, **(3)** khóa/constraint/version nào bảo vệ khi có writers cạnh tranh, **(4)** xử lý thế nào nếu commit đã xảy ra nhưng Java mất phản hồi, và **(5)** bằng cách nào MongoDB, Redis, Cassandra hoặc hệ thống ngoài tiếp tục đồng bộ sau commit mà không hứa distributed ACID. Trả lời được năm điểm này bằng code, kiểm thử và số liệu thực tế mới là sử dụng đúng giao dịch Neo4j trong ứng dụng Java NoSQL.

