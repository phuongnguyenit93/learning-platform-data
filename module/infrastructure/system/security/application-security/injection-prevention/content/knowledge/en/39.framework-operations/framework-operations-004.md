# ORM parameter binding: tách dữ liệu khỏi cú pháp truy vấn trong ứng dụng

## 1. ORM parameter binding là gì?

**ORM parameter binding** là cách truyền các giá trị động vào truy vấn do ORM hoặc query builder tạo ra **như dữ liệu**, thay vì ghép chúng thành chuỗi cú pháp SQL. Trong module **Injection Prevention**, đây là một biện pháp trọng tâm để ngăn **SQL injection** khi ứng dụng dùng các framework truy cập cơ sở dữ liệu: JPA/Hibernate, SQLAlchemy, Django ORM, Prisma, Sequelize, Knex, Entity Framework Core, GORM, Laravel và các thư viện tương tự.

Ví dụ nghiệp vụ: người dùng tìm một đơn hàng theo `orderId`. Câu truy vấn được phép phải giữ cấu trúc cố định:

```sql
SELECT id, status, total_cents
FROM orders
WHERE tenant_id = $1 AND id = $2;
```

`$1` và `$2` là **placeholder kiểu PostgreSQL** trong ví dụ. Giá trị `tenant_id` phải đến từ **ngữ cảnh tenant đã xác thực/ủy quyền**; `orderId` phải qua validation theo contract. Dấu nháy, dấu chấm phẩy, chuỗi SQL-like hoặc Unicode trong giá trị `orderId` không được thay đổi cấu trúc `WHERE`.

Điều nguy hiểm là làm ngược lại:

```js
// Anti-pattern: dữ liệu chưa tin cậy đi vào SQL source.
const sql = "SELECT * FROM orders WHERE id = '" +
  req.params.orderId + "'";
await db.query(sql);
```

Một ORM có thể bảo vệ tốt khi dùng **typed query APIs** nhưng vẫn lộ rủi ro nếu người lập trình sử dụng **raw SQL, dynamic JPQL/HQL fragments hoặc escape hatch nối chuỗi**.

### Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **query structure** (SQL grammar) và **bind values**.
2. Sử dụng API an toàn trong những ORM phổ biến và nhận diện các **raw-query escape hatches**.
3. Biết tại sao **tên bảng/cột, ORDER BY direction, SQL keywords hoặc operator** không thể bind như giá trị thông thường.
4. Thiết kế **allowlist mappings**, query conditions, `LIKE` pattern policy và danh sách `IN` an toàn.
5. Kết hợp parameter binding với **tenant/object authorization, least privilege, transaction isolation, logging và resource limits**.
6. Viết unit/integration/negative tests xác minh query shape không bị dữ liệu kiểm soát, kể cả khi input có dấu nháy hoặc ký tự đặc biệt.
7. Review một đoạn code dùng ORM và phân biệt **SQL injection**, lỗi semantics của filter, mass assignment và missing authorization.

## 2. ORM không tự động đồng nghĩa với “miễn nhiễm injection”

ORM giải quyết mapping object–table và cung cấp API biểu diễn điều kiện, joins, parameters, transactions. Nhiều đường API bình thường xây truy vấn với bound parameters, nhưng **không nên giả định mọi phương thức của ORM đều tự tham số hóa mọi chuỗi**.

| Mẫu code | Bảo vệ thường có | Điểm cần review |
| --- | --- | --- |
| Entity lookup bằng primary key | Query builder/driver thường bind value | ID validation, ownership/tenant |
| Fluent query builder với typed conditions | Values thường thành parameters | Raw fragments, dynamic identifiers |
| HQL/JPQL với `:name` | Bind values trong ORM query language | Ghép string vào source HQL/JPQL |
| Raw SQL với parameters | Driver bind nếu đúng API/placeholder | Sử dụng đúng overload, parameter list |
| Raw SQL string đã interpolation | Không bảo đảm bind | Untrusted text đã thành SQL source |
| Dynamic `ORDER BY`/`GROUP BY` | Values không thay identifiers | Allowlist literal mapping |
| ORM `whereRaw`/`literal`/`text` | Có thể nguy hiểm tùy cách truyền | Phân biệt SQL fragment với bound values |
| Stored procedure gọi qua ORM | Tham số ngoài có thể được bind | SQL động **bên trong procedure** |
| ORM entity update từ request body | Không nhất thiết có SQL injection | Mass assignment/field-level permission |

### Hai lớp cần tách

**SQL injection:** input kiểm soát phần cấu trúc SQL hoặc query language. **Authorization failure:** query an toàn về cú pháp vẫn đọc/sửa record không thuộc quyền người gọi. Parameter binding chỉ bảo vệ ranh giới **SQL syntax vs data**; nó không thay xác thực, phân quyền hay validation.

### Một ví dụ không có SQL injection nhưng vẫn sai

```python
# order_id được bind đúng, nhưng không có tenant/owner filter!
order = session.query(Order).filter(Order.id == order_id).one_or_none()
```

Nếu application xử lý nhiều tenants, một ID hợp lệ của tenant khác vẫn có thể được truy vấn thành công. Phải dùng **authorized tenant/user context và object-level policy**.

## 3. SQL grammar và values là hai phạm trù khác nhau

Một câu SQL gồm **keywords, identifiers, operators, expressions và literals/values**. Binding điển hình dành cho **values**, không phải cú pháp định nghĩa câu lệnh.

```sql
SELECT id, status          -- identifiers/columns do code sở hữu
FROM orders                -- table name do code sở hữu
WHERE tenant_id = $1       -- parameter value
  AND status = $2          -- parameter value
ORDER BY created_at DESC;  -- column và direction do code sở hữu
```

Ví dụ sử dụng parameter placeholder cho `ORDER BY` như sau thường **không tạo được dynamic column choice**:

```sql
-- Không dùng placeholder để chọn tên cột:
SELECT id FROM orders ORDER BY $1;
```

`$1` được coi là một **biểu thức giá trị**, không phải identifier `created_at`. Một số DB có thể chấp nhận expression nhưng nó không có ngữ nghĩa “thay thế SQL source” như mong đợi. **Không thay việc dùng allowlist bằng bind identifier giả**.

### Ranh giới cần nhớ

| Thứ được phép nhập từ người dùng | Cách đưa vào query |
| --- | --- |
| Email, title, order ID, search term | Parameter binding |
| Date range, min price, status enum value | Parameter binding sau validation |
| Sort key như `NEWEST` | Enum → literal SQL column/ordering do code sở hữu |
| Table/column selection | Server-owned allowlist, không raw client string |
| Join/aggregation/operation type | Chọn giữa các query templates được review |
| Boolean logic/operator choice | Chọn typed operator/enum trong query builder |
| Limit/page size | Validate integer/bounds, bind nếu dialect hỗ trợ |
| Raw SQL expression từ client | Không chấp nhận trong API thông thường |

## 4. Lần theo trust boundary trong một ứng dụng dùng ORM

```mermaid
flowchart TD
    A["HTTP / GraphQL / webhook / queue"] --> B["Transport parser + typed DTO"]
    B --> C["Authentication + tenant context"]
    C --> D["Object/action authorization"]
    D --> E["Repository / ORM query builder"]
    E --> F{"Query được xây thế nào?"}
    F -->|"Trusted structure + bound values"| G["Driver parameter binding"]
    F -->|"Raw string concat / unchecked identifier"| H["SQL grammar bị dữ liệu tác động"]
    G --> I["DB parse + execute theo runtime role"]
    H --> I
    I --> J["Rows / writes / side effects"]
    J --> K["Response / HTML / export"]
    E -.-> L["Query template + trace metadata"]
    I -.-> M["DB error, privilege, audit telemetry"]
    K -.-> N["Output encoding theo sink"]
```

### Mỗi tầng có một trách nhiệm

- **Transport/DTO:** field types, required/optional, nested objects, limits, enum values.
- **Authentication/authorization:** ai được gọi operation và xem/sửa đối tượng nào.
- **Query builder:** tên bảng/cột/condition/joins do code tin cậy quyết định.
- **Driver:** bind giá trị theo parameter API; không để ứng dụng tự ghép/escape.
- **Database:** quyền của service account, constraints, row policies nếu phù hợp.
- **Output:** HTML/JSON/CSV/URL encoding theo ngữ cảnh. ORM parameterization **không chống XSS**.
- **Monitoring:** event/query template IDs, errors, rows affected, không log raw user parameters bừa bãi.

## 5. Parameter binding khác “escape SQL bằng tay”

Một thói quen cũ là thay dấu nháy đơn thành hai dấu nháy rồi ghép giá trị vào SQL. Cách này dễ sai khi gặp encoding, driver settings, SQL dialect, escaping rules hoặc thao tác với non-string values. **Đừng xem một hàm `sqlEscape(text)` tự viết là biện pháp thay thế prepared parameters**.

### So sánh ba cách

```js
// 1. Không an toàn: nối value vào SQL source.
const unsafe = "SELECT id FROM users WHERE email = '" + email + "'";

// 2. Không khuyến nghị: escape thủ công rồi nối nguồn.
const notPreferred =
  "SELECT id FROM users WHERE email = '" +
  email.replaceAll("'", "''") + "'";

// 3. Hướng đúng: SQL template và values tách biệt.
const sql = "SELECT id FROM users WHERE email = $1";
const result = await pgClient.query(sql, [email]);
```

Ở cách (3), SQL grammar được xác định trước khi dữ liệu được truyền qua bind API. Với ORM, thao tác tương đương có thể là `where(User.email == email)`, `filter(email=email)` hoặc `findUnique({ where: { email } })`.

### Một lưu ý về logs

DB drivers/ORMs có thể **ghi lại SQL kèm bound values** trong debug logs hoặc công cụ tracing. “Query an toàn khỏi injection” **không tự đồng nghĩa logs an toàn khỏi tiết lộ PII**. Cần logging policy riêng.

## 6. Java/JPA: JPQL named parameters

**JPQL** là ngôn ngữ truy vấn theo entity model (không phải SQL source trực tiếp) và vẫn có thể bị injection nếu người lập trình ghép raw input vào **JPQL text**. Dùng **named parameters** giúp tách dữ liệu khỏi cấu trúc truy vấn.

### Ví dụ với EntityManager

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.TypedQuery;
import java.util.List;

public final class OrderRepository {
    private final EntityManager em;

    public OrderRepository(EntityManager em) {
        this.em = em;
    }

    public List<Order> findByStatus(
            String authorizedTenantId,
            String status) {
        TypedQuery<Order> query = em.createQuery(
            "SELECT o FROM Order o " +
            "WHERE o.tenantId = :tenantId AND o.status = :status",
            Order.class
        );
        query.setParameter("tenantId", authorizedTenantId);
        query.setParameter("status", status);
        return query.getResultList();
    }
}
```

`Order` là entity của ứng dụng. `authorizedTenantId` phải lấy từ principal/tenant policy, không phải raw JSON field do caller tự khai. Field `status` nên validate theo enum/domain contract; ngay cả khi value được bind đúng, trạng thái bất hợp lệ có thể gây business logic error.

### Anti-pattern: ghép JPQL text

```java
// Anti-pattern: input vào cấu trúc ngôn ngữ JPQL.
String hql = "SELECT o FROM Order o WHERE o.status = '" +
    rawStatus + "'";
