# Chỉ mục phụ, chỉ mục ghép và khả năng hỗ trợ từng mẫu truy vấn

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt khóa truy cập chính, **chỉ mục phụ** (*secondary index*), **chỉ mục ghép** (*compound/composite index*) và mô hình đọc được thiết kế riêng.
- Chuyển một yêu cầu nghiệp vụ thành **mẫu truy vấn cụ thể**: lọc theo trường nào, sắp xếp ra sao, giới hạn kết quả và yêu cầu độ mới thế nào.
- Thiết kế và kiểm tra chỉ mục phù hợp trên **MongoDB, Redis, Cassandra và Neo4j**, nhận diện giới hạn riêng của từng mô hình document, key-value, wide-column và graph.
- Giải thích thứ tự trường trong chỉ mục ghép, chi phí của phép lọc theo khoảng, độ chọn lọc, phân vùng và truy vấn duyệt quan hệ.
- Sử dụng công cụ giải thích kế hoạch thực thi, số liệu thực đo và hợp đồng truy vấn Java để quyết định thêm, bỏ hoặc thay đổi chỉ mục.

## 1. Bắt đầu từ câu hỏi cần trả lời

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java đọc và ghi với MongoDB, Redis, Cassandra, Neo4j. Mỗi hệ có cấu trúc lưu trữ khác nhau, nhưng câu hỏi cần giải quyết giống nhau: **với một mẫu truy vấn cụ thể, hệ thống có đường tìm đến đúng dữ liệu mà không phải xem qua quá nhiều bản ghi không liên quan hay không?**

Hãy xét ứng dụng quản lý đơn hàng đa tenant:

~~~json
{
  "id": "o-101",
  "tenantId": "shop-a",
  "orderNo": "SO-2026-0101",
  "customerId": "c-21",
  "status": "PAID",
  "createdAt": "2026-11-29T08:30:00Z",
  "totalAmount": 780000,
  "tags": ["fragile", "priority"]
}
~~~

Nghiệp vụ thường có những câu hỏi khác nhau:

| Mã truy vấn | Mẫu truy vấn | Kết quả cần | Gợi ý đường truy cập |
| --- | --- | --- | --- |
| Q1 | Lấy một đơn theo `tenantId + id` | Một đơn hoặc không có | ID/khóa chính |
| Q2 | Tìm một đơn theo `tenantId + orderNo` | Một đơn hoặc xung đột dữ liệu | Chỉ mục duy nhất theo khóa nghiệp vụ |
| Q3 | Danh sách đơn `PAID` của tenant, mới nhất trước, lấy 20 đơn | Danh sách có thứ tự, phân trang | Chỉ mục ghép theo lọc + sắp xếp |
| Q4 | Đơn của một khách hàng trong 30 ngày | Danh sách giới hạn theo thời gian | Chỉ mục ghép hoặc bảng đọc riêng |
| Q5 | Tìm đơn có tag `priority` và lọc theo tenant | Danh sách | Chỉ mục đa giá trị hoặc cấu trúc tìm kiếm |
| Q6 | Tìm mã lỗi/từ khóa trong ghi chú đơn | Tài liệu được xếp hạng | Chỉ mục tìm kiếm toàn văn |
| Q7 | Tìm những đơn liên quan đến một tuyến vận chuyển | Tập node/quan hệ | Duyệt đồ thị từ node có chỉ mục |

Một chỉ mục phù hợp với Q1 không nhất thiết giúp được Q3 hoặc Q6. **“Có index” không đồng nghĩa “truy vấn sẽ nhanh”**. Truy vấn còn phụ thuộc kích thước dữ liệu, phân bố giá trị, độ chọn lọc của điều kiện, thứ tự sắp xếp, số bản ghi trả về và chi phí mạng.

### 1.1. Một query pattern phải ghi đủ điều kiện

Trước khi tạo chỉ mục, nên mô tả từng đường đọc bằng bộ thông tin:

~~~text
Operation: orders.list_paid_by_tenant
Input: tenantId, status=PAID, cursor, limit<=20
Filter: tenantId = ?, status = ?
Order: createdAt DESC, id ASC
Projection: id, orderNo, createdAt, totalAmount
Expected volume: số đơn của mỗi tenant, số bản ghi PAID
SLA: p95 mục tiêu trên tải production
Consistency: có cần thấy đơn vừa ghi ngay hay chấp nhận độ trễ?
Authorization: tenant lấy từ security context
~~~

Thông tin này quyết định cách tổ chức chỉ mục và mô hình dữ liệu. Thiếu tiêu chí **thứ tự**, thiết kế có thể lọc được bản ghi nhưng vẫn cần sắp xếp nhiều bản ghi trong bộ nhớ. Thiếu **phân vùng**, một tenant lớn có thể làm đường truy cập quá tải. Thiếu **độ mới**, ứng dụng có thể dùng một projection chưa cập nhật để kiểm tra trạng thái nghiệp vụ quan trọng.

## 2. Bốn khái niệm không nên nhầm lẫn

### 2.1. Khóa truy cập chính

Khóa chính hoặc cấu trúc truy cập mặc định giúp hệ thống tìm dữ liệu theo cách mà engine được tối ưu:

- MongoDB có chỉ mục duy nhất trên `_id` của mỗi collection.
- Redis tra cứu trực tiếp bằng một **key**; đây là đường truy cập cơ bản của mô hình key-value.
- Cassandra phân phối dữ liệu theo **partition key** và sắp xếp bên trong partition theo **clustering columns**.
- Neo4j dùng nhãn, thuộc tính và quan hệ; ứng dụng nên có thuộc tính định danh ổn định cùng constraint/index thích hợp để tìm node xuất phát.

Khái niệm **khóa nghiệp vụ** (`orderNo`) không mặc nhiên là khóa vật lý (`_id`, partition key hoặc Redis key). Chúng có thể cần một bước ánh xạ.

### 2.2. Chỉ mục phụ

**Chỉ mục phụ** cung cấp thêm đường truy cập theo một thuộc tính khác với đường truy cập chính. Ví dụ, MongoDB có chỉ mục trên `customerId`; Neo4j có range index trên `Customer.email`; Redis có thể duy trì set ánh xạ category đến các ID hoặc sử dụng Search index khi tính năng tìm kiếm được bật.

Chỉ mục phụ thường tăng tốc truy vấn thích hợp, nhưng phải trả chi phí: thêm dung lượng, bộ nhớ/cache cho index, công việc cập nhật khi ghi và đôi khi chi phí đồng bộ lại. Trong Cassandra, “secondary index” còn có những giới hạn riêng do phân tán dữ liệu theo partition; không được suy luận giống MongoDB chỉ vì cùng tên gọi.

### 2.3. Chỉ mục ghép

**Chỉ mục ghép** sử dụng nhiều trường, ví dụ:

~~~text
(tenantId, status, createdAt DESC, id ASC)
~~~

