# Coi mọi kho phi quan hệ đều không có lược đồ hoặc không hỗ trợ giao dịch

## 1. Hiểu lầm dễ khiến thiết kế NoSQL thất bại

Khi chuyển từ cơ sở dữ liệu quan hệ sang MongoDB, Redis, Cassandra hoặc Neo4j, một số nhóm phát triển đưa ra hai kết luận quá mức:

- **“NoSQL là schemaless”:** có thể ghi bất kỳ kiểu dữ liệu hoặc cấu trúc nào mà không cần thiết kế lược đồ, kiểm tra dữ liệu, migration hay ràng buộc.
- **“NoSQL không có transaction”:** muốn thay đổi dữ liệu liên quan thì phải tự xử lý toàn bộ, mọi thao tác đều có thể bị xen ngang hoặc mất tính nguyên tử.

Cả hai kết luận đều **sai nếu áp dụng cho toàn bộ hệ NoSQL**. Sự thật phụ thuộc vào **sản phẩm, mô hình dữ liệu, thao tác cụ thể, topology, phiên bản và phạm vi giao dịch**. MongoDB có thể xác thực schema document và hỗ trợ giao dịch nhiều document trong điều kiện phù hợp; Redis có các lệnh nguyên tử và MULTI/EXEC; Cassandra có lược đồ CQL chặt chẽ và thao tác điều kiện kiểu lightweight transaction; Neo4j có transaction ACID cho thao tác graph và các ràng buộc schema.

Trong module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, mục tiêu là học Java truy cập document, key-value, wide-column và graph, đánh giá chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi. Bài này nhấn mạnh cách **tránh thiết kế theo nhãn “NoSQL”**, thay bằng cách đọc hợp đồng dữ liệu và khả năng thực tế của từng hệ.

### 1.1. Một tình huống thực tế

Ứng dụng đặt hàng dùng:

- MongoDB lưu đơn hàng và lịch sử thanh toán.
- Redis lưu cache, số lượng tồn kho tạm và idempotency key.
- Cassandra lưu sự kiện trạng thái theo tenant và ngày.
- Neo4j lưu quan hệ giữa người dùng, nhóm mua hàng và chương trình ưu đãi.

Developer A cho rằng “NoSQL không có schema”, nên insert MongoDB document thiếu `tenantId`; một batch job sau đó đọc tài liệu như thể trường ấy luôn tồn tại, dẫn đến lỗi và nguy cơ lọt dữ liệu tenant. Developer B tin “NoSQL không có transaction”, nên ghi hai document MongoDB liên quan bằng hai lệnh độc lập mặc dù use case đòi hỏi chúng commit cùng nhau. Developer C lại cho rằng vì Redis có `MULTI/EXEC` nên có thể rollback giao dịch gồm Redis và MongoDB. Cả ba lựa chọn đều xuất phát từ khái quát hóa sai.

**Kết luận cốt lõi:** phải trả lời riêng hai câu hỏi: **dữ liệu nào được phép tồn tại?** và **những thay đổi nào được bảo đảm cùng xảy ra hoặc cùng thất bại?**

## 2. “Schema” không chỉ là bảng và cột

Schema là **hợp đồng về cấu trúc, kiểu, ý nghĩa, ràng buộc và cách truy xuất dữ liệu**. Lược đồ có thể được lưu và kiểm tra bởi database, được định nghĩa bởi ứng dụng, hoặc tồn tại ở cả hai nơi.

| Loại lược đồ | Được thể hiện ở đâu? | Ví dụ |
| --- | --- | --- |
| **Schema lưu trữ** | Cấu trúc mà storage engine tổ chức và giải mã. | BSON document, Redis data type, CQL row/partition, Neo4j node và relationship. |
| **Schema được database thực thi** | DDL, validator, constraint, index. | MongoDB `$jsonSchema`, Cassandra `CREATE TABLE`, Neo4j uniqueness constraint. |
| **Schema của ứng dụng** | Java DTO/record, codec, serializer, domain model. | `OrderRequest` phải có `tenantId` hợp lệ và trạng thái thuộc tập cho phép. |
| **Schema thông điệp / API** | OpenAPI, JSON Schema, Avro/Protobuf, event contract. | `OrderPlacedV2` chứa `eventId` và `schemaVersion`. |
| **Schema truy vấn / truy cập** | Quy tắc partition key, key prefix, labels và index. | Cassandra cần partition key; Redis key `stock:{sku}:available`. |
| **Bất biến nghiệp vụ** | Quy tắc không thể chỉ diễn đạt bằng kiểu dữ liệu. | Một đơn `PAID` không thể trở lại `NEW` nếu không có thao tác hoàn tiền thích hợp. |

“Schema linh hoạt” nghĩa là một số ràng buộc có thể được **định nghĩa hoặc kiểm soát ngoài database**, chứ không có nghĩa dữ liệu không có hợp đồng. Ngược lại, “schema cố định” không đồng nghĩa mọi bất biến đã được kiểm tra: bảng Cassandra khai báo `price decimal` không tự ngăn giá âm nếu thiếu validation nghiệp vụ.

### 2.1. Schema-on-write và schema-on-read

- **Schema-on-write:** kiểm tra kiểu/ràng buộc lúc ghi hoặc cập nhật. Ví dụ MongoDB collection validator từ chối document sai dạng; CQL table không nhận giá trị khác kiểu đã khai báo.
- **Schema-on-read:** dữ liệu được diễn giải và kiểm tra khi đọc. Ví dụ Java đọc MongoDB document cũ rồi chuyển từ `schemaVersion=1` sang DTO hiện tại.

Hai cách **có thể cùng tồn tại**. MongoDB có thể lưu nhiều version document nhưng vẫn có validator cho các trường cốt lõi. Cassandra có schema chặt ở table, trong khi một cột `text` chứa JSON cần schema riêng do ứng dụng thực thi. Neo4j có node property động nhưng service vẫn có thể bắt buộc các thuộc tính và quan hệ theo hợp đồng.

Một hệ thống tốt không chọn “cứng” hay “linh hoạt” theo cảm tính, mà ghi rõ **nơi nào chịu trách nhiệm xác thực mỗi ràng buộc**, cách xử lý dữ liệu kế thừa và cách phát hiện sai lệch.

