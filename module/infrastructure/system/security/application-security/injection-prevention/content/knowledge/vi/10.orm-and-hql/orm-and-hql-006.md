# Specification an toàn

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Hiểu **Specification** trong hệ sinh thái Spring Data JPA: mô tả điều kiện truy vấn dưới dạng thành phần có cấu trúc thay vì ghép chuỗi HQL/JPQL/SQL từ đầu vào.
- Giải thích chính xác ranh giới giữa **field**, **operator**, **value**, **logic kết hợp** và **điều kiện quyền** khi thiết kế bộ lọc động.
- Dùng `Specification<T>`, JPA Criteria API và `JpaSpecificationExecutor` để xây truy vấn từ các lựa chọn **được server kiểm soát**.
- Thiết kế allowlist trường/toán tử, kiểm tra kiểu dữ liệu, giới hạn số điều kiện, sắp xếp, phân trang và thao tác với `LIKE`, `IN`, `NULL`, range.
- Nhận ra vì sao dùng ORM/Specification **không tự động ngăn** mọi injection, lỗi phân quyền hoặc truy vấn quá tốn tài nguyên.
- Viết kiểm thử xác minh bộ lọc không nhận cú pháp tùy ý, chính sách tenant luôn có hiệu lực và dữ liệu từ nguồn ngoài không bị nâng thành câu lệnh.

Bài thuộc chương **ORM và HQL** trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Phạm vi trực tiếp là phòng tránh injection ở truy vấn ORM/HQL/JPQL/SQL; ví dụ chủ yếu dùng **Java, Spring Data JPA và Jakarta Persistence Criteria API**. Các nguyên tắc về dữ liệu không tin cậy còn liên quan tới NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, nhưng mỗi bộ diễn giải đòi hỏi phòng vệ riêng.

## 1. Specification là gì và tại sao cần thiết?

**Specification** là cách đóng gói một điều kiện truy vấn thành một thành phần có thể tái sử dụng, kết hợp bằng logic `AND`/`OR` và đưa vào cơ chế truy vấn của JPA.

Trong Spring Data JPA, giao diện thường gặp có dạng khái niệm:

~~~java
@FunctionalInterface
public interface Specification<T> {
    Predicate toPredicate(
        Root<T> root,
        CriteriaQuery<?> query,
        CriteriaBuilder criteriaBuilder
    );
}
~~~

Đoạn trên trình bày **hình thức cốt lõi** để giải thích; chữ ký/API bổ trợ có thể thay đổi theo phiên bản Spring Data. Với một `Specification<OrderEntity>`, ứng dụng diễn đạt các điều kiện qua các node của Criteria API như `cb.equal(...)`, `cb.greaterThanOrEqualTo(...)` thay vì tạo một chuỗi:

~~~java
// KHÔNG AN TOÀN nếu email do client cung cấp.
String hql =
    "from OrderEntity o where o.customerEmail = '" + email + "'";
~~~

Một Specification đơn giản:

~~~java
static Specification<OrderEntity> emailEquals(String email) {
    return (root, query, cb) ->
        cb.equal(root.get("customerEmail"), email);
}
~~~

Ở cách thứ hai, ứng dụng **diễn đạt cấu trúc so sánh** bằng API JPA. Giá trị `email` không được ghép trực tiếp thành mã HQL.

Điểm cần thận trọng: Specification không phải chứng nhận “mọi phần đều an toàn”. Bên trong Specification, lập trình viên vẫn có thể chọn nhầm trường nhạy cảm, cho phép toán tử không mong muốn, bỏ phạm vi tenant hoặc sử dụng đường truy vấn raw ở chỗ khác. Mức độ an toàn phụ thuộc cả **cấu trúc do ai kiểm soát, cách JPA provider chuyển đổi truy vấn và chính sách quyền thực tế**.

## 2. Ranh giới tin cậy trong một bộ lọc ORM động

Giả sử người dùng tìm đơn hàng theo trạng thái, giá trị và ngày tạo. Client gửi:

~~~json
{
  "status": "PAID",
  "minTotalCents": 100000,
  "createdBefore": "2026-11-01T00:00:00Z",
  "sort": "newest",
  "pageSize": 20
}
~~~

Ta tách các trách nhiệm:

| Thành phần | Nguồn hoặc vai trò | Biện pháp bảo vệ |
| --- | --- | --- |
| `status` | Giá trị enum client lựa chọn | Validate enum, truyền giá trị dưới dạng dữ liệu |
| `minTotalCents` | Giá trị số trong điều kiện | Kiểm tra kiểu, range, độ chính xác |
| `createdBefore` | Giá trị thời gian | Parse định dạng rõ ràng, timezone, range |
| `sort` | Chọn cấu trúc `ORDER BY` | Allowlist khóa sort → property server xác định |
| `pageSize` | Ngân sách kết quả | Chặn max tại server, không tin giới hạn UI |
| `tenantId` | Phạm vi người dùng được xem | Lấy từ ngữ cảnh đã xác thực/ủy quyền |
| `field/operator` (nếu client gửi bộ lọc tùy chọn) | Có khả năng điều khiển cấu trúc query | Allowlist theo cặp field/operator, không nhận cú pháp raw |

~~~mermaid
flowchart TD
    C["Client: JSON, query, form"] --> V["Parse + validate hợp đồng"]
    V --> M["Map lựa chọn sang field/operator server quản lý"]
    M --> S["Spring Data Specification + Criteria API"]
    A["Authentication / authorization"] --> T["Specification scope theo tenant / đối tượng"]
    T --> Q["Kết hợp AND với bộ lọc nghiệp vụ"]
    S --> Q
    Q --> R["JpaSpecificationExecutor + Sort/Pageable"]
    R --> D["JPA provider → SQL / database"]
~~~

Ranh giới quan trọng là **dữ liệu client không trở thành HQL/SQL source**, và **bộ lọc do client chọn không được tự loại bỏ điều kiện quyền**.

