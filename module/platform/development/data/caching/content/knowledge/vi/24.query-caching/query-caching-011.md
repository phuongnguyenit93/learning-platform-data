# Xử lý cập nhật dữ liệu ngoài ứng dụng hoặc ngoài ORM

> **Module:** DATA_CACHING · **Chương:** Cache truy vấn
>
> Một cache truy vấn có thể đúng trong hàng nghìn lượt đọc và vẫn sai ngay sau một lệnh SQL được thực hiện bởi công cụ quản trị, ETL, job batch hoặc service khác. Nguyên nhân: nhiều chiến lược invalidation được gắn vào `save()`, `delete()`, `@Transactional` hoặc vòng đời entity trong ORM, trong khi dữ liệu nguồn **không chỉ thay đổi qua những đường đi đó**. Khi cập nhật đi đường vòng, kết quả SQL đã đổi nhưng Caffeine/Redis/Hibernate query cache có thể tiếp tục phục vụ snapshot trước đó.
>
> Bài học này tập trung vào **phát hiện, phân loại và xử lý thay đổi ngoài ứng dụng hoặc ngoài ORM để bảo vệ độ mới của kết quả truy vấn**. TTL, giới hạn dung lượng, cache key, cache stampede và đo lường vẫn quan trọng, nhưng không được nhầm “cache đang hit” với “cache có dữ liệu đúng”.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Liệt kê những đường ghi **không đi qua business service hoặc ORM**: SQL thủ công, migration, stored procedure/trigger, ETL, đồng bộ dữ liệu, service khác, native/bulk JPQL/SQL.
2. Giải thích vì sao `@CacheEvict`, JPA entity listeners, Hibernate first-level/second-level/query cache **không tự thấy mọi thay đổi từ bên ngoài**.
3. Xác định **phụ thuộc dữ liệu của một query-cache entry** và phân biệt invalidate entity key với invalidate kết quả filter, sort, pagination, count, aggregate.
4. Chọn cơ chế phát hiện thay đổi: ghi qua cổng chung, phát event/outbox, CDC từ DB log, polling/revision/watermark, TTL/hard age hoặc kết hợp.
5. Thiết kế invalidation trên **nhiều JVM/L1 Caffeine và Redis L2**, có retry, dedup, xử lý thứ tự, event lag và tình huống subscriber offline.
6. Tránh stale repopulation từ reader chạy trước commit nhưng put cache sau invalidation; hiểu revision/epoch/fencing và giới hạn của TTL.
7. Áp dụng Spring Data JPA, Spring Cache, Redis, SQL và code mẫu để minh họa bulk update, flush/clear và domain-versioned query key.
8. Viết bộ kiểm thử có external writer, transaction/CDC lag, race và quan sát **commit-to-visible**, p95/p99, source QPS, cache hit, outbox backlog.

**Câu hỏi trung tâm:** Nếu database vừa bị sửa bởi **một tác nhân không chạy code cache của ta**, làm sao mọi kết quả truy vấn đã lưu nhận biết rằng chúng có thể không còn hợp lệ?

## 2. Vì sao cache truy vấn đặc biệt dễ stale?

Một entity cache có thể lưu `product:982 -> Product(rev=8)`. Cache truy vấn có thể giữ **một tập kết quả** phụ thuộc nhiều row, nhiều bảng và điều kiện lọc:

~~~sql
SELECT p.id, p.name, p.price, c.name AS category_name
FROM products p
JOIN categories c ON c.id = p.category_id
WHERE p.tenant_id = :tenantId
  AND p.status = 'ACTIVE'
  AND p.price BETWEEN :minPrice AND :maxPrice
ORDER BY p.price, p.id
LIMIT :limit OFFSET :offset;
~~~

Một cache key hợp lệ phải phản ánh `tenantId`, `minPrice`, `maxPrice`, `limit`, `offset`, projection, sort, locale, authorization scope và schema version khi chúng ảnh hưởng kết quả. Nhưng ngay cả key **hoàn toàn đúng**, dữ liệu trong cache vẫn stale nếu source thay đổi:

| Thay đổi nguồn | Entry cache truy vấn có thể bị ảnh hưởng |
| --- | --- |
| `UPDATE products SET price=... WHERE id=982` | Trang cũ và trang mới khi thay đổi thứ tự/điều kiện price; aggregate/count |
| `UPDATE products SET status='INACTIVE'` | Mọi danh sách ACTIVE chứa product đó; count; search |
| `INSERT products (...)` | Danh sách, `COUNT(*)`, top-N và pagination ngay cả khi query trước không chứa ID mới |
| `DELETE FROM products WHERE id=982` | Danh sách có 982, tổng số bản ghi, số trang |
| `UPDATE categories SET name=...` | Mọi query projection có join category name |
| ETL cập nhật hàng nghìn product | Nhiều vùng/query keys; invalidate từng ID có thể không đủ |
| DB trigger tự đổi `updated_at`/status | Source thay đổi dù ứng dụng chỉ biết câu lệnh ghi vào bảng khác |

Điểm khó: **không thể chỉ xóa cache entry có ID của entity vừa sửa**, vì một row có thể mới **gia nhập** kết quả query mà trước đó nó không xuất hiện. Hơn nữa, một thay đổi có thể làm các bản ghi dịch chuyển giữa các trang.

### 2.1. Đường đọc và đường ghi ngoài ứng dụng

~~~mermaid
flowchart TD
    API["Spring API GET /products?filter=..."] --> L1["Caffeine L1: query result"]
    L1 -->|"Miss"| L2["Redis L2: query result"]
    L2 -->|"Miss"| DB[("Database / Search index")]
    DB --> L2
    L2 --> L1
    W1["JPA repository.save"] --> DB
    W2["ETL / batch SQL"] --> DB
    W3["DBA / migration / backfill"] --> DB
    W4["Service khác / stored procedure"] --> DB
    W5["Native SQL / JPQL bulk DML"] --> DB
    W1 -. "Có thể phát invalidation của app" .-> L2
    W2 -. "Không chạy AOP của app" .-> L2
    W3 -. "Không chạy AOP của app" .-> L2
    W4 -. "Không chạy AOP của app" .-> L2
    W5 -. "Không nhất thiết phát domain event" .-> L2
~~~

**Các mũi tên nét đứt là cảnh báo**, không phải bảo đảm: ngay cả `repository.save` chỉ invalidates nếu code thực sự tổ chức cơ chế đó đúng lúc, còn `@CacheEvict` trong một JVM không tự làm các JVM khác xóa Caffeine.

### 2.2. Ba dạng stale khác nhau

- **Stale value:** entry còn ID 982 nhưng tên/giá đã cũ.
- **Stale membership:** query “sản phẩm đang bán” còn ID đã inactive hoặc thiếu ID vừa active/insert.
- **Stale ordering/pagination/aggregate:** `ORDER BY`, `LIMIT/OFFSET`, `COUNT(*)`, SUM hoặc top-N không còn đúng dù một số row được hiển thị có field hiện hành.

Vì vậy tính đúng đắn của query-cache entry không chỉ là đúng giá trị từng entity: nó còn là **đúng tập phần tử, thứ tự và ngữ nghĩa truy vấn**.

## 3. Các nguồn cập nhật bên ngoài và phạm vi quan sát

| Nguồn thay đổi | Có đi qua Spring Cache interceptor? | Có đi qua vòng đời entity ORM? | Cách phát hiện cần xem xét |
| --- | --- | --- | --- |
| Service của ta ghi qua `@Transactional` + listener | Chỉ khi code thực sự gọi annotation qua proxy | Thường với entity operations phù hợp | Domain event/after-commit/outbox |
| `@Modifying @Query UPDATE ...` bulk JPQL | Không tự gọi `@CacheEvict` ở bean khác | Bulk DML có thể bỏ qua entity callbacks/persistence context | Evict chủ động + flush/clear + revision/event |
| `EntityManager.createNativeQuery("UPDATE ...")` | Không tự chạy code eviction | Không đi qua per-entity managed update lifecycle | Explicit invalidation hoặc CDC |
| `JdbcTemplate.update(...)` | Không tự làm Spring Cache eviction | Không đi qua JPA entity lifecycle | Application outbox/event hoặc CDC |
| Job ETL chạy bằng SQL/DB connector | Không | Không | CDC hoặc quy trình ghi chung/event/watermark |
| DBA chạy migration/backfill | Không | Không | Controlled invalidation theo dataset/epoch, CDC, maintenance runbook |
| Service khác dùng cùng DB | Không qua app này | Có thể có ORM riêng nhưng không phải ORM của ta | Contract event/outbox/CDC |
| DB trigger/stored procedure | Không | Entity listeners không phải DB trigger | CDC, DB audit/revision, xác minh dependency |
| Replication/import từ hệ khác | Không chắc | Không chắc | Change feed/watermark + reconciliation |

**Không đồng nhất:** “Có transaction” không có nghĩa “ORM biết mọi row bị sửa”; “có ORM” không có nghĩa “cache Spring được invalidated”; “có Redis chia sẻ” không có nghĩa “mỗi L1 ở các pod đã hết stale”.

### 3.1. Tình huống cốt lõi

~~~text
t0  Redis query cache: activeProducts(tenant42,page0) = [982, 983, 984].
t1  ETL chạy trực tiếp: UPDATE products SET status='INACTIVE' WHERE id=982.
t2  DB COMMIT thành công.
t3  API nhận cùng query key -> Redis HIT [982, 983, 984].
t4  Hibernate/Spring không có method ghi nào của API được gọi.
~~~

Kết quả t3 sai membership dù Redis hoạt động bình thường, TTL chưa hết và hit rate tăng. **Đó là lỗi của hợp đồng cache invalidation**, không phải lỗi SQL query hay lỗi mạng.

## 4. ORM quản lý những gì và không quản lý những gì?

### 4.1. First-level cache của JPA/Hibernate

`EntityManager`/Hibernate `Session` có **persistence context (first-level cache)** giữ các managed entities trong một đơn vị công việc. Nó giúp bảo đảm identity và dirty checking trong session, nhưng **không tự nhận** mọi thay đổi xảy ra ở database sau khi entity được load.

~~~java
@Transactional
public void staleManagedEntityExample(Long productId) {
    Product product = entityManager.find(Product.class, productId);
    // Tại đây product.status có thể là ACTIVE.

    // Giả sử một transaction khác commit status=INACTIVE.
    // entityManager.find lại cùng ID trong persistence context
    // vẫn có thể trả cùng instance đã quản lý.
    Product again = entityManager.find(Product.class, productId);
    // Không được mặc định again.status đã cập nhật.
}
~~~

Với yêu cầu đọc lại giá trị, có thể dùng `entityManager.refresh(entity)` hoặc `clear()` rồi đọc lại trong hoàn cảnh phù hợp; vẫn phải xét transaction isolation và nguồn replica. **`clear()` bỏ trạng thái managed trong persistence context, không hủy DB transaction, không xóa Redis/Caffeine và không sửa toàn bộ query cache**.

### 4.2. Hibernate second-level cache (L2)

Hibernate L2 có thể lưu entity state theo ID qua nhiều sessions theo cấu hình region/concurrency strategy. Một thay đổi DB được thực hiện **ngoài Hibernate SessionFactory đó** không tự gửi lệnh invalidation cho L2 của ứng dụng. Shared cache provider có thể thấy cùng key bị một writer khác xóa nếu được cấu hình/giao thức đúng, nhưng **không suy** chỉ vì hai ứng dụng đều dùng Hibernate là chúng chia sẻ trạng thái invalidation tương thích.

