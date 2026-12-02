# Thêm, thay đổi hoặc xóa trường mà không làm mất dữ liệu ngoài dự kiến

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — ứng dụng Java truy cập và thiết kế thao tác đọc/ghi cho NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j; đồng thời xét chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Thao tác đọc ghi. Bài học này tập trung vào **cập nhật từng phần (partial update)**, phân biệt **không thay đổi**, **đặt giá trị mới** và **xóa giá trị**, cùng cách bảo vệ dữ liệu không được phép động tới.

Giả sử hồ sơ khách hàng hiện có:

```json
{
  "id": "u-42",
  "tenantId": "t-01",
  "displayName": "Lan",
  "email": "lan@example.test",
  "profile": {
    "city": "Hà Nội",
    "avatarUrl": "https://example.test/lan.png"
  },
  "loyaltyPoints": 350,
  "version": 7
}
```

Client chỉ muốn sửa `profile.city` thành `"Đà Nẵng"`. Nếu backend đọc dữ liệu, ánh xạ sang một DTO chỉ gồm `id` và `city` rồi **ghi đè toàn bộ document/key/node**, các trường `email`, `avatarUrl`, `loyaltyPoints` có thể bị mất. Nếu cập nhật đúng một trường nhưng không bảo vệ cạnh tranh đồng thời, một request khác vẫn có thể vô tình ghi đè thay đổi vừa xảy ra. Cách xử lý an toàn bắt đầu từ việc định nghĩa rõ **ý nghĩa của request** và **phạm vi dữ liệu được cập nhật**.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt `PUT`/thay thế toàn bộ, `PATCH`/cập nhật từng phần và các thao tác riêng biệt `SET`, `UNSET`, `DELETE`, `REMOVE` trong từng kho lưu trữ.
2. Xử lý chính xác ba trạng thái **trường không có trong request**, **trường có giá trị (kể cả chuỗi rỗng, `0`, `false`)** và **trường có `null` hoặc được yêu cầu xóa**.
3. Cập nhật những trường được cho phép mà vẫn giữ nguyên trường không được chỉ định, dữ liệu lồng nhau, index và các bất biến nghiệp vụ.
4. Bảo vệ thay đổi trước cập nhật đồng thời bằng điều kiện phiên bản, compare-and-set, transaction hoặc thao tác nguyên tử phù hợp.
5. Áp dụng kỹ thuật tương ứng với MongoDB, Redis, Cassandra, Neo4j từ Java và biết những giới hạn của từng công nghệ.
6. Thiết kế migration thêm/đổi tên/xóa trường có tương thích ngược; kiểm thử không mất dữ liệu, xử lý timeout và phát hiện lỗi.

## 2. Ba hành động khác nhau: giữ nguyên, đặt giá trị, xóa

Một *field* trong JSON document, một field của Redis Hash, cột Cassandra và property Neo4j **không có cùng ngữ nghĩa**. Nhưng ở tầng API nghiệp vụ nên mô hình hóa ba hành động:

| Yêu cầu | Ý nghĩa ở tầng nghiệp vụ | Ví dụ với `avatarUrl` |
| --- | --- | --- |
| **KEEP (không đụng tới)** | Client không chỉ định thay đổi; phải giữ dữ liệu đang có | Request không chứa `avatarUrl` |
| **SET (đặt giá trị)** | Thay giá trị hiện tại theo schema và kiểm tra quyền | `"avatarUrl": "https://..."` |
| **REMOVE (xóa trường)** | Xóa giá trị theo chính sách; có thể dẫn đến không còn trường hoặc null/tombstone ở tầng lưu trữ | Request yêu cầu xóa `avatarUrl` một cách rõ ràng |

Hai cặp không được đánh đồng: **missing ≠ null**, và **null ≠ 0/false/chuỗi rỗng**. Với các trường bắt buộc, hành động REMOVE có thể phải bị từ chối. Nếu nghiệp vụ cho phép lưu `null` như một giá trị độc lập với “không tồn tại”, cần **bốn trạng thái**: KEEP, SET_VALUE, SET_NULL và REMOVE, cùng cơ chế lưu trữ hỗ trợ phân biệt.

### 2.1. Hợp đồng HTTP PATCH

Có nhiều cách quy ước PATCH; hai định dạng thông dụng có ý nghĩa khác nhau:

**JSON Merge Patch (RFC 7396):**

```http
PATCH /v1/users/u-42
Content-Type: application/merge-patch+json
If-Match: "7"

{
  "displayName": "Mai",
  "profile": {
    "avatarUrl": null
  }
}
```

Với *JSON Merge Patch*, `null` nghĩa là **xóa thành viên**; object lồng nhau được merge đệ quy, và các trường không xuất hiện được giữ nguyên. Ví dụ trên **giữ nguyên `profile.city`**, đổi `displayName`, xóa `profile.avatarUrl`. Đây là quy tắc của định dạng patch, không phải quy tắc mặc định của mọi API nhận JSON. Merge Patch không phù hợp nếu API cần phân biệt “đặt trường thành JSON null” với “xóa trường”.

**JSON Patch (RFC 6902):**

```http
PATCH /v1/users/u-42
Content-Type: application/json-patch+json
If-Match: "7"

[
  { "op": "replace", "path": "/displayName", "value": "Mai" },
  { "op": "remove", "path": "/profile/avatarUrl" }
]
```

JSON Patch có các thao tác `add`, `remove`, `replace`, `move`, `copy`, `test` với JSON Pointer path; có thể phân biệt đặt null với xóa. Nếu triển khai JSON Patch, phải kiểm tra danh sách path, quyền, quy tắc mảng và tính nguyên tử của cả patch; không đưa thẳng các path do client cung cấp vào tên trường database.

