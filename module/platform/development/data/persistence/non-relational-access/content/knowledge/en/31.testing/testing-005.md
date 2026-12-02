# Kiểm thử chỉ mục, ràng buộc duy nhất và ghi có điều kiện

## 1. Bối cảnh và mục tiêu học tập

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình lưu trữ NoSQL gồm **document (MongoDB), key-value (Redis), wide-column (Cassandra)** và **graph (Neo4j)**. Một thao tác đọc/ghi có thể chạy đúng với vài bản ghi thử nghiệm nhưng thất bại khi lượng dữ liệu tăng hoặc khi nhiều tiến trình thực hiện cùng lúc. Ví dụ:

- Truy vấn lấy đơn hàng theo khách hàng trả đúng kết quả, nhưng ở dữ liệu sản xuất lại quét hàng triệu document vì thiếu chỉ mục thích hợp.
- Hai người dùng đăng ký cùng email đồng thời; ứng dụng đều kiểm tra “chưa tồn tại” rồi tạo hai tài khoản.
- Hai worker cùng cập nhật trạng thái đơn từ **NEW** thành **PAID** và **CANCELLED**, làm mất cập nhật hoặc tạo trạng thái không hợp lệ.
- Client timeout sau khi server đã commit, rồi retry một thao tác trừ tồn kho và gây tác động hai lần.

Các vấn đề trên cần **kiểm thử tích hợp với datastore thật, thử tải, thử cạnh tranh đồng thời và thử lỗi**, ngoài unit test cho mã Java. Bài học thuộc chương **Kiểm thử** tập trung vào ba nhóm kỹ thuật có quan hệ chặt chẽ nhưng không thay thế nhau:

1. **Chỉ mục (index):** xác minh truy vấn có đường truy cập dữ liệu phù hợp và còn đáp ứng hiệu năng khi dữ liệu lớn.
2. **Ràng buộc duy nhất (uniqueness):** bảo đảm không tạo hai thực thể có cùng khóa nghiệp vụ trong phạm vi đã quy định, kể cả khi chạy song song.
3. **Ghi có điều kiện (conditional write):** chỉ ghi nếu trạng thái tại database đáp ứng điều kiện, xử lý đúng trường hợp không khớp, xung đột hoặc kết quả ghi chưa rõ.

Sau bài này, người học có thể xây dựng một bộ kiểm thử có thể tái chạy, có tiêu chí thành công rõ ràng cho MongoDB, Redis, Cassandra và Neo4j; biết giới hạn của từng cơ chế và đọc kết quả kiểm thử mà không nhầm **đúng dữ liệu** với **chỉ nhanh trong một lần chạy**.

## 2. Phân biệt ba loại bảo đảm

### 2.1. Chỉ mục giải quyết đường truy cập

Chỉ mục giúp hệ quản trị tìm và sắp xếp dữ liệu hiệu quả trong những truy vấn phù hợp. Nhưng sự tồn tại của một index **không có nghĩa** query planner luôn dùng index đó. Với bộ dữ liệu nhỏ, truy vấn có thể được tối ưu bằng quét toàn bộ; với điều kiện lọc kém chọn lọc, quét có thể vẫn hợp lý. Một chỉ mục cũng có chi phí về dung lượng và cập nhật khi ghi.

Kiểm thử chỉ mục nên xác minh đồng thời:

- **Tính đúng:** lọc, sắp xếp, phân trang và giới hạn kết quả vẫn trả dữ liệu chính xác.
- **Khả năng sử dụng index:** plan và thống kê thực thi tương ứng với ý định, dưới dữ liệu và phân bố khóa đủ đại diện.
- **Giới hạn tài nguyên:** số document/row phải quét, thời gian xử lý, tác động lên ghi và bộ nhớ không tăng bất thường.
- **Khả năng triển khai:** tạo chỉ mục trên tập dữ liệu có sẵn không gặp xung đột dữ liệu hoặc làm gián đoạn vượt ngân sách.

### 2.2. Ràng buộc duy nhất là bất biến ở tầng dữ liệu

Giả sử định danh tham chiếu đơn hàng phải duy nhất **trong một tenant**. Kiểm tra “SELECT rồi INSERT” ở Java không đủ:

~~~text
Client A: kiểm tra (tenant=T1, reference=R9) -> chưa có
Client B: kiểm tra (tenant=T1, reference=R9) -> chưa có
Client A: INSERT -> thành công
Client B: INSERT -> thành công nếu không có bảo đảm ở datastore
~~~

Một **unique constraint/unique index**, hoặc cơ chế ghi điều kiện thực sự nguyên tử với khóa cạnh tranh, mới giải quyết được cuộc đua ở tầng dữ liệu. Khi định nghĩa khóa, phải xét **phạm vi tenant, kiểu chữ hoa/thường, khoảng trắng, giá trị null/missing, chuẩn hóa Unicode và khóa thay đổi được hay không**.

### 2.3. Ghi có điều kiện kiểm soát trạng thái

Conditional write mang ý nghĩa: “Chỉ thay đổi dữ liệu nếu điều kiện vẫn đúng ở thời điểm datastore xử lý”. Ví dụ:

~~~text
UPDATE order
WHERE id = O42 AND status = NEW AND version = 7
SET status = PAID, version = 8
~~~

Hai tiến trình cùng mong đợi version 7 thì tối đa một tiến trình được phép chuyển version khi bảo đảm điều kiện được thực hiện nguyên tử. Tiến trình còn lại phải nhận kết quả **không áp dụng/xung đột** và đưa ra quyết định: đọc lại trạng thái, báo xung đột nghiệp vụ, hoặc thử lại có kiểm soát.

**Conditional write không tự bảo đảm idempotency.** Nếu một yêu cầu thành công nhưng mất phản hồi, việc chạy lại một lệnh không có requestId có thể tạo thêm tác động, ngay cả khi lệnh được chạy nguyên tử. Kiểm thử đúng phải bao phủ tình huống này.

## 3. Chuyển yêu cầu thành bất biến và test case

