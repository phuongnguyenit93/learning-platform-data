# An toàn luồng và quy tắc chia sẻ tài nguyên của từng driver

## 1. Vì sao cùng là “kết nối NoSQL” nhưng cách chia sẻ lại khác nhau?

Một ứng dụng Java xử lý nhiều request cùng lúc: các request đồng thời đọc đơn hàng trong MongoDB, lấy cache từ Redis, truy vấn lịch sử sự kiện ở Cassandra và tìm quan hệ trong Neo4j. Nếu mỗi request tự tạo một client mới, ứng dụng tốn chi phí khởi tạo, mở quá nhiều kết nối và khó kiểm soát tải. Nếu mọi request cùng dùng một đối tượng **không an toàn luồng**, kết quả có thể lẫn trạng thái giao dịch, trả sai dữ liệu hoặc gây lỗi khó tái hiện.

Đây là nội dung nền tảng của chương **Kết nối và cấu hình** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**: khảo sát cách ứng dụng Java truy cập NoSQL dạng document, key-value, wide-column và graph bằng driver MongoDB, Redis, Cassandra, Neo4j; đồng thời thiết kế đọc/ghi có cân nhắc chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.

Mục tiêu của bài:

- Phân biệt **thread safety của đối tượng driver**, **vòng đời tài nguyên** và **tính nguyên tử của thao tác nghiệp vụ**.
- Biết đối tượng nào nên dùng chung trong toàn ứng dụng, đối tượng nào phải tạo/mượn riêng cho từng request hay transaction.
- Sử dụng MongoDB Java Driver, Jedis/Lettuce, Cassandra Java Driver và Neo4j Java Driver mà không chia sẻ sai cursor, session hoặc transaction.
- Cấu hình và vận hành connection pool theo tải thực tế, tránh mở kết nối mới mỗi lần gọi hoặc sử dụng pool quá tải.
- Xử lý timeout, retry, thao tác bất đồng bộ và shutdown mà không làm thất thoát kết nối hay sai dữ liệu.

> **Nguyên tắc mở đầu:** “Một client được phép gọi đồng thời từ nhiều luồng” **không có nghĩa** “mọi đối tượng được tạo từ client đều được phép chia sẻ giữa các luồng”, càng không có nghĩa hai thao tác liên tiếp của ứng dụng tự biến thành một giao dịch nguyên tử.

## 2. Cần phân biệt những loại đối tượng nào?

Khi đọc tài liệu của driver, nên phân loại rõ:

| Loại đối tượng | Trách nhiệm | Vòng đời thường gặp |
|---|---|---|
| **Client / driver / cluster session** | Quản lý cấu hình, topology, kết nối và định tuyến tới database | Tạo khi ứng dụng khởi động, dùng lại cho nhiều request, đóng lúc shutdown |
| **Pool** | Giữ và tái sử dụng các kết nối vật lý; giới hạn lượng kết nối đồng thời | Tạo một lần cho nhóm endpoint/cấu hình tương ứng |
| **Connection / lease** | Đường thực thi lệnh; có thể là kết nối tự quản hoặc tài nguyên mượn từ pool | Tùy driver: có loại chia sẻ được, có loại phải mượn riêng rồi trả |
| **Database / collection handle** | Đối tượng tham chiếu tới database, collection hoặc bảng | Thường có thể dùng lại nếu tài liệu driver xác nhận an toàn luồng |
| **Logical session / transaction** | Lưu trạng thái ngữ cảnh đọc/ghi, bookmark, transaction hoặc causality | Thường gắn với một đơn vị công việc, không được đưa cho nhiều luồng dùng đồng thời |
| **Cursor / result stream / builder** | Trạng thái duyệt từng kết quả hoặc chuẩn bị câu lệnh | Thường cục bộ của một thao tác; không chia sẻ tùy tiện |

Hai khái niệm hay bị lẫn:

**An toàn luồng (thread-safe):** đối tượng hỗ trợ nhiều luồng truy cập đồng thời mà không làm hỏng trạng thái nội bộ của chính nó, trong phạm vi bảo đảm của API.

**An toàn nghiệp vụ:** toàn bộ quy trình “đọc số dư → kiểm tra → trừ tiền”, hay “đọc tồn kho → giữ hàng”, vẫn phải đúng khi hai request chạy song song. Một connection an toàn luồng **không tự bảo đảm** điều này; cần cập nhật có điều kiện, transaction, idempotency hoặc cơ chế nhất quán được thiết kế riêng.

Ví dụ, một `MongoCollection` có thể chia sẻ để hai luồng cùng gọi `updateOne`; nhưng nếu cả hai luồng đều “đọc phiên bản 7 rồi ghi phiên bản 8” mà không có điều kiện về phiên bản, chúng vẫn có thể gây mất cập nhật ở mức nghiệp vụ.

## 3. Bảng quy tắc nhanh cho bốn hệ NoSQL

Các quy tắc sau áp dụng cho những **API Java thông dụng** của từng driver, không phải khẳng định chung cho mọi phiên bản hoặc mọi wrapper tự viết.

