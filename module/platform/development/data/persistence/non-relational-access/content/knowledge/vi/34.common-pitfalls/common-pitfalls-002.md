# Dùng một repository chung che mất các bảo đảm quan trọng của từng kho

Giả sử ứng dụng Java định nghĩa một `Repository<T, ID>` duy nhất với các hàm `save()`, `findById()`, `delete()` và `findAll()`, rồi dùng cùng một interface cho MongoDB, Redis, Cassandra và Neo4j. Mã nghiệp vụ có vẻ gọn và dễ thay đổi hệ lưu trữ. Nhưng tên hàm không nói một bản ghi được ghi bền đến mức nào, lần đọc có thể trả dữ liệu cũ hay không, cập nhật có bảo vệ khỏi ghi đè đồng thời hay không, khóa có hết hạn hay không, và một thao tác liên quan nhiều bản ghi có thực sự nguyên tử hay không.

Trong chương **Lỗi thường gặp** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, chúng ta phân tích lỗi thiết kế **dùng một repository chung che mất các bảo đảm quan trọng của từng kho**. Phạm vi là ứng dụng Java dùng **MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph)**, bao gồm lựa chọn driver, thiết kế đọc/ghi, consistency, giao dịch, retry, chỉ mục, mở rộng và xử lý lỗi. Mục tiêu không phải loại bỏ mọi interface chung: mục tiêu là để *hợp đồng của mã Java nói đúng điều mà kho dữ liệu và cách triển khai thực sự bảo đảm*.

## 1. Vì sao CRUD giống nhau trên bề mặt nhưng khác nhau về ngữ nghĩa?

Một abstraction thường xuất phát từ ví dụ:

~~~java
public interface GenericRepository<T, ID> {
    T save(T entity);
    java.util.Optional<T> findById(ID id);
    void deleteById(ID id);
    java.util.List<T> findAll();
}
~~~

Interface này có thể thích hợp để giảm mã lặp ở một số tác vụ đơn giản. Tuy nhiên, nó **không trả lời** những câu hỏi quan trọng:

1. `save()` là insert, upsert, replace, update các trường được phép sửa hay append một sự kiện? Có kiểm tra version/collision không?
2. Khi `save()` trả về, đã xác nhận ở một node, đa số replica, hay chỉ gửi lệnh vào bộ đệm? Ghi có thể mất sau failover không?
3. `findById()` đọc từ primary, replica, cache, coordinator hoặc graph query? Có thể nhìn thấy lần ghi vừa hoàn thành của chính caller không?
4. `deleteById()` xóa vật lý, tạo tombstone, đặt TTL, xóa một node kèm quan hệ hay xóa một cache entry?
5. `findAll()` quét toàn bộ dữ liệu hay truy vấn có index và giới hạn? Có thứ tự hoặc snapshot nhất quán trong lúc phân trang không?
6. Một lỗi timeout có nghĩa thao tác chắc chắn chưa được áp dụng, hay đã được áp dụng nhưng phản hồi bị mất?
7. Nếu repository được chuyển sang engine khác, business invariant nào vẫn được bảo đảm, và invariant nào phải sửa?

Sự nguy hiểm đến từ **suy luận ngầm**: gọi cùng một phương thức nên người dùng interface tưởng rằng kết quả có cùng bảo đảm. Một abstraction tốt cần công bố *hậu điều kiện* và *điều kiện thất bại*; chỉ thống nhất tên hàm là chưa đủ.

## 2. Những khác biệt không thể giấu sau một chữ “save”

| Khía cạnh | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Đơn vị lưu trữ quen thuộc | Document trong collection | Key và value hoặc cấu trúc dữ liệu tại key | Row/partition theo primary key CQL | Node, relationship, property |
| Cập nhật cục bộ | Thao tác ghi trên **một document** có tính nguyên tử | Lệnh đơn chạy nguyên tử trên một Redis server; Lua/MULTI theo ngữ nghĩa Redis | Ghi theo row/partition; conditional update cần cơ chế thích hợp như LWT | Thao tác trong database transaction, có thể tác động nhiều node/cạnh |
| Ngữ nghĩa khi ghi trùng | Insert có thể lỗi duplicate key; upsert/replace theo filter | `SET` có thể ghi đè; `SET NX` đặt điều kiện; TTL cần xử lý rõ | INSERT/UPDATE thường mang ngữ nghĩa upsert; conflict theo timestamp/cell | `CREATE` tạo thực thể mới; `MERGE` tìm hoặc tạo pattern theo điều kiện |
| Đọc và độ mới | Read preference/read concern, session và topology | Đọc primary/replica; replication và failover có thể ảnh hưởng độ mới | Consistency level theo yêu cầu và replication factor | Transaction, routing và causal consistency/bookmark khi phù hợp |
| Độ bền | Write concern, journaling, replica set và cấu hình | RDB/AOF, cấu hình fsync, replication và failover | Commit log, replica acknowledgment, consistency/topology | Transaction commit, cấu hình cluster, backup và role |
| Hết hạn hoặc xóa | TTL index có cơ chế xóa nền; `$unset`/delete | TTL, eviction policy, `DEL`/`UNLINK` | TTL có thể tạo tombstone và chịu compaction | Property có thể bị xóa khi gán null; node/relationship có ràng buộc graph |
| Truy vấn chủ đạo | Filter, index, aggregation, document model | Theo key, data-structure command; scan có chi phí | Truy vấn theo partition/clustering key, mô hình access pattern | Pattern matching, traversal, index, graph query |
| Điểm nghẽn thường gặp | Index, document size, shard key, read/write concern | Hot key, memory/eviction, event loop, network | Hot/large partition, tombstone, compaction, consistency | Traversal fan-out, query plan, page cache, lock contention |