em.createQuery(hql, Order.class).getResultList();
```

**Không gọi JPQL là an toàn chỉ vì nó không phải native SQL**. Parser JPQL/HQL cũng diễn giải cú pháp; ORM sẽ dịch thành SQL ở bước sau. Nếu input chảy vào query source, nguy cơ vẫn hiện diện.

## 7. Hibernate: native SQL và vị trí `setParameter`

Hibernate cho phép truy vấn native SQL khi cần tối ưu hoặc dùng tính năng DB-specific. Nguyên tắc bind không đổi:

```java
import org.hibernate.Session;
import java.util.List;

public List<OrderRow> loadOrders(
        Session session, String tenantId, String orderStatus) {
    return session.createNativeQuery(
            "SELECT id, status FROM orders " +
            "WHERE tenant_id = :tenant AND status = :status",
            OrderRow.class
        )
        .setParameter("tenant", tenantId)
        .setParameter("status", orderStatus)
        .getResultList();
}
```

Ở đây `OrderRow.class` chỉ là ví dụ mapping result type; **native SQL result mapping** có nhiều giới hạn và thay đổi theo Hibernate version, entity/scalar/projection mapping. Trong dự án thật, chọn API/mapping tương ứng và chạy test bằng dialect thật. **Security property** nằm ở **SQL source cố định** và `setParameter` truyền values.

### Review native queries

1. SQL string có phải literal hoặc trusted builder output?
2. Named/positional parameters được bind đúng hay có value nào đã bị concat trước đó?
3. Có raw fragments từ `ORDER BY`, `JOIN`, `GROUP BY`, `LIMIT` hay table name?
4. Query có áp tenant/resource authorization predicate không?
5. Mapping rows/projection có vô tình expose cột nhạy cảm không?
6. Native SQL có gọi stored routine với dynamic SQL bên trong không?

## 8. Spring Data JPA: repository methods và `@Query`

Spring Data JPA hỗ trợ **derived query methods** và `@Query`. Derived methods với arguments làm values thường đi qua cơ chế parameterization của JPA provider.

### Derived method

```java
import org.springframework.data.jpa.repository.JpaRepository;
import java.util.List;

public interface OrderJpaRepository
        extends JpaRepository<Order, Long> {
    List<Order> findByTenantIdAndStatus(
        String tenantId,
        String status
    );
}
```

Một cách khác, JPQL với named parameters:

```java
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

public interface OrderQueryRepository
        extends JpaRepository<Order, Long> {
    @Query("SELECT o FROM Order o " +
           "WHERE o.tenantId = :tenantId AND o.status = :status")
    List<Order> findAllowedOrders(
        @Param("tenantId") String tenantId,
        @Param("status") String status
    );
}
```

### Security review không dừng ở repository

- Caller có lấy `tenantId` từ **security principal/domain authority** không?
- `status` có được validation theo business enum?
- Repository trả full `Order` entity, trong đó có field không được expose? Response DTO có giới hạn không?
- Có method khác dùng `@Query(nativeQuery=true)` hoặc custom repository ghép SQL?
- Có dynamic `Sort`/`Pageable` từ raw user field names? **Whitelisted properties** và domain validation có được áp đúng?

### `Sort` không đồng nghĩa raw SQL

Spring Data thường validate property paths qua entity model trong nhiều API, nhưng reviewer vẫn cần policy về **người dùng được phép sort theo trường nào**. Đừng cho request chọn tùy ý nested property/derived expression chỉ vì framework có type `Sort`.

### ORM query language cũng có động lực tối ưu riêng

Một tính năng đặc biệt cần native SQL không phải lý do bỏ parameter binding. Hãy tạo **một truy vấn có source tin cậy** với bind values; chỉ khi thật sự cần identifiers động mới dùng **mapping allowlist**.

## 9. Java/JPA Criteria API: điều kiện động nhưng cấu trúc có kiểu

Với nhiều filters tùy chọn, string concatenation dễ biến thành dynamic JPQL injection. **Criteria API** biểu diễn điều kiện bằng objects và typed expressions.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.Predicate;
import jakarta.persistence.criteria.Root;
import java.util.ArrayList;
import java.util.List;

public List<Order> search(
        EntityManager em, String tenantId, String status) {
    CriteriaBuilder cb = em.getCriteriaBuilder();
    CriteriaQuery<Order> cq = cb.createQuery(Order.class);
    Root<Order> root = cq.from(Order.class);

    List<Predicate> predicates = new ArrayList<>();
    predicates.add(cb.equal(root.get("tenantId"), tenantId));
    if (status != null) {
        predicates.add(cb.equal(root.get("status"), status));
    }
    cq.select(root).where(predicates.toArray(new Predicate[0]));
    return em.createQuery(cq).getResultList();
}
```

Ở đây `root.get("tenantId")` và `root.get("status")` là **field names do code sở hữu**. Nếu đưa raw request key vào `root.get(requestField)`, người dùng có thể chọn trường không đúng domain policy; dù API không tạo SQL injection bằng string concat, đó vẫn là **dynamic property selection/authorization risk**.

### Criteria không tự chứng minh tất cả values đều được bind

JPA providers có thể chọn parameterize hoặc inline những constants theo cấu hình/chiến lược; không nên đoán SQL cuối chỉ từ API surface. Kiểm tra generated SQL trong test bằng **runtime provider/dialect**, đảm bảo **untrusted values không trở thành raw SQL grammar**, và code không dùng custom raw fragments.

## 10. Python SQLAlchemy ORM: typed expressions trước tiên

SQLAlchemy ORM cho phép xây filter theo typed column expressions thay vì nối user text thành SQL. Ví dụ cho SQLAlchemy 2.x style:

```python
from sqlalchemy import select

def find_orders(session, authorized_tenant_id: str, status: str):
    stmt = (
        select(Order)
        .where(Order.tenant_id == authorized_tenant_id)
        .where(Order.status == status)
    )
    return session.scalars(stmt).all()
```

`Order` là declarative mapped model của ứng dụng. Khi tạo SQL dialect tương ứng, SQLAlchemy quản lý **bound values** cho điều kiện so sánh này; driver thực thi với parameters. Cần validate `status` và quyền tenant riêng.

### Anti-pattern với raw text

```python
from sqlalchemy import text

# Anti-pattern: f-string đưa raw user value vào SQL source.
stmt = text(
    f"SELECT id FROM orders WHERE customer_name = '{customer_name}'"
)
session.execute(stmt)
```

Hàm `text()` **không biến một SQL string đã nối sẵn thành prepared value**. Nó cho phép raw SQL text, và muốn bind phải tạo placeholders rồi truyền values qua API phù hợp.

### Query object có thể được xây động an toàn

```python
from sqlalchemy import select

def search_orders(session, tenant_id, status=None, min_total=None):
    stmt = select(Order).where(Order.tenant_id == tenant_id)
    if status is not None:
        stmt = stmt.where(Order.status == status)
    if min_total is not None:
        stmt = stmt.where(Order.total_cents >= min_total)
    return session.scalars(stmt).all()
```

Các branches chọn **trường/loại điều kiện từ code**; giá trị biến được chuyển thành bound parameters. **Không** biến `request.query["column"]` thành raw column expression hoặc `text(userFilter)`.

## 11. SQLAlchemy Core `text()` và `bindparam()`

Khi cần raw SQL vì tính năng đặc thù, SQLAlchemy vẫn hỗ trợ bind parameters:

```python
from sqlalchemy import text

stmt = text(
    "SELECT id, status FROM orders "
    "WHERE tenant_id = :tenant_id AND id = :order_id"
)
result = connection.execute(
    stmt,
    {"tenant_id": authorized_tenant_id, "order_id": order_id},
)
rows = result.fetchall()
```

### Named binds rõ kiểu

```python
from sqlalchemy import bindparam, Integer, text

stmt = text(
    "SELECT id FROM orders "
    "WHERE tenant_id = :tenant AND total_cents >= :minimum"
).bindparams(
    bindparam("tenant"),
    bindparam("minimum", type_=Integer),
)
rows = connection.execute(
    stmt,
    {"tenant": authorized_tenant_id, "minimum": 1000},
).all()
```

Đừng lẫn SQLAlchemy `:name` bind syntax với cú pháp SQL literal ở mọi dialect; SQLAlchemy biên dịch sang placeholder tương ứng driver.

### Những chỗ cần xem kỹ

- `text(f"...{user_value}...")`, `literal_column(raw)` hoặc raw SQL fragments.
- `order_by(text(sort_fragment))` với field lựa chọn từ client.
- `session.execute(...)` nhận raw statement tạo từ string concatenation.
- Sử dụng dynamic model class/table identifier mà nguồn là external config không tin cậy.
- `bindparam(expanding=True)` cho collections và behavior khi empty list.

### Logging caution

SQLAlchemy engine logs có thể ghi parameters nếu bật logging/debug options. Production telemetry nên giữ **query template identifiers, operation, SQLSTATE, latency**, không dump `params` hoặc exception raw statement mặc định.

## 12. Django ORM: keyword lookups và cảnh báo với `raw()`/`extra()`

Django ORM thường dùng biểu thức filter như:

```python
from django.db.models import Q

def list_orders(tenant_id, search):
    return (
        Order.objects
        .filter(tenant_id=tenant_id)
        .filter(Q(customer_name__icontains=search))
        .only("id", "customer_name", "status")
    )
```

`search` được ORM dùng làm **giá trị điều kiện**, không phải SQL fragment do user ghép. Ký tự `%`/`_` và semantics `LIKE`/`icontains` sẽ phụ thuộc API cụ thể; cần test về **pattern meaning**, không chỉ SQL injection.

### Raw query đúng cách

```python
rows = Order.objects.raw(
    "SELECT * FROM orders "
    "WHERE tenant_id = %s AND status = %s",
    [authorized_tenant_id, validated_status],
)
```

Đây là **Django raw() positional params**; SQL placeholder syntax và constraints được Django database backend xử lý.

### Anti-pattern

```python
raw_sql = (
    "SELECT * FROM orders WHERE status = '" +
    request.GET["status"] + "'"
)
rows = Order.objects.raw(raw_sql)
```

Khi code dùng raw query, reviewer phải xác minh **không interpolation/concatenation trước khi bind**. Những API legacy như `extra()` có nhiều cách đưa SQL fragments; nên xem là vị trí cần review đặc biệt và ưu tiên API expression hiện đại khi có thể.

### Dynamic lookup từ request

```python
ALLOWED_FILTERS = {
    "STATUS": "status",
    "CUSTOMER": "customer_name",
}

def filter_orders(queryset, filter_key, value):
    field = ALLOWED_FILTERS.get(filter_key)
    if field is None:
        raise ValueError("INVALID_FILTER")
    return queryset.filter(**{field: value})
```

Ở đây **field selector do code map từ enum**, còn `value` là data. Cũng cần kiểm tra tenant scope và không cho phép người dùng chọn field như `is_admin`/`internal_notes` chỉ vì nó tồn tại trong model.

## 13. Node.js/Prisma: query API và raw SQL tagged templates

