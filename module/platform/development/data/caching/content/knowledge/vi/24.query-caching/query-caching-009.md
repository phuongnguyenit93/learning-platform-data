# Cache truy vấn ORM và quan hệ với cache thực thể

## 1. Vấn đề: đã cache thực thể mà truy vấn vẫn chạm database?

Một API danh mục thường chạy truy vấn:

```sql
SELECT p.id, p.sku, p.name, p.price
FROM products p
WHERE p.tenant_id = :tenantId
  AND p.category_id = :categoryId
  AND p.status = 'ACTIVE'
ORDER BY p.created_at DESC, p.id DESC
LIMIT :pageSize OFFSET :offset;
```

Ứng dụng dùng JPA/Hibernate, đã bật cache thực thể (*second-level cache*, L2) cho `Product`. Lời gọi `entityManager.find(Product.class, id)` có thể hit L2, nhưng mỗi lần thực thi JPQL tìm “sản phẩm ACTIVE thuộc danh mục A” vẫn thường phải hỏi database để biết **những ID nào khớp điều kiện và thứ tự hiện tại**. Cache một đối tượng theo ID không mặc nhiên trả lời được một tập kết quả phụ thuộc `WHERE`, `ORDER BY` và pagination.

Ngược lại, nếu bật **query result cache** đúng chỗ, ORM có thể tái sử dụng thông tin về tập kết quả cho cùng truy vấn/tham số. Tùy phiên bản Hibernate, loại kết quả và cấu hình *query cache layout*, dữ liệu cache có thể là ID của entity, tuple kết quả hoặc có biểu diễn trạng thái đầy đủ hơn. Nếu query cache chỉ cho biết các ID, ORM vẫn phải lấy state của từng entity từ **persistence context**, **entity L2** hoặc **database**. Vì thế:

> **Query cache và entity cache giải quyết hai câu hỏi khác nhau:** “Tập kết quả nào khớp truy vấn?” và “Nội dung của thực thể có ID này là gì?”.

Bài này thuộc chương **Cache truy vấn** của module **DATA_CACHING**: thiết kế cache giảm độ trễ và tải nguồn nhưng vẫn kiểm soát tính đúng đắn, độ mới, dung lượng; thực hành cache key, TTL, eviction, invalidation, chống cache stampede, cache phân tán; sử dụng Caffeine, Redis, Spring Cache và đánh giá hiệu quả vận hành. Trọng tâm là **query cache của ORM (đặc biệt Hibernate/JPA) và mối quan hệ với cache thực thể**, đồng thời phân biệt với cache kết quả ở tầng Spring hoặc Redis do ứng dụng tự xây.

Sau bài, bạn cần:

1. Phân biệt **JPA persistence context (L1)**, **Hibernate second-level entity cache** và **query result cache**.
2. Giải thích khi nào query cache chỉ tránh SQL tìm ID, khi nào entity L2 giúp tránh tải entity, và giới hạn phụ thuộc phiên bản/cache layout.
3. Biết cấu hình Hibernate query caching, bật theo từng query bằng `setHint` hoặc Spring Data JPA `@QueryHints`.
4. Thiết kế query key đủ tham số, pagination, sorting, tenant/filter và tránh cache dữ liệu tùy biến theo quyền một cách thiếu kiểm soát.
5. Hiểu timestamp/query-space invalidation, bulk update, native SQL, cập nhật ngoài ORM và việc thay đổi dữ liệu làm cache cũ.
6. Đánh giá query cache so với Spring `@Cacheable`/Caffeine/Redis, và thiết lập giới hạn TTL, size, consistency đúng vai trò.
7. Kiểm thử bằng SQL count, Hibernate Statistics, transaction độc lập, nhiều pod và các tình huống race/stampede.

## 2. Bốn tầng có thể xuất hiện trong một request

```mermaid
flowchart TD
    A["API / Service Spring"] --> B["EntityManager / Hibernate Session"]
    B --> L1["Persistence Context (L1 cache, theo Session)"]
    B --> QC["ORM Query Results Cache"]
    B --> L2["ORM Entity Second-Level Cache"]
    QC -. "Kết quả truy vấn / ID / tuple tùy layout" .-> L2
    L1 --> X["Trả managed entities"]
    L2 --> X
    B --> DB["Database: SELECT / UPDATE"]
    DB --> L1
    DB -. "Có thể ghi cache theo chính sách" .-> L2
    DB -. "Có thể ghi query result sau query" .-> QC
```

Sơ đồ là **logic khái niệm**, không phải thứ tự chính xác của mọi code path trong mọi Hibernate version. Cụ thể, khi một truy vấn kết quả đã được cache, ORM vẫn phải ghép kết quả với persistence context/current session, trạng thái entity, projection hoặc metadata; cấu trúc dữ liệu được cache thay đổi theo query shape và phiên bản.

| Cấp | Key khái quát | Nội dung | Phạm vi | Dùng để trả lời |
| --- | --- | --- | --- | --- |
| **L1: persistence context** | `(entity type, identifier)` trong Session | Managed entity identity/state | Một `EntityManager`/Session | “Entity này đã được quản lý trong context hiện tại chưa?” |
| **L2: entity cache** | `(entity type/region, identifier, tenant context...)` | State entity đã được cache theo provider | Thường dùng chung cho nhiều Session cùng `SessionFactory`; nếu cluster thì cần provider đồng bộ | “Entity có ID K lấy từ cache được không?” |
| **ORM query result cache** | Query plan/statement + bind params + paging + context phù hợp | Kết quả query theo layout/phiên bản | Theo `SessionFactory` và cache provider | “Truy vấn này với inputs này trả về tập kết quả nào?” |
| **Spring application cache** | `cacheName + key` do `KeyGenerator`/SpEL | DTO, page snapshot, domain result tùy code | JVM/Redis tùy `CacheManager` | “Service method này có thể bỏ qua toàn bộ body không?” |

**Không gọi Spring `@Cacheable` và Jakarta Persistence `@Cacheable` là một loại.** Chúng có cùng chữ “Cacheable” nhưng cấp áp dụng, key, invalidation và provider khác nhau.

### 2.1. Tại sao L1 luôn cần hiểu trước?

JPA persistence context bảo đảm identity của managed entity trong cùng context: khi đọc cùng ID, ORM có thể trả cùng đối tượng đã quản lý. Nhưng:

- Nó **không phải** cache chia sẻ giữa các request/pod độc lập.
- Nó không tự lưu kết quả `WHERE category = X` để khỏi chạy lại query.
- L1 có thể giữ state cũ trong một transaction dài nếu nguồn bị cập nhật bên ngoài.
- `EntityManager.clear()` loại managed entities khỏi context, **không đồng nghĩa clear L2/query cache**.

Để test L2/query cache đúng, phải tránh kiểm thử hai lần đọc trong **cùng EntityManager** rồi nhầm L1 hit với cache dùng chung.

## 3. Một ví dụ có ba đường đọc rất khác nhau

Giả sử database có 100.000 sản phẩm; một danh mục chứa 60 sản phẩm ACTIVE.

**Đường A: tìm một ID**

```java
Product p = entityManager.find(Product.class, productId);
```

Nếu entity đã có trong L1, ORM có thể trả ngay. Nếu không, entity L2 được bật và có entry hợp lệ, ORM có thể tránh SQL lấy row đó. **Query result cache không phải công cụ chính cho `find` theo ID.**

**Đường B: truy vấn danh sách entity**

```java
List<Product> items = entityManager.createQuery(
    "select p from Product p " +
    "where p.tenantId = :tenant and p.categoryId = :category " +
    "and p.status = :status order by p.createdAt desc, p.id desc",
    Product.class)
    .setParameter("tenant", tenantId)
    .setParameter("category", categoryId)
    .setParameter("status", Status.ACTIVE)
    .setMaxResults(20)
    .getResultList();
```

Nếu không cache query, SQL có thể chạy lại dù nhiều `Product` đã được cache theo ID. Nếu cache query hit, ORM có thể tái sử dụng thông tin kết quả, nhưng cách materialize các entity phụ thuộc query cache layout và trạng thái L1/L2.

**Đường C: truy vấn projection/aggregate**

```java
Long count = entityManager.createQuery(
    "select count(p) from Product p " +
    "where p.tenantId = :tenant and p.status = :status", Long.class)
    .setParameter("tenant", tenantId)
    .setParameter("status", Status.ACTIVE)
    .getSingleResult();
```

Entity cache theo ID **không trực tiếp giải câu hỏi count**; query result cache có thể hữu ích nếu số đếm ít thay đổi hoặc yêu cầu độ mới cho phép. Nhưng đối với số liệu thay đổi liên tục, việc invalidation dày đặc có thể làm query cache gần như luôn miss.

## 4. Query cache thực tế lưu gì? Phụ thuộc query và phiên bản ORM

Trong nhiều mô hình Hibernate cổ điển, **entity-returning query** được cache dưới dạng **danh sách định danh** và một số metadata/tuple, còn state của entity thường đến từ L2 hoặc database. Tuy nhiên, các phiên bản Hibernate mới có **query cache layout** khác nhau, có thể chứa thêm state của entity để giảm số lượt đọc lại, đặc biệt khi entity không được L2 cache.

Vì vậy, hai câu sau **đều quá tuyệt đối**:

- “Query cache lúc nào cũng chỉ lưu ID.”
- “Query cache luôn lưu toàn bộ entity nên không cần L2.”

Nguyên tắc ổn định hơn:

1. Query cache **ghi nhớ kết quả của một truy vấn với parameters/limits/context**.
2. Entity L2 cache **ghi nhớ state của entity theo identifier**.
3. Khi ORM dựng lại kết quả, khả năng chạm database phụ thuộc **layout, entity cache, relationship fetching, L1, projections và phiên bản**.
4. Cần kiểm thử *query cache hit*, *entity cache hit/miss* và **SQL thực phát sinh**, thay vì suy theo một sơ đồ đơn giản.

### 4.1. Vì sao projection khác entity query?

```sql
SELECT p.category_id, COUNT(*), SUM(p.price)
FROM products p
WHERE p.tenant_id = :tenant
GROUP BY p.category_id;
```

Result này không phải một tập các entity `Product` theo ID duy nhất. Query cache có thể lưu **scalar/tuple results** theo query shape; entity L2 cache không chứa sẵn aggregate được tính từ hàng chục nghìn sản phẩm.

Nếu aggregation rất đắt nhưng thay đổi liên tục, cân nhắc **materialized view, incremental aggregate, CQRS read model** hoặc tính sẵn snapshot theo đợt thay vì cache query bị invalidated mỗi lần có write.

### 4.2. Query cache không thay SQL execution plan cache

Các khái niệm có tên giống nhau:

| Khái niệm | Cache gì? | Có loại bỏ truy vấn SQL ở database? |
| --- | --- | --- |
| Hibernate **query plan cache** | Biểu diễn kế hoạch parse/interpret JPQL/HQL để tái dùng | **Không** mặc nhiên bỏ câu SQL |
| Hibernate **query result cache** | Kết quả của query cụ thể | **Có thể**, nếu entry hit và hợp lệ |
| DB **execution plan cache** | Plan thực thi SQL tại database | Thường vẫn phải thực thi SQL |
| DB **buffer pool** | Trang/index/data trong RAM database | Có thể tránh disk I/O nhưng SQL vẫn chạy |
| Spring `@Cacheable` | Output của service method | Có thể bỏ cả body method và SQL bên trong |

Đừng kết luận “Hibernate query plan cache hit” là “application query result cache hit”.

## 5. Tư duy query cache key: cú pháp, tham số, pagination và context

Định danh một entry query cache cần đủ thông tin làm thay đổi kết quả. Ở mức khái niệm:

```text
QueryResultKey ≈
    normalizedQueryOrPlan
  + parameterValuesAndTypes
  + pagination (firstResult, maxResults)
  + resultTransform / projection context
  + enabledFilters and their parameters
  + tenant/session context where applicable
```

Đây là **mô hình tư duy**, không phải format byte key của Hibernate hay lời hứa ORM tự thêm mọi chính sách bảo mật nằm ngoài ORM. Key nội bộ và query cache provider phụ thuộc phiên bản Hibernate.

