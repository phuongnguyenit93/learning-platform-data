# Giữ rõ các khả năng riêng như ghi có điều kiện hoặc truy vấn đồ thị

Khi tích hợp nhiều cơ sở dữ liệu NoSQL vào ứng dụng Java, ta thường muốn có một tầng truy cập dữ liệu thống nhất. Một số thao tác có thể dùng chung cách gọi như `findById` hoặc `deleteById`, nhưng **khả năng bảo đảm đúng nghiệp vụ** lại phụ thuộc rất nhiều vào từng hệ quản trị: MongoDB hỗ trợ cập nhật nguyên tử có điều kiện trên tài liệu; Redis có các lệnh nguyên tử theo khóa; Cassandra có *lightweight transaction* (LWT) dựa trên điều kiện; Neo4j diễn đạt các đường đi và quan hệ bằng Cypher.

Nếu ép các khả năng này vào một giao diện CRUD chung, mã ứng dụng dễ mất đi ý nghĩa của điều kiện ghi, mức nhất quán hoặc cấu trúc truy vấn đồ thị. Nguyên tắc của chương **Kiến trúc tích hợp** là: **trừu tượng hóa nhu cầu nghiệp vụ và ranh giới phụ thuộc, đồng thời giữ tường minh những ngữ nghĩa đặc thù mà nghiệp vụ thực sự cần**.

Bài học thuộc module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`: tìm hiểu cách ứng dụng Java chọn driver, đọc/ghi MongoDB, Redis, Cassandra, Neo4j và đánh giá chỉ mục, nhất quán, giao dịch, mở rộng, xử lý lỗi. Các ví dụ tập trung vào quyết định kiến trúc tích hợp, không thay thế tài liệu cấu hình chi tiết của từng driver.

## 1. Vì sao giao diện CRUD chung có thể làm mất thông tin?

Giả sử một ứng dụng có hợp đồng sau:

```java
interface GenericRepository<T, ID> {
    T findById(ID id);
    void save(T value);
    void deleteById(ID id);
}
```

Hợp đồng này có thể hữu ích cho các thao tác đơn giản, nhưng không nói rõ:

- `save` có được phép **ghi đè cập nhật đồng thời** hay phải từ chối khi `version` thay đổi?
- Ghi có yêu cầu **chỉ tạo khi khóa chưa tồn tại** không? Điều kiện được kiểm tra cùng lúc với ghi hay chỉ kiểm tra trước ở Java?
- API cần duyệt đường quan hệ độ dài 2 hoặc 3 trong graph, lọc theo hướng cạnh và loại cạnh, hay chỉ tìm bản ghi theo ID?
- Lỗi timeout có nghĩa là chắc chắn chưa ghi hay **kết quả ghi chưa xác định**?
- Dữ liệu trả về từ replica có thể cũ đến đâu? Việc chọn mức nhất quán thuộc nơi nào?

Với nhiều luồng xử lý đồng thời, cách viết sau có một khoảng trống nguy hiểm:

```java
Order order = repository.findById("o1001");
if (order.status().equals("PAID")) {
    repository.save(order.withStatus("CONFIRMED"));
}
```

Giữa `findById` và `save`, một luồng khác có thể đã hủy hoặc sửa đơn hàng. Kiểm tra điều kiện trong Java **không tương đương** với thao tác cập nhật có điều kiện tại cơ sở dữ liệu. Với graph, việc đọc mọi node rồi tự nối trong Java cũng không tương đương với một truy vấn quan hệ được tối ưu tại Neo4j.

Mục tiêu vì vậy không phải tạo thật nhiều phương thức riêng cho mỗi driver, mà là đặt tên rõ những **khả năng ảnh hưởng đến tính đúng đắn và hiệu năng**.

## 2. Thiết kế ranh giới theo khả năng của nghiệp vụ

Một kiến trúc phù hợp có thể dùng *ports and adapters* (còn được gọi là hexagonal architecture): tầng use case biết mình cần thao tác gì; adapter biết diễn đạt thao tác đó bằng driver và ngữ nghĩa của kho dữ liệu.

```mermaid
flowchart TB
    API[REST / message consumer] --> UC[Application use cases]
    UC --> CW[ConditionalOrderWriter port]
    UC --> GR[FollowRecommendationReader port]
    UC --> ES[EventFeedReader port]
    UC --> CM[ClaimMarkerStore port]
    CW --> M[MongoDB adapter]
    GR --> N[Neo4j adapter]
    ES --> C[Cassandra adapter]
    CM --> R[Redis adapter]
    M --> MDB[(MongoDB)]
    N --> NDB[(Neo4j)]
    C --> CDB[(Cassandra)]
    R --> RDB[(Redis)]
```

Ví dụ hai cổng nghiệp vụ mang ý nghĩa khác nhau:

```java
enum WriteDecision {
    APPLIED, NOT_APPLIED
}