Đây là **bảng định hướng**, không phải tuyên bố rằng mọi cấu hình engine luôn có một mức nhất quán hoặc độ bền cố định. Ví dụ, “ghi vào Redis thành công” không tự chứng minh dữ liệu vẫn còn sau failover; “Cassandra có nhiều replica” không đồng nghĩa mọi thao tác đều linearizable; “MongoDB có transaction” không có nghĩa mọi lời gọi `save` đã chạy trong transaction.

Một số bảo đảm là **thuộc tính của một operation với tham số và topology cụ thể**, không phải nhãn cố định gắn với cả hệ quản trị. Vì vậy cần định nghĩa các điều kiện được người gọi yêu cầu và các điều kiện mà adapter đáp ứng được.

## 3. Sáu lỗi thiết kế phát sinh từ repository quá chung

### 3.1. Ghi đè mất cập nhật vì “save” không có điều kiện

Hai request cùng đọc tồn kho bằng 10:

~~~text
Request A                              Request B
đọc quantity = 10                     đọc quantity = 10
tính còn 9                             tính còn 8
save(quantity = 9)                     save(quantity = 8)

Kết quả sau cùng có thể là 8 hoặc 9;
không phản ánh đúng hai thao tác bán hàng.
~~~

Nếu `save()` là “ghi đè object hiện tại”, nó không mang nghĩa **trừ tồn kho nguyên tử khi còn đủ hàng**. Cơ chế cần phụ thuộc engine và yêu cầu:

- **MongoDB:** atomic conditional update trên cùng document, chẳng hạn filter quantity đủ lớn và `$inc` để trừ; kiểm tra matched/modified count. Nếu cần ghi nhiều document kèm một sự kiện, phải thiết kế transaction/outbox theo điều kiện triển khai.
- **Redis:** command như `DECRBY` là nguyên tử tại một key nhưng *tự nó* không từ chối số âm. Có thể kiểm tra điều kiện và trừ trong Lua script, đồng thời xử lý idempotency và durability/failover riêng.
- **Cassandra:** đọc rồi UPDATE thông thường không bảo vệ khỏi racing writers. Nếu cần compare-and-set trên một row/partition, có thể dùng **lightweight transaction (LWT)** với điều kiện và xem kết quả applied; chi phí và phạm vi bảo đảm phải được chấp nhận.
- **Neo4j:** thay đổi property và tạo relationship cần thiết kế transactional query, lock/constraint hoặc cơ chế version phù hợp; `MERGE` không mặc nhiên giải quyết mọi tranh chấp nghiệp vụ.

**Vấn đề chung:** business invariant “không bán quá số lượng còn lại” không thể được chứng minh chỉ bởi việc mọi engine đều có một phương thức `save(Entity)`.

### 3.2. Giả định đọc sau ghi luôn thấy dữ liệu vừa ghi

Một phương thức `findById()` không công bố đường đọc. Với MongoDB, read preference có thể đưa request đến secondary; với Redis dùng replica để đọc, dữ liệu có thể chưa được nhân bản; với Cassandra, consistency level quyết định tập replica cần phản hồi; với Neo4j, truy vấn qua nhiều session/role có thể cần causal bookmark khi yêu cầu read-your-writes.

Ví dụ sau một thao tác cập nhật:

~~~text
HTTP PATCH /orders/O-7  -> 200
HTTP GET   /orders/O-7  -> trạng thái cũ
~~~

Đây có thể là **hành vi được cho phép** theo consistency đã chọn, hoặc là vi phạm SLO/contract nếu ứng dụng hứa đọc lại thấy dữ liệu mới. Interface không được tự phát lời hứa “strongly consistent” khi adapter thực tế không đáp ứng. Trường hợp có session/token/consistency level, nên cố định rõ đường sử dụng và kiểm thử bằng topology thực.

### 3.3. Retry mù khi gặp timeout tạo giao dịch lặp

Một timeout cho biết **caller chưa nhận kết quả đúng hạn**; nó không chứng minh lệnh ghi chắc chắn thất bại. Lệnh có thể đã được áp dụng ở server nhưng phản hồi bị mất. Nếu generic repository tự retry mọi lời gọi `save()`, một lần thanh toán hoặc đặt chỗ có thể bị xử lý hai lần.

Phân biệt:

| Tình huống | Retry có thể làm gì? | Cách xử lý đúng |
| --- | --- | --- |
| Đọc thuần, có thể thực hiện lại | Thường có thể retry với giới hạn | Timeout budget, backoff với jitter, đo retry và tải thực |
| `SET key value` ghi đè toàn bộ cùng một payload | Có thể idempotent về giá trị, nhưng vẫn tác động TTL, revision hoặc event liên quan | Kiểm tra toàn bộ side effect, không chỉ giá trị cuối |
| `INCR`, `DECRBY`, append, tạo cạnh không có điều kiện | Retry có thể áp dụng lần thứ hai | Idempotency key và kiểm tra đã xử lý |
| Cập nhật có expected revision | Retry có thể gặp conflict sau khi lần đầu thành công | Đọc lại trạng thái, phân biệt “đã áp dụng” với “bị người khác thay đổi” |
| Ghi có transaction nhưng caller mất phản hồi commit | Không chắc commit đã thành công hay chưa | Theo dõi transaction outcome, idempotency, đối soát |

**Idempotency** là thuộc tính của *operation nghiệp vụ* khi nhận lặp một yêu cầu, không phải một checkbox tự động của driver. Một adapter nên trả về kết quả/ngoại lệ đủ thông tin để application quyết định retry, đối soát hoặc trả trạng thái “không chắc chắn” khi cần.

