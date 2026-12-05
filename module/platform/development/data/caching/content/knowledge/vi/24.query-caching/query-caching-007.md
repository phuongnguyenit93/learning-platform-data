# Cache cấp một của ORM và phạm vi ngữ cảnh lưu trữ

> **Chương:** Cache truy vấn  
> **Module:** `DATA_CACHING`

## 1. Vì sao hai lần gọi `findById` không nhất thiết tạo hai câu SQL?

Một ứng dụng Spring Boot dùng Spring Data JPA và Hibernate có service:

```java
@Service
public class ProductService {
    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public ProductSummary readTwice(String id) {
        Product a = repository.findById(id).orElseThrow();
        Product b = repository.findById(id).orElseThrow();
        return new ProductSummary(a.getId(), a.getName(), a == b);
    }
}
```

Trong một **persistence context** thông thường, lần đầu đọc một `Product` chưa được quản lý có thể thực hiện SQL `SELECT`; lần hai tìm lại **cùng entity class và primary key** có thể lấy ngay entity đang được quản lý. Biểu thức `a == b` thường là `true` vì JPA/Hibernate duy trì **identity của entity** bên trong cùng persistence context.

Điều này **không** có nghĩa:

- Hibernate đã bật “query cache” cho mọi câu SQL.
- Lần tìm ở request kế tiếp sẽ tự hit cache này.
- Mọi JPQL/SQL query đọc cùng bảng sẽ không chạy lại.
- Entity trong memory luôn là phiên bản mới nhất của database.
- Cache cấp một chia sẻ dữ liệu giữa các JVM hoặc thay thế Redis/Caffeine.

**Cache cấp một của ORM** (*first-level cache, L1*) chủ yếu là **identity map và tập entity được quản lý trong một persistence context**, phục vụ cơ chế **unit of work**, dirty checking và quan hệ giữa các entity. Nó là một phần của hành vi vận hành JPA/Hibernate chứ không phải một vùng cache tùy chọn có TTL.

Trong module **DATA_CACHING**, mục tiêu của cache là giảm độ trễ và tải nguồn mà vẫn giữ tính đúng đắn, độ mới và ngân sách dung lượng. Bài này đặt ORM L1 đúng vị trí giữa **cache truy vấn**, **Spring Cache**, **Caffeine**, **Redis**, cùng các vấn đề TTL, invalidation, concurrency và quan sát thực tế.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Mô tả quan hệ giữa `EntityManager`, Hibernate `Session`, persistence context và first-level cache.
2. Giải thích identity map theo **entity type + identifier**, trạng thái managed/detached và vòng đời.
3. Phân biệt `EntityManager.find` với JPQL, native SQL, projection và query-result cache.
4. Xác định khi nào `@Transactional` tạo/chia sẻ một persistence context; nhận diện ảnh hưởng của **Open Session in View**.
5. Giải thích dirty checking, flush, commit, clear, detach, refresh và rủi ro bulk DML.
6. Nhận diện giới hạn bộ nhớ, lazy loading, thread safety và lỗi khi truyền entity qua async boundary.
7. So sánh L1 với Hibernate L2, Hibernate query cache và Spring Cache trên Caffeine/Redis.
8. Viết test chứng minh identity, số câu SQL và stale state; xây checklist vận hành.

## 2. Bốn khái niệm cần phân biệt

| Khái niệm | Vai trò chính | Phạm vi mặc định đáng nhớ |
| --- | --- | --- |
| JPA `EntityManager` | API quản lý entity, thực thi query, flush, detach/refresh | Một persistence context được gắn với EntityManager thực tế |
| Hibernate `Session` | API native Hibernate tương ứng, quản lý unit of work | Session/persistence context của Hibernate |
| **Persistence context / ORM L1** | Identity map, managed entities, state/snapshots để theo dõi thay đổi | **Một context**, không phải toàn ứng dụng |
| Transaction database | Ranh giới commit/rollback và isolation của dữ liệu | Theo DB transaction; **không đồng nhất tuyệt đối** với persistence context |

Một Spring application có thể dùng nhiều EntityManagers theo những thời điểm, transactions hoặc persistence units khác nhau. Chúng không chia sẻ L1 với nhau chỉ vì cùng kết nối đến một database.

```mermaid
flowchart TB
    REQ[Request / service invocation] --> TX[Spring transaction boundary]
    TX --> EM[EntityManager / Hibernate Session]
    EM --> PC[Persistence context - L1 identity map]
    PC -->|Entity chưa được quản lý| SQL[(Database)]
    PC -->|Entity đã managed| RET[Trả Java object hiện có]
    EM --> Q[JPQL / Criteria / native query]
    Q --> SQL
    SQL -->|Hydrate entity| PC
```

**Lưu ý:** sơ đồ mô tả cấu hình transaction-scoped thường gặp. Với extended persistence context hoặc Open Session in View (OSIV), vòng đời context có thể **dài hơn ranh giới của một transaction**.

### 2.1. Identity map khác cache kết quả truy vấn

Một identity map trả lời câu hỏi:

> Trong context này, có object được quản lý tương ứng với entity `Product` có ID `P42` chưa?

Một **query-result cache** lại trả lời:

> Tập kết quả cho câu truy vấn với tham số/sort/pagination cụ thể đã từng được tính chưa và hiện còn hợp lệ không?

Hai thứ không giống nhau. L1 không mặc nhiên nhớ “truy vấn tìm sản phẩm thuộc category C có 120 kết quả”, dù nhiều entities trả về đã có trong context.

### 2.2. ORM L1 được bật như một đặc tính cơ bản

Trong JPA/Hibernate, persistence context giữ entity managed và duy trì identity. Không cấu hình `@Cacheable` của Spring hay Caffeine để có đặc tính này. Một entity được quản lý có thể tồn tại trong context cho đến khi context đóng, entity bị `detach`/`clear`, hoặc lifecycle khác tác động.

**Không có TTL/maximumSize kiểu Caffeine để áp trực tiếp cho toàn bộ JPA L1 mặc định.** Với công việc dài, cần tự quản lý scope và bộ nhớ.

## 3. Persistence context lưu những gì?

Về mặt khái niệm, một context có các thông tin:

```text
Entity identity:
  (Product.class, "P42") → Java Product object #A
  (Product.class, "P43") → Java Product object #B

Đồng thời ORM có thể quản lý:
  - Trạng thái entity/proxy và trạng thái dirty
  - Snapshot phục vụ dirty checking (tùy mapping/mode)
  - Collection wrappers và quan hệ được quản lý
  - Hàng đợi insert/update/delete cần flush
  - Metadata phục vụ cascade, version, lifecycle
```

Đó là **mô hình tư duy**, không phải mô tả cấu trúc Map nội bộ hoặc cam kết footprint của mọi phiên bản Hibernate.

### 3.1. Identity theo khóa chính, không theo mọi điều kiện lọc

Trong một persistence context:

```java
Product first = entityManager.find(Product.class, "P42");
Product second = entityManager.find(Product.class, "P42");

assert first == second;
```

Kết quả phản ánh cùng entity identity. Nhưng nếu bạn tìm theo tên:

```java
List<Product> rows = entityManager
    .createQuery(
        "select p from Product p where p.name = :name",
        Product.class)
    .setParameter("name", "Bàn học")
    .getResultList();
```

ORM thường vẫn phải **thực hiện query để biết IDs nào phù hợp điều kiện name**, dù `Product P42` đang managed. Nếu hàng kết quả bao gồm `P42`, Hibernate có thể dùng lại object #A đã managed khi hydrate rows.

### 3.2. Điều gì được tính là cùng identity?

Đối với entity identity thông thường, cần xem:

- **Entity type/hierarchy** trong mapping JPA;
- **Primary key** đã được ánh xạ;
- **persistence context** thực sự đang dùng.

Hai entity khác class nhưng đều có string ID `"P42"` không mặc định cùng identity. Cùng Java class và ID nhưng ở hai persistence contexts có thể là **hai object khác nhau** với giá trị/version khác nhau.

Với multi-tenant Hibernate và phân vùng DB, tenant/persistence unit cũng là phần của routing/cách định danh ở hệ thống. Đừng lấy identity map trong một tenant làm bằng chứng được phép xem dữ liệu tenant khác.

## 4. Vòng đời entity: transient, managed, detached, removed

Các trạng thái thường gặp:

| Trạng thái | Ví dụ | Hành vi liên quan L1 |
| --- | --- | --- |
| New/transient | `new Product(...)` | Chưa thuộc persistence context |
| Managed | Sau `persist`, `find`, hoặc query entity | Theo dõi identity và thay đổi |
| Detached | Sau `detach`/`clear`/context close | Object còn trong memory nhưng không còn được context theo dõi |
| Removed | `remove(managedEntity)` | Entity được đánh dấu để xóa theo lifecycle/flush |

```mermaid
flowchart LR
    NEW[Transient] -->|persist| MAN[Managed]
    DB[Database entity] -->|find/query| MAN
    MAN -->|detach/clear/close| DET[Detached]
    DET -->|merge, trả về managed copy| MAN
    MAN -->|remove| REM[Removed]
    MAN -->|flush| SQL[SQL write có thể xảy ra]
    SQL -->|commit| COMMIT[DB transaction committed]
```

**`flush` không đồng nghĩa `commit`.** Flush đồng bộ các thay đổi đang chờ xuống SQL trong transaction; commit mới hoàn tất giao dịch theo DB. Một rollback sau flush có thể hủy kết quả SQL của transaction.

### 4.1. Entity managed không phải bản sao immutable

```java
Product p = entityManager.find(Product.class, "P42");
p.setName("Bàn học mới");

Product again = entityManager.find(Product.class, "P42");
assert "Bàn học mới".equals(again.getName());
```

Lần `find` sau có thể trả object managed vừa bị sửa **trước khi SQL UPDATE được gửi hoặc transaction commit**. Đó là tính nhất quán **trong unit of work**, không phải bằng chứng rằng một request khác đã nhìn thấy giá trị mới trong DB.

### 4.2. Không tùy ý dùng entity detached như nguồn mới nhất

Sau khi context đóng, object `p` có thể còn giá trị v7 trong Java heap. Nó không tự được cập nhật khi transaction khác ghi v8. `detach` không có nghĩa “bản sao giờ luôn đúng”; nó chỉ bỏ cơ chế quản lý của context đó.

Nếu cần DTO trả ra khỏi service boundary, nên **chủ động map managed entity sang immutable DTO** khi còn trong context và đã nạp đủ dữ liệu cần thiết.

## 5. `find` theo ID: trường hợp tiêu biểu của ORM L1 hit

Một lần đọc theo ID trong context:

```mermaid
sequenceDiagram
    participant S as Service
    participant EM as EntityManager
    participant L1 as Persistence context L1
    participant DB as Database
    S->>EM: find(Product, P42)
    EM->>L1: Có entity P42 managed?
    L1-->>EM: Không
    EM->>DB: SELECT Product P42 (khi cần)
    DB-->>EM: Row P42 v7
    EM->>L1: Đưa Product P42 vào managed state
    EM-->>S: Product object #A
    S->>EM: find(Product, P42) lần hai
    EM->>L1: Có entity P42 managed?
    L1-->>EM: Có #A
    EM-->>S: Trả lại #A; không cần SELECT P42 lần hai
```

Đây là đường đi điển hình cho entity chưa managed lúc đầu, với provider không bị buộc refresh/lock/retrieve từ nguồn theo cơ chế khác. Không khẳng định rằng *mọi* `find` đầu tiên đều phát một `SELECT` (entity đã managed, đã `persist`, proxy, L2 cache, flush/lock behavior, v.v.).

### 5.1. Hibernate `Session.get` và `getReference`

Hibernate `Session.get(Product.class, id)`/JPA `EntityManager.find` thường dùng pattern managed identity lookup. `EntityManager.getReference` có thể trả proxy/reference **chưa cần truy vấn SQL ngay**, nhưng khi truy cập state chưa được nạp có thể phát SQL hoặc lỗi nếu entity không tồn tại.

Không đo khả năng “cache hit” chỉ bằng số lần object được trả mà bỏ qua **lazy initialization** sau đó.

### 5.2. Một lần `find` có thể vẫn phát thêm SQL

Nếu mapping có quan hệ lazy:

```java
Product p = entityManager.find(Product.class, "P42");
String categoryName = p.getCategory().getName();
```

`find` có thể nạp product, còn `getCategory().getName()` có thể phát **SQL riêng** nếu category chưa loaded. Như vậy:

```text
find Product by ID:    1 SELECT
truy cập lazy Category: thêm 1 SELECT (tùy mapping/context)
```

ORM L1 tránh một số lần tải lại **cùng entity identity**, không loại bỏ N+1 queries do quan hệ và cách truy vấn. Nếu cần nhiều quan hệ, thiết kế fetch plan, join fetch, entity graphs hoặc projections phù hợp.

## 6. JPQL/Criteria lặp lại không phải auto query cache hit

Ví dụ:

```java
String jpql = """
    select p
    from Product p
    where p.category.code = :categoryCode
    order by p.id
    """;

List<Product> first = entityManager
    .createQuery(jpql, Product.class)
    .setParameter("categoryCode", "DESK")
    .getResultList();

List<Product> second = entityManager
    .createQuery(jpql, Product.class)
    .setParameter("categoryCode", "DESK")
    .getResultList();
```

Nếu **không bật query-result cache riêng**, hai lần JPQL có thể phát **hai lượt truy vấn SQL** để xác định tập rows. Những entities được trả ra nếu đã managed thường được tái dùng theo identity map, nhưng **tập ID/thứ tự kết quả không được L1 ghi nhớ như một query cache**.

### 6.1. Bảng đối chiếu thao tác

| Thao tác | L1 giúp gì? | Có chắc tránh được SQL? |
| --- | --- | --- |
| `find(Product, "P42")` hai lần cùng context | Trả cùng managed instance | Lần hai thường tránh SELECT cho cùng ID |
| `find` ở hai contexts khác nhau | Không có managed instance chung | Không; trừ khi có L2/provider khác |
| JPQL `where p.name like ...` lặp | Tái dùng entity objects khi hydrate | Không; query xác định rows có thể chạy lại |
| `count(p)`/aggregate query | Không có entity instances để reuse như find | Không |
| DTO constructor projection | Kết quả DTO không là managed entity | Không |
| Native SQL trả scalar | Không có entity state managed tương ứng | Không |
| `refresh(p)` | Đồng bộ lại entity managed từ nguồn | Chủ động truy vấn/tải lại theo provider |
| Lazy association access | Reuse entity liên quan nếu đã managed | Có thể vẫn có SQL để biết/tải association |

### 6.2. Tại sao không trả kết quả JPQL từ L1?

Giả sử context đã chứa P42 và P43 nhưng query cần:

```sql
SELECT *
FROM product
WHERE category_code = 'DESK'
ORDER BY price ASC
LIMIT 20
```

L1 **không biết** DB vừa thêm P44, thay price của P43 hoặc có 10.000 rows chưa nạp. Nó không có chỉ mục đầy đủ theo `category_code` và thứ tự `price` để tái dựng tập kết quả. ORM cần query DB, hoặc một **query cache chuyên biệt** được cấu hình và invalidation theo quy tắc.

### 6.3. Projection không mặc nhiên là managed entity

```java
record ProductRow(String id, String name) {}

List<ProductRow> summaries = entityManager
    .createQuery(
        "select new pkg.ProductRow(p.id, p.name) from Product p",
        ProductRow.class)
    .getResultList();
```

`pkg.ProductRow` là tên lớp đầy đủ **minh họa**; thay bằng package thực trong Java code. Các objects `ProductRow` tạo từ constructor projection không có identity map managed giống `Product`; lặp query không có quyền giả định được phục vụ từ ORM L1.

## 7. Spring `@Transactional` quyết định gì?

Một cách cấu hình rõ phạm vi là đặt transaction ở **service method**:

```java
@Service
public class ProductReadService {
    private final EntityManager entityManager;

    public ProductReadService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional(readOnly = true)
    public ProductView get(String id) {
        Product p = entityManager.find(Product.class, id);
        if (p == null) {
            return null;
        }
        return new ProductView(p.getId(), p.getName());
    }
}
```

`Product`, `ProductView` là các lớp ứng dụng. Với transaction-scoped persistence context thông thường, Spring/JPA cung cấp một context liên quan tới transaction hiện hành trong lúc method chạy.

### 7.1. Hai lần `find` trong một invocation

```text
Controller → service.readTwice()
                 @Transactional begins
                 ├─ find P42 → managed instance #A
                 ├─ find P42 → same #A
                 └─ return DTO
                 transaction ends, context scoped lifecycle ends
```

Đây là ví dụ dễ tái hiện L1.

### 7.2. Hai requests không tự chia sẻ L1

```text
Request A → @Transactional service.get(P42) → context A → entity #A
Request B → @Transactional service.get(P42) → context B → entity #B
```

Hai Java objects có thể có cùng primary key nhưng **không phải cùng reference** và có thể quan sát các phiên bản khác nhau do timing/isolation. L1 không phải cache phân tán và không tự tránh DB query của request B.

### 7.3. Gọi qua proxy Spring mới kích hoạt transaction advice

Với Spring proxy mode thông thường:

```java
@Service
class ExampleService {
    public ProductView outer(String id) {
        return inner(id); // self-invocation thường không đi qua proxy
    }

    @Transactional
    public ProductView inner(String id) {
        // Không thể mặc định transaction được tạo khi outer gọi trực tiếp.
        return load(id);
    }
}
```

Nếu `outer` gọi `inner` cùng bean qua `this`, `@Transactional` có thể **không được áp dụng** theo cách mong muốn; persistence context/lifecycle sẽ khác dự kiến. Tách transactional boundary sang bean được gọi qua proxy, hoặc dùng cấu hình rõ ràng và kiểm thử thay vì nhìn annotation rồi suy ra.

### 7.4. `readOnly = true` không phải khóa cấm mọi update

`@Transactional(readOnly=true)` là **hint/optimization** cho transaction manager/provider; một số cấu hình Hibernate điều chỉnh flush/dirty checking khi read-only. Nó **không là cơ chế phân quyền** và không bảo đảm database tuyệt đối từ chối SQL writes.

Nếu nghiệp vụ cần ngăn ghi, dùng DB permissions/transaction policy đúng thực tế. Đừng thay đổi entity managed trong một read-only service và dựa vào hành vi flush provider không được kiểm chứng.

## 8. Open Session in View: scope có thể dài hơn một transaction

**Open Session in View (OSIV)**, trong môi trường Spring/JPA thường được gọi *Open EntityManager in View*, giữ một EntityManager/persistence context liên quan tới request web trong một phạm vi dài hơn method service transaction thông thường.

Một đường đi có thể trông như sau:

```text
HTTP request begins
  ├─ Open EntityManager in View binds context
  ├─ Controller → @Transactional service
  │    ├─ find Product P42 → managed in current context
  │    └─ transaction commits/ends
  ├─ JSON serialization / rendering
  │    └─ lazy category access có thể truy vấn DB ngoài service tx
  └─ HTTP request ends; context closes
```

**OSIV không tự mở một database transaction bao trùm cả HTTP request.** Nó kéo dài khả năng truy cập một persistence context qua những đoạn khác nhau của request, với các hệ quả về lazy loading và consistency.

### 8.1. Cấu hình Spring Boot

Với Spring Boot web/JPA, nên **chủ động quyết định** có sử dụng OSIV hay không, thay vì dựa vào giá trị mặc định của một phiên bản cụ thể:

```yaml
spring:
  jpa:
    open-in-view: false
```

Tắt OSIV giúp ranh giới persistence context rõ hơn trong nhiều ứng dụng API; khi controller trả DTO đã được materialize trong service, sẽ ít tình huống serializer lén tải lazy association.

Tuy nhiên **tắt OSIV không tự sửa toàn bộ N+1**: nếu service truy cập quan hệ lazy của 100 products bên trong transaction, vẫn có thể tạo nhiều SQL. Cần fetch plan/projection phù hợp.

### 8.2. Khi OSIV bật, hai service calls cùng request có thể chia sẻ gì?

Với cấu hình thông thường, OSIV có thể giữ EntityManager được bind xuyên các giai đoạn request. Vì vậy hai method lần lượt trong cùng request **có thể nhìn thấy cùng managed entity**, ngay cả khi mỗi method có transaction boundary riêng.

**Không đồng nhất** “một HTTP request”, “một DB transaction” và “một persistence context” thành một khái niệm. Transaction propagation, transaction manager, OSIV và persistence unit quyết định lifecycle thực. Muốn chắc, kiểm tra trong integration test theo cấu hình thật.

### 8.3. Tại sao OSIV gây khó cho việc đo cache?

Một API có thể:

- không phát SQL ở lần `findById` thứ hai vì context đã có entity;
- phát SQL trễ trong JSON serializer khi truy cập lazy field;
- trả một entity managed nhưng state đã stale so với DB commit từ request khác;
- giữ nhiều objects đến hết web request, làm tăng memory/connection pressure.

Nếu chỉ đếm SQL trong service method mà bỏ qua serialization, bạn có thể báo cáo sai số lượng truy vấn thực của request.

### 8.4. OSIV và lỗi `LazyInitializationException`

Khi OSIV tắt và persistence context đã đóng:

```java
Product p = service.loadProduct(); // Entity đã detached khi ra khỏi tx
String name = p.getCategory().getName(); // Có thể lỗi lazy init
```

Nếu `category` chưa initialized, truy cập lazy association trên entity detached có thể ném `LazyInitializationException` (Hibernate). Không nên chữa lỗi này bằng cách bật OSIV toàn hệ thống mà không đánh giá trade-off; thường tốt hơn là:

- thiết kế DTO đủ fields;
- dùng `JOIN FETCH`/`@EntityGraph` đúng nhu cầu;
- map DTO khi transaction còn mở;
- kiểm soát N+1 và query count bằng test.

## 9. Transaction propagation và extended persistence context

### 9.1. `REQUIRED` thường dùng context hiện có

Khi một method `@Transactional(propagation=REQUIRED)` được gọi **qua proxy** từ method khác có transaction hiện hành và cùng transaction manager/persistence unit, nó thường tham gia cùng transaction và persistence context.

```text
serviceA.tx() @Transactional(REQUIRED)
  ├─ repository.find(P42) → #A
  └─ serviceB.tx() @Transactional(REQUIRED)
       └─ repository.find(P42) → có thể nhận #A
```

Đây là cách tránh query trùng khi các domain operations hợp lệ cần cùng unit of work. Nhưng chia transaction quá lớn có thể kéo dài lock/heap.

### 9.2. `REQUIRES_NEW` không tự chia L1 với transaction ngoài

Trong mô hình transaction-scoped JPA bình thường:

```text
Outer tx / context A → Product P42 object #A
  suspend outer tx
  Inner REQUIRES_NEW / context B → Product P42 object #B
  inner tx commits/ends
Outer resumes → vẫn có #A (có thể stale)
```

Không trông chờ entity #A tự đổi state khi transaction B ghi DB. Tùy OSIV/extended context hoặc cách cấu hình transaction, lifecycle có thể có nuance; test boundary mà ứng dụng dùng thay vì giả định.

### 9.3. Extended persistence context

JPA có **extended persistence context**, có thể tồn tại qua nhiều transaction và được dùng trong những mô hình stateful phù hợp. Khi đó entity objects sống lâu hơn, cần quản lý stale state, memory và thread safety nghiêm ngặt.

**Đừng vô tình xây “cache toàn ứng dụng” bằng một EntityManager singleton sống mãi.** `EntityManager` không được thiết kế để chia sẻ tùy tiện giữa các threads, và extended persistence context không phải thay thế Redis hay Caffeine.

## 10. Dirty checking: L1 cũng là bộ nhớ làm việc của transaction

Ví dụ:

```java
@Transactional
public void rename(String id, String newName) {
    Product product = entityManager.find(Product.class, id);
    product.setName(newName);
    // Không gọi entityManager.persist(product) lần nữa.
}
```

Khi `product` managed, Hibernate có thể phát hiện thay đổi (*dirty checking*) và tạo `UPDATE` vào lúc flush/commit theo mapping và flush policy.

```mermaid
sequenceDiagram
    participant S as Service
    participant PC as Persistence context
    participant DB as Database
    S->>PC: find P42 → managed v7
    S->>PC: setName("Tên mới")
    Note over PC: Object trong context đã đổi
    S->>PC: flush / commit boundary
    PC->>DB: UPDATE product SET name=...
    DB-->>PC: SQL executed
    S->>DB: COMMIT
```

### 10.1. `flush` khác `commit`

| Tác vụ | Tác động |
| --- | --- |
| `product.setName(...)` | Thay Java managed state ngay |
| `entityManager.flush()` | Yêu cầu đồng bộ pending changes thành SQL trong transaction |
| Transaction `commit` | Hoàn tất DB transaction, nếu thành công |
| Transaction `rollback` | DB hủy các writes của transaction theo semantics DB |
| `entityManager.clear()` | Detach tất cả managed entities trong context |

**Flush có thể xảy ra trước commit**, ví dụ trước một số JPQL queries khi flush mode `AUTO` và ORM cần đồng bộ trạng thái để query có kết quả nhất quán. Ngược lại, gọi `flush` không chứng minh DB commit đã xong.

### 10.2. Query có thể kích hoạt flush trước khi thực hiện

```java
@Transactional
public List<Product> changeThenQuery(String id) {
    Product p = entityManager.find(Product.class, id);
    p.setName("Bàn mới");

    return entityManager.createQuery(
        "select p from Product p where p.name = :name",
        Product.class)
        .setParameter("name", "Bàn mới")
        .getResultList();
}
```

Với flush mode `AUTO`, Hibernate/JPA có thể flush `UPDATE` trước query nếu cần. Vì vậy log SQL có thể cho thấy **UPDATE rồi SELECT** ngay trong method chưa commit. Đừng quy UPDATE xuất hiện sớm là “cache L1 bị hỏng” hay “database đã commit”.

### 10.3. Thay đổi trong memory không luôn đồng nhất với query DB

Trong persistence context, `find(P42)` có thể trả object đã sửa. Nhưng một JPQL/native query tính aggregate/count có thể dùng dữ liệu ở database theo isolation/flush mode, không đơn giản lấy mọi dirty fields từ Java objects để tự tính.

Luôn xác minh cách ORM flush trước query, mapping và DB isolation, nhất là khi một workflow vừa cập nhật vừa đọc tổng hợp.

## 11. Bulk JPQL update/delete có thể làm L1 bị stale

Đây là tình huống dễ tạo bug nhất.

```java
@Transactional
public void bulkChangePrice(String id, BigDecimal newPrice) {
    Product product = entityManager.find(Product.class, id); // v7

    entityManager.createQuery(
        "update Product p set p.price = :price where p.id = :id")
        .setParameter("price", newPrice)
        .setParameter("id", id)
        .executeUpdate();

    Product again = entityManager.find(Product.class, id);
    // again có thể vẫn là chính product với price cũ.
}
```

JPQL bulk DML hoạt động trực tiếp với DB rows và **không tự đồng bộ các managed objects đang có trong persistence context**. Kết quả có thể:

```text
Database row P42: price=250000
Managed Product #A: price=200000
find(Product, P42): trả #A với 200000
```

Đây không phải cache kết quả truy vấn bị stale; đó là **identity map L1 đang giữ entity state cũ sau bulk write**.

### 11.1. Vì sao lỗi nguy hiểm hơn khi có `@Version`?

JPA entity update thông thường có thể dùng `@Version` để phát hiện ghi đè lạc hậu. Nhưng **bulk JPQL update** không mặc định thực hiện đầy đủ entity lifecycle/optimistic locking/version increment theo cách load-and-change-managed-entity.

Nếu bulk DML có vai trò cập nhật source của entity dùng version, cần thiết kế **version bump/condition** có chủ đích, hoặc tránh bulk DML ở workflow yêu cầu optimistic locking theo entity. Không giả định mọi hook `@PreUpdate` và invalidation đều được gọi cho bulk query.

### 11.2. Hướng xử lý

1. **Ưu tiên thay entity managed** khi số bản ghi nhỏ và cần unit-of-work/optimistic locking.
2. Với bulk DML có chủ đích, **flush pending changes trước** nếu chúng cần được giữ rồi **clear/refresh** để loại stale state.
3. Không tiếp tục sử dụng các Java object references đã detached như thể chúng tự mới lên.
4. Xử lý L2, Spring Cache, Caffeine, Redis và các query-result caches ngoài L1.
5. Kiểm thử conflict giữa bulk write và request/transaction khác.

### 11.3. `@Modifying(clearAutomatically = true)`

Trong Spring Data JPA:

```java
public interface ProductRepository extends JpaRepository<Product, String> {
    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query("""
        update Product p
           set p.price = :price
         where p.id = :id
        """)
    int updatePriceById(
        @Param("id") String id,
        @Param("price") BigDecimal newPrice
    );
}
```

Ví dụ này cần các imports `JpaRepository`, `Modifying`, `Query`, `Param`, `BigDecimal` theo Spring Data JPA. Repository method cần được gọi trong transaction ghi thích hợp.

- `flushAutomatically = true` yêu cầu flush trước khi chạy modifying query.
- `clearAutomatically = true` clear persistence context sau query.
- **Clear sẽ detach tất cả managed entities**, không chỉ P42.
- Các references đang được giữ vẫn là Java objects cũ; gọi getter trên chúng **không** tự đọc DB mới.
- Bulk operation vẫn cần đánh giá versioning, entity callbacks và invalidation ở các cache tầng khác.

Không dùng `clearAutomatically=true` thiếu suy nghĩ trong transaction có nhiều pending changes khác: nếu clear xảy ra khi changes chưa được flush, các thay đổi đó có thể bị mất khỏi unit of work. Cấu hình `flushAutomatically` giúp giảm một loại rủi ro nhưng không thay phân tích transaction/business rules.

## 12. `clear`, `detach`, `refresh`: ba hành vi khác nhau

| API | Phạm vi | Mục đích | Rủi ro |
| --- | --- | --- | --- |
| `entityManager.clear()` | **Mọi** managed entities trong context | Giải phóng/đặt lại state để load mới | Pending changes chưa flush có thể mất |
| `entityManager.detach(entity)` | Một entity được chỉ định (cùng các cascade rules liên quan) | Ngừng quản lý entity đó | Java object cũ vẫn tồn tại/stale |
| `entityManager.refresh(entity)` | Entity managed được chỉ định | Tải lại state từ nguồn theo provider/isolation | Có thể ghi đè thay đổi chưa flush, gây SQL |
| `entityManager.flush()` | Pending changes trong context | Đồng bộ SQL trước commit | Không giải phóng toàn bộ managed references |

### 12.1. `clear` sau query

```java
Product first = entityManager.find(Product.class, "P42");
entityManager.clear();
Product second = entityManager.find(Product.class, "P42");

assert first != second;
```

Đây là kết quả thường gặp nếu second load tạo entity instance mới khi first đã detached. Không dùng identity equality `==` để kiểm tra “cùng product ngoài đời”; so primary key/version khi phù hợp.

### 12.2. `refresh` đúng chỗ

```java
Product p = entityManager.find(Product.class, "P42");
// Nguồn có thể đã thay đổi ở một transaction khác.
entityManager.refresh(p);
```

`refresh` chủ động cập nhật state của managed entity từ DB theo provider. Tuy nhiên:

- Có chi phí đọc nguồn.
- Có thể ghi đè sửa đổi chưa flush trong object.
- DB transaction isolation/snapshot vẫn ảnh hưởng cái gì được quan sát.
- Lazy associations và cascade refresh có semantics riêng.
- Không có nghĩa mọi Caffeine/Redis entries cũng được refresh.

Nếu ứng dụng cần freshness nghiêm ngặt, phải thiết kế isolation/read model, không chỉ gọi `refresh` cho mọi request và hi vọng giải quyết toàn hệ thống.

