# Phân biệt kho dữ liệu gốc, bộ nhớ đệm và dữ liệu dẫn xuất

## 1. Vì sao phải phân biệt vai trò của dữ liệu?

Một ứng dụng Java có thể lưu cùng một thông tin ở nhiều hệ thống: MongoDB giữ đơn hàng, Redis tăng tốc tra cứu đơn, Cassandra phục vụ lịch sử mua hàng theo khách, còn Neo4j hỗ trợ phân tích quan hệ giữa khách hàng và sản phẩm. Dù các bản ghi trông giống nhau, **chúng không có cùng thẩm quyền và không được cập nhật theo cùng một cách**.

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ta tìm hiểu cách Java truy cập NoSQL theo các mô hình document, key-value, wide-column và graph; chọn driver và thiết kế đọc/ghi với MongoDB, Redis, Cassandra, Neo4j; đồng thời xem xét chỉ mục, nhất quán, giao dịch, khả năng mở rộng và xử lý lỗi. Trước khi lựa chọn API hay database, cần trả lời: *Nếu hai nơi lưu cùng một thông tin nhưng khác nhau, nơi nào quyết định giá trị đúng?*

Sau bài này, bạn có thể:

- Nhận diện **kho dữ liệu gốc** (source of truth), **bộ nhớ đệm** (cache) và **dữ liệu dẫn xuất** (derived data/materialized view) theo trách nhiệm nghiệp vụ.
- Thiết kế luồng đọc/ghi, làm mới, vô hiệu hóa và tái tạo dữ liệu khi một hệ thống gặp lỗi.
- Giải thích vì sao lưu cùng dữ liệu vào nhiều database không tự tạo ra nhất quán hay giao dịch xuyên database.
- Lựa chọn cách kết hợp MongoDB, Redis, Cassandra và Neo4j theo truy vấn, mức độ mới của dữ liệu và yêu cầu khôi phục.

## 2. Ba vai trò cốt lõi

### 2.1. Kho dữ liệu gốc: nơi có thẩm quyền

**Kho dữ liệu gốc** là nơi mà hệ thống quy định có thẩm quyền xác nhận trạng thái của một tập dữ liệu hoặc sự kiện nghiệp vụ. Các thao tác tạo, sửa, hủy hợp lệ phải được ghi nhận tại đây; những bản sao còn lại được đối chiếu hoặc tái dựng từ đây.

Ví dụ: với dịch vụ đặt hàng, collection `orders` trong MongoDB là nguồn có thẩm quyền cho `orderId`, trạng thái đơn, số tiền và phiên bản thay đổi. Nếu Redis báo `PENDING` nhưng MongoDB đã ghi `PAID`, nghiệp vụ phải xử lý theo `PAID` tại nguồn gốc.

Một kho dữ liệu gốc cần có hợp đồng rõ ràng:

- **Phạm vi sở hữu:** ai được phép cập nhật loại dữ liệu nào, theo quy tắc nghiệp vụ gì.
- **Tính bền vững và khôi phục:** sao lưu, khôi phục, replication, giới hạn mất mát dữ liệu và lịch sử thay đổi nếu cần.
- **Kiểm soát cạnh tranh:** dùng giao dịch, optimistic locking, mã yêu cầu/idempotency khi có nhiều lệnh cập nhật.
- **Hợp đồng đọc:** thao tác nào phải đọc trực tiếp nơi có thẩm quyền, nhất là quyết định thanh toán hoặc thay đổi quyền truy cập.

“Gốc” là **vai trò theo phạm vi dữ liệu**, không phải tên một sản phẩm. Cassandra có thể là nguồn gốc của dữ liệu đo đạc; Neo4j có thể là nguồn gốc của quan hệ do người dùng chỉnh sửa; Redis có thể giữ trạng thái phiên làm việc có thời hạn nếu thiết kế chấp nhận đặc tính độ bền của Redis. Một tổ chức có thể có nhiều nguồn gốc cho **các tập dữ liệu khác nhau**. Điều cần tránh là hai nơi độc lập đều tự nhận quyền sửa *cùng một sự thật* mà không có quy tắc giải quyết xung đột.

### 2.2. Bộ nhớ đệm: bản sao để truy cập nhanh

**Bộ nhớ đệm** giữ một bản sao có thể bỏ đi và nạp lại nhằm giảm độ trễ, giảm số lần truy vấn kho gốc hoặc chi phí tính toán. Cache thường có TTL (thời gian sống), chính sách loại bỏ khi thiếu bộ nhớ và có thể mất dữ liệu khi restart.

