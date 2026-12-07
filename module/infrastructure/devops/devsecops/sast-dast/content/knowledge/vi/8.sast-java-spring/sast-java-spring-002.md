# Phát hiện truy vấn SQL, JPQL và truy vấn động xây dựng không an toàn

## 1. Tại sao truy vấn động là điểm kiểm tra SAST quan trọng?

Trong ứng dụng **Java và Spring**, dữ liệu từ HTTP request, message queue, file nhập liệu hoặc dịch vụ bên ngoài thường được dùng để tìm kiếm và cập nhật database. Nếu lập trình viên **ghép dữ liệu không tin cậy vào cú pháp truy vấn** thay vì truyền dưới dạng giá trị tham số, ứng dụng có thể gặp **SQL Injection** hoặc những dạng injection tương tự trong ngôn ngữ truy vấn của ORM.

Ba trường hợp thường gặp:

- **SQL thuần qua JDBC/JdbcTemplate:** tạo chuỗi SQL rồi đưa vào `Statement` hoặc các API thực thi SQL.
- **JPQL/HQL qua JPA/Hibernate:** xây câu truy vấn trên entity bằng `EntityManager.createQuery(...)` hoặc API Hibernate.
- **Native SQL qua JPA/Spring Data:** dùng `createNativeQuery(...)`, `@Query(nativeQuery = true)` hoặc repository tùy chỉnh.

Việc dùng ORM **không tự động miễn nhiễm injection**. Một JPQL/HQL được dựng bằng nối chuỗi vẫn có thể thay đổi ý nghĩa truy vấn. Ngược lại, một câu truy vấn có phần động chưa chắc là lỗ hổng nếu phần động chỉ được chọn từ **danh sách cấu trúc đáng tin** và giá trị không tin cậy được bind đúng cách.

Trong mô-đun **DEVSECOPS_SAST_DAST**, SAST như **Semgrep** và **CodeQL** giúp rà soát đường đi từ đầu vào đến câu truy vấn trước khi deploy; kiểm thử API và DAST như **OWASP ZAP** bổ sung bằng chứng về ứng dụng đang chạy. Mục tiêu không phải đếm mọi nơi có `createQuery`, mà là **phân biệt cách dựng truy vấn có thể bị điều khiển với cách truyền giá trị an toàn**.

**Mục tiêu học tập:**

1. Nhận biết nguồn dữ liệu không tin cậy, thao tác dựng chuỗi và điểm thực thi SQL/JPQL trong Java/Spring.
2. Giải thích sự khác nhau giữa `Statement`, `PreparedStatement`, `JdbcTemplate`, `EntityManager`, Spring Data repository và Criteria API.
3. Viết lại truy vấn bằng bind parameter, đồng thời xử lý an toàn những thành phần **không thể bind như tên cột, thứ tự sắp xếp hay tên bảng**.
4. Đọc và xác minh cảnh báo Semgrep/CodeQL, nhận diện false positive và false negative.
5. Thiết kế kiểm thử hồi quy và kiểm soát CI/CD có phạm vi, bằng chứng và quyết định rõ ràng.

## 2. Nguồn, sink và ranh giới tin cậy

Trong SAST, ta thường dùng mô hình **source → propagation → sink**:

| Thành phần | Vai trò | Ví dụ trong Spring |
|---|---|---|
| **Source** | Giá trị có thể bị người dùng hoặc hệ thống ngoài điều khiển | `@RequestParam`, `@PathVariable`, `@RequestBody`, header, message payload |
| **Propagation** | Đường truyền và biến đổi dữ liệu | Gán biến, nối chuỗi, gọi service/repository, trả giá trị |
| **Sink** | Vị trí thao tác nhạy cảm | `Statement.executeQuery(sql)`, `EntityManager.createQuery(jpql)`, `createNativeQuery(sql)` |
| **Barrier/sanitizer phù hợp** | Xử lý làm dữ liệu không còn ảnh hưởng cú pháp tại sink cụ thể | Bind parameter qua `PreparedStatement` hoặc `Query.setParameter` |
| **Điều kiện bổ sung** | Kiểm soát bảo mật không thay thế bằng bind parameter | Xác thực, phân quyền, phạm vi tenant, giới hạn kết quả và thời gian truy vấn |

Ví dụ luồng xử lý:

```mermaid
flowchart LR
    A["HTTP GET /orders?owner=..."] --> B["@RequestParam owner"]
    B --> C["OrderController"]
    C --> D["OrderService"]
    D --> E["OrderRepository"]
    E --> F{"Tạo câu truy vấn thế nào?"}
    F -- "Nối input vào SQL/JPQL" --> G["Sink: execute/createQuery"]
    F -- "Câu lệnh cố định + bind value" --> H["Thực thi truy vấn tham số hóa"]
    G --> I["Nguy cơ injection cần xác minh"]
    H --> J["Giảm nguy cơ injection ở giá trị"]
```

**Lưu ý:** đồ thị này biểu diễn nguồn và sink đáng kiểm tra, không khẳng định tất cả request đều đi qua nhánh nguy hiểm. Một phát hiện tĩnh còn cần được đối chiếu với đường gọi, điều kiện và cách hoạt động thực tế của thư viện.

## 3. SQL thuần với JDBC: lỗi cơ bản và cách sửa

### 3.1. Ví dụ không an toàn: `Statement` và nối chuỗi

Giả sử endpoint nội bộ nhận `ownerId` để lấy đơn hàng:

```java
// Ví dụ cố ý không an toàn; dataSource đã được ứng dụng cấu hình.
public List<Long> findOrderIds(String ownerId) throws SQLException {
    String sql = "SELECT id FROM orders WHERE owner_id = '" + ownerId + "'";

    try (Connection connection = dataSource.getConnection();
         Statement statement = connection.createStatement();
         ResultSet result = statement.executeQuery(sql)) {
        List<Long> ids = new ArrayList<>();
        while (result.next()) {
            ids.add(result.getLong("id"));
        }
        return ids;
    }
}
```

