# Tách lỗi nghiệp vụ do điều kiện không đạt khỏi lỗi kỹ thuật

Một dịch vụ Java nhận yêu cầu chuyển đơn hàng từ `CREATED` sang `PAID`. Nếu đơn đã bị hủy, điều kiện nghiệp vụ **không đạt**; nếu phiên bản đơn đã thay đổi, đây là **xung đột đồng thời**; nếu MongoDB mất kết nối, đây là **lỗi kỹ thuật**; còn nếu ghi thành công trên server nhưng phản hồi bị mất, kết quả thực hiện có thể **chưa xác định**. Bốn tình huống không được gộp thành một exception “Update failed”, bởi chúng dẫn đến cách retry, thông báo HTTP, kiểm toán và khôi phục khác nhau.

Bài học thuộc chương **Giao dịch và đồng thời** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Trong ứng dụng Java truy cập document, key–value, wide-column và graph qua MongoDB, Redis, Cassandra, Neo4j, bảo đảm đúng dữ liệu không chỉ dựa vào transaction. Ứng dụng cần hiểu kết quả trả về của **conditional write**, phân biệt lỗi nghiệp vụ với lỗi transport/driver và biết khi nào không thể kết luận đã commit hay chưa.

Sau bài học, người học có thể:

- Định nghĩa chính xác điều kiện tiên quyết của thao tác, xung đột phiên bản, bản ghi không tồn tại và trạng thái không hợp lệ.
- Biểu diễn kết quả nghiệp vụ thành kiểu dữ liệu tường minh thay vì biến mọi điều kiện không đạt thành lỗi hạ tầng.
- Diễn giải đúng kết quả MongoDB `matchedCount`/`modifiedCount`, Redis script, Cassandra LWT `[applied]` và Neo4j transaction.
- Thiết kế retry, idempotency và quy trình đối soát khi database báo timeout hoặc kết quả commit chưa rõ.
- Ánh xạ outcome sang API, log/metrics và test concurrency, failover có kiểm soát.

## 1. Phân biệt “không được phép thực hiện” và “không thể xác định kết quả”

Một nghiệp vụ có thể có những trạng thái kết thúc khác nhau:

| Tình huống | Bản chất | Có nên retry nguyên lệnh ngay? | Ví dụ |
| --- | --- | --- | --- |
| **Thành công** | Điều kiện đúng và thao tác đã được database xác nhận theo cấu hình | Không cần; yêu cầu lặp nên idempotent | Chuyển `CREATED → PAID`, version từ 8 lên 9 |
| **Điều kiện nghiệp vụ không đạt** | Trạng thái hiện tại không cho phép chuyển đổi | Không, trừ khi có hành động nghiệp vụ mới | Đơn đã `CANCELLED` |
| **Xung đột đồng thời** | Phiên bản hoặc điều kiện không còn khớp bản đọc trước | Đọc lại, tính lại quyết định; không retry mù | Client dùng `expectedVersion=8` nhưng thực tế là 9 |
| **Không tìm thấy/không có quyền** | Đối tượng không tồn tại hoặc không được truy cập | Không retry kỹ thuật; xử lý theo hợp đồng và chính sách bảo mật | Không có đơn trong tenant được cấp quyền |
| **Lỗi kỹ thuật chắc chắn chưa thực hiện** | Lệnh bị từ chối trước khi có hiệu lực, nếu driver/server cho bằng chứng đủ rõ | Chỉ retry nếu nguyên nhân có thể phục hồi và chính sách cho phép | Cấu hình client sai, credential bị từ chối |
| **Lỗi kỹ thuật kết quả chưa rõ** | Không biết server đã nhận/thực thi/commit chưa | Phải xác minh hoặc có khóa idempotency trước retry | Timeout sau khi gửi update |
| **Lỗi dữ liệu/tính toàn vẹn** | Dữ liệu đã lưu không đáp ứng schema/bất biến dự kiến | Không retry như lỗi mạng | Thiếu `version` hoặc enum lưu không hợp lệ |

**Điểm quan trọng:** lỗi kỹ thuật không phải lúc nào cũng “thử lại là được”; lỗi xung đột cũng không luôn là “server hỏng”. Một response HTTP 409/412 phải đại diện cho kết quả nghiệp vụ được chứng minh, không được phát ra chỉ vì một ngoại lệ bất kỳ xảy ra khi ghi.

### Ví dụ giao dịch thanh toán

Giả sử một đơn có:

```json
{
  "tenantId": "T-1",
  "orderId": "O-17",
  "status": "CREATED",
  "version": 8,
  "paymentOperationId": null
}
```

Yêu cầu `PayOrder(orderId=O-17, expectedVersion=8, operationId=pay-701)` phải đáp ứng:

1. Người gọi được quyền thao tác trên đơn thuộc tenant `T-1`.
2. Đơn tồn tại và đang ở trạng thái `CREATED`.
3. Phiên bản hiện hành bằng 8.
4. Cùng `operationId` không được tạo hai lần thanh toán ngoài hệ thống.
5. Nếu có cập nhật tồn kho/ledger ở thực thể khác, phải thiết kế transaction hoặc quy trình điều phối riêng.

**Cơ chế CAS (compare-and-set)** ở kho dữ liệu có thể bảo vệ mục 2–3 khi chúng thuộc phạm vi thao tác nguyên tử. CAS **không tự giải quyết** mục 4–5 nếu bước gọi payment gateway xảy ra ngoài database hoặc không cùng giao dịch.