### 12.3. `detach` không xóa entity khỏi database

`entityManager.detach(p)` chỉ bỏ `p` khỏi managed context. Nó **không** làm `DELETE FROM product`. Muốn xóa DB row, cần entity removal/bulk delete phù hợp transaction.

### 12.4. `clear` không làm rollback SQL đã flush

Một transaction có thể đã flush `UPDATE` xuống DB rồi gọi `clear`. Các SQL đã thực hiện vẫn thuộc transaction và sẽ commit/rollback theo ranh giới transaction; `clear` không “undo SQL”.

## 13. L1 không có TTL/LRU mặc định: giới hạn dung lượng bằng scope

Với Caffeine, ta có thể đặt:

```java
Caffeine.newBuilder()
    .maximumSize(20_000)
    .expireAfterWrite(Duration.ofMinutes(2));
```

Nhưng với persistence context, hàng nghìn managed entities và snapshots có thể sống cho đến khi context đóng/clear/detach. Không có policy “sau 2 phút tự remove P42 khỏi context” tương đương `expireAfterWrite`.

### 13.1. Batch xử lý dữ liệu lớn

Giả sử job duyệt 200.000 entities để cập nhật. Nếu nạp toàn bộ vào một EntityManager rồi mới commit, L1 có thể giữ rất nhiều objects/snapshots và tạo memory/GC pressure.

Mẫu batch đơn giản:

```java
@Transactional
public void updateBatch(List<String> ids) {
    int count = 0;
    for (String id : ids) {
        Product p = entityManager.find(Product.class, id);
        p.setProcessed(true);
        count++;

        if (count % 500 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }
    entityManager.flush();
    entityManager.clear();
}
```

**Đây là ví dụ kỹ thuật về managed-object footprint, không phải khuyến nghị chạy transaction 200.000 rows.** Production thường cần chia transaction/chunks có checkpoint, idempotency, retry và thời gian lock hợp lý.

### 13.2. Tại sao thứ tự `flush(); clear();` quan trọng?

Nếu gọi `clear` trước khi những thay đổi managed được flush, pending changes chưa ghi có thể bị bỏ. Ngược lại, flush thường tạo SQL, sau đó clear bỏ managed references để GC có cơ hội thu hồi **nếu code không còn giữ chúng ở chỗ khác**.

```text
ĐÚNG trong ví dụ cập nhật:
  mutate → flush → clear → next chunk

RỦI RO:
  mutate → clear → kỳ vọng các sửa đổi vẫn tự được ghi
```

### 13.3. Batch-size và SQL batching là hai chuyện

`entityManager.clear()` sau mỗi 500 rows giới hạn số managed objects trong context. Nó **không tự đảm bảo Hibernate JDBC batching**. SQL batching còn cần cấu hình/điều kiện riêng (ví dụ batch size, ID generation strategy, ordering và driver).

Do đó nên đo riêng:

- Managed entity count/heap usage.
- Số SQL statements, JDBC batch count nếu có.
- Transaction duration và DB locks.
- Rows/s, error/retry và GC pauses.

### 13.4. Streaming query cũng cần lưu ý

Một `Stream<Product>` hoặc cursor từ ORM có thể vẫn materialize/retain entities trong persistence context khi duyệt. Chỉ dùng streaming không mặc nhiên giữ bộ nhớ O(1). Cần cursor lifecycle, transaction scope, fetch size và clear/detach hoặc projection phù hợp.

## 14. EntityManager và concurrency: không dùng chung giữa các threads

Một `EntityManager` thực tế/persistence context **không thread-safe** cho truy cập đồng thời tùy ý. Dùng một context từ nhiều threads có thể dẫn tới:

- Xung đột state identity map/dirty checking.
- Lazy loading và flush ngoài thời điểm dự kiến.
- Exceptions trong lúc session/transaction đóng.
- Trả entity stale hoặc side effect khó xác định.

### 14.1. `@Async` không “mang” L1 sang thread khác

```text
HTTP thread:
  @Transactional → context A → Product #A

@Async worker:
  service khác / transaction khác → context B → Product #B
```

Không chuyển một managed entity đang gắn với context A sang worker khác rồi truy cập lazy fields với kỳ vọng context A tự đi theo. Truyền **immutable DTO, entity ID, version và explicit request context cần thiết**, sau đó mở transaction/context phù hợp trên worker.

### 14.2. Spring-injected `@PersistenceContext EntityManager`

Spring thường inject một **shared EntityManager proxy** vào singleton Spring bean, proxy này định tuyến tới context tương ứng thread/transaction. Điều đó **không** có nghĩa mọi invocation dùng cùng một native EntityManager.

Đây là lý do service có thể là singleton nhưng request A/B vẫn có persistence contexts độc lập. **Không cache một native Hibernate Session trong static field** để “reuse L1”.

## 15. So sánh L1, L2, query cache và Spring Cache

| Tính chất | ORM L1 / persistence context | Hibernate L2 | Hibernate query-result cache | Spring Cache với Caffeine/Redis |
| --- | --- | --- | --- | --- |
| Đơn vị dữ liệu | Entity identity và managed state | Entity/collection cache entries theo mapping | Query result identifiers/scalars + query metadata | Key → application value/DTO |
| Phạm vi | Một persistence context | Có thể dùng chung giữa nhiều sessions qua `SessionFactory` | Có thể dùng chung nếu cấu hình và region thích hợp | Local JVM với Caffeine; nhiều JVM với Redis |
| Tự có khi dùng Hibernate | **Có** như một phần persistence context | Cần config/provider/region phù hợp | Cần bật/config thêm | Cần `@Cacheable`/adapter/config |
| TTL/LRU theo entry | Không theo nghĩa Caffeine/Redis | Phụ thuộc provider/cache region | Phụ thuộc provider/query cache policy | Phụ thuộc Caffeine/Redis config |
| Nhớ JPQL result-set | **Không mặc định** | Không phải mục đích chính | Có thể, nếu query được cache và hợp lệ | Có thể cache DTO/result của method |
| Theo dõi dirty state | **Có**, cho managed entity | Không phải unit-of-work identity map | Không | Không |
| Giảm SQL trong transaction | Nhiều `find` cùng ID | Có thể giảm load giữa sessions | Có thể giảm query executions | Có thể tránh gọi repository method |
| Invalidation DB write | Managed state/flush; bulk DML có thể bỏ qua | Phụ thuộc provider synchronization | Cần invalidation query regions | Ứng dụng chủ động invalidate/version |
| Có thể stale | **Có** | Có | Có | Có |
| Thread-safe context | **Không** | Provider quản lý chia sẻ ở mức cache | Provider quản lý | Provider-dependent |

### 15.1. Hibernate L2 không thay thế L1

Một request có entity managed trong L1 sẽ thường đọc state đó trước; L2 cache (nếu bật) không nhất thiết được hỏi lại để “chữa” stale managed entity.

Ví dụ:

```text
Context A: Product P42 v7 managed
Transaction B: DB commit P42 v8 và L2 được cập nhật/evict
Context A: find P42 vẫn có thể trả managed v7
```

**Bật L2 không làm mỗi lần `find` trên L1 tự xác nhận version mới nhất.**

### 15.2. Query cache không phải `@Cacheable` của Spring

Hibernate query-result cache thường cần bật ở `SessionFactory` và đánh dấu query phù hợp để cache, với provider/regions tương thích. Spring `@Cacheable` áp lên **method call**, có thể cache DTO/list kết quả; nó không bắt Hibernate nhớ mọi SQL mà method sử dụng.

Query-result cache cần chính sách invalidation khi bảng/entities liên quan đổi. Một kết quả query cache trả IDs không nhất thiết tránh việc tải state của mỗi entity nếu L1/L2 chưa có.

### 15.3. Chúng có thể tồn tại đồng thời

```mermaid
flowchart TD
    CALL[Spring service query] --> SC{Spring Cache hit?}
    SC -- Có --> DTO[Trả DTO/list từ Caffeine hoặc Redis]
    SC -- Không --> JP[Repository/JPA operation]
    JP --> L1{Entity managed trong L1?}
    L1 -- Find hit --> ENT[Trả managed entity]
    L1 -- Miss / query cần DB --> L2[Hibernate L2/query cache nếu bật]
    L2 --> DB[(Database nếu cần)]
    DB --> ENT
    ENT --> BUILD[Map result DTO]
    BUILD --> SC
```

Sơ đồ mô tả **các điểm có thể cache**, không phải thứ tự cố định cho mọi JPQL/query, cũng không phải một cache-aside tự động hai tầng của Spring Cache. Với JPQL, Hibernate có thể phải kiểm tra query result cache và hydrate entities; với `find` theo ID, L1/L2 lookup đi theo đường khác. Tránh suy diễn rằng tất cả từng bước đều xảy ra trên mọi request.

## 16. Spring Cache với Caffeine/Redis: không lưu managed entity thiếu kiểm soát

Ví dụ không nên sao chép nguyên xi:

```java
@Cacheable(cacheNames = "products", key = "#id")
@Transactional(readOnly = true)
public Product find(String id) {
    return entityManager.find(Product.class, id);
}
```

Hàm này có thể đặt một **JPA entity** vào cache application ngoài persistence context. Rủi ro:

- Entity có lazy proxy/collections gắn với Session đã đóng.
- Caffeine giữ Java object mutable; thread khác có thể sửa mà không có transaction.
- Redis serializer khó xử lý proxy/cycles, hoặc đưa object graph lớn vào cache.
- Trả entity stale lâu sau DB write nếu invalidation sai.
- Hai JVM deserialize các bản khác nhau mà không có version/freshness contract.
- Cache key `#id` thiếu tenant/locale/permission nếu output phụ thuộc scope.

### 16.1. Nên cache DTO bất biến theo scope

```java
record ProductView(String id, String name, BigDecimal price, long version) {}

@Cacheable(
    cacheNames = "productViews",
    key = "#p0.tenantId() + ':' + #p0.productId()"
)
@Transactional(readOnly = true)
public ProductView getProductView(ProductKey key) {
    Product entity = entityManager.find(Product.class, key.productId());
    if (entity == null) {
        return null;
    }
    // Phải xác định tenant/authorization trong DB access.
    return new ProductView(
        entity.getId(), entity.getName(),
        entity.getPrice(), entity.getVersion());
}
```

Code này minh họa **kiểu dữ liệu được cache**, không phải một implementation bảo mật hoàn chỉnh. `#p0` tham chiếu tham số đầu tiên và không phụ thuộc tên tham số Java; các thành phần key vẫn phải được chuẩn hóa/escape để tránh va chạm khi ID chứa dấu phân cách. Nếu `productId` có thể trùng giữa tenants, `EntityManager.find(Product.class, id)` phải truy xuất đúng database/tenant routing hoặc dùng composite identity thích hợp; thêm tenant vào Spring cache key **không bù cho thiếu tenant filter/ACL ở JPA**.

