# Kiểm thử ORM injection — từ truy vấn HQL/JPQL đến SQL thực thi

> **Chương:** ORM và HQL  
> **Chủ đề:** Kiểm thử ORM injection  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Xác định **nguồn dữ liệu không tin cậy** và **điểm diễn giải cú pháp** trong ORM, HQL/JPQL, Criteria API và native SQL.
2. Phân biệt tình huống **giá trị được bind làm tham số** với tình huống input bị ghép thành biểu thức truy vấn.
3. Thiết kế ca kiểm thử cho **giá trị lọc, sort, projection, tên thuộc tính, bulk update, native query và dữ liệu được lưu rồi dùng lại**.
4. Kiểm thử bằng cả **phân tích code**, **unit test**, **integration test dùng database thực** và quan sát query/parameters khi cần.
5. Xác nhận ORM injection không dẫn tới mở rộng tập bản ghi, vượt quyền tenant, thay đổi dữ liệu ngoài phạm vi hoặc làm lộ lỗi/schema.
6. Hiểu giới hạn của kiểm thử: câu truy vấn an toàn về cú pháp **không đồng nghĩa** với đúng authorization, an toàn tài nguyên hoặc an toàn khi dữ liệu được đưa tiếp sang HTML, shell hay công cụ AI.

## 1. ORM injection là gì?

**ORM (Object–Relational Mapping)** giúp ứng dụng thao tác với dữ liệu quan hệ thông qua entity, model và API truy vấn. Một số hệ ORM cung cấp ngôn ngữ truy vấn riêng, ví dụ **HQL** của Hibernate hoặc **JPQL** của Jakarta Persistence (JPA). Những ngôn ngữ này nói đến **entity và thuộc tính**, thay vì trực tiếp dùng bảng/cột vật lý như SQL.

ORM giảm nhu cầu tự nối SQL, nhưng vẫn có thể xuất hiện injection khi:

- Ứng dụng nối dữ liệu từ người dùng vào **chuỗi HQL/JPQL**.
- Sử dụng API **native SQL / raw query** rồi nối giá trị không tin cậy vào SQL.
- Đưa tên field, path, toán tử, biểu thức sort hay fragment từ bên ngoài vào giao diện dựng truy vấn **không có allowlist**.
- Dữ liệu được lưu an toàn ở một bước, nhưng khi truy xuất lại bị dùng để dựng chuỗi lệnh hoặc truy vấn ở bước khác (**second-order injection**).
- Một query builder hoặc thư viện cho phép **literal SQL / raw expression** được sử dụng sai.

**Không phải cứ sử dụng ORM là có lỗ hổng.** Phần lớn thao tác bình thường như `session.get(Model, id)`, so sánh với thuộc tính model bằng toán tử được thư viện hỗ trợ, hoặc `setParameter` đều có cơ chế giữ dữ liệu và cấu trúc truy vấn tách nhau. Mục tiêu kiểm thử là tìm **đường đi thực tế từ input đến cú pháp truy vấn**, thay vì suy đoán từ việc có ORM.

### Một lỗi ORM injection khác một lỗi phân quyền

Giả sử truy vấn sau được tham số hóa đúng:

```sql
SELECT id, email FROM users WHERE id = ?
```

Nó có thể **không có SQL injection** nhưng vẫn làm lộ bản ghi của người khác nếu không giới hạn theo người dùng hoặc tenant được xác thực. Kiểm thử bảo mật phải xác nhận **cả an toàn về cú pháp và đúng phạm vi dữ liệu**. Hai phát hiện nên được phân loại riêng để sửa đúng nguyên nhân.

## 2. Nguồn → ORM API → parser → database

Cùng một input có thể đi vào nhiều tầng:

```mermaid
flowchart TD
    A[HTTP / GraphQL / queue / file / DB / config] --> B[Controller và schema validation]
    B --> C{Cách lập truy vấn}
    C -->|HQL/SQL nối chuỗi raw| D[Query parser diễn giải input thành cú pháp]
    C -->|Criteria / ORM typed / parameter binding| E[Cấu trúc do server quyết định, giá trị được bind]
    D --> F[Nguy cơ injection]
    E --> G[Database]
    F --> G
    G --> H[Authorization, kết quả và tác động cần kiểm thử]
```

Trong một đợt kiểm thử, hãy trả lời bốn câu hỏi:

1. **Source:** Ai kiểm soát dữ liệu? Nó có thể đến từ request, một thông điệp queue, database hoặc tệp đã nhập trước đó.
2. **Query construction:** Input được truyền như **giá trị** hay được dùng để **tạo tên cột/thuộc tính, toán tử hoặc fragment**?
3. **Sink:** Parser HQL/JPQL, engine SQL, một JSON query DSL hay bộ diễn giải khác thực sự nhận giá trị gì?
4. **Outcome:** Truy vấn có trả thêm hàng, cập nhật sai bản ghi, phát sinh lỗi làm lộ schema, tiêu tốn tài nguyên bất thường hay đọc dữ liệu ngoài quyền không?

Kết quả kiểm thử phải bám vào **hành vi quan sát được**, không chỉ dựa trên ký tự đặc biệt có xuất hiện trong log.

## 3. Bản đồ các điểm cần kiểm thử

