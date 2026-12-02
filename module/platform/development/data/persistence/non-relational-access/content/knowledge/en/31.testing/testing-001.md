# Kiểm thử đơn vị adapter mà không mô phỏng quá mức hành vi kho lưu trữ

## 1. Bài toán: test xanh nhưng dữ liệu production vẫn sai

Một ứng dụng Java dùng MongoDB làm nguồn lưu Order, Redis để cache, Cassandra để ghi telemetry và Neo4j để truy vấn quan hệ. Đội phát triển kiểm thử adapter bằng Mockito. Trong unit test, mọi `find` đều trả document mong muốn, mọi `save` thành công, mọi `delete` xóa dữ liệu đúng như đã định nghĩa trong mock. Bộ kiểm thử có độ bao phủ dòng cao; tuy nhiên khi chạy thật, ứng dụng gặp những lỗi:

- MongoDB có duplicate key hoặc cập nhật `matchedCount=0`, nhưng mock luôn trả “đã cập nhật”.
- Redis value thật đã hết TTL, nhưng fake cache chỉ lưu `Map` không bao giờ hết hạn.
- Cassandra read không thấy write do consistency level và replication, nhưng fake luôn trả object vừa ghi.
- Neo4j `MERGE` không đáp ứng kỳ vọng uniqueness khi chưa có constraint, nhưng mock luôn trả duy nhất một node.
- Mất phản hồi mạng sau một write thành công làm ứng dụng retry, dẫn tới nhân đôi counter hoặc ghi đè revision mới.

Vấn đề **không phải dùng Mockito là sai**, mà là dùng mock để **tự quyết định kết quả của chính điều cần kiểm chứng**. Test như vậy có thể chứng minh một method gọi method khác, nhưng không chứng minh adapter làm việc đúng với kho lưu trữ.

Bài học thuộc chương **Kiểm thử** trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Module khảo sát ứng dụng Java truy cập NoSQL dạng document, key–value, wide-column và graph với MongoDB, Redis, Cassandra, Neo4j; đồng thời xem xét index, consistency, transaction, scale và lỗi. Mục tiêu bài là xây dựng một **chiến lược kiểm thử nhiều lớp**: unit test nhanh cho logic adapter có thể kiểm soát, contract/integration test với kho thật cho semantics của driver/server, và fault/observability tests cho những điều cần chứng minh trong điều kiện thất bại.

### 1.1. Mục tiêu học tập

Sau bài, bạn có thể:

1. Xác định **đơn vị trách nhiệm** của adapter và ranh giới giữa business port, adapter, driver và database.
2. Chọn khi nào dùng stub, fake, mock, spy và khi nào cần **real database**.
3. Unit test mapper/codec policy, query specification, key generation, validation, error classification và retry decision mà không giả lập toàn bộ DB.
4. Hiểu vì sao mock `MongoCollection`/`FindIterable`/`MongoCursor` quá chi tiết tạo test mong manh.
5. Viết contract/integration test dùng JUnit 5 và Testcontainers cho MongoDB; mở rộng phương pháp sang Redis, Cassandra, Neo4j.
6. Kiểm thử các kết quả khó: update không match, duplicate key, TTL, optimistic concurrency, tombstone, eventual consistency, transaction rollback, retry sau unknown outcome.
7. Tách test chạy nhanh hàng ngày khỏi test cần Docker/cluster nhưng không bỏ lỗ hổng hành vi.
8. Đánh giá chất lượng test bằng **bất biến nghiệp vụ và kết quả quan sát được**, không chỉ bằng coverage hay số lời gọi mock.

## 2. Adapter nằm ở đâu trong ứng dụng Java?

### 2.1. Sơ đồ phụ thuộc

~~~mermaid
flowchart LR
    API["REST / Message Handler"]
    DOM["Domain Service"]
    PORT["OrderRepository Port"]
    ADAPTER["MongoOrderRepository Adapter"]
    DRIVER["Mongo Java Driver"]
    DB[("MongoDB Server")]
    API --> DOM --> PORT
    ADAPTER -.->|"implements"| PORT
    ADAPTER --> DRIVER --> DB
~~~

**Port** mô tả năng lực mà domain cần, ví dụ `findById(tenantId, orderId)` hoặc `transitionIfVersionMatches(...)`. **Adapter** quyết định cách translate năng lực đó thành Mongo filters, Redis keys, CQL statements hoặc Cypher queries. **Driver** serialize/transport và **database** thực hiện lệnh với semantics thật.

Trong kiểm thử phải đặt câu hỏi: *điều nào nằm trong quyền kiểm soát của adapter, điều nào là hành vi của driver/database?*

### 2.2. Ba lớp test khác nhau

| Lớp | Mục tiêu | Thay thế thành phần nào? | Điều không được kết luận |
|---|---|---|---|
| **Unit test domain** | Business policy, trạng thái, orchestration | Repository **port** bằng stub/mock có chủ đích | Mongo/Cassandra/Redis query đúng |
| **Unit test adapter logic** | Mapping, query/filter construction, key codec, timeout/retry policy | Tách pure helpers; có thể stub dependency **ngoài** logic đang test | DB constraint, transaction, TTL hay replication thật |
| **Adapter integration/contract test** | Driver + adapter + DB server cùng thực hiện đúng hợp đồng | Dùng DB test thật hoặc tương thích được kiểm chứng | Production cluster luôn có cùng latency/topology/failover |

Thêm **system/fault test** cho multi-service consistency, Kafka/CDC, failover, network partitions hoặc data migration. Không phải mọi test nên khởi động cluster, nhưng những thuộc tính do database quyết định phải có **bằng chứng từ nơi thực thi thật**.

### 2.3. Đừng nhầm “test adapter” với “mock nguyên adapter”

Nếu cần kiểm thử service gọi repository:

~~~text
OrderService (subject under test)
    -> fake/stub OrderRepository port
~~~

Đó là **unit test service** hợp lệ, chưa phải test implementation của Mongo adapter.

Nếu cần kiểm thử adapter:

~~~text
MongoOrderRepository (subject under test)
    -> real Mongo Java Driver
    -> disposable MongoDB instance
~~~

Đó thường là **adapter integration test**. Có thể unit test mapper/filter helpers bên trong adapter, nhưng việc Mockito trả `first() = expectedDocument` không chứng minh câu Mongo filter thật lọc đúng tenant.

### 2.4. Một test tốt bắt đầu từ hành vi quan sát được

Kỳ vọng ít giá trị:

~~~text
verify(collection).find(any(Bson.class));
verify(cursor).close();
~~~

Kỳ vọng có giá trị hơn:

~~~text
Given:
  Orders T1/O-1 và T2/O-1 đã nằm trong DB test.

When:
  adapter.find(T1, O-1)

Then:
  Chỉ trả dữ liệu thuộc T1,
  đúng ID, đúng kiểu dữ liệu và missing/null semantics.
~~~

Kiểm tra `close` có thể hữu ích với resource ownership, nhưng nó không thay thế test **kết quả thực**. Một test có hàng chục `verify` vẫn có thể bỏ qua lỗi lọt dữ liệu chéo tenant.

## 3. Phân biệt mock, stub, fake, spy và database thật

### 3.1. Từ vựng thực hành

| Loại | Bản chất | Dùng hợp lý cho | Dễ bị lạm dụng khi |
|---|---|---|---|
| **Stub** | Trả kết quả định trước | Domain service với repository port | Dùng làm bằng chứng query DB |
| **Mock** | Ghi/kiểm tra interactions | Gọi side effect, retry policy, orchestration | Assert từng lời gọi nội bộ driver |
| **Fake** | Implementation đơn giản có trạng thái, ví dụ in-memory | Service test, mô phỏng contract nhỏ đã xác định | Giả làm database có unique/TTL/transaction/consistency |
| **Spy** | Bọc implementation để quan sát một phần | Xác minh một side effect đặc biệt | Trói test vào cấu trúc gọi nội bộ |
| **Real test DB** | Server DB thật trong môi trường tạm | Query/constraints/TTL/transactions/index/codec | Không đủ khi production topology khác hẳn |

Một `Map<String, Order>` có thể fake các thao tác `put/get` đơn giản để test business logic. Nhưng `Map` không tự mô phỏng Cassandra timestamp arbitration, Redis expiration, Mongo unique indexes, Neo4j Cypher `MERGE` hay network timeouts. Nếu fake ngày càng xây thêm “mini database”, chi phí bảo trì tăng trong khi độ chính xác vẫn không bảo đảm.

### 3.2. Bốn câu hỏi trước khi tạo mock

1. **Ai sở hữu hành vi này?** Nếu ứng dụng định nghĩa cách map BSON→domain, unit test được; nếu server định nghĩa index uniqueness, dùng DB thật.
2. **Test có tự cấu hình câu trả lời cần chứng minh không?** Nếu ta stub `updateOne` trả `modifiedCount=1` rồi assert service xem nó thành công, ta chỉ chứng minh branch handling.
3. **Mock có bị gắn chặt với API nội bộ không?** Chain `find→projection→sort→limit→iterator→hasNext→next` dễ gãy khi refactor vô hại.
4. **Lỗi production có thể xảy ra dù test này xanh không?** Nếu có, cần test bổ sung ở lớp phù hợp.

### 3.3. Quy tắc tránh “test double biết quá nhiều”

Một test double cho business port nên có hợp đồng **nhỏ và dễ hiểu**:

~~~java
public interface OrderRepository {
    java.util.Optional<OrderSnapshot> findById(
            String tenantId, String orderId);
}
~~~

Nó không cần giả lập các phương thức `find()`, `filters`, `CodecRegistry`, `MongoCursor`. Domain test có thể quyết định port trả present/empty/error theo kịch bản. Adapter test mới là nơi chứng minh cách MongoDB tạo ra kết quả ấy.

### 3.4. Dấu hiệu mock quá mức

Một adapter test dài 200 dòng chỉ để cấu hình `when(findIterable.projection(any())).thenReturn(findIterable)`, `when(sort(...)).thenReturn(...)`, `when(cursor.hasNext()).thenReturn(...)` có thể là dấu hiệu sai lớp.

Vấn đề:

- Chỉ mock một **protocol gọi hàm**, không mô phỏng server query evaluation.
- Mỗi refactor `first()` thành `iterator()` làm test thất bại dù API trả đúng dữ liệu.
- Dễ bỏ qua timeout/network errors, missing fields, collation, duplicate writes.
- Mock có thể cho phép kết quả **không thể xảy ra** trên server thật.
- Kết quả test bị nhầm là bằng chứng adapter đúng trên MongoDB/Redis/Neo4j.

Không cần cấm mock hoàn toàn. Chỉ cần biết một mock-based test **đã chứng minh gì**, và không dùng nó để thay test semantics của kho.

## 4. Chọn đúng test seam: trừu tượng hóa theo trách nhiệm, không theo mỗi method

### 4.1. Seam tốt: pure transformation

~~~text
Raw Mongo Document
    -> OrderDocumentMapper
    -> Domain OrderSummary
~~~

Mapper là logic ứng dụng sở hữu: field names, null behavior, decimal/date semantics, tenant/ID validation. Unit test bằng `Document` thật rất nhanh, không cần server.

### 4.2. Seam tốt: policy có dữ liệu đầu vào và đầu ra tường minh

~~~text
Driver error category / write result
    -> ErrorClassifier
    -> DOMAIN outcome
~~~

Ví dụ ánh xạ `duplicate key` thành `ALREADY_EXISTS` trong create operation, hoặc `matchedCount=0` thành `VERSION_CONFLICT` trong conditional update. Unit test có thể đưa một kết quả/exception có kiểu thật vào classifier, nhưng **integration test** phải xác nhận server thật tạo kết quả tương ứng.

### 4.3. Seam nguy hiểm: một “generic database” quá trừu tượng

Một interface như sau có vẻ dễ mock:

~~~java
interface GenericNoSql {
    Object execute(String language, Object command);
    boolean transactionSupported();
    Object scanAll();
}
~~~

Nhưng MongoDB BSON filter, Redis command, Cassandra CQL/partition/CL và Neo4j Cypher có semantics khác xa. Gộp vào generic API có thể che mất timeout, transaction scope, conditional writes và pagination. **Port nên diễn tả nhu cầu nghiệp vụ**, adapter cụ thể chịu trách nhiệm đặc điểm kho.

### 4.4. Test distribution thay vì mọi lớp đều 100% unit

Một danh mục tối thiểu:

~~~mermaid
flowchart TD
    REQUIRE["Hợp đồng OrderRepository"]
    UNIT["Unit: mapper / key codec / policies"]
    SERVICE["Unit: OrderService dùng port stub"]
    DB["Integration: adapter + real DB"]
    FAULT["Fault: timeout/retry/concurrency"]
    E2E["E2E: một luồng nghiệp vụ tiêu biểu"]
    REQUIRE --> UNIT
    REQUIRE --> SERVICE
    REQUIRE --> DB
    REQUIRE --> FAULT
    REQUIRE --> E2E
~~~

Số lượng test không quan trọng bằng **coverage của failure modes**. Unit nhanh để hỗ trợ refactor hằng ngày; integration gánh semantics của database; fault test bảo vệ recovery và isolation. Tất cả đều nên chạy định kỳ trong pipeline với thời gian/chi phí hợp lý.

## 5. Xây test case từ contract thay vì từ lệnh gọi driver

### 5.1. Contract của repository

Giả sử nghiệp vụ cần:

~~~java
public record OrderSummary(
        String tenantId,
        String orderId,
        String status,
        long totalMinor
) {}

public interface OrderReadPort {
    java.util.Optional<OrderSummary> findSummary(
            String tenantId, String orderId);
}
~~~

Hợp đồng:

- `tenantId` đến từ authenticated context, không tin dữ liệu client tự cấp quyền.
- `findSummary` chỉ trả entity thuộc tenant đó.
- Missing document trả `Optional.empty()`.
- Missing trường bắt buộc hoặc sai kiểu phải có **policy rõ**, không lặng lẽ gán `0` làm tổng tiền.
- `totalMinor` là số tiền đơn vị nhỏ, giữ nguyên integer precision.
- DB timeout/permission error phải truyền ra một error category đúng, **không được biến thành “not found”**.

