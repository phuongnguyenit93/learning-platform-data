# Đếm, tổng hợp và phân biệt kết quả chính xác với kết quả xấp xỉ

Trong ứng dụng Java sử dụng NoSQL, câu hỏi “Có bao nhiêu đơn hàng hôm nay?” có thể được trả lời bằng cách quét dữ liệu nguồn, đọc bộ đếm đã duy trì sẵn, lấy thống kê của database hoặc ước lượng bằng một cấu trúc xác suất. Các cách này có thể cho **các con số khác nhau mà không nhất thiết có lỗi lập trình**: chúng khác về tập dữ liệu tính toán, thời điểm quan sát, độ chính xác, chi phí và khả năng chống ghi lặp.

Bài học thuộc chương **Truy vấn và chỉ mục** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`, trong đó ứng dụng Java truy cập mô hình document, key–value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j. Người học cần biết khi nào dùng truy vấn đếm/tổng hợp chính xác, khi nào chấp nhận ước lượng, và cách thể hiện sự khác biệt đó qua API, cấu hình nhất quán, chỉ mục và chiến lược xử lý lỗi.

Sau bài học, người học có thể:

- Xác định rõ **đếm cái gì, trong phạm vi nào, tại thời điểm nào**, bao gồm cách xử lý bản ghi trùng, xóa mềm, TTL và sự kiện đến trễ.
- Phân biệt `COUNT`, `COUNT DISTINCT`, `SUM`, `AVG`, `GROUP BY`, bộ đếm được duy trì sẵn và ước lượng cardinality.
- Viết truy vấn/đoạn mã Java minh họa cho MongoDB, Redis, Cassandra và Neo4j.
- Giải thích vì sao con số đếm chính xác ở mức lệnh vẫn có thể chưa chính xác ở mức nghiệp vụ hoặc chưa cập nhật kịp thời.
- Chọn chỉ mục, partition, mô hình tổng hợp và phương pháp đo sai số phù hợp với mục tiêu tải và độ trễ.

## 1. “Chính xác” phải có nghĩa rõ ràng

Trước khi chọn hàm hay thư viện, cần xác định **định nghĩa phép đo**. Với yêu cầu “đếm đơn hàng đã thanh toán ngày 20/11”, ít nhất phải nêu:

1. Đếm **đơn hàng duy nhất** theo `orderId` hay đếm mọi sự kiện `PaymentSucceeded`?
2. Chỉ tính tenant nào; có loại trừ đơn bị xóa mềm hoặc hoàn tiền không?
3. “Ngày 20/11” theo múi giờ nào; lọc bằng thời điểm tạo đơn, thanh toán hay nhận sự kiện?
4. Có thể quan sát dữ liệu đến **thời điểm hiện tại**, hay chỉ dữ liệu đã được xử lý đến một mốc (`watermark`)?
5. Con số phải **đúng theo dữ liệu nguồn tại một thời điểm nhất quán**, hay có thể trễ vài giây và sai số một tỉ lệ xác định?

Ví dụ một đơn có ba lần gửi lại sự kiện thanh toán do retry. `COUNT(event)` có thể ra 3, còn `COUNT(DISTINCT orderId)` ra 1. Cả hai đều chính xác theo **hai định nghĩa khác nhau**. Không thể khắc phục sự thiếu rõ ràng này chỉ bằng một index.

| Loại kết quả | Ý nghĩa | Nguồn điển hình | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Exact query count** | Đếm đúng các bản ghi phù hợp **tại phạm vi quan sát của truy vấn** | MongoDB `countDocuments(filter)`, Cypher `count(*)`, quét partition trong Cassandra | Concurrent writes, read concern, replica lag hoặc snapshot có thể ảnh hưởng thời điểm quan sát |
| **Exact maintained counter** | Giá trị counter đúng nếu **mọi thay đổi đã được áp dụng đúng một lần** và chưa có drift | Redis `INCR`, bộ đếm nghiệp vụ trong document | Dễ sai vì retry, ghi thiếu, mất sự kiện, xóa nhưng quên giảm hoặc rebuild chưa xong |
| **Eventually consistent aggregate** | Tổng hợp từ bản chiếu đến một mốc xử lý đã xác định | Bảng tổng hợp theo giờ/ngày, materialized read model | Có thể trễ; chính xác cho phạm vi đã xử lý nhưng chưa phản ánh tất cả sự kiện mới |
| **Approximate count** | Ước lượng kèm đặc tính sai số thống kê hoặc từ metadata | Redis HyperLogLog, sampling, thống kê kích thước collection | Không bảo đảm bằng số thực; cần diễn giải sai số và phạm vi |
| **Planner estimate** | Dự báo số dòng để chọn kế hoạch truy vấn | `EXPLAIN`, statistics/cost planner | **Không phải số đếm nghiệp vụ** để hiển thị thành kết quả |

### Chính xác ≠ tức thời ≠ nhất quán toàn hệ

Một phép `COUNT` đúng theo dữ liệu một replica vẫn có thể thiếu dữ liệu vừa ghi ở replica khác. Một báo cáo tổng hợp có thể chính xác tới 10:00 nhưng chưa xử lý event lúc 10:01. Một Redis counter tăng nguyên tử mỗi lần gọi `INCR` vẫn sai số đơn hàng thực nếu client retry lệnh tăng sau timeout.

Khi công bố một chỉ số, ngoài `value` có thể cần `asOf`, `watermark`, `exactness`, `window` và `source`. Những metadata này giúp người đọc hiểu họ đang xem “giá trị hiện tại”, “số liệu đã chốt” hay “ước tính gần đúng”.

## 2. Đếm, tổng hợp và distinct khác nhau về chi phí

Các phép thường gặp:

| Phép toán | Câu hỏi | Ví dụ |
| --- | --- | --- |
| `COUNT(*)` | Có bao nhiêu dòng/bản ghi phù hợp? | Số sự kiện trong một ngày |
| `COUNT(field)` | Có bao nhiêu giá trị field khác `null` theo ngữ nghĩa của engine? | Số bản ghi có giá trị email |
| `COUNT(DISTINCT key)` | Có bao nhiêu giá trị khóa **khác nhau**? | Số khách hàng duy nhất |
| `SUM(amount)` | Tổng đại lượng cộng được | Doanh thu bằng đơn vị tiền nhỏ nhất |
| `AVG(value)` | Trung bình các quan sát trong phạm vi lọc | Thời gian xử lý đơn |
| `GROUP BY dimension` | Kết quả theo từng nhóm | Đơn đã thanh toán theo ngày và tenant |
| Tổng hợp theo cửa sổ | Kết quả theo khoảng thời gian trượt hoặc tumbling | Số event mỗi 5 phút |

Ví dụ bộ dữ liệu:

| eventId | orderId | status | amountMinor |
| --- | --- | --- | ---: |
| E1 | O1 | PAID | 150000 |
| E2 | O1 | PAID | 150000 |
| E3 | O2 | PAID | 220000 |
| E4 | O3 | FAILED | 100000 |

Nếu dữ liệu là **sự kiện gửi từ payment provider**, `COUNT(*) WHERE status=PAID` là 3; `COUNT(DISTINCT orderId)` với cùng filter là 2. `SUM(amountMinor)` theo ba sự kiện là 520000, còn tổng theo **đơn đã thanh toán duy nhất** là 370000. Muốn tính doanh thu phải quyết định bản ghi nào là nguồn trạng thái đã xác nhận và cách loại sự kiện trùng, hoàn tiền, điều chỉnh. Không nên “sửa” kết quả bằng `DISTINCT` trên mọi trường vì hai sự kiện trùng về nội dung vẫn có thể khác `eventId`.

### Truy vấn có index không luôn là O(1)

Một index giúp định vị phạm vi cần quét, nhưng yêu cầu đếm vẫn có thể phải đi qua nhiều mục chỉ mục hoặc dữ liệu. Index bao phủ truy vấn có thể giảm IO so với đọc toàn document, song một lệnh đếm 100 triệu mục vẫn khác xa thao tác lấy một key có giá trị counter sẵn.

Ngược lại, duy trì trước counter giúp đọc nhanh nhưng phát sinh chi phí **ghi, đồng bộ, sửa sai và khôi phục**. Cần đánh giá cả vòng đời dữ liệu, không chỉ độ trễ của API `GET /metrics`.

### Tính tổng tiền cần kiểu số đúng

Không dùng `double`/floating point cho tiền nghiệp vụ khi có thể dùng đơn vị nhỏ nhất và số nguyên có kiểm tra tràn, hoặc kiểu decimal chính xác theo chính sách tiền tệ. Khi `SUM` nhóm hàng triệu giao dịch, phải tính giới hạn kiểu số trung gian và cách xử lý hoàn tiền, chuyển đổi tiền tệ; không cộng các đồng tiền khác nhau rồi đặt nhãn “doanh thu”.

## 3. MongoDB: countDocuments, estimatedDocumentCount và aggregation

MongoDB có những API dễ bị nhầm:

| API/truy vấn | Tính chất | Tình huống phù hợp |
| --- | --- | --- |
| `collection.countDocuments(filter)` | Đếm các document thỏa filter bằng truy vấn; không chỉ lấy một con số metadata | Cần đếm đơn của một tenant, trạng thái, khoảng ngày |
| `collection.estimatedDocumentCount()` | Ước lượng **toàn bộ collection** dựa trên metadata; không nhận filter nghiệp vụ | Hiển thị quy mô tổng quan, theo dõi sơ bộ |
| Aggregation `$match → $group/$count` | Lọc, nhóm, tính tổng và biến đổi có điều kiện | Đơn theo trạng thái, doanh thu theo ngày |
| `distinct` hoặc nhóm theo khóa | Lấy/đếm giá trị khác nhau | Số khách hàng duy nhất, nhưng có chi phí tập distinct |

**Không dùng `estimatedDocumentCount()` để trả lời “đơn thanh toán của tenant A”**: nó không thực hiện bộ lọc đó. “Estimated” cũng không có nghĩa mọi lần gọi đều có phần trăm sai số cố định; chất lượng con số phụ thuộc metadata, topology và trạng thái lưu trữ. Phải đánh dấu là ước lượng.

Giả sử collection `orders` có schema:

```json
{
  "_id": "O-101",
  "tenantId": "T-1",
  "customerId": "C-10",
  "status": "PAID",
  "amountMinor": 250000,
  "currency": "VND",
  "paidAt": { "$date": "2026-11-20T02:30:00Z" },
  "deletedAt": null
}
```

Đếm chính xác theo điều kiện trong MongoDB Java Driver:

```java
import com.mongodb.client.MongoCollection;
import org.bson.Document;

