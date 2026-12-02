# Dùng Redis làm nguồn dữ liệu gốc nhưng không đánh giá độ bền và loại bỏ dữ liệu

## 1. Bối cảnh và bản chất của lỗi

Trong mô-đun **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java học cách đọc/ghi trên MongoDB, Redis, Cassandra và Neo4j, đồng thời phải cân nhắc nhất quán, chỉ mục, giao dịch, mở rộng và xử lý lỗi. Một sai lầm dễ xảy ra là thấy Redis có tốc độ truy cập rất thấp về độ trễ, hỗ trợ cấu trúc dữ liệu phong phú và có thể bật persistence, rồi mặc định mọi ghi thành công vào Redis đều đã được lưu bền vững như yêu cầu của hệ thống nghiệp vụ.

Ví dụ dịch vụ đặt hàng ghi thẳng vào Redis:

~~~text
SET order:10042 {"customerId":"C17","amount":275000,"status":"PAID"}
→ OK
→ Trả HTTP 201 Created
~~~

Ứng dụng coi Redis là **nguồn dữ liệu gốc** (*system of record*): nếu không còn key này thì không thể dựng lại đơn hàng từ nguồn độc lập. Cách làm trên có thể hoạt động lâu dài trong thử nghiệm. Tuy nhiên, nếu cấu hình có chính sách loại bỏ key khi đầy bộ nhớ, key hết hạn, persistence không đáp ứng độ mất dữ liệu chấp nhận được, hoặc một primary hỏng trước khi bản ghi được sao chép và ghi bền vững, đơn hàng đã xác nhận với người dùng có thể biến mất.

**Redis có thể được vận hành như một cơ sở dữ liệu chính trong những trường hợp thích hợp**, nhưng quyết định đó cần một hợp đồng rõ ràng về độ bền, dung lượng, khả năng khôi phục và sự mất dữ liệu chấp nhận được. Lỗi cần tránh là **không kiểm tra hợp đồng ấy trước khi xem phản hồi ghi thành công là hoàn tất nghiệp vụ**.

### Những câu hỏi phải trả lời trước khi đưa Redis làm nguồn chính

| Câu hỏi | Ý nghĩa |
| --- | --- |
| Nếu key mất hẳn, có thể dựng lại từ nguồn khác không? | Phân biệt cache có thể tái tạo và dữ liệu gốc không thể mất |
| Khi Redis xác nhận ghi, dữ liệu đã nằm ở đâu? | Bộ nhớ primary, file AOF/RDB, replica hay bản sao lưu độc lập |
| Chấp nhận mất bao nhiêu ghi vừa xác nhận? | **RPO** (*Recovery Point Objective*) – mục tiêu điểm khôi phục |
| Dịch vụ có thể ngừng bao lâu để phục hồi? | **RTO** (*Recovery Time Objective*) – mục tiêu thời gian khôi phục |
| Khi gần hết RAM hoặc đầy ổ đĩa sẽ xảy ra gì? | Key bị eviction, lệnh ghi thất bại, persistence lỗi hoặc ứng dụng bị gián đoạn |
| TTL, xóa key và failover có được kiểm soát không? | Phòng mất dữ liệu do chính sách thay vì do lỗi lập trình đơn lẻ |
| Đã thử phục hồi từ bản sao lưu hay chưa? | Có bản sao lưu chưa đồng nghĩa có khả năng khôi phục |

RPO và RTO phải được thống nhất theo nghiệp vụ. Với cache trang sản phẩm, mất toàn bộ key có thể chấp nhận được. Với lịch sử thanh toán, đơn hàng hoặc số dư tài khoản, ngay cả một ghi đã xác nhận bị mất cũng có thể tạo hậu quả nghiêm trọng; hệ thống cần thiết kế bảo đảm phù hợp, kiểm thử và đối soát độc lập.

## 2. Phân biệt TTL, eviction và persistence

Ba khái niệm này giải quyết các vấn đề khác nhau và thường bị đánh đồng:

- **TTL/expiration:** một key được đặt thời hạn sống; Redis có thể xóa khi hết hạn, dù còn rất nhiều RAM. Đây là quy tắc vòng đời do ứng dụng hoặc thao tác vận hành đặt ra.
- **Eviction:** khi bộ nhớ chịu sự điều khiển của giới hạn cấu hình, Redis có thể chủ động loại bỏ key theo chính sách để có chỗ cho thao tác mới. Tập key được chọn phụ thuộc chính sách, không phụ thuộc trực tiếp vào giá trị nghiệp vụ của chúng.
- **Persistence:** cơ chế ghi lại trạng thái từ bộ nhớ ra nơi lưu trữ để tải lại sau restart. Nó không ngăn key bị hết TTL, eviction hay bị xóa hợp lệ trước thời điểm tạo bản ghi bền vững.

Ví dụ:

~~~text
SET user:42 "..." EX 3600   # Key tự hết hạn sau 3.600 giây
SET user:43 "..."           # Không có TTL trong lệnh ghi này
DEL user:43                 # Xóa chủ động
~~~

Kể cả khi Redis bật AOF và replica, lệnh SET với EX vẫn cố ý làm key hết hạn; xóa key là một thay đổi trạng thái cũng có thể được lưu vào dữ liệu phục hồi. Vì vậy **bật persistence không biến key có TTL thành dữ liệu lưu vĩnh viễn**.

### Các chính sách eviction thường gặp

| Chính sách | Khi bộ nhớ đạt giới hạn | Tác động tới dữ liệu gốc |
| --- | --- | --- |
| **noeviction** | Từ chối các lệnh ghi cần thêm bộ nhớ theo điều kiện Redis áp dụng; các lệnh khác có thể tiếp tục | Tránh loại bỏ key vì eviction, nhưng bắt buộc xử lý lỗi ghi và áp lực bộ nhớ |
| **allkeys-lru / allkeys-lfu** | Có thể loại bỏ key bất kỳ theo ước lượng LRU/LFU | Rất nguy hiểm nếu key là dữ liệu duy nhất |
| **allkeys-random** | Loại bỏ key ngẫu nhiên | Không phù hợp cho dữ liệu không được phép mất |
| **volatile-lru / volatile-lfu** | Chỉ chọn trong nhóm key có thời hạn hết hạn | Key nghiệp vụ có TTL vẫn có thể mất trước hạn |
| **volatile-ttl / volatile-random** | Chỉ chọn trong nhóm key có TTL theo chính sách tương ứng | Có TTL không đồng nghĩa được giữ tới tận lúc hết hạn |

Tên chính sách và lựa chọn hỗ trợ có thể khác theo phiên bản, chế độ triển khai hoặc dịch vụ Redis tương thích. Trong hệ thống thực tế, cần đọc **cấu hình đang chạy trên từng node** thay vì dựa vào mặc định của một ví dụ trên mạng.

**Điểm dễ bỏ sót:** noeviction bảo vệ khỏi việc tự loại bỏ key do chính sách eviction, nhưng không ngăn DEL, EXPIRE, TTL có sẵn, mất dữ liệu vì persistence/failover hay việc write bị từ chối khi thiếu bộ nhớ. Các chính sách volatile cũng không thể coi là lớp bảo vệ của dữ liệu gốc: nếu không đủ key có TTL để giải phóng, thao tác ghi vẫn có thể thất bại.

## 3. Persistence của Redis: RDB và AOF đáp ứng những gì?

Redis thường lưu và xử lý dữ liệu trong RAM; cơ chế lưu bền vững phải được cấu hình, giám sát và kiểm chứng đúng với mục tiêu phục hồi.

