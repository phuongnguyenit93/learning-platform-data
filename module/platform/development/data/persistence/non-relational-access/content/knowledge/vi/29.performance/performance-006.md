# Đối chiếu chỉ mục với câu truy vấn thay vì thêm chỉ mục theo cảm tính

Trong module **DATA_PERSISTENCE_NON_RELATIONAL_ACCESS**, ứng dụng Java truy cập các mô hình NoSQL khác nhau: **MongoDB** (document), **Redis** (key-value), **Cassandra** (wide-column) và **Neo4j** (graph). Khi một truy vấn chậm, phản ứng thường thấy là “tạo thêm index”. Tuy nhiên, một index không phù hợp với **filter, cách sắp xếp, số lượng kết quả, data distribution và đường truy cập thực tế** có thể không được query planner dùng, hoặc làm chậm đường ghi, tăng dung lượng và chi phí bảo trì mà không mang lại lợi ích đáng kể.

Chủ đề của chương **Hiệu năng** là:

> **Đối chiếu chỉ mục với câu truy vấn thay vì thêm chỉ mục theo cảm tính**: bắt đầu từ bằng chứng về workload, giải thích tại sao một cấu trúc tra cứu có thể phục vụ query, đo hiệu quả trước/sau và chỉ giữ chỉ mục đáp ứng mục tiêu đã xác minh.

Đặc biệt, **“chỉ mục” không đồng nghĩa với cùng một cơ chế trên mọi NoSQL**. MongoDB dùng index trên document fields và query planner; Cassandra dựa trước hết vào **partition key và clustering order** rồi mới cân nhắc indexing khác; Redis thường thiết kế key, Hash/Set/Sorted Set hoặc một công cụ tìm kiếm phù hợp; Neo4j dùng index/constraint để **tìm node khởi đầu** và dùng các quan hệ để duyệt graph. Không thể copy một “best practice index” từ MongoDB sang Cassandra hay Neo4j mà không đổi cách nghĩ về query.

Sau bài học, người học có thể:

- Lập **query inventory** gồm filter, sort, projection, limit, tần suất, cardinality và SLO, thay vì bắt đầu từ danh sách field của entity.
- Thiết kế và đánh giá **MongoDB single/compound/partial/multikey/unique/TTL indexes**, hiểu equality–sort–range (ESR) cùng ngoại lệ và đọc `explain("executionStats")`.
- Chọn Cassandra **partition key, clustering keys, time bucket** theo truy vấn; biết khi nào secondary indexing/Storage-Attached Index (SAI) có ích và khi nào cần bảng theo access pattern.
- Thiết kế Redis **key namespace, Set/Sorted Set, materialized lookup**, phân biệt một tra cứu key giá rẻ với việc quét `SCAN`/`KEYS` hoặc tìm kiếm thực sự.
- Dùng Neo4j **range/text/full-text/constraint indexes**, đọc `EXPLAIN`/`PROFILE` và hiểu tại sao một index tốt không tự chữa graph expansion quá lớn.
- Triển khai Java driver queries có giới hạn, so sánh **p50/p95/p99, CPU/IO, keys/docs examined, DB hits, memory, write amplification** trước/sau.
- Vận hành vòng đời index: xây dựng trong môi trường an toàn, tránh trùng lặp, theo dõi hiệu quả, rollback và kiểm tra regression.

Ví dụ trong bài là hướng dẫn học thuật cho Java và NoSQL, không phải script tự động áp dụng ở production. Dùng đúng phiên bản database/driver, dữ liệu test được cách ly, cấu hình authentication/TLS và phương án rollback. **Không chạy `DROP INDEX`, `CREATE INDEX` nặng hay `PROFILE` gây tải lớn trên production mà không có change control và resource budget.**

## 1. Một truy vấn chậm không chứng minh “thiếu index”

Giả sử API bán hàng:

~~~text
GET /tenants/shop-a/orders?
    status=PAID&
    from=2026-10-01&
    to=2026-11-01&
    limit=30
~~~

Business requirement:

1. Chỉ trả Orders của **tenant đã được xác thực**.
2. Chỉ lấy `status=PAID` và khoảng thời gian đã chọn.
3. Sắp xếp theo `createdAt DESC, _id DESC` để có pagination ổn định.
4. Trả tối đa 30 mục, không kéo cả collection vào bộ nhớ Java.
5. p95 của endpoint dưới mục tiêu do đội vận hành công bố; ví dụ **200 ms**, không phải con số bắt buộc cho mọi hệ thống.

MongoDB collection có 20 triệu documents, một tenant lớn chiếm 3 triệu. Đội ngũ thấy endpoint chậm và đề xuất:

~~~javascript
db.orders.createIndex({ status: 1 });
db.orders.createIndex({ createdAt: -1 });
db.orders.createIndex({ tenantId: 1 });
~~~

Ba single-field indexes có thể hữu ích ở những query khác, nhưng **không bảo đảm** giúp filter ba điều kiện và trả kết quả đúng thứ tự một cách hiệu quả. Query planner có thể phải đọc nhiều index entries, fetch nhiều documents, hoặc sort kết quả; index intersection không phải một phép màu thay thế compound index phù hợp với workload.

Một ứng viên cần **đo**, dựa trên query shape ở trên:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "idx_orders_tenant_status_created_id" }
);
~~~

Ở đây `tenantId`/`status` là equality predicates, `createdAt` có thể là range và chính nó là trường sort đầu tiên, `_id` là tie-breaker. Thứ tự index hỗ trợ query cụ thể này dưới điều kiện phù hợp; nếu workload chủ yếu lọc theo `customerId` hoặc sort theo `totalMinor`, cần **ứng viên khác**, không mở rộng index cũ vô hạn.

### 1.1. Những nguyên nhân chậm khác cần loại trừ

| Triệu chứng | Nguyên nhân khả dĩ ngoài index | Cách xác minh |
| --- | --- | --- |
| p99 tăng khi nhiều requests | Connection pool hết chỗ, queue, server saturation | Driver pool metrics, in-flight, DB CPU/IO |
| p95 tốt nhưng client chậm | Network/TLS, JSON serialization, N+1 calls | Distributed traces theo từng bước |
| Ít documents trả nhưng đọc rất nhiều | Index không chọn lọc, sort sai, filter sau fetch | Query plan, docs/keys examined |
| Query mới chậm đột biến | Data skew, plan change, schema/index thay đổi | Query-shape logs và explain trên fixture |
| Giao diện cuộn sâu càng chậm | `skip/offset` lớn hoặc scan toàn tập | Page-depth distribution, keyset pagination |
| Chậm khi mới deploy | Pool warmup, cold cache, index build, compaction | Time series, cache miss, IO |
| Bản ghi lớn/network nhiều | Projection trả quá nhiều fields, payload size | Response bytes, serialization, `projection` |
| Các reads bị chặn bởi writes | Lock/transaction contention, hot shard/partition | Lock waits, retry, replication lag |
| Không tìm thấy ngay sau write | Consistency/replication/refresh lag | Write/read concern, source version, freshness |

Nếu p99 do **DB pool chờ 800 ms** còn execution server chỉ 8 ms, thêm index có thể không giải quyết nút thắt chính. Nếu Cassandra đang đọc một hot partition với hàng triệu rows, tạo thêm secondary index có thể còn gây hại.

### 1.2. Quy tắc bằng chứng

Một đề xuất chỉ mục chỉ được coi là đầy đủ khi trả lời:

~~~text
Query shape nào cần cải thiện?
   |
   +-- Tần suất và ảnh hưởng SLO?
   +-- Filter / join-like traversal / sort / limit nào?
   +-- Độ chọn lọc và dữ liệu thực?
   +-- Index access path kỳ vọng là gì?
   +-- EXPLAIN/PROFILE trước và sau?
   +-- Chi phí ghi, RAM/disk và vận hành?
   +-- Đánh giá rollback/regression?
~~~

Không dùng “field này được truy cập nhiều” hoặc “đã có index nên chắc nhanh” làm bằng chứng.

## 2. Query inventory: nguồn dữ liệu đầu vào cho việc chọn index

### 2.1. Thống kê theo **query shape**, không chỉ endpoint

Một endpoint có thể có nhiều tổ hợp filters:

~~~text
Q1: tenantId=? AND status=?
    createdAt BETWEEN ? AND ?
    SORT createdAt DESC, _id DESC
    LIMIT 30

Q2: tenantId=? AND customerId=?
    SORT createdAt DESC
    LIMIT 20

Q3: tenantId=? AND orderId=?
    EXPECT EXACTLY ONE

Q4: tenantId=? AND status=?
    COUNT items

Q5: tenantId=? AND totalMinor>=?
    SORT totalMinor DESC
    LIMIT 30
~~~

Q1, Q2 và Q5 **không có cùng access pattern** dù đều đọc `orders`. Dựng một index gồm mọi field `tenantId,status,customerId,orderId,totalMinor,createdAt` có thể rất lớn mà vẫn không phục vụ các prefix/sort mong muốn.

**Query shape** là một cách mô tả đã chuẩn hóa: tên field, kiểu operator, sort, projection, limit/cursor và tenant/access scope; các giá trị cụ thể có thể được thay bằng placeholder. Cần phân biệt cùng shape nhưng **độ chọn lọc khác lớn**: `status=PAID` trong tenant nhỏ và tenant rất lớn có thể có latency khác đáng kể.

### 2.2. Query inventory có thể ghi theo bảng

| Shape | Predicates | Sort/limit | Tần suất và kỳ vọng | Nguồn dữ liệu |
| --- | --- | --- | --- | --- |
| Q1 Order listing | Tenant + status equality; date range | Newest first, 30 | Rất thường xuyên; p95 read SLO | MongoDB source |
| Q2 Customer history | Tenant + customer equality | Newest first, 20 | Trung bình; page sâu cần cursor | Cassandra/history hoặc MongoDB |
| Q3 Exact Order | Tenant + orderId equality | 1 | Critical lookup | MongoDB authority |
| Q4 Dashboard count | Tenant + status equality | Count | Ít hơn; độ trễ có thể chấp nhận | Aggregate/materialized view |
| Q5 Product graph | Product label + sku equality, traverse edges | Top K recommendations | Bị giới hạn expansion | Neo4j |
| Q6 Session lookup | Fully scoped Redis key | 1 | Rất cao, TTL | Redis cache |

Tần suất nên lấy từ traces, metrics hoặc query logging trong phạm vi privacy cho phép, không bịa một “top query” vì nhìn thấy nó trong code. Ghi cả số liệu **request rate, p95/p99, scan count, return count, payload size, source version và write ratio**.

### 2.3. Không log nguyên dữ liệu nhạy cảm để lập inventory

Một trace chứa nguyên `customerId`, filter PII hoặc raw Cassandra partition key có thể gây rò dữ liệu. Ghi **shape IDs**, tên collection/table/command và thống kê được phép; không đưa raw IDs vào metric labels có cardinality cao. Nếu cần xét data skew, dùng thống kê phân phối được xử lý theo privacy policy.

### 2.4. Xếp ưu tiên theo hiệu quả tổng thể

Mỗi index đề xuất có chi phí vận hành và write amplification, nên ưu tiên query shapes gây đau thực:

~~~text
Priority ≈ frequency × impact × addressability
           (subject to correctness/security and index cost)
~~~

Đây là công thức tư duy, **không phải công thức xếp hạng định lượng chuẩn**. Một truy vấn ít gọi nhưng làm timeout checkout có thể quan trọng hơn một list query gọi thường xuyên nhưng nhanh. Query phục vụ source-of-truth/authorization có ưu tiên correctness trước latency.

## 3. Phân tích predicates, cardinality, sort và projection

### 3.1. Equality, range và sort không hoán đổi tùy tiện

- **Equality:** `tenantId = "shop-a"`, `status = "PAID"`, `customerId = "C-15"`.
- **Range:** `createdAt >= t1 AND createdAt < t2`, `totalMinor >= 1000000`.
- **Sort:** `createdAt DESC, _id DESC` hoặc `totalMinor ASC`.
- **Projection:** chỉ lấy `orderId,status,createdAt` thay vì document lớn có nested items/PII.
- **Limit/cursor:** lấy top 20/30 hay quét toàn bộ dữ liệu; dùng keyset sau một tie-breaker ổn định.

Một index có thể giúp thu hẹp search space cho equality, đọc ranges có thứ tự, hoặc tránh blocking sort. Nó không thay việc **giới hạn số kết quả** và thiết kế pagination.

### 3.2. Selectivity và phân phối dữ liệu

**Selectivity** mô tả khả năng một điều kiện loại bớt bản ghi:

~~~text
20,000,000 orders
  tenantId = shop-a      -> 3,000,000
  status   = PAID        -> 1,500,000 trong shop-a
  createdAt trong 1 ngày -> 4,000 trong tập còn lại
  LIMIT 30               -> chỉ cần 30 phù hợp theo sort
~~~

Nếu filter `status=PAID` xuất hiện ở gần 90% dữ liệu, single-field index trên `status` có thể không đem lại lợi ích như dự đoán. Một index kết hợp tenant/status/date/sort có thể tốt hơn cho Q1, nhưng cần đo plan và chi phí.

**Các con số trên chỉ là ví dụ.** Cardinality thống kê không được suy tự động từ số tenants; dữ liệu rất lệch (một “hot tenant”) khiến average không phản ánh p99. Một index tốt ở test với 1.000 records có thể không còn tốt ở production với 100 triệu documents.

### 3.3. Tỷ lệ `examined/returned` là manh mối, không phải tiêu chuẩn duy nhất

~~~text
Plan A: docsExamined=400000; nReturned=30
Plan B: docsExamined=30;     nReturned=30
~~~

Plan B có vẻ tốt hơn về **khối lượng đọc documents**, nhưng phải đo cả `keysExamined`, sorted/covered path, bytes, CPU, memory và latency. Một index-only scan nhiều keys có thể rẻ hơn một full document fetch nhỏ hơn trong một workload, và plan có thể thay khi data distribution khác. Không đặt luật `ratio < 10` như một chuẩn áp dụng cho mọi query.

### 3.4. Projection giảm dữ liệu truyền, đôi khi cho covered query

~~~javascript
db.orders.find(
  { tenantId: "shop-a", status: "PAID" },
  { _id: 0, tenantId: 1, status: 1, createdAt: 1 }
).sort({ createdAt: -1 }).limit(30);
~~~

Trong MongoDB, nếu index chứa đủ các trường dùng bởi filter/sort/projection và điều kiện khác phù hợp, query **có thể** được phục vụ từ index mà không fetch full documents (**covered query**). `_id: 0` tránh phải trả `_id` khi index không chứa field này, nhưng “có đủ field trong index” **chưa chắc** được planner sử dụng như covered trong mọi multikey/shard/query operator case. Phải kiểm tra `explain` thực tế, đặc biệt stage `FETCH` và `totalDocsExamined`.

### 3.5. Index không thay data model

Một query luôn cần “những Order mới nhất của customer theo tháng” có thể phù hợp với Cassandra table keyed theo customer+month hơn một table keyed theo Order ID. Redis cache key của Order ID không giúp trả “top 20 Orders newest” nếu chưa duy trì Sorted Set theo customer. Neo4j index trên `Order.status` không thay việc ràng buộc traversal paths. **Truy vấn định hình cách tổ chức dữ liệu**, không chỉ bổ sung index.

## 4. Quy trình 6 bước trước khi tạo bất kỳ index nào

