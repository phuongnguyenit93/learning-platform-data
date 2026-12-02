# Đọc kế hoạch thực thi hoặc chỉ số truy vấn để kiểm tra giả định

> **Module:** `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS` — truy cập dữ liệu NoSQL từ Java qua MongoDB (document), Redis (key-value), Cassandra (wide-column) và Neo4j (graph), đồng thời đánh giá chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi.  
> **Chương:** Truy vấn và chỉ mục. Chủ đề của bài là cách **đưa ra một giả định về truy vấn, thu thập bằng chứng từ hệ quản trị và xác định giả định ấy có đúng trên dữ liệu, tải và topology thực tế hay không**.

Một truy vấn trả đúng 20 bản ghi không có nghĩa là nó chỉ đọc 20 bản ghi. Nó có thể quét hàng triệu document, lấy dữ liệu từ nhiều partition, tạo bộ sắp xếp lớn trong bộ nhớ, hoặc duyệt hàng trăm nghìn cạnh đồ thị rồi mới trả kết quả. Ngược lại, một chỉ mục tồn tại không có nghĩa optimizer sẽ sử dụng nó; thậm chí việc dùng chỉ mục có thể đắt hơn quét tuần tự trong một số điều kiện.

Không có một lệnh `EXPLAIN` chung áp dụng cho tất cả NoSQL. Với MongoDB và Neo4j có cơ chế hiển thị plan, Redis core chủ yếu cung cấp thống kê lệnh và cấu trúc dữ liệu, còn Cassandra cần kết hợp mô hình partition key với tracing và metrics. Kỹ năng quan trọng là **đọc đúng loại bằng chứng của mỗi hệ** rồi đối chiếu với giả thuyết ban đầu.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Chuyển phát biểu mơ hồ như “truy vấn này nhanh vì có index” thành giả thuyết **có thể bác bỏ bằng số liệu**.
2. Phân biệt **kế hoạch dự kiến**, **kế hoạch/hoạt động thực thi quan sát được** và **độ trễ thực tế tại ứng dụng Java**.
3. Nhận diện dấu hiệu quét quá rộng, sắp xếp tốn chi phí, phân tán qua nhiều node/partition, hot partition, truy vấn nhiều vòng qua mạng và kết quả đọc thiếu ổn định.
4. Sử dụng MongoDB `explain`, Redis `SLOWLOG`/`INFO`/latency metrics, Cassandra query tracing và Neo4j `EXPLAIN`/`PROFILE` theo đúng phạm vi của từng công cụ.
5. Đề xuất và kiểm chứng thay đổi về index, query shape, partition key, data model hoặc paging mà không đánh đổi ngầm tính đúng đắn.
6. Thiết kế phép đo công bằng với dữ liệu đại diện, p95/p99 latency, tải đồng thời và chi phí ghi/index.

## 2. Từ giả định sang một phép thử có thể kiểm chứng

Ví dụ API:

```http
GET /v1/orders?status=PAID&from=2026-11-01T00:00:00Z&pageSize=20
```

Yêu cầu thực tế là “lấy 20 đơn PAID mới nhất của tenant hiện tại”. Một giả định yếu là “đã tạo index trên `status` nên truy vấn nhanh”. Một giả định tốt hơn:

> Khi lọc bằng `tenantId` và `status`, sắp xếp `createdAt DESC, id DESC`, truy vấn đọc gần số bản ghi trả về nhờ chỉ mục phù hợp; không cần sort toàn tập; trong tải đại diện đạt p95 dưới ngân sách thời gian của API.

Để kiểm chứng phải nêu:

| Thành phần | Ví dụ |
| --- | --- |
| **Query contract** | `tenantId` bắt buộc; `status` là equality; ngày bắt đầu bao gồm; sort có tie-breaker duy nhất |
| **Dữ liệu** | 20 triệu đơn, 500 tenant; một vài tenant lớn chiếm tỷ lệ cao; dữ liệu theo nhiều tháng |
| **Giả thuyết** | Engine có thể giới hạn tập đọc, trả dữ liệu theo thứ tự cần thiết mà không quét toàn collection |
| **Bằng chứng** | Plan/index được dùng, số bản ghi/chỉ mục được đọc, operator sort, rows/records thực trả và metrics theo node |
| **SLO** | p95/p99 khi có tải đồng thời, ngân sách timeout của driver, tỷ lệ lỗi |
| **Tiêu chí bác bỏ** | Scan nhiều hơn dự kiến, sort/spill lớn, nhiều partition/node, latency tăng mạnh ở trang sâu |

Có thể viết thành checklist trước khi chạy thử:

```text
queryName: list_recent_paid_orders
input: tenantId, status, from, pageSize=20, cursor
filter: tenantId = ? AND status = ? AND createdAt >= ?
sort: createdAt DESC, id DESC
expected_rows: 20
expected_access: index/partition theo tenant + status + time
expected_distribution: không quét toàn bộ dữ liệu của các tenant khác
observations: scanned/returned, sort, fan-out, latency_p95/p99
decision: giữ nguyên / sửa index / sửa truy vấn / sửa data model
```

Một phép đo không có thông tin cardinality, phân bố khóa hoặc trang truy vấn thường khó tái lập và dễ dẫn đến kết luận sai.

## 3. Hiểu đúng ba loại bằng chứng

### 3.1. Plan dự kiến khác plan đã chạy

- **Plan dự kiến:** Optimizer cho biết đường truy cập, các operator, ước lượng số hàng và thứ tự thực thi. Đó là dự đoán dựa trên metadata/statistics.
- **Plan có số liệu runtime:** Hệ thống chạy truy vấn (hoặc chạy một hình thức đo thực thi), báo bản ghi/operator đã xử lý, số lần truy cập chỉ mục, bộ nhớ, I/O hoặc thời gian. Nó phù hợp hơn để kiểm tra chi phí thực sự, nhưng có thể tăng tải.
- **Số liệu application:** Thời gian Java chờ trả kết quả, số lần retry, timeout, lượng byte, pool wait và tỷ lệ lỗi. Nó gồm chi phí mạng, serialization, pagination và contention mà plan tại server có thể không phản ánh.

