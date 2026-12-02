# Truy vấn theo khóa khác với quét toàn bộ dữ liệu

Trong cơ sở dữ liệu NoSQL, hai lời gọi cùng trả về một bản ghi có thể có chi phí rất khác nhau. Nếu ứng dụng biết **khóa để đến đúng dữ liệu**, hệ quản trị thường có thể giới hạn phạm vi đọc. Nếu ứng dụng chỉ đưa một điều kiện không được hỗ trợ bởi khóa hoặc chỉ mục, hệ thống có thể phải **quét một lượng lớn dữ liệu**, đôi khi trên nhiều nút. Tính đúng đắn của kết quả không tự nói lên hiệu quả của truy vấn.

Bài học thuộc chương **Truy vấn và chỉ mục** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Mục tiêu là giúp lập trình viên Java phân biệt truy vấn theo khóa, tra cứu bằng chỉ mục, đọc theo phạm vi và quét toàn bộ; vận dụng với **MongoDB** (document), **Redis** (key–value), **Cassandra** (wide-column) và **Neo4j** (graph). Việc hiểu đường truy cập này là nền tảng để chọn driver, thiết kế đọc/ghi, lựa chọn chỉ mục, mức nhất quán và cách mở rộng, đồng thời xử lý đúng timeout hoặc lỗi truy vấn.

## 1. Một kết quả, nhiều đường truy cập

Giả sử có **10 triệu sự kiện** và API cần trả về 20 sự kiện mới nhất của người dùng `u42` trong tháng `2026-11`. Có ít nhất ba cách tiếp cận:

1. **Biết khóa hoặc phân vùng**: dùng `(tenantId, userId, month)` để đến nhóm sự kiện cần thiết, đọc theo thứ tự thời gian và dừng sau 20 kết quả.
2. **Dùng chỉ mục hỗ trợ bộ lọc/sắp xếp**: tra cứu chỉ mục phù hợp, lấy các bản ghi tương ứng và giới hạn kết quả.
3. **Quét dữ liệu**: kiểm tra từng bản ghi hoặc một tập bản ghi rất lớn, lọc theo user rồi sắp xếp để tìm 20 kết quả mới nhất.

Ba phương án có thể trả cùng 20 sự kiện trong điều kiện dữ liệu không thay đổi, nhưng tiêu thụ CPU, I/O, băng thông và số lần liên lạc giữa các nút khác nhau.

| Đường truy cập | Tín hiệu đầu vào | Phạm vi hệ thống cần xem xét | Chi phí/rủi ro chính |
| --- | --- | --- | --- |
| **Key lookup** | Khóa định danh chính xác như `_id`, Redis key hoặc node ID nghiệp vụ có index | Thường thu hẹp nhanh đến một đối tượng/khóa | Độ trễ mạng, topology, replica; khóa nóng hoặc tải cao vẫn có thể gây chậm |
| **Partition lookup + range** | Biết partition key, có điều kiện cho clustering/range | Một phân vùng logic hoặc tập giới hạn phân vùng | Phân vùng quá lớn/nóng; phạm vi đọc rộng |
| **Index lookup** | Có chỉ mục hỗ trợ điều kiện lọc, sort, projection | Các entry của index và có thể thêm tài liệu/hàng gốc | Độ chọn lọc kém, nhiều index entry, lookup ngược, index tốn ghi |
| **Collection/table/label scan** | Điều kiện không có đường tra cứu hiệu quả hoặc chủ đích đọc mọi đối tượng | Nhiều bản ghi/partition/node, có thể nhiều máy | Độ trễ và tài nguyên tăng theo dữ liệu; ảnh hưởng các truy vấn khác |

**Không nên kết luận:** “có index là O(1)”, “lệnh `LIMIT 20` sẽ chỉ đọc 20 bản ghi”, hoặc “không dùng primary key là quét toàn bộ”. Cơ chế thực thi phụ thuộc từng database, kiểu chỉ mục, điều kiện, số lượng kết quả và kế hoạch mà bộ tối ưu chọn.

### 1.1. Quét toàn bộ không đồng nghĩa với truy vấn sai

Quét có thể **hợp lý** cho bộ dữ liệu nhỏ, xuất dữ liệu nền, tính toán offline, kiểm kê hoặc một tác vụ cần đi qua mọi bản ghi. Vấn đề xảy ra khi một API độ trễ thấp vô tình quét dữ liệu ngày càng lớn trên đường request chính, nhất là lúc nhiều người dùng gọi đồng thời.

Cần hỏi: **Có cần xem tất cả dữ liệu để trả kết quả không?** Nếu không, hãy tìm cách dùng khóa hoặc chỉ mục để thu hẹp phạm vi từ đầu.

## 2. Khóa, chỉ mục, phân vùng và điều kiện truy vấn

Bốn khái niệm thường đi cùng nhau nhưng không thay thế nhau:

- **Khóa định danh** nhận diện bản ghi hoặc đối tượng: ví dụ `orders._id = "o1001"` trong MongoDB, `profile:u42` trong Redis, `User.id = "u42"` trong Neo4j.
- **Khóa phân vùng / shard key** giúp hệ thống xác định nơi lưu hoặc node cần liên hệ. Biết ID định danh **không luôn đủ** để định tuyến vào một shard nếu ID không phải shard key hoặc không chứa điều kiện định tuyến cần thiết.
- **Chỉ mục (index)** là cấu trúc phụ giúp tìm bản ghi phù hợp với một số biểu thức lọc/sắp xếp. Index có thể được xây trên trường ID hoặc trường nghiệp vụ khác.
- **Điều kiện truy vấn (predicate)** là biểu thức yêu cầu dữ liệu nào được giữ lại, ví dụ `customerId = "u42"`, `createdAt >= ...` hoặc `city = "Huế"`.

