# Tham số hóa giá trị và kiểm soát các phần truy vấn động

Một API Java nhận tên khách hàng rồi truy vấn Neo4j. Với tên **O'Reilly**, cách nối chuỗi trực tiếp vào Cypher có thể làm hỏng cú pháp vì dấu nháy đơn. Nguy hiểm hơn, nếu service đưa nguyên văn nội dung người dùng nhập vào **cấu trúc truy vấn**, nó có thể làm thay đổi câu Cypher dự định thực hiện. Cùng lúc đó, sản phẩm còn muốn người dùng chọn **thứ tự sắp xếp**, **loại quan hệ** và **nhãn node**. Không phải phần nào của Cypher cũng được xử lý như một giá trị thông thường.

Bài học giải quyết hai câu hỏi liên quan nhưng khác nhau:

1. **Tham số hóa giá trị:** làm sao truyền ID, tên, số, thời gian, danh sách và map từ Java sang Neo4j mà không tự ghép cú pháp query?
2. **Kiểm soát phần truy vấn động:** khi cần chọn label, relationship type, property key, thứ tự sort hoặc một nhánh truy vấn, làm sao bảo đảm người dùng chỉ chọn trong phạm vi hệ thống cho phép?

Bài thuộc chương **Neo4j căn bản** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Trong lộ trình ứng dụng Java làm việc với NoSQL dạng document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j, bài tập trung vào **Cypher và Neo4j Java Driver**. Nội dung liên hệ với thiết kế truy vấn/đọc-ghi, index, consistency, transaction, mở rộng, kiểm soát quyền và xử lý lỗi.

Sau bài học, bạn có thể:

- Viết Cypher với **$parameter** thay vì nối giá trị vào chuỗi truy vấn.
- Bind tham số bằng **Neo4j Java Driver**, phân biệt query text với data được truyền.
- Giải thích vì sao **label**, **relationship type**, **property key**, **ORDER BY** và graph pattern không thể luôn thay bằng parameter ở mọi phiên bản/ngữ cảnh Cypher.
- Chọn giữa **query template tĩnh**, **enum/allowlist** và cú pháp cấu trúc động được Neo4j hỗ trợ khi thật sự cần.
- Hạn chế truy vấn động bằng authorization, tenant scope, page size, độ sâu duyệt, time budget và schema.
- Thiết kế cập nhật một phần bằng **SET n += $patch** mà không cho client sửa định danh hoặc thuộc tính bảo mật.
- Kiểm thử input chứa dấu nháy, chuỗi giống cú pháp Cypher, dữ liệu sai kiểu và các query shape khác nhau.

## 1. Ba khái niệm phải tách bạch

**Cypher** là ngôn ngữ truy vấn graph của Neo4j. Một câu Cypher có cả **cấu trúc** lẫn **giá trị**:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.status = $status
RETURN c.customerId AS id, c.displayName AS name
ORDER BY c.createdAt DESC, c.customerId ASC
LIMIT $limit
~~~

Trong câu trên:

| Thành phần | Ví dụ | Bản chất |
| --- | --- | --- |
| **MATCH, WHERE, RETURN, ORDER BY, LIMIT** | Các từ khóa Cypher | **Cấu trúc** của query |
| **Customer** | Node label | Thành phần nhận dạng graph |
| **tenantId, status, createdAt** | Property keys | Thành phần biểu thức/truy cập thuộc tính |
| **DESC, ASC** | Hướng sort | Cú pháp |
| **$tenantId, $status, $limit** | Parameters | **Giá trị** được bind riêng khi chạy |
| **c, id, name** | Biến và alias | Tên định danh trong query |

**Không phải mọi phần có ý nghĩa kinh doanh đều là một giá trị có thể bind vào bất kỳ vị trí nào.** Nếu client gửi **"DESC"**, đó vẫn chỉ là chuỗi dữ liệu; không thể mong **ORDER BY c.createdAt $direction** hiểu $direction như từ khóa **DESC**.

### 1.1. Query text và parameters là hai đầu vào riêng

~~~mermaid
flowchart LR
    H["HTTP request đã validate"] --> V["Java values: tenantId, id, limit"]
    Q["Cypher query text đã duyệt"] --> D["Neo4j Java Driver"]
    V --> D
    D --> S["Neo4j: parse/plan query + bind values"]
    S --> R["Graph result"]
~~~

Khi binding đúng cách, giá trị **"O'Reilly"** được diễn giải là một chuỗi để so khớp, không phải ký tự kết thúc literal rồi tiếp tục parse Cypher. Cách này giảm nguy cơ injection và giúp giữ query text ổn định để tận dụng quá trình lập kế hoạch/plan cache khi những điều kiện khác phù hợp.

**Tham số hóa không tự kiểm tra quyền**: một $customerId hợp lệ vẫn có thể thuộc tenant khác. Bảo mật cần cả binding, validation, authorization và phạm vi truy vấn đúng.

## 2. Lỗi cơ bản: ghép giá trị trực tiếp vào Cypher

Mẫu sau **không nên sử dụng**:

~~~java
// SAI: giá trị đầu vào đi vào cú pháp Cypher.
String unsafeName = requestDisplayName;
String cypher =
    "MATCH (c:Customer) "
  + "WHERE c.displayName = '" + unsafeName + "' "
  + "RETURN c";
~~~

Nếu **requestDisplayName** là **O'Reilly**, query tạo thành có thể bị lỗi do dấu nháy. Nếu đầu vào chứa chuỗi trông giống cú pháp Cypher, rủi ro còn lớn hơn. Tự escape chuỗi không phải giải pháp ưu tiên: dễ bỏ sót biến thể literal, cách biểu diễn Unicode hoặc những đoạn nối khác.

**Cách đúng** là giữ phần query cố định và truyền giá trị qua parameter:

~~~cypher
MATCH (c:Customer)
WHERE c.displayName = $displayName
RETURN c.customerId AS id, c.displayName AS name
~~~

~~~java
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class CustomerFinder {
    private final Driver driver;

    public CustomerFinder(Driver driver) {
        this.driver = driver;
    }

    public List<String> findIdsByDisplayName(String displayName) {
        if (displayName == null || displayName.length() > 150) {
            throw new IllegalArgumentException("Tên không hợp lệ");
        }
        String query = """
            MATCH (c:Customer)
            WHERE c.displayName = $displayName
            RETURN c.customerId AS id
            """;

        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(query, Values.parameters(
                    "displayName", displayName))
                .list(record -> record.get("id").asString())
            );
        }
    }
}
~~~

Đoạn code dùng **Neo4j Java Driver** và **managed read transaction**. Nó tập trung vào parameter binding; khi triển khai multi-tenant cần thêm điều kiện **tenantId** và kiểm tra quyền. **Driver** được inject và dùng chung theo vòng đời ứng dụng; **Session** ngắn hạn được đóng khi method kết thúc.

### 2.1. Dấu nháy trong dữ liệu không còn là vấn đề cú pháp

Với giá trị:

~~~text
displayName = O'Reilly
~~~

Cypher text vẫn không đổi:

~~~cypher
MATCH (c:Customer)
WHERE c.displayName = $displayName
RETURN c.customerId AS id
~~~

Chỉ giá trị bind của **$displayName** thay đổi. Không chèn nháy đơn quanh **$displayName**, cũng không tự escape để biến giá trị thành đoạn Cypher.

## 3. Các kiểu giá trị có thể truyền bằng parameter

Tham số Cypher hỗ trợ nhiều kiểu giá trị phù hợp với Neo4j, gồm chuỗi, số, boolean, null, danh sách, map và các kiểu temporal/spatial được driver hỗ trợ. Khi gửi object Java tùy ý, không mặc định mọi class tự được chuyển thành node/relationship; cần chuyển sang các kiểu được driver hiểu.

| Giá trị nghiệp vụ | Ví dụ Java | Biểu thức Cypher |
| --- | --- | --- |
| Customer ID | String "cust-42" | **c.customerId = $customerId** |
| Tenant ID | String "org-7" | **c.tenantId = $tenantId** |
| Trạng thái | String "ACTIVE" | **c.status = $status** |
| Ngưỡng điểm | long 100L | **c.points >= $minPoints** |
| Giới hạn trang | int 50 | **LIMIT $limit** |
| Danh sách loại | List<String> | **c.status IN $statuses** |
| Timestamp | OffsetDateTime hoặc chuỗi ISO được parse rõ | **c.updatedAt >= $from**, hoặc **datetime($fromIso)** |
| Tập property được phép | Map<String,Object> | **SET c += $patch** |

