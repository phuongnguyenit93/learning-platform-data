# Lỗi không tìm thấy, trùng khóa và điều kiện cập nhật không đạt

## 1. Một kết quả “không thành công” có thể mang ba ý nghĩa hoàn toàn khác nhau

Trong ứng dụng Java, ba tình huống sau thường cùng xuất hiện ở lớp repository nhưng **không nên được xử lý giống nhau**:

1. Người dùng yêu cầu xem đơn `O-42`, song kho dữ liệu được truy vấn **không tìm thấy** bản ghi.
2. Người dùng tạo đơn với `orderId=O-42`, trong khi khóa định danh đó **đã tồn tại** hoặc vi phạm một ràng buộc duy nhất.
3. Người dùng muốn đổi trạng thái đơn từ `PENDING` sang `PAID`, nhưng điều kiện `status=PENDING AND version=7` **không còn đúng** tại thời điểm thực hiện cập nhật.

Ngoài ba kết quả nghiệp vụ này, còn có các lỗi khác: mất kết nối, timeout, sai quyền, sai schema, quá tải, transaction bị hủy. Nếu gom tất cả vào `null`, `false`, `Optional.empty()` hoặc HTTP 500, ứng dụng sẽ khó phân biệt “yêu cầu hợp lệ nhưng không đạt điều kiện” với “hệ thống chưa biết lệnh đã được thực hiện hay chưa”.

Bài thuộc chương **Xử lý lỗi** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Nội dung đặt trong bối cảnh Java truy cập bốn kiểu kho NoSQL: **MongoDB (document), Redis (key–value), Cassandra (wide-column) và Neo4j (graph)**. Chúng ta sẽ phân tích ý nghĩa kết quả từ driver, điều kiện cập nhật nguyên tử, chỉ mục/ràng buộc duy nhất, nhất quán phân tán, giao dịch và cách ánh xạ lỗi lên application/API.

Sau bài học, bạn có thể:

- Phân biệt **NOT_FOUND**, **DUPLICATE_KEY**, **CONDITION_NOT_MET** và **UNKNOWN_OUTCOME** trong từng luồng đọc/ghi.
- Giải thích vì sao `matchedCount=0`, `SET NX` thất bại hay Cassandra `[applied]=false` không nhất thiết là exception kỹ thuật.
- Dùng đúng primitive của MongoDB, Redis, Cassandra, Neo4j để **không tạo race condition do kiểm tra trước rồi mới ghi**.
- Thiết kế kết quả port/repository Java, chuyển thành HTTP status hoặc sự kiện nghiệp vụ đúng ngữ nghĩa.
- Kiểm thử concurrent writers, retry sau timeout, dữ liệu replica/cache chưa đồng bộ và lỗi ràng buộc dữ liệu.

## 2. Thiết lập hợp đồng lỗi trước khi chọn driver

### 2.1. Ma trận kết quả cốt lõi

| Kết quả | Tình huống điển hình | Có phải lỗi hạ tầng không? | Hướng phản hồi |
|---|---|---|---|
| **NOT_FOUND** | Đọc một ID không tồn tại ở nguồn có thẩm quyền | Thường không | Trả kết quả rỗng/404 theo hợp đồng |
| **DUPLICATE_KEY** | Insert vi phạm unique index/constraint | Thường là xung đột dữ liệu được dự kiến | Trả conflict hoặc kết quả idempotent nếu cùng command |
| **CONDITION_NOT_MET** | Version cũ, trạng thái không cho phép, số lượng không đủ | Không nhất thiết | Trả conflict/precondition failed/business rejection |
| **ALREADY_APPLIED** | Cùng idempotency key đã xử lý thành công trước đó | Không | Trả lại kết quả đã ghi, không thực hiện thêm |
| **UNKNOWN_OUTCOME** | Timeout sau khi gửi lệnh ghi, không nhận xác nhận | Có thể do hạ tầng; tác dụng phía server chưa rõ | Tra cứu/đối soát bằng command ID trước khi retry |
| **UNAVAILABLE / TIMEOUT** | Kho dữ liệu chưa phản hồi theo deadline | Có | Từ chối có kiểm soát, retry khi an toàn |
| **INVALID_DATA / SCHEMA** | Đọc sai BSON type, trường không tương thích, payload lỗi | Lỗi dữ liệu hoặc tích hợp | Điều tra/migration, không giả làm NOT_FOUND |
| **FORBIDDEN** | Caller không có quyền đọc/ghi | Không phải “không có bản ghi” trong mọi API | Áp dụng chính sách bảo mật và che giấu tồn tại nếu cần |

**Kết quả nghiệp vụ không thỏa** và **exception kỹ thuật** là hai trục khác nhau. Ví dụ, Redis trả `null` cho `GET` khi key không tồn tại là kết quả bình thường; driver ném exception vì TLS handshake thất bại lại là sự cố kết nối. Chuyển cả hai thành `Optional.empty()` làm mất thông tin cần thiết.

### 2.2. Phải chỉ rõ “không tìm thấy ở đâu?”

`GET order:O-42` ở Redis trả rỗng chỉ chứng minh **không có key đó ở Redis tại thời điểm truy vấn**, không chứng minh đơn `O-42` không tồn tại trong MongoDB. Key có thể hết TTL, bị eviction hoặc chưa được projection tạo.

Tương tự, Cassandra read model hay Neo4j projection xử lý sự kiện bất đồng bộ có thể chưa nhận thông tin của một đơn vừa được tạo. Nếu endpoint cần trả **404 có thẩm quyền**, cần dựa vào nguồn có thẩm quyền hoặc một chính sách nhất quán được công bố rõ; không suy kết quả cuối cùng chỉ từ bản sao có thể trễ.

~~~mermaid
flowchart TD
    A["Java API đọc Order O-42"] --> B{"Nguồn đang truy vấn?"}
    B -- "Redis cache" --> C{"Cache hit?"}
    C -- "Có" --> D["Trả bản cache nếu đủ yêu cầu độ mới"]
    C -- "Không" --> E["Fallback về nguồn có thẩm quyền"]
    B -- "Nguồn có thẩm quyền" --> E
    E --> F{"Order tồn tại?"}
    F -- "Có" --> G["Trả Order, có thể tái tạo cache"]
    F -- "Không" --> H["NOT_FOUND theo read policy"]
    E --> I["Nếu timeout/lỗi: UNAVAILABLE, không phải 404"]
~~~

## 3. NOT_FOUND: kết quả đọc rỗng khác lỗi truy cập

### 3.1. Khi nào NOT_FOUND là kết quả hợp lệ?

Trong một API truy vấn một đối tượng theo ID, không tìm thấy thường là trường hợp **được dự kiến**. Repository nên diễn đạt nó bằng một kiểu kết quả tách biệt:

~~~java
import java.util.Optional;

interface OrderReader {
    // Optional.empty() = không tìm thấy trên read path đã xác định.
    // Exception I/O không bị chuyển thành Optional.empty().
    Optional<OrderView> findById(String id);
}

record OrderView(String id, String status, long version) {}
~~~

Ví dụ MongoDB Java Sync Driver:

~~~java
import com.mongodb.client.MongoCollection;
import java.util.Optional;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

final class MongoOrderReader implements OrderReader {
    private final MongoCollection<Document> collection;

