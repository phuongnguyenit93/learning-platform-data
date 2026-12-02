# Phân biệt trường không tồn tại, null và giá trị mặc định

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt chính xác **trường không tồn tại** (*missing/absent*), **trường hiện diện với giá trị `null`** (*explicit null*) và **trường có giá trị mặc định** (*default value*).
- Giải thích tại sao `0`, `false`, chuỗi rỗng và danh sách rỗng thường là **giá trị thực**, không đồng nghĩa với thiếu dữ liệu.
- Thiết kế hợp đồng tạo mới, thay thế và cập nhật một phần để không vô tình ghi đè hay xóa dữ liệu.
- Ánh xạ đúng các trạng thái này khi dùng Java với MongoDB, Redis, Cassandra và Neo4j.
- Nhận diện những trường hợp một kho lưu trữ **không thể biểu diễn đủ ba trạng thái**, từ đó chọn cách mã hóa rõ ràng.
- Tổ chức schema evolution, migration, kiểm thử và quan sát lỗi để không làm sai ý nghĩa dữ liệu.

## 1. Ba trạng thái nhìn giống nhau nhưng mang ý nghĩa khác nhau

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập nhiều mô hình NoSQL: document của MongoDB, key-value của Redis, wide-column của Cassandra và graph của Neo4j. Trước khi chọn driver, cần thống nhất một câu hỏi tưởng đơn giản: **nếu một thuộc tính không có giá trị, hệ thống đang muốn diễn đạt điều gì?**

Xét hồ sơ người dùng với thuộc tính tùy chọn `nickname`:

~~~json
{}
~~~

~~~json
{"nickname": null}
~~~

~~~json
{"nickname": ""}
~~~

Ba JSON trên không giống nhau:

1. **Không tồn tại:** tài liệu không chứa khóa `nickname`; với yêu cầu cập nhật một phần, điều này thường có nghĩa **không yêu cầu thay đổi**.
2. **Hiện diện với `null`:** khóa có mặt, giá trị JSON là `null`; trong một API PATCH được thiết kế theo quy ước này, người gọi có thể muốn **xóa thông tin nickname**.
3. **Hiện diện với chuỗi rỗng:** khóa có mặt và giá trị là chuỗi `""`; đây là giá trị có kiểu `string`, có thể hợp lệ hoặc bị validation từ chối theo quy tắc nghiệp vụ, nhưng **không phải `null` hay thiếu khóa**.

**Giá trị mặc định** là một khái niệm khác: ứng dụng hoặc schema quy định giá trị được sử dụng khi điều kiện nhất định xảy ra, chẳng hạn `notificationEnabled = true` cho người dùng mới. Giá trị mặc định có thể chỉ tồn tại trong bộ nhớ lúc đọc, hoặc đã được **ghi thật** vào kho dữ liệu.

| Biểu diễn JSON | Trạng thái | Ý nghĩa có thể có trong PATCH | Có dữ liệu thực không? |
| --- | --- | --- | --- |
| `{}` | Thiếu trường | Giữ nguyên giá trị hiện có | Không có field trong payload |
| `{"nickname":null}` | `null` tường minh | Xóa nickname nếu hợp đồng cho phép | Có field, giá trị null |
| `{"nickname":""}` | Chuỗi rỗng | Gán nickname thành chuỗi rỗng | Có |
| `{"retryCount":0}` | Số 0 | Đặt bộ đếm bằng 0 | Có |
| `{"enabled":false}` | Boolean false | Tắt chức năng | Có |
| `{"tags":[]}` | Danh sách rỗng | Thay danh sách thành rỗng | Có |

Hợp đồng phải **quy định** ý nghĩa của từng trạng thái; không có quy tắc phổ quát rằng `null` luôn mang nghĩa “xóa”. Ví dụ trong một trường dữ liệu nhập thiếu, `null` có thể diễn đạt “chưa biết”; trong một endpoint khác, null có thể bị cấm hoàn toàn.

### 1.1. Mô hình ba trạng thái trong bộ nhớ

Có thể hình dung:

~~~text
                   Field ở payload
                         |
             +-----------+-----------+
             |                       |
         Không có                 Có trường
             |                       |
           ABSENT           +---------+---------+
                            |                   |
                           null             Non-null value
                            |                   |
                      EXPLICIT_NULL           VALUE
~~~

**Default không phải trạng thái thứ tư của đầu vào.** Nó là **quy tắc xử lý** có thể áp dụng cho một hoặc nhiều trạng thái, tùy use case. Ví dụ khi tạo tài khoản, thiếu `enabled` có thể khiến ứng dụng chọn `true`; khi cập nhật tài khoản, thiếu `enabled` có thể giữ nguyên giá trị cũ.

## 2. Phân biệt ý nghĩa ở create, replace và patch

Giả sử hồ sơ có ba thuộc tính:

- `nickname`: tùy chọn, cho phép xóa.
- `enabled`: bắt buộc, người dùng mới mặc định được bật.
- `tags`: danh sách nhãn, mặc định rỗng **khi tạo mới**.

Một cách thiết kế API hợp lý:

| Trường trong request | Tạo mới (Create) | Cập nhật một phần (PATCH) | Thay thế đầy đủ (Replace) |
| --- | --- | --- | --- |
| Thiếu `nickname` | Không lưu nickname | Giữ nickname cũ | Áp chính sách tài nguyên đầy đủ: thường bỏ nickname cũ |
| `nickname: null` | Không gán nickname hoặc từ chối, theo contract | Xóa nickname | Áp nghĩa của null được contract cho phép |
| `nickname: ""` | Kiểm tra chuỗi rỗng có hợp lệ không | Gán chuỗi rỗng nếu hợp lệ | Gán chuỗi rỗng nếu hợp lệ |
| Thiếu `enabled` | Đặt mặc định `true` | Giữ nguyên trạng thái hiện có | Có thể từ chối vì thiếu trường bắt buộc |
| `enabled: null` | Từ chối vì sai contract | Từ chối vì không cho xóa | Từ chối |
| `enabled: false` | Lưu `false` | Gán `false` | Lưu `false` |
| Thiếu `tags` | Gán `[]` | Giữ danh sách cũ | Quy định mặc định hoặc yêu cầu trường |
| `tags: []` | Lưu danh sách rỗng | Xóa mọi nhãn bằng cách thay với `[]` | Lưu danh sách rỗng |

Không áp dụng bảng như quy tắc tự động cho mọi API: bảng minh họa một **hợp đồng nhất quán**. Cần mô tả rõ đặc biệt với `PUT`, vì thay thế đầy đủ có thể khiến thuộc tính cũ bị loại bỏ nếu người gọi bỏ quên nó.

### 2.1. Không nhầm hai chuẩn PATCH phổ biến

Nếu API công bố sử dụng **JSON Merge Patch** (RFC 7396), `null` trong patch object được dùng để **xóa member**, nên phương thức này không thuận tiện để biểu diễn việc đặt một trường thành JSON null như một giá trị tách biệt. Nếu cần phân biệt **đặt thành null** và **xóa member**, **JSON Patch** (RFC 6902) có thao tác rõ ràng:

~~~json
[
  {"op": "replace", "path": "/nickname", "value": null}
]
~~~

So với:

~~~json
[
  {"op": "remove", "path": "/nickname"}
]
~~~

Trong JSON Patch, `remove` đòi hỏi đường dẫn đích tồn tại theo quy định của chuẩn; thiết kế xử lý lỗi nếu đường dẫn vắng mặt phải được xác định. Khi xây endpoint PATCH riêng không theo hai chuẩn này, vẫn có thể quy định `null = clear` nhưng phải công bố rõ trong hợp đồng API.

### 2.2. Các lỗi nghiệp vụ do mất thông tin hiện diện

Một DTO nhận vào như sau **không đủ** nếu cần phân biệt ba trạng thái:

~~~java
record EditProfileRequest(String nickname, Boolean enabled) {}
~~~

Khi một bộ giải mã JSON biến cả `{}` và `{"nickname":null}` thành `nickname == null`, ứng dụng đã mất thông tin người gọi có cung cấp trường hay không. Việc viết:

~~~java
if (request.nickname() != null) {
    profile.setNickname(request.nickname());
}
~~~

nghĩa là **không thể xóa nickname bằng null**. Ngược lại, cập nhật toàn bộ bằng `profile.setNickname(request.nickname())` có thể vô ý xóa nickname khi client chỉ muốn đổi `enabled`.

Không có cách khôi phục chính xác sự khác nhau giữa missing và explicit null sau khi đã dùng cùng một biến Java `null` cho cả hai. Phải giữ thông tin hiện diện ngay tại bước parse.

## 3. Java: biểu diễn presence trước khi ánh xạ sang domain

### 3.1. Java primitive cũng có mặc định, nhưng mặc định đó không nói lên ý định

Biến instance `boolean` mặc định là `false`, `int` mặc định là `0`; kiểu tham chiếu thường mặc định là Java `null`. Đây là quy tắc khởi tạo đối tượng Java, **không phải** quy tắc cho dữ liệu người dùng.

Nếu `enabled` là primitive `boolean` trong DTO được tạo bằng quá trình binding không theo dõi presence, một field `enabled` vắng mặt có thể dẫn đến `false`. Nếu `false` là quyết định **tắt chức năng**, hệ thống đã đổi nghĩa dữ liệu chỉ vì cấu trúc DTO.

`Optional<T>` hữu ích để biểu diễn **có hoặc không có kết quả truy vấn** trong Java, nhưng `Optional.empty()` cũng không tự phân biệt “JSON không có field” với “JSON có field null”. Để xử lý PATCH, cần mang theo **presence**.

### 3.2. Đọc JsonNode giữ đủ ba trạng thái

Ví dụ sử dụng Jackson tree model (Java 17):

~~~java
import com.fasterxml.jackson.databind.JsonNode;

enum FieldState {
    ABSENT,
    EXPLICIT_NULL,
    VALUE
}

record FieldInput<T>(FieldState state, T value) {
    static <T> FieldInput<T> absent() {
        return new FieldInput<>(FieldState.ABSENT, null);
    }

    static <T> FieldInput<T> explicitNull() {
        return new FieldInput<>(FieldState.EXPLICIT_NULL, null);
    }

    static <T> FieldInput<T> of(T value) {
        if (value == null) {
            throw new IllegalArgumentException("Use explicitNull()");
        }
        return new FieldInput<>(FieldState.VALUE, value);
    }
}

final class ProfilePatchParser {
    private ProfilePatchParser() {}

    static FieldInput<String> nickname(JsonNode root) {
        if (root == null || !root.isObject()) {
            throw new IllegalArgumentException("Expected JSON object");
        }
        JsonNode node = root.get("nickname");
        if (node == null) {
            return FieldInput.absent();
        }
        if (node.isNull()) {
            return FieldInput.explicitNull();
        }
        if (!node.isTextual()) {
            throw new IllegalArgumentException(
                    "nickname must be string or null");
        }
        return FieldInput.of(node.textValue());
    }
}
~~~

Với `JsonNode`:

- `root.get("nickname") == null` cho biết **không có field** trong JSON object.
- `root.get("nickname").isNull()` cho biết field có mặt với **JSON null**.
- `root.get("nickname").isTextual()` cho biết có chuỗi; `""` vẫn là chuỗi hợp lệ về kiểu.
- `root.path("nickname")` trả một *MissingNode* nếu field không có. Không dùng `path(...).asText()` vô điều kiện vì ép kiểu/lấy mặc định có thể che mất trạng thái gốc.
- `root.has("nickname")` kiểm tra field hiện diện, kể cả khi giá trị là null; `hasNonNull(...)` chỉ đúng khi hiện diện **và không null**.

Trước khi dựng domain object, hãy kiểm tra thêm quy tắc: nickname có được là chuỗi rỗng không, dài bao nhiêu ký tự, được chứa những ký tự nào và khi nào xóa được.

### 3.3. `Map.get`, record DTO và primitive đều có bẫy

~~~java
import java.util.HashMap;
import java.util.Map;

Map<String, Object> values = new HashMap<>();
values.put("nickname", null);

boolean present = values.containsKey("nickname"); // true
Object value = values.get("nickname");             // null
~~~

Nếu chỉ gọi `get()` và kiểm tra `null`, bạn không biết key thực sự vắng mặt hay tồn tại với null. `containsKey()` cần được dùng khi thông tin này có ý nghĩa. Với `Map` không cho null như một số implementation đặc biệt, phải kiểm tra hợp đồng của chính loại map đó.

Đối với DTO tạo mới, bạn có thể quyết định chuẩn hóa thành các giá trị miền đã hoàn chỉnh sau bước validation. Đối với PATCH, nên giữ mô hình `FieldInput` cho đến khi đã quyết định **giữ nguyên, xóa hay gán**.

## 4. MongoDB: trường không tồn tại và BSON null là hai trạng thái lưu trữ

MongoDB document cho phép **không có field** hoặc có field với giá trị BSON `null`. Điều này giúp mô hình document biểu diễn cả hai trạng thái, nhưng rất dễ viết câu truy vấn nhầm.

### 4.1. Truy vấn ba trường hợp

Giả sử collection `users` có:

~~~javascript
{ _id: 1, tenantId: "shop-a" }
{ _id: 2, tenantId: "shop-a", nickname: null }
{ _id: 3, tenantId: "shop-a", nickname: "" }
{ _id: 4, tenantId: "shop-a", nickname: "An" }
~~~

Các truy vấn sau có ý nghĩa khác nhau:

~~~javascript
// Chỉ document hoàn toàn thiếu field nickname.
db.users.find({
  tenantId: "shop-a",
  nickname: { $exists: false }
});

// Chỉ document có field nickname với BSON null.
db.users.find({
  tenantId: "shop-a",
  nickname: { $type: "null" }
});

// Cả document thiếu nickname và có nickname: null.
db.users.find({
  tenantId: "shop-a",
  nickname: null
});

// Mọi document có field nickname: null, "", "An", ...
db.users.find({
  tenantId: "shop-a",
  nickname: { $exists: true }
});
~~~

**Điểm cần nhớ:** điều kiện `{ nickname: null }` trong truy vấn equality của MongoDB khớp cả **null** lẫn **missing**. Nếu báo cáo hoặc migration cần tách hai nhóm, phải dùng `$exists` và `$type` phù hợp.

### 4.2. Ghi null khác với xóa field

~~~javascript
// Ghi field hiện diện với null.
db.users.updateOne(
  { _id: 3, tenantId: "shop-a" },
  { $set: { nickname: null } }
);

// Bỏ hẳn field khỏi document.
db.users.updateOne(
  { _id: 3, tenantId: "shop-a" },
  { $unset: { nickname: "" } }
);

// Chỉ áp dụng mặc định khi thao tác upsert tạo document mới.
db.users.updateOne(
  { _id: 5, tenantId: "shop-a" },
  {
    $setOnInsert: {
      enabled: true,
      tags: []
    }
  },
  { upsert: true }
);
~~~

`$setOnInsert` không làm đầy tự động các field thiếu ở mọi document đã tồn tại; nó chỉ áp dụng khi upsert thực sự thực hiện insert. Khi sử dụng `$setOnInsert`, các trường xác định identity cần được chọn và quản lý nhất quán để tránh tạo document ngoài ý muốn.

MongoDB còn có `$ifNull` trong biểu thức aggregation. Hàm này có thể trả fallback khi input null hoặc missing:

~~~javascript
db.users.aggregate([
  {
    $project: {
      enabledForDisplay: {
        $ifNull: ["$enabled", true]
      }
    }
  }
]);
~~~

Kết quả `enabledForDisplay = true` chỉ là **giá trị trong kết quả truy vấn**, không có nghĩa trường `enabled` đã được lưu. Nếu cần phân biệt null và missing để làm sạch dữ liệu, không nên dùng `$ifNull` trước khi kiểm tra presence.

### 4.3. Đọc bằng Java Document mà không làm mất presence

~~~java
import org.bson.Document;

enum StoredPresence {
    MISSING, EXPLICIT_NULL, NON_NULL
}

final class MongoPresence {
    static StoredPresence of(Document doc, String field) {
        if (!doc.containsKey(field)) {
            return StoredPresence.MISSING;
        }
        return doc.get(field) == null
                ? StoredPresence.EXPLICIT_NULL
                : StoredPresence.NON_NULL;
    }
}
~~~

`Document.get(...)` một mình không phân biệt missing và explicit null. Nếu sử dụng POJO codec hoặc Spring Data mapping trực tiếp, cần kiểm tra cách thư viện xử lý null/field thiếu; một DTO có `String nickname` mặc định null có thể đã làm mất trạng thái trước khi nghiệp vụ nhận được kết quả.