**API PATCH tự định nghĩa** cũng được, nhưng phải ghi rõ `null` nghĩa là gì. Không được ghi header `application/merge-patch+json` rồi tự xử lý null như giá trị bình thường.

### 2.2. PUT và replace khác update từng trường

Một số API dùng `PUT /users/u-42` để thay thế toàn bộ representation. Một payload chỉ chứa `displayName` trong khi phần còn lại bị bỏ qua có thể làm mất các trường không gửi lên, nếu backend triển khai replace đúng theo hợp đồng. Vì vậy, khi client chỉ biết/sửa một phần thực thể, thường dùng PATCH với contract rõ ràng.

| Thao tác lưu trữ | Tác động | Khi phù hợp |
| --- | --- | --- |
| **Replace whole record/document** | Trường vắng mặt trong representation mới có thể bị mất | Có đủ snapshot hiện tại, quyền sửa toàn bộ và bảo vệ phiên bản |
| **Update selected fields** | Chỉ các field/path được chọn thay đổi | Form cập nhật một phần, dịch vụ có nhiều client khác phiên bản |
| **Delete field/property/column** | Bỏ một giá trị cụ thể | Người dùng chủ động xóa thông tin, migration có kiểm soát |
| **Delete record/key/node** | Xóa toàn bộ thực thể | Chỉ khi nghiệp vụ yêu cầu; cần xét cascade/quan hệ và phục hồi |

## 3. Quy tắc an toàn trước mỗi thay đổi

Một thao tác chỉ nên được chấp nhận sau khi xác định rõ:

1. **Đối tượng và tenant:** Chính xác bản ghi nào đang bị cập nhật? `tenantId` nên lấy từ ngữ cảnh xác thực, không tin request tùy ý.
2. **Danh sách field được phép:** Người dùng có quyền sửa `displayName` hoặc `profile.avatarUrl`, nhưng không được tự sửa `role`, `balance`, `version`, `tenantId`.
3. **Ngữ nghĩa từng field:** Missing, null, empty string, zero, false, soft-delete và hard-delete khác nhau thế nào?
4. **Tính hợp lệ:** Kiểm tra kiểu, độ dài, miền giá trị, định dạng và quan hệ giữa các field trước khi ghi.
5. **Điều kiện đồng thời:** Nếu hai client sửa cùng đối tượng, có cần phát hiện xung đột, hợp nhất hay ưu tiên một bên?
6. **Phạm vi nguyên tử:** Tất cả thay đổi của request có được commit cùng nhau không? Nếu qua nhiều store, phương án phối hợp là gì?
7. **Bằng chứng kết quả:** Có phân biệt record không tồn tại, sai version, không có quyền và timeout sau commit hay không?

Sơ đồ minh họa:

```mermaid
flowchart TD
    A[Nhận request PATCH] --> B[Kiểm tra quyền và tenant]
    B --> C[Phân tích KEEP SET REMOVE]
    C --> D[Validate và whitelist field]
    D --> E[Kiểm tra phiên bản hoặc điều kiện]
    E --> F[Thao tác cập nhật nguyên tử]
    F --> G{Ghi được xác nhận?}
    G -->|Có| H[Trả representation hoặc version mới]
    G -->|Xung đột| I[409 hoặc 412 và hướng xử lý]
    G -->|Timeout| J[Kiểm tra requestId và trạng thái thực]
```

## 4. Bẫy mất dữ liệu thường gặp

### 4.1. Read-modify-replace với DTO không đầy đủ

```text
Client A đọc:  {name=Lan, city=Hà Nội, points=350, version=7}
Client B sửa:  points=400 và commit
Client A gửi: {name=Mai, city=Hà Nội, points=350}
Backend replace toàn bộ record
Kết quả:       points=350  (mất cập nhật của B)
```

Đây là lỗi **lost update**. Dùng thao tác cập nhật đúng field hoặc kiểm tra version trong cùng lệnh ghi. Chỉ đọc `version` trước rồi ghi riêng vẫn có cửa sổ cạnh tranh; điều kiện version phải được thực thi **trong storage**.

### 4.2. Thay cả object cha khi chỉ muốn sửa một trường con

```json
{
  "profile": {
    "city": "Đà Nẵng"
  }
}
```

Nếu code MongoDB gọi `$set: {profile: {city: "Đà Nẵng"}}`, các field còn lại của `profile` sẽ bị thay thế theo object mới. Muốn chỉ sửa `city`, phải cập nhật **`profile.city`**. Tương tự, gán một map thuộc tính mới trong Neo4j hoặc `SET` nguyên key Redis có thể xóa những phần không nằm trong payload.

### 4.3. Gán giá trị mặc định do DTO tự sinh

Một số mapper biến trường thiếu thành `null`, `0` hoặc `false` khi deserialize vào DTO; nếu dùng DTO để replace, dữ liệu cũ bị ghi đè. Với PATCH, parser phải giữ được **sự có mặt của từng field trong request**, hoặc dùng kiểu biểu diễn ba trạng thái; không thể chỉ nhìn vào giá trị Java sau khi bind rồi đoán client có gửi trường đó hay không.

### 4.4. Chạy lệnh cập nhật thiếu filter

Thao tác bulk update thiếu điều kiện tenant/ID hoặc không kiểm soát số bản ghi phù hợp có thể đổi hàng nghìn tài khoản. Với migration hoặc admin tool, cần dry run, thống kê matched/modified, giới hạn phạm vi, log audit và cơ chế rollback/bù trừ. Không lấy dữ liệu do client gửi để tạo trực tiếp toán tử cập nhật như `$set`, `$unset`, `REMOVE` hay tên key mà không whitelist.

## 5. MongoDB: cập nhật field/path, tránh thay cả document

MongoDB là document store, có thao tác nguyên tử **trong một document** với các toán tử cập nhật chuyên biệt.

