# Ghi đè toàn đối tượng khi chỉ muốn thay đổi một trường

Một yêu cầu đổi tên hiển thị có thể vô tình xóa địa chỉ, thiết lập thông báo hoặc quyền truy cập nếu ứng dụng Java biến đối tượng nhận từ request thành toàn bộ trạng thái mới trong cơ sở dữ liệu. Lỗi này xuất hiện khi lập trình viên nhầm giữa **thay thế tài nguyên** và **cập nhật một phần**, hoặc đọc toàn bộ đối tượng, sửa trong bộ nhớ rồi ghi trả lại sau khi người khác đã cập nhật nó.

Trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, vấn đề cần được nhìn theo từng mô hình lưu trữ: MongoDB thao tác trên document, Redis có thể lưu chuỗi JSON hoặc hash, Cassandra cập nhật các cột được chỉ định và Neo4j cập nhật thuộc tính của node hoặc relationship. Cùng một phương thức Java mang tên `save` có thể tạo ra những lệnh rất khác nhau. Điều quyết định an toàn là câu lệnh thực sự gửi tới hệ lưu trữ và điều kiện bảo vệ nó.

## 1. Nhận diện lỗi qua một yêu cầu nhỏ

Giả sử hồ sơ đang lưu là:

```json
{
  "userId": "u-42",
  "displayName": "An",
  "email": "an@example.test",
  "preferences": {
    "language": "vi",
    "emailNotifications": true
  },
  "version": 8
}
```

Người dùng chỉ gửi yêu cầu:

```json
{
  "displayName": "An Nguyễn"
}
```

Nếu tầng persistence diễn giải payload này thành toàn bộ hồ sơ mới, các trường không có trong request có thể bị xóa. Nếu ứng dụng chuyển request thành entity với `email = null` và `preferences = null`, một mapper khác có thể ghi những giá trị null này trở lại cơ sở dữ liệu. Cả hai đều vi phạm ý định ban đầu: chỉ thay đổi `displayName`.

Hợp đồng đúng phải mô tả rõ ba trường hợp độc lập:

| Trạng thái đầu vào | Ý nghĩa cần được quyết định |
|---|---|
| Trường không xuất hiện | Giữ nguyên giá trị đang lưu |
| Trường xuất hiện với giá trị mới | Gán giá trị mới sau khi kiểm tra hợp lệ |
| Trường xuất hiện với `null` | Xóa trường, lưu null hoặc từ chối theo hợp đồng API |

Không thể suy ra ba ý nghĩa này chỉ từ một thuộc tính Java nullable. Với nhiều cách ánh xạ JSON, cả trường bị bỏ qua và trường có giá trị `null` đều trở thành `null` trong DTO.

## 2. Hai cơ chế làm mất dữ liệu

### 2.1. Thay thế bằng dữ liệu không đầy đủ

Ứng dụng không đọc trạng thái hiện tại, nhận một phần dữ liệu rồi dùng lệnh thay thế toàn bộ document, chuỗi JSON hoặc tập thuộc tính. Các trường bị thiếu biến mất ngay cả khi chỉ có một người ghi.

Một DTO dành cho màn hình chỉnh tên không phải là một bản chụp đầy đủ của hồ sơ. Tương tự, kết quả truy vấn chỉ lấy `displayName` cũng không đủ để làm nguồn cho thao tác thay thế toàn bộ đối tượng.

### 2.2. Ghi lại bản chụp đã cũ

Ứng dụng đọc đủ hồ sơ nhưng giữ bản chụp đó quá lâu:

```mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Kho dữ liệu
    participant B as Request B
    A->>DB: Đọc hồ sơ phiên bản 8
    B->>DB: Đọc hồ sơ phiên bản 8
    A->>DB: Ghi toàn hồ sơ: đổi displayName
    B->>DB: Ghi toàn hồ sơ: đổi language từ bản chụp cũ
    Note over DB: Tên mới của A bị giá trị cũ trong B ghi đè
```

Đây là một dạng lost update. Mỗi lệnh ghi có thể nguyên tử, được xác nhận thành công và vẫn tạo ra lỗi nghiệp vụ. Nguyên tử của một lệnh không có nghĩa chuỗi **đọc → sửa trong Java → ghi** tự động được bảo vệ trước người ghi khác.

