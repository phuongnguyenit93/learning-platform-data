# Ranh giới nguyên tử ở cấp lệnh, bản ghi, phân vùng hoặc nhiều bản ghi

> **Học phần:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — ứng dụng Java truy cập các mô hình NoSQL document, key-value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j; thiết kế thao tác đọc/ghi và đánh giá chỉ mục, tính nhất quán, giao dịch, mở rộng, xử lý lỗi.  
> **Chương:** Giao dịch và đồng thời. Trọng tâm của bài là xác định **một thao tác có thể thành công hoặc thất bại cùng nhau trên phạm vi nào**, thay vì coi mọi lệnh ghi NoSQL đều là một giao dịch với cùng cam kết.

Một API đặt hàng muốn thực hiện ba việc: trừ một đơn vị tồn kho, tạo đơn hàng và gửi thông báo. Nếu một trong ba việc lỗi, trạng thái nào được phép tồn tại? Câu trả lời phụ thuộc ranh giới nguyên tử của kho lưu trữ và cách ứng dụng Java phối hợp các bước. “Cơ sở dữ liệu có transaction” vẫn chưa đủ: cần biết transaction đó bao trùm **một key, một document, một partition, nhiều document trong cùng database hay nhiều dịch vụ**.

## 1. Mục tiêu học tập

Hoàn thành bài, người học có thể:

1. Diễn đạt bất biến nghiệp vụ và **tập thao tác phải commit cùng nhau** trước khi chọn cơ chế dữ liệu.
2. Phân biệt atomicity với isolation, consistency, durability, tính nhìn thấy của replica và khả năng retry an toàn.
3. Xác định phạm vi nguyên tử thực tế của MongoDB, Redis, Cassandra và Neo4j, kể cả các giới hạn về multi-key, multi-partition và multi-database.
4. Dùng các API Java thích hợp: cập nhật có điều kiện, giao dịch nhiều document, Lua/`WATCH`, lightweight transaction, transaction graph.
5. Thiết kế fallback bằng state machine, outbox, saga và idempotency khi công việc trải trên nhiều kho hoặc dịch vụ.
6. Kiểm chứng cạnh tranh đồng thời, crash giữa bước, timeout sau commit, failover và thay đổi topology bằng test có tiêu chí rõ ràng.

## 2. Ranh giới nguyên tử là gì?

**Atomicity** nghĩa là những hiệu ứng được cam kết là một đơn vị phải cùng được áp dụng, hoặc không có hiệu ứng nào được commit, **trong phạm vi cơ chế đó bảo đảm**. Nó không hứa mọi observer trên replica thấy kết quả cùng thời điểm; điều này phụ thuộc isolation, consistency và replication.

Hãy xét ba biến thể nghiệp vụ:

| Yêu cầu | Các thay đổi cần đi cùng nhau | Ranh giới khả dĩ |
| --- | --- | --- |
| Giữ một sản phẩm còn tồn | Kiểm tra `available >= qty` rồi giảm `available` | Một phép cập nhật có điều kiện trên một record/key/partition |
| Xác nhận đơn trong cùng MongoDB deployment | Giảm tồn của document SKU và tạo document đơn hàng | Transaction nhiều document nếu topology hỗ trợ |
| Tạo đơn MongoDB, xóa cache Redis, phát event, gọi dịch vụ thanh toán | Nhiều store và service độc lập | Không có transaction ngầm bao trùm toàn bộ; cần workflow có trạng thái, outbox, idempotency và bù trừ |

Ví dụ, nếu cửa hàng còn đúng một chiếc áo, hai request đồng thời đều đọc `available = 1` rồi trong Java cùng gửi `available = 0`, cả hai có thể nhận thành công dù chỉ còn một sản phẩm. Cần đặt **kiểm tra và cập nhật trong cùng đơn vị được store bảo vệ**, hoặc dùng điều kiện version/compare-and-set.

### 2.1. Bốn cấp thường gặp

```mermaid
flowchart TB
    A["Lệnh: một thao tác server"] --> B["Bản ghi/key: một đối tượng logic"]
    B --> C["Partition: nhiều ô/hàng cùng khóa phân vùng"]
    C --> D["Nhiều bản ghi: nhiều đối tượng trong một transaction"]
    D --> E["Nhiều store/dịch vụ: workflow phân tán"]
```

Đây là **các phạm vi cần phân biệt**, không phải thang bảo đảm luôn tăng dần giống nhau ở mọi sản phẩm. Một lệnh Redis nhiều khóa có thể áp dụng cùng một cách trong một instance, trong khi một statement Cassandra có điều kiện chỉ đảm bảo cạnh tranh trong phạm vi partition được hỗ trợ. Không thể suy từ “một câu lệnh” sang “transaction nhiều bản ghi” nếu không xem semantics của engine.

### 2.2. Phải viết phạm vi cùng failure model

Một đặc tả đủ chặt nên trả lời:

- **Đối tượng nào?** Một document theo `_id`, một Redis key, một Cassandra partition key, các node/cạnh của một Neo4j database hay nhiều hệ?
- **Bất biến nào?** Ví dụ `available >= 0`, `totalDebit = totalCredit`, mỗi `orderId` tồn tại tối đa một lần.
- **Điều kiện nào chứng minh commit?** Matched count, `[applied]`, kết quả script hay transaction commit?
- **Xung đột đồng thời được xử lý ra sao?** CAS, version, lock, isolation, retry từ trạng thái mới.
- **Sự cố nào phải chịu?** Crash process, hỏng node, mất replica, timeout TCP, partition mạng, mất vùng?
- **Khi nào hiệu ứng ngoài store diễn ra?** Không gửi thông báo hay trừ tiền qua một hệ khác ngay trong callback có thể bị retry.