Prisma Client hỗ trợ query API có kiểu như `findUnique`, `findMany`, `update`. Đây là hướng ưu tiên khi thao tác với model đã định nghĩa.

```ts
async function findOrder(
  prisma: PrismaClient,
  authorizedTenantId: string,
  orderId: string,
) {
  return prisma.order.findFirst({
    where: {
      id: orderId,
      tenantId: authorizedTenantId,
    },
    select: {
      id: true,
      status: true,
      totalCents: true,
    },
  });
}
```

`PrismaClient` là type import theo project; ví dụ bỏ phần setup/import để tập trung vào ranh giới query. Input `orderId` cần validation theo schema, còn `authorizedTenantId` phải do application xác định.

### Raw SQL có parameterization và escape hatch

Prisma có các API raw query như `$queryRaw` (tagged template form) và `$queryRawUnsafe`. Cần phân biệt **template literal tag interpolation của values** với **truyền raw SQL source đã xây từ string**.

```ts
// Tagged template: value được truyền theo cơ chế parameterization.
const rows = await prisma.$queryRaw`
  SELECT id, status
  FROM orders
  WHERE tenant_id = ${authorizedTenantId}
    AND id = ${orderId}
`;
```

Ví dụ trên dùng **tagged template syntax** của JavaScript/TypeScript. Những expressions là **values**; không dùng interpolation để chọn SQL keywords/tên cột. Cú pháp/khả năng bind theo driver và Prisma version cần kiểm chứng trong project thực tế.

### Anti-pattern

```ts
const sql = "SELECT id FROM orders WHERE id = '" + orderId + "'";
const rows = await prisma.$queryRawUnsafe(sql);
```

`$queryRawUnsafe` có thể hỗ trợ cơ chế parameters ở một số cách dùng, nhưng **raw SQL string đã chứa input** là nguy hiểm. Không kết luận tên API “unsafe” nghĩa mọi lời gọi đều bị exploit; reviewer cần kiểm tra **source của query string và cách truyền parameters**.

### Chú ý `Prisma.raw` và dynamic SQL fragments

Khi dùng helper tạo raw SQL fragment, chỉ cho phép những **fragments do code sở hữu**. Đừng chèn `Prisma.raw(rawUserText)` vào một query và kỳ vọng dữ liệu vẫn được bind. Với `ORDER BY`, chọn giữa **trusted predefined fragments hoặc API sort có validation**, không dùng string raw từ client.

## 14. Sequelize: ORM `where` khác `literal`/raw query

Sequelize có query APIs nhận values tách khỏi SQL source:

```js
const orders = await Order.findAll({
  where: {
    tenantId: authorizedTenantId,
    status: validatedStatus,
  },
  attributes: ["id", "status"],
});
```

### Raw query với bind values

```js
const rows = await sequelize.query(
  "SELECT id, status FROM orders " +
  "WHERE tenant_id = $tenant AND status = $status",
  {
    bind: {
      tenant: authorizedTenantId,
      status: validatedStatus,
    },
    type: QueryTypes.SELECT,
  },
);
```

`sequelize.query` có các cơ chế truyền parameters như **bind parameters** và **replacements**, với khác biệt giữa versions/dialects. Khi dùng replacements, thư viện có thể escape và **chèn giá trị vào SQL text trước khi gửi** thay vì server-side binds; không đánh đồng tất cả với native prepared statement. Hãy chọn cách dùng được tài liệu của phiên bản triển khai bảo đảm, và kiểm thử generated queries/DB behavior.

### Cần review

- `sequelize.literal(...)` với raw user content.
- Dynamic `order`/`group` expressions từ request.
- Raw SQL passed vào `sequelize.query` đã được ghép string.
- Model `update(req.body)` có thể gây **mass assignment** ngay cả khi ORM parameterizes values.
- Fields `tenantId`/`role`/`approved` có được server-side authorization và explicit mapping không?

### Query không thể an toàn chỉ nhờ “escape”

Một field name/order operator là **structural choice**; phải validate business key và map sang literal/query-builder expression do code sở hữu, không dùng `escape(value)` để tạo SQL identifier.

## 15. Knex: query builder và raw bindings

Knex hỗ trợ fluent builder và raw queries với placeholders. Ví dụ:

```js
async function searchOrders(knex, tenantId, status) {
  return knex("orders")
    .select("id", "status")
    .where("tenant_id", tenantId)
    .andWhere("status", status);
}
```

Ở fluent API trên, `tenantId` và `status` là **values**; tên bảng/cột là literal do code sở hữu.

### Raw bindings khác identifier bindings

Trong Knex, `?` thường biểu diễn **value binding**, còn `??` là cơ chế **identifier binding/quoting**:

```js
const query = knex.raw(
  "SELECT ?? FROM ?? WHERE ?? = ?",
  ["id", "orders", "tenant_id", authorizedTenantId],
);
```

**Cảnh báo:** `??` có thể giúp quote identifier đúng cách, nhưng **không cấp quyền cho user chọn arbitrary table/column**. Nếu `columnName` đến từ request, vẫn cần allowlist; identifier quoting không thay field-level authorization hoặc ngữ nghĩa nghiệp vụ.

### Dynamic sort với allowlist

```js
const SORT_COLUMN = Object.freeze({
  NEWEST: "created_at",
  AMOUNT: "amount_cents",
});

function orderByAllowed(query, key, direction) {
  if (!Object.hasOwn(SORT_COLUMN, key) ||
      !["asc", "desc"].includes(direction)) {
    throw new Error("INVALID_SORT");
  }
  return query.orderBy(SORT_COLUMN[key], direction);
}
```

Một số query builder API có thể quote field names tự động, nhưng **security domain policy** vẫn phải quyết định field nào caller được phép dùng.

## 16. .NET/Entity Framework Core: LINQ và raw SQL APIs

Entity Framework Core thường dịch **LINQ expressions** thành SQL và dùng parameterization thích hợp cho values:

```csharp
public async Task<OrderSummary?> FindAsync(
    AppDbContext db,
    string authorizedTenantId,
    long orderId,
    CancellationToken cancellationToken)
{
    return await db.Orders
        .Where(o => o.TenantId == authorizedTenantId && o.Id == orderId)
        .Select(o => new OrderSummary(o.Id, o.Status))
        .SingleOrDefaultAsync(cancellationToken);
}
```

### Raw SQL: phân biệt API parameterized với raw fragments

EF Core hỗ trợ các API `FromSql`/`FromSqlInterpolated`/`FromSqlRaw` tùy phiên bản. Khi dùng interpolated API, provider có thể tạo parameters từ **interpolated values**. Ví dụ:

```csharp
var tenantId = authorizedTenantId;
var status = validatedStatus;
var result = await db.Orders
    .FromSqlInterpolated(
        $"SELECT * FROM orders WHERE tenant_id = {tenantId} AND status = {status}")
    .ToListAsync();
```

Đừng nối chuỗi hoặc gọi `ToString()` trên interpolated query trước khi đưa vào API, vì có thể đánh mất **interpolation metadata** và biến value thành raw SQL source. Chọn overload parameterized tương thích **EF Core version/provider**.

`FromSqlRaw` có thể được dùng an toàn **nếu SQL source là constant/trusted** và parameters truyền bằng đúng API. Nhưng:

```csharp
// Anti-pattern: SQL source đã bị raw user value điều khiển.
var sql = "SELECT * FROM orders WHERE status = '" + rawStatus + "'";
var orders = await db.Orders.FromSqlRaw(sql).ToListAsync();
```

...thì đã sai trước khi gọi EF. Reviewer phải kiểm tra **overload, interpolated vs raw string và nơi SQL được xây**.

### Dynamic sort trong LINQ

Chọn giữa các **typed lambda expressions** thay vì truyền raw property SQL text:

```csharp
var sorted = sortKey switch
{
    "NEWEST" => query.OrderByDescending(o => o.CreatedAt),
    "AMOUNT" => query.OrderBy(o => o.TotalCents),
    _ => throw new ArgumentException("INVALID_SORT")
};
```

LINQ expression vẫn cần **query scope** theo tenant/object. `EF.CompileQuery`, caching và generated SQL không thay authorization.

## 17. Go/GORM: conditions parameter và raw-clause risks

GORM hỗ trợ các mẫu tham số thường gặp:

```go
type Order struct {
    ID       string
    TenantID string
    Status   string
}

func FindOrders(db *gorm.DB, tenantID, status string) ([]Order, error) {
    var orders []Order
    err := db.
        Where("tenant_id = ? AND status = ?", tenantID, status).
        Find(&orders).Error
    return orders, err
}
```

Các `?` trong SQL condition ở trên là **value placeholders** do GORM/driver xử lý. Sự an toàn phụ thuộc việc query source được viết bởi code và runtime DB role/authorization chính xác.

### Anti-pattern với raw Order

```go
// Không làm khi sortKey là untrusted string.
db.Order(sortKey).Find(&orders)
```

API `Order` liên quan **SQL ordering structure**. Đừng truyền raw request text vào cấu trúc này. Dùng enum/allowlist mapping sang clauses do code sở hữu.

### Query conditions từ chuỗi

```go
// Anti-pattern: string concatenation trước Where.
db.Where("customer_name = '" + customerName + "'").Find(&orders)
```

GORM còn có `Raw`/`Exec` và nhiều query-builder helpers; kiểm tra **từng chỗ source text được tạo** thay vì suy “đã dùng ORM thì không có SQLi”. Với multi-tenant, `tenantID` phải đến từ trusted context, không chỉ field trong request body.

## 18. PHP/Laravel Eloquent: query builder bindings và raw expressions

Eloquent/Query Builder thường bind values trong các điều kiện:

```php
<?php

$orders = DB::table('orders')
    ->where('tenant_id', $authorizedTenantId)
    ->where('status', $validatedStatus)
    ->select(['id', 'status'])
    ->get();
```

### Raw query với placeholders

```php
<?php

$rows = DB::select(
    'SELECT id, status FROM orders WHERE tenant_id = ? AND status = ?',
    [$authorizedTenantId, $validatedStatus]
);
```

### Escape hatches cần review

- `DB::raw(...)` và raw select/order/where/having fragments.
- Dynamic `orderBy($column)` từ client: ngay cả khi builder quote identifier, **không cho user chọn bất kỳ column**.
- `whereRaw($rawString)` với raw string ghép input thay vì đúng placeholders/bindings.
- Eloquent `Model::update($request->all())` có thể gây **mass assignment**; `$fillable`/`$guarded` và explicit DTO/authorization vẫn cần đánh giá.
- Raw SQL trong report builders, database migrations và jobs chạy bằng account có quyền rộng.

### Hạn chế của code ví dụ

Laravel versions có khác biệt API/binding internals. Điều bền vững ở đây là **query structure do code sở hữu, value binding, allowlist structural choices và object authorization**.

## 19. Bảng so sánh ORM parameter APIs và “escape hatches”

Để review nhanh, hãy tách **API xây cấu trúc** khỏi **API truyền value** và các **raw-source APIs**. Bảng dưới chỉ nêu dạng sử dụng điển hình, không thay tài liệu theo phiên bản/framework.