### 3.4. Xem cache như kho dữ liệu bền vững

Một `Repository<Order>` có thể vô tình được dùng như nguồn sự thật khi implementation đổi từ MongoDB sang Redis. Nhưng Redis có TTL, maxmemory/eviction, replication và persistence theo cấu hình; cache entry có thể biến mất mà không phải thao tác xóa nghiệp vụ.

Nếu entity là dữ liệu nghiệp vụ không được mất, cần xác nhận rõ bảo đảm lưu trữ và phục hồi có đáp ứng hay không. Ngược lại, nếu đó là cache có thể tạo lại, interface nên nói về **lookup, put với TTL, invalidate, cache miss**; cache miss là kết quả bình thường, không phải “đơn hàng đã bị xóa”.

Một điểm khác dễ bị che giấu là **ghi đè TTL**. Gọi `save()` có thể thay thời gian hết hạn khi triển khai bằng `SET`, trong khi mã nghiệp vụ tưởng chỉ thay value. Hãy đặt TTL/expiration thành tham số hoặc chính sách rõ ràng và test hành vi.

### 3.5. Che mô hình truy vấn và khiến hệ thống mở rộng kém

`findAll()` trên một collection nhỏ có thể hoạt động được; khi chuyển sang Cassandra, một truy vấn không đi theo partition key có thể buộc scan rộng, gây quá tải. Với Redis, liệt kê key không tương đương một truy vấn thứ tự có pagination ổn định. Với Neo4j, traversal có độ sâu và độ phân nhánh lớn cần query plan và giới hạn; với MongoDB, filter thiếu index có thể quét nhiều document.

Hàm dùng chung như `findByField(name, value)` còn che:

- MongoDB cần index, query shape và giới hạn kết quả.
- Redis cần key design hoặc index do ứng dụng/xuất bản triển khai, không tự có secondary query tùy ý trong thao tác key-value cơ bản.
- Cassandra ưu tiên truy vấn theo partition/clustering key; secondary index hay ALLOW FILTERING không nên coi là phép màu thay thiết kế data model.
- Neo4j cần pattern, relationship direction, cardinality, index/constraint và fan-out.

Để tránh “abstraction cho phép gọi một thao tác không hiệu quả”, định nghĩa **query theo use case** như `findRecentOrdersForCustomer(customerId, limit, cursor)` thay vì một API truy vấn tùy ý che chi phí. Trong contract phải chỉ rõ giới hạn tối đa, thứ tự, độ mới và ngữ nghĩa pagination.

### 3.6. Tưởng “repository transaction” là giao dịch xuyên nhiều kho

Giả sử dịch vụ cần ghi đơn hàng vào MongoDB, cập nhật cache Redis, thêm sự kiện vào Cassandra và tạo cạnh trên Neo4j. Một phương thức chung `transaction(() -> ...)` không biến cả bốn kho thành một giao dịch ACID toàn cục.

Các transaction trong một engine có phạm vi riêng: MongoDB hỗ trợ transaction nhiều document với điều kiện triển khai; Redis có cơ chế MULTI/EXEC và Lua nhưng không đồng nhất với transaction có rollback kiểu RDBMS; Cassandra có batch/LWT với giới hạn cụ thể, không phải giao dịch đa partition có isolation đầy đủ; Neo4j có transaction cho các thay đổi graph trong database.

Khi thao tác xuyên hệ, thường phải chọn **một nguồn sự thật** và thiết kế **outbox, event delivery, idempotent projection, retry/compensation** theo yêu cầu. Không trả kết quả “đã cập nhật toàn bộ hệ thống” nếu mới xác nhận bước ghi nguồn.

## 4. Mô hình Java gây hiểu lầm và hậu quả

Ví dụ sau thể hiện một lỗi kiến trúc, không phải thiết kế được khuyến nghị:

~~~java
public interface Repository<T> {
    T save(T entity);
    T get(String id);
    void delete(String id);
}

public final class OrderService {
    private final Repository<Order> orders;

    public OrderService(Repository<Order> orders) {
        this.orders = orders;
    }

    public Order markPaid(String id) {
        Order current = orders.get(id);
        Order next = current.withStatus("PAID");
        return orders.save(next);
    }
}
~~~

Nếu hai luồng cùng cập nhật một `Order`, thao tác đọc–tính–ghi có thể làm mất cập nhật. Nếu adapter MongoDB triển khai `save()` bằng `replaceOne`, các trường được service khác thêm có thể bị mất; nếu adapter Cassandra dùng upsert, bản ghi có thể cập nhật theo timestamp với semantics khác; nếu Redis cache bị eviction, `get()` có thể trả thiếu; nếu Neo4j dùng `MERGE` thiếu constraint, có thể tạo đồ thị không như kỳ vọng.

Thêm `@Transactional` vào service cũng không tự khiến bốn loại driver cùng tham gia một transaction phân tán. Việc ứng dụng khởi động, compile và vượt qua unit test mock chỉ chứng minh luồng gọi cơ bản, chưa chứng minh ràng buộc kinh doanh và hành vi dưới lỗi mạng/concurrency.

### Những câu hỏi phải trả lời trước khi tạo abstraction

| Câu hỏi hợp đồng | Ví dụ câu trả lời cụ thể |
| --- | --- |
| Lệnh ghi thay đổi gì? | Chỉ trạng thái đơn hàng, giữ nguyên các trường khác |
| Bảo đảm chống ghi đè? | Chỉ cập nhật khi `revision` còn bằng giá trị đã đọc |
| Có thể chạy lại không? | Cùng `idempotencyKey` chỉ tác động một lần |
| Khi nào báo thành công? | Khi nguồn sự thật xác nhận ghi theo cấu hình durability đã chọn |
| Đọc có phải thấy ghi gần nhất? | Cần read-your-writes cho thao tác này hoặc cho phép stale tối đa theo SLO |
| Mất kết nối lúc commit xử lý ra sao? | Trả trạng thái chưa chắc chắn, đối soát qua operation ID |
| Có cần TTL không? | Chỉ đối với cache, TTL do nghiệp vụ chọn |
| Truy vấn giới hạn thế nào? | Theo customerId và thời gian, limit ≤ 100, cursor rõ ràng |