Nếu L2 giữ entity rev 7, nhưng query cache vừa trả danh sách ID hiện hành, bước materialize entity vẫn có thể lấy **nội dung cũ** từ L2. Và ngược lại, entity L2 được cập nhật không làm một cached list/filter/count result tự đúng membership.

### 4.3. Hibernate query cache không đồng nghĩa Spring Cache

| Công nghệ | Cache điều gì? | Phát hiện external write tự động? |
| --- | --- | --- |
| JPA persistence context | Managed entity và identity trong một session | Không có cơ chế tự động tổng quát |
| Hibernate L2 | Entity/collection state theo region | Không bảo đảm nếu writer ngoài Hibernate/provider coordination |
| Hibernate query result cache | Kết quả query theo param/region (cơ chế tùy phiên bản/provider) | Không bảo đảm external SQL/ETL được nhận biết |
| Spring `@Cacheable` với Caffeine | Kết quả method/projection tùy key | Không, cần TTL/invalidation/version |
| Spring `@Cacheable` với Redis | Kết quả method dùng chung giữa instances | Không tự biết DB thay đổi |
| HTTP/CDN cache | Representation GET/response metadata | Không biết DB row; phụ thuộc TTL/validator/purge |

Hibernate query cache thường dựa vào thông tin cập nhật của các query spaces/tables, chẳng hạn update timestamps cache/region tùy phiên bản, để biết query result có thể stale khi Hibernate **nhận biết** DML. Một job SQL ở hệ khác không tự cập nhật timestamp bookkeeping nội bộ của Hibernate. Do đó **không bật query cache Hibernate rồi giả external ETL đã được xử lý**.

### 4.4. Native SQL và synchronize query spaces

Hibernate có một số cơ chế khai báo query spaces/synchronized tables cho native queries để framework biết vùng dữ liệu liên quan khi flush/invalidate theo **đường do chính Hibernate quản lý**. Cơ chế này có thể hỗ trợ consistency bên trong một application, nhưng không biến SQL được DBA chạy ngoài process thành một Hibernate event.

**Cần phân biệt hai bài toán:** (a) Hibernate biết câu lệnh native/bulk DML do **application của chính nó** thực hiện, và (b) hoàn toàn không có code Hibernate của application nào tham gia external update. Bài toán (b) cần nguồn tín hiệu **ngoài interceptor ORM**.

## 5. Bulk JPQL/SQL trong ứng dụng cũng có thể “đi vòng” entity lifecycle

Ngay cả khi update chạy trong chính Spring Boot, những truy vấn cập nhật theo lô thường bỏ qua dirty checking/callback của từng entity.

~~~java
// ProductJpaRepository.java
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface ProductJpaRepository
        extends JpaRepository<ProductEntity, Long> {

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Query("""
        update ProductEntity p
           set p.status = :newStatus
         where p.tenantId = :tenantId
           and p.categoryId = :categoryId
        """)
    int changeStatusForCategory(
            @Param("tenantId") long tenantId,
            @Param("categoryId") long categoryId,
            @Param("newStatus") String newStatus);
}
~~~

### 5.1. flushAutomatically và clearAutomatically giúp đến đâu?

- `flushAutomatically=true` yêu cầu flush persistence context trước modifying query theo hành vi Spring Data JPA để giảm rủi ro thay đổi managed chưa đẩy xuống DB.
- `clearAutomatically=true` yêu cầu clear persistence context sau modifying query; hữu ích vì những managed entities cũ có thể không phản ánh bulk DML.
- Cả hai **không tự gọi `@CacheEvict` cho Redis/Caffeine, không phát domain event cho từng row và không clear mọi Hibernate query result cache**.
- Query update count cho biết số row bị ảnh hưởng theo semantics của database/query, không chỉ ra **mọi filter/page/aggregate keys** cần xóa.

Với optimistic locking/version của JPA, bulk DML không mặc nhiên làm entity version cập nhật như một entity update bình thường. Nếu dùng revision/fencing, phải thiết kế increment revision hoặc chuyển epoch một cách có chủ đích, không giả `@Version` sẽ xử lý hết.

### 5.2. @Transactional chưa phải invalidation policy

~~~java
@Transactional
public void archiveCategory(long tenantId, long categoryId) {
    repository.changeStatusForCategory(
            tenantId, categoryId, "ARCHIVED");
    // Nếu không có một cơ chế khác, Spring cache của query list
    // vẫn có thể giữ danh sách ACTIVE cũ.
}
~~~

Gắn `@CacheEvict(allEntries=true)` lên method này chỉ hữu hiệu khi caching advice thực sự chạy qua Spring proxy, chọn đúng manager/region và thời điểm evict **sau DB commit** phù hợp. Nếu một code path khác gọi update trực tiếp hoặc self-invocation bỏ qua proxy, vấn đề vẫn còn.

### 5.3. Transaction ordering và rollback

~~~text
BEGIN transaction
bulk UPDATE products ...
cache.evict(queryKey)      <- nếu xảy ra trước COMMIT
Reader miss -> DB đọc bản cũ từ transaction khác -> cache put rev cũ
COMMIT transaction
=> cache có thể stale dù đã xóa
~~~

Eviction nên được phát hoặc áp **sau successful source commit** khi bài toán chấp nhận eventual invalidation. Nhưng vẫn có race reader load rev cũ rồi put sau evict; xử lý bằng epoch/revision fence/hard age nếu cần hợp đồng mạnh hơn.

## 6. Bắt đầu từ dependency graph của kết quả truy vấn

Trước khi chọn công cụ invalidation, vẽ sơ đồ “bảng/field thay đổi → query nào phụ thuộc”.

| Cached query/result | Dependency | Những thay đổi có thể làm stale |
| --- | --- | --- |
| Product by ID | `products(id,name,status,price)` | UPDATE/DELETE entity, schema/projection |
| Active products by category | `products(status,category_id)`; join `categories` nếu dùng tên | INSERT/DELETE, đổi status/category/name |
| Product search page | Price/name/category/ranking/index snapshot | Đổi field filter/sort, thêm/xóa, lag search index |
| Count active products | Tập rows match predicate | INSERT/DELETE, đổi status |
| Aggregate revenue report | `orders`, `order_items`, currency rates | Import order, refund, bulk status correction |
| Top-N recommendations | Features, scoring model/version, activity events | Feature ETL, model deploy, score recompute |

### 6.1. Membership invalidation khó hơn xóa theo ID

Một filter `status=ACTIVE AND price<100` có cache kết quả [A,B]. Writer đổi C từ 101 xuống 99; **C chưa nằm trong [A,B] trước đó**, vì vậy một reverse index từ cached result tới ID xuất hiện không nhận ra entry này cần invalidation. Muốn chính xác cần biết **query predicate** có thể bị ảnh hưởng bởi cả giá trị cũ và giá trị mới, hoặc invalidate theo vùng dependency/epoch rộng hơn.

### 6.2. Pagination có tác động dây chuyền

~~~text
Page 0: [A, B, C]  ORDER BY price
Page 1: [D, E, F]
External INSERT X có giá nhỏ nhất
Page 0 mới: [X, A, B]
Page 1 mới: [C, D, E]
~~~

Không thể chỉ invalidate “trang có X” vì X trước đó không thuộc trang nào. Tất cả trang liên quan có thể đổi thứ tự/thành viên; cache key theo page index vẫn **đúng cú pháp** nhưng body cũ.

### 6.3. Chọn granularity theo tác động

- **Exact entity keys:** phù hợp lookup by ID.
- **Tenant/category/dataset epoch:** phù hợp list/filter/sort/count phụ thuộc cùng bộ dữ liệu.
- **Search-index generation:** phù hợp truy vấn dựa vào index được rebuild/publish.
- **Full region clear:** chỉ khi phạm vi quá rộng và chấp nhận miss storm/cost.
- **Hard TTL:** giới hạn stale khi event có thể mất; không tự cho read-after-write tức thì.

**Nguyên tắc:** Không cố “xóa đủ mọi query keys” nếu cardinality/filter combinations khiến việc liệt kê không khả thi; hãy tìm **đơn vị version mà mọi truy vấn thuộc cùng dataset có thể tham chiếu**.

## 7. Những chiến lược nhận biết external write

Không có một giải pháp phù hợp tất cả. Lựa chọn phụ thuộc **ai sở hữu DB, số đường ghi, freshness SLO, tần suất cập nhật, chi phí change feed và độ tin cậy cần thiết**.

| Chiến lược | Phát hiện external writer? | Độ trễ/cost | Giới hạn quan trọng |
| --- | --- | --- | --- |
| **Bắt buộc ghi qua một application service** | Có nếu mọi writer tuân thủ | Có thể evict sau commit khá nhanh | DBA/ETL/triggers có thể bỏ qua; cần governance |
| **Writer phát event riêng** | Có với writer phát đúng | Event latency, phụ thuộc broker | Không atomic với DB commit nếu phát riêng; missed event |
| **Transactional outbox** | Có nếu writer ghi outbox cùng transaction | Worker poll/stream + delivery lag | External SQL không ghi outbox thì **không được thấy** |
| **CDC từ WAL/binlog/DB change log** | Thường có với các DML được DB log ghi nhận | Vận hành connector, broker, lag | Cần coverage, quyền DB, bootstrap, schema/DDL handling |
| **DB trigger ghi change table** | Có với những thay đổi trigger bao phủ | Overhead transaction + consumer | DDL/disable trigger, batch performance, ops risks |
| **Polling revision/watermark** | Có nếu nguồn cập nhật revision đáng tin | Poll overhead và stale window | Không thấy thay đổi không cập nhật marker; timestamp và delete caveats |
| **TTL/hard expiry** | Không cần phát hiện thay đổi | Dễ vận hành, luôn có stale window | Không đảm bảo độ mới tức thì; source QPS burst |
| **Bypass cache cho đường nhạy** | Không cần invalidate cache tại điểm quyết định | Nguồn load/latency cao hơn | Chỉ nên dùng theo business contract |

Trong hệ thống thực, thường **kết hợp**: event/outbox hoặc CDC để giảm stale nhanh, version/epoch để tránh invalidation race, TTL làm giới hạn dự phòng, và đọc nguồn khi nghiệp vụ yêu cầu mạnh.

### 7.1. Khi có quyền kiểm soát tất cả writers

Nếu mọi thay đổi bắt buộc đi qua một API ghi chuẩn, service có thể:

~~~text
BEGIN DB transaction
UPDATE affected tables
INSERT outbox event {dataset,tenant,revision,...}
COMMIT
Outbox worker publish/evict affected cache scope
~~~

Đây là tuyến đơn giản để kiểm toán. Nhưng quy ước “mọi người hãy nhớ gọi API này” **không chống lại** DBA chạy SQL ngoài app, external migration tool hoặc job legacy. Nếu chúng vẫn tồn tại, phải có kiểm soát quy trình hoặc kênh quan sát nguồn dữ liệu chung.

### 7.2. Khi nhiều hệ thống cùng ghi DB

CDC có ưu điểm rằng thay đổi được quan sát từ **nguồn DB log** sau khi transaction commit, thay vì hy vọng từng application tự gửi event. Với RDBMS hỗ trợ log-based CDC, một connector có thể đọc WAL/binlog/redo/change stream rồi chuyển bản ghi thay đổi vào broker/consumer. Không coi CDC là “trigger của Hibernate”: nó nằm ngoài ORM.

### 7.3. Không lạm dụng TTL làm bằng chứng

`expireAfterWrite(30s)` trong Caffeine hoặc Redis `SET EX 30` giới hạn một entry cache tồn tại từ lần write đó (trừ cơ chế refresh/ghi lại), **không bắt buộc** 30 giây sau DB commit thì mọi client nhận dữ liệu mới. Nếu loader sau expiry lại đọc **replica stale**, entry mới có thể lưu dữ liệu cũ thêm một TTL nữa. Nếu cùng key bị refresh liên tục hoặc GET qua HTTP/CDN còn fresh, stale window cần đo qua tất cả tầng.