| Mục tiêu | Toán tử | Lưu ý |
| --- | --- | --- |
| Thêm field chưa có hoặc đổi giá trị | `$set` | Ghi theo **dotted path** để tránh thay object cha |
| Bỏ field | `$unset` | Khác với `$set: {field: null}`, vì null vẫn là giá trị BSON có mặt |
| Tăng số đếm | `$inc` | Nguyên tử trong một document; cần xác định kiểu và miền số |
| Đổi tên field | `$rename` | Cần cẩn trọng nếu field đích đã tồn tại; thường migration nhiều bước an toàn hơn |
| Thao tác phần tử mảng | `$push`, `$pull`, `$addToSet`, array filters | `$unset` vào vị trí trong mảng có thể thay phần tử bằng null, không rút ngắn mảng |
| Thay toàn document | `replaceOne` | Field vắng mặt bị loại khỏi document thay thế; phải dùng có chủ đích |

### 5.1. Java Sync Driver: chỉ thay field được giao và tăng version

Giả sử tài khoản có `version: 7`, request muốn đổi thành phố và bỏ ảnh đại diện:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import org.bson.Document;
import org.bson.conversions.Bson;

MongoCollection<Document> users = database.getCollection("users");

Bson selector = Filters.and(
    Filters.eq("_id", userId),
    Filters.eq("tenantId", tenantId),
    Filters.eq("version", expectedVersion)
);

Bson update = Updates.combine(
    Updates.set("profile.city", "Đà Nẵng"),
    Updates.unset("profile.avatarUrl"),
    Updates.inc("version", 1)
);

UpdateResult result = users.updateOne(selector, update);

if (result.getMatchedCount() == 0) {
    // Không thể kết luận ngay là 404 hay 409:
    // có thể không tồn tại, khác tenant hoặc version đã đổi.
    throw new IllegalStateException("Not found or version conflict");
}
```

Các field `email`, `displayName`, `loyaltyPoints` và những phần khác của `profile` được giữ nguyên. `$inc` trên `version` trong cùng lệnh giúp tránh hai client cùng ghi thành công từ version 7. Muốn phân biệt “không tồn tại” và “xung đột”, phải đọc lại một cách **có kiểm soát quyền** và chấp nhận dữ liệu có thể tiếp tục đổi.

Nếu client gửi field cần xóa dưới dạng `null` theo quy ước Merge Patch, backend chuyển thành `Updates.unset`, **không** gọi `Updates.set("profile.avatarUrl", null)` trừ khi thực sự muốn giữ field với BSON null.

### 5.2. Quy tắc dùng nested path và mảng

- `$set: {"profile.city": "Đà Nẵng"}` chỉ thay path con; `$set: {"profile": {"city": "Đà Nẵng"}}` thay toàn object `profile`.
- Với phần tử mảng, xác định bằng ID phần tử ổn định và `arrayFilters` khi cần; cập nhật theo chỉ số mảng dễ nhầm khi có thao tác thêm/xóa đồng thời.
- `$pull` xóa phần tử mảng theo điều kiện, khác `$unset` vào một vị trí. Trước khi thay mảng bằng một danh sách mới, xác định đó có phải hành động replace toàn bộ của người dùng hay không.
- `upsert: true` có thể tạo bản ghi mới nếu không khớp filter. Đối với thao tác chỉnh sửa bản ghi phải tồn tại, thường **không** bật upsert.
- Nếu thay nhiều document có bất biến phụ thuộc nhau, xem xét transaction MongoDB; thao tác nguyên tử một document không tự bảo đảm invariant giữa nhiều document.

## 6. Redis: Hash field, key-value và cập nhật nguyên tử

Redis thường lưu dữ liệu ứng dụng bằng **String**, **Hash**, Sorted Set hoặc cấu trúc/module khác. Tên “field” chủ yếu có ý nghĩa trực tiếp với **Redis Hash**; một key String chứa JSON là cả một blob và `SET` sẽ thay toàn bộ giá trị.

| Trường hợp | Thao tác Redis | Điều cần xét |
| --- | --- | --- |
| Đặt/thay field trong hash | `HSET key field value` | Giữ các field hash khác |
| Xóa field hash | `HDEL key field` | Không xóa toàn key trừ khi hash không còn field |
| Đọc một field | `HGET key field` | `nil` có thể nghĩa là không tồn tại; phải định nghĩa null ở application layer |
| Thay giá trị key String | `SET key value` | Thay toàn nội dung key; mặc định có thể làm mất TTL hiện hữu nếu không dùng tùy chọn phù hợp |
| Xóa key | `DEL key` | Xóa toàn record, có thể ảnh hưởng dữ liệu không muốn xóa |
| Đặt TTL | `EXPIRE` hoặc tùy chọn TTL phù hợp | Hết hạn có thể làm biến mất cả key, không riêng một field trong Hash cơ bản |

### 6.1. Cập nhật Hash đúng phạm vi

```redis
HSET user:t-01:u-42 displayName "Lan" city "Hà Nội" points 350 version 7

HSET user:t-01:u-42 city "Đà Nẵng"
HDEL user:t-01:u-42 avatarUrl

HGETALL user:t-01:u-42
```

`HSET` vào một field không làm mất các field khác của Hash. Tuy nhiên, hai lệnh `HSET` rồi `HDEL` riêng biệt có thể bị xen ngang bởi request khác. Nếu cần một lần kiểm tra version và một nhóm thay đổi nguyên tử, dùng Lua script hoặc chiến lược optimistic concurrency có `WATCH`/`MULTI`/`EXEC`.

### 6.2. Java với Lettuce và script kiểm soát version

Một script ví dụ kiểm tra `version` rồi chỉ đổi một field được allowlist:

```java
import io.lettuce.core.ScriptOutputType;

