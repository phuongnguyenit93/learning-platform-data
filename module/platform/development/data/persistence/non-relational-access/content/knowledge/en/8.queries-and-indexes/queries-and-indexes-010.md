# Giới hạn số bản ghi, kích thước trang và thời gian thực thi

Một câu truy vấn trả đúng dữ liệu khi thử với vài trăm bản ghi vẫn có thể làm API Java hết bộ nhớ, giữ connection quá lâu hoặc gây quá tải khi dữ liệu tăng lên hàng triệu bản ghi. Chẳng hạn, yêu cầu “lấy danh sách 50 đơn hàng gần nhất” có ít nhất ba giới hạn khác nhau: **tối đa 50 đơn hàng trả về**, **mỗi lần trao đổi với database lấy bao nhiêu bản ghi** và **một thao tác được phép chạy bao lâu**. Nếu chỉ cấu hình một trong ba, ứng dụng vẫn có thể xử lý lượng dữ liệu quá lớn hoặc chờ quá lâu.

Bài học thuộc chương **Truy vấn và chỉ mục** của module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**. Nội dung hướng tới ứng dụng Java làm việc với MongoDB (document), Redis (key-value), Apache Cassandra (wide-column) và Neo4j (graph), đồng thời liên hệ đến chỉ mục, phân vùng, consistency, transaction, mở rộng và lỗi.

Sau bài học, bạn có thể:

- Phân biệt **giới hạn tổng số kết quả**, **kích thước trang/batch** và **timeout/deadline**.
- Áp dụng chính xác các khái niệm này vào MongoDB Java Driver, Lettuce/Spring Data Redis, Cassandra Java Driver và Neo4j Java Driver.
- Chọn **phân trang theo khóa (keyset/cursor)** khi offset lớn gây tốn tài nguyên hoặc dữ liệu thường xuyên thay đổi.
- Đọc query plan và đo chi phí thực thi, thay vì suy từ số bản ghi trả về rằng truy vấn đã hiệu quả.
- Xây dựng giới hạn an toàn cho API, đóng tài nguyên đúng vòng đời và xử lý timeout không gây retry mù.

## 1. Ba loại giới hạn giải quyết ba vấn đề

| Giới hạn | Câu hỏi nó trả lời | Ví dụ | Điều nó **không** bảo đảm |
| --- | --- | --- | --- |
| **Result limit** | Tổng số phần tử của một kết quả/query tối đa là bao nhiêu? | Lấy 50 customer, LIMIT 50 | Database chỉ phải đọc/duyệt 50 bản ghi |
| **Page size / fetch size / batch size** | Trong một lần lấy dữ liệu hoặc một lần truyền kết quả, khoảng bao nhiêu phần tử được xử lý? | Nhận 25 bản ghi mỗi lần fetch | Tổng số bản ghi cuối cùng chỉ là 25 |
| **Timeout / deadline** | Được phép chờ hoặc thực thi tối đa trong khoảng thời gian nào? | Query timeout 2 giây, request deadline 4 giây | Server chắc chắn đã dừng mọi công việc ngay khi client timeout |

**Result limit** nói về *số phần tử có thể nhìn thấy*. **Batch/page size** nói về *cách chuyển hoặc chia tập kết quả*. **Timeout** nói về *ngân sách thời gian*. Chúng cần được thiết kế cùng nhau nhưng không thay thế nhau.

Ví dụ, một truy vấn trả tối đa **50** bản ghi với **batchSize = 10** có thể cần nhiều lần nhận dữ liệu. Một truy vấn khác không có result limit nhưng **batchSize = 10** vẫn có thể đọc tới hàng triệu bản ghi nếu code duyệt hết cursor. Và ngay cả truy vấn **LIMIT 1** vẫn có thể chậm nếu phải scan dữ liệu lớn hoặc thực hiện phép sắp xếp tốn kém.

~~~mermaid
flowchart TD
    A["API nhận filter, cursor, pageSize"] --> B["Kiểm tra quyền, đặt max page size và deadline"]
    B --> C["Tạo truy vấn với filter + thứ tự ổn định"]
    C --> D["Engine dùng index/partition/traversal"]
    D --> E["Áp result limit"]
    E --> F["Driver nhận kết quả theo batch/page"]
    F --> G["Ứng dụng đóng cursor/session và tạo nextCursor"]
    G --> H["Trả trang kết quả có giới hạn"]
    T["Timeout/deadline"] -.->|"Ràng buộc thời gian nhiều tầng"| C
    T -.->|"Ràng buộc thời gian nhiều tầng"| F
~~~

Sơ đồ có tính logic: thứ tự xử lý nội bộ của engine tùy query plan. **LIMIT không nhất thiết được thực hiện trước mọi bước lọc, sort hoặc traversal**.

## 2. Thiết kế ngân sách ở ranh giới API Java

Giả sử endpoint liệt kê đơn hàng cho người dùng với yêu cầu:

- Mặc định **50** phần tử/trang, tối đa **200**; không chấp nhận số âm hay 0.
- Mỗi trang trả dữ liệu thuộc đúng tenant và có thứ tự xác định.
- Database có ngân sách thời gian nhỏ hơn deadline của toàn HTTP request.
- Không đọc toàn bộ dữ liệu để tính tổng số trang nếu người dùng chỉ cần tiếp tục đến trang sau.
- Khi query vượt thời gian, trả trạng thái lỗi/thử lại có kiểm soát; không tự động tăng limit hay retry vô hạn.

Một hàm Java để kiểm soát kích thước trang ngay khi nhận request:

~~~java
public final class PagePolicy {
    public static final int DEFAULT_SIZE = 50;
    public static final int MAX_SIZE = 200;

    private PagePolicy() {}

