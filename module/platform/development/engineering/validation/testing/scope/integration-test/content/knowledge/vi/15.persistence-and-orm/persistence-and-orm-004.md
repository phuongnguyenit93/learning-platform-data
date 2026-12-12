# Query method, JPQL, native query và tham số truy vấn

## 1. Tại sao kiểm thử repository phải nhìn xuống database thật?

Trong chương **Persistence và ORM** của module `VALIDATION_TESTING_SCOPE_INTEGRATION_TEST`, chúng ta cần xác minh tương tác thực giữa API, service, database, messaging và các phụ thuộc bên ngoài. JUnit, Spring TestContext, Testcontainers, fixture, transaction và cô lập dữ liệu giúp tạo bộ integration test ổn định trong CI. Một trong những điểm nối dễ bị hiểu sai nhất là **repository Spring Data JPA → JPA provider → SQL → database**.

Xét hệ thống đặt hàng cần trả danh sách đơn theo khách hàng, trạng thái và thời gian:

- Method `findByCustomerIdAndStatusOrderByCreatedAtDesc(...)` được Spring Data JPA diễn giải đúng không?
- Truy vấn `@Query` dùng **tên entity và thuộc tính Java** hay vô tình viết tên bảng/cột SQL?
- Native SQL dùng đúng schema, kiểu `UUID`, `timestamp with time zone` và tham số của PostgreSQL không?
- Khi tham số null, danh sách rỗng, thời gian đúng ranh giới hoặc dữ liệu trùng sort key, kết quả có đúng hợp đồng?
- Sau khi thay đổi entity bằng bulk update, persistence context có trả dữ liệu cũ không?
- Test xanh là vì repository thật chạy với PostgreSQL hay vì test chỉ xác minh lời gọi tới mock?

**Mục tiêu của bài học:** đọc và chọn đúng ba cơ chế truy vấn phổ biến; bind tham số an toàn; kiểm tra kết quả trên **PostgreSQL thật** bằng Spring TestContext và Testcontainers; nhận diện những điểm khác biệt về phân trang, transaction, hiệu năng và portability trước khi đưa suite vào CI.

Một test repository chỉ có `verify(repository).findBy...(...)` trên mock **không chứng minh SQL được tạo đúng hoặc PostgreSQL trả dữ liệu mong muốn**. Ta cần fixture đại diện, repository bean thật, schema/migration thật và assertion trên dữ liệu được đọc.

## 2. Ba con đường từ repository tới database

```mermaid
flowchart TB
    A["Service / integration test"] --> R["Spring Data JPA repository"]
    R --> D["Derived query method"]
    R --> J["JPQL @Query"]
    R --> N["Native SQL @Query"]
    D --> Q["JPA query model / provider"]
    J --> Q
    N --> S["SQL PostgreSQL"]
    Q --> S
    S --> DB[("PostgreSQL với schema thật")]
    DB --> M["Entity, DTO, Page/Slice hoặc scalar"]
    M --> A
```

| Cơ chế | Viết ở đâu? | Ngôn ngữ/mục tiêu | Điểm mạnh | Giới hạn và rủi ro |
| --- | --- | --- | --- | --- |
| **Derived query method** | Tên method trong `JpaRepository` | Spring Data phân tích tên method và thuộc tính entity | Gọn, dễ đọc với bộ lọc đơn giản; refactor dễ hơn SQL tay ở một số trường hợp | Tên dài, khó diễn đạt điều kiện phức tạp; sai property hoặc semantic khó nhận ra nếu không test. |
| **JPQL `@Query`** | Chuỗi truy vấn trên method hoặc named query | Entity, thuộc tính, quan hệ JPA; provider chuyển sang SQL | Tường minh điều kiện, join, projection; tương đối độc lập dialect | Không dùng tên bảng/cột như SQL thuần; constructor projection và fetch join cần cẩn thận. |
| **Native query `@Query(nativeQuery = true)`** | SQL trực tiếp | Bảng, cột, hàm và cú pháp DB | Hợp với SQL vendor-specific, CTE, window function, tối ưu query chuyên biệt | Gắn với dialect/schema; cần test trên DB mục tiêu; mapping và count/pagination khó hơn. |

**Không có một cơ chế luôn tốt nhất.** Dùng derived query cho truy vấn ngắn, JPQL khi điều kiện/mapping đòi hỏi tường minh, native SQL khi thực sự cần khả năng database cụ thể. Tiêu chí quan trọng nhất là **hợp đồng dữ liệu phải dễ hiểu và được kiểm chứng**.

## 3. Mô hình dữ liệu dùng chung trong bài

Để mọi ví dụ có cùng ngữ nghĩa, ta dùng entity `PurchaseOrder` với:

- `id`: UUID duy nhất.
- `customerId`: UUID khách hàng, không cần tải entity `Customer` cho các ví dụ này.
- `status`: `NEW`, `PAID` hoặc `CANCELLED`.
- `totalCents`: tiền nguyên đơn vị cent, tránh lỗi làm tròn kiểu floating-point trong ví dụ.
- `createdAt`: `Instant` biểu diễn mốc thời gian tuyệt đối.

### 3.1. DDL cho PostgreSQL

Migration minh họa:

```sql
CREATE TABLE purchase_orders (
    id          UUID         PRIMARY KEY,
    customer_id UUID         NOT NULL,
    status      VARCHAR(20)  NOT NULL,
    total_cents BIGINT       NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL,
    CONSTRAINT ck_purchase_order_total
        CHECK (total_cents >= 0),
    CONSTRAINT ck_purchase_order_status
        CHECK (status IN ('NEW', 'PAID', 'CANCELLED'))
);

CREATE INDEX idx_purchase_orders_customer_created
    ON purchase_orders (customer_id, created_at DESC, id DESC);

CREATE INDEX idx_purchase_orders_customer_status_created
    ON purchase_orders
    (customer_id, status, created_at DESC, id DESC);
```

Đây là **schema cho bài học**, không phải migration sẵn có trong repository của người học. Trong ứng dụng thực, phiên bản migration được quản lý bằng Flyway/Liquibase hoặc cơ chế được chọn. Không để Hibernate tự tạo schema chỉ trong test rồi tuyên bố đã xác minh migration production.

Các index gợi ý phục vụ bộ lọc/sắp xếp đang minh họa; việc có nên thêm index và thứ tự cột cần được quyết định từ workload và `EXPLAIN (ANALYZE, BUFFERS)` trên dữ liệu đại diện, không suy rằng mọi index đều cải thiện performance.

### 3.2. Entity JPA: tên thuộc tính khác tên cột

Ví dụ Java dùng Jakarta Persistence (tương ứng Spring Boot/JPA hiện đại):

```java
package com.example.orders.persistence;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.EnumType;
import jakarta.persistence.Enumerated;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

import java.time.Instant;
import java.util.UUID;

enum OrderStatus {
    NEW, PAID, CANCELLED
}

@Entity(name = "PurchaseOrder")
@Table(name = "purchase_orders")
public class PurchaseOrder {

    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private OrderStatus status;

    @Column(name = "total_cents", nullable = false)
    private long totalCents;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected PurchaseOrder() {
        // Constructor cho JPA.
    }

    public PurchaseOrder(
            UUID id,
            UUID customerId,
            OrderStatus status,
            long totalCents,
            Instant createdAt) {
        this.id = id;
        this.customerId = customerId;
        this.status = status;
        this.totalCents = totalCents;
        this.createdAt = createdAt;
    }

    public UUID getId() { return id; }
    public UUID getCustomerId() { return customerId; }
    public OrderStatus getStatus() { return status; }
    public long getTotalCents() { return totalCents; }
    public Instant getCreatedAt() { return createdAt; }
}
```

