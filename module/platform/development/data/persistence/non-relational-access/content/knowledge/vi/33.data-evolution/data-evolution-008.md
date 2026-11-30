# Đối chiếu kết quả khi chuyển sang client hoặc thư viện truy cập khác

## 1. Bối cảnh và mục tiêu

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập NoSQL qua các driver và thư viện cho những mô hình **document (MongoDB)**, **key-value (Redis)**, **wide-column (Cassandra)** và **graph (Neo4j)**. Khi nâng cấp driver, đổi thư viện, chuyển từ JDBC-like API đồng bộ sang bất đồng bộ hoặc thêm lớp mapping, chương trình có thể vẫn biên dịch và kết nối thành công nhưng không còn trả kết quả có cùng ý nghĩa.

Ví dụ hai thư viện cùng đọc đơn hàng O-42. Một thư viện đọc số tiền ở dạng long theo đơn vị tiền nhỏ nhất; thư viện khác ánh xạ qua BigDecimal. Hai giá trị có thể tương đương nghiệp vụ dù khác kiểu Java. Ngược lại, nếu thư viện mới làm tròn sai số tiền, tự chuyển thời điểm sang múi giờ khác, biến trường thiếu thành chuỗi rỗng hoặc trả nhầm dữ liệu tenant, việc so sánh chỉ kiểm tra có response sẽ không phát hiện lỗi.

Các loại khác biệt khác gồm:

- **Codec/serializer:** BSON UUID, Decimal128, Redis bytes/JSON, CQL decimal/UDT, Neo4j value types.
- **Đọc và phân trang:** thứ tự ngầm định, page state, cursor/lazy result, batch size và kết quả chưa được tiêu thụ hết.
- **Tính nhất quán:** read preference, consistency level, bookmark, transaction và trạng thái replica.
- **Ghi:** upsert, unique constraint, conditional update, số bản ghi bị thay đổi và khả năng retry.
- **Lỗi:** timeout, duplicate key, version conflict và commit chưa rõ có thể được ánh xạ khác nhau.
- **Vận hành:** connection pool, retry, thread, timeout và p99 latency thay đổi vì mặc định của thư viện.

Mục tiêu của chương **Tiến hóa dữ liệu** là tạo quy trình **kiểm chứng tương đương theo hợp đồng nghiệp vụ**, không yêu cầu hai kết quả phải giống từng byte. Sau bài này, người học có thể xác định contract, chuẩn hóa giá trị, xây golden fixtures, differential tests, shadow reads, canary, báo cáo sai khác và kế hoạch rollback an toàn.

## 2. Định nghĩa tương đương theo hợp đồng

Hai client được xem là tương đương đối với một thao tác khi chúng tạo ra **những quan sát được phép giống nhau** từ cùng trạng thái dữ liệu và điều kiện thực thi. Quan sát không chỉ là đối tượng trả về, mà còn gồm những tác động được ghi nhận và lỗi.

| Khía cạnh | Hợp đồng cần xác minh | Ví dụ sai khác |
| --- | --- | --- |
| Tập bản ghi | Đúng ID, tenant, điều kiện lọc | Bỏ sót đơn CANCELLED |
| Field nghiệp vụ | Giá trị, kiểu có ý nghĩa, version | Decimal mất phần lẻ |
| Presence | Missing, null, false và rỗng | Thiếu discount thành 0 |
| Sắp xếp | Thứ tự và tie-breaker ổn định nếu có yêu cầu | Trang 2 lặp bản ghi của trang 1 |
| Read consistency | Thấy giá trị theo mức cam kết đã chọn | Đọc replica chậm hơn hợp đồng |
| Ghi | Đúng số hiệu ứng và điều kiện nguyên tử | Retry trừ tồn kho hai lần |
| Lỗi | Phân biệt not found, conflict, timeout | Timeout bị coi là chưa ghi |
| Tài nguyên | Đóng cursor/session, giới hạn in-flight | Leak connection sau nhiều truy vấn |
| Hiệu năng | p95/p99, throughput và error trong ngân sách | Đọc đúng nhưng p99 tăng gấp ba |

Phân biệt ba mức:

1. **Tương đương biểu diễn:** cùng bytes hoặc cùng JSON/BSON shape. Dùng khi cần kiểm tra serialization chính xác, nhưng dễ báo lỗi giả vì thứ tự field và kiểu số.
2. **Tương đương nghiệp vụ:** sau chuẩn hóa theo quy tắc đã định, các field và quan hệ có cùng ý nghĩa.
3. **Tương đương vận hành:** các bất biến vẫn đúng khi đồng thời, lỗi mạng, failover và dữ liệu lớn; latency và tài nguyên chấp nhận được.

Không coi client mới tương đương hoàn toàn chỉ vì một smoke test đọc một bản ghi PASS.

### Hợp đồng mẫu cho dịch vụ đơn hàng

| Operation ID | Kết quả nghiệp vụ | Điều kiện không được thay đổi |
| --- | --- | --- |
| order_find_by_id | Một đơn theo id/tenant hoặc NOT_FOUND | Không lẫn tenant; số tiền và version đúng |
| orders_list_by_status | Danh sách đơn có phân trang | Filter đúng, sort có tie-breaker |
| catalog_cache_get | Giá trị cache hoặc cache miss | Codec và TTL đúng chính sách |
| inventory_reserve | Giữ hàng nếu còn đủ, theo requestId | Không âm, không trừ hai lần |
| order_events_by_month | Các event trong partition tháng | Đọc đủ page, thứ tự clustering hợp đồng |
| customer_orders_graph | Các node/relationship theo tenant | Đúng direction, endpoint và properties |

Hãy xác định **phạm vi so sánh**. Một endpoint có thể được phép trả danh sách không thứ tự; khi đó có thể so đa tập các bản ghi. Nhưng nếu API hứa thứ tự theo createdAt và id, phải giữ đúng thứ tự.