| Cấu hình/cơ chế | Cách hoạt động khái quát | Rủi ro còn lại |
| --- | --- | --- |
| **Không bật persistence** | Sau restart có thể không có dữ liệu để tải lại | Mất toàn bộ dữ liệu lưu ở process nếu không có nguồn phục hồi khác |
| **RDB snapshot** | Định kỳ tạo ảnh chụp dữ liệu tại một thời điểm | Có thể mất các ghi phát sinh sau snapshot cuối; khoảng mất phụ thuộc cấu hình và thời điểm lỗi |
| **AOF, fsync everysec** | Ghi log thao tác thay đổi và yêu cầu đồng bộ đĩa xấp xỉ mỗi giây | Thông thường có thể mất các ghi gần nhất khi sự cố; cửa sổ thực tế phụ thuộc OS, storage và lỗi |
| **AOF, fsync always** | Yêu cầu đồng bộ bền vững thường xuyên hơn | Tăng chi phí độ trễ/IO; vẫn cần đánh giá phần cứng, lỗi hệ thống, failover, backup |
| **AOF, fsync no** | Để hệ điều hành quyết định lúc flush | Cửa sổ mất dữ liệu khó kiểm soát hơn |
| **RDB + AOF** | Kết hợp cơ chế snapshot và log ghi | Tăng lựa chọn phục hồi; không tự loại bỏ các nguy cơ eviction, TTL, lỗi ghi hoặc failover |

**Lưu ý về xác nhận thành công:** phản hồi OK của SET không được tự động diễn giải thành cam kết dữ liệu đã ở một bản sao bền vững, đã sang replica và có thể phục hồi với RPO = 0. Mức bảo đảm phụ thuộc phiên bản Redis, cấu hình fsync, loại lưu trữ, chế độ replica và cách ứng dụng xử lý lỗi. AOF rewrite hoặc snapshot vẫn cần tài nguyên I/O và khoảng trống đĩa; giám sát chỉ số thành công của quá trình ghi bền vững là bắt buộc.

Một ví dụ cấu hình dành cho **đánh giá trong môi trường thử nghiệm**:

~~~conf
# Mục đích: khảo sát cơ chế, không phải cấu hình production mặc định.
appendonly yes
appendfsync everysec
maxmemory-policy noeviction
~~~

Ở đây, AOF everysec **không** cam kết không mất ghi gần thời điểm sự cố. Noeviction **không** bảo đảm mọi lệnh ghi luôn thành công. Cần quyết định có dùng snapshot RDB bổ sung hay không, chọn kích thước bộ nhớ, định mức đĩa, địa điểm lưu backup và lịch kiểm thử khôi phục dựa trên hệ thống thật.

Nếu yêu cầu nghiệp vụ là “không thể mất bất kỳ giao dịch nào đã xác nhận”, phải đánh giá toàn bộ kiến trúc xác nhận ghi và khôi phục, không chỉ đổi everysec thành always.

## 4. Replica, Sentinel và Cluster không thay thế độ bền

Replication giúp tăng sẵn sàng và hỗ trợ failover, nhưng trên nhiều chế độ Redis, replication từ primary sang replica diễn ra **không đồng bộ**. Một ghi có thể được xác nhận cho Java client trước khi mọi replica nhận đủ. Nếu primary chết ngay sau đó, replica được chọn lên primary mới có thể chưa chứa ghi ấy.

~~~mermaid
sequenceDiagram
    participant J as Java client
    participant P as Redis primary
    participant R as Redis replica
    J->>P: SET order:10042 ...
    P-->>J: OK
    Note over J: Ứng dụng xác nhận đơn hàng
    Note over P,R: Replica chưa bắt kịp ghi mới
    Note over P: Primary gặp sự cố
    R-->>J: Được chuyển thành primary mới
    Note over R: Có thể thiếu order:10042
~~~

Cần phân biệt rõ:

- **Replication** là sao chép dữ liệu giữa các node, không mặc định ghi xuống đĩa.
- **Sentinel** giám sát và điều phối failover trong kiến trúc phù hợp; nó không tự tạo cơ chế giao dịch đồng thuận bảo đảm không mất ghi.
- **Redis Cluster** phân vùng key và hỗ trợ failover, nhưng việc tăng số node không làm mất đi mọi cửa sổ mất dữ liệu khi chuyển primary.
- Lệnh **WAIT** có thể đợi số replica xác nhận đã nhận các ghi trước đó trên cùng kết nối; xác nhận đã nhận **không** đồng nghĩa dữ liệu đã fsync bền vững và cũng không biến toàn hệ thống thành giao dịch strongly consistent.
- Một số phiên bản có cơ chế yêu cầu xác nhận AOF trên node liên quan, nhưng vẫn phải đối chiếu phiên bản, giới hạn lệnh, hành vi failover và RPO trên môi trường thực.

Không được tự coi số replica bằng số bản sao lưu. Replica có thể nhận cả lệnh xóa nhầm, key hết hạn, hoặc trạng thái dữ liệu sai; backup độc lập cần giữ nhiều thời điểm khôi phục và được kiểm tra restore.

## 5. Một chuỗi sự cố thường gặp trong ứng dụng Java

Giả sử service đặt hàng chạy Spring Boot, dùng Redis làm nguồn gốc:

1. Đơn hàng có mã 10042 được ghi bằng SET và API trả HTTP 201.
2. Redis có giới hạn bộ nhớ và chính sách allkeys-lru; khi lưu lượng tăng, key 10042 có thể bị eviction.
3. Hàm GET trả nil; service hiểu là “đơn không tồn tại” và yêu cầu khách tạo lại đơn.
4. Nếu thanh toán hoặc sự kiện giao hàng đã phát ra từ dịch vụ khác, hệ thống xuất hiện **sai lệch liên dịch vụ** và có thể tạo đơn trùng.

Một chuỗi khác là replica chưa nhận kịp ghi mới khi failover. Dù policy là noeviction, một ghi vừa được xác nhận vẫn có thể bị mất nếu cấu hình bền vững/khôi phục không đáp ứng hợp đồng.

Các lỗi này thường không xuất hiện khi test đơn luồng với dữ liệu nhỏ. Chúng cần được kiểm chứng khi tăng memory pressure, restart node, failover, làm đầy ổ đĩa hoặc tắt kết nối mạng giữa primary và replica.

### Vì sao retry không luôn chữa được?

Khi ghi Redis timeout, ứng dụng có thể không biết lệnh đã thực thi hay chưa. Retry mù quáng với thao tác tăng số dư bằng INCRBY hoặc thay trạng thái đơn hàng có tác dụng phụ có thể xử lý hai lần. Với dữ liệu nghiệp vụ, cần **idempotency key**, mã phiên bản hoặc điều kiện cập nhật rõ ràng và cơ chế đối soát để xử lý kết quả không chắc chắn.

Trường hợp dữ liệu đã bị eviction, retry GET không thể tự dựng lại dữ liệu nếu không còn nơi lưu gốc. Do đó một API chỉ gọi lại Redis khi không tìm thấy key không phải là phương án phục hồi dữ liệu.

## 6. Thiết kế phù hợp hơn khi Redis đóng vai trò cache

Với các đơn hàng cần lưu bền vững, một lựa chọn phổ biến là để **MongoDB làm system of record** và Redis làm **cache có thể tái tạo**. Cassandra hoặc database khác cũng có thể làm nguồn chính nếu mô hình dữ liệu, tính nhất quán và bảo đảm lưu trữ đáp ứng yêu cầu. Neo4j phù hợp khi dữ liệu và truy vấn có bản chất quan hệ đồ thị; không có một hệ quản trị duy nhất đúng cho mọi nghiệp vụ.

~~~mermaid
flowchart LR
    A[Java Order Service] -->|Ghi đơn hàng đã xác nhận| B[(MongoDB nguồn gốc)]
    A -->|Đọc ưu tiên| C[(Redis cache TTL)]
    C -->|Cache miss hoặc lỗi| A
    B -->|Đọc lại khi cache miss| A
    B -->|Outbox / CDC cho cập nhật| D[Cache invalidator]
    D -->|Xóa cache lỗi thời| C
~~~