1. **Mô tả query bằng code/shape thật.** Ghi full filter, sort, projection, pagination, tenant context và consistency requirement.
2. **Thu baseline.** Tập dữ liệu gần production, nhiều phân phối/tenants; đo driver queue wait, DB execution, p95/p99 và resource use.
3. **Đọc access plan.** MongoDB `explain`, Neo4j `PROFILE`, Cassandra partition/clustering key analysis + tracing khi phù hợp, Redis commands/access pattern.
4. **Đề xuất candidate index/data structure.** Nêu chính xác vì sao nó giảm scan hoặc sort; nêu chi phí write/memory và những query khác chịu ảnh hưởng.
5. **Thử A/B trước/sau trong môi trường kiểm soát.** Cùng workload, input, topology và dữ liệu, có warmup; kiểm tra cả writes, contention và correctness.
6. **Triển khai, theo dõi, loại bỏ nếu không còn cần.** Tạo index theo rollout có kiểm soát; theo dõi plan regression, latency, size, write amplification; chỉ drop index khi có bằng chứng không phục vụ workload/ràng buộc đúng đắn.

### 4.1. Phiếu đề xuất chỉ mục

~~~yaml
proposal: order-list-query-q1
owner: orders-platform
engine: mongodb
resource: commerce.orders
queryShape: "tenant=? AND status=? AND dateRange; sort createdAt DESC,id DESC"
candidateIndex:
  fields:
    tenantId: 1
    status: 1
    createdAt: -1
    _id: -1
expectedBenefit: "Lower examined docs; avoid in-memory sort; bound top-30"
baselineRequired:
  - p95_and_p99
  - totalDocsExamined
  - totalKeysExamined
  - write_latency
  - index_bytes
rollbackPlan: "Validate plan/regression before dropping proposed index"
~~~

Đây là mẫu **review kỹ thuật**, không phải format mà MongoDB tự hiểu. Trường cần thêm trong production: query frequency, dataset shape, change ticket, migration owner, maintenance window, test evidence, shard/replica impact và index uniqueness/constraint dependency.

## 5. MongoDB: chọn index theo predicate và thứ tự sắp xếp

MongoDB hỗ trợ nhiều loại index và có query planner chọn access plan. Nền tảng là: **một compound index có thứ tự field cụ thể**, không phải một tập cột không có thứ tự. Index `{a:1,b:1,c:-1}` không tương đương về khả năng phục vụ mọi query với `{c:-1,a:1,b:1}`.

### 5.1. Equality – Sort – Range (ESR) là điểm bắt đầu

Một quy tắc tư duy hữu ích cho compound index:

- **E — Equality**: các trường được so sánh bằng, ví dụ `tenantId`, `status`.
- **S — Sort**: các trường dùng để trả kết quả theo thứ tự, ví dụ `createdAt DESC, _id DESC`.
- **R — Range**: các điều kiện khoảng hoặc các predicates cần index bounds.

ESR **không phải luật bắt buộc áp dụng bất chấp dữ liệu**. Khi range rất chọn lọc và sort rất ít lợi ích, thứ tự **ERS** có thể hiệu quả hơn. Khi sort nằm trên chính field của range, một index vẫn có thể quét theo thứ tự và giới hạn khoảng. Một số `$in`/`$regex`/sort/array cases có nuance theo operator/version; dùng `explain` cùng dữ liệu đại diện để quyết định.

### 5.2. Ví dụ Q1: tenant + status + date + sort

~~~javascript
const filter = {
  tenantId: "shop-a",
  status: "PAID",
  createdAt: {
    $gte: ISODate("2026-10-01T00:00:00Z"),
    $lt: ISODate("2026-11-01T00:00:00Z")
  }
};

db.orders.find(filter, {
  _id: 1,
  status: 1,
  createdAt: 1,
  totalMinor: 1
})
.sort({ createdAt: -1, _id: -1 })
.limit(30);
~~~

Index ứng viên:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, status: 1, createdAt: -1, _id: -1 },
  { name: "idx_orders_list_by_status_time" }
);
~~~

**Lập luận:** Equality trên `tenantId/status` tạo prefix; `createdAt` tạo bounded scan và sort theo thời gian giảm dần; `_id` giải quyết tie-break khi nhiều Orders có cùng timestamp. `totalMinor` không có trong index nên query có thể cần `FETCH` để lấy trường này. Nếu thêm `totalMinor` vào index chỉ để covered query, hãy cân nhắc index bytes và write amplification; không mặc định “covering mọi trường” tốt hơn.

Nếu API cần **trạng thái bất kỳ** mà không có `status` predicate, index bắt đầu `tenantId,status` có thể không hỗ trợ sort toàn tenant theo `createdAt` như mong muốn vì thứ tự bị phân nhóm theo status. Cần tách Q1 “có status” và một query “không status” thành các shapes khác nhau.

### 5.3. Ví dụ Q2: lịch sử theo customer

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  customerId: "C-77"
})
.sort({ createdAt: -1, _id: -1 })
.limit(20);
~~~

Một index phục vụ query này tốt hơn:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, customerId: 1, createdAt: -1, _id: -1 },
  { name: "idx_orders_by_customer_recent" }
);
~~~

Index Q1 có `status` trước `createdAt` nên **không phải lựa chọn mặc định tốt** cho Q2 không lọc status/customer. Hai indexes trông tương tự nhưng phục vụ hai access patterns khác nhau. Có thể chọn giữ cả hai khi có bằng chứng workload đủ quan trọng và write cost chấp nhận được.

### 5.4. Ví dụ Q3: tra chính xác Order theo business ID

~~~javascript
db.orders.findOne({
  tenantId: "shop-a",
  orderId: "O-101"
});
~~~

Nếu Order phải unique trong một tenant:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, orderId: 1 },
  { unique: true, name: "uq_orders_tenant_order_id" }
);
~~~

Đây vừa là **access path cho exact lookup** vừa là **ràng buộc đúng đắn**. Không đề xuất drop index này chỉ vì `$indexStats` báo ít reads nếu các writers/unique constraints vẫn phụ thuộc vào nó. Tạo unique index trên dữ liệu cũ có duplicates sẽ thất bại; phải rà dữ liệu và kế hoạch xử lý trước.

### 5.5. Phân biệt index trên `_id` và business identifier

MongoDB có `_id` index được tạo mặc định cho collection thông thường. Nếu `_id` thực sự là globally unique order key theo thiết kế, một lookup `_id` có thể đã tối ưu. Nhưng nếu `_id` là ObjectId còn `orderId` và `tenantId` là business keys riêng, index `_id` **không tự tối ưu** query theo `tenantId,orderId`. Đừng tạo duplicate index cho cùng key chỉ vì không nhận diện `_id` đã tồn tại.

## 6. MongoDB: đọc `explain` thay vì nhìn tên index

Một index chỉ có ích nếu **query planner thật sự chọn một execution path hiệu quả**. Dùng `explain("executionStats")` trên dữ liệu production-like trong môi trường cho phép:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  createdAt: {
    $gte: ISODate("2026-10-01T00:00:00Z"),
    $lt: ISODate("2026-11-01T00:00:00Z")
  }
})
.sort({ createdAt: -1, _id: -1 })
.limit(30)
.explain("executionStats");
~~~

### 6.1. Những trường/stage quan trọng

| Thành phần | Nghĩa thực tế | Cách dùng khi review |
| --- | --- | --- |
| `COLLSCAN` | Đọc collection theo scan path | Có thể hợp lệ khi dataset nhỏ hoặc query trả phần lớn data; nguy hiểm với selectivity cao, lớn |
| `IXSCAN` | Quét B-tree index keys theo bounds | Kiểm tra index name, bounds và số keys xét |
| `FETCH` | Đọc full documents sau khi tìm bằng index | Đôi khi cần thiết do projection/predicates, không tự động là lỗi |
| `SORT` | Stage sắp xếp ngoài index order | Với top-K latency có thể đáng tối ưu; kiểm tra memory/spill |
| `LIMIT`/`SKIP` | Cắt kết quả/phân trang | `SKIP` lớn vẫn có thể bỏ qua nhiều entries |
| `totalKeysExamined` | Số index keys được xét trong execution | So với nReturned và workload |
| `totalDocsExamined` | Số full documents được xét | Thấp hơn thường tốt, nhưng chưa đủ kết luận |
| `nReturned` | Số documents trả về | Kiểm tra bằng đúng limit/filter |
| `executionTimeMillis` | Thời gian server đo cho execution trong giải thích | Không bằng p99 HTTP end-to-end |

Cấu trúc JSON của explain có thể khác theo MongoDB version, sharding và SBE/classic engine: stage names nằm ở cây khác nhau. Không viết monitoring dựa trên một đường JSON cố định rồi kết luận “không có IXSCAN” khi engine chỉ biểu diễn khác.

### 6.2. Một kết quả *minh họa* trước/sau

| Chỉ số | Trước index | Sau index |
| --- | ---: | ---: |
| `nReturned` | 30 | 30 |
| `totalDocsExamined` | 1.500.000 | 30 |
| `totalKeysExamined` | 0 hoặc nhiều (tùy plan) | 30–vài trăm |
| Plan chủ đạo | `COLLSCAN` + `SORT` | Bounded `IXSCAN` + `FETCH` |
| Server execution time | 1.200 ms | 12 ms |
| HTTP p95 | 1.650 ms | 95 ms |

**Đây là số liệu giả định để đọc bảng**, không phải benchmark đã chạy. Một migration thực phải nộp output explain/metrics có căn cứ, xem server/driver pool load và cùng điều kiện tải. Chỉ số p95 cải thiện có thể một phần do warm cache hoặc giảm background load; phải kiểm soát yếu tố này.

### 6.3. Query planner có thể không chọn index bạn vừa tạo

Các lý do:

- Index không khớp prefix/equality/sort của query shape.
- Filter không chọn lọc (quá nhiều documents match).
- Một index khác hợp lý hơn ở data distribution hiện tại.
- Query chứa operator khiến một phần bounds khó tận dụng.
- Thứ tự sort/direction không tương thích với compound index path.
- Partial index predicate không được query thể hiện/không bảo đảm đúng subset.
- Query có collation khác với index collation, hoặc type không nhất quán.
- Planner/cache quyết định dựa trên thống kê/plan candidates; dữ liệu thay đổi làm kế hoạch khác.

**Không ép `hint()` trong production ngay khi thấy index mới không được chọn.** Hãy giải thích lý do trước. `hint` có thể là công cụ thử nghiệm để so plan ứng viên ở staging; ép sai index sẽ khóa workload vào path kém hiệu quả khi dữ liệu hoặc schema đổi.

### 6.4. Dùng MongoDB Java Sync Driver để xem execution stats

~~~java
import com.mongodb.ExplainVerbosity;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;
import org.bson.Document;
import org.bson.conversions.Bson;
import java.time.Instant;
import java.util.Date;

Date from = Date.from(Instant.parse("2026-10-01T00:00:00Z"));
Date until = Date.from(Instant.parse("2026-11-01T00:00:00Z"));

Bson filter = Filters.and(
    Filters.eq("tenantId", authorizedTenantId),
    Filters.eq("status", "PAID"),
    Filters.gte("createdAt", from),
    Filters.lt("createdAt", until)
);

Document plan = orders.find(filter)
    .sort(Sorts.orderBy(
        Sorts.descending("createdAt"),
        Sorts.descending("_id")))
    .limit(30)
    .explain(ExplainVerbosity.EXECUTION_STATS);

// Dùng plan trong test/tool nội bộ; không trả raw
// explain chứa query parameters/metadata cho HTTP client.
~~~

`orders` là `MongoCollection<Document>` được DI tạo và quản lý đúng lifecycle; `authorizedTenantId` đến từ principal đã xác thực. API `explain(ExplainVerbosity.EXECUTION_STATS)` cần version MongoDB Java driver tương thích, và cấu trúc plan trả về phải kiểm tra theo server engine. Tránh chạy explain nặng mỗi HTTP request: dùng trong môi trường kiểm soát, kiểm thử/hồ sơ hiệu năng hoặc sampling có policy.

### 6.5. Bằng chứng phải xét cả truy vấn *không* có filter

Nếu một controller cho phép `status` optional:

~~~text
Q1: tenant=shop-a AND status=PAID, sort newest
Q1b: tenant=shop-a, sort newest
~~~

Index `{tenantId,status,createdAt,_id}` có thể phục vụ Q1 nhưng không hỗ trợ sort Q1b theo cách tương đương do một trường prefix bị bỏ qua. Cần đánh giá tần suất Q1b và có nên tạo `{tenantId,createdAt,_id}` hay thay product/API contract. Không tạo một index “toàn diện” mà không thử tất cả query shapes.

## 7. MongoDB: những giới hạn của compound index

### 7.1. Prefix matters

Index:

~~~javascript
{ tenantId: 1, customerId: 1, createdAt: -1 }
~~~

Thường có thể khai thác prefix `tenantId` hoặc `tenantId,customerId`. Query chỉ lọc `customerId` mà không có tenantId có thể **không có một bounded prefix scan hiệu quả** theo cách mong muốn. Query chỉ sort `createdAt` trên toàn bộ collection cũng không được index trên giải quyết đơn giản.

**Thứ tự các equality fields** trong prefix có thể hoán đổi theo query patterns khi **đều** có equality, nhưng khả năng reuse cho những query khác (chỉ lọc một field) và dữ liệu skew có thể khác. Không đưa ra luật “field chọn lọc nhất luôn đi trước” cho mọi compound index; xét các prefixes thực tế.

### 7.2. Sort direction và tie-breaker

Index `{ tenantId:1, createdAt:-1, _id:-1 }` có thể cho thứ tự newest-first trong một tenant. Một compound index có thể được quét ngược toàn phần, nhưng nếu query đảo chiều **chỉ một field** không tương thích với pattern, có thể cần sort stage. Test sort shape cụ thể và dùng tie-breaker như `_id` hoặc business unique key để pagination không bị đảo lung tung khi timestamps trùng nhau.

### 7.3. Range nhiều trường có đánh đổi

Truy vấn:

~~~javascript
db.orders.find({
  tenantId: "shop-a",
  totalMinor: { $gte: 1000000 },
  createdAt: { $gte: ISODate("2026-10-01") }
}).sort({ createdAt: -1 }).limit(20);
~~~

Ứng viên A: `{tenantId:1,createdAt:-1,totalMinor:1}` ưu tiên thứ tự `createdAt` và có thể đọc nhiều records để lọc `totalMinor`. Ứng viên B: `{tenantId:1,totalMinor:1,createdAt:-1}` có thể thu hẹp theo amount trước nhưng khó phục vụ sort newest-first toàn bộ kết quả. Query frequency, selectivity và LIMIT quyết định tradeoff. Không có thứ tự trường “luôn nhanh” khi hai ranges cạnh tranh.

### 7.4. Dữ liệu thiếu hoặc kiểu không đồng nhất

Nếu `createdAt` lưu là BSON Date ở 90% documents nhưng string ở 10%, filter date range và index order có thể tạo kết quả khác mong đợi. Index không “sửa” schema inconsistency. Validation/migration và query tests theo type là tiền đề. Với `null`/missing fields, semantics của `exists`, sparse/partial indexes và operator choices cần test đúng.

### 7.5. Collation và text normalization