| Thành phần query | Vì sao có thể đổi kết quả? | Cần kiểm thử |
| --- | --- | --- |
| `tenantId` | Cùng SKU/category giữa tenant khác nhau | Không trả cross-tenant |
| `categoryId` | Danh mục khác | Khác category tạo miss |
| `status` | ACTIVE khác DRAFT | Không trộn lifecycle |
| `language/locale` | Nội dung dịch khác | Không nhầm ngôn ngữ |
| `ORDER BY` | Thứ tự và tập được chọn với pagination | Order ổn định |
| `firstResult/maxResults` | Page 1 khác page 2 | Không dùng chung page |
| Filter/soft delete | Bản ghi bị ẩn hoặc thiếu | Không trả entity đã xóa mềm |
| Thời điểm/current user | Có thể tác động data policy | Không cache tùy biến quyền thiếu scope |

Nếu logic phân quyền nằm **sau query** trong Java nhưng cache query có thể tái sử dụng dữ liệu giữa user, bắt buộc bảo đảm kiểm tra quyền ở tầng thích hợp, tránh dùng query result cache như cơ chế authorization.

### 5.1. Pagination và thứ tự không xác định

```sql
SELECT * FROM products
WHERE category_id = :category
LIMIT 20 OFFSET 20;
```

Không có `ORDER BY` nhất quán, database có thể trả thứ tự không ổn định, nhất là khi thêm/xóa row. Cache query chỉ ghi lại một kết quả đã quan sát; **nó không tạo tính xác định cho truy vấn không xác định**.

Thực hành tốt khi phân trang:

```sql
ORDER BY created_at DESC, id DESC
LIMIT :limit OFFSET :offset
```

Thêm `id` tie-breaker giúp thứ tự ổn định hơn khi nhiều row có cùng timestamp. Tuy nhiên offset pagination vẫn có thể dịch trang khi insert/delete đồng thời; query cache không giải quyết nhất quán snapshot giữa nhiều request.

### 5.2. Query bám theo `now()` hoặc thời gian hiện tại

Một truy vấn như “khuyến mãi còn hiệu lực tại thời điểm hiện tại” có thể đổi kết quả **khi đồng hồ chạy**, ngay cả khi **không có row nào được UPDATE**:

```sql
SELECT * FROM promotions
WHERE starts_at <= CURRENT_TIMESTAMP
  AND ends_at > CURRENT_TIMESTAMP;
```

Nếu ORM/cache không có cách đưa time window hoặc expiry phù hợp vào key/lifetime, một result cache có thể trở nên sai đơn thuần do thời gian trôi qua mà không có bảng nào bị invalidated.

Lựa chọn:

- Không query-cache loại truy vấn này;
- Truyền `effectiveAt` dạng time bucket đã định nghĩa vào query key, đồng thời giới hạn cache lifetime;
- Hẹn invalidation/refresh khi vượt ranh giới thời gian nghiệp vụ;
- Dùng read model đã tính sẵn và có version/expiry rõ.

**Không coi cơ chế invalidation theo write timestamp là đủ cho mọi biểu thức phụ thuộc thời gian.**

## 6. Bật Hibernate L2/entity cache không đồng nghĩa bật query cache

L2 cache lưu entity theo ID; query result cache là **tùy chọn độc lập**, thường phải bật rõ để tránh overhead không cần thiết. Ví dụ khái niệm cấu hình ứng dụng Spring Boot:

```yaml
spring:
  jpa:
    properties:
      hibernate:
        cache:
          use_second_level_cache: true
          use_query_cache: true
        generate_statistics: true
```

**Chưa đủ để production chạy được:** Hibernate còn cần **region factory/cache provider thực tế** tương thích phiên bản (`JCache`, provider Hibernate được hỗ trợ...). Cấu hình provider, dependency, region factory, region TTL/size, serialization và cluster consistency phải được xác minh theo stack đang chạy.

Các tên property minh họa theo Hibernate; không nên đoán “Spring Boot có Caffeine và Redis dependency là Hibernate tự chọn Redis làm L2”. **Spring CacheManager không phải Hibernate RegionFactory** và RedisCacheManager không mặc nhiên là provider L2/query cache của Hibernate.

### 6.1. `hibernate.cache.use_query_cache` bật toàn bộ query?

Thông thường đây là **bật tính năng query cache ở SessionFactory**, không có nghĩa mọi JPQL tự động được cache. Cần đánh dấu query phù hợp cacheable bằng hint/API riêng. Việc chọn có cache từng query là điều quan trọng vì query có cardinality cao hoặc update liên tục thường không đáng lưu.

### 6.2. Trạng thái Hibernate Statistics

`hibernate.generate_statistics=true` hữu ích trong môi trường test/diagnostics. Ở production, cân nhắc chi phí, phiên bản Metrics integration và giới hạn overhead. Quan trọng hơn là **đặt baseline và đo SQL thực**: số entity L2 hit cao không nhất thiết giảm được `SELECT WHERE ...`.

## 7. Entity `@Cacheable` của Jakarta và Hibernate `@Cache`

Một entity có thể được đánh dấu tham gia second-level caching theo provider:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;
import jakarta.persistence.Cacheable;
import org.hibernate.annotations.Cache;
import org.hibernate.annotations.CacheConcurrencyStrategy;

@Entity
@Cacheable
@Cache(
    usage = CacheConcurrencyStrategy.READ_WRITE,
    region = "product.entity.v1"
)
public class Product {
    @Id
    private Long id;

    @Version
    private long version;

    private String tenantId;
    private String sku;
    private String name;
    // getters/setters theo domain; quan hệ không đưa vào snippet.
}
```

Phân biệt:

- `jakarta.persistence.Cacheable`: đánh dấu entity theo mô hình JPA shared cache; cách tuân thủ còn phụ thuộc `SharedCacheMode` và provider.
- `org.hibernate.annotations.Cache`: chỉ định thông tin **Hibernate-specific** như concurrency strategy và cache region.
- `org.springframework.cache.annotation.Cacheable`: cache output **của method Spring**, hoàn toàn khác hai annotation trên.
- `@Version`: optimistic locking của entity; không tự làm mọi external SQL/cache event invalidation hoàn hảo.

**Concurrency strategy phải phù hợp loại dữ liệu và provider.** `READ_ONLY` dành cho dữ liệu bất biến; `READ_WRITE` có cơ chế phối hợp cập nhật theo Hibernate/provider nhưng không tự tạo ACID phân tán qua Redis, database và toàn bộ cache khác. Với cluster nhiều node, hãy kiểm thử region factory và khả năng invalidation thật.

### 7.1. Entity cache và association/collection cache

Cache entity `Product` theo ID không có nghĩa collection `Category.products` tự được cache. Collection/association có vùng cache và rủi ro invalidation riêng; một collection cached IDs vẫn có thể phải tải entity states. Tránh nhầm cache collection với cache **một JPQL query bất kỳ** có filter/sort/page.

## 8. Bật query result cache cho một JPQL/Criteria query

Trong JPA chuẩn, `Query.setHint(...)` có thể nhận **provider-specific hints**. Với Hibernate, hint cacheable phổ biến là `"org.hibernate.cacheable"`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.util.List;

public List<Product> findActive(
        EntityManager entityManager,
        String tenantId, Long categoryId, int limit) {

    TypedQuery<Product> query = entityManager.createQuery(
        "select p from Product p " +
        "where p.tenantId = :tenant and p.categoryId = :category " +
        "and p.status = :status " +
        "order by p.createdAt desc, p.id desc",
        Product.class);

    return query.setParameter("tenant", tenantId)
        .setParameter("category", categoryId)
        .setParameter("status", Status.ACTIVE)
        .setMaxResults(limit)
        .setHint("org.hibernate.cacheable", true)
        .getResultList();
}
```

Các trường `categoryId`, `status`, `createdAt` và `Status` được giả định là thành phần domain. Code minh họa cách dùng hint; cần mapping entity tương ứng và thiết lập L2/query cache provider để chạy. Hint là **Hibernate-specific**, không hứa portable cho EclipseLink hay provider JPA khác.

### 8.1. API Hibernate native

```java
import org.hibernate.Session;
import org.hibernate.query.Query;

Session session = entityManager.unwrap(Session.class);

Query<Product> query = session.createQuery(
    "select p from Product p where p.tenantId = :tenant " +
    "and p.categoryId = :category order by p.id",
    Product.class);

List<Product> items = query
    .setParameter("tenant", tenantId)
    .setParameter("category", categoryId)
    .setCacheable(true)
    .setCacheRegion("product.query.activeByCategory.v1")
    .getResultList();
```

`setCacheRegion` dùng một query-results region có chủ đích, giúp tách chính sách và đo lường. API cụ thể phụ thuộc Hibernate version; hãy kiểm tra version hiện có, không sửa tên package tùy tiện để làm ví dụ biên dịch.

### 8.2. Tại sao không cache mọi truy vấn?

Mỗi query cacheable tạo **chi phí ghi result, metadata invalidation, memory và lookup**. Một query có hàng triệu cách kết hợp filter rất dễ tạo low hit rate; nếu cập nhật bảng liên tục, query results có thể bị invalidated thường xuyên. Kết quả là database vẫn chạy SQL gần như mọi lần, trong khi ứng dụng thêm overhead cache.

## 9. Spring Data JPA `@QueryHints` khác với Spring `@Cacheable`

Trong repository Spring Data JPA:

```java
import jakarta.persistence.QueryHint;
import java.util.List;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.jpa.repository.QueryHints;
import org.springframework.data.repository.query.Param;

public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Query("""
        select p from Product p
        where p.tenantId = :tenant and p.categoryId = :category
          and p.status = :status
        order by p.createdAt desc, p.id desc
        """)
    @QueryHints(value = {
        @QueryHint(name = "org.hibernate.cacheable", value = "true")
    })
    List<Product> findByTenantAndCategory(
        @Param("tenant") String tenant,
        @Param("category") Long categoryId,
        @Param("status") Status status);
}
```

Ví dụ sử dụng **Java text blocks** và Jakarta Persistence API hiện đại; cần Java version hỗ trợ và entity mapping tương ứng.

`@QueryHints` đưa gợi ý xuống query của JPA/Hibernate; nó **không tự biến repository method thành Spring method-result cache**. Hai cách sau khác nhau:

```text
Repository @QueryHints(org.hibernate.cacheable = true):
  Hibernate quản lý query result cache + query-space invalidation.

Service @org.springframework.cache.annotation.Cacheable:
  Spring CacheManager cache output của method.
  Không tự hiểu entity dependency/query-space invalidation.
```

### 9.1. Khi nào kết hợp cả hai?

Có thể có một service đã cache DTO page trong Redis và repository bên dưới bật Hibernate query cache. Nhưng hai tầng này cùng lưu kết quả tương tự, khiến:

- Memory tăng;
- Hai chiến lược TTL/invalidation có thể lệch nhau;
- Debug SQL/latency khó vì request có thể hit Spring và **không chạy ORM**;
- Sau write, invalidation của Hibernate không tự xóa Spring Redis cache;
- Cache stampede và version rollback vẫn cần kiểm soát.

**Ưu tiên một chủ sở hữu cho mỗi result cache có ý nghĩa**, trừ khi benchmark chứng minh lợi ích của nhiều tầng và đã định nghĩa đủ consistency contract.

## 10. Query result cache và entity L2 phối hợp thế nào khi cache hit?

Ví dụ hai phiên transaction độc lập, cùng query cacheable:

```mermaid
sequenceDiagram
    participant S1 as Session A
    participant Q as ORM Query Cache
    participant E as Entity L2 Cache
    participant DB as Database
    participant S2 as Session B
    S1->>Q: lookup query key K
    Q-->>S1: MISS
    S1->>DB: SELECT WHERE ... ORDER BY ...
    DB-->>S1: Query results
    S1->>Q: Store query result K
    Note over S1,E: Entity states có thể được cache theo policy
    S2->>Q: lookup cùng K
    Q-->>S2: HIT result info
    S2->>E: Resolve entities nếu layout cần state
    alt Entity L2 hit
        E-->>S2: Entity state
    else Entity L2 miss
        S2->>DB: SELECT entity by ID
        DB-->>S2: Entity state
    end
```

