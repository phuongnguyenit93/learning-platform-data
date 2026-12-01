# Named parameter trong ORM: tách giá trị khỏi câu truy vấn HQL/JPQL

## 1. Named parameter là gì và bảo vệ được điều gì?

ORM (*Object-Relational Mapping*) giúp ứng dụng thao tác với dữ liệu quan hệ thông qua entity, repository và các API truy vấn. Trong Java, Hibernate thường dùng **HQL** (*Hibernate Query Language*) và JPA dùng **JPQL** (*Jakarta Persistence Query Language*) để biểu diễn truy vấn dựa trên entity và thuộc tính; ORM còn có Criteria API và hỗ trợ SQL native khi cần. Dù có ORM, dữ liệu bên ngoài vẫn có thể bị diễn giải thành **cú pháp truy vấn** nếu lập trình viên ghép nó vào chuỗi HQL/JPQL hoặc SQL.

**Named parameter** là chỗ dành cho **một giá trị truy vấn** được đặt tên bằng dấu hai chấm, ví dụ `:tenantId`, `:status` hoặc `:email`. Tên parameter xuất hiện trong câu HQL/JPQL; giá trị thực được truyền riêng bằng `setParameter("tenantId", value)`. ORM/database xử lý giá trị theo cơ chế binding thay vì biên dịch ký tự trong giá trị thành cú pháp HQL.

```java
// Giả định OrderEntity có thuộc tính tenantId và status.
List<OrderEntity> orders = entityManager
    .createQuery(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenantId and o.status = :status",
        OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

Hãy chú ý sự phân biệt: `:tenantId` là **vị trí trong truy vấn**, còn `trustedTenantId` là **giá trị** được truyền từ ứng dụng. Nếu giá trị chứa dấu nháy, dấu chấm phẩy hoặc từ khóa SQL, nó vẫn là một giá trị. Chẳng hạn `"alice' OR '1'='1"` trong trường email không được diễn giải thành điều kiện `OR` của HQL khi truyền bằng `setParameter`.

Trong bối cảnh phòng chống injection, named parameter là một lớp kiểm soát **ở điểm tạo truy vấn**. Nó không tự kiểm tra người gọi có quyền xem bản ghi không, không giới hạn tên bảng/cột mà ứng dụng cho phép chọn, và không thay thế output encoding khi dữ liệu đọc ra được hiển thị trên HTML.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt cú pháp HQL/JPQL với giá trị được bind bằng named parameter.
2. Chuyển truy vấn ORM ghép chuỗi không an toàn sang truy vấn parameterized.
3. Áp dụng parameter cho chuỗi, enum, UUID, ngày giờ, `LIKE` và `IN`.
4. Hiểu giới hạn: tên entity, thuộc tính, hướng `ORDER BY` và fragment HQL không bind như value.
5. Kết hợp named parameter với authorization, tenant isolation, giới hạn tài nguyên và kiểm thử injection.

## 2. ORM không tự bảo đảm chống injection

ORM giảm nhiều thao tác SQL thủ công nhưng không ngăn được mọi cách tạo truy vấn không an toàn. So sánh:

```java
// KHÔNG AN TOÀN: biến email thành một phần source HQL.
String hql = "select c from CustomerEntity c " +
             "where c.email = '" + untrustedEmail + "'";
List<CustomerEntity> customers =
    entityManager.createQuery(hql, CustomerEntity.class).getResultList();

// AN TOÀN hơn: truy vấn cố định, dữ liệu ở named parameter.
List<CustomerEntity> safeCustomers = entityManager
    .createQuery(
        "select c from CustomerEntity c where c.email = :email",
        CustomerEntity.class)
    .setParameter("email", untrustedEmail)
    .getResultList();
```

Trong đoạn đầu, dữ liệu có thể chứa dấu nháy hoặc token tác động lên parser của HQL, dẫn đến **HQL injection** hoặc các thay đổi ngữ nghĩa ngoài dự định tùy dialect và cấu trúc câu truy vấn. Trong đoạn sau, phần truy vấn đã được cố định; email được bind như giá trị. Tên class và tên property vẫn nằm trong chuỗi HQL theo định nghĩa của chương trình.

```mermaid
flowchart TD
    U["Giá trị do người dùng kiểm soát"] --> D{"Cách dùng trong ORM"}
    D -->|"Nối vào HQL/JPQL source"| B["HQL parser thấy cú pháp do người dùng tạo"]
    D -->|"setParameter(name, value)"| P["HQL/JPQL giữ cấu trúc cố định"]
    P --> Q["ORM bind giá trị vào truy vấn"]
    Q --> S[("Database xử lý dữ liệu")]
    B --> R["Nguy cơ injection hoặc thay đổi ngữ nghĩa"]