Một thiết kế ghép hiệu quả thường đặt các trường **so sánh bằng** đang được dùng chung làm phần đầu, sau đó cân nhắc trường **sắp xếp/phạm vi** theo mẫu truy vấn. Nhưng quy tắc này phải được kiểm chứng theo engine; thứ tự khóa ở MongoDB B-tree, partition/clustering của Cassandra và composite range index của Neo4j có semantics khác nhau.

### 2.4. Mô hình đọc riêng hoặc chỉ mục chuyên biệt

Không phải mọi câu hỏi đều được giải tốt bằng một secondary index. Ví dụ:

- Redis có thể dùng **sorted set** để duy trì bảng xếp hạng theo thời gian, vì Redis core không tự lập chỉ mục mọi trường trong JSON string.
- Cassandra có thể cần **bảng `orders_by_customer_day`** bên cạnh `orders_by_id` để tra theo khách hàng/ngày mà không lọc toàn bộ partition.
- MongoDB hoặc engine tìm kiếm chuyên biệt có thể cần **text index** hoặc search index khi câu hỏi là tìm kiếm nội dung tự do.
- Neo4j thường phát huy ưu thế khi **bắt đầu tại một node đã tìm nhanh** rồi duyệt quan hệ, thay vì thêm một property index cho mọi bước duyệt.

~~~mermaid
flowchart TD
    Business[Query từ nghiệp vụ] --> Shape[Filter, sort, limit, consistency]
    Shape --> Choose{Đường truy cập khả thi?}
    Choose -->|Khóa chính| Primary[Primary key / partition lookup]
    Choose -->|Thuộc tính có index| Secondary[Secondary / compound index]
    Choose -->|Mẫu truy vấn khác| Projection[Read model / search index]
    Primary --> Measure[Đo plan và latency]
    Secondary --> Measure
    Projection --> Measure
~~~

## 3. Độ chọn lọc và thứ tự trường của chỉ mục ghép

### 3.1. Lọc bằng, lọc khoảng và sắp xếp

Đối với một B-tree compound index, ba loại điều kiện phổ biến là:

1. **Equality:** `tenantId = 'shop-a'`, `status = 'PAID'`.
2. **Range:** `createdAt >= from`, `amount BETWEEN min AND max`.
3. **Sort:** `ORDER BY createdAt DESC, id ASC`.

Giả sử MongoDB có index:

~~~text
(tenantId ASC, status ASC, createdAt DESC, _id ASC)
~~~

Truy vấn **Q3** lọc `tenantId`, `status` bằng giá trị cụ thể và sắp xếp theo `createdAt DESC, _id ASC`. Đây là ứng viên tốt vì engine có thể đi đến vùng key tương ứng rồi đọc theo thứ tự mong muốn, tránh phải sắp xếp toàn bộ tập lớn.

Ngược lại, truy vấn chỉ có `status = 'PAID'` không dùng trường đầu `tenantId` thường khó khai thác index đó hiệu quả. MongoDB có thể chọn kế hoạch khác tùy phiên bản và thống kê, nhưng **không nên thiết kế hệ thống dựa trên giả định rằng một index ghép giúp mọi tập con của trường**.

Truy vấn theo `tenantId` đơn lẻ có thể sử dụng **tiền tố bên trái** của index, nhưng nếu tenant có hàng triệu đơn, việc phải quét nhiều key vẫn tốn chi phí.

### 3.2. Độ chọn lọc là tương đối với dữ liệu

Giả sử 99% đơn hàng có `status = 'PAID'`: một index chỉ trên `status` có thể không giúp lọc đáng kể. Nếu chia theo tenant rồi sắp xếp mới nhất, index ghép `(tenantId, status, createdAt)` có thể phù hợp hơn.

Ngược lại, một điều kiện có giá trị cực hiếm như `riskFlag = 'CRITICAL'` có thể hữu ích với index đơn hoặc partial index nếu có truy vấn thường xuyên theo trường đó. Quyết định không chỉ dựa vào **số giá trị khác nhau** của trường; còn phải xét phân bố lệch, tỷ lệ query, số bản ghi trả về, sort và chi phí duy trì index.

Một index chỉ chứa vài bản ghi cần thiết có thể giúp query nhanh nhưng lại tiêu tốn nhiều bộ nhớ trên hệ thống có lưu lượng ghi rất cao. Vì vậy cần cân bằng **tốc độ đọc** và **chi phí ghi**.

### 3.3. Chỉ mục không thay thế điều kiện phân trang

Ngay cả khi query có index, trả 500.000 bản ghi qua mạng vẫn tốn thời gian. Luôn xác định `LIMIT` và trường hợp cần phân trang. Nếu dữ liệu thay đổi liên tục, **keyset/cursor pagination** trên thứ tự ổn định thường đáng cân nhắc hơn offset rất lớn.

Với thứ tự `createdAt DESC, id ASC`, cursor cần lưu **cả hai giá trị** để tránh bỏ hoặc lặp bản ghi có cùng thời điểm tạo.

## 4. MongoDB: chỉ mục ghép theo mẫu truy vấn

### 4.1. Một thiết kế cho danh sách đơn hàng

Giả định collection `orders` dùng `_id` là ID duy nhất, `createdAt` lưu BSON Date và có tenant trong mọi document:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: 1 },
  { name: "tenant_status_created_id" }
);
~~~

Query Q3:

~~~javascript
db.orders.find(
  { tenantId: "shop-a", status: "PAID" },
  { _id: 1, orderNo: 1, createdAt: 1, totalAmount: 1 }
).sort({ createdAt: -1, _id: 1 }).limit(20);
~~~

Index này có cấu trúc phù hợp với hai equality filter và thứ tự sắp xếp. Tuy nhiên, projection có `orderNo`, `totalAmount` là những trường **không có trong index**, nên thường vẫn cần fetch document. Điều đó không đồng nghĩa query kém; **covered query** chỉ có lợi khi giảm truy xuất document đủ nhiều để bù chi phí tăng kích thước index.

Đọc theo mã nghiệp vụ cần bất biến “mã đơn duy nhất trong tenant”, nên thiết kế index riêng:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderNoCanonical: 1 },
  { name: "uniq_tenant_order_no", unique: true }
);
~~~

Khi tạo chỉ mục duy nhất, dữ liệu đang có không được chứa bản ghi vi phạm phạm vi khóa. Với các field có thể thiếu/null hoặc soft delete, cần xác định kỹ quy tắc uniqueness, `partialFilterExpression` và collation nếu có; không thêm `unique: true` mà chưa quyết định trường hợp vắng dữ liệu.

### 4.2. Keyset pagination theo đúng thứ tự