Một truy vấn cần vượt qua hai câu hỏi độc lập:

1. **Định tuyến:** gửi truy vấn đến node, shard hoặc partition nào?
2. **Tìm trong phạm vi đó:** dùng chỉ mục/khóa để tìm hàng thích hợp hay phải quét nhiều hàng?

Ví dụ, MongoDB có index trên `customerId` nhưng một collection đã sharding theo trường khác có thể phải liên hệ nhiều shard nếu điều kiện không chứa shard key phù hợp. Tương tự, Cassandra có thể định tuyến đúng một partition nhưng vẫn đọc quá nhiều hàng trong partition đó nếu phạm vi clustering quá rộng.

```mermaid
flowchart TD
    A[API Java nhận tham số truy vấn] --> B{Biết khóa định tuyến phù hợp?}
    B -->|Có| C[Thu hẹp partition hoặc shard]
    B -->|Không| D[Có thể phải hỏi nhiều partition hoặc shard]
    C --> E{Có index/thứ tự hỗ trợ lọc và sắp xếp?}
    D --> E
    E -->|Có| F[Đọc tập ứng viên nhỏ hơn]
    E -->|Không| G[Quét phạm vi dữ liệu lớn]
    F --> H[Trả kết quả và số liệu truy vấn]
    G --> H
```

Không phải mọi hệ đều có shard, index hay bộ tối ưu giống nhau. Sơ đồ là quy trình đặt câu hỏi khi thiết kế, không phải mô tả thuật toán cố định của bốn công nghệ.

## 3. MongoDB: tra cứu `_id`, quét collection và truy vấn dùng index

MongoDB lưu BSON document trong collection. MongoDB tạo **chỉ mục duy nhất trên `_id`** theo mặc định; tra cứu một tài liệu theo `_id` vì vậy có đường truy cập được tối ưu. Với những trường khác, phải xét các index đang tồn tại, tính chọn lọc và cách sort.

### 3.1. Tìm theo khóa định danh

```javascript
db.orders.findOne({ _id: "o1001" });
```

Truy vấn này có thể dùng index `_id` để đến tài liệu cụ thể, thay vì quét toàn bộ collection. Tuy nhiên, trong một collection đã **sharding**, truy vấn chỉ có `_id` vẫn có thể phải được gửi đến nhiều shard nếu `_id` không phải shard key và không cung cấp đủ điều kiện định tuyến. **Index tra cứu cục bộ** và **định tuyến giữa shard** là hai lớp tối ưu riêng.

### 3.2. Một điều kiện lọc không bảo đảm có chỉ mục phù hợp

```javascript
db.orders.find({
  customerId: "u42",
  status: "PAID"
}).sort({ placedAt: -1 }).limit(20);
```

Nếu collection lớn nhưng thiếu chỉ mục hỗ trợ, máy chủ có thể phải kiểm tra nhiều tài liệu, lọc và sắp xếp. Thêm `limit(20)` **không tự bảo đảm** chỉ 20 tài liệu được xem: để chọn 20 tài liệu mới nhất, hệ thống có thể vẫn cần duyệt lượng lớn dữ liệu và tính thứ tự.

Một chỉ mục ghép được thiết kế theo mẫu đọc trên:

```javascript
db.orders.createIndex({
  customerId: 1,
  status: 1,
  placedAt: -1,
  _id: -1
});

db.orders.find({
  customerId: "u42",
  status: "PAID"
}).sort({
  placedAt: -1,
  _id: -1
}).limit(20);
```

Hai trường đầu được dùng cho bộ lọc bằng; `placedAt` cùng `_id` hỗ trợ sắp xếp có thứ tự ổn định. Đây là **một ứng viên index**, cần đo với dữ liệu và tần suất truy vấn thật. Không tự động thêm index cho mọi trường: index chiếm bộ nhớ/đĩa và làm tăng chi phí `insert`, `update`, `delete`.

Nếu API đa tenant luôn lọc theo `tenantId`, cần xem xét cả `tenantId` trong bộ lọc/index; trường này còn có thể liên quan đến chính sách phân vùng và cách định tuyến.

### 3.3. Đọc kế hoạch thực thi bằng `explain`

```javascript
db.orders.find({
  customerId: "u42",
  status: "PAID"
}).sort({
  placedAt: -1,
  _id: -1
}).limit(20).explain("executionStats");
```

Các tín hiệu đáng đọc:

| Tín hiệu trong `explain` | Ý nghĩa khi phân tích |
| --- | --- |
| `winningPlan` | Các bước mà planner chọn, ví dụ truy cập index, đọc tài liệu, lọc hoặc sắp xếp |
| `COLLSCAN` | Một nhánh thực thi đang quét collection |
| `IXSCAN` hoặc biến thể truy cập index ở engine/phiên bản tương ứng | Có bước quét index; cần xét thêm số entry và bước đọc tài liệu |
| `totalKeysExamined` | Số entry index được xem trong phần thống kê thực thi |
| `totalDocsExamined` | Số tài liệu được đọc/kiểm tra |
| `nReturned` | Số tài liệu trả về |