## 2. Ba lớp trách nhiệm: domain, application và persistence adapter

Một kiến trúc có thể chia:

```text
HTTP/gRPC request
      |
      v
Application use case
  - xác thực quyền, xác định tenant và idempotency
  - điều phối transaction/operation
      |
      +----> Domain model
      |       - trạng thái hợp lệ, quy tắc chuyển đổi
      |
      +----> Repository port (contract)
              - conditional write với expectedVersion
                    |
                    v
              NoSQL adapter
              - MongoDB/Redis/Cassandra/Neo4j driver
              - dịch kết quả kỹ thuật sang outcome rõ nghĩa
                    |
                    v
               Database
```

- **Domain** trả lời “điều kiện nghiệp vụ có cho phép không?”: ví dụ không thể thanh toán một đơn đã hủy.
- **Application** xác định quyền, idempotency, thứ tự các bước, cách phản hồi và liệu có cần đọc lại sau xung đột.
- **Adapter** biết cú pháp condition/filter, cách phân biệt mã kết quả và exception của driver; không tự bịa quy tắc trạng thái.
- **Transport layer** trả response theo hợp đồng API; không để ngoại lệ kỹ thuật của MongoDB/Cassandra/Neo4j/Redis rò trực tiếp ra client.

Một điều kiện như “version vẫn bằng 8” nằm trong hợp đồng application/repository, còn **thực thi điều kiện đó nguyên tử** nằm trong adapter/engine. Hai phần phải khớp nhau để tránh khoảng trống `read → check → write`.

## 3. Kiểu kết quả tường minh trong Java

Đối với thao tác thay đổi trạng thái, có thể biểu diễn các kết quả bằng sealed interface (Java 17+):

```java
import java.util.Objects;

public sealed interface PayOutcome
        permits PayOutcome.Applied, PayOutcome.Rejected,
                PayOutcome.Unavailable, PayOutcome.Unknown {

    record Applied(long newVersion) implements PayOutcome {
        public Applied {
            if (newVersion < 0) throw new IllegalArgumentException("version");
        }
    }

    record Rejected(Reason reason) implements PayOutcome {
        public Rejected { Objects.requireNonNull(reason); }
    }

    record Unavailable(String safeErrorCode) implements PayOutcome {
        public Unavailable {
            if (safeErrorCode == null || safeErrorCode.isBlank()) {
                throw new IllegalArgumentException("error code");
            }
        }
    }

    // Server có thể đã commit; cần tra cứu theo operationId.
    record Unknown(String operationId) implements PayOutcome {
        public Unknown { Objects.requireNonNull(operationId); }
    }

    enum Reason {
        NOT_FOUND,
        INVALID_STATE,
        VERSION_CONFLICT,
        NOT_ALLOWED
    }
}
```

Đây là một kiểu outcome ứng dụng minh họa; không nhất thiết mọi dự án phải trả `Unavailable` thay cho throw exception. Quan trọng là **đường xử lý không mất thông tin**: `Rejected` được dùng khi điều kiện không đạt đã được xác minh; `Unknown` chỉ dành cho tình huống chưa biết lệnh đã commit hay chưa; `Unavailable` dành cho lỗi kỹ thuật đã được phân loại an toàn theo hợp đồng.

Ví dụ repository port:

```java
public interface OrderStateRepository {
    // Thay đổi nguyên tử theo các điều kiện mà adapter có thể bảo đảm.
    ConditionalWriteResult markPaid(
        String tenantId,
        String orderId,
        long expectedVersion,
        String operationId
    );
}

public sealed interface ConditionalWriteResult
        permits ConditionalWriteResult.Applied,
                ConditionalWriteResult.ConditionNotMet {
    record Applied(long version) implements ConditionalWriteResult {}
    record ConditionNotMet() implements ConditionalWriteResult {}
}
```

Repository trả `ConditionNotMet` khi **lệnh có điều kiện được database xử lý và xác nhận điều kiện không thỏa**. Nó **không** nhất thiết biết lý do là không tồn tại, trạng thái sai hay version sai. Việc phân loại sâu hơn cần truy vấn bổ sung, các điều kiện được thiết kế tách biệt hoặc một giao thức kết quả giàu thông tin hơn.

Lỗi kết nối, không xác định outcome hoặc dữ liệu không hợp lệ có thể được biểu diễn bằng các exception hạ tầng được chuẩn hóa (ví dụ `TransientStoreFailure`, `UnknownWriteOutcome`, `StoredDataViolation`) hoặc outcome riêng. **Không nên trả `ConditionNotMet` từ `catch (Exception)`.** Điều đó biến sự cố database thành “người dùng đã làm sai”.

### Tại sao boolean là chưa đủ?

Một method `boolean pay()` không cho biết `false` là phiên bản sai, không tìm thấy hay database không phản hồi. Ngay cả `Optional<Order>` cũng chưa mô tả outcome của việc ghi. Dùng kiểu rõ nghĩa ở ranh giới quan trọng giúp tầng ứng dụng không vô tình retry một xung đột như timeout hoặc trả lỗi 500 cho thao tác từ chối hợp lệ.

Không cần ép tất cả CRUD đơn giản thành state machine phức tạp. Ưu tiên typing tường minh cho các thao tác có bất biến, concurrency và tác dụng phụ quan trọng.