Contract này dùng làm **test specification** cho bất kỳ adapter thực hiện port: MongoDB, Cassandra projection hoặc Redis read-through cache nếu đáp ứng semantics. Không yêu cầu chúng dùng cùng API.

### 5.2. Ma trận hành vi đầu tiên

| Input/điều kiện | Kết quả yêu cầu | Lớp test |
|---|---|---|
| ID hợp lệ, row đúng tenant | Domain summary đúng | Mapper unit + DB integration |
| Row không tồn tại | Empty, không lỗi giả | DB integration |
| Row cùng ID nhưng tenant khác | Không lộ row | DB integration + security test |
| `totalMinor` là long lớn | Không mất precision | Mapper unit + codec integration |
| Missing `status` bắt buộc | Reject/diagnostic theo policy | Mapper unit, malformed fixture integration |
| Backend timeout | Error category, không trả empty | Fault test/adapter error-mapping unit |
| Retry sau ack mất | Không nhân đôi side effects | Integration/fault test |
| Viết concurrent cùng version | Một winner hoặc conflict đúng | Multi-client integration |

**Đừng tạo mock return expected summary rồi coi như đã kiểm tra query tenant.** Test phải có một row chéo tenant **thực sự trong database** và dùng adapter thật để chứng minh filter.

## 6. Unit test mapper bằng BSON Document thật, không mock Document

### 6.1. Một mapper cố ý giữ contract chặt

Code Java 17, MongoDB Java Sync Driver. `OrderSummary` là record đã định nghĩa ở phần trước:

~~~java
import org.bson.Document;

public final class OrderDocumentMapper {
    public OrderSummary toSummary(Document document) {
        if (document == null) {
            throw new IllegalArgumentException("document required");
        }
        String tenantId = requiredString(document, "tenantId");
        String orderId = requiredString(document, "orderId");
        String status = requiredString(document, "status");

        Object rawTotal = document.get("totalMinor");
        if (!(rawTotal instanceof Long)
                && !(rawTotal instanceof Integer)) {
            throw new IllegalArgumentException(
                    "totalMinor must be an integer");
        }
        long total = ((Number) rawTotal).longValue();
        if (total < 0) {
            throw new IllegalArgumentException(
                    "totalMinor must not be negative");
        }
        return new OrderSummary(
                tenantId, orderId, status, total);
    }

    private static String requiredString(
            Document source, String key
    ) {
        Object value = source.get(key);
        if (!(value instanceof String text)
                || text.isBlank()) {
            throw new IllegalArgumentException(
                    "invalid required field: " + key);
        }
        return text;
    }
}
~~~

Mapper không gọi DB, không có async, network hay driver cursor. Dùng `Document` thật sẽ kiểm tra cách mapper xử lý **kiểu BSON đã decode thành Java value**; không cần Mockito để dựng một `Map.get(...)` giả.

### 6.2. JUnit 5: dữ liệu hợp lệ và sai kiểu

~~~java
import org.bson.Document;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OrderDocumentMapperTest {
    private final OrderDocumentMapper mapper =
            new OrderDocumentMapper();

    @Test
    void mapsValidOrderAndPreservesLongPrecision() {
        Document source = new Document("tenantId", "t1")
                .append("orderId", "O-108")
                .append("status", "PAID")
                .append("totalMinor", 9_007_199_254_740_993L);

        OrderSummary actual = mapper.toSummary(source);

        assertEquals("t1", actual.tenantId());
        assertEquals("O-108", actual.orderId());
        assertEquals("PAID", actual.status());
        assertEquals(9_007_199_254_740_993L,
                actual.totalMinor());
    }

    @Test
    void rejectsMissingStatusInsteadOfFabricatingValue() {
        Document source = new Document("tenantId", "t1")
                .append("orderId", "O-108")
                .append("totalMinor", 123L);

        assertThrows(IllegalArgumentException.class,
                () -> mapper.toSummary(source));
    }

    @Test
    void rejectsDecimalOrFloatingMoneyUnexpectedly() {
        Document source = new Document("tenantId", "t1")
                .append("orderId", "O-108")
                .append("status", "PAID")
                .append("totalMinor", 123.45d);

        assertThrows(IllegalArgumentException.class,
                () -> mapper.toSummary(source));
    }
}
~~~

Điểm cần nhớ: **bài test này kiểm tra policy mapping**, không kiểm tra MongoDB codec ở wire layer, custom codec registry, field projection hay kiểu trả về của một query thật. Những thứ đó sẽ được kiểm tra bằng integration test.

### 6.3. Unit test gì nữa ở mapper?

Hãy bổ sung cases cho `null`/missing, String rỗng, ID Unicode, number overflow, unknown enum values, timestamp timezone, `Decimal128` và Mongo `ObjectId` nếu domain hỗ trợ. Không dùng Mockito để mock các BSON types; dùng **objects thật** của thư viện. Nếu mapper có thể được mô tả như hàm `input → output/error`, test thường rất nhanh và đáng tin cậy.

## 7. Unit test thiết kế key, filter và query policy

### 7.1. Stable key là logic ứng dụng

Nếu destination `_id` kết hợp tenant và order, đừng nối mù `tenant + "|" + order` vì các thành phần có thể chứa `|`. Một encoding đơn giản dùng length-prefix:

~~~java
public final class OrderKeyCodec {
    public static String toMongoId(
            String tenantId, String orderId
    ) {
        if (tenantId == null || tenantId.isBlank()
                || orderId == null || orderId.isBlank()) {
            throw new IllegalArgumentException(
                    "tenantId and orderId required");
        }
        return tenantId.length() + ":" + tenantId + ":"
                + orderId;
    }
}
~~~

Với định dạng trên, prefix ghi số UTF-16 code units của tenant, rồi tenant và order; nó là **một định dạng ứng dụng** chứ không tự là codec chung với dịch vụ khác. Nếu muốn interoperable, cần specification về normalization, encoding và escaping. Khi dữ liệu lớn/Unicode, phải kiểm thử key không collision và versioning của codec, không chỉ test một giá trị ASCII.

### 7.2. Unit test key codec

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class OrderKeyCodecTest {
    @Test
    void tenantDelimitersDoNotCollide() {
        String first = OrderKeyCodec.toMongoId("t|1", "A");
        String second = OrderKeyCodec.toMongoId("t", "1|A");

        assertNotEquals(first, second);
    }

    @Test
    void rejectsBlankTenant() {
        assertThrows(IllegalArgumentException.class,
                () -> OrderKeyCodec.toMongoId(" ", "O-108"));
    }
}
~~~

Đó là unit test **đúng seam**. Nó không cần database. Nhưng nếu `_id` này được lưu trong Mongo, integration test vẫn cần xác minh truy vấn dùng cùng codec, unique key và tenant filter.

### 7.3. Có nên assert cấu trúc BSON filter?

Một helper tạo filter có thể unit test ở mức **biểu diễn BSON** để bắt lỗi thiếu tenant:

~~~java
import static com.mongodb.client.model.Filters.*;
import org.bson.conversions.Bson;

public final class OrderMongoFilter {
    public static Bson byTenantAndId(
            String tenantId, String orderId
    ) {
        return and(
                eq("tenantId", tenantId),
                eq("_id", OrderKeyCodec.toMongoId(
                        tenantId, orderId)));
    }
}
~~~

Có thể so field names/values bằng cách chuyển `Bson` thành `BsonDocument` với codec registry phù hợp. Nhưng test `toBsonDocument` chỉ chứng minh **filter builder chứa những predicates được kỳ vọng**, không chứng minh server thực thi collation, index/filter hoặc plan đúng. Để phát hiện lỗi tenant leakage trong một data store thực, cần integration test chứa cả hai tenants.

### 7.4. Đừng kiểm tra các chi tiết không thuộc contract

Những test kiểu:

~~~text
verify(findIterable).projection(...);
verify(findIterable).sort(...);
verify(findIterable).limit(50);
verify(findIterable).batchSize(100);
~~~

có giá trị khi chính sách limit/timeout là contract và không thể quan sát từ output khác. Nhưng nếu mục tiêu là “API trả tối đa 50 kết quả của đúng tenant”, integration test với 70 tài liệu thật có giá trị hơn vì nó chứng minh ứng dụng **thật sự giới hạn** số bản ghi.

## 8. Adapter MongoDB hoàn chỉnh: triển khai đủ nhỏ để kiểm chứng

### 8.1. Cài đặt theo một port rõ ràng

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Projections;
import org.bson.Document;

import java.util.Optional;

public final class MongoOrderReadAdapter
        implements OrderReadPort {

    private final MongoCollection<Document> orders;
    private final OrderDocumentMapper mapper;

    public MongoOrderReadAdapter(
            MongoCollection<Document> orders,
            OrderDocumentMapper mapper
    ) {
        this.orders = orders;
        this.mapper = mapper;
    }

    @Override
    public Optional<OrderSummary> findSummary(
            String tenantId, String orderId
    ) {
        var filter = OrderMongoFilter.byTenantAndId(
                tenantId, orderId);
        Document found = orders
                .find(filter)
                .projection(Projections.include(
                        "tenantId",
                        "orderId",
                        "status",
                        "totalMinor"))
                .first();

        return Optional.ofNullable(found)
                .map(mapper::toSummary);
    }
}
~~~

Điểm chủ động:

- Filter luôn chứa tenant, không chỉ `_id`.
- `_id` được encode bằng cùng key policy.
- Projection giới hạn fields; mapping kiểm tra required fields.
- `first()` trả null khi không tìm thấy → `Optional.empty()`.

**Không** catch mọi `RuntimeException` rồi trả empty. Lỗi quyền, network, codec hoặc server không có nghĩa “order không tồn tại”. Adapter thực có thể ánh xạ các trường hợp lỗi thành domain exceptions ở tầng được quy định; phải kiểm thử phân loại đó riêng.

### 8.2. Unit test không nên mock đủ cả một query chain

Với cài đặt này, việc dựng mock:

~~~java
// Chỉ minh họa anti-pattern, không phải test hoàn chỉnh.
when(collection.find(any())).thenReturn(findIterable);
when(findIterable.projection(any()))
        .thenReturn(findIterable);
when(findIterable.first()).thenReturn(
        new Document("status", "PAID") /* ... */);
~~~

chưa hề chạy Mongo query. Nó có thể giấu lỗi filter thiếu `tenantId`; `any()` sẽ cho phép bất kỳ filter nào. Nếu assert đúng output, chỉ xác nhận mapper nhận một object do **chính test dựng**.

**Giải pháp:** Unit test riêng `OrderKeyCodec`, `OrderDocumentMapper` và policy; dùng một integration test với MongoDB thật để kiểm chứng toàn adapter và driver mapping. Khi thay `first()` bằng cursor hợp lệ, test contract vẫn có thể giữ nguyên.

### 8.3. Test domain service dùng stub port vẫn đúng

Ví dụ domain service quyết định trạng thái hiển thị dựa trên repository:

~~~java
import java.util.Optional;

public final class OrderLookupService {
    private final OrderReadPort repository;

    public OrderLookupService(OrderReadPort repository) {
        this.repository = repository;
    }

    public String displayStatus(
            String tenantId, String orderId
    ) {
        return repository.findSummary(tenantId, orderId)
                .map(OrderSummary::status)
                .orElse("NOT_FOUND");
    }
}
~~~

Unit test:

~~~java
import org.junit.jupiter.api.Test;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;

class OrderLookupServiceTest {
    @Test
    void showsStatusFromRepositoryContract() {
        OrderReadPort stub = (tenant, id) ->
                Optional.of(new OrderSummary(
                        tenant, id, "PAID", 2500L));

        OrderLookupService service =
                new OrderLookupService(stub);

        assertEquals("PAID",
                service.displayStatus("t1", "O-108"));
    }

    @Test
    void returnsNotFoundOnlyForEmptyResult() {
        OrderReadPort stub = (tenant, id) ->
                Optional.empty();
        assertEquals(
                "NOT_FOUND",
                new OrderLookupService(stub)
                        .displayStatus("t1", "missing"));
    }
}
~~~

Hai test này chứng minh service dùng port đúng theo contract. Chúng **không được đặt tên hoặc báo cáo** là “Mongo adapter đã được kiểm thử”. Cần nêu chính xác test đang chứng minh điều gì để tránh cảm giác an toàn giả.

## 9. MongoDB integration test với Testcontainers

### 9.1. Vì sao real MongoDB?

Chỉ server thật mới thực thi bộ lọc, chọn index, áp unique constraints, kiểm tra transaction/write concern và trả driver results có semantics đúng. Một Testcontainers MongoDB instance cho phép chạy adapter qua **Mongo Java Driver thực** mà không đòi một DB dùng chung lâu dài.

Testcontainers thường cần Docker-compatible runtime. Container test không chạy trong môi trường không có runtime thích hợp; unit tests vẫn chạy được. Với CI, nên pin image/dependencies theo phiên bản đang vận hành và quản lý image provenance.

### 9.2. Ví dụ JUnit 5 Testcontainers

Ví dụ giả định các classes `OrderReadPort`, `OrderSummary`, `MongoOrderReadAdapter`, `OrderKeyCodec` và mapper ở phần trước đã có trong test project.

~~~java
import com.mongodb.client.MongoClient;
import com.mongodb.client.MongoClients;
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.MongoDBContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class MongoOrderReadAdapterIT {
    @Container
    static final MongoDBContainer mongo = new MongoDBContainer(
            DockerImageName.parse("mongo:7.0"));

    @Test
    void isolatesTenantsAndMapsActualMongoResults() {
        try (MongoClient client =
                     MongoClients.create(
                             mongo.getReplicaSetUrl())) {
            MongoCollection<Document> collection =
                    client.getDatabase("order_test")
                            .getCollection("orders");
            collection.deleteMany(new Document());

            collection.insertOne(order("t1", "O-108", "PAID"));
            collection.insertOne(order("t2", "O-108", "CANCELLED"));

            OrderReadPort repository =
                    new MongoOrderReadAdapter(
                            collection,
                            new OrderDocumentMapper());

            OrderSummary actual = repository
                    .findSummary("t1", "O-108")
                    .orElseThrow();

            assertEquals("t1", actual.tenantId());
            assertEquals("PAID", actual.status());
            assertEquals(255_000L, actual.totalMinor());
            assertTrue(repository
                    .findSummary("t3", "O-108").isEmpty());
        }
    }

    private static Document order(
            String tenant, String id, String status
    ) {
        return new Document(
                "_id", OrderKeyCodec.toMongoId(tenant, id))
                .append("tenantId", tenant)
                .append("orderId", id)
                .append("status", status)
                .append("totalMinor", 255_000L);
    }
}
~~~

