# Tạo mới, ghi đè, cập nhật và upsert có ý nghĩa khác nhau

Khi một ứng dụng Java ghi dữ liệu vào NoSQL, các tên phương thức như `save`, `put`, `insert`, `update` hoặc `merge` có thể trông tương tự nhưng mang **hợp đồng nghiệp vụ khác nhau**. Cần xác định rõ: bản ghi đã tồn tại chưa, được phép thay thế những trường nào, điều gì xảy ra nếu bản ghi vắng mặt, và một lần gửi lại sau timeout có thể tạo tác dụng phụ hay không.

Trong chương **Thao tác đọc ghi** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, bài này phân biệt bốn ý định chính: **tạo mới (create)**, **ghi đè/thay thế (replace)**, **cập nhật một phần (update)** và **upsert (tạo nếu chưa có, cập nhật nếu đã có)**. Các khái niệm được minh họa bằng MongoDB, Redis, Cassandra và Neo4j. Mục tiêu là giúp lập trình viên Java chọn driver và lệnh phù hợp, đồng thời hiểu các giới hạn về chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.

## 1. Phân biệt bốn ý định trước khi chọn lệnh

Giả sử hệ thống lưu một hồ sơ:

```json
{
  "id": "u42",
  "displayName": "Lan",
  "city": "Hà Nội",
  "preferences": { "theme": "dark" },
  "version": 3
}
```

Một request mang `{ "city": "Huế" }` có thể được hiểu theo nhiều cách. Bảng sau mô tả **ý nghĩa mong muốn ở tầng nghiệp vụ**, chưa mặc định tính năng cụ thể của một database:

| Thao tác | Khi đối tượng chưa tồn tại | Khi đã tồn tại | Phạm vi thay đổi |
| --- | --- | --- | --- |
| **Tạo mới (create / insert-only)** | Tạo đối tượng mới | Từ chối vì đã tồn tại hoặc trả kết quả có điều kiện rõ ràng | Toàn bộ dữ liệu ban đầu được tạo theo hợp đồng |
| **Ghi đè (replace / overwrite)** | Thường báo không tìm thấy nếu thiết kế là *replace-existing*; có hệ cho phép tự tạo | Thay toàn bộ giá trị/tài liệu được chọn | Trường không có trong dữ liệu thay thế có thể bị **mất** |
| **Cập nhật một phần (partial update / patch)** | Thường không làm gì hoặc báo không tìm thấy nếu không bật tạo tự động | Chỉ thay các trường hoặc phần được nêu | Trường không nhắc đến thường được giữ nguyên |
| **Upsert** | **Tạo** từ dữ liệu và điều kiện được cung cấp | **Cập nhật hoặc thay thế** theo lệnh | Phụ thuộc lệnh upsert là kiểu replace hay update |

Ví dụ về ghi đè và cập nhật một phần:

```text
Trước:  {name: "Lan", city: "Hà Nội", preferences: {theme: "dark"}}

REPLACE {name: "Lan", city: "Huế"}
Sau:    {name: "Lan", city: "Huế"}                 // mất preferences

PATCH   {city: "Huế"}
Sau:    {name: "Lan", city: "Huế", preferences: {theme: "dark"}}
```

**Upsert không phải đồng nghĩa với ghi đè.** Nó mô tả hành vi khi *không tìm thấy đối tượng*: thay vì từ chối, hệ thống sẽ tạo mới. Một lệnh `UPDATE ... upsert=true` có thể chỉ thay vài trường, trong khi `REPLACE ... upsert=true` có thể thay cả tài liệu đã tồn tại.

### 1.1. Cần phân biệt thêm điều kiện ghi và tính idempotent

- **Điều kiện tồn tại:** chỉ ghi nếu đối tượng *chưa có* (`if absent`) hoặc *đã có* (`if present`).
- **Điều kiện phiên bản:** chỉ ghi nếu `version` vẫn bằng giá trị đã đọc; giúp tránh hai luồng ghi đè lẫn nhau.
- **Idempotent:** thực hiện cùng một thao tác nhiều lần cho cùng kết quả trạng thái mong muốn, ví dụ đặt `city = "Huế"`; khác với `counter += 1`, vốn có tác dụng tích lũy.
- **Kết quả chưa xác định:** Java timeout sau khi gửi lệnh không cho biết chắc server đã ghi hay chưa. Ghi có vẻ idempotent ở trạng thái cuối vẫn có thể tạo sự kiện, thay TTL hoặc cập nhật timestamp lần nữa.

Do đó, thiết kế API phải mô tả cả **điều kiện áp dụng** và **kết quả khi điều kiện không thỏa**; tên phương thức Java một mình không đủ.

## 2. MongoDB: bốn hành vi có các primitive tương ứng

MongoDB lưu tài liệu BSON, và một thao tác ghi trên **một tài liệu** có tính nguyên tử. Trường `_id` định danh duy nhất trong một collection; các ràng buộc duy nhất khác cần unique index phù hợp. Giả sử collection `users` lưu:

```javascript
{
  _id: "u42",
  displayName: "Lan",
  city: "Hà Nội",
  preferences: { theme: "dark" },
  version: 3
}
```

### 2.1. `insertOne`: yêu cầu tạo mới

```javascript
db.users.insertOne({
  _id: "u43",
  displayName: "Minh",
  city: "Huế",
  version: 1
});
```

Nếu `_id: "u43"` đã có, một lần `insertOne` thông thường nhận lỗi **duplicate key**; nó không cập nhật tài liệu cũ. Với các khóa nghiệp vụ như email, phải đặt unique index nếu muốn database bảo đảm tính duy nhất theo trường đó; việc ứng dụng tự `find` rồi `insert` sẽ có nguy cơ race condition.