## 3. Atomicity không phải isolation, durability hay replication consistency

Bốn chữ ACID mô tả bốn thuộc tính khác nhau:

| Thuộc tính | Câu hỏi cần trả lời | Trường hợp dễ nhầm |
| --- | --- | --- |
| **Atomicity** | Những ghi nào commit hoặc abort cùng nhau? | Một batch lệnh chưa chắc rollback được |
| **Consistency (bất biến)** | Trạng thái được commit có giữ ràng buộc nghiệp vụ? | Store không tự biết mọi quy tắc `available >= 0` nếu app không mã hóa |
| **Isolation** | Những transaction chạy đồng thời nhìn thấy gì và có thể gây anomaly nào? | Transaction có snapshot không đồng nghĩa serializable trong mọi tình huống |
| **Durability** | Ghi đã được ACK có sống sót qua sự cố được định nghĩa? | Atomic trong RAM không tự đồng nghĩa bền sau failover |

**Replication consistency** lại là chủ đề riêng: một client đọc replica có thể thấy dữ liệu cũ sau commit ở primary, tùy cấu hình read concern, consistency level, routing và topology. Một transaction nguyên tử đối với database không mặc nhiên tạo snapshot nhất quán trên **MongoDB + Redis + Cassandra + Neo4j**.

Ba lỗi thường bị đánh đồng:

- **Partial write:** Chỉ một phần của nhóm thay đổi được ghi, cần atomicity.
- **Lost update:** Hai người ghi chồng nhau; cần cập nhật có điều kiện/isolation phù hợp.
- **Unknown commit outcome:** Server đã commit nhưng phản hồi bị mất; cần request idempotent hoặc truy vấn đối chiếu, không chỉ tăng isolation.

### 3.1. Khi nào một thao tác nguyên tử là đủ?

Nếu bất biến được biểu diễn trọn trong **một aggregate** và engine hỗ trợ phép cập nhật có điều kiện cho aggregate đó, không cần mở transaction lớn:

```text
Ban đầu: stock(sku=A, available=1, version=5)
Request 1: giảm 1 nếu available >= 1
Request 2: giảm 1 nếu available >= 1
Kết quả đúng: chỉ một request thành công, available=0
```

Ghi đè bằng `SET available = 0` sau khi đọc không đủ. Phải dùng lệnh như `$inc` + filter ở MongoDB, Lua/conditional flow trên Redis, LWT `IF` ở Cassandra hoặc cơ chế kiểm soát đồng thời thực sự trong graph transaction. Quy tắc này được chứng minh bằng test cạnh tranh, không suy luận từ việc chỉ có một HTTP request tại mỗi thời điểm trong môi trường dev.

## 4. Ma trận ranh giới nguyên tử của bốn hệ NoSQL

| Hệ | Cấp đơn lệnh/bản ghi | Nhiều đối tượng cùng phạm vi | Nhiều bản ghi/partition | Giới hạn cốt lõi |
| --- | --- | --- | --- | --- |
| **MongoDB** | Một thao tác ghi trên **một document** là nguyên tử, kể cả đổi nhiều field trong document | Cập nhật cùng document với filter/version | **Multi-document transaction** cho nhiều document/collection và deployment hỗ trợ, gồm sharded deployment có điều kiện | Ghi riêng các document không tự commit cùng nhau; transaction có chi phí và giới hạn |
| **Redis** | Mỗi lệnh được thực thi nguyên tử trên một Redis server; thao tác hash/key và Lua có phạm vi do lệnh/script sử dụng | `MULTI/EXEC` hoặc Lua thực thi nhóm lệnh không bị interleave trên server | Trên standalone có thể nhiều key; Redis Cluster yêu cầu các key cho thao tác nhiều key tương thích **hash slot** | `MULTI/EXEC` và Lua không cung cấp rollback giao dịch như RDBMS khi lệnh/script lỗi sau khi đã ghi |
| **Cassandra** | Mutation trên một row/partition có bảo đảm theo semantics của CQL | Các thay đổi trong **một partition** có phạm vi atomicity/isolation được hỗ trợ; `IF` dùng LWT (Paxos) cho compare-and-set | Logged batch nhiều partition hỗ trợ bảo đảm phát lại/hoàn tất cuối cùng, **không** cung cấp transaction nhiều partition có isolation/rollback tổng quát | Không suy ra serializable transaction xuyên nhiều partition từ `BATCH` hay `QUORUM` |
| **Neo4j** | Thay đổi node/relationship/property trong một transaction | **ACID transaction** có thể bao gồm nhiều node và relationship của **cùng một database** | Nhiều thực thể trong cùng graph database transaction | Không có commit nguyên tử ngầm xuyên Neo4j databases, dịch vụ ngoài hoặc các NoSQL khác |

Bảng này là định hướng thiết kế; chi tiết được quyết định bởi **phiên bản server, driver, topology, cách gửi lệnh và các tùy chọn**. Một transaction tồn tại trong tài liệu sản phẩm không có nghĩa mọi quy tắc nghiệp vụ đã tự được bảo vệ trước ghi đồng thời.

## 5. MongoDB: một document so với nhiều document

### 5.1. Một document: cập nhật có điều kiện là ranh giới nhỏ nhất hữu ích

Với collection `inventory` gồm:

```json
{
  "_id": "sku-1",
  "available": 1,
  "reserved": 0,
  "version": 7
}
```

Cần tăng `reserved` và giảm `available` cùng nhau, nhưng chỉ trên **một document**:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.bson.conversions.Bson;