Ví dụ: key `order:v1:O-108` trong Redis chứa JSON của đơn hàng O-108 lấy từ MongoDB trong 60 giây. Khi cache bị xóa hoặc hết hạn, dịch vụ lấy lại từ MongoDB. Nếu Redis ngừng hoạt động nhưng MongoDB vẫn sẵn sàng, ứng dụng *có thể* tiếp tục phục vụ qua kho gốc, với điều kiện đã thiết kế timeout và dự phòng tải phù hợp.

Cache trả lời câu hỏi **“Có thể lấy giá trị này nhanh hơn ở đâu?”**, chứ không quyết định nghiệp vụ đúng hay sai. Giá trị cache có nguy cơ cũ khi nguồn vừa thay đổi. TTL chỉ giới hạn thời gian tồn tại của *một mục cache*, không tự bảo đảm mọi lần đọc đều mới nhất.

### 2.3. Dữ liệu dẫn xuất: mô hình được tạo từ dữ liệu khác

**Dữ liệu dẫn xuất** là kết quả của phép biến đổi, kết hợp, tổng hợp hoặc sắp xếp lại dữ liệu gốc nhằm phục vụ kiểu truy vấn khác với mô hình ghi ban đầu. Nó có thể được lưu bền vững và có chỉ mục riêng, nhưng **giá trị phải có thể giải thích hoặc tái dựng từ nguồn có thẩm quyền cùng quy tắc biến đổi**.

Ví dụ:

- MongoDB lưu đơn theo `orderId`; Cassandra lưu bảng `orders_by_customer` theo `customerId` và thời gian đặt để liệt kê nhanh lịch sử mua.
- Từ các đơn hàng và sản phẩm, hệ thống tạo các cạnh `(:Customer)-[:BOUGHT]->(:Product)` trong Neo4j để truy vấn đồ thị.
- Một pipeline tính `totalSpentLast30Days` từ các giao dịch nhằm phục vụ báo cáo.

Không phải cứ “đặt dữ liệu vào database thứ hai” là tạo dữ liệu dẫn xuất hữu ích. Điểm phân biệt nằm ở **quy tắc tạo dữ liệu, mục đích truy vấn, trách nhiệm cập nhật, khả năng tái dựng**. Dữ liệu dẫn xuất đôi khi được cache thêm; chẳng hạn bảng xếp hạng tổng hợp được đưa vào Redis để trả về nhanh hơn.

### 2.4. Bảng đối chiếu

| Tiêu chí | Kho dữ liệu gốc | Bộ nhớ đệm | Dữ liệu dẫn xuất |
|---|---|---|---|
| Mục đích | Xác lập sự thật nghiệp vụ | Giảm độ trễ và tải đọc | Phục vụ mô hình truy vấn, phân tích hoặc tổng hợp khác |
| Nguồn cập nhật | Lệnh nghiệp vụ đã kiểm tra | Đọc từ nguồn hoặc từ kết quả tính toán | Sự kiện, CDC, batch hoặc tính toán từ nguồn |
| Quyền quyết định khi khác nhau | Có thẩm quyền trong phạm vi sở hữu | Không; phải làm mới hoặc vô hiệu hóa | Không; phải đối chiếu với nguồn và phép biến đổi |
| Có được mất dữ liệu? | Phải đáp ứng yêu cầu mất mát/khôi phục đã cam kết | Thông thường có thể xóa và nạp lại | Có thể xây dựng lại **nếu** còn đủ nguồn và lịch sử cần thiết |
| Độ mới | Theo mức nhất quán của kho và cách đọc | Có thể cũ đến khi làm mới/hết hạn | Có thể trễ theo pipeline cập nhật |
| Cách xử lý sự cố | Phục hồi nguồn, bảo vệ tính toàn vẹn | Bỏ qua cache, nạp lại, giảm tải | Chạy bù, phát lại hoặc tái tạo projection |
| Ví dụ | MongoDB `orders` | Redis `order:v1:<id>` | Cassandra `orders_by_customer`, đồ thị mua hàng Neo4j |

> **Quy tắc nhận diện:** Hỏi “Nếu xóa hoàn toàn nơi lưu này, có khôi phục đúng thông tin từ chỗ khác được không?”. Nếu *không*, nó có thể là nơi nắm giữ dữ liệu gốc hoặc một phần nguồn gốc. Nếu *có*, tiếp tục hỏi dữ liệu chỉ là bản sao để đọc nhanh (cache) hay được biến đổi để phục vụ truy vấn mới (dẫn xuất). Cần xét cả lịch sử nguồn, không chỉ dữ liệu hiện tại.