## 3. Xác định bề mặt thay đổi và baseline

Một bản chuyển đổi có thể là nâng phiên bản MongoDB Java Driver, đổi Redis Lettuce sang Jedis, thay dòng Cassandra Java Driver hoặc chuyển một phần Neo4j Java Driver trực tiếp sang Spring Data Neo4j. Mỗi thay đổi có rủi ro khác nhau. Cần ghi rõ:

- Phiên bản **JDK/JRE**, Spring hoặc framework khác, BOM/dependency graph, driver/client, server, giao thức và topology.
- Mã hóa dữ liệu: BSON codecs, UUID representation, serializers, CQL codecs, Cypher mapping, key naming.
- Cấu hình transaction, read/write concern, consistency level, timeout, retry, pool và node routing.
- Feature thực sự được dùng: cursor, aggregation, pipeline, LWT, Lua, conditional write, graph traversal, change stream.
- Baseline về số thao tác/giây, tỷ lệ lỗi, histogram latency, retry và số tài nguyên đang sử dụng.

**Hỗ trợ chính thức và PASS test là hai khái niệm khác nhau.** Phiên bản phải được kiểm tra với dải hỗ trợ của nhà cung cấp; test PASS chỉ chứng minh những tình huống đã chạy ở đúng cấu hình. Không suy ra tương thích server từ số major version hoặc chỉ từ kết nối thành công.

### Chọn dữ liệu chuẩn có thể tái hiện

Tập **golden fixtures** cần độc lập với kết quả từ cả hai adapters, gồm dữ liệu giả đại diện:

- ID tồn tại, không tồn tại, cùng ID ở hai tenant, record bị soft-delete.
- Null, missing, chuỗi rỗng, boolean false, zero, Unicode, emoji, byte arrays.
- Decimal, số nguyên sát giới hạn, timestamps có mili/microsecond, UUID và timezone.
- Nested documents, arrays lớn, Redis value được mã hóa theo serializer cũ.
- Cassandra partition lớn, clustering keys, UDT, nhiều pages, TTL/tombstones.
- Neo4j graph có quan hệ nhiều hướng, node bậc cao, path/cycle, properties thiếu.
- Các trạng thái cạnh tranh và lỗi: duplicate key, version conflict, timeout và failover.

Nếu dùng output của adapter cũ làm expected duy nhất, có thể vô tình giữ nguyên bug cũ. Golden expected phải được phê duyệt dựa trên **quy tắc nghiệp vụ**, đồng thời phân loại những thay đổi hành vi có chủ đích khi thay thư viện.

## 4. Phải so sánh cùng một trạng thái dữ liệu

Trong production, hai lệnh đọc tuần tự có thể quan sát hai phiên bản khác nhau:

~~~text
Old adapter: đọc order version = 7
                  |
               Writer ghi version = 8
                  |
New adapter: đọc order version = 8
                  |
              Kết quả khác nhau
~~~

Đây có thể là thay đổi hợp lệ giữa hai lần đọc, **không phải lỗi mapping**. Để tránh đánh giá sai:

1. Trong test bắt buộc dùng fixture ổn định, không có writer cạnh tranh.
2. Khi datastore hỗ trợ snapshot/transaction read phù hợp, chọn mốc logic nhất quán.
3. Với shadow read trên dữ liệu sống, chỉ đối chiếu nếu hai kết quả có **version/checkpoint tương ứng**.
4. Nếu không thể chứng minh cùng phiên bản, phân loại **INCONCLUSIVE** thay vì MATCH/MISMATCH.
5. Đối với Cassandra/Neo4j projection, đối chiếu theo **watermark đã tiêu thụ**, không so bản nguồn mới commit với projection chưa hội tụ.

Hai thư viện có thể đọc từ những replica khác nhau vì cấu hình read preference, consistency hoặc routing. Ghi rõ cấu hình này trước khi kết luận client mới sai. Nếu cần read-after-write, hãy kiểm tra chính sách đọc/phiên được hỗ trợ ở datastore đích.

## 5. Chuẩn hóa giá trị mà không che lỗi

| Kiểu dữ liệu | Sai khác biểu diễn | Cách đối chiếu đúng |
| --- | --- | --- |
| Integer | Int32, Int64, CQL bigint, RESP integer | So theo giá trị và miền hợp lệ, phát hiện overflow |
| Decimal | Decimal128/BigDecimal/string decimal | Quy đổi theo scale nghiệp vụ hoặc minor unit; không ép sang double |
| Timestamp | Instant, Date, epoch, timezone | Chuẩn UTC và precision có ý nghĩa |
| UUID | Binary subtype, text UUID, byte order | Canonical UUID đã xác minh codec |
| Binary | Java byte[] | So bằng Arrays.equals; không dùng identity equality |
| Field presence | Missing/null/false/empty | Phân biệt trừ khi contract quy định tương đương |
| Collection | Set, list, map, ResultSet/cursor | Chỉ sắp xếp khi thứ tự không mang nghĩa |
| Graph | Internal IDs và graph entities | So business IDs, type/direction/endpoints/properties |
| TTL | Thời gian còn lại thay đổi theo thời gian | Dùng expiration policy và tolerance hợp lệ |

**Không chuẩn hóa quá mức.** Tự trim mọi chuỗi, bỏ field null, ép mọi number sang double hoặc sort mọi list để cho chúng giống nhau có thể che lỗi. SKU ab-01 và AB-01 chỉ tương đương nếu chính sách nghiệp vụ quy định không phân biệt chữ hoa/thường. Một danh sách item có thứ tự hiển thị cần so đúng thứ tự.

### Missing khác explicit null

Một record không có field coupon có thể khác với coupon hiện diện nhưng null. Với Cassandra, UNSET khi ghi còn khác với việc ghi null; với Redis, nil khác chuỗi rỗng; với MongoDB document thiếu trường khác document có field null trong một số thao tác. Có thể dùng dạng miền:

~~~text
FieldValue<T>:
    MISSING
    EXPLICIT_NULL
    VALUE(T)

OrderSnapshot:
    orderId
    status
    totalMinor
    version
    committedAt
    coupon: FieldValue<string>
    items: ordered_list<ItemSnapshot>
~~~

Chỉ gộp MISSING và EXPLICIT_NULL khi contract đã công nhận chúng tương đương. Với Decimal, BigDecimal.equals có thể phân biệt 1.0 và 1.00 do scale; dùng compareTo nếu nghiệp vụ chỉ quan tâm giá trị, hoặc setScale đúng quy tắc với RoundingMode.UNNECESSARY. Dữ liệu tiền nên ưu tiên lưu/so ở đơn vị tiền nhỏ nhất hoặc decimal chính xác.

### So đủ kết quả và thứ tự

Với MongoDB cursor, Cassandra paging, Redis reactive stream và Neo4j Result, **kết quả gọi hàm chưa chắc đã được materialize đầy đủ**. Nếu client mới chỉ tiêu thụ page đầu còn client cũ đọc hết, hai kết quả không thể coi tương đương. Khi so tập lớn, dùng digest theo chunk với canonicalization, thứ tự và ranh giới chunk ổn định; đếm toàn bộ phần tử, theo dõi lỗi giữa chừng và đóng tài nguyên.

## 6. Cô lập thư viện bằng adapter

~~~text
             Java business service
                     |
              Domain contract
                OrderReader
                     |
           +---------+---------+
           |                   |
           v                   v
     OldClientAdapter    NewClientAdapter
           |                   |
       Old driver           New driver
           |                   |
           +---------+---------+
                     |
                Datastore
                     |
                 Normalize
                     |
                 Compare
                     |
          Metrics / redacted report
~~~

Adapter nên trả **domain DTO** ổn định thay vì để Document, Row, Redis response hoặc Neo4j Node tràn lên tầng nghiệp vụ. Hai implementation chia sẻ một **interface và contract test**, nhưng cần có đủ đường mapping độc lập để phát hiện khác biệt giữa thư viện cũ và mới.

### Ví dụ Java 17+ để so domain result

~~~java
import java.time.Instant;
import java.util.List;
import java.util.Objects;

public final class OrderComparison {
    public enum FieldKind {
        MISSING, EXPLICIT_NULL, VALUE
    }

    public record FieldValue<T>(FieldKind kind, T value) {
        public FieldValue {
            Objects.requireNonNull(kind);
            if (kind == FieldKind.VALUE && value == null) {
                throw new IllegalArgumentException("VALUE needs data");
            }
            if (kind != FieldKind.VALUE && value != null) {
                throw new IllegalArgumentException("Non-value must be null");
            }
        }

        public static <T> FieldValue<T> missing() {
            return new FieldValue<>(FieldKind.MISSING, null);
        }

        public static <T> FieldValue<T> explicitNull() {
            return new FieldValue<>(FieldKind.EXPLICIT_NULL, null);
        }

        public static <T> FieldValue<T> of(T value) {
            return new FieldValue<>(FieldKind.VALUE, value);
        }
    }

    public record Item(String sku, int quantity) {}

    public record OrderSnapshot(
        String orderId,
        String status,
        long totalMinor,
        String currency,
        long version,
        Instant committedAt,
        FieldValue<String> coupon,
        List<Item> items
    ) {
        public OrderSnapshot {
            items = List.copyOf(items);
        }
    }

    public record ReadResult(boolean found, OrderSnapshot value) {
        public ReadResult {
            if (found != (value != null)) {
                throw new IllegalArgumentException("Invalid result");
            }
        }
    }

    public interface OrderReader {
        ReadResult find(String orderId);
    }

    public static boolean equivalent(ReadResult baseline,
                                     ReadResult candidate) {
        return Objects.equals(baseline, candidate);
    }

    private OrderComparison() {}
}
~~~

Các record sử dụng value equality sau khi adapter đã chuyển kiểu đúng quy tắc. Ví dụ giả định totalMinor là số nguyên tiền nhỏ nhất và items có thứ tự. Nếu quy tắc khác, phải sửa comparator theo contract chứ không tự biến mọi cấu trúc thành chuỗi JSON để so.

Trong integration test dùng fixture ổn định:

~~~java
// Hai adapters triển khai cùng OrderReader.
void compareReaders(OrderComparison.OrderReader oldReader,
                    OrderComparison.OrderReader newReader,
                    String fixtureOrderId) {
    var baseline = oldReader.find(fixtureOrderId);
    var candidate = newReader.find(fixtureOrderId);
    org.junit.jupiter.api.Assertions.assertEquals(baseline, candidate);
}
~~~

Test này chưa kiểm pagination, retry hay side effect; cần các test độc lập cho từng nhóm. Nếu hai adapters cùng trả sai giống nhau thì differential test vẫn PASS, nên luôn có golden expected độc lập.

## 7. Shadow read trên tải thật

**Shadow read** là lấy một phần thao tác đọc thật qua adapter mới để so sánh, trong khi adapter cũ vẫn quyết định kết quả trả cho người dùng:

~~~text
API request --> Old adapter --> Response to user
                    |
                    +-- sample (bounded)
                            |
                            v
                       New adapter
                            |
                      Normalize values
                            |
                    Compare if same version
                            |
                    Safe metric / report
~~~

Nguyên tắc:

- Chỉ shadow **read không có side effect**; không chạy lại thao tác trừ tồn kho hoặc tạo đơn.
- Shadow được giới hạn concurrency, deadline, queue, kích thước kết quả và tỷ lệ sampling. Không để nó kéo dài thời gian trả primary response.
- Chỉ đánh giá kết quả nếu có thể xác minh cùng snapshot/version; write race hoặc replica lag không rõ phải là **INCONCLUSIVE**.
- Đọc đủ dữ liệu theo contract, hủy/đóng cursor và session; tránh mất tài nguyên ở đường shadow.
- Dùng feature flag/kill switch để ngừng shadow khi tăng tải hoặc tỷ lệ lỗi vượt ngưỡng.
- Không log nguyên query, ID người dùng, BSON document, Redis value hay stack trace có thông tin nhạy cảm.

| Trạng thái | Ý nghĩa |
| --- | --- |
| MATCH | Kết quả tương đương sau chuẩn hóa và có cùng trạng thái so |
| MISMATCH | Sai khác dữ liệu đã được xác nhận |
| INCONCLUSIVE | Không đủ mốc/snapshot; có thể do concurrent update |
| SHADOW_ERROR | Client mới lỗi hoặc timeout |
| SKIPPED | Không lấy mẫu hoặc vượt quota |

Không tính MATCH / tổng shadow hoàn tất là tỷ lệ tương đương toàn hệ thống nếu sampling bỏ qua hot keys, payload lớn hoặc các thao tác hiếm nhưng quan trọng.

## 8. Các điểm đối chiếu riêng của từng datastore

### 8.1. MongoDB: driver, Spring Data và BSON

Khi nâng MongoDB Java Driver hoặc chuyển từ driver trực tiếp sang Spring Data MongoDB, cần kiểm tra:

| Nhóm | Tình huống kiểm chứng |
| --- | --- |
| Identifier | ObjectId, String, UUID representation, mapping trường _id |
| Số và thời gian | BSON Int32/Int64, Decimal128, Date, UTC, precision |
| Presence | Trường không tồn tại, null, default, collection mapping |
| Filter/aggregation | Field naming, enum serialization, collation, aggregation pipeline |
| Sort/pagination | Sort có tie-breaker, skip/limit, cursor, batch size |
| Ghi | Upsert, matchedCount, modifiedCount, unique index, bulk result |
| Transaction | ClientSession, retryable writes, commit unknown, read/write concern |
| Routing | Read preference, replica lag, causal session, pool lifecycle |

Ví dụ một truy vấn danh sách đơn được định nghĩa có thứ tự:

~~~javascript
db.orders.find({
  tenantId: "tenant-fixture",
  status: "PAID"
}).sort({
  createdAt: -1,
  _id: 1
}).limit(50);
~~~

Nếu không có ORDER BY hoặc sort rõ ràng, MongoDB không bảo đảm mọi query luôn có một thứ tự cố định. Khi hai thư viện trả cùng tập nhưng khác thứ tự không được quy định, cần sửa **test contract** trước khi quy cho driver mới. Với dữ liệu đang thay đổi, skip/limit có thể bỏ/trùng record giữa các page; hãy so trên snapshot ổn định hoặc dùng phân trang theo khóa phù hợp.

**BSON codec** cần được thử trên dữ liệu cũ. Một thư viện có thể ánh xạ Decimal128 sang BigDecimal, thư viện kia qua Double làm sai số tiền; UUID representation và serializer cũng có thể khác. Dùng bộ test golden có những giá trị biên để phát hiện lỗi. Mặc dù dữ liệu đọc giống nhau, cấu hình read preference và write concern mới vẫn có thể làm thay đổi hành vi khi replica chậm hoặc failover.

Đối với thao tác ghi, kiểm tra cả **trạng thái cuối của document** và thông tin trả về. ModifiedCount = 0 do không có thay đổi không giống timeout khi trạng thái commit chưa rõ; driver mới không được biến mọi kết quả khác 1 thành lý do retry vô điều kiện.

### 8.2. Redis: Lettuce, Jedis, Spring Data Redis và codec

Redis trả các giá trị theo giao thức và dữ liệu bytes/key. Mỗi Java client có thể dùng serializer, connection và cách diễn giải response khác nhau. Các vấn đề thường gặp:

- Key được encode khác khiến client mới không tìm thấy key cũ dù tồn tại trong Redis.
- String/JSON/binary value được decode thành kiểu Java khác; nil bị nhầm với chuỗi rỗng.
- Spring Data Redis dùng key/value serializer cấu hình riêng; thay serializer có thể làm toàn bộ cache hiện hữu bị miss.
- RESP2/RESP3 và các command/module có thể cho kiểu response khác nhau nếu các phiên bản hỗ trợ tính năng tương ứng.
- Pipelining, transaction, blocking command và async API có các quy tắc callback/connection khác nhau.
- Redis Cluster cần redirection, hash slot đúng và kiểm tra multi-key command.

| Operation | Dữ liệu cần so | Điều kiện đi kèm |
| --- | --- | --- |
| GET/SET | Bytes, decoded value, nil/empty | Cùng serializer và encoding mong đợi |
| SET NX | Lệnh đã áp dụng hay không | Cùng key, tranh chấp, TTL và retry |
| TTL | Hết hạn đúng chính sách | Có độ trễ đo; không ép TTL còn lại trùng tuyệt đối |
| Pipeline | Số lượng/giá trị response | Không đảo vị trí hoặc bỏ sót |
| SCAN | Tập key trong phạm vi | Không giả định thứ tự; xử lý duplicate |
| Failover | Reconnect, trạng thái ghi theo hợp đồng | Không lặp side effect |

**Redis SCAN không cung cấp snapshot nhất quán trên tập đang thay đổi và có thể trả phần tử trùng.** Nếu cần so tập key, phải cố định dữ liệu phù hợp, xử lý loại trùng và chấp nhận thứ tự không xác định. Nếu Redis chỉ là cache, một client hit dữ liệu cũ trong khi client kia miss rồi đọc nguồn mới không phải bằng chứng codec sai; tách kiểm thử codec khỏi kiểm thử cache coherence.

