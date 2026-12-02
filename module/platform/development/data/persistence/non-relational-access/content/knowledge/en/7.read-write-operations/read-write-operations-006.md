# Thao tác nguyên tử như tăng số, thêm phần tử và ghi có điều kiện

## 1. Vấn đề cần giải quyết

Giả sử hai request Java cùng tăng lượt xem của một sản phẩm. Nếu mỗi request đọc giá trị hiện tại là 10, cộng 1 trong bộ nhớ rồi ghi lại 11, kết quả cuối cùng chỉ là 11 thay vì 12. Đây là **lost update**: cả hai request đều hoàn tất, nhưng một thay đổi đã bị ghi đè. Vấn đề tương tự xảy ra khi hai người cùng sửa đơn hàng, thêm nhãn vào tập hợp hoặc tạo tài nguyên với cùng một khóa.

Thao tác **nguyên tử (atomic operation)** làm cho một thay đổi hoặc một nhóm thay đổi được thực hiện như một đơn vị theo **phạm vi bảo đảm do kho dữ liệu định nghĩa**. Với các thao tác như tăng số, thêm phần tử và ghi có điều kiện, mục tiêu thường là đưa phép kiểm tra và thay đổi **vào cùng thao tác tại nơi lưu trữ**, giảm khoảng trống giữa đọc và ghi.

Bài thuộc chương **Thao tác đọc ghi** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Chúng ta khảo sát ứng dụng Java truy cập các mô hình **document, key–value, wide-column, graph**, tương ứng với MongoDB, Redis, Cassandra và Neo4j. Điểm chính là hiểu **ngữ nghĩa lệnh**, cách dùng driver/repository, ranh giới nhất quán và giao dịch, rồi quyết định chiến lược retry, xử lý lỗi và mở rộng.

Sau bài học, bạn có thể:

- Nhận diện khi nào chuỗi `read → calculate → write` gây race condition.
- Dùng đúng primitive **increment**, **add-to-collection**, **compare-and-set (CAS)**, **insert-if-absent** ở từng kho.
- Phân biệt **atomicity**, **isolation**, **durability**, **idempotency** và **tính nhất quán của bản sao**.
- Đọc kết quả của thao tác có điều kiện để xác định thành công, xung đột hoặc lỗi.
- Thiết kế đường ghi Java an toàn trước cạnh tranh, timeout, retry và sự kiện đến lặp.

## 2. “Nguyên tử” luôn có một ranh giới

### 2.1. Phân biệt các bảo đảm

| Khái niệm | Câu hỏi cần trả lời | Ví dụ |
|---|---|---|
| **Atomicity** | Tập thay đổi được áp dụng như một đơn vị trong phạm vi nào? | Tăng một trường của một MongoDB document |
| **Isolation** | Hai thao tác đồng thời có thể quan sát trạng thái của nhau thế nào? | Ghi có điều kiện bằng version khi nhiều người sửa đơn |
| **Durability** | Khi server xác nhận, dữ liệu chịu được những loại lỗi nào? | Write concern/replication/persistence theo cấu hình |
| **Consistency** | Khi đọc sau ghi từ node/replica nào, kết quả mới được nhìn thấy theo bảo đảm nào? | Cassandra consistency level hoặc MongoDB read concern |
| **Idempotency** | Thực hiện cùng một yêu cầu nhiều lần có tạo thêm tác dụng không? | Thêm một thành viên vào Set so với tăng counter |

Một câu như “Redis atomic” chưa đủ để khẳng định **hai database cùng cập nhật thành công**, **dữ liệu đã được lưu bền**, hoặc **client không thể thấy dữ liệu cũ**. Cần nêu lệnh cụ thể, key/document/partition/transaction mà lệnh tác động và cách ứng dụng đọc lại kết quả.

### 2.2. Race condition của phép đọc–sửa–ghi

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant DB as Database
    participant B as Request B
    A->>DB: GET counter
    DB-->>A: 10
    B->>DB: GET counter
    DB-->>B: 10
    A->>DB: SET counter = 11
    B->>DB: SET counter = 11
    Note over DB: Kết quả 11; một lần tăng bị mất
~~~

Thay vì tính giá trị mới ở Java, hãy gửi **lệnh tăng ở nơi lưu trữ** khi công nghệ hỗ trợ:

~~~text
Request A: INCREMENT counter by 1
Request B: INCREMENT counter by 1
Result: 12 (nếu cả hai lần tăng thực sự được áp dụng một lần)
~~~

Điều kiện trong ngoặc là rất quan trọng. Nếu request A bị timeout và ứng dụng **thử lại một phép tăng đã được server thực hiện**, giá trị có thể tăng thêm lần nữa. Atomicity không tự giải quyết bài toán gửi lệnh lặp.

## 3. Ba nhóm thao tác cần chọn đúng primitive

### 3.1. Tăng hoặc giảm số

Ví dụ: lượt xem, số lượng, bộ đếm sự kiện.

- **Sai khi có cạnh tranh:** `getCount() → count + 1 → save(count)` mà không có khóa hoặc điều kiện.
- **Thích hợp:** increment/decrement native, hoặc cập nhật có điều kiện dựa trên version khi kèm bất biến nghiệp vụ.
- **Cần làm rõ:** Có chấp nhận tăng hai lần nếu một message bị xử lý lặp không? Có được phép âm không? Có cần chính xác ngay sau ghi hay chấp nhận số liệu xấp xỉ?

Tăng lượt xem có thể cho phép thống kê gần đúng; trừ tồn kho hoặc ghi số dư lại thường cần điều kiện nghiệp vụ chặt chẽ hơn.

### 3.2. Thêm phần tử

Ví dụ: thêm nhãn, thêm người dùng vào tập quyền, thêm dòng hàng.