## 3. ORM/HQL injection vẫn có thể xảy ra

HQL (Hibernate Query Language) và JPQL (Jakarta Persistence Query Language) đều là **ngôn ngữ truy vấn**. ORM chuyển đổi chúng thành SQL, nhưng nếu ứng dụng ghép input không tin cậy vào nguồn HQL/JPQL, dữ liệu vẫn có thể bị trình phân tích hiểu như cú pháp.

### Ví dụ HQL ghép chuỗi nguy hiểm

~~~java
// KHÔNG AN TOÀN: email có thể được diễn giải thành HQL syntax.
String hql = "select o from OrderEntity o " +
             "where o.customerEmail = '" + email + "'";

List<OrderEntity> orders = entityManager
    .createQuery(hql, OrderEntity.class)
    .getResultList();
~~~

Dữ liệu có dấu nháy hoặc biểu thức HQL bất thường có thể thay đổi ý nghĩa điều kiện. Việc `createQuery` nhận một chuỗi không tự sửa chuỗi đó.

### Cùng chức năng, dùng named parameter

~~~java
List<OrderEntity> orders = entityManager
    .createQuery(
        "select o from OrderEntity o " +
        "where o.customerEmail = :email",
        OrderEntity.class
    )
    .setParameter("email", email)
    .getResultList();
~~~

Cấu trúc truy vấn được xác định trong mã; `email` là **giá trị được bind**.

Đối với native SQL, quy tắc tương tự: dùng các API bind của provider/driver. Hãy phân biệt **named parameter của JPQL/HQL** với cơ chế tham số hóa native SQL, vì hỗ trợ cú pháp placeholder có thể khác nhau theo provider và driver.

## 4. Thiết kế một hợp đồng tìm kiếm hẹp trước khi viết Specification

Thay vì cho client gửi nguyên một cây Criteria hoặc đoạn `where`, trước hết hãy định nghĩa một **DTO nghiệp vụ**:

~~~java
// Java record, minh họa với Java hỗ trợ record.
public record OrderSearchRequest(
    String status,
    Long minTotalCents,
    String createdBefore,
    String sort,
    Integer pageSize
) {}
~~~

Trong ví dụ:

- `status`: chỉ cho phép `NEW`, `PAID`, `CANCELLED`; có thể bỏ trống để không lọc theo status.
- `minTotalCents`: số nguyên không âm, tối đa một ngưỡng nghiệp vụ; có thể bỏ trống.
- `createdBefore`: chuỗi thời gian ISO-8601 chuẩn UTC; có thể bỏ trống.
- `sort`: `newest`, `oldest` hoặc `total_high`, không nhận tên property tùy ý.
- `pageSize`: số nguyên trong khoảng 1–100, có giới hạn ở server.

Ví dụ JSON hợp lệ:

~~~json
{
  "status": "PAID",
  "minTotalCents": 100000,
  "createdBefore": "2026-11-01T00:00:00Z",
  "sort": "newest",
  "pageSize": 20
}
~~~

Ví dụ cần từ chối:

~~~json
{
  "status": { "$ne": "CANCELLED" },
  "minTotalCents": "0 OR 1=1",
  "createdBefore": "not-a-date",
  "sort": "customer.secretField",
  "pageSize": 1000000
}
~~~

JSON hợp lệ về cú pháp không có nghĩa hợp đồng hợp lệ. Để thực thi hợp đồng, cần validation ở **server** (bean validation, schema hoặc logic tương đương), cùng giới hạn bytes request tại gateway/parser.

Lợi ích của DTO hẹp là ứng dụng không phải tự xây một ngôn ngữ query tổng quát chỉ để phục vụ vài bộ lọc cụ thể.

## 5. Specification cơ bản: cấu trúc truy vấn do server tạo

Giả sử entity `OrderEntity` có các property:

~~~java
// Trích ý tưởng entity; annotation ánh xạ bảng được lược bỏ.
class OrderEntity {
    Long id;
    Long tenantId;
    OrderStatus status;
    Long totalCents;
    Instant createdAt;
    String customerEmail;
}

enum OrderStatus {
    NEW, PAID, CANCELLED
}
~~~

Dùng các hàm Specification nhỏ, cố định trường và toán tử:

~~~java
import java.time.Instant;
import org.springframework.data.jpa.domain.Specification;

public final class OrderSpecifications {
    private OrderSpecifications() {}

    public static Specification<OrderEntity> inTenant(Long tenantId) {
        return (root, query, cb) ->
            cb.equal(root.get("tenantId"), tenantId);
    }

    public static Specification<OrderEntity> hasStatus(OrderStatus status) {
        return (root, query, cb) ->
            cb.equal(root.get("status"), status);
    }

    public static Specification<OrderEntity> minTotalCents(Long minCents) {
        return (root, query, cb) ->
            cb.greaterThanOrEqualTo(
                root.<Long>get("totalCents"), minCents
            );
    }

    public static Specification<OrderEntity> createdBefore(Instant limit) {
        return (root, query, cb) ->
            cb.lessThan(root.<Instant>get("createdAt"), limit);
    }
}
~~~

Điểm đáng chú ý:

1. `root.get("status")`, `root.get("totalCents")` và `root.get("createdAt")` là tên property **do lập trình viên chọn**.
2. `cb.equal`, `cb.greaterThanOrEqualTo` và `cb.lessThan` là **toán tử do server định nghĩa**.
3. `status`, `minCents` và `limit` là giá trị sau khi đã qua validation.
4. `tenantId` phải đến từ nguồn quyền đã được server xác minh; không lấy từ một trường request mà client có thể tự khai.