Không phải lúc nào `IXSCAN` cũng tối ưu; nếu bộ lọc quá ít chọn lọc, đọc rất nhiều entry và sau đó rất nhiều tài liệu vẫn đắt. Đôi khi planner chọn `COLLSCAN` cho collection nhỏ là hợp lý. Ngoài ra, index có thể dùng để lọc nhưng vẫn còn bước sort tốn kém hoặc cần tìm tài liệu gốc.

**Chỉ số hữu ích** là tỷ lệ tài liệu được kiểm tra so với kết quả trả về, cùng latency và lượng dữ liệu I/O. Chẳng hạn một truy vấn trả 20 đơn nhưng kiểm tra 800.000 tài liệu cần được điều tra, dù về mặt chức năng nó vẫn trả kết quả đúng. Không dùng `explain("executionStats")` vô hạn trên truy vấn nặng trong môi trường đang quá tải; việc đo có chi phí.

### 3.4. Ví dụ truy cập từ MongoDB Java Sync Driver

Giả sử `mongoDatabase` đã được cấu hình và tái sử dụng, `_id` là `String`:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import java.util.List;

MongoCollection<Document> orders = mongoDatabase.getCollection("orders");

// Truy vấn theo _id:
Document order = orders.find(Filters.eq("_id", "o1001")).first();

// Truy vấn theo bộ lọc và thứ tự cần index ghép phù hợp:
List<Document> recentPaid = orders.find(
        Filters.and(
            Filters.eq("customerId", "u42"),
            Filters.eq("status", "PAID")
        )
    ).sort(
        Sorts.orderBy(
            Sorts.descending("placedAt"),
            Sorts.descending("_id")
        )
    ).limit(20).into(new java.util.ArrayList<>());
```

`find(...)` trong driver không tự quyết định giúp ứng dụng cấu trúc index hoặc shard key. Nếu số lượng kết quả có thể rất lớn, cần giới hạn `limit`, projection và cách phân trang. Với thao tác đọc nhạy cảm, chọn `readPreference`/`readConcern` theo tính nhất quán mong muốn, vì replica có thể mang dữ liệu trễ theo cấu hình.

## 4. Redis: tra khóa trực tiếp khác hoàn toàn với tìm khóa bằng `SCAN`

Trong Redis, phần lớn thao tác có một **key đã biết trước**. Tra cứu trực tiếp qua key là điểm mạnh của key–value model:

```redis
GET profile:u42
HGET user:u42 city
EXISTS session:u42:s19
ZSCORE leaderboard:2026-11 u42
```

Đây là các thao tác có tên key cụ thể. Nhiều lệnh tra cứu key/field của Redis có độ phức tạp trung bình rất nhỏ, nhưng độ trễ còn phụ thuộc mạng, kích thước giá trị, tải server và cấu trúc dữ liệu. Ví dụ lấy một toàn bộ hash/set rất lớn có thể phải truyền số phần tử lớn; không thể nói tất cả thao tác có key đều tốn O(1).

### 4.1. Tại sao `KEYS` không phải công cụ tìm kiếm của API?

```redis
KEYS user:*
```

Lệnh trên quét keyspace để tìm mọi key khớp mẫu. Với hàng triệu khóa, lệnh có thể làm server Redis bận xử lý và gây ảnh hưởng đến độ trễ của các request khác. **Không dùng `KEYS` làm đường truy vấn chính của API production** để “lọc danh sách người dùng”.

Thay vào đó, `SCAN` giúp duyệt keyspace **từng đợt**:

```redis
SCAN 0 MATCH user:* COUNT 100
# Giả sử trả về cursor 8123 và một nhóm key.
SCAN 8123 MATCH user:* COUNT 100
# Lặp đến khi cursor trả về là 0.
```

Cần hiểu chính xác:

- `SCAN` là **duyệt có cursor**, chứ **không phải index tìm kiếm theo prefix**. `MATCH user:*` lọc key được duyệt; nó không biến truy vấn thành lookup trực tiếp bằng tiền tố.
- `COUNT 100` là **gợi ý lượng công việc**, không bảo đảm mỗi lượt trả đúng 100 khóa.
- Một vòng `SCAN` hoàn chỉnh có thể trả **trùng key** và trong lúc keyspace thay đổi, một số key có thể xuất hiện hoặc biến mất tùy thời điểm; công việc cần chịu được trùng và thay đổi.
- Trong **Redis Cluster**, để duyệt toàn bộ keyspace cần xem cách scan từng node phù hợp với client/topology; gọi một node đơn lẻ không tự tương đương quét toàn cluster.
- `SCAN` phù hợp hơn cho tác vụ bảo trì/kiểm kê được giới hạn tốc độ; không nên là công cụ chính để lọc người dùng theo email, trạng thái hay thành phố.

### 4.2. Muốn tìm theo thuộc tính phải có một đường truy cập khác

Giả sử API hỏi “những user thuộc thành phố Huế”. Nếu hồ sơ được lưu tại `user:{id}`, Redis không tự có index tùy ý trên trường `city` của mỗi giá trị. Một lựa chọn là **secondary lookup structure do ứng dụng duy trì**:

```redis
SADD city:hue:users u42
SADD city:hue:users u55
SREM city:hanoi:users u42

# Kiểm tra một user thuộc nhóm:
SISMEMBER city:hue:users u42

