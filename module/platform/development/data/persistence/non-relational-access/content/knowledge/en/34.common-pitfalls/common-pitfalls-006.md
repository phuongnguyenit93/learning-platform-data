# Dùng quét toàn bộ thay cho truy vấn có mô hình và chỉ mục phù hợp

## 1. Bản chất lỗi thường gặp

Một API chỉ cần trả 20 bản ghi nhưng mỗi lần gọi lại đọc hàng triệu đối tượng rồi lọc, sắp xếp và cắt danh sách ở Java. Cách làm này có thể đúng trên dữ liệu thử nghiệm vài trăm bản ghi, nhưng chậm dần theo quy mô, gây tải CPU, mạng và bộ nhớ. Khi nhiều người dùng truy cập đồng thời, một truy vấn đọc thừa còn cạnh tranh tài nguyên với những truy vấn khác.

Đây là lỗi điển hình trong học phần **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS** về truy cập NoSQL từ Java. Với các mô hình document, key-value, wide-column và graph (MongoDB, Redis, Cassandra, Neo4j), lựa chọn truy vấn phụ thuộc vào **mô hình dữ liệu, khóa truy cập, chỉ mục và khả năng điều hướng của engine**. Cùng một yêu cầu nghiệp vụ có thể cần cấu trúc đọc khác nhau trên từng hệ.

Giả sử ứng dụng đặt hàng có API:

```http
GET /tenants/t17/orders?status=PAID&from=2026-11-01&limit=20
```

API cần lấy **20 đơn hàng đã thanh toán gần nhất**, chỉ trong tenant `t17`, từ ngày 01/11/2026 trở đi. Dữ liệu có hàng chục triệu đơn hàng, lượng ghi vẫn tăng mỗi ngày. Một cách triển khai sai phổ biến là:

```text
Đọc tất cả đơn hàng
  → chuyển dữ liệu qua mạng đến Java
  → lọc tenant và trạng thái
  → lọc thời gian
  → sắp xếp giảm dần
  → lấy 20 phần tử đầu
```

Lỗi nằm ở **lượng dữ liệu phải xem xét trước khi tìm được kết quả**, chứ không nằm ở việc câu truy vấn có từ khóa `LIMIT 20` hay không.

Sau bài học, bạn có thể:

1. Phân biệt *full scan*, quét phạm vi có giới hạn, quét chỉ mục và đọc trực tiếp theo khóa.
2. Phát hiện việc lọc/sắp xếp sai vị trí, lựa chọn partition key không phù hợp và truy vấn graph thiếu điểm bắt đầu chọn lọc.
3. Thiết kế cách truy cập đúng cho MongoDB, Redis, Cassandra và Neo4j, kèm ví dụ SQL/CQL/Cypher, Redis command và Java.
4. Đo **read amplification**, độ trễ API, số phần tử đã đọc và tác động lên cluster để chứng minh cải tiến.
5. Nhận biết trường hợp quét dữ liệu là chủ đích, cùng cách giới hạn tài nguyên khi không thể tránh việc quét.

## 2. Nhận diện các kiểu quét tốn kém

| Kiểu truy cập | Điều gì được đọc? | Thường phù hợp khi nào? |
|---|---|---|
Đọc trực tiếp theo khóa | Một hoặc vài đối tượng xác định bằng key/partition key | Tra cứu ID, hồ sơ, trạng thái phiên |
Quét một phạm vi có giới hạn | Các bản ghi cùng partition hoặc khoảng index đáp ứng filter/sort | Trang danh sách, dòng thời gian, lịch sử theo tenant |
Quét chỉ mục rộng | Nhiều khóa chỉ mục rồi mới lọc hoặc lấy document | Predicate kém chọn lọc hoặc index sai thứ tự trường |
Quét toàn bảng/collection/keyspace/nút graph | Phần rất lớn hoặc toàn bộ dữ liệu | Phân tích offline có kiểm soát; thường không phù hợp cho API trực tuyến |
Quét do ứng dụng thực hiện | Java tải nhiều bản ghi từ DB rồi lọc/sort | Thường là dấu hiệu cần chuyển điều kiện vào DB và sửa access path |

**Phân biệt “scan” với “lỗi”:** các engine đều phải quét *một số* phần tử để trả kết quả. Một `IXSCAN` của MongoDB chỉ đi qua đúng khoảng khóa cần tìm là bình thường; `SCAN` của Redis cũng là lệnh hợp lệ cho công việc bảo trì nền. Sai lầm là quét **không được giới hạn phù hợp với yêu cầu trực tuyến**, hoặc bắt từng request lặp lại công việc của cả hệ thống.

### Chi phí và read amplification

Để thấy vấn đề, đặt:

- `N`: số bản ghi/key/nút có thể bị xem xét;
- `k`: số bản ghi thật sự trả về;
- `C`: số request đồng thời;
- `B`: kích thước trung bình của dữ liệu trả qua mạng.