Ví dụ query nhiều điều kiện:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.status IN $statuses
  AND c.points >= $minPoints
RETURN c.customerId AS id, c.displayName AS name
ORDER BY c.customerId ASC
SKIP $skip
LIMIT $limit
~~~

~~~java
import java.util.List;
import org.neo4j.driver.Values;

var parameters = Values.parameters(
    "tenantId", "org-7",
    "statuses", List.of("ACTIVE", "PENDING"),
    "minPoints", 100L,
    "skip", 0L,
    "limit", 50L
);

// Dùng tx.run(query, parameters) trong executeRead(...).
~~~

**SKIP và LIMIT nhận biểu thức số nguyên không âm theo quy tắc Cypher**, nên parameter cho số là phù hợp. Tuy nhiên, service vẫn phải giới hạn **limit** và **skip** ở boundary. Truyền một triệu làm LIMIT có thể hợp lệ cú pháp nhưng gây quá tải network/heap; SKIP sâu có thể tốn công duyệt bỏ row.

### 3.1. Map không tự là graph object

Khi truyền:

~~~java
import java.util.Map;

Map<String, Object> props = Map.of(
    "displayName", "Mai Tran",
    "status", "ACTIVE"
);
~~~

Cypher có thể dùng **$props** để cập nhật hoặc tạo các property qua clause tương ứng. Nhưng một **Map** không tự là node, không mang label, index, relationship hay constraint. Query vẫn phải xác định **node đích** và **phạm vi ghi**.

### 3.2. Null và parameter thiếu khác nhau

| Tình huống | Hệ quả |
| --- | --- |
| **$name** không được bind | Query có thể lỗi do thiếu parameter |
| Bind **name = null** | Là null với semantics ba trạng thái của Cypher |
| **WHERE c.name = null** | Không phải cách kiểm tra null đúng |
| **WHERE c.name IS NULL** | Kiểm tra không có property/giá trị null theo Cypher |
| **SET c.name = null** | Có thể loại bỏ property khỏi node |
| **SET c += $patch** với một field null | Có thể xóa property tương ứng, nguy hiểm cho patch tùy ý |

Không dùng payload HTTP có field thiếu và field null theo cùng nghĩa nếu nghiệp vụ cần phân biệt **“không thay đổi”** với **“xóa giá trị”**. Validator và adapter phải quyết định trước khi tạo parameter.

## 4. Java Driver: đọc theo tenant với query và parameters riêng

Ví dụ hồ sơ khách hàng có **tenantId**, **customerId**, **displayName**, **status**, **createdAt**. Service chỉ được đọc hồ sơ trong tenant đã được cấp quyền.

~~~cypher
CREATE CONSTRAINT customer_tenant_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE
~~~

Constraint ghép bảo vệ business key trong phạm vi tổ chức theo semantics schema Neo4j; nó không xác thực người gọi API. DDL phải được triển khai riêng, với quyền và phiên bản Neo4j phù hợp.

~~~java
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.Values;

public final class CustomerLookup {
    private static final String QUERY = """
        MATCH (c:Customer {
            tenantId: $tenantId,
            customerId: $customerId
        })
        RETURN c.customerId AS id,
               c.displayName AS name,
               c.status AS status
        LIMIT 1
        """;

    public record CustomerView(
        String id, String displayName, String status
    ) {}

    private final Driver driver;

    public CustomerLookup(Driver driver) {
        this.driver = driver;
    }

    public Optional<CustomerView> find(
            String tenantId, String customerId) {
        if (tenantId == null || tenantId.isBlank()
                || customerId == null || customerId.isBlank()) {
            throw new IllegalArgumentException("Thiếu ID");
        }

        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                var result = tx.run(
                    QUERY, Values.parameters(
                        "tenantId", tenantId,
                        "customerId", customerId
                    )
                );
                return result.hasNext()
                    ? Optional.of(map(result.next()))
                    : Optional.<CustomerView>empty();
            });
        }
    }

    private static CustomerView map(
            org.neo4j.driver.Record record) {
        return new CustomerView(
            record.get("id").asString(),
            record.get("name").asString(),
            record.get("status").asString()
        );
    }
}
~~~

**Giới hạn của ví dụ:**

- Giả định displayName/status có kiểu String. Nếu dữ liệu thiếu/sai kiểu, adapter cần phân loại lỗi mapping.
- Hàm find cần được gọi sau khi **authorization** kiểm tra user có quyền vào tenantId. Query có filter tenant nhưng không phải authorization.
- Database **"neo4j"** là ví dụ; khi dùng nhiều database, chọn qua cấu hình/allowlist, không chọn tên tùy ý từ request.
- **executeRead** có thể retry callback cho một số lỗi transient. Không đặt side effect ngoài Neo4j trong callback.
- Dùng **LIMIT 1** vì business key cần duy nhất. Constraint quan trọng; không dựa vào LIMIT 1 để che duplicate.

## 5. Parameter cho danh sách ID và batch UNWIND

Muốn lấy nhiều khách hàng, **không** nối các ID thành literal trong câu query:

~~~java
// SAI: input bị chèn vào cú pháp, còn thiếu quote chuỗi.
String query =
    "MATCH (c:Customer) WHERE c.customerId IN ["
        + String.join(",", ids) + "] RETURN c";
~~~

**Nên bind danh sách:**

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.customerId IN $customerIds
RETURN c.customerId AS id, c.displayName AS name
~~~

~~~java
import java.util.List;
import org.neo4j.driver.Values;

List<String> ids = List.of("cust-01", "cust-02", "cust-03");
if (ids.size() > 100) {
    throw new IllegalArgumentException("Danh sách quá dài");
}

var params = Values.parameters(
    "tenantId", "org-7",
    "customerIds", ids
);
~~~

**Danh sách dài cần giới hạn**: một parameter hàng trăm nghìn ID có thể làm query, network, heap hoặc plan/operator tốn tài nguyên.

### 5.1. UNWIND cho batch ghi

~~~cypher
UNWIND $customers AS input
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: input.customerId
})
ON CREATE SET
    c.displayName = input.displayName,
    c.status = 'ACTIVE'
RETURN count(c) AS processed
~~~

~~~java
import java.util.List;
import java.util.Map;

List<Map<String, Object>> customers = List.of(
    Map.of("customerId", "cust-01", "displayName", "Mai"),
    Map.of("customerId", "cust-02", "displayName", "An")
);

// Bind tenantId từ context đã xác thực, customers đã validate.
~~~

Các property keys trong query là **hằng số**; chỉ dữ liệu thay. Cần constraint **(tenantId, customerId)** để tránh tạo trùng dưới concurrent writers. **ON CREATE SET** chỉ chạy cho node mới; nếu cần cập nhật node cũ, định nghĩa **ON MATCH SET** riêng theo hợp đồng nghiệp vụ.

**UNWIND không miễn phí:** batch quá lớn tăng memory/transaction time và tranh chấp ghi. Khi xử lý hàng triệu bản ghi, chia thành batch hữu hạn, checkpoint và idempotency.

## 6. Thế nào là “phần truy vấn động”?

Một ứng dụng có thể cần:

- Người dùng chọn **Customer** hoặc **Course** để tìm.
- Chọn quan hệ **ENROLLED_IN**, **OWNS**, **FOLLOWS**.
- Chọn field **displayName**, **status**, **createdAt**.
- Chọn **sort field/direction**.
- Chọn số bước graph traversal tối đa hoặc bật/tắt điều kiện lọc.
- Chọn graph pattern theo chức năng và quyền truy cập.

Các lựa chọn này làm thay đổi **cách Cypher hoạt động**, không chỉ giá trị. Không cho client gửi nguyên đoạn MATCH/WHERE/ORDER BY rồi nối vào query.

