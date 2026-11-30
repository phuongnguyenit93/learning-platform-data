# Thiết kế bảng theo mẫu truy cập thay vì kỳ vọng phép nối tùy ý

Một ứng dụng Java lưu đơn hàng, khách hàng và dòng hàng. Nếu quen mô hình quan hệ, người học có thể tạo ba bảng `customers`, `orders`, `order_items` theo dạng chuẩn hóa rồi kỳ vọng thực hiện `JOIN` để trả danh sách 20 đơn gần nhất của một khách, lọc trạng thái và sắp xếp theo thời gian. Với Apache Cassandra, cách tiếp cận đó thường dẫn tới truy vấn không được hỗ trợ hoặc quét dữ liệu rất tốn kém: **Cassandra được tối ưu cho những đường đọc biết trước partition key, không phải phép nối tùy ý lúc chạy**.

Bài học thuộc chương **Cassandra căn bản** của module `DATA_PERSISTENCE_NON_RELATIONAL_ACCESS`. Module khảo sát cách ứng dụng Java truy cập document, key–value, wide-column và graph qua MongoDB, Redis, Cassandra và Neo4j, cùng việc chọn driver, mô hình đọc/ghi, chỉ mục, nhất quán, giao dịch, mở rộng và xử lý lỗi. Trong bài này, trọng tâm là phương pháp **query-first data modeling**: từ các truy vấn nghiệp vụ thiết kế bảng, partition key, clustering columns, độ lớn partition và chiến lược cập nhật các bản chiếu dữ liệu; không cố mô phỏng một cơ sở dữ liệu quan hệ đầy đủ bằng Cassandra.

Sau bài học, người học có thể:

- Giải thích vì sao Cassandra tổ chức dữ liệu theo **partition** và **clustering order**, khác với tư duy “lưu một bản chuẩn hóa rồi JOIN khi cần”.
- Liệt kê các câu hỏi API trước khi tạo bảng; chọn khóa và mô hình **table-per-query** có kiểm soát.
- Viết CQL cho truy vấn theo ID, danh sách đơn theo khách và tháng, lịch sử sự kiện của một đơn, cùng các truy vấn phân trang hợp lệ.
- Nhận diện partition quá lớn, hot partition, truy vấn quét, `ALLOW FILTERING`, index và sự khác nhau giữa truy vấn trong partition với truy vấn xuyên partition.
- Thiết kế denormalization với event ID, version, idempotency, consistency level và đối soát khi nhiều bảng không thể cập nhật như một transaction SQL tổng quát.
- Dùng Java Driver 4.x với prepared statements, bound values, paging và consistency level, đồng thời kiểm chứng mô hình bằng dữ liệu/tải đại diện.

## 1. Đổi câu hỏi: từ “bảng chứa thực thể gì?” sang “API đọc theo khóa nào?”

Trong cơ sở dữ liệu quan hệ, sơ đồ thường tách thực thể và quan hệ, sau đó nối bằng khóa ngoại tại thời điểm truy vấn. Cassandra ưu tiên đường đọc hiệu quả khi **biết trước khóa partition cần tìm**; vì vậy, hãy bắt đầu từ API:

| API hoặc nghiệp vụ | Input thực sự biết khi truy vấn | Dữ liệu phải trả | Trật tự/giới hạn |
| --- | --- | --- | --- |
| `GET /orders/{id}` | `tenantId` và `orderId` | Chi tiết đơn | Một đơn |
| `GET /customers/{id}/orders?month=...` | `tenantId`, `customerId`, tháng | Danh sách đơn | Mới nhất, trang 20 |
| `GET /orders/{id}/events` | `tenantId`, `orderId` | Lịch sử sự kiện | Mới nhất trước, trang 50 |
| `GET /tenant/orders?status=PAID&day=...` | Tenant, status, ngày | Danh sách đơn theo trạng thái | Phân trang; có thể nhiều shard |
| `GET /products/{sku}` | Tenant và SKU | Mô tả sản phẩm | Một sản phẩm |
| `GET /search?q=...` | Chuỗi từ khóa không có partition key | Tìm theo nội dung toàn kho | Thường cần mô hình/chỉ mục hoặc công cụ tìm kiếm riêng |

Nếu một API đòi hỏi “cho phép lọc và sắp xếp theo mọi cột do người dùng chọn”, đó không phải workload tự nhiên cho mô hình Cassandra thuần túy. Có thể cần **thay hợp đồng API**, bổ sung bảng truy cập chuyên dụng hoặc chọn cơ sở dữ liệu/công cụ khác, thay vì mặc định viết một truy vấn `SELECT ... WHERE anything ORDER BY anything`.

### Tư duy query-first theo năm bước

1. **Viết truy vấn bằng ngôn ngữ nghiệp vụ**: biết tham số nào khi đọc, cần bao nhiêu dòng, sắp xếp thế nào.
2. **Định nghĩa partition**: tập hàng nào thường được đọc cùng nhau và nên nằm trên cùng đường truy cập?
3. **Định nghĩa clustering**: thứ tự các hàng trong partition và khả năng truy vấn theo khoảng.
4. **Định nghĩa kích thước/tăng trưởng**: partition có thể lớn đến đâu, có tạo hotspot không?
5. **Chấp nhận có chủ đích sự trùng lặp dữ liệu**: một thực thể có thể xuất hiện trong nhiều bảng phục vụ các API khác nhau.

Cassandra **không cấm** có một bảng thực thể theo ID. Nhưng bảng `orders_by_id` không nhất thiết đáp ứng truy vấn “20 đơn gần nhất của khách hàng” chỉ vì nó chứa `customer_id` và `created_at`. Nếu các trường đó không phù hợp với khóa truy cập, query sẽ đòi công việc phân tán đáng kể hoặc bị từ chối.

## 2. Partition key và clustering columns quyết định hình dạng truy vấn

Trong CQL, `PRIMARY KEY` có hai lớp khái niệm:

- **Partition key** quyết định token/phân phối dữ liệu giữa các node và nhóm các hàng nằm trong một partition logic.
- **Clustering columns** xác định thứ tự và định danh các hàng **bên trong** partition; chúng hỗ trợ duyệt và lọc theo tiền tố/phạm vi phù hợp.

Ví dụ:

```sql
CREATE TABLE orders_by_customer_month (
    tenant_id text,
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_minor bigint,
    currency text,
    PRIMARY KEY (
        (tenant_id, customer_id, month_bucket),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Giải nghĩa:

| Thành phần | Giá trị ví dụ | Vai trò |
| --- | --- | --- |
| `tenant_id` | `T-1` | Giới hạn tenant trong partition và chính sách truy cập |
| `customer_id` | UUID của khách | Nhóm đơn theo khách |
| `month_bucket` | `2026-11` | Chặn partition tăng vô hạn theo thời gian |
| `created_at` | Thời điểm tạo đơn | Clustering chính, đọc mới trước |
| `order_id` | UUID của đơn | Phân biệt hai đơn cùng timestamp, hỗ trợ thứ tự ổn định |
| `status`, `total_minor` | Dữ liệu hiển thị | Cột payload; **không** tự tạo đường lọc tùy ý |

**Toàn bộ bộ ba** `(tenant_id, customer_id, month_bucket)` là partition key. Hai khách cùng tháng không nằm trong cùng một partition, và một khách qua hai tháng cũng thuộc hai partition khác nhau.

Đọc đúng đường đã thiết kế:

```sql
SELECT order_id, created_at, status, total_minor, currency
FROM orders_by_customer_month
WHERE tenant_id = 'T-1'
  AND customer_id = 2d219b5e-18a5-4ac4-bd82-dcfa3fc6dcab
  AND month_bucket = '2026-11'
LIMIT 20;
```

Các hàng trong partition được duyệt theo clustering order đã định nghĩa, nên `LIMIT 20` trả tối đa 20 hàng theo thứ tự mặc định của bảng. Có thể viết `ORDER BY created_at DESC, order_id ASC` khi phù hợp với clustering order và quy tắc CQL, nhưng **không thể** yêu cầu sort tùy ý theo `total_minor` nếu schema không hỗ trợ.

### Phân biệt hai cú pháp PRIMARY KEY

```sql
-- Một partition key đơn, một clustering column:
PRIMARY KEY (customer_id, created_at)

-- Partition key ghép ba cột, hai clustering column:
PRIMARY KEY ((tenant_id, customer_id, month_bucket), created_at, order_id)
```

Dấu ngoặc kép ở biến thể thứ hai là phần quan trọng của schema: chúng chỉ ra **composite partition key**. Đổi vị trí các cột hoặc ngoặc sẽ đổi cách phân phối và những truy vấn được hỗ trợ.

### Cassandra không có một “thứ tự toàn bảng” mặc định

Clustering order là trật tự **trong mỗi partition**, không phải một index sắp xếp toàn cluster. Nếu muốn “20 đơn mới nhất của mọi khách trong tenant”, Cassandra không thể hợp nhất tất cả partition một cách miễn phí chỉ vì mỗi partition đã được sort theo `created_at`.

## 3. Vì sao không kỳ vọng JOIN, khóa ngoại và GROUP BY tùy ý?

Một mô hình quan hệ quen thuộc:

```sql
-- SQL quan hệ để diễn giải nhu cầu; KHÔNG phải truy vấn CQL hợp lệ.
SELECT o.id, o.created_at, o.status, c.display_name
FROM orders o
JOIN customers c ON c.id = o.customer_id
WHERE o.tenant_id = ?
  AND c.id = ?
ORDER BY o.created_at DESC
LIMIT 20;
```

Cassandra CQL không cung cấp **phép JOIN quan hệ tùy ý** giữa hai bảng trên server như ví dụ đó. Cassandra cũng không có foreign-key constraint/cascade tự động như một hệ SQL quan hệ tổng quát. Nếu cần tên khách khi liệt kê đơn, có vài chiến lược:

1. **Denormalize** những trường thực sự cần hiển thị vào `orders_by_customer_month`, ví dụ `customer_name_at_purchase`.
2. **Batch fetch tại application**: đọc các đơn theo partition rồi lấy thông tin khách từ `customers_by_id`, với số request được giới hạn; phải giải quyết tính nhất quán giữa hai lần đọc.
3. **Giữ snapshot lịch sử** trong đơn khi ý nghĩa nghiệp vụ cần thông tin tại thời điểm mua, không “join thông tin hiện tại” làm thay đổi hóa đơn cũ.
4. Nếu bắt buộc quan hệ phức tạp, truy vấn đồ thị sâu, ad hoc aggregation hoặc search, **đánh giá Neo4j/MongoDB hoặc hệ chuyên dụng** theo workload và chi phí đồng bộ.

### GROUP BY và aggregation có giới hạn, không thay thế kho phân tích

Cassandra có một số khả năng aggregate hoặc `GROUP BY` được ràng buộc bởi primary key/query shape ở những phiên bản nhất định, nhưng không có nghĩa có thể thực hiện tự do mọi phép `GROUP BY status, region` trên toàn cluster với chi phí thấp. Một `COUNT(*)` qua nhiều partition lớn cũng có thể rất đắt.

Nếu API cần báo cáo tổng số đơn theo ngày, các lựa chọn hợp lý hơn có thể là:

- Bảng tổng hợp `daily_order_totals_by_tenant` được cập nhật từ event đã khử trùng lặp.
- Hệ phân tích/batch job phục vụ aggregation quy mô lớn.
- Đọc theo những partition đã biết và tổng hợp **có giới hạn** trong Java nếu fan-out nhỏ, có SLO rõ ràng.

Không chọn một bảng chỉ vì nó “chứa mọi field”, rồi hy vọng server có thể tự join, filter và aggregate bất kỳ.

## 4. Ví dụ một hệ thống đơn hàng: một thực thể, nhiều bảng

Thiết kế giả định một nguồn nghiệp vụ phát event có `tenantId`, `orderId`, `customerId`, `createdAt`, `status` và `version`. Cassandra phục vụ các đường truy vấn đã biết; tùy hệ thống nó có thể là nguồn chuẩn cho một số dữ liệu hoặc là read model nhận sự kiện từ nguồn khác.

### 4.1. Truy vấn chi tiết theo ID

```sql
CREATE TABLE orders_by_id (
    tenant_id text,
    order_id uuid,
    customer_id uuid,
    created_at timestamp,
    status text,
    version bigint,
    total_minor bigint,
    currency text,
    PRIMARY KEY ((tenant_id, order_id))
);
```

Truy vấn:

```sql
SELECT customer_id, created_at, status, version, total_minor, currency
FROM orders_by_id
WHERE tenant_id = ?
  AND order_id = ?;
