# Xóa bản ghi, xóa có điều kiện và xóa mềm

Trong ứng dụng Java sử dụng NoSQL, thao tác “xóa” không chỉ là gọi `deleteById()`. Xóa một document MongoDB, một key Redis, một row Cassandra hoặc một node Neo4j có hậu quả khác nhau đối với truy vấn, quan hệ dữ liệu, replication, cache và quá trình thu hồi dung lượng. Nếu hai yêu cầu cùng sửa và xóa một bản ghi, việc thiếu điều kiện phiên bản còn có thể làm mất cập nhật. Nếu chỉ đánh dấu `deleted=true`, mọi truy vấn phải hiểu trạng thái đó và hệ thống vẫn cần chính sách lưu giữ, khôi phục hoặc xóa vĩnh viễn.

Bài học thuộc chương **Thao tác đọc ghi** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Nội dung hướng đến Java truy cập document, key–value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j, với trọng tâm là **xóa bản ghi, xóa có điều kiện và xóa mềm**. Người học cần hiểu tính nhất quán, giao dịch, chỉ mục, mở rộng và xử lý lỗi đi kèm mỗi chiến lược.

Sau bài học, người học có thể:

- Phân biệt xóa vật lý, xóa theo điều kiện, xóa mềm, hết hạn TTL và xóa theo chính sách lưu giữ.
- Thiết kế điều kiện xóa theo tenant, khóa chính, trạng thái và phiên bản để tránh xóa nhầm hoặc ghi đè thao tác đồng thời.
- Viết các thao tác xóa có kiểm soát qua MongoDB Java Driver, Redis/Lettuce, Cassandra CQL và Neo4j Cypher.
- Giải thích vì sao kết quả “không xóa được bản ghi nào” có nhiều nguyên nhân và vì sao timeout không chứng minh thao tác chưa được thực hiện.
- Đưa chính sách ẩn, khôi phục, purge, cache invalidation, audit và kiểm thử lỗi vào quy trình xóa.

## 1. Năm hành vi thường được gọi chung là “xóa”

| Hành vi | Điều thay đổi | Thích hợp khi | Điểm cần kiểm soát |
| --- | --- | --- | --- |
| **Xóa vật lý (hard delete)** | Bản ghi hoặc khóa không còn hiển thị qua truy vấn bình thường; dữ liệu vật lý có thể được thu hồi sau | Xóa cache, dữ liệu không còn cần hoặc bước purge cuối cùng | Quan hệ tham chiếu, tombstone/replica, backup, retry |
| **Xóa có điều kiện** | Chỉ xóa nếu điều kiện hiện tại còn đúng | Người dùng xóa đúng phiên bản đang xem; chỉ xóa draft | Điều kiện phải nằm trong thao tác nguyên tử/được bảo vệ bởi cơ chế concurrency phù hợp |
| **Xóa mềm (soft delete)** | Ghi trạng thái `DELETED`, `deletedAt` hoặc cờ tương đương; dữ liệu còn lưu | Cần khôi phục, đồng bộ với hệ khác, lịch sử nghiệp vụ | Mọi đường đọc, index, cache và quan hệ phải xử lý trạng thái xóa |
| **Hết hạn (TTL/expiration)** | Hệ lưu trữ tự đánh dấu/loại bỏ sau thời gian sống | Session, cache, dữ liệu có retention xác định | Thời điểm thu hồi không nhất thiết chính xác; không thay thế quy trình nghiệp vụ |
| **Purge theo chính sách** | Xóa vật lý sau retention/điều kiện hợp lệ | Dữ liệu đã xóa mềm, quá thời gian được phép giữ | Điều kiện chặn purge, job chạy lại an toàn, backup/snapshot và bằng chứng hoàn thành |

Các hành vi có thể kết hợp: yêu cầu xóa tài khoản **đánh dấu xóa mềm ngay**, ngừng phục vụ các truy vấn và kích hoạt tác vụ làm sạch, rồi **purge** khi đủ điều kiện. Ngược lại, một key cache có thể bị `DEL` ngay mà không cần soft delete.

Cần phân biệt **xóa logic thành công** và **byte đã bị thu hồi khỏi ổ đĩa/bộ nhớ**. Chẳng hạn, `UNLINK` của Redis làm key biến mất khỏi không gian truy cập nhưng việc thu hồi bộ nhớ có thể hoàn tất sau; `DELETE` trong Cassandra tạo tombstone; MongoDB TTL xóa bất đồng bộ; bản sao lưu có vòng đời riêng. Do đó, một kết quả API `204 No Content` không thể mặc nhiên là bằng chứng mọi bản sao vật lý đã biến mất.

## 2. Xác định ranh giới và điều kiện nghiệp vụ trước khi xóa

Xét tài liệu của một tenant:

```json
{
  "tenantId": "TENANT-7",
  "documentId": "DOC-42",
  "status": "DRAFT",
  "version": 12,
  "deletedAt": null,
  "createdBy": "USER-3"
}
```

Ba API có thể có yêu cầu khác nhau:

- `DELETE /documents/DOC-42`: người có quyền yêu cầu xóa tài liệu; có thể là xóa mềm.
- `DELETE /documents/DOC-42?expectedVersion=12`: chỉ xóa nếu phiên bản không thay đổi kể từ lúc đọc.
- Job purge: chỉ xóa vật lý khi `deletedAt` đủ cũ, không có yêu cầu giữ dữ liệu và bản ghi chưa được khôi phục.

Không nên chỉ lọc bằng `documentId` trong hệ đa tenant nếu ID chỉ duy nhất bên trong tenant. Cũng không nên lấy `tenantId` do client gửi rồi tin ngay: application phải suy ra tenant/phạm vi truy cập từ ngữ cảnh xác thực, sau đó adapter dùng nó làm điều kiện.

### Bất biến cần giữ

1. **Quyền xóa:** người gọi được phép thực hiện trên đối tượng cụ thể.
2. **Đúng bản ghi:** khóa và phạm vi tenant xác định đúng đối tượng.
3. **Đúng trạng thái:** chẳng hạn chỉ cho xóa `DRAFT`, còn `PUBLISHED` cần quy trình thu hồi khác.
4. **Đúng phiên bản:** nếu có sửa đổi đồng thời, lệnh xóa dựa trên bản cũ phải báo xung đột.
5. **Đúng chính sách dữ liệu:** không purge khi có điều kiện giữ lại hợp lệ; ngược lại không giữ dữ liệu quá mức đã cam kết.
6. **Đúng liên kết:** cache, read model, chỉ mục, quan hệ đồ thị và hệ thống phụ nhận được tín hiệu thay đổi.

Thao tác `findById() → if (version == 12) deleteById()` là **hai bước độc lập**, có khoảng trống cho một lệnh sửa xen vào. Điều kiện cần được đưa vào cùng lệnh xóa hoặc thực hiện trong giao dịch/cơ chế khóa bảo đảm đúng concurrency semantics.

### Kết quả xóa nên có ý nghĩa gì?

`deletedCount = 1` có thể xác nhận một lệnh xóa vật lý tìm thấy bản ghi phù hợp trong phạm vi thao tác của database. `deletedCount = 0` **không phân biệt** bản ghi không tồn tại, đã bị xóa, sai tenant, thiếu quyền hay phiên bản đã thay đổi. Tầng application có thể đọc lại theo quyền truy cập để phân loại hoặc cố tình không tiết lộ sự tồn tại của dữ liệu.

Xóa là thao tác **idempotent theo trạng thái đích** nếu gửi lại cùng yêu cầu vẫn dẫn đến “bản ghi không còn hoạt động”. Điều đó không có nghĩa mỗi lần phải trả cùng mã HTTP, hoặc mọi tác dụng phụ (sự kiện, thanh toán, xóa liên kết) tự động idempotent. Cần dùng operation ID và cơ chế khử trùng lặp khi tác dụng phụ quan trọng.

## 3. MongoDB: deleteOne, điều kiện phiên bản và soft delete

MongoDB cho phép `deleteOne(filter)`, `deleteMany(filter)` và thao tác `updateOne` để đánh dấu xóa. Bộ lọc là điểm quan trọng nhất: phải chứa khóa, tenant, điều kiện trạng thái/phiên bản khi yêu cầu nghiệp vụ cần.

### Xóa vật lý theo ID và tenant

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.DeleteResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

public final class MongoDeleteExample {
    private final MongoCollection<Document> documents;

    public MongoDeleteExample(MongoCollection<Document> documents) {
        this.documents = documents;
    }

    // true nghĩa là lệnh này đã xóa đúng một document.
    public boolean hardDelete(String tenantId, String documentId) {
        DeleteResult result = documents.deleteOne(
            and(eq("tenantId", tenantId), eq("_id", documentId))
        );
        return result.getDeletedCount() == 1;
    }
}
```

Ví dụ giả định `_id` duy nhất toàn collection và là `documentId`. Nếu hệ thống mã hóa `_id` dưới dạng `tenantId:documentId` hoặc dùng `ObjectId`, filter phải khớp kiểu và quy tắc đó. Không dùng chuỗi ID sai kiểu để truy vấn rồi kết luận dữ liệu không tồn tại.

### Xóa có điều kiện theo phiên bản và trạng thái

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

public boolean deleteDraftIfUnchanged(
        String tenantId, String documentId, long expectedVersion) {
    return documents.deleteOne(and(
        eq("_id", documentId),
        eq("tenantId", tenantId),
        eq("status", "DRAFT"),
        eq("version", expectedVersion),
        eq("deletedAt", null)
    )).getDeletedCount() == 1;
}
```

Đoạn method là minh họa được đặt trong repository có trường `documents` như ở ví dụ trên. MongoDB thực hiện xóa **một document** theo filter một cách nguyên tử; nếu phiên bản hoặc trạng thái không còn khớp thì bản ghi không bị xóa. `eq("deletedAt", null)` trong MongoDB khớp với giá trị `null` hoặc trường không có; nếu hệ thống cần phân biệt hai trạng thái đó, phải thiết kế filter khác.