## 3. “Transaction” cũng có nhiều cấp độ bảo đảm

Một thao tác có thể nguyên tử trên **một khóa**, **một document**, **một partition**, **nhiều document cùng database** hoặc **một giao dịch graph**. Cùng từ “transaction” không bảo đảm chúng có phạm vi và tính chất giống nhau.

Các khái niệm cần phân biệt:

1. **Atomicity:** các thay đổi thuộc phạm vi được định nghĩa xảy ra trọn vẹn hoặc không xảy ra theo hợp đồng của hệ thống.
2. **Isolation:** thao tác đồng thời có thể quan sát/can thiệp lẫn nhau đến đâu; không tự suy ra serializable isolation từ tên “transaction”.
3. **Durability:** dữ liệu đã được xác nhận còn tồn tại sau loại sự cố nào; phụ thuộc persistence, replication, write concern và topology.
4. **Consistency của ACID:** transaction bảo vệ các bất biến do mô hình/DB quản lý, khác với “consistency level” ở hệ phân tán.
5. **Conditional write / CAS:** cập nhật chỉ khi điều kiện trên trạng thái hiện tại đúng, giúp kiểm soát cạnh tranh; không nhất thiết có nghĩa giao dịch nhiều thực thể.
6. **Distributed transaction đa kho:** thay đổi MongoDB, Redis, Cassandra và Neo4j cùng một đơn vị atomic; **không tự xuất hiện** chỉ vì chúng được gọi trong một method Java.

### 3.1. Bảng so sánh khái niệm

| Hệ | Schema/ràng buộc tiêu biểu | Bảo đảm giao dịch/atomicity tiêu biểu | Điều **không** được tự suy ra |
| --- | --- | --- | --- |
| **MongoDB** | Document BSON linh hoạt; collection validation, unique index, codec và DTO. | Ghi một document nguyên tử; multi-document transaction được hỗ trợ trên topology phù hợp. | Mọi collection tự có schema nghiêm ngặt; một transaction MongoDB bao gồm Redis/Cassandra. |
| **Redis** | Key và kiểu dữ liệu rõ (string, hash, list, set, zset, stream); hợp đồng key/payload do app quản lý. | Lệnh đơn nguyên tử theo mô hình thực thi Redis; `MULTI/EXEC`, `WATCH` và Lua hỗ trợ nhóm thao tác có điều kiện trong phạm vi tương ứng. | `MULTI/EXEC` rollback như SQL; lệnh Redis đã ack đương nhiên bền qua mọi sự cố. |
| **Cassandra** | CQL `CREATE TABLE`, kiểu cột, partition/clustering key và ràng buộc mô hình truy vấn. | Ghi có semantics theo partition/replica; conditional updates bằng LWT; batch có semantics riêng, không cung cấp SQL-style transaction isolation tổng quát. | BATCH là giao dịch OLTP xuyên partition với rollback và isolation mạnh. |
| **Neo4j** | Labels, relationship types, properties; indexes/constraints tùy phiên bản/edition. | Database transaction ACID cho các thao tác graph trong phạm vi hỗ trợ. | Không cần schema hoặc transaction; Neo4j transaction bao trùm MongoDB/Redis. |

Bảng là **định hướng lựa chọn**, không phải đặc tả tất cả tùy chọn và phiên bản. Muốn quyết định một invariant cụ thể, phải xác minh đúng API và điều kiện triển khai của driver/database.

## 4. MongoDB: linh hoạt document nhưng không có nghĩa vô lược đồ

MongoDB cho phép document cùng collection có tập trường khác nhau; điều đó hữu ích khi tiến hóa dữ liệu. Tuy nhiên, dữ liệu thiếu trường bắt buộc, sai kiểu hoặc có trạng thái ngoài tập cho phép vẫn có thể làm hỏng nghiệp vụ.

### 4.1. Đặt ràng buộc ngay tại collection khi phù hợp

Ví dụ một collection mới có validator JSON Schema cho các trường cốt lõi:

```javascript
db.createCollection("orders", {
  validator: {
    $jsonSchema: {
      bsonType: "object",
      required: ["tenantId", "orderId", "status"],
      properties: {
        tenantId: { bsonType: "string", minLength: 1 },
        orderId:  { bsonType: "string", minLength: 1 },
        status:   { enum: ["NEW", "PAID", "CANCELLED"] },
        amount:   { bsonType: ["decimal", "null"] }
      }
    }
  },
  validationLevel: "strict",
  validationAction: "error"
});
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true }
);
```

Đây là schema **ví dụ** cho collection được tạo mới; khi triển khai thực tế, phải chọn biểu diễn amount và luật tiền tệ phù hợp, không coi `null` là giá trị hợp lệ nếu nghiệp vụ cấm. Unique index ghép `tenantId + orderId` chống trùng trong phạm vi tương ứng, nhưng **không tự xác thực người đang truy cập thuộc tenant nào**.

Các câu hỏi cần trả lời trước khi mở validation:

- Dữ liệu cũ đã tuân thủ validator chưa? Nếu chưa, cần backfill, migration hoặc chính sách chuyển tiếp.
- Những đường ghi nào có thể dùng quyền `bypassDocumentValidation`? Hạn chế quyền bypass khi không thật sự cần.
- Validator kiểm tra *trường nào và kiểu gì*; domain service vẫn phải kiểm tra chuyển trạng thái, quyền tenant và các invariant nhiều thực thể.
- `validationLevel` và `validationAction` có chế độ khác nhau; đừng giả định mọi thao tác ghi lịch sử đều bị từ chối nếu đang dùng chế độ không nghiêm ngặt.
- Index có chi phí lưu trữ/ghi; cần kiểm tra query shape và uniqueness với dữ liệu thật.

### 4.2. DTO và codec Java vẫn là schema

Ví dụ Spring/Java:

```java
record CreateOrderRequest(
    String orderId,
    String status,
    BigDecimal amount
) {}

record OrderDocument(
    String orderId,
    String tenantId,
    String status,
    BigDecimal amount,
    long schemaVersion
) {}
```

Request không cho phép caller gửi `tenantId` để tự quyết định quyền. Service lấy tenant từ ngữ cảnh đã xác thực, validate `orderId`, `status` và `amount`, rồi map các field được phép vào document. Khi đọc document cũ, ứng dụng phải có chính sách cho `schemaVersion`, trường bị thiếu, kiểu thay đổi và dữ liệu không hợp lệ.

