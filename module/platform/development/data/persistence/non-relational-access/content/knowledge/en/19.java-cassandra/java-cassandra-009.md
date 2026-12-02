# CassandraTemplate cho truy vấn hoặc cập nhật cần kiểm soát rõ

## 1. Vì sao cần CassandraTemplate khi đã có CassandraRepository?

Trong Spring Boot, một repository có thể rất tiện cho các thao tác CRUD cơ bản:

```java
public interface ProductRepository
        extends CassandraRepository<ProductRow, String> {
}
```

Tuy nhiên, nhiều yêu cầu nghiệp vụ không chỉ là “lấy hoặc lưu một entity”:

- Chỉ lấy **một số cột** cần thiết thay vì toàn bộ row.
- Cập nhật **đúng một thuộc tính** mà không gửi lại giá trị cũ của những thuộc tính khác.
- Chỉ truy vấn **một partition và một khoảng clustering key** hợp lệ.
- Phân biệt **trường không gửi**, **giá trị null** và **giá trị cần ghi**.
- Giữ TTL, consistency và phạm vi query đúng theo hợp đồng dữ liệu.
- Thực hiện cập nhật có điều kiện khi nhiều Java service cùng xử lý một khóa.
- Xác minh xem một mutation được phép tự tạo row mới hay **phải yêu cầu row đã tồn tại**.

`CassandraTemplate` trong Spring Data Cassandra là công cụ giúp kiểm soát query/update ở lớp abstraction **entity mapping**, nằm giữa repository và driver CQL thấp hơn. Nhưng điều cần nhớ là:

> **CassandraTemplate không thay đổi quy tắc Cassandra.** Truy vấn vẫn phải phù hợp partition key và mô hình lưu trữ; CQL `INSERT`/`UPDATE` thông thường vẫn có ngữ nghĩa upsert, và một mutation thành công không mặc nhiên có matched count như MongoDB.

Bài thuộc chương **Java và Cassandra** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát Java truy cập NoSQL gồm document (MongoDB), key–value (Redis), wide-column (Cassandra) và graph (Neo4j), với các quyết định liên quan read/write, consistency, lỗi, transaction và khả năng mở rộng.

Mục tiêu bài học:

1. Chọn đúng `CassandraRepository`, `CassandraTemplate`, `CqlTemplate` hay `CqlSession` theo mức kiểm soát cần thiết.
2. Xây `Query`, `Criteria`, projection và `Update` có phạm vi rõ ràng.
3. Biết Cassandra `INSERT`/`UPDATE` không mặc nhiên là create-only/update-existing.
4. Thực hiện LWT `IF NOT EXISTS`, `IF EXISTS`, `IF version = ?` khi yêu cầu atomic condition.
5. Kiểm soát TTL, null/UNSET, consistency, paging, timeout và idempotency.
6. Kiểm thử để không âm thầm tạo row, xóa cell, quét partition lớn hoặc ghi đè phiên bản mới.

## 2. Bốn cấp truy cập Cassandra từ Java

| Cấp API | Ưu thế | Giới hạn cần lưu ý | Khi chọn |
| --- | --- | --- | --- |
| **Spring Data `CassandraRepository`** | CRUD, query theo convention, entity mapping | Một số yêu cầu phức tạp khó biểu diễn tường minh; tên method không thay CQL semantics | CRUD theo primary key, mô hình truy cập rõ |
| **`CassandraTemplate`** | `Query`/`Criteria`/`Update`, lựa chọn cột, entity mapping | Không tự có transaction SQL, matched count hay query tùy ý | Truy vấn/cập nhật chọn lọc có kiểm soát |
| **`CqlTemplate` / `CqlOperations`** | CQL được kiểm soát với mapping kết quả tương ứng | Cần quản lý CQL, tên bảng/cột và bind parameters | Query chuyên biệt nhưng vẫn muốn Spring integration |
| **Java Driver `CqlSession`** | Prepared CQL, per-statement consistency, serial consistency, LWT, paging, tracing và execution profile | Nhiều chi tiết code vận hành, mapper thủ công | Khi cần điều khiển CQL/driver chính xác |

Đây là **phổ mức độ trừu tượng**, không phải bốn database khác nhau. Spring Data Cassandra sử dụng driver phù hợp ở dưới; lựa chọn template vẫn chịu các giới hạn keyspace, bảng, partition, replica và coordinator.

### 2.1. Không chuyển sang raw CQL cho mọi việc

Nếu một `Query` trên primary key và `Update.set(...)` đáp ứng yêu cầu, dùng `CassandraTemplate` thường dễ đọc, dễ test và được hưởng mapping metadata.

Nhưng nếu hợp đồng đòi:

- `INSERT ... IF NOT EXISTS`.
- `UPDATE ... IF version = ?` và đọc `[applied]`.
- Consistency/serial consistency cho từng statement.
- TTL/USING TIMESTAMP có quy tắc riêng.
- Paging state hoặc execution profile đặc biệt.
- Điều kiện CQL ít phổ biến mà template phiên bản đang dùng không biểu diễn rõ.

thì **đi xuống `CqlSession` là lựa chọn hợp lý**, không phải thất bại của thiết kế.

### 2.2. Cẩn trọng trước khác biệt phiên bản

Ví dụ dùng mô hình Spring Data Cassandra hiện đại với Cassandra Java Driver 4.x (package `com.datastax.oss.driver.api`). Tên overload/option có thể thay đổi theo phiên bản Spring Data và driver. Những ví dụ về consistency và LWT chọn `CqlSession` để phơi bày semantics chính xác; cần kiểm tra phiên bản phụ thuộc khi tích hợp.

## 3. Cassandra thiết kế bảng theo truy vấn, không theo quan hệ SQL

Trước khi viết template, cần biết query thực tế:

```text
Q1: Tìm một sản phẩm theo productId
Q2: Xem sự kiện của tài khoản trong một bucket thời gian
Q3: Lấy N sự kiện mới nhất theo thứ tự eventId
Q4: Đổi stock của một sản phẩm nếu còn hàng
Q5: Tạo một record duy nhất theo operationId
```

Với Cassandra, **partition key** xác định cách dữ liệu được phân phối; clustering key sắp xếp các row trong partition. Một truy vấn không ràng buộc partition key theo cách được Cassandra hỗ trợ có thể không khả thi hoặc rất tốn kém.

Sơ đồ:

```mermaid
flowchart TD
    API["Java request"] --> Intent{"Truy vấn gì?"}
    Intent --> PK["Có partition key hợp lệ"]
    Intent --> NOTPK["Thiếu partition key"]
    PK --> C["CassandraTemplate Query"]
    NOTPK --> REDESIGN["Thiết kế bảng theo query / index phù hợp"]
    C --> P["Coordinator định tuyến partition"]
    REDESIGN --> P
```

Không lấy tư duy MongoDB rằng một filter có thể dựa vào bất kỳ field nào rồi tự xây:

```java
// Không nên mặc định truy vấn này sẽ hợp lệ/hiệu quả:
Query query = Query.query(
    Criteria.where("description").is("Cotton")
);
```

Nếu `description` không thuộc key/query pattern được hỗ trợ hoặc không có index phù hợp, Cassandra có thể từ chối query hay yêu cầu filtering tốn kém. **CassandraTemplate không tự tạo index hay bảo đảm full scan an toàn.**

## 4. Lược đồ CQL cho ví dụ xuyên suốt

Giả sử keyspace `nosql_lab` đã được tạo với replication phù hợp datacenter hiện tại. Không áp nguyên cấu hình keyspace của môi trường dev vào production.

Bảng sản phẩm truy cập theo ID:

```sql
CREATE TABLE IF NOT EXISTS nosql_lab.products_by_id (
    product_id text PRIMARY KEY,
    name text,
    price_minor bigint,
    currency text,
    stock int,
    version bigint,
    updated_at timestamp
) WITH default_time_to_live = 0;
```

Bảng sự kiện truy cập theo tài khoản và bucket:

```sql
CREATE TABLE IF NOT EXISTS nosql_lab.events_by_account (
    account_id text,
    bucket text,
    event_id timeuuid,
    event_type text,
    payload text,
    created_at timestamp,
    PRIMARY KEY ((account_id, bucket), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

Bảng minh họa phân biệt:

- `products_by_id`: một partition/row theo `product_id`, phù hợp point read và update điều kiện.
- `events_by_account`: partition key **hai cột** `(account_id, bucket)`, clustering key `event_id`; giúp truy vấn theo tài khoản và khoảng thời gian.
- `price_minor`: số nguyên đơn vị nhỏ nhất có currency rõ; không dùng floating point tùy tiện cho tiền.
- `version`: trường do hệ thống quản lý để phối hợp CAS, không mặc nhiên trở thành optimistic locking chỉ vì tồn tại.
- `default_time_to_live = 0`: bảng không áp TTL mặc định; TTL nghiệp vụ nếu có cần do writer chỉ định.

### 4.1. Vì sao không thêm một index cho mọi field?

Một index không biến Cassandra thành relational ad-hoc query engine. Trước khi tạo index hoặc dùng `ALLOW FILTERING`, cần chứng minh truy vấn, cardinality, partition size và SLA. Với query business mới quan trọng, cách thông dụng là **thêm bảng denormalized theo access pattern** và đồng bộ bằng các mutation/event phù hợp.

### 4.2. Bảng chỉ minh họa, không phải schema migration production

Trong production cần bổ sung: kích thước partition/TTL, RF và datacenter, schema evolution, backup, consistency, quyền, dữ liệu legacy, migration và performance benchmark.

## 5. Mapping entity Spring Data Cassandra rõ ràng

Một entity cho `products_by_id`:

```java
import org.springframework.data.cassandra.core.mapping.Table;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Column;