## 4. MongoDB: điều kiện không đạt không phải MongoException

MongoDB cho phép đưa trạng thái và phiên bản vào filter của `updateOne`. Một thao tác trên **một document** là nguyên tử theo semantics của engine.

```java
import com.mongodb.ReadConcern;
import com.mongodb.ReadPreference;
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class MongoOrderStateAdapter {
    private final MongoCollection<Document> orders;

    public MongoOrderStateAdapter(MongoCollection<Document> source) {
        this.orders = source
            .withReadConcern(ReadConcern.MAJORITY)
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadPreference(ReadPreference.primary());
    }

    public ConditionalWriteResult markPaid(
            String tenantId, String orderId, long expectedVersion) {
        UpdateResult result = orders.updateOne(
            and(
                eq("_id", orderId),
                eq("tenantId", tenantId),
                eq("status", "CREATED"),
                eq("version", expectedVersion)
            ),
            combine(
                set("status", "PAID"),
                inc("version", 1)
            )
        );

        if (result.getMatchedCount() == 0) {
            return new ConditionalWriteResult.ConditionNotMet();
        }
        return new ConditionalWriteResult.Applied(expectedVersion + 1);
    }
}
```

Đoạn code tập trung vào phân loại kết quả và giả định `_id=orderId`, kiểu `version` là số nhất quán. Vì cập nhật luôn tăng version khi match, `matchedCount=1` tương ứng với một thay đổi có ý nghĩa theo thiết kế này; với lệnh `$set` cùng giá trị cũ, `matchedCount=1` nhưng `modifiedCount=0` là tình huống hợp lệ khác. Nếu ứng dụng cần bảo vệ tính đúng đắn chặt chẽ, cần kiểm tra acknowledged result, các điều kiện cập nhật và nguy cơ overflow của version; đừng dựa vào `modifiedCount=0` để kết luận chắc chắn xung đột.

**Phân biệt hai nhánh**:

- Driver trả về `UpdateResult` hợp lệ với `matchedCount=0`: query được xử lý, **không document nào thỏa tất cả điều kiện**. Đây là outcome của conditional write, không phải lỗi network.
- Driver **throw** ngoại lệ hoặc request timeout: phải phân tích loại lỗi, giai đoạn gửi, retryability và khả năng ghi đã thành công. Không được tự gán `matchedCount=0`.

Cần lưu ý rằng `w:"majority"` không tự bảo đảm giao dịch với Redis hay payment gateway, còn read concern `majority` không có nghĩa mọi truy vấn trên mọi secondary lập tức thấy giá trị mới.

### “Không match” có nghĩa là gì?

Một filter gồm `_id`, `tenantId`, `status`, `version`. Khi `matchedCount=0`, có thể do:

1. Không có đơn.
2. Đơn thuộc tenant khác.
3. Trạng thái đã `CANCELLED` hoặc `PAID`.
4. Phiên bản đã tăng bởi request khác.

Nếu client cần thông báo cụ thể, application có thể đọc lại **trong đúng phạm vi được phép** rồi quyết định `NOT_FOUND`, `INVALID_STATE` hoặc `VERSION_CONFLICT`. Tuy nhiên, trạng thái có thể tiếp tục đổi giữa lệnh ghi thất bại và lệnh đọc phân loại. Vì vậy, kết quả đọc lại là **ảnh chụp mới cho mục đích thông báo**, không nhất thiết là chứng cứ tuyệt đối về lý do tại đúng thời điểm filter không match.

Nếu cần quyết định tất cả trong một snapshot/giao dịch có bảo đảm mạnh, phải thiết kế transaction hoặc lệnh điều kiện phù hợp với engine và đánh giá hiệu năng. Với thông tin nhạy cảm theo tenant, có thể cố tình trả cùng mã not found cho trường hợp thiếu quyền để tránh tiết lộ sự tồn tại của đối tượng.

### Duplicate key có luôn là lỗi kỹ thuật?

Một `MongoWriteException` do duplicate key có thể là **xung đột nghiệp vụ** (ví dụ tạo đơn với idempotency key đã tồn tại), nhưng cũng có thể là **lỗi thiết kế hoặc integrity** nếu không có ý định trùng. Adapter phải biết **chỉ mục nào** bị vi phạm và ý nghĩa của nó. Không nên bắt mọi duplicate key rồi tự trả `409`; nếu trùng `operationId`, có thể cần tra cứu kết quả đã lưu và trả lại outcome thành công trước đó.

## 5. Redis: script trả mã nghiệp vụ, client exception là kênh khác

Redis xử lý từng lệnh nguyên tử trên một node, và Lua script có thể gộp kiểm tra điều kiện với cập nhật trên phạm vi key hợp lệ. Ví dụ lưu trạng thái đơn trong Redis hash có field `status` và `version`.

Một Lua script minh họa:

```lua
-- KEYS[1]: key của hash
-- ARGV[1]: expected version, ARGV[2]: expected state
-- ARGV[3]: next state
if redis.call("EXISTS", KEYS[1]) == 0 then
  return 0   -- không có hash
end

local currentVersion = redis.call("HGET", KEYS[1], "version")
local currentState = redis.call("HGET", KEYS[1], "status")
if not currentVersion or not currentState then
  return -3  -- schema thiếu dữ liệu bắt buộc: lỗi integrity
end
if currentVersion ~= ARGV[1] then
  return -1  -- version conflict
end
if currentState ~= ARGV[2] then
  return -2  -- invalid state
end

local versionAsNumber = tonumber(currentVersion)
if not versionAsNumber then
  return -3
end
redis.call("HSET", KEYS[1],
           "status", ARGV[3],
           "version", tostring(versionAsNumber + 1))
return 1
```

Với hợp đồng hash/version được kiểm soát, script thực hiện kiểm tra và cập nhật như một thao tác nguyên tử trên node xử lý key đó. Mã trả:

| Mã | Diễn giải trong adapter | Loại |
| ---: | --- | --- |
| `1` | Đã cập nhật | Thành công |
| `0` | Hash không tồn tại | Không tìm thấy, nếu sự tồn tại theo key là nguồn chuẩn |
| `-1` | Version không khớp | Xung đột |
| `-2` | Trạng thái không phù hợp | Điều kiện nghiệp vụ |
| `-3` | Thiếu/sai dữ liệu hash | Lỗi dữ liệu, không tự retry như mạng |

Ví dụ gọi từ Java bằng Lettuce, với `script` chứa nguyên văn mã Lua trên:

```java
import io.lettuce.core.ScriptOutputType;
import io.lettuce.core.api.sync.RedisCommands;

public final class RedisConditionalWriter {
    public static long apply(
            RedisCommands<String, String> commands,
            String script,
            String key, long expectedVersion,
            String expectedState, String nextState) {
        Long code = commands.eval(
            script,
            ScriptOutputType.INTEGER,
            new String[] { key },
            Long.toString(expectedVersion), expectedState, nextState
        );
        if (code == null) {
            throw new IllegalStateException("Missing Redis script result");
        }
        return code;
    }
}
```

**Caveat:** đây là ví dụ cho version số nhỏ, không vượt giới hạn biểu diễn chính xác của Lua number. Với version rất lớn, cần tránh tính `tonumber(version) + 1` rồi lưu dưới dạng floating-point bị làm tròn, hoặc thiết kế biểu diễn phù hợp. Trong Redis Cluster, script nhiều key phải tuân thủ hash slot; ở đây chỉ có một key.

Client **bị timeout** khi gọi script không có nghĩa Redis đã trả `0`, `-1` hay `-2`. Server có thể đã chạy script rồi mất phản hồi. Khi retry sau timeout, nếu version đã tăng thì lần thử mới có thể trả `-1`; không được suy ra rằng lần đầu không thành công. Cần operation ID/idempotency marker hoặc đọc lại trạng thái và đánh giá tác dụng phụ.

Redis còn có replication/failover và durability semantics riêng. Việc script chạy atomically trên primary không tự biến dữ liệu thành giao dịch bền trên mọi replica hoặc các kho dữ liệu khác.

## 6. Cassandra: LWT [applied] là kết quả điều kiện, không phải exception

Cassandra hỗ trợ conditional mutation bằng **lightweight transaction (LWT)** với `IF`. Nó khác với lệnh update thông thường và có chi phí đồng thuận.

Ví dụ schema truy vấn theo khóa:

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id text,
    status text,
    version bigint,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Conditional update:

```sql
UPDATE orders_by_id
SET status = ?, version = ?
WHERE tenant_id = ? AND order_id = ?
IF status = ? AND version = ?;
```

Java Driver 4.x:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraOrderStateAdapter {
    private final CqlSession session;
    private final PreparedStatement pay;

    public CassandraOrderStateAdapter(CqlSession session) {
        this.session = session;
        this.pay = session.prepare(
            "UPDATE orders_by_id SET status=?, version=? " +
            "WHERE tenant_id=? AND order_id=? " +
            "IF status=? AND version=?"
        );
    }

    public ConditionalWriteResult markPaid(
            String tenantId, String orderId, long expectedVersion) {
        var stmt = pay.bind(
            "PAID", Math.addExact(expectedVersion, 1),
            tenantId, orderId, "CREATED", expectedVersion
        ).setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
         .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);

        Row row = session.execute(stmt).one();
        if (row == null) {
            throw new IllegalStateException("No LWT result");
        }
        if (!row.getBoolean("[applied]")) {
            return new ConditionalWriteResult.ConditionNotMet();
        }
        return new ConditionalWriteResult.Applied(expectedVersion + 1);
    }
}
```

Bảo đảm cần được hiểu trong **topology, local datacenter và phiên bản Cassandra** thực tế; `LOCAL_QUORUM` và `LOCAL_SERIAL` là hai cấu hình khác nhau. Không dùng LWT cho tất cả các write mặc định nếu không có điều kiện nghiệp vụ cần thiết, vì độ trễ/throughput khác đường ghi thường.

Khi `[applied]=false`, server đã phản hồi điều kiện không thỏa. Đây là kết quả hợp lệ của thao tác có điều kiện, **không** phải `DriverTimeoutException`. Ngược lại, timeout của request LWT có thể xảy ra khi kết quả đã hoặc sắp được commit; cần xác minh thay vì tự xem như `applied=false`.

### LWT false không tự nói chính xác lý do

Tương tự MongoDB, nếu điều kiện gồm `status` và `version`, `[applied]=false` có thể là row không tồn tại, trạng thái sai hoặc version sai. Một số response LWT có thể trả giá trị hiện tại của các cột liên quan, nhưng phạm vi và cách ánh xạ phụ thuộc statement/driver. Không nên để controller trực tiếp phân tích `Row` và trả lỗi nghiệp vụ. Adapter phải làm rõ semantics, nhất là khi tình trạng đọc lại có thể đổi trong lúc cạnh tranh.

Cassandra counter column không có ngữ nghĩa giống CAS phiên bản thông thường; retry tăng counter sau timeout có thể dẫn đến tăng trùng. Không sử dụng counter làm cơ chế bảo vệ bất biến thanh toán chỉ vì nó có từ “counter” hoặc hỗ trợ update.

## 7. Neo4j: giao dịch có thể commit nhưng điều kiện MATCH không tìm thấy gì

Neo4j hỗ trợ transaction cho node/relationship trong một database. Một truy vấn `MATCH/WHERE` có thể chọn những node đáp ứng trạng thái và version rồi `SET` các thuộc tính; **không có dòng trả về không có nghĩa driver thất bại**.

Ví dụ Cypher:

```cypher
MATCH (o:Order {tenantId: $tenantId, id: $orderId})
WHERE o.status = 'CREATED'
  AND o.version = $expectedVersion