Quy tắc vận hành quan trọng là **chỉ trả thành công sau khi ghi nguồn chính đáp ứng mức xác nhận được yêu cầu**. Cache có thể thất bại mà dữ liệu gốc vẫn tồn tại. Các cập nhật cần có phương án invalidation nhất quán với thay đổi ở nguồn chính; best-effort xóa cache ngay sau cập nhật vẫn có cửa sổ lỗi, vì vậy có thể cần outbox/CDC, khóa theo version và TTL ngắn tùy mức nhất quán đọc.

### Ví dụ Java với MongoDB Sync Driver và Lettuce

Ví dụ sau chỉ minh họa luồng **tạo đơn hàng và đọc lại**; thay đổi đơn hàng, chống ghi đè và đồng bộ cache sau cập nhật cần triển khai riêng theo quy tắc nhất quán đã chọn.

~~~java
import com.mongodb.WriteConcern;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoDatabase;
import io.lettuce.core.api.sync.RedisCommands;
import org.bson.Document;

import static com.mongodb.client.model.Filters.eq;

public final class OrderStore {
    private final MongoCollection<Document> orders;
    private final RedisCommands<String, String> redis;

    public OrderStore(MongoDatabase db, RedisCommands<String, String> redis) {
        this.orders = db.getCollection("orders")
                .withWriteConcern(WriteConcern.MAJORITY.withJournal(true));
        this.redis = redis;
    }

    public void create(String orderId, String customerId, long amountCents) {
        Document order = new Document("_id", orderId)
                .append("customerId", customerId)
                .append("amountCents", amountCents)
                .append("status", "CREATED");

        // MongoDB là nguồn dữ liệu gốc. Nếu insert thất bại, không
        // xác nhận tạo đơn hàng thành công.
        orders.insertOne(order);

        // Ghi cache là cơ hội tối ưu; lỗi Redis không xóa mất đơn hàng.
        try {
            redis.setex("cache:order:" + orderId, 120, order.toJson());
        } catch (RuntimeException cacheError) {
            // Production: ghi log có ngữ cảnh và tăng metric cache_write_failed.
            System.err.println("Cache write failed for order " + orderId);
        }
    }

    public Document findById(String orderId) {
        String cacheKey = "cache:order:" + orderId;
        try {
            String json = redis.get(cacheKey);
            if (json != null) {
                return Document.parse(json);
            }
        } catch (RuntimeException cacheError) {
            // Production: log và metric; tiếp tục đọc từ nguồn gốc.
        }

        Document order = orders.find(eq("_id", orderId)).first();
        if (order == null) {
            return null;
        }

        try {
            redis.setex(cacheKey, 120, order.toJson());
        } catch (RuntimeException cacheError) {
            // Cache lỗi vẫn có thể trả dữ liệu MongoDB.
        }
        return order;
    }
}
~~~

**Giới hạn của ví dụ:** MongoDB write concern majority với journal là lựa chọn minh họa một bước trong hợp đồng độ bền; vẫn cần replication, backup, vận hành và kiểm thử failover/restore của MongoDB. Cache-aside đơn giản có thể đọc giá trị cũ khi có cập nhật đồng thời; với nghiệp vụ cần nhất quán mạnh, phải thiết kế thêm quyền truy cập nguồn gốc, cache version hoặc cơ chế invalidation bền vững. Không dùng ví dụ này cho giao dịch tài chính khi chưa có ràng buộc giao dịch, idempotency và đối soát liên dịch vụ.

## 7. Nếu Redis thật sự là system of record

Có những trường hợp Redis là nguồn chính theo thiết kế: dữ liệu nóng cần truy cập cực nhanh, trạng thái đặc thù hoặc nghiệp vụ chấp nhận mức mất dữ liệu xác định. Khi đó đội ngũ cần **quyết định và kiểm chứng** những điểm sau thay vì dựa vào cấu hình mặc định:

| Khía cạnh | Quyết định cần ghi thành tài liệu |
| --- | --- |
| Phân loại dữ liệu | Key nào là nguồn chính, key nào tái tạo được, key nào được phép TTL |
| Eviction | Chính sách không cho dữ liệu gốc bị loại bỏ vì thiếu RAM; có kế hoạch xử lý write OOM |
| Memory | Định mức dữ liệu, overhead, fragmentation, client buffers, bộ nhớ dành cho fork và rewrite |
| Persistence | RDB/AOF/fsync, giám sát lỗi ghi bền vững, kiểm thử crash/restart |
| HA và replication | Số replica, topology, failover, thời gian bắt kịp, mất ghi có thể xảy ra |
| Backup | Bản sao lưu tách biệt, version/retention, bảo vệ khỏi xóa nhầm và kiểm chứng restore |
| Khôi phục | Quy trình restore, diễn tập RPO/RTO, đối soát những ghi thiếu sau failover |
| API | Xử lý timeout, lỗi OOM, duplicate, idempotency, không trả thành công khi chưa đạt mức xác nhận cần thiết |
| Observability | Cảnh báo tăng eviction, persistence lỗi, replication lag, memory/disk cao và lỗi ghi |
| Thay đổi cấu hình | Kiểm soát quyền và audit khi đổi TTL, maxmemory, eviction, AOF, backup hoặc topology |

**Tách workload:** nếu có thể, dùng Redis deployment dành riêng cho dữ liệu gốc và deployment khác cho cache. Trong cùng một instance, một chính sách allkeys eviction có thể loại bỏ cả key quan trọng; phân tách bằng tiền tố key không phải ranh giới bảo vệ bộ nhớ. Khi dùng Redis Cluster, vẫn cần tính ngân sách và quan sát **mỗi shard** vì có shard hết bộ nhớ trước các shard khác.

**Tính dung lượng:** không dùng toàn bộ RAM vật lý cho maxmemory. Persistence có thể cần fork/copy-on-write và rewrite; replica/client buffers, allocator fragmentation cùng OS cần chỗ dự phòng. Dữ liệu tăng đến điểm bão hòa sẽ chuyển từ “chạy nhanh” sang “ghi thất bại” nếu dùng noeviction. Bảo đảm dữ liệu không bị tự loại bỏ không đồng nghĩa bảo đảm dịch vụ luôn ghi được.

**Bảo vệ key:** chính sách keyspace phải tách rõ key gốc không TTL và key tạm có TTL. Không áp dụng chung decorator, middleware hoặc wrapper đặt EXPIRE cho tất cả key. Cần kiểm thử lệnh SET có tham số TTL, EXPIRE, DEL, RENAME, UNLINK và các script Lua làm thay đổi key.

## 8. Kiểm tra cấu hình và chỉ số trước khi đưa vào sử dụng

Trong môi trường thử nghiệm hoặc nơi có quyền truy cập thích hợp, có thể quan sát bằng redis-cli:

~~~sh
redis-cli CONFIG GET maxmemory
redis-cli CONFIG GET maxmemory-policy
redis-cli CONFIG GET appendonly
redis-cli CONFIG GET appendfsync
redis-cli CONFIG GET save

redis-cli INFO memory
redis-cli INFO persistence
redis-cli INFO replication
redis-cli INFO stats

redis-cli TTL order:10042
redis-cli EXISTS order:10042
~~~

Các lệnh CONFIG GET có thể bị giới hạn trên dịch vụ managed Redis; khi đó dùng bảng cấu hình và metrics tương ứng của nhà cung cấp. Đừng dùng cấu hình của một môi trường phát triển để suy ra hành vi của cụm production.

