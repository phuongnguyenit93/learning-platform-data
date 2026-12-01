# JPQL injection: khi truy vấn ORM bị điều khiển bởi dữ liệu không tin cậy

> **Chương:** ORM và HQL  
> **Bài học:** JPQL injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu các lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi module bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **JPQL và HQL** trong tầng truy cập dữ liệu của ứng dụng Java.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích JPQL injection và lý do **dùng JPA/Hibernate không mặc nhiên loại bỏ injection**.
2. Phân biệt JPQL, HQL, native SQL và Criteria API theo cách chúng nhận **cấu trúc truy vấn** và **giá trị tham số**.
3. Nhận ra source, đường đi dữ liệu và sink, kể cả JPQL được ghép ở helper, repository, job và stored data.
4. Sửa truy vấn dễ bị injection bằng `TypedQuery`, `setParameter`, named query hoặc Criteria API.
5. Giới hạn tên thuộc tính, hướng sắp xếp, projection và toán tử động bằng **allowlist theo nghiệp vụ**.
6. Thiết kế test chứng minh dữ liệu được giữ làm giá trị, cấu trúc truy vấn không bị sửa trái phép và phân quyền trên đối tượng vẫn được bảo đảm.

## 1. JPQL là gì và injection xảy ra ở đâu?

**JPQL (Java Persistence Query Language)** là ngôn ngữ truy vấn mức đối tượng trong Jakarta Persistence/JPA. Thay vì viết trực tiếp tên bảng và cột vật lý như SQL, JPQL tham chiếu **entity, thuộc tính và quan hệ** được mapping trong lớp Java.

Ví dụ giả định có entity `Customer` với các thuộc tính `id`, `email`, `tenantId`:

```jpql
SELECT c
FROM Customer c
WHERE c.email = :email
```

Trong truy vấn này:

- `Customer` là **tên entity**, không nhất thiết trùng tên bảng.
- `c.email` là **thuộc tính** của entity, không nhất thiết trùng tên cột SQL.
- `:email` là **named parameter** để truyền một giá trị.
- JPA provider (ví dụ Hibernate) phân tích JPQL và chuyển thành truy vấn SQL tương ứng.

**JPQL injection** xảy ra khi ứng dụng đưa dữ liệu không tin cậy vào **văn bản hoặc cấu trúc** JPQL theo cách làm dữ liệu được phân tích như một phần của ngôn ngữ truy vấn, thay vì một giá trị độc lập.

Một nhận định quan trọng: **JPA có API bind parameter an toàn nhưng cũng cung cấp API thực thi truy vấn được tạo từ string**. Nếu lập trình viên tự nối dữ liệu bên ngoài vào `createQuery(...)`, ORM vẫn có thể bị injection.

## 2. Phân biệt JPQL, HQL, native SQL và Criteria API

| Cách truy vấn | Ngôn ngữ/cấu trúc | Điểm cần bảo vệ |
|---|---|---|
| **JPQL** | Chuỗi truy vấn theo entity và thuộc tính của JPA | Không nối input vào chuỗi; dùng `setParameter` cho giá trị |
| **HQL** | Hibernate Query Language, hỗ trợ JPQL và các mở rộng riêng của Hibernate tùy phiên bản | Áp cùng nguyên tắc; kiểm tra cú pháp/tính năng đặc thù Hibernate |
| **Native SQL** | SQL trực tiếp gửi tới DBMS thông qua ORM/JDBC | Prepared/bind parameters của provider/driver; allowlist identifier động |
| **JPA Criteria API** | Đối tượng tạo cây biểu thức truy vấn có kiểu | Giá trị là parameter/expression; vẫn allowlist thuộc tính, hàm và cấu trúc do caller chọn |
| **Spring Data derived query** | Method name được framework biến thành truy vấn theo mô hình cố định | Thường an toàn ở vị trí giá trị; vẫn xem xét Sort, `@Query`, specification/raw query |
| **Named query** | Truy vấn được khai báo sẵn bằng `@NamedQuery` hoặc cấu hình | Bind giá trị; không nối input tạo câu truy vấn mới |

JPQL/HQL injection có bản chất tương tự SQL injection: **dữ liệu không tin cậy thay đổi logic query**. Nhưng chúng không hoàn toàn giống nhau ở cấp cú pháp. Một đoạn SQL thuần không nhất thiết là JPQL hợp lệ, vì JPQL hoạt động với entity, thuộc tính, join và biểu thức mà JPA provider hỗ trợ.

Khả năng khai thác còn phụ thuộc provider, dialect, phiên bản, quyền DB, entity mapping và chức năng mà ứng dụng cho phép. Không nên mặc định mọi lỗi JPQL đều dẫn đến chạy lệnh SQL thứ hai hoặc thực thi lệnh hệ điều hành.

## 3. Ví dụ nguyên nhân: nối chuỗi vào JPQL

Xét một repository tìm khách hàng theo email.

### 3.1. Cách không an toàn

```java
public List<Customer> findByEmailUnsafe(
        EntityManager em, String emailFromRequest) {

    String jpql =
        "SELECT c FROM Customer c WHERE c.email = '" +
        emailFromRequest + "'";

    return em.createQuery(jpql, Customer.class)
             .getResultList();
}
```

Với email thông thường `alice@example.test`, câu truy vấn được tạo trông hợp lệ:

```jpql
SELECT c FROM Customer c
WHERE c.email = 'alice@example.test'
```

Nhưng khi một chuỗi từ request chứa dấu nháy hoặc biểu thức có nghĩa với JPQL, text sau khi ghép có thể không còn là **điều kiện so sánh email duy nhất**. Ví dụ minh họa trong bài học:

```text
' OR '1'='1
```

Nếu ghép theo code trên, phần điều kiện có thể trở thành dạng:

```jpql
WHERE c.email = '' OR '1'='1'
```

Đây là ví dụ **khái niệm** về việc một giá trị có thể tạo thêm điều kiện logic. Cú pháp được chấp nhận và tác động thực tế cần xác minh bằng phiên bản JPQL/HQL provider đang sử dụng, trên môi trường kiểm thử được phép. Không nên suy luận khả năng khai thác thực tế chỉ từ một ví dụ ký tự.

