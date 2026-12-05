# Rủi ro khi cache thực thể có quan hệ tải lười

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **JPA entity**, **Hibernate proxy**, **persistent collection**, **DTO projection** và **cache entry**; biết thành phần nào còn phụ thuộc persistence context.
- Giải thích vì sao cache một entity có quan hệ `LAZY` có thể gây `LazyInitializationException`, lỗi serialize, vòng lặp JSON, N+1 queries hoặc kết quả không nhất quán.
- Phân biệt **JPA first-level cache** (persistence context), **Hibernate second-level cache**, **Hibernate query cache** và **Spring Cache sử dụng Caffeine/Redis**.
- Xác định tác động của `@Transactional`, Spring AOP, self-invocation và Open Session in View đến thời điểm tải quan hệ.
- Chọn **DTO projection**, `JOIN FETCH`, `@EntityGraph`, batch loading hoặc chia truy vấn thành các bước có giới hạn thay vì chuyển toàn bộ object graph qua cache.
- Thiết kế cache key, TTL, version/generation, invalidation và quyền truy cập đúng khi dữ liệu có nhiều quan hệ cùng thay đổi.
- Viết integration test và đo **SQL query count, serialized value size, cache hit, lazy initialization, heap/GC, p95/p99** để xác nhận một chiến lược thực sự giảm tải nguồn.

## 1. Vấn đề: một thực thể không nhất thiết đã mang đủ dữ liệu

Trong module **DATA_CACHING**, cache giúp giảm độ trễ và tải nguồn mà vẫn phải kiểm soát **tính đúng đắn, độ mới và dung lượng**. Ở chương **Cache truy vấn**, một kỹ thuật thường gặp là lấy dữ liệu qua JPA/Hibernate rồi lưu kết quả vào Caffeine hoặc Redis để tránh gọi lại database.

Vấn đề nảy sinh khi kết quả ấy là **JPA entity có quan hệ tải lười** (*lazy-loaded association*). Ví dụ:

```java
@Entity
@Table(name = "purchase_order")
public class PurchaseOrder {
    @Id
    private Long id;

    @Column(nullable = false)
    private String tenantId;

    @Version
    private Long version;

    @ManyToOne(fetch = FetchType.LAZY)
    private Customer customer;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines = new ArrayList<>();

    // Constructors, getters/setters được lược bỏ.
}
```

Một truy vấn `SELECT` tải `PurchaseOrder` **không có nghĩa** Hibernate đã tải `customer` và toàn bộ `lines`. Tùy mapping, Hibernate có thể đặt proxy hoặc wrapper persistent collection để nạp dữ liệu khi property được truy cập lần đầu.

Nếu ta cache entity ấy, ta có thể đang lưu **một đối tượng chứa tham chiếu đến cơ chế ORM** thay vì một snapshot hoàn chỉnh, tự chứa và bất biến. Kết quả tùy thời điểm/lifecycle:

- Đọc quan hệ sau khi persistence context đóng có thể thất bại.
- Redis serializer có thể vô tình kích hoạt thêm SQL hoặc gặp proxy không serialize được.
- Caffeine có thể giữ **chính cùng object reference**, khiến một request khác thay đổi object đang được chia sẻ.
- Một quan hệ được nạp muộn có thể phản ánh phiên bản database khác với các trường đã cache.
- Ngay cả khi response đúng ở request đầu, cache hit sau đó có thể không giữ đúng quyền, tenant hoặc trạng thái quan hệ mới nhất.

**Nguyên tắc của bài:** đừng cache một Hibernate entity có quan hệ LAZY chỉ vì nó đã được repository trả về thành công. Trước tiên hãy xác định **đơn vị dữ liệu cần cache** và hợp đồng nhất quán của đơn vị đó.

## 2. Quan hệ LAZY là cơ chế truy cập dữ liệu, không phải dữ liệu sẵn có

Trong JPA, `FetchType.LAZY` là chỉ dẫn rằng quan hệ có thể được tải khi cần. Hibernate thường triển khai bằng:

- **Proxy cho quan hệ to-one**, ví dụ `order.getCustomer()`.
- **Persistent collection wrapper** cho quan hệ to-many, ví dụ `order.getLines()`.
- Một số cơ chế enhancement/lazy attribute loading tùy phiên bản và cấu hình.

```mermaid
flowchart LR
    R[Repository SELECT order] --> E[Managed PurchaseOrder]
    E --> S[id, tenantId, version]
    E --> P[customer: lazy proxy]
    E --> C[lines: persistent collection]
    P -. khi truy cập .-> DB[(Database)]
    C -. khi truy cập .-> DB
```

Khi proxy còn liên hệ tới **persistence context/session có thể tải dữ liệu**, truy cập thuộc tính chưa nạp có thể phát sinh SQL. Khi entity đã detached và không có session phù hợp, thao tác ấy thường không còn khả năng tải quan hệ.

### To-one không mặc định là LAZY

Trong JPA, `@ManyToOne` và `@OneToOne` có default fetch type là **EAGER**, còn `@OneToMany` và `@ManyToMany` thường mặc định **LAZY**. Vì vậy bài này chủ động viết `fetch = FetchType.LAZY` ở to-one để tránh giả định sai về cấu hình.

Việc JPA định nghĩa EAGER không có nghĩa provider nhất thiết tải bằng **một SQL JOIN**; nó có thể phát sinh secondary SELECT và N+1. Thay đổi mapping toàn hệ thống sang EAGER không phải một phương án chữa lỗi cache an toàn.

## 3. Persistence context và vòng đời managed/detached

Một entity có thể ở các trạng thái:

| Trạng thái | Ý nghĩa | Tác động khi cache entity |
| --- | --- | --- |
| **Managed** | Entity đang thuộc persistence context, Hibernate theo dõi thay đổi | Tham chiếu gắn lifecycle của EntityManager/session |
| **Detached** | Entity không còn được persistence context hiện tại quản lý | Quan hệ LAZY chưa nạp thường không thể tự nạp |
| **Transient** | Object chưa được persistence context quản lý/persist | Không đồng nghĩa snapshot authoritative |
| **Removed** | Đang được đánh dấu xóa trong context | Không được coi là value cache hợp lệ sau commit xóa |

Ví dụ thường gặp:

```java
@Service
public class OrderQueryService {
    private final OrderRepository repository;

    public OrderQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public PurchaseOrder findEntity(String tenantId, long id) {
        return repository.findByTenantIdAndId(tenantId, id)
            .orElseThrow();
    }
}
```

Nếu caller nhận `PurchaseOrder` sau khi transaction/session đã đóng rồi gọi:

```java
PurchaseOrder order = orderQueryService.findEntity("t9", 42L);
int count = order.getLines().size();
```

Hibernate có thể ném:

```text
org.hibernate.LazyInitializationException:
failed to lazily initialize a collection ... no Session
```

**Điều kiện quan trọng:** không phải mọi truy cập đều thất bại. Nếu collection đã được initialize khi session còn mở, hoặc có một session phù hợp vẫn hoạt động theo cấu hình, có thể đọc nó. Ví dụ chỉ minh họa lỗi khi association **chưa tải** và entity **không còn session hợp lệ**.

### Chuyển sang cache không gắn entity với transaction mới

Lấy một detached entity từ Redis rồi gọi một method `@Transactional` ở nơi khác **không tự gắn proxy cũ** vào EntityManager mới. Tương tự, lấy một entity reference từ Caffeine không bảo đảm nó đang managed trong persistence context của request hiện tại.

**Transaction của request không biến một object bất kỳ thành managed entity.** Cần hiểu rõ `merge`, `find` hoặc repository load có ý nghĩa riêng; không gọi `merge` chỉ để “chữa cache”, vì nó có thể dẫn đến truy vấn hoặc ghi ngoài ý định.

## 4. Vì sao một cache hit vẫn có thể gọi database?

Giả sử Spring service cache entity:

