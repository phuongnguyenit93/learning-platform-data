# Upsert, sinh định danh và xử lý trùng khóa

Khi ứng dụng Java ghi một hồ sơ MongoDB, ba câu hỏi cần được trả lời trước khi gọi driver: **tài liệu chưa tồn tại thì tạo hay báo lỗi?**, **ai xác định `_id`?**, và **nếu hai request cùng tạo một định danh thì xử lý xung đột ra sao?** Một lệnh `save` mơ hồ rất dễ khiến ứng dụng ghi đè hồ sơ cũ, sinh ID mới cho cùng một nghiệp vụ, hoặc hiểu sai lỗi trùng khóa thành “database bị hỏng”.

Bài học thuộc chương **MongoDB căn bản** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trọng tâm là upsert, định danh và unique index trên MongoDB, triển khai bằng **MongoDB Java Sync Driver**; đồng thời đặt thao tác trong bối cảnh truy cập NoSQL rộng hơn (Redis key–value, Cassandra wide-column, Neo4j graph), nhất quán phân tán, giao dịch, mở rộng và xử lý lỗi. Không giả định rằng lệnh `INSERT` hay `MERGE` của hệ khác có cùng ngữ nghĩa với `upsert` của MongoDB.

## 1. Phân biệt insert, update, replace và upsert

Giả sử collection `users` có một tài liệu:

```javascript
{
  _id: "u42",
  tenantId: "t1",
  displayName: "Lan",
  emailNormalized: "lan@example.test",
  preferences: { theme: "dark" },
  version: 4
}
```

Các thao tác có hợp đồng khác nhau:

| Thao tác MongoDB | Không có tài liệu khớp | Đã có tài liệu khớp | Điều cần lưu ý |
| --- | --- | --- | --- |
| `insertOne(document)` | Tạo tài liệu | Không tự cập nhật; có thể lỗi duplicate key | Phù hợp **create-only** |
| `updateOne(filter, {$set: ...})` | Không sửa gì, nếu không bật upsert | Chỉnh đúng các trường được chỉ định | Phù hợp **partial update** |
| `replaceOne(filter, replacement)` | Không sửa gì, nếu không bật upsert | Thay phần lớn cấu trúc tài liệu; trường cũ không được nêu có thể bị xóa | Phù hợp **full replace** |
| `updateOne(..., upsert=true)` | Tạo tài liệu từ điều kiện/toán tử phù hợp | Cập nhật một phần tài liệu khớp | **Update-style upsert** |
| `replaceOne(..., upsert=true)` | Tạo replacement nếu không khớp | Thay toàn bộ replacement cho tài liệu cũ | **Replace-style upsert** |
| `findOneAndUpdate(..., upsert=true)` | Tạo nếu không khớp | Cập nhật và có thể trả tài liệu ở thời điểm quy định | Dùng khi cần lấy tài liệu trong cùng thao tác |

**Upsert** là viết tắt của *update or insert*: tìm tài liệu theo bộ lọc, nếu có thì cập nhật/thay thế, nếu chưa có thì tạo. Nó **không phải** tên chung của mọi thao tác ghi, và **không** có nghĩa “tạo mới hoặc không làm gì”.

Ví dụ:

```javascript
// Cố tạo u42 lần nữa: báo lỗi trùng _id, không thay hồ sơ.
db.users.insertOne({ _id: "u42", displayName: "Lan khác" });

// Chỉ thay thành phố; không sửa nếu u42 không tồn tại.
db.users.updateOne(
  { _id: "u42" },
  { $set: { city: "Huế" } }
);

// Upsert theo _id: sửa thành phố hoặc tạo tài liệu khi u50 chưa có.
db.users.updateOne(
  { _id: "u50" },
  { $set: { city: "Huế" } },
  { upsert: true }
);
```

Khi thiết kế API, hãy nói rõ mong muốn là **create-only**, **update-existing**, **replace-existing** hay **upsert**. Đừng chọn `upsert: true` chỉ để tránh kiểm tra kết quả `matchedCount = 0`: thiếu tài liệu trong một nghiệp vụ cập nhật có thể là lỗi cần báo chứ không phải lý do tự tạo.

## 2. `_id` là khóa định danh duy nhất và bất biến

MongoDB yêu cầu mỗi document có trường `_id` và tạo **unique index trên `_id`** theo mặc định trong collection. Giá trị `_id` có thể thuộc nhiều kiểu BSON được hỗ trợ; `ObjectId` là một lựa chọn phổ biến nhưng **không phải kiểu bắt buộc**. Với cùng một collection, hai tài liệu không được dùng trùng một giá trị `_id` theo quy tắc so sánh BSON tương ứng.

Ví dụ ba cách đặt định danh:

```javascript
{ _id: ObjectId("6567f889a12bcd34ef567890"), type: "USER" }
{ _id: "user:u42", type: "USER" }
{ _id: "t1:course17:u42", type: "ENROLLMENT" }
```

Trong một collection, tránh trộn tùy tiện các kiểu `_id` nếu hệ thống có API hoặc bộ lọc dựa trên một kiểu ổn định: chuỗi `"6567..."` không bằng giá trị `ObjectId("6567...")` dù trông tương tự.

### 2.1. Không truyền `_id` khi insert thì ai tạo?

Với MongoDB Java Driver và đối tượng `Document`, khi `insertOne` nhận tài liệu chưa có `_id`, driver thường thêm một `ObjectId` vào document ở client trước khi gửi. Một số đường ghi hoặc loại codec/serializer có thể có cách sinh khác nhau; không xây logic phụ thuộc việc “server sẽ luôn sinh ID cho mọi trường hợp” mà không xem driver và mapping.

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.bson.types.ObjectId;

// users là MongoCollection<Document> từ MongoDB Java Sync Driver.
Document newUser = new Document("displayName", "Lan")
    .append("tenantId", "t1");

users.insertOne(newUser);

ObjectId assigned = newUser.getObjectId("_id");
String idForApi = assigned.toHexString();
```

Lưu ý:
- Một lần gọi tạo mới **không nên tự sinh ID khác khi retry**. Nếu timeout sau insert, server có thể đã lưu tài liệu với ID được tạo lần đầu.
- Nếu client/driver đã cấp `_id`, hãy giữ nó cùng ngữ cảnh `operationId` để đối soát.
- Một kiểu POJO custom hoặc codec custom có thể cần chiến lược ánh xạ `_id` riêng; đừng kỳ vọng mọi đối tượng Java được tự gắn field giống `Document`.

### 2.2. Chủ động sinh `ObjectId` trước khi ghi

```java
ObjectId id = new ObjectId(); // Sinh tại ứng dụng, chỉ một lần cho nghiệp vụ.
Document user = new Document("_id", id)
    .append("tenantId", "t1")
    .append("displayName", "Lan");

