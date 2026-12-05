# Phân biệt cache ở ứng dụng với bộ đệm bên trong cơ sở dữ liệu

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **cache kết quả truy vấn tại ứng dụng** (Caffeine, Redis, Spring Cache) với **buffer pool/buffer cache của database**, OS page cache, plan cache và một hệ thống result cache thực sự.
- Giải thích vì sao một **cache hit ở database** không đồng nghĩa “không chạy SQL”, trong khi một **application cache hit** có thể tránh toàn bộ lượt gọi database.
- Đọc các chỉ số PostgreSQL `shared hit/read`, `pg_stat_database` và MySQL InnoDB buffer pool mà không hiểu nhầm logical page access thành request hoặc I/O vật lý.
- Thiết kế cache key từ truy vấn có tham số, tenant, quyền, locale, filter, sort và pagination; tính đến chi phí cardinality và invalidation phụ thuộc dữ liệu.
- Phân tích ảnh hưởng của MVCC, transaction, replication lag, TTL, stale refill và concurrency đến độ đúng của dữ liệu được cache.
- Tính tải qua các tầng theo **mẫu số hit ratio khác nhau**, xác định khi nào nên tối ưu index/SQL/buffer pool và khi nào nên bổ sung Redis/Caffeine.
- Thực hành với Spring Cache, SQL `EXPLAIN (ANALYZE, BUFFERS)`, monitoring, canary và bộ kiểm thử correctness/failure.

## 1. Cùng chữ “cache”, nhưng không cùng thứ được lưu

Trong module **DATA_CACHING**, cache nhằm giảm độ trễ và tải nguồn, đồng thời kiểm soát tính đúng đắn, độ mới và dung lượng. Khi một API query chạy nhanh hơn sau vài lần gọi, có thể có **nhiều cơ chế cache hoàn toàn khác nhau** tham gia.

Ví dụ endpoint đọc danh sách sản phẩm đang bán:

```http
GET /api/v1/products?tenant=t9&category=desk&page=0&size=20
```

Ứng dụng thực thi một SQL query có lọc tenant, category, trạng thái public, phân trang và sắp xếp. Phản hồi lần thứ hai có thể nhanh hơn vì:

1. **Caffeine L1** trong JVM đã có danh sách DTO và không gọi Redis/SQL.
2. **Redis L2** có bản kết quả được nhiều instance dùng chung; ứng dụng không chạy SQL.
3. **Database buffer pool** đã giữ những index/data pages cần đọc trong RAM; database **vẫn nhận và thực thi SQL**.
4. **OS page cache** giúp lệnh đọc file của database không phải chờ storage vật lý như lần đầu.
5. **Plan cache/prepared statement** giúp giảm một phần parse/plan, nhưng executor **vẫn chạy truy vấn**.
6. **Result cache phía database** — nếu hệ quản trị/engine cụ thể có và đang bật — có thể tái sử dụng kết quả, theo những quy tắc không giống buffer pool.

Vì vậy câu hỏi phải là: **“Cache cái gì, ở đâu, ai chịu trách nhiệm giữ dữ liệu đúng, và chi phí nào thật sự được loại bỏ?”**

## 2. Đường đi và phạm vi của từng cache

```mermaid
flowchart TD
    U[API request] --> A[Spring service]
    A --> L1{Caffeine L1 valid hit?}
    L1 -->|Có| R[Trả DTO]
    L1 -->|Không| L2{Redis L2 valid hit?}
    L2 -->|Có| F[Điền L1 rồi trả DTO]
    L2 -->|Không| Q[Database SQL execution]
    Q --> P[Parse / optimize / execute]
    P --> B{Trang cần đọc ở DB buffer pool?}
    B -->|Có| M[Đọc data/index page từ DB RAM]
    B -->|Không| O[Đọc từ OS cache hoặc storage]
    O --> M
    M --> V[MVCC / predicates / joins / aggregate / sort]
    V --> C[DTO có sourceVersion]
    C --> L2
    C --> L1
```

**Sơ đồ là một mô hình minh họa**, không phải mọi hệ DB đều thực hiện đúng thứ tự xử lý như một pipeline tuyến tính: plan có thể được tái sử dụng, query chạy song song, buffer manager truy cập nhiều trang, temp files và các operator khác. Điểm quan trọng:

- Caffeine/Redis **đứng trước** bước gửi SQL ở đường đọc.
- Buffer pool nằm **bên trong database engine**, ở mức truy cập dữ liệu/index pages.
- Mỗi SQL query vẫn có thể phải lấy lock/latch, kiểm tra MVCC visibility, lọc, join, aggregate, serialize kết quả và truyền dữ liệu qua network dù trang đều đã có trong RAM.
- Cache ở ứng dụng chỉ biết **giá trị được ứng dụng chọn lưu**; database tự quản lý buffer pool theo nhu cầu và thuật toán riêng.

Một HTTP CDN cache có thể nằm trước Spring, nhưng đó là cache **HTTP representation** khác chủ đề chính ở đây; đừng trộn hit ratio CDN với hit ratio query của DB.

## 3. Database buffer pool thực sự lưu gì?

Các database quan hệ phổ biến dùng một vùng RAM để giữ **trang (page/block) dữ liệu và chỉ mục** được truy cập. Tên gọi và cấu trúc khác nhau theo hệ quản trị:

- PostgreSQL dùng `shared_buffers` và shared buffer management.
- MySQL InnoDB dùng **InnoDB Buffer Pool**.
- Những hệ quản trị khác cũng có cơ chế page/buffer cache riêng.

Giả sử B-tree index của bảng `product` có các trang chỉ mục và các trang dữ liệu. Một lần đọc:

```sql
SELECT product_id, name, source_version
FROM product
WHERE tenant_id = 't9'
  AND product_id = 42;
```

Database có thể cần:

1. Tìm index page cho key.
2. Đi qua một số trang index.
3. Đọc trang heap/data tương ứng, tùy index/visibility và query plan.
4. Kiểm tra tuple visibility theo transaction snapshot, áp predicates, dựng row result.

Nếu các trang đã ở buffer pool, database có thể tránh đọc chúng vào shared buffer từ tầng dưới. **Nhưng nó vẫn thực hiện những bước logic cần thiết** để trả kết quả đúng cho transaction hiện tại.

### Buffer hit không phải result hit

```text
Query A: SELECT price FROM product WHERE id=42;
  - Buffer hit: index page và data page đã ở RAM.
  - DB vẫn xét giá trị/version hợp lệ rồi trả row.

Query B: SELECT price FROM product WHERE id=42;
  - Buffer hit có thể tiếp tục xảy ra.
  - DB vẫn chạy Query B, trừ khi có một lớp result cache riêng.
```

Một câu SQL giống hệt nhau chạy 1.000 lần có thể gây 1.000 lượt parse/bind/execute (hoặc bớt parse/plan nếu reused), 1.000 lượt round-trip và nhiều phép kiểm tra visibility **ngay cả khi các page đều hit RAM**.

### Buffer pool thường được quản lý tự động

Ứng dụng không cần tính `cacheKey` cho từng page hay phát `DEL page:...` khi update. Database engine giữ cache page nhất quán với write path của chính nó, WAL/logging, checkpoint và visibility; nó biết khi nào page đã được sửa (*dirty*) và khi nào cần flush ra storage.

