# Cập nhật toàn bản ghi hay cập nhật một phần

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **thay thế toàn bản ghi** (*full replacement*) với **cập nhật một phần** (*partial update*) theo ý nghĩa nghiệp vụ và thao tác lưu trữ.
- Xác định chính xác cách xử lý trường bị thiếu, trường có giá trị `null`, giá trị mặc định, danh sách rỗng và thuộc tính do server quản lý.
- Sử dụng các khả năng tương ứng của MongoDB, Redis, Cassandra và Neo4j trong ứng dụng Java, đồng thời nhận diện những khác biệt về tính nguyên tử và xóa dữ liệu.
- Tránh **lost update**, ghi đè trường không liên quan, phát sinh tombstone, cache lỗi thời và lặp tác động khi retry.
- Chọn một chiến lược đọc/ghi và kiểm thử phù hợp với yêu cầu nhất quán, hiệu năng và khả năng mở rộng.

## 1. Hai cách cập nhật cùng một đối tượng

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các kho NoSQL theo mô hình document, key-value, wide-column và graph bằng driver tương ứng với MongoDB, Redis, Cassandra và Neo4j. Cùng một yêu cầu “sửa đơn hàng” có thể được hiện thực rất khác nhau tùy kho lưu trữ và cách thiết kế hợp đồng API.

Giả sử hệ thống lưu đơn hàng:

~~~json
{
  "id": "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
  "tenantId": "shop-a",
  "orderNo": "SO-2026-0117",
  "status": "NEW",
  "note": "Giao trong giờ hành chính",
  "tags": ["priority"],
  "total": "250000.00",
  "version": 7
}
~~~

Người dùng chỉ muốn đổi `status` từ `NEW` thành `CONFIRMED`. Có hai cách biểu đạt:

**Thay thế toàn bản ghi:** gửi một biểu diễn hoàn chỉnh của thực thể, bao gồm cả các trường không thay đổi. Ví dụ:

~~~json
{
  "id": "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
  "tenantId": "shop-a",
  "orderNo": "SO-2026-0117",
  "status": "CONFIRMED",
  "note": "Giao trong giờ hành chính",
  "tags": ["priority"],
  "total": "250000.00",
  "version": 8
}
~~~

**Cập nhật một phần:** chỉ mô tả trường hoặc thao tác cần thay đổi:

~~~json
{
  "status": "CONFIRMED"
}
~~~

Hai payload có thể dẫn đến trạng thái cuối cùng giống nhau khi không có thay đổi đồng thời, nhưng **hợp đồng đầu vào, rủi ro mất dữ liệu và cơ chế thực thi khác nhau**.

| Góc nhìn | Thay thế toàn bản ghi | Cập nhật một phần |
| --- | --- | --- |
| Ý định | Cung cấp trạng thái mới của toàn bộ thực thể/tài nguyên | Chỉ thay đổi các trường hoặc thao tác được chỉ định |
| Trường bỏ qua | Có thể bị loại bỏ hoặc đặt theo quy tắc của thao tác thay thế | Thường giữ nguyên |
| Khối lượng dữ liệu | Có thể phải đọc và gửi nhiều trường hơn | Thường gửi ít dữ liệu hơn |
| Rủi ro ghi đè | Cao nếu dùng bản sao cũ để thay thế | Ít đụng trường khác, nhưng vẫn có thể xung đột cùng trường |
| Mô hình nghiệp vụ | Đồng bộ snapshot, biểu mẫu thay thế | Sửa trạng thái, cập nhật vài thuộc tính, điều chỉnh bộ đếm |
| Cơ chế tương ứng | MongoDB `replaceOne`; Redis `SET` nguyên value; Neo4j thay property map | MongoDB `$set`/`$unset`; Redis `HSET`/`HDEL`; Cassandra update cột; Neo4j `SET +=` |

Điểm quan trọng: **full replacement và partial update là semantics của thao tác, không chỉ là kích thước payload**. Một API gửi toàn bộ JSON nhưng chỉ lấy vài trường để cập nhật vẫn là partial update về mặt nghiệp vụ. Ngược lại, thao tác thay thế toàn bộ có thể phải giữ các thuộc tính hệ thống và ràng buộc bất biến theo chính sách miền.

## 2. Xác định ý nghĩa ở ranh giới API

### 2.1. PUT và PATCH có hợp đồng khác nhau

Trong HTTP, `PUT /orders/{id}` thường mang ngữ nghĩa thay thế trạng thái của tài nguyên đích bằng biểu diễn được gửi, trong phạm vi tài nguyên mà API cho phép thay thế. `PATCH /orders/{id}` gửi một tập thay đổi để áp dụng lên trạng thái hiện tại. Cần mô tả rõ tài nguyên nào được phép sửa và cách hiểu các trường bị bỏ qua.

~~~http
PUT /api/orders/d2c0f959-d9a6-4307-a44e-aa1396d0501c
Content-Type: application/json
If-Match: "7"

{
  "orderNo": "SO-2026-0117",
  "status": "CONFIRMED",
  "note": "Giao trong giờ hành chính",
  "tags": ["priority"]
}
~~~

~~~http
PATCH /api/orders/d2c0f959-d9a6-4307-a44e-aa1396d0501c
Content-Type: application/merge-patch+json
If-Match: "7"

{
  "status": "CONFIRMED"
}
~~~

`If-Match` ở ví dụ diễn đạt **điều kiện phiên bản** theo hợp đồng API; cách sinh ETag và ánh xạ đến `version` trong database do server quyết định. `PUT` có đặc tính **idempotent** về mục đích phương thức HTTP, nhưng điều đó không khiến mọi side effect của ứng dụng trở nên vô hại khi lặp lại. `PATCH` không mặc định idempotent: phụ thuộc các thao tác trong patch.