Mặc dù document có thể chứa các trường mới, `ObjectMapper`/MongoDB codec có thể có quy tắc khác nhau khi gặp unknown fields hoặc kiểu không khớp. Khả năng deserialize không chứng minh dữ liệu phù hợp nghiệp vụ.

### 4.3. MongoDB hỗ trợ giao dịch nhiều document

MongoDB ghi một document theo thao tác đơn có tính nguyên tử. Khi một use case cần cập nhật **hai document/collection cùng lúc**, MongoDB cũng hỗ trợ transaction nhiều document trong điều kiện topology/phiên bản phù hợp (ví dụ replica set hoặc sharded cluster được hỗ trợ).

Mã Java Driver minh họa:

```java
TransactionOptions options = TransactionOptions.builder()
    .readConcern(ReadConcern.SNAPSHOT)
    .writeConcern(WriteConcern.MAJORITY)
    .build();

try (ClientSession session = mongoClient.startSession()) {
    session.withTransaction(() -> {
        orders.insertOne(session,
            new Document("_id", orderId)
                .append("tenantId", trustedTenantId)
                .append("status", "NEW"));

        auditEntries.insertOne(session,
            new Document("orderId", orderId)
                .append("event", "CREATED"));

        return null;
    }, options);
}
```

Các biến và import phụ thuộc vào driver/ứng dụng; `mongoClient` đã được tạo với topology cho phép transaction. MongoDB Driver có cơ chế retry theo loại lỗi của transaction, nên **callback của `withTransaction` có thể chạy lại**. Không gửi email, gọi payment gateway hoặc publish sự kiện không idempotent bên trong callback rồi giả định nó chỉ chạy một lần.

Transaction không miễn trừ việc thiết kế index, phân quyền, giới hạn thời gian và tài nguyên; giao dịch nhiều document có chi phí và không phải mặc định tối ưu hơn thiết kế một document phù hợp aggregate. Cũng không tự bảo đảm atomicity với Redis, Cassandra hoặc Neo4j.

## 5. Redis: không có bảng SQL nhưng vẫn có kiểu, hợp đồng và atomicity

Redis không có schema bảng theo nghĩa truyền thống, song mỗi key có **kiểu dữ liệu** và mỗi loại lệnh có điều kiện áp dụng rõ. `HGET` trên một key không phải hash có thể thất bại với lỗi kiểu; đọc value JSON bằng Java vẫn cần schema và validation.

### 5.1. Key naming cũng là một phần schema

Một hợp đồng khóa:

```text
order-cache:v2:tenant:{tenantId}:order:{orderId}
inventory:v1:sku:{sku}:available
idempotency:v1:tenant:{tenantId}:request:{requestId}
```

Cần định nghĩa:

- Kiểu Redis của mỗi key (`string`, `hash`, `stream`...), đơn vị giá trị, serializer và phiên bản.
- TTL, eviction policy và nguồn dữ liệu có thẩm quyền nếu key mất.
- Quy tắc xác minh tenant/owner; không đọc key tenant khác chỉ vì client biết key.
- Trạng thái hợp lệ của một giá trị, lỗi parse và cách migrate cache version cũ.
- Những key nào yêu cầu atomic update và liệu chúng phải nằm cùng hash slot trong Redis Cluster.

Ví dụ dùng Lettuce để thao tác hash:

```java
RedisCommands<String, String> cmd = connection.sync();

String key = "order-cache:v2:tenant:" + canonicalId(trustedTenantId)
           + ":order:" + canonicalId(orderId);

cmd.hset(key, Map.of(
    "status", "NEW",
    "schemaVersion", "2"
));

Map<String, String> fields = cmd.hgetall(key);
if (!"2".equals(fields.get("schemaVersion"))) {
    throw new IllegalStateException("Unsupported cache format");
}
```

`canonicalId(...)` là hàm ứng dụng phải tự định nghĩa; `trustedTenantId` lấy từ nguồn xác thực. Hợp đồng kiểu/phiên bản ở tầng Java tồn tại dù Redis không buộc một bảng cột cứng.

### 5.2. Lệnh đơn và giao dịch Redis

- `INCR` và nhiều lệnh đơn khác được thực thi nguyên tử theo semantics Redis: nhiều client không xen vào **giữa thao tác của một lệnh**.
- `MULTI`/`EXEC` sắp xếp nhóm lệnh để thực thi tuần tự mà lệnh từ client khác không chen vào giữa trong phạm vi node thực thi.
- `WATCH` hỗ trợ **optimistic concurrency**: kiểm tra key đã thay đổi trước `EXEC` để quyết định hủy giao dịch cạnh tranh.
- Lua script cho phép thực thi nhiều bước kiểm tra/cập nhật nguyên tử trên server trong phạm vi các key và node hợp lệ.

**Không nhầm với rollback của SQL:** Redis `MULTI/EXEC` không cung cấp rollback tổng quát khi một lệnh đã thực thi rồi gặp lỗi runtime. Lua script cũng có thể để lại thay đổi đã thực hiện trước một lỗi runtime, dù script không bị xen giữa bởi client khác. Phải validate kiểu, điều kiện và tham số trước khi thực hiện thao tác nhiều bước; không thiết kế dựa vào khả năng rollback ngầm.

Với Redis Cluster, nhóm thao tác nhiều key cần tuân thủ yêu cầu **cùng hash slot** tương ứng, nếu không có thể gặp `CROSSSLOT` hoặc giới hạn khác. Việc đưa tất cả key vào cùng slot để thuận tiện transaction lại có nguy cơ tạo hot slot.

### 5.3. Atomic không đồng nghĩa durable

Giả sử `INCR stock:reserved` trả kết quả thành công. Điều đó không tự bảo đảm tăng đếm sẽ tồn tại trong mọi sự cố mất node/điện, bởi persistence và replication của Redis có cấu hình/đánh đổi riêng (`RDB`, `AOF`, replication bất đồng bộ...). Một bản ghi có thể nguyên tử khi xử lý nhưng vẫn có độ bền không đáp ứng yêu cầu nghiệp vụ.