Một page còn ở buffer pool **không có nghĩa transaction chưa commit hay dữ liệu chưa bền**: tính bền của transaction liên quan transaction log/WAL, cấu hình durability, replication và commit semantics, không đồng nghĩa “mọi data page đã flush”.

## 4. Page cache của hệ điều hành không phải query result cache

Một cache miss ở PostgreSQL shared buffer có thể khiến engine yêu cầu đọc một block từ hệ điều hành, nhưng block đó vẫn có thể nằm trong **OS page cache**. Khi ấy lệnh đọc không nhất thiết tạo I/O vật lý tới SSD.

```text
SQL executor
    |
    v
PostgreSQL shared_buffers
    | miss
    v
OS filesystem cache (tùy đường I/O và cấu hình)
    | miss
    v
Storage device
```

Không phải mọi database/thiết lập dùng OS page cache theo cùng cách: một số engine có thể dùng direct I/O hoặc cơ chế filesystem khác. Tầng bộ nhớ, đường I/O và metrics phải được hiểu theo **engine + cấu hình thật**.

Điểm cần nhớ:

- **PostgreSQL shared block read** không tự chứng minh một storage read vật lý: dữ liệu có thể đã nằm ở OS cache.
- **Buffer pool hit** loại bỏ việc tải lại page vào buffer pool, không loại bỏ CPU query execution, network hay ORM overhead.
- **Application cache hit** có thể loại bỏ hoàn toàn lượt SQL cho request đó, nhưng thêm chi phí invalidation, memory, serialization và consistency.

Không tính “1 buffer miss = 1 SQL query miss” hoặc “1 database cache miss = 1 disk I/O” như đẳng thức tuyệt đối.

## 5. MVCC, transaction và việc cập nhật trang đã cache

Một nhầm lẫn phổ biến là: “Database dùng RAM cache thì cũng có thể stale như Redis, vậy phải tự invalidation page khi commit.”

Trong một database có **MVCC**, bản ghi có thể tồn tại nhiều phiên bản; query trả phiên bản hợp lệ cho transaction snapshot và isolation level của chính query. Buffer pool lưu các trang phục vụ storage engine; việc trang ở RAM **không có nghĩa database bỏ qua cơ chế transaction visibility**.

Ví dụ:

```text
T1: Transaction R bắt đầu với snapshot cho phép thấy product v7.
T2: Transaction W sửa product và COMMIT v8.
T3: R tiếp tục SELECT trong transaction có snapshot cũ.
    -> Tùy isolation/snapshot semantics, R có thể thấy v7 hợp lệ.
T4: Transaction mới đọc lại theo semantics phù hợp.
    -> Có thể thấy v8 đã commit mà không cần ứng dụng DEL page buffer.
```

**Cache hit trong DB buffer pool không khiến database bỏ kiểm tra MVCC.** Ngược lại, application cache trả DTO v7 trực tiếp có thể không biết database đã commit v8; nếu cần không trả phiên bản cũ, ứng dụng phải triển khai invalidation/version guard/đọc nguồn đủ mới.

### Các ranh giới cần phân biệt

| Câu hỏi | Database buffer pool | Application cache |
| --- | --- | --- |
| Commit dữ liệu mới thì ai xử lý page consistency? | Database engine/transaction machinery | Ứng dụng phải định nghĩa put/evict, event/version |
| Snapshot isolation/rollback ảnh hưởng gì? | Query chạy theo isolation/visibility của database | Một DTO đã cache không tự đổi theo snapshot transaction mới |
| Có thể đọc phiên bản cũ hợp lệ không? | Có thể, tùy transaction snapshot | Có thể, tùy cache freshness policy và version |
| Cần invalidate theo nghiệp vụ? | Không cần app xóa từng page | Thường cần evict/refresh/generation cho thay đổi liên quan |
| Lỗi replica lag? | Replica có thể chưa replay đến commit mới | Cache load từ replica có thể giữ version cũ lâu hơn |

Không suy luận “database buffer cache luôn trả dữ liệu mới nhất toàn cụm”: database isolation, topology, replication và transaction snapshot vẫn quyết định giá trị nào hợp lệ để đọc.

## 6. Plan cache khác buffer pool và khác result cache

**Plan cache** hoặc cơ chế tái sử dụng prepared statement/query plan giảm một phần parse/analysis/planning cost. Tùy database và driver, plan được lưu ở phạm vi session/backend, shared cache, statement handle hoặc một cơ chế khác.

```text
SELECT ... WHERE product_id = ?
          |
          +--> Prepared/plan cache: có thể tái sử dụng kế hoạch
          |
          +--> Executor vẫn phải chạy với bind value mới
                    |
                    +--> Buffer pool có thể hit index/data page
```

Plan được tái sử dụng **không đồng nghĩa** result được tái sử dụng:

- Cùng SQL template với `product_id=42` và `product_id=43` có thể dùng plan giống nhau nhưng kết quả khác nhau.
- Các thay đổi thống kê/index/schema có thể làm plan bị invalidated hoặc không còn tối ưu.
- Generic plan và custom plan có trade-off khác nhau theo phân bố tham số.
- Một query có plan cache hit và buffer pool hit vẫn có thể tốn CPU lớn cho join, sort, aggregation, serialization.

Với PostgreSQL, prepared statement có hành vi plan tùy session và cơ chế generic/custom; không nên nói PostgreSQL mặc định có một global SQL result cache. Với SQL Server hoặc hệ quản trị khác, cách tổ chức plan cache thay đổi; hãy đo theo đúng engine.

## 7. “Database query cache” có thể chỉ nhiều thứ

Một yêu cầu “bật query cache trong database” **chưa đủ chính xác**. Cần hỏi:

1. Muốn cache **data pages** (buffer pool)?
2. Muốn cache **execution plan** (prepared statement/plan cache)?
3. Muốn cache **kết quả SQL** của một query với tham số cụ thể?
4. Muốn **materialized view** được refresh theo chính sách?
5. Muốn cache kết quả ở **application/Redis**?

### Một số khác biệt dễ gặp

- PostgreSQL không mặc định cung cấp một global SQL query-result cache tổng quát chỉ cần chạy cùng `SELECT` là bỏ qua execution. `shared_buffers` là buffer cache, không phải result cache.
- MySQL Query Cache kiểu cũ đã bị loại bỏ trong MySQL 8.0; **InnoDB Buffer Pool không phải bản thay thế có cùng semantics**.
- Một số data warehouse, managed database hoặc engine khác có **result cache riêng**, với điều kiện cacheability, permission, invalidation và giới hạn cụ thể. Cần kiểm tra tài liệu/version của chính engine đó trước khi hứa có SQL result hit.
- Materialized view lưu **kết quả được materialize** theo một chính sách làm mới/duy trì riêng; không tự đồng nghĩa cache vô hình của mọi query và có thể có độ trễ refresh.
- ORM persistence context (ví dụ JPA first-level cache) hoặc ORM second-level/query cache là **thêm những lớp khác**, không đồng nghĩa DB buffer pool.

### Khi nào dùng materialized view?

Một báo cáo doanh thu nhóm theo ngày cần scan/join lớn có thể hợp với materialized view hoặc bảng tổng hợp được cập nhật theo chính sách, vì thứ cần tối ưu là **chi phí tính toán lại**, không chỉ đọc page từ disk. Nhưng phải thiết kế độ mới, refresh và query planning; không tự cho rằng materialized view phù hợp khi giao dịch yêu cầu số liệu tức thời.

