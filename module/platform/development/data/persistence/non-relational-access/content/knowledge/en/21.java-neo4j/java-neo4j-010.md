# Kiểm thử thay đổi liên kết, xóa quan hệ và cập nhật đồng thời

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java cần truy cập bốn họ kho dữ liệu NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Với Neo4j, một hành động nghiệp vụ thường **không chỉ sửa thuộc tính node** mà còn tạo, thay thế hoặc xóa **relationship** giữa nhiều node. Các thay đổi ấy dễ gây lỗi nếu hai request cùng thao tác, driver retry transaction, hoặc response bị mất sau khi server đã commit.

Chương **Java và Neo4j** đặt bài toán thực hành: *Một Order có thể được gán cho Courier, đổi Courier hoặc hủy gán. Làm thế nào chứng minh sau khi nhiều request đồng thời chạy, mỗi Order vẫn có tối đa một liên kết phân công còn hiệu lực, không xóa nhầm Order/Courier và không báo thành công khi transaction chưa chắc chắn?*

Các mục tiêu:

1. Phân biệt **node tồn tại**, **relationship tồn tại** và **relationship thuộc đúng tenant/cặp endpoint**.
2. Biết khi nào dùng `CREATE`, `MERGE`, `MATCH ... DELETE` và vì sao `DETACH DELETE` có hậu quả khác.
3. Kiểm thử **atomicity, version conflict, lost update, duplicate relationship, lock contention và rollback** bằng Neo4j thật.
4. Viết code Java Neo4j Driver với `Driver`, `Session`, `executeRead`/`executeWrite`, tham số hóa Cypher và mapping kết quả.
5. Phân loại **không tìm thấy**, **không có liên kết**, **xung đột**, **lỗi hạ tầng** và **kết quả commit chưa xác định**.
6. Xác định giới hạn transaction Neo4j khi Order gốc, cache và read models còn tồn tại ở MongoDB, Redis, Cassandra.

Bài dùng Neo4j 5.x và Neo4j Java Driver 5.x làm mặt bằng ví dụ, Java 17 cho `record`/text blocks. Cấu hình, tên API và khả năng hỗ trợ ở Neo4j 6.x/driver khác cần đối chiếu phiên bản đang triển khai. Ví dụ `CREATE`, `MERGE`, `DELETE` và ràng buộc schema **chỉ chạy trong database lab cô lập**, tuyệt đối không thử xóa trên production.

## 1. Xác định invariant trước khi viết Cypher

Giả sử đồ thị:

~~~mermaid
flowchart LR
    C["Customer cust-1"] -->|PLACED| O1["Order O-101 / version=0"]
    O1 -->|ASSIGNED_TO| R1["Courier rider-1"]
    O2["Order O-102 / version=0"]
    R2["Courier rider-2"]
~~~

Một số hành động:

- `assign(O-102, rider-2)`: tạo quan hệ phân công nếu Order và Courier đã tồn tại.
- `reassign(O-101, rider-2)`: xóa liên kết cũ tới rider-1 và tạo liên kết mới tới rider-2 trong **cùng transaction**.
- `unassign(O-101)`: xóa cạnh `ASSIGNED_TO`, **giữ nguyên hai node**.
- `confirm(O-101)` đồng thời với `reassign`: nếu hai quyết định cùng phụ thuộc version, cần quản lý xung đột để không ghi đè.

Invariant có thể kiểm chứng:

| Mã | Quy tắc |
| --- | --- |
| **I1 – Identity** | Trong một tenant có tối đa một node Order theo `(tenantId, orderId)` và một Courier theo `(tenantId, courierId)` |
| **I2 – Cardinality** | Một Order có **0 hoặc 1** quan hệ `ASSIGNED_TO` còn hiệu lực |
| **I3 – Authorization** | Chỉ Order/Courier được phép trong cùng tenant mới có thể liên kết; caller không được ghi vào tenant khác |
| **I4 – Conditional change** | Khi request mang `expectedVersion`, chỉ state chưa bị thay đổi mới được commit; request khác nhận conflict |
| **I5 – Idempotency** | Cùng một `operationId` và payload không tạo thêm quyết định/link khi retry |
| **I6 – Deletion scope** | Hủy gán chỉ xóa cạnh được chỉ định, không xóa node Order/Courier hoặc relationship không liên quan |
| **I7 – Durable outcome** | Không coi timeout là chắc chắn rollback; phải có phương án kiểm tra quyết định đã commit |

**Không phải mọi invariant được Neo4j bảo vệ bằng một câu `MERGE`.** Cần thiết kế schema, transaction boundary, thứ tự lock, ID nghiệp vụ và kiểm thử concurrency.

### 1.1. Quan hệ vắng mặt có thể hoàn toàn hợp lệ

Order chưa được gán không phải Order bị mất:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, orderId: $orderId})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier)
RETURN o.orderId AS orderId,
       r IS NOT NULL AS assigned,
       c.courierId AS courierId;
~~~

Nếu O-102 tồn tại nhưng chưa gán, truy vấn trả **một hàng** với `assigned=false`, `courierId=null`. Nếu Order gốc không tồn tại, `MATCH` đầu trả **0 hàng**. Java không được gộp hai kết quả thành “không tìm thấy đơn”.

### 1.2. Relationship là thực thể có danh tính riêng

Hai cạnh cùng loại giữa cùng hai node là hai relationship khác nhau nếu được tạo bằng hai lệnh `CREATE`. Cạnh có thể có property như `assignmentId`, `operationId`, `assignedAt`, `status`. Việc xóa một cạnh không giống đặt property của Order về `null`, và cũng không tự xóa Courier.

Nếu lựa chọn chỉ giữ **một liên kết hiện hành**, mô hình có thể là:

~~~text
(o:Order)-[:ASSIGNED_TO {assignmentId, operationId, assignedAt}]->(c:Courier)
~~~

Lịch sử phân công cần tồn tại lâu có thể được lưu ở **event/AssignmentHistory nodes riêng** hoặc một kho audit có thẩm quyền, không cố giữ toàn bộ cạnh cũ như `ASSIGNED_TO` đang hiệu lực.

## 2. Chuẩn bị fixture và constraint trong database test

Trong Neo4j database riêng cho bài học:

~~~cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;

CREATE CONSTRAINT courier_identity IF NOT EXISTS
FOR (c:Courier)
REQUIRE (c.tenantId, c.courierId) IS UNIQUE;

CREATE CONSTRAINT assignment_decision_identity IF NOT EXISTS
FOR (d:AssignmentDecision)
REQUIRE (d.tenantId, d.operationId) IS UNIQUE;
~~~

Constraint uniqueness trên identity giúp ngăn tạo nhiều Order/Courier/Decision với **cặp khóa nghiệp vụ** giống nhau. Tuy nhiên **uniqueness không đồng nghĩa mọi node đều bắt buộc có hai property**; nếu cần property existence, tìm hiểu constraint phù hợp edition/version. Và unique property của relationship, nếu được hỗ trợ, **không tự biểu diễn constraint “mỗi Order có đúng một outgoing ASSIGNED_TO” theo endpoint**.

Fixture khởi đầu:

~~~cypher
CREATE
  (o1:Order {
    tenantId: 'shop-a', orderId: 'O-101',
    status: 'NEW', version: 0
  }),
  (o2:Order {
    tenantId: 'shop-a', orderId: 'O-102',
    status: 'NEW', version: 0
  }),
  (r1:Courier {
    tenantId: 'shop-a', courierId: 'rider-1'
  }),
  (r2:Courier {
    tenantId: 'shop-a', courierId: 'rider-2'
  }),
  (o1)-[:ASSIGNED_TO {
    assignmentId: 'assignment-initial',
    operationId: 'seed-op'
  }]->(r1);
~~~

Fixture cần seed **một lần cho test-run**, dùng database/test namespace riêng, dọn đúng các node có `testRunId` hoặc tạo database/container mới. Không chạy `MATCH (n) DETACH DELETE n` trong database chia sẻ của nhóm hay production.

### 2.1. Các trường hợp test cần có

| Đối tượng | Dữ liệu ban đầu | Ý định |
| --- | --- | --- |
| O-101 | Có một `ASSIGNED_TO -> rider-1` | Reassign, unassign, concurrent writes |
| O-102 | Không có `ASSIGNED_TO` | Assign, kiểm tra empty relationship |
| O-missing | Không có Order | Phân biệt NotFound |
| rider-2 | Courier tồn tại, cùng tenant | Gán hợp lệ |
| rider-missing | Không có Courier | Kiểm tra rollback khi endpoint không tồn tại |
| rider-cross-tenant | Courier tồn tại tenant khác | Kiểm tra authorization và tenant scope |
| O-duplicate-edge | Hai cạnh `ASSIGNED_TO` được tạo có chủ ý trong fixture lỗi | Kiểm tra data integrity và remediation |

Với các test khác nhau, nên dùng **database/container sạch** hoặc reset fixture theo ID riêng để tránh kết quả phụ thuộc test order.

## 3. Driver và ranh giới transaction trong Java

Neo4j Java Driver cung cấp `Driver` dùng lâu, `Session` cho đơn vị công việc và `TransactionContext` bên trong managed transaction:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

public final class Neo4jConnectionExample {
    public static void main(String[] args) {
        String uri = System.getenv("NEO4J_URI");
        String user = System.getenv("NEO4J_USER");
        String password = System.getenv("NEO4J_PASSWORD");
        if (uri == null || user == null || password == null) {
            throw new IllegalArgumentException("Neo4j config is required");
        }

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(user, password));
             Session session = driver.session(
                 SessionConfig.forDatabase("neo4j"))) {
            boolean available = session.executeRead(tx ->
                tx.run("RETURN 1 AS ok").single()
                  .get("ok").asInt() == 1);
            System.out.println("Available: " + available);
        }
    }
}
~~~

`Driver` nên được tạo một lần theo ứng dụng, chia sẻ theo contract thread-safety; `Session` **không** nên chia sẻ đồng thời giữa nhiều request. Trong production phải quản lý encryption/TLS, authentication, routing URI, pool, timeouts và session lifecycle theo topology. Ví dụ trên chỉ có tác dụng giới thiệu API.

### 3.1. `executeRead` và `executeWrite`

~~~java
try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    String status = session.executeRead(tx ->
        tx.run("""
            MATCH (o:Order {
              tenantId: $tenantId, orderId: $orderId
            })
            RETURN o.status AS status
            """, Map.of("tenantId", tenantId, "orderId", orderId))
          .single().get("status").asString());
}
~~~

Đoạn này giả định **Order tồn tại và `status` không null**. Với API thông thường, nên dùng `hasNext()` để phân biệt NotFound thay vì `single()` bắt exception làm control flow. `executeRead` là managed **read transaction**; `executeWrite` cho thao tác ghi. Driver có thể **chạy lại callback** khi gặp lỗi tạm thời được phân loại phù hợp, nên callback cần retry-safe và **không gửi email, thanh toán hoặc thay đổi trạng thái Java bên ngoài Neo4j** một cách không chống lặp.