MongoCollection<Document> inventory =
    database.getCollection("inventory");

Bson condition = Filters.and(
    Filters.eq("_id", sku),
    Filters.gte("available", quantity),
    Filters.eq("version", expectedVersion)
);

Bson change = Updates.combine(
    Updates.inc("available", -quantity),
    Updates.inc("reserved", quantity),
    Updates.inc("version", 1)
);

UpdateResult result = inventory.updateOne(condition, change);
if (result.getModifiedCount() != 1) {
    // Có thể không đủ tồn, khác version hoặc SKU không tồn tại.
    throw new IllegalStateException("Reservation not applied");
}
```

Store kiểm tra điều kiện và thực hiện nhóm thay đổi trên **cùng document** như một thao tác nguyên tử. Nếu hai client cùng dùng `expectedVersion=7`, chỉ một cập nhật có thể khớp và thay version thành 8. Không cần transaction multi-document cho bất biến nằm trong document này.

**Giới hạn:** Nếu còn phải ghi một document đơn hàng ở collection khác, `updateOne` trên inventory **không** khiến `insertOne` trên orders trở thành cùng transaction. Một lỗi sau khi giảm tồn nhưng trước khi tạo order phải được xử lý.

### 5.2. Nhiều document: transaction MongoDB

Giả sử phải tạo order và trừ tồn như một commit. Với MongoDB Java Sync Driver, client cần kết nối deployment có hỗ trợ transaction; các collection ở cùng deployment:

```java
import com.mongodb.TransactionOptions;
import com.mongodb.ReadConcern;
import com.mongodb.WriteConcern;
import com.mongodb.client.ClientSession;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

TransactionOptions options = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .build();

try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        UpdateResult r = inventory.updateOne(
            session,
            Filters.and(
                Filters.eq("_id", sku),
                Filters.gte("available", quantity)
            ),
            Updates.inc("available", -quantity)
        );
        if (r.getModifiedCount() != 1) {
            throw new IllegalStateException("Insufficient stock");
        }

        orders.insertOne(
            session,
            new Document("_id", orderId)
                .append("sku", sku)
                .append("quantity", quantity)
                .append("status", "CONFIRMED")
        );

        // Nếu cần phát sự kiện, ghi outbox trong transaction này.
        return null;
    }, options);
}
```

Ở đây `inventory` và `orders` là các `MongoCollection<Document>` được khởi tạo trước; `UpdateResult`, `mongoClient`, `sku`, `quantity` và `orderId` là các biến hợp lệ từ ngữ cảnh. Unique index/ID ổn định trên `orderId` giúp chống nhân đôi đơn khi request bị gửi lại; callback có thể bị driver thực thi lại đối với một số lỗi giao dịch tạm thời.

**Không gọi payment gateway, gửi email hay cập nhật Redis trực tiếp trong callback transaction**: callback có thể chạy lại, hoặc transaction MongoDB commit/abort độc lập với dịch vụ khác. Nếu cần thông báo sau commit, ghi **outbox record** cùng transaction rồi worker phát đi với consumer idempotent.

Các điểm cần nhớ:

- Transaction nhiều document có chi phí và giới hạn thời gian/metadata/tài nguyên; nhóm quá lớn gây contention và latency.
- `readConcern.SNAPSHOT` cung cấp cách đọc phù hợp trong transaction, nhưng không mặc nhiên bảo đảm mọi bất biến xuyên document khi ứng dụng thực hiện các kiểm tra phức tạp; phải xét anomaly và cơ chế khóa/ghi cạnh tranh tương ứng.
- `writeConcern.MAJORITY` liên quan xác nhận ghi của replica; nó **khác** yêu cầu atomicity. Durability khi lỗi nhiều node/vùng phụ thuộc topology và chính sách journaling.
- Commit có thể đã thành công dù client nhận timeout. Luôn thiết kế `orderId`/`requestId` để kiểm tra kết quả thay vì chạy lại hiệu ứng không idempotent.

### 5.3. Khi nào nên gộp dữ liệu vào một document?

Nếu một aggregate thường xuyên phải thay đổi cùng nhau, việc nhúng các thành phần có kích thước và vòng đời hợp lý có thể làm đơn giản hóa atomicity. Tuy nhiên, không nhúng mảng tăng không giới hạn chỉ để tránh transaction: MongoDB document có giới hạn kích thước, index/read pattern và contention trên document lớn. Ranh giới aggregate phải đồng thời phù hợp **đọc, ghi, kích thước và phát triển dữ liệu**.

## 6. Redis: nguyên tử khi thực thi lệnh, script và MULTI/EXEC

### 6.1. Một lệnh thay nhiều field của Hash

```redis
HSET stock:{sku-1} available 1 reserved 0 version 7
HSET stock:{sku-1} available 0 reserved 1 version 8
```

Mỗi lệnh `HSET` chạy như một thao tác trên Redis server; các field trong **cùng lệnh** không bị một lệnh Redis khác xen ngang. Nhưng ở ví dụ thứ hai, lệnh không kiểm tra điều kiện `available >= 1` hay version. Nếu Java đọc rồi gửi `HSET` mới, hai caller vẫn có thể ghi đè nhau.

### 6.2. Lua: kiểm tra và cập nhật trong một đơn vị thực thi

Một script minh họa giữ hàng trên **một Hash key**, với giới hạn số nguyên nhỏ hơn ngưỡng có thể biểu diễn chính xác của Lua number:

```java
import io.lettuce.core.ScriptOutputType;