Giả sử page trước kết thúc ở thời điểm `2026-11-29T08:00:00Z` và `_id = "o-101"`. Để lấy trang sau theo `createdAt DESC, _id ASC`:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  $or: [
    { createdAt: { $lt: ISODate("2026-11-29T08:00:00Z") } },
    {
      createdAt: ISODate("2026-11-29T08:00:00Z"),
      _id: { $gt: "o-101" }
    }
  ]
}).sort({ createdAt: -1, _id: 1 }).limit(20);
~~~

Điều kiện phân trang là phép so sánh từ điển theo cặp `(createdAt DESC, _id ASC)`. Cursor cần được tạo từ bản ghi cuối của trang trước, giữ cùng filter và cùng thứ tự. Trong sản xuất, kiểm tra execution plan để chắc truy vấn `$or` không gây chi phí ngoài dự kiến, và định nghĩa mức độ ổn định mong đợi khi bản ghi mới xuất hiện giữa hai trang.

### 4.3. Chỉ mục phụ và multikey

Index đơn cho truy vấn Q4:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, createdAt: -1 }
);
~~~

Query tương ứng:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "c-21",
  createdAt: {
    $gte: ISODate("2026-11-01T00:00:00Z"),
    $lt: ISODate("2026-12-01T00:00:00Z")
  }
}).sort({ createdAt: -1 }).limit(50);
~~~

Với mảng `tags`, MongoDB có **multikey index** khi index trường array:

~~~javascript
db.orders.createIndex({ tenantId: 1, tags: 1 });

db.orders.find({
  tenantId: "shop-a",
  tags: "priority"
}).limit(50);
~~~

Multikey index mở ra đường lọc theo phần tử array, nhưng không phải mọi tổ hợp nhiều trường array đều được phép hoặc có kế hoạch tối ưu giống index scalar. Mảng lớn làm tăng số index entries; kết hợp với sort, `$elemMatch`, hoặc nhiều trường array cần kiểm tra giới hạn và execution plan.

### 4.4. Partial index, TTL và tìm kiếm văn bản là các trường hợp riêng

Nếu hệ thống chỉ thường xuyên hỏi các đơn `OPEN`, partial index có thể giảm số bản ghi cần lập chỉ mục:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1 },
  {
    name: "tenant_open_created",
    partialFilterExpression: { status: "OPEN" }
  }
);
~~~

Query phải chứa điều kiện tương ứng hoặc đủ để optimizer chứng minh tập kết quả nằm trong tập được lập chỉ mục; nếu không, partial index có thể không được sử dụng vì sẽ bỏ sót dữ liệu.

**TTL index** phục vụ chính sách xóa theo thời gian, không phải thay cho một index ghép phục vụ mọi sort/range query. TTL xóa bất đồng bộ; không dùng thời điểm TTL làm mốc xóa chính xác từng giây.

**Text index** phục vụ truy vấn từ khóa `$text`; MongoDB Search/Atlas Search là năng lực tìm kiếm chuyên biệt với mô hình index và cách truy vấn khác. Đừng mong compound B-tree index trên `description` tự hỗ trợ đầy đủ việc phân tích từ, xếp hạng độ liên quan hoặc tìm từ gần nghĩa.

### 4.5. Kiểm tra bằng `explain`

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID"
}).sort({ createdAt: -1, _id: 1 })
  .limit(20)
  .explain("executionStats");
~~~

Khi đọc kết quả, tập trung vào:

- **winningPlan**: optimizer chọn chỉ mục và loại scan nào? Có stage sort không?
- **totalKeysExamined** và **totalDocsExamined**: phải xem bao nhiêu index key/document để trả được bao nhiêu kết quả?
- **nReturned**: có khớp số mong đợi không?
- **executionTimeMillis**: đo trong môi trường thử nghiệm; cần đo thêm latency end-to-end dưới tải.

Các stage hiển thị cụ thể thay đổi theo engine và phiên bản. `IXSCAN` không tự đồng nghĩa tốt, `COLLSCAN` cũng không luôn sai trên collection rất nhỏ. Quan trọng là **tỷ lệ công việc so với số kết quả, giới hạn tài nguyên và độ trễ thực tế**.

### 4.6. Khi dùng sharding

Với cluster MongoDB sharded, shard key ảnh hưởng cách truy vấn được định tuyến. Một compound secondary index có thể giúp xử lý trên shard nhưng **không tự biến truy vấn thiếu shard key thành truy vấn một shard**. Cần phân biệt:

1. **Routing:** truy vấn có được gửi tới số shard phù hợp không?
2. **Local indexing:** trên mỗi shard, query có dùng index tốt không?
3. **Merge:** có cần hợp nhất/sort kết quả từ nhiều shard không?

Một thiết kế index tốt trên replica set đơn lẻ cần được đánh giá lại khi dữ liệu được sharding.

## 5. Redis: từ truy cập key đến chỉ mục chủ động

### 5.1. Redis core không tự lập chỉ mục mọi thuộc tính

Giả sử Redis lưu một JSON string:

~~~redis
SET order:shop-a:o-101 "{\"status\":\"PAID\",\"customerId\":\"c-21\"}"
~~~

Truy cập `GET order:shop-a:o-101` rất trực tiếp, nhưng muốn hỏi “mọi đơn PAID trong shop-a” thì Redis core **không tự hiểu và index field `status`** bên trong JSON string. Duyệt toàn bộ key bằng `KEYS` hoặc `SCAN` rồi `GET` từng key không phải đường truy cập tốt cho API thường xuyên có dữ liệu lớn.

Hai hướng thiết kế thường gặp:

- **Tự duy trì cấu trúc truy cập phụ**, chẳng hạn Set chứa các orderId theo `(tenant, status)` hoặc Sorted Set theo thời điểm.
- **Dùng tính năng tìm kiếm/index** được triển khai trong hệ Redis phù hợp (ví dụ Redis Query Engine/RediSearch), với schema và query language riêng.

### 5.2. Set và Sorted Set làm index có chủ đích

Ví dụ với một tenant và trạng thái:

~~~redis
SET order:shop-a:o-101 "{\"status\":\"PAID\"}"
SADD orders:shop-a:status:PAID o-101
SADD orders:shop-a:status:PAID o-102
SMEMBERS orders:shop-a:status:PAID
~~~

Set phục vụ membership theo status, nhưng `SMEMBERS` không có thứ tự thời gian và có thể trả quá nhiều phần tử. Với Q3 “đơn PAID mới nhất”, Sorted Set phù hợp hơn:

~~~redis
ZADD orders:shop-a:status:PAID:by-created 1795941000 o-101
ZADD orders:shop-a:status:PAID:by-created 1795941060 o-102
ZREVRANGE orders:shop-a:status:PAID:by-created 0 19 WITHSCORES
~~~

Các timestamp dạng số trong ví dụ chỉ minh họa việc dùng score để sắp xếp; khi triển khai cần bảo đảm đơn vị thời gian và ý nghĩa tie-break. Hai đơn có cùng score được Sorted Set xử lý thứ tự theo member; thứ tự đó không nhất thiết trùng quy tắc `(createdAt DESC, id ASC)` mà API đã công bố. Cần thiết kế rõ khi yêu cầu thứ tự ổn định và cursor.

