# Các họ kho dữ liệu: khóa–giá trị, tài liệu, cột rộng và đồ thị

## 1. Vì sao cần phân biệt các họ NoSQL?

**NoSQL** là tên gọi chung cho nhiều mô hình lưu trữ và truy vấn dữ liệu. Chúng không chia sẻ một cấu trúc dữ liệu, ngôn ngữ truy vấn hay mức bảo đảm nhất quán duy nhất. Điểm chung thường gặp là cho phép ứng dụng tổ chức dữ liệu theo nhu cầu truy cập, thay vì luôn biểu diễn mọi quan hệ bằng bảng và phép JOIN như trong cơ sở dữ liệu quan hệ.

Khi phát triển ứng dụng Java, câu hỏi nên đặt ra trước tiên là: **ứng dụng đọc, ghi và liên kết dữ liệu theo cách nào?** Bốn họ thường gặp là:

| Họ kho dữ liệu | Đơn vị tổ chức chính | Truy cập phù hợp | Ví dụ thường dùng |
| --- | --- | --- | --- |
| **Khóa–giá trị (key–value)** | Khóa ánh xạ đến một giá trị hoặc cấu trúc dữ liệu | Đọc/ghi nhanh khi đã biết khóa; TTL; bộ đếm; trạng thái ngắn hạn | Redis |
| **Tài liệu (document)** | Tài liệu JSON/BSON có các trường và cấu trúc lồng nhau | Tìm kiếm theo thuộc tính, lọc, cập nhật, tổng hợp dữ liệu trong một thực thể | MongoDB |
| **Cột rộng (wide-column)** | Bảng có phân vùng và các cột được sắp xếp theo khóa gom cụm | Truy vấn số lượng lớn bản ghi theo khóa phân vùng và thứ tự đã thiết kế | Apache Cassandra |
| **Đồ thị (graph)** | Nút, cạnh/quan hệ và thuộc tính | Đi theo liên kết nhiều bước, tìm đường, mối quan hệ và mẫu kết nối | Neo4j |

Đây là cách phân loại **mô hình dữ liệu chủ đạo**, không phải ranh giới tuyệt đối: Redis còn có hash, set, sorted set; MongoDB có truy vấn đồ thị ở mức nhất định; một sản phẩm có thể hỗ trợ nhiều kiểu truy cập. Ngược lại, hai hệ cùng thuộc một họ vẫn có thể khác xa về giao dịch, độ bền và khả năng phân tán.

Xuyên suốt bài, xét một nền tảng thương mại điện tử cần lưu phiên đăng nhập, danh mục sản phẩm, lịch sử sự kiện truy cập và quan hệ giữa người dùng với sản phẩm.

## 2. Khóa–giá trị: lấy dữ liệu qua một khóa đã biết

### 2.1. Mô hình và thao tác

Một bản ghi được nhìn như ánh xạ:

```text
"session:s_42"  ->  "{userId: 'u7', role: 'buyer'}"
"counter:sku:P9" ->  318
```

Ứng dụng thường gọi các thao tác như `GET`, `SET`, `DEL`, `INCR` hoặc gắn thời gian sống (**TTL**). Ưu điểm là đường truy cập rõ ràng: có khóa thì lấy được dữ liệu mà không phải diễn đạt truy vấn lọc phức tạp.

Với **Redis**, giá trị không chỉ là chuỗi: Redis hỗ trợ hash, list, set, sorted set và một số kiểu dữ liệu khác. Do đó, việc chọn kiểu dữ liệu Redis cũng ảnh hưởng đến tính nguyên tử của thao tác và chi phí truy cập.

**Tình huống phù hợp:** lưu session ngắn hạn có TTL, cache thông tin sản phẩm theo mã, giới hạn tốc độ yêu cầu theo khóa hoặc duy trì bộ đếm. **Tình huống không thuận lợi:** hỏi “tìm tất cả đơn hàng có tổng tiền trên 2 triệu và thuộc ba tỉnh” khi chỉ có các khóa rời rạc và không xây thêm chỉ mục/phương án truy vấn.

### 2.2. Ví dụ truy cập từ Java với Redis

Ví dụ dùng thư viện **Lettuce** (Redis client cho Java), với `sessionId` và `jsonSession` đã được tạo trước đó:

```java
RedisClient client = RedisClient.create("redis://localhost:6379");
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    RedisCommands<String, String> redis = connection.sync();

    String key = "session:" + sessionId;
    redis.setex(key, 1_800, jsonSession); // TTL: 30 phút

    String cached = redis.get(key);
    if (cached == null) {
        // Phiên đã hết hạn hoặc không tồn tại.
    }
} finally {
    client.shutdown();
}
```

Đây là ví dụ API, giả định đã import các lớp Lettuce và có Redis chạy cục bộ. Trong triển khai thực tế, cần cấu hình xác thực/TLS, timeout, kết nối dùng lại và định dạng dữ liệu rõ ràng.

**Điểm thiết kế quan trọng:**

- Đặt tên khóa theo namespace, ví dụ `session:{id}`, `product:{sku}`, để tránh va chạm và dễ quản trị.
- Chọn TTL dựa trên nghiệp vụ. Dữ liệu hết hạn không nên là nguồn sự thật duy nhất của giao dịch quan trọng.
- Dùng lệnh nguyên tử hoặc cơ chế phù hợp nếu nhiều luồng cập nhật cùng khóa; không tự triển khai `GET` rồi `SET` cho thao tác tăng đếm.
- Xác định chiến lược cache miss, xóa cache và dữ liệu cũ (*stale data*).
- Redis có các cơ chế lưu bền như RDB/AOF, nhưng khả năng khôi phục dữ liệu phụ thuộc vào cấu hình và tình huống lỗi; không mặc định rằng mọi lần ghi đều đã được lưu an toàn xuống đĩa.

## 3. Tài liệu: gom dữ liệu đi cùng nhau thành một thực thể

### 3.1. Mô hình tài liệu

Kho tài liệu lưu bản ghi dưới dạng đối tượng gồm các trường, mảng và đối tượng lồng nhau. Trong **MongoDB**, định dạng lưu trữ là BSON; Java có thể thao tác thông qua các lớp của MongoDB Java Driver.

Ví dụ sản phẩm có thuộc tính biến thiên theo loại:

```json
{
  "sku": "P-104",
  "name": "Tai nghe không dây",
  "category": "audio",
  "price": 890000,
  "attributes": {
    "color": "black",
    "batteryHours": 20
  },
  "tags": ["bluetooth", "portable"]
}
```

Tài liệu cho phép truy vấn theo `category`, `price`, `attributes.color` và kết hợp điều kiện. Các tài liệu trong cùng một collection có thể khác nhau về các trường, nhưng ứng dụng **vẫn phải có quy ước schema**, xác thực dữ liệu và chiến lược nâng phiên bản.

**Nhúng (*embed*) hay tham chiếu (*reference*)?**

- **Nhúng** các phần tử nhỏ thường được đọc/cập nhật cùng thực thể, ví dụ thông số sản phẩm hoặc một danh sách thuộc tính có kích thước giới hạn. Nhúng có thể giảm số lần truy vấn và giúp cập nhật nhiều trường trong cùng một tài liệu một cách nguyên tử.
- **Tham chiếu** những thực thể có vòng đời riêng, được dùng chung, hoặc tập con có thể tăng không giới hạn, ví dụ khách hàng và toàn bộ lịch sử đơn hàng của họ. Nhúng mảng tăng mãi có thể khiến tài liệu phình to và làm cập nhật tốn kém.

### 3.2. Ví dụ Java với MongoDB

Ví dụ dùng **MongoDB Java Sync Driver** và biến `mongoUri` được cấu hình bên ngoài ứng dụng:

```java
try (MongoClient client = MongoClients.create(mongoUri)) {
    MongoCollection<Document> products = client
            .getDatabase("shop")
            .getCollection("products");

    Document product = products.find(
            Filters.eq("sku", "P-104")
    ).first();

    if (product != null) {
        String name = product.getString("name");
        System.out.println(name);
    }
}
```

Vì truy vấn thường lọc theo `sku`, có thể tạo **unique index** cho trường này; nếu thường lọc theo `category` và sắp xếp theo `price`, hãy đánh giá chỉ mục ghép theo đúng hình dạng truy vấn. Chỉ mục giúp đọc nhanh hơn nhưng tăng chi phí ghi, dung lượng và công bảo trì. Nên kiểm tra kế hoạch truy vấn bằng `explain` trên dữ liệu đại diện.