**Quan trọng:** một request `PUT` không nên được phép thay đổi tùy ý `tenantId`, ID kỹ thuật, tổng tiền đã chốt hoặc các thuộc tính do server quản lý. Thiết kế tài nguyên và whitelist trường được thay thế phải được xác định tường minh.

### 2.2. Trường vắng mặt, `null` và giá trị thật

Giả sử có `note = "Giao trong giờ hành chính"`; chính sách PATCH của API quy định:

| Payload PATCH | Ý nghĩa |
| --- | --- |
| `{}` | Không thay đổi |
| `{"note":null}` | Xóa ghi chú |
| `{"note":""}` | Đặt ghi chú thành chuỗi rỗng, nếu validation cho phép |
| `{"note":"Gọi trước 10 phút"}` | Gán nội dung mới |
| `{"tags":[]}` | Thay danh sách nhãn bằng danh sách rỗng |
| `{"enabled":false}` | Tắt tính năng, không được coi là “thiếu” |
| `{"retryCount":0}` | Đặt bộ đếm bằng 0, không được tự dùng giá trị cũ |

Trong **JSON Merge Patch** (RFC 7396), `null` trên object member có ý nghĩa **xóa member**. Khi cần phân biệt “đặt JSON null” với “xóa member”, có thể chọn **JSON Patch** (RFC 6902):

~~~json
[
  {"op":"replace","path":"/note","value":null},
  {"op":"remove","path":"/tags/0"}
]
~~~

Hai thao tác trên có hiệu ứng khác nhau, với điều kiện đường dẫn hiện diện theo quy định của JSON Patch. Nếu xây API PATCH riêng thay cho một chuẩn, cần công bố rõ quy tắc `null`, missing, array và thứ tự áp dụng thao tác.

**Default thường chỉ được áp khi tạo mới.** Ví dụ `enabled` mặc định `true` lúc tạo đơn không có nghĩa PATCH thiếu `enabled` phải gán lại `true`. Nếu nguồn đã có `enabled=false`, một PATCH đổi `note` phải giữ `false`.

### 2.3. Replace trên snapshot cũ có thể làm mất dữ liệu

Giả sử cả A và B cùng đọc phiên bản 7:

~~~text
             Snapshot version 7
            /                  \
           v                    v
A: đổi note                B: đổi status
           \                    /
            \                  /
   A replace toàn bộ -> version 8
   B replace snapshot cũ -> ghi đè note của A
~~~

Đây là **lost update**. Hai request sửa hai trường khác nhau nhưng B gửi lại toàn bộ bản ghi đọc từ trước khi A cập nhật, vì vậy có thể vô tình khôi phục giá trị `note` cũ.

Partial update giúp tránh ghi đè trường không xuất hiện trong patch, nhưng **không loại bỏ mọi xung đột**. Nếu A và B cùng đổi `status`, request sau vẫn có thể ghi đè request trước. Những bất biến như “đơn đã giao không được quay về NEW” phải được bảo vệ bằng điều kiện cập nhật, version hoặc transaction.

## 3. Thiết kế lệnh cập nhật trong Java

### 3.1. Không để một POJO nullable làm mất ý định PATCH

Kiểu dữ liệu:

~~~java
record PatchOrderRequest(String status, String note) {}
~~~

không tự phân biệt request `{}` với `{"note":null}` nếu cả hai được giải mã thành `note == null`. Không thể biết người gọi muốn **giữ nguyên** hay **xóa** ghi chú.

Một cách biểu diễn có đủ ba trạng thái:

~~~java
enum ChangeKind {
    UNCHANGED, CLEAR, SET
}

record FieldChange<T>(ChangeKind kind, T value) {
    static <T> FieldChange<T> unchanged() {
        return new FieldChange<>(ChangeKind.UNCHANGED, null);
    }

    static <T> FieldChange<T> clear() {
        return new FieldChange<>(ChangeKind.CLEAR, null);
    }

    static <T> FieldChange<T> set(T value) {
        if (value == null) {
            throw new IllegalArgumentException("Use clear for null");
        }
        return new FieldChange<>(ChangeKind.SET, value);
    }
}

record OrderPatch(
        FieldChange<String> status,
        FieldChange<String> note,
        FieldChange<java.util.List<String>> tags) {}
~~~

Ví dụ parse `note` từ Jackson `JsonNode`:

~~~java
import com.fasterxml.jackson.databind.JsonNode;

static FieldChange<String> parseNote(JsonNode payload) {
    if (payload == null || !payload.isObject()) {
        throw new IllegalArgumentException("Object expected");
    }
    JsonNode node = payload.get("note");
    if (node == null) {
        return FieldChange.unchanged();
    }
    if (node.isNull()) {
        return FieldChange.clear();
    }
    if (!node.isTextual()) {
        throw new IllegalArgumentException("note must be a string or null");
    }
    return FieldChange.set(node.textValue());
}
~~~

`JsonNode.get(...) == null` nghĩa là **không có member**; `isNull()` là JSON null tường minh. Chuỗi rỗng vẫn là `SET("")`. `status` là trường bắt buộc nên có thể **cấm CLEAR** trong validation, dù `note` cho phép CLEAR.

### 3.2. Port theo ý định thay vì `save` chung

~~~java
import java.time.Instant;
import java.util.UUID;

record TenantId(String value) {}
record OrderId(UUID value) {}

record OrderSnapshot(
        OrderId id, TenantId tenant,
        String status, String note, long version,
        Instant updatedAt) {}

sealed interface UpdateOutcome
        permits UpdateApplied, UpdateNotMatched {}

record UpdateApplied(long newVersion) implements UpdateOutcome {}
record UpdateNotMatched() implements UpdateOutcome {}