| Thành phần | Cách an toàn ưu tiên | Không nên làm |
| --- | --- | --- |
| Giá trị so sánh | **$parameter** | Nối literal từ request |
| List ID/trạng thái | **IN $values**, **UNWIND $values** | Ghép từng phần tử vào Cypher text |
| Số trang/offset | **SKIP $skip LIMIT $limit**, sau validate | Chèn raw biểu thức số |
| Sort direction | **enum/switch** chọn query text | Gắn raw ASC/DESC từ client |
| Sort property | **allowlist/query shape tĩnh** | Gắn raw field path |
| Node label | Query template; dynamic label nếu version hỗ trợ và đã kiểm soát | Nối label tùy ý |
| Relationship type | Query template; dynamic type khi được hỗ trợ | Chèn pattern quan hệ tùy ý |
| Property key | **n[$key]** với allowlist; template cho index quan trọng | Nối **n.** với raw key |
| Path depth | Query shape có trần | Ghép độ dài từ input không giới hạn |
| Tên procedure/function | Lệnh đã audit | Cho client chọn procedure tùy ý |

### “Bind query text như parameter” không có nghĩa an toàn

Nếu ứng dụng truyền nguyên query của client cho một procedure/extension rồi procedure **thực thi đoạn text đó như Cypher**, phần text vẫn là **mã được thực thi**. Nó không trở thành an toàn chỉ vì được chuyển qua một parameter của lệnh khác.

## 7. Nhãn node động: chọn query template đã duyệt

Giả sử API chấp nhận loại thực thể **CUSTOMER** hoặc **COURSE**. Mẫu sau nguy hiểm:

~~~java
// SAI: label do client điều khiển đi vào query text.
String query =
    "MATCH (n:" + requestLabel + " {tenantId:$tenantId}) "
        + "RETURN n";
~~~

**Bước đúng** là parse input thành lựa chọn đã được định nghĩa:

~~~java
public enum EntityKind {
    CUSTOMER,
    COURSE
}
~~~

Rồi chọn **query text cố định**:

~~~java
public final class GraphQueryCatalog {
    private static final String CUSTOMER_QUERY = """
        MATCH (n:Customer {
            tenantId: $tenantId,
            customerId: $entityId
        })
        RETURN n.customerId AS id, n.displayName AS name
        """;

    private static final String COURSE_QUERY = """
        MATCH (n:Course {
            tenantId: $tenantId,
            courseId: $entityId
        })
        RETURN n.courseId AS id, n.title AS name
        """;

    public static String lookup(EntityKind kind) {
        return switch (kind) {
            case CUSTOMER -> CUSTOMER_QUERY;
            case COURSE -> COURSE_QUERY;
        };
    }
}
~~~

**Tính an toàn đến từ allowlist và template được viết trước**, không phải việc chuyển raw label thành chữ hoa. Java enum được parse từ tập giá trị HTTP cho phép; input không khớp phải bị từ chối.

### 7.1. Cú pháp dynamic label trong Neo4j được hỗ trợ

Các phiên bản Cypher/Neo4j mới có tính năng **nhãn và relationship type động** bằng biểu thức, với cú pháp và khả năng tối ưu phụ thuộc phiên bản. Chẳng hạn Neo4j 5.26+ có cách viết gần với:

~~~cypher
MATCH (n:$($label))
WHERE n.tenantId = $tenantId
RETURN n
LIMIT $limit
~~~

**$label vẫn phải bị giới hạn** vào tập nhãn nghiệp vụ đã được phép. Việc engine chấp nhận label động không tạo authorization và không bảo đảm cùng kế hoạch/index như label tĩnh trên mọi phiên bản. Trước khi dùng, kiểm tra cú pháp chính xác và đo **EXPLAIN/PROFILE** trên môi trường triển khai.

Với ít loại node, template tĩnh thường dễ audit, tối ưu và vận hành hơn.

## 8. Relationship type động và giới hạn traversal

Neo4j biểu diễn relationship theo type:

~~~cypher
MATCH (u:User)-[:ENROLLED_IN]->(c:Course)
RETURN u.userId, c.courseId
~~~

Cho chọn **ENROLLED_IN** hay **FOLLOWS** là đổi **graph pattern**, không chỉ một String property. Hai query shape cụ thể:

~~~java
public enum GraphRelation {
    ENROLLED_IN, FOLLOWS
}

public final class RelationQueries {
    public static String forRelation(GraphRelation relation) {
        return switch (relation) {
            case ENROLLED_IN -> """
                MATCH (u:User {
                    tenantId: $tenantId, userId: $userId
                })-[:ENROLLED_IN]->(c:Course {
                    tenantId: $tenantId
                })
                RETURN c.courseId AS id
                LIMIT $limit
                """;
            case FOLLOWS -> """
                MATCH (u:User {
                    tenantId: $tenantId, userId: $userId
                })-[:FOLLOWS]->(v:User {
                    tenantId: $tenantId
                })
                RETURN v.userId AS id
                LIMIT $limit
                """;
        };
    }
}
~~~

Chọn quan hệ còn ảnh hưởng **node đích**, **cột trả về**, **phạm vi quyền** và **semantics nghiệp vụ**; vì vậy enum và hai template thường rõ ràng hơn ghép raw type vào một pattern.

### 8.1. Chặn duyệt graph không giới hạn

~~~cypher
MATCH (u:User {tenantId: $tenantId, userId: $userId})
      -[:FOLLOWS*1..3]->(other:User)
WHERE other.tenantId = $tenantId
RETURN DISTINCT other.userId AS id
LIMIT $limit
~~~

Pattern này giới hạn độ sâu **1..3**. Không ghép độ sâu do client tùy ý cung cấp. Nếu UI hỗ trợ độ sâu 1, 2 hoặc 3, chọn một số query template hoặc các cấu trúc do server kiểm soát.

**LIMIT giới hạn số row trả, không bảo đảm số path duyệt trung gian nhỏ.** Với path biến độ dài, graph có thể tăng rất nhanh theo số cạnh. Cần đo bằng PROFILE, hạn chế concurrency và bảo vệ cả các node/quan hệ trung gian khi áp tenant isolation; chỉ lọc node cuối không chứng minh đường đi luôn ở đúng tenant.

## 9. Tên property động: n[$key] và allowlist

Neo4j hỗ trợ truy cập property động:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c[$propertyKey] = $expectedValue
RETURN c.customerId AS id
LIMIT $limit
~~~

Trong đó **$propertyKey** là một chuỗi được dùng làm key truy cập, không phải đoạn Cypher. Nhưng có hai lưu ý:

1. **Không cho client xem mọi property:** field nội bộ như credentialHash, tenantId, internalSecret hoặc billingState có thể không được quyền lọc/đọc.
2. **Query plan/index:** truy cập property động có thể không tối ưu qua index như query tĩnh **WHERE c.status = $status**, tùy version/planner.

Một allowlist:

~~~java
public enum CustomerFilterField {
    STATUS,
    DISPLAY_NAME
}
~~~

Nếu chỉ hai field, có thể chọn query tĩnh để dễ kiểm soát:

~~~java
public final class CustomerFilterQueries {
    public static String forField(CustomerFilterField field) {
        return switch (field) {
            case STATUS -> """
                MATCH (c:Customer {tenantId: $tenantId})
                WHERE c.status = $value
                RETURN c.customerId AS id
                ORDER BY c.customerId ASC
                LIMIT $limit
                """;
            case DISPLAY_NAME -> """
                MATCH (c:Customer {tenantId: $tenantId})
                WHERE c.displayName = $value
                RETURN c.customerId AS id
                ORDER BY c.customerId ASC
                LIMIT $limit
                """;
        };
    }
}
~~~

**Query text thay đổi theo enum**, còn giá trị được bind vào **$value**. Planner có thể đánh giá index phù hợp cho từng property tĩnh.

### 9.1. Escape tên property không thay thế allowlist

Một số hệ thống cố nối **c.** với raw field rồi tự bọc identifier để tránh injection. Ngay cả khi escape đúng cú pháp, một field bị cấm đọc vẫn bị lộ nếu hệ thống cho phép chọn nó. Ưu tiên **enum/property mapping của server** hoặc template viết sẵn. Nếu cần sinh identifier động, chỉ làm từ tập đã duyệt và kiểm thử theo phiên bản Cypher cụ thể.

