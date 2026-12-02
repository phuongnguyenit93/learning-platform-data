# Truy vấn quan hệ khách hàng hoặc sản phẩm bằng Neo4j

Một cửa hàng muốn trả lời hai câu hỏi: “Khách hàng nào có hành vi mua gần với Linh?” và “Những người có sản phẩm mua chung với Linh còn mua sản phẩm nào?”. Nếu dữ liệu chỉ gồm các bản ghi độc lập theo khóa, ứng dụng phải tự nối nhiều tập kết quả. Với Neo4j, các quan hệ khách hàng, đơn hàng và sản phẩm trở thành phần trực tiếp của mô hình và của câu truy vấn.

Bài thực hành trong mô-đun DATA_PERSISTENCE_NON_RELATIONAL_ACCESS dùng Neo4j và Java Driver để xây dựng một đồ thị mua hàng nhỏ, truy vấn quan hệ và trả về gợi ý có thể giải thích. Mục tiêu là hiểu mô hình graph, phạm vi duyệt, tham số hóa, giao dịch và hành vi khi có lỗi. Không cần sử dụng MongoDB, Redis hoặc Cassandra trong cùng bài; việc kết hợp nhiều hệ lưu trữ chỉ phù hợp khi có nhu cầu riêng đã được xác định.

## 1. Kết quả cần đạt và quy tắc nghiệp vụ

Sau bài thực hành, bạn có thể:

- Chọn node, relationship, thuộc tính và ràng buộc định danh cho dữ liệu mua hàng.
- Viết Cypher bắt đầu từ một khách hàng và đi qua các quan hệ có hướng, loại và độ sâu xác định.
- Tính điểm gợi ý theo số khách hàng khác nhau thay vì vô tình đếm số đường đi.
- Gọi truy vấn từ Java bằng tham số, đọc hết kết quả trong transaction và quản lý vòng đời driver đúng cách.
- Ghi một đơn hàng cùng các quan hệ trong một transaction; nhận biết giới hạn của retry và tính duy nhất.
- Quan sát kế hoạch truy vấn, nhận diện node bậc cao và phân biệt giới hạn đầu ra với giới hạn công việc thực thi.

Quy tắc dùng xuyên suốt bài:

1. Chỉ đơn có status = 'COMPLETED' mới là bằng chứng đã mua.
2. Quan hệ CONTAINS lưu một dòng cho mỗi sản phẩm trong một đơn; số lượng được lưu ở quantity.
3. Một khách hàng được xem là có liên quan nếu đã mua ít nhất một sản phẩm chung với khách hàng gốc trong khoảng thời gian xét.
4. Gợi ý chỉ lấy sản phẩm đang hoạt động và chưa từng được khách hàng gốc mua trong đơn hoàn tất.
5. Điểm của một sản phẩm là số khách hàng liên quan khác nhau đã mua nó trong khoảng thời gian xét.

Quy tắc trên không xử lý hoàn trả từng dòng, gian lận, sở thích suy luận hoặc trọng số theo doanh thu. Khi mở rộng, phải thay đổi cả ý nghĩa dữ liệu và truy vấn; không dùng một điểm gợi ý đơn giản như một xác suất khách hàng sẽ mua.

## 2. Mô hình dữ liệu: đơn hàng là node có danh tính

Đồ thị gồm ba loại node và hai loại quan hệ:

```mermaid
flowchart LR
    C["Customer: customerId, displayName"]
    O["Order: orderId, status, createdAt"]
    P["Product: productId, sku, name, active"]
    C -->|"PLACED"| O
    O -->|"CONTAINS: quantity, unitPriceMinor, currency"| P
```

Ví dụ một đường đi:

```text
(Customer {customerId: "c-linh"})
  -[:PLACED]->
(Order {orderId: "o-001", status: "COMPLETED"})
  -[:CONTAINS {quantity: 1, unitPriceMinor: 1290000, currency: "VND"}]->
(Product {productId: "p-keyboard", sku: "KB-001"})
```

| Thành phần | Ý nghĩa | Quy tắc cần giữ |
|---|---|---|
| Customer | Khách hàng theo danh tính của ứng dụng | customerId duy nhất và ổn định |
| Order | Một đơn hàng có vòng đời riêng | orderId duy nhất; đúng một khách hàng đặt |
| Product | Một sản phẩm trong danh mục | productId và SKU được quản lý riêng |
| PLACED | Khách hàng đã đặt đơn | Hướng Customer đến Order |
| CONTAINS | Một dòng sản phẩm trong đơn | quantity dương; mỗi cặp đơn, sản phẩm có một dòng |

Đặt Order thành node giúp biểu diễn nhiều lần mua cùng một sản phẩm ở các đơn khác nhau, lọc theo trạng thái và thời điểm, đồng thời giữ giá tại thời điểm mua trên dòng hàng. Nếu chỉ dùng một quan hệ Customer-[:BOUGHT]->Product rồi tăng bộ đếm, ứng dụng khó phân biệt từng đơn và khó xử lý hủy hoặc hoàn trả.

unitPriceMinor là số nguyên theo đơn vị nhỏ nhất do hợp đồng loại tiền quy định. Trong dữ liệu VND của bài, 1290000 tương ứng 1.290.000 VND; với USD, đơn vị nhỏ nhất thường là cent. Không dùng một quy tắc “chia 100” cho mọi loại tiền. Không dùng số thực nhị phân để lưu giá tiền cần tính chính xác.

Hướng relationship là quy ước mô hình. Neo4j vẫn có thể duyệt từ Product ngược về Order; vì vậy không cần tạo thêm một quan hệ đảo chiều chỉ để hỗ trợ truy vấn.

## 3. Chuẩn bị môi trường và ràng buộc

Dùng một database thực hành biệt lập có hỗ trợ Cypher và Neo4j Java Driver phù hợp. Các ví dụ sử dụng cú pháp phổ biến của Neo4j 5 và Java 17 trở lên. Nếu dùng một dòng phiên bản khác, đối chiếu cú pháp constraint và API với phiên bản đã chọn; không tự trộn các bản driver ngoài chính sách dependency của dự án.

Trước khi nhập dữ liệu, chạy trong Neo4j Browser hoặc công cụ Cypher của môi trường thực hành:

```cypher
CREATE CONSTRAINT customer_id_unique IF NOT EXISTS
FOR (c:Customer) REQUIRE c.customerId IS UNIQUE;

CREATE CONSTRAINT order_id_unique IF NOT EXISTS
FOR (o:Order) REQUIRE o.orderId IS UNIQUE;

CREATE CONSTRAINT product_id_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.productId IS UNIQUE;

CREATE CONSTRAINT product_sku_unique IF NOT EXISTS
FOR (p:Product) REQUIRE p.sku IS UNIQUE;
```

Unique constraint bảo vệ tính duy nhất của thuộc tính được đặt và cung cấp cấu trúc tra cứu phù hợp để bắt đầu từ khóa. Nó không tự yêu cầu mọi node phải có thuộc tính đó và không bảo đảm toàn bộ quy tắc của bảng mô hình. Ví dụ, các constraint trên không tự cấm một Order có hai quan hệ PLACED từ hai khách hàng khác nhau.

Ứng dụng phải kiểm tra trường bắt buộc và ghi qua một luồng giữ các bất biến nghiệp vụ. Nếu cần thêm constraint về sự tồn tại hoặc kiểu thuộc tính, phải xem khả năng của phiên bản và edition đang triển khai. Không coi unique constraint là một cơ chế khóa ngoại hoàn chỉnh.

Trong vận hành, tạo hoặc đổi constraint theo quy trình migration và kiểm tra dữ liệu đang có. IF NOT EXISTS giúp chạy lại lệnh theo tên hoặc cấu trúc phù hợp, nhưng không tự sửa dữ liệu trùng hoặc mọi khác biệt trong schema hiện hữu.

## 4. Nạp bộ dữ liệu có kết quả dự kiến rõ ràng

Bộ dữ liệu gồm bốn khách hàng, bốn sản phẩm và năm đơn. Minh mua chuột ở hai đơn để kiểm tra rằng điểm gợi ý không bị tăng chỉ vì cùng một người mua lặp. Đơn của Hoa đang PENDING nên chưa được dùng như bằng chứng mua.

Các lệnh MERGE dưới đây chỉ phục vụ khởi tạo dữ liệu nhỏ trong môi trường thực hành do một người chạy tuần tự. Đây không phải thiết kế ingestion chịu cạnh tranh cho hệ thống vận hành.

### 4.1. Khách hàng và sản phẩm

```cypher
UNWIND [
  {id: 'c-linh', name: 'Linh'},
  {id: 'c-minh', name: 'Minh'},
  {id: 'c-an', name: 'An'},
  {id: 'c-hoa', name: 'Hoa'}
] AS row
MERGE (c:Customer {customerId: row.id})
SET c.displayName = row.name;
```

```cypher
UNWIND [
  {id: 'p-keyboard', sku: 'KB-001', name: 'Bàn phím cơ'},
  {id: 'p-mouse', sku: 'MS-001', name: 'Chuột không dây'},
  {id: 'p-headset', sku: 'HS-001', name: 'Tai nghe'},
  {id: 'p-monitor', sku: 'MN-001', name: 'Màn hình'}
] AS row
MERGE (p:Product {productId: row.id})
SET p.sku = row.sku, p.name = row.name, p.active = true;
```

### 4.2. Đơn hàng và dòng sản phẩm

```cypher
UNWIND [
  {id: 'o-001', customer: 'c-linh', status: 'COMPLETED',
   at: '2026-11-20T08:00:00Z',
   lines: [{product: 'p-keyboard', quantity: 1, price: 1290000}]},
  {id: 'o-002', customer: 'c-minh', status: 'COMPLETED',
   at: '2026-11-21T08:00:00Z',
   lines: [{product: 'p-keyboard', quantity: 1, price: 1290000},
           {product: 'p-mouse', quantity: 1, price: 450000}]},
  {id: 'o-003', customer: 'c-an', status: 'COMPLETED',
   at: '2026-11-22T08:00:00Z',
   lines: [{product: 'p-keyboard', quantity: 1, price: 1290000},
           {product: 'p-mouse', quantity: 2, price: 450000},
           {product: 'p-headset', quantity: 1, price: 890000}]},
  {id: 'o-004', customer: 'c-hoa', status: 'PENDING',
   at: '2026-11-23T08:00:00Z',
   lines: [{product: 'p-keyboard', quantity: 1, price: 1290000},
           {product: 'p-monitor', quantity: 1, price: 3500000}]},
  {id: 'o-005', customer: 'c-minh', status: 'COMPLETED',
   at: '2026-11-24T08:00:00Z',
   lines: [{product: 'p-mouse', quantity: 1, price: 450000}]}
] AS row
MATCH (c:Customer {customerId: row.customer})
MERGE (o:Order {orderId: row.id})
SET o.status = row.status, o.createdAt = datetime(row.at)
MERGE (c)-[:PLACED]->(o)
WITH o, row
UNWIND row.lines AS line
MATCH (p:Product {productId: line.product})
MERGE (o)-[r:CONTAINS]->(p)
SET r.quantity = line.quantity,
    r.unitPriceMinor = line.price,
    r.currency = 'VND';
```

MERGE của phần seed không xóa quan hệ cũ nếu bạn sửa nội dung các mảng rồi chạy lại. Để giữ kết quả đối chiếu, dùng đúng bộ dữ liệu và database thực hành sạch, hoặc có quy trình đặt lại dữ liệu do bạn kiểm soát. Không chạy lệnh xóa rộng trên database dùng chung.

## 5. Bắt đầu bằng truy vấn một khách hàng

Đặt các tham số theo cách công cụ Cypher đang dùng hỗ trợ:

```text
customerId = "c-linh"
since = "2026-01-01T00:00:00Z"
limit = 10
```

Tra cứu lịch sử mua:

```cypher
MATCH (c:Customer {customerId: $customerId})
      -[:PLACED]->(o:Order)-[line:CONTAINS]->(p:Product)
WHERE o.status = 'COMPLETED'
RETURN o.orderId AS orderId,
       o.createdAt AS purchasedAt,
       p.productId AS productId,
       p.name AS productName,
       line.quantity AS quantity,
       line.unitPriceMinor AS unitPriceMinor,
       line.currency AS currency
ORDER BY purchasedAt DESC, orderId ASC, productId ASC;
```