### 7.4. Ghi nhận coverage, không chỉ “đã bật CDC”

Mỗi bảng/collection liên quan đến cached query cần biết:

- Writer nào cập nhật? DB primary nào và replication/topology nào?
- CDC bắt được UPDATE/INSERT/DELETE/DDL cần thiết không?
- Có trigger/stored procedure, table partition swap, truncate, ETL bulk load, view/materialized view refresh mà connector không biểu diễn thành row changes như dự kiến không?
- Event có old/new field đủ để chọn dependency scope không? Nếu không, phải invalidate vùng rộng hơn.
- Khi connector dừng lâu, log retention còn đủ để resume? Khi không đủ phải **resnapshot + epoch invalidate**.

## 8. Transactional outbox: tốt cho write path hợp tác, chưa đủ cho mọi external writer

### 8.1. Ghi ý định invalidation trong cùng DB transaction

~~~sql
BEGIN;

UPDATE products
   SET price = 89.00,
       revision = revision + 1
 WHERE tenant_id = 42 AND id = 982;

INSERT INTO cache_invalidation_outbox (
    event_id, tenant_id, dataset, entity_id, event_type,
    created_at
) VALUES (
    '01J-EXAMPLE-ID', 42, 'product_catalog', 982,
    'PRODUCT_CHANGED', CURRENT_TIMESTAMP
);

COMMIT;
~~~

Đây là SQL minh họa, không áp dụng nguyên văn cho mọi RDBMS. Trong một transaction DB thành công, **row update và outbox row cùng được commit**; nếu rollback thì cả hai không xuất hiện. Worker sau đó đọc pending outbox và evict/increment epoch/publish event.

~~~mermaid
sequenceDiagram
    participant W as Cooperative Writer
    participant D as Source DB
    participant O as Outbox Worker
    participant C as Caching Tier
    W->>D: BEGIN + UPDATE products
    W->>D: INSERT outbox event
    W->>D: COMMIT
    D-->>W: Commit OK
    O->>D: Poll/stream committed outbox
    D-->>O: Event product changed
    O->>C: Invalidate key/scope + revision
    C-->>O: Applied / retryable error
    O->>D: Mark delivered or checkpoint
~~~

**Không nhầm:** Việc đã commit outbox không bảo đảm event lập tức đến mọi pod. Consumer có thể retry, lặp message hoặc fail sau khi xóa cache trước khi ACK. Các handler cần **idempotent** và có metric pending age.

### 8.2. Hạn chế khi ETL bypass outbox

~~~text
Service A: UPDATE + INSERT outbox -> consumer nhìn thấy.
ETL B:     UPDATE products trực tiếp -> không INSERT outbox.
~~~

Một outbox riêng **không tự nhìn thấy** transaction ETL B. Cần yêu cầu ETL ghi change event trong cùng transaction, hoặc đặt CDC/trigger/revision polling ở tầng DB để quan sát tất cả writes. Đây là chỗ dễ nhầm nhất khi đánh giá “đã dùng outbox nên mọi cache sẽ đúng”.

### 8.3. Snapshot và thứ tự event

Nếu consumer nhận sự kiện revision 42 trước revision 41 do retries/partitioning, không nên áp lần lượt một cách khiến reader quay về version 41. Với **eviction thuần túy**, xóa lặp thường chỉ thêm miss, nhưng cập nhật version metadata hoặc cache fill có thể gây regression. Đặt `eventId`, source revision/commit-order token có ngữ nghĩa tin cậy và xử lý các event cũ không làm giảm epoch.

**Quan trọng:** Một timestamp wall-clock lấy từ nhiều servers không phải số thứ tự giao dịch đáng tin; nếu cần ordering/fence, dùng revision/sequence được nguồn quản lý theo đúng đơn vị scope.

## 9. CDC: nhận thay đổi từ database thay vì từ ORM

CDC (Change Data Capture) đọc các thay đổi đã được DB ghi nhận, có thể truyền qua một hệ thống stream rồi chuyển thành **invalidation event**.

~~~mermaid
flowchart LR
    A["ETL / SQL script / ORM / Service khác"] --> DB[("DB primary + transaction log")]
    DB --> C["CDC connector"]
    C --> B["Durable change stream"]
    B --> N["Normalizer: table/row -> cache scope"]
    N --> E["Advance revision / invalidate Redis"]
    E --> F["Fan-out / reconcile Caffeine L1"]
    N --> M["Metrics + DLQ + checkpoint"]
~~~

CDC không cần biết một UPDATE đến từ `repository.save` hay `psql/mysql client` **nếu thay đổi đó được ghi nhận trong phạm vi mà connector quan sát được**. Nhưng CDC thường phát event **theo bảng/row**, không biết business dependency của cached query: vẫn phải viết **mapper từ change event sang affected query scopes**.

### 9.1. Cần xử lý đủ loại thay đổi

| Event DB | Hệ quả query cache |
| --- | --- |
| INSERT | Có thể thêm một entity vào filter/list, thay COUNT, top-N, page |
| UPDATE giá/status/category | Có thể đổi membership, order, projected fields, aggregate |
| DELETE | Entity cache và mọi list/count chứa/phụ thuộc entity |
| Cascade/trigger update | Phải xét bảng/row bị ảnh hưởng thực tế, không chỉ câu lệnh do app biết |
| Bulk import/rebuild | Có thể tạo nhiều event; thường nên coalesce theo dataset/epoch |
| Schema/DDL hoặc swap partition | Không mặc định row-level events bao phủ mọi thay đổi; cần runbook invalidate/rebuild |

Một change event có thể chỉ chứa một phần columns (tùy DB log config, schema và operation). Nếu thiếu **old category** khi product đổi category, mapper không thể biết chính xác cả scope cũ và mới; khi đó invalidate theo tenant/dataset rộng hơn thay vì suy đoán.

### 9.2. CDC không tự đảm bảo exactly-once end-to-end

Connector có thể restart và phát lại event; consumer có thể apply rồi crash trước khi checkpoint, hoặc process event đến muộn. Dùng idempotent invalidation và monotonic version advance theo nguồn. Nếu một pipeline “event received” nhưng chưa “cache applied” được checkpoint sớm, event có thể mất tác động.

Thiết kế khả năng phục hồi cần trả lời: **event nào là last applied**, backlog lớn nhất bao nhiêu, khi CDC lag vượt stale SLO thì API làm gì, và làm sao resnapshot nếu log cũ đã bị retention xóa?

### 9.3. Không đẩy raw PII vào event không cần thiết

Cache invalidation thường chỉ cần `tenantId`, `dataset`, `entityId`, `revision/commit token`, event ID và affected scope. Không sao chép full user profile/order/payment payload vào broker nếu không cần. Giới hạn quyền đọc CDC, mã hóa và redaction logs; một connector đọc DB log có thể nhìn thấy nhiều bảng nhạy.

## 10. Polling, revision và watermark khi chưa thể triển khai CDC

Nếu không có CDC hoặc broker, có thể kiểm tra một **revision/watermark** của dataset theo chu kỳ. Cách này đặc biệt hữu ích khi dữ liệu xuất bản theo batch hoặc ứng dụng có stale budget cho phép.

### 10.1. Dùng dataset revision thay vì max(updated_at) mù quáng

~~~sql
CREATE TABLE dataset_revision (
    tenant_id BIGINT NOT NULL,
    dataset_name VARCHAR(80) NOT NULL,
    revision BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, dataset_name)
);
~~~

Mỗi transaction thay đổi dataset đồng thời cập nhật revision:

~~~sql
BEGIN;
UPDATE products
   SET status = 'INACTIVE'
 WHERE tenant_id = 42 AND id = 982;

UPDATE dataset_revision
   SET revision = revision + 1
 WHERE tenant_id = 42
   AND dataset_name = 'product_catalog';
COMMIT;
~~~

Trên production phải kiểm tra tồn tại row revision, điều kiện transaction, contention/hot row, numeric overflow, read isolation và khả năng các writers **thực sự tuân thủ** việc tăng revision. Với cập nhật số lượng lớn, tăng một lần theo batch/transaction có thể tốt hơn mỗi row, nhưng chỉ nếu semantics phù hợp.

### 10.2. Polling chỉ đúng khi marker đáng tin

~~~text
Poll lúc 10:00:00 -> revision 41
External ETL COMMIT lúc 10:00:03 -> revision 42
Poll kế tiếp lúc 10:00:10 -> thấy 42
Ứng dụng chuyển cache namespace hoặc evict.
~~~

Nếu polling mỗi 10 giây, **thời gian phát hiện** có thể xấp xỉ thời gian poll cộng lag của metadata read, nhưng một reader có thể giữ snapshot stale lâu hơn nếu L1 lưu revision cũ, event propagation trễ hoặc loader đọc replica stale. Muốn có bound chính xác phải xét toàn tuyến.

### 10.3. Vì sao MAX(updated_at) không luôn phát hiện đủ?

- `DELETE` row mới nhất có thể khiến `MAX(updated_at)` **giảm**, hoặc một delete row cũ không làm max thay đổi.
- ETL cập nhật field nhưng **không sửa updated_at**.
- Timestamp có độ phân giải giây nên hai update trong cùng giây không thể phân biệt.
- Trigger, migration hoặc restore có thể ghi timestamp cũ.
- Replica lag làm query watermark đọc phiên bản cũ.
- Một bảng được join thay đổi nhưng watermark chỉ xem bảng products.
- Timezone/clock skew/transaction ordering khiến wall-clock không phải monotonic revision.

Do đó một **counter được transaction cập nhật hoặc CDC commit token** thường dễ diễn giải hơn timestamp tự gắn ngoài contract. Nếu không bắt mọi writer cập nhật marker được, polling cần fallback invalidation định kỳ, reconciliation hoặc bỏ cache đối với phần dữ liệu nhạy.

### 10.4. Trade-off polling

| Thông số | Tăng poll frequency | Giảm poll frequency |
| --- | --- | --- |
| Stale detection latency | Có xu hướng giảm | Có xu hướng tăng |
| DB/metadata QPS | Tăng | Giảm |
| Số pod cùng poll | Có thể gây storm nếu không điều phối | Vẫn có eventual lag |
| Failure recovery | Phát hiện thay đổi trở lại nhanh hơn | Có thể chậm hội tụ |

Không cho hàng trăm pod cùng chạy một truy vấn nặng `SELECT MAX(updated_at) FROM huge_table` mỗi giây. Dùng revision row/index phù hợp, một producer polling có phân phối event, hoặc cache metadata được giới hạn **và có hard refresh deadline**.

## 11. Epoch/versioned query cache: chuyển namespace khi dataset đổi

Thay vì tìm và xóa hàng triệu query keys theo filter/page, có thể đưa **dataset epoch** vào query cache key. Khi thay đổi nguồn đã commit và epoch mới được phát, các query mới dùng namespace khác:

~~~text
Trước update:
  product-list:v3:tenant42:epoch41:filter-a1b2:page0:size20
  product-list:v3:tenant42:epoch41:filter-c3d4:page1:size20

Sau external COMMIT + epoch advance:
  product-list:v3:tenant42:epoch42:filter-a1b2:page0:size20
  product-list:v3:tenant42:epoch42:filter-c3d4:page1:size20
~~~

Old entries `epoch41` không cần bị xóa ngay để tránh trả stale **nếu mọi reader đã chọn epoch42 đúng cách**. TTL/capacity eviction sẽ loại bản cũ theo thời gian; điều đó có tác động memory cần đo.