## 10. ORDER BY động: giá trị không tự biến thành ASC hoặc DESC

Giả sử API cho người dùng chọn:

~~~text
sort = CREATED_DESC
sort = NAME_ASC
~~~

**Không** chèn nguyên chuỗi yêu cầu vào ORDER BY:

~~~java
// SAI: raw input quyết định cấu trúc query.
String query =
    "MATCH (c:Customer {tenantId:$tenantId}) "
        + "RETURN c ORDER BY " + requestSort
        + " LIMIT $limit";
~~~

Ngoài injection, client có thể chọn biểu thức tốn CPU, trường không được phép đọc hoặc thứ tự không xác định. **Không thể bind "ASC"/"DESC"** vào vị trí từ khóa và kỳ vọng engine coi nó là cú pháp.

### 10.1. Query templates với thứ tự cho phép

~~~java
public enum CustomerSort {
    CREATED_DESC,
    NAME_ASC
}

public final class CustomerSortQueries {
    private static final String BY_CREATED = """
        MATCH (c:Customer {tenantId: $tenantId})
        RETURN c.customerId AS id,
               c.displayName AS name,
               c.createdAt AS createdAt
        ORDER BY c.createdAt DESC, c.customerId ASC
        SKIP $skip LIMIT $limit
        """;

    private static final String BY_NAME = """
        MATCH (c:Customer {tenantId: $tenantId})
        RETURN c.customerId AS id,
               c.displayName AS name,
               c.createdAt AS createdAt
        ORDER BY c.displayName ASC, c.customerId ASC
        SKIP $skip LIMIT $limit
        """;

    public static String forSort(CustomerSort sort) {
        return switch (sort) {
            case CREATED_DESC -> BY_CREATED;
            case NAME_ASC -> BY_NAME;
        };
    }
}
~~~

Cách này tạo số **query shape hữu hạn**, dễ review, kiểm tra EXPLAIN và đo latency theo loại query. **customerId** được thêm làm tie-breaker để hai record trùng createdAt/displayName vẫn có thứ tự xác định.

### 10.2. Dynamic property expression để sort có đủ không?

Ở ngữ cảnh được Cypher hỗ trợ, biểu thức **ORDER BY c[$sortKey]** có thể sắp theo property do parameter chọn. Nhưng:

- **$sortKey** vẫn phải qua allowlist.
- Planner có thể không tận dụng index như query tĩnh; cần đo.
- Hướng **ASC/DESC** không trở thành từ khóa chỉ nhờ một String parameter.
- Field có giá trị kiểu khác nhau hoặc null làm semantics sort phức tạp.
- Tùy chọn vô hạn gây nhiều query shape/chi phí query hoặc rò thông tin.

Với chỉ vài kiểu sort của UI, query templates là lựa chọn dễ kiểm toán hơn.

## 11. LIMIT/SKIP: parameterization không thay thế ngân sách tài nguyên

Một API nhận **pageSize=50, offset=100**, nhưng không được chuyển số tùy ý nếu thiếu validation. Một truy vấn trả một triệu bản ghi có thể làm đầy heap hoặc tốn network dù hoàn toàn không có injection.

~~~java
public final class GraphPage {
    public static final int DEFAULT_SIZE = 25;
    public static final int MAX_SIZE = 100;
    public static final long MAX_SKIP = 10_000;

    public record Page(long skip, int limit) {}

    public static Page validate(long skip, int limit) {
        if (skip < 0 || skip > MAX_SKIP) {
            throw new IllegalArgumentException("skip ngoài giới hạn");
        }
        if (limit < 1 || limit > MAX_SIZE) {
            throw new IllegalArgumentException("limit ngoài giới hạn");
        }
        return new Page(skip, limit);
    }
}
~~~

Bind:

~~~java
GraphPage.Page page = GraphPage.validate(0, 50);
var params = org.neo4j.driver.Values.parameters(
    "tenantId", "org-7",
    "skip", page.skip(),
    "limit", page.limit()
);
~~~

**SKIP sâu** có thể yêu cầu database xét nhiều row rồi bỏ qua chúng. Với danh sách lớn và index phù hợp, cân nhắc **keyset pagination** theo giá trị sort cuối cùng:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.createdAt < $lastCreatedAt
   OR (c.createdAt = $lastCreatedAt
       AND c.customerId > $lastCustomerId)
RETURN c.customerId AS id,
       c.createdAt AS createdAt
ORDER BY c.createdAt DESC, c.customerId ASC
LIMIT $limit
~~~

Giả sử **createdAt** đồng nhất về kiểu và **customerId** ổn định. Trang đầu cần query riêng không có điều kiện after-key hoặc xử lý null tường minh. Nếu createdAt bị thay đổi giữa các lần đọc, document có thể dịch chuyển qua checkpoint; keyset không tạo snapshot bất biến và không tự bảo đảm exactly-once.

### 11.1. Limit không giới hạn mọi chi phí

Trong graph traversal:

~~~cypher
MATCH p = (u:User {userId: $userId})-[:FOLLOWS*1..3]->(v:User)
RETURN p LIMIT 50
~~~

Neo4j có thể phải mở rộng nhiều đường đi trước khi chọn 50 kết quả. Nếu đồ thị có degree lớn và nhiều cycle, số path tăng nhanh. Độ sâu, loại quan hệ, hướng duyệt và điểm bắt đầu đều cần giới hạn, không chỉ số row đầu ra.

## 12. SET n += $patch: parameter hóa map vẫn cần allowlist

Một API **PATCH /customers/{id}** chỉ cho sửa **displayName** và **status**, trong khi node còn có **tenantId**, **customerId**, **roles**, **isAdmin**. Đừng nhận map tùy ý từ client rồi thực thi:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, customerId: $customerId})
SET c += $untrustedProperties
RETURN c
~~~

**SET c += $map** có thể cập nhật/thêm property theo key trong map; giá trị null còn có thể loại bỏ property. Nếu map chứa **tenantId** hoặc **roles**, parameterization chống thay đổi cú pháp nhưng **không bảo vệ business semantics**.

### 12.1. Tạo map được phép ở tầng Java

~~~java
import java.util.HashMap;
import java.util.Map;

public record CustomerPatch(
    String displayName,
    String status
) {}

public final class CustomerPatchMapper {
    public static Map<String, Object> allowedChanges(
            CustomerPatch patch) {
        if (patch == null) {
            throw new IllegalArgumentException("Thiếu patch");
        }
        Map<String, Object> allowed = new HashMap<>();

        if (patch.displayName() != null) {
            String name = patch.displayName().trim();
            if (name.isBlank() || name.length() > 150) {
                throw new IllegalArgumentException("Tên không hợp lệ");
            }
            allowed.put("displayName", name);
        }

        if (patch.status() != null) {
            String status = patch.status();
            if (!status.equals("ACTIVE")
                    && !status.equals("INACTIVE")) {
                throw new IllegalArgumentException("Status không hợp lệ");
            }
            allowed.put("status", status);
        }

        if (allowed.isEmpty()) {
            throw new IllegalArgumentException("Không có field cần sửa");
        }
        return Map.copyOf(allowed);
    }
}
~~~

Mẫu này quy ước null là **không thay đổi**. Nếu API cần xóa property, phải có thao tác remove riêng và kiểm tra quyền. Java record minh họa không phân biệt “field không xuất hiện trong JSON request” với “field được gửi có giá trị null”; một PATCH API thật cần DTO/presence tracking theo đúng contract.

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
SET c += $patch
RETURN c.customerId AS id,
       c.displayName AS name,
       c.status AS status
~~~

### 12.2. Managed write transaction qua Java Driver

~~~java
import java.util.Map;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class CustomerPatchWriter {
    private static final String QUERY = """
        MATCH (c:Customer {
            tenantId: $tenantId,
            customerId: $customerId
        })
        SET c += $patch
        RETURN c.customerId AS id
        """;

    private final Driver driver;

    public CustomerPatchWriter(Driver driver) {
        this.driver = driver;
    }

    public boolean patch(
            String tenantId, String customerId,
            CustomerPatch request) {

        Map<String, Object> patch =
            CustomerPatchMapper.allowedChanges(request);

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var result = tx.run(
                    QUERY,
                    Values.parameters(
                        "tenantId", tenantId,
                        "customerId", customerId,
                        "patch", patch
                    )
                );
                return result.hasNext();
            });
        }
    }
}
~~~