**Ví dụ:** Server xử lý lệnh trong 4 ms nhưng Java đo 80 ms. Có thể do network RTT, connection pool đang bận, TLS, deserialization, fetch trang tiếp theo hoặc GC. Đổi index không chắc giải quyết được chênh lệch này.

### 3.2. Những chỉ số cần đọc trong bối cảnh

| Chỉ số/khái niệm | Nó giúp hỏi điều gì? | Không được suy ra điều gì? |
| --- | --- | --- |
| **Returned rows/documents** | Bao nhiêu kết quả thực trả? | Không nói engine đã đọc bao nhiêu để tạo ra chúng |
| **Examined/scanned records** | Bao nhiêu ứng viên phải kiểm tra? | Không đồng nghĩa toàn bộ bản ghi đã gửi về client |
| **Index entries examined** | Chỉ mục có thu hẹp tập tìm kiếm không? | Nhiều index entries chưa chắc tệ nếu truy vấn có selectivity đặc thù |
| **Sort/top-k/temporary work** | Sắp xếp dùng index hay cần vật hóa tập lớn? | Không phải mọi `SORT` đều sai; nhiều sort nhỏ vẫn chấp nhận |
| **DB hits, SSTables, tombstones, partition fan-out** | Chi phí nội bộ theo mô hình lưu trữ | Các chỉ số này khác nhau giữa MongoDB, Cassandra và Neo4j |
| **Cache hit/miss, disk I/O** | Tốc độ phụ thuộc cache nóng hay đọc đĩa? | Cache tốt trong lần thử không bảo đảm production luôn tốt |
| **p50/p95/p99 latency** | Tail latency dưới tải có đạt SLO không? | Một phép chạy nhanh đơn lẻ không chứng minh p95 |
| **Write amplification/index size** | Chỉ mục mới có làm chậm ghi và tăng storage không? | Chỉ nhìn read latency là chưa đủ |

Một tỷ số đơn giản để đặt câu hỏi trong MongoDB:

```text
scan_amplification = totalDocsExamined / max(1, nReturned)
```

Nếu đọc 100.000 document để trả 20 kết quả, tỷ số là 5.000. Đây là tín hiệu cần điều tra, **không phải ngưỡng đúng/sai áp dụng cho mọi truy vấn**. Nếu `nReturned = 0` nhưng quét nhiều, cần báo riêng vì tỷ số có thể che giấu vấn đề không có kết quả.

### 3.3. Điều kiện khiến benchmark đánh lừa

- Dataset vài nghìn bản ghi có thể khiến full scan nhìn vẫn nhanh, dù trên production có hàng chục triệu bản ghi.
- Tenant phổ biến và tenant hiếm có selectivity khác nhau; chỉ đo một tenant có thể bỏ qua trường hợp xấu.
- Cache đã nóng, lưu trữ SSD, phiên bản engine hay replica topology khác production làm kết quả lệch.
- Truy vấn ở offset 0 thường nhanh hơn offset sâu hoặc cursor sau nhiều lần cuộn.
- Ghi hoặc index rebuild chạy đồng thời có thể làm tail latency tăng dù median gần như không đổi.
- Các mức consistency/read preference khác nhau có thể chọn node khác nhau và thay đổi kết quả/latency.

## 4. MongoDB: dùng explain để đọc đường truy cập

MongoDB có thông tin kế hoạch qua `explain`. Một truy vấn dùng document store có dạng:

```javascript
db.orders.find({
  tenantId: "t-42",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
})
.sort({ createdAt: -1, _id: -1 })
.limit(20)
.explain("executionStats");
```

Chỉ mục ứng viên tương ứng với các điều kiện equality rồi sort/range:

```javascript
db.orders.createIndex({
  tenantId: 1,
  status: 1,
  createdAt: -1,
  _id: -1
});
```

Không nên mặc định chỉ mục này luôn tối ưu: truy vấn bỏ `status`, dùng sort khác, có filter selectivity khác hoặc chạy trên shard khác có thể cần đường truy cập khác. Quyết định cuối cùng phải dựa trên plan và số liệu.

### 4.1. Các chế độ explain

| Chế độ | Thông tin chính | Dùng khi |
| --- | --- | --- |
| `queryPlanner` | Query planner, winning plan, những phương án được cân nhắc | Xác định index và operator dự kiến, ít thông tin runtime |
| `executionStats` | Kế hoạch thực thi và thống kê như số record trả/được đọc | Kiểm tra độ khuếch đại đọc và chi phí cho bộ tham số cụ thể |
| `allPlansExecution` | Thống kê thêm về các phương án ứng viên trong giai đoạn đánh giá | Điều tra planner chọn phương án nào, cần thận trọng chi phí |

`executionStats` chạy công việc để thu thập thống kê; tùy truy vấn có thể tốn I/O và CPU. Tránh chạy truy vấn nặng với explain trên production mà không đánh giá phạm vi, thời gian và tải. Explain cũng không tự phản ánh toàn bộ plan cache, networking và retry của ứng dụng.

### 4.2. Đọc các dấu hiệu thường gặp

| Dấu hiệu trong plan/metrics | Cách hiểu đúng | Hướng điều tra |
| --- | --- | --- |
| `COLLSCAN` | Quét collection, thường xét nhiều document | Thiếu index, index không phù hợp, filter ít chọn lọc hoặc collection nhỏ |
| `IXSCAN` | Đọc dải khóa trong index | Xem index bounds, keys examined và fetch thêm document |
| `FETCH` | Lấy document từ collection sau index | Có cần lấy nhiều field ngoài index không? |
| `SORT` hoặc bước sắp xếp | Thứ tự không được thỏa trực tiếp bởi đường đọc theo index | Kiểm tra equality prefix, sort order, tie-breaker, compound index |
| `totalDocsExamined` lớn hơn nhiều `nReturned` | Kiểm tra nhiều document để trả ít kết quả | Độ chọn lọc, thứ tự field trong index, điều kiện filter |
| `totalKeysExamined` lớn | Index scan vẫn rộng | Range, filter và partition/shard targeting |
| Nhiều shard/node tham gia | Truy vấn cần hợp nhất kết quả phân tán | Xem shard key, routing và scatter-gather |
| Spill/temp work hoặc sort memory cao | Tập trung gian lớn, tác động bộ nhớ/đĩa | Giảm tập ứng viên, giới hạn/trật tự index, thay query shape |

