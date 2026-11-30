# Kiểm thử tích hợp, đo tải và theo dõi các chỉ số truy cập

Một endpoint đọc sản phẩm có thể trả đúng dữ liệu trong thử nghiệm thủ công nhưng vẫn mất cập nhật khi có hai người ghi cùng lúc, nghẽn pool kết nối khi tăng tải hoặc trả dữ liệu cũ do cache. Để đánh giá luồng truy cập NoSQL, cần kiểm tra đồng thời hợp đồng dữ liệu, hành vi khi cạnh tranh và các chỉ số trong lúc hệ thống phục vụ lưu lượng.

Bài thực hành của mô-đun DATA_PERSISTENCE_NON_RELATIONAL_ACCESS xây dựng một quy trình áp dụng cho ứng dụng Java dùng MongoDB, Redis, Cassandra hoặc Neo4j. Không cần gắn cả bốn hệ vào một endpoint. Chọn backend mà ứng dụng thực sự sử dụng, giữ cùng nguyên tắc kiểm chứng, rồi bổ sung các đặc tính riêng của document, key-value, wide-column hoặc graph.

Kết quả của bài là một bộ tình huống kiểm thử tích hợp, một kịch bản tải có hợp đồng rõ ràng và một cách đọc chỉ số đủ để giải thích kết quả. Không coi “không có exception” hoặc “CPU chưa đầy” là bằng chứng hệ thống đã đáp ứng yêu cầu.

## 1. Xác định điều cần chứng minh trước khi chạy công cụ

Tách ba câu hỏi:

| Câu hỏi | Cách kiểm chứng chính | Ví dụ |
|---|---|---|
| Dữ liệu có đúng không? | Kiểm thử tích hợp theo bất biến nghiệp vụ | Chỉ một cập nhật được chấp nhận từ cùng một version |
| Hệ thống đáp ứng bao nhiêu tải? | Đo tải có lưu lượng và dữ liệu đại diện | 50 lượt đọc/giây trong 3 phút đạt p95 dưới mục tiêu |
| Khi chậm hoặc lỗi, nguyên nhân ở đâu? | Chỉ số, log và trace theo cùng khoảng thời gian | Thời gian chờ pool tăng cùng với p99 |

Một phép đo tải không thay thế kiểm thử đúng dữ liệu. Ngược lại, vài kiểm thử JUnit thành công không chứng minh được khả năng phục vụ lưu lượng cao. Cần giữ liên kết giữa chúng: cùng phiên bản ứng dụng, cùng cấu hình truy cập, cùng kiểu dữ liệu và cùng các quy tắc nhất quán.

### Hợp đồng của ứng dụng thực hành

Giả sử ứng dụng có hai API đọc:

- GET /products/{id}: trả HTTP 200 với một sản phẩm có id đúng với yêu cầu.
- GET /products?category=accessories&page=0&size=20: trả HTTP 200 với trường items là mảng, có tối đa 20 phần tử và thứ tự đã được quy định.

Nếu ứng dụng có cache, nguồn dữ liệu sản phẩm là backend chính và Redis là lớp cache. Trường hợp dùng Cassandra hoặc Neo4j làm nguồn cho một truy vấn khác, thay endpoint và hợp đồng tương ứng; không giữ nguyên một bài đọc danh mục rồi kết luận cho mọi kiểu truy vấn.

Các ngưỡng sau chỉ là yêu cầu giả định của phòng thực hành, không phải kết quả đã đo hay chuẩn chung:

| Chỉ tiêu | Mục tiêu minh họa |
|---|---:|
| Lưu lượng pha đo | 50 lượt đọc/giây |
| Thời lượng pha đo | 3 phút sau warm-up |
| Tỷ lệ lỗi HTTP | Dưới 0,1% |
| Tỷ lệ sai hợp đồng phản hồi | Dưới 0,1% |
| p95 đọc chi tiết | Dưới 200 ms |
| p99 đọc chi tiết | Dưới 500 ms |
| p95 đọc danh sách | Dưới 300 ms |
| p99 đọc danh sách | Dưới 800 ms |
| Iteration bị bỏ vì máy phát tải không cấp đủ VU | 0 |

Trong một dịch vụ thực tế, một số lỗi dữ liệu phải có mục tiêu bằng 0. Ngưỡng tỷ lệ lỗi ở đây phục vụ ví dụ đo tải, không cho phép bỏ qua việc trả nhầm sản phẩm hoặc mất cập nhật.

## 2. Dựng môi trường kiểm thử có thể tái lập

Ứng dụng phải sử dụng adapter và driver thật trong kiểm thử tích hợp. Mock hữu ích cho kiểm thử đơn vị nhưng không thể chứng minh BSON được lưu đúng kiểu, Redis thực sự hết hạn khóa, Cassandra đọc theo consistency level đã chọn hoặc Neo4j rollback các quan hệ.

Có thể dùng container ngắn hạn, Testcontainers hoặc một môi trường kiểm thử chuyên dụng. Chọn phiên bản thư viện và API Testcontainers tương thích với dự án; không sao chép lẫn cấu hình từ các dòng phiên bản khác nhau.

Trước mỗi lần chạy, ghi nhận:

- Commit ứng dụng, JDK, driver và framework.
- Phiên bản server cùng image digest hoặc định danh bản triển khai.
- Cấu hình topology, replication, sharding nếu có, consistency và timeout.
- Dung lượng CPU, RAM, đĩa, giới hạn container và vị trí mạng của ứng dụng, database, máy phát tải.
- Số bản ghi, kích thước document hoặc giá trị, số quan hệ, phân bố khóa và bộ chỉ mục.
- Cách seed dữ liệu, namespace kiểm thử và trạng thái cache.
- Kịch bản, số lần lặp và thời gian bắt đầu, kết thúc pha đo.

Dùng tên database, key prefix hoặc tenant kiểm thử do lần chạy tạo ra. Tài khoản kiểm thử chỉ cần quyền trong phạm vi đó. Cleanup theo đúng tài nguyên do lần chạy sở hữu; không dùng một lệnh xóa rộng để làm sạch môi trường có dữ liệu khác.

### Topology phải phù hợp với điều cần kiểm tra