@Table("products_by_id")
public class ProductRow {

    @PrimaryKey("product_id")
    private String productId;

    @Column("name")
    private String name;

    @Column("price_minor")
    private Long priceMinor;

    @Column("currency")
    private String currency;

    @Column("stock")
    private Integer stock;

    @Column("version")
    private Long version;

    @Column("updated_at")
    private java.time.Instant updatedAt;

    // Constructors, getters/setters theo mapping convention
}
```

Lựa chọn tên field tường minh có ích khi Java camelCase nhưng CQL dùng snake_case. Spring Data mapping có thể chuyển property path trong `Query`/`Update` sang tên cột thực tế thông qua metadata tương ứng. Với raw driver CQL, phải dùng tên CQL thật như `price_minor`.

### 5.1. Không truyền entity trực tiếp từ client vào mutation

Một HTTP PATCH có:

```json
{"name":"Áo navy"}
```

Không nên deserialize thành một `ProductRow` mới rồi gọi `template.update(entity)` hoặc repository save/insert mà không hiểu tất cả field thiếu. DTO trên không mang `stock`, `priceMinor`, `version`; nếu mapper gửi null, có thể tạo **tombstone cho những cell không hề được yêu cầu xóa**.

Tách ranh giới:

```text
HTTP DTO
   -> validate / authorize / preserve field presence
Application command
   -> choose insert vs partial update vs LWT
Spring Data Cassandra adapter
   -> Query / Update / CqlSession
Cassandra coordinator and replicas
```

### 5.2. Entity mapping không thay data validation

`@Column` và `@PrimaryKey` không tự xác nhận:

- Stock không âm.
- PriceMinor có miền/đơn vị hợp lệ.
- Currency thuộc mã cho phép.
- Version tăng đơn điệu.
- Người gọi thuộc đúng tenant.
- Dữ liệu cũ không lẫn kiểu.

Adapter/domain phải kiểm tra trước khi phát mutation; server có các ràng buộc khác SQL và không tự hiểu toàn bộ business invariant.

## 6. Inject CassandraTemplate và vòng đời session

Trong một Spring Boot application được cấu hình Spring Data Cassandra, `CassandraTemplate` có thể được inject vào service:

```java
import org.springframework.data.cassandra.core.CassandraTemplate;
import org.springframework.stereotype.Service;

@Service
public class ProductQueryService {

    private final CassandraTemplate template;

    public ProductQueryService(CassandraTemplate template) {
        this.template = template;
    }

    // Các method ví dụ ở phần sau.
}
```

Hạ tầng thường sở hữu `CqlSession` có vòng đời ứng dụng, contact points, local datacenter, authentication, TLS, pool và timeout.

**Không** tạo một `CqlSession` mới cho mỗi HTTP request: chi phí kết nối, metadata initialization và quản lý resource có thể cao; cũng có thể làm cạn pool/dồn tải Cassandra.

### 6.1. Template không phải một database transaction context

Một chuỗi:

```java
template.select(...);
template.update(...);
template.insert(...);
```

là **ba thao tác riêng** theo ngữ nghĩa Cassandra, không mặc nhiên atomic hoặc serializable chỉ vì nằm trong cùng service method.

Annotation Spring `@Transactional` vốn quen với RDBMS không tự biến các lệnh Cassandra thông thường thành transaction SQL/ACID. Phải xem transaction manager thực tế và capability của store; khi cần conditional atomicity trên một row, dùng LWT/thiết kế dữ liệu đúng phạm vi.

## 7. Truy vấn một sản phẩm bằng `Query` và `Criteria`

`CassandraTemplate` hỗ trợ truy vấn có entity mapping:

```java
import org.springframework.data.cassandra.core.query.Query;
import org.springframework.data.cassandra.core.query.Criteria;

public Optional<ProductRow> findProduct(String productId) {
    if (productId == null || productId.isBlank()) {
        throw new IllegalArgumentException("productId required");
    }

    Query query = Query.query(
        Criteria.where("productId").is(productId)
    );

    ProductRow row = template.selectOne(
        query, ProductRow.class
    );

    return Optional.ofNullable(row);
}
```

Ở đây `productId` là property Java được ánh xạ bằng `@PrimaryKey("product_id")`. Khi làm việc với API Spring Data có mapping entity, các query path nên tuân theo **mô hình property của entity**; raw CQL dùng tên column `product_id`.

### 7.1. `selectOne` khác `select`

- `selectOne(query, entityClass)` diễn đạt mong đợi một kết quả, thường phù hợp với khóa duy nhất.
- `select(query, entityClass)` trả một collection kết quả, phù hợp khi mong đợi nhiều row có giới hạn.

Đừng dùng `selectOne` cho một query có thể trả hàng triệu row chỉ để “lấy một row nào đó”. Nếu cần một row cụ thể, khóa/ordering phải xác định rõ ý định.

### 7.2. `Optional.empty()` không phải cách xử lý lỗi kết nối

`selectOne` trả `null` khi không có row theo kết quả query; service có thể map thành Optional. Nhưng nếu Cassandra báo timeout, unavailable, authentication failure hoặc deserialization lỗi, **không bắt tất cả exception rồi trả Optional.empty()**.

Không tìm thấy và không biết kết quả đọc là hai trạng thái khác nhau.

### 7.3. Kiểm tra consistency ở query cần business guarantee

Một successful read có thể được phục vụ theo consistency level mặc định của driver/session/statement. Nếu service yêu cầu `LOCAL_QUORUM` thay vì `LOCAL_ONE`, phải **cấu hình hoặc điều khiển rõ** qua execution profile/statement được hỗ trợ; không suy từ `CassandraTemplate.selectOne` rằng mọi read mặc định là quorum.

## 8. Truy vấn collection và giới hạn phân trang

```java
Query query = Query.query(
    Criteria.where("productId").is("P-101")
);

List<ProductRow> rows = template.select(
    query, ProductRow.class
);
```

`select` tiện cho kết quả nhỏ, nhưng không phải API streaming vô hạn được bảo vệ bộ nhớ tự động ở mọi cách dùng. Nếu một query có thể trả hàng chục nghìn sự kiện, materialize toàn bộ thành List là rủi ro.

Với bảng `events_by_account` cần query theo **đủ partition key** và sắp xếp theo clustering đã thiết kế. Tùy mapping embedded primary key, cách biểu diễn criteria có thể khác; ở phần yêu cầu CQL chi tiết ta dùng prepared statement qua `CqlSession` để không nhập nhằng tên key hay query plan.

### 8.1. Limit là số row trả về, không phải chi phí server

Một CQL:

```sql
SELECT event_id, event_type
FROM nosql_lab.events_by_account
WHERE account_id = ?
  AND bucket = ?
LIMIT 50;
```

chỉ giới hạn số row live trả về, không cam kết server duyệt đúng 50 cell nếu có nhiều tombstone hoặc nhiều SSTable. Giới hạn `LIMIT` cũng không tạo stable cursor khi có concurrent writes.

### 8.2. Offset paging kiểu SQL không phù hợp

Cassandra driver thường dùng **paging state/token** thay vì database tự scan và bỏ `OFFSET N` rows theo số trang. Không giả lập “trang 100” bằng cách tải 99 trang trước rồi bỏ qua trừ khi tải nhỏ và chấp nhận chi phí.

Nếu API cần cursor, truyền một token có kiểm soát cùng query parameters; không nhầm token với authorization token. Hết hạn/thay đổi query, topology/driver version có thể ảnh hưởng khả năng reuse tùy chính sách driver.

## 9. Projection: chỉ lấy cột ứng dụng thật sự cần

Nếu màn hình chỉ cần `productId`, `name` và `stock`, tránh đọc toàn bộ `priceMinor/currency/metadata` chỉ để bỏ đi sau serialize.

Khái niệm query projection:

```sql
SELECT product_id, name, stock
FROM nosql_lab.products_by_id
WHERE product_id = ?;
```

Spring Data Cassandra có hỗ trợ chọn cột/projection theo các API/mapping phù hợp với phiên bản. Khi cần kiểm soát chính xác CQL và kết quả DTO, dùng prepared statement + mapper tường minh là lựa chọn đáng cân nhắc:

```java
public record ProductSummary(
    String id,
    String name,
    int stock
) {}

PreparedStatement ps = session.prepare(
    "SELECT product_id, name, stock " +
    "FROM nosql_lab.products_by_id " +
    "WHERE product_id = ?"
);

Row row = session.execute(ps.bind("P-101")).one();

ProductSummary summary = null;
if (row != null) {
    summary = new ProductSummary(
        row.getString("product_id"),
        row.getString("name"),
        row.getInt("stock")
    );
}
```

`session` trong ví dụ này là `com.datastax.oss.driver.api.core.CqlSession` đã được inject/configured. Nếu schema cho phép null ở `stock`, phải check `row.isNull("stock")` trước `getInt` và chọn contract tương ứng.

### 9.1. Không map projection thiếu field thành entity đầy đủ rồi save

Một entity chỉ được hydrate `productId/name/stock` từ query projection không phải snapshot đầy đủ. Đưa nó vào lệnh ghi toàn entity có thể làm mất những cột không được đọc hoặc ghi tombstone ngoài dự kiến.

Trả DTO riêng cho read model; update dùng **commands chọn lọc**.

## 10. `Update` với CassandraTemplate: thay đổi đúng field cần sửa

Một use case chỉ đổi tên:

```java
import org.springframework.data.cassandra.core.query.Update;