Criteria API là cách **biểu diễn truy vấn có cấu trúc**, tránh nối thủ công HQL text. JPA provider thường biểu diễn giá trị bằng bind parameters khi sinh SQL, nhưng chi tiết literal/binding có thể phụ thuộc provider và cấu hình. **Hãy kiểm tra SQL và bind values thực tế** nếu muốn chứng minh một đường truy vấn cụ thể đáp ứng yêu cầu bảo mật; không chỉ dựa vào tên API.

### Có nên dùng JPA static metamodel?

Nếu dự án có sinh metamodel, có thể dùng các property kiểu `OrderEntity_.status` thay cho chuỗi `"status"` ở những API hỗ trợ:

~~~java
return (root, query, cb) ->
    cb.equal(root.get(OrderEntity_.status), status);
~~~

Metamodel giảm lỗi gõ tên property và hỗ trợ refactor, nhưng **không thay** việc kiểm tra quyền hay hạn chế những field được phép lọc.

## 6. Kết hợp Specification và giữ chính sách tenant

Repository hỗ trợ Specification thường khai báo:

~~~java
public interface OrderRepository
    extends JpaRepository<OrderEntity, Long>,
            JpaSpecificationExecutor<OrderEntity> {
}
~~~

Trong service, ta tạo scope bắt buộc từ danh tính đã xác minh, rồi kết hợp với các điều kiện nghiệp vụ bằng `AND`:

~~~java
Specification<OrderEntity> spec =
    OrderSpecifications.inTenant(authenticatedTenantId);

if (parsedStatus != null) {
    spec = spec.and(OrderSpecifications.hasStatus(parsedStatus));
}

if (minTotalCents != null) {
    spec = spec.and(OrderSpecifications.minTotalCents(minTotalCents));
}

if (parsedBefore != null) {
    spec = spec.and(OrderSpecifications.createdBefore(parsedBefore));
}

Page<OrderEntity> page =
    orderRepository.findAll(spec, pageable);
~~~

Điều quan trọng là phạm vi tenant **luôn được thêm**, kể cả khi người dùng không gửi điều kiện nào. Với sản phẩm nhiều vai trò, policy có thể phức tạp hơn (tenant, chủ sở hữu, ACL, chia sẻ giữa nhóm, loại đơn hàng); khi đó cần thiết kế scope đúng nghiệp vụ.

### Sai lầm với OR làm yếu điều kiện quyền

Giả sử mục tiêu là tìm đơn hàng trạng thái `PAID` hoặc `NEW` **trong tenant hiện tại**.

Cách kết hợp đúng về logic:

~~~java
Specification<OrderEntity> statusEither =
    OrderSpecifications.hasStatus(OrderStatus.PAID)
        .or(OrderSpecifications.hasStatus(OrderStatus.NEW));

Specification<OrderEntity> scoped =
    OrderSpecifications.inTenant(authenticatedTenantId)
        .and(statusEither);
~~~

Truy vấn tương đương về logic:

~~~sql
WHERE tenant_id = :tenantId
  AND (status = :paid OR status = :new)
~~~

Một cấu trúc không đúng:

~~~sql
WHERE tenant_id = :tenantId AND status = :paid
   OR status = :new
~~~

Do ưu tiên toán tử SQL, nhánh `OR status = :new` có thể chọn bản ghi **ngoài tenant**. Specification không ngăn một lập trình viên kết hợp điều kiện quyền sai thứ tự; phải có test cross-tenant.

**Không để bộ lọc do client cung cấp quyết định xem scope quyền có được thêm hay không.** Kể cả một filter được lưu trong database, tái sử dụng ở job nền hoặc do mô hình AI gợi ý, scope quyền phải được xác định tại thời điểm thực thi thích hợp.

## 7. Validation dữ liệu trước khi tạo Specification

Định dạng đúng chưa phải chứng nhận quyền hoặc chứng nhận truy vấn an toàn. Validation định nghĩa **giá trị nào là hợp lệ cho tính năng**, còn Specification đảm bảo ý định truy vấn được biểu diễn bằng cấu trúc có kiểm soát.

~~~java
private static OrderStatus parseStatus(String raw) {
    if (raw == null) return null;

    // Không tự chuyển một chuỗi lạ sang property/toán tử khác.
    return switch (raw) {
        case "NEW" -> OrderStatus.NEW;
        case "PAID" -> OrderStatus.PAID;
        case "CANCELLED" -> OrderStatus.CANCELLED;
        default -> throw new IllegalArgumentException("Invalid status");
    };
}

private static Long parseMinCents(Long value) {
    if (value == null) return null;
    if (value < 0 || value > 1_000_000_000_000L) {
        throw new IllegalArgumentException("Invalid amount");
    }
    return value;
}

private static Instant parseCreatedBefore(String raw) {
    if (raw == null) return null;
    try {
        return Instant.parse(raw);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException("Invalid timestamp");
    }
}
~~~

Trong API thật, cần trả thông báo lỗi request phù hợp, không để lỗi conversion biến thành `500`. Việc giới hạn format thời gian có thể nghiêm ngặt hơn (ví dụ UTC bắt buộc) tùy hợp đồng; `Instant.parse` chấp nhận những biểu diễn phù hợp API Java, không tự quyết định quy tắc nghiệp vụ.

**Đừng tự chuyển tất cả input bằng `toString()`**. Object hoặc mảng ở vị trí cần scalar có thể mang ý nghĩa bất ngờ khi được chuyển kiểu.

## 8. Sorting và pagination: cũng là cấu trúc động

Một lỗi phổ biến trong API ORM là để client chọn property sắp xếp tùy ý:

~~~java
// Dễ sai chính sách nếu client được chọn mọi property.
Sort sort = Sort.by(request.sort());
~~~

Tùy framework và API cụ thể, `Sort.by` thường xử lý property path theo cơ chế ORM chứ không nhất thiết tạo SQL injection trực tiếp. Tuy nhiên, cho client chọn mọi property có thể tạo nguy cơ **truy vấn field nhạy cảm, traversal qua quan hệ, lỗi runtime hoặc truy vấn tốn tài nguyên**. Và nếu dùng escape hatch như biểu thức raw/unsafe sort, cú pháp được kiểm soát càng quan trọng.