Ví dụ dịch vụ quản lý đơn hàng có bốn yêu cầu:

| Yêu cầu | Bất biến cần bảo vệ | Tình huống kiểm thử trọng tâm |
| --- | --- | --- |
| Liệt kê đơn theo tenant, trạng thái và thời gian | Đúng tenant, đúng trạng thái, thứ tự ổn định, không quét quá mức | Dataset lớn, key nóng/lạnh, phân trang, EXPLAIN/PROFILE |
| Mỗi tenant không có hai đơn cùng external reference | Duy nhất trên cặp **(tenantId, externalReference)** | Chèn trùng, chèn khác tenant, hai writer chèn đồng thời |
| Đơn chỉ được chuyển trạng thái theo luật | Chuyển trạng thái và tăng version nguyên tử khi version khớp | Hai writer cùng expectedVersion, dữ liệu cũ, trạng thái không hợp lệ |
| Retry không tạo nhiều hiệu ứng | Cùng requestId chỉ có một tác động đã cam kết | Timeout sau commit, gửi lại requestId cùng/khác payload |

Mỗi test phải xác định **input, trạng thái ban đầu, thao tác, bất biến cuối cùng và nguồn bằng chứng**. Không chỉ khẳng định “API trả 200” hay “driver không ném exception”; cần đọc lại dữ liệu từ nguồn có mức nhất quán phù hợp để kiểm tra hậu điều kiện.

Khi có nhiều cơ sở dữ liệu, hãy xác định nguồn sự thật của bất biến. Ví dụ Redis dùng làm cache không thể độc lập kiểm chứng rằng đơn hàng trong MongoDB đã bền vững, trừ khi thiết kế có giao thức và chính sách phục hồi cụ thể.

## 4. Các tầng kiểm thử cần phối hợp

| Tầng kiểm thử | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Unit test | Kiểm tra ánh xạ trạng thái, chuẩn hóa khóa, xử lý lỗi và retry policy của Java | Duplicate-key trở thành lỗi nghiệp vụ rõ ràng, không bị retry vô hạn |
| Integration test | Kiểm tra cơ chế thật của database và driver | MongoDB unique index, Cassandra LWT, Redis SET NX, Neo4j constraint |
| Concurrency test | Kích hoạt xung đột thực với nhiều luồng hoặc tiến trình | 100 yêu cầu ghi cùng logical key |
| Query-plan/performance test | Xác minh index hoạt động trên tập dữ liệu và tải đại diện | Tỷ lệ examined/returned, query latency, write amplification |
| Failure/recovery test | Kiểm tra timeout, mất ACK, failover và retry | Server commit rồi client mất phản hồi |
| End-to-end test | Kiểm tra bất biến qua nhiều lớp | REST API -> repository -> database -> event/projection |

**Test double hoặc mock không thể chứng minh atomicity và uniqueness của datastore.** Mock thường chạy theo trình tự mà người viết test đã giả định, dễ bỏ qua xung đột giữa nhiều instance, timing của replication hay lỗi driver. Nên dùng môi trường tích hợp chạy **đúng loại database, phiên bản và cấu hình quan trọng** tương tự production, có thể quản lý bằng Testcontainers hoặc hạ tầng test độc lập.

### Chuẩn bị fixture đáng tin cậy

- Dùng database/schema/keyspace hoặc namespace **riêng cho mỗi đợt test**, không phụ thuộc thứ tự thực hiện.
- Tạo index/constraint trước khi chạy test; xác nhận sẵn sàng theo cơ chế của datastore. Với những thay đổi triển khai, kiểm tra riêng quá trình xây index trên dữ liệu đã có.
- Cố định phiên bản engine/driver trong pipeline kiểm thử; ghi rõ replication và consistency configuration để diễn giải kết quả.
- Dùng dữ liệu giả không chứa thông tin cá nhân thật; seed phân bố tenant, cardinality, dữ liệu lệch, giá trị thiếu/null và key nóng.
- Sau mỗi test, dọn dữ liệu theo phạm vi sở hữu. Không xóa namespace chung đang được tác vụ khác sử dụng.
- Không đồng nhất “timeout test” với “kết quả ghi chắc chắn thất bại”; xác nhận trạng thái cuối qua datastore.

## 5. MongoDB: thử compound index, unique index và ghi có điều kiện

### 5.1. Kiểm thử compound index trên đường đọc

Giả sử màn hình danh sách đơn theo **tenantId** và **status**, mới nhất trước:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1
});

db.orders
  .find({tenantId: "tenant-test", status: "PAID"})
  .sort({createdAt: -1})
  .limit(30)
  .explain("executionStats");
~~~

Ở dữ liệu test đủ lớn và đa dạng, kiểm tra truy vấn trả đúng thứ tự, giới hạn và số đơn của đúng tenant. Đọc các thống kê như **totalDocsExamined**, **totalKeysExamined**, **nReturned** và plan có dùng index dự định hay không. Hình dạng execution plan thay đổi theo phiên bản MongoDB và query planner, do đó **tránh viết test chỉ tìm một chuỗi IXSCAN trong toàn bộ JSON rồi kết luận thành công**. Nếu index scan phù hợp, tỷ lệ examined/returned thấp hơn baseline đáng kể là tín hiệu tốt, nhưng có truy vấn hợp lệ cần xem xét nhiều key hơn số bản ghi trả về.

Kiểm thử bổ sung: sort đảo chiều, bộ lọc thiếu status, pagination nhiều trang, tenant chỉ có vài bản ghi, tenant có hàng trăm nghìn đơn và trạng thái phân bố lệch. Với phân trang, nếu dữ liệu có thể có cùng createdAt, thêm tiêu chí sắp xếp phụ ổn định như **_id** và thiết kế chỉ mục phù hợp để tránh bỏ/trùng bản ghi khi phân trang.

**Không đặt ngưỡng cố định như “EXPLAIN phải chạy dưới 5 ms” trong mọi CI**, vì tốc độ CI, cache và dataset thay đổi. Dùng cảnh báo hồi quy, số lượng dữ liệu được quét, benchmark có điều kiện và p95/p99 trên môi trường hiệu năng ổn định.