    MongoOrderReader(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    @Override
    public Optional<OrderView> findById(String id) {
        Document doc = collection.find(eq("_id", id)).first();
        if (doc == null) {
            return Optional.empty();
        }
        return Optional.of(new OrderView(
            doc.getString("_id"),
            doc.getString("status"),
            doc.getLong("version")
        ));
    }
}
~~~

Mã minh họa giả định document có `status` đúng kiểu String và `version` được lưu kiểu BSON int64. Nếu dữ liệu cũ lưu kiểu int32 hoặc thiếu trường, `getLong` có thể không trả kết quả mong đợi; adapter production phải có schema validation/migration hoặc codec mapping phù hợp. **Không bắt lỗi type cast rồi trả empty**.

### 3.2. Đọc rỗng trên bốn kho

| Kho | Biểu hiện khi đọc ID/key không có | Cần phân biệt |
|---|---|---|
| **MongoDB** | `find(...).first()` trả `null`; Spring Data `findById` có thể trả `Optional.empty()` theo API | Không tìm thấy trong read concern/read preference đang sử dụng không giống timeout |
| **Redis** | `GET`, `HGET` có thể trả `nil`/null; `EXISTS`/`HEXISTS` kiểm tra sự hiện diện | TTL, eviction, cache chưa nạp, khác biệt giữa key và hash field |
| **Cassandra** | `SELECT ... WHERE partition_key=?` không có row thường trả `null` từ `.one()` | Read consistency, TTL/tombstone, schema/partition và mức độ mới |
| **Neo4j** | `MATCH` không tìm được node trả **0 rows** | `OPTIONAL MATCH` có thể giữ dòng gốc nhưng property của node tùy chọn là null |

Ví dụ Cypher:

~~~cypher
MATCH (o:Order {id: $id})
RETURN o.id AS id, o.status AS status;
~~~

Không có node nào khớp thì `Result` không có record. **Không gọi `single()` rồi coi exception “không đủ record” là hỏng database** nếu absence là hợp lệ; ứng dụng có thể kiểm tra `hasNext()` và trả `Optional.empty()`.

Với quan hệ tùy chọn:

~~~cypher
MATCH (o:Order {id: $id})
OPTIONAL MATCH (o)-[:SHIP_TO]->(a:Address)
RETURN o.id AS id, a.city AS city;
~~~

Một record có `city=null` **không có nghĩa không tìm thấy Order**. Nó có thể nghĩa Order tồn tại nhưng không có Address phù hợp.

### 3.3. Xóa không tìm thấy: 404 hay 204?

Một lệnh `DELETE /resources/{id}` có thể chọn hợp đồng **idempotent delete**: nếu đối tượng đã không tồn tại, trả `204 No Content` để client biết trạng thái mong muốn (không còn tài nguyên) đã đạt. Một API khác chọn `404` để phân biệt “đối tượng chưa từng có”. Cả hai có thể hợp lý nếu mô tả rõ trong contract.

**Idempotent về trạng thái** không có nghĩa bất kỳ tác dụng phụ nào của delete cũng được phép lặp, chẳng hạn gửi email hoặc xóa object storage chưa được kiểm tra owner. Cần quản lý command ID, event và audit nếu các tác dụng đó quan trọng.

## 4. DUPLICATE_KEY: xung đột ràng buộc, không phải “đã tìm thấy”

### 4.1. Một khóa duy nhất phải được bảo vệ ở nơi lưu trữ

Mẫu sai:

~~~text
Request A: SELECT/GET order O-42 -> chưa có
Request B: SELECT/GET order O-42 -> chưa có
Request A: INSERT O-42 -> thành công
Request B: INSERT O-42 -> ?
~~~

Nếu không có ràng buộc/lệnh có điều kiện **ngay trong database**, hai request có thể cùng tạo ra bản ghi mâu thuẫn. Kiểm tra trước ở Java chỉ giúp phản hồi sớm trong trường hợp đơn giản, **không chống được race condition**.

~~~mermaid
sequenceDiagram
    participant A as Create A
    participant DB as Store với unique constraint
    participant B as Create B
    A->>DB: Check O-42 exists?
    DB-->>A: Không
    B->>DB: Check O-42 exists?
    DB-->>B: Không
    A->>DB: INSERT O-42
    DB-->>A: CREATED
    B->>DB: INSERT O-42
    DB-->>B: DUPLICATE_KEY / NOT_APPLIED
~~~

**Định nghĩa uniqueness cần đầy đủ phạm vi**: unique toàn collection? unique trong một tenant? unique email đã chuẩn hóa? unique cặp `(customerId, externalOrderId)`? Nếu quy tắc sai từ đầu, ràng buộc có thể chặn dữ liệu hợp lệ hoặc cho dữ liệu sai lọt qua.

### 4.2. MongoDB: `_id` và unique index

`_id` của MongoDB có uniqueness trong collection. Để đảm bảo `externalOrderId` chỉ xuất hiện một lần trong mỗi tenant, có thể tạo compound unique index:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, externalOrderId: 1 },
  { unique: true, name: "tenant_external_order_unique" }
)
~~~

Thao tác `insertOne` vi phạm unique index thường dẫn đến MongoDB duplicate key error (mã 11000). Với MongoDB Sync Driver:

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

final class MongoOrderCreator {
    private final MongoCollection<Document> orders;

    MongoOrderCreator(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    boolean create(String tenantId, String orderId) {
        try {
            orders.insertOne(new Document("_id", orderId)
                .append("tenantId", tenantId)
                .append("status", "PENDING")
                .append("version", 1L));
            return true;
        } catch (MongoWriteException ex) {
            if (ex.getError().getCode() == 11000) {
                return false; // Vi phạm ràng buộc duy nhất.
            }
            throw ex; // Lỗi ghi khác không được giả làm trùng khóa.
        }
    }
}
~~~

Ví dụ trên dùng `_id = orderId`, nên ID cần **duy nhất toàn collection**. Nếu ứng dụng cho phép cùng orderId ở nhiều tenant, hãy dùng `_id` khác (ví dụ ID tổng hợp) và unique index theo cặp tenant + external ID; **không chỉ thêm `tenantId` rồi giả định `_id` tự hết uniqueness toàn collection**.

Với bulk write hoặc framework, lỗi có thể được bọc trong loại exception khác (ví dụ `MongoBulkWriteException` hoặc Spring Data `DuplicateKeyException`). Adapter phải xử lý **các dạng lỗi mà API thật sử dụng**, không catch mọi `RuntimeException` rồi cho rằng đó là duplicate.

Một unique index trên trường tùy chọn cũng cần được thiết kế cẩn thận: document thiếu trường và trường null có ảnh hưởng đến khóa index theo ngữ nghĩa MongoDB. Nếu chỉ cần duy nhất cho tập document thỏa điều kiện, xét **partial unique index** theo filter phù hợp, kiểm thử trường thiếu/null và migration trước khi bật constraint.

### 4.3. Redis: `SET NX` là kết quả điều kiện, không phải duplicate exception

~~~text
SET order:O-42 "PENDING" NX
~~~

`NX` yêu cầu **chỉ đặt key nếu key chưa tồn tại**. Redis trả kết quả thành công hoặc không áp dụng điều kiện; trường hợp key đã tồn tại **không phải exception trùng khóa kiểu MongoDB**.

Ví dụ Java Lettuce:

~~~java
import io.lettuce.core.SetArgs;
import io.lettuce.core.api.sync.RedisCommands;

final class RedisCreateIfAbsent {
    private final RedisCommands<String, String> redis;

    RedisCreateIfAbsent(RedisCommands<String, String> redis) {
        this.redis = redis;
    }

