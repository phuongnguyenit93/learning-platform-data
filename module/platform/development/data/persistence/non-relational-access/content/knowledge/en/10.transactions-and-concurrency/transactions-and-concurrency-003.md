# Ghi có điều kiện, so sánh rồi đổi và trường phiên bản

## 1. Bài toán: hai người cùng sửa một dữ liệu

Trong các hệ NoSQL, một ứng dụng Java thường có nhiều HTTP request, consumer sự kiện hoặc tác vụ nền cùng đọc và sửa một thực thể. Nếu mỗi tác vụ **đọc → tính toán → ghi đè** mà không kiểm tra trạng thái đã đọc còn đúng hay không, cập nhật của một bên có thể bị mất.

Giả sử sản phẩm `P-101` có tên “Áo xanh” và trường `version = 7`.

```text
T0  A đọc: name="Áo xanh", version=7
T1  B đọc: name="Áo xanh", version=7
T2  A ghi: name="Áo navy"
T3  B ghi: name="Áo đen"
T4  Kho còn: name="Áo đen" — thay đổi của A bị ghi đè
```

Nếu A và B đều thực hiện một thao tác **ghi không điều kiện**, kết quả cuối phụ thuộc thứ tự các lần ghi. Đây là một dạng **lost update**.

Bài học thuộc chương **Giao dịch và đồng thời** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Chủ đề trực tiếp là **ghi có điều kiện, so sánh rồi đổi (*compare-and-set*, CAS) và trường phiên bản** khi truy cập document, key–value, wide-column và graph bằng Java với MongoDB, Redis, Cassandra, Neo4j.

Sau bài học, bạn có thể:

1. Mô tả các bước **optimistic concurrency control (OCC)** và sự khác biệt giữa CAS với ghi đè thông thường.
2. Thiết kế trường `version` và xử lý `expectedVersion` mà không để thao tác đồng thời ghi lùi.
3. Hiểu giới hạn nguyên tử và API của MongoDB conditional update, Redis Lua/`WATCH`, Cassandra LWT và Neo4j transaction.
4. Phân biệt **không tìm thấy**, **xung đột**, **ghi thành công** và **kết quả chưa xác định** sau timeout.
5. Xây dựng hợp đồng Java, chính sách retry/idempotency và kiểm thử race condition.

## 2. CAS giải quyết điều gì?

**Compare-and-set** thực hiện một thay đổi **chỉ nếu giá trị hiện tại thỏa điều kiện đã biết** tại thời điểm hệ lưu trữ thực hiện thao tác.

Mô hình khái niệm:

```text
compareAndSet(key, expected, newValue):
    if currentValue(key) == expected:
        currentValue(key) = newValue
        return APPLIED
    else:
        return CONFLICT
```

Phần **kiểm tra điều kiện và cập nhật** phải được thực hiện trong cùng một ranh giới nguyên tử thích hợp. Nếu Java gọi `get`, sau đó so sánh rồi gọi `set` riêng, một request khác có thể xen vào giữa hai bước.

### 2.1. CAS theo giá trị và CAS theo phiên bản

Có hai dạng phổ biến:

- **So sánh giá trị:** chỉ thay `name` nếu hiện tại bằng “Áo xanh”.
- **So sánh phiên bản:** chỉ thay tài liệu nếu `version == 7`, sau đó tăng `version` lên 8.

So sánh toàn bộ giá trị phức tạp khi thực thể có nhiều thuộc tính hoặc khi serialize khác nhau. **Trường phiên bản đơn điệu** thường dễ quản lý hơn vì đại diện cho một lần thay đổi trạng thái đã được chấp nhận.

```mermaid
sequenceDiagram
    participant A as Client A
    participant B as Client B
    participant DB as Kho dữ liệu
    A->>DB: read(P-101) -> version 7
    B->>DB: read(P-101) -> version 7
    A->>DB: update WHERE version=7, SET version=8
    DB-->>A: APPLIED
    B->>DB: update WHERE version=7, SET version=8
    DB-->>B: CONFLICT (đang là version 8)
```

Trong ví dụ, chỉ có **một** thao tác dùng cùng `expectedVersion=7` được áp dụng. Request còn lại phải tải lại trạng thái và quyết định tiếp theo theo **ý định nghiệp vụ**, không tự ghi đè.

### 2.2. Optimistic concurrency khác khóa bi quan

| Cách điều khiển đồng thời | Cơ chế | Điểm phù hợp | Đánh đổi |
| --- | --- | --- | --- |
| **Optimistic (OCC/CAS)** | Cho phép đọc song song; khi ghi kiểm tra phiên bản | Ít xung đột, thao tác ngắn | Khi xung đột phải từ chối/tính lại |
| **Pessimistic locking** | Giữ lock trước/trong khi đọc và sửa | Xung đột cao hoặc cần serialize công việc | Chờ khóa, deadlock, giảm concurrency |
| **Atomic operation** | Dùng lệnh đơn như increment/append/conditional update | Bất biến biểu diễn được trong một lệnh | Không bao trùm tự động nhiều kho |
| **Single-writer / queue** | Một luồng xử lý lần lượt cập nhật theo khóa | Có thể tuần tự hóa một nhóm lệnh | Cần phân vùng, xử lý backpressure và failover |

CAS không phải là thuốc chữa cho mọi bài toán. Một lệnh tăng bộ đếm nguyên tử có thể đơn giản hơn đọc rồi CAS; một bất biến nhiều bản ghi có thể cần transaction hoặc thiết kế dữ liệu lại.

## 3. Vì sao chỉ “đọc trước khi ghi” chưa đủ?

Ví dụ Java dễ mắc lỗi:

```java
Product current = repository.findById("P-101");
if (current.version() == expectedVersion) {
    repository.save(current.withName("Áo đen"));
}
```

Đây là **check-then-act race**:

1. Java kiểm tra `version` tại thời điểm đọc.
2. Một request khác cập nhật kho và tăng version.
3. Java vẫn gọi `save` không điều kiện, ghi đè dữ liệu mới.

Muốn đúng, **điều kiện phải đi cùng thao tác ghi được kho thực thi nguyên tử**, ví dụ `UPDATE ... IF version=?`, `updateOne` có filter version, Redis Lua script hoặc một transaction có khóa và kiểm tra tại vị trí phù hợp.

Ngay cả khi Java dùng `synchronized` quanh phương thức, điều đó chỉ phối hợp các luồng **trong cùng một JVM/đối tượng khóa**. Khi chạy 12 replica ứng dụng, mỗi JVM có khóa riêng; `synchronized` không tạo CAS phân tán.

## 4. Thiết kế trường `version` và các bất biến

Một mẫu document/record nguồn:

```json
{
  "_id": "P-101",
  "name": "Áo xanh",
  "priceVnd": 100000,
  "version": 7
}
```

Quy tắc đề xuất:

- `version` được tạo cùng thực thể, ví dụ khởi tạo từ 0 hoặc 1 và **giữ thống nhất**.
- Với mọi thay đổi cần bảo vệ, thao tác ghi thành công **tăng version đúng một lần** (hoặc theo quy tắc đơn điệu được công bố).
- Client gửi `expectedVersion` là phiên bản đã đọc, không tự lấy phiên bản mới từ thời gian hệ thống.
- Kho kiểm tra `version == expectedVersion` **khi cập nhật**.
- Khi điều kiện sai, trả kết quả `CONFLICT`; không lặng lẽ ghi đè.
- Không có đường ghi phụ nào bỏ qua quy tắc version, bao gồm script migration, job nền và consumer cập nhật.
- Nếu cần idempotency cho cùng một yêu cầu, **`version` đơn thuần chưa đủ**; cần `operationId`/request ID với cách lưu kết quả bền vững.

### 4.1. Cập nhật phiên bản nào?

Có hai chiến lược:

**Phiên bản trên một aggregate:** mọi thay đổi được sở hữu bởi một thực thể/aggregate đều cạnh tranh cùng số phiên bản. Dễ phát hiện lost update, nhưng nếu các thuộc tính độc lập được sửa thường xuyên sẽ gây nhiều conflict.

**Phiên bản trên từng nhóm thuộc tính:** ví dụ `profileVersion` và `inventoryVersion` riêng. Giảm xung đột giả nhưng đòi hỏi hiểu bất biến nào cần quan sát đồng thời. Nếu cập nhật giá phụ thuộc số lượng tồn kho, tách version tùy tiện có thể phá bất biến.

Chọn hạt phiên bản theo **ranh giới tính đúng đắn của nghiệp vụ**, không chỉ để giảm số xung đột.

### 4.2. Đừng dùng timestamp làm CAS mặc định

`updatedAt` có thể hữu ích cho quan sát, nhưng nếu dùng làm dấu phiên bản:

- Hai lần ghi có thể trùng độ phân giải thời gian.
- Nhiều node có thể lệch đồng hồ.
- Các phép biến đổi timezone/precision giữa JSON, Java và kho có thể làm mất phần timestamp.
- Timestamp từ client không tự nói lên thứ tự commit thực tế.

Version kiểu số nguyên tăng có quy tắc hoặc token opaque do nguồn sở hữu thường là lựa chọn an toàn hơn. Với version kiểu `long`, vẫn phải xét overflow về lâu dài và tránh tự reset version sau khi xóa/tạo lại cùng ID.

## 5. Hợp đồng Java: kết quả phải phân biệt rõ

Thay vì `void save(Product p)` không nêu điều kiện, port có thể diễn đạt kết quả:

```java
public record RenameCommand(
    String productId,
    String newName,
    long expectedVersion,
    String operationId
) {}

public enum WriteOutcome {
    APPLIED,
    NOT_FOUND,
    VERSION_CONFLICT,
    REJECTED,
    UNKNOWN
}

public record RenameResult(
    WriteOutcome outcome,
    Long resultingVersion
) {}

public interface ProductCommandPort {
    RenameResult renameIfVersionMatches(RenameCommand command);
}
```

`UNKNOWN` thể hiện **chưa xác minh được thao tác đã commit hay chưa** sau lỗi mạng/timeout. Đừng tự gán `UNKNOWN` thành `VERSION_CONFLICT` chỉ vì lần đọc sau thấy version khác; thay đổi đó có thể do **chính request vừa timeout** hoặc một người khác thực hiện.

Khi cần biết chính xác request nào đã được áp dụng, port phải có hoặc phối hợp với cơ chế **lưu `operationId` và kết quả** đủ bền vững trong một ranh giới giao dịch thích hợp.

### 5.1. Controller và service nên xử lý xung đột thế nào?

- `APPLIED`: trả thành công kèm version mới.
- `NOT_FOUND`: trả “không có thực thể”, nếu API cho phép tiết lộ thông tin đó.
- `VERSION_CONFLICT`: trả xung đột (thường phù hợp `HTTP 409`), kèm hướng dẫn tải lại/merge.
- `REJECTED`: điều kiện nghiệp vụ hoặc đầu vào không hợp lệ.
- `UNKNOWN`: trạng thái cần xác minh/idempotency; không khẳng định “chưa ghi”.

Đối với REST, có thể dùng **ETag/If-Match** làm giao thức đồng thời ở lớp HTTP; adapter vẫn phải chuyển điều kiện đó thành CAS thực sự trong kho. Không thể chỉ kiểm tra `If-Match` trong controller rồi ghi vô điều kiện.

## 6. MongoDB: dùng filter phiên bản trong cùng thao tác update

MongoDB có ngữ nghĩa cập nhật nguyên tử cho **một document**, giúp CAS trên các trường của document trở nên tương đối trực tiếp.

### 6.1. Ví dụ Java Sync Driver

Giả định collection `products` có `_id` duy nhất dạng String và trường `version` BSON Int64 luôn hiện diện.

```java
public RenameResult renameInMongo(
    MongoCollection<Document> products,
    RenameCommand command
) {
    long nextVersion = Math.addExact(command.expectedVersion(), 1L);

    Document updated = products.findOneAndUpdate(
        Filters.and(
            Filters.eq("_id", command.productId()),
            Filters.eq("version", command.expectedVersion())
        ),
        Updates.combine(
            Updates.set("name", command.newName()),
            Updates.inc("version", 1L)
        ),
        new FindOneAndUpdateOptions()
            .returnDocument(ReturnDocument.AFTER)
    );

    if (updated != null) {
        return new RenameResult(
            WriteOutcome.APPLIED,
            updated.getLong("version")
        );
    }

    // Không match có thể vì thiếu ID hoặc phiên bản đã thay đổi.
    Document current = products.find(
        Filters.eq("_id", command.productId())
    ).first();

    return new RenameResult(
        current == null
            ? WriteOutcome.NOT_FOUND
            : WriteOutcome.VERSION_CONFLICT,
        current == null ? null : current.getLong("version")
    );
}
```

Điểm quan trọng: filter `_id` **và** `version` được server đánh giá như một phần thao tác cập nhật. Nếu A đã tăng version từ 7 lên 8 thì B mang `expectedVersion=7` không sửa được document đó.

**Giới hạn của ví dụ:** đọc lại sau khi update không match dùng để phân loại lỗi nhưng trạng thái có thể tiếp tục thay đổi giữa hai thao tác. Đó là thông tin kiểm tra tại thời điểm đọc lại, không phải snapshot bất biến. Code chưa xử lý ngoại lệ driver, kết quả ghi không rõ, idempotency hay timeout; các phần này cần adapter sản xuất bổ sung.

### 6.2. Vì sao nên dùng `MatchedCount` chứ không chỉ `ModifiedCount`?

Với `updateOne`:

```java
UpdateResult result = products.updateOne(
    Filters.and(
        Filters.eq("_id", id),
        Filters.eq("version", expectedVersion)
    ),
    Updates.combine(
        Updates.set("name", newName),
        Updates.inc("version", 1L)
    )
);

if (result.getMatchedCount() == 1L) {
    // Điều kiện đã match và thao tác đã được xác nhận theo
    // write concern; version được yêu cầu tăng.
} else {
    // Không match: cần phân biệt NOT_FOUND và CONFLICT.
}
```