**Unique index và field tùy chọn:** một unique index thông thường trên một field MongoDB có thể coi document thiếu field và document có null là cùng một giá trị index, gây xung đột khi có nhiều bản ghi tương tự. Nếu tính duy nhất chỉ cần áp dụng cho nickname/email đã gán, hãy cân nhắc **partial unique index** theo kiểu trường hoặc điều kiện nghiệp vụ, sau khi kiểm tra dữ liệu và phiên bản MongoDB. Không dùng `sparse` hoặc `partial` một cách máy móc vì điều kiện lọc quyết định bất biến nào được bảo vệ.

## 5. Redis: missing key và null của payload là hai lớp khác nhau

Redis lõi định danh giá trị bằng key, không có một loại giá trị Redis chung mang ngữ nghĩa JSON `null` cho mọi cấu trúc.

~~~redis
GET nra:prod:profile:shop-a:u-7
~~~

Khi key không tồn tại hoặc đã hết TTL, `GET` trả **nil**. Khi key tồn tại với giá trị chuỗi rỗng, `GET` trả **chuỗi rỗng**, không phải nil:

~~~redis
SET nra:prod:profile:shop-a:u-7 ""
GET nra:prod:profile:shop-a:u-7
~~~

Nếu lưu JSON string:

~~~json
{"nickname": null, "enabled": false}
~~~

thì Redis chỉ thấy các byte của value, còn **JSON null** là khái niệm mà codec của ứng dụng giải mã. Nếu sử dụng RedisJSON hoặc module bổ sung có hỗ trợ kiểu JSON, phải kiểm tra semantics của module đó theo phiên bản. Đừng giả định Redis `GET`/`HGET` tự trả một loại “explicit null” tương đương BSON null.

### 5.1. Hash field vắng mặt

~~~redis
HSET nra:prod:user:shop-a:u-7 enabled false
HEXISTS nra:prod:user:shop-a:u-7 nickname
HGET nra:prod:user:shop-a:u-7 nickname
~~~

`HEXISTS` trả thông tin field có tồn tại trong hash hay không. `HGET` trả nil khi field không có, kể cả lúc key hash chưa tồn tại. Core Redis hash không lưu field với value kiểu null riêng; nếu dùng chuỗi `"null"` thì đây chỉ là **chuỗi ký tự**, có thể trùng dữ liệu người dùng thật.

Trong một môi trường cạnh tranh cập nhật, gọi `HEXISTS` rồi `HGET` là hai thao tác riêng, dữ liệu có thể đổi ở giữa. Khi cần kết quả nhất quán hơn, cân nhắc đọc cả hash bằng một lệnh phù hợp, dùng Lua hoặc một quy ước value có version cùng thao tác nguyên tử, tùy yêu cầu.

### 5.2. Cache miss không có nghĩa dữ liệu nguồn thiếu

Một cache tốt cần phân biệt tối thiểu:

- **MISS:** Redis không có key; phải tra nguồn nếu nghiệp vụ cần.
- **HIT_VALUE:** có key chứa payload hợp lệ, kể cả payload có field JSON null.
- **HIT_NEGATIVE:** hệ thống cố ý cache một kết quả “không tìm thấy” bằng sentinel có cấu trúc và TTL giới hạn.
- **FAILURE:** Redis timeout, mất kết nối hoặc payload sai schema; đây là lỗi, không phải cache miss hợp lệ.

Ví dụ sentinel negative cache:

~~~json
{
  "schemaVersion": 1,
  "kind": "NOT_FOUND"
}
~~~

Một payload bình thường:

~~~json
{
  "schemaVersion": 1,
  "kind": "VALUE",
  "profile": {
    "nickname": null,
    "enabled": false
  }
}
~~~

Khi nguồn vừa tạo một bản ghi mới, negative cache có thể trở nên **lỗi thời** cho đến khi TTL hết hoặc có cơ chế vô hiệu hóa. Chính sách TTL, cache invalidation và độ mới phải dựa trên tính chất nghiệp vụ.

Không được dùng `Optional.empty()` duy nhất cho cả MISS, HIT_NEGATIVE và Redis FAILURE nếu các trạng thái đó cần hành động khác nhau. Có thể dùng kiểu kết quả riêng như `CacheLookup<T>` với các variant, còn lỗi hạ tầng đi qua exception có phân loại.

## 6. Cassandra: null trong write có thể xóa dữ liệu

Cassandra có mô hình wide-column với **schema cột** cho bảng CQL, nhưng không tương đương MongoDB về khả năng lưu một thuộc tính hiện diện với null như một giá trị thông thường.

Giả sử:

~~~sql
CREATE TABLE users_by_id (
    tenant_id text,
    user_id uuid,
    nickname text,
    enabled boolean,
    PRIMARY KEY ((tenant_id, user_id))
);
~~~

Trong một hàng CQL, một cột không có giá trị và một cột đã bị xóa thường được nhìn thấy bằng **`null` khi đọc**. Nếu muốn lưu trạng thái “nickname được đặt thành null một cách tường minh” để phân biệt với “chưa từng có nickname”, phải dùng thêm trạng thái nghiệp vụ riêng; không dựa vào CQL null như một giá trị tồn tại độc lập.

### 6.1. `NULL` khác `UNSET` trong thao tác ghi

Giả sử ứng dụng chỉ muốn cập nhật `enabled`, còn `nickname` phải giữ nguyên. Khi bind prepared statement, không nên gán `nickname` thành CQL null:

~~~sql
UPDATE users_by_id
SET nickname = ?, enabled = ?
WHERE tenant_id = ? AND user_id = ?;
~~~

Hai cách bind tham số `nickname` có nghĩa khác nhau:

| Giá trị tham số trong CQL prepared statement | Hệ quả thường gặp |
| --- | --- |
| **UNSET** | Không thực hiện cập nhật cột đó |
| **NULL** | Xóa giá trị cột đó, tạo tombstone |
| `"An"` | Ghi giá trị `"An"` |
| `""` | Ghi chuỗi rỗng nếu kiểu và quy tắc dữ liệu cho phép |

Khái niệm **UNSET** được hỗ trợ qua driver khi binding biến; nó không phải một giá trị string literal `"UNSET"` gửi vào database. Trong DataStax/Apache Cassandra Java Driver, cần dùng API **unset** phù hợp với vị trí/tên biến trong prepared statement; không tự coi Java null và unset là một.

Ví dụ câu CQL để chủ động xóa giá trị:

~~~sql
DELETE nickname
FROM users_by_id
WHERE tenant_id = 'shop-a'
  AND user_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

Hoặc dùng `UPDATE ... SET nickname = null ...` để xóa cột theo semantics của CQL. Việc xóa tạo **tombstone** và có ảnh hưởng đến đọc, compaction, gc và hiệu năng, đặc biệt nếu nhiều lần liên tiếp ghi null/xóa trên những cột thường xuyên cập nhật.

### 6.2. Hệ quả khi đọc

~~~java
// row đã được truy vấn SELECT nickname, enabled ...
String nickname = row.getString("nickname");
Boolean enabled = row.getBoolean("enabled");
~~~

Đoạn trên chỉ mang tính minh họa; **`Row.getBoolean(...)` trong Java Driver trả primitive `boolean` và không nên dùng để suy ra presence**. Để nhận diện cột CQL null, hãy kiểm tra `row.isNull("enabled")` trước khi đọc giá trị boolean. Với `nickname`, `getString(...)` có thể trả `null` khi cột không có giá trị.

~~~java
if (row.isNull("enabled")) {
    throw new IllegalStateException(
            "Required enabled column is missing");
}
boolean enabledValue = row.getBoolean("enabled");
~~~

Một cột **không được SELECT** khác với cột trong projection có giá trị null; truy cập cột chưa được chọn có thể gây lỗi lookup/index, không được âm thầm coi là dữ liệu thiếu.

### 6.3. Khi nghiệp vụ cần phân biệt “chưa biết” và “đã xóa”

Nếu phải giữ ba trạng thái riêng trong Cassandra, có thể mô hình hóa thêm cột:

~~~sql
CREATE TABLE user_nickname_by_id (
    tenant_id text,
    user_id uuid,
    nickname_state text,
    nickname_value text,
    PRIMARY KEY ((tenant_id, user_id))
);
~~~

Quy tắc miền chẳng hạn:

| nickname_state | nickname_value | Ý nghĩa |
| --- | --- | --- |
| `UNSPECIFIED` | null/không có | Chưa cung cấp thông tin |
| `CLEARED` | null/không có | Người dùng đã chủ động xóa |
| `SET` | chuỗi hợp lệ | Đã gán nickname |

`nickname_state` cần được ghi nhất quán cùng giá trị nickname trong cùng partition theo semantics ghi và chính sách đồng thời của ứng dụng. Nếu `SET` nhưng value null, mapper phải báo dữ liệu không hợp lệ. Không để chuỗi `"NULL"` đóng vai trò sentinel vì có thể trùng một nickname hợp lệ.

Tương tự, một cột có TTL hết hạn có thể được đọc như không có giá trị; ứng dụng không thể suy ra từ giá trị rỗng rằng người dùng chưa bao giờ nhập dữ liệu.

## 7. Neo4j: property null thực chất là bỏ property

Ở mô hình graph property của Neo4j, một node/relationship có thể **không có property**; không thể lưu **property có giá trị Cypher `null`** như một trạng thái tồn tại riêng trên node.

Ví dụ:

~~~cypher
CREATE (u:User {
  tenantId: 'shop-a',
  uid: 'u-7',
  nickname: 'An'
});
~~~

Đặt property về `null` làm property bị xóa:

~~~cypher
MATCH (u:User {tenantId: 'shop-a', uid: 'u-7'})
SET u.nickname = null
RETURN u;
~~~

Tương đương về mục đích xóa property:

~~~cypher
MATCH (u:User {tenantId: 'shop-a', uid: 'u-7'})
REMOVE u.nickname
RETURN u;
~~~

Kiểm tra property vắng mặt:

~~~cypher
MATCH (u:User {tenantId: $tenantId})
WHERE u.nickname IS NULL
RETURN u.uid;
~~~

Vì property null không thể được lưu như một trạng thái tách biệt, `u.nickname IS NULL` ở đây chỉ ra property **không có giá trị**, không chứng minh rằng người dùng đã **chủ động xóa**. Nếu cần phân biệt lý do, dùng thuộc tính phụ `nicknameState` hoặc node/sự kiện lịch sử phù hợp.

### 7.1. Cẩn thận khi dùng `OPTIONAL MATCH` và `coalesce`

~~~cypher
MATCH (u:User {tenantId: $tenantId, uid: $uid})
OPTIONAL MATCH (u)-[:MEMBER_OF]->(team:Team)
RETURN u.uid AS userId,
       team.name AS teamName,
       coalesce(team.name, 'Chưa gán nhóm') AS teamDisplay;
~~~

`teamName` có thể null vì **không tìm thấy node Team phù hợp**, hoặc vì node Team tồn tại nhưng không có property `name`. Hai tình huống khác nhau ở nghiệp vụ. Có thể trả thêm `team IS NOT NULL AS teamPresent` để phân biệt không có quan hệ với có node nhưng thiếu tên.