| Công nghệ / đối tượng | Chia sẻ đồng thời? | Quy tắc sử dụng |
|---|---|---|
| **MongoDB `MongoClient`** (sync driver) | **Có** | Tạo một lần cho mỗi cấu hình/cluster logic, dùng lại; client tự quản lý pool |
| MongoDB `MongoDatabase`, `MongoCollection` | **Có** | Có thể lưu trong repository, gọi từ nhiều request |
| MongoDB `ClientSession`, transaction | **Không** | Tạo session riêng cho đơn vị công việc; không dùng đồng thời một session trên nhiều luồng |
| MongoDB `MongoCursor` | **Không** | Duyệt trong phạm vi thao tác; đóng cursor khi không tiêu thụ hết |
| **Jedis `JedisPool`** | **Có** | Dùng chung pool; mượn `Jedis` riêng cho mỗi lượt làm việc, đóng để trả pool |
| Jedis `Jedis` truyền thống | **Không** | Không đưa cùng một instance cho nhiều thread chạy lệnh |
| Jedis `JedisPooled` | **Có** | API quản lý pool nội bộ; dùng chung đối tượng và đóng khi shutdown |
| **Lettuce `RedisClient`, `RedisClusterClient`** | **Có** | Dùng chung client, quản lý tài nguyên I/O tập trung |
| Lettuce `StatefulRedisConnection` | **Có, trong phạm vi API thông thường** | Có thể dùng chung cho lệnh độc lập; transaction, lệnh blocking và Pub/Sub cần xem xét connection chuyên biệt |
| **Cassandra `CqlSession`** (Java Driver 4.x API) | **Có** | Tạo một lần cho cấu hình/cluster logic; driver quản lý kết nối tới các node |
| Cassandra `PreparedStatement` | **Có** | Prepare một lần, tái sử dụng; tạo bound values riêng cho lần thực thi |
| Cassandra `BoundStatementBuilder`, trạng thái duyệt kết quả | **Không nên chia sẻ** | Xây câu lệnh và duyệt kết quả trong luồng xử lý riêng |
| **Neo4j `Driver`** | **Có** | Một `Driver` dùng chung, giữ pool, đóng lúc shutdown |
| Neo4j `Session`, `Transaction`, `Result` | **Không** | Mỗi request/đơn vị công việc tự tạo session; tiêu thụ result trước khi đóng transaction/session |

**Cần xem lại tài liệu driver đúng phiên bản đang dùng** khi chọn API async/reactive, pool config và khi nâng cấp major version. Thread safety của một driver thường được công bố theo **lớp cụ thể**, không phải theo tên sản phẩm MongoDB, Redis, Cassandra hoặc Neo4j nói chung.

## 4. MongoDB Java Driver: dùng chung `MongoClient`, tách `ClientSession`

### 4.1. `MongoClient` đã quản lý pool

Với **MongoDB Java Sync Driver**, `MongoClient` là đối tượng dùng chung an toàn luồng. Nó quản lý kết nối, topology và định tuyến; `MongoDatabase` và `MongoCollection` cũng là các handle an toàn để repository giữ và dùng lại.

~~~mermaid
flowchart TB
    A["Khởi động ứng dụng Java"]
    B["MongoClient dùng chung\ncùng pool bên trong driver"]
    C["OrderRepository: MongoCollection"]
    D1["Request A: find/update"]
    D2["Request B: find/update"]
    D3["Request C: transaction + ClientSession riêng"]
    P["MongoDB server / replica set"]
    A --> B --> C
    C --> D1
    C --> D2
    C --> D3
    D1 --> P
    D2 --> P
    D3 --> P
~~~

Ví dụ tạo client một lần ở composition root (điểm khởi tạo tài nguyên):

~~~java
import com.mongodb.ConnectionString;
import com.mongodb.MongoClientSettings;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;

import java.util.concurrent.TimeUnit;

public final class MongoResources {
    public static MongoClient createClient(String uri) {
        MongoClientSettings settings = MongoClientSettings.builder()
                .applyConnectionString(new ConnectionString(uri))
                .applyToConnectionPoolSettings(pool -> pool
                        .maxSize(80)
                        .maxWaitTime(2, TimeUnit.SECONDS))
                .build();

        return MongoClients.create(settings);
    }
}
~~~

Giá trị `80` và `2 giây` chỉ là **tham số minh họa**, không phải ngưỡng được khuyến nghị cho mọi hệ thống. Trên replica set hay sharded cluster, pool/connection có thể được quản lý theo các server tương ứng; đừng lấy giới hạn pool trong một client làm “tổng số kết nối MongoDB cho toàn bộ cụm”.

Một repository có thể giữ handle collection:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import java.util.Optional;

import static com.mongodb.client.model.Filters.eq;

public final class OrderRepository {
    private final MongoCollection<Document> orders;

    public OrderRepository(MongoClient client) {
        this.orders = client.getDatabase("commerce").getCollection("orders");
    }

    public Optional<Document> findById(String orderId) {
        return Optional.ofNullable(
                orders.find(eq("_id", orderId)).first()
        );
    }
}
~~~

Repository này có thể được gọi từ nhiều request. Khi truy vấn đơn giản bằng `first()`, driver xử lý tài nguyên cho thao tác đó. Với cursor dài hoặc cursor có thể chưa được duyệt hết, hãy **đóng tường minh**:

~~~java
import com.mongodb.client.MongoCursor;
import org.bson.Document;

try (MongoCursor<Document> cursor = orders.find().iterator()) {
    while (cursor.hasNext()) {
        Document order = cursor.next();
        // Xử lý order ở phạm vi này.
    }
}
~~~

Đối tượng `MongoCursor` có trạng thái “đang ở phần tử thứ mấy”; không đưa cùng cursor vào nhiều tác vụ để cùng gọi `next()`. Nếu cần xử lý song song, hãy chia việc bằng truy vấn/phân vùng rõ ràng và kiểm soát số request, không chia sẻ cursor.

### 4.2. Session/transaction có phạm vi riêng

`ClientSession` lưu trạng thái transaction, causal consistency và thông tin phiên. **Không thực hiện các thao tác song song trên cùng một session/transaction**. Một request có thể tạo session riêng, dùng hết nó rồi đóng:

~~~java
import com.mongodb.client.ClientSession;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