Đây là **mẫu tích hợp**; cần cấu hình dependency Testcontainers/JUnit đúng version, runtime Docker và MongoDB image hợp lệ. Test fixture này xóa documents trong một **database test riêng**; tuyệt đối không gắn `collection.deleteMany(new Document())` vào production URI. Có thể dùng database name khác nhau cho mỗi test để hỗ trợ chạy song song và tránh shared-state flakiness.

### 9.3. Test này chứng minh điều gì?

Nó thực sự thử:

- Encode và query theo `_id` đúng schema.
- Tenant predicate được MongoDB đánh giá.
- Projection và Mongo driver deserialize fields sang `Document`.
- Mapper tạo domain DTO đúng.
- Trường hợp không tìm thấy trả empty.

Nó **chưa thử** failover replica set, index plan, production auth roles, large payload, network timeout hoặc consistency với read preference khác. Các yêu cầu ấy cần test tương ứng; không tuyên bố một Testcontainers happy-path đã bảo đảm mọi lỗi production.

### 9.4. Chọn MongoDB topology theo tính năng đang thử

Nếu test transaction/change streams, deployment phải là **replica set hoặc topology được hỗ trợ**. Ví dụ Testcontainers `MongoDBContainer` thường khởi động replica set phục vụ driver URI; cần xác minh cách setup theo phiên bản image/module. Nếu production chạy sharded cluster và bài toán phụ thuộc shard routing/retryable writes, một single-node test container chưa đủ: bổ sung staging/integration environment có topology đại diện.

Đừng cố giả lập sharding bằng một Map hay tạo “replica set simulator” trong unit test. Khi hành vi thuộc distributed server, mock không có cùng consensus/failover semantics.

## 10. Test lỗi ghi: matched count, duplicate key và optimistic concurrency

### 10.1. `matchedCount=0` không phải lỗi Java

Một conditional update:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Updates;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

public final class MongoOrderTransition {
    private final MongoCollection<Document> orders;

    public MongoOrderTransition(
            MongoCollection<Document> orders
    ) {
        this.orders = orders;
    }

    public boolean markPaidIfVersion(
            String tenantId,
            String orderId,
            long expectedVersion
    ) {
        UpdateResult result = orders.updateOne(
                Filters.and(
                        Filters.eq("_id",
                                OrderKeyCodec.toMongoId(
                                        tenantId, orderId)),
                        Filters.eq("tenantId", tenantId),
                        Filters.eq("status", "PENDING"),
                        Filters.eq("version", expectedVersion)),
                Updates.combine(
                        Updates.set("status", "PAID"),
                        Updates.set("version",
                                Math.addExact(expectedVersion, 1))));

        return result.getMatchedCount() == 1;
    }
}
~~~

Nếu một write không match vì version stale, MongoDB có thể trả một `UpdateResult` hợp lệ với matched count 0 mà **không ném exception**. Unit test có thể kiểm tra policy “count 0 → conflict”, nhưng phải có integration test chứng minh filter/atomic update thực sự ngăn stale writer.

### 10.2. Integration test tranh chấp phiên bản

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.bson.Document;
import org.junit.jupiter.api.Test;

// Chạy bên trong một MongoDB container fixture:
@Test
void staleWriterCannotTransitionSameOrderTwice() {
    var collection = mongoClient
            .getDatabase("order_test")
            .getCollection("orders");
    collection.deleteMany(new Document());
    collection.insertOne(
            new Document("_id",
                    OrderKeyCodec.toMongoId("t1", "O-108"))
                    .append("tenantId", "t1")
                    .append("status", "PENDING")
                    .append("version", 8L));

    var repository = new MongoOrderTransition(collection);
    assertTrue(repository.markPaidIfVersion(
            "t1", "O-108", 8L));
    assertFalse(repository.markPaidIfVersion(
            "t1", "O-108", 8L));

    Document stored = collection.find(
            new Document("_id",
                    OrderKeyCodec.toMongoId("t1", "O-108")))
            .first();
    assertNotNull(stored);
    assertEquals(9L, stored.getLong("version"));
    assertEquals("PAID", stored.getString("status"));
}
~~~

Đoạn test minh họa đặt trong class test đã có `mongoClient` do fixture quản lý, **không phải một file độc lập**. Hai lời gọi tuần tự chứng minh stale version bị từ chối, chưa kiểm tra race thực giữa hai threads. Bổ sung multi-client concurrency test với barrier nếu nguồn có khả năng nhiều writers.

### 10.3. Duplicate key phải được kiểm chứng bằng index thật

Giả sử ứng dụng dùng unique index `(tenantId, externalId)`. Unit test classifier khi nhận mã `11000` không chứng minh index đã được tạo đúng. Integration fixture cần:

~~~javascript
db.customers.createIndex(
  {tenantId: 1, externalId: 1},
  {unique: true, name: "uk_tenant_external"}
);
~~~

Sau đó thực sự ghi hai documents có cùng cặp business keys và kiểm tra server từ chối; thử cặp tương tự ở **tenant khác** vẫn được cho phép theo policy. Không chỉ assert `verify(indexCreator).createIndex(...)` rồi coi index đã tồn tại.

### 10.4. Transaction rollback cần server thật

Một mock trả exception ở lệnh thứ hai không chứng minh lệnh thứ nhất đã rollback. Test transaction phải thực hiện hai mutations **trong một transaction thực**, gây lỗi thứ hai, abort/exception và đọc lại trạng thái để xác nhận không commit sai. MongoDB, Neo4j và DynamoDB có transaction semantics/phạm vi khác nhau; Cassandra logged batch và Redis pipeline **không** đồng nghĩa ACID transaction. Không tái sử dụng một test fake “all-or-nothing” cho mọi kho.

## 11. Redis: fake Map được phép ở đâu, Redis thật cần ở đâu?

### 11.1. Một `Map` không thể định nghĩa lại Redis

Fake có thể triển khai:

~~~java
import java.util.Map;
import java.util.Optional;
import java.util.concurrent.ConcurrentHashMap;

public final class FakeOrderCache {
    private final Map<String, String> values =
            new ConcurrentHashMap<>();

    public void put(String key, String serialized) {
        values.put(key, serialized);
    }

    public Optional<String> get(String key) {
        return Optional.ofNullable(values.get(key));
    }

    public void invalidate(String key) {
        values.remove(key);
    }
}
~~~

Fake trên có ích khi **service cần cache hit/miss và muốn test fallback**. Nhưng nó không có TTL, expiration/eviction, Redis Cluster slots, Redis serialization protocol, network latency, connection failure, `WATCH/MULTI` hoặc Lua atomicity.

Nếu biến fake thành:

~~~text
Map + timestamp + scheduled expiry
    + transaction queue
    + cluster routing
    + Lua interpreter
    + Redis persistence/replication simulator
~~~

thì bạn đang xây một cơ sở dữ liệu giả khó kiểm chứng. Thay vào đó, giữ fake nhỏ cho service contract và dùng **Redis thật trong integration tests** cho những hành vi do Redis thực thi.

### 11.2. Unit test cache key, TTL policy và codec

Ba phần ứng dụng thường có thể unit test độc lập:

- **Key builder:** tenant+business ID encode, không collision, cùng namespace và version.
- **TTL selection policy:** loại dữ liệu nào có TTL 30 giây, loại nào không được cache.
- **Value codec:** domain object ⇄ bytes, schema version, null/missing và Unicode.

TTL policy có thể là pure function, ví dụ:

~~~java
import java.time.Duration;

public final class OrderCacheTtlPolicy {
    public Duration ttlFor(String status) {
        return switch (status) {
            case "PENDING" -> Duration.ofSeconds(10);
            case "PAID" -> Duration.ofMinutes(2);
            case "CANCELLED" -> Duration.ofSeconds(30);
            default -> throw new IllegalArgumentException(
                    "unsupported status");
        };
    }
}
~~~

Unit test xác minh `PENDING` trả `10s`, `PAID` trả `2m`, status lạ bị từ chối. **Không** kết luận Redis key thực sẽ hết hạn đúng theo policy chỉ từ unit test đó: adapter còn phải gọi đúng `SET EX/PX` hoặc command tương đương.

### 11.3. Redis integration test bằng Testcontainers + Lettuce

Ví dụ dùng Testcontainers `GenericContainer`, Lettuce và Awaitility. Nó chạy với một Redis container **test riêng**, không dùng shared production cache.

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import org.junit.jupiter.api.Test;
import org.testcontainers.containers.GenericContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;
import org.testcontainers.utility.DockerImageName;

import java.time.Duration;

import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;

@Testcontainers
class RedisExpirationIT {
    @Container
    static final GenericContainer<?> redis =
            new GenericContainer<>(
                    DockerImageName.parse("redis:7-alpine"))
                    .withExposedPorts(6379);

    @Test
    void valueExpiresOnTheRealServer() {
        String uri = "redis://" + redis.getHost() + ":"
                + redis.getMappedPort(6379);

        RedisClient client = RedisClient.create(uri);
        try {
            try (StatefulRedisConnection<String, String> connection =
                         client.connect()) {
                var commands = connection.sync();
                commands.setex("test:order:O-108", 2L, "PAID");

                assertEquals("PAID",
                        commands.get("test:order:O-108"));

                await().atMost(Duration.ofSeconds(8))
                        .untilAsserted(() ->
                                assertNull(commands.get(
                                        "test:order:O-108")));
            }
        } finally {
            client.shutdown();
        }
    }
}
~~~

Test sử dụng **eventual assertion** vì scheduling, OS và test load có thể làm thời điểm quan sát không chính xác từng mili-giây. Không dùng `Thread.sleep(2000)` rồi yêu cầu chính xác tuyệt đối khi TTL là 2 giây—đó là test dễ flake. Trong suite song song, dùng key prefix/generation riêng và cleanup theo test ownership.

### 11.4. Kiểm thử command semantics không được “Map giả” quyết định

Những trường hợp phải thử Redis thật khi liên quan tính đúng:

| Hành vi | Vì sao fake thường sai |
|---|---|
| `SET NX` khi nhiều clients tranh khóa | Atomicity của server và concurrency |
| `EXPIRE`/`TTL` sau write/update | Thời điểm expiration và lifecycle |
| `INCR` với value sai kiểu | Redis reply/type error, không giống Java parse |
| `WATCH/MULTI/EXEC` conflict | Transaction semantics, keys và concurrent writes |
| Pipeline nhiều commands | Error từng reply; pipeline không atomic |
| Lua script/Redis Function | Atomic execution và constraints đúng Redis |
| Cluster `CROSSSLOT` | Hash-slot routing và multi-key restrictions |
| Client disconnect sau `INCR` | Unknown outcome; retry có thể nhân đôi |
| Eviction/persistence | Cấu hình maxmemory/replication/AOF/RDB |

Không phải mọi tình huống cần chạy trên mỗi pull request; nhưng các bất biến phụ thuộc Redis server phải được kiểm thử trên Redis thực với cấu hình đủ đại diện.

### 11.5. Fake time khác Redis time

Ở unit test domain, dùng `Clock.fixed(...)` để kiểm tra logic “token còn hợp lệ đến 10:00” là hợp lý. Nhưng `Clock.fixed` trong Java **không điều khiển đồng hồ Redis server**. Đừng viết test dùng fake clock nhảy 30 phút rồi tuyên bố đã kiểm tra Redis TTL. Có thể dùng container Redis thật, TTL ngắn/test-friendly hoặc test clock/Redis command logic riêng theo lớp; không tráo kết luận.

## 12. Cassandra: fake collection không mô phỏng partition, CL và LWT

### 12.1. Bài toán của wide-column model

Adapter Cassandra thường phải lựa chọn:

- **Partition key** và clustering key đúng access pattern.
- Consistency level khi read/write, latency và availability trade-off.
- Prepared statements và type codecs.
- `INSERT/UPDATE`, TTL/tombstone semantics và timestamp reconciliation.
- Lightweight transaction (LWT) / conditional update nếu cần compare-and-set.
- Paging state, query size, large partitions và read-after-write expectations.

Một fake `Map<PartitionKey,Row>` trả kết quả như expected có thể tốt cho domain unit tests, nhưng không thể cho biết CQL thực truy vấn đúng partition hay `IF NOT EXISTS` được coordinator xử lý ra sao.

### 12.2. Unit test những gì thuộc ứng dụng?

Ví dụ key/bucket selection cho telemetry:

~~~java
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;

public final class TelemetryBucket {
    public static LocalDate dayBucket(Instant observedAt) {
        if (observedAt == null) {
            throw new IllegalArgumentException("time required");
        }
        return observedAt.atZone(
                ZoneOffset.UTC).toLocalDate();
    }
}
~~~

Unit test boundary ở `23:59:59Z` và `00:00:00Z` để chứng minh app chọn **UTC day bucket** đúng. Nhưng integration test vẫn phải xác minh prepared CQL thực ghi vào partition và đọc đúng, không quên tenant/device keys.

### 12.3. Kiểm thử CQL với Cassandra server thật

Giả sử schema:

~~~sql
CREATE TABLE IF NOT EXISTS telemetry_by_device_day (
    tenant_id text,
    device_id text,
    day_bucket date,
    observed_at timestamp,
    event_id text,
    value double,
    PRIMARY KEY (
        (tenant_id, device_id, day_bucket),
        observed_at,
        event_id
    )
) WITH CLUSTERING ORDER BY (
    observed_at DESC,
    event_id ASC
);
~~~

Contract test tối thiểu:

1. Ghi hai events cùng device+day, với thời điểm khác nhau.
2. Query theo **đầy đủ partition key** và giới hạn time range.
3. Kiểm tra descending clustering order do Cassandra thực thi.
4. Ghi event có `event_id` khác nhưng cùng timestamp, xác minh không vô tình overwrite.
5. Ghi ở ngày khác, không nhầm sang partition cũ.
6. Đọc với codec timestamp/date, không lệch ngày do timezone.