users.insertOne(user);

// Dùng cùng id khi tìm lại sau timeout.
Document saved = users.find(
    com.mongodb.client.model.Filters.eq("_id", id)
).first();
```

Sinh trước cho phép giữ một định danh ổn định khi cần retry và ghi log đối soát (không log thông tin nhạy cảm). `ObjectId` chứa thành phần thời gian và dữ liệu để tạo định danh với xác suất trùng thấp; **không** được xem nó là bằng chứng thứ tự ghi/commit toàn cục, bộ đếm tăng đều trên mọi node, hoặc bí mật dùng để xác thực quyền truy cập.

### 2.3. Chọn ObjectId, UUID hay khóa nghiệp vụ?

| Lựa chọn | Phù hợp khi | Nguy cơ phải xử lý |
| --- | --- | --- |
| `ObjectId` | ID kỹ thuật cho document, tiện dùng trong MongoDB | API/JSON cần chuyển kiểu thống nhất; ID không thay business uniqueness |
| UUID do ứng dụng sinh | Định danh xuyên hệ thống, cần tạo trước khi DB nhận ghi | Đảm bảo cách encode BSON/chuỗi ổn định, không tự phát sinh UUID mới khi retry |
| Khóa ghép có ý nghĩa nghiệp vụ | Một thực thể thật sự gắn 1–1 với khóa như `tenantId+userId+lessonId` | Chuẩn hóa, độ dài, khả năng thay đổi và tránh lộ thông tin trong ID |
| `_id` là email hoặc số điện thoại | Hiếm khi phù hợp nếu ID có thể thay đổi hoặc là dữ liệu cá nhân | Khi đổi email phải thay khóa bất biến; nguy cơ rò rỉ, trùng do chuẩn hóa |

**Khuyến nghị thiết kế:** dùng `_id` bất biến cho nhận diện tài liệu và unique index riêng cho một số định danh nghiệp vụ phải duy nhất, ví dụ `(tenantId, emailNormalized)`. Khi muốn có cùng kết quả cho cùng lệnh gửi lại, dùng **ID hoặc operation ID ổn định**, không chỉ dựa vào ObjectId được sinh ngẫu nhiên ở mỗi lần gọi.

## 3. `insertOne`: chỉ tạo mới và xử lý trường hợp đã có

Với nghiệp vụ đăng ký tài khoản, một lệnh create-only có thể là:

```javascript
db.users.insertOne({
  _id: "u50",
  tenantId: "t1",
  displayName: "Hà",
  emailNormalized: "ha@example.test",
  version: NumberLong(1)
});
```

Nếu document có `_id: "u50"` đã tồn tại, MongoDB không chuyển lệnh này thành cập nhật. Thông thường server trả lỗi duplicate key (mã `11000`), còn tài liệu cũ giữ nguyên.

**Không dùng** mẫu sau để kỳ vọng tránh được cạnh tranh:

```java
// Sai nếu dùng nó làm cơ chế duy nhất bảo đảm không trùng:
if (users.find(Filters.eq("_id", "u50")).first() == null) {
    users.insertOne(new Document("_id", "u50"));
}
```

Hai request có thể cùng đọc thấy chưa có rồi cùng insert. Unique index là nơi bảo đảm ràng buộc dưới cạnh tranh. Nếu ứng dụng cần “tạo nếu chưa có” với yêu cầu không sửa tài liệu cũ, có thể dùng **upsert chỉ áp dụng `$setOnInsert`** với filter/index phù hợp; tuy nhiên vẫn phải hiểu kết quả, race condition và khả năng bị duplicate key.

### 3.1. Khi trả duplicate key: xung đột hay retry thành công?

Hai tình huống trông giống nhau ở mức exception:

1. **Tài liệu khác đã chiếm khóa:** người thứ hai đăng ký email đã thuộc về một tài khoản khác; trả xung đột nghiệp vụ.
2. **Chính request trước đã được ghi:** Java timeout sau insert, client gửi lại cùng `_id`; lần sau nhận duplicate key mặc dù ý định ban đầu đã thực hiện.

Không thể chỉ nhìn mã `11000` rồi kết luận trường hợp nào. Cần so khớp định danh, dữ liệu và `operationId` theo một đường đọc có độ mới phù hợp. Với ID nghiệp vụ tự sinh và client giữ lại, một cách thiết kế là lưu operation ID cùng tài liệu ngay trong insert và dùng nó để đối chiếu sau timeout.

## 4. `updateOne(... upsert=true)`: tạo nếu thiếu, cập nhật nếu có

Giả sử một người học có tiến độ được định danh bởi khóa ổn định `_id = "t1:u42:lesson17"`. Ta muốn ghi ngày hoạt động mới, nhưng chỉ đặt `createdAt` khi tài liệu được tạo lần đầu.

```javascript
db.progress.updateOne(
  { _id: "t1:u42:lesson17" },
  {
    $set: { lastOpenedAt: ISODate("2026-11-29T10:00:00Z") },
    $setOnInsert: {
      tenantId: "t1",
      userId: "u42",
      lessonId: "lesson17",
      state: "IN_PROGRESS",
      version: NumberLong(1),
      createdAt: ISODate("2026-11-29T10:00:00Z")
    }
  },
  { upsert: true }
);
```

**Nếu tài liệu đã có:** chỉ `$set` chạy và thay `lastOpenedAt`; `$setOnInsert` không chạy, vì vậy không đặt lại `createdAt`, `state` hay `version`.

**Nếu chưa có:** MongoDB tạo một document với `_id` từ điều kiện bằng và nội dung các toán tử được hỗ trợ. `$setOnInsert` thêm dữ liệu chỉ dành cho nhánh insert. Khi dùng bộ lọc với điều kiện phức tạp, đừng dựa vào suy luận rằng mọi predicate sẽ trở thành một field trong tài liệu mới; hãy thiết kế ID/filter và trường được khởi tạo rõ ràng.

**Chú ý conflict trong update document:** không dùng đồng thời `$set` và `$setOnInsert` trên cùng một field trong cùng lệnh, chẳng hạn `$set: {state:"IN_PROGRESS"}` và `$setOnInsert: {state:"NEW"}`, vì các toán tử có thể xung đột đường dẫn cập nhật.

### 4.1. Java Sync Driver: phân biệt nhánh insert và update

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import java.util.Date;

MongoCollection<Document> progress =
    database.getCollection("progress");

String id = "t1:u42:lesson17";
Date now = new Date();

UpdateResult result = progress.updateOne(
    Filters.eq("_id", id),
    Updates.combine(
        Updates.set("lastOpenedAt", now),
        Updates.setOnInsert("tenantId", "t1"),
        Updates.setOnInsert("userId", "u42"),
        Updates.setOnInsert("lessonId", "lesson17"),
        Updates.setOnInsert("state", "IN_PROGRESS"),
        Updates.setOnInsert("version", 1L),
        Updates.setOnInsert("createdAt", now)
    ),
    new UpdateOptions().upsert(true)
);

if (result.getUpsertedId() != null) {
    // Nhánh INSERT được thực hiện trong lời gọi đã được xác nhận.
    String insertedId = result.getUpsertedId().asString().getValue();
} else if (result.getMatchedCount() == 1) {
    // Tài liệu đã tồn tại và được nhắm tới để cập nhật.
    // Modified count có thể bằng 0 khi giá trị đã giống giá trị cũ.
}
```