interface OrderCommandPort {
    UpdateOutcome replaceEditableFields(
            TenantId tenant,
            OrderId id,
            long expectedVersion,
            OrderSnapshot replacement);

    UpdateOutcome patch(
            TenantId tenant,
            OrderId id,
            long expectedVersion,
            OrderPatch changes);
}
~~~

Interface trên dùng Java 17 để minh họa. `UpdateNotMatched` cố ý **chưa kết luận** rằng bản ghi không tồn tại, vì kết quả update 0 hàng có thể do sai tenant, sai ID hoặc version đã thay đổi. Application service cần phân loại thành not found, forbidden hoặc conflict theo chính sách bảo mật và hợp đồng API.

Trong thực tế, `replacement` nên là một **DTO chỉ chứa trường được phép thay thế**, không phải bản sao nguyên trạng của mọi trường lưu trữ. Kết quả `UpdateApplied` phản ánh cập nhật thành công theo điều kiện, còn dữ liệu trả về có thể được đọc từ kết quả `findOneAndUpdate` hoặc từ một đường đọc có yêu cầu nhất quán phù hợp.

## 4. MongoDB: `replaceOne` và `updateOne` khác nhau căn bản

MongoDB document thích hợp để minh họa rõ nét nhất sự khác biệt.

### 4.1. `replaceOne`: thay toàn bộ phần document có thể thay

Giả sử document nguồn:

~~~javascript
{
  _id: "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
  tenantId: "shop-a",
  status: "NEW",
  note: "Giao trong giờ hành chính",
  tags: ["priority"],
  version: NumberLong(7)
}
~~~

Thao tác:

~~~javascript
db.orders.replaceOne(
  {
    _id: "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
    tenantId: "shop-a",
    version: NumberLong(7)
  },
  {
    _id: "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
    tenantId: "shop-a",
    status: "CONFIRMED",
    tags: ["priority"],
    version: NumberLong(8)
  }
);
~~~

Sau khi thay thế thành công, document mới **không còn trường `note`**, vì nó không xuất hiện trong replacement. Cần hiểu rõ hành vi trước khi dùng DTO nhận từ client để thay thế. `_id` là bất biến trong MongoDB: không thể đổi `_id` hiện hữu bằng replacement. Các trường nội bộ như `tenantId`, `createdAt`, `version` phải được preserve hoặc tái tạo có kiểm soát.

Thao tác `replaceOne` có thể nhận `upsert:true`, nhưng ví dụ sửa dữ liệu thường nên **không upsert** để tránh tạo thực thể mới ngoài ý muốn khi filter không khớp. Việc thay thế toàn document cũng có thể làm mất field mới do một phiên bản dịch vụ khác bổ sung nếu replacement được dựng từ schema cũ.

### 4.2. `updateOne`: chỉ áp dụng các toán tử được yêu cầu

~~~javascript
db.orders.updateOne(
  {
    _id: "d2c0f959-d9a6-4307-a44e-aa1396d0501c",
    tenantId: "shop-a",
    version: NumberLong(7)
  },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: NumberLong(1) }
  }
);
~~~

`note` và `tags` giữ nguyên vì không nằm trong các toán tử cập nhật. Một số toán tử cần nhận biết:

| Toán tử | Công dụng | Điều cần chú ý |
| --- | --- | --- |
| `$set` | Gán giá trị cho trường/đường dẫn | `$set: {note:null}` **lưu BSON null**, không xóa field |
| `$unset` | Bỏ hẳn trường khỏi document | Khác với gán `null` |
| `$inc` | Tăng/giảm giá trị số | Lặp yêu cầu có thể cộng nhiều lần nếu không có điều kiện idempotent |
| `$addToSet` | Thêm phần tử vào array nếu chưa có phần tử tương đương | Không bảo đảm logic nghiệp vụ phức tạp về thứ tự hoặc so sánh object |
| `$push` | Thêm phần tử vào array | Retry có thể thêm trùng |
| `$pull` | Loại các phần tử khớp điều kiện | Cần rõ điều kiện khi phần tử là document |
| `$setOnInsert` | Gán giá trị khi upsert thực sự insert | Không áp mặc định cho document đã tồn tại |

Một cập nhật **trên một document MongoDB là nguyên tử**. Tuy nhiên, đọc dữ liệu trước rồi gửi update sau không tự động an toàn trước tranh chấp. Cần đưa `version`, trạng thái cũ hoặc điều kiện nghiệp vụ vào **chính filter của thao tác ghi**.

### 4.3. Triển khai PATCH bằng MongoDB Java Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import java.util.ArrayList;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderPatchAdapter {
    private final MongoCollection<Document> orders;

    MongoOrderPatchAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    UpdateResult patch(
            TenantId tenant, OrderId id,
            long expectedVersion, OrderPatch patch) {

        List<Bson> changes = new ArrayList<>();

        if (patch.status().kind() == ChangeKind.CLEAR) {
            throw new IllegalArgumentException("status cannot be cleared");
        }
        if (patch.status().kind() == ChangeKind.SET) {
            changes.add(Updates.set("status", patch.status().value()));
        }
        switch (patch.note().kind()) {
            case CLEAR -> changes.add(Updates.unset("note"));
            case SET -> changes.add(Updates.set("note", patch.note().value()));
            case UNCHANGED -> {}
        }
        switch (patch.tags().kind()) {
            case CLEAR -> changes.add(Updates.set("tags", List.of()));
            case SET -> changes.add(Updates.set("tags", patch.tags().value()));
            case UNCHANGED -> {}
        }
        if (changes.isEmpty()) {
            throw new IllegalArgumentException("Empty patch");
        }

        changes.add(Updates.inc("version", 1L));

        Bson filter = Filters.and(
                Filters.eq("_id", id.value().toString()),
                Filters.eq("tenantId", tenant.value()),
                Filters.eq("version", expectedVersion));
        return orders.updateOne(filter, Updates.combine(changes));
    }
}
~~~