### 8.3. Cassandra: CQL driver, paging và consistency

Khi đổi phiên bản Cassandra Java Driver hoặc lớp truy cập CQL, cần xem các khác biệt như API Session/CqlSession, codec, PreparedStatement, BoundStatement, null/unset, ResultSet và paging.

| Phần | Kiểm thử trọng tâm |
| --- | --- |
| Session | Khởi tạo CqlSession dài hạn, local datacenter, auth/TLS |
| CQL types | uuid/timeuuid, timestamp, decimal, UDT, tuple, collections |
| Bound values | Thứ tự bind, null và unset khi INSERT/UPDATE |
| Paging | Đọc đủ trang, paging state, giới hạn result |
| Clustering | Thứ tự và điều kiện WHERE theo partition |
| Consistency | LOCAL_QUORUM/ONE, serial consistency, replica lag |
| LWT | IF NOT EXISTS, IF version, wasApplied |
| Fault behavior | Retry, speculative execution, timeout, unknown commit |

Ví dụ Java Driver 4.x ở mức phương thức repository (giả định session, customerId, monthBucket và hàm collectNormalizedOrder có sẵn):

~~~java
PreparedStatement ps = session.prepare(
    "SELECT order_id, status, version " +
    "FROM orders_by_customer_month " +
    "WHERE customer_id = ? AND month_bucket = ?"
);

BoundStatement statement = ps.bind(customerId, monthBucket)
    .setPageSize(200);

ResultSet result = session.execute(statement);
for (Row row : result) {
    // Iterator đồng bộ tải các page tiếp theo khi cần.
    collectNormalizedOrder(row);
}
~~~

Đoạn này là ví dụ tích hợp, không phải class độc lập. Với AsyncResultSet, phải yêu cầu và chờ **các page tiếp theo** bằng API bất đồng bộ tương ứng. Hai client trả đúng 200 hàng đầu nhưng client mới không lấy các trang sau vẫn là mismatch nghiêm trọng.

Khi test conditional write, phân biệt **wasApplied = false**, timeout và kết quả commit không chắc chắn. Secondary index không mặc nhiên là unique constraint. Đọc cùng partition nhưng khác consistency level hoặc qua replica chưa hội tụ có thể cho kết quả khác vì trạng thái quan sát, nên ghi rõ policy của cả hai adapters.

### 8.4. Neo4j: direct driver, framework repository và graph

Thay Neo4j Java Driver trực tiếp bằng lớp repository hoặc mapping có thể làm thay đổi cách materialize node, quan hệ, entity fields và transaction. Kiểm tra:

- Tập **nodes**, labels, properties, và tập **relationships** cùng type/direction/endpoints.
- Đường duyệt graph và số hàng trung gian; kết quả query có ORDER BY hay không.
- Cypher parameter binding, schema constraints và tên field được mapping.
- Cách sử dụng Driver, Session, managed transaction, bookmark và routing.
- Lazy loading, độ sâu nạp quan hệ và kết quả được tiêu thụ toàn bộ.

Ví dụ truy vấn có định danh nghiệp vụ và sắp xếp xác định:

~~~cypher
MATCH (o:Order {id: $orderId})-[r:PLACED_BY]->(c:Customer)
RETURN o.id AS orderId,
       type(r) AS relationshipType,
       c.id AS customerId
ORDER BY customerId;
~~~

Không đối chiếu hai graph bằng **internal node/relationship ID** vì chúng không phải khóa nghiệp vụ ổn định qua thay đổi topology, restore hoặc import. Hai graph có cùng số node nhưng quan hệ nối sai khách hàng là một mismatch cần phát hiện. Managed transaction có thể retry callback khi lỗi tạm thời; mọi side effect ngoài database trong callback phải được kiểm soát.

## 9. Tránh thử hai lần thao tác ghi lên nguồn thật

Shadow read có thể an toàn khi không có side effect. Nhưng chạy cả old và new adapter để **thực hiện cùng một ghi trên cùng dữ liệu** rất nguy hiểm:

~~~text
Ban đầu: available = 10

Old adapter: decrement stock by 1 -> available = 9
New adapter: decrement stock by 1 -> available = 8

Tác động bị thực hiện hai lần, dù cả hai lời gọi đều thành công.
~~~

Đối với ghi, nên chọn một trong các phương thức:

1. **Hai bộ fixture độc lập:** old và new thực hiện cùng chuỗi thao tác trên hai dữ liệu tương đương; so trạng thái cuối, lỗi và bất biến.
2. **Replay dữ liệu thử:** phát lại yêu cầu synthetic hoặc đã làm sạch trên môi trường cách ly, có thứ tự và phụ thuộc được ghi nhận.
3. **Canary một đường ghi:** một request chọn đúng **một adapter làm primary**, không gửi cả hai tới cùng nguồn sự thật.
4. **Đối soát sau commit:** đọc lại trạng thái bằng phương thức đáng tin cậy và kiểm tra hậu điều kiện.
5. **Projection phụ:** nếu cần phát lại qua datastore khác, dùng event/outbox, idempotency và reconciliation; không giả định có transaction nguyên tử xuyên các hệ.

### Những ca ghi bắt buộc

| Ca thử | Yêu cầu |
| --- | --- |
| Duplicate key | Chỉ một bản ghi với cùng khóa nghiệp vụ |
| Version conflict | Chỉ cập nhật khi expected version còn khớp |
| Retry requestId | Cùng yêu cầu không nhân đôi hiệu ứng |
| Timeout sau commit | Không tự kết luận ghi chưa diễn ra |
| Transaction failure | Trạng thái cuối phù hợp atomicity đã cam kết |
| Failover | Retry/routing không gây ghi trùng hoặc bỏ mất ghi ngoài hợp đồng |