Khi phải xóa nhiều document liên quan với yêu cầu nguyên tử, hãy cân nhắc transaction theo khả năng cụ thể của MongoDB và tải thực tế. Xóa một đơn bằng `deleteOne` không tự xóa các document lịch sử ở collection khác.

### Xóa mềm với cập nhật nguyên tử

```java
import java.time.Instant;
import java.util.Date;
import com.mongodb.client.result.UpdateResult;

import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public boolean softDeleteIfUnchanged(
        String tenantId, String documentId,
        long expectedVersion, String actorId, Instant now) {
    UpdateResult result = documents.updateOne(
        and(
            eq("_id", documentId),
            eq("tenantId", tenantId),
            eq("version", expectedVersion),
            eq("deletedAt", null)
        ),
        combine(
            set("deletedAt", Date.from(now)),
            set("deletedBy", actorId),
            set("status", "DELETED"),
            inc("version", 1)
        )
    );
    return result.getModifiedCount() == 1;
}
```

Đây là một lệnh `updateOne`: dấu thời gian, người thực hiện, trạng thái và version cùng được cập nhật nguyên tử trong **một document**. Trong code thật, `actorId` phải được xác thực trước đó và `now` cần chính sách thời gian rõ ràng; có thể dùng thời gian server nếu cần tránh lệch đồng hồ. Mọi đường ghi cập nhật document phải tuân thủ version và chính sách không sửa đối tượng đã xóa, nếu không một đường ghi khác vẫn có thể cập nhật hoặc “hồi sinh” bản ghi.

Truy vấn thường ngày cần bỏ dữ liệu đã xóa mềm:

```java
Document live = documents.find(and(
    eq("_id", documentId),
    eq("tenantId", tenantId),
    eq("deletedAt", null)
)).first();
```

Cần có chỉ mục phù hợp các bộ lọc thực tế: tenant, trạng thái còn hiệu lực, thứ tự sắp xếp. Các trường `deletedAt`, `status`, `purgeAfter` cũng có thể được đưa vào thiết kế index tùy tỷ lệ bản ghi đã xóa. Không nên mặc định tạo mọi tổ hợp index: mỗi index chiếm dung lượng và làm tăng chi phí ghi.

### TTL index có phải là lệnh xóa mềm?

Không. TTL index của MongoDB có thể hỗ trợ **purge vật lý tự động** sau hạn, ví dụ document đã được đánh dấu xóa có trường ngày `purgeAfter`:

```javascript
db.documents.createIndex(
  { purgeAfter: 1 },
  { expireAfterSeconds: 0 }
);
```

`purgeAfter` phải là giá trị ngày phù hợp; những document không có ngày hạn hợp lệ sẽ không bị TTL xử lý theo cách mong muốn. TTL deletion là cơ chế nền, không có cam kết xóa đúng tại mili giây hết hạn. Trước khi dùng TTL cho dữ liệu có chính sách giữ lại phức tạp, cần xét khả năng hủy purge, audit, backup, và việc job phải xác nhận điều kiện mới nhất ngay trước xóa. Nếu cần kiểm tra điều kiện nghiệp vụ tại thời điểm purge, một job xóa có filter theo điều kiện thường linh hoạt hơn TTL đơn thuần.

## 4. Redis: DEL, UNLINK và xóa theo điều kiện qua script

Redis chủ yếu truy cập dữ liệu theo **key**. `DEL key` xóa key khỏi keyspace, trả số key đã xóa. `UNLINK key` cũng làm key không còn truy cập được, nhưng có thể giải phóng bộ nhớ bất đồng bộ, hữu ích khi giá trị lớn.

```text
DEL cart:tenant7:user3
UNLINK cache:document:tenant7:DOC-42
EXPIRE session:abc 0
```

Lệnh `EXPIRE key 0` làm key hết hạn tức thời; nó **không** tương đương lưu dấu xóa mềm và không tạo một đối tượng có thể khôi phục. Thực tế của việc dọn bộ nhớ vẫn phụ thuộc cơ chế Redis.

Một ví dụ Java dùng Lettuce:

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisKeyDeleteExample {
    public static long removeCacheKey(RedisClient client, String key) {
        // Thường tái sử dụng connection phù hợp trong ứng dụng;
        // ví dụ này minh họa vòng đời một lần gọi.
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            return connection.sync().del(key);
        }
    }
}
```

Cách dễ mắc lỗi là:

```text
GET version
if version == expectedVersion:
    DEL key
```

Hai lệnh qua mạng là hai thao tác riêng; một client khác có thể cập nhật key giữa `GET` và `DEL`. Với dữ liệu thể hiện bằng Redis hash có field `version`, có thể dùng một Lua script để đọc và xóa atomically trên một Redis node:

```lua
-- KEYS[1]: khóa hash; ARGV[1]: version mong đợi ở dạng chuỗi.
local actual = redis.call('HGET', KEYS[1], 'version')
if not actual then
  return 0   -- không có key/field version
end
if actual ~= ARGV[1] then
  return -1  -- xung đột phiên bản