**Vấn đề nằm ở phép ghép chuỗi**: provider nhận toàn bộ `jpql` như văn bản ngôn ngữ truy vấn. ORM không biết phần nào trong chuỗi vốn được lập trình viên dự định là dữ liệu người dùng.

### 3.2. Cách an toàn với named parameter

```java
public List<Customer> findByEmail(
        EntityManager em, String emailFromRequest) {

    String jpql =
        "SELECT c FROM Customer c WHERE c.email = :email";

    return em.createQuery(jpql, Customer.class)
             .setParameter("email", emailFromRequest)
             .getResultList();
}
```

Trong cách này, cấu trúc `SELECT ... WHERE c.email = :email` được định nghĩa bởi code. `emailFromRequest` được truyền bằng API `setParameter` và phải được xử lý như **một giá trị tại vị trí placeholder**, không như một đoạn JPQL mới.

Nếu giá trị là chuỗi có dấu nháy hoặc giống một điều kiện logic, truy vấn chỉ tìm entity có email trùng **nguyên giá trị chuỗi** đó. Cùng giá trị có thể an toàn hoặc nguy hiểm tùy cách nó đi tới sink.

## 4. Mô hình source → sink trong JPA/Hibernate

```text
Nguồn không tin cậy
  HTTP / path / query / JSON / file / queue / DB / webhook
                 |
                 v
    Controller / service / mapper
                 |
                 v
        Repository / DAO layer
                 |
       +---------+----------+
       |                    |
       v                    v
Nối input vào text JPQL   Giữ cấu trúc truy vấn cố định
       |                    |   + bind parameter
       v                    v
EntityManager.createQuery  EntityManager.createQuery
       |                    |
       v                    v
  JPQL/HQL parser        JPQL/HQL parser
       |                    |
       v                    v
 SQL có thể sai ý định    Giá trị không thể tự tạo cú pháp
       |                    |
       v                    v
Database                Database
```

**Source** thường gặp:

- `@PathVariable`, `@RequestParam`, `@RequestBody` trong Spring MVC.
- Header, cookie, trường import CSV/JSON, webhook, queue.
- Dữ liệu đã được lưu trước đây như tên báo cáo, mã tenant, cấu hình tìm kiếm, tên trường hiển thị.
- Text được tạo bởi dịch vụ khác hoặc mô hình AI.

**Sink** cần xem kỹ:

- `EntityManager.createQuery(String)` và `createQuery(String, Class)`.
- `Session.createQuery(String)` trong Hibernate.
- `createMutationQuery(...)` hoặc API tương ứng của phiên bản Hibernate.
- `EntityManager.createNativeQuery(...)` khi sử dụng native SQL.
- Các wrapper tự tạo như `findByFilter(queryText)`, repository custom, helper nối `WHERE`/`ORDER BY`.
- Chuỗi query được cấu hình động hoặc truyền từ job/import.

Đừng chỉ tìm tên hàm `createQuery`. Một lớp repository có tên `safeSearch` vẫn có thể nối input vào chuỗi trước khi gọi API ở tầng thấp hơn. Ngược lại, không phải mọi lời gọi `createQuery` đều nguy hiểm: **query text cố định cùng parameter binding đúng** không có lỗi JPQL injection ở vị trí giá trị đó.

## 5. Dùng TypedQuery và parameter binding đúng cách

API JPA cho phép đặt tham số theo tên hoặc vị trí. `TypedQuery<T>` giúp chỉ rõ kiểu kết quả và cải thiện tính đúng đắn của code, nhưng bảo mật injection chủ yếu đến từ **cách dựng cấu trúc query và cách bind input**.

### 5.1. Named parameter

```java
TypedQuery<Customer> query = em.createQuery(
    "SELECT c FROM Customer c " +
    "WHERE c.email = :email AND c.tenantId = :tenantId",
    Customer.class
);

query.setParameter("email", emailFromRequest);
query.setParameter("tenantId", authorizedTenantId);

List<Customer> customers = query.getResultList();
```

`authorizedTenantId` cần đến từ **ngữ cảnh phân quyền đáng tin**, không phải một `tenantId` do client tùy ý chọn rồi được dùng ngay. Bind parameter **không đồng nghĩa với authorization**.

### 5.2. Positional parameter

```java
TypedQuery<Customer> query = em.createQuery(
    "SELECT c FROM Customer c WHERE c.email = ?1",
    Customer.class
);
query.setParameter(1, emailFromRequest);
```

JPQL sử dụng tham số vị trí dạng `?1`, `?2`..., khác placeholder `?` của nhiều thư viện JDBC. Phải tuân cú pháp được hỗ trợ bởi provider/phiên bản thay vì tự viết kiểu SQL/JDBC vào query JPQL.

### 5.3. Tránh thêm dấu nháy quanh placeholder

Sai:

```java
// Không bind được như kỳ vọng vì :email nằm trong string literal.
String jpql = "SELECT c FROM Customer c WHERE c.email = ':email'";
```

Đúng:

```java
String jpql = "SELECT c FROM Customer c WHERE c.email = :email";
TypedQuery<Customer> query = em.createQuery(jpql, Customer.class);
query.setParameter("email", emailFromRequest);
```

Không tự thay `:email` bằng string replacement rồi đặt dấu nháy thủ công. Đây chỉ là một cách ghép chuỗi khác và dễ tái tạo lỗ hổng.

## 6. JPQL injection trong truy vấn cập nhật và xóa

Injection không giới hạn ở truy vấn `SELECT`. Ứng dụng có thể dùng JPQL bulk update/delete:

```java
// Nguy hiểm: dữ liệu ngoài trở thành text của điều kiện cập nhật.
String jpql =
    "UPDATE Customer c SET c.status = 'inactive' " +
    "WHERE c.email = '" + emailFromRequest + "'";
em.createQuery(jpql).executeUpdate();
```

Cách an toàn hơn:

```java
int affected = em.createQuery(
    "UPDATE Customer c SET c.status = :status " +
    "WHERE c.email = :email AND c.tenantId = :tenantId"
)
.setParameter("status", "inactive")
.setParameter("email", emailFromRequest)
.setParameter("tenantId", authorizedTenantId)
.executeUpdate();
```