```java
@Cacheable(
    cacheNames = "orderEntity",
    key = "#tenantId + ':' + #id"
)
public PurchaseOrder findOrder(String tenantId, long id) {
    return repository.findByTenantIdAndId(tenantId, id)
        .orElseThrow();
}
```

Ở một lần gọi:

```text
Request A:
  Spring Cache MISS
  Repository SELECT order
  Return PurchaseOrder (lines chưa initialize)
  Caffeine cache giữ entity reference

Request B:
  Spring Cache HIT, không SELECT order lần nữa
  Code B gọi order.getLines()
      -> Có thể thử SELECT lines hoặc ném LazyInitializationException
```

Nếu còn session hợp lệ, cache hit ở method repository **không chắc chắn là “zero SQL”**: các quan hệ lazy được dùng sau đó có thể kích hoạt query. Nếu session đã đóng, lỗi chuyển từ chi phí truy vấn thành exception.

Điều cần đo là **số SQL của toàn bộ request/use case**, không chỉ SQL trong body của method `@Cacheable`. Nếu response serializer đi qua collection ở tầng web, chỉ đo query trong service sẽ bỏ sót N+1 phát sinh sau service.

### Cache hit không tương đương snapshot đầy đủ

Một entity có thể:

- Có trường cơ bản đã nạp, quan hệ A chưa nạp.
- Có quan hệ B đã nạp một phần thông qua logic khác.
- Chứa proxy tham chiếu Hibernate metadata.
- Có collection được nạp trong một transaction/snapshot khác với thời điểm parent được cache.

Không thể chỉ kiểm tra `cache.getIfPresent(key) != null` rồi kết luận toàn bộ object graph đã sẵn sàng để dựng response.

## 5. LazyInitializationException: triệu chứng của sai ranh giới dữ liệu

Một lỗi thường thấy:

```text
org.hibernate.LazyInitializationException:
could not initialize proxy - no Session
```

Các kịch bản thường gây ra:

1. Service `@Transactional(readOnly = true)` lấy entity rồi return.
2. Transaction kết thúc, persistence context đóng hoặc entity detached.
3. Spring Cache giữ entity hoặc Redis deserialize lại object.
4. Controller, mapper, Jackson serializer hoặc background task truy cập association chưa nạp.
5. Không còn session hợp lệ để Hibernate thực hiện lazy load.

### Đừng mặc định chữa bằng cách mở transaction rộng hơn

Có thể bật Open Session in View hoặc mở transaction ở tầng controller để làm lỗi biến mất, nhưng điều đó **chuyển SQL bất ngờ tới những nơi khó kiểm soát**:

- Serializer có thể tạo hàng chục query sau service.
- Latency API phụ thuộc độ sâu object graph và dữ liệu thật của từng user.
- Persistence context sống lâu hơn, tăng memory và số thực thể được giữ.
- Database read xảy ra sau thời điểm business service đã hoàn tất công việc.
- Một entity lấy từ cache có thể vẫn detached; mở session mới **không tự giải quyết mọi proxy cũ**.

Giải pháp có tính kiến trúc hơn là: **tải đúng dữ liệu cần thiết trong một read boundary rõ ràng, chuyển thành DTO bất biến rồi cache DTO**.

## 6. N+1 queries: cache object không chữa được kế hoạch fetch sai

Giả sử trang hiển thị 50 đơn hàng, mỗi đơn hiển thị tên khách hàng:

```java
List<PurchaseOrder> orders = repository.findRecentOrders("t9");

List<String> customerNames = orders.stream()
    .map(order -> order.getCustomer().getDisplayName())
    .toList();
```

Nếu query đầu lấy 50 đơn hàng, sau đó mỗi `getCustomer()` lazy cần một SELECT khác, tổng có thể gần:

\[
Q \approx 1 + N = 51\ \text{SQL queries}.
\]

Đây là **kịch bản xấu đơn giản**. SQL count thực tế phụ thuộc number of distinct customers, persistence context, Hibernate second-level cache, batch fetching, entity graph và plan. Nó không nhất thiết luôn bằng 51.

### N+1 có thể xuất hiện ở nhiều nơi

```text
Repository: 1 SELECT lấy 50 orders
Mapper: có thể thêm 50 SELECT customer
Serializer JSON: có thể thêm 50 SELECT order_lines
       |
       v
Request chỉ nhìn như "GET /orders" nhưng chạy >100 SQL.
```

Nếu chỉ cache `orders` ở Caffeine:

- Request sau có thể tránh SELECT danh sách.
- Nhưng các association chưa initialize có thể vẫn cố tải SQL, hoặc ném exception.
- Nếu một request trước vô tình initialize associations trên cùng cached reference, lần sau có thể thấy trạng thái khác do order ngẫu nhiên của request.

**Cache entity không phải cách thay thế việc thiết kế fetch plan.** Phải đo cả request và chỉ tải các quan hệ thực sự cần thiết.

## 7. JSON serialization có thể kích hoạt SQL và vòng lặp

Một controller trả entity trực tiếp:

```java
@GetMapping("/orders/{id}")
public PurchaseOrder getOrder(
        @PathVariable long id,
        Authentication authentication) {
    return service.findForCurrentTenant(authentication, id);
}
```

Jackson hoặc một serializer khác có thể gọi getters của object khi tạo JSON. Nếu entity có quan hệ lazy, hành động dựng response có thể:

- Trigger SQL để nạp `customer` hoặc `lines` nếu session còn mở.
- Ném `LazyInitializationException` nếu session đã đóng.
- Đi theo quan hệ hai chiều `order → lines → order → lines ...` gây vòng lặp serialize hoặc body quá lớn.
- Đụng field nhạy cảm (email nội bộ, cost price, metadata phân quyền) không định xuất ra API.
- Serializing `HibernateProxy` hoặc `PersistentCollection` khó khăn nếu provider chưa có cấu hình tương thích.

### @JsonIgnore không phải lời giải dữ liệu tổng thể

Các annotation như `@JsonIgnore`, `@JsonManagedReference` và `@JsonBackReference` có thể giúp **định nghĩa JSON graph**, nhưng chúng không tự:

- Ngăn mapper khác lazy-load ngoài serializer.
- Bảo đảm entity cache có snapshot nhất quán.
- Cập nhật dữ liệu cũ khi nguồn thay đổi.
- Cách ly tenant và permission.
- Giải quyết DTO schema version hoặc cache invalidation.

Một Jackson Hibernate module, nếu tương thích với phiên bản Hibernate/Jackson đang dùng, có thể xử lý proxy theo cấu hình riêng. Nó **không biến mọi lazy collection thành dữ liệu đã nạp** và không thay thế fetch plan chủ động.

## 8. Redis serialization: không phải entity nào cũng là value an toàn

Spring Cache có thể được cấu hình dùng Redis với serializer JSON, JDK hoặc codec tùy stack; **không giả định mọi dự án có cùng Redis serializer mặc định**. Khi value là Hibernate entity:

| Trạng thái | Hậu quả có thể |
| --- | --- |
| Proxy chưa initialize | Serializer cố đọc property rồi phát sinh SQL/lỗi |
| Entity detached | Không thể lazy-load khi serialize hoặc deserialize |
| Persistent collection wrapper | Phụ thuộc metadata ORM, serializer/type information |
| Quan hệ hai chiều | JSON recursion, payload lớn hoặc vượt độ sâu |
| Field nhạy cảm | Payload Redis/backup/log có thể chứa dữ liệu không nên chia sẻ |
| Thay đổi entity mapping giữa deploy | Serialization schema không tương thích |
| Value chứa class provider-specific | Phụ thuộc phiên bản Hibernate/Jackson và classpath |

**Cẩn trọng bảo mật:** bật polymorphic default typing/deserialization không giới hạn class chỉ để khôi phục proxy là rủi ro; dùng serializer với allowlist/schema rõ, dữ liệu đầu vào đáng tin và bản DTO thuần không phụ thuộc Hibernate.

Redis chứa một byte representation được ứng dụng định nghĩa, **không phải một persistence context đang sống**. Deserialize một entity không tự tạo identity, transaction, lazy loader hay first-level cache theo cách phù hợp.