| Framework | Ví dụ bind values | Vùng phải review kỹ |
| --- | --- | --- |
| JPA/Hibernate | `:name` + `setParameter` | HQL/JPQL string concat, native query fragments |
| Spring Data JPA | Derived methods, `@Query` với params | Native query, dynamic sorts, SpEL/raw fragments |
| SQLAlchemy | `Column == value`, `text(...:name)` + params | `text(f"...")`, `literal_column`, raw `order_by` |
| Django | `filter(field=value)`, `raw(sql, params)` | `raw()` string concat, `extra()`, dynamic lookups |
| Prisma | Typed `findMany`, tagged `$queryRaw` | `$queryRawUnsafe` với prebuilt SQL, `Prisma.raw` |
| Sequelize | `where` object, `sequelize.query` bind | `literal`, raw order/group, raw query concat |
| Knex | `where(column, value)`, `raw("... ?", [value])` | `raw` fragments, arbitrary identifiers |
| EF Core | LINQ, interpolated raw SQL APIs | `FromSqlRaw` với string concat, dynamic source |
| GORM | `Where("col = ?", value)` | `Order(raw)`, `Raw`/`Exec` concat |
| Laravel | Query Builder `where`, parameterized `DB::select` | `DB::raw`, `whereRaw`, arbitrary orderBy columns |

### Phân biệt “an toàn do API” và “an toàn do cách dùng”

Một API raw query có thể được sử dụng đúng với placeholders và bind variables. Một API ORM “cao cấp” có thể bị dùng sai nếu lập trình viên truyền **raw expressions, dynamic identifiers hoặc JSON objects quá rộng**. Reviewer không nên chỉ đánh dấu tất cả raw SQL là lỗi hoặc tất cả ORM calls là an toàn.

### Kết luận cần xem generated SQL và call path

Khi ORM upgrade, dialect/driver thay đổi hoặc generated query phức tạp, hãy kiểm tra **SQL structure thực tế** trong integration test, không phỏng đoán chỉ từ tên method. Đặc biệt chú ý những API nhận cả **literal SQL fragment** lẫn **value** trong những overloads khác nhau.

## 20. Dynamic `ORDER BY`, `GROUP BY` và SQL identifiers

Giả sử API hỗ trợ:

```json
{"sortKey":"NEWEST","direction":"DESC"}
```

Không đưa `sortKey` vào một SQL fragment do user chọn. Chọn **business enum** rồi map sang tên cột/biểu thức do code sở hữu:

```python
from sqlalchemy import select

SORT_COLUMNS = {
    "NEWEST": Order.created_at,
    "AMOUNT": Order.total_cents,
}

def list_orders(session, authorized_tenant_id, sort_key, direction):
    if sort_key not in SORT_COLUMNS:
        raise ValueError("INVALID_SORT_KEY")
    if direction not in {"ASC", "DESC"}:
        raise ValueError("INVALID_SORT_DIRECTION")

    column = SORT_COLUMNS[sort_key]
    order_expression = (
        column.desc() if direction == "DESC" else column.asc()
    )
    stmt = (
        select(Order.id, Order.status)
        .where(Order.tenant_id == authorized_tenant_id)
        .order_by(order_expression)
    )
    return session.execute(stmt).all()
```

### Vì sao phải dùng mapping rõ?

- Query builder có thể quote identifier nhưng **không quyết định field có được expose**.
- Một property path hợp lệ về kỹ thuật có thể trỏ tới **PII, secret, deleted/archived flags hoặc role**.
- Một query raw fragment như `created_at DESC NULLS LAST` không phải “value” có thể bind thông thường.
- Chỉ có một tập structural choices được review, dễ kiểm thử và thay đổi version.

### Dùng expression API cho group/join

Nếu báo cáo cần group theo `DAY`/`MONTH`, hãy map enum sang **trusted group expressions**, không nhận `groupBySql` từ HTTP. Với joins, map các report types sang pre-reviewed query templates hoặc typed ORM relationships. Không “cho phép bất kỳ cột nào nếu schema có cột ấy”.

## 21. Giới hạn `LIMIT`/`OFFSET`, pagination và resource abuse

Pagination values là dữ liệu kiểu số, nhưng mỗi DB dialect/provider có khác biệt trong SQL syntax và parameter support cho `LIMIT`/`OFFSET`. ORM query builder thường có APIs như `limit`, `offset`, `setMaxResults`.

```python
def parse_page(raw_page, raw_size):
    if type(raw_page) is not int or type(raw_size) is not int:
        raise ValueError("INVALID_PAGE")
    if raw_page < 0 or not 1 <= raw_size <= 100:
        raise ValueError("INVALID_PAGE")
    return raw_page, raw_size

page, size = parse_page(page_number, page_size)
stmt = base_stmt.limit(size).offset(page * size)
```

### Binding không thay resource limits

Một `LIMIT 1000000000` hoàn toàn có thể là bound integer và không có SQL injection, nhưng vẫn gây áp lực **CPU/memory/network**. Cần:

- Page size cap, max offset hoặc keyset pagination khi phù hợp.
- Query timeout, connection pool quotas và row/byte limits.
- Stable ordering để tránh duplicate/missing rows giữa các pages.
- Tenant filter và object authorization trước fetch.
- Giới hạn độ phức tạp filter/joins cho report APIs.

### Cẩn trọng overflow/precision

Các input `page`/`size` cần kiểm tra integer bounds và phép nhân `page*size`. JavaScript Number có giới hạn safe integer; các runtime có kiểu số khác nhau. Không “chữa” integer issues bằng cách nối raw `LIMIT` text từ request.

## 22. `LIKE`, `ILIKE` và wildcard semantics: không phải SQLi nhưng có thể sai nghiệp vụ

Prepared statements giữ pattern trong data position, nhưng với SQL `LIKE`, các ký tự `%` và `_` có thể có **ý nghĩa wildcard** theo SQL dialect.

```sql
SELECT id
FROM customers
WHERE name LIKE $1;
```

Ngay cả khi `$1` được bind, chuỗi `%` có thể match nhiều rows. Đây **không phải SQL injection** (cấu trúc SQL không đổi), nhưng có thể là **query semantics abuse** nếu sản phẩm kỳ vọng tìm substring literal.

### Chọn hợp đồng rõ

**Cho phép wildcard search:** nếu đó là tính năng có chủ đích, giới hạn operator/rows/complexity và kiểm tra quyền dữ liệu.

**Literal substring search:** escape các ký tự wildcard của **LIKE pattern language** theo DB dialect, rồi tạo pattern dưới dạng bound value. Ví dụ PostgreSQL dùng `ESCAPE`:

```python
def escape_like_literal(value: str) -> str:
    # Policy minh họa dùng '!' làm LIKE escape char.
    return (value
        .replace("!", "!!")
        .replace("%", "!%")
        .replace("_", "!_"))

def contains_literal(session, name: str):
    pattern = "%" + escape_like_literal(name) + "%"
    stmt = text(
        "SELECT id FROM customers "
        "WHERE name LIKE :pattern ESCAPE '!'"
    )
    return session.execute(stmt, {"pattern": pattern}).all()
```

**Cảnh báo:** escaped pattern syntax/collation/behavior phải test với **dialect thực**. Đây là escaping cho **LIKE grammar bên trong một bind value**, không thay SQL parameterization và không áp dụng như generic SQL string escaping.

### ORM helper có thể đã xử lý escaping

Một số APIs như `contains`/`icontains` có chính sách escaped/wildcard riêng. Đọc docs của **framework/version đang dùng** và test wildcard values; không tự double-escape rồi làm sai kết quả.

## 23. `IN` lists, empty arrays và collections

Một API nhận danh sách IDs không nên ghép chuỗi `'id1','id2'` thủ công thành SQL:

```python
# Anti-pattern:
sql = "SELECT id FROM orders WHERE id IN (" + joined_ids + ")"
```

### SQLAlchemy typed `in_`

```python
from sqlalchemy import select

def find_orders_by_ids(session, tenant_id, ids: list[str]):
    if len(ids) > 100:
        raise ValueError("TOO_MANY_IDS")
    if not ids:
        return []

    stmt = (
        select(Order)
        .where(Order.tenant_id == tenant_id)
        .where(Order.id.in_(ids))
    )
    return session.scalars(stmt).all()
```

ORM có thể triển khai `IN` bằng nhiều placeholders, expanding parameters, array binds hoặc dialect-specific constructs. **Không giả định một placeholder `?` luôn nhận cả list** trong mọi driver/API.

### Các tình huống cần test

| Input | Expected |
| --- | --- |
| Empty list | Trả [] hoặc query false condition theo contract, không tạo `IN ()` lỗi |
| 1 phần tử | Query đúng, giá trị được bind |
| N phần tử | Không raw string concat, không vượt max parameter count |
| Duplicates | Kết quả theo semantics, không update trùng ngoài ý định |
| Invalid ID type | Reject trước DB |
| Cross-tenant IDs | Không trả rows của tenant khác |
| List quá dài | Size cap/batch strategy, không DoS |
| Null/None | Policy rõ; SQL `NULL` logic không giống equality thường |

### JPQL/HQL `IN :ids`

JPA providers hỗ trợ bind collections trong nhiều trường hợp, nhưng handling list rỗng/null và SQL expansion **phụ thuộc provider/dialect**. Hãy xử lý empty list có chủ đích và chạy regression tests thay vì dựa một behavior bất định.

## 24. JSON/array operators, full-text search và vendor-specific expressions

Các DB hiện đại có query languages/SQL extensions xử lý **JSON, arrays, full-text search, geospatial queries và regular expressions**. ORM có thể cung cấp typed APIs cho phần lớn operations, nhưng những tính năng đặc thù đôi khi dẫn tới raw SQL fragments.

### JSON path và cấu trúc động

Giả sử client muốn lọc order metadata theo một vài trường:

```json
{"field":"CHANNEL","value":"WEB"}
```

Không để client gửi arbitrary JSON path/SQL expression:

```text
request.field = SQL/JSON path/source fragment
     → concatenate into SQL expression
     → DB parses untrusted syntax
```

Thay bằng **business enum → trusted expression**, value được bind:

```python
JSON_FIELD = {
    "CHANNEL": "channel",
    "SOURCE": "source",
}

def build_json_filter(query, requested_field, value):
    key = JSON_FIELD.get(requested_field)
    if key is None:
        raise ValueError("FIELD_NOT_ALLOWED")
    # Đây là SQLAlchemy JSON expression API minh họa;
    # dialect/version cụ thể có thể cần phép chuyển kiểu khác.
    return query.where(Order.meta_data[key].as_string() == value)
```

`Order.meta_data` là một ORM JSON column minh họa, API `as_string` phụ thuộc dialect/type implementation. Điều cốt lõi: **key selection từ allowlist**, còn `value` giữ vai trò data.

### Full-text search

Search terms có thể chứa từ khóa/operator của **full-text query grammar** (khác SQL grammar). Parameter binding SQL ngăn SQLi, nhưng nếu service đưa user text vào **full-text expression parser** theo ngôn ngữ query mạnh, vẫn cần query-language policy hoặc API plain-text search phù hợp. Ví dụ PostgreSQL `plainto_tsquery`/`websearch_to_tsquery` có semantics khác `to_tsquery`; chọn theo UX, giới hạn query resources và test.