Cập nhật đúng trường giúp hai yêu cầu sửa hai trường độc lập không ghi đè nhau. Tuy nhiên, hai yêu cầu cùng sửa `displayName` vẫn có thể cần quy tắc giải quyết xung đột. Cập nhật một phần và kiểm soát đồng thời giải quyết hai câu hỏi khác nhau.

## 3. MongoDB: phân biệt replacement với update operator

### 3.1. `replaceOne` cần một document thay thế hoàn chỉnh

Ví dụ sau nguy hiểm nếu `replacement` được dựng từ request chỉ có tên:

```java
Document replacement = new Document("displayName", request.displayName());

users.replaceOne(
    Filters.eq("_id", userId),
    replacement
);
```

Khi tìm được document, `replaceOne` thay nội dung document bằng document thay thế theo quy tắc của MongoDB. Trường `_id` hiện hữu được bảo toàn khi replacement không nêu nó; các trường nghiệp vụ khác không được tự động giữ lại. Không nên hiểu replacement là phép trộn các trường của hai document.

Tên phương thức ở framework có thể che khuất khác biệt này. Trước khi dùng `save`, cần biết nó phát sinh replacement, update operator hay thao tác khác, và cơ chế version của framework có thực sự được áp dụng hay không.

### 3.2. Cập nhật đúng đường dẫn

Với MongoDB Java Sync Driver, thao tác đổi tên có thể viết:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.set;

UpdateResult result = users.updateOne(
    eq("_id", userId),
    set("displayName", newDisplayName)
);

if (result.getMatchedCount() == 0) {
    throw new IllegalStateException("Không tìm thấy hồ sơ");
}
```

Ví dụ giả định `users` là `MongoCollection<Document>`, dữ liệu đầu vào đã được xác thực và thao tác dùng write concern có xác nhận. Không bật upsert nếu yêu cầu nghiệp vụ chỉ cho phép sửa hồ sơ đang tồn tại.

`getMatchedCount()` trả lời bộ lọc có khớp document hay không. `getModifiedCount()` có thể bằng 0 khi giá trị mới giống giá trị cũ, vì vậy không được mặc định diễn giải số document thay đổi bằng 0 là hồ sơ không tồn tại.

### 3.3. Thay cả đối tượng con vẫn có thể xóa trường anh em

Hai lệnh sau không tương đương:

```javascript
// Thay toàn bộ preferences: emailNotifications có thể bị mất.
db.users.updateOne(
  { _id: "u-42" },
  { $set: { preferences: { language: "en" } } }
)

// Chỉ sửa một thuộc tính bên trong preferences.
db.users.updateOne(
  { _id: "u-42" },
  { $set: { "preferences.language": "en" } }
)
```

Trong Java, trường hợp thứ hai tương ứng với `set("preferences.language", "en")`. Schema phải cho phép đường dẫn đó: không thể luôn cập nhật xuyên qua một trường cha đang là scalar hoặc null như thể nó là document con.

Với mảng, thay cả mảng để sửa một phần tử cũng có cùng rủi ro. Hãy định danh phần tử ổn định và chọn toán tử cập nhật phù hợp; điều kiện lọc phần tử phải khớp đúng phạm vi mong muốn. Chỉ dùng chỉ số mảng khi thứ tự và thao tác đồng thời được kiểm soát.

### 3.4. Thêm version khi cần phát hiện bản đọc cũ

Nếu quyết định đổi tên dựa trên trạng thái phiên bản 8, hãy đưa version vào bộ lọc và tăng version trong cùng lệnh:

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

UpdateResult result = users.updateOne(
    and(eq("_id", userId), eq("version", expectedVersion)),
    combine(
        set("displayName", newDisplayName),
        inc("version", 1L)
    )
);

if (result.getMatchedCount() == 0) {
    throw new IllegalStateException(
        "Hồ sơ không tồn tại hoặc đã được cập nhật; cần đọc lại"
    );
}
```

Điều kiện và thay đổi trên một document được thực thi nguyên tử. Khi hai request cùng mang `expectedVersion = 8`, chỉ một request có thể khớp phiên bản đó và tăng nó lên 9. Request còn lại cần xử lý xung đột, không tự động đổi expectedVersion rồi áp lại dữ liệu cũ.