## 3. Ví dụ xuyên suốt: hệ thống đơn hàng

Giả sử yêu cầu gồm:

1. Tra cứu một đơn theo mã, ưu tiên phản hồi nhanh.
2. Cập nhật trạng thái `PENDING → PAID → SHIPPED` theo quy tắc nghiệp vụ.
3. Hiển thị các đơn gần nhất theo khách hàng.
4. Truy vấn khách đã mua cùng nhóm sản phẩm để phục vụ gợi ý.

Thiết kế minh họa:

| Nơi lưu | Mô hình | Vai trò trong ví dụ | Đường truy cập từ Java |
|---|---|---|---|
| MongoDB, `orders` | Document | Nguồn gốc của đơn hàng, trạng thái và phiên bản | MongoDB Java Driver; truy vấn `_id`, điều kiện cập nhật và giao dịch |
| Redis, `order:v1:{id}` | Key-value | Cache chi tiết đơn theo ID, TTL ngắn | Jedis hoặc Lettuce; `GET`, `SET EX`, `DEL` |
| Cassandra, `orders_by_customer` | Wide-column | Projection lịch sử đơn theo khách, sắp xếp theo thời gian | Cassandra Java Driver; truy vấn theo partition key |
| Neo4j, `Customer-BOUGHT-Product` | Graph | Projection quan hệ mua hàng cho truy vấn đường đi/mối quan hệ | Neo4j Java Driver; truy vấn Cypher |

~~~mermaid
flowchart TD
    UI["Ứng dụng Java / API"]
    REDIS["Redis: cache order:v1:{id}"]
    MONGO["MongoDB: orders + outbox (nguồn có thẩm quyền)"]
    RELAY["Outbox relay / CDC consumer"]
    CASS["Cassandra: orders_by_customer"]
    NEO["Neo4j: quan hệ mua hàng"]
    UI -->|"Đọc nhanh: thử GET"| REDIS
    UI -->|"Cache miss: đọc; lệnh nghiệp vụ: ghi"| MONGO
    MONGO -->|"Sự kiện đã commit"| RELAY
    RELAY -->|"Upsert projection"| CASS
    RELAY -->|"Upsert quan hệ"| NEO
    UI -.->|"Sau khi ghi thành công: DEL best effort"| REDIS
    UI -->|"Truy vấn danh sách"| CASS
    UI -->|"Truy vấn quan hệ"| NEO
~~~

Ở đây, ta **chọn** MongoDB làm nguồn gốc đơn hàng vì cần cập nhật từng document, điều kiện phiên bản và giao dịch cho thay đổi nhiều document khi cần. Đó là quyết định kiến trúc của ví dụ, không phải đặc tính bắt buộc của mọi hệ NoSQL. Cassandra và Neo4j mang đến đường truy vấn thích hợp, còn Redis hấp thụ các lượt đọc lặp lại.

**Chú ý về chỉ mục:** index `_id` hoặc index hỗ trợ truy vấn trong MongoDB là cấu trúc do chính database quản lý cùng dữ liệu gốc. Nó không tương đương với một projection nghiệp vụ do ứng dụng duy trì ở Cassandra. Projection có schema, độ trễ, quy trình vận hành và cơ chế khôi phục độc lập.

## 4. Dòng thời gian đọc, ghi và đồng bộ

### 4.1. Đọc bằng cache-aside

Với mô hình *cache-aside* (lazy loading), ứng dụng điều phối việc đọc:

1. Nhận `GET /orders/O-108`; kiểm tra `order:v1:O-108` trong Redis.
2. Nếu cache hit và API cho phép mức mới dữ liệu đó, trả kết quả.
3. Nếu cache miss hoặc Redis lỗi, đọc document từ MongoDB.
4. Nếu MongoDB trả về đơn hợp lệ, ghi cache với TTL rồi trả dữ liệu.
5. Nếu MongoDB không có đơn, trả `404`; có thể cache kết quả âm trong thời gian rất ngắn nếu thiết kế chấp nhận, nhưng cần cân nhắc khi đơn mới có thể được tạo ngay.

Mã Java minh họa với MongoDB Java Driver và Jedis (các đối tượng driver được khởi tạo và quản lý vòng đời ở lớp cấu hình):

~~~java
import com.mongodb.client.MongoCollection;
import org.bson.Document;
import redis.clients.jedis.JedisPooled;
import redis.clients.jedis.exceptions.JedisException;

import java.util.Optional;
import java.util.logging.Logger;

import static com.mongodb.client.model.Filters.eq;