Những điểm cần lưu ý:

1. **Cấu trúc UPDATE/DELETE cố định**, giá trị bind.
2. **Kiểm tra quyền** của caller với tenant và hành động thay đổi trạng thái.
3. Nếu cần giới hạn số dòng bị sửa, thiết kế nghiệp vụ phải xác định đối tượng đúng quyền và phạm vi thao tác.
4. Bulk JPQL update/delete có hành vi khác thao tác trên từng entity (ví dụ không đồng bộ ngay các entity đang được quản lý trong persistence context, tùy provider); cần xem xét consistency và nghiệp vụ.
5. Truy vấn an toàn trước injection nhưng cập nhật sai phạm vi vẫn có thể là lỗi phân quyền hoặc logic nghiệp vụ.

Câu hỏi review không chỉ là “có thể ghép input vào `WHERE` không?” mà còn “truy vấn **có thể sửa hoặc xóa bao nhiêu đối tượng** nếu điều kiện bị điều khiển?”.

## 7. Cấu trúc động: parameter không thay được tên entity hoặc thuộc tính

`setParameter` bảo vệ **giá trị**. Nó không phải macro chèn tên entity, thuộc tính, alias, biểu thức, keyword hoặc thứ tự sắp xếp vào JPQL.

Ví dụ ý tưởng sau **không chọn thuộc tính sort như mong muốn**:

```jpql
SELECT c FROM Customer c ORDER BY :sortField
```

Vị trí `:sortField` là placeholder giá trị, không phải một identifier thay đổi cấu trúc `ORDER BY` thành `c.displayName` hay `c.createdAt`.

Nếu API nhận:

```http
GET /customers?sort=name&direction=desc
```

thì server cần quyết định tên thuộc tính tương ứng qua **allowlist**:

| Khóa bên ngoài | Thuộc tính JPQL do code xác định |
|---|---|
| `name` | `c.displayName` |
| `created` | `c.createdAt` |
| `email` (nếu tính năng cho phép) | `c.email` |

Hướng sort cũng là một enum:

| Giá trị bên ngoài | Keyword JPQL cố định |
|---|---|
| `asc` | `ASC` |
| `desc` | `DESC` |

Không nên đưa nguyên giá trị `req.query.sort`, `sortKey` hoặc `direction` vào câu JPQL sau khi chỉ chạy regex “chữ và số”; tên thuộc tính hợp lệ về cú pháp vẫn có thể **không được phép sử dụng** trong chức năng này.

## 8. Cách 1: mapping allowlist khi buộc phải tạo JPQL string

Đối với chức năng đơn giản, có thể ánh xạ khóa public sang fragment JPQL **hằng** do server định nghĩa.

```java
private static final Map<String, String> SORT_FIELDS = Map.of(
    "name", "c.displayName",
    "created", "c.createdAt"
);

private static final Map<String, String> DIRECTIONS = Map.of(
    "asc", "ASC",
    "desc", "DESC"
);

public List<Customer> listCustomers(
        EntityManager em,
        long tenantId,
        String email,
        String sortKey,
        String direction) {

    String field = SORT_FIELDS.get(sortKey);
    String dir = DIRECTIONS.get(direction);

    if (field == null || dir == null) {
        throw new IllegalArgumentException("Unsupported sort option");
    }

    String jpql =
        "SELECT c FROM Customer c " +
        "WHERE c.tenantId = :tenantId AND c.email = :email " +
        "ORDER BY " + field + " " + dir + ", c.id ASC";

    return em.createQuery(jpql, Customer.class)
             .setParameter("tenantId", tenantId)
             .setParameter("email", email)
             .setMaxResults(100)
             .getResultList();
}
```

Giải thích:

- `sortKey` và `direction` chỉ được **tra trong map**; giá trị JPQL thật đến từ source code.
- `email` và `tenantId` vẫn được bind bằng `setParameter`.
- `c.id ASC` là tiêu chí phụ để sắp xếp ổn định khi nhiều hàng có cùng trường sort.
- `setMaxResults(100)` giảm quy mô kết quả nhưng không thay thế phân trang và giới hạn tài nguyên query.
- `Map.of` yêu cầu phiên bản Java hỗ trợ API này; dự án Java cũ có thể dùng immutable map tương đương.

Một map chứa `c.displayName` và `c.createdAt` có thể phải cập nhật khi đổi entity mapping. Chỉ map những thuộc tính được phép cho **endpoint cụ thể**, không mở toàn bộ các property của entity cho client chọn.

**Nếu chỉ có vài lựa chọn cố định**, có thể viết các câu JPQL riêng hoặc dùng Criteria API thay cho việc dựng chuỗi; không bắt buộc phải ghép mảnh JPQL.

## 9. Cách 2: Criteria API để dựng cây truy vấn có cấu trúc

**JPA Criteria API** giúp tạo truy vấn bằng đối tượng `CriteriaBuilder`, `CriteriaQuery`, `Root`, `Path`, `Predicate` và `Order`. Ưu điểm là code biểu diễn cấu trúc truy vấn thành đối tượng thay vì phải tạo JPQL text thủ công.

Ví dụ tìm khách hàng theo tenant và email, sắp xếp theo hai trường đã cho phép:

```java
public List<Customer> search(
        EntityManager em,
        long authorizedTenantId,
        String email,
        String sortKey,
        String direction) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Customer> cq = cb.createQuery(Customer.class);
    Root<Customer> customer = cq.from(Customer.class);

    Path<?> sortPath;
    if ("name".equals(sortKey)) {
        sortPath = customer.get("displayName");
    } else if ("created".equals(sortKey)) {
        sortPath = customer.get("createdAt");
    } else {
        throw new IllegalArgumentException("Unsupported sort");
    }

    if (!"asc".equals(direction) && !"desc".equals(direction)) {
        throw new IllegalArgumentException("Unsupported direction");
    }

    ParameterExpression<String> emailParam =
        cb.parameter(String.class, "email");
    ParameterExpression<Long> tenantParam =
        cb.parameter(Long.class, "tenantId");

    cq.select(customer)
      .where(
          cb.equal(customer.get("email"), emailParam),
          cb.equal(customer.get("tenantId"), tenantParam)
      )
      .orderBy(
          "desc".equals(direction)
              ? cb.desc(sortPath)
              : cb.asc(sortPath),
          cb.asc(customer.get("id"))
      );

    return em.createQuery(cq)
             .setParameter("email", email)
             .setParameter("tenantId", authorizedTenantId)
             .setMaxResults(100)
             .getResultList();
}
```