public final class OrderCommand {
    private final MongoClient client;
    private final MongoCollection<Document> orders;

    public OrderCommand(MongoClient client) {
        this.client = client;
        this.orders = client.getDatabase("commerce").getCollection("orders");
    }

    public boolean markPaid(String id, long expectedVersion) {
        try (ClientSession session = client.startSession()) {
            return session.withTransaction(() -> {
                var result = orders.updateOne(
                        session,
                        and(eq("_id", id), eq("status", "PENDING"),
                            eq("version", expectedVersion)),
                        combine(set("status", "PAID"), inc("version", 1))
                );
                return result.getModifiedCount() == 1;
            });
        }
    }
}
~~~

Mục đích của đoạn mã là minh họa **scope của session** và cập nhật có điều kiện; trong sản phẩm thực cần xác định hành vi khi transaction được retry, tính idempotency của lệnh nghiệp vụ và cách xử lý lỗi commit không rõ kết quả. Giao dịch MongoDB cần triển khai hỗ trợ transaction; nếu chỉ cập nhật một document đơn lẻ thì một thao tác ghi trên document đó vốn đã có tính nguyên tử, chưa chắc cần mở transaction.

Không giữ `ClientSession` trong field singleton của service. Nếu cần chuyển công việc sang luồng khác hoặc dùng API async, phải quản lý toàn bộ chuỗi thực thi theo hợp đồng của driver; không chia sẻ cùng session cho các lệnh chạy chồng nhau.

## 5. Redis: Jedis và Lettuce có hai mô hình chia sẻ khác nhau

### 5.1. Jedis: mượn `Jedis` từ pool rồi trả lại

Trong cách sử dụng Jedis truyền thống, `Jedis` đại diện cho một kết nối có trạng thái và **không nên dùng đồng thời bởi nhiều luồng**. Nếu nhiều request cùng gọi `get` và `set` trên một instance này, nguy cơ lỗi giao thức/lẫn câu trả lời hoặc tình trạng kết nối khó kiểm soát có thể xuất hiện.

Mô hình phù hợp là giữ một `JedisPool` ở cấp ứng dụng và mượn resource theo từng thao tác hoặc đơn vị làm việc:

~~~java
import redis.clients.jedis.Jedis;
import redis.clients.jedis.JedisPool;

public final class RedisCache {
    private final JedisPool pool;

    // Pool được tạo một lần ở cấu hình ứng dụng.
    public RedisCache(JedisPool pool) {
        this.pool = pool;
    }

    public String get(String key) {
        try (Jedis jedis = pool.getResource()) {
            return jedis.get(key);
        } // close() trả kết nối về pool.
    }

    public void put(String key, String value) {
        try (Jedis jedis = pool.getResource()) {
            jedis.setex(key, 60, value);
        }
    }
}
~~~

**Không đóng `JedisPool` sau mỗi thao tác**: chỉ đóng pool khi shutdown hoặc khi thay cấu hình tài nguyên. Trong mã này, `try-with-resources` đóng lease `Jedis` ngay cả khi lệnh ném exception, tránh rò rỉ kết nối.

Nếu dùng API `JedisPooled` của Jedis hiện đại, đối tượng pooled có thể **dùng chung** cho nhiều luồng và tự quản lý pool; lúc đó không cần tự mượn một `Jedis` cho từng `get`. Phải phân biệt `JedisPooled` (chia sẻ được) và một `Jedis` connection raw (không chia sẻ được).

### 5.2. Lettuce: client và stateful connection có thể chia sẻ cho lệnh độc lập

Lettuce dựa trên cơ chế I/O bất đồng bộ (Netty). `RedisClient` được thiết kế an toàn luồng; `StatefulRedisConnection` cũng có thể chia sẻ giữa nhiều luồng cho **những lệnh Redis độc lập thông thường**, vì connection thực hiện multiplex các lệnh.

~~~java
import io.lettuce.core.api.StatefulRedisConnection;

public final class LettuceCache {
    private final StatefulRedisConnection<String, String> connection;

    public LettuceCache(StatefulRedisConnection<String, String> connection) {
        this.connection = connection;
    }

    public String find(String key) {
        return connection.sync().get(key);
    }
}
~~~

Tuy nhiên, “connection chia sẻ được” **không có nghĩa mọi chuỗi lệnh ghép với nhau đều độc lập**. Với `MULTI/EXEC`, `WATCH`, lệnh chặn như `BLPOP`, Pub/Sub hoặc chế độ đặc biệt có state, hãy dùng **connection riêng** và giao thức xử lý đúng cho chế độ đó. Các lệnh từ hai request đi chung một connection có thể bị xen kẽ trong chuỗi transaction nếu ứng dụng không cô lập chúng.

Chẳng hạn, không nên để hai request bất kỳ thay phiên gửi:

~~~text
Request A: MULTI
Request B: SET session:B ...
Request A: INCR counter:A
Request A: EXEC
~~~

Ở đây, transaction state thuộc connection, nên thao tác của request B có thể ảnh hưởng/đi vào transaction sai ngữ cảnh. Khắc phục bằng connection chuyên dụng cho chuỗi transaction, hoặc dùng một script/primitive phù hợp để thực hiện nguyên tử khi cần.

**Luồng I/O và blocking:** với Lettuce async/reactive, callback hoặc chuỗi xử lý không nên chặn event-loop bằng `Thread.sleep`, gọi HTTP blocking hoặc `Future.get()` không phù hợp. Nếu ứng dụng dùng API synchronous, cũng cần tách nó khỏi event-loop của framework reactive. Phân biệt *thread-safe* với *non-blocking*: một API có thể dùng chung an toàn nhưng vẫn khiến thread gọi phải chờ kết quả.

### 5.3. So sánh nhanh