public void renameProduct(
    String productId,
    String newName
) {
    if (newName == null || newName.isBlank()) {
        throw new IllegalArgumentException(
            "name must not be blank"
        );
    }

    Query query = Query.query(
        Criteria.where("productId").is(productId)
    );

    Update update = Update.empty()
        .set("name", newName);

    template.update(query, update, ProductRow.class);
}
```

Đường này diễn đạt **một CQL update operator nhắm vào cột name**, thay vì lưu lại toàn bộ dữ liệu của entity cũ. Nó giúp tránh mang `stock`, `priceMinor` hoặc `currency` vào mutation khi request không định sửa.

### 10.1. Nhưng UPDATE mặc định có thể tạo row mới!

Trong Cassandra, CQL `UPDATE` thông thường có tính **upsert** theo primary key. Nếu `P-101` chưa tồn tại:

```sql
UPDATE nosql_lab.products_by_id
SET name = 'Áo navy'
WHERE product_id = 'P-101';
```

nó có thể tạo dữ liệu cho khóa đó với chỉ `name` có giá trị. Những cột `stock`/`currency` khác sẽ thiếu/null theo kết quả đọc.

Vì vậy câu “rename only existing product” **không được bảo đảm** chỉ bằng tên `update` hay filter primary key!

Nếu nghiệp vụ bắt buộc:

> Chỉ sửa khi record tồn tại, không được tự tạo record mới.

thì cần **conditional update `IF EXISTS`** với kết quả `[applied]`, hoặc thiết kế một command được bảo vệ bằng cơ chế nguồn phù hợp. Tầng template thường không trả `matchedCount` tương đương MongoDB để dùng như bằng chứng tồn tại.

### 10.2. Update từng field có thể giảm lost update nhưng không bảo vệ mọi xung đột

Hai request cùng cập nhật:

```text
A: SET name = "Áo navy"
B: SET stock = 11
```

nếu là hai cột khác nhau, không cần copy trạng thái cũ của cột kia. Điều này thường tránh loại ghi đè toàn row do mapper tạo ra.

Nhưng:

```text
A: SET name = "Áo navy"
B: SET name = "Áo đen"
```

vẫn cạnh tranh theo write timestamp. Nếu business cần ngăn B ghi đè khi đã thay đổi từ lúc B đọc, dùng **LWT/CAS** hoặc mô hình xung đột có chủ đích. Partial update không phải optimistic locking tự động.

## 11. Không nhầm `insert` với create-only như MongoDB

Trong MongoDB, `insertOne` thường từ chối khi `_id` trùng. Trong Cassandra, **CQL INSERT không kèm điều kiện** là một mutation kiểu upsert:

```sql
INSERT INTO nosql_lab.products_by_id (
    product_id, name, stock
) VALUES ('P-101', 'Áo xanh', 10);
```

Gửi thêm:

```sql
INSERT INTO nosql_lab.products_by_id (
    product_id, name, stock
) VALUES ('P-101', 'Áo đen', 12);
```

không mặc nhiên sinh duplicate key error. Các cell được ghi lại theo reconciliation timestamp. **Không** chuyển một use case create-only từ MongoDB sang:

```java
template.insert(product);
```

và mặc định đã có unique create semantics.

### 11.1. Nếu yêu cầu “chỉ tạo khi chưa tồn tại”

Dùng CQL conditional:

```sql
INSERT INTO nosql_lab.products_by_id (
    product_id, name, stock, version
) VALUES (?, ?, ?, ?)
IF NOT EXISTS;
```

Đây là một **lightweight transaction (LWT)**, dùng giao thức đồng thuận (Paxos-family theo Cassandra version) để quyết định điều kiện và tránh hai create cùng thắng tại một khóa trong các điều kiện hỗ trợ.

LWT tốn round trips/coordination hơn mutation thường; không dùng cho toàn bộ ingest nếu không cần cạnh tranh create-only.

### 11.2. Không dùng exists-then-insert để thay LWT

```java
if (!template.exists(
    Query.query(Criteria.where("productId").is(id)),
    ProductRow.class
)) {
    template.insert(product);
}
```

Hai requests có thể cùng thấy không tồn tại rồi cùng insert; vì CQL INSERT không có điều kiện, kết quả là cạnh tranh timestamp trên các cell. **Read trước rồi write sau không phải atomic check-and-insert.**

### 11.3. Tại sao INSERT thiếu trường có thể làm hỏng aggregate?

Nếu một create request chỉ ghi `productId/name`, các cột bắt buộc theo domain `stock/currency` không tự được Cassandra bắt buộc NOT NULL như nhiều schema SQL. Cần validate command trước khi ghi và cân nhắc một kiểu row/validation rõ hơn.

## 12. LWT `IF NOT EXISTS` qua Java Driver: đọc `[applied]`

Đối với create-only, một adapter có thể dùng `CqlSession`:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.consistency.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public boolean createOnly(
    CqlSession session,
    String id,
    String name,
    int stock
) {
    PreparedStatement ps = session.prepare(
        "INSERT INTO nosql_lab.products_by_id " +
        "(product_id, name, stock, version) " +
        "VALUES (?, ?, ?, ?) IF NOT EXISTS"
    );

    BoundStatement statement = ps.bind(
        id, name, stock, 1L
    ).setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    ).setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL
    );

    Row row = session.execute(statement).one();
    if (row == null) {
        throw new IllegalStateException("Missing LWT result");
    }
    return row.getBoolean("[applied]");
}
```

`createOnly` là method minh họa trong adapter; khi triển khai nên giữ `PreparedStatement` được reuse, không `prepare` lại mỗi request. Cần cấu hình `local datacenter` và replication đủ cho `LOCAL_QUORUM/LOCAL_SERIAL`.

### 12.1. Diễn giải kết quả

- `[applied] = true`: điều kiện create-only được áp dụng theo response/consistency.
- `[applied] = false`: một row tương ứng đã tồn tại theo điều kiện LWT; không có create từ statement này.
- Timeout/unavailable: **không** tự coi là false. Outcome có thể chưa rõ.
- Một payload trùng `id` chưa chứng minh cùng business intent; cần operation ID nếu phải retry sau timeout.

### 12.2. Không dùng LWT cho mọi read/write

LWT có chi phí và contention. Nếu ứng dụng lưu một luồng sự kiện immutable với event IDs đảm bảo duy nhất từ nguồn và có idempotency khác, mutation thường có thể phù hợp hơn. Chọn LWT khi **điều kiện atomic** thật sự cần được bảo vệ.

## 13. Cập nhật có điều kiện `IF EXISTS` để không tự tạo row

Nếu update phải chỉ xảy ra khi sản phẩm đã có:

```sql
UPDATE nosql_lab.products_by_id
SET name = ?
WHERE product_id = ?
IF EXISTS;
```

Trong Java:

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.products_by_id " +
    "SET name = ? WHERE product_id = ? IF EXISTS"
);

BoundStatement bound = ps.bind(
    "Áo navy", "P-101"
).setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
).setSerialConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_SERIAL
);

Row row = session.execute(bound).one();
boolean applied = row != null
    && row.getBoolean("[applied]");
```

Nếu `applied=false`, mutation conditional không được áp dụng. Nhưng nếu request trả timeout sau khi gửi, vẫn có thể là `UNKNOWN` chứ không thể khẳng định “không tồn tại”.

### 13.1. IF EXISTS không bảo vệ lost update của cùng cột

Hai request đều có thể nhìn thấy record đã tồn tại và cùng update name; **IF EXISTS** không kiểm tra version cũ của request. Nếu phải chống overwrite, dùng thêm điều kiện phiên bản/giá trị trong LWT.

### 13.2. Condition được kiểm tra tại Cassandra, không phải Java

Đọc `exists` ở Java rồi gọi update không điều kiện vẫn có race. **Một statement có `IF EXISTS`** đặt kiểm tra tồn tại và update vào phạm vi conditional write theo ngữ nghĩa CQL.

## 14. CAS với version: kiểm soát update khi hai client cùng sửa

Giả sử row:

```text
product_id=P-101
name="Áo xanh"
stock=12
version=7
```

Hai client đọc version 7, cùng định cập nhật. Một statement:

```sql
UPDATE nosql_lab.products_by_id
SET name = ?,
    version = ?
WHERE product_id = ?
IF version = ?;
```

Trong Java Driver:

```java
PreparedStatement cas = session.prepare(
    "UPDATE nosql_lab.products_by_id " +
    "SET name = ?, version = ? " +
    "WHERE product_id = ? IF version = ?"
);

long expectedVersion = 7L;
long nextVersion = Math.addExact(expectedVersion, 1L);

BoundStatement bound = cas.bind(
    "Áo navy",
    nextVersion,
    "P-101",
    expectedVersion
).setConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_QUORUM
).setSerialConsistencyLevel(
    DefaultConsistencyLevel.LOCAL_SERIAL
);

Row resultRow = session.execute(bound).one();
if (resultRow == null) {
    throw new IllegalStateException("Missing LWT result");
}