### 5.2. Unique compound index cho khóa nghiệp vụ

~~~javascript
db.orders.createIndex(
  {tenantId: 1, externalReference: 1},
  {unique: true, name: "ux_tenant_external_ref"}
);
~~~

Kịch bản phải kiểm thử:

1. Chèn **(T1, R1)** thành công, chèn lại **(T1, R1)** dưới một document khác phải bị từ chối.
2. Chèn **(T2, R1)** được phép nếu uniqueness chỉ nằm trong mỗi tenant.
3. Thử **externalReference** bị thiếu/null, chuỗi rỗng, khác chữ hoa/thường và Unicode theo quy tắc nghiệp vụ đã chọn.
4. Chạy hai writer chèn đồng thời cùng cặp khóa; kỳ vọng **đúng một** ghi được cam kết.
5. Nếu dữ liệu cũ đã có trùng, thử xây unique index và xác nhận migration phát hiện xung đột, không mặc định tạo index thành công.

MongoDB mặc định có quy tắc so sánh phù hợp với **collation** của index; muốn xem email khác hoa/thường là một giá trị thì cần chính sách chuẩn hóa và/hoặc collation phù hợp. Với compound unique index, cách xử lý null/missing có những đặc điểm cần kiểm tra theo đúng schema. Không coi unique index là ràng buộc “mọi field đều bắt buộc có giá trị”. **Partial unique index** có thể giới hạn nhóm document chịu ràng buộc; test phải bao gồm cả document trong và ngoài filter.

Trong replica set hoặc sharded collection, cần kiểm tra unique-index restrictions và quy tắc shard key của phiên bản MongoDB được dùng; test local standalone không chứng minh được tất cả đặc tính khi phân mảnh.

### 5.3. Java/JUnit 5: test thực với MongoDB

Ví dụ sau giả định runner đã cung cấp **MONGO_TEST_URI** trỏ đến MongoDB thử nghiệm và đã có MongoDB Java synchronous driver cùng JUnit Jupiter. Mỗi test tạo database tạm riêng; test này **không hướng đến database sản xuất**.

~~~java
import com.mongodb.MongoWriteException;
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import com.mongodb.client.model.IndexOptions;
import com.mongodb.client.model.Indexes;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.BeforeAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;

import java.util.Objects;
import java.util.UUID;

import static org.junit.jupiter.api.Assertions.*;

class MongoOrderConstraintIT {
    private static MongoClient client;
    private MongoDatabase db;
    private MongoCollection<Document> orders;

    @BeforeAll
    static void connect() {
        String uri = Objects.requireNonNull(
            System.getenv("MONGO_TEST_URI"),
            "Set MONGO_TEST_URI for the integration-test MongoDB"
        );
        client = MongoClients.create(uri);
    }

    @BeforeEach
    void createFixture() {
        String name = "it_orders_" + UUID.randomUUID().toString()
            .replace("-", "");
        db = client.getDatabase(name);
        orders = db.getCollection("orders");
        orders.createIndex(
            Indexes.compoundIndex(
                Indexes.ascending("tenantId"),
                Indexes.ascending("externalReference")),
            new IndexOptions().unique(true)
        );
    }

    @AfterEach
    void clearFixture() {
        db.drop();
    }

    @AfterAll
    static void close() {
        client.close();
    }

    @Test
    void uniqueWithinTenantButNotAcrossTenants() {
        orders.insertOne(new Document("_id", "order-a")
            .append("tenantId", "t1")
            .append("externalReference", "ref-9"));

        MongoWriteException duplicate = assertThrows(
            MongoWriteException.class,
            () -> orders.insertOne(new Document("_id", "order-b")
                .append("tenantId", "t1")
                .append("externalReference", "ref-9"))
        );
        assertEquals(11000, duplicate.getError().getCode());

        // Khác tenant: vẫn hợp lệ theo ràng buộc đã định.
        orders.insertOne(new Document("_id", "order-c")
            .append("tenantId", "t2")
            .append("externalReference", "ref-9"));
        assertEquals(2, orders.countDocuments());
    }

    @Test
    void versionMismatchMustNotOverwriteCommittedState() {
        orders.insertOne(new Document("_id", "order-x")
            .append("status", "NEW")
            .append("version", 0L));

        UpdateResult first = orders.updateOne(
            Filters.and(
                Filters.eq("_id", "order-x"),
                Filters.eq("status", "NEW"),
                Filters.eq("version", 0L)),
            Updates.combine(
                Updates.set("status", "PAID"),
                Updates.inc("version", 1L))
        );
        assertEquals(1, first.getModifiedCount());

        UpdateResult stale = orders.updateOne(
            Filters.and(
                Filters.eq("_id", "order-x"),
                Filters.eq("status", "NEW"),
                Filters.eq("version", 0L)),
            Updates.combine(
                Updates.set("status", "CANCELLED"),
                Updates.inc("version", 1L))
        );
        assertEquals(0, stale.getMatchedCount());

        Document persisted = orders.find(
            Filters.eq("_id", "order-x")).first();
        assertNotNull(persisted);
        assertEquals("PAID", persisted.getString("status"));
        assertEquals(1L, persisted.getLong("version"));
    }
}
~~~

Trong test unique, phải bắt lỗi đúng loại và mã **11000** khi dùng MongoDB Java Driver đồng bộ; không coi lỗi kết nối hoặc timeout là bằng chứng ràng buộc hoạt động. Với concurrency test, tạo ít nhất hai client/luồng thực hiện đồng thời, rồi **đọc lại database** để xác nhận tối đa một thay đổi. Việc sử dụng cùng một client MongoDB giữa các luồng là hợp lệ; cơ chế connection pool của driver xử lý truy cập đồng thời.

**Lưu ý độ bền vững:** test này kiểm tra semantics của unique index và conditional update, chưa chứng minh một lần ghi được ACK vẫn tồn tại qua failover. Yêu cầu đó cần thêm cấu hình **write concern**, replica set và kiểm thử sự cố riêng.