Đoạn mã giả định `_id` là UUID lưu **dạng chuỗi**, `version` là kiểu số nguyên phù hợp và mọi `FieldChange` đã được parse/validation. `UpdateResult.getMatchedCount() == 0` cho biết filter không khớp; không đủ để phân biệt ID không tồn tại, sai tenant hoặc version stale. `getModifiedCount() == 0` cũng không mặc nhiên là lỗi: gán cùng giá trị có thể không đổi nội dung, dù ví dụ này tăng version.

Khi thay thế toàn bản ghi bằng Java, driver cung cấp `replaceOne(filter, replacement)`. Cần xây dựng replacement có **toàn bộ các trường cần bảo tồn**, kiểm soát `_id` bất biến và version mới; không đưa trực tiếp request JSON chưa xác thực vào replacement.

### 4.4. Cập nhật nested document và array

Giả sử:

~~~javascript
{
  shipping: {
    address: "Tầng 2",
    method: "STANDARD"
  }
}
~~~

Hai thao tác khác nhau:

~~~javascript
// Chỉ đổi một trường con; giữ shipping.method.
{ $set: { "shipping.address": "Tầng 3" } }

// Thay toàn bộ object shipping; có thể mất shipping.method.
{ $set: { shipping: { address: "Tầng 3" } } }
~~~

Khi PATCH một array, hãy quyết định có **thay toàn bộ array**, thêm/xóa theo ID phần tử hay cập nhật theo vị trí. Cập nhật dựa trên index của array có thể nhầm phần tử nếu thứ tự thay đổi; có thể dùng điều kiện/array filters khi phù hợp. Không nên coi mọi array là một “map” có thể merge từng phần tự động.

## 5. Redis: `SET` ghi đè value, `HSET` chỉ cập nhật field

Redis hỗ trợ nhiều cấu trúc dữ liệu. Khái niệm “bản ghi” phụ thuộc cách ứng dụng mã hóa dữ liệu.

### 5.1. Redis string chứa JSON: `SET` là thay thế toàn value

~~~redis
SET nra:prod:orders:shop-a:o-117 "{\"status\":\"NEW\",\"note\":\"Giao trong giờ hành chính\"}" EX 600
~~~

Nếu muốn thay đổi riêng `status`, kiểu string không có thao tác mặc định để sửa một trường JSON bất kỳ. Nếu client:

1. `GET` toàn bộ JSON,
2. giải mã và sửa status,
3. `SET` toàn bộ JSON mới,

thì một tác nhân khác có thể thay `note` ở giữa bước 1 và 3, khiến thao tác `SET` sau ghi đè thay đổi của họ. Đây là **read-modify-write race**.

Khi thực sự cần kiểm soát đồng thời cho read-modify-write, có thể dùng `WATCH` + `MULTI`/`EXEC`, Lua hoặc cơ chế phiên bản do ứng dụng quản lý. Với Redis Cluster, các thao tác đa key cần tuân thủ giới hạn hash slot. Cũng có thể chuyển mô hình dữ liệu sang Redis hash hoặc dùng module JSON nếu nhu cầu cập nhật đường dẫn là trọng tâm.

### 5.2. Redis hash: thao tác trường riêng biệt

~~~redis
HSET nra:prod:order-hash:shop-a:o-117 status NEW note "Giao trong giờ hành chính"

# Chỉ ghi status, không ảnh hưởng note.
HSET nra:prod:order-hash:shop-a:o-117 status CONFIRMED

# Xóa field note.
HDEL nra:prod:order-hash:shop-a:o-117 note
~~~

`HSET` một hoặc nhiều trường trong cùng lệnh là thao tác nguyên tử ở Redis cho lệnh đó; nhưng **không có nghĩa nhiều lệnh `HSET`/`HDEL` liên tiếp là một transaction**. Redis hash không có kiểu `null` riêng cho field; xóa field bằng `HDEL` khác với lưu chuỗi `"null"`. Dữ liệu số, boolean hoặc array cần codec/quy ước biểu diễn rõ.

Nếu cần cập nhật JSON ở một đường dẫn cụ thể bằng RedisJSON, có thể dùng lệnh `JSON.SET` với JSONPath được module hỗ trợ. Đó là chức năng của module, cần kiểm tra khả năng và semantics theo phiên bản triển khai; không nhầm với `SET` cơ bản của Redis string.

### 5.3. `SET` không chỉ đổi value: TTL cũng quan trọng

Khi `SET` thay một string key, chính sách TTL có thể bị thay đổi theo tùy chọn lệnh. Chẳng hạn, `SET key value` thông thường **xóa TTL cũ**, trong khi tùy chọn `KEEPTTL` (nếu phiên bản hỗ trợ) giúp giữ TTL hiện tại. Với hash, `HSET` vào một field trên key đã tồn tại thường giữ TTL của key đó; TTL của key vẫn ảnh hưởng toàn bộ hash.

Với cache, cập nhật toàn value có thể chấp nhận được nếu:

- Dữ liệu có **nguồn có thẩm quyền** ở MongoDB/Cassandra/Neo4j.
- Cache có TTL và chiến lược invalidation.
- Khi cache lỗi hoặc hết hạn, ứng dụng đọc lại nguồn.
- Một cache stale không được dùng để quyết định bất biến tài chính hoặc quyền truy cập.

Không xem nhiều Redis key là một bản ghi nguyên tử nếu thiết kế không có cơ chế bảo đảm phù hợp. Cập nhật index phụ, ánh xạ mã đơn và cache nội dung qua nhiều key cần xử lý tính nhất quán riêng.