Sơ đồ minh họa mô hình **query cache lưu ID/result metadata**; ở phiên bản/layout lưu state khác, đường resolve có thể thay đổi. Cách đọc metric đúng là:

| Metric/câu hỏi | Điều có thể chứng minh |
| --- | --- |
| Query cache hit | ORM tìm được cached query result phù hợp |
| Entity L2 hit | Một entity state được phục vụ từ L2 |
| SQL statement count | Database thật sự nhận bao nhiêu SQL trong đường đọc |
| Query latency p95/p99 | Lợi ích cuối cùng cho request |
| DB QPS/CPU | Cache có thực sự giảm tải nguồn không |
| Heap/Redis memory | Chi phí giữ query/entity entries |

### 10.1. Khi chỉ cache query results nhưng không cache entity

Một query cache hit **có thể vẫn tạo SQL lấy từng entity** tùy layout và trạng thái entity cache. Nếu mỗi trang có 30 ID và 30 SQL riêng được tạo, độ trễ có thể **tệ hơn** một câu query duy nhất được tối ưu. Đây là lý do cần đo SQL count và xem cấu hình query cache layout theo Hibernate version.

### 10.2. Khi chỉ cache entity L2 nhưng không cache query

ORM vẫn có thể chạy `SELECT ... WHERE ... ORDER BY ...` để tìm tập ID; sau đó việc lấy state của từng entity có thể hit L2 trong một số đường thực thi. **Entity L2 không biết tập ID nào phù hợp filter** nếu không có một query result index/cache tương ứng.

### 10.3. Một entity query có `JOIN FETCH` hoặc entity graph

Fetch join/EntityGraph quyết định kế hoạch tải associations và có thể tạo nhiều row SQL trước khi hydrate entity. Caching không tự sửa vấn đề **N+1**, cartesian row multiplication hoặc pagination trên fetch join collection. Có thể cần query tuning, batch fetching, DTO projection và cách phân trang khác trước khi cân nhắc query cache.

## 11. Query-space invalidation: vì sao ORM biết kết quả truy vấn đã cũ?

Cache query result có rủi ro lớn: một truy vấn `SELECT ACTIVE products WHERE category=A` được cache ở `t0`. Tại `t1`, writer thêm/xóa/sửa một product khiến nó ra/vào tập kết quả. Nếu ORM chỉ trả lại danh sách ID cũ, dữ liệu đã sai **ngay cả khi từng entity có state mới trong L2**.

Hibernate dùng cơ chế quản lý **thời điểm cập nhật các query spaces** (thường tương ứng bảng/entity dependencies) và các metadata/timestamps liên quan để quyết định một cached query result còn phù hợp hay phải bị invalidated. Mô hình khái niệm:

```text
Query K:
  SELECT p FROM Product p
  WHERE p.categoryId = 9 AND p.status = ACTIVE

Query spaces liên quan:
  products (+ bảng/space liên quan nếu query phụ thuộc join/filter)

Timeline:
  t0: execute K, cache kết quả [p1, p2, p3]
  t1: transaction thay p4 từ DRAFT -> ACTIVE, commit
  t2: Hibernate ghi nhận bảng/space products thay đổi
  t3: request K tiếp theo xem query cache entry đã cũ
      -> chạy query lại, có thể nhận [p1, p2, p3, p4]
```

Không cần ORM “hiểu” từng SQL predicate để invalidation đúng ở mức chính xác từng row. Thực tế, cập nhật một row cùng bảng có thể làm nhiều cached query khác nhau trên bảng đó bị vô hiệu, kể cả khi hàng vừa đổi không thuộc filter của truy vấn. Đây là **invalidation tương đối thô**, đánh đổi độ chính xác để dễ bảo toàn hơn.

### 11.1. Tại sao entity state mới vẫn không sửa được query result cũ?

Giả sử result cũ có ID `[1,2,3]`, sau commit phải là `[1,2,3,4]`. Dù L2 đã cache entity 4 ở revision mới, query cache **không có ID 4** trong danh sách cũ để lấy. Ngược lại, nếu record 2 bị xóa mềm và không còn đủ điều kiện, query result cũ vẫn liệt kê ID 2 nếu không bị invalidated hoặc revalidated đúng.

**Do vậy, entity cache update và query cache invalidation là hai cơ chế cần phối hợp.** Chỉ evict entity ID 2 chưa chắc thay thế việc invalidating query result list.

### 11.2. Update timestamps region không phải cache thông thường có thể evict tùy ý

Hibernate query cache thường dựa vào metadata ghi nhận **query spaces đã bị thay đổi gần đây**. Nếu cache provider cấu hình expiration/eviction sai cho vùng **update timestamps**, có thể mất mốc invalidation trong khi query result entry cũ còn sống. Tùy implementation/version, điều này có thể gây kết quả stale hoặc hành vi không mong muốn.

Quy tắc vận hành:

1. Xác định **tên update-timestamps region** thực tế của Hibernate version (tên mặc định có thể khác giữa version).
2. Không để marker invalidation **hết hạn/evict sớm hơn** những cached query results còn phụ thuộc nó.
3. Cân nhắc policy giữ timestamps lâu/không eviction theo yêu cầu provider, nhưng đặt size/cluster memory policy hợp lý.
4. Kiểm thử query sau entity update với đúng cache provider và nhiều JVM/SessionFactory nếu chạy cluster.

Không đoán TTL của timestamp region từ TTL Caffeine/Redis `@Cacheable`: chúng là **hai hệ thống cache khác nhau**.

## 12. Những thay đổi nào thường invalidating query cache?

| Đường thay đổi dữ liệu | Khả năng ORM biết dependency change | Rủi ro nếu bỏ sót |
| --- | --- | --- |
| `EntityManager.persist`, `merge`, `remove` qua Hibernate | ORM thường biết affected entity/query spaces theo transaction flush | Cần xem thời điểm commit, visibility |
| HQL/JPQL bulk update/delete qua Hibernate | ORM có cơ chế xử lý invalidation liên quan, thường ở mức rộng | Bypass persistence context; managed entities có thể stale |
| Native SQL thực thi qua Hibernate | Phụ thuộc query-space synchronization và API/metadata; có thể invalidation rộng hoặc chưa đủ chính xác | Stale query cache hoặc eviction quá mức |
| JDBC thuần ngoài Hibernate | Hibernate không mặc nhiên nhận notification | Query results cache có thể stale |
| Microservice khác ghi trực tiếp DB | Không có invalidation ORM tự động xuyên service | Cache query cũ sau write |
| Database trigger/job/ETL | Có thể thay bảng mà Hibernate không thấy | Update timestamps không phản ánh |
| Redis/Spring cache update | Không tự signal Hibernate query spaces | Query cache riêng vẫn cũ |

Tùy Hibernate version, query spaces, JDBC/native SQL synchronization và cache strategy mà mức invalidation khác nhau. **Không kết luận mọi native query đều không invalidated**, cũng không kết luận ORM tự biết chính xác mọi bảng cập nhật bởi một câu SQL native phức tạp.

### 12.1. SQL cập nhật ngoài ORM là tình huống điển hình

```text
t0: Hibernate query cache giữ activeProductIds=[1,2,3]
t1: một service khác chạy JDBC:
    UPDATE products SET status='ACTIVE' WHERE id=4
t2: Hibernate SessionFactory hiện tại không được báo bảng products đổi
t3: query cache có thể trả lại [1,2,3] cho tới khi policy khác làm invalidation
```

Đây là **một rủi ro có thể xảy ra**, không phải khẳng định mọi config đều sai: có hệ thống phát event/invalidation ngoài ORM. Nhưng nếu database được nhiều writer độc lập cập nhật, hãy **định nghĩa nguồn phát invalidation bền vững** thay vì dựa thuần query-space timestamps cục bộ của một `SessionFactory`.

### 12.2. Query cache không tự đọc database redo log

Nếu dùng CDC/outbox, đó là kiến trúc sự kiện do ứng dụng vận hành. Hibernate query cache thông thường không tự consume mọi database change stream. Để invalidation đáng tin có thể:

- Đưa write qua cùng service/Hibernate khi khả thi;
- Phát invalidation event sau commit, có outbox/replay và idempotency;
- Evict/refresh query regions liên quan;
- Dùng TTL hard bound hoặc chuyển sang precomputed read model;
- Không query-cache những kết quả không thể invalidating đúng mức yêu cầu.

## 13. Bulk update/delete và persistence context stale

Một lệnh bulk update không nhất thiết hydrate/đi qua lifecycle của từng managed entity:

```java
int changed = entityManager.createQuery(
    "update Product p set p.status = :newStatus " +
    "where p.tenantId = :tenant and p.categoryId = :category")
    .setParameter("newStatus", Status.INACTIVE)
    .setParameter("tenant", tenantId)
    .setParameter("category", categoryId)
    .executeUpdate();
```

Sau khi bulk update, entity `Product` **đã load trong persistence context hiện tại** có thể giữ field cũ. Hibernate/JPA không thể mặc định cập nhật mọi Java object trong L1 từ một SQL bulk statement. Vì vậy:

1. Xét `flush` các thay đổi pending trước bulk operation khi cần.
2. `clear` hoặc `refresh` các managed entities liên quan theo policy để tránh dùng state cũ.
3. Kiểm tra L2 và query cache invalidation do Hibernate/provider thực hiện; không đánh đồng với L1 clear.
4. Không tự re-cache L1 stale state vào Spring/Redis sau bulk write.

Trong Spring Data JPA, `@Modifying(clearAutomatically = true)` và `flushAutomatically` có thể hỗ trợ một số đường update, nhưng cần hiểu chính xác thời điểm flush/clear và giao dịch. Không bật tùy tiện khi entity còn thay đổi chưa flush vì có thể làm mất pending changes.

### 13.1. Entity `@Version` không tự bảo đảm optimistic check cho mọi bulk SQL

JPQL bulk update và SQL trực tiếp có thể bypass cơ chế version checking thường thấy khi flush một managed entity. Nếu ứng dụng dùng `dataRevision`/`@Version` để giữ cache đúng, phải xác minh bulk update có tăng version hoặc có cơ chế invalidation phù hợp. Không giả định mọi `UPDATE products` đều tạo revision mới vì entity đã khai báo `@Version`.

## 14. Native SQL và “synchronized query spaces”

Hibernate có các cơ chế dành cho native queries để thông báo/query spaces liên quan khi muốn xử lý cache synchronization. Tùy phiên bản/API, có thể sử dụng các phương thức như `addSynchronizedEntityClass` hoặc `addSynchronizedQuerySpace` trên một `NativeQuery` tương ứng.

Ví dụ minh họa cấu trúc:

```java
import org.hibernate.Session;
import org.hibernate.query.NativeQuery;

Session session = entityManager.unwrap(Session.class);

NativeQuery<Long> q = session.createNativeQuery(
    "select p.id from products p " +
    "where p.tenant_id = :tenant and p.category_id = :category " +
    "order by p.id",
    Long.class);

q.addSynchronizedEntityClass(Product.class);
q.setParameter("tenant", tenantId);
q.setParameter("category", categoryId);
q.setCacheable(true);
q.setCacheRegion("product.query.nativeByCategory.v1");

List<Long> ids = q.getResultList();
```

Đây là **mẫu minh họa API Hibernate**, không phải một ví dụ portable JPA; signature của native query typed mapping, generics và method có thể khác theo Hibernate version. Cần tra đúng API được dùng và test bằng SQL thật trong môi trường phát triển.

**Ý nghĩa quan trọng:** khai báo đúng affected query spaces giúp ORM biết query **phụ thuộc vào đâu** để kiểm tra freshness/invalidation. Nhưng một native query dùng view, CTE, function hoặc join tới nhiều bảng có thể phụ thuộc **nhiều spaces**; đồng bộ chỉ `Product.class` khi query thật phụ thuộc cả inventory/pricing có thể chưa đủ.

### 14.1. Không đoán query spaces từ tên trả về

Một query:

```sql
SELECT p.id
FROM products p
JOIN product_prices x ON x.product_id = p.id
WHERE x.currency = :currency AND x.amount <= :maxPrice;
```