end
redis.call('DEL', KEYS[1])
return 1     -- đã xóa
```

Lettuce có thể gọi script qua `RedisCommands.eval(...)` và nhận mã kết quả; ứng dụng phải ánh xạ `1`, `0`, `-1` thành kết quả nghiệp vụ. Script này giả định mọi thao tác ghi thay đổi hash đều **tăng version theo cùng hợp đồng**. Nếu một writer khác có thể `SET` hoặc tạo lại key mà không kiểm tra version, bảo vệ bằng script này vẫn chưa đầy đủ.

Với Redis Cluster, script chỉ được thao tác các key tương ứng trong phạm vi slot được phép; khi cần nhiều key, quy ước hash tag phải phù hợp. Tính nguyên tử của một script không biến nó thành giao dịch phân tán bền vững giữa Redis và MongoDB; khi failover hoặc timeout vẫn phải định nghĩa tính idempotent và xác minh trạng thái.

### Redis có soft delete không?

Redis không có ngữ nghĩa soft delete tích hợp cho đối tượng nghiệp vụ. Ứng dụng có thể giữ hash `document:{id}` và ghi `deletedAt`, `version`, hoặc lưu một **tombstone key** có TTL để ngăn cache cũ được tạo lại trong một khoảng thời gian. Nhưng các cách đó là **giao thức của ứng dụng**, cần mọi đường đọc/ghi tôn trọng và không tự động bảo vệ nguồn dữ liệu ở kho khác.

Đặc biệt, nếu Redis chỉ là cache, nên xóa/invalidate cache sau khi **nguồn dữ liệu chuẩn** đã cập nhật. Đổi TTL của cache thành vài giây không bảo đảm một bản ghi đã xóa sẽ không được phục hồi từ request cũ đang chạy; thiết kế có thể cần version, event ID và điều kiện ghi lại cache.

## 5. Cassandra: DELETE tạo tombstone, điều kiện dựa trên LWT

Trong Cassandra, `DELETE` không đơn thuần gỡ byte ngay lập tức. Thao tác xóa được biểu diễn bằng **tombstone** để các replica biết dữ liệu cũ đã bị xóa; compaction và cơ chế quản lý tombstone quyết định lúc nào dung lượng được thu hồi an toàn. TTL cũng tạo dữ liệu đã hết hạn cần được xử lý trong quá trình này.

Giả sử có bảng tra một ghi chú theo tenant và ID:

```sql
CREATE TABLE notes_by_id (
    tenant_id text,
    note_id uuid,
    content text,
    status text,
    version bigint,
    deleted_at timestamp,
    PRIMARY KEY ((tenant_id, note_id))
);
```

### Xóa row theo khóa chính

```sql
DELETE FROM notes_by_id
WHERE tenant_id = ? AND note_id = ?;
```

Muốn xác định đúng row/partition cần biết khóa chính. Một API `DELETE WHERE status='DRAFT'` không có khóa partition không phải truy vấn Cassandra thông thường để quét rồi xóa toàn bộ các row phù hợp; phải thiết kế read/index model và xử lý theo batch an toàn, mỗi bước có khóa xác định.

### Conditional delete và lightweight transaction

Nếu yêu cầu “chỉ xóa khi version còn bằng 12”, có thể dùng điều kiện CQL:

```sql
DELETE FROM notes_by_id
WHERE tenant_id = ? AND note_id = ?
IF version = ?;
```

Điều kiện `IF version = ?` sử dụng cơ chế **lightweight transaction (LWT)** và có overhead đồng thuận, khác với `DELETE` thông thường. Driver trả thông tin `[applied]`; nếu `false`, việc xóa không được áp dụng do điều kiện không đúng. Nên dùng LWT cho những bất biến thực sự cần điều kiện, đồng thời thử latency, contention và giới hạn lưu lượng.

Không phải mọi loại batch của Cassandra đều cho transaction cách ly kiểu RDBMS. Một LWT trên bảng nguồn không tự bảo đảm xóa đồng thời các bản sao đọc ở nhiều bảng hoặc ở Redis.

### Xóa mềm dưới dạng cập nhật có điều kiện

```sql
UPDATE notes_by_id
SET status = 'DELETED',
    deleted_at = ?,
    version = ?