Một mock `ResultSet` có thể trả hai rows đúng thứ tự dù `PRIMARY KEY`/`CLUSTERING ORDER BY` thực bị viết sai. Integration test phải thực thi statement và đọc rows thật.

### 12.4. Conditional write và LWT

Giả sử bài toán cần “chỉ ghi event ID một lần”. CQL `IF NOT EXISTS` có semantics điều kiện theo Cassandra LWT, khác unconditional upsert. Ở Java Driver:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;

public final class CassandraConditionalInsert {
    private final CqlSession session;
    private final PreparedStatement insertOnce;

    public CassandraConditionalInsert(CqlSession session) {
        this.session = session;
        this.insertOnce = session.prepare("""
            INSERT INTO telemetry_by_device_day
                (tenant_id, device_id, day_bucket,
                 observed_at, event_id, value)
            VALUES (?, ?, ?, ?, ?, ?)
            IF NOT EXISTS
            """);
    }

    public boolean insertIfAbsent(
            String tenant,
            String device,
            java.time.LocalDate day,
            java.time.Instant timestamp,
            String eventId,
            double value
    ) {
        var result = session.execute(insertOnce.bind(
                tenant, device, day,
                timestamp, eventId, value));
        return result.wasApplied();
    }
}
~~~

Test thực cần ghi một row hai lần với cùng **toàn primary key**, kiểm tra lần đầu applied, lần hai not applied và state không bị biến đổi ngoài ý muốn. Với concurrent writers, dùng hai `CqlSession`/tasks hoặc chính sách phù hợp để thử race. Không dựng fake `wasApplied()` rồi suy rằng LWT đã loại trừ double insert.

### 12.5. Một Cassandra container không mô phỏng được CL phân tán

Một single-node Cassandra instance hữu ích cho syntax/schema/type codecs/LWT ở quy mô nhỏ, nhưng **không đủ** để kiểm chứng behavior khi replica unavailable với `QUORUM`, partition/network failure hoặc repair/compaction across nodes. Những test này cần multi-node topology hoặc staging fault tests, có guardrails để không phá dữ liệu production.

| Mục tiêu | Môi trường thích hợp |
|---|---|
Mapping Java ↔ CQL types | Unit + single-node integration |
Primary/clustering key query | Real Cassandra integration |
LWT conditional result | Real Cassandra, concurrency test |
| Driver paging state | Real Cassandra với nhiều pages |
| CL ONE/QUORUM dưới node failure | Multi-node test cluster |
| Tombstone/TTL compaction impact | Integration/staging phù hợp |
| Large partition throughput | Performance test workload thực |

**Không trộn correctness với performance:** một query chạy nhanh trên container có vài trăm rows chưa chứng minh partition 20 triệu rows sẽ đạt p99 production.

## 13. Neo4j: Cypher query semantics phải chạy với graph thật

### 13.1. Mock node/path có thể giấu lỗi truy vấn

Một traversal query có thể sai vì:

- Thiếu hướng của relationship, ví dụ `(a)-[:OWNS]->(b)` khác `(a)<-[:OWNS]-(b)`.
- Đọc nhầm tenant khi node IDs trùng giữa tenants.
- `OPTIONAL MATCH` và null/missing property không được map đúng.
- `MERGE` thiếu uniqueness constraints hoặc có race khi nhiều clients cùng tạo entity.
- Traversal có chu trình/large degree tạo duplicates hoặc quá nhiều paths.
- Transaction callback có thể được retry và phát side effect trùng.

Mock `Record`/`Node` trả dữ liệu do test cung cấp không thể chứng minh Cypher thực tìm quan hệ đúng hướng hay trả duplicate.

### 13.2. Test query tối thiểu

~~~cypher
CREATE (c:Customer {tenantId: 't1', id: 'C-1'})
CREATE (o:Order {tenantId: 't1', id: 'O-1'})
CREATE (c)-[:PLACED]->(o);

MATCH (c:Customer {tenantId: 't1', id: 'C-1'})
      -[:PLACED]->(o:Order)
WHERE o.tenantId = 't1'
RETURN o.id AS orderId;
~~~

Một integration test cần có:

- Quan hệ cùng chiều đúng.
- Quan hệ ngược chiều **không** được match nếu query yêu cầu chiều xác định.
- Node tương tự ở tenant khác không bị lộ.
- Node/relationship thiếu property được xử lý theo contract.
- Path với chu trình, parallel edges và supernode được xử lý theo query semantics.

### 13.3. JUnit với Neo4j driver (phần logic)

Đoạn sau giả định một **Neo4j test instance** và `Driver` đã được setup từ fixture/Testcontainers:

~~~java
import org.neo4j.driver.Driver;
import org.junit.jupiter.api.Test;
import java.util.Map;
import static org.junit.jupiter.api.Assertions.*;

class Neo4jGraphAdapterIT {
    private Driver driver; // Được fixture khởi tạo trước test.

    @Test
    void relationDirectionAndTenantAreEnforced() {
        try (var session = driver.session()) {
            session.executeWrite(tx -> {
                tx.run("""
                    CREATE (c:Customer {
                      tenantId:'t1', id:'C-1'
                    })
                    CREATE (o:Order {
                      tenantId:'t1', id:'O-1'
                    })
                    CREATE (c)-[:PLACED]->(o)
                    """).consume();
                return null;
            });

            long count = session.executeRead(tx ->
                    tx.run("""
                        MATCH (c:Customer {
                          tenantId:$tenant, id:$customer
                        })-[:PLACED]->(o:Order)
                        WHERE o.tenantId = $tenant
                        RETURN count(o) AS n
                        """,
                        Map.of(
                                "tenant", "t1",
                                "customer", "C-1"))
                            .single()
                            .get("n")
                            .asLong());
            assertEquals(1L, count);
        }
    }
}
~~~

**Đây là snippet của một integration-test class**, không thể chạy độc lập khi `driver` chưa được setup; fixture phải tạo DB/container sạch và đóng `Driver`. Các tests song song cần database/labels/IDs biệt lập. Không đưa Cypher `CREATE` trùng IDs vào graph test dùng chung không reset rồi cho rằng lỗi chỉ do flaky network.

### 13.4. Test transaction rollback bằng state quan sát được

~~~text
Begin transaction:
    CREATE node A
    CREATE relationship A -> B
    Inject exception before commit
Abort transaction

Verify using separate session:
    A does not exist
    relationship does not exist
~~~

Lỗi do ứng dụng ném sau first statement không tự chứng minh server đã rollback khi bạn dùng mock `Transaction`. Chạy real Neo4j transaction để kiểm tra cả hai mutations trong đúng scope; khi dùng `CALL ... IN TRANSACTIONS` với nhiều chunks, rollback semantics **khác** một transaction duy nhất.

### 13.5. Ordering và transaction callback

`UNWIND` không bảo đảm row order; managed transaction callback có thể retry khi gặp transient error. Đừng cho mock quyết định “mỗi row luôn chạy đúng thứ tự input” hoặc “callback chỉ gọi một lần”. Bảo vệ idempotency/constraint ở server và test kết quả cuối. Không gửi email/HTTP side effect ngay trong callback nếu retry có thể chạy lại.

## 14. Test error classification mà không đòi DB cho mọi nhánh

### 14.1. Tách xử lý lỗi thành chính sách có dữ liệu rõ ràng

Ví dụ normalize một kết quả driver thành:

~~~java
public enum StorageOutcome {
    APPLIED,
    CONFLICT,
    RETRYABLE,
    PERMANENT_FAILURE,
    UNKNOWN_OUTCOME
}

public record WriteEvidence(
        boolean acknowledged,
        long matchedCount,
        boolean temporaryError,
        boolean integrityViolation,
        boolean responseMissing
) {}

public final class WriteOutcomePolicy {
    public StorageOutcome classify(WriteEvidence e) {
        if (e.responseMissing()) {
            return StorageOutcome.UNKNOWN_OUTCOME;
        }
        if (e.integrityViolation()) {
            return StorageOutcome.CONFLICT;
        }
        if (e.temporaryError()) {
            return StorageOutcome.RETRYABLE;
        }
        if (!e.acknowledged()) {
            return StorageOutcome.UNKNOWN_OUTCOME;
        }
        return e.matchedCount() == 1
                ? StorageOutcome.APPLIED
                : StorageOutcome.CONFLICT;
    }
}
~~~

Đây là **policy minh họa riêng cho conditional update kỳ vọng đúng một matched document**. Nó **không phù hợp** cho insert, delete, unacknowledged writes, bulk write có partial results, hoặc update có `matchedCount=0` là no-op hợp lệ. Unit test policy dễ dàng; adapter thực phải tạo `WriteEvidence` theo **driver-specific semantics** và không gộp mọi exception vào một boolean.

### 14.2. Unit test policy

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class WriteOutcomePolicyTest {
    private final WriteOutcomePolicy policy =
            new WriteOutcomePolicy();

    @Test
    void ambiguousTimeoutIsNotCertainFailure() {
        WriteEvidence evidence = new WriteEvidence(
                false, 0, true, false, true);
        assertEquals(
                StorageOutcome.UNKNOWN_OUTCOME,
                policy.classify(evidence));
    }

    @Test
    void missingVersionMatchIsConflict() {
        WriteEvidence evidence = new WriteEvidence(
                true, 0, false, false, false);
        assertEquals(
                StorageOutcome.CONFLICT,
                policy.classify(evidence));
    }

    @Test
    void acknowledgedMatchSucceeds() {
        WriteEvidence evidence = new WriteEvidence(
                true, 1, false, false, false);
        assertEquals(
                StorageOutcome.APPLIED,
                policy.classify(evidence));
    }
}
~~~

Kết luận đúng: **policy phân loại như mong muốn**. Chưa được kết luận: MongoDB error code, Cassandra read timeout hoặc Redis command error sẽ luôn được mapper chuyển thành `WriteEvidence` đúng. Đó là một contract/integration task khác.

### 14.3. Đừng giả lập lỗi mà database không thể ném

Một mock được cấu hình ném bất kỳ `RuntimeException` nào tại mọi bước có thể tạo tình huống **không đại diện** cho server. Với exception thật của driver, cần phân biệt:

- Request chưa gửi, deadline hết trước khi acquire connection.
- Server đã nhận write nhưng acknowledgement bị mất.
- Unique constraint/LWT conflict có kết quả xác định.
- Transient throttling/failover có thể retry khi idempotent.
- Serialization error phát sinh trước khi gửi.

Unit test có thể ép code đi qua nhánh xử lý, nhưng integration/fault test mới chứng minh nhánh có liên kết với failure thật. Lưu cả scenario và **bằng chứng lỗi quan sát được**.

## 15. Dùng fault injection đúng ranh giới

### 15.1. Những lỗi chủ động gây ra được trong unit test

- `Clock` tiến thời gian để kiểm tra TTL **policy** hoặc retry deadline.
- Stub port trả empty/error để kiểm tra domain fallback.
- Fake transport có **contract nhỏ** ném typed timeout để kiểm tra retry decision.
- Mapper nhận malformed `Document`, null field, enum lạ.
- Cancellation token được bật để kiểm tra logic dừng.

Đừng suy rằng những test này kiểm tra TCP disconnect, replica failover, Kafka rebalance hay transaction recovery thực.

### 15.2. Lỗi cần hạ tầng thử nghiệm

| Failure | Cách thử có bằng chứng |
|---|---|
| Mất socket trước khi server xử lý | Network proxy/fault injection có quan sát |
| Mất ACK sau khi write thành công | Proxy/server instrumentation và readback |
| MongoDB primary failover | Replica set test topology |
| Redis key expiry/eviction | Redis thật và cấu hình phù hợp |
| Cassandra node unavailable | Multi-node cluster consistency tests |
| Neo4j transaction rollback | Real Neo4j transaction |
| Retry/partial bulk | DB server + records/errors thực |
| CDC token hết hạn | Source/connector integration recovery test |
| Permission denied | Real DB users/roles/ACL |
| Deserialization với protocol version khác | Driver+server tương thích theo release matrix |

Đặc biệt, **unknown outcome** sau timeout không được giả định là operation chưa áp dụng. Nếu write có thể đã commit, retry `$inc` hoặc `INCR` không có event ID guard gây tác động lặp.

### 15.3. Một lỗi cần cả unit test lẫn integration test

Scenario: yêu cầu cập nhật Order `version=8` nhưng source đã có `version=9`.

- **Unit:** policy phân loại `matchedCount=0` thành `CONFLICT`, service trả lỗi hợp đồng thay vì retry vô hạn.
- **Integration:** filter và compare-and-update được thực thi atomically, một writer stale thực sự không đổi state.
- **Fault:** khi ack mất, hệ không gọi retry kiểu tăng version mới mù quáng; reconcile bằng stable ID/revision.

Nhờ phân lớp, test suite nhanh và logic vẫn dễ chẩn đoán mà **không bỏ qua nơi DB thực thi**.

## 16. Contract tests: cùng một hợp đồng, nhiều implementation

### 16.1. Vì sao cần contract suite?

Giả sử `OrderReadPort` có hai adapters: MongoDB làm authoritative read, Redis làm cache-backed read. Cả hai phải giữ:

~~~text
findSummary(tenantId, orderId):
  present nếu entity thuộc tenant và có dữ liệu hợp lệ;
  empty nếu không có;
  không lộ tenant khác;
  không biến connection failure thành not-found;
  giữ nguyên kiểu dữ liệu và totalMinor precision.
~~~

Một contract suite giúp các implementations không âm thầm thay đổi semantics của port. Nhưng chạy cùng test trên fake Map và adapter Mongo không có nghĩa fake đã trở thành **source of truth cho Mongo behavior**. Contract suite cần chạy ít nhất một implementation **với backend thật**.

### 16.2. Test abstraction có vòng đời fixture

~~~java
import org.junit.jupiter.api.Test;
import java.util.Optional;
import static org.junit.jupiter.api.Assertions.*;

abstract class OrderReadContract {
    abstract OrderReadPort repository();
    abstract void seedOrder(OrderSummary summary);
    abstract void resetFixture();

    @Test
    void returnsOnlyOwnTenant() {
        resetFixture();
        seedOrder(new OrderSummary(
                "t1", "O-1", "PAID", 10_000L));
        seedOrder(new OrderSummary(
                "t2", "O-1", "CANCELLED", 10_000L));

        Optional<OrderSummary> found =
                repository().findSummary("t1", "O-1");

        assertTrue(found.isPresent());
        assertEquals("t1", found.orElseThrow().tenantId());
        assertEquals("PAID", found.orElseThrow().status());
        assertTrue(repository()
                .findSummary("t3", "O-1").isEmpty());
    }
}
~~~