| Backend | Môi trường đơn giản kiểm tra được | Điều không thể suy ra chỉ từ đó |
|---|---|---|
| MongoDB một node | Ánh xạ, chỉ mục, CRUD cơ bản | Chịu lỗi đa node hoặc hành vi quorum khi mất node |
| MongoDB replica set thực hành | Các tính năng yêu cầu replica set, transaction theo cấu hình | Độ sẵn sàng nếu chỉ có một thành viên |
| Redis độc lập | TTL, định dạng giá trị, thao tác nguyên tử trên một instance | Failover, mất ghi do replication, hành vi nhiều shard |
| Cassandra một node | CQL, schema, truy vấn theo partition | Khả năng chịu lỗi và LOCAL_QUORUM có ý nghĩa với nhiều replica |
| Neo4j một instance | Cypher, constraint, transaction, mô hình graph | Định tuyến và đọc sau ghi giữa các thành viên cụm |

Ví dụ, LOCAL_QUORUM với replication factor bằng 1 không mô phỏng được một cụm replication factor bằng 3 khi một replica lỗi. Cấu hình chuỗi kết nối không tự tạo topology mà bài kiểm thử mong muốn.

Kiểm tra readiness bằng kết nối và một thao tác phù hợp, không chỉ nhìn cổng TCP đã mở. Chờ schema, chỉ mục hoặc quá trình khởi tạo cần thiết hoàn tất rồi mới seed và chạy. Một bài đo chỉ mục đang xây dựng lẫn với bài đo đọc bình thường sẽ trả lời một câu hỏi khác.

## 3. Thiết kế các kiểm thử tích hợp theo bất biến

Bắt đầu bằng tập nhỏ nhưng có ý nghĩa:

| Nhóm | Dữ liệu hoặc thao tác | Điều phải khẳng định |
|---|---|---|
| Round-trip | Ghi rồi đọc số tiền, thời gian, ID | Kiểu và giá trị đúng hợp đồng |
| Định danh | Hai lệnh tạo cùng khóa nghiệp vụ | Không có hai bản ghi cùng danh tính |
| Cạnh tranh | Hai cập nhật từ cùng một version | Không ghi đè âm thầm |
| Không tìm thấy | Một khóa hợp lệ nhưng chưa tồn tại | Kết quả thiếu được phân biệt với lỗi kết nối |
| Phân trang | Nhiều bản ghi trùng giá trị sort | Thứ tự có khóa phụ ổn định |
| Giới hạn dữ liệu | Page size, số dòng, độ dài giá trị | Bị chặn trước khi tạo truy vấn quá lớn |
| Giao dịch | Cố ý lỗi giữa một nghiệp vụ nhiều bước | Không có trạng thái ghi một phần ngoài hợp đồng |
| Lệnh phát lại | Gửi lại ID lệnh cố định | Đạt hợp đồng idempotency hoặc báo xung đột rõ ràng |
| Kết nối lỗi | Từ chối kết nối hoặc timeout có kiểm soát | Không trả giả một kết quả nghiệp vụ thành công |

Không kiểm tra bằng cách gọi đúng phương thức rồi chỉ xác nhận mock đã được gọi. Một kiểm thử tích hợp cần quan sát trạng thái hoặc kết quả có thể phân biệt hành vi đúng với một lỗi thực tế.

### Chọn dữ liệu gây lộ lỗi

Với sản phẩm, thêm hai bản ghi có cùng updatedAt để kiểm tra khóa sort phụ. Với graph, thêm cùng một khách hàng mua cùng ứng viên ở hai đơn để phát hiện đếm trùng đường đi. Với Cassandra, dùng ít nhất hai partition để phát hiện truy vấn vô tình trộn phạm vi. Với cache, dùng một khóa đã được điền và một khóa chưa có để phân biệt hit và miss.

Mỗi kiểm thử nên có namespace riêng hoặc dữ liệu riêng. Không để một test phụ thuộc vào việc test khác chạy trước. Nếu bật chạy song song, kiểm tra cả tên tài nguyên, dữ liệu seed và cleanup.

## 4. Ví dụ JUnit: ràng buộc SKU và cập nhật có điều kiện trong MongoDB

Ví dụ dưới đây dùng MongoDB Java Driver đồng bộ và JUnit 5. Nó kiểm chứng hành vi lưu trữ thực: unique index và compare-and-set theo version. Đây là lớp kiểm tra hợp đồng driver/database; trong dự án, cần thêm kiểm thử gọi adapter hoặc API thật để xác nhận logic ứng dụng cũng truyền đúng điều kiện đó.

Môi trường cung cấp IT_MONGO_URI trỏ đến MongoDB kiểm thử. Tài khoản phải được giới hạn cho database kiểm thử. Mỗi lớp chạy tạo một database có tên ngẫu nhiên và chỉ xóa database mình tạo.