```

Điểm mạnh: hai giá trị partition key được cung cấp đầy đủ, truy vấn đi theo một partition. Nó **không giải quyết** việc tìm tất cả đơn của customer vì customer không phải thành phần khóa.

### 4.2. Truy vấn danh sách đơn theo khách và tháng

Dùng bảng `orders_by_customer_month` ở phần 2. Cùng một đơn có dữ liệu trong cả `orders_by_id` và `orders_by_customer_month`. Đây là **trùng lặp dữ liệu để hỗ trợ truy vấn**, không phải vô tình thiết kế thừa.

Nếu người dùng cần ba tháng gần nhất, application có thể đọc tối đa ba partition tháng rồi ghép kết quả theo thời gian, với giới hạn fan-out và một cơ chế phân trang/mốc tiếp tục rõ ràng. Không thể giả định một truy vấn `SELECT ... WHERE month_bucket IN (...) ORDER BY created_at DESC` sẽ tự cung cấp thứ tự toàn cục như một bảng SQL được join và sort.

### 4.3. Truy vấn lịch sử một đơn

```sql
CREATE TABLE order_events_by_order (
    tenant_id text,
    order_id uuid,
    event_time timestamp,
    event_id uuid,
    event_type text,
    payload_json text,
    PRIMARY KEY ((tenant_id, order_id), event_time, event_id)
) WITH CLUSTERING ORDER BY (event_time DESC, event_id ASC);
```

Truy vấn:

```sql
SELECT event_time, event_id, event_type, payload_json
FROM order_events_by_order
WHERE tenant_id = ?
  AND order_id = ?
LIMIT 50;
```

Vì log sự kiện nằm theo `order_id`, truy vấn lịch sử của **một đơn** là tự nhiên. Nhưng nếu một aggregate có hàng triệu sự kiện trong một partition, nó vẫn có nguy cơ partition quá lớn. Khi đó cần thêm **bucket theo thời gian** vào partition key hoặc cơ chế lưu trữ lịch sử phù hợp.

`payload_json` là một lựa chọn minh họa; dữ liệu nhạy cảm, version schema, định dạng serializer và kích thước payload cần được quản lý riêng. Không lưu các blob rất lớn vô hạn vào mỗi row chỉ vì partition key đã đúng.

### 4.4. Truy vấn đơn theo trạng thái của một tenant trong ngày

Một thiết kế dễ sai:

```sql
-- Chỉ để minh họa ANTI-PATTERN nếu có lượng ghi rất lớn.
CREATE TABLE orders_by_status_bad (
    status text,
    created_at timestamp,
    order_id uuid,
    tenant_id text,
    PRIMARY KEY ((status), created_at, order_id)
);
```

Nếu chỉ có vài trạng thái như `CREATED`, `PAID`, `CANCELLED`, toàn bộ đơn `PAID` có thể dồn vào một partition khổng lồ/hot. Mọi tenant còn bị trộn vào cùng khóa truy cập. Đây không phải “index trạng thái” đúng nghĩa cho hệ thống đa tenant tải cao.

Một hướng thay thế có giới hạn:

```sql
CREATE TABLE orders_by_tenant_status_day_shard (
    tenant_id text,
    status text,
    day_bucket date,
    shard smallint,
    created_at timestamp,
    order_id uuid,
    customer_id uuid,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, status, day_bucket, shard),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

Đọc `PAID` của `T-1` trong ngày 2026-11-29 sẽ cần đọc **các shard có liên quan** rồi merge tại ứng dụng; `shard` có thể tính ổn định từ `hash(orderId) mod N` theo quy ước đã phiên bản hóa. Nếu N=8, ứng dụng có thể phải đọc 8 partition để lấy top 20 toàn ngày. Đây là đánh đổi rõ ràng: **phân tán tải ghi tốt hơn nhưng làm tăng fan-out đọc**.

Không đặt N tùy ý. Chọn theo khối lượng dự kiến, phân phối tenant, số request đồng thời và SLO đọc. Với tenant nhỏ, thêm shard có thể tăng độ phức tạp không cần thiết.

## 5. Partition quá lớn, hot partition và cách đặt bucket

Một partition có thể quá lớn về **dung lượng** hoặc quá nóng về **lưu lượng**. Hai vấn đề khác nhau:

- **Large partition:** chứa quá nhiều hàng/tombstone, làm tốn thời gian đọc, compaction, repair và memory.
- **Hot partition:** lượng request đổ vào một khóa quá cao, gây hotspot ngay cả khi partition chưa lớn.
- **Skew:** một customer/tenant sở hữu tỷ lệ dữ liệu vượt trội, khiến mô hình “trung bình mỗi khách 20 đơn” không phản ánh trường hợp xấu nhất.

### Ước lượng trước khi tạo bảng

Giả sử một khách thường có 30 đơn/tháng, một đơn summary khoảng 400 byte trước chi phí metadata/index. Một partition tháng 30 đơn nhìn chung nhỏ. Nhưng một khách bán sỉ có 300.000 đơn/tháng sẽ tạo tập hàng rất khác; còn ghi 10.000 lần/giây cho cùng một partition có thể bị hotspot dù retention ngắn.

Một công thức dự toán sơ bộ:

```text
rows_per_partition ≈ writes_for_entity_per_day × days_per_bucket

logical_payload_bytes ≈ rows_per_partition × avg_payload_bytes

physical_storage_bytes phụ thuộc:
  replication factor, cột/metadata, tombstone,
  compaction, compression, index và phiên bản hệ thống
```

Công thức chỉ để **định hướng**, không thay cho đo thực tế trên cluster. Cassandra không có một số lượng row/partition “đúng cho mọi ứng dụng”. Kiểm tra phân bố P95/P99, khách/tenant nóng nhất, kích thước partition lớn nhất và tốc độ tăng trưởng.

### Bucketing theo thời gian

Dùng `month_bucket=2026-11` nếu lượng dữ liệu tháng còn trong ngân sách. Nếu quá lớn, chuyển sang `day_bucket` hoặc `week_bucket`, nhưng chú ý:

- Bucket nhỏ làm giảm số row/partition.
- Bucket nhỏ làm tăng số partition phải đọc khi người dùng yêu cầu khoảng dài.
- Nếu một ngày vẫn hot, thêm **shard ổn định** trong partition key.
- Khi đổi quy tắc bucket/shard, dữ liệu cũ vẫn nằm theo quy tắc cũ; cần migration hoặc query hỗ trợ nhiều phiên bản.