    boolean create(String id) {
        String response = redis.set(
            "order:" + id,
            "PENDING",
            SetArgs.Builder.nx()
        );
        return "OK".equals(response);
    }
}
~~~

Thông thường `SET NX` không thỏa trả `nil` (Lettuce sync API có thể ánh xạ thành `null`), nên `false` nghĩa là **không tạo key ở lần gọi được xác nhận**, không có nghĩa một lỗi kết nối vừa xảy ra. Lỗi Redis vẫn cần được truyền thành exception/technical failure.

**Cảnh báo:** với TTL hoặc eviction, một key từng có có thể biến mất rồi được tạo lại. Không nên dùng Redis cache làm **nguồn bảo đảm uniqueness bền vững** cho thanh toán/đơn hàng nếu miền nghiệp vụ yêu cầu lưu dài hạn và không mất khi failover.

### 4.4. Cassandra: `INSERT` thông thường có thể là upsert

Trong Cassandra, một `INSERT` với cùng primary key **không mặc định báo duplicate key** giống unique index của hệ quan hệ/MongoDB. Nó thường cập nhật/ghi đè những cột tương ứng theo semantics của Cassandra.

Muốn tạo một row **chỉ khi khóa chính chưa tồn tại**, dùng conditional write:

~~~sql
INSERT INTO orders (order_id, status, version)
VALUES ('O-42', 'PENDING', 1)
IF NOT EXISTS;
~~~

Đây là **lightweight transaction (LWT)**; kết quả trả thông tin `[applied]`. `false` không phải lỗi hạ tầng, mà là **điều kiện không áp dụng được**. Cassandra không cung cấp unique constraint tùy ý cho mọi cột không phải primary key bằng cách chỉ thêm một annotation Java; muốn unique theo một thuộc tính khác cần thiết kế khóa, reservation/lookup table có điều kiện, hoặc owner service và cơ chế điều phối phù hợp.

### 4.5. Neo4j: uniqueness constraint mới định nghĩa trường duy nhất

~~~cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;

CREATE (o:Order {id: $orderId, status: "PENDING"});
~~~

Nếu một node `:Order` khác đã có `id` này, `CREATE` có thể gặp **constraint violation**, được Neo4j driver phản ánh thành lỗi. Phải kiểm tra mã lỗi/schema constraint theo **phiên bản driver và database**, không đổi mọi `ClientException` thành 409.

`MERGE (o:Order {id:$orderId})` có ý nghĩa “tìm hoặc tạo”, không đồng nghĩa “tạo mới hoặc báo trùng”. Với cạnh tranh cao, vẫn phải có ràng buộc uniqueness thích hợp để tránh các node trùng do đồng thời. Nếu API thực sự yêu cầu phân biệt **CREATED** và **ALREADY_EXISTS**, thiết kế query/result rõ thay vì suy từ việc `MERGE` không ném lỗi.

## 5. CONDITION_NOT_MET: ghi có điều kiện bị từ chối là kết quả dự kiến

### 5.1. Ba ví dụ khác nhau

| Điều kiện | Khi nào không đạt | Kết quả nghiệp vụ phù hợp |
|---|---|---|
| `version == expectedVersion` | Có writer khác đã cập nhật | **VERSION_CONFLICT** |
| `status == PENDING` | Đơn đã PAID/CANCELLED | **INVALID_TRANSITION** hoặc đã thực hiện trước đó |
| `available >= requested` | Không đủ tồn kho | **INSUFFICIENT_STOCK**, không nhất thiết 500 |

Những kết quả này không nhất thiết nên được gom thành `false` ở tầng application. Đặc biệt, nếu một query vừa kiểm tra version vừa kiểm tra trạng thái, **một giá trị matchedCount=0 không chỉ ra điều kiện nào đã sai**.

### 5.2. MongoDB: filter + update trong cùng thao tác

~~~javascript
db.orders.updateOne(
  {
    _id: "O-42",
    status: "PENDING",
    version: 7
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  }
)
~~~

Trường hợp chỉ một document, MongoDB thực hiện **lựa chọn document theo điều kiện và cập nhật** trong một thao tác nguyên tử ở phạm vi document. Nếu có nhiều writer cùng dựa trên version 7, writer được áp dụng trước sẽ làm điều kiện của writer còn lại không còn khớp.

Java:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class MongoConditionalOrderWriter {
    private final MongoCollection<Document> orders;

    MongoConditionalOrderWriter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    boolean pay(String id, long expectedVersion) {
        UpdateResult result = orders.updateOne(
            and(
                eq("_id", id),
                eq("version", expectedVersion),
                eq("status", "PENDING")
            ),
            combine(
                set("status", "PAID"),
                inc("version", 1L)
            )
        );
        return result.getMatchedCount() == 1;
    }
}
~~~

Ở đây `false` nghĩa là **không document nào thỏa cả ba điều kiện tại lúc thực hiện**. Nó có thể do:

- Không tồn tại `_id`.
- `version` đã khác.
- `status` đã khác `PENDING`.

Nếu API cần phân biệt 404 và 409, có thể **đọc lại bản ghi từ nguồn** để đưa ra lý do hữu ích. Nhưng giữa lần update và lần đọc lại, dữ liệu **vẫn có thể thay đổi thêm**; không coi việc đọc lại là một kết quả nguyên tử cùng thời điểm với thao tác đầu. Với yêu cầu phân loại tuyệt đối theo snapshot, thiết kế transaction hoặc truy vấn trả trạng thái có bảo đảm phù hợp và kiểm chứng semantics.

### 5.3. Kiểm tra tồn kho trong cùng thao tác

~~~javascript
db.inventory.updateOne(
  { _id: "SKU-A", available: { $gte: 2 } },
  { $inc: { available: -2 } }
)
~~~

Lệnh giữ bất biến **không trừ quá số hiện có** trong phạm vi một document, miễn mọi đường ghi có thẩm quyền đều tuân thủ quy tắc tương ứng. Một thao tác `read available → if enough → decrement` tách thành hai lệnh có thể bán quá số khi chạy đồng thời.

Nếu phải giữ đồng thời **hai SKU ở hai document**, một lệnh update đơn lẻ không đủ bảo đảm tất cả cùng thành công; có thể cần MongoDB transaction được cấu hình đúng hoặc mô hình reservation/saga với quy tắc khôi phục.

### 5.4. `matchedCount` và `modifiedCount` không đồng nghĩa

| Trường kết quả MongoDB | Ý nghĩa | Sai lầm cần tránh |
|---|---|---|
| `matchedCount` | Số document khớp filter của update | Dùng `0` để khẳng định chắc chắn ID không tồn tại |
| `modifiedCount` | Số document có nội dung thay đổi theo semantics của lệnh | Coi `0` là lỗi khi `$set` lại cùng giá trị |
| `upsertedId` | ID bản ghi đã chèn qua upsert, nếu có | Coi upsert luôn là insert-only |
| Exception | Lỗi ghi, kết nối, quyền, constraint... | Nuốt rồi trả `matchedCount=0` |

Một `$set: {status:"PAID"}` trên document đã `PAID` có thể **matched 1 nhưng modified 0**. Điều đó khác với `matched 0`. Khi cần phát event “đã chuyển từ PENDING sang PAID”, điều kiện `status=PENDING` và version mới là bằng chứng tốt hơn việc dựa vào `modifiedCount` đơn lẻ.

## 6. Redis: điều kiện theo key, Set và script kiểm tra–ghi

### 6.1. Lệnh đơn đã có semantics điều kiện

| Primitive | Kết quả không đạt điều kiện | Ý nghĩa |
|---|---|---|
| `SET key value NX` | Không ghi nếu key tồn tại | Create-if-absent trên một key |
| `HSETNX key field value` | Không ghi nếu field đã tồn tại | Create-if-absent cho field Hash |
| `SADD key member` | Trả 0 nếu phần tử đã ở trong Set | Thêm thành viên có ngữ nghĩa duy nhất |
| `SET key value XX` | Không ghi nếu key không tồn tại | Update-only theo sự hiện diện của key |
| `WATCH` + `MULTI`/`EXEC` | Giao dịch có thể không được thực hiện nếu key bị thay đổi | Optimistic concurrency theo key đã watch |

`SADD` trả 0 khi member đã tồn tại **không phải lỗi trùng khóa** trong mọi domain; nếu mục tiêu là “đảm bảo có nhãn vip” thì lặp lại có thể coi là thành công. Nhưng nếu API là “tạo một membership mới và báo có thay đổi hay không”, kết quả 0 có thể là `ALREADY_PRESENT`.

### 6.2. Redis Hash CAS và phân loại ba trường hợp

Giả sử `order:O-42` là Redis Hash chứa `version` và `status`. Muốn:

- Trả `-1` nếu **key không tồn tại**.
- Trả `0` nếu **version không khớp**.
- Trả `1` nếu **cập nhật thành công**.
- Trả `-2` nếu Hash tồn tại nhưng **thiếu dữ liệu version**, biểu thị lỗi schema.

Có thể sử dụng Lua script:

~~~lua
-- KEYS[1] = "order:O-42"
-- ARGV[1] = expectedVersion dạng chuỗi số nguyên
-- ARGV[2] = nextStatus
if redis.call('EXISTS', KEYS[1]) == 0 then
    return -1
end

local currentVersion = redis.call('HGET', KEYS[1], 'version')
if currentVersion == false then
    return -2
end
if currentVersion ~= ARGV[1] then
    return 0
end

-- Tăng bằng Redis HINCRBY để dùng phép toán số nguyên của Redis.
redis.call('HINCRBY', KEYS[1], 'version', 1)
redis.call('HSET', KEYS[1], 'status', ARGV[2])
return 1
~~~

Lua script chạy không có command client khác xen vào giữa các lệnh của script trên server phù hợp, nên giải quyết khoảng hở giữa **kiểm tra version** và **ghi trạng thái** trong Hash đó.

**Các giới hạn cần hiểu:**

1. `version` phải là số nguyên hợp lệ trong giới hạn Redis; nếu `HINCRBY` gặp kiểu sai hoặc tràn, script báo lỗi. Không chuyển lỗi này thành “version conflict”.
2. Redis script **không có rollback giao dịch của mọi lệnh đã chạy** nếu một lệnh trong script gặp lỗi. Cần validate dữ liệu, thứ tự thao tác hợp lý và kiểm thử lỗi. Trong ví dụ, `HINCRBY` được đặt trước `HSET` để lỗi tăng version không xảy ra sau khi đã ghi status.
3. Một script chỉ cập nhật Hash Redis không tạo transaction với bản ghi MongoDB nguồn.
4. Redis Cluster có giới hạn hash slot nếu script dùng nhiều key.
5. Timeout sau khi gửi script vẫn có thể tạo **UNKNOWN_OUTCOME** ở client. CAS bằng expectedVersion cũ có thể giúp tránh ghi lại, nhưng phải đọc lại hoặc dùng command ID nếu cần biết chính xác lần trước đã thành công.

Khi chọn Redis làm **cache**, một kết quả `key missing` còn có thể do hết hạn hoặc eviction. Không lấy kết quả này làm bằng chứng rằng đơn không tồn tại trong database có thẩm quyền.

## 7. Cassandra: kết quả `[applied]` của LWT không phải trạng thái mạng

### 7.1. Không có duplicate-key exception mặc định cho INSERT thông thường

Cassandra thường coi `INSERT` vào cùng primary key là **upsert**. Muốn từ chối tạo nếu row đã tồn tại:

~~~sql
INSERT INTO orders (order_id, status, version)
VALUES ('O-42', 'PENDING', 1)
IF NOT EXISTS;
~~~

Muốn cập nhật chỉ khi version đúng:

~~~sql
UPDATE orders
SET status = 'PAID', version = 8
WHERE order_id = 'O-42'
IF version = 7;
~~~

Hai câu lệnh dùng **lightweight transaction (LWT)** và trả kết quả `[applied]`. `false` cho biết điều kiện không thỏa ở thao tác được xác nhận; nó **không phải một exception lỗi mạng**. LWT có chi phí phối hợp và contention, nên không thay mọi write thông thường bằng LWT nếu không có bất biến yêu cầu.

### 7.2. Java Driver 4.x: đọc kết quả có điều kiện

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

final class CassandraConditionalCreator {
    private final CqlSession session;
    private final PreparedStatement insert;