## 6. Cassandra: cập nhật cột có semantics khác replacement

Cassandra có schema cột và tập trung tối ưu truy cập theo partition key. `INSERT` và `UPDATE` trong CQL thường mang semantics **upsert các giá trị được nêu**, không phải “thay toàn bộ hàng và xóa mọi cột không gửi”.

### 6.1. Ví dụ với một bảng theo ID

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    order_no text,
    status text,
    note text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Ví dụ:

~~~sql
INSERT INTO orders_by_id
    (tenant_id, order_id, order_no, status, note, version)
VALUES (
    'shop-a',
    d2c0f959-d9a6-4307-a44e-aa1396d0501c,
    'SO-2026-0117',
    'NEW',
    'Giao trong giờ hành chính',
    7
);

UPDATE orders_by_id
SET status = 'CONFIRMED'
WHERE tenant_id = 'shop-a'
  AND order_id = d2c0f959-d9a6-4307-a44e-aa1396d0501c;
~~~

Lệnh `UPDATE` chỉ chỉ định `status`, vì vậy không có lý do tự xóa `note`. Nhưng Cassandra không có một lệnh “replace row” thông thường tương đương `MongoDB replaceOne` xóa mọi cột không có trong payload. Muốn **thay thế đầy đủ** phải xác định rõ từng cột cần ghi và từng cột cần xóa, đôi khi phối hợp nhiều thao tác.

### 6.2. Phân biệt UNSET và NULL trong prepared statement

Khi dùng Cassandra Java Driver, một prepared statement có thể nhận **UNSET** ở biến không muốn cập nhật. So sánh:

| Tham số cập nhật cột `note` | Hành vi |
| --- | --- |
| UNSET | Không cập nhật cột `note` |
| NULL | Xóa giá trị cột, sinh tombstone theo semantics CQL |
| `"Gọi trước 10 phút"` | Ghi giá trị mới |
| `""` | Ghi chuỗi rỗng nếu hợp lệ với quy tắc nghiệp vụ |

Không được dùng Java `null` thay cho **UNSET**: trong nhiều API binding, null đại diện cho CQL NULL. Cần gọi đúng API `unset`/builder của phiên bản driver.

Ví dụ đổi `status` và yêu cầu optimistic concurrency với LWT:

~~~sql
UPDATE orders_by_id
SET status = 'CONFIRMED',
    version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = d2c0f959-d9a6-4307-a44e-aa1396d0501c
IF version = 7;
~~~

Kết quả có trường `[applied]` thể hiện điều kiện có đúng tại thời điểm lệnh được xử lý hay không. **`[applied] = false` là kết quả điều kiện không đạt**, khác với timeout/mất kết nối. LWT có chi phí cao hơn ghi thường; không nên dùng mặc định cho mọi cột nếu không có bất biến cần bảo vệ.

### 6.3. Xóa để giả lập replacement có chi phí thực

Trong Cassandra, ghi `NULL` hoặc `DELETE` có thể sinh **tombstone**. Nếu mỗi lần thay thế hàng lại xóa hàng loạt cột vắng mặt, hệ thống có thể tạo lượng lớn tombstone, làm tăng chi phí đọc và compaction. Với dữ liệu có TTL, cột có thể hết hạn và biến mất theo cách khiến hàng được đọc như thiếu dữ liệu.

Một số hệ sử dụng kiểu “snapshot versioned” dưới khóa mới để biểu diễn toàn trạng thái thay vì xóa/sửa hàng cũ; lựa chọn này có chi phí lưu trữ và yêu cầu đọc version mới nhất. Không có một chiến lược thay thế phù hợp cho mọi workload.

**Cần nhớ:** update của Cassandra không tạo ra giao dịch ACID xuyên nhiều partition/bảng theo cách tương đương một transaction đa document của một hệ khác. Khi đồng bộ bảng theo ID, bảng theo mã nghiệp vụ và các projection, phải có quy trình phục hồi, idempotency và đối soát nếu ghi được một phần.

## 7. Neo4j: thay property map khác với bổ sung property

Neo4j quản lý node, relationship và properties. Với một node:

~~~cypher
CREATE (o:Order {
  tenantId: 'shop-a',
  uid: 'o-117',
  status: 'NEW',
  note: 'Giao trong giờ hành chính',
  version: 7
});
~~~

### 7.1. `SET n = map`: thay toàn bộ property map

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $uid})
SET o = {
  tenantId: $tenantId,
  uid: $uid,
  status: 'CONFIRMED',
  version: 8
}
RETURN o;
~~~

`SET o = { ... }` **thay toàn bộ properties trên node**, làm mất `note` vì map mới thiếu nó. Thao tác này **không tự xóa label và relationship** của node, nhưng có thể xóa những thuộc tính quan trọng như `uid`, `tenantId` hoặc timestamps nếu quên thêm vào map. Constraint trên property bắt buộc có thể chặn một số thay đổi không hợp lệ, nhưng không nên dựa vào constraint để bảo vệ mọi field.

### 7.2. `SET n += map`: cập nhật các property đã nêu

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $uid})
SET o += {status: 'CONFIRMED'}
RETURN o;
~~~

`SET o += { ... }` chỉ cập nhật các property trong map; `note` được giữ nguyên. Nếu map chứa property có giá trị `null`, property đó bị xóa khỏi node:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $uid})
SET o += {note: null}
RETURN o;
~~~

Neo4j không lưu property null độc lập như BSON `null`; `SET o.note = null` cũng loại bỏ property. Nếu miền nghiệp vụ cần phân biệt “chưa từng có ghi chú” với “đã chủ động xóa ghi chú”, hãy lưu thêm trạng thái hoặc lịch sử thay đổi.

### 7.3. Cập nhật quan hệ không giống cập nhật property