| Bề mặt ORM | Kiểu sử dụng có nguy cơ | Bảo vệ ưu tiên | Phương pháp kiểm thử |
| --- | --- | --- | --- |
| `WHERE` với giá trị lọc | Nối giá trị vào HQL/JPQL/SQL | Named/positional parameter hoặc typed predicate | So sánh kết quả với chuỗi có ký tự cú pháp |
| `ORDER BY` | Lấy thẳng chuỗi sort từ client | Map khóa lựa chọn sang field/expression cố định | Từ chối field, hướng sắp xếp và fragment lạ |
| Projection / `SELECT` | Client chọn nguyên biểu thức cột | Danh sách projection được duyệt | Không trả field nhạy cảm dù input đúng cú pháp |
| Entity, bảng, alias, join path | Nội suy tên từ request | Query/entity mapping tĩnh, allowlist | Input ngoài danh sách bị từ chối trước query |
| Native SQL | `text(...)`, `createNativeQuery(...)` cộng chuỗi | Parameter binding và fragment tĩnh | Quan sát SQL cuối và bound parameters |
| `IN` nhiều giá trị | Ghép một dãy literal thành chuỗi | List parameter/expanding bind phù hợp | Item chứa ký tự đặc biệt vẫn là giá trị |
| `LIKE` / tìm kiếm pattern | Input tác động wildcard | Quy định search semantics, binding và xử lý wildcard phù hợp | Kiểm thử `%`, `_` theo yêu cầu nghiệp vụ |
| Bulk update/delete | Điều kiện `WHERE` do input điều khiển | Bound values, scope tenant, transaction | Đếm bản ghi sửa/xóa chính xác |
| Saved filter / report definition | Cấu hình truy vấn do người dùng lưu | DSL có schema/allowlist thay raw HQL | Kiểm thử second-order |
| Error/observability | Trả hoặc log nguyên lỗi ORM | Error boundary, log có kiểm soát | Không lộ schema, bind values hoặc secret |

**Lưu ý:** Một ORM có thể tự báo lỗi khi field không hợp lệ thay vì thực thi raw SQL. Điều đó **không thay thế** việc kiểm tra field nào được phép truy cập và không loại bỏ mọi rủi ro ở các API raw/native khác.

## 4. Quy trình kiểm thử theo lớp

### 4.1. Xác định hợp đồng và mô hình đe dọa

Trước khi thử, ghi lại các hành vi được phép:

- Ai được gọi API, trong phạm vi tenant nào?
- Client được phép lọc theo field nào, chọn thứ tự nào và xem những cột nào?
- Có cho phép raw filter, HQL/JPQL fragment hoặc native SQL không?
- Mảng ID, chuỗi tìm kiếm và số lượng điều kiện có giới hạn không?
- Database account được cấp những quyền nào?
- Nếu truy vấn thất bại, thông điệp lỗi nào được phép ra HTTP/GraphQL/UI/log?

Một API tìm kiếm chỉ cho lọc theo email có tập input hợp lệ khác với ứng dụng dành cho quản trị viên có ngôn ngữ truy vấn được phê duyệt. **Test case phải dựa trên hợp đồng**, không mặc định mọi dấu nháy trong tên là độc hại.

### 4.2. Static review — tìm nơi xây query

Rà soát các API ORM hoặc framework đang dùng, ví dụ:

- Java/Hibernate: `EntityManager.createQuery`, `createNativeQuery`, `Session.createQuery`, `@Query`, CriteriaBuilder, query builder nội bộ.
- Python/SQLAlchemy: `text`, `Session.execute`, `Connection.execute`, `where`, `order_by`, các API literal/raw fragment.
- Django ORM: `raw`, `extra` (ở hệ cũ), `RawSQL`, các API expression được ghép thủ công.
- Những hàm có tên như `buildWhere`, `buildSort`, `queryFromFilter`, `reportSql`, `dynamicPredicate`.

**Không kết luận một API nguy hiểm chỉ vì tên gọi.** Mở rộng đường dữ liệu để biết giá trị được bind hay trở thành một phần của cú pháp và liệu ORM/framework có bảo vệ đặc biệt gì.

### 4.3. Unit test — kiểm tra chính sách lựa chọn

Test allowlist, schema, giới hạn độ dài, kiểm tra kiểu, duplicate parameter và cách dựng fragment cố định. Những test này nhanh nhưng chưa chứng minh query chạy đúng trên database.

### 4.4. Integration test — kiểm tra hành vi thật

Dùng database thử nghiệm được phép, dữ liệu mẫu của nhiều tenant và driver/phiên bản tương thích production. Tạo các ca hợp lệ, giá trị chứa dấu nháy, lựa chọn cấu trúc ngoài chính sách và tình huống lỗi. Quan sát kết quả, số bản ghi bị thay đổi và quyền dữ liệu.

### 4.5. Regression và quan sát

Đảm bảo mỗi lỗi phát hiện được chuyển thành test tự động. Theo dõi bản thay đổi có thêm raw query, literal expression, endpoint mới hoặc mở rộng projection. Không bật logging raw SQL chứa secret trong production chỉ để kiểm thử.

## 5. HQL/JPQL: ví dụ nguy hiểm và cách sửa

### 5.1. HQL/JPQL được nối từ dữ liệu người dùng

Ví dụ Java (chỉ minh họa điều **không nên** làm):

```java
String email = request.getParameter("email");

// Không an toàn: email bị ghép vào cú pháp JPQL/HQL.
String jpql = "select u from AppUser u where u.email = '" + email + "'";
List<AppUser> users = entityManager
    .createQuery(jpql, AppUser.class)
    .getResultList();
```

Chuỗi được truyền vào `createQuery` là **ngôn ngữ truy vấn**, không phải giá trị dữ liệu. Nếu input có dấu nháy hoặc toán tử, parser HQL/JPQL có thể diễn giải cấu trúc ngoài ý định.

### 5.2. Parameter binding