# Duyệt set thành từng đợt khi set lớn:
SSCAN city:hue:users 0 COUNT 100
```

Đối với truy vấn theo điểm/xếp hạng, có thể dùng sorted set:

```redis
ZADD scores:course17 920 u42
ZADD scores:course17 840 u55
ZRANGE scores:course17 0 19 REV WITHSCORES
```

Các cấu trúc phụ giúp đọc theo một mẫu cụ thể nhưng tạo nghĩa vụ **đồng bộ khi dữ liệu thay đổi**. Ví dụ đổi `city` phải cập nhật đúng set cũ/set mới; nếu hồ sơ cập nhật nhưng index thủ công thất bại, kết quả truy vấn có thể sai lệch. Có thể dùng transaction/script trong phạm vi được Redis hỗ trợ, hoặc xây cơ chế đồng bộ/đối soát. Nếu dùng tính năng search/index mở rộng của một bản phân phối Redis, phải xét đúng module, schema, chi phí ghi và khả năng triển khai tương ứng.

### 4.3. Từ Java với Lettuce: lấy theo key

```java
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

// connection được tạo và quản lý bởi tầng hạ tầng.
RedisCommands<String, String> redis = connection.sync();

String profileJson = redis.get("profile:u42");
if (profileJson == null) {
    // Cache miss/TTL/eviction: áp dụng fallback từ nguồn chuẩn.
}
```

`GET` không tự hỗ trợ yêu cầu “tìm mọi profile có city = Huế”. Nếu sản phẩm cần chức năng đó với lượng lớn dữ liệu, nên thiết kế index hoặc chọn datastore/truy vấn phù hợp thay vì duyệt `SCAN` rồi tải từng profile trong mỗi request.

## 5. Cassandra: biết partition key quyết định đường đọc chính

Cassandra tối ưu cho phân phối dữ liệu và đọc/ghi theo **partition key**. Trong một partition, **clustering columns** xác định thứ tự của các hàng. Thiết kế bảng cần đi từ các truy vấn cần phục vụ, không dựa vào việc có thể viết bất kỳ điều kiện `WHERE` nào như với SQL tổng quát.

### 5.1. Bảng phục vụ truy vấn cụ thể

API: “Lấy 20 hoạt động mới nhất của `u42` trong tháng 11, tenant `t1`”.

```sql
CREATE TABLE activity_by_user_month (
    tenant_id text,
    user_id text,
    event_month text,
    occurred_at timestamp,
    event_id uuid,
    event_type text,
    payload text,
    PRIMARY KEY ((tenant_id, user_id, event_month),
                 occurred_at, event_id)
) WITH CLUSTERING ORDER BY
    (occurred_at DESC, event_id ASC);
```

`(tenant_id, user_id, event_month)` là **partition key tổng hợp** (được bao bởi hai lớp ngoặc tròn trong khai báo khóa chính); `occurred_at` và `event_id` là clustering columns. Để đọc nhanh một partition:

```sql
SELECT occurred_at, event_id, event_type
FROM activity_by_user_month
WHERE tenant_id = 't1'
  AND user_id = 'u42'
  AND event_month = '2026-11'
LIMIT 20;
```

Đường truy cập này biết đủ thành phần partition key để định vị các replica chịu trách nhiệm, và dữ liệu nằm theo thứ tự clustering phù hợp cho 20 hàng đầu tiên. Nếu partition chứa quá nhiều dữ liệu, bucket theo tháng có thể phải đổi thành ngày/giờ hoặc một quy tắc phân vùng khác dựa trên lưu lượng thật.

### 5.2. Vì sao thiếu partition key không phải phép quét tùy ý rẻ?

Giả sử muốn tìm mọi sự kiện có `event_type = 'LOGIN_FAILED'` trên toàn bộ tenant:

```sql
-- Không phải truy vấn được thiết kế cho bảng trên:
SELECT * FROM activity_by_user_month
WHERE event_type = 'LOGIN_FAILED';
```

Với schema trên, điều kiện này không có đường đọc chính bằng partition key. Cassandra có thể từ chối truy vấn hoặc yêu cầu phương án lọc/index phù hợp. Thêm `ALLOW FILTERING` không làm truy vấn trở thành lookup nhanh; nó cho phép những trường hợp lọc có thể phải đọc rất nhiều dữ liệu trước khi trả kết quả. Chi phí lớn và không dự đoán tốt khi số partition tăng.

Các cách giải quyết tùy nghiệp vụ:

1. Tạo **bảng khác theo mẫu truy vấn** (chẳng hạn `failed_logins_by_tenant_day` có khóa theo tenant/ngày và clustering theo thời gian), chấp nhận việc ghi/đồng bộ vào nhiều bảng theo quy tắc nghiệp vụ.
2. Đánh giá **secondary index**, bao gồm Storage-Attached Index (SAI) ở phiên bản/triển khai Cassandra hỗ trợ, cùng giới hạn và chi phí của kiểu truy vấn cụ thể. Không coi index là phép thay thế cho thiết kế partition key.
3. Chuyển tác vụ lọc rất rộng sang pipeline phân tích hoặc hệ thống tìm kiếm thích hợp nếu nhu cầu thật sự là truy vấn đa chiều trên dữ liệu lớn.

Không nên tạo partition theo mỗi giá trị rất phổ biến như `status = ACTIVE` rồi dồn hàng triệu user vào một partition. Hãy cân nhắc **phân bố dữ liệu, kích thước partition và số lần truy cập nóng**.

### 5.3. Đọc bằng Apache Cassandra Java Driver 4.x

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;

// cqlSession được tái sử dụng và cấu hình local datacenter.
PreparedStatement findRecent = cqlSession.prepare("""
    SELECT occurred_at, event_id, event_type
    FROM activity_by_user_month
    WHERE tenant_id = ?
      AND user_id = ?
      AND event_month = ?
    LIMIT 20
    """);

ResultSet rows = cqlSession.execute(
    findRecent.bind("t1", "u42", "2026-11")
);
for (Row row : rows) {
    String eventType = row.getString("event_type");
    // Xử lý dữ liệu trả về.
}
```