    CassandraConditionalCreator(CqlSession session) {
        this.session = session;
        this.insert = session.prepare(
            "INSERT INTO orders (order_id, status, version) " +
            "VALUES (?, ?, ?) IF NOT EXISTS"
        );
    }

    boolean create(String orderId) {
        var statement = insert.bind(orderId, "PENDING", 1L)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setSerialConsistencyLevel(DefaultConsistencyLevel.LOCAL_SERIAL);
        Row row = session.execute(statement).one();
        if (row == null) {
            throw new IllegalStateException("Missing LWT result");
        }
        return row.getBoolean("[applied]");
    }
}
~~~

Đoạn mã giả định bảng `orders(order_id text PRIMARY KEY, status text, version bigint)` đã tồn tại, session được cấu hình keyspace và local datacenter phù hợp. Việc dùng `LOCAL_QUORUM`/`LOCAL_SERIAL` chỉ là lựa chọn minh họa có điều kiện, **không phải cấu hình chuẩn cho mọi topology**.

Nếu client gặp `UnavailableException`, timeout hoặc lỗi coordinator, **không có kết quả LWT được xác nhận** để suy ra `[applied]=false`. Khi request đã được gửi, một số lỗi có thể để lại trạng thái chưa chắc chắn; kiểm tra lại bằng đường đọc và idempotency protocol phù hợp trước khi lặp command có tác dụng phụ.

### 7.3. Phân biệt không có row và điều kiện không đạt

Đối với `UPDATE ... IF version = 7`, khi row chưa tồn tại, điều kiện cũng không đạt. Kết quả `[applied]=false` không tự cho caller biết nên trả **404** hay **409** trong mọi trường hợp. Một lần `SELECT` sau đó có thể giúp phân loại, nhưng trạng thái có thể đổi giữa các thao tác.

Cassandra LWT bảo vệ điều kiện trong **phạm vi dữ liệu và giao thức được hỗ trợ**, không biến toàn bộ các partition và database khác thành một transaction ACID tổng quát. Nếu cần tính duy nhất theo `email` nhưng primary key là `user_id`, phải thiết kế ownership/unique reservation phù hợp; không dùng một `SELECT WHERE email` rồi `INSERT` để chống race mà không có guard.

## 8. Neo4j: không có node, ràng buộc unique và xung đột giao dịch

### 8.1. Không tìm thấy node không phải lỗi truy vấn Cypher

~~~cypher
MATCH (o:Order {id: $orderId})
RETURN o.status AS status, o.version AS version;
~~~

Nếu không có node khớp, Cypher trả **0 record**. Một repository/adapter có thể ánh xạ thành `Optional.empty()`. Ngược lại, `Result.single()` ném lỗi khi không có đúng một record; đây là hậu quả của **cách gọi API mong đợi một record**, không phải bằng chứng database đã hỏng.

### 8.2. Unique constraint và tạo mới

~~~cypher
CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.id IS UNIQUE;

CREATE (:Order {
    id: $orderId,
    status: "PENDING",
    version: 1
});
~~~

Khi có constraint, hai writer không thể cùng commit hai node `:Order` với `id` trùng theo ràng buộc đó. Một writer có thể nhận **constraint violation**. Adapter chỉ nên dịch lỗi thành `DUPLICATE_KEY` khi **đúng ràng buộc nghiệp vụ mà thao tác đang bảo vệ** bị vi phạm. Một lỗi Cypher khác, lỗi quyền hoặc transient failure phải được giữ đúng loại.

`MERGE` có thể tìm node đã tồn tại hoặc tạo node chưa có. Nếu API yêu cầu “create only”, dùng `MERGE` mà không phân biệt nhánh tạo/match có thể khiến request trùng bị coi là vừa tạo thành công. Khi concurrent creation, unique constraint vẫn là thành phần quan trọng.

### 8.3. Conditional update: tránh suy diễn từ `WHERE` đơn thuần

Một truy vấn như:

~~~cypher
MATCH (o:Order {id: $orderId})
WHERE o.version = $expectedVersion
SET o.status = $nextStatus, o.version = o.version + 1
RETURN o.version AS newVersion;
~~~

Trả 0 record khi không có node khớp điều kiện ở thời điểm truy vấn. Tuy nhiên, với **nhiều transaction đồng thời**, cần kiểm chứng cơ chế **lock acquisition, thứ tự đọc–ghi và isolation** của Neo4j/driver cho dạng query cụ thể. Không mặc định một `WHERE o.version` ở phía trước `SET` tự tạo CAS tuyến tính trong mọi lịch cạnh tranh.

Nếu nghiệp vụ yêu cầu CAS nghiêm ngặt, sử dụng cơ chế optimistic locking được framework hỗ trợ (ví dụ versioning của lớp persistence tương ứng), hoặc transaction với **chiến lược khóa và kiểm tra version sau khi khóa** theo đúng tài liệu/phiên bản triển khai; kiểm thử hai writer cùng expected version. Không tự thay bằng `synchronized` Java nếu có nhiều instance ứng dụng.

Managed transaction callback của Neo4j driver có thể retry lỗi transient. **Không gửi email/thu tiền ngoài database bên trong callback** trừ khi side effect có idempotency và quy trình phù hợp; callback có thể được thực thi lại.

## 9. So sánh tín hiệu driver và ý nghĩa nghiệp vụ

| Nhu cầu | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Đọc ID không tồn tại | `.first() == null` | `GET`/hash field rỗng | `ResultSet.one() == null` | `MATCH` trả 0 rows |
| Tạo key đã tồn tại | Duplicate key 11000 khi có unique index/`_id` | `SET NX` không thành công | `INSERT ... IF NOT EXISTS` trả `[applied]=false` | Constraint violation khi `CREATE` trùng unique |
| Thêm phần tử đã tồn tại | `$addToSet` có thể không sửa document | `SADD` trả 0 | Set collection hoặc model riêng; LWT nếu cần guard | `MERGE` match hoặc ràng buộc relationship theo mô hình |
| Update expected version cũ | `matchedCount=0` nếu filter không khớp | CAS script/`WATCH` trả code điều kiện | `UPDATE ... IF version` trả `[applied]=false` | Logic transaction/optimistic lock phù hợp, kết quả 0/exception tùy API |
| Trường hợp read-model trễ | Phụ thuộc read preference/concern | Cache miss/stale, TTL, eviction | Consistency level và projection lag | Routing/bookmark và lag projection |
| Lỗi hạ tầng | Mongo driver exception | Redis/Lettuce exception | Cassandra driver exception | Neo4j driver exception |

Bảng mô tả **kiểu tín hiệu**, không bảo đảm mọi phiên bản driver đều dùng một exception class duy nhất. Với Spring Data, một lỗi cấp driver có thể được **dịch sang abstraction exception của Spring**. Chỉ nên bắt và ánh xạ những loại đã được chứng minh bằng kiểm thử tích hợp.

## 10. Một kiểu kết quả Java thống nhất nhưng không làm mất nghĩa

Thiết kế port ở tầng application giúp độc lập với API `matchedCount`, `[applied]` hoặc `SET NX`, nhưng **không nên gộp mất các trạng thái nghiệp vụ**.

~~~java
// Java 17+, dùng record và sealed interface để mô tả kết quả.
sealed interface ChangeResult {
    record Applied(long newVersion) implements ChangeResult {}
    record NotFound() implements ChangeResult {}
    record VersionConflict(long currentVersion)
        implements ChangeResult {}
    record InvalidTransition(String currentStatus)
        implements ChangeResult {}
}

sealed interface CreateResult {
    record Created(String id) implements CreateResult {}
    record AlreadyExists(String id) implements CreateResult {}
    record AlreadyApplied(String id) implements CreateResult {}
}

interface OrderCommands {
    CreateResult create(String commandId, String orderId);