Cơ chế này chỉ có hiệu lực đầy đủ khi mọi đường ghi liên quan tuân thủ quy ước version. Một tác vụ nền sửa cùng dữ liệu mà không cập nhật version có thể làm mất khả năng phát hiện thay đổi đó.

## 4. Redis: chuỗi JSON và hash có đơn vị ghi khác nhau

### 4.1. `GET` rồi `SET` JSON ghi lại toàn bộ giá trị

Khi lưu hồ sơ thành chuỗi JSON tại key `user:u-42`, một lần `SET` thay toàn bộ giá trị của key. Luồng sau có nguy cơ ghi đè cập nhật của request khác:

```text
GET user:u-42
→ deserialize thành User trong Java
→ thay displayName
→ serialize toàn bộ User
SET user:u-42 <json mới>
```

Ngay cả khi mọi trường đều được serialize, JSON mới vẫn có thể chứa các giá trị đã cũ. Ngoài nội dung, cần xem xét TTL: `SET` thông thường thay giá trị và xóa thời hạn hết hạn hiện tại nếu không chỉ định cách giữ hoặc đặt lại TTL phù hợp. Một thay đổi tên không nên vô tình biến dữ liệu tạm thành dữ liệu tồn tại vô thời hạn.

Nếu cần tiếp tục lưu nguyên JSON, có thể dùng optimistic locking với `WATCH`, đọc giá trị, tính trạng thái mới, rồi ghi trong `MULTI`/`EXEC`. Khi key bị thay đổi sau `WATCH`, transaction không được thực thi và ứng dụng phải đọc lại. Cần đặt giới hạn số lần thử lại và giữ toàn bộ chuỗi thao tác trên đúng connection theo API của client đang dùng.

Chỉ đặt `GET` và `SET` trong một luồng Java, hoặc chỉ bọc lệnh `SET` trong transaction, không bảo vệ khoảng thời gian đã đọc dữ liệu trước đó.

### 4.2. Hash hỗ trợ cập nhật từng field

Nếu cấu trúc và truy vấn phù hợp, có thể lưu các thuộc tính độc lập thành hash:

```redis
HSET user:u-42 displayName "An" email "an@example.test" language "vi"
HSET user:u-42 displayName "An Nguyễn"
```

Lệnh thứ hai giữ nguyên `email` và `language`. Dùng `HDEL` khi nghiệp vụ yêu cầu xóa field, thay vì vô tình đưa toàn bộ hash qua một vòng xóa rồi tạo lại.

Cần chú ý:

- `HSET` cập nhật field nhưng cũng có thể tạo key chưa tồn tại. Nếu chỉ được sửa hồ sơ hiện hữu, phải bảo vệ điều kiện tồn tại cùng với lệnh ghi bằng cơ chế nguyên tử phù hợp.
- Hash là một ánh xạ field/value; dấu chấm trong tên field không tự tạo cây đối tượng lồng nhau. Nếu `preferences` vẫn là một chuỗi JSON trong một hash field, thay field đó vẫn thay toàn bộ JSON con.
- Lưu nhiều field trong hash không tự tạo kiểm soát version. Hai lệnh cùng sửa một field vẫn cần quy tắc xung đột nếu nghiệp vụ yêu cầu.
- Khi gộp điều kiện version và ghi bằng Lua hoặc transaction, cần kiểm tra đầu vào và kiểu dữ liệu. Tính nguyên tử khi thực thi không có nghĩa Redis tự rollback mọi thay đổi đã thực hiện trước một lỗi lúc chạy.

Với các bất biến liên quan nhiều thuộc tính, ví dụ `status` và `approvedBy` phải thay đổi cùng nhau, hãy thiết kế một thao tác nguyên tử có đầy đủ điều kiện thay vì tách ra thành các lệnh rời rạc.

## 5. Cassandra: không đồng nhất upsert từng cột với thay thế cả hàng

Cassandra cần được giải thích khác MongoDB. Một câu `INSERT` chỉ nêu một số cột không có nghĩa các cột không được nêu sẽ tự động bị xóa. `INSERT` và `UPDATE` thông thường có ngữ nghĩa upsert đối với dữ liệu được chỉ định.