**Ranh giới giao dịch:** MongoDB bảo đảm tính nguyên tử cho thay đổi **trong một tài liệu**. MongoDB cũng hỗ trợ giao dịch nhiều tài liệu khi môi trường triển khai đáp ứng điều kiện, nhưng giao dịch rộng làm tăng chi phí và cần xử lý lỗi/đọc lại hợp lý. Đây là lý do thiết kế tài liệu theo các thay đổi thường phải xảy ra cùng nhau.

**Phù hợp** khi dữ liệu có cấu trúc phân cấp, tương đối tự chứa, cần lọc theo nhiều thuộc tính. **Cần cân nhắc** khi quan hệ chéo giữa nhiều thực thể hoặc các phép JOIN phức tạp là trọng tâm của hệ thống.

## 4. Cột rộng: thiết kế bảng từ truy vấn và khóa phân vùng

### 4.1. Không nhầm với cơ sở dữ liệu phân tích dạng cột

Họ **wide-column** như **Apache Cassandra** thường được dùng cho dữ liệu ghi nhiều, có thể phân tán trên nhiều nút. Cassandra biểu diễn dữ liệu dưới dạng bảng với khóa chính gồm:

- **Partition key (khóa phân vùng):** quyết định các hàng thuộc cùng phân vùng và vị trí dữ liệu được phân phối.
- **Clustering columns (cột gom cụm):** xác định thứ tự các hàng **bên trong** một phân vùng.

Tên gọi “cột rộng” **không đồng nghĩa** với cơ sở dữ liệu phân tích lưu theo cột như ClickHouse hoặc định dạng Parquet. Cassandra chú trọng đường truy cập theo khóa phân vùng và các hàng có thứ tự trong phân vùng.

Giả sử cần hiển thị 100 sự kiện gần nhất của từng thiết bị theo từng ngày. Thiết kế một bảng theo chính câu hỏi đó:

```sql
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    event_day date,
    event_time timestamp,
    event_id timeuuid,
    event_type text,
    PRIMARY KEY (
        (tenant_id, device_id, event_day),
        event_time,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    event_time DESC,
    event_id DESC
);
```

Khi biết `tenant_id`, `device_id` và `event_day`, hệ thống đọc được một phân vùng và lấy các sự kiện mới nhất theo thứ tự đã thiết kế:

```sql
SELECT event_time, event_type
FROM events_by_device_day
WHERE tenant_id = 't1'
  AND device_id = 'd7'
  AND event_day = '2026-11-29'
LIMIT 100;
```

Không nên coi bảng này như bảng SQL tổng quát để tùy ý lọc theo `event_type` trên toàn cụm. Muốn phục vụ một mẫu truy vấn khác, có thể phải thêm bảng phục vụ truy vấn đó và chấp nhận dữ liệu được nhân bản có kiểm soát.

### 4.2. Ví dụ Java với Cassandra

Ví dụ dùng **DataStax/Apache Cassandra Java Driver 4.x**; phiên làm việc nhận cấu hình kết nối và keyspace từ môi trường:

```java
try (CqlSession session = CqlSession.builder().build()) {
    PreparedStatement statement = session.prepare(
        "SELECT event_time, event_type " +
        "FROM shop.events_by_device_day " +
        "WHERE tenant_id = ? AND device_id = ? " +
        "AND event_day = ? LIMIT ?"
    );

    BoundStatement query = statement.bind(
        "t1", "d7", LocalDate.parse("2026-11-29"), 100
    );

    for (Row row : session.execute(query)) {
        Instant when = row.getInstant("event_time");
        String type = row.getString("event_type");
        System.out.println(when + " " + type);
    }
}
```

**Các lưu ý kiến trúc:**

