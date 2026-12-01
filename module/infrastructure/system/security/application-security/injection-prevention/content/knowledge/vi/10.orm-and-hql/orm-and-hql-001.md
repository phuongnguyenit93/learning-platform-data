# HQL injection: Vì sao sử dụng ORM vẫn có thể bị injection?

## 1. Giới thiệu

**HQL injection** (Hibernate Query Language injection) xảy ra khi dữ liệu không đáng tin cậy bị ghép vào **chuỗi truy vấn HQL** theo cách khiến Hibernate diễn giải một phần dữ liệu thành **cú pháp truy vấn** thay vì giữ nó là một giá trị. HQL là ngôn ngữ truy vấn hướng đối tượng của Hibernate: truy vấn thường dùng **tên entity và thuộc tính trong mô hình**, thay vì trực tiếp dùng tên bảng và cột SQL.

Một ORM giúp ánh xạ object với dữ liệu quan hệ và cung cấp API tạo truy vấn, nhưng **ORM không tự động loại bỏ mọi injection**. Nếu lập trình viên tự xây dựng HQL bằng phép nối chuỗi, interpolation hoặc chèn fragment từ request vào `createQuery(...)`, câu HQL vẫn có thể bị điều khiển. Hibernate sau đó có thể chuyển câu HQL đã bị thay đổi sang SQL để thực thi.

Bài thuộc chương **ORM và HQL**, trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tìm hiểu lỗ hổng injection khi dữ liệu không đáng tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; nhấn mạnh parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Bài này tập trung vào **HQL injection và cách sử dụng API ORM an toàn**, đồng thời giải thích vì sao validation, authorization và nguyên tắc quyền tối thiểu vẫn cần thiết.

Sau khi học, bạn có thể:

- Phân biệt HQL, JPQL, native SQL, Criteria API và các thao tác repository thông thường.
- Chỉ ra nơi dữ liệu từ request hoặc database có thể bị biến thành cú pháp HQL.
- Dùng **named parameter**, **positional parameter** hoặc **Criteria API** thay cho nối chuỗi.
- Thiết kế bộ lọc, sort, `IN` và `LIKE` động nhưng vẫn kiểm soát cấu trúc truy vấn.
- Bảo vệ các thao tác `UPDATE`, `DELETE` và phạm vi tenant/owner, không nhầm chống injection với kiểm tra quyền.
- Kiểm thử các tình huống **direct** và **second-order HQL injection** trong ứng dụng ORM.

## 2. HQL khác SQL thuần ở đâu?

**SQL** là ngôn ngữ truy vấn mà relational database xử lý. **HQL** là ngôn ngữ truy vấn mà Hibernate phân tích, dựa trên entity và thuộc tính Java/Kotlin đã được ánh xạ; Hibernate tạo SQL phù hợp với mapping và dialect. **JPQL** là ngôn ngữ truy vấn chuẩn của Jakarta Persistence; HQL có những khả năng mở rộng tùy phiên bản Hibernate.

Giả sử có entity `Account` chứa thuộc tính `email` và `tenantId`:

~~~java
@Entity
@Table(name = "accounts")
public class Account {
    @Id
    private Long id;

    private String email;
    private Long tenantId;

    // Getter, setter và mapping khác được lược bỏ.
}
~~~

Một truy vấn HQL có thể viết:

~~~java
String hql =
    "select a from Account a " +
    "where a.tenantId = :tenantId and a.email = :email";
~~~

Ở đây:

- `Account` là **tên entity**; không nhất thiết trùng tên bảng `accounts`.
- `a.email` và `a.tenantId` là **thuộc tính đã được ánh xạ**.
- `:tenantId` và `:email` là **named parameters** dành cho các giá trị.
- HQL được Hibernate phân tích và chuyển sang SQL; người viết ứng dụng vẫn phải kiểm soát cấu trúc HQL ban đầu.

| Cách truy vấn | Cấu trúc được viết bằng gì? | Khả năng gây injection nếu dùng sai |
| --- | --- | --- |
| **HQL** | Entity, thuộc tính, biểu thức HQL | Nối dữ liệu không tin cậy vào HQL text hoặc fragment động. |
| **JPQL** | Entity và thuộc tính theo chuẩn Jakarta Persistence | Tương tự HQL khi ghép JPQL text. |
| **Native SQL trong ORM** | Cú pháp SQL của database | SQL injection nếu nối dữ liệu vào native query. |
| **Criteria API** | API dựng cây biểu thức truy vấn có kiểu/cấu trúc | Giảm nguy cơ nội suy cú pháp, nhưng vẫn cần kiểm soát thuộc tính/quan hệ được chọn và quyền. |
| **Repository/derived queries** | Phương thức repository hoặc query khai báo sẵn | Thường bind value, nhưng raw query, SpEL hoặc custom query builder dùng sai vẫn có thể gây rủi ro. |

**Chú ý:** HQL injection là thay đổi **ngữ nghĩa hoặc cấu trúc HQL**; không nên mặc định khẳng định rằng nó cho phép chạy mọi lệnh SQL tùy ý hay lệnh hệ điều hành. Tác động cụ thể phụ thuộc ngữ pháp HQL, các hàm và tính năng Hibernate đang hỗ trợ, mapping, quyền DB và cách ứng dụng dùng kết quả.