String script = """
    local key = KEYS[1]
    local action = ARGV[2]
    local field = ARGV[3]
    local value = ARGV[4]

    if field ~= 'city' and field ~= 'avatarUrl' then
        return -2
    end
    if action ~= 'set' and action ~= 'delete' then
        return -2
    end
    if redis.call('EXISTS', key) == 0 then
        return -1
    end

    local currentText = redis.call('HGET', key, 'version')
    if currentText == false or currentText ~= ARGV[1] then
        return 0
    end
    local current = tonumber(currentText)
    if current == nil or current < 0
        or current >= 9007199254740991
        or current ~= math.floor(current) then
        return -3
    end

    if action == 'set' then
        redis.call('HSET', key, field, value)
    else
        redis.call('HDEL', key, field)
    end
    redis.call('HINCRBY', key, 'version', 1)
    return 1
    """;

String key = "user:t-01:u-42";
Long result = connection.sync().eval(
    script,
    ScriptOutputType.INTEGER,
    new String[] {key},
    "7",
    "set",
    "city",
    "Đà Nẵng"
);

if (result == -1L) {
    throw new IllegalStateException("User does not exist");
}
if (result == 0L) {
    throw new IllegalStateException("Version conflict");
}
if (result == -3L) {
    throw new IllegalStateException("Version out of supported range");
}
if (result != 1L) {
    throw new IllegalArgumentException("Invalid patch");
}
```

`connection` là kết nối Lettuce đã được quản lý. `version` phải được khởi tạo bằng số nguyên không âm dạng chuỗi thập phân chuẩn; script so sánh chuỗi trước và giới hạn version dưới ngưỡng `2^53 - 1` để tránh mất độ chính xác số nguyên của Lua khi tăng version. **Script chạy không bị xen ngang bởi lệnh Redis khác, nhưng Redis Lua không có rollback toàn bộ khi lỗi runtime xảy ra sau một lệnh ghi.** Vì vậy, sản phẩm thực tế cần validate trước khi ghi, kiểm soát overflow của version, giới hạn kích thước chuỗi và thử các đường lỗi. Script thực tế cũng cần kiểm tra field-level permission từ API, không tin trường do client truyền trực tiếp.

**Lưu ý về failover:** Atomicity khi script chạy và durability sau khi primary gặp sự cố là hai cam kết riêng. Nếu response bị mất sau khi script hoàn tất, retry với `expectedVersion` cũ sẽ nhận conflict; ứng dụng nên đọc lại và so sánh kết quả theo `requestId`, không tự khẳng định ghi chưa xảy ra.

### 6.3. Hash, JSON blob và Redis Cluster

- Lưu nguyên đối tượng JSON vào Redis String rồi dùng `SET` mỗi lần sửa là **replace toàn bộ**. Muốn merge an toàn, cần đọc–sửa–ghi có bảo vệ đồng thời hoặc dùng cấu trúc/module được thiết kế hỗ trợ cập nhật path.
- RedisJSON (nếu cài đặt) có các thao tác path riêng, **không phải** một phần mặc định của Redis Hash/String. Cần kiểm tra semantics tại phiên bản/module thực tế.
- Redis Cluster yêu cầu thao tác nhiều key tuân thủ cùng hash slot theo quy tắc lệnh; ví dụ trên chỉ dùng **một key**.
- TTL cơ bản áp dụng cho key Hash; xóa một field bằng `HDEL` không có nghĩa chỉ field đó hết hạn. Nếu nghiệp vụ cần TTL từng field, phải chọn cấu trúc/tính năng phù hợp phiên bản và cấu hình, không suy đoán từ TTL của key.

## 7. Cassandra: cập nhật cột, UNSET và tombstone

Cassandra dùng schema CQL. “Thêm một trường” có thể nghĩa là **thêm cột vào bảng** (schema migration) hoặc **ghi giá trị của cột đã tồn tại cho một row**. Không được đánh đồng hai hành động này.

| Nhu cầu | Hướng thực hiện | Tác động và giới hạn |
| --- | --- | --- |
| Bổ sung cột cho dữ liệu mới | `ALTER TABLE ... ADD column type` | Thay schema, cần kiểm tra tương thích và triển khai migration |
| Đặt giá trị một cột thường | `UPDATE table SET col = ? WHERE ...` | Chỉ ghi cột được chỉ định; yêu cầu khóa đúng |
| Bỏ giá trị một cột | `DELETE col FROM table WHERE ...` hoặc ghi null có chủ đích | Có thể tạo tombstone; tác động đến đọc/compaction |
| Bỏ qua một binding trong statement | Driver `UNSET` | **Không viết** cột tương ứng; khác với ghi null |
| Xóa toàn row/partition | `DELETE FROM table WHERE ...` | Khác xóa một cột, cần điều kiện khóa phù hợp |
| Thay đổi tập cột trong schema | Migration có kế hoạch | Không tự tạo cột mới bằng cách bind field không tồn tại |

### 7.1. Lệnh UPDATE chỉ ghi các cột được nêu

Giả sử có bảng:

```sql
CREATE TABLE customer_by_id (
    tenant_id text,
    customer_id text,
    display_name text,
    avatar_url text,
    version bigint,
    PRIMARY KEY ((tenant_id), customer_id)
);
```

Đổi tên hiển thị mà không động vào `avatar_url`:

```sql
UPDATE customer_by_id
SET display_name = 'Mai'
WHERE tenant_id = 't-01'
  AND customer_id = 'u-42';