### 5.4. Test cạnh tranh hai phép chuyển trạng thái

Phép cập nhật điều kiện nêu trên là **optimistic concurrency control (OCC)**: đưa expected version vào filter và tăng version cùng thay đổi trạng thái trong một atomic document update. Test đồng thời nên dùng một hàng rào bắt đầu:

~~~java
// Pseudocode JUnit: repo.transition(id, expectedVersion, nextStatus)
// trả true khi modifiedCount == 1, false khi không khớp.
ExecutorService executor = Executors.newFixedThreadPool(2);
CountDownLatch ready = new CountDownLatch(2);
CountDownLatch fire = new CountDownLatch(1);

Callable<Boolean> pay = () -> {
    ready.countDown();
    fire.await();
    return repo.transition("order-x", 0L, "PAID");
};
Callable<Boolean> cancel = () -> {
    ready.countDown();
    fire.await();
    return repo.transition("order-x", 0L, "CANCELLED");
};

try {
    Future<Boolean> f1 = executor.submit(pay);
    Future<Boolean> f2 = executor.submit(cancel);
    assertTrue(ready.await(5, TimeUnit.SECONDS));
    fire.countDown();
    int successes = (f1.get(5, TimeUnit.SECONDS) ? 1 : 0)
                  + (f2.get(5, TimeUnit.SECONDS) ? 1 : 0);
    assertEquals(1, successes);
    assertEquals(1L, repo.readVersion("order-x"));
} finally {
    fire.countDown();
    executor.shutdownNow();
}
~~~

Pseudocode đã lược phần khai báo fixture/import và cách triển khai repository. Hàng rào tăng xác suất đụng độ thật, nhưng **không tự chứng minh hai lời gọi tới server đồng thời đúng một thời điểm**. Hãy chạy nhiều vòng với scheduler/độ trễ khác nhau và, khi cần, dùng nhiều tiến trình ứng dụng để phát hiện race giữa các instance. Assertion quan trọng là hậu điều kiện ở datastore, không phải thứ tự log.

## 6. Redis: kiểm thử uniqueness trên key và ghi nguyên tử

Redis không có ràng buộc unique tổng quát kiểu bảng quan hệ cho mọi thuộc tính. Tuy nhiên, thao tác **SET với NX** cho phép ghi một key nếu key chưa tồn tại, nguyên tử trong phạm vi Redis instance/cluster đang xử lý key đó.

~~~text
SET idempotency:request-123 accepted NX EX 86400
~~~

Kết quả thành công nghĩa là lệnh thực sự tạo key; kết quả không tạo key nghĩa là key đã tồn tại tại thời điểm lệnh thực thi. **EX 86400** chỉ là TTL minh họa (giây), cần chọn theo vòng đời retry. Khi key hết hạn hoặc bị evict, cơ chế này không còn chặn trùng: nếu tác động nghiệp vụ phải duy nhất vĩnh viễn, Redis TTL không thể thay ràng buộc bền vững trong nguồn sự thật.

### 6.1. Những test cần có cho SET NX

- Hai client cùng SET NX một key: tại thời điểm hệ thống hoạt động bình thường chỉ một lệnh được áp dụng.
- SET key đã tồn tại không được ghi đè; thử lại với cùng payload và payload khác để xác nhận policy idempotency.
- Sau TTL, key có thể được tạo lại: test phải đánh giá hành vi này có phù hợp nghiệp vụ không.
- Thử eviction, restart, persistence và failover phù hợp cấu hình Redis; **thành công ở SET NX không tự bảo đảm ghi không mất sau mọi sự cố**.
- Với Redis Cluster, kiểm tra key mapping/slot, đặc biệt nếu một thao tác cần tác động lên nhiều key.

### 6.2. Ghi có điều kiện trên nhiều key bằng Lua

Nếu một ứng dụng Redis cần kiểm tra tồn kho và ghi dấu request trong cùng đơn vị atomic, có thể dùng Lua script chạy ở server:

~~~lua
-- KEYS[1]: stock:{sku-1}
-- KEYS[2]: request:{sku-1}:req-7
-- ARGV[1]: so luong nguyen duong
local qty = tonumber(ARGV[1])
if not qty or qty <= 0 or qty % 1 ~= 0 then
  return redis.error_reply("INVALID_QUANTITY")
end

if redis.call("EXISTS", KEYS[2]) == 1 then
  return 2 -- Da xu ly request truoc do
end

local available = tonumber(redis.call("GET", KEYS[1]) or "0")
if available < qty then
  return 0 -- Khong du ton kho
end

redis.call("DECRBY", KEYS[1], qty)
redis.call("SET", KEYS[2], "RESERVED")
return 1 -- Giu hang thanh cong
~~~

Các key trong ví dụ dùng cùng **hash tag {sku-1}** để có thể cùng hash slot trên Redis Cluster. Cần kiểm tra tính hợp lệ của dữ liệu stock (số nguyên, không bị thay đổi bởi client khác theo đường ngoài thiết kế), quy tắc lập key và giới hạn lượng dữ liệu request. Script Redis có tính nguyên tử đối với xen kẽ các command khác khi thực thi trên cùng Redis server, nhưng **không được hiểu là giao dịch durable với một database khác**; Redis script cũng không cung cấp rollback tổng quát nếu mã gây lỗi sau khi đã thay đổi dữ liệu. Cần kiểm tra kỹ trước khi chạy và kiểm soát mọi đường ghi khác.

Việc test phải bao phủ nhiều client gửi **cùng requestId** và **requestId khác nhau**, tồn kho bằng 0, số lượng âm/không hợp lệ, giới hạn nguyên, timeout, failover và eventual replay. Nếu Redis chỉ làm cache, chuyển bất biến trừ tồn kho bền vững về nguồn dữ liệu nghiệp vụ có bảo đảm phù hợp.

### 6.3. Chỉ mục trong Redis thường là mô hình dữ liệu tự xây