Đổi `status` hoặc `note` là sửa property. Nhưng “chuyển đơn sang nhân viên phụ trách khác” có thể yêu cầu **xóa quan hệ cũ rồi tạo quan hệ mới**:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
OPTIONAL MATCH (o)-[old:ASSIGNED_TO]->(:Employee)
DELETE old
WITH o
MATCH (e:Employee {tenantId: $tenantId, uid: $newEmployeeId})
MERGE (o)-[:ASSIGNED_TO]->(e)
RETURN o.uid;
~~~

Ví dụ mô tả một chuyển đổi quan hệ, giả định cùng một tenant và chính sách chỉ một nhân viên phụ trách. Cần kiểm soát quyền, constraints/transaction và xử lý trường hợp nhân viên đích không tồn tại hoặc có giao dịch cạnh tranh. `SET o = map` **không xóa quan hệ** chỉ vì map mới không chứa trường “assignee”; đó là hai loại dữ liệu khác nhau.

Với cập nhật đồng thời, cần xác định chính sách version/lock trong transaction của Neo4j và kiểm chứng trên phiên bản driver/database được dùng. Không được mặc định rằng một phép `MATCH` rồi `SET` tách rời đã bảo đảm compare-and-set.

## 8. So sánh nguyên tử, nhất quán và retry giữa bốn kho

| Trường hợp | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Thay toàn biểu diễn | `replaceOne` trên document | `SET` toàn value string | Không có replace-row mặc định xóa cột thiếu | `SET n = map` thay properties |
| Chỉ đổi trường | `$set`, `$unset`, `$inc` | `HSET`, `HDEL`; module JSON nếu có | `UPDATE` cột hoặc `INSERT` các cột được nêu | `SET n += map`, `SET n.prop` |
| Null/xóa | `$set:null` khác `$unset` | `GET` nil khác chuỗi rỗng; `HDEL` xóa field | CQL NULL/xóa sinh tombstone; UNSET bỏ qua cập nhật | Property null đồng nghĩa loại bỏ property |
| Mức nguyên tử thường dùng | Một document | Một lệnh; script/transaction tùy bài toán | Cập nhật theo semantics partition/LWT | Một transaction graph phù hợp |
| Bảo vệ concurrency | Filter version, transaction khi cần | WATCH/MULTI, Lua, version | LWT `IF` hoặc thiết kế điều phối | Transaction, version/lock theo semantics driver |
| Lỗi đáng lưu ý | Duplicate key, matched=0, timeout | Cache miss, mất TTL, race đọc-ghi | `[applied]=false`, tombstones, consistency | Constraint, quan hệ đa trị, transient error |

### 8.1. Partial update không tự giải quyết mọi tranh chấp

Nếu hai request đồng thời sửa **cùng `status`**, cả hai có thể thành công nhưng request đến sau ghi đè request trước. Có hai chiến lược:

- **Optimistic concurrency:** mỗi entity có `version` hoặc ETag; ghi kèm điều kiện `expectedVersion`. Khi version đã đổi, trả xung đột và yêu cầu tải lại.
- **Kiểm tra điều kiện nghiệp vụ tại thời điểm ghi:** ví dụ chỉ `NEW → CONFIRMED` bằng filter status cũ, thao tác điều kiện hoặc transaction đúng cách.

Hai chiến lược có thể kết hợp. Đối với counter, dùng toán tử cộng nguyên tử sẽ tốt hơn đọc số hiện tại, cộng trong Java rồi ghi lại; nhưng phép cộng không tự idempotent trước retry.

### 8.2. Retry sau timeout phải xét kết quả ghi chưa rõ

Với lệnh ghi, timeout có thể xảy ra **sau khi database đã áp dụng thao tác nhưng trước khi client nhận phản hồi**:

~~~text
Java client         Database
     |    WRITE        |
     |---------------->|
     |        COMMIT   |
     |          X  response lost
     |   timeout       |
~~~

Nếu client tiếp tục gửi `$inc: {attempt:1}`, Redis `INCR` hoặc `$push` không có bảo vệ, tác động có thể bị áp dụng **hai lần**. Thay thế cùng một snapshot với ID ổn định thường dễ làm idempotent hơn, nhưng vẫn có thể lỗi nếu version, timestamps hay side effect thay đổi khi chạy lại.

Đối với một command quan trọng, nên:

1. Tạo **idempotency key** có scope theo tenant và loại thao tác.
2. Giữ nguyên ID thực thể giữa các lần thử.
3. Lưu kết quả hoặc trạng thái xử lý đủ bền vững để đối soát sau timeout.
4. Dùng retry có giới hạn, backoff và deadline tổng.
5. Khi chưa biết kết quả, tra lại nguồn có thẩm quyền trước khi phát sinh một tác động không thể đảo ngược.

### 8.3. Không có transaction tự động xuyên nhiều kho

Một thay đổi đơn hàng có thể cần ghi MongoDB, làm mới Redis và phát sự kiện cho một mô hình đọc khác:

~~~mermaid
flowchart TD
    Request[Java command] --> Write[MongoDB: ghi nguồn]
    Write --> Event[Outbox / CDC]
    Event --> Worker[Projection worker]
    Worker --> Cache[Redis: invalidation/cache]
    Worker --> Other[Other read models]
    Client[Java query] --> Cache
    Cache -->|Miss hoặc stale| Write
~~~

Ghi MongoDB thành công không đồng nghĩa Redis đã có giá trị mới. Khi nghiệp vụ cần kết quả **read-after-write** chính xác, phải có chính sách đọc nguồn, phiên bản hóa cache hoặc kiểm tra độ mới. Outbox/CDC và worker idempotent hỗ trợ đồng bộ lại, nhưng các projection thường có độ trễ nhất định.