- **Danh sách (List):** cho phép trùng; thường cần duy trì thứ tự.
- **Tập hợp (Set):** có ngữ nghĩa không trùng; thao tác thêm cùng giá trị nhiều lần thường không đổi kết quả sau lần đầu.
- **Quan hệ đồ thị:** thêm một cạnh theo quy tắc danh tính nguồn–đích và loại quan hệ.

“Thêm phần tử là atomic” không có nghĩa là **đã bảo vệ mọi bất biến**, chẳng hạn số lượng tối đa 10 thành viên hoặc quyền được thêm thành viên. Nếu phải kiểm tra số lượng rồi mới thêm, hãy xét một lệnh/giao dịch có điều kiện bao phủ **cả kiểm tra lẫn thay đổi**.

### 3.3. Ghi có điều kiện

Các dạng phổ biến:

| Dạng | Điều kiện | Ý nghĩa |
|---|---|---|
| **Insert-if-absent** | Khóa/bản ghi chưa tồn tại | Tạo đúng một tài nguyên theo khóa duy nhất |
| **CAS theo version** | Version hiện tại bằng version mà client đọc | Ngăn ghi đè thay đổi của người khác |
| **Conditional state transition** | Trạng thái đang là `PENDING` | Chỉ chuyển sang `PAID` khi quy tắc cho phép |
| **Add-if-not-present** | Phần tử chưa thuộc Set | Bảo toàn tính không trùng trong phạm vi thao tác |
| **Conditional decrement** | Số lượng vẫn đủ để trừ | Không bán quá lượng tồn theo mô hình đã chọn |

Không nên đồng nhất `upsert` với `insert-if-absent`. Upsert có thể cập nhật bản ghi đã tồn tại; tạo mới chỉ một lần phải có **khóa/ràng buộc duy nhất và điều kiện phù hợp**.

## 4. MongoDB: phép thay đổi nguyên tử trong một document

MongoDB hỗ trợ cập nhật một document bằng các toán tử như `$inc`, `$addToSet`, `$push`, `$set` và các điều kiện lọc. Một thao tác cập nhật một document là nguyên tử trong phạm vi document đó. **Hai document khác nhau hoặc một document và Redis không được tự động gộp thành một transaction.**

### 4.1. `$inc`: tăng lượt xem

~~~javascript
db.product_stats.updateOne(
  { _id: "product-42" },
  { $inc: { viewCount: 1 } },
  { upsert: true }
)
~~~

Ở đây MongoDB thực hiện phép tăng trên server. Nếu document mới được tạo, `viewCount` nhận giá trị được tăng từ trạng thái chưa có trường theo ngữ nghĩa `$inc`; nếu trường hiện tại là `null` hoặc không có kiểu số phù hợp, lệnh có thể báo lỗi. Không cần đọc count ra Java trước khi ghi.

Với MongoDB Java Sync Driver:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.UpdateOptions;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.inc;

final class MongoViewCounter {
    private final MongoCollection<Document> counters;

    MongoViewCounter(MongoDatabase database) {
        this.counters = database.getCollection("product_stats");
    }

    void addView(String productId) {
        UpdateResult result = counters.updateOne(
            eq("_id", productId),
            inc("viewCount", 1L),
            new UpdateOptions().upsert(true)
        );
        // result cung cấp matchedCount, modifiedCount, upsertedId.
        // Không dùng modifiedCount để chứng minh request idempotent.
    }
}
~~~

`_id` được MongoDB bảo đảm duy nhất trong collection. Khi triển khai, client/driver thường được dùng chung qua dependency injection. Lệnh tăng vẫn **không idempotent**: nếu phía client không nhận được xác nhận, tự gửi lại có thể làm tăng hai lần.

### 4.2. `$addToSet` và `$push`: khác nhau về ngữ nghĩa

~~~javascript
// Thêm "vip" nếu giá trị này chưa có trong array.
db.customers.updateOne(
  { _id: "C-71" },
  { $addToSet: { tags: "vip" } }
)

// Thêm phần tử vào cuối array, kể cả khi có phần tử giống hệt.
db.customers.updateOne(
  { _id: "C-71" },
  { $push: { activityIds: "evt-201" } }
)
~~~

`$addToSet` so sánh **giá trị phần tử** theo ngữ nghĩa BSON của MongoDB; với subdocument, hai phần tử có cùng ID nghiệp vụ nhưng khác trường vẫn có thể không được coi là cùng một phần tử. Nếu cần duy nhất theo `lineId`, thiết kế khóa riêng hoặc cập nhật có điều kiện thích hợp, thay vì giả định `$addToSet` kiểm tra một trường con.

`$push` có thể thêm trùng, phù hợp lịch sử có quy tắc riêng hoặc danh sách có thứ tự. Nếu cần giới hạn danh sách, MongoDB hỗ trợ các modifier như `$each`, `$slice` trong ngữ cảnh tương ứng; song đừng dùng một array tăng vô hạn cho nhật ký sự kiện.

### 4.3. Compare-and-set bằng version

Giả sử đơn hàng `O-1024` có `version = 7`. Hai client cùng sửa trạng thái. Chỉ client đầu tiên thỏa điều kiện version 7 được ghi:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class MongoOrderWriter {
    private final MongoCollection<Document> orders;

    MongoOrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    boolean changeStatus(
        String orderId, long expectedVersion, String nextStatus
    ) {
        UpdateResult result = orders.updateOne(
            and(
                eq("_id", orderId),
                eq("version", expectedVersion)
            ),
            combine(
                set("status", nextStatus),
                inc("version", 1L)
            )
        );
        return result.getMatchedCount() == 1;
    }
}
~~~

Kết quả `false` có thể nghĩa là **không tìm thấy đơn** hoặc **version không còn khớp**. Nếu API cần phân biệt 404 và 409, nó có thể đọc lại nguồn và quyết định ở tầng application; giữa hai lần đọc tình trạng vẫn có thể thay đổi, nên mã thông báo phải phản ánh hợp đồng nghiệp vụ. Mọi đường ghi có thẩm quyền vào trường trạng thái phải tuân theo cơ chế version và kiểm tra chuyển trạng thái hợp lệ.