String script = """
    local key = KEYS[1]
    local qtyText = ARGV[1]
    local availableText = redis.call('HGET', key, 'available')
    local reservedText = redis.call('HGET', key, 'reserved')
    if not qtyText:match('^[1-9][0-9]*$')
       or availableText == false or reservedText == false then
        return -2
    end
    if (availableText ~= '0' and
        not availableText:match('^[1-9][0-9]*$'))
       or (reservedText ~= '0' and
        not reservedText:match('^[1-9][0-9]*$')) then
        return -2
    end
    local qty = tonumber(qtyText)
    local available = tonumber(availableText)
    local reserved = tonumber(reservedText)
    local maxSafe = 9007199254740991
    if qty == nil or available == nil or reserved == nil
       or qty > maxSafe or available > maxSafe
       or reserved > maxSafe - qty then
        return -2
    end
    if available < qty then
        return 0
    end
    redis.call('HINCRBY', key, 'available', '-' .. qtyText)
    redis.call('HINCRBY', key, 'reserved', qtyText)
    return 1
    """;

Long applied = connection.sync().eval(
    script,
    ScriptOutputType.INTEGER,
    new String[] {"stock:{sku-1}"},
    String.valueOf(quantity)
);
if (applied == 0L) {
    throw new IllegalStateException("Not enough stock");
}
if (applied != 1L) {
    throw new IllegalArgumentException("Invalid stock state");
}
```

**Lưu ý kỹ thuật:** Script yêu cầu `available`, `reserved` đã khởi tạo và lưu dưới dạng chuỗi số nguyên không âm chuẩn, đồng thời giới hạn miền số trong `2^53 - 1` để so sánh chính xác bằng Lua number; nó chuyển lượng thay đổi nguyên văn vào `HINCRBY`. Với số lượng lớn hoặc bất biến tiền tệ cần mô hình số và kiểm tra miền khác. Script cần kiểm tra **mọi điều kiện có thể gây lỗi trước lệnh ghi đầu tiên**. Lua script được thực thi nguyên tử về **interleaving**, nhưng nếu lệnh bên trong lỗi sau vài ghi, Redis không tự rollback những ghi đã chạy.

### 6.3. MULTI/EXEC và WATCH

```redis
MULTI
HSET stock:{sku-1} available 0
HSET stock:{sku-1} reserved 1
EXEC
```

Trong standalone, các lệnh đã queue được thực thi liên tiếp khi `EXEC` chạy mà không có lệnh khác xen giữa trên server. Điều đó **không** tương đương transaction với rollback toàn bộ nếu một lệnh lúc thực thi lỗi. Nếu cần “chỉ ghi khi giá trị chưa bị đổi”, dùng `WATCH` theo mô hình optimistic concurrency hoặc script như trên. Với `WATCH`, thao tác đọc, tính toán và `EXEC` phải quản lý connection/transaction state đúng cách trong client.

Redis Cluster không có transaction đa slot tùy ý; những lệnh/script nhiều key chỉ có thể hoạt động khi các key thỏa điều kiện **cùng hash slot**. Hash tag như `order:{42}:meta` và `order:{42}:items` giúp đặt các key liên quan vào cùng slot khi cần, nhưng dồn nhiều key nóng vào một slot có thể làm mất cân bằng tải.

### 6.4. Atomicity trong RAM khác durability và failover

Lệnh hoặc script có thể chạy trọn trên primary nhưng sự cố xảy ra trước khi replica nhận ghi, trước fsync AOF hoặc trước phản hồi đến client. `WAIT` có thể đợi các replica xác nhận đã nhận ghi theo điều kiện chỉ định; nó **không** biến Redis thành hệ commit đồng thuận hay bảo đảm fsync/không mất ghi trong mọi failover. Cần kiểm tra AOF/RDB, replication, topology và failure contract nếu dùng Redis như nguồn dữ liệu không được phép mất.

## 7. Cassandra: partition, batch và lightweight transaction

### 7.1. Partition được chọn bởi primary key

Giả sử bảng tồn kho:

```sql
CREATE TABLE inventory_by_sku (
    sku text PRIMARY KEY,
    available bigint,
    version bigint
);
```

Một `sku` định vị một partition của bảng này. CQL cho phép ghi từng cột trong row; nhiều mutation cùng partition có phạm vi atomicity được Cassandra hỗ trợ. Nhưng đọc `available` rồi tính số còn lại trong Java trước khi ghi vẫn có thể bị **lost update** nếu không thực thi điều kiện đồng thời phù hợp.

### 7.2. LWT IF: compare-and-set trong partition

Với Cassandra Java Driver 4, dùng lightweight transaction khi cần điều kiện trên version. Mẫu dưới đây giả định ứng dụng vừa đọc `oldAvailable`, `oldVersion`, đã kiểm tra `oldAvailable >= quantity` và dùng `Math.subtractExact` để tránh tràn:

```java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.Row;

long newAvailable = Math.subtractExact(oldAvailable, quantity);
long newVersion = Math.addExact(oldVersion, 1);

PreparedStatement ps = session.prepare(
    "UPDATE inventory_by_sku " +
    "SET available = ?, version = ? " +
    "WHERE sku = ? IF version = ?"
);

BoundStatement stmt = ps.bind(
    newAvailable, newVersion, sku, oldVersion
).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
 .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

Row row = session.execute(stmt).one();
boolean applied = row != null && row.getBoolean("[applied]");