Ví dụ trên dùng `_id` kiểu String, nên có thể đọc `getUpsertedId().asString()`. Nếu dùng ObjectId, BSON ID trả về là kiểu khác; không ép `asString()` cho mọi collection.

### 4.2. Hiểu `UpdateResult` đúng cách

| Giá trị | Ý nghĩa |
| --- | --- |
| `getMatchedCount() == 1` | Có một tài liệu đã tồn tại khớp filter; không suy từ đây rằng giá trị đã thay |
| `getModifiedCount() == 0` | Có thể đã khớp nhưng update không đổi nội dung; cũng có thể không khớp khi không upsert |
| `getUpsertedId() != null` | Nhánh insert của upsert đã tạo tài liệu và trả ID |
| `getMatchedCount() == 0` với `upsert=false` | Không có tài liệu nào khớp trong kết quả đã được xác nhận |
| Exception/timeout khi đang ghi | Không có `UpdateResult` hợp lệ; **chưa chắc** server chưa áp dụng |

Không viết logic `modifiedCount == 0 -> throw NotFoundException`. Với `$set` cùng giá trị cũ, `matchedCount` có thể là 1 nhưng `modifiedCount` là 0. Nếu ứng dụng trả `201 Created` khi upsert tạo mới và `200 OK` khi cập nhật, phân nhánh theo **upserted ID** chứ không chỉ theo modified count.

### 4.3. `$setOnInsert` không tự đảm bảo tạo đúng một thực thể nghiệp vụ

Một upsert được thực hiện nguyên tử ở mức thao tác trên một document, nhưng **hai yêu cầu đồng thời không tìm thấy tài liệu** có thể cùng cố insert. Nếu không có **unique index** định nghĩa đúng khóa nghiệp vụ, hệ thống có thể tạo nhiều document với cùng email hoặc khóa logic nhưng `_id` khác nhau.

Với `_id` xác định từ trước, index `_id` ngăn trùng ID; một yêu cầu cạnh tranh có thể gặp duplicate key hoặc được xử lý theo các điều kiện upsert được MongoDB hỗ trợ. Không viết ứng dụng theo giả định “upsert dưới mọi race condition sẽ tự động thành update thành công”. Phải xử lý xung đột và đọc lại để biết trạng thái cuối.

## 5. `replaceOne(... upsert=true)` không giống `updateOne`

`replaceOne` thay tài liệu bằng một replacement (không phải document chứa `$set`). Nếu tài liệu đang có `preferences` nhưng replacement không nêu trường đó, **trường cũ bị mất**.

```javascript
// Document cũ:
// { _id: "u42", displayName: "Lan", city: "Hà Nội",
//   preferences: { theme: "dark" }, version: 4 }

db.users.replaceOne(
  { _id: "u42" },
  { _id: "u42", displayName: "Lan", city: "Huế", version: 5 },
  { upsert: true }
);

// Nếu u42 có sẵn, trường preferences bị loại khỏi replacement.
// Nếu u42 chưa có, tạo document mới theo replacement/filter được hỗ trợ.
```

Không đổi `_id` của document đã tồn tại: `_id` là bất biến. Khi replacement bỏ `_id`, MongoDB có quy tắc giữ `_id` khi thay một document đã có; nhưng để hợp đồng code rõ ràng nên giữ ID dự kiến và không cho phép client tùy ý quyết định thay khóa.

**Khi nào dùng replace-style upsert?** Khi một bên sở hữu toàn bộ biểu diễn cần lưu và có chủ đích đồng bộ một snapshot đầy đủ, ví dụ dữ liệu cấu hình được xây dựng hoàn chỉnh. Với HTTP PATCH hoặc DTO chỉ chứa một vài trường người dùng cho phép chỉnh, `updateOne + $set` phù hợp hơn. Nếu thay thế có điều kiện theo `version`, **đừng tự bật upsert** để xử lý version conflict vì một phiên bản không khớp có thể bị hiểu là “không tìm thấy” và dẫn tới cố insert.

## 6. `findOneAndUpdate`: cần tài liệu sau upsert ngay trong cùng thao tác

Khi API cần trả tài liệu vừa tạo/cập nhật, có thể dùng `findOneAndUpdate` với `ReturnDocument.AFTER`.

```javascript
db.progress.findOneAndUpdate(
  { _id: "t1:u55:lesson17" },
  {
    $set: { lastOpenedAt: ISODate("2026-11-29T10:00:00Z") },
    $setOnInsert: { state: "IN_PROGRESS", version: 1 }
  },
  { upsert: true, returnDocument: "after" }
);
```

Ví dụ tương ứng trong MongoDB Java Sync Driver:

```java
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;

Document current = progress.findOneAndUpdate(
    Filters.eq("_id", "t1:u55:lesson17"),
    Updates.combine(
        Updates.set("lastOpenedAt", new Date()),
        Updates.setOnInsert("state", "IN_PROGRESS"),
        Updates.setOnInsert("version", 1L)
    ),
    new FindOneAndUpdateOptions()
        .upsert(true)
        .returnDocument(ReturnDocument.AFTER)
);
```

`ReturnDocument.AFTER` yêu cầu trả phiên bản sau cập nhật của tài liệu được chọn. Nó **không** cho một `UpdateResult` với `getUpsertedId` để tự động phân biệt nhánh create/update; nếu API bắt buộc biết “vừa tạo hay đã có”, cần chọn primitive hoặc thiết kế metadata phù hợp.

Không lạm dụng `findOneAndUpdate` cho mọi lệnh vì trả về document có thêm chi phí truyền/đọc và chịu giới hạn hành vi của driver/deployment. Nếu chỉ cần biết có match hay không, `updateOne` có thể đủ.

## 7. Unique index: hàng rào ngăn trùng khóa nghiệp vụ

