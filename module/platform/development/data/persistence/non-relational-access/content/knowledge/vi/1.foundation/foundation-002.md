# Phân biệt mô hình lưu trữ, bộ máy cơ sở dữ liệu, driver và thư viện truy cập

Khi lập trình Java với NoSQL, các câu như “dùng MongoDB”, “dùng MongoDB Java Driver” và “dùng Spring Data MongoDB” nói về **những quyết định khác nhau**. MongoDB là một hệ quản trị cơ sở dữ liệu; MongoDB Java Driver là thành phần giúp Java giao tiếp với hệ quản trị đó; Spring Data MongoDB cung cấp API và cơ chế ánh xạ ở mức cao hơn. Còn **document** là mô hình dữ liệu mà MongoDB triển khai.

Phân biệt bốn khái niệm này giúp chọn công nghệ theo yêu cầu truy vấn, hiểu thư viện thực sự làm gì, dự đoán chi phí vận hành và xác định đúng nguyên nhân khi chương trình gặp lỗi.

Sau bài này, người học có thể:

- Nhận diện **mô hình dữ liệu**, **bộ máy cơ sở dữ liệu**, **driver** và **thư viện truy cập** trong một ứng dụng Java.
- Giải thích mối quan hệ giữa document/MongoDB, key-value/Redis, wide-column/Cassandra và graph/Neo4j.
- Phân biệt việc thay thư viện Java với việc thay hệ quản trị hoặc thay mô hình dữ liệu.
- Xác định tầng nào quyết định chỉ mục, tính nhất quán, giao dịch, mở rộng và xử lý lỗi.
- Chọn điểm khởi đầu hợp lý giữa driver trực tiếp và thư viện truy cập ở mức cao.

## 1. Bốn khái niệm trả lời bốn câu hỏi khác nhau

| Khái niệm | Câu hỏi chính | Bản chất | Ví dụ trong Java/NoSQL |
| --- | --- | --- | --- |
| **Mô hình lưu trữ / mô hình dữ liệu** | Dữ liệu được tổ chức và truy vấn theo cấu trúc logic nào? | Quy ước biểu diễn dữ liệu và những thao tác truy vấn phù hợp | Document, key-value, wide-column, property graph |
| **Bộ máy cơ sở dữ liệu (database engine/server)** | Phần mềm nào thực sự nhận truy vấn, quản lý dữ liệu và thực thi thao tác? | Hệ thống chạy dưới dạng tiến trình hoặc cụm máy, có cơ chế lưu trữ, chỉ mục, đồng thời, nhân bản và phục hồi | MongoDB, Redis, Apache Cassandra, Neo4j |
| **Driver / client gốc** | Chương trình Java kết nối và trao đổi yêu cầu với bộ máy bằng cách nào? | Thư viện phía Java hiểu giao thức, gửi lệnh, nhận kết quả, quản lý kết nối và chuyển đổi kiểu dữ liệu | MongoDB Java Driver, Lettuce, Apache Cassandra Java Driver, Neo4j Java Driver |
| **Thư viện truy cập mức cao** | Lập trình viên muốn thao tác với dữ liệu qua API, ánh xạ đối tượng hoặc repository như thế nào? | Lớp trừu tượng hóa giúp tích hợp ứng dụng, xây truy vấn, ánh xạ dữ liệu và quản lý vòng đời | Spring Data MongoDB, Spring Data Redis, Spring Data Cassandra, Spring Data Neo4j |

**Lưu ý về tên gọi:** Ở đây “mô hình lưu trữ” chỉ cách tổ chức dữ liệu *ở mức logic*. Nó không đồng nghĩa với **storage engine nội bộ** hay cấu trúc ghi trên đĩa như B-tree, LSM-tree, SSTable. Chẳng hạn, MongoDB là hệ quản trị cơ sở dữ liệu theo mô hình document; WiredTiger là một bộ máy lưu trữ nội bộ mà MongoDB có thể sử dụng. Chúng nằm ở những mức khái niệm khác nhau.