## 8. Application query/result cache lưu cái gì?

Ở tầng ứng dụng, ta có thể chọn lưu một **kết quả đã tính xong** thay vì chỉ page. Ví dụ:

```sql
SELECT product_id, name, price_display, source_version
FROM product_listing
WHERE tenant_id = :tenant
  AND category_id = :category
  AND status = 'PUBLISHED'
ORDER BY rank_score DESC, product_id
LIMIT :size OFFSET :offset;
```

Application cache có thể lưu:

```text
key:
  catalog:list:v3:tenant9:desk:sort-rank:page0:size20:locale-vi

value:
  {
    items: [ ... 20 immutable DTOs ... ],
    sourceVersion: 2081,
    computedAt: "...",
    hardExpiresAt: "..."
  }
```

Lượt hit hợp lệ có thể tránh:

- Network round-trip tới database.
- Parse/bind/execute SQL, join, sort, aggregate ở DB.
- Chuyển row qua driver, mapping ORM và dựng DTO.
- Tải thêm data/index page vào DB buffer pool cho query ấy.

Đổi lại, ứng dụng cần:

- Cache key ổn định, đủ tenant/filter/sort/page/security scope.
- Quản lý TTL, capacity, eviction, admission và hot-key skew.
- Invalidation đúng khi **bất kỳ row nào ảnh hưởng kết quả** đổi.
- Version guard chống refresh cũ ghi đè bản mới.
- Chi phí RAM (nhân lên theo JVM), Redis nodes/replica, network/serialization và vận hành.

Một result cache theo SQL ở ứng dụng **không được database tự duy trì MVCC**. Kết quả có thể stale ngoài transaction ngay khi database commit.

## 9. Bảng so sánh quan trọng nhất

| Khía cạnh | Application cache Caffeine/Redis | Database buffer pool |
| --- | --- | --- |
| **Đơn vị cache** | Key → DTO/result/aggregate do app định nghĩa | Trang data/index được storage engine quản lý |
| **Tránh SQL execution?** | **Có**, khi request hit hợp lệ và skip query | **Không**, query vẫn chạy |
| **Tránh physical storage I/O?** | Có thể gián tiếp vì bỏ query | Có thể, nếu page đã ở buffer; OS cache còn là tầng khác |
| **Tránh ORM/network DB?** | Có thể tránh toàn bộ đường đọc DB | Không, query vẫn đi qua driver/network |
| **Consistency** | App tự quản lý TTL, invalidation, sourceVersion | DB duy trì page/transaction visibility |
| **Hợp đồng transaction** | Không tự rollback/commit cùng SQL transaction | Tham gia semantics engine/transaction |
| **Scope** | JVM local hoặc nhiều instance qua Redis | Theo DB instance/node/engine cấu hình |
| **Chia sẻ giữa nhiều service?** | Redis có thể dùng chung nếu key/schema an toàn | Chỉ những query đến cùng DB/cache instance tương ứng |
| **Tiết kiệm CPU DB** | Có thể giảm CPU parse/execute/serialize | Vẫn tốn CPU query, dù tránh một phần I/O |
| **Chi phí thêm** | App heap/GC, Redis, network, invalidation | Buffer RAM/DB instance memory; đã thuộc capacity DB |
| **Invalidation** | Sau source commit, event, TTL, version/generation | Database engine kiểm soát các trang |
| **Phù hợp** | Read-heavy, tái sử dụng cùng kết quả, query đắt | Phần lớn workloads DB cần truy cập dữ liệu/index hiệu quả |

Không chọn cơ chế bằng cách hỏi “cái nào nhanh hơn” mà không xác định **đơn vị công việc**, hợp đồng độ mới và bottleneck.

## 10. Ví dụ định lượng: một tỷ lệ hit cao không có cùng mẫu số

Giả sử hệ thống có `10.000` lượt đọc API/giây đủ điều kiện cache:

- Application result cache valid hit `h_app = 80%`.
- Mỗi request app miss tạo **một SQL query**.
- Mỗi SQL query đụng trung bình `10` logical buffer block accesses.
- Trong các block accesses phát sinh, **95%** hit database buffer pool.

Theo mô hình:

\[
\begin{aligned}
R_{\mathrm{SQL}} &=10\,000\times(1-0.80)=2\,000\ \text{query/s},\\
R_{\mathrm{logical\ blocks}} &=2\,000\times10=20\,000\ \text{block accesses/s},\\
R_{\mathrm{buffer\ hit}} &=20\,000\times0.95=19\,000\ \text{accesses/s},\\
R_{\mathrm{buffer\ read}} &=20\,000\times0.05=1\,000\ \text{accesses/s}.
\end{aligned}
\]

| Chỉ số | Số lượng / giây | Đơn vị cần giữ |
| --- | ---: | --- |
| API requests ban đầu | 10.000 | Request |
| Application cache hits | 8.000 | Request |
| SQL queries còn phải chạy | **2.000** | Query |
| DB shared buffer hits | **19.000** | Block access |
| DB buffer reads | **1.000** | Block access |

**Tuyệt đối không nói “95% SQL query được database buffer pool trả từ cache nên chỉ 100 query phải chạy”.** Cả **2.000 SQL queries** vẫn được thực thi. Một query có thể hit nhiều page và miss một vài page; 1.000 buffer read không chứng minh 1.000 lần đọc SSD vì còn OS cache và I/O path.

Mô hình cũng chưa tính refresh/warm-up/retry của application cache. Phép tính chỉ để luyện **đúng mẫu số và đơn vị**.

## 11. Khi database đã warm, application cache còn lợi ích gì?

Hãy tưởng tượng PostgreSQL có shared-buffer hit ratio 99,5%. Query sau vẫn có thể chậm vì:

- Đụng hàng nghìn tuples và thực hiện điều kiện `WHERE` dù page ở RAM.
- Dựng một `JOIN` lớn hoặc aggregation/group-by theo nhiều dòng.
- Sort/window function, hashing, predicate evaluation và visibility checks.
- CPU và latch contention khi nhiều connection chạy đồng thời.
- Network round trip, query result transfer, JDBC/ORM hydration.
- DB connection pool/worker slots có giới hạn.

Ứng dụng cache một aggregate/danh sách đã tính có thể **bỏ toàn bộ phần query execution**, ngay cả khi database không phải đọc storage vật lý.

Ngược lại, nếu truy vấn bằng primary key trả một row nhỏ, query plan/index tốt, DB ở cùng network và latency thấp, cache bổ sung có thể chỉ thêm:

- Một Redis GET RTT trước query khi miss.
- Serialization/deserialization, heap/GC.
- Chi phí invalidate, refresh, key mapping và stale dữ liệu.
- Redis capacity/replication/monitoring.

**Nguyên tắc:** ưu tiên đo bottleneck thật trước khi mua một tầng cache mới.

### Ví dụ: cùng buffer hit, chi phí SQL rất khác