`_id` duy nhất chỉ giải quyết việc **không có hai document trùng _id**. Với ứng dụng đa tenant, yêu cầu “một email chỉ có một tài khoản đang hoạt động trong cùng tenant” là một ràng buộc khác.

### 7.1. Index ghép theo tenant và email chuẩn hóa

```javascript
db.users.createIndex(
  { tenantId: 1, emailNormalized: 1 },
  {
    name: "unique_email_per_tenant",
    unique: true
  }
);
```

Nếu hai tài liệu cùng `tenantId = "t1"` và `emailNormalized = "lan@example.test"`, unique index ngăn tạo/tồn tại đồng thời cặp giá trị giống nhau theo quy tắc so sánh của index. Một email có thể được dùng bởi tenant khác nếu ràng buộc không cấm.

**Chuẩn hóa không chỉ là thêm `toLowerCase()`.** Ứng dụng phải có một quy tắc nhất quán về khoảng trắng, Unicode/case folding, tên miền và chính sách email; không tự bỏ phần dấu chấm hoặc tag `+...` của mọi nhà cung cấp. Trường `emailNormalized` phải được tạo và kiểm tra đồng nhất khi create/update/import.

### 7.2. Trường thiếu và `null` trong unique index

Unique index **không đồng nghĩa** với việc mọi document bắt buộc có giá trị ở trường được index. Với single-field unique index, MongoDB xử lý trường không có hoặc `null` theo các entry tương ứng và thường chỉ cho tối đa một document mang entry `null` đó trong một collection không sharding. Với unique compound index, sự duy nhất áp dụng cho **tổ hợp** giá trị index, bao gồm cách biểu diễn các thành phần thiếu/null; quy tắc chi tiết khác với chỉ index một field.

Vì vậy nếu tài liệu có thể chưa cung cấp email, không nên áp một unique index toàn bộ mà không đánh giá cách xử lý email thiếu/null. Tùy mục đích, có thể dùng **partial index** để chỉ ràng buộc những document phù hợp, hoặc yêu cầu schema validation cho các record cần email.

### 7.3. Partial unique index cho tài khoản active

```javascript
db.users.createIndex(
  { tenantId: 1, emailNormalized: 1 },
  {
    name: "unique_active_email_per_tenant",
    unique: true,
    partialFilterExpression: { active: true }
  }
);
```

Đây là ví dụ khi doanh nghiệp cho phép email thuộc một tài khoản soft-deleted được dùng cho tài khoản active mới. Chỉ các document có `active: true` thuộc phạm vi ràng buộc. Tuy nhiên:

- Restore một user đã xóa mềm có thể thất bại vì email đã được tài khoản active khác sử dụng.
- Những document không có `active: true` có thể nằm ngoài ràng buộc; schema và đường ghi phải kiểm soát trạng thái mặc định.
- Không nên đồng thời tạo unique index toàn bộ trên cùng khóa nếu chính sách thật sự cho phép email của bản đã xóa được tái sử dụng.
- Query muốn tận dụng partial index phải có điều kiện phù hợp với filter của index để trả kết quả đúng.

### 7.4. Collation, chữ hoa/thường và uniqueness

MongoDB có thể dùng **collation** để thiết lập quy tắc so sánh chuỗi, kể cả case-insensitive ở những mức strength được hỗ trợ:

```javascript
db.users.createIndex(
  { tenantId: 1, email: 1 },
  {
    unique: true,
    collation: { locale: "en", strength: 2 }
  }
);
```

Index trên `email` có collation khác với index nhị phân mặc định. Các query cần dùng đúng collation khi muốn tận dụng cách so sánh đó; không tự kết luận mọi biến thể dấu/Unicode đều giống nhau nếu không hiểu quy tắc locale/strength.

Có thể chọn **lưu emailNormalized** và index theo so sánh đơn giản để quy tắc nghiệp vụ nằm trong tầng ứng dụng; hoặc chọn collation với bộ test đủ các trường hợp. Tránh trộn hai cơ chế tùy tiện vì dễ gây bất đồng giữa validation Java và database.

### 7.5. Index chỉ có hiệu lực sau khi tạo thành công

Nếu collection đã có các document trùng khóa, lệnh tạo unique index có thể thất bại. Trình tự migration phù hợp thường là: khảo sát dữ liệu hiện tại, xác định chính sách xử lý trùng, làm sạch dữ liệu theo thẩm quyền, sau đó triển khai unique index và xác nhận trạng thái index trước khi bật đường ghi mới.

Không nên khẳng định uniqueness chỉ vì code có `createIndex` chạy lúc startup nếu code đó có thể bị bỏ qua khi lỗi hoặc một migration chưa hoàn thành. Tổ chức giám sát/index migration cần được quản lý độc lập.

## 8. Race condition: hai request cùng upsert một khóa

Xét hai instance cùng nhận đăng ký có `tenantId = "t1"` và `emailNormalized = "lan@example.test"`. Cả hai đều chưa thấy tài khoản nào trước đó.

```mermaid
sequenceDiagram
    participant A as Java API A
    participant M as MongoDB
    participant B as Java API B
    A->>M: Upsert filter tenantId+emailNormalized
    B->>M: Upsert cùng bộ lọc
    Note over M: Hai yêu cầu có thể cùng bắt đầu khi chưa có tài liệu
    M-->>A: Insert thành công (một khả năng)
    M-->>B: Duplicate key hoặc đường xử lý upsert hợp lệ
    Note over A,B: Cần unique index và xử lý race theo kết quả thật
```

**Vì sao không thể chỉ dựa vào upsert?** Khi filter không có unique index thích hợp, hai yêu cầu đồng thời có thể cùng tạo hai document với `_id` khác nhau. Khi có unique index, ràng buộc duy nhất được bảo vệ, nhưng **lần gọi cạnh tranh không nhất thiết luôn tự chuyển thành update**: điều kiện filter, kiểu update, tình huống ghi nhiều/một document và quy tắc xử lý duplicate-key upsert ảnh hưởng kết quả.

Với một số điều kiện chặt (upsert một document, filter chỉ gồm các điều kiện equality phù hợp với unique index, update không thay các trường khóa đó), MongoDB có thể xử lý lại một số race theo đường update. **Đừng phụ thuộc vào tối ưu này như một hợp đồng trả thành công cho mọi trường hợp**. Xử lý duplicate key rõ ở tầng adapter và kiểm thử với dữ liệu thật.

### 8.1. Bộ lọc upsert nên dùng khóa ổn định

Ví dụ có khóa định danh nghiệp vụ đã chuẩn hóa:

```javascript
db.users.updateOne(
  { tenantId: "t1", emailNormalized: "lan@example.test" },
  {
    $set: { displayName: "Lan" },
    $setOnInsert: { createdAt: ISODate("2026-11-29T10:00:00Z") }
  },
  { upsert: true }
);
```

Nếu email là khóa đăng ký **không được tùy ý ghi đè hồ sơ đã có**, mã này lại **không đúng ý định** vì nhánh match vẫn sửa `displayName` của tài khoản hiện tại. Trong create-if-absent thuần túy, cân nhắc:

```javascript
db.users.updateOne(
  { tenantId: "t1", emailNormalized: "lan@example.test" },
  {
    $setOnInsert: {
      displayName: "Lan",
      createdAt: ISODate("2026-11-29T10:00:00Z"),
      active: true
    }
  },
  { upsert: true }
);
```

Lệnh chỉ khởi tạo khi chưa có và không thay hồ sơ đã có; tuy nhiên với đăng ký cần phân biệt tài khoản của request nào, **vẫn phải trả ALREADY_EXISTS** hay nhận diện retry cũ theo operation ID thay vì tự cho phép request thứ hai “thành công”.

**Trường hợp đã xóa mềm:** Nếu unique index chỉ áp dụng cho `active: true` nhưng bộ lọc upsert chỉ gồm `tenantId + emailNormalized`, lệnh vẫn có thể **match một tài khoản `active: false`** và không tạo tài khoản active mới. Để thiết kế đúng chính sách tái sử dụng email, cần xác định rõ tập tài khoản được phép match (chẳng hạn kết hợp điều kiện `active: true` khi phù hợp), ràng buộc unique và cách xử lý tài khoản inactive. Không tự bổ sung điều kiện trạng thái vào mọi upsert: việc filter không khớp có thể chuyển sang nhánh insert, nên bắt buộc kiểm thử cả race và restore.

### 8.2. Tránh lọc thêm trạng thái mutable khi upsert

Ví dụ không an toàn cho cập nhật theo version:

```javascript
// Một document _id=u42 đã tồn tại nhưng version hiện là 8:
db.users.updateOne(
  { _id: "u42", version: 7 },
  { $set: { city: "Huế" }, $inc: { version: 1 } },
  { upsert: true }
);
```

Khi `version=7` không khớp, MongoDB coi không có document **khớp filter**; do upsert bật, nó có thể cố chèn một document mới với `_id="u42"`, rồi nhận duplicate key từ index `_id`. Đây **không phải** cách đúng để xử lý optimistic concurrency. Phải dùng `upsert=false` và diễn giải `matchedCount=0` là điều kiện version không đạt hoặc document không tồn tại.

## 9. Java: phân loại duplicate key, không nuốt mọi exception

MongoDB Java Sync Driver thường cung cấp `MongoWriteException` cho lỗi từ thao tác ghi đơn, trong đó có duplicate key. Có thể phân loại bằng `ErrorCategory.DUPLICATE_KEY` (phần lớn trường hợp là code `11000`), nhưng cùng một loại lỗi có thể xuất hiện dưới các exception khác, ví dụ bulk write hoặc lỗi lệnh tạo index.

```java
import com.mongodb.ErrorCategory;
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

enum RegisterResult { CREATED, ALREADY_EXISTS }

RegisterResult createUser(
        MongoCollection<Document> users,
        String userId,
        String tenantId,
        String emailNormalized,
        String operationId) {

    Document user = new Document("_id", userId)
        .append("tenantId", tenantId)
        .append("emailNormalized", emailNormalized)
        .append("active", true)
        .append("operationId", operationId)
        .append("version", 1L);

    try {
        users.insertOne(user);
        return RegisterResult.CREATED;
    } catch (MongoWriteException e) {
        if (e.getError().getCategory() == ErrorCategory.DUPLICATE_KEY) {
            // Bắt được trường hợp trùng _id hoặc unique index khác.
            // Cần đọc lại để phân biệt retry cùng operation với tài khoản khác.
            return RegisterResult.ALREADY_EXISTS;
        }
        throw e; // Network, validation, permissions... không phải ALREADY_EXISTS.
    }
}
```

**Code này chỉ minh họa phân loại cơ bản**, chưa đủ để coi mọi duplicate key là cùng một kết quả nghiệp vụ. Nếu API cần idempotency tuyệt đối, nhánh duplicate phải **đọc lại document theo ID hoặc khóa nghiệp vụ**, so sánh `operationId` và payload hash theo một đường đọc có bảo đảm phù hợp; nếu là cùng ý định đã hoàn tất, trả lại kết quả cũ, nếu khác thì báo conflict. Nếu bắt ở nhiều lớp, giữ nguyên exception cause và không trả dữ liệu index/key nhạy cảm từ `getMessage()` ra API.

### 9.1. Các loại lỗi cần phân biệt

| Trường hợp | Tín hiệu thường gặp | Cách xử lý phù hợp |
| --- | --- | --- |
| Trùng `_id` | Duplicate key trên index `_id` | Đọc lại theo ID; so sánh operation/payload trước khi kết luận |
| Trùng email trong tenant | Duplicate key trên index `(tenantId,emailNormalized)` | Trả conflict nếu khác owner/request; không sửa người dùng hiện tại |
| Tạo unique index trên dữ liệu đã trùng | Lỗi từ lệnh DDL/index build | Sửa migration/dữ liệu; không retry vô hạn trong request |
| Có write conflict trong transaction | Lỗi transaction cần phân loại theo label/policy driver | Retry transaction theo hướng dẫn driver nếu hợp lệ |
| Timeout sau gửi ghi | Exception mạng/timeout; kết quả có thể chưa rõ | Đối soát theo operation ID, không giả là chưa ghi |
| Write concern chưa đáp ứng | Không đạt mức xác nhận mong muốn | Không đồng nhất với “ghi chắc chắn thất bại”; đánh giá kết quả chưa rõ |
| `matchedCount=0` (có response hợp lệ) | Không khớp filter/phiên bản | Trả NOT_FOUND/CONFLICT theo hợp đồng, không gán nhầm duplicate key |
| Validation/schema violation | Lệnh ghi bị từ chối theo schema | Sửa payload hoặc dữ liệu; không retry mù |

**Lưu ý về Bulk:** `insertMany` hoặc bulk write có thể trả `MongoBulkWriteException` với danh sách write error và write concern error; không chỉ bắt `MongoWriteException` rồi nghĩ mọi thao tác ghi đã được xử lý. Các trường hợp `createIndex`/DDL cũng dùng cơ chế exception khác. Cần phân loại dựa trên primitive thực dùng.

### 9.2. Có thể xác định index gây lỗi chỉ từ thông báo exception không?