Một ứng dụng có thể dùng trực tiếp driver hoặc dùng thư viện mức cao vốn dựa trên driver:

~~~mermaid
flowchart LR
    A["Ứng dụng Java"] -->|"API trực tiếp"| D["Driver / client"]
    A -->|"API mức cao"| L["Thư viện truy cập"]
    L -->|"sử dụng driver hoặc client"| D
    D <-->|"giao thức và dữ liệu"| E["MongoDB / Redis / Cassandra / Neo4j"]
    E -.->|"triển khai mô hình logic"| M["Document / key-value / wide-column / graph"]
~~~

Trong sơ đồ, **mô hình logic là một khái niệm**, không phải một dịch vụ mạng mà ứng dụng gọi. Driver và thư viện đều là mã chạy trong hoặc cùng ứng dụng Java; hệ quản trị cơ sở dữ liệu thường chạy ở tiến trình hay cụm dịch vụ riêng.

## 2. Mô hình lưu trữ: chọn cách biểu diễn theo kiểu truy vấn

Một mô hình dữ liệu gợi ý cách nhóm thông tin, xác định định danh, diễn đạt quan hệ và đáp ứng truy vấn. Nó không phải tên của một sản phẩm.

| Mô hình | Đơn vị dữ liệu và truy cập điển hình | Ví dụ nhu cầu | Điểm cần thiết kế sớm |
| --- | --- | --- | --- |
| **Document** | Document chứa trường, object lồng nhau và mảng; đọc/ghi theo document, lọc và tổng hợp theo trường | Hồ sơ khách hàng, đơn hàng có nhiều dòng sản phẩm | Nhúng hay tham chiếu, kích thước document, chỉ mục trên trường được truy vấn |
| **Key-value** | Tra giá trị hoặc cấu trúc dữ liệu dựa trên key; thao tác thường bắt đầu từ key đã biết | Session, cache, bộ đếm, giới hạn tần suất | Đặt tên key, TTL, độ lớn giá trị, tính duy nhất và cơ chế hết hạn |
| **Wide-column** | Hàng được tổ chức theo partition key và clustering columns; tối ưu đọc theo partition đã thiết kế | Sự kiện theo thiết bị và thời gian, lịch sử hoạt động theo tài khoản | Truy vấn xuất phát từ partition nào, thứ tự trong partition, phân bố tải |
| **Graph** | Node, relationship và property; truy vấn quan hệ và đường đi trong đồ thị | Gợi ý kết nối, phụ thuộc dịch vụ, phát hiện các chuỗi giao dịch liên quan | Kiểu quan hệ, hướng cạnh, điểm bắt đầu duyệt và độ sâu traversal |

Ví dụ, cùng nghiệp vụ “khách hàng mua sản phẩm” có thể biểu diễn bằng nhiều cách:

- Document: một đơn hàng chứa danh sách sản phẩm đã mua.
- Key-value: key **cart:customer-42** giữ giỏ hàng tạm và thời gian hết hạn.
- Wide-column: partition theo **customer_id**, các hàng đơn hàng sắp xếp theo thời điểm.
- Graph: các node **Customer**, **Product** được nối bằng relationship **PURCHASED** để truy vấn kết nối.

Bốn phương án phục vụ **kiểu truy vấn và vòng đời dữ liệu khác nhau**. Không có quy tắc rằng mọi dữ liệu của một doanh nghiệp phải nằm trong cùng một mô hình hoặc một hệ quản trị.

**NoSQL không có nghĩa là không cần schema.** Document có thể linh hoạt về trường, nhưng ứng dụng vẫn cần quy ước cấu trúc và kiểm tra dữ liệu. Cassandra cần thiết kế bảng, primary key và kiểu cột rõ ràng. Graph cũng cần thống nhất nhãn node, loại quan hệ và thuộc tính.

## 3. Bộ máy cơ sở dữ liệu: nơi thao tác thực sự diễn ra