public final class OrderReader {
    private static final Logger LOG = Logger.getLogger(OrderReader.class.getName());
    private final MongoCollection<Document> orders;
    private final JedisPooled redis;

    public OrderReader(MongoCollection<Document> orders, JedisPooled redis) {
        this.orders = orders;
        this.redis = redis;
    }

    public Optional<Document> findById(String orderId) {
        String key = "order:v1:" + orderId;

        try {
            String cached = redis.get(key);
            if (cached != null) {
                return Optional.of(Document.parse(cached));
            }
        } catch (JedisException ex) {
            LOG.warning("Redis unavailable; read from MongoDB");
        }

        // Truy vấn nguồn gốc. Lỗi MongoDB cần được báo cho tầng API.
        Document order = orders.find(eq("_id", orderId)).first();
        if (order == null) {
            return Optional.empty();
        }

        try {
            redis.setex(key, 60, order.toJson()); // TTL 60 giây, chỉ là ví dụ
        } catch (JedisException ex) {
            LOG.warning("Redis unavailable; response still uses MongoDB");
        }
        return Optional.of(order);
    }
}
~~~

Đoạn mã chủ ý đơn giản: chưa bao gồm policy về dữ liệu nhạy cảm, kích thước cache, phiên bản serialization, timeout, circuit breaker hoặc cơ chế chống nhiều cache miss đồng thời (*cache stampede*). Khi áp dụng thực tế, cần cấu hình các vấn đề này. Thời gian sống 60 giây chỉ là ví dụ, không phải cam kết nhất quán.

### 4.2. Ghi vào nguồn gốc rồi cập nhật các bản sao

Thứ tự khuyến nghị cho lệnh nghiệp vụ `markPaid(orderId)`:

1. Kiểm tra quyền, trạng thái hợp lệ và mã yêu cầu idempotency.
2. Ghi thay đổi vào MongoDB bằng điều kiện trạng thái/phiên bản để tránh ghi đè cập nhật đồng thời.
3. Ghi **bản ghi outbox** trong cùng giao dịch MongoDB khi cần bảo đảm rằng sự kiện sẽ được phát cho projection. Chỉ xác nhận thành công sau khi transaction commit.
4. Sau commit, cố gắng xóa cache Redis tương ứng. Nếu xóa thất bại, ghi nhận lỗi để retry/cảnh báo và dựa vào TTL như lớp bảo vệ bổ sung.
5. Worker chuyển sự kiện từ outbox, cập nhật Cassandra và Neo4j; đánh dấu tiến độ sau khi các đích cần thiết đã xử lý thành công.

~~~text
MongoDB transaction:
    UPDATE orders
       SET status = "PAID", version = version + 1
     WHERE _id = "O-108" AND version = expectedVersion
    ASSERT matchedCount == 1
    INSERT outbox(eventId, orderId, newVersion, type = "OrderPaid")
COMMIT

try Redis.DEL("order:v1:O-108")   // sau commit, không tham gia giao dịch

Outbox worker:
    đọc OrderPaid(eventId, orderId, newVersion)
    cập nhật/ghi mới orders_by_customer trong Cassandra
    cập nhật các quan hệ liên quan trong Neo4j (nếu sự kiện ảnh hưởng)
    ghi tiến độ; retry an toàn khi gặp lỗi
~~~

Đây là **mã giả về hợp đồng xử lý**, không phải một giao dịch ACID chung giữa MongoDB, Redis, Cassandra và Neo4j. Với MongoDB, giao dịch nhiều document cần cấu hình triển khai có hỗ trợ transaction; nếu chỉ cập nhật một document, bản thân thao tác cập nhật một document đã có tính nguyên tử ở mức document. Sử dụng outbox yêu cầu event ID ổn định, cơ chế phát sự kiện, nơi lưu tiến độ và xử lý phát lại.

Tại sao không cập nhật MongoDB rồi viết thẳng sang Cassandra và Redis trong cùng request? Vì request có thể chết sau khi một hệ đã ghi thành công. Nếu không có giao dịch phân tán được thiết kế rõ ràng, ứng dụng có thể trả lỗi dù MongoDB đã thay đổi, hoặc trả thành công khi projection chưa cập nhật. **Transactional outbox** giảm khoảng trống “đã commit dữ liệu nhưng chưa ghi nhận sự kiện phải phát”; nó không khiến mọi projection đồng bộ ngay lập tức.

### 4.3. Độ trễ xuất hiện ở đâu?