### Event-time khác thời điểm ingest

Nếu ghi sự kiện muộn, phải chọn `day_bucket` theo **eventTime** hay **ingestedAt** một cách nhất quán. Đặt bucket theo ngày nhận rồi query lịch sử theo ngày xảy ra có thể bỏ sót sự kiện đến muộn. Đây là quyết định về semantics dữ liệu, không chỉ chọn kiểu `date` trong CQL.

### TTL không phải “xóa miễn phí”

Có thể dùng TTL cho dữ liệu tạm thời:

```sql
INSERT INTO order_events_by_order (
    tenant_id, order_id, event_time, event_id, event_type, payload_json
) VALUES (?, ?, ?, ?, ?, ?)
USING TTL 2592000;
```

TTL ở đây là 30 ngày (2.592.000 giây) theo ví dụ. Dữ liệu hết hạn tạo tombstone và được loại bỏ vật lý theo cơ chế compaction/GC/repair tương ứng; không coi TTL như một phép xóa ngay lập tức mà không có chi phí. Đặt TTL cho dữ liệu tài chính, kiểm toán hoặc retention có quy định pháp lý cần được xem xét riêng.

## 6. Query hợp lệ: partition equality, clustering range và LIMIT

Với `orders_by_customer_month`:

```sql
-- Đọc trọn một partition, giới hạn số hàng:
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
LIMIT 20;

-- Phạm vi theo clustering column:
SELECT order_id, created_at, status
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND month_bucket = ?
  AND created_at >= ?
  AND created_at < ?
LIMIT 50;
```

Cassandra có những quy tắc CQL cụ thể về:

1. Cung cấp **đầy đủ partition key** khi muốn truy vấn trực tiếp vào một partition.
2. Điều kiện với clustering columns tuân **thứ tự/prefix** được hỗ trợ.
3. Range filter thường áp dụng sau những clustering equality phù hợp.
4. `ORDER BY` bị ràng buộc bởi định nghĩa clustering order và đường truy cập hỗ trợ.
5. `LIMIT` giới hạn **số hàng trả**, không tự biến một truy vấn thiếu partition key thành truy vấn rẻ.

Một truy vấn không phù hợp:

```sql
-- Không có đường truy cập theo customer/status như thiết kế ở bảng này:
SELECT *
FROM orders_by_id
WHERE status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
```

`orders_by_id` không có partition key theo `status` và không có clustering sort theo `created_at`. Đây không phải nơi để mong optimizer tự quét toàn cluster, sort và join như một database phân tích.

### Đọc theo IN có phải thay thế scan toàn cluster?

`IN` được CQL hỗ trợ trong những điều kiện nhất định, nhưng mở rộng fan-out theo nhiều partition hoặc nhiều giá trị có chi phí đáng kể. Dùng `IN` với hàng nghìn partition key như cách né thiết kế schema vẫn có thể tạo truy vấn khó dự đoán. Nếu application biết trước tập partition nhỏ, nhiều truy vấn có giới hạn đồng thời và merge có kiểm soát đôi khi dễ quản lý hơn.

### Trật tự và khóa phụ khi timestamp trùng

Nếu hai đơn có cùng `created_at`, clustering column `order_id` cho kết quả thứ tự ổn định trong partition. Khi yêu cầu phân trang keyset, phải xét **cả timestamp và khóa phụ**. Chỉ lấy `created_at < lastTimestamp` có thể bỏ qua các đơn cùng timestamp ở ranh giới trang.

## 7. ALLOW FILTERING, index và vì sao chúng không thay thế query-first

Có thể gặp một thông báo từ Cassandra khi truy vấn yêu cầu filtering không phù hợp. Thêm `ALLOW FILTERING` chỉ để query chạy được **không** biến truy vấn đó thành tối ưu.

```sql
-- MINH HỌA CẢNH BÁO, không phải lựa chọn mặc định cho production:
SELECT * FROM orders_by_id
WHERE status = 'PAID'
ALLOW FILTERING;
```

Nếu dữ liệu lớn, coordinator có thể phải truy cập nhiều partition/row để tìm một tập kết quả nhỏ. Độ trễ tăng theo kích thước cluster, phân phối dữ liệu và filter selectivity; kết quả kiểm thử trên 500 row không phản ánh 500 triệu row.

### Những lựa chọn truy cập khác

| Công cụ | Khi nào cân nhắc | Điều vẫn phải thiết kế |
| --- | --- | --- |
| **Bảng chuyên dụng theo query** | API quan trọng, truy cập thường xuyên, filter/sort ổn định | Chi phí ghi nhiều bản, partition, replay, consistency |
| **Secondary index truyền thống** | Một số phép tìm theo thuộc tính, trong điều kiện workload/phiên bản thích hợp | Selectivity, cardinality, phân phối dữ liệu, tải node |
| **Storage-Attached Index (SAI)** | Nếu **phiên bản/bản phân phối Cassandra hỗ trợ**, để truy vấn theo một số cột ngoài primary key | Index không thay thế JOIN, đánh giá query planner, tài nguyên và hạn chế |
| **Materialized view (MV)** | Khi phiên bản/deployment hỗ trợ và hạn chế phù hợp | Điều kiện primary key/consistency, build/repair, chi phí ghi, vận hành |
| **Search/analytics system riêng** | Full-text search, sort/filter ad hoc, báo cáo toàn cục | Đồng bộ event, độ trễ projection và nguồn sự thật |
| **Client-side aggregation có giới hạn** | Tập partition nhỏ, xác định, response nhẹ | Fan-out, timeout, merge/sort và phần trang |

Không khẳng định mọi tính năng index/MV có cùng hỗ trợ trên **Apache Cassandra, các phiên bản Cassandra khác nhau và các dịch vụ tương thích CQL**. Khi chọn, ghi rõ version/distribution, index type, workload, consistency và đo trên cluster đại diện.

### Vì sao không tạo một index cho từng field?

Một hệ CRUD quan hệ thường cho phép truy vấn linh hoạt rồi bổ sung index khi cần. Trong Cassandra, mỗi index mới có chi phí duy trì và không tự tạo được chiến lược join/sort tùy ý trên nhiều partition. Nếu API phải tìm đơn theo `customerId + month` và luôn sort mới nhất, một bảng cụ thể cho query đó thường dễ dự đoán hơn việc dựa vào nhiều chỉ mục rời rạc.