### Caffeine khác Redis về reference

- **Caffeine** mặc định giữ object reference trong cùng JVM; cùng value có thể bị nhiều thread/request đọc và thay đổi nếu object mutable.
- **Redis** thường trao đổi serialized bytes; value được deserialize thành object mới khi đọc, nhưng vẫn có schema, stale data và size concerns.

Cả hai đều không nên nhận một entity có lifecycle/side effect không được kiểm soát làm cache value chỉ vì nó “implement Serializable”.

## 9. Caffeine aliasing: cùng reference bị nhiều người sửa

Ví dụ:

```java
Cache<Long, PurchaseOrder> cache = Caffeine.newBuilder()
    .maximumSize(10_000)
    .build();

PurchaseOrder order = repository.findById(42L).orElseThrow();
cache.put(42L, order);

PurchaseOrder cached = cache.getIfPresent(42L);
cached.setStatus(OrderStatus.CANCELLED);
```

Nếu `cached` chính là object được cache, việc sửa property **đã sửa value trong cache tại JVM đó**; điều đó **không đồng nghĩa database đã commit trạng thái mới**. Request khác có thể đọc trạng thái `CANCELLED` chưa bao giờ được persist.

Một entity mutable còn có thể bị đổi collection, thêm phần tử, hoặc bị mapper sửa field khi dựng view. Với nhiều request đồng thời, shared reference tạo rủi ro data race mà JPA entity thông thường **không được thiết kế như shared thread-safe object**.

### Vì sao DTO bất biến cải thiện tình hình?

Một `record` Java với fields bất biến và collections được sao chép thành immutable snapshot:

```java
public record OrderSummary(
    long orderId,
    long sourceVersion,
    String status,
    String customerName,
    List<OrderLineSummary> lines
) {
    public OrderSummary {
        lines = List.copyOf(lines);
    }
}

public record OrderLineSummary(
    long productId,
    int quantity,
    BigDecimal priceAtPurchase
) {}
```

`List.copyOf` tạo list không sửa được qua interface; bản thân các phần tử cũng nên bất biến (ở đây là `record` chứa value types thích hợp). Cần để ý `BigDecimal` immutable, nhưng những object domain khác có thể chứa nested mutable fields.

**DTO cache vẫn có consistency/TTL/invalidation**, song tránh được proxy ORM và shared managed entity lifecycle.

## 10. equals, hashCode, toString và logging có thể lazy-load

Một bẫy khác nằm ngoài controller:

```java
log.debug("Loaded order {}", order);
Set<PurchaseOrder> unique = new HashSet<>(orders);
```

Nếu `toString()`, `equals()` hoặc `hashCode()` tự duyệt `customer`, `lines`, `product`, chúng có thể:

- Kích hoạt SQL bất ngờ.
- Ném `LazyInitializationException`.
- Đệ quy vô hạn qua quan hệ hai chiều.
- Thay đổi hash code khi collection/entity thay đổi, làm sai cấu trúc `HashSet` hoặc cache key.
- Vô tình ghi field nhạy cảm vào log.

Các tiện ích sinh method tự động, chẳng hạn Lombok `@Data` trên entity có quan hệ, cần được xem xét kỹ vì mặc định có thể đưa nhiều field vào các method ấy.

**Gợi ý:** triển khai identity/equality của entity theo chiến lược ổn định của mô hình (với caveat generated IDs, transient entities và inheritance/proxies); không đưa lazy collections vào `toString/equals/hashCode`. Đừng dùng nguyên entity mutable làm cache key.

## 11. L1, L2 và query cache của Hibernate không giống Spring Cache

Vì chữ “cache” xuất hiện ở nhiều nơi, cần tách rõ:

| Cơ chế | Đối tượng và phạm vi | Vấn đề chính |
| --- | --- | --- |
| **JPA first-level cache** | Identity map trong mỗi `EntityManager`/persistence context; gắn transaction/session | Tránh nạp lại cùng managed entity theo identity trong context, không phải cache chia sẻ kết quả mọi JPQL query |
| **Hibernate second-level cache** | Cache tùy chọn theo entity/collection region, vượt qua một session; provider/strategy cụ thể | Cache state theo ID/collection, consistency và invalidation theo khả năng provider |
| **Hibernate query cache** | Tùy chọn lưu thông tin result query có thể tái sử dụng với tham số/region phù hợp | Query/result metadata, invalidation query spaces và phối hợp L2; không mặc định bật hoặc tránh mọi SQL |
| **Spring Cache + Caffeine** | Value tùy ý do method trả về và key do app xác định, local JVM | Reference/mutation, TTL, key, invalidation và hit của method |
| **Spring Cache + Redis** | Value serialize theo key do app xác định, chia sẻ giữa instances | Schema, key isolation, network, TTL/version/failover |
| **Database buffer pool** | Data/index pages nằm trong database engine | SQL vẫn chạy; thuộc transaction/page management của DB |

Hibernate second-level cache không đồng nghĩa **serialize nguyên managed entity graph với Hibernate proxy rồi bỏ vào Redis**. Provider caching strategy có thể lưu entity state và collection entries theo cơ chế riêng; quan hệ lazy có thể cần region/fetch riêng và consistency strategy phù hợp.

### L1 cache luôn gắn với persistence context

Trong cùng persistence context, `find` cùng entity identity có thể trả managed instance đã có. Nhưng một **JPQL query khác**, đặc biệt query join/filter, vẫn có thể cần chạy SQL để biết tập kết quả. Không nói “JPA L1 cache có 99% hit nên không có SQL query”.

### L2 cache không luôn chứa toàn bộ graph

Cache một `Order` entity region không đảm bảo `Order.lines` đã được cache hoặc initialized; lazy collections có thể có vùng cache khác và vẫn cần query hoặc proxy access. Chiến lược L2 phải phù hợp với dữ liệu immutable/read-mostly hoặc concurrency semantics tương ứng.

### Query cache không thay thế version của nghiệp vụ

Hibernate query cache có invalidation dựa trên cơ chế cập nhật query spaces/provider version; nó không tự biết mọi thay đổi **ngoài Hibernate** nếu ứng dụng dùng bulk native SQL, dịch vụ khác cập nhật nguồn hoặc trigger/CDC không đi qua provider. Khi dùng query cache phải test các đường ghi thực sự và xác minh tính đúng.

## 12. Chiến lược ưu tiên: cache projection chứ không cache entity

Làm rõ ba ranh giới:

```text
JPA Entity:
  Dùng trong phạm vi persistence context/transaction để đọc/ghi.

Projection/DTO:
  Snapshot tự chứa cho một use case, không mang lazy proxy.

Cache value:
  DTO bất biến + sourceVersion/generation + thời hạn
  và policy phân quyền/scope đã được định nghĩa.
```

Thay vì method trả `PurchaseOrder`, một query có thể trả DTO chỉ chứa thông tin API cần. Mọi association dùng để dựng DTO được đọc **có chủ đích trong query/transaction**, chứ không để controller tùy ý nạp.

### Đặt đúng phạm vi dữ liệu

Ví dụ màn hình “danh sách đơn hàng” chỉ cần:

- ID, trạng thái, thời gian tạo và tổng tiền.
- Tên hiển thị khách hàng (nếu caller có quyền).
- Số dòng hàng hoặc vài trường tóm tắt; không cần mọi line và toàn bộ product detail.

Cache một graph `Order → lines → product → supplier → contracts` là không cần thiết, vừa chậm vừa có rủi ro chứa dữ liệu nhạy cảm.

DTO projection **giảm kích thước bản sao**, dễ version schema và rõ dependency khi invalidate, nhưng vẫn phải có TTL, key và freshness guard. Không quảng cáo DTO là cơ chế nhất quán tự động.

## 13. Dùng JPQL constructor projection để tránh proxy trên đường đọc

Một endpoint chỉ cần thông tin sản phẩm public và tên category. Thay vì load `Product` entity rồi gọi `product.getCategory().getName()` trong controller, có thể dựng DTO ngay trong SQL/JPQL:

```java
package com.example.catalog;

public record ProductPreview(
    Long productId,
    Long sourceVersion,
    String title,
    String categoryName
) {}
```

Repository:

```java
public interface ProductRepository
        extends JpaRepository<Product, Long> {

    @Query("""
        select new com.example.catalog.ProductPreview(
            p.id, p.version, p.title, c.name
        )
        from Product p
        left join p.category c
        where p.tenantId = :tenantId
          and p.id = :productId
          and p.published = true
        """)
    Optional<ProductPreview> findPublishedPreview(
        @Param("tenantId") String tenantId,
        @Param("productId") Long productId
    );
}
```

Service chỉ cache projection:

```java
@Service
public class PublicProductQueryService {
    private final ProductRepository products;

    public PublicProductQueryService(ProductRepository products) {
        this.products = products;
    }

    @Transactional(readOnly = true)
    @Cacheable(
        cacheNames = "publishedProductPreview",
        key = "#tenantId + ':' + #productId",
        unless = "#result == null"
    )
    public ProductPreview getPublishedPreview(
            String tenantId, Long productId) {
        return products.findPublishedPreview(tenantId, productId)
            .orElse(null);
    }
}
```

Đây là **mẫu minh họa**: cần định nghĩa entity `Product`, mapping category, cấu hình cache/TTL, imports, constraints và cơ chế xác thực tenant. Constructor expression phải khớp đúng types/signature, repository/provider và schema của dự án. `null` ở ví dụ không được cache vì `unless`; nếu muốn negative cache, hãy định nghĩa riêng trạng thái NOT_FOUND và TTL.

### Lợi ích quan trọng

- Không có `Product`/`Category` managed entity được đưa vào Redis/Caffeine.
- Kết quả chỉ chứa những field cần cho API, dễ serialize theo schema.
- Quan hệ to-one category đã được thể hiện **có chủ đích** bằng `LEFT JOIN` trong một truy vấn, thay vì để mapper kích hoạt lazy SELECT khó đo.
- Java `record` giúp hạn chế mutation và aliasing.
- Phạm vi tenant và `published` có mặt trong query, dễ review hơn một controller đọc entity rồi lọc sau.

### Điều DTO không tự giải quyết

- `@Cacheable` có thể trả hit **trước khi method repository/query được gọi**. Vì vậy nếu authorization thay đổi theo caller, kiểm tra quyền không được chỉ nằm trong body method bị bỏ qua khi hit.
- `sourceVersion` của `Product` có thể không tăng khi **category.name** đổi; nếu `ProductPreview` chứa category name, phải invalidate khi category thay đổi hoặc dùng aggregate/dependency generation phù hợp.
- Caffeine/Redis TTL không tự biết sản phẩm mới bị unpublish hoặc quyền tenant bị thu hồi.
- `@Transactional` không tự commit/rollback Redis cùng database; lời gọi qua Spring proxy và advice order cần được hiểu rõ.

**Lý do cache DTO là để loại bỏ vòng đời ORM khỏi cache**, không phải để xóa nghĩa vụ consistency.

## 14. Khi cần nhiều dòng con: fetch trong transaction, chuyển thành snapshot

Một màn hình chi tiết đơn hàng thực sự cần 10 dòng hàng. Có thể tải dữ liệu trong transaction rồi dựng DTO khi **các quan hệ cần thiết vẫn được phép đọc**:

```java
@Service
public class OrderDetailQueryService {
    private final OrderRepository repository;

    public OrderDetailQueryService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderSummary loadSummary(String tenantId, long id) {
        PurchaseOrder order = repository.findForDetail(tenantId, id)
            .orElseThrow();

        List<OrderLineSummary> lines = order.getLines().stream()
            .map(line -> new OrderLineSummary(
                line.getProductId(),
                line.getQuantity(),
                line.getPriceAtPurchase()
            ))
            .toList();

        return new OrderSummary(
            order.getId(),
            order.getVersion(),
            order.getStatus().name(),
            order.getCustomer().getDisplayName(),
            lines
        );
    }
}
```

Đây là **pseudocode Java gần production** để minh họa ranh giới: getters/entity mappings do dự án định nghĩa; `findForDetail` phải có fetch plan hợp lý cho customer/lines. DTO trả về sau method đã chứa dữ liệu, không cần association lazy khi controller serialize.

### Đừng hiểu “tải trong transaction” là “tải tất cả”

Truy vấn chi tiết 10 lines khác với trang danh sách **200 orders, mỗi order 500 lines**. Nếu mapper duyệt toàn bộ collection mỗi lần chỉ để đếm số dòng, nó vẫn có thể tải hàng trăm nghìn rows. Tối ưu cần dựa trên nhu cầu:

- Chỉ cần `lineCount`: query `COUNT`/projection thích hợp.
- Chỉ cần 3 dòng gần nhất: query giới hạn/order trực tiếp trên OrderLine repository.
- Cần màn hình chi tiết đầy đủ: fetch có giới hạn, mapping trong transaction.
- Cần một trang order list: projection to-one hoặc hai giai đoạn, không fetch mọi to-many relation.

Nếu business giới hạn kích thước order, hãy ghi rõ constraint ấy và test payload/memory. Đừng để “DTO snapshot” trở thành một graph khổng lồ có tên gọi khác.

## 15. JOIN FETCH và @EntityGraph: chọn theo cardinality

Hibernate/JPA hỗ trợ fetch plan tường minh. Ví dụ chỉ lấy customer cùng một order:

```java
public interface OrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    @EntityGraph(attributePaths = {"customer"})
    @Query("""
        select o from PurchaseOrder o
        where o.tenantId = :tenantId
          and o.id = :orderId
        """)
    Optional<PurchaseOrder> findForDetail(
        @Param("tenantId") String tenantId,
        @Param("orderId") long orderId
    );
}
```

`@EntityGraph(attributePaths={"customer"})` yêu cầu load quan hệ customer theo fetch graph thay vì chờ controller tải lazy. Một dạng JPQL tương đương về **ý định tải** trong nhiều tình huống:

```java
@Query("""
    select o from PurchaseOrder o
    join fetch o.customer
    where o.tenantId = :tenantId
      and o.id = :orderId
    """)
Optional<PurchaseOrder> findWithCustomer(...);
```

**Lưu ý:** `JOIN FETCH` với `INNER JOIN` loại order không có customer, khác với `LEFT JOIN FETCH`; chọn theo optionality thật. `@EntityGraph` không bắt buộc provider sinh SQL giống hệt JPQL join fetch; phải kiểm tra plan và SQL thực tế.

### To-one và to-many có trade-off khác nhau

| Kiểu quan hệ | Fetch thường có chi phí gì? | Lưu ý |
| --- | --- | --- |
| To-one customer/category | Một join có thể cung cấp field trong cùng row set | Vẫn xem filter, nullability, indexes, permissions |
| To-many lines | Một parent lặp lại qua mỗi child row | Row multiplication, payload lớn |
| Nhiều to-many bags | Tích số lượng hàng giữa các collections có thể bùng nổ | Hibernate có thể báo `MultipleBagFetchException` trong một số mapping |
| To-many + pagination | Phân trang trên rows join không tương đương phân trang parent | Provider có thể paginate trong memory hoặc fail với guard setting |

Không bật `FetchType.EAGER` trên mọi association để “hết lazy exception”: bạn có thể biến đường đọc nhẹ thành query graph cực lớn ở mọi use case.

### Bẫy pagination với collection fetch

Giả sử mỗi order có 20 lines:

```sql
-- Minh họa số dòng JOIN, không phải một JPQL chuẩn hoàn chỉnh.
SELECT o.*, l.*
FROM purchase_order o
LEFT JOIN order_line l ON l.order_id = o.id
ORDER BY o.created_at DESC
LIMIT 20;
```

