# ORM query concatenation: Vì sao ghép chuỗi truy vấn vẫn gây injection khi dùng ORM?

## 1. Vấn đề cốt lõi

**Object–Relational Mapping (ORM)** giúp ứng dụng thao tác với thực thể và quan hệ dưới dạng đối tượng, thay vì tự viết toàn bộ câu SQL cho mọi trường hợp. Nhưng **dùng ORM không đồng nghĩa với miễn nhiễm injection**. Nhiều ORM vẫn cung cấp ngôn ngữ truy vấn dạng chuỗi như **HQL (Hibernate Query Language)**, **JPQL (Jakarta Persistence Query Language)** hoặc API để thực thi SQL gốc. Nếu lập trình viên nối dữ liệu không tin cậy vào chuỗi mà parser coi là cú pháp, injection vẫn có thể xảy ra.

Ví dụ một ứng dụng Java/Hibernate tra cứu tài khoản theo email:

```java
// KHÔNG AN TOÀN: email lấy từ request được nối vào HQL.
String hql = "select u from User u where u.email = '" + email + "'";
List<User> users = session.createQuery(hql, User.class).getResultList();
```

Ứng dụng muốn thực hiện điều kiện **`email` bằng đúng giá trị người dùng cung cấp**. Nhưng vì chuỗi email nằm ngay trong nguồn HQL, ký tự có ý nghĩa với cú pháp truy vấn có thể thay đổi điều kiện hoặc khiến parser hiểu một biểu thức khác. ORM không thể đoán phần nào của chuỗi là giá trị chưa đáng tin nếu code đã trộn chúng trước khi gọi `createQuery`.

Mẫu tốt hơn:

```java
String hql = "select u from User u where u.email = :email";
List<User> users = session.createQuery(hql, User.class)
    .setParameter("email", email)
    .getResultList();
```

Ở mẫu thứ hai, **cấu trúc HQL cố định**, còn giá trị email đi qua **API binding**. Đó là nguyên tắc quan trọng nhất của bài.

Bài thuộc chương **ORM và HQL** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tập trung vào injection khi dữ liệu không tin cậy được diễn giải thành truy vấn, lệnh hay cú pháp thực thi qua SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; đồng thời xem xét tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Chủ đề ở đây đi sâu vào **ghép chuỗi truy vấn ORM/HQL**, nhưng luôn phân biệt phòng ngừa injection với validation, phân quyền và giới hạn tài nguyên.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt HQL, JPQL, SQL gốc, phương thức truy vấn ORM có cấu trúc và ngữ cảnh thực thi của chúng.
2. Nhận diện input bị nối vào **cú pháp truy vấn** thay vì truyền thành **giá trị được bind**.
3. Dùng `setParameter` và API biểu thức/Criteria phù hợp cho các giá trị; dùng allowlist cho entity, thuộc tính, toán tử và `ORDER BY` động.
4. Thiết kế bộ lọc tùy chọn, danh sách `IN`, tìm kiếm `LIKE`, sort và phân trang mà không nhận SQL/HQL fragment từ client.
5. Kiểm thử chống injection, kiểm soát quyền đối tượng và các tác động hiệu năng, kể cả khi code đã sử dụng ORM.

## 2. HQL/JPQL không phải SQL gốc, nhưng vẫn là ngôn ngữ thực thi

HQL và JPQL thường dùng **tên entity và thuộc tính ánh xạ** thay vì trực tiếp dùng tên bảng/cột của database. Hibernate xử lý truy vấn HQL/JPQL, kiểm tra ngữ nghĩa dựa trên mô hình entity rồi sinh truy vấn SQL phù hợp với database.

Ví dụ minh họa:

```java
// HQL/JPQL: User là entity; email là thuộc tính của entity.
String jpql = "select u from User u where u.email = :email";

// SQL gốc: users là tên bảng; email là cột dữ liệu.
String sql = "select id, email from users where email = :email";
```

Hai chuỗi **không được coi là tương đương hoàn toàn**: JPQL có giới hạn và cú pháp theo đặc tả Jakarta Persistence; HQL của Hibernate có các phần mở rộng riêng; SQL gốc theo dialect database. Tuy vậy, cả ba đều có parser hiểu **cấu trúc truy vấn**, nên tất cả đều cần phân tách dữ liệu khỏi cú pháp.

| Hình thức | Ai diễn giải cấu trúc? | Điểm dễ sai nếu ghép chuỗi |
| --- | --- | --- |
| **JPQL** | Persistence provider dựa trên entity model | Input vào biểu thức `where`, `order by`, đường thuộc tính |
| **HQL** | Hibernate và những phần mở rộng của HQL | HQL fragment, tên entity, điều kiện, hàm và cấu trúc query |
| **Native SQL trong ORM** | Database sau khi ORM/driver chuyển lệnh | SQL injection giống với mọi ứng dụng dùng SQL |
| **Criteria API / query DSL có kiểu** | Builder tạo cây biểu thức, provider biên dịch ra SQL | Dùng raw SQL fragment, tự chọn thuộc tính tùy ý hoặc bỏ validation |
| **Repository method có sẵn** | Framework tạo truy vấn từ cấu hình/phương thức | Tham số thường là dữ liệu, nhưng vẫn phải kiểm tra custom query và quyền |

**HQL injection không có nghĩa là database chắc chắn thực thi nhiều statement**. Mức khai thác phụ thuộc ngữ pháp HQL, phiên bản provider, mô hình entity, quyền kết nối và cách xây query. Rủi ro đúng cần chỉ ra là **dữ liệu không tin cậy đã được đặt vào vùng parser hiểu là cú pháp**, từ đó có thể làm thay đổi truy vấn ngoài ý định.

### Luồng dữ liệu và trust boundary