Nếu tải toàn bộ `N` bản ghi về Java rồi mới lọc và lấy `k` phần tử, lượng truyền qua mạng cỡ `N × B` cho **mỗi request**, trong khi kết quả cuối chỉ cần `k × B`. Chẳng hạn `N = 5.000.000`, `k = 20` và `B = 1 KB` thì dữ liệu chuyển có thể ở mức nhiều GB thay vì vài chục KB. Đây chỉ là mô hình định tính, không phải phép dự đoán latency: cache, nén, projection, phân tán dữ liệu và triển khai driver đều ảnh hưởng số liệu thật.

Một chỉ báo hữu ích là:

```text
read_amplification ≈ số đối tượng/khóa được xem xét ÷ max(1, số kết quả)
```

Trong MongoDB, các số `totalKeysExamined` và `totalDocsExamined` từ `explain("executionStats")` giúp quan sát mức khuếch đại, nhưng không phải lúc nào cũng tương đương số bản ghi *duy nhất* được đọc. Với Cassandra, Redis và Neo4j phải dùng loại thống kê tương ứng. Không có một tỷ lệ “tốt” áp dụng cho mọi engine; hãy đối chiếu với mục tiêu độ trễ và nhóm truy vấn thực tế.

### Năm nguyên nhân hay bị bỏ qua

1. **Chỉ số kết quả nhỏ không đồng nghĩa lượng đọc nhỏ:** `LIMIT 20` được áp dụng sau khi DB đã tìm/lọc/sort một tập rất lớn.
2. **Có chỉ mục chưa chắc đã dùng đúng:** thứ tự các trường trong compound index, toán tử, kiểu dữ liệu hoặc tính chọn lọc có thể khiến planner đi đường khác.
3. **Phân trang bằng offset sâu:** `skip(200000)` hoặc `OFFSET 200000` có thể vẫn phải đi qua lượng lớn phần tử trước trang hiện tại.
4. **Đọc rồi lọc tại Java:** `findAll()` hoặc tải mọi node, key/partition và chạy Java Stream làm tăng I/O và bộ nhớ, ngay cả khi code chỉ vài dòng.
5. **Mô hình dữ liệu không khớp truy vấn:** đặc biệt ở Cassandra, việc chọn partition key theo “thực thể đẹp” thay vì access pattern dễ buộc coordinator đọc nhiều partition.

## 3. Bước đầu tiên: đặc tả truy vấn trước khi chọn chỉ mục

Trước khi thêm bất kỳ index nào, mô tả nhu cầu đọc bằng một **bảng truy vấn**:

| Câu hỏi cần trả lời | Ví dụ cho API đơn hàng |
|---|---|
Ai được phép đọc? | Chỉ tenant lấy từ principal đã xác thực |
Lọc bằng trường nào? | `tenantId`, `status`, `createdAt` |
Sắp xếp và giới hạn? | Mới nhất trước, tối đa 20 đơn |
Điểm bắt đầu truy cập? | Một tenant và một trạng thái |
Mức chọn lọc/cỡ dữ liệu? | 10.000–2.000.000 đơn mỗi tenant, trạng thái phân bố không đều |
Phân trang thế nào? | Cursor theo `createdAt` và `orderId` |
Độ mới dữ liệu yêu cầu? | Đơn thanh toán mới phải xuất hiện theo cam kết của dịch vụ |
Mức trễ và thông lượng? | Ví dụ p95 dưới 150 ms, 300 request/giây |

Với MongoDB, có thể xây **compound index** khớp tập điều kiện và thứ tự sort. Với Redis thuần key-value, có thể thiết kế **khóa truy cập trực tiếp hoặc Sorted Set phụ trợ**; nếu có Redis Search, dùng chỉ mục tìm kiếm. Với Cassandra, phải xét **partition key + clustering key** hoặc một bảng chuyên biệt cho truy vấn. Với Neo4j, cần xác định **nút bắt đầu chọn lọc** và cách mở rộng quan hệ.

Sơ đồ chẩn đoán:

```mermaid
flowchart TD
    A["API cần truy vấn tập kết quả nhỏ"] --> B{"Có key hoặc partition key chính xác?"}
    B -- "Có" --> C["Đọc theo key / partition và khoảng đã giới hạn"]
    B -- "Không" --> D{"Engine có index phù hợp với điều kiện/sort?"}
    D -- "Có" --> E["Dùng index, kiểm tra plan và lượng đọc"]
    D -- "Không" --> F["Thiết kế index / read model / key phụ trợ"]
    C --> G["Đo kết quả thực tế, latency và chi phí ghi"]
    E --> G
    F --> H["Backfill, duy trì đồng bộ và triển khai từng bước"]
    H --> G
    G --> I{"Đáp ứng tính đúng đắn và SLO?"}
    I -- "Có" --> J["Đưa vào vận hành và theo dõi"]
    I -- "Không" --> A
```

Không có “chỉ mục vạn năng”: thêm index tốn dung lượng và làm write path phải cập nhật thêm cấu trúc. Mục tiêu là **đường truy cập hiệu quả nhất cho các truy vấn cần phục vụ**, có tính cả chi phí ghi và thay đổi mô hình dữ liệu.

## 4. MongoDB: tránh COLLSCAN và đọc rộng rồi lọc tại Java

### 4.1. Phản ví dụ