| Câu hỏi | Jedis truyền thống | JedisPooled | Lettuce |
|---|---|---|---|
| Đối tượng chia sẻ chính | `JedisPool` | `JedisPooled` | `RedisClient`; stateful connection thông thường |
| Mỗi request lấy kết nối ra sao? | `pool.getResource()`, xong `close()` | Pooled API mượn/trả nội bộ | Có thể chia sẻ một connection cho lệnh độc lập; dùng riêng cho các chế độ cần state |
| Kỹ thuật I/O thường dùng | Đồng bộ | Đồng bộ qua pool | Sync, async, reactive |
| Rủi ro đặc trưng | Chia sẻ raw `Jedis`; quên trả resource | Đóng pooled client quá sớm; pool quá tải | Chặn event-loop; dùng chung connection cho transaction/blocking |

Không lựa chọn Jedis hay Lettuce chỉ dựa trên nhận xét “driver nào thread-safe hơn”. Cần xét mô hình framework (servlet hoặc reactive), lượng request đồng thời, pool, loại lệnh và cách quản lý tài nguyên.

## 6. Cassandra Java Driver: `CqlSession` chia sẻ, câu lệnh mỗi request tự dựng

### 6.1. Một `CqlSession` xử lý nhiều request đồng thời

Trong **Apache Cassandra Java Driver 4.x API**, `CqlSession` là đối tượng an toàn luồng, đủ cho nhiều luồng gọi `execute` hoặc `executeAsync` song song. Driver quản lý kết nối và khả năng multiplex request đến các node. Tạo một `CqlSession` mỗi HTTP request gây tốn chi phí khám phá topology, thiết lập kết nối và làm số lượng tài nguyên tăng khó kiểm soát.

`PreparedStatement` có thể chuẩn bị lúc khởi tạo repository và chia sẻ. Mỗi lời gọi tạo một `BoundStatement` với bộ tham số riêng; nếu cần dùng builder thì tạo `BoundStatementBuilder` **riêng cho mỗi request**, tránh sửa cùng builder từ nhiều luồng.

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

import java.util.Optional;
import java.util.UUID;

public final class EventRepository {
    private final CqlSession session; // Được inject ở cấp ứng dụng.
    private final PreparedStatement findById; // Chuẩn bị một lần.

    public EventRepository(CqlSession session) {
        this.session = session;
        this.findById = session.prepare(
                "SELECT payload FROM events_by_id WHERE event_id = ?"
        );
    }

    public Optional<String> findPayload(UUID eventId) {
        Row row = session.execute(findById.bind(eventId)).one();
        return row == null
                ? Optional.empty()
                : Optional.ofNullable(row.getString("payload"));
    }
}
~~~

Ví dụ giả định bảng `events_by_id` có primary key `event_id`. Driver và bảng phải được cấu hình trước trong ứng dụng. Phần ánh xạ dữ liệu, retry và logging là trách nhiệm riêng của chương trình thực tế.

### 6.2. Async không có nghĩa tùy ý chia sẻ trạng thái request

`session.executeAsync(...)` trả về kết quả bất đồng bộ, cho phép ứng dụng phối hợp nhiều thao tác mà không chiếm một thread chỉ để chờ I/O. Nhưng cần:

- Giữ `CqlSession` sống cho đến khi các tác vụ sử dụng nó hoàn tất; không đóng giữa chừng khi request còn tác vụ.
- Không dùng chung builder đang thay đổi tham số giữa các tác vụ.
- Không đưa đối tượng duyệt kết quả có trạng thái sang nhiều luồng và giả định việc phân trang tự an toàn.
- Giới hạn số thao tác đồng thời và số trang đang nạp; xử lý timeout, hủy request và các trạng thái lỗi.

Async chỉ thay đổi cách chờ I/O; nó không biến thao tác `INSERT`/`UPDATE` của nhiều request thành giao dịch trên nhiều partition.

### 6.3. Một session dùng chung không đồng nghĩa một kết nối vật lý

Cassandra driver có thể mở các kết nối đến nhiều node và gửi nhiều request qua mỗi connection. Pool size, connection count, giới hạn in-flight request và queue phụ thuộc cấu hình/phiên bản driver. Vì vậy không nên mặc định “100 request đồng thời cần 100 `CqlSession`”.

Trước khi tăng pool, cần kiểm tra query có đi đúng partition key, giới hạn đọc/ghi, replication factor, consistency level, thời gian phản hồi của node và số thao tác đang chờ. Session dùng chung giúp giảm overhead kết nối; hiệu quả truy vấn vẫn phụ thuộc mô hình dữ liệu wide-column và phân phối partition.

## 7. Neo4j Java Driver: chia sẻ `Driver`, tạo `Session` theo công việc

### 7.1. Driver khác session

`org.neo4j.driver.Driver` an toàn luồng và quản lý connection pool. Ứng dụng thường tạo một `Driver` cho database endpoint/cấu hình bảo mật rồi giữ tới shutdown.

Ngược lại, `Session` là ngữ cảnh logic **không thread-safe**. Nó nhẹ hơn driver, được tạo theo request hoặc đơn vị công việc. `Transaction` và `Result` cũng gắn vào phạm vi thực thi; không chuyển cùng một session/transaction cho hai thread cùng thao tác.

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;

import static org.neo4j.driver.Values.parameters;

public final class ProductGraphRepository {
    private final Driver driver; // Dùng chung toàn ứng dụng.

    public ProductGraphRepository(Driver driver) {
        this.driver = driver;
    }

    public String findProductName(String productId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase("neo4j"))) {
            return session.executeRead(tx -> {
                Result result = tx.run(
                        "MATCH (p:Product {id: $id}) " +
                        "RETURN p.name AS name",
                        parameters("id", productId)
                );
                return result.hasNext()
                        ? result.next().get("name").asString()
                        : null;
            });
        }
    }
}
~~~