```mermaid
flowchart TD
    A["Query parameter / JSON / form / dữ liệu lưu trữ"] --> B["Code ứng dụng"]
    B --> C{"Dữ liệu được truyền vào đâu?"}
    C -->|"Ghép vào query string"| D["HQL/JPQL source chịu ảnh hưởng từ input"]
    D --> E["ORM parse và biên dịch truy vấn đã bị thay đổi"]
    E --> F["Truy vấn SQL ngoài ý định"]
    C -->|"setParameter / Criteria value"| G["Cấu trúc query do ứng dụng kiểm soát"]
    G --> H["Giá trị được binding"]
    H --> I["SQL được tạo theo cấu trúc dự kiến"]
    I --> J["Kiểm tra phạm vi quyền và giới hạn tài nguyên"]
```

Các nhánh là mô hình khái niệm; trên hệ thống thực, kiểm tra quyền cần diễn ra **trước hoặc ngay trong thao tác lấy/ghi dữ liệu**, chứ không phải chỉ sau khi SQL đã thực thi.

## 3. Mẫu lỗi điển hình: nối giá trị vào HQL

Giả sử entity `User` có thuộc tính `email`. Endpoint `GET /users?email=...` thực hiện:

```java
public List<User> findByEmailUnsafe(Session session, String email) {
    String hql =
        "select u from User u where u.email = '" + email + "'";
    return session.createQuery(hql, User.class).getResultList();
}
```

Khi `email` là `alice@example.test`, câu truy vấn trông bình thường. Nhưng nếu giá trị chứa dấu nháy và các token có ý nghĩa trong HQL, parser có thể không còn hiểu toàn bộ input là **một chuỗi email duy nhất**. Ví dụ một giá trị thử nghiệm có cấu trúc điều kiện luôn đúng có thể khiến truy vấn thay đổi phạm vi lọc trong những trường hợp parser hỗ trợ; không nên phụ thuộc vào một chuỗi thử nhất định giữa các phiên bản Hibernate để kết luận bảo mật.

Đây là **HQL/JPQL injection qua query concatenation**. Cần sửa ở nơi xây query, không chỉ ngăn vài ký tự của email:

```java
public List<User> findByEmail(Session session, String email) {
    String hql = "select u from User u where u.email = :email";
    return session.createQuery(hql, User.class)
        .setParameter("email", email)
        .getResultList();
}
```

Mã trên vẫn cho phép email chứa dấu nháy theo đúng quy tắc dữ liệu của ứng dụng. Giá trị được truyền riêng, nên nội dung của email không trở thành token điều khiển `where`.

### 3.1. Không coi `replace()` và HTML escaping là biện pháp sửa

```java
// Không nên sử dụng việc sửa chuỗi như cơ chế chống HQL injection.
String cleaned = email.replace("'", "");
String hql = "select u from User u where u.email = '" + cleaned + "'";
```

Lỗi của thiết kế là **nối dữ liệu vào ngữ pháp**, không phải sự hiện diện của một ký tự duy nhất. Việc cắt dấu nháy còn làm mất dữ liệu hợp lệ. `htmlEscape` bảo vệ một ngữ cảnh HTML phù hợp, không có nhiệm vụ tạo literal HQL an toàn. Cách đúng là **query structure cố định + bind parameter**.

### 3.2. Đầu vào lưu trong database vẫn có thể gây injection

Một tên báo cáo do người dùng tạo có thể được lưu bằng SQL binding hoàn toàn an toàn. Nếu sau đó hệ thống lấy tên báo cáo, nối vào HQL để tìm bản ghi liên quan, lỗi injection xuất hiện ở **thời điểm sử dụng lại**:

```java
// Tên từ database vẫn có thể bắt nguồn từ người dùng.
String reportName = report.getName();

// KHÔNG AN TOÀN: dữ liệu được nâng thành HQL source.
String hql = "from Report r where r.name = '" + reportName + "'";
```

Đây là một dạng **second-order injection**. Mức tin cậy của dữ liệu không tự tăng chỉ vì nó đã được lưu trữ hoặc đã đi qua một lớp ORM trước đó.

## 4. Binding đúng với Hibernate và Jakarta Persistence

### 4.1. Named parameter

Ví dụ với `jakarta.persistence.EntityManager`:

```java
public List<User> findUsersByEmail(
        EntityManager em,
        long tenantId,
        String email) {
    String jpql =
        "select u from User u " +
        "where u.tenantId = :tenantId and u.email = :email";

    return em.createQuery(jpql, User.class)
        .setParameter("tenantId", tenantId)
        .setParameter("email", email)
        .setMaxResults(50)
        .getResultList();
}
```

`:tenantId` và `:email` là **chỗ giữ giá trị**. Chuỗi truy vấn có thể là hằng số hoặc được ghép từ những **đoạn cú pháp cố định do ứng dụng kiểm soát**; điều không được làm là đưa dữ liệu người dùng trực tiếp vào vị trí parser xử lý cú pháp.

`setMaxResults(50)` giới hạn số thực thể trả về ở lớp query; nó không bảo đảm mọi truy vấn sẽ có chi phí nhỏ. Độ chọn lọc, index, join và kế hoạch truy vấn vẫn cần được đánh giá.

### 4.2. Positional parameter

JPQL cũng hỗ trợ tham số vị trí:

```java
List<User> results = em.createQuery(
        "select u from User u where u.email = ?1",
        User.class)
    .setParameter(1, email)
    .getResultList();
```

Trong JPQL chuẩn, positional parameter có dạng `?1`, `?2`...; không được đánh đồng mọi kiểu placeholder `?` của JDBC/SQL với cú pháp JPQL. Đọc tài liệu API của phiên bản provider khi chuyển đổi giữa Hibernate HQL, JPA và native SQL. **Named parameter** thường giúp code dễ review hơn khi truy vấn có nhiều điều kiện.