Tuy trả về `Product` IDs, kết quả còn phụ thuộc **`product_prices`**. Nếu giá thay đổi nhưng query cache chỉ đánh dấu phụ thuộc `products`, result có thể stale. Cần khai báo dependencies theo SQL thực, hoặc không cache query này nếu không kiểm soát được invalidation.

## 15. Cache consistency phụ thuộc transaction, flush và isolation

Trên một transactional service:

```text
T1: BEGIN
T2: EntityManager persist Product(id=4, ACTIVE)
T3: query active products trước khi flush/commit
T4: COMMIT
T5: request từ transaction khác đọc query cache
```

Kết quả phụ thuộc Hibernate flush mode, transaction isolation, query execution, thứ tự ghi cache và invalidation. Không nên chỉ dựa vào “query cache đã bật” để bảo đảm một transaction nhìn thấy mọi thay đổi chưa commit theo hợp đồng riêng.

### 15.1. Query cache không thay snapshot isolation

Một transaction dùng database `READ_COMMITTED` hoặc `REPEATABLE_READ` có quy tắc visibility riêng. Query cache do ORM quản lý là một lớp phía trên; việc kết hợp cache với isolation levels cần kiểm thử đường đọc/write tương ứng. Cache **không tự nâng** hệ thống lên serializable/linearizable reads.

### 15.2. Spring `@Transactional` không đồng bộ mọi cache thành một transaction

Một database transaction, Hibernate L2, query results region và Spring Redis cache có thể dùng backend khác nhau. `@Transactional` của Spring không tự biến tất cả thành **một atomic commit xuyên DB+Redis+Caffeine**.

Đối với data consistency quan trọng:

- Invalidate sau **commit thành công**, không phải trước khi DB đã quyết định;
- Dùng outbox/bounded retry khi không chấp nhận mất invalidation;
- Chặn result loader đến muộn ghi lùi version;
- Dùng read-your-writes watermark/authoritative DB read ở đường cần mạnh;
- Cân nhắc không cache các query cực nhạy độ mới.

### 15.3. Spring `@Cacheable` bên ngoài transaction còn có thể che logic ORM

Nếu `@Cacheable` ở service trả DTO đã cached, method body không chạy, nên `@Transactional`/EntityManager bên trong cũng có thể **không được thực thi theo đường bình thường**. Điều này hợp lý với read-only service result cache nhưng cần rõ rằng validation/authorization/audit **phải chạy trước cache hit** nếu chúng là yêu cầu bắt buộc của request.

## 16. Multi-tenant, security filter và soft delete

Query cache trong ứng dụng đa tenant cần đặc biệt thận trọng. Một SQL/HQL query có thể phụ thuộc:

```text
tenantId
currentRole / permission scope
locale
softDelete flag
businessDate / effectiveTime
featureFlags / priceTier
enabled Hibernate filters
row-level security context tại database
```

Không nhất thiết tất cả các trường đều được ORM đưa vào một cache key theo mặc định; những điều kiện nằm **ngoài ORM** (database row-level security, session-level variables, security predicate trong interceptor) cần được thiết kế/kiểm chứng riêng.

### 16.1. Cross-tenant leak do query cache key không có đủ scope

```text
Tenant A: SELECT * FROM products WHERE category='books'
Tenant B: SELECT * FROM products WHERE category='books'
```

Nếu ứng dụng dựa vào một PostgreSQL RLS setting được truyền ngoài parameters của ORM nhưng query key không phân biệt context thật sự, cached result có nguy cơ bị dùng lại sai tenant. Không suy Hibernate tự biết toàn bộ thread-local security context của bạn.

Biện pháp an toàn:

1. Đưa tenant đã xác thực vào query predicate/bind parameter hoặc cơ chế multi-tenancy chính thức đã kiểm chứng của Hibernate.
2. Tách namespace/cache region/SessionFactory theo tenant nếu kiến trúc yêu cầu.
3. Kiểm thử hai tenant có cùng ID/category nhưng data khác nhau.
4. Đừng cache những query phụ thuộc chính sách quyền động nếu không có version/invalidation đúng.
5. **Authorization phải được kiểm tra riêng**; query cache hit không đồng nghĩa caller được phép đọc.

### 16.2. Soft delete và thay đổi điều kiện lọc

`@Where`, `@Filter` hoặc logic xóa mềm có thể thay đổi tập kết quả. Nếu một entity chuyển từ `ACTIVE` sang `DELETED`, query result list phải được invalidated, bất kể entity state trong L2 đã sửa. Nếu predicate filter phụ thuộc tham số request, test cache keys phân biệt tham số đó.

### 16.3. Dữ liệu phụ thuộc thời gian hoặc policy ngoài DB

Nếu permission thay đổi trong external IdP mà database entity chưa thay, Hibernate query spaces không có timestamp update để phát hiện. Không query-cache một danh sách “được phép xem” chỉ bằng entity changes nếu source of truth của quyền nằm ngoài ORM.

## 17. Cấu hình vùng: query results và update timestamps cần lifecycle khác nhau

Khi chọn cache provider cho Hibernate, thường có những loại vùng:

- **Entity region:** cache state theo entity ID; strategy và expiration theo domain.
- **Collection region:** cache associations nếu được cấu hình.
- **Query results region:** cache result của query opt-in; có thể tách theo loại query.
- **Update timestamps region:** metadata dùng kiểm tra query cache entry còn hợp lệ.

Không áp cùng một TTL `5 phút` cho mọi region chỉ vì “cache TTL là 5 phút”. Cần đảm bảo **invalidation markers còn tồn tại đủ lâu để nhận diện query result stale**. Hibernate có các tên region mặc định khác nhau theo version; dùng **tên thực của stack và cấu hình provider**, đừng hard-code dựa trên bài hướng dẫn version khác.

### 17.1. TTL query cache và update timestamp không phải cùng một giá trị

Giả sử query result cache giữ entry 10 phút. Nếu update marker cho bảng products bị evicted sau 1 phút, system có thể mất thông tin “products đã được cập nhật” trong lúc cached result vẫn nằm đó. Dù từng query được tính đúng tại thời điểm tạo, **không thể bảo đảm invalidation bằng timestamp nếu marker đã biến mất**.

Vì vậy các hướng dẫn Hibernate thường đặc biệt nhấn mạnh **không để update-timestamps region bị expire/evict tùy tiện**. Kiểm tra provider cụ thể về eviction/TTL và behavior khi thiếu timestamp, không dùng config Redis/Caffeine Spring cache để tự kết luận.

### 17.2. Region TTL không thay invalidation event

TTL ngắn có thể giới hạn một phần tuổi stale nếu có writer ngoài ORM, nhưng **không thay thế** synchronized update/query-space invalidation. Với quyền/giá giao dịch, stale 1 phút vẫn có thể không chấp nhận được; đó là bài toán hợp đồng nghiệp vụ, không đơn thuần giảm TTL.

## 18. Query region invalidation: xóa vùng nào và lúc nào?

Nếu một query results region được dùng cho nhiều category hoặc nhiều tenant, clear nó toàn bộ có thể tạo load spike. Nếu một query result phụ thuộc nhiều tables, chỉ xóa L2 entity region của một type có thể **không đủ**.

Mô hình:

```mermaid
flowchart TD
    W["Writer commit thay đổi products"] --> U["ORM ghi nhận update cho query spaces"]
    U --> T["Update timestamps metadata"]
    Q["Request lại JPQL"] --> R["Query result cache lookup"]
    R --> V{"Kết quả còn hợp lệ theo timestamps?"}
    V -->|Không| DB["SQL database: recompute result"]
    V -->|Có| C["Tái dùng query result"]
    DB --> P["Publish query result mới"]
```

Khi có external writer, cần một đường invalidation có chủ đích (evict query region, invalidate relevant query spaces qua API phù hợp, version namespace hoặc disable query caching cho vùng đó). API `SessionFactory.getCache()` của Hibernate có các phương thức evict query regions theo phiên bản; **xóa region rộng không đồng nghĩa evict mọi entity L2 và ngược lại**.

### 18.1. Không purge tất cả cache khi sửa một row

Một giải pháp “an toàn” nhưng nguy hiểm về hiệu năng:

```text
Mỗi lần UPDATE products:
  evict all query regions
  evict all entity regions
  clear Spring Redis DTO cache
```

Khi write QPS cao, cách này có thể khiến cache luôn lạnh, tạo stampede và database overload. Tốt hơn:

- Thiết kế query result regions theo **dependency domain**;
- Chọn chính xác query types có reuse cao;
- Invalidation theo query-space của Hibernate khi update qua ORM;
- Với dữ liệu thường đổi, cân nhắc read model/aggregate snapshot thay query cache;
- Đo số evictions và SQL phát sinh sau mỗi lần commit.

### 18.2. Query cache metadata không tự phát event xóa CDN

Nếu API response đi qua CDN, một update Hibernate query-space timestamp có thể làm ORM query cache invalidation, nhưng **không tự purge cached HTTP response** ở CDN và **không tự clear Caffeine L1 của Spring Cache service**. Phải thiết kế hợp đồng invalidation end-to-end.

## 19. Query cache và vấn đề N+1

Truy vấn:

```java
List<Product> products = repository.findByCategory(categoryId);

for (Product p : products) {
    // p.getBrand() có thể LAZY và trigger query riêng
    log.info("Brand: {}", p.getBrand().getName());
}
```

Nếu mỗi product lazy-load `Brand` bằng một `SELECT` riêng, query result cache hit **không tự loại bỏ N+1**. Ngay cả khi danh sách `Product` được cache, các association `Brand` vẫn có thể bị fetch riêng nếu không có L1/L2 hit phù hợp.

Những hướng tối ưu thường nên xét **trước** query caching:

| Vấn đề | Kỹ thuật đáng xem |
| --- | --- |
| N+1 to-one | `JOIN FETCH`/EntityGraph phù hợp, batch fetch, projection |
| N+1 to-many | Batch fetching, query chuyên dụng, DTO aggregation |
| Nhiều row vì fetch join collection | Điều chỉnh fetch plan, tách query, tránh page sai |
| Query lọc/sort chậm | Index, predicate sargability, query plan, statistics DB |
| Count query đắt | Read model/precomputed count, cache có invalidation phù hợp |
| Query kết quả hiếm lặp | Không query-cache; tối ưu index/SQL |
| Dataset nhiều thay đổi | CQRS/materialized view/event-driven snapshot |

### 19.1. Đo SQL chứ không chỉ đo JPA repository method calls

Một lần repository method chạy có thể phát **1 + 100 SQL** do N+1; một query cache hit có thể giảm câu query ban đầu nhưng vẫn phát SQL lazy associations sau đó. Dùng SQL instrumentation hoặc Hibernate Statistics để đếm thực tế, không kết luận từ số lần gọi method.

## 20. Khi cache projection/DTO thay vì entity

Projection có thể hợp lý hơn khi API chỉ cần một vài field:

```java
public record ProductCard(
    Long id,
    String sku,
    String name,
    java.math.BigDecimal displayPrice
) {}
```

```java
List<ProductCard> cards = entityManager.createQuery(
    "select new com.example.ProductCard(" +
    "p.id, p.sku, p.name, p.displayPrice) " +
    "from Product p where p.tenantId = :tenant " +
    "and p.categoryId = :category " +
    "order by p.createdAt desc, p.id desc",
    ProductCard.class)
    .setParameter("tenant", tenantId)
    .setParameter("category", categoryId)
    .setMaxResults(20)
    .setHint("org.hibernate.cacheable", true)
    .getResultList();
```

Class/package/fields ở snippet là ví dụ, cần đồng bộ đúng constructor và mapping. Projection có thể giảm việc hydrate entity/association, nhưng Hibernate query cache với scalar/constructor results vẫn có overhead lưu/query invalidation. Không giả định DTO projection + query cache luôn nhanh hơn entity L2; cần benchmark.

### 20.1. Cache DTO service qua Spring khác gì query-cache projection?

```java
@org.springframework.cache.annotation.Cacheable(
    cacheNames = "productCardsV2",
    key = "#tenantId + ':' + #categoryId + ':' + #page"
)
public List<ProductCard> cards(
        String tenantId, Long categoryId, int page) {
    return repository.findCards(tenantId, categoryId, page);
}
```

