# Criteria API: dựng truy vấn có kiểu để phòng chống injection trong ORM và HQL

Trong ứng dụng Java, truy vấn cơ sở dữ liệu thường đi qua JPA/Jakarta Persistence, Hibernate hoặc các framework dùng ORM. API tìm kiếm có thể nhận trạng thái, khoảng thời gian, tên khách hàng, thứ tự sắp xếp và phân trang. Nếu lập trình viên nối những giá trị đó thành chuỗi JPQL/HQL hay SQL, dữ liệu không tin cậy có thể bị diễn giải như cú pháp truy vấn.

**Criteria API** của Jakarta Persistence cho phép dựng truy vấn bằng những đối tượng như **CriteriaBuilder**, **CriteriaQuery**, **Root**, **Path**, **Predicate**, **Order** và **ParameterExpression**. Nhờ đó, ứng dụng có thể biểu diễn cấu trúc truy vấn bằng code và truyền giá trị thông qua **parameter binding**, đặc biệt hữu ích khi có nhiều bộ lọc tùy chọn.

Tuy nhiên, **dùng Criteria API không đồng nghĩa ứng dụng tự động an toàn**. Lập trình viên vẫn có thể cho người dùng chọn thuộc tính hoặc phép toán ngoài quyền, dựng sai điều kiện AND/OR, sử dụng API SQL/HQL thô của ORM, gọi hàm SQL tùy ý hoặc tạo truy vấn quá nặng. Phòng chống injection cần xác định chính xác dữ liệu không tin cậy được phép điều khiển phần nào của truy vấn.

Bài học thuộc chương **ORM và HQL** trong module phòng chống injection; trọng tâm là Criteria API với **Jakarta Persistence** và ví dụ Hibernate như một nhà cung cấp JPA. Các nguyên tắc tách dữ liệu khỏi cú pháp cũng liên hệ với NoSQL, LDAP, XPath, template, XSS và prompt injection, dù mỗi ngôn ngữ đích cần cơ chế phòng vệ riêng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Phân biệt **JPQL/HQL viết bằng chuỗi**, **parameterized JPQL/HQL**, **Criteria API** và **native SQL**.
- Giải thích vai trò của **CriteriaBuilder**, **CriteriaQuery**, **Root**, **Predicate**, **Path**, **ParameterExpression** và **TypedQuery**.
- Dựng điều kiện lọc tùy chọn mà không nối giá trị input vào cú pháp truy vấn.
- Thiết kế **allowlist** cho thuộc tính, toán tử, phép sắp xếp và quan hệ được phép JOIN.
- Bảo vệ điều kiện theo tenant/owner trong truy vấn động và khi cập nhật/xóa hàng loạt.
- Nhận biết giới hạn của static metamodel, query compilation, CriteriaBuilder.function(), raw HQL/SQL và các lỗi phân quyền, hiệu năng.
- Viết kiểm thử chứng minh ký tự đặc biệt được xử lý như dữ liệu, đồng thời truy vấn chỉ truy cập đúng tài nguyên được cấp quyền.

## 2. Vấn đề gốc: input bị nối vào JPQL/HQL

**JPQL** (Jakarta Persistence Query Language) là ngôn ngữ truy vấn trên entity và thuộc tính của mô hình JPA. **HQL** (Hibernate Query Language) là ngôn ngữ truy vấn của Hibernate, có nhiều tính năng tương thích và mở rộng so với JPQL.

Giả sử API nhận **email** rồi truy vấn entity:

~~~java
// KHÔNG AN TOÀN: dữ liệu bên ngoài bị nối vào chuỗi HQL/JPQL.
String hql = "select a from Account a where a.email = '" + email + "'";

List<Account> accounts = entityManager
    .createQuery(hql, Account.class)
    .getResultList();
~~~

Nếu email chứa dấu nháy hoặc cú pháp có ý nghĩa đối với HQL/JPQL, chuỗi truy vấn cuối cùng có thể thay đổi hoặc gây lỗi. ORM sẽ tiếp tục chuyển truy vấn thành SQL; ORM không thể phân biệt phần nào là dữ liệu sau khi ứng dụng đã biến nó thành một chuỗi cú pháp.

### 2.1. Cách an toàn với JPQL/HQL có tham số

~~~java
TypedQuery<Account> query = entityManager.createQuery(
    "select a from Account a where a.email = :email",
    Account.class
);
query.setParameter("email", email);

List<Account> accounts = query.getResultList();
~~~

Ở đây **:email** đại diện cho một giá trị. Chuỗi có dấu nháy hoặc ký tự đặc biệt vẫn được truyền dưới dạng dữ liệu, không được nối vào phần cú pháp truy vấn.

### 2.2. Cùng ý nghĩa bằng Criteria API

~~~java
CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<Account> cq = cb.createQuery(Account.class);
Root<Account> account = cq.from(Account.class);

ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

cq.select(account)
  .where(cb.equal(account.get("email"), emailParam));

TypedQuery<Account> query = entityManager.createQuery(cq);
query.setParameter(emailParam, email);

List<Account> accounts = query.getResultList();
~~~

**Account** là entity được ứng dụng khai báo; **email** trong **account.get("email")** là tên thuộc tính do developer chọn. Input email chỉ đi vào parameter binding.

### So sánh nhanh

| Cách làm | Cấu trúc truy vấn | Input động | Nhận xét |
| --- | --- | --- | --- |
| Nối string HQL | Chuỗi được ghép dần | Trộn chung với HQL text | Nguy cơ injection |
| JPQL/HQL có named parameters | Chuỗi truy vấn cố định | Bind qua setParameter | An toàn cho giá trị nếu dùng đúng |
| Criteria API | Cây biểu thức do code dựng | Bind bằng parameter | Tiện cho điều kiện tùy chọn |
| Native SQL có bind | SQL text cố định | Bind qua driver/ORM | Có thể an toàn; cần chú ý identifier |
| Criteria + raw SQL/HQL tự ghép | Có các đoạn cấu trúc bên ngoài | Tùy cách sử dụng | Không tự bảo đảm an toàn |