### Ánh xạ khóa lựa chọn sang property do server chấp thuận

~~~java
private static Sort parseSort(String key) {
    if (key == null) {
        throw new IllegalArgumentException("Missing sort");
    }
    return switch (key) {
        case "newest" ->
            Sort.by(Sort.Order.desc("createdAt"), Sort.Order.asc("id"));
        case "oldest" ->
            Sort.by(Sort.Order.asc("createdAt"), Sort.Order.asc("id"));
        case "total_high" ->
            Sort.by(Sort.Order.desc("totalCents"), Sort.Order.asc("id"));
        default ->
            throw new IllegalArgumentException("Invalid sort");
    };
}

private static Pageable parsePageable(OrderSearchRequest req) {
    Integer size = req.pageSize();
    if (size == null || size < 1 || size > 100) {
        throw new IllegalArgumentException("Invalid pageSize");
    }
    return PageRequest.of(0, size, parseSort(req.sort()));
}
~~~

Ký hiệu `newest`/`oldest`/`total_high` là API contract công khai; property như `createdAt` nằm trong mã server. Thêm khóa phụ `id` giúp sắp xếp ổn định nếu nhiều bản ghi cùng thời gian/tổng tiền.

Đừng coi phân trang là miễn phí: truy vấn count, offset lớn hoặc sắp xếp trên quan hệ phức tạp có thể tốn kém. Áp dụng giới hạn page index, max result, timeout và xem xét cursor pagination khi khối lượng dữ liệu lớn.

### Cảnh giác với raw/unsafe sort

Một số ORM hoặc query API cho phép truyền biểu thức sắp xếp thô (chẳng hạn `JpaSort.unsafe` trong những phiên bản hỗ trợ). Chỉ sử dụng các đường này với **biểu thức do mã nguồn kiểm soát**, không chuyển nguyên chuỗi từ client.

## 9. Bộ lọc nâng cao: tránh một AST truy vấn tùy ý

Có ứng dụng muốn client gửi cấu trúc:

~~~json
{
  "filters": [
    { "field": "status", "operator": "eq", "value": "PAID" },
    { "field": "totalCents", "operator": "gte", "value": 100000 }
  ]
}
~~~

Cấu trúc JSON không tự làm giá trị đáng tin. Phải xây **ma trận allowlist field/operator/value**:

| Field công khai | Property JPA | Kiểu | Operator cho phép |
| --- | --- | --- | --- |
| `status` | `status` | Enum `OrderStatus` | `eq`, `in` |
| `totalCents` | `totalCents` | Long không âm | `gte`, `lte` |
| `createdAt` | `createdAt` | Instant | `before`, `after` |
| `customerEmail` | `customerEmail` | String | `eq`, `contains` |
| `tenantId` | Không mở quyền chọn tùy ý | Lấy từ xác thực | **Không operator từ client** |
| `internalNote` | Không công khai | Không áp dụng | **Không operator nào** |

Từ đó ánh xạ **cặp field/operator** sang Specification cụ thể, thay vì truyền nguyên chuỗi field/operator vào `root.get(rawField)` hoặc dùng raw query.

Ví dụ pseudocode:

~~~java
return switch (term.field() + ":" + term.operator()) {
    case "status:eq" ->
        OrderSpecifications.hasStatus(parseStatusValue(term.value()));
    case "totalCents:gte" ->
        OrderSpecifications.minTotalCents(parseLongValue(term.value()));
    case "createdAt:before" ->
        OrderSpecifications.createdBefore(parseInstantValue(term.value()));
    default ->
        throw new InvalidFilterException("Unsupported field/operator");
};
~~~

`parseStatusValue`, `parseLongValue` và `parseInstantValue` là các hàm kiểm tra dữ liệu JSON tương ứng, phải phân biệt giá trị scalar/mảng/object và giới hạn kiểu, độ dài, miền giá trị. Đây là **pseudocode theo hợp đồng**, không phải toàn bộ endpoint chạy được nếu chưa định nghĩa các hàm/exception.

**Không nên xây một ngôn ngữ truy vấn tùy ý** nếu sản phẩm chỉ cần ba hoặc bốn bộ lọc. Mỗi toán tử mới làm tăng mặt phẳng truy vấn, chi phí kiểm thử và nguy cơ cấu hình quyền sai.

## 10. Các toán tử thường gặp trong Specification

### 10.1. Equality: `eq`

~~~java
static Specification<OrderEntity> hasStatus(OrderStatus status) {
    return (root, query, cb) ->
        cb.equal(root.get("status"), status);
}
~~~

Hãy dùng enum hoặc kiểu có giá trị hữu hạn cho `status`. Nếu client gửi chuỗi tên field hoặc đoạn HQL để biểu diễn điều kiện, phải từ chối trừ khi nó thuộc contract được phép.

### 10.2. Range: `gte`, `lte`, `before`, `after`

~~~java
static Specification<OrderEntity> maxTotalCents(Long maxCents) {
    return (root, query, cb) ->
        cb.lessThanOrEqualTo(
            root.<Long>get("totalCents"), maxCents
        );
}

static Specification<OrderEntity> createdAfter(Instant since) {
    return (root, query, cb) ->
        cb.greaterThan(root.<Instant>get("createdAt"), since);
}
~~~

Với khoảng thời gian, xác định rõ có **bao gồm biên** hay không. Với số tiền, cân nhắc dùng số nguyên theo đơn vị nhỏ nhất hoặc kiểu decimal thích hợp, không tùy tiện dùng floating point để so sánh giá trị tài chính.

### 10.3. Membership: `IN`