```java
import com.mongodb.MongoWriteException;
import com.mongodb.WriteConcern;
import com.mongodb.ReadPreference;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import org.bson.Document;
import org.bson.types.ObjectId;
import org.junit.jupiter.api.*;

import java.util.UUID;
import java.util.concurrent.Callable;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Indexes.ascending;
import static com.mongodb.client.model.Updates.*;
import static org.junit.jupiter.api.Assertions.*;

class MongoProductContractIT {
    private static MongoClient client;
    private static MongoDatabase database;
    private MongoCollection<Document> products;

    @BeforeAll
    static void connect() {
        String uri = System.getenv("IT_MONGO_URI");
        if (uri == null || uri.isBlank()) {
            throw new IllegalStateException("IT_MONGO_URI is required");
        }
        String name = "it_catalog_"
            + UUID.randomUUID().toString().replace("-", "");
        client = MongoClients.create(uri);
        database = client.getDatabase(name)
            .withWriteConcern(WriteConcern.MAJORITY)
            .withReadPreference(ReadPreference.primary());
        database.runCommand(new Document("ping", 1));
    }

    @BeforeEach
    void prepareCollection() {
        products = database.getCollection(
            "products_" + UUID.randomUUID().toString().replace("-", ""));
        products.createIndex(
            ascending("sku"), new IndexOptions().unique(true));
    }

    @AfterAll
    static void close() {
        try {
            if (database != null) {
                database.drop();
            }
        } finally {
            if (client != null) {
                client.close();
            }
        }
    }

    @Test
    void duplicateSkuDoesNotCreateAnotherProduct() {
        products.insertOne(new Document("sku", "KB-001")
            .append("name", "Original"));

        MongoWriteException failure = assertThrows(
            MongoWriteException.class,
            () -> products.insertOne(new Document("sku", "KB-001")
                .append("name", "Duplicate"))
        );

        assertEquals(11000, failure.getError().getCode());
        assertEquals(1, products.countDocuments(eq("sku", "KB-001")));
        assertEquals("Original",
            products.find(eq("sku", "KB-001")).first().getString("name"));
    }

    @Test
    void onlyOneWriterCanUpdateTheSameVersion() throws Exception {
        ObjectId id = new ObjectId();
        products.insertOne(new Document("_id", id)
            .append("sku", "KB-002")
            .append("name", "Before")
            .append("version", 0L));

        CountDownLatch start = new CountDownLatch(1);
        var executor = Executors.newFixedThreadPool(2);

        Callable<Long> writerA = () -> {
            start.await();
            return products.updateOne(
                and(eq("_id", id), eq("version", 0L)),
                combine(set("name", "A"), inc("version", 1L))
            ).getMatchedCount();
        };
        Callable<Long> writerB = () -> {
            start.await();
            return products.updateOne(
                and(eq("_id", id), eq("version", 0L)),
                combine(set("name", "B"), inc("version", 1L))
            ).getMatchedCount();
        };

        try {
            var a = executor.submit(writerA);
            var b = executor.submit(writerB);
            start.countDown();

            long accepted = a.get(10, TimeUnit.SECONDS)
                + b.get(10, TimeUnit.SECONDS);
            assertEquals(1L, accepted);

            Document stored = products.find(eq("_id", id)).first();
            assertNotNull(stored);
            assertEquals(1L, stored.getLong("version").longValue());
            assertTrue(
                "A".equals(stored.getString("name"))
                    || "B".equals(stored.getString("name"))
            );
        } finally {
            executor.shutdownNow();
        }
    }
}
```

CountDownLatch làm hai tác vụ cùng đủ điều kiện bắt đầu, nhưng không cam kết server nhận đúng cùng một nano giây. Kiểm thử vẫn có ý nghĩa: dù thứ tự thực thi ra sao, chỉ một điều kiện version=0 được khớp và version cuối bằng 1.

Không bắt buộc writer A thắng. Một assertion luôn yêu cầu tên cuối bằng A sẽ biến lịch lập lịch luồng thành điều kiện thành công giả. Thời gian 10 giây ở Future.get là giới hạn chờ để test không treo, không phải ngưỡng hiệu năng của MongoDB.

Trong ứng dụng dùng Spring Data @Version, thêm kiểm thử gọi repository hoặc dịch vụ thật và xác nhận một bên nhận lỗi optimistic locking. Đoạn driver ở trên không tự chứng minh annotation trong ứng dụng đã được cấu hình hoặc không bị bỏ qua bởi một lệnh update viết tay.

## 5. Bổ sung tình huống đặc thù cho từng backend

### 5.1. Redis: TTL, định dạng và cache-aside

Một bài kiểm thử TTL phải kiểm tra theo điều kiện cuối cùng trong một khoảng chờ, không ngủ đúng 2 giây rồi giả định bộ lập lịch và thời gian hết hạn luôn trùng khít.

Ví dụ với Spring StringRedisTemplate và Awaitility đã có trong dependency kiểm thử:

```java
String key = "it:" + java.util.UUID.randomUUID() + ":product:p-001";
try {
    redisTemplate.opsForValue().set(
        key, "{\"id\":\"p-001\"}", java.time.Duration.ofSeconds(5));

    org.junit.jupiter.api.Assertions.assertEquals(
        "{\"id\":\"p-001\"}",
        redisTemplate.opsForValue().get(key)
    );

    org.awaitility.Awaitility.await()
        .atMost(java.time.Duration.ofSeconds(20))
        .pollInterval(java.time.Duration.ofMillis(100))
        .until(() -> redisTemplate.opsForValue().get(key) == null);
} finally {
    redisTemplate.delete(key);
}
```

Đây là ví dụ thân phương thức test với redisTemplate đã kết nối tới instance kiểm thử. Khoảng chờ 20 giây là ngân sách dành cho môi trường test, không phải TTL thực của khóa. Nếu host bị treo lâu hoặc deadline không đạt, cần lưu thông tin môi trường để phân biệt lỗi chức năng với sự cố máy chạy.

Kết quả GET không còn trả giá trị là điều quan trọng đối với cache. Không cần đòi hỏi bộ nhớ được thu hồi đúng tại một thời điểm quan sát tuyệt đối; cơ chế hết hạn và dọn dữ liệu có các bước khác nhau.

Với cache-aside, kiểm thử qua dịch vụ thật theo các bước:

1. Ghi sản phẩm vào nguồn chính; cache của sản phẩm đó chưa có.
2. Đọc qua ứng dụng, kiểm tra đúng dữ liệu và ứng dụng ghi nhận một cache miss.
3. Đọc lại, kiểm tra dữ liệu và một cache hit.
4. Sửa sản phẩm qua đúng luồng ghi của ứng dụng.
5. Kiểm tra hành vi mới theo hợp đồng: invalidation hoặc cập nhật cache, cùng mức dữ liệu cũ được chấp nhận.
6. Mô phỏng Redis lỗi có kiểm soát, xác nhận có đọc từ nguồn chính hay trả lỗi theo thiết kế.

Đặc biệt, tạo một tình huống reader đang nạp dữ liệu cũ trong lúc writer cập nhật và xóa cache. Nếu reader ghi dữ liệu cũ vào cache sau thao tác xóa, dữ liệu cũ có thể quay lại. Muốn test này lặp lại được, dùng điểm đồng bộ có chủ đích trong adapter kiểm thử hoặc proxy hạ tầng; không dựa vào sleep ngẫu nhiên rồi mong race condition xuất hiện.

Không ghi cache hit vào chỉ số truy cập MongoDB như thể đã gọi database. Cần phân biệt API read, cache lookup và backend read để giải thích vì sao số request API khác số lệnh database.

### 5.2. Cassandra: đúng partition và đúng consistency

Giả sử schema phục vụ việc đọc sự kiện của một sản phẩm theo ngày:

```sql
CREATE TABLE product_events_by_day (
    product_id text,
    event_day date,
    event_id timeuuid,
    event_type text,
    PRIMARY KEY ((product_id, event_day), event_id)
) WITH CLUSTERING ORDER BY (event_id DESC);
```