## 9. Chọn toàn bản ghi hay một phần bằng tiêu chí thực tế

### 9.1. Khi full replacement hợp lý

- Người gọi có **toàn bộ trạng thái hiện hành** và cần đồng bộ một snapshot chuẩn.
- Tài nguyên có số lượng field vừa phải, schema ổn định và hợp đồng “thiếu nghĩa là bỏ” được công bố rõ.
- Có version/ETag để bảo vệ khỏi ghi đè snapshot cũ.
- Có cách bảo toàn các trường ID, tenant, timestamps và server-managed fields.
- Công việc đòi hỏi đồng bộ một cấu hình hoàn chỉnh, không phải thay vài tham số tùy ý.

Ví dụ: lưu một đối tượng **cấu hình hiển thị** do người dùng chỉnh sửa như một snapshot đã được validate đầy đủ.

### 9.2. Khi partial update hợp lý

- Người dùng chỉ sửa một vài trường trong một bản ghi lớn.
- Các trường có quyền sửa độc lập, ví dụ cập nhật `note` không nên đụng `tags` hoặc `total`.
- Cần toán tử chuyên biệt như tăng bộ đếm, thêm phần tử vào set, xóa một field.
- Muốn giảm payload và số trường bị ghi lại.
- Kho lưu trữ hỗ trợ cập nhật trường hiệu quả và có cách bảo vệ bất biến.

Ví dụ: đổi `status`, cập nhật thời điểm xử lý, thêm nhãn hoặc xóa ghi chú.

### 9.3. Điều gì không nên quyết định chỉ dựa vào nhãn PUT/PATCH?

Đừng cho rằng `PUT` luôn an toàn hơn vì idempotent hoặc `PATCH` luôn nhanh hơn vì ít byte. Tốc độ và chi phí phụ thuộc mô hình lưu trữ, index, kích thước document, độ lớn của log, số cột bị xóa, lượng tombstone, contention và mạng. Một số thao tác partial vẫn gây sửa index, write amplification hoặc copy-on-write bên trong engine. Hãy đo trên workload thực tế.

Với dữ liệu yêu cầu audit, cần lưu **ý định thay đổi** và old/new value có kiểm soát. Một event `"statusChanged"` có thể rõ nghĩa hơn việc phát toàn bộ snapshot không phân biệt người dùng thực sự đã sửa trường nào.

## 10. Quy trình thiết kế API và adapter trong Java

Một luồng cập nhật có thể được tổ chức như sau:

~~~mermaid
flowchart LR
    Client[PATCH /orders/id] --> Auth[Auth + tenant]
    Auth --> Parse[Parse presence]
    Parse --> Validate[Validate field + transition]
    Validate --> Port[OrderCommandPort]
    Port --> Adapter[Backend adapter]
    Adapter --> Outcome{Matched?}
    Outcome -->|Có| Event[Audit / Outbox]
    Outcome -->|Không| Resolve[Not found / conflict]
~~~

**Bước 1 – Nhận yêu cầu:** từ token và security context, xác định actor được phép cập nhật đơn nào. Không lấy `tenantId` tự do từ payload rồi tin là đã được cấp quyền.

**Bước 2 – Parse và chuẩn hóa:** giữ presence cho từng field; `null` có ý nghĩa rõ, `false`, `0`, `""`, `[]` không tự biến thành thiếu.

**Bước 3 – Validate:** kiểm tra field nào được sửa, giới hạn kích thước, enum trạng thái, điều kiện chuyển trạng thái và quyền sửa riêng của từng field. Từ chối chỉnh `orderId`, `tenantId`, giá trị tiền đã chốt hoặc thời gian tạo nếu thuộc tính đó do server quản lý.

**Bước 4 – Ghi có điều kiện:** adapter chọn cơ chế phù hợp với kho: `replaceOne`/`updateOne` + filter version; Redis hash/transaction; Cassandra LWT khi cần; Neo4j transaction cùng predicate và ràng buộc phù hợp.

**Bước 5 – Phân loại kết quả:** không nhầm `matchedCount == 0` hoặc `[applied] == false` với lỗi mất kết nối. Khi timeout, xem kết quả có thể chưa rõ.

**Bước 6 – Đồng bộ và quan sát:** ghi sự kiện nghiệp vụ theo cơ chế an toàn, vô hiệu hóa cache và theo dõi độ trễ projection. Nếu ghi thành công nhưng cache update thất bại, cần có khả năng sửa sai.

### 10.1. Mapping lỗi trả về API

| Tình huống | Cách phản hồi thông thường |
| --- | --- |
| Payload PATCH có kiểu sai/đòi sửa field cấm | 400 hoặc 422 tùy hợp đồng |
| Không có bản ghi trong phạm vi được phép | 404 |
| Version/ETag không khớp | 412 với HTTP If-Match; hoặc 409 theo hợp đồng khác |
| Không thể chuyển trạng thái nghiệp vụ | 409 hoặc 422 tùy ý nghĩa |
| Kho dữ liệu timeout hoặc không sẵn sàng | 503/504 phù hợp, có correlation ID |
| Dữ liệu nguồn sai schema | Lỗi hệ thống có phân loại, không giả thành 404 |

Mã lỗi cụ thể phụ thuộc API; điều cần giữ là **phân biệt lỗi validation, xung đột nghiệp vụ và sự cố hạ tầng**. Không trả thẳng stack trace, câu truy vấn hoặc dữ liệu tenant khác ra response.

## 11. Kiểm thử và đo lường