## 8. Denormalization: viết nhiều bản để đọc nhanh, nhưng phải định nghĩa nguồn đúng

Từ một event `OrderCreated`, ứng dụng có thể cập nhật:

```text
Command accepted / authoritative event
            |
            v
        OrderCreated
        (eventId, orderId, customerId, version, ...)
            |
            +------> orders_by_id
            |
            +------> orders_by_customer_month
            |
            +------> order_events_by_order
            |
            +------> optional status/day read model
```

Một row đơn hàng xuất hiện trong nhiều bảng với khóa khác nhau. Chúng **không phải cùng một record vật lý** và Cassandra không tự đồng bộ nội dung giữa các bảng chỉ vì có cùng `orderId`.

### Ba nguồn khác biệt cần nêu rõ

- **Authoritative model/source of truth:** nơi quyết định một chuyển trạng thái có hợp lệ và đã commit hay chưa.
- **Read model/projection:** bảng được tối ưu riêng cho API, cập nhật từ nguồn hoặc event.
- **Aggregate/report:** số liệu dẫn xuất có thể cần dedup, watermark và reconciliation.

Nếu Cassandra làm nguồn chuẩn, phải thiết kế các thao tác có điều kiện, khóa duy nhất logic và vùng dữ liệu bảo vệ invariant. Nếu Cassandra chỉ là read model nhận event từ MongoDB, ứng dụng **không được** báo MongoDB rollback chỉ vì Cassandra projection đang chậm.

### Khó nhất là cập nhật hoặc xóa trạng thái

Ví dụ đơn chuyển từ `CREATED` sang `PAID`:

- `orders_by_id` cần đổi `status` và tăng `version`.
- `orders_by_customer_month` có một bản sao `status` cần cập nhật.
- `orders_by_tenant_status_day_shard` có thể phải xóa hàng tại partition `CREATED` và chèn hàng vào partition `PAID`.
- `order_events_by_order` cần thêm event chuyển trạng thái.

Không thể giả định bốn thay đổi này được **cập nhật nguyên tử và hiển thị cùng lúc như một SQL transaction xuyên các bảng**. Cần có protocol, marker/version, xử lý ghi lặp và đối soát khi worker chết giữa chừng.

### Đừng coi logged batch là transaction SQL tổng quát

Cassandra hỗ trợ **logged batch**, giúp các mutation trong batch được áp dụng cuối cùng theo semantics batch log trong điều kiện hỗ trợ; nhưng **không** bảo đảm isolation đọc tổng quát trên nhiều partition, không cho phép join tùy ý và không có rollback runtime lỗi kiểu ACID qua một workflow nhiều store.

Unlogged batch nhiều partition còn không có cùng đặc tính atomic eventual của logged batch. Batch không nên được dùng như “nút tăng tốc” để nhập hàng nghìn partition; có thể tạo tải coordinator đáng kể. Trường hợp write độc lập, asynchronous prepared statements có giới hạn concurrency thường phù hợp hơn.

## 9. Consistency level, concurrent writes và thứ tự sự kiện

Cassandra cho phép chỉ định consistency level cho từng operation. Với một datacenter có replication factor `RF=3`:

| Consistency level | Phạm vi phản hồi minh họa | Điều cần tránh suy diễn |
| --- | --- | --- |
| `LOCAL_ONE` | Một replica local | Ghi vừa có thể chưa tới replica khác; đọc có thể thấy phiên bản cũ |
| `LOCAL_QUORUM` | Đa số replica trong DC local, ví dụ 2/3 | Không làm nhiều bảng trở thành một transaction nguyên tử |
| `QUORUM` | Đa số theo phạm vi replica trong yêu cầu | Không nhất thiết tối ưu cho topology nhiều DC |
| `ALL` | Tất cả replica cần thiết phản hồi | Nhạy với node chậm/unavailable, không cho JOIN |
| `LOCAL_SERIAL` / `SERIAL` | Serial consistency cho **LWT/conditional operation** | Không thay thế regular CL và không áp dụng cho mọi update |

Trực giác `R + W > RF` cho thấy đọc và ghi với quorum có tập replica giao nhau trong điều kiện phù hợp; tuy vậy, **không đủ** để gọi toàn bộ workload linearizable. Cassandra còn dùng timestamp/last-write-wins ở mức cell cho nhiều thao tác bình thường, repair, tombstone và cơ chế giải quyết xung đột. Đồng hồ/timestamp sai hoặc event đến đảo thứ tự có thể làm bản chiếu cuối cùng không như dự kiến.

### LWT khi thực sự cần điều kiện

Ví dụ:

```sql
UPDATE orders_by_id
SET status = 'PAID', version = 5
WHERE tenant_id = 'T-1'
  AND order_id = 2af41a1c-0c31-445b-9006-ea765f1fbbdb
IF status = 'CREATED' AND version = 4;
```

Lệnh có `IF` sử dụng **lightweight transaction (LWT)**. Trả về `[applied]=true` hoặc `false` là kết quả điều kiện đã được xử lý, khác với một exception do timeout. LWT có chi phí đồng thuận; không biến mọi mutation projection thành LWT nếu không có invariant cần bảo vệ.

**Giới hạn:** LWT bảo vệ điều kiện được áp dụng trong phạm vi thao tác/partition hỗ trợ. Nó không tạo transaction ACID tùy ý cho bốn bảng ở bốn partition khác nhau; cũng không tự bảo đảm thanh toán ngoài Cassandra chỉ diễn ra một lần.

### Version sự kiện và idempotency

Một projection consumer nên biết `eventId`, `aggregateId`, `aggregateVersion` và `payloadHash`. Khi nhận:

```text
OrderPaid(orderId=O-17, version=9)
OrderCancelled(orderId=O-17, version=8)   # tới muộn
OrderPaid(orderId=O-17, version=9)        # gửi lại
```

Không đơn giản “áp dụng theo thứ tự consumer nhận”. Cần policy chặn event cũ/replay, hoặc event-sourced model có thứ tự và cơ chế tái dựng. Cassandra timestamps không được coi là một cơ chế business ordering hoàn hảo; một message đến muộn có timestamp ghi mới có thể làm sai trạng thái nếu không kiểm tra version.