## 3. Nguyên nhân gốc: trộn dữ liệu với HQL text

Ví dụ một endpoint tìm tài khoản theo email:

~~~java
// KHÔNG AN TOÀN: userEmail đến từ HTTP request.
String userEmail = request.getParameter("email");

String hql =
    "select a from Account a where a.email = '" + userEmail + "'";

List<Account> accounts = session
    .createQuery(hql, Account.class)
    .getResultList();
~~~

Nếu `userEmail` chứa dấu nháy, câu truy vấn có thể sai cú pháp. Nếu đầu vào có một đoạn mà HQL parser hiểu là biểu thức bổ sung, điều kiện truy vấn có thể bị thay đổi. Đó là **HQL injection**: dữ liệu ở mức tin cậy thấp đã vượt vào vùng cú pháp thực thi.

Điểm đáng lưu ý: đoạn mã vẫn gọi `session.createQuery(...)` của Hibernate và Hibernate vẫn là bên tạo SQL. Việc có một lớp ORM ở giữa **không biến phép nối chuỗi không an toàn thành binding**.

### 3.1. Cách sửa: named parameters

~~~java
String hql =
    "select a from Account a " +
    "where a.tenantId = :tenantId and a.email = :email";

List<Account> accounts = session
    .createQuery(hql, Account.class)
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("email", userEmail)
    .getResultList();
~~~

HQL text có cấu trúc cố định; các giá trị được truyền riêng tới API của Hibernate. Dù email là `o'reilly@example.test`, nó vẫn là một giá trị. Không cần xóa dấu nháy hoặc tự đặt dấu nháy quanh tham số.

`authenticatedTenantId` phải đến từ **ngữ cảnh xác thực được kiểm soát phía server**, không phải một trường tenantId do client tự khai. Named parameter ngăn thay đổi cấu trúc truy vấn, còn điều kiện tenant giúp kiểm soát **phạm vi dữ liệu**.

### 3.2. Positional parameters

HQL/JPQL cũng hỗ trợ tham số theo vị trí, ví dụ:

~~~java
String hql =
    "select a from Account a " +
    "where a.tenantId = ?1 and a.email = ?2";

List<Account> accounts = session
    .createQuery(hql, Account.class)
    .setParameter(1, authenticatedTenantId)
    .setParameter(2, userEmail)
    .getResultList();
~~~

Nên chọn một kiểu nhất quán trong truy vấn. Với điều kiện có nhiều trường hoặc được bảo trì lâu dài, **named parameter** thường dễ đọc hơn và giúp giảm lỗi đảo thứ tự.

~~~mermaid
flowchart TD
    I["Input: email, filter, sort"] --> B{"Cách xây HQL?"}
    B -->|"Ghép input vào HQL string"| H["HQL text bị đầu vào ảnh hưởng"]
    H --> P["Hibernate parse HQL"]
    P --> D["Query có thể đổi điều kiện hoặc phạm vi"]
    B -->|"HQL cố định + bind giá trị"| Q["Hibernate Query.setParameter"]
    Q --> S["Input chỉ là parameter value"]
    S --> R["Truy vấn theo cấu trúc đã định"]
~~~

## 4. Không phải chỗ nào cũng dùng parameter được

Placeholder dùng cho **giá trị**, không dùng thay cho mọi cấu phần ngữ pháp. Trong HQL/JPQL, những thứ như **tên entity, đường dẫn thuộc tính, phép JOIN, toán tử và hướng ORDER BY** là một phần cấu trúc truy vấn.

Ví dụ dưới đây **không phải** cách chọn tên thuộc tính bằng parameter:

~~~java
// Không coi :sortProperty là tên thuộc tính HQL.
String hql = "select a from Account a order by :sortProperty";
~~~

Tùy engine, biểu thức trên có thể bị từ chối hoặc được hiểu là sắp xếp theo **một giá trị biểu thức**, không phải thuộc tính người dùng muốn. Để làm sort động, cần cho client chọn trong **một tập lựa chọn do server định nghĩa**.

### 4.1. Allowlist cho tên thuộc tính và hướng sắp xếp

~~~java
Map<String, String> allowedSortFields = Map.of(
    "email", "a.email",
    "created", "a.createdAt",
    "id", "a.id"
);
Map<String, String> allowedDirections = Map.of(
    "asc", "asc",
    "desc", "desc"
);

String field = allowedSortFields.get(requestedSort);
String direction = allowedDirections.get(requestedDirection);

if (field == null || direction == null) {
    throw new IllegalArgumentException("Unsupported sort");
}

// Chỉ chèn hằng số được chọn từ allowlist.
String hql =
    "select a from Account a " +
    "where a.tenantId = :tenantId " +
    "order by " + field + " " + direction;

List<Account> accounts = session
    .createQuery(hql, Account.class)
    .setParameter("tenantId", authenticatedTenantId)
    .setMaxResults(100)
    .getResultList();
~~~

Các chuỗi gắn vào HQL text là **hằng số được định nghĩa trong ứng dụng**, không phải nguyên văn request. Nếu cần chọn những trường liên quan qua JOIN, thiết kế từng lựa chọn hợp lệ thành một phần cấu trúc định trước và xác định rõ quyền xem trường đó.

### 4.2. Những vị trí cần chiến lược riêng