### 3.2. Đặt mọi bước thay đổi liên kết trong cùng transaction

Không nên:

~~~java
// Hai transaction độc lập, có khoảng trống và partial outcome:
deleteOldAssignmentInNeo4j(orderId);
createNewAssignmentInNeo4j(orderId, courierId);
~~~

Nếu ứng dụng crash sau câu đầu, Order chưa được gán; nếu thread khác tạo link giữa hai câu, request sau có thể tạo hai link. **Cùng một managed write transaction** đảm bảo các thay đổi Neo4j thuộc transaction đó commit hoặc rollback cùng nhau theo ngữ nghĩa database, với điều kiện code thực sự chạy trong cùng `tx`.

Không nhầm với transaction **xuyên MongoDB/Redis/Cassandra/Neo4j**: Neo4j transaction không tự bao bọc những hệ khác.

## 4. Tạo liên kết: `CREATE`, `MERGE` và điều kiện endpoint

Muốn gán O-102 cho rider-2, cần tìm đúng **hai node** trước khi tạo cạnh:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
CREATE (o)-[r:ASSIGNED_TO {
  assignmentId: $assignmentId,
  operationId: $operationId,
  assignedAt: datetime()
}]->(c)
RETURN o.orderId AS orderId,
       c.courierId AS courierId;
~~~

Nếu Order hoặc Courier không tồn tại, một trong hai `MATCH` không sinh hàng và `CREATE` không chạy. **Không dùng `MERGE` lên cả mẫu node–relationship khi không muốn tự tạo Order/Courier**. Phần identity phải đến từ source/business validation, không tự suy ra từ tên parameter.

### 4.1. Vì sao `CREATE` đơn giản chưa đủ?

~~~text
Request A: MATCH O-102, MATCH rider-2 -> CREATE edge A
Request B: MATCH O-102, MATCH rider-2 -> CREATE edge B

Có thể có hai cạnh ASSIGNED_TO riêng biệt
giữa cùng Order và Courier.
~~~

`CREATE` luôn có ý định tạo entity mới. Nếu I2 yêu cầu mỗi Order tối đa một phân công, phải bảo vệ bằng **serialization/locking và kiểm tra state trong transaction**, chứ không dùng câu CREATE thiếu điều kiện rồi hy vọng server loại duplicate.

### 4.2. MERGE có ích cho retry, nhưng có giới hạn concurrency

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
MERGE (o)-[r:ASSIGNED_TO]->(c)
ON CREATE SET r.assignmentId = $assignmentId,
              r.assignedAt = datetime()
RETURN r.assignmentId AS assignmentId;
~~~

`MERGE` tìm mẫu phù hợp hoặc tạo nếu không có. Khi chạy **tuần tự**, lặp lại cùng pattern thường không tạo cạnh mới. Nhưng **không tự giả định MERGE trên relationship bảo đảm uniqueness theo endpoint dưới mọi cuộc đua** nếu không có constraint phù hợp và transaction/lock bảo vệ.

Nếu một Order đã có link tới rider-1, `MERGE` mới tới rider-2 vẫn có thể tạo **thêm** link, vì nó chỉ kiểm tra pattern tới rider-2, không kiểm tra I2 trên **toàn bộ tập outgoing ASSIGNED_TO**.

### 4.3. Đừng đưa dữ liệu thay đổi vào pattern MERGE nếu muốn idempotency

Không nên:

~~~cypher
MERGE (o)-[:ASSIGNED_TO {
  assignmentId: randomUUID(),
  assignedAt: datetime()
}]->(c);
~~~

Giá trị `randomUUID()` và `datetime()` thay đổi giữa các lần chạy, khiến pattern không còn giống nhau. Nếu cần `MERGE`, dùng **business identity ổn định** làm phần match, và chỉ gán thời gian/ID ở `ON CREATE SET`. Với workflow có thay đổi Courier và invariant một link, `MERGE` đơn lẻ vẫn chưa đủ.

## 5. Xóa relationship mà không xóa node

Muốn bỏ phân công O-101 cho rider-1:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})-[r:ASSIGNED_TO]->(c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
DELETE r;
~~~

`DELETE r` chỉ xóa relationship đang match. Order `o` và Courier `c` vẫn tồn tại. Nhưng một query chỉ có `MATCH ... DELETE r` sẽ **không trả thông tin rõ ràng** nếu không có relationship, và cũng không tự phân biệt Order không có với Courier không có.

### 5.1. Phân biệt node gốc vắng và edge vắng

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
WITH o, collect(r) AS edges
FOREACH (edge IN edges | DELETE edge)
RETURN o.orderId AS orderId,
       size(edges) AS deletedEdges;
~~~

Với Order tồn tại nhưng không có cạnh tới Courier được chỉ định, `collect(null)` tạo `[]`, `FOREACH` không xóa gì và câu query vẫn trả **một hàng `deletedEdges=0`**. Nếu Order không tồn tại, `MATCH` gốc tạo **0 hàng**. Nếu bị tạo nhầm hai cạnh trùng tới cùng Courier, lệnh có thể xóa cả hai và trả `deletedEdges=2`.

Đây là dạng **idempotent unlink theo state cuối** khi business contract là “sau lời gọi, không tồn tại link từ Order đến Courier này”. Tuy nhiên nếu contract là “chỉ người đang được phân công mới được hủy” hoặc cần điều kiện version, việc trả thành công ở `deletedEdges=0` có thể sai. Phải định nghĩa rõ zero-edge là **no-op**, **AlreadyUnassigned**, **Conflict** hay **IntegrityError**.

### 5.2. Java đọc kết quả xóa

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import java.util.OptionalLong;

OptionalLong unlinkCourier(
        Driver driver, String tenantId,
        String orderId, String courierId) {
    String query = """
        MATCH (o:Order {
          tenantId: $tenantId, orderId: $orderId
        })
        OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier {
          tenantId: $tenantId, courierId: $courierId
        })
        WITH o, collect(r) AS edges
        FOREACH (edge IN edges | DELETE edge)
        RETURN size(edges) AS deletedEdges
        """;

    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        return session.executeWrite(tx -> {
            var result = tx.run(query, Map.of(
                "tenantId", tenantId,
                "orderId", orderId,
                "courierId", courierId));
            if (!result.hasNext()) return OptionalLong.empty();
            long deleted = result.single()
                .get("deletedEdges").asLong();
            return OptionalLong.of(deleted);
        });
    }
}
~~~

Trong ví dụ, `OptionalLong.empty()` nghĩa là **không tìm được Order theo tenant + ID**, còn `OptionalLong.of(0)` nghĩa là **Order có nhưng không tìm thấy cạnh được chỉ định**. **Không** dùng `OptionalLong.of(0)` để biểu diễn lỗi Neo4j: exception phải được giữ lại và phân loại.

**Giới hạn quan trọng:** ví dụ minh họa semantics xóa idempotent, **không** bảo vệ version hoặc serialization với một thao tác gán cạnh đồng thời. Nếu I2/I4 cần đúng khi race giữa `unlink` và `assign`, cả hai đường phải dùng **cùng giao thức khóa/version** ở mục sau.

### 5.3. Counters từ summary và phạm vi của chúng

Neo4j Driver có `ResultSummary.counters()`; sau khi consume kết quả, có thể xem `relationshipsDeleted()`, `relationshipsCreated()`, `nodesDeleted()`, `propertiesSet()`.

~~~java
var summary = tx.run("""
    MATCH (o:Order {
      tenantId: $tenantId, orderId: $orderId
    })-[r:ASSIGNED_TO]->(:Courier)
    DELETE r
    """, Map.of("tenantId", tenantId, "orderId", orderId))
    .consume();

int removed = summary.counters().relationshipsDeleted();
~~~

Counters phản ánh thao tác database được thực thi trong query, **không tự chứng minh nghiệp vụ thành công**: `removed=0` có thể vì Order không tồn tại hoặc đã không có cạnh. Với nhiều statement trong một transaction, counters của một statement cũng không phải thống kê mọi statement khác. Nếu transaction sau đó rollback, không được coi counter đã thấy là tác động đã commit.

### 5.4. `DELETE` và `DETACH DELETE` rất khác

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
DETACH DELETE o;
~~~

`DETACH DELETE o` **xóa cả node Order và mọi relationship nối với node**. Nó **không tương đương** với bỏ phân công. Với API `DELETE /orders/{id}/assignment`, dùng `DELETE relationship`, không `DETACH DELETE Order`. Việc xóa Order gốc thường còn liên quan retention, audit, customer graph, đồng bộ projection và quyền truy cập riêng.

### 5.5. Không dùng internal ID làm identity API

Neo4j có `elementId(r)` để tham chiếu thực thể trong phạm vi semantics được hỗ trợ, nhưng **không coi nó là khóa nghiệp vụ bền vững vĩnh viễn** qua mọi migration/recreate. Dùng `assignmentId` riêng hoặc cặp `(tenantId, operationId)` cùng constraint/logic ownership thích hợp khi muốn thực hiện xóa có mục tiêu.

Nếu một Order có nhiều lịch sử phân công, chỉ `MATCH (o)-[r:ASSIGNED_TO]->() DELETE r` sẽ xóa tất cả relationship cùng loại. Điều đó chỉ đúng khi design định nghĩa tất cả `ASSIGNED_TO` là liên kết **hiện hành** cần thay thế. Audit/history phải lưu loại node/edge khác hoặc nguồn event riêng.

## 6. Cập nhật đồng thời: vì sao đọc rồi ghi dễ mất quyết định

Giả sử Order O-101 có `version=0` và đang gán rider-1:

~~~text
Request A                          Request B
GET current Courier = rider-1      GET current Courier = rider-1
muốn rider-2                       muốn rider-3
DELETE old; CREATE rider-2         DELETE old; CREATE rider-3

Kết quả có thể là:
  - Rider-2 hoặc Rider-3 bị ghi đè theo thứ tự khó đoán.
  - Hai cạnh ASSIGNED_TO tồn tại nếu các transaction không bảo vệ I2.
  - Một request thông báo thành công dù quyết định đã bị thay đổi.
~~~

Tách “đọc relation hiện tại” và “thay relation” thành hai transaction làm tăng khoảng race. Kể cả đặt hai thao tác trong một transaction, **nếu không có một điểm serialize rõ giữa những writers**, hai transaction có thể cùng đọc snapshot/điều kiện trước khi cạnh được tạo. Phải thiết kế giao thức concurrency, không dựa vào thứ tự HTTP response.

### 6.1. Optimistic concurrency bằng version nghiệp vụ

Mỗi request gửi `expectedVersion` của Order. Yêu cầu: **chỉ một request dùng version 0 có thể tạo version 1**; request còn lại nhận conflict và phải quyết định lại theo state mới.

Sơ đồ:

~~~text
Order O-101 / version=0
        |
        +--> Request A(expected=0, rider-2)
        |
        +--> Request B(expected=0, rider-3)