interface ConditionalOrderWriter {
    // Chỉ chuyển PAID -> CONFIRMED khi version còn như kỳ vọng.
    WriteDecision confirmIfVersion(String orderId, long expectedVersion);
}

record SuggestedUser(String userId, long mutualFollowees) {}

interface FollowRecommendationReader {
    // Gợi ý người được theo dõi qua hai bước, trừ người đã theo dõi.
    List<SuggestedUser> suggestSecondDegree(String userId, int limit);
}
```

`NOT_APPLIED` biểu thị điều kiện không thỏa, **không** đồng nghĩa với lỗi mất kết nối. Cổng có thể cần một trạng thái hoặc loại lỗi khác để phân biệt bản ghi không tồn tại với xung đột phiên bản; nếu adapter không thể phân biệt bằng một thao tác, đừng giả vờ rằng nó có thể. `SuggestedUser` chứa ngữ nghĩa của kết quả truy vấn graph thay vì trả ra `Node` hoặc `Record` của driver vào tầng nghiệp vụ.

| Nên che giấu trong adapter | Nên thể hiện rõ trong hợp đồng nghiệp vụ |
| --- | --- |
| Tạo client/session, tham số driver, tuần tự hóa BSON/row/record | Điều kiện thành công của thao tác và kết quả khi điều kiện không thỏa |
| Cú pháp MongoDB update, Redis command, CQL, Cypher | Mẫu truy cập: tạo nếu chưa có, cập nhật theo phiên bản, tìm quan hệ nhiều bước |
| Chuyển dữ liệu driver thành DTO/domain object | Độ mới dữ liệu, yêu cầu nguyên tử, thứ tự và giới hạn kết quả |
| Chi tiết timeout, điều kiện retry của driver | Cách ứng dụng xử lý xung đột, không xác định kết quả, trùng sự kiện |

Không nên trả `MongoCollection`, `CqlSession`, `RedisCommands` hay `org.neo4j.driver.Record` ra khỏi adapter nếu mục tiêu là tách biệt use case. Dù vậy, ở những đường đọc chuyên sâu cần câu lệnh đặc thù, cho phép adapter sở hữu chính câu lệnh đó là một **quyết định thiết kế hợp lý**; khả năng thay toàn bộ loại cơ sở dữ liệu bằng một cấu hình duy nhất không phải lúc nào cũng là mục tiêu thực tế.

## 3. Ghi có điều kiện: kiểm tra và cập nhật phải có cùng ranh giới nguyên tử

**Ghi có điều kiện (conditional write)** nghĩa là dữ liệu chỉ được tạo hoặc sửa khi điều kiện ở nơi lưu trữ thỏa mãn tại thời điểm thực hiện. Hai trường hợp thường gặp:

1. **Create-if-absent:** Chỉ tạo khóa hoặc bản ghi nếu chưa có. Dùng cho đăng ký một giá trị duy nhất hoặc một số dạng đánh dấu xử lý yêu cầu.
2. **Compare-and-set (CAS):** Chỉ ghi trạng thái mới nếu trạng thái hoặc `version` vẫn đúng với giá trị ứng dụng kỳ vọng. Dùng để ngăn ghi đè đồng thời.

Đặt điều kiện trong một thao tác được hệ quản trị bảo đảm là khác biệt cốt lõi so với kiểm tra trước ở ứng dụng:

```text
Lượt A: đọc version = 7                 Lượt B: đọc version = 7
Lượt A: nếu version = 7 thì ghi        Lượt B: nếu version = 7 thì ghi

Không có điều kiện tại kho lưu trữ: cả hai có thể ghi đè nhau.
Có CAS nguyên tử: chỉ một lượt có thể cập nhật từ version 7 lên 8.
```

Một kết quả `NOT_APPLIED` có thể là **tình huống nghiệp vụ bình thường**. Ngược lại, `TIMEOUT` hoặc mất kết nối đôi khi dẫn đến **kết quả không xác định**: yêu cầu có thể đã được xử lý nhưng phản hồi chưa tới Java. Hai trường hợp cần được phân biệt khi thiết kế retry.

### 3.1. MongoDB: cập nhật có điều kiện trên một tài liệu

Giả sử tài liệu `orders` có `{ _id: "o1001", status: "PAID", version: 7 }`. MongoDB cho phép đưa điều kiện vào chính bộ lọc của `updateOne`:

```javascript
db.orders.updateOne(
  { _id: "o1001", status: "PAID", version: 7 },
  {
    $set: { status: "CONFIRMED" },
    $inc: { version: 1 }
  }
);
```

Bộ lọc cùng phép cập nhật được xử lý nguyên tử **trong phạm vi một tài liệu**. Nếu không tài liệu nào khớp điều kiện, `matchedCount` bằng `0`; điều đó có thể vì ID không tồn tại, trạng thái đã đổi hoặc phiên bản đã đổi. Cần quyết định nghiệp vụ có phải đọc thêm để phân loại nguyên nhân hay trả kết quả chung cho xung đột và không tìm thấy.

Với **MongoDB Java Sync Driver**, một adapter có thể triển khai:

```java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

