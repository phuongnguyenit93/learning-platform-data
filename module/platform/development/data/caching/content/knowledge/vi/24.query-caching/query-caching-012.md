# Nhận diện khi tối ưu truy vấn và chỉ mục có lợi hơn thêm cache

## Mục tiêu học tập

Trong chương **Cache truy vấn** của module **DATA_CACHING**, một câu hỏi quan trọng trước khi thêm Caffeine, Redis hay `@Cacheable` là: **vấn đề nằm ở truy vấn/thiết kế chỉ mục chưa hợp lý, hay thật sự cần lưu lại kết quả để tránh công việc tốn kém?** Cache có thể giảm độ trễ và số lần gọi nguồn, nhưng không tự sửa một execution plan tồi, một truy vấn N+1, một phân trang quá sâu hoặc dữ liệu lệch do key/invalidation sai.

Bài này tập trung vào **quy trình nhận diện có bằng chứng**: đọc đặc trưng workload, đo thời gian và số lượng I/O ở nguồn, dùng `EXPLAIN (ANALYZE, BUFFERS)` và chỉ số ứng dụng, thử tối ưu query/index trước, rồi so sánh với phương án cache trên cùng tập request. Các ví dụ SQL thiên về **PostgreSQL**, nhưng nguyên tắc đánh giá áp dụng cho nhiều relational databases; cú pháp và planner của MySQL, SQL Server hoặc những hệ khác có thể khác.

Sau bài học, bạn có thể:

- Giải thích sự khác nhau giữa **giảm chi phí cho mỗi lần truy vấn** và **giảm số lần phải thực hiện truy vấn**.
- Nhận diện tín hiệu thiếu chỉ mục, chỉ mục sai thứ tự, điều kiện khó dùng index, scan quá nhiều hàng, sort lớn, N+1, truy vấn lặp và phân trang `OFFSET` sâu.
- Đọc các trường cốt lõi của PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`: estimated/actual rows, loops, scan/sort, shared blocks và thời gian thực thi.
- Phân biệt khi **sequential scan** là lựa chọn hợp lý với khi nó thực sự gây chi phí lớn.
- Thiết kế và thử **composite index, partial index, covering index, keyset pagination, batch fetching** theo predicate/order của query.
- Đánh giá tác dụng phụ của index: dung lượng lưu trữ, write amplification, bloat, maintenance, planner statistics và tác động đến transactions.
- Ước lượng điểm hòa vốn giữa **query đã tối ưu** với **cache có hit/miss**, không chỉ xem hit rate mà bỏ qua miss path, p95/p99, cold start và invalidation.
- Chỉ ra workload **query cardinality cao, ít tái sử dụng hoặc cần tính mới mạnh** mà thêm cache thường không kinh tế.
- Nhận diện trường hợp ngược lại: query vốn đã tối ưu nhưng tốn CPU/aggregation, read traffic cao và reuse lớn khiến cache có lợi.
- Thiết kế phép thử A/B, canary, tracing, regression test và quyết định rollout phù hợp với Spring Cache, Caffeine L1 và Redis L2.

## 1. Hai chiến lược tác động lên hai biến khác nhau

Giả sử một endpoint đọc dữ liệu sản phẩm từ PostgreSQL:

```text
GET /tenants/t1/products?category=keyboard&sort=price_asc
   |
   v
Spring query service
   |
   v
PostgreSQL SQL query
   |
   v
Result -> JSON response
```

Có hai hướng can thiệp:

**Hướng A — Tối ưu truy vấn và chỉ mục:**

- Chỉnh SQL/predicate/join.
- Thêm hoặc sửa index theo workload.
- Bớt số hàng phải đọc, giảm sort/I/O.
- Giảm số truy vấn do N+1/batching.
- Dùng pagination phù hợp.
- **Mỗi lần phải đọc nguồn đều trở nên rẻ hơn.**

**Hướng B — Thêm cache kết quả:**

- Lưu response DTO hoặc query result theo key.
- Lượt **HIT** tránh gọi database.
- Lượt **MISS**, cache lạnh, invalidation hoặc lỗi cache vẫn có thể phải chạy query.
- Thêm chi phí quản lý key, TTL, memory, serializer, monitoring và correctness.

```mermaid
flowchart TD
    A[Đường đọc chậm] --> B{Vì sao chậm?}
    B -->|Scan/sort/join/N+1 gây chi phí cao| C[Tối ưu query, index, batching]
    B -->|Query đã hiệu quả nhưng chạy quá nhiều| D[Đánh giá cache theo reuse/freshness]
    B -->|Cả hai| E[Tối ưu miss path trước, cache workload nóng sau]
    C --> F[Đo lại DB time, p99, QPS]
    D --> G[Đo hit, miss, memory, staleness]
    E --> F
    E --> G
    F --> H[So sánh theo SLO và tổng chi phí]
    G --> H
```

**Nguyên tắc:** index/query optimization cải thiện **chi phí mỗi lần tải**; cache giảm **tần suất tải**. Chúng bổ sung cho nhau, nhưng khi nguyên nhân là query tồi, thêm cache trước thường che triệu chứng trên hit và để lại đường miss dễ gây sự cố.

## 2. Mô hình chi phí để tránh quyết định theo cảm tính

Gọi:

- `q`: số request truy vấn logic mỗi giây.
- `h`: tỷ lệ cache hit có ích, trong cùng workload và time window.
- `tH`: độ trễ đường HIT, gồm lookup/deserialize/overhead liên quan.
- `tM`: độ trễ đường MISS, **đã bao gồm** lookup cache và query hiện tại.
- `tO`: độ trễ nếu dùng query tối ưu **không có cache**.
- `cO`: chi phí tài nguyên tại nguồn cho một query tối ưu.
- `cM`: chi phí nguồn cho một query trên MISS hiện tại.

Mô hình trung bình đơn giản:

```text
T_cache = h × tH + (1 - h) × tM

T_opt = tO

Origin calls/s với cache ≈ q × (1 - h)
Origin calls/s không cache ≈ q
```

Mô hình giả định một MISS gọi một query và không có retries, background refresh hoặc single-flight. Khi có nhiều tầng L1/L2, mỗi đường đi phải được tính riêng.

### 2.1. Ví dụ: cache 40% hit không cứu được truy vấn 100 ms

Giả sử số liệu **minh họa**:

```text
Truy vấn hiện tại không cache: 100 ms
Cache HIT total:              2 ms
Cache MISS total:             100 ms
Cache hit rate:               40%
Query sau khi tối ưu index:    12 ms
```

Khi thêm cache mà chưa tối ưu:

```text
T_cache = 0,40 × 2 + 0,60 × 100
        = 0,8 + 60
        = 60,8 ms
```

Nếu chỉ tối ưu query:

```text
T_opt = 12 ms
```

**12 ms so với 60,8 ms:** ở workload này, tối ưu query/index có tác động lớn hơn về latency trung bình. Nó cũng giảm chi phí cho các lượt đọc cold/miss — những lúc nguồn có thể dễ quá tải.

### 2.2. Điểm hòa vốn theo hit rate

Khi `tH < tO < tM`, muốn cache có trung bình thấp hơn query tối ưu:

```text
h × tH + (1-h) × tM < tO

h > (tM - tO) / (tM - tH)
```

Với số trên:

```text
h > (100 - 12) / (100 - 2)
h > 88 / 98
h > 89,8%
```

Cache phải đạt **hơn khoảng 89,8% hit** mới thắng 12 ms về *mean latency* theo mô hình đơn giản này. Nếu cache hit 90%:

```text
T_cache = 0,9 × 2 + 0,1 × 100
        = 11,8 ms
```

Chênh lệch với 12 ms rất nhỏ, trong khi cache còn memory, correctness, backend/network và cold-start costs.

**Cảnh báo:** đây không phải điểm hòa vốn kinh tế toàn diện. Độ trễ của query không phải tổng chi phí CPU/I/O; cache có thể bảo vệ connection pool tốt hơn hoặc tốn RAM/Redis hơn. Cần đo tất cả.

### 2.3. Đừng dùng mean để suy p95/p99

Nếu cache hit nhiều nhưng MISS rất chậm, p99 của API có thể bị chi phối bởi phần đuôi các MISS — không được tính p99 bằng cách lấy trung bình có trọng số p99 của hai đường.

Trong production, cần xem **latency distribution** của cả HIT, MISS và total request; so sánh p95/p99 trực tiếp. Một thiết kế có mean tốt hơn nhưng p99 xấu hơn có thể không đạt SLO.

## 3. Chẩn đoán trước: SQL chậm, query quá nhiều hay request bị chờ?

Một request 300 ms không chứng minh database thực thi SQL trong 300 ms.

Phân rã latency:

```text
HTTP request total
  = application waiting
  + connection-pool wait
  + network / JDBC overhead
  + database query execution
  + row transfer
  + ORM/entity hydration
  + application mapping/serialization
  + queueing/retries/locks