Tên stage và cấu trúc nested plan có thể thay đổi theo phiên bản MongoDB và query execution engine (chẳng hạn classic hoặc slot-based). Hãy đọc theo **ý nghĩa operator** và các metrics có thật trong output, không xây parser chỉ dựa vào một đường JSON cố định chưa kiểm chứng.

Ví dụ số liệu **giả định** trước tối ưu:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 0,
    "totalDocsExamined": 850000
  }
}
```

Con số này gợi ý một cuộc quét quá rộng so với 20 kết quả trả về. Sau khi tạo index, số liệu **giả định** có thể trở thành:

```json
{
  "executionStats": {
    "nReturned": 20,
    "totalKeysExamined": 21,
    "totalDocsExamined": 20
  }
}
```

Hai JSON trên chỉ minh họa các trường cần nhìn; chúng không phải output đo từ một hệ thống thật và chưa chứng minh p95. Còn cần xem chi phí dựng/duy trì index, dung lượng index, insert/update rate và kết quả dưới tải.

### 4.3. Java MongoDB Sync Driver: lấy explain có kiểm soát

Với `database` là `MongoDatabase` đã kết nối và `fromDate` là `java.util.Date`:

```java
import org.bson.Document;

// Dùng command explain, không phụ thuộc chuỗi log của driver.
Document find = new Document("find", "orders")
    .append("filter", new Document("tenantId", "t-42")
        .append("status", "PAID")
        .append("createdAt", new Document("$gte", fromDate)))
    .append("sort", new Document("createdAt", -1)
        .append("_id", -1))
    .append("limit", 20);

Document command = new Document("explain", find)
    .append("verbosity", "executionStats");

Document result = database.runCommand(command);
Document stats = result.get("executionStats", Document.class);

long returned = stats.get("nReturned", Number.class).longValue();
long docsExamined =
    stats.get("totalDocsExamined", Number.class).longValue();

// Gửi metrics theo queryName, không log toàn bộ tham số/PII.
System.out.printf(
    "recent_paid_orders returned=%d examined=%d%n",
    returned, docsExamined
);
```

Đây là ví dụ dùng `runCommand` trong môi trường kiểm thử; không đưa lệnh explain này vào đường xử lý mọi request production. Nếu cần kiểm tra index cụ thể, có thể so sánh truy vấn dùng index hint ở môi trường an toàn, nhưng **hint tốt trong một tập tham số không chứng minh nó tối ưu cho tất cả tenant**. Với aggregation pipeline, dùng cơ chế explain tương ứng và kiểm tra các bước `$match`, `$sort`, `$group`, `$lookup`.

**Điểm cần kiểm tra thêm:** Query có dùng cùng collation và read concern/read preference như API thật không? Truy vấn sharded có targeted shard không? Phần projection có dẫn tới fetch nhiều dữ liệu lớn không? Dữ liệu với `status = PAID` chiếm tỷ lệ bao nhiêu?

## 5. Redis: không có execution plan tổng quát cho các lệnh core

Redis core lưu dữ liệu theo các cấu trúc như String, Hash, Set, Sorted Set, List và Stream. Thay vì optimizer SQL chung, ứng dụng thường **chọn trực tiếp lệnh và cấu trúc dữ liệu**. Vì vậy, giả thuyết quan trọng là “lệnh này hoạt động trên bao nhiêu phần tử, có chặn luồng xử lý hay làm quá nhiều round-trip không?”.

Ví dụ một bảng xếp hạng theo tenant/ngày dùng Sorted Set:

```redis
ZCARD rank:t-42:2026-11-29
ZRANGE rank:t-42:2026-11-29 0 19 REV WITHSCORES
MEMORY USAGE rank:t-42:2026-11-29
```

Lệnh `ZRANGE ... REV` lấy 20 phần tử có rank cao. Nếu UI cần lọc thêm nhiều thuộc tính không nằm trong cấu trúc này rồi lọc lại ở Java, bạn có thể phải lấy quá nhiều phần tử để tìm đủ 20 kết quả. Thêm một key ZSET cho mỗi tổ hợp filter có thể giảm chi phí đọc nhưng tăng bộ nhớ và công việc đồng bộ khi ghi.

### 5.1. Các nguồn metrics có thể sử dụng

| Lệnh/công cụ | Đọc được gì? | Giới hạn |
| --- | --- | --- |
| `SLOWLOG GET 10` | Một số lệnh gần đây vượt ngưỡng slowlog; thời gian xử lý phía server | Không gồm toàn bộ network I/O; phụ thuộc ngưỡng và cấu hình; không đại diện toàn bộ traffic |
| `INFO commandstats` | Số lần gọi, thời gian CPU tích lũy và các chỉ số theo loại lệnh được server cung cấp | Tổng hợp theo loại lệnh, **không** tách tự nhiên từng key hoặc từng queryName |
| `LATENCY DOCTOR` | Phân tích các sự kiện latency mà Redis đã theo dõi | Tùy cấu hình latency monitor và phiên bản |
| `LATENCY HISTOGRAM` | Phân bố latency theo lệnh trong phiên bản Redis hỗ trợ | Không nhất thiết có ở mọi server/managed service |
| `MEMORY USAGE key` | Ước lượng bộ nhớ dùng cho key | Không bao gồm mọi chi phí workload của ứng dụng |
| `SLOWLOG LEN`, `SLOWLOG GET` | Tần suất và mẫu slow command | Không phải mẫu ngẫu nhiên của tất cả request |
| Redis Search `FT.PROFILE` (nếu có module/tính năng) | Profile truy vấn tìm kiếm của Redis Search | **Không** phải lệnh EXPLAIN chung cho Redis core |

Trong staging, có thể khảo sát:

```redis
SLOWLOG GET 10
INFO commandstats
LATENCY DOCTOR
LATENCY HISTOGRAM
```

Một kết luận có căn cứ cần đối chiếu với độ trễ phía client. Nếu Redis server xử lý `HGET` nhanh nhưng p99 API cao, có thể ứng dụng gọi 200 lệnh tuần tự hoặc pool/network nghẽn. `MONITOR` có thể gây tải đáng kể và lộ thông tin lệnh; không dùng để đo thường xuyên trên hệ production bận rộn.

### 5.2. Java với Lettuce: đo latency của cả thao tác

Ví dụ với `connection` đã được quản lý:

```java
import java.util.List;