Nếu kết quả ghi là **không xác định** vì mất ACK, phải phân biệt với một xung đột do dữ liệu có sẵn. Driver mới có thể đổi exception type hoặc tự retry; adapter cần ánh xạ theo **ngữ nghĩa nghiệp vụ**, dựa vào error code, trạng thái và policy cụ thể thay vì chỉ so chuỗi exception message.

## 10. Bộ kiểm thử đối chiếu theo lớp

### 10.1. Contract tests

Chạy cùng bộ test trên hai implementation của OrderReader hoặc interface phù hợp. Ví dụ cho order list:

| Test | Đầu vào | Điều kiện đạt |
| --- | --- | --- |
| Filter tenant | tenant A, status PAID | Không trả đơn tenant B |
| Sort | Nhiều record cùng createdAt | Có tie-breaker ổn định |
| Pagination | Ba trang, mỗi trang 20 | Không thiếu/lặp bản ghi trên fixture |
| Missing/null | Có document thiếu coupon | Giữ đúng FieldState |
| Large result | Hàng nghìn rows/items | Đọc đủ, không giữ toàn bộ không cần thiết |
| Timeout | Server chậm vượt ngân sách | Trả trạng thái lỗi đúng, đóng tài nguyên |
| Read after write | Ghi xong đọc lại | Phù hợp mức nhất quán đã định |

### 10.2. Differential tests

Lấy cùng fixture hoặc cùng mốc snapshot, chạy hai adapters và so normalized result.

| Difference class | Dấu hiệu | Cách đánh giá |
| --- | --- | --- |
| RECORD_MISSING | New adapter không thấy record hợp lệ | Nghiêm trọng |
| EXTRA_RECORD | Trả thêm record không thuộc filter | Nghiêm trọng |
| FIELD_VALUE | Sai số tiền, status, UUID, version | Nghiêm trọng với field quan trọng |
| FIELD_PRESENCE | Missing trở thành null | Theo contract, có thể nghiêm trọng |
| ORDERING | Danh sách khác thứ tự | Sai khi contract yêu cầu sort |
| PAGINATION | Thiếu hoặc lặp giữa các page | Nghiêm trọng |
| ERROR_CATEGORY | Timeout biến thành not-found/conflict | Nghiêm trọng |
| TEMPORAL_STATE | Hai lần đọc ở version khác nhau | INCONCLUSIVE, cần mốc chung |
| PERFORMANCE | p99, RAM, pool không đạt | Chặn cutover theo SLO |

Mỗi mismatch cần có operation, loại sai khác, phạm vi dataset, phiên bản runtime và bản ghi bằng chứng có quyền truy cập phù hợp. Không đưa nguyên document, query parameters hay PII vào log tập trung.

### 10.3. Concurrency và failure tests

Chạy trên đúng datastore và topology mục tiêu:

- Hai writer cùng thay đổi một khóa hoặc một partition; thử unique và optimistic locking.
- Client mất phản hồi sau khi server đã commit rồi retry cùng requestId.
- MongoDB primary step-down; Redis Sentinel/Cluster failover; Cassandra node timeout; Neo4j writer thay đổi.
- Reactive cancellation, driver timeout, pool exhaustion và tài nguyên được giải phóng.
- Old-write/new-read và new-write/old-read trên bộ data format còn cần hỗ trợ.

Mock có thể kiểm tra mapping nhưng không chứng minh atomicity, protocol, failover hay concurrency của datastore thật.

## 11. Metrics và báo cáo sai khác

Nhóm metric cần có:

| Chỉ số | Nhãn giới hạn | Ý nghĩa |
| --- | --- | --- |
| comparison_total | operation, comparison_class | Đếm MATCH/MISMATCH/INCONCLUSIVE |
| shadow_error_total | operation, error_category | Lỗi riêng của candidate |
| shadow_skipped_total | operation, skip_reason | Đo thiếu coverage |
| client_latency | operation, adapter, outcome | p50/p95/p99 và hồi quy |
| pool_wait | datastore, adapter | Nghẽn pool, tăng độ trễ |
| retry_total | operation, adapter, category | Phát hiện khác biệt retry |
| invariant_violation_total | invariant, datastore | Lỗi correctness |

Không dùng userId, email, Redis key hoặc raw query làm metric labels; số giá trị label phải hữu hạn. Chỉ log mã hoạt động, loại mismatch, số liệu thời gian và trace ID ngẫu nhiên không chứa dữ liệu người dùng.

Ví dụ một sự kiện log an toàn:

~~~json
{
  "event": "data_access_comparison",
  "operation": "order_find_by_id",
  "old_adapter": "baseline",
  "new_adapter": "candidate",
  "comparison": "MISMATCH",
  "difference_class": "FIELD_VALUE",
  "field_group": "order_amount",
  "sampled": true
}
~~~

Không log giá trị cũ/mới của trường order_amount, vì có thể là dữ liệu khách hàng. Nếu cần điều tra một trường hợp, dùng hệ thống bằng chứng riêng có phân quyền và audit.

### Báo cáo chạy test có thể tái hiện

~~~yaml
comparison_run:
  run_id: migration-run-example
  service: DATA_PERSISTENCE_NON_RELATIONAL_ACCESS
  operation: order_find_by_id
  old_adapter: baseline
  new_adapter: candidate
  java_runtime: pinned-test-runtime
  server_topology: replica-set
  data_fixture: golden-orders-v3
  samples_attempted: 2000
  match: 1988
  mismatch: 4
  inconclusive: 5
  shadow_error: 3
  mandatory_invariants_pass: false
  result: FAIL
~~~

Đây là số giả định; **1.988 + 4 + 5 + 3 = 2.000**. Một vài sai khác ở số tiền vẫn có thể là lý do FAIL dù tỷ lệ MATCH cao. Trong thực tế cần bổ sung build hash, versions, schema, workload, thời gian, CI run, policy sampling và evidence đã làm sạch.

