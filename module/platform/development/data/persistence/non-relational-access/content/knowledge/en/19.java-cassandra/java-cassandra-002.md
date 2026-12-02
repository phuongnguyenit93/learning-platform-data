# SimpleStatement, PreparedStatement và BoundStatement

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j theo đặc điểm của từng mô hình dữ liệu. Với Cassandra, việc chọn driver và gửi CQL không chỉ là chuyển câu SQL quen thuộc sang một chuỗi ký tự: **truy vấn phải phù hợp partition key, kiểu dữ liệu CQL, consistency level và cách phân phối yêu cầu giữa các node**.

Chương **Java và Cassandra** tập trung vào ba khái niệm của **Java Driver 4.x**:

- **`SimpleStatement`**: một câu CQL gửi trực tiếp, thích hợp cho truy vấn một lần hoặc hiếm khi lặp.
- **`PreparedStatement`**: dạng truy vấn đã được Cassandra phân tích và có metadata về các tham số; tạo một lần, tái sử dụng cho cùng hình dạng truy vấn.
- **`BoundStatement`**: câu lệnh **có thể thực thi** sau khi gắn các giá trị cụ thể vào `PreparedStatement`.

Giả sử API `GET /orders/{id}` phải đọc đơn hàng theo `(tenantId, orderId)`. Khi có nhiều request đồng thời, ứng dụng cần tránh ghép string CQL từ input, bind đúng UUID/Decimal/Instant, không tạo `PREPARE` mới liên tục và hiểu vì sao một lệnh timeout **không tự chứng minh đã thất bại**.

Bài viết sử dụng các package `com.datastax.oss.driver.api.*` của **Apache Cassandra Java Driver 4.x**. Tên artifact, phiên bản tương thích, topology và behavior cụ thể cần đối chiếu với bộ driver/server đang triển khai; không giả định một phiên bản Cassandra mới có mọi tùy chọn của phiên bản khác.

## 1. Mô hình tư duy: CQL, driver và coordinator

Một request Java thường đi qua các bước:

~~~text
HTTP / Application Service
          |
          v
       CqlSession
          |
          +-- SimpleStatement (CQL string + values)
          |
          +-- PreparedStatement -- bind(values) --> BoundStatement
          |
          v
Driver chọn coordinator theo routing metadata,
load balancing policy, topology và tình trạng node
          |
          v
Cassandra coordinator -> replicas của partition
          |
          v
Rows / Applied result / Exception / Timeout
~~~

Cassandra không hỗ trợ join tùy ý như một relational DBMS. Một câu CQL chạy “đúng cú pháp” không có nghĩa truy vấn tối ưu hoặc có thể được thực hiện hiệu quả trên cả cluster. Thiết kế **partition key và bảng theo access pattern** quan trọng hơn việc chọn `SimpleStatement` hay `PreparedStatement`.

### 1.1. Ba đối tượng có vai trò khác nhau

| Đối tượng | Chứa gì? | Gửi trực tiếp cho `execute`? | Vòng đời điển hình |
| --- | --- | --- | --- |
| **`SimpleStatement`** | CQL + giá trị và execution options | Có | Tạo khi cần với truy vấn hiếm lặp |
| **`PreparedStatement`** | Query được chuẩn bị, ID, metadata của bind variables và kết quả | **Không**: trước tiên cần `bind` | Giữ lâu cùng session/repository |
| **`BoundStatement`** | Tham chiếu prepared query + giá trị đã bind + execution options | Có | Tạo riêng cho mỗi request/operation |

Điểm dễ nhầm: `PreparedStatement` **không** phải “một statement đã có giá trị”. Nó giống mẫu truy vấn; `BoundStatement` mới chứa giá trị cụ thể của request.

### 1.2. Không lấy “giảm round trip” làm lời giải cho sai partition

Một prepared query với `WHERE tenant_id = ? AND order_id = ?` có thể giúp driver biết partition để routing, nếu metadata/partition key đầy đủ. Nhưng câu `SELECT * FROM orders WHERE status = ?` trên bảng không thiết kế cho truy cập theo status vẫn không trở nên hiệu quả chỉ vì đã PREPARE. Muốn tìm theo status, thường cần **bảng phục vụ chính truy vấn**, index được đánh giá phù hợp hoặc projection riêng.

## 2. Mô hình dữ liệu sử dụng xuyên suốt bài

Giả sử một microservice quản lý đơn hàng có một bảng đọc theo khóa:

~~~sql
CREATE KEYSPACE IF NOT EXISTS commerce
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'dc1': 3
};