Với c-linh, kết quả có một dòng bàn phím trong o-001. Truy vấn bắt đầu từ customerId có constraint, rồi đi qua quan hệ đã chỉ định. Nếu một đơn có nhiều dòng, mỗi dòng là một kết quả riêng: “một hàng kết quả” chưa chắc tương ứng “một đơn hàng”.

Không dùng ID nội bộ của node làm khóa nghiệp vụ trong REST API hoặc thông điệp tích hợp. customerId, orderId và productId do ứng dụng quản lý ổn định hơn trước việc nhập lại dữ liệu, chuyển môi trường hoặc thay đổi cấu trúc lưu trữ.

## 6. Tìm khách hàng có sản phẩm mua chung

```cypher
MATCH (me:Customer {customerId: $customerId})
      -[:PLACED]->(mine:Order)-[:CONTAINS]->(product:Product)
WHERE mine.status = 'COMPLETED'
  AND mine.createdAt >= datetime($since)
WITH DISTINCT me, product
MATCH (product)<-[:CONTAINS]-(theirs:Order)<-[:PLACED]-(peer:Customer)
WHERE theirs.status = 'COMPLETED'
  AND theirs.createdAt >= datetime($since)
  AND peer <> me
RETURN peer.customerId AS customerId,
       peer.displayName AS displayName,
       count(DISTINCT product) AS sharedProducts
ORDER BY sharedProducts DESC, customerId ASC
LIMIT $limit;
```

Linh có liên hệ với An và Minh; mỗi người có một sản phẩm chung là bàn phím. Hoa không được tính vì đơn của Hoa chưa hoàn tất. Với cùng điểm, customerId làm khóa sắp xếp phụ để kết quả dễ đối chiếu.

WITH DISTINCT me, product loại các lần mua lặp của khách hàng gốc trước bước mở rộng. count(DISTINCT product) đếm số sản phẩm chung khác nhau; count(*) có thể đếm nhiều đường đi do nhiều đơn lặp và làm sai ý nghĩa “sản phẩm chung”.

Điểm này chưa chuẩn hóa theo độ lớn lịch sử mua. Một người mua rất nhiều sản phẩm có thể có nhiều sản phẩm chung với mọi người. Nếu cần độ tương đồng như Jaccard, phải xác định tập sản phẩm của mỗi người và mẫu số tương ứng; không đổi tên sharedProducts thành “độ tương đồng 90%” khi chưa tính được một đại lượng như vậy.

## 7. Gợi ý sản phẩm từ các khách hàng liên quan

Truy vấn tiếp theo đi qua ba giai đoạn: lấy sản phẩm làm điểm nối, lấy tập khách hàng liên quan và lấy các sản phẩm ứng viên của họ.

```cypher
MATCH (me:Customer {customerId: $customerId})
      -[:PLACED]->(myOrder:Order)-[:CONTAINS]->(seed:Product)
WHERE myOrder.status = 'COMPLETED'
  AND myOrder.createdAt >= datetime($since)
WITH me, collect(DISTINCT seed) AS seeds
UNWIND seeds AS seed
MATCH (seed)<-[:CONTAINS]-(peerOrder:Order)<-[:PLACED]-(peer:Customer)
WHERE peer <> me
  AND peerOrder.status = 'COMPLETED'
  AND peerOrder.createdAt >= datetime($since)
WITH me, collect(DISTINCT peer) AS peers
UNWIND peers AS peer
MATCH (peer)-[:PLACED]->(otherOrder:Order)-[:CONTAINS]->(candidate:Product)
WHERE otherOrder.status = 'COMPLETED'
  AND otherOrder.createdAt >= datetime($since)
  AND candidate.active = true
  AND NOT EXISTS {
    MATCH (me)-[:PLACED]->(pastOrder:Order)-[:CONTAINS]->(candidate)
    WHERE pastOrder.status = 'COMPLETED'
  }
RETURN candidate.productId AS productId,
       candidate.name AS name,
       count(DISTINCT peer) AS supportingCustomers
ORDER BY supportingCustomers DESC, productId ASC
LIMIT $limit;
```

Với customerId = 'c-linh', since = '2026-01-01T00:00:00Z' và limit = 10, kết quả kỳ vọng:

| productId | name | supportingCustomers |
|---|---|---:|
| p-mouse | Chuột không dây | 2 |
| p-headset | Tai nghe | 1 |

Chuột được Minh và An mua. Minh mua chuột ở hai đơn nhưng vẫn chỉ đóng góp một phiếu. Tai nghe được An mua nên có một phiếu. Bàn phím bị loại vì Linh đã mua; màn hình không xuất hiện vì đơn của Hoa chưa hoàn tất.

Có hai mốc thời gian khác nhau về ý nghĩa:

- Các seed, khách hàng liên quan và ứng viên được xác định trong cửa sổ bắt đầu tại since.
- Điều kiện NOT EXISTS kiểm tra toàn bộ lịch sử đơn hoàn tất để loại sản phẩm đã mua, kể cả trước since.

Đây là lựa chọn nghiệp vụ có chủ đích. Nếu chỉ muốn tránh mua lặp trong 90 ngày, cần thêm thời gian vào truy vấn con. Ngược lại, không nên vô tình thêm cùng điều kiện thời gian vào mọi chỗ rồi cho rằng nó không làm đổi ý nghĩa gợi ý.

collect(DISTINCT peer) tránh mở rộng cùng một khách hàng nhiều lần do họ có nhiều sản phẩm chung. count(DISTINCT peer) tiếp tục bảo vệ ý nghĩa điểm khi người đó có nhiều đơn mua cùng một ứng viên. DISTINCT ở hai vị trí giải quyết hai giai đoạn khác nhau của luồng dữ liệu.

## 8. Gọi truy vấn từ Java bằng driver chính thức

Dùng dependency org.neo4j.driver:neo4j-java-driver, với phiên bản cụ thể tương thích server và JDK của dự án. Nếu framework đang quản lý dependency, ưu tiên cấu hình đó thay vì tự ép một driver không tương thích. Bài sử dụng API driver đồng bộ, phù hợp với ứng dụng Java phục vụ request theo luồng thông thường.

### 8.1. Vòng đời kết nối