| Query | Buffer hit có thể cao? | CPU/chi phí còn lại |
| --- | --- | --- |
| Lookup 1 product theo PK | Có | Thường nhỏ nếu plan/index tốt |
| Group-by hàng triệu rows | Có | Hash/sort/aggregate vẫn đắt |
| Tìm kiếm theo điều kiện nhiều join | Có | CPU, join cardinality, memory workfile có thể cao |
| Report dùng window functions | Có | Sort/window computation vẫn diễn ra |
| Query trả 50 MB JSON | Có | Serialize và network vẫn lớn |

Vì thế hit ratio buffer pool **không đủ** để quyết định ứng dụng có cần cache kết quả truy vấn hay không.

## 12. Đặt cache key cho truy vấn không phải việc nhỏ

Một query result phụ thuộc nhiều hơn SQL text. Với product search:

```text
GET /products
    tenant=t9
    category=desk
    search="standing"
    sort=price_asc
    page=2
    size=20
    locale=vi
    currency=VND
    viewerScope=public
```

Key cần đại diện đúng semantic query:

```text
catalogSearch:v5:
tenant=t9:
category=desk:
q=standing:
sort=price-asc:
page=2:
size=20:
locale=vi:
currency=VND:
scope=public
```

Các nguyên tắc:

1. **Chuẩn hóa/canonicalize** case, Unicode, whitespace và các tham số mà nghiệp vụ định nghĩa là tương đương. Không “normalize” đến mức hai truy vấn khác nghĩa thành cùng key.
2. Không bỏ `tenant`, region, permission scope hoặc schema version khi ảnh hưởng kết quả.
3. Page/size/sort/filter phải là thành phần key; **cursor pagination** phải gắn với cursor/snapshot phù hợp.
4. Giá trị query có thể rất dài; giới hạn chiều dài, mã hóa/escape an toàn hoặc hash một biểu diễn canonical.
5. Không đưa token/password/PII thô vào key/metric; dùng policy bảo mật và tránh tạo cardinality vô hạn trong monitoring.
6. Result cache phải theo **tham số đã được xác thực** chứ không tin header tenant do client gửi tùy ý.
7. Không tạo key bằng cách nối chuỗi thiếu phân cách/escape, dẫn đến collision.

### Vì sao cache mọi search query thường thất bại?

Người dùng có thể tạo hàng triệu tổ hợp search text, filter, sort và page; nhiều key chỉ được đọc **một lần** (*one-hit wonder*). Một cache lưu tất cả làm tăng memory/eviction nhưng không đem lại hit tương ứng. Nên xem:

- Tần suất tái sử dụng theo key (hot set).
- Admission policy, `maximumSize`/`maximumWeight` và TTL.
- Số key/namespace, ratio entry được hit ít nhất hai lần.
- Chi phí tính query so với chi phí lưu value, serialize và invalidation.
- Cache những projection ổn định hoặc hot query đã được quan sát thay vì mọi query tự do.

## 13. Invalidation của một query result khó hơn xóa một record

Khi cache một product detail theo ID, writer thường biết key cần evict: `product:t9:42`. Nhưng khi cache:

```sql
SELECT product_id, name
FROM product
WHERE tenant_id = :tenant
  AND category_id = :category
  AND status = 'PUBLISHED'
ORDER BY rank_score DESC, product_id
LIMIT :size OFFSET :offset;
```

thay đổi một row có thể ảnh hưởng **nhiều query result keys** cùng lúc:

- Đổi `category_id`: product rời danh sách category A, vào category B.
- Đổi `status`: product bị ẩn khỏi mọi trang liên quan.
- Đổi `rank_score`: thay thứ tự, dịch chuyển vị trí và page boundaries.
- Đổi `name`: thay value hiển thị trong nhiều list cache.
- Thêm hoặc xóa product: `totalCount`, page cuối và phân trang có thể thay đổi.

Xóa **chỉ page có product đang được sửa** chưa chắc đủ: một entry rời page 1 có thể khiến item từ page 2 chuyển lên page 1, và các trang khác tiếp tục bị ảnh hưởng.

### Các chiến lược invalidation

| Chiến lược | Lợi ích | Chi phí/rủi ro |
| --- | --- | --- |
| TTL ngắn cho query list | Đơn giản, không cần index mọi dependency | Stale trong cửa sổ; tăng miss/DB QPS |
| Evict các key được biết trực tiếp | Chính xác với lookup theo ID hoặc dependency đơn giản | Khó bao phủ mọi sort/filter/page |
| **Namespace generation** theo tập dữ liệu | Một lần đổi generation vô hiệu hóa key thế hệ trước | Cần quản lý epoch/key/pointer, rác thế hệ cũ và chống race |
| Event/outbox chứa dependency info | Có thể replay và tác động cache liên quan | Consumer lag, duplicate, out-of-order và complexity |
| Materialized view hoặc bảng read model | Tập trung chi phí tính toán/refresh | Refresh lag, storage và logic cập nhật |
| Không cache query động | Không có invalidation sai cho những tổ hợp tùy ý | DB vẫn chịu query cost |

**Đặc biệt:** `max(sourceVersion)` của **những row hiện đang nằm trong result** không nhất thiết đủ làm validator cho query list. Nếu một row mới được thêm, một row cũ bị xóa hoặc `WHERE`/sort làm thay đổi membership, tập kết quả có thể đổi mà max version của những row đang cache không thể hiện điều đó. Query result cần **collection generation/index epoch** hoặc một cơ chế version đại diện đầy đủ dependency của query.

## 14. Stale refill: TTL và DEL thôi chưa đủ

Một lỗi cache-aside điển hình:

```mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Product database
    participant W as Writer W
    participant C as Redis query cache
    R->>C: GET category desk page 0
    C-->>R: MISS
    R->>DB: SELECT page, nhận generation 41
    DB-->>R: Result page gen41
    Note over R: R bị pause
    W->>DB: COMMIT update làm đổi category gen42
    W->>C: Evict query result
    R->>C: SET page gen41 (đến muộn)
    Note over C: Bản gen41 bị hồi sinh nếu thiếu guard
```

Nếu W chỉ xóa cached result bằng `DEL`, Redis không còn mốc version mới để so với result gen41. R có thể đặt lại dữ liệu cũ và phục vụ trong TTL mới.

Các cách xử lý:

1. Dùng **generation pointer** cho tenant/category/index; mỗi loader gắn generation lúc bắt đầu và chỉ được publish vào generation còn hiện hành.
2. Giữ **version floor/tombstone** độc lập với payload, không mất đi cùng eviction.
3. Dùng CAS/script nguyên tử tại cache sink khi cần; trong Redis Cluster, các key của một multi-key script phải đáp ứng quy tắc hash slot.
4. Khi reader yêu cầu ít nhất generation 42, không chấp nhận cached result gen41 dù entry chưa hết TTL.
5. Nếu đọc từ database replica, xác nhận replica đã replay tới version/generation cần thiết hoặc route tới nguồn đủ mới.
6. Giới hạn thời gian sống của generation cũ và có cleanup tránh memory leak.

Một **write lock Redis** chỉ nhằm giảm loader trùng không tự đảm bảo W invalidate và R put đúng thứ tự. Version/generation guard phải bảo vệ **thao tác ghi result vào cache** hoặc đường đọc tùy contract.

### Không đổi lấy correctness bằng hit ratio

Tăng TTL từ 30 giây lên 30 phút có thể nâng cache hit ratio nhưng khiến giá, permission hoặc trạng thái hàng bị trả quá cũ. Những dữ liệu nhạy cảm phải được đọc từ nguồn có thẩm quyền hoặc kiểm tra mốc version/current state tại thời điểm quyết định.

