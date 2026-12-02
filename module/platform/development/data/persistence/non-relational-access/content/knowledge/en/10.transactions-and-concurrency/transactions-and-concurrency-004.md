# Ngăn mất cập nhật khi nhiều yêu cầu cùng sửa dữ liệu

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Nhận diện **lost update** (mất cập nhật) khi hai hoặc nhiều yêu cầu đọc cùng trạng thái cũ rồi ghi đè lên nhau.
- Phân biệt lost update với **stale read**, **dirty write**, **write skew**, xung đột khóa duy nhất và ghi lặp do retry.
- Chọn đúng biện pháp bảo vệ: **atomic update**, **optimistic concurrency control** (OCC), **compare-and-set** (CAS), **transaction/lock** hoặc một cơ chế điều phối nghiệp vụ.
- Thiết kế update có điều kiện trong Java khi dùng MongoDB, Redis, Cassandra và Neo4j, đồng thời hiểu giới hạn thực tế của từng engine.
- Xử lý version conflict, timeout có kết quả chưa rõ, retry và idempotency mà không tạo thêm tác động nghiệp vụ.
- Kiểm thử tranh chấp có chủ đích và đo tỷ lệ xung đột, độ trễ, số lần thử lại và tác động đến tính sẵn sàng.

## 1. Lost update là gì?

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java đọc/ghi dữ liệu qua driver MongoDB, Redis, Cassandra, Neo4j và phải cân nhắc tính nhất quán, giao dịch, mở rộng cùng xử lý lỗi. Một lỗi rất phổ biến trong môi trường nhiều request là **hai thao tác đều đọc trạng thái ban đầu, nhưng thao tác ghi sau vô tình xóa thành quả của thao tác ghi trước**.

Giả sử tài khoản tích điểm có:

~~~json
{
  "accountId": "a-17",
  "tenantId": "shop-a",
  "points": 100,
  "version": 7
}
~~~

Hai yêu cầu độc lập cùng muốn cộng 10 điểm:

~~~text
Thời điểm     Request A                  Request B                 Database
---------     -----------------------    ------------------------  ------------
t0                                                                points = 100
t1            READ -> 100
t2                                       READ -> 100
t3            tính 100 + 10 = 110
t4                                       tính 100 + 10 = 110
t5            WRITE 110                                           points = 110
t6                                       WRITE 110                 points = 110

Kỳ vọng: 120 điểm
Thực tế: 110 điểm  -> mất một lần cộng
~~~

Đây là lost update do **read–modify–write** (*đọc → sửa trong bộ nhớ → ghi lại*) không có kiểm soát đồng thời. Cả hai lệnh ghi đều có thể trả thành công, nhưng nghiệp vụ sai vì một thay đổi đã biến mất.

### 1.1. Hai trường hợp cần phân biệt

**Hai request sửa cùng một field:** A đổi `status` thành `PAID`, B đổi `status` thành `CANCELLED`, cả hai cùng dựa vào `status=NEW`. Nếu không kiểm tra trạng thái kỳ vọng, ghi sau có thể thắng dù chuyển trạng thái không hợp lệ.

**Hai request sửa hai field khác nhau:** A đổi `note`, B đổi `shippingAddress`. Nếu cả hai thay **toàn bộ document** dựa trên snapshot cũ, B có thể ghi đè `note` của A dù không hề muốn sửa `note`.

~~~text
Ban đầu:
  status=NEW, note="A", version=4

Request 1 đọc v4: muốn note="B"
Request 2 đọc v4: muốn status=PAID

Request 1 replace -> status=NEW,  note="B", version=5
Request 2 replace -> status=PAID, note="A", version=5
                                      ^ mất thay đổi của request 1
~~~

**Partial update** chỉ sửa `status` hoặc `note` có thể tránh ghi đè những trường không liên quan, nhưng **không tự ngăn xung đột** nếu cả hai request cùng sửa một field hoặc bất biến trải trên nhiều field.

### 1.2. Lost update không phải mọi dạng bất thường đồng thời

| Hiện tượng | Ví dụ | Biện pháp tiêu biểu |
| --- | --- | --- |
| **Lost update** | Hai request cộng 10 nhưng chỉ tăng 10 | Increment nguyên tử, CAS/version, lock |
| **Stale read** | Đọc replica còn thấy trạng thái cũ | Đường đọc đủ mới, causal/session consistency |
| **Dirty write** | Ghi đè thay đổi của transaction chưa commit | Transaction/locking với isolation thích hợp |
| **Write skew** | Hai giao dịch sửa hai record khác nhau làm hỏng ràng buộc chung | Transaction isolation đủ mạnh hoặc bảo vệ invariant |
| **Duplicate side effect** | Retry sau timeout thu tiền hai lần | Idempotency key, đối soát kết quả |
| **Uniqueness conflict** | Hai người cùng đăng ký một mã tài sản | Unique constraint, insert có điều kiện |

Các vấn đề có thể xuất hiện cùng nhau. Chẳng hạn dùng CAS tránh lost update trên document chưa chắc bảo vệ được bất biến “ít nhất một nhân viên trực ca” nằm trên **hai bản ghi**.

## 2. Vì sao ACK mạnh và replication không giải quyết lost update?

Một database có thể ghi thành công lên nhiều replica mà vẫn ghi **giá trị sai**.

~~~text
Request A: đọc points=100, ghi 110, đạt quorum ACK
Request B: đọc points=100, ghi 110, đạt quorum ACK

Tất cả replica cuối cùng có thể cùng lưu points=110.
Hệ đã sao chép rất nhất quán ... một kết quả nghiệp vụ sai.
~~~

**Write concern / consistency level** trả lời *bao nhiêu node hoặc điều kiện nào phải xác nhận ghi*. **Kiểm soát đồng thời** trả lời *yêu cầu ghi có còn hợp lệ với trạng thái hiện tại khi thực thi hay không*.

Vì vậy:

- MongoDB `w:"majority"` không tự so sánh `version`.
- Cassandra `QUORUM` cho regular write không biến phép ghi thành CAS.
- Redis `WAIT` không biến chuỗi `GET` → tính toán Java → `SET` thành thao tác nguyên tử.
- Neo4j transaction commit thành công không có nghĩa điều kiện nghiệp vụ đã được kiểm tra ở đúng thời điểm hoặc đúng phạm vi dữ liệu.

Muốn bảo vệ phép cập nhật, cần **cơ chế ghi có điều kiện hoặc thao tác nguyên tử** tương ứng, không chỉ tăng số replica xác nhận.

## 3. Ba chiến lược nền tảng

### 3.1. Cập nhật nguyên tử trên server

Nếu yêu cầu là “cộng 10”, cách tốt thường là để database thực hiện **increment** ngay trên giá trị hiện tại, không mang số cũ về Java rồi tính:

~~~text
SAI: GET current -> add 10 in Java -> SET
ĐÚNG cho phép cộng đơn lẻ: atomic_increment(10) tại nơi lưu giá trị
~~~

Các cơ chế tương ứng:

- MongoDB: `$inc: {points: 10}` trong một thao tác trên document.
- Redis: `INCRBY points:key 10` hoặc `HINCRBY` trên hash.
- Cassandra: counter column/counter table có semantics riêng; không tùy tiện dùng làm bộ đếm tài chính.
- Neo4j: tăng thuộc tính trong transaction có khóa ghi thích hợp.