```java
String email = request.getParameter("email");

List<AppUser> users = entityManager.createQuery(
        "select u from AppUser u where u.email = :email",
        AppUser.class
    )
    .setParameter("email", email)
    .getResultList();
```

Tên entity `AppUser` và thuộc tính `email` là **cú pháp cố định** do code định nghĩa; `email` từ request được bind làm **giá trị**.

Cách kiểm thử trọng tâm:

1. Lưu các bản ghi thử hợp lệ với email đặc biệt, có hoặc không có dấu nháy.
2. Tìm chính xác email, đối chiếu với một truy vấn tham số hóa tương đương.
3. Gửi một chuỗi test có dạng giống cú pháp SQL/HQL; kết quả phải được tìm như **giá trị nguyên văn**, không nới rộng truy vấn.
4. Đảm bảo request sai không làm lộ HQL text, tên entity, tên bảng hoặc stack trace.

**Không cần dựa vào việc engine trả lỗi cú pháp** để chứng minh an toàn. Một truy vấn có lỗi parser không tự chứng minh sự tồn tại hay mức độ khai thác của SQLi; dùng kiểm thử hành vi và review cách dựng query.

## 6. HQL động: map sort key sang hằng số

Trong HQL/JPQL, placeholder không thay thế tên thuộc tính, tên entity hoặc từ khóa sắp xếp theo cách thông thường. Không dùng:

```java
// Không an toàn: client có thể đưa biểu thức HQL tùy ý.
String sort = request.getParameter("sort");
String hql = "select u from AppUser u order by " + sort;
```

Thay bằng bảng lựa chọn cố định:

```java
import jakarta.persistence.EntityManager;
import java.util.List;
import java.util.Map;

public final class UserQueryService {
    private static final Map<String, String> SORTS = Map.of(
        "name", "u.displayName",
        "created", "u.createdAt"
    );

    private final EntityManager em;

    public UserQueryService(EntityManager em) {
        this.em = em;
    }

    public List<AppUser> search(long tenantId, String email, String sortKey) {
        if (tenantId <= 0 || email == null || email.length() > 254) {
            throw new IllegalArgumentException("Thông tin tìm kiếm không hợp lệ");
        }

        // sortKey là lựa chọn của client; value trong map là HQL do code duyệt.
        String sort = SORTS.get(sortKey);
        if (sort == null) {
            throw new IllegalArgumentException("Cách sắp xếp không hợp lệ");
        }

        String hql =
            "select u from AppUser u " +
            "where u.tenantId = :tenantId and u.email = :email " +
            "order by " + sort + " asc, u.id asc";

        return em.createQuery(hql, AppUser.class)
            .setParameter("tenantId", tenantId)
            .setParameter("email", email)
            .setMaxResults(100)
            .getResultList();
    }
}
```

Ở đây phần cú pháp thay đổi chỉ đến từ hai hằng số đã được kiểm soát. Input không thể gửi nguyên `u.passwordHash` hoặc biểu thức khác làm khóa sort.

**Điều kiện tiên quyết:** `tenantId` phải do ngữ cảnh đăng nhập đã xác thực xác định, không lấy tùy ý từ tham số client. `AppUser` là entity minh họa có các thuộc tính `tenantId`, `email`, `displayName`, `createdAt` và `id` tương ứng. Hợp đồng cho phép tìm user theo email và trả entity cần được rà soát quyền dữ liệu.

### Một sai lầm thường thấy

```java
// Không phải cách parameter hóa tên thuộc tính.
"select u from AppUser u order by :sort"
```

Một bind parameter ở đây biểu diễn **giá trị**, không có nghĩa “hãy lấy nội dung chuỗi làm path đến thuộc tính”. Cách hỗ trợ động đúng là map vào các path có sẵn hoặc dùng Criteria API với những thuộc tính được phê duyệt.

## 7. JPA Criteria API: typed predicate và rủi ro còn lại

Criteria API cho phép tạo truy vấn thông qua object thay vì ghép chuỗi JPQL. So sánh giá trị bằng predicate có cấu trúc thường an toàn hơn cách tự nối HQL:

```java
import jakarta.persistence.criteria.CriteriaBuilder;
import jakarta.persistence.criteria.CriteriaQuery;
import jakarta.persistence.criteria.ParameterExpression;
import jakarta.persistence.criteria.Root;

CriteriaBuilder cb = entityManager.getCriteriaBuilder();
CriteriaQuery<AppUser> query = cb.createQuery(AppUser.class);
Root<AppUser> root = query.from(AppUser.class);

ParameterExpression<String> emailParam =
    cb.parameter(String.class, "email");

query.select(root).where(
    cb.and(
        cb.equal(root.get("tenantId"), tenantIdFromPrincipal),
        cb.equal(root.get("email"), emailParam)
    )
);

List<AppUser> result = entityManager.createQuery(query)
    .setParameter("email", emailFromRequest)
    .setMaxResults(100)
    .getResultList();
```

Bộ predicate do code tạo; giá trị `emailFromRequest` không trở thành chuỗi HQL. Tên thuộc tính trong `root.get("email")` là **hằng số từ code**.

Nhưng Criteria API **không tự bảo đảm quyền của client được chọn field**. Nếu code gọi `root.get(userSuppliedField)` mà không kiểm tra, dù ORM có thể từ chối tên không tồn tại, người dùng vẫn có thể yêu cầu lọc/sort theo một thuộc tính có thật nhưng không được phép.

### Map lựa chọn trước khi dựng Criteria

```java
String selected = switch (sortKey) {
    case "name" -> "displayName";
    case "created" -> "createdAt";
    default -> throw new IllegalArgumentException("sort không hợp lệ");
};

// selected chỉ là tên thuộc tính do code cung cấp.
query.orderBy(cb.asc(root.get(selected)), cb.asc(root.get("id")));
```