**Bài toán cập nhật index phụ:** khi đơn đổi từ `PAID` sang `REFUNDED`, ứng dụng phải xóa ID khỏi tập/index cũ và thêm vào tập/index mới, đồng thời cập nhật dữ liệu nguồn. Nếu các thao tác này bị tách rời và một thao tác thất bại, index phụ có thể chứa bản ghi sai. Dùng transaction/script khi tất cả dữ liệu nằm trong Redis và giới hạn triển khai cho phép; khi nguồn là MongoDB/Cassandra, hãy dùng sự kiện đồng bộ có thể retry và đối soát.

### 5.3. Search index trên Hash/JSON khi tính năng hỗ trợ

Với một triển khai Redis có khả năng **FT.CREATE/FT.SEARCH** phù hợp, có thể lập chỉ mục một tập key Hash:

~~~redis
HSET catalog:101 tenant shopa category audio title "Wireless headphones" price 1200000
HSET catalog:102 tenant shopa category video title "Webcam" price 650000

FT.CREATE idx:catalog ON HASH PREFIX 1 catalog: SCHEMA tenant TAG category TAG title TEXT price NUMERIC
~~~

Query minh họa:

~~~redis
FT.SEARCH idx:catalog "(@tenant:{shopa} @category:{audio} @price:[0 2000000] @title:(headphones))" LIMIT 0 10
~~~

Đây là ví dụ dành cho hệ có module/khả năng tìm kiếm tương ứng, **không phải lệnh Redis core có trong mọi bản cài đặt**. Kiểu `TAG`, `TEXT`, `NUMERIC`, cách escape ký tự và cú pháp index cho JSON phụ thuộc schema và phiên bản. Với tiếng Việt, cần kiểm thử tokenizer và tính đúng đắn của tìm kiếm toàn văn; không coi query text đơn giản tương đương phân tích ngôn ngữ hoàn chỉnh.

So với tự duy trì Set/Sorted Set, Search index hỗ trợ lọc nhiều thuộc tính linh hoạt hơn nhưng thêm chi phí index và cấu hình. Quyết định dựa trên độ linh hoạt query, tốc độ ghi, chi phí bộ nhớ, SLA và khả năng vận hành.

### 5.4. TTL, cache miss và tính đúng đắn

Khi key dữ liệu nguồn trong Redis hết TTL, các index tự duy trì bằng Set/Sorted Set **không tự động chắc chắn được dọn** theo cùng nhịp. Một ID trong index phụ có thể trỏ tới key đã biến mất.

Do đó, khi đọc kết quả từ index phụ, ứng dụng phải có chính sách xử lý **dangling ID**, giới hạn số lượng fetch, sửa lỗi index và phân biệt cache miss với nguồn dữ liệu không tồn tại. Redis thường rất phù hợp với cache hoặc mô hình đọc phục vụ tải cụ thể; nếu index phụ phải chính xác tuyệt đối, nên xác định rõ kho nào bảo vệ bất biến nghiệp vụ.

## 6. Cassandra: partition key, clustering key và secondary indexing

### 6.1. Trước hết, thiết kế bảng theo câu hỏi

Cassandra phân phối dữ liệu theo partition key. Vì vậy, đường đọc thường phải bắt đầu từ **partition key cụ thể**, sau đó khai thác sắp xếp của clustering columns.

Ví dụ Q1:

~~~sql
CREATE TABLE orders_by_id (
  tenant_id text,
  order_id text,
  order_no text,
  status text,
  created_at timestamp,
  PRIMARY KEY ((tenant_id, order_id))
);
~~~

~~~sql
SELECT order_no, status, created_at
FROM orders_by_id
WHERE tenant_id = 'shop-a' AND order_id = 'o-101';
~~~

Mẫu `(tenant_id, order_id)` là **partition key ghép**. Mỗi partition tương ứng một đơn theo tổ hợp đó; query biết đầy đủ hai thành phần được định tuyến rõ. Không nên suy luận rằng query chỉ có `tenant_id` sẽ đọc được mọi đơn của tenant một cách tối ưu từ bảng này.

### 6.2. Cần thêm bảng đọc riêng cho danh sách theo thời gian

Đối với Q3 (đơn PAID mới nhất), một bảng khác có thể hữu ích:

~~~sql
CREATE TABLE orders_by_tenant_status_day (
  tenant_id text,
  status text,
  day_bucket date,
  created_at timestamp,
  order_id text,
  order_no text,
  total_amount decimal,
  PRIMARY KEY (
    (tenant_id, status, day_bucket),
    created_at, order_id
  )
) WITH CLUSTERING ORDER BY (
  created_at DESC, order_id ASC
);
~~~

Truy vấn trên một bucket:

~~~sql
SELECT order_id, order_no, created_at, total_amount
FROM orders_by_tenant_status_day
WHERE tenant_id = 'shop-a'
  AND status = 'PAID'
  AND day_bucket = '2026-11-29'
LIMIT 20;
~~~

Nếu cần dữ liệu qua nhiều ngày, ứng dụng cần đọc các bucket theo thứ tự và hợp nhất kết quả có giới hạn; không thể bỏ `day_bucket` mà vẫn mong cùng một câu query đọc tất cả partition bằng đường tối ưu. Kích thước bucket theo ngày chỉ là ví dụ: với tải ít có thể cần bucket lớn hơn, với tenant lớn có thể cần phân vùng nhỏ hơn.

**Khác biệt cốt lõi:** trong MongoDB, một compound secondary index bổ sung thường phục vụ Q3; trong Cassandra, Q3 thường được thiết kế trực tiếp như **bảng đọc theo đường truy vấn**, với partition và clustering columns. Việc có nhiều bảng chứa dữ liệu lặp là đánh đổi có chủ ý để truy vấn phân tán hiệu quả.

### 6.3. Giới hạn của chỉ mục phụ truyền thống

Cassandra có các cơ chế secondary indexing; hành vi và khả năng khác nhau theo phiên bản, bản phân phối và loại index. Các điểm cần hiểu:

- Chỉ mục phụ không tự biến mọi truy vấn tùy ý thành truy vấn có độ phức tạp thấp.
- Truy vấn trên giá trị rất phổ biến hoặc trải rộng nhiều partition có thể phải làm việc trên nhiều node/partition.
- `ALLOW FILTERING` không phải lời giải tổng quát cho việc thiếu đường truy cập; nó có thể dẫn đến quét nhiều dữ liệu và latency khó dự đoán.
- Chỉ mục không thay thế cách thiết kế partition để tránh **wide partition** và **hot partition**.
- Cơ chế **Storage-Attached Index (SAI)** ở các triển khai hỗ trợ cho phép truy vấn qua secondary index hiệu quả hơn trong một số workload; vẫn cần kiểm tra giới hạn, điều kiện query và execution plan/metrics trên phiên bản thực tế.