Collection `orders` có các field `tenantId`, `status`, `createdAt`, `orderId`. Một truy vấn rộng:

```javascript
// Không phù hợp cho request trực tuyến trên collection lớn.
const all = db.orders.find({}).toArray();
const page = all
  .filter(o => o.tenantId === "t17" && o.status === "PAID")
  .sort((a, b) => b.createdAt - a.createdAt)
  .slice(0, 20);
```

Ngay cả việc đẩy filter xuống DB nhưng thiếu chỉ mục vẫn có thể phải quét collection:

```javascript
db.orders.find({
  tenantId: "t17",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20)
  .explain("executionStats");
```

Kiểm tra `winningPlan` và các stage có `COLLSCAN`, `IXSCAN`, `FETCH`, `SORT`; đọc `nReturned`, `totalDocsExamined`, `totalKeysExamined`, `executionTimeMillis`. Cấu trúc explain có thể khác giữa các engine/phiên bản. Nếu phải xem hàng triệu document để trả 20 kết quả, cần kiểm tra access path.

### 4.2. Chỉ mục ghép theo filter và sort

Với điều kiện bằng trên tenant/trạng thái và sort theo thời gian, một ứng viên hợp lý:

```javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "orders_tenant_status_created_id" }
);

db.orders.find({
  tenantId: "t17",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") }
}).sort({ createdAt: -1, _id: -1 }).limit(20)
  .explain("executionStats");
```

Hai trường lọc bằng đứng trước, tiếp theo là thời gian/sort. Đây là một ứng dụng của nguyên tắc **Equality – Sort – Range (ESR)** để *đề xuất* index, sau đó phải xác minh với `explain` và dữ liệu thật. Nếu `createdAt` vừa là range vừa là sort, optimizer có thể khai thác index cho cả hai tùy query. Field `_id` tạo thứ tự ổn định khi các đơn cùng timestamp.

Đừng nghĩ chỉ cần có index đơn trên `status` là đủ: trạng thái `PAID` có thể xuất hiện ở phần lớn đơn, khiến index quét rộng. Tương tự, thêm index cho mọi field mà không xét tổ hợp predicate/sort sẽ tăng chi phí ghi và dung lượng mà chưa chắc cải thiện truy vấn.

### 4.3. Đẩy việc lọc, sort và giới hạn xuống MongoDB từ Java

Ví dụ với MongoDB synchronous Java driver; biến `orders` được lấy từ database ở tầng repository:

```java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;

public final class OrderReader {
    public List<Document> latestPaid(
            MongoCollection<Document> orders,
            String tenantId,
            Instant fromInclusive) {
        Bson predicate = Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("status", "PAID"),
            Filters.gte("createdAt", Date.from(fromInclusive))
        );

        return orders.find(predicate)
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.descending("_id")
            ))
            .limit(20)
            .into(new ArrayList<>());
    }
}
```

Ứng dụng chỉ nhận tối đa 20 document; điều đó **chưa tự đảm bảo** database chỉ đọc ít document, nên vẫn cần đo `explain`. Trong môi trường nhiều tenant, giá trị `tenantId` phải đến từ ngữ cảnh ủy quyền tin cậy; không được chỉ dựa vào query string người dùng truyền vào.

### 4.4. Phân trang sâu: ưu tiên cursor/keyset khi phù hợp

`skip(200000).limit(20)` vẫn có thể tốn công duyệt qua nhiều index entry. Khi người dùng duyệt tuần tự, lưu khóa phân trang cuối:

```javascript
// Cursor lấy từ phần tử cuối của trang trước: createdAt và _id.
db.orders.find({
  tenantId: "t17",
  status: "PAID",
  createdAt: { $gte: ISODate("2026-11-01T00:00:00Z") },
  $or: [
    { createdAt: { $lt: lastCreatedAt } },
    { createdAt: lastCreatedAt, _id: { $lt: lastId } }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
```

Đây là minh họa keyset với thứ tự giảm dần và timestamp có thể trùng. Cursor cần được kiểm tra/đóng gói an toàn, mang đủ điều kiện truy vấn và xử lý trạng thái dữ liệu mới ghi/xóa giữa các trang. Với kế hoạch có `$or`, optimizer có thể chọn cách thực thi khác, vì vậy vẫn phải đo plan; không mặc định keyset loại bỏ mọi chi phí.

### 4.5. Các trường hợp chỉ mục không giải quyết được ngay

- Query `$regex` không có prefix có thể không tận dụng tốt B-tree index; truy vấn full-text nên cân nhắc chỉ mục/tính năng tìm kiếm phù hợp.
- Toán tử phủ định hoặc predicate chọn lọc thấp có thể khiến index scan gần bằng quét lớn.
- `$lookup`, aggregation và sort trên trường tính toán có thể cần điều chỉnh pipeline hoặc precompute/read model.
- Nếu query cần nhiều trường nhưng chỉ lấy một vài trường để hiển thị, dùng projection hợp lý; tránh tải toàn document không cần thiết.
- Trong collection nhỏ hoặc khi cần đọc phần lớn document, planner chọn `COLLSCAN` có thể là lựa chọn đúng.