Nếu interface không thể nói rõ những điểm quan trọng này, nên thu hẹp abstraction hoặc đưa khả năng tương ứng vào method/use-case contract.

## 5. Thiết kế repository theo năng lực và bất biến nghiệp vụ

Thay vì buộc bốn engine tuân theo CRUD giả định, hãy tách **port theo vai trò dữ liệu** và **hành vi mà use case cần**. Ví dụ dưới đây là hợp đồng Java, không tự hứa một implementation cụ thể đã đáp ứng: mỗi adapter phải chứng minh bằng integration test.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Optional;

// MongoDB hoặc nguồn sự thật tương đương theo lựa chọn của hệ thống.
public interface OrderStore {
    record OrderView(String id, String status, long revision) {}

    enum UpdateOutcome {
        UPDATED, NOT_FOUND, CONFLICT
    }

    Optional<OrderView> findCurrent(String orderId);

    // Chỉ sửa status khi revision đúng; không replace toàn document.
    UpdateOutcome updateStatusIfRevision(
            String orderId, long expectedRevision, String newStatus);
}

// Redis là cache có thể tạo lại, nên phải có ngữ nghĩa TTL và cache miss.
interface ProductCache {
    record CachedProduct(String sku, String title, Instant loadedAt) {}

    Optional<CachedProduct> lookup(String sku);
    void put(String sku, CachedProduct product, Duration ttl);
    void invalidate(String sku);
}

// Event được tổ chức theo khóa phân vùng/thứ tự phù hợp với workload.
interface OrderEventLog {
    record Event(String orderId, String eventId,
                 Instant happenedAt, String eventType) {}

    // Contract implementation phải xử lý eventId lặp hoặc báo xung đột.
    void appendIfAbsent(Event event);
    List<Event> readByOrder(String orderId, int limit);
}

// Query graph mô tả use case, gồm ngưỡng kết quả và quan hệ cần duyệt.
interface CustomerRelationshipGraph {
    record RelatedProduct(String productId, int commonPurchasers) {}

    List<RelatedProduct> suggestProducts(
            String customerId, int maxResults);
}
~~~

Trong một dự án thật, các interface này có thể nằm ở các package/lớp riêng. Code đặt cạnh nhau để làm rõ hợp đồng, không phải mã hoàn chỉnh cho mọi adapter. Ví dụ `OrderEventLog.appendIfAbsent` là một **yêu cầu nghiệp vụ**; muốn triển khai trên Cassandra phải thiết kế partition key, điều kiện ghi, cách lưu deduplication ID và chi phí của nó. Nếu không thể đáp ứng chắc chắn, adapter phải công bố giới hạn thay vì giả vờ có hành vi exactly-once.

### Vì sao interface theo use case dễ kiểm chứng hơn?

- `updateStatusIfRevision` nói rõ cơ chế chống lost update; caller phải xử lý `CONFLICT`.
- `ProductCache.put` buộc người gọi nêu thời gian sống; `lookup` không đồng nghĩa với đọc nguồn sự thật.
- `readByOrder` tránh giả định “đọc tất cả sự kiện trong cụm” và đưa ra giới hạn kết quả.
- `suggestProducts` công bố một truy vấn graph; service không cần tự lắp các bộ lọc CRUD không có hiểu biết về traversal.
- Việc thêm engine mới yêu cầu chứng minh adapter đáp ứng hợp đồng. Nếu không đáp ứng, cần đổi thiết kế use case hoặc chọn lại kho dữ liệu; không che vi phạm dưới cùng signature.

**Phân tầng trách nhiệm:** application/domain định nghĩa invariant và kết quả cần đạt; adapter chọn driver, query, consistency và cơ chế transaction để đạt invariant; cấu hình triển khai quyết định topology, durability và vận hành. Không nhất thiết đưa mọi thuật ngữ driver vào domain, nhưng những khác biệt có ảnh hưởng đến tính đúng phải **lộ ra dưới dạng contract hoặc policy tường minh**.

## 6. Ví dụ cụ thể: cùng yêu cầu “giữ tồn kho” nhưng khác cách triển khai

Yêu cầu nghiệp vụ: “giảm tồn kho của SKU đi `q` chỉ nếu tồn kho đủ; không được âm và cùng mã lệnh không được trừ hai lần”. Hai bảo đảm cần phân biệt:

1. **Atomic condition:** hai request đồng thời không cùng bán một lượng hàng còn lại.
2. **Idempotency:** gửi lại cùng một lệnh sau timeout không trừ thêm lần thứ hai.

Giải quyết (1) **không tự động giải quyết (2)**. Ba cách dưới đây minh họa giới hạn của từng engine; code giả định adapter có client/config/collection và không đầy đủ cơ chế dedupe.

### 6.1. MongoDB: cập nhật một document có điều kiện

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.result.UpdateResult;
import org.bson.Document;

import static com.mongodb.client.model.Filters.*;
import static com.mongodb.client.model.Updates.*;

// inventory: MongoCollection<Document>; sku là một khóa duy nhất.
// q > 0 đã được kiểm tra ở service; available được lưu bằng số nguyên.
UpdateResult result = inventory.updateOne(
        and(eq("_id", sku), gte("available", q)),
        inc("available", -q));