Đối với số dư, thanh toán hoặc tồn kho nghiêm ngặt, hãy xác định hệ thống nguồn có thẩm quyền và cách đối soát nếu Redis mất key hoặc failover. Không biến Redis thành ledger chỉ vì Redis có `MULTI/EXEC`.

## 6. Cassandra: lược đồ CQL chặt và giao dịch có phạm vi đặc thù

Cassandra được gọi là wide-column NoSQL nhưng **không phải database “schema-free”**. CQL định nghĩa table, kiểu cột, partition key và clustering columns. Cấu trúc này quyết định khả năng truy vấn hiệu quả, cách phân phối dữ liệu và phạm vi ghi/đọc.

### 6.1. Một bảng thiết kế theo truy vấn

```sql
CREATE TABLE orders_by_tenant_day (
    tenant_id text,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    amount decimal,
    PRIMARY KEY ((tenant_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Ý nghĩa:

- `(tenant_id, day_bucket)` là **partition key**; các hàng của tenant trong một ngày được đặt vào cùng partition logic.
- `created_at, order_id` là **clustering columns**, xác định thứ tự/hình dạng truy vấn trong partition.
- `status` và `amount` có kiểu CQL; dữ liệu không thể tự do đổi cấu trúc như JSON tùy ý.
- Schema phải phù hợp với truy vấn cần phục vụ; query thiếu partition key có thể dẫn đến scan/filtering tốn kém hoặc không được hỗ trợ theo cách mong muốn.
- Cassandra không tự kiểm tra mọi domain invariant: `status text` vẫn có thể là một chuỗi không hợp lệ nếu code không validate.

Nếu ứng dụng cần truy vấn đơn hàng theo `order_id` xuyên mọi tenant/ngày, có thể phải thiết kế thêm bảng theo truy vấn hoặc index phù hợp; không giả định chỉ cần một bảng như RDBMS sẽ tối ưu cho mọi access pattern.

### 6.2. Lightweight transaction (LWT): CAS cho thao tác điều kiện

Cassandra hỗ trợ **conditional write** qua cú pháp như `IF NOT EXISTS` hoặc `IF column = value`, thường gọi là **lightweight transaction**. Đây là công cụ hữu ích để tạo một giá trị duy nhất hoặc chuyển trạng thái có điều kiện trong phạm vi được hỗ trợ.

```sql
CREATE TABLE reservations_by_id (
    tenant_id text,
    reservation_id uuid,
    status text,
    PRIMARY KEY ((tenant_id), reservation_id)
);

INSERT INTO reservations_by_id (
    tenant_id, reservation_id, status
) VALUES (?, ?, ?)
IF NOT EXISTS;
```

Với Java Driver 4.x, ví dụ kiểm tra một phép insert điều kiện:

```java
PreparedStatement statement = session.prepare(
    "INSERT INTO reservations_by_id " +
    "(tenant_id, reservation_id, status) VALUES (?, ?, ?) " +
    "IF NOT EXISTS"
);

ResultSet result = session.execute(
    statement.bind(trustedTenantId, reservationId, "NEW")
);