```java
import org.neo4j.driver.AuthTokens;
import org.neo4j.driver.Driver;
import org.neo4j.driver.GraphDatabase;

public class GraphExample {
    public static void main(String[] args) {
        String uri = requiredEnv("NEO4J_URI");
        String username = requiredEnv("NEO4J_USERNAME");
        String password = requiredEnv("NEO4J_PASSWORD");
        String database = requiredEnv("NEO4J_DATABASE");

        try (Driver driver = GraphDatabase.driver(
                uri, AuthTokens.basic(username, password))) {
            driver.verifyConnectivity();
            CustomerProductGraph graph =
                new CustomerProductGraph(driver, database);
            var recommendations = graph.recommend(
                "c-linh",
                java.time.Instant.parse("2026-01-01T00:00:00Z"),
                10
            );
            recommendations.forEach(System.out::println);
        }
    }

    private static String requiredEnv(String name) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) {
            throw new IllegalStateException("Missing environment: " + name);
        }
        return value;
    }
}
```

Ví dụ URI cho môi trường phát triển cục bộ là neo4j://localhost:7687. Khi dùng dịch vụ từ xa, lấy URI và cấu hình TLS do môi trường cung cấp, chẳng hạn một URI neo4j+s:// phù hợp với chứng chỉ được tin cậy. Không tắt kiểm tra chứng chỉ để xử lý một lỗi cấu hình kết nối.

Đoạn main đóng driver khi chương trình kết thúc. Với dịch vụ chạy lâu, tạo một Driver dùng chung và đóng khi ứng dụng dừng. Driver quản lý pool kết nối và hỗ trợ dùng chung giữa các luồng. Session và transaction không phải đối tượng để chia sẻ tùy ý giữa các request hoặc luồng song song.

verifyConnectivity giúp phát hiện lỗi kết nối hoặc xác thực sớm trong ví dụ; nó không bảo đảm mọi request sau đó luôn kết nối được. Trong dịch vụ thực tế, quyết định việc khởi động có phụ thuộc database hay không theo yêu cầu sẵn sàng của ứng dụng.

### 8.2. DTO và lớp truy vấn

```java
public record Recommendation(
    String productId, String name, long supportingCustomers
) {}
```

```java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Result;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import static org.neo4j.driver.Values.parameters;

public final class CustomerProductGraph {
    private final Driver driver;
    private final String database;

    private static final String RECOMMEND = """
        MATCH (me:Customer {customerId: $customerId})
              -[:PLACED]->(myOrder:Order)-[:CONTAINS]->(seed:Product)
        WHERE myOrder.status = 'COMPLETED'
          AND myOrder.createdAt >= datetime($since)
        WITH me, collect(DISTINCT seed) AS seeds
        UNWIND seeds AS seed
        MATCH (seed)<-[:CONTAINS]-(peerOrder:Order)<-[:PLACED]-(peer:Customer)
        WHERE peer <> me
          AND peerOrder.status = 'COMPLETED'
          AND peerOrder.createdAt >= datetime($since)
        WITH me, collect(DISTINCT peer) AS peers
        UNWIND peers AS peer
        MATCH (peer)-[:PLACED]->(otherOrder:Order)-[:CONTAINS]->(candidate:Product)
        WHERE otherOrder.status = 'COMPLETED'
          AND otherOrder.createdAt >= datetime($since)
          AND candidate.active = true
          AND NOT EXISTS {
            MATCH (me)-[:PLACED]->(pastOrder:Order)-[:CONTAINS]->(candidate)
            WHERE pastOrder.status = 'COMPLETED'
          }
        RETURN candidate.productId AS productId,
               candidate.name AS name,
               count(DISTINCT peer) AS supportingCustomers
        ORDER BY supportingCustomers DESC, productId ASC
        LIMIT $limit
        """;

    public CustomerProductGraph(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public List<Recommendation> recommend(
            String customerId, Instant since, int limit) {
        if (customerId == null
                || !customerId.matches("[A-Za-z0-9_-]{1,64}")
                || since == null || limit < 1 || limit > 100) {
            throw new IllegalArgumentException("INVALID_RECOMMENDATION_REQUEST");
        }

        SessionConfig sessionConfig = SessionConfig.builder()
            .withDatabase(database)
            .build();
        TransactionConfig transactionConfig = TransactionConfig.builder()
            .withTimeout(Duration.ofSeconds(3))
            .build();

        try (Session session = driver.session(sessionConfig)) {
            return session.executeRead(tx -> {
                Result result = tx.run(RECOMMEND, parameters(
                    "customerId", customerId,
                    "since", since.toString(),
                    "limit", limit
                ));
                return result.list(row -> new Recommendation(
                    row.get("productId").asString(),
                    row.get("name").asString(),
                    row.get("supportingCustomers").asLong()
                ));
            }, transactionConfig);
        }
    }
}
```

Các giá trị customerId, since và limit được truyền qua parameters. Không nối chuỗi Cypher từ nội dung request. Ngoài nguy cơ injection, nối chuỗi tùy tiện làm khó quan sát và tái sử dụng kế hoạch truy vấn. Nhãn và loại relationship trong ví dụ là phần cố định của mô hình; nếu cần lựa chọn truy vấn động, dùng các mẫu do ứng dụng kiểm soát thay vì nhận một đoạn Cypher tùy ý từ client.

executeRead diễn đạt rõ ý định đọc và hỗ trợ cơ chế định tuyến phù hợp khi URI, driver và cụm đã cấu hình cho điều đó. Nó không phải cơ chế phân quyền thay thế quyền tài khoản database. Giới hạn timeout của transaction cũng không thay thế các timeout kết nối, lấy kết nối từ pool hoặc toàn bộ deadline HTTP; các ngân sách đó cần được đặt cùng nhau trong dịch vụ thực tế.

Result được chuyển thành DTO ngay trong callback. Không trả Result, stream lười hoặc đối tượng phụ thuộc vào transaction ra bên ngoài rồi mới đọc sau khi session đóng. Với lịch sử mua lớn, không dùng list() để tải không giới hạn: thiết kế trang hoặc luồng kết quả có vòng đời tài nguyên rõ ràng.