Ví dụ tạo một chỉ mục SAI ở hệ hỗ trợ cú pháp này:

~~~sql
-- Ví dụ có điều kiện: cần xác nhận engine/version hỗ trợ SAI.
CREATE CUSTOM INDEX orders_status_sai
ON orders_by_id (status)
USING 'StorageAttachedIndex';
~~~

Việc index `status` không bảo đảm query “mọi đơn PAID toàn cluster theo thời gian mới nhất” được trả đúng thứ tự, giới hạn và chi phí như Q3. Những câu hỏi có phân trang/sort cụ thể thường vẫn cần bảng đọc riêng hoặc một engine truy vấn phù hợp.

### 6.4. Chỉ mục ghép Cassandra không giống B-tree ghép

Trong:

~~~sql
PRIMARY KEY ((tenant_id, status, day_bucket), created_at, order_id)
~~~

- `(tenant_id, status, day_bucket)` xác định **một partition**, quyết định vị trí phân phối dữ liệu.
- `created_at, order_id` là **clustering columns**, tổ chức thứ tự bản ghi bên trong partition.
- Thứ tự `DESC, ASC` trong ví dụ định nghĩa cách lưu/truy vấn có thứ tự trong partition.

Nếu bỏ bất kỳ thành phần nào của partition key, query không còn là lookup một partition như thiết kế. Nếu lọc `order_id` mà bỏ `created_at`, cũng không thể mặc định tìm nhanh một hàng cụ thể trong partition đó. Các điều kiện cho clustering columns phải tuân thủ giới hạn CQL theo thứ tự clustering và các phép so sánh được hỗ trợ.

### 6.5. Chi phí đồng bộ nhiều bảng

Giả sử một đơn đổi `status` từ `PAID` sang `REFUNDED`. Nếu có bảng `orders_by_id` và `orders_by_tenant_status_day`, cần cập nhật nội dung chuẩn, xóa hàng khỏi partition status cũ và ghi hàng vào partition status mới. Các bước có thể không hoàn tất đồng thời trong một transaction nghiệp vụ xuyên bảng/partition.

Khi đó cần:

1. Quy định nguồn có thẩm quyền của trạng thái đơn hàng.
2. Thiết kế sự kiện thay đổi có `orderId`, version và trạng thái cũ/mới.
3. Consumer cập nhật bảng đọc an toàn khi nhận lại hoặc nhận sai thứ tự.
4. Có khả năng rebuild/backfill/đối soát các bảng đọc.
5. Giới hạn tombstone, số partition bị chạm và khối lượng dữ liệu nhân bản.

Đừng đánh đổi tính đúng đắn của nghiệp vụ chỉ để có một câu SELECT tiện lợi.

## 7. Neo4j: index giúp tìm node bắt đầu, quan hệ giúp duyệt

### 7.1. Chỉ mục thuộc tính và constraint

Một query graph thường có hai pha:

1. **Tìm node khởi đầu** bằng nhãn và thuộc tính được index.
2. **Duyệt quan hệ** theo pattern để lấy các node liên quan.

Ví dụ tìm khách hàng theo `(tenantId, uid)`:

~~~cypher
CREATE CONSTRAINT customer_uid_by_tenant IF NOT EXISTS
FOR (c:Customer)
REQUIRE (c.tenantId, c.uid) IS UNIQUE;
~~~

Query:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, uid: $customerId})
RETURN c;
~~~

Một uniqueness constraint phù hợp cung cấp cơ sở tìm bằng khóa, đồng thời bảo vệ bất biến không trùng. Khi chỉ cần tăng tốc lọc mà không cần uniqueness, có thể tạo range index theo thuộc tính thích hợp.

### 7.2. Composite range index cho điều kiện đa trường

Ví dụ truy vấn đơn hàng với filter theo tenant, trạng thái và ngày:

~~~cypher
CREATE RANGE INDEX order_lookup IF NOT EXISTS
FOR (o:Order)
ON (o.tenantId, o.status, o.createdAt);
~~~

~~~cypher
MATCH (o:Order)
WHERE o.tenantId = $tenantId
  AND o.status = $status
  AND o.createdAt >= $from
RETURN o.uid AS orderId,
       o.createdAt AS createdAt
ORDER BY o.createdAt DESC
LIMIT $limit;
~~~

Index này là một ứng viên cho điều kiện theo thuộc tính, nhưng việc index có hỗ trợ sắp xếp, lọc phạm vi, covering và lựa chọn kế hoạch cụ thể cần xác minh bằng `EXPLAIN`/`PROFILE` trên phiên bản Neo4j đang dùng. Không mặc định composite index trong Neo4j tuân thủ mọi quy tắc tiền tố và sort giống MongoDB.

### 7.3. Khi truy vấn graph dựa vào quan hệ

Ví dụ hỏi “các đơn của khách hàng c-21”:

~~~cypher
MATCH (c:Customer {tenantId: $tenantId, uid: $customerId})
MATCH (c)-[:PLACED]->(o:Order)
WHERE o.tenantId = $tenantId
RETURN o.uid AS orderId, o.createdAt AS createdAt
ORDER BY o.createdAt DESC
LIMIT $limit;
~~~

Nếu bắt đầu nhanh từ `Customer`, engine có thể duyệt các quan hệ `PLACED` của node này. Chỉ mục trên `Order.customerId` không nhất thiết là yếu tố chính, bởi đường truy cập đã được biểu diễn bằng quan hệ. Tuy nhiên, nếu một khách hàng có hàng triệu đơn, thao tác duyệt rồi sort vẫn có thể tốn kém. Lúc đó cân nhắc phạm vi thời gian, mô hình quan hệ, phân trang hoặc projection/đường đọc khác.

**Một index cho node không tự làm mọi graph traversal nhanh.** Độ sâu duyệt, fan-out, loại quan hệ, số node trung gian và các predicate sau khi duyệt có thể quyết định chi phí thực.

### 7.4. Index chuyên biệt

Neo4j có những họ index phục vụ truy vấn khác nhau, tùy phiên bản như:

- **Range index:** điều kiện bằng, so sánh khoảng trên thuộc tính phù hợp.
- **Text index:** một số kiểu tìm kiếm chuỗi và predicate văn bản.
- **Full-text index:** tìm từ khóa với phân tích văn bản và scoring; query không tương đương hoàn toàn với equality trên thuộc tính.
- **Point index:** phép truy vấn dựa trên dữ liệu không gian phù hợp.
- **Vector index:** lân cận tương đồng của embedding trong các phiên bản hỗ trợ.

Không cố ép mọi truy vấn text, địa lý hay similarity vào composite range index. Index chuyên biệt có thể có query API, cách cập nhật và tiêu chí đánh giá riêng.

### 7.5. Kiểm tra bằng kế hoạch thực thi

