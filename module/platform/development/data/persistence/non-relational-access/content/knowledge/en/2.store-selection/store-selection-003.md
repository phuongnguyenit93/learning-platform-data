# Yêu cầu truy vấn theo khóa, điều kiện, quan hệ hoặc tìm kiếm

## 1. Vì sao phải bắt đầu từ câu hỏi ứng dụng cần truy vấn gì?

Khi lựa chọn kho dữ liệu NoSQL cho ứng dụng Java, tên công nghệ chỉ là bước sau. Câu hỏi đầu tiên là: **ứng dụng cần lấy đúng dữ liệu nào, bằng đầu vào nào, theo thứ tự nào, với độ trễ và độ mới ra sao?** Một mô hình lưu trữ có thể ghi nhanh nhưng lại buộc ứng dụng quét rất nhiều bản ghi cho truy vấn quan trọng nhất.

Trong phạm vi **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta xem xét bốn kiểu truy cập thường gặp ở các kho document, key-value, wide-column và graph:

1. **Theo khóa**: đã biết định danh, cần lấy hoặc cập nhật đúng một đối tượng.
2. **Theo điều kiện**: lọc nhiều thuộc tính, sắp xếp và phân trang một tập kết quả.
3. **Theo quan hệ**: đi qua các cạnh nối đối tượng để tìm hàng xóm, đường đi hoặc mẫu liên kết.
4. **Theo nội dung tìm kiếm**: người dùng nhập từ khóa; hệ thống phân tích văn bản, xếp hạng mức liên quan và đôi khi gợi ý/sửa lỗi chính tả.

Ví dụ trong một hệ thống thương mại điện tử:

| Nghiệp vụ | Yêu cầu truy vấn cụ thể | Kiểu truy cập nổi bật |
|---|---|---|
| Mở chi tiết sản phẩm | Biết `productId`, lấy một sản phẩm | Theo khóa |
| Xem danh sách sản phẩm | `tenantId`, danh mục, khoảng giá, trạng thái; sắp xếp theo giá | Theo điều kiện |
| Gợi ý sản phẩm liên quan | Từ sản phẩm hiện tại, theo các quan hệ “cùng nhóm”, “thường mua cùng” | Theo quan hệ |
| Tìm “laptop mỏng nhẹ” | Phân tích cụm từ, xếp hạng theo độ phù hợp | Tìm kiếm văn bản |

Một API có thể kết hợp nhiều kiểu: tìm kiếm từ khóa trước, lọc theo giá sau, cuối cùng lấy chi tiết theo khóa. Vì vậy **không có quy tắc “mỗi kiểu truy vấn tương ứng duy nhất một database”**; quyết định dựa trên truy vấn chi phối tải hệ thống và những truy vấn phải được phục vụ trực tiếp, hiệu quả.

## 2. Viết “hợp đồng truy vấn” trước khi chọn kho

Với mỗi endpoint hoặc tác vụ xử lý, mô tả đủ các yếu tố sau:

| Câu hỏi cần làm rõ | Ví dụ cho `GET /products` |
|---|---|
| Đầu vào xác định kết quả | `tenantId`, `category`, `minPrice`, `maxPrice`, `cursor` |
| Điều kiện bắt buộc và tùy chọn | Bắt buộc giới hạn tenant; category và giá có thể tùy chọn |
| Kết quả cần trả | 20 sản phẩm, chỉ các trường `id`, `name`, `price` |
| Thứ tự và phân trang | Giá tăng dần, `_id` làm khóa phân xử khi trùng giá; dùng cursor |
| Quy mô và phân bố | Số sản phẩm mỗi tenant, danh mục phổ biến, độ lệch lưu lượng |
| Tải đọc/ghi | Truy vấn/s, cập nhật/s, tỷ lệ đọc/ghi lúc cao điểm |
| Ngân sách độ trễ | Chẳng hạn p95 dưới 100 ms tại tầng lưu trữ, là mục tiêu giả định để kiểm thử |
| Nhất quán và độ mới | Giá phải mới đến mức nào? Chấp nhận trễ cập nhật chỉ mục tìm kiếm bao lâu? |
| Độ tin cậy và bảo mật | Timeout, retry, cô lập tenant, phân quyền theo người dùng |