if (result.getModifiedCount() == 1) {
    // Điều kiện đủ hàng và phép trừ trên document đã được áp dụng.
} else {
    // Không tìm thấy hàng, hoặc tồn kho không đủ: đọc/điều tra thêm.
}
~~~

Đây là atomic conditional update cho **một document**, giúp tránh lost update trên trường `available`. Tuy nhiên, nếu client mất phản hồi rồi gửi lại, phép trừ vẫn có thể thực hiện lần hai khi hàng còn đủ. Muốn thực hiện chính xác một lần theo business command, cần **bảng/collection lưu command ID**, transaction hoặc mô hình dữ liệu nguyên tử phù hợp để kiểm tra dedupe đồng thời; mọi nhánh commit không chắc chắn phải được đối soát. Nếu cập nhật tồn kho kèm ghi đơn hàng ở nhiều document, cần định nghĩa transaction/outbox và thiết kế mức write concern phù hợp.

### 6.2. Redis: điều kiện và trừ bằng Lua cho một key

~~~lua
-- KEYS[1]: key tồn kho; ARGV[1]: số lượng nguyên dương cần trừ.
local quantity = tonumber(ARGV[1])
if not quantity or quantity <= 0 then
  return -3
end

local current = redis.call("GET", KEYS[1])
if not current then
  return -2
end

local available = tonumber(current)
if not available or available < quantity then
  return -1
end

redis.call("DECRBY", KEYS[1], quantity)
return 1
~~~

Trên một Redis server, Lua script được thực thi với tính nguyên tử đối với các lệnh khác trong lúc chạy. Với Redis Cluster, các key mà script truy cập phải thỏa các ràng buộc slot của Cluster; ví dụ chỉ dùng một key. **Script này chưa có idempotency key và chưa hứa độ bền qua failover**. Nếu Redis giữ tồn kho làm nguồn sự thật, cần xác định rõ persistence, replication, failover, retry và dedupe trước khi tuyên bố đáp ứng toàn bộ yêu cầu.

### 6.3. Cassandra: điều kiện ghi bằng lightweight transaction

Giả sử bảng được thiết kế theo `sku` là partition key và `available` là cột số nguyên thường, không phải counter column:

~~~sql
-- Bước trước: đọc available hiện tại cùng consistency được xác định.
-- expectedAvailable và nextAvailable được tính, kiểm tra >= 0 tại ứng dụng.
UPDATE inventory
SET available = ?
WHERE sku = ?
IF available = ?;
~~~

Driver cần đọc kết quả **applied** của conditional update. Nếu không applied, đọc lại, đánh giá đủ hàng và retry có giới hạn; không dùng upsert thường để giả lập CAS. LWT có chi phí đồng thuận và phạm vi theo dữ liệu/partition được điều kiện hóa; không tự trở thành giao dịch nhiều partition đầy đủ. Timeout ở conditional write cũng có thể là trạng thái chưa chắc chắn; bảo vệ khỏi lặp lệnh vẫn cần idempotency design.

### 6.4. Neo4j: diễn đạt tính đúng của quan hệ và giao dịch

Với Neo4j, nghiệp vụ phù hợp hơn có thể là “ghi nhận khách hàng đã đặt đơn hàng và liên kết đến sản phẩm”:

~~~cypher
MATCH (c:Customer {id: $customerId})
MATCH (o:Order {id: $orderId})
MERGE (c)-[r:PLACED]->(o)
RETURN r;
~~~

Thao tác được thực hiện bên trong transaction của driver theo hợp đồng, cần index/uniqueness constraint phù hợp cho ID node. **MERGE không mặc nhiên bảo đảm duy nhất khi cạnh tranh đồng thời nếu thiếu ràng buộc phù hợp**; phải kiểm tra bằng integration/concurrency test. Nếu dữ liệu đang tồn tại ở nhiều node và cần cập nhật nhiều cạnh, định nghĩa phạm vi transaction, lock, retry và hậu điều kiện graph. Nó không thể bị ép thành “lưu một bản ghi theo ID” mà vẫn diễn tả đầy đủ ngữ nghĩa.

## 7. Giao dịch và sự nhất quán khi ứng dụng dùng nhiều kho

Một workflow đơn hàng thường gồm:

~~~text
Client xác nhận thanh toán
          |
          v
Application service
          |
          +--> MongoDB: xác nhận Order (nguồn sự thật)
          |
          +--> Redis: invalidation cache
          |
          +--> Cassandra: lưu sự kiện cho lịch sử
          |
          +--> Neo4j: cập nhật projection quan hệ
~~~

Không có phép bọc `Repository.transaction()` duy nhất khiến cả bốn bước cùng commit/rollback nguyên tử. Thiết kế phổ biến là xác định bước có **commit nghiệp vụ**, sau đó phát sự kiện bền vững và xử lý projection với idempotency:

1. Trong ranh giới giao dịch **được engine nguồn hỗ trợ**, ghi thay đổi đơn hàng và bản ghi outbox (nếu dùng transactional outbox).
2. Một worker đọc outbox và chuyển sự kiện đến kênh xử lý; thất bại được retry có giới hạn và ghi nhận. Delivery có thể lặp.
3. Consumer cập nhật Cassandra/Neo4j, kiểm tra event ID/version để tránh áp dụng trùng; nếu cần thì có compensation hoặc reconciliation.
4. Cache Redis được invalidate/cập nhật theo quy tắc có thể phục hồi từ nguồn sự thật; cache miss không làm mất dữ liệu gốc.
5. API trả kết quả theo **mốc đã cam kết** (ví dụ đơn hàng ở MongoDB đã được xác nhận), đồng thời thông báo projection sẽ cập nhật theo eventual consistency nếu thiết kế cho phép.