~~~cypher
EXPLAIN
MATCH (c:Customer {tenantId: $tenantId, uid: $customerId})
MATCH (c)-[:PLACED]->(o:Order)
RETURN o.uid
LIMIT $limit;
~~~

Khi chạy thực nghiệm:

~~~cypher
PROFILE
MATCH (c:Customer {tenantId: $tenantId, uid: $customerId})
MATCH (c)-[:PLACED]->(o:Order)
RETURN o.uid
LIMIT $limit;
~~~

`EXPLAIN` cho biết plan dự kiến mà không chạy truy vấn; `PROFILE` thực thi để thu thập số liệu, nên phải cẩn thận với câu lệnh có tác dụng ghi. Với query đọc, xem lượng row qua mỗi operator, số lần truy cập store, index seek/scan, expand và chi phí sort/aggregation. Không chỉ nhìn tổng thời gian để kết luận index đúng hay sai.

## 8. Java: giữ hợp đồng query ổn định qua các adapter

### 8.1. Query port diễn đạt mẫu truy vấn

Một hợp đồng Java 17 dành cho Q3:

~~~java
import java.time.Instant;
import java.util.List;

record TenantId(String value) {
    TenantId {
        if (value == null || value.isBlank()) {
            throw new IllegalArgumentException("tenant required");
        }
    }
}

record OrderRow(
        String orderId, String orderNo,
        Instant createdAt, long totalAmount) {}

record OrderCursor(Instant createdAt, String orderId) {}

record ListOrdersQuery(
        TenantId tenant,
        String status,
        int limit,
        OrderCursor cursor) {
    ListOrdersQuery {
        if (tenant == null || status == null || status.isBlank()) {
            throw new IllegalArgumentException("Query scope required");
        }
        if (limit < 1 || limit > 100) {
            throw new IllegalArgumentException("limit must be 1..100");
        }
    }
}

record OrderPage(List<OrderRow> items, OrderCursor nextCursor) {}

interface OrderQueries {
    OrderPage listByTenantAndStatus(ListOrdersQuery query);
}
~~~

Trong ví dụ, `nextCursor == null` có thể biểu diễn “không có trang tiếp”, nhưng API thực tế có thể dùng `Optional<OrderCursor>` hoặc một kiểu kết quả khác. Cursor đưa ra ngoài cần gắn với filter/sort và được bảo vệ khỏi sửa đổi, đặc biệt khi có tenant.

Tên `listByTenantAndStatus` phản ánh **đường truy cập được hỗ trợ**. Một method kiểu `findAll(String arbitraryFilter)` rất dễ dẫn đến việc adapter tạo query không có index hoặc bỏ điều kiện tenant.

### 8.2. Adapter MongoDB tạo đúng filter và sort

~~~java
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import java.util.ArrayList;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;

final class MongoOrderQueries {
    private final MongoCollection<Document> collection;

    MongoOrderQueries(MongoCollection<Document> collection) {
        this.collection = collection;
    }

    List<Document> list(ListOrdersQuery query) {
        List<Bson> predicates = new ArrayList<>();
        predicates.add(Filters.eq("tenantId", query.tenant().value()));
        predicates.add(Filters.eq("status", query.status()));

        if (query.cursor() != null) {
            OrderCursor c = query.cursor();
            java.util.Date t = java.util.Date.from(c.createdAt());
            predicates.add(Filters.or(
                    Filters.lt("createdAt", t),
                    Filters.and(
                            Filters.eq("createdAt", t),
                            Filters.gt("_id", c.orderId()))));
        }

        return collection.find(Filters.and(predicates))
                .sort(Sorts.orderBy(
                        Sorts.descending("createdAt"),
                        Sorts.ascending("_id")))
                .limit(query.limit())
                .into(new ArrayList<>());
    }
}
~~~

Ví dụ giả định `_id` lưu dạng string ID và `createdAt` là BSON Date. Mapper cần chuyển `Document` sang `OrderRow` trước khi đưa về application layer; không trả BSON `Document` trực tiếp qua interface nghiệp vụ. Trong API production, nếu cần biết còn trang tiếp, thường đọc tối đa `limit + 1` rồi cắt bớt để tạo cursor.

Chỉ mục khuyến nghị cho đường đọc này là `{tenantId:1,status:1,createdAt:-1,_id:1}`, nhưng vẫn phải xác minh explain với dữ liệu thực. Cursor cần dùng cùng precision của timestamp khi mã hóa/giải mã; nếu bị làm tròn sai, có thể bỏ hoặc lặp bản ghi.

### 8.3. Cassandra và Neo4j cần adapter khác, không phải ép cú pháp

Với Cassandra, adapter cần quyết định bucket/partition phải đọc. Một query `status` trên nhiều ngày có thể phải truy vấn từng `day_bucket` với prepared statement, giới hạn số bucket và hợp nhất kết quả. Đặt logic đó trong adapter hoặc read service, không cho phép client gửi arbitrary CQL.

Với Neo4j, adapter dùng Cypher được tham số hóa, bắt đầu từ nhãn/khóa hoặc quan hệ có chi phí phù hợp. Các giá trị như `$tenantId`, `$status`, `$limit` phải bind qua driver; tên label/property động nếu có cần từ allowlist. Không ghép chuỗi query với dữ liệu người dùng.

Với Redis, nếu dùng Sorted Set đã lập index phụ, adapter phải xử lý score, tie-break và fetch dữ liệu bằng các key tương ứng. Không trả kết quả thiếu bản ghi mà không kiểm tra dangling IDs và quyền truy cập.

### 8.4. Phân trang không giống nhau giữa các kho

- **MongoDB:** keyset theo trường sort và ID duy nhất thường hữu ích; có thể dùng skip/limit nhưng offset sâu cần cân nhắc.
- **Redis:** Sorted Set cung cấp range theo rank/score; cần xử lý phần tử bị xóa và đồng điểm số.
- **Cassandra:** paging state và khóa partition/cluster; paging state không thay thế hợp đồng phân trang trên nhiều bucket, và cần xem chính sách session/driver.
- **Neo4j:** có thể giới hạn và keyset theo thuộc tính phù hợp, nhưng traversal và phép sort sau traversal vẫn có thể tốn chi phí lớn.

Không nên tạo một abstraction tuyên bố rằng mọi backend đều có `offset + pageSize` với chi phí và tính nhất quán giống nhau.

## 9. Đọc kế hoạch thực thi và đo hiệu năng

### 9.1. Một quy trình có thể lặp lại