| Thành phần | Có dùng value binding trực tiếp thay cấu trúc? | Cách phòng vệ |
| --- | --- | --- |
| Email, ID, số lượng, ngày tháng | **Có**, ở vị trí giá trị | Named/positional parameters và kiểm tra kiểu. |
| Tên entity hoặc thuộc tính | **Không** | Allowlist ánh xạ sang tên được phép; hoặc Criteria API với mapping cố định. |
| Hướng `asc` / `desc` | **Không** | Enum/mapping sang hằng số. |
| Toán tử như `=`, `like`, `between` | **Không** | Chọn mẫu biểu thức có sẵn theo lựa chọn được phép. |
| JOIN động | **Không** | Xây theo các nhánh truy vấn do server định nghĩa, giới hạn quan hệ được phép. |
| Danh sách giá trị trong `IN` | Có cơ chế binding collection tùy API | Dùng `setParameterList` hoặc API collection chính thức và giới hạn độ dài. |
| Giới hạn kết quả / offset | Không cần ghép HQL text | Dùng `setMaxResults`, `setFirstResult` sau validation. |
| Custom raw HQL fragment từ client | Không nên cho phép | Thiết kế một DSL/filter schema giới hạn rồi ánh xạ sang HQL/Criteria. |

## 5. Filter động: hãy dựng cấu trúc từ lựa chọn đã kiểm soát

Một tính năng tìm kiếm có thể hỗ trợ các filter tùy chọn như trạng thái và ngày tạo. Sai lầm là để client gửi thẳng một chuỗi điều kiện như `a.status = 'ACTIVE'` rồi nối vào câu HQL.

**Thiết kế tốt hơn:** API nhận các trường có kiểu rõ ràng, ví dụ:

~~~json
{
  "email": "member@example.test",
  "status": "ACTIVE",
  "sort": "created",
  "direction": "desc",
  "limit": 50
}
~~~

Ứng dụng kiểm tra schema, enum và từng trường, sau đó chỉ bổ sung **đoạn HQL hằng** tương ứng:

~~~java
StringBuilder hql = new StringBuilder(
    "select a from Account a where a.tenantId = :tenantId"
);

if (statusFilter != null) {
    if (!Set.of("ACTIVE", "SUSPENDED").contains(statusFilter)) {
        throw new IllegalArgumentException("Invalid status");
    }
    hql.append(" and a.status = :status");
}

if (emailFilter != null) {
    hql.append(" and a.email = :email");
}

var query = session.createQuery(hql.toString(), Account.class)
    .setParameter("tenantId", authenticatedTenantId);

if (statusFilter != null) {
    query.setParameter("status", statusFilter);
}
if (emailFilter != null) {
    query.setParameter("email", emailFilter);
}

List<Account> result = query.setMaxResults(50).getResultList();
~~~

Đoạn mã trên chỉ minh họa **xây điều kiện có/không**, chưa xử lý `ORDER BY`; nếu cần sắp xếp, áp dụng allowlist như phần trước. StringBuilder **không phải lỗ hổng tự thân**: điều quan trọng là phần được ghép có phải **HQL syntax cố định do lập trình viên kiểm soát** hay là **giá trị/fragment chưa tin cậy**.

Với hệ thống hỗ trợ nhiều kiểu filter, Criteria API hoặc query builder có cấu trúc thường giúp dễ bảo trì hơn khi số nhánh điều kiện tăng.

## 6. Criteria API: dựng truy vấn có cấu trúc

**Jakarta Persistence Criteria API** cho phép xây dựng truy vấn bằng các đối tượng biểu thức thay vì tự tạo một chuỗi HQL. Đây là cách hữu ích để biểu diễn filter và kết hợp điều kiện phức tạp.

Ví dụ dùng `EntityManager` và Criteria API:

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Account> cq = cb.createQuery(Account.class);
Root<Account> account = cq.from(Account.class);

ParameterExpression<Long> tenantParam =
    cb.parameter(Long.class, "tenantId");
ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

cq.select(account).where(
    cb.and(
        cb.equal(account.get("tenantId"), tenantParam),
        cb.equal(account.get("email"), emailParam)
    )
);

List<Account> accounts = entityManager
    .createQuery(cq)
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("email", requestedEmail)
    .getResultList();
~~~

Cú pháp Java ở đây minh họa API JPA Criteria thông dụng. Hai tham số được đặt tên rõ; đường dẫn thuộc tính do code ứng dụng xác định.

### 6.1. Criteria API không tự làm mọi lựa chọn trở nên có quyền

Xét đoạn mã:

~~~java
// Dễ gây rủi ro về phạm vi truy vấn nếu fieldName đến từ request.
Path<?> selected = account.get(fieldName);
~~~

Nếu `fieldName` do client tự chọn, đối tượng query vẫn được dựng bằng API có cấu trúc, vì vậy nguy cơ **HQL text injection trực tiếp** giảm đi; nhưng client có thể yêu cầu truy cập hoặc lọc theo các thuộc tính **không được phép**, tạo truy vấn đắt đỏ hoặc dẫn đến sai quy tắc nghiệp vụ. Cần allowlist những thuộc tính và quan hệ được phép ngay cả khi dùng Criteria API.

~~~java
Map<String, String> allowedFields = Map.of(
    "email", "email",
    "status", "status"
);

String property = allowedFields.get(requestedField);
if (property == null) {
    throw new IllegalArgumentException("Unsupported field");
}