final class MongoConditionalOrderWriter implements ConditionalOrderWriter {
    private final MongoCollection<Document> orders;

    MongoConditionalOrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    @Override
    public WriteDecision confirmIfVersion(String id, long expectedVersion) {
        UpdateResult result = orders.updateOne(
            and(eq("_id", id), eq("status", "PAID"),
                eq("version", expectedVersion)),
            combine(set("status", "CONFIRMED"), inc("version", 1L))
        );
        return result.getMatchedCount() == 1
            ? WriteDecision.APPLIED
            : WriteDecision.NOT_APPLIED;
    }
}
```

Ở đây, lỗi mạng hoặc lỗi từ driver vẫn cần được xử lý theo loại lỗi; code minh họa **không** biến exception thành `NOT_APPLIED`. Khi nghiệp vụ cần lấy cả tài liệu sau cập nhật, có thể dùng `findOneAndUpdate` với bộ lọc phiên bản và `ReturnDocument.AFTER`. Khi cập nhật nhiều tài liệu cùng lúc, tính nguyên tử một tài liệu **không tự mở rộng** sang toàn bộ thao tác; cần đánh giá multi-document transaction hoặc mô hình phối hợp khác.

### 3.2. Redis: `SET NX` và các điều kiện trên khóa

Redis cung cấp những thao tác nguyên tử hữu ích cho điều kiện theo khóa. Ví dụ một yêu cầu cần đánh dấu đã được nhận trong một cửa sổ thời gian:

```text
SET request:checkout:idem-123 received NX EX 1800
```

`NX` chỉ đặt giá trị khi khóa chưa tồn tại; `EX 1800` đặt thời gian sống 1.800 giây trong cùng lệnh. Redis phản hồi thành công khi tạo mới hoặc trả kết quả không đặt được nếu khóa đã có. Cách này phù hợp để đánh dấu tạm thời, nhưng **không tự bảo đảm exactly-once cho toàn bộ nghiệp vụ**: khóa có thể hết hạn, bị loại bỏ theo cấu hình bộ nhớ, hoặc ghi chưa kịp nhân bản khi failover. Với thanh toán hoặc tạo đơn cần chống trùng bền vững, hãy dùng ràng buộc và bản ghi idempotency ở nguồn dữ liệu đủ tin cậy cho nghiệp vụ đó.

Khi cần kiểm tra `version` và cập nhật nhiều trường trong **cùng một Redis hash**, có thể dùng Lua script chạy nguyên tử trên một Redis instance:

```lua
-- KEYS[1] = order:o1001
-- ARGV = {expectedVersion, newVersion, newStatus}
local current = redis.call('HGET', KEYS[1], 'version')
if current ~= ARGV[1] then
    return 0
end
redis.call('HSET', KEYS[1],
    'version', ARGV[2], 'status', ARGV[3])
return 1
```

Ví dụ này yêu cầu giá trị phiên bản được lưu và truyền theo cùng định dạng chuỗi, và ứng dụng tính `newVersion` theo quy tắc hợp lệ. Redis cũng có cơ chế `WATCH`/`MULTI`/`EXEC` cho cập nhật lạc quan. Trong Redis Cluster, các script và thao tác trên nhiều khóa phải tuân thủ ràng buộc hash slot; không nên giấu ràng buộc ấy bên dưới một phương thức `save()` không có hợp đồng rõ.

Một khóa dùng làm **lock** cần xét thêm chủ sở hữu, thời gian hết hạn, giải phóng có kiểm tra token, lỗi kết nối và failover. `SET NX EX` là một primitive hữu ích nhưng không nên được trình bày như bảo đảm khóa phân tán tuyệt đối cho mọi trường hợp.

### 3.3. Cassandra: LWT cho điều kiện cần đồng thuận

Cassandra thường được thiết kế cho đường đọc/ghi theo **partition key** và khả năng mở rộng. Khi cần điều kiện như chỉ tạo nếu chưa có, có thể dùng *lightweight transaction* với `IF NOT EXISTS`:

```sql
CREATE TABLE user_email_claim (
    tenant_id text,
    email text,
    user_id text,
    PRIMARY KEY ((tenant_id, email))
);