**Lợi ích:** nhiều thao tác cộng hợp lệ không nhất thiết phải tranh nhau theo logic “đọc v7 rồi đòi ghi v8”. **Giới hạn:** phép increment không tự idempotent khi client retry một yêu cầu sau timeout; một lần cộng bị áp dụng hai lần vẫn sai.

### 3.2. Optimistic concurrency control (OCC) bằng version

Mỗi thực thể giữ `version`, ví dụ `7`. Người gọi đọc phiên bản 7 và gửi yêu cầu:

~~~text
UPDATE entity
SET status=PAID, version=8
WHERE id=o-17 AND version=7
~~~

Tại **thời điểm database xử lý ghi**, điều kiện phải được kiểm tra **nguyên tử với thao tác sửa**:

1. Nếu vẫn là `version=7`, áp thay đổi và tăng version.
2. Nếu đã là `version=8`, không ghi đè; trả kết quả xung đột có kiểm soát.
3. Yêu cầu thua phải đọc lại dữ liệu trước khi quyết định thử lại, merge hay trả lỗi.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: READ version=7
    B->>DB: READ version=7
    A->>DB: UPDATE if version=7 -> version=8
    DB-->>A: Applied, newVersion=8
    B->>DB: UPDATE if version=7 -> version=8
    DB-->>B: Not applied / conflict
    B->>DB: READ latest version=8
    DB-->>B: Current state
~~~

**Quan trọng:** viết `if (loaded.version == expected)` trong Java rồi gọi một lệnh ghi vô điều kiện **không đủ**. Một request khác có thể thay version giữa hai bước; đây là lỗ hổng **time-of-check to time-of-use (TOCTOU)**.

### 3.3. Pessimistic concurrency: khóa trước khi sửa

Với dữ liệu có tranh chấp cao hoặc các invariant phải đọc nhiều record, transaction có thể lấy **khóa ghi/khóa độc quyền** để các transaction khác chờ, hoặc dùng mức isolation thích hợp. Đổi lại là nguy cơ contention, timeout, deadlock và giảm throughput.

Không có một API `SELECT ... FOR UPDATE` chung cho mọi NoSQL. MongoDB, Redis, Cassandra và Neo4j cung cấp các cơ chế khác nhau; cần lựa chọn theo **khả năng thật** của backend, không dùng tên abstraction `lock()` để che đi một thao tác không có bảo đảm tương đương.

## 4. Thiết kế hợp đồng cập nhật an toàn trong Java

### 4.1. Mô hình miền và command

Ví dụ Java 17:

~~~java
import java.util.UUID;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("Missing tenantId");
        }
    }
}

record OrderId(UUID value) {
    OrderId {
        if (value == null) {
            throw new IllegalArgumentException("Missing orderId");
        }
    }
}

record ChangeOrderStatus(
        TenantId tenant,
        OrderId id,
        String expectedStatus,
        String nextStatus,
        long expectedVersion,
        String operationId) {}

sealed interface ChangeOutcome
        permits ChangeApplied, ChangeRejected, ChangeUncertain {}

record ChangeApplied(long newVersion) implements ChangeOutcome {}
record ChangeRejected(String reason) implements ChangeOutcome {}
record ChangeUncertain(String operationId) implements ChangeOutcome {}

interface OrderCommandPort {
    ChangeOutcome changeStatus(ChangeOrderStatus command);
}
~~~

`ChangeRejected` có thể mang `NOT_FOUND`, `STALE_VERSION` hoặc `INVALID_TRANSITION` theo contract riêng, không nên đưa chuỗi lỗi driver trực tiếp ra API. `ChangeUncertain` dành cho lần ghi bị timeout/đứt mạng **sau khi có khả năng gửi**, không phải bằng chứng ghi đã thất bại.

Một command an toàn cần nói rõ:

- **Phạm vi:** tenant và tài nguyên được phép sửa.
- **Ý định:** thay status, cộng điểm, thay ghi chú hay xóa field.
- **Điều kiện:** version kỳ vọng và/hoặc trạng thái cũ hợp lệ.
- **Kết quả:** applied, conflict, not found hoặc chưa rõ.
- **Định danh retry:** operation/idempotency key ổn định.

### 4.2. Version và ETag ở API

Ví dụ HTTP:

~~~http
GET /api/orders/550e8400-e29b-41d4-a716-446655440000

HTTP/1.1 200 OK
ETag: "order-v7"
Content-Type: application/json

{"status":"NEW","version":7}
~~~

~~~http
PATCH /api/orders/550e8400-e29b-41d4-a716-446655440000
If-Match: "order-v7"
Content-Type: application/json

{"status":"PAID"}
~~~

Server ánh xạ điều kiện `If-Match` sang một điều kiện ghi nguyên tử. Khi ETag không khớp, **HTTP 412 Precondition Failed** thường thích hợp; với conflict do trạng thái nghiệp vụ hoặc chính sách API khác có thể dùng **409 Conflict**. Khi client không cung cấp precondition bắt buộc, một API có thể dùng **428 Precondition Required**.

ETag phải biểu diễn đúng phiên bản của **tài nguyên mà API công bố**, không chỉ gắn số `version` tùy tiện nếu representation và cơ chế cache có semantics khác. Với hệ đa tenant, ETag không thay thế ủy quyền; tenant phải lấy từ security context và hiện diện ở điều kiện cập nhật.

### 4.3. Một xung đột không luôn cần retry tự động

Nếu người dùng A đổi `shippingAddress`, người dùng B đổi `status`, có thể cân nhắc merge các field không liên quan sau khi đọc lại. Nhưng nếu cả hai đổi `status`, tự retry command cũ có thể phá state machine.

Ví dụ:

~~~text
NEW -> PAID -> SHIPPED
NEW -> CANCELLED

Request A: NEW -> PAID (thành công)
Request B: NEW -> CANCELLED (thua version)
~~~

Không được đọc lại `PAID` rồi tự động đổi thành `CANCELLED` nếu nghiệp vụ cấm hủy đơn đã thanh toán. Cần **tái đánh giá invariant** trên trạng thái mới và có thể yêu cầu người dùng quyết định.

## 5. MongoDB: cập nhật một document có điều kiện và nguyên tử

### 5.1. Lỗi điển hình: đọc rồi `replaceOne` vô điều kiện

Ví dụ sai:

~~~java
// Ví dụ phản diện: snapshot có thể đã lỗi thời khi tới bước replace.
Document old = orders.find(Filters.eq("_id", orderId)).first();
long points = old.getLong("points");
old.put("points", points + 10);
orders.replaceOne(Filters.eq("_id", orderId), old);
~~~

Hai request cùng đọc `points=100` đều có thể replace thành `110`. Nếu dùng `replaceOne` với toàn bộ snapshot, thao tác còn có thể ghi đè những field khác mà request không định sửa.

### 5.2. Với bộ đếm: `$inc` thay cho read–modify–write

~~~javascript
db.accounts.updateOne(
  { _id: "a-17", tenantId: "shop-a" },
  { $inc: { points: 10 } }
);
~~~

Với một document, `$inc` là thao tác cập nhật nguyên tử; hai lệnh cộng 10 độc lập có thể đưa số điểm từ 100 đến 120, không mất cập nhật do cùng đọc số cũ.

**Nhưng:** nếu một lệnh được server áp dụng rồi phản hồi bị mất, client gửi lại `$inc` không có bảo vệ có thể khiến **cùng một yêu cầu** tăng hai lần. Nếu điểm ảnh hưởng tiền/quyền lợi, nên thiết kế sổ sự kiện hoặc bảng idempotency và ràng buộc riêng, không dựa vào `$inc` đơn độc.