`executeRead` / `executeWrite` là API transaction quản lý của Neo4j Java Driver 5.x; callback có thể được driver **chạy lại** khi gặp lỗi transient thuộc diện retry. Vì vậy callback không được thực hiện tác dụng bên ngoài không idempotent (ví dụ gửi email, trừ tiền ở hệ khác) mà không có cơ chế an toàn khi chạy lại.

Lưu ý thêm:

- Với query cần consistency sau một ghi ở session trước, cần xem xét **bookmark manager** hoặc cơ chế causal consistency thích hợp; không mặc định đọc từ một session bất kỳ đã thấy mọi ghi mới nhất.
- Kết quả có thể được tải theo luồng. Nếu trả ra một `Result` sau khi session/transaction đã đóng, phía gọi có thể không đọc được như mong muốn. Hãy materialize kết quả cần dùng trong scope.
- Nếu gọi async/reactive, session phải sống đến khi các future/stream kết thúc. `try-with-resources` kiểu blocking không thể bọc quanh thao tác async rồi đóng ngay trước khi tương lai hoàn tất.
- Đặt rõ database đích khi có nhiều database để tránh truy cập sai nơi hoặc chi phí định tuyến không cần thiết.

### 7.2. Vì sao không dùng `ThreadLocal<Session>`?

`ThreadLocal` không bảo đảm vòng đời một request khi dùng servlet async, thread pool, virtual thread hoặc reactive flow. Một worker thread có thể xử lý nhiều request liên tiếp, khiến session chưa được dọn dẹp bị dùng lại sai ngữ cảnh; luồng xử lý cũng có thể chuyển thread.

Mô hình dễ kiểm soát hơn là **session nằm trong phạm vi phương thức hoặc trong một unit of work có vòng đời tường minh**, được đóng sau khi dữ liệu/kết quả đã xử lý xong.

## 8. Mô hình vòng đời tài nguyên trong ứng dụng Java

Một cấu trúc gợi ý:

~~~mermaid
flowchart TD
    START["Application startup"]
    RES["Resource registry / Dependency Injection"]
    M["MongoClient"]
    R["JedisPool / JedisPooled\nhoặc RedisClient + Lettuce connection"]
    C["CqlSession"]
    N["Neo4j Driver"]
    SERVICE["Repository / Service dùng chung"]
    REQ["Request hoặc tác vụ"]
    SCOPE["Tài nguyên cục bộ: Jedis lease,\nMongo ClientSession, Neo4j Session,\ncursor, transaction, builder"]
    END["Graceful shutdown"]
    START --> RES
    RES --> M
    RES --> R
    RES --> C
    RES --> N
    M --> SERVICE
    R --> SERVICE
    C --> SERVICE
    N --> SERVICE
    SERVICE --> REQ --> SCOPE
    RES --> END
~~~

Tư duy vận hành:

1. **Startup:** đọc URI, chứng thực, TLS, timeout, pool settings; tạo và kiểm tra client/session dùng chung. Không ghi password hoặc URI chứa credentials ra log.
2. **Request:** service/repository dùng client/pool chung; chỉ mượn hoặc tạo các đối tượng ngắn hạn mà driver yêu cầu.
3. **Complete/failure:** đóng cursor/session/lease trong `finally` hoặc `try-with-resources`, kể cả khi exception; với async, chỉ đóng sau khi future/stream kết thúc.
4. **Shutdown:** ngừng nhận công việc mới, cho công việc đang chạy kết thúc trong thời hạn đã đặt, sau đó đóng client, pool và session dùng chung **một lần**.

Nếu dùng Spring, có thể đăng ký `MongoClient`, `JedisPool`/`JedisPooled` hoặc `RedisClient`, `CqlSession` và `Driver` thành các bean singleton có lifecycle shutdown tương ứng. **Singleton của dependency injection chỉ nói có một instance trong container**: không tự biến `ClientSession` hay `Neo4j Session` thành an toàn luồng. Không đăng ký những đối tượng này thành singleton.

### 8.1. Ví dụ quản lý một pool Jedis với Spring

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import redis.clients.jedis.HostAndPort;
import redis.clients.jedis.JedisPool;

@Configuration
public class CacheConfiguration {
    @Bean(destroyMethod = "close")
    public JedisPool jedisPool() {
        // localhost:6379 chỉ là ví dụ chạy local;
        // production cần URI/credentials/TLS từ cấu hình bảo mật.
        return new JedisPool(new HostAndPort("localhost", 6379));
    }
}
~~~

Ở deployment thực, cấu hình host, chứng thực, TLS, pool size, connect/read timeout qua cơ chế configuration/secret của hệ thống. Không hardcode endpoint production trong mã nguồn. Nếu dùng Spring Data hoặc framework khác, lớp trừu tượng có thể quản lý pool thay ứng dụng; cần hiểu ownership để tránh tạo thêm driver song song không chủ ý.

### 8.2. Tính toán pool theo workload

Phép gần đúng từ Little's Law:

\[
\text{Số request đang thực hiện đồng thời trung bình}
\approx
\text{throughput (request/giây)}
\times
\text{thời gian xử lý (giây)}
\]

Ví dụ: 250 request/giây và mỗi thao tác phụ thuộc Redis mất trung bình 0,04 giây, số thao tác đang chờ hoàn tất trung bình khoảng `250 × 0,04 = 10`. Đây **không phải** công thức đặt `maxPoolSize=10`: tải dồn cục, p99, blocking, số lệnh/request, multiplex và số instance ứng dụng có thể làm nhu cầu khác đi rất nhiều.