```

Cassandra là mô hình ghi theo cột và có semantics khác SQL row transaction. Không cần gán lại `avatar_url` chỉ để giữ giá trị; ghi lại toàn bộ bản ghi có thể gây mất thay đổi đồng thời, tạo timestamp/cell mới không cần thiết hoặc làm thay đổi TTL.

### 7.2. Java Driver 4: điều kiện phiên bản bằng LWT

Khi cần phát hiện hai client cập nhật cùng một hồ sơ, ví dụ:

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

PreparedStatement updateName = session.prepare(
    "UPDATE customer_by_id " +
    "SET display_name = ?, version = ? " +
    "WHERE tenant_id = ? AND customer_id = ? " +
    "IF version = ?"
);

long oldVersion = 7L;
Row casResult = session.execute(
    updateName.bind(
        "Mai", oldVersion + 1,
        "t-01", "u-42", oldVersion
    )
).one();

boolean applied = casResult != null
    && casResult.getBoolean("[applied]");

if (!applied) {
    // Kiểm tra không tồn tại hoặc version mismatch;
    // không ghi đè dữ liệu vừa được client khác cập nhật.
}
```

`session` là `CqlSession` đã khởi tạo. `IF version = ?` sử dụng **lightweight transaction (LWT)** có chi phí cao hơn một ghi thông thường; cần đo latency/throughput và xét topology, consistency level, serial consistency. Bảng phải được thiết kế với partition/clustering key đáp ứng thao tác; LWT không tạo transaction nguyên tử nhiều partition theo kiểu RDBMS.

### 7.3. Missing binding, NULL và DELETE

Trong Java Driver, khi một tham số của statement **được UNSET**, server sẽ không áp dụng ghi cho cột được bind vào tham số đó. Khi **bind null** cho một cột thường trong update hoặc dùng `DELETE col`, Cassandra biểu diễn việc xóa bằng **tombstone**. Tombstone là một phần cơ chế nhất quán/replication, có chi phí đọc, lưu trữ và compaction; cần thiết kế quy trình xóa hàng loạt thận trọng.

Giả sử cần xóa ảnh và nâng version cùng một conditional write:

```sql
UPDATE customer_by_id
SET avatar_url = null,
    version = 8
WHERE tenant_id = 't-01'
  AND customer_id = 'u-42'
IF version = 7;
```

Lệnh trên mô tả **xóa giá trị** cột, không phải xóa cột khỏi schema. Đừng dùng null để biểu diễn “client không gửi field này”. Trường không có trong PATCH phải được bỏ qua ở tầng xây statement/binding, tránh tạo tombstone ngoài ý muốn.

**TTL cũng là một cách dữ liệu biến mất:** Nếu ghi giá trị có TTL, ô dữ liệu sẽ hết hạn theo cơ chế của Cassandra. Khi cập nhật lại field hoặc dùng tùy chọn TTL khác, phải kiểm tra thời điểm hết hạn thực tế; không xem “update một cột” là một bản sao nguyên vẹn của row.

### 7.4. Xóa field trong migration Cassandra

Trình tự an toàn thường là: cập nhật ứng dụng để không đọc cột cũ → backfill/chuyển dữ liệu cần giữ → ngừng ghi cột cũ → đánh giá truy vấn phụ thuộc → chỉ sau đó xem xét xóa cột/schema. Việc chạy `ALTER TABLE DROP` có ràng buộc và giới hạn riêng theo phiên bản Cassandra; cần nghiên cứu chiến lược migration và backup trước khi thực hiện với dữ liệu thực.

## 8. Neo4j: SET, REMOVE và bảo toàn property trên node

Neo4j biểu diễn dữ liệu qua node, relationship và **properties**. Các phép gán một property có semantics khác với thay cả tập properties.

| Cypher | Ý nghĩa |
| --- | --- |
| `SET n.city = 'Đà Nẵng'` | Chỉ đặt property `city` |
| `REMOVE n.avatarUrl` | Xóa property `avatarUrl` |
| `SET n.avatarUrl = null` | Xóa property theo semantics Neo4j: property không lưu được null như giá trị tồn tại |
| `SET n += $patch` | Cộng/ghi đè các property có trong map; property khác giữ nguyên; giá trị null trong map có thể xóa property |
| `SET n = $properties` | Thay toàn bộ tập property của node bằng map mới; property không có trong map bị xóa |
| `DELETE n` / `DETACH DELETE n` | Xóa node, không phải một property; cần xem ràng buộc quan hệ |

### 8.1. Java Neo4j Driver: thay một property theo version

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

String cypher = """
    MATCH (u:User {tenantId: $tenantId, id: $userId})
    WHERE u.version = $expectedVersion
    SET u.city = $city,
        u.version = u.version + 1
    RETURN u.version AS newVersion
    """;