“p95 dưới 100 ms” nghĩa là 95% truy vấn trong phép đo hoàn tất không quá 100 ms. Đây **không phải cam kết của bất kỳ sản phẩm nào**. Cần đo trong môi trường có dữ liệu, số kết nối và mức tải tương tự thực tế.

Một danh sách màn hình là chưa đủ: hai API cùng “lọc sản phẩm” có thể dẫn đến thiết kế trái ngược nếu một API luôn biết tenant và danh mục, còn API kia cần lọc tùy ý hàng chục thuộc tính.

## 3. Truy vấn theo khóa: xác định đường đi ngắn nhất đến bản ghi

Truy vấn theo khóa có dạng:

```text
GET product:{productId} -> một giá trị hoặc "không tìm thấy"
GET session:{sessionId} -> trạng thái phiên, kèm thời hạn sống
```

**Redis** đặc biệt phù hợp với cache, session, bộ đếm hoặc dữ liệu cần đọc/ghi theo khóa với độ trễ thấp. Ứng dụng biết tên khóa, dùng `GET`, `SET`, `HGET` hoặc các cấu trúc dữ liệu tương ứng. Ví dụ Java với Jedis (giả sử `JedisPool pool` đã được cấu hình):

```java
String redisKey = "product:" + productId;
try (Jedis jedis = pool.getResource()) {
    // Lưu bản sao dữ liệu có TTL 5 phút.
    jedis.setex(redisKey, 300, productJson);

    // Đọc trực tiếp theo khóa.
    String cachedJson = jedis.get(redisKey);
}
```

Trong mô hình cache-aside, khi cache miss, ứng dụng đọc từ nguồn dữ liệu chính rồi điền cache. Khi bản gốc thay đổi, cần có chính sách xóa/cập nhật cache và chấp nhận khoảng thời gian dữ liệu có thể cũ. TTL giới hạn tuổi tồn tại của khóa nhưng **không tự đảm bảo tính nhất quán**; việc mất dữ liệu do cấu hình lưu bền hoặc eviction cũng cần được tính đến.

Theo khóa không đồng nghĩa với Redis:

- **MongoDB** đọc document bằng `_id` hoặc khóa duy nhất được đánh chỉ mục; thích hợp khi cần lưu đối tượng dạng document cùng các truy vấn điều kiện khác.
- **Cassandra** đọc hiệu quả khi chỉ ra đầy đủ partition key; phù hợp cho khối lượng lớn dữ liệu phân vùng theo lối truy cập đã biết.
- **Neo4j** cũng có thể tìm node theo thuộc tính được lập chỉ mục, nhưng lợi thế nổi bật xuất hiện khi phải duyệt các quan hệ tiếp theo.

Khi thiết kế khóa cần quyết định **định danh duy nhất**, namespace (ví dụ `tenant:product:id`), khả năng khóa quá nóng, thời hạn sống, số bản ghi mỗi partition và cách xử lý nếu không tìm thấy dữ liệu. Không dùng `KEYS *` trong Redis để tạo chức năng liệt kê/lọc trực tuyến; nó quét không gian khóa và có thể gây ảnh hưởng lớn khi dữ liệu nhiều. `SCAN` giúp duyệt từng phần cho tác vụ vận hành, nhưng cũng không thay thế một chỉ mục truy vấn nghiệp vụ.

## 4. Truy vấn theo điều kiện: lựa chọn chỉ mục và thứ tự dữ liệu

Một truy vấn theo điều kiện thường gồm ba phần:

```text
WHERE tenantId = ? AND category = ? AND price BETWEEN ? AND ?
ORDER BY price ASC, id ASC
LIMIT 20
```