```

Ví dụ:

| Thành phần | Thời gian minh họa |
| --- | ---: |
| Chờ JDBC connection | 140 ms |
| SQL execution | 12 ms |
| Fetch 10.000 rows | 40 ms |
| Hibernate entity mapping | 55 ms |
| JSON serialization | 22 ms |
| Khác | 11 ms |
| **Tổng** | **280 ms** |

Nếu chỉ thêm SQL index để giảm execution từ 12 xuống 6 ms, request có thể vẫn khoảng 274 ms. Nếu connection pool chờ do nhiều query N+1, batching có thể giúp lớn hơn index riêng lẻ. Nếu JSON payload quá lớn, cache toàn response có thể cải thiện đường HIT nhưng tăng memory/network và che vấn đề page size.

### 3.1. Ba câu hỏi trước mọi thay đổi

1. **Chi phí nằm ở đâu?** PostgreSQL CPU/I/O, lock, connection wait, network, ORM hay serializer?
2. **Công việc bị lặp lại bao nhiêu?** Một query nóng lặp 10.000 lần/s hay 10.000 query riêng biệt mỗi query một lần?
3. **Kết quả được phép cũ bao lâu?** Có thể giữ 30 giây, 5 phút hay phải phản ánh giao dịch mới ngay?

Nếu không trả lời được, chưa đủ căn cứ chọn index hay cache.

### 3.2. Những bằng chứng cần thu

- Service tracing: request → repository method → SQL calls → serialize.
- Số lượng SQL statements cho một API request.
- SQL fingerprint và calls/s (không log raw PII/query params).
- Độ trễ SQL p50/p95/p99 và số hàng trả về.
- DB buffers/pages read/hit, sort spill và wait events.
- Connection pool wait/active/idle, lock wait và DB CPU.
- Cache hit/miss theo logical query class, không chỉ global hit rate.
- Tỷ lệ distinct query keys và reuse trên cùng cửa sổ.
- Tần suất UPDATE/DELETE/INSERT ảnh hưởng cache.
- Nhu cầu độ mới và invalidation lag.

## 4. Đọc execution plan: PostgreSQL EXPLAIN ANALYZE BUFFERS

Giả định bảng `products` có nhiều tenant:

```sql
CREATE TABLE products (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id      bigint NOT NULL,
    category_id    bigint NOT NULL,
    name           text NOT NULL,
    status         text NOT NULL,
    price_minor    bigint NOT NULL,
    created_at     timestamptz NOT NULL,
    updated_at     timestamptz NOT NULL
);
```

Truy vấn:

```sql
SELECT id, name, price_minor, created_at
FROM products
WHERE tenant_id = 42
  AND category_id = 9
  AND status = 'ACTIVE'
  AND price_minor BETWEEN 500000 AND 2000000
ORDER BY price_minor ASC, id ASC
LIMIT 30;
```

Để quan sát plan trên môi trường test hoặc production theo quy trình có kiểm soát:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, name, price_minor, created_at
FROM products
WHERE tenant_id = 42
  AND category_id = 9
  AND status = 'ACTIVE'
  AND price_minor BETWEEN 500000 AND 2000000
ORDER BY price_minor ASC, id ASC
LIMIT 30;
```

**`ANALYZE` thực sự thực thi câu SELECT** để đo; với INSERT/UPDATE/DELETE, `EXPLAIN ANALYZE` cũng có thể thực thi thay đổi dữ liệu. Không chạy tùy tiện trên workload nặng hoặc lệnh ghi ở production. Kết quả phụ thuộc data distribution, statistics, cache nóng/lạnh, instance, planner settings và concurrency.

### 4.1. Những trường cần đọc

| Trường/node | Gợi ý chẩn đoán |
| --- | --- |
| `Seq Scan` | Quét tuần tự bảng; có thể đúng nếu bảng nhỏ/chọn phần lớn |
| `Index Scan` | Dùng index nhưng có thể phải fetch heap rows |
| `Index Only Scan` | Có thể tránh nhiều heap fetch nếu visibility map cho phép |
| `Bitmap Index/Heap Scan` | Truy cập các row IDs theo bitmap; phù hợp một số selectivity |
| `Filter` | Điều kiện lọc có thể áp sau khi đọc nhiều rows |
| `Index Cond` | Điều kiện được dùng tại index access |
| `Rows Removed by Filter` | Đã đọc nhưng loại nhiều rows |
| `Sort`/`Incremental Sort` | Chi phí sắp xếp hoặc dữ liệu chưa sẵn thứ tự |
| `Sort Method: external merge` | Có thể spill sang disk; kiểm tra query/memory |
| `actual rows` và `loops` | Khối lượng thực tế và số lần lặp node |
| `Buffers: shared hit/read` | Số blocks từ shared buffers/disk reads, không phải số rows |
| `Planning Time`/`Execution Time` | Chi phí planner/executor tại database, không phải toàn HTTP |
| `cost=... rows=...` | Ước lượng planner theo thống kê, không phải milliseconds |

### 4.2. Ví dụ plan giả định cần phân tích

```text
Limit  (actual time=95.100..95.145 rows=30 loops=1)
  -> Sort  (actual time=95.098..95.112 rows=30 loops=1)
       Sort Key: price_minor, id
       Sort Method: top-N heapsort  Memory: 29kB
       -> Seq Scan on products
            (actual time=0.110..87.000 rows=45000 loops=1)
            Filter: (tenant_id = 42 AND category_id = 9
                     AND status = 'ACTIVE'
                     AND price_minor >= 500000
                     AND price_minor <= 2000000)
            Rows Removed by Filter: 2100000
            Buffers: shared hit=8000 read=12000
Execution Time: 95.270 ms
```

Đây là **plan dựng để minh họa**; không phải output bắt buộc của PostgreSQL cho DDL trên.

Có tín hiệu cần xem xét:

- Quét nhiều hàng để chọn 45.000 hàng phù hợp.
- Sort rồi lấy 30.
- Có I/O lớn.
- Có thể xây index theo filter/sort để truy cập phần cần thiết nhanh hơn.

Nhưng **không kết luận chỉ dựa một plan**. Xem tần suất, data distribution, statistics, tenant sizes, khác biệt query parameters và impact tới write load.

## 5. Khi sequential scan đúng, không cần thêm index

Một sai lầm là nhìn thấy `Seq Scan` rồi kết luận “thiếu index”.

Sequential scan có thể tối ưu khi:

- Bảng rất nhỏ và nằm gọn trong cache memory.
- Query trả một tỷ lệ rất lớn dữ liệu (selectivity thấp).
- Index access gây nhiều random heap fetch đắt hơn quét tuần tự.
- Table/index statistics cho thấy quét full table rẻ hơn.
- Một index tồn tại nhưng không giúp `ORDER BY` hoặc predicate cụ thể.
- Workload analytics thực sự cần đọc phần lớn bảng.

Ví dụ:

```sql
SELECT COUNT(*) FROM products WHERE status = 'ACTIVE';
```

Nếu 98% rows là ACTIVE, chỉ mục trên `status` có thể không giúp bao nhiêu. Dùng index trên cột ít phân biệt thường không phải giải pháp mặc định.

### 5.1. Phân biệt selectivity và cardinality

- **Selectivity**: tỷ lệ rows thỏa predicate.
- **Cardinality**: số distinct values của một cột hoặc số distinct query keys của workload, tùy ngữ cảnh.

Một cột `tenant_id` có thể có nhiều distinct values nhưng một tenant rất lớn. Một giá trị rất phổ biến khiến index trên tenant có thể ít lợi ích hơn đối với tenant đó.

**Đánh giá trên phân phối dữ liệu thật**, không chỉ số lượng dòng.

### 5.2. Planner estimates sai có thể là gốc vấn đề

Nếu plan ước lượng 10 rows nhưng thực tế 100.000 rows:

- Statistics có thể stale.
- Các cột có correlation mà statistics mặc định khó phản ánh.
- Skew theo tenant/partition/category.
- Prepared statement có generic plan khác custom plan.
- Join cardinality estimates sai.

Hướng kiểm tra có thể gồm `ANALYZE` khi phù hợp, extended statistics trên PostgreSQL, data distribution và query formulation. Không ép index hints/planner settings một cách máy móc.

## 6. Composite index: equality trước, sau đó range/order theo truy vấn

Với query ở phần 4, một index để thử:

```sql
CREATE INDEX CONCURRENTLY idx_products_active_tenant_category_price_id
ON products (tenant_id, category_id, price_minor, id)
WHERE status = 'ACTIVE';
```

**Giải thích:**

- `tenant_id`, `category_id`: equality predicates.
- `price_minor`: range predicate và thứ tự `ORDER BY`.
- `id`: tie-breaker cho thứ tự ổn định.
- `WHERE status = 'ACTIVE'`: partial index cho phần query thật sự dùng.

Trên dữ liệu phù hợp, planner có thể dùng index này để lấy các dòng theo thứ tự giá và `LIMIT 30` mà không sort một tập lớn. Đây là **giả thuyết phải đo bằng EXPLAIN**, không phải cam kết tuyệt đối.