import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;

public final class MongoCountQueries {
    private final MongoCollection<Document> orders;

    public MongoCountQueries(MongoCollection<Document> orders) {
        this.orders = orders;
    }

    public long countPaidActiveOrders(String tenantId) {
        return orders.countDocuments(and(
            eq("tenantId", tenantId),
            eq("status", "PAID"),
            eq("deletedAt", null)
        ));
    }

    public long estimateWholeCollection() {
        return orders.estimatedDocumentCount();
    }
}
```

`eq("deletedAt", null)` của MongoDB khớp cả document có field bằng `null` và document không có field. Nếu chỉ một trong hai trạng thái được coi là chưa xóa, cần sửa filter bằng quy tắc tồn tại field. Nếu ứng dụng đa tenant, tenant ID cần đến từ ngữ cảnh ủy quyền đáng tin cậy.

### Tổng hợp theo trạng thái và currency

MongoDB aggregation pipeline mẫu:

```javascript
db.orders.aggregate([
  { $match: {
      tenantId: "T-1",
      deletedAt: null,
      currency: "VND"
  }},
  { $group: {
      _id: "$status",
      orders: { $sum: 1 },
      totalMinor: { $sum: "$amountMinor" }
  }},
  { $sort: { _id: 1 } }
]);
```

Kết quả của nhóm `PAID` cho biết số đơn và tổng số tiền của các **document đơn** nằm trong tập đã lọc. Nếu yêu cầu doanh thu chỉ tính khoản đã thu thật, không được mặc định cộng trạng thái `CREATED`, `CANCELLED`, khoản hoàn hay những document biểu thị phiên bản thanh toán khác nhau. Có thể cần thay đổi nguồn/tập lọc.

Một pipeline tương tự trong Java (phần khai báo `orders` là collection nói trên):

```java
import java.util.ArrayList;
import java.util.List;