Neo4j transaction A/B serialize mutation trên cùng Order
        |
        +--> Một transaction thấy version mới = 1 -> commit
        |
        +--> Transaction còn lại thấy version khác 1
                   -> throw conflict -> rollback
~~~

Một `MATCH (o) WHERE o.version = $expected SET ...` đơn thuần có thể **không đủ làm bằng chứng CAS** nếu predicate đã được đánh giá trước khi writer khác cập nhật và query không có bảo đảm revalidation/lock phù hợp. Khi tính đúng đắn phụ thuộc race, cần hiểu **khi nào lock được lấy**, thực hiện kiểm tra sau điểm serialize và test với Neo4j version thực.

### 6.2. Neo4j write lock trên Order làm điểm serialize

Một kỹ thuật minh họa với Neo4j 5 là **tăng version của chính node Order ngay khi bắt đầu transaction**:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
SET o.version = o.version + 1
RETURN o.version AS newVersion;
~~~

Biểu thức `SET o.version = o.version + 1` là cập nhật phụ thuộc giá trị hiện hành của **cùng property**, cần cơ chế write lock của Neo4j để tránh lost update. Transaction giữ lock ghi phù hợp cho tới khi commit/rollback. Với hai writers cùng Order, các phép tăng version được tuần tự hóa theo khả năng locking của server; khi writer thứ hai quan sát version mới sau khi chờ, nó biết snapshot mong đợi đã cũ.

Đây là **bước lấy lock kèm thay đổi thật**, không phải câu `MATCH` giả làm lock. Nó chỉ phù hợp khi:

1. `version` tồn tại và là integer hợp lệ trên mọi Order được phép ghi.
2. **Mọi đường sửa assignment cần cùng invariant** cũng đi qua điểm serialize này hoặc tương đương.
3. So sánh version xảy ra **bên trong cùng transaction, sau khi write đã lấy lock**.
4. Nếu version sai, code **throw exception để rollback cả phép tăng**; không return bình thường khiến version bị tăng dù không có assignment nào thành công.
5. Các request khác sửa `status`/liên kết mà không theo giao thức vẫn có thể phá quy tắc, nên cần thống nhất ownership.

**Không** thay kỹ thuật này bằng `SET o.version = $expectedVersion + 1` không dựa trên trạng thái hiện hành rồi coi đó là atomic CAS. Mục tiêu là serialize writes bằng chính node được bảo vệ, sau đó xác minh điều kiện trước khi quyết định.

### 6.3. Vì sao rollback bắt buộc khi mismatch?

~~~text
Node version=5, client expectedVersion=3
SET o.version = o.version + 1 -> version=6 (giữ write lock)
6 != 3 + 1

Nếu callback return bình thường -> commit version=6 (SAI).
Nếu callback THROW -> rollback, version vẫn 5 (ĐÚNG).
~~~

Tương tự, nếu Courier đích không tồn tại, toàn bộ transaction cần rollback version bump và mọi cạnh đã thay đổi. Đây là lý do cần transaction thật, không chạy từng câu qua `session.run` auto-commit rời rạc.

## 7. Thay thế liên kết cũ và tạo liên kết mới như một quyết định

Sau khi đã có write lock trên Order và xác minh version, một câu Cypher có thể xóa mọi cạnh `ASSIGNED_TO` hiện hành rồi tạo một cạnh mới:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
OPTIONAL MATCH (o)-[old:ASSIGNED_TO]->()
WITH o, c, collect(old) AS oldEdges
FOREACH (edge IN oldEdges | DELETE edge)
CREATE (o)-[fresh:ASSIGNED_TO {
  assignmentId: $assignmentId,
  operationId: $operationId,
  assignedAt: datetime()
}]->(c)
RETURN o.orderId AS orderId,
       c.courierId AS courierId,
       o.version AS version,
       size(oldEdges) AS removedPreviousLinks;
~~~

`OPTIONAL MATCH` giữ Order khi chưa có cạnh; `collect(old)` tạo `[]` và `FOREACH` không xóa gì. Nếu Order có hai cạnh lỗi, câu query xóa cả hai trước khi tạo cạnh mới; **ghi nhận/cảnh báo việc phát hiện 2 cạnh** nếu đó là vi phạm dữ liệu cần audit.

**Chú ý:** `OPTIONAL MATCH (o)-[old:ASSIGNED_TO]->()` xóa **mọi** ASSIGNED_TO outgoing, kể cả cạnh trỏ vào node không phải Courier. Đây là một lựa chọn cleanup có chủ ý khi invariant quy định mọi outgoing ASSIGNED_TO của Order là phân công hiện hành; nếu muốn chỉ xóa một loại cạnh hợp lệ, thêm target label và điều kiện theo business schema, đồng thời có cách phát hiện cạnh bất thường.

### 7.1. Cùng transaction: không có trạng thái “xóa xong nhưng chưa tạo” được commit

~~~text
BEGIN transaction
  update/lock Order version
  verify expectedVersion
  MATCH Courier đích
  DELETE old relationship(s)
  CREATE new relationship
  verify exactly one created and requested target
COMMIT
~~~

Nếu query xóa đã chạy nhưng việc tạo mới lỗi hoặc exception được ném trước commit, toàn bộ các thay đổi trong **transaction Neo4j** phải rollback. Nếu client tự tạo hai auto-commit transactions riêng, ranh giới này không còn.

### 7.2. Không gửi email/payment trong callback

`executeWrite` managed transaction có thể retry callback khi có transient error. Nếu lambda vừa tạo edge vừa gửi thông báo qua HTTP tới bên ngoài, callback chạy lại có thể gửi nhiều lần; nếu transaction cuối rollback, thông báo đã gửi không tự bị thu hồi.

Nên commit quyết định Neo4j trước (hoặc ghi outbox phù hợp với nguồn có thẩm quyền), rồi phát event/side effect theo `operationId` với consumer idempotent. **Neo4j commit không tự commit cùng MongoDB/Redis/Cassandra**.

## 8. Java Driver: triển khai reassign có khóa version trong transaction

Ví dụ adapter sau dùng **một write transaction** gồm: tăng version để serialize writers, so sánh version sau khi có lock, kiểm tra Courier, xóa các liên kết cũ, tạo một liên kết mới và lưu `AssignmentDecision` có `operationId` trong **cùng transaction Neo4j**.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Record;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;
import java.util.UUID;

record AssignmentResult(
    String orderId,
    String courierId,
    long newVersion,
    int replacedLinks,
    String operationId
) {}

final class Neo4jAssignmentAdapter {
    private final Driver driver;
    private final String database;

    Neo4jAssignmentAdapter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    AssignmentResult reassign(
            String tenantId, String orderId, String courierId,
            long expectedVersion, String operationId) {

        if (expectedVersion < 0 || expectedVersion == Long.MAX_VALUE) {
            throw new IllegalArgumentException("Invalid version");
        }
        if (operationId == null || operationId.isBlank()) {
            throw new IllegalArgumentException("Operation ID required");
        }
        String assignmentId = UUID.randomUUID().toString();
        long wantedVersion = expectedVersion + 1L;

        Map<String, Object> args = Map.of(
            "tenantId", tenantId,
            "orderId", orderId,
            "courierId", courierId,
            "wantedVersion", wantedVersion,
            "assignmentId", assignmentId,
            "operationId", operationId
        );

        try (Session session =
                 driver.session(SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                Result locked = tx.run("""
                    MATCH (o:Order {
                      tenantId: $tenantId, orderId: $orderId
                    })
                    SET o.version = o.version + 1
                    RETURN o.version AS version
                    """, args);

                if (!locked.hasNext()) {
                    throw new IllegalArgumentException("ORDER_NOT_FOUND");
                }
                long afterLock = locked.single().get("version").asLong();
                if (afterLock != wantedVersion) {
                    // Transaction PHẢI rollback version bump.
                    throw new IllegalStateException("VERSION_CONFLICT");
                }

                Result changed = tx.run("""
                    MATCH (o:Order {
                      tenantId: $tenantId, orderId: $orderId
                    })
                    MATCH (c:Courier {
                      tenantId: $tenantId, courierId: $courierId
                    })
                    OPTIONAL MATCH (o)-[old:ASSIGNED_TO]->()
                    WITH o, c, collect(old) AS oldEdges
                    FOREACH (edge IN oldEdges | DELETE edge)
                    CREATE (o)-[:ASSIGNED_TO {
                      assignmentId: $assignmentId,
                      operationId: $operationId,
                      assignedAt: datetime()
                    }]->(c)
                    CREATE (d:AssignmentDecision {
                      tenantId: $tenantId,
                      operationId: $operationId,
                      orderId: $orderId,
                      courierId: $courierId,
                      assignmentId: $assignmentId,
                      version: o.version,
                      outcome: 'APPLIED'
                    })
                    RETURN o.orderId AS orderId,
                           c.courierId AS courierId,
                           o.version AS version,
                           size(oldEdges) AS oldCount
                    """, args);

                if (!changed.hasNext()) {
                    // Cả version increment và các thay đổi khác
                    // phải rollback khi Courier không tìm thấy.
                    throw new IllegalArgumentException("COURIER_NOT_FOUND");
                }
                Record row = changed.single();
                return new AssignmentResult(
                    row.get("orderId").asString(),
                    row.get("courierId").asString(),
                    row.get("version").asLong(),
                    row.get("oldCount").asInt(),
                    operationId
                );
            });
        }
    }
}
~~~

**Điều kiện để ví dụ có ý nghĩa:**

- Constraints ở mục 2 đã được tạo trước khi chạy, và `version` luôn là integer hợp lệ. Với version null, biểu thức cộng có thể tạo null/lỗi mapping; cần migration/validation, không mặc định null là 0.
- Tất cả writers thuộc cùng invariant gán Courier phải sử dụng **điểm serialize trên Order** và kiểm tra version; một writer chạy `CREATE` riêng bên ngoài giao thức vẫn có thể phá I2.
- Hai câu `tx.run` thực sự nằm trong **cùng một transaction**. Exception sau version increment hoặc khi Courier không tồn tại làm rollback toàn transaction.
- `assignmentId` được tạo **trước callback**: nếu callback bị retry vì transient error, nó không sinh ID mới mỗi lượt. `operationId` do caller cung cấp phải giữ ổn định qua retry của **cùng một ý định**.
- Mã này **chưa tự chuyển retry trùng operation ID thành success**. Nó lưu decision ledger để phép đối soát có dữ liệu, nhưng nếu transaction đầu đã commit và response mất, request gửi lại có thể nhận `VERSION_CONFLICT`. Caller phải **tra ledger** như mục 9.
- Khi hai writers tranh cùng Order, hệ có thể phát sinh deadlock/transient errors ở phần write; managed transaction retry theo policy phù hợp, nhưng không được retry vô hạn hoặc bỏ qua `VERSION_CONFLICT` nghiệp vụ.

### 8.1. Chứng minh vì sao hai request cùng expectedVersion không cùng thắng

Giả sử `version=0`:

~~~text
T1: SET version = version + 1 -> 1; giữ lock
T2: chờ lock Order

T1: thấy 1 == expected(0)+1
    DELETE old, CREATE new, CREATE decision, COMMIT