Giá trị `ownerId` trở thành **một phần của cú pháp SQL**. Nếu nó xuất phát từ request và chưa được ràng buộc an toàn, người dùng có thể làm thay đổi điều kiện truy vấn thay vì chỉ cung cấp một ID. Đây là dấu hiệu quan trọng mà SAST nên phát hiện.

Tương tự, các API như `Statement.execute(...)` và `executeUpdate(...)` có thể là sink khi nhận SQL dựng động. Không nên chỉ quét `executeQuery(...)` vì những câu lệnh ghi dữ liệu cũng có thể bị ảnh hưởng.

### 3.2. Cách sửa: `PreparedStatement`

```java
public List<Long> findOrderIds(String ownerId) throws SQLException {
    String sql = "SELECT id FROM orders WHERE owner_id = ?";

    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setString(1, ownerId);

        try (ResultSet result = statement.executeQuery()) {
            List<Long> ids = new ArrayList<>();
            while (result.next()) {
                ids.add(result.getLong("id"));
            }
            return ids;
        }
    }
}
```

Placeholder `?` là vị trí **giá trị**. `setString(1, ownerId)` truyền giá trị như tham số chứ không ghép nó vào chuỗi câu lệnh. Cần dùng đúng kiểu setter (`setLong`, `setInt`, v.v.) và xử lý lỗi/giới hạn theo hợp đồng API.

Điểm quan trọng khi review SAST: `PreparedStatement` **không tự đảm bảo an toàn** nếu câu SQL được ghép một đoạn dữ liệu không tin cậy **trước khi** gọi `prepareStatement`:

```java
// Vẫn có vấn đề: cấu trúc SQL đã bị điều khiển trước khi prepare.
String sql = "SELECT * FROM orders WHERE status = '" + inputStatus + "'";
PreparedStatement statement = connection.prepareStatement(sql);
```

Vì vậy, rule chỉ kiểm tra xem có gọi `prepareStatement` hay không là quá yếu. Phải xem **chuỗi SQL đưa vào hàm đã được tạo như thế nào**.

### 3.3. Sử dụng `JdbcTemplate` đúng cách

Với Spring JDBC, nên truyền SQL cố định và đối số riêng:

```java
public List<Long> findOrderIds(String ownerId) {
    return jdbcTemplate.query(
        "SELECT id FROM orders WHERE owner_id = ?",
        (rs, rowNum) -> rs.getLong("id"),
        ownerId
    );
}
```

Ví dụ không an toàn vẫn có thể xảy ra dù dùng `JdbcTemplate`:

```java
// Không an toàn: query string phụ thuộc input trước khi gọi template.
String sql = "SELECT id FROM orders WHERE owner_id = '" + ownerId + "'";
return jdbcTemplate.queryForList(sql, Long.class);
```

**Đừng phân loại sink chỉ dựa trên tên class.** Một API Spring có nhiều overload; mức độ an toàn phụ thuộc việc SQL được cố định hay được dựng từ input và các đối số có được bind thật hay không.

## 4. JPQL/HQL không tự động chống injection

**JPQL (Jakarta Persistence Query Language)** truy vấn qua **entity và thuộc tính** thay vì trực tiếp qua tên bảng và cột. **HQL (Hibernate Query Language)** là ngôn ngữ truy vấn của Hibernate với các khả năng bổ sung. Cả hai có cú pháp truy vấn và điều kiện lọc; việc nối dữ liệu vào cú pháp vẫn gây rủi ro.

**Quy ước trong các ví dụ:** class Java `Order` được giả định ánh xạ bằng `@Entity(name = "PurchaseOrder")`; câu JPQL dùng tên entity `PurchaseOrder` để tránh nhầm với từ khóa `ORDER`. Đây chỉ là tên ánh xạ minh họa, không phải yêu cầu chung của Spring Data JPA.

### 4.1. Không an toàn: ghép vào `EntityManager.createQuery`

```java
public List<Order> findByOwner(String ownerId) {
    String jpql =
        "SELECT o FROM PurchaseOrder o WHERE o.ownerId = '" + ownerId + "'";

    return entityManager.createQuery(jpql, Order.class)
        .getResultList();
}
```

Nếu `ownerId` đến từ `@RequestParam` hoặc một nguồn bên ngoài, nó được đặt giữa dấu nháy trong chuỗi JPQL; đây là điểm cần xem xét injection, dù API cuối cùng là `createQuery` thay vì JDBC `Statement`.

### 4.2. An toàn hơn: named parameter và `setParameter`

```java
public List<Order> findByOwner(String ownerId) {
    return entityManager.createQuery(
            "SELECT o FROM PurchaseOrder o WHERE o.ownerId = :ownerId",
            Order.class
        )
        .setParameter("ownerId", ownerId)
        .getResultList();
}
```

Đây là **bind giá trị** vào placeholder `:ownerId`. Câu JPQL không bị thay đổi cấu trúc bởi giá trị input. Vẫn cần xác thực người gọi và lọc theo tenant/quyền sở hữu, không chỉ dựa vào tham số hóa.

Nếu dùng Hibernate session API, nguyên tắc tương tự: câu HQL dùng placeholder, rồi bind giá trị bằng API phù hợp. Cần kiểm tra phiên bản Hibernate/JPA và overload thực tế trước khi kết luận tự động từ tên phương thức.

### 4.3. Native query: quay lại quy tắc của SQL thuần

```java
// Không an toàn: SQL được dựng bằng nối chuỗi.
String sql = "SELECT * FROM orders WHERE owner_id = '" + ownerId + "'";
List<?> rows = entityManager.createNativeQuery(sql).getResultList();
```

Có thể chuyển sang bind positional parameter với API JPA phù hợp:

```java
Query query = entityManager.createNativeQuery(
    "SELECT * FROM orders WHERE owner_id = ?"
);
query.setParameter(1, ownerId);
List<?> rows = query.getResultList();
```

Cách viết placeholder cho native query có thể khác theo **JPA provider, driver và database**; phải kiểm tra đúng stack của dự án. `createNativeQuery` không tự biến chuỗi đã nối vào dạng an toàn.