### 6.1. Composite index không phải ghép các cột tùy ý

Một index `(tenant_id, category_id, price_minor, id)` thường hỗ trợ tốt những query có equality trên tenant/category và range/order trên price. Nhưng query chỉ lọc theo `category_id` mà thiếu tenant có thể không khai thác prefix theo cách tương tự.

Thứ tự cột cần dựa trên tập query chính:

- Equality predicates.
- Range predicates.
- ORDER BY + LIMIT.
- Join conditions.
- Khả năng reuse giữa query shapes.
- Workload skew và selectivity.

Đừng áp câu “luôn đặt cột selectivity cao nhất đầu tiên” như quy tắc tuyệt đối. Với nhiều equality columns và ORDER BY, thứ tự còn liên quan reuse, ordering và planner.

### 6.2. Partial index có điều kiện

`WHERE status='ACTIVE'` làm index nhỏ nếu ACTIVE chỉ là một phần nhỏ của bảng. Nhưng PostgreSQL planner phải chứng minh query predicate phù hợp với partial index predicate.

Ví dụ câu query chuẩn chứa `status='ACTIVE'` có thể hợp, nhưng statement được parameterize thành `status=$1` có thể khiến generic plan **không chứng minh được** predicate tại plan time, nên không dùng partial index ở một số trường hợp.

**Kiểm tra kế hoạch truy vấn dưới dạng ứng dụng thực thi**, không chỉ SQL copy từ console với literal.

### 6.3. Không thêm index cho mỗi filter combination

Nếu endpoint có 12 filters và ba sort modes, tạo một index riêng cho mọi tổ hợp có thể gây:

- Dung lượng index rất lớn.
- INSERT/UPDATE/DELETE chậm hơn.
- Write-ahead log (WAL) tăng.
- Vacuum/maintenance nặng.
- Planning overhead.
- Khó vận hành migration/rollback.

Hãy phân nhóm **query shapes nóng**, thiết kế một vài index có tác dụng tốt nhất và xác nhận qua đo đạc.

## 7. Covering index và index-only scan: khi nào hữu ích?

Một query cần `id, name, price_minor, created_at`. Index trước có keys cho tenant/category/price/id nhưng không có `name` và `created_at`.

PostgreSQL hỗ trợ `INCLUDE` non-key columns:

```sql
CREATE INDEX CONCURRENTLY idx_products_active_cover
ON products (tenant_id, category_id, price_minor, id)
INCLUDE (name, created_at)
WHERE status = 'ACTIVE';
```

Nếu đủ thông tin từ index và visibility map phù hợp, PostgreSQL có thể dùng **Index Only Scan**, giảm heap fetch.

### 7.1. Vì sao không INCLUDE mọi column?

- Index size tăng.
- Mỗi cập nhật cột INCLUDE có thể tăng maintenance cost.
- Pages giữ nhiều bytes hơn, cache locality có thể xấu đi.
- Index tuple size có giới hạn; large varlena fields có thể gây lỗi/inefficiency.
- Khi table pages chưa all-visible do writes/VACUUM, index-only scan vẫn có heap fetches.

**Covering index chỉ đáng nếu giảm read cost hơn chi phí storage/write và có workload ổn định.**

### 7.2. Không tạo cả hai index giống nhau vô ích

Nếu chọn covering index rồi vẫn giữ index không-cover gần trùng, cần xem usage của cả hai. Mục tiêu là **tối ưu danh mục index toàn bảng**, không thêm nhiều index mà không bao giờ loại bỏ index dư.

Việc drop index cũ có thể ảnh hưởng query khác; kiểm tra `pg_stat_user_indexes`, plans, unique/constraint needs, migration và canary trước.

## 8. Đổi predicate để index có thể được sử dụng

Một query có index nhưng dùng function trên cột trong WHERE có thể khó dùng index B-tree thông thường.

### 8.1. Ví dụ timestamp

Dễ gây quét nhiều rows:

```sql
SELECT id
FROM orders
WHERE tenant_id = 42
  AND DATE(created_at) = DATE '2026-12-05';
```

Một cách khác là range theo mốc thời gian được chuyển đúng timezone:

```sql
SELECT id
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-05 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-12-06 00:00:00+07';
```

Với index phù hợp:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_created_id
ON orders (tenant_id, created_at, id);
```

Nếu nghiệp vụ xử lý “ngày tại TP.HCM”, cần chuyển calendar day sang **khoảng thời gian đúng theo timezone** trong app. Không dùng cộng cứng 24 giờ cho mọi timezone có daylight saving khi tính ngày địa phương; ví dụ trên chỉ minh họa một ngày ở UTC+07.

### 8.2. Search theo LOWER(name)

```sql
SELECT id FROM products
WHERE lower(name) = 'keyboard';
```

Một B-tree index thường trên `name` không mặc nhiên tối ưu biểu thức `lower(name)`. Có thể:

- Dùng expression index `ON products (lower(name))` nếu query equality này thực sự nóng.
- Sử dụng kiểu/collation và normalization theo yêu cầu case-insensitive.
- Với substring search `LIKE '%keyboard%'`, cân nhắc trigram/GIN phù hợp thay vì kỳ vọng B-tree giải quyết mọi pattern.

Index chuyên biệt cũng tốn storage/write và có yêu cầu locale/collation. Luôn benchmark và xem tính đúng đắn của text matching.

### 8.3. Tránh ép kiểu mơ hồ

Một mismatch kiểu dữ liệu, function cast hoặc implicit conversion có thể làm lựa chọn index/planner kém như kỳ vọng tùy DB. Dùng prepared parameters đúng SQL types; không nối raw string literals từ request để chữa performance, vì làm tăng SQL injection risk.

## 9. JOIN: chỉ mục đúng nhưng số lần lặp mới là nút thắt

Ví dụ API đơn hàng đọc orders + order_items:

```sql
SELECT o.id, o.created_at, i.product_id, i.quantity
FROM orders o
JOIN order_items i ON i.order_id = o.id
WHERE o.tenant_id = 42
  AND o.created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY o.created_at DESC, o.id DESC
LIMIT 100;
```

Nếu `orders` có 100 items mỗi order, `LIMIT 100` có thể giới hạn **joined rows**, không phải 100 orders. Query vừa có semantics đáng xem lại vừa có thể tạo nhiều intermediate rows. Không sửa bằng cache trước khi xác định output đúng.

### 9.1. Phân trang root records trước, fetch children sau

Một cách thiết kế:

1. Lấy **100 order IDs** theo order sort.
2. Batch query order items của 100 IDs.
3. Assemble immutable DTO ở application.
4. Nếu cần snapshot consistency, bọc bằng transaction isolation phù hợp.

```sql
SELECT id, created_at
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
ORDER BY created_at DESC, id DESC
LIMIT 100;

SELECT order_id, product_id, quantity
FROM order_items
WHERE order_id IN (/* IDs từ bước 1, bind an toàn */);
```

Index để thử:

```sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_created_id
ON orders (tenant_id, created_at DESC, id DESC);

CREATE INDEX CONCURRENTLY idx_order_items_order_id
ON order_items (order_id);
```

Query plan và result cardinality phải được kiểm tra. Một query join tốt vẫn có thể nhanh hơn hai queries khi network/transaction overhead lớn; **không luôn tách JOIN**.

### 9.2. `loops` trong EXPLAIN có thể hé lộ repeated work

Nếu một nested loop inner scan chạy 50.000 lần, xem estimate, join predicates, indexes và cardinality. Nhưng nested loop cũng rất tốt cho outer nhỏ và indexed inner lookup — vấn đề không phải tên node mà là **thời gian và số tuples/blocks được xử lý**.

## 10. N+1 trong Spring Data JPA: sửa ở data-access boundary

Một API lấy 100 products rồi gọi từng `product.getCategory()` có thể phát sinh:

```text
1 SQL để đọc 100 products
100 SQL để đọc category của từng product
------------------------------------------
101 SQL statements cho một request
```

Nếu thêm `@Cacheable` bao service:

- Cache HIT che được 101 SQL calls.
- Cache MISS/cold pod/eviction vẫn tạo 101 calls.
- Nếu key cardinality cao, nhiều requests vẫn miss.
- Cache value mutable entity có thể gây vấn đề khác.

### 10.1. Các hướng sửa

- Dùng DTO projection lấy đúng fields.
- `JOIN FETCH` / entity graph khi cardinality phù hợp.
- Batch fetching với cấu hình Hibernate thích hợp.
- Một hoặc vài queries tập hợp theo IDs.
- Tránh fetch multiple large collections thành Cartesian explosion.
- Đo số SQL statements thực hiện cho mỗi request.

Ví dụ projection query:

```java
public record ProductRow(
        Long id,
        String name,
        String categoryName,
        long priceMinor
) {}
```

```java
@Query("""
    select new com.example.catalog.ProductRow(
        p.id, p.name, c.name, p.priceMinor)
    from Product p
    join p.category c
    where p.tenantId = :tenantId
      and p.status = 'ACTIVE'
    order by p.priceMinor asc, p.id asc
    """)