`ModifiedCount` không phải lúc nào cũng là chỉ báo duy nhất có thể dùng để suy luận kết quả nghiệp vụ: một cập nhật đặt giá trị như cũ có thể match mà không thay dữ liệu nếu không tăng version; một số thao tác/điều kiện driver có ngữ nghĩa khác. Với CAS tăng version rõ ràng, `MatchedCount` diễn đạt điều kiện có được chấp nhận hay không.

### 6.3. Điều kiện theo trường thay vì version

Trong một số use case, có thể ghi có điều kiện trực tiếp:

```java
UpdateResult result = products.updateOne(
    Filters.and(
        Filters.eq("_id", id),
        Filters.eq("status", "PENDING")
    ),
    Updates.set("status", "APPROVED")
);
```

Cách này hợp lý nếu chỉ cần chuyển trạng thái `PENDING -> APPROVED` và điều kiện đó đủ đại diện cho bất biến. Nếu trạng thái có thể trở về `PENDING` sau nhiều chuyển đổi, cần nghĩ đến **ABA problem** ở phần sau.

### 6.4. Ghi sản phẩm và outbox

Nếu sau khi đổi tên cần thông báo để Redis xóa cache hoặc Neo4j cập nhật projection, một transaction MongoDB có thể ghi **document nguồn và outbox event** cùng nhau. Cần kiểm tra version và ghi event trong cùng transaction, với triển khai MongoDB hỗ trợ transaction.

Không thay thế bằng:

```java
// KHÔNG phải giao dịch nguyên tử xuyên hai hệ:
products.updateOne(...);
redis.del("product:" + id);
neo4jProjection.updateName(...);
```

Khi Redis hoặc Neo4j lỗi, MongoDB đã có thể commit. Sử dụng outbox/event và consumer idempotent nếu các bản sao chấp nhận đồng bộ bất đồng bộ.

## 7. Redis: CAS bằng Lua script hoặc WATCH/MULTI/EXEC

Redis là hệ key–value; không có một thao tác `compareAndSet(key, expected, newValue)` tổng quát cho mọi cấu trúc dữ liệu và mọi bản triển khai. Hai hướng thường dùng là **Lua script** chạy nguyên tử ở server (trong phạm vi hỗ trợ) hoặc **optimistic transaction** với `WATCH`.

### 7.1. Một script cập nhật Redis Hash theo version

Giả định mỗi sản phẩm là một Hash tại `product:P-101`:

```text
HGETALL product:P-101
  name     -> "Áo xanh"
  version  -> "7"
```

Script Lua:

```lua
-- KEYS[1] = key của product hash
-- ARGV[1] = expectedVersion dạng chuỗi
-- ARGV[2] = newName
-- ARGV[3] = nextVersion dạng chuỗi

local current = redis.call('HGET', KEYS[1], 'version')

if not current then
    return -1 -- NOT_FOUND (hoặc hash chưa có version)
end

if current ~= ARGV[1] then
    return 0 -- VERSION_CONFLICT
end

redis.call(
    'HSET', KEYS[1],
    'name', ARGV[2],
    'version', ARGV[3]
)

return 1 -- APPLIED
```

Một script Redis được xử lý nguyên tử đối với các lệnh khác trên instance thực thi, nhờ đó phần so sánh và ghi không bị một client khác xen vào giữa. Tuy nhiên, Redis Lua **không phải transaction có rollback tùy ý**: nếu script đã thực hiện vài lệnh ghi rồi gặp lỗi runtime ở lệnh sau, các tác dụng phụ trước đó có thể còn. Script trên cố ý thực hiện kiểm tra trước và ghi cả hai field trong **một lệnh HSET**.

### 7.2. Gọi Lua từ Lettuce

Ví dụ API Lettuce đồng bộ (lược bỏ import, Redis connection đã được tạo tại bootstrap):

```java
static WriteOutcome casRedisName(
    RedisCommands<String, String> commands,
    String redisKey,
    long expectedVersion,
    String newName
) {
    long nextVersion = Math.addExact(expectedVersion, 1L);

    Long code = commands.eval(
        CAS_SCRIPT,
        ScriptOutputType.INTEGER,
        new String[] {redisKey},
        Long.toString(expectedVersion),
        newName,
        Long.toString(nextVersion)
    );

    if (code == 1L) return WriteOutcome.APPLIED;
    if (code == 0L) return WriteOutcome.VERSION_CONFLICT;
    if (code == -1L) return WriteOutcome.NOT_FOUND;

    throw new IllegalStateException("Unexpected Redis CAS result");
}
```

`CAS_SCRIPT` là chuỗi chứa script trên, do ứng dụng cung cấp. Dùng chuỗi version để so sánh và tạo nextVersion ở Java tránh phụ thuộc vào cách Lua xử lý số nguyên lớn; **tất cả writer phải lưu cùng một định dạng version dạng số nguyên thập phân chuẩn**. Nếu Hash có version không hợp lệ, cần phân loại như lỗi dữ liệu thay vì coi như một trường hợp xung đột bình thường.

**Redis Cluster:** script thao tác nhiều key có ràng buộc hash slot; ví dụ chỉ dùng **một** key. Nó không tạo CAS xuyên nhiều slot và không biến replication bất đồng bộ thành durability bảo đảm.

### 7.3. `WATCH`, `MULTI` và `EXEC`

Một cách khác:

1. Dùng một connection Redis **được cô lập cho đơn vị công việc**.
2. `WATCH key`.
3. Đọc `version`, so sánh với `expectedVersion`.
4. Nếu khớp, `MULTI`; đưa các lệnh cập nhật vào transaction queue.
5. `EXEC`; nếu key đã thay đổi trước `EXEC`, transaction bị hủy theo ngữ nghĩa `WATCH`.
6. `UNWATCH` hoặc kết thúc ngữ cảnh khi cần; trả connection về pool theo hợp đồng.

```text
WATCH product:P-101
HGET product:P-101 version   -> 7
MULTI
HSET product:P-101 name "Áo navy" version "8"
EXEC                          -> thành công hoặc bị abort
```

Không dùng chung connection `WATCH/MULTI/EXEC` cho các luồng khác rồi cho phép lệnh đan xen, vì transaction và trạng thái watch gắn với connection. `EXEC` trả kết quả/hủy giao dịch theo API; phải kiểm tra, không chỉ nhìn thấy lời gọi không ném exception là coi đã ghi. `WATCH` tự nó không có khả năng rollback giao dịch đa kho.

### 7.4. Redis cache hay nguồn nghiệp vụ?

CAS trên Redis Hash có thể bảo vệ thay đổi **trong Redis**, nhưng nếu MongoDB mới là nguồn sự thật, việc cùng lúc CAS MongoDB và Redis không có giao dịch chung. Không nên để hai kho đều độc lập quyết định version chính thức.

Nếu Redis là cache, thông thường sửa nguồn tại MongoDB rồi **invalidate/refresh cache** theo cơ chế phù hợp; version trong cache giúp ngăn việc ghi lùi của bản sao. Nếu Redis được chọn làm nguồn cho một bộ đếm hay trạng thái cụ thể, cần cân nhắc replication, failover, persistence và khả năng mất ghi sau ACK.

## 8. Cassandra: compare-and-set qua Lightweight Transaction (LWT)

