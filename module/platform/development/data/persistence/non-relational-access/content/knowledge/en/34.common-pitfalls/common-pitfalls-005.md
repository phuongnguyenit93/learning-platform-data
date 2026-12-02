# Coi pipeline, batch hoặc danh sách lệnh là giao dịch nguyên tử

Trong hệ thống Java truy cập NoSQL, lập trình viên thường gom nhiều thao tác ghi thành một pipeline, một batch hoặc một danh sách lệnh để giảm round trip và cải thiện thông lượng. Từ đó nảy sinh một giả định nguy hiểm: **vì các lệnh được gửi cùng nhau, hoặc được gọi bằng một API, nên tất cả cùng thành công hoặc cùng thất bại**. Giả định này không đúng trong nhiều trường hợp.

Ví dụ, khi xác nhận một đơn hàng, dịch vụ cần (1) đánh dấu đơn `PAID`, (2) trừ tồn kho, (3) ghi một sự kiện vào outbox và (4) cập nhật cache. Nếu gửi cả bốn lệnh trong cùng một pipeline nhưng lệnh thứ ba thất bại, hai lệnh đầu đã có thể được áp dụng. Việc Java nhận về một exception không có nghĩa là hệ lưu trữ đã hoàn tác mọi thay đổi trước đó.

Bài học thuộc chương **Lỗi thường gặp** của module truy cập dữ liệu phi quan hệ. Ta sẽ phân biệt lợi ích về hiệu năng với bảo đảm nhất quán và phân tích các cơ chế tương ứng trong Redis, MongoDB, Cassandra, Neo4j, cùng cách xây dựng luồng ghi an toàn từ ứng dụng Java.

## 1. Một nhóm lệnh có thể đem lại những bảo đảm nào?

Đừng gộp các tính chất sau thành một:

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
| --- | --- | --- |
| **Batching** | Có gom nhiều lệnh để thực thi/gửi cùng nhau không? | `bulkWrite` trong MongoDB hoặc `BatchStatement` của Cassandra |
| **Pipelining** | Có gửi các lệnh liên tiếp mà chưa đợi kết quả từng lệnh không? | `RedisTemplate.executePipelined` |
| **Ordering** | Lệnh nào được thực hiện hoặc được dừng trước lệnh nào? | MongoDB bulk `ordered=true` |
| **Atomicity (nguyên tử)** | Có ranh giới mà trong đó toàn bộ thay đổi được áp dụng như một đơn vị, không để lại kết quả thành công một phần không? | Giao dịch MongoDB nhiều document khi đã cấu hình đúng |
| **Isolation (cô lập)** | Những truy cập đồng thời có thể quan sát trạng thái trung gian nào? | Các lệnh Redis trong `MULTI/EXEC` không bị lệnh khác chen vào |
| **Durability (bền vững)** | Khi nhận xác nhận thành công, dữ liệu tồn tại qua sự cố ở mức nào? | Phụ thuộc write concern, journal, persistence, replica/commit semantics |
| **Rollback** | Nếu một lệnh lỗi, các lệnh thành công trước đó có được hoàn tác không? | Redis `MULTI/EXEC` **không** tự rollback các lệnh đã thực thi thành công |
| **Idempotency** | Gửi lại cùng yêu cầu có làm thay đổi kết quả nhiều lần không? | Ghi với `requestId` duy nhất, chỉ áp dụng nếu chưa xử lý |

Một thao tác có thể có **thứ tự** mà không **nguyên tử**; có **nguyên tử** trong phạm vi một bản ghi nhưng không trong phạm vi cả batch; hoặc có **nguyên tử thực thi** mà không có **rollback** như giao dịch RDBMS.

**Nguyên tắc kiểm tra:** luôn viết rõ *ranh giới bảo đảm* theo đúng datastore, API, topology và phiên bản đang dùng. Các câu như “batch là transaction” hoặc “đã gửi cùng request thì rollback cùng nhau” đều thiếu điều kiện cần thiết.

## 2. Thấy lỗi không đồng nghĩa với không có thay đổi

Giả sử ứng dụng cần giảm tồn kho từ 10 xuống 9 và đánh dấu đơn hàng đã đặt:

~~~text
Lệnh A: inventory[item-7] = 9
Lệnh B: orders[order-52] = "PLACED"
~~~

Với hai lệnh độc lập, các trường hợp có thể xảy ra là:

| Kết quả A | Kết quả B | Trạng thái nghiệp vụ |
| --- | --- | --- |
| Thành công | Thành công | Hợp lệ nếu các kiểm tra khác đạt |
| Thành công | Thất bại | Tồn kho bị trừ nhưng đơn chưa được tạo |
| Thất bại | Thành công | Đơn xuất hiện mà tồn kho chưa được giữ |
| Không rõ do timeout | Không rõ do timeout | Không thể suy ra bằng exception; cần tra cứu và đối soát |

Sơ đồ sau minh họa cách ứng dụng mất kết nối khi một nhóm lệnh đang được thực thi:

~~~mermaid
sequenceDiagram
    participant Java as Ứng dụng Java
    participant DB as NoSQL store
    Java->>DB: Gửi lệnh A, B, C cùng batch
    DB->>DB: A thành công
    DB->>DB: B thành công
    Note over DB: C chưa chạy hoặc đang chạy
    DB--xJava: Mất kết nối trước phản hồi
    Note over Java: Timeout: không biết A/B/C đã áp dụng đến đâu
    Java->>DB: Gửi lại toàn bộ batch
    Note over DB: Có thể áp dụng trùng nếu lệnh không idempotent
~~~

Nếu lệnh A là `INCR counter`, việc gửi lại có thể tăng counter hai lần. Nếu lệnh B dùng `SET key=value` với cùng giá trị, gửi lại thường có tác động đơn giản hơn, nhưng kết quả còn phụ thuộc TTL, side effect và các cập nhật đồng thời. Một requestId/dedupe key bền vững và thao tác có điều kiện có thể giúp retry an toàn; `try/catch` hoặc cấu hình retry của driver không thể tự tạo bảo đảm nguyên tử.

## 3. Redis: pipeline khác `MULTI/EXEC` và khác Lua script

### 3.1. Pipelining tối ưu round trip, không tạo transaction

Redis pipelining cho phép client gửi nhiều lệnh mà không đợi trả lời ngay sau mỗi lệnh. Đây là tối ưu truyền thông. Không có bảo đảm rằng nhóm pipeline sẽ được áp dụng như một đơn vị all-or-nothing; lệnh từ client khác cũng có thể được thực thi xen giữa các nhóm lệnh theo cách Redis nhận và xử lý chúng.

Ví dụ Java với Spring Data Redis (mã minh họa, phụ thuộc kiểu serializer và cấu hình kết nối thực tế):

~~~java
List<Object> results = redisTemplate.executePipelined(
    (SessionCallback<Object>) ops -> {
        ops.opsForValue().set("order:52:status", "PAID");
        ops.opsForValue().increment("inventory:item-7:reserved");
        return null;
    }
);
~~~

Nếu lệnh `SET` thành công, còn `INCR` thất bại (ví dụ key chứa kiểu dữ liệu không tương thích), pipeline vẫn có thể để lại trạng thái mới ở `order:52:status`. Tùy Redis driver và cơ chế giải mã phản hồi, lỗi có thể được biểu diễn trong kết quả từng lệnh hoặc được ném thành exception cho cả lời gọi. Ứng dụng phải kiểm tra thông tin lỗi chi tiết khi được cung cấp và **đối soát trạng thái** nếu outcome không rõ; một exception không chứng minh các lệnh trước chưa chạy.

Một lỗi khác: gửi pipeline qua Redis Cluster có thể liên quan nhiều node/slot. Không có điểm commit nguyên tử chung chỉ vì Java đã gọi một API cho tất cả lệnh.

### 3.2. `MULTI/EXEC` ngăn lệnh khác chen vào, nhưng không rollback lỗi runtime

`MULTI` đưa các lệnh tiếp theo vào hàng đợi; `EXEC` yêu cầu Redis thực thi các lệnh đó liên tiếp. Không có lệnh Redis khác được thực thi xen giữa các lệnh trong lần `EXEC` ấy. Tuy nhiên Redis không có cơ chế tự hoàn tác những lệnh đã thành công khi một lệnh bên trong `EXEC` bị lỗi lúc thực thi.

~~~redis
SET inventory:item-7 "not-an-integer"
MULTI
SET order:52:status PAID
INCR inventory:item-7
EXEC
~~~

Kết quả điển hình là `SET` trong transaction thành công, còn `INCR` trả lỗi kiểu dữ liệu. Redis vẫn giữ trạng thái `PAID` vừa ghi. Đây là **nguyên tử về thực thi không xen kẽ**, nhưng **không có rollback khi lỗi runtime**.

Phân biệt hai loại lỗi:

- **Lỗi đưa lệnh vào hàng đợi** như cú pháp hoặc số tham số sai: Redis có thể từ chối `EXEC` cho transaction có lỗi khi queue (hành vi cụ thể phụ thuộc phiên bản và loại lỗi).
- **Lỗi khi đang thực thi lệnh** như `INCR` trên string không phải số: Redis tiếp tục thực thi các lệnh còn lại trong `EXEC`, không rollback lệnh thành công trước đó.

`DISCARD` hủy các lệnh **chưa thực thi** đang được xếp hàng; nó không phải cơ chế rollback cho một `EXEC` đã chạy.

### 3.3. `WATCH` bảo vệ điều kiện cạnh tranh, không cho rollback sau `EXEC`

`WATCH` theo dõi thay đổi trên key; nếu key đã bị thay đổi trước `EXEC`, transaction được hủy có điều kiện. Nó có ích cho optimistic concurrency, ví dụ đọc số dư, kiểm tra đủ tiền rồi thực hiện cập nhật với retry khi có cạnh tranh.