### 5.3. Với status: dùng filter theo `version` và trạng thái cũ

Giả định document:

~~~javascript
{
  _id: "550e8400-e29b-41d4-a716-446655440000",
  tenantId: "shop-a",
  status: "NEW",
  version: NumberLong(7)
}
~~~

Atomic conditional update:

~~~javascript
db.orders.updateOne(
  {
    _id: "550e8400-e29b-41d4-a716-446655440000",
    tenantId: "shop-a",
    status: "NEW",
    version: NumberLong(7)
  },
  {
    $set: { status: "PAID" },
    $inc: { version: NumberLong(1) }
  }
);
~~~

`matchedCount == 1` cho biết điều kiện của câu lệnh đã khớp một document. `matchedCount == 0` có thể do **ID không tồn tại, tenant khác, trạng thái đã đổi hoặc version cũ**; adapter không được mặc nhiên gộp mọi trường hợp thành 404.

`modifiedCount` cũng không tự thay thế `matchedCount`: một lệnh `$set` thành giá trị cũ có thể khớp nhưng không thay đổi field; ví dụ trên còn có `$inc version` nên thao tác khớp sẽ làm version tăng. Cần dùng đúng tín hiệu và chú ý các cơ chế update pipeline/driver cụ thể.

### 5.4. Java Sync Driver: trả snapshot mới bằng `findOneAndUpdate`

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.FindOneAndUpdateOptions;
import com.mongodb.client.model.ReturnDocument;
import com.mongodb.client.model.Updates;
import java.util.Optional;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderWriter {
    private final MongoCollection<Document> orders;

    MongoOrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    Optional<Document> changeStatus(
            TenantId tenant, OrderId id,
            long expectedVersion,
            String expectedStatus, String nextStatus) {
        Bson condition = Filters.and(
                Filters.eq("_id", id.value().toString()),
                Filters.eq("tenantId", tenant.value()),
                Filters.eq("version", expectedVersion),
                Filters.eq("status", expectedStatus));

        Document after = orders.findOneAndUpdate(
                condition,
                Updates.combine(
                        Updates.set("status", nextStatus),
                        Updates.inc("version", 1L)),
                new FindOneAndUpdateOptions()
                        .returnDocument(ReturnDocument.AFTER));

        return Optional.ofNullable(after);
    }
}
~~~

Đây là Java 17 với MongoDB Sync Driver. Ví dụ quy định `_id` lưu **UUID string** và `version` dạng số nguyên phù hợp; phải chọn codec tương ứng nếu dùng BSON UUID. Cần validate trạng thái chuyển đổi và quyền actor trước khi gọi adapter. `Optional.empty()` ở đây có nghĩa **không có document nào thỏa toàn bộ điều kiện cập nhật**, không có nghĩa đơn hàng chắc chắn không tồn tại.

`findOneAndUpdate` làm việc trên một document và có thể trả trạng thái **sau** thao tác cùng lúc; cách này tránh một lượt `read` khác có thể quan sát phiên bản mới hơn từ request kế tiếp.

### 5.5. Chống lost update với full replacement

Khi thật sự muốn thay toàn bộ document, dùng `replaceOne` với điều kiện version và dựng **bản thay thế hoàn chỉnh**:

~~~javascript
db.orders.replaceOne(
  { _id: "o-17", tenantId: "shop-a", version: 7 },
  {
    _id: "o-17",
    tenantId: "shop-a",
    status: "PAID",
    note: "Giao sáng",
    tags: ["priority"],
    version: 8
  }
);
~~~

Không gửi raw request JSON chứa field tùy ý vào replacement. Phải giữ `_id`, tenant, timestamp và những trường do server sở hữu; những field thiếu trong replacement có thể bị mất. `upsert` thường nên tắt cho thao tác “sửa thực thể hiện có”; nếu bật không đúng, điều kiện version không khớp có thể khiến hệ cố insert một document ngoài ý muốn.

### 5.6. Nhiều document: cần hiểu giới hạn transaction

MongoDB bảo đảm atomicity ở mức **một document** cho thao tác ghi phù hợp. Nếu nghiệp vụ cần chuyển điểm giữa hai tài khoản:

~~~text
Tài khoản A: -50 điểm
Tài khoản B: +50 điểm
~~~

Hai lệnh `$inc` riêng lẻ không tự là một transaction, dù từng lệnh đều nguyên tử. Có thể dùng MongoDB multi-document transaction khi yêu cầu hệ thống, topology và phiên bản cho phép, kiểm soát xung đột/commit và retry theo hợp đồng của driver.

Khi driver retry callback transaction vì lỗi transient, **không gửi email, gọi cổng thanh toán hay ghi Redis ngay trong callback nếu các tác động đó không idempotent**. Ghi ý định/sự kiện trong cùng transaction nguồn bằng outbox, rồi xử lý hệ ngoài sau commit.

## 6. Redis: WATCH/MULTI, Lua và tăng giá trị nguyên tử

### 6.1. Redis string: GET rồi SET có nguy cơ lost update

~~~redis
GET points:shop-a:a-17
# "100"
SET points:shop-a:a-17 110
~~~

Hai client cùng đọc `100` có thể cùng SET `110`. Mặc dù **mỗi lệnh Redis được thực thi nguyên tử**, **chuỗi nhiều lệnh** `GET` → xử lý trong Java → `SET` không tự nguyên tử.

### 6.2. Với tăng số: dùng `INCRBY`

~~~redis
INCRBY points:shop-a:a-17 10
~~~

Đối với bộ đếm số nguyên trong Redis, `INCRBY` cập nhật dựa trên giá trị hiện tại trong **một lệnh**, tránh lost update kiểu đọc/tính/ghi. Với hash:

~~~redis
HINCRBY account:shop-a:a-17 points 10
~~~

Hãy kiểm tra giới hạn miền số nguyên, dữ liệu hiện có có đúng dạng số và TTL khi key được tạo/cập nhật. Nếu lệnh có thể được thực hiện lại sau timeout, cùng một operation sẽ cộng hai lần nếu không có idempotency.

### 6.3. WATCH + MULTI/EXEC: optimistic transaction

Một mẫu cập nhật cả JSON string:

~~~text
WATCH account:shop-a:a-17
GET account:shop-a:a-17

Java parse JSON, kiểm tra version=7,
tạo payload mới version=8.

MULTI
SET account:shop-a:a-17 <new-json> KEEPTTL
EXEC
~~~

**Ý nghĩa:** nếu key đã bị thay đổi trong thời gian WATCH còn hiệu lực trước `EXEC`, transaction có thể bị hủy do conflict. Ứng dụng cần phát hiện `EXEC` không thực thi thành công và quyết định đọc lại hoặc trả conflict.

Lưu ý:

- `WATCH` phải được dùng đúng trên **connection** đang thực hiện transaction; không dùng connection pool theo cách làm mất ngữ cảnh.
- `KEEPTTL` là tùy chọn của các phiên bản Redis hỗ trợ; nếu không dùng, `SET` thông thường có thể **xóa TTL hiện có**.
- Redis transaction giữ thứ tự và tính nguyên tử của các lệnh đã được đưa vào thực thi theo semantics Redis, nhưng **không có rollback toàn bộ kiểu relational DB** nếu một lệnh trong `EXEC` gặp lỗi runtime.
- Trong Redis Cluster, lệnh nhiều key phải tuân thủ quy tắc hash slot; việc kiểm soát đồng thời trên nhiều shard không tự có.