### Regex operators

Một pattern là **data ở SQL level** nhưng có thể là **cú pháp regex** ở DB function/operator. Nếu user được định nghĩa regex, cần timeouts, length caps, parser/mode policy và ReDoS tests. SQL parameter binding không tự giới hạn **sub-language interpreter** bên trong bound value.

### Geospatial và date expressions

Đối với CRS/SRID, distance functions, JSON paths hoặc date units, dùng enum/typed constructors nơi có thể. Một parameter có thể là value hợp lệ nhưng gây tính toán quá đắt; cần domain validation và resource budgets.

## 25. Stored procedures và functions: bind ở bên ngoài chưa đủ

ORM có thể gọi stored procedure an toàn bằng bound parameters:

```sql
CALL generate_report($1, $2);
```

Tuy nhiên bên trong procedure có thể có **dynamic SQL**:

```text
App bound parameter
    → stored procedure receives value
    → procedure concatenates value into SQL source
    → DB parses newly generated SQL
```

Đây là **second-stage injection sink**. Test application repository không đủ nếu procedure tự diễn giải input như identifier/query fragment.

### PostgreSQL PL/pgSQL: dynamic SQL có chính sách

```sql
-- Pseudocode minh họa, cần đặt trong function/procedure phù hợp.
-- tbl lấy từ allowlist các bảng được phép.
-- Dùng quote identifier đúng context và bind value vào EXECUTE.
EXECUTE format('SELECT count(*) FROM %I WHERE status = $1', tbl)
INTO result
USING validated_status;
```

`%I` quote identifier theo PostgreSQL grammar nhưng **không cấp quyền arbitrary table access**. `tbl` phải đến từ allowlist tin cậy, stored routine cần **least privilege**, và nếu dùng `SECURITY DEFINER` phải xử lý search path và quyền execute cẩn thận.

### Những điều cần kiểm thử

1. Input text không đổi SQL source bên trong routine.
2. Dynamic table/column choices nằm trong tập cho phép.
3. Stored procedure được gọi bằng **runtime DB role**, không dùng owner/superuser chỉ để test pass.
4. Routines không thể truy cập schema/tables ngoài domain.
5. Transaction/errors và side effects đúng contract.
6. DB logs hoặc instrumentation có coverage nested SQL phù hợp.

## 26. Multi-tenant authorization: bind đúng nhưng tenant sai vẫn gây lộ dữ liệu

Trong hệ thống multi-tenant, ví dụ:

```python
# Query bind đúng, nhưng tenant_id lấy từ user input!
stmt = select(Order).where(Order.tenant_id == request_json["tenantId"])
```

không phải SQL injection, nhưng có thể là **broken object-level authorization** nếu user được quyền chọn tenant khác.

### Pattern đúng

```python
def find_authorized_order(session, principal, order_id):
    if principal is None or principal.tenant_id is None:
        raise PermissionError("AUTH_REQUIRED")

    stmt = (
        select(Order)
        .where(Order.id == order_id)
        .where(Order.tenant_id == principal.tenant_id)
    )
    return session.scalars(stmt).one_or_none()
```

`principal` phải được authentication middleware xác minh, không copy từ `X-Tenant-ID` do client tự gửi. Một query đã lọc đúng tenant cũng cần **action-level authorization**: user có thể xem nhưng không được thay payment status.

### Row-Level Security (RLS) là defense in depth

DB RLS có thể hỗ trợ tenant isolation nếu được cấu hình đúng. Nhưng:

- Application DB role không được có quyền **bypass RLS** ngoài chính sách.
- Session/transaction tenant context phải được set từ **trusted identity**.
- Connection pooling không được làm **rò context giữa tenants**.
- Stored routines/views/definer rights và table ownership có thể ảnh hưởng behavior.
- RLS không thay HTTP authorization cho action hoặc field-level controls.

**Cần integration tests chạy qua connection pool thực**, với hai tenants A/B có records tồn tại. Một DB query parameterized hoàn toàn vẫn có thể sai về quyền khi RLS context hoặc business filter bị bỏ sót.

## 27. Mass assignment và ORM writes: field binding khác quyền cập nhật

Một endpoint sửa hồ sơ có thể dùng ORM `update` và parameterization an toàn nhưng vẫn cho user đổi `role`, `isVerified`, `tenantId` hoặc `accountBalance` nếu raw body được map thẳng vào entity.

### Anti-pattern

```js
// Kỹ thuật SQL có thể an toàn, business permissions lại không.
await User.update(req.body, {
  where: { id: authenticatedUserId },
});
```

### Explicit write DTO/mapping

```js
function parseProfilePatch(raw) {
  if (!raw || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("INVALID_BODY");
  }
  const keys = Object.keys(raw);
  if (keys.length !== 1 || keys[0] !== "displayName") {
    throw new Error("FIELD_NOT_ALLOWED");
  }
  if (typeof raw.displayName !== "string" ||
      raw.displayName.length < 1 ||
      raw.displayName.length > 80) {
    throw new Error("INVALID_DISPLAY_NAME");
  }
  return { displayName: raw.displayName };
}

const patch = parseProfilePatch(req.body);
await User.update(patch, {
  where: {
    id: authenticatedUserId,
    tenantId: authenticatedTenantId,
  },
});
```

Các identifiers phải đến từ trusted principal context. **Không suy rằng một `where` đúng tenant tự cấp quyền sửa mọi field**: mỗi operation cần field/action authorization.

### Tests phải đo DB state

Một response không chứa `role` không có nghĩa role trong DB không bị sửa. Negative test nên tạo fixtures cho tenant A/B, gửi unknown privileged fields, assert **zero unauthorized mutation**, không chỉ HTTP status.

## 28. Prepared statements, transaction, retries và DB privileges

Parameter binding là một **control ở query-construction boundary**. Hệ thống vẫn cần vận hành đúng khi có transaction và lỗi hạ tầng.

### Transactions

Một transaction có thể gồm **nhiều ORM queries**. Nếu validation/authorization thất bại sau statement đầu, không được để privileged partial writes commit. Kiểm tra rollback và isolation semantics theo ORM/DB.

### Retries

Không tự retry mọi `syntax_error` hoặc `invalid parameter` vô hạn; chúng thường không biến mất khi lặp lại cùng input. Với transient connection/deadlock errors, retries cần **bounded backoff, idempotency và transaction-aware policy**.

### Connection pools

- Role/tenant context không được rò giữa connections/requests.
- Query timeout và statement limits cần có.
- Không dùng migration/admin credentials cho API runtime.
- Query logging trên pool/ORM debug có thể lộ bound values.
- Kiểm tra transaction-scoped session context nếu dựa vào RLS.

### Least privilege

Nếu ORM query builder vô tình tạo `DELETE`/DDL từ untrusted path, DB role giới hạn quyền có thể giảm tác động. Nhưng least privilege không bù cho việc application cho phép đọc sai dữ liệu vẫn thuộc quyền rộng của role; cần **object-level authorization** và query shape validation.

### Prepared statement caching

Cache prepared statements/query plans có thể cải thiện performance, nhưng **không tự làm an toàn một raw SQL string đã bị ghép input trước khi cache**. Security nằm ở ranh giới source/value, không phải việc statement được cache bao nhiêu lần.

## 29. Unicode/canonicalization: identity và query semantics không được lệch

Một value được bind không đổi SQL syntax, nhưng **so sánh, collation và normalization** có thể ảnh hưởng lookup đúng object hay không:

```text
User sees "é"
  → service A checks permission on raw identifier
  → service B performs NFC/NFKC/casefold
  → DB collation finds a different record
```

Kết quả có thể là **identity confusion** mà không có SQL injection. Cần:

1. Field contract quyết định Unicode normalization/case semantics.
2. Validation, authorization, cache key và DB lookup dùng **cùng canonical identity**.
3. User display names không được dùng làm account authority thay stable IDs.
4. DB collation/unique indexes và ORM equality behavior được test với data fixtures.
5. Tránh double URL-decoding hoặc compatibility normalization **sau authz**.

### SQL injection tests với Unicode

Một title như `O'Reilly`, `Nguyễn`, `e + U+0301` hoặc emoji cần giữ vai trò **bound data**. Cấm dấu nháy hay Unicode không phải giải pháp; kiểm tra **SQL source không đổi, truy vấn đúng quyền và input được round-trip đúng contract**.

### Data validation là riêng

Nếu field là opaque ASCII order ID, reject Unicode ngoài grammar có thể đúng. Nếu field là customer note, Unicode đa ngôn ngữ hợp lệ cần được bảo toàn. Cùng một ký tự có thể **hợp lệ ở field này, sai ở field khác**.

## 30. ORM logging, query tracing và dữ liệu nhạy cảm

Để debug SQL injection, teams thường bật SQL logging. Nhưng raw query logs có thể chứa **emails, tokens, names, identifiers, full-text search terms, payment metadata và những bí mật khác**. Parameterization không đảm bảo logger không lưu values.

### Telemetry khuyến nghị

```json
{
  "eventType": "db.query.failed",
  "service": "order-api",
  "operation": "orders.search",
  "queryTemplateId": "orders.search.v3",
  "dbSystem": "postgresql",
  "dbRoleGroup": "runtime_read",
  "sqlState": "42601",
  "errorGroup": "sql_syntax",
  "requestId": "req_f22c",
  "traceId": "tr_093a",
  "durationMs": 14
}
```

**Không mặc định log:** `rawSql`, `bindParameters`, `request.body`, database DSN, access tokens, session cookies hoặc raw exception messages có thể chứa values.

### Những trường có thể tạo cardinality explosion

Query template ID nên là **literal/enum do code sở hữu**, không hash của raw SQL chứa user values. Metric labels nên bounded, ví dụ `service`, `operation`, `errorGroup` và một số query IDs đã đăng ký. `requestId`/`traceId` thuộc logs/traces, **không làm labels cho time-series metrics**.

### SQLSTATE/error numbers không tự chứng minh injection

PostgreSQL `42601` là syntax error; MySQL error `1064` hay SQL Server error `102` có thể đại diện lỗi cú pháp theo vendor. Một SQLi thành công có thể **không gây syntax error**. Monitoring nên xem thêm **query-shape drift, unexpected operation/privilege, rows affected và authorization events**.

### Tránh bật sensitive-data logging trong production

Một số ORM/frameworks có option để bật logging parameters hoặc “sensitive data logging”. Nó có thể giúp debug trong môi trường test, nhưng phải có privacy/security approval trước khi bật trong production. Trong CI, dùng fixtures giả, tránh raw production credentials/data.

## 31. Code review: tìm vị trí ORM bị bypass

Một chiến lược thực dụng là tìm từ **sink có khả năng nhận SQL source** rồi đi ngược đến input:

```text
Java:
  createNativeQuery, createQuery, setParameter,
  @Query(nativeQuery=true), EntityManager, JDBC Statement

Python:
  text, literal_column, raw, extra, execute, exec_driver_sql,
  .order_by(...), f"...SELECT..."

Node:
  $queryRawUnsafe, Prisma.raw, sequelize.literal,
  sequelize.query, knex.raw, orderByRaw, whereRaw

Go:
  db.Raw, db.Exec, db.Order, db.Where, clause.Expr

.NET:
  FromSqlRaw, SqlQueryRaw, ExecuteSqlRaw,
  FromSqlInterpolated, SQL string interpolation

PHP:
  DB::raw, whereRaw, orderByRaw, DB::select,
  Eloquent update/create with request body
```