Để chạy tốt, kho dữ liệu cần một **access path** cho điều kiện và thứ tự kết quả. Nếu không, nó có thể quét quá nhiều bản ghi rồi lọc hoặc sắp xếp trong bộ nhớ.

### 4.1. MongoDB: lọc document bằng chỉ mục phù hợp

Ví dụ tập hợp `products` có các trường `tenantId`, `category`, `price`, `name`. Một truy vấn cố định có hai điều kiện bằng nhau và khoảng giá có thể dùng chỉ mục ghép:

```javascript
db.products.createIndex({
  tenantId: 1,
  category: 1,
  price: 1,
  _id: 1
});

db.products.find(
  {
    tenantId: "tenant-7",
    category: "laptop",
    price: { $gte: 10000000, $lte: 30000000 }
  },
  { name: 1, price: 1 }
).sort({ price: 1, _id: 1 }).limit(20);
```

Thứ tự trường trong chỉ mục quan trọng: ở ví dụ này, các trường so sánh bằng đứng trước trường theo khoảng giá, sau đó là khóa giúp sắp xếp ổn định. Nếu truy vấn bỏ `category` hoặc sắp xếp theo `createdAt`, chỉ mục trên có thể không còn là đường truy cập tốt nhất. Cần kiểm tra từng nhóm truy vấn thực tế.

Trong Java, MongoDB Sync Driver biểu diễn cùng logic bằng các bộ lọc và thứ tự sắp xếp:

```java
var filter = Filters.and(
    Filters.eq("tenantId", tenantId),
    Filters.eq("category", "laptop"),
    Filters.gte("price", minPrice),
    Filters.lte("price", maxPrice)
);

List<Document> results = collection.find(filter)
    .sort(Sorts.orderBy(
        Sorts.ascending("price"),
        Sorts.ascending("_id")))
    .limit(20)
    .into(new ArrayList<>());
```

Đây là ví dụ cho một trang đầu. Với dữ liệu lớn và trang sâu, nên cân nhắc **keyset/cursor pagination** dựa trên cặp `(price, _id)` của kết quả cuối, thay cho `skip` có offset rất lớn. Nếu giá có thể thay đổi trong lúc phân trang, phải chấp nhận hoặc xử lý riêng hiện tượng kết quả bị dịch chuyển.

Dùng `explain("executionStats")` kiểm tra kế hoạch thực thi, số khóa/chứng từ đã xem xét, số bản ghi trả về và thao tác sắp xếp. Chỉ mục giúp tăng tốc đọc nhưng tiêu tốn dung lượng và làm tăng chi phí ghi/cập nhật. Lập chỉ mục tràn lan cho mọi tổ hợp bộ lọc là một chi phí lớn.

### 4.2. Cassandra: thiết kế bảng theo đúng truy vấn

**Cassandra** tổ chức dữ liệu theo partition key và clustering columns. Không nên kỳ vọng có thể thêm tùy ý mọi điều kiện `WHERE` như với công cụ tìm kiếm. Giả sử cần lấy 20 đơn gần nhất của một khách trong một tháng:

```sql
CREATE TABLE orders_by_customer (
    customer_id text,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    total decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);

SELECT order_id, total, created_at
FROM orders_by_customer
WHERE customer_id = 'c-42'
  AND month_bucket = '2026-11'
LIMIT 20;
```

Ở đây, `(customer_id, month_bucket)` là **partition key ghép**, còn `created_at` và `order_id` xác định thứ tự trong partition. Truy vấn đúng partition và thứ tự clustering là trường hợp Cassandra phục vụ rất tốt. Bucket theo tháng là **một lựa chọn cần kiểm chứng bằng kích thước partition và phân bố ghi**; nếu một khách phát sinh quá nhiều đơn trong tháng, có thể cần bucket nhỏ hơn.

Ví dụ dùng Cassandra Java Driver:

```java
PreparedStatement statement = session.prepare(
    "SELECT order_id, total, created_at " +
    "FROM orders_by_customer " +
    "WHERE customer_id = ? AND month_bucket = ? LIMIT ?");

ResultSet rows = session.execute(
    statement.bind(customerId, "2026-11", 20));
```