Hệ quản trị nhận lệnh từ client, thực hiện việc lưu trữ, quản lý chỉ mục, kiểm soát truy cập, xử lý đồng thời và điều phối giữa các node (nếu được cấu hình phân tán).

| Hệ quản trị | Mô hình nổi bật | Ngôn ngữ/giao thức truy cập phổ biến | Khả năng đáng chú ý |
| --- | --- | --- | --- |
| **MongoDB** | Document lưu dưới dạng BSON | MongoDB wire protocol; lệnh truy vấn/aggregation | Chỉ mục trường, aggregation, replica set/sharding, giao dịch theo các điều kiện triển khai hỗ trợ |
| **Redis** | Key-value và các cấu trúc dữ liệu (string, hash, list, set, sorted set, v.v.) | RESP; các lệnh như GET, SET, INCR, EXPIRE | TTL, thao tác nhanh theo key, các lựa chọn persistence/replication phụ thuộc cấu hình |
| **Apache Cassandra** | Wide-column theo partition và clustering | Native protocol; CQL | Phân mảnh theo partition, nhân bản nhiều node, chọn mức nhất quán cho thao tác |
| **Neo4j** | Property graph | Bolt; Cypher | Truy vấn quan hệ, traversal, chỉ mục và ràng buộc, giao dịch ACID trong phạm vi hỗ trợ |

Một engine thường có các thành phần nội bộ cho lưu trữ trên đĩa/bộ nhớ, bộ tối ưu truy vấn, quản lý kết nối và đồng bộ bản sao. Driver **không thay thế** các thành phần này.

Ví dụ: khi gửi một câu Cypher tìm bạn của một người, Neo4j quyết định cách tìm node và duyệt relationship; Neo4j Java Driver chỉ gửi truy vấn, truyền tham số và nhận kết quả. Khi dùng Cassandra, cách phân bố partition dựa trên khóa là đặc tính của thiết kế dữ liệu và cụm Cassandra; Java Driver chỉ giúp ứng dụng truy cập cụm theo đúng giao thức và cấu hình.

## 4. Driver: cầu nối giữa mã Java và hệ quản trị

Driver là một thư viện Java, nhưng được gọi là **driver** vì vai trò trọng tâm của nó là giao tiếp gốc với hệ quản trị. Tùy sản phẩm, driver thường đảm nhiệm:

1. Mở và tái sử dụng kết nối, xác thực, tìm node thích hợp và giao tiếp qua giao thức của hệ quản trị.
2. Mã hóa yêu cầu và giải mã phản hồi; ánh xạ dữ liệu thô thành kiểu Java như BSON Document, Row hoặc Value.
3. Cung cấp API gửi lệnh, tham số hóa truy vấn, quản lý session/transaction và cấu hình timeout.
4. Báo lỗi kết nối, lỗi truy vấn và lỗi máy chủ; có thể hỗ trợ retry với **điều kiện cụ thể**, không mặc định bảo đảm mọi lần ghi sẽ an toàn khi thử lại.

Các ví dụ thường gặp:

| Hệ quản trị | Driver/client Java thông dụng | Dấu hiệu nhận biết trong mã |
| --- | --- | --- |
| MongoDB | MongoDB Java Driver (sync/async/reactive tùy biến thể) | **MongoClient**, **MongoCollection**, **find**, **insertOne** |
| Redis | Lettuce hoặc Jedis | **RedisClient**, **StatefulRedisConnection** (Lettuce), **Jedis** (Jedis) |
| Cassandra | Apache Cassandra Java Driver | **CqlSession**, **PreparedStatement**, **ResultSet** |
| Neo4j | Neo4j Java Driver | **Driver**, **Session**, **executeRead**, **executeWrite** |