    public static int size(Integer requested) {
        if (requested == null) {
            return DEFAULT_SIZE;
        }
        if (requested < 1 || requested > MAX_SIZE) {
            throw new IllegalArgumentException(
                "pageSize phải nằm trong khoảng 1..200");
        }
        return requested;
    }
}
~~~

Đặt giới hạn này tại **controller hoặc application service** và kiểm tra lại các tác vụ nội bộ nếu chúng có thể vượt qua controller. Các giá trị ví dụ không phải khuyến nghị bắt buộc cho mọi workload: bản ghi 1 KB và document 5 MB cần giới hạn khác nhau. Ngoài số lượng, nên tính **ngân sách byte kết quả**, giới hạn độ phức tạp filter và số truy vấn đồng thời.

### Lấy thêm một phần tử để xác định còn trang sau

Với API dùng result limit và thứ tự ổn định, kỹ thuật phổ biến là truy vấn **pageSize + 1** phần tử:

1. Người dùng yêu cầu 50 phần tử; server giới hạn con số đó theo chính sách.
2. Query lấy tối đa 51 phần tử.
3. Nếu nhận được 51, trả 50 phần tử đầu và tạo **nextCursor** từ phần tử cuối thực sự trả về.
4. Nếu nhận không quá 50, thường không có phần tử tiếp theo *theo tập kết quả tại thời điểm truy vấn*. Các ghi mới có thể làm kết quả thay đổi sau đó.

Không nhầm **batchSize = 51** với **limit = 51**. Batch chỉ quyết định kích thước mỗi lần lấy; để giới hạn tổng, cần điều kiện ở query/logic và một giới hạn an toàn tại API.

## 3. Phân trang phải có thứ tự ổn định

Khi phân trang, một câu lệnh chỉ có LIMIT nhưng **không có ORDER BY/sort tường minh** thường không tạo hợp đồng thứ tự ổn định. Ngay cả khi query đã được sắp theo **createdAt**, nhiều bản ghi có thể có cùng timestamp và làm trang sau thiếu hoặc trùng phần tử. Hãy thêm một khóa phụ duy nhất.

Ví dụ thứ tự tăng theo cặp **(createdAt, id)**:

~~~text
Trang 1: (10:00, A), (10:00, B), (10:01, C)
Trang 2: (10:02, D), (10:02, E), (10:05, F)
Cursor sau trang 1: (10:01, C)
Điều kiện trang sau:
  createdAt > 10:01
  OR (createdAt = 10:01 AND id > C)
~~~

Thao tác so sánh phải dùng **đúng kiểu và cùng quy tắc sắp xếp** của datastore. Nếu sắp giảm dần, đảo hướng so sánh. Nếu cột/field có thể null hoặc đổi giá trị trong lúc phân trang, phải quy định vị trí null và semantics của việc thay đổi giữa các trang.

### Offset và keyset khác nhau như thế nào?

| Cách | Ví dụ | Ưu điểm | Hạn chế |
| --- | --- | --- | --- |
| **Offset pagination** | SKIP/OFFSET 10.000, LIMIT 50 | Dễ diễn đạt “trang 201” | Có thể phải bỏ qua lượng dữ liệu lớn, trang bị trôi nếu thêm/xóa bản ghi |
| **Keyset pagination** | Sau khóa (createdAt, id), lấy 50 | Thường tận dụng index tốt hơn khi truy cập tuần tự sâu | Cần sort key ổn định, cursor và xử lý dữ liệu thay đổi |
| **Database paging state** | Cassandra trả trạng thái tiếp tục của truy vấn | Không cần tự giả lập OFFSET | Trạng thái thường opaque, phụ thuộc truy vấn/driver và không là snapshot dữ liệu |
| **Streaming/scan cursor** | Redis SCAN hoặc cursor MongoDB | Có thể duyệt tuần tự với bộ nhớ giới hạn | Không đồng nghĩa có tập kết quả cố định hoặc tổng số đã giới hạn |

**Keyset không tự tạo snapshot nhất quán.** Khi dữ liệu đổi giữa các lần gọi, có thể xuất hiện hoặc biến mất phần tử. Nếu ứng dụng cần “xuất báo cáo chính xác tại một thời điểm”, phải thiết kế snapshot, mốc thời gian hoặc transaction/consistency theo khả năng của engine; phân trang một mình không bảo đảm điều đó.

Token tiếp tục nên là một giá trị **opaque**, có hạn dùng và được bảo vệ chống sửa đổi (chẳng hạn ký HMAC). Nó cần gắn với filter, sort, tenant và phiên bản định dạng. Không nhận một cursor do người dùng sửa thành điều kiện truy vấn tùy ý, và không dùng cursor của tenant này để đọc dữ liệu tenant khác.

## 4. MongoDB: limit, batchSize và maxTime là ba thiết lập riêng

MongoDB Java Driver có các tùy chọn trên **FindIterable**: **limit()**, **batchSize()** và **maxTime()**. Ví dụ collection **orders** có **tenantId**, **createdAt** và **_id** là BSON String; ứng dụng muốn lấy 50 đơn hàng đầu tiên của tenant theo thứ tự ổn định:

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.MongoCursor;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.TimeUnit;

import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.ascending;

// orders là MongoCollection<Document> dùng chung trong adapter.
List<Document> page = new ArrayList<>();

try (MongoCursor<Document> cursor = orders
        .find(eq("tenantId", "tenant-01"))
        .sort(ascending("createdAt", "_id"))
        .limit(51)                // pageSize 50 + 1 để kiểm tra hasNext.
        .batchSize(20)            // Đề nghị driver nhận 20 document/batch.
        .maxTime(2, TimeUnit.SECONDS)
        .iterator()) {

    while (cursor.hasNext() && page.size() < 51) {
        page.add(cursor.next());
    }
}