Ứng dụng có thể dùng một **ID ổn định từ yêu cầu** để xử lý retry. Khi lần gửi đầu đã tạo thành công nhưng mất phản hồi, lần gửi lại có thể nhận duplicate key; cần đọc lại theo ID và kiểm tra dữ liệu/operation ID trước khi kết luận rằng một người khác tạo trùng.

### 2.2. `replaceOne`: thay thế tài liệu

```javascript
db.users.replaceOne(
  { _id: "u42" },
  {
    _id: "u42",
    displayName: "Lan",
    city: "Huế",
    version: 4
  }
);
```

Nếu tài liệu `u42` tồn tại, các trường ngoài `_id` cũ không có trong replacement, như `preferences`, sẽ bị loại bỏ. `_id` là trường bất biến của tài liệu đang tồn tại; replacement không được đổi `_id` sang giá trị khác. Nếu bộ lọc không khớp, mặc định `replaceOne` **không tạo** tài liệu mới. Có thể chỉ định `upsert: true` nếu thực sự muốn tạo khi chưa có.

Ghi đè phù hợp khi client sở hữu **toàn bộ biểu diễn** cần thay. Nếu client chỉ gửi một biểu mẫu có vài trường, dùng `replaceOne` dễ xóa nhầm dữ liệu thuộc luồng khác.

### 2.3. `updateOne` với toán tử: cập nhật một phần

```javascript
db.users.updateOne(
  { _id: "u42" },
  {
    $set: { city: "Huế" },
    $unset: { legacyFlag: "" }
  }
);
```

`$set` đổi hoặc thêm một trường; `$unset` xóa trường. Các trường không nhắc đến như `preferences` vẫn tồn tại. **Đặt một trường thành `null` bằng `$set` khác với xóa trường bằng `$unset`**: truy vấn theo sự tồn tại của trường có thể cho kết quả khác nhau. Toán tử `$inc` tăng/giảm giá trị số trong cùng thao tác nguyên tử, nhưng `+$1` không an toàn để retry mù nếu không biết lệnh trước đã chạy chưa.

Nếu dùng bộ lọc `{ _id: "u404" }` và tài liệu không tồn tại, `updateOne` mặc định có `matchedCount = 0`, **không tự tạo tài liệu**.

### 2.4. `upsert: true`: tạo nếu chưa có

```javascript
db.users.updateOne(
  { _id: "u45" },
  {
    $set: { displayName: "Hà", city: "Đà Nẵng" },
    $setOnInsert: { createdBy: "registration-service" }
  },
  { upsert: true }
);
```

Nếu không có `_id: "u45"`, MongoDB tạo tài liệu mới dựa vào điều kiện bằng phù hợp và toán tử cập nhật; `$setOnInsert` chỉ được áp dụng khi xảy ra **insert** của upsert. Nếu đã có tài liệu, `$set` cập nhật các trường nêu ra, còn `createdBy` không bị sửa bởi `$setOnInsert`.

Không suy từ tên *upsert* rằng một lệnh có thể an toàn với mọi race condition. Nếu hai client cùng upsert một khóa chưa có, unique index và điều kiện truy vấn ảnh hưởng đến việc một lượt được cập nhật, tạo mới hay nhận lỗi trùng khóa. Các trường hợp xung đột cần được xử lý rõ ở tầng Java.

### 2.5. Ghi có điều kiện bằng phiên bản

```javascript
db.users.updateOne(
  { _id: "u42", version: 3 },
  {
    $set: { city: "Huế" },
    $inc: { version: 1 }
  }
);
```

Tại thời điểm thực thi, chỉ tài liệu có `version = 3` mới bị cập nhật. Nếu một luồng khác đã tăng phiên bản, `matchedCount = 0`. Đây là **optimistic concurrency control**, thích hợp khi thao tác cập nhật phải từ chối trạng thái cũ. **Không bật `upsert: true` một cách máy móc** cho bộ lọc gồm `_id` và `version`: khi phiên bản không khớp, MongoDB có thể cố insert một tài liệu với cùng `_id` và gặp duplicate key, thay vì trả về xung đột phiên bản theo cách mong đợi.

## 3. Ví dụ MongoDB Java Driver: để hợp đồng hiện ngay ở mã

Giả sử `users` là `MongoCollection<Document>` của MongoDB Java Sync Driver, `_id` lưu kiểu `String`. Các kiểu thường dùng gồm `com.mongodb.client.MongoCollection`, `org.bson.Document`, `com.mongodb.client.model.Filters`, `Updates`, `UpdateOptions` và `com.mongodb.client.result.UpdateResult`.

```java
// CREATE: tạo mới; duplicate _id là lỗi, không sửa bản ghi cũ.
users.insertOne(new Document("_id", "u43")
    .append("displayName", "Minh")
    .append("city", "Huế")
    .append("version", 1));

// REPLACE: thay cả tài liệu, chỉ nếu đã tồn tại.
UpdateResult replaced = users.replaceOne(
    Filters.eq("_id", "u42"),
    new Document("_id", "u42")
        .append("displayName", "Lan")
        .append("city", "Huế")
        .append("version", 4)
);

// PATCH: chỉ đổi thành phố, giữ nguyên các trường khác.
UpdateResult patched = users.updateOne(
    Filters.eq("_id", "u42"),
    Updates.set("city", "Huế")
);

// UPSERT: cập nhật trường đã chỉ định, hoặc tạo nếu chưa có.
UpdateResult upserted = users.updateOne(
    Filters.eq("_id", "u45"),
    Updates.combine(
        Updates.set("displayName", "Hà"),
        Updates.setOnInsert("createdBy", "registration-service")
    ),
    new UpdateOptions().upsert(true)
);
```