    ChangeResult changeStatus(
        String orderId,
        long expectedVersion,
        String nextStatus
    );
}
~~~

**Lỗi hạ tầng không nên bị nhét thành `NotFound` hoặc `VersionConflict`**. Có thể biểu diễn exception có phân loại, hoặc kiểu `Outcome` chứa cả failure tùy phong cách kiến trúc. Điểm quan trọng là domain code nhận được thông tin để ra quyết định đúng.

### 10.1. Đừng bịa `currentVersion` nếu driver không trả

Ví dụ MongoDB conditional update chỉ trả `matchedCount=0`. Muốn tạo `VersionConflict(currentVersion)`, adapter có thể đọc thêm document. Nhưng nếu lần đọc lại thất bại hoặc dữ liệu đã đổi thêm, **không được tự điền version 0** rồi trả nó như trạng thái chắc chắn.

Một thiết kế thay thế là:

~~~java
sealed interface ConditionalOutcome {
    record Applied(long newVersion)
        implements ConditionalOutcome {}
    record ConditionFailed()
        implements ConditionalOutcome {}
}
~~~

Sau đó application có thể chủ động đọc lại để phân loại khi cần. Đây là cách trung thực hơn nếu store chỉ có thể chứng minh **điều kiện không khớp**, chưa thể chứng minh chính xác nguyên nhân.

### 10.2. Không dùng `catch (Exception)` để trả dữ liệu rỗng

~~~java
// Sai: vô tình biến timeout, lỗi schema và lỗi quyền thành 404.
try {
    return orderReader.findById(orderId);
} catch (RuntimeException ex) {
    return java.util.Optional.empty();
}
~~~

Lỗi kỹ thuật cần được log/trace một cách an toàn và truyền tới error handler. Chỉ xử lý `Optional.empty()` khi truy vấn **đã hoàn tất hợp lệ** nhưng không có bản ghi trên tuyến đọc được định nghĩa.

## 11. Chuyển sang HTTP status và API contract

HTTP status chỉ là lớp biểu diễn bên ngoài, không thay thế kết quả domain. Một ma trận tham khảo:

| Tình huống | HTTP gợi ý | Điều kiện áp dụng |
|---|---|---|
| `GET /orders/{id}` không thấy tại nguồn | **404 Not Found** | Caller được phép hỏi và read policy đủ cho kết luận |
| `POST /orders` tạo mới | **201 Created** | Tài nguyên thực sự đã được tạo, Location khi thích hợp |
| `POST` dùng ID đã tồn tại với nội dung khác | **409 Conflict** | Xung đột uniqueness hoặc business key |
| Cùng idempotency key lặp, payload khớp | **200/201** theo hợp đồng idempotent | Trả lại kết quả đã lưu; không thực hiện nghiệp vụ lần hai |
| `PUT/PATCH` có expectedVersion không còn đúng | **409 Conflict** hoặc **412 Precondition Failed** | 412 đặc biệt phù hợp khi client dùng HTTP precondition như `If-Match` |
| Chuyển trạng thái không hợp lệ | **409** hoặc lỗi domain thích hợp | Có thể phân biệt với version conflict bằng error code |
| Thiếu hàng | **409/422** tùy hợp đồng | Đây là từ chối nghiệp vụ, không phải 500 |
| Database timeout/unavailable | **503 Service Unavailable** hoặc lỗi phù hợp | Chưa chắc request ghi chưa được áp dụng; cân nhắc `Retry-After` |
| Caller thiếu quyền | **403** hoặc **404** nếu cần che giấu tồn tại | Chính sách authorization phải nhất quán, không lộ dữ liệu |

`PATCH` trả `204` khi cập nhật thành công không cần body; với version mới, có thể trả `ETag` hoặc version field. Nếu dùng `If-Match`, HTTP **412** mang nghĩa precondition không đạt; **428 Precondition Required** có thể phù hợp khi endpoint bắt buộc caller cung cấp precondition nhưng không gửi.

### 11.1. Error payload có thể xử lý bằng máy

~~~json
{
  "type": "https://api.example.internal/problems/order-version-conflict",
  "title": "Order version conflict",
  "status": 409,
  "code": "ORDER_VERSION_CONFLICT",
  "detail": "Đơn hàng đã được cập nhật bởi một thao tác khác.",
  "traceId": "trace-placeholder",
  "retryable": false
}
~~~

Đây là **mẫu tự định nghĩa**, có thể tham khảo cách tổ chức Problem Details. Đừng trả raw database error, connection string, index key chứa PII, SQL/CQL/Cypher hoặc stack trace ra API.

**`retryable=false` đối với chính yêu cầu/version cũ** không cấm người dùng tải lại dữ liệu và thực hiện một **lệnh mới có phiên bản mới** sau khi kiểm tra luật nghiệp vụ.

### 11.2. Ba mã lỗi nên tách trong telemetry

~~~text
ORDER_NOT_FOUND
ORDER_ALREADY_EXISTS
ORDER_CONDITION_NOT_MET
ORDER_VERSION_CONFLICT
ORDER_INVALID_TRANSITION
STORE_UNAVAILABLE
WRITE_OUTCOME_UNKNOWN
~~~

Một tập error code ổn định cho client hữu ích hơn việc ép client phân tích `message` của driver vốn có thể đổi theo phiên bản.

## 12. Timeout sau ghi: khi kết quả không thuộc ba nhóm trên

### 12.1. Không nhận ACK không có nghĩa là không commit

~~~mermaid
sequenceDiagram
    participant C as Java Client
    participant DB as Database
    C->>DB: Create O-42 (commandId=cmd-77)
    DB->>DB: Commit tạo đơn
    DB--xC: Response mất do timeout
    Note over C: Không biết server đã tạo chưa
    C->>DB: Retry cùng commandId / Query status
    DB-->>C: Đã áp dụng trước đó hoặc kết quả xác minh
~~~

Một timeout trong kết nối/driver có thể xảy ra **trước khi server nhận lệnh** hoặc **sau khi server đã thực hiện lệnh nhưng phản hồi bị mất**. Không được tùy tiện trả `NOT_FOUND`, `DUPLICATE_KEY` hay `CONDITION_NOT_MET` nếu chưa có bằng chứng.

### 12.2. Idempotency key và tra cứu command

Với `POST /payments` hoặc tạo đơn có side effect, một `commandId` ổn định có thể được lưu cùng thay đổi nghiệp vụ trong **cùng transaction nguồn**, với unique index/constraint tương ứng.

Lần gọi lại:

1. Nếu có kết quả đã hoàn tất **cho cùng command và cùng payload**: trả kết quả cũ.
2. Nếu command ID đã dùng nhưng payload khác: từ chối xung đột key, không tạo side effect mới.
3. Nếu command đang xử lý: trả trạng thái pending hoặc đợi có deadline.
4. Nếu chưa có command: thực hiện với guard nguyên tử trong nguồn.
5. Nếu không xác định được do hệ thống lỗi: giữ `UNKNOWN_OUTCOME` và đối soát.

**Chỉ dùng Redis `SET NX` để claim idempotency rồi ghi MongoDB không phải một transaction**: process có thể chết sau khi claim nhưng trước khi tạo đơn, khiến retry bị chặn sai. Cần thiết kế trạng thái phục hồi/đối soát hoặc đặt record idempotency trong cùng transaction nguồn khi có thể.

### 12.3. Retry theo từng loại lệnh

| Lệnh | Có thể retry vô điều kiện không? | Lý do |
|---|---|---|
| Đọc thuần túy | Thường có thể retry có giới hạn khi lỗi tạm thời | Không tạo tác dụng ghi, nhưng vẫn cần deadline |
| `SET value` vào key cố định | Có thể idempotent về giá trị, tùy side effects/TTL | TTL, version và ghi đè đồng thời vẫn cần xét |
| Mongo `$inc`, Redis `INCR` | **Không** | Gửi lại có thể tăng hai lần |
| Cassandra counter update | **Không** nếu yêu cầu đếm chính xác | Phép cộng không idempotent |
| Create-if-absent | Có guard uniqueness, nhưng vẫn cần diễn giải lại kết quả | Lần đầu có thể thành công trước timeout |
| CAS theo expectedVersion | Có thể tránh ghi lại với version cũ, nhưng lần sau báo conflict | Cần biết đó là chính command trước hay writer khác |
| Neo4j managed transaction callback | Driver có thể retry callback theo loại lỗi | Không đặt side effect ngoài transaction thiếu idempotency |

Một `DUPLICATE_KEY` nhận sau retry **có thể** là bằng chứng lần đầu đã tạo đối tượng, hoặc một caller khác đã tạo đối tượng cùng khóa. Chỉ gắn nhãn **ALREADY_APPLIED** khi đối chiếu được command identity/payload theo hợp đồng.

## 13. Nhất quán đọc và đồng thời làm thay đổi cách diễn giải lỗi

### 13.1. “Không tìm thấy” ở replica có thể là dữ liệu cũ

MongoDB read preference có thể chọn secondary; Cassandra consistency level quyết định phạm vi replica; Redis replica/cache có thể trễ; Neo4j graph projection có thể chưa nhận event. Vì vậy với read model eventual, `not found` đôi khi nghĩa là **chưa được đồng bộ**, không phải không có ở nguồn.

Khi API nhận `minVersion` hoặc causal context, cần chờ/fallback/timeout theo hợp đồng, **không trả dữ liệu cũ như thành công bảo đảm mới**.

### 13.2. Một lần đọc lại không loại bỏ mọi race

~~~text
T1: UPDATE WHERE version=7 -> matchedCount=0
T2: SELECT order -> version=8, status=PAID
T3: Writer khác cập nhật -> version=9, status=SHIPPED
T4: API trả "currentVersion=8"
~~~

Thông tin tại T2 là snapshot quan sát được **vào thời điểm T2**, không phải khẳng định trạng thái bất biến tới lúc T4. Nếu client dựa trên version 8 để gửi cập nhật mới, thao tác tiếp theo vẫn phải dùng CAS.

### 13.3. Conditional result có thể không đủ để suy nguyên nhân

Mẫu dữ liệu:

~~~text
filter = id=O-42 AND status=PENDING AND version=7
matchedCount = 0
~~~

Không biết chắc đó là:

- ID không tồn tại.
- Status đã `CANCELLED`.
- Version đã 8 nhưng status vẫn `PENDING`.
- Bản ghi bị xóa và tạo lại ở thời điểm gần đó.

Với API cần trả một mã rất cụ thể, đọc lại + kiểm tra domain có thể cải thiện trải nghiệm, nhưng với hành động tài chính/ràng buộc an toàn nên có transaction/conditional scheme hoặc mô hình command-status giúp tránh tuyên bố quá mức.

### 13.4. Chỉ mục và khóa duy nhất quyết định kết quả

Với MongoDB và Neo4j, **chưa tạo unique constraint** hoặc index sai phạm vi thì “duplicate” có thể không hề bị từ chối. Cassandra primary key định nghĩa uniqueness của hàng trong phạm vi khóa nhưng lệnh insert thường upsert; Redis `NX` bảo vệ sự tồn tại key nhưng không giải quyết uniqueness nhiều key/sự kiện đã hết TTL.

Vì vậy phải thiết kế index/constraint trước khi quyết định cách bắt lỗi và thông báo xung đột.

## 14. Độ tin cậy của exception translation

### 14.1. Bắt đúng lỗi, không phân loại bằng chuỗi message

Nên dựa vào **exception type, error code ổn định hoặc kết quả lệnh** được driver/framework công bố, không phân tích text như `"duplicate key"` hay `"timeout"` vì thông điệp có thể thay đổi.

Ví dụ MongoDB:

~~~java
catch (com.mongodb.MongoWriteException e) {
    if (e.getError().getCode() == 11000) {
        // Xung đột một unique constraint.
        // Có thể cần kiểm tra constraint/key nào bị vi phạm.
    } else {
        throw e;
    }
}
~~~

Đoạn này là **một mảnh catch** chỉ minh họa cách phân loại; khi sử dụng Spring Data, lỗi có thể đã được dịch sang `DuplicateKeyException`. Một thao tác bulk có loại exception khác. Cassandra LWT `[applied]=false` thường là **kết quả**, không có exception để bắt; Redis `SET NX` cũng vậy.

### 14.2. Không retry mọi lỗi “xung đột”

Một conflict theo version có thể do người khác đã sửa đúng luật, không phải hạ tầng tạm thời. Retry liên tục version cũ sẽ luôn thất bại và có thể làm tăng tải.

Một deadlock/transient transaction error có thể retry **toàn bộ transaction theo hướng dẫn driver**, nhưng phải tách side effect ngoài transaction. Một lỗi uniqueness vì dữ liệu người dùng cố tình tạo trùng thì retry không giúp ích, trừ khi command được xác minh là lần gửi lặp trước đó.

### 14.3. Ranh giới bảo mật của lỗi

Không nên tiết lộ rằng một email, số tài khoản hay tài nguyên của người dùng khác đã tồn tại nếu chính sách riêng tư yêu cầu che giấu. API có thể trả thông điệp chung, trong khi log nội bộ ghi **error code không chứa PII** và correlation ID có kiểm soát truy cập.

Không ghi `connectionString` có credential, raw exception kèm dữ liệu nhạy cảm, toàn bộ key/index values hoặc payload thanh toán vào log. Ánh xạ 403 thành 404 để che giấu tài nguyên là **chính sách authorization**, không phải cố tình tráo lỗi database vì convenience.

## 15. Tích hợp với outbox và sự kiện: tránh lặp thao tác nghiệp vụ

Một command đổi trạng thái đơn có thể đồng thời ghi **outbox event trong transaction nguồn**. Nếu command bị từ chối vì version conflict, **không được phát `OrderPaid`** như thể đã commit.

~~~mermaid
flowchart TD
    A["Command PayOrder O-42"] --> B{"CAS theo status/version"}
    B -- "APPLIED" --> C["Commit Order + Outbox event"]
    B -- "CONDITION_NOT_MET" --> D["Không phát OrderPaid; trả xung đột"]
    B -- "Exception/timeout" --> E["Kiểm tra outcome theo commandId"]
    C --> F["Relay phát event ít nhất một lần"]
    F --> G["Consumer deduplicate và cập nhật projection"]
~~~

Nếu transaction bao gồm `orders` và `outbox`, cả hai phải commit cùng nhau theo topology/cấu hình hỗ trợ. Redis/Cassandra/Neo4j consumer có thể theo sau và nhận event lặp. **Không trả 404 từ Redis chỉ vì projection chưa có key** của một đơn đã được nguồn commit.

Với event `OrderStatusChanged(version=8)`, consumer latest-state chỉ chấp nhận ghi nếu version mới hơn theo cùng aggregate, bằng thao tác nguyên tử tại đích; timeline muốn giữ cả các event hợp lệ phải deduplicate theo event ID thay vì bỏ mọi event cũ.

## 16. Kiểm thử ba trạng thái và các trường hợp gây hiểu nhầm

### 16.1. Ma trận tích hợp

| Kịch bản | Kết quả mong đợi | Cần quan sát |
|---|---|---|
| Đọc ID chưa từng tạo ở nguồn | NOT_FOUND | Driver trả rỗng, không exception |
| Redis key đã hết TTL nhưng MongoDB còn bản ghi | Cache miss, fallback thành công | Không trả 404 sai |
| Hai client đồng thời tạo cùng ID | Một create được áp dụng, một conflict/condition failed | Unique index/NX/LWT/constraint thực sự bảo vệ |
| Cassandra insert thường cùng key hai lần | Không mặc định duplicate error | Kiểm tra upsert semantics |
| Hai client cùng expectedVersion=7 | Chỉ một conditional update được áp dụng theo invariant | Không lost update |
| Một đơn đã `PAID`, client yêu cầu `PENDING→PAID` | INVALID_TRANSITION/ALREADY_APPLIED tùy command identity | Không lặp payment/event |
| `$set` đúng giá trị cũ | matched 1, có thể modified 0 | Không nhầm với not found |
| MongoDB driver mất kết nối khi insert | Technical/unknown outcome | Không tự đổi thành duplicate hoặc not found |
| LWT Cassandra trả `[applied]=false` | Điều kiện không đạt | Không log như network error |
| Neo4j có constraint nhưng hai writer cùng CREATE | Một writer bị từ chối theo constraint | Không tạo node trùng |
| Cache/replica trả dữ liệu cũ | Tuân theo read policy, fallback hoặc thông báo stale | Không hứa RYW sai |
| MongoDB schema thiếu/trường sai kiểu | Schema/data error hoặc migration | Không biến thành Optional.empty |

### 16.2. Kiểm thử concurrency đúng cách

Một test chỉ chạy tuần tự:

~~~text
create O-42 -> success
create O-42 -> duplicate
~~~

**Chưa chứng minh** ràng buộc chống race. Hãy thêm test hai writer cùng khởi đầu trước một barrier, gửi create/update đồng thời, kiểm tra số record cuối cùng và lịch sử kết quả. Với nhiều instance ứng dụng, test phải chạy trên các kết nối khác nhau; một `synchronized` trong một JVM không bảo vệ các instance còn lại.

Nếu test race ở Neo4j hoặc MongoDB trên bản thử nghiệm một node, đừng tự suy rằng failover/cluster cũng có cùng mọi đặc tính. Cần bổ sung test đúng topology, read concern, transaction/session và retry policy.

### 16.3. Kiểm thử unknown outcome bằng fault injection

Tạo lỗi **sau khi server có thể commit nhưng trước khi client nhận ACK** trong môi trường test có kiểm soát. Kiểm tra:

- Client giữ trạng thái `UNKNOWN_OUTCOME`, không trả 404.
- Retry cùng `commandId` không tạo hiệu ứng ghi thứ hai.
- Kết quả command có thể tra cứu sau restart.
- Event outbox và read model không sinh side effect trùng.
- Số lần retry, timeout, xung đột và thời gian phục hồi có thể quan sát.

Đây là phép thử thiết kế độ tin cậy, không thay thế test hiệu năng hoặc test nghiệp vụ thông thường.

## 17. Quan sát, cảnh báo và quy trình xử lý

### 17.1. Chỉ số cần có

| Metric | Mục đích |
|---|---|
| `read_not_found_total` | Tỷ lệ truy vấn không tìm thấy, tách cache và nguồn |
| `unique_conflict_total` | Xung đột khóa theo operation/constraint |
| `conditional_not_applied_total` | Tỷ lệ CAS/LWT không áp dụng |
| `idempotent_replay_total` | Số command lặp đã được nhận diện và trả kết quả |
| `unknown_write_outcome_total` | Lệnh ghi chưa xác định kết quả do timeout |
| `store_timeout_total` | Sự cố kết nối hoặc deadline, không trộn với not found |
| `repository_latency_p95/p99` | Phát hiện tranh chấp và nghẽn kho |
| `projection_lag_p95/p99` | Phân biệt “không có ở cache” với “chưa đồng bộ” |

Chỉ dùng nhãn metric cardinality hữu hạn: `database`, `operation`, `result`, `constraint` khi constraint có số lượng ổn định. Không đưa `orderId`, `userId` hoặc email vào tag metric.

### 17.2. Khi lượng 404 hoặc conflict tăng bất thường

Một đợt tăng `NOT_FOUND` có thể do lỗi routing, query sai tenant, cache eviction, projection lag hoặc khách gọi ID không có. Không vội kết luận database mất dữ liệu.

Một đợt tăng duplicate có thể do client retry sau timeout, lỗi idempotency key hoặc có bot gửi yêu cầu lặp. Một đợt tăng `CONDITION_NOT_MET` có thể là cạnh tranh thật (nhiều người sửa cùng đơn), stale UI version hoặc logic transition lỗi.

Hướng điều tra:

1. Tách **source read** và **cache/read-model read**.
2. Kiểm tra mã command/event, trace tương ứng, nhưng không để lọt PII.
3. So sánh số request đầu vào, retry, timeout và error distribution.
4. Kiểm tra index/constraint, replica lag, connection pool, transaction contention.
5. Dùng dữ liệu và test có kiểm soát tái hiện race/timeout.

## 18. Bài tập ứng dụng: đặt đơn dưới tải đồng thời

**Bối cảnh:** ứng dụng Java phục vụ 2.000 request/s. MongoDB là nguồn có thẩm quyền cho đơn hàng; Redis cache đơn; Cassandra lưu timeline và Neo4j lưu quan hệ `Customer-BOUGHT-Product`. Hai người dùng có thể gửi yêu cầu tạo đơn cùng `externalOrderId`. Một người có thể thanh toán với version cũ; một số request timeout do mạng.

**Nhiệm vụ:**

1. Định nghĩa `NOT_FOUND`, `DUPLICATE_KEY`, `CONDITION_NOT_MET` theo **nguồn có thẩm quyền**, không theo cache.
2. Thiết kế unique index theo `tenantId + externalOrderId` trong MongoDB. Nếu cùng `externalOrderId` ở hai tenant được phép, `_id` phải được thiết kế thế nào?
3. Viết thao tác `updateOne` cho `status=PENDING`, `version=4`, cập nhật `PAID` và tăng version. Giải thích `matchedCount=0`.
4. Khi `GET order` trên Redis trả rỗng nhưng MongoDB còn bản ghi, chọn status API nào và vì sao?
5. Với Redis `SET NX`, phân biệt kết quả key đã tồn tại với connection timeout.
6. Trong Cassandra, nêu lý do `INSERT` thường không báo duplicate; dùng `IF NOT EXISTS` và đọc `[applied]` ra sao?
7. Trong Neo4j, thêm constraint định danh Order, rồi mô tả hai transaction cùng `CREATE` một ID sẽ được xử lý thế nào.
8. Xây chiến lược idempotency cho `PayOrder(commandId=cmd-77)`: sau timeout, kiểm tra điều gì trước retry?
9. Chọn HTTP status cho not found, duplicate, stale version và unavailable; nêu trường hợp nào cần dùng 412.
10. Viết ma trận test gồm **cạnh tranh tạo mới, cạnh tranh version, cache miss, timeout sau commit và event lặp**.

### Hướng giải gợi ý

- MongoDB là nguồn quyết định đơn có tồn tại và đã thanh toán chưa; Redis miss chỉ gây fallback/cache refresh. Không trả `404` nếu chỉ dựa vào Redis.
- Khóa định danh có thể là `_id` tổng hợp duy nhất theo tenant hoặc ID toàn cục khác; index `{tenantId:1,externalOrderId:1}` với `unique:true` bảo vệ business key.
- Điều kiện MongoDB: `{_id:id,status:"PENDING",version:4}` cùng update `{$set:{status:"PAID"},$inc:{version:1}}`. `matchedCount=0` không phân biệt chắc ID thiếu hay điều kiện sai.
- Redis `SET NX` trả không áp dụng khi key đã có; lỗi kết nối có exception, không phải cùng kết quả.
- Cassandra `IF NOT EXISTS` trả `[applied]=false` khi row đã có, còn timeout sau khi gửi LWT cần xử lý như kết quả chưa chắc chắn.
- Neo4j uniqueness constraint giúp chặn node trùng; chỉ lỗi đúng constraint mới được map thành duplicate business key.
- Sau timeout payment, tra cứu theo `commandId` ở nguồn/payment provider, không tự tạo lần thanh toán mới.
- API có thể dùng **404**, **409**, **412** khi có `If-Match` không đạt, và **503** khi store unavailable; mã domain trong response phải rõ ràng.

## 19. Checklist triển khai

1. **Nguồn có thẩm quyền:** `NOT_FOUND` được kết luận từ store/read policy nào?
2. **Unique constraint:** định nghĩa phạm vi tenant, khóa chính và trường tùy chọn đã đúng chưa?
3. **Đường tạo:** đã bỏ mô hình check-then-insert thiếu guard chưa?
4. **Conditional write:** filter/condition nằm trong **cùng lệnh** với update hay chưa?
5. **Kết quả driver:** phân biệt result không áp dụng với exception mạng/schema/permission chưa?
6. **Phân loại chính xác:** matched count/LWT applied có đủ chứng cứ để trả đúng 404/409 không?
7. **Idempotency:** có command ID ổn định và kiểm tra payload khi retry không?
8. **Unknown outcome:** sau timeout có tra cứu/đối soát, thay vì retry bừa bãi không?
9. **Cache/replica:** cache miss và stale read có được xử lý theo hợp đồng nhất quán không?
10. **HTTP:** đã tách 404, 409, 412, 503 và phản hồi bảo mật chưa?
11. **Observability:** đo not found, duplicate, condition failed, retries, p99 và projection lag chưa?
12. **Concurrency tests:** đã thử hai writer, failover và mất ACK sau commit chưa?

## 20. Ghi nhớ

**Không tìm thấy** nói về kết quả quan sát dữ liệu tại một read path; **trùng khóa** nói về ràng buộc duy nhất khi tạo dữ liệu; **điều kiện cập nhật không đạt** nói về một precondition không khớp ở thời điểm thao tác được thực thi. Đây là ba trạng thái khác nhau, và **timeout hoặc lỗi hạ tầng không được trá hình thành bất kỳ trạng thái nào trong ba trạng thái đó**.

Với ứng dụng Java truy cập **MongoDB, Redis, Cassandra và Neo4j**, hãy dùng đúng primitive của từng hệ: unique index/constraint, `SET NX`, LWT, CAS/version và transaction khi cần. Thiết kế port/adapter chuyển kết quả trung thực, bảo vệ invariants bằng **kiểm tra–ghi nguyên tử**, giữ idempotency khi retry và công bố read consistency rõ ràng. Một API đáng tin phải **trả đúng lý do, không nhân đôi tác dụng nghiệp vụ và có thể phục hồi khi không chắc lệnh đã commit hay chưa**.