if (!result.wasApplied()) {
    throw new IllegalStateException("Reservation already exists");
}
```

`wasApplied()` cho biết phép ghi có điều kiện đã được áp dụng hay không theo kết quả Cassandra trả về. Đây **không** phải một transaction đa bảng tùy ý: cần xem phạm vi partition, điều kiện, consistency và chi phí Paxos/LWT theo phiên bản được dùng.

LWT có chi phí đồng thuận và latency cao hơn thao tác ghi thường trong nhiều workload. Không áp dụng cho mọi insert chỉ vì muốn có cảm giác “ACID”.

### 6.3. BATCH không đồng nghĩa transaction kiểu SQL

Cassandra `BATCH` hữu ích trong một số trường hợp để nhóm nhiều mutation và bảo đảm semantics ghi theo loại batch, nhưng không có isolation và rollback đa hàng/bảng giống transaction tổng quát của RDBMS. Với **logged batch**, cơ chế batchlog giúp bảo đảm các mutation được áp dụng cuối cùng theo khả năng/điều kiện của hệ thống; không đồng nghĩa những reader khác sẽ không bao giờ thấy trạng thái trung gian giữa các partition. **Unlogged batch** xuyên nhiều partition không có cùng bảo đảm atomicity như logged batch.

Một batch rất lớn trải nhiều partition cũng có thể tăng tải coordinator, latency và network; không phải thủ thuật để tăng throughput tùy ý. Trường hợp ghi nhiều row trong một partition hoặc cần điều kiện CAS có quy tắc riêng và cần xem kỹ tài liệu/version cụ thể.

Ngoài ra:

- **Consistency level** như `ONE`, `LOCAL_QUORUM` và `QUORUM` xác định điều kiện phản hồi của đọc/ghi trên replica; không tương đương transaction isolation level trong SQL.
- **TTL** và tombstone làm thay đổi cách dữ liệu hết hạn và chi phí đọc; không phải cách tự động rollback.
- Kể cả khi ghi có consistency cao, vẫn cần xử lý timeout và **ambiguous outcome**: client không thể suy ra chắc write chưa xảy ra chỉ vì không nhận ack.

## 7. Neo4j: graph linh hoạt nhưng có schema/constraint và ACID transaction

Neo4j biểu diễn dữ liệu bằng **nodes, labels, relationships, properties**. Nó có tính linh hoạt về thuộc tính và cấu trúc quan hệ, nhưng vẫn hỗ trợ **indexes và constraints** để kiểm soát danh tính và truy vấn.

Ví dụ Cypher:

```cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;
```

Khả năng và cú pháp của constraints cần đối chiếu **Neo4j version/edition** thực tế; một số loại constraint yêu cầu edition phù hợp. Nếu cần uniqueness theo tenant, có thể chọn khóa nghiệp vụ tổng hợp (`tenantId + orderId`) và constraint/index phù hợp với phiên bản, tránh chỉ thêm `id` rồi nghĩ đã bảo vệ toàn bộ ngữ cảnh.

### 7.1. Transaction graph thực sự tồn tại

Một use case cần tạo order và quan hệ sở hữu trong **cùng Neo4j database** có thể đặt chúng trong một transaction:

```java
try (Session session = driver.session()) {
    session.executeWrite(tx -> {
        tx.run("""
            MATCH (u:User {id: $userId, tenantId: $tenantId})
            CREATE (o:Order {
                id: $orderId,
                tenantId: $tenantId,
                status: 'NEW'
            })
            CREATE (u)-[:PLACED]->(o)
            """,
            Map.of(
                "userId", trustedUserId,
                "tenantId", trustedTenantId,
                "orderId", orderId
            )
        ).consume();

        return null;
    });
}
```

`executeWrite` quản lý transaction theo API driver; callback có thể chạy lại trong một số tình huống retry. Vì vậy không gửi email, gọi thanh toán hoặc ghi Redis với side effect không idempotent ngay bên trong callback rồi giả định chúng commit/rollback cùng Neo4j.

Nếu không tìm thấy `User` trong `MATCH`, câu Cypher minh họa có thể tạo **0 order** mà không ném lỗi. Service cần xác minh kết quả/counter và xử lý thiếu user theo hợp đồng nghiệp vụ, đồng thời giữ kiểm tra quyền tenant. Transaction atomic không biến một truy vấn có logic thiếu kiểm tra thành đúng.

### 7.2. Một transaction graph không bao phủ nguồn dữ liệu ngoài

Neo4j transaction có thể bảo đảm các thay đổi node/relationship thuộc phạm vi transaction Neo4j. Nó không thể tự rollback một lệnh `INSERT` trong Cassandra hoặc `SET` Redis đã thực hiện. Cần cơ chế phối hợp bên ngoài như outbox, saga, idempotent event handlers và reconciliation.

**Sai lầm cần tránh:** tin rằng graph không có schema nên để bất kỳ label/relationship type nào đến trực tiếp từ payload người dùng rồi ghép vào query string. Schema linh hoạt vẫn đòi hỏi allowlist mô hình dữ liệu, parameterized values, kiểm tra quyền và giới hạn traversal.

## 8. Đặt các bảo đảm cạnh nhau để chọn đúng công cụ

| Nhu cầu nghiệp vụ | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Kiểm tra trường/kiểu khi ghi | Validator, typed mapping, unique index. | Key/data type + DTO/schema validator trong app. | CQL type/table/primary key. | Labels/properties + constraints và validation app. |
| Nguyên tử một thực thể | Ghi một document. | Một lệnh đơn, script theo điều kiện. | Mutation theo semantics key/partition; cần xem điều kiện và consistency. | Thao tác trong transaction graph. |
| Nhiều thực thể trong một kho | Multi-document transaction nếu topology hỗ trợ. | MULTI/EXEC/Lua theo phạm vi node/slot; **không rollback tổng quát**. | BATCH/LWT có semantics riêng, **không phải transaction tổng quát**. | ACID transaction trong Neo4j database. |
| Chặn cạnh tranh cập nhật | Version/conditional filter, unique index, transaction. | WATCH/CAS script, atomic commands. | LWT/IF condition. | Transaction + constraints + kiểm soát cạnh tranh. |
| Tham gia atomic commit xuyên MongoDB + Redis + Cassandra + Neo4j | Không có mặc định. | Không có mặc định. | Không có mặc định. | Không có mặc định. |
| Tính bền sau sự cố | Phụ thuộc write concern, replication, backup và topology. | Phụ thuộc persistence/replication/failover. | Phụ thuộc consistency, replication, commitlog và topology. | Phụ thuộc transaction/cluster/backup và topology. |

Bảng này giúp đặt câu hỏi đúng trước khi viết code. Nếu invariant nằm trong **một aggregate MongoDB**, model một document có thể đơn giản hơn transaction nhiều document. Nếu cần ghi nhận một event duy nhất theo reservation ID trong Cassandra, LWT có thể phù hợp; nếu cần rollback nhiều nghiệp vụ ở nhiều kho, LWT không giải quyết.

## 9. Tính linh hoạt của schema cần chiến lược tiến hóa dữ liệu

Khi nói “MongoDB/Neo4j linh hoạt”, rất dễ chọn cách sửa code hôm nay và để dữ liệu cũ tự tương thích. Nhưng với hệ phục vụ lâu dài, cùng một thời điểm có thể có:

- Document MongoDB từ phiên bản 1 thiếu field mới.
- Redis cache JSON version 1 trong khi Java service mới đã mong version 2.
- Cassandra table thêm cột mới nhưng writer cũ chưa gửi giá trị.
- Neo4j graph có node mới nhưng thiếu relationship bắt buộc cho query mới.
- Event producer và consumer được deploy lệch phiên bản.

Một chu trình **expand → migrate → contract** giúp giảm sự cố:

1. **Expand:** bổ sung field/cột/index/decoder mới theo cách tương thích ngược; giữ hỗ trợ dữ liệu cũ.
2. **Deploy reader tương thích:** đọc được cả phiên bản cũ và mới, với default **được định nghĩa rõ về nghiệp vụ**, không lấp field bảo mật bằng giá trị cho phép rộng.
3. **Deploy writer mới:** ghi schema mới/`schemaVersion` mới, nhưng vẫn tuân thủ giai đoạn chuyển tiếp.
4. **Backfill có kiểm soát:** chuyển dữ liệu cũ theo batch, giới hạn tải, theo dõi lỗi và tỷ lệ hoàn thành.
5. **Validate/invariant:** kiểm tra dữ liệu hiện hữu và đường ghi không còn vi phạm hợp đồng mới.
6. **Contract:** bỏ decoder/schema cũ và siết validator/constraint chỉ khi đã an toàn cho mọi consumer còn hoạt động.

Ví dụ cache key có phiên bản:

```text
order-cache:v1:tenant-a:order-1
order-cache:v2:tenant-a:order-1
```

Tạo cache v2 không tự chuyển được dữ liệu v1; cần fallback hợp lệ hoặc invalidate v1 theo chính sách. Với Redis cluster cần tính cả phân phối key/slot và nguy cơ hotspot. Với Cassandra, đổi primary key thường đồng nghĩa tạo bảng mới và chuyển dữ liệu, không chỉ `ALTER TABLE`.

**Không đánh đồng schema evolution với bỏ validation.** Nếu field chưa có ở document cũ, dịch vụ phải quyết định cách chuyển đổi hoặc từ chối có kiểm soát, không gán `isAdmin=true` hay tenant mặc định một cách nguy hiểm.

## 10. Ví dụ khi hiểu sai transaction làm lệch dữ liệu đa kho

Giả sử use case “đặt hàng” gồm bốn bước:

1. Lưu đơn hàng vào MongoDB.
2. Giảm giá trị tồn kho dự kiến trong Redis.
3. Phát sự kiện đơn hàng để Cassandra lưu lịch sử.
4. Cập nhật quan hệ đơn–khách tại Neo4j.

Nếu code chạy:

```java
mongoOrders.insert(order);
redisInventory.decrement(sku);
cassandraEvents.append(orderEvent);
neo4jGraph.linkOrderToCustomer(order);
```

thì không có một transaction bao trùm mọi thao tác. Nếu bước 3 timeout, không thể đơn giản gọi `rollback()` và kỳ vọng bước 1, 2 tự quay lại. Thậm chí một timeout có thể là kết quả **chưa rõ**: lệnh đã commit ở phía database nhưng client chưa nhận phản hồi.

### 10.1. Mẫu outbox với source of truth rõ ràng

```mermaid
sequenceDiagram
    participant API as Java Order Service
    participant M as MongoDB
    participant R as Outbox Relay
    participant C as Cassandra Consumer
    participant N as Neo4j Consumer
    participant K as Redis Cache
    API->>M: Transaction: order + outbox event
    M-->>API: Commit result
    R->>M: Poll/change stream outbox
    M-->>R: Event với ID ổn định
    R->>C: Publish/consume event
    R->>N: Publish/consume event
    R->>K: Invalidate cache
    Note over C,N: Consumer phải idempotent và có checkpoint