1. **Định nghĩa query pattern:** filter, sort, projection, limit, tenant và độ mới.
2. **Ước lượng dữ liệu:** tổng bản ghi, số tenant, phân bố trạng thái, số bản ghi trong mỗi bucket, cardinality của thuộc tính.
3. **Tạo index/read model ứng viên:** chỉ tối ưu các đường đọc cần thiết.
4. **Kiểm tra kế hoạch:** MongoDB `explain`, Neo4j `EXPLAIN/PROFILE`, trace/metrics/thiết kế partition ở Cassandra, thông số Search hoặc lệnh Redis tương ứng.
5. **Đo workload:** latency p50/p95/p99, throughput, CPU, I/O, bộ nhớ, storage, write amplification và tác động khi cập nhật.
6. **Kiểm tra dữ liệu sai lệch:** trường thiếu/null, tenant có lưu lượng rất lớn, cursor trùng timestamp, cập nhật/xóa, index chưa đồng bộ.
7. **Xem lại:** index có thực sự được dùng không? Chi phí duy trì có vượt lợi ích không? Có thể thay đổi query hoặc mô hình đọc không?

### 9.2. Chỉ số quan trọng theo mô hình

| Mô hình | Dấu hiệu cần xem | Đánh đổi dễ bỏ sót |
| --- | --- | --- |
| MongoDB | keys/docs examined, index scan, sort, latency | Index chiếm RAM/disk, tăng chi phí ghi, routing khi sharding |
| Redis | hit rate, số key phụ, hot key/slot, memory, RTT | Index tự duy trì lệch nguồn, TTL không dọn index phụ đồng bộ |
| Cassandra | partition size, SSTable/read amplification, node fan-out, tombstone, latency | Bucket sai hoặc secondary index trên giá trị phổ biến |
| Neo4j | index seek/scan, expand, rows, DB hits, sort | Fan-out và độ sâu duyệt làm số row tăng |

**Chỉ mục là một phần của đường truy vấn**, không phải giải pháp độc lập. Một query có index tốt nhưng trả dữ liệu quá lớn hoặc qua mạng quá nhiều lần vẫn có thể chậm.

### 9.3. Kiểm tra trên dữ liệu lệch phân bố

Một tập kiểm thử chỉ gồm vài nghìn bản ghi phân đều giữa các tenant có thể làm mọi index trông hiệu quả. Trong thực tế:

- Một tenant chiếm phần lớn dữ liệu.
- `status` có giá trị rất phổ biến.
- Một customer có hàng triệu đơn hàng.
- Một tag gắn vào hầu hết document.
- Một node Neo4j có fan-out rất lớn.
- Một Cassandra partition chứa nhiều hơn dự kiến.

Hãy tạo workload đại diện cho các trường hợp đó và đánh giá p95/p99, không chỉ query đơn lẻ. Việc tăng index chỉ để giảm trung bình vài mili giây có thể không đáng nếu làm chậm tất cả thao tác ghi.

## 10. Nhất quán, quyền truy cập và vòng đời chỉ mục

### 10.1. Chỉ mục và mô hình đọc không luôn mới ngay như nguồn

Một secondary index bên trong một database có các semantics cập nhật khác với một **projection được duy trì bởi service khác**. Đặc biệt, Redis Set hoặc bảng Cassandra phục vụ đường đọc có thể được cập nhật từ sự kiện sau khi nguồn MongoDB đã ghi thành công. Khi đó:

~~~mermaid
flowchart LR
    Java[Java command] --> Source[(Nguồn có thẩm quyền)]
    Source --> Event[Outbox / CDC]
    Event --> Worker[Projection updater]
    Worker --> Redis[(Redis index/cache)]
    Worker --> Cassandra[(Cassandra read table)]
    Query[Query API] --> Redis
    Query --> Cassandra
~~~

Nếu projection bị trễ, một đơn vừa đổi trạng thái có thể còn xuất hiện dưới status cũ. Các chức năng cần **quyết định tài chính, tồn kho hoặc phân quyền** phải dựa trên nguồn có thẩm quyền hoặc cơ chế bảo đảm độ mới tương ứng, không dựa vào index phụ tự duy trì như một nguồn sự thật tuyệt đối.

Worker cập nhật projection cần idempotency, version sự kiện, xử lý xóa, retry có giới hạn, dead-letter và khả năng rebuild. Nếu chỉ phát sự kiện sau khi ghi nguồn mà không có cơ chế chống mất sự kiện, một lần crash có thể khiến index bị lệch lâu dài.

### 10.2. Lọc theo tenant phải đi vào query

Với hệ đa tenant, chỉ mục ghép thường có `tenantId` ở phần phù hợp với đường đọc, nhưng **có tenant trong index chưa đủ để bảo mật**. Query và adapter phải lấy tenant từ ngữ cảnh xác thực rồi bind đúng điều kiện. Điều này áp dụng với filter MongoDB, Redis key namespace, partition key Cassandra và `MATCH` Neo4j.

Nếu công cụ tìm kiếm có index chung nhiều tenant, phải cân nhắc lọc quyền **trước khi trả kết quả**, tránh trả tài liệu của tenant khác hoặc để xếp hạng/gợi ý vô tình làm lộ metadata. Không coi key khó đoán hoặc một prefix trong Redis là ranh giới quyền truy cập độc lập.

### 10.3. Thêm/xóa index là thay đổi vận hành

Một index mới trên collection/bảng lớn có thể tốn thời gian tạo, bộ nhớ, CPU, I/O và tài nguyên nền. Index không được dùng cũng có chi phí khi ghi. Khi thay đổi schema hoặc query:

1. Xác định index cũ và mới phục vụ query nào.
2. Triển khai theo thứ tự tương thích với phiên bản ứng dụng.
3. Kiểm tra dữ liệu trùng trước khi tạo unique index.
4. Theo dõi tiến độ build, thời gian query và áp lực tài nguyên.
5. Khi đã xác minh query không còn cần index cũ, mới cân nhắc gỡ bỏ.

Việc bỏ chỉ mục có thể ảnh hưởng query ít gặp, job ban đêm hoặc use case vận hành. Cần dùng số liệu truy cập và kiến thức về consumer, không chỉ xem một dashboard trong giờ cao điểm.

## 11. Các lỗi thiết kế phổ biến