Trước khi thay cấu hình pool, phải xem:

- **Pool wait time:** bao lâu phải đợi mượn connection; có timeout hay số request bị từ chối không?
- **Active/idle connections:** có lãng phí kết nối hoặc rò rỉ resource không?
- **In-flight commands / queue:** các lệnh có bị dồn hàng chờ hoặc vượt khả năng downstream không?
- **Số instance và số node:** 20 instance, mỗi instance có pool kết nối tới nhiều node, có thể tạo tổng kết nối lớn hơn tưởng tượng.
- **Latency theo percentile:** tăng pool khi database đã chậm có thể chỉ làm tải dồn xuống database và giảm ổn định.

Không tăng pool một cách vô hạn để tránh timeout. Cần điều chỉnh đồng thời concurrency limit ở ứng dụng, tốc độ request, timeout, cache, query/index và năng lực của database.

## 9. Các lỗi phổ biến khi chia sẻ tài nguyên

| Mẫu sai | Vì sao rủi ro | Mẫu đúng hơn |
|---|---|---|
| Gọi `MongoClients.create(...)` mỗi HTTP request | Tạo pool/topology mới liên tục, tăng kết nối và chi phí khởi tạo | Tạo `MongoClient` một lần và inject vào repository |
| Giữ `ClientSession` làm field singleton | Các request có thể cùng dùng một session/transaction | Session riêng cho mỗi transaction hoặc đơn vị công việc |
| Dùng cùng một `Jedis` raw cho tất cả luồng | Instance raw không bảo đảm an toàn dùng đồng thời | Dùng chung `JedisPool`, mượn `Jedis` per operation; hoặc `JedisPooled` |
| Mượn `Jedis` nhưng quên `close()` khi lỗi | Rò rỉ lease, pool cạn và request phải chờ | `try-with-resources` bao quanh scope |
| Dùng chung Lettuce connection để chạy `MULTI/EXEC` của nhiều request | Lệnh có thể xen kẽ trong transaction state của connection | Connection chuyên biệt hoặc thao tác nguyên tử thay thế |
| Chạy gọi blocking trong callback event-loop | Chặn xử lý nhiều tác vụ I/O không liên quan | Dùng async/nonblocking xuyên suốt hoặc chuyển sang executor thích hợp |
| Tạo `CqlSession` mới cho mỗi câu CQL | Quá nhiều kết nối/topology handshake | Tạo một session lâu dài, dùng chung |
| Giữ `BoundStatementBuilder` dùng lại giữa các request | Hai luồng sửa tham số builder gây lẫn dữ liệu | Bound/builder cục bộ mỗi lần gọi |
| Dùng một `Neo4j Session` làm field repository | Session không an toàn luồng, transaction lẫn nhau | Chia sẻ `Driver`, mở session mới theo unit of work |
| Trả `Neo4j Result` khỏi method sau khi đóng session | Result còn phụ thuộc session/transaction để nạp dữ liệu | Ánh xạ sang DTO/collection trong scope |
| Đóng client/pool chung sau mỗi operation | Request khác đang dùng bị cắt kết nối | Chỉ đóng resource chung khi graceful shutdown |
| Tự retry mọi lệnh ghi khi timeout | Có thể ghi trùng dù lần trước đã thành công | Idempotency key, điều kiện phiên bản, xử lý lỗi theo semantics |

## 10. Luồng, kết nối và giao dịch là ba ranh giới riêng

### 10.1. Một request có thể dùng nhiều luồng

Các framework Java hiện đại có thể chạy request trên servlet thread, worker pool, virtual thread hoặc reactive event-loop. Một request bắt đầu ở luồng A không bắt buộc kết thúc tại luồng A. Vì vậy, quản lý vòng đời resource bằng **phạm vi logic** (request, transaction, async pipeline), thay vì mặc định một thread đại diện vĩnh viễn cho một request.

Một executor với nhiều luồng giúp tăng concurrency, nhưng không làm đối tượng driver không an toàn luồng trở nên an toàn. Ngược lại, một client an toàn luồng có thể chia sẻ ngay cả khi luồng xử lý chuyển đổi.

### 10.2. Một transaction cần nguyên tử, không chỉ thread-safe

Ví dụ: service thực hiện:

~~~text
1. GET stock:SKU-42 -> 5
2. Nếu >= 1 thì trừ đi 1
3. UPDATE stock:SKU-42 -> 4
~~~

Hai request có thể cùng đọc `5` rồi cùng ghi `4`, làm mất một lần trừ dù toàn bộ network client đều thread-safe. Cách sửa phụ thuộc kho có thẩm quyền: MongoDB `updateOne` với điều kiện tồn kho và `$inc`, Redis Lua/primitive nguyên tử cho thao tác phù hợp, Cassandra conditional update khi cần và chấp nhận chi phí LWT, Neo4j transaction với quy tắc concurrency cần thiết.

**Không thể suy diễn:** “Tôi dùng thread-safe `MongoClient` nên cả quy trình này an toàn”. Thread safety giải quyết trạng thái của **đối tượng Java**, còn invariant nghiệp vụ giải quyết bằng hợp đồng ghi của **database**.

### 10.3. Gọi nhiều database không tạo giao dịch chung

MongoDB `ClientSession` không bao trùm Redis, Cassandra và Neo4j. Neo4j transaction không tự rollback một lệnh Cassandra vừa thành công. Một dịch vụ Java dùng chung bốn driver có thể có bốn cơ chế commit riêng.

Nếu nghiệp vụ cần đồng bộ dữ liệu dẫn xuất sang nhiều nơi, có thể dùng transactional outbox, CDC, hàng đợi, idempotent consumer và đối soát; phải chấp nhận/giám sát độ trễ đồng bộ theo thiết kế. Việc chọn một client/pool dùng chung **không thay thế** thiết kế nhất quán xuyên hệ thống.