| API | Trường hợp cần báo để review | Ví dụ an toàn hơn |
|---|---|---|
| JDBC `Statement` | Nhận SQL nối input | `PreparedStatement` với placeholders và setters |
| `JdbcTemplate` | SQL ghép từ biến rồi chuyển thẳng tới `query`/`update` | SQL cố định + đối số riêng |
| `EntityManager.createQuery` | JPQL/HQL tạo bằng nối chuỗi | `:name` + `setParameter` |
| `EntityManager.createNativeQuery` | Native SQL tạo bằng nối chuỗi | Bind giá trị với provider hỗ trợ |
| Hibernate session query APIs | HQL có input ghép vào cú pháp | Bind parameter và mô hình thư viện chính xác |

## 5. Spring Data JPA: những gì thường an toàn và những gì phải rà soát

### 5.1. Derived query method

Với Spring Data JPA, repository có thể định nghĩa:

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    List<Order> findByOwnerId(String ownerId);
    List<Order> findByStatusAndTenantId(String status, String tenantId);
}
```

Các phương thức **derived query** để framework xây điều kiện từ tên method và truyền giá trị như tham số thường giúp tránh việc lập trình viên tự nối chuỗi SQL/JPQL. Nhưng điều đó **không bảo đảm quyền truy cập đúng**: `findByOwnerId` chỉ an toàn về mặt xây giá trị, còn ai có quyền gọi nó để xem đơn nào vẫn là vấn đề phân quyền.

### 5.2. `@Query` với tham số rõ ràng

```java
public interface OrderRepository extends JpaRepository<Order, Long> {
    @Query("SELECT o FROM PurchaseOrder o WHERE o.ownerId = :ownerId " +
           "AND o.status = :status")
    List<Order> findMatching(
        @Param("ownerId") String ownerId,
        @Param("status") String status
    );
}
```

Đây là một JPQL **được định nghĩa tĩnh trong annotation**, với giá trị được bind vào tên tham số. Việc nối **các chuỗi hằng** trong annotation để trình bày câu dài trên nhiều dòng không tương đương việc nối input runtime. Trong triage SAST, cần phân biệt hai trường hợp này để tránh false positive.

Với `@Query(nativeQuery = true)`, truy vấn là SQL của database thay vì JPQL; vẫn phải dùng binding phù hợp và kiểm tra đúng dialect.

### 5.3. Repository tùy chỉnh có thể tạo lại lỗ hổng

Một dự án dùng Spring Data không tránh được lỗi nếu tự viết:

```java
@Repository
public class OrderSearchRepository {
    @PersistenceContext
    private EntityManager entityManager;

    public List<Order> findByStatus(String status) {
        String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = '" + status + "'";
        return entityManager.createQuery(jpql, Order.class).getResultList();
    }
}
```

SAST phải quét cả **custom repository, service, utility xây câu truy vấn và adapter** — không chỉ interface `JpaRepository`. Đặc biệt xem những phương thức nhận `String query`, `String whereClause` hoặc `String orderBy` từ lớp khác.

## 6. Truy vấn động: phân biệt *giá trị* và *cấu trúc*

**Bind parameter** bảo vệ phần **giá trị** trong câu SQL/JPQL. Nó thường **không áp dụng để thay tên bảng, tên cột, thuộc tính entity, toán tử, chiều sắp xếp hay toàn bộ câu `ORDER BY`**. Vì vậy “truy vấn động” cần được chia thành hai loại:

1. **Động ở giá trị:** ví dụ `status = :status`, `owner_id = ?`. Dùng parameter binding.
2. **Động ở cấu trúc:** ví dụ chọn thuộc tính sắp xếp, bảng dữ liệu hoặc toán tử. Dùng **allowlist cấu trúc đáng tin**, ánh xạ từ lựa chọn ngoài vào các hằng được lập trình viên định nghĩa, hoặc dùng query builder có cấu trúc phù hợp.

### 6.1. Không an toàn: đưa input thẳng vào `ORDER BY`

```java
// Ví dụ không an toàn, dù phần status được bind.
String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = :status " +
              "ORDER BY " + sortBy;

return entityManager.createQuery(jpql, Order.class)
    .setParameter("status", status)
    .getResultList();
```

`sortBy` đã trở thành **cú pháp truy vấn**, không phải giá trị. Gọi `setParameter("status", ...)` không xử lý phần này.

### 6.2. Dùng allowlist có giá trị cố định

```java
private static final Map<String, String> SORT_FIELDS = Map.of(
    "created", "o.createdAt",
    "total", "o.totalAmount",
    "id", "o.id"
);