Điều tạo ra an toàn không phải từ khóa “Criteria”, mà là **dữ liệu bên ngoài không được trở thành cấu trúc truy vấn tùy ý**.

## 3. Thành phần chính của Criteria API

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **CriteriaBuilder** | Tạo biểu thức, điều kiện, phép toán, phép sắp xếp | cb.equal(...), cb.and(...), cb.desc(...) |
| **CriteriaQuery<T>** | Mô hình một truy vấn SELECT trả về kiểu T | cb.createQuery(OrderEntity.class) |
| **Root<T>** | Entity gốc được truy vấn | cq.from(OrderEntity.class) |
| **Path<T>** | Tham chiếu thuộc tính hoặc đường dẫn thuộc tính | root.get(OrderEntity_.status) |
| **Predicate** | Điều kiện boolean dùng trong WHERE/HAVING | cb.equal(...), cb.greaterThan(...) |
| **ParameterExpression<T>** | Khai báo vị trí giá trị sẽ được bind | cb.parameter(UUID.class, "tenantId") |
| **Order** | Quy định thứ tự sắp xếp | cb.desc(root.get(...)) |
| **Join<X,Y>** | Quan hệ JOIN giữa entity/association | root.join(OrderEntity_.customer) |
| **TypedQuery<T>** | Truy vấn có thể bind tham số và thực thi | em.createQuery(cq) |

Một số API có chữ **literal** hoặc **function** cũng tồn tại, nhưng cần hiểu ngữ nghĩa của chúng trước khi cho input đi vào. Ví dụ **cb.literal(value)** đại diện cho literal expression; nhà cung cấp ORM có thể render theo cách khác nhau tùy dialect, nên khi bảo vệ ranh giới dữ liệu, **ParameterExpression và setParameter** là lựa chọn rõ ràng, dễ kiểm tra.

### 3.1. Static metamodel

Trong JPA, **static metamodel** được tạo từ entity bằng annotation processor, ví dụ **OrderEntity_** có các thuộc tính kiểu **SingularAttribute**. Khi đó:

~~~java
// Dùng tên attribute kiểu chuỗi:
root.get("createdAt");

// Dùng static metamodel:
root.get(OrderEntity_.createdAt);
~~~

Cách thứ hai giúp compiler và IDE kiểm tra thuộc tính khi mô hình thay đổi. Nó còn giảm nguy cơ viết nhầm tên thuộc tính hoặc lấy tên động từ input.

Tuy nhiên, **static metamodel không tự kiểm tra quyền truy cập**. Entity có trường **internalRiskScore** không có nghĩa mọi vai trò đều được phép lọc hoặc sort theo trường đó. Danh sách thuộc tính được phép dùng trong từng API vẫn phải do ứng dụng quyết định.

## 4. Trust boundary khi dùng Criteria API

~~~mermaid
flowchart TD
  A["HTTP/JSON, form, webhook,<br/>file, saved filter"] --> B["Parse và kiểm tra kiểu,<br/>range, enum, độ sâu"]
  B --> C["Authentication/authorization<br/>tenant, owner, scope"]
  C --> D["Chọn field, operator, sort<br/>từ allowlist do code sở hữu"]
  D --> E["CriteriaBuilder / CriteriaQuery<br/>cây biểu thức có cấu trúc"]
  E --> F["ParameterExpression và<br/>TypedQuery.setParameter"]
  F --> G["JPA provider / Hibernate<br/>biên dịch truy vấn"]
  G --> H["SQL driver / database<br/>quyền tối thiểu, timeout"]
~~~

Trước khi viết một query động, cần trả lời ba câu hỏi khác nhau:

1. **Giá trị nào được phép nhập?** Chẳng hạn tên khách hàng là chuỗi tối đa 80 ký tự hoặc pageSize là số nguyên 1–100.
2. **Cấu trúc nào được phép lựa chọn?** Chẳng hạn sort chỉ có **newest**, **oldest**, **amount_high**; toán tử cho **totalCents** chỉ có **gte**, **lte**.
3. **Dữ liệu nào được phép truy cập?** Chẳng hạn người dùng chỉ xem đơn thuộc tenant đã xác thực và chỉ những cột thuộc quyền.

Criteria API hỗ trợ câu 1 và 2 nếu được dùng cẩn thận; câu 3 vẫn cần **quy tắc phân quyền độc lập**.

## 5. Ví dụ đầy đủ: tìm kiếm đơn hàng nhiều tenant

Giả sử ứng dụng có entity **OrderEntity** với các thuộc tính:

- **id** kiểu UUID;
- **tenantId** kiểu UUID;
- **status** kiểu enum **OrderStatus**;
- **customerName** kiểu String;
- **totalCents** kiểu Long;
- **createdAt** kiểu Instant.

API tìm kiếm cho nhập trạng thái tùy chọn, một phần tên khách hàng, cách sắp xếp và phân trang. **tenantId** phải đến từ danh tính đã xác thực ở server.

### 5.1. Hợp đồng tìm kiếm

| Field | Kiểu | Quy tắc |
| --- | --- | --- |
| status | OrderStatus tùy chọn | Enum hợp lệ, không nhận đoạn HQL |
| customerName | String tùy chọn | Sau trim: từ 1 đến 80 đơn vị UTF-16 nếu được cung cấp |
| sort | SortKey | NEWEST, OLDEST hoặc TOTAL_DESC |
| page | int | Từ 1 đến 100 |
| pageSize | int | Từ 1 đến 100 |
| tenantId | UUID | Từ authentication/authorization, không lấy từ body |

Ví dụ định nghĩa kiểu dữ liệu sau khi parse/validate:

~~~java
enum SortKey {
    NEWEST, OLDEST, TOTAL_DESC
}

record OrderSearch(
    OrderStatus status,
    String customerName,
    SortKey sort,
    int page,
    int pageSize
) {}
~~~