boolean hasNext = page.size() > 50;
if (hasNext) {
    page.remove(page.size() - 1);
}
// Tạo nextCursor từ (createdAt, _id) của phần tử cuối được trả.
~~~

Ở đây **limit(51)** giới hạn số document của truy vấn, còn **batchSize(20)** chỉ là kích thước batch được đề nghị; số phần tử thực tế mỗi batch có thể thấp hơn do byte limit hoặc hành vi server. **maxTime(...)** giới hạn thời gian thực thi được gửi tới server theo cơ chế MongoDB, không đồng nhất với deadline end-to-end của request HTTP, việc chờ pool, DNS hay mọi bước xử lý tại Java.

**MongoCursor** cần được đóng khi không đọc hết, kể cả khi exception xảy ra. Client dùng chung vẫn tồn tại sau khi cursor đóng; không khởi tạo MongoClient cho từng trang.

### 4.1. Keyset query thay cho skip sâu

Giả sử trang trước kết thúc tại **lastCreatedAt** (kiểu Date BSON phù hợp với field) và **lastId** (chuỗi ID). Điều kiện để đi tiếp theo thứ tự tăng:

~~~java
import java.util.Date;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Filters.gt;
import static com.mongodb.client.model.Filters.or;

// Giá trị minh họa; ứng dụng thật lấy từ cursor đã xác minh.
Date lastCreatedAt = Date.from(
    java.time.Instant.parse("2026-11-28T10:01:00Z"));
String lastId = "order-42";

Bson after = or(
    gt("createdAt", lastCreatedAt),
    and(eq("createdAt", lastCreatedAt), gt("_id", lastId))
);

Bson filter = and(
    eq("tenantId", "tenant-01"),
    after
);

var query = orders.find(filter)
    .sort(ascending("createdAt", "_id"))
    .limit(51)
    .batchSize(20)
    .maxTime(2, TimeUnit.SECONDS);
~~~

Hai giá trị chỉ minh họa đầu vào từ cursor; trong mã chạy thực tế cần parse, kiểm tra tenant, sort/filter và cấu trúc token trước khi truy vấn. Một chỉ mục ghép thường đáng cân nhắc cho đường đọc này:

~~~javascript
db.orders.createIndex({
  tenantId: 1,
  createdAt: 1,
  _id: 1
});
~~~

Đây là chỉ mục tham khảo; hãy dùng **explain()** và số liệu tải thật để xác minh nó hỗ trợ filter + sort theo cách mong đợi. Với sort khác, collation khác hoặc truy vấn đa điều kiện, chỉ mục có thể cần thiết kế lại.

### 4.2. Những điều LIMIT không giải quyết

- **skip(100000).limit(50)** có thể phải đi qua nhiều entry trước khi lấy 50 bản ghi; với trang sâu, thử keyset nếu yêu cầu cho phép.
- **sort** không có index phù hợp có thể đòi hỏi nhiều công việc trước khi đưa ra phần tử đầu tiên.
- **Aggregation** có các stage ảnh hưởng chi phí trước khi áp limit; vị trí của **$match**, **$sort**, **$limit** và cấu trúc pipeline phải được kiểm tra bằng explain.
- **countDocuments()** là truy vấn đếm riêng, có chi phí riêng; không cần đếm toàn bộ chỉ để biết có trang kế tiếp.
- Truy vấn trả 50 document có kích thước hàng MB vẫn tốn mạng và heap. Dùng projection để chỉ lấy trường cần thiết, đồng thời giới hạn tổng số byte ở tầng ứng dụng khi cần.

Khi server báo quá thời gian hoặc driver timeout, đừng mặc định mọi node đã ngừng thực hiện công việc ngay tại thời điểm Java nhận exception. Đặt client timeout/deadline phù hợp và đo độ trễ thực tế.

## 5. Redis: giới hạn phạm vi lệnh và hiểu SCAN COUNT

Redis không có một câu SELECT tổng quát giống MongoDB/CQL. Với key biết trước, ứng dụng đọc bằng **GET/HGET**, còn các cấu trúc có thứ tự cho phép lấy một đoạn theo chỉ số hoặc score. Ví dụ **ZRANGE** dùng khoảng chỉ số với **điểm cuối bao gồm**:

~~~text
ZRANGE leaderboard:week 0 49
~~~

Lệnh trên lấy tối đa 50 phần tử đầu của sorted set tại thời điểm thực thi (nếu tồn tại đủ). Tương tự, **LRANGE listKey 0 49** lấy tối đa 50 phần tử của list. Không truyền một khoảng cực lớn hoặc đọc cả cấu trúc chỉ vì command hỗ trợ.

Ví dụ Java với Spring Data Redis:

~~~java
import java.util.Set;
import org.springframework.data.redis.core.StringRedisTemplate;

// redis là StringRedisTemplate do Spring quản lý.
Set<String> leaders =
    redis.opsForZSet().range("leaderboard:week", 0, 49);

if (leaders != null) {
    leaders.forEach(System.out::println);
}
~~~

Đoạn này trả một tập phần tử theo phạm vi sorted set, nhưng không giải quyết chuyện phân trang trên tập dữ liệu **liên tục thay đổi thứ hạng**. Nếu điểm số thay đổi giữa các lần lấy trang, offset/range theo chỉ số có thể bỏ sót hoặc lặp phần tử; cần xác định consistency và thiết kế cursor theo score/member nếu nghiệp vụ đòi hỏi.

### 5.1. SCAN COUNT là gợi ý, không phải giới hạn cứng

Để duyệt key theo pattern, Redis có **SCAN**. Ví dụ:

~~~text
SCAN 0 MATCH customer:* COUNT 100
~~~