`LIMIT 20` ở đây giới hạn **joined rows**, không nhất thiết lấy 20 **distinct orders**; có thể chỉ được một order với 20 lines. Khi Hibernate gặp collection fetch + pageable, tùy phiên bản/cấu hình nó có thể **áp pagination trong memory**, cảnh báo hoặc ném exception nếu bật guard như `hibernate.query.fail_on_pagination_over_collection_fetch`.

Không dựa vào hành vi ấy như một tối ưu. Hãy chọn **two-step pagination** với key/order ổn định, hoặc projection/đọc child riêng có giới hạn.

## 16. Two-step pagination và batch fetching

Một cách tránh kéo toàn bộ object graph khi phân trang:

1. Query **page of parent IDs** theo sort ổn định, có tie-breaker ID.
2. Dùng các IDs ấy để fetch những fields/child rows cần thiết bằng một hoặc vài query có giới hạn.
3. Group child rows và dựng DTO theo thứ tự IDs gốc.
4. Cache DTO page nếu key/filter/snapshot hợp lệ; invalidation khi membership/order đổi.

```text
Page query:
  SELECT order IDs for tenant t9 with sort createdAt DESC, id DESC
  LIMIT 20
      |
      v
Load details:
  SELECT needed parent/customer fields WHERE order_id IN (...)
  SELECT needed order line fields WHERE order_id IN (...)
      |
      v
Group by order ID, preserve original page order
      |
      v
Immutable List<OrderCard> with collectionGeneration
```

Tránh một query fetch join nhiều collection kết hợp `Pageable`. Nếu cần to-many collection theo parent IDs, dùng bounded batch size để tránh một `IN` khổng lồ và quan sát row count.

### Batch loading hỗ trợ nhưng không xóa nhu cầu thiết kế

Trong Hibernate, các cấu hình như batch fetch size hoặc annotation `@BatchSize` có thể gộp nhiều lazy loads thành số query nhỏ hơn N:

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 32)
private List<OrderLine> lines = new ArrayList<>();
```

Nếu có 64 orders, tải collections theo batch có thể giảm số SELECT so với 64 truy vấn đơn lẻ, **nhưng không bảo đảm luôn đúng 2 query**: còn phụ thuộc session, association, parameter limits, ORM version và cách accesses diễn ra.

`@BatchSize` không biến lazy collection thành snapshot có thể serialize trong Redis; nó chỉ tối ưu cách Hibernate tải khi cần. Sau khi dựng DTO, controller và cache không nên tự trigger SQL.

## 17. Open Session in View: che lỗi chứ không xóa vấn đề

Spring web apps có thể bật **Open Session/EntityManager in View** (OSIV): persistence context còn khả dụng trong một phần vòng đời xử lý HTTP, kể cả giai đoạn render/serialize response. Tùy phiên bản và cấu hình Spring Boot, hành vi mặc định có thể khác, vì vậy **phải xem cấu hình thực tế**.

Nếu OSIV bật:

```text
Controller gọi service
  -> service @Transactional SELECT order
  -> method return
  -> JSON serializer chạm order.lines (LAZY)
  -> ORM có thể phát thêm SELECT sau service transaction
```

Lỗi `LazyInitializationException` có thể tạm biến mất, nhưng:

- SQL không còn nằm trong transaction boundary mà reviewer tưởng đang kiểm soát.
- Serializer có thể kích hoạt N+1 và gây API p99 tăng theo số associations.
- Các lazy loads tách thời điểm có thể nhìn những snapshot nguồn khác nhau theo DB isolation và transaction.
- OSIV không bảo đảm một entity **được lấy từ Redis/Caffeine đã detached** tự có session để lazy-load.
- Kết nối/session giữ dài hơn có thể tạo pressure dưới tải cao.

Một tùy chọn để phơi bày dependency trong test Spring Boot:

```properties
spring.jpa.open-in-view=false
```

Đây là **lựa chọn thiết kế cần kiểm thử**, không phải thao tác “tắt một flag là mọi lỗi biến mất”. Hãy sửa service để dựng DTO hoàn chỉnh trong transaction, có explicit fetch plan và tests khi OSIV tắt.

### Không bật lazy_load_no_trans như một phép chữa nhanh

Một số cấu hình Hibernate có thể hỗ trợ lazy loading bên ngoài transaction qua temporary session khi kích hoạt tùy chọn tương ứng. Điều đó dễ tạo truy vấn ngầm, N+1 và khác snapshot, không nên là chiến lược cache entity production mặc định. Cần hiểu version/provider behavior trước khi bật.

## 18. Spring AOP, @Cacheable và ranh giới @Transactional

Một service có thể gắn đồng thời:

```java
@Transactional(readOnly = true)
@Cacheable(cacheNames = "orderEntity", key = "#tenantId + ':' + #id")
public PurchaseOrder read(String tenantId, long id) {
    return repository.findByTenantIdAndId(tenantId, id)
        .orElseThrow();
}
```

Hai annotation thường do **Spring AOP advice** khác nhau xử lý. Tùy interceptor order:

- Cache advice có thể trả hit **trước khi transaction advice mở transaction**.
- Hoặc transaction advice mở transaction rồi cache advice trả hit, nhưng cached entity vẫn có thể detached và lazy proxy vẫn thiếu session hợp lệ.
- Cache put có thể diễn ra trước/sau transaction commit tùy thứ tự advice và transaction-aware cache manager.
- Redis/Caffeine không tham gia SQL rollback chỉ vì cùng method có `@Transactional`.

**Không suy diễn hành vi từ thứ tự annotation trên code.** Test Spring context thật để biết advice ordering, proxy loại nào và cache manager gì.

### Self-invocation cũng làm bỏ qua cache/transaction advice

```java
@Service
class ExampleService {
    public OrderSummary outer(String tenantId, long id) {
        return this.cachedSummary(tenantId, id);
    }