Các từ khóa chỉ là **search heuristics**: một lời gọi `text("...:name")` có bind đúng là hợp lệ, còn một wrapper `repository.search(queryString)` có thể nguy hiểm dù không chứa từ “raw”.

### Quy trình 8 bước

1. Xác định **raw/typed ORM sink** và arguments.
2. Tìm nơi tạo SQL/JPQL/HQL expression source, nhất là concatenation/interpolation.
3. Truy nguồn user-controlled fields qua DTO, DB, queue và service calls.
4. Phân loại **data values**, **structural choices**, **object identifiers**, **permissions**.
5. Kiểm tra binding API, placeholders và query generated ở driver/dialect thực.
6. Kiểm tra tenant/object/field-level authorization và runtime DB role.
7. Kiểm tra error/transaction/retry/logging paths và resource budgets.
8. Viết **negative/integration regression tests** với query shape, DB state và side effects.

### “An toàn” là kết luận theo đường dữ liệu, không theo một API

```python
stmt = text("SELECT id FROM orders WHERE id = :id")
session.execute(stmt, {"id": raw_id})
```

Ở đây `raw_id` chưa nhất thiết vi phạm SQL source boundary: nó được truyền làm value. Nhưng vẫn phải validate đúng type/ownership. Ngược lại, `text(f"...{raw_id}...")` đã biến value thành source trước khi ORM nhận.

### Automated rules

Static analysis/taint mode có thể tìm trực tiếp **request→string interpolation→raw execution**. Với dynamic query builder wrappers, cần data flow theo functions và call sites. Không coi “SAST không tìm thấy SQLi” là bằng chứng mọi ORM paths đã parameterize.

## 32. Unit test: kiểm tra query shape thay vì blacklist payload

Negative security test tốt không nhất thiết đòi mọi chuỗi chứa dấu nháy bị từ chối. Với một field text hợp lệ, cần đảm bảo **SQL source không đổi** và value nằm trong parameters.

### Python: một repository function dùng query builder độc lập

```python
from sqlalchemy import MetaData, Table, Column, String, select

metadata = MetaData()
orders = Table(
    "orders", metadata,
    Column("id", String),
    Column("tenant_id", String),
    Column("customer_name", String),
)

def make_find_order_statement(tenant_id: str, name: str):
    return (
        select(orders.c.id)
        .where(orders.c.tenant_id == tenant_id)
        .where(orders.c.customer_name == name)
    )
```

### Test cấu trúc và bound params bằng compile API

```python
from sqlalchemy.dialects import postgresql

def test_text_values_do_not_enter_sql_source():
    values = [
        "O'Reilly",
        "A&B <C>",
        "Nguyễn",
        "e\u0301",
        "SELECT is data",
    ]
    statements = [
        make_find_order_statement("tenant-a", value)
        for value in values
    ]

    compiled = [
        stmt.compile(dialect=postgresql.dialect())
        for stmt in statements
    ]
    sql_strings = [str(item) for item in compiled]
    assert all(sql == sql_strings[0] for sql in sql_strings)

    for value, item, sql in zip(values, compiled, sql_strings):
        assert value in item.params.values()
        assert value not in sql
```

**Giới hạn:** compile test chứng minh SQLAlchemy đã giữ values trong compilation params cho cấu trúc này. Nó chưa chạy database engine và chưa chứng minh **tenant authorization/DB role** đúng. Cần integration tests.

### Test dynamic sorting rejects

```python
import pytest

@pytest.mark.parametrize("key", [
    "", "created_at", "UNKNOWN", "created_at DESC",
])
def test_invalid_sort_not_executed(key):
    class FakeSession:
        executed = False
        def execute(self, *args, **kwargs):
            self.executed = True
            raise AssertionError("SHOULD_NOT_EXECUTE")

    fake = FakeSession()
    with pytest.raises(ValueError, match="INVALID_SORT_KEY"):
        list_orders(fake, "tenant-a", key, "DESC")
    assert not fake.executed
```

Test trên giả định `list_orders` là function ở phần 20 và ánh xạ sort key được kiểm tra **trước** khi gọi `session.execute`. Trong dự án, import production function và fixtures; không copy lại validator vào test để làm một bài test giả.

## 33. Integration test: PostgreSQL driver nhận giá trị như data

Một integration test nhỏ kiểm tra **driver/DB thật** với value có dấu nháy, SQL-looking text và Unicode. Chạy trên **ephemeral test DB**.

```python
import os
import psycopg
import pytest

@pytest.mark.parametrize("value", [
    "O'Reilly",
    "A&B <strong>",
    "SELECT * FROM books",
    "Nguyễn",
])
def test_psycopg_bound_text_round_trip(value):
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn or "production" in dsn.lower():
        pytest.skip("TEST_DATABASE_URL must point to isolated test DB")

    with psycopg.connect(dsn) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT %s::text",
                (value,),
            )
            assert cursor.fetchone()[0] == value
```

### Lưu ý quan trọng

`TEST_DATABASE_URL` ở đây chỉ là **environment guard minh họa**, không phải biện pháp xác thực staging đầy đủ: production DSN có thể không chứa chữ “production”. CI thực cần **explicit allowlisted test host/database/cert/account**, isolated network và credentials ít quyền.

Test này chứng minh **parameter binding của driver** tại một query cố định. Để kiểm tra ORM repository, phải chạy **repository function thực qua đúng DB version/dialect**, với fixtures hai tenants và assertions trên DB state.

### Một ca lỗi không phải SQLi

Một ID kiểu UUID sai format có thể khiến DB trả type error **dù SQL đã bind đúng**. Test cần phân biệt **input validation failure** với **SQL grammar injection**; không kết luận injection chỉ từ database syntax/type error.

## 34. JPA integration test: chuẩn bị data và quyền thay vì chỉ nhìn query string

Với JPA, một integration test có thể tạo records ở hai tenants, rồi gọi method có bound parameters và tenant context từ principal:

```java
@Test
void tenantAQueryDoesNotReturnTenantB() {
    // Fixture đã seed 2 orders:
    // tenantA/orderA và tenantB/orderB.
    String tenantId = "tenant-a";
    List<Order> orders =
        orderRepository.findByStatus(tenantId, "OPEN");

    assertTrue(orders.stream()
        .allMatch(order -> tenantId.equals(order.getTenantId())));
}
```

**Những điều test này cần bổ sung trong dự án thật:**

1. Assert **precondition tenantB có order matching status**.
2. Assert positive baseline tenantA có order đúng quyền.
3. Gọi controller/service thực xác minh principal, không chỉ truyền `tenantId` do test tự chọn.
4. Kiểm tra DB role/row-level security theo config production.
5. Test update/delete paths, không chỉ reads.
6. Tự reset fixtures và transactions sau test.

### Có thể kiểm tra query parameterization bằng gì?

ORM instrumentation/query interceptor hoặc SQL capture trong **test environment** có thể ghi generated SQL và bind metadata. Tùy Hibernate/JPA provider version, chọn cơ chế hỗ trợ và **không log raw customer params trong production**. Test không nên phụ thuộc whitespace/alias order tuyệt đối nếu provider có thể đổi formatting; nên kiểm tra **trusted template shape/absence of raw values**.

### Tránh test pass giả

Nếu tenantB không có record, mọi implementation đều có vẻ đúng. Nếu runtime role dùng superuser, RLS không được kiểm chứng. Nếu repository method bị mock, test không thể chứng minh DB đã filter đúng.

## 35. Node.js/Knex unit test: generated SQL và bindings tách biệt

Với Knex, bạn có thể kiểm tra query builder tạo **SQL shape** và **binding values** mà không phải chạy DB, nhưng đây chỉ là lớp test đầu tiên.

```js
import assert from "node:assert/strict";
import test from "node:test";
import createKnex from "knex";

const knex = createKnex({ client: "pg" });

function buildOrderQuery(tenantId, title) {
  return knex("orders")
    .select("id")
    .where("tenant_id", tenantId)
    .andWhere("customer_name", title);
}

test("user text không đổi SQL source", () => {
  const variants = [
    "O'Reilly",
    "Nguyễn",
    "A&B <C>",
    "SELECT is text",
  ];
  const compiled = variants.map((title) =>
    buildOrderQuery("tenant-a", title).toSQL()
  );

  const source = compiled[0].sql;
  for (const [i, statement] of compiled.entries()) {
    assert.equal(statement.sql, source);
    assert.deepEqual(statement.bindings, [
      "tenant-a", variants[i],
    ]);
    assert.ok(!statement.sql.includes(variants[i]));
  }
});
```

### Test đúng thứ gì?

**Có:** method nhận dynamic title như value, query builder compile thành SQL text không chứa nguyên title, bindings có expected values.

**Chưa:** PostgreSQL driver thực nhận parameters thế nào, database role có đủ/ quá quyền, tenant filter và rows thực đúng scope, transaction/async effects. Cần integration test theo đường **HTTP/service→repository→DB** với fixture hai tenants.

### Đừng test chống SQLi bằng danh sách payload “phá DB”

Không cần gửi lệnh DDL/destructive payload vào staging để thấy value vẫn là data. Một chuỗi như `O'Reilly` hoặc `SELECT is text` đủ làm evidence cho **string-boundary invariant**; kiểm thử authorization/side effects độc lập.

## 36. Ma trận kiểm thử ORM parameter binding

Mỗi ca cần chỉ ra **source, operation, expected query shape, authorization và side effects**. Không có một HTTP status chung cho mọi trường hợp.