**Điểm bảo mật:**

- `customer.get("displayName")` và `customer.get("createdAt")` được chọn từ **nhánh code đáng tin**, không gọi `customer.get(sortKey)` trực tiếp.
- `ParameterExpression` và `setParameter` giữ giá trị từ nguồn ngoài ở vị trí tham số.
- `direction` được kiểm tra bằng enum trước khi tạo `asc/desc`.
- Tenant được ràng buộc vào truy vấn bằng giá trị xuất phát từ quyền của caller.

Các import cần thiết thuộc `jakarta.persistence.*` và `jakarta.persistence.criteria.*` (hoặc `javax.persistence.*` trên JPA cũ); ví dụ giả định entity `Customer` đã được mapping phù hợp.

Criteria API **không tự cấp quyền** và không tự ngăn mọi lỗi logic. Ví dụ, nếu code lấy tên field bất kỳ từ request rồi gọi `customer.get(userField)`, ứng dụng vẫn để client chọn thuộc tính ngoài hợp đồng, dù khó tạo injection cú pháp JPQL truyền thống hơn. Hàm tùy biến, subquery và các predicate động vẫn cần kiểm soát cấu trúc và chi phí.

### Static metamodel (nếu dự án có)

Để giảm lỗi gõ tên property bằng string, có thể dùng JPA static metamodel:

```java
Path<String> namePath = customer.get(Customer_.displayName);
```

`Customer_` được tạo bằng annotation processor/metamodel generator theo cấu hình dự án. Đây là hỗ trợ về **type safety và refactor**, không thay allowlist, parameter binding hoặc authorization.

## 10. JPQL injection với LIKE, IN và các điều kiện nâng cao

### 10.1. LIKE: bind được giá trị nhưng wildcard có ý nghĩa riêng

```java
TypedQuery<Customer> q = em.createQuery(
    "SELECT c FROM Customer c " +
    "WHERE c.displayName LIKE :pattern",
    Customer.class
);
q.setParameter("pattern", searchTerm + "%");
```

Đây là **parameter binding**, nên `searchTerm` không biến thành cú pháp JPQL. Tuy nhiên, ký tự `%` và `_` trong ngôn ngữ `LIKE` vẫn là wildcard. Nếu tính năng chỉ muốn tìm tiền tố **theo nghĩa literal**, ứng dụng cần escape wildcard theo quy tắc được hỗ trợ.

Ví dụ dùng `!` làm ký tự escape:

```java
static String escapeLike(String value) {
    return value.replace("!", "!!")
                .replace("%", "!%")
                .replace("_", "!_");
}

String jpql =
    "SELECT c FROM Customer c " +
    "WHERE c.displayName LIKE :pattern ESCAPE '!'";

List<Customer> rows = em.createQuery(jpql, Customer.class)
    .setParameter("pattern", escapeLike(searchTerm) + "%")
    .getResultList();
```

Ví dụ minh họa cú pháp `LIKE ... ESCAPE` trong JPQL; cần kiểm thử với provider/dialect thực tế. **Escape wildcard** để giữ ý nghĩa tìm kiếm, còn **bind parameter** mới là biện pháp tách input khỏi cú pháp JPQL.

### 10.2. IN với danh sách được bind

Không nối danh sách string ID từ request vào văn bản truy vấn. Với provider hỗ trợ collection-valued parameter cho `IN`:

```java
if (ids == null || ids.isEmpty() || ids.size() > 100) {
    throw new IllegalArgumentException("Invalid ID list size");
}

for (Long id : ids) {
    if (id == null || id <= 0) {
        throw new IllegalArgumentException("Invalid ID");
    }
}

List<Customer> rows = em.createQuery(
    "SELECT c FROM Customer c " +
    "WHERE c.tenantId = :tenantId AND c.id IN :ids",
    Customer.class
)
.setParameter("tenantId", authorizedTenantId)
.setParameter("ids", ids)
.getResultList();
```

Việc bind collection và cú pháp `IN :ids` có thể khác nhau theo provider/phiên bản; một số stack dùng `IN (:ids)`. **Xác minh bằng integration test trên môi trường thực tế**. Riêng danh sách rỗng thường cần xử lý rõ (ví dụ trả danh sách rỗng) thay vì để provider sinh truy vấn không hợp lệ.

### 10.3. Operator, hàm và biểu thức động

Nếu API nhận JSON như:

```json
{
  "field": "created",
  "operator": "gte",
  "value": "2026-01-01"
}
```

thì `field` và `operator` không phải giá trị để ghép text tùy ý. Hãy dùng **DSL giới hạn** với:

- Tên field thuộc enum được cho phép, map sang property của entity.
- Operator thuộc tập cho phép tương ứng kiểu field (ví dụ thời gian cho `gte/lte`).
- `value` parse thành kiểu `LocalDate`/`Instant` đúng hợp đồng, sau đó **bind**.
- Giới hạn số điều kiện, độ sâu nhóm `AND/OR`, số join và chi phí query.

Đừng tạo query fragment trực tiếp từ `field + operator + value`. Nếu dùng Criteria API, dựng predicate từ **nhánh ứng dụng định nghĩa**.

## 11. JPQL/HQL và các mở rộng theo phiên bản

**HQL** thường được dùng thay thế gần nghĩa với JPQL khi làm việc trong Hibernate, nhưng nó là ngôn ngữ có thể có **tính năng riêng** tùy phiên bản. Một số biểu thức, gọi hàm DB, bulk mutation, CTE hoặc đặc điểm query vượt tập JPQL chuẩn ở các phiên bản khác nhau.

Các hệ quả đối với bảo mật:

1. **Không suy từ tên ORM rằng query string an toàn.** Một chuỗi HQL do client định hình vẫn được Hibernate parse.
2. **Provider khác nhau có thể chấp nhận grammar khác nhau.** Một payload hoặc một câu query chỉ là ví dụ nếu chưa test đúng phiên bản.
3. **Không cần injection để lộ dữ liệu nếu cho client chọn property nhạy cảm.** Mở quá rộng API lọc/projection vẫn là vấn đề quyền dữ liệu.
4. **Hàm tùy biến có khả năng mạnh** cần được xem xét như sink. Không cho người dùng tự cung cấp tên hàm hoặc mảnh biểu thức được chèn vào HQL.
5. **Native SQL** đi qua `createNativeQuery` là một sink SQL riêng. Vẫn bind giá trị và chọn cấu trúc từ allowlist như JDBC, không áp nhầm quy tắc tên entity JPQL cho native SQL.

Ví dụ về một lỗi thiết kế thường gặp:

```java
String hql =
    "FROM Customer c WHERE c.status = :status ORDER BY " +
    sortExpressionFromRequest;

session.createQuery(hql, Customer.class)
       .setParameter("status", status)
       .list();
```

`status` đã được bind, nhưng `sortExpressionFromRequest` vẫn là **text cú pháp do người dùng cung cấp**. Sửa bằng mapping allowlist hoặc Criteria API như các phần trước.

## 12. Spring Data JPA: @Query, repository method và Sort

Spring Data JPA hỗ trợ nhiều cách tạo truy vấn. Các convenience API này **giảm lượng code tự viết** nhưng vẫn cần hiểu nơi dữ liệu có thể thành cấu trúc.

### 12.1. @Query cố định với named parameter

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    @Query(
      "SELECT c FROM Customer c " +
      "WHERE c.email = :email AND c.tenantId = :tenantId"
    )
    List<Customer> findByEmailWithinTenant(
        @Param("email") String email,
        @Param("tenantId") Long tenantId
    );
}
```

Ở đây `@Query` chứa một chuỗi JPQL cố định; `@Param` gắn giá trị vào placeholder. Caller vẫn phải cung cấp `tenantId` đã được xác định theo quyền.

### 12.2. Derived query

```java
List<Customer> findByEmailAndTenantId(String email, Long tenantId);
```

Đối với method tạo truy vấn theo tên này, cấu trúc do **source code** định nghĩa và framework bind giá trị; đó là một mẫu thường an toàn trước JPQL injection ở những giá trị này. Nhưng endpoint vẫn cần validation/authorization, và các API bổ sung nhận `Sort`, `Specification` hoặc projection phải được thiết kế theo hợp đồng.

### 12.3. Sort lấy từ client

```text
HTTP ?sort=createdAt,desc
       |
       v
Controller phân tích sortKey, direction
       |
       v
Server allowlist "created" → Customer.createdAt
       |
       v
Repository call với Sort được tạo từ key được phép
```

Không tự cho rằng người dùng có quyền sort theo **bất kỳ property nào** của entity chỉ vì Spring Data có thể tự kiểm tra tên property. Một property tồn tại có thể là trường nội bộ, dữ liệu nhạy cảm hoặc join gây chi phí lớn.

Nếu ứng dụng dùng API như `JpaSort.unsafe(...)`, raw query hoặc tạo biểu thức sort bằng string do request cung cấp, phải review kỹ nguy cơ cấu trúc query không tin cậy. Các hành vi tùy vào phiên bản Spring Data/JPA và đường gọi, nên cần test trên stack thật.

### 12.4. @Query và expression/splicing

Không nối string, template, SpEL hay fragment được client điều khiển thành **text JPQL** rồi coi annotation/ORM đã bảo vệ. Chỉ truyền dữ liệu qua named parameter hoặc cơ chế API chuẩn, còn những phần cấu trúc thay đổi phải xuất phát từ mapping do server kiểm soát.

## 13. Phân quyền: query an toàn trước injection chưa chắc an toàn dữ liệu

Một truy vấn có thể dùng parameter binding đúng nhưng vẫn trả dữ liệu của tenant khác:

```java
// Có bind, nhưng thiếu kiểm tra người gọi được xem customerId.
Customer c = em.createQuery(
    "SELECT c FROM Customer c WHERE c.id = :id",
    Customer.class
).setParameter("id", customerId)
 .getSingleResult();
```

Nếu API cho phép xem theo ID mà không xác minh quyền, đó là **lỗi kiểm soát truy cập đối tượng (IDOR/BOLA)**, không phải JPQL injection.

Ví dụ ràng buộc tenant:

```java
List<Customer> rows = em.createQuery(
    "SELECT c FROM Customer c " +
    "WHERE c.id = :id AND c.tenantId = :tenantId",
    Customer.class
)
.setParameter("id", requestedCustomerId)
.setParameter("tenantId", authorizedTenantId)
.getResultList();
```

Một truy vấn như trên vẫn cần xét chính sách cụ thể (quyền theo role, trạng thái chia sẻ, quyền xem từng field). **Entity mapping không đồng nghĩa với data authorization**.

Khi có multi-tenant filter hoặc row-level security ở DB, chúng là lớp phòng vệ có ích, nhưng phải kiểm tra phạm vi và cấu hình thực tế. Không chỉ vì truy vấn thuộc repository nội bộ mà mặc định tin mọi source.

## 14. Second-order JPQL injection và truy vấn trong job nền

Có tình huống input được lưu bằng một truy vấn an toàn:

```java
em.createQuery(
    "UPDATE ReportConfig r SET r.sortExpression = :sort " +
    "WHERE r.id = :id"
)
.setParameter("sort", inputFromRequest)
.setParameter("id", reportId)
.executeUpdate();
```

Sau đó, một scheduled job đọc `sortExpression` từ database rồi ghép vào JPQL:

```java
// Rủi ro second-order: dữ liệu đã lưu được ghép như cú pháp.
String jpql = "SELECT c FROM Customer c ORDER BY " +
              reportConfig.getSortExpression();