~~~java
static Specification<OrderEntity> statusIn(Set<OrderStatus> statuses) {
    return (root, query, cb) -> root.get("status").in(statuses);
}
~~~

Trước khi tạo Specification, kiểm tra:

- Tập có từ 1 đến một số phần tử tối đa được công bố, chẳng hạn 3.
- Từng phần tử thuộc enum được hỗ trợ.
- Không nhận object nested ở vị trí chỉ cho phép scalar.
- Mảng rỗng có ngữ nghĩa **rõ ràng**: ở ví dụ này là input không hợp lệ, không tự biến thành truy vấn không giới hạn.
- Truy vấn luôn giữ scope quyền bất kể có bộ lọc `IN` hay không.

JPA provider xây biểu thức membership, nhưng cần xác minh cách binding đối với collection của provider thực tế và giới hạn số tham số, số phần tử của database.

### 10.4. Tìm chuỗi nguyên văn với LIKE

`LIKE` mang ngữ nghĩa wildcard: `%` khớp một chuỗi bất kỳ, `_` khớp một ký tự. Dữ liệu đã được bind vẫn có thể làm **phạm vi tìm kiếm rộng hơn** nếu người dùng nhập wildcard. Đây khác với việc dữ liệu thay đổi **cú pháp** SQL.

Ví dụ dùng `!` làm escape character:

~~~java
private static String escapeLikeLiteral(String value) {
    return value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_");
}

static Specification<OrderEntity> emailContainsLiteral(String keyword) {
    String pattern = "%" +
        escapeLikeLiteral(keyword.toLowerCase(Locale.ROOT)) +
        "%";

    return (root, query, cb) ->
        cb.like(
            cb.lower(root.<String>get("customerEmail")),
            pattern,
            '!'
        );
}
~~~

Ví dụ dựa trên API `CriteriaBuilder.like` có hỗ trợ escape character; hành vi cụ thể cần được kiểm tra với JPA provider và database đang dùng. Hợp đồng nên giới hạn độ dài `keyword` và xác định có so sánh phân biệt hoa/thường, accent hay không. Với tìm kiếm phức tạp, có thể cần full-text search chuyên dụng.

### 10.5. NULL và `IS NULL`

SQL có ngữ nghĩa ba giá trị; `field = NULL` không giống `field IS NULL`. Nếu nghiệp vụ cho phép lọc trường chưa có giá trị:

~~~java
static Specification<OrderEntity> emailIsNull() {
    return (root, query, cb) ->
        cb.isNull(root.get("customerEmail"));
}
~~~

Cấp phép `isNull` theo **field** cụ thể. Đừng để client gửi chuỗi `"IS NULL"` như operator raw, và phải phân biệt JSON `null` với chuỗi `"null"` hoặc việc bỏ field.

## 11. Joins, collections và quyền truy cập

Một Specification có thể lọc theo quan hệ:

~~~java
static Specification<OrderEntity> customerNameEquals(String name) {
    return (root, query, cb) -> {
        Join<OrderEntity, CustomerEntity> customer =
            root.join("customer", JoinType.INNER);
        return cb.equal(customer.get("name"), name);
    };
}
~~~

Join cũng có rủi ro riêng:

- **Không cho client tùy ý nhập relation path** như `customer.account.organization.secret`. Một path có thể làm lộ trường không được phép hoặc tạo truy vấn rất tốn tài nguyên.
- Cho phép join qua quan hệ nào phải được quyết định từ **hợp đồng API** và chính sách quyền.
- Với quan hệ một-nhiều, join có thể nhân bản hàng gốc; có thể cần `distinct` hoặc thiết kế query khác. Điều này ảnh hưởng phân trang/count.
- Fetch join và pagination có tương tác khó; không tự thêm fetch join trong mọi Specification nếu chưa đánh giá.
- Scope tenant vẫn phải ràng buộc đúng cả entity gốc và các dữ liệu liên quan theo chính sách.

Cần kiểm tra truy vấn thật sinh ra, SQL plan và tính đúng của dữ liệu trả về. Một Specification có vẻ hợp lệ về cấu trúc nhưng join nhầm bảng hoặc bỏ giới hạn tenant vẫn là lỗi quan trọng.

## 12. Phân biệt injection với authorization failure trong ORM

Xét truy vấn Criteria:

~~~java
static Specification<OrderEntity> byId(Long id) {
    return (root, query, cb) -> cb.equal(root.get("id"), id);
}
~~~

Điều kiện này có thể không chứa SQL injection, nhưng nếu user A được phép tự chọn `id` của đơn hàng thuộc user B, API có thể bị **broken object-level authorization (BOLA/IDOR)**.

Một điều kiện quyền tương ứng:

~~~java
static Specification<OrderEntity> ownedBy(Long userId) {
    return (root, query, cb) ->
        cb.equal(root.get("ownerId"), userId);
}
~~~

Sau đó kết hợp điều kiện **cùng lúc**:

~~~java
Specification<OrderEntity> spec =
    byId(requestedOrderId)
      .and(ownedBy(authenticatedUserId));
~~~

Trong hệ thống nhiều tenant, có thể cần thêm `inTenant(authenticatedTenantId)`. Chính sách này khác tùy sản phẩm; không coi một điều kiện `tenantId` là đủ trong mọi mô hình quyền.

**Cần tách ba câu hỏi:**

| Câu hỏi | Loại kiểm soát |
| --- | --- |
| Input có đúng kiểu và thuộc miền nghiệp vụ không? | Input validation |
| Input có trở thành cú pháp HQL/SQL do client điều khiển không? | Structured query + parameter binding |
| Người gọi có quyền xem/chỉnh bản ghi đó không? | Authorization theo hành động và đối tượng |

Cả ba đều cần nhưng giải quyết ba vấn đề khác nhau.

## 13. Specification không tự bảo vệ thao tác ghi