## 15. Query cache và transaction isolation

Một database query chạy dưới `READ COMMITTED`, `REPEATABLE READ` hoặc snapshot isolation có semantics gắn với transaction thực tế. Một object lưu trong Redis có thể được tái sử dụng **ngoài transaction ấy**; đó là hai phạm vi nhất quán khác nhau.

Ví dụ:

```text
T1 Transaction A chạy query và nhận snapshot v10.
T2 Transaction B COMMIT v11.
T3 Application cache lưu kết quả v10 vào Redis.
T4 Một transaction mới đọc Redis hit v10.
```

Một DB buffer pool hit ở T4 **nếu SQL thực sự chạy** vẫn phải tuân theo MVCC và isolation của query T4. Nhưng application result cache hit có thể bỏ hoàn toàn SQL và do đó không có bước database visibility check.

Vì vậy phải xác định:

- Query result có được dùng chung giữa các transaction không?
- Business chấp nhận eventual consistency bao lâu?
- Có yêu cầu **read-your-writes** / monotonic reads không?
- Query có liên quan quyền truy cập hoặc row-level security thay đổi theo user không?
- Spring `@Transactional` có chạy khi cache hit không, tùy proxy/advice ordering?
- Có cần tách một namespace cache theo scope/tenant/epoch giao dịch không?

### Không cache JPA managed entity một cách tùy tiện

Tránh cache nguyên một entity còn phụ thuộc lazy-loaded associations, persistence context hoặc transaction-bound session rồi chia sẻ qua Redis. Ưu tiên **DTO/snapshot bất biến** với schema và version xác định. ORM first-level cache (persistence context) cũng là một lớp khác với DB buffer pool; Hibernate second-level/query cache có cấu hình và invalidation riêng, **không tự đồng nghĩa Caffeine/Redis do service thiết kế**.

## 16. Multi-instance: L1 Caffeine và L2 Redis có thể khác phiên bản

```text
API A: Caffeine L1 A (query generation 17)
API B: Caffeine L1 B (query generation 17)
API C: Caffeine L1 C (query generation 17)
              \      |      /
               Redis L2 (query generation 17)
                      |
              Database source gen18 sau COMMIT
```

Writer A xóa Redis cache sau commit không có nghĩa B/C tự mất cache cục bộ. Nếu B đã cache result gen17 và không nhận event:

- Redis có thể đã MISS hoặc chứa gen18.
- B vẫn trả gen17 từ RAM ngay lập tức.
- Query result đã bị loại khỏi một danh mục có thể tiếp tục xuất hiện với người dùng B.

Các biện pháp:

1. Event fan-out invalidation L1, với cách xử lý khi một instance offline/mất pub-sub event.
2. TTL L1 có giới hạn phù hợp, không vượt business validity.
3. Check generation/version theo yêu cầu người đọc hoặc theo chu kỳ đối soát.
4. Namespace versioned key; reader luôn lấy generation hiện hành từ nơi đáng tin khi correctness cần.
5. Khi cache miss hàng loạt, dùng **single-flight theo key**, bounded concurrency và backoff/jitter.

**Không cho L1 “làm mới tuổi nguồn” khi nhận kết quả từ L2.** Nếu Redis result được tính cách đây 90 giây và hard deadline chỉ 120 giây từ lúc tính, bản đưa vào L1 chỉ còn tối đa khoảng 30 giây hiệu lực nguồn, không phải được cộng thêm cả TTL L1.

## 17. Spring Cache: ví dụ query result cache có giới hạn

Với một truy vấn danh sách product public ổn định, Spring có thể cache **kết quả đã tính** thay vì data page:

```java
public record SearchSpec(
    String tenantId,
    String categoryId,
    String sort,
    int page,
    int size,
    String locale,
    String schemaVersion
) {
    // Được ứng dụng định nghĩa: canonicalize, validate,
    // length-prefix/hash an toàn và bao phủ mọi field ảnh hưởng result.
    public String canonicalKey() {
        return SearchKeyCodec.encode(this);
    }
}

public record SearchResult(
    List<ProductView> items,
    long collectionGeneration,
    Instant computedAt,
    Instant hardExpiresAt
) {}

@Service
public class CatalogSearchService {
    private final CatalogReadRepository repository;

    public CatalogSearchService(CatalogReadRepository repository) {
        this.repository = repository;
    }

    @Cacheable(
        cacheNames = "catalogQueryResult",
        key = "#p0.canonicalKey()",
        unless = "#result == null"
    )
    public SearchResult search(SearchSpec spec) {
        return repository.searchPublishedProducts(spec);
    }
}
```

Ở đây `SearchKeyCodec`, `CatalogReadRepository` và `ProductView` là abstraction của ứng dụng; code minh họa đúng **ranh giới API**, không cung cấp đầy đủ bean/configuration để chạy độc lập. Đối với Redis, kiểm tra key serialization ổn định và cache manager TTL; đối với Caffeine, giới hạn size/weight và đo heap/GC.

### Điều quan trọng nhất về ví dụ

**`@Cacheable` chỉ tra và lưu giá trị theo key; nó không xác minh `collectionGeneration`, `hardExpiresAt` hay permission trước mọi hit.** Nếu nghiệp vụ yêu cầu version floor và hard deadline, cần:

- Một read coordinator kiểm tra metadata sau lookup, hoặc
- Cache implementation/decorator có semantics validation cụ thể, hoặc
- Versioned key gắn generation đáng tin, cùng TTL bảo vệ, hoặc
- Bỏ result cache ở đường đọc cần current snapshot.

Không dựa trên `unless` làm permission/version validation; `unless` là điều kiện xét kết quả method khi put, không phải bước đối soát sourceVersion cho mọi cache hit.

### @Transactional không biến cache thành một phần của SQL transaction

Nếu một write service gắn `@Transactional` và `@CacheEvict`, thời điểm cache action so với commit còn phụ thuộc AOP advice ordering/cache manager. Eviction chạy trước commit có thể khiến reader nạp lại bản cũ; eviction sau commit vẫn có **commit→evict window** và stale refill race.

Một cách điều phối được kiểm soát là phát event trong transaction rồi xử lý `@TransactionalEventListener(phase = AFTER_COMMIT)`, hoặc dùng transaction-aware cache manager cho các thao tác hỗ trợ. Nhưng callback trong process có thể mất khi crash; khi bắt buộc không mất ý định invalidation, dùng **transactional outbox/CDC** với consumer idempotent. **Không cách nào tự tạo distributed transaction giữa SQL commit và Redis/Caffeine**.

## 18. PostgreSQL: quan sát buffer pool bằng EXPLAIN

Với PostgreSQL, bạn có thể xem kế hoạch và các buffer accesses của một câu `SELECT`:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT product_id, name, source_version
FROM product
WHERE tenant_id = 't9'
  AND product_id = 42;
```

Ví dụ một dòng kế hoạch **giả định** có dạng:

```text
Index Scan using product_pkey on product
  Index Cond: ((tenant_id = 't9') AND (product_id = 42))
  Buffers: shared hit=4 read=2