List<ProductRow> findVisibleRows(
        @Param("tenantId") Long tenantId,
        Pageable pageable);
```

Đây là ví dụ về JPQL projection; đường class, entity fields và Spring Data bindings phải phù hợp project. Với `Pageable`/sort, kiểm tra giới hạn và thứ tự cuối cùng do framework áp dụng, tránh chồng hai ORDER BY không mong muốn.

### 10.2. Khi projection lợi hơn cache

Nếu API chỉ cần 4 columns nhưng repository load toàn bộ entity graph 150 fields, một DTO projection có thể giảm:

- DB network bytes.
- ORM hydration/dirty tracking.
- Heap allocations và GC.
- Cache payload nếu vẫn cần cache sau đó.
- Latency cold path.

**Đừng xây một cache lớn cho dữ liệu mà service không cần đọc.**

## 11. Pagination: OFFSET sâu làm query khó chịu dù có cache

Truy vấn phổ biến:

```sql
SELECT id, price_minor
FROM products
WHERE tenant_id = 42 AND status = 'ACTIVE'
ORDER BY price_minor ASC, id ASC
LIMIT 30 OFFSET 30000;
```

Ngay cả khi index hỗ trợ ORDER BY, DB thường phải đi qua các rows trước offset. Với trang rất sâu, chi phí tăng theo lượng rows cần bỏ qua.

### 11.1. Keyset pagination

Nếu client giữ cặp key của item cuối trang trước, có thể:

```sql
SELECT id, price_minor
FROM products
WHERE tenant_id = 42 AND status = 'ACTIVE'
  AND (price_minor, id) > (1090000, 123456)
ORDER BY price_minor ASC, id ASC
LIMIT 30;
```

Cần index phù hợp:

```sql
CREATE INDEX CONCURRENTLY idx_products_tenant_active_price_id
ON products (tenant_id, price_minor ASC, id ASC)
WHERE status = 'ACTIVE';
```

**Điều kiện:** sort có thứ tự xác định; cursor chứa đủ sort/tie-breaker; authorization/tenant vẫn ở WHERE và validation. Khi sort DESC/nulls/multiple fields, predicate keyset phải được thiết kế tương ứng. Không dùng một cursor dựa trên version cũ nếu domain yêu cầu snapshot nhất quán qua nhiều trang.

### 11.2. Offset vs keyset khi nào?

| Workload | Cân nhắc |
| --- | --- |
| UI cần nhảy thẳng page 42 | OFFSET có semantics trực tiếp, nhưng trang sâu đắt |
| Infinite scroll/feed | Keyset thường phù hợp hơn |
| Sort có tie-breaker duy nhất | Thuận lợi cho keyset |
| Search ranking thay đổi liên tục | Cần index snapshot/cursor semantics |
| Small table/page nông | OFFSET có thể đủ tốt, không cần phức tạp |
| Arbitrary filter với một lần truy cập | Tối ưu index/keyset, cache query dễ ít reuse |

**Cache một triệu page sâu không làm pagination algorithm tốt hơn**, chỉ giữ các kết quả cũ trong RAM/Redis.

## 12. Query-result cache có cardinality rất khác entity cache

Entity cache:

```text
productById[t1:SKU-123]
productById[t1:SKU-456]
```

Query cache:

```text
search[t1;category=A;brand=B;minPrice=...;sort=...;page=...]
search[t1;category=A;brand=B;minPrice=...;sort=...;page=...]
...
```

Tổ hợp filter/sort/page/locale/currency/visibility có thể tạo **rất nhiều keys**, trong đó đa số chỉ được hỏi một lần.

### 12.1. Đo reuse thay vì chỉ đo hit rate tổng

Cần biết:

- Distinct query keys trong 5/15/60 phút.
- Số requests trên mỗi key (phân phối).
- Phần trăm keys chỉ được hỏi một lần.
- Top hot query classes và share of traffic.
- Result size theo percentile.
- Thời gian query nguồn cho hot vs long-tail queries.
- Churn do schema/index revision/tenant-scope.

Ví dụ số liệu giả định:

```text
100.000 query requests / 10 phút
90.000 distinct canonical keys
85.000 keys xuất hiện đúng 1 lần
Query-result cache TTL = 2 phút
```

Nếu các keys hầu như không lặp trong TTL, cache phải **serialize, write và giữ một lượng lớn results** nhưng tránh rất ít source calls. Tối ưu plan/index giúp **mọi truy vấn**.

### 12.2. Canonicalization vẫn cần cho phép đo đúng

Hai URLs khác thứ tự query params có thể đại diện cùng một query. Nếu đo distinct raw URLs, bạn có thể **thổi phồng cardinality**, dẫn tới kết luận sai.

Canonical query key phải chứa:

- Tenant/visibility scope khi ảnh hưởng result.
- Filter types/normalized values.
- Sort fields và thứ tự ưu tiên.
- Page/size/cursor.
- Locale/currency nếu đổi payload.
- Query schema/index revision.
- Default values được chuẩn hóa.

Nhưng không cache user-personalized queries ở shared Redis chỉ bằng key thiếu permission scope.

## 13. Cache không giải quyết bài toán tính mới miễn phí

Một truy vấn search trả:

```text
category=keyboard, priceMinor<=1000000, sort=price_asc
```

Ở T0, SKU-123 giá 900.000 và nằm trong kết quả. Ở T1, database commit giá mới 1.200.000.

Nếu query-result cache còn giữ IDs cũ:

- Dù identity cache của SKU-123 đã cập nhật, **membership vẫn sai**.
- Total count, facets, ranking và pagination có thể sai.
- Query cache theo IDs không tự sửa filter.
- Query cache full snapshot còn giữ cả giá cũ.

### 13.1. Invalidation của query cache phức tạp hơn by-ID

Một UPDATE có thể ảnh hưởng:

- Tất cả price bands mà product ra/vào.
- Categories cũ/mới.
- Sort theo price/availability.
- Facet counts và page boundaries.
- Search index revision.
- Personalized visibility scope.

Nếu mỗi UPDATE phải quét hàng triệu query keys, chi phí invalidation có thể vượt lợi ích cache. Đây là **tín hiệu mạnh để tối ưu trực tiếp SQL/index rồi giảm query-result caching**, hoặc dùng query generation TTL bảo thủ.

### 13.2. TTL không luôn đủ

Nếu nghiệp vụ chấp nhận stale 30 giây, TTL ngắn có thể ổn. Nếu thay đổi giá/permission phải thấy ngay ở request tiếp theo, cache query cần:

- After-commit event/version tracking.
- Correct cache scope and revision.
- Conditional publish để chống stale refill.
- Invalidation propagation tới Caffeine L1/Redis L2.
- Read barrier/revalidation nếu yêu cầu mạnh.

**Không bao giờ chọn cache chỉ vì p50 giảm mà bỏ qua freshness/authorization SLA.**

### 13.3. Nếu thêm cache query, phải phân biệt sourceVersion và indexRevision

Một cache result có thể chứa metadata minh họa:

```json
{
  "querySchemaVersion": 5,
  "indexRevision": 18,
  "generatedAt": "2026-12-05T03:00:00Z",
  "validUntil": "2026-12-05T03:00:30Z",
  "ids": ["SKU-123", "SKU-456"],
  "total": 87
}
```

`indexRevision` hoặc `queryGeneration` đại diện cho **thế hệ membership/order/count** mà query được xây dựng; `sourceVersion` của một sản phẩm chỉ đại diện cho **phiên bản của chính sản phẩm đó**. Một Product đã lên v42 không chứng minh danh sách lọc/ranking ở index revision 18 còn đúng. Nếu có nhiều nguồn dữ liệu, một entity version không thay được revision của toàn aggregate.

Nếu domain event làm tăng generation r18 → r19, loader đã bắt đầu ở r18 **chỉ được publish vào key r18**, không chuyển result cũ sang key r19 vì đã nhận thấy counter mới. Cần kiểm soát generation control state không reset lùi khi Redis eviction/restart; nếu trạng thái không chắc chắn, bypass/rebuild từ nguồn đáng tin theo hợp đồng. Những yêu cầu này tạo **chi phí correctness riêng** cho query cache — một lý do quan trọng để ưu tiên query/index optimization khi hit rate thấp.


## 14. Khi tối ưu index có lợi hơn thêm cache

Những dấu hiệu thực dụng:

1. **Plan đọc rất nhiều rows** cho output nhỏ và có predicate/order ổn định.
2. **Chỉ mục phù hợp còn thiếu**, đã có index nhưng thứ tự cột không phục vụ query, hoặc statistics sai.
3. **Query có N+1** hoặc join/fetch quá nhiều columns, tạo nhiều round trips trên mọi MISS.
4. **Offset rất sâu** và users duyệt nhiều pages khác nhau.
5. **Filter biến thiên mạnh**, cache key ít được tái sử dụng.
6. **Tính mới nghiêm ngặt**: data đổi thường và phải phản ánh ngay.
7. **Data nhạy cảm/cá nhân hóa**, khó định nghĩa shared cache key.
8. **Cold traffic đáng kể** khi deploy/autoscale; cần miss path nhanh.
9. **Cache memory/payload lớn**, hoặc serialization/network RTT gần bằng query tối ưu.
10. **Origin query có thể giảm mạnh** bằng một index/projection/batching đã được thử nghiệm.

Đây là **giả thuyết cần đo**, không phải quy tắc rằng lúc nào cũng ưu tiên index. Một index mới trên bảng update rất nhiều có thể gây write regression lớn; một cache query aggregate rất nóng có thể vẫn là lựa chọn tốt.

### 14.1. Tín hiệu “query là gốc vấn đề” từ tracing

```text
API p95: 420ms
DB query p95: 350ms
Plan: Seq Scan millions rows + Sort
Result: LIMIT 20
Cache key hit estimate: 12%
```

**Hướng thử trước:** index/filter/plan/projection. Caching 12% requests có thể chưa đáng với complexity mới.

### 14.2. Tín hiệu “không phải SQL execution”

```text
API p95: 420ms
DB query execution: 8ms
Connection pool wait: 260ms
JSON response: 4MB
```

Hướng thử có thể là:

- Giảm số concurrent queries/N+1.
- Connection pool/DB capacity với bằng chứng.
- Giảm response size/page.
- Backpressure hoặc queueing.
- Cache read-hot có thể giảm source calls nhưng không thay sửa pool saturation.

**Đừng thêm index khi execution đã 8 ms mà phần lớn trễ do chờ connection.**

## 15. Khi cache tốt hơn hoặc bổ sung cho query optimization

Cache vẫn rất giá trị nếu:

- Query đã có plan tốt nhưng kết quả tốn CPU/aggregation và **được đọc lặp lại nhiều**.
- Read QPS cao khiến database chạm CPU/I/O/connection capacity dù query từng lần khá nhanh.
- Kết quả có **logical key ít biến động**, reuse cao.
- TTL/freshness được chấp nhận và invalidation đơn giản.
- Có nhiều tầng người dùng cùng đọc tài nguyên public/tenant-scoped.
- Origin là API bên ngoài có rate limits/cost, không thể tự cải thiện index của họ.
- Có thể dùng Caffeine L1 để tránh Redis RTT ở hot path mà vẫn kiểm soát version.
- Cần bảo vệ origin khi một số sự kiện load tăng, kèm single-flight/rate limits.

### 15.1. Ví dụ query đã tối ưu nhưng nguồn vẫn nóng

```text
Query plan: Index Scan, 3 ms
Read traffic: 40.000 QPS
Same 50 keys chiếm 80% requests
Update mỗi 5 phút
Freshness budget: 30 giây
```

Ở đây thêm cache L1/L2 có thể giảm đáng kể DB calls, nếu:

- Định nghĩa cache key/scope đúng.
- Invalidation/TTL trong 30 giây.
- Không skip authentication/authorization bắt buộc.
- Có cold miss/stampede protection và metrics.

**Thực tế tốt nhất đôi khi là cả hai:** query được tối ưu ở MISS và cache cho hot reuse.

### 15.2. Một sơ đồ quyết định có điều kiện

```mermaid
flowchart TD
    A[Endpoint đọc chậm hoặc DB quá tải] --> B[Đo request/SQL/plan/index/reuse]
    B --> C{Có bottleneck SQL/ORM có thể sửa?}
    C -->|Có| D[Tối ưu query/index/projection/N+1]
    C -->|Không| E[Xem workload reuse]
    D --> F[Đo lại cost và p95/p99]
    F --> E
    E --> G{Keys nóng? Reuse cao trong freshness window?}
    G -->|Không| H[Không cache toàn bộ query; tối ưu miss path/admission]
    G -->|Có| I{Tính mới/scope/invalidation kiểm soát được?}
    I -->|Không| J[Version/revalidation hoặc trực tiếp query nguồn]
    I -->|Có| K[Thử cache giới hạn với SLO/metrics]
    H --> L[So sánh tổng tài nguyên và correctness]
    J --> L
    K --> L