**Giới hạn của ví dụ:**

- Câu query chỉ tìm node theo **tenant/business ID**, nhưng authorization trước đó vẫn bắt buộc.
- **SET c += $patch** không thay toàn bộ property khác; nó khác **SET c = $patch**, có semantics thay tập properties nguy hiểm hơn.
- Boolean trả về chỉ biểu diễn query trả một row, không chứng minh có field thực sự thay đổi hoặc write durability ở tất cả replica.
- **executeWrite** có thể retry callback cho một số lỗi transient; không gửi email, tính phí hay increment ở hệ khác trong callback.
- Nếu status thay đổi theo workflow, cần kiểm tra điều kiện trạng thái/phiên bản để tránh lost update.

### 12.3. Ownership của các property cần rõ ràng

| Property | Ai được ghi? | Có cho PATCH chung? |
| --- | --- | --- |
| **tenantId** | Identity/tenant boundary lúc tạo | Không |
| **customerId** | Hệ cấp business ID | Không |
| **displayName** | User có quyền sửa hồ sơ | Có, sau validation |
| **status** | Workflow/business role | Có điều kiện |
| **roles/isAdmin** | Hệ phân quyền | Không |
| **createdAt** | Server khi tạo | Không |
| **updatedAt** | Server khi ghi | Không nhận tự do từ client |
| **lastPaymentStatus** | Billing workflow | Không |

Một allowlist cố định cho mọi user vẫn có thể quá rộng. Cần kết hợp quyền và trạng thái nghiệp vụ, ví dụ chỉ quản trị viên được vô hiệu hóa một tài khoản. Nếu nhiều writer cùng cập nhật, dùng transaction/condition và version phù hợp.

## 13. Query builder an toàn: cấu trúc hữu hạn, giá trị luôn bind

Giả sử UI cho lọc theo **status/displayName** và sort theo **createdAt DESC/displayName ASC**. Có thể xây query từ các **constant fragments do server kiểm soát**:

~~~java
public enum SearchField {
    STATUS,
    DISPLAY_NAME
}

public enum SortChoice {
    RECENT_FIRST,
    NAME_A_TO_Z
}

public final class SafeCustomerCypher {
    public static String query(
            SearchField field, SortChoice sort) {

        String predicate = switch (field) {
            case STATUS -> "c.status = $value";
            case DISPLAY_NAME -> "c.displayName = $value";
        };
        String ordering = switch (sort) {
            case RECENT_FIRST ->
                "c.createdAt DESC, c.customerId ASC";
            case NAME_A_TO_Z ->
                "c.displayName ASC, c.customerId ASC";
        };

        return "MATCH (c:Customer {tenantId: $tenantId}) "
             + "WHERE " + predicate + " "
             + "RETURN c.customerId AS id, c.displayName AS name "
             + "ORDER BY " + ordering + " "
             + "LIMIT $limit";
    }
}
~~~

**Điểm khác biệt với nối chuỗi nguy hiểm:** predicate/order chỉ có thể là các literal hard-code trong switch; không có raw requestFieldName, raw sort expression hoặc tên relation từ HTTP đi thẳng vào query text. Tất cả dữ liệu được bind như **$value/$tenantId/$limit**.

Mẫu này cần review các tổ hợp và index. Nếu chỉ có hai-ba kiểu query, template tĩnh trọn câu có thể dễ audit hơn.

### 13.1. API request nên được giới hạn kiểu

~~~text
CustomerSearchRequest
  filterField   = STATUS | DISPLAY_NAME
  filterValue   = String được validate theo field
  sort          = RECENT_FIRST | NAME_A_TO_Z
  pageSize      = 1..100
  tenantId      = lấy từ security context
~~~

Hợp đồng này **không** cho client gửi RETURN clause, WHERE expression, relationship pattern, tên procedure hoặc Cypher text tùy ý. Input enum lạ được từ chối theo validation.

## 14. Không biến parameter thành đoạn Cypher được thực thi

Một số ứng dụng/extension có khả năng chạy Cypher được cung cấp dưới dạng string. Mô hình nguy hiểm:

~~~text
HTTP client gửi queryText
    -> Java bind queryText như parameter
    -> Procedure/extension thực thi queryText như Cypher mới
~~~

**Bind queryText không làm query của client an toàn** nếu cuối cùng procedure vẫn parse và chạy nội dung đó như lệnh. Đây là ranh giới giữa **dữ liệu** và **mã thực thi**.

Nguyên tắc:

- Không mở endpoint nhận raw Cypher từ người dùng cuối trừ môi trường quản trị chuyên biệt với sandbox/quyền/quota/audit tương ứng.
- Không cho client chọn tùy ý procedure, function, tên database hoặc file/network destination.
- Nếu cần báo cáo tùy biến, thiết kế **DSL giới hạn** gồm filter enum, operator enum, sort enum, pageSize, graph pattern được phép.
- Không lấy query string từ Redis/document chưa tin cậy rồi thực thi bằng tài khoản Neo4j có quyền ghi.
- Chỉ kết hợp các fragment đã được server kiểm soát; dữ liệu vẫn truyền qua parameter.

## 15. Index, constraint và query plan: an toàn không có nghĩa hiệu quả

Parameterization giúp giữ cấu trúc query nhưng không tự sinh index. Neo4j vẫn có thể phải scan nhiều node hoặc duyệt nhiều relationship.

Truy vấn:

~~~cypher
MATCH (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
RETURN c
~~~

có thể được hỗ trợ bởi constraint:

~~~cypher
CREATE CONSTRAINT customer_tenant_key IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.customerId) IS UNIQUE
~~~

Với tìm kiếm theo status và createdAt, cân nhắc index theo workload thực:

~~~cypher
CREATE INDEX customer_tenant_status IF NOT EXISTS
FOR (c:Customer)
ON (c.tenantId, c.status)
~~~

~~~cypher
CREATE INDEX customer_tenant_created IF NOT EXISTS
FOR (c:Customer)
ON (c.tenantId, c.createdAt)
~~~

**Index có chi phí** dung lượng và write/update; không tạo index cho mọi property chỉ vì UI có thể chọn nó. Mục tiêu là phục vụ access pattern đã được chấp nhận.

### 15.1. EXPLAIN và PROFILE query shapes

~~~cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId})
WHERE c.status = $status
RETURN c.customerId AS id
ORDER BY c.customerId ASC
LIMIT $limit
~~~

**EXPLAIN** xem kế hoạch mà không thực thi truy vấn như PROFILE; **PROFILE** thực thi và cung cấp số liệu thực tế. Khi đánh giá, xem index seek/scan, row cardinality, sort, expand, memory và latency trên dữ liệu có độ phân bố gần production.

Để chạy query chứa parameter trong Neo4j Browser/công cụ kiểm thử, cần khai báo giá trị parameter theo công cụ. Không coi một kế hoạch trên graph trống là bằng chứng query nhanh trên hàng triệu node.

### 15.2. Query shape thay đổi quá nhiều có thể ảnh hưởng plan cache

Nếu Java nối giá trị vào query text, mỗi giá trị có thể tạo một đoạn Cypher khác, làm parse/plan và quan sát khó hơn. Với query tĩnh dùng **$tenantId/$id/$status**, text không đổi khi value thay.

Tuy nhiên, **query text ổn định không bảo đảm planner luôn dùng cùng index/plan**: schema, thống kê, version và tham số runtime có thể ảnh hưởng. Không hy sinh allowlist để giảm số query shape bằng cách chèn raw expression.

## 16. Transaction, retry và kết quả ghi chưa rõ

Neo4j Java Driver có managed transactions qua **Session.executeRead/executeWrite**. Driver có thể retry callback khi gặp một số lỗi transient theo chính sách cấu hình.

Điều này đặc biệt quan trọng với:

- **MERGE** tạo node/relationship theo khóa nghiệp vụ.
- **SET += $patch** cập nhật property.
- **SET n.counter = n.counter + 1** hoặc side effect không idempotent.
- Gọi hệ ngoài như Redis, thanh toán, email, message broker trong callback.