Nếu nghiệp vụ cần “tất cả đơn có `status = PAID` trên mọi khách hàng”, bảng trên không có đường truy cập phù hợp. Các hướng giải quyết gồm tạo bảng dành riêng cho truy vấn, thay đổi mô hình phân vùng, dùng chỉ mục/phương án tìm kiếm được hỗ trợ và đánh giá chi phí thực tế. Không thêm `ALLOW FILTERING` để hợp thức hóa việc quét dữ liệu lớn mà chưa đo rủi ro.

Đối với Cassandra, cần chú ý partition quá lớn, khóa nóng, số tombstone, tác động của TTL, consistency level và số partition phải đọc. **Một truy vấn qua nhiều partition** có thể làm tăng độ trễ đáng kể ngay cả khi từng partition được đọc nhanh.

### 4.3. So sánh khả năng lọc

| Tình huống | MongoDB | Cassandra | Redis |
|---|---|---|---|
| Lọc nhiều thuộc tính đã biết trước | Chỉ mục ghép và truy vấn document là lựa chọn tự nhiên | Phải thiết kế bảng/partition theo mẫu truy vấn | Cần tự duy trì cấu trúc truy cập hoặc dùng khả năng indexing phù hợp |
| Đọc luồng dữ liệu theo một partition | Thực hiện được khi có chỉ mục thích hợp | Rất phù hợp với partition + clustering key | Phụ thuộc cách mô hình hóa khóa và cấu trúc dữ liệu |
| Thay đổi bộ lọc liên tục | Linh hoạt hơn, nhưng phải cân bằng số chỉ mục | Khó nếu truy vấn lệch khỏi bảng đã thiết kế | Không tự có khả năng lọc tùy ý trên các giá trị |
| Sắp xếp/phân trang | Cần chỉ mục khớp bộ lọc và thứ tự; ưu tiên cursor khi trang sâu | Trong phạm vi partition theo clustering order, dùng paging state khi phù hợp | Phải thiết kế sorted set/index riêng nếu nghiệp vụ cần |

## 5. Truy vấn theo quan hệ: duyệt cạnh và kiểm soát độ mở rộng

Giả sử cần tìm người dùng mà **bạn của người dùng hiện tại đang theo dõi**, hoặc xác định đường phụ thuộc giữa các dịch vụ. Mẫu truy vấn là duyệt các cạnh, có thể lặp qua nhiều bước:

```text
User A --FOLLOWS--> User B --FOLLOWS--> User C
```

Trong Neo4j, truy vấn tìm gợi ý theo dõi qua hai bước có thể viết:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;