Query tìm tên không phân biệt hoa/thường với collation khác default có thể không hưởng lợi từ index có collation không khớp. Một case-insensitive exact lookup có thể thiết kế normalized field `skuLower`/`emailNormalized` với unique index theo domain; thay đổi normalization là **data migration**, không chỉ thêm index. MongoDB text index và `$text` có semantics khác single-field B-tree indexes và không thay bộ máy tìm kiếm/vector index trong mọi trường hợp.

### 7.6. Không dùng index để che regex không có biên

~~~javascript
db.products.find({ name: /.*headphones.*/i });
~~~

Một regex không anchored, case-insensitive có thể không tận dụng B-tree prefix một cách hiệu quả. Cân nhắc normalized prefix searches, text search hoặc search store chuyên dụng theo use case. Tạo index `{name:1}` mà không kiểm tra explain và lựa chọn analyzer là cách tối ưu theo cảm tính.

## 8. MongoDB: partial, sparse, multikey, covering, TTL và unique

### 8.1. Partial index chỉ phục vụ query phù hợp với predicate

Nếu phần lớn documents là `ARCHIVED` và ứng dụng thường đọc các Order đang mở:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, createdAt: -1, _id: -1 },
  {
    name: "idx_active_orders_by_tenant_time",
    partialFilterExpression: { status: "ACTIVE" }
  }
);
~~~

Truy vấn phải ngụ ý điều kiện partial `status=ACTIVE`, nếu không planner **không thể mặc định** dùng index chỉ chứa ACTIVE documents vì sẽ bỏ sót dữ liệu hợp lệ:

~~~javascript
// Candidate hợp điều kiện partial:
db.orders.find({ tenantId: "shop-a", status: "ACTIVE" })
  .sort({ createdAt: -1, _id: -1 }).limit(20);

// Không được giả định index partial bao phủ all statuses:
db.orders.find({ tenantId: "shop-a" })
  .sort({ createdAt: -1, _id: -1 }).limit(20);
~~~

Partial index có thể giảm disk và write overhead với subset nhỏ, nhưng đổi status từ ACTIVE sang ARCHIVED sẽ cập nhật index. Cần so lợi ích với query frequency và data distribution; đừng tạo hai partial indexes cho mọi status nếu bản chất đang tái tạo full index bằng cách phức tạp hơn.

### 8.2. Sparse index khác partial index

Sparse index bỏ qua documents không có indexed field theo semantics của MongoDB index type/options; partial index định nghĩa predicate linh hoạt hơn. Với `null`/missing fields hoặc unique constraints, hai lựa chọn có **khác biệt hành vi quan trọng**. Không dùng sparse index như “chỉ số index nhỏ hơn” nếu queries cần cả documents thiếu field. Kiểm thử migration có documents legacy và xem chính xác uniqueness semantics.

### 8.3. Multikey index cho arrays

~~~json
{
  "tenantId": "shop-a",
  "orderId": "O-101",
  "items": [
    {"sku": "SKU-1", "qty": 2},
    {"sku": "SKU-2", "qty": 1}
  ]
}
~~~

Một index trên `items.sku` trở thành multikey index nếu field là array:

~~~javascript
db.orders.createIndex(
  { tenantId: 1, "items.sku": 1 },
  { name: "idx_order_items_by_sku" }
);
~~~

Nó có thể giúp query “Orders của tenant có chứa SKU”, nhưng **mỗi array element có thể tạo index entries**; documents có arrays rất lớn làm index lớn và writes nặng. Một số dạng compound multikey bị hạn chế khi nhiều indexed fields là arrays; query trên nhiều conditions trong cùng array element cần cân nhắc `$elemMatch` để đảm bảo semantics. Không tùy ý tạo index cho mọi nested field trong một document lớn.

### 8.4. Covered query có lợi nhưng không phải mục tiêu tuyệt đối

Một query cần `tenantId,status,createdAt` có thể được phục vụ bởi index chứa đúng những fields đó, tránh fetch full document. Nhưng tạo thêm 5 fields chỉ để cover 1% requests có thể làm tăng index size, write I/O, RAM pressure và giảm cache efficiency cho cả workload. So `FETCH` cost với total app end-to-end; không coi một stage `FETCH` xuất hiện là lỗi.

### 8.5. Unique index là correctness constraint

~~~javascript
db.products.createIndex(
  { tenantId: 1, sku: 1 },
  { unique: true, name: "uq_product_sku_per_tenant" }
);
~~~

Index này bảo vệ business uniqueness cho các inserts/updates cạnh tranh. Một bảng “ít được query” không có nghĩa có thể drop unique index mà không phá invariant. Với sharded collection, quy tắc cho phép unique index liên quan shard key/topology; kiểm tra server docs trước khi dùng composite unique trên cluster.

### 8.6. TTL index không phải công cụ exact expiration

MongoDB TTL index được dùng để loại dữ liệu hết hạn theo điều kiện và background TTL monitor; nó **không bảo đảm document bị xóa chính xác tại một mili-giây đã định**. Dùng TTL để quản lý retention có thể có độ trễ và cần backup/legal-hold considerations. Không dùng TTL như phép kiểm tra quyền “nếu document còn trong collection thì token còn hiệu lực”; authorization phải kiểm tra `expiresAt > now` theo policy.

### 8.7. Index intersection và duplicate indexes

Nếu đã có `{tenantId:1,status:1}` và `{tenantId:1,status:1,createdAt:-1}`, có thể index đầu bị compound index sau thay thế cho những query prefix tương ứng, nhưng **không tự động drop**: cần xét index properties (unique/partial/collation/sparse), size, writes, query planner, performance, TTL và cả workload khác. Query planner có thể phối hợp indexes trong một số tình huống, nhưng tạo 5 single-field indexes rồi mong intersection luôn tối ưu thường kém rõ ràng hơn thiết kế theo query shapes.

## 9. MongoDB: phân trang ổn định phải đi cùng index

Một pattern không hiệu quả ở page sâu:

~~~javascript
db.orders.find({ tenantId: "shop-a", status: "PAID" })
  .sort({ createdAt: -1, _id: -1 })
  .skip(300000)
  .limit(30);
~~~

`skip(300000)` không có nghĩa MongoDB nhảy trực tiếp tới đúng 30 documents cuối; việc bỏ qua nhiều entries có thể tốn thời gian dù query có index. Với trang danh sách có thứ tự ổn định, cân nhắc **keyset pagination**:

~~~javascript
const afterCreatedAt = ISODate("2026-10-14T09:15:00Z");
const afterId = ObjectId("670cfdfb7e5c58942dd38211");

db.orders.find({
  tenantId: "shop-a",
  status: "PAID",
  $or: [
    { createdAt: { $lt: afterCreatedAt } },
    { createdAt: afterCreatedAt, _id: { $lt: afterId } }
  ]
})
.sort({ createdAt: -1, _id: -1 })
.limit(30);
~~~

**Điều kiện:** `_id` thật sự có BSON ObjectId cùng kiểu với cursor, thứ tự `_id` ổn định, bộ lọc/tenant/status giữ nguyên và index phù hợp. Ví dụ cursor dùng một ObjectId minh họa, không phải ID có trong dữ liệu thật. Với `orderId` dạng string thì dùng đúng type/collation thay vì ObjectId.

Keyset có thể tránh offset lớn, nhưng truy vấn `$or`/range và sort vẫn phải kiểm tra `explain`: planner có thể hợp/scan nhiều bounds với chi phí khác nhau. Nếu cần snapshot tuyệt đối trên nhiều trang giữa các writes, keyset **không tự đảm bảo snapshot transaction**; phải xác định consistency/snapshot token phù hợp với business.

### 9.1. Cursor là một phần của API contract

Cursor nên gắn với:

- Tenant và authorized query scope.
- Filters và sort order, index/collation semantics.
- Trường tie-breaker đầy đủ (`createdAt`, `_id`).
- Expiry/chữ ký hoặc validation nếu client có thể sửa cursor.
- Cách xử lý row bị xóa/được thêm giữa các trang.

Không đưa raw MongoDB credentials, access tokens hoặc private query fields vào cursor trả client. Không cho client chọn một index name tùy ý để `hint` trong production API.

### 9.2. Một index có thể giúp `sort` mà chưa giúp `count`

Query liệt kê top 30 và query đếm toàn bộ cùng filter có **mức công việc khác nhau**. Index top-K có thể dừng sớm khi tìm đủ records, trong khi exact `countDocuments` phải đếm toàn bộ matching set theo semantics. Nếu dashboard cần aggregate thường xuyên, cân nhắc materialized counter/view có freshness contract, không tự coi `count` sẽ rẻ như `limit(30)`.

## 10. MongoDB: chi phí duy trì và rủi ro thay đổi index

Mỗi index không miễn phí. Với một Order document mới:

~~~text
INSERT Order
  +-- update _id index
  +-- update tenant-status-time index
  +-- update tenant-customer-time index
  +-- update unique tenant-orderId index
  +-- possibly update partial/multikey entries
~~~

Các update fields cũng có thể phải cập nhật index entries liên quan. Tăng số indexes có thể làm chậm writes, tăng storage, cache pressure, replication traffic/lag và thời gian build/backup. Đặt mục tiêu **nhỏ nhất đủ dùng** theo workload và invariants.

### 10.1. Đo trước khi quyết định giữ hay bỏ

Một bảng review:

| Index | Query shape hỗ trợ | Read improvement | Write/index cost | Quyết định |
| --- | --- | --- | --- | --- |
| `uq_orders_tenant_order_id` | Q3 + uniqueness | Exact lookup | Moderate | Giữ vì invariant |
| `idx_orders_list_by_status_time` | Q1 | p95 listing giảm theo benchmark | Tăng insert/update/status churn | Giữ nếu lợi ích đạt |
| `idx_orders_by_customer_recent` | Q2 | Customer history giảm scan | Storage/maintenance | Cân nhắc theo frequency |
| `idx_status_only` | Không có shape đủ chứng minh | Planner ít dùng | Thừa write overhead | Candidate deprecation, cần điều tra |

Các nhận định trên chỉ là ví dụ tư duy; quyết định production cần **query/index usage metrics và business contract**. Một index “ít đọc” vẫn có thể phục vụ báo cáo hàng tháng hoặc job khẩn cấp. Index usage stats có scope theo node/restart và không tự mô tả mọi tình huống; hiểu rõ cửa sổ đo.

### 10.2. Hidden index để thử plan, nếu version hỗ trợ

MongoDB có khả năng **hidden index** ở những phiên bản phù hợp để đánh giá ảnh hưởng tới planner trước khi drop thật. Một cách vận hành là ẩn candidate index, quan sát plan/read SLO và rollback nhanh bằng unhide nếu xấu; nhưng **hidden index vẫn được duy trì khi ghi**, nên không chứng minh được lượng write cost sẽ giảm sau khi drop. Hidden indexes cũng không thể áp dụng tùy ý cho mọi index bắt buộc như `_id`. Luôn kiểm tra version/server/cluster behavior và kế hoạch rollback.

### 10.3. Index builds và replication

Tạo index trên hàng chục triệu documents có thể tiêu thụ CPU/disk/memory, cạnh tranh với traffic và ảnh hưởng replication/backup. Cần:

- Dự đoán dung lượng tăng và giới hạn tài nguyên trước khi build.
- Lên maintenance/rollout window theo SLO/traffic.
- Theo dõi tiến độ, slow queries, lock/concurrency, replication lag.
- Đảm bảo index được tạo phù hợp trên replica set/shards.
- Không tạo cùng index từ mỗi Java app instance khi boot.
- Có owner và rollback plan nếu build lỗi hoặc p99 xấu.

### 10.4. Sharding và index khác nhau

Một query shard-targeted có thể chỉ truy vấn một phần cluster, trong khi query thiếu shard key có thể scatter-gather qua nhiều shards dù có index cục bộ. **Shard key design** là quyết định data distribution/scale, không tương đương thêm compound index sau này. Query inventory phải ghi rõ có đủ shard key để target route không, các shard hot spots và các sort/aggregations toàn cluster.

### 10.5. Index là một phần của schema migration

Đổi từ query chỉ lọc `tenantId` sang query lọc `tenantId,status,createdAt` có thể cần:

~~~text
Application query contract change
   -> create new index in advance
   -> verify index ready/usable
   -> canary code route
   -> measure plan / p95 / write cost
   -> remove obsolete index only after evidence
~~~

Không deploy query mới trong khi index đang build mà chưa có latency budget, hoặc drop index cũ ngay khi tạo candidate mới mà chưa có canary/rollback.

## 11. Cassandra: partition key và clustering key là “chỉ mục” đầu tiên

Cassandra **không tối ưu chủ yếu theo cách tạo nhiều secondary indexes cho mọi query** như trong một số RDBMS. Việc thiết kế bảng thường bắt đầu từ **truy vấn và phân bố partition**. Primary key gồm:

- **Partition key**: xác định nơi/nhóm replicas lưu dữ liệu; query có đầy đủ partition key thường tránh quét toàn cluster.
- **Clustering columns**: sắp xếp rows trong partition và hỗ trợ khoảng/`ORDER BY` theo giới hạn thứ tự.

### 11.1. Ví dụ query “20 Orders mới nhất của customer trong tháng”