Entity intentionally đặt `@Entity(name = "PurchaseOrder")`, còn tên bảng là `purchase_orders`. Điều này làm rõ một quy tắc quan trọng:

- JPQL dùng `PurchaseOrder` và `o.customerId`, `o.createdAt`.
- Native SQL dùng `purchase_orders` và `o.customer_id`, `o.created_at`.
- Derived query dùng **tên thuộc tính Java** như `CustomerId`, `CreatedAt`, không dùng tên cột `customer_id`.

Lưu ý `@Enumerated(EnumType.STRING)` lưu các tên enum vào cột `status`; native query cần bind giá trị phù hợp với biểu diễn lưu trữ, ví dụ chuỗi `"PAID"`. Nếu dùng enum ordinal, converter tùy biến hay PostgreSQL native enum, chiến lược bind/mapping phải thay đổi và cần test riêng.

## 4. Derived query method: đọc cú pháp như một hợp đồng

Spring Data JPA có thể tạo query từ tên method:

```java
public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    List<PurchaseOrder>
    findByCustomerIdAndStatusOrderByCreatedAtDesc(
            UUID customerId,
            OrderStatus status);

    List<PurchaseOrder>
    findTop3ByCustomerIdOrderByCreatedAtDescIdDesc(
            UUID customerId);

    Optional<PurchaseOrder> findByIdAndCustomerId(
            UUID id,
            UUID customerId);

    long countByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status);

    boolean existsByCustomerIdAndStatus(
            UUID customerId,
            OrderStatus status);
}
```

Ví dụ giả định đã import `JpaRepository`, `List`, `Optional`, `UUID`. Tên method mang thông tin:

`findByCustomerIdAndStatusOrderByCreatedAtDesc`

- `findBy`: đọc nhiều kết quả.
- `CustomerIdAndStatus`: cả hai điều kiện phải đúng.
- `OrderByCreatedAtDesc`: giảm dần theo thời gian tạo.

`findTop3ByCustomerIdOrderByCreatedAtDescIdDesc` thêm giới hạn tối đa ba bản ghi và sắp xếp thứ hai theo `id`. Tie-breaker giúp thứ tự ổn định khi nhiều order có `createdAt` bằng nhau. Với query đầu chỉ sắp theo `createdAt`, các order có cùng timestamp **không được bảo đảm thứ tự tương đối**.

### 4.1. Các keyword thường gặp

| Mẫu | Nghĩa gần đúng | Cần kiểm thử |
| --- | --- | --- |
| `findByStatus` | So sánh status với một tham số | Enum mapping, giá trị hợp lệ, không có kết quả. |
| `findByTotalCentsGreaterThanEqual` | Giá trị lớn hơn hoặc bằng ngưỡng | Bằng ngưỡng, nhỏ hơn và lớn hơn ngưỡng. |
| `findByCreatedAtBetween` | Khoảng thời gian với ngữ nghĩa BETWEEN | Hai ranh giới và timezone; cân nhắc khoảng nửa mở. |
| `findByStatusIn` | Tập hợp status | Danh sách nhiều giá trị và danh sách rỗng. |
| `findByCustomerIdIsNull` | Cột/thuộc tính null | Schema có cho phép null? Không dùng khi `NOT NULL`. |
| `findByCodeContainingIgnoreCase` | Tìm phần chuỗi không phân biệt hoa/thường theo cơ chế provider | Collation, ký tự Unicode, wildcard và index. |
| `findTop3By...OrderBy...` | Giới hạn và sắp xếp | Tie-breaker, hành vi khi ít hơn ba hàng. |
| `existsBy...` / `countBy...` | Kiểm tra tồn tại/đếm bản ghi | Điều kiện lọc có đúng và fixture không nhiễm bẩn? |

**Đừng đọc tên method như một parser SQL tự do.** Query derivation tuân cú pháp và quy tắc Spring Data; các tổ hợp `And`/`Or` dài có thể có cấu trúc khác ý định nghiệp vụ. Khi điều kiện phức tạp, hãy dùng JPQL với ngoặc rõ ràng, Criteria/Specification hoặc cách dựng query phù hợp.

### 4.2. Đặc biệt thận trọng với `Or`, `And` và null

Ví dụ tên:

```java
List<PurchaseOrder> findByCustomerIdAndStatusOrStatus(
        UUID customerId,
        OrderStatus firstStatus,
        OrderStatus secondStatus);
```

Không nên giả định kết quả tương đương:

```sql
WHERE customer_id = :customerId
  AND status IN (:firstStatus, :secondStatus)
```

Vì biểu thức có `Or` không tự ép cả hai nhánh phải có `customerId`. Nếu cần hợp đồng “khách A và (NEW hoặc PAID)”, dùng `findByCustomerIdAndStatusIn(customerId, statuses)` hoặc JPQL có ngoặc đúng. **Test bắt buộc có dữ liệu của khách B** để phát hiện rò rỉ bản ghi qua nhánh `OR`.

Với tham số null, truy vấn derived dùng equality có thể được Spring Data diễn giải theo quy tắc `IS NULL` ở những dạng được hỗ trợ; nhưng không nên biến điều đó thành một cơ chế “bỏ bộ lọc khi null” ngầm định. Quy ước API rõ ràng hơn là dùng tham số không null cho truy vấn cố định, và dựng query riêng khi filter là tùy chọn.

### 4.3. Trả về `Optional`, `List`, `Page` hay `Slice`?

- `Optional<PurchaseOrder>`: phù hợp khi nghiệp vụ kỳ vọng 0 hoặc 1 kết quả. Nếu query thực tế trả nhiều hàng cho một kết quả đơn, có thể nhận lỗi thay vì tự chọn hàng đầu.
- `List<PurchaseOrder>`: phù hợp khi số lượng đủ nhỏ/được giới hạn; không có kết quả thường trả list rỗng.
- `Page<PurchaseOrder>`: có nội dung trang **và** metadata tổng số phần tử/trang; có thể cần query `COUNT` bổ sung.
- `Slice<PurchaseOrder>`: biết còn trang sau hay không mà không nhất thiết tính tổng số hàng; thích hợp khi count đắt.
- `Stream<PurchaseOrder>`: quản lý cursor/resource và transaction cần chú ý; không nên trả stream ra ngoài lifecycle mở của EntityManager một cách tùy tiện.

Chọn return type theo điều cần khẳng định, không dùng `Page` cho mọi trường hợp chỉ vì nó có nhiều metadata.

## 5. JPQL: truy vấn bằng entity và thuộc tính Java

JPQL không phải SQL có thể copy nguyên từ psql. Ví dụ muốn lấy các đơn của một khách trong khoảng thời gian **nửa mở** `[fromInclusive, untilExclusive)`:

```java
@Query("""
       select o
       from PurchaseOrder o
       where o.customerId = :customerId
         and o.createdAt >= :fromInclusive
         and o.createdAt < :untilExclusive
       order by o.createdAt asc, o.id asc
       """)
List<PurchaseOrder> findWithinWindow(
        @Param("customerId") UUID customerId,
        @Param("fromInclusive") Instant fromInclusive,
        @Param("untilExclusive") Instant untilExclusive);
```

Ở đây `PurchaseOrder` là tên entity, còn `customerId`, `createdAt`, `id` là các property. Không dùng `purchase_orders` hoặc `customer_id` trong JPQL này.

**Vì sao dùng khoảng nửa mở?** Hai khoảng liên tiếp `[00:00, 01:00)` và `[01:00, 02:00)` không đếm cùng bản ghi ở mốc 01:00, đồng thời tránh tranh cãi về độ chính xác microsecond/nanosecond khi cố viết `23:59:59.999...`. Test cần có bản ghi đúng tại `fromInclusive`, ngay trước `untilExclusive` và **đúng bằng `untilExclusive`** để chứng minh ranh giới.