Với dự án hỗ trợ static metamodel, có thể dùng các thuộc tính của metamodel thay cho tên chuỗi để tăng khả năng kiểm tra tại compile time. Dù vậy, điều kiện **authorization**, kiểm tra kiểu và giới hạn dữ liệu vẫn cần được thiết kế độc lập.

## 8. ORM vẫn có lối thoát "raw": native SQL và literal fragments

Một ứng dụng sử dụng ORM nhưng có thể gọi native SQL:

```java
// Không an toàn: raw SQL tạo bằng nối chuỗi.
String sql = "SELECT id FROM users WHERE email = '" + email + "'";
var rows = entityManager.createNativeQuery(sql).getResultList();
```

Đúng hơn:

```java
var rows = entityManager.createNativeQuery(
        "SELECT id FROM users WHERE email = :email"
    )
    .setParameter("email", email)
    .getResultList();
```

**Cú pháp binding cho native query** có thể khác giữa các provider và driver; ví dụ named parameter cần được kiểm tra với provider đang dùng. Thực tế test phải chạy trên stack production-compatible.

Ở SQLAlchemy, anti-pattern tương tự có thể xảy ra khi ứng dụng tạo raw SQL bằng string interpolation rồi đưa vào `text`:

```python
# Không an toàn: chuỗi bên ngoài trở thành cú pháp raw SQL.
stmt = text("SELECT id FROM users WHERE email = '" + email + "'")
session.execute(stmt)
```

Nên dùng:

```python
from sqlalchemy import text

stmt = text("SELECT id FROM users WHERE email = :email")
rows = session.execute(stmt, {"email": email}).all()
```

**Từ khóa `text` không làm câu query tự an toàn**: nó chỉ tạo một đối tượng SQL text. Phải dùng bind parameter cho giá trị, và giữ các phần cấu trúc trong code hoặc được chọn từ allowlist.

Ngoài raw query, các API như SQL literal expression, câu lệnh text trong `order_by`, hoặc custom query generator cần được review riêng. Đừng suy luận an toàn chỉ từ việc ứng dụng gọi qua `Session` hoặc `EntityManager`.

## 9. SQLAlchemy 2.x: ví dụ tích hợp kiểm thử bằng SQLite

Ví dụ bên dưới minh họa một bộ test tự chứa ở mức model/repository. Các câu truy vấn sử dụng **SQLAlchemy expression API**, không nối input vào SQL string. Đây là mẫu kiểm thử khi dùng SQLAlchemy 2.x, không phải bộ test áp dụng y nguyên cho mọi ORM.

### 9.1. Model và repository an toàn

```python
from sqlalchemy import Integer, String, create_engine, select
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

class Base(DeclarativeBase):
    pass

class Customer(Base):
    __tablename__ = "customers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tenant_id: Mapped[int] = mapped_column(Integer, nullable=False)
    email: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(200), nullable=False)

SORT_FIELDS = {
    "name": Customer.display_name,
    "id": Customer.id,
}

def find_customers(
    session: Session,
    *,
    tenant_id: int,
    email: str | None = None,
    sort: str = "name",
) -> list[Customer]:
    if type(tenant_id) is not int or tenant_id <= 0:
        raise ValueError("tenant_id không hợp lệ")
    if email is not None and (
        not isinstance(email, str) or len(email) > 254
    ):
        raise ValueError("email không hợp lệ")
    if not isinstance(sort, str) or sort not in SORT_FIELDS:
        raise ValueError("sort không hợp lệ")

    statement = select(Customer).where(Customer.tenant_id == tenant_id)
    if email is not None:
        statement = statement.where(Customer.email == email)

    statement = statement.order_by(SORT_FIELDS[sort].asc(), Customer.id.asc())
    return list(session.scalars(statement))
```

Trong SQLAlchemy, điều kiện `Customer.email == email` tạo biểu thức SQL và một giá trị để bind; `SORT_FIELDS` chứa **column expression do code quản lý**, không phải raw SQL từ người gọi.

**Giả định mô phỏng:** `tenant_id` được lấy từ danh tính đã xác thực trong production. Ở mẫu test, ta truyền nó trực tiếp để đo tính cô lập giữa các tenant. Một endpoint thực còn phải kiểm tra quyền truy xuất từng khách hàng và giới hạn số kết quả.

### 9.2. Fixture và test hành vi

```python
# Ví dụ test bằng pytest, dùng lại model/repository bên trên.
import pytest
from sqlalchemy.orm import Session

@pytest.fixture
def engine():
    db_engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(db_engine)
    with Session(db_engine) as session:
        session.add_all([
            Customer(
                id=1, tenant_id=10,
                email="alice@example.test", display_name="Alice"
            ),
            Customer(
                id=2, tenant_id=10,
                email="bob@example.test", display_name="Bob"
            ),
            Customer(
                id=3, tenant_id=20,
                email="alice@example.test", display_name="Other tenant"
            ),
        ])
        session.commit()

    yield db_engine
    db_engine.dispose()

def test_input_resembling_sql_is_literal_data(engine):
    candidate = "' OR '1'='1"
    with Session(engine) as session:
        rows = find_customers(session, tenant_id=10, email=candidate)
        assert rows == []

def test_tenant_scope_is_preserved(engine):
    with Session(engine) as session:
        rows = find_customers(
            session, tenant_id=10, email="alice@example.test"
        )
        assert [row.id for row in rows] == [1]

def test_sort_must_be_in_allowlist(engine):
    with Session(engine) as session:
        with pytest.raises(ValueError):
            find_customers(
                session, tenant_id=10, sort="name desc, secret"
            )

def test_valid_sort_returns_expected_order(engine):
    with Session(engine) as session:
        rows = find_customers(session, tenant_id=10, sort="name")
        assert [row.display_name for row in rows] == ["Alice", "Bob"]
```