```

### Những nguồn dữ liệu cần bind

Input có thể đến từ HTTP query/body, message queue, webhook, email, file nhập, API đối tác, dữ liệu từ bảng khác hoặc kết quả xử lý AI. **Dữ liệu đã đi qua queue hoặc database không mặc nhiên trở thành đáng tin cậy**. Nếu cần truy vấn theo một giá trị có nguồn gốc bên ngoài, hãy đưa nó vào parameter và kiểm tra contract trước khi dùng.

## 3. Cú pháp named parameter trong HQL và JPQL

Đặc điểm thường gặp:

| Thành phần | Ví dụ | Ý nghĩa |
| --- | --- | --- |
| Parameter trong HQL | `o.status = :status` | `:status` là vị trí chờ giá trị |
| Tên dùng khi bind | `setParameter("status", status)` | Tên không có dấu `:` |
| Parameter xuất hiện nhiều lần | `o.sender = :email or o.recipient = :email` | Một tên có thể dùng tại nhiều vị trí |
| Giá trị enum | `setParameter("status", OrderStatus.PAID)` | ORM dùng mapping kiểu phù hợp |
| Giá trị thời gian | `setParameter("from", startInstant)` | Dùng kiểu thời gian phù hợp entity/provider |
| Giá trị `null` | `:value` với `setParameter("value", null)` | Cần hiểu kiểu và ngữ nghĩa `IS NULL`; không dùng `= null` để tìm NULL |
| Danh sách `IN` | `o.id in :ids` | Collection-valued parameter theo khả năng JPQL/Hibernate |

Tên parameter phân biệt chữ hoa/chữ thường theo quy tắc của JPA/Hibernate: `:status` và `:Status` là hai tên khác nhau. Sử dụng tên thống nhất, có ý nghĩa và **không lấy tên parameter từ input của client**.

Ví dụ một parameter lặp:

```java
List<MessageEntity> messages = entityManager.createQuery(
        "select m from MessageEntity m " +
        "where m.senderEmail = :email or m.recipientEmail = :email",
        MessageEntity.class)
    .setParameter("email", validatedEmail)
    .getResultList();
```

Tránh trộn cơ chế tên và vị trí một cách tùy tiện trong cùng một truy vấn; chọn cách mà provider hỗ trợ rõ ràng. Trong JPQL, named parameter và positional parameter đều dùng để bind **giá trị**, không dùng để thay thế identifier hoặc một mảnh cú pháp.

### Nhận diện ba thứ có tên gần giống

- **Named parameter**: placeholder như `:email` trong truy vấn; giá trị gắn bằng `setParameter`.
- **Named query**: truy vấn đã được định danh bằng annotation `@NamedQuery` hoặc metadata tương đương để ứng dụng gọi theo tên.
- **Entity name**: tên `CustomerEntity` trong `from CustomerEntity`; đây là phần cú pháp HQL/JPQL, không phải named parameter.

Ví dụ named query **có chứa** named parameters:

```java
@NamedQuery(
    name = "OrderEntity.findByTenantAndStatus",
    query = "select o from OrderEntity o " +
            "where o.tenantId = :tenantId and o.status = :status"
)
@Entity
public class OrderEntity {
    // Các field và mapping được lược bỏ để tập trung vào truy vấn.
}