Nhiều ví dụ Specification dùng với `findAll`, nhưng hệ thống cũng có chức năng sửa/xóa hàng loạt. Không được suy rằng “API tìm kiếm đã có scope an toàn” thì các thao tác `update`/`delete` khác cũng được bảo vệ.

Ví dụ một chức năng xóa các đơn hàng đã hủy cần:

1. Xác định chủ thể có **quyền xóa** ở cấp phù hợp (khác quyền đọc).
2. Giới hạn **tenant, trạng thái và tập đối tượng** trong điều kiện hiệu lực của lệnh xóa.
3. Xác định tác dụng khi có bản ghi ngoài quyền: từ chối toàn bộ hay xử lý một phần.
4. Sử dụng parameterized HQL/JPQL hoặc API Criteria tương ứng cho giá trị, không ghép ID/status vào query text.
5. Kiểm soát giới hạn số bản ghi, transaction, optimistic locking/audit và side effect.

Nếu dùng bulk update/delete, cần hiểu hành vi riêng của JPA đối với persistence context, entity callbacks, cascade và kiểm tra version, thay vì mặc nhiên giả định hành vi giống `save(entity)`. Specification chỉ là một cơ chế biểu diễn predicate; **không tự quyết định chính sách thay đổi dữ liệu**.

## 14. Vấn đề nguồn gốc dữ liệu: admin, database, queue và AI

Đừng chỉ xem form của user thường là nguồn không tin cậy:

- **Admin** có quyền vận hành nhưng giá trị họ nhập, import hoặc sao chép vẫn cần được xử lý như dữ liệu khi đưa vào HQL/SQL.
- **Bản ghi trong database** có thể được nhập từ lâu; khi đọc ra để tạo truy vấn mới, nó không tự an toàn cho việc ghép chuỗi.
- **Queue và worker** có thể chuyển tiếp một filter từ client; worker cần bảo vệ tại lần thực thi.
- **AI-generated filters** là các đề xuất có thể sai hoặc chịu prompt injection; không tự động cấp quyền dùng field/operator tùy ý chỉ vì JSON do mô hình tạo trông đúng cấu trúc.

Ví dụ dữ liệu đã lưu:

~~~text
Request client
  → lưu tên bộ lọc bằng ORM an toàn
  → scheduler đọc lại cấu hình bộ lọc
  → ghép text bộ lọc vào HQL
  → lỗi second-order injection có thể xuất hiện
~~~

Cách phòng vệ là **lưu một DTO/AST có allowlist**, kiểm tra lại khi thực thi và xây Specification từ các node được phép. Nếu cấu hình có thể đã cũ, cần chính sách version/schema migration phù hợp. Tất cả các lần thực thi phải kiểm tra quyền trong ngữ cảnh tác vụ, không tin rằng request tạo cấu hình trước đây đã phân quyền mãi mãi.

## 15. Những cách dùng ORM/Specification dễ sai

| Anti-pattern | Vấn đề | Hướng sửa |
| --- | --- | --- |
| `"where o.email = '" + email + "'"` | HQL string concatenation nguy hiểm | `:email` + `setParameter` hoặc Criteria/Specification |
| Native SQL ghép input sau khi dùng repository | ORM không sửa chuỗi SQL đã bị ghép | Bind tham số của native query/driver |
| Client chọn raw `field`/`operator` | Có thể điều khiển cấu trúc, truy cập trường ngoài hợp đồng | Allowlist cặp field/operator |
| `root.get(request.field())` cho mọi property | Có thể vượt chính sách field hoặc tạo traversal/performance issue | Map khóa công khai sang property server chỉ định |
| `Sort.by(request.sort())` không giới hạn | Có thể chạm property không được công khai hoặc query nặng | Allowlist sort và page size |
| Raw/unsafe sort từ client | Biểu thức động có thể bị diễn giải như cú pháp | Chỉ mảnh expression do server sở hữu |
| `scope.or(userFilter)` | Bộ lọc có thể mở rộng qua ngoài phạm vi quyền | `scope.and(userFilter)` với ngoặc đúng |
| Thực thi toàn bộ object filter JSON | Object có thể chứa ngữ nghĩa query không mong muốn | DTO hẹp, translate sang Spec đã được phép |
| Tự động join mọi relation do client nêu | Có thể lộ dữ liệu và làm query rất tốn | Cố định quan hệ được lọc/đọc |
| Tin rằng Specification luôn bind mọi literal | Provider/config có thể có khác biệt | Kiểm tra SQL được sinh, giữ giá trị qua API thích hợp |
| Không giới hạn count/offset/page | Truy vấn hợp lệ vẫn có thể gây quá tải | Page size, timeout, quota, index |
| Truy vấn đọc đã an toàn nên thao tác xóa cũng an toàn | Quyền và side effect khác nhau | Kiểm tra quyền theo hành động tại query thực thi |

Cần đọc code tại **đích thực thi**, không chỉ nhìn tên API hoặc annotation. Nếu cuối cùng vẫn có một đoạn `createQuery(untrustedString)`, nguy cơ injection chưa được loại bỏ.

## 16. Một dịch vụ tìm kiếm hoàn chỉnh theo hướng có cấu trúc

Đoạn code dưới đây minh họa đường đi tổng thể; các lớp entity, repository, exception và thành phần xác thực phải được định nghĩa theo dự án.

~~~java
public Page<OrderEntity> searchOrders(
    OrderSearchRequest request,
    AuthenticatedPrincipal principal
) {
    if (!principal.hasPermission("orders:read")) {
        throw new AccessDeniedException("orders:read required");
    }

    OrderStatus status = parseStatus(request.status());
    Long minTotal = parseMinCents(request.minTotalCents());
    Instant before = parseCreatedBefore(request.createdBefore());
    Pageable pageable = parsePageable(request);

    // tenantId lấy từ ngữ cảnh quyền, không từ request.
    Long tenantId = principal.getTenantId();

    Specification<OrderEntity> spec =
        OrderSpecifications.inTenant(tenantId);

    if (status != null) {
        spec = spec.and(OrderSpecifications.hasStatus(status));
    }
    if (minTotal != null) {
        spec = spec.and(OrderSpecifications.minTotalCents(minTotal));
    }
    if (before != null) {
        spec = spec.and(OrderSpecifications.createdBefore(before));
    }

    return orderRepository.findAll(spec, pageable);
}
~~~