T2: có lock, SET version = version + 1 -> 2
    thấy 2 != expected(0)+1
    THROW -> ROLLBACK T2

Kết quả: Order.version=1, đúng 1 ASSIGNED_TO của T1.
~~~

Nếu T1 rollback trước commit, T2 có thể là người thắng; điều cần khẳng định là **không có hai transaction cùng thành công với cùng expectedVersion** trong failure model được kiểm thử, không phải request nào luôn thắng.

### 8.2. Vì sao không catch conflict bên trong callback rồi return?

Sai:

~~~java
return session.executeWrite(tx -> {
    long value = tx.run(lockAndIncrementCypher, params)
        .single().get("version").asLong();
    if (value != expectedVersion + 1L) {
        return "CONFLICT";  // SAI: callback return -> có thể COMMIT bump.
    }
    return "APPLIED";
});
~~~

Khi đã ghi version, trả bình thường có thể khiến transaction commit thay đổi version dù không được gán Courier. **Throw exception** để rollback, hoặc thiết kế một câu lệnh có điều kiện atomic không thực hiện mutation khi mismatch và có bằng chứng đúng theo lock protocol.

### 8.3. Không đồng nghĩa Serializable cho mọi tài nguyên

Việc serialize trên Order bảo vệ những writers **cùng lấy lock Order**. Nó không tự bảo vệ invariant khác như “Courier chỉ được nhận tối đa 10 Order” nếu nhiều Order khác nhau cùng assign tới một Courier. Khi cần kiểm tra quota trên Courier, phải bảo vệ **cùng một counter/lock của Courier**, xác định thứ tự lấy nhiều locks tránh deadlock hoặc thay mô hình quyết định.

## 9. Idempotency ledger: phân biệt request trùng với version conflict

Trong ví dụ mục 8, mỗi lần gán thành công có node:

~~~text
(AssignmentDecision {
  tenantId: 'shop-a',
  operationId: 'op-123',
  orderId: 'O-101',
  courierId: 'rider-2',
  assignmentId: '...',
  version: 1,
  outcome: 'APPLIED'
})
~~~

Một unique constraint trên `(tenantId, operationId)` giúp không lưu hai decision trùng khóa. Nhưng **một ID duy nhất chưa đủ**: phải xác minh ID cũ gắn với **cùng order, courier, loại thao tác và các trường quan trọng khác**. Nếu dùng cùng ID cho payload khác, trả conflict/reject.

### 9.1. Đọc quyết định theo operation ID

~~~cypher
MATCH (d:AssignmentDecision {
  tenantId: $tenantId, operationId: $operationId
})
RETURN d.orderId AS orderId,
       d.courierId AS courierId,
       d.assignmentId AS assignmentId,
       d.version AS version,
       d.outcome AS outcome;
~~~

Một service có thể thực hiện:

1. **Pre-check** decision theo operation ID ở đầu request. Nếu có, kiểm tra payload và trả **quyết định đã được lưu**, không tạo cạnh mới.
2. Nếu chưa có, chạy transaction gán và tạo decision **cùng commit**.
3. Nếu transaction trả `VERSION_CONFLICT` hoặc duplicate unique constraint, **đọc lại decision ID**: nếu có và payload khớp, đó có thể là retry sau commit hoặc race cùng ID; trả quyết định cũ. Nếu không có, giữ conflict nghiệp vụ.
4. Nếu response commit bị mất/connection không rõ, trả trạng thái **Indeterminate** (hoặc pending + đường tra cứu) thay vì khẳng định đã rollback. Tra cứu phải có read freshness/causal consistency phù hợp với topology.

### 9.2. Cần chống TOCTOU và duplicate operation khác Order

Pre-check ở đầu không phải một lock. Hai request cùng op ID có thể đều đọc “chưa có”, sau đó cùng muốn tạo decision. Unique constraint + transaction phải được dùng để bảo vệ tính duy nhất; request bị từ chối sau race nên **đọc lại quyết định** để xem nó là duplicate hợp lệ hay operation ID bị sử dụng sai.

Nếu op ID dùng chung cho cả tenant nhưng hai Order khác nhau, unique constraint sẽ khiến một transaction thất bại; phần thay đổi của transaction thất bại phải rollback. Không catch lỗi constraint rồi tự trả success mà không so sánh payload.

### 9.3. Decision cũ không đồng nghĩa assignment hiện tại vẫn như cũ

Giả sử:

~~~text
op-A: assign O-101 -> rider-2, version 1, APPLIED
op-B: assign O-101 -> rider-3, version 2, APPLIED
Retry op-A:
  ledger op-A vẫn ghi APPLIED v1,
  nhưng link hiện tại là rider-3.
~~~

“Lệnh op-A đã từng thành công” là **lịch sử quyết định**, không phải “Courier hiện tại là rider-2”. Đừng dùng kết quả dedupe cũ để ghi lại link rider-2. Nếu API cần trả current state, đọc **cả decision và Order state hiện tại**, ghi rõ version để client hiểu.

### 9.4. Không hứa exactly-once xuyên mọi failure domain

Neo4j transaction + unique decision ledger giúp giữ **idempotency trong một graph có trạng thái được phục hồi**, nhưng vẫn phải đặt câu hỏi durability/replica/backup, driver commit ambiguity, cluster routing và những side effects ngoài Neo4j. Ledger không tự bền nếu toàn bộ database/backup bị mất, và không rollback thao tác gửi thông báo/charge payment ở hệ khác.

Với nghiệp vụ nghiêm ngặt, định nghĩa RPO/RTO và kiểm thử mất phản hồi sau commit; xem nguồn nào là authority của quyết định. **At-least-once delivery + idempotent processing** có thể là chiến lược phục hồi, không phải chứng minh exactly-once vật lý toàn hệ.

## 10. Thiết kế integration test với Neo4j server thật

Mock Java `Driver`/`TransactionContext` có thể kiểm tra adapter chọn đúng Cypher và ánh xạ trạng thái, nhưng **không thể chứng minh** Neo4j thực thi `MERGE`, `DELETE`, khóa trên node và rollback như mong muốn. Cần kiểm thử với server Neo4j tương thích, ví dụ một Neo4j container riêng cho test hoặc database staging cô lập.

Một fixture test chất lượng nên có:

- Neo4j version/edition và driver version được **pin** theo môi trường cần hỗ trợ, không dùng image “latest” vô định.
- Database chỉ dùng cho test, unique constraints đã được áp dụng và xác nhận.
- Mỗi test có `tenantId`/`orderId`/`operationId` riêng, không phụ thuộc thứ tự chạy test.
- Bản ghi seed được tạo và dọn trong đúng phạm vi test, không dùng `DETACH DELETE` toàn database chia sẻ.
- Assertions kiểm tra **node, relationship, thuộc tính version và decision ledger**, không chỉ response từ API.
- Có timeout cho các futures/threads để phát hiện deadlock hoặc test treo; giữ stack trace khi failure.
- Test dữ liệu lỗi như hai cạnh `ASSIGNED_TO` được tạo cố ý, Order thiếu version, cross-tenant relationship và conflict.

### 10.1. Phân tầng kiểm thử

| Tầng | Kiểm tra gì? | Giới hạn |
| --- | --- | --- |
| **Unit test** domain service | Validation, quyền truy cập, state machine, lựa chọn error response | Không chứng minh Cypher locking/transaction |
| **Integration test** Neo4j đơn node | Cypher syntax, constraints, link creation/deletion, rollback, optimistic concurrency | Không mô phỏng mọi cluster failover |
| **Concurrent integration test** | Hai hay nhiều writers tranh cùng Order, version/edge count sau cùng | Cần race orchestration và xác minh hậu điều kiện |
| **Fault injection test** | Mất ACK, client restart, transaction rollback, deadlock, transient errors | Phải tái tạo sự cố đúng thời điểm mới có ý nghĩa |
| **Cluster/topology test** | Leader switch, routing/bookmarks, retry và kết quả bền | Một container đơn không thể thay thế |
| **Load test** | p95/p99, lock wait, hot Order, query plan và connection pool | Không tự chứng minh correctness nếu thiếu invariants |

Mọi test trong bài đều là **mẫu triển khai**, không phải một test suite đã chạy. Worker viết nội dung Markdown ở STEP 4; kiểm thử học thuật và chạy trên môi trường thực thuộc quy trình kiểm định tiếp theo.

### 10.2. Các điều kiện cần assert sau từng operation

Một lời gọi `reassign` thành công phải đi kèm:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier)
RETURN o.orderId AS orderId,
       o.version AS version,
       count(r) AS assignmentCount,
       collect(c.courierId) AS courierIds;
~~~

Ví dụ sau lần đầu thay liên kết thành rider-2:

~~~text
orderId         O-101
version         1
assignmentCount 1
courierIds      ["rider-2"]
~~~

Nếu chỉ assert REST trả `200 OK`, test không phát hiện hai cạnh ASSIGNED_TO còn tồn tại hoặc version bị tăng hai lần. Nếu chỉ assert `count(r)=1`, vẫn có thể gán nhầm Courier. Nếu chỉ assert version, vẫn có thể giữ cả liên kết cũ và mới.

### 10.3. Test no-op deletion và node survival

Các assertions cần thiết khi xóa phân công:

~~~text
Before: Order O-101 -> rider-1
DELETE relationship đúng cặp endpoint
After:
  Order O-101 vẫn tồn tại
  Courier rider-1 vẫn tồn tại
  ASSIGNED_TO từ Order tới rider-1 = 0
  Các relationship PLACED/HISTORY khác không bị đụng tới
~~~

Lặp lại lệnh xóa trên cùng edge đã mất:

~~~text
deletedEdges = 0
Order vẫn tồn tại
Không ném lỗi chỉ vì không còn relationship
~~~

Đây là **state-idempotent delete** nếu API định nghĩa no-op. Nếu yêu cầu “chỉ xóa khi expectedVersion còn hợp lệ”, test phải dùng đường delete có khóa/version, không dựa vào mẫu `unlinkCourier` đơn giản ở mục 5.

## 11. JUnit: hai request cùng thay Order, chỉ một được commit

Ví dụ kiểm thử một cuộc đua có điều khiển bằng `CountDownLatch`. Giả định fixture đã tạo **Order O-race-1 version=0**, hai Courier khác nhau và instance `Neo4jAssignmentAdapter` kết nối đến database test. Mỗi worker dùng **Session riêng** bên trong adapter.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.concurrent.TimeUnit;

class AssignmentConcurrencyTest {
    private Neo4jAssignmentAdapter adapter; // Khởi tạo ở test fixture.