```

**Đọc đúng:**

- `shared hit=4`: số lần truy cập buffer block mà block đã có trong PostgreSQL shared buffers theo bộ đếm tương ứng.
- `shared read=2`: số block accesses cần đọc vào shared buffers từ tầng dưới (có thể được OS filesystem cache phục vụ).
- Không phải “query này cache hit 4 lần, miss 2 request”, cũng không phải chắc chắn **2 lần đọc SSD vật lý**.
- Bộ đếm `BUFFERS` của các plan nodes có quy tắc cộng/hiển thị riêng; không suy từ một dòng plan rằng có đúng 6 trang **duy nhất** hay phép đo đã tách hoàn toàn mọi đường I/O.

`EXPLAIN ANALYZE` **thực thi query** để đo, không chỉ phân tích trên giấy. Với query ghi hoặc câu SQL đắt, cần môi trường/cách thử an toàn; bài này chỉ minh họa `SELECT`. Khi dùng production, cân nhắc sampling, quyền truy cập và tải thực nghiệm.

### Quan sát tỷ lệ hit ở cấp database

```sql
SELECT datname,
       blks_hit,
       blks_read,
       ROUND(
           100.0 * blks_hit / NULLIF(blks_hit + blks_read, 0),
           2
       ) AS shared_buffer_hit_pct
FROM pg_stat_database
WHERE datname = current_database();
```

`blks_hit` và `blks_read` là các bộ đếm **tích lũy** liên quan database buffer accesses. Nếu muốn đo một khoảng thời gian (trước/sau canary), lấy **delta giữa hai mẫu** với xử lý reset/restart phù hợp, không so hai tổng tích lũy rồi kết luận ngay hiệu quả trong năm phút.

\[
H_{\mathrm{buffer,interval}}=
\frac{\Delta blks_{\mathrm{hit}}}
{\Delta blks_{\mathrm{hit}}+\Delta blks_{\mathrm{read}}}.
\]

`NULLIF` tránh chia cho 0 khi chưa có accesses. Tỷ lệ cao **không có nghĩa** CPU DB thấp, query chạy ít hoặc data business đúng theo thời gian thực.

### Các góc nhìn khác

- `pg_stat_statements` (khi extension/cấu hình được bật) giúp xem những nhóm SQL có thời gian thực thi/tần suất cao. Đừng gắn raw tham số nhạy cảm vào telemetry.
- `pg_stat_io` trên phiên bản PostgreSQL có hỗ trợ cung cấp số liệu I/O theo context/object/backend; tên và cách diễn giải cột phải đối chiếu phiên bản.
- Query plan, row estimates, actual rows, loops, sorting/hash spills, temporary blocks và waits giúp phân biệt **CPU/planning/IO/network bottleneck**.
- OS/host disk read, memory pressure, filesystem cache và per-query latency vẫn phải được quan sát nếu bạn muốn kết luận về I/O vật lý.

**Chỉ số buffer hit dùng để hiểu database**, không thay thế phép đo DB QPS/query CPU khi tính lợi ích ứng dụng cache.

## 19. MySQL InnoDB: buffer pool hit cũng không phải SQL result hit

Với MySQL InnoDB, một cách quan sát khái quát là:

```sql
SHOW GLOBAL STATUS LIKE 'Innodb_buffer_pool_read%';
```

Trong các phiên bản/cấu hình có các counters tương ứng:

- `Innodb_buffer_pool_read_requests`: số yêu cầu đọc logic tới buffer pool.
- `Innodb_buffer_pool_reads`: số lần InnoDB cần đọc trang vì không tìm thấy trong buffer pool; không tự suy diễn đó là số lệnh SQL hoặc số block device I/O đã được đếm độc lập.

Một tỷ lệ tham khảo:

\[
H_{\mathrm{InnoDB}} \approx
1-\frac{\Delta\mathrm{Innodb\_buffer\_pool\_reads}}
{\Delta\mathrm{Innodb\_buffer\_pool\_read\_requests}}.
\]

Các counters có thể có semantics riêng theo phiên bản và cấu hình. Dùng **delta theo khoảng đo**, kiểm tra counter reset/uptime, workload và đừng gọi công thức này là “tỷ lệ kết quả SELECT được trả từ cache”.

Khi cần xem kỹ, tham khảo `SHOW ENGINE INNODB STATUS`, Performance Schema và metrics host/managed service phù hợp, nhưng không đọc chúng như một kho cached SQL result. Trong **MySQL 8.0, Query Cache kiểu cũ đã bị loại bỏ**; bật InnoDB Buffer Pool không làm một SQL query tự trả cached rows mà bỏ qua execution.

## 20. Quyết định tối ưu query trước khi bổ sung application cache

Một slow query không nhất thiết cần Redis. Hãy chẩn đoán bằng thứ tự thực dụng:

```mermaid
flowchart TD
    A[API/SQL chậm hoặc DB tải cao] --> B[Đo p95/p99, CPU, IO, waits]
    B --> C{Plan/index/query có vấn đề?}
    C -->|Có| D[Sửa index, SQL, projection, pagination]
    C -->|Không| E{Thiếu RAM/buffer pool hoặc IO path đắt?}
    E -->|Có| F[Đo working set, RAM, storage IO và cache behavior]
    E -->|Không| G{Kết quả tái sử dụng nhiều, cho phép stale?}
    G -->|Không| H[Giữ SQL/nguồn, tối ưu capacity hoặc read model]
    G -->|Có| I[Thử result cache app có key/TTL/version]
    D --> J[Benchmark lại]
    F --> J
    I --> J
    J --> K[Kiểm tra correctness, DB load, latency, cost]