| Thời điểm | MongoDB (gốc) | Redis (cache) | Cassandra / Neo4j (dẫn xuất) |
|---|---|---|---|
| `t0` | `PENDING` | Có thể đang giữ `PENDING` | Dữ liệu liên quan đến `PENDING` |
| `t1`: commit `PAID` | `PAID` | Có thể vẫn `PENDING` | Có thể vẫn là bản cũ |
| `t2`: xóa cache thành công | `PAID` | Miss; lượt đọc sau tải từ gốc | Có thể vẫn là bản cũ |
| `t3`: worker xử lý sự kiện | `PAID` | Dần có `PAID` | Được cập nhật thành projection mới |

Khoảng `t1 → t2` tạo độ trễ cache. Khoảng `t1 → t3` tạo **projection lag**. Nếu API yêu cầu “sau khi thanh toán phải thấy trạng thái mới nhất”, có thể đọc trực tiếp từ nguồn gốc ở thao tác xác nhận, hoặc thực hiện cơ chế đồng bộ/đợi projection đến phiên bản mong muốn với timeout rõ ràng. Không nên hứa *read-your-writes* qua projection cập nhật bất đồng bộ nếu chưa có cơ chế tương ứng.

## 5. Những bẫy nhất quán cần nhận diện

### 5.1. TTL và xóa cache không triệt tiêu mọi race condition

Xem tình huống:

1. Request A cache miss, đọc `PENDING` từ MongoDB.
2. Request B commit `PAID` rồi xóa key Redis.
3. Request A vừa đọc xong, ghi lại `PENDING` vào Redis.

Kết quả: cache vẫn chứa giá trị cũ **sau khi đã thực hiện xóa**. TTL làm giảm thời gian tồn tại của bản cũ nhưng không giải quyết hoàn toàn cuộc đua. Với trường hợp nhạy cảm, cân nhắc đọc trực tiếp nguồn gốc, đưa version vào cache, áp dụng cập nhật có điều kiện hoặc thiết kế quy trình vô hiệu hóa/đồng bộ chặt hơn. Luôn đánh giá chính xác cửa sổ stale mà nghiệp vụ chịu được.

Một vài chiến lược cache phổ biến:

| Chiến lược | Cách thực hiện | Điểm cần chú ý |
|---|---|---|
| Cache-aside | Ứng dụng đọc cache, miss thì đọc gốc và lưu cache | Dễ triển khai; phải chủ động invalidation và xử lý cache stampede |
| Write-through | Mỗi thao tác ghi đi qua lớp đồng bộ cache/gốc | Cần thiết kế thứ tự và kết quả lỗi; không mặc nhiên tạo giao dịch xuyên hai kho |
| Write-behind | Đưa ghi vào cache/hàng đợi rồi đẩy về gốc sau | Dễ mất dữ liệu hoặc đảo thứ tự nếu cache/queue chưa đủ độ bền; chỉ dùng khi chấp nhận rủi ro đó |
| TTL / refresh ahead | Hết hạn hoặc làm mới trước khi hết hạn | Có thể phục vụ bản cũ; phải cân bằng tải làm mới và độ mới |

Cache hữu ích nhất khi tỷ lệ đọc lặp lại cao, dữ liệu có thể tái tạo và cửa sổ stale được xác định. Cache hit rate cao không chứng minh dữ liệu đúng; phải đo cả độ trễ cập nhật, số lần phục vụ bản cũ và ảnh hưởng đến nghiệp vụ.

### 5.2. Sự kiện trùng, đến muộn hoặc đảo thứ tự

Worker cập nhật dữ liệu dẫn xuất thường xử lý *at least once*: một sự kiện có thể được nhận lại sau timeout, retry hoặc failover. Hai sự kiện `OrderPaid(version=8)` và `OrderCancelled(version=9)` cũng có thể tới consumer theo thứ tự ngược. Nếu cập nhật vô điều kiện, bản dẫn xuất có thể quay lùi về phiên bản cũ.

Biện pháp:

- Mỗi sự kiện có `eventId`, `aggregateId` và `version` hoặc thứ tự có ý nghĩa trong phạm vi một aggregate.
- Consumer idempotent: cùng sự kiện xử lý lại không tạo thêm đơn/cạnh, không tăng doanh số hai lần.
- Projection chỉ áp dụng sự kiện khi phiên bản hợp lệ; cần quy tắc xử lý sự kiện thiếu đoạn và đảo thứ tự. Trong một số mô hình, phải đọc lại trạng thái gốc rồi xây dựng lại projection.
- Lưu checkpoint và quản lý dead-letter/retry; thiết kế thời hạn giữ sự kiện đủ cho phục hồi.