public List<Order> search(String status, String requestedSort) {
    String sortExpression = SORT_FIELDS.get(requestedSort);
    if (sortExpression == null) {
        throw new IllegalArgumentException("Unsupported sort field");
    }

    String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = :status " +
                  "ORDER BY " + sortExpression + " ASC";

    return entityManager.createQuery(jpql, Order.class)
        .setParameter("status", status)
        .getResultList();
}
```

Input chỉ dùng để **chọn một hằng được tin cậy**. Nếu yêu cầu sắp xếp giảm dần, nên ánh xạ riêng một lựa chọn hợp lệ `ASC/DESC`; không thêm raw text từ request vào cuối query. Allowlist phải được review khi entity/schema thay đổi. Không nên dựa vào cách “loại bỏ vài ký tự đặc biệt” để biến tên cột tùy ý thành an toàn.

### 6.3. Criteria API: xây cấu trúc bằng API thay vì nối chuỗi

JPA Criteria API có thể dùng để tạo điều kiện động mà vẫn giữ giá trị dưới dạng biểu thức/parameter:

```java
public List<Order> findOrders(String status, String ownerId) {
    CriteriaBuilder cb = entityManager.getCriteriaBuilder();
    CriteriaQuery<Order> cq = cb.createQuery(Order.class);
    Root<Order> order = cq.from(Order.class);

    Predicate byStatus = cb.equal(order.get("status"), status);
    Predicate byOwner = cb.equal(order.get("ownerId"), ownerId);
    cq.select(order).where(cb.and(byStatus, byOwner));

    return entityManager.createQuery(cq).getResultList();
}
```

Ở đây, `status` và `ownerId` được dùng làm **giá trị** trong biểu thức criteria. Dự án có thể dùng **JPA metamodel** để tránh chuỗi tên thuộc tính cố định; nếu cho người dùng nhập tên thuộc tính để gọi `root.get(userField)`, vẫn phải kiểm soát allowlist, tác động nghiệp vụ và độ phức tạp truy vấn. Criteria API **không tự động giải quyết mọi sai sót về quyền hoặc hiệu năng**.

### 6.4. `IN`, `LIKE` và phân trang

- **`IN`:** không nối danh sách ID thành `"IN (" + ids + ")"`. Dùng cơ chế bind collection của JPA/driver hoặc query builder hỗ trợ collection. Xem giới hạn số phần tử và trường hợp danh sách rỗng.
- **`LIKE`:** bind từ khóa tìm kiếm dưới dạng tham số; nếu `%` và `_` phải được hiểu là ký tự bình thường, áp dụng quy tắc escape wildcard phù hợp database. **Bind parameter ngăn injection**, còn escape wildcard kiểm soát **ngữ nghĩa tìm kiếm** — hai việc khác nhau.
- **LIMIT/OFFSET/pagination:** sử dụng API phân trang như `setMaxResults`, `setFirstResult` hoặc Spring Data `Pageable`; kiểm tra giới hạn tối đa và thứ tự sắp xếp cho dữ liệu nhạy cảm.
- **Tên bảng/cột và mệnh đề SQL đặc thù:** nếu phải động, chọn từ cấu trúc nội bộ đã được phép; không chấp nhận raw SQL fragment từ HTTP.

Đoạn nối chuỗi **không phải lúc nào cũng nguy hiểm**: nối hai đoạn SQL/JPQL **hằng số do ứng dụng kiểm soát** có thể là một cách dựng query hợp lệ. SAST nên theo dõi **nguồn của phần động**, không coi mọi dấu `+` là injection.

## 7. Đường đi liên tầng của một cảnh báo SAST

Một ứng dụng Spring phổ biến có nhiều lớp:

```java
@RestController
@RequestMapping("/api/orders")
class OrderController {
    private final OrderService service;

    OrderController(OrderService service) {
        this.service = service;
    }

    @GetMapping("/search")
    List<Order> search(@RequestParam String status) {
        return service.searchByStatus(status);
    }
}
```

Giả sử service gọi repository tự dựng JPQL:

```java
@Service
class OrderService {
    private final OrderSearchRepository repository;

    OrderService(OrderSearchRepository repository) {
        this.repository = repository;
    }

    List<Order> searchByStatus(String status) {
        return repository.search(status);
    }
}

@Repository
class OrderSearchRepository {
    @PersistenceContext
    private EntityManager em;

    List<Order> search(String status) {
        String jpql = "SELECT o FROM PurchaseOrder o WHERE o.status = '" + status + "'";
        return em.createQuery(jpql, Order.class).getResultList();
    }
}
```

Một công cụ có khả năng phân tích liên thủ tục cần nhận ra:

```mermaid
flowchart LR
    A["@RequestParam status<br/>source"] --> B["Controller.search"]
    B --> C["Service.searchByStatus"]
    C --> D["Repository.search"]
    D --> E["Nối status vào JPQL"]
    E --> F["EntityManager.createQuery<br/>sink"]
```

Lưu ý `<br/>` trong sơ đồ chỉ là ký hiệu xuống dòng của Mermaid; không phải cú pháp Java. Tùy rule và phiên bản, công cụ có thể không theo được tất cả lời gọi. **Call graph** nối các hàm, **data flow/taint** theo giá trị qua tham số và biến, còn **control-flow analysis** xem có nhánh validate hoặc thoát sớm ảnh hưởng đường đi không.

### 7.1. Dấu hiệu cần ưu tiên đọc trong cảnh báo

| Dấu hiệu | Câu hỏi kiểm tra |
|---|---|
| `@RequestParam` / `@RequestBody` | Input có thể được người gọi kiểm soát không? |
| `StringBuilder`, `String.format`, phép nối `+` | Có biến không tin cậy trong phần cú pháp query không? |
| Custom repository/query builder | Hàm nào thực sự tạo chuỗi cuối cùng? |
| `createQuery` hoặc `createNativeQuery` | Nó nhận JPQL hay SQL? Nội dung argument có phải hằng không? |
| `setParameter` hoặc `PreparedStatement` | Bind giá trị nào? Có phần cú pháp nào đã bị nối trước đó? |
| Dynamic `ORDER BY`/`WHERE` | Input chọn từ allowlist hay cung cấp đoạn cấu trúc trực tiếp? |
| Guard về vai trò/tenant | Kiểm tra quyền có đúng và chạy trước sink không? |

## 8. Viết rule Semgrep để nhận diện vị trí cần rà soát

**Semgrep** hỗ trợ pattern theo cú pháp và, tùy bộ quy tắc/chế độ/ngôn ngữ, có thể phân tích **taint**. Quy tắc dưới đây cố tình chỉ **định vị các API tạo hoặc thực thi query**, hữu ích cho review thủ công nhưng không tự phân biệt hằng số và chuỗi nguy hiểm:

```yaml
rules:
  - id: java-review-dynamic-query-entrypoints
    languages: [java]
    severity: WARNING
    message: Kiểm tra nguồn của SQL/JPQL và cách bind tham số.
    pattern-either:
      - pattern: $EM.createQuery($QUERY)
      - pattern: $EM.createQuery($QUERY, $TYPE)
      - pattern: $EM.createNativeQuery($QUERY)
      - pattern: $EM.createNativeQuery($QUERY, $TYPE)
      - pattern: $ST.executeQuery($QUERY)