**OrderStatus**, **OrderEntity** và **OrderEntity_** là các lớp của hệ thống giả định. Đoạn code tiếp theo minh họa Jakarta Persistence 3.x và Java 17; cần điều chỉnh entity/metamodel theo ứng dụng thực tế.

### 5.2. Dựng truy vấn với parameter binding rõ ràng

~~~java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Order;
import jakarta.persistence.criteria.ParameterExpression;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;

import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Objects;
import java.util.UUID;

public final class OrderSearchRepository {

    public List<OrderEntity> search(
        EntityManager em,
        UUID authenticatedTenantId,
        OrderSearch input
    ) {
        Objects.requireNonNull(authenticatedTenantId);
        Objects.requireNonNull(input);
        Objects.requireNonNull(input.sort());

        if (input.page() < 1 || input.page() > 100
            || input.pageSize() < 1 || input.pageSize() > 100) {
            throw new IllegalArgumentException("Invalid page range");
        }

        String name = input.customerName() == null
            ? null
            : input.customerName().strip();

        if (name != null && (name.isEmpty() || name.length() > 80)) {
            throw new IllegalArgumentException("Invalid customerName");
        }

        CriteriaBuilder cb = em.getCriteriaBuilder();
        CriteriaQuery<OrderEntity> cq =
            cb.createQuery(OrderEntity.class);
        Root<OrderEntity> root = cq.from(OrderEntity.class);

        ParameterExpression<UUID> tenantParam =
            cb.parameter(UUID.class, "tenantId");
        ParameterExpression<OrderStatus> statusParam =
            cb.parameter(OrderStatus.class, "status");
        ParameterExpression<String> nameParam =
            cb.parameter(String.class, "namePattern");

        List<Predicate> predicates = new ArrayList<>();

        // Luôn áp dụng điều kiện tenant do server xác định.
        predicates.add(
            cb.equal(root.get(OrderEntity_.tenantId), tenantParam)
        );

        if (input.status() != null) {
            predicates.add(
                cb.equal(root.get(OrderEntity_.status), statusParam)
            );
        }

        if (name != null) {
            // Tìm literal text, không để % hoặc _ thành wildcard tùy ý.
            predicates.add(cb.like(
                cb.lower(root.get(OrderEntity_.customerName)),
                nameParam,
                '!'
            ));
        }

        Order primaryOrder = switch (input.sort()) {
            case NEWEST ->
                cb.desc(root.get(OrderEntity_.createdAt));
            case OLDEST ->
                cb.asc(root.get(OrderEntity_.createdAt));
            case TOTAL_DESC ->
                cb.desc(root.get(OrderEntity_.totalCents));
        };

        cq.select(root)
          .where(cb.and(predicates.toArray(Predicate[]::new)))
          .orderBy(
              primaryOrder,
              cb.asc(root.get(OrderEntity_.id))
          );

        TypedQuery<OrderEntity> query = em.createQuery(cq);
        query.setParameter(tenantParam, authenticatedTenantId);

        if (input.status() != null) {
            query.setParameter(statusParam, input.status());
        }
        if (name != null) {
            String pattern = "%" + escapeLike(name.toLowerCase(Locale.ROOT))
                + "%";
            query.setParameter(nameParam, pattern);
        }

        int offset = Math.multiplyExact(
            input.page() - 1,
            input.pageSize()
        );
        query.setFirstResult(offset);
        query.setMaxResults(input.pageSize());

        return query.getResultList();
    }

    private static String escapeLike(String value) {
        StringBuilder out = new StringBuilder();
        for (int i = 0; i < value.length(); i++) {
            char c = value.charAt(i);
            if (c == '!' || c == '%' || c == '_') {
                out.append('!');
            }
            out.append(c);
        }
        return out.toString();
    }
}
~~~

### 5.3. Đọc đúng các quyết định trong ví dụ

**ParameterExpression:** Ba tham số được khai báo riêng và bind bằng **setParameter**. Khi filter không được sử dụng thì tham số tương ứng không xuất hiện trong cây truy vấn, nên không cần bind.

**Tên thuộc tính:** Tất cả các path như **OrderEntity_.tenantId** và **OrderEntity_.createdAt** đến từ code/metamodel. Client không được tự chọn tên cột.

**Sắp xếp:** **SortKey** chỉ có ba giá trị. Câu lệnh **switch** ánh xạ enum sang một **Order** cụ thể. Không có đường truyền một chuỗi **ORDER BY** tùy ý vào ORM.

**Tenant:** Predicate tenant luôn là điều kiện bắt buộc của danh sách **predicates**. **authenticatedTenantId** phải đến từ một thành phần đã kiểm tra quyền; UUID tự nó không tạo ra quyền truy cập.

**LIKE:** **cb.like(..., nameParam, '!')** dùng ký tự escape **!** theo API Criteria. Bước escape dấu **%**, **_** và **!** nhằm giữ từ khóa thành một chuỗi literal trong LIKE. Parameter binding ngăn injection vào SQL; escaping LIKE giải quyết **ngữ nghĩa wildcard**, một vấn đề khác.

**Chuẩn hóa:** **strip()**, **toLowerCase(Locale.ROOT)** là quy tắc tìm kiếm của ví dụ. Kết quả so khớp chữ hoa/thường phụ thuộc collation và hàm lower ở database; hệ thống thực phải kiểm tra tính tương thích Unicode và lựa chọn kiểu so sánh phù hợp.

**Phân trang:** **page** và **pageSize** giới hạn rõ, phép tính **Math.multiplyExact** giúp phát hiện overflow nếu hợp đồng thay đổi. **setFirstResult** và **setMaxResults** là API truy vấn, không yêu cầu nối LIMIT/OFFSET do client cung cấp vào HQL.

**Thứ tự ổn định:** **id** được thêm làm tiêu chí phụ để tránh thứ tự không xác định giữa nhiều bản ghi cùng ngày tạo hoặc cùng tổng tiền.