## 5. Redis: SCAN là công cụ duyệt key, không phải truy vấn danh sách mỗi request

### 5.1. Phân biệt KEYS, SCAN và mô hình truy cập theo key

Redis thường được dùng bằng khóa trực tiếp: `GET`, `MGET`, `HGET`, `HGETALL`... Thiết kế key là một phần quan trọng của mô hình dữ liệu.

Phản ví dụ: API tìm 20 đơn hàng của tenant bằng:

```text
KEYS order:*
# Hoặc SCAN 0 MATCH order:* lặp tới khi cursor = 0,
# rồi HGETALL từng key, lọc status, sort tại Java.
```

`KEYS` duyệt toàn bộ không gian key trong một lệnh và có thể chặn Redis lâu khi keyspace lớn. `SCAN` duyệt tăng dần, mỗi lần gọi thường nhẹ hơn, nhưng **một vòng duyệt hoàn chỉnh vẫn có độ phức tạp tổng thể O(N)** theo số phần tử. `MATCH` lọc kết quả trả về, không biến `SCAN` thành secondary index; `COUNT` là gợi ý lượng công việc, không phải cam kết số key trả mỗi lần. Khi keyspace thay đổi, một vòng `SCAN` có thể trả trùng hoặc không phản ánh một snapshot đồng nhất.

Vì vậy, không nên dùng `KEYS` hoặc vòng `SCAN` toàn bộ trong tuyến API cần kết quả có điều kiện và phân trang ổn định. `SCAN` vẫn hữu ích cho job bảo trì, kiểm kê, migration và backfill có checkpoint, giới hạn tốc độ và xử lý idempotent.

### 5.2. Thiết kế key phụ trợ bằng Sorted Set

Với use case truy xuất đơn mới nhất theo tenant/trạng thái, có thể lưu:

```text
HSET order:{t17}:1001 tenantId t17 status PAID createdAt 1793577600
ZADD orders:{t17}:PAID:by_created 1793577600 order:{t17}:1001

# Trả 20 key đơn hàng theo thời gian giảm dần.
ZRANGE orders:{t17}:PAID:by_created +inf -inf BYSCORE REV LIMIT 0 20
```

Tập có thứ tự lưu `score = epoch seconds/milliseconds` và `member = order key`. API lấy tối đa 20 member, sau đó dùng pipeline/batch đọc thông tin tương ứng. Các key có cùng `{t17}` hash tag sẽ nằm cùng hash slot trong Redis Cluster, hữu ích khi thao tác nhiều key cần cùng slot. Cần xác nhận quy ước key và semantics cluster trước khi dùng transaction/script.

Khi đơn chuyển từ `PENDING` sang `PAID` hoặc bị hủy/xóa, write path phải cập nhật Hash **và** Sorted Set phù hợp. Nếu cập nhật hai cấu trúc thiếu cơ chế nhất quán, index phụ trợ có thể chứa key đã xóa hoặc bỏ sót đơn mới. Thiết kế cơ chế cập nhật cùng slot/transaction hoặc luồng sự kiện, reconciliation, TTL và backfill tùy yêu cầu nhất quán. Đừng đánh đổi full scan bằng kết quả truy vấn sai.

Đối với nghiệp vụ có nhiều điều kiện động (tenant + trạng thái + số tiền + từ khóa), duy trì một Sorted Set cho mọi tổ hợp có thể quá đắt. Khi đó cân nhắc **Redis Search/Query Engine**, một read model khác hoặc chọn hệ truy vấn phù hợp.

### 5.3. Khi có Redis Search

Ví dụ trên các key Hash với prefix `order:` và chỉ mục Search đã được hỗ trợ trong deployment:

```text
FT.CREATE idx:orders ON HASH PREFIX 1 order: SCHEMA tenantId TAG status TAG createdAt NUMERIC SORTABLE

FT.SEARCH idx:orders "@tenantId:{t17} @status:{PAID} @createdAt:[1793491200 +inf]" SORTBY createdAt DESC LIMIT 0 20
```

Các field phải tồn tại với đúng kiểu và đúng đơn vị thời gian; `TAG` phục vụ so khớp giá trị phân loại, `NUMERIC` phục vụ lọc khoảng, `SORTABLE` hỗ trợ sắp xếp. Truy vấn nhiều kết quả hoặc sort phức tạp vẫn có thể tốn công, nên dùng `FT.PROFILE`, `FT.INFO` và metrics độ trễ để kiểm chứng.

Redis Search là tính năng của các cấu hình/phiên bản Redis có Query Engine; **Redis key-value thuần không tự có `FT.SEARCH`**. Việc tạo index trên dữ liệu đã có cần theo dõi backfill, dung lượng bộ nhớ và cập nhật key trong quá trình build.

## 6. Cassandra: mô hình bảng phải đi từ truy vấn

### 6.1. Vì sao ALLOW FILTERING thường là tín hiệu cần xem lại mô hình?

Cassandra phân phối dữ liệu theo **partition key**. Khi truy vấn biết chính xác partition, coordinator có thể định tuyến tới các replica có liên quan. Ngược lại, cố truy vấn một field ngoài khóa mà không có index/read model thích hợp có thể phải kiểm tra rất nhiều partition.