// Chỉ dùng property đã chọn từ server-side allowlist.
Path<String> safePath = account.get(property);
~~~

Khi mapping thay đổi hoặc property có kiểu khác, nên chuyển sang metamodel có kiểu, ví dụ các thuộc tính tĩnh do annotation processor tạo ra, để tăng kiểm tra kiểu và khả năng bảo trì.

### 6.2. Query DSL, repository và CriteriaBuilder

Không có một API nào tự thay thế mọi review bảo mật. Với mọi query builder, cần xác định:

- **Giá trị** có đi qua parameter binding hoặc API giữ vai trò dữ liệu không?
- **Đường dẫn thuộc tính** có được lấy từ tập được phép hay có thể truy vấn trường nhạy cảm?
- **JOIN hoặc quan hệ** có làm rò rỉ dữ liệu chéo tenant không?
- **Điều kiện quyền** có được áp dụng tới truy vấn cuối cùng, kể cả lúc count/pagination?
- **Câu lệnh native/raw** nào vẫn còn nằm ngoài builder?

## 7. Danh sách IN, LIKE và phân trang

Đây là ba chỗ dễ khiến người viết mã quay lại nối chuỗi HQL không an toàn.

### 7.1. Danh sách `IN`

HQL/Hibernate hỗ trợ cách bind nhiều phần tử thông qua API collection. Trong Hibernate Query, có thể sử dụng `setParameterList` theo API của phiên bản đang dùng:

~~~java
List<Long> ids = requestedIds;

if (ids == null || ids.isEmpty() || ids.size() > 100) {
    throw new IllegalArgumentException("Invalid ID list");
}
if (ids.stream().anyMatch(id -> id == null || id <= 0)) {
    throw new IllegalArgumentException("Invalid ID");
}

List<Account> accounts = session
    .createQuery(
        "select a from Account a " +
        "where a.tenantId = :tenantId and a.id in :ids",
        Account.class
    )
    .setParameter("tenantId", authenticatedTenantId)
    .setParameterList("ids", ids)
    .getResultList();
~~~

Cú pháp `in :ids` và `setParameterList` là ví dụ theo Hibernate; nếu dùng Jakarta Persistence chuẩn hoặc phiên bản khác, kiểm tra cú pháp và cơ chế binding collection được hỗ trợ. **Không chuyển list thành chuỗi "1,2,3" rồi ghép vào HQL**. Với danh sách rỗng, chọn chính sách rõ ràng (trả kết quả rỗng hoặc từ chối) thay vì tự tạo điều kiện không hợp lệ.

### 7.2. `LIKE`: bind ngăn HQL injection, nhưng không tự tắt wildcard

Trong HQL/JPQL, `%` và `_` trong `like` mang ý nghĩa pattern matching. Nếu người dùng yêu cầu tìm **chính xác ký tự họ nhập**, phải escape wildcard theo cú pháp hỗ trợ, rồi **vẫn bind** pattern.

~~~java
String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

String pattern = "%" + escapeLikeLiteral(requestedName) + "%";

List<Account> accounts = session
    .createQuery(
        "select a from Account a " +
        "where a.tenantId = :tenantId " +
        "and a.displayName like :pattern escape '!'",
        Account.class
    )
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("pattern", pattern)
    .getResultList();
~~~

Đây là một **quy tắc tìm kiếm literal** theo cú pháp `escape` mà Hibernate/dialect cần hỗ trợ. Nếu sản phẩm chủ đích cho phép wildcard trong từ khóa, vẫn cần binding; nhưng khi đó phải công khai và kiểm soát semantics tìm kiếm. **Pattern injection** (đổi ý nghĩa wildcard) khác với **HQL injection** (đổi cấu trúc câu truy vấn).

### 7.3. Phân trang bằng API, không ghép `LIMIT` bừa bãi

~~~java
if (requestedLimit < 1 || requestedLimit > 100 || requestedOffset < 0) {
    throw new IllegalArgumentException("Invalid pagination");
}

List<Account> result = session
    .createQuery(
        "select a from Account a " +
        "where a.tenantId = :tenantId order by a.id",
        Account.class
    )
    .setParameter("tenantId", authenticatedTenantId)
    .setFirstResult(requestedOffset)
    .setMaxResults(requestedLimit)
    .getResultList();
~~~

Truy vấn nên có **thứ tự xác định** để kết quả phân trang ổn định. Ngoài validation cú pháp số, cần giới hạn kích thước và đánh giá chi phí truy vấn; offset quá lớn vẫn có thể gây vấn đề hiệu năng, dù không gây injection.

## 8. HQL UPDATE/DELETE: bảo vệ dữ liệu và tính toàn vẹn

HQL còn hỗ trợ các dạng thao tác bulk update/delete. Nếu các câu HQL này bị ghép từ dữ liệu ngoài, tác động có thể nghiêm trọng hơn một query đọc: phạm vi bản ghi cập nhật hoặc xóa có thể thay đổi.

Ví dụ **không an toàn**:

~~~java
// KHÔNG AN TOÀN: status đến từ input.
String hql =
    "update Account a set a.status = '" + requestedStatus + "' " +
    "where a.id = " + requestedAccountId;

session.createMutationQuery(hql).executeUpdate();
~~~