### Điều gì đã được cố định?

| Vị trí | Ai quyết định? | Lý do |
| --- | --- | --- |
| Entity và các property được lọc | Server | Không nhận raw entity/table/property path tùy ý |
| Toán tử `equal/gte/lessThan` | Server | Không nhận raw HQL/SQL operator |
| Giá trị status/số tiền/ngày | Client, sau validation | Được truyền vào Criteria API như dữ liệu |
| Tenant scope | Principal đã xác thực + chính sách | Bắt buộc, client không thể vô hiệu hóa |
| Sort và page size | Client chọn khóa hợp lệ; server ánh xạ | Giới hạn query và tập property |
| Thực thi | JPA provider/repository | Kiểm soát kết quả, quota, timeout theo hệ thống |

Trong hệ thống thực, phần trả về nên là DTO hoặc projection phù hợp với quyền, không mặc nhiên serialize toàn bộ entity có quan hệ nhạy cảm. Serialization quan hệ lazy và vòng tham chiếu có thể tạo thêm vấn đề về hiệu năng hoặc lộ dữ liệu, dù query đã có predicate đúng.

## 17. Kiểm thử Specification an toàn

Kiểm thử nên tách hai hướng: **khả năng input thay đổi truy vấn** và **quyền trên dữ liệu**. Môi trường kiểm thử cần dữ liệu mẫu ở ít nhất hai tenant, người dùng có các quyền khác nhau và nhiều trạng thái đơn hàng.

### 17.1. Bảng trường hợp

| Nhóm | Đầu vào | Kỳ vọng |
| --- | --- | --- |
| Status hợp lệ | `PAID` | Chỉ các đơn hàng PAID trong scope |
| Status sai | Chuỗi lạ, object thay string | Từ chối request |
| Số tiền biên | -1, 0, max, max+1 | Hành vi theo hợp đồng |
| Timestamp sai | Ngày không tồn tại, timezone sai quy tắc | Từ chối |
| Sort sai | Property không có trong allowlist | Từ chối trước query |
| Page size quá lớn | 1000 khi max=100 | Từ chối hoặc ép về trần theo contract rõ |
| HQL-like input | Chuỗi chứa dấu nháy, toán tử hoặc chú thích trong trường text | Không trở thành cú pháp truy vấn |
| Bộ lọc nâng cao | `field=internalNote`, `op=raw` | Không được cấp phép |
| Logic kết hợp | Status OR nhưng tenant vẫn bắt buộc | Không trả bản ghi tenant khác |
| Join | Lọc quan hệ được phép và không được phép | Không mở đường truy cập field ngoài hợp đồng |
| Dữ liệu đã lưu | Filter từ DB/queue được tái thực thi | Được validate lại |
| Authorization | User tenant A yêu cầu order tenant B | Không đọc/sửa dữ liệu ngoài quyền |
| Tài nguyên | Nhiều filter, keyword dài, phân trang xa | Giới hạn chi phí, timeout/quota phù hợp |

### 17.2. Unit test cho hàm Specification

~~~java
// Ví dụ JUnit 5 kết hợp dữ liệu mẫu trong một test repository.
// Có thể dùng @DataJpaTest và một DB test phù hợp với production dialect.
@Test
void scopedSpecificationDoesNotReturnOtherTenant() {
    Long tenantA = 10L;

    Specification<OrderEntity> spec =
        OrderSpecifications.inTenant(tenantA)
            .and(OrderSpecifications.hasStatus(OrderStatus.PAID));

    List<OrderEntity> result = orderRepository.findAll(spec);

    assertThat(result).allMatch(
        order -> order.getTenantId().equals(tenantA)
            && order.getStatus() == OrderStatus.PAID
    );
}
~~~

Kiểm thử này cần fixtures có dữ liệu của tenant khác, không chỉ database rỗng. Dùng database hoặc dialect tương thích giúp phát hiện khác biệt về `LIKE`, `NULL`, kiểu thời gian và cách SQL được sinh.

### 17.3. Kiểm thử HQL binding

~~~java
@Test
void hqlValueRemainsData() {
    String unusualEmail = "' OR 1=1 --";

    List<OrderEntity> result = entityManager.createQuery(
            "select o from OrderEntity o where o.customerEmail = :email",
            OrderEntity.class
        )
        .setParameter("email", unusualEmail)
        .getResultList();

    // Với fixtures không chứa email bằng đúng chuỗi trên,
    // truy vấn không được mở rộng thành "tất cả bản ghi".
    assertThat(result).isEmpty();
}
~~~

Cùng payload, thêm kiểm thử đường Criteria/Specification tạo từ trường text được phép nếu API thực hỗ trợ tìm email. Không nên chỉ kiểm tra số lượng kết quả; hãy quan sát cách driver/provider tạo SQL và bind values nếu có điều kiện.

### 17.4. Test quyền độc lập

Giữ input đúng kiểu và cùng query logic, nhưng thay principal:

1. Người không có quyền `orders:read` phải bị từ chối.
2. Tenant A không thể xem đơn hàng tenant B.
3. Người có quyền xem nhưng không có quyền xóa không thể gọi tác vụ xóa.
4. Nếu input có `OR` hoặc danh sách ID, điều kiện quyền vẫn áp dụng cho **mọi nhánh**.
5. Không có side effect nếu request bị từ chối.