Một bộ test có ý nghĩa cần:

- Ghi dữ liệu cho hai product_id và hai ngày khác nhau.
- Đọc theo toàn bộ partition key, kiểm tra chỉ trả đúng phạm vi.
- Kiểm tra giới hạn số hàng và thứ tự theo clustering key.
- Dùng prepared statement và consistency level đúng như adapter vận hành.
- Nếu có TTL, kiểm tra thời điểm ghi, thời hạn và điều kiện hết hạn với khoảng chờ phù hợp.
- Nếu có LWT, kiểm tra kết quả applied và điều kiện cạnh tranh, không chỉ kiểm tra lời gọi không ném lỗi.

Truy vấn đọc mẫu:

```sql
SELECT product_id, event_day, event_id, event_type
FROM product_events_by_day
WHERE product_id = ? AND event_day = ?
LIMIT ?;
```

Không thêm ALLOW FILTERING chỉ để một test dùng sai khóa trở nên xanh. Một test tích hợp cũng nên làm lộ sự lệch giữa truy vấn cần phục vụ và schema theo partition.

Đối với kiểm thử lỗi replica, ghi rõ replication factor, topology theo datacenter, consistency đọc và ghi, cùng số replica còn khả dụng. Một bài test một node không thể chứng minh yêu cầu “mất một node vẫn đọc ghi LOCAL_QUORUM thành công”. Cũng không mặc định mọi thao tác ghi đều an toàn để đánh dấu idempotent cho retry; counter, TTL và loại câu lệnh có thể thay đổi ý nghĩa khi thực hiện lại.

### 5.3. Neo4j: rollback và không đếm trùng đường đi

Seed đồ thị nhỏ có một khách hàng mua cùng sản phẩm ở nhiều đơn. Truy vấn gợi ý cần kiểm tra count(DISTINCT customer) nếu hợp đồng tính điểm theo người khác nhau; chỉ kiểm tra danh sách có một sản phẩm sẽ không phát hiện sai điểm do nhân số đường đi.

Đối với transaction ghi, có thể cố ý ném lỗi sau khi tạo một node:

```java
String orderId = "it-" + java.util.UUID.randomUUID();

try (var session = driver.session(
        org.neo4j.driver.SessionConfig.forDatabase(database))) {
    org.junit.jupiter.api.Assertions.assertThrows(
        IllegalStateException.class,
        () -> session.executeWrite(tx -> {
            tx.run(
                "CREATE (:Order {orderId: $id})",
                org.neo4j.driver.Values.parameters("id", orderId)
            ).consume();
            throw new IllegalStateException("SIMULATED_FAILURE");
        })
    );

    // Dùng executeWrite cho bước đọc kiểm chứng để định tuyến tới writer.
    long count = session.executeWrite(tx -> tx.run(
        "MATCH (o:Order {orderId: $id}) RETURN count(o) AS count",
        org.neo4j.driver.Values.parameters("id", orderId)
    ).single().get("count").asLong());

    org.junit.jupiter.api.Assertions.assertEquals(0L, count);
}
```

driver và database trong ví dụ được fixture kiểm thử khởi tạo. Callback ném lỗi khiến managed transaction rollback. Kiểm thử nghiệp vụ đầy đủ cần xác nhận cả node và các relationship liên quan không bị ghi một phần, đồng thời có một trường hợp đối chứng cho thấy thao tác bình thường thực sự commit được.

Trong cụm, nếu dùng một session đọc khác để kiểm chứng trạng thái vừa ghi, quản lý bookmarks hoặc định tuyến theo yêu cầu nhất quán. Không để việc đọc một bản sao chưa theo kịp làm test “không thấy dữ liệu” xanh một cách sai lầm.

## 6. Chuẩn bị dữ liệu đo tải theo kiểu truy cập

Một nghìn request vào cùng một sản phẩm và một nghìn request vào một nghìn sản phẩm tạo các đặc tính cache, chỉ mục và bộ nhớ khác nhau. Kịch bản tải phải mô tả phân bố đó.

Đề xuất ba bộ dữ liệu cho bài thực hành:

| Bộ | Đặc tính | Câu hỏi muốn trả lời |
|---|---|---|
| Nhỏ, xác định | Vài chục bản ghi với dữ liệu biên | Chức năng và hợp đồng có đúng không? |
| Đại diện | Kích thước, phân bố khóa và payload gần môi trường dự kiến | Độ trễ và thông lượng trong điều kiện bình thường? |
| Gây áp lực có chủ đích | Khóa nóng, partition lớn hoặc node bậc cao | Nút thắt xuất hiện ở đâu? |

Ghi seed hoặc danh sách khóa để chạy lại cùng phân bố. Nếu dùng lựa chọn ngẫu nhiên, lưu quy tắc lựa chọn và chạy đủ thời gian; không giải thích khác biệt nhỏ giữa hai lần chạy như một cải tiến chắc chắn.

Một bộ dữ liệu đại diện nên bao gồm:

- Tỷ lệ sản phẩm active và phân bố category.
- Kích thước document hoặc giá trị, không chỉ số bản ghi.
- Tỷ lệ khóa nóng và khóa ít dùng.
- Số hàng trên partition với Cassandra.
- Phân bố bậc và số đường đi với Neo4j.
- Tỷ lệ cache hit, miss, expired và mức bộ nhớ với Redis.
- Số chỉ mục và chi phí ghi đi kèm.

Đo trạng thái cache lạnh và ấm thành hai bài riêng. Có thể dùng key namespace mới cho lần chạy hoặc một instance kiểm thử mới để có cache lạnh. Warm-up bằng đúng tập dữ liệu và cấu hình cần đo. Khởi động lại ứng dụng chưa chắc làm lạnh Redis dùng chung; cũng không dùng FLUSHALL trên môi trường có dữ liệu không thuộc lần chạy.

## 7. Kịch bản k6 cho hai API đọc

Kịch bản sau phát một request trong mỗi iteration. Với executor constant-arrival-rate, rate vì vậy tương ứng số lượt đọc dự kiến bắt đầu mỗi giây. Nó dùng 80% đọc chi tiết và 20% đọc danh sách.

Đặt các biến môi trường:

```text
BASE_URL=http://localhost:8080
PRODUCT_IDS=<id-thuc-1>,<id-thuc-2>,<id-thuc-3>
CATEGORY=accessories
RATE=50
```

PRODUCT_IDS phải là các ID đã seed và được phép truy cập trong môi trường kiểm thử. Nếu API yêu cầu token, bổ sung header từ biến môi trường và không đưa token vào mã nguồn, URL hoặc log.

```javascript
import http from 'k6/http';
import { check } from 'k6';
import { Rate } from 'k6/metrics';

const baseUrl = (__ENV.BASE_URL || '').replace(/\/$/, '');
const ids = (__ENV.PRODUCT_IDS || '')
  .split(',').map(x => x.trim()).filter(Boolean);
const category = __ENV.CATEGORY || 'accessories';
const targetRate = Number(__ENV.RATE || '50');

if (!baseUrl || ids.length === 0 ||
    !Number.isInteger(targetRate) || targetRate < 1) {
  throw new Error('Require BASE_URL, seeded PRODUCT_IDS and positive RATE');
}

const businessErrors = new Rate('business_errors');

export const options = {
  scenarios: {
    warmup: {
      executor: 'constant-arrival-rate',
      exec: 'readProduct',
      rate: Math.min(targetRate, 20),
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 20,
      maxVUs: 100,
      gracefulStop: '5s',
    },
    measure: {
      executor: 'constant-arrival-rate',
      exec: 'readProduct',
      startTime: '35s',
      rate: targetRate,
      timeUnit: '1s',
      duration: '3m',
      preAllocatedVUs: 50,
      maxVUs: 200,
      gracefulStop: '10s',
    },
  },
  thresholds: {
    'http_req_failed{scenario:measure}': ['rate<0.001'],
    'business_errors{scenario:measure}': ['rate<0.001'],
    'dropped_iterations{scenario:measure}': ['count==0'],
    'http_req_duration{scenario:measure,operation:product_detail}':
      ['p(95)<200', 'p(99)<500'],
    'http_req_duration{scenario:measure,operation:product_list}':
      ['p(95)<300', 'p(99)<800'],
  },
};

export function readProduct() {
  const detail = Math.random() < 0.8;
  const id = ids[Math.floor(Math.random() * ids.length)];
  const operation = detail ? 'product_detail' : 'product_list';

  const url = detail
    ? baseUrl + '/products/' + encodeURIComponent(id)
    : baseUrl + '/products?category=' + encodeURIComponent(category)
      + '&page=0&size=20';

  const response = http.get(url, {
    timeout: '3s',
    tags: {
      operation,
      name: detail ? 'GET /products/:id' : 'GET /products',
    },
  });

  let valid = false;
  try {
    const body = response.json();
    valid = response.status === 200 && (
      detail
        ? body.id === id
        : Array.isArray(body.items) && body.items.length <= 20
    );
  } catch (_) {
    valid = false;
  }

  businessErrors.add(!valid, { operation });
  check(response, {
    'response matches read contract': () => valid,
  }, { operation });
}
```

Tag name chuẩn hóa đường dẫn, tránh tạo một series riêng theo mỗi productId. Các threshold có scenario:measure để không trộn warm-up vào kết quả quyết định. Thời gian 35 giây cho pha đo bắt đầu sau cửa sổ warm-up và graceful stop được khai báo; xác nhận thực tế khi thay đổi timeout hoặc thời lượng.

Kịch bản không dùng sleep trong iteration vì executor đã lập lịch tốc độ bắt đầu. Nếu đổi sang mô hình số VU cố định với think time, ý nghĩa phép đo sẽ khác: khi hệ thống chậm, mỗi VU hoàn tất ít iteration hơn và lưu lượng có thể tự giảm.

### Những điều kịch bản trên chưa chứng minh

Check cho danh sách mới kiểm tra hình dạng và số mục, chưa chứng minh thứ tự, nội dung từng sản phẩm hoặc độ mới của cache. Các điều đó thuộc bộ kiểm thử tích hợp xác định. Có thể mở rộng check theo hợp đồng, nhưng tránh biến mỗi request tải thành một truy vấn kiểm chứng khác làm thay đổi tải backend.

Kịch bản là read-only, không chứng minh năng lực ghi hoặc kiểm soát cạnh tranh. Muốn đo ghi, dùng dữ liệu và ID lệnh riêng cho từng iteration, giữ quy tắc idempotency và định nghĩa rõ các xung đột dự kiến. Không để mọi VU ghi cùng một version rồi tính toàn bộ 409 thành lỗi hạ tầng.

Máy phát tải phải có đủ CPU, bộ nhớ và kết nối. dropped_iterations có thể do không đủ VU hoặc máy phát tải bão hòa; khi đó lưu lượng dự kiến chưa được áp dụng đầy đủ. Không công bố “chịu được 1000 request/giây” chỉ vì đã đặt RATE=1000.

## 8. Đo tại ba ranh giới thay vì dùng một con số “DB latency”

Tối thiểu cần ba góc nhìn:

```mermaid
flowchart LR
    K["Máy phát tải: lưu lượng, HTTP, hợp đồng"]
    A["Ứng dụng Java: request, queue, cache, adapter"]
    D["Backend: thực thi, khóa, I/O, replication"]
    K -->|"HTTP"| A
    A -->|"driver và pool"| D
```

1. **Phía client:** độ trễ quan sát, lỗi và lưu lượng thực sự hoàn tất.
2. **Phía ứng dụng:** thời gian xử lý request, chờ tài nguyên, gọi cache và gọi backend.
3. **Phía server dữ liệu:** thời gian thực thi, đọc đĩa, khóa, compaction, replication và các giới hạn đặc thù.

Một timer bao quanh phương thức repository thường bao gồm chờ lấy kết nối, mạng, server và giải mã kết quả. Không đặt tên hoặc diễn giải nó như thời gian thực thi thuần trong server.

Ngược lại, thời gian lệnh driver có thể không bao gồm toàn bộ thời gian request bị xếp hàng ở thread pool trước đó. Khi so số đo, luôn ghi ranh giới bắt đầu, kết thúc và đơn vị.

### Ví dụ Micrometer cho một lời gọi adapter

Lớp sau tạo hai timer cố định cho success và error. Tạo một instance của lớp này cho một thao tác xác định trong vòng đời ứng dụng; không tạo meter theo productId hoặc từng request.