WHERE tenant_id = ? AND note_id = ?
IF version = ?;
```

Ứng dụng truyền `newVersion = oldVersion + 1`, và chỉ coi thành công khi `[applied] = true`. Nếu cần chống xóa lại, thêm điều kiện trạng thái phù hợp trong biểu thức `IF`; kiểm tra chính xác cú pháp được hỗ trợ ở phiên bản Cassandra đang dùng.

Lưu ý rằng Cassandra **không tối ưu cho truy vấn lọc tất cả ghi chú theo cờ `deleted_at IS NULL`** nếu bảng không được thiết kế cho đường đọc đó. Một read table `active_notes_by_owner` có thể hỗ trợ truy vấn phổ biến, nhưng việc cập nhật bản chiếu phải giải quyết tính nhất quán và eventual cleanup.

### Tombstone và nguy cơ khi khối lượng xóa lớn

- Xóa nhiều cột/row hoặc TTL hàng loạt có thể làm tăng tombstone, gây chi phí đọc và compaction.
- Việc thu hồi phụ thuộc chính sách compaction, thời gian giữ tombstone, trạng thái sửa chữa đồng bộ giữa các replica và phiên bản cấu hình; không đặt giả định “xóa xong dung lượng giảm ngay”.
- Cần kiểm tra lịch repair và chính sách garbage collection của cluster. Thu hồi tombstone quá sớm trong môi trường replica không đồng bộ có thể làm dữ liệu cũ xuất hiện lại ở một số tình huống.
- Cần thử nghiệm kịch bản đọc khoảng thời gian có nhiều tombstone, giám sát tombstone warnings, p95/p99 latency và disk headroom khi retention áp dụng đồng loạt.

Một quá trình xóa hàng triệu sự kiện nên được thiết kế theo retention/bucket, tránh chiến dịch xóa một tập cực lớn theo cách gây nghẽn các replica; cân nhắc chiến lược table/partition/time-window phù hợp với workload và phiên bản engine.

## 6. Neo4j: xóa node, xóa relationship và hậu quả trên đồ thị

Trong Neo4j, một node có thể liên kết với nhiều node khác. `DELETE n` chỉ thành công khi node không còn relationship; `DETACH DELETE n` xóa cả relationship nối với node đó. Vì vậy, “xóa một người dùng” có thể làm biến mất rất nhiều cạnh `FOLLOWS`, `OWNS` hoặc `LIKES`, ảnh hưởng những truy vấn liên quan.

### Xóa node có điều kiện

```cypher
MATCH (d:Document {tenantId: $tenantId, id: $documentId})
WHERE d.version = $expectedVersion
  AND d.deletedAt IS NULL
DETACH DELETE d
RETURN count(*) AS deletedCount
```

`MATCH` và `WHERE` xác định node đủ điều kiện; `DETACH DELETE` xóa node cùng các relationship đang nối với nó. Hãy đặc biệt thận trọng với node có bậc cực cao: xóa nhiều cạnh trong một thao tác có thể tốn tài nguyên, giữ lock lâu và tác động mạnh đến lưu lượng.

Khi yêu cầu **compare-and-delete** chịu cạnh tranh cập nhật nghiêm ngặt, cần kiểm tra ngữ nghĩa khóa/transaction của Neo4j cho toàn bộ chuỗi đọc–kiểm tra–xóa. Chỉ dựa vào một điều kiện phiên bản đọc trước mà không thiết kế concurrency cùng các writer khác có thể vẫn có tình huống tranh chấp. Các đường ghi phải tuân cùng hợp đồng phiên bản và quy trình transaction, có thể cần khóa ghi/kiểm tra lại khi giữ lock.

### Xóa mềm node

```cypher
MATCH (d:Document {tenantId: $tenantId, id: $documentId})
WHERE d.deletedAt IS NULL
SET d.deletedAt = datetime(),
    d.status = 'DELETED'
RETURN d.id AS documentId, d.deletedAt AS deletedAt
```

Node và relationship vẫn còn; truy vấn đọc phải loại bỏ node đã xóa mềm, kể cả ở **trung gian đường duyệt**. Ví dụ:

```cypher
MATCH (a:User {id: $userId})-[:FOLLOWS]->(b:User)
WHERE a.deletedAt IS NULL AND b.deletedAt IS NULL
RETURN b.id AS followedUserId
```

Chỉ lọc node ở điểm xuất phát mà quên node đích có thể khiến người dùng đã xóa mềm vẫn xuất hiện trong danh sách/đề xuất. Với truy vấn nhiều bước, quy tắc lọc phải áp dụng tương ứng cho node và relationship liên quan.

Nếu phải xóa vật lý đồ thị lớn, xác định rõ policy cho mỗi loại cạnh (xóa, chuyển quyền sở hữu, giữ dữ liệu tổng hợp hay giữ audit tối thiểu) rồi lập kế hoạch theo đợt. Không gọi `DETACH DELETE` cho node nghiệp vụ quan trọng khi chưa hiểu ý nghĩa của các quan hệ đang bị xóa.

### Java Driver và transaction

Với Neo4j Java Driver, đặt truy vấn Cypher trong session/transaction phù hợp, truyền parameter thay vì ghép chuỗi ID vào câu lệnh:

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jDocumentDeletion {
    private final Driver driver;

    public Neo4jDocumentDeletion(Driver driver) {
        this.driver = driver;
    }

    public long delete(String tenantId, String id, long version) {
        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var record = tx.run(
                    "MATCH (d:Document {tenantId:$tenantId, id:$id}) " +
                    "WHERE d.version=$version AND d.deletedAt IS NULL " +
                    "DETACH DELETE d RETURN count(*) AS deletedCount",
                    parameters("tenantId", tenantId, "id", id, "version", version)
                ).single();
                return record.get("deletedCount").asLong();
            });
        }
    }
}
```

Đây là ví dụ truy vấn và quản lý session, không phải giải pháp concurrency đầy đủ cho mọi graph. `executeWrite` có thể tự retry transaction function đối với một số lỗi transient; phần callback cần tránh tác dụng phụ không idempotent ngoài database. Nếu logic còn phải gọi dịch vụ khác, không nhúng lời gọi ngoài vào callback rồi giả định mọi lần retry chỉ chạy đúng một lần.