Redis core dựa trên truy cập key; các secondary index như ánh xạ email -> userId hoặc tập phần tử theo trạng thái thường được ứng dụng duy trì bằng key/set/sorted set, hoặc dựa vào module tìm kiếm nếu triển khai có hỗ trợ. Kiểm thử loại “index” này cần xác nhận cập nhật nguồn và index đồng bộ theo cơ chế thiết kế, không còn orphan key, không mất phần tử khi hai writer cập nhật, cũng như tác động của TTL/eviction.

Nếu hai key được sửa qua hai lệnh độc lập rồi ứng dụng chết ở giữa, kiểm thử phải nhìn thấy rủi ro lệch index. Cân nhắc MULTI/EXEC, WATCH hoặc Lua trong phạm vi được Redis hỗ trợ; trong Redis Cluster các key liên quan phải thỏa điều kiện cùng slot cho thao tác multi-key. Đừng giả định Redis có unique secondary index giống MongoDB/Neo4j.

## 7. Cassandra: kiểm thử partition key, index và LWT

### 7.1. Không nhầm index với unique constraint

Trong Cassandra, truy vấn hiệu quả thường được thiết kế xoay quanh **partition key**, clustering columns và workload đọc/ghi cụ thể. Secondary index (chẳng hạn **Storage-Attached Index - SAI** trong các phiên bản/môi trường có hỗ trợ) phục vụ truy vấn theo thuộc tính, **không tự biến thuộc tính đó thành duy nhất** trên toàn bảng.

Một truy vấn dùng partition key có thể đi tới đúng nhóm replica mà không cần secondary index. Khi kiểm thử phải xem câu CQL có phù hợp primary key và phân bố partition, tránh dùng **ALLOW FILTERING** như cách chữa cháy cho mô hình dữ liệu sai. Đo số partition tham gia, độ lớn partition, tombstone, độ trễ theo node, compaction và read/write timeout ở tải đại diện.

### 7.2. INSERT IF NOT EXISTS với Lightweight Transaction

Ví dụ một bảng theo requestId, trong đó mỗi requestId là partition key:

~~~sql
CREATE TABLE requests_by_id (
  request_id text PRIMARY KEY,
  payload_fingerprint text,
  result_status text
);

INSERT INTO requests_by_id (
  request_id, payload_fingerprint, result_status
) VALUES ('req-7', 'fingerprint-test', 'ACCEPTED')
IF NOT EXISTS;
~~~

Khi hai writer cùng ghi một **request_id**, chỉ một thao tác có thể được áp dụng ở mức bảo đảm LWT trong cùng phạm vi khóa; thao tác còn lại nhận kết quả **[applied] = false** hoặc thông tin tương đương từ driver. Dữ liệu bị từ chối cần được xử lý như xung đột/idempotency, không đơn giản là lỗi mạng.

Trong Java Driver 4.x, có thể quan sát kết quả bằng **ResultSet.wasApplied()** cho conditional statement:

~~~java
PreparedStatement insertOnce = session.prepare(
    "INSERT INTO requests_by_id " +
    "(request_id, payload_fingerprint, result_status) " +
    "VALUES (?, ?, ?) IF NOT EXISTS"
);

BoundStatement statement = insertOnce.bind(
    "req-7", "fingerprint-test", "ACCEPTED"
);
ResultSet result = session.execute(statement);
boolean applied = result.wasApplied();
// applied == false: kiểm tra bản ghi đã tồn tại để quyết định
// trả kết quả idempotent hay báo requestId bị tái sử dụng sai payload.
~~~

Với **optimistic locking**, dùng version/cột trạng thái và LWT:

~~~sql
UPDATE inventory_by_sku
SET available = 9, version = 8
WHERE sku = 'sku-1'
IF version = 7;
~~~

Đây chỉ là ví dụ một lần ghi. Ứng dụng phải **đọc giá trị hiện tại**, tính số lượng mới với điều kiện không âm và dùng expected version; nếu điều kiện không khớp phải đọc lại và quyết định retry có giới hạn hoặc báo xung đột. Không coi câu SELECT thông thường rồi UPDATE không điều kiện là CAS.

LWT có chi phí trao đổi giữa replica và ràng buộc theo partition; **không sử dụng LWT như transaction đa bảng/đa partition tổng quát**, cũng không kỳ vọng uniqueness của một thuộc tính không phải partition key nếu các bản ghi xung đột bị phân tán trên nhiều partition không cùng phối hợp. Với yêu cầu uniqueness toàn hệ thống, có thể thiết kế bảng claim riêng được khóa bằng chính giá trị cần duy nhất, nhưng phải xử lý cẩn thận đồng bộ claim với dữ liệu nghiệp vụ, rollback/bù trừ và lỗi giữa các bước.

### 7.3. Tập test Cassandra quan trọng

| Ca thử | Kết quả cần kiểm chứng |
| --- | --- |
| Hai INSERT IF NOT EXISTS cùng partition key | Đúng một ghi applied; bản ghi cuối nhất quán |
| Hai conditional UPDATE cùng expected version | Tối đa một ghi applied; không lost update |
| Retry khi kết quả LWT bị timeout | Đọc lại quyết định đã được commit; không mặc định timeout = chưa ghi |
| Khác partition nhưng trùng thuộc tính nghiệp vụ | Không mặc định có uniqueness ngoài khóa đã thiết kế |
| Dữ liệu dồn vào một partition cực lớn | Truy vấn, compaction, latency không vượt ngưỡng hiệu năng đã định |
| Một replica chậm, topology gặp lỗi | Kết quả phù hợp consistency/serial consistency đã cấu hình |

Test LWT phải chạy với **replication factor, consistency level và serial consistency** phản ánh môi trường dùng thật. Nếu dùng TTL hay batch, thêm test cho tombstone và độ lớn partition; việc query trả đúng 10 hàng trong dataset nhỏ không chứng minh nó sẽ hiệu quả ở hàng triệu hàng.

## 8. Neo4j: kiểm thử uniqueness constraint và transaction graph

### 8.1. Unique constraint cho node properties

Ví dụ khóa nghiệp vụ của Order duy nhất theo **tenantId** và **externalReference**:

~~~cypher
CREATE CONSTRAINT order_external_ref_unique IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.externalReference) IS UNIQUE;
~~~

Constraint uniqueness phù hợp sẽ ngăn hai node cùng label mang cùng tổ hợp các giá trị **khi các thuộc tính liên quan hiện diện**. Nếu cần bắt buộc có property, phải kiểm tra cơ chế property existence/key constraint và edition/version đang chạy; uniqueness đơn thuần không tương đương bắt buộc mọi node có đủ thuộc tính.

Kiểm thử:

- Tạo Order với **(T1, R1)** thành công; tạo node thứ hai mang đúng cặp giá trị phải thất bại với lỗi constraint của driver.
- Tạo **(T2, R1)** phải hợp lệ theo phạm vi tenant.
- Thử node thiếu một property, null/missing và biến thể chữ hoa/thường theo chuẩn hóa nghiệp vụ.
- Hai session/transaction cùng CREATE đúng cặp khóa; chỉ một transaction được cam kết.
- Khi triển khai trên graph đã có dữ liệu, xác minh tạo constraint thất bại có thể phát hiện dữ liệu trùng; cần xử lý migration trước khi áp dụng.

**MERGE không tự thay thế unique constraint.** Với các transaction đồng thời, MERGE cần ràng buộc dữ liệu phù hợp để bảo đảm không tạo trùng; tránh coi “MERGE chạy được trong một test tuần tự” là bằng chứng chống race condition. Cần chú ý điều kiện match của MERGE: nếu đưa cả những thuộc tính thay đổi được vào cùng pattern, kết quả có thể không như mong đợi.

### 8.2. Conditional update trong graph

Ví dụ Cypher thể hiện ý định optimistic locking:

~~~cypher
MATCH (o:Order {id: $id})
WHERE o.status = 'NEW' AND o.version = $expectedVersion
SET o.status = $nextStatus,
    o.version = o.version + 1
RETURN o.id AS id, o.version AS version;
~~~

Nếu không trả hàng, có thể vì node không tồn tại, status sai hoặc version đã thay đổi. **Không được khẳng định rằng mọi kiểu MATCH/WHERE/SET đều là CAS tuyến tính hóa trong mọi cuộc đua**, vì điểm khóa và hành vi transaction phải được kiểm chứng với kế hoạch thực thi, phiên bản Neo4j và mức cô lập. Với bất biến nghiêm ngặt khi có cạnh tranh cao, cần mô hình thao tác/khóa phù hợp được chứng minh bằng test cùng lúc nhiều transaction, hoặc giải pháp có bảo đảm nguyên tử rõ ràng.

Neo4j hỗ trợ transaction; khi dùng Java Driver, Driver thường được chia sẻ, còn Session/transaction có vòng đời ngắn. Managed transaction có thể thực hiện lại callback khi gặp lỗi tạm thời; không đặt việc gửi email hoặc charge tiền không idempotent trong callback rồi mặc định callback chỉ chạy một lần.

### 8.3. Kiểm thử hiệu quả truy vấn graph

Một truy vấn tìm Order từ khóa định danh có thể phù hợp với index/constraint, còn truy vấn duyệt hàng nghìn quan hệ có thể bùng số bản ghi trung gian. Sử dụng **EXPLAIN/PROFILE** với dữ liệu thử nghiệm để xem điểm bắt đầu, thao tác tìm index, số hàng sau từng bước, expand/traversal và số quan hệ tham gia.

Không áp dụng quy tắc “mọi PROFILE phải có NodeIndexSeek” cho mọi truy vấn. Kiểm tra query shape, kích thước dữ liệu, các node có degree cao, phân trang và kết quả đúng. Trong phiên bản mới, tên operator có thể thay đổi; test cần tập trung vào đặc tính được yêu cầu và bằng chứng hiệu năng thay vì snapshot nguyên văn execution plan.

## 9. Mẫu thử cạnh tranh, lỗi và tính lặp lại

### 9.1. Concurrency test phải xác minh hậu điều kiện

Giả sử tồn kho còn **1** và có **100 request giữ hàng** đến từ các instance khác nhau. Bất biến:

~~~text
initialAvailable = 1
successfulReservations <= 1
finalAvailable >= 0
initialAvailable = finalAvailable + committedReservations
~~~

Chạy đồng thời bằng barrier giúp mở rộng vùng race. Sau đó kiểm tra **trực tiếp dữ liệu đã commit**: chỉ một requestId có trạng thái thành công, tồn kho không âm và mọi request thất bại có mã/ý nghĩa phù hợp. Không chỉ đếm số HTTP 200 vì có thể xảy ra timeout khi database đã commit hoặc xử lý lặp.

Khi kiểm thử retry, cùng requestId phải trả về cùng kết quả nghiệp vụ, hoặc trạng thái “đang xử lý” rõ ràng theo hợp đồng; requestId đi cùng payload khác cần được từ chối nếu hệ thống coi đây là xung đột. Có thể phải lưu một bản ghi idempotency **cùng giao dịch với hiệu ứng nghiệp vụ** trong nguồn có bảo đảm phù hợp.

### 9.2. Test mất phản hồi sau khi ghi

~~~text
Java client       Datastore
    |                |
    |---- write ---->|
    |                | commit thành công
    |      X <-------| phản hồi bị mất
    | timeout        |
    |---- retry ---->|
    |                |
~~~

Khi client timeout, **không thể chỉ từ timeout suy ra bản ghi chưa được ghi**. Một thử nghiệm có giá trị cần chủ động tạo tình huống mất phản hồi sau commit hoặc tương đương, đọc lại trạng thái đã cam kết, rồi retry. Test thành công khi retry **không tạo hiệu ứng thứ hai** và ứng dụng trả quyết định nhất quán với hợp đồng idempotency.

### 9.3. Không lẫn lộn uniqueness với durability