    @Test
    void onlyOneWriterWithSameExpectedVersionCanCommit()
            throws Exception {
        String tenant = "shop-a";
        String orderId = "O-race-1";
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        try {
            Future<Boolean> a = pool.submit(() -> {
                start.await();
                try {
                    adapter.reassign(
                        tenant, orderId, "rider-1", 0L,
                        "op-" + UUID.randomUUID());
                    return true;
                } catch (IllegalStateException conflict) {
                    if ("VERSION_CONFLICT".equals(conflict.getMessage())) {
                        return false;
                    }
                    throw conflict;
                }
            });

            Future<Boolean> b = pool.submit(() -> {
                start.await();
                try {
                    adapter.reassign(
                        tenant, orderId, "rider-2", 0L,
                        "op-" + UUID.randomUUID());
                    return true;
                } catch (IllegalStateException conflict) {
                    if ("VERSION_CONFLICT".equals(conflict.getMessage())) {
                        return false;
                    }
                    throw conflict;
                }
            });

            start.countDown();
            int winners = (a.get(10, TimeUnit.SECONDS) ? 1 : 0)
                        + (b.get(10, TimeUnit.SECONDS) ? 1 : 0);
            assertEquals(1, winners);
        } finally {
            pool.shutdownNow();
        }

        // Còn phải đọc Neo4j thật để assert:
        // Order.version == 1
        // exactly one outgoing ASSIGNED_TO
        // target là rider-1 hoặc rider-2 (người thắng)
        // exactly one AssignmentDecision của race này.
    }
}
~~~

Phần setup `Neo4jAssignmentAdapter`/`Driver`/fixture phải được test harness cung cấp trước khi chạy. Không giả định JUnit tự inject các field nếu chưa cấu hình. Test dùng `CountDownLatch` giúp cả hai task bắt đầu gần nhau, **không đảm bảo 100% chúng cùng vào critical section**; để thử các interleavings cụ thể, cần instrumentation/barrier tại điểm đã xác định hoặc chạy stress nhiều lần với seed mới.

### 11.1. Tránh kết luận chỉ từ số futures thành công

Cần một bước verify độc lập, chẳng hạn:

~~~java
record GraphState(long version, long links, String courierId) {}

GraphState loadGraphState(
        org.neo4j.driver.Driver driver,
        String tenantId, String orderId) {
    try (var session = driver.session(
            org.neo4j.driver.SessionConfig.forDatabase("neo4j"))) {
        return session.executeRead(tx -> {
            var result = tx.run("""
                MATCH (o:Order {
                  tenantId: $tenantId, orderId: $orderId
                })
                OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c)
                RETURN o.version AS version,
                       count(r) AS links,
                       collect(c.courierId) AS courierIds
                """, java.util.Map.of(
                    "tenantId", tenantId, "orderId", orderId));
            var row = result.single();
            long count = row.get("links").asLong();
            var ids = row.get("courierIds")
                .asList(value -> value.asString());
            if (count == 1 && ids.size() != 1) {
                throw new IllegalStateException(
                    "Assignment target has no Courier business ID");
            }
            return new GraphState(
                row.get("version").asLong(),
                count,
                count == 1 ? ids.get(0) : null);
        });
    }
}
~~~

Assertion sau cuộc đua:

~~~java
GraphState state = loadGraphState(driver, "shop-a", "O-race-1");
assertEquals(1L, state.version());
assertEquals(1L, state.links());
assertTrue(
    "rider-1".equals(state.courierId()) ||
    "rider-2".equals(state.courierId()));
~~~

Khi chạy test có nhiều lần/futures, phải seed `orderId` riêng và dùng đúng Driver của database fixture. Test không được để lại một Order có version 1 cho lần chạy tiếp theo rồi vẫn kỳ vọng expectedVersion 0 thắng.

### 11.2. Test không được chữa lỗi bằng retry không giới hạn

Nếu hai writers cùng version 0, một `VERSION_CONFLICT` là **kết quả hợp lệ và dự kiến** của optimistic concurrency. Không mặc định retry request thua với version 1 vì nghiệp vụ có thể không muốn thay quyết định người vừa thắng.

Chỉ retry khi service đã **đọc lại state và kiểm tra business rule** còn cho phép. Nếu một đối thủ đã gán Order cho rider-1, request rider-2 có thể cần hiển thị conflict cho điều phối viên thay vì âm thầm thay thế.

## 12. Kiểm thử race giữa xóa liên kết và gán lại

Một cuộc đua khác thường bị bỏ sót:

~~~text
Order ban đầu: ASSIGNED_TO -> rider-1, version=4

Request A: unassign expectedVersion=4
Request B: reassign rider-2 expectedVersion=4
~~~

Nếu `unassign` dùng query `MATCH ... DELETE r` độc lập còn `reassign` dùng khóa Order, có thể xảy ra:

- A xóa liên kết mà B vừa tạo, tùy thời điểm query MATCH và DELETE.
- A xóa cạnh cũ nhưng vẫn trả success khi B tạo cạnh mới ngay sau.
- Version phản ánh B nhưng A đã sửa graph mà không tăng version.
- Bỏ gán không được ghi vào decision ledger, caller retry có thể tiếp tục xóa nhầm liên kết mới.

**Không thể bảo vệ I4 bằng cách chỉ khóa một trong hai đường ghi.** Cần cho cả `unassign` và `reassign` đi qua cùng giao thức lock/version trên Order.

### 12.1. Flow unassign có điều kiện

~~~text
BEGIN Neo4j write transaction
  MATCH Order theo tenant và ID
  SET Order.version = Order.version + 1  // serialize writers
  ASSERT newVersion == expectedVersion + 1
  MATCH Order
  OPTIONAL MATCH Order-[r:ASSIGNED_TO]->()
  DELETE toàn bộ r thuộc quyết định hủy trong cùng transaction
  CREATE AssignmentDecision(
      operationId, action="UNASSIGN", version, orderId)
COMMIT
~~~

Nếu một request khác đã thay liên kết, version mismatch => **throw và rollback**, không xóa cạnh mà request kia vừa tạo. Nếu không có cạnh hiện hành, chọn một trong hai hợp đồng:

- **No-op:** trả AlreadyUnassigned, rollback version bump và không tạo decision mới cho mutation.
- **Quyết định hủy trạng thái:** vẫn commit version tăng và decision UNASSIGN vì ngay cả “không có cạnh” là một command được ghi nhận.

Hai lựa chọn có semantics khác nhau. Nếu `UNASSIGN` là một quyết định audit quan trọng, cách thứ hai có thể hợp lý; nếu API chỉ muốn đảm bảo state không có cạnh, cách đầu giảm số version changes. Phải viết test cho lựa chọn đã chốt.

### 12.2. Test cho hai thao tác cùng expectedVersion

1. Seed Order version 4 có một liên kết tới rider-1.
2. Dùng latch khởi động đồng thời `unassign(version=4)` và `reassign(rider-2, version=4)`.
3. Assert **chỉ một** mutation được commit theo giao thức CAS.
4. Nếu unassign thắng: version 5, link count 0.
5. Nếu reassign thắng: version 5, link count 1 tới rider-2.
6. Request thua: `VERSION_CONFLICT`; không để lại decision, edge hoặc version bump riêng.

Nếu cả hai response báo thành công và state cuối chỉ chứa một edge, **test vẫn không đạt**: yêu cầu là chỉ một writer với expectedVersion 4 được chấp nhận, không chỉ nhìn vào count.

### 12.3. Không dùng thứ tự response để quyết định ai thắng

Request A có thể được Neo4j commit trước nhưng response tới Java muộn hơn Request B do network scheduling. Phải dựa trên **committed version/decision ID** và transaction outcome, không chỉ timestamp ở log application hoặc thứ tự HTTP response.

### 12.4. Đừng dùng một transaction cho đọc rồi xóa nhưng quên kiểm tra concurrency

~~~java
// Không đủ cho yêu cầu "chỉ xóa nếu Courier vẫn là rider-1":
String previous = readCourier(orderId);
unlinkCourier(orderId, previous);
~~~

Đây là hai giao dịch và một khoảng time-of-check-to-time-of-use (TOCTOU). Kể cả một `executeWrite` bao cả hai query, nếu không có điểm serialize và điều kiện ở nơi ghi, vẫn cần xem mức isolation và các interleavings. Hãy dùng **version/lock protocol thống nhất** hoặc một thao tác có điều kiện được thiết kế/test đủ mạnh.

## 13. Kiểm thử rollback khi một bước sau DELETE thất bại

Transaction Neo4j giúp đảm bảo một nhóm thay đổi **trong Neo4j** không bị commit dở. Cần test rõ ràng, không chỉ đọc tài liệu rồi giả định.

### 13.1. Rollback vì Courier không tồn tại

Trong adapter mục 8:

~~~text
Order O-101: version=0, ASSIGNED_TO -> rider-1
reassign(O-101, courierId="missing-rider", expectedVersion=0)

1. Câu lock/version tăng lên 1 bên trong transaction.
2. MATCH Courier missing không có row.
3. Adapter ném "COURIER_NOT_FOUND".
4. Transaction rollback.

Sau đó:
  Order.version vẫn 0.
  Cạnh cũ -> rider-1 vẫn tồn tại.
  Không có AssignmentDecision của operation này.
~~~

Một test cần đọc Neo4j **sau khi callback kết thúc bằng exception** và assert tất cả hậu điều kiện trên. Nếu chỉ kiểm tra exception, test có thể bỏ sót code đang chạy hai transaction độc lập và để lại version bump.

### 13.2. Rollback sau khi đã xóa/cấp liên kết mới

Trong môi trường test, cố ý ném exception sau khi các thay đổi đã được gửi trong cùng transaction:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

void simulateRollback(Driver driver, String tenant, String orderId) {
    try (Session session =
             driver.session(SessionConfig.forDatabase("neo4j"))) {
        session.executeWrite(tx -> {
            tx.run("""
                MATCH (o:Order {
                  tenantId: $tenant, orderId: $orderId
                })-[r:ASSIGNED_TO]->()
                DELETE r
                """, java.util.Map.of(
                    "tenant", tenant, "orderId", orderId)
            ).consume();

            // Intentional fault: callback chưa được phép commit.
            throw new IllegalStateException("TEST_ROLLBACK");
        });
    }
}
~~~

Sau exception, quan hệ trước đó phải **vẫn hiện diện**. `Result.consume()` xác nhận server đã chạy câu lệnh trong transaction, không đồng nghĩa transaction đã commit. Nên có thêm test **tạo cạnh mới rồi ném exception**, xác minh không có cạnh đó sau rollback.

### 13.3. Lỗi Cypher và constraint cũng cần test

Các lỗi:

- Vi phạm unique constraint của `AssignmentDecision` do hai lệnh cùng operation ID.
- Sai kiểu property `version` hoặc `courierId`.
- Vi phạm quyền truy cập tới database/label/relationship.
- Schema constraint thay đổi giữa các phiên bản triển khai.

Nếu lỗi xảy ra trước commit, transaction cần được rollback theo driver/server semantics. Nhưng **network timeout sau khi commit đã xảy ra** không giống lỗi Cypher chắc chắn rollback: lúc ấy phải tra decision theo `operationId`.

### 13.4. Test path không tìm thấy Order