if (!applied) {
    // Đọc lại trạng thái; không ghi đè bằng newAvailable cũ.
    // Retry có giới hạn nếu nghiệp vụ cho phép.
}
```

`session` là `CqlSession` đã được khởi tạo. Bảo đảm điều kiện version chỉ có ý nghĩa khi **mọi đường cập nhật cùng aggregate đều tuân theo quy tắc version/LWT**; một writer khác dùng unconditional update có thể phá bất biến. `LOCAL_QUORUM` và `LOCAL_SERIAL` phải được xét theo replication factor và datacenter thực tế. LWT có chi phí đồng thuận, cần benchmark latency và contention.

**Cẩn thận với bản ghi chưa tồn tại:** Nếu `version` là null hoặc dữ liệu đã xóa, phải định nghĩa nhánh khởi tạo riêng (chẳng hạn `INSERT ... IF NOT EXISTS`) và xử lý xung đột. Không giả định `UPDATE ... IF version = ?` luôn tạo bản ghi đúng khi chưa có.

### 7.3. BATCH trong một partition khác BATCH nhiều partition

```sql
BEGIN BATCH
  UPDATE inventory_by_sku
  SET available = 10
  WHERE sku = 'sku-1';

  UPDATE inventory_by_sku
  SET available = 8
  WHERE sku = 'sku-2';
APPLY BATCH;
```

Hai `sku` là hai partition. Dùng logged batch không khiến người đọc có được **một snapshot atomically visible của cả hai**; giữa quá trình hoàn tất, một số mutation có thể đã hiện hữu trong khi mutation khác chưa. Bảo đảm batchlog nhằm giúp các mutation của logged batch được phát lại/hoàn tất cuối cùng nếu có lỗi trong điều kiện triển khai, **không** cung cấp rollback giao dịch và isolation đa partition như SQL ACID.

So sánh:

| Phương án | Lợi ích | Không được suy ra |
| --- | --- | --- |
| **Mutation cùng partition** | Phạm vi ghi nguyên tử cho những thay đổi được Cassandra hỗ trợ trong partition | Transaction tự động bao trùm partition khác |
| **Unlogged batch cùng partition** | Gom các mutation liên quan trên một partition, thường không cần batchlog | Hợp đồng isolation giống RDBMS cho mọi truy vấn phức tạp |
| **Logged batch nhiều partition** | Bảo đảm cơ chế batchlog phát lại khi phát hiện ghi chưa hoàn thành | Commit/rollback đồng bộ nhìn thấy cùng lúc trên nhiều partition |
| **LWT trên partition** | So sánh điều kiện và ghi có đồng thuận cho thao tác hỗ trợ | Serializable transaction trải nhiều partition hoặc nhiều datacenter tùy ý |

Batch **không phải công cụ tăng throughput cho mọi loại ghi**: batch rất lớn hoặc multi-partition batch có thể gây tải coordinator/batchlog, không giải quyết thiết kế partition kém. Các truy vấn wide-column nên được thiết kế theo access pattern, partition size và mức consistency mong đợi.

### 7.4. Quorum không phải isolation của transaction

Chọn `LOCAL_QUORUM` khi đọc/ghi là lựa chọn về số replica tham gia và consistency theo topology; nó không tự ghép hai UPDATE thành một transaction. Tránh diễn giải `R + W > RF` như cam kết không có write skew, lost update hoặc transaction đa partition. Với nghiệp vụ cần check-and-set, cần LWT/thiết kế khác chứ không chỉ tăng consistency level.

## 8. Neo4j: transaction chứa nhiều node và relationship trong một database

Trong graph database, một thao tác nghiệp vụ có thể gồm tạo node, tạo relationship và sửa property. Neo4j cho phép thực hiện **nhiều thay đổi trong một transaction trên cùng database**.

Ví dụ phải tạo một đơn và quan hệ từ khách hàng tới đơn:

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

try (Session session = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {

    String createdOrderId = session.executeWrite(tx -> {
        var result = tx.run(
            "MATCH (u:User {id: $userId}) " +
            "CREATE (o:Order {id: $orderId, state: 'CREATED'}) " +
            "CREATE (u)-[:PLACED]->(o) " +
            "RETURN o.id AS orderId",
            Map.of("userId", userId, "orderId", orderId)
        );
        return result.single().get("orderId").asString();
    });
}
```

Khi một transaction commit thành công, những thay đổi của transaction được commit cùng nhau trong database đó. Nếu người dùng không tồn tại, `MATCH` không tạo bản ghi; `result.single()` sẽ báo lỗi, transaction không thể được coi là hoàn thành. Cần constraint định danh duy nhất cho `User.id` và `Order.id` để bảo vệ dữ liệu, cùng policy nếu request trùng `orderId`.

### 8.1. Cạnh tranh trên graph vẫn cần thiết kế

Transaction nguyên tử **không tự giải quyết** mọi race condition giữa hai transaction. Ví dụ:

- Hai request đồng thời kiểm tra “chưa có relationship này” rồi cùng `CREATE` có thể tạo hai cạnh nếu không có constraint hoặc cách cập nhật cạnh tranh phù hợp.
- Hai transaction cùng đọc số lượng ghế còn lại và tạo quan hệ đặt ghế có thể vượt giới hạn nếu không khóa/serialize hoặc biểu diễn bất biến bằng cấu trúc được bảo vệ.
- `MERGE` giúp tìm hoặc tạo theo pattern, nhưng cần unique constraints phù hợp và kiểm thử cạnh tranh; không coi mọi `MERGE` phức tạp là bảo đảm độc nhất toàn đồ thị.

`executeWrite` của Java driver có thể retry callback với một số lỗi transient; chỉ thực hiện thao tác Neo4j trong callback. Không gửi email, tính phí qua API ngoài hoặc phát event trực tiếp khi callback có thể chạy lại.

### 8.2. Phạm vi database, cluster và bookmark