Một `UpdateResult` cần được đọc **đúng ngữ nghĩa**:

| Giá trị | Cách hiểu |
| --- | --- |
| `getMatchedCount() == 0` khi không upsert | Không có tài liệu khớp bộ lọc; có thể thiếu ID hoặc điều kiện phiên bản không còn đúng. |
| `getMatchedCount() == 1`, `getModifiedCount() == 0` | Tài liệu khớp nhưng nội dung có thể đã bằng giá trị đích; **không đồng nghĩa** lỗi. |
| `getUpsertedId() != null` | Upsert đã thực hiện nhánh **insert** và trả về ID mới. |
| Exception hoặc timeout | Chưa thể suy ra `matchedCount = 0` hay chưa có tác dụng ghi; có thể cần đối soát. |

Để hạn chế race condition khi cập nhật đồng thời, phương thức nghiệp vụ nên mang điều kiện và kết quả rõ ràng:

```java
enum ChangeResult { APPLIED, STALE_OR_MISSING }

ChangeResult changeCityIfVersion(
        MongoCollection<Document> users,
        String userId,
        int expectedVersion,
        String newCity) {
    UpdateResult result = users.updateOne(
        Filters.and(Filters.eq("_id", userId),
                    Filters.eq("version", expectedVersion)),
        Updates.combine(Updates.set("city", newCity),
                        Updates.inc("version", 1))
    );
    return result.getMatchedCount() == 1
        ? ChangeResult.APPLIED
        : ChangeResult.STALE_OR_MISSING;
}
```

Code minh họa **không** bắt exception từ driver rồi biến chúng thành `STALE_OR_MISSING`. Nếu nghiệp vụ cần phân biệt bản ghi không tồn tại và phiên bản sai, cần chính sách đọc/đối soát bổ sung. Trong hệ thống thực, kiểu `version` cần thống nhất, chẳng hạn `long`, và đảm bảo mọi đường ghi đều tuân theo quy ước tăng phiên bản.

## 4. Redis: `SET`, điều kiện tồn tại và cập nhật theo kiểu dữ liệu

Redis là key–value datastore, vì vậy ý nghĩa tạo/ghi đè/cập nhật phụ thuộc **kiểu dữ liệu của giá trị** và lệnh được gọi. Không có một lệnh `UPDATE document` chung cho mọi kiểu.

### 4.1. `SET`: mặc định tạo nếu chưa có, ghi đè nếu đã có

```redis
SET profile:u42 "{\"displayName\":\"Lan\",\"city\":\"Hà Nội\"}"
SET profile:u42 "{\"displayName\":\"Lan\",\"city\":\"Huế\"}"
```

Lần thứ nhất tạo khóa nếu chưa có; lần thứ hai **thay toàn bộ giá trị chuỗi**. Đây là hành vi gần với **upsert bằng replace**. Nếu giá trị cũ là một Redis hash/list thay vì string, `SET` còn thay cả giá trị và kiểu dữ liệu tại khóa đó. Không nên dùng `SET` để chỉnh riêng `city` bên trong một chuỗi JSON khi không có cơ chế cập nhật trường tương ứng.

Điều kiện theo **sự tồn tại của khóa** có thể biểu đạt ngay trong lệnh:

```redis
SET profile:u43 "..." NX
SET profile:u42 "..." XX KEEPTTL
SET request:op-99 accepted NX EX 900
```

- `NX`: chỉ đặt khi khóa chưa tồn tại, gần với **create-if-absent**.
- `XX`: chỉ đặt khi khóa đã tồn tại, gần với **replace-existing**.
- `KEEPTTL`: giữ TTL đang có khi ghi giá trị mới. Theo hành vi mặc định của `SET`, một TTL đang có có thể bị xóa nếu lệnh ghi không dùng `KEEPTTL` hoặc tùy chọn hết hạn mới.
- `EX 900`: đặt hạn 900 giây; thích hợp cho marker tạm thời, **không** tự bảo đảm tính duy nhất vĩnh viễn.

Điều kiện `NX`/`XX` được kiểm tra nguyên tử cùng phép ghi của chính lệnh đó. Nhưng do Redis có TTL, eviction và các chế độ persistence/replication khác nhau, việc khóa hiện không tồn tại có thể có nghĩa nó **đã hết hạn**, không nhất thiết là chưa bao giờ được tạo.

### 4.2. `HSET` là cập nhật theo trường nhưng vẫn có hành vi upsert

```redis
HSET user:u42 displayName "Lan" city "Hà Nội" theme "dark"
HSET user:u42 city "Huế"
HDEL user:u42 theme
HSETNX user:u42 createdBy "registration-service"
```

`HSET` tạo hash nếu key chưa có, thêm field chưa có hoặc ghi đè giá trị của field đã có. Do đó, nó có nét tương tự **partial upsert theo field**. `HDEL` xóa riêng field; `HSETNX` chỉ thêm field khi field đó chưa tồn tại (và có thể tạo hash key nếu key chưa có). `HSET` không cung cấp điều kiện `version` toàn bộ hồ sơ theo cách một MongoDB `updateOne` có bộ lọc phiên bản làm được; nếu cần compare-and-set nhiều field, xem xét `WATCH`/`MULTI`/`EXEC` hoặc script thích hợp.

Với Lettuce trong Java, khi đã có `StatefulRedisConnection<String,String> connection`:

```java
RedisCommands<String, String> redis = connection.sync();

String setReply = redis.set("profile:u42", "{\"city\":\"Huế\"}");
Boolean isNewField = redis.hset("user:u42", "city", "Huế");
// set() ghi đè toàn giá trị; hset() chỉ đổi field 'city' trong hash.
// Với overload một field, Lettuce trả về liệu field vừa được tạo mới.
```

**Lưu ý phiên bản:** API trả về và kiểu dữ liệu của các overload Lettuce phụ thuộc loại kết nối và phiên bản thư viện; ví dụ tập trung vào sự khác nhau về ngữ nghĩa, không đại diện đầy đủ cho xử lý ngoại lệ, timeout hay transaction.

### 4.3. Một lệnh nguyên tử không có nghĩa nhiều lệnh hợp thành giao dịch

Giả sử vừa sửa `user:u42` vừa tăng `city:hue:userCount`. Nếu Java gửi hai lệnh độc lập, lệnh đầu có thể thành công và lệnh thứ hai timeout. Một chuỗi `GET` rồi `SET` cũng có race condition giữa các client. Với thao tác nhiều khóa, có thể dùng transaction/script khi phù hợp với ràng buộc của Redis; trong Redis Cluster còn cần kiểm tra hash slot của các khóa tham gia. Không nên mô tả một nhóm lệnh độc lập là một “upsert nguyên tử” chỉ vì mỗi lệnh đơn lẻ là nguyên tử.

## 5. Cassandra: `INSERT` và `UPDATE` thường đều là upsert

Cassandra có cách hiểu khác với MongoDB và mô hình SQL quan hệ. Trong CQL, `INSERT` thông thường **không đòi hỏi hàng chưa tồn tại**, và `UPDATE` thông thường **không đòi hỏi hàng đã tồn tại**. Hai lệnh đều ghi giá trị của các cột được chỉ định theo khóa chính; điều này thường được gọi là **upsert semantics**.

Ví dụ bảng theo khóa truy cập:

```sql
CREATE TABLE user_profile_by_id (
    tenant_id text,
    user_id text,
    display_name text,
    city text,
    version int,
    PRIMARY KEY ((tenant_id, user_id))
);
```

### 5.1. `INSERT` không mặc nhiên là create-only

```sql
INSERT INTO user_profile_by_id
    (tenant_id, user_id, display_name, city, version)
VALUES ('t1', 'u42', 'Lan', 'Hà Nội', 3);

-- Ghi lại cùng khóa chính, chỉ nêu display_name:
INSERT INTO user_profile_by_id
    (tenant_id, user_id, display_name)
VALUES ('t1', 'u42', 'Lan mới');
```

Lệnh `INSERT` thứ hai ghi lại cột `display_name` của cùng khóa. Những cột không được nêu như `city` **không tự biến mất như một tài liệu MongoDB bị replace**; giá trị cột sau ghi còn phụ thuộc thời điểm ghi, xóa và reconciliation của Cassandra.

Nếu cần **chỉ tạo khi chưa có**, phải nêu điều kiện:

```sql
INSERT INTO user_profile_by_id
    (tenant_id, user_id, display_name, city, version)
VALUES ('t1', 'u43', 'Minh', 'Huế', 1)
IF NOT EXISTS;
```

Đây là thao tác điều kiện sử dụng *lightweight transaction* (LWT); phản hồi có cột `[applied]`. Điều kiện giúp không ghi đè một hàng đã tồn tại, nhưng LWT có chi phí đồng thuận cao hơn ghi thường; cần cân nhắc độ trễ và mức tranh chấp.

### 5.2. `UPDATE` cũng có thể tạo hàng mới

```sql
UPDATE user_profile_by_id
SET city = 'Đà Nẵng'
WHERE tenant_id = 't1' AND user_id = 'u99';
```

Ngay cả khi `u99` chưa có hàng trước đó, `UPDATE` thông thường vẫn có thể tạo dữ liệu tại khóa được chỉ định. Vì thế **không dùng `UPDATE` không điều kiện để diễn đạt chắc chắn “chỉ sửa bản ghi cũ”**. Có thể thêm `IF EXISTS` khi yêu cầu là *update-existing*:

```sql
UPDATE user_profile_by_id
SET city = 'Huế'
WHERE tenant_id = 't1' AND user_id = 'u42'
IF EXISTS;
```

Nếu cần kiểm tra giá trị/phiên bản, dùng điều kiện CQL:

```sql
UPDATE user_profile_by_id
SET city = 'Huế', version = 4
WHERE tenant_id = 't1' AND user_id = 'u42'
IF version = 3;
```

Đây là CAS/LWT; hai client cùng cố cập nhật `version = 3` không thể đều được xác nhận `[applied] = true` cho cùng dữ liệu điều kiện. Nếu một write bị timeout, kết quả vẫn có thể **chưa xác định** ở phía Java, cần đối soát trước khi gửi lại thao tác có tác dụng phụ.

### 5.3. Không coi Cassandra có phép replace document giống MongoDB

Cassandra lưu cột theo partition/clustering key, có cơ chế timestamp, TTL và tombstone; “ghi lại toàn bộ object Java” bằng các `INSERT`/`UPDATE` không mặc nhiên mang nghĩa xóa mọi cột cũ không có trong DTO. Việc đặt một cột thành `null` trong CQL có thể tạo **tombstone**, không đơn thuần là bỏ qua cột. Xóa nhiều cột và ghi lại có thể tốn chi phí lưu trữ/compaction; phải thiết kế theo mẫu truy cập và đọc/ghi mục tiêu.