### 4.3. Giá trị được bind không chỉ là string

Có thể bind số, ngày, enum và các kiểu được provider hỗ trợ. **Binding không thay thế type validation**: `page` vẫn phải là số nguyên phù hợp, `status` vẫn phải thuộc enum, và `tenantId` vẫn phải đến từ nguồn đã được xác thực.

```java
TypedQuery<Ticket> query = em.createQuery(
    "select t from Ticket t " +
    "where t.tenantId = :tenantId " +
    "and t.createdAt >= :fromDate",
    Ticket.class
);

query.setParameter("tenantId", currentTenantId);
query.setParameter("fromDate", fromDate);
```

Trong ví dụ, `currentTenantId` phải phản ánh tenant được cấp quyền; `fromDate` phải được parse thành kiểu ngày/giờ có timezone đúng nghiệp vụ. Việc truyền dữ liệu an toàn vào query không xác nhận tự động ý nghĩa hay quyền sử dụng của dữ liệu.

## 5. Truy vấn động: phần nào được nối, phần nào không?

Không phải mọi thao tác nối chuỗi đều là lỗ hổng. Nối **các fragment hằng số cố định do lập trình viên viết** để lắp một truy vấn động có thể an toàn, nếu **mọi giá trị chưa tin cậy vẫn được bind**, còn mọi lựa chọn cấu trúc chỉ đến từ allowlist.

Ví dụ API cho lọc ticket theo trạng thái tùy chọn:

```java
public List<Ticket> searchTickets(
        EntityManager em,
        long currentTenantId,
        String requestedStatus) {

    StringBuilder jpql = new StringBuilder(
        "select t from Ticket t where t.tenantId = :tenantId"
    );

    if (requestedStatus != null) {
        jpql.append(" and t.status = :status");
    }
    jpql.append(" order by t.createdAt desc, t.id desc");

    TypedQuery<Ticket> query =
        em.createQuery(jpql.toString(), Ticket.class);
    query.setParameter("tenantId", currentTenantId);

    if (requestedStatus != null) {
        query.setParameter("status", requestedStatus);
    }
    return query.setMaxResults(50).getResultList();
}
```

Các phần được nối vào `StringBuilder` là **chuỗi do ứng dụng sở hữu**: `" and t.status = :status"` và `" order by ..."`. `requestedStatus` chỉ được đưa vào `setParameter`. Đây là sự khác biệt cốt lõi với:

```java
// KHÔNG AN TOÀN: giá trị user trực tiếp thành HQL source.
jpql.append(" and t.status = '" + requestedStatus + "'");
```

Hàm minh họa chưa có type/enum validation cho `requestedStatus`; một API thực tế nên nhận enum hoặc kiểm tra giá trị trong allowlist như `OPEN`, `PENDING`, `CLOSED` theo nghiệp vụ.

### 5.1. Lỗi “đã binding phần lớn giá trị”

Một truy vấn có thể binding `tenantId` và `email` đúng cách nhưng vẫn ghép `orderBy` hoặc `filterClause` từ client:

```java
String hql =
    "select u from User u " +
    "where u.tenantId = :tenantId " +
    "order by " + requestSort;
```

Việc một số giá trị đã được bind **không làm các phần còn lại an toàn**. Mỗi vị trí động trong nguồn HQL cần được phân loại: **giá trị** (bind) hay **cấu trúc** (hằng số/allowlist/Criteria expression).

### 5.2. Dynamic operator cũng là cú pháp

Ví dụ nhu cầu cho chọn phép so sánh `eq`, `gt`, `lt`. Không cho client gửi nguyên toán tử JPQL như `=`, `>`, `or` hoặc một expression tùy ý rồi nối vào câu truy vấn. Có thể:

- Khai báo enum nghiệp vụ `EQ`, `GT`, `LT`.
- Ánh xạ mỗi lựa chọn sang một biểu thức được viết sẵn, hoặc dựng `CriteriaBuilder.equal`/`greaterThan`/`lessThan`.
- Bind dữ liệu so sánh dưới dạng giá trị.
- Kiểm tra kiểu và mối quan hệ giữa trường được chọn với phép so sánh: không phải mọi phép so sánh đều hợp lệ trên mọi loại dữ liệu.

## 6. `ORDER BY`: tên thuộc tính và chiều sắp xếp đều cần allowlist

Phần `ORDER BY` có hai dạng cấu trúc động thường gặp:

1. **Sort field:** sắp theo `createdAt`, `title` hay `priority`.
2. **Sort direction:** `ASC` hay `DESC`.

Chúng không phải là giá trị có thể thay trực tiếp bằng `setParameter("sort", ...)` hoặc `setParameter("direction", ...)`. Nếu dùng `ORDER BY :sort`, tham số được coi như một **giá trị biểu thức**, không phải tên thuộc tính được chèn một cách an toàn; hành vi cụ thể phụ thuộc ngữ pháp/provider.

### 6.1. Ánh xạ khóa API thành HQL fragment cố định

```java
private static final Map<String, String> SORT_PATHS = Map.of(
    "created", "t.createdAt",
    "title", "t.title",
    "priority", "t.priority"
);

private static final Map<String, String> SORT_DIRECTIONS = Map.of(
    "asc", "asc",
    "desc", "desc"
);

public static String buildOrderBy(String sort, String direction) {
    String path = SORT_PATHS.get(sort);
    String keyword = SORT_DIRECTIONS.get(direction);

    if (path == null || keyword == null) {
        throw new IllegalArgumentException("Unsupported sort option");
    }

    return " order by " + path + " " + keyword +
           ", t.id " + keyword;
}
```