**Phạm vi:** Đây là ví dụ repository. Cần thêm tầng nhận HTTP, parse request, authentication/authorization, transaction khi thích hợp, index, timeout và xử lý lỗi thống nhất.

## 6. Tại sao Criteria API không đồng nghĩa với quyền truy cập hợp lệ?

Một truy vấn sau có thể hoàn toàn an toàn về cú pháp:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaQuery<OrderEntity> cq = cb.createQuery(OrderEntity.class);
Root<OrderEntity> root = cq.from(OrderEntity.class);

cq.where(cb.equal(root.get(OrderEntity_.id), orderId));
~~~

Nhưng nếu **orderId** thuộc tenant khác và không có predicate tenant/owner, query vẫn có thể làm lộ dữ liệu. Đây là lỗi phân quyền, dù không có injection.

### 6.1. Authentication, authorization và query scope

| Kiểm soát | Câu hỏi | Cách thực hiện |
| --- | --- | --- |
| Authentication | Ai đang gọi? | Session, token, credential hợp lệ |
| Authorization | Được phép làm gì với đối tượng nào? | Role/scope, owner/tenant, trạng thái nghiệp vụ |
| Query scope | Truy vấn có giới hạn vào dữ liệu được phép? | Predicate bắt buộc, chính sách visibility |
| SQL injection prevention | Input có thể làm đổi cú pháp truy vấn? | Criteria có cấu trúc, bind parameter, allowlist |
| Data presentation | Kết quả có được hiển thị an toàn? | Output encoding theo ngữ cảnh |

**TenantId do client gửi** chỉ là dữ liệu; không dùng nó làm bằng chứng quyền. Nếu người dùng được truy cập nhiều tenant, server cần kiểm tra tenant được chọn nằm trong tập tài nguyên đã cấp quyền.

### 6.2. Cẩn trọng với AND/OR

Ví dụ logic sai:

~~~java
// Cảnh báo: OR ở ngoài cùng có thể cho nhánh pending
// vượt khỏi điều kiện tenant.
Predicate bad = cb.or(
    cb.and(
        cb.equal(root.get(OrderEntity_.tenantId), tenantParam),
        cb.equal(root.get(OrderEntity_.status), OrderStatus.PAID)
    ),
    cb.equal(root.get(OrderEntity_.status), OrderStatus.PENDING)
);
~~~

Khi muốn **cả PAID và PENDING đều thuộc đúng tenant**:

~~~java
Predicate allowedStatuses = cb.or(
    cb.equal(root.get(OrderEntity_.status), OrderStatus.PAID),
    cb.equal(root.get(OrderEntity_.status), OrderStatus.PENDING)
);

Predicate authorized = cb.and(
    cb.equal(root.get(OrderEntity_.tenantId), tenantParam),
    allowedStatuses
);
~~~

Criteria API giúp cấu trúc ngoặc điều kiện rõ ràng, nhưng developer vẫn có thể dựng **sai cây biểu thức**. Kiểm thử quyền trên các tổ hợp OR/AND là bắt buộc.

## 7. Filter và sort động: allowlist cấu trúc thay vì tên attribute tự do

Một API có thể nhận JSON:

~~~json
{
  "filters": [
    {"field": "totalCents", "operator": "gte", "value": 5000},
    {"field": "createdAt", "operator": "lt", "value": "2026-12-01T00:00:00Z"}
  ],
  "sort": "newest"
}
~~~

Nếu ứng dụng cho client gửi mọi tên attribute rồi dùng **root.get(fieldName)**, Criteria API có thể tìm thuộc tính tương ứng trong entity. Điều này thường không trực tiếp tạo SQL string injection, vì provider vẫn biết đây là path thuộc mô hình ORM; nhưng client có thể:

- Thử lọc/sort theo thuộc tính nội bộ không được công bố.
- Làm lộ thông tin qua thứ tự kết quả hoặc lỗi thuộc tính.
- Chọn biểu thức nặng hoặc liên quan JOIN không được dự tính.
- Gây lỗi runtime khi tên field sai hoặc không tương thích kiểu.
- Tạo các nhánh truy vấn vượt phạm vi nghiệp vụ nếu bộ dựng filter quá linh hoạt.

Vì vậy, **string name được ORM xử lý không có nghĩa nó được phép về nghiệp vụ**.

### 7.1. Dùng enum + ánh xạ theo kiểu

~~~java
enum FilterField {
    TOTAL_CENTS,
    CREATED_AT
}

enum CompareOp {
    GTE,
    LTE,
    LT
}

// Ví dụ dựng Predicate sau khi một schema đã kiểm tra
// tổ hợp field/operator và kiểu của value.
Predicate amountAtLeast(
    CriteriaBuilder cb,
    Root<OrderEntity> root,
    ParameterExpression<Long> valueParam
) {
    return cb.greaterThanOrEqualTo(
        root.get(OrderEntity_.totalCents),
        valueParam
    );
}
~~~

Phần dữ liệu động vẫn nằm ở **valueParam**. Nếu cần nhiều operator, dùng switch theo enum để chọn **greaterThanOrEqualTo**, **lessThan** hoặc API tương ứng. Không đưa chuỗi toán tử SQL như **">="** từ JSON vào một raw expression.

### 7.2. Schema phải kiểm tra cả tổ hợp hợp lệ

| Field | Toán tử cho phép | Kiểu giá trị | Giới hạn |
| --- | --- | --- | --- |
| TOTAL_CENTS | GTE, LTE | Long | 0 đến ngưỡng nghiệp vụ |
| CREATED_AT | GTE, LT | Instant | Format thời gian rõ, khoảng ngày giới hạn |
| STATUS | EQ, IN | OrderStatus hoặc mảng enum | Số phần tử tối đa |
| CUSTOMER_NAME | CONTAINS_LITERAL | String | Độ dài và wildcard policy |

Nếu cần một ngôn ngữ lọc nâng cao, hãy tạo **AST/cây biểu thức có kiểu**, giới hạn số node, độ sâu, tổng phần tử và nhóm AND/OR. Criteria API là bộ máy biên dịch cây đã được kiểm tra, không phải lý do để chấp nhận một ngôn ngữ filter tự do.