Ví dụ thiết kế sơ sài:

```sql
CREATE TABLE shop.orders (
    order_id uuid PRIMARY KEY,
    tenant_id text,
    status text,
    created_at timestamp,
    amount decimal
);

-- Truy vấn kiểu này thường không được phép hoặc cần quét rộng.
SELECT order_id, created_at, amount
FROM shop.orders
WHERE tenant_id = 't17' AND status = 'PAID'
ALLOW FILTERING;
```

`ALLOW FILTERING` cho phép Cassandra thực hiện truy vấn có nguy cơ phải quét/lọc nhiều dữ liệu; nó **không tạo đường truy cập nhanh**. Với bảng lớn, latency có thể tăng khó đoán. Không nên “chữa” lỗi thiết kế bằng cách thêm `ALLOW FILTERING` rồi dùng `LIMIT 20`, vì giới hạn số kết quả không bảo đảm lượng dữ liệu phải quét nhỏ.

Điều cần sửa thường là **mô hình bảng dựa trên access pattern**, không chỉ thêm một câu lệnh index.

### 6.2. Read model theo tenant, status và tháng

Để phục vụ danh sách đơn thanh toán gần nhất theo tenant, xây bảng đọc:

```sql
CREATE TABLE shop.orders_by_tenant_status_month (
    tenant_id text,
    status text,
    bucket_month text,
    created_at timestamp,
    order_id uuid,
    amount decimal,
    PRIMARY KEY ((tenant_id, status, bucket_month), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);

SELECT order_id, created_at, amount
FROM shop.orders_by_tenant_status_month
WHERE tenant_id = 't17'
  AND status = 'PAID'
  AND bucket_month = '2026-11'
  AND created_at >= '2026-11-01T00:00:00Z'
LIMIT 20;
```

Tổ hợp `(tenant_id, status, bucket_month)` là partition key; `created_at` và `order_id` là clustering columns, giúp đọc theo thứ tự thời gian trong partition. Nếu cần nhiều tháng, Java đọc lần lượt các bucket liên quan hoặc hợp nhất kết quả có giới hạn theo yêu cầu, tính đến tình huống tháng hiện tại ít đơn. Phải chọn độ rộng bucket theo mức ghi/kích thước partition: tenant rất lớn có thể cần bucket theo ngày; tenant nhỏ có thể dùng tháng.

Read model này không tự đồng bộ với bảng `orders`. Write path cần duy trì thêm dữ liệu theo nghiệp vụ: tạo đơn, chuyển trạng thái, xóa/hết hạn, retry và cập nhật timestamp. Thay đổi trạng thái có thể cần xóa dòng ở partition cũ rồi ghi dòng ở partition mới; thiết kế tính nhất quán và job đối soát theo yêu cầu của hệ thống. **Không suy diễn rằng ghi nhiều partition là một giao dịch nguyên tử giống RDBMS.**

### 6.3. Khi nào cân nhắc SAI?

Với Apache Cassandra 5.0, **Storage-Attached Indexing (SAI)** hỗ trợ lọc theo các cột ngoài khóa chính và có thể giảm nhu cầu tạo nhiều bảng riêng cho các truy vấn tìm kiếm động. Nhưng SAI vẫn là cơ chế lập chỉ mục và lọc phân tán; nó không thay thế thiết kế partition/clustering cho mọi nhu cầu truy vấn có thứ tự, giới hạn và độ trễ chặt.

Nên phân biệt:

| Nhu cầu | Cách thường nên thử trước |
|---|---|
Tra cứu chính xác theo order ID | Bảng theo `order_id` (partition key) |
Liệt kê 20 đơn mới nhất theo tenant/status | Bảng theo truy vấn với partition + clustering như ví dụ |
Lọc linh hoạt nhiều thuộc tính, không yêu cầu sort phức tạp | Đánh giá SAI trên phiên bản hỗ trợ và đo tải thật |
Tổng hợp toàn hệ thống theo ngày/quý | Luồng sự kiện, bảng tổng hợp hoặc pipeline phân tích |

Trong Cassandra, tránh partition cực lớn, một partition nóng cho mọi tenant và truy vấn `IN` không giới hạn qua nhiều partition. Đánh giá với tracing, driver latency, tombstone warnings, số partition/SSTable được đọc, coordinator load và cỡ dữ liệu theo tenant. Một query nhanh khi thử trên một partition nhỏ chưa đủ chứng minh khả năng vận hành.

## 7. Neo4j: tránh quét toàn đồ thị hoặc mở rộng quan hệ quá rộng

### 7.1. Điểm bắt đầu truy vấn quan trọng hơn số dòng RETURN

Cypher cho phép diễn đạt pattern graph rất ngắn, nhưng pattern không có điểm xuất phát chọn lọc có thể bắt đầu từ `AllNodesScan`, `NodeByLabelScan` hoặc mở rộng quan hệ trên số lượng node khổng lồ.

Ví dụ:

```cypher
// Có nguy cơ quét nhiều Order nếu thiếu index/điểm khởi đầu chọn lọc.
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'PAID'
  AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt DESC
LIMIT 20;
```

Đối với nút `Order` rất lớn, cân nhắc range index:

```cypher
CREATE RANGE INDEX order_tenant_status_created IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.status, o.createdAt);

SHOW INDEXES YIELD name, state
WHERE name = 'order_tenant_status_created'
RETURN name, state;

PROFILE
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = 'PAID'
  AND o.createdAt >= $from
RETURN o
ORDER BY o.createdAt DESC
LIMIT 20;
```

Chờ index ở trạng thái `ONLINE`, rồi kiểm tra query plan: `NodeIndexSeek`/`NodeIndexScan`, `NodeByLabelScan`, `Rows`, `DB Hits`, sort và các bước `Expand`. Planner không bị buộc phải dùng index vừa tạo: trên tập dữ liệu nhỏ, quét label có thể rẻ hơn; với query nhiều điều kiện, chỉ mục khác có thể hiệu quả hơn.

**Lưu ý:** `PROFILE` thực thi câu truy vấn thật (và cả lệnh ghi nếu áp dụng cho lệnh ghi). Với câu đọc ở ví dụ trên thì không sửa dữ liệu, nhưng profiling có chi phí đo đạc; nên thực hiện có kiểm soát.

### 7.2. Neo4j không chỉ là index trên thuộc tính

Với truy vấn tìm các đơn của một khách hàng:

```cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
RETURN o
ORDER BY o.createdAt DESC
LIMIT 20;
```

Index trên `Customer(id)` giúp tìm nút bắt đầu, nhưng nếu một khách hàng có hàng triệu cạnh `PLACED`, query vẫn có thể mở rộng quá nhiều quan hệ rồi mới sort. Cần đánh giá số quan hệ mỗi nút, lọc trạng thái, hướng cạnh, loại quan hệ, cấu trúc theo thời gian và cách duyệt. Đôi khi nên chọn `Order` làm điểm xuất phát theo chỉ mục lọc mạnh hơn, sau đó kiểm tra liên kết; đôi khi read model/quan hệ chia theo bucket thích hợp hơn.

Tránh các pattern quá tổng quát như `MATCH (n)` hoặc path biến độ dài không có giới hạn khi dùng trong API. Đặt label/type rõ ràng, tham số hóa predicate và giới hạn độ dài path theo nghiệp vụ. Không phải mọi thao tác duyệt graph đều tối ưu được bằng một property index.

## 8. So sánh quyết định đúng theo công nghệ

| Nền tảng | Dấu hiệu quét không phù hợp | Đường sửa thường hiệu quả | Công cụ xác minh |
|---|---|---|---|
MongoDB | `COLLSCAN`, nhiều `DocsExamined`, sort lớn, fetch rộng | Compound/partial index, filter + projection tại DB, keyset | `explain("executionStats")`, profiler, API metrics |
Redis | `KEYS`/vòng `SCAN` toàn keyspace theo từng request | Key trực tiếp, Set/Sorted Set phụ trợ, Redis Search nếu có | `SLOWLOG`, latency metrics, `FT.PROFILE` |
Apache Cassandra | `ALLOW FILTERING`, nhiều partition, tombstone/read amplification | Partition + clustering theo truy vấn, read model, SAI nếu phù hợp | Tracing, driver metrics, `nodetool`/JMX theo bản triển khai |
Neo4j | `AllNodesScan`/`NodeByLabelScan` lớn, `Expand` quá rộng, DB hits cao | Neo4j index, anchor chọn lọc, giới hạn traversal, thay pattern | `EXPLAIN`, `PROFILE`, metrics |

**Điểm giống nhau:** cần đo đường đọc trên dữ liệu đại diện và từ API Java; không chỉ dựa vào tên lệnh “query có index” hoặc “request trả ít bản ghi”.

## 9. Thiết kế Java: tránh biến truy vấn thành xử lý toàn bộ trong bộ nhớ

### Phản ví dụ phổ biến

```java
// Không khuyến nghị: giả sử repository trả toàn bộ dữ liệu mỗi request.
List<Order> all = repository.findAll();
return all.stream()
    .filter(o -> tenantId.equals(o.tenantId()))
    .filter(o -> "PAID".equals(o.status()))
    .filter(o -> !o.createdAt().isBefore(from))
    .sorted(Comparator.comparing(Order::createdAt).reversed())
    .limit(20)
    .toList();
```

Kết quả logic có thể đúng trên một snapshot, nhưng ứng dụng đã trả tiền cho việc tải, deserialize, giữ trong heap, lọc và sort cả tập. `Stream` không làm dữ liệu được lọc ở database. Nếu driver stream/lazy-load, quét toàn bộ vẫn tiêu tốn request, network và thời gian đọc.

### Một giao diện repository đúng ý nghĩa truy vấn

```java
public interface OrderReader {
    // tenantId lấy từ ngữ cảnh ủy quyền, không nhận tự do từ client.
    Page<OrderSummary> findPaidOrders(
        String tenantId,
        Instant from,
        String pageCursor,
        int pageSize
    );
}
```