Tất cả string cuối cùng dùng để dựng cú pháp đều đến từ mapping **do server khai báo**. Người dùng chỉ chọn khóa `created`, `title`, `priority` và `asc`, `desc`; không được gửi nguyên thuộc tính HQL, dấu phẩy, biểu thức hàm hay keyword.

Hàm giả định các tham số đã được parse thành **một string**. Ở biên HTTP cần kiểm tra duplicate query parameter, kiểu dữ liệu, quy tắc chữ hoa/thường và giá trị rỗng theo hợp đồng API. Không kiểm tra phiên bản đã chuyển chữ thường rồi nối lại input gốc.

### 6.2. Tại sao cần tiêu chí phụ?

Nếu nhiều ticket có cùng `createdAt`, thứ tự giữa chúng không được bảo đảm chỉ bằng một cột sort. Thêm `t.id` làm **tie-breaker** giúp tạo thứ tự xác định trong một trạng thái dữ liệu:

```hql
order by t.createdAt desc, t.id desc
```

Với phân trang, nó giảm nguy cơ kết quả bị đảo giữa các lần đọc khi có giá trị trùng. Tuy nhiên, khi dữ liệu được thêm/sửa giữa các request, offset pagination vẫn có thể gặp vấn đề; keyset/cursor pagination cần điều kiện so sánh nhất quán với thứ tự đã chọn.

### 6.3. Không dùng tên entity/thuộc tính do client cung cấp trực tiếp

Một API báo cáo đa loại đối tượng có thể muốn người dùng chọn `entityType=user` hoặc `entityType=invoice`. Không được tạo HQL như:

```java
// KHÔNG AN TOÀN: tên entity do client quyết định.
String hql = "select e from " + requestEntity + " e";
```

Thay vào đó, ánh xạ lựa chọn sang **những repository/hàm nghiệp vụ riêng** hoặc danh sách entity được phép. Entity/thuộc tính còn liên quan **phân quyền và phạm vi dữ liệu**: dù tên hợp lệ theo allowlist, một người dùng vẫn có thể không được phép truy vấn loại dữ liệu đó.

## 7. Criteria API: tạo cây biểu thức thay vì tự ghép nguồn query

**Jakarta Persistence Criteria API** cho phép ứng dụng xây cấu trúc truy vấn bằng đối tượng Java. Khi cần nhiều điều kiện động hoặc sort phức tạp, cách này có thể dễ giới hạn cấu trúc hơn các mảnh HQL nối chuỗi.

Ví dụ:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Order;
import jakarta.persistence.criteria.Path;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;

import java.util.ArrayList;
import java.util.List;

public List<Ticket> searchWithCriteria(
        EntityManager em,
        long currentTenantId,
        String status,
        String sortKey,
        boolean descending) {

    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Ticket> cq = cb.createQuery(Ticket.class);
    Root<Ticket> ticket = cq.from(Ticket.class);

    List<Predicate> conditions = new ArrayList<>();
    conditions.add(cb.equal(ticket.get("tenantId"), currentTenantId));

    if (status != null) {
        conditions.add(cb.equal(ticket.get("status"), status));
    }

    Path<?> sortPath;
    switch (sortKey) {
        case "created":
            sortPath = ticket.get("createdAt");
            break;
        case "title":
            sortPath = ticket.get("title");
            break;
        default:
            throw new IllegalArgumentException("Unsupported sort field");
    }

    Order primary = descending
        ? cb.desc(sortPath)
        : cb.asc(sortPath);
    Order stable = descending
        ? cb.desc(ticket.get("id"))
        : cb.asc(ticket.get("id"));

    cq.select(ticket);
    cq.where(cb.and(conditions.toArray(new Predicate[0])));
    cq.orderBy(primary, stable);

    TypedQuery<Ticket> query = em.createQuery(cq);
    return query.setMaxResults(50).getResultList();
}
```

Điểm an toàn:

- `status` và `currentTenantId` được dùng làm **giá trị trong Predicate**, không bị nối vào HQL string.
- `sortKey` chỉ có thể chọn `createdAt` hoặc `title`, là hai đường thuộc tính **viết cố định trong code**.
- Chiều sắp xếp là một `boolean` đã parse đúng kiểu; `cb.asc`/`cb.desc` tạo biểu thức thay vì ghép keyword từ input.
- `t.id` là tiêu chí phụ để tạo thứ tự ổn định.

**Giới hạn:** Criteria API không tự quyết định ai được truy cập ticket, số dòng tối đa bao nhiêu hoặc field nào được cho sort. Nếu truyền tên property tùy ý vào `root.get(userField)` hoặc dùng SQL fragment tùy ý trong API hỗ trợ biểu thức thô, vẫn có rủi ro logic và kiểm soát quyền. Điều kiện tenant ở ví dụ chỉ là **một lớp scope**; hệ thống có ACL theo ticket phải áp dụng thêm.

### 7.1. Nên chọn HQL cố định hay Criteria?

Không có một lựa chọn bắt buộc:

- **HQL/JPQL cố định + binding**: dễ đọc, dễ review, phù hợp truy vấn ngắn và ít nhánh.
- **HQL/JPQL động từ những fragment cố định + binding**: phù hợp điều kiện tùy chọn đơn giản, miễn là mọi phần nối đều do server sở hữu.
- **Criteria API/DSL có kiểu**: phù hợp nhiều điều kiện động, giúp tạo cây cú pháp bằng API thay vì chắp chuỗi. Cần allowlist và kiểm tra quyền như nhau.

Mục tiêu là **kiểm soát cấu trúc**, không phải chỉ thay tên API.

## 8. Bộ lọc `IN`, `LIKE` và các toán tử dễ bị hiểu sai

### 8.1. Danh sách `IN`

Một request tìm nhiều trạng thái có thể gửi `statuses=["OPEN", "CLOSED"]`. Tránh nối danh sách đã quote thủ công vào truy vấn:

```java
// KHÔNG AN TOÀN: tự tạo chuỗi HQL "in ('...','...')" từ input.
String hql = "select t from Ticket t where t.status in (" +
             joinedStatuses + ")";