**Driver không quyết định mô hình dữ liệu.** Thay Lettuce bằng Jedis vẫn là truy cập Redis; thay MongoDB Java Driver từ sync sang reactive vẫn là làm việc với document trong MongoDB. Thay đổi này có thể ảnh hưởng cách lập trình đồng bộ/bất đồng bộ, quản lý tài nguyên và lỗi, nhưng không tự động làm dữ liệu chuyển sang một mô hình khác.

## 5. Thư viện truy cập mức cao: thuận tiện khi phát triển ứng dụng

Thư viện mức cao thường bổ sung một hoặc nhiều chức năng:

- **Ánh xạ đối tượng:** chuyển object Java sang document, hash, row hoặc node và ngược lại.
- **Template/client API:** thao tác qua API nhất quán với framework thay vì tự gọi mọi lệnh driver.
- **Repository:** biểu diễn thao tác đọc/ghi bằng interface và phương thức truy vấn.
- **Tích hợp ứng dụng:** cấu hình, dependency injection, transaction integration, chuyển đổi exception và hỗ trợ kiểm thử.

Trong hệ sinh thái Spring, các cặp phổ biến là:

| Engine | Lớp driver | Thư viện mức cao | API mức cao minh họa |
| --- | --- | --- | --- |
| MongoDB | MongoDB Java Driver | Spring Data MongoDB | **MongoTemplate**, **MongoRepository** |
| Redis | Lettuce/Jedis | Spring Data Redis | **RedisTemplate**, **StringRedisTemplate** |
| Cassandra | Apache Cassandra Java Driver | Spring Data Cassandra | **CassandraTemplate**, **CassandraRepository** |
| Neo4j | Neo4j Java Driver | Spring Data Neo4j | **Neo4jClient**, **Neo4jRepository** |

Một thư viện mức cao thông thường **dựa trên driver** để liên lạc với engine. Hai thứ đều có thể là dependency trong Maven/Gradle, nên không nên phân biệt chỉ bằng việc chúng có cùng đuôi **.jar**.

**Spring Data không biến các engine NoSQL thành một cơ sở dữ liệu quan hệ chung.** Cú pháp repository có thể tương tự nhau, nhưng khả năng lọc, phân trang, join, transaction, consistency và hiệu năng phụ thuộc sản phẩm và thiết kế dữ liệu. Java Persistence API (JPA) là một API khác, chủ yếu cho ánh xạ đối tượng với cơ sở dữ liệu quan hệ; không thể mặc nhiên áp dụng mọi hành vi JPA lên bốn hệ NoSQL kể trên.

## 6. Ví dụ hoàn chỉnh: cùng MongoDB, hai cách truy cập

Giả sử ứng dụng cần lưu khách hàng có id **cus-42** và email **an@example.com** trong collection **customers** của database **shop**. Mô hình dữ liệu và MongoDB engine **giữ nguyên**; phần khác là API Java.

### Cách A: dùng MongoDB Java Driver trực tiếp

Ví dụ sử dụng MongoDB Java Driver đồng bộ, với server MongoDB đã chạy tại địa chỉ minh họa:

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.ReplaceOptions;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

try (MongoClient client =
         MongoClients.create("mongodb://localhost:27017")) {
    MongoCollection<Document> customers = client
        .getDatabase("shop")
        .getCollection("customers");

    Document customer = new Document("_id", "cus-42")
        .append("email", "an@example.com");

    customers.replaceOne(
        eq("_id", "cus-42"),
        customer,
        new ReplaceOptions().upsert(true)
    );

    Document found = customers.find(eq("_id", "cus-42")).first();
    System.out.println(
        found == null ? "Không tìm thấy" : found.getString("email")
    );
}
~~~

Ở đây:

- **Document** thuộc API biểu diễn BSON của driver; **customers** là collection ở MongoDB.
- **replaceOne** và **find** là các thao tác gửi đến MongoDB; lệnh upsert làm ví dụ có thể chạy lại mà không thêm document mới cùng id.
- **MongoClient** là client cần được đóng khi kết thúc ứng dụng; trong dịch vụ chạy lâu thường tạo một client dùng chung, thay vì mở một client cho mỗi request.
- Không có **MongoTemplate** hay repository; mã tự xây lệnh qua API driver.