```

### Dấu hiệu nên ưu tiên sửa SQL/DB

- `EXPLAIN` cho thấy full scan không cần thiết, selectivity kém, thiếu index hoặc join order bất lợi.
- Query trả quá nhiều cột/dòng dù chỉ hiển thị vài trường.
- Offset pagination rất sâu, sort/hash spill, temporary file và memory pressure.
- Buffer pool nhỏ hơn working set nóng và storage I/O cao; có thể tăng RAM/điều chỉnh database hiệu quả hơn tầng cache mới.
- Query cần **current committed state** hoặc permission tức thời, làm application caching rất phức tạp.
- Key query không tái sử dụng hoặc kết quả thay đổi liên tục.

### Dấu hiệu nên thử application cache

- Cùng bộ tham số được đọc lặp với tần suất lớn.
- Query tốn CPU do join/aggregate dù buffer pool đã warm.
- Đường mạng DB/ORM và connection pool là nút thắt đáng kể.
- Có hợp đồng stale cho phép, nguồn version/invalidation được xác định.
- Key cardinality và value size trong ngân sách.
- Có thể giới hạn cache stampede, đo tác dụng và rollback.

Một cache trước một SQL query rất kém có thể che triệu chứng khi hit nhưng **làm hệ thống dễ sập khi cache cold/failover**. Tối ưu index/SQL và thiết kế fallback trước khi phụ thuộc hoàn toàn vào cache.

## 21. Đo TCO và lợi ích tải nguồn đúng đơn vị

Một application cache có hit ratio 90% không chắc giảm 90% hóa đơn DB:

- Database node có thể là chi phí cố định không thể giảm ngay.
- Redis/Caffeine thêm RAM, CPU, network, replica, observability và on-call.
- Cache miss, warm-up, refresh, retry, invalidation cũng tạo DB requests.
- Truy vấn nặng và nhẹ có chi phí khác nhau.
- Cache hit tốt nhưng dữ liệu stale trái hợp đồng là **không hợp lệ**.

Mô hình khởi đầu:

\[
\begin{aligned}
Q_{\mathrm{DB,after}} &=
Q_{\mathrm{request\ misses}}+
Q_{\mathrm{background}}+
Q_{\mathrm{retries}}-
Q_{\mathrm{coalesced\ duplicates}},\\
\mathrm{Benefit} &=
\mathrm{ActuallyAvoidableDBCost}
-\mathrm{IncrementalCacheTCO}.
\end{aligned}
\]

Các thành phần phải được định nghĩa để không đếm trùng: tốt nhất là đo **DB queries thực sự**, phân nhóm nguyên nhân miss/refresh và đo CPU/I/O/network tương ứng. Đừng lấy DB node cost chia tổng requests rồi gọi đó là marginal cost nếu không thể scale down.

### Một ví dụ break-even minh họa

Giả sử result cache tránh được **2.000.000** lượt query tương đương/ngày, chi phí nguồn thật sự có thể tránh là **0,00002 USD/query**, và cache tăng thêm **60 USD/ngày**:

\[
\begin{aligned}
\mathrm{Savings} &=2{,}000{,}000\times0.00002=\$40/\mathrm{ngày},\\
\mathrm{NetBenefit} &=\$40-\$60=-\$20/\mathrm{ngày},\\
c_{\mathrm{break-even}} &=\$60/2{,}000{,}000=\$0.00003/\mathrm{query}.
\end{aligned}
\]

Các giá trị đều **giả định để học cách tính**, không phải báo giá dịch vụ. Có thể vẫn chọn cache để đạt SLO p99/khả năng chịu burst, nhưng phải ghi giá trị hiệu năng riêng, **không gọi −20 USD là tiết kiệm hóa đơn**.

## 22. Vận hành khi cache bị lỗi hoặc lạnh

Hệ thống cache có thể khỏe mạnh ở 95% hit nhưng tạo bão SQL sau khi Redis failover, Caffeine restart hoặc namespace generation chuyển:

```text
Normal:
  10.000 request/s → application valid hit 90%
  → khoảng 1.000 SQL query/s, chưa tính background.

Cold cache:
  10.000 request/s → application hit gần 0%
  → có thể gần 10.000 SQL query/s nếu không có coalescing.