```

Hibernate hỗ trợ binding tham số danh sách theo API và phiên bản, chẳng hạn `setParameterList` trong Hibernate Query:

```java
List<String> statuses = List.of("OPEN", "CLOSED");

List<Ticket> tickets = session.createQuery(
        "select t from Ticket t " +
        "where t.tenantId = :tenantId " +
        "and t.status in :statuses",
        Ticket.class)
    .setParameter("tenantId", currentTenantId)
    .setParameterList("statuses", statuses)
    .setMaxResults(50)
    .getResultList();
```

Ví dụ này minh họa API của **Hibernate**; cú pháp và overload binding collection cần được đối chiếu với phiên bản Hibernate/JPA đang dùng. Với JPA Criteria, có thể tạo predicate `path.in(collection)` theo API. Dù dùng cơ chế nào, vẫn phải:

1. Giới hạn **số phần tử** và loại bỏ/kiểm tra phần tử sai kiểu.
2. Kiểm tra **giá trị enum hợp lệ** nếu `status` thuộc tập hữu hạn.
3. Quy định ý nghĩa của **danh sách rỗng** trước khi gọi database; nhiều provider có quy tắc/giới hạn khác nhau.
4. Tránh yêu cầu có danh sách quá lớn gây quá tải hoặc vượt giới hạn số bind parameter của driver/database.

Binding collection làm giảm rủi ro biến giá trị thành cú pháp; nó **không tự giới hạn tài nguyên** hay quyền truy cập.

### 8.2. `LIKE` và ký tự wildcard

Với tìm kiếm tên, ứng dụng có thể dùng:

```java
String jpql =
    "select u from User u " +
    "where u.tenantId = :tenantId and u.displayName like :pattern";

return em.createQuery(jpql, User.class)
    .setParameter("tenantId", currentTenantId)
    .setParameter("pattern", "%" + term + "%")
    .setMaxResults(50)
    .getResultList();
```

`term` được bind, nên không thay đổi cú pháp HQL. Nhưng `%` và `_` có thể là wildcard của `LIKE`: người dùng nhập những ký tự này có thể thay đổi **ngữ nghĩa tìm kiếm**, dù không phải injection vào parser. Nếu sản phẩm cần **tìm chuỗi literal**, phải escape ký tự wildcard theo cú pháp `LIKE ... ESCAPE` mà engine/dialect hỗ trợ, kèm phép binding phù hợp.

Ngoài ra, tìm kiếm chứa wildcard ở đầu có thể không tận dụng index thông thường; cần đo kế hoạch truy vấn. **An toàn cú pháp** không đồng nghĩa **ngữ nghĩa nghiệp vụ đúng** hoặc truy vấn có chi phí thấp.

### 8.3. Các biểu thức động khác

`GROUP BY`, `HAVING`, hàm tổng hợp, `JOIN`, `SELECT` projection và các toán tử so sánh cũng mang cấu trúc. Nếu client có thể tự gửi một chuỗi `groupByClause`, `selectExpression` hoặc `whereFragment`, ORM sẽ không tự biết phần đó đến từ nguồn không tin cậy.

Thiết kế thay thế là cho client chọn **mã nghiệp vụ hữu hạn** (ví dụ `metric=count`, `groupBy=month`), sau đó ánh xạ sang các biểu thức mà ứng dụng đã định nghĩa và kiểm thử. Kiểm tra quyền từng trường được phép xuất cũng quan trọng như việc kiểm soát cú pháp.

## 9. Native SQL đi qua ORM vẫn có nguy cơ SQL injection

Nhiều ứng dụng dùng ORM cho phần lớn tác vụ nhưng dùng native SQL để tối ưu báo cáo. Đây là bề mặt đáng rà soát:

```java
// KHÔNG AN TOÀN: ORM chỉ là đường gọi xuống database.
String sql =
    "select id, amount from invoices where customer_id = " +
    requestedCustomerId;

List<?> rows = em.createNativeQuery(sql).getResultList();
```

Phiên bản có binding:

```java
List<?> rows = em.createNativeQuery(
        "select id, amount from invoices " +
        "where tenant_id = :tenantId and customer_id = :customerId")
    .setParameter("tenantId", currentTenantId)
    .setParameter("customerId", requestedCustomerId)
    .getResultList();
```

Ở đây, phép nối phần giá trị đã được loại bỏ. Tuy vậy:

- Phải xác định người gọi **có quyền với customerId** trong tenant; chỉ kiểm tra tenant chưa chắc đủ.
- `createNativeQuery` sử dụng SQL dialect thực tế; không giả định mọi đặc điểm HQL/JPQL áp dụng cho SQL gốc.
- Những phần cấu trúc động như tên bảng, tên cột và chiều sort vẫn cần allowlist hoặc API biểu thức phù hợp.
- Native SQL có thể đi ngoài một số cơ chế tiện ích của ORM (ví dụ filter tự động, entity lifecycle hoặc giả định multitenancy); phải kiểm tra chính xác cơ chế nào còn hiệu lực trong đường thực thi đó.

**Một dự án “dùng Hibernate” vẫn có thể chứa các chuỗi SQL thô**. Rà soát phải bao phủ cả `createQuery`, `createNativeQuery`, các annotation `@Query` tùy biến và nơi gọi API query text của framework.

## 10. ORM không thay thế authorization

### 10.1. Parameterized query vẫn có thể là BOLA/IDOR

Giả sử API nhận `documentId` từ URL rồi dùng HQL:

```java
Document document = em.createQuery(
        "select d from Document d where d.id = :id",
        Document.class)
    .setParameter("id", requestedDocumentId)
    .getSingleResult();