Spring cache này có thể bỏ toàn bộ method body khi hit, nhưng **Hibernate query-space invalidation không tự xóa DTO cache** khi bảng products thay đổi. Cần TTL, invalidation sau commit, version/key namespace và tránh mutable DTO/cross-tenant data. Key nối chuỗi thô ở đây chỉ minh họa ý tưởng, cần encoding không collision và đủ page size/sort nếu response phụ thuộc chúng.

### 20.2. Không dùng cache query cho result size quá lớn

Một query không phân trang trả 50.000 entity IDs/tuples có thể tạo entry lớn, chiếm memory, network và thời gian serialization. Nếu query chạy nhiều lần nhưng phải invalidate thường xuyên, cache này có thể là **chi phí vô ích**. Đặt limit, chọn hot queries và đo distribution của result sizes.

## 21. Cách chọn truy vấn đáng đưa vào query cache

Một query cacheable có cơ hội mang lại lợi ích khi:

- **Nhiều request lặp cùng điều kiện/parameters/paging**, tạo reuse đủ cao.
- SQL tìm tập kết quả thực sự tốn DB CPU/IO và có thể tiết kiệm khi hit.
- Tập kết quả **không đổi quá thường xuyên**, tránh invalidate toàn query space liên tục.
- Result cardinality vừa phải, không làm memory/serialization quá lớn.
- Query không phụ thuộc giá trị biến động ẩn (thời gian thực, role ngoài ORM, DB RLS chưa được key theo scope).
- Nhà cung cấp L2/query cache có **topology và invalidation** phù hợp khi nhiều pod cùng truy cập.

**Đừng bật query cache cho mọi repository method.** Các truy vấn search có 20 filter và giá trị tự do rất dễ tạo hàng triệu tổ hợp key; xác suất lặp lại nguyên điều kiện thấp dù tổng QPS cao.

### 21.1. Ma trận lựa chọn

| Query mẫu | Reuse | Tần suất cập nhật | Đánh giá sơ bộ |
| --- | --- | --- | --- |
| Danh mục sản phẩm phổ biến theo category, page 0 | Cao | Thấp/vừa | Có thể đáng query-cache |
| Danh sách cấu hình bất biến theo version | Cao | Rất thấp | Thường phù hợp cache, đôi khi chỉ entity L2/Spring DTO cache là đủ |
| Count số sản phẩm theo tenant | Vừa | Cao | Cân nhắc; update invalidation có thể làm cache miss liên tục |
| Full-text search nhiều query tự do | Thấp mỗi key | Cao | Thường ưu tiên search engine/index hơn ORM query cache |
| Trang số 9.999 với offset tùy ý | Rất thấp | Vừa | Ít lợi ích, key churn |
| Giá “áp dụng ngay bây giờ” | Vừa | Phụ thuộc thời gian/quy tắc | Cẩn trọng, thường cần expiration/time buckets |
| Danh sách quyền người dùng hiện tại | Có thể cao | Nhạy cảm | Không dùng cache nếu không kiểm soát revocation/scope |
| Aggregate nightly report | Cao trong ngày | Định kỳ | Có thể cache snapshot/version hoặc materialized view |

**Mỗi nhận định là giả thuyết cần benchmark**, không phải quy tắc cấm tuyệt đối. Độ lớn bảng, index, kết quả truy vấn và tần suất write thực tế quyết định lựa chọn.

### 21.2. Tỷ lệ hit không phải toàn bộ bài toán

Một cache có hit 95% trên query vốn chỉ tốn 0,1 ms có thể không đem lại lợi ích đáng kể, trong khi vẫn giữ metadata/invalidation. Một cache có hit 60% trên query tốn 200 ms có thể đáng giá nếu freshness và overhead phù hợp.

Thước đo nên là **DB CPU/IO giảm bao nhiêu, API p95/p99 cải thiện bao nhiêu, và kết quả có còn đúng sau các write**.

## 22. Mô hình chi phí: query hit chưa chắc là request nhanh

Xét một entity-returning query với kết quả 20 products:

```text
Không dùng query cache:
  SELECT query (có index tốt)    = 8 ms
  Entity hydration              = 2 ms
  Tổng                         ≈ 10 ms

Query cache hit, layout cần resolve entity state:
  Query cache lookup             = 1 ms
  20 entity L2 lookups          = 2 ms
  5 entity L2 misses × 2 ms     = 10 ms
  Tổng                         ≈ 13 ms
```

Số liệu **hoàn toàn minh họa** để thấy rằng một query cache hit có thể **chậm hơn query SQL tốt** nếu entity L2 miss hoặc serialization/remote cache đắt. Với phiên bản/layout lưu state đầy đủ hơn, đường resolve và chi phí thay đổi.

### 22.1. Break-even theo các thành phần

```text
T_no_cache ≈
    querySQL + DB_rows_transfer + ORM_hydration

T_query_cache_hit ≈
    queryCacheLookup
  + resultDeserialization
  + entityStateResolution (nếu cần)
  + lazyAssociationsSQL (nếu có)

Benefit ≈ T_no_cache - T_query_cache_hit
```

Nếu `Benefit < 0`, query cache làm tăng latency dù metric báo “hit”. Cần đo **p95/p99**, không chỉ giá trị trung bình, vì network cache, GC và database pool có tail latency.

### 22.2. Việc invalidation tạo chi phí vô hình

Giả sử một query hot có 100 req/s và bị invalidated trung bình 20 lần/s vì writes. Ngay cả khi có hit giữa các lần invalidation, mỗi đợt có thể gây nhiều request đồng thời tranh nạp result, gây stampede. Nếu cache provider không coalesce cùng query key, DB có thể nhận nhiều lượt SELECT sau mỗi invalidation.

**Lợi ích ròng** phải trừ chi phí:

- Cache put/read/serialization;
- Memory của query results và update timestamps;
- Invalidation fan-out, replication network;
- DB work khi entry hết hạn hoặc bị evict;
- Additional entity loads/lazy associations;
- Chi phí vận hành/debug consistency.

## 23. Query key cardinality và cache stampede

Một query với tham số:

```text
tenantId × categoryId × status × locale × page × pageSize × sort
```

có thể tạo số biến thể rất lớn, mặc dù một vài tổ hợp chiếm phần lớn traffic.

### 23.1. Ví dụ phân phối key không đồng đều

```text
Tổng request truy vấn: 10.000 request/phút
80% tới 20 hot combinations
20% tới 8.000 unique combinations
```

Những hot combinations có thể đáng cache, còn phần long-tail dễ tạo **churn** và eviction. Các cách giảm:

1. Chỉ opt-in một vài query cố định có reuse tốt.
2. Chuẩn hóa query parameters theo domain, tránh nhiều biểu diễn tương đương.
3. Giới hạn số page/size/query variants được cache nếu provider và application policy cho phép.
4. Phân tách vùng cache hot results khỏi long-tail.
5. Định cỡ TTL/entry count và đo put-to-hit ratio.

### 23.2. Cache misses sau invalidation có thể cùng lúc

```mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant C as Request C
    participant Q as Query cache
    participant DB as Database
    A->>Q: GET same query K
    B->>Q: GET same query K
    C->>Q: GET same query K
    Q-->>A: STALE / MISS
    Q-->>B: STALE / MISS
    Q-->>C: STALE / MISS
    A->>DB: SELECT...
    B->>DB: SELECT...
    C->>DB: SELECT...
```

Không mặc định Hibernate query cache thực hiện **single-flight xuyên nhiều Session/pod** chỉ vì dùng cùng key. Một số provider có locking/coordination nhưng hợp đồng phụ thuộc implementation.

**Có thể giảm tải bằng:**

- Thiết kế query/result hot set nhỏ, đồng bộ refresh sau commit có quota.
- Connection pool và source concurrency cap.
- Coalescing ở application layer nếu đường query rất đắt và cho phép.
- Đưa aggregate ra read model cập nhật định kỳ nếu writes nhiều.
- Tránh clear toàn query cache sau mỗi transaction.

### 23.3. Không dùng Redis distributed lock như “bùa chữa tất cả”

Một lock xuyên pod để chỉ một instance recompute query K cần timeout, fencing, owner token, xử lý crash và key version. Nếu lock quá rộng có thể tăng latency, nếu TTL lock hết trước khi loader xong có thể có hai loader. Trước khi tự tạo distributed lock, đo xem ORM query cache **thực sự** gây stampede có hại không và liệu một read model/SQL tối ưu có đơn giản hơn.

## 24. Caffeine, Redis và JCache: chọn provider cho Hibernate thế nào?

Một ứng dụng Spring Boot có thể đồng thời chứa:

```text
Spring CacheManager:        RedisCacheManager / CaffeineCacheManager
Hibernate RegionFactory:    JCache provider hoặc provider Hibernate tương thích
Hibernate Query Cache:      sử dụng regions của RegionFactory
Hibernate Entity L2 Cache:  cũng sử dụng regions của RegionFactory
```

Những phần này **không tự kết nối chỉ vì cùng dependency**. Nếu Spring Cache dùng Redis nhưng Hibernate L2 là một JCache provider local trong JVM, thì **ORM query/entity cache vẫn là cache local**, không chia sẻ thông qua Spring RedisCacheManager.

### 24.1. Caffeine trong Hibernate và Caffeine trong Spring

Caffeine native/`CaffeineCacheManager` là cache cấp JVM rất nhanh. Một **JCache provider tương thích** có thể dùng Caffeine làm backend trong Hibernate thông qua Hibernate JCache integration, nếu dependencies/version và provider được cấu hình đúng. Nhưng:

- Hai cache managers khác nhau không mặc nhiên chia sẻ cùng entry.
- Cache query/result region TTL/eviction phải tuân Hibernate provider contract.
- Local cache nhiều pod không có global invalidation tự động chỉ vì mọi pod có Caffeine.

Nếu nhiều JVM độc lập cùng truy cập database, **local Hibernate query cache metadata** có thể không nhận update xảy ra ở JVM khác, trừ khi provider/invalidation topology giải quyết đúng.

### 24.2. Redis có tự trở thành Hibernate L2 không?

**Không.** Redis là một backend lưu trữ phổ biến; muốn Hibernate L2/query cache dùng Redis, cần **RegionFactory/adapter/provider** hỗ trợ semantics Hibernate, cùng cấu hình regions, concurrency và timestamps phù hợp. Không dùng `RedisTemplate`/`RedisCacheManager` theo bản năng rồi coi đó là Hibernate query cache.

Nếu muốn giảm phức tạp, có thể:

- Bỏ Hibernate query cache, giữ entity L2 cục bộ nếu đủ và an toàn.
- Cache DTO result ở tầng Spring Redis có invalidation do ứng dụng quản lý.
- Dùng distributed Hibernate cache provider được hỗ trợ và kiểm thử kỹ.

Mỗi lựa chọn có một **chủ sở hữu invalidation khác nhau**. Trộn không kiểm soát dễ gây stale rất khó tìm.

### 24.3. Cluster time/replication và độ bền metadata

Với distributed provider, query cache metadata và entity regions có thể chịu network delay, replica lag hoặc failover. Một ứng dụng thấy query result cũ sau failover là rủi ro cần kiểm chứng, nhất là nếu **update-timestamp marker** không được lưu/sao chép tương ứng. Đừng suy rằng Redis replication bất đồng bộ tự cung cấp một distributed, strongly consistent Hibernate query cache.

## 25. Multi-pod: một write có invalidating được mọi nơi không?

Ví dụ ba pod chạy Spring Boot:

```mermaid
flowchart LR
    A["Pod A: Hibernate SessionFactory + query cache"] --> DB["Database"]
    B["Pod B: Hibernate SessionFactory + query cache"] --> DB
    C["Pod C: Hibernate SessionFactory + query cache"] --> DB
    A -. "Event/region coherence nếu được cấu hình" .-> B
    B -. "Event/region coherence nếu được cấu hình" .-> C
```

Nếu A cập nhật DB và invalidates **chỉ query results region local của A**, B/C có thể tiếp tục phục vụ result cũ. Query-cache consistency qua cluster phụ thuộc:

- Timestamps/result regions được chia sẻ hay local;
- Cache provider có notification/coherence protocol không;
- Kích hoạt invalidation sau commit và xử lý retry khi mạng lỗi;
- Thứ tự event/version và khả năng pod offline quay lại;
- Tính đúng đắn của tenant/filter/query-space metadata.