Mục tiêu không phải chứng minh mọi ORM không có SQLi, mà chứng minh **một repository cụ thể** giữ các bất biến: input được xem là dữ liệu, sort chỉ từ allowlist, tenant scope không bị bỏ qua.

### 9.3. Kiểm tra câu SQL cuối và bind parameters

Khi cần xác minh sâu hơn, SQLAlchemy cung cấp event ở mức driver. Chỉ áp dụng trong **test**, với dữ liệu giả và listener ngắn hạn:

```python
from sqlalchemy import event
from sqlalchemy.orm import Session

def test_email_is_bound_not_interpolated(engine):
    candidate = "' OR '1'='1"
    observed = []

    def capture(conn, cursor, statement, parameters, context, executemany):
        observed.append((statement, parameters))

    event.listen(engine, "before_cursor_execute", capture)
    try:
        with Session(engine) as session:
            find_customers(session, tenant_id=10, email=candidate)
    finally:
        event.remove(engine, "before_cursor_execute", capture)

    assert observed, "Phải có truy vấn được thực thi"
    # Với SQLite dialect, email là một parameter, không nằm trong SQL text.
    assert all(candidate not in sql for sql, _ in observed)
    assert any(
        candidate in params
        for _, params in observed
        if isinstance(params, (tuple, list))
    )
```

Không dựa vào **chuỗi SQL đã render dạng literal** trong tài liệu debug để kết luận binding: nhiều ORM có chế độ hiển thị query với parameter đã thay bằng giá trị nhằm phục vụ ghi log, khác với cách truyền dữ liệu thực tế tới driver. Tốt hơn là kiểm tra **statement và parameters ở driver boundary** cùng với hành vi kết quả.

**Cảnh báo:** Listener/SQL logging có thể nhìn thấy dữ liệu nhạy cảm. Trong production, không bật cơ chế thu thập bind values đại trà; dùng test fixture giả, hạn chế log và xóa listener sau khi kiểm thử.

## 10. HQL `IN` và collection parameter

Batch query dễ phát sinh lỗi nếu code nối một danh sách ID thành câu HQL/SQL:

```java
// Không an toàn nếu chuỗi ID từ client đi thẳng vào HQL.
String idsCsv = request.getParameter("ids");
String hql = "select u from AppUser u where u.id in (" + idsCsv + ")";
```

Đúng hơn, parse IDs thành một collection với type và giới hạn:

```java
List<Long> ids = validatedIds; // Đã kiểm tra kiểu, không rỗng, max size.

List<AppUser> users = entityManager.createQuery(
        "select u from AppUser u " +
        "where u.tenantId = :tenantId and u.id in :ids",
        AppUser.class
    )
    .setParameter("tenantId", tenantIdFromPrincipal)
    .setParameter("ids", ids)
    .setMaxResults(100)
    .getResultList();
```

Hỗ trợ collection-valued parameters phụ thuộc provider và loại truy vấn; với Hibernate/JPA phổ biến cần kiểm chứng hành vi ở phiên bản đang dùng. Có thể dùng Criteria API `path.in(collection)` cho trường hợp tương ứng.

**Mảng rỗng** là một điểm cần test: nếu nghiệp vụ cho phép danh sách rỗng, thường nên trả kết quả rỗng hoặc từ chối rõ ràng, **không xóa `WHERE` rồi truy vấn toàn bảng**. Cần giới hạn cả số phần tử, độ dài mỗi phần tử và số query phát sinh khi ORM thực thi batch.

## 11. `LIKE`: parameterization không tự vô hiệu hóa wildcard

Một giá trị bind cho `LIKE` vẫn có ngữ nghĩa **pattern**. Ví dụ `%` và `_` có thể là wildcard theo quy tắc database.

```java
var query = entityManager.createQuery(
    "select u from AppUser u where u.displayName like :pattern",
    AppUser.class
);
query.setParameter("pattern", userSearch);
```

Điều này tránh việc `userSearch` thay đổi **cú pháp HQL**, nhưng nếu nghiệp vụ muốn tìm **chuỗi nguyên văn**, các wildcard cần được xử lý theo hợp đồng và ngữ nghĩa DB/provider đang dùng.

Ca kiểm thử nên phân biệt:

- **Tìm chính xác:** dùng so sánh `=`/`equal` nếu phù hợp, không phải `LIKE`.
- **Tìm tiền tố/chứa:** ứng dụng chủ động tạo pattern từ giá trị đã xử lý và dùng cơ chế escape wildcard đúng database.
- **Hạn chế hiệu năng:** pattern bắt đầu bằng wildcard có thể làm query rất đắt; kiểm soát giới hạn và index.

Không nhầm **wildcard semantics** với SQL injection: giá trị có wildcard được bind vẫn không phải đoạn SQL tùy ý.

## 12. Dynamic field/operator/projection: test allowlist thay vì "escape tên"

Khi client được chọn tiêu chí lọc:

```json
{"field":"email","operator":"eq","value":"alice@example.test"}
```

Server nên ánh xạ cặp `(field, operator)` sang biểu thức ORM cố định:

```python
FIELD_OPERATORS = {
    ("email", "eq"): lambda value: Customer.email == value,
    ("id", "eq"): lambda value: Customer.id == value,
}

def build_filter(field, operator, value):
    if not isinstance(field, str) or not isinstance(operator, str):
        raise ValueError("Tên tiêu chí không hợp lệ")
    build_predicate = FIELD_OPERATORS.get((field, operator))
    if build_predicate is None:
        raise ValueError("Bộ lọc không được hỗ trợ")
    return build_predicate(value)
```

Đoạn trên chỉ minh họa map; tầng gọi phải kiểm tra **kiểu của `value` theo field** (ID số nguyên, email chuỗi), quyền tenant và giới hạn truy vấn. Không đưa nguyên field vào raw `text` hoặc nhận toán tử tùy ý từ JSON để gắn trực tiếp vào HQL.

Projection cũng vậy: chọn một bộ field trả về **đã được phê duyệt**; không cho request tự liệt kê mọi thuộc tính entity, nhất là password hash, token, metadata riêng hoặc field chỉ dành cho quản trị viên.

### Test ví dụ cho chọn field

```python
import pytest

@pytest.mark.parametrize("field,operator", [
    ("secret", "eq"),
    ("email DESC", "eq"),
    ("email", "unknown"),
    ("id", "between"),
])
def test_unapproved_field_operator_is_rejected(field, operator):
    with pytest.raises(ValueError):
        build_filter(field, operator, "value")
```

Test tích hợp cũng phải kiểm chứng query **không lộ field nhạy cảm** dù một API ORM vẫn nhận diện được tên thuộc tính đó.

## 13. Bulk update/delete: test tác động thực, không chỉ response

ORM thường hỗ trợ update/delete hàng loạt, có thể bỏ qua một số cơ chế xử lý từng entity tùy framework. Kiểm thử phải xác nhận **số bản ghi tác động** và **phạm vi quyền**, chứ không chỉ HTTP 200.

```java
int updated = entityManager.createQuery(
        "update AppUser u " +
        "set u.status = :newStatus " +
        "where u.tenantId = :tenantId and u.id = :userId"
    )
    .setParameter("newStatus", newStatus)
    .setParameter("tenantId", tenantIdFromPrincipal)
    .setParameter("userId", userId)
    .executeUpdate();
```

Ở đây HQL structure cố định và giá trị được bind, nhưng ứng dụng vẫn phải đảm bảo người gọi được quyền sửa `userId`. Trước khi khẳng định an toàn, tạo dữ liệu mẫu gồm bản ghi thuộc tenant hiện tại và tenant khác, chạy thao tác hợp lệ rồi kiểm tra **bản ghi ngoài quyền không đổi**.

Các test cần có:

1. Chỉ bản ghi dự kiến được cập nhật/xóa.
2. Tham số có ký tự bất thường không thay đổi điều kiện `WHERE`.
3. Trường hợp ID không tồn tại/ngoài quyền không sửa dữ liệu khác.
4. Không có fallback "không filter" khi list rỗng hoặc điều kiện sai.
5. Transaction rollback, concurrency và idempotency được xử lý theo hợp đồng nghiệp vụ.

Không dùng destructive test trên database thật ngoài phạm vi cho phép.

## 14. Second-order ORM injection: dữ liệu lưu lại không tự đáng tin

Một trường tìm kiếm hoặc sort rule có thể được **lưu an toàn** vào database rồi một tác vụ nền dùng nó để tạo truy vấn sau:

```text
Người dùng tạo bộ lọc lưu sẵn
    ↓
ORM INSERT dùng parameter binding (an toàn ở lần ghi)
    ↓
Database lưu giá trị filter/sort
    ↓
Worker tải cấu hình ra
    ↓
Nối filter trực tiếp vào HQL/raw SQL (nguy hiểm)
```

Điểm lỗi xảy ra **ở lần sử dụng sau**, không nhất thiết ở lệnh INSERT ban đầu.

Cách kiểm thử:

- Tạo saved filter bằng API hợp lệ với dữ liệu mẫu có ký tự đặc biệt.
- Kích hoạt báo cáo/tác vụ nền sử dụng saved filter.
- Xác nhận thành phần xử lý lại dùng **typed schema, allowlist và bound values**.
- Kiểm tra kết quả đúng tenant, không sửa/xuất dữ liệu ngoài quyền, không trả raw HQL/SQL trong trạng thái job.

Nếu một ứng dụng cho lưu **đoạn HQL tự do** để thực thi sau, đó là tính năng cấp quyền thực thi truy vấn và phải có thiết kế phân quyền, giới hạn ngôn ngữ, sandbox, ngân sách và review riêng. Không thể xem nó như một chuỗi dữ liệu thông thường đã "được làm sạch".

## 15. Những kênh quan sát có thể làm lộ ORM injection

Lỗi ORM thường chảy qua nhiều lớp:

| Kênh | Nguy cơ | Kiểm tra cần làm |
| --- | --- | --- |
| HTTP/REST | Raw exception `QuerySyntaxException`, SQL text hoặc stack trace | Response công khai chỉ chứa mã lỗi ổn định |
| GraphQL | `errors[].message` hoặc `extensions` chứa query/exception | Error masking theo framework |
| Log ORM | SQL statement và bind values | Ẩn/redact data nhạy cảm; kiểm soát cấu hình debug |
| Tracing/APM | `db.statement` và exception attributes | Quyền và chính sách telemetry |
| Tác vụ nền | Error string lưu vào job status | UI job không được hiển thị query/schema nội bộ |
| Export/report | Đưa exception vào CSV/PDF/HTML báo cáo | Không xuất stack trace hoặc token |
| Application UI | Render lỗi ORM không escape HTML | Thông điệp lỗi phù hợp và output encoding |