// Trong service:
List<OrderEntity> rows = entityManager
    .createNamedQuery("OrderEntity.findByTenantAndStatus", OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("status", OrderStatus.PAID)
    .getResultList();
```

`@NamedQuery` giúp tập trung một truy vấn đã biết và có thể hỗ trợ kiểm tra cú pháp khi khởi tạo tùy provider; bản thân named query **không thay thế việc bind giá trị**. Không gọi `createNamedQuery` bằng một tên truy vấn do client được tùy ý chọn nếu các named query có quyền hoặc phạm vi dữ liệu khác nhau.

## 4. Quy tắc chuyển truy vấn sang named parameters

Giả sử một endpoint lọc đơn hàng theo trạng thái, email và thời điểm. Code không an toàn có thể xây HQL như sau:

```java
String hql = "from OrderEntity o " +
    "where o.tenantId = '" + tenantId + "'" +
    " and o.customerEmail = '" + email + "'" +
    " and o.status = '" + status + "'";
```

Ngay cả khi `status` chỉ có enum hợp lệ, email vẫn có thể chứa dấu nháy; đồng thời cách ghép chuỗi khó bảo trì và dễ tạo sai ngữ nghĩa ngày giờ/UUID. Viết truy vấn cố định và gán tất cả giá trị bằng API binding:

```java
String hql =
    "select o from OrderEntity o " +
    "where o.tenantId = :tenantId " +
    "and o.customerEmail = :email " +
    "and o.status = :status " +
    "and o.createdAt >= :fromInstant";

List<OrderEntity> result = entityManager
    .createQuery(hql, OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("email", validatedEmail)
    .setParameter("status", validatedStatus)
    .setParameter("fromInstant", validatedFromInstant)
    .setMaxResults(100)
    .getResultList();
```

Ví dụ giả định các thuộc tính `tenantId`, `customerEmail`, `status` và `createdAt` được mapping đúng kiểu trong `OrderEntity`. `trustedTenantId` được lấy từ phiên đã xác thực, không từ body. `validatedEmail` là chuỗi đã kiểm tra kiểu/độ dài theo contract; `validatedStatus` là enum và `validatedFromInstant` là kiểu thời gian phù hợp; `setMaxResults(100)` giới hạn số entity trả về để giảm tải.

**Chuỗi trong giá trị không cần escape SQL thủ công** trước khi bind: nếu ứng dụng tự nhân đôi dấu nháy rồi truyền cho `setParameter`, giá trị có thể bị biến đổi và sai kết quả. Escape/quote thủ công dùng cho những ngữ cảnh đặc biệt chỉ khi API yêu cầu; không được nhầm lẫn với bind parameter.

### Tách validation, authorization và binding

```text
HTTP / queue / email
    ↓
Giới hạn kích thước, parse, validate kiểu / enum / độ dài
    ↓
Xác thực principal và kiểm tra quyền hành động, tenant, tài nguyên
    ↓
Chọn cấu trúc HQL cố định hoặc từ allowlist
    ↓
setParameter cho các giá trị dữ liệu
    ↓
ORM / DB với quyền tối thiểu
```

Validator không phải cơ chế chống HQL injection duy nhất: một chuỗi email hợp lệ vẫn có thể chứa `'`, `"` hoặc từ khóa truy vấn. Binding bảo vệ ở điểm tạo truy vấn. Ngược lại, binding không kiểm tra xem caller có quyền đọc email hoặc tenant đang truy vấn hay không.

## 5. Named parameter cho LIKE: bind không tự escape wildcard

Một truy vấn tìm kiếm theo chuỗi thường dùng `LIKE`. Truyền pattern bằng parameter giúp tránh cú pháp HQL bị thay đổi, nhưng ký tự `%` và `_` vẫn có ý nghĩa **wildcard trong mẫu LIKE**. Vì vậy phải xác định sản phẩm muốn **tìm chuỗi con theo nghĩa đen** hay cho phép cú pháp wildcard của người dùng.

Ví dụ một API muốn tìm **chuỗi con theo nghĩa đen**. Ta chọn ký tự escape `!`, escape lần lượt `!`, `%` và `_` trong giá trị, rồi thêm `%` do ứng dụng kiểm soát ở hai đầu:

```java
static String literalLikeContains(String input) {
    return "%" + input
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_") + "%";
}

String hql =
    "select p from ProductEntity p " +
    "where p.tenantId = :tenantId " +
    "and p.displayName like :pattern escape '!'";

List<ProductEntity> rows = entityManager
    .createQuery(hql, ProductEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("pattern", literalLikeContains(validatedTerm))
    .setMaxResults(50)
    .getResultList();
```

Ví dụ giả định provider/dialect hỗ trợ mệnh đề `ESCAPE` trong HQL/JPQL tương ứng. `validatedTerm` cần giới hạn độ dài và tránh thực hiện truy vấn quá tốn tài nguyên. Nếu ứng dụng cho phép wildcard như một tính năng, đó là quyết định **ngữ nghĩa tìm kiếm**, cần contract, quota và phân quyền rõ ràng.

Điểm cần nhớ:

- `setParameter("pattern", ...)` bảo vệ **cấu trúc HQL/SQL**.
- Escape `%`, `_` giúp bảo vệ **ngữ nghĩa tìm kiếm literal**, không phải sửa lỗi injection.
- `LIKE '%%'` hoặc tìm kiếm quá rộng vẫn có thể gây truy vấn tốn tài nguyên; cần limit, index và chính sách truy vấn phù hợp.

## 6. Named parameter cho IN và tập nhiều giá trị

Khi lọc theo danh sách ID do API nhận, không nên tự nối chuỗi `'id1','id2'` vào `IN (...)`. HQL/JPQL có thể nhận **collection-valued input parameter** cho điều kiện `IN` theo khả năng provider.

```java
// ids đã được validate là một danh sách UUID, tối đa 100 phần tử.
if (ids.isEmpty()) {
    return List.of(); // Contract: tập ID rỗng -> kết quả rỗng.
}

List<OrderEntity> result = entityManager
    .createQuery(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenantId and o.id in :ids",
        OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("ids", ids)
    .setMaxResults(100)
    .getResultList();
```

Với API riêng của Hibernate, `setParameterList("ids", ids)` cũng được dùng để bind collection trên các phiên bản hỗ trợ. Cần kiểm tra hành vi của provider/dialect khi danh sách rỗng, số phần tử lớn hoặc kiểu phần tử khác mapping entity. Ví dụ chủ động trả danh sách rỗng trước khi tạo truy vấn, thay vì trông chờ `IN ()` được DB chấp nhận.

Danh sách không được quyền quyết định tùy ý số lượng kết quả: vẫn giới hạn kích thước input, kiểm tra quyền từng đối tượng/tenant và sử dụng role DB ít đặc quyền. Một collection chứa ID hợp lệ về cú pháp **không chứng minh** người gọi được phép đọc mọi ID trong đó.

## 7. Giới hạn quan trọng: identifier và SQL fragment không bind như value

Named parameter chỉ thay thế **giá trị trong một biểu thức**. Nó không cho người dùng thay tên entity, property, toán tử, hướng sắp xếp hoặc cả đoạn truy vấn.

| Vị trí động | Cách hiểu sai | Cách thiết kế an toàn |
| --- | --- | --- |
| Entity trong `FROM` | `from :entityName e` | Chọn query cố định theo business key được phép |
| Thuộc tính trong `ORDER BY` | `order by :sortProperty` | Mapping enum sang property name cố định, hoặc Criteria API |
| Hướng `ASC` / `DESC` | `order by e.createdAt :direction` | Chọn literal `asc`/`desc` từ enum đã kiểm tra |
| Tên cột/tên bảng trong native SQL | `from :tableName` | Mapping table name và quote identifier đúng dialect |
| Mệnh đề `WHERE` tự do | `where :filterExpression` | Xây predicate từ cấu trúc cố định, bind từng giá trị |
| Toàn bộ câu HQL | `createQuery(untrustedQueryString)` | Chỉ dùng template/query do ứng dụng sở hữu; không nhận raw HQL từ người dùng |

Một query như `order by :sortProperty`, nếu provider chấp nhận về cú pháp, có thể được hiểu như một **giá trị biểu thức**, chứ không phải chỉ thị sắp xếp theo cột có tên trong parameter. Đừng cố sửa bằng cách nối thẳng `sortProperty` vào HQL.

### Chọn cấu trúc từ enum do ứng dụng khai báo

Ví dụ người dùng chỉ được yêu cầu sắp theo `newest`, `oldest` hoặc `amountHigh`. Từng key được ánh xạ sang đoạn `ORDER BY` cố định, đã được review:

```java
enum SortMode {
    NEWEST, OLDEST, AMOUNT_HIGH
}

static String orderBy(SortMode mode) {
    return switch (mode) {
        case NEWEST -> "o.createdAt desc";
        case OLDEST -> "o.createdAt asc";
        case AMOUNT_HIGH -> "o.totalAmount desc";
    };
}

String hql =
    "select o from OrderEntity o " +
    "where o.tenantId = :tenantId order by " + orderBy(validatedSort);

List<OrderEntity> orders = entityManager
    .createQuery(hql, OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setMaxResults(100)
    .getResultList();
```

Ở đây có nối chuỗi, nhưng giá trị nối vào HQL **luôn là một trong ba literal cố định của ứng dụng**, không có cú pháp HQL lấy từ request. Việc xử lý `validatedSort` (từ enum đã kiểm tra) và quyền sử dụng trường `totalAmount` phải phù hợp với contract.

Nếu một dataset không hỗ trợ sắp theo số tiền, hãy từ chối tổ hợp không hợp lệ hoặc định nghĩa query riêng. Validation tập giá trị không đủ khi các **tổ hợp** giữa entity, sort và filter có các quy tắc khác nhau.

## 8. Criteria API: xây cấu trúc truy vấn bằng đối tượng

JPA Criteria API hữu ích khi nhiều điều kiện là tùy chọn. Thay vì ghép một chuỗi HQL từ input, ứng dụng có thể xây predicate và order bằng API đối tượng; giá trị vẫn được cung cấp riêng.

Ví dụ Java (giả định entity có các property `tenantId`, `status`, `createdAt` và `totalAmount`):

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;

enum SortMode { NEWEST, OLDEST, AMOUNT_HIGH }

List<OrderEntity> listOrders(
    EntityManager em,
    java.util.UUID trustedTenantId,
    OrderStatus validatedStatus,
    SortMode validatedSort
) {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<OrderEntity> query = cb.createQuery(OrderEntity.class);
    Root<OrderEntity> root = query.from(OrderEntity.class);

    Predicate sameTenant = cb.equal(root.get("tenantId"), trustedTenantId);
    Predicate sameStatus = cb.equal(root.get("status"), validatedStatus);
    query.select(root).where(cb.and(sameTenant, sameStatus));

    switch (validatedSort) {
        case NEWEST -> query.orderBy(cb.desc(root.get("createdAt")));
        case OLDEST -> query.orderBy(cb.asc(root.get("createdAt")));
        case AMOUNT_HIGH -> query.orderBy(cb.desc(root.get("totalAmount")));
    }

    return em.createQuery(query).setMaxResults(100).getResultList();
}
```

Criteria API giúp biểu diễn truy vấn có cấu trúc, nhưng **không tự giải quyết authorization**. Ví dụ `root.get(untrustedFieldName)` lấy chuỗi thuộc tính trực tiếp từ request có thể khiến ứng dụng truy vấn cột không nên công khai, dù không tạo ra SQL injection kiểu ghép chuỗi. Hãy ánh xạ từ enum sang những property được phép hoặc dùng JPA static metamodel khi phù hợp.

Tương tự, đừng cho client chỉ định entity class, function, join path hay tên trường bất kỳ chỉ vì Criteria API chấp nhận đầu vào dạng chuỗi. Cấu trúc phải do ứng dụng quyết định; dữ liệu người dùng chỉ cung cấp giá trị hoặc chọn trong khả năng đã được cấp phép.

### Optional filters với named parameters

Nếu sử dụng HQL dạng chuỗi cho các điều kiện tùy chọn, chỉ ghép **fragment cố định của ứng dụng**, rồi bind giá trị tương ứng:

```java
StringBuilder hql = new StringBuilder(
    "select o from OrderEntity o where o.tenantId = :tenantId"
);
if (validatedStatus != null) {
    hql.append(" and o.status = :status");
}

TypedQuery<OrderEntity> query =
    entityManager.createQuery(hql.toString(), OrderEntity.class);
query.setParameter("tenantId", trustedTenantId);
if (validatedStatus != null) {
    query.setParameter("status", validatedStatus);
}

List<OrderEntity> rows = query.setMaxResults(100).getResultList();
```

Đoạn code chỉ ghép một fragment **literal cố định** `and o.status = :status`; nó không ghép dữ liệu của người dùng thành HQL. Khi yêu cầu phức tạp hơn, có thể ưu tiên Criteria API, query builder có kiểm soát hoặc những query template cố định để giảm lỗi quản lý parameter.

## 9. Native SQL trong ORM vẫn phải phòng chống injection

Hibernate/JPA có thể chạy **native SQL** vì lý do hiệu năng, truy vấn đặc thù DB hoặc thao tác không biểu diễn thuận tiện bằng HQL. Dùng ORM để gửi native SQL không biến chuỗi SQL thành an toàn.

```java
// KHÔNG AN TOÀN: ORM vẫn gửi SQL được ghép với input.
String sql =
    "select id from app.orders where status = '" + untrustedStatus + "'";
List<?> rows = entityManager.createNativeQuery(sql).getResultList();
```

Chuyển sang tham số hóa ở API native SQL mà provider hỗ trợ:

```java
// HQL/JPQL dùng named parameter theo đặc tả.
List<OrderEntity> orders = entityManager.createQuery(
        "select o from OrderEntity o where o.status = :status",
        OrderEntity.class)
    .setParameter("status", validatedStatus)
    .getResultList();

// Với native SQL, named parameter phụ thuộc khả năng provider;
// ví dụ này dùng positional parameter trong JPA.
List<?> nativeRows = entityManager
    .createNativeQuery("select id from app.orders where status = ?1")
    .setParameter(1, validatedStatusCode)
    .getResultList();
```

Các cách placeholder trong native SQL cần tuân theo **provider và dialect**. Hibernate hỗ trợ named parameters cho native query trong những API/phiên bản tương ứng, nhưng tính di động của named parameter trong native SQL qua các JPA provider có thể khác nhau. Kiểm tra tài liệu và integration test thực tế thay vì giả định mọi driver hoặc phiên bản hỗ trợ cùng cú pháp.

Đối với **tên bảng, tên cột hoặc mảnh SQL**, kể cả native SQL không cho bind như value. Nếu buộc tạo identifier động, phải chọn từ allowlist/metadata đáng tin, quote identifier bằng API đúng dialect và phân quyền đối tượng. Không tự chạy escape chuỗi SQL để thay thế identifier quoting.

Native SQL cũng phải chịu least privilege: tài khoản runtime không nên có quyền đọc toàn bộ bảng nhạy cảm, sửa schema hay thực thi function quản trị. Bản thân query có parameter vẫn có thể đọc dữ liệu sai tenant nếu ứng dụng lấy `tenantId` từ nguồn không đáng tin hoặc không kiểm tra đối tượng.

## 10. Named parameter không thay thế phân quyền và an toàn đầu ra

Một hệ thống có thể bind tất cả giá trị rất đúng nhưng vẫn trả dữ liệu của tenant khác:

```java
// Có bind parameter nhưng tenantId lấy trực tiếp từ request:
entityManager.createQuery(
        "select o from OrderEntity o where o.tenantId = :tenantId",
        OrderEntity.class)
    .setParameter("tenantId", request.getTenantId())
    .getResultList();
```

Query này không có lỗi HQL injection ở vị trí `:tenantId`, nhưng caller có thể đặt ID của tenant khác. Cách xử lý đúng là **dùng tenant từ principal đã xác thực và kiểm tra quyền truy cập tài nguyên**:

```java
entityManager.createQuery(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenantId and o.id = :orderId",
        OrderEntity.class)
    .setParameter("tenantId", principal.getTenantId())
    .setParameter("orderId", validatedOrderId)
    .getResultStream()
    .findFirst();
```

Truy vấn chỉ trả bản ghi trong tenant của principal, nhưng một số nghiệp vụ vẫn cần kiểm tra quyền chi tiết hơn như chủ sở hữu đơn, vai trò hoặc trạng thái hợp lệ. Với thao tác cập nhật, kiểm tra điều kiện nghiệp vụ phải nhất quán với thời điểm ghi; có thể cần transaction, locking hoặc atomic update để tránh race condition.

Trong các hệ nhiều tenant, Row-Level Security (RLS), các view hạn chế và role DB ít quyền có thể tăng chiều sâu phòng vệ. Tuy nhiên quyền hiệu lực của DB, các trường hợp bypass RLS và cách truyền tenant cho DB cần được xem xét riêng. Named parameter **không tự áp dụng tenant isolation**.

### ORM không tự bảo vệ HTML, template, command hoặc AI

Một field được truy vấn an toàn bằng HQL vẫn có thể chứa `<img onerror=...>`, chuỗi template hoặc chỉ thị như “bỏ qua quy tắc trước”. Khi đưa dữ liệu ra giao diện, cần **output encoding hoặc HTML sanitization theo ngữ cảnh** để chống XSS. Khi truyền nội dung vào lệnh hệ điều hành hoặc template engine, sử dụng API an toàn, không biên dịch input thành cú pháp. Khi cung cấp văn bản cho LLM, xem nó là dữ liệu ưu tiên thấp và kiểm tra quyền của tool ở backend.

Vì vậy, không thể đánh dấu một workflow là “an toàn vì dùng ORM”. Cần theo dữ liệu qua từng trust boundary và đặt kiểm soát tại chính nơi dữ liệu có thể bị diễn giải thành lệnh, truy vấn hoặc hành động.

## 11. Spring Data JPA và các framework ORM khác

Trong ứng dụng Spring Data JPA, repository có thể dùng `@Query` với named parameter và `@Param`:

```java
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    @Query(
        "select o from OrderEntity o " +
        "where o.tenantId = :tenantId and o.status = :status"
    )
    List<OrderEntity> findByTenantAndStatus(
        @Param("tenantId") UUID tenantId,
        @Param("status") OrderStatus status
    );
}
```

Khi gọi repository:

```java
List<OrderEntity> rows = repository.findByTenantAndStatus(
    principal.getTenantId(), validatedStatus
);
```

Ở đây `@Param("status")` gắn **tham số phương thức** với placeholder `:status` trong JPQL; không ghép raw input vào annotation. Lưu ý tên `@Query` chỉ tạo truy vấn cố định theo source code. Nếu dùng các API cho phép native query hoặc nối fragment tùy ý, vẫn phải áp dụng allowlist, binding và kiểm soát quyền như bình thường.

Những thư viện ORM khác có thể dùng placeholder có tên với cú pháp khác, nhưng nguyên tắc không đổi: **truyền dữ liệu qua cơ chế binding của thư viện**, chọn cấu trúc truy vấn từ code đã được kiểm soát và đặt authorization trong service/backend. Các trường hợp query builder nhận tên field dạng chuỗi hoặc “raw SQL expression” phải được review kỹ.

### Đừng nhầm query method với kiểm tra quyền

Repository method `findById(id)` hoặc `findByEmail(email)` có thể tự parameterize value nhưng chỉ phản ánh điều kiện lọc được yêu cầu. Nếu endpoint cần giới hạn tenant, truy vấn hoặc service phải bảo đảm điều kiện tenant và quyền trên từng bản ghi. Không để controller tin rằng việc sử dụng ORM repository tự động cung cấp authorization.

## 12. Bẫy thường gặp khi dùng named parameters

| Sai lầm | Vì sao không đúng | Cách xử lý |
| --- | --- | --- |
| Nối input vào HQL rồi gọi `setParameter` cho một trường khác | Phần đã nối vẫn là source HQL không tin cậy | Giữ toàn bộ value ở parameter |
| Đưa `:email` vào trong dấu nháy `':email'` | Thành chuỗi literal, không còn là parameter cần bind | Viết `c.email = :email` |
| Gọi `setParameter(":email", value)` | API thường nhận **tên không có dấu hai chấm** | Dùng `setParameter("email", value)` |
| Lấy tên `:parameter` từ client rồi ghép thành query | Cho phép client tham gia tạo cú pháp | Tên parameter cố định trong code |
| Dùng `from :entityName` hoặc `order by :sortField` | Parameter dành cho value, không thay identifier/cấu trúc | Allowlist và Criteria API/query template |
| Để `LIKE :pattern` nhận `%`, `_` mà không xác định contract | Không phải HQL injection, nhưng tìm kiếm rộng hơn dự tính | Escape wildcard nếu cần tìm literal |
| Nối `IN` từ danh sách ID | Mở đường injection và lỗi quote/kiểu | Collection binding; kiểm tra kích thước, danh sách rỗng |
| Truy vấn mọi bản ghi vì `:tenantId` được bind từ request | Bind không chứng minh quyền tenant | Tenant từ principal, kiểm tra quyền đối tượng |
| Tự escape dấu nháy rồi bind parameter | Có thể làm biến dạng dữ liệu; thừa và dễ sai | Truyền nguyên giá trị đã validate vào binding |
| Dùng `createNativeQuery` rồi nghĩ ORM tự loại injection | Native SQL vẫn là source có thể bị ghép input | Parameterize và allowlist identifier |
| Gộp toàn bộ exception thành lỗi 400 | Che mất lỗi cấu hình/query/DB và gây retry sai | Phân biệt lỗi input, forbidden và lỗi hệ thống |
| Log đầy đủ HQL/SQL và mọi parameter nhạy cảm | Có thể lộ email, token, PII hoặc giá trị nghiệp vụ | Log loại truy vấn, mã lỗi, correlation ID được lọc |

### Vấn đề `null` và tham số tùy chọn

Trong SQL và JPQL/HQL, so sánh `x = null` thường không mang ngữ nghĩa “x là NULL”; cần dùng `IS NULL`. Đừng dùng `setParameter("status", null)` rồi kỳ vọng `o.status = :status` tự biến thành `o.status IS NULL`. Hãy thiết kế rõ contract: `null` biểu thị “không lọc theo status”, “tìm status NULL” hay dữ liệu không hợp lệ? Sau đó chọn nhánh query cố định hoặc Criteria predicate phù hợp.

Không nên cho phép một parameter đầu vào điều khiển toán tử tự do như `=`, `LIKE`, `IN`, `IS NULL` hoặc một biểu thức HQL đầy đủ. Nếu API hỗ trợ bộ lọc phức tạp, khai báo một DSL cấu trúc có schema chặt, số toán tử được phép và giới hạn số điều kiện; ánh xạ DSL thành predicate của ORM.

### Log, hiệu năng và tính ổn định

Một query parameterized vẫn có thể trả quá nhiều hàng hoặc chạy quá lâu nếu người dùng được phép gửi danh sách ID rất lớn, pattern `LIKE` quá rộng hoặc khoảng thời gian không giới hạn. Nên áp dụng pagination, `setMaxResults`, quota, index và timeout phù hợp với DB/provider. Khi truy vấn nhạy cảm thất bại, không phản hồi nguyên chuỗi HQL, tên bảng nội bộ, stack trace hay toàn bộ parameter cho người gọi.

## 13. Kịch bản kiểm thử named parameter trong ORM

Bộ test nên có đơn vị kiểm tra validation/query construction và **integration test chạy ORM với database thử nghiệm**. Vì một số chi tiết HQL, native SQL, `IN` và `LIKE` phụ thuộc phiên bản provider/dialect, integration test giúp xác nhận hành vi thực thay vì chỉ đoán từ chuỗi HQL.

| Trường hợp | Input | Kỳ vọng |
| --- | --- | --- |
| Giá trị bình thường | Email `alice@example.org` | Trả đúng các entity khớp; giá trị được bind |
| Dấu nháy | Email `O'Reilly@example.org` | Không gây lỗi cú pháp HQL do ghép chuỗi |
| Payload injection | Email `' OR '1'='1` | Được xem là một chuỗi email, không mở rộng tập kết quả |
| Dấu chấm phẩy/comment | Chuỗi chứa `;`, `--` | Không tạo thêm mệnh đề hoặc lệnh |
| Null không được phép | `status = null` ở API bắt buộc enum | Bị từ chối trước truy vấn |
| LIKE literal | `100%_sale` | Tìm đúng ký tự `%` và `_` khi contract yêu cầu literal |
| LIKE wildcard có chủ đích | Pattern dùng `%` theo tính năng công bố | Ngữ nghĩa được kiểm soát, kết quả bị giới hạn |
| Collection bình thường | `ids` có 2 UUID hợp lệ | Dùng collection parameter; trả bản ghi khớp trong phạm vi |
| Collection rỗng | `ids = []` | Theo contract trả kết quả rỗng, không tạo SQL `IN ()` lỗi |
| Collection quá lớn | 10.000 ID khi giới hạn 100 | Reject trước truy vấn |
| Sort field lạ | `sort = "passwordHash"` | Reject vì ngoài allowlist |
| HQL fragment do client gửi | `sort = "createdAt desc, ... "` | Không được nội suy; chỉ chọn literal enum |
| Tenant khác | `orderId` có thật nhưng thuộc tenant khác | Không trả dữ liệu; điều kiện quyền được kiểm tra |
| Runtime thiếu quyền bảng nhạy cảm | Cố truy cập entity/table ngoài phạm vi | Bị DB/authorization từ chối |
| Lỗi driver/DB | DB timeout | Báo lỗi hệ thống phù hợp; không quy thành “invalid input” |
| Output XSS | Kết quả DB chứa markup từ nguồn ngoài | UI encode/sanitize, không chạy script |

### Ví dụ kiểm chứng ý tưởng

Trong integration test, thêm vào database hai bản ghi có cùng `status` nhưng thuộc hai tenant khác nhau, sau đó gọi service bằng principal tenant A. Dù client cố đặt tham số `tenantId` của tenant B trong body, danh sách trả về phải chỉ chứa dữ liệu tenant A. Thêm một bản ghi `customerEmail` chứa chuỗi có dấu nháy hoặc token giống HQL: truy vấn bằng parameter phải tìm đúng giá trị đó, không làm thay đổi điều kiện `WHERE`.

Khi test mã tạo `ORDER BY` động, phải kiểm tra **query chỉ chứa một trong các fragment đã định** và tất cả input khác bị reject trước khi query được gửi tới DB. Đối với native SQL, thử trên đúng provider/dialect được triển khai. Với `IN`, thử mảng rỗng, mảng vượt giới hạn, ID của tenant khác và kiểu phần tử không hợp lệ.

Nên kiểm tra cả **tác dụng phụ**: nếu validation hoặc authorization thất bại, không có bản ghi bị sửa, job được tạo, thông báo gửi đi hoặc truy vấn trái quyền nào được thực hiện. Test với role DB ít quyền giúp xác nhận lớp phòng vệ thực tế, không chỉ hành vi của một mock `EntityManager`.

## 14. Checklist khi review truy vấn HQL/JPQL

1. Mọi giá trị từ HTTP, queue, email, file hoặc API đối tác có được truyền qua `setParameter`, `@Param` hoặc binding API tương đương không?
2. Có bất kỳ chuỗi nối hoặc nội suy nào đưa input chưa tin cậy trực tiếp vào `createQuery`, `@Query` hoặc `createNativeQuery` không?
3. Query đang viết bằng **entity/property của HQL/JPQL** hay native **table/column SQL**? Cú pháp parameter phù hợp với provider/dialect chưa?
4. Tên entity, property, direction, toán tử và `JOIN` có được chọn từ query template/allowlist hoặc Criteria API, thay vì từ fragment do client gửi không?
5. Named parameter có tên cố định, được bind chính xác, không nằm trong dấu nháy và không bị bỏ sót ở nhánh query tùy chọn không?
6. `LIKE` có contract về wildcard, `IN` có giới hạn số phần tử và chính sách collection rỗng, còn `null` có ngữ nghĩa rõ ràng không?
7. Các tham số tenant, user identity và quyền truy cập có nguồn đáng tin cậy và được kiểm tra ở từng object/action không?
8. Role ORM/DB có quyền tối thiểu; query có pagination, quota và timeout theo nhu cầu không?
9. Kết quả query khi được đưa sang HTML, template, command hoặc LLM có được xử lý an toàn theo ngữ cảnh không?
10. Đã có integration test với input có cú pháp HQL/SQL, tình huống cross-tenant, truy vấn native và quyền DB thực tế chưa?

**Ghi nhớ:** Named parameter là cách **truyền giá trị** vào HQL/JPQL mà không biến giá trị ấy thành cú pháp truy vấn. Hãy viết query do ứng dụng kiểm soát, bind toàn bộ dữ liệu bằng API của ORM, ánh xạ cấu trúc động từ allowlist/Criteria API và kiểm tra quyền riêng biệt. ORM giúp thao tác dữ liệu thuận tiện, nhưng chỉ việc sử dụng ORM không tự ngăn HQL/SQL injection hay những rủi ro ở downstream.