```

Mẫu này giả định MongoDB là **source of truth**, order và outbox event được commit trong **cùng MongoDB transaction** hoặc thiết kế atomic trên cùng document nếu phù hợp. Nó không tạo exactly-once toàn bộ hệ; relay có thể phát lại, consumer có thể nhận trùng và các read model sẽ có độ trễ.

Các điều kiện cần có:

- Mỗi event có `eventId`, `orderId` và version hoặc sequence được định nghĩa rõ.
- Consumer Cassandra/Neo4j/Redis không áp dụng side effect trùng với cùng event nếu nghiệp vụ yêu cầu.
- Lưu checkpoint/offset đủ bền để replay khi mất kết nối; checkpoint và effect cần cơ chế bảo đảm tránh “đã ack nhưng chưa xử lý”.
- Khi projection chậm, API quyết định rõ cho phép đọc eventual consistency hay chờ checkpoint.
- Khi xác nhận thanh toán/tồn kho nghiêm ngặt, không lấy cache Redis là chứng cứ duy nhất; cần quyết định authoritative store và quy tắc reservation.

### 10.2. Saga và compensation không phải rollback ACID

Một **saga** điều phối nhiều thao tác có thể có bước bù (compensation) như hủy reservation nếu tạo đơn thất bại. Nhưng bù không giống rollback nguyên tử:

- Có thể đã gửi email hoặc giao hàng, không thể “undo” như một write local.
- Bước bù cũng có thể thất bại và cần retry/idempotency.
- Trong khoảng trước khi bù, các kho có thể hiển thị trạng thái trung gian.
- Cần quan sát trạng thái saga, thời hạn xử lý, event version và quy trình đối soát thủ công cho trường hợp khó.

Dùng saga khi nghiệp vụ **chấp nhận trạng thái trung gian có kiểm soát** và thiết kế rõ cách phục hồi. Không chọn saga chỉ vì tin rằng mọi NoSQL đều thiếu transaction nội bộ.

## 11. Tránh “một dữ liệu, hai định nghĩa đúng” trong Java

Khi dữ liệu có thể nằm ở nhiều nơi, câu hỏi không chỉ là có transaction hay không mà còn là **ràng buộc được kiểm tra ở đâu và thời điểm nào**.

Ví dụ trường hợp “chỉ owner mới được xem đơn”:

- MongoDB validator kiểm tra `tenantId` là string, nhưng **không xác thực caller**.
- Redis cache chứa `orderId` và JSON, nhưng không biết người nào đang đọc cache key.
- Cassandra CQL table có `tenant_id` trong partition key, nhưng driver có thể truy vấn tenant khác nếu service dựng sai parameter.
- Neo4j uniqueness constraint kiểm tra ID, nhưng không biết quan hệ nào được phép xem.

Một luồng đọc an toàn:

```java
Optional<OrderView> findOrder(
        String orderId, AuthenticatedPrincipal principal) {

    String tenantId = principal.tenantId(); // Nguồn đáng tin cậy

    return repository.findByIdAndTenantId(orderId, tenantId)
        .filter(order -> authorization.canRead(principal, order))
        .map(order -> new OrderView(
            order.id(), order.status(), order.total()));
}
```

Các interface/record là hợp đồng ứng dụng cần triển khai. **Schema và transaction không thay thế authorization**. Khi thêm index/partition key hoặc đổi cache format, phải bảo đảm scoping theo tenant/owner được giữ nguyên.

Có thể đặt nhiều lớp bảo vệ: DTO validation, domain rule, DB validator/constraint, conditional update/transaction, logging có kiểm duyệt và kiểm thử integration. Mỗi lớp xử lý một loại lỗi, không có một lớp duy nhất đủ cho tất cả.

## 12. Hỏi đúng khi chọn database cho một use case

Trước khi thiết kế dữ liệu hoặc transaction, lập danh sách:

1. **Aggregate là gì?** Một đơn, một giỏ hàng, một quan hệ graph hay nhiều nguồn dữ liệu?
2. **Bất biến cần bảo vệ là gì?** Ví dụ không tạo trùng reservation, không cho tồn kho âm, trạng thái thanh toán chỉ chuyển hợp lệ.
3. **Phạm vi atomicity cần thiết?** Một document, một key, một partition, nhiều document hay nhiều kho?
4. **Điều kiện concurrency?** Một writer hay hàng nghìn writer cùng cập nhật một khóa; cần unique constraint hay compare-and-set?
5. **Read consistency nào đủ?** Read-your-writes, causal, snapshot, quorum hay eventual consistency được chấp nhận?
6. **Durability cần chịu lỗi nào?** Process crash, mất node, mất vùng, mất toàn cụm, thao tác xóa nhầm?
7. **Schema thực thi ở đâu?** Database DDL/validator, serializer, API, domain service; nếu dữ liệu cũ sai thì xử lý ra sao?
8. **Query pattern và shard/partition key?** Có dữ liệu nóng, phân vùng quá lớn hoặc scatter-gather khi mở rộng?
9. **Retry/idempotency?** Một timeout có thể để lại trạng thái gì; client có thể lặp lại lệnh không?
10. **Migration/observability?** Cần đo lỗi validation, constraint violation, transaction retry, LWT contention, cache format mismatch.

Trả lời bằng bằng chứng từ **phiên bản và deployment cụ thể**. Một bảng marketing “ACID/no schema” hoặc một tên framework Java không đủ để quyết định.

## 13. Bộ kiểm thử để bác bỏ hai hiểu lầm

Không chỉ kiểm thử happy path. Mỗi kho cần ca **dữ liệu sai cấu trúc**, **cạnh tranh**, **thất bại giữa chừng** và **phục hồi** để xác minh giới hạn thực tế.

| Hệ | Kiểm thử schema | Kiểm thử atomicity/concurrency | Kiểm thử lỗi và phục hồi |
| --- | --- | --- | --- |
| **MongoDB** | Insert thiếu `tenantId`/sai type bị validator từ chối. | Hai insert thuộc cùng transaction; rollback khi cố tình gây lỗi. | Chặn giữa transaction, retry/ambiguous commit và kiểm tra không nhân đôi. |
| **Redis** | `HGET` vào key kiểu string gây type error; JSON version sai bị app từ chối. | Nhiều client `INCR`; `WATCH` phát hiện sửa cạnh tranh; script có guard. | Xác minh `MULTI/EXEC` không rollback như SQL; thử mất cache và replay. |
| **Cassandra** | CQL từ chối sai kiểu/cột; query theo partition key đúng. | `IF NOT EXISTS`: hai client cùng tạo reservation, chỉ một được áp dụng. | Thử timeout có thể mơ hồ, batch semantics và dữ liệu qua replica/consistency. |
| **Neo4j** | Constraint/index ngăn khóa trùng theo cấu hình. | Tạo node + relationship trong transaction, cố tình throw để rollback. | Retry callback, kiểm tra relationship không tạo dở; failover và đọc sau commit. |
| **Đa kho** | Event/DTO version không tương thích bị xử lý có kiểm soát. | Không giả định transaction của một DB rollback được kho còn lại. | Relay trùng event, consumer fail giữa chừng, đối soát projection và cache. |

### 13.1. MongoDB: một ca âm tính về document validation

```java
Document invalid = new Document("orderId", "order-17")
    .append("status", "NEW"); // Thiếu tenantId