```

Giả sử rule được lưu trong `rules/java-query-review.yml`, có thể quét từ gốc repository:

```bash
semgrep scan --config rules/java-query-review.yml --json --output semgrep-java-queries.json .
```

**Cần hiểu kết quả đúng cách:** rule dạng pattern này sẽ bắt cả câu query cố định, các câu đã tham số hóa và đoạn mã trong phạm vi được cấu hình. Đây là **“review entry point”** chứ không phải báo cáo “tất cả đều SQL Injection”. Nó cũng có thể không bắt các overload khác, API Hibernate cụ thể, `JdbcTemplate`, `Statement.executeUpdate` hoặc các wrapper tự định nghĩa. Khi dùng trên dự án thật, quản lý phiên bản Semgrep/rule, test rule với code mẫu dương tính và âm tính, bổ sung các overload phù hợp.

### 8.1. Taint rule: tìm đường source–sink

Một bước tiến là khai báo đầu vào HTTP là **source** và nơi tạo truy vấn là **sink**. Ví dụ **minh họa, chưa phải bộ phát hiện đầy đủ**:

```yaml
rules:
  - id: java-request-to-jpa-query-review
    languages: [java]
    mode: taint
    severity: ERROR
    message: Dữ liệu request có thể ảnh hưởng chuỗi JPQL/SQL; cần xác minh.
    pattern-sources:
      - pattern: $REQ.getParameter(...)
    pattern-sinks:
      - pattern: $EM.createQuery($QUERY)
      - pattern: $EM.createNativeQuery($QUERY)
```

Rule mẫu có những giới hạn đáng chú ý: chưa nhận `@RequestParam` thông qua binding Spring MVC, chưa xét các overload, chưa phân biệt tham số được truyền vào một **câu JPQL hằng** với việc dựng câu JPQL động, chưa hiểu mọi sanitizer/wrapper và đường đi đa phương thức. Nó chỉ nêu **một giả thuyết luồng dữ liệu để review**. Khi cần, bổ sung *model nguồn, sink, propagation, focus metavariable và ràng buộc theo framework* theo khả năng phiên bản công cụ hiện tại; không được tùy tiện xem một hàm tên `sanitize` là an toàn cho mọi sink.

### 8.2. Bộ mẫu kiểm tra rule

| Trường hợp | Đầu ra mong muốn của rule chuyên SQLi | Lý do |
|---|---|---|
| `Statement.executeQuery("..." + httpInput)` | Cảnh báo | Input ảnh hưởng trực tiếp SQL |
| `createQuery("... '" + status + "'")` | Cảnh báo | Input ảnh hưởng cú pháp JPQL |
| `createNativeQuery(sqlFromRequest)` | Cảnh báo/needs review | Phụ thuộc đường truyền dữ liệu tới chuỗi |
| `createQuery("... :status").setParameter("status", status)` | Không kết luận injection từ input này | Giá trị được bind |
| `@Query("... :status")` + `@Param` | Không kết luận injection từ tham số giá trị | Query được định nghĩa cố định |
| `ORDER BY` nối một giá trị allowlist hằng | Có thể cần review, không tự coi là lỗ hổng | Cấu trúc được chọn từ tập đáng tin |
| Query cố định không có input | Có thể hiện trong rule review-entrypoint, không phải finding SQLi | Không có nguồn không tin cậy |

Đừng ép một rule duy nhất hoàn hảo ở mọi dự án. Có thể tách **rule rà soát API nguy hiểm**, **rule taint injection**, và **rule kiểm soát truy vấn động đặc thù của codebase** để dễ hiểu mức tin cậy.

## 9. CodeQL: phân tích đường đi qua Spring controller, service và repository

**CodeQL** có thể hỗ trợ truy vấn các quan hệ cú pháp/ngữ nghĩa và đường dữ liệu trong Java/Kotlin theo mô hình được cung cấp. Với trường hợp SQL/JPQL, phân tích thường cần xác định nguồn đầu vào, truyền qua các hàm trung gian, điểm dựng query và sink có liên quan.

Quy trình khái niệm:

```text
Checkout commit đang cần kiểm tra
  -> Tạo CodeQL database với cấu hình build/ngôn ngữ đúng
  -> Chạy query suite bảo mật đã phê duyệt
  -> Thu SARIF hoặc báo cáo kèm vị trí và data-flow path (nếu có)
  -> Xác minh source -> service -> repository -> sink
  -> Xem guard, parameterization, driver/provider và khả năng thực thi
  -> Ghi kết luận và bổ sung regression test