~~~sql
CREATE TABLE commerce.orders_by_customer_month (
    tenant_id text,
    customer_id text,
    order_month text,
    created_at timestamp,
    order_id text,
    status text,
    total_minor bigint,
    PRIMARY KEY (
        (tenant_id, customer_id, order_month),
        created_at,
        order_id
    )
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

Truy vấn phù hợp:

~~~sql
SELECT order_id, created_at, status, total_minor
FROM commerce.orders_by_customer_month
WHERE tenant_id = ?
  AND customer_id = ?
  AND order_month = ?
  AND created_at >= ?
  AND created_at < ?
LIMIT 20;
~~~

**Lập luận:** ba trường `tenant_id,customer_id,order_month` xác định partition; `created_at` là clustering column đầu và đã được cấu hình giảm dần; `order_id` là tie-breaker cho cùng timestamp. Đọc top 20 trong partition có thể hiệu quả hơn cách lọc tất cả Orders toàn hệ. Các điều kiện range phải tuân thủ quy tắc Cassandra CQL cho clustering columns và schema cụ thể.

### 11.2. Vì sao có `order_month`?

Một khách hàng rất lớn có thể có hàng chục triệu events/Orders qua nhiều năm. Partition `(tenant,customer)` không có time bucket có thể trở thành **wide partition** khó quản lý, repair/compaction/read lớn. Bổ sung `order_month` giúp giới hạn partition size theo chu kỳ; nhưng tạo trách nhiệm ở application:

- Query nhiều tháng phải truy vấn nhiều partitions, không có một global sort tự động.
- Java aggregator phải merge và giới hạn results, có deadline/concurrency.
- Chọn tháng/tuần/ngày dựa trên dữ liệu skew, số rows/bytes mỗi partition và query frequency.
- Không tạo partition quá nhỏ nếu query luôn cần nhiều months, gây read fan-out.

Đây là tradeoff **data model**, không phải “thêm index sẽ tự sửa hot partition”.

### 11.3. Query không có partition key là dấu hiệu sai access pattern

~~~sql
-- Muốn lấy tất cả Order có status='PAID' trên mọi tenant:
SELECT * FROM commerce.orders_by_customer_month
WHERE status = 'PAID';
~~~

Với schema trên, query không có partition key. Nó có thể bị CQL từ chối hoặc phải dùng cơ chế indexing/allow filtering không thích hợp với volume lớn; không được coi `ALLOW FILTERING` là tối ưu hiệu năng. Nếu business thật sự cần “Orders theo status toàn hệ”, cân nhắc **bảng truy vấn riêng** keyed theo tenant/status/time hoặc một analytics/search system với hợp đồng freshness phù hợp. Đừng tự bổ sung `status` vào primary key của bảng history nếu phá truy vấn hiện hữu.

### 11.4. Denormalization là lựa chọn có kiểm soát

~~~text
Authoritative Order event
       |
       +-- orders_by_id
       +-- orders_by_customer_month
       +-- orders_by_status_month
       |
       v
  each table supports a specific query pattern
~~~

Đây có thể là mô hình hợp lý với Cassandra: **nhiều bảng cho những truy vấn khác nhau**. Nhưng mỗi bảng làm tăng write amplification và **consistency/reconciliation complexity**, đặc biệt khi một projector lỗi giữa các writes. Cần stable operation IDs, source versions, idempotent writes, outbox/CDC và định nghĩa freshness, không tuyên bố multi-table writes là atomic/distributed transaction theo mặc định.

### 11.5. Partition key quá đơn giản cũng có rủi ro

Nếu mọi Orders dùng `tenant_id` làm partition key, một tenant lớn có thể dồn traffic và storage vào một partition/hot key. Nếu dùng hash ngẫu nhiên để phân tán, query theo customer/month phải fan-out nhiều nơi và mất thứ tự tự nhiên. Chọn partition key từ **đặc điểm truy vấn + phân bố tải + kích thước partition**, không chỉ chọn trường nhiều giá trị nhất.

## 12. Cassandra secondary index và SAI: không thay query-driven modeling

Các dòng Cassandra/managed offerings có hỗ trợ các dạng secondary indexing khác nhau. **Storage-Attached Index (SAI)** trên Apache Cassandra 5.x và một số sản phẩm tương thích hỗ trợ filtering theo những trường ngoài primary key, nhưng capability, query restrictions, kết hợp predicates, cost và consistency phụ thuộc phiên bản/implementation. Không cho rằng mọi Cassandra 4.x/5.x hoặc cloud service có cùng indexing.

### 12.1. Ví dụ dùng SAI sau khi xác nhận môi trường hỗ trợ

~~~sql
-- Ví dụ dành cho Cassandra có SAI tương thích:
CREATE CUSTOM INDEX IF NOT EXISTS orders_by_status_sai
ON commerce.orders_by_customer_month (status)
USING 'StorageAttachedIndex';
~~~

Index này có thể hữu ích cho một số query selective, nhưng **không tự cung cấp thứ tự newest-first trên mọi tenant**, không tạo atomic global secondary key, và có chi phí build/write/compaction/repair theo hệ cụ thể. Cần đọc query plan/tracing và đánh giá cardinality; predicate `status` rất phổ biến có thể trả tập lớn và không đáp ứng top-20 requirement.

### 12.2. ALLOW FILTERING không phải hiệu năng feature

~~~sql
SELECT * FROM commerce.orders_by_customer_month
WHERE total_minor >= 1000000 ALLOW FILTERING;
~~~

`ALLOW FILTERING` cho Cassandra xử lý một số truy vấn có thể cần lọc thêm và có khả năng chi phí rất lớn; không biến một query không phù hợp partition thành index lookup. Trên dữ liệu nhỏ/test có thể chạy nhanh, nhưng production nhiều partitions/rows có thể scan không bounded. Hãy kiểm tra query contract/schema; nếu truy vấn quan trọng, thiết kế bảng/materialized projection hoặc index chuyên biệt có bằng chứng phù hợp.

### 12.3. Index cardinality và read pattern

Một SAI trên boolean `archived` hoặc status có vài giá trị thường khớp rất nhiều rows; không thể suy “có index ⇒ ít bytes”. Với field có hàng triệu giá trị nhưng query rất thưa, index có thể giảm lọc nhưng cần xem write cost. Đọc **đúng partition** rồi dùng clustering bounds có thể rẻ hơn dùng secondary indexing trên một bảng không tối ưu cho query đó. Phải đo cả node CPU, read latency, SSTable scans, tombstones/compactions và hot partitions.

### 12.4. Cẩn thận với lightweight transactions và batch

Query theo key được tối ưu không thay yêu cầu **LWT `IF NOT EXISTS`/`IF version=?`** khi business cần uniqueness/conditional mutation. Index không chứng minh một event chỉ được ghi một lần; code phải đọc `[applied]`, có operation ID và xử lý timeout mơ hồ. Cassandra `BATCH` không thêm khả năng index toàn cluster và không thay data model tốt.

### 12.5. Test skew và tombstones

Một bảng Cassandra có partitions với hàng trăm tombstones sẽ có performance khác bảng sạch dù query/key giống nhau. TTL, deletes, compaction, repair và GC grace policy có thể tác động p99. Khi benchmark một schema mới, dựng cả dữ liệu **active, expired, deleted**, multi-month partitions và hot customers, không chỉ 100 hàng mới insert. Không tự chỉnh `gc_grace_seconds` để “tăng tốc” mà không đánh giá risk resurrection/repair.

## 13. Cassandra Java: chuẩn bị câu truy vấn theo full partition key

~~~java
import com.datastax.oss.driver.api.core.CqlSession;
import com.datastax.oss.driver.api.core.cql.PreparedStatement;
import com.datastax.oss.driver.api.core.cql.BoundStatement;
import com.datastax.oss.driver.api.core.cql.ResultSet;
import com.datastax.oss.driver.api.core.cql.Row;
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;

PreparedStatement recentByCustomer = session.prepare("""
    SELECT order_id, created_at, status, total_minor
    FROM commerce.orders_by_customer_month
    WHERE tenant_id = ?
      AND customer_id = ?
      AND order_month = ?
      AND created_at >= ?
      AND created_at < ?
    LIMIT 20
    """);

BoundStatement query = recentByCustomer.bind(
    authorizedTenantId,
    customerId,
    orderMonth,
    Instant.parse("2026-10-01T00:00:00Z"),
    Instant.parse("2026-11-01T00:00:00Z"));

ResultSet rows = session.execute(query);
List<String> ids = new ArrayList<>();
for (Row row : rows) {
    ids.add(row.getString("order_id"));
}
~~~

Ví dụ giả định `session` là `CqlSession` được dependency injection quản lý, `orderMonth` là partition bucket đã xác thực, `authorizedTenantId` đến từ principal, và dữ liệu trong một partition/range thỏa yêu cầu. Cần thêm input validation, deadline, consistency level theo SLA và row mapping thật. `LIMIT 20` chỉ giới hạn số rows **trả**, không chứng minh công việc server luôn là 20 lookups nếu partition/tombstone/index path không thuận lợi.

### 13.1. Đọc nhiều partitions cần merge có giới hạn

Một API “20 events mới nhất trong 3 tháng” thường phải query ba partitions. Java có thể chạy những requests này bất đồng bộ **với concurrency nhỏ và có deadline**, rồi merge theo `createdAt,orderId`. Không lấy toàn bộ partitions rồi sort 1 triệu rows trong JVM. Nếu query pattern này rất phổ biến, xem nên thiết kế một bucket rộng hơn hoặc một read model riêng phù hợp.

### 13.2. Prepared statement không tự tối ưu partition design

Prepared CQL giúp lặp lại execution có parameter binding an toàn và tránh parsing một số công việc, nhưng không biến `ALLOW FILTERING` thành indexed seek. Phải sửa schema/query shape nếu truy vấn không có full partition key hoặc cần quét rộng.

### 13.3. Tracing để tìm đường thực thi, có giới hạn

Cassandra tracing và metrics có thể cho biết coordinator/replica calls, latency, tombstones, reads/compactions. Tracing có chi phí và có thể chứa metadata nhạy cảm; chỉ bật theo policy/sampling trong test/canary được phê duyệt. Không chạy tracing mọi request production rồi coi đó là benchmark trung lập; tracing tự có overhead.

### 13.4. Không dùng Cassandra như search engine chỉ vì có secondary index

Truy vấn “fuzzy title contains”, global relevance ranking, full-text multi-language hoặc vector similarity không có hợp đồng giống `SELECT ... WHERE partition_key = ?`. Nếu business yêu cầu search, có thể cần search store/graph/vector subsystem được cập nhật từ source. **Index/projection đó là nguồn gợi ý**, không thay source-of-truth cho Order/payment/ACL.

## 14. Redis: key design thay cho thói quen “tạo secondary index”

Redis thường được truy cập bằng một key đã biết. `GET/SET/HGET` trên key là lối truy cập cơ bản hiệu quả, nhưng không giúp xử lý query “top 20 Orders của customer theo thời gian” nếu không có **cấu trúc hỗ trợ tra cứu đó**. Redis không tự lập B-tree index cho mọi field nằm trong JSON/Hash value; nếu cần tìm kiếm theo nhiều attributes, phải thiết kế materialized sets/zsets hoặc dùng Redis Query Engine/RediSearch khi có hỗ trợ.

### 14.1. Q6: exact lookup một session hoặc Order cache

~~~text
GET commerce:orders:shop-a:O-101:summary
GET commerce:sessions:shop-a:session-123
~~~

Ứng dụng biết **đầy đủ key**, nên không cần một index bổ sung trên field `orderId`. Chi phí thực còn gồm network RTT, serialization, TLS, connection/pool/server latency, memory eviction và cluster routing. Thêm một ZSET chỉ để tìm lại một key đã biết thường không giúp, còn tạo write amplification.

### 14.2. Q7: top 20 Orders mới nhất theo customer

Nếu yêu cầu:

~~~text
tenant=shop-a
customer=C-77
sort createdAt descending
limit=20
~~~

Cấu trúc có thể là một sorted set:

~~~text
ZSET key:
  commerce:orders:shop-a:customer:C-77:by-created

member = orderId
score  = createdAt epoch milliseconds
~~~

Lệnh để duy trì và đọc:

~~~text
ZADD commerce:orders:shop-a:customer:C-77:by-created 1791000000000 O-101
ZADD commerce:orders:shop-a:customer:C-77:by-created 1791000000500 O-102

ZRANGE commerce:orders:shop-a:customer:C-77:by-created 0 19 REV
~~~

`ZRANGE ... REV` là cú pháp Redis hiện đại; các client/versions cũ có thể dùng `ZREVRANGE` tương đương cho rank ranges. Score là số double của Redis, nên epoch milliseconds ở mức thời gian hiện nay được biểu diễn chính xác trong giới hạn integer precision của double; nếu dùng timestamp nanoseconds hoặc score tổng hợp lớn, cần xem giới hạn độ chính xác. **Các members có cùng score được sắp theo thứ tự từ điển**, không tự ổn định theo business key mong muốn nếu không thiết kế tie-breaker/cursor đúng.

### 14.3. Sorted Set là một index duy trì bằng writes

~~~text
OrderCreated(authoritative source)
     |
     +-- write Order document at source
     |
     +-- update Redis hash cache
     |
     +-- ZADD orderId into customer's sorted set
     |
     +-- on delete/reassignment -> ZREM old member
~~~

Sorted Set cho phép lấy top K theo score thuận tiện, nhưng có chi phí mỗi insert/delete, memory và đồng bộ. Nếu một Order chuyển customer hoặc bị hủy, ZSET có thể chứa member cũ; cần source version/consumer idempotency và repair. **Không chỉ thêm ZSET rồi quên maintenance**, vì đó là một read model cần lifecycle.

### 14.4. Không dùng `KEYS` cho search trong hot path

~~~text
KEYS commerce:orders:shop-a:*
~~~

`KEYS` duyệt keyspace và có thể gây blocking/latency đáng kể trên Redis lớn; không phù hợp làm API tìm kiếm production. `SCAN` hỗ trợ duyệt từng phần với cursor, không đồng nghĩa một search/index lookup chọn lọc; dữ liệu có thể thay đổi khi scan, kết quả có thể lặp/không là snapshot hoàn chỉnh và client vẫn có chi phí duyệt lớn.

Nếu endpoint cần “lấy tất cả Orders status PAID trong tuần” nhưng chỉ có key-value cache:

- Tạo **materialized set/zset** theo truy vấn có thể chấp nhận lag.
- Dùng authoritative MongoDB/Cassandra query có index/schema phù hợp.
- Hoặc dùng search/analytics backend thích hợp.

Không thêm các key patterns ngày càng rộng rồi gọi `SCAN MATCH ...` cho mỗi HTTP request.

### 14.5. Chọn Redis data structure theo thao tác

| Truy vấn/thao tác | Cấu trúc ứng viên | Giới hạn phải cân nhắc |
| --- | --- | --- |
| Exact Order summary | String/Hash theo key | Không tự tìm theo field khác |
| Membership “đã gắn tag X?” | Set theo tag / record | Memory và cập nhật khi tag đổi |
| Newest/top K IDs | Sorted Set | Score precision/tie-break, memory, maintenance |
| Rate limiting/TTL | Counter hoặc Lua/state theo key | Atomicity và expiration, không phải business ledger mặc định |
| Search nhiều fields/relevance | Redis Query Engine nếu có | Index memory, eventual update, authorization |
| Stream event by ID/group | Redis Streams | Delivery/ACK/replay, không phải secondary index query |

### 14.6. Redis Query Engine không có trên mọi deployment

Khi có Redis Search/Query Engine phù hợp với phiên bản/edition, có thể lập chỉ mục theo JSON/Hash fields, full-text, numeric, tags hoặc vectors. Nhưng đây là **một index subsystem** có mapping, memory/write cost và query semantics riêng; không được giả định plain Redis OSS `GET` đã hỗ trợ `FT.SEARCH`. Một search hit có relevance score cao không phải sự thật về tồn kho, tenant permission hoặc Order status; hydrate/verify ở nguồn khi nghiệp vụ yêu cầu.

### 14.7. Lưu ý Redis Cluster và hashtag

Khi dùng Redis Cluster, keys được phân phối theo hash slot. Nếu một Lua script/transaction cần cập nhật cùng lúc một Order hash và ZSET, multi-key operations phải tuân thủ ràng buộc cùng slot, ví dụ:

~~~text
commerce:{shop-a:C-77}:orders
commerce:{shop-a:C-77}:orders-by-created
~~~

Chọn hash tag phải cân bằng atomic multi-key access và phân bố tải; đặt tất cả orders vào một tag chung `{shop-a}` có thể gây hot slot. Cùng hash slot không tạo transaction xuyên MongoDB/Redis. Khi ZSET là projection, nên cập nhật qua idempotent event consumer và xác minh freshness thay vì nghĩ nó luôn đồng bộ với source.

## 15. Redis Java: exact key và Sorted Set cho query cụ thể

Ví dụ dùng Lettuce sync (hợp với một ứng dụng imperative):

~~~java
import io.lettuce.core.RedisClient;
import io.lettuce.core.api.StatefulRedisConnection;
import io.lettuce.core.api.sync.RedisCommands;
import java.util.List;

// redisClient được DI quản lý theo application lifecycle.
try (StatefulRedisConnection<String, String> conn =
         redisClient.connect()) {

    RedisCommands<String, String> redis = conn.sync();

    String zsetKey =
        "commerce:orders:" + authorizedTenantId
        + ":customer:" + customerId + ":by-created";

    List<String> ids = redis.zrevrange(zsetKey, 0, 19);
    // 1. Đối soát hiện hành ở Order authority nếu cần.
    // 2. Batch-fetch DTO theo IDs (không N+1).
    // 3. Kiểm tra tenant, trạng thái, quyền.
    // 4. Giữ thứ tự zset, bỏ item stale/denied.
}
~~~

`redisClient` nên là singleton/long-lived, không tạo cho từng request; code tạo connection trong `try` chỉ để minh họa sử dụng một connection scoped, còn production pool/sharing policy phụ thuộc workload và Lettuce connection semantics. `authorizedTenantId`/`customerId` phải được validate và encode thành key segment an toàn, không cho client tự cung cấp full key/raw Redis command.

`zrevrange` trả IDs, không xác nhận các Order vẫn tồn tại, được phép xem hoặc có trạng thái hiện tại như score. Nếu Redis ZSET là cache/projection và Order source đã xóa record, **lọc item stale**, phát metric và enqueue repair. Không dùng ZSET member tồn tại làm chứng cứ một Order/payment đã commit.

### 15.1. Cập nhật ZSET một cách idempotent theo member

~~~java
long createdAtMillis = createdAt.toEpochMilli();
redis.zadd(zsetKey, createdAtMillis, orderId);
~~~

`ZADD` cùng member/score lặp có thể idempotent về giá trị member cuối, khác `INCR`. Tuy nhiên nếu event cũ đến sau event mới và đổi score của cùng member, dữ liệu có thể bị lùi. Dùng source version/expected-version guard hoặc consumer ordering/repair; một `ZADD` mù không bảo đảm monotonic state. Nếu thay đổi customer, cần `ZREM` ở index cũ và `ZADD` ở index mới với cơ chế đồng bộ có recovery.

### 15.2. Đếm và phân trang theo score

`ZCARD` cho số members trong ZSET, không cho số Orders hợp lệ ở source nếu ZSET stale. `ZCOUNT` đếm theo score range của ZSET, không phải SQL count theo tất cả business predicates. Với cursor keyset, dùng score và member tie-breaker theo một thứ tự ổn định; không chỉ giữ last score nếu nhiều members có cùng score vì có thể lặp hoặc bỏ sót.

### 15.3. Chi phí của materialized indexes

Nếu mỗi Order được thêm vào 5 ZSETs (theo customer/status/category/time), một mutation có thể phải cập nhật 5 structures. Số sorted sets/sets lớn cùng TTL/index repair làm tăng memory, churn và operational load. Lập bảng **query benefit vs maintenance cost** giống MongoDB. Với use case chỉ gọi mỗi ngày một lần, có thể một batch export từ source rẻ hơn duy trì real-time index trong Redis.

## 16. Neo4j: index tìm node khởi đầu, traversal theo edges

Neo4j query thường gồm hai phần:

1. **Locate** một node/nhóm nodes ban đầu bằng label+property predicate.
2. **Expand** qua quan hệ để tìm neighbors/paths, filter và aggregate.

Index trên `Order.orderId` có thể cải thiện phần 1, nhưng nếu phần 2 duyệt hàng triệu relationships do một node hub, bottleneck vẫn tồn tại. Vì vậy phải xem cả **query plan và graph degree distribution**.

### 16.1. Exact lookup bằng unique constraint

~~~cypher
CREATE CONSTRAINT order_identity IF NOT EXISTS
FOR (o:Order)
REQUIRE (o.tenantId, o.orderId) IS UNIQUE;
~~~

Một composite uniqueness constraint ở phiên bản/edition hỗ trợ tạo cơ chế index backing cho exact lookup; **không tạo thêm một range index trùng hợp nếu không có lý do**. Query:

~~~cypher
MATCH (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
RETURN o.status AS status, o.createdAt AS createdAt;
~~~

Khi query đúng predicate và parameter types, planner có thể dùng index seek thay vì label scan. **Constraint bảo vệ uniqueness** ngoài việc hỗ trợ read, nên không drop dựa trên low query usage. Neo4j edition/version khác nhau có giới hạn về constraints và multi-property indexes; xác minh trước khi đưa vào migration.

### 16.2. Range index phục vụ range/equality predicates

~~~cypher
CREATE RANGE INDEX order_status_created IF NOT EXISTS
FOR (o:Order)
ON (o.status, o.createdAt);
~~~

Query ứng viên:

~~~cypher
MATCH (o:Order)
WHERE o.status = $status
  AND o.createdAt >= $from
  AND o.createdAt < $until
RETURN o.orderId, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Index có thể giúp tìm các nodes thỏa predicate, nhưng planner không nhất thiết luôn tránh `Sort`: các đặc tính index order, loại dữ liệu, query projection và version quyết định. Trong hệ multi-tenant, không nên bỏ `tenantId` khỏi predicate để dùng index có vẻ nhanh hơn; tính đúng đắn/ACL có ưu tiên cao hơn. Nếu đây là hot query, cân nhắc index bắt đầu bằng `tenantId` hoặc tách query model phù hợp rồi đo.

### 16.3. Graph index không thay đường duyệt hợp lý

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})
-[:PLACED]->(o:Order)
RETURN o.orderId, o.createdAt
ORDER BY o.createdAt DESC
LIMIT 20;
~~~