```

Truy vấn này **không ghép dữ liệu vào cấu trúc HQL**, nhưng vẫn có thể trả một tài liệu người gọi không được phép đọc. Vấn đề ở đây là **authorization cấp đối tượng**, không phải HQL injection.

Một thiết kế phải kiểm tra quyền theo **subject + action + resource + context**. Chẳng hạn, nếu mô hình cho phép đọc tất cả tài liệu thuộc tenant:

```java
String jpql =
    "select d from Document d " +
    "where d.id = :id and d.tenantId = :tenantId";
```

Các giá trị `id` và `tenantId` được bind, trong đó `tenantId` lấy từ principal/session do server xác thực. Nhưng nếu mỗi tài liệu có ACL riêng, truy vấn còn phải kiểm tra **quyền read đối với tài liệu cụ thể**. Một điều kiện tenant đơn lẻ không tự đủ cho mọi ứng dụng.

### 10.2. Lựa chọn cột/entity cũng có tác động đến quyền

Một allowlist có thể chỉ cho phép `sort=name`, `sort=salary`, `sort=created` về mặt cú pháp. Nhưng nếu người dùng không có quyền xem hoặc phân tích trường `salary`, chính sách cần **loại lựa chọn đó** đối với role hiện tại hoặc không cung cấp chức năng này. Allowlist về cú pháp và authorization về dữ liệu là hai câu hỏi khác nhau.

### 10.3. Truy vấn cập nhật/xóa hàng loạt càng cần scope rõ ràng

Ví dụ HQL update với tham số:

```java
int affected = em.createQuery(
        "update Ticket t set t.status = :newStatus " +
        "where t.id = :ticketId " +
        "and t.tenantId = :tenantId")
    .setParameter("newStatus", newStatus)
    .setParameter("ticketId", ticketId)
    .setParameter("tenantId", currentTenantId)
    .executeUpdate();