Test SQL injection và test authorization phải có ca riêng, đồng thời có ca kết hợp để phát hiện khi lỗi cấu trúc query làm suy yếu phạm vi quyền.

## 18. Checklist code review

- [ ] Client gửi DTO/bộ lọc có hợp đồng rõ ràng, không gửi raw HQL/JPQL/native SQL.
- [ ] Các Specification dùng property và operator **do server quản lý**, không truyền nguyên raw field/operator tới query.
- [ ] Giá trị được validate và đưa qua Criteria/binding theo API provider; không ghép vào nguồn query.
- [ ] Kiểm tra các chỗ `createQuery`, `createNativeQuery`, raw SQL, string interpolation và unsafe sort.
- [ ] `AND/OR` có dấu ngoặc logic đúng; tenant/owner scope không thể bị một nhánh user filter phủ qua.
- [ ] Tên field sort, hướng sort, page size, page index và số filter được giới hạn.
- [ ] `IN`, range, `LIKE`, `NULL` có ngữ nghĩa được định nghĩa và test các giá trị biên.
- [ ] Joins và traversal quan hệ chỉ theo tập được phép; pagination/count không bị nhân bản hàng ngoài ý muốn.
- [ ] Được kiểm tra quyền theo **principal, hành động, đối tượng, tenant**, không tin request tự khai role/tenant.
- [ ] Query đọc và thao tác ghi/xóa đều có kiểm tra quyền riêng.
- [ ] Truy vấn có giới hạn tài nguyên, quyền DB tối thiểu và cơ chế ghi log/audit không lộ dữ liệu nhạy cảm.
- [ ] Test tích hợp có dữ liệu ít nhất hai tenant và kiểm tra SQL/provider thực tế khi cần.
- [ ] Dữ liệu từ DB, queue, file hay AI vẫn được validate trước lần tạo query mới.
- [ ] Bất kỳ đầu ra nào được render thành HTML hoặc dùng ở template/AI đều có **phòng vệ theo ngữ cảnh riêng**, không dựa vào Specification.

## 19. Tình huống tự luyện

**Tình huống A — Dùng Specification nhưng cho client chọn property.** API gọi `root.get(request.field())` mà không kiểm tra field. Có chắc là SQL injection không?

**Phân tích:** Không nhất thiết tạo SQL injection giống nối raw HQL, vì Criteria provider thường xử lý property path theo metadata entity. Nhưng thiết kế vẫn có thể cho lọc field không được công khai, gây lỗi runtime hoặc tăng chi phí. Cần allowlist field và các quan hệ được phép.

**Tình huống B — HQL vẫn ghép chuỗi.** Service dùng Spring Data JPA cho hầu hết chức năng, nhưng báo cáo đặc biệt gọi `createQuery("from OrderEntity where status = '" + status + "'")`. Có còn rủi ro injection?

**Phân tích:** Có. ORM không tự bảo vệ một chuỗi HQL đã được ghép từ dữ liệu client. Dùng named parameter/Criteria API và validate status enum.

**Tình huống C — Điều kiện scope bị OR.** Specification kết hợp `inTenant(A).or(hasStatus(PAID))`. Vì sao nguy hiểm?

**Phân tích:** Truy vấn có thể chọn mọi đơn PAID, kể cả ngoài tenant A, do `OR` mở rộng phạm vi. Scope quyền nên kết hợp `AND` với nhóm điều kiện nghiệp vụ đã được giới hạn.

**Tình huống D — Sort string lạ.** Client gửi tên property thuộc quan hệ nội bộ cho endpoint tìm kiếm. ORM từ chối bằng exception. Đã đủ phòng vệ chưa?

**Phân tích:** Chưa. API phải định nghĩa allowlist sort, trả lỗi request có kiểm soát và giới hạn độ phức tạp; không coi lỗi runtime là chính sách kiểm soát hợp lệ.

**Tình huống E — Truy vấn đã bind nhưng trả cả entity.** Controller serialize nguyên `OrderEntity` có liên kết sang dữ liệu khách hàng nhạy cảm. Có thể kết luận an toàn vì Specification có tenant scope?

**Phân tích:** Không. Cần kiểm soát trường trả về, relation serialization và quyền theo đối tượng. Injection prevention không thay cho data exposure prevention.

**Tình huống F — AI tạo bộ lọc.** Một chatbot tạo JSON `{"field":"internalNote","operator":"contains","value":"secret"}`. Có được đưa thẳng sang Specification không?

**Phân tích:** Không. Dữ liệu mô hình sinh là nguồn không đáng tin cậy cho chính sách quyền và cấu trúc query. Cần validate theo hợp đồng field/operator/value của server, giới hạn quyền tool và phạm vi dữ liệu.

## 20. Ghi nhớ

- **Specification an toàn** nghĩa là xây điều kiện truy vấn bằng **các thành phần có cấu trúc do ứng dụng kiểm soát**, không ghép dữ liệu không tin cậy vào HQL/SQL source.
- **Field/operator** cần allowlist theo nghiệp vụ; **value** cần validation và truyền qua Criteria/binding. Dùng ORM không miễn trừ việc đánh giá SQL thực tế.
- Luôn kết hợp **scope tenant/chủ sở hữu bằng AND** với điều kiện lọc của người dùng; `OR` và joins sai có thể làm rò rỉ dữ liệu mà không cần SQL injection.
- `LIKE`, `IN`, `NULL`, khoảng thời gian, sort và pagination đều cần hợp đồng riêng; giới hạn chi phí truy vấn là một phần của phòng vệ theo lớp.
- **Authentication, authorization, quyền tối thiểu và kiểm thử tích hợp** là các cơ chế khác với chống injection, nhưng bắt buộc phối hợp.
- Dữ liệu từ admin, DB, queue hoặc AI vẫn phải giữ vai trò **dữ liệu** ở lần thực thi truy vấn kế tiếp, không tự trở thành cú pháp.