    @Cacheable("orderSummary")
    public OrderSummary cachedSummary(String tenantId, long id) {
        return loadSummary(tenantId, id);
    }
}
```

Với Spring AOP proxy mode thông thường, lời gọi nội bộ `this.cachedSummary(...)` **không đi qua proxy**; do đó `@Cacheable` có thể không được áp dụng. Điều tương tự có thể xảy ra với `@Transactional` khi self-invocation.

Tách các trách nhiệm ra bean/service khác nhau, gọi qua proxy công khai, hoặc chọn mô hình weaving được triển khai có chủ đích. Đừng sửa bằng cách thêm annotation mà không xác minh đường gọi thật.

## 19. Quan hệ thay đổi làm version của parent chưa chắc đổi

Đây là vấn đề consistency quan trọng ngay cả khi đã cache DTO.

Giả sử cache `OrderSummary` chứa:

```text
orderId = 42
orderVersion = 8
customerName = "An"
lines = [{sku=desk, qty=1}, {sku=lamp, qty=2}]
```

Sau đó:

1. Một transaction đổi tên customer từ “An” thành “An Nguyễn”.
2. Một transaction khác sửa một `OrderLine.quantity`.
3. Không có transaction nào cập nhật trực tiếp row `purchase_order`/version theo hợp đồng hiện tại.
4. Cache key chỉ có `orderId` và metadata chỉ có `orderVersion=8`.
5. Cached DTO vẫn giữ tên/quantity cũ nhưng version 8 không đổi.

### Không mặc định @Version của parent bao trùm mọi child

Hibernate/JPA `@Version` của entity parent thường được cập nhật theo những thay đổi mà provider/mapping coi là thay đổi của entity đó. **Không được mặc nhiên khẳng định** mọi UPDATE độc lập lên child hoặc customer sẽ luôn tăng version của parent.

Nếu DTO gồm fields từ nhiều bảng, cần thiết kế một **aggregate generation/dependency version** bao quát mọi thay đổi có thể làm response khác:

| Dependency | Thay đổi cần invalidate |
| --- | --- |
| `purchase_order` | Status, total, owner, delete |
| `order_line` | Add/remove, quantity, price snapshot |
| `customer` | Name hiển thị nếu được phép cache |
| `product` | Nếu DTO hiển thị tên sản phẩm **hiện hành** thay vì tên tại thời điểm mua |
| Permission/tenant mapping | Revoke role/access, chuyển ownership |

Có thể chọn **snapshot at purchase** để loại bớt dependency: ví dụ line `productNameAtPurchase` được lưu ở OrderLine, không cần cập nhật khi Product catalog đổi. Đây là quyết định domain, không phải mẹo caching.

### Có thể cache theo composition/version?

Nếu dùng version tổng hợp, phải bảo đảm tính đơn điệu và cách cập nhật **trong transaction có thẩm quyền**. Ghép số version của từng bảng vào cache key làm invalidation chính xác nhưng có thể cần truy vấn nguồn để biết current versions, làm mất một phần lợi ích cache. Chọn theo SLO, write frequency và chi phí.

## 20. Nạp quan hệ ở các thời điểm khác nhau gây snapshot không đồng bộ

Một entity `Order` được cache lúc nguồn ở version 8; `lines` chưa initialize. Sau đó database có commit sửa lines. Nếu một request khác vẫn còn session phù hợp và initialize lines muộn:

```text
T0: Parent Order v8 được query/cache.
T1: Transaction khác COMMIT thay đổi child line.
T2: Lazy association được initialize từ database theo snapshot T2.
T3: DTO/JSON ghép parent từ T0 và lines từ T2.
```

Tập dữ liệu ghép có thể **không tương ứng với một snapshot nhất quán**; chính xác thấy bản nào còn phụ thuộc isolation, persistence context, transaction boundaries và nguồn replica. OSIV có thể làm tình huống khó dự đoán hơn khi quan hệ được tải sau service transaction.

Nếu API thực sự cần một aggregate nhất quán:

- Load các trường cần thiết trong một transaction có isolation/snapshot phù hợp với requirement.
- Dùng projection hoặc mapping DTO trong boundary ấy.
- Gắn aggregate/sourceVersion hoặc commit generation đáng tin.
- Không nạp association mới sau khi DTO đã được công bố.
- Khi cần current state có bảo đảm mạnh, đọc lại từ nguồn có thẩm quyền thay vì ghép cache hits ở nhiều thời điểm.

**DTO chỉ giúp đóng băng representation**, không tự chứng minh nó được dựng từ một consistent snapshot. Định nghĩa transaction read consistency phải đi kèm fetch plan.

## 21. Cache key và quyền truy cập khi entity có quan hệ người dùng

Một dữ liệu có thể phụ thuộc nhiều hơn `orderId`:

```text
tenantId = t9
orderId = 42
viewerRole = CUSTOMER
viewerUserId = u17
locale = vi
currency = VND
schemaVersion = 3
```

Nếu response chứa email khách hàng, địa chỉ giao hàng, discount hoặc thông tin nội bộ, **không được cache một bản DTO có tất cả trường rồi trả cho mọi người cùng key `order:42`**.

Các câu hỏi bắt buộc:

1. Tenant ID đến từ principal/authorization đáng tin hay chỉ là header tự gửi?
2. Người dùng có quyền đọc order tại thời điểm hiện tại không?
3. Vai trò CUSTOMER/ADMIN thấy cùng projection hay khác nhau?
4. Permission có thể bị revoke sau khi DTO đã cache không?
5. Một customer được chuyển tenant hoặc đổi owner sẽ ảnh hưởng những key nào?
6. Có field PII phải không được serialize sang Redis/shared cache hay không?

### Tách authorization khỏi dữ liệu có thể chia sẻ

Nếu cùng `OrderSummary` được cache theo tenant/order nhưng chỉ một số caller được đọc, **kiểm tra quyền phải diễn ra trước khi trả cache hit**, bằng nguồn/permission state có guarantee phù hợp. Đừng đặt authorization **chỉ trong body một method `@Cacheable`** vì cache advice có thể bỏ qua body khi hit.

Nếu projection khác theo role/user, dùng **cache namespace/key riêng** hoặc không shared-cache dữ liệu cá nhân hóa. Không dựa vào `@JsonIgnore` để bảo đảm một user không thấy dữ liệu của user khác.

### Hibernate filters/row-level security không tự áp dụng trên cache hit

Một query Hibernate có tenant filter hoặc database row-level security có thể lọc đúng khi **SQL được thực thi**. Nhưng khi Spring Cache hit, SQL và filter có thể **không chạy**; nếu key không bao gồm scope phù hợp, value bị tái sử dụng sai.

Khi vai trò/tenant thay đổi, xem xét version/generation permission hoặc bỏ cache trên đường dữ liệu cần quyền hiện hành; không dùng TTL dài như một biện pháp thay cho revoke có hiệu lực.

## 22. TTL và invalidation của snapshot quan hệ

Một `OrderSummary` có thể hợp lệ lúc được dựng nhưng stale khi:

- Order status/amount đổi.
- Thêm/xóa/sửa `OrderLine`.
- Customer đổi tên hoặc xóa theo chính sách dữ liệu.
- Product đổi tên, nếu DTO hiện tại tham chiếu tên catalog **động**.
- Permission/owner bị revoke hoặc chuyển sang user khác.

Cache-aside thường viết database rồi invalidate result cache **sau commit**. Tuy nhiên có hai cửa sổ:

1. **Commit → invalidation:** request có thể đọc cached result cũ.
2. **Loader cũ → put sau invalidation:** một reader bắt đầu trước commit có thể ghi lại snapshot cũ.

```mermaid
sequenceDiagram
    participant R as Reader R
    participant DB as Database
    participant W as Writer W
    participant C as Cache OrderSummary
    R->>C: GET key
    C-->>R: MISS
    R->>DB: Load Order+Lines version 8
    DB-->>R: DTO candidate v8
    Note over R: Pause trước khi put
    W->>DB: COMMIT child change / aggregate gen9
    W->>C: Evict hoặc nâng generation 9
    R->>C: Put candidate generation 8
    Note over C: Stale refill nếu không có guard