## 7. Soft delete là một vòng đời nghiệp vụ, không chỉ một cột

Một tài liệu có thể đi qua các trạng thái:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: Tạo mới
    ACTIVE --> DELETED: Yêu cầu xóa
    DELETED --> ACTIVE: Khôi phục (nếu được phép)
    DELETED --> PURGE_PENDING: Hết thời hạn khôi phục
    PURGE_PENDING --> PURGED: Đã xử lý xóa vật lý
    PURGE_PENDING --> DELETED: Hoãn do điều kiện giữ dữ liệu
    PURGED --> [*]
```

Đây là **state machine ví dụ**, không bắt buộc mọi hệ có đủ năm trạng thái. Điều cần thiết là xác định chính sách: ai được xóa, ai được khôi phục, khi nào mất quyền khôi phục, điều kiện nào chặn purge và kết quả nào có thể kiểm chứng.

Một thiết kế soft delete có thể dùng các trường:

| Trường | Vai trò | Lưu ý |
| --- | --- | --- |
| `deletedAt` | Mốc thời gian ẩn bản ghi | Timezone và precision rõ ràng |
| `deletedBy` | Tác nhân thực hiện | Tránh giữ dữ liệu cá nhân vượt chính sách |
| `deleteReason` | Mã lý do nghiệp vụ/audit | Giới hạn và kiểm soát quyền truy cập |
| `version` | Chống update/restore cạnh tranh | Mọi writer phải tuân cùng quy tắc |
| `purgeAfter` | Thời điểm sớm nhất được purge | Phải xét thay đổi chính sách trước khi xóa |
| `lifecycleStatus` | ACTIVE/DELETED/PURGE_PENDING | Tránh các kết hợp mâu thuẫn với `deletedAt` |

**Xóa mềm không tự bảo đảm quyền riêng tư**: dữ liệu vẫn có thể tồn tại trong database, backup, log, cache, bản sao đọc và kho phân tích. Khi yêu cầu xóa dữ liệu thực sự, hệ thống phải định nghĩa phạm vi xóa, thời hạn lưu giữ, ngoại lệ hợp lệ, xử lý backup/archive và bằng chứng thực hiện phù hợp chính sách áp dụng.

### Mọi đường đọc đều phải thống nhất

Kiểm tra không chỉ API lấy một bản ghi theo ID mà cả:

- Trang danh sách, tìm kiếm, aggregation, export và báo cáo.
- Job nền, event consumer, truy vấn graph đi qua node/relationship.
- Cache, search index, read model và dữ liệu được nhân bản sang kho khác.
- API khôi phục và API dành cho quản trị, vốn có thể **cố ý** được phép thấy bản ghi xóa mềm sau bước kiểm tra quyền riêng.

Để tránh quên điều kiện lọc, repository/query service nên có các phương thức thể hiện ý định như `findActiveById`, `findDeletedForRestore`, `findPurgeCandidates`. Không nên tạo một filter ngầm mà admin hoặc purge job vô tình bỏ qua được mà thiếu kiểm soát quyền.

### Unique key và khôi phục

Giả sử email phải duy nhất trong tenant. Sau soft delete, có cho người khác đăng ký lại email đó hay không? Nếu cho tái sử dụng nhưng bản ghi cũ được khôi phục, hai đối tượng sẽ xung đột. Phải xác định trước chính sách unique key, chỉ mục unique/partial phù hợp engine, hành vi khôi phục khi key đã bị chiếm và cách thông báo xung đột. Không thể giải quyết vấn đề chỉ bằng cờ `deletedAt`.

## 8. Xóa một đối tượng khi có cache, read model và dữ liệu liên quan

Giả sử MongoDB là nguồn của hồ sơ, Redis cache hồ sơ, Cassandra giữ read table và Neo4j lưu quan hệ. Một luồng có thể là:

```text
DELETE /profiles/{id} (expectedVersion = 8)
    |
    v
Kiểm tra quyền, trạng thái và yêu cầu giữ dữ liệu
    |
    v
MongoDB: đánh dấu DELETED + version=9
         + outbox event trong giao dịch phù hợp
    |
    v
Phát ProfileDeleted(id, version=9, operationId)
    |---------------------|-----------------------|
    v                     v                       v
Redis: invalidate      Cassandra: gỡ khỏi     Neo4j: ẩn/gỡ
cache tương ứng        bảng truy vấn         các quan hệ phù hợp
    |                     |                       |
    +---------------------+-----------------------+
                          |
                          v
            Monitor lag, retry idempotent, reconcile
                          |
                          v
             Purge sau khi đủ điều kiện