Prepared statement giúp dùng tham số đúng kiểu và có thể cung cấp metadata để driver định tuyến khi phù hợp. Nó **không** sửa được truy vấn thiếu partition key. Cấu hình `consistency level`, các replica đang sẵn sàng và timeout ảnh hưởng việc có đọc được dữ liệu hay không; không nên lén giảm mức consistency chỉ để che lỗi truy vấn không phù hợp.

Với danh sách lớn hơn, driver có paging nhưng **page size khác với thiết kế truy vấn có chọn lọc**. Phân trang một truy vấn phải chạm rất nhiều partition vẫn có thể đắt và khó dự đoán.

## 6. Neo4j: tìm node bắt đầu và duyệt đồ thị khác quét mọi node

Neo4j dùng node, relationship và property. Truy vấn đồ thị hiệu quả thường gồm hai chặng:

1. **Tìm tập node bắt đầu nhỏ** bằng nhãn/property và index/constraint phù hợp.
2. **Duyệt quan hệ** từ tập đầu vào đó theo hướng, loại cạnh và số bước cần thiết.

Giả sử có node `User` với property `id`, và relationship `FOLLOWS`:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
RETURN v.id AS followedId
ORDER BY followedId
LIMIT $limit;
```

Unique constraint cho `User.id` giúp giữ ID nghiệp vụ duy nhất và có backing index cho việc tìm node theo ID. Từ node `u`, Neo4j có thể duyệt các relationship `FOLLOWS` ra ngoài. **Đọc hàng xóm** là một mẫu truy cập khác với “lấy tất cả User, đọc property rồi tự tìm mối quan hệ trong Java”.

### 6.1. Mẫu truy vấn khiến phạm vi lớn lên

```cypher
// Không hạn chế điểm bắt đầu hoặc chiều sâu:
MATCH (u:User)-[:FOLLOWS*1..5]->(candidate:User)
RETURN candidate.id
LIMIT 20;
```

Truy vấn trên có thể phải xem nhiều node bắt đầu và rất nhiều đường đi. `LIMIT 20` không phải lời bảo đảm rằng planner chỉ duyệt 20 cạnh. Nếu nghiệp vụ chỉ cần gợi ý bậc hai cho `u42`, nên đặt ràng buộc điểm bắt đầu và độ sâu:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(m:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> u
  AND NOT EXISTS {
    MATCH (u)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.id AS candidateId,
       count(DISTINCT m) AS mutualCount
ORDER BY mutualCount DESC, candidateId ASC
LIMIT $limit;
```

Ngay cả khi điểm bắt đầu đã được tìm bằng index, **fan-out** (số cạnh từ các node trung gian) vẫn có thể rất lớn. Cần giới hạn sản phẩm, đo đồ thị có độ liên kết tương tự thực tế, và nếu cần, thiết kế cách lưu tính toán gợi ý trước.

### 6.2. Đọc `EXPLAIN` và `PROFILE`

```cypher
EXPLAIN
MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
RETURN v.id
LIMIT 20;
```

Các plan operator thường gặp (tên có thể khác theo phiên bản):

| Operator / tín hiệu | Ý nghĩa |
| --- | --- |
| `NodeIndexSeek` / bước truy cập index tương ứng | Tìm điểm bắt đầu qua index |
| `NodeByLabelScan` / label scan | Duyệt các node mang một nhãn để tìm ứng viên |
| `Expand` / traversal operator | Duyệt relationship từ node đã có |
| `DbHits` trong `PROFILE` | Chỉ báo lượng truy cập cơ sở dữ liệu của kế hoạch |
| Số hàng giữa các bước | Có bị nhân lên nhiều lần do fan-out, pattern hoặc phép nối không? |

`EXPLAIN` cho kế hoạch dự kiến mà không chạy truy vấn lấy dữ liệu; `PROFILE` thực thi và thu số liệu nên phải dùng thận trọng với truy vấn nặng. Không thể kết luận chỉ dựa trên sự hiện diện của index rằng mọi truy vấn graph đều tối ưu; điều kiện property, độ chọn lọc và số đường đi mới quyết định chi phí thực tế.

### 6.3. Ví dụ Neo4j Java Driver

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import java.util.List;
import java.util.Map;