if (!resultRow.getBoolean("[applied]")) {
    // Version không còn khớp, hoặc row không có
    // version theo điều kiện đã kiểm tra.
    throw new ProductConflictException("Stale version");
}
```

`ProductConflictException` là exception nghiệp vụ do dự án định nghĩa. Cần kiểm tra version đầu vào không âm và chính sách migration nếu record cũ chưa có version.

### 14.1. Không suy từ một trường `version` rằng template tự dùng CAS

Chỉ vì entity có property `version` hoặc annotation liên quan Spring Data không có nghĩa **mọi** lời gọi `template.update(query, update, ...)` sẽ tự đưa `IF version = ?`.

Hành vi optimistic locking qua `@Version`/entity lifecycle tùy khả năng Spring Data Cassandra và đường API ở phiên bản thực tế; nếu correctness phụ thuộc CAS, hãy kiểm tra **CQL phát ra và result `[applied]`**, không dựa trên giả định.

### 14.2. CAS là đồng thuận có điều kiện, không tự là giao dịch xuyên nhiều bảng

LWT bảo vệ điều kiện của một statement/partition theo ngữ nghĩa Cassandra, nhưng không tạo transaction tổng quát gồm:

```text
CAS products_by_id
INSERT audit_by_user
PUBLISH to Kafka
UPDATE Redis
```

Nếu need all-or-nothing xuyên các hệ, phải đổi ranh giới dữ liệu hoặc thiết kế workflow/event với idempotency và đối soát.

### 14.3. CAS thất bại và timeout phải khác mã lỗi

- LWT có response `[applied]=false` → **CONFLICT/NOT_APPLIED**.
- LWT có response `[applied]=true` → áp dụng theo mức acknowledgment.
- Timeout/connection failure sau gửi → có thể **UNKNOWN**, phải đối soát theo operation ID hoặc trạng thái đủ bằng chứng.
- Không cho retry CAS vô hạn với expectedVersion cũ rồi tự nâng version để cưỡng bức ghi.

## 15. Update trong Cassandra không có `matchedCount` như MongoDB

Một đoạn MongoDB:

```java
UpdateResult r = mongoCollection.updateOne(filter, update);
long matched = r.getMatchedCount();
```

không thể bê nguyên ý nghĩa sang CassandraTemplate. CQL `UPDATE` không điều kiện thường biểu diễn upsert mutation và không trả **số row matching** theo kiểu MongoDB.

Ví dụ:

```sql
UPDATE nosql_lab.products_by_id
SET stock = 8
WHERE product_id = 'P-404';
```

Nếu `P-404` chưa từng tồn tại, mutation có thể làm xuất hiện row một phần với `stock=8`, thay vì kết quả 0 matched.

### 15.1. Những câu hỏi phải định nghĩa trước khi update

1. Cho phép **upsert** khi không có row không?
2. Nếu không, có cần `IF EXISTS`?
3. Nếu cạnh tranh sửa cùng cột, có cần `IF version = ?`?
4. Nếu không tìm thấy, service muốn báo NOT_FOUND hay conflict?
5. Nếu timeouts, làm sao biết statement có thể đã áp dụng không?
6. Cần dữ liệu trả về sau update hay chỉ cần một acknowledgment?

Một API “cập nhật profile” không nên mặc định thành “tạo profile mới với hai cột” chỉ vì dùng `template.update`.

### 15.2. SELECT sau UPDATE không phải bằng chứng commit của chính request

Nếu client đọc lại và thấy `name="Áo navy"`, một writer khác có thể đã ghi cùng giá trị. Nếu cần xác nhận một intent sau timeout, lưu operation ID/generation hoặc sử dụng conditional workflow có bằng chứng.

## 16. PATCH: phân biệt field thiếu, null và giá trị mới

Một API PATCH có ba ý định:

```json
{}
```

Nghĩa là không sửa `name`.

```json
{"name": null}
```

Theo contract của API có thể nghĩa là **xóa name**, tạo tombstone trong Cassandra.

```json
{"name": "Áo navy"}
```

Nghĩa là gán giá trị mới.

Trong Cassandra, bind CQL NULL cho regular column có thể **xóa giá trị bằng tombstone**, không giống BSON Null có hiện diện trong MongoDB. Nếu request không gửi field, adapter không được tự set null.

### 16.1. Dùng Update chỉ cho field cần ghi

Một kiểu command ba trạng thái:

```java
public sealed interface FieldChange<T>
        permits Keep, Clear, SetValue {}

public record Keep<T>() implements FieldChange<T> {}

public record Clear<T>() implements FieldChange<T> {}

public record SetValue<T>(T value) implements FieldChange<T> {
    public SetValue {
        java.util.Objects.requireNonNull(value);
    }
}
```

Chuyển sang `Update`:

```java
static Update nameUpdate(FieldChange<String> change) {
    Update update = Update.empty();

    if (change instanceof Keep<?>) {
        return update;
    }
    if (change instanceof Clear<?>) {
        update.set("name", null);
        return update;
    }
    if (change instanceof SetValue<?> set) {
        String value = (String) set.value();
        if (value.isBlank()) {
            throw new IllegalArgumentException("Blank name");
        }
        return update.set("name", value);
    }

    throw new IllegalArgumentException("Unsupported patch");
}
```

Đây là mô hình hóa **ý định**; serialization cụ thể của `Update.set(..., null)` cần test trên Spring Data version đang chạy. Khi cần kiểm soát chính xác CQL NULL/UNSET, dùng driver prepared statement và binding tường minh.

Nếu không có field nào thay đổi, **không gửi một UPDATE rỗng**.

### 16.2. BoundStatementBuilder phân biệt NULL và UNSET

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.products_by_id " +
    "SET name = ?, currency = ? WHERE product_id = ?"
);

BoundStatementBuilder b = ps.boundStatementBuilder();
b.setString(0, "Áo navy");
b.unset(1);       // Không sửa currency.
b.setString(2, "P-101");

session.execute(b.build());
```

Nếu dùng `b.setToNull(1)`, CQL có thể xóa `currency` và tạo tombstone. Nếu API đã quy định null là “xóa”, đây là điều có chủ đích; nếu field thiếu nghĩa “giữ nguyên”, phải dùng UNSET hoặc bỏ field khỏi câu lệnh.

**Khác biệt liên kho:** Cassandra Driver `unset(index)` nghĩa là không mutation cột; MongoDB `$unset` lại là một update chủ động xóa field. Đừng bê nguyên tên operator giữa hai adapter.

### 16.3. Tombstone storm do mapper sai

Một DTO có 20 field nullable, client chỉ gửi 1 field; mapper tự bind NULL cho 19 field còn lại. Mỗi request có thể sinh nhiều deletion markers và mất dữ liệu. Khi số request tăng, read tombstone scanning và compaction bị tác động.

Giải pháp: giữ thông tin **field presence**, whitelist fields được PATCH, test CQL thực tế và kiểm tra metrics tombstone.

## 17. TTL: cập nhật một cột có thể thay hạn sử dụng của nó

Cassandra TTL là số giây gắn với value được ghi. CQL minh họa:

```sql
UPDATE nosql_lab.products_by_id
USING TTL 3600
SET name = 'Tên khuyến mãi'
WHERE product_id = 'P-101';
```

Điều này ghi `name` với TTL một giờ. Những cột khác có thể không có TTL hoặc TTL riêng, nên row không tự được xóa đồng loạt theo một “TTL của entity”.

Một query/update chọn lọc đơn giản có thể dùng template:

```java
template.update(
    Query.query(Criteria.where("productId").is("P-101")),
    Update.empty().set("name", "Áo navy"),
    ProductRow.class
);
```

Nếu use case cần `USING TTL` chính xác, dùng options được hỗ trợ bởi phiên bản Spring Data hoặc prepared CQL để tránh nhập nhằng:

```java
PreparedStatement ps = session.prepare(
    "UPDATE nosql_lab.products_by_id " +
    "USING TTL ? SET name = ? WHERE product_id = ?"
);

BoundStatement bound = ps.bind(
    3600, "Áo navy", "P-101"
);

session.execute(bound);
```

### 17.1. TTL ngắn làm row biến mất, nhưng không dọn disk ngay

Khi TTL hết, giá trị được coi là không còn live; expired cells/tombstones có thể còn trong SSTables. Grace, repair và compaction quyết định lúc nào an toàn thu hồi dung lượng. Không dùng TTL như cam kết đã xóa bytes ngay hoặc đã xóa mọi backup.

### 17.2. Retry một TTL tương đối có thể gia hạn ngoài ý định

Một token phải hết hạn đúng 12:00. Attempt lúc 11:00 ghi TTL 3600 nhưng mất ACK. Attempt lặp lúc 11:30 với TTL 3600 có thể khiến token sống tới 12:30.

Domain nên giữ **`expiresAt` tuyệt đối**; adapter tính số giây còn lại cho từng attempt, kiểm tra đã hết hạn và dùng operation ID/version để đối soát nếu lần đầu có thể đã commit.

### 17.3. TTL không dành cho Cassandra counter column như regular value

Counter có quy tắc riêng; không giả định `USING TTL` dùng được cho counter. Nếu cần counter theo cửa sổ thời gian, hãy thiết kế data model hoặc bucket phù hợp.

## 18. Tồn kho, counter và read-modify-write có race

Một anti-pattern:

```java
ProductRow p = template.selectOne(
    Query.query(Criteria.where("productId").is("P-101")),
    ProductRow.class
);

// Hai request cùng đọc stock=12, cùng tính next=11.
int next = p.getStock() - 1;
// Update stock = next không có điều kiện sẽ mất một decrement.
```

Cassandra regular column `int stock` không phải phép tăng/giảm nguyên tử như MongoDB `$inc` hoặc Redis `DECR`. Counter columns của Cassandra có cách update riêng, nhưng không tự hỗ trợ bất biến stock≥0 hay exactly-once khi client timeout.

Nếu yêu cầu chỉ trừ hàng khi version đang đúng:

```sql
UPDATE nosql_lab.products_by_id
SET stock = ?, version = ?
WHERE product_id = ?
IF version = ?;
```