```

Khi đọc kết quả:

- **Source:** Có thật sự là `@RequestParam`, JSON body hoặc nguồn ngoài mà người gọi điều khiển?
- **Path:** Đường đi có qua wrapper, helper dựng `whereClause`, `StringBuilder`, builder hoặc callback không?
- **Sink:** API thực thi query thuộc JDBC, JPQL/HQL hay native SQL? Model đã hiểu đúng overload chưa?
- **Sanitizer/barrier:** Parameter binding nằm ở chỗ nào? Chuỗi đưa vào `prepareStatement`/`createQuery` đã chứa phần động nguy hiểm chưa?
- **Feasibility:** Route có được đăng ký, có điều kiện truy cập, tài khoản/tenant nào có thể gọi?
- **Impact:** Dữ liệu gì có thể lộ hoặc thay đổi? Có kiểm tra quyền truy cập sau khi bind tham số?

CodeQL không tự biết mọi thư viện nội bộ hay trình tạo truy vấn tùy chỉnh. Nếu thiếu mô hình, đường data flow có thể **đứt**; nếu mô hình quá rộng, có thể báo một đường đi không khả thi. Không có cảnh báo không có nghĩa là toàn bộ SQL/JPQL đều được bảo vệ.

Đối với GitHub code scanning hoặc CodeQL CLI, cần chọn **phiên bản hành động/CLI và query pack phù hợp với môi trường đang chạy**, không giả định một lệnh hay bộ truy vấn cố định cho mọi repository. Lưu phiên bản công cụ, ngôn ngữ, cấu hình build và scope kèm báo cáo.

## 10. Phân biệt false positive, false negative và vấn đề thật

| Quan sát | Khả năng diễn giải | Bằng chứng phải kiểm tra |
|---|---|---|
| Rule pattern thấy `createQuery("SELECT ...")` | Cảnh báo quá rộng | Query là hằng số; dữ liệu có được bind không? |
| Báo `@Query` với chuỗi hằng nối nhiều dòng | Có thể false positive | Chỉ nối literal ở compile time hay có input runtime? |
| `createQuery` dùng `:status` và `setParameter` | Có thể an toàn về injection giá trị | Không còn đoạn cú pháp động khác? Provider có bind đúng? |
| `PreparedStatement` nhận chuỗi đã chứa input | **Vẫn có nguy cơ** | SQL bị dựng ra sao trước `prepareStatement`? |
| Query tạo từ allowlist `ORDER BY` | Có thể là false positive của rule quá rộng | Allowlist cố định, nhánh ngoài tập bị từ chối? |
| Không có cảnh báo ở custom repository | Có thể false negative | API sink có được model? Lời gọi có bị thiếu cạnh? |
| API trả lỗi nhưng không lộ SQL | Không chứng minh đã an toàn | Kiểm tra đường đi mã, tham số hóa, quyền và trạng thái dữ liệu |
| SAST thấy đường source–sink | Giả thuyết nguy cơ đáng xem | Input nào, điều kiện chạy, query thật và phạm vi tác động |

### 10.1. Quy trình triage thực tế

1. **Đọc nguyên cảnh báo:** rule/query ID, commit, file/dòng, đoạn code, source/sink và mô hình/framework.
2. **Lần theo dữ liệu:** từ Controller/consumer tới Service rồi Repository; đánh dấu nơi concat, format hoặc tạo phần SQL.
3. **Phân loại phần động:** giá trị được bind, hay cấu trúc truy vấn được ghép từ input? Nếu là tên cột/bảng/sort, có allowlist chính xác?
4. **Kiểm tra mọi nhánh liên quan:** guard có được thực thi trước sink, có return/throw để dừng đường nguy hiểm không?
5. **Đánh giá rủi ro:** tài sản, quyền cần có, endpoint được phơi bày, loại thao tác đọc/ghi và kiểm soát bổ sung.
6. **Xác minh trong môi trường được phép:** code review, test đơn vị/integration; DAST hoặc API test nếu phù hợp, với dữ liệu tổng hợp.
7. **Đóng vòng:** sửa nguồn gốc, thêm regression test, quét lại đúng commit; suppression hẹp có lý do, owner và thời hạn.

**Severity do công cụ gán** không đồng nghĩa **mức rủi ro kinh doanh** hay **lỗ hổng đã được khai thác**. Với lỗ hổng chưa xác minh, dùng `NEEDS_REVIEW`; với test không chạy được do thiếu môi trường/dữ liệu, dùng `BLOCKED`, không ghi `PASS`.

## 11. Những rủi ro SAST dễ bỏ qua nếu chỉ tìm dấu `+`

### 11.1. Truy vấn sinh ở helper, nối muộn tại repository

```java
String filter = buildFilter(request.getParameter("status"));
String query = BASE_QUERY + filter;
entityManager.createNativeQuery(query).getResultList();
```

Phải xem `buildFilter` có trả **đoạn SQL dựng từ input** hay chỉ chọn câu hằng đã được review. Một rule chỉ phát hiện nối chuỗi trực tiếp tại `createNativeQuery(...)` có thể bỏ sót.

### 11.2. Dữ liệu lưu trong database rồi được dùng lại

Dữ liệu ban đầu có thể đi qua request, được lưu thành tên báo cáo/filter rồi ở một luồng khác được đưa vào SQL động. Đây là dạng **second-order injection** có thể khó thấy nếu SAST chỉ gắn taint cho biến request ở cùng một phương thức. Giá trị đọc lại từ database **không tự động đáng tin** chỉ vì nằm trong cơ sở dữ liệu. Cần xác định vòng đời và nguồn gốc của nó.

### 11.3. `String.format`, `StringBuilder` và query DSL tùy chỉnh

Các phép ghép không nhất thiết dùng toán tử `+`:

```java
String sql = String.format(
    "SELECT * FROM orders WHERE owner_id = '%s'", ownerId);