INSERT INTO user_email_claim (tenant_id, email, user_id)
VALUES ('t1', 'an@example.test', 'u42')
IF NOT EXISTS;
```

Đặt cặp `(tenant_id, email)` làm partition key giúp áp dụng điều kiện lên **cùng khóa cần tranh chấp**: hai yêu cầu đăng ký cùng email trong cùng tenant không thể đều khẳng định đã tạo thành công theo điều kiện đó. Nếu hồ sơ người dùng cũng được lưu trong bảng khác, ghi thêm hồ sơ **không tự động thuộc cùng thao tác nguyên tử** của `INSERT ... IF NOT EXISTS`. Luồng nghiệp vụ phải xử lý việc cấp phát email thành công nhưng tạo hồ sơ thất bại, ví dụ bằng trạng thái trung gian và cơ chế đối soát.

Một ví dụ CAS trên bản ghi hiện có:

```sql
UPDATE user_email_claim
SET user_id = 'u43'
WHERE tenant_id = 't1' AND email = 'an@example.test'
IF user_id = 'u42';
```

**LWT** có chi phí điều phối/đồng thuận cao hơn ghi thông thường và phải được dùng có chọn lọc. Đừng thay mọi lệnh ghi bằng LWT chỉ để có cảm giác “an toàn hơn”. Cassandra cũng có **consistency level** cho đọc/ghi và **serial consistency** liên quan thao tác điều kiện; adapter cần cấu hình phù hợp với topology và yêu cầu nghiệp vụ, sau đó đo độ trễ và mức tranh chấp thực tế.

Ví dụ Java với **Apache Cassandra Java Driver 4.x**, giả sử `cqlSession` được khởi tạo và quản lý sẵn:

```java
PreparedStatement statement = cqlSession.prepare(
    "INSERT INTO user_email_claim (tenant_id, email, user_id) " +
    "VALUES (?, ?, ?) IF NOT EXISTS");

ResultSet result = cqlSession.execute(
    statement.bind("t1", "an@example.test", "u42"));
Row row = result.one();
boolean applied = row != null && row.getBoolean("[applied]");