Java đọc stock=12, version=7, tính nextStock=11, nextVersion=8, dùng LWT. Một client khác có expectedVersion=7 sẽ không tự thắng đồng thời sau khi version thay đổi.

### 18.1. LWT không giải quyết idempotency toàn workflow

Nếu cập nhật stock thành công nhưng ACK mất, retry với version 7 có thể nhận conflict. Điều đó không chứng minh lần đầu thất bại; có thể **chính intent đó** đã trừ stock. Cần reservationId/operationId và nguồn bằng chứng để trả lại kết quả cũ khi retry.

### 18.2. Hot partition do LWT contention

Một SKU nhận hàng nghìn request/giây cùng chạy LWT trên một partition có thể gặp contention, latency tăng và timeout. Tăng pool hay retry nhiều hơn không giải quyết bản chất. Cân nhắc queue điều phối, mô hình inventory reservation theo bucket, ledger giao dịch phù hợp hoặc thay business consistency model nếu được cho phép.

## 19. Consistency level: một query template không luôn mặc định đáp ứng SLO

Cassandra cho phép chỉ định consistency của từng statement. Một số mức phổ biến:

| CL | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `LOCAL_ONE` | Một replica ở local DC | Có thể thấy giá trị chưa mới nhất khi replica lag |
| `LOCAL_QUORUM` | Quorum replica trong local DC | Tăng chi phí so với LOCAL_ONE |
| `ONE`/`QUORUM` | Theo replication topology | Không tự sửa schema/timestamp |
| `ALL` | Đòi tất cả replica phù hợp | Kém khả dụng khi replica lỗi |
| `SERIAL`/`LOCAL_SERIAL` | Serial consistency trong LWT | Không phải chế độ thần kỳ cho mọi ordinary read/write |

Với local RF=3, quorum là 2 replica; với RF khác, lấy \(\lfloor RF/2 \rfloor+1\) theo phạm vi tương ứng.

### 19.1. Kiểm soát per-statement với driver

```java
PreparedStatement read = session.prepare(
    "SELECT name, stock FROM nosql_lab.products_by_id " +
    "WHERE product_id = ?"
);

BoundStatement stmt = read.bind("P-101")
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    );

Row row = session.execute(stmt).one();
```

Với `CassandraTemplate`, consistency có thể đến từ session/driver execution profile và options hỗ trợ ở phiên bản Spring Data. Nếu CL là một phần **hợp đồng kiểm chứng được**, đừng suy từ tên `selectOne`; kiểm tra cấu hình statement thực và dùng driver khi cần.

### 19.2. Quorum không sửa timestamp sai hoặc zombie tombstone

Một giá trị có write timestamp ở tương lai hoặc tombstone bị purge không an toàn không tự sửa chỉ bằng `LOCAL_QUORUM`. Consistency level, repair, write timestamps và failure model phải được đánh giá cùng nhau.

### 19.3. Serial consistency có phạm vi riêng

`LOCAL_SERIAL` sử dụng cho LWT với phạm vi local DC, khác consistency level thông thường. Chọn `SERIAL` hay `LOCAL_SERIAL` theo topology đa DC và yêu cầu, không đặt serial cho mọi query rồi mặc định đã có transaction mạnh xuyên mọi shard.

## 20. Paging: `select` List và `setPageSize` không phải cùng mục đích

`CassandraTemplate.select(...)` dễ dùng với một tập kết quả nhỏ. Với hàng triệu events theo tài khoản, cần paging/backpressure.

CQL theo partition:

```sql
SELECT event_id, event_type, payload
FROM nosql_lab.events_by_account
WHERE account_id = ?
  AND bucket = ?;
```

Driver API:

```java
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

SimpleStatement st = SimpleStatement.builder(
    "SELECT event_id, event_type, payload " +
    "FROM nosql_lab.events_by_account " +
    "WHERE account_id = ? AND bucket = ?"
).addPositionalValues(
    "A-101", "2026-11"
).setPageSize(100).build();

ResultSet result = session.execute(st);

for (Row event : result) {
    // Sync iterator có thể tải page tiếp khi cần.
    consumeEvent(event);
}
```

`consumeEvent` là hàm của ứng dụng. `setPageSize(100)` giới hạn lượng rows trong **một lần fetch**, không ngăn vòng lặp đọc hết tất cả pages.

### 20.1. Cursor và query identity

Nếu API chỉ trả 100 events/lần, cần dừng sau page phù hợp và quản lý paging state được driver hỗ trợ. Cursor phải gắn với đúng query, account/tenant, bucket và chính sách access; không dùng cursor như authentication token hoặc coi nó là snapshot bất biến giữa các concurrent writes.

Không giả lập `OFFSET 100000` bằng cách scan 1000 pages rồi bỏ qua.

### 20.2. LIMIT không giới hạn tombstone scan

`LIMIT 50` giới hạn số row live trả, không bảo đảm chỉ cần đọc 50 cells nếu partition có nhiều expired/deleted values. Đo partition size, tombstone scan và P99; tránh dùng `ALLOW FILTERING` như cách “giải quyết” query không có key.

## 21. Khi nào cần CqlTemplate hoặc CqlSession?

`CassandraTemplate` có lợi khi ánh xạ entity, xây query/update chọn lọc. `CqlTemplate`/`CqlOperations` hợp lý nếu cần câu CQL tường minh và row mapping theo Spring; driver `CqlSession` thích hợp khi yêu cầu:

- `IF EXISTS`/`IF NOT EXISTS` hoặc `IF version=?` và phản hồi `[applied]`.
- CL/serial CL theo từng statement.
- Prepared statement được reuse và execution profile.
- Paging state, tracing, custom idempotence policy.
- TTL/các options CQL phức tạp ở phiên bản template chưa biểu diễn rõ.

Cả ba hướng đều dùng cùng Cassandra data model, và đều cần **bind parameters**. Không nối trực tiếp `id` hoặc tên filter từ HTTP request vào chuỗi CQL.

### 21.1. CqlSession nên sống theo vòng đời ứng dụng

Không `CqlSession.builder().build()` cho mỗi request. Dùng singleton/session bean được cấu hình contact points, local datacenter, auth/TLS và connection pool, đóng ở shutdown.

PreparedStatement nên được reuse cho cùng CQL/schema; khi schema thay đổi phải xem chiến lược reprepare và metadata phù hợp.

### 21.2. Một adapter LWT tường minh

```java
@Service
public final class ProductCasAdapter {
    private final CqlSession session;
    private final PreparedStatement renameCas;

    public ProductCasAdapter(CqlSession session) {
        this.session = session;
        this.renameCas = session.prepare(
            "UPDATE nosql_lab.products_by_id " +
            "SET name = ?, version = ? " +
            "WHERE product_id = ? IF version = ?"
        );
    }

    public boolean rename(
        String id, String name, long expectedVersion
    ) {
        long next = Math.addExact(expectedVersion, 1L);

        BoundStatement stmt = renameCas.bind(
            name, next, id, expectedVersion
        ).setConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_QUORUM
        ).setSerialConsistencyLevel(
            DefaultConsistencyLevel.LOCAL_SERIAL
        );

        Row result = session.execute(stmt).one();
        if (result == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return result.getBoolean("[applied]");
    }
}
```

Đoạn code minh họa hành vi CAS; production còn cần validate, owner/tenant, phân loại timeout và idempotency. `[applied]` là trường đặc biệt của **conditional statement**, không phải cột phải thêm vào CQL table.

## 22. Async/reactive không thay thế kiểm soát tải

Java Driver hỗ trợ `executeAsync` và Spring Data Cassandra có reactive API trong các môi trường phù hợp.

```java
CompletionStage<AsyncResultSet> task =
    session.executeAsync(bound);

task.whenComplete((result, error) -> {
    if (error != null) {
        // Timeout, unavailable, invalid query... theo exception.
        return;
    }
    // Process page và fetchNextPage theo API driver.
});
```

Cần import `CompletionStage` và `AsyncResultSet` từ thư viện tương ứng. Ví dụ chỉ minh họa callback; không phải implementation đầy đủ của một async ingestion pipeline.

### 22.1. Không phát 100.000 requests đồng thời vô hạn

Async giúp thread không block nhưng vẫn có request queue, coordinator limit, connection pool, in-flight memory và hot partition. Nên áp:

- Giới hạn concurrency và số in-flight.
- Deadline tổng và backpressure.
- Phân bố partition key tốt.
- Retry budget/backoff/jitter.
- Kết quả theo operation ID.
- Metrics P95/P99 latency, request queue và overload.

Một reactive chain `flatMap` không tự cho transaction/rollback giữa nhiều mutation. Muốn tuần tự theo key hoặc business ordering, phải thiết kế ràng buộc rõ.

## 23. Retry policy, idempotency và timeout sau gửi

| Mutation | Retry có thể gây gì? | Cách suy nghĩ |
| --- | --- | --- |
| `UPDATE SET name="X"` | Thường cùng state nếu không có writer khác; retry muộn có thể ghi lùi | Cần version khi có concurrency |
| `INSERT` thường | Upsert lại cell, không create-only | ID + expected schema/intent |
| `INSERT IF NOT EXISTS` | Retry có thể trả not-applied | Không chứng minh attempt đầu thất bại |
| `UPDATE IF version=7` | Retry có thể conflict | Có thể do chính mình đã tăng version |
| `USING TTL 3600` | Retry có thể gia hạn TTL | Lưu absolute expiresAt |
| `DELETE` | Có thể xóa record tái tạo cùng ID | Generation/version/operation ID |
| Counter increment | Có thể cộng hai lần khi attempt lặp | Không retry mù |