import org.bson.Document;
import org.bson.conversions.Bson;

import static com.mongodb.client.model.Aggregates.group;
import static com.mongodb.client.model.Aggregates.match;
import static com.mongodb.client.model.Aggregates.sort;
import static com.mongodb.client.model.Accumulators.sum;
import static com.mongodb.client.model.Filters.and;
import static com.mongodb.client.model.Filters.eq;
import static com.mongodb.client.model.Sorts.ascending;

public List<Document> summarizeByStatus(String tenantId) {
    List<Bson> pipeline = List.of(
        match(and(eq("tenantId", tenantId),
                  eq("currency", "VND"),
                  eq("deletedAt", null))),
        group("$status", sum("orders", 1), sum("totalMinor", "$amountMinor")),
        sort(ascending("_id"))
    );
    return orders.aggregate(pipeline).into(new ArrayList<>());
}
```

Đoạn method là ví dụ đặt trong class có field `orders` kiểu `MongoCollection<Document>`. Khi ánh xạ kết quả sang DTO, phải kiểm tra kiểu số trả về (int64, Decimal128, v.v.) và quy tắc overflow. Ở khối dữ liệu rất lớn, cần xem kế hoạch thực thi và liệu tổng hợp nên chạy trên đường giao dịch trực tuyến hay qua batch/read model riêng.

### Chỉ mục, nhất quán và query plan

Với truy vấn thường lọc theo `tenantId`, `status` và `paidAt`, có thể thử index:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  paidAt: 1
});
```

Index cần được chọn theo **filter thực tế**, thứ tự equality/range, sort và tần suất ghi; ví dụ aggregation ở trên không lọc `paidAt` nên index đó chưa chắc là lựa chọn tối ưu. Kiểm tra `explain("executionStats")` để quan sát số index key/document được xem và thời gian thực thi. Một truy vấn tìm số lượng có thể dùng index nhưng vẫn quét rất nhiều mục.

Nếu có concurrent writes hoặc đọc từ secondary, “chính xác” phải gắn với read concern/read preference và thời điểm quan sát. Một lời gọi `countDocuments` không tự đồng nghĩa snapshot toàn hệ trong khi các ghi khác vẫn đang diễn ra. Khi cần báo cáo nhiều phép đo tương ứng cùng một thời điểm, phải xem xét snapshot/transaction hoặc chốt dữ liệu theo watermark theo khả năng engine và yêu cầu hệ thống.

## 4. Redis: exact structure cardinality, counter và HyperLogLog

Redis cung cấp các kiểu cấu trúc dữ liệu cho phép **đọc nhanh số phần tử hiện có**:

| Lệnh | Đếm gì? | Ghi chú |
| --- | --- | --- |
| `SCARD setKey` | Số member trong một Set | Member trùng không làm tăng số phần tử |
| `ZCARD sortedSetKey` | Số member trong Sorted Set | Hữu ích cho tập có điểm số/thời gian |
| `ZCOUNT key min max` | Số member có score nằm trong khoảng | Đếm trong tập đã được tổ chức theo score |
| `HLEN hashKey` | Số field trong Hash | Field tương ứng đối tượng theo quy ước |
| `LLEN listKey` | Số phần tử trong List | Phần tử lặp vẫn được tính |
| `INCR key` | Tăng một giá trị counter nguyên tử | Kết quả lệnh chính xác, nhưng retry có thể tăng thêm lần |
| `PFADD/PFCOUNT` | Ước lượng **số phần tử duy nhất** qua HyperLogLog | Sai số thống kê; không dùng để kiểm tra sự tồn tại của từng member |

Ví dụ có 100.000 user ID truy cập trong một ngày. Nếu lưu thành Redis Set `visitors:2026-11-20`, `SCARD` trả cardinality chính xác của set **đang tồn tại** và cho phép kiểm tra member hoặc `SREM` khi cần. Nhưng Set phải giữ từng member, vì vậy chi phí bộ nhớ tăng theo số ID.

Nếu chỉ cần “ước tính số người dùng duy nhất hôm nay” cho dashboard, dùng HyperLogLog:

```text
PFADD unique-visitors:2026-11-20 user-a
PFADD unique-visitors:2026-11-20 user-b
PFADD unique-visitors:2026-11-20 user-a

PFCOUNT unique-visitors:2026-11-20
```

`PFADD` thêm cùng ID lần nữa không tạo một mục thành viên có thể truy vấn; cấu trúc HyperLogLog lưu thông tin thống kê phục vụ ước lượng. `PFCOUNT` trả số nguyên **ước lượng**. Redis HyperLogLog có sai số chuẩn tương đối thường được tài liệu Redis mô tả khoảng **0,81%**, không phải bảo đảm chênh lệch tối đa 0,81% cho mọi tập. Không diễn giải 100.000 thành chắc chắn nằm trong [99.190, 100.810].

### Ví dụ Lettuce: so sánh Set với HyperLogLog

```java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;

public final class RedisCardinalityExample {
    public static void sample(RedisClient client) {
        try (StatefulRedisConnection<String, String> connection = client.connect()) {
            var redis = connection.sync();
            String exactKey = "visitors:set:2026-11-20";
            String approxKey = "visitors:hll:2026-11-20";

            redis.sadd(exactKey, "user-a", "user-b", "user-a");
            redis.pfadd(approxKey, "user-a", "user-b", "user-a");

            long exact = redis.scard(exactKey);
            long estimate = redis.pfcount(approxKey);
            System.out.printf("exact=%d, estimate=%d%n", exact, estimate);
        }
    }
}
```

Mã dùng kết nối Lettuce kiểu string và giả định instance Redis phù hợp. Khi chạy lặp, các key có thể đã chứa dữ liệu trước đó; để test xác định, dùng namespace riêng cho mỗi test và dọn đúng namespace. Trong hệ thống thật, cấu hình TTL hoặc chu trình dọn dữ liệu theo retention. Với Redis Cluster, một lệnh `DBSIZE` chỉ phản ánh phạm vi của node tương ứng; không dùng nó làm con số toàn cluster/tenant một cách ngầm định.

### Khi nào INCR là counter “chính xác”?

Nếu xử lý một event mới và gọi `INCR paid-orders` một lần, lệnh tăng là nguyên tử tại Redis. Tuy nhiên:

1. Client gửi `INCR`, Redis áp dụng thành công.
2. Kết nối mất trước khi client nhận phản hồi.
3. Client retry `INCR`.
4. Counter tăng hai lần cho một event.

Do đó, **atomic increment không bảo đảm exactly-once ở cấp nghiệp vụ**. Nếu số lượng phải đúng tuyệt đối, cần nhận diện từng operation ID và cơ chế áp dụng một lần, hoặc chốt lại từ dữ liệu nguồn đã chống trùng. Lua script có thể kiểm tra ID và tăng atomically **trên các key nằm trong phạm vi được phép của một Redis node/hash slot**, nhưng còn cần retention cho tập ID và chính sách khi mất dữ liệu/replay. Với cache hoặc metric vận hành, counter có thể chấp nhận sửa sai định kỳ.

**HyperLogLog phù hợp số unique lớn khi chấp nhận sai số và không cần xóa từng phần tử.** Không dùng nó cho số tiền, inventory, thanh toán, hạn mức hay điều kiện cho phép/ngăn hành động nghiệp vụ.

## 5. Cassandra: COUNT có thể quét partition; tổng hợp thường được dựng theo truy vấn

Cassandra là wide-column store tối ưu cho truy vấn có **partition key rõ ràng** và lưu lượng ghi cao. Một câu `SELECT COUNT(*)` không tạo ra phép đếm miễn phí cho mọi dữ liệu; tùy truy vấn, nó có thể phải đọc nhiều hàng trong một partition hoặc vượt quá giới hạn latency. Đặc biệt, không nên coi Cassandra là một engine phân tích có thể `GROUP BY` tùy ý trên các cột không nằm trong primary key.

Giả sử lưu sự kiện thiết bị:

```sql
CREATE TABLE events_by_device_day (
    tenant_id text,
    device_id text,
    day_bucket date,
    event_time timestamp,
    event_id uuid,
    event_type text,
    PRIMARY KEY ((tenant_id, device_id, day_bucket), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

Đếm một partition đã xác định:

```sql
SELECT COUNT(*)
FROM events_by_device_day
WHERE tenant_id = ?
  AND device_id = ?
  AND day_bucket = ?;
```

Đây là truy vấn theo khóa partition nên phạm vi được giới hạn rõ. Nhưng nếu một thiết bị có hàng triệu event trong một ngày, công việc đếm vẫn có thể lớn. Query đếm **tất cả event của tenant qua 180 ngày** không thể được tối ưu chỉ bằng cách thêm một điều kiện tenant nếu partition được định nghĩa theo cả device và day. Cần đọc nhiều partition hoặc thiết kế read model/tổng hợp theo tenant và thời gian.

Ví dụ Java Driver lấy kết quả:

```java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.LocalDate;

public final class CassandraDailyEventCounter {
    private final CqlSession session;
    private final PreparedStatement countByDay;

    public CassandraDailyEventCounter(CqlSession session) {
        this.session = session;
        this.countByDay = session.prepare(
            "SELECT COUNT(*) FROM events_by_device_day " +
            "WHERE tenant_id=? AND device_id=? AND day_bucket=?"
        );
    }