CREATE TABLE IF NOT EXISTS commerce.orders_by_id (
    tenant_id  text,
    order_id   uuid,
    customer_id uuid,
    status     text,
    total      decimal,
    updated_at timestamp,
    version    bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Ví dụ `dc1` và replication factor 3 **không phải cấu hình mặc định nên áp dụng nguyên xi**: tên datacenter, số node, số bản sao, rack/AZ và consistency level phải khớp với topology thực tế. CQL `CREATE` ở đây để hiểu schema; các thay đổi schema trên production cần migration được phê duyệt.

Trong bảng này:

- Partition key là **cặp `(tenant_id, order_id)`**. Hai giá trị cùng xác định vị trí lưu một đơn hàng; lệnh tìm theo khóa phải cung cấp **cả hai**.
- `customer_id`, `status`, `total` và `updated_at` là dữ liệu của đơn hàng; **không** tự trở thành các cột được query độc lập hiệu quả.
- `total decimal` ánh xạ thuận tiện sang `java.math.BigDecimal`; `updated_at timestamp` sang `java.time.Instant`; `order_id uuid` sang `java.util.UUID`.
- `version bigint` dùng minh họa optimistic concurrency; Cassandra không tự quản lý version của hàng giống JPA `@Version`.

Đọc theo khóa:

~~~sql
SELECT tenant_id, order_id, customer_id, status,
       total, updated_at, version
FROM commerce.orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Một câu `SELECT ... WHERE tenant_id = ?` **không** cung cấp đầy đủ partition key của bảng này; không tự cho rằng Cassandra có thể tìm tất cả đơn theo tenant mà không đánh đổi. Để liệt kê đơn theo khách, thông thường phải thiết kế **bảng khác theo mẫu truy cập** (ví dụ `orders_by_customer_month`) và quy trình đồng bộ.

### 2.1. Chú ý kiểu dữ liệu ngay từ lúc định nghĩa bảng

| CQL type | Java Driver 4.x thường dùng | Ghi chú |
| --- | --- | --- |
| `text` / `varchar` | `String` | UTF-8; validate ID và độ dài theo nghiệp vụ |
| `uuid` | `UUID` | Không biến UUID thành text tùy tiện trong CQL |
| `bigint` | `long` / `Long` | Phân biệt Int64 với `int` (CQL int là 32-bit) |
| `int` | `int` / `Integer` | Giới hạn -2^31..2^31-1 |
| `decimal` | `BigDecimal` | Giữ scale/precision theo hợp đồng tiền |
| `timestamp` | `Instant` | Thời điểm UTC; hiển thị timezone ở biên ứng dụng |
| `boolean` | `boolean` / `Boolean` | Cần xử lý `null` nếu column không có |
| `blob` | `ByteBuffer` | Bộ đệm phải được quản lý an toàn, tránh mutation ngoài ý muốn |
| `list<text>` | `List<String>` với generic type phù hợp | Không dùng collection không giới hạn để giả lập một log lớn |
| `map<text,text>` | `Map<String,String>` | Collection/UDT cần mã hóa/giải mã theo driver codec |

Mapping thực tế có thể cần `TypeCodec` tùy biến hoặc chính sách serialization nếu dữ liệu không thuộc loại mặc định. Tránh dùng `double` cho money rồi kỳ vọng Decimal CQL có cùng độ chính xác.

## 3. Tạo và quản lý `CqlSession`

`CqlSession` là điểm vào để gửi statement, chuẩn bị query và quản lý kết nối, metadata topology, load balancing và các driver resources. Nên **tạo session một lần theo vòng đời ứng dụng**, không tạo mới trong mỗi repository method hoặc mỗi HTTP request.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import java.net.InetSocketAddress;

public class SessionExample {
    public static void main(String[] args) {
        try (CqlSession session = CqlSession.builder()
                .addContactPoint(
                    new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("dc1")
                .withKeyspace("commerce")
                .build()) {
            System.out.println(
                session.execute("SELECT release_version FROM system.local")
                    .one().getString("release_version"));
        }
    }
}
~~~

Đây là **ví dụ chạy cục bộ** với Cassandra đã có keyspace và datacenter `dc1`. Khi dùng cluster production:

> **Lưu ý cho môi trường một node:** keyspace ví dụ đang có replication factor 3, vì vậy một node đơn lẻ có thể không đáp ứng `LOCAL_QUORUM` trong các ví dụ phía sau. Hãy dùng cluster test đủ replica hoặc một keyspace **riêng cho lab** với replication phù hợp; không suy rằng một kết nối thành công chứng minh mọi consistency level đều sẵn sàng.

- Cấu hình **contact points** và **local datacenter** đúng với server, không tùy ý lấy một địa chỉ từ môi trường khác.
- Quản lý authentication/TLS/certificates/secrets theo chính sách; không đặt mật khẩu trong code hoặc bản ghi log.
- Dùng timeout, pool, request concurrency, execution profiles và telemetry theo workload.
- Đóng session khi ứng dụng dừng; **không** đóng khi kết thúc một request HTTP.
- Không giả định `withKeyspace("commerce")` sẽ tự tạo keyspace; schema là trách nhiệm migration.

Nếu kết nối thất bại, đó là lỗi hạ tầng/cấu hình, không được chuyển thành `Optional.empty()` như thể order không tồn tại.

### 3.1. CqlSession có thể dùng đồng thời

Session được thiết kế để phục vụ nhiều request đồng thời. Một `PreparedStatement` giữ ở adapter có thể được chia sẻ; **mỗi request tạo `BoundStatement` riêng** với values của chính request. Không có lý do cần tạo một session mới chỉ để tránh hai thread cùng bind values.

### 3.2. Sync và async là hai lối vào

~~~java
ResultSet result = session.execute(statement);

CompletionStage<AsyncResultSet> stage =
    session.executeAsync(statement);
~~~

Ở đường sync, thread gọi thường phải chờ kết quả và driver có thể fetch thêm trang trong khi lặp. Ở đường async, kết quả đầu là `CompletionStage<AsyncResultSet>`; fetch page tiếp theo phải được điều phối bằng API async. Không gọi `join()` ngay trong mọi callback chỉ để chuyển async thành blocking khi chưa đánh giá thread model.

## 4. `SimpleStatement`: CQL gửi trực tiếp

`SimpleStatement` hữu ích cho truy vấn **ít lặp**, câu CQL dùng để kiểm tra deployment/schema hoặc câu truy vấn đơn giản chạy một lần. Ví dụ:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;

SimpleStatement check = SimpleStatement.newInstance(
    "SELECT release_version FROM system.local");

var row = session.execute(check).one();
if (row != null) {
    System.out.println(row.getString("release_version"));
}
~~~

Với simple statement, server **parse query string mỗi lần thực thi**; không có prepared query ID được tái sử dụng theo cách của `BoundStatement`. Vì thế các truy vấn nghiệp vụ thường xuyên nên chuyển sang prepared.

### 4.1. SimpleStatement vẫn có bind markers

Không cần nội suy giá trị trực tiếp vào CQL:

~~~java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.util.UUID;

String tenantId = "shop-a";
UUID orderId = UUID.fromString(
    "5cb6dd3d-6fe1-4bf4-92cd-141addf097b9");

SimpleStatement query = SimpleStatement.builder(
        "SELECT status, total, updated_at FROM commerce.orders_by_id "
      + "WHERE tenant_id = ? AND order_id = ?")
    .addPositionalValues(tenantId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setIdempotence(true)
    .build();

var resultSet = session.execute(query);
var found = resultSet.one();
~~~

`addPositionalValues(...)` truyền values riêng biệt với CQL text. Java driver phải **suy luận CQL type từ Java type** cho SimpleStatement, vì không có metadata variable từ PREPARE; có thể gặp nhập nhằng với numeric types, NULL hoặc collection types. **PreparedStatement** thích hợp hơn khi query lặp và cần bind theo type chính xác.

### 4.2. Named markers ở SimpleStatement

~~~java
SimpleStatement query = SimpleStatement.builder(
        "SELECT status FROM commerce.orders_by_id "
      + "WHERE tenant_id = :tenant AND order_id = :oid")
    .addNamedValue("tenant", tenantId)
    .addNamedValue("oid", orderId)
    .build();
~~~

Các marker `:tenant` và `:oid` là **giá trị**, không phải identifier/column/table name. Nếu client được phép chọn tên bảng động, không thể thay `FROM :table` rồi mong driver bind như giá trị; identifier phải nằm trong một **allowlist cấu hình đáng tin cậy**, không nối trực tiếp input.

### 4.3. Không ghép string input vào CQL

~~~java
// Không làm thế này:
String cql = "SELECT * FROM commerce.orders_by_id "
    + "WHERE tenant_id = '" + tenantFromRequest + "'";
~~~

Ngay cả khi Cassandra có giới hạn cú pháp/truy vấn khác SQL, việc nối input vào query vẫn tạo rủi ro **CQL injection, lỗi quoting, sai kiểu và hành vi truy vấn ngoài ý định**. Chỉ biến đổi **giá trị** qua bind markers; các phần cố định như tên bảng/cột và hướng sort phải do application kiểm soát.

### 4.4. Khi nào SimpleStatement là lựa chọn hợp lý?

- Một lệnh kiểm tra `SELECT release_version FROM system.local` phục vụ health/admin có kiểm soát.
- Thao tác schema/migration ít lặp và được tạo từ nguồn cấu hình đáng tin cậy; không cho HTTP client gửi CQL tùy ý.
- Truy vấn thực sự chỉ chạy một lần, overhead `PREPARE` không mang lại lợi ích rõ rệt.
- Một thử nghiệm có kiểm soát để so sánh với prepared execution.

Không biến mọi truy vấn runtime thành SimpleStatement vì “ngắn code hơn”: lợi ích về parsing, routing metadata và kiểm tra kiểu của prepared có thể mất đi.

## 5. `PreparedStatement`: chuẩn bị một hình dạng CQL để tái sử dụng

Driver gửi `PREPARE` cho CQL, Cassandra parse và lưu thông tin cần thiết cho lần chạy tiếp theo. Server trả **prepared statement ID và metadata**. Các lần chạy sau dùng ID + bound values thay vì gửi lại/parse toàn bộ truy vấn theo cách của SimpleStatement.

~~~text
Khởi tạo adapter:
Java             Driver              Cassandra
  | prepare(CQL)   |                     |
  |--------------->| PREPARE CQL         |
  |                |-------------------->|
  |                |   ID + metadata     |
  |<---------------|<--------------------|

Mỗi request:
  | bind(values) -> BoundStatement        |
  | execute(bound)| EXECUTE ID + values  |
  |--------------->|-------------------->|
  |       rows / outcome                 |
  |<-------------------------------------|
~~~

### 5.1. Cấu trúc cơ bản

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement selectById = session.prepare(
    "SELECT tenant_id, order_id, customer_id, status, total, "
  + "updated_at, version FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement bound = selectById.bind(tenantId, orderId);
var row = session.execute(bound).one();
~~~

**Không** gửi `PreparedStatement` trực tiếp tới `session.execute`; phải tạo `BoundStatement`. `selectById` an toàn để giữ lâu trong component và dùng cho nhiều tenant/order khác nhau với **mỗi lần bind values riêng**.

### 5.2. Tái sử dụng theo query shape

Nên chuẩn bị mỗi câu CQL ổn định **một lần khi khởi tạo adapter**, hoặc cache theo số lượng query shapes được kiểm soát:

~~~java
final class OrderDao {
    private final CqlSession session;
    private final PreparedStatement selectById;

    OrderDao(CqlSession session) {
        this.session = session;
        this.selectById = session.prepare(
            "SELECT status, total, version FROM commerce.orders_by_id "
          + "WHERE tenant_id = ? AND order_id = ?");
    }

    String status(String tenant, UUID id) {
        var row = session.execute(selectById.bind(tenant, id)).one();
        return row == null ? null : row.getString("status");
    }
}
~~~

Java Driver 4.x **có cache prepared statements** trong session, nhưng không nên gọi `session.prepare(...)` ở mọi request nếu query là hằng số: vẫn có overhead kiểm tra cache và quản lý vòng đời. Nếu mỗi request sinh một CQL text khác nhau (ví dụ nội suy ID vào string), số prepared query IDs tăng vô hạn; **không có cache nào cứu được một thiết kế query shapes không giới hạn**.

### 5.3. Metadata là lợi thế, không chỉ hiệu năng parse

Prepared result thường cho driver biết:

1. **CQL types của bind variables**: ví dụ `order_id uuid` hoặc `total decimal`.
2. **Result metadata**: hỗ trợ đọc đúng cột/kiểu trả về và giảm payload metadata ở những đường hỗ trợ.
3. **Các cột thuộc partition key**: khi bind đầy đủ, driver có thể tính routing key để token-aware load balancing chọn coordinator gần replicas thích hợp.

Tuy nhiên prepared statement **không tự khắc phục hot partition**, thiếu partition key, câu query cần lọc toàn cluster hoặc consistency level chọn sai. Các optimization còn tùy server/driver/protocol.

### 5.4. Cache và `UNPREPARED` sau node restart

Prepared query ID được server cache theo node; không phải mọi node luôn giữ state giống nhau sau restart/election/topology change. Driver có cơ chế **chuẩn bị lại** khi coordinator báo `UNPREPARED`, hoặc khi node quay lại theo cấu hình.

Do đó:

- Không gửi `PREPARE` lại bằng tay trước mọi câu execute để phòng `UNPREPARED`.
- Không viết vòng retry vô hạn khi server có lỗi chuẩn bị; cần timeout/metric phù hợp.
- Một schema migration có thể làm query đã prepare không còn hợp lệ; cập nhật CQL và kiểm thử tính tương thích ở đường triển khai.
- Nên **liệt kê các cột SELECT cần thiết**, hạn chế `SELECT *` ở prepared query khi schema thay đổi, đặc biệt với Cassandra/driver protocol cũ có vấn đề result metadata.

## 6. `BoundStatement`: bind giá trị theo đúng kiểu CQL

`BoundStatement` là câu thực thi cụ thể. Với Java Driver 4.x, các statement implementations **immutable**: setter trả về **instance mới**, không sửa trực tiếp biến cũ.

~~~java
BoundStatement bound = selectById.bind();

// SAI: bỏ qua giá trị trả về, bound vẫn chưa nhận những giá trị này.
bound.setString(0, tenantId);
bound.setUuid(1, orderId);

// ĐÚNG: gán lại kết quả trả về.
bound = bound.setString(0, tenantId)
             .setUuid(1, orderId);
~~~

Trong code thực tế, ưu tiên cách ngắn:

~~~java
BoundStatement bound = selectById.bind(tenantId, orderId);
~~~

Hoặc dùng builder khi nhiều options:

~~~java
BoundStatement bound = selectById.boundStatementBuilder()
    .setString(0, tenantId)
    .setUuid(1, orderId)
    .setPageSize(100)
    .setIdempotence(true)
    .build();
~~~

Phân biệt tên method: **statement immutable** có setter như `setIdempotent(true)` trả instance mới; **statement builders** thường dùng `setIdempotence(true)`. Đừng sao chép method của builder lên statement mà không kiểm tra đúng API.

### 6.1. Bind theo tên và theo vị trí

Positional markers:

~~~java
PreparedStatement ps = session.prepare(
    "SELECT status FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement b = ps.bind()
    .setString(0, tenantId)
    .setUuid(1, orderId);
~~~

Named markers:

~~~java
PreparedStatement named = session.prepare(
    "SELECT status FROM commerce.orders_by_id "
  + "WHERE tenant_id = :tenant AND order_id = :oid");

BoundStatement b = named.bind()
    .setString("tenant", tenantId)
    .setUuid("oid", orderId);
~~~

Named markers thường rõ nghĩa khi query có nhiều điều kiện cùng kiểu. Với anonymous `?`, Cassandra có thể gán tên tham số theo cột trong metadata; nhưng khi **cùng một cột xuất hiện nhiều lần** như `created_at >= ? AND created_at < ?`, gọi setter theo tên cột trở nên mơ hồ. Khi đó dùng **vị trí** hoặc **named markers khác nhau**.

### 6.2. Bind theo loại, không chuyển tất cả thành String

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement insert = session.prepare(
    "INSERT INTO commerce.orders_by_id "
  + "(tenant_id, order_id, customer_id, status, total, "
  + "updated_at, version) VALUES (?, ?, ?, ?, ?, ?, ?)");

BoundStatement write = insert.bind(
    "shop-a",
    UUID.fromString("5cb6dd3d-6fe1-4bf4-92cd-141addf097b9"),
    UUID.fromString("3b8d0992-5bb6-4c86-b6d4-57ee2b3d6350"),
    "NEW",
    new BigDecimal("125000.00"),
    Instant.now(),
    1L
);

session.execute(write);
~~~

Giữ đúng `BigDecimal` cho CQL `decimal`, `Instant` cho timestamp và `UUID` cho UUID. Với command ghi dữ liệu quan trọng, cần bảo đảm `tenantId` được xác thực, `orderId` ổn định qua retry và **không tạo UUID mới khi lệnh trước chưa rõ kết quả**.

Nếu muốn tránh lệ thuộc vào thứ tự tham số của `bind(Object...)`, builder có các setter theo đúng loại:

~~~java
BoundStatement typedWrite = insert.boundStatementBuilder()
    .setString(0, tenantId)
    .setUuid(1, orderId)
    .setUuid(2, customerId)
    .setString(3, "NEW")
    .setBigDecimal(4, new BigDecimal("125000.00"))
    .setInstant(5, Instant.now())
    .setLong(6, 1L)
    .build();

session.execute(typedWrite);
~~~

Hai đoạn insert là **hai cách thay thế nhau để minh họa**, không được chạy cả hai cho cùng đơn như hai command nghiệp vụ nếu không có idempotency contract.

## 7. `null` và `UNSET`: hai ý định ghi rất khác nhau

Trong Cassandra, **ghi một cột bằng `null` có thể tạo tombstone**, biểu diễn dữ liệu bị xóa; còn **UNSET** trong một prepared/bound statement (với protocol và server hỗ trợ) nghĩa là **bỏ qua assignment tương ứng**, không cập nhật cột đó.

Ví dụ giả sử chỉ muốn sửa `status` nhưng giữ `updated_at` hiện có:

~~~sql
UPDATE commerce.orders_by_id
SET status = ?, updated_at = ?
WHERE tenant_id = ? AND order_id = ?;
~~~

Java:

~~~java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

PreparedStatement update = session.prepare(
    "UPDATE commerce.orders_by_id "
  + "SET status = ?, updated_at = ? "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement keepTimestamp = update.bind()
    .setString(0, "PACKING")
    .unset(1) // KHÔNG ghi lại updated_at.
    .setString(2, tenantId)
    .setUuid(3, orderId);

session.execute(keepTimestamp);
~~~

Trong Cassandra/driver version hỗ trợ UNSET, Cassandra bỏ qua cột `updated_at` khi thực thi update. **Không thay `unset(1)` bằng `setToNull(1)`** nếu nghiệp vụ là “không sửa thời gian”. Ghi `null` và xóa có thể tạo tombstone, tăng chi phí đọc/compaction và ảnh hưởng vòng đời dữ liệu.

### 7.1. Bảng so sánh

| Trường hợp Java | Ngữ nghĩa mong muốn | Hành vi cần hiểu |
| --- | --- | --- |
| `setString(i, "PACKING")` | Gán giá trị | Ghi cột theo giá trị được bind |
| `setToNull(i)` | Xóa/đặt giá trị null theo CQL | Có thể sinh tombstone |
| `unset(i)` | Bỏ qua assignment đã đánh dấu | Không thay cột, khi protocol/server hỗ trợ |
| Không bind marker bắt buộc | Không có một statement hợp lệ hoặc có UNSET tùy cách tạo/protocol | Không dựa vào giá trị mặc định không kiểm soát |

Với cột **primary key** hoặc marker trong điều kiện bắt buộc, không dùng `null`/`unset` như thể Cassandra có thể query một partition thiếu khóa. Với những column đồng thời xuất hiện trong `IF`/`WHERE`, quy tắc UNSET có các giới hạn riêng; cần validate input và query trước khi gửi.

### 7.2. DTO PATCH phải biểu diễn rõ ý định

Một REST PATCH có thể có ba tình huống:

~~~json
{}
~~~

Không gửi field `shippingNote`: **giữ nguyên**.

~~~json
{"shippingNote": null}
~~~

Gửi `null`: có thể là **yêu cầu xóa field** (nếu API quy định như vậy).

~~~json
{"shippingNote": "Giao sau 18h"}
~~~

Gửi chuỗi: **đặt giá trị mới**.

Nếu Java map cả “vắng mặt” và “có mặt nhưng null” thành một getter nullable, adapter không biết nên `UNSET` hay `setToNull`. Cần mô hình DTO đủ giàu (presence flag, sealed patch command hoặc parser kiểm tra field presence) và chuyển ý định thành statement. Đừng dùng `NULL` như default cho mọi field không có trong request.

### 7.3. UNSET không thay thế validation và consistency

Giữ nguyên một cột không bảo đảm row tồn tại hoặc chưa bị client khác thay đổi. `UPDATE` thông thường ở Cassandra có **upsert semantics**: nếu primary key chưa có, có thể tạo row mới chỉ với các field được ghi. Nếu API yêu cầu “chỉ update nếu order đang NEW”, phải dùng **conditional statement** như `IF status = ?` với ràng buộc thích hợp, không chỉ dựa vào UNSET.

## 8. Execution options là một phần của hợp đồng statement

Các statement của Java Driver 4.x thường hỗ trợ execution options: consistency level, serial consistency cho LWT, timeout, page size, idempotence, tracing, execution profile và routing hints khi phù hợp.

Ví dụ với prepared query đọc theo khóa:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import java.time.Duration;

BoundStatement select = selectById.bind(tenantId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(50)
    .setTimeout(Duration.ofSeconds(2))
    .setIdempotent(true);
~~~

**Chỉ là giá trị minh họa**, không phải SLA khuyến nghị cho mọi cluster. Cần lựa chọn theo datacenter, replication factor, latency mục tiêu, failure model và thời gian chờ được cho phép. `setPageSize(50)` đối với truy vấn đúng một row có thể không cần thiết; ví dụ dùng để giới thiệu option.

### 8.1. Immutable statement: setter trả về instance mới

Đây là lỗi rất dễ bỏ sót trong code review:

~~~java
BoundStatement b = selectById.bind(tenantId, orderId);
b.setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);
b.setIdempotent(true);

session.execute(b); // SAI: b vẫn là statement cũ.
~~~

Sửa:

~~~java
BoundStatement b = selectById.bind(tenantId, orderId)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setIdempotent(true);
session.execute(b);
~~~

Driver 4.x cung cấp các immutable value objects nên **có thể chia sẻ một instance đã tạo** mà không bị một thread khác thay đổi giá trị. Nhưng theo quy ước repository, nên **tạo một bound statement cho mỗi operation** để tránh nhầm tenant, ID và request options; không lưu bound values của request trước vào một field mutable của singleton service.

### 8.2. Execution profiles tránh rải magic numbers

Ứng dụng có thể đặt policy trong driver config:

~~~hocon
datastax-java-driver {
  profiles {
    order-read {
      basic.request {
        consistency = LOCAL_QUORUM
        timeout = 2 seconds
        page-size = 200
      }
    }
  }
}
~~~

Tên cấu hình và khả năng override cần được kiểm tra theo driver đang dùng. Sau đó có thể:

~~~java
BoundStatement orderRead = selectById.bind(tenantId, orderId)
    .setExecutionProfileName("order-read")
    .setIdempotent(true);
~~~

Profiles giúp repository thống nhất policy và dễ quan sát; tuy nhiên **một profile tên “strict” không tự chứng minh consistency/durability**. Phải kiểm tra config loaded, replication topology và test failover.

### 8.3. Consistency level không phải isolation level SQL

Ví dụ với replication factor 3 trong một DC:

- `ONE` có thể giảm chi phí chờ ACK nhưng có cửa sổ stale read/ghi chưa được số bản sao kỳ vọng xác nhận.
- `LOCAL_QUORUM` yêu cầu majority replicas trong local DC theo semantics Cassandra, tăng khả năng nhận dữ liệu nhất quán cho các truy cập phù hợp nhưng có thể không sẵn sàng khi thiếu replicas.
- `ALL` chờ tất cả replicas được yêu cầu, thường ảnh hưởng availability/latency; không biến nhiều row thành một ACID transaction.
- `LOCAL_SERIAL`/`SERIAL` liên quan tới **serial consistency** khi dùng LWT, không phải mức thay thế cho read/write consistency thông thường.

Không diễn dịch `LOCAL_QUORUM` như “mọi đọc linearizable” hoặc “mọi ghi đã ACK không thể mất dưới bất kỳ sự cố nào”. Tombstones, timestamp conflict, replica lag, write durability, repair và multi-DC topology ảnh hưởng bảo đảm thực tế.

## 9. Prepared metadata và token-aware routing

Một lợi ích thường bị bỏ qua của `PreparedStatement` là metadata chỉ ra **những bind variables nào thuộc partition key**. Với `orders_by_id`, cả `tenant_id` và `order_id` thuộc composite partition key.

~~~text
BoundStatement:
  tenant_id = "shop-a"
  order_id  = UUID(...)
          |
          v
Driver mã hóa giá trị partition key
          |
          v
Tính routing key / token khi đủ metadata
          |
          v
Load-balancing policy chọn coordinator thích hợp
          |
          v
Coordinator phối hợp đọc/ghi với replicas
~~~

Driver có thể chọn coordinator với token awareness nhờ thông tin prepared và bind đầy đủ, **không** có nghĩa request luôn đi đúng node chứa replica đầu tiên hoặc hoàn toàn không có network hop; lựa chọn còn phụ thuộc policy, vị trí DC, trạng thái node và Cassandra topology.

### 9.1. Khi routing key không suy được

- Query không cung cấp **đủ partition-key components**.
- Server metadata hoặc driver schema metadata chưa biết/không tương thích.
- Truy vấn dùng loại statement/biểu thức không đủ thông tin để xác định partition key.
- Ứng dụng cố dùng một SimpleStatement với literal strings và kỳ vọng driver parse đầy đủ để lấy partition key như PREPARE.
- Truy vấn đa partition, range scan hoặc fan-out không có đúng một routing key.

Với SimpleStatement, có thể đặt routing information thủ công ở những trường hợp phù hợp, nhưng điều đó dễ sai khi partition encoding/schema thay đổi. **PreparedStatement + bound values** là lựa chọn tốt cho các query OLTP lặp đi lặp lại theo partition key.

### 9.2. Bound values sai thứ tự có thể thành bug dữ liệu

Ví dụ:

~~~java
// Hai giá trị cùng kiểu String nên driver có thể không phát hiện đảo lẫn.
PreparedStatement ps = session.prepare(
    "SELECT order_id FROM commerce.orders_by_customer_month "
  + "WHERE tenant_id = ? AND customer_id = ? AND month_bucket = ?");

// SAI nghiệp vụ: customerId/tenantId đảo chỗ, cùng là String.
BoundStatement b = ps.bind(customerId, tenantId, month);
~~~

Trong code thật, CQL table `orders_by_customer_month` phải được tạo đúng access pattern và columns; đoạn trên chỉ minh họa **lỗi bind theo vị trí**, không phải thay đổi schema của bài. Dùng named markers `:tenant`, `:customer`, `:month` hoặc wrapper type ở Java giúp giảm nhầm lẫn.

Nếu một argument kiểu `String` được bind vào marker CQL `uuid`, prepared metadata và codec thường giúp phát hiện type mismatch sớm; nhưng **hai giá trị cùng CQL type bị đảo** vẫn có thể tạo kết quả sai hoàn toàn mà không ném exception.

## 10. Idempotence, retry và kết quả ghi chưa xác định

Java Driver 4.x có thuộc tính `setIdempotent(true/false)` cho statement và `setIdempotence(...)` ở builder. Thuộc tính này ảnh hưởng quyết định của **retry policy và speculative execution**: một request được đánh dấu idempotent có thể được driver xem là an toàn để thực hiện lại trong những tình huống được policy hỗ trợ.

**Đặt flag true không biến một thao tác không idempotent thành idempotent.** Developer phải tự xác định tác động nghiệp vụ nếu cùng câu CQL chạy hai lần.

### 10.1. Bảng đánh giá idempotence theo ngữ nghĩa

| CQL intent | Có thể đánh dấu idempotent? | Giải thích |
| --- | --- | --- |
| `SELECT ... WHERE partition_key = ?` | Thường có | Lặp read không tạo side effect trực tiếp |
| `INSERT ... VALUES (...)` với cùng khóa và cùng giá trị, không TTL/timestamp động | Có thể, sau khi xét conflict timestamp và nghiệp vụ | Cassandra INSERT thường upsert; nhưng ngoại cảnh/cạnh tranh còn phải kiểm tra |
| `UPDATE ... SET status = 'PAID'` | Chỉ nếu điều kiện và các side effects làm lặp an toàn | Cùng giá trị không đủ khi có writer khác/timestamp conflict |
| `UPDATE counter_table SET value = value + 1` | **Không** | Counter increment có thể bị áp dụng hai lần |
| `UPDATE ... USING TTL ?` hoặc ghi với timestamp tự động | Cẩn trọng | Replay có thể đổi expiry/writetime và thứ tự phiên bản |
| `INSERT ... IF NOT EXISTS` (LWT) | Đánh giá theo cùng ID/payload và cách xử lý thất bại | Lần đầu thành công, lần sau `[applied]=false`, không đồng nghĩa lần đầu thất bại |
| Batch nhiều mutation | Phụ thuộc từng mutation và business ID | Không phải cứ “một batch” là replay-safe |

Ví dụ rõ ràng là read:

~~~java
BoundStatement b = selectById.bind(tenantId, orderId)
    .setIdempotent(true);
var row = session.execute(b).one();
~~~

Đối với **counter CQL** và các hoạt động phát sinh side effects không thể lặp, **không** gắn `setIdempotent(true)` một cách vô điều kiện.

### 10.2. Timeout sau commit không chứng minh thất bại

~~~text
Java service                     Cassandra coordinator/replicas
     | UPDATE order status=PAID            |
     | ----------------------------------> |
     |                                     | ghi có thể đã áp dụng
     |           response                  |
     | <------------------ X mất mạng ---- |
     |
     | RequestTimeoutException/WriteTimeoutException
     | => operation đã commit chưa? Không thể suy từ exception.
~~~

Với nghiệp vụ thanh toán/giữ tồn kho, cần **operation ID ổn định** qua retry, decision record và khả năng query kết quả trước khi thực thi lại tác động. Nếu Cassandra lưu một bản sao đọc (projection) từ MongoDB nguồn, hãy đối soát qua **nguồn có thẩm quyền**, không suy projection chưa thấy event nghĩa là event không tồn tại.

### 10.3. Retry policy có giới hạn

Trong các hệ phân tán có thể gặp timeout, coordinator unavailable, overloaded, transient connection errors và user-level cancellation. Một chính sách tốt:

1. Chỉ retry khi **loại lỗi và tính idempotent** cho phép.
2. Có **overall deadline**, per-query timeout, bounded attempts và backoff theo policy.
3. Tránh retry storm khi cluster đã thiếu quorum.
4. Phân biệt **retryable infrastructure error** với **invalid CQL/schema/codec** không thể giải quyết bằng gửi lại.
5. Quan sát request attempts, retry count, timeout, coordinator/DC và consistency level.

Không bắt tất cả exception rồi trả `Optional.empty()` hoặc HTTP 404. Với query bị lỗi, ứng dụng **không biết** order có hay không; với write bị timeout, ứng dụng còn có thể **không biết** mutation đã được áp dụng hay chưa.

## 11. Light-weight transactions: `IF NOT EXISTS` và `IF condition`

Cassandra hỗ trợ **LWT (lightweight transactions)** cho conditional writes trong phạm vi ngữ nghĩa CQL/partition phù hợp. Khi cần tạo một decision record theo khóa duy nhất:

~~~sql
INSERT INTO commerce.orders_by_id
    (tenant_id, order_id, customer_id, status, total,
     updated_at, version)
VALUES (?, ?, ?, ?, ?, ?, ?)
IF NOT EXISTS;
~~~

Java:

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement createOnce = session.prepare(
    "INSERT INTO commerce.orders_by_id "
  + "(tenant_id, order_id, customer_id, status, total, "
  + "updated_at, version) VALUES (?, ?, ?, ?, ?, ?, ?) "
  + "IF NOT EXISTS");

BoundStatement cmd = createOnce.bind(
        tenantId, orderId, customerId, "NEW",
        new BigDecimal("125000.00"), Instant.now(), 1L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row applied = session.execute(cmd).one();
if (applied == null) {
    throw new IllegalStateException("Missing LWT result");
}
boolean inserted = applied.getBoolean("[applied]");
if (!inserted) {
    // Đã tồn tại theo điều kiện, hoặc operation cạnh tranh.
    // Đọc/đối soát payload và operationId trước khi kết luận.
}
~~~

LWT có chi phí phối hợp cao hơn ghi thông thường; `LOCAL_SERIAL` và `LOCAL_QUORUM` là **minh họa** cần kiểm tra topology và datacenter. Việc một LWT trả `[applied]=false` không chứng minh **request trước cùng operation ID** đã thành công: có thể một client khác dùng cùng khóa nhưng payload khác đã thắng. Phải đọc và so sánh quyết định theo hợp đồng.

### 11.1. Cập nhật chỉ khi trạng thái còn phù hợp

Ví dụ chỉ chuyển đơn đang `NEW` thành `PACKING`:

~~~sql
UPDATE commerce.orders_by_id
SET status = ?, updated_at = ?, version = ?
WHERE tenant_id = ? AND order_id = ?
IF status = ? AND version = ?;
~~~

Java prepared/bound:

~~~java
PreparedStatement transition = session.prepare(
    "UPDATE commerce.orders_by_id "
  + "SET status = ?, updated_at = ?, version = ? "
  + "WHERE tenant_id = ? AND order_id = ? "
  + "IF status = ? AND version = ?");

BoundStatement change = transition.bind(
        "PACKING", Instant.now(), 8L,
        tenantId, orderId, "NEW", 7L)
    .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
    .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row row = session.execute(change).one();
boolean changed = row != null && row.getBoolean("[applied]");
if (!changed) {
    // Chưa cập nhật: cần xác định version/status/record hiện tại
    // bằng một read phù hợp rồi áp dụng business rule.
}
~~~

Ví dụ giả định caller đã đọc version 7 và tính version mới 8 một cách hợp lệ; code dự án nên truyền `expectedVersion` và giá trị tiếp theo thay vì hardcode. Tham chiếu một câu CQL với `IF` giúp Cassandra kiểm tra điều kiện **cùng ranh giới conditional update**, không tự tạo transaction xuyên MongoDB, Redis và Neo4j.

### 11.2. LWT không phải giao dịch cross-partition tổng quát

Không thể cập nhật ba SKU ở ba partition khác nhau, cộng MongoDB Order và Redis cache, rồi kỳ vọng một `PreparedStatement` có `IF` commit nguyên tử tất cả. Cassandra có thêm batch statements và các điều kiện/giới hạn theo partition, nhưng **BatchStatement không tự biến mọi workflow đa partition thành SQL transaction với isolation/rollback tổng quát**.

Với quyết định order nhiều SKU, chọn **nguồn có thẩm quyền**, thiết kế ledger/idempotency, event/outbox hoặc saga/compensation có đối soát rõ ràng, thay vì dựa vào một câu CQL dài hơn.

## 12. ResultSet, Row và ý nghĩa của không tìm thấy

Đọc theo khóa có thể trả một row hoặc không row:

~~~java
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.Optional;

Optional<String> loadStatus(
        CqlSession session,
        PreparedStatement selectById,
        String tenantId,
        UUID orderId) {

    ResultSet rs = session.execute(
        selectById.bind(tenantId, orderId)
            .setIdempotent(true));

    Row row = rs.one();
    return row == null
        ? Optional.empty()
        : Optional.ofNullable(row.getString("status"));
}
~~~

**Hạn chế của ví dụ:** nếu row tồn tại nhưng `status` là `null`, phương thức cũng trả `Optional.empty()`, làm mất phân biệt “row không có” với “field không có”. Nếu nghiệp vụ cần phân biệt, trả một DTO/`LookupResult.Found` và giữ nullable status riêng thay vì co cả hai thành `Optional<String>`.

### 12.1. Ba tình huống không được trộn

| Tình huống | Dấu hiệu | Cách xử lý |
| --- | --- | --- |
| Query hoàn tất, **không có row** | `ResultSet.one() == null` | NotFound trong partition/key đã query |
| Row tồn tại nhưng column không có giá trị | `row.isNull("status")`, getter có thể trả null | Schema/data-state issue hoặc nullable field hợp lệ |
| Query không hoàn tất | Timeout, unavailable, invalid query, codec error | Infrastructure/data access error; **không** trả NotFound |

Nếu API `GET /orders/{id}` trả HTTP 404, phải dựa trên một **read thành công từ nguồn có thẩm quyền** với tenant scope chính xác. Nếu Cassandra chỉ là read model trễ so với MongoDB, “không thấy trong Cassandra” có thể là **projection lag**, không phải order chưa từng tồn tại.

### 12.2. Tránh đọc toàn bộ table

~~~sql
-- Một truy vấn đúng pattern:
SELECT status, total
FROM commerce.orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Đừng thay bằng:

~~~sql
SELECT * FROM commerce.orders_by_id
WHERE status = ? ALLOW FILTERING;
~~~

`ALLOW FILTERING` không giải quyết mô hình dữ liệu không phù hợp, có thể dẫn tới scan/latency không kiểm soát và áp lực cluster. Nếu truy vấn theo status là yêu cầu chính, thiết kế **bảng theo status/bucket và partition key thích hợp** hoặc mô hình index được đánh giá kỹ về cardinality, write amplification và phân phối tải.

## 13. Phân trang: `setPageSize`, paging state và giới hạn bộ nhớ

Một truy vấn trả về nhiều row nên có page size phù hợp; Java Driver chia kết quả thành **các trang mạng**, không nhất thiết trả toàn bộ dữ liệu trong một response. Điều này đặc biệt quan trọng cho bảng có partition chứa lịch sử sự kiện, ví dụ:

~~~sql
CREATE TABLE IF NOT EXISTS commerce.order_events_by_order (
    tenant_id text,
    order_id uuid,
    event_time timeuuid,
    event_type text,
    description text,
    PRIMARY KEY ((tenant_id, order_id), event_time)
) WITH CLUSTERING ORDER BY (event_time DESC);
~~~

Ở đây partition key vẫn là `(tenant_id, order_id)`, clustering key `event_time` giữ thứ tự bên trong partition. Ví dụ phù hợp khi **số event mỗi order có giới hạn thực tế**; nếu event khổng lồ, cần thiết kế thêm bucket/retention để tránh wide partition.

### 13.1. Paging sync có thể fetch thêm khi iterator đi tiếp

~~~java
PreparedStatement listEvents = session.prepare(
    "SELECT event_time, event_type, description "
  + "FROM commerce.order_events_by_order "
  + "WHERE tenant_id = ? AND order_id = ?");

BoundStatement q = listEvents.bind(tenantId, orderId)
    .setPageSize(100)
    .setIdempotent(true);

for (Row row : session.execute(q)) {
    System.out.println(row.getUuid("event_time")
        + " " + row.getString("event_type"));
}
~~~

Trong synchronous API, **`ResultSet` iterator có thể tự yêu cầu page tiếp theo** khi vượt qua số row đã có. Vòng `for` trên kết quả không có nghĩa chỉ đọc tối đa 100 row; nếu partition có 100.000 sự kiện, nó vẫn có thể lần lượt lấy toàn bộ.

**Page size là gợi ý cho số row mỗi network page**, không phải giới hạn tổng số row hoặc số bytes tuyệt đối. Server có thể trả số row khác với page size trong những tình huống nhất định. Một API trả 20 event nên kết hợp **query/data model thích hợp và giới hạn nghiệp vụ**, không dựa vào page size để tránh đọc quá nhiều.

### 13.2. Paging async là tường minh

Java Driver 4.x có `AsyncResultSet`: `currentPage()` chỉ trả các row của **trang hiện tại**; muốn trang sau phải gọi `fetchNextPage()`.

~~~java
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionStage;

static CompletionStage<Long> countPages(
        AsyncResultSet page, long previousCount) {
    long count = previousCount;
    for (Row row : page.currentPage()) {
        // Trong thực tế nên xử lý row, không chỉ đếm.
        count++;
    }

    if (!page.hasMorePages()) {
        return CompletableFuture.completedFuture(count);
    }
    final long totalSoFar = count;
    return page.fetchNextPage()
        .thenCompose(next -> countPages(next, totalSoFar));
}

CompletionStage<Long> countStage = session.executeAsync(q)
    .thenCompose(firstPage -> countPages(firstPage, 0L));
~~~

Đây là ví dụ **cách duyệt mọi page theo API async**, không phải khuyến nghị đếm toàn bộ dữ liệu lớn để trả HTTP request. Trong production cần kiểm soát số row tối đa, thời gian xử lý, cancellation, backpressure và retry khi fetch page thất bại. Không block event loop bằng `join()` ở mỗi page.

### 13.3. Paging state khác offset

Driver/Cassandra cung cấp **paging state** để tiếp tục từ vị trí sau một page. Nó không giống SQL `OFFSET 10000`; offset pagination trên một tập lớn thường phải bỏ qua nhiều row và dễ biến động khi dữ liệu được chèn/xóa.

Nếu chuyển paging state vào HTTP cursor:

1. Gắn cursor với **cùng truy vấn, partition scope, sort/order, page size và version** cần thiết.
2. **Không nhận một paging state thô không kiểm soát từ client**; cần xác minh tính hợp lệ/tính toàn vẹn, giới hạn kích thước, thời hạn và tránh lộ thông tin truy vấn hoặc vượt scope tenant.
3. Hiểu rằng paging state **không bảo đảm snapshot nhất quán** giữa các lần request. Ghi/xóa xảy ra trong lúc paging có thể khiến tập kết quả dịch chuyển.
4. Khi schema/table/query thay đổi, có thể cần **khởi động lại pagination** thay vì dùng cursor cũ.
5. Không lưu toàn bộ state/cursor vô hạn cho hàng triệu client.

Với đường đọc keyset dựa trên clustering key như `event_time`, có thể thiết kế CQL range trong **cùng partition** (`event_time < ?`) nếu access pattern hỗ trợ. Đây là một lựa chọn khác với paging state, cần đánh giá duplicate/missing dưới cập nhật đồng thời.

## 14. Dùng prepared statements cho bảng phục vụ access pattern

Một hệ thống thương mại có thể cần:

- `orders_by_id`: đọc một đơn theo tenant và order ID.
- `orders_by_customer_month`: liệt kê đơn của một khách trong một tháng, sort mới nhất trước.
- `order_events_by_order`: lịch sử sự kiện một đơn.

Ví dụ bảng thứ hai:

~~~sql
CREATE TABLE IF NOT EXISTS commerce.orders_by_customer_month (
    tenant_id text,
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total decimal,
    PRIMARY KEY ((tenant_id, customer_id, month_bucket),
                 created_at, order_id)
) WITH CLUSTERING ORDER BY
    (created_at DESC, order_id DESC);
~~~

**Điều kiện query phù hợp**:

~~~sql
SELECT created_at, order_id, status, total
FROM commerce.orders_by_customer_month
WHERE tenant_id = :tenant
  AND customer_id = :customer
  AND month_bucket = :month;
~~~

Java:

~~~java
PreparedStatement customerOrders = session.prepare(
    "SELECT created_at, order_id, status, total "
  + "FROM commerce.orders_by_customer_month "
  + "WHERE tenant_id = :tenant "
  + "AND customer_id = :customer "
  + "AND month_bucket = :month");

BoundStatement request = customerOrders.bind()
    .setString("tenant", tenantId)
    .setUuid("customer", customerId)
    .setString("month", "2026-11")
    .setPageSize(50)
    .setIdempotent(true);
~~~

Lúc này query biết **full partition key**. Driver có thể dùng metadata chuẩn bị để tính routing key. Nhưng dữ liệu phải được **ghi và duy trì** trong bảng này khi có đơn mới/sửa trạng thái; Cassandra không tự JOIN hay đồng bộ `orders_by_id` với `orders_by_customer_month` chỉ vì chúng có cùng `order_id`.

### 14.1. Không nhầm prepared query với view nhất quán tức thời

Nếu một write cập nhật `orders_by_id` trước, write cập nhật `orders_by_customer_month` sau, khoảng thời gian giữa chúng có thể có **hai kết quả khác nhau**:

~~~text
orders_by_id:             order-91 = PAID
orders_by_customer_month: order-91 = NEW
~~~

Một `PreparedStatement` cho mỗi bảng không khiến hai bảng thành atomic update. Phải thiết kế **quyền quyết định cuối cùng**, cách replay events, checkpoint, idempotency, read freshness và đối soát. Nếu MongoDB mới là nguồn của Order và Cassandra chỉ là read model, hãy chấp nhận projection lag theo SLO và không trả 404 chỉ vì Cassandra chưa có record.

### 14.2. Bucket/chia partition không phải chi tiết tùy chọn

Nếu chỉ partition theo `customer_id` trong một bảng lưu hàng triệu đơn của khách lớn, partition có thể trở nên rộng hoặc nóng. `month_bucket` và các phân hoạch khác giúp giới hạn partition theo thời gian, nhưng query phải biết bucket, thậm chí phải fan-out qua vài tháng theo chính sách cụ thể.

Việc dùng prepared statements **không** xóa hot partitions hay thay thế capacity modeling. Hãy kiểm tra phân phối kích thước/traffic theo partition, row size, tombstones, compaction và read/write latency.

## 15. Bảo mật và validation ở ranh giới Java–CQL

Bind values giúp tránh **nội suy input** vào CQL và encode type đúng, nhưng chưa đủ bảo vệ ứng dụng.

### 15.1. Tenant isolation

Một API:

~~~text
GET /tenants/shop-a/orders/<UUID>
Authorization: Bearer ...
~~~

phải xác định actor có quyền với `shop-a`. Nếu Java nhận `tenantId` từ URL mà không kiểm tra authorization, prepared query vẫn có thể trả dữ liệu tenant khác hoàn toàn hợp lệ về mặt Cassandra.

Service phải xác thực tenant, sau đó bind tenant vào partition key:

~~~java
BoundStatement query = selectById.bind(
    authorizedTenantId, validatedOrderId);
~~~

Không cho client tự chọn keyspace/table tên bất kỳ. CQL bind markers dùng cho **giá trị**, không tự bind identifier; nếu cần query table theo feature/tenant, dùng ánh xạ allowlist do server kiểm soát và kiểm thử quyền truy cập.

### 15.2. Kiểm tra UUID, size và semantic type

Ví dụ parse path UUID:

~~~java
UUID orderId;
try {
    orderId = UUID.fromString(orderIdText);
} catch (IllegalArgumentException invalid) {
    // HTTP 400: ID không hợp lệ về cú pháp.
    throw invalid;
}
~~~

`UUID.fromString` thành công **không chứng minh order tồn tại** hoặc actor có quyền. Không sinh UUID mới khi string sai; làm như vậy biến lỗi request thành một lookup ngẫu nhiên.

Trước khi bind, validate:

- ID/tenant/currency/enum phù hợp và có giới hạn độ dài.
- `BigDecimal` có scale, rounding và miền giá trị theo hợp đồng.
- `Instant` không bị biến thành local-time string thiếu timezone.
- Collection/UDT payload có giới hạn kích thước; không tạo partition chứa vô hạn items/events.
- TTL và timestamp cấp vào lệnh write không đến từ client tùy tiện nếu ảnh hưởng retention hoặc last-write-wins conflict.

### 15.3. Không ghi CQL và PII vô giới hạn vào log

Metrics hữu ích theo **statement name/query shape** và coordinator/datacenter, nhưng log mọi `tenantId`/`orderId`/payload có thể rò rỉ dữ liệu hoặc tăng cardinality. Chỉ lưu correlation/operation ID khi phù hợp và hạn chế quyền truy cập log. Tracing đầy đủ Cassandra có chi phí, không bật vô điều kiện cho mọi request production.

## 16. Mapping Row: rõ nullable, kiểu và thời điểm

Với SELECT cụ thể:

~~~sql
SELECT tenant_id, order_id, customer_id, status, total,
       updated_at, version
FROM commerce.orders_by_id
WHERE tenant_id = ? AND order_id = ?;
~~~

Java DTO:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

record OrderView(
    String tenantId,
    UUID orderId,
    UUID customerId,
    String status,
    BigDecimal total,
    Instant updatedAt,
    Long version
) {}
~~~

Mapper:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;

OrderView mapOrder(Row row) {
    return new OrderView(
        row.getString("tenant_id"),
        row.getUuid("order_id"),
        row.isNull("customer_id")
            ? null : row.getUuid("customer_id"),
        row.getString("status"),
        row.getBigDecimal("total"),
        row.getInstant("updated_at"),
        row.isNull("version")
            ? null : row.getLong("version")
    );
}
~~~

`row.getLong("version")` trả primitive `long`, vì vậy muốn biểu diễn nullable version phải kiểm tra `isNull` trước. Nếu domain quy định version/status bắt buộc, mapper nên **báo lỗi dữ liệu không hợp lệ** thay vì âm thầm trả `null` cho service và cho đó là một đơn hàng hợp lệ.

### 16.1. CQL timestamp vs “thời gian đúng”

Cassandra timestamp lưu thời điểm, Java Driver dùng `Instant` theo mapping mặc định phù hợp. Nhưng:

- `Instant.now()` lấy đồng hồ của JVM, các node ứng dụng có thể lệch.
- Write timestamp Cassandra được dùng trong giải quyết ghi xung đột; không đồng nghĩa `updated_at` là một version/CAS đáng tin.
- Với business events, cần event ID/sequence hoặc conditional state transition phù hợp; không chỉ so sánh hai string thời gian.
- Cửa sổ truy vấn theo ngày/tháng cần quy định timezone dùng để tính bucket; `2026-11` theo UTC và theo giờ địa phương có thể có ranh giới khác nhau.

### 16.2. Đọc row thiếu khác với column null

Khi `resultSet.one() == null`, query không trả row. Khi row tồn tại nhưng cột `total` là null, đó là **trạng thái dữ liệu cần được xử lý**. Nếu order amount bắt buộc, một null nên được phát hiện qua schema validation/application invariant; không tự thay bằng `BigDecimal.ZERO` nếu zero mang nghĩa nghiệp vụ khác.

## 17. Tránh “SELECT *” trong prepared queries có schema thay đổi

Ví dụ sau dễ viết:

~~~java
PreparedStatement p = session.prepare(
    "SELECT * FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");
~~~

Nhưng prepared statements có **result metadata được cache**. Khi thêm/bớt/sửa column, các phiên bản Cassandra/protocol cũ có thể gặp vấn đề metadata cũ hoặc mapping không tương thích. Ở những phiên bản server/protocol mới, cơ chế cập nhật metadata được cải thiện, nhưng để giữ API ổn định, **liệt kê cột theo DTO mà ứng dụng cần** vẫn là lựa chọn tốt:

~~~java
PreparedStatement p = session.prepare(
    "SELECT status, total, updated_at, version "
  + "FROM commerce.orders_by_id "
  + "WHERE tenant_id = ? AND order_id = ?");
~~~

Điều này cũng giúp giới hạn bytes đọc/giải mã và làm contract rõ ràng giữa schema và Java. Sau migration, hãy chạy **round-trip tests** với dữ liệu trước và sau schema change. Nếu thêm một non-null business field mới nhưng bản ghi cũ thiếu, prepared query chạy thành công chưa có nghĩa mapper xử lý đúng dữ liệu cũ.

### 17.1. Schema change có thể ảnh hưởng cả simple lẫn prepared

Một prepared query có thể phải **reprepare** do server restart/metadata change; một SimpleStatement query không dùng prepare vẫn có thể thất bại nếu column/table đã đổi. Cần kế hoạch expand–migrate–contract:

1. Thêm schema mới tương thích.
2. Triển khai code đọc cả dữ liệu cũ/mới, dùng column selection rõ ràng.
3. Backfill/migrate dữ liệu có checkpoint và idempotency.
4. Chuyển writer/readers sang schema mới.
5. Chỉ loại column/table cũ khi mọi instance không còn phụ thuộc và restore đã được xác minh.

Không sửa CQL text động theo schema mà không giới hạn, vì nó tăng prepared-query cache cardinality và làm khó debug version compatibility.

## 18. Lỗi thường gặp và cách phân loại ở tầng Java

Gọi `session.execute(...)` có thể trả kết quả đúng, không có row, hoặc ném exception. Với write, một số exception xảy ra **sau khi một phần hoặc toàn bộ thao tác đã được áp dụng**. Vì vậy adapter không nên gom mọi lỗi vào một Boolean hoặc `Optional.empty()`.

| Tình huống | Biểu hiện ở Java/Driver | Ý nghĩa và phản ứng |
| --- | --- | --- |
| Query theo khóa thành công, không row | `ResultSet.one()==null` | NotFound trong phạm vi partition và consistency đã chọn |
| CQL lỗi cú pháp/schema | `InvalidQueryException` hoặc lỗi server tương ứng | Sửa CQL/schema, không retry vô hạn |
| Bind Java type không khớp | Lỗi codec/type conversion hoặc invalid values | Sửa mapper/validation, không trả 404 |
| Coordinator unavailable/không đủ replicas | `UnavailableException` hoặc lỗi cluster liên quan | Không đáp ứng consistency; retry có giới hạn và cảnh báo |
| Read timeout | `ReadTimeoutException` hoặc timeout từ driver | Đọc chưa được xác nhận; không suy row không tồn tại |
| Write timeout | `WriteTimeoutException` hoặc request timeout | Mutation **có thể đã áp dụng**; đối soát trước replay |
| Node/driver mất đường kết nối | Connection/`AllNodesFailedException` tương ứng | Phân loại infrastructure error, theo dõi topology |
| LWT trả `[applied]=false` | Một row kết quả, **không nhất thiết exception** | Không đạt điều kiện, đọc lại/kiểm tra business rule |
| Cassandra ghi thành công nhưng projection khác trễ | Read model trả dữ liệu cũ | Đọc nguồn có thẩm quyền hoặc hiển thị lag theo SLO |
| Schema change/metadata khác | Decode error hoặc field missing | Kiểm tra migration/schema, không tự sửa bằng retry |

Tên exception cụ thể phụ thuộc phiên bản driver, execution path sync/async và error wrapping. Ví dụ `CompletionStage` có thể hoàn tất exceptional và tầng gọi nhận một wrapper; cần unwrap/preserve cause theo API, không kiểm tra duy nhất string của exception.

### 18.1. Không bắt mọi exception rồi trả empty

~~~java
// Anti-pattern:
try {
    Row row = session.execute(bound).one();
    return row == null ? Optional.empty() : Optional.of(mapOrder(row));
} catch (Exception ignored) {
    return Optional.empty(); // Sai: timeout được ngụy trang thành NotFound.
}
~~~

Thay bằng interface rõ ràng:

~~~java
sealed interface LookupResult<T>
    permits LookupResult.Found, LookupResult.NotFound {
    record Found<T>(T value) implements LookupResult<T> {}
    record NotFound<T>() implements LookupResult<T> {}
}

LookupResult<OrderView> lookup(
        CqlSession session,
        PreparedStatement prepared,
        String tenantId,
        UUID orderId) {
    Row row = session.execute(
        prepared.bind(tenantId, orderId).setIdempotent(true)
    ).one();
    return row == null
        ? new LookupResult.NotFound<>()
        : new LookupResult.Found<>(mapOrder(row));
}
~~~

Exception từ driver **không bị nuốt** ở đây. Tầng API có thể phân loại timeout/unavailable thành lỗi dịch vụ hoặc đường fallback có kiểm soát, còn NotFound chỉ xuất hiện sau một query hoàn tất hợp lệ.

### 18.2. Quan sát coordinator và retry

Trong driver, `ResultSet.getExecutionInfo()` và những metric/telemetry được hỗ trợ cung cấp thông tin về coordinator, retries, warning, paging state hoặc tracing trong phạm vi phiên bản API. Với async, thông tin tương ứng nằm trên `AsyncResultSet`/execution info của lần thực thi.

Các metric quan trọng:

- Request latency p50/p95/p99 theo **query shape**, tránh label theo order ID.
- Timeout/unavailable theo DC/coordinator/consistency level.
- Retry count và speculative executions (khi bật), đặc biệt với write cần đánh giá idempotence.
- Prepared cache size, prepare/reprepare/unprepared events.
- Connection/pool saturation và in-flight request count.
- Số row/bytes/page và số partition phải truy cập cho những đường đọc lớn.
- LWT contention, rejection và percent applied.
- Replica health, compaction/tombstones/repair và write durability ở phía Cassandra server.

Các nhãn này là **đề xuất quan sát**, không phải tên metric chuẩn bất biến của mọi phiên bản driver. Không ghi trực tiếp PII, credential, CQL bind values nhạy cảm hoặc raw paging state vào log chung.

### 18.3. Cập nhật theo phiên bản không được giả định dựa trên Last-Write-Wins

Cassandra dùng timestamp và reconciliation giữa replicas cho các trường hợp ghi thường. Nếu hai Java client cùng chạy `UPDATE status = ?` trên cùng khóa, chỉ nhìn thứ tự **response đến Java** không đủ biết trạng thái cuối cùng theo quy tắc timestamp. Khi invariant yêu cầu “chỉ chuyển từ NEW sang PAID nếu chưa CANCELLED”, dùng **LWT/conditional write** hoặc một nguồn quyết định phù hợp, không tự xây CAS bằng cách `SELECT` rồi `UPDATE` không `IF`.

## 19. Kiểm thử ba loại statement bằng Cassandra thật

Một unit test dùng mock `CqlSession` có thể kiểm tra builder và mapping, nhưng **không chứng minh** CQL grammar, prepared types, replica routing, timeout semantics hay LWT concurrency. Nên có integration test với Cassandra server được chọn (ví dụ môi trường container/test cluster), và fault test ở topology giống kịch bản production khi cần kiểm chứng consistency.

### 19.1. Ma trận kiểm thử bắt buộc

| Test | Thiết lập | Assertion |
| --- | --- | --- |
| Simple query một lần | `system.local` hoặc bảng test | Statement thực thi và row type đúng |
| Simple có marker | Bind text + UUID | Không lỗi quoting, đúng partition |
| Prepared reuse | Một `PreparedStatement`, nhiều order IDs | Không lẫn values giữa các request |
| Named vs positional | Cùng query, hai cách bind | Trả cùng bản ghi khi đúng types |
| Immutable setter | Gọi setter không gán lại và có gán lại | Test phát hiện option/values bị bỏ qua |
| Numeric/decimal mapping | BigDecimal và Long | Round-trip giữ đúng scale/miền số |
| Null vs UNSET | Update cột nullable trong bảng test | UNSET giữ value cũ; NULL xóa/cho tombstone theo semantics |
| Row missing vs column null | Key thiếu; key có nullable status | Hai trạng thái được phân biệt |
| Full vs thiếu partition key | Query đúng/full key và một query không hợp lệ | Query thiếu key không được “chữa” bằng ALLOW FILTERING |
| Query page lớn | Tạo nhiều events trong một partition giới hạn | Page size không bị nhầm là total limit |
| Async paging | Gọi `currentPage`/`fetchNextPage` | Không bỏ/đếm lặp row khi dữ liệu không đổi |
| LWT concurrent | Nhiều clients `IF NOT EXISTS` cùng key | Một winner theo điều kiện, những request khác không tự nhận thành công |
| LWT status + version | Hai writers cùng version cũ | Chỉ một transition thắng trong scope |
| Timeout sau gửi write | Fault injection vào response | Không retry mutation non-idempotent mù quáng |
| Schema migration | Add column hoặc kiểu converter mới | Prepared result metadata/mapping không đọc nhầm |
| Cluster/DC failover | Kill/partition test theo topology | Thực đo latency, availability và mức dữ liệu được đọc/ghi |

Không chạy fault injection trên production ngoài quy trình phê duyệt. Không sử dụng `DROP KEYSPACE` hay xoá dữ liệu ngoài keyspace test cô lập.

### 19.2. Ví dụ hai request cùng `IF NOT EXISTS`

Đoạn thử nghiệm này giả định đã có `PreparedStatement createOnce` như phần LWT, keyspace test cô lập, cùng `tenantId` và `orderId` chưa tồn tại:

~~~java
import com.datastax.oss.driver.api.core.cql.Row;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import java.math.BigDecimal;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

int clients = 12;
ExecutorService pool = Executors.newFixedThreadPool(clients);
CountDownLatch start = new CountDownLatch(1);
List<Future<Boolean>> results = new ArrayList<>();

try {
    for (int i = 0; i < clients; i++) {
        results.add(pool.submit(() -> {
            start.await();
            var b = createOnce.bind(
                    tenantId, orderId, UUID.randomUUID(), "NEW",
                    new BigDecimal("125000.00"), Instant.now(), 1L)
                .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
                .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

            Row row = session.execute(b).one();
            return row != null && row.getBoolean("[applied]");
        }));
    }

    start.countDown();
    int winners = 0;
    for (Future<Boolean> result : results) {
        if (result.get()) winners++;
    }
    if (winners != 1) {
        throw new AssertionError("Expected exactly one LWT winner");
    }
} finally {
    pool.shutdown();
}
~~~

Với key chưa tồn tại và cluster hoạt động đúng trong test không fault, chỉ **một** conditional insert được applied. Chú ý: mỗi client đang bind một `customer_id` khác nhau, vì vậy `[applied]=false` **không** phải bằng chứng tất cả các request đều là retry tương đương của cùng nghiệp vụ. Muốn idempotency cần một `operationId`/payload hash đáng tin cậy và đọc lại winner để so sánh.

Nếu fault injection khiến một request không có response, **không** khẳng định nó không thắng. Hãy tra quyết định thực tế theo key và đối soát với operation ID. Nếu một test chỉ khẳng định tổng số replies `true` bằng 1 khi nhiều timeout xảy ra, test chưa chứng minh đủ invariant.

### 19.3. Thử read-after-write và consistency level

Thực nghiệm:

1. Tạo một row mới theo key duy nhất và ghi với write consistency được chọn.
2. Đọc ngay sau đó với read consistency được chọn, trên node/coordinator khác nhau nếu môi trường cho phép.
3. Gây trễ một replica trong **staging**, đo khi nào có thể thấy dữ liệu cũ hoặc lỗi timeout.
4. Lặp lại với cấu hình read/write `LOCAL_QUORUM` và báo rõ RF/DC/failure model.
5. Ghi lại **đã quan sát những gì**, không kết luận từ vài lần chạy rằng luôn linearizable trong mọi trường hợp.

Cần phân biệt **lệnh đã ACK theo consistency level** với **lệnh đã durable tới disk**, và với **khả năng phục hồi sau mất toàn vùng**. Java Driver `setConsistencyLevel` không tự bật backup/repair.

### 19.4. Thử thay schema khi app đang dùng prepared

Một kế hoạch kiểm chứng:

~~~text
V1: service chuẩn bị SELECT status, total FROM table...
        |
        v
Migration thêm cột mới có default/business contract
        |
        v
V1 và V2 chạy đồng thời trong rollout
        |
        v
V2 đọc cột mới với nullable/backfill logic
        |
        v
Đối soát dữ liệu cũ/mới, đánh giá prepared metadata
        |
        v
Chỉ khi ổn định mới loại đường đọc/ghi V1
~~~

Không dựa vào một `SELECT *` và `Row.getObject(index)` theo vị trí mặc định để xử lý mọi thay đổi schema. Đọc theo column name/DTO có contract và test trước, trong, sau migration.

## 20. Bài tập ứng dụng: Order API dùng cả ba loại statement

Một dịch vụ Java nhận dữ liệu Order từ nguồn có thẩm quyền, lưu Cassandra cho những access patterns sau:

~~~text
GET  /orders/{orderId}
GET  /customers/{customerId}/orders?month=2026-11
GET  /orders/{orderId}/events
POST /orders/{orderId}/confirm
~~~

Yêu cầu thực hiện:

1. **Thiết kế bảng** `orders_by_id`, `orders_by_customer_month` và `order_events_by_order` với partition key/clustering key đúng truy vấn. Nêu giới hạn partition size, TTL và cách bucket dữ liệu.
2. Viết `SimpleStatement` để kiểm tra một cấu hình/row ở môi trường test, rồi chuyển query lặp theo ID sang `PreparedStatement`. Giải thích PREPARE/EXECUTE metadata và khi nào simple hợp lý hơn.
3. Trong một `OrderDao`, chuẩn bị query trong constructor, giữ `PreparedStatement` và tạo `BoundStatement` **mới cho từng request**. Thử 100 request đồng thời, chứng minh không lẫn tenant/UUID.
4. So sánh `bind(tenantId, orderId)` với `setString("tenant", ...)`/`setUuid("oid", ...)`. Thử hoán đổi hai String cùng kiểu trong query khác để kiểm tra lỗi khó phát hiện.
5. Viết mapping `Row -> OrderView`, phân biệt **row không tồn tại** với **row có field nullable**, kiểm tra Decimal và Instant round-trip.
6. Tạo một UPDATE với cột tùy chọn; thử `setToNull` và `unset`, đối chiếu giá trị sau query và hành vi tombstone theo server hỗ trợ.
7. Chọn execution profile cho read/write: consistency, timeout, idempotence. Giải thích vì sao đây **không phải** policy bảo đảm RPO=0.
8. Viết câu `INSERT ... IF NOT EXISTS` và `UPDATE ... IF status=? AND version=?`, đọc `[applied]`, thử nhiều threads cùng cạnh tranh.
9. Thiết kế `operationId` và quy trình xử lý nếu request timeout **sau khi Cassandra có thể đã áp dụng write**. Không dùng `setIdempotent(true)` để hợp pháp hóa counter increment.
10. Thêm paging cho events (sync và async) với `setPageSize(100)`, giới hạn tổng rows, bảo vệ paging state HTTP cursor và kiểm tra không lặp/bỏ với dataset không đổi.
11. Thực hành một schema migration khi V1/V2 cùng chạy; giải thích lợi ích của danh sách columns tường minh thay vì `SELECT *` trong prepared query.
12. Chạy benchmark so sánh lệnh đọc lặp dạng SimpleStatement và BoundStatement sau warmup, quan sát query latency/p95 và driver request metrics; không đánh giá chỉ từ một lần chạy nhỏ.
13. Mô phỏng read model Cassandra trễ sau MongoDB Order đã xác nhận; phân loại kết quả API theo nguồn có thẩm quyền và độ trễ được phép.
14. Viết test cho unavailable/timeout/schema mismatch và bảo đảm **không lỗi nào bị chuyển thành Optional.empty()**.

Một lời giải tốt trình bày rõ **query shape, partition key, bound types, consistency policy, statement lifecycle và cách phân loại outcome**. Code chạy được chưa đủ nếu write timeout bị trả là NotFound, nếu update tạo row ngoài ý muốn, hoặc nếu async paging âm thầm fetch vô hạn.

## 21. Nguyên tắc ghi nhớ

**`SimpleStatement`** gửi CQL trực tiếp và thích hợp truy vấn hiếm lặp. **`PreparedStatement`** biểu diễn hình dạng CQL đã chuẩn bị và có metadata về bind types, result columns và partition key, được giữ lâu để tái sử dụng. **`BoundStatement`** là phiên bản đã gắn giá trị của một request cụ thể và có thể gửi tới `CqlSession.execute` hoặc `executeAsync`.

Trong Java Driver 4.x, **statement là immutable**: mọi setter phải được **gán lại** hoặc xây bằng builder. Dùng typed bindings như `UUID`/`BigDecimal`/`Instant` thay vì tự ghép string; phân biệt **UNSET** với **null/tombstone**; hiểu `setPageSize` chỉ điều chỉnh network page, không phải tổng row limit.

Tính đúng đắn vẫn nằm ở **data model và invariant**: partition key đầy đủ, consistency level phù hợp, LWT khi cần CAS, idempotency khi có retry, recovery khi write timeout và nguồn quyết định rõ ràng khi MongoDB, Redis, Cassandra, Neo4j cùng tham gia. **Prepared không chữa được một truy vấn sai mô hình và một write được ACK không đồng nghĩa đã commit nguyên tử cả workflow.**

### Tài liệu kỹ thuật chính thức để đối chiếu theo phiên bản

- [Apache Cassandra Java Driver 4.x — Statement overview](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/).
- [Apache Cassandra Java Driver 4.x — Simple statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/simple/).
- [Apache Cassandra Java Driver 4.x — Prepared/bound statements](https://apache.github.io/cassandra-java-driver/4.19.0/core/statements/prepared/).
- [Apache Cassandra Java Driver 4.x — Idempotence](https://apache.github.io/cassandra-java-driver/4.19.0/core/idempotence/).
- [Apache Cassandra Java Driver 4.x — Paging](https://apache.github.io/cassandra-java-driver/4.19.0/core/paging/).
- [Apache Cassandra Java Driver 4.x — Async programming](https://apache.github.io/cassandra-java-driver/4.19.0/core/async/).
- [Apache Cassandra Java Driver 4.x — Driver performance](https://apache.github.io/cassandra-java-driver/4.19.0/core/performance/).
- [Apache Cassandra — CQL reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html).