### 23.1. `setIdempotent(true)` là một tuyên bố của ứng dụng

Driver 4 có thể dùng thông tin idempotence của statement để quyết định retry/speculative execution theo cấu hình:

```java
BoundStatement statement = ps.bind(
    "Áo navy", "P-101"
).setIdempotent(true);
```

Chỉ bật `true` khi **ngữ nghĩa nghiệp vụ thật sự cho phép phát lại** trong các điều kiện đồng thời và timeout. Một CQL `SET` tưởng chừng idempotent vẫn có thể ghi lùi trạng thái nếu request cũ được gửi lại sau request mới.

### 23.2. Đừng lồng retry ở driver, Spring và gateway

Nếu mỗi tầng thử 3 lần, số attempts xuống Cassandra có thể khuếch đại vượt dự kiến. Cần một retry owner ở use case, giới hạn attempts/deadline, giữ operation ID ổn định, và tránh retry conflict/validation như lỗi mạng.

### 23.3. Trạng thái UNKNOWN không có nghĩa NOT_APPLIED

```text
Java gửi conditional UPDATE
Cassandra áp dụng thành công
Kết nối mất trước response
Java thấy timeout
```

Client không thể mặc định mutation chưa chạy. Nếu retry cùng expectedVersion gặp `[applied]=false`, chưa chắc đó là xung đột từ người khác. Cần operation ledger hoặc cách xác minh intent phù hợp nếu API yêu cầu kết quả chính xác.

### 23.4. Status theo ý định

Một response domain nên phân biệt:

```java
public enum WriteOutcome {
    APPLIED,
    NOT_APPLIED,
    NOT_FOUND,
    VERSION_CONFLICT,
    REJECTED,
    UNKNOWN
}
```

Không map mọi exception thành Boolean false. LWT không applied khác timeout; lỗi CQL invalid khác overload/unavailable.

## 24. Phân loại lỗi Cassandra tại adapter

Một adapter tốt không chỉ bắt exception để log rồi trả false. Nó phải phân biệt **kết quả nghiệp vụ** với **tình trạng không thể xác định kết quả storage**.

| Tình huống | Bằng chứng | Trả về/ứng xử |
| --- | --- | --- |
| `SELECT` không có row với response hợp lệ | Query đã trả kết quả rỗng theo CL | `NOT_FOUND` tại thời điểm đọc |
| LWT `[applied]=false` | Điều kiện không thỏa | `CONFLICT`/`ALREADY_EXISTS` theo command |
| LWT `[applied]=true` | Statement đã được ACK theo CL | `APPLIED` theo guarantee đã cấu hình |
| Invalid CQL/binding/type | Server hoặc driver từ chối request | `REJECTED`/lỗi lập trình, không retry mù |
| Unauthorized/authentication | Không có quyền truy cập | Lỗi security/config, không giả vờ NOT_FOUND |
| Request timeout khi SELECT | Client không có read result đủ tin cậy | `UNKNOWN_READ`/temporary unavailable |
| Write timeout/transport loss | Mutation có thể đã được xử lý | `UNKNOWN_WRITE` và đối soát |
| Replica unavailable | Không đạt CL/mức phục vụ yêu cầu | Temporary unavailable, fail safely |
| Overload/backpressure | Kho quá tải hoặc client queue đầy | Giới hạn/tạm dừng retry, theo deadline |
| Codec mapping failure | Không decode dữ liệu theo schema | Data integrity error, không trả giá trị mặc định |

### 24.1. Vì sao exception type chưa đủ để suy commit?

Một timeout tại coordinator sau khi gửi các mutations tới replicas có thể xuất hiện khi một phần write được áp dụng. Một lỗi trước khi CQL được gửi có thể chắc chắn không commit, nhưng việc phân biệt đòi **bằng chứng từ driver/tầng transport**, không suy chỉ từ tên chung “timeout”.

LWT cũng có thể hoàn tất rồi response bị mất. Không gán mọi timeout thành `NOT_APPLIED`.

### 24.2. Quy tắc mapping sang HTTP API

Một chính sách tham khảo:

- `NOT_FOUND` từ một read hợp lệ → HTTP 404 nếu quyền cho phép.
- `ALREADY_EXISTS` hoặc `VERSION_CONFLICT` đã có bằng chứng → HTTP 409 hoặc HTTP 412 với If-Match.
- Validation sai → HTTP 400 hoặc 422 tùy API.
- Cassandra tạm không sẵn sàng → HTTP 503/timeout rõ.
- Write `UNKNOWN` → trả trạng thái chưa xác minh hoặc operation ID cho quy trình reconciliation; không báo chắc chắn rollback.

HTTP status là contract sản phẩm; không có mapping cứng duy nhất cho mọi ứng dụng.

### 24.3. Không nuốt lỗi vào `Optional.empty()`

```java
// Anti-pattern:
try {
    return Optional.ofNullable(
        template.selectOne(query, ProductRow.class)
    );
} catch (RuntimeException ex) {
    return Optional.empty(); // Sai: timeout cũng thành NOT_FOUND.
}
```

Một lỗi cụ thể cần được đưa tới error boundary và phân loại. Nếu dữ liệu hỏng, không nên sửa bằng cách trả null/0 vì điều đó biến corruption thành dữ liệu nghiệp vụ hợp lệ.

## 25. BATCH: gom CQL mutations không tạo transaction SQL

Cassandra hỗ trợ CQL `BEGIN BATCH ... APPLY BATCH` và driver `BatchStatement`. Có hai mục đích dễ bị lẫn:

- Giảm một phần chi phí điều phối **các mutation có liên quan**.
- Cố gắng làm nhiều row/bảng ghi như một transaction relational.

Mục đích thứ hai là nguy hiểm: **Cassandra batch không có tính cô lập SQL transaction**. Logged batch giúp bảo đảm các mutations cuối cùng được thực hiện theo ngữ nghĩa batchlog, nhưng readers có thể thấy trạng thái trung gian, và batch không biến cả workflow thành ACID transaction có rollback tùy ý.

### 25.1. Phân biệt batch cùng partition và batch xuyên nhiều partition

| Kiểu | Thực tế cần biết |
| --- | --- |
| Nhiều mutation cùng partition | Có thể hợp lý cho một aggregate/partition theo ràng buộc supported |
| Batch nhiều partition độc lập | Có thể gây coordination/batchlog overhead, hot coordinator |
| Logged batch | Bổ sung cơ chế đảm bảo batch mutations trong phạm vi Cassandra, không cung cấp SQL isolation |
| Unlogged batch | Không có cùng batchlog guarantee; cần tránh coi là atomic nhiều partition |
| Counter batch | Có semantics riêng; không trộn tùy ý counter với non-counter |

Không dùng logged batch để thay `bulk insert` hiệu năng cho 100.000 partitions độc lập; thường **prepared async writes với concurrency giới hạn** phù hợp hơn, trừ khi cần batch correctness đặc biệt.

### 25.2. Ví dụ cú pháp CQL minh họa

```sql
BEGIN BATCH
    UPDATE nosql_lab.products_by_id
    SET name = 'Áo navy'
    WHERE product_id = 'P-101';

    UPDATE nosql_lab.products_by_id
    SET stock = 12
    WHERE product_id = 'P-102';
APPLY BATCH;
```

Hai mutation ở hai partition khác nhau không tự trở thành một giao dịch cách ly khỏi mọi read. Trong production cần tham số hóa bằng driver và đánh giá kích thước batch. Ví dụ này để minh họa cú pháp, **không khuyến nghị batching xuyên partition** để tối ưu throughput.

### 25.3. Không gọi nhiều `template.update` trong một method rồi mặc định batch

```java
template.update(queryA, updateA, ProductRow.class);
template.update(queryB, updateB, ProductRow.class);
```

Đây là hai lời gọi riêng, không tự thuộc một CQL batch và không có transaction envelope chỉ vì method có annotation hay tên `updateTwoProducts`.

## 26. MongoDB, Redis, Cassandra, Neo4j: chọn một nguồn sự thật

Module có bốn kiểu NoSQL. Một workflow có thể:

```text
1. Cassandra: UPDATE products_by_id stock
2. MongoDB: INSERT order
3. Redis: DELETE cache:product:P-101
4. Neo4j: CREATE relationship Customer-BOUGHT-Product
```

Không có transaction chung tự động giữa bốn hệ. Nếu Cassandra update thành công nhưng MongoDB insert lỗi, tồn kho và order có thể tách rời.

### 26.1. Thiết kế rõ authoritative boundary

Có ba hướng thực tế:

1. **Đặt các bất biến liên quan vào một nguồn có transaction phù hợp** nếu không chấp nhận trạng thái trung gian.
2. **Workflow/saga** có operation ID, trạng thái từng bước, bù trừ và retry idempotent nếu chấp nhận eventual completion.
3. **Event/outbox bền vững** để cập nhật Redis/Neo4j projections sau khi source commit, với version và event ID chống xử lý lặp/ghi lùi.

Nếu Cassandra giữ nguồn của activity history còn MongoDB giữ nguồn của order, tránh ép Cassandra thành một “transaction coordinator” cho order chỉ vì Cassandra hỗ trợ LWT trên row.

### 26.2. LWT không bao được Redis cache invalidation

Ngay cả khi `UPDATE ... IF version=7` thắng, lệnh `DEL Redis` sau đó có thể timeout. Cần chính sách cache invalidation/refresh và version; không trả rằng hai hệ được cập nhật atomic.

### 26.3. Cassandra event table có thể là nguồn projection nhưng cần retention