## 11. Timeout, retry, backpressure và shutdown

### 11.1. Phân biệt các loại timeout

| Tình huống | Ý nghĩa | Hướng xử lý |
|---|---|---|
| **Connect timeout** | Chưa tạo được connection đến server | Xem mạng/TLS/DNS/availability; giới hạn thời gian thử |
| **Pool acquisition timeout** | Đợi quá lâu để được mượn connection | Tìm nguyên nhân rò rỉ lease, pool cạn hoặc concurrency vượt khả năng |
| **Request/read timeout** | Lệnh đã gửi nhưng chưa có phản hồi trong hạn | Phân biệt query chậm, mạng lỗi, server quá tải; không mặc định ghi chưa xảy ra |
| **Application deadline** | Toàn bộ request không còn thời gian phục vụ | Chặn chuỗi retry kéo dài; hủy/giải phóng tác vụ đúng khả năng API |
| **Graceful shutdown deadline** | Ứng dụng có giới hạn thời gian để dừng | Ngừng nhận request mới, drain công việc, rồi đóng shared resources |

**Timeout khi ghi không nói chắc được lệnh đã ghi hay chưa.** Lệnh có thể đã commit ở server nhưng response bị mất. Retry mù quáng có thể tạo đơn hai lần hoặc trừ tiền nhiều lần.

### 11.2. Retry chỉ an toàn khi thao tác có semantics rõ ràng

Những nguyên tắc quan trọng:

- Với **đọc**, retry có giới hạn thường dễ kiểm soát hơn, nhưng vẫn phải xét tải, mức nhất quán và deadline.
- Với **ghi**, xác định idempotency key, điều kiện phiên bản hoặc API hỗ trợ retryable writes/transaction retry trong phạm vi tương ứng.
- Không gắn retry vòng ngoài một cách tùy tiện lên callback mà driver có thể tự retry; phải hiểu số lần thực thi và tác dụng phụ bên ngoài.
- Dùng backoff có jitter, giới hạn số retry và giữ một deadline chung; tránh “retry storm” khi database đã quá tải.
- Nếu pool đã cạn, dừng nhận hoặc giảm concurrency ở tầng ứng dụng thường là giải pháp an toàn hơn tăng vô hạn hàng chờ.

### 11.3. Quản lý bất đồng bộ có sở hữu rõ ràng

Trong Java, đoạn sau là một **lỗi vòng đời** khi sử dụng resource ngắn hạn:

~~~java
// Sai về ý tưởng: future vẫn chạy sau khi scope đã đóng.
try (Session session = driver.session()) {
    return startAsyncWorkUsing(session);
}
~~~

Khi rời khỏi `try`, session bị đóng trong khi công việc async có thể chưa chạy xong. Cách đúng là quản lý session trong callback/finalizer của chuỗi async, đóng nó sau completion/error/cancel; dùng API async/reactive của driver cùng hình thức cleanup phù hợp. Với Neo4j Sync `Session`, tránh dùng nó tùy tiện để thực hiện tác vụ song song trong nhiều thread.

Nếu cần chuyển đổi giữa blocking và reactive, phải có lớp chuyển đổi rõ ràng và biết ai chịu trách nhiệm giải phóng resource; không giữ một connection mượn từ pool trong hàng chờ async kéo dài mà không có giới hạn.

## 12. Thiết kế cấu hình và vận hành an toàn

### 12.1. Cấu hình theo tài nguyên, không rải rác trong mỗi repository

Một cấu hình nên có tên/đơn vị rõ ràng:

~~~yaml
# Ví dụ khái niệm: key do ứng dụng tự định nghĩa, không phải
# cấu hình chuẩn dùng chung cho mọi driver.
nosql:
  mongo:
    uri: "${MONGO_URI}"
    pool-max-size: 80
    pool-wait-timeout-ms: 2000
  redis:
    uri: "${REDIS_URI}"
    operation-timeout-ms: 1000
  cassandra:
    contact-points: "${CASSANDRA_CONTACT_POINTS}"
    local-datacenter: "${CASSANDRA_DC}"
  neo4j:
    uri: "${NEO4J_URI}"
    database: "neo4j"
    acquisition-timeout-ms: 2000
~~~

Các giá trị thời gian/pool chỉ để minh họa cách biểu diễn **đơn vị cấu hình**. Muốn áp dụng phải ánh xạ từng key sang API cấu hình driver cụ thể, kiểm tra phiên bản và đo tải. Đặc biệt, driver thường có tên timeout khác nhau và có thể cần đồng thời connect, request, acquisition và overall deadline.

Bảo vệ URI, username, password, certificate/TLS và authentication token qua secret manager hoặc cơ chế cấu hình an toàn; không in toàn bộ connection string trong log hay exception báo ra API. Tài nguyên được chia sẻ phải được tạo theo đúng **phạm vi xác thực/tenant**: một client có quyền rất rộng có thể bị dùng nhầm nếu không kiểm tra quyền truy cập ở tầng nghiệp vụ.

### 12.2. Các chỉ số để xác minh chia sẻ tài nguyên hiệu quả