Ở phiên bản hiện tại của hàm recommend, danh sách rỗng có thể nghĩa là khách hàng không tồn tại, chưa mua hoặc chưa có ứng viên. Nếu API cần phân biệt 404 với “chưa có gợi ý”, kiểm tra sự tồn tại của Customer trong cùng luồng đọc và thiết kế phản hồi riêng. Lỗi kết nối vẫn phải được truyền thành lỗi dịch vụ, không được biến thành danh sách rỗng.

## 9. Ghi một đơn hàng trong một transaction

Một đồ thị chỉ hữu ích nếu các quan hệ phản ánh dữ liệu đúng. Không tạo Order thành công rồi để việc thêm dòng hàng thất bại ở request khác. Ví dụ dưới đây coi đơn hoàn tất được nhập một lần từ nguồn đơn hàng, dùng orderId ổn định từ nguồn đó.

Đầu vào có cấu trúc:

```java
import java.time.Instant;
import java.util.List;

public record OrderCommand(
    String orderId, String customerId, Instant createdAt, List<OrderLine> lines
) {}
```

```java
public record OrderLine(
    String productId, long quantity, long unitPriceMinor, String currency
) {}
```

Cypher dùng trong thao tác ghi:

```cypher
MATCH (customer:Customer {customerId: $customerId})
UNWIND $lines AS line
MATCH (product:Product {productId: line.productId})
WITH customer, collect({
  product: product,
  quantity: line.quantity,
  unitPriceMinor: line.unitPriceMinor,
  currency: line.currency
}) AS matched
WHERE size(matched) = size($lines)
CREATE (order:Order {
  orderId: $orderId,
  status: 'COMPLETED',
  createdAt: datetime($createdAt)
})
CREATE (customer)-[:PLACED]->(order)
WITH order, matched
UNWIND matched AS line
WITH order, line, line.product AS product
CREATE (order)-[contains:CONTAINS]->(product)
SET contains.quantity = line.quantity,
    contains.unitPriceMinor = line.unitPriceMinor,
    contains.currency = line.currency
RETURN order.orderId AS orderId, count(contains) AS lineCount;
```

Trước khi gọi transaction, ứng dụng phải kiểm tra:

- orderId, customerId và productId hợp lệ, không rỗng và đúng quy tắc định danh.
- createdAt có giá trị; thời gian lấy từ sự kiện nguồn đã được xác thực.
- Số dòng từ 1 đến 100 trong hợp đồng thực hành.
- Mỗi productId chỉ xuất hiện một lần; nếu đầu vào có dòng trùng phải gộp theo quy tắc rõ ràng hoặc từ chối.
- quantity dương, unitPriceMinor không âm và currency nằm trong danh sách được hỗ trợ.
- Chụp một bản sao bất biến của đầu vào trước khi callback có thể được chạy lại.

MATCH chỉ lấy Customer và Product đã tồn tại. Điều kiện size(matched) = size($lines) chặn trường hợp thiếu sản phẩm trước khi tạo đơn. Điều kiện này dựa trên đầu vào không trùng sản phẩm và constraint productId duy nhất; không bỏ các tiền đề đó rồi cho rằng việc đếm vẫn đủ để kiểm tra.

CREATE cho Order kết hợp unique constraint orderId khiến một ID đơn chỉ được tạo một lần. Toàn bộ node và relationship của đơn nằm trong cùng transaction. Nếu bất kỳ bước nào thất bại, transaction rollback thay vì để lại một đơn có một phần dòng hàng.

Một phương thức Java gọi truy vấn trên có dạng sau. WRITE_ORDER là nguyên văn chuỗi Cypher vừa trình bày, được khai báo bằng Java text block; phương thức nằm trong một lớp có Driver và database được inject:

```java
public String createCompletedOrder(OrderCommand command) {
    // validateOrder phải thực thi đầy đủ các quy tắc đầu vào ở trên.
    validateOrder(command);

    var lines = command.lines().stream()
        .map(line -> java.util.Map.<String, Object>of(
            "productId", line.productId(),
            "quantity", line.quantity(),
            "unitPriceMinor", line.unitPriceMinor(),
            "currency", line.currency()
        ))
        .toList();

    var params = parameters(
        "orderId", command.orderId(),
        "customerId", command.customerId(),
        "createdAt", command.createdAt().toString(),
        "lines", lines
    );

    try (Session session = driver.session(
            SessionConfig.forDatabase(database))) {
        return session.executeWrite(tx -> {
            Result result = tx.run(WRITE_ORDER, params);
            if (!result.hasNext()) {
                throw new IllegalArgumentException(
                    "UNKNOWN_CUSTOMER_OR_PRODUCT");
            }
            var row = result.single();
            if (row.get("lineCount").asLong() != lines.size()) {
                throw new IllegalStateException("INCOMPLETE_ORDER");
            }
            return row.get("orderId").asString();
        });
    }
}
```

validateOrder là phần validation nghiệp vụ cần được triển khai theo hợp đồng đã liệt kê; đoạn trên tập trung vào ranh giới transaction và chuyển tham số. Các DTO, bộ tham số và dữ liệu tham chiếu cần được chuẩn bị trước khi vào callback. Nếu có lời gọi xác thực hoặc tra cứu dịch vụ khác, không giữ transaction database mở trong lúc chờ lời gọi đó.

executeWrite có thể thực thi lại callback khi driver xử lý một lỗi đủ điều kiện retry. Callback chỉ thực hiện công việc trong Neo4j. Không gửi email, thu tiền, phát message hoặc tăng bộ đếm ở một hệ khác bên trong callback, vì những tác động đó không rollback cùng transaction và có thể bị thực hiện lặp.

orderId phải được tạo hoặc nhận từ nguồn trước khi vào callback. Sinh một ID nghiệp vụ mới ở mỗi lần retry sẽ làm mất khả năng đối chiếu cùng một lệnh. Nếu cần phát sự kiện sau khi ghi, thiết kế outbox hoặc một cơ chế giao nhận phù hợp thay vì giả định commit Neo4j và gửi message là một giao dịch chung.

### 9.1. Hoàn thiện validation cho thao tác ghi

Để phương thức trên có đủ validation tối thiểu, có thể bổ sung các helper sau vào cùng lớp. Đây là hợp đồng thực hành với hai loại tiền VND và USD; mở rộng danh sách phải đi cùng quy tắc đơn vị tiền.

