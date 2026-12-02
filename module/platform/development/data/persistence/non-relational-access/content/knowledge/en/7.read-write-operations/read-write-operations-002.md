# Đọc theo khóa và biểu diễn trường hợp không tìm thấy

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java thực hiện các thao tác đọc/ghi trên nhiều kiểu lưu trữ NoSQL: MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph). Một thao tác cơ bản là **đọc theo khóa** (*lookup by key*): biết định danh của bản ghi hoặc thực thể và muốn nhận lại dữ liệu tương ứng.

Ví dụ API `GET /orders/{orderId}` phải xác định một đơn hàng có tồn tại trong phạm vi khách hàng hoặc tenant được phép truy cập hay không. Trong Java, không nên biến mọi tình huống không có dữ liệu thành cùng một giá trị `null`. Có ít nhất ba kết quả cần phân biệt:

1. **Tìm thấy (found):** bản ghi tồn tại và dữ liệu có thể được trả về, kể cả khi một số trường không bắt buộc đang thiếu.
2. **Không tìm thấy (not found):** thao tác đọc hoàn tất hợp lệ tại nguồn có thẩm quyền nhưng không có bản ghi khớp khóa và điều kiện truy cập.
3. **Chưa xác định được (read failure/unknown):** thao tác lỗi do timeout, không kết nối được, xác thực thất bại, không giải mã được dữ liệu hoặc có sự cố khác. Khi đó chưa thể kết luận bản ghi tồn tại hay không.

Mỗi driver có cách báo hiệu *không tìm thấy* khác nhau, còn ý nghĩa của kết quả phụ thuộc **kiểu khóa, mô hình dữ liệu, TTL, index, consistency, topology và cache**. Bài này tập trung thiết kế đường đọc đúng nghĩa và cách biểu diễn kết quả rõ ràng trong ứng dụng Java.

## 1. Đọc theo khóa khác gì với tìm kiếm?

**Đọc theo khóa** có đầu vào định danh được thiết kế để xác định trực tiếp một thực thể hoặc một nhóm dữ liệu nhỏ: MongoDB `_id`, Redis key, Cassandra partition/primary key hoặc property định danh đã lập chỉ mục trong Neo4j. **Tìm kiếm** có thể lọc theo nội dung, thời gian, trạng thái và trả về nhiều phần tử.

| Hệ | Định vị phổ biến cho lookup | Điều kiện để truy cập hiệu quả | Dấu hiệu không tìm thấy thường gặp |
| --- | --- | --- | --- |
| **MongoDB** | `_id` hoặc unique indexed field; có thể thêm điều kiện `tenantId` | Kiểu `_id` phải đúng (String, ObjectId, UUID/Binary...), query dùng index thích hợp | `find(...).first() == null` |
| **Redis** | Key theo quy ước, ví dụ `order:view:<tenant>:<id>` | Biết đúng key, kiểu dữ liệu và codec/serializer | `GET` trả null/nil khi key không tồn tại |
| **Cassandra** | Toàn bộ partition key, kèm clustering columns khi đọc một hàng | CQL `WHERE` khớp schema primary key và access pattern | `ResultSet.one() == null` nếu không có hàng |
| **Neo4j** | Property định danh ổn định của node; có index/constraint | Cypher `MATCH` theo ID nghiệp vụ và scope phù hợp | Truy vấn không trả record nào |

**Không có dữ liệu theo một điều kiện lọc** không luôn đồng nghĩa thực thể gốc không tồn tại. Ví dụ Cypher tìm “đơn hàng có ít nhất một mặt hàng” trả 0 record có thể do đơn hàng có tồn tại nhưng chưa có relationship `HAS_ITEM`. Tương tự, đọc Redis cache không có key chỉ chứng minh **cache miss**, không chứng minh dữ liệu chính đã bị xóa.

### 1.1. Một ví dụ xuyên suốt

Giả sử domain model Java:

~~~java
import java.time.Instant;
import java.util.UUID;

record OrderView(
    UUID orderId,
    String tenantId,
    String status,
    Instant createdAt
) {}
~~~

Mỗi phương án lưu trữ phải trả lời rõ:

- **Khóa:** `tenantId` và `orderId` được lưu dưới kiểu gì; điều kiện nào bảo vệ dữ liệu giữa các tenant?
- **Kết quả:** bản ghi nào xác định `OrderView` tồn tại, field nào được phép vắng mặt?
- **Lỗi:** thất bại đọc có trả exception, trạng thái lỗi riêng hay bị nhầm thành `Optional.empty()`?
- **Nguồn thẩm quyền:** dữ liệu được đọc từ kho chính hay chỉ là cache/projection có thể trễ?

Trong các ví dụ bên dưới, giả sử `orderId` là UUID nhưng được **lưu dạng chuỗi canonical** ở MongoDB và Neo4j, dùng UUID native ở Cassandra, và là thành phần chuỗi trong Redis key. Đó là quyết định minh họa, không phải yêu cầu chung; ứng dụng thật phải tuân theo biểu diễn dữ liệu đã triển khai.

## 2. Thiết kế khóa ổn định trước khi gọi driver

Một `getById` chỉ đúng nếu người gọi và nơi ghi thống nhất **quy tắc tạo khóa**. Ví dụ chuỗi `"a-b"` không thể tìm bản ghi đã lưu bằng BSON ObjectId hay Binary UUID chỉ nhờ cùng nội dung văn bản.

### 2.1. Chuẩn hóa định danh và scope

Trong API đa tenant, khóa logic thường là `(tenantId, orderId)`. `tenantId` nên lấy từ ngữ cảnh xác thực/ủy quyền đáng tin cậy, không chỉ tin trực tiếp vào query parameter từ client.