Một lỗi phổ biến là ánh xạ tên `repository.save(profile)` thành `UPDATE` rồi kỳ vọng nó sẽ báo “không tồn tại”. Với Cassandra, cần nói rõ có dùng điều kiện `IF EXISTS`/`IF NOT EXISTS` hoặc không. Đồng thời, tránh dùng LWT cho mọi thao tác thông thường nếu ứng dụng không cần ngữ nghĩa điều kiện.

### 5.4. Ví dụ Cassandra Java Driver 4.x

```java
PreparedStatement insertOnce = cqlSession.prepare("""
    INSERT INTO user_profile_by_id
      (tenant_id, user_id, display_name, version)
    VALUES (?, ?, ?, ?) IF NOT EXISTS
    """);

ResultSet result = cqlSession.execute(
    insertOnce.bind("t1", "u43", "Minh", 1));
Row row = result.one();
boolean created = row != null && row.getBoolean("[applied]");
```

Ví dụ dùng Java text block và các kiểu của `com.datastax.oss.driver.api.core.cql` (`PreparedStatement`, `ResultSet`, `Row`). `created == false` là kết quả điều kiện đã được xử lý; exception do timeout hoặc mất kết nối phải xử lý riêng. Không suy rằng lần thử đầu chắc chắn không có hiệu lực chỉ vì Java chưa nhận kết quả.

## 6. Neo4j: `CREATE`, `MATCH` + `SET`, `MERGE` và thay thuộc tính

Trong graph database, cần phân biệt **tạo node/relationship** với **cập nhật thuộc tính của đối tượng đã tìm thấy**. Neo4j diễn đạt những điều này bằng Cypher.

### 6.1. `CREATE`: tạo node mới

```cypher
CREATE (u:User {id: 'u42', displayName: 'Lan', city: 'Hà Nội'});
```

`CREATE` tạo một node mới theo mẫu được nêu. Nếu không có unique constraint, chạy lại lệnh có thể tạo **nhiều node cùng `id` nghiệp vụ**. Muốn ID là duy nhất, tạo ràng buộc tương ứng:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;
```

Khi constraint đã tồn tại, tạo node khác cùng `User.id` sẽ bị từ chối thay vì tự động biến thành cập nhật.

### 6.2. `MATCH` + `SET`: cập nhật đối tượng đã tìm thấy

```cypher
MATCH (u:User {id: 'u42'})
SET u.city = 'Huế'
RETURN u;
```

Nếu không có node khớp, không có node nào được sửa hoặc tạo. Đây là kiểu **update-existing** dựa trên mẫu `MATCH`. Có hai cách đặt thuộc tính rất dễ nhầm:

```cypher
MATCH (u:User {id: 'u42'})
SET u += {displayName: 'Lan', city: 'Huế'};