// neo4jDriver được tạo dài hạn tại tầng hạ tầng.
try (Session session = neo4jDriver.session()) {
    List<String> following = session.executeRead(tx ->
        tx.run("""
            MATCH (u:User {id: $userId})-[:FOLLOWS]->(v:User)
            RETURN v.id AS id
            ORDER BY id
            LIMIT $limit
            """, Map.of("userId", "u42", "limit", 20))
          .list(record -> record.get("id").asString())
    );
}
```

`executeRead` là managed read transaction; callback có thể được retry theo chính sách driver, nên không đặt side effect ngoài Neo4j trong callback. Session có vòng đời ngắn, còn `Driver` nên được tái sử dụng. Hãy trả DTO/domain data cho tầng ứng dụng, tránh trả trực tiếp record của driver cho API.

## 7. So sánh trên cùng một bài toán nghiệp vụ

Xét hệ thống học tập có các yêu cầu: (A) lấy hồ sơ `u42`, (B) lấy 20 hoạt động mới nhất theo tháng, (C) tìm người học đang theo dõi `u42`, (D) xuất toàn bộ dữ liệu để kiểm tra offline.

| Datastore | A: Tra cứu cụ thể | B: Top 20 theo người/tháng | C: Quan hệ theo dõi | D: Đọc toàn bộ có kiểm soát |
| --- | --- | --- | --- | --- |
| **MongoDB** | `find({_id: ...})` dùng index `_id` | Index ghép cho lọc và sort; xét shard key | Dùng tham chiếu/aggregation nếu mô hình dữ liệu phù hợp | Cursor/stream theo batch, giới hạn tải |
| **Redis** | `GET profile:u42` hoặc `HGETALL user:u42` | Sorted set/bảng tra cứu được thiết kế cho mẫu này; tránh quét keyspace | Set/adjacency key do ứng dụng quản lý | `SCAN`/`SSCAN` theo cursor, giới hạn tốc độ, chịu trùng |
| **Cassandra** | Bảng với primary/partition key phù hợp | Partition key `(tenant,user,month)`, clustering theo thời gian | Bảng theo truy vấn nếu thực sự phù hợp; không có join graph tổng quát | Quét token range hoặc công cụ bulk/export thích hợp; phân tán và điều phối |
| **Neo4j** | `MATCH (:User {id: ...})` dùng index/constraint | Không phải mặc định tối ưu cho event feed thời gian lớn | Duyệt `FOLLOWS` từ node đã xác định | Truy vấn/batch xuất có kiểm soát; tránh traversal vô hạn |

Không nhất thiết dùng cả bốn kho dữ liệu trong một hệ thống thật. Bảng cho thấy **đường truy cập tự nhiên** của từng mô hình để quyết định dữ liệu ở đâu và API nào thực sự cần một datastore chuyên biệt.

## 8. `LIMIT`, phân trang và chọn lọc: ba khái niệm riêng

Một API trả ít kết quả **không đảm bảo** database chỉ đọc ít dữ liệu. Cần phân biệt:

- **Số bản ghi trả về:** do `LIMIT` hoặc page size giới hạn.
- **Số bản ghi/entry ứng viên đã xem:** phụ thuộc khóa, index, điều kiện và sort.
- **Số phân vùng/nút được liên hệ:** phụ thuộc shard/partition routing và topology.

Ví dụ phân trang đơn hàng MongoDB bằng `skip`:

```javascript
db.orders.find({ customerId: "u42" })
  .sort({ placedAt: -1, _id: -1 })
  .skip(200000)
  .limit(20);