~~~java
record OrderKey(String tenantId, UUID orderId) {
    OrderKey {
        if (tenantId == null || tenantId.isBlank()) {
            throw new IllegalArgumentException("tenantId is required");
        }
        java.util.Objects.requireNonNull(orderId, "orderId");
    }
}
~~~

Một số lựa chọn vật lý:

| Kho | Ví dụ khóa vật lý | Lưu ý |
| --- | --- | --- |
| MongoDB | `_id = "f4e..."`, field `tenantId` | `_id` chỉ duy nhất trong collection; thêm tenant filter vào query để giới hạn quyền truy cập. Nếu `orderId` chỉ duy nhất trong tenant, có thể dùng compound unique index hoặc encoded compound ID. |
| Redis | `order:view:shop-a:f4e...` | Dùng quy ước tên, escape thành phần nếu có ký tự phân cách; giới hạn độ dài key và quy tắc TTL. |
| Cassandra | `PRIMARY KEY ((tenant_id, order_id))` | Phải cung cấp đủ hai phần của partition key; không mong đợi query hiệu quả khi chỉ biết `order_id`. |
| Neo4j | `(:Order {tenantId: "shop-a", id: "f4e..."})` | Index hoặc uniqueness constraint trên tổ hợp định danh; tránh phụ thuộc vào internal node ID có thể thay đổi. |

Những trường như email, số điện thoại hay mã đơn bên ngoài có thể thay đổi hoặc tái sử dụng. Nếu chúng được dùng làm khóa, cần xác định chính sách chuẩn hóa, tính duy nhất và migration. Đối với mã định danh public, hãy phân biệt **input sai định dạng** (có thể trả HTTP 400) với **khóa hợp lệ nhưng không tồn tại** (có thể trả HTTP 404).

### 2.2. Cần biết đầy đủ khóa hay chỉ một phần?

MongoDB có thể tìm bằng `_id`, Redis cần đúng key, Cassandra thường cần đủ partition key theo schema, còn Neo4j cần pattern property có chỉ mục phù hợp. Một câu hỏi `findByOrderId` trông giống nhau ở Java nhưng có thể cần cấu trúc dữ liệu khác ở từng hệ.

**Đọc đúng một hàng** và **đọc một phân vùng có nhiều hàng** là hai dạng API khác nhau trong Cassandra. Nếu partition key là `customerId` và clustering key là `createdAt`, query bằng `customerId` trả nhiều đơn hàng; nếu muốn đúng một đơn theo `orderId`, cần bảng truy cập theo order ID hoặc bổ sung khóa phù hợp với schema.

Không dùng `LIMIT 1` để che tình trạng nhiều bản ghi cùng khóa logic khi thực ra cần ràng buộc duy nhất. Tốt hơn là thiết kế key/constraint chính xác và có kiểm tra lỗi dữ liệu trùng trong những hệ hỗ trợ.

## 3. MongoDB: document không tồn tại và field không tồn tại

MongoDB Java Sync Driver có API `find(filter).first()`, trả `null` khi **không có document khớp filter**. Đây là một tình huống không tìm thấy hợp lệ; khác với lỗi kết nối hoặc lỗi server, vốn thường làm thao tác ném exception.

### 3.1. Đọc theo ID với MongoDB Java Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

import java.util.Optional;

// mongoOrders: MongoCollection<Document> đã được tạo từ MongoDatabase.
Optional<Document> findMongoOrder(
        MongoCollection<Document> mongoOrders, OrderKey key) {
    Document document = mongoOrders.find(
        Filters.and(
            Filters.eq("_id", key.orderId().toString()),
            Filters.eq("tenantId", key.tenantId())
        )
    ).first();

    return Optional.ofNullable(document);
}
~~~

Phương thức trả `Optional.empty()` nếu query chạy thành công nhưng không có document. Nếu lỗi mạng, xác thực hoặc server timeout, **để exception đi qua** đến tầng xử lý lỗi. Không dùng `catch (Exception e) { return Optional.empty(); }` vì sẽ biến sự cố hệ thống thành thông báo sai “đơn hàng không tồn tại”.

MongoDB mặc định có index trên `_id`. Khi query đồng thời `_id` và `tenantId`, database có thể dùng index `_id` để tìm ứng viên rồi kiểm tra tenant; vẫn cần xem `explain`/chi phí truy vấn với dữ liệu thực. Nếu ứng dụng dùng ObjectId hay Binary UUID cho `_id` thì phải đổi kiểu điều kiện `Filters.eq` tương ứng.

### 3.2. Document tìm thấy nhưng field thiếu

Xét hai document:

~~~javascript
// Document A: field couponCode không tồn tại.
{ _id: "order-1", tenantId: "shop-a", status: "NEW" }

// Document B: field couponCode tồn tại với BSON null.
{ _id: "order-2", tenantId: "shop-a", status: "NEW", couponCode: null }
~~~

`document.get("couponCode") == null` có thể đúng trong **cả hai trường hợp**. Muốn phân biệt field vắng mặt với field có `null`, dùng thêm `document.containsKey("couponCode")`. Còn để nhận biết document có tồn tại, trước hết phải xem **toàn bộ `document` có bằng `null` hay không**.

~~~java
Document doc = mongoOrders.find(Filters.eq("_id", id)).first();
if (doc == null) {
    // Không có document khớp khóa.
} else if (!doc.containsKey("couponCode")) {
    // Document có thật, field couponCode vắng mặt.
} else if (doc.get("couponCode") == null) {
    // Document có thật, field couponCode mang BSON null.
} else {
    // Document và field có giá trị.
}
~~~