```

Vì lần **đọc lại và sử dụng** cho phép giá trị trở thành cú pháp query, nguồn không tin cậy đã gây injection ở một bước khác. Việc lưu bằng bind parameter trước đó không “khử độc” cho string.

Khắc phục:

- Lưu **sort key nghiệp vụ** như `"created"`, không lưu query fragment `"c.createdAt DESC"` do người dùng nhập.
- Khi job chạy, map key từ record sang cột và hướng do server định nghĩa tại thời điểm dùng.
- Nếu có cấu hình legacy lưu fragment cũ, cần migration/kiểm tra dữ liệu lịch sử; không mặc định chạy lại dữ liệu ấy.
- Giữ bảo vệ tại sink cho mọi lối vào, kể cả admin tool, queue, import và background task.

## 15. Các hiểu nhầm thường gặp

### “Đã dùng Hibernate thì không còn SQL injection”

Hibernate/ORM có cơ chế bind và abstraction tốt, nhưng `createQuery(String)`, HQL động, native SQL và các API raw vẫn có thể thực thi một chuỗi do nguồn ngoài ảnh hưởng. ORM không thể suy đoán phần text nào đáng lẽ phải là giá trị.

### “Chỉ cần escape dấu nháy trong input”

Cách escape phụ thuộc ngôn ngữ và vị trí cú pháp, dễ sai khi đổi DB/provider/encoding; nó còn có thể phá dữ liệu hợp lệ như tên `O'Reilly`. Dùng `setParameter` cho giá trị và allowlist cho cấu trúc.

### “@Valid hoặc regex chặn ký tự đặc biệt là đủ”

Validation bảo đảm đầu vào phù hợp nghiệp vụ, không tách dữ liệu khỏi ngữ pháp JPQL. Cũng không nên chặn các ký tự hợp lệ chỉ để né một câu query viết sai.

### “ORDER BY :field sẽ bind được tên thuộc tính”

Placeholder đại diện cho **giá trị**, không thay identifier. Dùng mapping hoặc Criteria API.

### “Criteria API tự bảo vệ mọi cấu trúc”

Criteria API tránh nhiều chỗ ghép text, nhưng một service vẫn có thể nhận field từ client để chọn tùy ý property, operator, join hoặc hàm. Allowlist và authorization vẫn cần thiết.

### “Truy vấn đã bind ở controller thì các tầng sau đều an toàn”

Controller thường không phải sink cuối cùng. Helper khác hoặc job đọc dữ liệu đã lưu vẫn có thể tạo JPQL bằng ghép text. Theo dõi dataflow tới **nơi query được parse và chạy**.

### “Tắt thông báo lỗi Hibernate là đã vá injection”

Ẩn lỗi chỉ giảm rò rỉ thông tin; truy vấn động nguy hiểm vẫn tồn tại. Cần sửa query construction, quyền DB và kiểm thử.

### “Tên thuộc tính có thật thì được phép tìm kiếm/sort/export”

Một property có thể chứa dữ liệu nhạy cảm, yêu cầu quyền riêng hoặc gây truy vấn đắt đỏ. Allowlist phải theo **endpoint/use case/role**, không theo toàn bộ entity metadata.

### “Prepared query an toàn thì không cần kiểm tra tenant”

Parameter binding và authorization giải quyết hai vấn đề khác nhau. Truy vấn bind đúng vẫn có thể trả bản ghi ngoài phạm vi người gọi.

## 16. Kiểm thử JPQL injection

Kiểm thử nên kết hợp **unit test cho mapping**, **integration test với provider** và **authorization test**. Vì parser/grammar thay đổi giữa JPQL/HQL providers, cần có test chạy bằng Hibernate/JPA version tương ứng với production.

### 16.1. Bảng test nền tảng

| Test case | Kỳ vọng |
|---|---|
| Email thông thường như `alice@example.test` | Tìm đúng customer thuộc tenant được phép |
| Email hợp lệ có dấu nháy như `o'reilly@example.test` | Không làm lỗi parser; giá trị được bind |
| Chuỗi trông giống điều kiện JPQL | Không đổi cấu trúc truy vấn; chỉ so sánh nguyên chuỗi |
| `sort=name` và `sort=created` | Map sang đúng property cố định |
| `sort=c.passwordHash` hoặc key nội bộ không được khai báo | Bị từ chối dù entity có property đó |
| `sort` chứa khoảng trắng, dấu phẩy hoặc cú pháp JPQL | Không được nối raw vào ORDER BY |
| `direction=asc/desc` | Chỉ chọn `ASC/DESC` hằng |
| Direction ngoài enum | Bị từ chối |
| Giá trị danh sách `IN` hợp lệ | Được bind thành tập giá trị, không phải mảnh JPQL |
| Danh sách `IN` rỗng hoặc quá dài | Được xử lý theo policy; không sinh query lỗi hoặc tốn tài nguyên |
| `LIKE` với `%`, `_` | Hành vi đúng yêu cầu tìm literal hay wildcard |
| Truy vấn UPDATE/DELETE với điều kiện nhạy cảm | Không cập nhật/xóa ngoài đối tượng được phép |
| Cùng query trên hai tenant | Không lộ chéo dữ liệu |
| Dữ liệu cấu hình cũ chứa fragment đáng ngờ | Không được dùng trực tiếp như JPQL khi job chạy |
| Query bị lỗi cú pháp | API không phản hồi stack trace hoặc thông tin nhạy cảm |
| Một property hợp lệ nhưng tốn chi phí cao | Có giới hạn trang, join, timeout và index phù hợp |

### 16.2. Test tính bất biến của truy vấn

Một integration test nên chuẩn bị nhiều entity với email khác nhau và chỉ kiểm tra repository **an toàn**:

```java
@Test
void emailParameterIsDataNotQuerySyntax() {
    // Tạo fixture trước: hai Customer khác email cùng tenant.
    List<Customer> result = repository.findByEmail(
        entityManager,
        "' OR '1'='1"
    );

    assertTrue(result.isEmpty());
    // Nếu có đúng email này trong fixture thì chỉ bản ghi đó được trả.
}
```

Đoạn trên là mã minh họa, cần điều chỉnh chữ ký repository và cách setup fixture của dự án. Mục đích là xác nhận **kết quả** và việc đầu vào không làm mở rộng tập bản ghi, không phải thử gây phá hoại DB.

### 16.3. Test cho column allowlist

```java
@Test
void invalidSortKeyMustNotBecomeQueryText() {
    assertThrows(
        IllegalArgumentException.class,
        () -> listCustomers(
            entityManager,
            42L,
            "alice@example.test",
            "c.passwordHash",
            "desc"
        )
    );
}
```