```java
private static void validateOrder(OrderCommand command) {
    if (command == null
            || !validId(command.orderId())
            || !validId(command.customerId())
            || command.createdAt() == null
            || command.lines() == null
            || command.lines().isEmpty()
            || command.lines().size() > 100) {
        throw new IllegalArgumentException("INVALID_ORDER");
    }

    var seen = new java.util.HashSet<String>();
    for (OrderLine line : command.lines()) {
        if (line == null
                || !validId(line.productId())
                || line.quantity() <= 0
                || line.unitPriceMinor() < 0
                || !("VND".equals(line.currency())
                     || "USD".equals(line.currency()))) {
            throw new IllegalArgumentException("INVALID_ORDER_LINE");
        }
        if (!seen.add(line.productId())) {
            throw new IllegalArgumentException("DUPLICATE_PRODUCT_LINE");
        }
    }
}

private static boolean validId(String value) {
    return value != null && value.matches("[A-Za-z0-9_-]{1,64}");
}
```

Giữ danh sách lines của command bất biến ngay khi nhận vào tầng dịch vụ, chẳng hạn bằng List.copyOf sau khi kiểm tra dữ liệu. Không để luồng khác thay đổi danh sách giữa bước validation và bước tạo tham số. Các map tham số được tạo trong ví dụ là bất biến và được chuẩn bị trước transaction callback.

## 10. Tính duy nhất, retry và lỗi có thể quan sát

CREATE với orderId duy nhất ngăn hai transaction cùng tạo hai node Order mang cùng ID. Gửi lại cùng một đơn sẽ phát sinh xung đột định danh; ví dụ hiện tại chưa tự trả lại một phản hồi thành công tương đương lần đầu. Đây là sự khác nhau giữa “không tạo bản ghi trùng” và một API có hợp đồng idempotency đầy đủ.

Để xử lý việc nguồn gửi lại một sự kiện:

1. Giữ nguyên orderId hoặc ID sự kiện từ nguồn, không sinh một ID mới cho mỗi lần nhận.
2. Nếu đơn đã có, đối chiếu khách hàng, thời gian và toàn bộ tập dòng hàng với lệnh gốc.
3. Trả lại kết quả đã ghi khi nội dung tương đương; báo xung đột nếu cùng ID nhưng nội dung khác.
4. Nếu dùng hash nội dung để đối chiếu, tính hash ở phía dịch vụ từ biểu diễn chuẩn hóa, gồm thứ tự dòng và quy tắc loại tiền rõ ràng.
5. Chỉ đánh dấu sự kiện đã xử lý theo một thiết kế có thể phục hồi khi mất kết nối hoặc tiến trình dừng.

Không đổi CREATE thành MERGE trên toàn bộ thuộc tính rồi cho rằng mọi vấn đề đã được giải quyết. Ví dụ MERGE một Order với cả orderId và status có thể không khớp node mang cùng ID nhưng trạng thái khác, dẫn đến lỗi constraint. Cũng không giả định MERGE relationship cộng với unique constraint trên node tự giữ được mọi quy tắc duy nhất của quan hệ dưới các luồng ghi cạnh tranh.

Luồng ghi đơn hoàn tất của bài chỉ tạo một lần và không sửa nội dung đơn đã có. Nếu hệ thống nhận các sự kiện chuyển trạng thái như PENDING sang COMPLETED hoặc CANCELLED, cần một luồng cập nhật có kiểm soát thứ tự và phiên bản sự kiện. Gợi ý chỉ đúng khi trạng thái đồ thị đã phản ánh nguồn dữ liệu theo hợp đồng đó.

| Lỗi hoặc tình huống | Cách xử lý ở ứng dụng |
|---|---|
| Đầu vào sai hoặc sản phẩm trùng trong cùng đơn | Từ chối trước khi mở transaction |
| Thiếu Customer hoặc Product tham chiếu | Báo lỗi dữ liệu tham chiếu; không ghi đơn một phần |
| Vi phạm unique constraint orderId | Xác định có phải phát lại cùng lệnh hay xung đột nội dung |
| Lỗi xác thực hoặc quyền | Sửa cấu hình hoặc quyền; retry cùng thông tin sai không giải quyết được |
| Lỗi transient đủ điều kiện retry | Để managed transaction xử lý theo cấu hình và ngân sách retry |
| Mất kết nối hoặc timeout quanh commit | Giữ khả năng “đã ghi nhưng mất phản hồi”; đối chiếu bằng khóa nghiệp vụ trước khi quyết định gửi lại |
| Truy vấn trả danh sách rỗng | Phân biệt thiếu bằng chứng gợi ý với lỗi hạ tầng |

Không bắt mọi lỗi driver rồi trả danh sách rỗng. Với một endpoint gợi ý, có thể có chiến lược dự phòng như sản phẩm phổ biến, nhưng phản hồi và quan sát phải thể hiện được rằng hệ thống đã dùng dữ liệu dự phòng. Không biến sự cố database thành kết luận nghiệp vụ “khách hàng không có quan hệ”.

Ghi log mã lỗi, tên truy vấn, thời gian, số hàng kết quả và ID theo dõi request. Không ghi mật khẩu, URI chứa thông tin xác thực hoặc toàn bộ dữ liệu cá nhân. Với timeout, phân biệt thời gian lấy kết nối, thực thi transaction và deadline toàn request để xác định đúng nút thắt.

## 11. Dùng EXPLAIN và PROFILE để hiểu chi phí

Với các tham số đã khai báo, thêm EXPLAIN trước truy vấn gợi ý để xem kế hoạch mà không thực thi truy vấn. Sau đó, trên bộ dữ liệu thực hành hoặc dữ liệu thử có kiểm soát, dùng PROFILE để chạy truy vấn và xem số hàng cũng như công việc ở từng toán tử.

```cypher
EXPLAIN
MATCH (c:Customer {customerId: $customerId})
      -[:PLACED]->(o:Order)-[:CONTAINS]->(p:Product)
WHERE o.status = 'COMPLETED'
RETURN p.productId AS productId;
```

Thay EXPLAIN bằng PROFILE cho truy vấn đọc trên để quan sát thực thi. PROFILE thực sự chạy câu lệnh; không dùng tùy tiện với truy vấn ghi hoặc dữ liệu vận hành chỉ vì muốn xem kế hoạch.