### 7.3. Tên field từ database cũng không tự đáng tin

Một **saved filter** được lưu bằng prepared statement có thể chứa **sortField** do user nhập. Khi worker đọc lại, phải validate theo schema/allowlist hiện hành trước khi truy cập entity metamodel. Dữ liệu lưu trước vẫn có thể gây **second-order injection** nếu được ghép vào HQL/raw SQL ở giai đoạn sau.

## 8. ParameterExpression, literal và API đặc thù ORM

### 8.1. Bind giá trị khi có thể

~~~java
ParameterExpression<String> customerParam =
    cb.parameter(String.class, "customerName");

Predicate predicate =
    cb.equal(root.get(OrderEntity_.customerName), customerParam);

cq.where(predicate);

TypedQuery<OrderEntity> query = em.createQuery(cq);
query.setParameter(customerParam, customerName);
~~~

Lợi ích của cách viết này là **ranh giới giữa biểu thức do code tạo và giá trị do người dùng gửi** được thể hiện rõ ở cả thời điểm code review và kiểm thử.

Một số biểu thức Criteria API cũng chấp nhận một **Object value** trực tiếp, và provider thường xử lý giá trị đó hợp lệ. Tuy nhiên, cách provider render literal/parameter có thể khác theo phiên bản/dialect; với input không tin cậy, bind tường minh là quy tắc dễ kiểm chứng hơn.

### 8.2. Không chuyển untrusted input thành chức năng cấu trúc

Ví dụ cần kiểm soát:

~~~java
// Tên attribute được truyền từ client, có thể truy cập ngoài phạm vi API.
Path<?> selected = root.get(requestedField);

// Tên SQL function nhận từ client cũng là lựa chọn cấu trúc.
Expression<String> dynamic = cb.function(
    requestedFunction,
    String.class,
    root.get(OrderEntity_.customerName)
);
~~~

Không mặc định các lời gọi trên sẽ dẫn tới SQL injection trực tiếp; provider có thể xác thực hoặc escape. Nhưng chúng cho client điều khiển **cấu trúc/tính năng** ngoài hợp đồng. Chỉ cho các field và function được **ánh xạ từ enum server-side**.

### 8.3. Các escape hatch của Hibernate

Hibernate và những ORM khác có thể cung cấp:

- Native SQL query;
- JPQL/HQL string query;
- Function template hoặc custom SQL function;
- Raw SQL fragments, SQL restrictions hay các extension phụ thuộc phiên bản;
- Những cơ chế custom sorting hoặc dynamic projections.

Khi dùng các API đó, developer phải review SQL/HQL text, dữ liệu được bind, identifier động và quyền. Một lớp repository có sử dụng Criteria ở phần lớn code **không tự bảo vệ một phương thức khác đang ghép raw SQL**.

Ví dụ truy vấn native có thể được tham số hóa:

~~~java
List<?> rows = em.createNativeQuery(
        "select id from orders where tenant_id = :tenantId and status = :status"
    )
    .setParameter("tenantId", authenticatedTenantId)
    .setParameter("status", validatedStatusName)
    .getResultList();
~~~

SQL text ở đây là hằng số do ứng dụng định nghĩa; giá trị được bind. Tuy nhiên, kiểu trả về, tên cột, ánh xạ kết quả và quyền vẫn cần được kiểm tra theo trường hợp sử dụng.

## 9. JOIN, projection, aggregate và phân trang

Criteria API hỗ trợ xây dựng JOIN và truy vấn có tổng hợp. Tính linh hoạt này cũng tạo ra các điểm ứng dụng phải kiểm soát phạm vi.

### 9.1. JOIN chỉ quan hệ cho phép

~~~java
Join<OrderEntity, CustomerEntity> customer =
    root.join(OrderEntity_.customer);

Predicate byRegion = cb.equal(
    customer.get(CustomerEntity_.region),
    regionParam
);
~~~

Ví dụ sử dụng relationship được khai báo trong entity và key region từ parameter. Không để client gửi một chuỗi path nhiều cấp rồi tự động nối liên tiếp mọi association trong metamodel.

Các quan hệ JOIN có thể làm thay đổi phạm vi dữ liệu và số hàng kết quả. Cần kiểm tra quyền xem thuộc tính của entity liên quan, tránh lộ dữ liệu cross-tenant, và giới hạn số JOIN hoặc chiều sâu truy vấn nếu chức năng linh hoạt.

### 9.2. Select chỉ trường được phép

Projection có thể giảm dữ liệu đọc khỏi database, nhưng nếu API nhận danh sách cột tùy ý rồi truyền vào **multiselect()**, người dùng có thể yêu cầu trường nhạy cảm. Nên định nghĩa các view/DTO cụ thể theo role hoặc use case, với mapping được code kiểm soát.

### 9.3. COUNT và phân trang

Một trang tìm kiếm thường cần query lấy danh sách cùng một query COUNT. Không tái sử dụng bừa **Root/Predicate** gắn với CriteriaQuery khác: các node Criteria có quan hệ với query/root mà chúng được xây dựng. Nên có builder được thiết kế rõ cho từng query và áp dụng cùng phạm vi authorization.

Với dữ liệu lớn, **OFFSET** sâu có thể nặng; dùng keyset/cursor pagination nếu phù hợp. Cursor từ client cũng cần kiểm tra kiểu, quyền, ngữ cảnh lọc và tính toàn vẹn nếu dùng dữ liệu đóng gói do server cấp.

### 9.4. Fetch join và pagination

Dùng **fetch join** trên quan hệ collection kèm phân trang có thể tạo kết quả không mong đợi hoặc khiến ORM xử lý phân trang trong bộ nhớ, tùy provider và phiên bản. Vấn đề này có thể tăng chi phí rất lớn dù không phải injection.