Với dữ liệu mẫu trong test, bạn có thể dùng một chuỗi marker vô hại để kiểm tra có bị ghi ra những nơi không mong muốn không. Tuy nhiên, **đừng bật log raw bind values trong production** rồi gọi đó là một bài test bảo mật.

**Ẩn lỗi là lớp bảo vệ riêng:** một ứng dụng trả 500 chung chung vẫn có thể có ORM injection qua **kết quả, thời gian, số hàng hoặc tác động cập nhật**. Kiểm thử không được dừng ở việc không nhìn thấy stack trace.

## 16. Dữ liệu kiểm thử: đại diện, có kiểm soát và không phá hoại

Một tập đầu vào nên bao gồm cả **trường hợp hợp lệ khó** và **trường hợp ngoài hợp đồng**.

| Nhóm input | Giá trị minh họa | Mục tiêu kiểm thử |
| --- | --- | --- |
| Giá trị bình thường | `alice@example.test` | Tính đúng đắn của tính năng |
| Dấu nháy trong giá trị | `O'Neil` | Không phá cú pháp HQL/SQL khi là dữ liệu |
| Chuỗi gợi cú pháp SQL | `' OR '1'='1` | Không mở rộng `WHERE` hoặc số hàng |
| Ký tự Unicode | `Nguyễn Thị A`, chuỗi kết hợp | Bảo toàn dữ liệu và so sánh đúng hợp đồng |
| Input rỗng/`null` | `""`, `null` | Ràng buộc min/type và không gây fallback toàn bảng |
| Chuỗi dài | Vượt giới hạn tìm kiếm | Từ chối trước truy vấn tốn tài nguyên |
| Sort ngoài allowlist | `name desc, secret` | Không được tạo fragment HQL mới |
| Field có thật nhưng ngoài quyền | `passwordHash` | Không được lọc/sort/projection nếu không cho phép |
| Pattern wildcard | `%` và `_` | Ngữ nghĩa `LIKE` đúng hợp đồng |
| Dãy ID dài | Hơn giới hạn batch | Không gây quá nhiều parameter/query |
| Mảng sai kiểu | Object thay vì danh sách ID | Không đi tới raw query |
| Dữ liệu lưu trước | Một saved filter chứa ký tự đặc biệt | Không trở thành HQL trong worker |

Payload có dạng SQL trong bảng dùng để **xác nhận dữ liệu giữ vai trò literal** ở môi trường test được phép. Không cần sử dụng payload truy xuất bí mật, thay đổi schema hay tác động hệ thống bên ngoài để chứng minh một test cơ bản thất bại.

## 17. Ma trận kiểm thử theo các mức độ

### Unit test

- Giá trị sort/field/operator ngoài allowlist bị từ chối.
- Schema loại bỏ input sai kiểu, quá dài, mảng vượt giới hạn.
- Giá trị trong map là ORM expression/hằng số do server định nghĩa, không nạp từ request.
- Không có default nguy hiểm khi bộ lọc rỗng hoặc giá trị `null`.
- Các trường hợp đã cho phép có hợp đồng rõ, không đột ngột đổi nghĩa vì normalization.

### Integration test

- Ký tự đặc biệt trong giá trị được bind và không làm thay đổi tập kết quả ngoài ý định.
- Tenant A không đọc/cập nhật/xóa dữ liệu của tenant B.
- Các lựa chọn sort hợp lệ tạo đúng thứ tự, các lựa chọn không hợp lệ không sinh query.
- Query bulk update/delete chỉ ảnh hưởng số bản ghi thuộc quyền.
- Saved filter qua luồng background không biến thành cú pháp HQL.
- Database lỗi không làm lộ tên schema, query hoặc bind values ra response.

### End-to-end / API test

- Tác nhân không đăng nhập hoặc sai role bị chặn trước truy vấn nhạy cảm.
- Trùng tham số hoặc JSON object sai schema không tạo hành vi khác giữa gateway và backend.
- GraphQL errors/REST errors/UI/job status nhất quán với chính sách che lỗi.
- Các hành động tạo report/export vẫn phân quyền theo tập dữ liệu cuối cùng.
- Rate limit, query timeout, page size và giới hạn concurrency hoạt động cho các bộ lọc hợp lệ nhưng tốn tài nguyên.

### Test môi trường production-like

- Xác nhận **database dialect thật** (ví dụ PostgreSQL, MySQL hoặc Oracle) đối với những phần phụ thuộc parser, `LIKE`, quoting và bind collection.
- Kiểm tra ORM/provider phiên bản được triển khai, vì HQL/JPQL và generated SQL có thể thay đổi theo version.
- Kiểm tra mapping entity, migration, index và các filter đa tenant ở đúng cấu hình.
- Chỉ dùng **dữ liệu mẫu** và quyền được cấp; tách không gian test khỏi dữ liệu người dùng thật.