Ở lớp triển khai cho từng DB:

- **MongoDB:** lọc/sort/limit ở server qua driver, index ghép đúng access pattern.
- **Redis:** đọc `ZRANGE`/`FT.SEARCH` có điều kiện, rồi batch lấy thông tin cho những ID cần thiết.
- **Cassandra:** prepared statement có partition key rõ ràng, page size phù hợp và kiểm soát số bucket/partition mà một request được phép đọc.
- **Neo4j:** tham số Cypher, xác định anchor/label/type và theo dõi plan; không trả toàn bộ node để Java chọn 20 nút.

Trong API, chặn `pageSize` vượt ngưỡng hợp lệ (ví dụ 1–100), có query timeout, pool phù hợp, giới hạn số lượng truy vấn phụ (tránh N+1), và log tên loại truy vấn/tenant category thay vì dữ liệu nhạy cảm. **Timeout, cache và tăng số thread chỉ giảm hoặc che triệu chứng; chúng không sửa access path sai.**

## 10. Chứng minh cải tiến: đo cả đúng đắn lẫn tải hệ thống

Một bản sửa chỉ đạt yêu cầu khi cùng điều kiện nghiệp vụ trả kết quả đúng, đọc ít dữ liệu hơn và duy trì SLO khi tăng quy mô.

| Chỉ số/kiểm thử | Trước sửa | Sau sửa mong muốn |
|---|---|---|
Kết quả theo tenant/status/time | Có thể lọc tại Java | Cùng tập ID và thứ tự, không lộ dữ liệu tenant khác |
Số record/key/node/partition bị xem xét | Tăng gần theo kích thước toàn hệ | Tăng theo phạm vi được chọn, giới hạn bởi access path |
Độ trễ p50/p95/p99 tại API | Tăng khi dữ liệu lớn hoặc nhiều request | Trong SLO với dữ liệu đại diện và tải đồng thời |
Tải mạng, heap, GC Java | Tải cả dữ liệu thừa | Truyền DTO/fields và số bản ghi cần thiết |
Ảnh hưởng đọc/ghi của DB | I/O/cpu cao, tranh chấp | Read giảm nhưng có tính chi phí duy trì index |
Tính nhất quán read model | Không có hoặc tự lọc nguồn gốc | Có cơ chế duy trì và đối soát dữ liệu phụ trợ |

Một kịch bản benchmark có thể dùng:

1. Chuẩn bị dữ liệu với ít nhất ba dạng tenant: rất ít đơn, trung bình, lớn bất thường; giữ phân bố status/time gần thực tế.
2. Đo baseline bằng dữ liệu đủ lớn, có cả cache nóng và lạnh, cùng số lượng request đồng thời đại diện.
3. Chụp query plan, lượng read, độ trễ, lỗi, CPU/IOPS, network và GC khi chạy từng biến thể truy vấn.
4. Xây index/read model theo lộ trình migration riêng; đợi backfill và trạng thái sẵn sàng rồi kiểm tra tập kết quả.
5. Rollout canary, đối chiếu phân vị latency và mức sử dụng tài nguyên, kể cả **write latency** sau khi thêm index.
6. Kiểm tra dữ liệu mới ghi, cập nhật trạng thái, xóa, phân trang, điều kiện thời gian, kết quả trùng timestamp và retry.

Chú ý yếu tố nhiễu: so sánh latency giữa hai tenant có số đơn rất khác nhau, chỉ dùng tập dữ liệu nhỏ, hoặc nhìn một lần `explain` thay cho p95 của toàn API đều có thể đưa ra kết luận sai. Cache làm một full scan đôi khi nhanh tạm thời; nó không bảo đảm ổn định khi dữ liệu tăng.

### Khi nào full scan là lựa chọn chủ đích?

Không phải mọi quét toàn bộ đều phải thay bằng index:

- Job offline kiểm kê, chuyển dữ liệu, xây lại read model hoặc xuất dữ liệu đầy đủ.
- Phân tích batch/warehouse cần đọc phần lớn tập dữ liệu.
- Dataset nhỏ, truy vấn chạy hiếm và đo thực tế cho thấy quét rẻ hơn duy trì chỉ mục.
- Quét một tập con đã được cô lập và giới hạn rõ ràng, ví dụ một partition nhỏ.

Với trường hợp hợp lệ, cần tách khỏi tuyến API nhạy độ trễ; dùng pagination/cursor, checkpoint, backpressure, giới hạn tốc độ, idempotency và theo dõi tải. Đối với Redis `SCAN`, chấp nhận khả năng lặp key hoặc dữ liệu thay đổi giữa các trang. Với database phân tán, chọn kế hoạch phân vùng/quét có giới hạn thay vì đưa mọi đối tượng qua cùng một request.

## 11. Tình huống thực hành

Một dịch vụ Java lưu lịch sử thanh toán trong MongoDB và dùng Redis làm cache. Mỗi request `GET /tenants/{tenantId}/payments?status=SUCCEEDED&limit=20` được triển khai bằng `SCAN MATCH payment:*`, lấy Hash tương ứng, lọc tại Java và sắp xếp. Để dự phòng, code còn có nhánh MongoDB `find({}).toArray()` khi Redis lỗi.