Field bắt buộc bị thiếu hoặc sai kiểu là **lỗi dữ liệu/serialization** theo hợp đồng domain, không nên âm thầm biến thành “không có đơn hàng”. Ví dụ nếu `status` bắt buộc, việc `doc.getString("status")` trả `null` cần được xử lý theo quy tắc schema migration hoặc báo lỗi.

### 3.3. Projection và đọc có điều kiện

Nếu API chỉ cần `id`, `status` và `createdAt`, có thể dùng projection để giảm dữ liệu trả về:

~~~java
var doc = mongoOrders
    .find(Filters.and(
        Filters.eq("_id", key.orderId().toString()),
        Filters.eq("tenantId", key.tenantId())))
    .projection(com.mongodb.client.model.Projections.include(
        "_id", "status", "createdAt"))
    .first();
~~~

Document trả về không chứa field vì **projection đã loại bỏ field** không có nghĩa field đó không tồn tại trong database. Vì vậy DTO dùng cho lookup nên có hợp đồng rõ ràng theo danh sách field đã yêu cầu, tránh dùng mapper của full document cho một projection thiếu dữ liệu.

Trong replica set/sharded cluster, read preference, read concern và đường định tuyến có thể ảnh hưởng khả năng quan sát dữ liệu mới ghi. Một lookup không thấy document trên nguồn đọc có thể là kết quả **chưa nhìn thấy bản ghi mới** trong cấu hình cho phép đọc trễ. Đừng suy ngay thành “đã xóa vĩnh viễn”.

## 4. Redis: key không tồn tại khác cache miss, field thiếu và lỗi

Redis đặc biệt thích hợp cho đọc theo key khi API đã biết key. Tuy nhiên, một lệnh `GET` không biết gì về `OrderView` của Java; nó chỉ đọc giá trị String tại key rồi client giải mã.

### 4.1. `GET` với Lettuce

~~~java
import io.lettuce.core.api.StatefulRedisConnection;
import java.util.Optional;

Optional<String> findRedisString(
        StatefulRedisConnection<String, String> redis,
        String key) {
    String encoded = redis.sync().get(key);
    return Optional.ofNullable(encoded);
}
~~~

Giả sử tên key theo quy ước `order:view:shop-a:<uuid>` và codec String dùng UTF-8. Khi key không có hoặc đã hết TTL, Redis trả nil, client sync thông thường trả Java `null`. Nếu value lưu chuỗi literal `"null"`, kết quả là **String `"null"`**, không phải key vắng mặt. Nếu key đang chứa kiểu dữ liệu khác String, `GET` có thể báo lỗi kiểu dữ liệu (*WRONGTYPE*) thay vì trả null.

Nếu `GET` dùng cho **cache**, `Optional.empty()` chỉ là **cache miss**. Phải đọc nguồn dữ liệu có thẩm quyền trước khi đưa ra kết luận `NotFound` cho đơn hàng.

### 4.2. Redis Hash: phân biệt key và field

Với đơn hàng là Hash:

~~~text
HSET order:view:shop-a:123 status NEW total 123456
HGET order:view:shop-a:123 status   # "NEW"
HGET order:view:shop-a:123 coupon   # nil nếu field coupon vắng mặt
HGETALL order:view:shop-a:123      # map các field hiện có
~~~

`HGET` trả nil khi field không có, kể cả khi **toàn bộ key Hash không tồn tại**. Tương tự, `HGETALL` trả map rỗng nếu key vắng mặt; kiểm tra “map rỗng” phù hợp để nhận biết thiếu một projection bắt buộc nhưng không cho biết vì sao dữ liệu vắng mặt.

Không dùng `EXISTS key` rồi `GET key` với kỳ vọng hai lệnh luôn thấy cùng trạng thái: TTL, eviction hoặc ghi/xóa đồng thời có thể thay đổi key giữa hai request. Nếu thật sự cần chụp trạng thái nguyên tử của nhiều trường/key, phải dùng lệnh/phương thức có bảo đảm nguyên tử phù hợp với mô hình triển khai và Redis Cluster.

### 4.3. Quy ước value và negative cache

Nếu cache lưu JSON, hãy dùng một envelope hoặc hợp đồng codec rõ ràng:

~~~json
{
  "schemaVersion": 1,
  "orderId": "11111111-1111-1111-1111-111111111111",
  "status": "NEW",
  "createdAt": "2026-11-29T09:30:00Z"
}
~~~

Không nên cho rằng `GET` trả String không rỗng là một bản ghi hợp lệ. JSON lỗi, thiếu trường bắt buộc hoặc phiên bản schema không được reader hỗ trợ là **lỗi giải mã hoặc dữ liệu cache không hợp lệ**. Có thể bỏ entry cache hỏng và đọc lại nguồn chính, đồng thời ghi nhận metrics để điều tra.

**Negative caching** là kỹ thuật cache kết quả “không có bản ghi” trong thời gian ngắn để tránh lặp lại nhiều lookup tốn kém. Cần phân biệt rõ sentinel `NOT_FOUND` với payload dữ liệu thật bằng kiểu envelope hoặc namespace riêng; đặt TTL ngắn và xác định cách vô hiệu hóa khi bản ghi vừa được tạo. Nếu không, người dùng có thể nhận 404 trong vài giây sau khi đơn hàng được tạo thành công.

Các trường hợp `eviction`, replica Redis trễ hoặc cache được cập nhật không đồng bộ đều làm giá trị đọc có thể thiếu/cũ. Một lớp cache không có trách nhiệm đưa ra kết luận cuối cùng về sự tồn tại của bản ghi chính nếu hợp đồng hệ thống không trao quyền đó.