Nếu use case bắt buộc mọi hệ cùng đọc thấy trạng thái mới ngay lập tức, một kiến trúc nhiều kho eventual consistency có thể không đáp ứng; lúc ấy phải thay đổi ranh giới giao dịch hoặc yêu cầu nghiệp vụ. “Ẩn” vấn đề bằng adapter không thay đổi được khả năng của hệ thống.

### Minh họa trường hợp lỗi một phần

Giả sử ghi MongoDB đã thành công, nhưng Redis timeout. Một `CompositeRepository.save(order)` có thể ném exception; caller tưởng đơn hàng chưa được lưu và gửi lại, từ đó tạo xử lý lặp. Một workflow có outcome tường minh cần trả lời:

- Bản ghi nguồn sự thật đã commit chưa?
- Cache timeout có nghĩa giá trị cũ còn được phục vụ trong bao lâu?
- Event/outbox đã có ID để replay chưa?
- Retry có thể an toàn không? Nếu không chắc, dùng operation ID để đối soát như thế nào?

Đây là lý do kết quả nghiệp vụ phải tách khỏi tình trạng đồng bộ của các projection/cache phụ.

## 8. Chọn phương án retry, timeout và lỗi theo từng operation

Lớp repository chung dễ có một handler:

~~~java
// Anti-pattern: mọi lỗi của mọi operation đều retry như nhau.
for (int attempt = 0; attempt < 3; attempt++) {
    try {
        return repository.save(entity);
    } catch (RuntimeException ignored) {
        // Lệnh có thể đã được áp dụng. Retry mù có thể gây side effect lần 2.
    }
}
throw new IllegalStateException("Could not save");
~~~

Các ngoại lệ của driver khác nhau về tính tạm thời và khả năng xác định outcome. Thay vì bắt tất cả, hãy phân loại theo quyết định nghiệp vụ:

| Loại tình huống | Điều cần phân biệt | Hành động điển hình |
| --- | --- | --- |
| Network/timeout trước khi chắc chắn commit | Có thể thành công ở server hay chưa? | Đối soát bằng operation ID; retry chỉ khi idempotent |
| Thất bại do không còn tài nguyên | Pool exhaustion, throttling, queue đầy | Backpressure, giới hạn concurrency, cảnh báo; không tăng retry vô hạn |
| Conflict/CAS không applied | Bản ghi đã thay đổi bởi writer khác | Đọc lại trạng thái, xử lý conflict như nhánh nghiệp vụ |
| Vi phạm unique/constraint | Dữ liệu trùng hoặc quan hệ không hợp lệ | Trả lỗi dữ liệu hoặc xác nhận lệnh lặp có cùng key |
| Lỗi serialize/schema | Bản ghi không tương thích hoặc bị hỏng | Quarantine/alert, chuyển đổi đúng phiên bản, không retry vô ích |
| Lỗi consistency/replica | Không đủ replica hoặc không đủ điều kiện xác nhận | Áp dụng degradation policy đã được nghiệp vụ chấp thuận |
| Cache miss/expired | Đây có thể là kết quả bình thường | Đọc nguồn, nạp cache lại có TTL |

**Cần giữ tổng thời gian xử lý trong một deadline** từ request đầu đến các lần thử tiếp theo. Retry được cho phép phải có backoff/jitter, giới hạn số lần hoặc ngân sách, kiểm tra khả năng lặp và đo tổng số attempt so với logical request; tránh khuếch đại tải khi database đã nghẽn.

## 9. Quan sát vận hành: đo hợp đồng, không chỉ đo method

Nếu mọi operation mang nhãn `repository.save`, dashboard khó phân biệt hàng đợi pool, điều kiện ghi thất bại, cache miss, LWT contention hay traversal nặng. Một bộ metric hữu ích phải phản ánh **hành vi thực sự**:

| Metric / thông tin | Phân nhóm | Mục đích |
| --- | --- | --- |
| `storage_operation_duration` | engine, operation, outcome | p50/p95/p99 theo hành vi cụ thể |
| `storage_condition_failed_total` | engine, operation, reason | Phân biệt conflict, đủ hàng, constraint |
| `storage_retry_attempts_total` | engine, operation, retry_reason | Phát hiện retry storm |
| `storage_cache_hit_total`, `storage_cache_miss_total` | cache, operation | Biết cache miss là bình thường hay bất thường |
| `storage_pool_wait_duration` | engine, pool | Tìm nghẽn ở connection acquisition |
| `storage_request_in_flight` | engine, operation | Xác định concurrency và queue |
| `storage_projection_lag` | projection, event_type | Biết bản dữ liệu phụ theo sau nguồn bao lâu |
| Request trace/span | request ID, operation ID trong log/tracing có phân quyền | Điều tra thứ tự các bước và outcome chưa chắc chắn |

Tên metric ở bảng là **tên đề xuất nội bộ**, không phải tên exporter mặc định của bốn engine. Không dùng raw Redis key, document ID, customer ID, raw query hoặc tham số nhạy cảm làm metric label; cardinality sẽ vượt kiểm soát. Những thông tin cụ thể nên có trong trace/log đã áp dụng redaction và sampling.

Quan sát nên cho thấy cả **tải được gửi** và **throughput hoàn tất**, success/error rate, p95/p99, TTL eviction, Cassandra pending/compaction, MongoDB command/pool events và Neo4j query/lock metrics theo phiên bản hỗ trợ. Tăng p99 của một thao tác chưa chứng minh nguyên nhân ở DB; cần đối chiếu thời gian chờ driver, lệnh server, network và tác vụ nền.

## 10. Khi nào abstraction chung là hợp lý?