### Cách B: dùng Spring Data MongoDB

Trong ứng dụng Spring đã cấu hình kết nối MongoDB và inject **MongoTemplate**, có thể ánh xạ một kiểu Java sang collection:

~~~java
import org.springframework.data.annotation.Id;
import org.springframework.data.mongodb.core.mapping.Document;

@Document(collection = "customers")
public record Customer(@Id String id, String email) {}
~~~

Trong service có biến **mongoTemplate** được Spring inject:

~~~java
Customer saved =
    mongoTemplate.save(new Customer("cus-42", "an@example.com"));

Customer found =
    mongoTemplate.findById("cus-42", Customer.class);
~~~

Spring Data đảm nhiệm ánh xạ trường **id** vào **_id**, chuyển object sang dữ liệu MongoDB và gọi driver phía dưới. Cách này thuận tiện hơn khi ứng dụng cần nhiều entity, service và repository. Đổi sang **MongoTemplate** không có nghĩa là MongoDB bắt đầu hỗ trợ một truy vấn mà engine vốn không hỗ trợ.

Hai đoạn mã mô tả cùng mục tiêu ghi/đọc theo id. Chúng không nhất thiết phát sinh **cùng một lệnh wire protocol** hoặc cùng metadata ánh xạ; điều giống nhau là mô hình document và hệ MongoDB đích.

## 7. Đối chiếu nhanh ở Redis, Cassandra và Neo4j

### Redis: key và thời gian hết hạn

Ví dụ dùng Lettuce trực tiếp để ghi key session với TTL 30 phút:

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

RedisClient client = RedisClient.create("redis://localhost:6379");
try (StatefulRedisConnection<String, String> connection = client.connect()) {
    connection.sync().setex("session:42", 1800, "active");
} finally {
    client.shutdown();
}
~~~

Với **StringRedisTemplate** của Spring Data Redis được inject, thao tác tương ứng có thể là:

~~~java
stringRedisTemplate.opsForValue().set(
    "session:42",
    "active",
    java.time.Duration.ofMinutes(30)
);
~~~

Cả hai đều nhờ **Redis engine** lưu key và thực thi TTL. Lệnh **setex** hoặc thao tác **set** của template chỉ là cách Java yêu cầu việc đó. TTL phải được thiết kế theo vòng đời session; việc dùng template tự nó không làm mọi key có TTL.

### Cassandra: truy vấn theo partition

Giả sử bảng **orders_by_customer** được thiết kế với **customer_id** là partition key. Khi đã có **CqlSession** dùng chung cho ứng dụng, mã driver có thể chuẩn bị truy vấn CQL:

~~~java
PreparedStatement statement = cassandraSession.prepare(
    "SELECT order_id, total FROM orders_by_customer "
        + "WHERE customer_id = ?"
);

ResultSet result = cassandraSession.execute(
    statement.bind(customerId)
);
~~~

**PreparedStatement** và **ResultSet** trong ví dụ thuộc Apache Cassandra Java Driver (giả sử đã import các kiểu tương ứng). **CassandraTemplate** hay repository của Spring Data Cassandra có thể giảm mã ánh xạ, nhưng không loại bỏ ràng buộc cần thiết kế partition key theo truy vấn. Trong ứng dụng thực tế nên chuẩn bị và tái sử dụng statement thường dùng thay vì prepare trên từng request.

### Neo4j: truy vấn theo quan hệ

Giả sử đồ thị có node **Person**, thuộc tính **id**, và relationship **KNOWS**. Với **Driver neo4jDriver** đã tạo dùng chung cho ứng dụng:

~~~java
try (Session session = neo4jDriver.session()) {
    List<String> friendNames = session.executeRead(tx ->
        tx.run(
            "MATCH (p:Person)-[:KNOWS]->(f:Person) "
                + "WHERE p.id = $id RETURN f.name AS name",
            Values.parameters("id", personId)
        ).list(row -> row.get("name").asString())
    );
}
~~~

