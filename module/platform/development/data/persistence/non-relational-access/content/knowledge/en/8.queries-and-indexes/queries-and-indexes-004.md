# Độ chọn lọc, thứ tự sắp xếp và giới hạn của việc thêm chỉ mục

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình NoSQL gồm **document** (MongoDB), **key-value** (Redis), **wide-column** (Cassandra) và **graph** (Neo4j). Một truy vấn có thể trả đúng dữ liệu nhưng vẫn rất chậm nếu cơ sở dữ liệu phải duyệt nhiều bản ghi, sắp xếp một tập lớn hoặc gửi yêu cầu tới quá nhiều phân vùng. Chỉ mục (*index*) giúp giảm chi phí của một số đường truy cập, nhưng **không phải cứ thêm chỉ mục là mọi truy vấn nhanh hơn**.

Ba câu hỏi cần trả lời trước khi chọn chỉ mục là:

1. **Độ chọn lọc (selectivity):** sau khi lọc, còn bao nhiêu dữ liệu thực sự phù hợp?
2. **Thứ tự sắp xếp (sort order):** database có thể trả kết quả theo đúng thứ tự yêu cầu ngay từ cấu trúc truy cập hay phải đọc rồi sắp xếp?
3. **Đánh đổi của chỉ mục:** chỉ mục chiếm bao nhiêu tài nguyên, làm chậm ghi và cập nhật ra sao, có hỗ trợ được kiểu truy vấn thật hay chỉ tạo cảm giác đã tối ưu?

Bài này dùng API bán hàng `GET /customers/{customerId}/orders?status=NEW&limit=20` làm ví dụ. API cần đọc đơn hàng của một khách hàng trong một tenant, có thể lọc trạng thái và sắp theo thời gian tạo mới nhất. Chúng ta sẽ phân biệt đường truy vấn được hỗ trợ tốt ở từng hệ và cách đánh giá kế hoạch thực thi bằng dữ liệu, không dựa vào việc có một chỉ mục mang tên phù hợp.

## 1. Độ chọn lọc và lực lượng giá trị khác nhau thế nào?

**Độ chọn lọc của một điều kiện lọc** có thể đo bằng tỷ lệ:

~~~text
matching_fraction = số bản ghi thỏa điều kiện / tổng số bản ghi có thể xét
~~~

Theo cách định nghĩa này, **tỷ lệ khớp càng nhỏ thì điều kiện càng chọn lọc**. Một số tài liệu dùng thuật ngữ *high selectivity* để chỉ điều kiện loại bỏ phần lớn dữ liệu; do cách gọi dễ gây nhầm, khi thiết kế hãy ghi **tỷ lệ khớp dự kiến** hoặc số hàng dự kiến đọc/trả về.

**Cardinality** thường được dùng để nói tới số giá trị khác nhau của một trường. Ví dụ trạng thái đơn hàng có 5 giá trị thì cardinality thấp; `orderId` gần như duy nhất nên cardinality cao. Nhưng cardinality và selectivity **không hoàn toàn đồng nhất**, vì phân bố dữ liệu có thể rất lệch.

Giả sử có **10.000.000 đơn hàng**:

| Điều kiện lọc | Số đơn khớp minh họa | Tỷ lệ khớp | Nhận xét |
| --- | ---: | ---: | --- |
| `status = "NEW"` | 4.000.000 | 40% | Chọn lọc thấp; đọc riêng theo status có thể vẫn đụng rất nhiều dữ liệu |
| `tenantId = "shop-7"` | 100.000 | 1% | Có thể hữu ích, tùy phân bố tenant |
| `tenantId + customerId` | 160 | 0,0016% | Chọn lọc mạnh trong toàn bộ tập |
| `orderId = ID duy nhất` | 1 | 0,00001% | Thích hợp đường lookup theo khóa |

Các con số chỉ là **giả định để tính**, không phải kết quả benchmark. Trong dữ liệu thật, 1% khách có thể tạo 80% đơn hàng, hoặc một trạng thái có thể chiếm 95% tại một tenant nhưng chỉ 10% toàn hệ. Phải xét **phân bố có điều kiện**: `P(status = NEW | tenantId, customerId)`, thay vì lấy tỷ lệ toàn hệ áp cho từng khách.

### 1.1. Độ chọn lọc không quyết định hiệu năng một mình

Một chỉ mục trên trường có ít giá trị khác nhau đôi khi vẫn hữu ích nếu truy vấn yêu cầu **thứ tự**, chỉ cần một số ít bản ghi đầu tiên hoặc thuộc một tập rất nhỏ. Ngược lại, chỉ mục trên `orderId` rất chọn lọc nhưng vô ích với truy vấn “20 đơn mới nhất của mọi khách hàng” nếu truy vấn không cung cấp `orderId`.

Chi phí thực tế còn phụ thuộc:

- Điều kiện **được cấu trúc index hỗ trợ** hay phải lọc phần lớn sau khi lấy ứng viên.
- Số mục index cần duyệt, số document/row/node phải đọc tiếp và dữ liệu có nằm trong cache hay không.
- Truy vấn có cần sort, group, aggregate hoặc truy cập quan hệ ngoài phần đã được index không.
- Index có được phân bố trên nhiều shard/node/partition không, và có gây fan-out qua mạng không.
- Kích thước dữ liệu, số kết quả trả về, phân trang, độ trễ của ổ đĩa và tài nguyên đang tranh chấp.

Do đó **“có index”** không phải phép đo thành công. Phải so sánh các chỉ số như **keys/index entries examined**, **documents/rows visited**, số lần sort, latency p95/p99, I/O và write throughput trước/sau thay đổi.

## 2. Thứ tự sắp xếp: nơi index giúp nhiều hơn lọc

API phổ biến có dạng:

~~~text
Đọc 20 đơn của tenant T, khách hàng C
theo createdAt giảm dần, nếu trùng thì theo ID giảm dần.
~~~

Chỉ mục chỉ trên `customerId` có thể nhanh chóng tìm đúng khách nhưng vẫn phải **sắp xếp** các đơn của khách đó theo `createdAt`. Nếu một khách chỉ có 10 đơn, điều này có thể không đáng kể. Nếu khách có hàng triệu đơn, sort toàn bộ ứng viên trước khi lấy 20 hàng làm tăng bộ nhớ, I/O và thời gian chờ.