```

Điều này vẫn cần kiểm tra **người gọi có quyền sửa ticket**, **đường chuyển trạng thái có hợp lệ** và **giao dịch xử lý đúng trạng thái đồng thời**. Hàm `executeUpdate` không chứng minh quyền cập nhật chỉ vì giá trị đã binding. Với bulk update/delete, cũng phải xét đặc tính của provider về persistence context và entity lifecycle; không tự giả định mọi callback hoặc kiểm tra cấp entity sẽ chạy như thao tác sửa từng object.

## 11. Tác động tới availability và giới hạn tài nguyên

Ngay cả query có giá trị được bind và cấu trúc từ allowlist cũng có thể tốn tài nguyên. Các nguyên nhân thường gặp:

- Truy vấn `LIKE` bắt đầu bằng wildcard trên bảng dữ liệu lớn.
- `ORDER BY` trên nhiều cột hoặc biểu thức không có index phù hợp.
- `JOIN` hoặc fetch nhiều quan hệ gây tăng số dòng trung gian.
- Danh sách `IN` quá dài, gây chi phí parse/plan hoặc vượt giới hạn parameter.
- `OFFSET` sâu, lọc điều kiện rộng hoặc thiếu index phân vùng tenant.
- Nhiều request tương tự làm cạn connection pool hoặc worker.

Cần kết hợp **semantic validation** (độ dài chuỗi, số điều kiện, số phần tử `IN`), `setMaxResults`, phạm vi tenant, timeout/cancellation, quota và index phù hợp. Với JPA có thể gặp query hint thời gian chờ như `jakarta.persistence.query.timeout` (đơn vị mili giây), nhưng mức hỗ trợ và hiệu lực hủy truy vấn phụ thuộc provider/database; phải kiểm tra trong môi trường thực tế.

Ngoài timeout ở request HTTP, hãy quan sát liệu database query có **thực sự bị dừng**, connection có được trả về pool và transaction/lock có được giải phóng. Việc client ngừng chờ không nhất thiết khiến engine ngừng xử lý.

## 12. Tích hợp với các ngữ cảnh injection khác

ORM chỉ bảo vệ **đường tạo và thực thi truy vấn** khi được dùng đúng. Dữ liệu từ ORM có thể được đưa tới một bộ diễn giải khác ở bước tiếp theo:

| Điểm đến sau ORM | Mẫu rủi ro | Phòng vệ đúng ngữ cảnh |
| --- | --- | --- |
| **SQL/HQL khác** | Lấy field đã lưu rồi nối vào query source mới | Tiếp tục binding, allowlist cấu trúc và tránh second-order injection |
| **NoSQL** | Chuyển object từ client hoặc ORM vào filter chứa toán tử không kiểm soát | Kiểm tra schema, kiểu, tạo filter phía server |
| **OS command** | Dùng tên tệp/tài khoản lấy từ DB ghép vào chuỗi shell | Executable cố định, mảng đối số, kiểm tra option/quyền |
| **LDAP/XPath** | Dùng thuộc tính từ entity để nối filter/biểu thức | Escape/bind giá trị theo ngữ pháp của engine |
| **Template phía server** | Nối field từ DB vào nguồn template | Template cố định, variable binding |
| **HTML/DOM (XSS)** | Chèn kết quả ORM vào HTML/`innerHTML` không escape | Output encoding theo ngữ cảnh, `textContent`, sanitizer khi cần |
| **LLM/agent** | Nội dung bản ghi trở thành chỉ thị ưu tiên cao hoặc kích hoạt tool | Phân cấp độ tin cậy, giới hạn quyền và công cụ bằng code |

**Giá trị từ database không tự là “trusted code”.** Trạng thái đã lưu trữ hoặc đã parse qua ORM chỉ nói về đường vận chuyển dữ liệu; nó không chuyển đổi bản chất của nguồn dữ liệu hoặc cấp quyền cho các parser khác.

## 13. Những quan niệm sai thường gặp

**“Đã dùng Hibernate/JPA nên không có SQL injection.”** Sai. `createQuery` vẫn nhận HQL/JPQL string; `createNativeQuery` còn nhận SQL gốc. Ghép input vào các chuỗi này tạo bề mặt injection.

**“HQL không phải SQL nên không thể injection.”** Sai. HQL/JPQL có parser và ngữ pháp riêng; input có thể làm thay đổi cấu trúc câu truy vấn ở tầng ORM trước khi SQL được sinh ra.

**“Đã `setParameter` cho email nên phần sort động chắc an toàn.”** Không. Mỗi vùng cú pháp động như tên thuộc tính, entity, toán tử, direction phải được kiểm soát riêng bằng allowlist hoặc biểu thức có cấu trúc.

**“Escape dấu nháy rồi nối HQL là tương đương parameter binding.”** Không. Escape bằng tay phụ thuộc ngôn ngữ, dialect và ngữ cảnh; dễ bỏ sót và làm biến dạng dữ liệu. Bind qua API là giải pháp chính cho **giá trị**.

**“Dữ liệu đến từ DB là an toàn để nối vào truy vấn khác.”** Không. Input lưu trữ có thể gây second-order injection tại nơi sử dụng sau đó.

**“Criteria API tự kiểm tra quyền và schema.”** Không. Criteria tạo cây truy vấn nhưng người lập trình vẫn phải quy định thuộc tính được phép, các quan hệ và quyền trên kết quả.

**“Một `LIMIT 50` luôn làm truy vấn nhẹ.”** Không. Engine có thể phải lọc, join hoặc sort lượng dữ liệu lớn trước khi trả 50 dòng.

**“Có query binding là user được xem tất cả bản ghi query trả về.”** Không. Authorization phải kiểm tra người gọi, tài nguyên và hành động; data safety và quyền truy cập là hai thuộc tính độc lập.

## 14. Kiểm thử ORM query concatenation

Kiểm thử nên xác minh cả **cấu trúc query**, **ngữ nghĩa lọc**, **phạm vi quyền** và **tác động tài nguyên**. Tránh chỉ thử một input rồi kết luận ORM tự an toàn.

### 14.1. Ma trận ca thử

| Tình huống | Cần xác minh | Kết quả mong đợi |
| --- | --- | --- |
| Email bình thường | Lọc đúng giá trị | Chỉ trả hàng có email tương ứng |
| Email có dấu nháy như `O'Connor` | Dữ liệu không đổi HQL syntax | Binding vẫn thực thi và so sánh đúng |
| Input chứa dấu nháy và ký pháp điều kiện HQL | Không thay cấu trúc query | Không mở rộng phạm vi lọc |
| `sort=created` | Lựa chọn thuộc tính từ allowlist | Chỉ tạo `t.createdAt` |
| `sort=unknown` | Không nhận thuộc tính bất kỳ | Từ chối trước khi gọi ORM |
| `direction=desc` | Allowlist chiều sort | Dùng hằng số `desc` |
| `direction=desc,other` | Không cho HQL fragment tùy ý | Từ chối toàn bộ |
| Lặp query parameter `sort` | Parser và validator thống nhất | Từ chối hoặc xử lý đúng hợp đồng |
| Bộ lọc `IN` quá nhiều phần tử | Giới hạn số phần tử | Từ chối trước khi tạo query tốn tài nguyên |
| Danh sách `IN` rỗng | Ngữ nghĩa rỗng được định nghĩa | Không sinh truy vấn lỗi hoặc mở rộng bất ngờ |
| Tìm kiếm chứa `%`/`_` | Wildcard semantics | Literal hoặc wildcard đúng yêu cầu nghiệp vụ |
| Trường lọc có kiểu object thay vì string | Schema/type validation | Từ chối trước khi truy vấn |
| User A yêu cầu object của User B | Authorization cấp đối tượng | Không trả dữ liệu ngoài quyền dù query an toàn |
| Bulk update thiếu quyền | Quyền ghi và transaction | Không thay đổi dữ liệu |
| Giá trị đã lưu được dùng lại | Second-order injection | Không bao giờ nối field vào HQL source |
| Truy vấn có join/sort trên dữ liệu lớn | Availability | Trong timeout/quota và giới hạn vận hành |

### 14.2. Kiểm thử đơn vị với mapping động