**COUNT 100** là *work hint*, không phải “mỗi trang chắc chắn có đúng hoặc tối đa 100 key”. Một lần SCAN có thể trả **0 key** nhưng cursor chưa kết thúc, hoặc trả số lượng khác gợi ý. Redis có thể trả bản ghi trùng khi keyspace thay đổi; việc duyệt hoàn chỉnh có những bảo đảm và hạn chế riêng, không tương đương snapshot bất biến.

Ứng dụng cần lặp theo cursor trả về cho tới **cursor = 0** (sau khi đã bắt đầu), hoặc dừng vì giới hạn công việc do ứng dụng đặt. Không suy từ “batch rỗng” rằng đã duyệt xong.

Spring Data Redis có API cursor scan tương ứng. Ví dụ minh họa khi dùng **StringRedisTemplate**:

~~~java
import org.springframework.data.redis.core.Cursor;
import org.springframework.data.redis.core.ScanOptions;

ScanOptions options = ScanOptions.scanOptions()
    .match("customer:*")
    .count(100)
    .build();

int processed = 0;
try (Cursor<String> cursor = redis.scan(options)) {
    while (cursor.hasNext() && processed < 1_000) {
        String key = cursor.next();
        processKey(key);
        processed++;
    }
}
// processKey là hàm nghiệp vụ; cursor phải được đóng sau dùng.
~~~

Ví dụ chỉ giới hạn **số key được xử lý bởi code này**, không giới hạn tổng công việc Redis đã thực hiện trong mọi trường hợp. Khi dùng Redis Cluster, cần kiểm tra cách client triển khai SCAN trên các primary node; không mặc định một lệnh scan trên một node là đã duyệt toàn cluster.

**Tránh dùng KEYS pattern trên keyspace lớn trong luồng request** vì nó có thể buộc server duyệt toàn bộ không gian khóa và gây ảnh hưởng các client khác. SCAN phù hợp hơn cho công việc duyệt từng phần, nhưng nếu một API thường xuyên phải liệt kê “khách hàng theo thời gian”, có thể cần duy trì **sorted set/index ứng dụng** riêng thay vì quét tên key.

### 5.2. Timeout Redis thuộc phía client và vận hành

Một client Redis như Lettuce/Jedis có các thiết lập timeout kết nối/command, nhưng Redis không có một cơ chế chuẩn cho **mọi lệnh** tương đương MongoDB **maxTimeMS**. Timeout của Java có thể chỉ nói client không nhận được phản hồi trước hạn; server có thể vẫn đang thực hiện hoặc đã hoàn thành lệnh.

Với lệnh chậm, phải giảm kích thước dữ liệu mỗi lệnh, tránh truy vấn blocking nguy hiểm, đo server latency và xử lý số lượng client đồng thời. **Hủy future hoặc ném TimeoutException ở Java không phải bằng chứng Redis đã hoàn tác công việc**. Khi retry các lệnh như **INCR**, hãy xét idempotency.

## 6. Cassandra: CQL LIMIT khác Java Driver page size

Cassandra tổ chức dữ liệu theo **partition key** và **clustering columns**. Một câu CQL như sau giới hạn số hàng được trả theo query, trong khi **setPageSize** điều khiển lượng hàng mục tiêu được driver lấy mỗi lần:

~~~sql
SELECT occurred_at, event_id, payload
FROM activity.events_by_device
WHERE device_id = ?
LIMIT 100;
~~~

Với bảng thiết kế theo device và thời gian, để truy vấn khoảng thời gian hiệu quả phải biết partition key và thứ tự clustering tương ứng. **LIMIT 100 không sửa một truy vấn vốn cần lọc/scan rộng hoặc thiết kế partition không đúng access pattern**.

Ví dụ Apache Cassandra Java Driver 4.x:

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.SimpleStatement;
import com.datastax.oss.driver.api.core.cql.AsyncResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.UUID;

// session là CqlSession được ứng dụng khởi tạo một lần.
UUID deviceId = UUID.fromString(
    "6f9f2d4e-94d3-47bd-94a4-55853e534d35");

SimpleStatement statement = SimpleStatement.builder(
        "SELECT occurred_at, event_id, payload "
            + "FROM activity.events_by_device "
            + "WHERE device_id = ? LIMIT 100")
    .addPositionalValue(deviceId)
    .setPageSize(25)
    .build();

AsyncResultSet page =
    session.executeAsync(statement).toCompletableFuture().join();

int shown = 0;
while (true) {
    for (Row row : page.currentPage()) {
        consumeEvent(row);
        shown++;
    }
    if (!page.hasMorePages() || shown >= 100) {
        break;
    }
    page = page.fetchNextPage().toCompletableFuture().join();
}
~~~

**consumeEvent(Row)** là hàm xử lý giả định. Đoạn dùng **join()** để diễn giải rõ từng trang trong một chương trình đồng bộ; không gọi **join()** trực tiếp trên event-loop hoặc thread cần giữ bất đồng bộ. Trong production có thể nối các **CompletionStage** bất đồng bộ và dừng đúng lúc theo ngân sách request.

Điều cần phân biệt:

- **LIMIT 100** giới hạn số hàng trả về từ CQL theo semantics của truy vấn.
- **setPageSize(25)** đặt kích thước trang driver đề nghị, **không** bảo đảm mỗi trang có đúng 25 row; page có thể nhỏ hơn do byte limit hoặc điều kiện thực thi.
- **fetchNextPage()** chủ động lấy trang tiếp; không gọi nếu **hasMorePages()** là false.
- **paging state** là token opaque của driver/protocol; không sửa bằng tay, không tái sử dụng cho query/parameter/schema khác và cần ràng buộc bảo mật nếu chuyển qua client.