Một `MongoOrderReadContractIT extends OrderReadContract` có thể tạo MongoDB test fixture, seed real documents và trả adapter thật. Một `InMemoryOrderReadContractTest` có thể test port fake để hỗ trợ domain, **nhưng không đủ** thay Mongo integration.

Lưu ý lifecycle: base class `@Test` gọi `resetFixture()` trong từng test đơn giản hóa ví dụ. Với integration tests thật, seed/cleanup có thể dùng `@BeforeEach`/mỗi test database riêng; không cho fixture khác chạy song song phá dữ liệu của nhau.

### 16.3. Có cần chạy mọi test trên mọi implementation?

Chỉ những behaviors **thuộc contract chung** mới dùng chung. Ví dụ MongoDB hỗ trợ conditional document update theo schema; Redis cache có TTL; Cassandra có consistency levels; Neo4j có graph traversal. Không ép `OrderReadPort` giả định có Mongo transaction, Redis `EXPIRE` hay Neo4j `MATCH` chỉ để làm generic suite.

| Thuộc port chung | Test riêng adapter/kho |
|---|---|
Tenant isolation | Mongo unique indexes / collation |
Missing → empty | Redis TTL/eviction |
Field/type mapping | Cassandra partition keys, CL, LWT |
Errors not swallowed | Neo4j path semantics/transactions |
Stable business IDs | Search NRT refresh/external versions |

Đặt port nhỏ đủ để contract rõ, và test vendor-specific tại adapter riêng. Nếu một behavior chỉ có ở một kho, đừng xóa khỏi test suite vì port chung không biểu diễn được nó.

## 17. Test state thay vì chỉ verify interactions

### 17.1. Tương phản hai kiểu test

**Interaction-only:**

~~~java
verify(repository).save(any());
verify(cache).evict("order:O-108");
~~~

Test này có thể hữu ích để xác minh domain orchestration, nhưng chưa biết entity đã được ghi đúng tenant, version, transaction hay cache key chưa.

**State-based adapter integration:**

~~~text
Given:
  Source order version=12, status=PENDING.

When:
  Adapter transitionIfVersion(12, PAID).

Then:
  Readback version=13, status=PAID.
  Transition with version=12 again is conflict.
  No row for tenant khác bị thay đổi.
~~~

State-based test chứng minh kết quả quan sát được. Nhưng vẫn phải quan sát ở đúng consistency/read concern; một read từ secondary stale không tự chứng minh write thất bại.

### 17.2. Khi nào verify interaction vẫn đúng?

Một số yêu cầu **thuộc API của adapter và khó quan sát bằng state**:

- Deadline/timeout phải được truyền xuống driver.
- Retry policy không vượt max attempts.
- Metrics ghi đúng outcome code và không chứa PII.
- Circuit breaker không mở connection trong trạng thái OPEN.
- Cancellation phải đóng cursor/session.

Ở đây có thể mock một **transport seam nhỏ** hoặc sử dụng fake clock để test branch behavior. Không cần mock toàn bộ server chỉ để kiểm tra `maxAttempts=3`; ngược lại, cũng không được coi test `verify(transport).send(...)` là bằng chứng write bền vững.

### 17.3. Kiểm thử resource cleanup

Nếu adapter tạo cursor/transaction/session, test nên chứng minh tài nguyên được đóng ở cả:

~~~text
success path
first page empty
mapper throws
driver throws timeout
client cancellation
early return / page limit reached
~~~

Unit test có thể dùng mock `AutoCloseable`/custom cursor wrapper với một cờ `closed` để test `try-with-resources`. Integration test nên quan sát driver sessions/connections không rò khi stress, vì mock `close()` được gọi **không bảo đảm pool/native resource thực được thu hồi** nếu wrapper sai ownership.

### 17.4. Không cố thực thi chính xác số lần gọi DB

Giả sử adapter thay một `findOne` bằng một `find(...).first()` hoặc thêm index hint theo tuning, nhưng business output/consistency không đổi. Nếu 30 test thất bại chỉ vì `verify(collection).find(...)` thay đổi thứ tự gọi, bộ test đang bảo vệ chi tiết implementation thay vì contract. Chỉ assert call count khi đó là **một ràng buộc rõ**, ví dụ chống N+1 queries hoặc budget `max 2 requests` đã được đo.

## 18. Test bất biến dưới concurrency

### 18.1. Một unit test tuần tự không chứng minh atomic race

Code:

~~~text
read version 8
if equal:
    update to version 9
~~~

có thể hoạt động trong unit test đơn luồng, nhưng hai workers đồng thời đều đọc version 8 rồi cùng update. Nếu adapter làm **read-then-write** không có server-side conditional update, mất cập nhật có thể xảy ra.

### 18.2. Kịch bản thực cần cạnh tranh

~~~mermaid
sequenceDiagram
    participant A as Writer A
    participant B as Writer B
    participant DB as NoSQL database
    A->>DB: Conditional update version=8
    B->>DB: Conditional update version=8
    DB-->>A: MATCHED=1
    DB-->>B: MATCHED=0
    Note over A,DB: Chỉ một transition được chấp nhận
~~~

Kết quả **có thể đảo writer thắng/thua**, nhưng invariant là **chỉ một writer thắng**, không phải A luôn thắng vì thread A được start trước.

### 18.3. Test concurrency tránh giả lập scheduling

Trong integration test, dùng barrier/latch để hai tasks cùng bắt đầu gần nhau, sau đó assert:

~~~text
successCount == 1
conflictCount == 1
finalRevision == 9
finalStatus thuộc một trong hai transition hợp lệ
~~~

Chạy nhiều iterations trên test DB phù hợp, nhưng không dựa vào `Thread.sleep(1)` để tạo race ổn định. Nếu có race hiếm khó ép, dùng fault hooks/failpoints/controlled proxy trong môi trường test. Luôn **test invariant**, không assert một interleaving duy nhất.

### 18.4. Cache stampede và compare-and-set

Redis cache miss đồng thời có thể khiến 100 requests cùng truy vấn MongoDB, dù mọi fake-cache unit test đều pass. Test integration/load nên đo number of source queries, cache fill coordination và TTL/locking. Nếu dùng Redis `SET NX EX` làm lock, test cần xác minh atomicity/expiry thật và hành vi khi lock holder chết—không chỉ mock một boolean `acquired=true`.

### 18.5. Cassandra và Neo4j có race khác MongoDB

- Cassandra `IF NOT EXISTS` dùng LWT, có consistency/latency costs; phải thử concurrent writes bằng server.
- Neo4j `MERGE` có thể cần uniqueness constraint để giữ invariant khi concurrent transactions, không chỉ một unit mock.
- Redis increment/sets có atomic command semantics trong scope thích hợp, nhưng event replay khác với atomicity của một command.
- MongoDB update với version predicate atomically trên document, nhưng không bảo vệ invariant **xuyên hai documents** nếu cần transaction.

Do đó concurrency tests phải bám **nguồn giới hạn atomicity thật của kho**. Không có “NoSQL concurrent fake” nào tự bảo đảm giống tất cả.

## 19. Kiểm thử retry, timeout và unknown outcome

### 19.1. Một exception không đủ để kết luận trạng thái DB

Giả sử Java gửi `INCR counter` hoặc update Order, server đã áp dụng nhưng TCP connection mất trước khi client nhận ACK:

~~~text
Java client -----> DB: update
DB commits
DB --X----------> client: ACK bị mất
Java thấy timeout
~~~

Nếu mock driver ném `TimeoutException` rồi assert “retry làm thành công”, test có thể bỏ qua **tác động đã được áp dụng ở attempt đầu**. Một số thao tác như `SET key = same value` có thể idempotent trong điều kiện nhất định; `INCR` và append không có event ID không idempotent.

### 19.2. Phân loại kết quả để test đúng

| Outcome | Dấu hiệu | Hướng xử lý |
|---|---|---|
| CONFIRMED_APPLIED | Acknowledgement đúng contract | Checkpoint/hoàn tất |
| CONFIRMED_NOOP | Stale/duplicate/condition failed có lý do | Business outcome hoặc bỏ qua an toàn |
| RETRYABLE | Throttle/transient error được phân loại | Backoff và retry nếu idempotent |
| PERMANENT_FAILURE | Schema/permission/invalid input | Quarantine/correct input |
| UNKNOWN | ACK mất; server có thể đã ghi | Reconcile theo business key, revision hoặc ledger |
| NOT_ATTEMPTED | Ordered bulk dừng trước item | Thử khi dependency cho phép |

Không dùng một mock `save() -> false` để trộn mọi trường hợp vào “failed”.

### 19.3. Unit test retry policy

Hợp đồng:

~~~text
maxAttempts = 4
maxElapsed = 5 seconds
retry only: retryable and idempotent/guarded requests
backoff: bounded exponential + jitter
interrupt/cancel: stop without swallowing signal
~~~

Unit test sử dụng fake clock/scheduler và typed failure outcomes để kiểm tra số attempts, delays và cancellation **mà không ngủ thật**. Không cần sinh traffic mạng trong mỗi test. Một integration/fault test bổ sung phải thử disconnect/resume với driver để xác minh retry policy có tương thích đặc tính thật.

### 19.4. Bounded retry không tạo “exactly once”

Even retryable writes được driver hỗ trợ theo phiên bản vẫn cần hiểu scope và idempotency. Không suy rằng mọi `bulkWrite`, Redis `INCR` hoặc Cassandra counter update có exactly-once end-to-end. Nếu một side effect quan trọng cần nhận diện replay, thiết kế stable operation ID/ledger và kiểm thử cả:

~~~text
write succeeds, checkpoint fails -> replay
write request timeout, DB may have applied
duplicate key with same payload
duplicate key with different payload
old revision arrives after new revision
permanent error between valid batch items
~~~

### 19.5. Không retry mãi khi test xanh

Một fake transport có thể luôn trả `RETRYABLE` ba lần rồi `SUCCESS` và test xanh, nhưng production có thể outage hàng giờ. Trong test cần cả case **deadline exceeded**, circuit breaker open, rate limiting, DLQ và alert. Thứ phải chứng minh là hệ **dừng an toàn, không overload và có đường reconcile**, không phải mọi lời gọi cuối cùng đều được fake trả success.

## 20. Unit test transaction orchestration khác test transaction semantics

### 20.1. Orchestration test hợp lệ

Một domain service:

~~~text
check precondition
reserve inventory
create outbox entry
report success or conflict
~~~

Có thể unit test sequencing bằng fake ports để xác minh service không gửi outbox event khi validation fail. Đây là policy của service. Nhưng nếu adapter mở transaction MongoDB hay Neo4j để commit hai changes cùng lúc, tính **all-or-nothing** phải thử với DB thật.

### 20.2. Transaction test theo khả năng từng kho

| Kho | Test quan trọng | Không được suy từ mock |
|---|---|---|
| MongoDB | Multi-document transaction abort/commit, version conflict | Rollback khi mock lệnh 2 ném |
| Redis | `MULTI/EXEC`, `WATCH` và runtime command error | Redis giống rollback SQL |
| Cassandra | Logged/unlogged batch, LWT, timestamp, CL | CQL BATCH có ACID isolation toàn cluster |
| Neo4j | Managed transaction rollback/retry, uniqueness | Cypher MERGE luôn unique khi concurrent không constraint |
| DynamoDB (nếu dùng) | ConditionExpression, TransactWriteItems | BatchWriteItem là transaction atomic |

Unit test adapter có thể đảm bảo “khi tạo transaction, code gọi rollback khi policy lỗi” nếu đó là logic ứng dụng. Nhưng commit/abort có hiệu lực thế nào lên server phải có integration test tương ứng.

### 20.3. Side effect nằm ngoài transaction

Một managed transaction callback có thể được driver chạy lại khi transient error. Nếu callback gửi email hoặc publish một HTTP message, rollback DB **không rollback external side effect**. Unit test có thể mock mailer để xác minh service dùng outbox thay vì gửi trong callback; integration test phải xác minh outbox record tồn tại/không tồn tại đúng theo commit.

### 20.4. Test tính tương thích trong migration

Nếu thêm một index unique hoặc đổi schema/driver, regression suite cần dựng **schema mới bằng migration thực** trong test fixture, không chỉ có Java class mới. Khi dùng embedded fake bỏ qua migrations, test có thể xanh dù production thiếu index hoặc type change bị lỗi. Test migration từ phiên bản dữ liệu cũ với typed records thật khi compatibility là yêu cầu.

## 21. Tổ chức test data để phát hiện lỗi thay vì hợp thức hóa code

### 21.1. Fixture nên có các bản ghi “gây khó”

Một fixture tốt không chỉ có `Order O-108, status PAID`. Nên có:

~~~text
tenant t1: order O-108, PAID, version 9
tenant t2: order O-108, CANCELLED, version 13
tenant t1: order O-109, missing optional note
tenant t1: order O-110, status not recognized
tenant t1: large totalMinor > 2^53
tenant t1: old schema revision missing new field
tenant t1: malformed field type (for mapper/error test)
~~~

Mỗi case nhằm bắt một lớp lỗi: tenant leakage, key collision, missing fields, precision, backward compatibility. Nếu mọi fixture dùng một tenant và một ID, test khó chứng minh filter đúng.

### 21.2. Seed bằng driver thật, không bằng adapter đang test

Nếu test `MongoOrderReadAdapter`, seed MongoDB bằng test fixture/driver API trực tiếp; không seed qua chính `MongoOrderReadAdapter` rồi đọc lại qua cùng implementation, vì cùng một lỗi encode key ở cả write và read có thể tự che giấu nhau. Khi cần test write adapter, đọc verify bằng **đường độc lập** hoặc query DB trực tiếp.

### 21.3. Isolate test theo ID, database hoặc container

Ưu tiên:

- Mỗi test có database/key namespace/collection riêng hoặc reset được đảm bảo.
- Không phụ thuộc vào thứ tự chạy các tests.
- Không dùng production credentials; test DB cần roles/permissions có kiểm soát.
- Không chia sẻ global mutable test data khi chạy song song.
- Không xóa “tất cả collections” nếu database không thuộc riêng test.
- Cleanup cả khi test fail; test container được runtime quản lý lifecycle.