Không phải mọi tính năng đều cần interface riêng. Một abstraction có ích nếu **tất cả adapter thật sự có cùng hậu điều kiện mà caller cần** và không đẩy các bảo đảm quan trọng xuống thành “chi tiết ẩn”.

| Trường hợp | Mức abstraction phù hợp | Lý do |
| --- | --- | --- |
| Đọc thông tin hiển thị có thể stale, không có write, miss được chấp nhận | `ReadOnlyCatalog.lookup(id)` với stale/miss contract rõ ràng | Caller không yêu cầu linearizability hoặc transaction |
| Đơn hàng nguồn sự thật cần CAS và durability | Port theo use case `OrderStore.updateIfRevision` | Cần thể hiện conflict và mốc xác nhận ghi |
| Cache có TTL/eviction | `ProductCache` với `put(ttl)`/`invalidate` | TTL và cache miss là semantics cốt lõi |
| Nhật ký sự kiện theo partition | `OrderEventLog.appendIfAbsent`/`readByOrder` | Cần thứ tự, partition, dedupe và giới hạn query |
| Truy vấn quan hệ nhiều bước | `CustomerRelationshipGraph` | Pattern traversal và transaction khác CRUD |
| Ghi vào nhiều kho | Workflow/outbox/saga trong application layer | Cần đối soát lỗi từng bước và eventual consistency |

Một interface chỉ để tránh lặp 5 dòng gọi driver thường không đáng làm mờ ranh giới tính đúng. Ngược lại, interface bám use case giúp thay implementation mà **không đánh đổi bất biến**. Những khác biệt thuần hạ tầng (cấu hình pool, địa chỉ node, serializer đã thỏa contract) có thể giữ trong adapter mà domain không cần biết.

## 11. Kiểm thử hợp đồng thay vì chỉ mock repository

Unit test với mock trả về giá trị kỳ vọng vẫn hữu ích cho logic ứng dụng, nhưng không chứng minh adapter đáp ứng semantics. Cần bộ **contract/integration test** thực thi trên engine và topology đại diện:

| Tình huống thử | Điều phải xác minh | Lỗi mà mock thường bỏ sót |
| --- | --- | --- |
| Hai writer đồng thời sửa cùng revision | Chỉ một update hợp lệ thành công, bên còn lại nhận conflict | Lost update do `replace/save` |
| Hai lệnh giữ tồn kho cạnh tranh | Không có kết quả âm/oversell | Đọc–sửa–ghi không nguyên tử |
| Gửi cùng operation ID hai lần | Side effect không bị áp dụng hai lần | Retry tạo sự kiện/giảm tồn kho lặp |
| Timeout sau lúc server có thể đã ghi | Có cách xác định outcome, không trả success giả | Caller retry mù |
| Đọc ngay sau ghi theo contract | Đạt hoặc giải thích được consistency đã chọn | Đọc secondary/replica stale |
| Ghi cache có TTL, hết hạn, eviction | Miss và nạp lại đúng; không thành “xóa đơn hàng” | Cache bị coi là nguồn sự thật |
| Truy vấn theo partition/index | Kết quả, giới hạn, thứ tự/pagination và performance đạt yêu cầu | `findAll` scan toàn cụm |
| Ghi nhiều node/relationship | Đúng số cạnh, constraint, transaction và retry | `MERGE` tạo trùng trong cạnh tranh |
| Một projection phụ thất bại | Nguồn sự thật đúng, event có thể phát lại, cache có thể dựng lại | Tưởng mọi bước đã rollback |
| Restart/failover khi ghi/đọc | Hành vi đúng theo durability và availability đã công bố | Đánh đồng ACK với bảo toàn dữ liệu |

### Ví dụ kiểm thử cạnh tranh cho hợp đồng CAS

Đoạn JUnit 5 sau minh họa dạng **contract test** có thể dùng với bất kỳ adapter nào tuyên bố hỗ trợ `OrderStore.updateStatusIfRevision`. Fixture phải tạo một đơn hàng ở trạng thái ban đầu, và test chạy với storage thật. Đây là khung ví dụ, chưa bao gồm cách khởi tạo fixture:

~~~java
import org.junit.jupiter.api.Test;
import java.util.concurrent.CountDownLatch;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import static org.junit.jupiter.api.Assertions.*;

abstract class OrderStoreContractTest {
    protected abstract OrderStore store();
    protected abstract String createOrderAtRevision(long revision);