Với API trả một trang rồi chờ người dùng yêu cầu tiếp, không nên chạy vòng **while** lấy tất cả các trang ngay trong request. Hãy trả trang hiện tại và trạng thái tiếp tục đã được bảo vệ. Cần chọn giữa **CQL LIMIT**, page size và số trang tối đa cho mỗi HTTP request theo hợp đồng cụ thể.

### 6.1. Timeout và consistency

Driver Cassandra có **request timeout** ở phía client, thường cấu hình qua **datastax-java-driver.basic.request.timeout** theo phiên bản tương ứng. Ví dụ khái niệm:

~~~hocon
datastax-java-driver {
  basic.request.timeout = 2 seconds
}
~~~

Tham số này giới hạn thời gian chờ request theo cơ chế driver, không có nghĩa mọi replica chắc chắn đã dừng công việc khi Java hết hạn. Với paging, mỗi lần lấy trang có thể cần một request riêng; nếu ngân sách HTTP tổng chỉ 4 giây mà liên tiếp fetch nhiều trang mỗi lần 2 giây, tổng thời gian vẫn có thể vượt deadline. Cần giới hạn **số trang và tổng thời gian** ở cấp use case.

Consistency level của Cassandra quyết định điều kiện ghi/đọc được xác nhận giữa các replica; nó không thay thế page size, LIMIT hay request timeout. Một truy vấn có tính nhất quán mạnh hơn có thể có đặc tính độ trễ và availability khác, phải được đo trên cụm thực tế.

### 6.2. Tránh partition quá rộng

Một partition chứa hàng triệu sự kiện có thể gây độ trễ cao và chi phí compaction/repair, dù mỗi query lấy 50 hàng. Hãy xem cách bucket theo thời gian, clustering key và đường truy cập, nhưng nhớ rằng đổi partition key là thay mô hình dữ liệu cần migration. Đừng dùng **ALLOW FILTERING** chỉ để làm một truy vấn không phù hợp chạy được rồi hy vọng **LIMIT** sẽ bảo vệ hiệu năng.

## 7. Neo4j: Cypher LIMIT, fetch size và transaction timeout

Neo4j cần phân biệt số **row Cypher trả ra** với lượng công việc đồ thị phải thực hiện. Một query **MATCH** có thể duyệt nhiều node/relationship trước khi trả 50 row.

Ví dụ truy vấn danh sách người dùng có thứ tự ổn định:

~~~cypher
MATCH (p:Person {tenantId: $tenant})
RETURN p.id AS id
ORDER BY id
LIMIT $n;
~~~

Ứng dụng nên có index/constraint phù hợp với **tenantId** và cách tìm/sắp xếp theo **id**; dùng **PROFILE** hoặc **EXPLAIN** để kiểm tra số DB hits và kế hoạch thực tế.

Ví dụ Neo4j Java Driver 5.x, giới hạn kết quả, fetch size và transaction timeout tách biệt:

~~~java
import java.time.Duration;
import java.util.List;
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.TransactionConfig;
import org.neo4j.driver.Values;

// driver là Neo4j Driver dùng chung.
int resultLimit = 50;

SessionConfig sessionConfig =
    SessionConfig.builder().withFetchSize(20).build();

TransactionConfig txConfig = TransactionConfig.builder()
    .withTimeout(Duration.ofSeconds(2))
    .build();

List<String> ids;
try (Session session = driver.session(sessionConfig)) {
    ids = session.executeRead(
        tx -> tx.run(
            "MATCH (p:Person {tenantId: $tenant}) "
                + "RETURN p.id AS id ORDER BY id LIMIT $n",
            Values.parameters(
                "tenant", "tenant-01",
                "n", resultLimit
            )
        ).list(record -> record.get("id").asString()),
        txConfig
    );
}
~~~

Ở đây:

- **LIMIT $n** giới hạn số row Cypher trả về.
- **withFetchSize(20)** gợi ý số row được truyền theo batch qua Bolt; không có nghĩa query chỉ trả 20 row.
- **TransactionConfig.withTimeout(...)** đặt timeout transaction theo khả năng server/driver hỗ trợ, khác với timeout kết nối hoặc toàn HTTP request.
- **list(...)** vật hóa kết quả vào bộ nhớ, chỉ hợp lý khi có result limit nhỏ. Với streaming dài, cần tiêu thụ theo scope session/transaction và giới hạn tài nguyên.

Neo4j có thể dùng **SKIP** và **LIMIT** để phân trang, nhưng SKIP rất sâu có thể tốn chi phí; truy vấn keyset theo **id** hoặc **(createdAt, id)** đáng cân nhắc nếu query semantics cho phép.

### 7.1. LIMIT không khóa được độ phức tạp của traversal

Ví dụ câu truy vấn đường đi nhiều hop:

~~~cypher
MATCH p = (root:Service {id: $id})-[:DEPENDS_ON*1..5]->(target)
RETURN p
LIMIT 20;
~~~

Ngay cả với **LIMIT 20**, số đường đi ứng viên có thể tăng mạnh nếu graph có node bậc cao và nhiều nhánh. Cần giới hạn **độ sâu duyệt**, chọn node bắt đầu có index, hướng và loại relationship cụ thể, lọc phù hợp và đánh giá bằng **PROFILE**. Một giới hạn 20 kết quả không bảo đảm tối đa 20 relationship được duyệt.

Trong truy vấn ghi, transaction timeout không thay thế ranh giới transaction và chính sách retry. Driver có thể thực thi lại callback managed transaction khi lỗi transient; không đưa tác dụng phụ bên ngoài database vào callback nếu chưa có idempotency.

## 8. So sánh nhanh bốn hệ