### 16.2. Cache hit từ Spring có thể bỏ qua ORM hoàn toàn

```text
Request → Spring @Cacheable hit Caffeine/Redis
  → method body không chạy
  → không có ORM find trong invocation này
  → không được suy entity đã managed trong một persistence context
```

Nếu sau khi lấy DTO từ cache ứng dụng cần mutate entity, phải mở transaction và tải/merge theo **hợp đồng version/source**, không coi DTO cache là entity managed.

### 16.3. Invalidation phải phủ nhiều phạm vi

Khi DB commit product P42 v8:

- Persistence contexts hiện hữu có thể còn P42 v7.
- Hibernate L2/query cache cần invalidation/synchronization theo provider.
- Spring Cache vùng `productViews` có thể còn DTO v7.
- Redis, Caffeine L1 ở nhiều JVM có thể giữ các entry không đồng bộ.

Một sự kiện invalidation tới Redis **không tự clear các EntityManagers đang mở**, cũng không tự xóa Caffeine local trên JVM khác.

## 17. Consistency: L1 là snapshot theo context, không phải “latest globally”

Giả sử:

```text
t1  Transaction A: find P42 → entity v7 được managed
t2  Transaction B: update P42 v8 → COMMIT
t3  Transaction A: find P42 lần nữa
```

Ở t3, context A có thể trả **entity v7 đang managed**, không truy vấn DB. Điều này giữ identity/unit-of-work ổn định nhưng **không thể được dùng để tuyên bố giá trị mới nhất trên toàn hệ thống**.

### 17.1. Isolation level vẫn quan trọng

Ngay cả khi gọi `refresh`/`clear` để đọc lại SQL, dữ liệu nhìn thấy còn phụ thuộc transaction isolation và database snapshot. Ở `REPEATABLE READ`/snapshot isolation, một transaction có thể tiếp tục thấy snapshot cũ dù transaction khác đã commit.

Vì vậy:

```text
clear L1 ≠ phá mọi DB snapshot
refresh entity ≠ bảo đảm latest globally
@Transactional ≠ bắt buộc đọc source mới nhất sau write khác
```

### 17.2. Optimistic locking dùng khi nào?

Một entity có:

```java
@Version
private long version;
```

Khi một managed entity được cập nhật/flush, provider có thể dùng version để phát hiện một update khác đã ghi trước đó; khi xung đột, thao tác có thể ném optimistic locking exception. Nhưng `@Version` **không khiến mọi lượt đọc theo L1 kiểm tra DB mới nhất**.

Đừng dùng version field như một cache TTL. Nó là một phần của giao thức đồng thời; nếu dùng sourceVersion trong DTO/Redis, cần định nghĩa khi nào so với nguồn.

### 17.3. Không nhầm read-your-writes với read-after-other-writes

Trong cùng persistence context, bạn sửa `p.setName("v8")` rồi `find` lần hai thấy v8: đây có thể là **read-your-own-managed-changes** dù DB chưa commit. Điều đó khác yêu cầu:

> Sau khi một request khác commit v9, request này phải luôn thấy v9 ngay.

Yêu cầu thứ hai cần xem isolation, transaction boundaries và cache consistency; L1 không cung cấp mặc định.

## 18. Ví dụ Java đầy đủ: entity có identity và version

Để quan sát ORM L1, hãy tạo một project Spring Boot có:

- `spring-boot-starter-data-jpa`;
- một JDBC driver và database test (ví dụ H2 trong test scope);
- `spring-boot-starter-test` để dùng JUnit 5 và Spring Test;
- Hibernate làm JPA provider (thông dụng với Spring Boot).

Tùy phiên bản Spring Boot, Java language level và Hibernate, imports/cấu hình cần được căn chỉnh. Ví dụ dùng các packages **`jakarta.persistence`** của dòng Spring Boot 3+/Jakarta EE; với stack cũ dùng `javax.persistence`, không trộn hai API.

### 18.1. JPA entity

```java
package example.caching;

import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;
import jakarta.persistence.Version;
import java.math.BigDecimal;

@Entity
@Table(name = "product")
public class Product {
    @Id
    @Column(length = 64)
    private String id;

    @Column(nullable = false)
    private String name;

    @Column(nullable = false, precision = 19, scale = 2)
    private BigDecimal price;

    @Column(nullable = false)
    private boolean processed;

    @Version
    private long version;

    protected Product() {
        // JPA yêu cầu constructor không tham số thích hợp.
    }

    public Product(String id, String name, BigDecimal price) {
        this.id = id;
        this.name = name;
        this.price = price;
    }

    public String getId() { return id; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public long getVersion() { return version; }
    public boolean isProcessed() { return processed; }

    public void rename(String newName) { this.name = newName; }
    public void changePrice(BigDecimal newPrice) { this.price = newPrice; }
    public void setProcessed(boolean processed) {
        this.processed = processed;
    }
}
```

Trong demo, ID là một string do caller cung cấp để test dễ đọc. Production cần quyết định ai cấp ID, scope tenant, unique constraints và validation; không lấy ví dụ này làm mẫu multi-tenant hoàn chỉnh.

### 18.2. Repository

```java
package example.caching;

import org.springframework.data.jpa.repository.JpaRepository;

public interface ProductRepository
        extends JpaRepository<Product, String> {
}
```

`findById` ở Spring Data JPA dùng JPA provider/entity manager theo cách phù hợp với primary-key retrieval. Trong cùng context, nó có thể hưởng lợi từ identity map của L1. Hãy đo trong môi trường thực khi có các interceptors, L2 hoặc event listeners khác.

### 18.3. Service minh họa

```java
package example.caching;

import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import java.math.BigDecimal;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

record ProductIdentityCheck(
    String id, String name, boolean sameJavaInstance) {}

@Service
public class ProductExperimentService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional(readOnly = true)
    public ProductIdentityCheck lookupTwice(String id) {
        Product a = entityManager.find(Product.class, id);
        Product b = entityManager.find(Product.class, id);

        if (a == null) {
            return null;
        }
        return new ProductIdentityCheck(
            a.getId(), a.getName(), a == b);
    }

    @Transactional
    public void changePrice(String id, BigDecimal price) {
        Product p = entityManager.find(Product.class, id);
        if (p == null) {
            throw new IllegalArgumentException("Unknown product");
        }
        p.changePrice(price);
        // Hibernate dirty checking thường flush vào boundary thích hợp.
    }
}
```

Đây là code chạy trong Spring-managed bean, không gọi `new ProductExperimentService()` thủ công nếu muốn transaction advice. Mức SQL phụ thuộc mapping, L2 và transaction boundaries; demo cho thấy **mục tiêu đo**, không giả định mọi deployment sẽ có cùng số queries.

### 18.4. Tách object returned từ entity cache

Trong ví dụ trên, `ProductIdentityCheck` là **DTO bất biến**, không còn JPA managed khi trả qua HTTP. Điều này an toàn hơn việc lưu/trả entity object chứa lazy associations. Nếu DTO lại được `@Cacheable` bằng Redis hoặc Caffeine, đó là **một lớp cache khác** với key/TTL/invalidation riêng.

## 19. Integration test: chứng minh L1 bằng SQL và Java identity

Đừng chỉ dùng mock của `ProductRepository` để kiểm tra L1: mock bỏ qua Hibernate/persistence context và không cho thấy SQL thật. Dùng **`@DataJpaTest`**, database test và EntityManager thực.

### 19.1. Test `find` lặp trong cùng context

```java
package example.caching;

import static org.junit.jupiter.api.Assertions.*;

import jakarta.persistence.EntityManager;
import java.math.BigDecimal;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.orm.jpa.DataJpaTest;

@DataJpaTest(properties = {
    "spring.jpa.open-in-view=false",
    "spring.jpa.properties.hibernate.generate_statistics=true"
})
class ProductPersistenceContextTest {
    @Autowired
    EntityManager entityManager;

    @Test
    void repeatedFindReusesSameManagedObject() {
        Product seed = new Product(
            "P42", "Bàn học", new BigDecimal("200000.00"));
        entityManager.persist(seed);
        entityManager.flush();
        entityManager.clear();

        Product first = entityManager.find(Product.class, "P42");
        Product second = entityManager.find(Product.class, "P42");

        assertNotNull(first);
        assertSame(first, second);

        entityManager.clear();
        Product afterClear = entityManager.find(Product.class, "P42");

        assertNotNull(afterClear);
        assertNotSame(first, afterClear);
        assertEquals(first.getId(), afterClear.getId());
    }
}
```

`@DataJpaTest` thường chạy mỗi test trong transaction được rollback sau test, tạo một persistence context thích hợp cho minh họa. `flush(); clear();` ngay sau seed bảo đảm lần đọc đầu tiên không chỉ trả entity do `persist` vừa thêm.

**Assertion chính là object identity**, không phải đo hit rate của Caffeine/Redis. Đây là bằng chứng ORM L1 managed identity hoạt động trong context.

### 19.2. Đo số SQL chuẩn bị thực thi bằng Hibernate Statistics

Hibernate có `SessionFactory` statistics, khi bật `hibernate.generate_statistics`. Một test mở rộng:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory =
    entityManager.getEntityManagerFactory()
        .unwrap(SessionFactory.class);

Statistics stats = sessionFactory.getStatistics();
stats.setStatisticsEnabled(true); // Chỉ demo/test.

// Seed đã persist + flush + clear trước khi đo.
stats.clear();

Product first = entityManager.find(Product.class, "P42");
long afterFirst = stats.getPrepareStatementCount();

Product second = entityManager.find(Product.class, "P42");
long afterSecond = stats.getPrepareStatementCount();

assertSame(first, second);
assertEquals(afterFirst, afterSecond);
```

Mục tiêu là **lần find thứ hai không làm tăng prepared SQL statements** trong một test không có activity khác. Counter `Statistics` là mức `SessionFactory`, có thể bị nhiễu bởi các threads/tests chạy song song, các database operations khác, event listeners hoặc cấu hình provider. Đừng đặt test cạnh một load generator rồi suy hiệu quả từ con số tuyệt đối.

### 19.3. Test JPQL lặp nhưng entity identity giữ nguyên

```java
String hql = "select p from Product p where p.id = :id";

List<Product> a = entityManager.createQuery(hql, Product.class)
    .setParameter("id", "P42")
    .getResultList();

List<Product> b = entityManager.createQuery(hql, Product.class)
    .setParameter("id", "P42")
    .getResultList();