```

## 16. Chỉ mục có chi phí: read faster không phải hệ thống luôn rẻ hơn

Một index không chỉ tiêu thụ disk.

| Chi phí | Tác động |
| --- | --- |
| Storage | Index pages, backup, replication |
| INSERT | Cập nhật thêm index entry |
| UPDATE | Nếu cột được index thay đổi, bảo trì index/WAL và có thể giảm khả năng HOT update |
| DELETE | Index maintenance, dead tuples/bloat đến khi được dọn |
| WAL/replication | Tăng log traffic và replication lag |
| Vacuum/autovacuum | Tốn I/O/CPU maintenance |
| Memory/cache | Buffer cache dành cho index thay vì dữ liệu khác |
| Planner | Nhiều candidate paths hơn, có thể tăng planning work |
| Migration | Build index trên bảng lớn tiêu tốn tài nguyên; rollback cần kế hoạch |
| Query khác | Planner có thể đổi plan ngoài dự tính |

### 16.1. CREATE INDEX CONCURRENTLY không “free”

Trong PostgreSQL, `CREATE INDEX CONCURRENTLY` cho phép một số write hoạt động tiếp thay vì lock bảng theo cách build index thường, nhưng:

- Có thể chạy lâu và tiêu thụ CPU/I/O lớn.
- Có thể gặp thất bại và để lại invalid index cần xử lý.
- Có ràng buộc transaction (không chạy bên trong transaction block thường).
- Không đảm bảo zero impact lên p99/replication.
- Cần lên lịch, monitor progress, có rollback plan.

Với framework migration chạy mỗi migration trong transaction mặc định, phải cấu hình chạy non-transactional theo công cụ trước khi dùng `CONCURRENTLY`.

### 16.2. Chọn giữa index mới và cache mới cũng là lựa chọn vận hành

Caffeine/Redis thêm:

- RAM/GC hoặc Redis memory/network/cluster.
- TTL/invalidation events.
- Cold-start load và stampede.
- Data leakage/stale risk.
- Serialization/schema/version migration.
- Metrics, alerts và runbooks.

Index thêm write/storage/maintenance cost. Nên so sánh **tổng chi phí**, không hỏi “bên nào không tốn chi phí”.

## 17. Ví dụ A: tối ưu query/index thắng cache kết quả

Giả sử bảng `products` có 4 triệu rows, 1.000 tenants. Endpoint:

```sql
SELECT id, name, price_minor
FROM products
WHERE tenant_id = 42
  AND category_id = 9
  AND status = 'ACTIVE'
ORDER BY price_minor ASC, id ASC
LIMIT 20;
```

Đo trước (số giả lập):

```text
p50 query:    78 ms
p95 query:   142 ms
shared buffers read nhiều
result: 20 rows
QPS: 600
distinct canonical query keys / phút: 550
cache hit dự kiến trong TTL 30s: ~8%
```

Ứng viên index:

```sql
CREATE INDEX CONCURRENTLY idx_products_active_tenant_cat_price_id
ON products (tenant_id, category_id, price_minor, id)
WHERE status = 'ACTIVE';
```

Đo sau, ở cùng workload (giả lập):

```text
p50 query:      7 ms
p95 query:     14 ms
Shared reads giảm rõ
Rows returned: 20
Write p95 tăng không đáng kể theo test
```

**Kết luận ở dữ liệu giả lập:** tối ưu query/index đem lại cải thiện sâu cho **toàn bộ read path**, kể cả query lần đầu. Cache dự kiến ~8% hit, phải mang thêm invalidation khi giá/category thay đổi. Chưa nên thêm cache query page cho tất cả tổ hợp filter.

Nếu sau này có top 10 queries đặc biệt nóng, có thể cache **chỉ hot query class**, không phải toàn arbitrary search.

### 17.1. Kiểm chứng không chỉ bằng một literal tenant

Đo nhiều tenant sizes, category densities, price distributions và LIMIT sizes. Planner có thể dùng plan khác với tenant có nhiều rows hoặc khi prepared statement dùng generic plan. Một index tối ưu cho tenant 42 không chắc tối ưu cho mọi tenant.

## 18. Ví dụ B: query đã tối ưu, cache giúp giảm nguồn

Một API public đọc top sellers:

```sql
SELECT product_id, SUM(quantity) AS units
FROM order_items
WHERE purchased_at >= NOW() - INTERVAL '24 hours'
GROUP BY product_id
ORDER BY units DESC, product_id ASC
LIMIT 20;
```

Chỉ mục trên thời gian có thể giúp lọc range, nhưng aggregate trên lượng lớn order_items vẫn tốn CPU/I/O. Nếu được gọi 2.000 requests/s với kết quả cần cập nhật mỗi 30 giây, chạy aggregation cho mọi request có thể không kinh tế.

**Hai hướng đáng thử:**

1. **Pre-aggregation/materialized read model** cập nhật theo event/interval: chi phí tính toán chuyển sang batch/incremental pipeline.
2. **Query-result cache** cho top sellers theo window, TTL/revision phù hợp và refresh có kiểm soát.

Không tự động chọn Redis chỉ vì có aggregation: nếu pre-aggregate thành bảng nhỏ, mỗi request đọc 20 rows với index có thể rất nhanh, lại có tính đúng đắn dễ kiểm soát hơn query cache phức tạp.

### 18.1. Vì sao query có NOW() cần chú ý?

Query chứa `NOW()` phụ thuộc thời gian. Nếu key chỉ là `topSellers24h`, result đang tương ứng window trượt. Điều đó hợp lý **chỉ khi** TTL/window policy thừa nhận giá trị sẽ cũ trong khoảng cho phép.

Nếu cần window cố định theo phút/giờ, đưa bucket/period vào key hoặc dùng version của materialized view. Không dùng `@Cacheable` không TTL cho một query time-dependent rồi hy vọng dữ liệu tự đổi.

## 19. Ví dụ C: cache làm vấn đề tệ hơn

Một endpoint cho phép tìm kiếm theo từ khóa tùy ý và 7 filters:

```text
GET /search?q=<free text>
  &tenant=...
  &brand=...
  &minPrice=...
  &maxPrice=...
  &sort=...
  &page=...
  &size=...