~~~text
WATCH wallet:A wallet:B
GET wallet:A
GET wallet:B
# Ứng dụng tính lại giá trị và kiểm tra điều kiện.
MULTI
SET wallet:A <giá-trị-mới>
SET wallet:B <giá-trị-mới>
EXEC
~~~

Các placeholder trong ví dụ phải được thay bằng giá trị đã kiểm tra và encode đúng. Nếu `EXEC` trả kết quả bị hủy do `WATCH`, ứng dụng cần đọc lại và thử lại có giới hạn. Nhưng `WATCH` vẫn **không biến lỗi runtime của một lệnh sau khi bắt đầu EXEC thành rollback**. Khi triển khai Redis Cluster, các thao tác nhiều key trong transaction phải đáp ứng điều kiện hash slot được hỗ trợ; không mặc định có transaction xuyên slot/node.

### 3.4. Lua script / Redis Functions: thực thi không xen kẽ, vẫn cần thiết kế lỗi

Một Lua script do Redis thực thi thường không bị lệnh client khác chen vào giữa, phù hợp cho kiểm tra điều kiện và cập nhật nhiều key trên phạm vi hỗ trợ. Nhưng nếu script đã ghi dữ liệu rồi phát sinh runtime error, các ghi trước đó không được tự động rollback.

Ví dụ an toàn hơn cho **một bộ đếm tồn kho**: kiểm tra tồn tại, loại dữ liệu và đủ số lượng *trước* khi thay đổi:

~~~lua
local qty = redis.call('GET', KEYS[1])
if not qty then
    return {err = 'INVENTORY_NOT_FOUND'}
end

local available = tonumber(qty)
local requested = tonumber(ARGV[1])
if not available or not requested or requested <= 0 then
    return {err = 'INVALID_QUANTITY'}
end
if available < requested then
    return {err = 'OUT_OF_STOCK'}
end

return redis.call('DECRBY', KEYS[1], requested)
~~~

Script này minh họa cách tránh một số lỗi nghiệp vụ trước khi ghi; nếu kết hợp thêm nhiều thao tác khác, phải kiểm tra trước các điều kiện có thể làm lệnh phía sau lỗi. Nó không thay thế idempotency cho trường hợp client timeout và retry sau khi script đã chạy. Với Redis Cluster, các `KEYS` liên quan phải thỏa yêu cầu key access/hash slot của script.

### 3.5. Chọn công cụ nào?

| Nhu cầu | Cơ chế phù hợp | Chú ý |
| --- | --- | --- |
| Tăng throughput của nhiều lệnh độc lập | Redis pipeline | Kiểm tra kết quả từng lệnh, thiết kế retry |
| Nhóm lệnh không xen kẽ tại Redis | `MULTI/EXEC` | Không có rollback runtime error |
| Đọc giá trị và cập nhật khi không bị thay đổi | `WATCH` + `MULTI/EXEC` | Retry khi conflict, kiểm tra key/slot |
| Kiểm tra điều kiện và ghi có thứ tự chặt trong Redis | Lua script hoặc Redis Function | Validate trước ghi, giới hạn thời gian script, xử lý timeout/idempotency |
| Giao dịch giữa Redis và MongoDB | Workflow có outbox/saga | Redis transaction không bao trùm MongoDB |

**Ngoài atomicity còn có durability.** Thời điểm một lệnh Redis được xác nhận và thời điểm nó được ghi bền vững phụ thuộc RDB/AOF, chính sách fsync, replication và failover. Một lần `EXEC` thành công không đồng nghĩa mọi thay đổi có bảo đảm tồn tại qua mọi sự cố.

## 4. MongoDB: `bulkWrite` không mặc định là transaction nhiều document

### 4.1. `ordered=true` chỉ kiểm soát thứ tự và dừng khi lỗi

MongoDB hỗ trợ `insertMany`, `updateMany` và `bulkWrite` để giảm chi phí gửi nhiều write operations. Mỗi thao tác ghi một document là nguyên tử ở phạm vi document đó; **cả danh sách bulk không được biến thành một transaction chỉ nhờ `ordered=true`**.

Trong `bulkWrite` với ordered mặc định, khi một write gặp lỗi, các write chưa thực hiện thường không được tiếp tục; **những write đã thành công trước lỗi vẫn tồn tại**. Với `ordered=false`, MongoDB có thể thực thi theo thứ tự khác và tiếp tục các write có thể thực thi dù một phần thất bại. Khi nhiều shard, server/driver có thể phân tán các write, nên càng không nên suy diễn một thứ tự nghiệp vụ toàn cục.

~~~javascript
db.orders.bulkWrite(
  [
    { updateOne: {
        filter: { _id: "O-1" },
        update: { $set: { status: "PAID" } }
    }},
    { insertOne: {
        document: { _id: "O-2", status: "NEW" }
    }},
    { insertOne: {
        document: { _id: "O-2", status: "NEW" }
    }}
  ],
  { ordered: true }
);
~~~