```java
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.util.function.Supplier;

public final class ObservedAccess {
    private final MeterRegistry registry;
    private final Timer success;
    private final Timer error;

    public ObservedAccess(
            MeterRegistry registry, String store, String operation) {
        this.registry = registry;
        this.success = Timer.builder("learning.data.access")
            .tags("store", store, "operation", operation, "outcome", "success")
            .publishPercentileHistogram()
            .register(registry);
        this.error = Timer.builder("learning.data.access")
            .tags("store", store, "operation", operation, "outcome", "error")
            .publishPercentileHistogram()
            .register(registry);
    }

    public <T> T record(Supplier<T> action) {
        Timer.Sample sample = Timer.start(registry);
        try {
            T value = action.get();
            sample.stop(success);
            return value;
        } catch (RuntimeException failure) {
            sample.stop(error);
            throw failure;
        }
    }
}
```

Ví dụ khởi tạo một lần với store=mongodb và operation=find_product. Khi đọc, gọi observed.record(() -> repository.findById(id)). Các giá trị store và operation phải lấy từ tập tên được kiểm soát, không từ dữ liệu người dùng.

Một kết quả Optional.empty vẫn có thể là lời gọi database thành công. Việc đó có trở thành HTTP 404 đúng hợp đồng hay lỗi nghiệp vụ là quyết định của tầng trên. Đừng gộp mọi “không có dữ liệu” thành lỗi hạ tầng trong timer.

Với driver hỗ trợ transaction retry, đặt timer này ngoài toàn bộ managed transaction nếu muốn đo một lời gọi adapter nhìn từ ứng dụng. Đếm số attempt riêng bằng khả năng quan sát của driver hoặc instrumentation phù hợp. Một request nghiệp vụ có thể tương ứng nhiều attempt; không trộn hai mẫu số rồi diễn giải tỷ lệ lỗi.

Histogram có chi phí bộ nhớ và số series. Chọn bucket theo mục tiêu độ trễ, kiểm soát số nhãn và cấu hình exporter phù hợp. Không thêm customerId, orderId, productId, query text, URL chứa ID hoặc exception message làm nhãn metric. Những thông tin cần đối chiếu chi tiết có thể nằm trong log hoặc trace theo chính sách dữ liệu, không phải trong một tập nhãn tăng không giới hạn.

### Ví dụ PromQL khi dùng Prometheus

Với cách đặt tên thông thường của Micrometer Prometheus registry, timer trên được xuất với tên như learning_data_access_seconds_bucket và learning_data_access_seconds_count. Kiểm tra endpoint metrics thực tế vì naming convention và cấu hình exporter có thể thay đổi tên.

p95 theo store và operation trong cửa sổ một phút:

```promql
histogram_quantile(
  0.95,
  sum by (le, store, operation) (
    rate(learning_data_access_seconds_bucket[1m])
  )
)
```

Tỷ lệ lỗi của lời gọi adapter:

```promql
sum by (store, operation) (
  rate(learning_data_access_seconds_count{outcome="error"}[1m])
)
/
sum by (store, operation) (
  rate(learning_data_access_seconds_count[1m])
)
```

Chỉ diễn giải tỷ lệ khi có lưu lượng và đủ mẫu; không có request không phải bằng chứng tỷ lệ lỗi bằng 0. Cửa sổ một phút là đường theo thời gian, không phải tự động là p95 của toàn bộ pha đo ba phút.

Để tổng hợp cả pha đo, dùng dữ liệu histogram thuộc đúng khoảng thời gian đó hoặc công cụ báo cáo tải tương ứng. Không lấy trung bình các giá trị p95 theo phút, theo instance hoặc theo pod để suy ra p95 chung. Với histogram, phải cộng số quan sát theo bucket trước khi tính phân vị.

## 9. Bộ chỉ số tối thiểu để giải thích kết quả

| Tầng | Chỉ số cần theo dõi | Câu hỏi giúp trả lời |
|---|---|---|
| Máy phát tải | Request thực tế, dropped iterations, CPU, mạng | Đã tạo đủ tải dự kiến chưa? |
| HTTP | p50, p95, p99, lỗi theo route và loại | Người dùng quan sát điều gì? |
| Java | CPU, heap, GC pause, số luồng, hàng đợi xử lý | Ứng dụng có bão hòa trước database không? |
| Pool driver | Đang dùng, đang chờ, thời gian lấy kết nối, timeout | Có nghẽn hoặc rò tài nguyên không? |
| Adapter | Số lần gọi, thời gian, lỗi, retry attempt | API tạo bao nhiêu công việc dữ liệu? |
| Cache | Hit, miss, load từ nguồn, lỗi, eviction | Cache đang giảm tải hay tạo áp lực mới? |
| Backend | Tài nguyên và chỉ số đặc thù | Công việc bên trong đang bị giới hạn ở đâu? |

### MongoDB

Theo dõi độ trễ lệnh, pool phía client, tỷ lệ timeout, tài nguyên server và replication lag nếu có đọc từ bản sao. Khi điều tra một truy vấn, xem kế hoạch, số document hoặc key đã xét, số bản ghi trả về và bước sort.

Không chạy explain hoặc profiler nặng trên mọi request tải. Dùng truy vấn đại diện ngoài pha đo hoặc cơ chế lấy mẫu có kiểm soát, rồi ghi nhận overhead nếu bật profiler trong khi đo.

### Redis

Theo dõi độ trễ lệnh, kết nối, bộ nhớ, số khóa bị eviction, hit/miss và replication khi liên quan. Đọc counter theo delta hoặc rate của khoảng đo thay vì so tổng tích lũy từ lúc server khởi động.

Tỷ lệ hit/miss cấp server có thể gồm ứng dụng khác hoặc các thao tác không thuộc cache sản phẩm. Cần chỉ số cache của ứng dụng để biết hit ratio đúng nghiệp vụ. Tỷ lệ hit cao cũng không chứng minh dữ liệu đủ mới; hợp đồng freshness cần được kiểm tra riêng.

Khi Redis lỗi và mọi request chuyển sang nguồn chính, quan sát số backend call và pool của nguồn chính. Một cơ chế fallback hoạt động với một request vẫn có thể tạo quá tải dây chuyền khi hàng nghìn request cùng miss.

### Cassandra