```

Dữ liệu quan sát giả lập:

```text
100.000 requests/10m
92.000 unique canonical keys
Hit trong 30s: 3%
p50 SQL nguồn: 15 ms
Redis GET+decode: 2 ms
Redis SET+encode: 4 ms
P95 response payload: 200 KiB
```

Nếu cache tất cả:

- 97% requests vẫn phải chạy SQL.
- Mỗi MISS còn thêm cache lookup và write.
- Nhiều payload khó tái sử dụng gây network/memory pressure.
- Eviction đẩy hot keys khác ra.
- Query results nhanh chóng stale khi source/index thay đổi.

Một phương án có thể tốt hơn:

- Tối ưu search engine/query/filter và response payload.
- Cache **chỉ popular predefined facets/queries** với admission threshold.
- Không cache pages rất sâu hoặc result quá lớn.
- Đo origin query cost trước và sau.
- Dùng rate limits/chống abuse với arbitrary queries.
- Với index lag, xác định consistency contract rõ.

**Cache miss path có thể chậm hơn không cache** nếu cache lookup/serialization/write có chi phí đáng kể, đặc biệt khi hit hiếm.

## 20. Spring Data JPA và Spring Cache: đặt đúng ranh giới

Một kiến trúc hợp lý:

```text
REST controller
  -> Authorization / QueryUseCase (luôn thực thi)
  -> CachedCatalogReader (đọc kết quả tái sử dụng)
       -> OptimizedCatalogRepository
            -> PostgreSQL với index/plan tốt
```

### 20.1. Query service tối ưu chưa cache

```java
public record ProductCard(
        long id,
        String name,
        long priceMinor
) {}

public record ProductFilter(
        long tenantId,
        long categoryId,
        long minPriceMinor,
        long maxPriceMinor,
        String sort,
        int pageSize
) {}
```

```java
@Service
public class CatalogReader {
    private final CatalogRepository repository;

    public CatalogReader(CatalogRepository repository) {
        this.repository = repository;
    }

    public List<ProductCard> list(ProductFilter filter) {
        validateFilter(filter);
        return repository.findCards(filter);
    }
}
```

Ví dụ minh họa: `validateFilter` và `findCards` phải được cung cấp bởi ứng dụng. Filter phải có giới hạn `pageSize`, range hợp lệ và sort trong allowlist; không nối ORDER BY từ raw user input.

### 20.2. Thêm cache chỉ khi workload chứng minh reuse

```java
@Service
public class CachedCatalogReader {
    private final CatalogReader origin;

    public CachedCatalogReader(CatalogReader origin) {
        this.origin = origin;
    }

    @Cacheable(
        cacheNames = "popularCatalogQuery",
        keyGenerator = "catalogQueryKeyGenerator",
        condition = "#p0.pageSize() <= 30",
        unless = "#result == null"
    )
    public List<ProductCard> popularList(ProductFilter filter) {
        return origin.list(filter);
    }
}
```

**Quan trọng:** điều kiện `pageSize<=30` chỉ minh họa một điều kiện **giới hạn kích thước**, không chứng minh query “popular”. Nếu cần admission thực sự dựa trên tần suất truy cập, nên có adapter/strategy riêng đo reuse, không gọi mọi page nhỏ là hot.

### 20.3. Authorization phải nằm ngoài @Cacheable

```text
GET /tenant/t1/search
 -> authorize(caller,t1)           <- phải chạy mỗi request
 -> parse/validate canonical query
 -> CachedCatalogReader.popularList(...)  <- HIT có thể skip method
 -> per-request projection/response
```

Không đặt kiểm tra quyền quan trọng trong thân method `@Cacheable` nếu cache hit có thể skip. Cache key phải bao gồm tenant/visibility/locale/currency khi chúng ảnh hưởng result. Nếu result tùy user, cache shared chỉ an toàn khi scope/permission identity đúng hoặc đã tách phần riêng.

### 20.4. @Cacheable không sửa SQL

Ngay khi thêm annotation:

- DB query trên MISS vẫn chạy theo plan cũ.
- Cache cold lúc deployment vẫn tạo load.
- Source timeout/lock chậm vẫn có thể ảnh hưởng waiter.
- Transaction/consistency không tự cải thiện.
- Query filter có cardinality cao vẫn có ít HIT.

Tối ưu repository trước hoặc song song thường có lợi cho cả cache MISS.

## 21. Caffeine L1, Redis L2 và query cache nhiều tầng

```mermaid
flowchart TD
    A[Request đã xác thực và canonical query] --> B{Caffeine L1 fresh HIT?}
    B -->|Có| C[Trả query DTO]
    B -->|Không| D{Redis L2 fresh HIT?}
    D -->|Có| E[Populate L1 với remaining freshness]
    E --> C
    D -->|Không| F[Single-flight + origin limiter]
    F --> G[Optimized SQL/Index]
    G --> H[Versioned conditional publish]
    H --> C