### 5.1. `@Param` với named parameter

`:customerId`, `:fromInclusive` và `:untilExclusive` là named parameter của JPQL. `@Param("customerId")` nói rõ tham số Java nào cấp giá trị cho tên tương ứng.

```java
@Query("""
       select o
       from PurchaseOrder o
       where o.customerId = :customerId
         and o.status = :status
       """)
List<PurchaseOrder> findByCustomerAndState(
        @Param("customerId") UUID customerId,
        @Param("status") OrderStatus status);
```

Với codebase lớn, named parameter thường dễ review hơn positional parameter. Dùng `@Param` tường minh cũng tránh phụ thuộc vào việc build có giữ tên tham số Java (`-parameters`) hay không.

### 5.2. Positional parameter: hợp lệ nhưng dễ đổi nhầm thứ tự

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = ?1
         and o.status = ?2
       """)
List<PurchaseOrder> findByCustomerAndStatePositional(
        UUID customerId,
        OrderStatus status);
```

Khi đổi thứ tự argument hoặc thêm điều kiện, rất dễ quên sửa `?1`/`?2`. Với các query có nhiều trường cùng type `UUID` hoặc `String`, lỗi gán nhầm vẫn có thể biên dịch và chỉ xuất hiện khi chạy test dữ liệu thật.

### 5.3. Projection: chỉ lấy dữ liệu cần thiết

Nếu dashboard chỉ cần tổng tiền theo trạng thái, không nên luôn tải toàn bộ entity:

```java
package com.example.orders.persistence;

public record OrderStatusSummary(
        OrderStatus status,
        Long orderCount,
        Long totalCents) {
}
```

JPQL constructor projection:

```java
@Query("""
       select new com.example.orders.persistence.OrderStatusSummary(
           o.status, count(o), sum(o.totalCents))
       from PurchaseOrder o
       where o.customerId = :customerId
       group by o.status
       """)
List<OrderStatusSummary> summarizeCustomer(
        @Param("customerId") UUID customerId);
```

Đường dẫn class trong `select new ...` phải là tên đầy đủ thực tế của DTO, constructor và các kiểu dữ liệu phải khớp với kết quả aggregation của provider. Test nên tạo ít nhất hai trạng thái, kiểm tra từng nhóm và tổng tiền độc lập; không chỉ assert số dòng trả về.

Với tập lọc không có hàng, truy vấn `GROUP BY` thường trả **không có nhóm**, không phải mặc định một record tổng bằng 0 cho từng trạng thái. Nếu API yêu cầu nhóm bằng 0, service cần xây quy tắc điền trạng thái thiếu và test riêng.

## 6. Native SQL: sức mạnh và sự phụ thuộc vào PostgreSQL

Native query dùng tên bảng/cột thực. Ví dụ lấy những order đã thanh toán với phân trang:

```java
@Query(
    value = """
            select p.*
            from purchase_orders p
            where p.customer_id = :customerId
              and p.status = :status
            order by p.created_at desc, p.id desc
            """,
    countQuery = """
            select count(*)
            from purchase_orders p
            where p.customer_id = :customerId
              and p.status = :status
            """,
    nativeQuery = true
)
Page<PurchaseOrder> pageNativeByCustomerAndStatus(
        @Param("customerId") UUID customerId,
        @Param("status") String status,
        Pageable pageable);
```

Mẫu này đưa giá trị `OrderStatus.PAID.name()` vào tham số `status` vì schema minh họa lưu chuỗi `PAID`. Khi dùng `PageRequest.of(0, 10)`, Spring Data JPA/JPA provider thực hiện phân trang theo SQL dialect hỗ trợ; không tự ghép `LIMIT`/`OFFSET` từ chuỗi người dùng vào SQL.

`countQuery` được viết tường minh để Spring Data có công thức đếm không phụ thuộc vào việc tự suy luận từ native SQL phức tạp. Với page không đầy hoặc một số trường hợp, framework có thể tối ưu/không thực thi count trong từng lần gọi; điều người học cần kiểm tra là **`page.getTotalElements()` phản ánh đúng số bản ghi phù hợp**.

### 6.1. Vì sao không dùng native query cho mọi thứ?

Native SQL có thể dùng CTE, window function, JSONB operator, PostgreSQL-specific function hay query hint mà JPQL không diễn tả thuận tiện. Đổi lại:

- Thay tên bảng/cột trong migration có thể làm query hỏng dù tên property Java không đổi.
- Dữ liệu `UUID`, array, `jsonb`, `TIMESTAMPTZ` và enum native yêu cầu bind/mapping đúng PostgreSQL.
- Mapping một tập cột không đủ sang entity có thể lỗi hoặc tạo kết quả thiếu; hãy chọn toàn bộ cột cần thiết hoặc DTO/projection rõ ràng.
- Native pagination/sorting với query phức tạp có giới hạn phụ thuộc phiên bản Spring Data và dialect; test cần dùng chính phiên bản thư viện của dự án.
- Truy vấn chạy được trên H2 không bảo đảm chạy được trên PostgreSQL.

Native query đáng dùng khi có lợi ích kỹ thuật cụ thể và **integration test trên PostgreSQL thật** bảo vệ syntax, type binding, mapping, counting và behavior ở edge case.

### 6.2. Entity mapping và DTO mapping không giống nhau

Native `select p.*` có thể ánh xạ trở lại `PurchaseOrder` khi alias/cột phù hợp mapping của entity. Nhưng một truy vấn kiểu:

```sql
SELECT customer_id, COUNT(*) AS total
FROM purchase_orders
GROUP BY customer_id;
```

không nên khai báo trả `List<PurchaseOrder>`: các cột ID, status, createdAt... không có để dựng entity. Hãy dùng projection/interface mapping hoặc `@SqlResultSetMapping`/DTO mapping đúng với provider, hay chạy truy vấn aggregation bằng JPQL constructor projection nếu không cần native SQL.

### 6.3. `Pageable` và sort động

`Pageable` truyền page/size và có thể chứa `Sort`. Với native query, việc thêm sort động vào câu SQL tùy query parser và khả năng phiên bản Spring Data/JPA. Mẫu native trên **đặt thứ tự cố định**:

```sql
ORDER BY p.created_at DESC, p.id DESC
```

và test gọi `PageRequest.of(0, 2)` **không truyền sort động**. Khi cần sort do client chọn, định nghĩa **allowlist** cho cột có thể sort, viết các biến thể query được kiểm soát hoặc dùng phương án builder an toàn phù hợp; không nối thẳng `sortBy` do client gửi vào một chuỗi SQL.

## 7. Bind tham số an toàn và xử lý các trường hợp đặc biệt

### 7.1. Tham số bảo vệ dữ liệu, không thay thế cấu trúc SQL

Ví dụ đúng:

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = :customerId
       """)
List<PurchaseOrder> findCustomerOrders(
        @Param("customerId") UUID customerId);
```

Giá trị `customerId` được provider bind theo cơ chế parameterized query. Người gọi không biến nó thành một đoạn JPQL tùy ý chỉ bằng việc truyền chuỗi đặc biệt.

Ví dụ không an toàn:

```java
// KHÔNG DÙNG: tạo cấu trúc SQL từ input không tin cậy.
String sql = "select * from purchase_orders where status = '"
        + request.getStatus() + "'";