Trong ví dụ, hai lệnh đầu có thể thành công, rồi lệnh thứ ba gặp lỗi trùng `_id`. Không có rollback cho `O-1` và `O-2`. Với `ordered=false`, những lệnh còn lại cũng có thể được thử thực thi; danh sách lỗi/đếm kết quả cần được đối chiếu.

Lưu ý thêm: lệnh `updateMany` có thể sửa nhiều document, nhưng MongoDB chỉ bảo đảm nguyên tử **từng document riêng lẻ** nếu không bọc trong transaction phù hợp. Khi một process khác đọc giữa chừng, nó có thể quan sát một số document đã được cập nhật và số khác chưa được cập nhật.

### 4.2. Aggregation pipeline update vẫn chỉ có phạm vi nguyên tử của write

Ví dụ:

~~~javascript
db.orders.updateMany(
  { status: "NEW" },
  [{ $set: { status: "EXPIRED", migratedAt: "$$NOW" } }]
);
~~~

Đây là **update sử dụng aggregation pipeline** (một cú pháp xây biểu thức cập nhật), không phải transaction nguyên tử cho toàn bộ các document khớp filter. Mỗi document có thể được cập nhật nguyên tử, nhưng các document khác có thể bị quan sát ở trạng thái khác nhau khi job chạy.

Tương tự, một Java stream gọi `repository.save()` nhiều lần, dù có `collect(toList())` hoặc lặp trong một method, không tự tạo transaction.

### 4.3. Khi cần all-or-nothing nhiều document: dùng transaction thật

Nếu hai thay đổi trong **cùng deployment MongoDB** cần commit cùng nhau, hãy dùng session và transaction được MongoDB hỗ trợ. Ví dụ dùng MongoDB Java Sync Driver:

~~~java
try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        orders.updateOne(
            session,
            Filters.eq("_id", "O-52"),
            Updates.set("status", "PAID")
        );
        outbox.insertOne(
            session,
            new Document("_id", "evt-O-52-paid")
                .append("orderId", "O-52")
                .append("type", "OrderPaid")
        );
        return null;
    });
}
~~~

Ví dụ giả định `mongoClient`, `orders`, `outbox` đã cấu hình và cùng thuộc deployment hỗ trợ transaction. Transaction bảo đảm các thao tác nằm trong transaction có một kết quả commit/abort phù hợp phạm vi hỗ trợ; phải cấu hình read/write concern và cách xử lý commit error theo khuyến nghị phiên bản sử dụng.

Các lưu ý quan trọng:

- Retry callback transaction có thể xảy ra với lỗi được driver xem là transient. Không thực hiện side effect bên ngoài không idempotent (gửi email, gọi thanh toán, publish broker trực tiếp) trong callback có thể chạy lại.
- Nếu **commit trả lỗi không rõ kết quả**, không được mặc định rằng transaction chắc chắn đã abort; cần dựa vào cơ chế retry commit, transaction outcome và idempotency key để xác định.
- Transaction nhiều document có chi phí và giới hạn vận hành; với thao tác đơn document, thiết kế dữ liệu để cập nhật một document thường đơn giản hơn.
- Transaction MongoDB **không** tự bao gồm thao tác Redis, Cassandra, Neo4j hoặc một HTTP API khác.

### 4.4. Một biến thể dễ nhầm: `$merge` và `$out` trong aggregation

Các pipeline tổng hợp ghi kết quả qua `$merge` hoặc `$out` có ngữ nghĩa riêng cho việc lưu kết quả, thay thế collection và xử lý lỗi. Không suy ra rằng **mọi bản ghi đích đều được cập nhật như một transaction nhiều document** chỉ từ việc chạy một aggregation command. Cần kiểm tra semantics chính xác của stage, chế độ ghi và phiên bản MongoDB đang chạy.

## 5. Cassandra: `BATCH` phục vụ mô hình ghi cụ thể, không phải transaction SQL

Cassandra dùng `BEGIN BATCH ... APPLY BATCH` để nhóm mutation. Nhưng phải phân biệt **logged batch**, **unlogged batch** và **conditional batch**; mỗi cơ chế có phạm vi bảo đảm khác nhau.

### 5.1. Logged batch giúp eventual completion, không cung cấp isolation toàn batch

Logged batch dùng batchlog để tăng bảo đảm rằng các mutation trong batch cuối cùng được thực thi, kể cả khi coordinator gặp sự cố, theo cơ chế được Cassandra hỗ trợ. Nó **không tạo snapshot isolation** cho người đọc trên nhiều partition; reader vẫn có thể nhìn thấy dữ liệu ở partition A trước khi thay đổi ở partition B được quan sát.

~~~sql
BEGIN BATCH
  INSERT INTO orders_by_customer (
      customer_id, order_id, status
  ) VALUES ('C-7', 52, 'PAID');

  UPDATE inventory_by_product
  SET reserved = 9
  WHERE product_id = 'P-7';
APPLY BATCH;
~~~