```

Đây là kiến trúc **cache thật sự nhiều tầng**. `CompositeCacheManager` của Spring chủ yếu chọn một `CacheManager` trả `Cache` theo tên; nó **không tự thực hiện read-through L1 miss→L2→database cho từng key**.

### 21.1. Cache làm tăng áp lực bộ nhớ

Caffeine giữ dữ liệu trong từng JVM; 10 pod có thể giữ 10 bản sao hot set. Redis giữ bản chia sẻ nhưng có network/serialization costs.

Nếu một query result 1 MiB được cache theo 5.000 keys:

```text
Payload = 5.000 MiB ≈ 4,88 GiB
```

Chưa tính key, metadata, duplicate copies, allocator và serialization. Không nên dùng `maximumSize=5000` mà không đo **average/p95 value bytes**; cân nhắc maximumWeight, payload limits và admission.

### 21.2. TTL nhiều tầng và source deadline

```text
T0    Redis L2 lưu query r18, deadline T0 + 30s
T+25  Pod A nạp query r18 vào Caffeine
```

Nếu Caffeine cấp full 30 giây mới, nó có thể trả r18 đến T+55, vượt hard deadline T+30.

Quy tắc:

```text
remainingTtl = max(0, sourceValidUntil - now)
l1Ttl        = min(l1ConfiguredTtl, remainingTtl)
```

Với Spring annotation đơn giản không hỗ trợ TTL per-entry, cân nhắc Caffeine `Expiry`/cache adapter và kiểm tra hard deadline trước khi trả HIT. **TTL sau khi được copy không được kéo dài tuổi hợp lệ của snapshot nguồn.**

### 21.3. Invalidation có nhiều phạm vi

- `@CacheEvict` trên Caffeine Pod A không tự evict Caffeine Pod B.
- Redis `DEL` không tự clear mọi L1.
- Một query generation r19 cần được thấy trong cả read path và publication path.
- SourceVersion của một entity không tự đại diện toàn query membership/order/index revision.
- Domain event trễ/mất cần TTL fallback hoặc durable outbox/reconciliation nếu SLA yêu cầu.

Thêm cache có thể đem lại một hệ thống phân tán khó hơn nhiều so với một SQL query đã được tối ưu.

## 22. Cache stampede: query tối ưu giảm mức độ rủi ro

Khi một hot key bị invalidated:

```text
500 request đồng thời -> cùng query result chưa có cache
```

Nếu query nguồn 200 ms và mỗi request tạo query riêng, database dễ nhận burst. Nếu tối ưu query xuống 10 ms, **mỗi lần MISS rẻ hơn**, nhưng 500 query đồng thời vẫn có thể làm DB quá tải.

Bổ sung:

- `@Cacheable(sync=true)` có thể gộp cùng-key loader trong một JVM khi provider hỗ trợ; không phải distributed single-flight.
- Origin concurrency limit và rate limit.
- Bounded queue, timeouts, cancellation/backpressure.
- Per-key coalescing khi nhiều callers cùng query.
- TTL jitter trong freshness budget.
- Refresh có kiểm soát và prewarm hot queries.
- Redis timeout phân loại ERROR, không giả như MISS.

### 22.1. Single-flight không giảm những keys khác nhau

Nếu 10.000 query filters riêng biệt cùng tới, per-key single-flight hầu như không giúp. **Tối ưu SQL/index và giới hạn global concurrency** là bảo vệ thực sự ở workload high-cardinality.

### 22.2. Giảm chậm trên MISS là resilience improvement

Trong outage hoặc failover Redis, cache có thể bị bypass. Một database query được tối ưu tốt giúp hệ thống không “rơi từ 2 ms HIT xuống 3 giây MISS” khi cache bất khả dụng.

Đây là lý do **tối ưu miss path ngay cả khi đã có cache**.

## 23. A/B benchmark công bằng giữa index và cache

Một benchmark công bằng cần so trên **cùng workload, cùng dữ liệu và cùng correctness contract**.

### 23.1. Bốn cấu hình thử nghiệm

| Cấu hình | Query/Index | Cache |
| --- | --- | --- |
| A — Baseline | Hiện tại | Không |
| B — Index/Query | Đã tối ưu | Không |
| C — Cache-only | Hiện tại | Có |
| D — Combined | Đã tối ưu | Có |

Trong các môi trường hợp lệ, so:

- Same query key distribution/hot-tail.
- Same source data, size, cardinality và tenant skew.
- Read/write ratio thực tế.
- Cold start vs steady state.
- Version/invalidation behavior.
- Client concurrency/rate/arrival pattern.
- Failover/Redis timeout scenarios.
- Resource budgets và deployment topology.

Không so A khi database hoàn toàn lạnh với C lúc mọi buffer/cache đều nóng rồi kết luận cache thắng. Cần phân biệt effects của PostgreSQL buffer cache, OS page cache và application cache.

### 23.2. Phân biệt p50/p95/p99 theo từng tầng

Đo:

```text
API total latency
App processing latency
DB execution latency
DB connection pool wait
Caffeine lookup
Redis lookup + decode
Cache miss origin load
Cache put/evict
Origin QPS, DB CPU, disk reads, WAL
Memory/GC, Redis used memory
Freshness, stale served, cross-tenant violations
```

Với cache, **đo riêng HIT/MISS**, rồi đo request total. Với SQL optimization, đo plan/cost cho những query shapes đại diện, không chỉ average query duration.

### 23.3. Khi nào thử load ở staging?

Một index scan cải thiện tại 1 request/s có thể thay đổi dưới concurrency/WAL/updates. Một cache hit rate đo trên một pod có thể khác 20 pods.

Staging load test nên có:

- Warmup trước đo steady state.
- Cold start/restart và cache eviction.
- Update/delete trong khi read load.
- Tenants nhỏ/lớn.
- High-cardinality query patterns.
- P99/locks/pool waits.
- Redis throttling/outage.
- Recovery sau invalidation storm.

## 24. Chi phí lập và duy trì index: xem trước migration

Một kế hoạch index production có thể gồm:

1. Thu thập SQL fingerprints và EXPLAIN trên query shapes.
2. Xác định index candidate tối thiểu.
3. Benchmark trên dữ liệu phân phối gần production.
4. Đo read gains và write regressions.
5. Lên kế hoạch `CREATE INDEX CONCURRENTLY` khi PostgreSQL version/tooling hỗ trợ.
6. Quan sát build progress, locks, I/O, WAL và replica lag.
7. Kiểm tra plan thực sự dùng index trong app.
8. Dọn index dư sau khi xác nhận không phục vụ workload khác.
9. Ghi nhận schema migration và rollback.
10. Theo dõi sau deploy vì data growth/skew có thể làm plan đổi.

### 24.1. Index không thay thiết kế query semantics

Index có thể giảm latency nhưng không sửa một filter sai, một join nhân bản rows hoặc một endpoint trả dữ liệu quá scope. **Correctness tests vẫn cần**.

Nếu query trả dữ liệu user khác tenant, index thường làm sai nhanh hơn, không làm query đúng.

### 24.2. Statistics và vacuum vẫn cần quan sát

PostgreSQL plan có thể thay đổi khi data distribution hoặc row versions thay đổi. Theo dõi `ANALYZE`/autovacuum stats, bloat và long-running transactions.

Một index có hiệu quả trong tuần đầu chưa chắc giữ đúng hiệu quả khi bảng tăng gấp 10 hoặc có nhiều dead tuples.

## 25. Khi nào không thêm cache kết quả truy vấn?

Một bộ tín hiệu “không nên” mạnh:

| Tín hiệu | Vì sao cache khó đem lại lợi ích |
| --- | --- |
| Hầu hết query keys là one-off | Có ít HIT để hoàn vốn |
| Query tối ưu chỉ vài ms | Lookup/serialize/write overhead có thể đáng kể |
| Result rất lớn | Tốn RAM/network, dễ evict hot set |
| Data cập nhật liên tục | TTL ngắn hoặc invalidation churn làm HIT giảm |
| Query phụ thuộc quyền/PII | Shared cache cần security scope phức tạp |
| Membership/order/cursor thay đổi liên tục | Stale page/count dễ xảy ra |
| Index chưa phù hợp, scan/sort rất lớn | MISS path vẫn chậm và dễ stampede |
| N+1 chưa sửa | Cache cold path vẫn gây burst truy vấn |
| Tài nguyên DB đang chờ lock | Cache có thể che một số reads nhưng không sửa contention gốc |
| Query đã bị rate-limit/rare | Cache không đáng vận hành |
| Không có durable invalidation requirement đáp ứng | Có thể vượt freshness SLA |
| Redis/Caffeine memory đang quá tải | Thêm query results tạo thêm eviction/GC |

**Đây không phải lệnh cấm cache**. Hãy giữ một nhánh thử nghiệm nhỏ nếu số liệu cho thấy subset hot hoặc origin cost quá cao. Nhưng tránh bật cache toàn bộ endpoint chỉ vì một vài request chậm.

## 26. Khi cache vẫn cần, hãy cache có chọn lọc

Một phương án cân bằng:

- Cache **top-N/common facet lists** có key ít và read QPS cao.
- Cache **entity by ID** cho hot objects với TTL/version khác query result.
- Cache **materialized summary** đã được precomputed.
- Bỏ cache arbitrary deep pages hoặc full-text low-reuse.
- Giới hạn max entry bytes và memory weight.
- Cache empty result với TTL ngắn **chỉ khi nguồn xác nhận empty**, không cache timeout thành empty.
- Chọn query generation/TTL/invalidation phù hợp khi membership có thể đổi.
- Không đưa authorization/side effects bắt buộc vào thân method `@Cacheable`.
- Giữ optimized query path làm fallback.
- Không bắt every read phải thành cache hit; mục tiêu là giảm **tổng chi phí có kiểm soát**.

### 26.1. Bảng chọn phương án

| Đặc điểm workload | Thử đầu tiên | Khi nào thử thêm |
| --- | --- | --- |
| Query 150 ms do Seq Scan, hit thấp | Index/query rewrite | Cache nếu có hot subset |
| N+1 101 statements/request | Projection/batching | Cache stable read DTO nếu reuse cao |
| OFFSET page 1000 chậm | Keyset/cursor & index | Cache top pages nếu access lặp |
| Report aggregation 2 s chạy mỗi phút | Pre-aggregate/materialized view | Cache report theo revision |
| 10 hot keys, 50.000 read QPS | Đảm bảo source index đủ | L1/L2 cache + invalidation |
| Arbitrary full-text one-off | Tối ưu search index/query | Admission cache top popular queries |
| Permission-sensitive list | Security scope + direct authoritative read | Private scoped cache nếu có protocol an toàn |
| Source API ngoài đắt, không sửa được index | Reduce calls, bulk fetch, reuse | Cache với TTL/freshness/SLA rõ |

## 27. Bộ kiểm thử regression trước khi chọn giải pháp

### 27.1. Query/index correctness

- Với cùng filter, query cũ và query tối ưu trả cùng logical results.
- ORDER BY có tie-breaker xác định.
- Multi-tenant isolation không thay đổi.
- Pagination không lặp/bỏ rows ngoài contract.
- COUNT/facets phù hợp với content ở cùng snapshot khi cần.
- Boundary predicates: price min/max, null, timezone, unicode/collation.
- Khi query dùng partial index, app parameterized/generic plans vẫn được đo.
- DDL migration không thay constraint hoặc semantics.

### 27.2. Performance regression

- Query hot và long-tail đều đo p50/p95/p99.
- Buffer read/hit và sort spill giảm khi kỳ vọng.
- DB CPU, IOPS, WAL, write p95 không vượt budget.
- Query plan không tệ hơn đáng kể cho tenant lớn.
- Connection pool wait giảm khi N+1/batching được sửa.
- Index build không gây production instability.
- Result bytes/DTO serialization được kiểm tra.

### 27.3. Nếu có cache

- Key canonical giữ tenant/scope/filter/sort/page đúng.
- Cache HIT không skip authorization/quota/audit.
- Insert/update/delete invalidates query membership/order/count.
- Stale loader v41 không ghi đè v42 khi invariant yêu cầu.
- Source index revision/generation không reset lùi.
- L1 Caffeine Pod B không giữ stale vượt SLA khi Pod A update.
- Redis timeout không bị đếm là MISS hoặc biến thành empty result.
- TTL chuyển L2→L1 dùng remaining freshness.
- Cache cold và stampede được giới hạn origin QPS.
- Payload/serializer/schemaVersion migration có rollback.
- Test hit/miss bằng bean Spring proxy, không chỉ gọi `new Service(...)`.

### 27.4. Spring AOP test tối thiểu

Khi một Spring `@Cacheable` method được gọi qua proxy:

```text
read first time  -> repository called once
read second time -> repository not called again if cache HIT
invalidate       -> next read calls repository
```

Nếu tự gọi `this.read(...)` trong cùng bean ở proxy mode thông thường, cache interceptor có thể bị bỏ qua; viết integration test lấy bean từ `ApplicationContext`.

## 28. Bài tập tình huống: chọn index, cache hay cả hai?

Một hệ thống có endpoint search đa tenant, PostgreSQL và 6 Spring Boot pods. Mỗi pod có Caffeine; Redis dùng chung.

Trong 15 phút traffic quan sát:

```text
Query requests:  120.000
Canonical keys:  108.000
One-off keys:    101.000
Response p95:    350 ms
DB query p95:    290 ms
DB connection wait p95: 18 ms
Avg query result: 20 rows
Queries thường có filters tenant, category, price, sort và page
```

Một SQL representative:

```sql
SELECT id, name, price_minor
FROM products
WHERE tenant_id = 42 AND category_id = 9
  AND price_minor >= 500000