Nếu `MATCH Order` không tạo hàng, câu lock không chạy, adapter báo `ORDER_NOT_FOUND` và **không có mutation**. Không cần `OPTIONAL MATCH` tạo một node rỗng chỉ để tránh exception. Không biến `order not found` thành một Order tự tạo bằng `MERGE` nếu use case là cập nhật Order gốc đã tồn tại.

## 14. Ràng buộc tính duy nhất và phát hiện duplicate edges

Graph có thể có hai relationship cùng loại giữa một cặp node. Ví dụ fixture lỗi:

~~~cypher
MATCH (o:Order {
  tenantId: 'shop-a', orderId: 'O-101'
})
MATCH (c:Courier {
  tenantId: 'shop-a', courierId: 'rider-1'
})
CREATE (o)-[:ASSIGNED_TO {assignmentId: 'dup-A'}]->(c),
       (o)-[:ASSIGNED_TO {assignmentId: 'dup-B'}]->(c);
~~~

Sau đó:

~~~cypher
MATCH (o:Order {tenantId: $tenantId})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->()
WITH o, count(r) AS assignedCount
WHERE assignedCount > 1
RETURN o.orderId AS violatedOrder,
       assignedCount
ORDER BY assignedCount DESC;
~~~

Một Order có `assignedCount > 1` vi phạm I2. Để kiểm tra tất cả graph mà không ảnh hưởng production, chạy dưới quyền đọc và phạm vi tenant/test thích hợp; với graph lớn, cần kiểm soát tài nguyên truy vấn và kế hoạch quét.

### 14.1. MERGE không bảo vệ tối đa một cạnh tới bất kỳ Courier

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
MERGE (o)-[:ASSIGNED_TO]->(c);
~~~

Nếu đã có `ASSIGNED_TO -> rider-1` mà request truyền rider-2, MERGE sẽ cố đảm bảo cạnh **đến rider-2** có mặt, không loại cạnh rider-1. Ngay cả khi không tạo trùng cùng cặp, invariant “mỗi Order có tối đa một link” vẫn có thể bị phá.

### 14.2. Constraint nào giúp được, constraint nào không?

| Constraint/kiểm tra | Giúp gì | Không tự giải quyết |
| --- | --- | --- |
| Unique `Order(tenantId,orderId)` | Không có hai Order có cùng identity tuple | Không giới hạn số outgoing relationships |
| Unique `Courier(tenantId,courierId)` | Không có hai Courier trùng identity | Không ngăn một Order gán hai Couriers |
| Unique `AssignmentDecision(tenantId,operationId)` | Một decision node theo operation ID | Không chứng minh payload giống nhau hoặc retry bên ngoài DB |
| Uniqueness của relationship property (nếu edition/version hỗ trợ) | Bảo vệ một property identity của edge | Không tự khóa toàn bộ outbound edges theo endpoint Order |
| Version/lock protocol trên Order | Serialize các writers tuân thủ protocol | Writer ngoài protocol, lỗi failover liên kho |
| Integration concurrency test | Phát hiện race và kiểm tra hậu điều kiện trên topology thử | Không phải chứng minh tuyệt đối cho mọi fault chưa test |

Nếu muốn đúng **một link đang hiệu lực**, phải duy trì I2 trong mọi đường ghi: assign, reassign, unassign, bulk migration, admin console, event consumer. Chỉ làm đúng trong một REST handler không đủ.

### 14.3. Duplicate có thể là dữ liệu lịch sử, không phải chỉ do race

Nếu hệ cần lưu từng lần Courier nhận Order, nên dùng `(:AssignmentEvent)` hoặc `ASSIGNED_HISTORY` khác loại, và định nghĩa mỗi event có `operationId`/time. Không ghi mọi lần lịch sử thành `ASSIGNED_TO` rồi khi đọc lại cứ `LIMIT 1`. `LIMIT 1` không xác định **ai là phân công hiện hành** nếu không có quy tắc thời gian/version và không chữa vi phạm dữ liệu.

## 15. Tenant safety và giới hạn của việc xóa theo scope

Khi link được tạo, cả hai endpoint phải được kiểm tra thuộc tenant đã được cấp quyền:

~~~cypher
MATCH (o:Order {
  tenantId: $authorizedTenantId, orderId: $orderId
})
MATCH (c:Courier {
  tenantId: $authorizedTenantId, courierId: $courierId
})
CREATE (o)-[:ASSIGNED_TO]->(c);
~~~

`$authorizedTenantId` phải đến từ **ngữ cảnh xác thực đã kiểm tra**, không chỉ client gửi ID tenant tùy ý. Việc bind parameters chống injection cho **giá trị**, không thay thế authorization.

### 15.1. Link sai tenant có thể có sẵn trong dữ liệu cũ

Một fixture bất thường:

~~~text
Order O-101 tenant=shop-a
    --ASSIGNED_TO-->
Courier rider-x tenant=shop-b
~~~

Nếu API chỉ filter Order theo `shop-a` rồi traversal mọi `ASSIGNED_TO`, client có thể nhìn thấy Courier tenant khác. Ở read path:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[:ASSIGNED_TO]->(c:Courier)
WHERE c.tenantId = o.tenantId
RETURN o.orderId AS orderId,
       c.courierId AS courierId;
~~~

`WHERE` gắn với `OPTIONAL MATCH` giúp giữ Order gốc và **không trả target ngoài tenant**. Nhưng nó có thể khiến một link sai tenant bị **ẩn đi** trong API; cần query integrity riêng để phát hiện và khắc phục thay vì cho rằng mọi link đều hợp lệ.

### 15.2. Xóa đúng edge, không xóa mọi relationship của Courier

Sai:

~~~cypher
MATCH (c:Courier {courierId: $courierId})-[r]-()
DELETE r;
~~~

Lệnh trên có thể xóa **mọi loại relationship** đi/đến Courier đó, không chỉ phân công của một Order được phép. Thay bằng pattern có **Order gốc theo tenant + ID**, loại cạnh và hướng chính xác:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})-[r:ASSIGNED_TO]->(c:Courier {
  tenantId: $tenantId, courierId: $courierId
})
DELETE r;
~~~

Nếu business có một quan hệ khác `(Courier)-[:COVERS]->(Area)` hoặc `(Customer)-[:PLACED]->(Order)`, chúng phải còn nguyên. Đây là assertion quan trọng trong integration test.

### 15.3. Không trả 404 sai do lỗi connectivity

Nếu query hoàn tất và không tìm thấy Order trong tenant được phép, API có thể trả NotFound theo contract. Nếu query bị timeout, Neo4j không sẵn sàng, hoặc driver mapping lỗi, **không biến thành NotFound** chỉ vì adapter muốn tránh exception. Với những hệ có Neo4j làm projection của MongoDB, một link thiếu có thể còn là **độ trễ đồng bộ**, không phải nghiệp vụ đã hủy gán.

## 16. Retry, timeout, deadlock và kết quả commit chưa xác định

Neo4j Java Driver hỗ trợ managed transaction callbacks. Với `session.executeWrite(tx -> ...)`, driver có thể **thử lại callback** khi gặp lỗi tạm thời thích hợp theo policy. Điều này hữu ích trước lỗi routing/cluster, nhưng cần hiểu rằng **callback là đơn vị có thể chạy lại**.

### 16.1. Ba nhóm kết quả cần phân biệt

| Nhóm | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **Business conflict** | `expectedVersion` cũ, Courier không đủ điều kiện | Không retry vô điều kiện; đọc lại state và áp dụng rule |
| **Lỗi chắc chắn trước commit/rollback** | Validate Java thất bại, Cypher lỗi được trả trong transaction, code chủ động throw | Phân loại và kiểm tra không có mutation ngoài ý muốn |
| **Infrastructure/commit ambiguity** | Mất kết nối, timeout, leader chuyển đổi sau khi gửi commit | Chưa thể khẳng định transaction đã commit hay chưa; đối soát bằng `operationId`/decision ledger |

Khi driver phát sinh exception, không suy từ việc client **không nhận được ACK** rằng Neo4j đã rollback. Đặc biệt, một transaction được server commit rồi response mất là một tình huống hợp lệ của hệ phân tán.

### 16.2. Side effects bên ngoài transaction không được chạy trong callback

Không nên:

~~~java
session.executeWrite(tx -> {
    tx.run(createAssignmentCypher, params).consume();
    emailSender.sendAssignmentEmail(orderId); // SAI
    return true;
});
~~~

Nếu transaction callback bị chạy lại, email có thể được gửi **nhiều lần**. Nếu transaction cuối rollback, email đã gửi không tự bị thu hồi. Để thông báo sau quyết định:

1. Ghi **decision/event** cùng transaction nguồn có thẩm quyền khi mô hình hỗ trợ.
2. Publisher/consumer lấy event có stable `operationId`.
3. Consumer gửi notification có idempotency/unique delivery key.
4. Ghi trạng thái phát và đối soát lỗi thay vì gửi trong transaction callback.

Không phải mọi email provider đều hỗ trợ exactly-once; có thể phải chấp nhận at-least-once và thiết kế UX chống trùng theo hợp đồng.

### 16.3. Khi nhận timeout sau `executeWrite`

Một quy trình:

~~~text
Java gửi operationId=op-123
        |
        v
Neo4j xử lý trong managed transaction
        |
        +--> ACK thành công -> trả APPLIED(version)
        |
        +--> Conflict -> đọc lại quyết định, phân loại
        |
        +--> Network timeout / Unknown outcome
                |
                v
            LOOKUP AssignmentDecision(op-123)
                |
                +--> Có + payload khớp -> APPLIED trước đó
                +--> Có + payload khác -> OPERATION_ID_REUSED
                +--> Chưa thấy -> INDETERMINATE nếu chưa đủ
                                 bằng chứng transaction không commit
~~~

Một lần lookup “không thấy ledger” ngay sau mạng lỗi **chưa chắc đủ để kết luận thất bại**, nếu đọc trên replica trễ hoặc cụm đang chuyển leader. Cần dùng đường đọc có **causal/read freshness phù hợp** hoặc đợi/đối soát theo deadline được thiết kế. Không đổi operation ID rồi gửi lại tác động khi chưa biết outcome.

### 16.4. Deadlock và lock contention

Nếu transaction thay nhiều Orders/Couriers, hai writers lấy locks theo thứ tự khác nhau có thể gặp deadlock hoặc wait kéo dài:

~~~text
T1: lock Order A -> chờ Order B
T2: lock Order B -> chờ Order A
~~~

Neo4j có cơ chế phát hiện và chấm dứt một transaction trong các tình huống lock conflict/deadlock nhất định. Driver có thể nhận transient error, nhưng ứng dụng vẫn cần giới hạn retry, timeout và metrics. Khi nhiều node cần thay cùng lúc, áp dụng **thứ tự lấy locks nhất quán theo business key**, giảm thời gian transaction, tránh I/O bên ngoài bên trong transaction.

`executeWrite` không bảo đảm mỗi callback chỉ chạy **một lần**. Nếu transaction có logic tăng counter bên ngoài DB hoặc mutable Java state, phải xem lại tính an toàn khi callback được retry.

### 16.5. Không trộn read timeout với NotFound