assertEquals(1, a.size());
assertEquals(1, b.size());
assertSame(a.get(0), b.get(0));
```

**Entity identity giống nhau không chứng minh query cache hit.** Bật SQL logging/statistics để xác minh cả hai JPQL query executions thực tế. Đặt điều kiện test: Hibernate query cache chưa bật cho query này và không có provider optimization khác thay đổi đường SQL.

### 19.4. Test bulk DML làm stale L1

```java
// Seed P42 với price 200000 và flush/clear trước đoạn này.
Product managed = entityManager.find(Product.class, "P42");
assertEquals(0, managed.getPrice()
    .compareTo(new BigDecimal("200000.00")));

int updated = entityManager.createQuery(
    "update Product p set p.price = :price where p.id = :id")
    .setParameter("price", new BigDecimal("250000.00"))
    .setParameter("id", "P42")
    .executeUpdate();

assertEquals(1, updated);
assertSame(managed, entityManager.find(Product.class, "P42"));

// Không tự đổi managed.price vì bulk JPQL bypass managed state.
assertEquals(0, managed.getPrice()
    .compareTo(new BigDecimal("200000.00")));

entityManager.refresh(managed);
assertEquals(0, managed.getPrice()
    .compareTo(new BigDecimal("250000.00")));
```

Đây là **phần thân test giả định data đã được seed trong transaction test**. Với DB isolation/mapping chuẩn, nó chứng minh entity managed có thể stale sau bulk DML trong cùng transaction và `refresh` đọc lại state. Nếu entity có callbacks, formula, generated columns hoặc cache providers khác, kiểm tra hành vi thực.

### 19.5. Đừng bật query cache để chứng minh L1

Nếu test lặp JPQL nhưng bật Hibernate query cache và đánh dấu query cacheable, lần hai có thể không phát SQL vì **query cache**, không phải vì L1. Muốn tách cơ chế:

- Test `find` hai lần cùng context (identity).
- Test JPQL lặp khi query cache off.
- Test khác bật query cache có chủ đích để so sánh.
- Test hai contexts riêng khi bật/tắt L2.

Viết test để **cô lập cơ chế**, không chỉ tìm cách giảm SQL chung.

## 20. SQL logging và statistics: đọc số liệu đúng

Một cấu hình *chỉ dành cho test/debug có kiểm soát*:

```yaml
spring:
  jpa:
    open-in-view: false
    show-sql: false
    properties:
      hibernate:
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
    # Chỉ trong test nếu cần bind params:
    # org.hibernate.orm.jdbc.bind: TRACE
```

**Đừng bật log bind parameter thường trực trên production**: có nguy cơ lộ PII, bí mật hoặc dữ liệu kinh doanh và gây log volume lớn. Tên category bind logger có thể khác giữa Hibernate major versions; kiểm tra phiên bản provider.

### 20.1. Metrics cần đọc

| Tầng | Chỉ số | Ý nghĩa |
| --- | --- | --- |
| Hibernate SessionFactory | `prepareStatementCount`, entity load/fetch, flush | Đo hoạt động ORM, không phải cache hit rate HTTP |
| Repository/DB | SQL queries/s, query latency, connection wait | Tải thực xuống nguồn |
| Persistence context | Managed entity count/heap (nếu instrument) | Nguy cơ giữ quá nhiều object |
| JVM | Live heap, allocation rate, GC pause | Chi phí L1/snapshots/lazy materialization |
| API | p50/p95/p99, error rate | Tác động người dùng |
| Spring Cache | Hit/miss theo cacheName/provider | Cache method-level |
| Redis/Caffeine | Hit/miss/evictions/timeouts | Cache application, khác L1 |
| Consistency | Entity version mismatch, stale response | Tính đúng đắn dữ liệu |

Hibernate statistics được thu ở mức SessionFactory và không luôn phân bổ chính xác theo một HTTP request. Dùng tracing/span per transaction và SQL instrumentation khi muốn so cụ thể.

### 20.2. “Ít SQL hơn” có thể do nhiều nguyên nhân

```text
SQL giảm:
  - L1 reuse entity identity trong context?
  - L2 cache hit giữa sessions?
  - Query-result cache hit?
  - Spring @Cacheable bỏ qua method?
  - JDBC batching / query rewrite?
  - Request không tới origin do HTTP cache/CDN?
```

Phải phân biệt nguyên nhân trước khi thay TTL, bật L2 hoặc kết luận ORM L1 không có ích.

### 20.3. Đừng đo theo tổng logs khi có N+1

Một endpoint có thể `find(Product)` một lần nhưng gọi lazy categories cho 100 entities và tạo thêm 100 SQL. Hit của identity map đối với một product không tự làm mất **N+1 query problem**.

Để chẩn đoán, đo:

- Số SQL/endpoint, không chỉ số entity loads.
- Loại query: primary-key load, lazy association, search, count, batch.
- Fetch plan, pagination và số entities bị materialize.
- Thời điểm SQL: service transaction hay JSON serialization (OSIV).

## 21. Memory pressure: ORM L1 khác Caffeine/Redis về dung lượng

Giả sử một job nạp 100.000 managed entities, mỗi entity object graph + snapshots + wrappers chiếm trung bình 2 KiB (con số **giả định**, không đo):

```text
100.000 × 2 KiB ≈ 195,3 MiB
```

Đây chỉ là lượng ước tính cho managed state, **chưa tính** JDBC results, temporary DTOs, query buffers, application objects, thread stacks và GC headroom.

### 21.1. Điều gì làm context lớn bất thường?

- Transaction kéo dài hoặc OSIV giữ entity references lâu.
- Nạp entity graphs quá sâu hoặc collections rất lớn.
- Batch job lưu tất cả entities trong một context rồi mới flush.
- Sử dụng entity thay vì DTO/scalar projection khi chỉ cần vài fields.
- Dùng một context mở rộng như một “cache cho tất cả”.
- Giữ Java references trong collections của service khiến GC không thu hồi ngay cả sau `clear`.

### 21.2. Cách giảm chi phí

1. **Scope transaction ngắn và có nghĩa nghiệp vụ**; không gộp nhiều API requests vào một EntityManager.
2. Với readonly listings, ưu tiên DTO/scalar projection nếu không cần mutate entities.
3. Chọn pagination, keyset pagination hoặc streaming với quản lý context đúng.
4. Với batch writes, flush/clear theo chunks và chia transaction nếu phù hợp.
5. Tránh fetch toàn bộ object graph khi endpoint chỉ cần 3 fields.
6. Profile heap, Hibernate statistics và SQL query count trước/sau thay đổi.

### 21.3. Không giải quyết memory L1 bằng Redis TTL

`RedisCacheManager` có thể đặt TTL 30 giây cho DTO cache, nhưng EntityManager đang quản lý 100.000 objects trong batch job vẫn giữ state cho đến khi detached/cleared/closed. Hai cơ chế nằm ở **hai phạm vi khác nhau**.

## 22. Query caching thực thụ: khi nào cân nhắc?

Giả sử endpoint chạy query:

```sql
SELECT id, name
FROM product
WHERE category = ?
ORDER BY popularity DESC
LIMIT 20
```

Nếu nhiều requests lặp lại cùng category, sort, filter, page, locale và policy, có thể cân nhắc:

- Hibernate query cache khi provider/invalidations phù hợp;
- Spring `@Cacheable` trên DTO result list;
- Redis caching cho query results dùng chung giữa JVMs;
- HTTP cache/CDN với public resource, ETag/Last-Modified và `Vary` nếu đúng scope.

**Không dựa vào ORM L1 để cache danh sách truy vấn giữa requests.**

### 22.1. Cache key phải chứa đầy đủ biến của query

```text
productSearch:v3:
tenantA:
category=DESK:
sort=popularity_desc:
page=1:
size=20:
locale=vi
```

Đó là một bản mô tả logic; trong code cần canonicalization, escaping, giới hạn độ dài và phân biệt quyền truy cập/currency/schema nếu output phụ thuộc những thứ đó. Query cache là nơi dễ sinh **key cardinality lớn** nếu mỗi search text là unique.

### 22.2. Invalidation query cache khó hơn L1 identity

Một cập nhật tên/giá/category của P42 có thể ảnh hưởng:

- Query `category=DESK`;
- Query `price <= 300000`;
- Query `sort=popularity`;
- Query full-text theo nội dung P42;
- Count và pagination ở nhiều pages.

Evict `Product P42` trong L1 hay L2 **không đủ** để cập nhật mọi query-result cache đang chứa P42 hoặc bị ảnh hưởng bởi vị trí của P42.

Các lựa chọn: TTL ngắn, dependency tracking, versioned dataset, namespace generation, coarse invalidation có giới hạn tải nguồn, hoặc tránh cache truy vấn có cập nhật quá thường xuyên.

### 22.3. Chọn không cache cũng là lựa chọn đúng

Nếu tập queries có high cardinality, hit thấp, invalidation phức tạp hoặc dữ liệu đòi freshness mạnh, caching có thể không có lợi. Hãy tối ưu DB index, query plan, pagination, precomputation hoặc read models trước khi thêm tầng cache.

## 23. Stale trong L1, stale trong Redis và version guard

Một timeline minh họa:

```text
t1: Transaction A quản lý P42 v7 trong L1
t2: Transaction B ghi P42 v8 vào DB → COMMIT
t3: Event invalidation Redis/Caffeine được phát
t4: Transaction A gọi find(P42) → vẫn có thể trả v7
t5: Transaction A map v7 thành DTO rồi ghi lại Redis
```

Không chỉ có “cache Redis stale”; loader từ **persistence context cũ** cũng có thể là nguồn tái ghi value stale.

### 23.1. Vì sao invalidation một lần chưa đủ?

```mermaid
sequenceDiagram
    participant A as Long transaction A
    participant DB as Database
    participant C as Redis result cache
    participant B as Writer transaction B
    A->>DB: Load P42 v7 into L1
    B->>DB: Update P42 v8 and COMMIT
    B->>C: Evict P42
    A->>A: Reuse managed P42 v7
    A->>C: Cache put v7 after eviction
    Note over C: Stale value resurrected