Ví dụ với Cassandra, nên thiết kế bảng theo truy vấn (`customerId` làm partition key, thời gian/mã đơn để sắp xếp) và xác định cách kiểm soát phiên bản khi cùng hàng được cập nhật nhiều lần. Một thao tác `INSERT`/upsert thông thường **không tự bảo đảm chống ghi đè bằng sự kiện cũ**; cần cơ chế ghi có điều kiện hoặc bước kiểm soát thứ tự phù hợp. Với Neo4j, `MERGE` giúp tránh tạo quan hệ trùng trong điều kiện schema/constraint được thiết kế đúng, nhưng chưa giải quyết việc sự kiện cũ ghi đè thuộc tính mới.

### 5.3. Không phải mọi bản sao đều tái dựng được

Một projection từ sự kiện `OrderPaid` có thể tái tạo nếu hệ thống còn snapshot gốc và đủ lịch sử biến đổi. Nếu đã xóa sự kiện, dữ liệu gốc không chứa lịch sử cần thiết, hoặc phép tính dùng thông tin ngoài không còn lưu, phép “rebuild từ hiện tại” có thể cho kết quả khác ban đầu.

Vì thế cần định nghĩa **có thể tái dựng từ nguồn nào, tại thời điểm nào, với phiên bản logic nào**, cùng retention, snapshot, backup và quy trình khôi phục thử nghiệm.

## 6. Chọn database theo vai trò, thay vì gán vai trò cố định cho database

### MongoDB: document và cập nhật theo thực thể

Thích hợp khi một thực thể có cấu trúc document, cần truy cập theo ID hoặc điều kiện truy vấn trên thuộc tính. Trong ví dụ, `orders` là nguồn gốc. Có thể tạo index hỗ trợ truy vấn nghiệp vụ; cập nhật có điều kiện và `version` để chống mất cập nhật. Các thao tác quan trọng cần kiểm tra write concern, read concern, lựa chọn node đọc và hợp đồng nhất quán của ứng dụng.

MongoDB cũng có thể chỉ chứa **bản dẫn xuất** (ví dụ collection `daily_sales_summary`). Vai trò do nguồn cập nhật và quyền sở hữu quyết định.

### Redis: key-value với độ trễ thấp

Redis thường làm cache cho document, khóa rate limit hoặc dữ liệu tạm. Dùng namespace/version của key, TTL phù hợp, giới hạn kích thước, timeout và chiến lược miss. Cơ chế persistence và replication của Redis phụ thuộc cấu hình; không mặc nhiên coi dữ liệu Redis là bền vững.

Nếu Redis được chọn làm **nguồn gốc** của một loại dữ liệu (chẳng hạn trạng thái phiên sống ngắn), cần xác định chấp nhận mất mát tới mức nào, hành vi khi restart/failover và có cần sao lưu hay không. “Dùng Redis” không đồng nghĩa “chỉ dùng cache”.

### Cassandra: wide-column phục vụ truy vấn và phân vùng

Cassandra phù hợp với dữ liệu phân tán khối lượng lớn, truy vấn biết trước theo partition key và tốc độ ghi cao. Trong ví dụ, `orders_by_customer` là projection được cập nhật từ MongoDB. Thiết kế partition key, clustering column, kích thước partition và TTL cần bám theo truy vấn; không bê nguyên cấu trúc collection MongoDB sang rồi kỳ vọng truy vấn tùy ý.

Cassandra cũng có thể **là nguồn gốc** của sự kiện thiết bị/telemetry nếu ứng dụng ghi trực tiếp vào đó. Mức nhất quán đọc/ghi phụ thuộc replication factor, consistency level, mô hình lỗi và cách thiết kế ghi; không mặc định có giao dịch ACID toàn cục như một hệ quan hệ truyền thống.

### Neo4j: mô hình quan hệ và truy vấn đồ thị

Neo4j phù hợp khi mô hình trọng tâm là node, edge và đường đi: quan hệ người dùng, sản phẩm, phụ thuộc, quyền truy cập nhiều cấp. Trong ví dụ, quan hệ mua hàng được xây từ dữ liệu đơn hàng. Cần thiết kế constraint/uniqueness và thao tác tạo/cập nhật quan hệ an toàn khi retry.

Ngược lại, nếu sản phẩm cho phép người quản trị **chỉnh sửa trực tiếp** quan hệ trong Neo4j và Neo4j được xác lập là nơi có thẩm quyền, chính các quan hệ ấy là dữ liệu gốc. Lúc đó không được tùy tiện ghi đè từ một projection khác.

## 7. Quyết định thiết kế theo yêu cầu nhất quán và khôi phục