- Transaction Neo4j hoạt động trong phạm vi **một database**; việc sửa hai database khác nhau hoặc Neo4j + MongoDB không tự thành một commit thống nhất.
- Driver routing và bookmarks giúp quản lý đọc sau ghi/thứ tự nhân quả (causal ordering) trong cluster theo semantics được hỗ trợ; chúng không thay thế transaction phân tán.
- Chọn database rõ ràng bằng `SessionConfig.forDatabase` để không vô tình giao dịch trên database mặc định khác.

## 9. Khi cần thay đổi nhiều store: workflow, outbox và saga

Trên một request đặt hàng, có thể cần:

```mermaid
sequenceDiagram
    participant A as Java Order API
    participant M as MongoDB
    participant R as Redis
    participant P as Payment service
    A->>M: Transaction: tạo order PENDING + outbox
    M-->>A: Commit
    A->>P: Yêu cầu thanh toán bằng paymentRequestId
    P-->>A: Thành công / thất bại / chưa biết
    A->>M: Chuyển trạng thái order có điều kiện
    A-->>R: Invalidate cache (có thể retry)
```

Đây là **quy trình nhiều trạng thái**, không phải transaction ACID xuyên ba thành phần. Các bước có thể tạm thời không đồng bộ và phải được thiết kế để tiếp tục khi một bước lỗi.

### 9.1. Transactional outbox

Khi thay đổi nguồn sự thật và muốn phát sự kiện đáng tin cậy:

1. Ghi entity nghiệp vụ và một bản ghi `outbox` **trong cùng transaction của store hỗ trợ** (ví dụ cùng MongoDB transaction).
2. Chỉ khi commit thành công, worker mới đọc outbox rồi gửi event.
3. Nếu gửi thành công nhưng worker crash trước khi đánh dấu “đã gửi”, event có thể bị phát lại. Consumer phải **idempotent** dựa trên `eventId`.
4. Trạng thái outbox, retry và dead-letter cần được quan sát, có quy trình xử lý và đối soát.

Không gọi đó là **exactly once delivery** chỉ nhờ outbox: ở biên mạng giữa publish và xác nhận vẫn có khả năng gửi lặp. Outbox hỗ trợ **at-least-once delivery + idempotent processing** theo thiết kế.

### 9.2. Saga và bù trừ

Nếu không thể commit nguyên tử các thao tác qua nhiều service, dùng các bước có trạng thái và bù trừ theo quy tắc nghiệp vụ:

| Bước | Tác động | Nếu bước sau thất bại |
| --- | --- | --- |
| `ReserveInventory` | Giữ hàng, đánh dấu reservation ID | `ReleaseInventory` với idempotency |
| `AuthorizePayment` | Giữ quyền thu tiền | `VoidAuthorization` hoặc quy trình hoàn tiền phù hợp |
| `ConfirmOrder` | Chuyển `PENDING → CONFIRMED` | Đối soát, phục hồi trạng thái; không “xóa bừa” lịch sử |
| `UpdateCache` | Cập nhật/loại bỏ cache | Retry/invalidate theo nguồn sự thật |

Bù trừ **không đảo ngược thời gian**: email đã gửi không thể “thu hồi”, hoàn tiền có độ trễ và chi phí, sự kiện đã được đọc bởi hệ khác. State machine cần thể hiện `PENDING`, `CONFIRMED`, `FAILED`, `COMPENSATING` và các kết quả không xác định. Đặt deadline/timeout và kiểm tra việc bù trừ chính nó có thể lỗi.

### 9.3. Chọn nguồn sự thật rõ ràng

Không có bảo đảm tự nhiên rằng MongoDB order, Redis cache và Neo4j relationship cùng thay đổi nguyên tử. Thường chọn **một nguồn sự thật cho mỗi bất biến**, các bản sao như cache/search/graph projection cập nhật bằng event và cho phép trễ theo SLO. Khi hai bất biến thực sự phụ thuộc nhau, cân nhắc đưa phần cần commit cùng nhau về một transaction boundary thay vì mở rộng nhiều store rồi dùng giả định “cuối cùng sẽ khớp”.

## 10. Timeout và retry: không biết kết quả khác với thất bại

```mermaid
sequenceDiagram
    participant J as Java client
    participant D as NoSQL database
    J->>D: UPDATE requestId=R42
    D->>D: Kiểm tra điều kiện và commit
    D--xJ: Mất response
    Note over J: Timeout không chứng minh abort
    J->>D: Tra theo requestId hoặc trạng thái nghiệp vụ
    D-->>J: Đã áp dụng / chưa áp dụng / vẫn chưa rõ
```

Ba kết quả phải tách:

- **Thất bại chắc chắn trước commit:** Ví dụ validation lỗi ngay ở client, không có lệnh gửi đi.
- **Commit chắc chắn:** Driver nhận thành công theo write concern/consistency đã chọn; còn phải hiểu failure model.
- **Không xác định:** Timeout, mất kết nối trong lúc commit, phiên leader thay đổi; client không biết hiệu ứng đã xảy ra chưa.

Biện pháp thực hành:

1. Dùng `requestId`/`orderId` duy nhất ổn định và unique constraint/CAS phù hợp.
2. Với thay đổi quan trọng, lưu trạng thái request đã xử lý cùng giao dịch nguồn sự thật nếu có thể.
3. Đọc lại trước khi retry thao tác không idempotent; đừng gọi lại `INCRBY`, `$inc` hoặc charge payment chỉ vì timeout.
4. Driver tự retry transaction/callback có thể thực hiện mã callback nhiều lần; giữ callback không có side effect bên ngoài.
5. Retry có giới hạn, backoff + jitter và ngân sách deadline; phân biệt lỗi transient với vi phạm bất biến/permission/version.
6. Ghi log queryName, operationId, attempt, outcome, latency, consistency/write concern và error code; tránh log credential và dữ liệu nhạy cảm.