```

Một cache adapter có thể dùng **sourceVersion monotonic guard**, generation token hoặc compare-and-set để không chấp nhận v7 sau khi đã biết minVersion v8. Nhưng:

- Nếu cache chưa từng thấy v8 hoặc minVersion, một version guard chỉ theo “highest accepted value” chưa chắc chặn được v7 đến trước v8.
- Version guard ở Redis không tự làm EntityManager A mới lại.
- Đòi strong consistency có thể cần đọc nguồn có thẩm quyền/read-your-writes logic.

### 23.2. Vì sao L1 không tự có invalidation event xuyên contexts?

Hai EntityManagers là hai unit-of-work contexts khác nhau. Một transaction B commit không tự cập nhật Java object managed trong transaction A, kể cả khi database có notification hoặc Hibernate L2 invalidation. Việc cố “broadcast refresh mọi EM đang mở” thường không phải semantics JPA và rất khó vận hành.

Giải pháp tốt hơn là **giữ context sống ngắn**, dùng transaction boundaries đúng, không kéo snapshot cũ sang một quyết định cần dữ liệu mới.

### 23.3. Dữ liệu nhạy cảm cần hợp đồng riêng

Với quyền truy cập, giá chốt thanh toán, quota và tồn kho, đừng dùng một entity managed lâu hoặc DTO cache chưa version-checked làm căn cứ cuối nếu nghiệp vụ yêu cầu kết quả mới nhất. Cần check tại nguồn/transaction hoặc policy version nhất quán.

## 24. Ma trận kiểm thử để không nhầm các cơ chế cache

| Thí nghiệm | Cách thực hiện | Quan sát mong đợi |
| --- | --- | --- |
| L1 cơ bản | `find(P42)` hai lần trong cùng context | Cùng object; lần hai thường không phát SELECT riêng |
| Context mới | `clear` hoặc transaction/context khác | Java instance khác, có thể cần SQL/L2 lookup |
| JPQL lặp | Chạy cùng JPQL hai lần, query cache off | Có thể chạy hai SQL; entities cùng ID vẫn cùng managed instance |
| DTO projection | `select new DTO(...)` lặp | Không được identity-map như managed entity |
| Lazy association | `getCategory().getName()` sau find | Có thể phát SQL bổ sung |
| Dirty checking | `find` rồi `setName` | L1 trả state mới trước flush/commit |
| Flush | `flush` trước commit | SQL thực thi, nhưng transaction chưa chắc commit |
| Rollback | Flush rồi rollback transaction | DB không được coi đã commit |
| JPQL bulk update | Load managed rồi `executeUpdate` | Object managed có thể stale |
| `clear` sau bulk update | Clear rồi find lại | Context nạp instance/state mới (theo DB isolation) |
| `refresh` managed | `refresh(p)` sau external change | Reload theo nguồn/isolation, có thể overwrite local changes |
| Detach | `detach(p)` rồi sửa p | Không dirty-checked qua context cũ |
| OSIV off | Trả entity rồi truy cập lazy field ngoài tx | Có thể ném `LazyInitializationException` |
| OSIV on | Serialize lazy field cuối request | Có thể phát SQL ngoài service tx; không coi là tối ưu |
| Self-invocation | Gọi `@Transactional` method trong cùng bean | Có thể bypass proxy, context khác dự kiến |
| `REQUIRES_NEW` | Inner transaction sửa cùng ID | Outer context có thể giữ managed state cũ |
| L2 off/on | Hai contexts đọc P42 | Đo SQL khác nhau theo L2 config/provider |
| Spring Cache hit | `@Cacheable` trên DTO service | Method/repository có thể không được gọi |
| Redis invalidation | Evict Redis khi transaction A còn L1 | L1 A vẫn có thể trả v7 |
| High-volume batch | Nạp 100.000 entities một context | Heap/GC tăng; thử flush/clear chunking |
| Async | Chuyển entity managed sang thread khác | Không chia sẻ context; dùng DTO/ID |
| Multi-tenant | Hai tenants cùng business ID | Entity/cache routing và authorization phải đúng |

**Test nên cô lập từng lớp.** Đừng bật Hibernate L2, query cache, Spring `@Cacheable` và CDN cùng lúc rồi thấy SQL giảm là kết luận “L1 hoạt động”.

### 24.1. Điều kiện test với transaction

Mỗi test cần biết:

- Method có được gọi qua Spring proxy không?
- Persistence context đang mở ở đâu, ai đóng?
- OSIV đã bật/tắt?
- Có `@Transactional` ở test method tạo một scope dài hơn production không?
- Flush mode, DB isolation và provider version là gì?
- Hibernate L2/query cache đã bật hay chưa?

Một `@DataJpaTest` có transaction chung cho cả method test; nếu production không có transaction bao trùm hai repository calls, test có thể **chứng minh L1 trong phạm vi test** nhưng không chứng minh đường production giữ cùng context.

### 24.2. So sánh SQL trước và sau `clear`

Đặt dữ liệu seed, `flush`, `clear` rồi đo:

```text
find(P42)  lần 1 → thường có SELECT
find(P42)  lần 2 → có thể không có SELECT mới
clear()
find(P42)  lần 3 → thường cần load lại (hoặc L2 nếu bật)
```

Nếu lần 3 không có SQL, đừng kết luận `clear` không hoạt động ngay; có thể Hibernate L2 đã phục vụ, hoặc test measurement không đúng thời điểm. So Java reference và thống kê L2 cùng lúc.

## 25. Runbook: “Hibernate vẫn chạy SQL dù tôi nghĩ đã cache”

**Bước 1 — Xác định API đọc.** Là `entityManager.find`/`repository.findById` hay JPQL/Criteria/native SQL? Chỉ `find` theo identity mới có đường L1 đơn giản.

**Bước 2 — Xác định context scope.** Hai operations thực sự cùng EntityManager/persistence context không? Kiểm tra Spring transactions, propagation và OSIV.

**Bước 3 — Kiểm tra lazy loads.** SQL phát từ primary-key lookup hay từ `getCategory()`/collections sau đó? N+1 dễ bị nhầm là `find` bỏ qua L1.

**Bước 4 — Kiểm tra clear/detach/refresh.** Có code gọi `clear` khi batch, repository `@Modifying(clearAutomatically=true)` hoặc context đã đóng không?

**Bước 5 — Kiểm tra L2/query cache/Spring Cache.** SQL biến mất do lớp nào? Bật stats cho đúng component và test theo từng provider.

**Bước 6 — Kiểm tra refresh/freshness.** Nếu Java object cũ nhưng DB mới, có bulk DML hoặc transaction khác commit không? Tránh khắc phục bằng cách kéo dài context.

**Bước 7 — Đo memory và transaction duration.** L1 tránh SQL trong scope hiện tại nhưng nếu giữ 50.000 managed entities để đổi lấy vài query, tổng heap/GC và lock time có thể tệ hơn.

**Bước 8 — Đo business correctness.** Entity version, tenant và authorization có đúng không? Kết quả nhanh nhưng stale vẫn là lỗi.

## 26. Runbook: “Cache báo hit nhưng API trả dữ liệu cũ”

Phân loại ngay:

| Câu hỏi | Nếu câu trả lời là “có” | Hướng xử lý |
| --- | --- | --- |
| Entity đã managed từ trước ở L1? | `find` lặp không đọc DB | Giảm scope, refresh có chủ đích, xem isolation |
| Vừa chạy bulk JPQL DML? | Context có thể stale | Flush/clear/refresh, xử lý version |
| OSIV đang giữ EntityManager tới render? | Snapshot có thể tồn tại tới cuối request | Map DTO trong service, cân nhắc tắt OSIV |
| Hibernate L2 đã bật? | Cache giữa sessions có thể stale theo provider | Xem invalidation strategy, cache region stats |
| Spring Cache trên Caffeine/Redis? | DTO đã cache, method không chạy | Key/TTL/invalidation/sourceVersion |
| Loader cũ hoàn thành sau evict? | Có thể repopulate version cũ | Version/generation guard, outbox, bounded loads |
| Đang trong DB snapshot transaction? | SQL cũng có thể thấy bản cũ | Transaction isolation/read-your-writes contract |
| User thuộc tenant/role khác? | Có thể key/query scope sai | Authorization và tenant-aware routing |

**Không dùng một lệnh `entityManager.clear()` như “invalidate tất cả ứng dụng”.** Nó chỉ tác động context hiện tại, không xóa Redis, Caffeine của các JVM khác hay DB snapshot đang mở.

## 27. Bài thực hành: đo L1, tách khỏi query cache

### 27.1. Bối cảnh

Một service `GET /products/{id}` có hai chức năng:

1. Trả sản phẩm theo ID.
2. Trả danh sách sản phẩm theo category với sort và pagination.

Service dùng Spring Data JPA/Hibernate, có thể bổ sung `@Cacheable` vào DTO query service khi cần. Người học phải xác minh cơ chế nào thực sự tránh SQL.

### 27.2. Các bước

1. Dùng H2/test database và entity `Product` với `@Id`, `@Version`.
2. Cấu hình `spring.jpa.open-in-view=false` để scope dễ quan sát.
3. Seed ba products, gọi `flush` và `clear`.
4. Trong cùng `@Transactional`, `find(P42)` hai lần; so reference và số SQL.
5. Chạy JPQL `where price > :min` hai lần; so identity và SQL count.
6. Gọi `clear` và `find(P42)` lại; giải thích vì sao reference đổi.
7. Trong transaction mới, sửa name qua managed object, kiểm tra dirty checking/flush.
8. Load P42 rồi chạy bulk `update Product`; chứng minh managed state còn cũ.
9. `refresh` hoặc `clear` và đọc lại; so giá trị/version, thảo luận isolation.
10. Bật/tắt Hibernate L2 **có chủ đích** trong một bài test độc lập; không trộn với kết quả L1.
11. Thêm Spring `@Cacheable` cho immutable DTO, thử Caffeine/Redis riêng; quan sát repository có còn được gọi khi method cache hit không.
12. Mô phỏng DB commit v8 rồi invalidation trong lúc transaction A giữ v7; giải thích chống stale khi đưa DTO lên Redis.
13. Chạy batch 20.000 rows có/không chunked flush/clear trong môi trường test; so memory/GC và transaction duration.
14. Viết báo cáo phân biệt: *identity reuse*, *query-result reuse*, *application cache hit*, *SQL saved* và *stale response*.

### 27.3. Bảng ghi kết quả

| Scenario | SQL count / delta | Same reference? | Source version | Nhận xét |
| --- | ---: | --- | --- | --- |
| First `find` P42 | Đo thực | N/A | v7 | L1 ban đầu chưa có |
| Second `find` P42 | Đo thực | Có | v7 | L1 identity reuse |
| Repeated JPQL | Đo thực | Entities có thể cùng | v7 | Query vẫn có thể chạy SQL |
| After `clear` | Đo thực | Không | Theo isolation | L1 đã detach |
| Bulk DML trước `refresh` | Đo thực | Có | Có thể stale | L1 không sync bulk |
| After `refresh` | Đo thực | Có | Theo DB/isolation | Reload có chủ đích |
| Spring Cache DTO hit | Có thể zero repo calls | DTO != managed entity | Theo cache policy | Cache tầng ứng dụng |

Không điền số SQL “bằng 1” chỉ từ trí nhớ; ghi log/statistics của đúng test. Khi đo, loại trừ setup SQL, tracing probes và các operations ngoài scenario.

### 27.4. Tiêu chí nghiệm thu

- Giải thích được persistence context dùng trong từng đoạn code và ai đóng nó.
- Dự đoán đúng `same instance` trước/sau `clear`.
- Không gọi repeated JPQL là first-level query result cache.
- Biết SQL có thể phát trong lazy loading hoặc flush, không chỉ ở `find`.
- Không bị stale sau bulk DML mà không có hành động refresh/clear phù hợp.
- Không bật OSIV chỉ để che lỗi DTO mapping.
- Test Hibernate statistics có kiểm soát nhiễu.
- Báo cáo cả heap/GC, SQL/load time, source QPS và consistency.
- Không cố chia sẻ EntityManager qua threads/JVM.
- Khi dùng Spring Cache trên DTO, có key scope, TTL và invalidation rõ ràng.

## 28. Những sai lầm thường gặp

**Sai lầm 1: “L1 là cache toàn JVM.”** L1 gắn với persistence context, không tự chia sẻ qua mọi transactions/requests.

**Sai lầm 2: “L1 nhớ kết quả của mọi JPQL.”** Nó quản lý entity identity; query-result cache là một cơ chế khác.

**Sai lầm 3: “Hai queries trả cùng Java object nghĩa lần hai không có SQL.”** Hibernate có thể chạy SQL rồi hydrate từ identity map.

**Sai lầm 4: “`EntityManager.find` luôn tạo một `SELECT`.”** Nếu entity đã managed, lookup thường không cần SQL; L2 và proxy cũng ảnh hưởng.

**Sai lầm 5: “`@Transactional` luôn tương đương một request.”** OSIV, propagation và extended context có thể làm phạm vi khác.

**Sai lầm 6: “`@Transactional(readOnly=true)` là cơ chế authorization cấm ghi.”** Nó là hint/transaction policy phụ thuộc provider, không phải ACL.

**Sai lầm 7: “OSIV làm mọi entity luôn mới.”** Nó chỉ có thể kéo dài context; managed state có thể stale.

**Sai lầm 8: “Bật OSIV sẽ chữa N+1.”** Nó có thể làm lazy queries chạy muộn, không giảm số SQL.

**Sai lầm 9: “Self-invocation `@Transactional` luôn tạo transaction như kỳ vọng.”** Spring proxy mode thường bỏ qua advice ở lời gọi nội bộ.

**Sai lầm 10: “Entity managed đổi field nghĩa DB đã commit.”** Dirty state trước flush/commit chỉ ở unit of work.

**Sai lầm 11: “`flush` là `commit`.”** Flush tạo SQL nhưng transaction vẫn có thể rollback.

**Sai lầm 12: “Bulk JPQL update tự sửa mọi managed objects.”** Nó bypass synchronization của L1 với các entities hiện có.

**Sai lầm 13: “`clear` chỉ bỏ Product P42.”** `clear` detach tất cả entities đang managed.

**Sai lầm 14: “`clear` tự xóa DB row hoặc undo SQL.”** Nó chỉ tác động context.

**Sai lầm 15: “`refresh` luôn đọc phiên bản mới nhất của toàn hệ.”** DB isolation, snapshot và source semantics còn quyết định.

**Sai lầm 16: “`detach` làm Java object tự đổi theo DB.”** Detached object không còn được ORM cập nhật/dirty-check.

**Sai lầm 17: “Hibernate `@Version` làm mọi lần đọc L1 validate phiên bản.”** Version thường phục vụ conflict detection khi write, không phải TTL/GET revalidation mặc định.

**Sai lầm 18: “L1 có `maximumSize` như Caffeine.”** Không có quota entry mặc định kiểu đó; quản lý scope và flush/clear.

**Sai lầm 19: “Streaming entity query bảo đảm O(1) memory.”** Persistence context có thể vẫn tích lũy managed entities.

**Sai lầm 20: “EntityManager thread-safe nên có thể dùng một instance trong @Async tasks.”** Native EntityManager/persistence context không được chia sẻ concurrent tùy ý.

**Sai lầm 21: “Redis invalidation xóa entity P42 đang managed trong transaction A.”** Không; L1 của A tồn tại độc lập.

**Sai lầm 22: “Bật L2 sẽ sửa mọi stale read trong L1.”** L1 hit không tự hỏi L2 xem có version mới không.

**Sai lầm 23: “Cache JPA entity trực tiếp trong Redis giống cache DTO.”** Lazy proxy, mutable state, serializer, tenant/version và lifecycle gây nhiều rủi ro.

**Sai lầm 24: “Ít SQL nghĩa API chắc đúng và nhanh.”** Cần latency, source load, heap/GC, freshness và quyền truy cập.

## 29. Câu hỏi tự kiểm tra

**Câu 1.** Persistence context khác Spring Cache region như thế nào?

*Gợi ý:* Persistence context quản lý entity identity/unit of work; Spring region cache key/value theo provider như Caffeine/Redis.

**Câu 2.** Hai lần `entityManager.find(Product.class,"P42")` trong cùng context thường có đặc tính gì?

*Gợi ý:* Thường cùng managed object; lần hai có thể không cần SELECT theo ID.

**Câu 3.** Hai lần JPQL `where name=:name` trả cùng object P42 có chứng minh query được cache không?

*Gợi ý:* Không; SQL có thể chạy hai lần nhưng hydrate cùng managed instance.

**Câu 4.** DTO projection có trở thành managed entity trong L1 như `Product` không?

*Gợi ý:* Không; DTO không có JPA entity identity management.

**Câu 5.** Vì sao `getCategory().getName()` có thể chạy SQL dù `find(Product)` hit L1?

*Gợi ý:* Lazy association có thể chưa initialized.

**Câu 6.** `flush()` đã làm SQL thì transaction chắc commit chưa?

*Gợi ý:* Chưa; flush và commit là các bước khác nhau.

**Câu 7.** Managed entity bị `setName("v8")` rồi `find` thấy v8; điều này có nói DB đã commit v8 không?

*Gợi ý:* Không; object state trong unit of work đã đổi trước DB commit.

**Câu 8.** Vì sao một JPQL bulk update có thể làm managed entity bị stale?

*Gợi ý:* Bulk DML đi trực tiếp DB, không cập nhật Java objects đang managed.

**Câu 9.** Sau bulk update, `refresh(p)` khác `clear()` thế nào?

*Gợi ý:* Refresh tải lại một entity managed; clear detach toàn context, lần find sau có thể tạo object mới.

**Câu 10.** Vì sao cần `flush` trước `clear` khi đang batch sửa entities?

*Gợi ý:* Tránh mất những pending changes chưa đồng bộ xuống SQL.

**Câu 11.** Cấu hình `spring.jpa.open-in-view=false` tác động gì?

*Gợi ý:* Không giữ EntityManager qua toàn web view/request theo OSIV; cần map DTO/fetch đủ trước khi scope kết thúc.

**Câu 12.** Với OSIV bật, hai service calls trong cùng request có chắc thuộc một DB transaction không?

*Gợi ý:* Không; persistence context có thể dài hơn transaction.

**Câu 13.** Một method `@Transactional` tự gọi trên cùng bean qua `this` có thể gặp gì?

*Gợi ý:* Proxy advice bị bypass, transaction scope không như kỳ vọng.

**Câu 14.** Vì sao không nên dùng một native EntityManager singleton làm cache ứng dụng?

*Gợi ý:* Không thread-safe, stale, memory leak và lifecycle/transaction sai.

**Câu 15.** Hibernate L2 và query-result cache khác nhau ở đơn vị dữ liệu nào?

*Gợi ý:* L2 tập trung entity/collection cache entries; query cache lưu thông tin result cho query/params.

**Câu 16.** Spring `@Cacheable` hit có thể tác động thế nào tới JPA loader?

*Gợi ý:* Method body có thể không được gọi, nên request đó không đi vào ORM find/query.

**Câu 17.** Vì sao cache trực tiếp managed `Product` vào Redis có thể nguy hiểm?

*Gợi ý:* Proxy/lazy state, serialization, mutable graph và stale/version/tenant scope.

**Câu 18.** DB đã commit v8, Redis bị evict, nhưng transaction A vẫn có P42 v7. Vì sao A có thể repopulate Redis stale?

*Gợi ý:* L1 reuse v7; invalidation Redis không tự refresh context A.

**Câu 19.** `entityManager.clear()` có buộc một transaction REPEATABLE READ thấy write mới từ transaction khác không?

*Gợi ý:* Không; DB snapshot isolation có thể vẫn giới hạn dữ liệu nhìn thấy.

**Câu 20.** Job nạp 100.000 entities bị OOM; tăng TTL Redis giúp giải quyết ORM L1 không?

*Gợi ý:* Không; cần giảm persistence context scope/managed objects, batch flush/clear hoặc projection.

**Câu 21.** Để phân biệt L1 và L2 hit, nên đo điều gì?

*Gợi ý:* Java identity trong một context, SQL prepared count và Hibernate L2 stats ở hai contexts riêng.

**Câu 22.** Dấu hiệu nào cho thấy SQL nằm ở serialization layer do OSIV chứ không phải repository.find?

*Gợi ý:* Trace cho thấy lazy query phát sau khi service transaction đã kết thúc, trong quá trình render JSON.

## Ghi nhớ

**Cache cấp một của ORM là persistence context/identity map gắn với một `EntityManager` hoặc Hibernate `Session`, không phải cache kết quả truy vấn dùng chung.** Trong một context, `find` cùng entity type và primary key thường trả **chính managed object đã có**, giúp tránh tải lại cùng identity. Nhưng **JPQL/Criteria/native SQL có thể vẫn chạy DB**, lazy associations vẫn có thể phát SQL, và DTO projections không được quản lý như entity.

**Scope quyết định hiệu quả và rủi ro của L1.** Spring `@Transactional`, OSIV, propagation, extended context và tự gọi method qua proxy quyết định vòng đời thực. Managed entity vừa sửa có thể phản ánh dirty state **trước commit**; `flush` không phải commit; **bulk DML có thể khiến L1 stale**; `clear`/`detach`/`refresh` tác động khác nhau. L1 **không có TTL/LRU tự động kiểu Caffeine**, không chia sẻ an toàn giữa threads, requests hay JVMs. Với batch lớn, phải giới hạn context/snapshots và đo heap/GC.

Trong **DATA_CACHING**, đừng nhầm ORM L1 với **Hibernate L2**, **query-result cache** hoặc **Spring Cache/Caffeine/Redis**. Mỗi tầng có key/scope/invalidation riêng; Redis evict không xóa entities đang managed, và một context cũ có thể tái ghi giá trị stale. Hãy đo SQL, entity identity, transaction duration, origin QPS, p95/p99, memory và **sourceVersion/freshness**; cache chỉ có ích khi giảm công việc thừa **mà vẫn trả đúng dữ liệu**.