```

Nếu DB đã được scale down nhờ cache, không thể mặc định chịu được 10 lần tải. Bộ bảo vệ nên gồm:

- **Single-flight** theo key trong JVM; nếu cần, coordination toàn cụm cho hot keys.
- **Bounded executor/connection pool/source semaphore** và queue hữu hạn.
- Retry có exponential backoff, jitter và deadline.
- Warm-up hot set có giới hạn thay vì nạp mọi key đồng thời.
- Stale serve **chỉ trong soft–hard deadline và đúng quyền**.
- Circuit breaker/fallback có giới hạn; tránh cho mọi request “bypass Redis → DB” đồng thời.
- Kiểm thử DB buffer pool cold/warm riêng với Redis/Caffeine cold/warm.

**Single-flight local không tự gộp request giữa 10 JVM.** Redis distributed lease có thể giảm refresh trùng nhưng vẫn có TTL/failover/worker cũ; data correctness cần version guard tại nơi ghi.

## 23. Kiểm thử có đối chứng: tránh nhầm nguyên nhân tăng tốc

| Scenario | Điều kiện | Kết quả cần quan sát |
| --- | --- | --- |
| **DB buffer cold, app cache off** | Dữ liệu chưa warm theo môi trường test | SQL p95, shared read, host I/O, CPU |
| **DB buffer warm, app cache off** | Chạy query lặp với cùng tham số | DB vẫn chạy SQL, buffer hit tăng, latency thay đổi |
| **App L1 warm** | Caffeine hit hợp lệ | SQL count và Redis GET không tăng cho lượt hit |
| **App L2 warm, L1 cold** | Redis hit | DB không chạy SQL cho lượt hit; L1 refill hợp lệ |
| **Plan reuse** | Prepared statement nhiều bind values | Phân biệt giảm planning với giảm execution |
| **Distinct query keys** | Nhiều filter/sort/page hiếm lặp | Admission/cardinality/eviction, lợi ích có thực không |
| **List membership change** | Insert/delete/re-rank row | Cached page/count không còn sai sau invalidation |
| **Commit vs cache fill** | Reader load gen41, writer commit gen42, reader put muộn | Guard chặn stale refill |
| **Replica lag** | Primary gen42, replica gen41 | Read yêu cầu gen42 không chấp nhận gen41 |
| **Tenant isolation** | Hai tenant cùng product ID/query | Không dùng trùng key/row-level permission |
| **Read-your-writes** | User update rồi GET qua instance khác | GET thấy ít nhất requiredVersion theo hợp đồng |
| **Redis failover** | L2 down hoặc mất state | DB không bị dồn tải không kiểm soát |
| **Caffeine scale-out** | Tăng instance, L1 cold đồng thời | Warm-up và source load có giới hạn |
| **DB buffer hit high nhưng CPU high** | Aggregate/join nhiều rows | Không kết luận hết bottleneck chỉ vì hit ratio cao |
| **DB memory pressure** | Thay working set / concurrency | Theo dõi evictions, host memory, query p99 |
| **App cache value lớn** | Payload lớn, nhiều L1 copies | Heap/GC/Redis memory/network không phá ngân sách |

### Một bộ metric tối thiểu

| Metric | Ý nghĩa |
| --- | --- |
| `eligible_api_reads_total` | Số request có cơ hội hit application cache |
| `app_cache_valid_hit_ratio` | Tỷ lệ hit đã qua TTL/version/permission validation |
| `l1_hit` / `l2_hit_given_l1_miss` | Xác định tải dừng ở tầng nào |
| `origin_sql_queries_by_reason` | Miss, refresh, warm-up, retry hoặc đối soát |
| `db_query_latency_p50/p95/p99` | DB execution thật còn tốn bao nhiêu |
| `db_cpu/active_connections/waits` | Có giảm nút thắt nguồn thực sự không |
| `db_buffer_hit/read_delta` | Page accesses từ shared cache hay đọc từ tầng dưới |
| `host_read_bytes/io_latency` | Có I/O vật lý/OS cache pressure không |
| `query_plan_time/execute_time` | Giảm planning khác giảm executor work |
| `app_cache_key_count/eviction/one_hit_wonder` | Cache có bị ô nhiễm bởi query hiếm lặp không |
| `app_cache_value_bytes/jvm_gc_pause` | Chi phí bản sao trong JVM |
| `source_generation_mismatch/stale_write_rejected` | Guard có từ chối candidate cũ không |
| `invalidation_commit_to_apply_lag` | Commit nguồn đến cache thôi trả bản cũ mất bao lâu |
| `api_latency_p95/p99/error_rate` | Trải nghiệm người dùng có tốt hơn không |

Không đưa raw SQL có literal PII, userId, token hoặc từng search text vào metric label cardinality cao. Dùng query fingerprint đã chuẩn hóa, cache namespace, endpoint class, tenant class, outcome và cấp shard/instance; chi tiết có thể nằm trong trace/log lấy mẫu có kiểm soát.

### Cẩn trọng với benchmark

- Bảo đảm traffic mix, hot-key distribution và read/write ratio giống nhau.
- Tách warm-up phase khỏi steady state; đo cả peak và cold/failure.
- Đừng quên test DB buffer warm dù application cache đã tắt, nếu muốn so sánh SQL execution vs page I/O.
- Thử nhiều lần và xem p95/p99, CPU, disk I/O, connection waits, không chỉ average latency.
- Nếu một số query chạy trên read replica, tách metric primary/replica và replication lag.
- Đừng dùng `EXPLAIN ANALYZE` trên câu ghi production có side effect mà không kiểm soát.

## 24. Bài tập thực hành: lựa chọn giữa index, buffer pool và Redis

Một Product API có 8 Spring instances, Caffeine L1 mỗi instance, Redis L2 chia sẻ và PostgreSQL Catalog làm nguồn chuẩn. Query list sản phẩm hỗ trợ tenant, category, sort, filter, page và locale. Đội vận hành nhận thấy:

- Traffic vào service: **10.000 request/giây**, chưa qua CDN.
- Application cache valid hit: **80%** tổng lượt đọc đủ điều kiện.
- Một request app miss chạy **một SQL query**.
- SQL query đụng trung bình **10 logical buffer accesses**.
- PostgreSQL shared buffer hit ratio theo block access: **95%**.
- Query aggregate vẫn chậm dù phần lớn data pages đã ở RAM.
- Sau mỗi lần cập nhật rank, nhiều trang kết quả có thể thay đổi.

**Yêu cầu:**

1. Vẽ Spring → Caffeine → Redis → PostgreSQL buffer pool → OS cache/storage.
2. Phân biệt một **result cache hit** với một **buffer page hit**: SQL có chạy hay không?
3. Tính SQL QPS còn lại, số shared buffer hits và shared reads theo mô hình; nêu rõ **đơn vị**.
4. Vì sao không thể nói 95% query requests đã được DB “trả kết quả từ cache”?
5. Nếu buffer pool hit 99,5% nhưng query `GROUP BY` vẫn tốn CPU, application result cache có thể tránh phần việc nào?
6. Nếu `EXPLAIN (ANALYZE, BUFFERS)` báo `shared hit=4 read=2`, có chắc 2 physical SSD reads không? Vì sao?
7. Viết SQL đọc `pg_stat_database` và cách dùng delta counters để tính ratio trong một khoảng thời gian.
8. Nêu sự khác biệt giữa plan cache, query result cache và materialized view. MySQL 8 còn Query Cache kiểu cũ không?
9. Thiết kế canonical key cho tenant/category/filter/sort/page/locale. Một query mới có filter khác được phép dùng key cũ không?
10. Writer đổi rank của một product: vì sao evict chỉ key page chứa product trước đó chưa chắc đủ?
11. Thiết kế generation hoặc version floor để chặn reader nạp result gen41 sau writer đã commit gen42.
12. Khi Caffeine instance B vẫn có result gen41, Redis đã chuyển gen42, yêu cầu đọc ít nhất gen42 phải xử lý thế nào?
13. So sánh hai phương án: tăng DB RAM/buffer pool và thêm Redis result cache; cần metric/cost nào để chọn?
14. Lập load test đồng thời có query hot, query one-hit wonder, DB buffer warm/cold, Redis outage và replica lag.
15. Nếu Redis lỗi làm SQL QPS tăng từ 2.000 lên 10.000, hãy đề xuất backpressure/source bulkhead và rollback có giới hạn.

**Gợi ý:** SQL QPS = 2.000; logical accesses = 20.000; shared hits = 19.000; shared reads = 1.000 mỗi giây theo giả định. Đây là **block accesses**, không phải 1.000 SQL miss hay 1.000 device I/O. Buffer pool cải thiện đọc page nhưng không tránh parse/execute SQL, trong khi application cache result hit có thể bỏ toàn bộ query với chi phí consistency/invalidation riêng.

## 25. Checklist thiết kế cache truy vấn

- [ ] Đã phân biệt cache result ở app, database buffer pool, OS page cache, plan cache và DB-native result cache.
- [ ] Không gọi PostgreSQL `shared_buffers` hoặc MySQL InnoDB Buffer Pool là global SQL query-result cache.
- [ ] Biết database buffer hit vẫn có thể phải parse/execute SQL và kiểm tra MVCC.
- [ ] Không suy shared block read đồng nghĩa physical device I/O nếu chưa đo OS/storage.
- [ ] Không cộng hit ratio request với hit ratio block access; mẫu số và đơn vị rõ.
- [ ] Có số SQL QPS, CPU, p95/p99, waits, physical IO và buffer-hit deltas trước khi tối ưu.
- [ ] Query plan/index/projection/pagination được xem xét trước khi thêm cache mới.
- [ ] Application cache result chỉ dùng ở workload có reuse đủ cao và stale policy hợp lệ.
- [ ] Key query có tenant, scope/permission, filter, sort, page/cursor, locale, currency và schema khi ảnh hưởng result.
- [ ] Query parameter được canonicalize an toàn; không cache mọi one-hit query không giới hạn.
- [ ] Value là DTO/snapshot bất biến, có `sourceVersion`/generation và hard deadline khi cần.
- [ ] Invalidation bao phủ **membership, sort order, page boundary và totalCount**, không chỉ row hiện tại.
- [ ] Có generation/version floor hoặc CAS chống stale refill sau commit.
- [ ] Caffeine L1 nhiều JVM được invalidate hoặc có kiểm tra version/TTL phù hợp.
- [ ] Có kế hoạch khi replica lag, Redis failover, source outage và cold cache.
- [ ] Cache stampede được giới hạn bằng single-flight, bounded executor và source bulkhead.
- [ ] Không coi `@Transactional` và `@Cacheable` tự tạo commit đồng thời giữa SQL và Redis.
- [ ] Không dùng cache stale để quyết định tồn kho, thanh toán, giá chốt đơn hoặc quyền cần hiện hành.
- [ ] Đã test kết quả query trước/sau INSERT/UPDATE/DELETE và concurrent read-fill race.
- [ ] Dashboard có app hit, DB execution, DB buffer accesses, source cost, stale rate và API p99.
- [ ] TCO tính Redis/Caffeine/replica/network/ops và **chi phí DB thực sự tránh được**, không chỉ phần trăm hit.

## Kết luận

**Cache ở ứng dụng lưu kết quả nghiệp vụ để có thể bỏ qua cả một SQL query; bộ đệm bên trong database chủ yếu giữ trang data/index để SQL vẫn chạy nhưng đọc page nhanh hơn.** OS page cache, plan cache, database-native result cache và materialized view còn là những cơ chế khác có semantics riêng. Vì vậy một PostgreSQL buffer hit ratio 99% không chứng minh SQL đã được bỏ qua, cũng không cho biết tiền database sẽ giảm khi thêm Redis. Hãy đo đúng đơn vị request, query, logical block và physical I/O; tối ưu plan/index trước, rồi chỉ cache kết quả query có khả năng tái sử dụng, key an toàn, chính sách độ mới rõ và cơ chế invalidation/version phù hợp. Caffeine, Redis và Spring Cache có thể giảm mạnh tải nguồn, nhưng dữ liệu giao dịch và các bất biến quan trọng vẫn phải được xác nhận tại nguồn có thẩm quyền.