Dùng Cassandra cho event history yêu cầu partition/bucket, TTL và compaction. Nếu event là **nguồn để rebuild**, không đặt TTL ngắn hơn cửa sổ replay/recovery. TTL của message không chỉ là tối ưu disk; nó quyết định khả năng dựng lại trạng thái từ quá khứ.

## 27. Bảo mật: kiểm soát tenant và phạm vi mutation

Một query đúng CQL có thể vẫn sai về quyền truy cập.

Ví dụ database key `product_id` là global string. Nếu nhiều tenant dùng ID giống nhau hoặc quyền khác nhau, API chỉ query theo ID từ request có thể sửa dữ liệu sai đối tượng.

### 27.1. Tenant-aware primary key

Một cách thiết kế:

```sql
CREATE TABLE nosql_lab.products_by_tenant (
    tenant_id text,
    product_id text,
    name text,
    version bigint,
    PRIMARY KEY ((tenant_id), product_id)
);
```

Query/update theo đủ key:

```sql
SELECT name, version
FROM nosql_lab.products_by_tenant
WHERE tenant_id = ?
  AND product_id = ?;
```

Tenant ID phải được lấy từ **ngữ cảnh xác thực được tin cậy**, không chỉ đọc nguyên giá trị JSON body do client cung cấp.

Một partition cho toàn bộ tenant có thể quá rộng nếu tenant rất lớn. Cần lựa chọn composite partition key/bucketing dựa trên volume và access patterns, không sử dụng `tenant_id` làm partition key duy nhất cho mọi tenant một cách máy móc.

### 27.2. Không nối field/table name từ người dùng vào CQL

```java
// Anti-pattern: nguy cơ injection/unsafe query construction.
String cql = "SELECT * FROM " + request.tableName()
    + " WHERE " + request.fieldName() + " = '"
    + request.value() + "'";
```

Các giá trị phải bind bằng prepared statements. Tên bảng/cột nếu cho lựa chọn động cần **whitelist** cố định và kiểm soát role, vì CQL identifier không được bind như value ở mọi vị trí.

### 27.3. Hạn chế quyền tài khoản Cassandra

- Service read-only không cần quyền MODIFY.
- Job import có thể cần WRITE nhưng không cần ALTER/DROP keyspace.
- Backup/admin dùng tài khoản riêng theo nguyên tắc least privilege.
- Mã hóa transport/TLS, quản lý secrets, logging masking và kiểm soát truy cập datacenter.
- Không đưa dữ liệu nhạy cảm của tenant khác vào log exception hoặc tracing labels.

Thao tác `DELETE`/update đúng partition nhưng sai tenant vẫn là lỗi bảo mật, không chỉ lỗi code.

## 28. Performance và observability: biết câu CQL thực sự chạy

Dù dùng repository, template hay driver, các chỉ số thiết yếu là:

| Metric | Cần quan sát |
| --- | --- |
| Query latency P50/P95/P99 | SLO của point read, LWT, pagination |
| Query timeout/unavailable | Quá tải hay lỗi replica/CL |
| LWT latency và contention | Hot partition, conflict rate, Paxos round trips |
| Retry attempts | Có làm tăng tải khi Cassandra suy giảm? |
| In-flight requests / queue | Backpressure ở Java driver |
| Tombstone scanned | TTL/null/delete gây read amplification |
| Partition size distribution | Wide/hot partition |
| SSTable count, compaction backlog | Nhiều phiên bản cell, I/O pressure |
| Pool wait, coordinator errors | Tắc nghẽn network hoặc driver |
| Schema/mapping errors | Data drift, sai property path |
| Business outcomes | APPLIED, NOT_FOUND, CONFLICT, UNKNOWN |
| Cross-store projection lag | Redis/Neo4j đã theo kịp version nguồn chưa |

### 28.1. Query tracing chỉ dùng có kiểm soát

Cassandra có khả năng tracing để chẩn đoán query. Tracing có overhead và có thể mang thông tin nhạy cảm; không bật tràn lan trên production. Dùng sampling và bảo vệ log theo chính sách.

### 28.2. Prepared statements không sửa query plan sai

Chuẩn bị lại một `SELECT ... WHERE non_key_column = ?` không làm query trở nên hợp lệ và nhanh. Độ hiệu quả phần lớn đến từ **đúng partition/clustering key**, kích thước partition và index phù hợp.

### 28.3. Không coi observed row count là chi phí scan

Một query chỉ trả 10 rows có thể scan nhiều tombstones, data ở nhiều SSTable và replicas. Nếu tail latency cao, cần điều tra workload và storage metrics thay vì chỉ tăng read timeout ở Spring.

### 28.4. Đồng hồ và timestamp ảnh hưởng lost update

Cassandra reconcile các write với timestamp. Nếu writer/host clock lệch lớn hoặc ứng dụng tự dùng timestamp trong tương lai, mutation mới về mặt business có thể bị write cũ (timestamp lớn hơn) lấn. Query/update template không khắc phục điều này. Đánh giá đồng bộ clock và hạn chế custom write timestamps.

## 29. Ma trận kiểm thử tích hợp

Một unit test xác nhận `template.update` đã được gọi không thể chứng minh Cassandra tạo hay không tạo row, tombstones hoặc kết quả LWT. Cần integration test trên Cassandra thực, có Spring Data mapping, schema và topology phù hợp.

| Kịch bản | Điều cần khẳng định |
| --- | --- |
| `selectOne` theo primary key | Đúng entity, mapped property/column name |
| `selectOne` không tìm thấy | Kết quả rỗng, không phát mutation |
| Query thiếu partition key | Bị từ chối hoặc được review, không lọt vào production như query rẻ |
| Template update một field | Cột khác giữ nguyên |
| Template update ID chưa có | Chứng minh có khả năng upsert/partial row |
| CQL INSERT ID tồn tại | Không tự duplicate-key như MongoDB |
| `INSERT IF NOT EXISTS` lần đầu | `[applied]=true` |
| `INSERT IF NOT EXISTS` lần sau | `[applied]=false` |
| `UPDATE IF EXISTS` row thiếu | Không tạo row mới |
| CAS version đúng | Thay đổi và version tiến lên |
| CAS version cũ | Not-applied, data không bị ghi đè |
| Hai concurrent CAS cùng version | Không cả hai cùng applied theo điều kiện |
| HTTP PATCH field thiếu | Không xóa cột |
| HTTP PATCH field null | Xóa theo contract/tombstone khi có yêu cầu |
| Prepared binding UNSET | Giữ cột nguyên vẹn |
| Ghi TTL và đọc TTL còn lại | Đúng giây/range, cột khác không tự refresh |
| Retry TTL sau mất ACK | Không kéo dài absolute expiration |
| Counter retry | Không double-apply intent |
| Read với LOCAL_ONE vs LOCAL_QUORUM | Hiểu kết quả theo topology và lag |
| Paging | Không tải vô hạn data vào bộ nhớ |
| Driver timeout sau commit | Trả UNKNOWN/đối soát, không báo rollback |
| Batch mutation lỗi | Không coi như SQL transaction |
| Kết hợp Redis/Neo4j projection | Event/version/idempotency chống ghi lùi |
| Nhiều tenant | Không truy vấn/sửa dữ liệu tenant khác |
| Codec hoặc dữ liệu legacy sai kiểu | Phân loại lỗi thay vì giả NOT_FOUND |

### 29.1. Unit test logic ba trạng thái

```java
@Test
void keepDoesNotSetOrDeleteName() {
    FieldChange<String> change = new Keep<>();

    Update update = nameUpdate(change);

    // Kiểm thử command mapping bằng cách quan sát CQL
    // thực tế trong integration test; đừng chỉ mock update.
    assertNotNull(update);
}

@Test
void setValueRequiresNonNullName() {
    assertThrows(
        NullPointerException.class,
        () -> new SetValue<String>(null)
    );
}
```

Unit test chỉ kiểm tra logic local; cần **integration test** đọc lại dữ liệu Cassandra để chứng minh field preservation và tombstone semantics.

### 29.2. Integration test: update không có IF có thể tạo row

```java
@Test
void ordinaryUpdateCanCreatePartialRow() {
    String id = "P-NEW-01";

    // Test setup bảo đảm id chưa tồn tại.
    session.execute(
        session.prepare(
            "UPDATE nosql_lab.products_by_id " +
            "SET name = ? WHERE product_id = ?"
        ).bind("Tên mới", id)
    );

    Row row = session.execute(
        session.prepare(
            "SELECT name, stock FROM nosql_lab.products_by_id " +
            "WHERE product_id = ?"
        ).bind(id)
    ).one();

    assertNotNull(row);
    assertEquals("Tên mới", row.getString("name"));
    assertTrue(row.isNull("stock"));
}
```

Test phải dùng keyspace/test isolation, có cleanup, không đụng dữ liệu sản xuất. Nó cho thấy **ngữ nghĩa CQL**, chưa cần template để minh họa hiện tượng; test bổ sung qua `template.update` xác nhận mapper phát mutation đúng.

### 29.3. Integration test: LWT reject version cũ

```java
@Test
void conditionalUpdateRejectsStaleVersion() {
    session.execute(
        session.prepare(
            "INSERT INTO nosql_lab.products_by_id " +
            "(product_id, name, version) VALUES (?, ?, ?)"
        ).bind("P-CAS-01", "Gốc", 7L)
    );

    PreparedStatement cas = session.prepare(
        "UPDATE nosql_lab.products_by_id " +
        "SET name = ?, version = ? " +
        "WHERE product_id = ? IF version = ?"
    );

    Row first = session.execute(
        cas.bind("A", 8L, "P-CAS-01", 7L)
    ).one();

    Row second = session.execute(
        cas.bind("B", 8L, "P-CAS-01", 7L)
    ).one();

    assertNotNull(first);
    assertNotNull(second);
    assertTrue(first.getBoolean("[applied]"));
    assertFalse(second.getBoolean("[applied]"));
}
```