Với bất biến như “trừ tồn kho chỉ khi còn đủ”, có thể đưa điều kiện vào filter và giảm trong cùng lệnh:

~~~javascript
db.inventory.updateOne(
  { _id: "sku-42", available: { $gte: 2 } },
  { $inc: { available: -2 } }
)
~~~

Chỉ coi việc giữ `available >= 0` được bảo vệ bởi lệnh này nếu **mọi đường giảm/tăng liên quan** đều giữ bất biến tương ứng và không có thao tác ghi thay thế bỏ qua điều kiện. Đặt hàng xuyên nhiều SKU có thể cần transaction hoặc thiết kế giữ chỗ/phục hồi riêng.

### 4.4. Khi nào phải dùng transaction MongoDB?

Nếu cùng một lệnh nghiệp vụ phải thay đổi **nhiều document** một cách nguyên tử, cần cân nhắc transaction của MongoDB với topology và cấu hình hỗ trợ, quản lý session và retry đúng ngữ nghĩa. Transaction có chi phí và không gộp tự động các lệnh Redis, Cassandra hoặc Neo4j thành một giao dịch chung. Với việc phát sự kiện sau commit, một mẫu thường dùng là **transactional outbox** trong cùng nguồn.

## 5. Redis: lệnh đơn nguyên tử và điều kiện theo key

Redis có nhiều lệnh tương ứng trực tiếp với hành vi cần thiết. Trong một Redis instance, việc thực thi lệnh theo mô hình của Redis giúp lệnh đơn có tính nguyên tử theo ngữ nghĩa lệnh; với cluster, vị trí key và giới hạn multi-key phải được xét riêng. **Nguyên tử khi xử lý lệnh không đồng nghĩa với dữ liệu đã được xác nhận bền vững trên mọi replica.**

### 5.1. `INCR`, `INCRBY`, `DECRBY`

~~~text
INCR page:42:views
INCRBY inventory:sku-42:reserved 3
DECRBY inventory:sku-42:available 2
~~~

`INCR` có thể tạo key khi chưa tồn tại với giá trị xuất phát được coi là 0. Lệnh trả về giá trị mới; nếu dữ liệu hiện tại không phải số nguyên hợp lệ hoặc vượt giới hạn hỗ trợ, Redis báo lỗi. Đây vẫn là những lệnh **không idempotent** nếu bị gửi lặp.

Quan trọng: `DECRBY` không tự kiểm tra điều kiện “chỉ trừ khi còn đủ”. Muốn giữ tồn kho không âm phải dùng một thao tác/giao dịch có điều kiện, hoặc để kho dữ liệu có thẩm quyền khác thực hiện lệnh giữ chỗ.

### 5.2. `SADD`, `HSETNX`, `SET NX`

~~~text
# Set giữ phần tử không trùng.
SADD user:C-71:tags vip

# Thêm trường vào Hash nếu trường chưa tồn tại.
HSETNX customer:C-71:flags verified 1

# Tạo một key nếu chưa có; đặt thời gian sống 60 giây.
SET request-lock:resource-42 token-123 NX EX 60
~~~

`SADD` trả số phần tử **mới** được thêm. Thêm lại một thành viên đã có thường có hiệu ứng trạng thái giống lần đầu, khác `LPUSH` vốn có thể tạo phần tử trùng. `HSETNX` ghi một field nếu field đó chưa tồn tại; `SET NX` chỉ ghi key khi key chưa tồn tại.

**Lưu ý:** ví dụ `SET ... NX EX` là tạo key có điều kiện kèm TTL. Nếu dùng làm khóa phân tán, phải thiết kế token sở hữu và thao tác nhả khóa có kiểm tra token; chỉ `DEL` vô điều kiện có thể xóa khóa vừa được client khác lấy sau khi hết hạn. Cơ chế khóa này cũng không tự bảo đảm mọi bất biến nghiệp vụ trước lỗi mạng/timeout.

Ví dụ trong Java Lettuce, giả định connection đã được quản lý bên ngoài:

~~~java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

final class RedisAtomicCommands {
    private final RedisCommands<String, String> redis;

