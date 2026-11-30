# Tách quyết định mô hình dữ liệu khỏi chi tiết lời gọi driver

## 1. Vì sao cần tách hai loại quyết định?

Khi lập trình ứng dụng Java với MongoDB, Redis, Cassandra hoặc Neo4j, nhà phát triển thường bắt đầu bằng câu hỏi: “Dùng API nào để lưu và đọc dữ liệu?”. Câu hỏi quan trọng hơn xuất hiện trước đó: **“Nghiệp vụ cần truy cập dữ liệu theo cách nào, với các bảo đảm nào?”**

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta học cách Java truy cập bốn họ NoSQL: document, key-value, wide-column và graph; lựa chọn driver; thiết kế đọc/ghi; phân tích chỉ mục, nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi. Chủ đề **Mô hình truy cập** ở đây tập trung vào một ranh giới kiến trúc: **quyết định mô hình dữ liệu phải được dẫn dắt bởi truy vấn và bất biến nghiệp vụ; lời gọi driver là phương tiện thực thi quyết định ấy**.

Ví dụ, một hệ thống bán hàng có yêu cầu:

- Tra cứu đơn hàng theo mã đơn.
- Liệt kê 20 đơn gần nhất của một khách hàng.
- Không cho hai yêu cầu thanh toán đồng thời ghi đè trạng thái của nhau.
- Tìm những sản phẩm có liên hệ qua hành vi mua cùng nhau.
- Cache kết quả tra cứu phổ biến, nhưng vẫn xác định rõ nguồn dữ liệu chính.

Từ các yêu cầu này, nhóm có thể chọn MongoDB để lưu đơn, Redis để cache, Cassandra cho luồng hoạt động lớn theo khách hàng và Neo4j cho truy vấn quan hệ. Không nên quyết định mô hình chỉ vì biết cách gọi <code>insertOne</code>, <code>GET</code>, <code>session.execute</code> hoặc <code>tx.run</code>.

Sau bài học, người học có thể:

1. Phân biệt hợp đồng truy cập dữ liệu, mô hình lưu trữ và API driver.
2. Chọn mô hình document/key-value/wide-column/graph từ access pattern, tính nhất quán và quy mô.
3. Thiết kế **port** (giao diện năng lực truy cập) và **adapter** (mã hiện thực bằng datastore/driver) trong ứng dụng Java.
4. Giữ driver type, câu lệnh truy vấn, schema vật lý và kết nối ở ranh giới phù hợp.
5. Xác định phần nào phải lộ ra hợp đồng: kết quả có điều kiện, độ mới dữ liệu, giới hạn giao dịch, phân trang và lỗi.
6. Kiểm thử hợp đồng nghiệp vụ độc lập với driver, rồi kiểm thử adapter với cơ sở dữ liệu thật.

## 2. Phân biệt ba tầng quyết định

| Tầng quyết định | Câu hỏi chính | Hiện vật nên tạo | Ví dụ |
|---|---|---|---|
| **Nghiệp vụ và access pattern** | Ai cần đọc/ghi gì? Bất biến nào phải luôn đúng? | Use case, điều kiện đầu vào/đầu ra, tiêu chí nhất quán | “Chuyển đơn CREATED sang PAID nếu version vẫn bằng 7” |
| **Mô hình dữ liệu và khả năng datastore** | Dữ liệu tổ chức theo document, key, partition hay graph? Cần index và giao dịch ở phạm vi nào? | Thiết kế khóa/schema/index, chiến lược nhất quán, tài liệu lựa chọn | Document đơn với unique index; cập nhật nguyên tử một document |
| **Adapter và Java driver** | API nào thực thi đúng yêu cầu? Quản lý session, timeout, mapping và lỗi thế nào? | Adapter, mapper, cấu hình client, integration test | <code>MongoCollection.updateOne(...)</code> với filter phiên bản |

Sơ đồ luồng phụ thuộc:

~~~mermaid
flowchart TD
    U[Use case Java: thanh toán đơn] --> P[Port: OrderAccess]
    U --> C[Port: OrderViewCache]
    A[MongoOrderAdapter] -. thực thi .-> P
    R[RedisOrderCacheAdapter] -. thực thi .-> C
    A --> M[MongoDB Java Driver]
    R --> L[Lettuce Redis Client]
    M --> DB[(MongoDB)]
    L --> RD[(Redis)]
~~~

Dấu mũi tên phụ thuộc mã nguồn hướng từ use case tới port và từ adapter tới port. Use case biết **khả năng** mà nó cần; adapter biết cách nói chuyện với driver.

Việc này **không** có nghĩa mô hình dữ liệu hoàn toàn độc lập với cơ sở dữ liệu. Partition của Cassandra, chỉ mục MongoDB hay traversal Neo4j là các quyết định kiến trúc có ảnh hưởng ngược tới hợp đồng truy cập. Điểm cần bảo vệ là: thay đổi câu lệnh driver hoặc thay thế thư viện client không tự động làm thay đổi quy tắc nghiệp vụ; những khác biệt thật về ngữ nghĩa phải được công khai và đánh giá.

### Ví dụ phân biệt đúng phạm vi

| Phát biểu | Thuộc về |
|---|---|
| “Một yêu cầu tạo đơn lặp lại không tạo hai đơn” | Bất biến nghiệp vụ |
| “Dùng unique index trên requestId để hỗ trợ ràng buộc này” | Lựa chọn mô hình/schema MongoDB |
| “Bắt lỗi duplicate key và tra lại requestId” | Adapter MongoDB |
| “Cache có thể trễ tối đa 30 giây so với dữ liệu chính” | Hợp đồng về độ mới và thiết kế cache |
| “Ghi khóa Redis bằng <code>SET key value EX 30</code>” | Adapter Redis |
| “Danh sách sự kiện đọc theo accountId và tháng, mới nhất trước” | Access pattern |
| “Partition key gồm accountId và monthBucket” | Thiết kế Cassandra |
| “Bind các tham số trong prepared statement” | Adapter Cassandra |

## 3. Bắt đầu từ bảng access pattern, không từ hàm CRUD

Trước khi chọn driver, liệt kê những câu hỏi hệ thống phải trả lời. Với ứng dụng đơn hàng:

| Truy cập | Khóa tìm kiếm | Sắp xếp / kết quả | Quy mô và tính đúng đắn cần hỏi |
|---|---|---|---|
| <code>getOrder</code> | <code>orderId</code> | Một đơn hoặc không tìm thấy | Đọc ngay sau cập nhật có bắt buộc thấy mới? |
| <code>getOrdersOfCustomer</code> | <code>customerId</code> | Mới nhất trước; phân trang | Một khách có bao nhiêu đơn? Có cần phân trang qua dữ liệu đang biến đổi? |
| <code>createOrder</code> | <code>requestId</code> | Trả ID đã tạo | Retry sau timeout có được tạo trùng? |
| <code>markPaid</code> | <code>orderId</code>, <code>version</code> | Thành công hoặc không áp dụng | Hai writer cùng cập nhật phải xử lý thế nào? |
| <code>getRecentActivity</code> | <code>customerId</code>, khoảng thời gian | N sự kiện gần nhất | Tốc độ ghi, thời gian lưu và độ rộng partition? |
| <code>recommendRelatedProducts</code> | <code>productId</code> hoặc quan hệ khách–sản phẩm | Danh sách đỉnh có quan hệ | Độ sâu traversal và số nhánh có giới hạn? |

Bên cạnh từng truy cập, ghi rõ tần suất, dữ liệu tăng trưởng, độ trễ mục tiêu, thời gian giữ dữ liệu, khối lượng trả về và mức nhất quán chấp nhận được. Đối với thao tác ghi, xác định bất biến, điều kiện tranh chấp và hành vi retry. Đây là tài liệu định hướng cả **lựa chọn datastore** lẫn **thiết kế port**.

### Một quy trình ra quyết định có thể kiểm chứng

1. **Viết câu truy vấn bằng ngôn ngữ nghiệp vụ.** Ví dụ: “Lấy 20 hoạt động mới nhất của khách A trong tháng 11”.
2. **Nêu giới hạn dữ liệu.** Số hoạt động/khách/ngày, TTL, độ trễ cần đạt và số request đồng thời.
3. **Phân tích bảo đảm.** Có yêu cầu read-your-writes, ghi có điều kiện, xóa dữ liệu, giao dịch nhiều đối tượng hay không?
4. **Chọn mô hình lưu trữ.** Document khi đọc một aggregate; key-value cho lookup theo khóa; wide-column theo partition/query; graph cho đường đi/quan hệ.
5. **Thiết kế khóa và index theo truy vấn.** Xác minh đường truy cập và chi phí khi dữ liệu tăng.
6. **Định nghĩa port theo nghiệp vụ.** Thể hiện rõ kết quả, lỗi và tính chất của đọc/ghi.
7. **Hiện thực adapter bằng driver.** Chọn API, cấu hình client, mapping, retry và quan sát.
8. **Kiểm thử ngữ nghĩa trên datastore thật.** Bảo đảm code hiện thực đúng hợp đồng đã cam kết.

Nếu đổi từ driver đồng bộ sang bất đồng bộ trong cùng datastore, phần lớn quyết định nghiệp vụ và dữ liệu có thể giữ nguyên, nhưng cách biểu diễn bất đồng bộ trên port có thể cần thiết kế lại. Nếu đổi từ MongoDB sang Cassandra, thiết kế query và bảo đảm giao dịch có thể khác đáng kể; không nên coi đó là thay đổi adapter thuần túy.

## 4. Chọn mô hình dữ liệu bằng truy vấn và bảo đảm

### 4.1. Document: khi đơn vị truy cập gần với một aggregate

Một đơn hàng có thông tin khách, địa chỉ nhận hàng, dòng sản phẩm và trạng thái. Khi phần lớn truy cập lấy/cập nhật cả đơn theo ID, một document có thể là ranh giới nguyên tử thuận tiện.

Ví dụ biểu diễn BSON mang tính minh họa:

~~~json
{
  "_id": "ord-101",
  "requestId": "req-abc",
  "customerId": "cus-7",
  "status": "CREATED",
  "version": 1,
  "createdAt": "2026-11-29T08:00:00Z",
  "items": [
    {"productId": "p-1", "quantity": 2, "unitPrice": 120000}
  ]
}
~~~

Để thực thi bất biến, cân nhắc unique index cho <code>requestId</code>; để liệt kê đơn theo khách, thiết kế index phù hợp với <code>customerId</code>, <code>createdAt</code> và khóa phụ sắp xếp. <code>createdAt</code> trong JSON minh họa là chuỗi; adapter MongoDB thực tế nên lưu đúng kiểu thời gian BSON phù hợp truy vấn sắp xếp và chỉ mục.

**Quyết định mô hình** là lưu những trường nào trong một aggregate, dùng khóa nào và cần nguyên tử ở phạm vi nào. **Chi tiết driver** là tạo <code>Document</code>, <code>Filters</code>, <code>Updates</code>, <code>Codec</code> hoặc gọi <code>find()</code> và <code>updateOne()</code>.

### 4.2. Key-value: khi đã biết khóa và quy tắc hết hạn

Với một bản sao cache của thông tin đơn, mô hình có thể là:

~~~text
Key:   order-view:ord-101
Value: {"id":"ord-101","status":"CREATED","version":1}
TTL:   30 giây
~~~

Các quyết định phải ghi rõ: cache là bản sao hay nguồn sự thật, TTL được chọn theo tiêu chí nào, ứng dụng làm gì khi cache miss, khi dữ liệu stale hoặc Redis gặp lỗi, có yêu cầu vô hiệu hóa khi cập nhật nguồn chính hay không.

Việc chọn Lettuce hay Jedis, dùng lệnh <code>SETEX</code> hay <code>SET ... EX</code>, mã hóa JSON theo codec nào là chi tiết adapter. Tuy nhiên, **độ mới tối đa của dữ liệu trả về** là thuộc tính của hợp đồng truy cập; không được ẩn nó bằng giao diện <code>get(String)</code> chung chung.

### 4.3. Wide-column: khi truy vấn bám theo partition

Với luồng sự kiện hoạt động của khách hàng, một mẫu Cassandra có thể là:

~~~sql
CREATE TABLE customer_activity_by_month (
    customer_id text,
    month_bucket text,
    occurred_at timestamp,
    activity_id uuid,
    kind text,
    PRIMARY KEY ((customer_id, month_bucket), occurred_at, activity_id)
) WITH CLUSTERING ORDER BY (occurred_at DESC, activity_id ASC);
~~~

Một partition chứa các sự kiện của một khách trong một tháng. Truy vấn có thể lấy sự kiện mới nhất theo partition đã biết:

~~~sql
SELECT occurred_at, activity_id, kind
FROM customer_activity_by_month
WHERE customer_id = ? AND month_bucket = ?
LIMIT 20;
~~~

Lý do chọn <code>customer_id</code> và <code>month_bucket</code> là khả năng phân bố ghi và giới hạn kích thước partition, không phải tên phương thức <code>execute</code> của driver. Nếu một khách có mật độ sự kiện quá lớn, partition vẫn có thể tăng quá tải; cần đo và cân nhắc bucket nhỏ hơn. Nếu muốn đọc qua nhiều tháng, adapter hoặc tầng truy cập phải xác định cách truy vấn nhiều partition, gộp kết quả và phân trang.

Phải nêu consistency level phù hợp, chính sách tombstone/TTL và tác động của LWT nếu cần ghi có điều kiện. Không ép mọi truy vấn vào một bảng duy nhất hoặc dựa vào <code>ALLOW FILTERING</code> để bù cho access pattern chưa được thiết kế.

### 4.4. Graph: khi câu hỏi là về quan hệ và đường đi

Với Neo4j, nghiệp vụ có thể hỏi: “Những sản phẩm nào thường được mua bởi khách đã mua sản phẩm X?”. Mô hình gồm node <code>Customer</code>, <code>Product</code> và quan hệ mua hàng; độ đúng còn phụ thuộc cách biểu diễn lần mua, quan hệ trùng và thời gian.

Truy vấn minh họa cho việc liệt kê các sản phẩm đã mua của một khách:

~~~cypher
MATCH (c:Customer {id: $customerId})-[:BOUGHT]->(p:Product)
RETURN p.id AS productId, count(*) AS purchaseCount
ORDER BY purchaseCount DESC, productId ASC
LIMIT $limit
~~~

Muốn xác định “mua cùng nhau”, cần đặc tả quy tắc gộp theo đơn hàng hoặc theo khách hàng; chỉ thêm một cạnh <code>BOUGHT</code> chưa bảo đảm câu trả lời đúng. Định danh node, uniqueness constraint, hướng cạnh, số bước traversal và quy tắc thời gian đều là lựa chọn mô hình. <code>session.executeRead()</code>, tham số Cypher, cursor <code>Result</code> và transaction management là chi tiết Neo4j Java Driver.

### 4.5. Không biến bốn datastore thành bốn bản cài đặt của một CRUD chung

Một interface kiểu <code>Repository&lt;T&gt;</code> với <code>save/findAll/delete</code> đôi khi hữu ích cho thử nghiệm nhỏ, nhưng nó có thể che khuất khác biệt cốt lõi:

| Khả năng | MongoDB | Redis | Cassandra | Neo4j |
|---|---|---|---|---|
| Đơn vị truy cập thường gặp | Document và index | Khóa và cấu trúc dữ liệu theo khóa | Partition và clustering | Node, relationship, pattern |
| Ghi có điều kiện | Filter/update nguyên tử trên document; transaction khi cần | <code>NX</code>, script hoặc transaction theo mô hình lệnh | LWT cho điều kiện, có chi phí cao hơn ghi thường | Transaction, constraint và điều kiện Cypher |
| Danh sách/phân trang | Cursor, index, keyset tùy truy vấn | Key scan hoặc cấu trúc dữ liệu chuyên biệt, không có query tùy ý kiểu SQL | Driver paging state theo truy vấn/partition | <code>SKIP/LIMIT</code>, keyset hoặc thiết kế traversal tùy trường hợp |
| Quan hệ nhiều bước | Có thể truy vấn/aggregate theo mô hình riêng | Phải tự duy trì cấu trúc | Thường phải tiền tính mô hình đọc | Khả năng truy vấn graph tự nhiên |
| Độ mới và giao dịch | Phụ thuộc concern/topology/transaction | Phụ thuộc replication/persistence và vai trò cache | Phụ thuộc consistency level và thiết kế | Phụ thuộc transaction, cluster và yêu cầu causal consistency |

Abstraction tốt cho phép biểu đạt năng lực cần dùng; abstraction quá rộng có thể hứa những hành vi mà một adapter không bảo đảm được.

## 5. Thiết kế port Java dựa trên ý định

### 5.1. Đặt tên theo câu hỏi nghiệp vụ

Giao diện dưới đây không chứa lớp của driver, và mỗi phương thức mang một ý nghĩa cụ thể:

~~~java
import java.time.Instant;
import java.util.Optional;

enum OrderStatus {
    CREATED, PAID, CANCELLED
}

record Order(
        String id,
        String customerId,
        OrderStatus status,
        long version,
        Instant createdAt
) {}

enum TransitionResult {
    APPLIED,
    NOT_APPLIED
}

interface OrderAccess {
    Optional<Order> findById(String orderId);

    // Chỉ chuyển CREATED -> PAID khi version bằng expectedVersion.
    TransitionResult markPaidIfCreated(
            String orderId,
            long expectedVersion
    );
}
~~~

Cách đặt tên <code>markPaidIfCreated</code> nói rõ điều kiện về trạng thái; tham số <code>expectedVersion</code> nói rõ kiểm soát cạnh tranh. Trả <code>NOT_APPLIED</code> thể hiện phép ghi không được áp dụng, có thể do thiếu bản ghi, trạng thái khác hoặc version đã đổi. Không khẳng định đây chắc chắn là <code>NOT_FOUND</code> nếu không có bằng chứng thêm.

Một use case sử dụng port:

~~~java
final class PayOrder {
    private final OrderAccess orders;

    PayOrder(OrderAccess orders) {
        this.orders = orders;
    }

    TransitionResult execute(String orderId, long expectedVersion) {
        return orders.markPaidIfCreated(orderId, expectedVersion);
    }
}
~~~