Theo dõi read/write latency, timeout, unavailable, pending compaction, tombstone, dropped message hoặc mutation theo khả năng quan sát của triển khai. Gắn kết quả với consistency level và partition được đọc.

Một vài partition rất lớn có thể chi phối p99 trong khi phần lớn request vẫn nhanh. Đếm tổng số hàng trong bảng chưa đủ để giải thích. Chỉ số retry hoặc speculative execution cũng phải được đọc cùng số request gốc và tải tăng thêm mà chúng tạo ra.

### Neo4j

Theo dõi transaction đang hoạt động, thời gian chờ khóa, bộ nhớ, page cache và thời gian truy vấn theo khả năng của edition hoặc dịch vụ đang dùng. Với truy vấn graph, xem số hàng trung gian, số lần truy cập dữ liệu và nơi phép mở rộng quan hệ tăng mạnh.

Một truy vấn trả 10 sản phẩm vẫn có thể duyệt hàng triệu quan hệ trước bước LIMIT. Do đó, cùng endpoint và cùng số hàng trả về không có nghĩa cùng chi phí nếu bậc của các node trong dữ liệu khác nhau.

Tên và độ sẵn có của metric server phụ thuộc exporter, edition và dịch vụ triển khai. Bảng trên mô tả đại lượng cần quan sát; ánh xạ sang metric thực tế trước khi thiết kế dashboard.

## 10. Chạy thí nghiệm theo từng pha

Một trình tự gợi ý:

1. Chạy kiểm thử tích hợp chức năng trên môi trường đúng topology.
2. Seed bộ dữ liệu đo và xác nhận số lượng, chỉ mục, namespace, cache.
3. Ghi một khoảng không tải để biết nền tài nguyên và các tác vụ đang chạy.
4. Warm-up ứng dụng, pool, JIT và cache theo đúng kịch bản.
5. Chạy pha đo bình thường, ví dụ 50 lượt đọc/giây.
6. Tăng tải từng bậc ở các lần chạy riêng, giữ các biến khác ổn định.
7. Dừng tải và quan sát phục hồi: hàng đợi, pool, retry, GC và độ trễ có trở về nền không?
8. Đọc chỉ số cùng log hoặc trace trong đúng khoảng thời gian; lưu báo cáo và cấu hình.

Có thể bắt đầu ở các mức 5, 25, 50 và 100 lượt/giây. Đây là các mức thí nghiệm, không phải khuyến nghị năng lực cho mọi máy. Giữ đủ thời gian để quan sát trạng thái ổn định; kiểm tra thêm bài chạy dài khi cần phát hiện tăng bộ nhớ, kết nối không được trả hoặc công việc nền tích lũy.

Không trộn nhiều thay đổi trong một phép so sánh. Nếu vừa tăng pool, vừa thêm cache và đổi chỉ mục, không thể quy toàn bộ cải thiện cho một yếu tố. Chạy lại nhiều lần khi khác biệt nhỏ và ghi nhận độ biến thiên.

### Đọc p95, p99 và thông lượng cùng nhau

p95 dưới 200 ms nghĩa là khoảng 95% quan sát thuộc tập đo không vượt ngưỡng đó theo cách tính phân vị của công cụ; nó không nói mọi request đều nhanh. p99 phản ánh đuôi hơn nhưng cần đủ mẫu và có thể dao động với tập dữ liệu nhỏ.

Ví dụ 50 request/giây trong 3 phút tạo khoảng 9.000 request nếu máy phát tải đạt đủ lịch. Nhóm danh sách khoảng 20% chỉ có khoảng 1.800 mẫu, nên phần đuôi rất cao của nhóm này có ít quan sát hơn. Báo cáo số mẫu cùng phân vị thay vì chỉ trình bày một con số p99.

Thời gian trung bình hữu ích nhưng có thể che một nhóm nhỏ rất chậm. Đồng thời, một phân vị thấp trên vài request còn được nhận không có ý nghĩa nếu hệ thống từ chối phần lớn request khác. Luôn trình bày độ trễ, tỷ lệ lỗi và thông lượng hoàn tất cạnh nhau.

### Phân biệt các thành phần thời gian phía k6

http_req_duration phản ánh thời gian gửi, chờ và nhận HTTP theo định nghĩa của công cụ. Nó không bao trùm mọi pha như bị chặn chờ kết nối, thiết lập TCP hoặc TLS. Khi đối chiếu trải nghiệm đầu cuối, xem thêm iteration_duration, http_req_blocked, http_req_connecting và các chỉ số liên quan.

Không trừ p95 của server khỏi p95 của client để suy ra “p95 mạng”. Hai phân vị có thể thuộc các request khác nhau. Muốn phân rã một request, dùng trace hoặc các mốc thời gian tương ứng trên cùng request.

## 11. Chẩn đoán theo bằng chứng

| Dấu hiệu | Giả thuyết cần kiểm tra | Bằng chứng tiếp theo |
|---|---|---|
| p99 tăng, pool chờ nhiều, server chưa bão hòa | Pool quá nhỏ, kết nối bị giữ lâu hoặc rò | Thời gian lấy kết nối, active session, vòng đời Result/stream |
| CPU Java cao, server dữ liệu nhẹ | Ánh xạ, JSON, GC hoặc xử lý ứng dụng | CPU profile, allocation, GC pause |
| Backend latency tăng, I/O hoặc công việc nền cao | Giới hạn đĩa, compaction hoặc truy vấn quá rộng | Chỉ số I/O và kế hoạch truy vấn |
| Cache hit giảm, backend call tăng đột biến | TTL đồng loạt, eviction hoặc lỗi cache | Delta miss/eviction, số lần cache load, memory |
| Query graph chậm ở vài khách hàng | Seed hoặc peer có bậc cao | PROFILE trên các trường hợp đại diện, số hàng trung gian |
| Cassandra chậm ở vài khóa | Partition lớn hoặc tombstone nhiều | Kích thước partition và chỉ số đọc theo khóa |
| HTTP 200 nhưng business check lỗi | Sai payload, dữ liệu cũ hoặc sai endpoint | Nội dung phản hồi có kiểm soát và trace |
| Lưu lượng hoàn tất thấp, dropped iterations tăng | Máy phát tải hoặc giới hạn VU | CPU máy phát, số VU, lịch bắt đầu và timeout |