- Chọn partition key đủ phân tán để tránh **hot partition**, đồng thời giới hạn kích thước phân vùng (ví dụ chia theo ngày).
- Dữ liệu thường được **phi chuẩn hóa** thành các bảng phục vụ từng truy vấn. Ứng dụng phải chịu trách nhiệm về quy trình ghi và cập nhật nhiều bản sao logic.
- Cassandra có **tunable consistency**: mức đọc/ghi như `ONE` hoặc `QUORUM` là lựa chọn theo yêu cầu và cấu hình; không có một mức nhất quán mặc định đúng cho mọi tình huống.
- Ghi thông thường mang tính *upsert*; thao tác có điều kiện như `IF NOT EXISTS` dùng cơ chế riêng và có chi phí khác. TTL và xóa dữ liệu có thể tạo **tombstone**, ảnh hưởng đến truy vấn và nén dữ liệu.
- Thứ tự toàn cục giữa mọi phân vùng, giao dịch nhiều thực thể và lọc tự do là những yêu cầu cần đánh giá kỹ trước khi chọn Cassandra.

## 5. Đồ thị: biểu diễn quan hệ thành đối tượng truy vấn

### 5.1. Nút, quan hệ và hành trình truy vấn

Trong cơ sở dữ liệu **đồ thị thuộc tính** (*property graph*), dữ liệu gồm:

- **Node:** thực thể, ví dụ `User`, `Product`.
- **Relationship:** liên kết có hướng và loại, ví dụ `FOLLOWS`, `VIEWED`.
- **Property:** thuộc tính gắn với nút hoặc quan hệ, ví dụ `userId`, `viewedAt`.

Một đồ thị nhỏ có thể biểu diễn như sau:

```mermaid
graph LR
    A["User: u1"] -->|FOLLOWS| B["User: u2"]
    B -->|FOLLOWS| C["User: u3"]
    A -->|VIEWED| P["Product: P-104"]
    C -->|VIEWED| P
```

Bài toán “người dùng nào được bạn của tôi theo dõi nhưng tôi chưa theo dõi?” sẽ phù hợp với thao tác đi theo các cạnh. Ví dụ truy vấn **Cypher** trong Neo4j:

```cypher
MATCH (me:User {id: $userId})-[:FOLLOWS]->(friend:User)
      -[:FOLLOWS]->(candidate:User)
WHERE candidate <> me
  AND NOT (me)-[:FOLLOWS]->(candidate)
RETURN candidate.id AS candidateId,
       count(DISTINCT friend) AS mutualFriends
ORDER BY mutualFriends DESC
LIMIT 10;
```

Truy vấn này thể hiện đường đi hai bước và tính số bạn chung. Để truy vấn xuất phát hiệu quả, nên có ràng buộc duy nhất hoặc chỉ mục phù hợp trên `User.id`, chẳng hạn:

```cypher
CREATE CONSTRAINT user_id_unique IF NOT EXISTS
FOR (u:User) REQUIRE u.id IS UNIQUE;
```

### 5.2. Ví dụ Java với Neo4j

Ví dụ dùng **Neo4j Java Driver**, truyền tham số vào truy vấn để tránh nối chuỗi trực tiếp:

```java
try (Driver driver = GraphDatabase.driver(
        neo4jUri, AuthTokens.basic(username, password))) {
    try (Session session = driver.session()) {
        List<String> followedIds = session.executeRead(tx ->
            tx.run(
                "MATCH (u:User {id: $id})-[:FOLLOWS]->(f:User) " +
                "RETURN f.id AS friendId LIMIT 20",
                Map.of("id", userId)
            ).list(record -> record.get("friendId").asString())
        );

        followedIds.forEach(System.out::println);
    }
}
```

Neo4j hỗ trợ giao dịch ACID trong phạm vi hệ thống của nó. Tuy vậy, nhiều quan hệ trên một nút có thể làm truy vấn trở nên đắt, và việc mở rộng đồ thị phân tán phức tạp hơn nhiều loại truy cập theo khóa. Cần đo số cạnh phải duyệt, độ sâu và độ chọn lọc của các nút bắt đầu.

**Phù hợp** cho mạng xã hội, phát hiện gian lận theo mạng liên kết, phân quyền theo quan hệ, tri thức liên kết, đường đi và đề xuất dựa trên kết nối. **Không nhất thiết phù hợp** nếu toàn bộ nghiệp vụ chỉ là đọc một bản ghi độc lập theo mã.

## 6. So sánh theo yêu cầu thật của ứng dụng