| Nhóm tín hiệu | Ví dụ trường Redis hoặc chỉ số ứng dụng | Điều cần phát hiện |
| --- | --- | --- |
| Bộ nhớ | used_memory, used_memory_peak, used_memory_rss, maxmemory, allocator fragmentation | Dung lượng gần đầy, RSS vượt ngân sách |
| Eviction / TTL | evicted_keys, expired_keys, TTL của key mẫu | Key tự mất do thiếu bộ nhớ hay do thời hạn |
| Persistence | aof_last_write_status, aof_last_bgrewrite_status, rdb_last_bgsave_status, các trạng thái rewrite/save | Lưu bền vững lỗi hoặc bị kẹt |
| Replication | role, master_link_status, master_repl_offset, replica lag | Replica tụt lại hoặc không còn kết nối |
| Lỗi ứng dụng | Redis timeout, OOM response, cache miss rate, write errors | Ứng dụng đang xác nhận ghi sai hoặc quá nhiều retry |
| Chất lượng nghiệp vụ | Số đơn thiếu, bản ghi không khớp, số sự kiện phải bù | Mất dữ liệu đã ảnh hưởng người dùng hay chưa |

Các bộ đếm như evicted_keys và expired_keys là **số tích lũy**; nên xem tốc độ tăng theo thời gian thay vì chỉ giá trị tuyệt đối. Một đợt tăng expired_keys có thể hoàn toàn bình thường với cache, nhưng bất thường nếu key đó là dữ liệu gốc. INFO và tên metrics thay đổi theo phiên bản Redis, cấu hình và nhà cung cấp; luôn kiểm chứng trường thực tế trên hệ thống.

Một chính sách cảnh báo mẫu: cảnh báo nếu **evicted_keys tăng** trên deployment chứa dữ liệu gốc, cảnh báo ngay khi persistence báo lỗi, thông báo khi bộ nhớ/đĩa vượt ngưỡng headroom, và khóa đường xác nhận nghiệp vụ nếu mức bảo đảm ghi không còn được đáp ứng. Ngưỡng định lượng phải lấy từ tải thực tế và SLO, không chọn tùy tiện.

## 9. Kiểm thử lỗi, phục hồi và đối soát

Không dừng lại ở bài test SET rồi GET. Cần làm trên môi trường cô lập có dữ liệu thử nghiệm, có giám sát và có khả năng tạo lại:

1. **Baseline:** ghi một tập key có định danh và checksum, ghi nhận thời gian ứng dụng xác nhận thao tác thành công.
2. **Memory pressure:** đưa tải lên gần giới hạn bộ nhớ với các chính sách eviction dự kiến; quan sát key mất, lệnh ghi trả lỗi và hành vi client Java.
3. **TTL:** tạo key có và không có thời hạn; kiểm tra expired_keys và chắc chắn không có dữ liệu gốc bị gắn TTL ngoài ý muốn.
4. **Restart/crash:** dừng process tại các thời điểm khác nhau sau khi ghi; đo tập key/phép ghi đã xác nhận mà không khôi phục được từ persistence.
5. **Failover:** tạo độ trễ replication rồi chuyển vai trò primary trong môi trường thử nghiệm; kiểm tra những ghi đã được xác nhận nhưng thiếu trên primary mới.
6. **Disk fault:** mô phỏng ổ đĩa gần đầy hoặc lỗi persistence; xác nhận ứng dụng không che giấu trạng thái lỗi nếu dữ liệu gốc cần độ bền cao.
7. **Backup/restore:** phục hồi trên cụm sạch; đo thời gian, số key khôi phục, sai lệch và tính toàn vẹn dữ liệu; bảo đảm phương án restore không tự ghi đè dữ liệu tốt đang chạy.
8. **Idempotency:** thử timeout sau khi lệnh Redis đã thực thi nhưng trước khi Java nhận kết quả; tránh ghi trùng khi gửi lại.
9. **Đối soát:** so sánh với nguồn sự kiện hoặc sổ cái nghiệp vụ độc lập nếu có, xác định phần phải tái tạo hoặc sửa thủ công.

Để đo mất dữ liệu, cần tập tham chiếu gồm **các ghi đã được ứng dụng xác nhận thành công**; so sánh với trạng thái sau recovery. Một bản ghi đã gửi nhưng chưa nhận xác nhận là trạng thái không chắc chắn, phải phân loại riêng. RPO quan sát được và RTO khôi phục phải so với mục tiêu đã công bố cho từng loại dữ liệu.