## 11. Chọn ranh giới bằng ma trận quyết định

| Nghiệp vụ và bất biến | Cấp nhỏ nhất đáng thử | Công nghệ/cơ chế | Điều cần xác minh |
| --- | --- | --- | --- |
| Chỉ trừ tồn cho một SKU | Một record/key/partition | MongoDB conditional `updateOne`; Redis Lua; Cassandra LWT | Hai request cùng tranh 1 đơn vị chỉ 1 thành công |
| Cập nhật nhiều field của hồ sơ | Một document/Hash/node | MongoDB `$set`/`$inc`; Redis Hash script; Neo4j transaction | Không mất field khác; version phát hiện xung đột |
| Tạo order + giảm tồn trong cùng MongoDB deployment | Nhiều document | MongoDB multi-document transaction | Lỗi ở bước insert khiến trừ tồn rollback |
| Tạo node + nhiều edge cùng database graph | Nhiều node/relationship | Neo4j transaction | Không còn graph dở dang sau abort |
| Ghi một partition gồm nhiều cell Cassandra | Một partition | Mutation/batch trong partition | Tính atomicity và isolation theo CQL contract, không dựa vào cross-partition |
| Cập nhật hai partition Cassandra theo một điều kiện | Vượt partition | Thiết kế lại aggregate; nhiều bước có trạng thái hoặc hệ khác hỗ trợ transaction phù hợp | Không dùng logged batch như transaction có isolation |
| Cập nhật Redis + MongoDB + thanh toán | Nhiều store/service | Outbox, saga, idempotency, reconciliation | Chịu crash giữa bước và event gửi lặp |

**Tối ưu từ nghiệp vụ:** Nếu một bất biến trải trên nhiều record không có transaction phù hợp, cân nhắc thay aggregate hoặc luồng nghiệp vụ; đừng chỉ tăng consistency level hay dùng một batch lớn để tạo cảm giác an toàn.

## 12. Thiết kế test chứng minh atomicity và concurrency

| Test | Cách tiến hành | Tiêu chí chấp nhận |
| --- | --- | --- |
| **Tranh đơn vị cuối cùng** | 100 request cùng giữ SKU còn 1 | Tối đa một yêu cầu giữ thành công; `available` không âm |
| **Cập nhật nhiều field** | Thay city và xóa avatar rồi chặn lỗi giữa thao tác | Một lệnh/transaction đúng phạm vi; field khác không mất |
| **MongoDB transaction abort** | Cố tình làm `orders.insertOne` lỗi sau khi đã giảm tồn trong transaction | Không tồn tại hiệu ứng trừ tồn đã commit |
| **Redis script** | Cho hai caller chạy script trên cùng key; đưa dữ liệu không hợp lệ | Không chen lệnh; phát hiện trường hợp script lỗi sau ghi để tránh giả định rollback |
| **Redis Cluster** | Dùng hai key khác hash slot trong multi-key script/transaction | Phát hiện lệnh không được hỗ trợ; thiết kế key đúng slot khi cần |
| **Cassandra LWT** | Hai client cùng version, cùng SKU | Chỉ một CAS báo `[applied]=true` |
| **Cassandra logged batch** | Ngắt kết nối khi ghi hai partition, quan sát giữa chừng/khôi phục | Không tuyên bố snapshot atomic đa partition; xác nhận quy tắc recovery thực tế |
| **Neo4j transaction abort** | Tạo node và cạnh rồi gây lỗi trước commit | Transaction abort, không có node/cạnh dở dang |
| **Timeout sau commit** | Proxy cố ý làm mất response | Retry/tra cứu theo request ID không tạo hai order/hai charge |
| **Outbox phát lặp** | Worker gửi event xong crash trước khi đánh dấu | Consumer nhận lặp nhưng hiệu ứng nghiệp vụ chỉ áp dụng một lần |
| **Failover** | Mất primary/coordinator trong khi ghi | Kết quả, RPO/RTO và trạng thái chưa xác định được phân loại chính xác |
| **Tải đồng thời** | Benchmark dưới các mức concurrency/partition skew | p95/p99, retry rate, contention, throughput đạt SLO và invariant đúng |

Không chỉ đếm số request trả mã 200: phải kiểm tra **trạng thái persisted cuối cùng**, số bản ghi, tổng tồn, dấu vết bù trừ, event outbox và tình huống response bị mất.

### 12.1. Một kịch bản thử cạnh tranh có thể lặp

```text
Khởi tạo: available=1, reserved=0, version=1
Cùng bắt đầu: 100 futures gọi reserve(sku, quantity=1)
Chờ hoàn thành, ghi lại từng response và requestId
Đọc kết quả từ nguồn sự thật, không dựa vào cache
Assert:
  successfulReservations <= 1
  available >= 0
  available + reserved == 1
  mọi request thành công đều có dấu vết bền vững theo contract
Lặp lại với failover/timeout và retry cùng requestId
```

Với MongoDB hoặc Cassandra, không nên chạy test LWT/transaction trên topology không hỗ trợ hoặc khác production rồi suy rộng kết luận. Với Redis, test single-instance atomicity không chứng minh failover durability. Với Neo4j, cần test tương tác transaction đồng thời với uniqueness constraints thực tế.

## 13. Những sai lầm cần nhận diện