`coalesce` tạo một **giá trị trong kết quả query**, không ghi giá trị `"Chưa gán nhóm"` vào graph. Nếu ứng dụng cần ràng buộc tên nhóm bắt buộc, phải dùng schema/validation và xử lý dữ liệu không hợp lệ, không che mọi trường hợp bằng fallback.

Trong Neo4j Driver cho Java, `Record` và `Value` có khả năng biểu diễn kết quả null của query. Nhưng null của projection **không tương đương** “property null đã được lưu”. Mapper phải hiểu câu Cypher đang trả về giá trị trực tiếp, property hay kết quả từ `OPTIONAL MATCH`.

## 8. Quy tắc mặc định: ở tầng nào và khi nào?

**Default** cần được trả lời bằng ba câu hỏi:

1. Ai tạo mặc định: domain/application, API mapper, database hay query projection?
2. Mặc định áp dụng khi nào: chỉ thiếu trường, cả thiếu và null, chỉ tạo mới hay cả khi đọc bản ghi cũ?
3. Mặc định có được ghi bền vững không, và nếu quy tắc thay đổi trong tương lai thì dữ liệu cũ có thay đổi ý nghĩa không?

### 8.1. Default khi ghi (*write-time default*)

Khi tạo người dùng, nếu request không có `enabled`, nghiệp vụ có thể ghi `enabled = true`. Kết quả database thật sự có trường hoặc cột mang giá trị `true`. Nếu về sau quy tắc mặc định đổi thành `false`, bản ghi đã lưu `true` vẫn giữ giá trị cũ.

~~~text
Request: { "nickname": "An" }
Create policy: if enabled ABSENT -> true
Stored: { nickname: "An", enabled: true }
~~~

Không được áp `true` lên request có `enabled: false`: `false` là lựa chọn rõ ràng của người gọi.

### 8.2. Default chỉ khi đọc (*read-time fallback*)

Với document cũ thiếu `enabled`, một reader có thể trả `enabled = true` cho giao diện nếu có quy tắc tương thích. Nhưng dữ liệu nguồn vẫn thiếu field. Nếu API cho phép sửa rồi ghi lại, hãy cẩn trọng: việc ghi một DTO có giá trị đã fallback có thể **materialize mặc định** mà không có ý định rõ ràng.

~~~text
Stored v1: { nickname: "An" }
Reader v2: enabledForDisplay = true
Stored v1 vẫn không có enabled.
~~~

MongoDB `$ifNull` và Cypher `coalesce` có thể che cả thiếu trường lẫn null; khi domain cần phân biệt, đừng đặt fallback trước khi kiểm tra trạng thái.

### 8.3. Default chỉ cho legacy record theo schema version

Giả sử tài liệu phiên bản 1 chưa có `notificationEnabled`, còn bản ghi phiên bản 2 bắt buộc phải có. Một reader an toàn:

~~~text
Nếu schemaVersion = 1 và notificationEnabled thiếu:
    diễn giải theo quy tắc cũ đã công bố.
Nếu schemaVersion = 2 và notificationEnabled thiếu:
    báo BAD_DATA; không tự coi là false.
Nếu notificationEnabled = false:
    giữ false ở mọi phiên bản cho phép.
~~~

Một fallback dựa trên phiên bản rõ ràng tốt hơn việc luôn gọi `getOrDefault("notificationEnabled", false)` cho mọi document: cách sau có thể che dữ liệu phiên bản mới bị hỏng.

### 8.4. Khi nào nên materialize default?

| Cách áp dụng | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Ghi mặc định khi create | Bản ghi tự chứa, query/filter rõ nghĩa | Cần migrate dữ liệu cũ nếu semantics thay đổi |
| Fallback khi đọc | Dễ tương thích bản ghi cũ | Query DB, cache và ứng dụng có thể hiểu khác nhau |
| Computed field/projection | Không đổi dữ liệu nguồn | Không bảo đảm unique, index hoặc filter theo giá trị mặc định |
| Backfill qua migration | Chuẩn hóa dữ liệu cũ thành schema mới | Cần batch, checkpoint, chống ghi đè cập nhật đồng thời |

Nếu nghiệp vụ tìm **mọi người dùng đang bật thông báo**, dữ liệu cũ thiếu field nhưng được fallback thành `true` ở Java có thể **không xuất hiện** trong query database `enabled = true`. Cần đồng bộ semantics của query, projection và migration trước khi tin kết quả.

## 9. Triển khai PATCH Java → MongoDB không mất ba trạng thái

Đây là một ví dụ xuyên suốt từ `FieldInput<String>` đã parse ở mục 3 đến MongoDB update. Quy ước API:

- Thiếu `nickname`: không thay đổi.
- `nickname: null`: xóa field khỏi document.
- `nickname: "An"`: gán giá trị mới.
- Chuỗi rỗng: phải được kiểm tra hợp lệ theo quy tắc ứng dụng trước khi ghi.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import java.util.UUID;
import org.bson.Document;
import org.bson.conversions.Bson;

final class ProfilePatchAdapter {
    private final MongoCollection<Document> users;

    ProfilePatchAdapter(MongoCollection<Document> users) {
        this.users = users;
    }

    boolean patchNickname(
            String tenantId, UUID userId,
            long expectedVersion, FieldInput<String> patch) {

        if (patch.state() == FieldState.ABSENT) {
            return false; // No-op: không tăng version.
        }

        Bson change = switch (patch.state()) {
            case EXPLICIT_NULL -> Updates.unset("nickname");
            case VALUE -> Updates.set("nickname", patch.value());
            case ABSENT -> throw new IllegalStateException("Handled above");
        };

        Bson filter = Filters.and(
                Filters.eq("_id", userId.toString()),
                Filters.eq("tenantId", tenantId),
                Filters.eq("version", expectedVersion));

        UpdateResult result = users.updateOne(
                filter,
                Updates.combine(change, Updates.inc("version", 1L)));

        return result.getMatchedCount() == 1L;
    }
}
~~~