Những điểm cần đọc:

- Điểm bắt đầu có tận dụng ràng buộc tra cứu customerId hay quét toàn bộ Customer?
- Bao nhiêu hàng xuất hiện sau mỗi bước mở rộng quan hệ?
- Các bước DISTINCT, aggregation và sắp xếp nhận bao nhiêu hàng?
- Số lần truy cập dữ liệu và mức dùng bộ nhớ có tăng mạnh ở sản phẩm phổ biến không?
- Ước lượng số hàng của planner có chênh đáng kể với số hàng thực tế trên dữ liệu đại diện không?

Tên toán tử cụ thể có thể thay đổi theo runtime và phiên bản. Hãy hiểu vai trò của nhóm toán tử tra cứu chỉ mục, mở rộng quan hệ, lọc, gom nhóm và sắp xếp thay vì phụ thuộc vào một ảnh chụp kế hoạch duy nhất.

### LIMIT không tự giới hạn toàn bộ phép duyệt

LIMIT 10 ở cuối truy vấn chỉ giới hạn số sản phẩm trả về sau khi tính điểm và sắp xếp. Trước đó, hệ thống có thể đã duyệt nhiều đơn và nhiều khách hàng. Hai collect(DISTINCT ...) cũng cần bộ nhớ cho tập seed và peer.

Một sản phẩm rất phổ biến có thể nối đến hàng triệu đơn. Từ sản phẩm đó mở rộng tới mọi khách hàng có thể đắt dù cuối cùng chỉ trả 10 kết quả. Cửa sổ thời gian giúp thu hẹp bằng chứng, nhưng nếu hệ thống duyệt quan hệ rồi mới lọc thời gian, nó vẫn có thể phải đi qua nhiều quan hệ cũ.

Các cách giảm chi phí phải thể hiện rõ tác động đến ý nghĩa:

| Cách làm | Điều cần đánh đổi hoặc kiểm tra |
|---|---|
| Giới hạn lịch sử làm seed theo thời gian | Có thể bỏ sở thích cũ; chưa chắc giảm hết chi phí duyệt cạnh |
| Chọn một số seed gần nhất | Đổi tập bằng chứng và có thể đổi thứ hạng |
| Loại sản phẩm quá phổ biến khỏi seed | Giảm chi phí và thiên lệch phổ biến nhưng mất một phần quan hệ |
| Giới hạn hoặc lấy mẫu peer | Điểm trở thành xấp xỉ; phải có quy tắc ổn định |
| Tính trước gợi ý theo lịch hoặc sự kiện | Tăng độ trễ dữ liệu và độ phức tạp cập nhật |
| Áp dụng timeout và ngân sách đầu vào | Giới hạn chi phí phục vụ, cần chiến lược phản hồi khi quá ngân sách |

Không thêm LIMIT tùy tiện giữa truy vấn rồi tiếp tục giải thích supportingCustomers như số khách hàng trên toàn bộ dữ liệu. Khi rút gọn tập bằng chứng, đổi tài liệu và cách giải thích điểm cho phù hợp.

Chỉ mục trên Order.createdAt không tự thay thế mọi bước duyệt từ Customer qua PLACED. Planner chọn kế hoạch dựa trên dạng truy vấn và thống kê. Tạo chỉ mục thêm chỉ sau khi có truy vấn và kế hoạch chứng minh nhu cầu; mỗi chỉ mục cũng có chi phí khi ghi.

## 12. Nhất quán khi đọc và giới hạn mở rộng

### Đọc sau ghi trong cụm

executeWrite và executeRead giúp driver dùng đúng ý định định tuyến, nhưng một lần đọc ở session khác không tự có mọi thông tin nhân quả của lần ghi trước. Trong cụm, node phục vụ đọc có thể chưa theo kịp thay đổi mới.

Neo4j hỗ trợ bookmarks để mang thông tin về tiến độ transaction giữa các lần làm việc có liên quan. Nếu yêu cầu “ghi đơn xong, request kế tiếp phải thấy ngay quan hệ mới”, quản lý bookmarks hoặc bookmark manager theo luồng nghiệp vụ và khả năng driver đang dùng. Không dùng sleep cố định như một bảo đảm nhất quán.

Một response của thao tác ghi có thể trả dữ liệu đã biết từ transaction vừa commit để tránh một lần đọc không cần thiết. Với gợi ý, xác định mức dữ liệu cũ chấp nhận được; một hệ thống cập nhật graph bất đồng bộ từ nguồn đơn hàng còn có độ trễ của pipeline trước cả vấn đề đọc từ bản sao.

### Transaction không bao trùm mọi hệ thống

Transaction trong bài giữ việc tạo Order và relationship trong cùng database. Nó không bao trùm một API thanh toán, message broker hoặc một database khác. Nếu nguồn đơn hàng nằm ở một hệ khác, cần thiết kế giao nhận sự kiện và đối chiếu dữ liệu; không coi graph là luôn cập nhật tức thời chỉ vì câu Cypher ghi là nguyên tử.

Nhiều HTTP request phân trang hoặc nhiều truy vấn riêng lẻ cũng không tự tạo một snapshot cố định của đồ thị đang đổi. Thứ hạng gợi ý có thể đổi khi có đơn mới hoặc sản phẩm ngừng bán. Nếu cần báo cáo có thể tái lập, ghi rõ mốc dữ liệu và phiên bản thuật toán thay vì dựa vào kết quả gợi ý trực tiếp ở thời điểm bất kỳ.

### Kích thước đồ thị và cách mở rộng

Đồ thị giúp biểu đạt quan hệ và tránh để ứng dụng tự nối từng bước qua mạng, nhưng không loại bỏ chi phí tổ hợp khi có nhiều nhánh. Với lưu lượng tăng, đo riêng độ trễ truy vấn, số quan hệ duyệt, bộ nhớ, tỷ lệ timeout và tải ghi.

Không mặc định coi thêm node vào cụm là tự chia mọi đồ thị thành các phần nhỏ để cùng tăng tốc một phép duyệt. Khả năng chịu lỗi, mở rộng đọc, phân bố database và phân mảnh dữ liệu là những vấn đề khác nhau, phụ thuộc kiến trúc triển khai. Trước khi chọn cấu hình, xác định dữ liệu phải nằm cùng nhau và những đường đi cần thực hiện thường xuyên.