Các kiểu **Session**, **Values** thuộc Neo4j Java Driver (giả sử đã import **java.util.List** và các kiểu driver). Câu Cypher diễn đạt traversal trong **mô hình graph**; Spring Data Neo4j có thể hỗ trợ entity/repository hay **Neo4jClient**, nhưng không làm thay đổi ý nghĩa của relationship.

## 8. Phân định trách nhiệm đối với hiệu năng và độ tin cậy

Nhiều quyết định trải qua **hơn một tầng**. Cần tách rõ “tầng cung cấp năng lực” với “tầng cấu hình hoặc gọi năng lực”.

| Vấn đề | Ai quyết định năng lực cốt lõi? | Java có thể điều khiển gì? |
| --- | --- | --- |
| **Chỉ mục** | Engine hỗ trợ loại chỉ mục, cách duy trì và kế hoạch truy vấn; thiết kế dữ liệu quyết định trường/đường truy cập cần lập chỉ mục | Gọi API tạo chỉ mục, gửi điều kiện lọc, đọc query plan, tránh truy vấn không phù hợp |
| **Tính nhất quán** | Engine và cách triển khai bản sao/quorum cung cấp mức bảo đảm; mức bảo đảm khác nhau theo hệ | Chọn các tùy chọn được hỗ trợ như MongoDB read/write concern hoặc Cassandra consistency level |
| **Giao dịch** | Engine quyết định phạm vi, tính nguyên tử và cách thực thi | Driver/thư viện mở transaction, gửi thao tác và commit/rollback theo API hỗ trợ |
| **Mở rộng** | Mô hình phân vùng và khả năng cluster của engine; thiết kế key/partition ảnh hưởng phân phối tải | Cấu hình client biết cluster, pool, routing; không tự động sửa hot partition |
| **Độ trễ** | Query plan, dữ liệu, mạng, tải và kiến trúc hệ thống | Cấu hình pool/timeout, giảm round-trip, batch/pipeline phù hợp, chọn đồng bộ hay reactive |
| **Lỗi** | Engine phát sinh lỗi như vi phạm ràng buộc hoặc không đủ bản sao; mạng cũng có thể lỗi độc lập | Driver chuyển lỗi thành exception, hỗ trợ chính sách retry; thư viện mức cao có thể dịch sang exception của framework |

Không nên suy từ chữ “NoSQL” rằng tất cả sản phẩm có cùng tính nhất quán hoặc **không có transaction**. Chẳng hạn:

- MongoDB hỗ trợ nhiều loại transaction, trong đó có giao dịch nhiều document trong những điều kiện triển khai phù hợp.
- Redis có các thao tác đơn lẻ mang tính nguyên tử và cơ chế **MULTI/EXEC**, nhưng không thể suy ra semantics rollback giống một hệ SQL cho mọi tình huống.
- Cassandra có mức nhất quán tùy chọn và các thao tác có điều kiện kiểu lightweight transaction, không tương đương giao dịch SQL tổng quát trên mọi partition.
- Neo4j hỗ trợ transaction cho thao tác graph; mô hình truy vấn và chi phí traversal vẫn cần được xem xét riêng.

Những khả năng trên cần đối chiếu với **phiên bản, cấu hình cụm và loại thao tác cụ thể** khi triển khai. Một thư viện truy cập không thể tự tạo thêm đặc tính ACID hoặc consistency mà engine không cung cấp.

## 9. Chọn driver trực tiếp hay thư viện mức cao?