## 18. Các sai lầm thường gặp khi kết luận

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| "Đã dùng Hibernate/ORM thì không thể có injection." | Raw HQL, JPQL, native SQL hoặc literal fragment vẫn có thể bị ghép input. |
| "Có `setParameter` ở đâu đó tức mọi phần query đều an toàn." | Chỉ các giá trị được bind mới được tách cú pháp; tên field/sort có thể vẫn nối chuỗi. |
| "`ORDER BY :sort` sẽ sắp theo cột người dùng chọn." | Bind parameter là giá trị, không biến chuỗi thành tên thuộc tính. |
| "Criteria API mặc nhiên kiểm tra quyền field." | Criteria giữ cấu trúc nhưng phải có allowlist và authorization riêng. |
| "Query chạy không báo lỗi nên không có SQLi." | Một truy vấn bị thay đổi logic có thể chạy thành công và lộ dữ liệu. |
| "Không lộ SQL error nên chắc chắn hết lỗ hổng." | Blind/logic/time-based inference có thể tồn tại; cần test hành vi. |
| "Từ database đọc ra thì an toàn." | Saved filter hoặc dữ liệu second-order vẫn là nguồn cần đánh giá. |
| "String test chứa dấu nháy đã chứng minh mọi query an toàn." | Cần rà soát mọi sink: raw query, sort, projection, bulk action, job. |
| "Không có injection thì không có rò dữ liệu." | Thiếu tenant scope hoặc field authorization vẫn là lỗ hổng. |
| "Đọc SQL string đã render là đủ xác minh parameter binding." | Chế độ debug có thể nội suy giá trị để hiển thị; cần xem API bind/driver behavior. |
| "Dùng SQLite in-memory thì đại diện mọi database." | Dialect/driver có khác biệt; test production-like là cần thiết. |
| "Thêm blacklist dấu `'`/`;` là cách sửa đúng." | Ưu tiên parameter binding và allowlist cấu trúc, không chặn ký tự hợp lệ tùy tiện. |

## 19. Tình huống tổng hợp: hệ thống quản lý đơn hàng đa tenant

Một dịch vụ có API lọc đơn hàng, phân trang và tạo báo cáo:

1. **Input:** `status`, `sort`, `direction`, `customerIds` và `fromDate` đến từ HTTP; báo cáo lưu sẵn có thể đến từ database hoặc queue.
2. **Validation:** kiểm tra type, enum, giới hạn mảng, range ngày và số tiêu chí lọc trước khi query.
3. **HQL/Criteria:** dùng entity/thuộc tính cố định; `status`, ID và thời gian được bind; sort key map sang thuộc tính được duyệt.
4. **Phân quyền:** `tenantId` lấy từ principal đã xác thực, kết quả và projection chỉ gồm trường được phép.
5. **Bulk action:** nếu cập nhật trạng thái nhiều đơn hàng, test trước/sau ở tenant A và tenant B, kiểm tra số bản ghi được sửa.
6. **Native query:** các màn hình hiệu năng cao dùng raw SQL vẫn parameterize values và có reviewer kiểm tra fragments động.
7. **Second-order:** worker tải báo cáo đã lưu nhưng chỉ giải mã theo schema DSL được phép, không đánh giá nguyên HQL string.
8. **Đầu ra:** API không lộ ORM exception; UI dùng output encoding, công cụ AI nhận bản ghi theo quyền và không coi text báo cáo là chỉ thị ưu tiên.
9. **Observability:** trace/query logging không xuất secret/bind values; có correlation ID và metric để xác định regression.
10. **CI:** unit test allowlist, integration test database thật, end-to-end test luồng báo cáo; thêm ca kiểm thử cho mỗi query mới hoặc lỗi đã phát hiện.

Mỗi lớp xử lý một rủi ro riêng. **ORM injection testing** phải nhìn xuyên từ **source → query construction → parser → database → quyền và kết quả**, không chỉ kiểm tra một endpoint trả lỗi gì khi gặp dấu nháy.

## 20. Checklist review một thay đổi ORM/HQL

Trước khi chấp nhận thay đổi code, hỏi:

- [ ] Có chỗ nào lấy request/config/DB value và nối vào HQL/JPQL/native SQL không?
- [ ] Mọi **giá trị dữ liệu** có được bind hoặc truyền qua typed ORM expression không?
- [ ] Tên field, entity, sort, operator, projection và join có phải là **hằng số/allowlist** do server kiểm soát?
- [ ] Query có kiểm tra **tenant/owner/role** từ principal đã xác thực thay vì tin input của client không?
- [ ] Có giới hạn page size, số ID, độ sâu bộ lọc và thời gian/chi phí truy vấn không?
- [ ] Bulk update/delete có test kiểm tra **số hàng bị ảnh hưởng** và transaction/rollback không?
- [ ] Saved filter, worker, job và report có tái dùng data như **cú pháp HQL** ở lần sau không?
- [ ] Test có ít nhất một trường hợp dữ liệu **đặc biệt nhưng hợp lệ** và một cấu trúc **ngoài allowlist** không?
- [ ] Có test database production-like và driver/provider tương ứng cho tính năng phụ thuộc dialect không?
- [ ] Response, log, APM và job status có che SQL/HQL/schema/parameters không?
- [ ] Khi một test thất bại, có thêm regression test và sửa ở **đường dựng query**, không chỉ ở thông báo lỗi không?

## 21. Ghi nhớ

**Kiểm thử ORM injection** không đồng nghĩa với "ném vài chuỗi độc vào form". Cần theo dõi **đường đi dữ liệu không tin cậy qua ORM/HQL/JPQL/native SQL**, phân biệt **giá trị bind** với **cú pháp truy vấn**, rồi xác minh kết quả và phạm vi hành động trên database thử nghiệm.

Ưu tiên **parameter binding**, **Criteria/typed query API**, **allowlist cho cấu trúc động**, **phân quyền tenant/field** và **kiểm thử nhiều cấp**. Kết hợp kiểm tra mã, unit test, integration test và regression test cho giá trị đặc biệt, sort/filter động, bulk action, saved query, error handling và giới hạn tài nguyên.

ORM là công cụ có thể giúp giảm lỗi injection, nhưng **chỉ an toàn khi ứng dụng không trao quyền tạo cú pháp thực thi cho nguồn dữ liệu không tin cậy**.