| Tình huống | Kết quả kỳ vọng |
| --- | --- |
| Full replacement thiếu trường tùy chọn | Trường được loại bỏ/chuyển trạng thái theo contract; không mất trường server-managed |
| PATCH thiếu `note` | Giữ `note` cũ |
| PATCH `note:null` | Xóa `note` theo quy ước API |
| PATCH `note:""` | Gán chuỗi rỗng hoặc validation từ chối rõ ràng |
| PATCH `enabled:false` | Giữ giá trị `false`; không áp default `true` |
| PATCH `tags:[]` | Thay array bằng `[]`, không giữ nhãn cũ |
| MongoDB `$set` vào object con | Hiểu rõ khác biệt với dot notation |
| Redis `GET`–`SET` gặp ghi đồng thời | Có kiểm soát version/transaction hoặc phát hiện xung đột |
| Redis `SET` cập nhật cache có TTL | TTL đúng chính sách sau thay value |
| Cassandra bind `UNSET` và `NULL` | UNSET giữ cột cũ, NULL xóa cột |
| Neo4j `SET n = map` và `SET n += map` | Trường bỏ qua bị xóa với `=`, được giữ với `+=` |
| Hai PATCH cùng version | Một thao tác thắng hoặc có kết quả xung đột xác định |
| Retry sau timeout của `$inc` | Không cộng hai lần nếu hợp đồng đòi idempotency |
| Ghi nguồn thành công, cache invalidation lỗi | Nguồn vẫn đúng, có cơ chế phục hồi cache |
| Request khác tenant | Không sửa dữ liệu, không rò trạng thái của tenant khác |

Các phép kiểm thử **mapper và validation** có thể chạy với dữ liệu mẫu. Các tính chất về atomicity, transaction, unique constraint, TTL, LWT và Cypher cần được xác minh với phiên bản database/driver thực; mock không chứng minh được mọi hành vi này.

Nên theo dõi thêm tỷ lệ full replacement/partial update, số xung đột version, số timeout có kết quả chưa rõ, cache invalidation lag, kích thước payload, p95/p99 latency và các trường bị sửa thường xuyên. Với Cassandra, theo dõi tombstone và kích thước partition; với Redis, theo dõi hot key và số request dồn về nguồn khi cache lỗi.

## 12. Bài tập ứng dụng: quản lý hồ sơ thiết bị

Một hệ thống Java quản lý thiết bị nhà máy với dữ liệu nguồn:

~~~json
{
  "deviceId": "pump-07",
  "tenantId": "factory-a",
  "name": "Máy bơm số 7",
  "status": "ACTIVE",
  "thresholdC": 65,
  "tags": ["critical", "water"],
  "lastInspectionNote": "Kiểm tra bình thường",
  "version": 4
}
~~~

MongoDB giữ hồ sơ thiết bị, Redis cache trạng thái, Cassandra lưu phép đo theo thời gian, Neo4j lưu quan hệ thiết bị–khu vực–nhân viên. Đội vận hành yêu cầu:

1. Đổi `thresholdC` thành **0** để thử nghiệm hệ thống cảnh báo, giữ mọi trường khác.
2. Xóa `lastInspectionNote` do nội dung cũ không còn đúng.
3. Thay toàn bộ tập `tags` bằng `["urgent"]`.
4. Nếu hai người cùng sửa threshold, không được làm mất thay đổi của nhau.
5. Khi đồng bộ một snapshot đầy đủ từ nguồn chuẩn, các field cũ không có trong snapshot mới phải được xử lý theo quy tắc replace đã công bố.
6. Nếu Redis mất kết nối ngay sau khi MongoDB cập nhật thành công, truy vấn cần dữ liệu mới nhất phải xử lý như thế nào?

### Gợi ý hướng giải

- Đối với (1), dùng **partial update** và gán `thresholdC: 0`. Số 0 là một giá trị hợp lệ, không được coi là “field thiếu” hoặc tự chuyển thành null.
- Đối với (2), nếu miền nghiệp vụ dùng “xóa property” thì MongoDB `$unset`, Redis hash `HDEL`, Cassandra CQL NULL/DELETE (xét tombstone), Neo4j `REMOVE` hoặc `SET prop=null` có semantics khác nhau theo từng kho. Nếu cần lưu “đã xóa” như một trạng thái riêng, thêm state/audit.
- Đối với (3), **thay array toàn bộ** bằng `["urgent"]`, không nhầm với thao tác thêm một phần tử vào set.
- Đối với (4), dùng expected version/ETag và ghi có điều kiện vào nguồn có thẩm quyền; khi xung đột, đọc lại trạng thái hiện tại trước khi áp dụng logic mới.
- Đối với (5), xác định whitelist trường thuộc snapshot, giữ các trường do server quản lý, kiểm tra phiên bản và schema trước khi replace. Với Cassandra, thực thi rõ từng cột thay/xóa vì CQL không có replace-row tương tự MongoDB.
- Đối với (6), đọc nguồn MongoDB khi cần tính mới ngay, ghi metric/cảnh báo cache lỗi và đồng bộ lại bằng outbox/CDC hoặc invalidation có thể retry; không coi cache là nguồn đúng duy nhất.

## Kết luận

**Thay thế toàn bản ghi** phù hợp khi ứng dụng sở hữu một snapshot hoàn chỉnh và đã xác định rõ các trường cần giữ hoặc loại bỏ. **Cập nhật một phần** phù hợp khi chỉ thay đổi một số field hoặc dùng toán tử chuyên biệt để tránh ghi đè dữ liệu không liên quan. Với Java và các kho MongoDB, Redis, Cassandra, Neo4j, cần hiểu chính xác semantics của từng driver: trường vắng mặt, null, TTL, tombstone, relationship và điều kiện ghi. Bảo vệ version, xử lý retry có idempotency, giới hạn phạm vi tenant và đồng bộ mô hình đọc giúp cả hai cách cập nhật vận hành đúng khi tải tăng và có thao tác đồng thời.
