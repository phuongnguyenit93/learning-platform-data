# Đọc một phần dữ liệu bằng phép chiếu theo khả năng của kho

## 1. Tại sao cần đọc một phần thay vì đọc toàn bộ đối tượng?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình NoSQL gồm **document** (MongoDB), **key-value** (Redis), **wide-column** (Cassandra) và **graph** (Neo4j). Mỗi hệ thống có cách tổ chức và trả dữ liệu khác nhau. Một màn hình chỉ cần tên và giá sản phẩm không nhất thiết phải nhận cả mô tả dài, ảnh, danh sách thuộc tính kỹ thuật và lịch sử cập nhật.

**Phép chiếu (projection)** là cách xác định **những trường, cột, thuộc tính hoặc biểu thức nào được trả về** từ một thao tác đọc. Ví dụ, từ document:

```json
{
  "_id": "p-42",
  "tenantId": "shop-7",
  "name": "Tai nghe không dây",
  "price": 1250000,
  "description": "Mô tả dài...",
  "supplierCost": 820000,
  "specifications": {
    "batteryHours": 28,
    "weightGrams": 220
  }
}
```

API danh sách sản phẩm có thể chỉ cần:

```json
{
  "id": "p-42",
  "name": "Tai nghe không dây",
  "price": 1250000
}
```

Đọc ít trường hơn có thể giảm kích thước dữ liệu truyền, chi phí giải mã, cấp phát bộ nhớ và nguy cơ đưa trường nhạy cảm lên API. **Nhưng projection không tự đảm bảo giảm số bản ghi phải quét hay tăng tốc mọi truy vấn.** Để biết có tiết kiệm I/O lưu trữ hoặc có dùng chỉ mục hiệu quả không, phải xem kế hoạch thực thi và cấu trúc lưu trữ cụ thể.

Ví dụ thực tế:

| Nghiệp vụ | Thông tin cần dùng | Thông tin không cần ở lần đọc đó |
|---|---|---|
| Danh sách sản phẩm | ID, tên, giá, ảnh đại diện | Mô tả dài, ảnh gốc, giá nhập |
| Hiển thị phiên đăng nhập | User ID, quyền tối thiểu, hạn hết hạn | Hồ sơ người dùng đầy đủ |
| Danh sách sự kiện IoT | Thời điểm, loại sự kiện, mã thiết bị | Payload thô kích thước lớn |
| Gợi ý bạn bè | ID và tên của người được gợi ý | Toàn bộ thuộc tính node và mọi cạnh của graph |

Bài học thuộc chương **Thao tác đọc ghi** giải thích cách chọn projection theo khả năng thực của từng kho và cách ứng dụng Java sử dụng dữ liệu được chiếu mà không làm sai các thao tác cập nhật.

## 2. Phân biệt projection, filter và access path

Ba khái niệm thường xuất hiện trong cùng một truy vấn nhưng giải quyết những việc khác nhau:

- **Filter (điều kiện):** bản ghi nào được chọn, ví dụ `tenantId = "shop-7"`.
- **Projection (phép chiếu):** trường nào được trả, ví dụ `name`, `price`.
- **Access path (đường truy cập):** database tìm bản ghi bằng cách nào, ví dụ dùng chỉ mục ghép, tra cứu khóa, đọc partition hay duyệt cạnh.

```mermaid
flowchart LR
    A[Yêu cầu nghiệp vụ] --> B[Filter / khóa / traversal]
    B --> C[Database tìm dữ liệu theo access path]
    C --> D[Projection: chọn trường hoặc biểu thức]
    D --> E[Java DTO / read model]
    E --> F[API hoặc xử lý nghiệp vụ]
```

Sơ đồ chỉ thể hiện trách nhiệm logic; bộ tối ưu truy vấn có thể kết hợp hoặc đẩy projection xuống một số bước thực thi. Không suy diễn database luôn đọc toàn bộ bản ghi trước rồi mới chiếu.

Ví dụ:

```text
Lọc:       tenantId = shop-7 AND category = headphones
Sắp xếp:   price ASC, id ASC
Phân trang: 20 bản ghi
Chiếu:     id, name, price
```

Nếu truy vấn thiếu chỉ mục thích hợp và phải đọc hàng triệu bản ghi mới trả 20 kết quả, việc chỉ chọn ba trường **không sửa được vấn đề lọc kém hiệu quả**. Ngược lại, một chỉ mục chứa cả trường lọc và trường trả về có thể cho phép MongoDB phục vụ một số truy vấn mà không cần đọc document đầy đủ; điều này gọi là **covered query**, cần xác minh bằng `explain`.

### 2.1. Hợp đồng đọc cho một projection

Trước khi viết câu lệnh, hãy xác định:

| Yếu tố | Ví dụ |
|---|---|
| Đầu vào | `tenantId`, `category`, `cursor` |
| Đầu ra | `ProductCard(id, name, price)` |
| Trường bắt buộc | ID, tên, giá; xử lý nếu thiếu/sai kiểu |
| Trường tùy chọn | URL ảnh có thể vắng mặt hoặc `null` |
| Giới hạn | Trả tối đa 20 kết quả mỗi trang |
| Sắp xếp | Giá tăng dần, ID làm khóa phân xử |
| Quyền truy cập | Không trả sản phẩm ngoài tenant hoặc trường nội bộ |
| Độ mới dữ liệu | Cache có thể trễ hay giá phải đọc từ nguồn chính? |
| Mục tiêu tải | p95 đọc và số byte/request cần kiểm tra bằng phép đo |

Projection nên được coi là **hợp đồng của một luồng đọc**. Nếu màn hình cần thêm trường, sửa hợp đồng đọc và đo lại thay vì mở rộng mọi entity thành “đọc tất cả cho tiện”.

## 3. MongoDB: chiếu các trường của document

MongoDB hỗ trợ projection trên truy vấn `find` bằng cú pháp include/exclude, và có `$project` trong aggregation pipeline để tạo lại cấu trúc kết quả hoặc tính biểu thức.

### 3.1. Chọn chính xác các trường cần trả

Ví dụ trong MongoDB shell:

```javascript
db.products.find(
  { tenantId: "shop-7", category: "headphones" },
  { _id: 1, name: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20);
```

Phần thứ hai của `find` là projection. Giá trị `1` yêu cầu lấy trường. Trường `_id` **được trả về mặc định** trong phép chiếu include nếu không chủ động loại bỏ. Muốn không nhận `_id`:

```javascript
db.products.find(
  { tenantId: "shop-7", category: "headphones" },
  { _id: 0, name: 1, price: 1 }
);
```

Một số quy tắc cần nhớ:

- **Include:** `{ name: 1, price: 1 }` chỉ chọn các trường chỉ định cùng `_id` mặc định.
- **Exclude:** `{ supplierCost: 0, internalNote: 0 }` loại các trường chỉ định nhưng để lại các trường còn lại, kể cả trường mới thêm về sau.
- Trong projection `find` thông thường, không trộn include và exclude tùy ý; `_id` là ngoại lệ phổ biến.
- Dùng đường dẫn dạng dấu chấm cho thuộc tính lồng nhau, ví dụ `"specifications.batteryHours": 1`.
- Các operator projection đặc biệt như `$slice` và `$elemMatch` có ngữ nghĩa riêng; chúng không biến truy vấn thành join hay tìm kiếm tùy ý.

**Chọn include thường phù hợp hơn cho DTO công khai**, vì khi document được thêm `supplierCost` hay `internalNote`, danh sách trường trả về không tự mở rộng. Vẫn cần kiểm soát quyền ở lớp truy vấn và API.

### 3.2. Đọc projection bằng MongoDB Java Driver

Ví dụ nhận một kết quả dưới dạng BSON `Document` rồi tạo read model riêng:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Projections;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

record ProductCard(String id, String name, long price) {}

MongoCollection<Document> products = database.getCollection("products");

Document row = products.find(
        Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("_id", productId)))
    .projection(Projections.include("_id", "name", "price"))
    .first();

ProductCard card = null;
if (row != null) {
    card = new ProductCard(
        row.getString("_id"),
        row.getString("name"),
        row.getLong("price"));
}
```

Ví dụ giả định `_id` được lưu dưới dạng String và `price` là BSON Int64. Nếu dữ liệu dùng `ObjectId` hoặc kiểu số khác, việc gọi `getString`/`getLong` phải thay đổi tương ứng. Dữ liệu cũ thiếu trường hoặc có giá trị null cần được kiểm tra, không tùy tiện chuyển thành `0`. Trong code thực tế, bạn cũng phải quản lý client/pool, timeout và quyền truy cập.

**Không lấy `ProductCard` để lưu đè lại document gốc**. Nó không có `description`, `tenantId` hay `supplierCost`; nếu được chuyển thành document thay thế, các trường bị bỏ qua có thể bị mất.

### 3.3. Projection với Spring Data MongoDB

Spring Data cho phép truy vấn với trường được chỉ định qua `Query.fields()` hoặc `@Query(fields = ...)`. Với `MongoTemplate` có thể chọn ra dạng `Document` để chủ động kiểm tra cấu trúc:

```java
import org.bson.Document;
import org.springframework.data.mongodb.core.query.Criteria;
import org.springframework.data.mongodb.core.query.Query;

Query query = Query.query(
    Criteria.where("tenantId").is(tenantId)
        .and("category").is(category));

query.fields()
    .include("_id")
    .include("name")
    .include("price");
query.limit(20);

List<Document> cards = mongoTemplate.find(
    query, Document.class, "products");
```

Với entity mapping, interface-based projection hoặc DTO/record projection của Spring Data cũng có thể trả về ít thuộc tính hơn. Tuy nhiên:

- **Closed projection** cho phép framework suy ra những property cần dùng trong nhiều trường hợp, nhưng truy vấn lồng nhau, biểu thức động và kiểu projection khác có thể tải thêm dữ liệu.
- Không giả định mọi loại Spring Data projection đều tối ưu trường lưu trữ giống nhau hoặc tự áp dụng cho Redis, Cassandra, Neo4j.
- Kiểm tra MongoDB command thực tế, `explain("executionStats")` và số byte truyền trước khi khẳng định có cải thiện hiệu năng.

### 3.4. Aggregation projection: đổi tên, tính toán và cấu trúc lại

```javascript
db.products.aggregate([
  { $match: { tenantId: "shop-7", category: "headphones" } },
  {
    $project: {
      _id: 1,
      title: "$name",
      price: 1,
      batteryHours: "$specifications.batteryHours"
    }
  },
  { $limit: 20 }
]);
```

`$project` có thể đổi tên hoặc tính biểu thức, không chỉ cắt bớt thuộc tính. Khi thêm `$sort`, `$lookup` hoặc `$group`, phải xét thứ tự các stage và bộ tối ưu; projection sớm không luôn đồng nghĩa truy vấn nhanh. Trong ví dụ này chưa định nghĩa thứ tự sắp xếp, nên **không** coi 20 bản ghi trả về là một trang có thứ tự ổn định.

### 3.5. Projection và covered query

Xét truy vấn:

```javascript
db.products.createIndex({
  tenantId: 1,
  category: 1,
  price: 1,
  _id: 1
});