## 5. Cassandra: đọc bằng đủ partition key và kiểm tra hàng

Cassandra định hướng truy vấn theo **partition key và clustering columns**. Một lời gọi `SELECT` không biết đủ khóa có thể không được chấp nhận hoặc không đi vào đường đọc trực tiếp. Cần thiết kế schema theo lookup trước khi viết DAO.

### 5.1. Bảng theo khóa định danh

~~~sql
CREATE TABLE order_by_id (
    tenant_id  text,
    order_id   uuid,
    status     text,
    created_at timestamp,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Với composite partition key `(tenant_id, order_id)`, cặp giá trị xác định partition/hàng. Đường đọc:

~~~sql
SELECT tenant_id, order_id, status, created_at
FROM order_by_id
WHERE tenant_id = ?
  AND order_id = ?;
~~~

Không thể mặc định chỉ `WHERE order_id = ?` cũng tìm nhanh hàng trên toàn bảng, vì `order_id` chỉ là **một phần của composite partition key**. Nếu API tra cứu toàn hệ theo order ID, hãy điều chỉnh key hoặc có thêm bảng truy cập phù hợp; việc nhân bản theo access pattern cần chiến lược đồng bộ.

### 5.2. Java Driver: `Row == null`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;

// recent statement nên được prepare một lần ở tầng adapter.
final class CassandraOrderReader {
    private final CqlSession session;
    private final PreparedStatement findByKey;

    CassandraOrderReader(CqlSession session) {
        this.session = session;
        this.findByKey = session.prepare(
            "SELECT tenant_id, order_id, status, created_at " +
            "FROM order_by_id WHERE tenant_id = ? AND order_id = ?"
        );
    }

    Optional<OrderView> find(OrderKey key) {
        Row row = session.execute(
            findByKey.bind(key.tenantId(), key.orderId())
        ).one();
        if (row == null) return Optional.empty();

        String status = row.getString("status");
        if (status == null) {
            throw new IllegalStateException("Order status missing");
        }
        return Optional.of(new OrderView(
            row.getUuid("order_id"),
            row.getString("tenant_id"),
            status,
            row.getInstant("created_at")
        ));
    }
}
~~~

Ở đây `one() == null` là **không có hàng** trong kết quả hợp lệ. Khi `row` tồn tại nhưng `status` bị null, đó là lỗi dữ liệu theo ví dụ, **không phải không tìm thấy bản ghi**. Có thể dùng `row.isNull("field")` để phân biệt giá trị null trước khi gọi getter primitive.

Phương thức `session.execute(...)` có thể ném exception khi hết timeout, không đủ replica, không có quyền, lỗi protocol hoặc server trả lỗi. Không biến các lỗi này thành `Optional.empty()`. Đặc biệt, timeout đọc không cho phép khẳng định bản ghi không tồn tại.

### 5.3. Consistency, TTL và tombstone

Cassandra có consistency level của từng thao tác; lựa chọn mức đọc/ghi, replication factor và trạng thái replica quyết định mức bảo đảm nhìn thấy ghi mới. Nếu một lần đọc được thực hiện ở mức cho phép stale data, trạng thái “không tìm thấy” có thể phản ánh **bản sao chưa nhận ghi**. Với bất biến cần đọc sau ghi, phải thiết kế consistency theo yêu cầu, không chỉ tăng timeout.

TTL và xóa tạo trạng thái hết hiệu lực/tombstone. Khi dữ liệu hết TTL, kết quả SELECT có thể không còn hàng trong cách nhìn logic, dù dữ liệu vật lý chưa được compaction dọn ngay. Đó không phải lỗi driver. Nếu ứng dụng cần phân biệt “chưa từng tồn tại” với “đã bị xóa”, phải lưu **trạng thái nghiệp vụ/tombstone logic** ở nơi có thẩm quyền hoặc sự kiện xóa; SELECT không tự cho biết lịch sử tồn tại.

Với bảng có clustering columns, cần phân biệt query một partition trả nhiều hàng với query một hàng cụ thể. Sử dụng `one()` trên query có thể trả nhiều hàng sẽ lấy **một** hàng và che lỗi thiết kế nếu service muốn tra cứu một thực thể duy nhất.

## 6. Neo4j: không có record khác với node không có property

Trong Neo4j, ứng dụng thường dùng **khóa nghiệp vụ** trên property của node và Cypher `MATCH`. Không nên dùng internal node ID làm ID ổn định xuyên vòng đời dữ liệu. Để tránh trùng định danh theo tenant, có thể tạo uniqueness constraint theo phiên bản Neo4j đang dùng:

~~~cypher
CREATE CONSTRAINT order_tenant_id_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.id) IS UNIQUE;
~~~

### 6.1. Java Driver: kiểm tra có record trước khi đọc

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Values;
import java.util.Optional;
import java.util.UUID;

Optional<OrderView> findNeo4jOrder(
        Driver driver, OrderKey key) {
    try (var session = driver.session()) {
        return session.executeRead(tx -> {
            var result = tx.run(
                "MATCH (o:Order {tenantId: $tenantId, id: $orderId}) " +
                "RETURN o.id AS id, o.tenantId AS tenantId, " +
                "       o.status AS status, o.createdAt AS createdAt",
                Values.parameters(
                    "tenantId", key.tenantId(),
                    "orderId", key.orderId().toString()
                )
            );

            if (!result.hasNext()) {
                return Optional.<OrderView>empty();
            }
            var row = result.next();
            if (row.get("status").isNull()) {
                throw new IllegalStateException("Order status missing");
            }
            return Optional.of(new OrderView(
                UUID.fromString(row.get("id").asString()),
                row.get("tenantId").asString(),
                row.get("status").asString(),
                row.get("createdAt").asZonedDateTime().toInstant()
            ));
        });
    }
}
~~~