String key = "rank:t-42:2026-11-29";
long started = System.nanoTime();

List<String> memberIds = connection.sync()
    .zrevrange(key, 0, 19);

long elapsedNanos = System.nanoTime() - started;
long elapsedMicros = elapsedNanos / 1_000L;

// Ghi histogram theo queryName; không gắn tag bằng userId/key tùy ý.
recordLatency("redis_top20_by_tenant", elapsedNanos);
```

`recordLatency` là helper đo metrics của ứng dụng; ví dụ không định nghĩa thư viện metrics cụ thể. Giá trị trên gồm latency mà caller nhìn thấy, không chỉ CPU Redis. Dưới tải, thu thập histogram và p95/p99; đừng so sánh một lần gọi đầu tiên khi cache lạnh với một lần đã warm rồi kết luận.

### 5.3. Những giả định Redis dễ sai

- “`SCAN` trả toàn bộ key trong thứ tự mong muốn”: `SCAN` chỉ là cursor duyệt dần, **không phải truy vấn sắp xếp nghiệp vụ**, có thể trả lặp khi keyspace thay đổi.
- “Dùng Redis sẽ không có truy vấn chậm”: lệnh có độ phức tạp lớn trên key khổng lồ, Lua script dài, tập hợp lớn hoặc trả hàng MB vẫn có thể chặn server.
- “Một `MGET` tương đương hàng trăm `GET`”: lượng dữ liệu truyền và thiết kế key/cluster vẫn quan trọng; mẻ quá lớn cũng gây spike.
- “Index tự xuất hiện cho mọi field JSON”: Redis Hash/String không cung cấp query planner tìm kiếm tùy ý; cần thiết kế index phụ hoặc tính năng tìm kiếm cụ thể.
- “Pipelining làm lệnh server rẻ hơn”: nó chủ yếu giảm round-trip mạng; không làm giảm độ phức tạp thuật toán của mỗi lệnh và không tự tạo transaction.

## 6. Cassandra: suy luận từ partition key, tracing và metrics

Cassandra được thiết kế để truy cập theo **partition key** và các cột clustering theo thứ tự định nghĩa. Không có một lệnh `EXPLAIN` CQL tổng quát tương đương plan của RDBMS/MongoDB. Bằng chứng đến từ schema/đường định tuyến, **query tracing**, số liệu đọc, tombstone, SSTable, node metrics và latency driver.

### 6.1. Bảng theo truy vấn và điều cần kiểm chứng

Giả sử thường đọc đơn PAID của một tenant trong một tháng, mới nhất trước:

```sql
CREATE TABLE orders_by_tenant_status_month (
    tenant_id text,
    status text,
    yyyy_mm text,
    created_at timestamp,
    order_id uuid,
    amount decimal,
    PRIMARY KEY (
        (tenant_id, status, yyyy_mm),
        created_at, order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC, order_id DESC
);
```

Truy vấn hợp lệ trong một partition:

```sql
SELECT order_id, created_at, amount
FROM orders_by_tenant_status_month
WHERE tenant_id = 't-42'
  AND status = 'PAID'
  AND yyyy_mm = '2026-11'
LIMIT 20;
```

Giả định kiểm chứng: câu truy vấn này định vị đúng một partition và đọc theo clustering order, thay vì quét các partition của toàn cluster. **Nhưng** nếu partition của tenant lớn chứa hàng chục triệu bản ghi trong một tháng, nó vẫn có thể trở thành hot/wide partition; `LIMIT 20` không tự bảo đảm độ trễ tốt ở mọi trạng thái SSTable/tombstone.

Nếu API yêu cầu gộp kết quả ba tháng, query trên là **ba partition riêng**. Ứng dụng phải khai báo cách hợp nhất theo sort và phân trang; không thể cho rằng CQL tự sắp xếp toàn bộ ba partition theo `created_at`.

### 6.2. Query tracing trong cqlsh

Trên môi trường được phép chạy tracing:

```sql
TRACING ON;

SELECT order_id, created_at, amount
FROM orders_by_tenant_status_month
WHERE tenant_id = 't-42'
  AND status = 'PAID'
  AND yyyy_mm = '2026-11'
LIMIT 20;

TRACING OFF;
```

Tracing có thể cho biết coordinator, hoạt động gửi yêu cầu đến replica, các bước xử lý và thời gian tương ứng. Chi tiết cụ thể phụ thuộc phiên bản, configuration và đường truy vấn. Tracing **có overhead**; dùng có chọn lọc khi điều tra, không bật cho tất cả request production.

Các chỉ số bổ sung cần xem:

| Bằng chứng | Câu hỏi điều tra |
| --- | --- |
| Partition key đã ràng buộc đầy đủ? | Có chạm đúng một/tập nhỏ partition không? |
| Coordinator/replica và network hops | Có gọi qua datacenter hoặc node không mong muốn không? |
| Local read latency, read timeout | Độ trễ đọc thuộc node hay network/client? |
| Tombstones scanned/read | Xóa/TTL nhiều có làm tăng chi phí kiểm tra dữ liệu đã hết hạn không? |
| SSTables per read, compaction backlog | Một lần đọc phải tìm qua nhiều tệp lưu trữ? |
| Partition size và số hàng | Có wide/hot partition vì chọn khóa phân vùng không phù hợp? |
| Paging requests | Driver đang tải bao nhiêu page cho một HTTP request? |
| Consistency level | Mức `LOCAL_ONE`/`LOCAL_QUORUM` phù hợp hợp đồng nhất quán và topology? |

`nodetool tablestats` và `nodetool tablehistograms` (khi được phép và phiên bản hỗ trợ) có thể giúp đánh giá table, latency, partition/tombstone distribution; đây là số liệu vận hành, không phải query plan cá nhân cho một câu SELECT. Đo metrics cả coordinator/replica thay vì chỉ nhìn một node.

### 6.3. Java Driver 4: kiểm soát query và tracing khi điều tra

Giả sử `session` là `CqlSession` được dùng lại và các trường partition đã có giá trị:

```java
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;

PreparedStatement prepared = session.prepare(
    "SELECT order_id, created_at, amount " +
    "FROM orders_by_tenant_status_month " +
    "WHERE tenant_id = ? AND status = ? AND yyyy_mm = ? " +
    "LIMIT 20"
);

BoundStatement statement = prepared.bind(
    tenantId, status, month
).setPageSize(20);
// Chỉ bật tracing có kiểm soát khi điều tra:
// statement = statement.setTracing(true);

long start = System.nanoTime();
ResultSet result = session.execute(statement);
// Chỉ tiêu thụ số hàng được phép; ResultSet có thể tự fetch thêm
// nếu ứng dụng duyệt toàn bộ hoặc thay đổi giới hạn truy vấn.
var rows = result.all();
long elapsedNanos = System.nanoTime() - start;

recordLatency("cassandra_recent_paid_orders", elapsedNanos);
```

`recordLatency` là helper của ứng dụng. Với `LIMIT 20` và page size 20, ví dụ giới hạn tập kết quả truy vấn. Trên query lớn hơn, `ResultSet.all()` có thể tải **nhiều page**; không dùng nó trong API phân trang vô hạn mà không suy xét. Muốn inspect trace ID hoặc request metadata, dùng `ExecutionInfo`/tracing API phù hợp phiên bản driver, và xác minh đang đọc đúng page cần phân tích.

### 6.4. Lý do cần đổi mô hình dữ liệu thay vì “thêm index”

Cassandra không cho phép mọi tổ hợp `WHERE` và `ORDER BY` tự do như một document database. Nếu truy vấn liên tục đòi lọc theo `amount` nhưng schema chỉ được partition theo `tenant_id` và clustering theo thời gian, thêm `ALLOW FILTERING` thường là cách vượt rào không có chi phí dự đoán tốt. Cần cân nhắc bảng theo truy vấn, phân vùng lại, indexing được phiên bản hỗ trợ hoặc một hệ tìm kiếm riêng.

Đồng thời phải kiểm tra **chi phí ghi đồng bộ nhiều bảng**, sửa dữ liệu/TTL và khả năng kết quả không đồng bộ giữa các bảng theo từng điều kiện nhất quán. Một bảng phục vụ query tốt nhưng tạo hot partition hay amplification ghi lớn vẫn chưa phải thiết kế hoàn chỉnh.

## 7. Neo4j: EXPLAIN và PROFILE cho truy vấn đồ thị

Neo4j có hai cơ chế Cypher hữu ích:

- `EXPLAIN`: Trả **kế hoạch dự kiến**, thường không chạy truy vấn để trả dữ liệu.
- `PROFILE`: **Thực thi** câu truy vấn và cung cấp số liệu operator, rows, DB hits, bộ nhớ/page cache khi được hỗ trợ, giúp thấy chỗ tốn kém thực tế.

Ví dụ danh sách đơn của một người dùng:

```cypher
EXPLAIN
MATCH (u:User {id: $userId})-[:PLACED]->(o:Order)
WHERE o.status = $status
RETURN o.id AS orderId, o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

Khi đã đánh giá truy vấn là **read-only** và phù hợp để thực thi trong môi trường kiểm thử:

```cypher
PROFILE
MATCH (u:User {id: $userId})-[:PLACED]->(o:Order)
WHERE o.status = $status
RETURN o.id AS orderId, o.createdAt AS createdAt
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
```

**Không chạy `PROFILE` bừa bãi cho câu lệnh ghi trên production**: PROFILE thực thi truy vấn và có thể tạo thay đổi. Ví dụ trên chỉ đọc để minh họa.

### 7.1. Các operator cần xem

| Dấu hiệu | Ý nghĩa cần điều tra |
| --- | --- |
| `NodeByLabelScan` | Quét nhiều node của label; có thể phù hợp cho label rất nhỏ nhưng tốn với tập lớn |
| `NodeIndexSeek` / index scan | Khởi đầu bằng index; xem độ chọn lọc của predicate và rows sau đó |
| `Expand` / relationship traversal | Độ phân nhánh của các node có làm tăng số hàng trung gian không? |
| `Filter` | Có quá nhiều candidate rồi mới loại bỏ không? |
| `Sort` / `Top` | Có phải sắp xếp nhiều kết quả trước khi lấy `LIMIT` không? |
| `Aggregation` / `Distinct` | Có phải gom nhiều đường đi hoặc khử trùng lặp lớn không? |
| `Rows` | Operator trung gian trả bao nhiêu dòng thực tế? |
| `DB Hits` | Mức truy cập storage qua operator; không đồng nhất với số network call |
| `Page Cache Hits/Misses` | Truy vấn hưởng lợi bao nhiêu từ cache; cần xem dữ liệu nóng/lạnh |
| `Estimated Rows` so với `Rows` | Chênh lệch lớn gợi ý thống kê/cardinality estimation hoặc dữ liệu lệch |

Ví dụ: Có index trên `:User(id)` và truy vấn nhanh tìm được một người dùng, nhưng người đó có một triệu quan hệ `PLACED`. Kế hoạch có thể bắt đầu bằng index seek rất tốt rồi **expand một triệu cạnh**, filter status và sắp xếp để lấy 20 đơn. Index ở bước đầu đúng nhưng toàn query vẫn chậm. Có thể cần thay đường truy cập, thêm thuộc tính để query hiệu quả hơn, dùng mô hình/quan hệ phục vụ đọc hoặc chia workload cho các tenant có độ phân nhánh cực lớn.

### 7.2. Java Neo4j Driver: quan sát profile

```java
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.summary.ResultSummary;
import java.util.Map;

String cypher = """
    PROFILE
    MATCH (u:User {id: $userId})-[:PLACED]->(o:Order)
    WHERE o.status = $status
    RETURN o.id AS id, o.createdAt AS createdAt
    ORDER BY o.createdAt DESC, o.id DESC
    LIMIT 20
    """;

try (Session neoSession = neo4jDriver.session(
        SessionConfig.forDatabase("commerce"))) {

    ResultSummary summary = neoSession.executeRead(tx ->
        tx.run(cypher, Map.of(
            "userId", userId,
            "status", "PAID"
        )).consume()
    );

    // Chỉ dùng để chẩn đoán trong môi trường được phép.
    var root = summary.profile();
    String rootOperator = root.operatorType();
    recordPlanOperator("neo4j_recent_orders", rootOperator);
}
```

`neo4jDriver` được dùng lại. `recordPlanOperator` là helper riêng; trong phân tích thực tế, cần đi qua cây children/operator và xem các `Rows`, `DB Hits` cùng query params đã được khử dữ liệu nhạy cảm. Không log raw profile chứa thông tin nghiệp vụ khi chưa có chính sách bảo vệ log.

**Đừng kết luận “đã có index” là đủ:** Neo4j planner có thể chọn không dùng index đó vì shape truy vấn, cardinality và quan hệ. `EXPLAIN` và `PROFILE` mới cho thấy tuyến thực tế. Index cho `Order(status, createdAt)` chỉ có thể phát huy khi query plan có đường bắt đầu/lookup phù hợp; truy vấn đi từ `User` rồi duyệt quan hệ vẫn có thể tốn chi phí lớn.

## 8. Cùng một giả định, bốn loại bằng chứng khác nhau

Hãy xét truy vấn “lấy 20 kết quả mới nhất theo tenant và điều kiện”:

| Hệ | Truy vấn/cấu trúc phục vụ đọc | Bằng chứng nên kiểm tra | Sai lầm phổ biến |
| --- | --- | --- | --- |
| **MongoDB** | `find + filter + sort + limit`, compound index | `explain`: plan, keys/docs examined, sort, shard targeting | Chỉ thấy `IXSCAN` rồi bỏ qua lượng dữ liệu đã đọc |
| **Redis** | ZSET/Hash/index phụ theo tenant | Slowlog, commandstats, key cardinality, client latency, số round-trip | Coi một lệnh đơn lẻ nhanh là cả API nhanh |
| **Cassandra** | Partition key + clustering order + page | Tracing, node/driver metrics, tombstones/SSTables, partition size | Có `LIMIT 20` nên tin rằng luôn chỉ đọc 20 cell |
| **Neo4j** | MATCH quan hệ, filter, ORDER BY, LIMIT | `EXPLAIN`/`PROFILE`, Rows, DB Hits, Expand, Top/Sort | Index seek ở bước đầu che giấu graph expansion lớn |

### Ví dụ phản biện

Giả sử một test cho kết quả **minh họa**:

| Nơi đo | Kết quả quan sát | Khả năng cần điều tra |
| --- | --- | --- |
| MongoDB: trả 20, đọc 450.000 document | Scan quá rộng | Compound index/filter/order chưa khớp |
| Redis: server `ZRANGE` dưới 1 ms, API 110 ms | Network/pipeline hoặc client | N+1 round-trip lấy chi tiết sau ZSET |
| Cassandra: coordinator đọc nhiều tombstone | TTL/xóa và compaction | Partition quá rộng hoặc dữ liệu hết hạn dày |
| Neo4j: `NodeIndexSeek` trả 1 user, `Expand` ra 800.000 rows | Bùng nổ cardinality | Query shape và quan hệ fan-out, không chỉ index ID |

Đây là ví dụ logic để luyện cách đọc, **không phải benchmark đã chạy**. Khi đánh giá thật, lưu cả điều kiện test, version, topology và nguồn số liệu.

## 9. Đo từ Java để nối bằng chứng từ server với hành vi ứng dụng

Query plan không trực tiếp cho biết SLA của HTTP. Ứng dụng Java nên đo cùng một `queryName` qua các driver mà vẫn phân biệt mỗi store:

```java
static <T> T observeQuery(
        String store,
        String queryName,
        java.util.function.Supplier<T> operation
) {
    long started = System.nanoTime();
    try {
        return operation.get();
    } finally {
        long elapsedNanos = System.nanoTime() - started;
        recordLatency(store, queryName, elapsedNanos);
    }
}

// Ví dụ:
// List<Document> orders = observeQuery(
//     "mongodb", "recent_paid_orders",
//     () -> collection.find(filter).sort(sort).limit(20)
//                     .into(new ArrayList<>())
// );
```

`recordLatency` là helper ứng dụng tự xây hoặc thay bằng Micrometer/OpenTelemetry. Với Java reactive/asynchronous, đo từ lúc bắt đầu request tới khi nhận đầy đủ response/page, **không dừng đồng hồ ngay khi tạo đối tượng publisher/future**.

Metrics hữu ích:

- `queryName`, `store`, loại thao tác đọc/ghi, loại lỗi, p50/p95/p99, timeout và retry count.
- Connection acquisition wait, pool active/idle, server selection time, số round-trip, số bytes trả về và số page fetch.
- Query shape được chuẩn hóa, không chứa user ID, tài khoản, số điện thoại hoặc giá trị filter nhạy cảm.
- Consistency/read preference và routing (primary/replica/datacenter) nếu ảnh hưởng giả định.
- Cache hit/miss, request concurrency, số lần chạy lệnh trên mỗi HTTP request.

Tránh tag metrics bằng `tenantId`, `userId`, key Redis hoặc tham số tùy ý vì gây **cardinality explosion** và có thể làm lộ dữ liệu. Kết hợp trace ID ở mức điều tra với log an toàn khi cần.

## 10. Quy trình điều tra truy vấn chậm có thể lặp lại

Thực hiện theo thứ tự sau để kết luận có căn cứ:

1. **Chốt kết quả đúng:** Lấy đúng filter, sort, tenant isolation, giới hạn trang và mức nhất quán cần đáp ứng. Một tối ưu trả thiếu dữ liệu không được coi là thành công.
2. **Ghi query shape:** SQL-like/CQL/Cypher/Redis commands, parameter types, projected fields, page size, index/schema, phiên bản driver/server.
3. **Chọn dữ liệu đại diện:** Tenant nhỏ và lớn, khóa nóng, số phần tử phân phối lệch, giá trị filter thường và hiếm, dữ liệu cũ/được xóa.
4. **Thu bằng chứng ban đầu:** MongoDB explain, Redis command/latency metrics, Cassandra tracing, Neo4j PROFILE. Chỉ bật công cụ có overhead khi có kế hoạch giới hạn.
5. **Đối chiếu đường truy cập:** Index hay scan? Đọc nhiều hay ít candidate? Sort ở đâu? Bao nhiêu partition/shard/replica? Có graph expansion, tombstone hoặc N+1 calls không?
6. **Đề xuất một thay đổi có giả thuyết rõ:** Ví dụ thêm compound index, đổi clustering key/bucket, thay rank structure, viết query bắt đầu từ nhánh selective hơn hoặc thêm projection.
7. **Đo lại với cùng dữ liệu/tải:** So sánh p50/p95/p99, throughput, index size, CPU/memory, write latency, compaction và error rate; làm nhiều mẫu nếu biến động cao.
8. **Thử concurrency và sự cố:** Đọc/ghi đồng thời, failover, cache lạnh, timeout, thay replica hoặc partition mạng; ghi lại giới hạn của môi trường thử.
9. **Kiểm tra correctness regression:** Sort, filter, pagination, duplicate/missing, permission, consistency, transaction boundary và idempotency.
10. **Ghi kết luận cùng bằng chứng:** Kết quả nào xác nhận giả thuyết? Đâu là giả định còn chưa được thử? Quy tắc rollback nếu sau triển khai p99 xấu đi?

### Mẫu biên bản đánh giá

```text
queryName: recent_paid_orders
date / version / driver / topology:
dataset: row_count, tenant_skew, key_distribution
query_shape / selected_fields:
consistency / readPreference:
index_or_data_model_before:
evidence_before: plan, scan, sort, partition, dbHits, timings
hypothesis_of_change:
change_applied:
evidence_after: same workload + concurrency
latency: p50 / p95 / p99 / timeout_rate
write_cost: throughput / CPU / memory / disk / index_size
correctness: filter / sort / pagination / tenant isolation
decision: accept / reject / need_more_evidence
```

Chỉ nên so sánh “trước” và “sau” khi các yếu tố khác được giữ tương đương. Một lần chạy sau tối ưu khi cache đã nóng nhưng trước tối ưu ở cache lạnh không phải bằng chứng mạnh.

## 11. Khi nào nên thay chỉ mục, truy vấn hay mô hình dữ liệu?

| Bằng chứng | Hướng thay đổi có thể hợp lý | Cần kiểm chứng thêm |
| --- | --- | --- |
| MongoDB quét rộng do equality + sort không khớp | Compound index theo mẫu truy vấn | Write overhead, index size, index selection với filter khác |
| MongoDB chọn index kém cho một số tenant | Xem thống kê, plan shape, index design và query variants | Tránh hint toàn cục nếu parameter skew lớn |
| Redis nhiều `GET` tuần tự sau `ZRANGE` | Pipelining/batching hoặc gộp dữ liệu phù hợp | Payload size, cache consistency, cluster slots |
| Redis key/ZSET cực lớn | Chia bucket, giữ cấu trúc phục vụ truy vấn | Correct ordering khi merge, memory/maintenance |
| Cassandra đọc nhiều partition cho một danh sách | Thiết kế bảng theo query, partition/bucket | Hot partition, write amplification, consistency giữa bảng |
| Cassandra tombstone nhiều | Xem TTL/delete pattern, compaction, schema | Retention nghiệp vụ, phục hồi replica và giới hạn xóa |
| Neo4j nhiều `Expand` rồi mới lọc | Đổi điểm xuất phát, thiết kế quan hệ/index, lọc sớm | Đúng cardinality và semantics đồ thị |
| Neo4j sort/aggregate rất lớn | Giảm số candidate, phân trang, index/query design | Có bảo toàn thứ tự toàn phần và kết quả không |
| Mọi store: server nhanh, client chậm | Giảm round-trip, sửa pool/network/serialization | Đo riêng connection wait, bytes và retries |

Thêm index không miễn phí: tăng dung lượng đĩa/bộ nhớ, làm chậm ghi, tốn thời gian tạo/rebuild và làm công việc replication/compaction thay đổi. Có khi **sửa API contract hoặc mô hình lưu trữ** hiệu quả hơn thêm nhiều index đuổi theo từng tổ hợp filter.

## 12. Các lỗi phân tích cần tránh

1. **Kết luận chỉ từ tên index**: index tồn tại không có nghĩa query sử dụng nó; query dùng index cũng chưa chắc scan ít.
2. **Nhìn `LIMIT 20` là đủ**: máy chủ có thể scan và sort nhiều dữ liệu trước khi lấy 20.
3. **Đọc một plan rồi áp cho mọi tham số**: tenant skew, phân bố status/time và giá trị hiếm có thể đổi hiệu năng.
4. **Đánh đồng plan với SLO**: plan không gồm mọi chi phí client, network, pool và retry.
5. **Dùng `SCAN` Redis như bộ lọc/index**: nó không có bảo đảm sort/filter nghiệp vụ và vẫn có độ phức tạp theo keyspace.
6. **Tin Cassandra tự có global ORDER BY**: clustering order được định nghĩa theo partition; cần xử lý merge nếu qua nhiều partition.
7. **Dùng `ALLOW FILTERING` như cách sửa hiệu năng**: nó có thể cho query chạy nhưng scan rất rộng.
8. **Chỉ tối ưu bước đầu của Cypher**: index seek tốt chưa loại bỏ traversal/sort/aggregation quá lớn phía sau.
9. **Bỏ qua cost cập nhật index**: read cải thiện nhưng write p99, index size và compaction xấu đi.
10. **Bật trace/profile nặng trên production vô hạn**: có thể làm tăng tải và ảnh hưởng kết quả đo; sampling và môi trường thử phải có giới hạn.
11. **So sánh cache nóng với cache lạnh**: thay đổi điều kiện ngoài dự kiến khiến kết luận sai.
12. **Tối ưu bằng cách bỏ điều kiện quyền/consistency**: nhanh hơn nhưng sai hợp đồng, không phải tối ưu thành công.

## 13. Bài tập thực hành

**Bối cảnh:** Dịch vụ Java có ba endpoint:

- `/orders/recent` tìm 20 đơn PAID mới nhất cho tenant, dữ liệu MongoDB.
- `/rank/top` trả 20 thành viên đầu theo điểm ngày hiện tại từ Redis ZSET.
- `/feed/events` trả 20 sự kiện mới nhất từ Cassandra theo account/bucket, và một truy vấn Neo4j tìm 20 quan hệ gần đây của người dùng.

Dưới đây là số liệu **giả định phục vụ bài tập**:

| Workload | Bằng chứng | Yêu cầu bạn phân tích |
| --- | --- | --- |
| MongoDB | `nReturned=20`, `docsExamined=600000`, có operator sort | Đề xuất compound index và điều kiện query để giảm scan |
| Redis | `ZRANGE` server nhanh nhưng API thực hiện 80 `HGET` tuần tự, p99 cao | Đề xuất giảm round-trip; nêu tác động của việc lưu summary trong ZSET/cache |
| Cassandra | Query một tháng nhanh, query qua 12 tháng chậm; tombstone tăng do TTL | Phác thảo cursor/merge nhiều bucket và kiểm tra tombstone |
| Neo4j | Index seek tìm 1 User, `Expand` 1.2 triệu rows, cuối cùng `LIMIT 20` | Tìm nguyên nhân fan-out và đề xuất query/data model thay thế |

**Yêu cầu nộp:**

1. Viết giả thuyết ban đầu của từng truy vấn, kèm tiêu chí có thể bác bỏ.
2. Chỉ ra lệnh/công cụ thu bằng chứng và **thứ cần đọc trong kết quả**, không chỉ tên công cụ.
3. Phân biệt kết quả plan/tracing với latency người dùng cuối nhìn thấy.
4. Đề xuất một thay đổi cho mỗi workload và một phép thử kiểm tra thay đổi đó **giữ đúng lọc, sort, pagination và quyền truy cập**.
5. Thiết kế thí nghiệm có tenant nhỏ/lớn, ít nhất hai mức tải đồng thời, cache lạnh/nóng và đo p95/p99.
6. Nêu chi phí phụ của mỗi phương án: index duy trì lúc ghi, Redis memory và invalidation, Cassandra nhiều bảng, Neo4j mô hình quan hệ.
7. Trình bày lúc nào không thể đưa ra kết luận vì thiếu thông số như topology, phân bố dữ liệu hoặc mức consistency.

**Gợi ý:** Đừng đề xuất “thêm index cho tất cả” như một đáp án chung. Dấu hiệu Redis chủ yếu liên quan số round-trip ứng dụng, Cassandra liên quan partition/TTL/tombstone, Neo4j liên quan traversal; mỗi hệ đòi bằng chứng riêng.

## 14. Checklist trước khi chấp nhận tối ưu truy vấn

- [ ] Giả thuyết được viết thành câu có tiêu chí đo, không chỉ “truy vấn sẽ nhanh”.
- [ ] Query shape, filter, sort, projection, page size và tham số đại diện đã được lưu.
- [ ] Đọc đúng công cụ của store: MongoDB explain, Redis command/latency metrics, Cassandra tracing, Neo4j EXPLAIN/PROFILE.
- [ ] Phân biệt plan dự kiến, số liệu thực thi và latency đo từ Java.
- [ ] Đã kiểm tra scans, examined/returned, sort, fan-out, DB hits, tombstones và số round-trip theo khả năng từng hệ.
- [ ] Có test tenant nhỏ/lớn, khóa nóng, thời gian/partition khác nhau, cache nóng/lạnh và trang sâu.
- [ ] Đã đo p95/p99 và error/timeout dưới concurrency thực tế thay vì một lần chạy.
- [ ] Quyết định về index, query hoặc data model tính cả chi phí ghi, memory/storage và vận hành.
- [ ] Phân tích an toàn các thao tác EXPLAIN/PROFILE/tracing có overhead; không chạy tùy tiện truy vấn ghi.
- [ ] Quy tắc phân quyền tenant, tính nhất quán, thứ tự phân trang và kết quả nghiệp vụ vẫn được giữ.
- [ ] Có biên bản trước/sau với phiên bản, topology, cấu hình và bằng chứng có thể kiểm chứng.

**Tiêu chí hoàn thành:** Người thiết kế không dừng ở việc biết câu truy vấn *có index*, mà phải **chứng minh đường đọc thực tế**, **biết hệ thống đã xử lý bao nhiêu dữ liệu để trả kết quả**, **đo latency của Java dưới tải** và **nêu được chi phí cùng giới hạn của phương án cải thiện**. Chỉ khi kết quả đúng và số liệu phù hợp SLO, giả định tối ưu mới được coi là đã kiểm chứng.