### 11.1. Epoch có thể quản lý ở mức nào?

| Scope | Ưu điểm | Bất lợi |
| --- | --- | --- |
| Toàn hệ thống | Dễ đảm bảo invalidate rộng | Mỗi update có thể làm cold toàn bộ query caches |
| Theo tenant | Giảm ảnh hưởng cross-tenant | Tenant cực hot có thể tạo miss burst |
| Theo dataset/table group | Phù hợp queries cùng bộ dữ liệu | Join cross-dataset cần version vector hoặc epoch hợp thành |
| Tenant + category/partition | Ít key bị đổi hơn | Move entity từ category A sang B phải advance cả scope cũ và mới |
| Theo query fingerprint | Chính xác có thể tốt hơn | Theo dõi các query keys/dependencies rất tốn kém |

**Đừng tạo epoch quá hẹp nếu query phụ thuộc rộng.** Một query “top 10 toàn tenant” không thể chỉ phụ thuộc epoch của category 5; đổi product ở category 6 cũng có thể ảnh hưởng top 10.

### 11.2. Read epoch không tự có tính nhất quán mạnh

~~~text
t0 Pod A cache epoch=41 trong Caffeine.
t1 External writer COMMIT và DB epoch=42.
t2 Redis epoch=42 nhưng pod A vẫn hit Caffeine epoch=41.
t3 Pod A dùng query-key epoch41 -> trả list cũ.
~~~

Versioned key chỉ tốt khi **epoch selection** đáng tin. Nếu cache epoch ở L1 với TTL 30 giây, stale window có thể gần 30 giây ngay cả khi Redis query cache đã mới. Dùng hard TTL/refresh bound, CDC invalidation tới các pod, minimum revision từ client hoặc đọc authoritative epoch mỗi request khi thật sự cần guarantee mạnh.

### 11.3. Atomicity giữa external data update và epoch

Lý tưởng epoch advance nằm **cùng transaction nguồn** với DML. Nếu external writer commit DB rồi vài giây sau mới tăng epoch, có một cửa sổ query cache chưa chuyển namespace. Nếu epoch tăng **trước commit**, reader có thể load dữ liệu cũ dưới epoch mới. Nếu source không hỗ trợ atomic epoch, cần giao thức publish snapshot/dataset (staging → commit → switch active generation) với semantics rõ, hoặc chấp nhận eventual lag được đo.

### 11.4. Khi loader cũ nạp sau đổi epoch

Một loader bắt đầu với epoch41 rồi hoàn tất sau khi epoch42 được công bố:

~~~text
Reader A ghi vào key epoch41: list rev41
Reader B sau khi biết epoch42 chỉ hỏi key epoch42
=> A không thể làm ô nhiễm namespace epoch42.
~~~

Đây là lợi thế so với “DEL key rồi cache put”: loader chậm không tự ghi bản cũ vào key **đã chuyển version**. Nhưng nếu reader chọn epoch41 sau commit do cached epoch stale, nó vẫn có thể dùng bản cũ; versioning bảo vệ namespace, **không bảo đảm mọi reader biết version mới**.

### 11.5. Kế hoạch dọn old generations

Key epoch mới làm tăng số entry lưu đồng thời. Cần TTL, `maximumSize`/`maximumWeight`, Redis maxmemory/bộ nhớ, và kiểm soát tốc độ tạo epoch. Nếu ETL advance epoch hàng chục lần/giây, cache query không đủ thời gian đạt hit và churn có thể rất lớn; khi đó nên **coalesce theo commit batch/generation** hoặc cân nhắc không cache query dễ thay đổi.

## 12. Race sau commit: invalidate thành công vẫn có thể nhận query cũ

### 12.1. Race reader ghi lại bản cũ

~~~mermaid
sequenceDiagram
    participant R as Reader
    participant C as Redis Query Cache
    participant D as DB Primary
    participant W as External Writer
    R->>C: GET queryKey
    C-->>R: Miss
    R->>D: SELECT active products
    D-->>R: [A,B] (snapshot rev41)
    W->>D: UPDATE + COMMIT rev42
    W->>C: Invalidate queryKey
    C-->>W: Deleted / key absent
    R->>C: SET queryKey=[A,B] (rev41)
    Note over C: Cache chứa dữ liệu cũ sau invalidation
~~~

Một đường invalidation “sau commit” **vẫn chưa đủ** nếu reader trước commit đang nạp source. Trường hợp này càng dễ xuất hiện với query tổng hợp 500 ms, page sâu và DB replica lag.

### 12.2. Tại sao SET NX hoặc đơn giản so sánh cache value chưa đủ?

`SET key value NX` chỉ yêu cầu key chưa tồn tại. Sau eviction, key vắng nên loader cũ rev41 có thể ghi vào đó. Ngay cả compare-and-set theo revision trong value hiện có cũng có giới hạn: nếu eviction xóa value chứa rev42, thông tin fence bị mất. Muốn ngăn ghi cũ một cách chặt chẽ cần **fence metadata không bị mất cùng entry**, versioned namespace hoặc kiểm tra revision nguồn.

### 12.3. Epoch fence cho cache fill

~~~text
Query request:
  1. Resolve current epoch E.
  2. Build query cache key with E.
  3. Cache miss -> read a snapshot for E (nếu có cơ chế hỗ trợ).
  4. Write result only into namespace E.
  5. Caller bảo đảm kết quả phục vụ đáp ứng freshness contract.

External writer:
  1. Commit data + advance epoch (nếu cùng transaction được).
  2. Notify consumers/invalidate cached epoch.
  3. New requests chọn E+1.
~~~

Đối với DB không cho snapshot read theo epoch, một loader bắt đầu với E rồi đọc data sau khi epoch đã E+1 có thể ghi **dữ liệu mới vào key cũ**. Điều này thường không tạo value stale trong namespace mới, nhưng không bảo đảm một snapshot đồng nhất nếu query có nhiều lần đọc không cùng transaction. Cần xác định mức isolation/read model.

### 12.4. Replica lag khuếch đại stale

~~~text
T0 DB primary COMMIT revision 42.
T1 CDC event được publish, cache epoch chuyển 42.
T2 Reader miss key epoch42, đọc từ DB replica vẫn revision41.
T3 Cache SET entry dưới epoch42 nhưng value rev41.
T4 Replica bắt kịp 42 sau 2 giây.
T5 Cache epoch42 có thể giữ rev41 đến TTL nếu không kiểm tra revision.
~~~

Điều này cho thấy **epoch đúng ở đường cache chưa đủ nếu loader đọc nguồn lagging**. Khi cần minimum revision, đọc primary, đợi replica bắt kịp theo token/watermark hoặc từ chối cache fill không đạt revision. Không tự coi TTL 60 giây là cận stale tính từ DB commit khi loader có thể nạp lại snapshot cũ.

### 12.5. Event reorder và monotonic update

Giả sử có event `revision=43` rồi `revision=42` đến muộn. Consumer **không được giảm** epoch 43 xuống 42. Một kiểm tra atomic monotonic ở source epoch store là cần thiết, nhưng semantics phải rõ: revision có phải tăng theo **cùng tenant/dataset** không, có bao giờ reset sau DB restore không, node failover có làm mất cập nhật không?

Ví dụ conceptual:

~~~text
currentEpoch = max(currentEpoch, incomingRevision)
~~~

Đây là nguyên lý chứ chưa phải một transaction Redis/DB đúng cho mọi topology. Nếu dùng Redis làm epoch store và Redis mất key sau failover, một event cũ có thể khởi tạo lại epoch thấp. Muốn bảo vệ mạnh, lưu epoch canonical ở DB/source hoặc có quy trình bootstrap/reconcile có fence đáng tin.

### 12.6. Query cache không phải nơi quyết định nghiệp vụ tuyến tính

Trang tìm kiếm có thể cho phép stale 5–30 giây; nhưng lệnh “bán nếu tồn kho còn”, “duyệt nếu role còn quyền”, “chuyển tiền nếu balance đủ” phải dùng atomic check/update ở nguồn có thẩm quyền. Cache truy vấn giúp giao diện nhanh, không thay thế transaction/isolation/optimistic locking của DB.

## 13. Ví dụ Spring: cached query theo tenant và dataset revision

Mẫu sau minh họa một query public product catalog. **Quan trọng:** Versioned query key chỉ đúng nếu có `DatasetVersionProvider` đọc epoch với freshness phù hợp. Đây là API minh họa trong project, không phải một interface có sẵn của Spring.

### 13.1. Model cho query key và result

~~~java
// ProductFilter.java - Java 17
public record ProductFilter(
        long tenantId,
        String category,
        String status,
        long minPriceCents,
        long maxPriceCents,
        String locale,
        int page,
        int size
) {
    public ProductFilter {
        if (tenantId <= 0 || page < 0 || size <= 0 || size > 100) {
            throw new IllegalArgumentException("Invalid query scope/page");
        }
        if (minPriceCents < 0 || maxPriceCents < minPriceCents) {
            throw new IllegalArgumentException("Invalid price range");
        }
    }
}

// ProductCard.java
public record ProductCard(
        long productId,
        String name,
        long priceCents
) {}

// ProductPage.java
import java.util.List;
public record ProductPage(
        List<ProductCard> items,
        long totalCount,
        long sourceRevision
) {}
~~~

`ProductPage` cần snapshot nhất quán cho cả `items` và `totalCount` nếu API cam kết hai trường cùng một phiên bản. Nếu repository chạy hai SELECT độc lập giữa các external commits, một page có thể có count không tương thích với items dù cache key đúng.

### 13.2. Chuẩn hóa query fingerprint

Không gộp filter bằng `toString()` tùy tiện khi strings có delimiter/Unicode/locale. Dùng canonical encoding có định dạng version, order trường cố định, giá trị đã normalize và hash hoặc dạng key cấu trúc có escaping rõ.

~~~java
// QueryFingerprint.java
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

public final class QueryFingerprint {
    private QueryFingerprint() {}

    public static String hash(ProductFilter filter) {
        String[] parts = {
                "product-query-v3",
                Long.toString(filter.tenantId()),
                filter.category().trim().toLowerCase(java.util.Locale.ROOT),
                filter.status().trim().toUpperCase(java.util.Locale.ROOT),
                Long.toString(filter.minPriceCents()),
                Long.toString(filter.maxPriceCents()),
                filter.locale().trim().toLowerCase(java.util.Locale.ROOT),
                Integer.toString(filter.page()),
                Integer.toString(filter.size())
        };
        StringBuilder canonical = new StringBuilder();
        for (String part : parts) {
            canonical.append(part.length()).append(':').append(part);
        }
        try {
            byte[] digest = MessageDigest.getInstance("SHA-256")
                    .digest(canonical.toString().getBytes(StandardCharsets.UTF_8));
            return HexFormat.of().formatHex(digest);
        } catch (NoSuchAlgorithmException impossible) {
            throw new IllegalStateException(impossible);
        }
    }
}
~~~

Ví dụ dùng **length-prefix encoding** (`length:value`) để hai chuỗi có ký tự phân tách không tạo cùng canonical input. Production vẫn cần validate null/Unicode normalization, đơn vị price và số trường query đầy đủ; `SHA-256` giảm chiều dài key, không thay thế kiểm soát privacy hay authorization. Nếu sort, cursor, projection, currency hoặc visibility ảnh hưởng kết quả, phải thêm chúng vào canonical form trước khi hash.

### 13.3. VersionedQuery và dữ liệu nguồn có ngưỡng revision

~~~java
// VersionedQuery.java
public record VersionedQuery(ProductFilter filter, long epoch) {}