    public long count(String tenantId, String deviceId, LocalDate day) {
        Row row = session.execute(
            countByDay.bind(tenantId, deviceId, day)
        ).one();
        if (row == null) throw new IllegalStateException("No count row");
        return row.getLong(0);
    }
}
```

Ví dụ này minh họa một partition; cần cấu hình keyspace, consistency level, timeout và test hiệu năng theo quy mô partition thật. Không mở rộng method này thành vòng lặp đọc mọi partition của tenant trong HTTP request mà thiếu giới hạn.

### Counter column của Cassandra

Cassandra hỗ trợ kiểu `counter` với cú pháp:

```sql
CREATE TABLE event_counts_by_tenant_day (
    tenant_id text,
    day_bucket date,
    event_count counter,
    PRIMARY KEY ((tenant_id), day_bucket)
);

UPDATE event_counts_by_tenant_day
SET event_count = event_count + 1
WHERE tenant_id = 'T-1' AND day_bucket = '2026-11-20';
```

Cú pháp ngày ở đây minh họa giá trị ngày; ứng dụng thực nên dùng prepared statements/bound values phù hợp CQL type. Counter table có giới hạn schema và thao tác khác với bảng thông thường. **Lệnh tăng counter không idempotent**: retry sau timeout hoặc consumer xử lý lại event có thể tăng nhiều lần. Nó phù hợp counter thống kê khi đã đánh giá chi phí sai lệch/sửa sai; không tự làm bộ đếm đơn hàng chính xác tuyệt đối khi ghi qua hệ phân tán với khả năng retry.

### Tổng hợp định kỳ hoặc theo sự kiện

Nếu dashboard cần tổng số event theo tenant mỗi phút/giờ, thường thiết kế dữ liệu:

```text
Source:
  events_by_device_day((tenant, device, day), time, event_id, type)

Derived aggregate:
  event_summary_by_tenant_hour((tenant), hour, event_type, event_count)

Write path:
  Ingest event -> lưu id/event tại nguồn -> phát sự kiện bền
  -> consumer khử trùng lặp -> cập nhật/báo cáo theo bucket
```

Bảng tổng hợp có thể được tính lại từ nguồn theo lô hoặc duy trì theo event. Nếu chọn counter Cassandra để cập nhật thời gian thực, phải chấp nhận và đối soát khả năng drift. Nếu bắt buộc chính xác cho mỗi bucket, hướng an toàn hơn là lưu dữ liệu sự kiện đã deduplicate và tính/chốt aggregate từ tập nguồn xác định, rồi ghi kết quả bằng **upsert idempotent** theo phiên bản/watermark, thay vì tăng counter không điều kiện cho mỗi lần xử lý lại.

Cassandra hỗ trợ các hàm aggregate ở phạm vi nhất định, nhưng không thay thế warehouse/stream processor cho phân tích đa chiều tùy ý. Cần xác định rõ workload và đọc hạn chế trong thiết kế bảng.

## 6. Neo4j: COUNT kết quả pattern và chi phí duyệt quan hệ

Neo4j lưu graph, vì vậy kết quả đếm phụ thuộc **mẫu quan hệ được MATCH**. Đếm node, relationship, số đường đi và số node duy nhất không giống nhau.

```cypher
// Số node Order có trạng thái PAID trong tenant
MATCH (o:Order {tenantId: $tenantId, status: 'PAID'})
RETURN count(o) AS paidOrders;

// Số quan hệ PURCHASED trong tenant (nếu cả user/order đều scoped)
MATCH (u:User {tenantId: $tenantId})-[r:PURCHASED]->(p:Product)
RETURN count(r) AS purchaseRelations;

// Số user duy nhất có quan hệ PURCHASED
MATCH (u:User {tenantId: $tenantId})-[:PURCHASED]->(p:Product)
RETURN count(DISTINCT u) AS uniqueBuyers;
```

Một user có thể tạo nhiều cạnh `PURCHASED`, vì vậy `count(*)` trên các đường pattern có thể lớn hơn `count(DISTINCT u)`. Nếu `Product` có thể được tái sử dụng xuyên tenant, cần thiết kế tenant scope trên dữ liệu và quan hệ phù hợp; ví dụ chỉ có tenant ID ở user chưa đủ diễn đạt mọi policy phân quyền.

Một phân biệt khác:

- `count(*)` đếm **số hàng kết quả** sau `MATCH/WHERE`.
- `count(n)` đếm những hàng mà biểu thức `n` khác `null`.
- `count(DISTINCT n)` đếm node/giá trị phân biệt theo biểu thức.
- `OPTIONAL MATCH` tạo các hàng có biến nullable; `count(*)` và `count(r)` có thể khác nhau trong kết quả nhóm.

### Mã Java Driver trả count

```java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import static org.neo4j.driver.Values.parameters;

public final class Neo4jPurchaseQueries {
    private final Driver driver;
    private final String database;

    public Neo4jPurchaseQueries(Driver driver, String database) {
        this.driver = driver;
        this.database = database;
    }