Cần kiểm thử SQL và số hàng thực, tránh cho client điều khiển fetch graph tùy ý, và dùng chiến lược truy vấn thích hợp (ví dụ phân trang ID trước rồi fetch các bản ghi cần thiết) khi lấy nhiều collection.

## 10. CriteriaUpdate và CriteriaDelete: nguy cơ side effect

Criteria API không chỉ có SELECT. **CriteriaUpdate** và **CriteriaDelete** cho phép tạo lệnh UPDATE/DELETE hàng loạt; khi thiếu điều kiện quyền, hậu quả có thể nghiêm trọng.

Ví dụ minh họa một update có điều kiện:

~~~java
CriteriaBuilder cb = em.getCriteriaBuilder();
CriteriaUpdate<OrderEntity> update =
    cb.createCriteriaUpdate(OrderEntity.class);

Root<OrderEntity> root = update.from(OrderEntity.class);

ParameterExpression<UUID> tenantParam =
    cb.parameter(UUID.class, "tenantId");
ParameterExpression<UUID> orderIdParam =
    cb.parameter(UUID.class, "orderId");

update.set(root.get(OrderEntity_.status), OrderStatus.CANCELLED);

update.where(cb.and(
    cb.equal(root.get(OrderEntity_.tenantId), tenantParam),
    cb.equal(root.get(OrderEntity_.id), orderIdParam),
    cb.equal(root.get(OrderEntity_.status), OrderStatus.PENDING)
));

int changed = em.createQuery(update)
    .setParameter(tenantParam, authenticatedTenantId)
    .setParameter(orderIdParam, validatedOrderId)
    .executeUpdate();
~~~

**Điều kiện cần kiểm tra:**

- **authenticatedTenantId** từ identity đã xác thực, còn **validatedOrderId** là giá trị được bind.
- Có điều kiện trạng thái **PENDING** để không chuyển tùy ý một đơn hàng đã kết thúc.
- Số dòng **changed** phải được đối chiếu với nghiệp vụ; với thao tác trên một đơn, thường mong đợi 0 hoặc 1.
- Thao tác phải nằm trong transaction phù hợp và phải xử lý cập nhật đồng thời.

**Cảnh báo về bulk operations:** Theo semantics của JPA, bulk update/delete có thể bỏ qua đồng bộ trạng thái với persistence context và không tự thực hiện mọi lifecycle callback, entity-level auditing hay optimistic locking như cập nhật entity managed thông thường. Khi cần kiểm tra phiên bản, audit, event hoặc quy tắc phức tạp trên từng entity, cân nhắc load entity thuộc quyền, xác minh business invariant rồi cập nhật bằng cơ chế phù hợp.

Một **CriteriaDelete** thiếu WHERE có thể xóa toàn bộ các hàng mà tài khoản DB được phép xóa. Cây Criteria hợp lệ về cú pháp không có nghĩa câu lệnh có giới hạn hợp lý.

## 11. Giới hạn tài nguyên và dữ liệu đầu vào

Một truy vấn có tham số vẫn có thể gây áp lực database khi input cho phép lọc phức tạp hoặc phạm vi quá rộng.

| Input/chức năng | Rủi ro | Kiểm soát |
| --- | --- | --- |
| pageSize | Trả quá nhiều row | Max pageSize, setMaxResults |
| page/offset | Query offset sâu | Giới hạn page, dùng cursor khi phù hợp |
| Danh sách ID | Mệnh đề IN rất lớn | Giới hạn số ID và tổng byte, chia batch nếu cần |
| Search pattern | LIKE chứa wildcard quá rộng | Escape literal hoặc định nghĩa grammar và quota |
| Bộ lọc AND/OR | AST nhiều nhánh hoặc sâu | Max node/depth, chỉ cho cấu trúc hợp lệ |
| JOIN/fetch | Nhân số row hoặc N+1 | Mẫu JOIN cố định, kiểm thử query plan |
| Date range | Quét quá nhiều lịch sử | Giới hạn khoảng ngày, index |
| CriteriaUpdate/Delete | Thay đổi quá nhiều row | Điều kiện quyền, transaction, xác nhận số hàng |
| Query timeout | Giữ tài nguyên quá lâu | Timeout phía ORM/DB, index, pool và quota |

**Input validation** và **resource limits** không thay thế **parameterization**. Một giá trị ngắn vẫn có thể phá cú pháp nếu bị nối trực tiếp vào HQL; ngược lại, một truy vấn dùng bind đúng vẫn có thể làm cạn tài nguyên nếu client được tạo cây điều kiện vô hạn.

## 12. Criteria API và những injection context khác

Criteria API giải quyết **cách xây dựng truy vấn ORM**, không phải một bộ lọc dùng chung cho mọi kiểu injection:

| Đích | Nguy cơ | Phòng vệ phù hợp |
| --- | --- | --- |
| JPQL/HQL | Nối input thành query text | Typed query + named parameters hoặc Criteria + binding |
| SQL native | Nối input thành SQL text | Prepared statement/binding và allowlist identifier |
| NoSQL | Client truyền object chứa query operator | Schema có kiểu, tạo filter từ cấu trúc server sở hữu |
| OS command | Filename/option bị nối vào shell | API không qua shell, argument array, allowlist thao tác |
| LDAP/XPath | Input thành filter/expression text | API tham số/AST nếu có, escaping theo grammar và allowlist field |
| Template | Nội dung client thành template code | Template do server sở hữu, dữ liệu bind, sandbox khi thật sự cần |
| HTML/XSS | Chuỗi DB được render như markup | Output encoding theo ngữ cảnh, sanitizer HTML nếu cần rich text |
| Prompt injection | Tài liệu/record thành chỉ thị agent | Tách dữ liệu khỏi chỉ thị, giới hạn tool và authorization server-side |

Dữ liệu lấy từ **CriteriaQuery** có thể chứa văn bản HTML, template syntax hoặc câu lệnh giả mạo dành cho LLM. Việc truy vấn an toàn **không biến nội dung kết quả thành trusted instructions**.

## 13. Kiểm thử Criteria API có ý nghĩa