Cassandra hỗ trợ thao tác có điều kiện trong CQL bằng `IF`, thường gọi là **Lightweight Transaction (LWT)**. Đây là cơ chế đồng thuận cho các điều kiện hỗ trợ, không giống lệnh ghi thường theo timestamp hoặc một transaction SQL đa bảng.

### 8.1. Schema và CQL

Giả sử bảng:

```sql
CREATE TABLE product_by_id (
    product_id text PRIMARY KEY,
    name text,
    version bigint
);
```

Ghi có điều kiện:

```sql
UPDATE product_by_id
SET name = 'Áo navy', version = 8
WHERE product_id = 'P-101'
IF version = 7;
```

Nếu điều kiện `version = 7` đúng trong ranh giới LWT cho hàng/partition liên quan, cập nhật được áp dụng. Nếu không, server trả kết quả `[applied] = false`, không nên coi là thành công chỉ vì `execute` trả về `ResultSet`.

### 8.2. Java Driver 4.x

```java
PreparedStatement cas = session.prepare(
    "UPDATE product_by_id " +
    "SET name = ?, version = ? " +
    "WHERE product_id = ? IF version = ?"
);

long next = Math.addExact(expectedVersion, 1L);

BoundStatement statement = cas.bind(
        newName, next, productId, expectedVersion
    )
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM
    )
    .setSerialConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_SERIAL
    );

Row row = session.execute(statement).one();
if (row == null) {
    throw new IllegalStateException("Missing LWT response");
}

boolean applied = row.getBoolean("[applied]");
if (applied) {
    // Ghi đã được chấp nhận theo mức CL đã chọn.
} else {
    // Điều kiện không thỏa; có thể phân tích các cột trả về
    // theo schema/trình điều khiển để mô tả xung đột.
}
```

Mức `LOCAL_SERIAL` áp dụng cho pha đồng thuận của thao tác điều kiện theo topology; `LOCAL_QUORUM` là consistency level thường cho ghi. Không chọn một cặp CL bằng cách sao chép máy móc: cần xét replication factor, datacenter, khả dụng, yêu cầu đúng đắn và chi phí thực tế. `CqlSession` phải được dùng chung, prepared statement nên được tái sử dụng.

### 8.3. Tạo mới có điều kiện

CAS để tạo đối tượng khi chưa tồn tại có thể dùng:

```sql
INSERT INTO product_by_id (product_id, name, version)
VALUES ('P-101', 'Áo xanh', 1)
IF NOT EXISTS;
```

Ứng dụng phải đọc `[applied]`. Khởi tạo phiên bản nên thống nhất với CAS cập nhật tiếp theo. Không tự diễn giải `UPDATE ... IF version = 0` như “tạo nếu chưa tồn tại”; điều kiện trên hàng chưa tồn tại có ngữ nghĩa khác.

### 8.4. LWT có chi phí và ranh giới

- LWT cần giao thức đồng thuận, có chi phí latency/throughput cao hơn ghi thường trong nhiều trường hợp.
- Điều kiện áp dụng theo mô hình partition và khả năng CQL; **không tự tạo transaction ACID chung cho nhiều partition**.
- Không trộn ghi thường không điều kiện với LWT trên cùng trạng thái phiên bản mà không có chiến lược được kiểm chứng: một đường ghi bỏ qua CAS có thể phá bất biến.
- Timeout ở LWT cũng không chứng minh “không applied”; client có thể chưa nhận kết quả cuối. Cần retry/đối soát theo ID và trạng thái.

### 8.5. Khi nào tránh dùng LWT?

Nếu chỉ ghi một sự kiện bất biến theo `eventId` đã ổn định, có thể sử dụng thiết kế khóa và xử lý trùng phù hợp thay vì LWT cho mọi lần ghi. Nếu mọi request của một partition nóng đều CAS vào cùng một số version, thông lượng bị giới hạn bởi tranh chấp; cần xem lại ranh giới aggregate, sharding hoặc thuật toán thay vì chỉ thêm node.

## 9. Neo4j: điều kiện phiên bản trong Cypher và vấn đề locking

Neo4j có transaction ACID trong database và cho phép kiểm tra phiên bản trước khi cập nhật node. Tuy nhiên cần đặc biệt chú ý **lúc nào điều kiện được đánh giá so với lúc lock ghi được giữ**.

### 9.1. Câu Cypher diễn đạt ý định

```cypher
MATCH (p:Product {id: $productId})
WHERE p.version = $expectedVersion
SET p.name = $newName,
    p.version = $nextVersion
RETURN p.id AS id, p.version AS version
```

Đây là hình thức dễ đọc để mô tả “cập nhật node khi version khớp”. Nhưng **không nên mặc định chỉ đặt `WHERE` trước `SET` là đã chứng minh CAS tuyến tính hóa dưới mọi lịch sử cạnh tranh**: cách query planner đánh giá thuộc tính và thời điểm lấy lock có thể quan trọng. Khi ứng dụng cần ngăn lost update tuyệt đối, phải bảo đảm **khóa ghi được lấy trước lúc đọc/kiểm tra version cần bảo vệ**, hoặc dùng cách cập nhật/extension có hợp đồng nguyên tử được xác minh bằng kiểm thử cạnh tranh trên phiên bản Neo4j triển khai.

Một hướng là đặt việc **lấy lock, kiểm tra version và thay đổi node trong cùng transaction**, không tách thành hai transaction đọc/ghi.

### 9.2. Ví dụ Java minh họa khóa trước khi so sánh

Đoạn sau dùng một thuộc tính kỹ thuật `_casGuard` để tạo thao tác ghi lên node ngay trong transaction, từ đó yêu cầu lock trên node trước khi truy vấn version. Đây là chiến lược minh họa để **buộc việc đọc version ở statement sau diễn ra sau bước ghi giữ lock**, có chi phí write amplification; cần kiểm thử với Neo4j/version thực tế và không cho writer khác bỏ qua cùng quy tắc.

```java
public WriteOutcome renameInGraph(
    Driver driver,
    String productId,
    String newName,
    long expectedVersion
) {
    long nextVersion = Math.addExact(expectedVersion, 1L);

    try (Session session = driver.session()) {
        return session.executeWrite(tx -> {
            // Bước ghi này lấy write lock trên node, giữ trong transaction.
            Result lock = tx.run(
                "MATCH (p:Product {id: $id}) " +
                "SET p._casGuard = coalesce(p._casGuard, 0) + 1 " +
                "RETURN p.id AS id",
                Map.of("id", productId)
            );

            if (!lock.hasNext()) {
                return WriteOutcome.NOT_FOUND;
            }
            lock.consume();

            Result changed = tx.run(
                "MATCH (p:Product {id: $id}) " +
                "WHERE p.version = $expected " +
                "SET p.name = $name, p.version = $next " +
                "RETURN p.version AS version",
                Map.of(
                    "id", productId,
                    "expected", expectedVersion,
                    "name", newName,
                    "next", nextVersion
                )
            );

            if (!changed.hasNext()) {
                // Không commit thay đổi _casGuard ở lần CAS thất bại.
                throw new VersionConflictException();
            }
            changed.consume();
            return WriteOutcome.APPLIED;
        });
    } catch (VersionConflictException conflict) {
        return WriteOutcome.VERSION_CONFLICT;
    }
}
```