| Vấn đề | Vì sao thất bại | Cách xử lý |
| --- | --- | --- |
| “Có index trên status là đủ” | Status phổ biến, query còn lọc tenant và sort ngày | Thiết kế theo filter + sort và đo độ chọn lọc |
| Đổi thứ tự trường trong compound index tùy ý | Leftmost prefix và điều kiện range/sort thay đổi đường scan | Tạo index dựa trên query thực tế, đọc explain |
| MongoDB tạo nhiều index không được dùng | Tăng chi phí ghi, disk/RAM | Theo dõi index usage và workload trước khi bổ sung |
| Redis dùng `KEYS` để tìm theo field | Quét key, không phải secondary index theo thuộc tính | Dùng Set/Sorted Set/Search có giới hạn |
| Redis tự duy trì index nhưng không xử lý TTL/xóa | Dangling ID và dữ liệu stale | Invalidation, reconciliation, bounded fetch |
| Cassandra `ALLOW FILTERING` mọi query | Quét rộng, fan-out và latency khó dự đoán | Partition/clustering theo query, SAI có kiểm chứng |
| Cassandra partition key chỉ là tenant | Một tenant lớn tạo wide/hot partition | Bucket theo thời gian/nhóm và kiểm tra kích thước |
| Neo4j chỉ thêm property index mà bỏ qua graph fan-out | Expand nhiều quan hệ, sort/aggregate nặng | Bắt đầu từ node chọn lọc, giới hạn traversal |
| Phân trang chỉ bằng timestamp | Nhiều record trùng timestamp gây lặp/bỏ | Dùng tie-break theo ID và cursor đúng thứ tự |
| Tự tin vào staging nhỏ | Không phản ánh phân bố dữ liệu production | Workload lệch phân bố, đo p95/p99 |
| Bỏ filter tenant vì nghĩ ID là duy nhất | Sai hợp đồng bảo mật và có thể rò dữ liệu | Auth context + tenant scoping mọi query |
| Index phụ được coi là nguồn dữ liệu đúng tức thời | Projection có thể bị trễ hoặc mất sự kiện | Source of truth, version, rebuild/reconciliation |

## 12. Bài tập thiết kế và đáp án gợi ý

Một hệ thống Java quản lý thiết bị tại nhiều nhà máy. Mỗi thiết bị có:

~~~json
{
  "deviceId": "pump-07",
  "tenantId": "factory-a",
  "siteId": "line-2",
  "status": "ACTIVE",
  "installedAt": "2026-09-15T09:00:00Z",
  "tags": ["critical", "water"]
}
~~~

Yêu cầu truy cập:

1. Tra một thiết bị theo `tenantId + deviceId`.
2. Liệt kê thiết bị `ACTIVE` của một nhà máy, sắp xếp theo `installedAt DESC`, phân trang 20 thiết bị.
3. Lấy 100 điểm nhiệt độ mới nhất của một thiết bị trong một khoảng thời gian.
4. Tìm các thiết bị có tag `critical`.
5. Tìm nhân viên phụ trách từng thiết bị theo quan hệ trong Neo4j.
6. Cache danh sách thiết bị ACTIVE trong Redis nhưng cho phép các thay đổi xuất hiện trễ vài giây.

### 12.1. Nhiệm vụ

Hãy đề xuất đường truy cập cho từng yêu cầu, nêu:

- Loại khóa/chỉ mục/bảng đọc cần thiết ở MongoDB, Redis, Cassandra, Neo4j.
- Query có lọc theo tenant không, sắp xếp và giới hạn được hỗ trợ như thế nào.
- Những thao tác cập nhật nào sẽ làm index/projection thay đổi.
- Ba phép đo phải thu thập trước khi triển khai ở quy mô lớn.
- Trường hợp nào có thể trả dữ liệu stale, và khi nào cần đọc nguồn có thẩm quyền.

### 12.2. Hướng giải

**Yêu cầu 1:** nếu MongoDB là nguồn hồ sơ, `_id` có thể là technical ID và query luôn kèm tenant. Có thể dùng một unique compound index `(tenantId, deviceId)` khi hai trường kết hợp là khóa nghiệp vụ/tra cứu chính. Nếu `_id` được tạo theo namespace toàn cục, vẫn phải kiểm tra tenant để bảo vệ quyền truy cập.

**Yêu cầu 2:** MongoDB có thể dùng `(tenantId, status, installedAt DESC, _id ASC)` để lọc/sort. Trường thời gian có thể trùng nhau nên cursor cần thêm ID. Với Cassandra, nếu đây là một đường đọc quan trọng thì bảng theo `(tenantId, status, timeBucket)` và clustering theo thời gian thường đáng cân nhắc hơn một secondary index đơn thuần; phải điều phối đọc nhiều bucket và kiểm soát kích thước partition.

**Yêu cầu 3:** Cassandra phù hợp với bảng kiểu `measurements_by_device_day`, partition key `(tenantId, deviceId, dayBucket)`, clustering timestamp giảm dần (có thêm eventId để phân biệt điểm đo cùng thời điểm), rồi query trong bucket với `LIMIT`. Truy vấn qua nhiều ngày cần đọc/hợp nhất các bucket trong ngân sách xác định; không nên để một partition chứa dữ liệu không giới hạn.

**Yêu cầu 4:** MongoDB có thể dùng multikey index `(tenantId, tags)` để lọc phần tử trong array; hãy đo số entries khi tags lớn. Redis có thể duy trì Set theo `(tenant, tag)` hoặc Search index khi có tính năng tìm kiếm, nhưng phải đồng bộ khi thay tags và xóa thiết bị. Neo4j có thể dùng property index nếu tag là thuộc tính thích hợp, hoặc mô hình node Tag và quan hệ khi nghiệp vụ cần quản lý mạng liên kết tag.

**Yêu cầu 5:** tại Neo4j, index/constraint cho `Device(tenantId, uid)` giúp tìm node xuất phát nhanh; tiếp theo duyệt quan hệ `(:Device)-[:ASSIGNED_TO]->(:Employee)`. Cần kiểm soát tenant và số quan hệ phù hợp với hợp đồng (một hay nhiều nhân viên).

**Yêu cầu 6:** nếu Redis là cache/projection phụ, có thể giữ một Sorted Set danh sách thiết bị ACTIVE theo thời gian hoặc Search index tương ứng. Đồng bộ từ thay đổi nguồn qua event/outbox/CDC, xử lý cập nhật trạng thái, thời gian, xóa và TTL. Với chức năng kiểm tra quyền hoặc trạng thái chính xác ngay sau ghi, đọc nguồn có thẩm quyền thay vì chấp nhận cache trễ.

**Chỉ số nên đo:** p95/p99 của Q2/Q3, số index keys/docs hoặc partition được đọc trên mỗi kết quả, chi phí ghi và lưu trữ index, phân bố tải tenant lớn, cache hit rate và độ trễ đồng bộ projection.

## Kết luận

**Chỉ mục phụ** mở thêm đường truy cập theo thuộc tính, **chỉ mục ghép** tổ chức nhiều điều kiện lọc/sắp xếp trong cùng một cấu trúc, còn **khả năng hỗ trợ mẫu truy vấn** phụ thuộc trực tiếp vào cách engine lưu và phân phối dữ liệu. Trong ứng dụng Java, MongoDB thường tối ưu bằng index theo filter/sort, Redis cần key và index phụ được thiết kế rõ, Cassandra ưu tiên partition/clustering cùng bảng đọc theo query, còn Neo4j kết hợp tìm node bằng index với duyệt quan hệ. Quyết định tốt bắt đầu từ một query contract cụ thể, được xác minh bằng kế hoạch thực thi, dữ liệu đại diện và số liệu độ trễ, đồng thời luôn tính đến chi phí duy trì index, phân quyền theo tenant và độ mới của dữ liệu.