// applied == false: khóa đã được một bản ghi khác sở hữu.
```

`[applied]` phản ánh kết quả điều kiện của câu lệnh trả về bình thường. Timeout hoặc lỗi kết nối phải được xử lý riêng; không được mặc định rằng LWT thất bại nếu chưa nhận được kết quả. Khi xây dựng API cấp phát tên/email duy nhất, nên chuẩn hóa đầu vào theo quy tắc nghiệp vụ và làm rõ phạm vi tenant để tránh hai giá trị “trông giống nhau” nhưng tạo hai khóa khác nhau.

## 4. Truy vấn đồ thị: giữ nguyên ý nghĩa cạnh, hướng và đường đi

Neo4j lưu **node**, **relationship** và **property**. Khả năng quan trọng không chỉ là tìm `User` theo ID, mà là diễn đạt cấu trúc kết nối: ai theo dõi ai, đi qua bao nhiêu bước, những loại cạnh nào được phép, đường đi nào phải loại trừ, và cách xếp hạng kết quả.

Giả sử dịch vụ mạng xã hội muốn gợi ý những người dùng nằm ở **bước thứ hai** trong quan hệ `FOLLOWS`, đồng thời loại người đã được theo dõi trực tiếp:

```cypher
MATCH (u:User {id: $userId})-[:FOLLOWS]->(mutual:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> u
  AND NOT EXISTS {
    MATCH (u)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.id AS userId,
       count(DISTINCT mutual) AS mutualFollowees
ORDER BY mutualFollowees DESC, userId ASC
LIMIT $limit;
```

Truy vấn nêu rõ:

- **Loại cạnh và hướng:** `FOLLOWS` là cạnh có hướng, không thay thế bằng một join tùy ý.
- **Độ dài đường đi:** hai cạnh liên tiếp từ người dùng gốc tới người được gợi ý.
- **Loại trừ:** không gợi ý chính người dùng đó hoặc người đã được theo dõi trực tiếp.
- **Điểm xếp hạng:** số người trung gian phân biệt cùng dẫn tới một ứng viên.
- **Giới hạn kết quả:** chỉ lấy số ứng viên đã yêu cầu; `limit` phải được phía Java kiểm tra để tránh tải quá lớn.

Trong hệ thống thật, nên tạo constraint hoặc index cho điểm bắt đầu:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;
```

Constraint giúp bảo đảm ID người dùng duy nhất và hỗ trợ tìm node đầu vào. Không phải mọi truy vấn graph đều nhanh vì có index: fan-out lớn ở người trung gian, đường đi dài hoặc nhiều kết quả trùng vẫn có thể tăng chi phí đáng kể. Dùng `EXPLAIN` (hoặc `PROFILE` có kiểm soát khi đo thực tế) và giới hạn chiều sâu, loại cạnh, số kết quả theo use case.

### 4.1. Đặt Cypher trong adapter, trả DTO cho use case

Ví dụ với **Neo4j Java Driver**, giả sử `driver` được quản lý bên ngoài adapter:

```java
record SuggestedUser(String userId, long mutualFollowees) {}

final class Neo4jFollowRecommendationReader
        implements FollowRecommendationReader {
    private final org.neo4j.driver.Driver driver;

    Neo4jFollowRecommendationReader(org.neo4j.driver.Driver driver) {
        this.driver = driver;
    }

    @Override
    public List<SuggestedUser> suggestSecondDegree(String userId, int limit) {
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
        String cypher = """
            MATCH (u:User {id: $userId})-[:FOLLOWS]->(m:User)
                  -[:FOLLOWS]->(v:User)
            WHERE v <> u AND NOT EXISTS {
              MATCH (u)-[:FOLLOWS]->(v)
            }
            RETURN v.id AS userId, count(DISTINCT m) AS mutualFollowees
            ORDER BY mutualFollowees DESC, userId ASC
            LIMIT $limit
            """;
        try (var session = driver.session()) {
            return session.executeRead(tx -> tx.run(
                cypher, java.util.Map.of("userId", userId, "limit", limit)
            ).list(record -> new SuggestedUser(
                record.get("userId").asString(),
                record.get("mutualFollowees").asLong()
            )));
        }
    }
}
```

Sử dụng **tham số Cypher** (`$userId`, `$limit`) thay vì ghép chuỗi từ dữ liệu người dùng. Callback `executeRead` thuộc managed transaction của driver, có thể được driver gọi lại khi retry lỗi tạm thời; vì vậy không đặt side effect bên ngoài Neo4j bên trong callback này. Mã cũng tiêu thụ kết quả trong phiên giao dịch trước khi đóng session, rồi trả về DTO độc lập với driver.

Không nên chuyển truy vấn trên thành `findAllUsers()` rồi duyệt danh sách ở Java. Cách đó vừa chuyển tải lượng dữ liệu lớn qua mạng, vừa làm mất khả năng tối ưu theo graph. Nếu sau này đổi graph database, **hợp đồng `suggestSecondDegree` vẫn có ý nghĩa nghiệp vụ**, còn adapter có thể cần một truy vấn đặc thù hoàn toàn khác.

## 5. Phân biệt hợp đồng nghiệp vụ với bảo đảm của từng kho dữ liệu

Một cổng Java trông giống nhau không bảo đảm các adapter có cùng mức nhất quán, hiệu năng và phạm vi nguyên tử. Thiết kế tích hợp phải định nghĩa **điều gì chắc chắn đúng**, **điều gì được phép trễ**, và **điều gì cần xử lý bằng quy trình nghiệp vụ**.

| Khả năng | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Ghi nguyên tử có điều kiện | Bộ lọc `updateOne`/`findOneAndUpdate` trong phạm vi một tài liệu | Lệnh nguyên tử theo khóa, Lua hoặc `WATCH` tùy trường hợp | LWT với điều kiện như `IF NOT EXISTS`, `IF column = ...` | Giao dịch và điều kiện dữ liệu biểu đạt trong Cypher; cần xét cạnh tranh khi xác lập uniqueness |
| Truy vấn chuyên sâu | Aggregation, index trên document | Key lookup và cấu trúc dữ liệu; khả năng tìm kiếm bổ sung tùy triển khai | Đường đọc theo partition/clustering key, thiết kế bảng theo truy vấn | Duyệt node/relationship, đường đi và mẫu Cypher |
| Tính nhất quán và replica | Write concern/read concern, topology replica set/sharding | Replication thường bất đồng bộ; failover và durability phụ thuộc cấu hình | Consistency level và serial consistency khi dùng LWT | Giao dịch, routing cluster, bookmarks khi cần bảo đảm thứ tự nhân quả |
| Điểm cần lưu ý về mở rộng | Tài liệu, shard key, index, multi-document transaction | Hash slot, hot key, TTL, memory/persistence | Partition nóng/lớn, fan-out và chi phí LWT | Fan-out, chiều sâu traversal, chỉ mục node đầu vào |

Ví dụ `updateIfVersion` có thể triển khai bằng MongoDB atomic document update hoặc Cassandra LWT, nhưng **không nên tuyên bố chúng tương đương hoàn toàn** về độ trễ, contention, phạm vi bảo đảm và cấu hình cần thiết. Tương tự, một API “tìm bạn của bạn” có thể dựng ở nhiều cơ sở dữ liệu, nhưng kết quả và hiệu năng có thể khác hẳn khi graph phát triển.

### 5.1. Không nhập nhằng giữa ba loại kết quả

| Tình huống | Cách hiểu | Hành động phù hợp |
| --- | --- | --- |
| **Điều kiện không thỏa** (`matchedCount=0`, LWT `[applied]=false`) | Hệ quản trị đã xử lý lệnh và từ chối ghi theo điều kiện | Trả `409 Conflict`, đọc lại trạng thái hoặc áp dụng quy tắc nghiệp vụ tùy API |
| **Lỗi tạm thời đã biết** (ví dụ node không sẵn sàng trước khi gửi lệnh) | Có thể thử lại khi thao tác an toàn và còn ngân sách thời gian | Retry giới hạn, backoff, quan sát các lỗi lặp |
| **Kết quả ghi chưa xác định** (timeout sau khi lệnh có thể đã tới server) | Không đủ thông tin để kết luận ghi thành công hay thất bại | Đọc/đối soát theo khóa và idempotency, tránh lặp side effect không an toàn |

Trong thực tế, driver không phải lúc nào cũng cho biết chính xác lệnh đã tới máy chủ hay chưa. Vì vậy cần đưa **kết quả chưa xác định** vào thiết kế thao tác quan trọng. Một conditional update có `version` thường làm lượt ghi lặp không ghi đè nếu phiên bản đã đổi, nhưng vẫn cần hiểu liệu **phản hồi nghiệp vụ** và các side effect theo sau có được xử lý một lần hay không.

## 6. Tích hợp nhiều kho dữ liệu: ai là nguồn chuẩn?

Một ứng dụng Java có thể lưu đơn hàng trong MongoDB, cache trạng thái trong Redis, lưu luồng sự kiện truy cập lớn trong Cassandra, và quản lý quan hệ người dùng trong Neo4j. Điều này có ích khi mỗi mô hình phục vụ một nhóm truy vấn rõ ràng, nhưng tạo ra vấn đề mới: **không có giao dịch nguyên tử chung mặc định giữa cả bốn hệ**.

Ví dụ use case xác nhận đơn:

```mermaid
sequenceDiagram
    participant U as Java service
    participant M as MongoDB (nguồn chuẩn)
    participant O as Outbox / Event worker
    participant R as Redis (cache)
    U->>M: confirmIfVersion(orderId, expectedVersion)
    alt điều kiện thỏa
        M-->>U: APPLIED
        U-->>U: Trả kết quả xác nhận theo hợp đồng API
        O->>M: Đọc sự kiện đã ghi bền vững
        O->>R: Làm mới hoặc xóa cache
    else điều kiện không thỏa
        M-->>U: NOT_APPLIED
        U-->>U: Trả xung đột / đọc lại trạng thái
    end
```

Sơ đồ chỉ có ý nghĩa khi sự kiện cho worker đọc được **được ghi bền vững và gắn với thay đổi trạng thái**. Không nên coi việc phát sự kiện sau khi `confirmIfVersion` trả thành công là tự động đáng tin cậy: Java có thể chết giữa thao tác ghi DB và gửi sự kiện. Một giải pháp là **transactional outbox**: ghi trạng thái và bản ghi outbox trong một giao dịch được MongoDB hỗ trợ (hoặc lưu một dấu hiệu/sự kiện ngay trong cùng tài liệu và có quy trình lấy ra), sau đó worker phân phối sự kiện với cơ chế retry. Nếu cần ghi nhiều tài liệu, phải xác định ranh giới và chi phí transaction phù hợp.

Consumer cập nhật cache, read model hoặc graph cần chịu được **giao trùng**, vì worker có thể gửi lại sau timeout. Thường áp dụng idempotency key/event ID và quy tắc xử lý một sự kiện nhiều lần có cùng kết quả; nếu cần trình tự theo thực thể, mang theo `version` hoặc số thứ tự để không dùng sự kiện cũ ghi đè sự kiện mới. Không thể chỉ gắn nhãn “eventual consistency” rồi bỏ qua cách đo và khắc phục sự lệch dữ liệu.

### 6.1. Các hợp đồng thời gian và độ mới nên ghi tường minh

Ví dụ lựa chọn có thể là:

- **Đường ghi đơn hàng:** xác nhận trên MongoDB theo điều kiện phiên bản, trả xung đột nếu dữ liệu đã thay đổi; read-after-write phải đi theo nguồn dữ liệu đáp ứng yêu cầu nghiệp vụ.
- **Đường đọc cache Redis:** được phép trả dữ liệu có TTL và có cache miss; sau mutation cần chính sách invalidation hoặc refresh.
- **Đường đọc sự kiện Cassandra:** API biết partition/time bucket cần đọc; mức consistency được chọn theo yêu cầu quan sát dữ liệu.
- **Đường gợi ý Neo4j:** có thể chấp nhận read model trễ cập nhật nếu hợp đồng sản phẩm cho phép; không dùng kết quả gợi ý làm kiểm tra quyền truy cập bắt buộc phải cập nhật tức thời.

Không giả định rằng replica đọc luôn mới nhất hay rằng một giao dịch của từng database kéo dài tự động qua Redis/MongoDB/Neo4j/Cassandra. Tầng ứng dụng cần diễn đạt độ mới và hành vi khi các hệ tạm thời không đồng bộ.

## 7. Định hình API Java theo khả năng, không theo tên driver

Một số cổng thường có giá trị trong thực tế:

| Cổng / phương thức nghiệp vụ | Bảo đảm mong muốn | Adapter có thể dùng |
| --- | --- | --- |
| `confirmIfVersion(orderId, expectedVersion)` | Chỉ chuyển trạng thái khi version khớp; phân biệt không áp dụng với lỗi hệ thống | MongoDB conditional update |
| `claimEmailIfAbsent(tenantId, email, userId)` | Không hai yêu cầu cùng cấp phát một email chuẩn hóa trong tenant | Cassandra LWT hoặc uniqueness constraint phù hợp ở nguồn chuẩn |
| `markRequestSeenIfAbsent(idempotencyKey, ttl)` | Đánh dấu trong cửa sổ TTL, trả biết key đã có | Redis `SET NX EX` (hợp đồng tạm thời) |
| `suggestSecondDegree(userId, limit)` | Duyệt cạnh có hướng hai bước, loại quan hệ đã có và xếp hạng | Neo4j Cypher |
| `activitiesForUserMonth(tenantId, userId, month, limit)` | Đọc giới hạn trong một partition, theo thứ tự thời gian | Cassandra CQL theo partition/clustering key |

Điều cần tránh là một cổng gọi là `atomicSave` rồi cho MongoDB, Redis và Cassandra tùy ý thực hiện các thao tác có mức bảo đảm khác nhau. Hãy mô tả tiền điều kiện, hậu điều kiện, ranh giới nguyên tử, kết quả điều kiện không thỏa, khả năng quan sát lỗi và giới hạn hiệu năng trong tài liệu cổng hoặc test hợp đồng.

Khi có nhiều adapter, có thể tổ chức code theo use case:

```text
application/
  ConfirmOrderUseCase.java
  SuggestFollowingUseCase.java
  ports/
    ConditionalOrderWriter.java
    FollowRecommendationReader.java
infrastructure/
  mongo/MongoConditionalOrderWriter.java
  neo4j/Neo4jFollowRecommendationReader.java
  redis/RedisClaimMarkerStore.java
  cassandra/CassandraEventFeedReader.java
```

Đây là ví dụ cấu trúc, không phải yêu cầu bắt buộc tạo bốn database cho một ứng dụng. Việc chọn ít công nghệ hơn thường giúp giảm chi phí tích hợp; chỉ thêm kho dữ liệu khi **mẫu truy cập, quy mô hoặc yêu cầu vận hành** biện minh được độ phức tạp.

## 8. Kiểm thử đúng những điều kiện có ý nghĩa

Một số giả định không được kiểm chứng bằng unit test thuần mock: cách server xử lý CAS, cạnh tranh đồng thời, retry driver, điều kiện hash slot của Redis Cluster, hoặc hành vi truy vấn Neo4j với đồ thị nhiều cạnh. Đối với lớp adapter, nên có **integration test** và một số **contract test** gắn với tiền/hậu điều kiện của cổng.

| Trường hợp kiểm thử | Kết quả mong đợi |
| --- | --- |
| Hai yêu cầu MongoDB cùng xác nhận version `7` | Chỉ một yêu cầu `APPLIED`; trạng thái và version cuối nhất quán |
| MongoDB document không có hoặc version sai | `NOT_APPLIED` hoặc kết quả rõ nghĩa hơn theo hợp đồng; không ghi đè |
| Hai yêu cầu Cassandra `INSERT ... IF NOT EXISTS` cùng một email chuẩn hóa | Chỉ một `[applied]=true` với điều kiện đang xét |
| Redis đánh dấu cùng một key trong cửa sổ TTL | Lần đầu tạo thành công, các lần tiếp theo không tạo lại cho tới khi hết hạn; kiểm tra riêng failure/failover nếu có yêu cầu cao |
| Neo4j gợi ý bậc hai | Không trả chính user, không trả người đã theo dõi, không trùng ứng viên; điểm dựa trên số người trung gian khác nhau |
| Neo4j node đầu vào có nhiều quan hệ | Kết quả đúng và độ trễ được đo; có index/constraint tìm điểm đầu, `limit` được giới hạn |
| Timeout trước/sau thao tác ghi | Use case không tự biến lỗi thành điều kiện không thỏa và không tạo side effect lặp thiếu kiểm soát |

Các công cụ quan sát hữu ích gồm: tỷ lệ `APPLIED/NOT_APPLIED`, số lần retry, timeout và kết quả chưa xác định; thời gian truy vấn theo từng operation; số hàng/tài liệu đọc và trả về; tốc độ tăng hot key/partition; thời gian đồng bộ outbox; độ trễ read model; và kế hoạch truy vấn MongoDB/Cassandra/Neo4j khi có tính năng tương ứng. Chỉ log ID nghiệp vụ và metadata cần thiết, tránh đưa mật khẩu, token hay dữ liệu nhạy cảm vào log.

## 9. Những lỗi thiết kế thường gặp

| Lỗi | Hệ quả | Cách sửa |
| --- | --- | --- |
| `findById` rồi `save` để kiểm tra điều kiện | Race condition, lost update | Dùng phép ghi có điều kiện do server bảo đảm |
| Giấu LWT/CAS sau `save()` trả `void` | Không biết điều kiện có được áp dụng | Trả `APPLIED/NOT_APPLIED`, giữ ngoại lệ lỗi hệ thống riêng |
| Xem `SET NX EX` là bảo đảm exactly-once vĩnh viễn | Trùng nghiệp vụ khi TTL hết hoặc failover | Xác định phạm vi TTL, dùng idempotency bền vững khi cần |
| Ép graph thành bảng quan hệ ID–ID rồi duyệt toàn bộ ở Java | Nhiều lượt mạng, mất lợi thế Cypher, khó giới hạn độ sâu | Đưa graph pattern và traversal vào Neo4j adapter |
| Trả thẳng record của driver về tầng nghiệp vụ | Use case phụ thuộc driver và cấu trúc truy vấn | Mapping sang kiểu dữ liệu nghiệp vụ tại adapter |
| Coi timeout là ghi thất bại chắc chắn | Retry tạo trùng hoặc side effect lặp | Trạng thái kết quả chưa xác định, idempotency và đối soát |
| Đồng bộ bốn database như một giao dịch duy nhất | Trạng thái lệch khi một bước lỗi | Xác định nguồn chuẩn, outbox/sự kiện, retry và bù trừ |
| Bỏ qua shard key, partition key và fan-out | Chi phí đọc tăng theo dữ liệu, query chậm | Xây mẫu truy cập và giới hạn từ đầu; đo truy vấn với dữ liệu đại diện |

## 10. Bài tập vận dụng

Xét một nền tảng học tập Java có các yêu cầu:

1. **Đăng ký khóa học:** Mỗi người học chỉ được đăng ký khóa học một lần; hai request có thể đến cùng lúc.
2. **Xác nhận hoàn thành:** Chuyển trạng thái bài học từ `IN_PROGRESS` sang `COMPLETED` nếu `version` chưa đổi; khi mất kết nối client có thể gửi lại.
3. **Đề xuất kết nối:** Gợi ý người học có hai bước liên hệ `FOLLOWS` và chưa được theo dõi trực tiếp.
4. **Danh sách hoạt động:** Lấy 20 hành động gần nhất của một người học trong một tháng.
5. **Hiển thị nhanh:** Cache tổng số bài hoàn thành và có thể chấp nhận trễ vài giây.

Hãy thiết kế **cổng Java**, **kho dữ liệu và primitive đặc thù** cho từng use case. Với từng thao tác ghi, ghi rõ điều kiện áp dụng, trường hợp không áp dụng, trường hợp kết quả chưa xác định và có cần idempotency không. Với truy vấn đọc, nêu khóa/điểm bắt đầu, điều kiện lọc, giới hạn số kết quả và yêu cầu độ mới.

**Gợi ý đối chiếu:** Có thể dùng khóa duy nhất `(userId, courseId)` và thao tác create-if-absent hoặc unique constraint để chống đăng ký trùng; dùng conditional update theo phiên bản trong MongoDB cho tiến độ; dùng Cypher hai bước trong Neo4j cho gợi ý; dùng bảng Cassandra theo `(userId, eventMonth)` cùng clustering key theo thời gian cho feed; dùng Redis cho bản tóm tắt cache có TTL/invalidation. Đây là **một phương án minh họa**: lựa chọn thực tế cần dựa vào công nghệ đã vận hành, phạm vi nhất quán và chi phí đồng bộ. Đặc biệt, một marker Redis có TTL không tự bảo đảm “đăng ký duy nhất mãi mãi”.

## 11. Ghi nhớ khi thiết kế tích hợp NoSQL

Ranh giới tốt giữa ứng dụng Java và cơ sở dữ liệu giúp **ẩn chi tiết kết nối và ánh xạ dữ liệu**, nhưng **giữ rõ điều kiện ghi, ranh giới nguyên tử, độ mới dữ liệu và kiểu truy vấn chuyên biệt**. Ghi có điều kiện của MongoDB, Redis, Cassandra và truy vấn quan hệ của Neo4j là những khả năng cần được bộc lộ thông qua cổng nghiệp vụ có tên và hợp đồng chính xác.

Trước khi thêm một lớp repository chung, hãy hỏi: *Nghiệp vụ cần bảo đảm điều gì, hệ quản trị thực hiện điều đó bằng primitive nào, và use case sẽ phản ứng ra sao khi điều kiện không thỏa hoặc kết quả chưa xác định?* Với cách đặt câu hỏi này, kiến trúc có thể thay đổi adapter và kiểm thử được hành vi mà không xóa nhòa các thế mạnh riêng của từng mô hình NoSQL.