MATCH (u:User {id: $userId})-[:FOLLOWS]->(friend:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> u
  AND NOT EXISTS {
    MATCH (u)-[:FOLLOWS]->(candidate)
  }
RETURN candidate.id AS userId,
       count(DISTINCT friend) AS mutualConnections
ORDER BY mutualConnections DESC, userId ASC
LIMIT 20;
```

Ràng buộc duy nhất giúp truy cập node xuất phát theo id; từ đó cơ sở dữ liệu duyệt các quan hệ. Nhưng **độ trễ phụ thuộc mạnh vào số cạnh cần duyệt**. Nếu một tài khoản theo dõi hàng triệu tài khoản, truy vấn hai bước có thể tạo tập trung gian rất lớn. Cần giới hạn số bước, phân biệt loại cạnh, kiểm tra bậc của node và dùng `PROFILE` để xem số hàng và số lần truy cập.

Trong ứng dụng Java dùng Neo4j Java Driver:

```java
try (var neoSession = driver.session()) {
    List<String> ids = neoSession.executeRead(tx ->
        tx.run(
            "MATCH (u:User {id: $id})-[:FOLLOWS]->(f:User) " +
            "RETURN f.id AS id LIMIT 20",
            Map.of("id", userId)
        ).list(record -> record.get("id").asString())
    );
}
```

Truy vấn Java minh họa một bước duyệt đơn giản; truy vấn Cypher phía trên minh họa hai bước và xếp hạng gợi ý. Lời giải graph thường phù hợp khi **mối quan hệ và các đường đi là trọng tâm**, đặc biệt khi kiểu cạnh hoặc độ sâu duyệt thay đổi. Nếu chỉ cần nối một hoặc hai tập thực thể đơn giản, document hoặc cơ sở dữ liệu quan hệ vẫn có thể đáp ứng hiệu quả; nên so sánh bằng truy vấn và dữ liệu thực.

## 6. Truy vấn tìm kiếm: văn bản, độ phù hợp và lọc kết quả

Khi người dùng nhập “tai nghe chống ồn giá rẻ”, họ có thể kỳ vọng hệ thống hiểu từ, cụm từ, cách viết gần đúng, từ đồng nghĩa, thứ tự kết quả và gợi ý. Đây là bài toán khác với tìm theo khóa hoặc so sánh bằng một trường.

Một **chỉ mục tìm kiếm** thường cần các quyết định:

- Trường nào được lập chỉ mục: tên, mô tả, nhãn, thuộc tính; trọng số từng trường.
- Phân tích ngôn ngữ: chuẩn hóa, tách từ, dấu tiếng Việt, từ đồng nghĩa và lỗi chính tả.
- Cách xếp hạng: độ liên quan của văn bản, độ phổ biến, độ mới, điều kiện nghiệp vụ.
- Bộ lọc bắt buộc: tenant, quyền truy cập, trạng thái hiển thị, giá.
- Độ mới của chỉ mục: sau khi ghi, bao lâu tài liệu mới tìm thấy được?

**MongoDB** có truy vấn văn bản cơ bản với `$text` và text index. Những nhu cầu tìm kiếm chuyên sâu có thể dùng Atlas Search/khả năng tìm kiếm tương ứng của triển khai đang dùng hoặc dịch vụ chuyên dụng như OpenSearch/Elasticsearch. **Redis** cần cơ chế indexing/search bổ sung nếu muốn tìm theo nhiều trường hay văn bản. **Neo4j** có full-text index cho node/relationship trong các phiên bản hỗ trợ, nhưng thế mạnh chính vẫn là duyệt quan hệ. **Cassandra** không nên được xem là công cụ tìm kiếm văn bản tự do chỉ vì có thể lưu chuỗi.

Ví dụ với text index cơ bản của MongoDB:

```javascript
db.products.createIndex({
  tenantId: 1,
  name: "text",
  description: "text"
});

db.products.find(
  {
    tenantId: "tenant-7",
    $text: { $search: "tai nghe chong on" }
  },
  {
    name: 1,
    score: { $meta: "textScore" }
  }
).sort({ score: { $meta: "textScore" } }).limit(20);
```

Ví dụ này chỉ minh họa **tìm theo từ trong text index**, không hàm ý MongoDB `$text` tự xử lý tốt mọi biến thể ngôn ngữ tiếng Việt, typo, autocomplete hoặc semantic search. Muốn các tính năng đó phải đánh giá trình phân tích ngôn ngữ và công cụ tìm kiếm thực tế. Đối với hệ thống nhiều tenant, điều kiện kiểm soát truy cập phải được cưỡng chế nhất quán trong luồng truy vấn; không chỉ lọc kết quả sau khi đã đưa dữ liệu nhạy cảm ra ngoài.

Khi đồng bộ dữ liệu từ database chính sang search index, cần quản lý cập nhật trễ, bản ghi bị xóa, sự kiện lặp, khả năng phát lại và hành vi khi search service không sẵn sàng. Không nên giả định ghi thành công vào database là lập tức tìm thấy dữ liệu qua chỉ mục bất đồng bộ.

## 7. Kết hợp nhiều kiểu truy vấn trong cùng nghiệp vụ

Một luồng “tìm và xem sản phẩm” có thể được triển khai như sau:

```mermaid
flowchart LR
    A[Người dùng nhập từ khóa] --> B[Search index: tìm và xếp hạng ID]
    B --> C[Lọc tenant, quyền truy cập và trạng thái]
    C --> D[Kho document: lấy dữ liệu chi tiết theo ID]
    D --> E[Redis: cache các đối tượng đọc nhiều]
    E --> F[Trả danh sách sản phẩm]
```

Sơ đồ thể hiện các trách nhiệm logic; tùy cách triển khai, bộ lọc bảo mật phải được đẩy vào bước truy vấn tìm kiếm thích hợp, và cache có thể được kiểm tra trước khi đọc database. Đây không phải chuỗi gọi bắt buộc cho mọi request.

Khi kết hợp MongoDB, Redis, Cassandra, Neo4j hoặc công cụ search, một sự kiện cập nhật có thể phải xuất hiện ở nhiều nơi. Ví dụ đổi giá sản phẩm:

1. Ghi thay đổi vào nguồn dữ liệu có thẩm quyền.
2. Phát sự kiện thay đổi một cách đáng tin cậy (ví dụ transactional outbox nếu kiến trúc phù hợp).
3. Worker cập nhật/chấm dứt hiệu lực bản sao cache và chỉ mục tìm kiếm.
4. Quan sát độ trễ đồng bộ, retry có backoff và bảo đảm xử lý idempotent.

Không có giao dịch ACID xuyên nhiều kho một cách tự động. Nếu dữ liệu search hoặc cache có thể trễ vài giây thì phải mô tả rõ với nghiệp vụ. Nếu giá dùng để tính tiền phải chính xác, dịch vụ đặt hàng phải kiểm tra giá hợp lệ ở **nguồn có thẩm quyền** ngay trước khi chốt giao dịch, thay vì tin tuyệt đối vào kết quả tìm kiếm hoặc cache.

## 8. Chọn giải pháp bằng mẫu truy vấn chi phối

| Nhu cầu chủ đạo | Điểm xuất phát nên thử nghiệm | Điều kiện khiến cần cân nhắc lại |
|---|---|---|
| Đọc/ghi theo ID, session, cache hoặc counter | Redis/key-value; cân nhắc kho chính cho dữ liệu cần bền vững | Cần lọc tùy ý, tìm văn bản, giao dịch liên thực thể hoặc vượt ngân sách bộ nhớ |
| Document có cấu trúc biến đổi, lọc theo thuộc tính đã lập chỉ mục | MongoDB/document | Quá nhiều tổ hợp lọc, điều kiện search phức tạp, cập nhật nhiều document đòi hỏi cân nhắc giao dịch |
| Khối lượng lớn, mẫu truy vấn cố định theo partition và thời gian | Cassandra/wide-column | Truy vấn liên partition tùy ý, nhiều join hoặc cần truy vấn ad hoc khó dự báo |
| Duyệt đường đi, quan hệ nhiều bước, pattern graph | Neo4j/graph | Chỉ cần tra cứu khóa đơn giản; độ mở rộng tập cạnh quá lớn mà không giới hạn được |
| Full-text, ranking, autocomplete, typo tolerance | Search index chuyên dụng hoặc khả năng search của kho hiện dùng | Nguồn dữ liệu cần cập nhật tức thì, yêu cầu giao dịch chặt chẽ hoặc chi phí vận hành thêm không phù hợp |

Đây là **điểm xuất phát để kiểm chứng**, không phải phép ánh xạ cứng. Chẳng hạn MongoDB cũng có truy vấn theo khóa; Redis có sorted set; Cassandra có một số khả năng indexing mở rộng tùy phiên bản và cấu hình; Neo4j cũng có các loại chỉ mục. Điều quan trọng là **mẫu truy vấn nào chạy thường xuyên nhất và có thể được phục vụ bằng đường truy cập nào**.

Khi chọn, đánh giá đồng thời:

- **Hiệu năng và mở rộng**: p50/p95/p99, throughput, số partition/khóa được đọc, điểm nóng, chi phí khi tăng dữ liệu 10 lần.
- **Nhất quán**: yêu cầu read-your-writes, stale read, mức nhất quán của Cassandra, cơ chế sao chép và cách failover tác động đến dữ liệu đọc được.
- **Giao dịch**: phạm vi atomic cần thiết; giao dịch một document/đa document, nhiều khóa hay nhiều node có khác nhau về chi phí và bảo đảm.
- **Lỗi và thời gian chờ**: timeout, retry an toàn, request trùng, connection pool, circuit breaker, dữ liệu có thể đọc khi một node không khả dụng.
- **Vận hành**: bộ nhớ và eviction của Redis, chỉ mục MongoDB, compaction/tombstone Cassandra, mật độ cạnh và bộ nhớ Neo4j, dung lượng search index, backup/restore, giám sát.

Đặc biệt, **retry một lệnh ghi không mặc nhiên an toàn**. Ghi đặt giá trị theo ID có thể idempotent, trong khi tăng bộ đếm hoặc tạo giao dịch mới có thể tạo hiệu ứng kép nếu lặp không kiểm soát. Thiết kế idempotency key hoặc cơ chế chống ghi trùng tùy nghiệp vụ.

## 9. Quy trình quyết định và kiểm chứng trong ứng dụng Java

Có thể thực hiện qua năm bước:

**Bước 1 — Liệt kê truy vấn thực tế.** Thu thập endpoint, job nền và yêu cầu báo cáo; ghi bộ lọc, sắp xếp, phân trang, độ sâu quan hệ, kiểu tìm kiếm. Ước tính cardinality và tần suất.

**Bước 2 — Chọn đường truy cập cho từng truy vấn quan trọng.** Vẽ khóa/partition, chỉ mục hoặc pattern duyệt. Chỉ ra rõ “truy vấn này có cần full scan, fan-out qua nhiều partition, hay duyệt hàng triệu cạnh không?”.

**Bước 3 — Làm bản thử nhỏ bằng driver Java.** Dùng MongoDB Java Driver, Jedis/Lettuce, Cassandra Java Driver, hoặc Neo4j Java Driver theo công nghệ tương ứng. Dùng prepared/bound parameters; đặt timeout và pool theo khả năng phục vụ. Không nối chuỗi giá trị không tin cậy vào câu truy vấn.

**Bước 4 — Kiểm tra truy vấn và đo tải.** Dùng `explain` (MongoDB), `PROFILE` (Neo4j), metrics/query tracing phù hợp (Cassandra), và đo round-trip/các lệnh thực tế (Redis). Nạp dữ liệu có phân bố sát thực tế, gồm trường hợp tenant đông, partition nóng, node bậc cao, kết quả tìm kiếm ít/nhiều. Kiểm tra p95/p99 ở tải mục tiêu, không chỉ chạy một request trong máy phát triển.

**Bước 5 — Kiểm tra tính đúng khi có lỗi.** Thử cache miss, timeout, retry, replication lag, cập nhật đồng thời, mất kết nối, index chưa đồng bộ và phân trang khi dữ liệu thay đổi. Ghi nhận cách phục hồi và cơ chế quan sát bằng metrics/log/tracing.

### Ví dụ đánh giá một yêu cầu tổng hợp

Một hệ thống cần: đọc chi tiết sản phẩm theo ID, lọc theo danh mục/giá, tìm theo tiếng Việt và hiển thị gợi ý “thường mua cùng”.

| Truy vấn | Mẫu triển khai khả thi | Câu hỏi kiểm chứng |
|---|---|---|
| Chi tiết theo ID | MongoDB là nguồn chính, Redis cache dữ liệu nóng | Cache hit rate bao nhiêu? Khi cập nhật giá, cache cũ tồn tại tối đa bao lâu? |
| Danh sách lọc theo giá | MongoDB với index theo tenant/category/price | Có truy vấn nào không dùng chỉ mục? Trang sâu có chậm không? |
| Tìm kiếm tiếng Việt | Search index có analyzer phù hợp, kết hợp bộ lọc tenant/quyền | Kết quả có đúng dấu/không dấu? Độ trễ đồng bộ và ranking đạt yêu cầu? |
| Gợi ý quan hệ | Ban đầu có thể tính trước; cân nhắc Neo4j nếu cần duyệt quan hệ động | Quan hệ cập nhật thường xuyên không? Hai hoặc nhiều bước làm tăng số cạnh đến mức nào? |

Không cần triển khai cả bốn kho chỉ để chứng minh chúng tồn tại. Mỗi kho thêm vào làm tăng số dịch vụ phải vận hành, dữ liệu phải đồng bộ và trường hợp lỗi phải xử lý. Nếu tính năng gợi ý chỉ đọc bảng kết quả tính sẵn theo sản phẩm, tra cứu bằng khóa có thể hợp lý hơn một graph database.

## 10. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
|---|---|---|
| Chọn database theo nhãn “NoSQL nhanh” | Truy vấn chính vẫn quét dữ liệu | Viết hợp đồng truy vấn và kiểm tra execution plan |
| Dùng Redis rồi tìm kiếm bằng cách quét mọi khóa | Độ trễ tăng theo dữ liệu, ảnh hưởng lệnh khác | Thiết kế cấu trúc truy cập hoặc dùng chỉ mục/search riêng |
| Cassandra chỉ có một bảng “đa năng” | Truy vấn mới cần filtering/fan-out tốn kém | Tạo bảng phục vụ mẫu truy vấn, quản lý partition |
| Tạo chỉ mục MongoDB cho mọi tổ hợp | Chi phí ghi, bộ nhớ và lưu trữ tăng | Đo truy vấn thực, ưu tiên index phục vụ luồng quan trọng |
| Duyệt graph không giới hạn bước/cạnh | Bùng nổ số kết quả trung gian | Bắt đầu từ node có index, giới hạn pattern, dùng PROFILE |
| Dùng `regex` đơn giản thay cho search | Khó xếp hạng, tìm gần đúng và mở rộng | Dùng công cụ text search với analyzer phù hợp |
| Tin rằng cache/search luôn phản ánh ghi mới | Hiển thị giá/trạng thái lỗi thời | Xác định nguồn dữ liệu có thẩm quyền, giới hạn độ trễ, xử lý invalidation |
| Retry mọi lệnh ghi theo cùng một cách | Có thể tăng bộ đếm hoặc tạo nghiệp vụ trùng | Phân loại lệnh idempotent, bổ sung idempotency key |

## 11. Tự kiểm tra

1. Nếu API biết `sessionId` và chỉ trả một object với TTL, vì sao truy cập theo khóa phù hợp? Cần cơ chế gì nếu session phải tồn tại sau sự cố?
2. Vì sao truy vấn MongoDB lọc theo `tenantId`, `category` rồi sắp xếp theo `price` cần xem xét **thứ tự trường của chỉ mục ghép**?
3. Với bảng Cassandra phân vùng theo `(customer_id, month_bucket)`, yêu cầu “tất cả đơn trả lại trong mọi tháng của mọi khách” cần thay đổi mô hình như thế nào?
4. Một truy vấn Neo4j qua ba bước quan hệ trên các node có bậc rất lớn có rủi ro gì dù đã có index trên node bắt đầu?
5. Vì sao tìm `"tai nghe chong on"` theo độ liên quan khác với `WHERE name = ...`? Khi search index cập nhật trễ, luồng đặt hàng nên kiểm tra giá ở đâu?

### Ghi nhớ

Từ **khóa**, **điều kiện**, **quan hệ** và **tìm kiếm** là bốn cách mô tả yêu cầu truy xuất, không phải bốn nhãn loại trừ nhau của database. Hãy xác định đầu vào, đường truy cập, thứ tự kết quả, độ trễ, nhất quán và tình huống lỗi của mỗi truy vấn. Sau đó dùng driver Java và dữ liệu thử có quy mô để chứng minh lựa chọn phù hợp với nghiệp vụ.