`VersionConflictException` là exception **nghiệp vụ do dự án tự định nghĩa** (không phải lớp chuẩn của driver). Việc ném exception trong callback khiến transaction rollback, kể cả thay đổi `_casGuard` của bước khóa. Nếu chỉ `return VERSION_CONFLICT` mà không rollback, cập nhật `_casGuard` có thể bị commit không mong muốn.

**Điều kiện quan trọng:** ví dụ giả định ràng buộc duy nhất cho `Product.id`, sự hiện diện của `version` hợp lệ và tất cả thao tác sửa cùng node đều tuân thủ chiến lược đồng thời phù hợp. Các chiến lược khác có thể dùng transaction/procedure có bảo đảm rõ ràng; tránh thêm khóa kỹ thuật nếu không cần vì làm tăng ghi và contention.

### 9.3. Uniqueness constraint không thay thế CAS

```cypher
CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product)
REQUIRE p.id IS UNIQUE;
```

Constraint này giúp bảo đảm một ID không được gán cho hai node sản phẩm khác nhau. Nhưng nó **không** tự bảo vệ điều kiện “chỉ sửa khi version = 7”. Uniqueness và CAS xử lý **hai vấn đề khác nhau**.

### 9.4. Managed transaction callback có thể được retry

`executeWrite` có thể chạy callback lại khi gặp lỗi retryable theo cơ chế driver. Không gọi dịch vụ thanh toán, gửi email hoặc phát event ra broker trực tiếp trong callback nếu tác dụng phụ đó không idempotent.

Transaction Neo4j chỉ bao gồm thay đổi thuộc Neo4j; nó không rollback được MongoDB hoặc Redis đã commit.

## 10. Vấn đề ABA: giá trị quay về như cũ nhưng trạng thái đã đổi

CAS chỉ so sánh **giá trị** có thể bỏ sót chuỗi thay đổi rồi quay về giá trị ban đầu (*ABA problem*).

```text
T0: status = ACTIVE
T1: A đọc status = ACTIVE
T2: B đổi ACTIVE -> PAUSED
T3: B đổi PAUSED -> ACTIVE
T4: A chỉ so sánh status == ACTIVE và cập nhật thành ARCHIVED
```

Tại T4, giá trị giống T1, nhưng đã có hai chuyển trạng thái có thể ảnh hưởng bất biến nghiệp vụ. Nếu A cần biết “chưa có thay đổi nào kể từ khi đọc”, so sánh riêng `status` không đủ.

Dùng version:

```text
T0: (ACTIVE, version=7)
T2: (PAUSED, version=8)
T3: (ACTIVE, version=9)
T4: A expectedVersion=7 -> CONFLICT
```

**Không reset version** khi giá trị quay lại trạng thái cũ. Nếu xóa rồi tạo lại bản ghi với cùng ID và reset version, cũng có thể tạo “ABA cấp thực thể”; có thể cần `generationId`/ID khác hoặc tombstone/logic tạo mới có điều kiện để nhận diện vòng đời mới.

Version phải tăng theo một thứ tự do nguồn quản lý. Nếu version gần giới hạn `long`, dùng chính sách xử lý overflow hoặc thay representation trước khi xảy ra sự cố; không âm thầm quay về 0.

## 11. Xung đột không đồng nghĩa lỗi hạ tầng

Một CAS trả `VERSION_CONFLICT` là một **kết quả nghiệp vụ bình thường dưới cạnh tranh**, không nhất thiết là sự cố server.

| Tình huống | Kết quả đúng | Hướng xử lý |
| --- | --- | --- |
| `expectedVersion` khớp và kho xác nhận ghi | `APPLIED` | Trả version mới |
| ID không tồn tại | `NOT_FOUND` | Báo không có thực thể, theo quyền truy cập |
| Version khác | `VERSION_CONFLICT` | Tải lại, merge hoặc yêu cầu người dùng xác nhận |
| Giá trị mới không hợp lệ | `REJECTED` | Trả validation/domain error |
| Hết hạn chờ trước khi biết server đã ghi hay chưa | `UNKNOWN` | Đối soát/idempotency, không đoán |
| Server từ chối vì tài nguyên không sẵn sàng | Lỗi hạ tầng có phân loại | Retry nếu an toàn, có giới hạn |
| Một writer bỏ qua điều kiện version | **Vi phạm kiến trúc** | Khóa đường ghi, kiểm toán và sửa invariant |

Đừng dùng chung một thông báo “save failed” cho `CONFLICT` và `UNKNOWN`. Client có thể chủ động xử lý conflict; với unknown, thao tác có thể đã thành công và retry bừa có thể tạo tác dụng phụ mới.

### 11.1. Có nên tự retry khi conflict?

Với một phép tăng số đếm nguyên tử có tính kết hợp, có thể cân nhắc thuật toán retry có giới hạn. Nhưng với thao tác “đổi tên sản phẩm thành X” sau khi người khác vừa sửa tên, tự retry bằng cách lấy version mới và ghi X có thể **đè lên lựa chọn của người khác**.

Đối với **ý định người dùng**, nên trả conflict để người dùng xem nội dung mới và quyết định merge/ghi tiếp. Với tác vụ có thể tái tính toán an toàn (ví dụ cập nhật giá từ quy tắc xác định), service có thể đọc lại và tính lại theo version mới, song phải có giới hạn lượt retry và ghi nhận contention.

## 12. Timeout sau CAS: có thể đã ghi thành công

Đây là tình huống dễ làm sai nhất:

```text
A gửi CAS expected=7, next=8, operationId=req-301
Server áp dụng cập nhật version 8
ACK bị mất vì mạng lỗi
A nhận timeout
```

Nếu A ngay lập tức retry CAS với `expected=7`, server trả `CONFLICT` vì đang ở version 8. Nhưng điều đó **không chứng minh một người khác đã thắng**: lần CAS đầu tiên của chính A có thể đã thành công.

### 12.1. Phân biệt bốn loại bằng chứng

1. **Acknowledgment thành công:** ghi đã đạt mức xác nhận mà driver/kho công bố, có thể trả `APPLIED`.
2. **Kết quả điều kiện không thỏa:** nếu nhận phản hồi có ý nghĩa từ kho, trả `VERSION_CONFLICT`.
3. **Không gửi được lệnh và biết chắc server chưa nhận:** có thể phân loại lỗi không áp dụng theo khả năng chứng minh.
4. **Mất kết nối khi lệnh có thể đã đến server:** trả `UNKNOWN` và tìm bằng chứng.

Version hiện tại bằng 8 và tên đã đổi thành X không phải lúc nào cũng xác định được **request nào** tạo ra nó, vì một request khác có thể ghi giá trị tương tự.

### 12.2. Idempotency key và sổ kết quả

Nếu lệnh nghiệp vụ cần khả năng retry chắc chắn, ghi lại `operationId` ổn định và kết quả đã commit **cùng ranh giới nguyên tử với cập nhật chính** khi kho hỗ trợ.

Ví dụ thiết kế MongoDB:

```text
Transaction:
  1) Kiểm tra/tạo operation record với operationId duy nhất.
  2) CAS update product expectedVersion.
  3) Lưu outcome và resultingVersion của operation.
  4) Commit toàn bộ.
```