- Dùng `READ stock → if → WRITE stock` trong Java rồi coi hai bước là nguyên tử.
- Coi `QUORUM`, `majority`, `WAIT` là bảo đảm giao dịch đa bản ghi.
- Coi Redis `MULTI/EXEC` là rollback khi một command runtime lỗi.
- Dùng Redis Lua quá nhiều bước nhưng không validate trước khi ghi, rồi giả định script tự hoàn tác.
- Xem Cassandra logged batch nhiều partition như một transaction có isolation và snapshot toàn phần.
- Coi MongoDB transaction tự động bao trùm cả Redis, message broker hoặc dịch vụ thanh toán.
- Gọi side effect bên ngoài trong MongoDB `withTransaction` hoặc Neo4j `executeWrite` có thể được retry.
- Tin rằng transaction Neo4j tự ngăn mọi cạnh trùng hoặc write skew mà không có constraint/lock/cạnh tranh phù hợp.
- Chạy nhiều lệnh theo tuần tự trong Java rồi gọi đó là “một transaction”, dù không có session/transaction server.
- Retry timeout bằng cách tạo lại đơn hoặc trừ tiền với ID mới.
- Thiết kế bù trừ nhưng không theo dõi trạng thái bù trừ lỗi, lệnh lặp hoặc event bị gửi lại.
- Chỉ test đường thành công, không tiêm lỗi ở ranh giới commit, failover và lúc response biến mất.

## 14. Bài tập thiết kế

**Tình huống:** Ứng dụng Java cần giữ hàng và tạo đơn. Dữ liệu ban đầu:

```text
inventory:
  sku = "S-42", available = 2, reserved = 0, version = 9
orders:
  (chưa có)
cache:
  Redis giữ stock summary
payments:
  Payment Service nằm ngoài hệ NoSQL
```

**Phần A — Chọn ranh giới.** Giải thích vì sao:

1. Thay `available` và `reserved` trên cùng một document MongoDB có thể dùng một conditional update.
2. Tạo order document và cập nhật inventory document cần transaction nếu muốn commit cùng nhau trong MongoDB.
3. Redis Hash có thể dùng Lua cho điều kiện tồn kho một key; cập nhật Redis cache cùng MongoDB không tự nguyên tử.
4. Cassandra có thể dùng LWT cho một partition stock, nhưng ghi hai partition bằng logged batch không thay thế transaction có isolation.
5. Neo4j có thể tạo nhiều node/relationship trong một database transaction nhưng không bao trùm Payment Service.

**Phần B — Mã Java.** Viết pseudo-code hoặc code dùng driver phù hợp cho ít nhất hai phương án. Các bước bắt buộc:

- Validate `quantity > 0` và `requestId` không rỗng.
- Đảm bảo `available` không âm trong thao tác có cạnh tranh đồng thời.
- Đặt version/unique constraint/idempotency phù hợp với nguồn sự thật.
- Định nghĩa rõ cách phát event khi transaction commit.
- Xử lý version conflict, timeout và kết quả không xác định sau commit.

**Phần C — Thử lỗi.** Lập ma trận với sự cố: crash ngay sau reserve, lỗi insert order, lỗi payment, cache Redis không khả dụng, event gửi lặp và timeout sau commit. Với từng sự cố, chỉ ra trạng thái hợp lệ, bước retry hoặc bù trừ, phép đo chứng minh bất biến.

**Phần D — Thảo luận.** Nếu yêu cầu mới là “không bao giờ hiển thị đơn CONFIRMED khi thanh toán còn PENDING”, nên thay đổi quy tắc chuyển trạng thái và API response thế nào? Điều đó có đòi transaction phân tán giữa MongoDB và Payment Service không, hay có thể dùng state machine để không tạo lời hứa sai?

## 15. Checklist trước khi triển khai

- [ ] Bất biến nghiệp vụ và tập dữ liệu phải commit cùng nhau được mô tả rõ.
- [ ] Đã xác định ranh giới nguyên tử thực: command, document/key, partition, nhiều record trong cùng database hay workflow đa dịch vụ.
- [ ] Phân biệt atomicity, isolation, replica consistency và durability; nêu failure model của lời hứa.
- [ ] Chọn thao tác native phù hợp: MongoDB conditional update/transaction; Redis script/`WATCH`; Cassandra LWT; Neo4j transaction.
- [ ] Có cơ chế chống lost update, constraint duy nhất và xử lý xung đột concurrent writers.
- [ ] Không suy ra rollback từ Redis `MULTI/EXEC` hoặc transaction đa partition từ Cassandra logged batch.
- [ ] Callback transaction không tạo side effect bên ngoài có thể nhân đôi khi retry.
- [ ] Giao dịch nhiều store có nguồn sự thật, outbox/saga, idempotency và trạng thái bù trừ.
- [ ] Timeout sau commit được xử lý như kết quả chưa xác định; request ID ổn định để đối soát.
- [ ] Đã thử cạnh tranh cùng khóa, cross-partition, crash giữa bước, failover, event gửi lặp và khôi phục.
- [ ] Đo throughput, p95/p99, contention và chi phí transaction/LWT dưới tải dự kiến.

**Tiêu chí hoàn thành:** Với mỗi yêu cầu ghi, bạn phải nói được **(1)** những thay đổi nào bắt buộc commit cùng nhau, **(2)** store bảo đảm atomicity đến đâu, **(3)** cơ chế nào chống ghi đồng thời sai, **(4)** điều gì xảy ra khi một bước/commit không xác định, và **(5)** phép thử nào chứng minh bất biến được giữ. Khi năm điểm này rõ ràng, lựa chọn MongoDB, Redis, Cassandra hay Neo4j sẽ dựa trên hợp đồng dữ liệu và giới hạn thật của từng engine.