### 6.4. Lua CAS trên một hash

Một script có thể **so sánh version và sửa status** trong cùng thao tác phía Redis:

~~~lua
-- KEYS[1]  = account/order hash key
-- ARGV[1]  = expectedVersion, dưới dạng chuỗi
-- ARGV[2]  = newStatus

local key = KEYS[1]
if redis.call('EXISTS', key) == 0 then
    return -1  -- Không có key
end

local current = redis.call('HGET', key, 'version')
if current ~= ARGV[1] or tonumber(current) == nil then
    return 0   -- Version conflict hoặc version bị thiếu
end

local newVersion = redis.call('HINCRBY', key, 'version', 1)
redis.call('HSET', key, 'status', ARGV[2])
return newVersion
~~~

Gọi script (sau khi nạp hoặc bằng EVAL):

~~~redis
EVAL "<lua-source>" 1 order:shop-a:o-17 7 PAID
~~~

Kết quả:

- `-1`: key không có.
- `0`: version không khớp hoặc dữ liệu version không hợp lệ.
- Số nguyên dương: version mới nếu thao tác thực hiện thành công.

Đây là ví dụ chỉ làm việc trên **một key hash**. Cần validate key, status, kiểu version và chính sách TTL ở application layer. Nếu hash là cache còn nguồn có thẩm quyền là MongoDB, CAS ở Redis **không tự giải quyết** xung đột trên dữ liệu nguồn.

### 6.5. Vì sao khóa Redis không phải giải pháp chung?

Mẫu `SET lock:resource <random-token> NX PX <ttl>` thường được dùng để giới hạn số worker cùng làm việc, nhưng có giới hạn:

1. Client giữ khóa có thể dừng lâu hơn TTL; khóa hết hạn và client khác tiếp tục làm việc.
2. Client cũ có thể tỉnh lại và ghi sau khi đã mất quyền giữ khóa.
3. Nếu xóa khóa vô điều kiện bằng `DEL`, client cũ có thể xóa khóa mới của client khác.
4. Failover/replication bất đồng bộ có những kịch bản không thể suy ra khóa là một mutex phân tán có bảo đảm tuyệt đối.

Nếu dùng khóa, cần token sở hữu riêng và xóa có **so sánh token nguyên tử**; với thao tác ghi vào hệ ngoài, có thể cần **fencing token tăng đơn điệu** mà nơi nhận ghi thực sự kiểm tra. Khóa Redis không nên là lớp bảo vệ duy nhất cho bất biến tiền, tồn kho hoặc định danh duy nhất.

## 7. Cassandra: LWT thay cho read–modify–write thường

### 7.1. Ordinary write và timestamp không phải CAS

Cassandra phân phối dữ liệu theo partition, có cơ chế giải quyết giá trị cập nhật và có thể dùng timestamp ở cấp cell. Nếu hai client đọc version cũ rồi phát lệnh `UPDATE` thông thường, việc đặt consistency level `QUORUM` **không tự chặn** một lệnh ghi đè lệnh còn lại.

~~~sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
~~~

Hai câu lệnh thường, dù được ACK theo quorum:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;

UPDATE orders_by_id
SET status = 'CANCELLED', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000;
~~~

Hai lệnh đều thiếu điều kiện **version hiện tại phải là 7**. Sự phân giải cuối cùng chịu cơ chế timestamp/replica, không bảo đảm quy tắc trạng thái của ứng dụng. Thậm chí `version=8` ở cả hai bản cũng không cho biết thực thể đã đi qua chuyển đổi nào.

### 7.2. LWT: ghi chỉ khi điều kiện vẫn đúng

CQL có **lightweight transaction** (LWT) bằng thao tác điều kiện:

~~~sql
UPDATE orders_by_id
SET status = 'PAID', version = 8
WHERE tenant_id = 'shop-a'
  AND order_id = 550e8400-e29b-41d4-a716-446655440000
IF version = 7;
~~~

Kết quả chứa cờ `[applied]`:

| `[applied]` | Ý nghĩa |
| --- | --- |
| `true` | Điều kiện được thỏa và cập nhật đã được áp dụng theo semantics LWT |
| `false` | Điều kiện không đạt; có thể do version đã đổi hoặc trạng thái không đúng |
| Không có kết quả vì timeout/lỗi mạng | Kết quả **chưa rõ**, không được giả định `[applied]=false` |

LWT sử dụng cơ chế điều phối mạnh hơn regular write và có chi phí độ trễ/throughput. Dùng nó cho những bất biến thực sự cần compare-and-set, không lạm dụng với mọi phép đo IoT hay bản ghi chỉ ghi thêm.

### 7.3. Java Driver 4: kiểm tra `[applied]`

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;

final class CassandraOrderWriter {
    private final CqlSession session;
    private final PreparedStatement update;

    CassandraOrderWriter(CqlSession session) {
        this.session = session;
        this.update = session.prepare("""
            UPDATE orders_by_id
            SET status = ?, version = ?
            WHERE tenant_id = ? AND order_id = ?
            IF version = ?
            """);
    }

    boolean tryChange(
            String tenant, UUID orderId,
            long expectedVersion, String newStatus) {

        BoundStatement statement = update.bind(
                newStatus,
                expectedVersion + 1,
                tenant, orderId, expectedVersion)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        Row row = session.execute(statement).one();
        if (row == null) {
            throw new IllegalStateException("No LWT result returned");
        }
        return row.getBoolean("[applied]");
    }
}
~~~

Ví dụ dành cho Apache Cassandra Java Driver 4, giả định dùng một datacenter có RF và khả năng phục vụ `LOCAL_QUORUM`/`LOCAL_SERIAL` phù hợp. `LOCAL_SERIAL` nói về phần đồng thuận cho LWT; **khác** regular consistency level của các đọc/ghi thông thường.

LWT có thể bị timeout sau khi đề xuất đã được chấp nhận, nên phương thức `tryChange` cần được bao ngoài bởi phân loại lỗi và **đối soát operation ID** nếu ứng dụng định retry. `false` không đủ để phân biệt entity không có và version stale; cần query thích hợp theo chính sách bảo mật.

### 7.4. Counter không phù hợp để giả lập giao dịch tài chính

Cassandra có kiểu counter với semantics và các hạn chế riêng. Các cập nhật counter không có cùng cách dùng như cột thường và **không nên coi phép cộng counter là idempotent** khi retry sau timeout. Trong workload đo đếm có thể chấp nhận đếm gần đúng hoặc có cơ chế dedup ở nguồn; trong tài chính/tồn kho chính xác, nên dùng mô hình nghiệp vụ khác phù hợp.

### 7.5. Một CAS không bảo vệ toàn bộ hệ

LWT trên `orders_by_id` chỉ bảo vệ điều kiện trong phạm vi được hỗ trợ của thao tác đó. Nếu cùng use case ghi `orders_by_customer_day` hoặc một projection khác, không thể suy ra các bước đều commit nguyên tử như một transaction ACID chung. Thiết kế cần phân biệt:

- Bản ghi **nguồn bảo vệ invariant**.
- Bảng đọc nhân bản theo query.
- Sự kiện thay đổi và consumer có thể retry/idempotent.
- Công cụ đối soát/rebuild khi projection bị lệch.