Các dấu hiệu là điểm bắt đầu điều tra, không phải kết luận tự động. CPU thấp không loại trừ nghẽn I/O, khóa hoặc chờ pool. Tăng pool có thể làm database chịu nhiều truy vấn đồng thời hơn và tăng độ trễ thay vì giải quyết vấn đề.

Có thể dùng quan hệ gần đúng L = λ × W để kiểm tra tính hợp lý của số request đang xử lý khi hệ thống tương đối ổn định. Ví dụ trung bình 50 request/giây với thời gian trung bình 0,2 giây tương ứng khoảng 10 request đang xử lý ở ranh giới được đo. Đây là quan hệ giữa các đại lượng trung bình, không phải công thức lấy p95 nhân RPS để ra kích thước pool tối ưu.

## 12. Kiểm thử lỗi thành một nhóm riêng

Sau khi đã biết hệ thống hoạt động bình thường, mới đưa lỗi có kiểm soát vào môi trường thực hành:

- Từ chối kết nối trước khi request được gửi.
- Tăng độ trễ hoặc làm rớt phản hồi qua proxy kiểm thử.
- Làm một replica không khả dụng trong topology đã xác định.
- Giới hạn pool hoặc tạo một lệnh chậm có kiểm soát để kiểm tra timeout.
- Tạo Redis miss hàng loạt để quan sát fallback và stampede.

Không trộn lỗi ngẫu nhiên vào lần đo baseline rồi so p95 như thể môi trường bình thường. Mỗi kịch bản cần ghi thời điểm bắt đầu, kết thúc, loại lỗi và điều mong đợi.

Với thao tác đọc, thất bại hạ tầng phải được phân biệt với kết quả không tìm thấy. Với thao tác ghi, mất phản hồi gần commit có thể để lại kết quả chưa xác định: dữ liệu có thể đã được ghi. Giữ ID lệnh ổn định, đối chiếu trạng thái và kiểm tra cơ chế idempotency thay vì tự động gửi một lệnh mới không có khóa chống lặp.

Cần quan sát cả giai đoạn phục hồi. Ví dụ khi Redis trở lại, nguồn chính có giảm tải không? Khi replica phục hồi, các request có còn retry dồn dập không? Khi lỗi kết nối kết thúc, pool có được tái sử dụng đúng hay ứng dụng tiếp tục tạo client mới cho mỗi request?

Các bài kiểm thử failover chỉ chạy trên môi trường thực hành do nhóm kiểm thử quản lý. Kịch bản có ý nghĩa khi topology và bất biến mong đợi được khai báo trước; “tắt một container xem sao” chưa đủ để đánh giá tính sẵn sàng.

## 13. Báo cáo kết quả để người khác có thể kiểm tra

Một báo cáo tối thiểu cần các phần sau:

| Nội dung | Dữ liệu phải ghi |
|---|---|
| Định danh lần chạy | Thời gian, commit, tên kịch bản, môi trường |
| Cấu hình | Driver, server, pool, timeout, consistency, topology |
| Dữ liệu | Kích thước, phân bố khóa, seed, chỉ mục, trạng thái cache |
| Tải | Mục tiêu và thực tế, tỷ lệ loại request, thời lượng, VU, dropped iteration |
| Kết quả | Số mẫu, p50/p95/p99 theo thao tác, lỗi HTTP và lỗi hợp đồng |
| Backend | Số lần gọi, retry, cache hit, pool wait và tài nguyên trong pha đo |
| Tính đúng | Các kiểm thử tích hợp và bất biến đạt hoặc không đạt |
| Nhận định | Bằng chứng nút thắt, điều chưa biết và thí nghiệm tiếp theo |

Nếu chưa thực hiện phép đo, ghi “chưa đo”; không điền số mục tiêu vào cột kết quả. Nếu một threshold không đạt, giữ nguyên dữ liệu thất bại trong báo cáo. Điều chỉnh ngưỡng sau khi xem kết quả mà không nêu lý do sẽ làm mất ý nghĩa của tiêu chí chấp nhận.

Phân biệt rõ:

- **Đạt chức năng:** những bất biến và lỗi dự kiến đã được kiểm tra.
- **Đạt mục tiêu tải:** lưu lượng thực tế và các ngưỡng trong điều kiện đã mô tả đạt.
- **Đã hiểu giới hạn:** có bằng chứng về điểm bão hòa hoặc trường hợp dữ liệu chưa đáp ứng.
- **Chưa được chứng minh:** topology, kích thước dữ liệu hoặc loại lỗi chưa chạy.

Không kết luận “NoSQL nhanh hơn” từ việc so Redis cache ấm đọc một khóa với Neo4j duyệt nhiều bước hoặc MongoDB đọc một document lớn. So sánh có ý nghĩa phải phục vụ cùng yêu cầu và trình bày rõ sự khác biệt về mô hình, lượng công việc và mức bảo đảm.

## 14. Đưa kiểm thử vào quy trình phát triển

Giữ kiểm thử tích hợp xác định trong pipeline phù hợp, với log đủ để chẩn đoán khi fail. Những test cần container hoặc dịch vụ thật phải báo rõ khi hạ tầng không sẵn sàng; không âm thầm bỏ qua rồi ghi nhận build đã kiểm chứng đầy đủ.

Bài đo hiệu năng nên chạy trên môi trường kiểm soát hơn, có dữ liệu và cấu hình được ghi lại. Không dùng một máy phát triển đang chạy nhiều tác vụ làm nơi áp một ngưỡng p99 rất chặt rồi xem mọi lần fail là regression của code.

Khi thay đổi driver, chỉ mục, schema, consistency, serialization hoặc pool, chọn lại các tình huống bị ảnh hưởng. Ví dụ đổi kiểu tiền cần round-trip, thêm cache cần kiểm tra freshness và fallback, đổi partition key cần kiểm tra phạm vi truy vấn, còn đổi truy vấn graph cần kiểm tra điểm và số hàng trung gian.

Bài thực hành hoàn tất khi bạn có thể chỉ ra điều đã được chứng minh bằng kiểm thử, điều đã được quan sát dưới tải và chỉ số nào giải thích hành vi đó. Một hệ truy cập dữ liệu đáng tin cậy cần cả kết quả đúng lẫn khả năng nhận ra khi độ trễ, tải hoặc trạng thái hạ tầng vượt khỏi hợp đồng phục vụ.