### 25.1. Không có distributed invalidation thì làm gì?

Các phương án tùy hợp đồng:

1. **Không bật ORM query cache** nếu mọi pod viết dữ liệu liên tục và không có coherence.
2. Dùng cache provider phân tán đã được hỗ trợ, test invalidation sau write từ một pod sang pod khác.
3. Dùng TTL ngắn như giới hạn cuối cùng, nhưng không kỳ vọng correctness mạnh trong cửa sổ stale.
4. Dùng outbox/pubsub cho invalidation riêng **với durable replay** nếu không thể mất event, và tránh ghi lùi.
5. Cache kết quả/read model ở tầng ứng dụng với version snapshot và một chủ sở hữu update.

**TTL không thay thế authorization hoặc revocation.** Nếu không thể bảo đảm coherence, những truy vấn nhạy cảm có thể cần đọc DB trực tiếp.

## 26. Thực hành đo bằng Hibernate Statistics

Hibernate cung cấp `Statistics` cho phép quan sát những chỉ số như **query cache hit/miss/put**, entity second-level cache và SQL prepared statement count (tên API phụ thuộc version). Ví dụ read-only diagnostic:

```java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);
Statistics stats = sessionFactory.getStatistics();

long queryHits = stats.getQueryCacheHitCount();
long queryMisses = stats.getQueryCacheMissCount();
long queryPuts = stats.getQueryCachePutCount();
long entityL2Hits = stats.getSecondLevelCacheHitCount();
long entityL2Misses = stats.getSecondLevelCacheMissCount();
long preparedStatements = stats.getPrepareStatementCount();
```

`entityManagerFactory` được inject từ Spring/JPA trong ứng dụng. Cần bật Hibernate statistics khi muốn các counter được cập nhật. Ví dụ chỉ đọc giá trị các metric, chưa có timer và không thay cho SQL tracing.

### 26.1. Không đo hai lần query trong cùng persistence context rồi kết luận L2 hit

Test dễ sai:

```java
@Transactional
void testSomething() {
    Product a = entityManager.find(Product.class, id);
    Product b = entityManager.find(Product.class, id);
    // Lần hai có thể trả từ L1; chưa chứng minh entity L2 hoạt động.
}
```

Muốn phân biệt L1/L2/query:

1. **Seed data** và commit trước lúc bắt đầu đo.
2. Chạy query cacheable trong một transaction/EntityManager.
3. Kết thúc transaction, mở **transaction/EntityManager khác** cho cùng query parameters.
4. So `query cache hit/miss` và **SQL count**; sau đó thử `find` entity ID với L2 để đo riêng.
5. Update entity/bảng bằng giao dịch khác; xác nhận query result được recompute.
6. Khi test invalidation qua nhiều node, thực hiện write ở node A và read ở B, không giả định một Spring TestContext sẽ tự mô phỏng cluster.

### 26.2. Ví dụ integration test với `TransactionTemplate`

Giả định `ProductRepository.cachedIdsByCategory(...)` là một method query JPA đã được bật Hibernate query cache bằng `@QueryHints`, trả `List<Long>`; `TransactionTemplate` và `SessionFactory` dùng cùng `EntityManagerFactory`:

```java
import static org.junit.jupiter.api.Assertions.*;
import java.util.List;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.transaction.support.TransactionTemplate;

@SpringBootTest
class QueryCacheIntegrationTest {
    @Autowired
    TransactionTemplate tx;

    @Autowired
    ProductRepository repository;

    @Autowired
    SessionFactory sessionFactory;

    @Test
    void sameQueryAcrossTransactionsCanHitQueryCache() {
        Statistics stats = sessionFactory.getStatistics();
        stats.setStatisticsEnabled(true);

        // Cần seed test data và commit trước khi clear counters.
        // Test setup còn phải đảm bảo region/query key không có sẵn
        // từ một test song song khác.
        stats.clear();

        List<Long> first = tx.execute(status ->
            repository.cachedIdsByCategory("tenant-A", 9L));
        long hitsAfterFirst = stats.getQueryCacheHitCount();

        List<Long> second = tx.execute(status ->
            repository.cachedIdsByCategory("tenant-A", 9L));
        long hitsAfterSecond = stats.getQueryCacheHitCount();

        assertNotNull(first);
        assertEquals(first, second);
        assertTrue(hitsAfterSecond > hitsAfterFirst,
            "Expected query cache hit across distinct transactions");
    }
}
```

**Đây là skeleton minh họa:** repository method/cache provider/fixture phải được định nghĩa, query result caching phải bật, và cần cô lập region/test data. Không bảo đảm nó chạy nếu test dùng JTA hoặc transaction/EntityManager lifecycle khác giả định. Trong cùng một process có test khác/transaction concurrency, `stats.clear()` và aggregate counter có thể gây test flaky; chạy isolated suite hoặc đo metric theo region với đúng API phiên bản.

**Assertion đúng điều gì?** Query result cache hit tăng sau lần gọi tiếp theo. Nó **không mặc định chứng minh SQL count = 0**, vì dạng cached result có thể vẫn phải load entity state hoặc associations.

### 26.3. Test invalidation sau cập nhật

```text
Setup:
  Seed Product p4 ở DRAFT, commit.
  Run cached query ACTIVE, nhận [p1,p2,p3].

Act:
  Trong transaction khác qua Hibernate,
  đổi p4.status = ACTIVE, flush và commit.

Assert:
  Transaction mới chạy cùng cacheable query
  thấy p4 trong tập kết quả.
  Query cache entry cũ không được coi là hợp lệ.

Mở rộng:
  Thử native SQL/JDBC writer ngoài Hibernate.
  Nếu không có invalidation event, test có thể lộ stale.
```

Khi test query result set, so sánh nội dung và order, không chỉ đếm số phần tử. Một update có thể thay đổi thứ tự mà không thay count.

## 27. Benchmark đúng: giảm SQL, không tăng lỗi dữ liệu

Một thử nghiệm đáng tin nên so sánh ba cấu hình với cùng tập dữ liệu, request distribution và mức write:

| Kịch bản | L1 | Entity L2 | Query result cache |
| --- | --- | --- | --- |
| Baseline A | Persistence context thông thường | Tắt | Tắt |
| Baseline B | Persistence context thông thường | Bật cho entity phù hợp | Tắt |
| Candidate C | Persistence context thông thường | Bật có chọn lọc | Bật một số query cố định |

Có thể thêm candidate D: cache DTO service bằng Spring Redis/Caffeine **thay vì** Hibernate query cache, nhưng phải đảm bảo hai phương án có cùng consistency contract. Không đem `TTL=10 phút, stale cho phép` so với `always fresh database read` rồi kết luận phương án cache tốt hơn mà bỏ qua correctness.

### 27.1. Workload mô phỏng đúng traffic

```text
Dataset:
  2 triệu Product, phân theo 100 tenant, 1000 category
  20 hot categories chiếm 70% truy cập
  30% request ở page 0, 70% ở các page khác

Read workload:
  query ACTIVE by tenant/category/page
  query count / projection hỗn hợp

Write workload:
  insert/delete/update status hoặc category
  native SQL job chạy song song nếu production có

Tỷ lệ:
  80% reads / 20% writes (chỉ là ví dụ minh họa)
```

Không phải tỷ lệ 80/20 luôn đúng. Đo từ access logs/metrics thật, tránh dùng benchmark 100% read nếu production thay đổi bảng liên tục.

### 27.2. Các kết quả cần ghi

| Chỉ số | Đo bằng | Tiêu chí |
| --- | --- | --- |
| SQL statements/request | Hibernate stats, SQL tracer | Có giảm thật không? |
| DB CPU/IO/locks | Database metrics | Chi phí nguồn giảm? |
| ORM query cache hit/miss/put | Hibernate Statistics | Candidate có reuse hay chỉ churn? |
| Entity L2 hit/miss/put | Hibernate Statistics | Entity state có hit hay cần DB? |
| Result size/key count | Cache provider metrics | Có vượt RAM budget? |
| API p50/p95/p99 | Load test/APM | Latency cuối cùng cải thiện? |
| GC pause/heap | JVM profiler/metrics | Serialization/retention có tăng GC? |
| Update-to-visible latency | Consistency tests | Sau write, reader thấy version mới đúng hạn? |
| Wrong tenant/permission responses | Contract tests/security monitoring | Phải bằng 0 theo hợp đồng |
| Failure recovery | Fault injection | Khi cache outage, nguồn có còn chịu tải? |

**Không chỉ đo trên một pod** nếu production nhiều pod và provider local. Với distributed cache, network roundtrip, replication/failover và query region invalidation có thể thay đổi hoàn toàn lợi ích.

### 27.3. Phát hiện “hit rate đẹp nhưng source vẫn bị đánh”

Ví dụ minh họa:

```text
Query cache hits:           98%
Entity L2 misses/query:    15
DB lazy select/query:      8
Total SQL per request:     23
```

Chỉ nhìn 98% hit dễ kết luận thành công. Nhưng nếu vẫn có 23 SQL vì materialization/associations, tối ưu fetch plan có thể hiệu quả hơn tăng dung lượng query cache.

## 28. Khi cần freshness mạnh: bypass cache đúng chỗ

Không phải query nào cũng có thể phục vụ từ bản sao cache chưa kiểm chứng:

- Quyết định tồn kho/đặt giữ hàng;
- Chốt số dư hoặc trạng thái thanh toán;
- Kiểm tra khóa/permission vừa thu hồi;
- Đọc sau ghi yêu cầu revision cụ thể;
- Truy vấn khóa hàng (`SELECT FOR UPDATE` / pessimistic locking).

### 28.1. Bypass ORM query cache

Không gắn `cacheable=true` cho một query nhạy dữ liệu; Hibernate query result cache thường **opt-in từng query**. Nếu có abstraction khởi tạo query cacheable mặc định, cần tắt đúng provider hint/API theo đường thực thi:

```java
// Query này luôn chạy theo đường không opt-in query-result cache.
List<Product> items = entityManager.createQuery(
    "select p from Product p where p.tenantId = :tenant",
    Product.class)
    .setParameter("tenant", tenantId)
    .setHint("org.hibernate.cacheable", false)
    .getResultList();
```

**Cảnh báo:** chỉ tắt query result cache chưa chắc tắt entity L2/persistence context. Nếu cần bảo đảm “đọc DB mới nhất theo isolation đã định”, phải kiểm soát `CacheRetrieveMode`/`CacheMode`, flush/clear/refresh và transaction isolation theo chính sách. Không suy “`cacheable=false` = SQL luôn lấy trạng thái mới nhất tuyệt đối” khi persistence context còn entity state cũ hoặc database replica lag.

### 28.2. JPA shared cache mode ảnh hưởng entity L2, không thay query semantics

JPA có `CacheRetrieveMode` và `CacheStoreMode` để điều khiển tương tác shared entity cache ở những đường API phù hợp. Chúng không đơn giản thay thế `org.hibernate.cacheable` của query result cache. Khi cần consistency mạnh, xác định rõ đang bypass **cache nào** và test SQL/trạng thái entity trong transaction thật.

### 28.3. Pessimistic locking không được suy từ cached result

Một query `PESSIMISTIC_WRITE` cần database lock theo isolation/provider. Không dùng một cached query ID list như bằng chứng database đã lock row. Hibernate có quy tắc về cache và lock modes theo API; hãy test query có khóa với backend DB thật và không dùng cache hit làm tiêu chí.

## 29. Runbook khi query cache làm kết quả stale hoặc tăng latency

### Pha A — Phân biệt nguồn stale

1. Query sai result set hay entity state sai? Có thiếu/thừa ID, sai thứ tự, field cũ?
2. Request đang ở **cùng EntityManager L1** hay Session mới?
3. Query result cache hit có tồn tại? Entity L2 hit/miss ra sao?
4. Có Spring `@Cacheable`/Redis DTO cache **bên ngoài** mà không chạy ORM không?
5. Write đi qua Hibernate hay JDBC/job/trigger/service khác?
6. Query có filter soft delete, tenant, RLS, thời gian hoặc permissions phụ thuộc context ngoài query key không?
7. Update timestamps region có bị eviction/TTL quá ngắn, sai provider config hoặc không được chia sẻ giữa pod không?