## 8. Neo4j: transaction và khóa ghi trên node

### 8.1. Graph có thể mất cập nhật khi đọc rồi ghi

Giả sử node:

~~~cypher
CREATE (o:Order {
  tenantId: 'shop-a',
  uid: 'o-17',
  status: 'NEW',
  version: 7
});
~~~

Nếu hai session đọc `version=7` rồi thực hiện hai lệnh `SET o.status = ...` mà không có điều kiện đồng thời đúng cách, một trạng thái có thể ghi đè trạng thái kia.

Neo4j cung cấp transaction, khóa đối tượng khi ghi và cơ chế phát hiện deadlock/retry. Tuy nhiên, **chỉ bọc các câu lệnh đọc–ghi trong transaction chưa đủ để bảo đảm một điều kiện nghiệp vụ đa record luôn đúng**, nếu mức cô lập và cách lấy khóa không phù hợp. Cần chủ động đặt điểm kiểm tra invariant đúng lúc.

### 8.2. Tăng version dưới khóa, sau đó kiểm tra điều kiện

Với một node có `version` dạng số nguyên, có thể dùng một phép cập nhật `version` phụ thuộc **giá trị hiện tại của chính property đang ghi** để yêu cầu engine khóa node khi sửa. Ví dụ Cypher:

~~~cypher
MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
SET o.version = o.version + 1
WITH o
WHERE o.version = $expectedVersion + 1
SET o.status = $newStatus
RETURN o.version AS newVersion;
~~~

**Điều kiện bắt buộc:** đặt câu lệnh này **trong một transaction**, kiểm tra có trả kết quả hay không và **rollback toàn bộ transaction nếu không có record**. Nếu cho phép auto-commit khi `WHERE` không khớp, phép tăng version có thể đã xảy ra mà status không đổi — đó là một bug.

Biểu thức `SET o.version = o.version + 1` được chọn có chủ đích để việc đọc và cập nhật property cùng node nằm trong cơ chế lấy khóa ghi phù hợp của Cypher. Các chi tiết locking/transaction phải được xác nhận trên phiên bản Neo4j đang dùng. Không tùy tiện đổi câu lệnh thành `MATCH ... WHERE o.version = expected SET ...` rồi cho rằng điều kiện được kiểm tra lại sau khi chờ khóa trong mọi tình huống.

### 8.3. Java Neo4j Driver: rollback khi xung đột

Ví dụ minh họa với Java Driver hỗ trợ managed transaction `executeWrite`:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;
import java.util.List;

final class Neo4jOrderWriter {
    private final Driver driver;

    Neo4jOrderWriter(Driver driver) {
        this.driver = driver;
    }

    long changeStatus(
            String tenantId, String orderId,
            long expectedVersion, String nextStatus) {

        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var records = tx.run("""
                    MATCH (o:Order {tenantId: $tenantId, uid: $orderId})
                    SET o.version = o.version + 1
                    WITH o
                    WHERE o.version = $expectedVersion + 1
                    SET o.status = $nextStatus
                    RETURN o.version AS newVersion
                    """,
                    Values.parameters(
                        "tenantId", tenantId,
                        "orderId", orderId,
                        "expectedVersion", expectedVersion,
                        "nextStatus", nextStatus))
                    .list();

                if (records.isEmpty()) {
                    throw new ConcurrentUpdateException(
                            "Order not found or version changed");
                }
                return records.get(0).get("newVersion").asLong();
            });
        }
    }
}

final class ConcurrentUpdateException extends RuntimeException {
    ConcurrentUpdateException(String message) {
        super(message);
    }
}
~~~

Khi callback ném exception vì không trả record, **transaction phải rollback** phần tăng `version`. Khi thành công, transaction commit cùng cập nhật version và status. Trong sản xuất, nên định tuyến session ghi đến database phù hợp, giới hạn transaction timeout, kiểm tra quyền tenant, constraint và định nghĩa tình huống entity không tồn tại riêng nếu cần.

Managed transaction có thể **chạy lại callback** cho lỗi transient theo chính sách driver. Không phát email, gọi HTTP dịch vụ ngoài hoặc ghi vào hệ khác trực tiếp trong callback nếu side effect không idempotent. Cũng không được thay transaction cùng khóa bằng hai câu lệnh chạy trên hai session riêng rồi kỳ vọng atomicity.

### 8.4. Nhiều node/quan hệ: bảo vệ invariant ở đúng phạm vi

Ví dụ một nhân viên chỉ được nhận tối đa 10 đơn đang xử lý. Truy vấn `COUNT` số quan hệ `ASSIGNED_TO` rồi tạo quan hệ mới trong hai transaction đồng thời có thể cùng thấy `9`, cùng thêm một đơn và cuối cùng thành `11`.

Đây là bất biến trên **tập quan hệ**, không thể giải quyết chỉ bằng CAS trên riêng node Order nếu tổng giới hạn được lưu ở nhân viên. Có thể:

- Lưu bộ đếm/version trên node Employee và cập nhật có khóa trong cùng transaction tạo quan hệ.
- Dùng transaction với cơ chế khóa ở node đại diện cho tài nguyên chung trước khi kiểm tra và cập nhật.
- Thiết kế giới hạn bằng nguồn có khả năng CAS phù hợp; theo dõi/đối soát nếu xây projection.

Quy tắc “một đơn không có hai người phụ trách” cũng cần quyết định cấu trúc/transaction và xử lý tranh chấp tạo relationship. **`MERGE` riêng lẻ không thay thế mọi loại khóa hoặc uniqueness constraint** cho bất biến graph phức tạp.

## 9. Chọn chiến lược theo đặc tính nghiệp vụ

| Use case | Mẫu tranh chấp | Chiến lược nên cân nhắc | Giới hạn cần xử lý |
| --- | --- | --- | --- |
| Cộng số lượt xem | Nhiều request cùng tăng | Increment nguyên tử | Không tự idempotent nếu retry |
| Đổi trạng thái đơn | Hai tác nhân đổi cùng field | Version + kiểm tra transition | Xung đột cần quyết định nghiệp vụ |
| Sửa hồ sơ nhiều field | Hai UI cùng có snapshot cũ | PATCH field rõ ràng + version/ETag | PATCH khác field vẫn có thể đụng invariant |
| Đặt chỗ mã nghiệp vụ | Hai request tạo cùng mã | Unique constraint / insert-if-absent | Unique không đồng nghĩa idempotency |
| Trừ hàng tồn kho | Nhiều người mua cùng SKU | Atomic conditional decrement / CAS | Chống âm kho, retry và nguồn có thẩm quyền |
| Chuyển số dư giữa hai tài khoản | Ghi nhiều thực thể phải đi cùng nhau | Transaction phù hợp hoặc workflow có đối soát | Không giao dịch xuyên kho mặc định |
| Cấp phát slot/ghế | Hai request chọn cùng tài nguyên | Claim có điều kiện, khóa/version, ràng buộc duy nhất | Timeout sau claim có thể chưa rõ |
| Ghi phép đo IoT | Nhiều nguồn chỉ append | ID sự kiện ổn định, insert/dedup theo yêu cầu | Không cần khóa toàn bộ thiết bị |
| Thêm quan hệ graph | Hai request sửa cùng đồ thị | Transaction + lock phạm vi invariant | Fan-out, deadlock, constraint |

### 9.1. CAS không nhất thiết phải theo version số