Không chạy các thao tác gây sự cố như FLUSHALL, SHUTDOWN hoặc cắt kết nối mạng trên production chỉ để kiểm thử. Các bài fault injection phải thực hiện trên môi trường được chuẩn bị riêng hoặc theo quy trình diễn tập đã được phê duyệt.

## 10. Những ngộ nhận cần sửa ngay

| Ngộ nhận | Thực tế cần hiểu |
| --- | --- |
| Redis rất nhanh nên thích hợp làm nơi lưu duy nhất cho mọi dữ liệu | Tốc độ thấp về độ trễ không chứng minh tính bền vững và khả năng phục hồi |
| SET trả OK nghĩa là đã nằm an toàn trên ổ đĩa và replica | Cần đối chiếu cấu hình ghi bền, replica và hợp đồng xác nhận |
| Có replica nghĩa là không mất ghi | Replication có thể trễ; failover có thể chọn bản sao thiếu ghi mới |
| Đã bật AOF thì không thể mất dữ liệu | fsync policy, lỗi đĩa, recovery và failover vẫn tạo rủi ro |
| noeviction nghĩa là không còn lỗi liên quan bộ nhớ | Lệnh ghi vẫn có thể thất bại khi bộ nhớ không đủ |
| Bật snapshot/backup sẽ giữ cả key hết TTL hoặc bị xóa | Bản lưu phản ánh trạng thái ở thời điểm tạo; phải hiểu chính sách vòng đời key |
| Dùng volatile-lru nên mọi key không TTL đều an toàn trước mọi mất mát | Chỉ giới hạn nguồn key eviction, không ngăn crash, lỗi persistence hoặc xóa chủ động |
| Dùng một Redis chung cho cache và dữ liệu gốc vẫn an toàn vì khác prefix | Prefix không tạo ranh giới về eviction, hiệu năng hay lỗi node |
| Retry mọi lỗi ghi là đủ | Timeout có trạng thái không chắc chắn; lệnh không idempotent có thể bị áp dụng lặp |

## 11. Bài tập thực hành cho Java và Redis

Thiết kế hai biến thể cho dịch vụ theo dõi đơn hàng:

- **Biến thể A:** chỉ dùng Redis lưu order; định nghĩa rõ policy eviction, TTL, persistence, replication, backup, ứng xử khi đầy RAM và RPO/RTO. Chạy thử restart/failover, báo cáo các ghi đã xác nhận nhưng không còn sau sự cố.
- **Biến thể B:** dùng MongoDB làm nguồn dữ liệu gốc và Redis làm cache có TTL 2 phút; đo cache hit/miss, đọc fallback, thời gian phản hồi và chất lượng dữ liệu khi Redis bị dừng. Bổ sung cơ chế invalidation đối với update đơn hàng và nêu cửa sổ nhất quán còn lại.

Nộp bảng so sánh theo các trục: **dữ liệu có thể tái tạo hay không, đáp ứng RPO/RTO, hành vi khi memory đầy, lỗi ghi, chi phí vận hành, độ trễ và kiểm chứng restore**. Thử ít nhất một lỗi Java client nhìn thấy (timeout hoặc OOM) và một lỗi dữ liệu (key hết TTL/eviction hoặc ghi chưa kịp replicate). Phân biệt chính xác lỗi nào làm mất dữ liệu vĩnh viễn, lỗi nào chỉ làm giảm khả năng phục vụ tạm thời.

**Kết luận kỹ thuật:** Redis không tự động trở thành nơi lưu bền vững chỉ vì có lệnh ghi và cơ chế persistence. Khi chọn làm nguồn dữ liệu gốc, phải chứng minh được khả năng giữ dữ liệu, xử lý đầy bộ nhớ và phục hồi từ các loại lỗi thực tế. Khi dùng làm cache, hãy luôn có con đường đọc lại từ nguồn gốc và quản lý sự nhất quán giữa hai nơi lưu trữ.