Rủi ro thường đến từ tầng Java: mapper tạo câu lệnh chứa tất cả các cột rồi bind null cho những giá trị không có trong request, hoặc ứng dụng tính lại một collection từ bản đọc cũ và gán cả collection đó.

### 5.1. Chỉ chỉ định cột cần đổi

Với bảng minh họa:

```sql
CREATE TABLE user_profile (
    user_id text PRIMARY KEY,
    display_name text,
    email text,
    language text,
    version bigint
);
```

Cập nhật tên:

```sql
UPDATE user_profile
SET display_name = ?
WHERE user_id = ?;
```

Câu lệnh không yêu cầu đọc rồi ghi lại `email` và `language`. Tuy nhiên, do ngữ nghĩa upsert, nó có thể tạo dữ liệu cho khóa chưa tồn tại. Nếu nghiệp vụ yêu cầu hàng phải tồn tại, cần cân nhắc điều kiện như `IF EXISTS` và chi phí của lightweight transaction.

Trong native protocol/driver hỗ trợ UNSET, giá trị unset có thể biểu thị không gán một cột trong câu lệnh phù hợp. Nó khác null: ghi null cho cột thường có ý nghĩa xóa giá trị và sinh tombstone. Không biến mọi thuộc tính Java null thành tham số null nếu request chỉ muốn giữ nguyên các cột đó.

### 5.2. Điều kiện version phải nằm trong thao tác có điều kiện

Một mẫu cập nhật có phát hiện xung đột:

```sql
UPDATE user_profile
SET display_name = ?, version = ?
WHERE user_id = ?
IF version = ?;
```

Ứng dụng truyền version mới và version đã đọc, sau đó kiểm tra kết quả `[applied]`. Chỉ thêm cột `version` vào câu `SET` mà không có điều kiện so sánh không ngăn được hai người ghi cùng dựa trên dữ liệu cũ.

Đây là lightweight transaction, có chi phí và yêu cầu cấu hình consistency phù hợp. Không áp dụng nó máy móc cho mọi cập nhật khi các cột độc lập không cần phát hiện xung đột. Ngược lại, tăng consistency level của một read/write thông thường không tự biến chuỗi đọc-sửa-ghi thành compare-and-set.

### 5.3. Collection cũng có phạm vi cập nhật

Gán một map, set hoặc list mới thường thể hiện ý định thay nội dung collection được gán. Nếu chỉ muốn thay một mục trong map, cân nhắc thao tác cập nhật mục theo khóa hoặc phép cập nhật collection phù hợp với kiểu dữ liệu.

Không lấy một collection lớn về Java, sửa một phần tử rồi gán lại toàn bộ chỉ vì mapper hỗ trợ thuận tiện. Với cập nhật thường xuyên và đồng thời, mô hình hóa phần tử thành các hàng riêng có thể làm đơn vị ghi rõ hơn và tránh collection lớn.

## 6. Neo4j: thay tập thuộc tính khác với cập nhật thuộc tính

Trong Cypher, hai dạng sau có ý nghĩa khác nhau:

```cypher
// Thay tập thuộc tính của node bằng map được truyền vào.
MATCH (u:User {userId: $userId})
SET u = $properties
RETURN u;
```

```cypher
// Chỉ gán thuộc tính tên.
MATCH (u:User {userId: $userId})
SET u.displayName = $displayName
RETURN u;
```

Nếu `$properties` chỉ chứa `displayName`, dạng đầu có thể xóa cả `email`, `userId` và các thuộc tính khác của node. Nó không xóa label hoặc relationship của node; phạm vi thay thế ở đây là tập thuộc tính.

Cypher cũng hỗ trợ cập nhật bằng map:

```cypher
MATCH (u:User {userId: $userId})
SET u += $patch
RETURN u;
```

Dạng `+=` giữ các thuộc tính không có trong map, thêm hoặc ghi đè các thuộc tính được nêu. Giá trị null trong map có thể xóa thuộc tính tương ứng. Vì vậy, vẫn cần phân biệt trường vắng mặt và null, đồng thời giới hạn danh sách thuộc tính được phép cập nhật.