Bản ghi kết quả giúp request `req-301` đọc lại chính trạng thái của nó sau timeout. Để an toàn với hai request cùng `operationId`, cần unique index và chiến lược xử lý transaction/duplicate-key có kiểm soát. Không đơn thuần thêm field `operationId` vào DTO rồi gọi là idempotent.

Với hệ không hỗ trợ transaction dễ dàng cho nhiều bản ghi, có thể đặt operation marker **cùng bản ghi/partition** nếu ngữ nghĩa lưu trữ cho phép; nếu không phải thiết kế workflow/đối soát rõ thay vì hứa exactly-once không có căn cứ.

### 12.3. Retry an toàn hơn là retry vô hạn

Luồng gợi ý:

```mermaid
flowchart TD
    Start["CAS request"] --> Result{"Đã nhận phản hồi?"}
    Result -->|Applied| Success["APPLIED + newVersion"]
    Result -->|Conflict| Conflict["VERSION_CONFLICT"]
    Result -->|Not found| Missing["NOT_FOUND"]
    Result -->|Timeout / transport| Unknown["UNKNOWN"]
    Unknown --> Lookup["Tra operationId / bằng chứng trong nguồn"]
    Lookup --> Known{"Xác minh được không?"}
    Known -->|Đã áp dụng| Success
    Known -->|Chưa áp dụng, có bằng chứng| Retry{"Retry an toàn?"}
    Known -->|Chưa rõ| Pending["Giữ UNKNOWN / xử lý tiếp"]
    Retry -->|Yes| Start
    Retry -->|No| Pending
```

Không ép timeout thành `CONFLICT` hoặc `NOT_FOUND`. Thiết kế deadline, backoff, retry budget và theo dõi các thao tác `UNKNOWN` tồn đọng.

## 13. Đặt CAS vào đúng ranh giới giao dịch

### 13.1. Một khóa/tài liệu khác nhiều khóa

| Trường hợp | Cơ chế khả thi | Giới hạn |
| --- | --- | --- |
| Một tài liệu sản phẩm MongoDB | Conditional `updateOne`/`findOneAndUpdate` | Nguyên tử trong một document |
| Redis Hash một key | Lua CAS hoặc `WATCH/MULTI/EXEC` | Một instance/slot theo hỗ trợ, replication/failover riêng |
| Một hàng/partition Cassandra | LWT `IF` | Chi phí đồng thuận, không thành transaction đa partition |
| Một node Neo4j | Transaction và locking/version phù hợp | Phải xác minh lock trước điều kiện; không xuyên kho |
| Nhiều tài liệu cùng MongoDB | Transaction MongoDB + CAS điều kiện | Phụ thuộc topology/chi phí/giới hạn transaction |
| Hai aggregate ở hai kho khác nhau | Workflow/saga, single-owner hoặc đổi ranh giới dữ liệu | Không có CAS nguyên tử xuyên các driver chỉ nhờ gọi tuần tự |

Giả sử chuyển tồn kho từ kho A sang kho B, cần đồng thời trừ A và cộng B. Hai CAS độc lập có thể khiến A được trừ nhưng B không được cộng nếu request lỗi. Nếu bất biến bắt buộc “tổng số lượng không đổi” phải được giữ tức thời, nên đặt thay đổi trong một **ranh giới transaction phù hợp** hoặc thiết kế ledger/workflow với trạng thái bù và chính sách nhất quán được công bố.

### 13.2. Đổi sản phẩm và cập nhật cache

Ứng dụng có MongoDB làm nguồn sản phẩm, Redis làm cache và Neo4j làm projection gợi ý. Luồng có thể:

```mermaid
sequenceDiagram
    participant API as Java service
    participant DB as MongoDB source
    participant OUT as Outbox publisher
    participant BUS as Broker
    participant C as Projection consumers
    participant R as Redis / Neo4j

    API->>DB: CAS product version 7 -> 8 + outbox
    DB-->>API: APPLIED (transaction committed)
    OUT->>DB: Load committed outbox event
    OUT->>BUS: ProductUpdated(id, version=8)
    BUS-->>C: Deliver event (may duplicate)
    C->>R: Apply only if projection version older
    C-->>BUS: Ack after durable handling
```

CAS trên MongoDB giúp không mất cập nhật ở **nguồn**. Consumer ở Redis/Neo4j vẫn cần **idempotency và điều kiện version** của bản sao để tránh sự kiện phiên bản 7 đến muộn ghi đè phiên bản 8.

Nếu cache chỉ chứa một value khó cập nhật có điều kiện, **invalidate key** rồi đọc lại từ nguồn có thể đơn giản hơn; nhưng cần xét race khi request đọc nguồn cũ rồi ghi lại cache sau một lần invalidate. TTL, version và tính nhất quán yêu cầu quyết định thiết kế.

## 14. Phân biệt CAS, idempotency và unique constraint

Ba cơ chế giải quyết những câu hỏi khác nhau:

| Cơ chế | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **CAS/expectedVersion** | “Trạng thái có còn giống lúc tôi đọc không?” | Đổi tên chỉ nếu version 7 |
| **Idempotency key** | “Đây có phải cùng một yêu cầu nghiệp vụ đã xử lý không?” | `req-301` gửi lại sau timeout |
| **Unique constraint / IF NOT EXISTS** | “Có thể tạo hai thực thể với cùng định danh không?” | Chỉ có một sản phẩm `P-101` |

Một ứng dụng có thể cần **cả ba**. Ví dụ đặt hàng: unique ID ngăn hai bản ghi đơn hàng cùng ID; idempotency key ngăn người dùng bấm thanh toán hai lần tạo hai ý định khác nhau; CAS bảo vệ phiên bản trạng thái đơn khỏi cập nhật tranh chấp.

Không thay `operationId` bằng version: cùng một version cũ có thể được nhiều yêu cầu khác nhau sử dụng, và sau timeout một request không thể tự nhận diện kết quả của chính mình chỉ qua số version.

## 15. Thiết kế lỗi và transaction ở tầng Java adapter

Tầng application service không nên phải bắt từng `MongoException`, lỗi Redis, lỗi Cassandra `WriteTimeout` và lỗi Neo4j rồi tự kết luận như nhau. Adapter nên phân loại:

```java
public sealed interface ConditionalWriteResult {
    record Applied(long version) implements ConditionalWriteResult {}
    record Conflict(long observedVersion)
        implements ConditionalWriteResult {}
    record NotFound() implements ConditionalWriteResult {}
    record Rejected(String code)
        implements ConditionalWriteResult {}
    record Unknown(String operationId)
        implements ConditionalWriteResult {}
}
```

`Conflict.observedVersion` chỉ nên có giá trị khi adapter **đọc được và xác minh** một phiên bản đáng tin, không suy đoán. Đọc version sau khi CAS thất bại có thể đã bị một writer khác cập nhật tiếp; UI nên coi nó là thông tin tham khảo để làm mới.

Các nguyên tắc:

- Validate ID, version và dữ liệu đầu vào trước khi gửi kho.
- Không map **network timeout** sang conflict nếu thiếu kết quả điều kiện từ server.
- Không coi Redis cache miss là CAS conflict trên nguồn MongoDB.
- Không mở transaction bao gồm các HTTP request hoặc nghiệp vụ gọi bên ngoài một cách tùy tiện.
- Không che mọi lỗi driver bằng `Optional.empty()`.
- Phải đảm bảo event/side effect chỉ được tạo sau khi nguồn đã commit theo ý định; khi cần tin cậy hãy dùng outbox/workflow thích hợp.

### 15.1. HTTP ETag và `If-Match`

Ở HTTP, có thể trả:

```http
HTTP/1.1 200 OK
ETag: "product-P-101-v7"
Content-Type: application/json

{"id":"P-101","name":"Áo xanh","version":7}
```

Client gửi:

```http
PATCH /products/P-101
If-Match: "product-P-101-v7"
Content-Type: application/json

{"name":"Áo navy"}
```

Controller parse ETag theo quy tắc API, chuyển thành `expectedVersion=7` rồi gọi port CAS. Nếu precondition `If-Match` không còn khớp, HTTP `412 Precondition Failed` là lựa chọn phù hợp theo semantics HTTP; nếu application API dùng version trong payload và không phải HTTP precondition thì `409 Conflict` có thể phù hợp. **Không chỉ kiểm tra ETag ở controller rồi viết vô điều kiện**, vì race có thể xảy ra sau kiểm tra.

## 16. Hiệu năng và tranh chấp: tối ưu đúng nơi

Nếu nhiều client luôn CAS cùng một khóa nóng, thường sẽ có nhiều conflict:

```text
100 requests cùng đọc version 7
1 request có thể thắng CAS version 7 -> 8
99 requests còn lại nhận conflict nếu tất cả cùng thử version 7
```

Thực tế có thể phức tạp do thứ tự, retry và concurrency, nhưng ví dụ cho thấy **tăng số thread không làm tăng số cập nhật thành công đồng thời trên cùng một version**.

### 16.1. Các chiến lược giảm contention

- **Thu nhỏ aggregate hợp lý:** nếu thay đổi độc lập, cân nhắc các nhóm version riêng có kiểm soát bất biến.
- **Atomic increment:** với bộ đếm đơn giản, dùng một thao tác nguyên tử được engine hỗ trợ thay vì đọc + CAS vòng lặp.
- **Hàng đợi theo khóa:** tuần tự hóa các lệnh có contention cao, chấp nhận độ trễ/hàng đợi và quản lý failover.
- **Batch/gộp công việc:** tích lũy các thay đổi có thể gộp an toàn, giảm số lần cạnh tranh.
- **Giới hạn retry:** exponential backoff với jitter, không cho mọi request retry cùng lúc.
- **Đổi data model:** dùng event ledger, sharded counter hoặc phép hợp nhất có tính giao hoán khi nghiệp vụ phù hợp.

Không áp dụng sharding counter nếu yêu cầu đọc tổng tức thời với giao dịch mạnh mà chưa thiết kế cơ chế tổng hợp.

### 16.2. Các chỉ số nên đo

| Chỉ số | Mục đích |
| --- | --- |
| `cas_attempts_total` | Lượng yêu cầu muốn sửa có điều kiện |
| `cas_applied_total` | Số yêu cầu được xác nhận áp dụng |
| `cas_conflict_total` | Tần suất tranh chấp hợp lệ |
| `cas_unknown_total` | Số kết quả chưa xác minh sau timeout |
| `cas_retry_total` | Retry có đang khuếch đại tải? |
| P95/P99 CAS latency | Độ trễ khi gặp lock, LWT hay contention |
| Hot-key/partition distribution | Khóa nào gây tranh chấp cao |
| Outbox/projection lag | Bản sao có giữ thứ tự version không? |

Tỉ lệ conflict cao có thể là biểu hiện UI cho phép nhiều người sửa cùng một thực thể hoặc data model gom quá nhiều biến động vào một version. Không nên tự kết luận database “chậm”.

## 17. Kiểm thử đồng thời: phải tạo race thật

Unit test chỉ kiểm tra một CAS đúng phiên bản chưa chứng minh tính đúng đắn khi hai client cạnh tranh. Với adapter, cần **integration/contract test trên kho thật** và thử các lịch sử cạnh tranh.

### 17.1. Tối thiểu cần những ca nào?

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Một CAS với version đúng | `APPLIED`; version tăng đúng quy tắc |
| Một CAS với version sai | `CONFLICT`; dữ liệu không đổi |
| Hai client cùng `expectedVersion=7` | Không thể cùng ghi thành công trên cùng thực thể theo hợp đồng CAS |
| Nhiều client cùng tăng trạng thái qua CAS | Không lost update; conflict được phát hiện |
| Một CAS sau giá trị A → B → A | Version phát hiện ABA |
| MongoDB update không match | Không nhầm `NOT_FOUND` với `CONFLICT` |
| Redis script khi Hash thiếu version | Trạng thái dữ liệu thiếu/hỏng được xử lý theo contract |
| Cassandra LWT `[applied]=false` | Không báo thành công |
| Neo4j cạnh tranh transaction | Lock và kiểm tra version ngăn ghi đè theo hợp đồng triển khai |
| Timeout sau khi server đã commit | Không khẳng định thất bại; có cách tra operation ID |
| Event v9 đến trước v8 | Projection không ghi lùi |
| Version gần trần `long` | Không overflow hoặc quay vòng im lặng |

### 17.2. Pseudocode chạy hai tác vụ đồng thời

```java
ExecutorService executor = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch start = new CountDownLatch(1);

Callable<WriteOutcome> task = () -> {
    ready.countDown();
    start.await();
    return adapter.renameIfVersionMatches(
        new RenameCommand("P-101", "New name", 7L,
            UUID.randomUUID().toString())
    ).outcome();
};

Future<WriteOutcome> first = executor.submit(task);
Future<WriteOutcome> second = executor.submit(task);

ready.await();
start.countDown();

List<WriteOutcome> outcomes = List.of(
    first.get(), second.get()
);

long success = outcomes.stream()
    .filter(o -> o == WriteOutcome.APPLIED)
    .count();

// Trong điều kiện hoạt động bình thường và cùng version 7:
// success phải bằng 1; một yêu cầu còn lại phải không áp dụng.
assertEquals(1L, success);

executor.shutdown();
```

Đây là cấu trúc kiểm thử minh họa; cần chuẩn bị dữ liệu `P-101` với version 7 và ứng dụng có adapter thật. Bởi vì các thread được hẹn xuất phát đồng thời không bảo đảm giao nhau đúng tại thao tác kho trong mọi lần chạy, nên lặp test, dùng failpoint/chaos testing khi có điều kiện và kiểm tra lịch sử ghi ở nhiều client.

Test ví dụ giả định không có lỗi hạ tầng. Nếu request timeout hoặc cluster failover, `UNKNOWN` có thể xuất hiện; khi đó phải đối soát trước khi kết luận vi phạm.

### 17.3. Property-based và kiểm thử ranh giới

Với một khóa và mọi số `expectedVersion` hợp lệ, kiểm tra tính chất:

- Nếu CAS trả `APPLIED`, version sau cập nhật đúng `expectedVersion+1`, theo mức xác nhận và không có writer khác xen sau đó.
- Không có hai CAS cùng phiên bản cũ được áp dụng thành công lên cùng thực thể trong một chuỗi cập nhật phù hợp.
- Khi `CONFLICT`, thao tác thất bại không làm thay đổi trạng thái nghiệp vụ.
- Retry cùng `operationId` không tạo ra **hai tác dụng nghiệp vụ** nếu hệ hứa idempotency.
- Kết quả `UNKNOWN` không tự động bị coi như `FAILED`.
- Consumer cập nhật bản sao không áp dụng sự kiện có version cũ hơn phiên bản đã ghi bền.

## 18. Bài tập tình huống

### Bài tập A: hai quản trị viên sửa giá

MongoDB đang có:

```json
{"_id":"P-55","priceVnd":100000,"version":4}
```

A và B đều đọc version 4. A muốn tăng giá thành 110.000 VND; B muốn giảm thành 95.000 VND.

**Yêu cầu:**

1. Viết filter update đảm bảo chỉ một người thắng version 4.
2. Xác định outcome nếu A thành công, B thua.
3. Vì sao không nên tự retry B bằng cách tải version 5 rồi ghi 95.000 VND không hỏi lại?

**Gợi ý:** filter `_id=P-55 AND version=4`; update giá và tăng version lên 5 trong cùng thao tác nguyên tử. B nhận `VERSION_CONFLICT`. Việc ghi lại giá của B với version mới là một **quyết định nghiệp vụ mới**, có thể ghi đè ý định vừa thành công của A.

### Bài tập B: Redis WATCH bị dùng chung

Hai thread A và B cùng dùng một `StatefulRedisConnection` Lettuce: A gọi `WATCH product:P-1`, B gọi `MULTI`, sau đó A thực hiện `EXEC`.

**Câu hỏi:** tại sao đây là thiết kế nguy hiểm? Có những cách nào sửa?

**Gợi ý:** `WATCH`/`MULTI`/`EXEC` sử dụng trạng thái của connection; lệnh từ các luồng có thể đan xen sai ngữ cảnh. Dùng Lua script cho CAS trên một key hoặc dành connection riêng cho mỗi đơn vị transaction, mượn/trả đúng pool và giới hạn concurrency.

### Bài tập C: Cassandra có `IF version = 9`

Cassandra có một hàng `version = 10`. Java gọi:

```sql
UPDATE product_by_id
SET name = 'X', version = 10
WHERE product_id = 'P-5'
IF version = 9;
```

Driver trả kết quả `[applied] = false`.

**Câu hỏi:** `execute` không ném exception có nghĩa là ghi thành công không? Tác động lên dữ liệu là gì?

**Gợi ý:** không. LWT được xử lý nhưng điều kiện không thỏa. Trả `VERSION_CONFLICT` và không nói `APPLIED`. Cần đọc cờ `[applied]` thay vì coi mọi `ResultSet` trả về là đã commit.

### Bài tập D: Neo4j kiểm tra version trước khi lấy lock

Một người viết câu `MATCH ... WHERE p.version=$expected SET ...` rồi khẳng định “transaction nào cũng an toàn tuyệt đối khi cạnh tranh”.

**Câu hỏi:** cần kiểm chứng những điều gì trước khi tin tuyên bố đó?

**Gợi ý:** xác định lúc query đánh giá version so với lúc lock ghi được lấy, mức isolation, các đường ghi khác, unique constraint trên ID và kiểm thử hai transaction tranh chấp. Có thể cần lock node trước khi đọc version/áp dụng cập nhật trong cùng transaction.

### Bài tập E: timeout sau khi thành công

Một CAS `operationId=req-501` cập nhật version 11 → 12, server commit nhưng phản hồi bị mất. Client retry với expectedVersion 11 rồi nhận conflict.

**Câu hỏi:** conflict lần hai chứng minh điều gì? Làm sao quyết định phản hồi cuối cho người dùng?

**Gợi ý:** chỉ chứng minh trạng thái hiện tại không còn version 11 theo điều kiện, không chỉ ra ai thay đổi nó. Cần đọc **bản ghi kết quả gắn operationId** hoặc bằng chứng nguồn đáng tin cậy. Nếu xác nhận `req-501` đã áp dụng thì trả kết quả idempotent tương ứng; nếu chưa rõ thì giữ `UNKNOWN`.

## 19. Checklist khi thiết kế CAS trong Java

Trước khi đưa một đường ghi có điều kiện vào production, hãy kiểm tra:

1. **Ranh giới nguyên tử:** so sánh và đổi có nằm cùng thao tác/transaction của đúng kho không?
2. **Nguồn sở hữu:** có đúng một nguồn quyết định version cho thực thể không?
3. **Khởi tạo:** tạo mới có điều kiện thế nào, version ban đầu là bao nhiêu?
4. **Xóa/tái tạo:** có ABA khi dùng lại ID hoặc reset version không?
5. **Đường ghi phụ:** migration, job, admin tool, consumer có tuân thủ version không?
6. **Phiên bản vượt miền:** có kiểm tra overflow và giới hạn dữ liệu không?
7. **Xung đột:** application trả conflict hay tự hợp nhất? Có thể ghi đè ý định người khác không?
8. **Timeout:** có phân biệt chưa áp dụng với kết quả chưa biết và có `operationId` không?
9. **Idempotency:** retry cùng yêu cầu có thể tạo hai tác dụng nghiệp vụ không?
10. **Hiệu năng:** contention, lock wait, LWT latency và hot partition đã được đo chưa?
11. **Multi-store:** cache/projection có thể trễ; làm sao ngăn sự kiện version cũ ghi lùi?
12. **Test:** có chạy thử hai client cạnh tranh và failover/transport timeout trong môi trường phù hợp không?

## 20. Ghi nhớ

- **CAS phải được thực hiện tại kho trong một ranh giới nguyên tử**, không phải Java đọc, so sánh rồi ghi thành ba lệnh rời rạc.
- **Trường `version` giúp phát hiện thay đổi kể từ lần đọc**, tránh lost update và các biến thể ABA khi giữ tính đơn điệu.
- **MongoDB**: kết hợp điều kiện `_id` và `version` trong `updateOne`/`findOneAndUpdate` của một document.
- **Redis**: dùng Lua script hoặc `WATCH/MULTI/EXEC` đúng ranh giới connection/slot; không mặc định rollback script như SQL.
- **Cassandra**: dùng LWT với `IF version = ?`, kiểm tra `[applied]`, chọn serial consistency phù hợp và chấp nhận chi phí đồng thuận.
- **Neo4j**: đặt kiểm tra version cùng transaction và bảo đảm lấy lock đúng thời điểm; constraint duy nhất không tự thay thế CAS.
- **CONFLICT khác UNKNOWN**: xung đột nghĩa là điều kiện không còn thỏa; timeout có thể xảy ra sau commit và đòi hỏi đối soát/idempotency.
- **CAS, unique constraint và idempotency key bổ sung cho nhau**, không phải ba tên cho cùng một chức năng.
- **CAS trong một kho không tạo giao dịch xuyên MongoDB, Redis, Cassandra và Neo4j.** Khi có bản sao, cần versioned event, outbox, consumer idempotent và mức nhất quán được công bố theo use case.