Thông báo duplicate key thường chứa tên index, tên collection và giá trị khóa. Nhưng **không nên parse chuỗi thông báo lỗi** làm hợp đồng ổn định của nghiệp vụ: format có thể khác giữa version/deployment và có thể chứa dữ liệu cá nhân. Hãy dựa vào mã/category để nhận ra duplicate key, sau đó đọc bằng **khóa nghiệp vụ được thiết kế rõ** để biết thực thể nào đang chiếm khóa.

Nếu API có nhiều unique index, ví dụ `_id`, `emailNormalized` và `username`, lỗi `11000` **không tự cho biết** client đã gửi lại cùng request hay có xung đột một trong các danh tính khác. Mã Java phải kiểm tra đúng ràng buộc và không lặng lẽ hợp nhất các tài khoản.

## 10. Retry, `retryWrites` và idempotency sau timeout

Một lời gọi `insertOne` có thể được MongoDB áp dụng, nhưng response mất ở đường về. Trong tình huống này:

```text
T0 Java tạo ID u50 và operationId op-900
T1 Java gửi insertOne({ _id: u50, operationId: op-900 })
T2 MongoDB ghi thành công
T3 Mạng lỗi, Java không nhận được ACK
T4 Ứng dụng nhận timeout hoặc exception
T5 Client gửi lại cùng op-900
```

Nếu ở T5, Java **phát sinh ID mới u51**, hệ thống có thể tạo thêm tài khoản thứ hai dù người dùng chỉ bấm một lần. Nếu retry bằng cùng `_id=u50`, unique index giúp không tạo hai tài liệu trùng `_id`, nhưng retry có thể trả duplicate key. Ứng dụng cần đọc lại và xác minh đã hoàn tất đúng thao tác.

Một cách tổ chức:

```mermaid
flowchart TD
    A[Nhận request có operationId cố định] --> B[Chuẩn hóa identity và sinh ID ổn định]
    B --> C{Insert hoặc upsert theo hợp đồng}
    C -->|Đã xác nhận| D[Trả CREATED/UPDATED]
    C -->|Duplicate key| E[Đọc lại theo khóa nghiệp vụ]
    C -->|Timeout/unknown| F[Đối soát bằng operationId và nguồn đủ mới]
    E --> G{Cùng operationId và payload?}
    F --> G
    G -->|Đúng| H[Trả kết quả nghiệp vụ đã hoàn tất]
    G -->|Không| I[Trả conflict hoặc xử lý unknown theo chính sách]
```

### 10.1. Driver retryable writes khác retry HTTP của ứng dụng

MongoDB hỗ trợ **retryable writes** cho các thao tác được hỗ trợ khi đáp ứng điều kiện driver/topology. Tùy URI/configuration, driver có thể retry theo cơ chế nhận diện cùng thao tác và session thông qua thông tin tương ứng. **Không suy từ việc bật `retryWrites=true` rằng mọi lệnh ghi, mọi version MongoDB, mọi transaction, bulk operation hoặc mọi lần gửi lại HTTP đều idempotent**.

Khi client HTTP gửi lại một request mới, nó có thể đi vào một phiên/instance khác; driver không thể tự nhận ra đó là cùng **ý định nghiệp vụ** nếu ứng dụng không truyền một operation ID ổn định. Với lệnh có `$inc`, tăng `attemptCount` hoặc phát sự kiện, retry ở tầng nghiệp vụ có thể nhân đôi hiệu ứng dù retry của driver có bảo vệ riêng trong phạm vi được hỗ trợ.

### 10.2. Upsert và `$inc` cần đặc biệt thận trọng

```javascript
db.progress.updateOne(
  { _id: "t1:u42:lesson17" },
  { $inc: { attemptCount: 1 } },
  { upsert: true }
);
```

Mỗi lần lệnh này được **thực thi như một thao tác mới**, bộ đếm có thể tăng thêm. Không gắn nhãn nó “idempotent” chỉ vì có `upsert`. Để “mỗi lượt nộp bài chỉ tính một lần”, cần lưu `submissionId`/`operationId` duy nhất trong một ranh giới nguyên tử phù hợp, hoặc dùng một collection sự kiện có unique ID và quy trình xử lý tính điểm có thể deduplicate.

## 11. Upsert và kiểm soát đồng thời bằng version là hai bài toán khác nhau

Giả sử thao tác cập nhật thành phố phải đảm bảo user chưa bị người khác sửa từ lúc client đọc:

```javascript
db.users.updateOne(
  { _id: "u42", version: NumberLong(4) },
  { $set: { city: "Huế" }, $inc: { version: NumberLong(1) } }
  // KHÔNG bật upsert.
);
```

Nếu `matchedCount=1`, MongoDB đã nhận đúng phiên bản và áp dụng theo thao tác nguyên tử một document; nếu `matchedCount=0`, có thể tài liệu đã bị xóa hoặc version hiện không còn là 4. Đó là **optimistic concurrency control (CAS theo phiên bản)**, không phải yêu cầu “tạo mới nếu không tồn tại”.

Java:

```java
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;

enum ChangeResult { APPLIED, STALE_OR_MISSING }

ChangeResult updateCityIfVersion(
        MongoCollection<Document> users,
        String id,
        long expectedVersion,
        String city) {

    UpdateResult outcome = users.updateOne(
        Filters.and(
            Filters.eq("_id", id),
            Filters.eq("version", expectedVersion)
        ),
        Updates.combine(
            Updates.set("city", city),
            Updates.inc("version", 1L)
        )
    ); // upsert=false theo mặc định.

    return outcome.getMatchedCount() == 1
        ? ChangeResult.APPLIED
        : ChangeResult.STALE_OR_MISSING;
}
```

Phương thức này không bắt exception rồi biến thành `STALE_OR_MISSING`. Nếu client timeout sau khi MongoDB có thể đã tăng version, trạng thái chưa chắc được xác định; cần operation ID/đối soát. Để phân biệt `NOT_FOUND` với `VERSION_CONFLICT`, có thể cần một lượt đọc bổ sung có độ mới phù hợp, nhưng một lượt đọc bổ sung **không sửa được** kết quả điều kiện vừa xảy ra.

### 11.1. Khi nào upsert theo version có thể gây duplicate key?

Nếu filter gồm `_id=u42` **và** `version=4`, sau khi tài liệu chuyển sang version 5, filter không khớp. Upsert có thể cố tạo tài liệu mang `_id=u42` rồi bị unique index từ chối. Đó là một hậu quả của việc nhầm **absence** với **conflict**. Không xử lý bằng cách bắt duplicate rồi mặc định tiếp tục ghi đè phiên bản mới: làm vậy sẽ phá mục tiêu CAS.

## 12. Nhân bản, sharding, write concern và transaction