// DatasetVersionProvider.java
public interface DatasetVersionProvider {
    // Chỉ được hứa "fresh" nếu nguồn epoch đáng tin:
    // primary hoặc version service có hợp đồng đồng bộ xác định.
    long currentCatalogEpoch(long tenantId);
}

// ProductQuerySource.java
public interface ProductQuerySource {
    // Query phải đọc nguồn đủ mới so với minimumEpoch
    // và trả items/count từ snapshot phù hợp.
    ProductPage findProducts(ProductFilter filter, long minimumEpoch);
}
~~~

`minimumEpoch` ở đây là **contract ứng dụng**, không phải tham số có sẵn của SQL hay Spring Data. Nếu query dùng read replica không có read-at-least-revision, implementation phải đợi replica bắt kịp, route về primary hoặc trả lỗi rõ khi không bảo đảm ngưỡng. Không cache kết quả của DB snapshot chưa đạt minimumEpoch dưới key của epoch mới.

### 13.4. Bean được Spring proxy để cache query

~~~java
// CachedCatalogQueryService.java
import org.springframework.cache.annotation.Cacheable;
import org.springframework.stereotype.Service;

@Service
public class CachedCatalogQueryService {
    private final ProductQuerySource source;

    public CachedCatalogQueryService(ProductQuerySource source) {
        this.source = source;
    }

    @Cacheable(
        cacheNames = "catalogQueries",
        key = "#p0.epoch() + ':' + " +
              "T(com.example.caching.QueryFingerprint).hash(#p0.filter())",
        unless = "#result == null"
    )
    public ProductPage load(VersionedQuery request) {
        ProductPage result = source.findProducts(
                request.filter(), request.epoch());
        if (result.sourceRevision() < request.epoch()) {
            throw new IllegalStateException(
                    "Source is older than requested query epoch");
        }
        return result;
    }
}
~~~

Tên package `com.example.caching` chỉ là ví dụ; thay bằng tên project. Trong Java, hai string literals trong annotation expression nối bằng phép `+` hằng có thể dùng được, nhưng cũng có thể đặt nguyên SpEL thành một literal duy nhất. Mọi source exceptions phải được phân biệt với NotFound/empty result; **không cache một trang trống giả từ lỗi DB**.

### 13.5. Facade lấy epoch rồi gọi qua cache proxy

~~~java
// PublicCatalogFacade.java
import org.springframework.stereotype.Service;

@Service
public class PublicCatalogFacade {
    private final DatasetVersionProvider versions;
    private final CachedCatalogQueryService cached;
    private final CatalogAccessGuard guard;

    public PublicCatalogFacade(
            DatasetVersionProvider versions,
            CachedCatalogQueryService cached,
            CatalogAccessGuard guard) {
        this.versions = versions;
        this.cached = cached;
        this.guard = guard;
    }

    public ProductPage list(ProductFilter filter, UserPrincipal caller) {
        // Chạy trước cache hit; tuyệt đối không đặt guard chỉ
        // bên trong @Cacheable body.
        guard.checkRead(caller, filter.tenantId());
        long epoch = versions.currentCatalogEpoch(filter.tenantId());
        return cached.load(new VersionedQuery(filter, epoch));
    }
}
~~~

`CatalogAccessGuard` và `UserPrincipal` là các abstraction minh họa cần do ứng dụng định nghĩa; chúng không phải class sẵn có của Spring. Với query public không cần auth, vẫn phải validate tenant scope và giới hạn input trước khi tính key.

**Vì sao hai bean?** Khi `PublicCatalogFacade` gọi `CachedCatalogQueryService` được Spring inject, cache interceptor mới có cơ hội chặn lời gọi qua proxy. Gọi `this.load(...)` trong cùng bean có thể bypass `@Cacheable` theo proxy mode thông dụng. Chương trình mẫu không tự xử lý query cache của Hibernate; đây là Spring Cache trên DTO `ProductPage`.

### 13.6. Trade-off: lấy epoch từ primary mỗi request

Nếu `currentCatalogEpoch` đọc DB primary mỗi request, cache query giúp tránh **truy vấn list nặng**, nhưng vẫn sinh **một metadata read rẻ** mỗi request. Có thể cache epoch vài giây, dùng CDC events cập nhật epoch L1 hoặc read-replica metadata, nhưng mỗi tối ưu như vậy phải **tính vào stale detection budget**.

Khi nguồn yêu cầu read-your-writes mạnh, bypass cached epoch hoặc lấy epoch token từ transaction vừa commit có thể cần thiết. Đừng quảng cáo “DB QPS bằng 0 trên cache hit” nếu mỗi request vẫn `SELECT revision`.

## 14. Cache key và DTO đúng không bảo đảm dependency đúng

### 14.1. Tránh query key không chuẩn hóa

Hai request cùng ý nghĩa:

~~~text
/products?category=desk&sort=price&page=0&size=20
/products?size=20&page=0&sort=price&category=DESK
~~~

Nếu filter thực sự case-insensitive và sort defaults tương đương, chúng nên có cùng canonical fingerprint **theo business semantics**. Ngược lại `sort=priceAsc` và `sort=priceDesc` phải khác key, cũng như locale/tenant/projection. Không chuẩn hóa bừa các giá trị mà database coi khác nhau.

### 14.2. Một tên cache, hai kiểu dữ liệu là rủi ro

Không dùng `catalogQueries` cho cả `List<ProductCard>` và `CountResult` với key hash trùng nhau; Redis deserialization có thể lỗi hoặc trả sai kiểu, Caffeine có thể trả value lẫn lộn. Tách cache name hoặc thêm `queryType/projection/schemaVersion` vào fingerprint, kèm typed serializer và TTL phù hợp.

### 14.3. Chặn cardinality cao và query cache pollution

Một API tìm kiếm tùy ý có thể nhận hàng triệu tổ hợp filter/pagination. Nếu mỗi request tạo key gần như duy nhất, hit rate thấp, Redis memory và Caffeine eviction bị lấp bởi entry không bao giờ dùng lại. Đo **unique query fingerprints/window**, reuse frequency, top-N hot keys và value size; có thể cache chỉ các query phổ biến hoặc tập query chuẩn, không cache deep pages, hoặc dùng TTL ngắn cho query ad hoc.

### 14.4. Value immutable và snapshot content

Trong Caffeine, lưu một mutable `List<ProductCard>` rồi caller thay đổi danh sách sẽ làm cache state bị sửa mà không cần DB write. Dùng immutable DTO và defensive copy như `List.copyOf(items)` khi contract cho phép. Nếu một page chứa reference tới JPA managed entities, session đóng/lazy loading/field mutation có thể làm cache không ổn định; cache **DTO đã map và detached**, không giữ persistence context.

### 14.5. Serialization và schema migration

Redis cache có thể tồn tại qua rolling deployment. Một pod v3 đọc cached query DTO của v2 có thể không hiểu schema. Dùng key namespace `query:v3`, schema-aware serializer, TTL cleanup và version coordination; event invalidation phải biết scope/version. Không giữ một key cũ vô hạn chỉ vì digest của filter vẫn giống.

## 15. Caffeine L1, Redis L2 và invalidation trên nhiều pod

Giả sử hệ thống có 20 Spring Boot pods, mỗi pod dùng Caffeine L1 để giữ query results nóng và cùng truy cập Redis L2.

~~~mermaid
flowchart TD
    W["External SQL / ETL"] --> DB[("DB primary")]
    DB --> CDC["CDC / revision feed"]
    CDC --> E["DatasetChanged tenant42 epoch42"]
    E --> R["Redis L2 query epoch/state"]
    E --> Q["Event log / fan-out + reconciliation"]
    Q --> A["Pod A: Caffeine L1"]
    Q --> B["Pod B: Caffeine L1"]
    Q --> C["Pod C: Caffeine L1"]
    R --> A
    R --> B
    R --> C
~~~

### 15.1. Xóa Redis không tự xóa Caffeine

Khi external writer commit, invalidation ở Redis xóa L2 nhưng `@Cacheable` ở pod B có thể hit ngay Caffeine và **không hỏi Redis**. Những cơ chế giải quyết:

- TTL/hard age của L1 chặt hơn freshness budget nếu business cho phép.
- Durable event log/outbox/CDC consumer để từng pod nhận namespace epoch mới, có checkpoint/catch-up.
- Pub/Sub cho low-latency hint **kèm cơ chế dự phòng** (TTL/revision/periodic reconciliation), không chỉ Pub/Sub.
- Đọc canonical epoch trong request khi cần mức bảo đảm chặt hơn, chấp nhận metadata read overhead.
- Không lưu một số query nhạy ở L1 nếu không có invalidation mạnh.

### 15.2. Redis Pub/Sub không replay message bị bỏ lỡ

~~~text
Pod A: online, nhận invalidate tenant42 epoch42.
Pod B: mất mạng trong lúc publish, vẫn giữ epoch41.
Pod B: reconnect Pub/Sub, không tự nhận lại event epoch42.
=> Pod B có thể tiếp tục query key epoch41.
~~~

Không suy “subscriber reconnect thành công” đồng nghĩa mọi thay đổi lúc offline đã được áp. Phải có một **checkpoint/epoch reconciliation** sau reconnect hoặc khi hết hard TTL.

### 15.3. Redis keyspace notifications không phải CDC của DB

Redis keyspace notifications có thể báo key Redis bị SET/DEL/EXPIRED/evicted theo cấu hình, **không quan sát các SQL UPDATE xảy ra ở database**. Chúng cũng có thể dùng cơ chế Pub/Sub với giới hạn delivery/replay. Vì vậy không lấy Redis keyspace notification làm nguồn chính để phát hiện external DB writes.

### 15.4. CacheManager eviction trong một JVM

~~~java
// LocalCatalogInvalidator.java - cache local.
import org.springframework.cache.Cache;
import org.springframework.cache.CacheManager;

public final class LocalCatalogInvalidator {
    private final CacheManager localCacheManager;

    public LocalCatalogInvalidator(CacheManager localCacheManager) {
        this.localCacheManager = localCacheManager;
    }

    public void invalidateQueryRegion() {
        Cache cache = localCacheManager.getCache("catalogQueries");
        if (cache != null) {
            cache.clear(); // Chỉ scope của manager được chọn.
        }
    }
}
~~~

Nếu `localCacheManager` là Caffeine của pod A thì `clear()` chỉ ảnh hưởng **pod A**. Nếu là Redis manager, clearing một vùng trên shared Redis có thể phải scan/xóa rất nhiều keys; không tự là atomic, có thể tạo source miss storm. Không dùng `allEntries=true` trên vùng query khổng lồ như công cụ mặc định cho từng UPDATE nhỏ.

### 15.5. Monotonic revision update từ CDC

Nếu change event chứa một revision **đơn điệu theo tenant/dataset** đủ tin cậy, consumer có thể áp theo quy tắc “không bao giờ giảm”:

~~~lua
-- KEYS[1] = redis epoch key cho một dataset/tenant
-- ARGV[1] = incoming monotonic epoch từ source
local current = redis.call('GET', KEYS[1])
local incoming = tonumber(ARGV[1])
if incoming == nil then
    return redis.error_reply('Invalid revision')
end
if current == false or incoming > tonumber(current) then
    redis.call('SET', KEYS[1], ARGV[1])
    return 1
end
return 0
~~~

Script minh họa tính atomic **trên một key ở một Redis primary**. Nó không biến Redis thành canonical source revision: Redis failover có thể mất bản cập nhật vừa ACK, CDC event có thể đến muộn, và `tonumber` kiểu số thực có giới hạn biểu diễn chính xác với integer rất lớn. Production nên dùng revision trong miền số an toàn/so sánh phù hợp, có bootstrap từ DB authority và reconciliation khi mất state. Không dùng client timestamp từ nhiều server làm fence.