### Pha B — Giảm ảnh hưởng trong lúc điều tra

1. Với endpoint correctness-critical, **bypass query cache** hoặc chuyển đường đọc nguồn theo hợp đồng.
2. Nếu chắc chắn một query region có dữ liệu lỗi, dùng API evict/invalidate **đúng region** và đánh giá DB load trước khi clear.
3. Bảo vệ DB bằng admission, bounded query concurrency, timeout/circuit breaker ở tầng phù hợp.
4. Không `FLUSHALL` Redis dùng chung hoặc evict mọi ORM region chỉ để khắc phục một cache key khi chưa hiểu blast radius.
5. Trường hợp cross-tenant/security leak, ưu tiên chặn/phục hồi tính đúng đắn trước hit rate/latency.

### Pha C — Sửa cơ chế

- Nếu entity state cũ trong L1: điều chỉnh transaction scope, clear/refresh thích hợp.
- Nếu entity L2 sai: kiểm tra update/evict và concurrency strategy/provider.
- Nếu query result stale: kiểm tra query-space dependencies, timestamps, external writes và query cache key contexts.
- Nếu SQL quá nhiều dù query cache hit: đo entity L2 misses, N+1, fetch plan, projection và query-cache layout.
- Nếu cache churn: giảm cached query variants, tối ưu SQL/index hoặc chuyển sang read model.
- Nếu nhiều node không coherent: sửa provider/invalidation topology hoặc tắt query cache cho read path đó.

### Pha D — Xác nhận hồi phục

```text
Đã phục hồi khi:
  Query đúng result set sau commit theo contract
  Không còn cross-tenant/role leak
  DB query rate/p99 dưới ngưỡng
  Query cache hit hợp lý và không tạo N+1
  L1/L2/query results đều tuân schema/version
  Không có retry/cold-cache storm sau eviction
```

Chỉ nhìn Redis/Caffeine/Hibernate cache “healthy” hoặc “hit rate tăng” không chứng minh query result đã đúng.

## 30. Kịch bản thực hành: cache danh sách sản phẩm theo danh mục

### 30.1. Bối cảnh

Ứng dụng có:

- `Product`: tenantId, categoryId, status, createdAt, price, version.
- Danh mục hot thường lặp `tenant/category`, page đầu đông traffic.
- Một số worker cập nhật product status qua Hibernate, còn nightly import dùng JDBC.
- API trả trang sản phẩm công khai, nhưng phải phân tách tenant.

### 30.2. Thiết kế thử nghiệm

```mermaid
flowchart TD
    A["GET /tenants/{tenant}/categories/{id}/products?page=0"] --> B["Authorize tenant + normalize params"]
    B --> C["Spring service"]
    C --> D["Hibernate query cacheable?"]
    D -->|HIT hợp lệ| E["Resolve projection/entities + associations"]
    D -->|MISS/STALE| F["Database indexed SELECT"]
    F --> G["Populate query result cache"]
    G --> E
    E --> H["Build public ProductCard response"]
    H --> I["HTTP Cache-Control/ETag nếu có policy"]
    W["Product writer commit"] --> J["ORM query-space invalidation"]
    J --> D
    X["Nightly JDBC import"] --> K["Outbox/change notification cần thiết"]
    K --> D
```

**Thiết kế chưa phải production đầy đủ:** đường event external import cần được định nghĩa thật, query pagination/tenant predicates chuẩn và provider phải hỗ trợ coherence nếu nhiều node.

### 30.3. Phạm vi key được cache

```text
tenant = "A"
category = 9
status = ACTIVE
page = 0
size = 20
sort = createdAt DESC, id DESC
locale = "vi-VN" chỉ thêm nếu query/result thật sự phụ thuộc locale
```

Không dùng SKU hoặc category duy nhất nếu result còn phụ thuộc tenant, page, size, sort và filter. Nếu locale chỉ được áp ở service sau query từ một bảng dịch riêng, xác định đúng dependency của ORM query và cache ngoài; đừng thêm raw HTTP headers vô nghĩa vào query key.

### 30.4. Kế hoạch thí nghiệm

1. **Baseline:** index đúng cho `(tenant_id, category_id, status, created_at, id)` theo workload thực, query không cache.
2. Bật **entity L2** cho `Product` nếu reuse theo ID cao; đo `find` và query SQL riêng.
3. Opt-in **query cache chỉ cho page 0 của hot categories** nếu truy vấn được chọn có cơ chế áp dụng điều kiện phù hợp (ở service hoặc repository).
4. Chạy read/write load, ghi query cache hit/miss và SQL prepared statements.
5. Chạy commit `DRAFT -> ACTIVE` bằng Hibernate, kiểm tra query mới có ID thêm.
6. Chạy nightly JDBC import, kiểm tra event invalidation; nếu thiếu phải sửa hoặc tắt query cache cho đường này.
7. Chạy nhiều pod; write A/read B, kiểm tra result set và field state nhất quán.
8. Ghi lại chi phí RAM/GC/network của provider và thời gian hồi phục sau cache clear.

### 30.5. Quyết định có thể là “không dùng Hibernate query cache”

Nếu bảng products đổi rất thường xuyên khiến query cache invalidate liên tục, nhưng page 0 hot vẫn cần hiệu năng, lựa chọn tốt có thể là một **precomputed ProductCard read model**, được cập nhật theo event và truy cập bằng key có generation/revision. Chọn kiến trúc vì benchmark và correctness, **không vì tính năng Hibernate đã có sẵn**.

## 31. Những nhầm lẫn phổ biến

| Nhận định sai | Điều đúng hơn |
| --- | --- |
| “Hibernate entity L2 bật rồi thì mọi `WHERE` query hit cache.” | Entity cache theo ID; tìm tập kết quả theo predicate cần query/result mechanism khác. |
| “Query cache luôn chỉ lưu entity IDs.” | Layout/thông tin lưu phụ thuộc phiên bản Hibernate, query shape và cấu hình. |
| “Query cache luôn lưu full entity.” | Không đúng mọi version/layout; state có thể phải resolve từ L1/L2/DB. |
| “JPA L1 là cache giữa mọi HTTP requests.” | Persistence context gắn với `EntityManager`/Session, không mặc định chia sẻ xuyên request. |
| “Hai lần `find` trong một transaction chứng minh L2 hit.” | Có thể cả hai trả cùng managed entity từ L1. |
| “`@Cacheable` của Spring và JPA là cùng annotation.” | Spring method-result cache và JPA entity shared cache hoàn toàn khác. |
| “Bật `hibernate.cache.use_query_cache` làm mọi query được cache.” | Thường phải opt-in từng query, ví dụ Hibernate hint `cacheable`. |
| “Bật RedisCacheManager là Hibernate dùng Redis làm query cache.” | Hibernate cần RegionFactory/provider riêng, không tự nối Spring cache. |
| “Query cache hit thì chắc chắn 0 SQL.” | Entity resolution, associations và layout có thể vẫn cần DB. |
| “Query cache sửa N+1.” | N+1 do fetch plan/associations, query result cache không tự chữa. |
| “Cache query count luôn nhanh.” | Khi writes nhiều, invalidation có thể làm gần như luôn miss. |
| “Query plan cache hit = query result cache hit.” | Plan parsing và result reuse là hai cơ chế khác. |
| “Update entity cache ID là query list tự đúng.” | Tập ID/ordering phải được recompute/invalidate khi predicate thay đổi. |
| “Bulk JPQL update sửa mọi managed Java entity ngay.” | L1 có thể stale; cần quản lý flush/clear/refresh. |
| “External JDBC write luôn được Hibernate timestamp cache nhìn thấy.” | Không mặc nhiên: cần event/invalidations hoặc không dùng query cache. |
| “Native SQL query tự khai báo đúng mọi bảng liên quan.” | Query-space synchronization/dependencies cần được xác minh. |
| “TTL của update-timestamps region muốn ngắn bao nhiêu cũng được.” | Eviction marker sớm có thể phá điều kiện kiểm tra validity. |
| “Cache key không cần tenant vì database dùng RLS.” | ORM query result key có thể không phản ánh context RLS ngoài ORM; nguy cơ cross-tenant. |
| “Dùng `ORDER BY` không có tie-breaker vẫn ổn cho pagination.” | Thứ tự các row cùng sort value có thể không ổn định. |
| “Thời gian không đổi nếu database không UPDATE.” | Truy vấn dùng current time có thể đổi kết quả dù không có write. |
| “Trong cluster, cache local ở mỗi pod tự invalidate lẫn nhau.” | Cần provider/coherence/invalidation cross-node rõ. |
| “Query cache hit rate cao chắc latency thấp.” | Query cache lookup/entity L2 misses/deserialization có thể đắt hơn SQL indexed. |
| “Đổi DTO schema chỉ ảnh hưởng Spring Redis cache.” | Hibernate cache provider cũng có region serialization/version compatibility khi phân tán. |
| “Evict toàn bộ regions sau mỗi write là giải pháp miễn phí.” | Gây cold misses/stampede và tăng DB QPS. |
| “`@Transactional` biến Hibernate cache, Spring Redis và database thành một commit.” | Không có một transaction nguyên tử xuyên các hệ khác nhau theo mặc định. |

## 32. Kịch bản kiểm thử cạnh tranh và sự cố

### 32.1. Reuse giữa hai transaction độc lập

```text
Given:
  Query Q với tenant-A/category-9/status=ACTIVE.
  Seed dữ liệu đã commit.

When:
  Transaction T1 chạy Q cacheable.
  T1 kết thúc, T2 mới chạy đúng Q.

Then:
  Query result đúng và query cache hits tăng ở lần tái sử dụng.
  Đếm SQL thực để thấy entity L2/lazy loads còn tạo truy vấn nào.
```

### 32.2. Thêm entity làm đổi membership

```text
Given:
  Query cached ACTIVE IDs = [1,2,3].

When:
  Transaction mới persist Product 4 thuộc cùng category,
  status ACTIVE, flush và commit.

Then:
  Q chạy sau commit phải thấy ID=4 theo contract.
  Query cache không được giữ vô hạn [1,2,3].
```

### 32.3. Update field ảnh hưởng thứ tự

```text
Given:
  Q = order by createdAt desc, id desc, page 0 size 20.

When:
  Entity thay đổi một sort field hoặc một record mới được chèn.

Then:
  Page mới đúng membership và ordering.
  Không chỉ assert result count giữ nguyên.
```

### 32.4. Bulk JPQL update

```text
Given:
  Session S đã load Product 2 ACTIVE.

When:
  JPQL bulk update Product 2 thành INACTIVE.

Then:
  Kiểm tra managed entity trong S sau bulk update.
  Sau clear/new Session, query result đúng.
  Region invalidation theo provider/hệ thống hoạt động.
```

### 32.5. Native SQL và external JDBC writer

```text
Given:
  Query cache có result từ bảng products + product_prices.

When:
  Native SQL/Hibernate update product_prices,
  hoặc service ETL trực tiếp ghi bảng này.

Then:
  Query mới không được trả result cũ.
  Nếu thiếu query-space invalidation/outbox, test phải FAIL,
  rồi sửa kiến trúc hoặc không query-cache đường này.
```

### 32.6. Hai tenant có cùng category ID

```text
Given:
  Tenant A và B đều có categoryId=9.

When:
  A truy vấn trước; B truy vấn cùng categoryId.

Then:
  B không nhận Product IDs/fields của A.
  Thử cả Hibernate filter, native query và DB RLS context.
```

### 32.7. Nhiều pod cập nhật luân phiên

```text
Given:
  Pod A, B dùng cùng database; query regions có provider được cấu hình.

When:
  Pod A COMMIT update Product 4.
  Pod B truy vấn cached Q trước đó.

Then:
  B thấy kết quả hợp lệ theo consistency contract.
  Nếu local cache không có coherence, test sẽ lộ vấn đề.
```

### 32.8. Provider eviction và timestamp metadata

```text
Given:
  Query results giữ được 10 phút.

When:
  Tạo pressure lên timestamps region và query regions.

Then:
  Không để stale results được xem hợp lệ do mất marker update.
  Quan sát eviction/TTL/provider behavior theo version.
```