    public long paidOrders(String tenantId) {
        try (Session session = driver.session(
                SessionConfig.forDatabase(database))) {
            return session.executeRead(tx -> tx.run(
                "MATCH (o:Order {tenantId:$tenantId, status:'PAID'}) " +
                "RETURN count(o) AS total",
                parameters("tenantId", tenantId)
            ).single().get("total").asLong());
        }
    }
}
```

Cần tạo index/constraint phù hợp việc định vị `Order` theo tenant và status, xác thực quyền tenant ở tầng ứng dụng và chạy `PROFILE`/`EXPLAIN` để đo chi phí. Với các mẫu đơn giản, Neo4j có thể có tối ưu dùng count store; **không suy ra** mọi pattern, filter hay traversals đều được tính O(1). Đếm nhiều bước qua các node bậc rất cao vẫn có thể mở rộng mạnh.

`EXPLAIN` có thể báo **estimated rows** để optimizer chọn plan; đó là thông tin dự báo của planner. Kết quả `RETURN count(...)` là giá trị truy vấn thực, theo semantics và thời điểm quan sát của database. Không hiển thị estimated rows như số đơn hàng thật của người dùng.

## 7. Thiết kế tổng hợp theo thời gian: nguồn chuẩn, bucket và watermark

Giả sử Java ingest 5 triệu event/ngày và dashboard cần:

- Số event mỗi phút: cập nhật trong vòng 10 giây, có thể tạm sai lệch nhẹ.
- Số thiết bị duy nhất mỗi ngày: phục vụ phân tích, chấp nhận sai số khoảng 1%.
- Số giao dịch thanh toán đã xác nhận: phải đúng theo sổ nguồn khi chốt báo cáo.

Cả ba là “đếm”, nhưng nên có **hợp đồng khác nhau**:

| Chỉ số | Phương pháp có thể chọn | Exactness | Điều kiện cần |
| --- | --- | --- | --- |
| Số event/phút để vẽ biểu đồ | Tổng hợp theo bucket từ stream và theo dõi watermark | Chính xác đến watermark nếu đã khử trùng lặp; giá trị real-time có thể trễ | Event ID, xử lý đến trễ, replay |
| Thiết bị duy nhất/ngày | HyperLogLog theo ngày hoặc theo tenant/ngày | Xấp xỉ | Xác định sai số chấp nhận, TTL và phạm vi |
| Thanh toán để chốt tài chính | Đếm/tổng hợp từ giao dịch nguồn đã kiểm soát trạng thái | Chính xác theo kỳ đã chốt | Dedup, reconciliation, snapshot/cutoff rõ, decimal chính xác |

### Dữ liệu đến trễ và chia bucket

Nếu sự kiện xảy ra lúc 23:59 ngày 20/11 nhưng đến server lúc 00:05 ngày 21/11, việc bucket theo **ingest time** sẽ khác bucket theo **event time**. Phải xác định ngày đo là thời gian nghiệp vụ nào, xử lý timezone và sự kiện đến trễ sau khi dashboard đã hiển thị.

Có thể có hai trạng thái:

```text
11:00 — realtime bucket: estimate/current, có thể cập nhật thêm
11:15 — watermark đã vượt 11:00: bucket được coi là đã đủ dữ liệu theo policy
Ngày kế tiếp — reconciliation: đối soát và điều chỉnh dữ liệu tới muộn ngoài ngưỡng
```

Watermark là thông tin về tiến độ xử lý được thiết kế theo pipeline; **không bảo đảm tự động** tất cả nguồn đã gửi mọi sự kiện. Một báo cáo đã chốt có thể cần policy điều chỉnh sau chốt khi xuất hiện giao dịch đến muộn hoặc sửa lịch sử.

### Đếm chính xác thường cần định danh

Để tránh tính lặp, lưu/khẳng định tính duy nhất của `eventId` hoặc business key ở nguồn. Consumer tổng hợp chỉ áp dụng event khi event ID chưa xử lý, hoặc tính lại trên tập nguồn đã deduplicate. Nếu nguồn lưu bằng upsert cùng khóa, đường đếm vẫn cần biết sự kiện là **mới thật sự** hay là bản ghi cập nhật; nếu không, thao tác tăng counter vẫn có thể sai.

Cân nhắc các trường hợp xóa, rollback, hoàn tiền hoặc điều chỉnh. Với event sourcing, thường ghi một sự kiện điều chỉnh có định danh và lý do; không đơn giản xóa một sự kiện đã ảnh hưởng sổ kế toán rồi để counter nguyên trạng.

## 8. Xấp xỉ: biết thuật toán đang ước lượng gì

**HyperLogLog** dùng một biểu diễn thống kê có kích thước cố định để ước lượng cardinality của **tập phần tử duy nhất**. Nó phù hợp đo người dùng/thiết bị duy nhất trên dữ liệu lớn mà không phải lưu tất cả ID. Phải đưa các giá trị vào cấu trúc theo quy ước mã hóa nhất quán; `user-01` và `USER-01` khác nhau nếu hệ không chuẩn hóa, dù nghiệp vụ coi là cùng một người.

**Sampling** lấy một phần dữ liệu rồi ngoại suy. Kết quả phụ thuộc cách lấy mẫu, phân tầng, trọng số và độ lệch phân phối. Mẫu 1% chỉ đúng khi phương pháp lấy mẫu đại diện và cách ước tính có cơ sở; lấy 1% bản ghi đầu tiên theo thời gian dễ lệch nếu lưu lượng thay đổi trong ngày.

**Metadata/database statistics** trả ước lượng quy mô tập lưu trữ, không tự động áp dụng đúng filter nghiệp vụ hoặc xử lý duplicate. Chẳng hạn, `estimatedDocumentCount` chỉ dành cho toàn bộ collection, không phải ước lượng distinct users trong 30 ngày.

### Định lượng sai số

Với tập thử có giá trị thực `N` và ước lượng `N_hat`:

```text
absolute_error = |N_hat - N|
relative_error = |N_hat - N| / N   (khi N > 0)
```

Ví dụ thực tế có 100.000 người dùng duy nhất và công cụ ước lượng 100.700, sai số tương đối là `700 / 100000 = 0,7%`. **Đây chỉ là sai số quan sát được trên một bộ dữ liệu**, không chứng minh mọi lần chạy đều có sai số ≤ 0,7%. Với thuật toán xác suất, cần phân biệt sai số chuẩn, khoảng tin cậy và biên sai số được thiết kế; không dùng một giá trị sai số chuẩn làm ngưỡng tối đa chắc chắn.

Đối với chỉ số có mẫu thật không đếm nổi ở quy mô production, có thể xây tập đối chiếu nhỏ hơn nhưng đại diện, hoặc chốt batch exact định kỳ. Đo sai số riêng theo tenant nhỏ/lớn, nhóm thời gian, tỉ lệ ID lặp và phân bố không đều.

### Không dùng xấp xỉ để ra quyết định nhạy cảm

Những tình huống như “đã vượt 10.000 sản phẩm tồn kho chưa?”, “có đủ tiền để thanh toán?”, “đã phát tối đa 100 coupon chưa?”, “số giao dịch để hạch toán” yêu cầu phương pháp nhất quán và chính xác theo hợp đồng nghiệp vụ. Khi dùng HLL để kiểm soát hạn mức, lỗi ước lượng có thể dẫn đến chặn người đủ điều kiện hoặc cho phép vượt giới hạn. Nếu muốn dùng estimate để **dự báo** trước khi thực hiện phép đếm exact, cần bước xác minh cuối cùng từ dữ liệu có thẩm quyền.

## 9. Java API nên bộc lộ độ tin cậy của chỉ số

Không nên đặt cùng tên `countUsers()` cho cả truy vấn exact và HLL estimate rồi trả một `long` trần khiến client tưởng chúng tương đương. Có thể định nghĩa một kết quả:

```java
import java.time.Instant;