Ngoài injection do nội suy `requestedStatus` và `requestedAccountId`, đoạn mã còn thiếu kiểm tra tenant/owner và trạng thái chuyển đổi.

Cách thiết kế tốt hơn:

~~~java
if (!Set.of("ACTIVE", "SUSPENDED").contains(requestedStatus)) {
    throw new IllegalArgumentException("Invalid status");
}

int changed = session.createMutationQuery(
        "update Account a set a.status = :newStatus " +
        "where a.id = :accountId " +
        "and a.tenantId = :tenantId " +
        "and a.status = :expectedStatus"
    )
    .setParameter("newStatus", requestedStatus)
    .setParameter("accountId", requestedAccountId)
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("expectedStatus", "ACTIVE")
    .executeUpdate();

if (changed != 1) {
    throw new IllegalStateException("Account unavailable or transition invalid");
}
~~~

Lưu ý:

- Ví dụ sử dụng `createMutationQuery` theo các phiên bản Hibernate hỗ trợ API này; các phiên bản cũ có thể dùng `createQuery(...).executeUpdate()`.
- Cần thực thi trong **transaction** do ứng dụng quản lý và có cơ chế rollback đúng.
- Với bulk HQL operations, không nên mặc định tin rằng mọi cơ chế entity lifecycle callback, kiểm tra trạng thái ở service hoặc persistence context cache được áp dụng giống khi thay đổi từng entity; đánh giá đặc điểm phiên bản Hibernate và chiến lược đồng bộ.
- **Binding** chống HQL injection ở vị trí giá trị; điều kiện tenant, trạng thái và row count giúp kiểm soát quyền và bất biến nghiệp vụ.
- Các thao tác thay đổi hàng loạt nên có giới hạn phạm vi, audit và kiểm thử trạng thái trước/sau.

## 9. Second-order HQL injection: dữ liệu đã lưu vẫn có thể gây lỗi

Một giá trị ban đầu có thể được lưu bằng truy vấn có tham số rồi chỉ về sau mới trở thành nguồn injection:

1. API nhận tên chiến dịch qua form rồi lưu vào database bằng ORM.
2. Worker tổng hợp báo cáo đọc tên từ entity.
3. Worker tự tạo HQL bằng cách nối tên với điều kiện truy vấn.
4. HQL parser diễn giải nội dung như một phần cú pháp.

~~~java
// Bước lưu có thể an toàn vì ORM persist một thuộc tính string.
Campaign campaign = new Campaign();
campaign.setName(submittedName);
entityManager.persist(campaign);

// Ở một worker khác:
String storedName = campaign.getName();

// KHÔNG AN TOÀN: giá trị đọc từ database vẫn là untrusted.
String hql =
    "select c from Campaign c where c.name = '" + storedName + "'";
var result = entityManager.createQuery(hql, Campaign.class).getResultList();
~~~

Cần bind lại ngay tại **lần dùng mới**:

~~~java
var result = entityManager.createQuery(
        "select c from Campaign c where c.name = :name",
        Campaign.class
    )
    .setParameter("name", storedName)
    .getResultList();
~~~

Dữ liệu đến từ **cache, message queue, file import, log hoặc API service nội bộ** cũng có thể mang nguồn gốc do người dùng kiểm soát. Không xem giá trị là an toàn cho HQL chỉ vì nó đã nằm trong entity Java hoặc database.

## 10. Những lỗi phổ biến trong Spring Data JPA và các abstraction

Các repository thường che giấu việc tạo truy vấn, nhưng người viết mã cần phân biệt các trường hợp:

~~~java
// Repository method nhận tham số; framework xây query theo tên method.
List<Account> findByTenantIdAndEmail(Long tenantId, String email);
~~~

Ví dụ này dùng ý tưởng **derived query** phổ biến của Spring Data: field được định nghĩa trong tên phương thức và value truyền làm tham số.

Khi dùng `@Query`, hãy bind trực tiếp:

~~~java
@Query("""
    select a from Account a
    where a.tenantId = :tenantId and a.email = :email
    """)
List<Account> search(
    @Param("tenantId") Long tenantId,
    @Param("email") String email
);
~~~

Những tình huống cần review riêng:

| Tình huống | Nguy cơ | Cách khắc phục |
| --- | --- | --- |
| Tạo HQL/JPQL bằng string interpolation trong service | Dữ liệu thành cú pháp truy vấn | Named parameters hoặc Criteria API. |
| Spring Data `@Query` hoặc named query có biểu thức động phức tạp | Một số fragment có thể không còn là value thuần | Xác minh cách framework xử lý biến; không chèn raw fragment từ request. |
| `EntityManager.createNativeQuery(...)` | Trở về native SQL, có thể bị SQL injection | Binding đúng driver/ORM; allowlist identifier. |
| Repository custom implementation dùng `StringBuilder` | Fragment có thể đến từ input | Chỉ nối HQL do code ứng dụng kiểm soát; bind mọi value. |
| Sort/property path do client chọn | Dù không injection vẫn có thể truy cập trường trái quyền | Allowlists và phân quyền trên trường/đối tượng. |
| Dùng dynamic update từ dữ liệu request | Mass assignment hoặc sửa trường nhạy cảm | Field allowlist, DTO, kiểm tra actor/target/action. |