| Hoàn cảnh | Điểm khởi đầu thường hợp lý | Lý do |
| --- | --- | --- |
| Ứng dụng Java thuần, công cụ nhỏ, cần lệnh đặc thù của engine | **Driver trực tiếp** | Dễ thấy chính xác lệnh được gửi, ít lớp trừu tượng hơn |
| Ứng dụng Spring có nhiều entity, service, repository | **Spring Data** nếu hỗ trợ tốt nhu cầu | Giảm mã ánh xạ, quản lý cấu hình và tích hợp hệ sinh thái |
| Cần truy vấn/phương thức tối ưu riêng mà repository chưa diễn đạt tốt | **Template hoặc driver**, có thể kết hợp | Kiểm soát truy vấn và tham số ở mức cần thiết |
| Pipeline cần kiểm soát rõ backpressure và lập trình bất đồng bộ | **Driver reactive/async hoặc thư viện reactive phù hợp** | Mô hình xử lý Java cần khớp với cách quản lý tải; phải kiểm tra khả năng của từng stack |
| Mục tiêu là chuyển MongoDB sang Cassandra hoặc Redis | **Thiết kế lại mô hình và truy vấn trước** | Đây là thay engine và đặc điểm truy cập dữ liệu, không chỉ thay dependency |

Có thể sử dụng **kết hợp** repository cho CRUD thông thường và API mức thấp cho các truy vấn chuyên biệt, miễn là quản lý transaction, context và mapping nhất quán. Chọn thư viện theo nhu cầu ứng dụng; trước đó cần chọn mô hình và hệ quản trị theo access pattern, tải, độ tin cậy và vận hành.

### Một quy trình quyết định ngắn

1. Liệt kê thao tác thực tế: đọc theo key, lọc thuộc tính, lấy sự kiện theo thời gian, duyệt quan hệ, cập nhật đồng thời.
2. Chọn mô hình dữ liệu đáp ứng thao tác chủ yếu và xác định schema/key/index cần thiết.
3. Đánh giá engine theo consistency, transaction, dung lượng, nhân bản, phân vùng, vận hành và chi phí.
4. Chọn driver phù hợp phiên bản engine, Java và cách xử lý đồng bộ/async/reactive.
5. Quyết định có dùng thư viện mức cao hay không theo nhu cầu mapping, framework và mức kiểm soát truy vấn.
6. Đo với tập dữ liệu và truy vấn đại diện, kiểm tra kế hoạch truy vấn, tình huống lỗi và retry.

## 10. Định vị lỗi theo đúng tầng

| Hiện tượng | Cần kiểm tra đầu tiên |
| --- | --- |
| **Connection refused**, timeout kết nối, lỗi TLS hoặc xác thực | Endpoint/network, engine có đang phục vụ, cấu hình client/driver, pool, credential |
| Java báo không tìm thấy class, xung đột version, lỗi ánh xạ thuộc tính | Dependency và thư viện ánh xạ/driver, cấu hình codec hoặc mapping |
| Truy vấn Cassandra lọc ngoài partition key không được chấp nhận hoặc quá tốn tài nguyên | Thiết kế bảng/partition và dạng truy vấn, không chỉ sửa cú pháp gọi driver |
| Truy vấn MongoDB chậm khi dữ liệu tăng | Chỉ mục, query plan, hình dạng document, phân phối dữ liệu, tải server |
| Ghi trùng sau khi timeout rồi retry | Tính idempotent của thao tác, semantics ghi của engine và chính sách retry của client |
| Neo4j traversal trả nhiều kết quả hơn dự kiến | Hướng/loại relationship, pattern Cypher và cardinality của dữ liệu |

Ví dụ: **timeout không khẳng định thao tác ghi đã thất bại trên server**. Client có thể mất kết nối sau khi server đã thực hiện lệnh. Nếu thử lại **insert** mà không có khóa duy nhất hoặc quy tắc idempotency, có thể tạo bản ghi trùng. Đây là bài toán kết hợp giữa semantics của engine, dạng lệnh đã chọn và chính sách retry của driver/thư viện.

Khi điều tra lỗi, hãy kiểm tra đường đi **mã nghiệp vụ → thư viện mức cao → driver → mạng → engine → dữ liệu/chỉ mục**, và xác minh điều gì đã xảy ra thực tế trước khi thay công nghệ.