Ở đây test giả định `listCustomers` là phương thức trong ví dụ phần 8. Cần test thêm:

- Chỉ các key hợp lệ được map sang thuộc tính mong muốn.
- Câu query **không chứa raw key** do client gửi.
- Query sử dụng bind parameters cho email/tenant.
- Sort và phân trang cho kết quả đúng, ổn định theo tie-breaker.

### 16.4. Đánh giá sink thật

Test chỉ mock `EntityManager` có thể xác nhận chuỗi query, nhưng chưa chứng minh parser và provider xử lý đúng. Nên có integration test với DBMS/provider phù hợp, thực sự gọi `getResultList` hoặc `executeUpdate` trên dữ liệu mẫu để xác minh **số dòng, giá trị trả về và side effect**.

Không nên chạy mẫu injection phá hoại trên hệ thống production; dùng môi trường được phép và tài khoản DB hạn chế quyền.

## 17. Lộ trình sửa code legacy đang ghép JPQL

Một codebase lâu năm thường có helper tạo JPQL bằng cách thêm `WHERE`, `AND`, `ORDER BY`, projection và cấu trúc join từ string. Kế hoạch refactor nên giữ chức năng đồng thời loại bỏ khả năng input trở thành text cú pháp.

1. **Khoanh vùng query sink:** `createQuery`, `createMutationQuery`, Hibernate `Session.createQuery`, `createNativeQuery`, repository custom, `@Query` có điều kiện động, helper tự ghép fragment.
2. **Đánh dấu source:** HTTP query/path/body, file import, queue, DB configuration, dữ liệu được tạo bởi công cụ hoặc LLM.
3. **Phân loại phần động:** giá trị so sánh, tên property, tên entity, toán tử, hướng sort, projection, join, loại báo cáo.
4. **Đưa giá trị sang bind:** `setParameter`, typed query hoặc parameter expression trong Criteria API.
5. **Đưa cấu trúc sang allowlist:** switch/map từ key nghiệp vụ sang thuộc tính, keyword hoặc Criteria expression được code định nghĩa.
6. **Khống chế quyền và chi phí:** xác định tenant, role, field được xem, số điều kiện, join, giới hạn số bản ghi và timeout.
7. **Xử lý cấu hình lịch sử:** chuyển query fragment người dùng đã lưu thành key/DSL hữu hạn; nếu không chuyển được phải xử lý từng trường hợp, không giữ fallback unsafe.
8. **Test trước/sau:** so sánh kết quả nghiệp vụ hợp lệ, thử ký tự đặc biệt, key lạ, thay đổi quyền/tenant và tác vụ nền.
9. **Xóa đường cũ:** bảo đảm không còn caller dùng raw JPQL string, kể cả đường admin/import “tạm thời”.
10. **Quan sát sau triển khai:** theo dõi lỗi validation, exception query, chi phí DB và số lượng query không hợp lệ.

Nếu nghiệp vụ thực sự yêu cầu xây bộ lọc phức tạp, cân nhắc một **DSL có giới hạn grammar/field/operator/độ sâu** được dịch sang Criteria API. Không trao quyền viết JPQL/HQL tùy ý cho API công khai.

## 18. Các biện pháp phòng vệ bổ sung

### 18.1. Phân quyền ít nhất

Ứng dụng chỉ cần quyền đọc nên dùng DB principal chỉ đọc; những tài khoản thực hiện bulk update/delete nên được giới hạn bảng/schema. ORM không tự giới hạn quyền DB do ứng dụng khai thác. Principle of least privilege giúp giảm hậu quả khi có lỗi.

### 18.2. Validation phía server

Kiểm tra kiểu, độ dài, enum, khoảng giá trị và số phần tử của collection. Điều này giúp bảo vệ hợp đồng nghiệp vụ và tài nguyên, nhưng **không thay parameter binding**.

### 18.3. Tránh rò rỉ qua exception và log

Hibernate có thể phát sinh exception kèm thông tin HQL/JPQL, mapping và SQL generated. API public không nên trả stack trace hoặc secret; log nên có cấu trúc, giới hạn độ dài và tránh ghi dữ liệu nhạy cảm. Nếu dữ liệu query được đưa vào giao diện web nội bộ, vẫn cần **output encoding** để tránh XSS trong log viewer.

### 18.4. Giới hạn độ phức tạp truy vấn

Kể cả khi không có injection, một API cho phép nhiều sort/join/filter có thể tạo query tốn chi phí. Giới hạn số điều kiện, độ sâu DSL, page size, timeout, số join, loại cột được tìm và các thao tác export. Theo dõi index, query plan và pagination phù hợp.

### 18.5. Kiểm thử tự động và review

SAST có thể tìm string concatenation dẫn tới `createQuery`, nhưng có thể bỏ qua helper nhiều tầng hoặc báo false positive với các fragment hằng. DAST và integration test cần kiểm tra hành vi thực tế. WAF có thể giúp giảm một số mẫu tấn công nhưng **không thay sửa query construction**.

## 19. Liên hệ với các nhóm injection khác