**Không suy diễn rằng mọi `@Query` hoặc mọi method repository đều nguy hiểm.** Rủi ro phụ thuộc nguồn dữ liệu, cách binding và khả năng client điều khiển cấu trúc truy vấn. Ngược lại, cũng không nên coi nhãn “ORM/repository” là bảo đảm an toàn tuyệt đối.

## 11. Ranh giới: injection khác với authorization và business validation

Có ba vấn đề dễ bị nhầm:

- **HQL injection:** chuỗi input tác động tới cú pháp HQL.
- **Broken access control:** truy vấn có thể hoàn toàn được parameterized nhưng không lọc đúng tenant/owner, nên trả dữ liệu ngoài quyền.
- **Business logic flaw:** truy vấn đúng cú pháp và đúng đối tượng nhưng cho phép đổi trạng thái trái quy tắc, ví dụ hủy đơn đã hoàn tất.

Ví dụ truy vấn sau **không bị HQL injection ở vị trí ID**, nhưng vẫn có lỗi phân quyền nếu client được chọn ID bất kỳ:

~~~java
Account result = session
    .createQuery(
        "select a from Account a where a.id = :id",
        Account.class
    )
    .setParameter("id", requestedId)
    .uniqueResult();
~~~

Thêm điều kiện tenant đã xác thực, hoặc kiểm tra authorization độc lập tại service:

~~~java
Account result = session
    .createQuery(
        "select a from Account a " +
        "where a.id = :id and a.tenantId = :tenantId",
        Account.class
    )
    .setParameter("id", requestedId)
    .setParameter("tenantId", authenticatedTenantId)
    .uniqueResult();
~~~

Các cơ chế Hibernate như filter, multi-tenancy hoặc global query restriction có thể hỗ trợ, nhưng phải hiểu phạm vi áp dụng và kiểm chứng ở **mọi kiểu query**, kể cả native query và bulk mutation. Đừng mặc định một filter tự bảo vệ tất cả các đường ghi/đọc, đặc biệt khi code có bypass hoặc session đặc quyền.

## 12. Phòng thủ nhiều lớp và giới hạn quyền

Ưu tiên số một là **không nối dữ liệu chưa tin cậy vào HQL text**. Các lớp còn lại tăng tính an toàn:

| Lớp | Mục tiêu | Ví dụ |
| --- | --- | --- |
| Hợp đồng input | Giới hạn kiểu, độ dài, enum và các filter hợp lệ | `status` thuộc tập trạng thái cho phép. |
| Parameter binding | Ngăn dữ liệu thành HQL syntax | `:email` và `setParameter("email", email)`. |
| Query structure allowlist | Giới hạn tên thuộc tính/điều kiện do client chọn | `sort=created` ánh xạ thành `a.createdAt`. |
| Authorization | Giới hạn bản ghi và hành động theo chủ thể | `a.tenantId = :tenantId` từ phiên xác thực. |
| Business invariant | Ngăn chuyển trạng thái trái phép | Chỉ đổi status nếu current status phù hợp. |
| Least privilege | Giảm quyền nếu còn điểm khai thác | Tài khoản DB chỉ được truy cập bảng/view cần thiết. |
| Monitoring/audit | Phát hiện truy vấn hoặc cập nhật bất thường | Theo dõi thay đổi hàng loạt, lỗi query và truy cập chéo tenant. |
| Regression testing | Ngăn lỗi tái xuất hiện | Test tên chứa dấu nháy, filter động, stored input và bulk mutation. |

Một số lưu ý quan trọng:

- **Input validation không thay thế binding.** Dấu nháy đơn có thể là ký tự hợp lệ trong tên người hoặc tên tổ chức.
- **Output encoding không sửa HQL injection.** Nó cần thiết khi giá trị truy vấn được render thành HTML/JavaScript để tránh XSS.
- **CSP/WAF không thay thế việc sửa HQL builder.** Chúng chỉ hỗ trợ giảm một số tác động hoặc nhận diện request, có thể bỏ sót query từ worker nội bộ.
- **Quyền DB tối thiểu không khiến HQL injection vô hại.** Truy vấn chỉ đọc vẫn có thể gây lộ dữ liệu trong phạm vi account được cấp.
- **Ghi log phải an toàn.** Không ghi token/password hay toàn bộ tham số nhạy cảm; giá trị từ log khi hiển thị trên dashboard vẫn phải encode đúng ngữ cảnh.

## 13. Threat modeling một endpoint tìm kiếm bằng ORM

Giả sử endpoint `GET /accounts?email=...&sort=...` cần trả hồ sơ thuộc tenant đang đăng nhập. Hãy vẽ luồng:

~~~text
HTTP query parameters
        |
        v
Controller: parse type + validate filter/sort
        |
        v
Service: lấy authenticatedTenantId
        |
        v
Query builder: HQL cố định hoặc Criteria API
        |
        v
Hibernate Query: bind value parameters
        |
        v
Database: thực thi với quyền tối thiểu
        |
        v
Serializer / HTML dashboard: chỉ trả trường được phép
~~~

Các câu hỏi khi review:

1. `email` có được bind như value, không nội suy vào HQL text?
2. `sort` được ánh xạ qua allowlist, không chèn raw property path?
3. Query có điều kiện tenant/owner được lấy từ ngữ cảnh xác thực?
4. Có giới hạn số bản ghi và những liên kết entity được phép fetch?
5. Có đường raw native SQL, count query hoặc worker nào dùng lại giá trị theo cách không an toàn?
6. Có cảnh báo khi một yêu cầu dẫn tới số lượng kết quả/cập nhật bất thường?
7. Các trường nhạy cảm có bị serializer trả ra ngoài dù query đúng không?

**Một query không bị injection vẫn có thể gây rò rỉ dữ liệu** nếu chọn nhiều trường hơn cần thiết, fetch quan hệ không phù hợp hoặc serializer công khai property nhạy cảm. Đây là kiểm soát bổ sung, không phải cách sửa injection.

## 14. Chiến lược kiểm thử

Kiểm thử cần chứng minh **dữ liệu không ảnh hưởng đến cấu trúc HQL** và các bất biến nghiệp vụ được giữ nguyên. Ưu tiên môi trường thử nghiệm có dữ liệu giả lập; không cần thử thao tác phá hủy database thực tế.

| Ca thử | Thiết lập | Khẳng định cần kiểm tra |
| --- | --- | --- |
| Email chứa dấu nháy | Tài khoản có email string chứa dấu `'` hợp lệ theo hợp đồng | Tìm đúng literal; không lỗi HQL parsing. |
| Chuỗi trông giống toán tử | Giá trị có dấu ngoặc/dấu nháy được lưu ở field tự do | Không làm thay đổi tập bản ghi do HQL injection. |
| HQL fragment qua filter | Client đề nghị một biểu thức không có trong schema | API từ chối; không nối fragment vào query text. |
| Sort ngoài allowlist | Tên property, alias hoặc hướng không hỗ trợ | Không tạo HQL từ input thô. |
| IN collection rỗng/quá lớn | Danh sách 0, 1, nhiều và vượt giới hạn | Kết quả đúng chính sách; không ghép list thành câu lệnh. |
| LIKE chứa wildcard | Từ khóa có `%` hoặc `_` | Semantics tìm kiếm đúng yêu cầu; value vẫn bind. |
| Khác tenant | User A truyền ID tài khoản của B | Không trả/sửa dữ liệu B. |
| Bulk update | Điều kiện trạng thái không đạt hoặc ID ngoài tenant | Row count 0, không thay đổi bản ghi trái phép. |
| Second-order input | Lưu tên bằng ORM, worker đọc lại rồi tìm theo tên | Worker vẫn binding, không dùng string interpolation. |
| Native query trong ORM | Đường code dùng `createNativeQuery` | SQL value cũng được bind; không tự nghĩ ORM đã bảo vệ. |
| Error handling | Input sai kiểu hoặc query không hợp lệ | Lỗi được kiểm soát, không lộ stack trace hoặc HQL nội bộ. |

### 14.1. Mẫu test tích hợp kiểm tra kết quả và side effect

~~~text
Arrange:
  - Tạo tenant A và tenant B, mỗi tenant có một Account.
  - Tạo displayName chứa dấu nháy đơn trong tài khoản A.
Act:
  - Query theo tên đã tạo bằng tham số HQL.
  - User A thử yêu cầu ID account thuộc tenant B.
  - Thử update một account trong trạng thái không được phép.
Assert:
  - Query tìm được đúng account A theo giá trị literal.
  - Không có account B bị đọc hoặc ghi ngoài quyền.
  - Bulk update không đổi bản ghi trái phép.
  - Statement shape không phụ thuộc nội dung giá trị.
~~~

Đừng chỉ nhìn HTTP status. Một request có thể trả lỗi nhưng đã tạo side effect trước khi kiểm tra quyền hoặc trước rollback. Test nên kiểm tra **trạng thái database trước/sau**, row count, transaction và audit event tương ứng.

### 14.2. Review query và logging

- Với query được tạo bằng API, có thể quan sát SQL/HQL hoặc các tham số tại môi trường thử nghiệm để phát hiện interpolation.
- Không kết luận từ một dòng log SQL đã render có dấu nháy rằng driver thực thi bằng nối chuỗi; nhiều công cụ log định dạng query và value để dễ đọc.
- Kết hợp kiểm tra API gọi thực tế (`setParameter`, Criteria, raw SQL) và kết quả test, không dựa vào một vài chuỗi payload.
- Nếu phát hiện query dynamic có nguy cơ, sửa tại điểm tạo query rồi thêm regression test cho đường dữ liệu tương ứng.

## 15. Những hiểu nhầm thường gặp

**“Dùng Hibernate là không thể bị SQL injection.”** Hibernate hỗ trợ parameter binding, nhưng HQL/JPQL/native SQL tự ghép chuỗi vẫn tạo rủi ro. ORM không tự sửa một SQL/HQL string đã bị điều khiển.

**“HQL không phải SQL nên không có injection.”** HQL vẫn có parser và cú pháp riêng. Dữ liệu làm thay đổi HQL có thể thay đổi truy vấn SQL mà Hibernate tạo ra.

**“Chặn dấu nháy trong input là đủ.”** Blacklist có thể làm hỏng dữ liệu hợp lệ và không xử lý mọi ngữ cảnh truy vấn. Dùng binding cho value và allowlist cho cấu trúc động.

**“Criteria API loại bỏ mọi vấn đề bảo mật.”** Criteria giảm rủi ro nối chuỗi câu truy vấn, nhưng không tự kiểm tra tenant, quyền truy cập thuộc tính hay bất biến nghiệp vụ.