| Hệ quản trị | Giới hạn số kết quả | Kích thước trang/batch | Thời gian | Cạm bẫy cần tránh |
| --- | --- | --- | --- | --- |
| **MongoDB** | **find().limit(n)**, **$limit** trong aggregation | **batchSize(n)** của cursor | **maxTime(...)** trên lệnh có hỗ trợ; client timeout riêng | LIMIT nhỏ vẫn có thể scan/sort lớn; cursor không đóng; skip sâu |
| **Redis** | **ZRANGE/LRANGE** theo phạm vi, lệnh chuyên biệt | **SCAN COUNT** là hint, không phải page size cứng | Timeout phía client; không có maxTimeMS chung cho mọi lệnh | SCAN rỗng chưa kết thúc; trùng key; KEYS trên tập lớn; retry lệnh không idempotent |
| **Cassandra** | **CQL LIMIT n** | **setPageSize(n)** và paging state | Request timeout của driver; deadline API tổng | Tạo query sai partition; coi page size là total limit; đọc hết trang tự động |
| **Neo4j** | **Cypher LIMIT n** | **Session fetch size** | Transaction timeout và client deadline | LIMIT không chặn traversal lớn; materialize graph path khổng lồ; SKIP sâu |

Các API có thể thay đổi theo phiên bản thư viện. Khi triển khai, cần kiểm tra phiên bản driver, server và cấu hình cluster; quan trọng hơn là đo **workload thực tế** để biết giới hạn có được áp đúng như mong đợi không.

## 9. Chỉ mục, filter và thứ tự truy vấn quan trọng hơn con số LIMIT

Hãy so sánh hai truy vấn cùng trả tối đa 20 phần tử:

- **Truy vấn A** lọc theo tenant, một khoảng thời gian hữu hạn và sort được index hỗ trợ. Engine có thể đi thẳng vào vùng dữ liệu phù hợp rồi dừng sau khi lấy đủ phần tử.
- **Truy vấn B** dùng filter không có index phù hợp, sort một trường khác và chỉ cuối cùng trả 20 kết quả. Engine có thể phải đọc hoặc sắp xếp tập dữ liệu lớn trước khi chọn 20 phần tử.

Mục tiêu tối ưu không chỉ là **returned rows = 20**, mà là chi phí đọc, CPU, bộ nhớ, network và thời gian theo percentile ở tải cao.

| Hệ | Kiểm tra thực tế |
| --- | --- |
| MongoDB | **explain()**, index được chọn, số document/key được xem xét, sort stage, thời gian và projection |
| Redis | Độ phức tạp lệnh, kích thước key/value, latency, số lượt SCAN và tải trên primary |
| Cassandra | Query đúng partition/clustering, kích thước partition, tombstone, số trang và độ trễ giữa các node |
| Neo4j | **EXPLAIN/PROFILE**, node/relationship được expand, DB hits, index seek/scan, cardinality |

Một index giúp tăng tốc đọc nhưng tốn storage và công ghi cập nhật. Chọn index dựa trên access pattern quan trọng; không tạo index cho mọi field chỉ vì có filter. Với Cassandra, tổ chức bảng theo query thường quan trọng hơn việc trông chờ secondary index cho mọi thao tác. Với Redis, nhiều cách truy cập phải được mô hình hóa thành các cấu trúc dữ liệu bổ sung.

## 10. Giới hạn thời gian ở nhiều tầng và ngân sách end-to-end

Giả sử endpoint có deadline tổng **4 giây**. Một phân bổ minh họa:

| Hoạt động | Ngân sách tối đa dự kiến |
| --- | --- |
| Xác thực/ủy quyền, parse filter và cursor | 300 ms |
| Chờ pool/kết nối và gửi lệnh | 400 ms |
| Thực thi và lấy một trang từ database | 2.500 ms |
| Chuyển đổi dữ liệu, tạo token, serialize JSON, truyền phản hồi | 500 ms |
| Phần đệm cho biến động | 300 ms |

Các con số cộng thành 4.000 ms nhưng chỉ có ý nghĩa nếu ứng dụng **thực sự theo dõi deadline còn lại**; không nên đặt riêng mỗi bước timeout 4 giây rồi cho chúng chạy tuần tự không kiểm soát. Khi một bước tiêu tốn quá nhiều thời gian, các bước tiếp theo phải dùng ngân sách còn lại hoặc dừng có kiểm soát.

Có ba nhóm thời gian cần phân biệt:

1. **Connect/pool acquisition timeout:** chờ mở kết nối, chọn server hoặc mượn connection.
2. **Query/transaction/request timeout:** giới hạn một lệnh hoặc transaction theo API và phạm vi được engine/driver hỗ trợ.
3. **Deadline nghiệp vụ:** giới hạn tổng thời gian từ khi nhận yêu cầu đến khi trả kết quả, bao gồm các trang bổ sung và service phụ thuộc.

**Timeout không chứng minh thao tác chưa xảy ra.** Với truy vấn đọc, có thể hủy/không dùng kết quả muộn. Với ghi, server có thể đã ghi và chỉ phản hồi bị mất. Mọi retry cần dựa vào loại thao tác, idempotency key và semantics engine.

### Phối hợp với retry

Một request có deadline 4 giây, nếu query đầu đã mất 3 giây rồi retry hai lần với timeout 3 giây, sẽ phá vỡ SLA. Retry nên có **giới hạn số lần, backoff, điều kiện lỗi rõ và ngân sách thời gian còn lại**. Tránh lặp retry ở cả driver, Spring và application service mà không tính tổng số attempt.

Giới hạn số truy vấn đồng thời cũng cần thiết: một query chỉ tốn 2 giây nhưng hàng nghìn query đồng thời có thể làm pool và database quá tải. Sử dụng pool, bulkhead/concurrency limit, queue có giới hạn và backpressure phù hợp với kiến trúc Java.

## 11. Streaming, phân trang và quản lý tài nguyên