```

### Chặn stale refill

Các lựa chọn:

- **Version floor/tombstone:** nơi ghi cache lưu mốc thấp nhất được chấp nhận và từ chối candidate cũ.
- **Aggregate generation:** cập nhật generation trong transaction có thẩm quyền khi bất cứ dependency quan trọng nào đổi; dùng generation trong cache key hoặc guard.
- **CAS nguyên tử tại sink:** so candidate version/generation và current floor trong cùng thao tác. Với Redis Cluster, keys tham gia Lua multi-key operation cần cùng hash slot.
- **Read-your-writes:** client mang `minimumVersion` và từ chối cached snapshot dưới mốc, có fallback đọc nguồn đủ mới.
- **Hard deadline:** không trả snapshot đã quá thời hạn, kể cả Caffeine value vẫn còn trong RAM.

Một lệnh `DEL` làm payload mất đi và có thể khiến không còn version để so. Vì thế chỉ so candidate với **value hiện tại của cache** không đủ nếu invalidation đã xóa value; floor/generation phải được lưu độc lập và có vòng đời đủ tin cậy.

### Invalidation có cần outbox?

Nếu business cho phép eventual consistency và TTL sửa được failure, `@TransactionalEventListener(phase = AFTER_COMMIT)` có thể giúp định thời invalidation trong process. Nếu **không được mất ý định invalidation** khi process chết sau commit, cần transactional outbox/CDC bền với consumer idempotent/replay. Outbox vẫn không tạo transaction nguyên tử giữa SQL và Redis/Caffeine.

Nhiều JVM Caffeine L1 cần fan-out hoặc reconciliation; Redis DEL thành công ở instance A **không tự xóa** value trong Caffeine instance B.

## 23. Chống N+1 và cache stampede ở một màn hình danh sách

Một API trả 100 đơn hàng, mỗi đơn có 15 dòng; hãy xem số tác vụ trong các chiến lược **giả định**:

| Chiến lược | SQL/công việc có thể xảy ra | Bất lợi |
| --- | --- | --- |
| Load 100 orders + mỗi order tự tải lines | ~101 SELECT, chưa kể customer/product | N+1 và p99 xấu |
| Cache entity orders và để serializer duyệt lines | SQL lazy ở thời điểm bất định hoặc exception | Không kiểm soát fetch/serialize |
| Fetch join to-many trên page trực tiếp | Result rows nhân theo children; pagination khó đúng | Row explosion, memory và page semantics |
| Two-step IDs + child projection theo batch | Có thể chỉ vài SQL có giới hạn | Cần group/sort/order, giới hạn IN và snapshot |
| Cache DTO page đã dựng đúng | App hit có thể bỏ SQL/mapper | Key cardinality, dependency invalidation, stale guard |

Không có phương án nào miễn phí. Khi cache DTO page, một key hot hết hạn có thể kích hoạt hàng nghìn request cùng truy vấn. Bảo vệ:

1. Single-flight theo key **trong JVM**.
2. Bounded executor/queue và source semaphore để tránh hết database connections.
3. TTL jitter để nhiều hot keys không expire cùng lúc.
4. Có thể dùng Redis lease best-effort nếu các instance cùng load một key đắt, nhưng lease không tự chặn stale worker ghi sau TTL.
5. Chỉ phục vụ stale trong soft–hard TTL và đúng permission policy.
6. Khi nguồn lỗi, retry với backoff/jitter/budget; không cho mọi request thua lock lập tức bypass xuống DB.

`@Cacheable(sync = true)` có thể giúp đồng bộ tính toán cùng key **theo khả năng của Cache implementation**, nhưng không tự cung cấp global single-flight giữa các JVM, transaction isolation, sourceVersion guard hoặc quyền truy cập.

## 24. Quan sát hiệu năng: query count quan trọng hơn ấn tượng “cache hit”

| Metric hoặc dấu vết | Câu hỏi |
| --- | --- |
| `sql_statements_per_request` | Một request/hit thực tế chạy bao nhiêu SELECT, kể cả mapper/serializer? |
| `lazy_initialization_error_total` | Lỗi do association không còn session xảy ra ở đâu? |
| `orm_collection_fetch_count` | Đã nạp bao nhiêu collections qua lazy loading? |
| `orm_entity_fetch_count` | Tải entity do truy cập quan hệ nhiều không? |
| `db_query_latency_p95/p99` | N+1 hay query nặng đang chiếm thời gian? |
| `cache_valid_hit_ratio` | Hit có đáp ứng deadline/version/tenant không? |
| `cache_value_serialized_bytes` | Redis payload/JSON graph lớn bao nhiêu? |
| `cache_key_cardinality/eviction` | Có lưu quá nhiều query variants không? |
| `jvm_heap_used/gc_pause_p99` | Caffeine đang giữ nhiều graph/object hay không? |
| `redis_latency_p99/network_bytes` | Serialize/deserialize và network có đắt hơn query? |
| `source_generation_mismatch` | DTO thiếu version của dependency nào? |
| `stale_write_rejected_total` | Guard chặn bao nhiêu loader cũ? |
| `invalidation_commit_to_apply_lag` | Writer commit rồi bao lâu các L1/L2 hết trả bản cũ? |
| `api_latency_p95/p99/error_rate` | Người dùng thực sự chịu độ trễ/lỗi nào? |

### Công cụ đo trong Hibernate/Spring

- Hibernate Statistics có các counters về statement prepare, entity/collection fetch/load và cache, nếu được bật (`hibernate.generate_statistics`); kiểm tra version và overhead khi bật trên môi trường tải cao.
- Datasource proxy, JDBC instrumentation hoặc query monitoring có thể đếm SQL trên **toàn request**, bao gồm cả JSON serialization khi ORM còn session.
- `EXPLAIN (ANALYZE, BUFFERS)` ở PostgreSQL giúp chẩn đoán DB plan/page access nhưng không đo Spring cache hit hoặc JSON recursive traversal.
- Micrometer/Caffeine stats, Redis metrics, JVM GC/heap và trace theo request giúp xem caching thực sự giảm CPU/DB QPS hay đẩy chi phí sang network/serialization.

**Một test chỉ assert “repository.findById gọi một lần” không đủ.** Lazy load có thể xảy ra sau đó qua session mà repository method không được gọi lại.

### Test query count theo use case

```text
Given:
    100 orders, mỗi order có 15 lines
    Caffeine/Redis cache cold
When:
    GET /orders và serialize JSON hoàn chỉnh
Then:
    Không có LazyInitializationException
    SQL count theo budget đã đặt cho toàn request
    Serialized body chỉ chứa fields public được phép
    Memory/value bytes nằm trong giới hạn

When:
    GET cùng page lần hai với cache DTO valid hit
Then:
    Không thực thi SQL cho data retrieval của use case đó
    Không lazy-load thêm qua serialization
    Result có cùng schema/tenant/version hợp lệ
```

Số SQL “budget” phải được đặt sau khi xem kế hoạch fetch (ví dụ 2–5 truy vấn cho page nhỏ) và được kiểm chứng; không có một con số mặc định phù hợp mọi mapping.

## 25. Kiểm thử lỗi và cạnh tranh bắt buộc

| Scenario | Cách dựng | Điều kiện PASS |
| --- | --- | --- |
| **Detached lazy collection** | Load entity rồi đóng persistence context, truy cập lines | Test phơi bày lỗi entity design; DTO không phụ thuộc session |
| **Caffeine reference aliasing** | Hai caller đọc cùng key, caller A sửa object | Cached DTO immutable không bị thay đổi |
| **Redis serializer proxy** | Cache entity với lazy to-one/to-many | Nhận diện lỗi/extra SQL; cache DTO serialize/deserialze ổn định |
| **JSON recursion** | Order ↔ OrderLine hai chiều | Response không đệ quy, không lộ entity graph |
| **OSIV on/off** | Test cùng API với từng cấu hình | Query count/behavior có chủ đích, không phụ thuộc OSIV để che lỗi |
| **N+1** | 100 orders, 100 customers/line sets | SQL count không tăng tuyến tính không kiểm soát |
| **Batch fetch** | Bật batch size thích hợp | Query count và row count được đo; không giả zero SQL |
| **Two-step pagination** | To-many collection và page size 20 | Trả đúng 20 parent IDs, đúng sort và children |
| **EntityGraph to-many** | Dùng cùng pageable query | Không paginate sai/in-memory ngoài ý muốn |
| **Change child only** | UPDATE OrderLine không UPDATE Order | Cache dependency/generation vẫn invalidate |
| **Change customer** | Customer đổi displayName | DTO OrderSummary không giữ tên cũ quá hạn |
| **Read-fill race** | R đọc gen8, W commit gen9 rồi evict, R put muộn | Stale candidate bị từ chối |
| **Multi-instance L1** | A evict Redis, B giữ Caffeine | B không vi phạm requiredVersion/hard deadline |
| **Replica lag** | Primary gen9, read replica gen8 | Request cần gen9 không chấp nhận gen8 |
| **Tenant/role isolation** | Hai tenant cùng order ID, quyền khác nhau | Không dùng chung cache entry hoặc bỏ qua authorization |
| **Permission revoke** | Cache còn DTO, quyền đã thu hồi | Caller không được nhận dữ liệu bị cấm |
| **Cache outage** | Redis timeout/L1 cold | Bounded fallback, không stampede DB |
| **Schema rollout** | Phiên bản DTO/serializer cũ và mới cùng chạy | Không deserialize sai hoặc dùng field thiếu quyền |
| **Memory pressure** | Độ sâu/nhiều children tăng lớn | Value size/heap/GC trong ngân sách |

### Bẫy của transaction-bound integration test

Nếu Spring test method có `@Transactional` và framework rollback cuối test, một callback `@TransactionalEventListener(AFTER_COMMIT)` **không tự được gọi** trong test chưa commit. Muốn kiểm tra post-commit invalidation, hãy tạo commit thật ở service hoặc dùng cơ chế test transaction như `TestTransaction` theo cấu hình phù hợp.

Test bằng Spring context thật (proxy, transaction manager, cache provider, serializer), không chỉ mock `@Cacheable`. Với JPA, cần một database/test fixture phản ánh mapping và behavior thực tế; H2 hoặc mock không luôn tái hiện mọi SQL plan/locking/driver semantics của PostgreSQL/MySQL.

## 26. Bài tập thực hành: Order API có quan hệ LAZY và hai tầng cache

Một hệ thống thương mại chạy **8 instance Spring Boot**, mỗi instance Caffeine L1, Redis L2 dùng chung và PostgreSQL Order DB là nguồn chuẩn. Có các entity:

```text
PurchaseOrder
  id, tenantId, status, version, total
  customer: @ManyToOne(fetch=LAZY)
  lines: @OneToMany(fetch=LAZY)