SET o.status = 'PAID',
    o.version = o.version + 1
RETURN o.id AS orderId, o.version AS newVersion
```

Nếu không match, truy vấn trả không có record; adapter có thể biểu diễn `ConditionNotMet`. Nếu server từ chối transaction, mạng mất hoặc commit timeout, đó là kênh kết quả lỗi riêng.

Ví dụ Java Driver:

```java
import java.util.Optional;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jOrderStateAdapter {
    private final Driver driver;
    private final String database;

    public Neo4jOrderStateAdapter(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public Optional<Long> markPaid(
            String tenantId, String orderId, long expectedVersion) {
        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeWrite(tx -> {
                var cursor = tx.run(
                    "MATCH (o:Order {tenantId:$tenantId, id:$orderId}) " +
                    "WHERE o.status='CREATED' AND o.version=$expectedVersion " +
                    "SET o.status='PAID', o.version=o.version+1 " +
                    "RETURN o.version AS newVersion",
                    parameters(
                        "tenantId", tenantId,
                        "orderId", orderId,
                        "expectedVersion", expectedVersion
                    )
                );
                if (!cursor.hasNext()) return Optional.<Long>empty();
                return Optional.of(cursor.next().get("newVersion").asLong());
            });
        }
    }
}
```

Trong ví dụ, `Optional.empty()` được trả **chỉ khi transaction hoàn tất bình thường và query không có dòng match**. Ngoại lệ của `executeWrite` không được đổi thành `Optional.empty()`. Callback transaction có thể được driver retry khi gặp một số lỗi transient; không gọi payment gateway hoặc gửi email trực tiếp từ callback rồi giả định chỉ chạy một lần.

**Cảnh báo concurrency:** một query dùng `MATCH ... WHERE version=... SET ...` không nên được tuyên bố là CAS mạnh trong mọi lịch sử đồng thời nếu chưa kiểm tra cơ chế lock và thời điểm đánh giá điều kiện của phiên bản Neo4j đang dùng. Với bất biến quan trọng, cần một **quy trình điều kiện được kiểm tra dưới khóa ghi/transaction phù hợp**, thiết kế cách nâng version và thử nghiệm hai writer cùng version trên cluster mục tiêu. Đoạn query minh họa sự khác nhau giữa “không match” và “exception”, không phải bằng chứng hình thức của linearizability.

Nếu cần phân biệt “không có node” với “node có nhưng trạng thái sai”, có thể truy vấn lại hoặc mở rộng quy trình transaction có khóa/giám sát phù hợp. Khi đọc lại sau đó, dữ liệu có thể tiếp tục đổi. Trong graph nhiều bước, điều kiện có thể còn liên quan tồn tại relationship, node đã xóa mềm hay uniqueness constraint; mỗi trường hợp cần mã nghiệp vụ riêng khi thực sự cần.

## 8. Phân loại exception kỹ thuật mà không che khuất kết quả ghi

Nhiều driver dùng exception cho các tình huống không có kết quả query hợp lệ. Nhưng không nên phân loại bằng `catch (RuntimeException e) { return CONFLICT; }`. Một bộ phân loại lỗi kỹ thuật phải dựa trên thông tin đáng tin:

| Nhóm | Ví dụ | Hành vi đề xuất |
| --- | --- | --- |
| **Lỗi cấu hình/xác thực** | Sai endpoint, TLS certificate, credential, quyền database | Không retry vô hạn; báo cảnh báo vận hành và lỗi phù hợp |
| **Lỗi dữ liệu/schema** | Kiểu field không đúng, constraint không lường trước, codec thất bại | Điều tra/migration hoặc xử lý integrity, không tự coi là conflict của người dùng |
| **Lỗi tạm thời trước khi gửi** | Pool bị cạn/không lấy được connection, nếu chắc chắn lệnh chưa được gửi | Retry có giới hạn, backoff/jitter, cân nhắc deadline |
| **Lỗi khi yêu cầu đang bay** | Network reset, response timeout, leader change | Outcome **UNKNOWN** trừ khi giao thức/driver cung cấp bằng chứng mạnh hơn |
| **Lỗi máy chủ có thể retry** | Busy/overload, một số lỗi transient | Chỉ retry khi operation idempotent hoặc kết quả chưa rõ đã được kiểm soát |
| **Conflict ở tầng storage** | Duplicate key, unique constraint, optimistic locking | Phân loại thành nghiệp vụ **chỉ khi** vi phạm tương ứng với invariant đã định nghĩa |

Ví dụ nếu key unique `(tenantId, externalOrderId)` bị trùng, đây có thể là request tạo đơn lặp. Nếu key unique `(tenantId, email)` bị trùng, đây có thể là người dùng chọn email đã được dùng. Nhưng một exception duplicate key trên chỉ mục nội bộ không đúng kỳ vọng có thể là lỗi triển khai/schema. Adapter phải biết nguồn constraint và hợp đồng idempotency trước khi chuyển thành `Rejected`.

### Giới hạn của retry tự động

Driver có thể tự retry một số thao tác (tùy engine, phiên bản, cấu hình và nhóm lỗi). Thêm retry ở repository rồi ở HTTP gateway có thể khiến một yêu cầu được thử nhiều lần hơn dự kiến. Đối với update có điều kiện, lần gọi đầu đã commit rồi nhưng response mất; retry cùng `expectedVersion` có thể trả “condition not met”. Nếu lập tức trả 409, client nhận thông báo sai dù **chính yêu cầu của họ đã thành công**.

Một quy tắc an toàn hơn:

1. Mỗi lệnh nghiệp vụ có `operationId` ổn định qua các lần thử.
2. Trước hoặc trong transaction nguồn, ghi dấu thao tác/đảm bảo idempotency theo cơ chế được thiết kế.
3. Nếu outcome mơ hồ, tra cứu kết quả bằng `operationId` hoặc trạng thái nguồn và các side effect liên quan.
4. Chỉ retry khi rõ điều gì được phép lặp và kết quả lặp được xử lý thế nào.
5. Có giới hạn retry, deadline và cách báo trạng thái đang xử lý/không rõ.

## 9. Luồng application và mapping HTTP

Một service Java có thể quyết định theo cấu trúc:

```text
Client -> PayOrder(operationId, expectedVersion)
  |
  v