MATCH (u:User {id: 'u42'})
SET u = {id: 'u42', displayName: 'Lan', city: 'Huế'};
```

`SET u += map` **chỉ cập nhật/thêm các property được nêu**, giữ các property khác. `SET u = map` **thay toàn bộ tập property** của node, khiến property không có trong map cũ bị loại bỏ. Trong bản đồ property của Neo4j, gán một property thành `null` có thể xóa property đó. **Cả hai cách chỉ thay property, không có nghĩa xóa node, label hoặc relationship.**

### 6.3. `MERGE`: tìm mẫu hoặc tạo mẫu nếu chưa có

```cypher
MERGE (u:User {id: 'u45'})
ON CREATE SET u.createdAt = datetime()
SET u.displayName = 'Hà', u.city = 'Đà Nẵng'
RETURN u;
```

`MERGE` tìm node theo mẫu `{id: 'u45'}` và chỉ tạo khi không tìm thấy. `ON CREATE SET` chỉ chạy khi tạo mới; câu `SET` không điều kiện chạy cả trường hợp match hoặc create. Đây là một **upsert theo node pattern**. `MERGE` không mặc nhiên bảo đảm duy nhất về mặt nghiệp vụ dưới mọi truy cập đồng thời: cần constraint cho khóa định danh, thiết kế transaction/retry theo hợp đồng và kiểm tra lỗi vi phạm ràng buộc.

Không nên `MERGE` một **mẫu đồ thị dài** có nhiều node chưa được ràng buộc chỉ để “upsert một quan hệ”. Khi toàn bộ mẫu không khớp, `MERGE` có thể tạo các thành phần mới ngoài ý muốn. Thường tìm hoặc `MERGE` các node theo ID riêng, rồi xử lý relationship giữa những node đã được xác định:

```cypher
MATCH (a:User {id: $fromId}), (b:User {id: $toId})
MERGE (a)-[r:FOLLOWS]->(b)
ON CREATE SET r.since = datetime()
RETURN r;
```

Đối với quan hệ cần tính duy nhất khi truy cập đồng thời, cần xem xét thêm ràng buộc/chiến lược đảm bảo uniqueness phù hợp; một cú pháp `MERGE` riêng lẻ không phải cơ chế khử trùng toàn cục cho mọi trường hợp.

### 6.4. Ví dụ Neo4j Java Driver

```java
try (org.neo4j.driver.Session session = neo4jDriver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            MERGE (u:User {id: $id})
            ON CREATE SET u.createdAt = datetime()
            SET u.displayName = $name, u.city = $city
            """,
            java.util.Map.of(
                "id", "u45", "name", "Hà", "city", "Đà Nẵng")
        ).consume();
        return null;
    });
}
```

`executeWrite` dùng managed transaction và callback có thể được driver gọi lại khi retry lỗi tạm thời. Chỉ đặt thao tác Neo4j phù hợp với retry bên trong callback; không gọi thanh toán, gửi email hoặc phát sự kiện bên ngoài trong callback. `MERGE` cùng ID đã có có thể cập nhật lại `displayName`, `city`; việc tạo timestamp `createdAt` chỉ diễn ra khi có node mới.

## 7. So sánh cùng một yêu cầu trên bốn kho dữ liệu

Hãy xét nghiệp vụ “đăng ký người dùng `u42`”, “sửa thành phố” và “ghi lại toàn bộ hồ sơ”. Cách ánh xạ cần bám theo **ý định**, không dựa vào tên lệnh trông giống nhau:

| Ý định | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Chỉ tạo nếu chưa có | `insertOne` với unique `_id` | `SET ... NX` theo key, hoặc `HSETNX` theo field nếu phù hợp | `INSERT ... IF NOT EXISTS` (LWT) | `CREATE` với unique constraint trên ID, xử lý lỗi trùng |
| Thay giá trị toàn phần | `replaceOne` không upsert | `SET` thay giá trị tại key; `XX` nếu chỉ thay key đã có | Không có phép replace row tương đương mặc định; phải nêu rõ xử lý cột cũ | `MATCH ... SET n = map` thay tập property, giữ node/cạnh |
| Chỉ sửa trường | `updateOne` + `$set`/`$unset` | `HSET`/`HDEL` hoặc lệnh theo kiểu dữ liệu | `UPDATE` cột đã nêu; mặc định có thể tạo dữ liệu ở key mới | `MATCH ... SET n.field` hoặc `SET n += map` |
| Tạo nếu thiếu, sửa nếu có | `updateOne`/`replaceOne` với `upsert:true` | `SET` mặc định; `HSET` theo field | `INSERT`/`UPDATE` thường đã có semantics upsert | `MERGE` theo mẫu rồi `SET` |
| Điều kiện phiên bản | Filter phiên bản + update nguyên tử một tài liệu | `WATCH` hoặc script/transaction phù hợp | `UPDATE ... IF version = ?` (LWT) | Điều kiện trong transaction, dùng constraint/lock hoặc cách kiểm soát cạnh tranh phù hợp |

Đây là bảng so sánh **ngữ nghĩa cốt lõi**, không có nghĩa các thao tác đạt cùng độ bền, độ trễ hoặc khả năng chịu lỗi. Ví dụ: Redis `SET NX` với TTL có thể dùng để giữ marker tạm thời; Cassandra `IF NOT EXISTS` là LWT có chi phí cao hơn ghi thông thường; MongoDB `insertOne` cần unique index phù hợp; Neo4j `MERGE` cần kiểm soát ID và pattern để tránh tạo dữ liệu ngoài ý muốn.

## 8. Tính nhất quán, giao dịch và phân phối ảnh hưởng đến lựa chọn lệnh

### 8.1. Nguyên tử của một đơn vị khác với nguyên tử của cả nghiệp vụ

Ví dụ nghiệp vụ “tạo đơn hàng, trừ tồn kho, ghi lịch sử và xóa cache” có thể liên quan nhiều tài liệu, key hoặc cả nhiều database. Một `insertOne`, `SET`, `UPDATE ... IF` hay `MERGE` thành công **không chứng minh** toàn bộ chuỗi thao tác đã thành công.

```mermaid
flowchart TD
    A[Nhận request có operationId ổn định] --> B{Ý định ghi là gì?}
    B -->|Create-only| C[Kiểm tra uniqueness tại kho dữ liệu]
    B -->|Replace/patch| D[Chọn phạm vi trường và điều kiện version]
    B -->|Upsert| E[Xác định nhánh create và nhánh update]
    C --> F[Thực thi một thao tác theo ranh giới nguyên tử]
    D --> F
    E --> F
    F --> G{Có phản hồi xác định?}
    G -->|Thành công| H[Trả kết quả theo hợp đồng]
    G -->|Không áp dụng| I[Trả conflict/not found theo ý định]
    G -->|Timeout không rõ kết quả| J[Tra cứu operationId hoặc đối soát]
```

MongoDB có giao dịch nhiều tài liệu trong phạm vi triển khai được hỗ trợ; Neo4j có transaction cho graph; Redis có transaction/script với các bảo đảm và giới hạn tương ứng; Cassandra có mô hình ghi/điều kiện và batch riêng, **không nên xem `BATCH` là giao dịch quan hệ tổng quát**. Khi cập nhật xuyên các hệ quản trị, thường cần một nguồn chuẩn, outbox hoặc quy trình phối hợp có khả năng retry và sửa sai.

### 8.2. Khóa định danh và chỉ mục phải hỗ trợ điều kiện ghi

`createIfAbsent(email)` chỉ có ý nghĩa nếu email được **chuẩn hóa theo quy tắc nghiệp vụ** và ràng buộc duy nhất trong phạm vi cần thiết (ví dụ `tenantId + normalizedEmail`). Nếu hai request cùng kiểm tra rồi chèn mà không có cơ chế duy nhất/điều kiện tại kho dữ liệu, cả hai có thể thấy “chưa có” và cùng ghi.

Với document database, index trên điều kiện tìm ảnh hưởng hiệu năng ghi cập nhật và upsert; nếu sharding, cần xét shard key để tránh truy vấn/ghi phân tán không cần thiết. Với Cassandra, khóa chính/partition key quyết định đơn vị và đường đi của LWT; một khóa nóng có thể gây tranh chấp và độ trễ cao. Với Redis, một hot key nhận liên tục các lần ghi có điều kiện trở thành điểm nóng; với Neo4j, `MERGE` trên pattern không chọn lọc hoặc graph fan-out lớn có thể gây nhiều công việc và khóa.

### 8.3. Tần suất ghi, TTL và mô hình dữ liệu

Thao tác cập nhật một phần thường tiết kiệm truyền tải hơn thay toàn bộ document, nhưng cũng có chi phí duy trì index và xử lý tranh chấp. `replaceOne` với tài liệu lớn có thể làm tăng lượng dữ liệu ghi; `SET` một giá trị lớn có thể tăng băng thông và làm reset TTL; Cassandra xóa/ghi lại nhiều cột có thể tạo tombstone; `SET n = map` của Neo4j có thể vô tình bỏ các property do luồng khác quản lý.

Nên thiết kế phần dữ liệu nào **có cùng vòng đời và quyền sở hữu**, và chỉ cho API ghi thay thế những phần đó. Một DTO được dùng cho màn hình đọc không nhất thiết là biểu diễn an toàn để thực hiện ghi đè toàn bộ.

## 9. Retry, idempotency và cách đọc kết quả sau gián đoạn

Với hệ thống phân tán, Java có thể mất kết nối **sau khi server đã áp dụng lệnh**. Lần gọi lại cần căn cứ vào *ý định* và *khả năng kiểm tra kết quả*.

| Lệnh / trường hợp | Gửi lại sau timeout có vấn đề gì? | Thiết kế an toàn hơn |
| --- | --- | --- |
| MongoDB `insertOne` cùng `_id` | Lần đầu có thể đã thành công, lần sau gặp duplicate key | Dùng ID/operation ID ổn định; đọc lại và so khớp ý định đã thực hiện. |
| MongoDB `$set` cùng giá trị | Trạng thái một trường có thể giống nhau, nhưng phiên bản và sự kiện phụ có thể khác | Có điều kiện phiên bản hoặc operation ID khi nghiệp vụ yêu cầu. |
| MongoDB `$inc` | Tăng hai lần nếu lần đầu đã ghi | Khử trùng thao tác trong cùng ranh giới nghiệp vụ. |
| Redis `SET key value EX ...` | Ghi lại có thể đặt lại thời gian hết hạn, ghi đè dữ liệu mới | Chọn TTL và điều kiện `NX`/`XX`, kiểm tra version/token khi cần. |
| Redis `INCR`/`LPUSH` | Ghi lại tạo tác dụng phụ lặp | Lưu operation ID và bảo đảm không áp dụng lại theo thiết kế. |
| Cassandra `INSERT`/`UPDATE` không điều kiện | Ghi trùng giá trị có thể trông idempotent, nhưng timestamp, TTL và ghi cạnh tranh vẫn có tác động | Xác định idempotence thực của câu lệnh; dùng khóa và điều kiện LWT khi cần. |
| Cassandra LWT `IF NOT EXISTS` | Lần sau `[applied]=false` dù lần đầu đã tạo thành công | Đọc lại theo khóa và xác thực chủ sở hữu/operation ID. |
| Neo4j `CREATE` | Có thể tạo node/cạnh trùng nếu không có uniqueness | Constraint + `MERGE`/operation ID theo nhu cầu, retry đúng phạm vi transaction. |
| Neo4j `MERGE` | Có thể khớp lại nhưng các side effect kèm theo vẫn lặp | Không đặt side effect ngoài DB trong callback managed transaction. |

**Idempotency key** là mã ổn định cho một thao tác nghiệp vụ, không được phát sinh mới sau mỗi lần retry. Đối với thao tác quan trọng, có thể lưu `operationId`, hash payload và kết quả trong nguồn bền vững với ràng buộc duy nhất. Nếu một ID được gửi lại với payload khác, nên trả lỗi xung đột thay vì âm thầm áp dụng ý định khác.

Cần phân biệt **kết quả đã xác định là không áp dụng** (ví dụ điều kiện `version` không khớp) với **kết quả chưa xác định vì timeout**. `matchedCount = 0`, `[applied] = false` hoặc `SET NX` không đặt được là các kết quả có ý nghĩa **khi đã nhận được phản hồi hợp lệ**. Nếu không nhận phản hồi, không được tự suy ra các kết quả đó.

## 10. Đặt tên API Java để thể hiện hợp đồng

Một interface mơ hồ như sau che đi nhiều rủi ro:

```java
interface GenericStore<T> {
    void save(T item); // Tạo? Ghi đè? Patch? Upsert?
}
```

Có thể thiết kế giao diện theo **ý định nghiệp vụ**:

```java
enum CreateDecision { CREATED, ALREADY_EXISTS }
enum ChangeDecision { APPLIED, NOT_FOUND, VERSION_CONFLICT }

interface UserProfileWriter {
    CreateDecision createIfAbsent(UserProfile profile);

    ChangeDecision replaceIfVersion(
        String userId, long expectedVersion, UserProfile replacement);

    ChangeDecision updateCityIfVersion(
        String userId, long expectedVersion, String city);

    UserProfile upsertPreferences(
        String userId, PreferencesPatch patch);
}
```

Đây là **hợp đồng minh họa**, không phải giao diện chuẩn của mọi driver. Đối với `replaceIfVersion`, adapter phải bảo đảm không mất các trường thuộc quyền sở hữu luồng khác; với `upsertPreferences`, cần định nghĩa trường mặc định nếu tạo mới, cách merge patch và kết quả trả về. Những lỗi hạ tầng như timeout, không kết nối được hoặc kết quả ghi chưa rõ **không được đổi thành `ALREADY_EXISTS` hay `NOT_FOUND`** chỉ để giữ kiểu trả về đơn giản.

Trong REST API, có thể ánh xạ theo ý định:

| Nhu cầu | Ví dụ API | Phản hồi thường gặp |
| --- | --- | --- |
| Tạo mới | `POST /users` | `201 Created`; trả xung đột khi khóa duy nhất đã có theo chính sách. |
| Thay toàn bộ biểu diễn của resource | `PUT /users/u42` | Thành công khi thay; việc **tạo khi vắng mặt** phải quy định rõ trong API. |
| Cập nhật một phần | `PATCH /users/u42` | Chỉ cập nhật trường được phép; từ chối phiên bản cũ bằng `409` hoặc `412` tùy cơ chế precondition. |
| Upsert | Một thao tác hoặc endpoint được định nghĩa rõ | Không thể suy từ tên HTTP method; cần quy định nhánh tạo và nhánh sửa. |

HTTP method và lệnh database không ánh xạ 1–1. `PUT` có semantics idempotent đối với trạng thái resource theo HTTP, nhưng nếu server ngầm `INCR`, tạo event mới hoặc tự thay timestamp ở mỗi lần gửi, ứng dụng phải xem lại hợp đồng và side effect.

## 11. Bài tập thực hành: tiến độ học tập

Một nền tảng học tập Java lưu tiến độ người học. Mỗi bản ghi có khóa `(userId, lessonId)` và các trường `state`, `completedAt`, `attemptCount`, `version`. Các API cần hỗ trợ:

1. **Tạo lần đầu:** Khi người học mở bài lần đầu, tạo `IN_PROGRESS` nếu chưa có tiến độ; tuyệt đối không đặt lại `COMPLETED` về `IN_PROGRESS`.
2. **Cập nhật kết quả:** Chuyển `IN_PROGRESS` sang `COMPLETED` nếu `version` còn đúng, ghi `completedAt` và tăng version.
3. **Ghi nhận lượt thử:** Tăng `attemptCount` mỗi lần nộp bài thực sự, nhưng một request gửi lại sau timeout không được tính hai lần.
4. **Hiển thị:** Redis cache lưu tiến độ tóm tắt; khi cache miss phải lấy được dữ liệu từ nguồn chuẩn.
5. **Khám phá quan hệ:** Neo4j lưu node `User` và `Lesson`; nếu cần quan hệ `COMPLETED`, cập nhật graph theo sự kiện và ngăn trùng theo thiết kế.

Hãy trả lời: thao tác nào là create-only, update-only hay upsert? `replace` toàn bộ có phù hợp không? Ở mỗi kho MongoDB, Redis, Cassandra và Neo4j, nên dùng primitive nào? Điều gì phải xảy ra khi lệnh ghi đã thành công nhưng phản hồi bị mất?

**Gợi ý đối chiếu:** Đối với tiến độ chuẩn trên MongoDB, dùng `_id` ổn định (hoặc unique index trên cặp khóa), `insertOne`/create-if-absent cho lần đầu, và `updateOne` có điều kiện `state`, `version` để đánh dấu hoàn thành. Với Cassandra, `INSERT` thường upsert nên cần `IF NOT EXISTS` nếu cấm ghi đè; `UPDATE ... IF version = ...` cho CAS có chi phí LWT. Với Redis, `SET` phù hợp cache tóm tắt nhưng cần TTL/invalidation, còn `INCR` không retry mù. Với Neo4j, dùng unique constraint trên ID node và `MERGE` quan hệ theo mẫu đã ràng buộc, bảo đảm event ID/version phù hợp nếu đồng bộ bất đồng bộ. Lượt thử cần **operation ID riêng và lưu dấu đã xử lý** để phân biệt yêu cầu mới với request gửi lại; chỉ tăng đếm một lần theo nghiệp vụ.

## 12. Checklist trước khi triển khai thao tác ghi

Trước khi triển khai một method Java gọi NoSQL driver, xác nhận những câu hỏi sau:

1. **Ý định:** Create-only, replace-existing, patch-existing hay upsert? Nếu bản ghi vắng mặt thì điều gì xảy ra?
2. **Phạm vi:** Ghi cả object, một vài field, một Redis key, một hàng/partition hay một node/relationship? Trường không xuất hiện có bị xóa không?
3. **Điều kiện:** ID nào là duy nhất? Có cần kiểm tra `version`, trạng thái cũ, quyền và điều kiện tồn tại ngay tại datastore không?
4. **Phản hồi:** Phân biệt tạo mới, đã tồn tại, đã sửa, không thay đổi, thiếu bản ghi, conflict và lỗi hạ tầng như thế nào?
5. **Retry:** Có idempotency key không? Điều gì xảy ra khi mất phản hồi sau khi server ghi? Làm sao tra cứu và đối soát?
6. **Hệ thống:** Index, partition/shard key, transaction, TTL, consistency level và khả năng khôi phục sau failover có phù hợp với đường ghi không?

**Quy tắc thực hành:** chọn lệnh theo **bảo đảm nghiệp vụ cần giữ**, không chọn theo tên lệnh quen thuộc. `insert` trong Cassandra có thể là upsert; `SET` trong Redis thường ghi đè; `replaceOne` trong MongoDB có thể xóa trường không được gửi; `MERGE` trong Neo4j khớp hoặc tạo mẫu đồ thị. Viết rõ những khác biệt này trong hợp đồng Java giúp tránh mất dữ liệu, cập nhật trùng, lỗi ghi đè và xử lý sai khi hệ thống bị gián đoạn.