~~~java
// Anti-pattern:
try {
    return findAssignment(orderId);
} catch (Exception ignored) {
    return Optional.empty();
}
~~~

Timeout nghĩa là **không có kết quả đọc được xác nhận**, không phải Order/edge không tồn tại. Tầng API có thể trả lỗi hạ tầng hoặc fallback sang nguồn có thẩm quyền phù hợp, nhưng không tạo 404 giả.

## 17. Causal consistency, bookmarks và đọc state sau ghi

Trong Neo4j cluster, ứng dụng có thể ghi qua một node và đọc qua node khác. Nếu cần **read-your-writes** qua nhiều sessions/transactions, phải hiểu driver routing, bookmarks và mô hình causal consistency thay vì chỉ gọi `executeRead` ở một session hoàn toàn độc lập rồi giả định mọi follower đã thấy commit.

### 17.1. Một tình huống sau commit

~~~text
Session A: executeWrite -> commit Order version=8
Session B: executeRead qua node khác
           có thể cần chờ/đảm bảo đọc sau bookmark phù hợp
           để quan sát version=8 theo hợp đồng causal
~~~

Driver hỗ trợ **bookmarks** để truyền thông tin vị trí commit giữa những sessions khi cần causal chain. Cơ chế bookmark manager, session config và routing khác nhau theo Java Driver version; hãy xem manual hiện hành và thử với topology cụ thể. Không áp dụng bookmark như một công tắc tự khiến MongoDB, Redis hoặc Cassandra thấy transaction Neo4j.

### 17.2. Test đọc sau ghi không chỉ kiểm tra bằng PING

Một kiểm thử theo dõi:

1. Gửi reassign, nhận `AssignmentResult(version=8)`.
2. Ghi nhận bookmark/causal context theo contract ứng dụng.
3. Mở session đọc mới với causal context phù hợp; đọc Order theo business key.
4. Assert version 8, đúng target Courier và đúng một `ASSIGNED_TO`.
5. Lặp lại khi có routing/follower lag và load, không chỉ trên single-node lab.

Nếu Neo4j chỉ là **projection từ MongoDB**, còn cần xem sự kiện MongoDB đã tới graph chưa. Causal reading trong Neo4j **không** thay thế outbox delivery/consumer progress ở hệ khác.

### 17.3. Session và Result lifecycle

Trong driver, `Result` có thể dùng lazy fetching. Không làm:

~~~java
org.neo4j.driver.Result result;
try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    result = session.run(readCypher, params);
}
return result.list(); // SAI: session đã đóng khi consume Result.
~~~

Đúng hơn là **consume/map trong callback hoặc khi Session còn sống**:

~~~java
try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    return session.executeRead(tx ->
        tx.run(readCypher, params).list(record ->
            record.get("orderId").asString()));
}
~~~

`list` phù hợp tập kết quả **đã giới hạn nhỏ**. Với hàng triệu edges, cần phân trang/cursor có giới hạn và lifecycle rõ; đừng materialize toàn bộ vào JVM rồi cắt trang.

## 18. Đo hiệu năng: query plan, hot node và chi phí thay liên kết

Một Order có nhiều writers concurrent sẽ trở thành **điểm tranh lock** nếu mọi quyết định đều tăng `o.version` trên cùng node. Đây là hệ quả có chủ đích của việc serialize theo invariant, nhưng ảnh hưởng latency/throughput.

### 18.1. PROFILE trên truy vấn đọc trước

~~~cypher
PROFILE
MATCH (o:Order {
  tenantId: $tenantId, orderId: $orderId
})
OPTIONAL MATCH (o)-[r:ASSIGNED_TO]->(c:Courier)
RETURN o.version AS version,
       count(r) AS currentAssignments,
       collect(c.courierId) AS couriers;
~~~

Quan sát operators như `NodeIndexSeek` (nếu có index/constraint phù hợp), `Expand`/`OptionalExpand`, `Rows`, `DB Hits`, memory/sort. Không nên quét toàn đồ thị cho một request biết chính xác `tenantId` và `orderId`. Một compound uniqueness constraint có thể hỗ trợ lookup root, nhưng **không** làm chi phí mở rộng hàng triệu edge tự biến mất.

**Chú ý:** `PROFILE` **thực thi câu query**. Chỉ dùng an toàn với read query trong ví dụ; không chạy `PROFILE DELETE ...` hoặc `PROFILE CREATE ...` trên production rồi nghĩ đó chỉ là mô phỏng. `EXPLAIN` xem kế hoạch mà không thực thi mutation, nhưng không có runtime rows thực.

### 18.2. Hot Order và số lần lock chờ

Mỗi request reassign trên cùng Order có thể cạnh tranh write lock. Cần đo:

| Metric gợi ý | Dấu hiệu |
| --- | --- |
| p50/p95/p99 latency của `reassign` | Tăng do lock wait, network hoặc query plan |
| `version_conflicts_total` | Nhiều request cùng expectedVersion cũ |
| `transaction_retries_total` / transient errors | Contention, deadlock, topology changes |
| `indeterminate_writes_total` | Cần tăng khả năng đối soát commit |
| `assignment_decision_lookup_total` | Tỷ lệ retry/idempotency hits |
| `duplicate_edges_found_total` | Writer ngoài protocol hoặc migration hỏng |
| DB hits, allocated memory, page cache | Query plan và traversal cost |
| Driver pool in-use / acquisition latency | Request queue tăng vì pool cạn |
| Lock wait/deadlock indicators phía server | Hot node hoặc thứ tự lấy lock không thống nhất |
| Outbox/projection lag | Quan hệ Neo4j cập nhật chậm sau nguồn gốc |

Đây là tên metric **minh họa của application**, không nhất thiết là tên exporter chính thức. Tránh label theo `orderId`/`operationId` vì cardinality vô hạn và nguy cơ lộ dữ liệu; dùng operation type, tenant tier hoặc aggregated buckets phù hợp.

### 18.3. Không tối ưu concurrency bằng cách bỏ khóa

Nếu nhiều request tranh Order, bỏ version bump có thể giảm latency nhưng đổi lại **mất I2/I4**. Hướng cải thiện:

- Giảm số lần reassign vô ích, kiểm tra dữ liệu ở service trước khi vào transaction.
- Gom các updates theo **business order key** trong queue có dedupe nếu SLO chấp nhận.
- Chỉ lock đúng Order thay vì nhiều unrelated nodes, giữ transaction ngắn.
- Giảm các phép expand unnecessary; dùng exact relationship types và index anchor.
- Với điều kiện cần giữ quota ở Courier, xác định mô hình khóa/quyết định theo một điểm có thẩm quyền thay vì tự thêm những khóa bất đối xứng.
- Đo trước/sau thay đổi và **luôn chạy lại concurrency tests** để không đổi correctness lấy throughput.

### 18.4. Dữ liệu graph lớn cần kiểm tra relation count

Một Order bình thường có 0–1 `ASSIGNED_TO`; nếu một Order có 100.000 edges cùng loại thì việc `collect(old)` rồi `FOREACH DELETE` tiêu tốn tài nguyên khác xa kỳ vọng. Số lượng bất thường cần được phát hiện bằng integrity metrics, không để API âm thầm xử lý vô hạn. Có thể giới hạn/chặn mutation và mở quy trình remediation riêng khi số edges vượt một ngưỡng hợp lý.

## 19. Ma trận kiểm thử toàn diện: kết quả phải quan sát được

Khi đánh giá một implementation thay đổi liên kết, mỗi test cần có: **fixture đầu vào, operation và outcome, trạng thái graph cuối cùng, phạm vi sự cố đã mô phỏng**. Không chỉ assert exception hoặc HTTP status.

| # | Ca kiểm thử | Kỳ vọng quan trọng |
| ---: | --- | --- |
| 1 | Assign Order chưa có link | Tạo một `ASSIGNED_TO` tới Courier hợp lệ, version tăng đúng một |
| 2 | Assign Order/Courier thiếu | Không tạo node mới, rollback version/decision, NotFound có phân loại |
| 3 | Reassign từ rider-1 sang rider-2 | Còn đúng một cạnh tới rider-2, cạnh cũ mất, hai node vẫn tồn tại |
| 4 | Unassign đã gán | Xóa đúng relationship, không xóa Order/Courier và các cạnh khác |
| 5 | Unassign lần thứ hai | No-op hoặc outcome rõ theo contract, không báo lỗi hạ tầng |
| 6 | Hai writers cùng expectedVersion | Chỉ một commit; loser conflict; version/cạnh/ledger khớp |
| 7 | Unassign và reassign cạnh tranh | Chỉ một outcome được chấp nhận theo CAS, không bị lost update |
| 8 | Different Orders cùng assign một Courier | Nếu business cho phép thì cả hai thành công; nếu Courier quota thì phải có giao thức quota riêng |
| 9 | Hai cạnh trùng tới cùng Courier | Integrity query phát hiện; không che bằng `LIMIT 1` |
| 10 | Hai cạnh tới hai Couriers | Reassign dọn đúng scope theo policy, flag remediation/vi phạm I2 |
| 11 | Cross-tenant Courier | Không tạo/trả link ngoài tenant; không làm lộ thông tin |
| 12 | Thiếu property `version` | Phát hiện data-integrity, không tự commit mutation lỗi |
| 13 | Duplicate operation ID + payload giống | Trả quyết định đã có sau đối soát, không tạo link mới |
| 14 | Duplicate operation ID + payload khác | Từ chối operation ID reuse; graph cũ giữ nguyên |
| 15 | Exception sau DELETE trong cùng transaction | Rollback, phục hồi liên kết cũ và version |
| 16 | Constraint violation sau CREATE edge | Rollback cả edge/version; không tồn tại decision lỗi |
| 17 | Timeout trước khi request được gửi | Có thể retry khi biết chưa có side effect; vẫn dùng operation ID ổn định |
| 18 | ACK bị chặn **sau commit** | Không kết luận rollback; tra ledger, không làm lại side effect |
| 19 | Driver managed transaction retry | Callback không gửi email/charge payment hoặc sửa Java state không chống lặp |
| 20 | Neo4j leader failover trong transaction | Phân loại transient/ambiguous, đối soát và kiểm tra RPO/RTO theo cluster |
| 21 | Query read sau write qua sessions | Bookmarks/causal policy phù hợp, không đọc stale state trái hợp đồng |
| 22 | Xóa relationship cùng các edge khác | `PLACED`/`COVERS`/history và node vẫn nguyên |
| 23 | 100 clients cùng reassign một Order | Không có 100 winners cùng version, không duplicate edge, latency trong ngân sách |
| 24 | Graph projection trễ so với MongoDB nguồn | Không nhầm missing edge với missing Order gốc |

### 19.1. Kiểm thử các interleavings thay vì chỉ chạy nhanh

Một stress test mở 100 threads làm tăng khả năng gặp race nhưng **không chứng minh tất cả interleavings**. Với fault-sensitive use case, cần đưa các điểm chặn chủ động trong test harness hoặc điều phối transaction để tạo các thứ tự xác định:

~~~text
Scenario A:
  T1 lock Order
  T2 cố lock Order -> chờ
  T1 COMMIT
  T2 đọc version mới -> conflict + rollback

Scenario B:
  T1 lock Order
  T2 cố lock Order -> chờ
  T1 ROLLBACK
  T2 nhận lock, đọc version cũ -> có thể commit

Scenario C:
  T1 xóa old edge trong transaction
  T1 throw trước CREATE/COMMIT
  Query ngoài transaction sau rollback vẫn thấy old edge
~~~

Để quan sát trạng thái **chưa commit**, không dùng một read session khác rồi tưởng nó bắt buộc thấy những thay đổi đang diễn ra; semantics transaction và isolation cần được tôn trọng. Test phải đưa read **sau khi transaction kết thúc** để kiểm tra trạng thái commit/rollback.

### 19.2. Kịch bản mất phản hồi phải đúng thời điểm

Nếu chỉ kill JVM **trước khi lệnh được gửi**, bạn chưa kiểm tra trường hợp ambiguous commit. Muốn kiểm thử:

~~~text
T0: Java gửi executeWrite(op-123)
T1: Neo4j thực thi transaction và COMMIT
T2: chặn/mất response trên đường về Java
T3: Java timeout, không có AssignmentResult
T4: Java mở đường đọc theo operationId=op-123
T5: ledger cho biết APPLIED hoặc chưa thể kết luận
~~~

Nếu test chỉ thấy exception và tự động gửi một operation ID **mới**, test có thể tạo thêm quyết định và không chứng minh idempotency. Cần giữ ID ban đầu, đọc ledger trên nguồn/thời điểm thích hợp và ghi lại interleavings.

### 19.3. Mục tiêu test phải bao gồm âm tính và dương tính

Chỉ test “khi đủ dữ liệu thì liên kết được tạo” không phát hiện:

- Order/Courier không tồn tại hoặc thuộc tenant khác.
- Edge đã có và request được gửi lại.
- Có nhiều edges do dữ liệu cũ hỏng.
- Callback ném exception giữa DELETE và CREATE.
- Timeout sau commit hoặc leader failover.
- Request same version nhưng cạnh tranh với nhau.

Một bộ kiểm thử hữu ích phải có cả các trường hợp trên và **không sửa dữ liệu ngoài phạm vi fixture**.

## 20. Bài tập tình huống: xây AssignmentService và chứng minh invariant

Giả sử ứng dụng Java cung cấp API:

~~~text
POST   /orders/{orderId}/assignment
PATCH  /orders/{orderId}/assignment
DELETE /orders/{orderId}/assignment
GET    /orders/{orderId}/assignment

Headers:
  Idempotency-Key: <stable operation ID>
  If-Match: <expected version>

Body (POST/PATCH):
  { "courierId": "rider-2" }
~~~

Neo4j là nơi lưu **graph assignment và lịch sử quyết định assignment**, còn MongoDB giữ Order nghiệp vụ gốc, Redis giữ cache OrderView và Cassandra giữ read model lịch sử. Cần viết và kiểm thử các yêu cầu:

1. **Thiết kế constraints** cho Order, Courier và AssignmentDecision theo tenant/key. Nêu constraint nào bảo vệ identity, constraint nào **không** bảo vệ số outgoing edges.
2. **Tạo fixture**: O-101 gán rider-1, O-102 chưa gán, hai Couriers cùng tenant, một Courier tenant khác, một Order thiếu version để thử dữ liệu lỗi.
3. **Viết read query** dùng `MATCH` root + `OPTIONAL MATCH` edge, trả NodeNotFound riêng với Unassigned. Không biến timeout thành NotFound.
4. **Viết assign/reassign** trong một `session.executeWrite`, khóa version trên Order, kiểm tra expected version, thay edge và ghi decision trong cùng commit.
5. **Viết unassign** dùng cùng giao thức khóa/version. Chọn rõ semantics no-op hoặc decision UNASSIGN và viết test khớp lựa chọn.
6. **Kiểm tra không xóa node:** sau DELETE relationship, đọc lại Order, Courier và các cạnh `PLACED`/`COVERS` khác; chúng phải nguyên vẹn.
7. **Tạo race có điều khiển** giữa hai reassign cùng version, dùng `CountDownLatch` và kiểm tra chính xác một winner, version tăng một lần, đúng một cạnh.
8. **Tạo race unassign–reassign** cùng version; kiểm tra state cuối theo người thắng và loser không tạo decision.
9. **Inject exception** sau khi xóa cạnh cũ nhưng trước commit; chứng minh rollback bằng cách đọc graph sau lỗi.
10. **Tạo duplicate edges** cố ý trong fixture, chạy integrity query, quyết định dọn sửa hoặc reject; không dùng `LIMIT 1` che lỗi.
11. **Thử operation ID lặp** cùng payload sau khi đã đổi version và sau một lần phân công khác. Trả decision trước đó mà không sửa state hiện tại.
12. **Thử operation ID trùng nhưng payload khác** để xác nhận unique constraint và validation từ chối.
13. **Mô phỏng mất ACK sau commit**, kiểm tra decision ledger và trả outcome Indeterminate khi chưa có đủ bằng chứng.
14. **Thử tenant scope** ở cả node Order và Courier, kiểm tra read query không rò thông tin tenant khác.
15. **So sánh performance** `MERGE` đơn lẻ với guarded transaction trên một Order nhiều writers; không đánh đổi correctness lấy throughput.
16. **PROFILE read query**, đo index seek, relationship expansion, rows và DB hits; xác định hot Order.
17. **Thiết kế reconciliation** giữa MongoDB Order source và graph Neo4j khi consumer event đến trễ hoặc redeliver.
18. **Viết báo cáo kiểm thử** ghi Neo4j/Driver versions, số clients, datasets, interleavings, số winners/conflicts, retries, p95/p99 và các failure scenarios chưa kiểm chứng.

Tiêu chí đạt không phải chỉ “API trả 200 và nhìn thấy Courier mới”. Phải chứng minh **I1–I7**, gồm tính duy nhất, phạm vi tenant, bảo toàn node khi xóa edge, rollback, version conflict, idempotency và đường xử lý unknown commit.

### 20.1. Checklist code review trước khi merge

- Mọi mutation đều dùng **business identity có tenant scope** chứ không nhận raw node/relationship ID của client.
- Cả assign, reassign, unassign cùng tôn trọng **version/lock protocol**.
- Cạnh cũ và cạnh mới được thay trong **một transaction Neo4j**; không dùng hai auto-commit calls.
- Không dùng `DETACH DELETE` để hủy phân công.
- `MERGE` có pattern ổn định và không được hiểu sai là constraint cho mọi outgoing links.
- Không nuốt database exception thành No-op/NotFound.
- `executeWrite` callback không có side effect ngoài DB; mọi operation ID giữ ổn định qua retry.
- Ledger có unique constraint, kiểm tra payload và cách xử lý ambiguous commit.
- Integration tests assert **tất cả nodes/edges/version/ledger** sau cùng, không chỉ response.
- Cách thử failover/commit ambiguity đã được mô tả và không tuyên bố đạt SLA khi chưa có số đo.

## 21. Nguyên tắc ghi nhớ và tài liệu tham khảo

**Liên kết trong Neo4j là dữ liệu có lifecycle riêng.** `CREATE` tạo relationship, `MERGE` tìm hoặc tạo pattern theo điều kiện match, `DELETE r` xóa edge, còn `DETACH DELETE node` xóa node và tất cả các edge gắn vào nó. Không dùng thao tác xóa node để “bỏ liên kết”, không dùng `MERGE` đơn lẻ để tự tuyên bố “mỗi Order chỉ có một Courier”.

Khi có nhiều writers, **truy vấn đọc trạng thái rồi ghi không phải một thao tác nguyên tử**. Phải có ranh giới transaction và một điểm serialize/conditional write bảo vệ invariant, ví dụ khóa ghi lên Order bằng phiên bản rồi kiểm tra expectedVersion **sau lock**. Khi conflict hoặc endpoint không tồn tại, ném exception để rollback cả version bump và các thay đổi đã thực hiện trong transaction.

Trong Java Neo4j Driver, dùng `Driver` cho vòng đời ứng dụng, `Session` cho từng đơn vị công việc, `executeRead`/`executeWrite` cho managed transactions và **consume Result trước khi đóng Session**. Managed callbacks có thể được retry; không gửi notification/payment trong callback. Lưu decision theo `operationId` cùng transaction, vì một commit có thể thành công nhưng response không tới được Java.

Khi viết test, **xác minh graph cuối cùng**: số Order/Courier không đổi khi xóa edge, có đúng 0/1 ASSIGNED_TO theo hợp đồng, version và ledger khớp, request thua không để lại mutation. Bài kiểm thử đồng thời và fault injection là bằng chứng vận hành tốt hơn việc chỉ đọc mã Cypher rồi cho rằng không có race.

Tài liệu tham khảo chính thức, cần kiểm tra theo phiên bản Neo4j và Java Driver đang dùng:

- [Neo4j Java Driver Manual — Transactions](https://neo4j.com/docs/java-manual/current/transactions/).
- [Neo4j Java Driver Manual — Run Cypher queries](https://neo4j.com/docs/java-manual/current/query-simple/).
- [Neo4j Java Driver Manual — Result records and types](https://neo4j.com/docs/java-manual/current/data-types/).
- [Neo4j Java Driver Manual — Query results and summaries](https://neo4j.com/docs/java-manual/current/result-summary/).
- [Neo4j Java Driver Manual — Coordinate parallel transactions and bookmarks](https://neo4j.com/docs/java-manual/current/bookmarks/).
- [Neo4j Cypher Manual — CREATE](https://neo4j.com/docs/cypher-manual/current/clauses/create/).
- [Neo4j Cypher Manual — MERGE](https://neo4j.com/docs/cypher-manual/current/clauses/merge/).
- [Neo4j Cypher Manual — DELETE](https://neo4j.com/docs/cypher-manual/current/clauses/delete/).
- [Neo4j Cypher Manual — OPTIONAL MATCH](https://neo4j.com/docs/cypher-manual/current/clauses/optional-match/).
- [Neo4j Cypher Manual — Constraints](https://neo4j.com/docs/cypher-manual/current/schema/constraints/).
- [Neo4j Cypher Manual — Concurrent data access](https://neo4j.com/docs/operations-manual/current/database-internals/concurrent-data-access/).
- [Neo4j Cypher Manual — Query tuning](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/query-tuning/).

**Kết luận:** Muốn thay đổi liên kết an toàn, phải thiết kế **quan hệ nào được phép tồn tại, thao tác nào được phép xóa, ai có quyền quyết định, hai writer cùng chạy sẽ bị serialize thế nào và Java phải làm gì nếu commit chưa rõ**. Một bài test chỉ chạy trên dữ liệu đầy đủ chưa đủ; cần tạo xung đột, lỗi giữa transaction và timeout sau commit để xác định đúng giới hạn bảo đảm của ứng dụng.