Ví dụ giả sử `o.createdAt` được lưu bằng kiểu Neo4j `datetime` có timezone/offset, tương thích với `asZonedDateTime()` của driver, và `driver` đã được khởi tạo. Nếu dữ liệu thực lưu thời gian bằng chuỗi hoặc số epoch, cần mapper khác. Đường đọc dùng `executeRead` có thể retry transaction do lỗi tạm thời theo chính sách driver; callback không nên có side effect bên ngoài.

`result.hasNext() == false` nghĩa là **query không trả record**. Ngược lại, query tìm thấy node nhưng property `status` vắng mặt vẫn trả record với value null; không biến thành `Optional.empty()` nếu status là field bắt buộc. Có thể dùng `single()` khi chắc chắn kết quả đúng một record, nhưng API này ném exception nếu kết quả không đúng cardinality mong đợi; kiểm tra `hasNext()` là cách rõ ràng để thể hiện trường hợp không tìm thấy.

### 6.2. Cẩn thận với pattern quan hệ

Ví dụ:

~~~cypher
MATCH (o:Order {id: $orderId})-[:HAS_ITEM]->(i:OrderItem)
RETURN o, collect(i) AS items;
~~~

Không có kết quả có thể do **đơn hàng không tồn tại** hoặc do **đơn hàng tồn tại nhưng không có relationship `HAS_ITEM`**. Nếu cần biểu diễn đơn hàng rỗng, bắt đầu từ node đơn hàng rồi dùng `OPTIONAL MATCH`:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
OPTIONAL MATCH (o)-[:HAS_ITEM]->(i:OrderItem)
RETURN o, collect(i) AS items;
~~~

Giờ query vẫn có thể trả node `o` kể cả khi danh sách `items` rỗng. Kết quả không còn record mới đủ để nhận biết thiếu node theo khóa. Cần kiểm tra cả index/constraint và điều kiện tenant ở điểm xuất phát; graph traversal có thể tốn kém nếu tìm không đúng điểm bắt đầu.

## 7. Biểu diễn kết quả trong kiến trúc Java

Mục tiêu của tầng repository là tách **sự tồn tại của bản ghi** khỏi **giá trị của từng field** và **lỗi kỹ thuật**. Một hợp đồng đơn giản:

~~~java
import java.util.Optional;

interface OrderReader {
    // Trả Optional.empty() chỉ khi lookup hoàn tất nhưng không có đơn.
    // Lỗi DB, decode, timeout... được báo bằng exception phù hợp.
    Optional<OrderView> findByKey(OrderKey key);
}
~~~

Trong service, chỉ map một kết quả lookup hoàn tất thành `Optional`:

~~~java
Optional<OrderView> order = reader.findByKey(key);
if (order.isEmpty()) {
    // Nhánh nghiệp vụ không tìm thấy.
} else {
    OrderView view = order.orElseThrow();
    // Có bản ghi; các field vẫn cần tuân theo hợp đồng DTO.
}
~~~

Với `Optional<OrderView>`, **không trả `Optional.of(null)`**; Java sẽ ném `NullPointerException`. `Optional.ofNullable(value)` chỉ phù hợp khi `null` từ driver mang đúng nghĩa “không có bản ghi”, không dùng để che field bắt buộc bị null hoặc lỗi decoder.

### 7.1. Khi nào `Optional` không đủ?

Nếu API phải phân biệt nhiều trạng thái nghiệp vụ, có thể dùng một **result type** rõ ràng hơn:

~~~java
sealed interface LookupResult<T>
    permits LookupResult.Found, LookupResult.NotFound {

    record Found<T>(T value) implements LookupResult<T> {
        public Found {
            java.util.Objects.requireNonNull(value);
        }
    }

    record NotFound<T>() implements LookupResult<T> {}
}
~~~

Khi lỗi hạ tầng xảy ra, có thể để exception chuyên biệt đi lên để xử lý ở **error boundary**, hoặc thiết kế thêm biến thể `Unavailable`/`Failure` nếu hợp đồng cần trả lỗi dưới dạng giá trị. Không dùng `NotFound` làm fallback mặc định của mọi exception vì sẽ phá khả năng giám sát và thử lại thao tác.

Trong lập trình reactive, cần kiểm tra quy ước của stack: một publisher **hoàn tất rỗng** có thể biểu diễn không tìm thấy, còn lỗi phải qua error channel. Không dùng operator bắt mọi lỗi rồi chuyển thành empty nếu API cần phân biệt “không có bản ghi” với “database đang gặp sự cố”.

### 7.2. Phân biệt bản ghi vắng mặt và dữ liệu sai định dạng

Một mapper có thể phân loại:

| Đầu vào từ driver | Kết quả Java | Ý nghĩa |
| --- | --- | --- |
| Không có document/row/record hoặc Redis nil tại **nguồn có thẩm quyền** | `Optional.empty()` hoặc `NotFound` | Lookup thành công, không có dữ liệu theo key |
| Có bản ghi với field tùy chọn thiếu | `Optional.of(DTO)` với field tùy chọn theo quy tắc | Bản ghi tồn tại |
| Có bản ghi nhưng thiếu field bắt buộc | Exception mapping/schema hoặc kết quả `InvalidData` riêng | Dữ liệu hỏng/không tương thích |
| Timeout, permission, handshake, connection lỗi | Exception kỹ thuật hoặc `Unavailable` | Chưa xác định bản ghi tồn tại hay không |
| Redis cache miss | Cache miss nội bộ; tiếp tục lookup nguồn chính | Chưa kết luận về bản ghi chính |

