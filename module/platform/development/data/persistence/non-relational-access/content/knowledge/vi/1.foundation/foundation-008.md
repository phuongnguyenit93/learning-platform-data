# Lộ trình từ kết nối Java đến đọc ghi đúng, kiểm thử và vận hành

## 1. Đích đến của lộ trình

Một ứng dụng Java gọi được MongoDB, Redis, Cassandra hoặc Neo4j mới chỉ vượt qua bước kết nối. Một tầng truy cập dữ liệu đáng tin cậy còn phải trả lời được: dữ liệu được lưu theo khóa nào, thao tác nào là nguyên tử, đọc sau ghi có thấy dữ liệu mới không, khi timeout có thể ghi lại an toàn không, và làm thế nào phát hiện sự cố trước khi người dùng bị ảnh hưởng.

Trong phạm vi **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta khảo sát cách Java làm việc với bốn kiểu lưu trữ NoSQL: **document**, **key-value**, **wide-column** và **graph**. Mục tiêu là đi từ bài chạy được trên máy cá nhân đến thiết kế có kiểm thử, quan sát và phương án vận hành; không mặc định phải đưa cả bốn cơ sở dữ liệu vào một hệ thống.

Sau bài học, người học có thể:

1. Chọn mô hình lưu trữ dựa trên câu hỏi truy vấn, quy mô và yêu cầu nhất quán.
2. Thiết lập driver Java, quản lý kết nối và cấu hình bảo mật.
3. Thiết kế khóa, chỉ mục, câu truy vấn và thao tác ghi theo bất biến nghiệp vụ.
4. Phân biệt ghi thành công, ghi trùng, xung đột đồng thời và kết quả chưa xác định do timeout.
5. Viết kiểm thử tích hợp cho hành vi thực của cơ sở dữ liệu, kể cả trường hợp lỗi.
6. Xây dựng bộ chỉ số, cảnh báo và quy trình triển khai, sao lưu, phục hồi.

### Bản đồ bốn mô hình dữ liệu

| Mô hình | Công nghệ minh họa | Mạnh khi | Câu hỏi phải trả lời trước khi chọn |
|---|---|---|---|
| Document | MongoDB | Thực thể có cấu trúc JSON/BSON, truy vấn theo nhiều thuộc tính, cập nhật tài liệu | Tài liệu lớn tới đâu? Truy vấn và chỉ mục nào thực sự cần? |
| Key-value | Redis | Cache có TTL, phiên, bộ đếm, trạng thái truy cập theo khóa | Redis là nguồn dữ liệu chính hay bản sao có thể tái tạo? Khi hết TTL thì sao? |
| Wide-column | Cassandra | Ghi phân tán khối lượng lớn, truy vấn được xác định trước theo partition | Partition key nào phân phối đều tải? Cần mức nhất quán nào? |
| Graph | Neo4j | Tìm quan hệ, đường đi, mẫu kết nối nhiều bước | Quan hệ nào là trọng tâm? Độ sâu truy vấn và chỉ mục đầu vào ra sao? |

**Nguyên tắc xuyên suốt:** thiết kế **truy vấn và bất biến dữ liệu** trước, rồi mới quyết định bảng/tài liệu/khóa/đỉnh-cạnh và API driver.

## 2. Chặng 0 — Định nghĩa nghiệp vụ và hợp đồng đọc/ghi

Dùng một tình huống làm trục: dịch vụ quản lý đơn hàng. Hệ thống cần ghi đơn, lấy đơn theo ID, liệt kê đơn theo khách hàng và thay đổi trạng thái với quy tắc không được bỏ qua bước xử lý.

Ví dụ hợp đồng dữ liệu:

| Thuộc tính | Ý nghĩa | Quy tắc |
|---|---|---|
| <code>orderId</code> | Định danh đơn | Duy nhất, bất biến |
| <code>requestId</code> | Định danh yêu cầu tạo đơn | Dùng để nhận biết yêu cầu lặp lại |
| <code>customerId</code> | Chủ đơn | Có thể tìm các đơn theo khách |
| <code>status</code> | <code>CREATED</code>, <code>PAID</code>, <code>CANCELLED</code> | Chỉ chuyển trạng thái hợp lệ |
| <code>version</code> | Phiên bản của đơn | Tăng khi cập nhật có điều kiện |
| <code>createdAt</code> | Thời điểm tạo | Dùng sắp xếp và phân trang ổn định |

Các thao tác cần được định nghĩa theo hành vi, không chỉ theo tên CRUD:

- <code>createOrder(requestId, ...)</code>: cùng một <code>requestId</code> được gửi lại không tạo thêm đơn.
- <code>findOrder(orderId)</code>: phân biệt không tìm thấy với hệ thống không truy cập được.
- <code>listOrders(customerId, cursor, limit)</code>: thứ tự ổn định, giới hạn kích thước kết quả.
- <code>markPaid(orderId, expectedVersion)</code>: nếu đơn đã bị sửa, trả xung đột thay vì ghi đè dữ liệu mới.

Tiếp theo, ghi rõ yêu cầu phi chức năng: lượng đọc/ghi dự kiến, độ trễ mục tiêu ở phân vị p95/p99, thời gian lưu dữ liệu, số vùng triển khai, chấp nhận mất dữ liệu ở mức nào, khả năng đọc dữ liệu trễ, thời gian khôi phục sự cố và ngân sách vận hành. Các con số phải do bài toán thực tế quyết định.