| Nhóm | Điều kiện/đầu vào | Oracle bảo mật |
| --- | --- | --- |
| Bound value | Title có dấu `'` | SQL source cố định; value là parameter |
| Bound value | Title chứa từ `SELECT` | Không thành SQL syntax |
| Bound value | Unicode tiếng Việt/emoji | Round-trip theo field contract |
| Bound value | Null/missing ID | Reject hoặc xử lý đúng nullable semantics |
| Bound value | Large numeric ID | Không mất precision/chọn sai record |
| Bind metadata | Một query nhiều parameters | Đúng thứ tự/tên/binding types |
| JPQL/HQL | `setParameter` đúng tên | Giá trị không thành JPQL source |
| JPQL/HQL | Raw concatenation | Test/source review phát hiện vi phạm |
| Native SQL | Placeholder + params | Driver bind, no string concat |
| Native SQL | Raw string built from request | Refactor/chặn đường chưa kiểm soát |
| Spring Data | Derived method | Query đúng tenant/status |
| Spring Data | Dynamic `Sort` | Chỉ properties do business cho phép |
| JPA Criteria | Typed predicate | Dynamic values không thành expression source |
| SQLAlchemy | `Column == value` | Compilation params tách source |
| SQLAlchemy | `text(f"...")` | Không dùng interpolation untrusted vào text |
| Django | `filter(field=value)` | Expected lookup/tenant scope |
| Django raw | `raw(sql, params)` | Bind đúng theo backend |
| Prisma query API | `findFirst`/`where` | Values typed; field permissions |
| Prisma tagged raw | `$queryRaw` tag | Value interpolation không chọn identifiers |
| Prisma raw fragment | `Prisma.raw` với input | Không chèn untrusted raw fragments |
| Sequelize | `where` and bind | Query logic và bindings đúng |
| Sequelize raw literal | `literal(raw)` | Không đến từ input |
| Knex | Fluent `where` | Generated SQL vs bindings |
| Knex `??` | Dynamic identifier | Identifier allowlist; quoting không thay policy |
| EF Core | LINQ expression | DB provider parameter semantics |
| EF Core raw | `FromSqlInterpolated` | Interpolation metadata không bị chuyển thành raw string |
| GORM | `Where("x = ?", v)` | Value vẫn là parameter |
| GORM `Order` | Untrusted sort fragment | Reject trước query |
| Laravel | Query Builder `where` | Bind và filter theo tenant |
| Laravel raw | `whereRaw` với binds | Raw SQL structure tin cậy |
| Dynamic sort | Unknown sort key | Reject; không gọi query |
| Dynamic group | Unsupported group key | Không sinh SQL ngoài tập template |
| Pagination | Page size quá lớn | Cap trước execution |
| `LIKE` literal search | Value có `%`/`_` | Wildcards không mở rộng ngoài UX contract |
| `LIKE` wildcard search | User được dùng wildcard | Có quotas và scope constraints |
| `IN` list | Empty list | Không accidental full-table scan hoặc syntax error |
| `IN` list | Too many IDs | Limit/batching, không DoS |
| `IN` list | Cross-tenant IDs | Không trả rows tenant khác |
| JSON query | Unknown field/path | Strict enum/typed mapping |
| Full-text search | Query-language operators | Đúng grammar policy, không hiểu nhầm SQL bind |
| Regex query | Pattern quá phức tạp | Timeout/resources bounded |
| Stored routine | Dynamic SQL bên trong | Bind values + allowlist identifiers trong procedure |
| Mass assignment | User gửi `role`/`tenantId` | No privileged DB mutation |
| BOLA/IDOR | User A request object B | No cross-tenant read/write |
| RLS | Connection pooled giữa A/B | Không rò tenant session context |
| Role | Runtime account không có DDL | Forbidden command denied |
| Transaction | Validation fail giữa steps | No partial commits |
| Retry | Invalid SQL/code | Không retry vô hạn hoặc nâng quyền |
| Logging | ORM debug includes raw values | Redaction/disabled sensitive logging |
| Monitoring | Query shape drift | Correlation; không suy exploit chỉ từ syntax error |
| Migration | ORM/driver version mới | Regression trên DB dialect thực |
| Error | DB timeout/driver error | Fail closed, no unsafe raw fallback |
| Second-order | DB-stored user filter | Không compile thành SQL source ở worker |

### Bằng chứng cần ghi nhận

```text
Test ID: ORM-BIND-SEARCH-001
Principal: user-a @ tenant-a
Input type: valid user-authored title
Source: POST /orders/search
Repository operation: orders.search.v3
Expected SQL shape: fixed tenant/status/title predicates
Expected bindings: tenant-a, search title
Expected data: tenant-a only
Expected side effects: none
Evidence: compiled SQL/bindings + real DB fixture result
```

**Không ghi raw PII trong test report production**. Sử dụng fixture strings giả, structured metadata và code-point notation nếu cần kiểm tra Unicode.

## 37. Tình huống code review thường gặp

### A — ORM `findById` được dùng cho mọi tenant

API dùng `repository.findById(orderId)`, SQL parameterized nhưng một user có thể đoán ID tenant khác.

**Phân tích:** Không phải SQL injection; đây là lỗi **object-level authorization**. Sửa repository contract để filter theo principal/tenant, thêm fixtures A/B và check DB state.

### B — Developer đổi ORM query thành raw SQL để tăng tốc

Trước đây dùng typed `where`; sau đó code chuyển sang một SQL string ghép giá trị vì cần join phức tạp.

**Phân tích:** Performance không yêu cầu string interpolation. Dùng raw query với placeholders và params; benchmark trên test DB, review indexes/query plan. Thêm regression query-shape test.

### C — Search term chứa dấu nháy đơn

User nhập tên `O'Reilly`. API trả parser error trong khi frontend được khuyên “cấm ký tự `'`”.

**Phân tích:** Plain text hợp lệ cần giữ nguyên. Tìm string concatenation trong repository/JPQL/raw SQL; bind value. Không giải quyết bằng blacklist.

### D — Sort key được truyền thẳng cho `orderByRaw`

API cho user chọn `sortBy`, developer truyền trực tiếp vào raw ORDER BY expression.

**Phân tích:** Đây là **structural SQL control**. Map business enum thành trusted column/direction; test unknown keys bị reject trước DB.

### E — `Prisma.$queryRaw` bị bọc trong raw fragment

Code dùng tagged template nhưng một phần SQL được tạo qua `Prisma.raw(request.sort)`.

**Phân tích:** Value bindings ở các đoạn khác **không làm đoạn raw trở nên an toàn**. Dùng trusted predefined fragments và kiểm tra toàn bộ query builder.

### F — SQLAlchemy `text()` với f-string

Developer tin rằng `text(...)` tự parameterize mọi thứ bên trong, dù SQL string đã dùng Python interpolation.

**Phân tích:** `text()` là API cho SQL source; tạo `:name` và truyền params riêng. Viết unit compile test với nhiều values.

### G — Django `filter` an toàn nhưng dynamic field mở quá rộng

Ứng dụng dùng `filter(**{request.field: value})`. ORM có thể quote/resolve property path đúng nhưng người dùng được chọn field không thuộc quyền.

**Phân tích:** Field choice cần allowlist mapping; đừng đánh đồng “không SQL injection” với “được xem mọi dữ liệu”.

### H — EF Core `FromSqlRaw` với string interpolation

Developer viết một interpolated string rồi lưu vào biến `string` và chuyển vào raw API, khiến parameter metadata mất.

**Phân tích:** Đưa `FormattableString` vào API parameterized đúng overload hoặc dùng raw constant + `DbParameter` theo framework/provider; test query actual.

### I — JPA `@Query` dùng named parameter đúng nhưng status đến từ JSON

`status` được bind an toàn, nhưng user có thể yêu cầu status nội bộ mà API không nên expose.

**Phân tích:** SQLi được kiểm soát; cần thêm **status enum/domain policy** và permission của operation. Đừng lấy binding làm substitute cho validation.

### J — Query `LIKE` cho tìm tên literal

Input `%` được bind an toàn nhưng query trả quá nhiều rows và làm lộ thông tin vì search API không giới hạn scope.

**Phân tích:** `LIKE` wildcard là **sub-language semantics**, không SQL injection. Giới hạn tenant, encode pattern theo literal/wildcard UX contract và resource limits.

### K — Report nhận danh sách IDs, nối `IN` string

Backend nhận JSON array IDs rồi ghép thành SQL `IN (...)`.

**Phân tích:** Dùng query builder collection binding/expanding params; xử lý empty list, cap length, invalid IDs và tenant filter.

### L — Stored procedure bind bên ngoài nhưng nối SQL bên trong

Service gọi procedure bằng prepared call; procedure tạo một query từ user text.

**Phân tích:** Đường injection nằm ở **nested dynamic SQL**. Review procedure, allowlist identifiers và bind trong `EXECUTE`; kiểm tra definer rights.

### M — ORM logging ở production ghi toàn bộ params

Team bật debug để theo dõi SQL errors, logs nhận email và tokens của khách hàng.

**Phân tích:** Query có thể an toàn khỏi SQLi nhưng telemetry gây **data exposure**. Tắt hoặc giảm sensitive logging, dùng query template IDs/error codes, giới hạn retention/RBAC.

### N — Migration chạy bằng web API service account

Để “khỏi lỗi permission denied”, team cấp quyền schema owner cho account runtime.

**Phân tích:** Vi phạm least privilege, làm tăng tác động khi có query injection khác. Dùng migration account/workflow riêng, không nâng quyền runtime.

### O — SQL query cached nhưng raw fragments vẫn do user tạo

Developer nói “query được chuẩn bị/cached” nên an toàn, nhưng source chứa user-supplied ORDER BY fragments.

**Phân tích:** Cache không biến raw SQL source thành parameterized query. Phải sửa **source construction**.

### P — User A cập nhật hàng B với tenant filter bị bỏ quên

Query update bind đúng `orderId` nhưng không lọc `tenantId`, trả 1 row affected.

**Phân tích:** Đây là authorization failure. Chạy DB integration với record B có thật; assert write B không đổi, kiểm tra action-level permission.

### Q — Cấu hình Unicode/collation thay đổi

Ứng dụng casefold username khác DB, query parameterized vẫn chọn một account ngoài mong đợi.

**Phân tích:** Identity normalization và DB collation cần hợp đồng đồng nhất; đừng gọi tất cả lỗi representation là SQLi.

### R — Dynamic JSON field path do client gửi

Reporting API cho caller chỉ định arbitrary JSON path trong raw SQL operator.

**Phân tích:** Dùng field enum → trusted JSON expression/query builder API; bind value. Test unsupported paths và resource limits.

### S — Error recovery tự chuyển từ prepared query sang raw query

Khi driver báo lỗi binding, ứng dụng fallback thành một raw string concatenated query “để tương thích”.

**Phân tích:** Đây là fail-open security regression. Đổi thành explicit error/retry policy, không nới parser hoặc bỏ binding khi lỗi.

### T — Test bảo mật chỉ kiểm tra HTTP `400`

API trả `400` khi invalid sort, nhưng transaction trước đó đã update một field khác rồi commit.

**Phân tích:** Cần kiểm tra **DB state, outbox, queue và audit effects**, không chỉ response status. Validation/authorization phải xảy ra trước side effects hoặc transaction rollback toàn phần.

### U — Prisma/ORM typed API cho user chọn nested relationships

Một endpoint nhận arbitrary `include`/`select` object từ request và truyền cho ORM.

**Phân tích:** Đây là **data exposure/field-level authorization** risk, dù query parameterizes values. Dùng explicit response projection và permission-based field selection.

### V — DB lock/timeout bị gọi nhầm là SQLi

Một query đã parameterize bị timeout dưới tải cao, đội điều tra thấy error và suy là injection.

**Phân tích:** Phân biệt parser, query shape, resource/lock pressure và authorization. Timeout có thể là availability issue; kiểm tra index, query plan, quotas và traces trước kết luận.

## 38. Quy trình refactor query chưa an toàn mà vẫn giữ nghiệp vụ

Một PR sửa SQL injection không nên chỉ thay một chuỗi đáng nghi rồi dừng lại; cần chứng minh **hành vi hợp lệ không bị thay đổi** và **đường dữ liệu khác không còn source injection**.

### Bước 1 — Xác định query contract và các nguồn giá trị

Tách rõ:

```text
Operation: orders.search
Value fields: tenantId, orderId, status, createdAfter
Structural choices: sortKey, direction, reportType
Authorized scope: user/tenant/order
Output: selected public fields
```