Nếu hệ thống cần diễn đạt “đã bị xóa” riêng, nên lưu trạng thái `DELETED` hoặc event xóa ở nguồn đáng tin cậy. `null` từ một truy vấn không cho biết bản ghi chưa từng tồn tại hay đã bị xóa trước đây.

## 8. Đưa kết quả lookup ra REST API

Trong HTTP API, `404 Not Found` thường phù hợp khi khóa hợp lệ nhưng **không có tài nguyên có thể truy cập** theo hợp đồng. `200 OK` phù hợp khi tìm thấy bản ghi; `204 No Content` không phải cách mặc định để nói “không có tài nguyên” ở một endpoint lấy đơn theo ID.

Ví dụ Spring Web MVC:

~~~java
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import java.util.UUID;

@RestController
final class OrderController {
    private final OrderReader reader;
    private final TenantContext tenantContext;

    OrderController(OrderReader reader, TenantContext tenantContext) {
        this.reader = reader;
        this.tenantContext = tenantContext;
    }

    @GetMapping("/orders/{orderId}")
    ResponseEntity<OrderView> getOrder(@PathVariable UUID orderId) {
        OrderKey key = new OrderKey(
            tenantContext.currentTenantId(), orderId
        );
        return reader.findByKey(key)
            .map(ResponseEntity::ok)
            .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
~~~

`TenantContext` ở đây là abstraction lấy tenant từ thông tin đã xác thực, không phải class có sẵn trong Spring; ứng dụng triển khai theo cơ chế authorization của mình. Khi chuỗi path không parse được thành UUID, Spring thường xử lý thành lỗi yêu cầu không hợp lệ, phù hợp với HTTP 400 theo cấu hình handler. Với exception database, hệ thống nên có error handler trả mã phù hợp như 503 cho tình huống tạm thời không thể phục vụ, thay vì để exception bị đổi thành 404.

### 8.1. Bảng ánh xạ tình huống sang hành vi API

| Tình huống | Hành vi có thể chọn | Giải thích |
| --- | --- | --- |
| Khóa có định dạng sai | `400 Bad Request` | Client phải sửa đầu vào |
| Khóa hợp lệ, lookup tại nguồn có thẩm quyền không thấy | `404 Not Found` | Không tìm thấy tài nguyên trong scope được phép |
| Tài nguyên đã bị xóa và API có chính sách lưu tombstone nghiệp vụ | `404` hoặc `410 Gone` theo hợp đồng | Chỉ chọn `410` khi **biết chắc** tài nguyên đã từng tồn tại và bị xóa |
| User chưa xác thực | `401 Unauthorized` | Cần xác thực theo hợp đồng bảo mật |
| User không có quyền | `403 Forbidden` hoặc `404` nếu muốn tránh tiết lộ sự tồn tại | Quyết định bảo mật nhất quán; không dùng khác biệt response để làm lộ tenant khác |
| Timeout hoặc datastore không sẵn sàng | `503 Service Unavailable` / mã 5xx thích hợp | Không kết luận “không tồn tại”; client có thể retry theo chính sách |
| Bản ghi có field bắt buộc hỏng | 5xx hoặc lỗi nội bộ được phân loại | Cần sửa dữ liệu/schema, không biến thành 404 |

Các mã HTTP trên là gợi ý thiết kế, cần thống nhất theo hợp đồng API hiện có. Nếu dữ liệu chỉ là projection hoặc cache, trạng thái miss tại chúng **không tự động** được dùng để tạo HTTP 404.

## 9. Đọc qua cache, projection và nhất quán cuối cùng

Một kiến trúc NoSQL thường phối hợp nhiều kho: MongoDB là nguồn chính lưu đơn hàng, Redis cache bản xem nhanh, Cassandra lưu bảng đọc theo customer và Neo4j phục vụ quan hệ. Ở đây, **“không tìm thấy” tại một kho không chứng minh toàn bộ hệ không có đơn**.

### 9.1. Quy trình cache-aside đúng nghĩa

~~~mermaid
flowchart TD
    A["GET /orders/{id}"] --> B["Redis GET cache key"]
    B --> C{"Cache hit hợp lệ?"}
    C -->|Có| D["Trả dữ liệu cache theo freshness policy"]
    C -->|Không| E["Đọc kho có thẩm quyền"]
    E --> F{"Nguồn chính trả gì?"}
    F -->|Tìm thấy| G["Ghi cache với TTL rồi trả bản ghi"]
    F -->|Không tìm thấy| H["Trả NotFound; có thể negative-cache ngắn hạn"]
    F -->|Lỗi / timeout| I["Báo lỗi; không suy thành NotFound"]
~~~

Pseudocode Java:

~~~java
Optional<OrderView> findOrderWithCache(OrderKey key) {
    try {
        Optional<OrderView> cached = cache.read(key);
        if (cached.isPresent()) return cached;
    } catch (CacheReadException ex) {
        // Chính sách best-effort: ghi metrics và tiếp tục đọc nguồn chính.
        metrics.cacheReadFailure();
    }

    // Chỉ nguồn chính được quyết định NotFound ở flow này.
    Optional<OrderView> source = orderSource.findByKey(key);

    if (source.isPresent()) {
        try {
            cache.write(key, source.orElseThrow(), CACHE_TTL);
        } catch (CacheWriteException ex) {
            metrics.cacheWriteFailure();
        }
    }
    return source;
}
~~~

Đây là pseudocode thể hiện chính sách, `cache`, `orderSource`, `metrics` và `CACHE_TTL` là abstraction của ứng dụng. Logic này **không tự giải quyết race condition**: bản ghi có thể bị xóa giữa lúc nguồn chính trả dữ liệu và cache ghi; cần TTL phù hợp, invalidation sau write, version hoặc cơ chế đồng bộ theo mức nhất quán được yêu cầu.

Nếu cache dùng negative entry, `cache.read` không thể chỉ trả `Optional<OrderView>` nếu cần phân biệt “cache chưa có key” với “cache đã biết NotFound”. Hãy dùng envelope/result riêng như `CacheHit<OrderView>`, `NegativeHit` và `CacheMiss`, với TTL và chính sách vô hiệu hóa rõ ràng.

### 9.2. Projection chưa cập nhật

Giả sử tạo đơn thành công ở MongoDB, sau đó sự kiện bất đồng bộ cập nhật Cassandra `orders_by_customer` và graph Neo4j. Trong vài giây, đọc Cassandra hoặc Neo4j có thể không thấy đơn mới; đó là **độ trễ của projection**.

Nếu API yêu cầu xác nhận đơn vừa tạo, nên đọc lại từ nguồn có thẩm quyền hoặc sử dụng cơ chế **read-your-writes** được thiết kế phù hợp. Nếu API công bố eventual consistency, có thể hiển thị trạng thái đang đồng bộ hoặc thông tin lần đồng bộ gần nhất. Không tự coi kết quả trống của projection là bằng chứng đơn hàng không tồn tại ở nguồn chính.

### 9.3. Read consistency ảnh hưởng độ tin cậy của NotFound

| Kho | Điểm cần kiểm tra khi đọc không thấy bản ghi |
| --- | --- |
| MongoDB | Read preference/read concern, primary/secondary, write concern và replication lag |
| Redis | TTL, eviction, cache invalidation, replica và khả năng cache được xây dựng lại |
| Cassandra | Consistency level, replication factor, trạng thái replica, TTL/tombstone và đường query theo partition key |
| Neo4j | Routing/read replica, transaction/bookmark khi cần đọc sau ghi và trạng thái projection graph |

Muốn đưa ra kết luận NotFound với bảo đảm mạnh, phải chứng minh nguồn đọc và mức nhất quán được cấu hình đáp ứng **hợp đồng nghiệp vụ cụ thể**. Không có một mức nhất quán chung tối ưu cho mọi đường đọc; danh sách gợi ý sản phẩm có thể chấp nhận trễ, còn kiểm tra quyền truy cập hoặc tồn kho thường cần chính sách chặt hơn.

## 10. Lỗi đọc, retry và quan sát vận hành

Thao tác đọc thường idempotent ở nghĩa không tạo thay đổi dữ liệu, nhưng retry vẫn tiêu tốn tài nguyên và có thể làm quá tải cluster đang gặp sự cố. Hãy phân loại exception, đặt **deadline**, giới hạn số lần retry, dùng backoff có jitter nếu phù hợp và tránh retry lỗi không thể phục hồi như thiếu quyền.

| Sự kiện | Có coi là NotFound? | Hành động hợp lý |
| --- | --- | --- |
| Query hoàn tất và không có record tại nguồn có thẩm quyền | Có, theo consistency contract | Trả result thiếu bản ghi |
| Timeout khi chờ response | Không | Phân loại lỗi tạm thời, retry có giới hạn/ghi metrics |
| Kết nối bị từ chối, cluster unavailable | Không | Phát hiện sự cố, circuit breaker nếu có, phản hồi lỗi dịch vụ |
| Lỗi auth/ACL | Không | Kiểm tra credential/permission, không retry vô hạn |
| Lỗi decode JSON/BSON/CQL/Bolt | Không | Ghi nhận dữ liệu/schema không tương thích, xử lý theo hợp đồng |
| Cache key đã hết TTL | Không, nếu cache không có thẩm quyền | Đọc lại nguồn chính, theo dõi cache hit/miss |
| Replica/secondary chưa có dữ liệu mới | Có thể thấy NotFound tạm thời | Xem mức nhất quán, routing và nhu cầu read-after-write |

Để phân tích hệ thống cần đo riêng:

- `lookup_found_total`: số lookup thành công, trả bản ghi.
- `lookup_not_found_total`: số lookup thành công nhưng không có bản ghi theo key.
- `lookup_error_total` với nhãn phân loại lỗi kỹ thuật; không gắn ID thô làm label metric vì cardinality rất cao.
- `lookup_latency` theo backend và operation, ưu tiên p95/p99.
- `cache_hit_total`, `cache_miss_total` và `cache_error_total` để không lẫn miss cache với NotFound nguồn chính.

Trong log, có thể ghi correlation ID, backend, operation và loại lỗi; **không log toàn bộ dữ liệu nhạy cảm** hoặc khóa tenant/order theo cách gây lộ thông tin. Trên đường request, log một lỗi nhiều lần ở các tầng có thể làm nhiễu; nên có một ranh giới chịu trách nhiệm ghi nhận phù hợp.

## 11. Kiểm thử thiết kế lookup

Một hàm `findByKey` cần kiểm thử cả **kết quả âm** và **lỗi thật** bằng driver/cấu hình tương ứng, không chỉ test nhánh happy path:

| Tình huống | Kết quả mong đợi |
| --- | --- |
| ID hợp lệ và tồn tại | `Found` / `Optional.of(view)`, field được map đúng |
| ID hợp lệ nhưng chưa từng tồn tại | `NotFound` / `Optional.empty()`, API 404 theo hợp đồng |
| ID tồn tại ở tenant A nhưng request thuộc tenant B | Không trả dữ liệu tenant A; status theo chính sách 403/404 |
| MongoDB document có field tùy chọn thiếu | Vẫn là Found với field tùy chọn xử lý đúng |
| Cassandra có Row nhưng `status` null sai schema | Báo lỗi dữ liệu, không trả NotFound |
| Redis key cache hết TTL | Chuyển đọc nguồn chính; không kết luận 404 từ cache miss |
| Neo4j Order có node nhưng không có `HAS_ITEM` | Trả Order với items rỗng nếu hợp đồng cho phép, dùng `OPTIONAL MATCH` |
| Mất kết nối hoặc timeout đến nguồn chính | Báo lỗi 5xx thích hợp; không trả `Optional.empty()` |
| Cache có payload sai version/codec | Không trả giá trị hỏng; báo lỗi hoặc bỏ entry rồi đọc nguồn chính |
| Tạo đơn rồi đọc ngay qua replica/projection | Quan sát mức nhất quán đã công bố, không giả định đồng bộ tức thời |
| Hai luồng tạo/xóa và GET đồng thời | Kết quả phù hợp chính sách; không trả dữ liệu tenant khác hoặc cache quá cũ vượt TTL |

Nên chạy test tích hợp với MongoDB replica set nếu sử dụng read preference/transaction, Redis Cluster nếu dùng hash slot, Cassandra nhiều replica nếu yêu cầu nhất quán và Neo4j topology phù hợp khi dùng routing/bookmark. Một test với database đơn lẻ chỉ kiểm tra một phần hành vi.

### 11.1. Ví dụ kiểm thử phân biệt missing và failure

~~~java
// Pseudocode unit test ở tầng repository; fake backend chỉ minh họa.
var key = new OrderKey("shop-a", orderId);

fakeBackend.returnNoRecord();
assert reader.findByKey(key).isEmpty();

fakeBackend.throwTimeout();
assertThrows(DataAccessTimeoutException.class,
             () -> reader.findByKey(key));
~~~

Điểm cần kiểm tra là **timeout không được chuyển thành empty**. Trong integration test, sử dụng exception thật của driver rồi map sang lỗi hệ thống phù hợp; ví dụ trên dùng tên kiểu test minh họa, không phải API có sẵn ở mọi stack.

## 12. Bài tập ứng dụng: API đọc đơn qua bốn kho

Hệ thống Java có MongoDB làm nguồn chính cho đơn hàng, Redis lưu cache theo key, Cassandra lưu bảng `order_by_id` để phục vụ một số truy vấn phân tán, còn Neo4j lưu quan hệ giữa Order, Customer và Item. API yêu cầu `GET /orders/{orderId}` hỗ trợ nhiều tenant.

Hãy thiết kế với các bước:

1. **Chọn định dạng khóa:** tạo kiểu `OrderKey`, quy định cách lưu UUID và tenant trong MongoDB, Redis, Cassandra và Neo4j.
2. **Viết bốn hàm lookup:** mỗi hàm trả rõ Found/NotFound và để lỗi kỹ thuật được nhận diện; làm rõ Redis chỉ là cache hay nguồn chính trong từng luồng.
3. **Thử các trường hợp field thiếu:** MongoDB thiếu `couponCode`, Cassandra thiếu `status`, Neo4j không có relationship `HAS_ITEM`; quyết định hành vi cho từng trường hợp.
4. **Thiết kế REST mapping:** ID sai định dạng, khóa không tồn tại, dữ liệu tenant khác, database timeout và schema hỏng phải được xử lý riêng.
5. **Thêm cache-aside:** chứng minh cache miss dẫn đến đọc MongoDB, có TTL, invalidation và xử lý negative cache khi tạo đơn mới.
6. **Kiểm thử eventual consistency:** giả lập sự kiện cập nhật Cassandra/Neo4j đến chậm và xác định API nào được phép trả trạng thái chưa đồng bộ.

Kết quả cần đánh giá bằng tính đúng đắn của dữ liệu và **nghĩa của việc không tìm thấy**, không chỉ bằng số lượng request thành công. Một API trả 404 ngay khi Redis bị timeout có vẻ “nhanh” nhưng đã trộn lỗi hạ tầng với kết luận nghiệp vụ sai.

## 13. Nguyên tắc ghi nhớ

Đọc theo khóa là thao tác đơn giản về cú pháp, nhưng tính đúng đắn phụ thuộc vào **mô hình định danh, nguồn đọc, schema và khả năng quan sát dữ liệu**. MongoDB trả `null` khi `first()` không thấy document; Redis trả nil khi key hoặc hash field không tồn tại; Cassandra trả không có `Row` khi query không có hàng; Neo4j trả không có `Record` khi `MATCH` không khớp. **Không có bản ghi**, **bản ghi thiếu field**, **cache miss** và **lỗi đọc** là các tình huống khác nhau.

Trong Java, hãy biểu diễn NotFound rõ ràng bằng `Optional` hoặc result type chuyên biệt, để timeout/exception theo đường xử lý lỗi, xác định tenant và ID từ nguồn tin cậy, và chỉ chuyển thành HTTP 404 khi có bằng chứng phù hợp từ nguồn có thẩm quyền. Cách làm này giúp các hệ MongoDB, Redis, Cassandra và Neo4j phục vụ API nhất quán về mặt nghiệp vụ ngay cả khi dữ liệu được cache, nhân bản hoặc đồng bộ bất đồng bộ.