Một cấu trúc truy cập lý tưởng có thể trả kết quả **đã đi theo thứ tự cần thiết**:

~~~text
Điều kiện bằng nhau: tenantId = T, customerId = C
                               |
                               v
      những mục ứng viên theo createdAt DESC, orderId DESC
                               |
                               v
                    lấy 20 kết quả đầu tiên
~~~

Điều quan trọng là **thứ tự trường trong index** hoặc clustering key, không chỉ tên trường có xuất hiện trong index. Nếu API có thêm điều kiện `status = NEW`, ta phải quyết định trường này có được đặt trước phần sort hay không dựa vào các access pattern thực tế.

### 2.1. Khóa phá hòa để có thứ tự xác định

Hai đơn có thể có cùng `createdAt`, đặc biệt nếu lưu thời gian ở độ chính xác mili giây. Chỉ dùng:

~~~text
ORDER BY createdAt DESC
~~~

không xác định thứ tự giữa các đơn có timestamp trùng. Trong phân trang, người dùng có thể thấy phần tử lặp hoặc bị bỏ qua khi ranh giới trang rơi vào nhóm trùng timestamp.

Chọn một trường ID ổn định để phá hòa:

~~~text
ORDER BY createdAt DESC, orderId DESC
~~~

Khi đã chọn tie-breaker, **cấu trúc index, điều kiện chuyển trang và cách encode cursor** phải dùng cùng cặp khóa và cùng kiểu dữ liệu. ID ngẫu nhiên dùng để phá hòa là hợp lệ nếu chỉ cần một *total order* ổn định; nó không chứng minh thứ tự nghiệp vụ của hai đơn tạo cùng mili giây.

### 2.2. OFFSET/SKIP so với keyset pagination

Phân trang theo offset:

~~~text
ORDER BY createdAt DESC, orderId DESC
SKIP 100000
LIMIT 20
~~~

có thể khiến database phải đi qua rất nhiều mục trước khi đến trang yêu cầu, ngay cả khi index phù hợp. Với tập dữ liệu cập nhật liên tục, thêm/xóa bản ghi ở đầu danh sách còn có thể làm vị trí các trang dịch chuyển.

**Keyset pagination** (còn gọi là seek/cursor pagination) nhớ cặp khóa cuối trang trước:

~~~text
Trang đầu:     sort DESC, limit 20
Cursor:        (lastCreatedAt, lastOrderId)
Trang tiếp:    createdAt < lastCreatedAt
           OR (createdAt = lastCreatedAt AND orderId < lastOrderId)
               sort DESC, limit 20
~~~

Đây là **mô tả logic chung**; cú pháp và khả năng tối ưu khác nhau theo hệ. Cursor nên có tenant, customer, filter, hướng sắp xếp và phiên bản schema nếu cần, để không bị tái sử dụng cho một truy vấn khác. Keyset giúp giới hạn công việc tìm vị trí trang, nhưng **không tự cung cấp snapshot nhất quán** nếu dữ liệu được chèn, xóa hoặc đổi `createdAt` giữa hai request.

## 3. MongoDB: compound index cho filter và sort

MongoDB hỗ trợ index trên trường document, kể cả index kết hợp nhiều trường. Ví dụ document đơn hàng:

~~~javascript
{
  _id: "order-91",
  tenantId: "shop-7",
  customerId: "customer-42",
  status: "NEW",
  createdAt: ISODate("2026-11-29T09:30:00.000Z"),
  total: NumberDecimal("120000.00")
}
~~~

Truy vấn cần:

~~~javascript
db.orders.find(
  { tenantId: "shop-7", customerId: "customer-42" },
  { _id: 1, createdAt: 1, status: 1 }
).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Một index ứng viên:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, createdAt: -1, _id: -1 },
  { name: "orders_customer_recent" }
);
~~~

Hai trường đầu dùng điều kiện **equality**, hai trường sau cung cấp **thứ tự**. Trong đường truy vấn phù hợp, database có thể quét các mục index theo thứ tự mong muốn và dừng sớm sau khi lấy đủ kết quả, thay vì sort một tập rất lớn.

Index này **chưa chắc là covering index** cho projection phía trên: `status` không nằm trong index, nên có thể phải đọc document để lấy trường đó. Việc thêm `status` vào index có thể giảm document fetch trong một số truy vấn nhưng cũng làm index lớn hơn và tăng chi phí ghi. Không nên thêm mọi field chỉ để đạt “covered query” khi lợi ích không đủ lớn.

### 3.1. Chọn thứ tự trường trong compound index

Hướng dẫn thực tế thường đề cập **equality – sort – range** (*ESR*) như một điểm xuất phát cho MongoDB index design; đây không phải quy tắc tuyệt đối cho mọi workload. Ví dụ:

~~~javascript
// Cho truy vấn không lọc status, muốn mới nhất:
{ tenantId: 1, customerId: 1, createdAt: -1, _id: -1 }

// Cho truy vấn lọc status = NEW rồi muốn mới nhất:
{ tenantId: 1, customerId: 1, status: 1, createdAt: -1, _id: -1 }
~~~

Ở index thứ hai, khi cung cấp đủ ba điều kiện bằng nhau (`tenantId`, `customerId`, `status`), `createdAt` và `_id` có thể phục vụ thứ tự cho nhóm đó. Nhưng nếu query **không lọc status**, thứ tự thời gian không còn là dãy liên tiếp duy nhất của cả khách hàng theo prefix index đó. Vì vậy index thứ hai **không tự thay thế hoàn toàn** index thứ nhất.

Nếu điều kiện khoảng rất chọn lọc hoặc query có nhu cầu khác, thứ tự các trường có thể đổi sau khi đo bằng `explain`. Việc chỉ đếm số distinct value của một trường để quyết định vị trí index là chưa đủ.

### 3.2. Phân trang theo cặp thời gian và ID

Ví dụ MongoDB tìm trang tiếp theo, với cursor chứa `lastCreatedAt` và `lastId` đã được kiểm chứng:

~~~javascript
db.orders.find({
  tenantId: "shop-7",
  customerId: "customer-42",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-29T09:30:00Z") } },
    {
      createdAt: ISODate("2026-11-29T09:30:00Z"),
      _id: { $lt: "order-91" }
    }
  ]
}).sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Điều kiện `_id < "order-91"` ở đây so sánh **String** vì mẫu lưu `_id` dạng chuỗi. Nếu dữ liệu dùng `ObjectId`, BSON Binary UUID hoặc trường `orderId` riêng, cursor phải giữ đúng kiểu của khóa. Mức tối ưu của biểu thức `$or` cần được kiểm tra bằng kế hoạch thực thi thực tế.

### 3.3. Đọc kế hoạch thực thi thay vì chỉ nhìn kết quả

~~~javascript
db.orders.find({
  tenantId: "shop-7",
  customerId: "customer-42"
}).sort({ createdAt: -1, _id: -1 })
  .limit(20)
  .explain("executionStats");
~~~

Khi đọc kết quả `explain` (cấu trúc output khác nhau theo phiên bản), tập trung vào:

| Dấu hiệu | Cách diễn giải |
| --- | --- |
| Index scan / `IXSCAN` hoặc kế hoạch index tương đương | Query planner có sử dụng đường truy cập bằng index |
| Collection scan / `COLLSCAN` | Có quét collection; xem đó là dự kiến hợp lý hay một vấn đề |
| `totalKeysExamined` | Số mục index được xem xét; rất lớn so với 20 kết quả là dấu hiệu cần phân tích |
| `totalDocsExamined` | Số document đã đọc để lọc/lấy field; có thể lớn hơn kết quả trả về |
| Bước `SORT` hoặc thông tin sort | Có phải sắp xếp riêng, tiêu tốn tài nguyên thay vì đi theo index order không |
| `nReturned` và `executionTimeMillis` | Kết quả và thời gian quan sát tại lần chạy; không thay thế benchmark p95/p99 |

Không kết luận “index hiệu quả” chỉ vì planner đã chọn index. Ví dụ duyệt 500.000 index entries để trả 20 kết quả vẫn có thể tệ. Ngược lại, với collection vài chục document, `COLLSCAN` có thể hợp lý hơn index. Cần đo với kích thước, độ lệch và cache gần production.

### 3.4. Những giới hạn thường bị bỏ qua

**Chỉ mục trường ít giá trị:** index chỉ trên `status` có thể kém hữu ích khi `NEW` chiếm phần lớn collection. Tuy nhiên nó vẫn có thể có giá trị nếu status kết hợp với filter khác hoặc cần thứ tự thích hợp. Phải đo, không loại bỏ bằng định kiến.

**Multikey index:** nếu field là array, MongoDB có thể tạo nhiều index entries cho một document. Cấu trúc index phức tạp, giới hạn của compound multikey index và thứ tự trên array cần được đánh giá riêng.

**Partial index:** có thể giảm dung lượng khi chỉ index subset thỏa filter cố định, ví dụ đơn hàng còn mở. Query phải có điều kiện đủ để planner dùng index đó một cách chính xác; không được kỳ vọng mọi query tự áp dụng partial index.

**Collation:** so sánh chuỗi có thể phụ thuộc collation (hoa/thường, ngôn ngữ). Index và query dùng collation không tương thích có thể không tận dụng index đúng như dự kiến. **TTL index** dùng cho chính sách hết hạn theo thời gian chứ không phải giải pháp phổ quát để tối ưu sort.

**Sharding:** trên sharded cluster, shard key quyết định phạm vi định tuyến; secondary index phù hợp trên từng shard không tự biến một truy vấn thiếu shard key thành truy vấn chỉ chạm một shard. Có thể vẫn phải scatter-gather và merge kết quả qua mạng.

## 4. Redis: index thường là cấu trúc phụ do ứng dụng quản lý

Redis hỗ trợ truy cập rất nhanh khi đã biết **key chính xác**, nhưng một dữ liệu trong Hash/String không mặc nhiên có secondary index cho mọi thuộc tính. Ví dụ:

~~~text
HSET order:shop-7:order-91 customerId customer-42 status NEW createdAt 1795944600000
HGETALL order:shop-7:order-91
~~~

Để lấy “20 đơn hàng mới nhất của customer-42”, nếu chỉ lưu `order:<tenant>:<id>`, ứng dụng **không có một đường tìm kiếm hiệu quả chỉ từ customer ID**. Không nên duyệt `KEYS order:*` hoặc quét mọi Hash rồi lọc/sắp xếp tại Java; làm vậy có nguy cơ gây tải lớn và thời gian phản hồi khó dự đoán.

### 4.1. Xây chỉ mục phục vụ truy cập bằng Sorted Set

Một thiết kế sử dụng sorted set theo từng customer:

~~~text
ZADD orders:recent:shop-7:customer-42 1795944600000 order-91
ZADD orders:recent:shop-7:customer-42 1795944605000 order-92

ZRANGE orders:recent:shop-7:customer-42 0 19 REV
~~~

Score ở đây là **epoch milliseconds**, còn member là ID đơn hàng. Mệnh lệnh `ZRANGE ... REV` trả member theo score giảm dần. Sau đó Java cần đọc dữ liệu từng đơn theo key riêng, có thể dùng pipeline/batch phù hợp để giảm round trip.

**Giới hạn quan trọng:** Sorted Set chỉ biết score và member, không chứa toàn bộ document; member tồn tại trong index nhưng Hash gốc đã hết TTL hoặc bị xóa sẽ tạo **index mồ côi**. Ngược lại Hash đã tạo nhưng ZADD thất bại sẽ tạo **bản ghi thiếu khỏi index**. Nếu các thao tác phải đồng nhất, cần chọn một ranh giới nguyên tử phù hợp (Lua/Function/transaction theo điều kiện Redis deployment) hoặc cơ chế bù/sửa lệch.

Trong Redis Cluster, các thao tác nhiều key có thể chịu ràng buộc **hash slot**. Đừng tự giả định script trên hai key bất kỳ thuộc hai slot khác nhau có thể thực hiện nguyên tử. Việc ép mọi key vào cùng một slot bằng hash tag cũng có thể tạo hotspot. Phải cân đối atomicity, cách chia slot và yêu cầu đọc/ghi.