**Unique index + upsert** bảo vệ một số bất biến cục bộ, nhưng ứng dụng phân tán còn cần trả lời:

- **Write concern:** lệnh ghi đã được xác nhận theo mức nào? `majority` có bảo đảm tốt hơn trước một số failover so với mức yếu hơn, nhưng không đồng nghĩa “mọi replica đều có dữ liệu” hoặc “không bao giờ xảy ra bất kỳ lỗi lưu trữ”.
- **Read preference/read concern:** khi đối soát sau timeout, có đang đọc một secondary chậm không? Một bản đọc cũ không thể chứng minh insert trước thất bại.
- **Sharding:** unique index trên sharded collection phải tuân theo giới hạn shard key và hỗ trợ của phiên bản/loại index. Không được giả định mọi unique compound index được đảm bảo toàn cluster bất kể shard key.
- **Routing:** filter upsert cần đáp ứng quy định theo shard key và phiên bản triển khai, để không tạo scatter-gather hoặc không được phép thực thi. Đừng thiết kế một upsert chỉ theo email nếu collection sharded theo tenant mà không tính tới cách định tuyến/uniqueness.
- **Transaction:** nếu đăng ký tài khoản và tạo bản ghi quota/outbox nằm ở nhiều document mà phải cùng commit, có thể cần multi-document transaction được MongoDB hỗ trợ; `insertOne` một document đã nguyên tử nhưng không bảo vệ các document khác.
- **Conflict handling:** transaction callback có thể được driver retry theo loại lỗi thích hợp. Không đặt gửi email/thanh toán hoặc gọi Redis/Cassandra/Neo4j bên ngoài transaction trong callback.

Một cách cấu hình phạm vi ghi quan trọng của **MongoDB Java Driver**:

```java
import com.mongodb.WriteConcern;
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

MongoCollection<Document> confirmedUsers = database
    .getCollection("users")
    .withWriteConcern(WriteConcern.MAJORITY)
    .withReadConcern(ReadConcern.MAJORITY)
    .withReadPreference(ReadPreference.primary());
```

Đây chỉ là cách chọn chính sách cho một `MongoCollection`; nó không tự tạo unique index, không biến upsert thành transaction nhiều collection và không bảo đảm mọi đọc đã nhận toàn bộ cập nhật của mọi node. Với thao tác cần read-your-writes trên secondary, có thể dùng causally consistent session với các điều kiện được hỗ trợ; phải quan sát retry, deadline và việc replica bắt kịp.

### 12.1. Khác biệt giữa một ID kỹ thuật và tính duy nhất đa vùng

Nếu MongoDB được sharding, tài liệu có thể phân bố trên nhiều shard. Chỉ mục `_id` tồn tại theo quy tắc mỗi shard/collection, nhưng **không nên suy rằng `_id` khác shard key thì mọi phân phối đều tự tạo uniqueness toàn cục đúng như mong đợi**. Đối với nghiệp vụ yêu cầu không trùng across shards, cần đảm bảo shard key/unique index được thiết kế trong khả năng ràng buộc của deployment và tất cả đường ghi cùng quy tắc. Có thể chọn `tenantId` và khóa nghiệp vụ vào chiến lược shard/unique để dễ định tuyến, nhưng cần xem phân bố nóng và kích thước dữ liệu.

## 13. Thiết kế API Java rõ ràng cho đăng ký và khởi tạo trạng thái

Cùng là “ghi user”, nhưng yêu cầu tạo tài khoản và cập nhật lần đăng nhập không phải một:

| API nghiệp vụ | Ý định | MongoDB primitive gợi ý | Kết quả cần phân biệt |
| --- | --- | --- | --- |
| `registerUser` | Chỉ tạo tài khoản mới, email unique trong tenant | `insertOne` + unique index | CREATED / EMAIL_ALREADY_USED / UNKNOWN_OUTCOME |
| `ensureProgressExists` | Chỉ tạo bản tiến độ mặc định nếu chưa có | `updateOne` với `$setOnInsert` và `upsert=true` trên ID ổn định | CREATED / ALREADY_EXISTS |
| `changeCity` | Chỉ cập nhật user còn ở version mong đợi | `updateOne` bộ lọc `_id+version`, không upsert | APPLIED / STALE_OR_MISSING |
| `replaceExternalSnapshot` | Đồng bộ toàn bộ biểu diễn của một bản ghi do một nguồn sở hữu | `replaceOne` với `upsert=true` khi hợp đồng cho phép | CREATED / REPLACED / ERROR |
| `upsertLastSeen` | Đặt thời điểm truy cập gần nhất trên khóa ổn định | `updateOne` với `$set` và khởi tạo có điều kiện | CREATED / UPDATED, xét timestamp cạnh tranh |
| `recordSubmission` | Mỗi submission chỉ tính một lần | Unique `submissionId`/operation ID và ghi có điều kiện, không dùng `$inc` mù | ACCEPTED / DUPLICATE_SAME_REQUEST / CONFLICT |

Có thể định nghĩa port biểu đạt hợp đồng:

```java
enum CreateDecision {
    CREATED, ALREADY_EXISTS, REPLAYED_SAME_OPERATION
}
enum UpdateDecision {
    APPLIED, NOT_FOUND, VERSION_CONFLICT
}
record UserRegistration(
    String tenantId, String emailNormalized, String displayName
) {}

interface UserWriter {
    CreateDecision register(
        UserRegistration request, String operationId);

    UpdateDecision renameIfVersion(
        String userId, long expectedVersion, String displayName);

    String ensureProgress(
        String tenantId, String userId, String lessonId);
}
```

Đây là **interface minh họa**, không phải API MongoDB có sẵn. Lỗi kết nối, timeout và kết quả chưa rõ **không** được ép thành `ALREADY_EXISTS` hoặc `NOT_FOUND`: tầng adapter phải cung cấp loại lỗi hạ tầng/unknown outcome riêng cho service để điều phối retry/đối soát.

## 14. Bài tập thực hành: đăng ký tài khoản trong hệ thống nhiều tenant

Nền tảng học tập Java có collection `users` và `progress`. Mỗi user có `_id` là UUID hoặc ObjectId bất biến; mỗi tenant yêu cầu email không trùng đối với user `active=true`. Khi tạo user, API nhận `operationId` ổn định từ caller. Khi người dùng mở bài đầu tiên, service cần tạo progress mặc định nếu thiếu; khi người dùng nộp bài, `attemptCount` chỉ tăng một lần cho cùng `submissionId`.

Yêu cầu:

1. Thiết kế schema cho `users` và `progress`, bao gồm `_id`, `tenantId`, `emailNormalized`, `active`, `version` và `operationId`. Trường nào là định danh kỹ thuật, trường nào là khóa nghiệp vụ?
2. Viết câu lệnh MongoDB tạo partial unique index cho `(tenantId, emailNormalized)` chỉ khi `active=true`. Một user đã xóa mềm có được tái sử dụng email không? Restore xử lý ra sao?
3. Viết Java Sync Driver `insertOne` tạo user với ID sinh trước; phân loại duplicate key bằng `ErrorCategory.DUPLICATE_KEY`.
4. Mô phỏng hai request đăng ký cùng email trên hai Java instance. Unique index bảo vệ gì, còn ứng dụng phải xử lý trường hợp nào?
5. Viết `updateOne(... upsert=true)` tạo progress nếu thiếu nhưng không đặt lại `createdAt` hoặc `state` khi tài liệu đã có. Vì sao `$setOnInsert` phù hợp?
6. Khi `insertOne` timeout sau khi server có thể đã ghi, có được phát sinh một `ObjectId` khác rồi retry không? Cần lưu/truy vấn mốc nào để đối soát?
7. Khi `changeCity` dùng filter `_id+version` mà `matchedCount=0`, vì sao không bật `upsert=true` để “thử lại”?
8. Nếu tăng `attemptCount` bằng `$inc` rồi mất ACK, biện pháp nào ngăn hai lần tăng khi client gửi lại?
9. Nếu collection sharded theo tenant, cần xem xét gì về unique index và filter/upsert để ràng buộc còn đúng?
10. Cần kiểm thử những tình huống nào với `majority` write concern, read từ secondary và failover?

**Gợi ý lời giải:** chọn ID ổn định và unique index làm hàng rào cuối cùng cho khóa nghiệp vụ; dùng `insertOne` cho đăng ký create-only, trả conflict sau khi phân biệt duplicate của request cũ và user khác. Dùng `$setOnInsert` cho progress lần đầu theo `_id` deterministic; không ghi lại toàn bộ trạng thái bằng replacement từ DTO thiếu trường. Với optimistic update, dùng `_id+version` và `upsert=false`. Đếm submission bằng bản ghi có unique `submissionId`/event ID và xử lý lại idempotent trong ranh giới nghiệp vụ phù hợp, thay vì retry `$inc` mù. Kiểm tra tình huống race và kết quả chưa rõ, không chỉ test một luồng happy path.

## 15. Kiểm thử cần có trước khi đưa lên môi trường thật

| Kịch bản | Kết quả cần xác minh |
| --- | --- |
| Insert với `_id` mới | Tạo một document, ID trả về/ID đã gán giữ đúng kiểu BSON |
| Insert lặp cùng `_id` | Bị unique index từ chối; document cũ không bị sửa |
| Insert hai `_id` khác nhưng email/tenant giống | Unique compound index ngăn trùng khóa nghiệp vụ |
| Hai request upsert cùng một khóa chưa có | Không có hai document vi phạm unique; adapter xử lý cạnh tranh đúng |
| `updateOne` không upsert khi ID vắng | `matchedCount=0` và không tạo document |
| `updateOne` upsert khi ID vắng | Có `getUpsertedId`; `$setOnInsert` áp dụng |
| Upsert lại khi document đã có | `$setOnInsert` không đặt lại trường tạo lần đầu |
| `replaceOne` với DTO thiếu `preferences` | Kiểm tra hành vi loại trường; ngăn dùng sai API |
| `modifiedCount=0` dù match=1 | API không trả not-found sai |
| Version conflict | Bộ lọc không khớp; **không** tự insert tài liệu mới |
| Timeout sau insert hoặc update | Operation ID/ID ổn định cho phép đối soát, không tạo trùng |
| Multi unique indexes | Không mặc định mọi duplicate key là xung đột cùng một trường |
| Tạo unique index khi dữ liệu cũ trùng | Migration báo lỗi, không tuyên bố đã bảo vệ uniqueness |
| Soft delete rồi restore | Đảm bảo chính sách tái dùng email và xung đột với user active |
| Sharded deployment/failover | Kiểm tra shard-key constraints, write concern, causal freshness và hành vi retry |

Với test đồng thời, nên dùng barrier/latch để buộc hai request bắt đầu gần nhau và lặp với dữ liệu đủ lớn; không chỉ trông đợi thread scheduler tự tạo race. Với test failover/timeout, phải dùng deployment có topology tương ứng; mock exception không chứng minh server đã hay chưa ghi. Đối với API quan trọng, ghi `operationId` vào log an toàn và giữ đường tra cứu trạng thái giao dịch mà không để lộ email hoặc dữ liệu cá nhân.

## 16. Checklist và kết luận

Trước khi triển khai một thao tác MongoDB từ Java, hãy tự kiểm tra:

1. **Ý định ghi:** create-only, update-existing, replace hay upsert? Có được tạo khi filter không khớp không?
2. **Định danh:** `_id` là ObjectId, UUID hay khóa nghiệp vụ? Ai sinh, khi nào sinh, có giữ nguyên qua retry không?
3. **Khóa duy nhất:** chỉ `_id` hay còn email/username/submission ID? Có unique compound/partial index phù hợp không?
4. **Chuẩn hóa:** tenant và email có quy tắc so sánh/collation nhất quán không? Có xử lý missing/null và restore không?
5. **Upsert:** filter có ổn định không? `$set` và `$setOnInsert` có xung đột đường dẫn không? Có vô tình cập nhật user cũ khi định “chỉ tạo”?
6. **Kết quả:** có kiểm tra `matchedCount`, `modifiedCount`, `upsertedId` đúng ngữ nghĩa không?
7. **Đồng thời:** có unique index, version/CAS và test hai client cùng ghi không? Có hiểu vì sao upsert vẫn có thể báo duplicate key không?
8. **Retry:** idempotency key/operation ID có ổn định, và có cách phân biệt retry của chính mình với xung đột thật không?
9. **Hạ tầng:** sharding, write concern, read freshness và transaction có đáp ứng bất biến nghiệp vụ không?
10. **Vận hành:** migration index, giám sát mã `11000`, write conflict, timeout và unknown outcomes có đủ bằng chứng kiểm tra không?

**Ghi nhớ:** `upsert` quyết định hành vi khi **không tìm thấy document**, `_id` quyết định **định danh kỹ thuật**, còn **unique index** bảo vệ các ràng buộc duy nhất ở database. Một ứng dụng Java an toàn phải giữ cả ba khái niệm riêng biệt, đồng thời nhận diện duplicate key và kết quả ghi chưa xác định để không tạo dữ liệu trùng, ghi đè vô tình hoặc retry sai khi hệ thống phân tán gặp sự cố.