Trước khi lưu một tập dữ liệu, hãy trả lời lần lượt:

1. **Ai được quyền thay đổi?** Nêu một nguồn có thẩm quyền cho từng thực thể/trường dữ liệu; chỉ định cách xử lý khi nhiều dịch vụ cùng tham gia.
2. **Truy vấn nào cần tối ưu?** Theo ID, theo khách và thời gian, theo quan hệ đồ thị, hay theo thống kê tổng hợp? Từ đó mới chọn document, key-value, wide-column hoặc graph.
3. **Chấp nhận cũ bao lâu?** Ví dụ danh sách gợi ý có thể trễ vài giây, nhưng quyết định “đã thanh toán để giao hàng” phải kiểm tra nguồn được xác nhận. Những con số này phải do nghiệp vụ quyết định và đo đạc.
4. **Nếu bản sao biến mất sẽ làm gì?** Nạp cache lại, phát lại outbox, rebuild projection từ snapshot hay khôi phục backup? Nếu không có câu trả lời, đừng xem bản sao là có thể bỏ đi.
5. **Nếu mạng bị chia cắt hoặc một kho ngừng hoạt động thì sao?** Quy định timeout, retry có giới hạn, idempotency và hành vi trả lỗi hoặc phục vụ bản cũ có điều kiện.

Một bảng quyết định minh họa:

| Nhu cầu | Đường truy cập gợi ý | Vì sao |
|---|---|---|
| Xác nhận đơn vừa được thanh toán | MongoDB `orders` theo ID, đủ mức nhất quán cần thiết | Quyết định nghiệp vụ dựa vào nguồn có thẩm quyền |
| Xem chi tiết đơn được đọc nhiều lần | Redis cache-aside → MongoDB khi miss | Giảm độ trễ và tải; chấp nhận/kiểm soát staleness |
| Lấy 50 đơn gần nhất của khách | Cassandra `orders_by_customer` | Tối ưu truy vấn theo partition/clustering, cho phép projection lag đã xác định |
| Tìm khách đã mua các sản phẩm có liên hệ | Neo4j projection | Tối ưu truy vấn mô hình graph; cần xử lý dữ liệu trễ |
| Đọc số dư điểm thưởng để trừ điểm | Nguồn gốc có kiểm soát cạnh tranh | Tránh ghi đè và chi tiêu hai lần; cache chỉ là tham khảo nếu chưa có đồng bộ chặt |

**Bảo mật và xóa dữ liệu** cũng nằm trong thiết kế: yêu cầu xóa/chỉnh sửa dữ liệu cá nhân ở nguồn gốc phải được lan truyền đến cache và projection có liên quan. Hết TTL không thay thế chính sách xóa; quyền truy cập, mã hóa, giới hạn retention và che thông tin nhạy cảm phải áp dụng tại từng kho.

## 8. Sự cố thực tế và cách kiểm chứng

| Sự cố | Ứng xử mong muốn | Điều cần giám sát |
|---|---|---|
| Redis timeout hoặc bị xóa sạch | Đọc từ gốc nếu còn khả năng đáp ứng; giới hạn concurrency và timeout để tránh dồn tải | Cache hit/miss, thời gian gọi Redis, tải tăng lên MongoDB |
| MongoDB không sẵn sàng | Các thao tác cần sự thật mới phải trả lỗi phù hợp; chỉ phục vụ stale cache nếu API và nghiệp vụ cho phép rõ ràng | Tỷ lệ lỗi ghi/đọc, replication/availability, thời gian phục hồi |
| Consumer cập nhật Cassandra/Neo4j bị ngừng | Giữ sự kiện để xử lý bù, không cho tiến độ đi qua sự kiện chưa xử lý theo hợp đồng | Outbox backlog, tuổi sự kiện cũ nhất, projection lag, lỗi retry |
| Sự kiện bị gửi hai lần hoặc đảo thứ tự | Consumer idempotent, kiểm tra version, có cơ chế xây dựng lại | Số sự kiện trùng, xung đột phiên bản, hàng lỗi |
| Cần thay đổi mô hình projection | Tạo schema mới, snapshot + replay/catch-up an toàn, so sánh và chuyển dần truy vấn | Tiến độ backfill, sai khác giữa nguồn và projection, độ trễ đồng bộ |

Kịch bản kiểm thử tối thiểu cho thiết kế ví dụ:

1. **Cache hit/miss:** tạo một đơn trong MongoDB; truy vấn lần đầu từ gốc, lần sau có thể từ Redis; xóa key rồi xác minh kết quả vẫn đúng.
2. **Cập nhật cạnh tranh:** gửi hai yêu cầu đổi trạng thái với cùng `expectedVersion`; chỉ một yêu cầu được cập nhật và yêu cầu còn lại nhận xung đột hoặc được xử lý lại có chủ đích.
3. **Cache lỗi:** tạm ngừng Redis; kiểm tra đường đọc từ MongoDB và lỗi cache không làm hỏng giao dịch ghi đơn.
4. **Consumer lỗi và retry:** ngừng consumer, tạo sự kiện, bật lại; xác minh projection hội tụ về nguồn và không bị nhân đôi dữ liệu khi phát lại.
5. **Race và đảo thứ tự:** cố ý tạo tình huống đọc cũ rồi ghi cache sau khi nguồn đổi; phát sự kiện phiên bản 9 trước phiên bản 8; xác nhận policy stale/version xử lý đúng.
6. **Rebuild:** xóa môi trường projection dùng cho thử nghiệm, nạp lại từ snapshot/lịch sử nguồn; đối chiếu số lượng, phiên bản và các trường quan trọng.

Không thể dùng cache hit rate hoặc độ trễ trung bình làm tiêu chí duy nhất. Với hệ nhiều NoSQL, nên thêm các chỉ số **độ mới dữ liệu**, **độ trễ đồng bộ**, **sai khác đối soát**, **khả năng phục hồi** và **số lần xử lý lại thất bại**.

## 9. Tự kiểm tra

**Tình huống A.** Redis chứa `inventory:SKU-42 = 5`, nhưng kho có thẩm quyền đã ghi tồn kho `3`. Có được dựa vào Redis để chấp nhận mua 5 sản phẩm không?

**Trả lời:** Không, nếu Redis chỉ là cache và thao tác này cần bảo đảm không bán vượt tồn. Phải kiểm tra và giữ chỗ/trừ hàng tại nguồn có kiểm soát cạnh tranh theo hợp đồng nghiệp vụ.

**Tình huống B.** Cassandra lưu bảng đơn hàng theo khách, dữ liệu cập nhật từ sự kiện MongoDB. Cassandra chứa đầy đủ dữ liệu và có replication. Nó có trở thành nguồn gốc không?

**Trả lời:** Không chỉ vì chứa đủ dữ liệu hoặc có replication. Trong kiến trúc đang xét, lệnh nghiệp vụ ghi MongoDB, còn Cassandra được tái dựng từ sự kiện và không có quyền độc lập quyết định trạng thái đơn.

**Tình huống C.** Redis lưu bảng xếp hạng được tính từ Cassandra, còn Cassandra lại lấy từ các giao dịch MongoDB. Redis thuộc loại nào?

**Trả lời:** Xét theo nguồn gốc, bảng xếp hạng là dữ liệu **dẫn xuất**. Redis đang đóng vai trò **cache** của kết quả dẫn xuất ấy. Hai khái niệm mô tả hai khía cạnh khác nhau nên có thể đồng thời đúng.

**Tình huống D.** Đã xóa cache ngay sau khi cập nhật MongoDB; liệu mọi lượt đọc tiếp theo đều thấy trạng thái mới?

**Trả lời:** Chưa chắc. Request đang đọc giá trị cũ có thể ghi lại cache sau thao tác xóa; replica đọc có thể trễ; projection bất đồng bộ có thể chưa xử lý xong. Cần thiết kế theo mức nhất quán mà API thực sự cam kết.

## 10. Ghi nhớ

- **Kho dữ liệu gốc** quyết định sự thật trong phạm vi sở hữu và phải có quy trình cập nhật, khôi phục phù hợp.
- **Cache** tăng tốc truy cập bằng bản sao có thể làm mới, nhưng phải tính đến stale data, cache miss, eviction và race condition.
- **Dữ liệu dẫn xuất** tối ưu truy vấn mới bằng chuyển đổi/tổng hợp dữ liệu; cần pipeline, idempotency, kiểm soát phiên bản và khả năng tái dựng.
- **MongoDB, Redis, Cassandra, Neo4j là công nghệ; “gốc”, “cache”, “dẫn xuất” là vai trò kiến trúc**. Vai trò do hợp đồng sở hữu dữ liệu và luồng cập nhật quyết định.
- Khi kết hợp nhiều kho, hãy thiết kế từ câu hỏi **“Dữ liệu nào có thẩm quyền, được đồng bộ theo cách nào, stale được bao lâu và phục hồi ra sao?”** rồi mới chọn driver, chỉ mục và kỹ thuật tối ưu.