try (Session neoSession = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {

    Long newVersion = neoSession.executeWrite(tx -> {
        var records = tx.run(cypher, Map.of(
            "tenantId", "t-01",
            "userId", "u-42",
            "expectedVersion", 7L,
            "city", "Đà Nẵng"
        )).list();

        if (records.isEmpty()) {
            return null; // Bản ghi không khớp hoặc bị xung đột version.
        }
        return records.get(0).get("newVersion").asLong();
    });

    if (newVersion == null) {
        throw new IllegalStateException("Not found or version conflict");
    }
}
```

`neo4jDriver` được khởi tạo trước, dùng lại trong ứng dụng. `MATCH` yêu cầu node đã tồn tại; `MERGE` có thể tạo node mới nên chỉ dùng khi thực sự muốn upsert theo ràng buộc phù hợp. Nên có constraint bảo đảm định danh duy nhất trong phạm vi được thiết kế, bởi nếu `MATCH` khớp nhiều node thì một statement có thể sửa nhiều node.

**Khi cần xóa property:** Thay `SET u.city = $city` thành `REMOVE u.city` trong một transaction, vẫn tăng version. Nếu `$city = null` trong lệnh `SET`, Neo4j xóa property; ứng dụng nên dùng lệnh/ý nghĩa REMOVE rõ ràng thay vì vô tình xóa khi mapper tạo null.

### 8.2. Thay toàn map là thao tác khác

```cypher
MATCH (u:User {id: $id})
SET u += {city: 'Đà Nẵng'}
RETURN u
```

Lệnh trên chỉ thêm/đổi `city`. Trong khi đó:

```cypher
MATCH (u:User {id: $id})
SET u = {city: 'Đà Nẵng'}
RETURN u
```

Lệnh thứ hai **loại bỏ tất cả properties khác**, kể cả `id`, nếu không có ràng buộc nào chặn thao tác. Không triển khai API PATCH bằng `SET n = $payload`. Với relationship properties, dùng các quy tắc tương tự nhưng còn phải xác định chính xác cạnh nào được thay đổi.

## 9. So sánh thao tác từng store

| Mục tiêu | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Thêm/đổi một field hiện có | `$set` path | `HSET` hash field | `UPDATE SET col=?` | `SET n.field=value` |
| Xóa field | `$unset` | `HDEL` | `DELETE col` hoặc ghi null (tombstone) | `REMOVE n.field` hoặc gán null |
| Không đổi field không gửi | Không tạo operator cho field | Không gọi lệnh với field đó | Không ghi cột hoặc dùng UNSET binding phù hợp | Không đưa property vào `SET`/map |
| Nguy cơ ghi đè cả record | `replaceOne`, `$set` object cha | `SET` toàn key, ghi JSON blob | Tạo statement ghi lại mọi cột từ DTO | `SET n = $properties` |
| Cạnh tranh đồng thời | Conditional filter + version hoặc transaction | Lua/WATCH/MULTI | LWT `IF ...` nếu cần CAS | Transaction + version condition |
| Xóa nhiều giá trị | `$unset`/transaction, schema migration | `HDEL`/`DEL` có chọn lọc | Tombstone/DELETE ảnh hưởng hiệu năng | REMOVE/SET null, quan hệ cần riêng |
| Đường tiến hóa schema | Schema linh hoạt nhưng cần validation/migration | Quy ước key/hash, serialization version | Schema CQL cần migration | Property linh hoạt, constraints/index |

Không có một toán tử “update field” chung có semantics giống hệt trên cả bốn kho. Tầng Java nên tạo một **lệnh domain** như `ChangeDisplayName` hoặc `RemoveAvatar` rồi dịch sang thao tác native của store, kèm validation và concurrency control.

## 10. Thiết kế xử lý PATCH trong Java

### 10.1. Giữ được sự khác nhau giữa missing và null

Giả sử API chọn contract: `displayName` bắt buộc, không được xóa; `avatarUrl` tùy chọn, và JSON `null` nghĩa là yêu cầu xóa. Dùng Jackson `JsonNode` để kiểm tra **sự hiện diện** trước khi đọc giá trị:

```java
import com.fasterxml.jackson.databind.JsonNode;
import java.util.Iterator;
import java.util.Set;

enum ChangeKind { KEEP, SET, REMOVE }
record FieldChange(ChangeKind kind, String value) {}

static FieldChange readTextPatch(
    JsonNode root, String field, boolean nullable
) {
    if (!root.has(field)) {
        return new FieldChange(ChangeKind.KEEP, null);
    }

    JsonNode node = root.get(field);
    if (node.isNull()) {
        if (!nullable) {
            throw new IllegalArgumentException(
                "Field cannot be removed: " + field
            );
        }
        return new FieldChange(ChangeKind.REMOVE, null);
    }
    if (!node.isTextual()) {
        throw new IllegalArgumentException(
            "Field must be a string: " + field
        );
    }
    return new FieldChange(ChangeKind.SET, node.textValue());
}

static void validateKeys(JsonNode patch) {
    if (!patch.isObject()) {
        throw new IllegalArgumentException("Expected JSON object");
    }
    Set<String> allowed = Set.of("displayName", "avatarUrl");
    Iterator<String> names = patch.fieldNames();
    while (names.hasNext()) {
        String name = names.next();
        if (!allowed.contains(name)) {
            throw new IllegalArgumentException(
                "Unsupported field: " + name
            );
        }
    }
}

// Sau khi validateKeys(patch):
// FieldChange name = readTextPatch(patch, "displayName", false);
// FieldChange avatar = readTextPatch(patch, "avatarUrl", true);
```

Đối với Merge Patch lồng nhau, parser cần xử lý cây theo semantics merge đệ quy; ví dụ trên là **API PATCH phẳng có quy ước rõ ràng**, không phải một implementation đầy đủ của RFC 7396. Sau parse vẫn phải validate chuỗi rỗng, độ dài URL/tên, quyền và version trước khi gọi driver.

Với dữ liệu kiểu boolean hoặc số, không dùng `if (value)` làm điều kiện “có gửi không”: `false` và `0` là các giá trị có ý nghĩa và phải được SET khi client thực sự gửi.

### 10.2. Chuyển domain command thành thao tác lưu trữ

Một luồng xử lý nên giữ nguyên ý định:

```mermaid
sequenceDiagram
    participant C as Client
    participant A as Java API
    participant D as NoSQL store
    C->>A: PATCH + expectedVersion + requestId
    A->>A: Parse KEEP/SET/REMOVE và whitelist
    A->>A: Validate quyền, kiểu và invariant
    A->>D: Update có điều kiện trên ID, tenant và version
    alt cập nhật thành công
        D-->>A: version mới
        A-->>C: 200/204, ETag mới
    else version sai
        D-->>A: không khớp điều kiện
        A-->>C: 409/412 theo hợp đồng
    else timeout sau khi gửi
        A->>D: Tra requestId/trạng thái
        A-->>C: kết quả đã xác minh hoặc trạng thái chưa rõ
    end
```

Ứng dụng nên kiểm tra `expectedVersion`/ETag hoặc một điều kiện được thiết kế phù hợp. Một request đổi nhiều field của cùng document/hash/node cần **cùng một lần cập nhật có điều kiện** nếu contract cam kết atomicity; không tách thành nhiều lệnh độc lập rồi báo thành công khi lệnh cuối chạy.

### 10.3. Idempotency và timeout

Nếu database commit thành công nhưng phản hồi bị mất trên mạng, Java có thể nhận timeout và retry. Đọc lại version giúp biết có thay đổi, nhưng **không đủ để chứng minh request nào đã thay đổi** nếu có nhiều client đồng thời. Với thao tác quan trọng, gắn `requestId` hoặc `operationId` vào bản ghi/audit log hoặc cơ chế deduplication bền vững trong cùng phạm vi giao dịch khi có thể.

- Với lệnh `SET field = constant`, gửi lại có thể ít tác dụng phụ về giá trị nhưng vẫn có thể tăng version, kích hoạt event và ghi timestamp thêm lần nữa.
- Với `$inc`/`HINCRBY`, retry không có idempotency có thể **cộng hai lần**.
- Với REMOVE, retry phải phân biệt trường đã xóa bởi chính request trước với trường vốn đã thiếu; hành vi khi xóa trường vắng mặt cần quy định.
- Retry lỗi tạm thời có giới hạn với backoff, giữ deadline toàn request; lỗi schema, permission, validation và version conflict không tự được giải quyết bằng retry vô hạn.

## 11. Thêm, đổi tên và xóa field khi triển khai nhiều phiên bản

Thao tác thay cấu trúc dữ liệu có thể diễn ra trong môi trường nhiều instance Java và nhiều client còn chạy code cũ. Với field `displayName` chuyển sang `preferredName`, quy trình **expand → migrate → contract** giúp giảm nguy cơ mất dữ liệu:

1. **Expand:** Thêm khả năng đọc field mới; xác định fallback sang field cũ khi chưa được migrate. Với Cassandra, chạy schema migration thêm cột trước khi code mới ghi.
2. **Chuyển luồng ghi:** Ghi field mới, và nếu cần duy trì client cũ thì dual-write có thời hạn cùng kiểm soát consistency; không để hai field cùng là nguồn sự thật lâu dài.
3. **Backfill:** Di chuyển dữ liệu cũ theo từng batch nhỏ, chỉ điền trường mới khi chưa tồn tại hoặc theo version/timestamp; không ghi đè các thay đổi mới của người dùng.
4. **Verify:** Đối soát số bản ghi, so sánh giá trị, thống kê lỗi, theo dõi client cũ còn đọc field cũ hay không.
5. **Contract:** Sau khi mọi consumer đã chuyển và có kế hoạch restore/rollback, ngừng ghi/xóa field cũ có kiểm soát. Cân nhắc ảnh hưởng index, TTL, tombstone và ứng dụng phân tích.

Ví dụ dữ liệu trong quá trình migrate:

```json
{
  "id": "u-42",
  "displayName": "Lan",
  "preferredName": "Lan",
  "schemaVersion": 2
}
```

Nếu người dùng đổi tên thành “Mai” trong khi backfill đang chạy, chương trình backfill cũ không được ghi lại “Lan” lên `preferredName`. Cần điều kiện “chỉ điền nếu chưa có” hoặc kiểm tra version trong cùng thao tác, rồi có vòng đối soát. Tránh migration theo cách `read old → replace entire record`.

### 11.1. Khác biệt giữa “xóa khỏi API” và “xóa dữ liệu”

Loại bỏ field khỏi response API chưa đồng nghĩa đã xóa field vật lý trong database. Yêu cầu xóa dữ liệu cá nhân cần kiểm tra bản lưu chính, bản sao, cache, event log, backup, hệ tìm kiếm và vòng đời retention theo chính sách; một lệnh `$unset` hoặc `HDEL` chỉ tác động tới một nơi. Cần phân biệt **ẩn khỏi giao diện**, **soft delete**, **xóa field trong schema** và **xóa dữ liệu khỏi toàn hệ thống**.

## 12. Quan sát và kiểm thử khả năng giữ nguyên dữ liệu

Trước và sau PATCH, nên đo cả **những field phải đổi** và **những field phải được giữ nguyên**.

| Trường hợp kiểm thử | Cách dựng tình huống | Kết quả chấp nhận |
| --- | --- | --- |
| Chỉ đổi field A | Gửi PATCH `city`, record có `email`/`points`/`avatarUrl` | `city` đổi; các field khác giữ nguyên |
| Thêm field mới | Gửi `avatarUrl` khi record chưa có | Field xuất hiện, không mất dữ liệu cũ |
| Xóa trường tùy chọn | Gửi explicit REMOVE/null theo contract | Đúng trường biến mất; không xóa object cha |
| Thiếu trường trong request | Bỏ `displayName` khỏi PATCH | Không ghi `null` hay string rỗng vào database |
| Giá trị đặc biệt | Đặt `false`, `0`, `""` theo các field hợp lệ | Không nhầm thành missing; validation theo nghiệp vụ |
| JSON lồng nhau | Chỉ sửa `profile.city` | `profile.avatarUrl` và các key sibling không bị xóa |
| Mảng | Xóa một phần tử theo ID | Không thay sai phần tử do vị trí mảng đổi |
| Cạnh tranh sửa hai field | Hai client sửa khác field gần như cùng lúc | Hợp đồng version/merge rõ ràng, không lost update |
| Cạnh tranh sửa cùng field | Cả hai dùng version 7 | Không có hai cập nhật thành công nếu contract dùng CAS |
| Không có ID hoặc sai tenant | ID tồn tại ở tenant khác | Không cập nhật dữ liệu khác tenant; không tiết lộ quá nhiều |
| Unknown field | Client cố sửa `role` hoặc `tenantId` | Request bị từ chối; không có thay đổi |
| Timeout sau commit | Cắt response sau update | Retry/reconcile không nhân đôi số đếm hay event |
| TTL/tombstone | Redis key có TTL; Cassandra column có TTL | Update không làm biến mất/duy trì ngoài ý muốn các phần dữ liệu |
| Migration đồng thời | Backfill chạy khi client sửa field mới | Backfill không ghi đè dữ liệu mới |
| Bulk migration | Chạy trên subset tenant | Đúng số record được cập nhật; có log và kế hoạch phục hồi |

Trong log/metrics, ghi `operationId`, tenant theo dạng phù hợp chính sách, tên trường được phép, loại thao tác, version trước/sau, matched/modified count, lỗi và thời gian. Không log các giá trị nhạy cảm của field, token hoặc mật khẩu. Tận dụng chỉ số query/tombstone/latency để phát hiện tác động sau khi triển khai.

## 13. Bài tập thực hành: cập nhật hồ sơ khách hàng

**Bối cảnh:** Ứng dụng Java quản lý hồ sơ khách hàng, cache và graph liên hệ. Nguồn hồ sơ chính ở MongoDB, một bản cache ở Redis Hash, lịch sử chỉnh sửa ở Cassandra và node quan hệ ở Neo4j.

Định nghĩa ba lệnh nghiệp vụ:

```text
ChangeDisplayName(userId, newName, expectedVersion, requestId)
SetAvatarUrl(userId, newUrl, expectedVersion, requestId)
RemoveAvatarUrl(userId, expectedVersion, requestId)
```

Yêu cầu:

1. **Hợp đồng dữ liệu:** Xác định field nào được chỉnh sửa, field nào không; xử lý missing, explicit null, chuỗi rỗng và quyền tenant.
2. **MongoDB:** Viết `updateOne` với `$set`/`$unset` theo dotted path, filter `tenantId + _id + version`. Chứng minh cập nhật `profile.city` không làm mất `profile.avatarUrl`.
3. **Redis:** Thiết kế Hash cache và Lua/CAS để chỉnh một field theo version; quyết định có cần invalidate cache sau commit MongoDB hay không. Không giả định hai store commit nguyên tử cùng nhau.
4. **Cassandra:** Lưu lịch sử sự kiện có khóa sự kiện duy nhất hoặc cơ chế idempotency. Nếu cập nhật cột hiện hữu, phân biệt bỏ qua binding với ghi null/tombstone.
5. **Neo4j:** Viết `SET` và `REMOVE` trên đúng node, bảo vệ version/tenant, tránh `SET n = $map` khi chỉ muốn đổi một property.
6. **Thử concurrency:** Hai request đồng thời cùng `expectedVersion` phải cho kết quả theo contract; một request không được âm thầm ghi đè request kia.
7. **Thử timeout:** Mô phỏng mất response sau khi MongoDB commit, sau đó retry cùng `requestId`. Hãy đề xuất cách xác định lệnh đã áp dụng để tránh bắn event hai lần.
8. **Migrate:** Thêm `preferredName` rồi bỏ `displayName` sau khi code cũ hết dùng. Viết từng bước, điều kiện backfill và phương pháp đối soát.

**Hướng đánh giá:** Chỉ gọi `$set`, `HSET` hay `SET` không đủ. Lời giải phải trình bày rõ hợp đồng giữ nguyên/xóa, điều kiện nhận diện record, cách chống lost update, thứ tự đồng bộ cache và phép thử chứng minh các field không liên quan được bảo toàn.

## 14. Checklist trước khi đưa thao tác PATCH vào production

- [ ] Phân biệt KEEP, SET, REMOVE và SET_NULL (nếu cần) từ request trước khi map DTO.
- [ ] Đã xác định rõ semantics `PUT`, Merge Patch, JSON Patch hoặc PATCH tùy biến.
- [ ] Có allowlist field/path, kiểm tra schema, quyền và tenant.
- [ ] Dùng update từng field/path khi nghiệp vụ chỉ thay một phần record; tránh replace toàn bộ ngoài chủ đích.
- [ ] Có điều kiện version/CAS hoặc mô hình giải quyết cạnh tranh đồng thời được nêu rõ.
- [ ] Biết semantics của null/missing trong MongoDB, Redis Hash/String, Cassandra và Neo4j.
- [ ] Kiểm soát arrays/collections, TTL, tombstones, upsert và các side effect khi xóa.
- [ ] Có idempotency, requestId và xử lý trạng thái ghi chưa rõ khi timeout.
- [ ] Migration thêm/đổi tên/xóa field có kế hoạch tương thích, backfill, verify và khôi phục.
- [ ] Test cả field **phải đổi** lẫn field **phải giữ**, nhiều phiên bản client và cập nhật đồng thời.
- [ ] Theo dõi số record bị ảnh hưởng, lỗi concurrency, hiệu năng, audit và dữ liệu nhạy cảm.

**Tiêu chí hoàn thành:** Một thao tác thêm, thay đổi hoặc xóa trường được coi là thiết kế đúng khi nó **chỉ tác động những field được yêu cầu**, **không làm mất giá trị ở field còn lại**, **giữ được bất biến nghiệp vụ trước cạnh tranh đồng thời**, và **có cách kiểm chứng kết quả, kể cả khi retry, failover hoặc migration**. Với các cơ chế native khác nhau của MongoDB, Redis, Cassandra và Neo4j, ứng dụng Java phải chuyển cùng một ý định nghiệp vụ thành thao tác phù hợp với từng loại lưu trữ.