### 4.2. Score kiểu double và thứ tự khi hòa điểm

Redis sorted-set score là **double**. Epoch milliseconds hiện đại nằm trong miền biểu diễn nguyên chính xác của double, nhưng không phải mọi dạng số lớn hoặc decimal precision cao đều phù hợp làm score. Khi hai đơn có cùng score, Redis dùng thứ tự dựa trên member làm tie-breaker; quy tắc đó **không nhất thiết bằng thứ tự nghiệp vụ**.

Nếu API yêu cầu keyset pagination ổn định theo `(createdAt, orderId)`, cần thiết kế score/member và cursor theo cách có thể tái hiện, hoặc sử dụng một cấu trúc dữ liệu khác. Khi chạy:

~~~text
ZRANGE orders:recent:shop-7:customer-42 100000 100019 REV
~~~

việc lấy trang rất sâu không có cùng mô hình chi phí với một lookup theo key. Cần benchmark kích thước Sorted Set, vị trí truy cập và tần suất cập nhật; `LIMIT 20` ở cuối không thay thế chiến lược retention/pagination.

### 4.3. Lọc thêm status

Nếu cần “20 đơn NEW mới nhất”, có vài hướng:

- Duy trì Sorted Set riêng cho mỗi tổ hợp tenant/customer/status khi access pattern này đủ quan trọng.
- Giữ Sorted Set gần nhất của customer rồi lọc `status` trên những Hash tương ứng; phù hợp nếu số đơn bị loại nhỏ, nhưng có thể phải duyệt rất nhiều nếu `NEW` hiếm.
- Dùng tập chỉ mục phụ và các phép toán tập hợp, lưu ý chi phí giao nhau, memory và yêu cầu cùng slot trên Redis Cluster.
- Dùng **Redis Search/RediSearch** nếu sản phẩm/triển khai có hỗ trợ và workload phù hợp; kiểm tra sơ đồ index, cách sort, giới hạn tính năng và consistency của index đó.

Không có một chiến lược đúng cho mọi điều kiện. Một index cho mỗi tổ hợp filter có thể làm số key nở rất nhanh và tăng chi phí cập nhật khi `status` thay đổi. Cần cân nhắc có bao nhiêu tổ hợp thật sự được API gọi.

### 4.4. Vòng đời index Redis

Nếu dữ liệu chính có TTL, cần quyết định tuổi thọ của Sorted Set/index, cách cắt lịch sử bằng `ZREMRANGEBYSCORE` hoặc cơ chế khác, xử lý index mồ côi và khả năng xây dựng lại index. Redis có thể giữ cấu trúc chỉ mục trong RAM, nên mỗi mục thêm vào đều tiêu thụ bộ nhớ và tăng áp lực eviction/persistence.

Redis có thể là cache hoặc datastore có thẩm quyền. Khi là **cache**, Redis miss không tự chứng minh bản ghi không tồn tại; khi là **nguồn chính**, cần chiến lược persistence, replication/failover và bảo đảm dữ liệu nhất quán với index đã thiết kế.

## 5. Cassandra: partition key và clustering order là đường truy cập chính

Trong Cassandra, **PRIMARY KEY của bảng** quyết định hai việc: partition key giúp định tuyến nhóm dữ liệu và clustering columns tổ chức thứ tự trong nhóm. Thiết kế bảng thường bắt đầu từ truy vấn, thay vì tạo bảng tổng quát rồi thêm nhiều secondary index để hỗ trợ mọi kiểu filter.

Ví dụ cho API “đơn mới nhất theo khách hàng và tháng”:

~~~sql
CREATE TABLE orders_by_customer_month (
    tenant_id     text,
    customer_id   uuid,
    bucket_month  text,
    created_at    timestamp,
    order_id      uuid,
    status        text,
    total         decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

Phân tích:

- **Partition key** là tổ hợp `(tenant_id, customer_id, bucket_month)`; phải biết đủ các phần để đọc một partition theo đường chính.
- **Clustering columns** là `created_at` và `order_id`; hàng trong một partition được tổ chức theo thứ tự giảm dần.
- **`status` và `total`** là cột thường. Chúng không tự trở thành các điều kiện lọc trực tiếp hiệu quả chỉ vì xuất hiện trong bảng.

Query CQL:

~~~sql
SELECT created_at, order_id, status, total
FROM orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND bucket_month = ?
LIMIT 20;
~~~

Đường đọc có thể lấy 20 hàng đầu tiên của partition theo clustering order đã khai báo. Không cần dùng một phép sort toàn cục. Nhưng **không có thứ tự mặc định giữa các bucket tháng khác nhau**; muốn lấy 20 đơn mới nhất vượt qua ranh giới tháng, Java phải đọc nhiều bucket và nối/merge theo quy tắc rõ ràng.

### 5.1. Độ chọn lọc của partition key và hot partition

Partition key chỉ có `tenant_id` có thể tạo một partition khổng lồ với khách hàng lớn; partition key có thêm `customer_id` chia nhỏ theo khách nhưng vẫn có thể tăng không giới hạn. Thêm `bucket_month` giới hạn lịch sử mỗi partition nhưng tăng số bucket cần truy vấn.

Nếu một khách sinh hàng trăm nghìn đơn/ngày, ngay cả partition theo tháng cũng có thể **quá lớn hoặc quá nóng**. Thêm secondary index trên `status` **không làm phân tán lại** một hot partition đã có. Cần cân nhắc bucket theo ngày, chia stripe hoặc thay đổi access pattern, dựa trên đo kích thước và tải.

### 5.2. Vì sao không thêm secondary index cho mọi trường?

Cassandra có các khả năng indexing phụ thuộc **phiên bản/phân phối**, chẳng hạn secondary indexes truyền thống hoặc Storage-Attached Indexing (SAI) ở những triển khai hỗ trợ. Chúng có thể giúp một số truy vấn không hoàn toàn dựa trên primary key, nhưng:

1. Index không tự đổi partition key hay cách dữ liệu được phân phối lên replicas.
2. Một truy vấn trên thuộc tính ít chọn lọc của dữ liệu rất lớn vẫn có thể phải đọc nhiều partition và nhiều node.
3. Index phụ tiêu tốn tài nguyên lưu trữ, bảo trì và ảnh hưởng đường ghi/compaction.
4. Không nên suy rằng index trên `status` sẽ biến `ORDER BY created_at DESC LIMIT 20` trên **toàn cluster** thành một truy vấn đã có thứ tự toàn cục.
5. Cách hỗ trợ index, filter kết hợp, giới hạn và lệnh `CREATE INDEX` cụ thể phải kiểm tra theo Cassandra đang vận hành.

`ALLOW FILTERING` không phải cơ chế tối ưu hóa thay thế thiết kế partition. Nó có thể cho phép query phải lọc nhiều dữ liệu sau khi đọc, với chi phí khó kiểm soát. Với truy vấn nghiệp vụ quan trọng, thường hiệu quả hơn khi **thiết kế bảng riêng theo đường truy cập**:

~~~sql
CREATE TABLE orders_by_customer_status_month (
    tenant_id     text,
    customer_id   uuid,
    status        text,
    bucket_month  text,
    created_at    timestamp,
    order_id      uuid,
    total         decimal,
    PRIMARY KEY (
        (tenant_id, customer_id, status, bucket_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC);
~~~

Bảng thứ hai hỗ trợ truy vấn theo status một cách trực tiếp nhưng phải được **cập nhật khi status thay đổi**. Nếu đơn chuyển `NEW → PAID`, hệ thống không thể chỉ ghi hàng `PAID` mà quên xóa/thu hồi hàng cũ khỏi bảng `NEW`; khi có lỗi giữa các thao tác, cần bù trừ hoặc đồng bộ theo sự kiện. `BATCH` không biến đa bảng/đa partition thành transaction ACID cách ly kiểu quan hệ.

### 5.3. LIMIT và ORDER BY trong Cassandra

`LIMIT 20` giảm số hàng của kết quả nhưng không sửa một đường truy cập sai. Với các bảng hướng truy vấn, thứ tự clustering hỗ trợ đọc theo prefix trong **một partition**. Việc cố lấy “20 đơn mới nhất toàn hệ” khi dữ liệu phân tán trên hàng triệu partition đòi hỏi **mô hình đọc tập trung/tổng hợp riêng** hoặc logic fan-out rõ ràng, không thể chỉ thêm một index trên `created_at` rồi mong có global ranking miễn phí.

Khi dùng paging state của Cassandra Java Driver, trạng thái đó phục vụ phân trang **một truy vấn cụ thể**. Nếu ứng dụng đi qua nhiều bucket hoặc stripe, cursor ở tầng service phải ghi nhớ bucket và clustering key để tiếp tục đúng.

## 6. Neo4j: index giúp tìm điểm xuất phát, graph traversal có chi phí riêng

Neo4j lưu thực thể dưới dạng node/relationship. Index thường giúp tìm nhanh **node bắt đầu** của một pattern, nhưng truy vấn vẫn có thể tốn tài nguyên khi đi qua nhiều relationship, lọc và sắp xếp các node kết quả.

Ví dụ:

~~~cypher
CREATE RANGE INDEX order_tenant_customer_created IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.customerId, o.createdAt);
~~~

Với Neo4j hiện hành hỗ trợ cú pháp index này, ứng dụng có thể tìm đơn theo tenant, customer và khoảng thời gian:

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.customerId = $customerId
  AND o.createdAt < $before
RETURN o.id AS id, o.createdAt AS createdAt, o.status AS status
ORDER BY o.createdAt DESC, o.id DESC
LIMIT 20;
~~~

**Một RANGE index không bảo đảm mọi query sẽ tránh được bước Sort.** Khả năng tận dụng index order phụ thuộc kiểu index, điều kiện, hướng sắp xếp, kế hoạch của query planner, phiên bản Neo4j và thứ tự cần trả về. Ở ví dụ này còn có tie-breaker `o.id` chưa nằm trong index. Hãy kiểm tra bằng `PROFILE` và cân nhắc composite index/thiết kế khóa phù hợp nếu chi phí sort đáng kể.

### 6.1. Cardinality của nhãn, property và quan hệ

Một label `Order` có hàng chục triệu node, trong khi property `status` chỉ có vài giá trị. Index chỉ trên status có thể trả quá nhiều ứng viên trước khi lọc tenant/customer. Một composite index bắt đầu từ property khớp truy vấn có thể chọn lọc hơn, nhưng mỗi phần của index vẫn cần được dùng đúng cách.

Với graph traversal:

~~~cypher
MATCH (c:Customer {id: $customerId})-[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.id AS id, o.createdAt AS createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Index `Customer.id` giúp tìm `c`; sau đó chi phí phụ thuộc **số relationship `PLACED` đi từ khách hàng đó** và phần cần lọc/sort. Với khách có vài đơn, traversal có thể rất rẻ. Với một supernode có hàng triệu relationship, index ở node đầu **không tự giới hạn số cạnh cần duyệt**.

Tùy access pattern, có thể cân nhắc truy vấn bắt đầu từ `Order` bằng index phù hợp hoặc mô hình hóa lại graph. Không nên sao chép bảng wide-column vào graph chỉ để tối ưu một màn hình, nếu các truy vấn giá trị chính lại là tìm đường quan hệ nhiều bước.

### 6.2. Kiểm tra plan bằng PROFILE

~~~cypher
PROFILE
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.customerId = $customerId
RETURN o.id, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Quan sát operator như node index seek/range scan, label scan, expand, filter, sort, số hàng đi qua từng bước, **DB hits** và memory khi hiển thị trong plan. `EXPLAIN` mô tả kế hoạch dự kiến; `PROFILE` thực thi truy vấn để đo nên cần cẩn trọng với truy vấn có side effect. So sánh trên dữ liệu tương tự production và kiểm tra **tổng số node/relationship đã chạm**, không chỉ `LIMIT 20`.

Neo4j còn có nhiều kiểu index phục vụ nhu cầu khác nhau như range, text, full-text, point hoặc vector tùy phiên bản/edition. Chúng **không thay thế lẫn nhau**: full-text search không tự cho kết quả đúng thứ tự thời gian, vector index tối ưu tìm gần theo embedding chứ không phải sort theo `createdAt`. Tránh thêm index chuyên biệt khi API không có kiểu truy vấn tương ứng.

## 7. Ví dụ Java: để access pattern xuất hiện rõ trong code

Trong Java, Repository/DAO nên truyền **đúng các điều kiện cần thiết** thay vì tải nhiều bản ghi rồi lọc/sort ở memory.

### 7.1. MongoDB Java Sync Driver

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;

import java.util.ArrayList;
import java.util.List;

List<Document> recentOrders(
        MongoCollection<Document> collection,
        String tenantId,
        String customerId) {
    return collection.find(Filters.and(
            Filters.eq("tenantId", tenantId),
            Filters.eq("customerId", customerId)))
        .sort(Sorts.orderBy(
            Sorts.descending("createdAt"),
            Sorts.descending("_id")))
        .limit(20)
        .into(new ArrayList<>());
}
~~~

Với index `(tenantId ASC, customerId ASC, createdAt DESC, _id DESC)`, đoạn code có truy vấn phù hợp về mặt cấu trúc. Nhưng phải kiểm tra `explain`: thêm projection, collation, sharding hoặc thay filter có thể làm plan khác đi. Không nên gọi `find({})` rồi dùng Java `stream().sorted()` trên toàn collection.

### 7.2. Cassandra Java Driver

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.Row;
import java.util.ArrayList;
import java.util.List;
import java.util.UUID;

final class CassandraRecentOrderReader {
    private final CqlSession session;
    private final PreparedStatement query;

    CassandraRecentOrderReader(CqlSession session) {
        this.session = session;
        this.query = session.prepare(
            "SELECT order_id, created_at, status, total " +
            "FROM orders_by_customer_month " +
            "WHERE tenant_id = ? AND customer_id = ? " +
            "AND bucket_month = ? LIMIT 20"
        );
    }

    List<Row> get(String tenantId, UUID customerId, String bucketMonth) {
        var rows = session.execute(
            query.bind(tenantId, customerId, bucketMonth)
        );
        List<Row> result = new ArrayList<>();
        for (Row row : rows) result.add(row);
        return result;
    }
}
~~~

Ví dụ trả về `Row` để làm rõ cách truy cập; trong ứng dụng thật nên map ra DTO và tránh để lớp domain phụ thuộc CQL driver. `PreparedStatement` được chuẩn bị một lần. Ở đây mỗi query là một **bucket**; muốn 20 đơn xuyên tháng, service phải điều phối các bucket và giữ cursor, không nghĩ `get()` đã trả 20 đơn mới nhất toàn bộ lịch sử.

### 7.3. Redis với Lettuce

~~~java
// redis: StatefulRedisConnection<String, String> đã kết nối.
String zsetKey = "orders:recent:" + tenantId + ":" + customerId;
List<String> recentIds = redis.sync().zrevrange(zsetKey, 0, 19);
// Bước sau: đọc các Hash/String theo ID, kiểm tra cache miss/stale index,
// thực hiện mapping DTO và tôn trọng TTL/điều kiện tenant.
~~~

`ZREVRANGE` là API/lệnh truyền thống của Redis cho thứ tự giảm dần; cần đối chiếu phiên bản client/server, có thể dùng lệnh `ZRANGE ... REV` khi hỗ trợ. Đoạn này **chỉ lấy ID từ index**; chưa chứng minh Hash của mọi ID còn tồn tại hoặc index được đồng bộ với nguồn chính.

### 7.4. Neo4j Java Driver

~~~java
import org.neo4j.driver.Values;
import java.util.List;

try (var session = driver.session()) {
    List<String> ids = session.executeRead(tx ->
        tx.run(
            "MATCH (o:Order {tenantId: $tenantId, customerId: $customerId}) " +
            "RETURN o.id AS id, o.createdAt AS createdAt " +
            "ORDER BY o.createdAt DESC, o.id DESC LIMIT 20",
            Values.parameters("tenantId", tenantId, "customerId", customerId)
        ).list(record -> record.get("id").asString())
    );
}
~~~

Biến `driver` đại diện cho `org.neo4j.driver.Driver` đã được khởi tạo và tái sử dụng. Với production, cần xác định index/constraint, dùng `PROFILE` cho đúng Cypher, kiểm tra số relationship nếu có traversal và xử lý retry/timeout. Việc code đặt `ORDER BY` không bảo đảm planner có thể trả kết quả mà không sort.

## 8. Giới hạn của việc thêm chỉ mục: cái giá của mỗi đường đọc

Một index mới có thể tăng tốc một kiểu query nhưng cũng phải được **xây dựng, cập nhật, lưu trữ và phục hồi**. Khi dữ liệu thay đổi, các mục trong index cần phản ánh thay đổi đó, dù việc thực thi cụ thể khác nhau giữa MongoDB, Redis, Cassandra và Neo4j.

| Chi phí / rủi ro | Vì sao xảy ra | Cách đánh giá |
| --- | --- | --- |
| **Write amplification** | Thêm/sửa/xóa bản ghi phải tác động đến nhiều cấu trúc index | Đo throughput và p95/p99 ghi khi có/không có index |
| **Dung lượng lưu trữ/RAM** | Index chứa khóa, tham chiếu, metadata và dữ liệu phụ | Đo kích thước index, memory pressure, page cache và eviction |
| **Index build/backfill** | Tạo index trên dữ liệu lớn cần quét/xây cấu trúc, dùng I/O và CPU | Đo thời gian xây dựng, tải cluster và tình trạng index sẵn sàng |
| **Tài nguyên bảo trì** | Update, delete, TTL, compaction hoặc cập nhật cấu trúc phụ sinh công việc | Theo dõi compaction/tombstone ở Cassandra, cache/stale index ở Redis và metrics database |
| **Planner không chọn index** | Scan khác có thể rẻ hơn; điều kiện/sort/collation không khớp | Xem `explain`/`PROFILE` và thống kê thực |
| **Fan-out giữa shard/partition** | Chỉ mục cục bộ không tự xác định đúng node cần đọc | Đo số shard/partition/node được truy vấn và thời gian mạng |
| **Bùng nổ tổ hợp index** | Mỗi tổ hợp filter + sort có một đường truy cập riêng | Gộp workload, loại index trùng/không dùng và cân nhắc mô hình đọc khác |
| **Rủi ro migration** | Phiên bản code cũ/mới cùng đọc/ghi khi tạo hoặc đổi index/schema | Dùng rollout và kế hoạch backfill/rollback, kiểm tra dữ liệu thực |

Ví dụ một endpoint có 4 bộ lọc tùy chọn (`status`, `channel`, `region`, `paymentMethod`) và 3 cách sort. Nếu cố tạo index cho **mọi tổ hợp**, số lượng index có thể phình lên nhanh chóng; mỗi insert và mỗi lần đổi status lại phải bảo trì nhiều cấu trúc. Thay vào đó, hãy thống kê tổ hợp được gọi nhiều nhất, yêu cầu latency, số bản ghi khớp và giới hạn trang thực tế.

### 8.1. Một index “đẹp” trong staging có thể kém trong production

Staging thường có dữ liệu đều, ít khách hàng và nhiều bộ nhớ rảnh. Production có thể có một tenant chiếm phần lớn đơn hàng hoặc một trạng thái chiếm 95% bản ghi trong khoảng thời gian cao điểm. Các thống kê và kế hoạch query của production khác staging, dẫn đến chi phí thực tế khác.

Thử tải nên mô phỏng **skew**: khách bình thường có 100 đơn, khách lớn có một triệu đơn; số đơn trạng thái `NEW` biến đổi theo giờ; truy vấn trang đầu và trang sâu; nhiều request đồng thời. Chỉ đo trung bình của vài query nhanh không phát hiện vấn đề ở p99.

### 8.2. Secondary index không tự sửa mô hình dữ liệu sai

- Trong MongoDB sharding, index trên `createdAt` không tự thay thế một shard key phù hợp.
- Trong Redis, Sorted Set phụ vẫn cần đồng bộ với Hash/String gốc và giải quyết TTL/eviction.
- Trong Cassandra, index trên `status` không tự phân mảnh lại hot partition và không tạo thứ tự toàn cluster.
- Trong Neo4j, index trên `Customer.id` không làm một node có hàng triệu relationship trở nên nhỏ hơn.

Nếu một truy vấn cần quét quá nhiều dữ liệu do access pattern không tương thích, giải pháp có thể là **thay mô hình lưu trữ, lưu projection theo cách đọc, precompute aggregation hoặc thay hợp đồng API**, chứ không phải thêm một index nữa.

## 9. Đo lường và ra quyết định thêm chỉ mục

Một quy trình thiết kế nên bắt đầu từ **câu hỏi nghiệp vụ → truy vấn thật → plan → phép đo → đánh đổi**.

### Bước 1: Mô tả đúng hình dạng truy vấn

Với từng API, ghi:

~~~text
API: GET /customers/{customerId}/orders
Required predicates: tenantId = ?, customerId = ?
Optional predicate: status = ?
Sort: createdAt DESC, orderId DESC
Page size: 20 (max 100)
Page model: keyset cursor
Expected data: 100..1,000,000 orders/customer; highly skewed
Consistency: theo hợp đồng đọc sau ghi của sản phẩm
Latency target: p95 và p99 do hệ thống đặt, không tự suy từ database
~~~

Đừng chỉ ghi “lọc theo customer”. Thiếu sort, limit, kiểu phân trang và độ lệch dữ liệu sẽ dẫn đến index không phục vụ được phần tốn kém nhất.

### Bước 2: Chọn đường truy cập chính theo từng kho

| Hệ | Đường truy cập nên xem đầu tiên | Khi nào cần giải pháp khác |
| --- | --- | --- |
| MongoDB | Compound index có equality prefix và sort fields phù hợp | Thiếu shard key, nhiều filter động, projection quá rộng hoặc sort không được hỗ trợ |
| Redis | Key lookup + Sorted Set/structure phụ đúng kiểu đọc | Nhiều tổ hợp lọc, yêu cầu tìm kiếm linh hoạt, chỉ mục phụ tốn RAM/đồng bộ |
| Cassandra | Partition key + clustering order theo access pattern | Query không biết đủ partition key, fan-out lớn, hot/wide partition |
| Neo4j | Range/appropriate index để định vị node, đo traversal và sort | Supernode, pattern nhiều bước, scan rất rộng hoặc nhu cầu tổng hợp thời gian |

### Bước 3: Đo trước và sau

Với MongoDB dùng `explain("executionStats")`, với Neo4j dùng `PROFILE`; Cassandra cần tracing/metrics/query shape và giám sát partition/replica theo phiên bản; Redis đo thời gian lệnh, kích thước key, memory và round trip, kết hợp công cụ quan sát có sẵn. Không mặc định có cùng một kiểu plan thống nhất giữa bốn hệ.

Giữ nguyên dataset, load pattern và môi trường khi so sánh. Đo cả:

1. **Read latency** ở p50/p95/p99 và số request timeout.
2. **Write/update/delete latency**, throughput, index maintenance, compaction/replication.
3. **Bộ nhớ/dung lượng**, số key/partition/index entry và thời gian build.
4. **Kết quả đúng**: thứ tự, trường hợp timestamp bằng nhau, pagination và tính nhất quán khi dữ liệu mới được ghi.

Nếu một index giúp giảm p95 của endpoint từ 200 ms xuống 30 ms nhưng làm p99 ghi tăng gấp nhiều lần và gây nghẽn cluster khi tạo mới, cần cân nhắc lại yêu cầu ưu tiên của hệ. Hiệu quả phải được xét **trên toàn workload**, không chỉ một truy vấn đơn lẻ.

### Bước 4: Ghi lại quyết định và ngưỡng cần quan sát

Ghi lý do chọn index, câu truy vấn đại diện, số liệu trước/sau, chi phí duy trì, giới hạn kích thước và cách rollback. Với các index có nhiệm vụ phục vụ nhiều API, tránh xóa chỉ vì một đường query không dùng; cần rà soát phụ thuộc trong toàn service.

Nếu một index đang được xây dựng, **không chuyển traffic quan trọng sang index cho tới khi xác minh index đã sẵn sàng** theo cơ chế của từng hệ. Một số thao tác tạo/sửa index trên dữ liệu lớn có thể làm tăng tải hoặc ảnh hưởng truy vấn trong quá trình backfill.

## 10. Những nhận định thường sai

**“Trường có cardinality cao luôn nên được index.”** Cardinality cao có thể giúp tìm theo trường đó, nhưng index vô ích nếu query không dùng trường hoặc workload chủ yếu sắp xếp theo tiêu chí khác. Khả năng tránh sort và giới hạn phạm vi quét cũng quan trọng.

**“Một compound index gồm đủ các field sẽ phục vụ mọi thứ tự lọc.”** Thứ tự cột, equality prefix, range, sort direction, collation, khả năng multikey và query planner quyết định việc index có phù hợp hay không. Thay vị trí `status` có thể cải thiện query có lọc status nhưng làm yếu query không lọc.

**“LIMIT 20 nghĩa là chỉ đọc 20 hàng.”** Database có thể phải xem rất nhiều hàng/index entries rồi lọc hoặc sort mới lấy được 20. Với Cassandra truy vấn fan-out hoặc Neo4j traversal rộng, chi phí trước LIMIT có thể vẫn rất lớn.

**“Thêm index giải quyết hot partition.”** Index thường không thay partition key và topology của dữ liệu gốc. Hot partition cần cân nhắc bucketing, striping, phân rã aggregate hoặc đổi access pattern.

**“Index phụ luôn cập nhật nguyên tử với dữ liệu gốc.”** Đây là giả định nguy hiểm khi ứng dụng **tự duy trì** Sorted Set/Hash trong Redis hoặc nhiều bảng truy vấn trong Cassandra. Cần mô tả ranh giới giao dịch, retry, sự kiện bị lặp và cơ chế sửa lệch.

**“Thứ tự theo thời gian là đủ cho phân trang.”** Timestamp có thể trùng; phải thêm tie-breaker ổn định và dùng nó trong cả sort lẫn cursor. Dù có tie-breaker, danh sách được sửa liên tục vẫn có thể thay đổi giữa các trang.

**“Dùng index là luôn nhanh hơn scan.”** Với dữ liệu nhỏ hoặc filter rất ít chọn lọc, sequential/collection scan có thể rẻ hơn nhiều lần truy cập rời rạc theo index. Hãy để phép đo và planner thực tế quyết định.

## 11. Bài tập thiết kế và kiểm thử

Một ứng dụng bán hàng Java lưu **10 triệu đơn hàng**. Các endpoint:

1. `GET /orders/{orderId}`: tìm một đơn theo ID.
2. `GET /customers/{customerId}/orders?status=NEW`: lấy 20 đơn mới nhất của một khách, có phân trang.
3. `GET /tenants/{tenantId}/orders?from=...&to=...`: thống kê theo khoảng thời gian một tenant.
4. `GET /orders/trending`: danh sách 20 đơn có giá trị cao nhất trong 24 giờ.

Hãy thực hiện:

- **Vẽ access-pattern matrix** gồm khóa đầu vào, filter, sort, page size, số bản ghi ước lượng, độ trễ mục tiêu và mức nhất quán.
- **Với MongoDB**, đề xuất tối đa vài compound index thực sự phục vụ các endpoint quan trọng; chỉ ra index nào hỗ trợ sort và trường nào khiến query phải đọc document. Viết `explain("executionStats")` cho ít nhất hai query và nêu chỉ số quyết định.
- **Với Redis**, chọn key/Hash/Sorted Set cho một hoặc hai đường đọc phù hợp, tính chi phí giữ một cấu trúc index cho mỗi customer/status, xác định cách xử lý stale index, TTL và tải vào cùng hash slot.
- **Với Cassandra**, thiết kế bảng theo `orderId` và bảng theo `(tenantId, customerId, bucket)`; thử bài toán status và báo cáo toàn tenant để nhận ra số bảng, fan-out và trách nhiệm đồng bộ.
- **Với Neo4j**, chọn constraint/index cho ID nghiệp vụ và một đường tìm kiếm Order, chạy `PROFILE`; đo chi phí của truy vấn bắt đầu từ Customer khi một khách có hàng triệu relationship.
- **So sánh phép đo trước/sau** trên dữ liệu phân bố lệch, với 20 request đồng thời và kịch bản thêm đơn mới trong lúc người dùng phân trang. Xem cả read latency, write latency, độ chính xác và chi phí lưu trữ.

Không có một bộ index đúng duy nhất nếu chưa biết tỷ lệ dùng các endpoint, kích thước dữ liệu và mức tải. Nếu `trending` chiếm 1% request nhưng cần đọc hàng triệu bản ghi để tính, có thể đáng xây projection/precompute chuyên biệt. Nếu một endpoint ít dùng và đã đáp ứng SLA, tạo thêm index lớn có thể không đáng.

## 12. Kết luận kỹ thuật

Độ chọn lọc giúp dự đoán **bao nhiêu dữ liệu được giữ lại sau lọc**, còn thứ tự sắp xếp quyết định **có phải đọc và sort một tập lớn trước khi trả trang nhỏ hay không**. Chỉ mục tốt là chỉ mục khớp đường truy cập thật và có lợi ròng sau khi tính đến chi phí ghi, cập nhật, dung lượng, phân phối dữ liệu và khả năng phục hồi.

Trong MongoDB, ưu tiên đo **compound index, query planner và sharding**; trong Redis, xem **key, Sorted Set và tính nhất quán của index phụ**; trong Cassandra, bắt đầu từ **partition key và clustering order**; trong Neo4j, đánh giá **index tại điểm bắt đầu, số relationship phải duyệt và chi phí Sort**. Với ứng dụng Java, hãy thể hiện filter/sort/cursor trong API và repository một cách tường minh, kiểm chứng bằng kế hoạch thực thi cùng số liệu gần production, rồi mới quyết định thêm, sửa hoặc loại bỏ chỉ mục.