| Câu hỏi của ứng dụng | Họ nên xem xét đầu tiên | Lý do | Điều cần thử nghiệm |
| --- | --- | --- | --- |
| “Lấy session theo token; tự hết hạn sau 30 phút?” | Khóa–giá trị | Biết khóa, cần TTL và truy cập nhanh | Mất cache, chính sách hết hạn, dung lượng |
| “Tìm sản phẩm theo danh mục, giá, thuộc tính tùy biến?” | Tài liệu | Lọc theo trường, dữ liệu phân cấp | Chỉ mục, kích thước tài liệu, cập nhật |
| “Lấy 100 sự kiện gần nhất của thiết bị trong ngày?” | Cột rộng | Phân vùng theo thiết bị/ngày, thứ tự theo thời gian | Hot partition, phân bố ghi, mức nhất quán |
| “Tìm gợi ý bạn bè qua hai hoặc ba bước quan hệ?” | Đồ thị | Duyệt liên kết là trọng tâm | Độ sâu duyệt, nút có bậc lớn, chỉ mục điểm bắt đầu |

Bảng trên là **gợi ý theo mẫu truy cập**, không phải quy tắc bắt buộc. Một RDBMS có thể đáp ứng tốt một số tình huống; một hệ NoSQL cũng có thể đảm nhiệm nhiều mẫu truy vấn. Quyết định cuối cùng cần dựa trên truy vấn thực tế, tải, yêu cầu độ trễ, tính nhất quán, chi phí và năng lực vận hành.

### Đặt câu hỏi đúng khi lựa chọn

1. **Đọc/ghi theo gì?** Khóa đơn, thuộc tính, phân vùng theo thời gian hay nhiều bước quan hệ?
2. **Đơn vị cập nhật nhất quán là gì?** Một khóa, một tài liệu, một phân vùng hay nhiều thực thể liên quan?
3. **Quy mô tăng ở chiều nào?** Số khóa, kích thước tài liệu, số hàng trong phân vùng hay số cạnh trên một nút?
4. **Mất dữ liệu hoặc đọc dữ liệu cũ gây hậu quả gì?** Từ đó chọn cơ chế ghi bền, sao chép, mức nhất quán và phương án khôi phục.
5. **Ứng dụng Java và đội vận hành có đáp ứng được không?** Đánh giá driver, mô hình kết nối, quan sát hiệu năng, backup, migration và chi phí.

Không suy ra bảo đảm giao dịch chỉ từ nhãn “NoSQL”. Redis có thao tác lệnh nguyên tử nhưng độ bền và giao dịch không giống MongoDB; MongoDB có tính nguyên tử theo tài liệu và có giao dịch nhiều tài liệu; Cassandra cho phép chọn mức nhất quán theo thao tác với giới hạn riêng; Neo4j hỗ trợ giao dịch ACID. **Cần đọc cam kết cụ thể của sản phẩm, phiên bản, topology và cấu hình đang sử dụng.**

## 7. Ghép các họ trong một hệ thống Java

Một ứng dụng không nhất thiết phải chọn duy nhất một kiểu lưu trữ. Ví dụ:

```mermaid
flowchart LR
    App["Java application"] --> Redis["Redis\nsession, cache"]
    App --> Mongo["MongoDB\nproduct catalog"]
    App --> Cassandra["Cassandra\nactivity by device/day"]
    App --> Neo4j["Neo4j\nuser-product graph"]
```

Cách này chỉ có lợi khi mỗi kho giải quyết được một mẫu truy cập rõ ràng. Đổi lại, ứng dụng phải quản lý nhiều driver, vận hành nhiều cụm và giải quyết dữ liệu trùng lặp.

**Các nguyên tắc triển khai từ Java:**