Thao tác lấy dữ liệu theo cursor có thể giữ tài nguyên trên client/server. Một API trả **Stream**, **Publisher** hoặc **Flux** không có nghĩa nó được xử lý trọn vẹn khi method tạo stream kết thúc.

Quy tắc:

- **Đóng cursor/session** sau khi dùng hoặc hủy, kể cả khi không duyệt đến cuối.
- **Không trả cursor sống** ra ngoài scope mà MongoClient/Neo4j Session/CqlSession đã đóng.
- Nếu dùng API async/reactive, không chặn event-loop để chờ trang tiếp theo; gắn cancellation với resource cleanup.
- Khi xuất dữ liệu rất lớn, dùng batch có giới hạn cùng backpressure; nếu là job dài, áp deadline và checkpoint phù hợp thay vì một HTTP request không giới hạn.
- Nếu chỉ cần một trang trả cho frontend, dừng sau trang đó; không fetch tất cả rồi lấy phần đầu trong Java.

### Phân biệt tốc độ xử lý với tốc độ sinh dữ liệu

Nếu database trả 5.000 kết quả/giây nhưng consumer chỉ xử lý 200/giây, đọc hết vào **List** có thể làm heap tăng không kiểm soát. Chọn batch/prefetch và giới hạn số tác vụ in-flight phù hợp; với queue/stream, tôn trọng tín hiệu backpressure của API được dùng. Batch lớn giảm số round-trip nhưng tăng bộ nhớ và thời gian chiếm giữ tài nguyên, vì vậy cần benchmark để tìm kích thước phù hợp.

## 12. Thiết kế kết quả phân trang trả về client

Một hợp đồng API có thể dùng cấu trúc:

~~~json
{
  "items": [
    {"id": "order-041", "createdAt": "2026-11-28T10:00:00Z"},
    {"id": "order-042", "createdAt": "2026-11-28T10:01:00Z"}
  ],
  "pageSize": 2,
  "nextCursor": "opaque-signed-token"
}
~~~

**nextCursor** là minh họa, chưa phải token thật; token cần được tạo từ vị trí cuối, filter và thứ tự truy vấn, ký xác thực, gắn tenant/user context và thời hạn. Không lấy chỉ số trang từ Redis SCAN hay Cassandra paging state rồi mặc định trao thẳng cho client không kiểm tra.

Không phải API nào cũng cần **totalPages** và **totalCount**. Với dữ liệu hàng triệu bản ghi, việc đếm toàn bộ có thể chiếm phần đáng kể ngân sách truy vấn. Nếu giao diện cần tổng số, hãy cân nhắc truy vấn đếm riêng, số liệu gần đúng hoặc kết quả cache với thông tin về độ mới.

Một trang rỗng và không có nextCursor có thể là “không còn kết quả” với keyset query ổn định. Với **Redis SCAN**, một batch rỗng có thể vẫn còn cursor tiếp; hợp đồng adapter phải xử lý riêng chứ không dùng chung logic suy đoán.

## 13. Những lỗi cấu hình thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| API chỉ trả 20 bản ghi nhưng vẫn chậm | Sort/scan trước limit, thiếu index hoặc traversal rộng | Xem explain/profile/partition, giảm work phía engine |
| Đã đặt batchSize 50 nhưng heap vẫn tăng | Code tiếp tục đọc mọi batch và tích vào List | Đặt result limit, giới hạn tổng, stream/consume từng phần |
| Đã đặt timeout 2 giây nhưng HTTP mất 20 giây | Timeout chỉ áp cho từng query; nhiều trang/retry nối tiếp | Đặt deadline tổng, giới hạn số trang và retry |
| Redis SCAN trả 0 key nên dừng sớm | Nhầm batch rỗng với cursor kết thúc | Chỉ kết thúc theo trạng thái cursor, xử lý duplicate |
| Cassandra trang đầu nhỏ hơn pageSize | Paging state, byte threshold hoặc ít kết quả còn lại | Không dựa vào kích thước trang để đoán kết thúc; kiểm tra hasMorePages |
| Neo4j LIMIT 10 vẫn chiếm CPU cao | Expansion/traversal lớn trước khi có kết quả | Giới hạn độ sâu, anchor/index và kiểm tra PROFILE |
| MongoDB thiếu/trùng phần tử khi phân trang | Sort không duy nhất, skip trên dữ liệu thay đổi | Thêm tie-breaker ID, cân nhắc keyset/snapshot |
| Client báo timeout nhưng database còn tải cao | Hủy ở client chưa đồng nghĩa hủy thực thi trên server | Giảm workload, server-side guard khi hỗ trợ, giám sát và kiểm tra cancel semantics |
| Phân trang đọc được dữ liệu tenant khác | Cursor/parameters không gắn tenant hoặc thiếu auth filter | Xác thực token, cưỡng chế tenant filter trong mọi query |

## 14. Kiểm thử đúng ba giới hạn

| Kịch bản | Điều cần chứng minh |
| --- | --- |
| Yêu cầu pageSize 0, âm hoặc vượt MAX | API từ chối/điều chỉnh theo hợp đồng, không truyền limit nguy hiểm |
| 500 bản ghi với pageSize 50 | Trả không quá 50 item và có nextCursor đúng |
| 10.000 bản ghi cùng timestamp | Sort có ID phụ duy nhất, không thiếu/trùng do tie |
| Thêm/xóa bản ghi giữa hai trang | Semantics keyset và mức nhất quán được mô tả đúng |
| Cursor của tenant A dùng cho tenant B | Bị từ chối, không rò dữ liệu |
| MongoDB có chỉ mục và thiếu chỉ mục | So sánh explain, latency và lượng scan trước khi nhận 50 kết quả |
| Redis SCAN batch rỗng nhưng cursor chưa xong | Code vẫn có khả năng tiếp tục, không kết luận đã hết dữ liệu |
| Cassandra pageSize 25 và LIMIT 100 | Không hiểu 25 là tổng giới hạn; chỉ fetch số trang cần thiết |
| Neo4j graph có node bậc rất cao | LIMIT nhỏ vẫn phải được bảo vệ bằng access pattern, depth, timeout và đo DB hits |
| Truy vấn vượt thời gian | Client dừng chờ theo deadline; ứng dụng không retry vô hạn |
| Hủy streaming giữa chừng | Cursor/session được đóng, số connection không tăng |
| 100 request đồng thời | Không làm pool/heap và số task in-flight tăng không kiểm soát |