public enum CountAccuracy {
    EXACT_AT_SOURCE_READ,
    EXACT_THROUGH_WATERMARK,
    APPROXIMATE
}

public record CountMetric(
    long value,
    CountAccuracy accuracy,
    Instant observedAt,
    Instant watermark,
    String unit
) {
    public CountMetric {
        if (value < 0) throw new IllegalArgumentException("negative count");
        if (accuracy == null) throw new IllegalArgumentException("accuracy");
        if (unit == null || unit.isBlank()) {
            throw new IllegalArgumentException("unit");
        }
    }
}
```

`EXACT_AT_SOURCE_READ` chỉ nên gắn cho truy vấn mà tính chính xác theo nguồn và phạm vi đọc được bảo đảm; nó **không mặc định** chỉ số ổn định xuyên các thao tác đọc hoặc bao gồm event chưa đến. Với `EXACT_THROUGH_WATERMARK`, bắt buộc gắn watermark hợp lệ. Với `APPROXIMATE`, nên bổ sung metadata về phương pháp/sai số ước tính nếu API cần, chẳng hạn một bản ghi riêng mô tả thuật toán HyperLogLog và relative standard error.

Ví dụ các API:

| API | Ý định | Kết quả |
| --- | --- | --- |
| `countPaidOrdersForInvoice(tenant, closedPeriod)` | Số chính xác đã chốt để lập hóa đơn | Exact, có thời điểm chốt |
| `estimateUniqueVisitors(tenant, day)` | Xu hướng truy cập | Approximate, phương pháp HLL |
| `getProcessedEventsByMinute(tenant, minute)` | Tổng hợp theo mốc xử lý | Value + watermark |
| `countCurrentSessions(tenant)` | Số session còn sống theo một thời điểm/định nghĩa | Phải chỉ rõ lấy từ Set, counter hay nguồn khác |

Với API trả về `202 Accepted` cho job báo cáo lớn, có thể xử lý tính exact bất đồng bộ và cho tải kết quả khi xong. Điều này tránh request HTTP chờ lâu rồi timeout; kết quả phải đi kèm kỳ dữ liệu và phiên bản định nghĩa metric.

## 10. Quy trình chọn truy vấn, index và chiến lược tổng hợp

Một trình tự triển khai thực tế:

1. **Định nghĩa metric**: thực thể, filter, tenant, trạng thái, distinct key, time window, timezone, ngữ nghĩa xóa và hoàn tiền.
2. **Ghi yêu cầu chất lượng**: phải exact hay approximate; sai số tối đa/chấp nhận, độ trễ dữ liệu, SLO truy vấn, số yêu cầu/giây.
3. **Ước lượng tải**: số bản ghi được quét, độ chọn lọc filter, cardinality của nhóm, số partition/node/cạnh và tăng trưởng 6–12 tháng.
4. **Chọn đường tính**: truy vấn trực tiếp khi dữ liệu nhỏ hoặc cần chính xác; read model/pre-aggregation cho dashboard lớn; HLL/sampling cho distinct khi sai số được chấp nhận.
5. **Thiết kế index/partition**: MongoDB index theo filter/sort; Redis key theo tenant và bucket; Cassandra partition key theo câu hỏi; Neo4j index/constraint giúp bắt đầu pattern đúng node.
6. **Định nghĩa cập nhật và lỗi**: event ID, replay, retry, dedup, event đến trễ, xóa mềm, invalidation, rebuild và reconciliation.
7. **Kiểm thử cùng dữ liệu đối chiếu**: so exact, approximate và các sự kiện cạnh tranh; không đánh giá chỉ bằng dữ liệu vài chục bản ghi.
8. **Đo hiệu năng thực**: P50/P95/P99, số khóa/row/node duyệt, CPU/GC Java, IO, memory, chi phí write amplification và sai số qua nhiều kịch bản.
9. **Xuất kết quả kèm ngữ nghĩa**: biết metric tính đến khi nào và có thể dùng cho quyết định nào.

### Ma trận lựa chọn nhanh

| Nhu cầu | MongoDB | Redis | Cassandra | Neo4j |
| --- | --- | --- | --- | --- |
| Đếm bản ghi theo nhiều filter | `countDocuments(filter)`, index phù hợp | Không tự có query filter tùy ý; cần cấu trúc riêng | Theo partition/query table thiết kế trước | `MATCH/WHERE/COUNT` theo mô hình graph |
| Tổng hợp phân nhóm | Aggregation pipeline `$group` | Pre-compute theo key/bucket | Read table/aggregate theo query; tránh quét tùy ý | Cypher aggregation theo pattern |
| Distinct chính xác | `distinct`/`$group`, kiểm soát bộ nhớ/chi phí | `SCARD` nếu lưu Set đúng | Đọc/tính trên dữ liệu đã tổ chức phù hợp | `count(DISTINCT ...)` |
| Distinct xấp xỉ | Thường xử lý ở pipeline ngoài hoặc cách khác có kiểm chứng | HyperLogLog `PFCOUNT` | Tầng xử lý/analytics riêng | Tầng xử lý/analytics riêng |
| Đọc số đếm rất thường xuyên | Materialized summary khi cần | Counter hoặc Set/Sorted Set | Bảng tổng hợp, có chính sách drift/reconciliation | Pre-compute khi traversals quá đắt |
| Chốt số liệu tài chính | Query nguồn chuẩn, snapshot/cutoff/đối soát | Không dùng HLL hay counter thiếu dedup | Batch exact từ nguồn đã dedup, chốt kết quả | Có thể là một phần nghiệp vụ, vẫn cần chốt nhất quán |

Không có một lựa chọn tốt nhất cho mọi metric. Dùng cả bốn kho chỉ để có hàm đếm là không cần thiết nếu một engine đã đáp ứng chức năng, latency và chi phí vận hành.

## 11. Thực hành: dashboard thanh toán và thiết bị

Một dịch vụ Java ingest `12.000.000` sự kiện/ngày, phân bố qua `80.000` thiết bị. Có thể xảy ra retry tạo sự kiện trùng `eventId`; sự kiện đến trễ tối đa vài giờ trong phần lớn trường hợp. Hệ thống cần ba số đo:

1. `eventsReceivedToday`: số **message nhận vào**, gồm retry, hiển thị mỗi 10 giây.
2. `uniqueDevicesToday`: số **thiết bị duy nhất** đã gửi ít nhất một event, dashboard chấp nhận sai số cỡ 1%.
3. `paidOrdersForSettlement`: số đơn thanh toán hợp lệ duy nhất và tổng tiền theo ngày thanh toán; không chấp nhận đếm trùng.

**Yêu cầu thực hiện:**

- Viết định nghĩa metric, distinct key, timezone và phạm vi dữ liệu cho cả ba.
- Chọn nơi lưu/truy vấn bằng MongoDB, Redis, Cassandra hoặc Neo4j phù hợp; giải thích lý do không nhất thiết dùng đủ bốn hệ.
- Đề xuất cấu trúc key/partition/index để truy cập số đo theo ngày và tenant.
- Chỉ ra hậu quả nếu một lời gọi `INCR` timeout nhưng thực tế đã được server áp dụng, hoặc nếu event cũ đến sau watermark.
- Thiết kế bộ test gồm số đếm exact đối chiếu, HLL estimate, replay trùng event, ghi/xóa/hoàn tiền, dữ liệu đến trễ và tenant có traffic gấp nhiều lần trung bình.

**Gợi ý đối chiếu:**

- Với `eventsReceivedToday`, **nếu định nghĩa tính cả mọi message nhận vào**, mỗi lần nhận thực sự là một đơn vị, kể cả event ID trùng. Có thể đếm theo bucket từ ingest stream và chấp nhận độ trễ; nếu muốn số message đã được ghi bền chính xác, phải dựa vào cơ chế log/offset nguồn đáng tin cậy, tránh dùng `INCR` retry mù làm double count.
- Với `uniqueDevicesToday`, dùng `PFADD unique-devices:{tenant}:{day} deviceId` và `PFCOUNT` là phương án xấp xỉ, có TTL/retention. Khi có tập dữ liệu đối chiếu, so với `SCARD` hoặc batch exact và ghi chú sai số thống kê.
- Với `paidOrdersForSettlement`, dùng nguồn giao dịch thanh toán có business key duy nhất (như `paymentId` hoặc `orderId` theo định nghĩa), xử lý hoàn tiền/điều chỉnh và chốt số theo kỳ bằng truy vấn/batch có kiểm soát. `SUM` nên dùng minor units/decimal chính xác, với phiên bản và đối soát. Read model có thể phục vụ dashboard, nhưng số chốt tài chính phải có cơ chế bảo đảm và truy nguyên.
- MongoDB có thể phù hợp làm nguồn giao dịch và truy vấn aggregate; Redis phù hợp HLL/cache; Cassandra phù hợp ingest event và bảng theo bucket; Neo4j chỉ cần nếu có bài toán quan hệ/đường duyệt riêng. Đây là phương án giả định để benchmark, không phải phân chia công nghệ bắt buộc.

**Điểm cần nhớ:** một con số có thể *đúng về phép toán* nhưng *sai về nghiệp vụ* nếu tập nguồn, trùng lặp, khoảng thời gian hoặc chính sách nhất quán chưa được xác định. Đếm chính xác, đếm đã tổng hợp và đếm xấp xỉ cần có hợp đồng khác nhau. Sử dụng index/partition để giảm chi phí, dùng metadata/ước lượng khi phù hợp và luôn kiểm tra lại những quyết định quan trọng bằng dữ liệu nguồn đáng tin cậy.