```

Sơ đồ minh họa cách chia trách nhiệm; việc dùng tất cả bốn kho phải có lý do về workload. **Xóa nguồn thành công rồi xóa cache lỗi** là trạng thái bình thường cần được xử lý, không thể mong đợi một transaction tự bao phủ tất cả các hệ. Nếu yêu cầu ẩn ngay lập tức ở mọi API, đường đọc quan trọng có thể cần xác minh trạng thái tại nguồn hoặc tra cứu tombstone đáng tin cậy, thay vì chỉ dựa vào read model cập nhật bất đồng bộ.

### Bảo vệ khỏi “hồi sinh” khi sự kiện đến trễ

Chuỗi tình huống:

1. Event `ProfileUpdated(version=8)` đang nằm trong hàng đợi.
2. `ProfileDeleted(version=9)` đến và consumer xóa khỏi read model.
3. Event version 8 đến muộn, ghi lại bản ghi hoặc làm mới cache bằng dữ liệu cũ.

Cách xử lý là lưu/tôn trọng **phiên bản đơn điệu** hoặc tombstone có phiên bản ở read model, từ chối event cũ và thiết kế quy trình replay. Một entry cache bị `DEL` không lưu thông tin version; cần cơ chế ngăn writer cũ tạo lại nếu đường cập nhật cache được thực hiện bất đồng bộ. Định danh `operationId` giúp xử lý lặp sự kiện; thứ tự và version giúp xử lý sự kiện đến sai thứ tự.

### Xóa theo lô

Với yêu cầu xóa nhiều bản ghi, trước tiên liệt kê/định vị bằng khóa và phạm vi đã xác thực, ghi nhận phạm vi công việc, rồi thực hiện theo batch có giới hạn. Mỗi bước phải chịu retry và có checkpoint. Tránh `deleteMany({})`, xóa cả Redis keyspace hoặc `DETACH DELETE` không có điều kiện rõ ràng trên môi trường chung. Công việc xóa quy mô lớn cần đo tải, thời gian compaction/GC, tốc độ replica và ảnh hưởng đến truy vấn bình thường.

## 9. API và thiết kế Java: trả kết quả có ý nghĩa

Một contract ứng dụng có thể phân biệt:

```java
public enum DeleteOutcome {
    DELETED,
    ALREADY_DELETED,
    NOT_FOUND,
    VERSION_CONFLICT,
    NOT_ALLOWED
}