Đoạn CQL chỉ minh họa cú pháp nhóm lệnh; schema `inventory_by_product` trong thực tế phải dùng mô hình cập nhật hợp lệ. Đừng hiểu hai mutation thuộc hai partition/table khác nhau là một transaction chuyển tiền hay giữ chỗ tồn kho kiểu SQL: không có rollback theo nghiệp vụ và không có một điểm quan sát đồng thời được bảo đảm. Khi timeout, outcome có thể chưa rõ; retry vô điều kiện một phép cập nhật không idempotent có thể gây sai dữ liệu.

Logged batch đi qua nhiều partition có thể gây thêm chi phí batchlog, áp lực coordinator và tạo cảnh báo batch lớn. Đừng dùng một batch nhiều partition chỉ để “tăng tốc bulk insert”.

### 5.2. Unlogged batch không có atomicity giữa các partition

`BEGIN UNLOGGED BATCH` giảm chi phí ghi batchlog nhưng không cho bảo đảm hoàn tất atomic của logged batch trên nhiều partition. Nó phù hợp hơn khi các mutation độc lập hoặc nằm trong mô hình mà ứng dụng đã xử lý idempotency/đối soát. Một batch nằm trong cùng partition có thể được Cassandra xử lý tối ưu hơn, nhưng điều đó không mở rộng bảo đảm cho mọi partition khác.

Một nguyên tắc hiệu năng quan trọng: **Cassandra batch không phải giải pháp gom hàng chục nghìn ghi vào các partition bất kỳ**. Để nạp dữ liệu theo throughput, thường dùng async prepared statements có giới hạn concurrency, chia theo partition và kích thước tải phù hợp thay vì một batch khổng lồ.

### 5.3. Conditional batch / LWT là cơ chế có điều kiện và giới hạn phạm vi

Cassandra có Lightweight Transactions (LWT) cho các thao tác có điều kiện như `IF NOT EXISTS` hoặc `IF column = value`, dựa vào giao thức đồng thuận phù hợp, nhưng tốn thêm round trip. Conditional batch có quy định cụ thể về phạm vi partition và cách sử dụng; không thể lấy LWT làm transaction tùy ý trên nhiều partition của một đơn hàng.

Ví dụ ý tưởng một record có điều kiện:

~~~sql
UPDATE order_state
SET status = 'PAID', revision = 3
WHERE order_id = 52
IF revision = 2;
~~~

Ứng dụng Java cần xem cờ **applied** của kết quả CAS và xử lý trường hợp điều kiện không đạt. Chỉ nhận được response từ driver không có nghĩa rằng mutation có điều kiện đã được áp dụng.

### 5.4. Những rủi ro riêng của Cassandra

- **Retry và timestamp:** thứ tự xử lý, timestamp của mutation và cơ chế last-write-wins ảnh hưởng kết quả cuối. Gửi lại lệnh sau timeout cần hiểu semantics của từng kiểu cập nhật, đặc biệt counter.
- **TTL, tombstone:** xóa hoặc hết hạn dữ liệu có thể tương tác với các lệnh được phát lại. Chỉ một batch thành công không bảo đảm bất biến nghiệp vụ như “số hàng trong kho không âm”.
- **Quorum/consistency level:** mức xác nhận ghi/đọc ảnh hưởng khả năng quan sát; không thay thế transaction xuyên nhiều partition.
- **Phạm vi atomic:** một update đơn partition hay batch logged/conditional có bảo đảm khác nhau; không mô tả tất cả chỉ bằng từ “atomic” mà không ghi rõ phạm vi và điều kiện.

Đối với tác vụ gồm nhiều aggregate hoặc nhiều phân vùng, nếu cần phối hợp nghiệp vụ, nên dùng một nguồn chuẩn có thao tác có điều kiện và sự kiện/outbox, rồi bảo đảm khả năng retry và đối soát cho các projection Cassandra.

## 6. Neo4j: một transaction thực có thể nguyên tử, nhưng nhiều transaction vẫn độc lập

Đừng rút ra kết luận ngược lại rằng “mọi batch Neo4j đều không nguyên tử”. Neo4j có hỗ trợ transaction ACID cho các thay đổi graph trong phạm vi một database. Cần xem **lệnh được thực thi trong một transaction duy nhất hay được chia thành nhiều transaction**.

Ví dụ Java Driver (mang tính minh họa):