Authorize tenant/order + validate request
  |
  +-- không có quyền -> NOT_ALLOWED / 404 theo chính sách che giấu
  |
  v
Repository conditional write
  |
  +-- APPLIED ----------------------> 200/204, hoặc 202 nếu còn bước async
  |
  +-- CONDITION_NOT_MET -----------> read/inspect (nếu được phép)
  |                                   |
  |                                   +-- absent -> 404
  |                                   +-- wrong state -> 409
  |                                   +-- wrong version -> 412 (If-Match) / 409
  |
  +-- TECHNICAL FAILURE -----------> classify transient / invalid config
  |                                   -> 503/500 theo hợp đồng
  |
  +-- UNKNOWN COMMIT --------------> reconcile by operationId
                                      -> status endpoint / 202 nếu đã
                                         ghi bền yêu cầu xử lý
```

Ví dụ ánh xạ outcome:

| Outcome xác minh được | HTTP minh họa | Điều kiện |
| --- | --- | --- |
| Thay đổi đã hoàn tất | `200 OK` / `204 No Content` | Chỉ khi tác dụng phụ bắt buộc đã ở mức cam kết |
| Request đã nhận bền và còn xử lý | `202 Accepted` | Có ID/status endpoint theo dõi; không tự tuyên bố thành công |
| Object không có trong phạm vi cho phép | `404 Not Found` | Có thể dùng để không tiết lộ object tenant khác |
| Không có quyền thực hiện | `403 Forbidden` hoặc `404` | Theo chính sách tiết lộ tồn tại và ủy quyền |
| Trạng thái không hợp lệ | `409 Conflict` | Ví dụ đơn đã hủy |
| Điều kiện `If-Match` sai | `412 Precondition Failed` | Hợp đồng HTTP conditional request |
| Điều kiện bắt buộc chưa có | `428 Precondition Required` | Nếu API bắt client gửi precondition |
| DB tạm thời không phục vụ | `503 Service Unavailable` | Không chứa thông tin nhạy cảm; có thể gợi ý retry phù hợp |
| Lỗi triển khai hoặc dữ liệu không dự kiến | `500 Internal Server Error` | Log/alert, không che thành 409 |
| Kết quả commit chưa xác minh | Phản hồi trạng thái có `operationId` theo hợp đồng | Không tự gán 409/503 hay 202 nếu chưa có bảo đảm xử lý bền |

**Một lưu ý:** `202 Accepted` chỉ phù hợp khi server thực sự **đã chấp nhận một công việc có thể theo dõi/được duy trì**. Timeout mơ hồ từ database **không tự tạo** một công việc đã được ghi bền. Nếu không có cơ chế tra cứu trạng thái, API phải mô tả kết quả chưa chắc chắn và hướng client kiểm tra lại, không hứa công việc sẽ tiếp tục.

### Có nên trả cùng kết quả cho lệnh lặp?

Có thể. Với cùng `operationId`, nếu truy vấn idempotency record xác nhận trước đó đã thanh toán thành công, trả lại kết quả thành công đã lưu; không gọi lại payment provider. Với một yêu cầu mới muốn thanh toán đơn đã `PAID`, chính sách có thể trả conflict hoặc coi đó là no-op, nhưng phải phân biệt **cùng thao tác gửi lại** với **thao tác mới**.

## 10. Vượt qua một database: điều kiện nghiệp vụ vẫn cần được giữ

Giả sử MongoDB chứa đơn, Redis cache trạng thái, Cassandra lưu dòng sự kiện và Neo4j lưu quan hệ khách hàng–đơn hàng. Luồng chuyển trạng thái gồm:

```text
Order command
   |
   v