Một hướng thiết kế là **row tiến độ/version** được bảo vệ bằng conditional update trong phạm vi partition hợp lệ, kết hợp event key ổn định và rebuild projection. Nếu marker tiến độ và read-model row ở **partition khác nhau**, một LWT trên marker đơn lẻ không làm cả hai thành một commit; cần outbox/processing protocol phù hợp và reconciliation sau lỗi.

## 10. Java Driver 4.x: truy vấn phải phản ánh khóa đã thiết kế

Cassandra Java Driver 4.x có `CqlSession`, `PreparedStatement`, `BoundStatement` và execution profile/consistency level. Với truy vấn có hình dạng cố định, prepared statement giúp tách CQL và input, giảm parse overhead và tránh ghép chuỗi CQL tùy tiện.

### Truy vấn theo partition key

```java
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraOrderByIdRepository {
    private final CqlSession session;
    private final PreparedStatement select;

    public CassandraOrderByIdRepository(CqlSession session) {
        this.session = session;
        this.select = session.prepare(
            "SELECT customer_id, created_at, status, version, " +
            "total_minor, currency FROM orders_by_id " +
            "WHERE tenant_id=? AND order_id=?"
        );
    }

    public OrderView find(String authorizedTenant, UUID orderId) {
        var bound = select.bind(authorizedTenant, orderId)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM);

        Row row = session.execute(bound).one();
        if (row == null) return null;

        return new OrderView(
            orderId,
            row.getUuid("customer_id"),
            row.getInstant("created_at"),
            row.getString("status"),
            row.getLong("version"),
            row.getLong("total_minor"),
            row.getString("currency")
        );
    }

    public record OrderView(
        UUID orderId,
        UUID customerId,
        java.time.Instant createdAt,
        String status,
        long version,
        long totalMinor,
        String currency
    ) {}
}
```

`authorizedTenant` phải được lấy từ context đã xác thực/ủy quyền, không mặc định tin input client. Mã giả định các cột bắt buộc đều có giá trị và đúng kiểu; production cần xử lý null/missing dữ liệu, lỗi codec, timeout và class domain phù hợp. `LOCAL_QUORUM` chỉ có nghĩa mong muốn khi local datacenter của session và replication strategy đã được cấu hình đúng.

### Truy vấn danh sách theo khách và bucket

```java
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;

public final class CassandraCustomerOrdersRepository {
    private final CqlSession session;
    private final PreparedStatement listByMonth;

    public CassandraCustomerOrdersRepository(CqlSession session) {
        this.session = session;
        this.listByMonth = session.prepare(
            "SELECT order_id, created_at, status, total_minor " +
            "FROM orders_by_customer_month " +
            "WHERE tenant_id=? AND customer_id=? AND month_bucket=? " +
            "LIMIT 20"
        );
    }

    public List<OrderListRow> firstPage(
            String authorizedTenant, UUID customerId, String monthBucket) {
        var bound = listByMonth.bind(
                authorizedTenant, customerId, monthBucket)
            .setConsistencyLevel(DefaultConsistencyLevel.LOCAL_QUORUM)
            .setPageSize(20);

        List<OrderListRow> result = new ArrayList<>();
        for (Row row : session.execute(bound)) {
            result.add(new OrderListRow(
                row.getUuid("order_id"),
                row.getInstant("created_at"),
                row.getString("status"),
                row.getLong("total_minor")
            ));
        }
        return result;
    }

    public record OrderListRow(
        UUID orderId,
        java.time.Instant createdAt,
        String status,
        long totalMinor
    ) {}
}
```

Vì CQL có `LIMIT 20`, ví dụ này chỉ trả tối đa 20 hàng và **không phải triển khai đầy đủ các trang tiếp theo**. `setPageSize(20)` điều chỉnh kích thước trang fetch của driver, không tương đương “offset 20”. Đối với API phân trang thực, phải dùng paging state hoặc cách keyset đúng quy tắc clustering, đồng thời giải thích điều gì xảy ra khi dữ liệu biến đổi trong lúc phân trang.

Một source read `LIMIT 20` trong một partition có thể nhanh, nhưng nếu UI cần 20 đơn gần nhất **trên ba tháng**, ứng dụng phải giới hạn/điều phối các partition theo tháng và merge. Không có cách tự động gộp thứ tự tất cả partition chỉ nhờ câu CQL trên.

### Driver routing không sửa được schema sai

Driver thường dùng thông tin routing key và metadata của statement để chọn coordinator phù hợp; prepared statement với đầy đủ partition key giúp token-aware routing có hiệu quả trong topology được cấu hình đúng. Nhưng driver không thể biến câu truy vấn thiếu partition key thành lookup hiệu quả, và đặt `LOCAL_QUORUM` không tạo index cho `status`.

Hạn chế tạo `CqlSession` mới cho mỗi HTTP request. Session được cấu hình/giữ vòng đời ở tầng ứng dụng, tận dụng pool/kết nối; ghi nhận thời gian pool wait/query timeout và đóng session khi service tắt.

## 11. Phân trang, fan-out và giới hạn kết quả

### Phân trang trong một partition

Cassandra Java Driver hỗ trợ paging state để đọc những trang tiếp theo mà không phải quét lại từ đầu bằng offset SQL. Paging state là token mờ, gắn với query/parameters và ngữ cảnh driver; không tự ý sửa hoặc sử dụng với query khác.

Quy tắc cho API:

- Dùng thứ tự clustering có thể giải thích và cung cấp **cursor** thay vì `OFFSET` tùy ý.
- Bảo vệ cursor do client giữ bằng encoding/ký/kiểm tra gắn với tenant, query và thời hạn; không để client thay token để truy cập dữ liệu ngoài quyền.
- Khi dữ liệu đang được chèn/xóa trong lúc người dùng chuyển trang, các trang không mặc nhiên tạo cùng một snapshot toàn lịch sử.
- Đặt giới hạn số trang/row và deadline; không để một request hút toàn bộ partition lớn vào memory.

### Fan-out qua nhiều partition

Ví dụ trang “20 đơn mới nhất trong cả tháng của tenant” với dữ liệu phân bố ở 16 shard và nhiều khách. Một strategy có thể là đọc page nhỏ từ từng shard, merge theo `created_at + order_id` và chỉ trả 20 kết quả; nhưng cần:

1. Giới hạn số shard và request chạy đồng thời.
2. Cursor riêng cho từng shard hoặc checkpoint đã duyệt.
3. Thứ tự so sánh ổn định, xử lý hai timestamp trùng nhau.
4. Chính sách khi một shard timeout: trả partial result rõ ràng, retry shard đó hay báo unavailable?
5. Đo độ trễ P95/P99 theo fan-out và lượng dữ liệu thực.