~~~java
// KHÔNG AN TOÀN: callback có thể được chạy hơn một lần.
session.executeWrite(tx -> {
    tx.run(
        "MERGE (c:Customer {tenantId:$tenantId, customerId:$id})",
        org.neo4j.driver.Values.parameters(
            "tenantId", tenantId, "id", id
        )
    ).consume();
    sendWelcomeEmail(); // Không rollback cùng Neo4j transaction.
    return null;
});
~~~

Đừng gửi email từ callback có thể bị retry. Có thể phát sự kiện sau khi transaction hoàn tất; nếu cần bảo đảm không bỏ sót giữa commit DB và publish, dùng outbox/workflow có idempotency.

### 16.1. MERGE không thay thế uniqueness constraint

~~~cypher
MERGE (c:Customer {
    tenantId: $tenantId,
    customerId: $customerId
})
ON CREATE SET c.displayName = $displayName
RETURN c.customerId AS id
~~~

Khi có nhiều writer, **constraint duy nhất theo (tenantId, customerId)** giúp bảo vệ business key. Cần quyết định behavior khi node đã tồn tại, dữ liệu do attempt trước tạo và kết quả commit chưa rõ.

**Sau timeout ghi**, client có thể không biết transaction đã commit hay chưa. Retry với ID mới mỗi lần có thể tạo dữ liệu trùng nghiệp vụ. Giữ **operationId/biz key** ổn định và đối soát trạng thái trước khi lặp thao tác không idempotent.

### 16.2. Không retry lỗi cú pháp hoặc authorization

| Loại lỗi | Hướng xử lý |
| --- | --- |
| Query sai cú pháp hoặc thiếu parameter | Sửa mã/validation; không retry vô hạn |
| Constraint violation | Xử lý duplicate/conflict hoặc đối soát attempt cũ |
| Authentication/authorization DB | Sửa credential/quyền/cấu hình |
| Transient failure phù hợp với policy | Retry có giới hạn do driver khi callback an toàn |
| Timeout, commit outcome không rõ | Đối soát business ID/operationId |
| Query chậm do traversal bùng nổ | Sửa data modeling, index, giới hạn độ sâu/cardinality |

Không bọc thêm nhiều lớp retry ở Spring/service/gateway mà không kiểm soát tổng attempt, deadline và tải lên Neo4j.

## 17. Tenant isolation là ranh giới truy cập, không phải một parameter tự bảo vệ

Một graph có thể lưu nhiều tổ chức trong cùng database. Lọc node đầu vào theo tenant không tự chứng minh mọi đường traversal đều ở tenant đó.

~~~cypher
MATCH (u:User {
    tenantId: $tenantId,
    userId: $userId
})-[:ENROLLED_IN]->(c:Course {
    tenantId: $tenantId
})
RETURN c.courseId AS id
LIMIT $limit
~~~

Ở query này, **User** và **Course** được lọc theo tenant. Nếu dùng path biến độ dài, còn phải kiểm soát node/relationship trung gian hoặc thiết kế invariant topology ở đường ghi.

### 17.1. Parameter không xác định quyền của HTTP user

~~~text
GET /orgs/org-B/customers/cust-42
Authenticated user: thuộc org-A
~~~

Ứng dụng có thể bind **tenantId = org-B** hợp lệ về cú pháp. Nếu thiếu membership/authorization, query vẫn có thể trả dữ liệu org-B. Luồng an toàn:

~~~mermaid
flowchart TD
    A["Request có user và route orgId"] --> B["Authentication"]
    B --> C{"Authorization: có quyền vào orgId?"}
    C -- "Không" --> F["Trả lỗi trước khi query"]
    C -- "Có" --> D["Validate filter/sort/size"]
    D --> E["Chọn query template hoặc allowlist"]
    E --> G["Bind $tenantId và dữ liệu"]
    G --> H["Neo4j executeRead/executeWrite"]
~~~

**Label không phải tenant boundary.** Tạo label khác nhau cho từng tenant có thể làm quản lý schema, index, token và quyền phức tạp. Với yêu cầu cách ly mạnh, cân nhắc database/deployment phân tách và permission phù hợp phiên bản/edition; không chỉ dựa vào ID khó đoán.

## 18. Một API end-to-end: tìm khách hàng theo trạng thái và sort

Giả sử request:

~~~text
GET /customers?status=ACTIVE&sort=RECENT_FIRST&limit=25
~~~

Hợp đồng xử lý:

1. Xác thực user, xác định tenantId trong security context.
2. Validate status, sort enum và limit từ 1 tới 100.
3. Chọn query text tĩnh theo sort.
4. Bind tenantId, status và limit.
5. Thực thi **executeRead** trong session được đóng sau khi xử lý kết quả.
6. Trả DTO cần thiết, không trả raw node chứa thuộc tính nội bộ.

~~~java
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

public final class CustomerSearchService {
    private static final String RECENT = """
        MATCH (c:Customer {tenantId: $tenantId})
        WHERE c.status = $status
        RETURN c.customerId AS id, c.displayName AS name
        ORDER BY c.createdAt DESC, c.customerId ASC
        LIMIT $limit
        """;

    private static final String BY_NAME = """
        MATCH (c:Customer {tenantId: $tenantId})
        WHERE c.status = $status
        RETURN c.customerId AS id, c.displayName AS name
        ORDER BY c.displayName ASC, c.customerId ASC
        LIMIT $limit
        """;

    public enum Sort {
        RECENT_FIRST,
        NAME_ASC
    }

    public record CustomerItem(String id, String name) {}

    private final Driver driver;

    public CustomerSearchService(Driver driver) {
        this.driver = driver;
    }

    public List<CustomerItem> search(
            String authorizedTenantId, String status,
            Sort sort, int limit) {

        if (authorizedTenantId == null
                || authorizedTenantId.isBlank()) {
            throw new IllegalArgumentException("Tenant chưa xác thực");
        }
        if (!"ACTIVE".equals(status)
                && !"INACTIVE".equals(status)) {
            throw new IllegalArgumentException("Status không hợp lệ");
        }
        if (sort == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("Sort/limit không hợp lệ");
        }

        String query = switch (sort) {
            case RECENT_FIRST -> RECENT;
            case NAME_ASC -> BY_NAME;
        };

        try (Session session = driver.session()) {
            return session.executeRead(tx ->
                tx.run(query, Values.parameters(
                    "tenantId", authorizedTenantId,
                    "status", status,
                    "limit", limit
                )).list(record ->
                    new CustomerItem(
                        record.get("id").asString(),
                        record.get("name").asString()
                    )
                )
            );
        }
    }
}
~~~

**Phần bên ngoài phải triển khai:** authorization tenant, cấu hình database/session, deadline/timeout, metrics và HTTP DTO. Method nhận **authorizedTenantId** không tự chứng minh caller đã xác thực; cần test ở entrypoint.

Điểm mạnh của ví dụ:

- Hai **query shape tĩnh**; không nối raw input.
- **status và tenantId** luôn là parameter.
- **limit** có hard bound.
- Trả DTO hai field thay vì raw node có property nhạy cảm.
- Có tie-breaker customerId để sort xác định.
- Result được tiêu thụ trong callback trước khi đóng Session.

## 19. Observability: truy vấn động không được là “hộp đen”

| Metric/log field | Câu hỏi |
| --- | --- |
| **query_shape** | Template CUSTOMER_BY_STATUS_RECENT hay NAME_ASC? |
| **result_count** | Có đúng trần số row? |
| **query_latency p50/p95/p99** | Filter/sort/traversal nào làm tail latency cao? |
| **db_error_code/category** | Syntax, constraint, timeout hay transient? |
| **retry_attempts** | Driver/service có bão retry không? |
| **db_hits/rows/expand** khi profiling | Có scan/traverse bất thường không? |
| **page_size** | API có nhận giới hạn quá lớn? |
| **validation_rejection** | Có request chọn field/label/relation ngoài allowlist? |
| **tenant_scope_violation** | Authorization có chặn đúng truy cập chéo tenant? |
| **plan/cache behavior** | Có quá nhiều query shape do dynamic text? |