MongoDB unique index, Redis SET NX, Cassandra LWT hay Neo4j uniqueness constraint xử lý **phạm vi bất biến cụ thể tại thời điểm áp dụng**. Việc một ghi được chấp nhận không tự bảo đảm dữ liệu sống sót qua mọi node restart hoặc failover. Muốn khẳng định độ bền cần thử với cơ chế persistence, replication, write concern/consistency và chính sách khôi phục thực tế.

### 9.4. Ma trận đối chiếu theo datastore

| Bài toán | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Đọc nhanh theo điều kiện | Index/compound index và explain | Key lookup, secondary index tự thiết kế hoặc module | Primary key/partition và index nếu phù hợp | Index/constraint và PROFILE |
| Chặn trùng khóa nghiệp vụ | Unique index, kể cả compound/partial | SET NX cho chính key; giới hạn TTL/durability | LWT trên partition key được thiết kế | Unique constraint trên node properties |
| Optimistic concurrency | Atomic update với filter version | WATCH/MULTI hoặc Lua trên phạm vi key hỗ trợ | LWT IF condition | Transaction + điều kiện/khóa thích hợp, phải test tranh chấp |
| Dấu hiệu xung đột | Duplicate key code 11000, matchedCount = 0 | NX không áp dụng hoặc script trả mã không thành công | wasApplied() = false | Constraint error hoặc không có row được cập nhật |
| Lỗi cần thử thêm | Retry write, failover, sharded unique constraints | TTL, eviction, persistence, Redis Cluster | Replica timeout, serial consistency, hot partition | Transaction retry, lock contention, cluster |

## 10. Kiểm thử hiệu năng và hồi quy chỉ mục

### 10.1. Dữ liệu thử phải phản ánh workload

Chèn **vài chục bản ghi** rồi thấy truy vấn nhanh không chứng minh index tốt. Cần dữ liệu đủ lớn để planner có lựa chọn đáng kể, tenant có quy mô khác nhau, timestamp gần nhau, trạng thái hiếm/phổ biến, key nóng và nhiều cập nhật đồng thời. Ghi số lượng bản ghi, phân bố key và cấu hình engine làm bằng chứng cho báo cáo.

**MongoDB:** quan sát **keys examined**, **docs examined**, nReturned, thời gian chạy và explain. **Neo4j:** quan sát operator, db hits, rows, expand và index usage. **Cassandra:** xem số partition, tombstones, read/write latency, tracing ở phạm vi test. **Redis:** đo latency của thao tác trên key thật, số phần tử trong set/sorted set, bộ nhớ và chi phí cập nhật secondary index tự xây.

### 10.2. Không chỉ tối ưu đọc

Thêm index có thể làm đọc nhanh hơn nhưng gây chi phí cập nhật index khi ghi, tiêu tốn bộ nhớ/đĩa và kéo dài migration. Vì vậy thử **cả workload đọc và ghi**, nhất là bulk import, thay đổi status liên tục, dữ liệu hot hoặc đồng thời tạo nhiều document/node.

Nếu unique constraint/index được tạo trên dataset sẵn có, kiểm tra tình huống duplicate tồn tại từ trước và cách migration phản hồi. Tránh xử lý lỗi bằng cách xóa dữ liệu trùng ngoài một kế hoạch nghiệp vụ đã được xác nhận.

### 10.3. Tiêu chí hiệu năng có thể đánh giá

Ví dụ đặt mục tiêu p95 endpoint đọc danh sách đơn **dưới 250 ms tại 200 RPS** trên môi trường test cố định, trong khi tỷ lệ lỗi dưới mục tiêu đã định và kết quả phân trang vẫn đúng. Dùng kết hợp:

- Test plan/index có kết quả hợp lý và cảnh báo hồi quy về lượng dữ liệu phải quét.
- Benchmark sau warm-up, đo nhiều lần với cùng dataset, tải và pool size.
- So sánh p50/p95/p99, throughput, CPU/memory, lượng dữ liệu đọc, contention và timeout.
- Phân tích workload sau khi thêm index, không chỉ một truy vấn điển hình thuận lợi.

Những số **250 ms / 200 RPS** chỉ minh họa cách viết acceptance criteria, cần điều chỉnh theo SLO và hệ thống thực. Khi planner quyết định không dùng index ở dataset nhỏ, test không nên sai chỉ vì thiếu chuỗi operator cụ thể.

## 11. Kế hoạch thực hành tổng hợp

Xây dựng một dịch vụ Java có hai thao tác: **tạo đơn hàng** với khóa **(tenantId, externalReference)** và **chuyển trạng thái đơn** từ NEW sang PAID/CANCELLED theo expectedVersion.

**Bước 1 — Fixture và ràng buộc:** tạo dataset riêng. Với MongoDB/Neo4j, cấu hình unique constraint đúng khóa; với Cassandra, xác định partition key và conditional insert; với Redis, mô tả rõ SET NX giải quyết uniqueness của key trong cửa sổ retention nào. Seed cả key trùng, khác tenant và các giá trị null/missing theo schema.

**Bước 2 — Test tuần tự:** tạo một đơn, thử tạo lại cùng khóa, tạo ở tenant khác và xác minh trạng thái cuối. Thử conditional update với version đúng và version cũ; assert chỉ ghi đúng một lần.

**Bước 3 — Test đồng thời:** chạy ít nhất 50 yêu cầu tranh chấp trên cùng khóa nghiệp vụ, bắt đầu gần nhau. Dùng nhiều thread và, nếu có thể, nhiều instance. Đọc lại dữ liệu từ nguồn, kiểm tra không có duplicate hoặc lost update.

**Bước 4 — Test retry/failure:** tiêm timeout sau commit, gửi lại requestId; kiểm tra tác động chỉ xảy ra một lần. Nếu datastore cần mức bền cao, lặp lại với cấu hình replica và failover phù hợp.

**Bước 5 — Kiểm tra index/plan:** tạo bộ dữ liệu lớn với tenant có mức phân bố khác nhau; đo kết quả lọc/sort/pagination, kế hoạch truy vấn, examined/returned, p95 và chi phí ghi trước/sau khi thêm index.