entityManager.createNativeQuery(sql).getResultList();
```

`StringBuilder.append`, template engine và wrapper nội bộ cũng có thể xây query; một rule bắt literal `+` sẽ không nhìn thấy đủ. Ngược lại, nối các **đoạn hằng nội bộ** có thể hoàn toàn bình thường. SAST cần data flow và model của bộ dựng truy vấn, không chỉ tìm từ khóa.

### 11.4. Injection không đồng nghĩa authorization

Một query tham số hóa có thể **hoàn toàn an toàn về cú pháp** nhưng vẫn trả mọi đơn hàng nếu thiếu điều kiện `tenantId` hoặc `ownerId`:

```java
// Có bind tham số, nhưng cần kiểm tra quyền xem đơn hàng này.
Order order = entityManager.createQuery(
    "SELECT o FROM PurchaseOrder o WHERE o.id = :id", Order.class
).setParameter("id", requestedOrderId).getSingleResult();
```

Không được kết luận “đã bảo mật” chỉ vì không có SQL Injection. Kiểm thử IDOR/BOLA phải xác minh khách A không đọc/sửa được đơn của B và các ranh giới tenant được thực thi.

## 12. Kiểm chứng bằng DAST và kiểm thử API trên staging

**DAST** quan sát ứng dụng đang chạy, có thể giúp phát hiện một số dạng injection, phản hồi lỗi hoặc rò rỉ dữ liệu. Tuy nhiên **ZAP Baseline** chủ yếu thu thập và phân tích thụ động; không tự bảo đảm đã kiểm tra mọi đầu vào, luồng đã xác thực hoặc lỗi truy vấn động. Kiểm thử chủ động phải giới hạn vào môi trường **được phép**, có dữ liệu tổng hợp và cơ chế reset.

### 12.1. Tạo dữ liệu thử không dùng khách hàng thật

Ví dụ môi trường staging có:

- `customer-a` thuộc `tenant-blue`, sở hữu `order-a`.
- `customer-b` cùng tenant, sở hữu `order-b`.
- `customer-c` thuộc `tenant-red`, sở hữu `order-c`.
- Các chuỗi trạng thái `created`, `paid`, `cancelled`, và một giá trị không hợp lệ dùng để kiểm tra validation.

Tất cả ID và token là **fixture môi trường thử**, không lấy từ production. Không đưa session cookie, token hay PII thật vào log hoặc báo cáo scan.

### 12.2. Kịch bản kiểm thử có oracle cụ thể

```gherkin
Feature: Tìm kiếm đơn hàng an toàn

  Scenario: Tìm kiếm theo trạng thái hợp lệ
    Given tài khoản A đã đăng nhập trên staging
    When A yêu cầu danh sách đơn có status "created"
    Then API trả kết quả hợp lệ trong phạm vi A được phép xem

  Scenario: Dữ liệu trạng thái không hợp lệ
    Given tài khoản A đã đăng nhập
    When A gửi status không thỏa hợp đồng API
    Then API từ chối hoặc xử lý theo quy tắc validation đã công bố
    And phản hồi không chứa SQL, JPQL, stack trace hay secret nội bộ
    And không xuất hiện thay đổi dữ liệu ngoài hợp đồng

  Scenario: Không được truy cập đơn của người khác
    Given đơn order-b thuộc tài khoản B
    When A yêu cầu chi tiết order-b
    Then API từ chối theo chính sách phân quyền
    And không trả thông tin riêng tư của order-b
```

Những ca trên cần hiện thực thành test HTTP có kiểm tra trạng thái database trước/sau ở thao tác có thể ghi. Chỉ kiểm tra status code hoặc chỉ thấy **không có thông báo lỗi SQL** là **chưa đủ chứng minh không tồn tại injection**.

### 12.3. Dùng OWASP ZAP đúng vai trò

Với môi trường staging được phép:

```bash
docker run --rm \
  -v "$PWD:/zap/wrk/:rw" \
  ghcr.io/zaproxy/zaproxy:stable \
  zap-baseline.py -t https://staging.example.test -r zap-report.html
```

URL chỉ là ví dụ. Baseline không thay thế kiểm thử API/JPA có dữ liệu và vai trò phù hợp. Nếu chạy ZAP active scan, cần có phép thử được phê duyệt, giới hạn thời gian/tốc độ, credential test và vùng endpoint được phép; một số phép quét có thể tạo tải hoặc thay đổi trạng thái. Quét xong phải bảo vệ request/response, làm sạch token và giới hạn quyền truy cập artifact.

## 13. Tích hợp vào CI/CD và thiết kế điều kiện chặn

Nhóm có thể kết hợp kiểm tra nhanh trên pull request với phân tích chuyên sâu và test động:

```mermaid
flowchart TD
    A["Pull request Java/Spring"] --> B["Compile, unit tests và Semgrep"]
    B --> C["Phân loại phát hiện query mới"]
    C --> D{"Có lỗi mức chặn đã xác minh?"}
    D -- Có --> E["Sửa code: bind/allowlist + regression test"]
    E --> A
    D -- Không --> F["CodeQL hoặc phân tích sâu theo chính sách"]
    F --> G["Deploy staging với synthetic fixtures"]
    G --> H["API security tests và ZAP trong phạm vi"]
    H --> I{"Đạt security criteria?"}
    I -- Không --> E
    I -- Có --> J["Tổng hợp bằng chứng và phê duyệt phát hành"]