    RedisAtomicCommands(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    long incrementViews(String productId) {
        return redis.incr("product:" + productId + ":views");
    }

    boolean addTag(String userId, String tag) {
        return redis.sadd("user:" + userId + ":tags", tag) == 1L;
    }

    boolean claimTemporaryKey(String commandId) {
        String response = redis.set(
            "idem:" + commandId,
            "1",
            SetArgs.Builder.nx().ex(3600)
        );
        return "OK".equals(response);
    }
}
~~~

Trường hợp idempotency cần lưu ý: việc **claim key** ở Redis rồi cập nhật đơn hàng ở MongoDB vẫn là **hai thao tác trên hai nguồn**. Nếu ứng dụng chết sau khi claim nhưng trước khi ghi đơn, một lần retry bị từ chối dù nghiệp vụ chưa hoàn tất. Đối với nghiệp vụ quan trọng, lưu trạng thái idempotency cùng transaction của nguồn, hoặc thiết kế giao thức phục hồi rõ ràng.

### 5.3. Nhiều bước trong một key: dùng script hoặc transaction phù hợp

Để chuyển trạng thái chỉ khi `version` khớp trong cùng Redis Hash, có thể dùng một Lua script ngắn:

~~~lua
-- KEYS[1]: hash của đơn; ARGV[1]: expectedVersion
-- ARGV[2]: newVersion; ARGV[3]: newStatus
local version = redis.call('HGET', KEYS[1], 'version')
if version ~= ARGV[1] then
    return 0
end
redis.call('HSET', KEYS[1],
    'version', ARGV[2],
    'status', ARGV[3])
return 1
~~~

Script chạy theo ngữ nghĩa thực thi nguyên tử của Redis khi được thực hiện trên một Redis server, nên không có command của client khác chen vào giữa phép kiểm tra và cập nhật. Tuy vậy:

- Script phải **ngắn, có giới hạn tài nguyên**; script chạy lâu có thể chặn các lệnh khác.
- Cần kiểm tra tham số `newVersion` (ví dụ đúng bằng `expectedVersion + 1`) ở tầng nghiệp vụ hoặc ngay trong script để không nhận version tùy ý.
- Trong Redis Cluster, các key mà script truy cập cần thỏa ràng buộc hash slot/cross-slot của cluster.
- Script không gộp cập nhật Redis với transaction của MongoDB/Cassandra/Neo4j.
- `WATCH` + `MULTI`/`EXEC` là một lựa chọn khác cho cập nhật có điều kiện; ứng dụng phải xử lý trường hợp transaction bị hủy khi key đã bị thay đổi.

**Không gắn chữ “exactly-once” cho script.** Nếu client timeout sau khi server thực thi, chạy script lại vẫn có thể có tác dụng phụ nếu script không được thiết kế idempotent. Với ví dụ CAS theo version, lần chạy lại với expectedVersion cũ sẽ bị từ chối, nhưng client cần đọc trạng thái để phân biệt xung đột từ client khác và kết quả đã được áp dụng trước đó.

## 6. Cassandra: counter, collection và lightweight transaction

Cassandra ưu tiên mô hình dữ liệu theo partition key và truy vấn đã được biết trước. Các primitive dưới đây giải quyết **những loại bài toán khác nhau**, không nên coi `counter`, collection update và LWT là các thao tác có cùng bảo đảm.

### 6.1. Counter column: tăng không cần đọc trước

~~~sql
CREATE TABLE page_views (
    page_id text PRIMARY KEY,
    views counter
);

UPDATE page_views
SET views = views + 1
WHERE page_id = 'product-42';
~~~

`counter` là một kiểu cột đặc biệt để cộng/trừ giá trị đếm; table chứa counter không thể trộn counter với các cột dữ liệu thường ngoài khóa chính. Counter không có cùng cách ghi, xóa, TTL hoặc khả năng điều kiện như cột thường. **Không thể dùng LWT/CAS như một thao tác chuẩn trên counter** để kiểm tra một bất biến kinh doanh phức tạp.

Counter update **không idempotent**. Nếu Cassandra đã áp dụng phép tăng rồi kết nối lỗi trước khi client nhận phản hồi, retry có thể cộng thêm lần nữa. Với yêu cầu đếm chính xác một lần cho mỗi event, cân nhắc lưu event ID/ghi có điều kiện trong một mô hình phù hợp, rồi tạo thống kê từ tập sự kiện được kiểm soát; không chỉ dựa vào counter nhận retry tự động.

### 6.2. Thêm phần tử vào Set hoặc Map CQL

~~~sql
CREATE TABLE user_labels (
    user_id uuid PRIMARY KEY,
    labels set<text>,
    attributes map<text, text>
);

-- Giả định user_id là một UUID hợp lệ được truyền dưới dạng bind parameter.
UPDATE user_labels
SET labels = labels + {'vip'}
WHERE user_id = ?;

UPDATE user_labels
SET attributes['theme'] = 'dark'
WHERE user_id = ?;
~~~

Những lệnh trên diễn đạt cập nhật collection CQL. Set loại trùng **theo giá trị phần tử**, nhưng không có nghĩa mọi thao tác cập nhật kết hợp với một kiểm tra khác đều atomic theo mong đợi. Cassandra collection phù hợp cho tập hợp **nhỏ/có giới hạn**, không phải nhật ký sự kiện vô hạn; collection lớn gây áp lực lên partition, đọc/ghi, tombstone và compaction.

Với dữ liệu cần lịch sử theo thời gian, nên tạo **các hàng** có partition key/clustering key phục vụ truy vấn thay vì ghép mọi sự kiện vào một `list`.

### 6.3. Lightweight transaction (LWT) cho ghi có điều kiện

Cassandra hỗ trợ các câu lệnh có điều kiện như `IF NOT EXISTS` hoặc `IF version = ...`, thường được gọi là **lightweight transaction**. Các thao tác này dùng cơ chế phối hợp có điều kiện, tốn nhiều round trip và tài nguyên hơn ghi thông thường.

~~~sql
CREATE TABLE orders (
    order_id text PRIMARY KEY,
    version bigint,
    status text
);

INSERT INTO orders (order_id, version, status)
VALUES ('O-1024', 1, 'PENDING')
IF NOT EXISTS;

UPDATE orders
SET status = 'PAID', version = 2
WHERE order_id = 'O-1024'
IF version = 1;
~~~

Kết quả LWT chứa trạng thái **applied**; caller phải kiểm tra, không suy rằng “execute không ném exception” nghĩa là điều kiện đã thành công.

Ví dụ Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

final class CassandraOrderWriter {
    private final CqlSession session;
    private final PreparedStatement change;

    CassandraOrderWriter(CqlSession session) {
        this.session = session;
        this.change = session.prepare(
            "UPDATE orders SET status=?, version=? " +
            "WHERE order_id=? IF version=?"
        );
    }