**Không log raw query kèm toàn bộ parameter nhạy cảm**. Parameter có thể chứa email, tên, định danh. Ưu tiên log **queryShape ID** ít biến thể, traceId, duration, result count, error category. Nếu cần log giá trị để chẩn đoán, dùng cơ chế che thông tin, hạn chế quyền truy cập và retention.

Không dùng customerId, tenantId, raw Cypher hoặc payload tùy ý làm metric label không giới hạn vì cardinality tăng rất lớn.

## 20. Kiểm thử parameterization và allowlist

Unit test có thể bảo đảm query catalog chỉ trả về template đúng; integration test với Neo4j thật mới xác minh cú pháp Cypher, constraint, index, quyền và trạng thái graph.

### 20.1. Các trường hợp tối thiểu

| Input/điều kiện | Kỳ vọng |
| --- | --- |
| displayName = **O'Reilly** | Không lỗi syntax chỉ vì nháy đơn |
| Input chứa dấu ngoặc/ký tự giống Cypher | Được coi là **giá trị**, không đổi cấu trúc query |
| Customer ID dài quá chính sách | Bị validator từ chối |
| entity kind = CUSTOMER | Chọn template Customer đã review |
| entity kind ngoài enum | Từ chối trước khi gọi Neo4j |
| relation type ngoài enum | Không tạo query động tùy ý |
| sort = RECENT_FIRST | Chọn ORDER BY hợp lệ đã duyệt |
| sort = raw expression | Không có API nhận biểu thức đó |
| pageSize = 0, -1, 100000 | Bị từ chối |
| tenantId của user khác | Authorization từ chối trước DB |
| $statuses là danh sách hợp lệ | Bind list đúng kiểu |
| PATCH có **isAdmin/tenantId** | Không sửa các property này |
| PATCH chứa null | Hành vi bỏ qua/xóa rõ theo contract |
| Unique constraint | Đối chiếu behavior concurrent create |
| Commit timeout/driver retry | Side effect ngoài DB không bị gửi hai lần do callback |
| Cú pháp dynamic label/type theo version | Parser, index plan và quyền được kiểm chứng thực |
| Graph traversal sâu | Bị giới hạn độ sâu, deadline và concurrency |
| Regex/filter phức tạp | Không vượt giới hạn chiều dài/chi phí cho phép |

### 20.2. Unit test catalog không nhận raw string

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class GraphQueryCatalogTest {
    @Test
    void allowsOnlyDefinedEntityKinds() {
        String customer =
            GraphQueryCatalog.lookup(EntityKind.CUSTOMER);
        String course =
            GraphQueryCatalog.lookup(EntityKind.COURSE);

        assertTrue(customer.contains("MATCH (n:Customer"));
        assertTrue(course.contains("MATCH (n:Course"));
        assertNotEquals(customer, course);
    }

    @Test
    void sortIsSelectedFromEnum() {
        String q = CustomerSortQueries.forSort(
            CustomerSort.CREATED_DESC);
        assertTrue(q.contains(
            "ORDER BY c.createdAt DESC, c.customerId ASC"));
    }

    @Test
    void rejectsOversizedPages() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GraphPage.validate(0, 1000));
    }
}
~~~

Unit test này **không thực thi Cypher**, không chứng minh quyền tenant hay hiệu quả index. Nhưng nó giúp ngăn regression như chuyển enum/template sang query text nhận trực tiếp từ HTTP.

### 20.3. Integration test với Neo4j

Một bài test có thể:

1. Dùng Neo4j test instance/cluster phiên bản phù hợp, tạo constraint/index cần thiết.
2. Tạo Customer của **org-A** có **displayName = "O'Reilly"**, cùng một Customer của **org-B** có customerId giống nhưng tên khác.
3. Gọi query parameter hóa qua Java Driver, xác minh đúng ID và đúng tenant.
4. Bind chuỗi có ký tự giống Cypher như dữ liệu đầu vào; khẳng định graph **không bị thay đổi ngoài dự định**.
5. Kiểm tra các sort enum trả đúng thứ tự, kể cả khi nhiều record trùng giá trị sort.
6. Truyền label/relation/sort lạ, xác nhận request bị từ chối trước query.
7. Gọi PATCH chỉ cho displayName/status; xác nhận tenantId, customerId và field nội bộ không đổi.
8. Chạy query trên graph đủ lớn để kiểm tra LIMIT, depth, index/plan và latency.
9. Chạy hai writer cùng MERGE/create với constraint, quan sát conflict semantics.
10. Mô phỏng lỗi network/timeout trong môi trường test để xác nhận operationId ổn định và callback không thực hiện side effect ngoài DB.

Không thử injection hoặc fault injection phá hoại trên graph production. Test phải có dữ liệu và credential riêng, cùng cleanup theo phạm vi.

### 20.4. Test một giá trị có dấu nháy

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CustomerLookupIntegrationTest {
    // Driver và dữ liệu được khởi tạo qua test fixture.
    CustomerLookup lookup;

    @Test
    void apostropheRemainsAValue() {
        // Fixture tạo cust-01 của org-A với tên O'Reilly.
        var found = lookup.find("org-A", "cust-01");
        assertTrue(found.isPresent());
        assertEquals("O'Reilly", found.orElseThrow().displayName());
    }
}
~~~

Đây là **fragment định hướng test**, cần fixture/injection để chạy độc lập. Khi viết test thật, có thể sử dụng Testcontainers Neo4j hoặc Neo4j test infrastructure của dự án. Đoạn test chứng minh round-trip dữ liệu có dấu nháy; cần thêm test gửi input đó trực tiếp qua method tìm theo tên, và test từ chối truy cập khác tenant.

### 20.5. Kiểm tra “không thay đổi graph” như thế nào?

Với các case input đặc biệt, không chỉ assert query trả về đúng số hàng. Hãy xác minh **trước/sau**:

- Số node **Customer/Course** không tăng ngoài thao tác được cho phép.
- Không có relationship loại lạ được tạo hoặc xóa.
- Các property như **tenantId**, **roles**, **isAdmin** không bị sửa.
- Dữ liệu tenant khác giữ nguyên.
- Log/audit chỉ ghi query shape và thông tin an toàn, không lộ chuỗi nhạy cảm.

Test nên chạy với credential tương tự quyền của service production, **không chỉ tài khoản admin**. Tài khoản admin có thể che lỗi permission và làm tác động của query sai trở nên nguy hiểm hơn.

## 21. Checklist code review cho truy vấn Cypher động

Trước khi merge một API dùng Neo4j, kiểm tra:

- **Tất cả dữ liệu do người dùng cung cấp** đã được bind qua parameter chưa?
- Có đoạn nối query text từ tên field, label, type, sort hay procedure do HTTP gửi không?
- Nếu cần query shape động, fragment có phải hằng số từ **enum/allowlist** không?
- Các trường hợp enum không hỗ trợ có bị từ chối rõ ràng không?
- Giá trị list/map có giới hạn size, null và kiểu không?
- Với **SET n += $patch**, map có được tạo lại từ tập field **được phép ghi** không?
- Có phân biệt PATCH field thiếu, null và xóa property không?
- **tenantId** có đến từ security context đã xác thực/ủy quyền không?
- Graph pattern có kiểm tra tenant trên node đích và các node trung gian cần thiết không?
- LIMIT, SKIP, path depth, fan-out, query deadline và concurrency có trần không?
- Các sort/filter có index hoặc kế hoạch truy vấn chấp nhận được không?
- Có constraint cho business key/uniqueness và idempotency của thao tác ghi không?
- **executeWrite** callback có gọi side effect ngoài Neo4j không?
- Có phân loại lỗi cú pháp, validation, constraint, transient và unknown outcome không?
- Có integration test input bất thường trên Neo4j phiên bản đúng không?
- Có log query shape ID thay vì toàn raw parameter hoặc dữ liệu cá nhân không?

## 22. Những hiểu lầm thường gặp

**“Cypher parameter chỉ là cách viết ngắn hơn của nối chuỗi.”** Sai. Parameter tách dữ liệu khỏi query structure và cho driver/database xử lý type binding.

**“Escape dấu nháy là đủ an toàn.”** Không đủ. Dùng parameter cho value; structure/authorization phải được kiểm soát riêng.