## 11. Các nhầm lẫn phổ biến

**“Spring Data MongoDB chính là MongoDB.”** Sai. Spring Data MongoDB chạy ở phía Java và sử dụng driver để làm việc với MongoDB engine.

**“Driver nào cũng truy cập được mọi mô hình NoSQL.”** Sai. Driver được thiết kế cho giao thức và khả năng của hệ quản trị cụ thể. JDBC là một chuẩn Java phổ biến cho truy cập quan hệ/SQL; không phải một driver chung mặc định cho mọi hệ NoSQL.

**“Document linh hoạt nên không cần thiết kế schema hoặc index.”** Sai. Mức linh hoạt của cấu trúc document không loại bỏ chi phí truy vấn, quy tắc dữ liệu hoặc nhu cầu chỉ mục.

**“Chuyển repository là chuyển database.”** Sai. Chẳng hạn, chuyển từ thao tác trực tiếp MongoDB Java Driver sang **MongoRepository** vẫn có thể dùng cùng MongoDB server và collection.

**“Thư viện cấp cao luôn nhanh hơn driver.”** Không có bảo đảm đó. Library có thể giảm chi phí phát triển, nhưng vẫn dùng driver, mạng và engine. So sánh hiệu năng phải dựa trên lệnh thực tế, serialization, batch, connection pooling và query plan.

## 12. Tự kiểm tra

**Tình huống 1.** Một ứng dụng Java Spring có biến **redisTemplate**, gọi **opsForValue().get("session:42")**. Hãy xác định mô hình, engine, driver/client và thư viện truy cập.

**Tình huống 2.** Nhóm đang dùng **MongoRepository**. Họ muốn chuyển sang **MongoTemplate** để viết aggregation rõ ràng hơn. Có cần di chuyển dữ liệu sang loại cơ sở dữ liệu khác không?

**Tình huống 3.** Ứng dụng Cassandra đọc sự kiện theo **device_id** và khoảng thời gian nhưng truy vấn ngày càng chậm vì một thiết bị có quá nhiều sự kiện. Đổi **CassandraRepository** sang driver trực tiếp có giải quyết chắc chắn vấn đề không? Cần xem yếu tố nào?

**Tình huống 4.** Một service tìm quan hệ “người dùng A quen ai” bằng Cypher thông qua Neo4j Java Driver. Thành phần nào hiểu pattern relationship, và thành phần nào truyền truy vấn từ Java?

<details>
<summary>Gợi ý trả lời</summary>

1. Mô hình key-value/cấu trúc dữ liệu của Redis; engine Redis; client thường là Lettuce hoặc Jedis tùy cấu hình; thư viện mức cao là Spring Data Redis thông qua **RedisTemplate**.
2. Không. Hai API cùng làm việc với MongoDB; cần kiểm tra logic truy vấn, mapping và output nhưng không mặc định phải chuyển mô hình hoặc di chuyển dữ liệu.
3. Không. Cần xem partition key, clustering, kích thước partition, phân bố tải, thời gian truy vấn và cách thiết kế bảng theo access pattern. Driver chỉ điều khiển cách gọi.
4. Neo4j engine diễn giải Cypher và duyệt graph; Neo4j Java Driver gửi truy vấn/tham số và nhận kết quả.

</details>

## Ghi nhớ khi xây dựng ứng dụng Java

**Mô hình dữ liệu** quyết định cách tổ chức và truy vấn; **engine** thực thi, lưu trữ và cung cấp bảo đảm; **driver** nối Java với engine; **thư viện truy cập** giúp viết mã và tích hợp dễ hơn. Chọn mô hình cùng engine theo bài toán trước, rồi chọn driver và thư viện theo cách triển khai Java. Khi tối ưu hoặc xử lý lỗi, truy ngược đúng tầng thay vì mặc định thay API sẽ thay đổi khả năng của cơ sở dữ liệu.