### 15.6. Một invalidation có thể đồng thời làm cache cold ở mọi pod

Clear toàn L1 + L2 hoặc advance epoch cho dataset hot khiến hàng nghìn queries miss đồng thời. Dùng Caffeine single-flight theo key trong một JVM, Redis coordination nếu đủ bằng chứng cần, source bulkhead/rate limit, warmup có kiểm soát và retry budget. **Không ưu tiên hit rate đến mức chấp nhận dữ liệu cũ quá SLA**, nhưng cũng không xóa rộng không cần thiết làm nguồn hỏng.

## 16. Quy trình thay đổi dữ liệu ngoài ORM có kiểm soát

Một DBA migration hoặc ETL import nhiều sản phẩm nên có **runbook** đi kèm chiến lược cache, không phải chỉ “chạy SQL rồi chờ TTL”.

### 16.1. Trước khi chạy batch/backfill

1. Xác định **bảng/partition và các trường** sẽ sửa, gồm triggers/cascades và search-index/materialized views liên quan.
2. Lập dependency matrix cho query-cache names/tenant/dataset và HTTP/CDN caches nếu output được công khai ở các tầng đó.
3. Xác nhận CDC/outbox/polling có thấy kiểu thao tác thực sự dùng (UPDATE, MERGE, TRUNCATE, partition swap, index rebuild).
4. Đo baseline: API p95/p99, L1/L2 hit/miss, DB QPS, replica lag, event lag, cache memory và freshness violations.
5. Lập quyết định: invalidate từng key, advance tenant/dataset epoch hay clear vùng; ước lượng cold miss/load sau đó.
6. Thử trên staging với dữ liệu và số pod tương tự, có snapshot/rollback/source recovery plan.

### 16.2. Trong lúc import

~~~text
ETL bắt đầu
  |
  +-- Import vào staging tables / transaction boundaries rõ
  +-- CDC/outbox/revision coverage hoạt động?
  +-- Nếu publish snapshot theo lô, chưa cho API thấy một nửa dataset
  +-- Quan sát replication lag và query/read consistency
  +-- Không tùy tiện clear cache hàng nghìn lần theo từng row
  +-- Có backpressure cho CDC consumer và source fallback
~~~

Nếu có quy trình **staging → validate → publish generation**, có thể giảm hàng nghìn lần invalidation nhỏ thành một lần advance epoch sau khi generation mới đã sẵn sàng. Nhưng nếu SQL sửa trực tiếp nhiều transaction live, readers có thể quan sát dữ liệu **trung gian**; cần quy định liệu nghiệp vụ chấp nhận hay không và dùng source snapshot/publish mechanism phù hợp.

### 16.3. Sau COMMIT/publish

- Xác minh dataset revision/CDC offset đi tới mốc mong đợi, không chỉ “job exit code = 0”.
- Xác minh Caffeine L1 và Redis L2 hội tụ trên **nhiều pods**, không chỉ query một endpoint một lần.
- Kiểm tra representative queries: ID lookup, filtered list, count, sort, page0/pageN, aggregate, cross-tenant isolation.
- Đối chiếu query result với DB/source snapshot sau commit và search index khi có eventual indexing.
- Quan sát source QPS/queue/retry khi cache cold, không chạy warmup thiếu giới hạn.
- Kiểm tra HTTP/CDN invalidation nếu cached query được trả thành HTTP representation; Redis xóa xong không có nghĩa browser đã hết TTL.
- Ghi nhận commit-to-visible lag, thay đổi schema, số events, pending backlog, các keys còn stale và hành động phục hồi.

### 16.4. Nếu CDC connector dừng giữa batch

Không đánh dấu “cache đã mới” khi chưa biết connector đã bắt kịp source. Nếu log retention vẫn còn, resume từ checkpoint và đối chiếu mốc commit; nếu mất dữ liệu log hoặc event mapping thay đổi, **resnapshot/reconcile/advance generation** theo một runbook đã thử. API nhạy có thể route về nguồn hoặc fail closed trong lúc đồng bộ, thay vì tiếp tục tin L1 cũ.

## 17. Đo lường: từ external commit đến query result đúng

Một cache query có thể đạt 99% hit nhưng giữ giá trị không đúng trong 20 phút. Chỉ số then chốt cần chuyển từ “cache đã hoạt động” sang “**cache có phù hợp với hợp đồng độ mới**”.

### 17.1. Định nghĩa commit-to-visible theo query scope

~~~text
T0: External writer COMMIT revision 42 tại DB primary.
T1: CDC/outbox/poller nhận biết sự kiện.
T2: Consumer advance epoch / evict Redis query region.
T3: Các pods Caffeine L1 cập nhật hoặc hết hard age.
T4: Một GET phù hợp ở từng pod trả result thỏa minimum revision 42.

commit_to_visible = T4 - T0
~~~

**T4 cần một định nghĩa đo lường cụ thể.** Với query membership, không đủ kiểm tra một `ProductCard.revision`; phải so **query result set, count, order hoặc materialized snapshot generation** theo dataset revision. Nếu các pods không nhận requests, cần chủ động probe để đo convergence chứ không suy “đã không thấy stale” từ việc không có samples.

### 17.2. Metrics cần tách theo tầng

| Nhóm | Chỉ số | Vấn đề được phát hiện |
| --- | --- | --- |
| External updates | Committed changes/batches, affected tenant/dataset, revision | Nguồn nào đã thay đổi và có mốc kiểm tra không? |
| CDC/outbox/poller | Source commit→observed lag, connector backlog, oldest pending age | Có event thiếu, kẹt hoặc chậm? |
| Invalidation | Events processed, duplicate/old events, failures, target region | Consumer có áp đúng scope không? |
| Epoch | Current authoritative vs local epoch per pod, epoch regression attempts | Có L1 metadata giữ version cũ? |
| Query cache | Hit/miss, query fingerprint reuse, value bytes, entries, evictions | Cache có thực sự giảm tải không? |
| Source | DB query QPS, p95/p99, pool saturation, replica lag | Miss burst có quá tải source? |
| Correctness | Query result diff sampled, stale reads, commit-to-visible, read-your-writes violations | Cache có trả sai membership/order/count không? |
| Multi-layer | L1→L2→source route frequency, L1 age, Redis errors | L1 có che L2 mới hoặc DB đúng hơn không? |
| Application | API p95/p99, timeout, error, degraded paths | Người dùng chịu ảnh hưởng gì? |
| Bộ nhớ | Caffeine live heap/GC, Redis memory/keyspace, generation count | Old epochs có gây phình bộ nhớ không? |

**Tách hit và source load:** Một L1 miss có thể hit Redis L2, không chạm DB; một Redis miss có thể được 20 requests cùng key chia sẻ một loader; một refresh job có thể gọi DB dù HTTP request hit. Không đồng nhất `cache.missCount` với `sourceReads`.

### 17.3. Công thức thực hành

~~~text
L1 hit ratio  = L1 hits / (L1 hits + L1 misses)
L2 hit ratio  = L2 hits / số lượt truy cập thực tế tới L2
Source ratio  = DB query executions / API query requests
Event lag     = event applied time - source commit time
Stale rate    = stale sampled query results / checked sampled queries
~~~

Stale rate phải nêu rõ **sampling methodology** và tiêu chí đúng: compare theo source snapshot/version, không chỉ hash vài ID tùy ý. Đừng cố lấy full DB query result cho 100% requests production chỉ để đo; dùng sampling có giới hạn, canary queries và synthetic probes với tenant dữ liệu kiểm thử.

### 17.4. Nên có alerts theo ảnh hưởng

- CDC lag vượt stale budget của query-cache region.
- Source revision 42 nhưng một hoặc nhiều pods vẫn dùng cached epoch 41 lâu hơn hard age.
- Tỷ lệ query result mismatch tăng sau một ETL hoặc schema migration.
- Cache miss/source QPS tăng bất thường sau epoch advance hoặc region clear.
- Redis cache fill failures tăng, lỗi serializer/query key schema khi rolling deployment.
- L1/Redis memory tăng nhanh do quá nhiều old epoch generations.

Mục tiêu cảnh báo nên phân tầng theo nghiệp vụ, không cho “catalog UI stale 10 giây” cùng mức xử lý với “quyền truy cập bị thu hồi vẫn cho thao tác”.

### 17.5. Privacy và cardinality của metrics

Đừng dùng raw SQL, full query filter, productId, email, tenant ID có cardinality cao hay raw cache key làm nhãn Prometheus. Dùng `cache_name`, `dataset`, `layer`, `operation`, `event_type`, `error_class`, vùng partition hữu hạn và time bucket. Với incident cần truy vết key, dùng sampled traces với fingerprint hash, redaction và phân quyền.

## 18. Kiểm thử: phải có writer thực sự bypass ORM/invalidation

Một unit test gọi `productService.save()` rồi kiểm tra `@CacheEvict` **không chứng minh** hệ thống chịu được SQL ngoài ORM. Cần thử tác nhân cập nhật **không gọi service callback**, không dùng Spring entity lifecycle và không phát outbox tự động nếu chính đó là giả thuyết cần kiểm chứng.

### 18.1. Bài test đối chứng tối thiểu

~~~text
Setup:
  DB products: [A(active), B(active), C(inactive)].
  Cached query: ACTIVE -> [A,B].

Step 1: Spring GET ACTIVE -> cache miss -> [A,B].
Step 2: Spring GET ACTIVE -> cache hit -> [A,B].
Step 3: Connection/transaction khác chạy trực tiếp:
        UPDATE products SET status='ACTIVE' WHERE id=C;
        COMMIT;
Step 4: KHÔNG gọi Spring repository.save, @CacheEvict hay entity listener.
Step 5: GET ACTIVE khi chưa có CDC/revision/TTL -> có thể [A,B] cũ.
Step 6: Cho CDC/poller apply epoch mới.
Step 7: GET ACTIVE qua nhiều pods -> [A,B,C] đúng scope.
~~~

Bài test này quan trọng vì C **trước khi update không có trong cached result**; xóa cache “các IDs đã có trong danh sách” không giải quyết được.

### 18.2. Test external JDBC update qua connection thật

~~~java
// Ý tưởng trong integration test có DB/container tương ứng.
// External update dùng JdbcTemplate khác đường ORM service.
import org.springframework.jdbc.core.JdbcTemplate;

public final class ExternalSqlWriter {
    private final JdbcTemplate jdbc;