### Điều kiện cho phép cutover

- Không còn mismatch chưa giải thích ở những bất biến bắt buộc như tiền, tenant isolation, idempotency và trạng thái giao dịch.
- Những endpoint cho phép unordered hoặc stale có **quy tắc tương đương và mức độ trễ cụ thể**.
- Không có duplicate effects qua retry/timeout/failover trong bộ test bắt buộc.
- p95/p99, throughput, CPU, memory, pool wait và lỗi đạt ngân sách ở workload mục tiêu.
- Coverage đủ trên thao tác ít được gọi nhưng có rủi ro cao; SHADOW_ERROR, SKIPPED và INCONCLUSIVE được đo riêng.

Không đặt ngưỡng chung như 99% MATCH để tự động cho qua các mismatch mất dữ liệu tài chính.

## 12. Lộ trình chuyển đổi có kiểm soát

1. **Chốt baseline:** interface, contract, golden fixtures, bản build và configuration đang chạy.
2. **Viết adapter mới:** cùng domain API, phiên bản driver/serializer được pin và cấu hình có giải thích.
3. **Chạy integration + differential tests:** kiểm tra dữ liệu tĩnh, transaction, consistency, error mapping và topology.
4. **Shadow read có giới hạn:** old adapter vẫn là primary, candidate chỉ đọc để so; phân tích mismatch theo operation.
5. **Canary:** cho một cohort sử dụng new adapter làm primary, mỗi thao tác ghi chỉ đi qua một adapter.
6. **Ramp:** mở rộng tỷ lệ phục vụ theo các bước có mục tiêu, theo dõi bất biến, error rate, pool và p99.
7. **Cutover và giữ cửa sổ quan sát:** chỉ loại bỏ adapter cũ sau khi dữ liệu và khả năng rollback đã được kiểm chứng.

~~~text
Baseline
    |
Golden / contract / integration tests
    |
Shadow read (old is primary)
    |
Canary (new primary for selected cohort)
    |
Ramp: 5% -> 25% -> 50% -> 100%   [tỷ lệ minh họa]
    |
Verify correctness, durability, performance
    |
Retire old adapter after observation window
~~~

Mỗi giai đoạn cần điều kiện **stop**, người chịu trách nhiệm, feature flag và khả năng tắt nhanh khi phát hiện lỗi. Shadow read không được đẩy tải database vượt ngân sách.

### 12.1. Rollback mã có thể không rollback được dữ liệu

Thư viện mới có thể ghi schema hoặc định dạng khác, chẳng hạn BSON UUID khác, Redis JSON value đổi cấu trúc, CQL UDT mới hoặc property Neo4j đổi tên. Nếu phiên bản cũ không đọc được dữ liệu mà bản mới đã ghi thì chỉ cài lại JAR cũ chưa đủ.

Trước canary ghi thật, kiểm tra:

- **Old write -> New read:** client mới đọc được dữ liệu cũ.
- **New write -> Old read:** client cũ còn đọc được dữ liệu mới trong cửa sổ rollback.
- **Mixed deployment:** hai phiên bản service cùng đọc/ghi trên dữ liệu theo hợp đồng.
- **Migration/backfill:** nếu format thay đổi, có schema versioning và quy trình chuyển dữ liệu không làm mất thông tin.

Khi không thể giữ backward compatibility, phải chọn triển khai theo pha như expand/contract và công bố rõ thời điểm không còn rollback được. Không tiếp tục nâng tỷ lệ traffic nếu một bất biến quan trọng bị sai, số lần retry gây hiệu ứng trùng hoặc hiệu năng vượt SLO đã chốt.

## 13. Bài thực hành tổng hợp

Giả sử một dịch vụ đặt hàng Java đang chuyển MongoDB repository từ driver trực tiếp sang lớp mapping mới, đổi Redis client cho cache, cập nhật Cassandra driver và tổ chức lại Neo4j queries.

### Nhiệm vụ 1 — Định nghĩa contract

Xác định năm operation: **order_find_by_id**, **orders_list_by_status**, **catalog_cache_get**, **order_events_by_month**, **customer_orders_graph**. Với mỗi operation ghi đầu vào, kiểu trả về, field bắt buộc, missing/null, ordering, consistency, lỗi và deadline.

### Nhiệm vụ 2 — Chuẩn bị golden data

Tạo ít nhất 100 bản ghi phân tầng cho từng loại đọc, gồm dữ liệu rỗng, null, mã Unicode, UUID, số tiền lớn, nhiều pages, Redis bytes và graph có relationship nhiều hướng. Kỳ vọng phải được dựng theo nghiệp vụ, không đơn thuần chép output của adapter cũ.

### Nhiệm vụ 3 — Cài hai adapters và so

Mỗi adapter trả về domain DTO theo cùng contract. Chạy:

| Tình huống | Kỳ vọng |
| --- | --- |
| MongoDB Decimal128 -> domain money | Không mất độ chính xác |
| Coupon absent và null | Đúng FieldValue đã định |
| Redis GET nil và chuỗi rỗng | Không bị nhập nhằng |
| Cassandra nhiều page | Đủ record và thứ tự hợp lệ |
| Neo4j relation sai direction | MISMATCH được phát hiện |
| Hai bản ghi cùng timestamp | Sort có tie-breaker |
| Client mới timeout | SHADOW_ERROR, không phải NOT_FOUND |

### Nhiệm vụ 4 — Thử concurrent update

Cho writer đổi order từ version 7 sang 8 giữa hai lần đọc. Xác nhận comparator không tự kết luận mapping sai nếu hai adapters đọc hai version khác nhau; phân loại INCONCLUSIVE hoặc lấy dữ liệu ở cùng snapshot. Sau đó thử hai writer tranh chấp cùng requestId trong môi trường riêng.

### Nhiệm vụ 5 — Shadow và canary