db.products.find(
  { tenantId: "shop-7", category: "headphones" },
  { _id: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20)
  .explain("executionStats");
```

Chỉ mục chứa các trường được lọc, sắp xếp và trả về, nên **có thể** phục vụ một truy vấn covered khi các điều kiện khác cũng được đáp ứng. Nếu projection cần thêm `name` mà index không chứa trường đó, MongoDB có thể phải truy cập document. Hãy quan sát `totalDocsExamined`, `totalKeysExamined`, số kết quả và kế hoạch thực thi thay vì suy đoán.

Thêm mọi trường vào index để “cover tất cả” có chi phí ghi, bộ nhớ và lưu trữ. Chỉ tối ưu cho các mẫu truy vấn quan trọng, tránh index quá rộng không được sử dụng.

## 4. Redis: lấy field trong hash, không nhầm với projection document

Redis là kho key-value có nhiều cấu trúc dữ liệu. **Khả năng đọc một phần phụ thuộc vào kiểu giá trị và cách ứng dụng mã hóa dữ liệu**.

Nếu một đối tượng lưu dưới dạng hash:

```text
HSET product:shop-7:p-42 name "Tai nghe không dây" price "1250000" description "..."
HGET product:shop-7:p-42 name
HMGET product:shop-7:p-42 name price
HGETALL product:shop-7:p-42
```

- `HGET` lấy một field của hash.
- `HMGET` lấy các field được chỉ định, trả kết quả theo thứ tự field yêu cầu; field thiếu nhận kết quả nil.
- `HGETALL` lấy toàn bộ field và value của hash, có thể không phù hợp nếu hash lớn.

**Không dùng `GET key` để lấy riêng một trường của hash**: `GET` đọc giá trị kiểu String và sẽ lỗi kiểu nếu key đang chứa hash. Ngược lại, nếu ứng dụng dùng `SET key "JSON..."`, `GET` trả toàn bộ chuỗi JSON; Redis core không tự hiểu field JSON bên trong. Những giải pháp có module JSON/search có thể hỗ trợ path/index khác nhưng phải kiểm tra khả năng cài đặt và ngữ nghĩa của module đó.

### 4.1. Java với Spring Data Redis

```java
import org.springframework.data.redis.core.StringRedisTemplate;
import java.util.List;

String key = "product:" + tenantId + ":" + productId;
List<Object> values = stringRedisTemplate.opsForHash()
    .multiGet(key, List.of("name", "price"));

if (values != null && values.size() == 2 &&
    values.get(0) != null && values.get(1) != null) {

    String name = (String) values.get(0);
    long price = Long.parseLong((String) values.get(1));
    ProductCard card = new ProductCard(productId, name, price);
}
```

Ví dụ dùng `StringRedisTemplate` và quy ước field của hash chứa string. Vì vậy cần parse `price` và kiểm tra dữ liệu sai định dạng. Nếu hash không tồn tại hoặc một field bị thiếu, không thể tự đoán đó là “product không tồn tại”, “schema cũ” hay “cache hỏng” nếu không có hợp đồng dữ liệu.

Một lần `HMGET` là một command đọc nhiều field, thuận lợi hơn việc gửi nhiều lệnh `HGET` tuần tự nếu chỉ cần vài field. Nhưng việc có thể đọc từng field **không tạo ra một chỉ mục lọc tất cả sản phẩm có price trong một khoảng**. Muốn truy vấn theo giá, cần cấu trúc/index riêng hoặc đọc từ datastore thích hợp.

### 4.2. Tính nhất quán của các field và cache

Nếu ghi lại hash bằng một lệnh `HSET` với nhiều cặp field-value, Redis xử lý lệnh đó một cách nguyên tử. Nhưng nếu ứng dụng gửi hai lệnh `HSET` riêng để cập nhật `name` rồi `price`, request khác có thể đọc trạng thái trung gian. Việc chiếu ra hai field không tự giải quyết cập nhật đồng bộ.

Redis còn có TTL của key, eviction và replication. Đọc ít field không đảm bảo cache luôn mới hoặc luôn tồn tại. Với những trường cần dữ liệu chuẩn xác như giá khi thanh toán, phải đối chiếu nguồn dữ liệu có thẩm quyền và có chính sách cache invalidation.

Một vài giới hạn cần nhớ:

| Dạng lưu Redis | Đọc một phần khả thi | Giới hạn |
|---|---|---|
| String JSON qua `SET` | Thường `GET` toàn bộ blob và parse ở client | Không tự có projection field trong Redis core |
| Hash qua `HSET` | `HGET`, `HMGET` các field cụ thể | Không tự lọc nhiều hash theo điều kiện |
| Sorted set | `ZRANGE`/biến thể theo điểm số và phạm vi | Kết quả là member/score, không phải projection của document |
| RedisJSON hoặc module tìm kiếm | Có thể có truy vấn/path projection riêng | Phụ thuộc module và version triển khai, phải kiểm chứng |

## 5. Cassandra: chọn cột trong một truy vấn đã định tuyến đúng partition

Cassandra lưu dữ liệu thành các hàng trong partition với clustering columns. CQL cho phép chỉ định cột ở mệnh đề `SELECT`, nhưng **việc chỉ chọn vài cột không biến Cassandra thành kho truy vấn điều kiện linh hoạt**. Đường truy cập vẫn cần phù hợp partition key và clustering key, hoặc dùng năng lực indexing riêng đã được cấu hình và đánh giá.

Giả sử hệ thống thu thập sự kiện thiết bị theo ngày:

```sql
CREATE TABLE events_by_device (
    device_id text,
    day_bucket text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    metadata map<text, text>,
    PRIMARY KEY ((device_id, day_bucket), occurred_at, event_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, event_id DESC);
```

Một màn hình danh sách chỉ cần thời gian, ID và loại sự kiện:

```sql
SELECT occurred_at, event_id, event_type
FROM events_by_device
WHERE device_id = 'device-17'
  AND day_bucket = '2026-11-29'
LIMIT 20;
```

Các cột `payload` và `metadata` không được yêu cầu trả về. Điều này có thể tiết kiệm dữ liệu chuyển qua mạng và công việc giải mã ở ứng dụng, nhất là khi payload lớn. Tuy nhiên, truy vấn vẫn phải đi đến partition phù hợp và đọc các cấu trúc lưu trữ liên quan; lượng I/O vật lý tiết kiệm được **phụ thuộc vào cách Cassandra lưu dữ liệu, compaction, tombstone và truy vấn cụ thể**.

### 5.1. Java với Cassandra Java Driver

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement statement = session.prepare(
    "SELECT occurred_at, event_id, event_type " +
    "FROM events_by_device " +
    "WHERE device_id = ? AND day_bucket = ? LIMIT ?");

ResultSet rows = session.execute(
    statement.bind(deviceId, "2026-11-29", 20));

for (Row row : rows) {
    java.time.Instant timestamp = row.getInstant("occurred_at");
    java.util.UUID id = row.getUuid("event_id");
    String type = row.getString("event_type");
    // Xây dựng EventSummary từ các cột đã lấy.
}
```

Trong ví dụ, `day_bucket` được định nghĩa là `text`; nếu dùng CQL `date` thì Java driver cần bind kiểu ngày phù hợp. `session` là `CqlSession` được khởi tạo và quản lý ở tầng kết nối. Prepared statement giúp ràng buộc tham số rõ ràng; không ghép chuỗi input của người dùng vào CQL.

Nếu một phương thức repository nhận duy nhất `event_type = "ERROR"` nhưng bảng được phân vùng theo `(device_id, day_bucket)`, việc thêm projection chỉ chọn `event_type` **không làm câu truy vấn trở nên rẻ**. Có thể phải thiết kế bảng phục vụ truy vấn đó, dùng index phù hợp với phiên bản/khối lượng, hoặc đổi cách tổng hợp dữ liệu. Không sử dụng `ALLOW FILTERING` như giải pháp mặc định cho truy vấn trực tuyến có tải lớn.

### 5.2. Những giới hạn thực tế khi chiếu cột

- **Partition trước projection:** xác định partition cần đọc; tránh fan-out hoặc partition quá lớn.
- **Cột lớn:** bỏ cột `payload` khỏi `SELECT` giảm dữ liệu trả về, nhưng không phải bảo đảm server không có I/O liên quan.
- **TTL/tombstone:** dữ liệu hết hạn hoặc bị xóa có thể ảnh hưởng hiệu năng của một partition dù chỉ đọc một vài cột.
- **Phân trang:** driver dùng paging state/streaming theo kết quả; không tự tương đương offset đến trang thứ N.
- **Nhất quán:** mức consistency được chọn ảnh hưởng số replica liên quan và độ mới của kết quả; projection không làm thay đổi bảo đảm nhất quán.
- **Schema evolution:** cột mới không có dữ liệu ở row cũ có thể được trả về dưới dạng null; reader Java cần hợp đồng rõ ràng cho trường bắt buộc và tùy chọn.

Spring Data Cassandra có khả năng map result theo entity và một số cơ chế projection tùy phiên bản. Hãy kiểm tra câu CQL thực sự được gửi và cách converter xử lý các cột không trả về. **Không gọi lưu toàn bộ entity chỉ được tải một phần** với kỳ vọng các cột khác chắc chắn được bảo toàn; các thao tác update, null và unset có ngữ nghĩa cần được kiểm tra trong driver/store.

## 6. Neo4j: chỉ trả thuộc tính node/relationship cần dùng

Graph database được thiết kế cho truy vấn liên kết. Phép chiếu trong **Cypher** thường đặt tại mệnh đề `RETURN` và có thể tạo map kết quả, đổi tên thuộc tính hoặc tính biểu thức từ graph.

Ví dụ truy vấn chi tiết một người dùng:

```cypher
MATCH (u:User {id: $userId})
RETURN u.id AS id, u.displayName AS displayName;
```

Query này trả hai giá trị cần dùng, thay vì `RETURN u` làm kết quả chứa cả node. Một cách khác là **map projection**:

```cypher
MATCH (u:User {id: $userId})
RETURN u { .id, .displayName } AS summary;
```

Cypher còn có thể trả giá trị của cạnh:

```cypher
MATCH (u:User {id: $userId})-[r:FOLLOWS]->(v:User)
RETURN v.id AS followedUserId, r.since AS followedSince
ORDER BY followedUserId
LIMIT 20;
```

Ở đây projection chỉ trả ID và thời điểm theo dõi; nó không trả cả node `v` hoặc relationship `r`. Nhưng **database vẫn phải tìm node bắt đầu và duyệt cạnh phù hợp** để tạo kết quả. Nếu `u` có hàng triệu quan hệ `FOLLOWS` thì giảm số thuộc tính trả về không tự sửa vấn đề bậc node quá cao. Cần giới hạn depth, loại cạnh, điều kiện và đo query plan.

### 6.1. Neo4j Java Driver: ánh xạ từng trường

```java
import org.neo4j.driver.Session;
import java.util.List;
import java.util.Map;

record UserCard(String id, String displayName) {}

List<UserCard> cards;
try (Session neoSession = driver.session()) {
    cards = neoSession.executeRead(tx ->
        tx.run(
            "MATCH (u:User {tenantId: $tenantId}) " +
            "RETURN u.id AS id, u.displayName AS displayName " +
            "ORDER BY id LIMIT $limit",
            Map.of("tenantId", tenantId, "limit", 20))
        .list(record -> new UserCard(
            record.get("id").asString(),
            record.get("displayName").asString()))
    );
}
```

Ví dụ giả định `id` và `displayName` là hai thuộc tính String bắt buộc. Nếu một thuộc tính không tồn tại, giá trị Cypher có thể là `null` và lời gọi `asString()` có thể không phù hợp: cần kiểm tra `isNull()` hoặc xử lý bằng chính sách dữ liệu của ứng dụng.

Với nhiều tenant, filter `tenantId` là bắt buộc và cần được áp dụng **trong truy vấn**, không chỉ lọc sau khi đã tải node. Tùy quy mô, cần index cho thuộc tính dùng để tìm node bắt đầu. Kiểm tra bằng `PROFILE` số node/cạnh được thăm và số hàng trung gian, đặc biệt khi có traversal nhiều bước.

### 6.2. Projection không thay cho giới hạn quan hệ

Hãy phân biệt:

```cypher
// Trả về tất cả node kết nối, có thể là rất nhiều.
MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
RETURN friend.id;
```

và:

```cypher
// Trả về tối đa 20 ID theo thứ tự xác định.
MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
RETURN friend.id AS friendId
ORDER BY friendId
LIMIT 20;
```

Truy vấn thứ hai giới hạn kết quả trả về, nhưng nếu phải sắp xếp một tập cạnh lớn, server có thể vẫn xử lý nhiều hàng trung gian. Khi truy vấn graph nhiều bước, phép chiếu, `LIMIT` và pagination cần được thiết kế cùng pattern traversal và profile query.

Ngoài ra, `OPTIONAL MATCH` có thể tạo ra giá trị `null` khi không có quan hệ hoặc property, và có thể nhân số hàng khi một node có nhiều quan hệ khớp. Đừng coi `null` đó tự động là một thuộc tính đã được lưu với giá trị null.

## 7. So sánh các cơ chế đọc một phần theo từng kho

| Kho dữ liệu | Cơ chế điển hình | Lợi ích thường thấy | Điều không được giả định |
|---|---|---|---|
| MongoDB/document | `find` projection, `$project`, DTO/closed projection | Giảm field trả về; có thể covered query nếu index đủ | Lọc nhanh khi thiếu index; mọi projection đều covered |
| Redis/key-value | `HGET`, `HMGET` của hash; module JSON nếu có | Không chuyển toàn hash khi chỉ cần vài field | `GET` JSON string tự cắt field; hash tự có secondary index |
| Cassandra/wide-column | `SELECT col1, col2` trên bảng và partition phù hợp | Giảm dữ liệu trên wire, công việc decode | Projection cho phép truy vấn qua partition tùy ý |
| Neo4j/graph | `RETURN n.prop`, map projection, biểu thức Cypher | Giảm thuộc tính kết quả và tạo read model rõ ràng | Số cạnh phải duyệt hoặc hàng trung gian giảm tương ứng |

Ba câu hỏi giúp đánh giá cùng một yêu cầu trên nhiều kho:

1. **Dữ liệu được lưu ở đâu?** Document, hash/string, partition row hay node/relationship?
2. **Lấy bản ghi bằng cách nào?** Filter/index, key lookup, partition key hay graph traversal?
3. **Chỉ trả phần cần dùng bằng cách nào?** Projection/document, hash fields, CQL column list hay Cypher RETURN?

Trả lời đủ cả ba trước khi chọn API Java. Việc giảm payload đáng làm, nhưng phải luôn gắn với đường truy cập phù hợp.

## 8. Spring Data projection không có cùng ngữ nghĩa giữa mọi module

Spring Data có nhiều cơ chế projection ở tầng Java, như interface-based projection, class/record DTO, dynamic projection và truy vấn khai báo. **Các kiểu Java này là công cụ ánh xạ dữ liệu, không phải hợp đồng chung về truy vấn vật lý của MongoDB, Redis, Cassandra và Neo4j.**

Một closed projection trong Spring Data MongoDB có thể được biểu diễn như:

```java
interface ProductListItem {
    String getId();
    String getName();
    Long getPrice();
}

interface ProductMongoRepository
        extends MongoRepository<ProductDocument, String> {

    List<ProductListItem> findByTenantIdAndCategory(
        String tenantId, String category);
}
```

Ở đây, `ProductDocument` là entity MongoDB do ứng dụng định nghĩa, còn interface `ProductListItem` là view của luồng đọc. Với closed projection, Spring Data MongoDB **có thể** giới hạn field được lấy khi câu truy vấn và mapping đủ thông tin. Tuy nhiên cần kiểm tra những chi tiết sau:

- **Interface projection:** getter nào được dùng? Có getter lồng nhau, biểu thức SpEL hoặc property tính toán khiến framework cần tải thêm không?
- **Class/record DTO:** tên tham số constructor và conversion có khớp field lưu trữ, trường có missing/null có được xử lý hợp lý không?
- **Nested projection:** có tạo ra việc tải một cấu trúc lồng nhau nhiều hơn mong muốn hay không?
- **Dữ liệu thật sự gửi:** inspect query/command của MongoDB, CQL, Cypher hoặc Redis command; không đánh giá chỉ dựa vào kiểu trả về.
- **Thực thi:** dữ liệu giảm trên mạng, nhưng query plan hoặc fan-out có được cải thiện không?

Không có bảo đảm rằng Spring Data Redis repository, Cassandra repository và Neo4j repository cùng diễn giải một interface projection theo cách giống Spring Data MongoDB. Một số loại projection có thể chỉ diễn ra **sau khi dữ liệu đã được lấy về**, hoặc có yêu cầu mapping riêng. Với các truy vấn quan trọng, lựa chọn native driver/template và trả về DTO tường minh thường giúp nhìn rõ các field, cột hoặc thuộc tính đang yêu cầu.

### 8.1. Read model khác write model

Khuyến nghị tách rõ:

```java
record ProductCard(
    String id,
    String name,
    long price
) {}

record ProductDetail(
    String id,
    String name,
    String description,
    long price,
    List<String> imageUrls
) {}
```

Trong các luồng khác nhau, cùng một bản ghi có thể được chiếu thành các read model khác nhau. Không tạo một `ProductEntity` luôn chứa đầy đủ mọi trường nếu nhu cầu thực sự chỉ là danh sách ID và tên.

**Quan trọng:** một entity chỉ được tải một phần không phải snapshot đầy đủ của dữ liệu. Nếu gọi `save(partialEntity)`, driver, converter hoặc phương thức ghi có thể thay thế/ghi đè trường chưa được tải, sinh null/tombstone hoặc cập nhật tập quan hệ ngoài mong muốn tùy store.

Với thao tác ghi, hãy biểu diễn ý định cụ thể:

- **MongoDB:** `$set`/`$inc` với filter và optimistic revision nếu cần, thay vì replace document từ DTO thiếu trường.
- **Redis:** `HSET` đúng các field cần thay, hoặc script/transaction nếu nhiều thay đổi phải nguyên tử.
- **Cassandra:** câu `UPDATE` chỉ ghi các cột cần thay; phân biệt giá trị null và biến chưa được bind/unset theo driver.
- **Neo4j:** `SET n.property = ...` hoặc Cypher cập nhật quan hệ có chủ đích; tránh lưu aggregate graph chưa tải đầy đủ rồi giả định giữ nguyên mọi cạnh.

Một truy vấn đọc có projection **không tự cung cấp optimistic locking**. Nếu nghiệp vụ cần tránh lost update, phải có revision/điều kiện ghi, transaction hoặc cơ chế tương đương phù hợp từng kho.

## 9. Projection và phân trang phải được thiết kế cùng nhau

Danh sách thường có yêu cầu **lọc, sắp xếp, phân trang rồi chiếu**. Nếu không xem xét các bước cùng nhau, một projection có thể trả đúng vài trường nhưng không còn đủ thông tin để lấy trang tiếp theo.

Ví dụ ứng dụng chọn sản phẩm theo `(price ASC, _id ASC)`. Để dùng **keyset pagination**, cần nhớ cặp khóa cuối của trang trước:

```javascript
// Trang đầu
db.products.find(
  { tenantId: "shop-7", category: "headphones" },
  { _id: 1, name: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20);

// Trang tiếp theo, sau bản ghi cuối có price=1250000, _id="p-42"
db.products.find(
  {
    tenantId: "shop-7",
    category: "headphones",
    $or: [
      { price: { $gt: 1250000 } },
      { price: 1250000, _id: { $gt: "p-42" } }
    ]
  },
  { _id: 1, name: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20);
```

Điều kiện trên giả định `_id` là String và `price` giữ cùng đơn vị tiền. Nếu projection bỏ mất `price` hoặc `_id`, tầng Java khó tạo cursor tiếp nối an toàn. Có thể giữ các trường sort trong **DTO nội bộ**, sau đó bỏ chúng khi trả JSON công khai nếu API không cần hiển thị.

Theo từng kho:

- **MongoDB:** cần sort ổn định và chỉ mục phù hợp, tránh `skip` offset lớn nếu không cần.
- **Redis:** nếu dùng sorted set để phân trang theo score, phải xác định hành vi khi score trùng và dữ liệu thay đổi; việc `HGET` chi tiết nhiều key có thể tạo nhiều round-trip.
- **Cassandra:** paging state không phải offset tùy ý; đọc trên partition theo clustering order và truyền token trang một cách có kiểm soát.
- **Neo4j:** `LIMIT` chỉ giới hạn kết quả trả, trong khi `ORDER BY` và traversal có thể vẫn xử lý số lượng lớn node/cạnh.

Chọn ít trường hơn không đồng nghĩa có thể bỏ qua khóa sắp xếp, định danh và thông tin cần cho kiểm tra tính đúng khi phân trang.

## 10. Projection, quyền truy cập và dữ liệu nhạy cảm

Phép chiếu có thể **giảm xác suất vô tình trả về trường nhạy cảm**, nhưng bản thân projection **không phải cơ chế phân quyền đầy đủ**.

Ví dụ document sản phẩm có `supplierCost` chỉ dành cho nhân viên nội bộ. API công khai nên chỉ chọn:

```javascript
db.products.find(
  { tenantId: "shop-7", isPublished: true },
  { _id: 1, name: 1, price: 1 }
);
```

Thiết kế này tránh đưa `supplierCost` vào kết quả, nhưng còn phải thực thi:

1. Xác thực người gọi và kiểm tra quyền đọc danh mục tương ứng.
2. Áp dụng điều kiện tenant và trạng thái hiển thị **ngay trong truy vấn**; không chỉ lọc tại controller sau khi đã tải dữ liệu.
3. Dùng danh sách field được phép (allowlist) cho API, không nhận projection tự do từ request rồi ghép trực tiếp thành truy vấn.
4. Không log bản ghi thô, command hoặc bind parameters chứa dữ liệu riêng tư.
5. Đặt quyền tối thiểu cho tài khoản database và cơ chế kiểm soát truy cập của ứng dụng.

Tùy kho, database user có thể vẫn có quyền đọc toàn bộ document/hash/row/node dù API chỉ chiếu một vài field. Khi cần bảo vệ field ở mức datastore, phải dùng các biện pháp phù hợp với từng hệ (ví dụ tách dữ liệu nhạy cảm, quyền trên nguồn dữ liệu hoặc cơ chế mã hóa/ủy quyền), không coi projection là ranh giới duy nhất.

**Không chấp nhận projection từ client một cách vô điều kiện.** Nếu frontend gửi `fields=name,price,supplierCost`, backend cần đối chiếu với tập field được quyền xem trước khi tạo truy vấn. Việc không hiển thị trường trên giao diện không ngăn một client khác gọi API trực tiếp.

## 11. Nhất quán và xử lý lỗi khi chỉ đọc một phần

Projection xác định **phần nào của dữ liệu được trả về**, không đảm bảo thời điểm hay phiên bản dữ liệu.

Một vài tình huống cần thiết kế trước:

| Tình huống | Rủi ro | Hướng giải quyết |
|---|---|---|
| Redis cache cũ hơn MongoDB | Giá trên danh sách và giá thanh toán khác nhau | Xác định nguồn có thẩm quyền, invalidation/TTL; xác thực lại giá khi đặt hàng |
| Một hash Redis được cập nhật bằng nhiều lệnh riêng | Một `HMGET` có thể đọc bộ field ở trạng thái giữa các lần cập nhật | Cập nhật field liên quan bằng một lệnh hoặc cơ chế atomic phù hợp |
| Cassandra dùng consistency level không đáp ứng độ mới | Cột được chiếu có thể phản ánh bản ghi cũ | Chọn consistency theo nghiệp vụ, đo và xử lý stale read |
| Graph thay đổi trong lúc duyệt | Kết quả relationship và property có thể không còn đúng ở thời điểm tiếp theo | Đặt phạm vi transaction/snapshot và yêu cầu nghiệp vụ rõ ràng |
| Document cũ thiếu trường bắt buộc mới | Mapper trả null hoặc lỗi khi xây DTO | Kiểm tra version/schema, validate và xử lý fallback có cơ sở |
| Server timeout sau khi trả một phần trang | Ứng dụng không biết đã nhận đủ kết quả hay chưa | Không trả trang thiếu như thành công; có quy tắc retry/cursor phù hợp |

Ví dụ luồng “danh sách từ Redis, giá chuẩn từ MongoDB”:

```mermaid
flowchart LR
    A[API danh sách sản phẩm] --> B[Redis: projection cache]
    B --> C[Trả tóm tắt cho UI]
    D[API đặt hàng] --> E[MongoDB: đọc dữ liệu có thẩm quyền]
    E --> F[Kiểm tra giá và tồn kho trong quy trình chốt đơn]
```

Đây là sơ đồ logic. Kho dữ liệu có thẩm quyền và mức bảo đảm giao dịch phải được lựa chọn đúng cho hệ thống, không có quy tắc MongoDB luôn là nguồn chuẩn cho mọi triển khai.

Đọc bằng nhiều phép chiếu khác nhau ở nhiều thời điểm cũng có thể tạo dữ liệu không đồng nhất ở tầng ứng dụng. Nếu một quyết định nghiệp vụ cần một snapshot nhất quán của nhiều trường, cần thiết kế cách đọc và giao dịch/consistency tương ứng với datastore, thay vì ghép tùy ý nhiều request không liên quan.

## 12. Kiểm chứng hiệu năng: “ít trường hơn” có giúp thật không?

Đánh giá projection bằng phép đo có thể lặp lại:

| Chỉ số | Diễn giải |
|---|---|
| Kích thước phản hồi | Số byte trả từ database và từ API, ảnh hưởng mạng và serialization |
| Thời gian p50/p95/p99 | Độ trễ ở tải mục tiêu, đặc biệt ở phần đuôi phân bố |
| CPU/bộ nhớ Java | Chi phí giải mã BSON/Redis/CQL/Bolt và tạo DTO |
| Số lệnh/round-trip | Có giảm payload nhưng tăng số lần gọi để lấy trường thiếu? |
| Số bản ghi/khóa/cạnh xử lý | Query vẫn phải scan/traverse bao nhiêu dữ liệu? |
| Chỉ mục/partition | Access path có thực sự phù hợp với filter và sort không? |
| Dữ liệu thiếu và lỗi mapping | Bao nhiêu bản ghi không có đủ field hoặc sai version? |
| Cache hit và độ mới | Kết quả nhanh hơn có còn đúng nhu cầu nhất quán? |

Cách quan sát theo kho:

- **MongoDB:** dùng `explain("executionStats")`, kiểm tra `totalKeysExamined`, `totalDocsExamined`, stage và các chỉ mục. Đo sự khác biệt giữa projection có và không có trường được index cover.
- **Redis:** đo latency và số byte/command thực tế cho `HMGET`, `HGETALL`, `GET`; chú ý number of round-trips khi lấy nhiều key.
- **Cassandra:** quan sát tracing/metrics, số partition được truy vấn, tombstone, kích thước response và độ trễ theo consistency level.
- **Neo4j:** dùng `PROFILE`/`EXPLAIN` phù hợp, đo node/relationship traversal, hàng trung gian, thời gian query và payload trả về.

**Ví dụ thử nghiệm có đối chứng:** với cùng 100.000 sản phẩm giả có phân bố dữ liệu giống thực tế, chạy hai truy vấn MongoDB có cùng filter, sort và limit. Một truy vấn trả toàn document, một truy vấn chỉ lấy `_id`, `name`, `price`. So sánh kích thước network và p95, đồng thời quan sát query plan. Nếu hiệu năng không cải thiện đáng kể do bị giới hạn bởi số document quét, ưu tiên sửa access path thay vì thêm nhiều biến thể DTO.

Không đưa toàn bộ dữ liệu nhạy cảm vào log khi đo; chỉ cần metrics và metadata truy vấn đủ để phân tích.

### 12.1. Tránh những tối ưu làm tổng chi phí tăng

Nếu một trang cần 20 sản phẩm, nhưng đầu tiên query ID rồi gọi `HGET` 20 lần tuần tự, tổng số round-trip có thể lớn hơn một truy vấn trả tóm tắt trực tiếp. Có thể cân nhắc pipelining/batching, cache read model đã định hình, hoặc giữ phép chiếu ngay tại kho chính. Lựa chọn dựa trên đo đạc, tần suất sử dụng và mức độ mới yêu cầu.

Tương tự, dùng hai lượt đọc để lấy trường “bỏ sót” có thể tạo thêm lỗi nhất quán và chi phí cao hơn việc đọc một lần đủ trường. **Projection nên khớp với nhu cầu của luồng đọc**, không cố tối thiểu từng byte bất chấp số request phát sinh.

## 13. Quy trình thực hành trong ứng dụng Java

Có thể áp dụng sáu bước:

**Bước 1 — Xác định read model.** Ví dụ `ProductCard(id, name, price)`, `EventSummary(id, type, occurredAt)`, `UserCard(id, displayName)`. Phân biệt field bắt buộc, tùy chọn và field phục vụ cursor nhưng không hiển thị.

**Bước 2 — Chọn khóa và điều kiện truy cập.** MongoDB cần filter/index; Redis cần key và hash field; Cassandra cần partition/clustering; Neo4j cần node bắt đầu và pattern traversal.

**Bước 3 — Viết câu lệnh native có projection.** Ghi rõ danh sách field/cột/property trả về bằng đúng API của driver hoặc Spring Data module.

**Bước 4 — Ánh xạ sang DTO.** Validate giá trị missing, null, sai kiểu. Không dùng partial entity làm write model.

**Bước 5 — Đặt giới hạn và quy tắc nhất quán.** Limit/pagination, timeout, tenant filter, read concern/consistency, TTL và retry phải có hợp đồng cụ thể.

**Bước 6 — Kiểm thử và đo.** Chạy trên dữ liệu có quy mô, kiểm tra kết quả, security, execution plan, latency, số byte và hành vi khi dữ liệu thay đổi hoặc lỗi.

### 13.1. Trường hợp tổng hợp: API danh sách sản phẩm và sự kiện

Một dịch vụ có yêu cầu:

- Hiển thị 20 sản phẩm theo danh mục, chỉ gồm `id`, `name`, `price`.
- Hiển thị 30 sự kiện gần nhất của một thiết bị, chỉ gồm `eventId`, `eventType`, `occurredAt`.
- Hiển thị danh sách người dùng được theo dõi với `id`, `displayName`.

Phương án thử nghiệm:

| API | Kho dự kiến | Đường truy cập và phép chiếu |
|---|---|---|
| Product list | MongoDB | Filter tenant/category, index theo sort, projection ba trường |
| Product detail cache | Redis | Hash theo tenant/id, `HMGET` field cần dùng; fallback nguồn chính |
| Recent device events | Cassandra | Partition `(deviceId, dayBucket)`, SELECT cột cần dùng, giới hạn số dòng |
| Follow list | Neo4j | MATCH người dùng theo ID, duyệt `FOLLOWS`, RETURN ID/tên, limit |

Đối với từng API, ghi mục tiêu độ trễ, dữ liệu trả được phép, cơ chế phân trang, consistency và những tình huống lỗi mà UI phải xử lý. Sau đó đo xem phép chiếu thực sự cải thiện thời gian đọc hay chỉ giảm kích thước phản hồi.

## 14. Sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
|---|---|---|
| Cho rằng projection là filter | Vẫn phải scan nhiều bản ghi | Tách filter/access path khỏi danh sách field trả về |
| Dùng `GET` trên Redis String JSON và kỳ vọng trả một field | Redis core trả toàn blob | Dùng hash + `HGET/HMGET` hoặc khả năng JSON module đã được xác minh |
| Cassandra `SELECT col1` nhưng thiếu partition key | Truy vấn không hợp lệ hoặc tốn kém | Thiết kế bảng/query theo partition và clustering |
| Neo4j `RETURN n.id` nên tin traversal rẻ | Đọc quá nhiều cạnh trước khi lọc/giới hạn | Bắt đầu từ node có index, giới hạn pattern và kiểm tra `PROFILE` |
| Đọc DTO thiếu trường rồi `save` lại | Có thể làm mất field/quan hệ hoặc cập nhật null | Dùng write command theo field và optimistic concurrency |
| Trả các trường không có quyền xem | Rò rỉ dữ liệu nội bộ | Projection allowlist, filter tenant và authorization |
| Projection không giữ khóa sort/cursor | Trang tiếp theo thiếu thông tin định vị | Giữ khóa cần thiết trong read model nội bộ |
| Luôn lấy từng field qua nhiều request riêng | Tăng network latency và rủi ro snapshot lệch | Dùng một projection phù hợp hoặc batch các request |
| Thấy `Page<T>` trong Spring Data nên giả định mọi kho hỗ trợ offset | API phân trang không hoạt động như mong đợi | Chọn pagination theo khả năng từng datastore |
| Cứ chọn ít field là tự động nhanh | Bottleneck vẫn ở scan hoặc traversal | Đo query plan, bytes, CPU và p95/p99 |

## 15. Bài tập và câu hỏi tự kiểm tra

### Bài tập 1 — MongoDB

Collection `orders` chứa `_id`, `tenantId`, `customerId`, `status`, `totalAmount`, `items` và `internalNote`.

1. Viết truy vấn trả 20 đơn hàng gần nhất của một tenant với `_id`, `status`, `totalAmount`.
2. Xác định filter, sort, projection và chỉ mục cần đánh giá.
3. Nếu `internalNote` mới được bổ sung, giải thích vì sao projection include giúp hạn chế rò rỉ.
4. Xây dựng DTO riêng và giải thích lý do không `save` DTO đó trở lại document gốc.

### Bài tập 2 — Redis và Cassandra

Redis hash `session:abc` gồm `userId`, `expiresAt`, `permissions`, `lastSeenIp`. Một endpoint chỉ cần userId và expiresAt. Hãy viết lệnh Redis phù hợp, rồi mô tả hành vi khi một field thiếu. Nếu cùng dữ liệu được lưu bằng `SET` JSON string, điều gì thay đổi?

Cassandra có bảng `events_by_device` như ở mục 5. Hãy viết CQL cho màn hình chỉ cần `event_type` và `occurred_at`, xác định partition key bắt buộc. Sau đó giải thích vì sao không thể chỉ thay `SELECT *` thành `SELECT event_type` để truy vấn mọi sự kiện ERROR trên toàn cluster một cách hiệu quả.

### Bài tập 3 — Neo4j và API tổng hợp

Một ứng dụng muốn lấy tên 10 người mà user đang theo dõi:

1. Viết Cypher trả `friend.id` và `friend.displayName`, có giới hạn kết quả.
2. Khi node ban đầu có hàng triệu cạnh, projection giảm được chi phí gì, còn vấn đề gì chưa giải quyết?
3. Nếu cần trả kết quả đồng thời từ Redis cache và MongoDB, đề xuất chính sách consistency và fallback khi cache miss.

### Câu hỏi tự kiểm tra

1. Khác biệt giữa **filter**, **projection** và **access path** là gì?
2. Vì sao một truy vấn MongoDB trả ít field hơn chưa chắc là covered query?
3. Khi nào Redis `HMGET` là lựa chọn phù hợp hơn `GET` hoặc `HGETALL`?
4. Tại sao `SELECT` vài cột trong Cassandra không thay thế thiết kế partition key?
5. Vì sao Neo4j `RETURN n.name` không tự giảm số quan hệ phải duyệt?
6. Spring Data interface projection có tự bảo đảm mọi backend chỉ đọc các field tương ứng hay không?
7. Rủi ro khi dùng đối tượng Java chỉ được tải một phần để thực hiện thao tác ghi là gì?
8. Vì sao projection không thể thay thế quyền truy cập hoặc hợp đồng độ mới của dữ liệu?
9. Một phép đo nào phân biệt được cải thiện payload với cải thiện access path?

**Ghi nhớ:** Projection là hợp đồng **trả những trường cần thiết**, nhưng hiệu quả còn phụ thuộc filter và cách tìm dữ liệu. Với MongoDB, dùng document projection và kiểm tra index; với Redis, chọn field theo cấu trúc dữ liệu; với Cassandra, SELECT cột trên partition phù hợp; với Neo4j, RETURN thuộc tính nhưng vẫn phải kiểm soát traversal. Trong Java, ưu tiên read model tường minh, giữ thông tin cần cho phân trang, bảo vệ dữ liệu nhạy cảm và không ghi lại một partial entity như thể nó là bản ghi đầy đủ.