### 13.1. Ma trận ca kiểm thử

| Nhóm | Trường hợp kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| Chuỗi chứa dấu nháy | Tên **O'Reilly** | Vẫn là giá trị, không phá HQL/SQL |
| Unicode | Emoji, dấu kết hợp, tiếng Việt | Lưu và tìm theo chính sách normalization/collation |
| LIKE wildcard | Input có **%**, **_**, **!** | Tìm như literal nếu API không hỗ trợ wildcard |
| Sort sai enum | **sort=internalRiskScore** | Từ chối trước khi dựng Criteria |
| Attribute lạ | Input chọn **passwordHash** hoặc tên sai | Không cho phép truy cập field ngoài hợp đồng |
| Operator sai | CreatedAt với phép toán không được hỗ trợ | Schema từ chối |
| Object thay scalar | Tên khách hàng là JSON object | Schema từ chối, không truyền vào Path expression |
| Page sai | 0, âm, rất lớn hoặc null sai quy tắc | Từ chối/đặt mặc định theo hợp đồng |
| IN quá dài | Hàng nghìn ID | Bị chặn theo quota trước query |
| Nhóm OR | Status PAID hoặc PENDING | Tenant predicate áp dụng cho cả hai nhánh |
| Cross-tenant | ID hợp lệ thuộc tenant khác | Không trả/không cập nhật dữ liệu tenant khác |
| Projection | Client yêu cầu trường nội bộ | Không tạo SELECT trên field ngoài quyền |
| Bulk UPDATE/DELETE | Chọn record ngoài tenant hoặc sai trạng thái | 0 dòng bị thay đổi; không có side effect trái phép |
| Saved filter | Tên trường/raw HQL được lưu trước | Revalidate, không chuyển thành HQL/SQL text |
| Fetch join phân trang | Query có quan hệ collection | Kiểm soát số hàng, chi phí và tính ổn định |

### 13.2. Integration test cho tenant restriction

Với hai tenant **A** và **B** trong database kiểm thử:

1. Tạo một đơn thuộc A và một đơn thuộc B, có cùng trạng thái và các field khác nhau.
2. Gọi hàm search với identity tenant A và filter có nhiều nhánh.
3. Xác nhận mọi record trả về thuộc A, kể cả khi có OR, sort, LIKE và pagination.
4. Thử cập nhật ID của đơn thuộc B bằng identity A; xác nhận 0 row thay đổi.
5. Kiểm tra bản ghi B không bị sửa và lỗi không lộ dữ liệu của tenant B.

Đây là kiểm thử **authorization và side effect**, cần thiết ngay cả khi mọi giá trị đã được bind.

### 13.3. Kiểm tra query compilation và bindings

Có thể bật SQL logging của Hibernate trong môi trường thử nghiệm hoặc dùng công cụ quan sát query để kiểm tra truy vấn sinh ra. Tuy nhiên:

- Không nên kiểm tra bảo mật chỉ bằng snapshot một câu SQL, vì SQL rendering có thể đổi theo Hibernate version/dialect.
- Cần xác nhận giá trị input được xử lý như binding, không trở thành SQL fragment do client điều khiển.
- Không bật log giá trị parameter có chứa PII/secret trong production nếu chính sách không cho phép.
- Kiểm tra truy vấn thực với database: kết quả, quyền, số row và timeout quan trọng hơn một chuỗi log có vẻ an toàn.

Unit test cũng có thể kiểm tra rằng **enum sort** không có giá trị tự do, rằng builder từ chối field lạ và rằng tenant predicate không bị bỏ khi điều kiện tùy chọn vắng mặt.

### 13.4. Property-based và fuzz

Đối với bộ lọc động, sinh input có kiểu khác nhau, danh sách rất lớn, chuỗi đặc biệt, thời gian vượt ngưỡng, nested OR/AND và tên field lạ. Những bất biến cần giữ:

- Mọi path/attribute/operator xuất hiện trong Criteria tree đều đến từ allowlist của server.
- Input động đi vào giá trị được bind, không vào HQL/SQL text tự nối.
- Tenant/owner restriction áp dụng cho toàn bộ cây predicate.
- Không sinh cây truy vấn vượt số node/depth/chi phí được công bố.
- Khi input sai hoặc thiếu quyền, không có update/delete ngoài phạm vi.

## 14. Lỗi thường gặp và cách nhận diện khi review

### “Đã dùng ORM thì không thể SQL injection”

Sai. Một ORM vẫn có query string, native SQL, raw fragments và provider extensions. Nếu ứng dụng tự nối input vào cú pháp, rủi ro vẫn tồn tại. Cần review **mỗi đường đến sink**.

### “root.get(requestedField) đã quote tên cột nên không cần allowlist”

Sai về quyền và cấu trúc nghiệp vụ. Có thể không dẫn tới SQL grammar injection trực tiếp, nhưng client có thể chọn field nhạy cảm, kích hoạt query nặng hoặc làm lộ thông tin qua ordering/filtering. Chỉ cho phép các field đã định nghĩa cho use case.

### “Chỉ cần giới hạn độ dài từ khóa”

Giới hạn độ dài tốt cho schema và tài nguyên nhưng không thay thế bind parameter. Tên chứa dấu nháy vẫn có thể hợp lệ và phải được xử lý như dữ liệu.

### “Predicate tenant ở một nhánh AND là đủ”

Nếu thêm OR sai vị trí, một nhánh có thể thoát giới hạn tenant. Phải kiểm tra **cấu trúc logic toàn bộ Predicate tree** và test cross-tenant.

### “Query trả về đúng dữ liệu trong happy path là đã an toàn”

Happy path không chứng minh quyền khi input bị thay đổi, không phát hiện raw HQL path hoặc chi phí của nested filter. Cần test boundary, error path, cross-tenant, raw query và bulk side effect.

### “Một query được parameterize thì không thể rò rỉ dữ liệu”