Nếu thực tế chỉ cần tra cứu khách hàng theo ID hoặc lưu tài liệu đơn hàng rồi đọc nguyên vẹn, mô hình graph có thể không đem lại lợi ích tương xứng. Bài chọn Neo4j vì câu hỏi trung tâm đi qua quan hệ nhiều bước và cần giải thích quan hệ đó cho người dùng.

## 13. Bảo vệ quyền truy cập theo quan hệ

Biết customerId không đồng nghĩa được phép xem lịch sử mua hoặc gợi ý được suy ra từ dữ liệu của khách hàng đó. Tầng API phải xác thực người gọi và kiểm tra quyền trước khi gọi lớp truy vấn.

Trong hệ thống nhiều tenant, chỉ lọc tenant ở Customer khởi đầu có thể vẫn làm phép duyệt đi qua Product dùng chung để chạm đến khách hàng tenant khác. Cần thiết kế danh tính, ranh giới dữ liệu và mọi bước mở rộng theo chính sách tenant; không để kết quả hoặc điểm gợi ý tiết lộ quan hệ mua ngoài phạm vi được phép.

Tên hiển thị trong bộ dữ liệu chỉ là dữ liệu minh họa. Khi triển khai, trả thông tin giải thích tối thiểu cần thiết, ví dụ “được nhiều khách hàng có sản phẩm mua chung lựa chọn”, thay vì công khai danh tính và lịch sử của từng peer cho người dùng cuối.

## 14. Bài tập kiểm chứng kết quả

Thực hiện trên đúng bộ dữ liệu thực hành và giữ lại kết quả trước mỗi thay đổi.

1. **Truy vấn nền:** chạy lịch sử mua của c-linh, sau đó truy vấn peer. Kết quả có một sản phẩm đã mua và hai peer An, Minh.
2. **Thứ hạng:** chạy gợi ý với since ban đầu. Chuột có điểm 2, tai nghe có điểm 1.
3. **Chống đếm lặp:** quan sát Minh có hai đơn chứa chuột. Điểm chuột vẫn bằng 2 vì chỉ có hai khách hàng hỗ trợ khác nhau.
4. **Trạng thái đơn:** đổi riêng o-004 sang COMPLETED trong database thực hành. Hoa trở thành một peer và màn hình có thể xuất hiện với điểm 1. Khôi phục PENDING để các bước sau dùng bộ dữ liệu gốc.
5. **Sản phẩm ngừng bán:** đặt p-headset.active = false. Tai nghe biến mất khỏi gợi ý. Khôi phục true sau khi đối chiếu.
6. **Cửa sổ thời gian:** chọn since sau mọi đơn trong bộ dữ liệu. Danh sách gợi ý rỗng; điều này khác lỗi kết nối.
7. **Loại sản phẩm đã mua:** thêm một đơn hoàn tất cho Linh chứa chuột bằng một orderId mới qua luồng ghi. Chuột không còn là ứng viên. Kết quả khác không chỉ vì điểm thay đổi mà vì quy tắc loại lịch sử mua.
8. **Transaction và tham chiếu:** gửi một đơn mới có một productId không tồn tại. Kỳ vọng không có Order mới và không có dòng hàng ghi một phần.
9. **Định danh đơn:** gửi lại một orderId đã có. Kỳ vọng xung đột unique; nếu bổ sung idempotency, đối chiếu cả nội dung thay vì bỏ qua mọi lỗi.
10. **Kế hoạch:** dùng EXPLAIN rồi PROFILE với dữ liệu thử đại diện. Giải thích điểm bắt đầu và nơi số hàng tăng mạnh.
11. **Lỗi hạ tầng:** trong môi trường thực hành biệt lập, ngắt kết nối và quan sát lỗi. API không được trả một danh sách rỗng như thể truy vấn đã thành công.

Sau bước thêm đơn, dữ liệu đã khác bộ seed ban đầu. Không tiếp tục so mọi kết quả với bảng thứ hạng gốc mà không tính đến thay đổi đó. Nếu muốn chạy lại từ đầu, dùng quy trình đặt lại database thực hành do bạn kiểm soát.

## 15. Những quyết định phải giải thích được

| Câu hỏi | Cơ sở trả lời |
|---|---|
| Vì sao có node Order? | Giữ danh tính từng lần mua, trạng thái, thời gian và dòng hàng |
| Vì sao giá nằm trên CONTAINS? | Đây là giá tại thời điểm của một dòng đơn cụ thể |
| Vì sao có constraint định danh? | Bảo vệ tính duy nhất và hỗ trợ điểm bắt đầu tra cứu |
| Vì sao constraint node chưa đủ cho mọi bất biến? | Số lượng và cấu trúc relationship còn do luồng ghi giữ |
| Vì sao phải đếm DISTINCT peer? | Điểm dựa trên người khác nhau, không dựa trên số đường đi |
| Vì sao loại lịch sử mua có cửa sổ khác phần tìm peer? | Hai điều kiện thể hiện hai quy tắc nghiệp vụ riêng |
| Vì sao Result phải đọc trong callback? | Kết quả phụ thuộc vào vòng đời transaction và session |
| Vì sao không gửi message trong callback retry? | Tác động bên ngoài không rollback và có thể thực hiện lặp |
| Vì sao LIMIT cuối không đủ kiểm soát chi phí? | Việc duyệt, gom nhóm và sắp xếp có thể đã xảy ra trước LIMIT |
| Vì sao cần bookmarks khi có quan hệ đọc sau ghi? | Session đọc cần mang thông tin nhân quả phù hợp trong cụm |

Kết quả của bài là một phép gợi ý có thể truy ngược cách tính: từ khách hàng, qua các đơn hoàn tất và sản phẩm chung, đến các peer và sản phẩm ứng viên. Chất lượng giải pháp phụ thuộc đồng thời vào mô hình dữ liệu, ý nghĩa điểm, hợp đồng ghi và phạm vi duyệt; một câu Cypher chạy ra kết quả chưa đủ để chứng minh hệ thống đúng hoặc phục vụ được dữ liệu lớn.