Index cho `Customer(tenantId,customerId)` giúp locate customer; từ đó query phải duyệt `PLACED` edges. Nếu customer là super-node với một triệu Orders, cần xét dữ liệu/relationship design, time buckets, precomputed latest edges/read model hoặc query path giới hạn. Tạo index trên `Order.createdAt` **không tự chữa mọi traversal từ hub**, vì planner có thể chọn start node khác; phải đọc `PROFILE`.

### 16.4. Text/full-text/range không có cùng semantics

Neo4j có nhiều index types theo version/edition:

| Loại | Ví dụ use case | Không được suy |
| --- | --- | --- |
| Range index | Equality/range trên indexed properties | Fuzzy natural-language ranking |
| Text index | Một số string predicates phù hợp, như contains/ends-with tùy version | Full-text analyzer/relevance |
| Full-text index | Search tokens, analyzer, relevance ranking | Exact business existence/ACL truth |
| Point index | Geospatial point predicates | Truy vấn bất kỳ trên scalar strings |
| Vector index | Nearest-neighbor embeddings theo index/version | Business correctness hoặc deterministic exact match |
| Uniqueness constraint | Khóa business duy nhất, index-backed lookup | Cardinality của mọi graph relationship |

Với một tính năng search bằng tiếng Việt, chọn analyzer/tokenization/normalization và xem query plan/relevance quality; một index text thông thường không giống full-text index. Trong nhiều phiên bản, full-text/vector index được truy cập theo procedure/query syntax riêng; đừng tự dùng `MATCH WHERE property = ?` rồi cho rằng đã sử dụng vector index.

## 17. Neo4j: đọc `EXPLAIN`, `PROFILE` và DB hits

`EXPLAIN` cho execution plan dự kiến **không chạy query**. `PROFILE` chạy query và thu thập thống kê thực, có thể gây tải; chỉ dùng ở môi trường kiểm soát, nhất là với mutation hoặc graph traversal lớn.