Khi benchmark, ghi lại **số phần tử trả về, số phần tử hoặc entry đã duyệt (nếu engine cung cấp), kích thước byte, thời gian p50/p95/p99, pool wait, số round-trip, CPU/bộ nhớ database và tỷ lệ timeout**. Đừng dựa vào một lần chạy trên dữ liệu nhỏ để chọn page size cho production.

## 15. Bài tập tình huống

**Tình huống 1 — MongoDB.** Truy vấn có **limit(50)** và **batchSize(10)**. Service trả 50 bản ghi sau nhiều lần fetch. Hai cấu hình này có mâu thuẫn không? Nếu query chậm vì sort không có index, tăng batchSize có giải quyết nguyên nhân không?

**Tình huống 2 — Redis.** Một lần **SCAN cursor MATCH user:* COUNT 100** trả 0 key nhưng cursor khác 0. Có nên kết thúc? COUNT 100 có bảo đảm không bao giờ trả 101 key không?

**Tình huống 3 — Cassandra.** Query **SELECT ... LIMIT 100** được thực thi với **setPageSize(25)**. Sau khi lấy trang đầu, service dùng **hasMorePages() = true**. Nếu chỉ muốn trả đúng một trang HTTP, nên làm gì?

**Tình huống 4 — Neo4j.** Một Cypher MATCH theo đường đi 1–6 hop có LIMIT 10 nhưng mất 5 giây. Vì sao kết quả ít chưa đủ để khẳng định query hiệu quả? Cần kiểm tra phần nào?

**Tình huống 5 — Phân trang.** Danh sách được sắp chỉ theo **createdAt**; nhiều item có cùng timestamp. Người dùng thấy một số item trùng khi đi trang tiếp. Nên thay sort/cursor như thế nào?

**Tình huống 6 — Timeout.** Java có request timeout 2 giây mỗi lệnh nhưng thực hiện 10 lệnh nối tiếp. Endpoint có SLO 4 giây. Giới hạn hiện tại có đủ không?

**Tình huống 7 — Index.** MongoDB trả đúng 20 document nhưng explain báo scan hàng trăm nghìn entry. Nên kiểm tra điều kiện filter, sort, projection và index như thế nào?

**Tình huống 8 — Bảo mật.** API nhận nextCursor do client gửi nhưng không xác thực cursor gắn với tenant. Điều gì có thể xảy ra?

**Tình huống 9 — Timeout ghi.** Một command Redis dùng để tăng bộ đếm bị timeout; lập trình viên retry ngay ba lần. Vì sao đây là hành vi nguy hiểm dù API đã đặt deadline?

### Gợi ý trả lời

1. Không mâu thuẫn. LIMIT giới hạn tổng, batchSize kiểm soát từng lần fetch. Nếu thiếu index gây sort/scan lớn, cần sửa query/index; tăng batchSize không xử lý gốc.
2. Chưa được kết thúc nếu cursor chưa về 0. COUNT chỉ là gợi ý khối lượng công việc, không bảo đảm số key chính xác hay trần cứng.
3. Chỉ tiêu thụ trang hiện tại và trả trạng thái tiếp tục được bảo vệ; không gọi fetchNextPage liên tục đến khi hết nếu frontend chưa yêu cầu.
4. LIMIT có thể được áp sau traversal/expand nhiều quan hệ; cần xem PROFILE, điểm bắt đầu, index, số DB hits, chiều sâu, hướng cạnh và cardinality.
5. Thêm ID duy nhất vào thứ tự, ví dụ (createdAt, id), và keyset cursor giữ cả hai giá trị với cùng comparator.
6. Không. Mười lệnh nối tiếp có thể vượt xa 4 giây; cần deadline end-to-end, số trang/lệnh tối đa và retry theo ngân sách còn lại.
7. Đánh giá đường truy cập dữ liệu trước LIMIT; cân nhắc chỉ mục ghép theo tenant/filter/sort, projection gọn và đo lại explain/latency.
8. Kẻ tấn công có thể sửa hoặc dùng lại cursor để đọc dữ liệu ngoài quyền; token phải được xác thực và ràng buộc tenant, filter, sort.
9. INCR không idempotent: server có thể đã tăng dù phản hồi bị mất, retry sẽ tăng thêm. Cần operationId/deduplication và xử lý trạng thái kết quả chưa rõ.

## Ghi nhớ

**Giới hạn số bản ghi, kích thước trang và thời gian thực thi là ba ràng buộc độc lập.** MongoDB dùng limit/batchSize/maxTime; Redis có lệnh lấy phạm vi và SCAN với COUNT chỉ là hint; Cassandra phân biệt CQL LIMIT và driver page size; Neo4j phân biệt Cypher LIMIT, fetch size và transaction timeout. Hiệu quả thực sự phụ thuộc vào index, partition, query plan và mức độ traversal trước khi có kết quả. Trong Java, cần giới hạn số phần tử và byte, đặt deadline tổng, phân trang theo thứ tự ổn định, đóng cursor/session, kiểm soát retry và đo trên workload thực tế.