Một hợp đồng đọc/ghi tốt phân biệt năm khái niệm:

1. **Tính nguyên tử (atomicity):** những thay đổi nào phải diễn ra cùng nhau?
2. **Tính nhất quán khi quan sát:** đọc ngay sau ghi, đọc từ bản sao và đọc ở các vùng khác có yêu cầu giống nhau không?
3. **Độ bền (durability):** lúc driver nhận xác nhận, dữ liệu đã được lưu và sao chép đến đâu?
4. **Tính duy nhất và xử lý lặp (idempotency):** cùng yêu cầu chạy hai lần có gây thêm tác động không?
5. **Tính sẵn sàng khi lỗi:** timeout hoặc mất kết nối ảnh hưởng đến quyết định thử lại thế nào?

Không thể suy ra năm thuộc tính này chỉ từ việc API trả về đối tượng kết quả.

## 3. Chặng 1 — Kết nối Java đúng vòng đời

### 3.1. Nền tảng kết nối dùng chung

Cài driver tương thích với phiên bản Java và máy chủ đang triển khai; xác định phiên bản trong bộ quản lý phụ thuộc (Maven/Gradle) của dự án. Trong cấu hình:

- Đọc địa chỉ máy chủ, thông tin xác thực, tên database/keyspace, TLS và timeout từ cấu hình hoặc kho bí mật; tránh đưa mật khẩu vào mã nguồn.
- Khởi tạo đối tượng client/session cấp ứng dụng theo vòng đời thích hợp. Không mở client mới cho mỗi HTTP request.
- Phân biệt việc tạo đối tượng client với **kiểm tra khả năng kết nối thật**; nhiều driver khởi tạo lười.
- Đặt giới hạn thời gian kết nối, yêu cầu và mức chờ trong pool. Một truy vấn lỗi không được làm nghẽn vô hạn các request khác.
- Đóng tài nguyên khi ứng dụng dừng. Với giao diện không đồng bộ, không chặn event loop bằng API đồng bộ.

Có thể đặt lớp truy cập dữ liệu sau một cổng nghiệp vụ như <code>OrderRepository</code>, nhưng mỗi triển khai vẫn phải giữ được năng lực riêng của datastore. Không ép mọi công nghệ vào một giao diện CRUD chung khiến mất partition key, transaction hoặc điều kiện nhất quán.

### 3.2. MongoDB — tài liệu và truy vấn theo thuộc tính

Giả sử máy chủ đã sẵn sàng và biến môi trường <code>MONGODB_URI</code> trỏ tới MongoDB. Ví dụ dùng **MongoDB Java Sync Driver**:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import org.bson.Document;

public class MongoOrderDemo {
    public static void main(String[] args) {
        try (MongoClient client =
                     MongoClients.create(System.getenv("MONGODB_URI"))) {
            MongoCollection<Document> orders = client
                    .getDatabase("shop")
                    .getCollection("orders");

            orders.insertOne(new Document("_id", "o-101")
                    .append("requestId", "req-101")
                    .append("customerId", "c-1")
                    .append("status", "CREATED")
                    .append("version", 1));

            Document order = orders.find(
                    Filters.eq("_id", "o-101")).first();

            System.out.println(order == null
                    ? "NOT_FOUND"
                    : order.getString("status"));
        }
    }
}
~~~

Dùng <code>_id</code> duy nhất giúp ngăn tạo trùng một tài liệu cùng ID; nếu cần chặn hai ID khác nhau dùng chung <code>requestId</code>, phải tạo **unique index** cho trường này. Chỉ mục nên nằm trong quy trình quản lý schema hoặc migration; đoạn ví dụ tập trung vào thao tác đọc/ghi.

Để liệt kê đơn của một khách theo thời gian, một chỉ mục ghép kiểu <code>(customerId, createdAt, _id)</code> thường phù hợp hơn quét toàn collection. Thứ tự và hướng của khóa chỉ mục cần khớp truy vấn thực tế, được xác minh bằng <code>explain</code>.

### 3.3. Redis — truy cập theo khóa và thời hạn tồn tại

Ví dụ dùng **Lettuce**, lưu trạng thái đơn vào cache trong 60 giây:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;