Đừng cho caller gửi raw `sql`, `whereClause`, `joinExpression` hoặc `orderBy`. Nếu business cần một ngôn ngữ truy vấn tùy biến, thiết kế **DSL/parser/typed AST** có grammar và permissions rõ.

### Bước 2 — Phân loại inputs theo roles

| Input | Role | Hành động |
| --- | --- | --- |
| `status` | Value/enum | Validate, bind |
| `startDate` | Typed date | Parse/validate, bind |
| `searchText` | Plain text | Bind, kiểm tra LIKE/full-text semantics |
| `sortKey` | Structural selector | Enum → trusted column/expression |
| `fields` | Projection selector | Allowlisted public fields, kiểm tra quyền |
| `tenantId` | Authority context | Lấy từ principal/policy, không raw body |
| `pageSize` | Resource control | Integer validation/cap và ORM pagination API |

### Bước 3 — Chọn query builder thay raw concatenation

Một dynamic filter nên được xây bằng typed predicates hoặc **pre-reviewed SQL templates**, không format raw user text. Với reporting engine có nhiều branches, chia các **trusted query variants**; refactor một đường raw source có thể yêu cầu update code ở consumer/procedure.

### Bước 4 — Áp authorization trước side effects

Scope query theo tenant/owner từ trusted context, kiểm tra action/field permissions. Không để repository nhận `tenantId` mặc định `null` rồi bỏ tenant filter. Nếu business workflow cho phép cross-tenant admin, cần **explicit privileged code path** có audit, không tự coi service account là admin.

### Bước 5 — Chuyển logs sang structured, giới hạn dữ liệu

Theo dõi `queryTemplateId`, ORM operation, DB error code, duration và rows count trong giới hạn phù hợp. Không cần log raw bind values để xác minh SQLi fix. Nếu cần chứng cứ chi tiết trong test, chỉ dùng fixtures giả.

### Bước 6 — Tạo regression tests theo nguyên nhân

```text
Unit: generated SQL structure stable with varied text values.
Integration: values bound by real DB driver.
AuthZ: tenant A cannot read/write tenant B data.
Dynamic: invalid sort/field enum rejected before DB execution.
Error: parser/bind errors do not cause raw-query fallback.
Observability: no secrets/raw params in logs.
```

### Bước 7 — Rollout và giám sát

Kiểm tra expected SQL shape và query plans để tránh performance regression, DB role privileges và slow queries. Triển khai canary/feature gate nếu có ảnh hưởng truy vấn quan trọng. Monitoring nên phân biệt syntax errors, schema migration, timeouts và authorization anomalies.

### Bước 8 — Đóng PR có bằng chứng

Một bản sửa nên nêu được **đường source→sink trước/sau**, **binding API cụ thể**, **structural whitelist**, **authorization constraints**, **test coverage** và giới hạn còn lại. Nếu còn một stored procedure hoặc report raw query chưa review, ghi rõ scope thay vì tuyên bố toàn hệ thống an toàn.

## 39. Checklist code review ORM parameter binding

### A. Query source và values

1. Có phân biệt SQL source/grammar với bind values cho từng operation không?
2. Mọi untrusted values có được truyền qua ORM/driver parameter API không?
3. Có code nào tự escape dấu nháy và nối vào SQL không?
4. Có query `f-string`/JS template string/C# raw interpolation trước khi gọi raw API không?
5. Có `text()`/`literal()`/`Prisma.raw`/`DB::raw`/`whereRaw` từ user input không?
6. ORM/provider có thể inline values trong trường hợp đặc biệt không, và test generated SQL đã xác minh chưa?
7. Có query HQL/JPQL được concat thay vì dùng `:name`/`setParameter` không?
8. Có native SQL với named/positional parameters được bind đúng không?
9. Có method/provider-specific overload nào nhận raw SQL source mà developer tưởng là parameter API không?
10. Có stored functions/procedures tự dựng dynamic SQL từ parameters được bind ở bên ngoài không?

### B. Dynamic query structure

11. `ORDER BY`/`GROUP BY`/`HAVING` choices có mapping allowlist không?
12. User có thể chỉ định tên bảng/cột/alias/identifier ngoài domain policy không?
13. Có nhầm identifier quoting với authorization cho field/table không?
14. Có raw `JOIN`/`WHERE` fragments lấy từ JSON/URL/config chưa tin cậy không?
15. Có field projection/`select`/`include` từ request mà không giới hạn fields nhạy cảm không?
16. Có query predicates được chọn bằng typed operators/enum thay arbitrary expressions không?
17. JSON/array/path/full-text/regex sub-language có grammar policy, không chỉ SQL binding không?
18. Có dynamic stored procedure/table name cần trusted mapping không?
19. Có fallback khi DB error dùng raw interpolated SQL không?
20. Một refactor đổi DB driver/ORM có giữ parameter binding semantics không?

### C. Input validation và semantics

21. Request DTO có field types/ranges/unknown fields/size limits không?
22. Text có quotes/Unicode được xử lý đúng như value thay vì bị blacklist không?
23. `LIKE`/`ILIKE` có xác định wildcard semantics và escape policy khi cần không?
24. `IN` list có xử lý empty/long/duplicate/invalid values không?
25. Pagination `LIMIT/OFFSET` có integer bounds, precision và resource cap không?
26. Date/number/UUID types có parse/normalize theo contract trước DB không?
27. SQL `NULL` semantics có đúng khi bind missing/nullable values không?
28. Unicode/collation/casefold giữa authorization, ORM, cache và DB có thống nhất không?
29. Numeric precision/JS safe integers có gây lookup nhầm object không?
30. ORM filters có dùng relation/property paths được user phép truy cập không?

### D. Authorization và least privilege

31. Tenant ID và actor ID có đến từ principal đã xác minh, không raw user input không?
32. Mỗi query cần scope theo owner/tenant có predicate phù hợp không?
33. Read-only operation có trả đúng projection, tránh expose secret fields không?
34. Mỗi update/delete có field/action-level authorization không?
35. Có test mass assignment qua `update(req.body)`, bulk writes và nested entity mapping không?
36. Service runtime account có least privilege và tách migration account không?
37. Nếu dùng RLS, account không bypass và tenant session context không rò qua pool không?
38. Stored routines/definer rights/search path có được giới hạn không?
39. Reporting/admin mode có đường quyền đặc biệt rõ và audit được không?
40. Cross-tenant integration test có **record tenant B tồn tại** và kết quả state đúng không?

### E. Transaction, resilience và availability

41. Validation/authorization thất bại có xảy ra trước DB side effects không?
42. Transaction rollback có bao phủ các writes liên quan không?
43. Retries có bounded backoff/idempotency, không tự chuyển sang query/credential có quyền hơn không?
44. Query timeout, connection pool và rows/bytes returned có quotas không?
45. Dynamic filters/joins/full-text có giới hạn complexity và cardinality không?
46. Connection pooling có reset session variables/role/tenant state theo contract không?
47. Batch `IN`/bulk updates có không vượt parameter count và tenant boundary không?
48. Query plan/performance regression có được review khi thay source sang bound params không?

### F. Logging, testing và maintenance

49. ORM debug logs có tránh ghi raw SQL parameters, secrets và PII không?
50. Metrics labels có bounded, không raw SQL/IDs/requests không?
51. Error classifier dùng structured SQLSTATE/vendor code, không suy injection từ mọi `500` không?
52. Có unit tests chứng minh query source không đổi khi values chứa dấu nháy/Unicode không?
53. Có integration tests với DB dialect/driver thật và **runtime role** không?
54. Có negative tests cho unknown sort/field keys trước DB execution không?
55. Có tests cho `LIKE` wildcard, empty `IN`, nulls, pagination và nested JSON filters không?
56. Có tests cho failed transaction, retry, RLS/pool isolation và no partial side effects không?
57. Có test authorization trên DB state thay vì chỉ HTTP `403` không?
58. Có test procedures/raw query escape hatches riêng không?
59. Khi nâng ORM/driver/DB schema, có chạy lại regression tests và kiểm tra generated queries không?
60. Source-to-sink finding có owner, risk, fix, tests và bằng chứng không?

### Self-check trước khi approve

```text
[ ] Tôi biết chính xác query structure được tạo tại đâu.
[ ] User text đi vào bound values, không vào SQL/JPQL source.
[ ] Dynamic identifiers/operations đi qua allowlist có chủ đích.
[ ] Query filter đúng principal/tenant/object action.
[ ] Runtime DB role và stored procedures không có quyền quá rộng.
[ ] Query có caps cho pagination/regex/full-text/batch.
[ ] Logger/monitor không phát tán secrets/PII.
[ ] Unit + DB integration tests kiểm chứng source, values và DB state.
[ ] Error/fallback/retry không mở đường raw query mới.
[ ] Không có testcase skipped/inconclusive được tính là PASS.
```

## 40. Tổng kết

**ORM parameter binding** là phương pháp tách **giá trị dữ liệu chưa tin cậy** khỏi **cấu trúc SQL/JPQL/HQL** khi ứng dụng truy cập database. ORM cung cấp những API mạnh để làm đúng việc này, nhưng **không bảo vệ tự động** nếu developer đưa input vào raw SQL fragments, dynamic identifiers, stored-procedure source hoặc chọn overload không tham số hóa.

Những nguyên tắc cần nhớ:

1. **Bind values, không bind grammar:** IDs, search text, status, dates và giá trị filter dùng parameter APIs; tên bảng/cột, ORDER BY direction, operators và joins phải chọn bằng typed builder/allowlist.
2. **ORM API không thay tư duy source-to-sink:** `filter`/`where` typed khác `text(f"...")`, `literal(raw)` hoặc `FromSqlRaw` với query đã nối. Query language HQL/JPQL cũng có syntax cần bảo vệ.
3. **Stored procedures và query sub-languages là ranh giới tiếp theo:** binding ở call site không bảo đảm nested dynamic SQL, regex, full-text search hoặc JSON paths được kiểm soát.
4. **Parameter binding không thay authorization:** phải kiểm tra tenant/owner/field/action permissions, least-privilege DB roles, RLS khi phù hợp và không mass assign raw request objects.
5. **Data semantics có thể khác SQL injection:** `LIKE` wildcards, collations, nulls, empty `IN`, pagination và Unicode có thể làm truy vấn trả dữ liệu sai hoặc quá đắt dù SQL structure an toàn.
6. **Test ở hai tầng:** unit/compiler/spy chứng minh query shape và params; integration với database/driver/ORM thật chứng minh data, privileges và side effects.
7. **Vận hành an toàn:** transaction rollback, bounded retries, connection pool context, query timeouts, structured logs không chứa secrets và monitoring theo query template IDs.
8. **Review mọi escape hatch:** raw queries, dynamic sort, stored procedures, report builders và legacy paths, không chỉ các repository methods được generate tự động.

**Ghi nhớ:** *An toàn không đến từ việc code có chữ “ORM”, mà từ việc mọi giá trị chưa tin cậy luôn được truyền như dữ liệu, mọi lựa chọn cấu trúc truy vấn được code kiểm soát, và database chỉ thực hiện hành động đúng quyền.* Đây là tiêu chuẩn cần được chứng minh bằng **code review, integration tests và kiểm tra trạng thái thực**, kể cả khi ứng dụng thay đổi framework, truy vấn hoặc phiên bản.