Điều kiện có thể dựa trên trạng thái cũ:

~~~text
Chỉ cho phép:
  WHERE status = NEW
  SET status = PAID
~~~

Nếu mọi cập nhật của thực thể ảnh hưởng cùng invariant, `version` tổng thể dễ quản lý. Với các field độc lập, **field-level version** hoặc merge có kiểm soát có thể giảm conflict không cần thiết, nhưng tăng độ phức tạp. Đừng tự động tách version chỉ để giảm tỷ lệ conflict nếu cần kiểm tra bất biến chung giữa các field.

### 9.2. Optimistic hay pessimistic?

**Optimistic:** phù hợp khi xung đột tương đối hiếm, thao tác ngắn, có thể trả 409/412 hoặc yêu cầu người dùng tải lại. Chi phí chủ yếu nằm ở khả năng phải retry/tái thao tác khi xung đột.

**Pessimistic:** phù hợp khi tranh chấp cao, side effect khó đảo ngược hoặc một invariant buộc thao tác phải giữ quyền sửa trong khoảng thời gian ngắn. Chi phí là thời gian chờ, deadlock, giảm song song, và yêu cầu xử lý lỗi lock/timeout.

Không nên thay pessimistic locking bằng “đọc rồi sleep 100 ms” hay dùng một khóa trong process Java: khi chạy nhiều instance ứng dụng, khóa cục bộ không phối hợp được các instance khác.

## 10. Timeout, retry, ABA và idempotency

### 10.1. Timeout không xác nhận ghi đã thất bại

~~~mermaid
sequenceDiagram
    participant Client as Java service
    participant DB as Database
    Client->>DB: CAS version=7 -> 8
    DB->>DB: Update thành công
    DB--xClient: Response bị mất
    Note over Client: Timeout, outcome chưa rõ
    Client->>DB: Retry cùng expectedVersion=7
    DB-->>Client: Conflict, version hiện tại=8
~~~

Ở lần thử lại, kết quả conflict **không chứng minh thao tác đầu tiên chưa từng thành công**. Có thể chính request đầu đã tăng version lên 8. Tùy use case, client phải tra bằng `operationId`/idempotency key hoặc xem trạng thái nguồn để biết chính request đó đã được áp dụng hay một request khác đã thay đổi dữ liệu.

Một trạng thái cuối giống mong đợi cũng không đủ chứng minh tác động đã xảy ra đúng một lần. Ví dụ chuyển tiền có thể bị hoàn trả bởi thao tác khác. Với nghiệp vụ nhạy cảm, cần **bằng chứng theo operation**, không chỉ so sánh giá trị cuối.

### 10.2. Vấn đề ABA

Giả sử dùng điều kiện `status = NEW`:

~~~text
Đọc ban đầu: NEW
Người khác:   NEW -> PAID -> NEW
Client cũ:   thấy NEW, tưởng dữ liệu chưa từng thay đổi
~~~

Đây là vấn đề **ABA**: cùng một giá trị xuất hiện lại nhưng dữ liệu đã trải qua các thay đổi ở giữa. Một `version` tăng đơn điệu (hoặc token thế hệ phù hợp) có thể phát hiện lịch sử thay đổi dù giá trị field quay về như cũ.

Không tự giảm/reset version về giá trị cũ khi rebuild cache hoặc migrate. Nếu dùng integer, cần chọn kiểu đủ rộng và chính sách tránh wrap-around. Khi xóa/tạo lại bản ghi cùng ID, cân nhắc **generation ID** để không dùng nhầm version của thực thể cũ cho thực thể mới.

### 10.3. Idempotency phải được kiểm tra tại nơi bảo vệ invariant

Với yêu cầu thanh toán:

~~~http
POST /orders/o-17/pay
Idempotency-Key: pay-shop-a-o-17-20261129
~~~

Thiết kế có thể lưu một bản ghi operation gồm tenant, operation ID, fingerprint payload, trạng thái và kết quả. Khi request lặp:

- Nếu **đã hoàn tất** cùng fingerprint, trả lại kết quả cũ.
- Nếu **đang xử lý**, trả trạng thái tương ứng hoặc đợi theo deadline.
- Nếu **cùng key nhưng payload khác**, từ chối để tránh hiểu nhầm.
- Nếu **kết quả chưa rõ**, đối soát qua hệ nguồn hoặc đối tác thanh toán.

Idempotency key phải có phạm vi phù hợp, lưu đủ bền vững theo mức rủi ro và không thể chỉ giữ trong bộ nhớ một instance Java. Một khóa Redis TTL ngắn có thể hữu ích cho điều phối, nhưng không tự đủ để chứng minh nghiệp vụ tài chính chỉ xảy ra một lần.

### 10.4. Retry cần ngân sách và phân loại lỗi

| Lý do | Có nên retry ngay? | Cách xử lý |
| --- | --- | --- |
| Version conflict | Thường không mù quáng | Đọc lại và tái đánh giá invariant |
| Duplicate business key | Không tự động | Đối soát ý định tạo thực thể |
| Transient transaction error | Có thể | Retry có giới hạn theo driver, callback không có side effect ngoài |
| Timeout sau khi gửi ghi | Chưa biết | Tra operation, retry idempotent nếu được chứng minh |
| Data mapping/schema sai | Không | Sửa dữ liệu hoặc migration |
| Redis cache không khả dụng | Tùy cache bắt buộc hay phụ trợ | Fallback có giới hạn, circuit breaker |

Giới hạn tổng deadline, backoff với jitter, số lần thử và concurrency. Khi một backend chậm, retry không kiểm soát có thể tạo **retry storm**, khiến tranh chấp và lost update khó chẩn đoán hơn.

## 11. Bất biến trải trên nhiều bản ghi và nhiều kho

### 11.1. Write skew: không chỉ là lost update

Ví dụ cần **ít nhất một bác sĩ trực ca**. Có hai record `doctorA.onCall=true`, `doctorB.onCall=true`:

~~~text
Transaction A đọc: A=true, B=true
Transaction B đọc: A=true, B=true

A cập nhật A=false
B cập nhật B=false

Kết quả: cả hai nghỉ trực, invariant bị phá vỡ.
~~~

Hai transaction sửa **hai record khác nhau**, không ghi đè cùng field. CAS/version riêng trên A và B có thể đều thành công. Đây là **write skew** dưới một số mô hình isolation; cần bảo vệ bất biến tại một điểm điều phối chung, hoặc dùng isolation đủ mạnh/constraint phù hợp.

### 11.2. Một transaction nội bộ không có nghĩa transaction xuyên bốn kho

Giả sử:

~~~mermaid
flowchart LR
    API[Order service] --> Source[(MongoDB nguồn)]
    Source --> Outbox[(Outbox cùng transaction nguồn)]
    Outbox --> Worker[Event dispatcher]
    Worker --> Cache[(Redis cache)]
    Worker --> Timeline[(Cassandra projection)]
    Worker --> Graph[(Neo4j graph)]
~~~

MongoDB có thể commit trạng thái đơn cùng outbox trong transaction phù hợp; sau đó worker cập nhật Redis, Cassandra và Neo4j. **Các bước sau không nằm trong cùng transaction** với MongoDB.

Để không làm mất cập nhật hoặc đảo ngược thứ tự ở projection:

1. Mỗi event cần ID ổn định, `entityId`, `tenantId`, **version** và loại thay đổi.
2. Consumer phải bỏ qua event đã xử lý hoặc có version **cũ hơn** trạng thái đã materialize.
3. Nếu event bị thiếu, cần khả năng tra nguồn/rebuild và reconciliation.
4. Không coi việc publish message thành công là bằng chứng mọi consumer đã xử lý.
5. Các thao tác xóa/đổi tenant/đổi khóa cần xử lý riêng, không chỉ cập nhật field theo event đến sau.

### 11.3. Kiểm soát theo aggregate boundary

Một gợi ý thiết kế miền là đặt dữ liệu cần thay đổi nguyên tử trong **cùng aggregate** khi hợp lý. Ví dụ, bộ đếm tồn kho và điều kiện “không âm kho” có thể cùng nằm trên một bản ghi nguồn, cho phép atomic conditional decrement.

Nhưng không nên nhồi toàn bộ hệ bán hàng vào một document hoặc một Redis key chỉ để có atomicity. Document quá lớn, một partition quá nóng hoặc một node graph có fan-out cao có thể gây nút cổ chai. Cần đánh đổi giữa phạm vi bất biến, phân vùng tải, khả năng mở rộng và phương thức giao dịch.

## 12. Kiểm thử cạnh tranh có chủ đích

Kiểm thử đọc/ghi tuần tự hiếm khi phát hiện lost update. Một bài thử cần cho hai tác nhân **cùng nhìn thấy version cũ**, rồi cố ghi gần như đồng thời.

### 12.1. Thiết kế test barrier

~~~text
Worker A                        Worker B
--------                        --------
READ version = 7                READ version = 7
      |                               |
      +--------- BARRIER -------------+
      |                               |
UPDATE if version=7             UPDATE if version=7
      |                               |
      +---------- JOIN ---------------+

ASSERT:
  Đúng một update đạt điều kiện.
  Version cuối = 8.
  Không có thay đổi thua nào ghi đè thay đổi thắng.
~~~

Với phép cộng nguyên tử của **hai operation khác nhau**, kỳ vọng cả hai thành công và giá trị cuối tăng 20. Với **cùng một operation bị retry**, kỳ vọng chỉ tăng 10 nếu hợp đồng yêu cầu idempotency.

### 12.2. Ví dụ JUnit test cấp hợp đồng

Đây là phác thảo test dùng cùng một repository implementation thật, không thể dùng mock của chính repository để chứng minh tính nguyên tử:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;

abstract class ConcurrentChangeContractTest {
    protected abstract ConditionalOrderRepository repository();

    @Test
    void onlyOneWriterMayWinSameVersion() throws Exception {
        ConditionalOrderRepository repo = repository();
        assertNotNull(repo, "Supply real test repository in fixture");
        repo.create("o-17", "NEW", 7L);

        var ready = new CountDownLatch(2);
        var go = new CountDownLatch(1);
        var wins = new AtomicInteger();
        ExecutorService pool = Executors.newFixedThreadPool(2);
        try {
            Callable<Void> a = () -> {
                ready.countDown();
                go.await();
                if (repo.changeIfVersion("o-17", 7L, "PAID")) {
                    wins.incrementAndGet();
                }
                return null;
            };
            Callable<Void> b = () -> {
                ready.countDown();
                go.await();
                if (repo.changeIfVersion("o-17", 7L, "CANCELLED")) {
                    wins.incrementAndGet();
                }
                return null;
            };
            Future<Void> fa = pool.submit(a);
            Future<Void> fb = pool.submit(b);
            assertTrue(ready.await(5, TimeUnit.SECONDS));
            go.countDown();
            fa.get(10, TimeUnit.SECONDS);
            fb.get(10, TimeUnit.SECONDS);
            assertEquals(1, wins.get());
            assertEquals(8L, repo.loadVersion("o-17"));
        } finally {
            go.countDown();
            pool.shutdownNow();
        }
    }
}

interface ConditionalOrderRepository {
    void create(String id, String status, long version);
    boolean changeIfVersion(String id, long expected, String status);
    long loadVersion(String id);
}
~~~

**Lưu ý:** đây là một **abstract contract test**, cần tạo subclass cấp implementation thật qua `repository()` trước khi có thể chạy. Mỗi test phải dùng namespace/ID riêng hoặc dọn dữ liệu trước và sau. Test nên có deadline ngắn, kiểm tra kết quả cuối và lỗi driver; không dựa hoàn toàn vào `Thread.sleep()` để tạo tranh chấp.

Nếu muốn kiểm tra **read–modify–write**, barrier nên đặt **sau khi cả hai worker đọc được cùng snapshot** và trước lệnh ghi. Barrier trước lời gọi CAS giúp thử khả năng hai cập nhật cạnh tranh, nhưng không nhất thiết chứng minh bước đọc của cả hai diễn ra đồng thời.

### 12.3. Ma trận test nên có

| Kịch bản | Kỳ vọng |
| --- | --- |
| Hai CAS cùng `expectedVersion=7` | Chỉ một applied; request thua thấy conflict |
| Hai `$inc` khác operation | Kết quả cộng đủ cả hai |
| Retry cùng một operation sau timeout | Không áp dụng side effect hai lần nếu hợp đồng idempotent |
| Ghi ở tenant khác | Không sửa được tài nguyên thuộc tenant khác |
| CAS trên entity không tồn tại | Phân loại not found/condition failure chính xác |
| MongoDB `replaceOne` snapshot cũ | Không ghi đè nếu filter có version |
| Redis WATCH bị key khác client đổi | `EXEC` không thực thi thay đổi đã chuẩn bị |
| Cassandra LWT trên cùng partition | Một condition thành công; kết quả khác không được ghi đè |
| Neo4j transaction gặp version conflict | Transaction thua rollback cả thay đổi version |
| Hai transaction sửa hai record nhưng invariant chung | Phát hiện và ngăn write skew theo thiết kế |
| Consumer nhận event cũ sau event mới | Không đảo trạng thái projection về version cũ |
| Lệnh ghi đạt server nhưng mất response | Có kịch bản đối soát, không kết luận thất bại mù quáng |

Mock giúp kiểm tra validation và mapping lỗi, nhưng **không thay thế kiểm thử với database/driver thật** cho tính nguyên tử, khóa, LWT, transaction retry và failover. Với stress test, theo dõi số thao tác thành công, conflict, timeout, deadlock và độ trễ p95/p99 dưới tải có tranh chấp cao.

## 13. Tình huống thực hành: tránh bán vượt tồn kho

Một cửa hàng có 3 đơn vị hàng cho sản phẩm `sku-7`. Hàng được bán qua API nhiều instance Java. Dữ liệu nguồn:

~~~json
{
  "tenantId": "shop-a",
  "sku": "sku-7",
  "available": 3,
  "version": 12
}
~~~

Ba người dùng có thể bấm mua gần như cùng lúc. Một đơn mua số lượng `2`, hai đơn còn lại mỗi đơn mua `1`.

### 13.1. Sai lầm ban đầu

Mỗi request:

1. Đọc `available`.
2. Nếu `available >= qty`, tính `available - qty` trong Java.
3. Ghi giá trị mới vào database.

Nếu các request cùng đọc `available=3`, kết quả có thể sai: hệ thống xác nhận tổng số đơn đặt vượt số lượng thực tế, hoặc ghi đè khiến số lượng còn lại trông vẫn hợp lý nhưng thực tế đã cấp phát quá nhiều.

### 13.2. Một thao tác nguyên tử có điều kiện tại nguồn