public class RedisOrderCacheDemo {
    public static void main(String[] args) {
        RedisClient client =
                RedisClient.create(System.getenv("REDIS_URI"));

        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                RedisCommands<String, String> redis = connection.sync();

                redis.setex("order:o-101:status", 60, "CREATED");
                String status = redis.get("order:o-101:status");

                System.out.println(status == null
                        ? "CACHE_MISS"
                        : status);
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

<code>GET</code> trả về thiếu khóa là **cache miss**, không mặc định đồng nghĩa đơn hàng không tồn tại. Trong mô hình cache-aside, ứng dụng đọc nguồn chính khi miss, sau đó điền cache có TTL; khi cập nhật nguồn chính, cần chiến lược vô hiệu hóa hoặc làm mới cache. Tránh lưu đối tượng không có TTL khi không có chủ ý rõ ràng về vòng đời của khóa.

Redis có thể làm kho dữ liệu chính cho một số workload, nhưng khi đó phải thiết kế riêng chính sách persistence, replica, failover, backup và giới hạn mất dữ liệu; không được xem mọi ghi thành công là đã bền vững như một giao dịch của RDBMS.

### 3.4. Cassandra — đọc/ghi theo partition key

Ví dụ keyspace <code>shop</code> và bảng sau đã được tạo:

~~~sql
CREATE TABLE shop.order_by_id (
    order_id uuid PRIMARY KEY,
    status text
);
~~~

Ví dụ dùng **Apache Cassandra Java Driver**:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.net.InetSocketAddress;
import java.util.UUID;

public class CassandraOrderDemo {
    public static void main(String[] args) {
        UUID orderId = UUID.fromString(
                "550e8400-e29b-41d4-a716-446655440000");

        try (CqlSession session = CqlSession.builder()
                .addContactPoint(new InetSocketAddress("127.0.0.1", 9042))
                .withLocalDatacenter("datacenter1")
                .withKeyspace("shop")
                .build()) {

            PreparedStatement insert = session.prepare(
                    "INSERT INTO order_by_id (order_id, status) VALUES (?, ?)");
            session.execute(insert.bind(orderId, "CREATED"));

            PreparedStatement select = session.prepare(
                    "SELECT status FROM order_by_id WHERE order_id = ?");
            Row row = session.execute(select.bind(orderId)).one();

            System.out.println(row == null
                    ? "NOT_FOUND"
                    : row.getString("status"));
        }
    }
}
~~~

Thông số contact point và local datacenter là ví dụ môi trường cục bộ; triển khai thật cần discovery, xác thực, TLS và cấu hình nhất quán phù hợp. Driver/session thường được tái sử dụng trong suốt vòng đời ứng dụng.

Trong Cassandra, truy vấn **quyết định thiết kế bảng**. Muốn tra đơn theo khách và thời gian có thể cần bảng <code>orders_by_customer</code> riêng, với partition key và clustering column hợp lý. Việc nhân bản dữ liệu theo truy vấn cần cơ chế đồng bộ và quy trình sửa sai; không nên dựa vào <code>ALLOW FILTERING</code> để bù cho thiết kế partition không phù hợp.

### 3.5. Neo4j — đỉnh, cạnh và giao dịch

Giả sử đã tạo ràng buộc duy nhất cho <code>Customer.id</code> và <code>Product.id</code>. Ví dụ dùng **Neo4j Java Driver** để ghi quan hệ khách xem sản phẩm rồi đọc lại:

~~~java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import java.util.Map;

public class Neo4jRelationshipDemo {
    public static void main(String[] args) {
        try (Driver driver = GraphDatabase.driver(
                System.getenv("NEO4J_URI"),
                AuthTokens.basic(
                        System.getenv("NEO4J_USER"),
                        System.getenv("NEO4J_PASSWORD")))) {

            driver.verifyConnectivity();

            try (Session session = driver.session(
                    SessionConfig.forDatabase("neo4j"))) {
                session.executeWrite(tx -> {
                    tx.run(
                        "MERGE (c:Customer {id: $customerId}) " +
                        "MERGE (p:Product {id: $productId}) " +
                        "MERGE (c)-[:VIEWED]->(p)",
                        Map.of("customerId", "c-1", "productId", "p-9")
                    ).consume();
                    return null;
                });

                boolean viewed = session.executeRead(tx -> {
                    var result = tx.run(
                        "MATCH (:Customer {id: $customerId})" +
                        "-[:VIEWED]->(:Product {id: $productId}) " +
                        "RETURN true AS found LIMIT 1",
                        Map.of("customerId", "c-1", "productId", "p-9")
                    );
                    return result.hasNext();
                });

                System.out.println(viewed);
            }
        }
    }
}
~~~

Nên tạo constraint trước khi triển khai ghi song song để đảm bảo duy nhất định danh node. <code>MERGE</code> giúp hạn chế tạo lặp theo mẫu cụ thể, nhưng tính đúng đắn vẫn phụ thuộc constraint, ranh giới giao dịch và quy tắc nghiệp vụ. Callback của giao dịch có thể được driver chạy lại khi gặp lỗi tạm thời, vì thế không gửi email, gọi dịch vụ thanh toán hay tạo tác dụng phụ ngoài database ngay bên trong callback.

## 4. Chặng 2 — Thiết kế hành vi đọc/ghi đúng

### 4.1. Kiểm soát ghi trùng và tranh chấp đồng thời

**Tình huống A: client gửi lặp yêu cầu tạo đơn.** Một API có thể timeout sau khi database đã nhận ghi. Nếu client thử lại bằng ID mới, ứng dụng có nguy cơ tạo hai đơn. Cách xử lý là gán <code>requestId</code> ổn định cho cùng ý định nghiệp vụ, tạo ràng buộc duy nhất ở nơi phù hợp, rồi trả lại kết quả đã tạo khi gặp yêu cầu lặp.

**Tình huống B: hai tác vụ cùng đổi trạng thái một đơn.** Nếu cả hai đọc <code>version=3</code>, chỉ một tác vụ được chuyển sang <code>version=4</code>. Đây là optimistic concurrency control (OCC) bằng so khớp có điều kiện.

Với MongoDB, ví dụ cập nhật một tài liệu có điều kiện:

~~~java
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

// orders là MongoCollection<Document> được cấp từ client dùng chung.
long updated = orders.updateOne(
        and(eq("_id", orderId), eq("version", expectedVersion)),
        combine(set("status", "PAID"), inc("version", 1))
).getModifiedCount();

if (updated == 0) {
    // Cần đọc/đối chiếu để phân biệt NOT_FOUND và VERSION_CONFLICT.
    throw new java.util.ConcurrentModificationException();
}
~~~

Phép cập nhật một tài liệu trong MongoDB là nguyên tử ở phạm vi tài liệu đó. Nếu quy tắc đòi hỏi thay đổi nhất quán **nhiều tài liệu**, đánh giá transaction và chi phí của nó, hoặc thiết kế lại aggregate.

Cách tiếp cận tương ứng giữa các datastore:

| Datastore | Cơ chế phù hợp | Điểm cần thận trọng |
|---|---|---|
| MongoDB | Unique index, filter theo version, transaction nhiều tài liệu khi cần | Ghi có điều kiện trả 0 bản ghi phải được xử lý; transaction có thể cần chạy lại đúng cách |
| Redis | <code>SET ... NX EX</code> để giành khóa/đánh dấu xử lý, Lua script hoặc transaction cho cập nhật nhiều lệnh trên cùng Redis | TTL hết hạn và failover có thể làm thay đổi bảo đảm; khóa phân tán không tự giải quyết mọi tranh chấp |
| Cassandra | Khóa/partition phù hợp; <code>IF NOT EXISTS</code> hoặc <code>IF status = ?</code> bằng lightweight transaction (LWT) | LWT tốn chi phí hơn ghi thường; không phải giao dịch tổng quát xuyên mọi partition |
| Neo4j | Constraint, <code>MERGE</code>, transaction được quản lý, điều kiện nghiệp vụ trong Cypher | Kiểm tra khả năng trùng node/cạnh khi nhiều giao dịch cùng ghi và khi callback được retry |

Ví dụ với Cassandra, một thay đổi có điều kiện:

~~~sql
UPDATE shop.order_by_id
SET status = 'PAID'
WHERE order_id = 550e8400-e29b-41d4-a716-446655440000
IF status = 'CREATED';
~~~

Ứng dụng phải kiểm tra kết quả <code>[applied]</code> từ LWT để biết thay đổi có thực sự xảy ra; lệnh thực thi không ném exception chưa đủ để kết luận thành công nghiệp vụ.

### 4.2. Nhất quán, xác nhận ghi và khả năng đọc thấy dữ liệu

Không có một chế độ nhất quán mặc định tốt nhất cho mọi dữ liệu:

- **MongoDB:** cân nhắc write concern, read concern và nơi đọc (primary/secondary). Muốn lập luận chính xác về khả năng quan sát và độ bền phải xét cả tổ hợp cấu hình và topology; đọc từ secondary có thể trễ.
- **Redis:** cache có thể bị trễ so với nguồn chính. Replica và cơ chế persistence không đồng nghĩa mọi write đã được đồng bộ bền vững tới mọi node. Với dữ liệu nghiệp vụ quan trọng, phải xác định nguồn sự thật và chính sách mất cache.
- **Cassandra:** consistency level của đọc và ghi ảnh hưởng tính sẵn sàng, độ trễ và khả năng thấy giá trị mới. <code>LOCAL_QUORUM</code> thường được đánh giá cho thao tác trong một datacenter, nhưng độ đúng còn phụ thuộc replication factor, topology và xử lý sửa chữa dữ liệu.
- **Neo4j:** giao dịch ghi là đơn vị nhất quán cho thay đổi graph; ở cấu hình cluster có routing giữa máy chủ, cần chú ý cơ chế bảo đảm thứ tự/quan hệ nhân quả giữa các phiên đọc-ghi nếu nghiệp vụ yêu cầu.

Phải đặt ra câu hỏi quan sát cụ thể: “Sau khi đổi trạng thái sang PAID và API xác nhận, chính người dùng đó đọc lại trong 1 giây có bắt buộc thấy PAID không?”. Chỉ khi trả lời được câu hỏi này mới có cơ sở chọn read preference, consistency level, đồng bộ cache và quy tắc phản hồi API.

### 4.3. Timeout không đồng nghĩa với ghi thất bại

Giả sử client gửi lệnh ghi, database xử lý thành công, nhưng gói phản hồi bị mất. Driver có thể báo timeout trong khi dữ liệu đã tồn tại. Đây là **kết quả chưa xác định (unknown outcome)**; thử lại vô điều kiện có thể gây trùng.

Một quy trình xử lý an toàn thường là:

1. Gắn request ID/operation ID ổn định trước khi gửi lệnh.
2. Dùng ràng buộc duy nhất hoặc thao tác có điều kiện để thử lại an toàn.
3. Khi timeout, tra cứu theo ID ổn định hoặc cơ chế reconciliation để xác định trạng thái.
4. Chỉ retry những lỗi tạm thời và thao tác đã chứng minh idempotent; dùng backoff, jitter và hạn mức tổng.
5. Nếu vẫn chưa rõ kết quả, phản hồi trạng thái có thể đối soát, tránh tự khẳng định “chưa ghi”.

Ví dụ tạo đơn mới với ID sinh lại **trong mỗi lần retry** là không idempotent dù driver gọi đúng API <code>insert</code>. Tính idempotent phải xét theo **hiệu ứng nghiệp vụ**.

### 4.4. Quy tắc transaction và ranh giới dữ liệu

Một transaction nội bộ không tự bao phủ HTTP call, message broker hay cơ sở dữ liệu thứ hai. Với quy trình “lưu đơn rồi phát sự kiện”, dùng transactional outbox (khi datastore và thiết kế transaction hỗ trợ) hoặc cơ chế phát sự kiện có đối soát và tiêu thụ idempotent. Với kiến trúc dùng cả MongoDB và Redis, đừng giả định hai thao tác cập nhật có một transaction chung.

Nếu nhiều datastore chỉ nhằm phục vụ các cách đọc khác nhau, hãy xác định rõ **nguồn dữ liệu chính**, luồng đồng bộ, độ trễ chấp nhận và cách rebuild bản sao sau sự cố.

## 5. Chặng 3 — Truy vấn, chỉ mục và mở rộng

### 5.1. Thiết kế từ query pattern

Liệt kê từng endpoint, điều kiện lọc, thứ tự sắp xếp, phân trang, số lần gọi dự kiến và kích thước kết quả. Với mỗi truy vấn, kiểm tra:

- Nó có đi qua index/partition key phù hợp không?
- Nó trả tối đa bao nhiêu dòng/tài liệu/quan hệ?
- Khi dữ liệu gấp 10 hoặc 100 lần, đường truy cập có còn hợp lý?
- Khi phân trang, có nguy cơ lặp hoặc bỏ sót phần tử do thứ tự thiếu khóa phụ không?
- Nó có kéo toàn bộ kết quả vào bộ nhớ ứng dụng hoặc sinh N+1 query không?

| Công nghệ | Thiết kế truy vấn | Dấu hiệu cần xem lại |
|---|---|---|
| MongoDB | Index đơn/ghép theo bộ lọc và sắp xếp; projection; cursor hoặc keyset pagination khi phù hợp | Collection scan, sort trên bộ nhớ, index quá nhiều làm chậm ghi |
| Redis | Khóa có namespace rõ, TTL và kiểu dữ liệu phù hợp; pipelining/batching khi cần | <code>KEYS *</code> trên production, khóa không giới hạn tuổi thọ, hot key |
| Cassandra | Partition key phân phối tải; clustering phục vụ truy vấn trong partition; bảng theo access pattern | Partition rất rộng, hot partition, quét/filter không phù hợp, tombstone tích tụ |
| Neo4j | Constraint/index trên điểm vào của đồ thị; truy vấn Cypher theo mẫu quan hệ; dùng <code>EXPLAIN</code>/<code>PROFILE</code> | Quét quá nhiều node, mở rộng đường đi không giới hạn, Cartesian product |

**Ví dụ phân trang đơn hàng:** sắp xếp theo <code>createdAt DESC, orderId DESC</code> và dùng cặp khóa cuối trang làm cursor. Tránh chỉ dựa vào offset khi bộ dữ liệu đang thay đổi nhanh hoặc offset lớn. Với Cassandra, tận dụng paging state của driver theo đúng điều kiện truy vấn; không coi paging state là một token vĩnh viễn bất biến qua mọi thay đổi dữ liệu/cấu hình.

### 5.2. Khóa, phân vùng, hot spot và chi phí ghi

- Khóa chứa thời gian tăng đơn điệu có thể gây phân bố tải lệch trên một số kiến trúc; cần thử với phân phối dữ liệu thật.
- Redis có thể quá tải ở một hot key dù tổng dung lượng cluster còn lớn; cân nhắc phân mảnh bộ đếm hoặc thay đổi cách truy cập nếu bài toán cho phép.
- Cassandra cần xét kích thước partition theo thời gian, hạn chế partition tăng vô hạn, thiết kế TTL và chiến lược compaction theo workload.
- MongoDB sharding đòi hỏi shard key khớp phân phối ghi và query routing; chỉ mục tốt trên một node chưa chứng minh truy vấn sẽ hiệu quả trên nhiều shard.
- Neo4j không chỉ tối ưu tra cứu node đầu tiên mà còn cần giới hạn số nhánh quan hệ được duyệt.

Khi benchmark, giữ lại truy vấn, cấu hình, số bản ghi, phân phối khóa, concurrency, percentiles và tài nguyên máy. Chỉ số trung bình đơn lẻ che khuất tail latency.

## 6. Chặng 4 — Xử lý lỗi có chủ đích

Tầng dữ liệu nên trả về hoặc ánh xạ lỗi thành các trường hợp có ý nghĩa đối với dịch vụ. Không biến mọi exception thành <code>NOT_FOUND</code>, cũng không retry mọi lỗi.

| Nhóm kết quả | Ví dụ | Hành động |
|---|---|---|
| Thành công | Đã đọc/ghi theo điều kiện | Trả kết quả và metadata cần thiết |
| Không tìm thấy | Khóa/tài liệu không tồn tại | Trả <code>NOT_FOUND</code> nếu đó là kết luận chắc chắn |
| Xung đột | Unique constraint, sai version, LWT không applied | Trả <code>CONFLICT</code> hoặc kết quả idempotent đã có |
| Lỗi đầu vào cố định | Sai kiểu dữ liệu, query không hợp lệ | Sửa dữ liệu/mã; không retry tự động |
| Lỗi tạm thời | Node chuyển vai trò, mất kết nối ngắn | Retry có giới hạn khi thao tác an toàn |
| Hết hạn/chưa rõ kết quả | Ghi timeout không nhận được xác nhận | Đối soát theo operation ID trước khi kết luận |

Nguyên tắc triển khai:

1. Đặt **deadline tổng** cho yêu cầu, không chỉ timeout riêng lẻ từng lần gọi driver.
2. Giới hạn retry và dùng exponential backoff với jitter. Retry nhiều tầng (HTTP, service, driver) có thể nhân số lệnh lên rất lớn.
3. Dùng pool/bulkhead và giới hạn số thao tác chờ để hệ thống quá tải có thể từ chối có kiểm soát.
4. Ghi log có <code>requestId</code>, operation, datastore, thời lượng và mã lỗi; loại bỏ credential, token và nội dung dữ liệu nhạy cảm.
5. Không để exception phụ thuộc thư viện rò trực tiếp vào hợp đồng API công khai.
6. Xác minh chính sách retry sẵn có của driver trước khi bổ sung retry tại ứng dụng, đặc biệt với transaction, ghi lặp hoặc lệnh có side effect.

Các thí nghiệm lỗi có giá trị: tắt database giữa lần ghi và lần trả kết quả; tạo duplicate request đồng thời; đổi primary/leader; làm chậm mạng; vượt giới hạn pool; cho cache hết TTL trong lúc nguồn chính thay đổi.

## 7. Chặng 5 — Kiểm thử từ hợp đồng đến sự cố

### 7.1. Ba lớp kiểm thử

**Kiểm thử đơn vị** tập trung vào ánh xạ input/output và quy tắc nghiệp vụ: chuyển trạng thái hợp lệ, sinh request ID, quyết định retry, phân biệt conflict và not found. Fake repository phù hợp với phần này, nhưng không chứng minh đúng ngữ nghĩa database.

**Kiểm thử tích hợp** chạy với datastore thật, thường thông qua môi trường container cô lập (ví dụ Testcontainers), tạo schema/index/constraint, chạy ghi-đọc, sau đó dọn dữ liệu. Mục đích là xác minh API driver, cách bind tham số, index, transaction, TTL, consistency option và hành vi có điều kiện.

**Kiểm thử hệ thống và lỗi** chạy nhiều request song song, mô phỏng failover hoặc timeout, đo giới hạn độ trễ, tính toàn vẹn dữ liệu và cơ chế phục hồi. Một bài pass ở chế độ đơn luồng không chứng minh an toàn khi concurrency tăng.

### 7.2. Ma trận ca kiểm thử tối thiểu

| Ca | Cách kích hoạt | Kết quả chấp nhận |
|---|---|---|
| Tạo và đọc | Tạo một đơn, đọc theo ID | Trường dữ liệu đúng; ID giữ nguyên |
| Thiếu dữ liệu | Đọc ID chưa tồn tại | <code>NOT_FOUND</code>, không thành lỗi hạ tầng |
| Request lặp | Gửi cùng <code>requestId</code> nhiều lần | Có đúng một hiệu ứng tạo đơn |
| Cập nhật đồng thời | Hai luồng dùng cùng <code>expectedVersion</code> | Tối đa một luồng cập nhật thành công |
| Truy vấn danh sách | Nhiều đơn cùng thời điểm, phân trang | Không trùng/bỏ sót do thứ tự không ổn định |
| Lỗi hạ tầng | Tắt/mất kết nối tạm thời | Timeout hữu hạn, lỗi được phân loại, không treo |
| Kết quả ghi chưa rõ | Ngắt phản hồi sau khi gửi ghi | Retry/đối soát không tạo hiệu ứng trùng |
| TTL của cache | Ghi cache, chờ hết TTL hoặc chủ động expire | Cache miss dẫn tới đọc nguồn chính, không kết luận dữ liệu mất |
| Khôi phục | Khởi động lại datastore/container theo kịch bản | Hành vi phù hợp chính sách persistence đã công bố |
| Kiểm soát quyền | Cấu hình user thiếu quyền truy cập | Thao tác bị từ chối có kiểm soát, không lộ bí mật |

Với Cassandra, bổ sung test đọc/ghi theo consistency level dự kiến và truy vấn qua partition. Với Neo4j, bổ sung test ràng buộc duy nhất và quan hệ tạo lặp. Với MongoDB, kiểm tra unique index, OCC và transaction nếu có. Với Redis, kiểm tra key eviction/expiration và việc invalidate cache.

### 7.3. Một kiểm thử cạnh tranh điển hình

Giả sử đơn có <code>version=7</code>. Hai tác vụ cùng được phép thử chuyển trạng thái:

~~~text
T1: đọc order(version=7) ----\
                              +--> update WHERE version=7
T2: đọc order(version=7) ----/
                               | T1 thành công, version thành 8
                               + T2 cập nhật 0 bản ghi -> CONFLICT
~~~

Tiêu chí kiểm thử là **đúng một thay đổi được ghi** và phiên bản cuối cùng bằng 8. Cách kiểm thử phải tạo concurrency thật, dùng hai kết nối/transaction hợp lệ; một mock chỉ định sẵn lần đầu thành công, lần sau thất bại không xác minh cơ chế database.

### 7.4. Bằng chứng cần lưu sau kiểm thử

Lưu môi trường test, phiên bản driver/server, cấu hình consistency, schema và index, kết quả assertions, log lỗi đã loại bỏ dữ liệu nhạy cảm, p95/p99 của workload mẫu và những giới hạn chưa thể mô phỏng. Đây là cơ sở để phân biệt một thay đổi driver với một thay đổi ngữ nghĩa truy vấn về sau.

## 8. Chặng 6 — Đưa vào vận hành và cải tiến

### 8.1. Checklist trước khi triển khai

- **Cấu hình:** URI, TLS, xác thực, kết nối, pool, deadline, vùng/datacenter và tên database đúng môi trường.
- **Schema:** tạo index, unique constraint, keyspace, table và chính sách TTL bằng thay đổi có kiểm soát; không để đường xử lý request tự chạy migration.
- **Dữ liệu:** mô tả nguồn sự thật, quy tắc đồng bộ cache/projection, cách đối soát và phục hồi bản sao.
- **Tải:** chứng minh truy vấn thường gặp dùng index/partition đúng và không tạo hot spot rõ rệt.
- **Sự cố:** có retry budget, cảnh báo, runbook, sao lưu, quy trình restore đã diễn tập; có phương án rollback tương thích dữ liệu.
- **Bảo mật:** tài khoản theo quyền tối thiểu, secret rotation, mã hóa đường truyền, masking log, chính sách truy cập dữ liệu.

### 8.2. Bộ tín hiệu quan sát vận hành

| Lớp | Chỉ số cần theo dõi | Ý nghĩa |
|---|---|---|
| Ứng dụng Java | Throughput đọc/ghi, p50/p95/p99, tỷ lệ lỗi theo operation, retry, timeout | Xác định triệu chứng người dùng gặp |
| Kết nối | Số connection/pool sử dụng, thời gian chờ, lỗi xác thực và TLS | Phát hiện nghẽn tại client |
| MongoDB | Slow query, scan/index usage, replication lag, dung lượng/chỉ mục | Tìm truy vấn sai và replica chậm |
| Redis | Latency, hit/miss cache, evictions, expired keys, memory usage, replication | Nhận ra cache thiếu hiệu quả hoặc quá tải |
| Cassandra | Read/write latency, timeout/unavailable, partition skew, tombstone, compaction | Phát hiện truy vấn hoặc mô hình dữ liệu gây áp lực |
| Neo4j | Thời gian Cypher, query plan, transaction failures, page cache, tài nguyên | Phát hiện traversal/index và giao dịch tốn kém |

Metric ứng dụng phải có nhãn operation và loại kết quả; tránh nhãn chứa ID người dùng/đơn hàng vì gây nổ cardinality. Tracing cho phép nối request HTTP với lời gọi driver và thao tác downstream, nhưng không ghi toàn bộ payload nhạy cảm.

### 8.3. Runbook xử lý một sự cố đọc chậm

1. Xác nhận phạm vi: endpoint nào, từ thời điểm nào, p95/p99 thay đổi ra sao.
2. Kiểm tra saturation: pool, queue, CPU, memory, network, cluster health và backlog.
3. Đối chiếu slow query và query plan với index/partition đã thiết kế; kiểm tra thay đổi lưu lượng hoặc phân bố khóa.
4. Giảm áp lực có kiểm soát: giới hạn concurrency, tạm giảm truy vấn nặng, điều chỉnh cache/traffic theo phương án đã thử.
5. Nếu cần rollback, đánh giá migration/schema và khả năng đọc dữ liệu do phiên bản mới đã ghi.
6. Xác minh lại bằng metric và truy vấn mẫu; ghi nguyên nhân, hành động và phép thử ngăn tái diễn.

Không coi việc tăng timeout là cách khắc phục mặc định: timeout cao hơn có thể chỉ giữ request chờ lâu hơn và làm pool cạn nhanh hơn.

### 8.4. Kế hoạch triển khai thay đổi dữ liệu

Một rollout an toàn thường có các bước: bổ sung schema/index tương thích cũ; triển khai phần đọc hỗ trợ cả dạng cũ và mới nếu cần; chuyển phần ghi; backfill có thể tiếp tục sau lỗi; quan sát tỷ lệ kết quả; cuối cùng mới xóa đường dữ liệu cũ. Khi thay đổi partition key hoặc kiểu quan hệ, đánh giá khả năng xây dựng lại dữ liệu và thời gian chuyển tiếp trước khi phát hành.

## 9. Lịch thực hành đề xuất

Lộ trình có thể chia thành tám buổi; mỗi buổi tạo một hiện vật kiểm chứng được thay vì chỉ chạy câu lệnh thành công.

| Buổi | Bài thực hành | Bằng chứng hoàn thành |
|---|---|---|
| 1 | Viết hợp đồng đơn hàng, workload và chọn datastore chính | Danh sách invariant, API, access pattern, tiêu chí chấp nhận |
| 2 | Kết nối Java, cấu hình và health check | Demo kết nối thực; thử sai credential, timeout |
| 3 | CRUD cơ bản, prepared/bound query và tài nguyên | Đọc-ghi bằng driver, có xử lý not found |
| 4 | ID duy nhất, OCC/idempotency, transaction đúng phạm vi | Test yêu cầu trùng và hai luồng cập nhật |
| 5 | Index, partition, pagination và thử tải | Query plan và báo cáo p95/p99 theo kích thước dữ liệu |
| 6 | Timeout, retry có điều kiện và đối soát | Kịch bản lỗi tái hiện được, không tạo bản ghi trùng |
| 7 | Test tích hợp và dữ liệu thử tự động | Bộ test chạy lại độc lập qua container |
| 8 | Dashboard, cảnh báo, backup/restore và runbook | Diễn tập sự cố và kết quả khôi phục |

Có thể bắt đầu với **MongoDB làm nguồn chính** cho đơn hàng, sau đó dùng **Redis làm cache** để thực hành cache-aside và invalidate. Dành các bài thực hành riêng cho Cassandra (thiết kế truy vấn theo partition, LWT khi cần) và Neo4j (constraint, quan hệ, traversal). Việc dùng cả bốn datastore trong một sản phẩm chỉ hợp lý khi các yêu cầu thực tế chứng minh được chi phí bổ sung.

## 10. Bài tập tổng hợp: xây dựng Order Access Service

**Yêu cầu:** viết một dịch vụ Java có ba API:

~~~http
POST /orders
GET /orders/{orderId}
PATCH /orders/{orderId}/status
~~~

Đặt MongoDB làm nguồn chính trong phương án mẫu, lưu <code>orderId</code>, <code>requestId</code>, <code>customerId</code>, <code>status</code>, <code>version</code> và thời điểm tạo. Thiết kế unique index để hai lệnh POST cùng request ID không tạo hai đơn. PATCH phải nhận <code>expectedVersion</code> và cập nhật có điều kiện. GET phân biệt đơn không tồn tại với lỗi kết nối; có thể bổ sung Redis cache với TTL nếu muốn kiểm tra nhất quán cache.

**Tiêu chí đạt:**

1. Chạy độc lập ở môi trường local bằng cấu hình ngoài mã nguồn; không để lộ credential.
2. Gọi POST hai lần với cùng request ID trả về cùng hiệu ứng nghiệp vụ và chỉ có một đơn.
3. Chạy hai PATCH cạnh tranh trên cùng version; chỉ một lần chuyển trạng thái thành công.
4. Mất kết nối không làm API treo; timeout và xung đột được báo riêng.
5. Khi cache stale hoặc hết TTL, GET trở lại nguồn chính theo chiến lược đã mô tả.
6. Có integration test chạy được lặp lại, query/index được ghi lại và báo cáo latency cơ bản.
7. Có runbook ngắn: kiểm tra health, xem log/metric, backup, restore và quy trình xử lý timeout ghi.

**Nâng cao:** thay mô hình đọc bằng Cassandra cho truy vấn <code>orders_by_customer</code> theo thời gian và xây dựng bản chiếu từ nguồn chính, hoặc tạo đồ thị Neo4j biểu diễn quan hệ <code>Customer -[:BOUGHT]-> Product</code>. Với mỗi bản chiếu, nêu rõ cơ chế đồng bộ, lag được chấp nhận, khóa đối soát và cách xây dựng lại dữ liệu sau khi mất bản sao.

## 11. Những sai lầm cần tự phát hiện

| Dấu hiệu | Nguyên nhân thường gặp | Câu hỏi kiểm tra |
|---|---|---|
| Demo chạy nhưng production timeout | Pool, truy vấn hoặc phân phối khóa không được thử dưới tải | Có đo p95/p99 và chờ pool theo operation không? |
| Hai bản ghi cho một yêu cầu | Retry không có khóa idempotency ổn định | Ràng buộc duy nhất đặt ở đâu? |
| Cập nhật đè lẫn nhau | Đọc rồi ghi không có điều kiện version/transaction | Có test hai writer cạnh tranh không? |
| MongoDB/Cassandra chậm khi dữ liệu lớn | Query chưa khớp index/partition | Có query plan hoặc chứng cứ partition key không? |
| Cache trả trạng thái cũ | Không có invalidation, TTL hoặc chiến lược đọc rõ ràng | Ai là nguồn sự thật và độ trễ chấp nhận là bao nhiêu? |
| Neo4j tạo node/cạnh trùng | <code>MERGE</code> thiếu constraint hoặc dùng mẫu sai | Có constraint và test ghi song song không? |
| Timeout được coi là thất bại chắc chắn | Không phân biệt unknown outcome | Có operation ID để đối soát không? |
| Đã có backup nhưng phục hồi thất bại | Chưa diễn tập restore và kiểm tra dữ liệu | RPO/RTO và bài test phục hồi thực tế là gì? |

**Điểm kết thúc của lộ trình** là một tầng dữ liệu mà người khác có thể kiểm chứng được: hợp đồng đọc/ghi viết rõ, code driver có vòng đời và lỗi được quản lý, truy vấn có bằng chứng về kế hoạch truy cập, concurrency được kiểm thử, và hệ thống có số liệu cùng quy trình phục hồi. Đó là nền tảng để đánh giá nhất quán, transaction, khả năng mở rộng và vận hành NoSQL trong ứng dụng Java.