```

Ngoài injection, nối chuỗi còn làm khó quản lý kiểu enum/UUID/timezone và escaping. **Named parameter chỉ thay giá trị**, không thay được một tên bảng, cột, câu `ORDER BY` hay một mảnh SQL điều khiển cấu trúc; các thành phần ấy phải được chọn từ allowlist hoặc cấu hình đáng tin.

### 7.2. Tập hợp với `IN` và danh sách rỗng

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = :customerId
         and o.status in :statuses
       """)
List<PurchaseOrder> findByStatuses(
        @Param("customerId") UUID customerId,
        @Param("statuses") Collection<OrderStatus> statuses);
```

Đoạn trên cần import `Collection`. Với danh sách có `PAID` và `NEW`, query trả các trạng thái tương ứng. Với **danh sách rỗng**, không nên giả định mọi JPA provider/dialect và mọi cách viết JPQL/native SQL đều xử lý giống nhau. SQL `IN ()` có thể không hợp lệ tùy dialect; Spring Data có những trường hợp tối ưu riêng nhưng không nên suy rộng cho mọi `@Query`.

Chính sách dễ hiểu là validate ở service/adapter:

```java
if (statuses.isEmpty()) {
    return List.of();
}
return repository.findByStatuses(customerId, statuses);
```

Nếu danh sách rỗng phải có nghĩa “bỏ qua filter”, hãy viết nhánh query riêng và test trường hợp đó; đừng để behavior phụ thuộc một chi tiết chưa được công bố của provider.

### 7.3. Optional filter và `null`