    boolean changeStatus(
        String orderId, long expectedVersion, String nextStatus
    ) {
        Row result = session.execute(
            change.bind(
                nextStatus, expectedVersion + 1,
                orderId, expectedVersion
            )
        ).one();
        if (result == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return result.getBoolean("[applied]");
    }
}
~~~

Ví dụ giả định keyspace và schema đã được tạo, driver đã cấu hình consistency/serial consistency phù hợp và mọi lệnh thay đổi version tuân theo cùng quy tắc. LWT giúp giải quyết cạnh tranh trên điều kiện được chỉ định; nó **không biến Cassandra thành hệ thống transaction ACID tùy ý trên nhiều partition hoặc nhiều database**.

Khi có tranh chấp lớn trên cùng partition/key, LWT có thể tạo nghẽn. Cần đo độ trễ p95/p99 và tỷ lệ **not applied**, thay vì áp LWT cho mọi thao tác để “chắc chắn hơn”.

## 7. Neo4j: tăng property, thêm quan hệ và ghi trong transaction

Trong Neo4j, đơn vị dữ liệu là **node, relationship và property**. Các thay đổi được thực hiện trong ngữ cảnh **transaction của Neo4j**; hệ thống hỗ trợ ràng buộc/index để kiểm soát danh tính thực thể. Điều khác biệt là “thêm phần tử” thường mang nghĩa **tạo quan hệ**, thay vì thêm string vào array.

### 7.1. Tăng thuộc tính của node

~~~cypher
MATCH (p:Product {id: $productId})
SET p.views = coalesce(p.views, 0) + 1
RETURN p.views AS newViews;
~~~

Đây là cú pháp cập nhật giá trị property. Tuy nhiên, khi nhiều transaction cùng thực hiện phép **đọc property rồi tính rồi ghi**, phải hiểu khi nào Neo4j nhận write lock và liệu phép đọc có xảy ra trước lock hay không. **Không mặc định rằng biểu thức cộng trong `SET` tự loại mọi lost update khi contention cao**. Với counter cần chính xác, chọn chiến lược khóa/transaction phù hợp, có thể buộc lấy khóa ghi trước khi đọc giá trị, hoặc mô hình hóa các event với định danh duy nhất rồi tổng hợp theo ngữ nghĩa cần thiết. Kiểm thử cạnh tranh trên phiên bản Neo4j và kế hoạch truy vấn thực tế.

### 7.2. `MERGE` tạo quan hệ theo mẫu

~~~cypher
MATCH (u:User {id: $userId})
MATCH (t:Tag {name: $tagName})
MERGE (u)-[:HAS_TAG]->(t)
RETURN u.id AS userId, t.name AS tagName;
~~~

`MERGE` tìm hoặc tạo mẫu quan hệ đã nêu và là cách thường dùng khi muốn **tránh thêm cùng mẫu nhiều lần**. Nhưng đối với đồng thời cao, **phải thiết kế schema constraint cho danh tính node**, kiểm tra cách transaction khóa/đánh giá mẫu, và định nghĩa chính xác tính duy nhất mong muốn của relationship. `MERGE` không thay thế mọi ràng buộc duy nhất đa thuộc tính hoặc tránh được mọi race condition khi nhiều transaction tạo cả node và quan hệ.

Ví dụ ràng buộc khóa nghiệp vụ:

~~~cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

CREATE CONSTRAINT tag_name_unique IF NOT EXISTS
FOR (t:Tag) REQUIRE t.name IS UNIQUE;
~~~

Các ràng buộc là phần migration/schema setup, không chạy trong mỗi request. Nếu `User` hoặc `Tag` chưa tồn tại, ví dụ `MATCH` ở trên sẽ không tạo ra quan hệ; application cần quyết định có được tạo node hay phải trả 404.

### 7.3. Transaction của Neo4j và retry

Trong Java Neo4j Driver, có thể dùng managed transaction để thực thi nhóm lệnh thuộc cùng phạm vi database, đồng thời tận dụng xử lý retry cho **một số lỗi có thể phục hồi** của driver:

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.Values;

final class GraphTagWriter {
    private final Driver driver;

    GraphTagWriter(Driver driver) {
        this.driver = driver;
    }

    boolean attachTag(String userId, String tagName) {
        try (Session session = driver.session()) {
            return session.executeWrite(tx -> {
                var result = tx.run(
                    "MATCH (u:User {id: $userId}) " +
                    "MATCH (t:Tag {name: $tagName}) " +
                    "MERGE (u)-[:HAS_TAG]->(t) " +
                    "RETURN u.id AS id",
                    Values.parameters(
                        "userId", userId,
                        "tagName", tagName
                    )
                );
                return result.hasNext();
            });
        }
    }
}
~~~

Mẫu dùng API driver hiện đại có `executeWrite`; xác nhận đúng phiên bản driver khi tích hợp. Transaction callback có thể được chạy lại khi xảy ra lỗi retryable. **Không đặt tác dụng phụ ngoài Neo4j (gửi email, chuyển tiền, publish message trực tiếp) trong callback** nếu nó không có idempotency, vì callback được thử lại có thể tạo tác dụng lặp.

## 8. So sánh nhanh các thao tác theo mô hình lưu trữ

| Ý định nghiệp vụ | MongoDB (document) | Redis (key–value) | Cassandra (wide-column) | Neo4j (graph) |
|---|---|---|---|---|
| Tăng số | `$inc` trên một document | `INCR`/`INCRBY` | Counter column `views = views + 1` | Cập nhật property trong transaction với chiến lược khóa khi tranh chấp |
| Thêm một giá trị không trùng | `$addToSet` trên array | `SADD` | Thêm vào `set<...>` có giới hạn | `MERGE` quan hệ theo mẫu và ràng buộc danh tính |
| Thêm giá trị có thể trùng | `$push` | `LPUSH`/`RPUSH` | List CQL khi phù hợp, thường không cho dữ liệu vô hạn | Tạo node/relationship có identity riêng |
| Ghi nếu chưa tồn tại | Unique index + insert, hoặc filter/upsert phù hợp | `SET NX`, `HSETNX` | `INSERT ... IF NOT EXISTS` | Constraint và `MERGE`/transaction đúng mô hình |
| Ghi theo expected version | Filter `version` + update một document | Script hoặc `WATCH`/`MULTI` trong phạm vi phù hợp | `UPDATE ... IF version = ...` (LWT) | Transaction với chiến lược khóa/kiểm tra version phù hợp |
| Phạm vi nguyên tử phổ biến | Một document; multi-document transaction khi cấu hình hỗ trợ | Một lệnh; script/transaction theo giới hạn Redis | Theo semantics của thao tác/partition/LWT | Transaction trong database Neo4j |

Đây là **bản đồ API**, không phải cam kết bốn sản phẩm có cùng tính nhất quán hoặc hiệu năng. Khi chuyển một adapter giữa các kho, phải kiểm tra lại mọi bất biến, kết quả lỗi và hành vi retry.

## 9. Thiết kế Java: port diễn đạt ý định, adapter chọn primitive

Không nên để controller tự làm `find → sửa field → save` nếu invariant phụ thuộc cạnh tranh ghi. Port nên thể hiện **ý định nghiệp vụ** và kết quả rõ ràng:

~~~java
import java.util.Optional;

record OrderSnapshot(String orderId, String status, long version) {}

enum ConditionalWriteResult {
    APPLIED, CONFLICT, NOT_FOUND
}

interface OrderStore {
    Optional<OrderSnapshot> findById(String orderId);