### 32.9. Stampede sau invalidation

```text
Given:
  Một hot query Q có 500 requests đồng thời.

When:
  Writer COMMIT khiến query result entry invalidated.

Then:
  DB load/QPS và p99 nằm trong ngưỡng.
  Nếu 500 source queries cùng chạy, xem coalescing/quota/read model.
```

### 32.10. Ảnh hưởng của `@Cacheable` tầng service

```text
Given:
  Spring service cache DTO kết quả của repository Q.
  Hibernate query cache cũng bật cho Q.

When:
  Lần gọi đầu tạo cả hai caches.
  Lần tiếp theo hit Spring method cache.

Then:
  Hibernate query result cache hit có thể không tăng,
  vì repository chưa được gọi.
  Sau DB write, phải invalidate cả data cache cần thiết.
```

## 33. Tự kiểm tra

**Câu 1.** L1 persistence context khác L2 entity cache ở phạm vi và đối tượng lưu như thế nào?

**Câu 2.** Vì sao Hibernate L2 đã cache toàn bộ 100 `Product` theo ID mà JPQL `WHERE status='ACTIVE' ORDER BY createdAt` vẫn có thể chạy SQL?

**Câu 3.** Query cache của Hibernate có luôn chỉ lưu danh sách entity IDs không?

**Câu 4.** Một cached query result có 20 IDs, nhưng entity L2 chỉ có state của 5 IDs. Điều gì có thể xảy ra khi cache hit?

**Câu 5.** `hibernate.cache.use_query_cache=true` có tự cache tất cả JPQL không?

**Câu 6.** Phân biệt `jakarta.persistence.Cacheable`, `org.hibernate.annotations.Cache` và Spring `@Cacheable`.

**Câu 7.** Spring Data JPA `@QueryHints(name="org.hibernate.cacheable")` khác gì service `@Cacheable`?

**Câu 8.** Query cache results key cần phân biệt những loại thông tin nào khi có tenant, filter, pagination và sorting?

**Câu 9.** Vì sao query dùng `CURRENT_TIMESTAMP` có thể stale dù không có write vào bảng?

**Câu 10.** Product 4 đổi từ DRAFT sang ACTIVE nhưng query cache cũ giữ IDs `[1,2,3]`. Entity L2 đã có Product 4 revision mới có tự sửa được danh sách không?

**Câu 11.** Query-space update timestamps dùng để làm gì? Vì sao không nên để vùng timestamp bị eviction quá sớm?

**Câu 12.** Một service khác chạy JDBC thuần cập nhật DB. Hibernate cache ở pod hiện tại có tự chắc chắn biết thay đổi không?

**Câu 13.** Sau JPQL bulk update, entity đã load trong cùng `EntityManager` có chắc được cập nhật field ngay không?

**Câu 14.** Native SQL query tham gia cả `products` và `product_prices` nhưng chỉ khai báo synchronize Product. Rủi ro?

**Câu 15.** Có thể dùng query cache để giải quyết N+1 từ lazy association không?

**Câu 16.** Query cache hit rate 98%, nhưng SQL/request vẫn rất cao. Cần đo gì?

**Câu 17.** Vì sao test hai lần query trong cùng transaction không chứng minh entity L2 cache dùng chung hoạt động?

**Câu 18.** Một Spring Boot app có `RedisCacheManager`, Hibernate có tự dùng Redis cho query cache không?

**Câu 19.** Multi-pod dùng cache query local nhưng không có coherence. Pod A commit, B đọc. Có thể xảy ra điều gì?

**Câu 20.** Khi dữ liệu biến động nhanh, truy vấn aggregate đắt và cần freshness mạnh, nên cân nhắc gì ngoài query cache?

**Câu 21.** `@Transactional` có bảo đảm cập nhật DB và mọi cache region/Redis theo một commit nguyên tử không?

**Câu 22.** Vì sao query không có `ORDER BY` ổn định là ứng viên cache phân trang kém?

**Câu 23.** Có nên bật cache query cho request chứa 20 bộ lọc tùy ý và rất ít lặp key không?

**Câu 24.** Nếu authorization nằm ở RLS context mà không được key query phản ánh, rủi ro nào nghiêm trọng nhất?

### Đáp án gợi ý

1. L1 là managed entities theo một `EntityManager`/Session; L2 lưu entity state theo ID qua nhiều Session thuộc factory/provider phù hợp.
2. L2 biết state theo ID nhưng không tự có danh sách ID khớp predicate/sort/page.
3. **Không.** Layout phụ thuộc phiên bản Hibernate và loại kết quả; có thể chứa nhiều hơn IDs.
4. Có thể cần tải entity state còn thiếu từ DB hoặc theo layout/version có đường hydrate khác; query hit chưa chắc 0 SQL.
5. **Không.** Thường opt-in từng query qua hint/API.
6. Jakarta annotation điều khiển entity shared-cache; Hibernate annotation định nghĩa region/concurrency; Spring annotation cache method result.
7. Query hints đi vào Hibernate ORM query cache/invalidation; Spring cache giữ output service và không tự dùng query-space invalidation.
8. Query/predicate, bind values/types, paging, sort, filters và tenant/security context đúng hợp đồng.
9. Thời gian trôi có thể thay đổi membership dù không UPDATE, nên write-timestamp invalidation không đủ.
10. **Không.** Query result membership/ordering phải được invalidated/recomputed.
11. Giúp xác định cached query result còn hợp lệ sau changes; mất marker quá sớm có thể phá khả năng nhận diện stale.
12. **Không chắc.** Cần external invalidation/event hoặc không dùng query cache ở đường đó.
13. **Không.** Bulk update có thể bypass managed objects trong L1; cần flush/clear/refresh phù hợp.
14. Update giá có thể đổi kết quả nhưng không bị invalidated nếu dependency price space bị bỏ sót.
15. **Không tự động.** Cần tối ưu fetch plan, batch fetching, projection và SQL.
16. SQL prepared statements, entity L2 misses, lazy loads, p95/p99, CPU/DB work và query cache layout.
17. L1 có thể phục vụ lại entity; phải dùng nhiều Session/transaction độc lập.
18. **Không.** Hibernate cần RegionFactory/provider riêng, không tự dùng Spring CacheManager.
19. B có thể trả query results stale dù A đã commit; cần coherence/provider/invalidation hoặc bỏ cache.
20. Read model/materialized view/aggregate incremental, index hoặc nguồn có thẩm quyền với chính sách cập nhật phù hợp.
21. **Không.** Cache và DB khác hệ thống/transaction contract; cần after-commit/outbox, version/fencing nếu yêu cầu.
22. Kết quả page có thể thay đổi ngẫu nhiên theo query plan/insert, cache không tạo thứ tự xác định.
23. Thường không: low key reuse và high cardinality tạo cache churn; cần đo trước.
24. **Cross-tenant/permission data leak** từ cached result được tái sử dụng sai context; phải kiểm tra authorization và tách key/region.

## 34. Checklist trước khi bật query cache trên production

- [ ] Đã phân biệt **L1 persistence context**, **entity L2**, **collection cache**, **ORM query result cache** và **Spring method cache**.
- [ ] Biết chính xác Hibernate version, query cache layout, RegionFactory/provider và semantics của từng cache region.
- [ ] Cache query được **opt-in có chọn lọc**, không bật hàng loạt mọi JPQL chỉ vì có tính năng.
- [ ] Các query được chọn có key reuse đủ cao, result size vừa phải, SQL thực đắt và update frequency phù hợp.
- [ ] Query/paging/sort có thứ tự xác định; cache key phân biệt tenant, filters, page, size và context nghiệp vụ.
- [ ] Không cache query phụ thuộc `now()`, quyền động/RLS hoặc external data nếu không có freshness/invalidation đúng.
- [ ] Entity `@Cacheable`/`@Cache`, query `cacheable` và Spring `@Cacheable` được cấu hình đúng tầng, không nhầm annotation.
- [ ] Hibernate query result cache và entity L2 dùng provider/region factory có hỗ trợ semantics, không suy từ RedisCacheManager.
- [ ] Update-timestamps metadata có lifecycle và eviction an toàn so với query result regions.
- [ ] Query-space dependencies của JPQL/HQL và native SQL được xác minh, đặc biệt khi JOIN nhiều bảng.
- [ ] Hibernate bulk update, JDBC jobs, triggers và writer service bên ngoài có đường invalidation/coherence phù hợp.
- [ ] Query result cache không làm mất đồng bộ với persistence context sau bulk DML; có chiến lược flush/clear/refresh.
- [ ] Multi-tenant/permission context không bị trộn do cache key thiếu chiều; authorization vẫn được kiểm tra.
- [ ] Multi-pod cache provider có coherence hoặc đã chấp nhận bỏ query cache/local scope phù hợp.
- [ ] Không áp TTL/size của một Spring Caffeine cache cho Hibernate update timestamps region theo suy đoán.
- [ ] Query cache không che được vấn đề N+1, fetch join pagination hoặc SQL/index kém; đã benchmark các đường này.
- [ ] Có test **hai transaction/EntityManager độc lập** cho L1/L2/query, không nhầm persistence context hit.
- [ ] Có integration tests về commit membership, reorder, bulk JPQL, native SQL, external JDBC và soft delete.
- [ ] Có test hai tenant, read-after-write theo revision, nhiều pod update/read và timestamp metadata eviction.
- [ ] Có load test stampede sau invalidation, latency/cache errors và database source quota.
- [ ] Dashboard có **query result hit/miss/put, entity L2 hit/miss, SQL statements, DB CPU, p95/p99 và cache memory**.
- [ ] Có kế hoạch rollback/bypass query cache an toàn khi thấy stale hoặc query cache overhead vượt lợi ích.
- [ ] Nếu Spring cache DTO cùng tồn tại, đã định nghĩa independent invalidation, TTL và version/fencing tương ứng.
- [ ] Không `FLUSHALL`/evict mọi region chỉ để sửa một cached query sai nếu chưa kiểm soát ảnh hưởng tải nguồn.
- [ ] Quyết định có cache dựa trên **tính đúng đắn, mức độ mới và lợi ích ròng đã đo**, không chỉ hit rate.

## 35. Kết luận: chọn cache phù hợp với câu hỏi cần trả lời

```text
Hỏi: “Entity ID=42 có state gì?”
  → Persistence context (L1) hoặc entity L2 thường hữu ích.

Hỏi: “Các ID nào thuộc danh mục A, ACTIVE, page 0?”
  → ORM query result cache có thể hữu ích nếu query ổn định và reuse cao.

Hỏi: “Top 10 danh mục theo doanh số vừa cập nhật liên tục?”
  → Cân nhắc materialized view/read model, không mặc định ORM query cache.

Hỏi: “DTO API đã render theo tenant, locale, currency?”
  → Có thể cache method result ở Spring Caffeine/Redis, nhưng cần policy
    invalidation/TTL/serialization riêng, không tự dựa vào ORM timestamps.
```

**Kết luận:** Trong module **DATA_CACHING**, cache truy vấn ORM không thay thế cache thực thể, và cache thực thể không thay thế cache kết quả truy vấn. **L1** giữ managed entity trong một persistence context; **L2** giúp tái sử dụng entity state theo identifier; **query result cache** giúp tái dùng kết quả của các query có cùng điều kiện khi còn hợp lệ. Cấu trúc dữ liệu query cache, cách hydrate entity và mức lợi ích phụ thuộc **Hibernate version, query shape và provider**, vì vậy cần đo SQL thật chứ không chỉ hit counter.

Điểm quyết định của query caching là **invalidation có đúng và đủ không**: update timestamps/query spaces phải phản ánh thay đổi từ Hibernate, native SQL và các writer ngoài ORM; multi-tenant, permission, time-dependent queries và nhiều pod phải được phân vùng/coherent theo contract. Khi một query có ít reuse, nhiều writes, result lớn hoặc consistency khó bảo đảm, **không bật query cache** đôi khi là lựa chọn kỹ thuật tốt hơn. Chỉ khi đo được **DB load giảm, API p95/p99 cải thiện và không xuất hiện stale/cross-tenant results**, query cache mới thực sự đạt mục tiêu giảm độ trễ và tải nguồn mà vẫn giữ đúng dữ liệu.