assertThrows(MongoWriteException.class,
    () -> orders.insertOne(invalid));
```

Đoạn kiểm thử giả định `orders` là collection **đã bật validator strict/error** như phần trước và không dùng quyền bypass. Import JUnit/driver tương ứng cần được bổ sung theo dự án. Nếu assertion lại thành công, hãy kiểm tra xem validator chưa được tạo, validation mode đang nới lỏng hoặc insert đang đi tới collection khác, thay vì kết luận MongoDB “không có schema”.

### 13.2. Cassandra: kiểm tra CAS bằng hai client đồng thời

Khởi tạo hai session/worker cùng cố insert `(tenantId, reservationId)` với `IF NOT EXISTS`. Kỳ vọng: **không quá một** thao tác được áp dụng; sau cùng có một bản ghi mang giá trị hợp lệ. Ghi đo latency khi tranh chấp để cân nhắc chi phí LWT. Cần dùng cùng keyspace, partition key và topology test phù hợp; không chứng minh điều này bằng fake repository.

### 13.3. Neo4j: rollback khi ném lỗi trong transaction

Trong một `executeWrite` callback, tạo node test và relationship rồi cố tình throw một exception trước khi callback hoàn tất. Sau đó query bằng session mới: node/relationship thuộc transaction lỗi phải **không tồn tại**. Việc callback có thể được retry đối với lỗi tạm thời cần được xét trong cách chọn loại lỗi và điều kiện kiểm thử.

### 13.4. Redis: phân biệt atomicity và rollback

Tạo một giá trị string cố định. Chạy `MULTI` gồm một lệnh tăng một key hợp lệ và một lệnh thao tác sai kiểu trên key string, sau đó `EXEC`. Quan sát lỗi lệnh và dữ liệu thực tế; đừng thiết kế assertion rằng mọi thay đổi trước lỗi đều được rollback. Thực hiện trên Redis riêng của test, dùng key prefix duy nhất và cleanup cuối test.

### 13.5. Kiểm tra giao dịch đa kho bằng failure injection

Thực thi workflow ghi MongoDB rồi **cố ý** làm Redis/Cassandra/Neo4j thất bại. Kỳ vọng không phải “MongoDB tự rollback” mà là trạng thái nghiệp vụ chuyển sang retry/compensation/reconciliation theo thiết kế. Ghi nhận event ID, số lần retry, trạng thái cuối và cách tránh xử lý trùng.

## 14. Các anti-pattern nổi bật

| Anti-pattern | Hậu quả | Cách thay thế |
| --- | --- | --- |
| “MongoDB schemaless nên không cần validator.” | Document sai kiểu/thiếu field lan vào nhiều consumer. | Validator phù hợp, DTO/domain validation và migration dữ liệu cũ. |
| “Cassandra NoSQL nên cột nào cũng thêm tùy ý lúc ghi.” | Query/schema không khớp, khó mở rộng và có thể lỗi CQL. | Thiết kế table/partition/clustering key theo access pattern. |
| “Neo4j graph linh hoạt nên không cần uniqueness constraint.” | Node/relationship trùng và query lệch nghĩa. | Constraint/index theo phiên bản/edition và kiểm tra nghiệp vụ. |
| “Redis là map bytes, serializer nào cũng ổn.” | Type mismatch, cache version lỗi hoặc unsafe deserialization. | Key/DTO/schema version rõ, serializer an toàn, TTL và validation. |
| “Tất cả NoSQL đều eventual consistency.” | Chọn sai đọc/ghi, không dùng được bảo đảm hiện có. | Chọn read/write concern, consistency và isolation theo từng hệ. |
| “NoSQL không có transaction nên ghi hai MongoDB collection độc lập.” | Dữ liệu nửa vời khi một lệnh lỗi. | Transaction phù hợp hoặc thiết kế aggregate một document. |
| “Redis MULTI/EXEC rollback lỗi như SQL.” | Một số thay đổi vẫn tồn tại sau lỗi runtime. | Validate trước, CAS/script đúng phạm vi và cơ chế bù khi cần. |
| “Cassandra BATCH = transaction đa bảng SQL.” | Giả định sai về isolation, tăng tải và có thể đọc trạng thái trung gian. | Hiểu batch semantics; dùng LWT khi cần CAS hoặc redesign. |
| “Transaction Neo4j commit được thì Redis cũng commit.” | Sai lệch giữa graph và cache/source of truth. | Outbox, projection, invalidation, idempotency. |
| “Đã dùng transaction thì không cần idempotency.” | Retry/ambiguous outcome gây side effect lặp ngoài transaction. | Stable IDs, unique constraints và retry semantics rõ. |
| “Schema cố định là không thể thay đổi.” | Tạo migration gấp hoặc duy trì nhiều mô hình không quản lý. | Expand/migrate/contract, versioned DTO và backfill kiểm soát. |

## 15. Quy trình review thiết kế và thay đổi schema/transaction

Khi review một feature sử dụng NoSQL, yêu cầu một trang thiết kế ngắn nhưng kiểm chứng được:

**Dữ liệu:** danh sách entity/aggregate, trường bắt buộc, kiểu, version, nguồn thẩm quyền, retention, owner/tenant scope. Chỉ ra ràng buộc nào ở database và ràng buộc nào ở Java.

**Truy cập:** query shape, partition/shard key hoặc index/label path; expected cardinality, tính nóng, khoảng thời gian và giới hạn truy vấn.

**Giao dịch:** phép ghi nào phải cùng commit, phạm vi database hỗ trợ, isolation/concurrency, timeout, retry, ambiguous outcome và cơ chế idempotency. Nếu nhiều kho, định nghĩa eventual consistency window, outbox/saga và reconciliation.

**Triển khai:** migration/backfill cho dữ liệu cũ, chiến lược rollback thay đổi schema, feature flags, kiểm tra compatibility giữa producer/consumer. Không rollout validator nghiêm ngặt trước khi biết dữ liệu cũ có hợp lệ hay không.

**Kiểm thử:** ca vi phạm schema, CAS/unique, cạnh tranh, rollback, failure injection, failover và kiểm tra không lọt dữ liệu tenant. Test với database thật khi cần chứng minh behavior của driver.

**Quan sát:** đo lỗi validation, duplicate key, transaction retries, conditional-write contention, lock/timeout, schema version mismatch, cache miss và độ trễ truy vấn. Không log payload hoặc thông tin nhạy cảm để chẩn đoán lỗi schema.

Một cuộc review tốt phải hỏi: **“Nếu bước thứ hai thất bại thì bước thứ nhất còn hay mất? Cơ chế nào chứng minh điều đó?”** và **“Dữ liệu sai schema bị chặn tại lớp nào, bằng ca kiểm thử nào?”**.

## 16. Bài tập tổng hợp

**Bối cảnh:** dự án Java xây chức năng đặt chỗ. MongoDB lưu `Reservation` và audit, Redis cache trạng thái ghế, Cassandra lưu event history, Neo4j lưu quan hệ nhóm cùng đặt. Nhóm phát triển đang định bỏ mọi validator, tạo cache object bằng Java native serialization và dùng một method `@Transactional` để coi bốn kho thành một giao dịch chung.

Hãy sửa thiết kế đó:

1. **Lập bảng schema:** mô tả các trường bắt buộc, kiểu dữ liệu, version và nơi kiểm tra cho mỗi kho; đề xuất ràng buộc MongoDB, cấu trúc Redis key, bảng Cassandra có partition/clustering key và constraint graph.
2. **Xác định aggregate:** phân biệt `Reservation`, audit, cache, event và relationship; chọn thao tác nào thực sự phải atomic.
3. **Chọn transaction MongoDB:** nếu `Reservation` và audit cùng phải commit, dùng một transaction hợp lệ hoặc mô hình document/embedded event thích hợp; nêu topology và chi phí.
4. **Đánh giá Redis:** cho một thao tác ghi số lượng chỗ bằng lệnh nguyên tử hoặc CAS đúng phạm vi; giải thích vì sao `MULTI/EXEC` không tự rollback và Redis cache có thể mất sau failover.
5. **Đánh giá Cassandra:** viết CQL schema và một `INSERT ... IF NOT EXISTS` cho reservation/event phù hợp; giải thích giới hạn của LWT/BATCH và consistency level.
6. **Đánh giá Neo4j:** tạo ràng buộc ID/quan hệ, viết transaction tạo node và relationship; xác định điều kiện query `MATCH` không tìm được node.
7. **Thiết kế outbox/replay:** chỉ rõ nguồn dữ liệu có thẩm quyền, event ID, checkpoint, idempotency và cách xử lý khi consumer Cassandra/Neo4j thất bại.
8. **Di trú schema:** lên kế hoạch cho reader version 1/2, bổ sung field mới, backfill và siết validation sau khi dữ liệu đã sẵn sàng.
9. **Kiểm thử âm tính:** tạo payload thiếu trường, lỗi kiểu, hai writer cạnh tranh, lỗi giữa transaction, timeout không rõ kết quả, cache format cũ và event duplicate; mô tả điều kiện PASS/FAIL.
10. **Báo cáo đánh đổi:** khi nào transaction mạnh thực sự cần thiết, khi nào eventual consistency được phép và chi phí latency/khả năng mở rộng của từng lựa chọn.

**Tiêu chí đạt:** người học phân biệt được schema linh hoạt với không có hợp đồng dữ liệu; chỉ đúng các bảo đảm của MongoDB, Redis, Cassandra và Neo4j theo phạm vi/version; sử dụng validator, constraint, conditional write hoặc transaction phù hợp; không suy diễn atomicity xuyên nhiều kho; có migration, kiểm thử cạnh tranh và cơ chế phục hồi nhất quán theo nghiệp vụ.