<code>PayOrder</code> không cần biết MongoDB sử dụng <code>updateOne()</code> hay Neo4j dùng Cypher. Điều quan trọng hơn là adapter phải thực hiện được **ngữ nghĩa** “chỉ chuyển trạng thái khi còn CREATED và phiên bản khớp”.

### 5.2. Hiện thực adapter MongoDB

Ví dụ dưới đây sử dụng MongoDB Java Sync Driver. Giả định collection <code>orders</code> lưu <code>_id</code>, <code>customerId</code>, <code>status</code>, <code>version</code> dạng BSON 64-bit integer và <code>createdAt</code> dạng BSON Date. Client được quản lý ở tầng khởi tạo ứng dụng.

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import java.util.Optional;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Updates.combine;
import static com.mongodb.client.model.Updates.inc;
import static com.mongodb.client.model.Updates.set;

final class MongoOrderAdapter implements OrderAccess {
    private final MongoCollection<Document> orders;

    MongoOrderAdapter(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    @Override
    public Optional<Order> findById(String orderId) {
        Document document = orders.find(eq("_id", orderId)).first();
        if (document == null) {
            return Optional.empty();
        }
        return Optional.of(new Order(
                document.getString("_id"),
                document.getString("customerId"),
                OrderStatus.valueOf(document.getString("status")),
                document.getLong("version"),
                document.getDate("createdAt").toInstant()
        ));
    }

    @Override
    public TransitionResult markPaidIfCreated(
            String orderId, long expectedVersion) {

        UpdateResult result = orders.updateOne(
                and(
                    eq("_id", orderId),
                    eq("status", "CREATED"),
                    eq("version", expectedVersion)
                ),
                combine(
                    set("status", "PAID"),
                    inc("version", 1L)
                )
        );

        return result.getModifiedCount() == 1
                ? TransitionResult.APPLIED
                : TransitionResult.NOT_APPLIED;
    }
}
~~~

Ở đây, một document được cập nhật nguyên tử; điều kiện trạng thái và phiên bản được kiểm tra **ngay trong câu lệnh ghi**, tránh rủi ro “đọc thấy CREATED rồi ghi đè sau khi người khác đã cập nhật”. Ghi có xác nhận (acknowledged write) là giả định của ví dụ. Nếu cần bảo đảm độ bền hoặc khả năng đọc thấy sau ghi cụ thể, phải cấu hình write/read concern và topology tương ứng.

Đối với <code>getLong("version")</code>, tài liệu cũ có thể lưu kiểu số khác. Đó là vấn đề schema/mapping phải giải quyết bằng quy ước thống nhất hoặc migration, không phải lỗi cần bắt rồi trả “không tìm thấy”.

Nếu <code>updateOne()</code> trả 0, không suy ngay là xung đột hay thiếu ID: cả hai đều có thể khiến filter không match. Một lần đọc tiếp theo có thể giúp đưa thông báo phù hợp, nhưng kết quả đọc ấy có thể đã thay đổi do cạnh tranh; API nên phản ánh giới hạn này.

### 5.3. Giữ ranh giới mapping rõ ràng

Với MongoDB, chuyển từ <code>Document</code> hoặc POJO driver sang <code>Order</code> trong adapter. Với Cassandra, chuyển từ <code>Row</code> sang loại kết quả nghiệp vụ. Với Neo4j, chuyển từ <code>Record</code>, <code>Node</code>, <code>Relationship</code> sang DTO/record. Với Redis, chuyển từ dữ liệu dạng byte/string sang biểu diễn có version.

**Không đưa** các kiểu sau vào domain/service nếu không có lý do có chủ đích:

~~~text
MongoCollection<Document>, ObjectId, Bson
RedisCommands<String, String>, RedisURI
CqlSession, PreparedStatement, Row, PagingState
org.neo4j.driver.Session, Result, Node, Record
~~~

Riêng identifier, nếu hệ thống chọn MongoDB ObjectId hoặc UUID làm ID công khai, cân nhắc biểu diễn ở miền nghiệp vụ dưới dạng kiểu ID riêng. Một wrapper <code>OrderId</code> có thể giúp bảo vệ định dạng đầu vào mà vẫn tránh kéo dependency driver vào core.

### 5.4. Đặt tính bất đồng bộ đúng nơi

Nếu service dùng luồng đồng bộ, port có thể trả <code>Optional&lt;Order&gt;</code>. Nếu hệ thống dùng kiến trúc non-blocking, port có thể trả <code>CompletionStage&lt;Optional&lt;Order&gt;&gt;</code> hoặc một kiểu reactive của stack ứng dụng.

Không biến truy cập async thành blocking bằng <code>join()</code> trên event loop. Ngược lại, không buộc mọi tầng nghiệp vụ dùng reactive type chỉ vì một adapter có API reactive. Chọn mô hình thực thi theo yêu cầu về concurrency, framework và vận hành; thống nhất deadline, hủy tác vụ và ngữ nghĩa lỗi ở ranh giới port.

## 6. Các port khác nhau cho các khả năng khác nhau

Nhiều hệ thống cần hơn một mô hình đọc. Có thể sử dụng các port riêng thay vì bắt tất cả triển khai <code>OrderAccess</code>:

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Optional;

record OrderView(String orderId, String status, long version) {}

interface OrderViewCache {
    Optional<OrderView> get(String orderId);
    void put(OrderView order, long ttlSeconds);
    void evict(String orderId);
}

record Activity(
        String activityId, Instant occurredAt, String kind) {}

record ActivityPage(
        List<Activity> items, String nextCursor) {}

interface CustomerActivityReader {
    ActivityPage recentActivities(
            String customerId, String monthBucket,
            String cursor, int limit);
}

record ProductLink(String productId, long purchaseCount) {}

interface ProductRelationshipReader {
    List<ProductLink> purchasedProducts(
            String customerId, int limit);
}
~~~

Các interface trên phản ánh những truy vấn khác nhau:

- <code>OrderViewCache</code> có TTL và cache miss; không tự hứa dữ liệu mới nhất.
- <code>CustomerActivityReader</code> có month bucket và cursor vì Cassandra cần đường truy cập và phân trang theo truy vấn. Có thể ẩn chi tiết mã hóa paging state, nhưng không nên giấu giới hạn truy vấn.
- <code>ProductRelationshipReader</code> hỏi về quan hệ, để Neo4j adapter thực thi Cypher và giới hạn traversal.

Ở interface cache, <code>ttlSeconds</code> chỉ là lựa chọn biểu diễn trong ví dụ; API thực tế nên dùng <code>Duration</code>, ràng buộc giá trị hợp lệ và đặt TTL mặc định tại một vị trí có thể kiểm soát. Với activity, <code>nextCursor</code> là token **opaque** do adapter tạo ra; client không được tự giải mã hoặc suy ra token sẽ sống mãi.

### Trường hợp cache-aside có nguồn dữ liệu chính

~~~mermaid
sequenceDiagram
    participant API as Order Service
    participant C as Redis Cache Adapter
    participant M as MongoDB Order Adapter