Không sử dụng một container duy nhất rồi tăng parallelism không kiểm soát; đó là nguồn race và flaky tests. Nếu mỗi class có một DB riêng, có thể tái sử dụng container process để giảm thời gian nhưng vẫn giữ isolation.

### 21.4. Test data realism

Một dataset hoàn toàn nhỏ không đại diện cho:

- MongoDB documents có arrays/fields khổng lồ, BSON limits.
- Redis hot keys, TTL distribution và pipeline queues.
- Cassandra huge partitions/tombstones.
- Neo4j supernodes, cycles và multi-hop fan-out.
- CDC backlog/replay/duplicates.

Giữ **small deterministic cases** cho correctness suite; thêm workload lớn/realistic distributions cho performance/capacity suite. Không ép mọi test CI khởi động 100 triệu rows.

## 22. Kiểm thử eventual consistency mà không tự tạo kết quả giả

### 22.1. Consistency là thuộc tính hệ, không chỉ method return

Giả sử ghi Order vào MongoDB rồi cập nhật search/Redis qua CDC:

~~~text
t0 MongoDB commit Order rev 42
t1 Outbox consumer nhận event
t2 Search index acknowledges write
t3 Search refresh khiến kết quả hiển thị
~~~

Unit test service có thể stub `OrderReadPort` trả bản rev 42. Nhưng điều đó **không chứng minh** CDC không mất event, search index thấy rev 42 trong freshness SLO hoặc cache Redis đã invalidate.

Một test tích hợp phải tạo event thực, theo dõi target, giới hạn deadline và so revision/visibility đúng hợp đồng.

### 22.2. Await assertions với deadline, không sleep một thời gian cố định

Với eventual consistency:

~~~java
import static org.awaitility.Awaitility.await;
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;

// Sơ đồ integration test: searchRead và sourceWrite
// là những adapter thật đã được fixture thiết lập.
sourceWrite.save(orderWithRevision42);

await()
    .atMost(Duration.ofSeconds(20))
    .pollInterval(Duration.ofMillis(200))
    .untilAsserted(() -> {
        var current = searchRead.findById("t1", "O-108");
        assertTrue(current.isPresent());
        assertEquals(42L,
                current.orElseThrow().sourceRevision());
    });
~~~

Đoạn này là **snippet trong test fixture**, không phải class hoàn chỉnh. `Awaitility` đợi tới khi assertion đạt hoặc hết deadline; nó không bắt buộc một thời điểm tuyệt đối, tránh flakiness do scheduler/network. Nhưng một deadline 20 giây được đặt tùy ý **chưa tự là freshness SLO**; phải đo từ source commit tới target visibility, lưu latency distribution và so với ngưỡng nghiệp vụ.

### 22.3. Negative assertion cần cẩn thận

Nếu test DELETE:

~~~text
Source DELETE O-108
Immediately query search -> not found
~~~

kết quả “not found” ngay lập tức có thể do query/index refresh chưa từng chứa document hoặc test fixture sai key, chứ chưa chứng minh delete event đã áp dụng. Cần:

1. Seed document vào target và **xác nhận target đang nhìn thấy nó**.
2. Thực hiện DELETE qua đường nguồn.
3. Await mục tiêu **target không còn active** hoặc tombstone revision mới được áp.
4. Kiểm tra event source/target checkpoint khi cần.
5. Retry old UPSERT (nếu protocol cho phép) để bảo đảm không hồi sinh.

Kiểm tra trạng thái đầu và cuối đều quan trọng để test không “pass vì dữ liệu chưa tồn tại”.

### 22.4. Eventual consistency không phải sự chấp nhận vô hạn

Nếu test poll 5 phút rồi cuối cùng thành công, nhưng SLO là p99 ≤ 10 giây, việc pass functional test không đồng nghĩa đạt SLA. Dùng:

- Functional test có timeout hợp lý để bắt lỗi mapping/mất event.
- Performance/freshness test riêng đo p95/p99 và tỷ lệ vượt ngưỡng.
- Monitoring production theo consumer lag, applied checkpoint, error DLQ.

Không chỉ tăng test timeout để che pipeline bị chậm.

## 23. TestContainers, giả lập API và production topology

### 23.1. Chọn đúng độ trung thực

| Môi trường | Điểm mạnh | Không chứng minh |
|---|---|---|
| Pure unit/mock/fake | Rất nhanh, cô lập policy | Semantics DB server |
| Embedded/in-memory alternative | Nhanh, dễ tạo state | Thường không tương đương engine thật |
| Single-node Testcontainers | Query, codec, indexes, basic transactions | Failover/replication và performance lớn |
| Multi-node test cluster | CL, election, replication, failover | Toàn bộ traffic/latency production |
| Staging giống production | Tích hợp và security/capacity tốt hơn | Không thể bảo đảm mọi failure hiếm |
| Production canary/monitoring | Bằng chứng hành vi thực có giới hạn | Không được làm destructive fault tests |

“Dùng container” không tự đồng nghĩa “integration test thật”. Nếu container chạy một emulator thay vì server gốc, phải nêu rõ compatibility gaps. Nếu dependency driver mới nhưng image server cũ, phải kiểm tra supported-version matrix.

### 23.2. Pin images và dependencies

Để test tái lập:

- Pin các dependency versions phù hợp build của project.
- Pin DB image tag/digest, tránh dùng `latest` vô tình đổi server giữa hai lần CI.
- Chọn image phù hợp architecture (x86/ARM), Linux constraints và license.
- Không nhúng database credentials/secrets thật vào test.
- Trong CI thiếu Docker-compatible runtime, đánh dấu integration test **skipped by environment** minh bạch, không báo “đã PASS” nếu không chạy.

Tag tên rõ `OrderReadMapperTest` (unit), `MongoOrderReadAdapterIT` (integration), `OrderCDCFailureIT` (fault). Không bắt buộc tên `IT` để test đúng; quan trọng là pipeline thực thi đúng nhóm.

### 23.3. Kiểm tra readiness thay vì “đã mở port”

Một process DB đã bind port chưa chắc đã:

- Hoàn thành MongoDB replica set initiation.
- Tạo keyspace Cassandra và đạt schema agreement.
- Sẵn sàng auth/roles/constraints trên Neo4j.
- Load Redis scripts/config.

Testcontainers có wait strategy/module chuyên biệt; dùng readiness phù hợp và timeout có căn cứ. Không chèn `Thread.sleep(30000)` như cách duy nhất để đợi DB; nó vừa chậm vừa vẫn có thể flake.

### 23.4. Test provisioning phải độc lập với target adapter

Ví dụ nếu adapter Mongo chịu trách nhiệm đọc, fixture seed bằng `insertOne` trực tiếp rồi đọc bằng adapter. Nếu adapter test chịu trách nhiệm ghi, verify bằng independent query/driver để tránh implementation và test dùng cùng bug.

Đối với Cassandra, test schema phải được dựng bằng migration/schema script được duyệt; nếu production dùng different compaction/TTL/CL, cần ít nhất một staging pass. Đối với Neo4j, test constraints/indexes giống deployment; nếu thiếu constraint trong test, nó có thể bỏ sót race dữ liệu.

### 23.5. Những việc không nên làm với production

Không dùng connection string production để chạy JUnit `deleteMany({})`, `FLUSHDB`, `DROP KEYSPACE`, Cypher `MATCH(n) DETACH DELETE n` hoặc tắt nodes để test. Với môi trường staging dùng chung, cần một **namespace/database/tenant test rõ ràng và cleanup giới hạn**. Destructive fault injection phải ở hạ tầng được cấp riêng.

## 24. CI strategy: nhanh nhưng không đánh đổi lỗ hổng semantics

### 24.1. Ba đường kiểm thử

~~~mermaid
flowchart TD
    CODE["PR / Commit"]
    U["Fast unit tests\nmapper, policy, domain"]
    I["Adapter integration\nreal DB / Testcontainers"]
    F["Fault + compatibility\nmulti-node, CDC, overload"]
    G["Release candidate\nreconcile and gate"]
    CODE --> U --> I --> F --> G
~~~

Một cấu hình thực tế:

| Tầng | Khi chạy | Nội dung |
|---|---|---|
| Fast unit | Mỗi thay đổi/PR | Pure policy, mapper, key codec, domain ports |
| Adapter integration | Mỗi PR hoặc merge tùy ngân sách | Mongo/Redis/Cassandra/Neo4j real semantics |
| Compatibility | Nâng driver/server hoặc nightly | Version matrix, schema evolution, permissions |
| Fault/recovery | Nightly/pre-release | Lost ACK, failover, replay/TTL, transaction rollback |
| Performance/load | Pre-release hoặc có trigger | p95/p99, resource, large records, concurrent writers |

Đây là ví dụ tổ chức, không phải quy tắc mọi dự án phải có 5 pipelines độc lập. Điều tối thiểu là **không bỏ hoàn toàn adapter integration tests** chỉ vì Docker startup lâu.

### 24.2. Cách giảm chi phí integration

- Tái sử dụng container trong một test class/suite phù hợp, nhưng **isolate data**.
- Dùng small deterministic fixtures; không load nhiều triệu rows vào correctness test.
- Chạy các kho độc lập song song khi CI có CPU/RAM đủ, tránh oversubscription.
- Chia test theo adapter để chạy subset khi code thay đổi, kèm full run định kỳ.
- Giữ test server images cached khi policy cho phép.
- Không khởi động một container mới cho **mỗi assertion**.
- Tránh reset toàn cluster nếu có thể reset namespace test.

Tối ưu thời gian chạy phải đi cùng khả năng tái lập; shared dirty state làm CI nhanh hơn trên giấy nhưng tăng flaky failures.

### 24.3. Flaky test không nên được “sửa” bằng retry vô hạn

Một test integration fail ngẫu nhiên có thể do:

- Sử dụng fixed port gây xung đột.
- Dùng data/collection chung và parallel writers.
- Kiểm tra TTL/eventual result bằng sleep cứng.
- Chưa đợi DB sẵn sàng hoặc schema agreement.
- Test phụ thuộc vào kết quả của test chạy trước.
- Không đóng client/session/connection.
- Tài nguyên CI thiếu và timeout không có headroom.

Đừng thêm `@RepeatedTest(10)` hoặc retry trong pipeline để che bug mà không điều tra. Test harness có thể retry một số **infrastructure provisioning failures** theo policy, nhưng behavior failures phải được ghi nhận và sửa.

### 24.4. Mutation testing và test value

Nếu bỏ tenant predicate trong `OrderMongoFilter` mà integration test vẫn xanh, bộ test có lỗ hổng. Một “mutation” như xóa `Filters.eq("tenantId", ...)` nên làm test tenant isolation thất bại. Tương tự:

~~~text
Change <= to < on version compare
Swap relationship direction in Cypher
Remove Redis TTL call
Drop CQL partition key predicate
Map timeout to Optional.empty()
Allow unknown outcome to retry INCR twice
~~~

Một bộ test tốt phát hiện được các đột biến **làm sai contract**. Không chỉ tối ưu line coverage; test có giá trị khi phá một invariant quan trọng khiến nó thất bại.

## 25. Bảo mật dữ liệu trong adapter tests

### 25.1. Tenant isolation phải kiểm tra từ DB trở lên

Tạo dữ liệu:

~~~text
Tenant t1, order O-108, amount 1,000
Tenant t2, order O-108, amount 9,999
~~~

Khi gọi adapter với context `t1`, test phải chứng minh không lấy record `t2` bằng:

- Wrong tenant in Mongo query filter.
- Redis key thiếu tenant namespace.
- Cassandra partition key không chứa tenant khi model yêu cầu.
- Neo4j traversal có nodes thuộc tenant khác.

Một test mock `repository.find("t1")` trả đúng Order t1 **không chứng minh bất kỳ điều nào trên**. Security contract cần test các keys/queries thật.

### 25.2. Quyền của DB user và field projection

Integration test với admin user không nhất thiết chứng minh production service account có đúng quyền. Với use case yêu cầu minimum privilege, tạo test role/credential theo policy và kiểm tra read/write chỉ trong collection/keyspace/graph đúng. Dữ liệu nhạy cảm phải được loại trước khi cache/index nếu không cần; unit test field allowlist, integration test thực sự không trả fields bị cấm.

### 25.3. Không dùng PII thật cho fixture

Synthetic IDs, names, amounts phải đủ đa dạng để bắt bugs nhưng không chứa email/tokens/địa chỉ thật. Container logs, failed assertions và CI artifacts thường được lưu: không log raw JWT, credentials, BSON chứa PII hoặc complete Redis values. Nếu cần production-like distributions, dùng dữ liệu đã khử nhận dạng hợp lệ và kiểm soát access.

### 25.4. Không coi absence là permission check

Một user không tìm thấy document có thể vì:

~~~text
Key sai
Data chưa seed
Tenant filter đúng
Read replica chưa catch up
DB trả permission error bị adapter swallow
~~~

Test security phải **tách từng nguyên nhân**: có positive control (document được phép tìm thấy), negative control (cross tenant không tìm thấy) và error test (permission failure không bị biến thành empty). Tương tự với TTL/caching, đừng coi key missing do fixture chưa tạo là bằng chứng expiration hoạt động.

## 26. Ma trận kiểm thử thực dụng theo lớp và theo kho

### 26.1. Bảng chọn test type