    ConditionalWriteResult changeStatus(
        String orderId,
        long expectedVersion,
        String nextStatus
    );
}

interface UserTags {
    // true nếu thành viên mới được thêm; false nếu đã tồn tại.
    boolean addTag(String userId, String tag);
}

interface ViewCounter {
    // Một event có thể đến lặp; cần hợp đồng riêng nếu muốn exactly-once.
    void increment(String productId);
}
~~~

`APPLIED` là kết quả lệnh có điều kiện được database xác nhận, `CONFLICT` cho biết điều kiện/version không thỏa, còn `NOT_FOUND` cần được xác định bằng phương pháp phù hợp. Ví dụ MongoDB chỉ trả `matchedCount=0` cho cả không tồn tại và xung đột; adapter hoặc application phải phân biệt nếu API yêu cầu. Không sửa domain object trong Java rồi nghĩ rằng repository tự biết điều kiện version.

### 9.1. Mapping lỗi có ngữ nghĩa

| Kết quả từ adapter | Ý nghĩa cho use case | Phản hồi API có thể chọn |
|---|---|---|
| Cập nhật có điều kiện thành công | Thay đổi đã được xác nhận theo write policy | 200/204 và version mới |
| Không có bản ghi | Đối tượng không tồn tại | 404 |
| Không khớp version/trạng thái | Đã bị thay đổi hoặc không đủ điều kiện | 409/412 tùy hợp đồng |
| Timeout/mất kết nối | Chưa chắc lệnh ghi đã hay chưa được áp dụng | Thông báo trạng thái không chắc chắn, tra cứu theo command ID khi có |
| Dữ liệu sai kiểu hoặc vượt giới hạn | Không đáp ứng điều kiện dữ liệu | Lỗi nghiệp vụ hoặc lỗi dữ liệu tùy nguồn |
| Hệ lưu trữ quá tải | Không đáp ứng được tải | 429/503 hoặc cơ chế điều tiết theo chính sách |

Việc ánh xạ lỗi cần tách **điều kiện không áp dụng được** khỏi **sự cố truy cập**; trả `false` cho mọi exception sẽ khiến API báo “trùng dữ liệu” thay cho lỗi mạng và che khuất sự cố.

## 10. Atomicity không bảo đảm idempotency

### 10.1. Khi một lệnh thành công nhưng client nhận timeout

~~~mermaid
sequenceDiagram
    participant API as Java API
    participant DB as Database
    API->>DB: INCR counter
    DB->>DB: counter 20 -> 21
    DB--xAPI: Response bị mất / timeout
    Note over API: Client chưa biết lệnh đã áp dụng
    API->>DB: Retry INCR counter
    DB->>DB: counter 21 -> 22
    DB-->>API: 22
~~~

Hai lệnh `INCR` đều nguyên tử; sự kiện nghiệp vụ ban đầu lại bị tính **hai lần**. Vì vậy phải tách:

- **Atomicity:** từng lệnh không bị thực thi dở dang trong phạm vi bảo đảm.
- **Idempotency:** nhận cùng command/event ID nhiều lần vẫn chỉ thực hiện tác dụng nghiệp vụ được phép.
- **Delivery semantics:** message có thể được gửi ít nhất một lần hoặc lặp; network timeout có thể che mất kết quả.

### 10.2. Chọn idempotency theo nghiệp vụ

| Trường hợp | Cách tiếp cận |
|---|---|
| Thêm nhãn vào Set | `SADD`/`$addToSet` phù hợp nếu cùng giá trị được coi là trùng |
| Ghi trạng thái theo version | CAS ngăn ghi lại với expectedVersion cũ; vẫn cần phân biệt “đã áp dụng” với “có người khác sửa” |
| Tạo đơn với request ID | Dùng khóa duy nhất hoặc bảng/collection idempotency gắn với transaction nguồn |
| Tính tiền hoặc ghi sổ | Command ID và hệ thống có thẩm quyền bảo đảm xử lý đúng một lần theo quy tắc nghiệp vụ |
| Ghi log sự kiện | Event ID duy nhất; insert-if-absent/dedup trước phép cộng dồn |

Với MongoDB, có thể lưu command ID có unique index trong **cùng transaction nguồn** với thay đổi nghiệp vụ và outbox khi cần. Với Cassandra, điều kiện `IF NOT EXISTS` cho một event ID có thể giúp ngăn tạo bản ghi lặp, nhưng cập nhật một bộ đếm ở partition khác lại không tự được gộp vào cùng transaction ACID. Với Redis, script có thể phối hợp dedup + thay đổi **trong cùng phạm vi Redis** nếu mọi key phù hợp. Với Neo4j, dùng constraint và transaction cho những node/relationship liên quan.

Không nên coi kết quả “lỗi timeout” là chứng cứ “chưa ghi” rồi retry vô hạn.

## 11. Khi thao tác phải bao phủ nhiều đối tượng hoặc nhiều kho

Một thao tác kinh doanh như “đặt đơn, trừ tồn kho, ghi sự kiện, cập nhật cache” thường vượt quá một document/key/partition. Các hệ thống cần định nghĩa **nguồn có thẩm quyền** và cơ chế phối hợp.

~~~mermaid
flowchart LR
    A["Java application: đặt đơn"] --> B["Nguồn có thẩm quyền"]
    B --> C["Commit thay đổi + outbox trong cùng phạm vi transaction"]
    C --> D["Relay / event broker"]
    D --> E["Redis cache / read model"]
    D --> F["Cassandra timeline"]
    D --> G["Neo4j projection"]
~~~

Khi nguồn và outbox dùng một transaction phù hợp, ứng dụng không làm mất **ý định phát sự kiện** sau commit nguồn. Consumer phải xử lý thông điệp lặp, sai thứ tự và sự cố mạng; projection thường **theo kịp sau**, không được mặc định có cùng tính nhất quán tức thời như nguồn.

Một số lựa chọn:

1. **Một nguồn, một transaction:** khi tất cả bất biến có thể nằm trong cùng database/phạm vi transaction, ưu tiên cách trực tiếp và dễ hiểu.
2. **Outbox + đồng bộ bất đồng bộ:** khi bản sao chỉ phục vụ đọc hoặc có thể chấp nhận độ trễ; theo dõi lag và reconciliation.
3. **Saga/compensation:** khi nhiều dịch vụ có quyền sở hữu độc lập phải phối hợp, thiết kế từng bước và hành động bù theo nghiệp vụ.
4. **Tránh dual write không kiểm soát:** gọi MongoDB rồi Redis trong một hàm không tạo nguyên tử xuyên hai hệ.

Đừng dùng distributed lock như một cách thay thế tự động cho ràng buộc nguồn: lock có thể hết hạn, client chết và cơ chế fencing/token vẫn cần được thiết kế; dữ liệu nguồn phải bảo vệ bất biến ngay cả khi các đường gọi gặp lỗi.

## 12. Hiệu năng, chỉ mục và tranh chấp khi dùng thao tác nguyên tử

Nguyên tử là tiêu chí **tính đúng**, nhưng mỗi lựa chọn cũng có chi phí.

| Yếu tố | Điều phải đo hoặc thiết kế |
|---|---|
| **Hot key/document/partition** | Nhiều request tăng cùng một key tạo tranh chấp, nghẽn hoặc giới hạn thông lượng |
| **Index và điều kiện CAS** | Đường truy vấn có dùng khóa/index phù hợp không? MongoDB filter theo `_id` + `version` thường cần kiểm chứng kế hoạch thực thi |
| **LWT contention** | Tỷ lệ `[applied]=false`, latency, số round trip và retry Cassandra |
| **Redis script duration** | Script dài làm tăng độ trễ những lệnh khác trên node; theo dõi slowlog/latency |
| **Neo4j lock waits/deadlocks** | Giao dịch nhiều node/cạnh cần thứ tự thao tác nhất quán khi phù hợp |
| **Write amplification** | Cập nhật index, replication, outbox và projection làm tăng công việc |
| **Connection pool và timeout** | Nhiều thao tác chờ pool có thể làm p99 tăng dù lệnh server nhanh |

**Ví dụ sharding counter:** nếu một key lượt xem bị cập nhật quá nhiều, có thể phân tán qua nhiều bucket rồi cộng khi đọc. Cách này đổi tính đơn giản và độ mới của kết quả lấy hiệu năng; việc tổng hợp và xử lý duplicate event cần được định nghĩa. Không áp dụng cho số dư tài chính hoặc tồn kho cần quyết định ngay nếu chưa chứng minh được bất biến.

Với ghi có điều kiện, **retry xung đột** phải có giới hạn và chiến lược giải quyết: đọc trạng thái mới, đánh giá lại luật nghiệp vụ rồi thử với version mới nếu phù hợp. Retry liên tục một version cũ chỉ làm tăng tải.

## 13. Quan sát và kiểm thử cạnh tranh

### 13.1. Các chỉ số cần theo dõi

- **Thời gian hoàn tất p50/p95/p99** của increment, add, conditional update trong phạm vi repository/API.
- **Tỷ lệ conditional write không áp dụng** do version/state không khớp.
- **Timeout, retry, duplicate command/event, unknown outcome** và số yêu cầu không được xác nhận.
- **Lock wait/transaction retry/deadlock**, pool acquisition và hàng đợi.
- **Số bản ghi hoặc phần tử tăng trưởng** trong array, set, partition và graph.
- **Tình trạng lệch giữa nguồn có thẩm quyền và read model** nếu có đồng bộ nhiều kho.

Khi gắn metric tag, chỉ dùng giá trị hữu hạn như `operation`, `database`, `outcome`; không đưa `orderId`, `userId` hoặc key động vào tag vì gây cardinality lớn và có thể lộ dữ liệu.

### 13.2. Kịch bản kiểm tra có giá trị

Một bộ kiểm tra tốt không chỉ gọi một lệnh rồi xem kết quả:

1. **Hai writer đồng thời:** cả hai cùng đọc version 5; chỉ một conditional update được áp dụng nếu bất biến yêu cầu CAS.
2. **100 writer tăng counter:** khi mỗi lệnh được gửi chính xác một lần và tất cả được xác nhận, kết quả phải phản ánh đủ số lần tăng trong phạm vi bảo đảm; thêm tình huống timeout để kiểm tra unknown outcome.
3. **Thêm lặp:** hai request thêm cùng nhãn; Set chỉ lưu một thành viên; List theo thiết kế có thể lưu hai.
4. **Ghi sai điều kiện:** không đủ tồn kho/không đúng trạng thái không được làm thay đổi bản ghi.
5. **Mất phản hồi:** server đã ghi nhưng response thất lạc; ứng dụng không được tự cho rằng ghi thất bại.
6. **Lỗi từng bước xuyên kho:** nguồn commit nhưng cache/broker không có; phải có cách phát hiện, đồng bộ lại và khắc phục.
7. **Tải hot key:** đo p99, tranh chấp và năng lực bền vững; kiểm tra cơ chế điều tiết khi vượt tải.

Điều kiện test cần gắn với consistency/write concern, topology và driver đang dùng; kết quả của thử nghiệm một node không tự phản ánh mọi kịch bản cluster failover.

## 14. Bài tập thực hành

**Bối cảnh:** ứng dụng Java quản lý đơn hàng và chương trình tích điểm. MongoDB lưu đơn và tồn kho nguồn, Redis lưu nhãn hội viên và một cache lượt xem, Cassandra giữ lịch sử hành vi, Neo4j biểu diễn quan hệ người dùng–sản phẩm. Trong một giờ cao điểm có nhiều thao tác đồng thời và đôi khi timeout.

Hãy giải quyết:

1. Hai người cùng mua SKU có `available=1`, mỗi người yêu cầu mua 1. Viết thao tác MongoDB chỉ giảm số lượng nếu còn đủ; chỉ ra cách phát hiện request bị từ chối.
2. Hai client cùng đọc đơn có `version=12` rồi sửa `status`. Viết filter/update CAS, mô tả kết quả khi một lệnh thắng.
3. Dùng Redis `SADD` để thêm nhãn `vip`; giải thích vì sao `LPUSH` không bảo đảm cùng ngữ nghĩa.
4. Với số lượt xem bị timeout ngay sau `INCR`, giải thích nguy cơ retry và đề xuất cách chống đếm trùng khi cần chính xác theo `eventId`.
5. Trong Cassandra, phân biệt `UPDATE ... SET counter = counter + 1` với `UPDATE ... IF version = ...`; khi nào LWT có chi phí không cần thiết?
6. Trong Neo4j, thêm quan hệ `(:User)-[:FOLLOWS]->(:User)`; đề xuất constraint, cách xử lý khi node không tồn tại và kiểm thử concurrency.
7. Lập bảng lỗi/độ trễ cho trường hợp nguồn MongoDB commit thành công nhưng Redis projection chưa được cập nhật.

**Gợi ý giải thích:**

- Tồn kho có thể dùng `updateOne({_id: sku, available: {$gte: 1}}, {$inc: {available: -1}})` và kiểm tra `matchedCount`; nếu cần trừ nhiều SKU cùng lúc, xem xét transaction/giữ chỗ theo nghiệp vụ.
- CAS kiểm tra cả `_id` và `version=12`, trong cùng lệnh `$set` trạng thái và `$inc` version; writer còn lại nhận `matchedCount=0`.
- `SADD` biểu diễn Set không trùng, còn `LPUSH` thêm phần tử mới vào List. Lệnh tăng count không idempotent khi bị gửi lại.
- Counter Cassandra thích hợp cho cập nhật đếm theo mô hình hỗ trợ nhưng không kết hợp trực tiếp CAS như cột thông thường; LWT dùng cho điều kiện phiên bản, có chi phí phối hợp.
- Neo4j dùng `MATCH` node có constraint danh tính và `MERGE` relation khi phù hợp; chạy kiểm tra cạnh tranh và không coi tên `MERGE` là bảo đảm cho mọi dữ liệu chưa có constraint.
- Cache Redis là bản sao phục vụ đọc. Cập nhật nguồn có thẩm quyền rồi dùng outbox/consumer để cập nhật hoặc vô hiệu hóa cache; API phải công bố mức độ mới của dữ liệu.

## 15. Checklist trước khi chọn thao tác

| Câu hỏi | Cần xác định |
|---|---|
| Đang bảo vệ bất biến nào? | Không mất increment, không trùng tag, không âm tồn kho, không ghi đè version |
| Phạm vi nguyên tử là gì? | Một field/document/key/partition hay toàn transaction? |
| Lệnh có idempotent không? | Nếu timeout rồi retry, kết quả có bị thay đổi thêm? |
| Khi điều kiện không thỏa, driver trả gì? | Matched count, boolean, `[applied]`, exception hay record hiện tại |
| Có nhiều writer đồng thời không? | Có cần CAS, lock, constraint hoặc xử lý contention? |
| Bảo đảm độ bền và đọc lại là gì? | Write concern, consistency level, replication, replica lag |
| Có nhiều nguồn dữ liệu không? | Nơi có thẩm quyền, outbox, projection và cách đối soát |
| Khi tải lớn, nút thắt ở đâu? | Hot key, lock, partition, connection pool, p99, retry |

## 16. Ghi nhớ

**Tăng số, thêm phần tử và ghi có điều kiện** chỉ giải quyết đúng bài toán khi chọn primitive có ngữ nghĩa phù hợp và hiểu phạm vi nguyên tử của nó. Trong MongoDB, dùng `$inc`, `$addToSet` và filter theo version trên một document; trong Redis, dùng `INCR`, `SADD`, `SET NX` và script/transaction khi cần; trong Cassandra, phân biệt counter, collection update và LWT; trong Neo4j, kết hợp transaction, constraint, quan hệ và kiểm soát tranh chấp.

Trong ứng dụng Java, hãy đưa điều kiện vào adapter/driver và biểu diễn rõ kết quả cho use case. Sau đó kiểm tra **idempotency, timeout không rõ kết quả, nhất quán, độ bền, dữ liệu xuyên kho và khả năng mở rộng**. Atomicity của một lệnh là công cụ thiết yếu, nhưng tính đúng của cả nghiệp vụ phụ thuộc vào cách mọi đường ghi phối hợp với nhau.