Nếu fan-out trở thành hàng nghìn partition cho mọi page, có thể mô hình access pattern này không phù hợp Cassandra hoặc cần read model/analytics khác.

### Phân biệt ORDER BY với sort ở Java

Dùng clustering để truy vấn có thứ tự trong partition thường tiết kiệm công việc hơn tải hàng triệu row về Java rồi sort. Java merge một **số partition nhỏ được biết trước** có thể hợp lý; Java sort cả database không phải giải pháp lâu dài.

## 12. Đối chiếu Cassandra với MongoDB, Redis và Neo4j theo workload

| Nhu cầu ứng dụng | Cassandra | MongoDB | Redis | Neo4j |
| --- | --- | --- | --- | --- |
| Tra theo partition key, lượng ghi lớn, truy vấn ổn định | Tự nhiên nếu partition/clustering được thiết kế đúng | Có thể bằng index document | Tự nhiên với key lookup | Có thể nhưng không phải thế mạnh duy nhất |
| JOIN quan hệ tùy ý giữa nhiều thực thể | **Không phải mô hình mặc định** | Có `$lookup` trong phạm vi/cấu hình hỗ trợ | Thường do application/script xử lý | Quan hệ/traversal là thế mạnh |
| Lấy dữ liệu thường đọc cùng nhau | Denormalize thành bảng theo query | Có thể embed document | Một value/hash theo key | Lấy thông qua pattern quan hệ |
| Sort/filter ad hoc trên toàn kho | Cần index/read model/analytics được đo | Phụ thuộc index/aggregation | Cần cấu trúc riêng | Phụ thuộc schema/index/traversal |
| Counter/cache nhất thời | Có counter semantics nhưng cần hiểu retry | Có atomic document update | `INCR`, TTL rất phù hợp cache/rate-limit | Không phải use case chính |
| Quan hệ nhiều bước, biến động | Tốn nhiều bảng/query chuyên dụng | Có aggregation hạn chế theo mô hình | Không tự hỗ trợ traversal tổng quát | Phù hợp graph traversal |

Bảng không dùng để chọn engine chỉ bằng một từ khóa. Cần xem quy mô dữ liệu, tỷ lệ đọc/ghi, yêu cầu độ bền/nhất quán, năng lực vận hành và chi phí đồng bộ nhiều kho. Đưa một đường truy vấn phức tạp từ Cassandra sang Neo4j không tự giải quyết transaction xuyên sản phẩm; nó tạo thêm read model/event synchronization cần quản lý.

## 13. Chẩn đoán mô hình sai bằng ví dụ anti-pattern

| Anti-pattern | Vì sao có vấn đề | Hướng sửa |
| --- | --- | --- |
| Tạo `orders(id, customer_id, status, created_at, ...)` rồi đòi filter mọi field | Thiếu partition key phù hợp cho đa số query | Liệt kê API và tạo các bảng chuyên dụng có giới hạn |
| Partition theo `status` toàn cluster | Cardinality nhỏ, hot/large partition, trộn tenant | Tenant + time bucket + shard khi cần |
| Một partition chứa mọi event của tenant vĩnh viễn | Partition tăng không giới hạn, tombstone/repair tốn kém | Bucket theo thời gian và có chiến lược retention |
| Thêm `ALLOW FILTERING` để “sửa” mọi query | Có thể làm scan/fan-out rất lớn | Thay primary key, bảng chuyên dụng hoặc index có benchmark |
| Dùng `LIMIT 20` và nghĩ query đã rẻ | LIMIT không loại bỏ scan/filter không có đường truy cập | Đảm bảo bound partition hoặc index path thực |
| Dùng batch đa partition thay cho transaction SQL | Không có isolation/rollback tổng quát xuyên bảng | Protocol event/idempotency/reconcile; LWT theo invariant |
| Ghi cùng dữ liệu vào bốn bảng rồi giả định cập nhật cùng lúc | Projection có thể chậm, lỗi từng phần | Source of truth, outbox, replay và version |
| Dùng client clock/timestamp như business ordering duy nhất | LWW/timestamps có thể làm stale event thắng | Aggregate version, dedup, kiểm chứng thứ tự |
| Đặt `month_bucket` nhưng không theo dõi khách cực lớn | Một khách “cá voi” vẫn tạo partition quá lớn/hot | Phân tích worst-case, bucket nhỏ hơn hoặc shard |
| Không lưu tenant trong key | Có nguy cơ trộn dữ liệu và lộ thông tin | Scope query bằng tenant được xác thực |
| Dùng row-level read để giả định snapshot nhiều table | Nhiều projection không commit cùng thời điểm | Contract freshness, mức CL, read source khi cần |
| Dùng paging state như offset vĩnh viễn | Cursor phụ thuộc query/điều kiện thời gian | Bảo vệ và giới hạn thời hạn cursor |
| Tự tạo một Cassandra session mỗi HTTP request | Tăng chi phí pool/connect/topology | Dùng lifecycle session dài, cấu hình sẵn |

### Khi nào query-first không có nghĩa một bảng cho mỗi endpoint?

Nếu hai endpoint có **cùng đường partition/clustering** và chỉ khác tập field trả về, một bảng có thể phục vụ cả hai. Không cần tạo bảng mới cho từng controller method. Mục tiêu là mỗi **query shape quan trọng** có đường truy cập dự đoán được, đồng thời giới hạn chi phí cập nhật, storage và migration.

Tách bảng khi sự khác biệt thực sự nằm ở partition key, thứ tự clustering, retention, consistency/freshness hoặc tải. Chọn một số lượng bảng vừa đủ để giảm JOIN/scan, không sao chép mọi trường thành hàng chục bản thiếu quản trị.

## 14. Kiểm thử mô hình query-first bằng dữ liệu và lỗi thực

Một schema trông đúng trong CQL chưa chứng minh được hiệu năng và nhất quán. Cần test trên phân phối dữ liệu đại diện, cả phần đuôi lớn và lỗi khi node/replica chậm.