    public ExternalSqlWriter(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public void activate(long tenantId, long productId) {
        jdbc.update(
                "UPDATE products SET status=? WHERE tenant_id=? AND id=?",
                "ACTIVE", tenantId, productId);
        // Transaction thật phải COMMIT trước khi verify external event.
        // Ví dụ này không gọi ProductJpaRepository hay @CacheEvict.
    }
}
~~~

`JdbcTemplate` tự dùng connection từ DataSource, nhưng nếu test method đang ở một `@Transactional` chưa commit thì worker khác/CDC có thể **chưa thấy** update. Trong integration test, dùng explicit transaction boundary hoặc separate committed connection; không đặt kỳ vọng “CDC thấy UPDATE chưa commit”.

### 18.3. Dùng Testcontainers/DB thật cho CDC

Đối với CDC, phải dùng DB thực có log format/config tương ứng và connector phù hợp; H2/in-memory fake database thường không mô phỏng WAL/binlog, CDC retention, replica lag hoặc transaction ordering. Test nên xác minh:

1. Event xuất hiện **sau commit**, không phát cho transaction rollback.
2. INSERT, UPDATE, DELETE, batch update, trigger/cascade liên quan và schema changes được bao phủ như đã thiết kế.
3. Consumer xử lý **duplicate** và out-of-order events không giảm epoch.
4. Consumer crash sau apply nhưng trước ACK không khiến snapshot cũ được bật lại.
5. Khi connector tạm dừng, backlog được replay; nếu vượt log retention có resnapshot/reconciliation.
6. Dữ liệu nhạy không bị xuất quá phạm vi vào events/logs.

### 18.4. Test cache key và source snapshot

~~~java
// JUnit 5 - chỉ kiểm tra codec/fingerprint, không phải integration test.
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ProductFingerprintTest {
    @Test
    void changingFilterOrPageChangesFingerprint() {
        ProductFilter base = new ProductFilter(
                42L, "desk", "ACTIVE", 0, 10_000, "vi", 0, 20);
        ProductFilter nextPage = new ProductFilter(
                42L, "desk", "ACTIVE", 0, 10_000, "vi", 1, 20);
        ProductFilter otherTenant = new ProductFilter(
                43L, "desk", "ACTIVE", 0, 10_000, "vi", 0, 20);

        assertNotEquals(
                QueryFingerprint.hash(base),
                QueryFingerprint.hash(nextPage));
        assertNotEquals(
                QueryFingerprint.hash(base),
                QueryFingerprint.hash(otherTenant));
    }
}
~~~

Một test hash không chứng minh tất cả fields có trong key: thêm tests cho sort, currency, locale, visibility/projection, defaults và URL query normalization của ứng dụng thực. Đồng thời test result DTO không mutable, không giữ JPA proxy/lazy collection trong Caffeine/Redis.

### 18.5. Race test: cache fill cũ sau external COMMIT

~~~text
Reader A:
  GET queryKey epoch41 -> miss
  DB SELECT snapshot rev41 -> [A,B]
  [Barrier: dừng trước SET cache]

External Writer:
  INSERT product C ACTIVE
  COMMIT, dataset epoch42
  CDC consumer nhận sự kiện, chuyển epoch hoặc evict

Reader A:
  [Barrier được mở]
  cố PUT [A,B] rev41 vào cache

Reader B:
  GET active products với minimum epoch42
  Kỳ vọng [A,B,C] từ snapshot đạt rev42.
~~~

Dùng latch/barrier hoặc controllable source fake để điều khiển đúng thứ tự, **không dùng `Thread.sleep(100)`** như bằng chứng race sẽ diễn ra. Với versioned key, xác minh Reader A chỉ điền `epoch41`; Reader B không hỏi namespace cũ. Với cùng key + compare guard, xác minh revision fence không bị mất khi entry bị xóa.

### 18.6. Kiểm thử multi-pod và event lag

Chạy ít nhất hai instances:

~~~text
Pod A Caffeine L1: cached epoch41.
Pod B Caffeine L1: cached epoch41.
Redis L2: query results epoch41.
External SQL COMMIT: epoch42.
Consumer: Redis L2 được evict/advance epoch.

Kiểm tra:
  Pod A nhận durable event và cập nhật L1.
  Pod B cố ý offline khi publish; reconnect sau.
  Pod B phải tự catch-up hoặc hết hard TTL trong budget.
  GET trên cả A và B không trả stale vượt contract.
~~~

Nếu chỉ dùng Redis Pub/Sub, bài test sẽ chỉ ra sự kiện lúc pod B offline có thể **không được replay**. Đó là kết quả cần ghi nhận để thiết kế bổ sung TTL/reconciliation, không phải lỗi test.

### 18.7. Test negative cache, DELETE và aggregates

| External operation | Test nên xác minh |
| --- | --- |
| `INSERT` entity ID vừa được cache NotFound | Không giữ Missing sau CREATE quá contract |
| `DELETE` entity đang nằm trong page 0 | List/count và page boundaries đổi đúng |
| `UPDATE` một row từ ngoài filter vào filter | New member xuất hiện dù trước đó không có trong cached list |
| `UPDATE` một row rời filter | Member cũ bị loại, count/order đúng |
| `UPDATE category name` | Query projection join category không trả tên cũ |
| Bulk import hàng nghìn rows | Epoch coalescing, source load và memory trong budget |
| Rollback external transaction | Không advance epoch vì event không phải committed change |
| Replica lag sau CDC event | Loader không cache snapshot dưới minimum revision |
| Restore DB snapshot | Epoch không âm thầm quay về số cũ và dùng cached generations sai |

### 18.8. Tách kiểm thử chức năng khỏi benchmark

Unit/integration test cố định race và semantic correctness; benchmark dùng workload thật để so sánh chiến lược invalidation, TTL, capacity. Một config có p99 thấp nhưng trả stale vượt hợp đồng **không phải thắng**. Ngược lại clear cả cache mỗi lần ETL có thể cho freshness tốt nhưng khiến DB overload; cần chọn giải pháp vừa an toàn vừa có hiệu quả thực tế.

## 19. Tình huống thực hành và chẩn đoán

### A. DBA cập nhật trực tiếp, @CacheEvict không chạy

Admin sửa `UPDATE products SET status='INACTIVE' WHERE id=982` trong SQL client. API chỉ có `@CacheEvict` trong method `ProductService.deactivate()`. Redis query cache `activeProducts` vẫn trả ID 982.

**Phân tích:** SQL client không gọi Spring AOP method. Thêm coverage từ CDC/trigger/revision polling hoặc quy trình bắt buộc manual invalidation sau controlled SQL, với TTL backup. Không chỉ sửa SpEL trong `@CacheEvict` vì annotation chưa hề được gọi.

### B. JPA bulk update xong, cùng transaction đọc lại entity cũ

`@Modifying @Query` đổi status 5.000 products. EntityManager đã load vài entities trước đó và tiếp tục trả managed state cũ.

**Phân tích:** Bulk DML có thể bypass per-entity state tracking. Cân nhắc `flushAutomatically`/`clearAutomatically` hoặc `EntityManager.clear()/refresh` theo contract; sau commit còn cần invalidate Spring query caches/Redis/Caffeine. Clear persistence context **không** tự clear các cache khác.

### C. Hibernate query cache vẫn hit dù ETL đã commit

Hibernate query cache cho query `ACTIVE` bật, nhưng ETL kết nối DB trực tiếp chỉnh status. Không có update timestamp event nội bộ của Hibernate.

**Phân tích:** Hibernate không mặc định biết external SQL. Cần source change feed và Hibernate query-region eviction/disable caching trên các query nhạy hoặc TTL/revision strategy khác. Không nhầm query cache của Hibernate với `@Cacheable` trên Spring service; chúng là hai cơ chế khác nhau.

### D. Product C vừa giảm giá, lọt vào filter nhưng vẫn không xuất hiện

Query `price < 100` có cached list [A,B]. ETL đổi C từ 105 xuống 90. Invalidation worker xóa cache by ID C, nhưng cache list chưa từng chứa C nên vẫn hit [A,B].

**Phân tích:** Đây là stale **membership**, không chỉ stale entity value. Invalidate theo tenant/category/filter dependency scope hoặc advance dataset epoch; đảm bảo test new entrant vào filter.

### E. INSERT làm trang 0 đổi, trang 1 vẫn như cũ

Một sản phẩm mới đứng đầu `ORDER BY created_at DESC`. Cache trang 0 bị xóa theo product ID mới nhưng trang 1 đang giữ ID đã dịch vị trí, dẫn tới trùng hoặc mất item khi frontend phân trang.

**Phân tích:** Pagination phụ thuộc toàn ordered set; cần invalidate scope query/page, snapshot/cursor pagination hoặc versioned dataset để reader không trộn hai generation. Không chỉ cập nhật một trang.

### F. Chỉ dùng MAX(updated_at) và bỏ sót DELETE

Poller dùng `SELECT MAX(updated_at) FROM products`. ETL xóa một product cũ, max timestamp không đổi, nên ứng dụng vẫn giữ count/list cache.

**Phân tích:** Max timestamp không phải monotonic change token bao phủ deletes. Dùng dataset revision transactionally updated, CDC DELETE events hoặc controlled invalidation; thêm test DELETE row không phải row mới nhất.

### G. CDC có nhưng một bảng join chưa được capture

Query card join `products` và `categories`. Connector chỉ theo dõi `products`; DBA đổi `categories.name`. Cached result vẫn chứa tên category cũ.

**Phân tích:** Map query dependencies sang **mọi bảng ảnh hưởng projection**. Bổ sung CDC coverage, snapshot version vector hoặc invalidate vùng rộng khi bảng lookup đổi. Kiểm tra schema/CDC allowlist sau migrations.

### H. CDC event của cùng tenant đến khác thứ tự

Consumer nhận rev43 rồi rev42 vì các partitions/retries. Code ghi epoch bằng `SET epoch:tenant42 42` theo event cuối, làm key quay về namespace cũ.

**Phân tích:** Epoch chỉ tăng đơn điệu; áp max/compare guard trên revision có ordering đúng theo scope và reconciliation với canonical source. Không dựa vào timestamp của nhiều writer. Test duplicate/out-of-order events.

### I. Đã tăng epoch, nhưng cache lại chứa snapshot cũ

External writer COMMIT rev42, CDC update Redis epoch42. Reader đọc Redis epoch42 và nạp query từ read replica còn rev41; sau đó lưu vào key epoch42 với TTL 90 giây.

**Phân tích:** Metadata/cache namespace mới không đồng nghĩa nguồn đọc đã bắt kịp. Đặt `minimumEpoch` và kiểm chứng source snapshot; dùng primary/đợi replica lag nếu hợp đồng cần. Không lưu result nguồn dưới version chưa đạt, cũng không cache lỗi replica thành NotFound.

### J. Redis invalidated nhưng một pod vẫn trả list cũ

Pod A nhận event, Redis L2 đã xóa. Pod B không nhận Pub/Sub vì disconnect và Caffeine L1 còn cached result của epoch41.

**Phân tích:** L2 shared và L1 local có vòng đời độc lập. Bổ sung durable event/replay/periodic canonical epoch check/hard TTL. Một người chỉ kiểm tra Redis CLI sẽ bỏ qua lỗi stale trên pod B.

### K. Mỗi external row update xóa toàn bộ cache và DB sập

ETL cập nhật 100.000 rows, consumer cho mỗi CDC event gọi `@CacheEvict(allEntries=true)` trên Redis region. Cache bị quét/xóa liên tục, CPU Redis tăng và DB nhận hàng triệu reloads.

**Phân tích:** Coalesce events theo dataset/tenant epoch, debounce theo transaction/snapshot publication khi freshness contract cho phép, dùng bounded source loader và warmup. `allEntries=true` trên Redis lớn không nhất thiết atomic hoặc rẻ; tùy cache writer có thể dùng scan/key operations gây tải đáng kể.

### L. Dùng outbox nhưng script sửa dữ liệu không ghi outbox

Team thông báo “đã triển khai transactional outbox”, nhưng script DBA chạy trực tiếp `UPDATE`, chỉ thay bảng `products` mà không ghi outbox row. API cũ đến TTL.

**Phân tích:** Outbox atomic trong transaction **nơi event được ghi**, không tự bắt mọi SQL ngoài ứng dụng. Yêu cầu DBA dùng quy trình có revision/event hoặc triển khai CDC ở tầng DB. Đưa coverage của mọi write paths vào checklist khi đổi schema.

### M. Native UPDATE trả thành công nhưng JPA @Version không đổi

Job `JdbcTemplate.update` sửa status, không tăng entity version. Cache ETag/query key theo `@Version` vẫn giữ tag cũ; HTTP conditional GET có thể nhận 304 dù biểu diễn đã đổi.

**Phân tích:** Cần quản lý revision source cho **mọi write path**, kể cả native/bulk/trigger, hoặc tạo validator theo content/snapshot đáng tin. JPA `@Version` không tự tăng khi cập nhật ngoài cơ chế entity state management. ETag cũng phải bao phủ dependencies của HTTP representation.

### N. Rebuild search index nhưng không đổi catalog epoch

Source DB product không đổi, nhưng search index được reindex với tokenizer/ranking model mới. Cached search query vẫn giữ thứ tự điểm số từ model cũ.

**Phân tích:** Query cache phụ thuộc cả **search index/model generation**, không chỉ product row revision. Thêm index-generation/version vào key hoặc clear đúng search region khi publish new index. Phân biệt “source data không đổi” với “biểu diễn kết quả truy vấn không đổi”.

### O. Restore DB từ backup nhưng Redis giữ namespace epoch cao hơn

Redis còn key `catalog:epoch104`, trong khi DB phục hồi bản snapshot có canonical revision 90. Một code path dùng Redis epoch104, source không thể đáp ứng minimum revision và API lỗi; code khác tự giảm epoch 90 khiến key cũ có thể được tái dùng.

**Phân tích:** Phải có **restore runbook**: đổi dataset incarnation/generation ID, rebuild/reconcile cache và canonical revision, không so sánh monotonic token qua hai lịch sử dữ liệu không cùng lineage. Epoch không chỉ là số mà còn cần identity của source generation nếu restore/fork có thể xảy ra.

### P. Sau mutation, user vẫn thấy query cũ vì browser HTTP cache

DB và Redis query caches đã revision42. Nhưng HTTP response `/api/products?category=desk` còn fresh trong browser/CDN 60 giây; người dùng vẫn thấy list revision41 mà không gửi request tới backend.

**Phân tích:** Kiểm tra toàn tuyến DB → Hibernate/Spring/Caffeine/Redis → HTTP/CDN/browser. Backend invalidation không tự purge browser cache đã phát hành với max-age. Chọn Cache-Control/ETag/304/URL versioning theo freshness SLO, đừng tuyên bố dữ liệu mới chỉ bằng việc Redis DEL thành công.

### Q. Source đã sửa quyền, query cache vẫn cho thấy dữ liệu tenant khác

Query cache dùng key theo filter và page nhưng bỏ tenant/visibility vì “cache chỉ tối ưu danh mục”. Một user ở tenant84 nhận kết quả đã cache cho tenant42.

**Phân tích:** Đây là lỗi cô lập dữ liệu, nghiêm trọng hơn stale. Cache key phải chứa scope ảnh hưởng result; auth/tenant guard phải chạy **trước cache hit**. Không để external invalidation system dùng event thiếu tenant làm xóa sai hoặc nhầm dữ liệu từ tenant khác. Với permission-dependent query, thường không dùng cache shared thiếu chính sách security đủ mạnh.

### R. ETL không thể phát CDC event khi log retention đã hết

CDC connector offline nhiều ngày; DB log đã bị xoay vòng trước checkpoint cuối. Team restart connector rồi xem status RUNNING, kết luận mọi cache đã bắt kịp.

**Phân tích:** Connector alive không đồng nghĩa change history đầy đủ. Kiểm tra watermark/offset continuity; nếu không thể replay, cần resnapshot/reconcile/advance new generation theo runbook, và hạn chế dùng stale cache trên các đường nhạy trong thời gian recovery.

## 20. Checklist thiết kế và vận hành external-update-safe query caching

### 20.1. Hiểu writers và các phụ thuộc

- [ ] Liệt kê **mọi đường ghi**: ORM entity operations, bulk JPQL, native SQL, JdbcTemplate, ETL, DBA, migration, triggers, service khác, import/restore.
- [ ] Không giả `@Transactional`, JPA entity listener hoặc `@CacheEvict` bao phủ những writer không gọi chúng.
- [ ] Phân biệt JPA persistence context, Hibernate L2, Hibernate query result cache và Spring Cache/Caffeine/Redis; biết mỗi cơ chế invalidate bằng gì.
- [ ] Với bulk DML, đã xem xét flush/clear persistence context, entity version và query-region invalidation riêng.
- [ ] Có dependency graph từ cached query → bảng/field/lookup/index/model version ảnh hưởng output.
- [ ] Test thay đổi làm entity **mới đi vào** và **rời khỏi** filter, không chỉ UPDATE entity vốn đã nằm trong list.
- [ ] Bao phủ sort, pagination, COUNT, aggregate, join, search index và derived projections, không chỉ entity by ID.

### 20.2. Phát hiện external commit đáng tin

- [ ] Chiến lược đã chọn là writer event/outbox, CDC, trigger, polling revision, epoch hoặc TTL theo freshness SLO.
- [ ] Outbox chỉ được coi là đủ khi **mọi writer liên quan** thực sự ghi outbox/event trong transaction phù hợp.
- [ ] Nếu CDC, connector bao phủ đủ tables, INSERT/UPDATE/DELETE/DDL cases và có checkpoint/resnapshot khi log retention không đủ.
- [ ] Event có source identity, tenant/dataset, entity/scope, eventId và revision/token theo ordering đáng tin.
- [ ] Consumer xử lý duplicate, out-of-order và retry mà không giảm epoch hoặc bỏ lỡ pending event.
- [ ] Polling/revision phát hiện cả DELETE và updates không đổi timestamp; không chỉ dùng MAX(updated_at) thiếu hợp đồng.
- [ ] Nếu external writer cập nhật trực tiếp, đã có runbook xác định thời điểm **COMMIT** rồi mới advance canonical dataset revision.
- [ ] Đã kiểm tra lag source→CDC/outbox→Redis→L1 và có giới hạn stale rõ.

### 20.3. Cache keys, versioning và nhiều tầng

- [ ] Query fingerprint chứa tenant, filters, sort, page/cursor, locale, currency, projection, auth scope và schema version khi có ảnh hưởng.
- [ ] Input được normalize/validate và canonical-encode không ambiguity; tránh query cardinality explosion.
- [ ] Query cache value dùng immutable DTO, không giữ managed JPA entities hoặc mutable lazy collections.
- [ ] Dataset epoch/versioned keys không bị reuse sai sau DB restore/source incarnation change.
- [ ] Epoch có một nguồn canonical; không giảm khi nhận old event hoặc khi Redis failover.
- [ ] Epoch được chọn đủ mới theo contract, không bị giữ mãi ở Caffeine local.
- [ ] Loader nạp snapshot đạt minimum epoch; không ghi dữ liệu replica stale vào key epoch mới.
- [ ] Caffeine L1, Redis L2, Hibernate cache và HTTP/CDN có invalidation/freshness riêng; không giả xóa một tầng làm mọi tầng mới.
- [ ] Có TTL/capacity cho old query generations, không giữ tất cả phiên bản trong heap/Redis vô hạn.

### 20.4. Failure, nguồn tải và tính đúng đắn

- [ ] Không biến Redis/CDC timeout thành cache miss rồi **authoritative NotFound**; phân biệt lỗi nguồn với dữ liệu không tồn tại.
- [ ] Không dùng cached query để quyết định transaction/tồn kho/thanh toán/quyền đã bị thu hồi nếu nguồn cần current-state guarantee.
- [ ] Có source bulkhead, timeout, retry budget, hot-key coalescing và load shedding khi epoch advance gây cold miss.
- [ ] Khi cache GET lỗi, fallback DB theo ngân sách; khi cache PUT/EVICT lỗi, có trạng thái repair/alert theo business contract.
- [ ] Đã xét reader load bản cũ **trước commit** rồi cache put **sau invalidation**; version/fence/epoch/TTL xử lý đúng mục tiêu.
- [ ] Đã xét replica lag, index lag, restore/failover, event gaps và browser/CDN TTL khi định nghĩa stale window.
- [ ] Cache clear trên Redis Cluster/region lớn được benchmark; không scan/xóa toàn keyspace thường xuyên do từng row update.
- [ ] Ghi nhận eventual consistency budget có số liệu, không dùng câu “sẽ tự hết stale” khi không đo thời điểm hội tụ.

### 20.5. Kiểm thử và vận hành

- [ ] Integration test có writer dùng SQL/JDBC connection **không gọi ORM callbacks** và transaction commit thật.
- [ ] Test Hibernate persistence context giữ managed entity cũ sau bulk update; verify flush/clear behavior.
- [ ] Test CRUD/DDL/ETL coverage cho CDC, event duplication/reorder, consumer crash, replay và log retention.
- [ ] Test CDC paused + outbox not written + polling marker missing: hệ thống phát hiện gap hoặc đi fallback đúng.
- [ ] Test query membership, pagination, count, aggregate và join-dependent update; không chỉ test lookup by ID.
- [ ] Test stale repopulation với barrier và replica lag dưới minimumEpoch; không dựa vào `Thread.sleep`.
- [ ] Test hai pods Caffeine L1, Redis L2 và Pub/Sub subscriber offline để chứng minh hard TTL/reconciliation.
- [ ] Test nhiều tenants và permission scopes để chắc chắn không lộ dữ liệu chéo.
- [ ] Đã đo cache hit/miss theo layer, source QPS/p95/p99, key cardinality, heap/Redis memory và stale read rate.
- [ ] Có dashboard lag source COMMIT → event observed → cache applied → query result converged.
- [ ] Có runbook preflight ETL, publish epoch, source fallback, warmup, rollback/restoration và resnapshot CDC.
- [ ] Có canary/chaos test an toàn ngoài production, không gây thử nghiệm phá hoại trên dữ liệu thực để kiểm chứng một event.

### 20.6. Quy tắc ra quyết định nhanh

| Câu hỏi | Lựa chọn khởi đầu |
| --- | --- |
| Mọi writer đều được kiểm soát và có thể sửa code? | Write API chung + transaction/outbox + TTL dự phòng |
| Có SQL/ETL/DBA ngoài app, cần nhận biết nhanh? | CDC/DB-level change feed hoặc trigger/watermark đáng tin |
| Query có hàng nghìn filter/page combinations? | Dataset/tenant epoch thay vì liệt kê từng cached query key |
| Query được thay đổi rất thường xuyên, reuse thấp? | Cân nhắc không cache hoặc TTL ngắn, admission/capacity bound |
| Có nhiều pods với Caffeine L1? | Event/replay/reconciliation/hard TTL, không chỉ Redis DEL |
| Read replica/index có lag? | Minimum revision check, primary/snapshot read hoặc cho phép stale có giới hạn |
| Source quyết định tiền/quyền/tồn kho? | Đọc/ghi nguồn có transaction đúng; cache chỉ là gợi ý/hiển thị |
| CDC ngừng, log retention hết? | Resnapshot/reconcile/advance generation, không giả RUNNING nghĩa dữ liệu đã hội tụ |

**Ghi nhớ:** **Cache truy vấn không thể chỉ trông chờ vào ORM hay `@CacheEvict` nếu database có thể bị sửa ngoài những đường đi đó.** Muốn biết kết quả list/filter/sort/count còn hợp lệ, phải có **nguồn tín hiệu thay đổi bao phủ mọi writers**, map sự kiện vào **đúng dependency scope**, điều phối **revision/epoch** để chống ghi cache cũ sau commit, và xác minh từng tầng **Hibernate → Caffeine → Redis → HTTP** hội tụ trong stale budget. Một hệ thống DATA_CACHING tốt giảm độ trễ và tải nguồn **mà vẫn bảo vệ tính đúng đắn, độ mới, dung lượng và quyền truy cập** khi SQL/ETL ngoài ứng dụng thay đổi dữ liệu.