Parameterization giải quyết ranh giới cú pháp. Nó không xác thực user, không tự thêm điều kiện owner và không giới hạn trường được phép SELECT. Đây là các lớp kiểm soát độc lập.

### “Saved filter từ database là trusted”

Một field đã được lưu trước có thể do user/partner kiểm soát. Khi dùng lại, vẫn phải validate cấu trúc và quyền, tránh second-order injection khi một job dựng HQL/raw SQL từ record cũ.

## 15. Checklist dành cho pull request

- [ ] Dữ liệu đầu vào qua schema có kiểu, enum, range, độ dài và giới hạn số phần tử.
- [ ] Giá trị truy vấn được truyền qua ParameterExpression/setParameter hoặc cơ chế bind tương đương.
- [ ] Không nối user input vào JPQL/HQL/native SQL/raw fragment.
- [ ] Criteria root/path/function/order/join chỉ dùng lựa chọn cấu trúc do code sở hữu hoặc allowlist.
- [ ] Static metamodel được dùng khi phù hợp để hạn chế lỗi tên thuộc tính.
- [ ] Tenant/owner predicate xuất phát từ ngữ cảnh xác thực và áp dụng cho mọi nhánh.
- [ ] Các biểu thức AND/OR, NULL, IN và LIKE có ngữ nghĩa đúng với hợp đồng.
- [ ] Pagination, số JOIN, số filter, thời gian và chi phí truy vấn được giới hạn.
- [ ] CriteriaUpdate/Delete có điều kiện quyền/trạng thái, transaction và kiểm tra số dòng bị thay đổi.
- [ ] Tất cả đường dùng raw HQL/SQL hoặc provider-specific function được review riêng.
- [ ] Dữ liệu từ database/queue/saved report được kiểm tra lại trước khi dựng truy vấn.
- [ ] Test tích hợp chứng minh dữ liệu đặc biệt vẫn hợp lệ, không lộ cross-tenant và không có side effect trái phép.
- [ ] Không dùng log SQL/binding để phơi lộ dữ liệu nhạy cảm.

## 16. Câu hỏi tự đánh giá

**Câu 1.** Criteria API có loại bỏ hoàn toàn nguy cơ HQL/SQL injection không?

**Gợi ý trả lời:** Không. Criteria API giúp biểu diễn cấu trúc và dùng binding; nhưng raw query, dynamic attribute/function, custom SQL fragment và các đường ORM khác vẫn phải được kiểm soát. Quan trọng là không để input thành query syntax.

**Câu 2.** Vì sao nên dùng **ParameterExpression** và **setParameter** khi giá trị đến từ request?

**Gợi ý trả lời:** Cơ chế này thể hiện rõ giá trị động là parameter. Provider/driver xử lý dữ liệu tách khỏi SQL/HQL text, giảm nguy cơ dữ liệu bị diễn giải thành cú pháp.

**Câu 3.** API cho client gửi **sortBy=internalRiskScore**, rồi dùng **root.get(sortBy)**. Đây có chắc là SQL injection không?

**Gợi ý trả lời:** Không nhất thiết là SQL injection trực tiếp; ORM có thể xử lý field như thuộc tính đã định nghĩa. Nhưng client đang chọn cấu trúc ngoài quyền, có thể làm lộ thông tin hoặc tạo truy vấn nặng. Phải map sort enum sang tập attribute được phép.

**Câu 4.** Vì sao điều kiện **tenant=A AND status=PAID OR status=PENDING** có thể làm lộ dữ liệu?

**Gợi ý trả lời:** Do cách nhóm logic, nhánh PENDING có thể không chịu ràng buộc tenant. Cần đặt tenant làm điều kiện AND áp dụng cho toàn bộ OR group.

**Câu 5.** Một CriteriaQuery dùng **like** với giá trị đã bind. Tại sao người dùng nhập dấu **%** vẫn có thể làm kết quả rộng hơn?

**Gợi ý trả lời:** Parameterization ngăn SQL injection, nhưng **%** và **_** thuộc ngữ nghĩa wildcard của LIKE. Nếu API cần tìm literal, phải escape wildcard theo ký tự escape đã khai báo.

**Câu 6.** Vì sao **CriteriaDelete** hoặc **CriteriaUpdate** cần kiểm tra nghiêm ngặt hơn một truy vấn SELECT?

**Gợi ý trả lời:** Chúng gây side effect hàng loạt. Nếu thiếu WHERE/tenant/authorization hoặc xử lý sai trạng thái, dữ liệu có thể bị sửa/xóa trên phạm vi lớn; bulk operations còn có khác biệt với lifecycle/optimistic locking thông thường.

**Câu 7.** Query đã dùng static metamodel và ParameterExpression. Có thể bỏ kiểm tra quyền trên tenant và field không?

**Gợi ý trả lời:** Không. Type safety và binding không thay thế authorization. Client vẫn không được truy cập bản ghi/thuộc tính ngoài quyền.

**Câu 8.** Một worker đọc saved filter JSON, lấy trường **hqlWhere** rồi ghép vào HQL. Lần lưu trước dùng prepared statement. Worker đã an toàn chưa?

**Gợi ý trả lời:** Chưa. Dữ liệu lưu trước vẫn có nguồn gốc không tin cậy; khi ghép thành HQL có thể tạo second-order injection. Worker cần validate lại saved filter và tạo Predicate theo allowlist.

## Kết luận

**Criteria API là công cụ dựng truy vấn có cấu trúc, giúp tránh việc ghép dữ liệu không tin cậy thành JPQL/HQL hoặc SQL text.** Sử dụng ParameterExpression và binding rõ ràng cho giá trị, static metamodel và enum/allowlist cho thuộc tính, toán tử, JOIN và thứ tự sắp xếp; đồng thời luôn áp dụng tenant/owner authorization, giới hạn tài nguyên và kiểm tra side effect của bulk operations. Khi truy vấn rời khỏi Criteria để sang raw SQL, template, shell, HTML hoặc AI, tiếp tục bảo vệ theo ngôn ngữ và quyền của ngữ cảnh đích.