public interface DocumentDeletionService {
    DeleteOutcome delete(
        String authenticatedTenantId,
        String documentId,
        long expectedVersion,
        String operationId
    );
}
```

Không phải repository nào cũng có thể trả đủ năm kết quả chỉ từ **một** lệnh xóa. Ví dụ MongoDB `deletedCount=0` hoặc Cassandra `[applied]=false` yêu cầu kiểm tra bổ sung, trong phạm vi quyền truy cập, nếu application cần phân biệt `NOT_FOUND`, `ALREADY_DELETED` hay `VERSION_CONFLICT`. Kiểm tra bổ sung có thể quan sát trạng thái đã đổi lần nữa; thiết kế phải chấp nhận sự thật này hoặc sử dụng transaction/cơ chế điều phối nếu cần kết quả mạnh hơn.

Tầng HTTP có thể ánh xạ theo hợp đồng của API:

| Tình huống | Phản hồi minh họa | Lưu ý |
| --- | --- | --- |
| Xóa hoàn tất đồng bộ, không trả nội dung | `204 No Content` | Không có nghĩa mọi backup đã purge |
| Đã chấp nhận yêu cầu xóa bất đồng bộ | `202 Accepted` kèm mã theo dõi | Cần endpoint/status cho tiến độ và lỗi |
| Bản ghi không tồn tại hoặc không được phép tiết lộ | `404 Not Found` theo policy | Tránh lộ sự tồn tại của dữ liệu tenant khác |
| `If-Match`/ETag không khớp | `412 Precondition Failed` | Phù hợp HTTP conditional request; version khác có thể dùng 409 |
| Trạng thái nghiệp vụ không cho xóa | `409 Conflict` hoặc mã lỗi miền rõ ràng | Ví dụ không xóa đơn đã chốt sổ |
| Hệ lưu trữ tạm thời không xác định kết quả | Mã lỗi/response phù hợp API | Client dùng operationId để truy vấn trạng thái thay vì retry mù |

**Timeout không đồng nghĩa thất bại:** database có thể đã commit và chỉ phản hồi bị mất. Trước khi gửi lại một lệnh có tác dụng phụ, ứng dụng cần idempotency key, điều kiện phiên bản, tra cứu operation ID hoặc đọc lại trạng thái phù hợp. Đối với transaction function có retry tự động, code bên trong callback cũng phải tránh side effect bên ngoài transaction.

## 10. Kiểm thử xóa cần bao phủ những gì?

| Kịch bản | Kỳ vọng |
| --- | --- |
| Xóa bản ghi tồn tại và đúng quyền | Trạng thái đích được thực hiện, kết quả đúng |
| Xóa cùng ID lần thứ hai | Idempotency theo hợp đồng; không phát tác dụng phụ trùng ngoài ý muốn |
| Khác tenant dùng cùng documentId | Không được xóa/nhìn thấy dữ liệu của tenant kia |
| Version đã tăng trước yêu cầu xóa | Conditional delete không xóa bản mới |
| Bản ghi chuyển khỏi trạng thái được phép | Điều kiện trạng thái ngăn xóa |
| Xóa mềm rồi truy vấn danh sách/chi tiết | Đường đọc thông thường không thấy bản ghi |
| Xóa mềm rồi khôi phục | Khôi phục có quyền, trong thời hạn và không xung đột unique key |
| Cache/read model cập nhật chậm | Đường đọc có chính sách stale rõ ràng; consumer xử lý event đúng version |
| Timeout ngay sau khi database nhận lệnh | Retry hoặc truy vấn lại không gây xóa nhầm/tác dụng phụ lặp |
| Xóa nhiều bản ghi/TTL đồng loạt | Độ trễ, tombstone/compaction, bộ nhớ/đĩa và retry trong giới hạn |
| Backup hoặc bản sao tồn tại | Chính sách purge và retention được áp dụng và kiểm chứng theo phạm vi |

### Một bài thử concurrency quan trọng

Khởi tạo document có `version=5`. Hai client cùng đọc nó; client A cập nhật lên `version=6`, client B yêu cầu xóa với `expectedVersion=5`. Thử nghiệm phải chứng minh B **không** xóa trạng thái mới. Sau đó đảo thứ tự: B xóa mềm thành công, A cố cập nhật theo version 5; A phải thất bại hoặc phát hiện trạng thái đã xóa.

Ở MongoDB, có thể kiểm tra bằng conditional `updateOne`/`deleteOne`. Với Cassandra, dùng LWT và kiểm tra `[applied]`. Với Redis, thử script so version cùng các đường ghi tương ứng. Với Neo4j, kiểm tra cách transaction/lock và các writer cùng hợp đồng version xử lý concurrent operations; không chỉ dựa vào kết quả một truy vấn chạy tuần tự.

Tích hợp nên chạy trên database thật hoặc môi trường thử có semantics tương ứng, vì mock repository dễ bỏ sót race condition, tombstone, TTL, topology và behavior của driver.

## 11. Bài tập: xóa tài liệu trong hệ thống đa tenant

Một dịch vụ Java quản lý tài liệu có những yêu cầu sau:

- Tài liệu thuộc tenant và có các trường `documentId`, `status`, `version`, `deletedAt`, `updatedAt`.
- Chỉ người có quyền mới được xóa tài liệu ở trạng thái `DRAFT`.
- Mỗi tài liệu có lịch sử chỉnh sửa trong collection riêng; màn hình danh sách được cache tại Redis.
- Tài liệu xóa mềm có thể được khôi phục trong 14 ngày; sau đó có thể purge nếu không có điều kiện giữ lại.
- Dữ liệu mới có thể được đọc từ read model bất đồng bộ, và sự kiện cập nhật/xóa có thể đến sai thứ tự.

**Yêu cầu:**

1. Thiết kế filter xóa mềm nguyên tử trong MongoDB theo `tenantId`, `documentId`, `status`, `expectedVersion`, `deletedAt`.
2. Giải thích sự khác biệt giữa trả `modifiedCount=0` và trả `NOT_FOUND`; khi nào cần đọc lại và áp dụng chính sách không tiết lộ dữ liệu?
3. Nêu cách invalidate Redis và ngăn event chỉnh sửa cũ hơn event xóa làm hồi sinh cache.
4. Chọn cơ chế purge sau 14 ngày, phân biệt job xóa có kiểm tra điều kiện với TTL index; xác định tác động tới lịch sử chỉnh sửa, backup và audit.
5. Viết tối thiểu bốn test: xóa đúng quyền, xóa sai version, soft-deleted không xuất hiện trong danh sách, retry sau timeout.

**Gợi ý đối chiếu:** filter MongoDB có thể dùng `and(eq("tenantId", t), eq("_id", id), eq("status", "DRAFT"), eq("version", v), eq("deletedAt", null))`, rồi cập nhật `deletedAt`, `deletedBy` và tăng `version` trong cùng `updateOne`. `modifiedCount=0` chỉ xác nhận không có bản ghi thỏa điều kiện, không đủ phân loại nguyên nhân. Sau khi ghi nguồn thành công, phát event có `documentId`, `version`, `operationId`; read model/cache chỉ áp dụng sự kiện mới hơn và có thể giữ tombstone để chặn event cũ. Purge chạy bằng filter có kiểm tra thời hạn và chính sách giữ dữ liệu; nếu dùng TTL, chấp nhận tính bất đồng bộ và giới hạn kiểm tra nghiệp vụ. Hồ sơ xóa cần quy định phạm vi đối với comment, event, backup và log thay vì chỉ xóa document chính.

**Điểm cần nhớ:** thao tác xóa đáng tin cậy phải xác định đúng **đối tượng, quyền, trạng thái, phiên bản và chính sách vòng đời**. Hard delete, conditional delete, soft delete và TTL giải quyết những yêu cầu khác nhau; tính nguyên tử và hậu quả vật lý của chúng phụ thuộc engine. Trong hệ Java dùng nhiều kho NoSQL, kiểm soát retry, thứ tự sự kiện và những bản sao dữ liệu là điều kiện để xóa thật sự đúng nghĩa nghiệp vụ.