ORDER BY price_minor ASC, id ASC
LIMIT 20 OFFSET 2000;
```

Đội ngũ đề xuất cache toàn bộ response theo raw URL trong Redis, TTL 10 phút. Dữ liệu sản phẩm có giá thay đổi nhiều lần trong giờ. Database chưa có index phù hợp theo tenant/category/price.

### 28.1. Câu hỏi

1. Các số liệu nào cho thấy cache full query result có nguy cơ HIT thấp?
2. Vì sao cache theo **raw URL** gây thêm fragmentation và key correctness issues?
3. Nếu chỉ sửa index và query xuống p95 20 ms, tác dụng với cold requests ra sao?
4. Nếu thêm cache 95% hit ở một subset nhưng global only 10%, cần tách metrics như thế nào?
5. Đề xuất một composite index hợp lý cho query ở trên và giải thích thứ tự columns.
6. Vì sao `OFFSET 2000` vẫn có chi phí dù có index? Phương án nào khác?
7. Vì sao query có `price_minor >= 500000` nhưng không có price max cần đánh giá selectivity?
8. Tại sao query chỉ trả 20 rows vẫn có thể scan rất nhiều rows?
9. Cần dùng `EXPLAIN (ANALYZE, BUFFERS)` để quan sát điều gì?
10. Khi planner chọn Seq Scan, có phải luôn sai không?
11. Nếu index INCLUDE name, có bảo đảm mọi lần đều index-only scan không?
12. Thêm index có những chi phí write/storage nào?
13. Vì sao `CREATE INDEX CONCURRENTLY` cần kiểm tra transaction/migration tooling?
14. Một update giá làm SKU-123 ra khỏi filter và thay rank; query cache theo IDs có tự đúng không?
15. Nếu Redis cache MISS do cold start 6 pods đồng thời, điều gì bảo vệ PostgreSQL?
16. `@Cacheable(sync=true)` có giải quyết toàn cluster không?
17. Nếu `@Cacheable` bao luôn kiểm tra quyền trong method, cache HIT có nguy cơ gì?
18. Khi nào nên cache top-N predefined queries dù arbitrary search không đáng cache?
19. Hãy tính `T_cache` nếu h=0,40, tH=2 ms, tM=100 ms.
20. Nếu query tối ưu 12 ms, hit rate tối thiểu xấp xỉ bao nhiêu để cache-only thắng về mean, với cùng thông số trên?
21. Đề xuất bộ A/B gồm bốn cấu hình để đo thực tế.
22. Nêu sáu chỉ số DB và sáu chỉ số cache/application cần theo dõi.
23. Đề xuất phương án rollout/rollback cho index mới và selective cache.
24. Kết luận nên triển khai hướng nào trước, và điều kiện để thay đổi quyết định.

### 28.2. Gợi ý đáp án

1. 108.000 keys/120.000 requests, 101.000 one-off; nhiều keys không có cơ hội reuse trong TTL.
2. Query params order/default/encoding có thể khác nhau dù semantics giống; key thiếu tenant/visibility/filter chuẩn có thể gây sai.
3. Cold query cũng nhanh hơn, giảm chi phí MISS và rủi ro stampede.
4. Tách hit/miss theo query class và top keys, cùng global volume-weighted ratio.
5. Thử `(tenant_id, category_id, price_minor, id)` cho equality + range/order; đo plan thật trên data.
6. OFFSET phải bỏ qua rows trước offset; thử keyset `(price_minor,id) > (lastPrice,lastId)` với sort/tie-breaker đúng.
7. Nếu range rất rộng, index access có thể không luôn thắng sequential scan; cần distribution thực.
8. DB có thể filter/sort nhiều rows trước LIMIT nếu không dùng index phù hợp.
9. Actual vs estimated rows, loops, Seq/Index Scan, Index Cond/Filter, buffer hits/reads, sort/memory, execution time.
10. Không. Với bảng nhỏ hoặc query trả phần lớn rows, sequential scan có thể tối ưu.
11. Không. Visibility map/heap fetches, query columns và planner quyết định.
12. Disk, WAL, CPU/IO trên writes, bloat/vacuum, replication lag và maintenance.
13. PostgreSQL không cho chạy lệnh này trong transaction block thường; build cũng có tác động I/O.
14. Không. Entity mới không tự sửa membership/order/count/page của query result.
15. Query đã tối ưu, local/distributed single-flight khi thích hợp, global concurrency/rate limiter, backpressure.
16. Không. Chủ yếu gộp same-key loader trong một cache object/JVM khi provider hỗ trợ.
17. Hit có thể skip kiểm tra quyền; cần auth ngoài cached method và scope key đầy đủ.
18. Khi reuse cao, key ít, result ổn định trong freshness SLA và invalidation vận hành được.
19. `T_cache=0,4×2+0,6×100=60,8 ms`.
20. `h>(100-12)/(100-2)≈89,8%` (bỏ qua các chi phí ngoài mô hình).
21. Baseline; query/index tối ưu; cache-only; combined.
22. DB: query p95/p99, CPU, shared reads, IOPS, WAL/write p95, connection wait, locks. Cache/app: hit/miss, distinct keys, origin QPS, API p95/p99, memory/GC, Redis latency/errors, staleness, invalidation lag.
23. Test trên dữ liệu đại diện, build index theo migration có kiểm soát, canary/compare, monitor write regressions; selective cache qua feature flag, rollback riêng, không xóa dữ liệu nguồn.
24. Ưu tiên index/query rewrite + pagination/projection vì reuse thấp và nguồn đang scan/sort đắt; chỉ cache subset hot sau khi đo benefit và correctness.

## Ghi nhớ

**Tối ưu truy vấn/chỉ mục và thêm cache giải quyết hai vấn đề khác nhau:** tối ưu query giảm **chi phí của mọi lần phải đọc nguồn**, còn cache giảm **số lần đọc nguồn** khi key được tái sử dụng. Hãy bắt đầu bằng tracing và `EXPLAIN (ANALYZE, BUFFERS)` để xác định scan, sort, I/O, N+1, connection waits và pagination; chỉ thêm index khi query shape và data distribution thực sự hưởng lợi, vì index cũng có storage/write/WAL cost. Với **query key cardinality cao, one-off traffic, dữ liệu biến động nhanh hoặc invalidation phức tạp**, một SQL plan tốt thường có giá trị lớn hơn cache toàn bộ search results. Ngược lại, với **hot keys, source đã tối ưu nhưng QPS cao, aggregation đắt và freshness kiểm soát được**, Caffeine L1/Redis L2/Spring Cache có thể mang lợi ích đáng kể. **Đừng che một MISS path tồi bằng hit rate đẹp**: khi cache lạnh, lỗi Redis hay fan-out invalidation, database vẫn phải xử lý tải. So sánh baseline, optimized-only, cache-only và combined trên cùng workload, đồng thời đo **origin QPS, p95/p99, write cost, RAM/GC, stale data và security**. Quyết định đúng là quyết định giảm **tổng chi phí và độ trễ trong ràng buộc tính đúng đắn**, không phải quyết định có nhiều cache nhất.