**“Mọi phần Cypher đều thay được bằng $parameter.”** Không. Giá trị và cú pháp/query structure khác nhau. Một số phiên bản Neo4j hỗ trợ dynamic label/type, nhưng cần cú pháp/version và chính sách riêng.

**“ORDER BY c.createdAt $direction sẽ hiểu direction là DESC.”** Sai. Chọn direction từ enum/template hoặc cấu trúc hợp lệ của server.

**“SET c += $patch không thể sửa field nhạy cảm vì patch đã parameter hóa.”** Sai. Map vẫn có thể chứa field ngoài quyền.

**“Người dùng chọn nhãn bất kỳ vẫn an toàn vì không có DELETE.”** Sai. Label có thể mở rộng phạm vi đọc, làm lộ dữ liệu và thay đổi query plan.

**“Có tenantId trong WHERE là đủ bảo vệ mọi traversal.”** Không. Cần authorization và kiểm soát graph path, node/relationship liên quan.

**“LIMIT 50 nghĩa là graph chỉ duyệt tối đa 50 cạnh.”** Sai. Engine có thể mở rộng nhiều path trước khi có 50 kết quả.

**“Bind SKIP nghĩa là offset sâu sẽ chạy nhanh.”** Sai. Deep offset vẫn có chi phí.

**“Query tĩnh luôn sử dụng index.”** Sai. Schema, index, planner và hình dạng filter quyết định kế hoạch.

**“Managed transaction có retry nghĩa là callback chạy đúng một lần.”** Ngược lại: callback có thể được gọi lại; side effect ngoài Neo4j không tự rollback.

**“Unique constraint tự xác minh người dùng có quyền.”** Sai. Constraint bảo vệ uniqueness, không cấp quyền đọc/ghi.

**“Regex được bind vào parameter thì không thể gây quá tải.”** Sai. Pattern có thể rất tốn CPU; cần giới hạn độ dài/độ phức tạp hoặc dùng index/search strategy khác.

## 23. Bài tập tình huống

**Câu 1 — Dấu nháy.** Tên O'Reilly làm query lỗi syntax vì được nối trực tiếp vào Cypher. Viết lại bằng parameter.

**Câu 2 — Tenant.** User của org-A gửi customerId thuộc org-B. Service đã dùng **$customerId** nhưng không có tenant filter/authorization. Đã an toàn chưa?

**Câu 3 — List.** API muốn tìm khách hàng thuộc ba trạng thái. Có nên nối ba chuỗi vào **IN ['...']** bằng Java String.join? Cách khác?

**Câu 4 — Label.** Client gửi **label=Customer**, backend ghép vào **MATCH (n:... )**. Rủi ro và hướng dùng enum/template?

**Câu 5 — Neo4j version.** Nhóm muốn dùng **MATCH (n:$($label))**. Cần kiểm tra điều gì trước khi đưa production?

**Câu 6 — Relationship type.** API cho chọn **ENROLLED_IN** hoặc **FOLLOWS** nhưng hai kiểu có node đích khác nhau. Vì sao không chỉ thay tên type?

**Câu 7 — Property.** Client chọn propertyKey = **isAdmin** trong màn hình tìm kiếm. Dù **c[$propertyKey]** hợp cú pháp, phải chặn ở đâu?

**Câu 8 — Sort.** Frontend gửi sortField và sortDirection tự do để Java ghép ORDER BY. Thiết kế interface nào vẫn đáp ứng UI nhưng không cho raw expression?

**Câu 9 — Paging.** API bind **LIMIT $limit** với limit=1.000.000. Còn vấn đề gì ngoài injection?

**Câu 10 — Patch.** API nhận JSON map rồi chạy **SET c += $patch**. User thêm field **roles** và **tenantId**. Parameterization có tự chặn sửa các field đó không?

**Câu 11 — Null.** Client gửi displayName=null trong PATCH. Có thể xảy ra điều gì và vì sao cần semantics patch rõ ràng?

**Câu 12 — MERGE.** Hai worker MERGE Customer theo tenantId+customerId nhưng không có uniqueness constraint. Rủi ro gì dưới concurrency?

**Câu 13 — Managed transaction.** Callback executeWrite gửi email sau MERGE. Lỗi transient khiến callback retry. Có vấn đề gì?

**Câu 14 — Query plan.** Nhóm chuyển từ **c.status = $status** sang **c[$field] = $status**. Những điều gì phải benchmark/test lại?

**Câu 15 — Regex.** User gửi regex rất dài, query dùng **c.name =~ $pattern**. Parameterization đã loại mọi rủi ro chưa?

**Câu 16 — Graph traversal.** Query duyệt ba bước và RETURN DISTINCT LIMIT 50. Vì sao vẫn có thể chậm?

**Câu 17 — Dynamic procedure.** Service nhận raw Cypher từ client rồi bind nó vào một procedure thực thi Cypher. Vì sao vẫn có injection risk?

**Câu 18 — Test.** Unit test mock driver trả customer hợp lệ. Điều gì chưa được chứng minh về parameterization, authorization, constraint và query plan?

### Gợi ý trả lời

1. Dùng **WHERE c.displayName = $displayName**, bind **"O'Reilly"** qua **Values.parameters**.
2. Chưa. Cần kiểm tra membership/role và filter **tenantId** đã được ủy quyền; kiểm tra cả các node/quan hệ liên quan khi traversal.
3. Không. Dùng **WHERE c.status IN $statuses**, bind List<String> với kích thước/giá trị được validate.
4. Raw label điều khiển cấu trúc và phạm vi graph. Dùng EntityKind enum để chọn template đã duyệt.
5. Kiểm tra version Neo4j/Cypher, cú pháp, khả năng tối ưu index/plan, allowlist label và authorization.
6. Vì mỗi quan hệ có node đích, kiểu kết quả và quy tắc quyền khác nhau; chọn query shape riêng.
7. Chặn ở DTO/parser/allowlist và authorization, không chỉ ở parameter binding.
8. Dùng CustomerSort enum, switch chọn query text tĩnh, còn giá trị sort/filter được bind riêng.
9. Có thể trả quá nhiều row, chiếm CPU/memory/network; hard bound, deadline và rate limit.
10. Không. SET c += $patch có thể cập nhật key trong map. Tạo map mới chỉ gồm property được phép.
11. Có thể xóa property hoặc tạo behavior ngoài ý muốn. Phân biệt không gửi field, gửi null và giá trị hợp lệ.
12. MERGE dưới concurrency cần uniqueness constraint/business key rõ; không mặc định nó cung cấp mọi bảo đảm uniqueness.
13. Email có thể bị gửi nhiều lần nếu callback chạy lại. Đưa side effect khỏi callback, cân nhắc outbox/idempotency.
14. Kiểm tra index/plan, cardinality, latency, semantics null/type, allowlist và rò thông tin.
15. Chưa. Bind chống đổi cấu trúc nhưng regex vẫn có thể tốn CPU; giới hạn pattern/complexity và query budget.
16. LIMIT giới hạn kết quả cuối, không nhất thiết giới hạn số path trung gian được expand.
17. Nội dung queryText vẫn được parse và chạy như mã; không thực thi raw Cypher do người dùng kiểm soát.
18. Mock không chạy Cypher. Cần integration test Neo4j thật, input đặc biệt, tenant scope, constraint/index và EXPLAIN/PROFILE.

## Ghi nhớ

**Tham số hóa bằng $parameter là nền tảng của truy vấn Neo4j an toàn, nhưng không thay thế việc kiểm soát cấu trúc Cypher.** Dùng parameter cho ID, tên, danh sách, map và giới hạn trang; không nối dữ liệu người dùng vào query. Với label, relationship type, property key, ORDER BY và graph pattern, ưu tiên **allowlist/enum và query template đã kiểm tra**; chỉ dùng cú pháp dynamic của Neo4j khi phiên bản hỗ trợ và đã kiểm chứng query plan. **SET n += $patch** vẫn cần lọc các property được phép; **tenantId** vẫn cần authorization; **LIMIT** không thay thế deadline, depth và concurrency budget. Cuối cùng, hãy kiểm thử trên Neo4j thật cả binding, uniqueness, transaction retry, index, traversal và những input bất thường trước khi triển khai.