```

| Job | Phạm vi và mục tiêu | Bằng chứng cần ghi | Trường hợp không đạt |
|---|---|---|---|
| `sast-pr` | Java/Spring source, rule/query đã pin phiên bản | Rule ID, file, commit, dữ liệu source–sink nếu có | Tool lỗi hoặc phát hiện thuộc chính sách chặn |
| `deep-analysis` | CodeQL/data flow cho JDBC, JPQL, query builders | SARIF/đường phân tích, phiên bản query và build | Không tạo được database hoặc thiếu phạm vi bắt buộc |
| `security-tests` | Unit/integration tests cho bind, allowlist và phân quyền | Kết quả test, fixture version, assertion | Test thất bại hoặc chưa chạy được |
| `dast-staging` | Ứng dụng đã deploy, endpoint được phép, account tổng hợp | Báo cáo HTTP đã redact, URL, build, kịch bản | Không vào được môi trường hoặc không có xác thực test |
| `release-gate` | Phát hiện đã triage, ngoại lệ, test bắt buộc | `PASS/FAIL/BLOCKED/NEEDS_REVIEW` theo chính sách | Thiếu bằng chứng, lỗ hổng chưa xử lý, ngoại lệ hết hạn |

**Không dùng một quy tắc “mọi `createQuery` đều làm build fail”**: điều này gây nhiều cảnh báo sai và dễ tạo hành vi tắt rule. Thay vào đó, nên có **rule rà soát** cho API nhạy cảm, **rule source–sink/taint** cho phát hiện nguy cơ và **gate** dựa trên mức rủi ro, độ tin cậy, trạng thái xác minh và yêu cầu nghiệm thu đã định.

### 13.1. Baseline và ngoại lệ có kiểm soát

Repository lâu năm có thể có nhiều vị trí query động cũ. Ghi baseline theo commit và bộ quy tắc để xác định **phát hiện mới**; không xem lỗi cũ là đã được chấp nhận rủi ro. Với vấn đề quan trọng, cần owner và kế hoạch xử lý riêng. Nếu một rule báo sai do query lấy từ tập hằng, suppression cần ghi **rule ID, vị trí, lý do, bằng chứng allowlist, người duyệt và ngày xem lại**. Tránh bỏ toàn bộ rule nhằm tạo pipeline xanh giả.

### 13.2. Những thuộc tính phải lưu để tái hiện

Ít nhất ghi: `commit SHA`, phiên bản JDK/Spring/Hibernate/JPA provider, phiên bản Semgrep/CodeQL/query pack, rule configuration, module đã quét, môi trường staging, test fixture, URL/API trong phạm vi và trạng thái triage. Nếu job bỏ qua một module hoặc không build được CodeQL database, phải phản ánh rõ **khoảng trống bao phủ**, không biến thành “0 findings”.

## 14. Bài thực hành: đánh giá repository có truy vấn động

Một nhóm xây API Spring để tìm đơn hàng theo trạng thái và sắp xếp. Reviewer thấy:

```java
public List<Order> search(String status, String sortField) {
    String jpql = "SELECT o FROM PurchaseOrder o " +
                  "WHERE o.status = '" + status + "' " +
                  "ORDER BY o." + sortField;

    return entityManager.createQuery(jpql, Order.class).getResultList();
}
```

**Nhiệm vụ:**

1. Chỉ ra **hai điểm khác nhau** mà dữ liệu từ request có thể thay đổi câu JPQL.
2. Nêu vì sao `setParameter("status", status)` **chỉ khắc phục phần status** nếu vẫn giữ `"ORDER BY o." + sortField`.
3. Sửa code bằng **named parameter** cho `status` và **allowlist cố định** cho thuộc tính sắp xếp; nếu cần tạo Criteria API, giải thích ý nghĩa từng thành phần.
4. Thiết kế tối thiểu bốn ca test: status hợp lệ, status không hợp lệ, sort field ngoài allowlist, tài khoản không được xem đơn người khác.
5. Chọn một rule Semgrep để tìm API cần review và mô tả cách xác minh cảnh báo CodeQL nếu nó báo đường source–sink.
6. Nêu bằng chứng cần lưu trong CI để phân biệt `PASS`, `FAIL` và `BLOCKED`.

### 14.1. Hướng giải

`status` được nối vào **giá trị trong cú pháp JPQL**; `sortField` được nối trực tiếp vào **tên thuộc tính trong ORDER BY**. Cả hai phải được kiểm soát theo cách phù hợp:

```java
private static final Map<String, String> ALLOWED_SORT = Map.of(
    "created", "o.createdAt",
    "total", "o.totalAmount"
);

public List<Order> search(String status, String requestedSort) {
    String sortField = ALLOWED_SORT.get(requestedSort);
    if (sortField == null) {
        throw new IllegalArgumentException("Unsupported sort field");
    }

    String jpql = "SELECT o FROM PurchaseOrder o " +
                  "WHERE o.status = :status ORDER BY " + sortField;

    return entityManager.createQuery(jpql, Order.class)
        .setParameter("status", status)
        .getResultList();
}
```

Để hoàn thiện sản phẩm còn cần **kiểm tra role/tenant/ownership, kiểm tra status hợp lệ, phân trang và xử lý lỗi HTTP**. Việc tạo query an toàn về cú pháp không thay thế các kiểm soát bảo mật và nghiệp vụ khác.

## 15. Checklist triage truy vấn SQL/JPQL trong Java/Spring

- [ ] Truy vấn là **JDBC SQL**, **JPQL/HQL** hay **native SQL**? Xác định đúng provider và overload.
- [ ] Source nào không tin cậy: `@RequestParam`, body, header, message, dữ liệu đọc lại từ nơi lưu trữ?
- [ ] Dữ liệu qua Controller → Service → Repository như thế nào? Có wrapper/alias/query builder không?
- [ ] SQL/JPQL có được xây bằng `+`, `String.format`, `StringBuilder`, template hoặc fragment động?
- [ ] Giá trị đầu vào đã được bind bằng `PreparedStatement`, `JdbcTemplate` args, `setParameter` hoặc API tương đương chưa?
- [ ] Có nối **giá trị** vào query **trước** `prepareStatement` hoặc `createQuery` không?
- [ ] Thành phần động là **tên cột/bảng, `ORDER BY`, mệnh đề**? Có mapping/allowlist cấu trúc đáng tin không?
- [ ] Rule có phân biệt query hằng với input runtime, JPQL với native SQL, và các API Spring/Hibernate đặc thù không?
- [ ] Đã kiểm tra false positive/negative dựa trên source–sink, điều kiện chạy và mô hình framework chưa?
- [ ] Các ca test trên staging dùng dữ liệu/tài khoản tổng hợp, có oracle cho giá trị sai và phân quyền chéo?
- [ ] Báo cáo SAST/DAST có commit, tool/rule version, phạm vi, kết quả retest và đã che secret/PII không?
- [ ] CI báo `BLOCKED` khi quét không thực hiện được, không hiểu thành `PASS` hoặc `0 findings`?

## 16. Tổng kết

**Phát hiện truy vấn SQL, JPQL và truy vấn động không an toàn** đòi hỏi hiểu cả **cách dựng truy vấn** lẫn **nguồn gốc dữ liệu**. JDBC `Statement`, Spring `JdbcTemplate`, JPA `EntityManager` và Spring Data repository đều có cách dùng phù hợp; nguy cơ xuất hiện khi đầu vào không tin cậy bị ghép thành **cú pháp thực thi**, kể cả trước khi gọi một API tên là “prepared” hoặc “ORM”.

Trong **DEVSECOPS_SAST_DAST**, dùng **Semgrep** để tìm cấu trúc và đường đi đáng rà soát, **CodeQL** để phân tích quan hệ luồng dữ liệu phù hợp với model, sau đó xác minh bằng review và **DAST/API test** trên staging có quyền truy cập phù hợp. Khắc phục bằng **parameter binding cho giá trị**, **allowlist cho cấu trúc động**, **kiểm tra phân quyền** và **regression test**; lưu bằng chứng vào CI/CD, xử lý cảnh báo sai minh bạch và không đánh đồng một lượt quét không có cảnh báo với việc ứng dụng đã an toàn.