Không truyền trực tiếp mọi key của JSON request vào `$patch`. Người gọi không nên có khả năng đổi `userId`, `role` hoặc thuộc tính nội bộ chỉ vì các trường đó tình cờ xuất hiện trong payload.

Transaction giúp nhóm các thay đổi graph thành một đơn vị commit, nhưng cần xem cả cách transaction đọc, khóa và ghi để bảo vệ quyết định dựa trên trạng thái cũ. Không suy ra rằng một điều kiện version bất kỳ luôn đủ chống lost update dưới mọi cách tổ chức Cypher và transaction. Nếu cần kiểm soát đồng thời theo phiên bản, phải thiết kế cơ chế khóa/kiểm tra phù hợp với Neo4j và xác minh bằng các trường hợp ghi cạnh tranh.

## 7. Thiết kế tầng Java để không đánh mất ý định cập nhật

### 7.1. Dùng lệnh nghiệp vụ có phạm vi rõ ràng

Một phương thức như sau bộc lộ quá ít thông tin:

```java
void save(User user);
```

Khi luồng nghiệp vụ chỉ đổi tên, một hợp đồng rõ hơn là:

```java
record ChangeDisplayName(
    String userId,
    String newDisplayName,
    long expectedVersion
) {}

interface UserProfileRepository {
    ChangeResult changeDisplayName(ChangeDisplayName command);
}

enum ChangeResult {
    UPDATED,
    NOT_FOUND_OR_CONFLICT
}
```

Đây là hợp đồng minh họa, không bắt buộc mọi repository đều có cùng kiểu kết quả. Điểm chính là tầng lưu trữ biết rõ trường nào được đổi và điều kiện nào phải được kiểm tra. Không cần nhận toàn bộ entity chỉ để lấy một giá trị.

Không trả `NOT_FOUND` khi bằng chứng thực tế chỉ là bộ lọc kết hợp ID và version không khớp. Có thể thực hiện truy vấn bổ sung nếu cần phân biệt, nhưng kết quả đọc bổ sung vẫn chịu ảnh hưởng của thay đổi đồng thời.

### 7.2. Mô hình hóa rõ sự hiện diện của trường

Với API patch nhiều trường, cần một biểu diễn phân biệt được:

```text
ABSENT          → không ghi trường
PRESENT(value)  → kiểm tra rồi ghi value
PRESENT(null)   → xử lý theo quy tắc xóa/null của trường đó
```

Có thể dùng kiểu bao bọc riêng, cây JSON hoặc thư viện hỗ trợ theo cấu trúc dự án. Chỉ dùng `Optional<T>` chưa tự động giải quyết bài toán nếu bộ deserialize làm mất khác biệt giữa trường vắng mặt và null.

Từ biểu diễn này, dựng lệnh cập nhật theo danh sách cho phép. Tránh các tiện ích sao chép mọi thuộc tính từ request sang entity rồi lưu cả entity. Với đường dẫn động trong document hoặc tên thuộc tính graph, kiểm tra cả tên trường lẫn quyền cập nhật trường.

### 7.3. Chọn đơn vị version phù hợp

Một version chung cho toàn hồ sơ dễ hiểu nhưng có thể tạo xung đột giữa hai cập nhật độc lập, ví dụ đổi ảnh đại diện và đổi ngôn ngữ. Có thể chấp nhận xung đột đó để đơn giản hóa hợp đồng, hoặc phân tách aggregate/đơn vị version nếu nghiệp vụ thật sự độc lập.

Không tách version chỉ để giảm xung đột khi có bất biến xuyên nhiều trường. Nếu các trường phải nhất quán cùng nhau, chúng cần cùng một điều kiện cập nhật và đơn vị nguyên tử thích hợp.

## 8. Lỗi, retry và phản hồi phải giữ đúng ngữ nghĩa

Khi timeout sau một lệnh ghi, ứng dụng có thể chưa biết cơ sở dữ liệu đã áp dụng lệnh hay chưa. Cách xử lý phụ thuộc vào phép cập nhật:

| Phép cập nhật | Điều cần cân nhắc khi thử lại |
|---|---|
| Gán một trường thành giá trị xác định | Thường lặp lại được về giá trị, nhưng vẫn phải xét version và thay đổi xen kẽ |
| Tăng bộ đếm hoặc cộng thêm phần tử | Thử lại mù có thể áp dụng nhiều lần |
| Ghi có expectedVersion | Lần thử lại có thể không khớp vì lần trước đã thành công |
| Thay thế từ bản chụp cũ | Thử lại có thể ghi đè những thay đổi mới hơn nữa |

Không bắt mọi ngoại lệ rồi gọi lại `save` với cùng entity cũ. Dùng cơ chế retry của driver khi nó phù hợp với loại thao tác; bổ sung mã yêu cầu hoặc cơ chế chống thực thi trùng khi hợp đồng nghiệp vụ cần xác định một thao tác đã được xử lý hay chưa.

Thông báo xung đột nên dẫn đến việc đọc lại và quyết định lại trên trạng thái mới. Với chỉnh sửa của người dùng, có thể yêu cầu họ chọn lại thay đổi cần giữ. Với tác vụ tự động, chỉ thử lại sau khi tính lại kết quả từ dữ liệu hiện tại và đặt giới hạn retry.

## 9. Các tình huống cần kiểm chứng

Những trường hợp sau giúp phân biệt một cập nhật đúng phạm vi với một implementation chỉ chạy được trong luồng đơn:

1. **Giữ trường ngoài phạm vi:** đổi `displayName`, xác nhận `email`, quyền truy cập và các thiết lập khác vẫn giữ nguyên.
2. **Giữ trường con cùng cấp:** đổi `preferences.language`, xác nhận `preferences.emailNotifications` không biến mất.
3. **DTO thiếu dữ liệu:** request không có `email` phải không xóa email, trừ khi hợp đồng yêu cầu rõ điều đó.
4. **Null có chủ đích:** trường vắng mặt, null và chuỗi rỗng được xử lý theo ba quy tắc đã xác định.
5. **Hai người sửa khác trường:** tạo lịch xen kẽ có kiểm soát, xác nhận kết quả chứa cả hai thay đổi hoặc trả xung đột đúng chính sách version.
6. **Hai người dùng cùng version:** nếu yêu cầu optimistic locking, chỉ một thao tác được chấp nhận; thao tác kia phải nhận xung đột.
7. **Đối tượng không tồn tại:** thao tác sửa không tự tạo đối tượng nếu nghiệp vụ không cho phép upsert.
8. **Thuộc tính không được phép:** payload chứa `role`, khóa định danh hoặc trường nội bộ bị từ chối hoặc bỏ qua theo hợp đồng rõ ràng.
9. **Metadata lưu trữ:** kiểm tra TTL của Redis, cách dùng null trong Cassandra và các trường version/audit không bị vô tình thay đổi.
10. **Kết quả chưa rõ sau timeout:** không tạo cập nhật trùng và không ghi lại bản chụp cũ một cách mù quáng.

Để tái hiện lost update, dùng hai client hoặc hai transaction với điểm đồng bộ sau khi đọc. Một kiểm thử chỉ chạy các request lần lượt thường không lộ ra lỗi này.

## 10. Khi nào thay thế toàn bộ là lựa chọn đúng?

Thay thế toàn bộ hợp lý khi người gọi sở hữu và cung cấp **toàn bộ trạng thái có thẩm quyền** của đối tượng, ví dụ thay một cấu hình nhỏ được quản lý như một tài nguyên hoàn chỉnh. Khi đó cần xác định rõ:

- Trường nào thuộc tài nguyên được thay thế, trường nào là metadata do hệ thống quản lý.
- Việc thiếu một trường có chủ đích nghĩa là xóa hay là lỗi xác thực.
- Phiên bản hoặc điều kiện nào bảo vệ trước việc ghi từ bản chụp cũ.
- Hành vi đối với đối tượng chưa tồn tại, TTL và khóa định danh.
- Kích thước dữ liệu và chi phí đọc/ghi có phù hợp hay không.

Với yêu cầu chỉ đổi một trường, hãy giữ ý định đó xuyên suốt từ request, DTO, repository đến câu lệnh driver. Cập nhật đúng phạm vi giảm nguy cơ mất dữ liệu; điều kiện đồng thời thích hợp bảo vệ các quyết định dựa trên trạng thái đã đọc.