```

Với offset rất lớn, hệ thống thường phải vượt qua lượng lớn kết quả trước khi tới trang mong muốn, ngay cả khi có index phù hợp. Khi có khóa sắp xếp ổn định, **keyset/cursor pagination** thường giúp tiếp tục từ vị trí trước:

```javascript
// Trang tiếp theo sau cặp (lastPlacedAt, lastId).
db.orders.find({
  customerId: "u42",
  $or: [
    { placedAt: { $lt: lastPlacedAt } },
    { placedAt: lastPlacedAt, _id: { $lt: lastId } }
  ]
}).sort({ placedAt: -1, _id: -1 }).limit(20);
```

Đây là một mẫu minh họa cần index phù hợp và phải truyền giá trị `lastPlacedAt`, `lastId` từ bản ghi cuối trang trước. Nếu dữ liệu có thêm/xóa trong lúc phân trang, cần định nghĩa tính nhất quán của các trang: keyset giúp ổn định hướng duyệt nhưng không tự cung cấp snapshot của toàn bộ dataset.

Tương tự:

- Redis `SCAN` dùng cursor để duyệt, không phải phân trang tìm kiếm có thứ tự và không bảo đảm snapshot.
- Cassandra paging state hỗ trợ đọc kết quả từng đợt, không biến truy vấn lọc rộng thành truy vấn theo partition key.
- Neo4j `SKIP/LIMIT` trên tập traversal lớn không sửa được chi phí fan-out; cần giới hạn điểm bắt đầu, độ sâu và có thể phân trang theo thuộc tính phù hợp.

## 9. Chỉ mục giúp đọc, nhưng có giá khi ghi và mở rộng

Chỉ mục có lợi khi giảm được tập ứng viên cần đọc; đổi lại, duy trì index cũng là công việc mỗi khi dữ liệu được tạo, sửa hoặc xóa.

| Quyết định | Lợi ích có thể đạt | Chi phí hoặc rủi ro |
| --- | --- | --- |
| Index trên field tra cứu thường dùng | Giảm số bản ghi cần xem | Dung lượng lưu trữ, chi phí ghi/cập nhật |
| Composite index theo lọc + sort | Có thể tránh bước sort lớn và phục vụ nhiều query có cùng prefix | Phải chọn thứ tự field hợp lý; query khác có thể không tận dụng được |
| Bảng/lookup cấu trúc phụ riêng | Đường đọc nhanh cho access pattern quan trọng | Dữ liệu lặp, cập nhật nhiều nơi, cần xử lý sai lệch |
| Partition key chi tiết/bucket thời gian | Phân tán dữ liệu, tránh partition quá lớn | Truy vấn nhiều bucket phải kết hợp kết quả |
| Index trên thuộc tính đồ thị | Tìm node bắt đầu nhanh | Không giảm chi phí duyệt số cạnh khổng lồ sau node đó |
| Redis secondary set/sorted set | Truy cập theo nhóm hoặc thứ tự phù hợp | Đồng bộ thủ công và nguy cơ hot key |

### 9.1. Các bẫy ở hệ thống phân tán

**Scatter-gather:** Truy vấn không cung cấp khóa định tuyến có thể phải hỏi nhiều shard/partition rồi tổng hợp. Một index cục bộ trên mỗi shard không tự xóa chi phí liên lạc nhiều shard.

**Hot key/partition:** Một khóa được gọi hàng nghìn lần mỗi giây có thể quá tải dù lookup đúng và không hề full scan. Cần caching, phân bố/bucket hoặc thay đổi mô hình đọc/ghi khi phù hợp.

**Đọc từ replica:** Dù dùng index tốt, replica chưa theo kịp vẫn có thể trả trạng thái cũ theo cơ chế nhất quán đã cấu hình. Tốc độ truy vấn và **độ mới dữ liệu** là hai mục tiêu khác nhau.

**Quét dưới tải đồng thời:** Nhiều request mỗi request đều scan một tập lớn có thể làm giảm hiệu năng của cả datastore. Giới hạn đồng thời, timeout, quota và chuyển tác vụ offline ra đường xử lý nền khi cần.

**Index không thay bảo đảm nghiệp vụ:** Index thông thường có thể giúp tìm dữ liệu nhưng không tự cấp phép ghi có điều kiện, giao dịch nguyên tử hoặc uniqueness. Muốn định danh duy nhất hoặc CAS phải dùng ràng buộc/primitive phù hợp từng hệ.

## 10. Đo hiệu năng để chứng minh một truy vấn có phù hợp không

Không dừng lại ở nhận xét “truy vấn này nhìn giống key lookup”. Hãy kiểm chứng bằng **mẫu dữ liệu và tải gần thực tế**, rồi ghi cả hiệu năng lẫn tính đúng đắn.

### 10.1. Quy trình kiểm tra

1. **Ghi mẫu truy vấn:** tham số lọc, sort, trường trả về, giới hạn, mức nhất quán, tần suất và deadline của API.
2. **Đo đường truy cập trước tối ưu:** plan, chỉ số read/scan, lượng dữ liệu, latency `p50/p95/p99`, CPU/I/O và số nút liên hệ.
3. **Đề xuất khóa/index:** dựa trên truy vấn thật, độ chọn lọc, kích thước partition và phân bố tenant/user.
4. **Thử lại với dữ liệu đủ lớn:** kiểm tra cả user thường và user rất nhiều dữ liệu, cả trường hợp điều kiện không tìm thấy kết quả.
5. **Đánh giá chi phí ghi:** dung lượng index, thời gian update/insert, khả năng tranh chấp, đồng bộ dữ liệu phụ và chi phí vận hành.
6. **Xem cả lỗi và deadline:** mất kết nối, timeout, trang lớn, replica trễ, quá tải, và cách ứng dụng Java phản hồi.

### 10.2. Mỗi hệ nên quan sát điều gì?

| Hệ | Tín hiệu phân tích |
| --- | --- |
| **MongoDB** | `explain`: plan, `totalKeysExamined`, `totalDocsExamined`, `nReturned`; sort, shard targeting, lượng I/O |
| **Redis** | Latency, thao tác/giây, số key trả về, thời gian vòng `SCAN`, tải mạng, kích thước hash/set/sorted set, hot key |
| **Cassandra** | Khả năng định tuyến bằng partition key, partition size, tombstone/row read metrics, timeout, consistency, độ trễ coordinator/replica |
| **Neo4j** | `EXPLAIN/PROFILE`: index seek vs label scan, `DbHits`, số row trung gian, expansion fan-out, duration |

Không có một ngưỡng “`docsExamined` lớn hơn 100 là sai” áp dụng chung. Một báo cáo offline có thể chủ động đọc hàng triệu hàng; API đọc một hồ sơ lại phải cố gắng tránh scan từng ấy dữ liệu. Luôn so sánh số đo với **SLO và loại workload**.

## 11. Ví dụ quyết định kiến trúc: dịch vụ học tập Java

Giả sử một nền tảng học tập cần các API:

| API | Khóa có sẵn từ request | Đường truy cập nên xét | Truy vấn dễ gây hại |
| --- | --- | --- | --- |
| `GET /users/u42` | `userId` | MongoDB `_id`/Redis key hoặc datastore nguồn chuẩn tương ứng | `SCAN` Redis mọi khóa rồi tìm tên/ID |
| `GET /users/u42/events?month=2026-11` | `userId, month` và tenant từ xác thực | Cassandra partition theo tenant/user/month + clustering thời gian | Tìm theo `eventType` toàn cluster rồi lọc trong Java |
| `GET /users/u42/following` | `userId` | Neo4j tìm node `User.id` rồi duyệt `FOLLOWS` có hướng | Lấy toàn bộ `User` và cạnh rồi nối trong Java |
| `GET /courses/c17/leaderboard` | `courseId` | Redis sorted set theo course nếu cập nhật và nhất quán phù hợp | Quét profile mọi user rồi sort điểm trong từng HTTP request |
| Báo cáo kiểm kê hàng đêm | Tập dữ liệu đầy đủ | Batch/stream scan có checkpoint, phân trang và giới hạn tải | Một request không timeout, giữ toàn bộ dữ liệu trong RAM |

Giả sử API hoạt động gần đây chạy chậm. Trước khi tăng số node Cassandra, cần xem **truy vấn đã nêu đủ partition key chưa**, một partition có đang quá lớn không, có bao nhiêu replica đáp ứng mức consistency, và dữ liệu được phân trang/sắp xếp ra sao. Nếu API theo người dùng dùng MongoDB, cần xem **index hỗ trợ bộ lọc/sort** và truy vấn có nhắm tới shard phù hợp không. Mở rộng tài nguyên có thể cần thiết, nhưng không thay thế thiết kế đường đọc.

### 11.1. Khi bắt lỗi tại tầng Java

Một kết quả rỗng, một truy vấn scan bị timeout và một phụ thuộc không còn sẵn sàng là các tình huống khác nhau:

- **Không có dữ liệu:** truy vấn đã chạy hợp lệ nhưng không có bản ghi khớp; trả `404` hoặc danh sách rỗng theo hợp đồng API.
- **Truy vấn quá tốn kém:** request hết deadline, hoặc bị giới hạn vì tiêu thụ tài nguyên; cần tối ưu access pattern/index, giảm fan-out và giới hạn tải.
- **Datastore không sẵn sàng:** lỗi kết nối, replica/cluster thiếu khả năng phục vụ; xử lý retry, circuit breaker, readiness/fallback theo yêu cầu.
- **Kết quả thiếu độ mới:** có thể đọc từ replica hoặc read model đang trễ; cần chọn chính sách nhất quán đúng với nghiệp vụ, thay vì mặc định dữ liệu cũ là một “cache miss”.

Với truy vấn đọc thuần, retry có giới hạn đôi khi phù hợp khi có lỗi tạm thời; nó **không** sửa được truy vấn buộc phải scan khối dữ liệu lớn. Ngược lại, thay một lệnh scan bằng index có thể cải thiện hiệu năng nhưng không giải quyết được outage toàn cluster hoặc yêu cầu đọc nhất quán mạnh.

## 12. Bài tập thực hành và lời giải định hướng

**Bài toán:** Một ứng dụng Java có 8 triệu log hoạt động và 1 triệu hồ sơ học viên. Thiết kế ba API:

1. `GET /users/{id}`: lấy một hồ sơ trong nguồn chuẩn.
2. `GET /users/{id}/events?month=2026-11&limit=20`: lấy 20 sự kiện gần nhất trong tháng.
3. `GET /users?city=Hue&limit=20`: tìm 20 học viên theo thành phố, phân trang ổn định.

Hãy trả lời:

1. Khóa nào cần có trong mỗi request? Các API dùng key lookup, index lookup, partition range hay full scan?
2. Trong MongoDB, nếu collection `users` có 1 triệu tài liệu và chỉ có index `_id`, câu `find({city: "Hue"}).limit(20)` có bảo đảm ít đọc không? Nên đo chỉ số nào?
3. Nếu lưu mỗi hồ sơ là một key trong Redis, liệu `SCAN 0 MATCH user:*` có giúp API tìm theo `city` hiệu quả khi dữ liệu tăng không? Có thể tổ chức cấu trúc phụ nào?
4. Nếu dùng Cassandra cho log, cần partition key và clustering columns ra sao để trả 20 sự kiện mới nhất theo tháng?
5. Nếu dùng Neo4j để tìm quan hệ theo dõi, cần bắt đầu từ node nào, index nào, và vì sao truy vấn không giới hạn điểm bắt đầu có thể tốn kém?
6. Sau khi tối ưu truy vấn, vì sao vẫn phải kiểm tra read consistency, timeout, sharding và trường hợp hot key?

**Gợi ý đối chiếu:**

- API 1 nên tìm theo khóa định danh ổn định. Với MongoDB, `_id` có index mặc định; nếu sharding, kiểm tra cả điều kiện định tuyến.
- API 2 phù hợp partition key `(tenantId, userId, eventMonth)` và clustering columns `(occurredAt DESC, eventId)` trong Cassandra. Việc bucket theo tháng cần được điều chỉnh nếu partition quá lớn.
- API 3 cần đường lọc/sort theo thành phố và khóa phá hòa ổn định. MongoDB có thể dùng chỉ mục như `{city: 1, _id: 1}` với truy vấn sắp xếp phù hợp; không mặc định `LIMIT 20` tự tối ưu. Redis cần index cấu trúc phụ được đồng bộ hoặc hệ thống tìm kiếm phù hợp, không dựa vào `SCAN` làm truy vấn trực tuyến.
- Trong Neo4j, index/constraint `User.id` giúp tìm node bắt đầu, sau đó duyệt relationship có hướng và giới hạn bậc. Kết quả vẫn cần được đo khi các node có hàng nghìn cạnh.
- Khi đo, so sánh số record/index entry đã xem, số partition/nút truy cập, latency `p95` và chi phí ghi trước và sau thay đổi.

## 13. Ghi nhớ

**Truy vấn theo khóa** tận dụng thông tin định danh/định tuyến để thu hẹp phạm vi; **tra cứu bằng chỉ mục** dùng cấu trúc phụ cho điều kiện và thứ tự phù hợp; **quét** lần lượt xem một tập dữ liệu lớn hoặc toàn bộ tập đó. Chúng có thể cho kết quả giống nhau nhưng không có cùng khả năng mở rộng.

Trước khi gọi driver Java, hãy mô tả **API cần dữ liệu nào, biết khóa gì và phải đọc bao nhiêu đối tượng để trả lời**. Với MongoDB, xem index, kế hoạch và shard targeting; với Redis, phân biệt `GET` theo key với `SCAN` keyspace; với Cassandra, nêu partition key và clustering key; với Neo4j, tìm node đầu vào rồi duyệt relationship có giới hạn. Chỉ khi kiểm chứng được đường truy cập, độ trễ, mức nhất quán và hành vi khi lỗi, thiết kế truy vấn mới đủ cơ sở để phục vụ dữ liệu ngày càng lớn.