MongoDB: conditional update Order (nguồn chuẩn)
       + outbox event nếu cùng transaction được hỗ trợ
   |
   v
Event: OrderPaid(orderId, version, operationId)
   |---------------|------------------|
   v               v                  v
Redis cache     Cassandra log      Neo4j projection
   |               |                  |
   +---------------+------------------+
                   |
                   v
        Reconcile / replay / monitor
```

MongoDB xác nhận `APPLIED` **không** có nghĩa Redis/Cassandra/Neo4j đều đã cập nhật. Các kho đó có thể bị timeout, consumer xử lý trùng hoặc cập nhật sai thứ tự. Không được chuyển một lỗi đồng bộ cache thành việc “hoàn tác” nghiệp vụ đã thành công ở nguồn mà thiếu cơ chế bù rõ ràng.

Một hướng thiết kế:

- **Nguồn chuẩn:** giữ invariant và `operationId` trong ranh giới giao dịch có đủ bảo đảm.
- **Outbox/CDC:** phát thay đổi một cách có thể replay sau khi nguồn commit; không phát side effect bên ngoài trước khi nguồn xác nhận.
- **Consumer idempotent:** lưu dấu `eventId`/`version`; bỏ qua event đã xử lý hoặc cũ hơn.
- **Read model:** biết độ trễ cập nhật và dữ liệu nào có thể stale; các API nghiệp vụ nghiêm ngặt đọc nguồn.
- **Compensation:** khi quy trình nhiều bước thật sự cần bù, định nghĩa trạng thái chuyển tiếp, lỗi có thể bù và điều kiện không thể rollback (ví dụ thanh toán đã chuyển tiền).

**Sự khác nhau:** điều kiện không đạt ở MongoDB có thể yêu cầu ứng dụng báo conflict; lỗi Redis invalidate cache sau khi MongoDB đã commit thường là **lỗi đồng bộ dẫn xuất**, phải retry/reconcile độc lập. Không thể dùng chung một flag `success=false` để biểu diễn hai tình huống này.

## 11. Kiểm thử: bác bỏ nhầm lẫn giữa false và exception

### Ma trận test

| Kịch bản | Kỳ vọng domain/application | Điều không được xảy ra |
| --- | --- | --- |
| State `CREATED`, version đúng | `APPLIED`, version tăng 1 | Update lặp mà không kiểm tra idempotency |
| State `CANCELLED` | `INVALID_STATE` hoặc kết quả conditional failure đã phân loại | Driver exception giả tạo |
| Version bị thay đổi do writer khác | `VERSION_CONFLICT`, hướng đọc lại | Retry mù cùng dữ liệu cũ |
| Bản ghi không tồn tại | `NOT_FOUND` hoặc trạng thái không tiết lộ theo policy | Lộ ID/tenant qua lỗi |
| Hai writer cùng expectedVersion | Tối đa một thao tác được coi thành công theo hợp đồng CAS | Cả hai cùng thanh toán |
| Timeout trước khi có kết quả rõ | `UNKNOWN` nếu không đủ bằng chứng | Trả `CONFLICT`/`SUCCESS` theo suy đoán |
| Ghi thành công nhưng response mất | Reconcile theo `operationId` tìm đúng outcome | Retry gọi cổng thanh toán hai lần |
| Redis hash thiếu field version | Lỗi integrity có thể quan sát | Coi như business condition không thỏa |
| Cassandra `[applied]=false` | Conditional rejection | Log mức độ outage hoặc tự retry vô hạn |
| Neo4j query không match | Kết quả trống hợp lệ sau khi transaction thành công | Đổi thành database unavailable |
| Driver auth/codec/schema error | Lỗi hạ tầng/triển khai đúng loại | Trả 409 và đổ lỗi người dùng |
| Consumer cache thất bại sau source commit | Source vẫn giữ outcome; consumer retry/reconcile | Báo source write đã rollback |

### Phép thử cạnh tranh

1. Chuẩn bị đơn với `status=CREATED`, `version=8`, không có thao tác thanh toán đã xử lý.
2. Tạo hai Java client/connection độc lập, dùng barrier để cùng gửi conditional update theo version 8.
3. Xác nhận **không quá một** client được engine xác nhận áp dụng điều kiện; đọc lại trạng thái nguồn và version.
4. Lặp lại với fault injection: chặn response sau khi server nhận lệnh, khiến một client timeout.
5. Kiểm tra chương trình **không** tự đổi timeout thành `ConditionNotMet`, và có cách xác minh theo operation ID hoặc trạng thái nguồn.
6. Nếu hệ thống có payment gateway, sử dụng stub có bộ đếm call và idempotency key để chứng minh không có hai khoản thu cho một thao tác.

Mock repository có thể kiểm tra logic mapping, nhưng **không chứng minh nguyên tử hay concurrency semantics của engine thật**. Các phép thử MongoDB/Cassandra/Redis/Neo4j cần dùng database thật hoặc Testcontainers/cluster thử tương ứng; test failover cần topology hỗ trợ failure mode, không thể chứng minh bằng standalone mock.

### Tiêm lỗi phải có oracle

Với mỗi thao tác, lưu `operationId`, `expectedVersion`, trạng thái trước/sau, thời điểm gọi và phản hồi, đường đọc và kiểu exception (đã che secret). Các nhãn kết quả kiểm thử:

- **PASS:** kết quả phù hợp invariant và đã quan sát đủ bằng chứng.
- **FAIL:** có lịch sử vi phạm được chứng minh, như hai request cùng thu tiền.
- **INCONCLUSIVE:** thiếu thông tin kết luận (ví dụ timeout, không có operation ID và mất log).

Không viết test kiểu “thấy timeout thì assert không có thay đổi” vì đây chính là giả định cần kiểm chứng.

### Logging và metrics

Ghi nhãn phân biệt:

- `business_precondition_failed{reason=state|version|missing}`;
- `store_failure{kind=timeout|auth|unavailable|integrity}`;
- `unknown_commit_outcome`;
- `duplicate_operation_reconciled`;
- `conditional_write_latency` và `conditional_write_conflicts`.

Tránh đưa `tenantId`, `orderId` hoặc `operationId` trực tiếp làm metric labels cardinality cao; chúng nên ở log/trace có quyền truy cập phù hợp. Không log password, connection string có token hay toàn bộ payload nhạy cảm.

## 12. Bài tập tình huống: giữ chỗ hàng hóa trong bốn mô hình NoSQL

Một dịch vụ Java bán vé cần giữ chỗ `seatId=S-42` cho đúng một khách. API:

```text
POST /reservations
{
  "seatId": "S-42",
  "userId": "U-9",
  "expectedVersion": 14,
  "operationId": "reserve-7001"
}
```

Dữ liệu nguồn cho biết ghế đang `AVAILABLE`, version 14. Hai người có thể cùng cố giữ chỗ. Hệ thống có thể dùng MongoDB document, Redis hash, Cassandra row với LWT hoặc Neo4j node/relationship theo nhu cầu truy vấn; không cần mặc định triển khai cả bốn kho.

**Yêu cầu:**

1. Định nghĩa ít nhất bốn outcome: `RESERVED`, `SEAT_ALREADY_TAKEN`, `VERSION_CONFLICT`, `UNKNOWN_COMMIT`; giải thích khi nào không thể phân biệt chúng chỉ từ một lệnh.
2. Viết điều kiện ghi cho MongoDB `updateOne` theo `seatId + status + version`; chỉ ra ý nghĩa của `matchedCount=0` và exception của driver.
3. Viết ý tưởng Lua script Redis trả mã riêng cho key không tồn tại, version sai, ghế đã có người giữ; giải thích giới hạn khi primary failover.
4. Viết Cassandra conditional update `IF status='AVAILABLE' AND version=14` và phân biệt `[applied]=false` với timeout LWT.
5. Với Neo4j, đề xuất giao dịch có cơ chế khóa và kiểm tra tình trạng ghế trước khi tạo quan hệ đặt chỗ; không kết luận rằng một `MATCH/WHERE/SET` bất kỳ đủ chống đặt trùng nếu chưa test concurrency.
6. Thiết kế cơ chế `operationId` để request lặp không tạo đặt chỗ mới; nêu cách trả lại kết quả đã lưu.
7. Đề xuất bảng test: hai request đồng thời, retry sau mất response, sai tenant, dữ liệu lưu sai schema, và lỗi đồng bộ cache sau khi nguồn đã thành công.

**Gợi ý lời giải:**

- Với MongoDB, một cập nhật nguyên tử có filter khóa ghế, trạng thái `AVAILABLE` và version 14 có thể chỉ cho một writer thành công trên cùng document; cần xác định phạm vi tenant và cập nhật version.
- Với Redis, Lua gộp kiểm tra và ghi trên key ghế. Mã âm/dương là kết quả có điều kiện **khi script trả về bình thường**; timeout không tạo ra mã kết quả.
- Với Cassandra, dùng LWT để bảo vệ điều kiện trên row đúng partition key, đọc `[applied]` và thiết kế retry an toàn theo operation ID.
- Với Neo4j, dùng uniqueness constraint thích hợp, transaction/lock và kiểm thử hai writer thực sự; quan hệ đặt chỗ có vòng đời và yêu cầu riêng.
- Nếu xử lý thanh toán sau giữ chỗ, đó là quy trình nhiều bước: phải có trạng thái `RESERVED/PAYMENT_PENDING/CONFIRMED/EXPIRED`, idempotency cho thanh toán, thời hạn và cơ chế bù khi thất bại. Không được coi một giao dịch Redis hay MongoDB là transaction xuyên cổng thanh toán.

**Điểm cần nhớ:** khi điều kiện nghiệp vụ không đạt, database có thể trả **một kết quả hợp lệ nhưng không áp dụng thay đổi**; khi lỗi kỹ thuật xảy ra, client có thể **không biết thay đổi đã được áp dụng hay chưa**. Tách rõ hai tình huống đó là nền tảng của giao dịch an toàn, xử lý cạnh tranh, retry có kiểm soát và API đáng tin cậy trên mọi hệ NoSQL.