| Câu hỏi cần chứng minh | Unit | Adapter integration | Fault/topology |
|---|:---:|:---:|:---:|
| Java mapper không mất Decimal/long | ✓ | Bổ sung codec round-trip | – |
| Tenant-aware key encode không collision | ✓ | Bổ sung query test | – |
| Mongo query filter thực sự lọc tenant | – | ✓ | – |
| Mongo unique index từ chối trùng | – | ✓ | Concurrent test nếu cần |
| Mongo update stale version không ghi đè | Policy ✓ | ✓ | Multi-client race |
| Redis cache TTL policy chọn đúng Duration | ✓ | – | – |
| Redis server thực sự hết TTL | – | ✓ | Test dưới pressure nếu cần |
| Redis `WATCH` conflict đúng | Policy ✓ | ✓ | Multi-client race |
| Cassandra bucket calculation UTC đúng | ✓ | – | – |
| Cassandra CQL partition/clustering đúng | – | ✓ | Data skew/load |
| Cassandra CL dưới replica failure | – | Hạn chế trên 1 node | ✓ |
| Neo4j record mapper xử lý null | ✓ | Bổ sung codec tests | – |
| Neo4j Cypher direction/constraint đúng | – | ✓ | Concurrent MERGE |
| Retry policy dừng theo deadline | ✓ | Bổ sung driver paths | ✓ |
| Lost ACK không nhân đôi counter | Policy ✓ | Cần DB/ledger thật | ✓ |
| CDC replay không mất DELETE | – | Pipeline integration | Replay/fault |
| Cursor được đóng trên error | ✓ với seam nhỏ | Pool/leak observation | Cancel/network |
| Query p99 đạt SLO tại 2k QPS | – | Không đủ trên fixture nhỏ | Performance/staging |
| Permission/ACL thực sự chặn truy cập | Validation ✓ | ✓ với roles thật | Security environment |

**✓** chỉ có nghĩa lớp đó phù hợp với một phần bằng chứng. Nếu test unit được đánh dấu ✓ nhưng DB behavior còn quan trọng, vẫn cần một test khác ở cột integration/fault. Không có “100% unit tests” nào chứng minh distributed consistency.

### 26.2. Một bộ tối thiểu cho Mongo adapter đọc/ghi

~~~text
UNIT:
  mapper_valid_data
  mapper_missing_required_field
  mapper_large_integer
  key_codec_tenant_collision
  version_conflict_policy
  unknown_outcome_policy

INTEGRATION (MongoDB):
  find_correct_tenant_and_id
  missing_is_empty
  query_projection_maps_fields
  unique_index_rejects_duplicate
  stale_update_does_not_apply
  correct_write_concern_or_transaction_scope
  malformed_schema_does_not_silently_default

FAULT / PERIODIC:
  response_lost_after_server_commit
  primary_failover_and_retry
  concurrent_version_race
  large_document_boundary
  cancellation_closes_cursor
~~~

Không phải hệ nào cần tất cả tests trong mỗi PR, nhưng các behaviors bắt buộc cho ứng dụng phải có **bằng chứng và lịch chạy rõ**.

### 26.3. Một bộ tối thiểu cho Redis cache adapter

~~~text
UNIT:
  key_builder
  TTL_selection
  serializer_round_trip
  cache_miss_fallback_policy

INTEGRATION (Redis):
  GET/SET actual_codec
  server_TTL_expires
  WRONGTYPE_handling
  SET_NX_if_required
  WATCH_or_Lua_atomicity_if_required
  reconnect_and_credential_behavior

FAULT / PERIODIC:
  disconnect_after_INCR
  cache_stampede
  cluster_cross_slot
  eviction_when_maxmemory_applies
~~~

Nếu Redis chỉ là cache có thể miss/repopulate, không phải mọi hệ cần mô phỏng AOF/fsync/replication từng transaction. Chọn theo **hợp đồng thực**: cache TTL khác durable event log.

### 26.4. Một bộ tối thiểu cho Cassandra và Neo4j

| Cassandra | Neo4j |
|---|---|
Bucket/key generation unit | Node/relationship ID codec unit |
Type codec/nullable mapping unit | Record/value mapper unit |
Prepared CQL integration | Cypher direction/labels integration |
Partition/clustering order integration | Traversal cycles/fan-out integration |
LWT applied false/true integration | Uniqueness constraints/`MERGE` integration |
Paging state/test nhiều pages | Transaction rollback integration |
TTL/tombstone semantics integration | Delete relationship projection integration |
Multi-node CL fault tests khi cần | Multi-client retry/concurrency khi cần |

Một fake Cassandra result có thể khớp DTO, một fake Neo4j path có thể khớp output, nhưng chúng không chứng minh **CQL/Cypher đã thực thi đúng**. Kiểm tra trực tiếp nguồn dữ liệu luôn phải nằm trong ít nhất một nhóm integration.

### 26.5. Thước đo chất lượng test

Tự hỏi:

1. Test nào sẽ fail nếu bỏ tenant filter?
2. Test nào sẽ fail nếu đổi `<` thành `<=` trong version check?
3. Test nào sẽ fail nếu adapter bỏ qua `matchedCount=0`?
4. Test nào sẽ fail nếu TTL không được gửi tới Redis?
5. Test nào sẽ fail nếu CQL dùng sai partition key?
6. Test nào sẽ fail nếu Cypher đảo chiều relationship?
7. Test nào sẽ fail nếu exception timeout bị biến thành `Optional.empty()`?
8. Test nào sẽ fail nếu retry sau unknown outcome làm tăng counter hai lần?
9. Test nào sẽ fail nếu commit Kafka offset trước khi target write?
10. Test nào sẽ fail nếu một lần thay đổi driver làm sai codec thời gian/decimal?

Nếu câu trả lời cho tất cả chỉ là “Mockito verify một method được gọi”, đó là tín hiệu bộ test cần được thiết kế lại theo contract.

## 27. Những anti-pattern cần tránh khi test adapter NoSQL

| Anti-pattern | Vì sao nguy hiểm | Cách thay thế |
|---|---|---|
| Mock cả `MongoCollection→FindIterable→Cursor` | Kiểm tra API chain, không thực thi query | Unit test mapper/filter; DB integration |
| Stub result luôn trả object mong muốn | Test tự cung cấp “đáp án đúng” | Seed test DB và đọc bằng adapter thật |
| Mock DB constraint bằng `if (duplicate) throw` | Constraint/timing khác server | Tạo unique index thật và ghi trùng |
| Fake Redis bằng Map rồi gọi TTL PASS | Map không có server expiration | Unit test TTL policy, Redis integration |
| Mock Cassandra ResultSet sắp đúng thứ tự | Không kiểm tra clustering/query execution | CQL thật và đọc rows |
| Mock Neo4j `MERGE` luôn unique | Bỏ qua constraint/concurrency | Real graph, unique constraint, races |
| Assert tất cả exception thành empty | Che lỗi quyền/mạng/schema | Typed errors, positive/negative/failure cases |
| Verify số lần gọi `find()` máy móc | Bị trói implementation | Assert business output, dùng count khi là budget |
| Test update success bằng mock count 1 | Không chứng minh server filter | Conditional update thật với stale data |
| Test transaction bằng mock rollback() | Không biết server đã rollback chưa | Real transaction + independent readback |
| Test timeout bằng `throw new IOException` ở bất kỳ nơi | Có thể không giống driver failure | Unit policy và fault injection riêng |
| Retry `INCR` rồi assert fake tăng 1 | Bỏ qua lost-ACK duplicate | Ledger/idempotency test trên Redis thật |
| Đổi thời gian Java để giả Redis TTL | Clock khác server | Redis thật + await; policy fake clock riêng |
| Dùng sleep cố định cho eventual assertions | Flaky/che latency | Await until deadline + đo SLO |
| Không có positive control khi test DELETE | Item có thể chưa từng tồn tại | Seed, verify visible, delete, verify absent |
| Seed và verify bằng cùng adapter lỗi | Hai chiều cùng bug che nhau | Independent seed/readback |
| Chạy test trên DB dùng chung không isolate | Data races/test order dependencies | Test namespace/DB riêng, cleanup an toàn |
| Dùng production URI trong test | Nguy cơ xóa/lộ dữ liệu | Disposable test DB và credentials |
| Single-node container tuyên bố CL correctness | Không có replica failure | Multi-node/fault test |
| Test schema thiếu migration indexes | Không bắt lỗi deployment thực | Apply migrations và verify metadata |
| Chỉ test happy path, không missing/duplicate/error | Lỗ hổng quan trọng còn nguyên | Contract matrix theo failure modes |
| Đo coverage dòng, không xem invariants | Coverage cao mà DB filter sai | Mutation testing và real contract tests |
| Catch retry exception rồi test luôn success | Không có bounded failure handling | Deadline, cancellation, DLQ, reconciliation |
| Dùng rất nhiều fake classes cho mọi driver | Tự xây mini database không chính xác | Pure helpers + real DB |
| Quá nhiều DB integration tests cho mọi if | Test suite chậm, khó bảo trì | Đưa pure policy về unit, chọn integration semantics |
| Dùng image tag `latest` và fixture ngẫu nhiên | Test khó tái lập | Pin version, deterministic data |
| Test passed khi Docker không khả dụng nhưng ghi PASS | Bỏ sót test chưa chạy | Báo skipped/error đúng và có CI hỗ trợ |
| Chuyển lỗi schema thành retry vô hạn | Hệ overload, không tiến triển | Permanent failure/quarantine |
| Test query performance trên 5 records | Không đại diện index/scale | Load test với data distribution phù hợp |
| Log raw tenant/order payload trong CI | Rò dữ liệu | Synthetic data và redacted logs |

## 28. Bài tập tình huống và đáp án định hướng

### Bài tập 1 — Mock trả kết quả mong muốn

Một test cấu hình `when(findIterable.first()).thenReturn(orderT1)` rồi gọi `MongoOrderReadAdapter.findSummary("t1","O-108")`. Test xanh. Nó đã chứng minh filter tenant trên MongoDB đúng chưa?

**Đáp án:** Chưa. Mock tự cấp object dù filter bị thiếu tenant. Unit test filter builder để bắt lỗi cấu trúc, và integration test seed cùng ID ở hai tenants để MongoDB thực đánh giá filter.

### Bài tập 2 — Có nên cấm Mockito?

Một service cần test “nếu repository trả empty thì trả NOT_FOUND”. Có nên buộc test khởi động MongoDB?

**Đáp án:** Không cần. Đây là policy/service orchestration và repository port có thể được stub. Đặt tên rõ `OrderLookupServiceTest`, không nhận nhầm đây là coverage của adapter.

### Bài tập 3 — Mapper có cần Testcontainers?

`OrderDocumentMapper` chuyển một `Document` với required fields thành `OrderSummary`, không có I/O. Có cần DB server để test null và kiểu sai?

**Đáp án:** Không. Dùng `Document` thật và JUnit để test mapping, Unicode/Decimal/long/missing. Thêm ít nhất một integration test dùng adapter thật để xác minh codec/query trả dạng dữ liệu mapper kỳ vọng.

### Bài tập 4 — Test duplicate key chỉ bằng error code

Một unit test dựng giả exception code 11000 và assert thành `ALREADY_EXISTS`. Có đủ để chứng minh unique index đúng?

**Đáp án:** Không. Unit test chỉ chứng minh error classification. Integration phải tạo unique index theo schema/migration và thực hiện inserts trùng key, gồm thử hai tenants có business IDs giống nhau.

### Bài tập 5 — Update không match

Adapter gọi `updateOne` với filter version=8. Test mock trả `matchedCount=1` rồi assert success. Trong thực tế source là version=9. Có vấn đề gì?

**Đáp án:** Test không hề thử conflict path hoặc atomic version guard. Unit test policy matched 0→conflict, integration test stale version thực trả matched 0 và không đổi dữ liệu.

### Bài tập 6 — Redis TTL trên fake Map

Một fake cache `ConcurrentHashMap` không có đồng hồ hay expiration. Test gọi `put`, sau đó xóa key bằng `fake.invalidate` và assert absent. Có chứng minh `SETEX` đúng không?

**Đáp án:** Không. Nó chỉ chứng minh invalidation của fake. Test TTL policy riêng; integration thật gửi SETEX/EXPIRE qua Lettuce và await key không tồn tại sau TTL.

### Bài tập 7 — Fake clock trong Redis

Unit test `Clock.fixed` nhảy 60 giây rồi assert Redis key hết hạn. Điều gì sai?

**Đáp án:** Java fake clock không thay Redis server clock. Nó có thể kiểm tra policy/cache expiration nếu app tự giữ timestamp, nhưng server TTL cần Redis integration.

### Bài tập 8 — Cassandra ResultSet đã được sắp xếp

Test mock `ResultSet` trả các rows theo `observedAt DESC`. Có chứng minh CQL `CLUSTERING ORDER BY`/query đúng?

**Đáp án:** Không. CQL phải thực thi trên Cassandra test, seed records có timestamps đảo thứ tự và assert read order. Unit test chỉ nên kiểm tra DTO mapping hoặc day-bucket policy.

### Bài tập 9 — Cassandra consistency level

Một single-node Cassandra container test ghi CL ONE và đọc thành công, rồi báo cáo “QUORUM dưới replica failure đã được chứng minh”. Có đúng?

**Đáp án:** Không. Single node không thể mô phỏng các replica mất kết nối. Test CL/availability cần multi-node topology với replication factors và fault injection phù hợp.

### Bài tập 10 — Neo4j hướng quan hệ

Một Cypher query viết nhầm `(order)-[:PLACED]->(customer)` thay vì `(customer)-[:PLACED]->(order)`. Mock `Record` luôn trả order ID mong muốn. Vì sao test xanh?

**Đáp án:** Mock không thực thi Cypher. Seed graph thật với quan hệ có hướng đúng, chạy adapter query và kiểm tra chiều ngược không match.

### Bài tập 11 — `MERGE` và uniqueness

Hai concurrent requests cùng tạo một node theo business key, nhưng test chỉ gọi một `MERGE` trên graph trống. Có đủ không?

**Đáp án:** Chưa. Cần uniqueness constraint thực theo schema và test concurrent writers nếu duplicate risk quan trọng. `MERGE` đơn luồng không chứng minh concurrent uniqueness trong mọi trường hợp.

### Bài tập 12 — Transaction rollback

Mock Mongo transaction nhận hai commands; command thứ hai ném exception; code gọi `abortTransaction`. Có chứng minh command đầu không còn dữ liệu không?

**Đáp án:** Chưa. Verify gọi abort chứng minh nhánh code; cần transaction integration với server thật rồi dùng independent readback xác minh không có partial commit.

### Bài tập 13 — Redis pipeline được coi là transaction

Một test fake pipeline xử lý mọi `SET` trong Java synchronized block, khi một lệnh lỗi nó khôi phục Map. Hệ thực dùng Redis pipeline. Test có đáng tin?

**Đáp án:** Không. Redis pipeline không có rollback như fake. Test Redis thật với một command WRONGTYPE giữa hai writes, đọc từng reply và trạng thái cuối.