| Kịch bản | Điều kiện thử | Oracle/kỳ vọng |
| --- | --- | --- |
| Tra đơn theo ID | Có tenant + order UUID đúng | Đọc đúng một partition, không lộ tenant khác |
| Danh sách khách/tháng | Một khách có 40 đơn trong tháng | Trả đúng 20 mới nhất theo clustering order |
| Timestamp trùng | Nhiều đơn có cùng created_at | `order_id` làm khóa phân biệt, không mất row |
| Qua ranh giới tháng | Đơn lúc cuối tháng và đầu tháng | Application biết đọc/merge các bucket cần thiết |
| Khách cực lớn | Một khách có hàng trăm nghìn đơn | Phát hiện large/hot partition, cân nhắc bucket/shard |
| Trạng thái phổ biến | 90% đơn `PAID` | Thiết kế status/day/shard không dồn toàn bộ vào một partition |
| Truy vấn sai key | WHERE chỉ theo `status` trên bảng by-id | Fail hoặc bị phát hiện scan/filter, không lạm dụng ALLOW FILTERING |
| Đọc trong ngày nhiều shard | 8 hoặc 16 shard | Merge đúng top-N, deadline và xử lý shard timeout |
| Dữ liệu đến trễ | Event của ngày trước tới hôm nay | Bucket và ordering theo quy ước event-time |
| Duplicate event | Cùng event ID được gửi lại | Không nhân đôi tác dụng phụ hoặc mất lịch sử |
| Out-of-order updates | Version 9 tới trước version 8 | Projection không quay lùi trái hợp đồng |
| Partial write giữa hai bảng | Dừng worker sau khi ghi bảng thứ nhất | Reconcile/replay sửa bảng còn thiếu |
| Replica lag | Đọc/ghi theo LOCAL_ONE hoặc LOCAL_QUORUM | Phân loại stale/timeout theo contract đã chọn |
| Tombstone/TTL | Xóa/hết hạn nhiều row trong cùng bucket | Đo read latency và chi phí compaction |
| Trang dữ liệu biến động | Chèn/xóa khi client chuyển trang | Paging không được ngầm hứa snapshot bất biến |
| Cluster thay node | Decommission/repair trong test được phép | Đo lỗi và phục hồi theo topology/consistency |

### Cách đo

Một báo cáo nên ghi: phiên bản Cassandra/driver, số node, topology/DC, replication strategy/RF, schema DDL, danh sách query shape, kích thước partition P50/P95/P99/max, tỷ lệ đọc/ghi, consistency level, payload size, TTL, concurrency, P95/P99 latency, timeout, số partition đã truy cập và dữ liệu sau phục hồi.

**Không chạy chaos/failover trên production dùng chung.** Đối với đo hành vi multi-replica, một container standalone không thay thế được cluster nhiều node. Trạng thái timeout có thể **không rõ đã áp dụng hay chưa**, nên test phải lưu event ID/version và đọc đối soát từ đường có ngữ nghĩa đủ rõ trước khi kết luận.

### Bài tập: thiết kế “lịch sử đơn và sự kiện” với Cassandra

Hệ thống Java có:

- `GET /orders/{id}`: trả đơn theo tenant và ID, có trạng thái/version hiện tại.
- `GET /customers/{id}/orders?month=YYYY-MM`: 20 đơn mới nhất, chuyển trang.
- `GET /orders/{id}/events`: 50 sự kiện gần nhất, có thể lưu trong 90 ngày.
- `GET /ops/orders?status=PAID&day=...`: xem đơn theo trạng thái/ngày của một tenant lớn.
- Sự kiện `OrderCreated`/`OrderPaid` có thể phát lại, tới muộn hoặc đảo thứ tự.
- Một vài khách rất lớn có 300.000 đơn/tháng, trong khi phần lớn chỉ có vài chục đơn.

**Yêu cầu thực hành:**

1. Viết bảng **API → partition key → clustering columns → payload → retention → read consistency** cho bốn đường đọc.
2. Tạo DDL cho `orders_by_id`, `orders_by_customer_month`, `order_events_by_order` và (nếu cần) `orders_by_tenant_status_day_shard`.
3. Chỉ ra tại sao một bảng `orders` chuẩn hóa theo ID không đủ cho ba API danh sách mà không scan/JOINS.
4. Đề xuất tháng/tuần/ngày bucket và `shard` cho khách cực lớn; nêu cách application hợp nhất kết quả và phân trang.
5. Viết hai truy vấn CQL hợp lệ: tìm đơn theo toàn bộ partition key; đọc 20 đơn mới nhất của một khách/tháng. Giải thích vì sao `ORDER BY total_minor` không được hỗ trợ tự do.
6. Viết Java Driver 4.x repository có prepared statements/bound values, consistency level và paging. Không ghép input trực tiếp vào chuỗi CQL.
7. Thiết kế update cho `OrderPaid` làm thay đổi nhiều bảng: nguồn chuẩn, version, eventId, retry, idempotency và cách reconcile.
8. Thiết kế test cho duplicate event, update đến muộn, customer cực lớn, partition nóng, timeout, replica lag và phân trang khi dữ liệu thay đổi.
9. Giải thích khi nào nên chuyển một query tìm kiếm ad hoc sang MongoDB/engine phân tích hoặc một quan hệ phức tạp sang Neo4j, cùng chi phí đồng bộ phát sinh.

**Gợi ý đối chiếu:** các bảng được tạo theo đường truy cập. `orders_by_id` dùng `(tenant_id, order_id)`; `orders_by_customer_month` dùng `(tenant_id, customer_id, month_bucket)` với clustering `created_at, order_id`; `order_events_by_order` dùng `(tenant_id, order_id)` với clustering `event_time, event_id`. Khách có 300.000 đơn/tháng có thể cần chia bucket nhỏ hơn hoặc thêm shard tùy tải, nhưng như vậy phải ghép nhiều partition khi đọc. Không dùng `ALLOW FILTERING` để né design; không giả định logged batch/LWT tự bảo vệ mọi bảng atomically. Hãy chọn nguồn chuẩn, replay bằng event ID/version và đối soát read model; đo thực tế trên topology đại diện.

**Điểm cần nhớ:** với Cassandra, **bảng được thiết kế để trả lời một nhóm truy vấn đã biết**. Partition key định vị dữ liệu, clustering columns xác định thứ tự trong partition và denormalization chuyển bớt chi phí từ đọc sang ghi/đồng bộ. Không kỳ vọng JOIN, GROUP BY hoặc ORDER BY tùy ý giống hệ quan hệ; hãy đánh giá cardinality, hot/large partitions, consistency, retry và đường phục hồi trước khi chốt schema cho ứng dụng Java.