Trong môi trường đã được phép, shadow 1% các thao tác **read-only** có giới hạn concurrency, queue và deadline. Đếm riêng MATCH/MISMATCH/INCONCLUSIVE/SHADOW_ERROR/SKIPPED. Sau khi đạt tiêu chí, canary 5% request qua adapter mới, không dual write cùng nguồn. Các tỷ lệ này chỉ minh họa cách điều phối.

### Nhiệm vụ 6 — Thử rollback và xuất báo cáo

Ghi dữ liệu thử bằng adapter mới, đọc bằng adapter cũ và ngược lại. Mô phỏng canary thất bại, quay feature flag về bản cũ, kiểm tra dữ liệu và read/write. Lập báo cáo về version, test run, sai khác, latency, bất biến, kết quả rollback và những rủi ro còn lại.

### Tiêu chí chấp nhận

| Hạng mục | Điều kiện đạt |
| --- | --- |
| Contract | Đầu vào, đầu ra, missing/null, sort và error semantics rõ |
| Data mapping | Không sai số tiền, thời gian, UUID, bytes và graph relations |
| Differential test | Không có mismatch chưa giải thích tại các bất biến trọng yếu |
| Concurrency | Không gán nhầm sự khác nhau về version thành lỗi adapter |
| Ghi | Không dual side effect; retry và conditional write đúng |
| Quan sát | Metric đầy đủ, log không lộ dữ liệu nhạy cảm |
| Hiệu năng | Tail latency, timeout, pool và RAM trong ngân sách |
| Rollback | Dữ liệu mới và cũ được xử lý đúng trong các trạng thái rollout |
| Bằng chứng | PASS/FAIL/INCONCLUSIVE/NOT_RUN được phân biệt và truy vết |

## 14. Sai lầm thường gặp

**So chuỗi JSON nguyên văn:** khác thứ tự field hoặc decimal scale có thể gây false positive; trong khi lỗi kiểu hoặc lost data lại bị che khi chuyển về chuỗi.

**Chuẩn hóa quá nhiều:** tự trim, lowercase, bỏ null và sort mọi collection có thể làm mất ngữ nghĩa.

**So trên nguồn đang ghi mà không có version/checkpoint:** hai lần đọc có thể thuộc hai thời điểm khác nhau.

**Chỉ đọc page đầu:** bỏ sót lỗi ở những hàng/page phía sau hoặc khi cursor/stream bị lỗi.

**Chỉ thử cache hit:** không phát hiện lỗi key serializer, miss, TTL, cache stale và fallback.

**Dùng output cũ làm expected tuyệt đối:** lỗi nghiệp vụ có sẵn trong adapter cũ có thể bị duy trì.

**Shadow write hai lần vào dữ liệu thật:** dễ tạo double charge, double decrement hoặc event trùng.

**Gộp timeout với conflict/not-found:** timeout sau commit có thể đã ghi thành công; retry không kiểm soát gây lỗi.

**Bỏ qua consistency, codec và default configuration:** hai kết quả khác nhau có thể do thay đổi các chính sách này.

**Chỉ kiểm correctness mà không đo hiệu năng:** leak cursor, pool exhaustion và p99 tăng là lỗi migration thực tế.

**Quay về JAR cũ mà không kiểm dữ liệu mới:** nếu schema/serializer mới không tương thích, rollback có thể thất bại.

**Ghi raw diff vào log chung:** dễ để lộ ID khách hàng, token, tài liệu và thông tin thanh toán.

## 15. Câu hỏi tự kiểm tra

1. Vì sao hai BSON documents có cùng giá trị nghiệp vụ nhưng khác thứ tự field chưa chắc là một lỗi?
2. Khi nào 1.0 và 1.00 được coi là tương đương? Vì sao không dùng double cho phép so sánh tiền?
3. Điều gì có thể sai khi chỉ dùng output adapter cũ làm golden expected?
4. Hai lần đọc lần lượt thấy version 7 và version 8. Cần bằng chứng nào trước khi kết luận driver mới lỗi?
5. Redis SET NX và TTL cần kiểm thử riêng thế nào khi chuyển giữa hai thư viện Java?
6. Vì sao Cassandra driver chỉ đọc page đầu có thể trả kết quả trông như thành công nhưng thiếu dữ liệu?
7. Khi so graph Neo4j, vì sao internal element ID không phù hợp làm khóa nghiệp vụ bền vững?
8. Shadow read tại sao cần chạy có giới hạn và không ảnh hưởng primary response?
9. Một mismatch số tiền chiếm 0,01% tổng request có thể chặn rollout không? Vì sao?
10. Vì sao chạy cùng một lệnh ghi bằng cả old/new adapter lên một database không phải differential test an toàn?
11. Khi nào cần thử cả old-write/new-read và new-write/old-read?
12. Migration PASS về dữ liệu nhưng p99 tăng gấp ba, pool luôn đầy có nên phát hành không?

## 16. Ghi nhớ để áp dụng

Chuyển client hoặc thư viện NoSQL là thay đổi ở **hợp đồng truy cập dữ liệu**: kiểu dữ liệu, null/missing, sắp xếp, phân trang, read consistency, lỗi, giao dịch và hiệu ứng ghi. Cần kiểm chứng bằng **golden fixtures độc lập, contract tests, differential tests, shadow read có giới hạn và canary**, với bằng chứng cho từng nhóm sai khác.

Với MongoDB, Redis, Cassandra và Neo4j, hãy xác định nguyên nhân là **mapping/codec**, **khác thời điểm đọc**, **thư viện**, **consistency/routing** hay **lỗi nghiệp vụ thật** trước khi quyết định. Việc chuyển đổi chỉ hoàn tất khi dữ liệu vẫn đúng, hiệu năng đạt mục tiêu, retry/failover được kiểm chứng và rollback không làm hỏng dữ liệu đã ghi.