### Bài tập 14 — Timeout sau commit

App gọi `INCR`, server thực thi nhưng client mất ACK. Mock khi timeout trả “chưa cập nhật”, app retry. Điều gì có thể sai?

**Đáp án:** Counter tăng hai lần. Test phải bảo vệ unknown outcome/replay bằng event ID/ledger hoặc thiết kế có thể recompute, và fault test lost ACK khi cần.

### Bài tập 15 — Resource cleanup

Adapter đọc Mongo cursor và mapper ném exception ở record thứ năm. Test nào nên có?

**Đáp án:** Unit test wrapper/cursor ownership có thể xác minh `close()` được gọi trong exception path; integration/load test bổ sung quan sát không rò sessions/connections/buffers. Dùng `try-with-resources` khi phù hợp.

### Bài tập 16 — Test đến cuối mới assert not found

Một integration test DELETE order rồi assert search query không thấy nó, nhưng test không kiểm tra order có từng xuất hiện trong search trước DELETE. Vấn đề?

**Đáp án:** Test có thể pass vì search chưa được seed, sai key hoặc chưa refresh. Cần positive control ban đầu, source delete, await target/tombstone revision rồi kiểm tra không hồi sinh sau replay.

### Bài tập 17 — CI thiếu Docker

Một PR có 100 unit tests PASS, nhưng Testcontainers bị skip vì Docker unavailable. Có thể báo “mọi adapter tests PASS” không?

**Đáp án:** Không. Phải báo nhóm integration chưa chạy/skipped và cấu hình CI có runtime tương thích để thực thi trước release. Không biến omitted tests thành passed tests.

### Bài tập 18 — Có nên tạo một fake full MongoDB?

Một developer đề nghị viết fake hỗ trợ query filters, indexes, transactions, change streams để integration tests chạy nhanh hơn. Khi nào đây là hướng xấu?

**Đáp án:** Khi fake phải tái tạo database semantics phức tạp, dễ lệch source of truth và tạo false confidence. Unit test pure helpers/ports; dùng MongoDB thật bằng Testcontainers cho behaviors của Mongo.

### Bài tập 19 — Test schema migration

Production áp unique index qua deployment script, nhưng test tạo MongoDB trống không có index và chỉ test mapper. Điều gì còn thiếu?

**Đáp án:** Fixture integration cần chạy migrations/index creation hoặc xác minh schema tương đương; test duplicate keys và đổi phiên bản dữ liệu. Nếu test bỏ qua schema, bug có thể chỉ xuất hiện khi deploy.

### Bài tập 20 — Assertion chặt chẽ quá mức

Sau refactor adapter từ `first()` sang `iterator()`, tất cả mocks thất bại dù data contract giữ nguyên. Đây là điều gì?

**Đáp án:** Test bị gắn với API chain/implementation. Dùng contract/state assertions tại real DB; chỉ verify method calls khi đó là một requirement độc lập.

### Bài tập 21 — Test security với một tenant

Tất cả fixtures chỉ có tenant t1. Test gọi `findSummary("t1","O-108")` và nhận đúng. Có đủ chống cross-tenant leakage?

**Đáp án:** Không. Cần dữ liệu cùng business ID ở t2 và ít nhất một negative tenant test qua adapter thực; kiểm tra error path không biến permission denial thành empty.

### Bài tập 22 — Nhiều test dùng một collection

Hai integration tests chạy song song, đều gọi `deleteMany({})` trong cùng collection, đôi khi fail. Nên thêm retry bao nhiêu lần?

**Đáp án:** Không sửa gốc bằng retry. Isolate data theo database/collection/namespace hoặc khóa shared fixture, giữ cleanup scoped; đừng khiến test phá dữ liệu nhau.

### Bài tập 23 — p99 trong container nhỏ

Một test MongoDB container trên laptop có 50 documents đạt 5 ms, team công bố p99 production dưới 10 ms ở 100k QPS. Có cơ sở?

**Đáp án:** Không. Correctness integration không đại diện topology, data size, write load, network hoặc throughput. Load/staging test riêng với dataset/phân phối thật và SLO.

### Bài tập 24 — Count-only CDC validation

CDC projector từ MongoDB sang Neo4j có cùng số nodes như source, test PASS. Nhưng một relationship đã xóa vẫn ở graph. Sai ở đâu?

**Đáp án:** Count nodes không kiểm tra relationships hoặc tombstone correctness. Test event delete, graph traversal, relationship count/IDs/revisions và replay sau restart.

### Bài tập 25 — Tối ưu test suite

Nhóm muốn chạy 2.000 integration tests Testcontainers mỗi PR, trong đó 1.800 chỉ kiểm tra mapper null field. Nên làm gì?

**Đáp án:** Chuyển pure mapper/policy tests về JUnit unit nhanh; giữ integration cho query/index/codec/consistency/transaction semantics thực. Có small deterministic fixtures, container reuse với isolation, và full fault/performance run theo lịch.

## 29. Checklist trước khi gọi một NoSQL adapter là đã được kiểm thử

### 29.1. Phạm vi và trách nhiệm

1. **Port contract:** Mỗi method có định nghĩa rõ present/empty/conflict/error, tenant scope, types và consistency?
2. **Subject under test:** Mỗi test xác định rõ đang thử service, mapper/policy hay adapter implementation?
3. **Test double:** Stub/mock/fake chỉ thay phần không cần kiểm chứng, không tự trả “đáp án” của query đang test?
4. **Unit logic:** Key encoding, field mapping, null/missing, time/Decimal/ID precision có pure unit tests?
5. **Vendor semantics:** Unique constraints, TTL, LWT, Cypher, transactions được thử bằng server/engine thật?
6. **Contract suite:** Port chung được kiểm tra qua mọi implementation quan trọng, không ép vendor semantics khác nhau thành một fake?
7. **Interaction assertions:** Chỉ verify method calls khi đó là yêu cầu quan sát độc lập, không trói test vào query chain?
8. **Negative control:** Test không chỉ có happy path; có missing, stale, duplicate, wrong tenant và malformed data?

### 29.2. Đặc thù từng kho

9. **MongoDB:** Thực sự kiểm tra `find` filter, `_id` codec, projection và mapper trên collection thật?
10. **MongoDB writes:** Có test `matchedCount=0`, duplicate key/unique index và version conflicts?
11. **MongoDB transactions:** Khi business đòi atomicity, có abort/commit readback trên topology hỗ trợ?
12. **Redis:** TTL/server expiration được kiểm chứng, không chỉ `Map` fake hoặc fake Java clock?
13. **Redis commands:** `SET NX`/`INCR`/pipeline/`WATCH` hoặc Lua được test đúng nếu logic phụ thuộc chúng?
14. **Cassandra:** CQL partition/clustering/schema, codecs/paging và LWT được chạy trên Cassandra thật?
15. **Cassandra CL:** Các tuyên bố về multi-replica consistency/failure có multi-node tests hoặc staging evidence?
16. **Neo4j:** Cypher direction, labels, tenant filter, constraints/`MERGE`, transaction rollback được kiểm chứng?
17. **Graph data:** Có cycles, repeated relationships, fan-out/supernodes theo use case?
18. **Derived stores:** Nếu cache/search/graph nhận CDC, có tests replay, delete và source revision không ghi lùi?

### 29.3. Lỗi, khôi phục và bảo mật

19. **Errors:** Permission/network/schema errors không bị biến thành missing result?
20. **Retry:** Có max attempts/deadline, backoff/jitter, cancellation và permanent error handling?
21. **Unknown outcome:** Timeout sau server commit được xem là có thể đã ghi; replay an toàn?
22. **Idempotency:** Insert/upsert/increment/delete có stable IDs, version/ledger phù hợp khi có retries?
23. **Concurrency:** Những invariants cần atomicity được thử bằng multi-client DB tests?
24. **Resources:** Cursor/session/transaction/connection được đóng cả trên exception/cancellation?
25. **ACL/tenant:** Có positive/negative control trên dữ liệu thật, không dùng một tenant duy nhất?
26. **Test data:** Dùng synthetic fixture, không log PII/secrets và cleanup chỉ trong namespace test?

### 29.4. Vận hành và chất lượng suite

27. **Schema:** Test fixture chạy schema/index/migrations tương đương production?
28. **Environment:** DB image/driver versions được pin, Docker readiness và topology limits đã ghi?
29. **Parallel isolation:** Không phụ thuộc execution order, không dùng global DB state gây flake?
30. **CI evidence:** Tách PASS/FAIL/SKIPPED theo unit/integration/fault; không coi test chưa chạy là PASS?
31. **Mutation value:** Bỏ tenant predicate, TTL hoặc version guard phải khiến ít nhất một test thất bại?
32. **Eventual assertions:** Dùng deadline/await và kiểm tra initial state, không sleep cứng hoặc wait vô hạn?
33. **Performance:** Có workload riêng cho size/skew/throughput, không lấy 5 records trên laptop làm SLO?
34. **Failure runbook:** Có test mất kết nối, crash/replay, failover và dữ liệu stale theo phạm vi phù hợp?
35. **Documentation:** Mỗi test quan trọng ghi rõ nó **chứng minh** điều gì và **không** chứng minh điều gì?

**Tiêu chí hoàn thành:** Một adapter không cần hàng nghìn mocks; nó cần những tests đúng chỗ, trong đó các **bất biến mà server quyết định** được kiểm chứng bằng server thật, còn logic ứng dụng được unit test nhanh và dễ đọc.

## 30. Nguồn tham khảo và kết luận

### 30.1. Tài liệu kỹ thuật chính thức để đối chiếu

Các API, lifecycle và tính năng test thay đổi theo driver/server/version. Khi triển khai thật, kiểm tra tài liệu ứng với dependency và image đang dùng:

- [JUnit 5 User Guide](https://junit.org/junit5/docs/current/user-guide/) — unit/integration test lifecycle, assertions và extensions.
- [Mockito Documentation](https://site.mockito.org/) — stubbing, verify và giới hạn test doubles.
- [Testcontainers Java](https://java.testcontainers.org/) — JUnit integration, MongoDB/Redis/Cassandra/Neo4j modules, Docker requirements và container lifecycle.
- [MongoDB Java Sync Driver](https://www.mongodb.com/docs/drivers/java/sync/current/) — typed BSON filters, CRUD, result counts, transactions và error behavior.
- [MongoDB Manual — Indexes](https://www.mongodb.com/docs/manual/indexes/) — unique constraints, index semantics.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — transactional guarantees và limitations.
- [Lettuce Reference Guide](https://redis.github.io/lettuce/) — Redis Java clients, connection lifecycle, futures và commands.
- [Redis Transactions](https://redis.io/docs/latest/develop/using-commands/transactions/) — `MULTI/EXEC`, `WATCH` và errors.
- [Redis Key Expiration](https://redis.io/docs/latest/develop/use/keyspace/) — keys, expiration và TTL theo version.
- [Apache Cassandra Documentation](https://cassandra.apache.org/doc/latest/) — CQL schema, partitions, consistency và LWT.
- [Apache Cassandra Java Driver Documentation](https://docs.datastax.com/en/developer/java-driver/4.17/) — prepared statements, codecs, paging và session lifecycle (version-specific).
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/) — sessions/transactions/results và managed retries.
- [Neo4j Cypher Manual](https://neo4j.com/docs/cypher-manual/current/) — `MATCH/MERGE`, constraints, transaction behavior.
- [Awaitility](https://github.com/awaitility/awaitility) — eventual assertions với deadline và polling.
- [OpenTelemetry](https://opentelemetry.io/docs/) — instrumentation giúp kiểm chứng latency/error/resource trong integration/staging.

Tài liệu xác định điều API **có thể làm**, nhưng không thay kết quả integration tests trong environment của dự án. Các snippets Java trong bài sử dụng API phổ biến của JUnit 5, MongoDB Java Sync Driver, Lettuce, Cassandra Java Driver 4.x, Neo4j Java Driver và Testcontainers; production build phải khóa phiên bản, thêm đúng dependencies, bảo vệ credentials và chạy tests trong môi trường được phép.

### 30.2. Quy tắc ra quyết định một phút

~~~text
Điều tôi muốn chứng minh do ai quyết định?

Ứng dụng (mapping, validation, key, retry policy):
    -> Pure unit test / stub business port.

Driver + database (query, index, TTL, transaction,
                     LWT, traversal, write result):
    -> Adapter integration test với DB thật.

Hệ phân tán (failover, lag, retries, replication,
              CDC, large workload):
    -> Multi-node/staging/fault/performance test.

Có thể dùng mock:
    khi mock chỉ thay dependency ngoài hành vi
    mà test đang chứng minh.

Không được:
    để mock tự định nghĩa semantics của database
    rồi gọi đó là bằng chứng adapter hoạt động đúng.
~~~

### 30.3. Kết luận

**Kiểm thử đơn vị adapter mà không mô phỏng quá mức hành vi kho lưu trữ** không có nghĩa bỏ unit test hoặc phải luôn chạy database cho mọi assertion. Nó có nghĩa **đặt ranh giới kiểm thử đúng với quyền sở hữu hành vi**:

- Unit test **logic Java sở hữu**: mapper, key codec, policy, validation, error classification, orchestration qua business ports.
- Adapter integration test **hành vi driver và kho sở hữu**: MongoDB filters/indexes/transactions, Redis TTL/atomic commands, Cassandra CQL/partition/LWT, Neo4j Cypher/traversal/constraints.
- Fault/system test **hành vi phân tán**: lost acknowledgements, concurrency, retry, lag, failover, delete/replay và performance.

Một mock rất chi tiết có thể trông “chắc chắn” vì mọi lời gọi đều được verify, nhưng nó vẫn có thể bỏ qua lỗi quan trọng nhất: **truy vấn thực sự chọn nhầm tenant, dữ liệu bị ghi đè, cache không hết hạn hoặc transaction không rollback như nghiệp vụ tưởng**.

**Bộ test đáng tin là bộ test khiến một thay đổi làm sai invariant thực sự bị phát hiện**, đồng thời đủ nhanh, rõ ràng và độc lập để developers tự tin refactor Java adapter mà không bị giam vào thứ tự gọi method nội bộ. Đó là nền tảng để kiểm thử kết nối NoSQL trong một ứng dụng có thể vận hành lâu dài.