    API->>C: get(orderId)
    alt Cache hit và đáp ứng độ mới cho phép
        C-->>API: OrderView
    else Cache miss hoặc không dùng được cache
        C-->>API: empty / lỗi cache
        API->>M: findById(orderId)
        M-->>API: Order
        API->>C: put(view, TTL) khi phù hợp
        API-->>API: sử dụng dữ liệu nguồn chính
    end
~~~

Luồng minh họa cho cache có thể được làm rõ thành chính sách:

1. **Nguồn sự thật:** MongoDB giữ trạng thái chính thức của đơn.
2. **Cache miss:** đọc MongoDB; không suy rằng đơn không tồn tại chỉ vì không có khóa Redis.
3. **Cache hit:** chấp nhận độ trễ theo SLA đã công bố; nếu bắt buộc read-your-writes, cần cơ chế invalidation, bypass hoặc kiểm tra version.
4. **Update:** sau khi MongoDB ghi thành công, loại bỏ hoặc cập nhật cache; xử lý sự cố invalidate bằng TTL, outbox/event hoặc cơ chế đối soát tùy mức bảo đảm.
5. **Redis lỗi:** quyết định fail-open sang MongoDB hay fail-closed theo tác động nghiệp vụ và tải; không để cache outage làm bão truy vấn xuống nguồn chính.

Hai adapter không có một giao dịch nguyên tử chung. Phần thiết kế phải chấp nhận khoảng thời gian giữa ghi nguồn và làm mới cache, đồng thời có cách đo, phát hiện và sửa sai.

## 7. Chỗ phải công khai khác biệt về nhất quán và giao dịch

### 7.1. Hợp đồng nào nên chứa bảo đảm?

Không nhất thiết để mỗi phương thức nhận một tham số <code>ConsistencyLevel</code> trung tính cho mọi datastore. Điều này dễ tạo ra các giá trị không có ý nghĩa với Redis hoặc Neo4j. Thay vào đó, diễn đạt bằng yêu cầu quan sát:

- “Sau khi thanh toán thành công, người gọi phải thấy trạng thái PAID trong lần GET kế tiếp.”
- “Bảng xếp hạng có thể chậm đến 60 giây so với sự kiện thực.”
- “Chuyển trạng thái chỉ thành công nếu version và trạng thái cũ còn khớp.”
- “Danh sách hoạt động có thể có độ trễ sao chép; token phân trang chỉ có hiệu lực theo truy vấn và thời gian nhất định.”

Các adapter chọn read/write concern, consistency level, transaction mode, session routing và cơ chế cache để đáp ứng cam kết tương ứng. Với yêu cầu quan trọng, ghi rõ phần **cấu hình triển khai** phải đáp ứng và phép thử thực tế dùng để chứng minh.

### 7.2. Bảng đối chiếu bảo đảm

| Nghiệp vụ muốn | Công cụ có thể dùng | Phần không được tự suy diễn |
|---|---|---|
| Một đơn không được tạo hai lần theo request ID | Unique index MongoDB; ghi có điều kiện hoặc bảng idempotency | “Driver retry rồi nên chắc chắn không trùng” |
| Chỉ một writer thay đổi trạng thái tại version nhất định | Filter có điều kiện MongoDB, LWT Cassandra hoặc transaction/điều kiện phù hợp Neo4j | “Đã đọc trước nên ghi sau vẫn an toàn” |
| Đọc nhanh trong khoảng stale chấp nhận | Redis cache với TTL và invalidation | “Cache hit là dữ liệu mới nhất” |
| Đọc theo partition ở cụm phân tán | Cassandra consistency level phù hợp RF/topology | “CL cao hơn luôn đủ để chứng minh mọi thao tác có thứ tự tuyến tính” |
| Truy vấn quan hệ theo một snapshot nhất quán | Giao dịch Neo4j trong phạm vi phù hợp | “Một truy vấn graph đồng bộ được với MongoDB trong cùng transaction” |

Nếu cần thay đổi nhất quán trên nhiều aggregate, nhiều partition hoặc nhiều datastore, phải phân tích transaction thực tế được hỗ trợ hoặc thiết kế xử lý bất đồng bộ với idempotency và đối soát. Đừng làm cho interface hứa atomicity xuyên datastore chỉ bằng tên <code>saveAll</code>.

### 7.3. Timeout và kết quả chưa xác định

Trường hợp khó là driver gửi ghi thành công đến database nhưng mất phản hồi. Adapter có thể trả lỗi timeout dù dữ liệu đã được ghi. Khi đó, nghiệp vụ **chưa biết kết quả**, không thể mặc định coi là thất bại.

Một hợp đồng phù hợp cho thao tác tạo đơn có thể yêu cầu <code>requestId</code> ổn định, ràng buộc duy nhất và cơ chế tra cứu theo <code>requestId</code>. Trên retry, adapter phải bảo đảm không tạo thêm hiệu ứng; việc sinh ID mới mỗi lần retry sẽ phá vỡ bảo đảm này.

Không nên chuyển mọi lỗi của driver thành <code>Optional.empty()</code>. Chỉ “không tồn tại” mới là kết quả rỗng; mất kết nối, thiếu quyền, hết deadline, vi phạm constraint, không chắc trạng thái ghi là các tình huống riêng.

## 8. Đưa đặc tính driver vào đúng vị trí

### 8.1. Kết nối và vòng đời

Tầng ứng dụng có trách nhiệm cấu hình, quản lý và đóng client/session theo tài liệu driver:

- MongoDB <code>MongoClient</code> thường dùng chung theo vòng đời ứng dụng; tạo collection handle từ client.
- Redis Lettuce <code>RedisClient</code> và connection cần quản lý vòng đời, mức dùng chung phù hợp và chế độ sync/async.
- Cassandra <code>CqlSession</code> thường được tái sử dụng; cấu hình contact points, local datacenter, credentials và TLS.
- Neo4j <code>Driver</code> thường dùng chung; session theo phạm vi công việc và transaction theo nhu cầu.

Không tạo kết nối mới cho mỗi phần tử trong danh sách. Không đặt session sống dài vô hạn ở domain entity. Cấu hình bí mật, TLS, pool, timeout và retry thuộc composition/configuration và adapter, nhưng ảnh hưởng kết quả vận hành nên cần được ghi nhận trong decision record.

### 8.2. Câu lệnh có tham số và mapping

- MongoDB: dùng filter/update builder hoặc POJO codec; unique constraint/index phải được tạo có kiểm soát.
- Redis: quy ước key rõ namespace, encode/decode có version, TTL và chính sách eviction.
- Cassandra: chuẩn bị CQL và bind tham số; truy vấn đi đúng partition key, phân trang bằng driver paging state phù hợp.
- Neo4j: dùng tham số Cypher thay vì ghép chuỗi dữ liệu người dùng; transaction callback phải an toàn khi được thực thi lại.

Không viết logic tạo query theo raw string nối đầu vào. Không đưa tên field vật lý như <code>_id</code>, <code>month_bucket</code> hoặc label graph vào use case nếu chúng không mang ý nghĩa nghiệp vụ.

### 8.3. Phân loại lỗi tại ranh giới

Adapter có thể chuyển lỗi driver thành tập lỗi ổn định cho service:

| Nhóm lỗi có ý nghĩa | Phản ứng của service | Ví dụ ở adapter |
|---|---|---|
| Không tìm thấy | Trả kết quả thiếu dữ liệu | Không có document hoặc cache miss sau khi đọc hợp lệ |
| Không áp dụng / xung đột | Trả conflict hoặc yêu cầu lấy lại version | MongoDB filter update không match; Cassandra LWT <code>[applied]=false</code> |
| Dữ liệu hoặc lược đồ sai | Ghi nhận lỗi, không retry bừa | Thiếu field bắt buộc, sai kiểu version, format JSON cũ |
| Lỗi tạm thời | Retry có giới hạn nếu thao tác an toàn | Kết nối bị cắt, node chuyển vai trò |
| Kết quả ghi chưa xác định | Đối soát theo operation/request ID | Timeout khi chưa nhận được phản hồi |
| Thiếu quyền / cấu hình | Sửa cấu hình và quyền, tránh loop retry | Sai credential, TLS không hợp lệ |

Cần chú ý retry sẵn có của driver trước khi viết thêm retry ở service. Retry nhiều tầng có thể nhân số lệnh và tạo tác dụng phụ. Deadline tổng, exponential backoff có jitter và giới hạn concurrency nên được thống nhất từ thiết kế ứng dụng.

## 9. Khi nào không nên che giấu chi tiết datastore?

Tách ranh giới không đồng nghĩa giấu bằng mọi giá. Những năng lực sau có thể cần **port chuyên biệt** hoặc tài liệu hợp đồng rõ ràng:

### 9.1. Cassandra: partition và paging

Port <code>recentActivities(customerId, monthBucket, cursor, limit)</code> chấp nhận <code>monthBucket</code> vì đó là một hạn chế truy cập quan trọng của mô hình bảng. Nếu ẩn hết partition key vào một <code>findAllByCustomer()</code> tùy ý, caller dễ vô tình tạo fan-out qua nhiều partition và khiến latency tăng theo thời gian.

Paging state có thể do adapter mã hóa thành token opaque, ký/đặt hạn sử dụng theo chính sách hệ thống. Caller không nên coi token là số trang cố định hoặc dùng lại với điều kiện truy vấn khác.

### 9.2. Neo4j: traversal và chi phí mở rộng

Một truy vấn đồ thị có thể lan qua rất nhiều nhánh. Port nên biểu đạt giới hạn độ sâu, số node/quan hệ hoặc số kết quả khi những giới hạn này ảnh hưởng SLA. Không trả một graph vô hạn bằng lời hứa “trả tất cả bạn bè của bạn bè”.

### 9.3. Redis: TTL và stale data

Với cache, TTL và độ mới phải được nêu trong hợp đồng hoặc tài liệu API. Một interface gọi là <code>AuthoritativeOrderStore</code> sẽ gây hiểu lầm nếu adapter chỉ đọc Redis mà không kiểm tra nguồn sự thật.

### 9.4. MongoDB: tính nguyên tử của document và phạm vi transaction

Một phương thức ghi cả đơn và cập nhật tồn kho ở document khác không tự động nguyên tử chỉ vì hai lệnh đều thông qua <code>OrderRepository</code>. Nếu nghiệp vụ cần atomicity đa tài liệu, cân nhắc transaction MongoDB trong phạm vi được hỗ trợ hoặc thiết kế lại aggregate; giới hạn và chi phí transaction phải được ghi rõ.

**Quy tắc thực tế:** chỉ trừu tượng hóa một khác biệt nếu hệ thống thật sự có thể cung cấp **cùng hành vi quan sát được** cho các caller. Giữ khác biệt về nhất quán, khóa, giao dịch và chi phí trong hợp đồng hoặc quyết định kiến trúc.

## 10. Kiểm thử: chứng minh cả port và adapter

### 10.1. Kiểm thử use case bằng fake

Với <code>PayOrder</code>, có thể tạo fake <code>OrderAccess</code> trả <code>APPLIED</code> hoặc <code>NOT_APPLIED</code> để kiểm tra service xử lý kết quả ra sao. Kiểm thử này chứng minh phân nhánh nghiệp vụ và không cần khởi động database.

Nhưng fake không xác minh <code>updateOne()</code> có điều kiện đúng, có index duy nhất hay hai request cạnh tranh được xử lý an toàn hay không.

### 10.2. Contract test của port

Viết một bộ kiểm thử cho mỗi hợp đồng rõ ràng:

| Hợp đồng | Test chủ yếu | Bằng chứng cần quan sát |
|---|---|---|
| <code>OrderAccess</code> | Đọc ID tồn tại/không tồn tại; cập nhật CREATED đúng version; cập nhật lặp | Đúng kết quả <code>APPLIED/NOT_APPLIED</code>, version tăng chính xác |
| <code>OrderViewCache</code> | Hit, miss, TTL, invalidate, dữ liệu mã hóa cũ | Không trả dữ liệu lỗi âm thầm; hết TTL thành miss |
| <code>CustomerActivityReader</code> | Partition theo khách/tháng; thứ tự thời gian; cursor | Không trộn dữ liệu khách, giới hạn kích thước trang |
| <code>ProductRelationshipReader</code> | Quan hệ hiện có, không có quan hệ, ghi trùng | Danh sách và số đếm theo đúng định nghĩa nghiệp vụ |

Có thể dùng cùng một contract test cho hai adapter **chỉ khi** chúng cam kết tương đương về ngữ nghĩa. Không nên ép fake Redis cache và MongoDB source-of-truth vượt qua cùng một bộ kiểm thử strong consistency nếu chúng không có cùng bảo đảm.

### 10.3. Integration test với datastore thật

Chạy môi trường MongoDB/Redis/Cassandra/Neo4j phù hợp bằng container cô lập, tạo schema/index/constraint giống kỳ vọng và dùng driver thực. Những case quan trọng:

1. Tạo document đơn, xác minh BSON mapping của <code>version</code>, <code>createdAt</code> và enum trạng thái.
2. Hai writer cùng <code>expectedVersion</code> cố cập nhật một đơn: chỉ một writer thành công.
3. Hai request cùng idempotency key: tạo đúng một đơn theo chính sách đã định.
4. Cache key hết hạn, update nguồn trước invalidate, mô phỏng Redis tạm lỗi.
5. Cassandra đọc đúng partition/bucket, phân trang và xác minh giới hạn truy vấn.
6. Neo4j dùng uniqueness constraint và truy vấn quan hệ có tham số.
7. Timeout kết nối/gián đoạn phản hồi để phát hiện trường hợp unknown outcome; tránh retry gây trùng.

Ngoài kết quả test, cần lưu cấu hình consistency, phiên bản datastore/driver, định nghĩa index/constraint, dataset và kết quả đo p95/p99 cho truy vấn điển hình.

### 10.4. Kiểm tra cấu trúc phụ thuộc

Một kiểm tra kiến trúc đơn giản có thể giới hạn dependency:

~~~text
domain/
  Order.java
  OrderAccess.java

application/
  PayOrder.java

infrastructure/
  mongo/
    MongoOrderAdapter.java
    MongoOrderMapper.java
  redis/
    RedisOrderViewCache.java
  cassandra/
    CassandraActivityReader.java
  neo4j/
    Neo4jProductRelationshipReader.java

configuration/
  DataAccessConfiguration.java
~~~

Quy tắc có thể áp dụng trong build/architecture tests: package <code>domain</code> và <code>application</code> không import package driver; các adapter được phép import port và driver. Đây là rào chắn hữu ích nhưng không thay thế kiểm thử hành vi.

## 11. Migration và thay đổi driver có kiểm soát

Cần phân biệt ba loại thay đổi:

| Thay đổi | Thường tác động tới | Việc cần xác minh |
|---|---|---|
| Nâng phiên bản MongoDB Java Driver | Adapter, codec, cấu hình timeout và kết nối | Test mapping, query, transaction, lỗi và timeout |
| Đổi thư viện Redis client nhưng giữ Redis và cùng mô hình cache | Adapter và quản lý tài nguyên | TTL, encode/decode, concurrency và fallback |
| Chuyển danh sách hoạt động từ MongoDB sang Cassandra | Mô hình dữ liệu, write/read path, port, migration | Partition key, consistency, dữ liệu lịch sử, phân trang và chi phí vận hành |
| Thay truy vấn nhiều lần join/lookup bằng Neo4j | Mô hình quan hệ, đồng bộ dữ liệu, API truy vấn | Định nghĩa cạnh, consistency của bản chiếu, traversal limit |

Nếu đổi datastore, quy trình thường cần:

1. Ghi lại contract hiện tại: đầu vào, đầu ra, độ mới, thứ tự, bất biến và lỗi.
2. Thiết kế schema/query theo công nghệ đích thay vì dịch máy móc API từng lệnh.
3. Viết adapter mới và các integration test cho ngữ nghĩa được cam kết.
4. Di chuyển/backfill dữ liệu; kiểm tra số lượng, version, quan hệ và khóa trùng.
5. Chạy shadow read hoặc đối chiếu theo mẫu có đo lường; phân biệt khác biệt do độ trễ được phép và sai dữ liệu.
6. Triển khai có giám sát và phương án quay lại; lưu ý viết dữ liệu theo định dạng mới có thể khiến rollback không còn đơn giản.
7. Chỉ bỏ đường cũ khi đã có bằng chứng đầy đủ rằng consumer và dữ liệu đã chuyển xong.

Dual write trực tiếp vào hai datastore không tạo ra transaction chung; có thể có thời điểm một nơi thành công nơi kia thất bại. Nếu cần duy trì bản chiếu, thiết kế outbox/event, xử lý idempotent và reconciliation theo mức bảo đảm thực tế.

## 12. Ví dụ decision record ngắn

> **ADR: Lưu đơn hàng bằng MongoDB, Redis chỉ làm cache**
>
> **Bối cảnh:** API lấy đơn theo ID, đổi trạng thái theo phiên bản và liệt kê đơn theo khách. Lưu lượng đọc cao hơn ghi; cần vô hiệu hóa cache khi cập nhật, chấp nhận cache cũ trong một khoảng ngắn ở những màn hình không quan trọng.
>
> **Quyết định:** MongoDB lưu document đơn với unique index cho request ID, index cho truy vấn danh sách và cập nhật có điều kiện dựa trên status/version. <code>OrderAccess</code> biểu diễn hành vi nghiệp vụ. Redis lưu <code>OrderView</code> có TTL qua <code>OrderViewCache</code>; dịch vụ có chính sách fallback về nguồn chính.
>
> **Hệ quả:** Phải quản lý mapping BSON và schema index; ngữ nghĩa read-your-writes yêu cầu bypass hoặc xử lý cache. Không mặc định giao dịch giữa MongoDB và Redis. Test concurrency ở MongoDB và TTL/fallback ở Redis là bắt buộc.
>
> **Giới hạn:** Nếu lượng truy vấn thời gian tăng nhiều hoặc cần truy vấn graph sâu, phải mở ADR mới để xem xét một read model khác và cơ chế đồng bộ.

Một ADR tốt lưu cả lý do, hệ quả và phép kiểm chứng. Thông tin “dùng MongoDB Java Driver vì dễ viết” chỉ là một phần nhỏ của quyết định.

## 13. Các lỗi thiết kế thường gặp

| Biểu hiện | Vấn đề | Cách chỉnh |
|---|---|---|
| Domain service nhận <code>Document</code> hoặc <code>Row</code> | Nghiệp vụ phụ thuộc vào định dạng driver | Mapping tại adapter, trả kiểu nghiệp vụ |
| Repository chỉ có <code>save(T)</code> nhưng nghiệp vụ cần chống ghi đè | Không biểu đạt điều kiện đồng thời | Đặt tên thao tác và tham số version, kiểm tra kết quả ghi |
| Mọi database cùng implements <code>CrudRepository</code> và được coi là thay thế được | Che khuất consistency/transaction/partition | Tách port theo capability và contract thật |
| Tự động retry bất kỳ exception nào | Ghi lặp hoặc gây bão yêu cầu | Chỉ retry khi an toàn, có idempotency key và retry budget |
| Redis miss được biến thành <code>NOT_FOUND</code> | Nhầm cache với nguồn sự thật | Fallback về datastore chính |
| Cassandra <code>findAll()</code> quét lượng dữ liệu không giới hạn | Access pattern không gắn partition | Định nghĩa bucket, limit, cursor và bảo đảm chi phí |
| Neo4j traversal không giới hạn | Tải tăng đột biến khi graph mở rộng | Giới hạn độ sâu/kết quả và xác minh query plan |
| Tầng service tự viết Cypher/CQL ở nhiều endpoint | Truy vấn, mapping và lỗi phân tán | Đặt logic truy cập ở adapter/query component |
| Mock mọi thứ nên test luôn xanh | Bỏ sót schema, index và ngữ nghĩa cạnh tranh | Integration test bằng database thật |
| Đổi driver đồng nghĩa “đã thay mô hình dữ liệu” | Lẫn chi tiết kỹ thuật với thiết kế | Đánh giá access pattern, bất biến và cost model trước |

## 14. Bài tập thực hành và tiêu chí đánh giá

**Bài toán:** triển khai API đơn hàng Java có <code>GET /orders/{id}</code> và <code>PATCH /orders/{id}/pay</code>. Dữ liệu chính lưu ở MongoDB; bổ sung Redis cache cho truy vấn GET. Mở rộng bằng một trong hai nhánh: lịch sử hoạt động trong Cassandra theo tháng, hoặc quan hệ khách–sản phẩm trong Neo4j.

**Yêu cầu thực hiện:**

1. Lập bảng access pattern gồm khóa truy vấn, thứ tự, kích thước kết quả, tính nhất quán và điều kiện đồng thời.
2. Vẽ sơ đồ phụ thuộc service → port ← adapter → driver; định nghĩa các port có tên theo nghiệp vụ.
3. Tạo index/ràng buộc, thiết kế khóa Redis; nếu dùng Cassandra, định nghĩa partition/clustering; nếu dùng Neo4j, định nghĩa node/edge và constraint.
4. Hiện thực <code>MongoOrderAdapter</code> bằng cập nhật có điều kiện <code>status=CREATED</code> và <code>version=expectedVersion</code>.
5. Hiện thực cache-aside với TTL, invalidate và chính sách fallback; mô tả lúc nào GET có thể thấy dữ liệu cũ.
6. Viết unit test use case và integration test bằng datastore thật, bao gồm hai writer cạnh tranh, cache miss và timeout.
7. Tạo một ADR giải thích lựa chọn mô hình, hệ quả đối với transaction/consistency và những giới hạn cần quan sát.

**Bằng chứng đạt bài:** code phần nghiệp vụ không import thư viện MongoDB/Redis/Cassandra/Neo4j; hợp đồng port phản ánh ngữ nghĩa đọc/ghi; test chứng minh chỉ một chuyển trạng thái có điều kiện thành công; cache miss không bị coi là mất đơn; query có index/partition/traversal plan phù hợp; báo cáo nêu rõ chi phí và giới hạn của mô hình đã chọn.

### Câu hỏi tự đánh giá

1. Nếu đổi MongoDB Sync Driver sang một client async, những phần nào nhất thiết phải đổi? Trong trường hợp nào port phải chuyển sang async?
2. Nếu yêu cầu mới là lấy toàn bộ đơn của khách theo một danh sách có hàng triệu bản ghi, liệu <code>findAllByCustomer()</code> có còn là contract tốt?
3. Vì sao <code>updateOne()</code> trả 0 không đủ để kết luận bản ghi không tồn tại?
4. Lý do gì khiến chuyển từ MongoDB sang Cassandra thường đòi thiết kế lại query và schema, dù interface Java vẫn giữ tên <code>findById</code>?
5. Khi Redis và MongoDB phản ánh hai version khác nhau, ứng dụng quyết định trả kết quả nào dựa trên quy tắc nghiệp vụ gì?
6. Một abstraction có thể giữ nguyên tên hàm nhưng thay đổi mức nhất quán mà caller quan sát được hay không? Làm cách nào phát hiện điều đó trước khi phát hành?

**Kết quả mong đợi của bài học:** người học có thể quyết định **mô hình dữ liệu nào đáp ứng truy vấn và bất biến**, rồi hiện thực bằng Java driver phù hợp, đồng thời giữ ranh giới kiến trúc đủ rõ để kiểm thử, sửa lỗi, tối ưu và thay đổi công nghệ mà vẫn biết chính xác những bảo đảm nào phải được duy trì.