OrderLine
  id, order, productId, quantity, priceAtPurchase

Customer
  id, tenantId, displayName, email
```

Service hiện tại:

```java
@Transactional(readOnly = true)
@Cacheable(cacheNames = "orderEntity", key = "#tenantId + ':' + #id")
public PurchaseOrder getOrder(String tenantId, long id) {
    return orderRepository.findByTenantIdAndId(tenantId, id)
        .orElseThrow();
}
```

Controller trả nguyên entity để Jackson serialize. Trên màn hình danh sách, service load 100 orders rồi gọi `getCustomer().getDisplayName()` và `getLines().size()` cho từng order.

**Diễn biến giả định:**

1. Request đầu tới instance A đọc order 42, customer/lines vẫn LAZY.
2. Transaction kết thúc trước khi controller serialize, OSIV bị tắt.
3. Một developer bật OSIV và thấy exception biến mất, nhưng SQL per request tăng mạnh.
4. Redis serializer không thể serialize một proxy chưa initialize hoặc phát SQL phụ.
5. Caffeine instance B giữ entity reference; một caller vô tình sửa `status` trên object cache.
6. Writer sửa một `OrderLine` rồi COMMIT nhưng `PurchaseOrder.version` không đổi theo mapping hiện tại.
7. Reader bắt đầu load gen8, writer commit gen9 rồi invalidate, reader put gen8 muộn.
8. Người dùng từ tenant t10 thử đọc cùng order ID; role permission cũng vừa bị revoke.

**Yêu cầu:**

1. Giải thích vì sao cache hit của `@Cacheable` không chứng minh entity đã tải customer/lines và không bảo đảm zero SQL.
2. Tái hiện `LazyInitializationException` khi session đóng và association chưa initialize.
3. So sánh bật OSIV với dựng DTO trong `@Transactional(readOnly=true)`; đo SQL ở mapper và serializer.
4. Ước lượng N+1 cho 100 orders nếu mỗi customer/lines cần một SELECT riêng; nêu các yếu tố làm con số khác.
5. Giải thích khác biệt giữa Caffeine object reference và Redis serialized value khi cache entity.
6. Vì sao `@Data` hoặc `toString()` duyệt lazy collection có thể làm hỏng hiệu năng và log?
7. Viết `OrderSummary` immutable chứa fields được phép, với list `OrderLineSummary` immutable, không giữ entity/proxy.
8. Dùng JPQL projection hoặc `@EntityGraph`/two-step fetch để chỉ tải các fields cần thiết.
9. Vì sao `JOIN FETCH` to-many kết hợp `Pageable` có thể sai/đắt? Thiết kế two-step parent IDs và child fetch.
10. Nếu Customer đổi tên hoặc OrderLine đổi quantity mà parent version không đổi, cần dependency version/invalidation thế nào?
11. Thiết kế chống stale refill từ gen8 sau gen9 và xử lý L1 ở 8 JVM sau Redis eviction.
12. Xác định vị trí kiểm tra tenant/authorization khi Spring Cache có thể trả hit mà không gọi service body.
13. Lập tests serializer, OSIV off, N+1, cache mutation, read-fill race, permission revoke và Redis outage.
14. Đề xuất metrics cho SQL count, entity/collection fetch, serialized bytes, heap/GC, cache hit, stale-write rejects và API p99.

**Gợi ý:** Nếu query danh sách ban đầu là 1 SQL và mỗi trong 100 orders kích hoạt 1 SELECT customer và 1 SELECT lines, tổng giả định là khoảng **201 SELECT**, chưa kể Product hoặc dữ liệu khác. Với DTO projection và fetch plan có giới hạn, SQL có thể giảm đáng kể và cache hit không cần session. Tuy nhiên quyền, TTL, child dependency và version vẫn phải được xử lý riêng.

## 27. Checklist trước khi đưa entity/query cache vào production

- [ ] Xác định entity đang managed hay detached, và association nào là LAZY chưa initialize.
- [ ] Không cache JPA entity có proxy/collection chưa tải như thể nó là DTO tự chứa.
- [ ] Biết `@ManyToOne` mặc định EAGER còn `@OneToMany` thường mặc định LAZY; không giả mọi association giống nhau.
- [ ] Cache hit của Spring method được đo cùng **SQL count toàn request**, gồm mapper/serializer.
- [ ] Không bật OSIV/lazy_load_no_trans chỉ để che lifecycle lỗi mà không đo N+1.
- [ ] JSON response/Redis value không serialize toàn bộ entity graph hoặc field nhạy cảm.
- [ ] Không dùng mutable JPA entity làm value/reference chia sẻ giữa threads trong Caffeine.
- [ ] Cache value ưu tiên DTO immutable có schema, sourceVersion/generation và deadline rõ.
- [ ] Entity `equals/hashCode/toString` không đụng lazy collections hoặc làm rò PII.
- [ ] Phân biệt JPA L1, Hibernate L2, Hibernate query cache và Spring Cache, không gộp hit ratio.
- [ ] Fetch plan chủ động bằng projection, to-one join/`@EntityGraph` hoặc batch phù hợp.
- [ ] Không collection fetch join với pageable một cách không kiểm soát; row/cardinality được đo.
- [ ] To-many graph có giới hạn số children/value bytes/heap và yêu cầu API cụ thể.
- [ ] Tenant/role/permission không bị bỏ qua khi `@Cacheable` trả hit, key không collision.
- [ ] Query gồm nhiều bảng có dependency invalidation khi parent **hoặc child** thay đổi.
- [ ] Không mặc định `@Version` parent tăng cho mọi sửa child/customer.
- [ ] SourceVersion/generation/CAS chặn stale refill sau commit; metadata không mất cùng `DEL payload`.
- [ ] Caffeine nhiều instance có fan-out/TTL/reconciliation, không chỉ Redis eviction ở writer.
- [ ] Cache hit không kéo dài hard deadline của bản lấy từ tầng dưới.
- [ ] Có single-flight, bounded concurrency, timeout và retry/backoff khi hot key miss.
- [ ] Integration test với Spring proxies, JPA provider thật, serializer và database phù hợp.
- [ ] Có tests rollback/commit, OSIV off, stale race, multi-tenant, permission revoke và Redis failover.
- [ ] Dashboard đo SQL per request, lazy load/exception, N+1, serialized size, origin QPS, p99, heap và staleness.

## Kết luận

**Một JPA entity có quan hệ tải lười không phải một cache value tự chứa.** Nó có thể giữ proxy và persistent collection phụ thuộc persistence context, gây `LazyInitializationException` sau khi detached, N+1 hoặc JSON serialization ngoài ý muốn; trong Caffeine, shared entity reference còn có thể bị mutate mà không có database commit. Hibernate first-level/second-level/query cache có những semantics riêng và không đồng nghĩa cache nguyên object graph qua Spring Cache/Redis. Cách tiếp cận bền vững hơn là **đọc đúng dữ liệu trong transaction và fetch plan rõ ràng, dựng DTO bất biến, rồi chỉ cache snapshot có scope/quyền/version/TTL xác định**. Cùng lúc cần xử lý invalidation khi quan hệ cha–con thay đổi, stale refill, L1 nhiều JVM, stampede và độ mới ở nơi nhận ghi. Chỉ đánh giá tối ưu thành công khi số SQL toàn request, payload, bộ nhớ, độ trễ và tính đúng của kết quả đều được kiểm chứng.