    @Test
    void concurrentUpdatesWithSameRevisionHaveOneWinner() throws Exception {
        String id = createOrderAtRevision(7);
        CountDownLatch start = new CountDownLatch(1);

        var pool = Executors.newFixedThreadPool(2);
        try {
            var first = pool.submit(() -> {
                start.await();
                return store().updateStatusIfRevision(id, 7, "PAID");
            });
            var second = pool.submit(() -> {
                start.await();
                return store().updateStatusIfRevision(id, 7, "CANCELLED");
            });
            start.countDown();

            var a = first.get(10, TimeUnit.SECONDS);
            var b = second.get(10, TimeUnit.SECONDS);
            long succeeded = java.util.stream.Stream.of(a, b)
                    .filter(x -> x == OrderStore.UpdateOutcome.UPDATED)
                    .count();
            assertEquals(1, succeeded);
            assertEquals(8L, store().findCurrent(id).orElseThrow().revision());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

**Lưu ý:** ví dụ dùng cú pháp tương thích Java 17 và giải phóng executor ở `finally`. Thread pool chỉ giúp hai lời gọi tiến hành gần nhau, **không bảo đảm** scheduler làm chúng đồng thời tại đúng một điểm; chạy nhiều lượt và có test stress bổ sung nếu cần.

Contract test khác nhau theo vai trò: test cache kiểm TTL/eviction và fallback; test event log kiểm dedupe và thứ tự đúng phạm vi; test graph kiểm uniqueness/pattern/transaction; test nguồn sự thật kiểm CAS, durability/consistency và rollback. Không lấy tất cả adapter chạy một bộ CRUD test rồi kết luận tương đương.

## 12. Bài thực hành: sửa một abstraction sai trong dịch vụ thương mại điện tử

**Bối cảnh:** ứng dụng Java có `Repository<Order>` và `Repository<Product>` dùng chung interface cho MongoDB, Redis, Cassandra và Neo4j. Các phương thức `save`, `findById`, `findAll` đang được gọi trong xử lý thanh toán, cache sản phẩm, lưu sự kiện và xây đồ thị gợi ý. Khi tải cao, có đơn hàng bị cập nhật lại trạng thái cũ, cache hết hạn được hiểu là “không tồn tại”, một số sự kiện xuất hiện hai lần và truy vấn graph tăng p99.

**Nhiệm vụ:**

1. **Liệt kê từng use case** đang gọi repository chung, xác định nguồn sự thật, cache, event log và graph projection. Với từng use case, viết chính xác điều gì phải đúng sau khi operation thành công.
2. **Chỉ ra bảo đảm bị ẩn:** atomicity, durability, consistency, TTL, query shape, idempotency, failure outcome, transaction scope. Đối chiếu bảng khác biệt giữa bốn engine.
3. **Thiết kế các port chuyên biệt** như `OrderStore`, `ProductCache`, `OrderEventLog`, `CustomerRelationshipGraph`; chọn method thể hiện điều kiện cập nhật, giới hạn đọc, TTL và kết quả conflict.
4. **Chọn một invariant quan trọng** như “không giảm tồn kho quá số lượng” hoặc “mỗi event ID chỉ được xử lý một lần”. Triển khai adapter tương ứng trên kho phù hợp và giải thích phạm vi nguyên tử/độ bền của thao tác.
5. **Viết integration test** với database thật để tạo hai writer cạnh tranh, retry sau timeout hoặc cache miss; ghi kết quả điều kiện thành công/thất bại và số lần side effect.
6. **Xử lý lỗi một phần đa kho:** sau commit tại nguồn sự thật, mô phỏng lỗi cache/projection và kiểm tra khả năng phát lại, đối soát, khôi phục bằng idempotency key.
7. **Đo tác động:** so độ trễ p95/p99, error rate, số retry, conflict, cache hit/miss, tải trên DB và độ trễ projection trước/sau khi sửa.
8. **Đưa ra điều kiện nghiệm thu:** API đáp ứng invariant và SLO đã định, không nhân đôi side effect, không mất cập nhật và không còn phụ thuộc vào lời hứa ẩn không được adapter bảo đảm.

Mẫu bảng phân tích:

| Chức năng | Repository chung gây rủi ro gì? | Port / kết quả mong đợi |
| --- | --- | --- |
| Đánh dấu đơn hàng đã thanh toán | `save` ghi đè toàn bộ, retry không kiểm soát | `updateIfRevision` + event ID + conflict outcome |
| Lấy sản phẩm từ cache | Miss/TTL hiểu nhầm là xóa dữ liệu | `lookup`, `put(ttl)`, fallback nguồn sự thật |
| Ghi event Cassandra | Batch/insert tưởng như transaction SQL | Append theo partition, event ID và consistency rõ |
| Gợi ý qua Neo4j | `findAll` không diễn đạt traversal, query tốn tài nguyên | Query use-case có limit, index/constraint, kiểm plan |
| Ghi xuyên bốn kho | Giả định rollback chung | Source-of-truth commit + outbox + projection idempotent |

### Câu hỏi tự kiểm tra

1. Vì sao hai method cùng tên `save()` trên MongoDB và Cassandra chưa chứng minh cùng semantics cập nhật?
2. Một lệnh Redis Lua trừ tồn kho có điều kiện đã bảo đảm chống gửi lặp và bền vững qua failover chưa?
3. Khi nào `findById()` có thể đọc dữ liệu cũ ngay sau khi `save()` trả về thành công?
4. Vì sao timeout sau ghi không thể đồng nhất với “chưa có thay đổi nào”?
5. Vì sao `findAll()` đặc biệt rủi ro trên Cassandra và Redis khi dữ liệu lớn?
6. Sự khác nhau giữa transaction của từng engine và một transaction xuyên MongoDB–Redis–Cassandra–Neo4j là gì?
7. Interface theo use case có thể ẩn chi tiết hạ tầng nào, và bắt buộc phải phơi bày bảo đảm nào?
8. Bộ contract test nào phát hiện lost update hoặc sự kiện trùng mà mock repository trả kết quả cố định không phát hiện được?
9. Nếu adapter Redis chỉ là cache, tại sao `Optional.empty()` không được suy ra là đơn hàng không tồn tại?
10. Khi sử dụng Neo4j `MERGE`, vì sao còn cần phân tích uniqueness constraint và cạnh tranh đồng thời?

Một repository chung chỉ có giá trị khi **người gọi biết chính xác lời hứa của nó** và mọi adapter có thể đáp ứng lời hứa ấy. Với ứng dụng Java truy cập MongoDB, Redis, Cassandra và Neo4j, các khác biệt về consistency, giao dịch, khả năng chịu lỗi, TTL, truy vấn và mở rộng thường là một phần của tính đúng nghiệp vụ. Thiết kế abstraction theo **bất biến và use case**, sau đó xác minh bằng kiểm thử với engine thật, sẽ giúp mã nguồn rõ ràng mà không che đi các bảo đảm quan trọng.