Hệ thống có 8 triệu thanh toán và tăng thêm 100.000 thanh toán/ngày. API p95 từ 80 ms tăng lên 2 giây, Redis CPU tăng, heap Java nhiều lần full GC. Nhóm đề xuất tăng RAM Java, tăng `SCAN COUNT`, đồng thời thêm `LIMIT 20` vào kết quả MongoDB.

**Yêu cầu:**

1. Chỉ ra ít nhất ba nguyên nhân khiến hướng tiếp cận hiện tại không thể mở rộng.
2. Đề xuất một đường truy cập cho MongoDB và một đường cho Redis, nêu index/key phụ trợ cần có.
3. Đề xuất cách bảo đảm Redis phản ánh những thanh toán mới hoặc chuyển trạng thái.
4. Nêu các metrics và trường hợp dữ liệu cần kiểm thử.
5. Khi nào có thể giữ một job dùng `SCAN` mà không biến nó thành lỗi vận hành?

**Gợi ý hướng giải:**

- `SCAN COUNT` chỉ là gợi ý lượng công việc mỗi vòng, không biến quét keyspace thành truy vấn theo status; tăng heap không ngăn scan của hàng triệu key.
- Tại MongoDB, chuyển filter/sort/limit xuống DB, thử index ghép như `{ tenantId: 1, status: 1, createdAt: -1, _id: -1 }`, kiểm tra `explain` với tenant lớn.
- Tại Redis, dùng sorted set theo tenant/status/thời gian hoặc Redis Search nếu yêu cầu lọc động; cần xử lý cập nhật/xóa đúng cấu trúc phụ trợ, có backfill và reconciliation.
- Đo kết quả theo tenant, độ trễ p95/p99, tài nguyên Redis/MongoDB, số phần tử đọc, network, heap, GC, tốc độ ghi và lượng dữ liệu phát sinh đồng thời.
- Giữ `SCAN` cho job nền có checkpoint, phân lô, giới hạn tốc độ và khả năng chạy lại an toàn; không đặt vòng quét đầy đủ trong request.

## 12. Checklist trước khi đưa truy vấn mới vào production

- [ ] Truy vấn nghiệp vụ đã được diễn đạt rõ theo khóa lọc, thứ tự, giới hạn, độ mới dữ liệu và phân quyền.
- [ ] Đã xem access path/plan thực tế bằng công cụ của engine và đo số dữ liệu bị xem xét.
- [ ] Bỏ việc lọc hoặc sort toàn bộ trong Java nếu engine/read model có thể xử lý hiệu quả hơn.
- [ ] Index, partition key, Redis structure hoặc Neo4j anchor khớp **mẫu truy vấn thực tế**.
- [ ] Có cursor/keyset hoặc phân trang thích hợp; kiểm tra trường hợp sort trùng giá trị và dữ liệu đổi giữa trang.
- [ ] Read model/index phụ trợ có cơ chế cập nhật, backfill, kiểm tra đồng bộ và xử lý lỗi.
- [ ] Đã đo tải đọc **và** ghi, p95/p99, timeout, GC, CPU/I/O, bộ nhớ và chi phí dung lượng.
- [ ] Thay đổi được phát hành có kiểm soát; có tiêu chí dừng, giữ đường lui trước khi bỏ cấu trúc cũ.

Điều cần ghi nhớ: **đọc ít kết quả không đồng nghĩa đọc ít dữ liệu**. Truy vấn tốt bắt đầu từ mô hình truy cập theo nhu cầu, sử dụng index/khóa/partition/điểm bắt đầu đồ thị đúng và được chứng minh bằng số liệu trên dữ liệu đại diện.

## Tài liệu tham khảo

1. MongoDB, [Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/) — `COLLSCAN`, `IXSCAN`, `totalDocsExamined` và `totalKeysExamined`.
2. Redis, [SCAN command](https://redis.io/docs/latest/commands/scan/) — độ phức tạp của vòng duyệt, ý nghĩa `COUNT` và giới hạn bảo đảm kết quả.
3. Redis, [FT.SEARCH](https://redis.io/docs/latest/commands/ft.search/) — cú pháp và chi phí truy vấn tìm kiếm.
4. Apache Cassandra, [Introduction to Data Modeling](https://cassandra.apache.org/doc/stable/cassandra/developing/data-modeling/intro.html) — thiết kế bảng theo truy vấn và partition key.
5. Apache Cassandra, [Data Manipulation — ALLOW FILTERING](https://cassandra.apache.org/doc/stable/cassandra/developing/cql/dml.html) và [Indexing Concepts](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/indexing-concepts.html) — hệ quả quét partition và vai trò SAI.
6. Neo4j, [Understanding query plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/) — `EXPLAIN`/`PROFILE`, index seek và label scan.

Các ví dụ là minh họa về **mô hình truy cập**, cần đối chiếu phiên bản engine/driver, kiểu dữ liệu, phương án phân quyền, kích thước partition và hành vi đồng bộ của hệ thống thật trước khi dùng trong production.