Một mẫu JPQL thường gặp:

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = :customerId
         and (:status is null or o.status = :status)
       order by o.createdAt desc, o.id desc
       """)
List<PurchaseOrder> searchByOptionalStatus(
        @Param("customerId") UUID customerId,
        @Param("status") OrderStatus status);
```

Mẫu này dùng `null` để biểu thị **không lọc status**, khác với `o.status IS NULL`. Nó phù hợp khi có ít filter đơn giản, nhưng điều kiện `OR` có thể ảnh hưởng khả năng tận dụng index; nhiều filter tùy chọn nên cân nhắc `Specification`/Criteria/QueryDSL hoặc các query cố định phù hợp.

**Đừng dùng `null` một cách mập mờ.** Test cả trường hợp status được truyền và không được truyền, với dữ liệu của khách khác để phát hiện lỗi bỏ mất điều kiện customer.

### 7.4. `LIKE`, wildcard và dấu escape

Nếu query dùng `LIKE` để tìm chuỗi, input `%` hoặc `_` có ý nghĩa pattern trong SQL. Bind parameter an toàn trước **SQL injection**, nhưng không tự có nghĩa là các ký tự wildcard sẽ được hiểu thành ký tự bình thường.

Khi hợp đồng là “tìm đúng chuỗi con người dùng nhập”, phải xác định cách escape wildcard và `ESCAPE` tương thích database/provider, hoặc dùng query derivation phù hợp với escaping được hỗ trợ và test các giá trị `%`, `_`, dấu gạch chéo và Unicode. Với tìm kiếm không phân biệt hoa/thường, collation và index của PostgreSQL cũng là một phần behavior thực cần kiểm chứng.

### 7.5. Thời gian, timezone và độ chính xác

Trong ứng dụng đặt hàng, `createdAt` kiểu `Instant` được lưu vào PostgreSQL `TIMESTAMPTZ`. Cần hiểu:

- `Instant` là một mốc tuyệt đối, không mang timezone trình bày của người dùng.
- `TIMESTAMPTZ` được PostgreSQL chuẩn hóa theo mốc thời gian, việc hiển thị phụ thuộc session timezone.
- Độ chính xác lưu trong PostgreSQL có thể khác độ chính xác nanosecond của `Instant` trong JVM.
- Đừng xây điều kiện `<= 23:59:59.999999999` để kết thúc ngày; ưu tiên khoảng nửa mở.

Khi assertion so sánh timestamp, dùng mốc/độ chính xác phù hợp contract và schema; không tự giả định database lưu lại toàn bộ nanosecond của đối tượng Java.

## 8. Phân trang: số lượng, thứ tự và tính nhất quán của dữ liệu

### 8.1. Vì sao cần tie-breaker?

Hai order có cùng `createdAt`. Nếu chỉ:

```sql
ORDER BY created_at DESC
```

database có thể trả chúng theo thứ tự khác nhau giữa các lần truy vấn hoặc sau khi query plan thay đổi. Khi phân trang offset, điều đó có thể gây trùng/bỏ sót record giữa các trang.

Sắp xếp rõ:

```sql
ORDER BY created_at DESC, id DESC
```

tạo thứ tự xác định khi `id` là duy nhất. Tuy nhiên, **offset pagination vẫn không đảm bảo snapshot bất biến giữa các request** nếu dữ liệu được insert/update đồng thời. Nếu yêu cầu duyệt feed lớn và ổn định trong điều kiện ghi liên tục, cân nhắc keyset/seek pagination và thiết kế snapshot/isolation phù hợp.

### 8.2. Page và Slice

Với `PageRequest.of(0, 2)`:

```java
Page<PurchaseOrder> page = repository
        .pageNativeByCustomerAndStatus(
                customerId,
                OrderStatus.PAID.name(),
                PageRequest.of(0, 2));

assertThat(page.getContent()).hasSizeLessThanOrEqualTo(2);
assertThat(page.getNumber()).isZero();
```

Hai assertion này **chưa** chứng minh truy vấn đúng: có thể chỉ trả bản ghi của khách sai hoặc order không đúng trạng thái. Cần kiểm tra IDs, thứ tự, `totalElements` và các trang kế tiếp trên fixture có đủ dữ liệu phân biệt.

`Page` có thể cần `COUNT` tốn chi phí trên bảng lớn. `Slice` phù hợp khi UI chỉ cần “còn trang nữa không?” mà không yêu cầu tổng số. Giới hạn page size đầu vào giúp tránh một request kéo hàng triệu entity vào bộ nhớ.

### 8.3. JPQL `JOIN FETCH` và phân trang collection

Khi entity có quan hệ `@OneToMany`, một `JOIN FETCH` trên collection có thể nhân số hàng SQL. Kết hợp `Pageable` có nguy cơ phân trang sai/ở bộ nhớ hoặc warning tùy Hibernate/provider và config.

Ví dụ, với mapping giả định `PurchaseOrder.lines`:

```java
// CẦN THẬN TRỌNG khi page collection fetch:
@Query("""
       select o from PurchaseOrder o
       left join fetch o.lines
       where o.customerId = :customerId
       """)
Page<PurchaseOrder> pageWithLines(
        @Param("customerId") UUID customerId,
        Pageable pageable);
```

Đây là **anti-pattern minh họa**, không có quan hệ `lines` trong entity đơn giản của bài. Cách thường ổn hơn: trang IDs hoặc root entities trước với thứ tự cố định, sau đó fetch associations cho **IDs của trang** bằng query thứ hai; hoặc dùng projection/DTO được thiết kế phù hợp. Test nhiều order, mỗi order nhiều line, để phát hiện duplicate row/sai page size.

## 9. Bulk update: query chạy đúng nhưng EntityManager có thể cũ

Spring Data JPA hỗ trợ lệnh update/delete trong `@Query` với `@Modifying`:

```java
@Modifying(
    flushAutomatically = true,
    clearAutomatically = true
)
@Transactional
@Query("""
       update PurchaseOrder o
       set o.status = :newStatus
       where o.customerId = :customerId
         and o.status = :oldStatus
       """)
int transitionStatus(
        @Param("customerId") UUID customerId,
        @Param("oldStatus") OrderStatus oldStatus,
        @Param("newStatus") OrderStatus newStatus);
```

Đoạn trên giả định `@Transactional` từ Spring và `@Modifying`/`@Query` từ Spring Data JPA, cùng imports phù hợp. Số nguyên trả về thể hiện số hàng bị ảnh hưởng bởi bulk update.

**Vấn đề:** JPQL bulk update/delete tác động trực tiếp xuống database và thường **bỏ qua trạng thái entity đã được quản lý trong persistence context**. Nếu đã load entity trước khi update, object Java có thể vẫn giữ `NEW` trong khi hàng DB đã thành `PAID`.

`flushAutomatically = true` flush các thay đổi pending trước bulk query; `clearAutomatically = true` xóa các entity đang được quản lý sau query. Nhưng `clear` sẽ detach **toàn bộ** entity trong context, không chỉ những order được update, và có thể ảnh hưởng code đang giữ reference. Chọn flag theo use case; không dùng tự động cho mọi query mà không hiểu lifecycle.

### 9.1. Bulk update không giống gọi setter cho từng entity

JPQL bulk update có thể bỏ qua entity callbacks, dirty checking thông thường, cascading và xử lý optimistic locking/version như khi cập nhật từng entity. Nếu business rule yêu cầu `@PreUpdate`, `@Version` hoặc domain event trên từng entity, cần thiết kế cách cập nhật phù hợp và test hành vi ấy.

Không gọi lệnh bulk update ngoài transaction khi provider/driver yêu cầu transaction để thực hiện. Trong production, transaction nên được định nghĩa tại tầng service/use case nếu đó là boundary nghiệp vụ, không trông chờ test-managed transaction che thiếu transaction trong ứng dụng.

### 9.2. Test cần `flush` và `clear` có chủ đích

JPA có first-level cache trong EntityManager. Một test:

```java
PurchaseOrder order = repository.save(new PurchaseOrder(...));
PurchaseOrder fetched = repository.findById(order.getId()).orElseThrow();
assertThat(fetched).isSameAs(order);
```

có thể xanh mà **không phát SQL SELECT** vì EntityManager trả lại entity đang được quản lý. Nếu mục tiêu là kiểm chứng repository query thực, phải ép flush dữ liệu fixture và xóa persistence context rồi **gọi query mục tiêu**:

```java
repository.save(entity);
repository.flush();
entityManager.clear();

List<PurchaseOrder> actual =
        repository.findByCustomerIdAndStatusOrderByCreatedAtDesc(
                customerId, OrderStatus.PAID);
```

Kỹ thuật `flush + clear` giúp test bớt phụ thuộc cache cấp một; nó **không** thay thế việc kiểm tra commit thật. `flush` gửi SQL xuống DB trong transaction hiện hành, còn transaction vẫn có thể rollback sau đó.

## 10. Bộ integration test với `@DataJpaTest` và PostgreSQL Testcontainers

Đây là phần quan trọng nhất của bài: xác minh derived query, JPQL, native SQL và parameter binding **trên chính engine PostgreSQL**. Đầu vào giả định:

- Spring Boot/JPA/JUnit Jupiter, PostgreSQL JDBC driver, Testcontainers JUnit Jupiter + PostgreSQL.
- Entity `PurchaseOrder`, enum `OrderStatus` và repository bean có các method đã mô tả.
- Migration tạo `purchase_orders` khớp schema ở mục 3, chạy trong test context bằng Flyway/Liquibase hoặc cơ chế migration được dự án sử dụng.
- Database test không chứa dữ liệu từ test khác; mỗi method dùng UUID mới.

### 10.1. Repository hoàn chỉnh cho bộ test

```java
package com.example.orders.persistence;

import java.time.Instant;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

import org.springframework.data.domain.Page;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Modifying;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.transaction.annotation.Transactional;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, UUID> {

    List<PurchaseOrder>
    findByCustomerIdAndStatusOrderByCreatedAtDesc(
            UUID customerId, OrderStatus status);

    List<PurchaseOrder>
    findTop3ByCustomerIdOrderByCreatedAtDescIdDesc(UUID customerId);

    Optional<PurchaseOrder> findByIdAndCustomerId(
            UUID id, UUID customerId);

    long countByCustomerIdAndStatus(UUID customerId, OrderStatus status);

    boolean existsByCustomerIdAndStatus(UUID customerId, OrderStatus status);

    @Query("""
           select o from PurchaseOrder o
           where o.customerId = :customerId
             and o.createdAt >= :fromInclusive
             and o.createdAt < :untilExclusive
           order by o.createdAt asc, o.id asc
           """)
    List<PurchaseOrder> findWithinWindow(
            @Param("customerId") UUID customerId,
            @Param("fromInclusive") Instant fromInclusive,
            @Param("untilExclusive") Instant untilExclusive);

    @Query(
        value = """
                select p.* from purchase_orders p
                where p.customer_id = :customerId
                  and p.status = :status
                order by p.created_at desc, p.id desc
                """,
        countQuery = """
                select count(*) from purchase_orders p
                where p.customer_id = :customerId
                  and p.status = :status
                """,
        nativeQuery = true
    )
    Page<PurchaseOrder> pageNativeByCustomerAndStatus(
            @Param("customerId") UUID customerId,
            @Param("status") String status,
            Pageable pageable);

    @Modifying(flushAutomatically = true, clearAutomatically = true)
    @Transactional
    @Query("""
           update PurchaseOrder o
           set o.status = :newStatus
           where o.customerId = :customerId
             and o.status = :oldStatus
           """)
    int transitionStatus(
            @Param("customerId") UUID customerId,
            @Param("oldStatus") OrderStatus oldStatus,
            @Param("newStatus") OrderStatus newStatus);
}
```

Mẫu dùng `@Query` theo JPQL và native SQL, còn derived query không có annotation. Đừng đồng thời viết một method name dài và một `@Query` khác rồi nghĩ cả hai điều kiện sẽ được tự động kết hợp: **nếu `@Query` được dùng, truy vấn khai báo quyết định behavior của method đó**.

### 10.2. Cấu hình `@DataJpaTest` không đổi PostgreSQL thành H2

```java
import java.time.Instant;
import java.util.List;
import java.util.UUID;

import jakarta.persistence.EntityManager;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.jdbc.AutoConfigureTestDatabase;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.testcontainers.containers.PostgreSQLContainer;
import org.testcontainers.junit.jupiter.Container;
import org.testcontainers.junit.jupiter.Testcontainers;

import static org.assertj.core.api.Assertions.assertThat;

@DataJpaTest(properties = {
        "spring.jpa.hibernate.ddl-auto=validate"
})
@AutoConfigureTestDatabase(
        replace = AutoConfigureTestDatabase.Replace.NONE
)
@Testcontainers
class PurchaseOrderRepositoryIT {

    @Container
    static final PostgreSQLContainer<?> postgres =
            new PostgreSQLContainer<>("postgres:16-alpine");

    @DynamicPropertySource
    static void registerDatabase(DynamicPropertyRegistry registry) {
        registry.add("spring.datasource.url", postgres::getJdbcUrl);
        registry.add("spring.datasource.username", postgres::getUsername);
        registry.add("spring.datasource.password", postgres::getPassword);
    }

    @Autowired PurchaseOrderRepository repository;
    @Autowired EntityManager entityManager;

    private PurchaseOrder order(
            UUID customerId,
            OrderStatus status,
            String timestamp) {
        return new PurchaseOrder(
                UUID.randomUUID(),
                customerId,
                status,
                1250L,
                Instant.parse(timestamp));
    }

    private void insertFixture(PurchaseOrder... orders) {
        repository.saveAll(List.of(orders));
        repository.flush();
        entityManager.clear();
    }

    @Test
    void derivedQueryFiltersBothCustomerAndStatus() {
        UUID target = UUID.randomUUID();
        UUID otherCustomer = UUID.randomUUID();

        PurchaseOrder earlier = order(
                target, OrderStatus.PAID,
                "2026-01-10T10:00:00Z");
        PurchaseOrder later = order(
                target, OrderStatus.PAID,
                "2026-01-11T10:00:00Z");
        PurchaseOrder wrongStatus = order(
                target, OrderStatus.NEW,
                "2026-01-12T10:00:00Z");
        PurchaseOrder wrongCustomer = order(
                otherCustomer, OrderStatus.PAID,
                "2026-01-13T10:00:00Z");

        insertFixture(
                earlier, later, wrongStatus, wrongCustomer
        );

        List<PurchaseOrder> actual = repository
                .findByCustomerIdAndStatusOrderByCreatedAtDesc(
                        target, OrderStatus.PAID);

        assertThat(actual)
                .extracting(PurchaseOrder::getId)
                .containsExactly(later.getId(), earlier.getId());
    }

    @Test
    void jpqlWindowIncludesStartAndExcludesEnd() {
        UUID customer = UUID.randomUUID();
        PurchaseOrder atStart = order(
                customer, OrderStatus.NEW,
                "2026-02-01T00:00:00Z");
        PurchaseOrder inside = order(
                customer, OrderStatus.PAID,
                "2026-02-01T12:00:00Z");
        PurchaseOrder atEnd = order(
                customer, OrderStatus.PAID,
                "2026-02-02T00:00:00Z");

        insertFixture(atStart, inside, atEnd);

        List<PurchaseOrder> actual = repository.findWithinWindow(
                customer,
                Instant.parse("2026-02-01T00:00:00Z"),
                Instant.parse("2026-02-02T00:00:00Z"));

        assertThat(actual)
                .extracting(PurchaseOrder::getId)
                .containsExactly(atStart.getId(), inside.getId());
    }

    @Test
    void nativeQueryUsesCorrectCountAndStableOrder() {
        UUID customer = UUID.randomUUID();
        PurchaseOrder first = order(
                customer, OrderStatus.PAID,
                "2026-03-01T10:00:00Z");
        PurchaseOrder second = order(
                customer, OrderStatus.PAID,
                "2026-03-02T10:00:00Z");
        PurchaseOrder third = order(
                customer, OrderStatus.PAID,
                "2026-03-03T10:00:00Z");
        PurchaseOrder ignored = order(
                customer, OrderStatus.CANCELLED,
                "2026-03-04T10:00:00Z");

        insertFixture(first, second, third, ignored);

        Page<PurchaseOrder> page0 = repository
                .pageNativeByCustomerAndStatus(
                        customer,
                        OrderStatus.PAID.name(),
                        PageRequest.of(0, 2));
        Page<PurchaseOrder> page1 = repository
                .pageNativeByCustomerAndStatus(
                        customer,
                        OrderStatus.PAID.name(),
                        PageRequest.of(1, 2));

        assertThat(page0.getTotalElements()).isEqualTo(3L);
        assertThat(page0.getContent())
                .extracting(PurchaseOrder::getId)
                .containsExactly(third.getId(), second.getId());
        assertThat(page1.getContent())
                .extracting(PurchaseOrder::getId)
                .containsExactly(first.getId());
    }

    @Test
    void bulkUpdateIsObservableAfterClearingContext() {
        UUID customer = UUID.randomUUID();
        PurchaseOrder order = order(
                customer, OrderStatus.NEW,
                "2026-04-01T10:00:00Z");
        insertFixture(order);

        int affected = repository.transitionStatus(
                customer, OrderStatus.NEW, OrderStatus.PAID);

        assertThat(affected).isEqualTo(1);
        PurchaseOrder reloaded = repository
                .findById(order.getId())
                .orElseThrow();
        assertThat(reloaded.getStatus())
                .isEqualTo(OrderStatus.PAID);
    }
}
```

**Mức độ sẵn sàng của ví dụ:** test class trên là một cấu trúc JUnit/Spring Data JPA tương đối đầy đủ, nhưng vẫn cần dự án khai báo dependencies, package scan, entity/repository, migration có đúng DDL và Docker hoạt động. `postgres:16-alpine` là tag minh họa, nên pin/kiểm soát phiên bản theo chính sách CI. Khi `ddl-auto=validate`, Hibernate xác minh mapping dựa trên schema hiện có; nếu migration không chạy hoặc schema sai, test phải báo lỗi setup thay vì tự tạo bảng để đi tiếp.

### 10.3. Test đã xác minh điều gì?

| Test method | Bằng chứng có giá trị | Điều chưa được chứng minh |
| --- | --- | --- |
| `derivedQueryFiltersBothCustomerAndStatus` | Query được tạo từ method name lọc đúng khách/trạng thái và sắp theo timestamp trong PostgreSQL | Không chứng minh API HTTP hay authorization của customer. |
| `jpqlWindowIncludesStartAndExcludesEnd` | Bound parameter `Instant`, ranh giới thời gian và JPQL mapping đúng | Không chứng minh mọi timezone đầu vào từ HTTP được parse đúng. |
| `nativeQueryUsesCorrectCountAndStableOrder` | Native SQL, parameter status, count và page size trên PostgreSQL với fixture nhiều hàng | Không chứng minh hiệu năng hoặc tính ổn định khi có ghi đồng thời giữa hai page. |
| `bulkUpdateIsObservableAfterClearingContext` | Bulk JPQL ảnh hưởng đúng một row và entity đọc lại có trạng thái mới | Không chứng minh entity callback/version/transaction commit bên ngoài test. |

### 10.4. Giới hạn rất quan trọng của `@DataJpaTest`

Theo cơ chế Spring Boot test slice thường dùng, `@DataJpaTest` sẽ chạy mỗi test trong **test-managed transaction** và rollback sau test. Điều đó tốt cho cô lập fixture; các insert/SQL đã được **flush** vẫn thực sự được PostgreSQL xử lý trong transaction test, nhưng **chưa có commit nghiệp vụ bền vững**.

Nếu cần chứng minh:

- Một service `@Transactional` commit thật sau khi method trả về.
- Constraint deferred chỉ được kiểm tra ở commit.
- Hai transaction độc lập tranh chấp khóa hay isolation level.
- Outbox event chỉ được xử lý sau commit.

thì tạo **integration test phù hợp với transaction boundary** (chẳng hạn `@SpringBootTest` gọi service qua Spring proxy và không gắn `@Transactional` trên test), hoặc quản lý việc kết thúc test transaction có chủ đích bằng `TestTransaction`. Không lấy `flush()` làm bằng chứng `commit()`.

## 11. Thiết kế fixture mạnh: test phải có dữ liệu “chống lại” câu query sai

Một test chỉ chèn **một** order PAID của khách A rồi tìm PAID của A thường quá yếu: ngay cả query quên `customerId` hoặc quên `status` cũng có thể trả đúng record ấy.

Fixture mạnh cần có các **đối chứng âm tính**:

| Điều kiện cần kiểm | Fixture bổ sung cần tạo | Lỗi có thể phát hiện |
| --- | --- | --- |
| Đúng customer | Một order cùng status nhưng thuộc khách B | Query quên customer filter hoặc OR sai. |
| Đúng status | Một order khác status nhưng cùng khách A | Query quên status filter. |
| Thứ tự thời gian | Ít nhất hai order khác timestamp | Thiếu `ORDER BY` hoặc sort sai chiều. |
| Tie-breaker | Hai order **cùng** timestamp với ID khác nhau | Thứ tự không xác định khi phân trang. |
| Khoảng `[from, until)` | Hàng ở đầu, trong khoảng, đúng mốc cuối | Nhầm `<` với `<=` hoặc sai timezone. |
| Pagination | Ít nhất 3 hàng đúng filter khi page size 2 | Sai count, offset, thứ tự hoặc filter. |
| Không kết quả | Một customer chưa có order | Trả list rỗng/Optional.empty đúng, không lỗi tùy tiện. |
| Danh sách status | Hai status hợp lệ và một status không chọn | Sai `IN` hoặc xử lý empty list. |
| Bulk update | Hai order thỏa, một order không thỏa | Update quá rộng, số hàng bị ảnh hưởng sai. |
| Tenant/authorization scope | Cùng điều kiện nghiệp vụ nhưng khác tenant | Query rò rỉ dữ liệu giữa tenant. |

Nếu ứng dụng thực dùng multi-tenancy, chỉ lọc `customerId` có thể **không đủ**. Repository query cần mang `tenantId`/scope chính xác, và integration test phải cố tình có customer/order thuộc tenant khác. Cần đánh giá quyền truy cập ở API/service và kiểm chứng data isolation tại repository; không suy rằng gọi một method có tên `findByCustomerId` tự bảo đảm authorization.

### 11.1. Fixture và rollback phải độc lập

Sử dụng UUID riêng cho từng test để tránh trùng bản ghi khi các class chạy song song. `@DataJpaTest` rollback sau test thường giúp cleanup, nhưng dữ liệu được ghi qua một thread/transaction khác, service ngoài hoặc listener `REQUIRES_NEW` có thể **không rollback cùng test**. Với các loại integration test đó, cần kế hoạch xóa theo ID/namespace hoặc tạo database/schema/container cô lập.

Không dựa vào thứ tự test hay record còn sót từ lần chạy trước. Test phải chạy được độc lập và trong cả suite với cùng kết quả trong điều kiện môi trường tương đương.

## 12. Chẩn đoán failure theo tầng

| Triệu chứng | Khả năng cần xem | Bằng chứng ưu tiên |
| --- | --- | --- |
| Spring context không tạo được repository | Tên property derived query sai, JPQL không hợp lệ, entity không được scan | Exception chain và tên method/query gây lỗi. |
| `QueryCreationException` | Spring Data không parse được query/method hoặc metadata không khớp | `Caused by`, property path, JPQL constructor/class name. |
| `SQLGrammarException` hoặc `BadSqlGrammarException` | Native SQL sai bảng/cột, dialect, cú pháp hoặc mapping | SQL đã render, PostgreSQL error code, migration/schema. |
| `InvalidDataAccessApiUsageException` | Tham số/return type/query không phù hợp, gọi update sai cách | Stack trace Spring Data/JPA, `@Modifying`, query signature. |
| Query trả list rỗng bất ngờ | Bind sai enum/UUID/time, query lọc sai, fixture chưa flush | ID fixture, SQL/bind logs đã che secrets, bảng thật. |
| Query trả dư record | Thiếu tenant/customer/status filter, `OR` sai ngoặc | Dữ liệu đối chứng âm tính ở fixture. |
| Kết quả có đúng ID nhưng thứ tự thay đổi | Thiếu tie-breaker, offset với concurrent insert | SQL `ORDER BY`, ID/timestamp, trang liên tiếp. |
| Bulk update đổi DB nhưng entity còn trạng thái cũ | Persistence context giữ entity stale | Flush/clear, version/callback behavior. |
| Query chạy nhanh với vài fixture nhưng chậm production | Index/query plan hoặc N+1, count query nặng | SQL count, `EXPLAIN ANALYZE` với dữ liệu đại diện, metrics. |
| Chỉ lỗi ở CI, local/H2 xanh | PostgreSQL dialect, migration, timezone, extension khác | Version PostgreSQL/image, driver, schema, logs CI. |
| Assertion xanh nhưng thực ra không SQL query | First-level cache hoặc mock repository | Hibernate SQL logs, `flush + clear`, loại context/bean. |

### 12.1. Log SQL và bind parameter có chủ đích

Khi điều tra, có thể bật SQL logging và những logger bind parameter **phù hợp với phiên bản Hibernate** trong test. Ví dụ cấu hình Spring Boot minh họa:

```properties
spring.jpa.show-sql=false
logging.level.org.hibernate.SQL=DEBUG
# Hibernate 6: có thể xem xét logger bind parameters:
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Trong phiên bản Hibernate khác, tên logger bind có thể khác. **Không để bind TRACE thường trực trên CI dùng dữ liệu thật**, vì các parameter có thể chứa PII, token hoặc thông tin kinh doanh nhạy cảm. Chỉ bật tại môi trường kiểm soát, dùng dữ liệu giả, redaction và thời hạn lưu artifact phù hợp.

Khi query báo SQL syntax error, phân biệt:

1. **Query chưa parse:** có thể lỗi JPQL ở bước tạo repository bean.
2. **Đã chuyển sang SQL nhưng DB từ chối:** xem PostgreSQL error và câu SQL thực.
3. **SQL chạy nhưng mapping/return type sai:** xem entity field, enum, projection/DTO constructor và alias.
4. **Kết quả logic sai:** xem fixture, filter, thứ tự, ranh giới thời gian và dữ liệu đối chứng.

Tăng timeout Testcontainers không sửa được một câu JPQL dùng nhầm tên cột hay native SQL thiếu bảng.

## 13. Hiệu năng và tính đúng phải được tách thành các câu hỏi riêng

Một integration test có 10 bản ghi có thể phát hiện query filter sai nhưng không phát hiện query trở nên chậm trên một triệu bản ghi. Ngược lại, `EXPLAIN` cho biết query plan tại điều kiện đã đo, không chứng minh phép lọc nghiệp vụ đúng.

### 13.1. N+1 query

Với entity có quan hệ lazy, một vòng lặp:

```java
for (PurchaseOrder order : orders) {
    // Ví dụ giả định entity có quan hệ order.lines:
    // order.getLines().size();
}
```

có thể phát ra thêm query cho từng order khi truy cập association. Bài học hiện tại dùng entity không có association, nên đây là **rủi ro khi mở rộng mapping**, không phải code chạy trực tiếp với mẫu ở mục 3.

Kiểm soát bằng projection, `@EntityGraph`/fetch join hợp lý, batch fetching hoặc query theo IDs tùy trường hợp. Đo số câu SQL trên fixture có nhiều order/mỗi order nhiều line; đừng chỉ chạy một order vì N+1 sẽ không lộ rõ.

### 13.2. Test hiệu năng có ngân sách riêng

Nếu SLA đòi hỏi truy vấn trả trong một giới hạn cụ thể:

- Tách test correctness nhỏ khỏi benchmark/load test có dữ liệu quy mô đại diện.
- Quan sát SQL, query plan, index, cache, network và thống kê DB.
- Không đặt ngưỡng millisecond quá chặt trong CI chia sẻ CPU/I/O; dễ tạo flaky giả.
- Với pagination, đo thêm query `COUNT`, bộ lọc và sort, không chỉ thời gian lấy content.

Đừng tối ưu bằng cách bỏ bớt điều kiện `tenantId`, `status` hoặc loại bỏ assertion quyền truy cập. Tốc độ không bù được sự sai lệch dữ liệu.

## 14. Bài tập tình huống

### Tình huống A — Nhầm cú pháp JPQL với SQL

```java
@Query("select * from purchase_orders where customer_id = :id")
List<PurchaseOrder> findOrders(@Param("id") UUID id);
```

**Câu hỏi:** tại sao Spring báo lỗi tạo query?

**Gợi ý:** đây là SQL nhưng `@Query` mặc định hiểu JPQL. Hoặc viết JPQL theo entity:

```java
@Query("""
       select o from PurchaseOrder o
       where o.customerId = :id
       """)
List<PurchaseOrder> findOrders(@Param("id") UUID id);
```

hoặc chủ động khai báo `nativeQuery = true` và kiểm thử trên PostgreSQL thật.

### Tình huống B — Query lộ dữ liệu của khách khác

```java
List<PurchaseOrder> findByCustomerIdAndStatusOrStatus(
        UUID customerId, OrderStatus first, OrderStatus second);
```

Test hiện tại chỉ có order khách A nên xanh. Khi có khách B có trạng thái `PAID`, query bất ngờ trả order của B.

**Gợi ý:** `OR` không được gom thành `customerId AND (status1 OR status2)` như mong muốn. Dùng `StatusIn` hoặc JPQL với ngoặc rõ, tạo fixture khách B để bảo vệ regression. Với hệ đa tenant, đây còn là lỗi cô lập dữ liệu cần ưu tiên cao.

### Tình huống C — Khoảng ngày trả cả bản ghi đầu ngày hôm sau

```java
where o.createdAt between :fromTime and :untilTime
```

Test muốn lọc ngày 01/02 nhưng `untilTime` là `2026-02-02T00:00:00Z` và bản ghi đúng mốc ấy vẫn được trả.

**Gợi ý:** `BETWEEN` thường bao gồm cả hai đầu. Nếu muốn `[startOfDay, nextStartOfDay)`, dùng `>= :fromTime and < :untilTime`. Kiểm chứng đầu/cuối bằng fixture đúng ranh giới và timezone rõ ràng.

### Tình huống D — Native pagination sai `totalElements`

Native query lọc status `PAID`, nhưng `countQuery` lại chỉ lọc `customer_id`. Trang content chứa đúng hai PAID nhưng `page.getTotalElements()` đếm cả NEW/CANCELLED.

**Gợi ý:** điều kiện count phải phản ánh **cùng tập dữ liệu logic** với content query (không tính các join nhân bản như nhiều row một order nếu cần count distinct). Test với nhiều status và assert `totalElements` cùng số trang.

### Tình huống E — Bulk update nhưng object trong bộ nhớ vẫn `NEW`

Repository chạy `update PurchaseOrder o set o.status = PAID ...` rồi test đọc lại object đã load trước đó và nhận `NEW`.

**Gợi ý:** bulk JPQL bỏ qua trạng thái managed entity. Kiểm tra flush/clear và việc reload từ DB; cân nhắc semantics của `@Version`, callbacks và transaction. Không khẳng định DB update thất bại chỉ vì object cũ còn giá trị cũ.

### Tình huống F — Test xanh với H2, đỏ trên PostgreSQL

Native SQL dùng cú pháp vendor, cast UUID hoặc JSONB không được H2 hỗ trợ cùng cách. Local test dùng embedded database; CI production-like test dùng PostgreSQL.

**Gợi ý:** nếu mục tiêu là PostgreSQL compatibility, dùng PostgreSQL Testcontainers trong repository integration test, chạy cùng migration, schema và driver phù hợp. Không cố điều chỉnh SQL production chỉ để H2 chấp nhận nếu tính năng chính dựa vào PostgreSQL.

### Bài thực hành tổng hợp

Thiết kế thêm các test với schema của bài:

1. **Derived query:** kiểm tra `findTop3ByCustomerIdOrderByCreatedAtDescIdDesc` trên năm order, trong đó hai order có cùng `createdAt`; khẳng định đúng ba IDs theo tie-breaker.
2. **JPQL:** tạo hai trạng thái và hai customer; gọi `summarizeCustomer`, kiểm tra tổng số đơn/tổng `totalCents` theo từng trạng thái, không lẫn khách khác.
3. **Native SQL:** thử `pageNativeByCustomerAndStatus` với page size 2, page 0/1 và status không có kết quả; kiểm tra `totalElements` và thứ tự ổn định.
4. **Tham số rỗng:** xác định policy của `statuses = []` là trả list rỗng hay bỏ filter; implement service guard và test cả hai nhánh khi nghiệp vụ yêu cầu.
5. **Bulk update:** cập nhật NEW → PAID cho khách A, đảm bảo NEW của khách B không đổi; flush/clear rồi query lại, assert affected row count.
6. **Failure tại commit:** thêm một unique/deferrable constraint giả định có nhu cầu, thiết kế test riêng chứng minh failure ở mốc flush hoặc commit theo cơ chế constraint; giải thích vì sao `@DataJpaTest` rollback mặc định có thể không đủ.

Với mỗi test, viết **Given – When – Then**, phạm vi transaction, dữ liệu đối chứng âm tính, loại query được chạy và điều gì chưa được kết luận. Không dùng `assertThat(result).isNotEmpty()` làm assertion duy nhất cho một truy vấn nhiều điều kiện.

## 15. Checklist trước khi đưa repository integration test vào CI

- [ ] Đã xác định mỗi query là derived, JPQL hay native; dùng đúng tên property hoặc bảng/cột.
- [ ] Đã có schema migration thật và PostgreSQL Testcontainers, không vô tình thay bằng DB embedded.
- [ ] Có test bind `UUID`, enum, `Instant` và projection/DTO đúng loại.
- [ ] Có fixture khách/trạng thái khác để phát hiện query thiếu điều kiện hoặc `OR` sai.
- [ ] Với khoảng thời gian, đã kiểm tra đầu mốc, trong khoảng và đúng ranh giới kết thúc.
- [ ] Với phân trang, đã kiểm tra content, thứ tự có tie-breaker, count và page kế tiếp.
- [ ] Có chính sách rõ cho tham số null, list rỗng, `LIKE` wildcard và sort động.
- [ ] Không nối input người dùng trực tiếp vào cấu trúc SQL; các giá trị được parameter-bind.
- [ ] Đã kiểm tra bulk update/delete, ảnh hưởng persistence context, entity callback và version nếu liên quan.
- [ ] Đã dùng `flush + clear` khi cần xác minh SQL thực thay vì first-level cache.
- [ ] Không nhầm `flush` với `commit`; nếu cần commit/concurrency thì có test transaction riêng.
- [ ] Suite dùng fixture ID riêng, rollback/cleanup đúng và không phụ thuộc thứ tự test.
- [ ] Khi nghi ngờ N+1/query chậm, đã tách bài đo hiệu năng và xem query plan phù hợp.
- [ ] CI lưu JUnit report, PostgreSQL/Testcontainers logs và cấu hình phiên bản; secrets không bị in vào artifact.
- [ ] Kết quả test khẳng định **hành vi dữ liệu cụ thể**, không chỉ xác minh method trên mock được gọi.

## Kết luận

Derived query method, JPQL và native SQL là ba cách diễn đạt truy vấn ở cùng ranh giới **Spring Data JPA → database**, nhưng mỗi cách có cú pháp, khả năng và rủi ro khác nhau. Derived method thuận tiện cho truy vấn ngắn; JPQL dùng entity/property và diễn đạt được điều kiện/projection rõ; native SQL cho phép khai thác PostgreSQL nhưng phải bảo vệ mapping, bind parameter và count/pagination bằng test trên engine thật. Một integration test repository đáng tin phải có fixture đối chứng, tham số được bind an toàn, ranh giới thời gian và thứ tự xác định, hiểu flush/clear/commit và chạy trên PostgreSQL qua Testcontainers. Khi phân biệt đúng **query đã chạy**, **DB trả dữ liệu gì** và **transaction đã commit hay chưa**, chúng ta xây dựng được nền tảng persistence chính xác cho các bài kiểm thử API, service và messaging trong CI.