Nếu MongoDB là nguồn bảo vệ tồn kho, có thể dùng:

~~~javascript
db.stock.updateOne(
  {
    tenantId: "shop-a",
    sku: "sku-7",
    available: { $gte: 2 }
  },
  {
    $inc: { available: -2, version: 1 }
  }
);
~~~

**Ý nghĩa:** chỉ trừ 2 nếu ngay tại thời điểm ghi `available >= 2`. Việc kiểm tra và trừ nằm trong một atomic update của một document. Với hai yêu cầu cùng muốn trừ 2 từ 3, một lần có thể thành công, lần còn lại không còn đủ điều kiện; không ghi `available=-1`.

Nếu một đơn thực tế gồm **nhiều SKU** và yêu cầu “đặt toàn bộ hoặc không SKU nào”, một cập nhật đơn document không đủ. Cần thiết kế transaction của nguồn hoặc mô hình đặt chỗ/reservation có đối soát, timeout và bù trừ phù hợp.

**Lỗ hổng còn lại:** nếu client retry nguyên lệnh sau khi lần đầu đã trừ thành công nhưng chưa nhận ACK, và còn đủ số lượng cho lần hai, tồn kho có thể bị trừ **hai lần**. Muốn đặt một đơn chính xác một lần, phải gắn kết **reservation/order ID ổn định** với kết quả trừ kho theo cơ chế idempotency đủ bền vững.

### 13.3. Nếu dùng các kho khác

| Hệ lưu trữ nguồn | Cơ chế cần cân nhắc | Điều cần thận trọng |
| --- | --- | --- |
| MongoDB | `$inc` cùng filter `available >= qty` trên một document; transaction khi nhiều document | Idempotency và contention trên SKU nóng |
| Redis | Lua/script hoặc transaction kết hợp kiểm tra và trừ trong một key/slot | Không lấy cache làm bằng chứng tồn kho nguồn bền vững nếu còn nguồn khác |
| Cassandra | LWT/CAS trên row giữ invariant hoặc thiết kế reservation phù hợp | Regular QUORUM không phải CAS; nhiều partition không atomic mặc định |
| Neo4j | Transaction với khóa và kiểm tra thuộc tính tồn kho trên node nguồn | Không tách kiểm tra và ghi qua các session độc lập |

### 13.4. Câu hỏi vận dụng

1. Nếu hai request cùng đọc `version=12`, phiên bản nào được ghi thành công khi dùng CAS? Request thua nên làm gì?
2. Tại sao `available: {$gte: qty}` và `$inc` trong cùng một MongoDB update an toàn hơn `find()` rồi `save()`?
3. Khi một request giữ Redis lock nhưng xử lý chậm hơn TTL, chuyện gì có thể xảy ra? Cần gì nếu dùng lock với hệ ngoài?
4. Vì sao tăng Cassandra CL từ `ONE` lên `QUORUM` chưa đủ để bảo vệ điều kiện “không âm kho”?
5. Một transaction Neo4j đã commit có chứng minh Redis cache đã cập nhật chưa?
6. Một yêu cầu trừ kho timeout sau khi server áp dụng thao tác; làm sao tránh trừ lần nữa?
7. Nếu đặt một đơn chứa ba sản phẩm, bất biến nào đòi transaction hoặc quy trình reservation nhiều bước?

### 13.5. Hướng giải

- **Câu 1:** CAS cho phép thao tác dựa trên version 12 thắng một lần; version sau thành 13. Request thua đọc lại version/stock và xác minh nghiệp vụ trước khi thử lại.
- **Câu 2:** Filter kiểm tra điều kiện ngay trong cùng thao tác nguyên tử với `$inc`, loại bỏ cửa sổ TOCTOU.
- **Câu 3:** Khóa hết hạn, client khác có thể lấy khóa mới trong khi client cũ vẫn ghi; cần kiểm tra token/lease và có thể fencing tại nơi nhận ghi.
- **Câu 4:** Quorum chỉ điều khiển replica acknowledgement; LWT hoặc cơ chế điều kiện phù hợp mới bảo vệ trạng thái cạnh tranh trên row.
- **Câu 5:** Không. Cache/projection ở ngoài transaction nguồn có thể trễ và cần outbox/CDC hoặc invalidation có retry.
- **Câu 6:** Dùng order/reservation ID + idempotency record, đối soát thao tác đã áp dụng trước khi retry.
- **Câu 7:** Cần xác định tính nguyên tử của toàn bộ reservation nhiều SKU; nếu không thể có một transaction chung, phải thiết kế workflow có trạng thái và compensation/đối soát để tránh cấp phát sai.

## 14. Checklist khi thiết kế chống mất cập nhật

1. **Xác định invariant:** điều gì tuyệt đối không được sai (âm kho, trùng mã, đảo trạng thái, vượt số slot)?
2. **Chọn nguồn có thẩm quyền:** kho nào chịu trách nhiệm bảo vệ invariant, kho nào chỉ là cache/projection?
3. **Khoanh phạm vi nguyên tử:** một field, một key, một document, một partition, một node hay nhiều thực thể?
4. **Chọn thao tác phù hợp:** atomic increment, conditional update, OCC/CAS, LWT hoặc transaction/lock có phạm vi xác định.
5. **Đưa điều kiện vào thao tác ghi:** không chỉ kiểm tra trạng thái cũ trong Java rồi ghi vô điều kiện.
6. **Giữ presence khi PATCH:** field vắng mặt khác field `null`; tránh full replacement bằng snapshot cũ.
7. **Bảo vệ scope:** tenant/owner/authorization là điều kiện bắt buộc khi cập nhật.
8. **Phân loại kết quả:** applied, conflict, not found, timeout/unknown; không gộp mọi trường hợp vào một boolean nếu nghiệp vụ cần phân biệt.
9. **Thiết kế retry và idempotency:** cùng operation ID, kết quả bền vững, deadline, backoff, đối soát khi phản hồi bị mất.
10. **Kiểm tra contention thật:** hai request cùng version, nhiều request trên hot key/SKU, thay leader, lỗi mạng và replica lag.
11. **Quan sát và khôi phục:** metrics conflict/retry/unknown outcome, logs có correlation ID, rebuild projection và sửa chênh lệch.
12. **Không nhầm durability với concurrency:** ACK nhiều replica không thể thay điều kiện nghiệp vụ nguyên tử.

## Kết luận

**Lost update** xuất hiện khi nhiều yêu cầu dùng cùng trạng thái cũ và ghi đè lên nhau. Cách ngăn hiệu quả không phải chỉ tăng replication hay bọc code trong một hàm có tên `transaction`, mà là **chuyển điều kiện bảo vệ dữ liệu vào đúng thao tác nguyên tử tại nơi lưu trữ có thẩm quyền**. Trong Java, MongoDB hỗ trợ `$inc` và filter theo version trên một document; Redis có lệnh nguyên tử, WATCH/MULTI và Lua; Cassandra có LWT cho compare-and-set; Neo4j cung cấp transaction và cơ chế khóa cần được dùng đúng phạm vi. Với nhiều bản ghi hoặc nhiều kho, cần xác định invariant, transaction boundary, idempotency và quy trình đồng bộ/đối soát rõ ràng. Chỉ khi kết hợp tính đúng đắn của câu lệnh ghi với xử lý timeout, retry và kiểm thử cạnh tranh, hệ thống mới tránh được mất cập nhật dưới tải thực tế.