**“Có `setParameter` là có thể cho client chọn mọi tên entity hoặc property.”** Parameter đại diện cho value; identifier và đường dẫn thuộc tính cần API dựng cấu trúc có kiểm soát.

**“Dữ liệu đã lưu bằng ORM là đáng tin cho mọi query về sau.”** Một worker vẫn có thể gây second-order injection khi ghép giá trị đọc từ database vào HQL string mới.

**“Bulk update an toàn vì Hibernate sẽ kiểm tra entity như khi gọi save.”** Cần đánh giá semantics của bulk DML, callback, persistence context và quy tắc quyền; không nên dựa vào giả định tự động.

**“Bind đúng đồng nghĩa truy vấn có quyền đọc mọi bản ghi tìm được.”** Parameterization và authorization là hai lớp độc lập. Phải kiểm tra actor, target, tenant và hành động.

## 16. Checklist trước khi merge

1. **Nguồn dữ liệu:** Có HQL/JPQL được tạo từ HTTP, event, database, cache hoặc log không?
2. **HQL text:** Có phép nối hoặc interpolation nào nhận giá trị không tin cậy?
3. **Binding:** Mọi value có dùng named/positional parameter đúng API?
4. **Cấu trúc động:** Entity, property, JOIN, operator và ORDER BY có allowlist hoặc builder an toàn?
5. **Criteria/repository:** Có property path được client chọn tùy ý hoặc một đường query raw không?
6. **IN/LIKE/pagination:** Có giới hạn tập giá trị, xử lý wildcard và dùng API phân trang?
7. **Bulk mutation:** Có ràng buộc tenant, trạng thái, transaction, số lượng bản ghi được đổi và audit?
8. **Authorization:** Chủ thể và phạm vi tài nguyên được kiểm tra độc lập với binding?
9. **Quyền DB:** Connection phục vụ request có các quyền tối thiểu?
10. **Output:** Dữ liệu ORM trả về có lọc trường được phép, encode đúng HTML/JSON context khi cần?
11. **Second-order:** Dữ liệu đã lưu có bị worker/report ghép vào truy vấn mới?
12. **Kiểm thử:** Test tên có dấu nháy, sort lạ, tenant chéo, update trái trạng thái và lỗi có side effect?

## 17. Câu hỏi ôn tập

**Câu 1.** Tại sao `session.createQuery("... " + email)` có thể nguy hiểm dù dùng Hibernate?

**Trả lời:** Vì `email` vẫn trở thành một phần của **HQL text** trước khi Hibernate parse. ORM không tách dữ liệu khỏi cú pháp khi lập trình viên đã ghép chúng. Cần named/positional parameters hoặc Criteria API.

**Câu 2.** Có thể dùng `setParameter("column", requestedColumn)` để chọn property trong `order by` không?

**Trả lời:** Không. Value parameter không đại diện cho HQL property path. Cần map yêu cầu qua allowlist sang thuộc tính được phép, hoặc chọn một nhánh Criteria API được định nghĩa trước.

**Câu 3.** Nếu một query bind email đúng nhưng thiếu điều kiện tenant, đó có phải HQL injection không?

**Trả lời:** Không nhất thiết. Query có thể an toàn về cú pháp nhưng vi phạm **authorization** hoặc giới hạn dữ liệu. Phải ràng buộc tenant/owner theo người gọi đã được xác thực.

**Câu 4.** Dữ liệu được lưu an toàn bằng `entityManager.persist`, rồi worker ghép tên vào HQL. Lỗ hổng có biến mất không?

**Trả lời:** Không. Đây có thể là **second-order HQL injection**. Worker phải tiếp tục bind giá trị trong truy vấn mới; nơi lưu trữ không làm dữ liệu tự an toàn cho interpreter.

**Câu 5.** Vì sao dùng Criteria API vẫn cần kiểm tra sort key và các property được phép truy vấn?

**Trả lời:** Criteria tránh ghép HQL text ở nhiều tình huống, nhưng một property path tùy ý có thể vượt phạm vi chức năng, chạm trường nhạy cảm hoặc tạo query tốn tài nguyên. Cần allowlist và authorization.

## 18. Ghi nhớ

**ORM không phải tấm khiên tự động chống injection.** HQL là một ngôn ngữ truy vấn có cú pháp riêng; nếu dữ liệu chưa tin cậy bị nối thành HQL text, Hibernate vẫn có thể thực thi truy vấn đã bị thay đổi. Phòng vệ cốt lõi là **cấu trúc truy vấn do ứng dụng kiểm soát, value đi qua parameter binding**; dùng Criteria API hoặc repository an toàn khi phù hợp, và allowlist cho entity/property/toán tử/sort động.

Kết hợp **schema validation, canonicalization nhất quán, authorization theo actor/tenant/target, transaction, least privilege, kiểm thử direct và second-order injection**. Hãy bảo vệ tại từng sink cụ thể: SQL/HQL bằng binding, HTML bằng output encoding/DOM API phù hợp, shell bằng API thư viện/argument array, AI bằng phân cấp chỉ dẫn và kiểm soát quyền công cụ. Đó mới là cách giữ dữ liệu ở vai trò dữ liệu xuyên suốt vòng đời ứng dụng.