~~~java
try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            MATCH (o:Order {id: $orderId})
            SET o.status = 'PAID'
            WITH o
            MERGE (e:OrderEvent {eventId: $eventId})
            SET e.type = 'OrderPaid'
            MERGE (o)-[:HAS_EVENT]->(e)
            """,
            Values.parameters(
                "orderId", "O-52",
                "eventId", "evt-O-52-paid"
            )
        ).consume();
        return null;
    });
}
~~~

Trong một transaction Neo4j, nếu transaction abort, thay đổi graph của transaction đó được rollback. `executeWrite` có thể retry transaction function khi gặp một số lỗi transient; dùng `eventId` duy nhất cùng constraint phù hợp để giảm tác động của thao tác lặp, và không gọi side effect ngoài Neo4j không idempotent bên trong callback.

Ngược lại, nếu một job nhập dữ liệu sử dụng:

~~~cypher
UNWIND $rows AS row
CALL (row) {
  CREATE (:ImportedRecord {id: row.id, payload: row.payload})
} IN TRANSACTIONS OF 100 ROWS;
~~~

... thì **mỗi nhóm 100 hàng được commit thành transaction riêng**. Khi một transaction phía sau lỗi, những transaction trước có thể đã commit; không được giả định rằng toàn bộ danh sách `$rows` rollback. Hãy dùng unique constraint, `MERGE`/cơ chế cập nhật có điều kiện phù hợp, checkpoint và quy trình retry cho import. Cú pháp transaction subquery phụ thuộc phiên bản Neo4j; cần kiểm tra khả năng hỗ trợ trên môi trường sử dụng.

Nếu Java lần lượt gọi nhiều `session.run(...)` ở chế độ auto-commit, mỗi query có ranh giới transaction của riêng nó. Ngay cả khi Java gom trong một vòng lặp hoặc dùng một session duy nhất, đó không tự là transaction chung.

## 7. Không có transaction tự động giữa các datastore

Giả sử ứng dụng Java dùng MongoDB lưu đơn hàng, Cassandra lưu lịch sử, Redis lưu cache và Neo4j lưu quan hệ. Một method Java gọi bốn repository không tự có giao dịch ACID chung giữa bốn hệ. `@Transactional` của Spring chỉ quản lý các tài nguyên được transaction manager tương ứng hỗ trợ trong phạm vi cấu hình; nó không tự biến hoạt động Redis hoặc HTTP call thành một phần rollback của transaction MongoDB.

~~~mermaid
flowchart TD
    A[Java: đặt hàng] --> B[MongoDB: ghi đơn và outbox trong transaction]
    B --> C[Event relay: gửi OrderPlaced]
    C --> D[Cassandra: lưu lịch sử]
    C --> E[Neo4j: cập nhật graph]
    C --> F[Redis: làm mới cache]
    D --> G[Checkpoint + đối soát]
    E --> G
    F --> G
~~~

Một thiết kế phổ biến:

1. **Nguồn chuẩn:** xác định nơi quyết định sự thật nghiệp vụ, ví dụ một transaction MongoDB ghi trạng thái đơn và sự kiện outbox cùng nhau.
2. **Phát sự kiện bền vững:** tiến trình relay gửi outbox ra broker; vì có thể gửi lại sau crash, mỗi event có `eventId` ổn định.
3. **Consumer idempotent:** mỗi hệ đích chỉ áp dụng event nếu chưa được xử lý hoặc revision mới hơn; ghi offset/checkpoint sau khi cập nhật bền vững. Cần thiết kế tính nguyên tử của “apply event + mark processed” trong cùng datastore, hoặc dùng cách phát lại có thể phát hiện xử lý trùng.
4. **Trạng thái trung gian chấp nhận được:** các projection có thể chậm hơn nguồn chuẩn. API cần biết lúc nào trả dữ liệu từ nguồn chuẩn, lúc nào chấp nhận eventual consistency.
5. **Đối soát và bù trừ:** khi một bước lâu không hoàn tất, dùng retry, dead-letter/reconciliation queue hoặc quy trình bù trừ có điều kiện. Bù trừ là một giao dịch mới, không phải tự động xóa hết dấu vết giao dịch cũ.

Đối với chuỗi có nghiệp vụ phức tạp, có thể tổ chức theo mô hình **saga** với trạng thái từng bước và hành động bù trừ được xác định rõ. Saga không hứa hẹn atomic rollback nhiều datastore; nó quản lý việc tiến hành và phục hồi nghiệp vụ khi có thất bại từng phần.

## 8. Ghi Java sao cho xử lý được partial success

### 8.1. Tách lệnh idempotent khỏi lệnh có tác dụng tích lũy

| Thao tác | Gửi lại nguyên trạng thường có an toàn không? | Cần chú ý |
| --- | --- | --- |
| `SET key value` | Thường gần idempotent nếu cùng giá trị và không có điều kiện/TTL khác | Các write mới hơn có thể bị ghi đè; TTL và sự kiện phụ thay đổi |
| `INCR counter` | Không | Retry làm tăng thêm một lần |
| `$inc` của MongoDB | Không | Có thể tăng lặp sau timeout |
| `UPDATE status = 'PAID'` với revision | Có thể thiết kế an toàn | Cần phiên bản/điều kiện CAS, tránh ghi lùi trạng thái |
| `INSERT` với khóa duy nhất | Dễ phát hiện lặp | Duplicate key cần phân biệt retry cùng request và conflict khác |
| Ghi event với `eventId` duy nhất | Có thể triển khai idempotent | Constraint/dedupe phải bền vững và cùng ranh giới lưu trữ |
| Tạo thanh toán ngoài hệ DB | Không thể giả định | Cần idempotency key do cổng thanh toán hỗ trợ và tra cứu outcome |

Một cách tiếp cận là tạo **operationId** tại đầu API, truyền xuyên qua queue, outbox và các datastore. Nếu cùng operationId đến lần thứ hai, hệ thống biết đó là retry, không phải một giao dịch nghiệp vụ mới. Không chỉ lưu một Set ở memory JVM: khi pod restart, thông tin sẽ mất. Dedupe cần đủ bền vững và có ranh giới atomic phù hợp.

### 8.2. Cập nhật số dư bằng điều kiện, không dùng chuỗi đọc rồi ghi độc lập

Ví dụ trong MongoDB, để trừ lượng tồn kho với điều kiện không âm trên **một document**, có thể dùng một update nguyên tử theo document:

~~~java
UpdateResult result = inventory.updateOne(
    Filters.and(
        Filters.eq("_id", productId),
        Filters.gte("available", quantity)
    ),
    Updates.inc("available", -quantity)
);

if (result.getModifiedCount() != 1) {
    throw new InsufficientInventoryException(productId);
}
~~~

Đây là điểm mạnh của một **single-document conditional update**: kiểm tra điều kiện và trừ số lượng cùng là một thao tác nguyên tử trên document. Tuy nhiên nếu client timeout sau khi server đã áp dụng `$inc`, retry cùng update vẫn có nguy cơ trừ lần nữa. Muốn hỗ trợ retry chưa rõ outcome, cần thêm request marker/version và cơ chế dedupe phù hợp (có thể thực hiện trong transaction cùng document log, hoặc thiết kế reservation theo `operationId`).

Đừng thay mã trên bằng:

~~~java
// KHÔNG AN TOÀN nếu có request đồng thời hoặc timeout:
long oldValue = inventoryRepository.getAvailable(productId);
if (oldValue >= quantity) {
    inventoryRepository.setAvailable(productId, oldValue - quantity);
}
~~~

Hai request cùng đọc `oldValue = 1` có thể cùng kết luận còn hàng; một hoặc cả hai thao tác ghi tiếp theo phá bất biến kinh doanh. Bọc hai request thành một “batch” cũng không tự xử lý lost update.

### 8.3. Xử lý timeout theo ba trạng thái

Tầng persistence của Java nên phân biệt:

- **APPLIED:** có bằng chứng thao tác đã commit theo mức bảo đảm mong muốn.
- **NOT_APPLIED:** có bằng chứng chắc chắn chưa áp dụng, chẳng hạn điều kiện CAS không đạt hoặc transaction bị abort trước khi commit.
- **UNKNOWN:** client mất kết nối, commit trả outcome không xác định hoặc chưa đối chiếu đủ trạng thái nguồn.

Với `UNKNOWN`, đừng lập tức gửi lại một increment hoặc một hành động thanh toán. Hãy tra cứu bằng `operationId`, sử dụng cơ chế retry của driver phù hợp và chỉ retry sau khi xác định thao tác có thể thực hiện lặp an toàn. Một exception ở tầng client là thông tin về quan sát của **client**, không phải bằng chứng đầy đủ về trạng thái thực sự ở server.

## 9. Chọn cơ chế theo yêu cầu nghiệp vụ

| Nhu cầu | Giải pháp ưu tiên | Điều không nên suy diễn |
| --- | --- | --- |
| Gửi nhiều lệnh Redis độc lập, ưu tiên throughput | Pipeline + kiểm tra từng kết quả | Pipeline có rollback |
| Thay đổi nhiều key Redis có kiểm tra điều kiện | Lua/Function hoặc `WATCH` + `MULTI/EXEC` theo phạm vi hỗ trợ | Runtime error sau write sẽ rollback |
| Cập nhật nhiều document MongoDB cùng commit | Transaction đúng topology, session, concerns | `bulkWrite(ordered=true)` tương đương transaction |
| Thao tác một document MongoDB có điều kiện | Atomic update, filter theo phiên bản/trạng thái | Retry `$inc` sau timeout luôn an toàn |
| Ghi theo access pattern Cassandra | Prepared/async write, batch khi có lý do rõ | Logged batch có snapshot isolation nhiều partition |
| CAS một record Cassandra | LWT/conditional statement phù hợp | Batch trên nhiều partition là giao dịch SQL |
| Cập nhật một nhóm node/relationship Neo4j | Một explicit/managed transaction | Một session hoặc batch nhiều transaction tự là một commit |
| Đồng bộ MongoDB → Redis/Cassandra/Neo4j | Outbox/CDC, idempotency, retry, đối soát | `@Transactional` tự rollback tất cả datastore |

Không nhất thiết mọi nghiệp vụ đều cần all-or-nothing. Ví dụ cập nhật cache Redis sau khi ghi MongoDB có thể là bước eventual consistency, miễn là cache có cơ chế invalidation và làm mới. Nhưng chuyển tiền hoặc trừ tài nguyên hữu hạn phải có **một điểm quyết định nguyên tử** đủ mạnh để ngăn vi phạm bất biến, và mỗi bước cập nhật phụ phải phục hồi được khi có lỗi.

## 10. Thiết kế kiểm thử làm lộ giả định sai

Kiểm thử “happy path” thường chỉ xác nhận nhiều lệnh thành công. Cần kiểm chứng cả thất bại từng phần và thao tác đồng thời.

### Thử nghiệm Redis

1. Tạo một key `inventory:item-7` mang kiểu string không biểu diễn số.
2. Gửi pipeline gồm `SET order:52 PAID` rồi `INCR inventory:item-7`.
3. Quan sát `SET` thành công dù `INCR` lỗi; ghi nhận kết quả từng lệnh.
4. Lặp lại với `MULTI/EXEC`: quan sát không xen kẽ, nhưng kết quả lỗi runtime không hoàn tác `SET`.
5. Thiết kế Lua script/transaction có validate trước khi ghi và cơ chế idempotency cho timeout.

### Thử nghiệm MongoDB

1. Tạo bulk gồm một update hợp lệ, một insert hợp lệ rồi một insert trùng khóa.
2. Chạy `ordered=true`, xác nhận các lệnh đã thành công vẫn tồn tại.
3. Lặp với `ordered=false` và đọc thông tin lỗi/tổng kết từng thao tác.
4. Dùng transaction MongoDB cho hai write cần commit cùng nhau; cố tình gây lỗi trong transaction rồi xác nhận không có kết quả commit một phần.
5. Tiêm lỗi mạng quanh commit, kiểm chứng logic xử lý outcome không xác định theo `operationId`.

### Thử nghiệm Cassandra và Neo4j

1. Trong Cassandra, dùng một logged batch chạm nhiều partition rồi quan sát đọc đồng thời và tình huống timeout; không đánh đồng tính hoàn tất eventual của mutation với snapshot isolation. Dùng các phương pháp quan sát và fault injection an toàn trong môi trường cô lập.
2. Trong Neo4j, so sánh một managed transaction duy nhất với import theo `IN TRANSACTIONS OF 100 ROWS`; cố ý tạo lỗi ở nhóm sau rồi đối chiếu những nhóm đã commit.
3. Thực hiện lại operationId, kiểm tra duplicate event/record và sự phù hợp của rollback/compensation.

### Những điều phải khẳng định bằng test

- Khi lệnh thứ `k` lỗi, biết các lệnh trước và sau có thể được áp dụng hay không.
- Có thể nhận ra và xử lý trạng thái `UNKNOWN` sau timeout mà không làm mất/trùng thay đổi.
- Bất biến nghiệp vụ vẫn đúng dưới concurrent writes và retry.
- Có thể phục hồi hoặc đối soát sau khi worker restart, broker gửi event lặp, hoặc một datastore tạm thời không sẵn sàng.
- Quan sát được metric như `partial_failure_count`, `unknown_outcome_count`, `retry_count`, `duplicate_event_count` và `reconciliation_lag`.

## 11. Checklist khi review code

Trước khi chấp nhận một lời gọi pipeline/bulk/batch trong code Java, hãy trả lời:

1. Mỗi lệnh được thực thi độc lập hay trong một transaction có cam kết atomicity? Nếu có, **phạm vi cụ thể** là document, partition, database, keyspace hay nhiều tài nguyên?
2. Nếu lệnh thứ ba thất bại, lệnh thứ nhất và thứ hai còn hiệu lực hay bị rollback? Điều đó có được tài liệu công cụ bảo đảm không?
3. Có yêu cầu isolation khi client khác đọc/ghi cùng lúc không? Có thể thấy dữ liệu trung gian không?
4. Lệnh nào không idempotent? Nếu request timeout sau khi server đã áp dụng nhưng trước phản hồi thì ứng dụng sẽ xử lý như thế nào?
5. Có kiểm tra **kết quả từng lệnh** (bulk errors, result của `EXEC`, `[applied]` trong LWT, số document được sửa) không?
6. Nếu các lệnh tác động nhiều datastore, nguồn sự thật nghiệp vụ, outbox, replay và quy trình đối soát nằm ở đâu?
7. Có test failure injection và concurrent access đủ để chứng minh bất biến, thay vì chỉ test đường thành công không?

**Kết luận thực hành:** pipeline chủ yếu tối ưu đường truyền; batch có thể nhóm ghi nhưng bảo đảm tùy cơ chế cụ thể; transaction xác định một ranh giới đồng bộ và thất bại được hệ lưu trữ cam kết. Khi review hoặc thiết kế hệ Java truy cập NoSQL, luôn mô tả từng ranh giới này bằng hành vi quan sát được khi lỗi xảy ra. Nhờ vậy, một cải tiến throughput sẽ không vô tình biến thành lỗi mất dữ liệu, ghi trùng hoặc sai trạng thái nghiệp vụ.