~~~cypher
EXPLAIN
MATCH (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
RETURN o.status;
~~~

~~~cypher
PROFILE
MATCH (o:Order {
  tenantId: $tenantId,
  orderId: $orderId
})
RETURN o.status;
~~~

### 17.1. Những plan operators cần quan sát

| Operator/metric | Ý nghĩa | Hành động |
| --- | --- | --- |
| `NodeIndexSeek` | Tìm nodes qua index bounds | Kiểm tra indexed property và estimated vs actual rows |
| `NodeUniqueIndexSeek` | Tìm qua unique constraint/index | Hợp với exact business key, nếu có |
| `NodeByLabelScan` | Scan nodes mang label | Chưa chắc lỗi nếu label nhỏ/ít rows |
| `AllNodesScan` | Scan toàn graph | Cần đặc biệt xem khi query selective |
| `Expand(All)` / `Expand(Into)` | Duyệt relationships | Kiểm tra fan-out/hub nodes và filters |
| `Filter` | Lọc sau access path | Cân nhắc đẩy predicate vào node lookup nếu đúng |
| `Sort` / `Top` | Sort / chọn top results | Kiểm tra số rows trước sort, memory |
| `DB Hits` | Số lần chạm storage theo operator | Tìm stage chi phí chủ yếu |
| `Rows` | Số rows qua operator | Nhận diện explosion từ traversal/cardinality |

Tên plan operators có thể khác theo Neo4j version/runtime/planner. **DB Hits không phải milliseconds**; một plan có ít hits hơn vẫn có thể chậm do computation/network/lock. Phải đo cả latency JVM/DB và memory.

### 17.2. Index seek không cứu query expansion không giới hạn

~~~cypher
MATCH (c:Customer {customerId: $customerId})
MATCH p = (c)-[*1..5]-(other)
RETURN p;
~~~

Ngay cả khi tìm `c` bằng index rất nhanh, variable-length traversal có thể tăng paths theo cấp số nhân. Giải pháp là giới hạn relationship types/direction, depth, constraints, label predicates và output size, hoặc thay query model; **không chỉ thêm index trên mỗi node property**.

### 17.3. Tránh function-on-property khi có thể

~~~cypher
// Có thể làm planner khó dùng index string như mong muốn:
MATCH (p:Product)
WHERE toLower(p.sku) = toLower($sku)
RETURN p;
~~~

Một hướng là chuẩn hóa `skuNormalized` khi ghi và index property đó, rồi query equality theo đúng kiểu/collation. Nhưng đây là **data migration/validation** và phải bảo vệ uniqueness/tenant policy; đừng thay đổi semantics của identifier chỉ để đạt index seek.

### 17.4. Graph query phải có tenant scope

~~~cypher
MATCH (c:Customer {
  tenantId: $tenantId,
  customerId: $customerId
})-[:PLACED]->(o:Order {tenantId: $tenantId})
RETURN o.orderId
LIMIT 20;
~~~

Không bỏ điều kiện tenant trên endpoint chỉ vì `PROFILE` cho thấy giảm DB hits; bỏ scope có thể trả dữ liệu tenant khác. Khi graph chứa edge cross-tenant do lỗi dữ liệu, cần check scope cả source node và target node trước khi trả nội dung. Một query có `LIMIT` nhưng không có ORDER BY xác định không bảo đảm “20 Order mới nhất”.

## 18. Neo4j Java Driver: đo plan và query dữ liệu có giới hạn

~~~java
import org.neo4j.driver.Driver;
import org.neo4j.driver.Session;
import org.neo4j.driver.SessionConfig;
import org.neo4j.driver.summary.ResultSummary;
import java.util.Map;

String cypher = """
    PROFILE
    MATCH (o:Order {
      tenantId: $tenantId, orderId: $orderId
    })
    RETURN o.status AS status
    """;

try (Session session =
         driver.session(SessionConfig.forDatabase("neo4j"))) {
    ResultSummary summary = session.executeRead(tx -> {
        var result = tx.run(cypher, Map.of(
            "tenantId", authorizedTenantId,
            "orderId", orderId));
        return result.consume();
    });
    if (summary.hasProfile()) {
        var profile = summary.profile();
        long dbHits = profile.dbHits();
        // Ghi telemetry nội bộ, không trả raw PROFILE
        // cho end users; kiểm tra kế hoạch theo version.
    }
}
~~~

`driver` là singleton long-lived được quản lý theo application lifecycle. `ResultSummary.profile()`/`dbHits()` minh họa phân tích performance theo Neo4j Java Driver hiện đại; hỗ trợ chính xác phụ thuộc driver/runtime version. `PROFILE` **chạy query thật**, nên không để string `PROFILE` trong production handler bình thường; chỉ bật cho test/diagnostics được phê duyệt. Một read-only `PROFILE MATCH` không mutate, nhưng `PROFILE CREATE/SET/DELETE` **có thể ghi** — không dùng nó để “xem plan thôi”.

### 18.1. Thực hiện read thường không cần `PROFILE`

~~~java
String readCypher = """
    MATCH (o:Order {
      tenantId: $tenantId, orderId: $orderId
    })
    RETURN o.status AS status
    """;

String status = driver.executableQuery(readCypher)
    .withParameters(Map.of(
        "tenantId", authorizedTenantId,
        "orderId", orderId))
    .withDatabase("neo4j")
    .execute()
    .records()
    .stream()
    .findFirst()
    .map(record -> record.get("status").asString())
    .orElse(null);
~~~

Ví dụ dùng `Driver.executableQuery` của các Neo4j Java Driver versions hỗ trợ. Trong hệ thật, cần phân biệt **không có Order**, **lỗi DB** và **Order thuộc tenant khác**, giới hạn cardinality, kiểm tra uniqueness constraints và xử lý status nullable. Đừng dùng stream lấy row đầu như cách che trường hợp có duplicate Order business keys: nếu kỳ vọng 1 row, verify uniqueness constraint/test.

### 18.2. Không tự tạo index cho mỗi relationship type

Graph relationship traversal được tối ưu bằng cách xác định start nodes, direction và types. Một query duyệt `PLACED` qua Order IDs được chọn có thể hoạt động tốt dù không có index riêng trên mọi relationship; index hữu ích khi query **lọc theo relationship property** hoặc tìm start nodes/edges theo predicate cụ thể mà version hỗ trợ. Đọc DB hits trước khi tạo bất cứ index quan hệ nào.

## 19. Full-text, vector và hybrid indexes: tối ưu ứng viên, không thay đúng sai nghiệp vụ

Một ứng dụng có thể mở thêm chức năng:

~~~text
Search products by Vietnamese description.
Find similar products using embeddings.
Combine lexical score and vector similarity.
Suggest top K items related to this customer.
~~~

Đây không còn là exact key lookup. MongoDB Search/Atlas Search, Neo4j full-text/vector, Redis Query Engine, hoặc search store riêng như Elasticsearch/OpenSearch có indexing, analyzer, ANN và ranking semantics khác B-tree/Cassandra partition lookup.

### 19.1. Vector index phải đo Recall@K và latency

Approximate nearest-neighbor (ANN) có thể bỏ sót một số neighbors đúng theo exact similarity. Đổi index parameters nhằm giảm latency có thể làm giảm **Recall@K**; thêm index hoặc tăng embedding dimension làm tăng RAM/build cost. Một benchmark tối thiểu phải có:

- Bộ query và ground truth cho exact nearest neighbors.
- Recall@K, p95/p99, memory footprint, index build time.
- Kết quả theo nhiều data sizes và phân bố queries.
- Chất lượng ranking nếu dùng reranker/hybrid fusion (ví dụ NDCG@K).
- Freshness lag của embedding/model-version và index updates.

Không dùng `topK cosine=0.92` làm bằng chứng một sản phẩm còn tồn kho hoặc user được phép xem. Search index là **candidate retrieval**; nơi quyết định quyền/trạng thái là nguồn dữ liệu có thẩm quyền.

### 19.2. Full-text index phụ thuộc analyzer

Một index full-text dùng tokenizer tiếng Anh không mặc nhiên phù hợp tiếng Việt có dấu, từ ghép, synonym, stopwords, case folding, code identifiers hay SKU. Dù query chạy nhanh, **search quality vẫn có thể kém**. Cần test bộ truy vấn thực tế, precision/recall và exact identifier path tách khỏi fuzzy retrieval. Đừng tăng chỉ số relevance bằng cách bỏ tenant/ACL filter.

### 19.3. Hybrid search có thêm chi phí

Kết hợp BM25 và vector search bằng một rank fusion thường yêu cầu tìm nhiều candidates, merge/rerank, kiểm tra authorization và hydrate source records. Tăng `topK` để “cải thiện recall” có thể tăng CPU, network, payload và tail latency. Dùng candidate budget, per-backend deadline và đo rõ:

~~~text
Total search p99
  = lexical retrieval
  + vector retrieval
  + fusion/rerank
  + authoritative verification
  + serialization/network/queue
~~~

Các nhánh có thể thực thi đồng thời, nên công thức trên chỉ là **các thành phần cần đo**, không phải phép cộng latency thực tế nếu concurrency. Mục tiêu là phân biệt chỗ nào index optimization giúp và chỗ nào business validation/IO mới là bottleneck.

### 19.4. Index-lag không được ngụy trang thành NotFound

Nếu MongoDB Order source đã commit, search projection chưa refresh/reindex, search miss không chứng minh Order không tồn tại. Nếu index trả record đã revoke, không được cho phép action chỉ vì score cao. Đây là ranh giới **correctness vs performance** không được đánh đổi khi thêm/đổi index.

## 20. Benchmark có ý nghĩa: workload, baseline và A/B

Hiệu năng phải được kiểm chứng bằng **số liệu tái lập được**. Một phép thử có giá trị hơn câu “sau khi thêm index thấy nhanh hơn” là:

> *Với cùng dataset 20 triệu Orders, phân phối tenants và hỗn hợp 80% read–20% write, query shape Q1 giảm p95 server time, p99 HTTP và docs examined ở độ tải X; throughput write không suy giảm quá mức chấp nhận, storage/index footprint nằm trong budget.*

### 20.1. Tạo workload đại diện

Không benchmark chỉ một query input:

~~~text
Tenant distribution:
  1% tenants account for 65% Orders.
  Others are small.

Order status distribution:
  PAID: 65%, NEW: 20%, CANCELLED: 10%, OTHER: 5%.

Query mix:
  50% Q1 list by status/date
  20% Q2 customer history
  20% Q3 exact lookup
  10% dashboard/report query

Write mix:
  Inserts plus status transitions and backfills.
~~~

Đây chỉ là **một fixture giả định**, phải thay bằng phân phối thực tế được cho phép dùng để test. Hãy tạo nhiều thời gian dữ liệu, hot/cold partitions, records lớn/nhỏ, missing fields, tombstones và cross-tenant cases. Index thể hiện xuất sắc trên random uniform data có thể không tốt trên production có high skew.

### 20.2. Giữ các yếu tố khác cố định

| Yếu tố | Nguy cơ nếu thay cùng lúc |
| --- | --- |
| Server/driver versions | Thay query planner/runtime làm khó quy lợi ích cho index |
| Hardware/CPU/memory/storage | Cache/IO khác tạo chênh lệch giả |
| Connection pools/concurrency | Queue wait khác nhau áp đảo execution time |
| Data size/distribution | Index selectivity biến đổi |
| Replication/sharding | Routes/quorum/replica latency khác |
| Query shape/limit/projection | Không còn đo cùng thao tác |
| Warm cache/plan cache | First-run vs steady-state không so được |
| Background compaction/index build | Gây nhiễu p99 và write latency |
| Read/write concern | Đổi độ bền/consistency để lấy latency thấp hơn là đổi contract |
| JVM/GC/JIT | Warmup/runtime state ảnh hưởng latency |

Đừng so query có `limit 20` với query cũ trả 200. Đừng so một read trên primary mới với read trên stale secondary cũ mà kết luận index nhanh hơn. **Đúng cùng business result** là điều kiện đầu tiên trước khi so thời gian.

### 20.3. Baseline nên ghi những gì?

Một mẫu record:

~~~yaml
experimentId: order-index-q1-2026-11
queryShape: Q1
dataset:
  orders: 20000000
  hotTenantShare: 0.65
  activeOrderRatio: 0.20
runtime:
  jdk: 21
  applicationInstances: 4
  requestConcurrency: 100
controls:
  tenantAuthorization: enabled
  queryLimit: 30
  readConcern: "unchanged across variants"
  warmup: "recorded separately"
measures:
  - http_p50_p95_p99_ms
  - db_execution_p95_ms
  - docs_and_keys_examined
  - pool_wait_p99_ms
  - cpu_and_disk_io
  - index_storage_bytes
  - write_p95_p99_ms
  - error_timeout_rate
~~~

Đây là bản mô tả **một thí nghiệm dự kiến**, không phải số liệu đã đo. Cần lưu raw count/histograms, time window, system configuration và labels có thể đối chiếu; tránh tạo dashboard đẹp nhưng thiếu khả năng tái lập.

### 20.4. Đo cả p95/p99, không chỉ trung bình

Nếu 99/100 requests dưới 20 ms nhưng request thứ 100 mất 3 giây, average có thể che tail latency quan trọng. Một index mới có thể cải thiện p50 nhưng làm p99 tăng do write contention/index build/cold cache. Đo:

- Request rate/concurrency và lỗi/timeout.
- p50/p95/p99 end-to-end.
- DB execution time và plan-dependent stats.
- Queue wait ở Java driver và server.
- Time to first result vs full stream complete.
- Memory/GC/index size/disk IO.
- Per-tenant/per-query-shape distribution theo privacy policy.

Không định nghĩa SLO chỉ bằng một con số trung bình. Nếu endpoint có nhiều query shapes, một p95 chung cũng có thể che regression ở Q2 ít traffic nhưng quan trọng.

### 20.5. Ký hiệu thời gian: network và driver pool không ở trong server explain

~~~text
HTTP request
   |
   +-- authentication/authorization
   +-- queue for DB connection
   +-- network request to DB
   +-- DB query execution (EXPLAIN-like scope)
   +-- network response / cursor batches
   +-- DTO mapping / serialization
   +-- HTTP response
~~~

Nếu chỉ server execution giảm từ 50 ms xuống 10 ms mà pool wait vẫn 400 ms, API p99 có thể gần như không thay. Phải xem **trace phân rã latency** để biết index không phải nút thắt chính hoặc có bottleneck thứ hai.

### 20.6. Tính chi phí tổng theo volume

Một index tốt làm read nhanh hơn nhưng khiến write chậm hơn:

~~~text
Before:
  Q1 read p95 = 400ms
  Write p95   = 12ms
  Extra index storage = 0

After candidate:
  Q1 read p95 = 35ms
  Write p95   = 17ms
  Extra index storage = 9GB
~~~

Đây là **số giả định**. Nếu hệ có 20.000 Q1 reads/s và 200 writes/s, tradeoff có thể rất đáng; nếu 2 reads/ngày và 50.000 writes/s, chưa chắc. Cần thêm correctness, cluster capacity, cost, replication lag, backup/recovery và growth projections; không tối ưu “một request nhanh nhất” bỏ qua toàn hệ.

### 20.7. Benchmark read paths nhưng không quên writes

Một index mới có thể tăng chi phí cho:

- Inserts (thêm nhiều index entries).
- Updates các indexed fields (di chuyển entries).
- Deletes và TTL cleanup.
- Compaction/repair (tùy database).
- Replication/log shipping và recovery.
- Backup/restore.
- Hot key/partition churn.

Đọc nhanh thêm 5 ms không đáng nếu p99 của checkout writes tăng 2 giây do write amplification. **Theo dõi các workload cạnh tranh tài nguyên** chứ không test riêng một query trong hệ vắng.

## 21. Quyết định dựa trên dữ liệu: scorecard cho candidate index

Một scorecard nên có bằng chứng ở cả bốn chiều:

| Chiều | Câu hỏi | Ví dụ bằng chứng |
| --- | --- | --- |
| **Query benefit** | Scan/sort/DB hits giảm? | Explain/PROFILE/trace + p95/p99 |
| **Write/storage cost** | Thêm IO/disk/memory/compaction? | Load test writes + size metrics |
| **Correctness/security** | Kết quả, tenant, uniqueness giữ đúng? | Row-set diff, ACL tests, CAS/idempotency |
| **Operations** | Build/rebuild/recover/rollback có an toàn? | Runbook, canary, capacity, alert |

Không gộp bốn chiều thành một “index score” nếu một chiều là **hard requirement**. Ví dụ drop unique index để giảm write latency sẽ phá business invariant dù read/write tổng cộng “đẹp hơn”.

### 21.1. Bảng quyết định mẫu cho ba ứng viên

| Candidate | Query chính | Bằng chứng cần đạt | Điểm có thể loại |
| --- | --- | --- | --- |
| Mongo compound tenant/status/time | Top 30 Order newest | IXSCAN bounded, no heavy SORT, p95 giảm | Write/index cost quá cao, Q2 regression |
| Cassandra table keyed customer/month | Recent Order history | Reads targeted partitions, bounded rows | Hot partitions hoặc fan-out nhiều tháng |
| Redis ZSET per customer | Top 20 Order IDs | Latency nhanh và freshness được kiểm soát | RAM/index maintenance vượt ngân sách, stale members |
| Neo4j unique identity | Exact Order node | Index seek, no broad scans, uniqueness | Không được xóa nếu vẫn cần invariant |
| Neo4j range status/time | Status/date listing | PROFILE rows/DB hits giảm | Traversal vẫn dominates, index không được planner chọn |

Đối với mỗi candidate, viết **giả thuyết có thể bác bỏ**: “Nếu tạo index X, Q1 sẽ đọc ít documents hơn và p95 giảm, trong khi write cost không tăng quá budget.” Sau benchmark, nếu dữ liệu phủ định giả thuyết, **không giữ index chỉ vì đã mất công tạo**.

### 21.2. Từ query shape tới index proposal

~~~text
Q1: exact tenant+status, date sort
   -> Mongo compound equality+sort/range

Q2: recent customer events
   -> Cassandra partition(customer, month) + clustering(time)

Q3: exact Order ID
   -> Mongo unique index / Cassandra full PK / Neo4j unique key

Q4: Redis session by key
   -> key naming + TTL, NO extra secondary index

Q5: product graph traversal
   -> index start node ID + bound relationship expansion

Q6: fuzzy text/semantic retrieval
   -> text/vector search index, measure relevance and freshness
~~~

Đây là **mapping của những ví dụ**, không phải một bảng phân loại áp dụng cho mọi schema. Dữ liệu thực có thể chọn authoritative store hoặc read model khác. Điểm cần giữ là **mỗi index đều có một query predicate/path cụ thể** và được kiểm chứng bằng plan/metrics.

## 22. Correctness, multi-tenancy và index design không tách rời nhau

Tối ưu chỉ mục là một quyết định kỹ thuật, nhưng đổi query để dùng index sai có thể phá bảo mật hoặc kết quả.

### 22.1. Tenant filter là điều kiện bắt buộc, không phải tùy chọn tối ưu

Sai:

~~~javascript
// Có thể nhanh hơn nhưng bỏ mất tenant scope:
db.orders.find({ orderId: "O-101" });
~~~

Đúng theo use case multi-tenant:

~~~javascript
db.orders.find({
  tenantId: authorizedTenantId,
  orderId: "O-101"
});
~~~

Index nên **phục vụ predicate bắt buộc**, không làm developer bỏ predicate đó. Database role `find` trên collection không tự giới hạn tới tenant; `authorizedTenantId` phải lấy từ principal đáng tin và source authorization có thể cần thêm check object ownership/ACL.

### 22.2. Filter/sort đúng chưa đủ nếu dữ liệu stale

Một Redis ZSET hoặc search index có thể trả Order ID đã xóa ở MongoDB source. Thời gian truy vấn 1 ms không làm kết quả stale trở thành đúng. Với nghiệp vụ cần current state, batch hydrate/verify từ authority theo tenant và version rồi mới trả DTO/hành động. Bảo đảm về **index freshness** là một contract riêng, phải có lag metrics/repair.

### 22.3. Index uniqueness bảo vệ cạnh tranh

Một ứng dụng có thể chạy `findBySku` trước `insert`, nhưng hai writers đồng thời đều thấy “không có”. Unique constraint trên `(tenantId,sku)` mới là hàng rào chống trùng ở MongoDB/Neo4j khi phù hợp. Cassandra có thể cần LWT/partition-key identity; Redis cần atomic command/script hoặc ledger. Đừng xóa unique constraint khi thay đổi read index nếu chưa có cơ chế tương đương.

### 22.4. Index không quyết định business transition

MongoDB compound index giúp `find({status:"NEW"})` nhanh, nhưng không tự ngăn `NEW -> PAID` sai nếu payment chưa xác nhận. Writer cần conditional update (expected status/version), idempotency và transaction ở nguồn có thẩm quyền. Neo4j graph index không bảo đảm chỉ có một `ASSIGNED_TO` relationship khi nhiều writers cập nhật đồng thời; cần domain invariant/locking protocol.

### 22.5. Query normalization cần giữ đúng semantics

Thay `email` bằng `emailLower` để index exact case-insensitive có thể thay quy tắc so sánh/uniqueness. Thay `createdAt` từ string sang Date làm thay sort/filters trên dữ liệu cũ. Thay unit price từ decimal sang integer minor currency cần migration có kiểm tra. Không coi những đổi này chỉ là performance optimizations; chúng là **schema/business migrations** cần compatibility/tests.

### 22.6. Không đưa EXPLAIN và profiler ra endpoint public

Raw plan có thể chứa schema/field names, hints, cardinalities, fragments của predicates hoặc metadata nhạy cảm. Giới hạn diagnostic APIs cho người vận hành được xác thực, redaction/retention, không cung cấp một HTTP `?explain=true` không kiểm soát cho mọi user. Tối ưu phải tuân thủ nguyên tắc least privilege.

## 23. Rollout index và data model có kiểm soát

Việc tạo index không nên là một dòng lệnh được thực thi ngẫu nhiên bởi mọi app instance khi khởi động. Các hoạt động tạo, ẩn, bỏ hoặc rebuild index có thể cạnh tranh CPU/IO, làm thay query plans và write latency. Quy trình an toàn:

~~~text
1. Query inventory + baseline
       |
2. Approve index proposal (owner, risk, cost)
       |
3. Create on staging / production-like data
       |
4. EXPLAIN/PROFILE + functional/tenant regression tests
       |
5. Benchmark mixed read/write workload
       |
6. Schedule production migration / capacity checks
       |
7. Build index with monitoring
       |
8. Canary application query changes
       |
9. Watch p95/p99, plan, write latency, lag, storage
       |
10. Decide keep / modify / rollback
       |
11. Review old indexes, remove only with evidence
~~~

### 23.1. Mỗi engine cần migration strategy riêng

| Engine | Thay đổi thường gặp | Rủi ro cần quan sát |
| --- | --- | --- |
| MongoDB | Create compound/partial index; collation; drop duplicate | Index build resource cost, planner regression, write amplification, replication/sharding |
| Cassandra | New table keyed by query; SAI/index nếu có | Backfill/CDC lag, wide partitions, tombstones, compaction, read-repair/replication |
| Redis | New ZSET/Set/search index | Memory, atomic update, stale members, eviction, Redis Cluster slots, repair |
| Neo4j | Constraint/range/full-text/vector index | Build time, graph plan changes, traversal cost, constraints fail on duplicate data |

Cassandra tạo bảng read model mới có thể cần thời gian dual-write/backfill và reconciliation lớn hơn nhiều so với MongoDB tạo một compound index. Redis ZSET không tự có dữ liệu khi deploy; cần bootstrap từ source có thẩm quyền, theo dõi version và cập nhật các changes trong lúc backfill. Neo4j tạo unique constraint có thể thất bại nếu graph có duplicate nodes.

### 23.2. Expand → backfill → verify → cutover → contract

Một cách rollout query/model mới:

1. **Expand:** tạo index/table/set/constraint mới khi app cũ vẫn chạy được.
2. **Backfill:** sao chép dữ liệu cũ theo source version, chunk có giới hạn, idempotent writes.
3. **Catch up:** CDC/outbox consumer áp events mới tới target; ngăn event cũ overwrite version mới.
4. **Verify:** compare unique IDs/counts/checksums, invariants và tenant isolation; đo query plan.
5. **Cutover:** canary traffic sang query/index/model mới, có feature flag nếu cần.
6. **Observe:** latency, errors, p99, lag, write costs.
7. **Contract:** chỉ xóa đường cũ khi chắc app versions/consumers đã di chuyển và có rollback.

Không “backfill 100% xong là ready” nếu source tiếp tục thay đổi trong khi backfill. Cần watermark/cursor/CDC agreement và reconciliation đối với các sự kiện tới lệch thứ tự.

### 23.3. Chỉ số chống ghi đè projection cũ

~~~text
Source Product version=102 -> projector updates Redis search list.
Late event Product version=101 arrives.

Unsafe:
  ZADD / SET blindly -> projection rolls back to v101

Safe:
  compare current sourceVersion and apply only newer
  (atomically within target where required)
~~~

Với MongoDB conditional update hoặc Redis Lua/Neo4j transaction/ Cassandra LWT phù hợp, có thể bảo vệ monotonic version tại target. Không cần biến mọi cache update thành transaction phân tán; phải xác định consistency contract và repair từ source.

### 23.4. Rollback không nhất thiết drop ngay index mới

Nếu query mới gây regression, rollback app query path trước có thể an toàn hơn drop index ngay khi cluster đang bận. MongoDB hidden index (nếu hỗ trợ) giúp đánh giá plan rollback, nhưng index hidden vẫn tốn write/storage; Redis ZSET có thể được giữ tạm để đối soát; Cassandra new table có thể phải retention trước khi xóa; Neo4j constraint có thể đang bảo vệ uniqueness. Quyết định cleanup sau khi hệ ổn định, có chủ sở hữu và bằng chứng.

### 23.5. Quyền migration phải tách runtime

Tạo index/DDL nên do migration identity có quyền hẹp và có audit thực hiện. Java API reader/writer thông thường không cần quyền `createIndex`, `DROP TABLE` hoặc thay Neo4j constraints. Không “sửa lỗi permission” ở app startup bằng cách cấp admin toàn cluster để query nhanh hơn.

## 24. Kiểm thử hồi quy chức năng, kế hoạch thực thi và tải

Đừng viết một test duy nhất: “after index p95 nhỏ hơn 20ms”. Một test tốc độ tuyệt đối dễ flaky theo machine/cache/CI. Thiết kế ba lớp:

1. **Correctness tests:** kết quả và authorization không thay.
2. **Plan/access-path tests:** query thực sự sử dụng đường dự kiến trong môi trường kiểm soát, có khả năng version-adapted.
3. **Performance tests:** phân phối latency/throughput/resource trên workload đủ lớn, chạy ngoài unit-test fast path.

### 24.1. JUnit 5: kết quả MongoDB giữ nguyên với query index-friendly

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Instant;
import java.util.ArrayList;
import java.util.Date;
import java.util.List;
import org.bson.Document;
import org.bson.conversions.Bson;
import org.junit.jupiter.api.Test;
import com.mongodb.client.MongoCollection;
import com.mongodb.client.model.Filters;
import com.mongodb.client.model.Sorts;

class OrderQueryContractTest {
    private MongoCollection<Document> orders; // Testcontainer fixture.

    @Test
    void listingIsTenantScopedSortedAndBounded() {
        String tenant = "shop-test";
        Bson query = Filters.and(
            Filters.eq("tenantId", tenant),
            Filters.eq("status", "PAID"),
            Filters.gte("createdAt", Date.from(
                Instant.parse("2026-10-01T00:00:00Z"))),
            Filters.lt("createdAt", Date.from(
                Instant.parse("2026-11-01T00:00:00Z")))
        );

        List<Document> result = orders.find(query)
            .sort(Sorts.orderBy(
                Sorts.descending("createdAt"),
                Sorts.descending("_id")))
            .limit(30)
            .into(new ArrayList<>());

        assertTrue(result.size() <= 30);
        for (Document doc : result) {
            assertEquals(tenant, doc.getString("tenantId"));
            assertEquals("PAID", doc.getString("status"));
        }

        for (int i = 1; i < result.size(); i++) {
            Date before = result.get(i - 1).getDate("createdAt");
            Date after = result.get(i).getDate("createdAt");
            assertFalse(before.before(after));
        }
    }
}
~~~

**Đây là test contract minh họa**; chưa chứng minh tie-breaker khi `createdAt` trùng, chưa test zero results, status khác hay pagination. Fixture phải có cả tenants khác, nhiều timestamp trùng và boundaries đúng; application code phải dùng same query builder. Test này không tự bảo đảm index usage; nó chứng minh business result không bị thay đổi vì tối ưu.

### 24.2. JUnit 5: kiểm tra có execution stats

~~~java
import com.mongodb.ExplainVerbosity;
import org.bson.Document;
import static org.junit.jupiter.api.Assertions.*;

Document explain = orders.find(query)
    .sort(Sorts.orderBy(
        Sorts.descending("createdAt"),
        Sorts.descending("_id")))
    .limit(30)
    .explain(ExplainVerbosity.EXECUTION_STATS);

Document stats = explain.get("executionStats", Document.class);
assertNotNull(stats);
assertTrue(((Number)stats.get("nReturned")).longValue() <= 30L);
~~~

Đoạn này được đặt **bên trong một integration test/harness** đã có `orders`, `query` và test data, không phải Java file đầy đủ. Ở MongoDB sharded/SBE versions, cách lấy metrics và stage tree có thể khác; kiểm tra `IXSCAN/indexName` cần parser hoặc snapshot-adapter theo version được pin. Không assert “luôn 10ms” trên một CI runner chia sẻ. Thay vào đó, performance gate báo cáo histogram và regression theo môi trường benchmark riêng.

### 24.3. Test kế hoạch nhưng không hardcode một operator cho mọi version

Một query MongoDB có thể dùng `IXSCAN` trong một engine, một plan wrapper khác trong phiên bản mới; Neo4j có thể dùng `NodeUniqueIndexSeek` hoặc operator mới. Điều cần kiểm chứng là **tính chất dự kiến**: có bounded index access path khi query selective, lượng rows/hits hợp lý, không sort/scan quá lớn. Một assertion theo exact JSON path dễ gãy khi upgrade, dù hiệu năng vẫn tốt.

### 24.4. Negative tests: index không giúp những query khác

Tạo những case:

~~~text
Q1: tenant + status + createdAt sort
Q1b: tenant only + createdAt sort
Q2: tenant + customer + createdAt sort
Q3: orderId exact, no tenant (must be rejected by API policy)
Q4: text regex unanchored on name
Q5: Mongo filter with type mismatch (Date vs String)
~~~

Yêu cầu report explain và results. Một index Q1 được phép tốt cho Q1 nhưng **không** được tuyên bố giải quyết Q1b/Q2/Q4 nếu plan không cho thấy điều đó. Q3 thiếu tenant là **security negative test**: không được tối ưu bằng việc bỏ tenant validation.

### 24.5. Cassandra tests: đúng partition và cả boundary tháng

Kiểm tra:

- Full partition key luôn được bind và validate.
- `order_month` đúng theo UTC/business timezone được định nghĩa.
- Các events sát cuối tháng không bị lọt/mất/nhân đôi.
- Query LIMIT 20 cho thứ tự đã định; nhiều tháng được merge stable.
- Hot customer có partition-size/latency nằm trong budget.
- Với SAI: kiểm tra indexed filtering thật sự cải thiện query được chỉ định; không dùng `ALLOW FILTERING` làm “bằng chứng index”.
- Khi version source thay đổi, read model không bị stale overwrites.

Một test 100 rows không chứng minh schema chịu được 100 triệu rows. Cần integration + load test với data skew và tombstones.

### 24.6. Redis tests: query structure và stale member

- Exact `GET key` không cần scan.
- `ZREVRANGE` trả top K theo score, kiểm tra timestamps trùng để xác định tie-breaker.
- Khi Order bị xóa/di chuyển customer, projection phải `ZREM` đúng và/or lọc từ source.
- Một Redis `SCAN MATCH` không được dùng như endpoint tìm kiếm paginated có guarantee.
- Redis Cluster multi-key updates đúng hash slot hoặc có giao thức eventual projection.
- Không dùng ZSET members làm nguồn xác nhận thanh toán/quyền.

### 24.7. Neo4j tests: locate node và traversal explosion

Với fixture gồm nhiều nhỏ và một super-node:

1. Query exact Order ID dùng phù hợp index/constraint.
2. Query 1-hop traversal có số rows/DB hits được đo.
3. Query multi-hop không bound thể hiện nguy cơ expansion.
4. Giới hạn tenant/edge types/depth, so `PROFILE` trước/sau.
5. Tạo constraint trên duplicate dữ liệu lab để quan sát lỗi; không dùng index creation để lặng lẽ “chọn một duplicate” mà bỏ qua integrity.

### 24.8. Fault tests khi build/migration

~~~text
T0 old application, old index available.
T1 start building candidate index/read model.
T2 inject write load + one backend slowdown.
T3 verify old query path still correct.
T4 candidate ready; canary new query path.
T5 compare p99, write latency, errors, source/version lag.
T6 roll back query path on regression.
T7 reconcile/rebuild projection as needed.
~~~

Không chạy fault injection phá dữ liệu hoặc delete indexes production nếu chưa có phê duyệt. Fault test nên diễn ra trên môi trường staging giống topology, với quyền/backup/rollback rõ ràng.

## 25. Những anti-pattern cần phát hiện trong code review

### 25.1. “Field nào cũng tạo một index”

~~~javascript
db.orders.createIndex({ status: 1 });
db.orders.createIndex({ customerId: 1 });
db.orders.createIndex({ tenantId: 1 });
db.orders.createIndex({ createdAt: 1 });
db.orders.createIndex({ totalMinor: 1 });
~~~

Năm indexes có thể tăng write cost, nhưng vẫn không hỗ trợ Q1 sort/filter theo cách tốt nhất. **Hỏi query shape nào dùng từng index** và xác minh plan trước khi giữ.

### 25.2. “Có compound index là mọi trường được indexed như nhau”

`{a:1,b:1,c:1}` không tương đương mọi hoán vị; query chỉ lọc `c` có thể không tận dụng prefix hiệu quả. Phải hiểu order và access bounds.

### 25.3. “Nên đưa field chọn lọc nhất lên đầu trong mọi tình huống”

Quy tắc này bỏ qua equality/sort/range, index reuse và data distribution. Đừng chọn field order bằng một heuristic duy nhất; so ESR/ERS, prefix queries, selectivity và execution plans.

### 25.4. “Nếu EXPLAIN báo COLLSCAN thì chắc chắn lỗi”

Khi table/collection rất nhỏ hoặc query trả hầu hết documents, full scan có thể rẻ hơn dùng index rồi FETCH nhiều lần. Mục tiêu là **chi phí tổng**, không phải cấm một stage.

### 25.5. “Nếu có IXSCAN là đã tối ưu”

Một IXSCAN quét 8 triệu keys để trả 30 rows vẫn có thể là plan kém. Xem bounds/keys/docs examined, sort và latency.

### 25.6. “Cassandra thêm ALLOW FILTERING để biến query thành indexed”

`ALLOW FILTERING` không thay partition/clustering data model. Trên dữ liệu nhỏ có thể chạy, nhưng sẽ gặp performance cliff khi data skew/hot partitions lớn.

### 25.7. “Redis SCAN là secondary index có phân trang”

SCAN là keyspace iteration, không tự đảm bảo snapshot/filter order hoặc top K theo business predicate. Thiết kế Sorted Set/Set, Query Engine khi có, hoặc dùng source phù hợp.

### 25.8. “Neo4j thêm index vào mọi property sẽ chữa variable-length query”

Nếu truy vấn duyệt một hub có hàng triệu edges, bottleneck nằm ở expansion/cardinality, không phải locate start node. Giới hạn path pattern, degree và query results.

### 25.9. “Drop index ít sử dụng để giảm disk ngay”

Index có thể là unique constraint, phục vụ periodic jobs hoặc được sử dụng trên shard/node khác. Cần xem tính đúng đắn, usage window, rollback, và data distribution; không dựa vào một chỉ số trong một ngày.

### 25.10. “Tăng tốc bằng cách bỏ tenant hoặc đổi consistency”

Bỏ `tenantId` filter, chuyển qua stale replica hoặc giảm write concern để đạt p95 thấp hơn là **thay đổi hợp đồng bảo mật/độ bền**, không phải tối ưu index tương đương. Nếu business đồng ý stale data thì phải công bố rõ; không giấu thay đổi này trong benchmark.

### 25.11. “Benchmark một request sau warmup là đủ”

Một request không đo throughput, p99, queueing, write amplification hoặc regression khi hot tenant tải cao. Phải dùng workload mix, thời gian đủ và nhiều repetitions.

### 25.12. “Index nhiều fields để không bao giờ FETCH”

Covering query có ích, nhưng index lớn dễ tăng write/disk/memory cost. Hãy đo chi phí FETCH thực; không tối ưu stage count như mục tiêu cuối.

### 25.13. “Cứ hint index mới để planner chịu dùng”

`hint` không biến index không phù hợp thành hữu ích; có thể làm query chậm khi data distribution thay. Dùng hint có kiểm soát để chẩn đoán, không mặc định vào production.

### 25.14. “Index nhanh hơn nghĩa câu trả lời đúng hơn”

Search/vectors/Redis projections có thể stale, ANN có false negatives, Graph relationships có thể thiếu hoặc sai quyền. Khi cần business decision, xác minh tại source/authority, transaction/conditional update riêng.

## 26. Bài tập thực hành: chứng minh chỉ mục đúng với truy vấn

Bạn được giao một nền tảng Java với dữ liệu:

~~~text
MongoDB: commerce.orders
  - Order source-of-truth
  - 20 million documents (lab scale tùy tài nguyên)
  - tenantId, orderId, customerId, status,
    totalMinor, createdAt, version

Cassandra: commerce.orders_by_customer_month
  - Order history read model
  - partition/customer/time bucket

Redis:
  - commerce:orders:<tenant>:<orderId>:summary
  - optional customer Sorted Set index

Neo4j:
  (:Customer)-[:PLACED]->(:Order)
  (:Order)-[:ASSIGNED_TO]->(:Courier)
~~~

Yêu cầu hệ:

~~~text
API-A: GET /orders/{id}                   exact Order
API-B: GET /orders?status=PAID&date=...    top 30 newest
API-C: GET /customers/{id}/orders          top 20/month
API-D: GET /customers/{id}/couriers        graph traversal
API-E: GET /search?q=...                   full-text/optional
~~~

Các con số 20 triệu, 30, 20 trong đề bài là **giả định thực hành**, không bắt buộc dựng dataset đó nếu máy lab không đủ. Có thể scale down và báo cáo rõ giới hạn suy rộng; muốn chứng minh p99 production cần một môi trường có tải/phân phối tương đương.

### 26.1. Nhiệm vụ A — lập query inventory

1. Liệt kê tối thiểu 10 query shapes, không chỉ tên endpoints.
2. Ghi predicates, sort, limit, projection, current source, request frequency và SLO.
3. Tạo các biến thể: status có/không, hot tenant/cold tenant, customer nhiều/ít Orders.
4. Chọn ba shapes quan trọng để ưu tiên, giải thích business impact.
5. Xác định query nào phải trả authoritative state và query nào có thể dùng eventual projection.
6. Xác minh mọi shape user-facing có tenant/ACL policy đúng.

**Nộp:** bảng inventory và ít nhất một truy vấn mà **không cần tạo index mới** vì đã có exact key access hoặc bottleneck nằm ở connection pool.

### 26.2. Nhiệm vụ B — MongoDB query/index alignment

1. Dựng Q1: `tenantId + status + createdAt range + sort(createdAt DESC,_id DESC) + limit 30`.
2. Chạy `explain("executionStats")` trên một dataset có skew; lưu `winningPlan, nReturned, totalDocsExamined, totalKeysExamined`.
3. Đề xuất index `{tenantId:1,status:1,createdAt:-1,_id:-1}`; ghi rõ vì sao từng field ở vị trí ấy.
4. Tạo index trong lab; đo lại cả cold/warm cache.
5. Thử biến thể **không có status**; giải thích vì sao Q1 index có thể không giải quyết Q1b.
6. Thử Q2 theo customer; quyết định có cần index khác không.
7. Thử `$regex` không anchored và type mismatch; không ép một index vô ích.
8. Kiểm tra query projection có `FETCH` không; quyết định có cần covered index.
9. Thử page sâu với `skip` và keyset, lưu explain/latency và correctness với timestamp trùng.
10. Đo insert/update p95 trước/sau, index size và ảnh hưởng replication/CPU.
11. Tạo/verify unique index business Order key và giải thích vì sao không drop chỉ vì ít reads.
12. Đề xuất cách ẩn/drop một duplicate index an toàn nếu version hỗ trợ.

**Nộp:** bảng before/after có số đo thực, screenshot/log output `explain` đã được redacted, kết luận candidate index có nên giữ hay không.

### 26.3. Nhiệm vụ C — Cassandra query-first data model

1. Thiết kế `orders_by_customer_month` keyed theo tenant/customer/month.
2. Chạy query `WHERE full partition key AND createdAt range LIMIT 20`.
3. Tạo customer có nhiều events, đánh giá partition size, TTL/tombstones và latency.
4. Thử query `status=PAID` thiếu partition key; giải thích vì sao `ALLOW FILTERING` không là giải pháp hiệu năng mặc định.
5. Nếu Cassandra version hỗ trợ SAI, thử secondary index trên `status` và đo hiệu quả so với bảng chuyên dụng `orders_by_status_month`.
6. Cho source update status trong lúc backfill bảng mới; thiết kế sourceVersion/idempotent replay để read model không lùi state.
7. Query ba tháng và merge top K ở Java với bounded concurrency; kiểm tra không quét vô hạn.

**Nộp:** sơ đồ primary keys, partition/query mapping, bảng chi phí đọc/ghi/compaction, kế hoạch sửa hot partitions và minh họa một query không thể làm tốt chỉ bằng thêm secondary index.

### 26.4. Nhiệm vụ D — Redis key và sorted index

1. Chứng minh `GET commerce:orders:tenant:id:summary` không cần một secondary index riêng.
2. Thử `SCAN MATCH` để làm customer listing trên data lớn và ghi lại vì sao không đáp ứng top-K contract.
3. Tạo ZSET theo customer với score `createdAtMillis`, đọc top 20 bằng `ZREVRANGE`/`ZRANGE REV`.
4. Thử hai Orders có cùng timestamp; thiết kế tie-breaker/cursor không bỏ sót.
5. Cho một Order bị xóa hoặc chuyển customer; verify ZSET/Hash được cập nhật hoặc bị filter bởi authority.
6. Đo memory, ZADD/ZREM latency và mức write amplification khi một Order thuộc nhiều materialized sets.
7. Redis Cluster: đề xuất key hashtag/slot strategy nếu cần atomic update nhiều keys, tránh hot slot.
8. Thử Redis outage và failover; xác định cache/projection có thể rebuild từ source ra sao.

**Nộp:** quyết định giữa GET, ZSET, Query Engine, hay nguồn khác theo query, kèm costs.

### 26.5. Nhiệm vụ E — Neo4j index và traversal

1. Tạo uniqueness constraint cho `Order(tenantId,orderId)` trong DB lab.
2. Chạy `EXPLAIN` và `PROFILE` cho exact Order lookup; ghi index seek/scan và DB hits.
3. Dựng Customer hub có 100.000 Orders giả lập; đo traversal `[:PLACED]`, rows và memory.
4. Thêm index `Order(status,createdAt)` và thử xem graph traversal có thực sự được cải thiện không.
5. Chuyển query thành start node/filter/direction/depth hợp lý, so hiệu quả với chỉ thêm index.
6. Với search bằng tên, so text/full-text options theo version và đo relevance, không trộn với exact SKU lookup.
7. Kiểm tra role reader không được tạo/drop indexes và query trả đúng tenant.

**Nộp:** trước/sau `PROFILE` với operator cấp chi phí chủ yếu và một kết luận “index không giúp vì bottleneck nằm ở graph expansion”.

### 26.6. Nhiệm vụ F — benchmark công bằng

Chạy hai phương án trên cùng workload/dataset:

~~~text
Variant A: baseline indexes/data models
Variant B: proposed query-aligned indexes/data models

Keep constant:
  - concurrency
  - workload query mix
  - Java/driver/server versions
  - read/write concern
  - response payload size
  - tenant ACL
  - cluster hardware and replica topology
~~~

Thu:

| Metric | Baseline | Candidate | Ghi chú |
| --- | --- | --- | --- |
| Q1 p95/p99 HTTP | Đo | Đo | Không chỉ server execution |
| Q1 docs/keys examined | Đo | Đo | MongoDB |
| Q2 partition reads/p99 | Đo | Đo | Cassandra |
| Redis top-20 p99 | Đo | Đo | ZSET vs scan |
| Neo4j DB hits/traversal rows | Đo | Đo | PROFILE |
| Write p95/p99 | Đo | Đo | Across mixed load |
| Index/storage bytes | Đo | Đo | Dung lượng |
| Error/timeout rate | Đo | Đo | Regression |
| Freshness/replication lag | Đo | Đo | Correctness |

Không điền số “đẹp” nếu chưa đo được. Nếu một chỉ số không khả dụng trong phiên bản driver, nêu hạn chế và dùng quan sát khác, không khẳng định khả năng đo chưa kiểm chứng.

### 26.7. Nhiệm vụ G — tìm một index không có ích

Đây là yêu cầu bắt buộc: đề xuất một index trông hợp lý nhưng **không cải thiện** query shape thật:

~~~text
Example:
  Index MongoDB: { status: 1 }
  Query: tenant + customer + createdAt sort

Hypothesis:
  Index status won't improve this query.
~~~

Chạy benchmark/explain, ghi kết quả và giải thích bằng predicates/sort/bounds. Nếu index vẫn giúp một query khác, không được kết luận “index vô dụng toàn hệ”; chỉ kết luận nó **không phục vụ shape đang xét**. Bài tập thành công khi biết **bác bỏ một đề xuất theo dữ liệu**, không phải tạo được nhiều indexes nhất.

### 26.8. Nhiệm vụ H — rollout và rollback

1. Viết phiếu review index gồm owner, query shape, baseline, candidate, chi phí và rollback.
2. Dùng migration identity có quyền DDL hẹp, không cho HTTP API tạo/drop index.
3. Build ở staging, chạy integrity/ACL/query regression tests.
4. Lập phương án canary và theo dõi p99, write latency, replication lag.
5. Mô phỏng performance regression ở một hot tenant; rollback query path trước khi drop index.
6. Kiểm tra các old indexes còn liên quan uniqueness/periodic jobs không trước khi xóa.

### 26.9. Tiêu chí chấm bài

| Tiêu chí | Đạt khi |
| --- | --- |
| Query-first | Mỗi candidate có query shape/filter/sort/projection/limit rõ |
| Evidence | Có baseline và plan/metrics trước/sau, không nói “thấy nhanh hơn” |
| MongoDB | Phân tích compound index prefix, ESR/ERS, explain, multikey/partial/unique |
| Cassandra | Partition/clustering key đúng query, biết giới hạn SAI/ALLOW FILTERING |
| Redis | Exact key vs ZSET/materialized index, hiểu maintenance/SCAN |
| Neo4j | Index seek + traversal profile, hiểu graph expansion |
| Correctness | Tenant ACL, row set, pagination, uniqueness và freshness không đổi sai |
| Cost | Có write amplification, index size và operational concerns |
| Benchmark | Cùng workload/environment, đo p95/p99 và DB pool/resource |
| Negative example | Bác bỏ được ít nhất một index không hữu ích |
| Rollout | Migration/canary/rollback, không DDL trong HTTP runtime |
| Communication | Nêu rõ kết luận, bằng chứng và những giới hạn chưa kiểm chứng |

## 27. Checklist code review: tối ưu chỉ mục có thể kiểm chứng

- [ ] Đề xuất chỉ mục bắt đầu từ một hoặc nhiều **query shapes thực**.
- [ ] Truy vấn có đủ **tenant/user authorization**; không xóa predicate để chạy nhanh.
- [ ] Có filter, sort, projection, limit, cursor và parameter types đầy đủ.
- [ ] Xét data distribution/hot tenants và độ chọn lọc thay vì chỉ average.
- [ ] MongoDB compound index đúng prefix và sort; có `explain("executionStats")`.
- [ ] Xem `COLLSCAN/IXSCAN/FETCH/SORT` và keys/docs examined, không chỉ index name.
- [ ] Partial/sparse/multikey/TTL/unique index được chọn đúng semantics.
- [ ] Index phục vụ uniqueness/business correctness không bị drop vì low read usage.
- [ ] Cassandra partition/clustering keys bắt nguồn từ access patterns, không dùng `ALLOW FILTERING` chữa mọi query.
- [ ] Cassandra SAI/index capability được xác minh theo version/managed deployment.
- [ ] Redis exact lookup không bị thay bằng `SCAN` trong HTTP path.
- [ ] Redis Sets/ZSETs có ownership, TTL/freshness, update, repair và memory budget.
- [ ] Neo4j query có start node hợp lý; `PROFILE` đo rows, DB hits và expansion.
- [ ] Text/full-text/vector indexes được đánh giá bằng đúng semantics và relevance metrics.
- [ ] Không đánh đồng search relevance/ANN hit với truth, authorization hoặc inventory.
- [ ] Benchmark trước/sau giữ nguyên query result, read/write concern và workload.
- [ ] Ghi p50/p95/p99, timeouts, throughput, DB pool wait và index write cost.
- [ ] Có test skew, cold/warm cache, missing fields, hot partitions và deep pagination.
- [ ] Có query regression tests cho những shapes **không được candidate phục vụ**.
- [ ] Có migration owner/DDL permissions, canary, metrics, rollback và cleanup plan.
- [ ] Không để mỗi app instance tự build/drop index khi startup.
- [ ] Các projections có source version, replay/idempotency và reconciliation policy.
- [ ] Kết luận giữ/loại candidate dựa trên dữ liệu, ghi rõ hạn chế đo lường.

## 28. Tổng kết và tài liệu tham khảo

**Index không phải mục tiêu; truy vấn đúng và đạt SLO với chi phí chấp nhận được mới là mục tiêu.** Khi một API chậm, hãy bắt đầu bằng query inventory và đo bottleneck thay vì bổ sung một index dựa trên tên field:

1. **Đặt query shape trước.** Filter, sort, projection, limit, tenant scope và data distribution quyết định access path cần thiết.
2. **Đọc plan và thống kê thật.** MongoDB `explain`, Neo4j `EXPLAIN/PROFILE`, Cassandra partition/clustering query analysis, Redis command/data structure evaluation.
3. **Chọn giải pháp đúng engine.** MongoDB compound/partial/unique; Cassandra bảng theo query/SAI có điều kiện; Redis key/ZSET/Query Engine; Neo4j index start node + bounded traversal.
4. **Đo lợi ích và chi phí.** p95/p99, rows/keys/docs examined, DB hits, pool wait, CPU, IO, index size, write latency và lag.
5. **Giữ business semantics.** Không bỏ tenant, không giảm consistency âm thầm, không coi search/projection là nguồn dữ liệu có thẩm quyền, không bỏ unique constraint.
6. **Rollout có kiểm soát.** Migration, backfill, verify, canary, rollback và loại bỏ indexes cũ chỉ khi có bằng chứng.
7. **Biết nói không.** Nếu bottleneck là connection pool, hot partition, graph expansion hoặc stale projection, tạo thêm index sai kiểu chỉ tăng gánh nặng vận hành.

### Tài liệu kỹ thuật chính thức để đối chiếu phiên bản

- [MongoDB Manual — Indexes](https://www.mongodb.com/docs/manual/indexes/): index types, compound, multikey, partial, TTL và unique.
- [MongoDB Manual — ESR Guideline](https://www.mongodb.com/docs/manual/tutorial/equality-sort-range-guideline/): ordering equality/sort/range và các tradeoffs.
- [MongoDB Manual — Explain Results](https://www.mongodb.com/docs/manual/reference/explain-results/): `executionStats` và query plans.
- [MongoDB Manual — Query Optimization](https://www.mongodb.com/docs/manual/core/query-optimization/): covered queries và plan considerations.
- [MongoDB Manual — Hidden Indexes](https://www.mongodb.com/docs/manual/core/index-hidden/): test index visibility trước khi drop.
- [Apache Cassandra Documentation — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/index.html): partition/clustering keys và query-first modeling.
- [Apache Cassandra Documentation — Storage-Attached Indexing](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/indexing/sai/sai-overview.html): SAI semantics và version-specific capabilities.
- [Redis — Data Types](https://redis.io/docs/latest/develop/data-types/): Strings, Sets, Sorted Sets và Streams.
- [Redis — Sorted Sets](https://redis.io/docs/latest/develop/data-types/sorted-sets/): ordered access và score/commands.
- [Redis — SCAN](https://redis.io/docs/latest/commands/scan/): cursor iteration, không phải search index.
- [Neo4j Cypher Manual — Search-Performance Indexes](https://neo4j.com/docs/cypher-manual/current/indexes/search-performance-indexes/): index types và predicates.
- [Neo4j Cypher Manual — Execution Plans](https://neo4j.com/docs/cypher-manual/current/planning-and-tuning/execution-plans/): `EXPLAIN`, `PROFILE`, DB hits và plan operators.
- [Neo4j Java Driver Manual](https://neo4j.com/docs/java-manual/current/): execute read queries, sessions, transaction và result summary.

**Thông điệp cuối:** *Một chỉ mục tốt phải có câu truy vấn cụ thể đứng phía trước và kết quả đo đứng phía sau. Nếu chưa chỉ ra được nó giảm scan/sort/graph expansion nào mà không phá tính đúng đắn hay chi phí ghi, đó mới là một giả thuyết — chưa phải một tối ưu đã được chứng minh.*