Đây là test **stale version tuần tự**. Để kiểm tra cạnh tranh, chạy hai client đồng thời với expectedVersion giống nhau trên cluster thử nghiệm, xác minh chỉ một được applied và state cuối đúng.

## 30. Bài tập tình huống

### Bài tập A: Update đổi tên nhưng lại tạo sản phẩm mới

Service gọi `template.update(queryById, Update.set("name","Áo navy"), ProductRow.class)` với ID chưa từng tồn tại.

**Câu hỏi:** có được coi đây là lỗi không tìm thấy không? Nếu nghiệp vụ yêu cầu update-existing thì sửa sao?

**Gợi ý:** ordinary CQL UPDATE có upsert semantics, có thể tạo partial row. Dùng conditional `IF EXISTS` qua API phù hợp, kiểm tra `[applied]` và không dùng exists-then-update rời rạc.

### Bài tập B: Chuyển create API từ MongoDB sang Cassandra

Một team thay `MongoCollection.insertOne` bằng `CassandraTemplate.insert`, tin rằng ID trùng sẽ bị chặn.

**Câu hỏi:** giả định nào sai và phương án nào tương ứng create-only?

**Gợi ý:** CQL INSERT thường upsert; dùng `INSERT ... IF NOT EXISTS` và xử lý LWT outcome theo operation ID.

### Bài tập C: PATCH làm mất currency

DTO chỉ có `name`, nhưng mapper bind `currency=null` vào update.

**Câu hỏi:** vì sao đây là bug dữ liệu và performance?

**Gợi ý:** CQL null có thể xóa cell, tạo tombstone; field vắng mặt phải UNSET/bỏ mutation, clear chỉ khi client chủ động yêu cầu và có quyền.

### Bài tập D: Hai request cùng giảm stock

Cả hai đọc stock=12, version=7 rồi cùng muốn trừ một. Cả hai SET stock=11 không điều kiện.

**Câu hỏi:** sai ở đâu và viết điều kiện chống mất cập nhật.

**Gợi ý:** dùng `UPDATE ... SET stock=11, version=8 WHERE product_id=? IF version=7`. Một CAS thành công, lần khác conflict; operation ID để giải quyết timeout/retry.

### Bài tập E: LWT timeout sau khi commit

Lần đầu `IF version=7` thực ra được áp dụng, nhưng ACK mất. Retry nhận `[applied]=false`.

**Câu hỏi:** có chắc là một request khác đã thắng không?

**Gợi ý:** không; attempt đầu của chính mình có thể đã commit. Cần chứng cứ operation ID/ledger, không phát lại với version mới một cách mù.

### Bài tập F: TTL thay deadline

Token phải hết lúc 12:00; ứng dụng gửi `USING TTL 3600` lúc 11:00 và retry lúc 11:30.

**Câu hỏi:** nguy cơ và cách thiết kế?

**Gợi ý:** retry có thể đưa deadline thành 12:30; giữ absolute expiresAt, tính TTL còn lại, kiểm tra business expiration ở reader và idempotency.

### Bài tập G: SELECT 100 rows nhưng latency cao

`events_by_account` có partition rất rộng và nhiều tombstone. Query có `LIMIT 100`.

**Câu hỏi:** vì sao vẫn chậm?

**Gợi ý:** server có thể scan nhiều deleted/expired rows; cần bucketing, TTL/compaction/repair policy và quan sát tombstone metrics.

### Bài tập H: Hai hệ lưu trữ cần cập nhật cùng lúc

Cassandra ghi inventory rồi MongoDB tạo order bị timeout; Redis cache chưa invalidate.

**Câu hỏi:** Cassandra batch hoặc LWT có rollback MongoDB/Redis không?

**Gợi ý:** không; cần chọn nguồn transaction phù hợp hoặc saga/outbox, operation ID và reconciliation.

## 31. Checklist review code CassandraTemplate

1. **Query có partition key đầy đủ/phù hợp không?** Có cố dùng Cassandra như SQL/MongoDB ad-hoc?
2. **Entity mapping có đúng tên cột CQL không?** Có phân biệt Java property và raw CQL?
3. **SELECT trả bao nhiêu row?** Có giới hạn paging/memory/backpressure?
4. **Projection có được giữ tách khỏi entity ghi không?** Có nguy cơ ghi lại field thiếu?
5. **Template update có chỉ nhắm field được yêu cầu không?**
6. **Có biết UPDATE mặc định có thể upsert không?** Nếu cần update-existing, có `IF EXISTS`?
7. **Có biết INSERT thường không create-only không?** Nếu cần unique create, có `IF NOT EXISTS`?
8. **Nếu cần CAS, query có `IF version=?` và đọc `[applied]` không?**
9. **Có nhầm `[applied]=false` với timeout/UNKNOWN không?**
10. **PATCH có phân biệt absent/null/value không?** Bind NULL có tạo tombstone ngoài ý muốn không?
11. **TTL dùng giây, có deadline cố định khi retry không?**
12. **Counter/mutation có idempotent theo intent không?**
13. **CL và serial CL có phù hợp datacenter/RF và SLA không?**
14. **Có hot partition hoặc LWT contention chưa được đo không?**
15. **Không dùng `ALLOW FILTERING` làm lời giải mặc định chứ?**
16. **Có giảm batching xuyên partition không cần thiết không?**
17. **Có hiểu logged batch không phải SQL ACID transaction không?**
18. **Có operation ID/deadline/retry budget khi network timeout không?**
19. **Spring Retry/gateway/driver có bị lồng retry không?**
20. **Có whitelist field, kiểm soát tenant và bind parameters không?**
21. **Có log outcome APPLIED/CONFLICT/UNKNOWN và latency/replica errors không?**
22. **Có test bằng Cassandra thật cho mapping, upsert, LWT, TTL, tombstones và paging không?**
23. **Có kế hoạch repair, compaction, TTL và backup nếu xóa dữ liệu không?**
24. **Khi đồng bộ Redis/MongoDB/Neo4j, nguồn sự thật và đường đối soát đã rõ chưa?**

## 32. Tổng kết

- **`CassandraTemplate` phù hợp khi cần điều khiển tường minh query/update mà vẫn dùng Spring Data entity mapping**, thay vì chỉ dựa vào derived repository methods.
- **Cassandra không hỗ trợ truy vấn tùy ý theo mọi field**: phải bắt đầu từ partition/clustering key và access pattern.
- **`Query`/`Criteria` xây điều kiện, `Update` chỉ định field được ghi**, nhưng không tự biến update thành PATCH được bảo vệ toàn diện hay transaction.
- **CQL INSERT và UPDATE thông thường có thể upsert**; nếu cần create-only/update-existing, dùng `IF NOT EXISTS`/`IF EXISTS` cùng kiểm tra `[applied]`.
- **Chống lost update cần conditional version/LWT**, không chỉ một property tên version hoặc một lần đọc trước update.
- **CQL NULL khác UNSET**; bind NULL có thể tạo tombstone và xóa cột, trong khi UNSET/không mutation giữ cột.
- **TTL là theo value và theo giây**; retry có thể thay expiration tương đối, cần absolute business deadline khi quan trọng.
- **CL, SERIAL/LOCAL_SERIAL, write timestamp và repair có phạm vi riêng**, không tự mang lại transaction toàn hệ hoặc chống mọi stale read.
- **Paging state và page size khác LIMIT và offset pagination**; theo dõi tombstone scanning, hot partitions và memory.
- **Timeout sau gửi có thể là UNKNOWN**, không phải bằng chứng mutation chưa commit. Retry an toàn cần operation ID, chính sách idempotency và đối soát.
- **CqlSession là lối thoát có chủ đích** khi template chưa biểu diễn đủ LWT/driver options; dùng công cụ ở tầng phù hợp thay vì che mất ngữ nghĩa quan trọng.
- **Cassandra, MongoDB, Redis và Neo4j không chia sẻ một transaction chung**; thiết kế source of truth, outbox/saga và projection versioning khi cần.

## 33. Tài liệu nên đối chiếu khi triển khai

Do API và hành vi vận hành có thể thay đổi theo phiên bản, hãy kiểm tra tài liệu tương ứng với project trước khi copy mã:

- **Spring Data Apache Cassandra — Reference Documentation:** phần entity mapping, `CassandraTemplate`, CassandraRepository, query và write options.
- **Apache Cassandra — CQL Data Manipulation:** `INSERT`, `UPDATE`, `DELETE`, `IF EXISTS`, `IF NOT EXISTS`, TTL, TIMESTAMP.
- **Apache Cassandra — Data Modeling:** partition key, clustering key, denormalization, query-driven schema.
- **Apache Cassandra — Lightweight Transactions:** phạm vi Paxos, serial consistency, costs và failure semantics.
- **Apache Cassandra — Tombstones/Repair/Compaction:** TTL, `gc_grace_seconds`, zombie data và read amplification.
- **DataStax/Apache Cassandra Java Driver 4.x API:** `CqlSession`, `PreparedStatement`, `BoundStatement`, `ResultSet`, paging, idempotence và CL.

Đây là tài liệu học ở bước soạn Knowledge. Hành vi thực tế của Spring Data Cassandra, driver, mapper, LWT và các tham số vận hành cần được kiểm chứng bằng **integration tests trên phiên bản Cassandra và topology mà hệ sẽ triển khai**.