Ví dụ giả định `_id` lưu dạng UUID string, `version` kiểu số nguyên, và validation/auth đã hoàn thành ở tầng ứng dụng. **Trả `false` khi `getMatchedCount() == 0` không đủ để xác định lý do**: có thể không có bản ghi, tenant không đúng hoặc version đã bị thay đổi. Service cần tra cứu/đối soát theo hợp đồng để trả `404`, `403/404` theo chính sách che thông tin hay `409` do optimistic locking. Không được gán bừa mọi trường hợp thành “không tìm thấy”.

Một API PATCH nhiều field có thể thu thập các cập nhật non-ABSENT vào danh sách `Updates.combine(...)`. Nếu mọi field đều ABSENT, quyết định no-op hoặc từ chối request rỗng phải được nêu rõ. Khi nhiều cập nhật thuộc **cùng document**, MongoDB hỗ trợ tính nguyên tử ở mức single-document; điều đó không biến mọi thao tác cập nhật ở Redis, Cassandra hay Neo4j thành một transaction xuyên hệ.

## 10. Schema evolution, dữ liệu cũ và xử lý đồng thời

### 10.1. Tại sao migration cần lưu trạng thái thật?

Một tập dữ liệu cũ có thể chứa:

~~~json
{"id":"u1"}
{"id":"u2","nickname":null}
{"id":"u3","nickname":""}
{"id":"u4","nickname":"An"}
~~~

Nếu migration gán `nickname = "Anonymous"` cho cả missing, null và empty, đã hợp nhất ba trạng thái ban đầu. Về sau không thể biết `u2` đã chủ động xóa nickname, `u3` cố ý để trống hay `u1` chưa từng nhập.

Trước khi migrate, cần thống nhất mục đích:

- Muốn **hiển thị fallback**: có thể chỉ thay đổi mapper/projection, giữ nguyên dữ liệu.
- Muốn **chuẩn hóa dữ liệu nguồn**: xác định trạng thái nào được backfill và ghi nhận version.
- Muốn **loại bỏ null không hợp lệ**: phân loại null do dữ liệu cũ, lỗi ghi hoặc biểu diễn nghiệp vụ hợp lệ.

Quy trình gợi ý: kiểm kê dữ liệu theo missing/null/value, định nghĩa chính sách, thực hiện backfill có thể chạy lại an toàn, xử lý dữ liệu thay đổi đồng thời, đo chênh lệch trước/sau rồi mới siết validation hoặc constraint.

### 10.2. Đồng thời cập nhật cùng field

Giả sử hai request đọc cùng phiên bản hồ sơ:

~~~text
Version 12: nickname = "An"
Request A: nickname = null   (xóa)
Request B: nickname = "Bình" (đổi)
~~~

Không có kiểm soát đồng thời, kết quả tùy thao tác cuối cùng ghi vào database. Nếu nghiệp vụ không chấp nhận mất cập nhật, hãy dùng `version`/compare-and-set hoặc cơ chế transaction/condition phù hợp với từng kho:

- **MongoDB:** filter theo `_id`, `tenantId`, `version`, sau đó `$inc` version trong cùng update document.
- **Redis:** kiểm tra và ghi theo version bằng transaction/Lua hoặc thiết kế command phù hợp; `GET` rồi `SET` riêng lẻ có race.
- **Cassandra:** LWT/CAS với điều kiện được mô hình hóa đúng theo khóa và chi phí chấp nhận được.
- **Neo4j:** transaction cùng thuộc tính version/điều kiện ghi phù hợp.

Null và missing cũng cần hiện diện trong **sự kiện đồng bộ**. Nếu một event chỉ có `nickname: null` mà consumer không biết đó là xóa hay “không có thông tin thay đổi”, projection có thể bị sai. Event schema nên dùng operation rõ ràng, `fieldMask` hoặc trạng thái `ABSENT/SET/CLEAR` tùy contract.

### 10.3. Cache và bản sao có thể hiểu default khác nhau

Ví dụ, MongoDB thiếu `enabled`; Java reader fallback `true`, còn Redis lưu JSON serialization theo cấu hình bỏ field null. Nếu codec biến fallback thành giá trị thật, cache có thể trả enabled `true` trong khi truy vấn trực tiếp MongoDB theo `enabled:true` không chọn document đó.

Lúc thiết kế mô hình đọc, cần xác định nơi áp dụng default và nơi chịu trách nhiệm đồng bộ. Không dùng cache làm nguồn quyết định schema hoặc quyền truy cập; dữ liệu từ cache phải được đọc theo hợp đồng rõ ràng và có chiến lược invalidation khi migration.

## 11. Kiểm thử các trạng thái có ý nghĩa nghiệp vụ

Một bộ kiểm thử nên bao gồm **ít nhất ba trạng thái gốc** cùng những giá trị dễ bị nhầm với vắng mặt:

| Kịch bản | Mong đợi |
| --- | --- |
| PATCH `{}` | Không thay đổi trường; không phát sự kiện sửa field nếu no-op |
| PATCH `{"nickname":null}` | Xóa field/tạo trạng thái cleared theo contract |
| PATCH `{"nickname":""}` | Giá trị rỗng được ghi hoặc bị validation từ chối minh bạch |
| PATCH `{"enabled":false}` | Lưu false; không thay bằng default true |
| PATCH `{"retryCount":0}` | Lưu 0; không bị coi là thiếu |
| Tạo mới thiếu `enabled` | Ghi default do nghiệp vụ đã quy định |
| Tạo mới `enabled:null` | Từ chối nếu field bắt buộc không nullable |
| MongoDB `{field:null}` | Nhận diện query khớp cả null và missing |
| Redis GET key hết TTL | Cache miss, không kết luận nguồn không có |
| Redis value JSON field null | Phân biệt payload null với key thiếu |
| Cassandra bind UNSET và NULL | UNSET không sửa cột; NULL xóa cột |
| Neo4j SET property = null | Property bị loại bỏ |
| Bản ghi schema v1 thiếu field | Áp quy tắc tương thích của v1 |
| Bản ghi schema v2 thiếu field bắt buộc | Báo lỗi dữ liệu, không che bằng default |
| Hai PATCH cùng version | Một cập nhật thành công, cập nhật còn lại bị phát hiện xung đột |

Các bài thử mapper có thể chạy với dữ liệu mẫu. Tuy nhiên semantics của `$exists`, `$type`, Redis TTL, Cassandra tombstones/LWT và Cypher property removal cần được kiểm chứng trên database/driver tương ứng; mock không chứng minh đầy đủ các bảo đảm đó.

**Quan sát vận hành:** thu thập tỷ lệ bản ghi thiếu field bắt buộc, số lỗi mapping theo schema version, lỗi cập nhật có điều kiện và độ trễ migration. Không log toàn bộ payload chứa dữ liệu cá nhân chỉ để chẩn đoán trường missing/null; có thể log tên field, trạng thái hiện diện, schema version và correlation ID theo chính sách bảo mật.

## 12. Bài tập thiết kế

Một ứng dụng Java quản lý thiết bị của nhiều nhà máy, với bản ghi có `tenantId`, `deviceId`, `displayName`, `isEnabled`, `thresholdC` và `tags`.

Hợp đồng nghiệp vụ:

- `displayName` tùy chọn; thiếu khi cập nhật nghĩa là giữ nguyên, null nghĩa là xóa.
- `isEnabled` bắt buộc; khi tạo mới thiếu trường thì mặc định `true`, nhưng PATCH null bị từ chối.
- `thresholdC` là số thập phân cho phép giá trị `0`; chưa cài ngưỡng nghĩa là thiếu thông tin, không phải 0.
- `tags` là danh sách: `[]` nghĩa là xóa toàn bộ nhãn, còn thiếu trường nghĩa là không đổi.
- MongoDB giữ dữ liệu nguồn, Redis cache trạng thái thiết bị, Cassandra lưu phép đo và Neo4j lưu quan hệ giữa thiết bị và khu vực.

**Hãy giải quyết các câu hỏi:**

1. Với ba payload PATCH `{}`, `{"displayName":null}` và `{"displayName":""}`, mapper Java phải tạo ba trạng thái nào?
2. Nếu tạo mới với `{"isEnabled":false,"thresholdC":0}`, tại sao không được áp mặc định `true` hoặc coi ngưỡng chưa có?
3. Với MongoDB, cần dùng `$set` hay `$unset` để biểu diễn thao tác xóa `displayName`? Query nào tách missing và null?
4. Nếu Redis không có key cache, ứng dụng có được kết luận thiết bị không tồn tại không? Khi payload JSON có `displayName:null`, trạng thái đó khác cache miss thế nào?
5. Khi cập nhật Cassandra, ý nghĩa khác nhau của UNSET và NULL đối với một cột đã có giá trị là gì?
6. Khi chạy `SET d.displayName = null` ở Neo4j, property có còn tồn tại không? Nếu muốn ghi lại rằng người dùng đã xóa tên, cần biểu diễn ở đâu?
7. Nếu nhiều request PATCH cùng một thiết bị, cơ chế nào ngăn ghi đè giá trị mới bằng dữ liệu từ một phiên bản cũ?

**Gợi ý hướng giải:**

- Giữ `FieldInput` với ba trạng thái `ABSENT`, `EXPLICIT_NULL`, `VALUE`; không đưa thẳng request PATCH vào POJO chỉ có các field nullable.
- `false`, `0`, `""` và `[]` là các giá trị hiện diện; phải validation theo đúng ý nghĩa từng field.
- MongoDB dùng `$unset` để bỏ field, `$set: {field:null}` để lưu BSON null; dùng `$exists:false` và `$type:"null"` để phân biệt.
- Redis key vắng mặt là cache miss; JSON null là một phần của payload khi value tồn tại. Có thể dùng sentinel/version rõ ràng nếu cần cache kết quả âm.
- Cassandra `UNSET` là bỏ qua cập nhật cột; CQL `NULL` diễn đạt xóa giá trị và có thể tạo tombstone.
- Neo4j `SET property = null` loại bỏ property; nếu phải lưu trạng thái “đã xóa”, dùng một thuộc tính trạng thái hoặc sự kiện audit.
- Dùng version/conditional update khi cần optimistic locking; khi đồng bộ đa kho, dùng sự kiện có nghĩa SET/CLEAR rõ ràng và consumer idempotent.

## Kết luận

**Trường không tồn tại** nói rằng không có dữ liệu tại vị trí đó; **null tường minh** là một tín hiệu có mặt trong JSON/BSON nhưng có thể được kho khác biểu diễn bằng xóa hoặc vắng giá trị; **giá trị mặc định** là một chính sách ứng dụng hoặc schema, có thể được tính khi đọc hay ghi thật. Trong ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, phải giữ rõ ba ý nghĩa từ API đến adapter và biết chính xác semantics của từng driver. Làm đúng điều này giúp các thao tác PATCH, migration, cache, truy vấn, xử lý lỗi và đồng bộ đa kho không vô tình thay đổi dữ liệu nghiệp vụ.