JPQL injection là một trường hợp của nguyên lý rộng hơn trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`: dữ liệu bên ngoài không được tự thay đổi ngôn ngữ hoặc quyền của interpreter.

| Nhóm | Sink chính | Phòng vệ tương ứng |
|---|---|---|
| JPQL/HQL injection | Trình phân tích JPQL/HQL của ORM | `setParameter`, Criteria API, allowlist property/keyword |
| SQL injection | SQL parser của DBMS | Prepared statements, bind values, allowlist identifier |
| NoSQL injection | Filter/operator/pipeline của NoSQL | Server dựng filter từ schema/DSL hạn chế |
| OS command injection | Shell hoặc CLI interpreter | Không ghép shell string; argv cấu trúc, giới hạn option |
| LDAP injection | LDAP filter/DN grammar | Escape đúng filter/DN hoặc API dựng filter |
| XPath injection | XPath parser | Bind biến và giữ expression cố định |
| Template injection | Template engine | Mẫu đáng tin, data variable, hạn chế template capability |
| XSS | Trình duyệt parse HTML/JS/DOM | Output encoding theo ngữ cảnh, text API, sanitizer nếu cho phép HTML |
| Prompt injection | LLM/agent có quyền công cụ | Phân loại nội dung không tin cậy, giới hạn tool/action, kiểm tra quyền tại server |

Không dùng HTML escaping cho dữ liệu JPQL hoặc xem regex blacklist ký tự là giải pháp chung. Tên entity/property hợp lệ vẫn phải được chọn theo allowlist, còn giá trị được **bind** đúng điểm sử dụng.

Nếu ứng dụng lấy một câu JPQL do mô hình AI tạo rồi thực thi như mã, rủi ro càng lớn: kết quả sinh ra là **dữ liệu từ một hệ thống không đáng tin để cấp toàn quyền truy vấn**. Nên cho agent trả về một **cấu trúc filter/schema được phép**, sau đó server tự dựng Criteria API và kiểm tra quyền.

## 20. Case study: bộ lọc báo cáo khách hàng đa tenant

### Bối cảnh

Một API báo cáo khách hàng nhận:

```json
{
  "email": "alice@example.test",
  "sort": "created",
  "direction": "desc",
  "limit": 50
}
```

Mục tiêu: chỉ hiển thị khách hàng của tenant mà người gọi có quyền truy cập, lọc theo email và sắp xếp theo ngày tạo.

### Thiết kế dễ lỗi

```java
String hql =
    "FROM Customer c WHERE c.tenantId = " + requestTenant +
    " AND c.email = '" + emailFromJson + "'" +
    " ORDER BY " + sortFromJson + " " + dirFromJson;

List<Customer> customers =
    session.createQuery(hql, Customer.class).list();
```

Các rủi ro độc lập:

- `requestTenant` được dùng ngay không xác minh quyền.
- `emailFromJson` bị ghép vào text HQL.
- `sortFromJson` và `dirFromJson` điều khiển phần cấu trúc động.
- Không giới hạn số kết quả, có thể dẫn tới truy vấn tốn chi phí.
- Nếu response trả entity nguyên vẹn, có thể lộ các trường không cần thiết.

### Thiết kế cải thiện

1. Xác thực caller và tính `authorizedTenantId` từ quyền đã kiểm tra.
2. Validate email/limit theo hợp đồng; không chặn dấu nháy trong email chỉ để né lỗi query.
3. Chuyển `sort` và `direction` sang allowlist cố định.
4. Dùng Criteria API hoặc JPQL với `:tenantId`, `:email` và `setParameter`.
5. Áp giới hạn trang, tie-breaker và chỉ projection những trường được phép xuất.
6. Không trả exception DB chi tiết ra client; log có cấu trúc, tránh secret.
7. Viết test với hai tenant, email có dấu nháy và sort key ngoài allowlist.
8. Review job export hoặc báo cáo định kỳ để không tái dùng raw HQL đã lưu.

**Bản chất sửa lỗi:** không “làm sạch một chuỗi HQL” mà chuyển hợp đồng từ **“người dùng viết một phần query”** sang **“người dùng chọn giá trị và lựa chọn hữu hạn; server định nghĩa query”**.

## 21. Checklist review PR về JPQL injection

- [ ] Tất cả điểm gọi `EntityManager.createQuery`, Hibernate `createQuery`, `createNativeQuery` và query helper đã được rà soát.
- [ ] Dữ liệu từ request, queue, file, DB hoặc LLM không bị ghép trực tiếp vào JPQL/HQL string.
- [ ] Mọi giá trị động trong `WHERE`, `UPDATE` hoặc điều kiện khác đều được truyền qua `setParameter` hoặc API bind tương đương.
- [ ] Placeholder được viết đúng (`:email`, `?1`), không bị đặt trong literal hoặc thay bằng phép nối text.
- [ ] Tên property/entity, `ORDER BY`, operator, direction và projection động được chọn từ allowlist theo endpoint.
- [ ] Criteria API không dùng raw property/function/operator từ client mà không có kiểm soát cấu trúc.
- [ ] Query có điều kiện tenant/ownership/phạm vi quyền xuất phát từ người dùng đã xác thực.
- [ ] Named query, `@Query`, derived query, native query và stored procedure đều được review theo khả năng thực thi thực tế.
- [ ] Danh sách `IN`, `LIKE`, điều kiện filter và sort có validation về kiểu/ngữ nghĩa/độ dài.
- [ ] Tránh lộ property nội bộ, quan hệ nhạy cảm hoặc dữ liệu ngoài quyền trong projection/response.
- [ ] Có giới hạn số hàng, số điều kiện, join, timeout và cơ chế phân trang phù hợp.
- [ ] Test giá trị hợp lệ, dấu nháy, chuỗi giống cú pháp JPQL, sort key lạ và update/delete ngoài phạm vi.
- [ ] Test trên JPA provider/DBMS/phiên bản thực tế; kiểm tra second-order query từ cấu hình đã lưu.
- [ ] Không coi ORM, regex, WAF, ẩn lỗi hay parameter binding riêng một trường là bằng chứng an toàn cho toàn bộ query.

## 22. Ghi nhớ

**JPQL injection** xuất hiện khi dữ liệu không tin cậy được ghép vào **cấu trúc JPQL/HQL** và được ORM parser đánh giá như ngôn ngữ truy vấn. Dù ORM giúp trừu tượng hóa cơ sở dữ liệu và cung cấp bind parameter, ORM **không thể bảo vệ một truy vấn mà code đã lắp ráp bằng các mảnh string do client điều khiển**.

Để phòng vệ, **giữ query structure do server quyết định**, bind giá trị bằng `setParameter`/typed query, dùng Criteria API hoặc allowlist cho các thuộc tính và toán tử động, và kiểm tra quyền tenant/đối tượng độc lập. Kiểm thử phải nhìn vào **hành vi tại sink thực tế**, bao gồm câu truy vấn phát sinh, kết quả, tác động cập nhật/xóa và đường đi của dữ liệu đã lưu. Đây là cách áp dụng nhất quán nguyên lý chống injection: **dữ liệu là dữ liệu; cú pháp và quyền thực thi phải do ứng dụng đáng tin kiểm soát**.