**Bước 6 — Tài liệu hóa kết quả:** lưu mã test, cấu hình phiên bản, dataset, điều kiện tải, bằng chứng bất biến và những giới hạn chưa được kiểm chứng. Ghi rõ cái gì là test tích hợp, cái gì là benchmark và cái gì là fault test.

### Tiêu chí chấp nhận cho bài thực hành

| Nhóm | Kiểm tra bắt buộc | Điều kiện đạt |
| --- | --- | --- |
| Unique | Cùng khóa bị ghi trùng tuần tự và đồng thời | Tối đa một bản ghi thực sự cam kết trong phạm vi khóa |
| Phạm vi uniqueness | Cùng reference ở tenant khác | Không bị cấm nếu hợp đồng chỉ duy nhất theo tenant |
| Conditional write | Hai writer cùng expectedVersion | Tối đa một chuyển đổi thành công; trạng thái/version hợp lệ |
| Idempotency | Mất ACK và retry cùng requestId | Không nhân đôi hiệu ứng nghiệp vụ |
| Index | Query trên dataset đại diện | Kết quả đúng; plan/tài nguyên hợp lý và không suy giảm vượt ngưỡng |
| Fault handling | Timeout, node failover theo cấu hình test | Xử lý kết quả không chắc chắn và đọc lại đúng hợp đồng |
| Phạm vi test | Engine/driver/topology được ghi lại | Người khác có thể tái chạy và diễn giải kết quả |

## 12. Những sai lầm thường gặp

**Chỉ viết unit test dùng mock:** mock chứng minh mã gọi repository theo mong đợi, không chứng minh unique index, LWT hoặc cơ chế locking của database hoạt động đúng.

**Kiểm tra “đã tồn tại chưa?” rồi INSERT:** tạo cửa sổ race giữa hai bước. Ràng buộc và thao tác có điều kiện phải được áp dụng ở datastore.

**Dùng một khóa unique sai phạm vi:** ví dụ unique email toàn hệ thống khi nghiệp vụ chỉ duy nhất theo tenant, hoặc ngược lại. Test phải mô tả chính xác phạm vi khóa.

**Giả định tất cả null, missing, case và collation đều giống nhau:** mỗi datastore có quy tắc riêng; chuẩn hóa và điều kiện bắt buộc nhập phải được kiểm thử.

**Thấy exception là kết luận test đã qua:** timeout, lỗi mạng hoặc lỗi quyền tạo index không chứng minh một ràng buộc unique hoạt động. Assert loại lỗi, mã lỗi và dữ liệu cuối.

**Retry vô hạn sau một lần timeout:** server có thể đã commit. Kiểm tra requestId, kết quả đã lưu và giới hạn retry.

**Đánh giá index bằng một lần chạy trên 10 bản ghi:** thời gian thấp hoặc planner quét toàn bảng trong fixture nhỏ không phải bằng chứng workload sản xuất tốt hay xấu.

**Dùng Redis TTL làm ràng buộc duy nhất dài hạn:** khi key hết hạn hoặc bị loại bỏ, hành vi không còn được bảo vệ.

**Coi Cassandra secondary index là unique constraint:** cần LWT trên khóa phù hợp và thiết kế xử lý xung đột; index phục vụ truy vấn không tự áp đặt uniqueness.

**Coi Neo4j MERGE tự bảo đảm không trùng ở mọi cuộc đua:** cần uniqueness constraint, transaction và kiểm thử đồng thời phù hợp.

## 13. Câu hỏi tự kiểm tra

1. Vì sao một query trả đúng dữ liệu với 20 bản ghi không đủ chứng minh chỉ mục hợp lý khi bảng có 20 triệu bản ghi?
2. Nếu hai Java instance đều thấy chưa có tài khoản với cùng email, cơ chế nào phải bảo vệ uniqueness ở MongoDB hoặc Neo4j?
3. Vì sao uniqueness cần được kiểm thử trên **(tenantId, externalReference)** thay vì chỉ trên externalReference?
4. Khi MongoDB conditional update trả **matchedCount = 0**, cần phân biệt những nguyên nhân nào trước khi retry?
5. Khi Redis SET NX có TTL, điều gì xảy ra sau khi TTL kết thúc hoặc khi dữ liệu bị eviction? Redis replication có thay thế hợp đồng lưu bền không?
6. Vì sao **Cassandra LWT IF NOT EXISTS** trên partition key không bảo vệ uniqueness của một cột bất kỳ trải trên nhiều partition?
7. Khi Neo4j trả lỗi unique constraint, vì sao test vẫn cần đọc lại trạng thái và xem xét transaction retry?
8. Trong fault test, vì sao timeout sau ghi không chứng minh transaction đã rollback?
9. Bên cạnh p95 đọc, cần đo những gì khi thêm một index mới vào workload ghi nhiều?
10. Làm thế nào để test phân biệt lỗi vi phạm bất biến với lỗi hạ tầng khiến kết quả tạm thời không xác định?

## 14. Kết luận thực hành

Kiểm thử **chỉ mục** xác minh hiệu năng của đường truy cập dưới dữ liệu đủ đại diện; kiểm thử **ràng buộc duy nhất** xác minh khóa nghiệp vụ không thể bị ghi trùng trong phạm vi đã định; kiểm thử **ghi có điều kiện** xác minh trạng thái chỉ chuyển đổi khi điều kiện còn đúng. Ba nhóm phải được phối hợp với **concurrency, retry, fault injection và kiểm tra hậu điều kiện** để có bằng chứng tin cậy.

Trong ứng dụng Java dùng MongoDB, Redis, Cassandra và Neo4j, không có một câu lệnh hay cơ chế duy nhất thay thế cho mọi yêu cầu. Hãy xác định rõ bất biến, chọn primitive phù hợp với datastore, chạy test trên engine thật và đo tác động đến latency, throughput, consistency và độ bền. Mục tiêu cuối cùng là **một hệ thống vừa tìm dữ liệu hiệu quả, vừa không tạo trùng và không ghi sai khi nhiều người dùng hoặc sự cố cùng xuất hiện**.