- **Đặt ranh giới repository/service theo nghiệp vụ.** Ví dụ `SessionStore`, `ProductCatalogRepository`, `ActivityEventRepository` và `RecommendationGraphRepository`; tránh cho controller phụ thuộc trực tiếp vào API riêng của từng driver.
- **Dùng kết nối có vòng đời hợp lý.** Tái sử dụng client, driver hoặc session theo khuyến nghị của thư viện; đặt timeout, giới hạn số yêu cầu đang chờ và đóng tài nguyên khi ứng dụng dừng.
- **Đảm bảo ghi có thể thử lại an toàn.** Mất kết nối sau khi gửi lệnh không có nghĩa là lệnh chưa được thực hiện. Dùng ID nghiệp vụ, điều kiện ghi hoặc thao tác idempotent; chỉ retry khi biết thao tác và loại lỗi cho phép.
- **Truy vấn có tham số và có giới hạn.** Tránh dựng truy vấn từ chuỗi đầu vào; giới hạn trang kết quả, độ sâu đồ thị và số bản ghi trả về.
- **Xử lý dữ liệu qua nhiều kho theo cơ chế rõ ràng.** Nếu sản phẩm được lưu trong MongoDB còn quan hệ gợi ý được cập nhật ở Neo4j, hai lần ghi không tự động tạo thành một giao dịch chung. Có thể dùng sự kiện, outbox, consumer idempotent và đối soát để chấp nhận nhất quán cuối cùng khi nghiệp vụ cho phép.
- **Đo hiệu năng theo mẫu truy cập.** Theo dõi p95/p99 latency, số timeout, retry, hit rate của cache, kích thước partition, mức sử dụng chỉ mục và số cạnh duyệt. Kiểm thử bằng phân bố dữ liệu gần với thực tế, không chỉ vài bản ghi mẫu.
- **Quản lý schema và migration.** Kể cả kho tài liệu “schema linh hoạt”, Java vẫn cần validate dữ liệu, phiên bản payload và xử lý bản ghi cũ.

Ví dụ quy trình khi khách mở trang sản phẩm: API đọc cache trong Redis; nếu trượt cache, đọc MongoDB rồi cập nhật Redis với TTL; ghi sự kiện xem sản phẩm sang luồng sự kiện cho Cassandra và Neo4j. Việc hiển thị thông tin sản phẩm không nên phụ thuộc vào việc mọi hệ thống phân tích/gợi ý đã nhận sự kiện tức thì.

## 8. Bài tập vận dụng

Một dịch vụ giao hàng có ba API:

1. `GET /devices/{id}/events?day=...`: trả tối đa 50 sự kiện mới nhất.
2. `GET /packages/{id}`: trả trạng thái kiện hàng, người nhận và danh sách mốc vận chuyển có giới hạn.
3. `GET /users/{id}/network`: trả các đầu mối liên hệ nằm trong hai bước kết nối.

Hãy phác thảo cách tổ chức dữ liệu trước khi chọn sản phẩm:

- **API 1:** bảng wide-column phân vùng theo thiết bị/ngày và sắp xếp theo thời gian; cân nhắc nếu một thiết bị tạo quá nhiều sự kiện trong một ngày thì chia phân vùng nhỏ hơn.
- **API 2:** tài liệu chứa trạng thái và thông tin cơ bản của kiện hàng; nhúng các mốc có giới hạn hoặc tham chiếu sang dữ liệu sự kiện nếu lịch sử phát triển không giới hạn.
- **API 3:** đồ thị `User -[:KNOWS]-> User`, truy vấn theo đường đi hai bước và chỉ mục trên mã người dùng.

Nếu thêm yêu cầu “tra trạng thái đăng nhập theo session token với TTL”, kho khóa–giá trị trở thành ứng viên tự nhiên. Với mỗi lựa chọn, hãy ghi rõ **truy vấn chính, khóa/chỉ mục, đơn vị cập nhật, yêu cầu nhất quán và tình huống lỗi**. Chính năm yếu tố đó quyết định mô hình có phục vụ được ứng dụng hay không.

## 9. Ghi nhớ

- **Key–value:** nghĩ theo “đã biết khóa thì đọc/ghi gì”, đặc biệt hữu ích cho cache, session, TTL và bộ đếm.
- **Document:** nghĩ theo “những trường nào thuộc cùng một thực thể, được đọc và cập nhật cùng nhau”.
- **Wide-column:** nghĩ theo “truy vấn bắt đầu từ partition key nào và cần sắp xếp các hàng ra sao”.
- **Graph:** nghĩ theo “cần đi qua những quan hệ nào và bao nhiêu bước”.
- **Trong Java:** driver chỉ là công cụ; thiết kế khóa, truy vấn, chỉ mục, nhất quán, giới hạn tải và xử lý lỗi mới quyết định giải pháp hoạt động bền vững.