Giả sử `buildOrderBy` từ mục 6.1 tồn tại. Ví dụ JUnit 5:

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SortQueryTest {
    @Test
    void allowsKnownSortKeys() {
        assertEquals(
            " order by t.createdAt desc, t.id desc",
            buildOrderBy("created", "desc")
        );
        assertEquals(
            " order by t.title asc, t.id asc",
            buildOrderBy("title", "asc")
        );
    }

    @Test
    void rejectsUnknownFieldAndDirection() {
        assertThrows(IllegalArgumentException.class,
            () -> buildOrderBy("unknown", "asc"));
        assertThrows(IllegalArgumentException.class,
            () -> buildOrderBy("created", "desc, t.title asc"));
    }
}
```

Đây là ví dụ kiểm thử cho **hàm mapping**; khi tích hợp trong dự án, cần tham chiếu/import đúng lớp chứa `buildOrderBy`. Test này không tự chứng minh toàn bộ endpoint an toàn: vẫn phải xác minh query cuối cùng dùng `setParameter` cho giá trị và không có đoạn nối input khác.

### 14.3. Kiểm thử tích hợp với ORM/database

Tạo dữ liệu mẫu được phép sử dụng và xác minh:

1. Ký tự đặc biệt trong email, tên hoặc ghi chú **không làm HQL thay đổi cấu trúc**; giá trị có thể được tìm đúng theo hợp đồng.
2. Hai principal/tenant khác nhau truy vấn cùng ID nhưng chỉ thấy dữ liệu được cấp quyền.
3. Dữ liệu cũ có ký pháp truy vấn không gây second-order injection ở lần sử dụng sau.
4. Các giá trị ngoài allowlist bị từ chối **trước khi gọi `createQuery`** hoặc query builder.
5. `IN` rỗng, dài, có phần tử sai kiểu và `LIKE` chứa wildcard có hành vi đã định nghĩa.
6. Native SQL và custom `@Query` cũng được rà soát, không chỉ repository method mặc định.
7. Đối với update/delete, thao tác bị từ chối không làm thay đổi trạng thái DB.
8. Chế độ sort, projection và phân trang không gây chậm vượt ngân sách chấp nhận được trên dữ liệu kiểm thử.

Có thể dùng logging hoặc instrumentation của ORM ở môi trường test để quan sát **cấu trúc HQL/SQL và bound parameters**. Tránh ghi đầy đủ bí mật trong log; query log chứa dữ liệu nhạy cảm cần giới hạn quyền truy cập và thời gian lưu trữ.

### 14.4. Tiêu chí review trước khi merge

- Mọi dữ liệu từ request, database, file hoặc service ngoài đã được truy nguyên đến sink chưa?
- Những `createQuery`/`createNativeQuery`/`@Query` nào nhận chuỗi được xây động?
- Với mỗi đoạn nối, nó là **hằng số server** hay **dữ liệu ngoài**?
- Giá trị đã dùng `setParameter`/Criteria value binding đúng chỗ chưa?
- Sort field, direction, operator, entity và projection đã có allowlist hoặc API cấu trúc chưa?
- Validator và ORM có dùng cùng giá trị đã parse/canonicalize không?
- Query đã giới hạn tenant, ACL và quyền action dựa trên principal xác thực chưa?
- Query đã đặt giới hạn kích thước, kết quả và timeout/giám sát phù hợp chưa?
- Kết quả ORM có được output encode hoặc bảo vệ ở những sink kế tiếp không?

## 15. Bài tập tình huống: API tìm kiếm giao dịch

Một hệ thống nhiều tenant cho phép người dùng chọn:

```json
{
  "customerEmail": "alice@example.test",
  "statuses": ["PAID", "PENDING"],
  "sort": "amount",
  "direction": "desc",
  "page": 2
}
```

**Thiết kế rủi ro:**

```java
String hql = "select i from Invoice i where i.customerEmail = '" +
             request.getCustomerEmail() + "' " +
             "and i.status in (" + request.getStatusesAsText() + ") " +
             "order by i." + request.getSort() + " " +
             request.getDirection();
```

Input ở bốn vị trí đều có khả năng trở thành một phần cấu trúc HQL. Kể cả khi các giá trị hiện tại nhìn “bình thường”, giao diện frontend không thể bảo đảm người gọi chỉ gửi chúng.

**Một hướng thiết kế phù hợp:**

1. Parse JSON thành DTO với kiểu rõ ràng; giới hạn số `statuses`, `page`, kích thước email và số tham số.
2. Xác thực principal và suy ra tenant/ACL từ server, không từ JSON.
3. Chỉ chấp nhận những trạng thái nghiệp vụ đã khai báo; bind email và collection trạng thái bằng API phù hợp với Hibernate/JPA.
4. Dùng allowlist `sort=amount/date` và `direction=asc/desc`, sau đó tạo `ORDER BY` từ hằng số server hoặc Criteria API.
5. Giới hạn trang/kết quả, thêm tie-breaker để thứ tự ổn định và đo kế hoạch truy vấn.
6. Kiểm thử input chứa ký tự đặc biệt, sort ngoài allowlist, danh sách rỗng/dài, tenant khác và giá trị từ dữ liệu lưu trữ.

Cần tránh nhầm rằng **hành vi business hợp lệ** đồng nghĩa **người dùng có quyền với toàn bộ hóa đơn trong kết quả**. Phạm vi dữ liệu phải được ràng buộc bởi chính sách quyền tại thời điểm truy vấn.

## 16. Tổng kết

**ORM không tự động loại bỏ injection nếu code vẫn ghép dữ liệu không tin cậy vào HQL, JPQL hoặc SQL source.** Cơ chế phòng vệ quan trọng là **giữ cấu trúc truy vấn do ứng dụng kiểm soát** và truyền các **giá trị** bằng `setParameter`, collection binding hoặc Criteria predicate. Với thành phần cấu trúc động như tên entity/thuộc tính, `ORDER BY`, toán tử và projection, sử dụng **allowlist, những biểu thức đã định nghĩa trước hoặc query builder có cấu trúc**.

Không nhầm việc ngăn injection với **authorization**, **semantic validation** hoặc **availability**. Một câu HQL được tham số hóa vẫn có thể tiết lộ dữ liệu sai quyền hoặc chạy quá tốn tài nguyên nếu thiếu điều kiện truy cập, giới hạn, chỉ mục và giám sát. Kết quả ORM dùng ở HTML, template, shell, LDAP/XPath hay LLM cũng cần bảo vệ theo ngữ cảnh đích.

Khi review code, hãy đặt câu hỏi: **“Giá trị này đi vào ORM như một *tham số dữ liệu*, hay đã bị trộn vào *chuỗi mà HQL/JPQL/SQL parser sẽ hiểu thành cú pháp*?”** Nếu câu trả lời là vế thứ hai, hãy sửa tại ranh giới tạo truy vấn thay vì tìm thêm cách lọc ký tự.