| Chỉ số | Cách diễn giải |
|---|---|
| Connection/pool utilization | Bao nhiêu connection hoạt động/rảnh, bao nhiêu yêu cầu đang đợi? |
| Connection acquisition time | Nếu tăng, có thể pool thiếu, connection rò rỉ hoặc backend chậm |
| Command latency p50/p95/p99 | Đo phân phối, không chỉ thời gian trung bình |
| Error/timeout/retry counts | Giúp phân biệt lỗi hạ tầng, lỗi query và retry storm |
| Cassandra in-flight requests / node latency | Xác định điểm nghẽn ở node hoặc client thay vì tạo thêm session |
| MongoDB pool checkout wait / command metrics | Theo dõi các pool và thao tác chờ, đối chiếu server-side |
| Redis slowlog/latency, active leases | Chẩn đoán lệnh nặng và thiếu kết nối |
| Neo4j connection acquisition / query profile | Đối chiếu pool wait với query/transaction kéo dài |
| Resource leak / shutdown errors | Phát hiện cursor, session, lease chưa đóng hoặc client bị đóng quá sớm |

Ngoài chỉ số ở client, cần theo dõi server: số connection, CPU, memory, slow query, saturation và lỗi replication. **Pool là công cụ kiểm soát tài nguyên, không phải bộ tăng tốc giải quyết mọi query chậm.**

## 13. Tình huống tự luyện và đáp án

**Tình huống 1 — MongoDB:** Spring singleton `OrderService` giữ một field `MongoCollection` và một field `ClientSession`, nhiều request gọi song song. Phần nào không phù hợp?

**Đáp án:** `MongoCollection` có thể dùng chung; `ClientSession` cần tạo riêng trong scope của công việc/transaction, không để singleton chia sẻ đồng thời.

**Tình huống 2 — Jedis:** 100 thread gọi `cache.get` trên một `JedisPool`. Mỗi lần lấy `Jedis` bằng `getResource()` rồi đóng qua try-with-resources. Cách này có hợp lý không?

**Đáp án:** Hợp lý về vòng đời và an toàn luồng của kiểu API này. Vẫn phải kiểm tra max pool size, wait timeout, kích thước queue và độ trễ server; 100 thread có thể cùng đợi một pool nhỏ.

**Tình huống 3 — Lettuce:** Dùng một `StatefulRedisConnection` cho các lệnh `GET` độc lập và một luồng khác bắt đầu `MULTI`. Có cần thay đổi gì?

**Đáp án:** Có. Các lệnh độc lập có thể chia sẻ connection, nhưng transaction có state trên connection; nên dùng connection chuyên biệt cho transaction để lệnh của request khác không xen kẽ.

**Tình huống 4 — Cassandra:** Mỗi HTTP request gọi `CqlSession.builder().build()` rồi `close()` sau một `SELECT`. Có tối ưu không?

**Đáp án:** Không. `CqlSession` là đối tượng chia sẻ an toàn luồng và quản lý kết nối/topology; tạo nó một lần khi startup, dùng lại và đóng lúc shutdown.

**Tình huống 5 — Neo4j:** Một repository singleton giữ `Driver` và mỗi method tạo `Session` riêng bằng `try-with-resources`. Có đúng không?

**Đáp án:** Đúng cho luồng xử lý đồng bộ. Kết quả cần được đọc/ánh xạ trong scope session, và callback giao dịch có thể bị retry nên phải tránh tác dụng ngoài không idempotent.

**Tình huống 6 — Giao dịch:** Hai request cùng gọi `stock = read(); write(stock - 1)` qua một client an toàn luồng. Kết quả có luôn đúng không?

**Đáp án:** Không. Thread safety của client không đảm bảo đọc–sửa–ghi nguyên tử. Cần cập nhật có điều kiện hoặc thao tác nguyên tử phù hợp, quản lý retry và invariant nghiệp vụ.

### Bài tập thực hành

Hãy xây dựng một dịch vụ Java có bốn repository (MongoDB, Redis, Cassandra, Neo4j) và kiểm tra:

1. Tạo client/driver/pool chỉ ở startup, đóng khi shutdown; dùng repository từ nhiều request mà không tạo thêm pool.
2. Gửi 200 yêu cầu đồng thời để đọc bằng MongoDB và Cassandra; theo dõi connection count, timeout và response p95/p99.
3. Với Jedis, xác nhận mọi lượt `getResource()` đều có `close()` ngay cả khi ném lỗi; với Lettuce, chạy lệnh bình thường tách khỏi connection transaction.
4. Với Neo4j, tạo session riêng cho từng call; cố tình throw exception trong transaction rồi xem tài nguyên có được đóng và hành vi retry có đúng kỳ vọng.
5. Gây mất kết nối tạm thời, quan sát acquisition timeout, retry và thời gian shutdown; kiểm tra không có task async còn dùng tài nguyên đã đóng.

Không cần dùng số lượng request hoặc kích thước pool cố định từ ví dụ cho production. Đặt mục tiêu theo SLA, lưu lượng và giới hạn của môi trường thật.

## 14. Ghi nhớ

- **MongoDB:** dùng chung `MongoClient`, `MongoDatabase`, `MongoCollection`; `ClientSession` và `MongoCursor` ở phạm vi riêng.
- **Redis Jedis:** dùng chung `JedisPool` hoặc `JedisPooled`; raw `Jedis` được mượn và trả theo thao tác. **Redis Lettuce:** client và connection thông thường có thể chia sẻ, nhưng transaction/blocking/Pub-Sub cần quản lý đặc thù.
- **Cassandra:** dùng chung `CqlSession` và `PreparedStatement`; tạo bound values/builder theo request, không phát sinh session trên từng câu CQL.
- **Neo4j:** dùng chung `Driver`; mở `Session`/`Transaction` theo đơn vị công việc, đọc hết `Result` trước khi đóng.
- **Thread safety, connection pooling và transaction là ba trách nhiệm khác nhau**. Muốn hệ NoSQL Java đúng và mở rộng tốt cần thiết kế cả ba: phạm vi tài nguyên, giới hạn tải và quy tắc nhất quán nghiệp vụ.
