# ORM log query: đọc đúng SQL/HQL để kiểm chứng phòng chống injection

## 1. Vì sao cần quan sát query do ORM sinh ra?

**ORM (Object–Relational Mapping)** ánh xạ đối tượng trong ứng dụng với bảng và bản ghi trong cơ sở dữ liệu. Thay vì tự viết toàn bộ SQL, lập trình viên có thể dùng Hibernate/JPA, SQLAlchemy, Django ORM hoặc query builder để tạo truy vấn. Với Hibernate, **HQL (Hibernate Query Language)** là ngôn ngữ truy vấn trên entity và thuộc tính của mô hình; **JPQL** là ngôn ngữ truy vấn chuẩn trong Jakarta Persistence. ORM sẽ chuyển những truy vấn đó thành câu SQL phù hợp database và driver.

**ORM log query** là việc quan sát có kiểm soát những câu truy vấn mà ORM/driver tạo và thực thi, đôi khi kèm thông tin về các tham số được bind, thời gian, kết quả hoặc lỗi. Log query giúp trả lời: *“Ứng dụng đã gửi cấu trúc truy vấn nào xuống database khi nhận input này?”*

Trong chương **ORM và HQL** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, câu hỏi quan trọng không phải “dùng ORM có tự an toàn không?”, mà là **dữ liệu không tin cậy có được truyền như giá trị, tách khỏi cú pháp HQL/JPQL/SQL và quyền truy cập tài nguyên hay không**. Điều này là một trường hợp cụ thể của nguyên tắc chống injection trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection: xác định **source → transformation → interpreter/sink**, rồi bảo vệ ranh giới dữ liệu và cú pháp.

Ví dụ hai đoạn mã sau có thể cùng được viết bằng API Hibernate, nhưng mức độ an toàn hoàn toàn khác:

~~~java
// KHÔNG AN TOÀN: input được nối vào cú pháp HQL.
String hql = "from CustomerEntity c where c.email = '" + inputEmail + "'";
List<CustomerEntity> rows =
    entityManager.createQuery(hql, CustomerEntity.class).getResultList();
~~~

~~~java
// AN TOÀN HƠN: HQL cố định, giá trị được bind riêng.
String hql = "from CustomerEntity c "
           + "where c.tenantId = :tenantId and c.email = :email";

List<CustomerEntity> rows = entityManager
    .createQuery(hql, CustomerEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("email", inputEmail)
    .setMaxResults(100)
    .getResultList();
~~~

Ở đoạn thứ hai, `inputEmail` không trở thành một mảnh HQL do chương trình lắp ghép. Việc có thêm `tenantId` chỉ an toàn về **quyền** nếu giá trị này được lấy từ phiên hoặc integration đã xác thực và có các kiểm tra tài nguyên cần thiết.

**Mục tiêu bài học:** biết bật và đọc query log đúng ngữ cảnh, phân biệt HQL/JPQL với SQL cuối cùng, nhận ra các lỗi nối chuỗi vẫn tồn tại trong ORM, bảo vệ dữ liệu nhạy cảm trong log, và dùng kiểm thử để xác minh cấu trúc truy vấn lẫn phạm vi quyền.

## 2. ORM có ít nhất ba lớp biểu diễn cần phân biệt

Để đọc log, trước tiên phải biết đang quan sát **biểu diễn nào**:

1. **Ý định ở tầng ứng dụng:** gọi repository, Criteria API, JPQL/HQL hay một truy vấn SQL tự viết.
2. **Câu SQL ORM tạo:** tên bảng/cột, join, điều kiện, phân trang, cách dùng placeholder và cú pháp theo dialect.
3. **Thao tác của driver/database:** tham số được bind, kiểu dữ liệu được chuyển đổi, statement được thực thi, thời gian chạy và kết quả.

~~~mermaid
flowchart TD
    A["Input không tin cậy<br/>HTTP / webhook / file / queue"] --> B["Validation + authorization"]
    B --> C["Repository / Criteria / HQL / JPQL"]
    C --> D["ORM translator<br/>entity → SQL dialect"]
    D --> E["SQL text + bind values"]
    E --> F["JDBC / DB driver"]
    F --> G["Database engine"]
    C -. "Application trace" .-> H["Quan sát có kiểm soát"]
    D -. "SQL log" .-> H
    E -. "Bind events (nhạy cảm)" .-> H
    G -. "Query metrics / DB audit" .-> H
~~~

Ví dụ minh họa, không phải log nguyên văn của một phiên bản Hibernate cụ thể:

~~~text
Application query:
  from CustomerEntity c
  where c.tenantId = :tenantId and c.email = :email

Generated SQL shape:
  select c.id, c.tenant_id, c.email
  from customers c
  where c.tenant_id = ? and c.email = ?

Bound parameter types:
  parameter 1: BIGINT
  parameter 2: VARCHAR
~~~

Các biểu diễn có thể khác nhau tùy **ORM, driver, dialect và chế độ logging**. Một số công cụ debug hiển thị câu SQL với giá trị đã được render để con người dễ đọc. **Chuỗi log đó không nhất thiết là chính xác bytes giao thức SQL được gửi xuống database**. Vì vậy, việc nhìn thấy một literal trong log chưa đủ kết luận đó là SQL injection, và nhìn thấy `?` cũng chưa đủ kết luận mọi đường query đều an toàn.

### 2.1. Những gì log chứng minh và không chứng minh

| Dấu hiệu | Có thể suy ra | Không thể tự suy ra |
| --- | --- | --- |
| Câu SQL có `?` hoặc `$1` | Có vị trí được biểu diễn như parameter | Mọi giá trị từ client đều được bind; không có fragment khác bị ghép |
| Log bind có kiểu `VARCHAR` | Driver/ORM đang xử lý một tham số dạng chuỗi | Tham số được phép truy cập tenant hoặc giá trị hợp lệ về nghiệp vụ |
| HQL text thay đổi theo nội dung request | Có thể có việc dựng cấu trúc truy vấn từ input | Mọi thay đổi đều là injection; filter tùy chọn có thể hợp lệ |
| SQL có `tenant_id = ?` | Có predicate tenant trong câu query được log | Tenant ID là nguồn đáng tin hoặc dấu ngoặc `AND/OR` bảo vệ đúng |
| Không thấy SQL log | Logger chưa bật, query chưa thực thi hoặc đường gọi khác | Không có truy vấn DB hay không có lỗ hổng |
| Query chạy nhanh và trả 0 record | Thao tác cụ thể chưa trả dữ liệu | Không thể có injection, bypass hoặc lỗi ở lần gọi khác |

Đọc log là **một phép quan sát**, không phải biện pháp chống injection. Biện pháp chính vẫn là API tạo query an toàn, parameter binding, allowlist các thành phần cấu trúc và authorization.

## 3. HQL/JPQL injection không khác nguyên nhân gốc với SQL injection

Một nhầm lẫn phổ biến là “HQL không phải SQL nên input nối chuỗi sẽ được ORM xử lý an toàn”. HQL/JPQL cũng có **ngữ pháp điều kiện, toán tử, hàm và cấu trúc truy vấn**. Khi đưa input vào văn bản HQL trước lúc parser chạy, lập trình viên đã tạo khả năng dữ liệu bị diễn giải như cú pháp.

### 3.1. Anti-pattern: ghép chuỗi vào HQL

~~~java
// Ví dụ lỗi: HQL được tạo từ text do client kiểm soát.
String hql = "select o from OrderEntity o where o.reference = '"
           + requestReference + "'";

List<OrderEntity> orders =
    entityManager.createQuery(hql, OrderEntity.class).getResultList();
~~~

Kể cả khi một số chuỗi dẫn đến lỗi parse HQL thay vì trả dữ liệu, cách làm vẫn sai kiến trúc: dữ liệu được đưa vào **trước bước phân tích cú pháp của HQL**. Chặn dấu nháy hoặc từ khóa bằng denylist là một cách vá thiếu bền vững, đồng thời có thể từ chối dữ liệu hợp lệ như tên `O'Brien`.

### 3.2. HQL có named parameter

~~~java
String hql = """
    select o
    from OrderEntity o
    where o.tenantId = :tenantId
      and o.reference = :reference
    """;

List<OrderEntity> orders = entityManager
    .createQuery(hql, OrderEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setParameter("reference", requestReference)
    .setMaxResults(100)
    .getResultList();
~~~

Tên entity/attribute trong HQL trên do server kiểm soát, còn `requestReference` được đặt vào một **value parameter**. Đây là điều cần xác nhận khi review log và code.

### 3.3. ORM có thể đi vòng qua HQL

Cùng một ứng dụng có thể có:

- `createQuery` dùng HQL/JPQL.
- `createNativeQuery` dùng SQL native.
- Criteria API hoặc Spring Data Specifications.
- Repository method tự sinh query.
- Bulk update/delete, named query hoặc stored procedure.
- Thư viện báo cáo sử dụng JDBC trực tiếp.

Nếu chỉ kiểm tra HQL log ở một service, có thể bỏ sót đường **native SQL** dùng dữ liệu từ cùng request. Mỗi sink SQL thực sự đều phải được tham số hóa và kiểm tra quyền.

## 4. Bật SQL log cho Hibernate/JPA trong môi trường kiểm thử

### 4.1. Hibernate 6 và Spring Boot

Với một ứng dụng Spring Boot dùng Hibernate 6 và hệ thống logging tương thích, ví dụ cấu hình `application.properties` dành cho **môi trường phát triển/kiểm thử**:

~~~properties
# Ghi lại câu SQL do Hibernate tạo, thường ở mức DEBUG.
logging.level.org.hibernate.SQL=DEBUG

# Hibernate 6: ghi thông tin bind parameter ở mức TRACE.
# Chỉ bật với dữ liệu giả, môi trường cô lập.
logging.level.org.hibernate.orm.jdbc.bind=TRACE

# Tùy chọn trình bày câu SQL dễ đọc hơn trong môi trường test.
spring.jpa.properties.hibernate.format_sql=true
~~~

**Không khuyến nghị bật `org.hibernate.orm.jdbc.bind=TRACE` đại trà ở production**, vì giá trị bound có thể chứa email, tên người dùng, token, dữ liệu hợp đồng, thông tin tài chính hoặc các bí mật khác.

Trong Hibernate 6, logger SQL thường là `org.hibernate.SQL` và logger bind liên quan `org.hibernate.orm.jdbc.bind`. Ở các dòng Hibernate cũ hơn, tên logger của việc bind có thể khác (ví dụ một số cấu hình Hibernate 5 sử dụng `org.hibernate.type.descriptor.sql.BasicBinder`). **Đối chiếu tài liệu và version Hibernate thực tế** trước khi suy luận rằng một logger “không in gì” nghĩa là không có binding.

### 4.2. Tại sao chỉ dùng `show_sql` chưa đủ?

Hibernate có các option như `hibernate.show_sql` / `spring.jpa.show-sql`. Chúng hữu ích để nhìn nhanh truy vấn nhưng thường **đẩy SQL trực tiếp ra console**, tách khỏi cơ chế log có level, cấu trúc, correlation và chính sách lưu trữ của ứng dụng.

So sánh:

| Cách quan sát | Lợi ích | Hạn chế |
| --- | --- | --- |
| `show_sql` | Nhìn nhanh SQL được sinh | Khó kiểm soát routing/retention và metadata; không tự chứng minh binding |
| `org.hibernate.SQL=DEBUG` | SQL đi qua logging framework | Log SQL thường không chứa toàn bộ thông tin bound values |
| Bind logger `TRACE` | Có thể theo dõi cách ORM bind giá trị và kiểu | Dễ lộ PII/secret; log rất lớn |
| DB-side query/audit metrics | Biết câu truy vấn đã chạy, thời gian, role hoặc tải | Cách đại diện query và parameter phụ thuộc database/config |
| Tracing/correlation của ứng dụng | Nối query với request/actor/route | Không tự xác định query có injection nếu thiếu code review |

**Không cần bật logging tham số thật để kiểm chứng parameter binding** trong production. Dùng dữ liệu tổng hợp tại test, công cụ quan sát query shape, kiểm thử behavior và code review là hướng phù hợp hơn.

### 4.3. Quy tắc khi bật logger

- Đọc **version cụ thể** của Hibernate/Spring Boot và cách cấu hình profile thực tế.
- Dùng **test profile** riêng, không đưa TRACE bind logging vào cấu hình production mặc định.
- Tránh lưu cả stack trace, statement với literal, secret và body request gốc không cần thiết.
- Bảo vệ file/console log và log aggregation bằng RBAC, retention và encryption phù hợp.
- Tắt hoặc hạ mức log sau thử nghiệm; đừng để cơ chế debug trở thành nguồn rò rỉ dữ liệu kéo dài.

## 5. Ví dụ đọc log: giá trị được bind hay bị ghép vào HQL?

Giả sử một request tìm email trong dữ liệu test có giá trị:

~~~text
O'Brien@example.test
~~~

Nếu dùng HQL an toàn với `:email`, dạng SQL quan sát có thể như sau (minh họa, không phải định dạng log chuẩn):

~~~text
SQL shape:
  SELECT id, email
  FROM customers
  WHERE tenant_id = ? AND email = ?

Bind metadata:
  1 -> BIGINT
  2 -> VARCHAR
~~~

Trong môi trường test có thể bật bind TRACE để kiểm tra thứ tự và kiểu tham số, nhưng **không nên chép giá trị thật của khách hàng vào tài liệu, screenshot hoặc ticket**. Các dấu hỏi hay tên tham số giúp phân tích phần cấu trúc query.

Nếu code nối email vào HQL, SQL/HQL shape sẽ phụ thuộc trực tiếp cách chuỗi được lắp vào truy vấn. Có thể dẫn đến lỗi parser khi gặp dấu nháy, hoặc điều kiện khác ý định. Dấu hiệu quan trọng để điều tra không phải “log có dấu nháy”, mà là **đường code nào tạo câu query từ input**.

### 5.1. Quy trình xác nhận khi nghi ngờ injection

1. Tìm **request handler, repository và nơi tạo query** theo trace ID hoặc test case.
2. Phân biệt HQL/JPQL, SQL native và Criteria API; đọc method đúng phiên bản.
3. Kiểm tra phần text query: có nối chuỗi, f-string/interpolation, raw fragments hay không?
4. Kiểm tra các biến input: có nằm trong `setParameter`, `bindparam`, setter kiểu dữ liệu hoặc API binding tương ứng không?
5. Xem điều kiện `tenant_id`, quyền đọc/ghi và các dấu ngoặc `AND/OR` đã đúng chưa.
6. Chạy **test tích hợp** với giá trị dấu câu vô hại, trường hợp nhiều tenant và query có filter động.
7. Xác nhận hành vi database; chỉ dùng log như một nguồn bằng chứng cùng code và kết quả.

Một logger chỉ in SQL sau khi ORM **format cho mục đích debug** có thể chèn/biểu diễn giá trị khác với giao thức thực thi. Khi không rõ, đọc tài liệu của logger/driver hoặc quan sát qua test xác nhận query shape và binding.

## 6. Query logging với SQLAlchemy: phân biệt echo và logging tham số

Trong Python, SQLAlchemy có thể log thông tin SQL bằng engine logging hoặc option `echo`. Một ví dụ **chỉ dùng tại máy phát triển có dữ liệu giả**:

~~~python
from sqlalchemy import create_engine

engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    echo=True,               # Bật log câu SQL phục vụ debug.
    hide_parameters=True,    # Che giá trị bind trong log SQLAlchemy.
)
~~~

`hide_parameters=True` là một cơ chế giảm lộ tham số trong những log/ngoại lệ do SQLAlchemy quản lý, **không phải cam kết mọi logger của driver, plugin, ứng dụng hoặc database sẽ che cùng dữ liệu**. `echo=True` thường rất ồn, nên cần cấu hình level và phạm vi khi áp dụng ở hệ thống thực tế.

Ví dụ SQLAlchemy Core dùng named parameters:

~~~python
from sqlalchemy import text

def load_customer(connection, trusted_tenant_id, email):
    stmt = text("""
        SELECT id, email
        FROM customers
        WHERE tenant_id = :tenant_id AND email = :email
    """)
    return connection.execute(
        stmt,
        {"tenant_id": trusted_tenant_id, "email": email},
    ).fetchall()
~~~

Input email và tenant ID ở đây là *bound values*, không được nội suy vào chuỗi `text()`.

### 6.1. Những đường gọi SQLAlchemy vẫn cần review

~~~python
# Không an toàn: SQL text được xây bằng nội suy trước khi gọi ORM.
stmt = text(f"SELECT id FROM customers WHERE email = '{input_email}'")
~~~

~~~python
# An toàn hơn: SQL structure cố định, bind dữ liệu riêng.
stmt = text("SELECT id FROM customers WHERE email = :email")
rows = connection.execute(stmt, {"email": input_email}).fetchall()
~~~

SQLAlchemy ORM, `select()`, `where()` và column expressions thường giúp biểu diễn cấu trúc truy vấn, nhưng các shortcut như SQL `text()` với string dựng thủ công vẫn có thể gây injection. Tương tự Hibernate, **có ORM không phải bằng chứng mọi nơi dùng ORM đều an toàn**.

### 6.2. SQL log không phản ánh toàn bộ query lifecycle

SQLAlchemy có thể dùng lazy loading, caching, flush trong transaction hoặc batch execution. Vì vậy, một method đọc object chưa chắc lập tức thực thi câu SQL bạn kỳ vọng; và cùng một thao tác nghiệp vụ có thể tạo nhiều câu SQL. Cần kiểm tra **thời điểm truy vấn thực sự chạy**, đối chiếu request ID và kiểm thử với database.

## 7. Các ORM khác: cùng nguyên tắc, khác cơ chế log

Tên logger và dạng log thay đổi theo framework. Ví dụ:

| Stack | Điểm cần đọc trong docs | Nguy cơ hiểu sai |
| --- | --- | --- |
| **Hibernate/JPA** | `org.hibernate.SQL`, bind logger theo version; `show_sql` | Chỉ thấy SQL không có nghĩa đã thấy binding |
| **SQLAlchemy** | Engine logging, `echo`, `hide_parameters` và driver adapter | Logger khác hoặc plugin vẫn có thể in tham số |
| **Django ORM** | `django.db.backends` logger, DEBUG/query inspection phù hợp môi trường | Log query có thể được render thành SQL chứa giá trị, không phải bằng chứng wire-level binding |
| **TypeORM** | Config `logging`, query/error logging, custom logger | Log có thể chứa SQL, params hoặc error payload nhạy cảm |
| **Prisma** | Query log levels, event-based logging, adapter/runtime | Khả năng lộ params và định dạng có thể khác tùy phiên bản |
| **JDBC/driver trực tiếp** | Driver trace, statement timing và parameter API | ORM logger không bao phủ những câu SQL đi vòng qua ORM |

Ví dụ với Django, các cơ chế quan sát query có thể chịu ảnh hưởng của `DEBUG`, backend và config logging. Đừng bật debug/query log chứa SQL với dữ liệu thật chỉ để kiểm tra injection; dùng dữ liệu test và đối chiếu cách Django query API truyền tham số.

**Quy tắc chung:** chọn đúng tài liệu của **phiên bản ORM, driver và integration** đang chạy. Nếu dự án có nhiều data-access stack, một logger không thể bao phủ mọi đường truy vấn.

## 8. Khi log SQL có giá trị thật: rủi ro rò rỉ dữ liệu

Query log có thể là **nguồn dữ liệu nhạy cảm**. Parameter logging hoặc SQL được format để debug có thể chứa:

- Email, số điện thoại, tên và địa chỉ của khách hàng.
- Token xác nhận, API key, thông tin nhận dạng hoặc giá trị bí mật bị đưa sai vào query.
- Nội dung bình luận, ticket, mô tả y tế/tài chính, dữ liệu được xem là bí mật của tenant.
- Điều kiện truy vấn tiết lộ ID tài khoản hoặc hành vi người dùng.
- Dữ liệu từ webhook, CSV import hoặc kết quả AI mà người vận hành không cần biết nguyên văn.

Ví dụ **không nên** tạo log nghiệp vụ như sau:

~~~python
# Anti-pattern: ghép thông tin cá nhân và token vào log.
logger.debug("Searching email=%s token=%s", customer_email, reset_token)
~~~

Tốt hơn, log **metadata tối thiểu** phục vụ điều tra:

~~~python
logger.info(
    "repository_search",
    extra={
        "query_id": "customer.by_email.v2",
        "trace_id": trace_id,
        "outcome": "completed",
        "row_count": row_count,
        "duration_ms": duration_ms,
    },
)
~~~

Đoạn trên giả định các trường `trace_id`, `row_count` và `duration_ms` đã được hệ thống tính toán phù hợp. Chúng không nên chứa nguyên dữ liệu người dùng; `trace_id` phải là định danh quan sát, không phải secret hoặc token xác thực.

### 8.1. Thiết kế logging cho production

| Mục đích | Dữ liệu nên ưu tiên | Tránh khi không thực sự cần |
| --- | --- | --- |
| Debug hiệu năng | Query ID/fingerprint, duration, row count, DB role | Full parameter values và payload khách hàng |
| Truy vết nghiệp vụ | Trace/correlation ID, tên operation, actor ID ít nhạy cảm | Raw SQL chứa PII và stack trace không lọc |
| Phát hiện injection | Số lỗi parse/bind, loại endpoint, request context tối thiểu | Ghi lại toàn bộ nội dung tấn công vào bảng log chung |
| Tuân thủ/audit | Ai thực hiện thao tác gì, lúc nào, ở tài nguyên nào theo chính sách | Secret, thông tin ngoài mục tiêu audit |
| Test an toàn | Query shape + dummy parameters; DB fixture giả | Dữ liệu production copy nguyên trạng |

Nếu cần theo dõi **query fingerprint**, nên tạo từ cấu trúc truy vấn đã chuẩn hóa, không chỉ áp regex tự viết lên câu SQL có literal vì cách này dễ bỏ sót dữ liệu nhạy cảm hoặc nhận diện sai cú pháp. Có thể dùng chức năng thống kê truy vấn của database/APM với chính sách xử lý và lưu trữ phù hợp.

### 8.2. Các biện pháp bảo vệ log

- Hạn chế truy cập log bằng **least privilege**; kiểm soát ai có thể xem bind values.
- Cấu hình retention, mã hóa khi lưu và khi truyền, xóa dữ liệu hết hạn.
- Dùng môi trường staging có **synthetic data**, tránh lộ dữ liệu thật vào ticket/screenshot.
- Kiểm soát cách exception, tracing instrumentation và driver-level logging ghi các tham số.
- Không chuyển toàn bộ raw log chứa PII sang LLM/AI agent nếu không có đánh giá quyền, mục đích và bảo vệ phù hợp.
- Xem bản thân log là dữ liệu có thể chứa text không đáng tin; khi hiển thị trên dashboard, cần output encoding để tránh **stored XSS**.
- Các phần logger như console/file/appender và hệ thống thu thập trung tâm cần được kiểm tra riêng, không chỉ config ORM.

**Đừng chọn giữa bảo mật và khả năng quan sát như hai điều đối lập.** Thường có thể giữ query shape, metric và trace ID mà không cần giữ literal giá trị nhạy cảm.

## 9. Query log và SQL injection: những tín hiệu nên tìm

Một hoạt động review có thể dùng bảng sau:

| Quan sát | Giả thuyết cần kiểm tra | Hành động tiếp theo |
| --- | --- | --- |
| Query text thay đổi theo email nhập | Có thể đang nối input vào SQL/HQL | Xem code build query; thay bằng named parameters |
| Có `:email` trong JPQL/HQL source | Có ý định bind value | Xem `setParameter` và đường gọi thực tế |
| SQL log có placeholder `?` | Có param slots ở SQL sinh ra | Kiểm tra các fragment còn lại và quyền tenant |
| Lỗi parser HQL khi nhập dấu nháy trong form | Dấu nháy có thể đã vào cú pháp HQL | Reproduce trên test, tìm chỗ nối chuỗi |
| `ORDER BY` thay theo request | Có khả năng identifier/keyword động | Xác nhận mapping allowlist hoặc Criteria column objects |
| `OR` xuất hiện ngoài predicate tenant | Có thể lỗi ưu tiên logic và authorization | Kiểm thử nhiều tenant, sửa nhóm điều kiện |
| `LIKE` trả quá nhiều bản ghi | Wildcard semantics hoặc thiếu giới hạn | Escape literal pattern nếu hợp đồng yêu cầu, giới hạn kết quả |
| Nhiều query cho một màn hình | Lazy loading hoặc N+1; không nhất thiết injection | Kiểm tra fetch plan, joins, metrics |
| Log có values thật | Rò rỉ thông tin qua logging | Hạ level, che tham số, rà soát nơi thu thập |
| Không có SQL log khi test | Query cache/lazy path/logger chưa đúng | Đảm bảo query thực thi, đúng logger/dialect |

**Không được kết luận lỗ hổng chỉ từ một log line.** Log phục vụ điều tra; code path, cấu hình phiên bản, cơ chế bind và kết quả test mới đủ cơ sở đánh giá.

## 10. Dynamic HQL: log và review các phần cấu trúc thay đổi

Có những yêu cầu buộc truy vấn thay đổi cấu trúc, ví dụ người dùng chọn cột sắp xếp. Placeholder thường chỉ bind **giá trị**, không thể tùy ý thay tên entity, thuộc tính, keyword `ASC` hay `DESC`.

### 10.1. Anti-pattern

~~~java
// Nguy hiểm: requestSort có thể trở thành mảnh cú pháp HQL.
String hql = "select c from CustomerEntity c order by " + requestSort;
~~~

Một log query có thể cho thấy phần `ORDER BY` thay đổi theo request, nhưng phải xem **nguồn của fragment đó** trước khi kết luận. Nếu nó là chuỗi raw từ request, ranh giới không được bảo vệ.

### 10.2. Mapping allowlist

~~~java
Map<String, String> SORT_FIELDS = Map.of(
    "name", "c.name",
    "created", "c.createdAt",
    "id", "c.id"
);

String orderField = SORT_FIELDS.get(requestSort);
if (orderField == null) {
    throw new IllegalArgumentException("Unsupported sort field");
}

String direction;
if ("asc".equals(requestDirection)) {
    direction = "asc";
} else if ("desc".equals(requestDirection)) {
    direction = "desc";
} else {
    throw new IllegalArgumentException("Unsupported direction");
}

String hql = "select c from CustomerEntity c "
           + "where c.tenantId = :tenantId "
           + "order by " + orderField + " " + direction;

List<CustomerEntity> rows = entityManager
    .createQuery(hql, CustomerEntity.class)
    .setParameter("tenantId", trustedTenantId)
    .setMaxResults(50)
    .getResultList();
~~~

Ở đây chỉ **literal code đã allowlist** được nối vào vị trí cú pháp; `tenantId` vẫn được bind. Cách khác là dùng **Criteria API** để tạo `Order` từ các `Path` do server lựa chọn. Quan trọng là **không cho raw input quyết định fragment HQL**.

### 10.3. Những cấu trúc khác cần review

- **Entity/field name:** do code hoặc mapping allowlist xác định.
- **Join type/relationship:** không cho client tự quyết định cú pháp join tùy ý.
- **`WHERE`/`HAVING` expression:** dùng predicate tree/Criteria API hoặc fragments cố định.
- **List `IN`:** bind collection theo contract ORM; xử lý danh sách rỗng và giới hạn size.
- **`LIKE`:** binding ngăn injection nhưng wildcard `%`, `_` vẫn có ngữ nghĩa, cần escape nếu yêu cầu tìm literal.
- **`NULL`:** kiểm tra `IS NULL`, không dựa vào việc bind null vào `=`.
- **Pagination:** `setMaxResults` / `setFirstResult` theo giới hạn; tránh truy vấn không cap.
- **Bulk update/delete:** kiểm tra phạm vi tenant và transaction vì tác động lớn hơn SELECT.

HQL/JPQL có ngữ pháp khác SQL dialect. Không sao chép nguyên ví dụ escape, native SQL expression hoặc cú pháp database vào HQL mà không kiểm tra tài liệu ORM.

## 11. Có placeholder vẫn có thể sai quyền hoặc sai nghiệp vụ

Một truy vấn hoàn toàn được parameterize vẫn có thể gây lộ dữ liệu nếu thiếu điều kiện phân quyền:

~~~java
// Query bind an toàn cú pháp nhưng thiếu phạm vi tenant.
String hql = "select o from OrderEntity o where o.reference = :ref";
~~~

Khi ứng dụng đa tenant, cần ràng buộc theo actor/integration đã xác minh:

~~~java
String hql = """
    select o
    from OrderEntity o
    where o.tenantId = :tenantId
      and o.reference = :ref
    """;
~~~

Các giá trị `tenantId` và `ref` được bind riêng. Điều này **chưa đủ** nếu người dùng trong cùng tenant có phạm vi tài nguyên khác nhau: cần thêm điều kiện owner/visibility hoặc authorization phù hợp.

### 11.1. Kiểm tra ưu tiên AND/OR

Một truy vấn có dạng:

~~~sql
WHERE tenant_id = ? AND status = ? OR owner_id = ?
~~~

thường có ngữ nghĩa tương đương:

~~~sql
WHERE (tenant_id = ? AND status = ?) OR owner_id = ?
~~~

Điều kiện `owner_id = ?` có thể trả bản ghi ngoài tenant nếu không được nhóm theo chính sách mong muốn. Phải sửa cấu trúc (ví dụ thêm ngoặc), không phải thêm escaping cho parameter.

### 11.2. ORM-level tenant filter không phải luôn đủ

Một số hệ ORM có global filter, soft-delete filter, discriminator hoặc multi-tenancy support. Cần xác định **đường nào áp dụng filter**, đường nào có thể bypass qua native SQL, bulk operations hoặc một session riêng. Query log có thể giúp phát hiện khi một truy vấn thiếu predicate kỳ vọng, nhưng kết luận bảo mật phải dựa trên chính sách và kiểm thử nhiều tenant với **cấu hình triển khai thật**.

### 11.3. Second-order injection

Giá trị email, ghi chú hoặc tên từ database có thể vốn do bên ngoài nhập vào. Nếu service khác lấy giá trị đó ra rồi **ghép vào HQL/SQL mới**, injection có thể xuất hiện muộn hơn. Việc dữ liệu từng được lưu bằng ORM không làm nó “đáng tin” cho query builder.

## 12. Ví dụ kiểm thử có đối chiếu log nhưng không phụ thuộc log

Mục tiêu là xác minh **giá trị chỉ được xem là literal** và kết quả bị giới hạn đúng tenant. Ví dụ Python/SQLAlchemy sau dùng SQLite in-memory để kiểm thử; không cần bật log bind dữ liệu nhạy cảm:

~~~python
from sqlalchemy import create_engine, text

engine = create_engine(
    "sqlite+pysqlite:///:memory:",
    echo=False,               # Test kết quả, không dựa vào console log.
)

with engine.begin() as conn:
    conn.execute(text("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            tenant_id INTEGER NOT NULL,
            email TEXT NOT NULL
        )
    """))
    conn.execute(
        text("""
            INSERT INTO customers (id, tenant_id, email)
            VALUES (:id, :tenant_id, :email)
        """),
        [
            {"id": 1, "tenant_id": 10, "email": "O'Brien@example.test"},
            {"id": 2, "tenant_id": 20, "email": "other@example.test"},
        ],
    )

def lookup_customer(connection, tenant_id, email):
    return connection.execute(
        text("""
            SELECT id FROM customers
            WHERE tenant_id = :tenant_id AND email = :email
        """),
        {"tenant_id": tenant_id, "email": email},
    ).fetchall()

with engine.connect() as conn:
    # Dấu nháy là dữ liệu hợp lệ, không phải cú pháp query.
    assert len(lookup_customer(conn, 10, "O'Brien@example.test")) == 1

    # Chuỗi giống điều kiện SQL không làm mở rộng tập kết quả.
    assert lookup_customer(conn, 10, "' OR '1'='1") == []

    # Truy vấn cùng email ở tenant khác không trả record ngoài quyền.
    assert lookup_customer(conn, 20, "O'Brien@example.test") == []
~~~

Test này chứng minh một vài **bất biến của câu query cụ thể** trên SQLite. Nó không tự chứng minh mọi ORM method trong ứng dụng đều dùng binding; cũng không kiểm tra toàn bộ hệ thống authentication hay DB role. Với Hibernate/JPA và database production khác, cần test tích hợp chính ORM, driver và SQL dialect thực tế.

### 12.1. Khi cần chứng minh một named parameter thực sự được bind

Trong môi trường kiểm thử sử dụng dữ liệu giả, có thể:

1. Ghi HQL/JPQL source do code chọn.
2. Bật SQL logger để xem SQL sinh ra có placeholder hoặc cấu trúc tương đương.
3. Bật bind instrumentation **chỉ tạm thời** nếu phải xem kiểu/vị trí tham số.
4. Chạy một giá trị có dấu nháy hoặc cú pháp giống SQL, xem truy vấn vẫn giữ semantics.
5. Kiểm tra account/tenant khác không thấy record; kiểm tra query động không nhận raw field/fragment.
6. Tắt bind tracing và xóa log thử nghiệm nếu có dữ liệu không được phép lưu.

Đừng ghi giá trị bí mật vào log rồi nghĩ rằng “có thể xóa sau” là một chiến lược phòng vệ. Dùng dữ liệu giả từ đầu.

## 13. Query logging có thể làm sai lệch đánh giá hiệu năng

Query logging chi tiết có thể gây tải đáng kể, nhất là ở mức `TRACE` hoặc khi mỗi request tạo hàng chục/hàng trăm query:

- Format SQL và serialize tham số tốn CPU/bộ nhớ.
- Gửi log đến đĩa hoặc hệ thống tập trung làm tăng lưu lượng và chi phí.
- Log bind cho batch insert hoặc query nhiều tham số có thể rất lớn.
- Logging không đồng bộ có thể bị backlog hoặc mất sự kiện khi quá tải.
- Việc đo latency khi bật TRACE có thể **không phản ánh tốc độ bình thường** của sản phẩm.

Vì vậy, tách rõ mục đích:

- **Tìm injection/kiểm tra binding:** dùng môi trường test, query shape, code review và test tích hợp.
- **Giám sát performance:** dùng query metrics, sampling, slow-query logs, APM và database statistics với chính sách dữ liệu phù hợp.
- **Audit thay đổi dữ liệu:** dùng audit events có chủ đích, không lấy toàn bộ query log làm sổ audit nghiệp vụ.

Khi phát hiện N+1 queries hoặc index thiếu, đó là vấn đề hiệu năng có thể liên quan tài nguyên, nhưng **không nên nhầm mọi sự cố query count với SQL injection**.

## 14. Ma trận kiểm thử ORM log query

| Nhóm kiểm thử | Thiết lập/input | Điều cần xác nhận |
| --- | --- | --- |
| HQL bind | Email có dấu nháy hợp lệ | Query shape cố định, giá trị không đổi grammar |
| Raw HQL | Code có nối fragment từ request | Code review/test phát hiện; thay bằng named parameters |
| Native SQL | Repository dùng `createNativeQuery` | Vẫn bind values theo API; không ghép input |
| Query builder | Client chọn sort/field | Identifier đến từ allowlist/column objects |
| `AND/OR` | Bộ lọc có nhiều nhánh | Tenant/ACL không bị nới lỏng |
| `IN` | Danh sách rỗng, quá lớn, trùng lặp | Ngữ nghĩa đúng và có giới hạn tài nguyên |
| `LIKE` | Text chứa `%` và `_` | Pattern phù hợp contract; dữ liệu vẫn được bind |
| `NULL` | Filter optional là null | Cách xử lý `IS NULL`/omitted rõ ràng |
| ORM lifecycle | Lazy loading, transaction flush, cache | Log đúng thời điểm; không hiểu “không log” là “không query” |
| Second-order | Dữ liệu đã lưu được dùng trong HQL mới | Vẫn dùng binding tại sink thứ hai |
| Tenant access | Hai tenant có cùng reference/email | Không thấy dữ liệu ngoài quyền |
| Logging privacy | Giá trị dummy và secret giả ở test | Cấu hình production không phát tán bind values |
| Version | Nâng Hibernate/driver/ORM | Logger và binding behavior được kiểm tra lại |
| Performance | Batch lớn, nhiều query trong một request | Không bật TRACE kéo dài; dùng metric phù hợp |

### 14.1. Test “query shape không đổi” cần thận trọng

Với truy vấn có các bộ lọc **tùy chọn**, số điều kiện và số placeholder có thể thay đổi có chủ đích. Bất biến nên được phát biểu chính xác hơn:

- Với **cùng tổ hợp filter**, thay literal value không làm thay SQL grammar.
- Các fragment có thể biến đổi chỉ là những **lựa chọn đã được code cho phép**.
- Các predicate tenant/ACL bắt buộc luôn hiện diện và được nhóm đúng.
- Các giá trị và số phần tử được giới hạn theo schema.
- Kết quả SQL thực thi không mở rộng quyền ngoài ý định.

Không dùng một kỳ vọng “mọi SQL string giống hệt nhau” để đánh dấu nhầm một query builder an toàn là nguy hiểm.

## 15. Tình huống thực tế: log báo cáo đặt hàng bị nghi SQL injection

Một endpoint nhận tham số `sort_by` và `customer_email`. Màn hình quản trị có chức năng xuất danh sách đơn hàng.

**Dấu hiệu:** log SQL đôi lúc xuất hiện `ORDER BY` theo những tên cột lạ; một số request gây lỗi cú pháp; người vận hành cũng thấy bind values của email được in ra log tập trung.

### 15.1. Điều tra

1. Xác định request trace ID và repository method.
2. Kiểm tra code: email đã dùng `setParameter("email", ...)`, nhưng `sort_by` lại được nối trực tiếp vào HQL.
3. Kiểm tra scope: một nhánh lọc có `OR` không nhóm chung với `tenant_id`.
4. Đánh giá log: `bind TRACE` bị bật ở profile production, gây rủi ro PII.
5. Kiểm tra native query của tác vụ export có áp dụng filter tenant không.

**Ba lớp vấn đề khác nhau:** injection qua cấu trúc `ORDER BY`, logic authorization qua `AND/OR` và rò rỉ dữ liệu qua query logging.

### 15.2. Bản sửa hợp lý

- Dùng enum/mapping server-side hoặc Criteria API cho sort field/direction.
- Dùng named parameters cho email và những scalar values khác.
- Đưa predicate tenant/ACL vào phần bắt buộc, nhóm `OR` đúng.
- Thêm test tích hợp nhiều tenant và filter có dấu câu.
- Tắt bind TRACE trên production; thay bằng query ID, trace ID và thống kê thời gian.
- Rà soát và xử lý log đã chứa dữ liệu nhạy cảm theo chính sách lưu giữ/ứng phó của tổ chức.

**Log giúp nhìn ra dấu hiệu**, nhưng việc sửa phải ở code, cấu trúc phân quyền và cấu hình hệ thống — không phải bằng cách chặn thêm dấu nháy trong ô nhập.

## 16. Những ngộ nhận phổ biến

**“Có Hibernate/JPA nghĩa là không còn SQL injection.”** Sai. Nối input vào HQL/JPQL, raw SQL, identifier hoặc stored procedure dynamic vẫn có thể tạo injection.

**“HQL log có dấu `?` nên mọi input đều an toàn.”** Placeholder xuất hiện ở một số vị trí không loại trừ fragment khác bị nối chuỗi hoặc lỗi phân quyền.

**“Log chứa giá trị đã chèn vào SQL nghĩa là driver chắc chắn không bind.”** Một số debugger/logging layer dựng lại câu SQL để hiển thị; không thể kết luận giao thức thực thi chỉ từ một chuỗi debug.

**“Bật `TRACE` bind ở production là cách tốt nhất kiểm tra.”** Không nên: có nguy cơ lộ PII/secret, tăng tải và tạo log khó quản trị. Dùng môi trường test với dữ liệu giả, chỉ số quan sát ít nhạy cảm và audit có mục đích.

**“Không thấy query trong log tức là nó không chạy.”** Có thể logger sai version, lazy loading/flush chưa diễn ra, query cache, đường native SQL khác, hoặc log bị lọc.

**“Parameterized query đủ cho đa tenant.”** Binding bảo vệ cú pháp, không bảo đảm tenant/resource authorization. Cần nguồn tenant đáng tin, predicate và test nhiều tenant.

**“Logging là cơ chế chống injection.”** Logging giúp phát hiện/điều tra; code cần parameterization, safe API, allowlist và quyền tối thiểu để ngăn khai thác.

**“Đã qua database thì dữ liệu đủ tin cậy để ghép vào query khác.”** Dữ liệu lưu trữ có thể đến từ nguồn ngoài. Tại sink SQL mới vẫn phải bind để tránh second-order injection.

## 17. Checklist code review

1. **Đúng stack/version:** ORM, HQL/JPQL, dialect, driver và logger version được xác định chưa?
2. **Nguồn input:** request, webhook, file, queue hoặc dữ liệu đã lưu có thể tác động phần nào của truy vấn?
3. **Tạo HQL/SQL:** có nối chuỗi, interpolation, raw SQL fragment hoặc parser động từ input không?
4. **Binding:** mọi scalar values có dùng `setParameter`/bound parameters, đúng kiểu và vị trí không?
5. **Cấu trúc động:** sort field, direction, entity, join và operator có đến từ mapping/Criteria server-controlled không?
6. **Phạm vi quyền:** tenant, owner, soft-delete, visibility và trạng thái có áp dụng đúng mọi đường query không?
7. **Nhóm điều kiện:** `AND/OR` và danh sách `IN` có ngữ nghĩa rõ ràng, không bỏ lọc khi empty/null không?
8. **Sink bổ sung:** có native SQL/JDBC/stored procedure hoặc query được sinh từ LLM mà log ORM không bao phủ không?
9. **Log SQL:** có biết logger in HQL source, SQL generated hay rendered SQL/params không?
10. **Bảo mật log:** config production có lộ PII/secret, stack trace, bind values; RBAC/retention/sampling phù hợp không?
11. **Test:** có chạy với quote/Unicode, sort không hợp lệ, nhiều tenant và bộ lọc OR không?
12. **Vận hành:** khi nâng ORM/driver, ai kiểm tra logger categories, default, query behavior và giới hạn hiệu năng?

## 18. Câu hỏi luyện tập

**Câu 1.** Log của Hibernate in một câu SQL với `email = ?`. Có thể kết luận endpoint không có SQL injection không?

*Gợi ý:* chưa. Phải kiểm tra mọi giá trị khác và những fragment cấu trúc HQL/native SQL, cùng đường code thực sự thực thi.

**Câu 2.** Dùng `createQuery("from UserEntity where name = '" + name + "'")` nhưng Hibernate vẫn được cấu hình bind logger. Có an toàn không?

*Gợi ý:* không. Đoạn `name` đã bị ghép vào HQL trước lúc ORM parse. Sửa bằng named parameter và `setParameter`.

**Câu 3.** Bật `org.hibernate.orm.jdbc.bind=TRACE` ở production có thể gây vấn đề nào?

*Gợi ý:* lộ giá trị PII/secret, log quá lớn, tăng chi phí/tải. Ưu tiên SQL shape và metric ít nhạy cảm; dùng TRACE chỉ tạm thời với dữ liệu giả.

**Câu 4.** Backend dùng named parameters cho `email` nhưng nhận `sort_by` để nối vào `ORDER BY`. Sửa bằng cách bind tên cột như một string có được không?

*Gợi ý:* placeholder dùng cho value, không tự biến value thành identifier. Dùng mapping allowlist hoặc Criteria path/column object.

**Câu 5.** Log cho thấy `WHERE tenant_id = ? AND status = ? OR owner_id = ?`. Query có thể sai dù đã bind toàn bộ giá trị không?

*Gợi ý:* có. Cần xem phạm vi quyền và ưu tiên `AND/OR`; nếu mục tiêu là giữ tất cả kết quả trong tenant, nhóm điều kiện cho đúng.

## 19. Kết luận

**ORM log query là công cụ quan sát cách ORM/HQL/JPQL được chuyển thành SQL và các giá trị được bind, không phải hàng rào tự động chống SQL injection.** Nó giúp nhận diện những vị trí có thể xuất hiện nối chuỗi, truy vấn native SQL, điều kiện động hoặc thiếu ràng buộc tenant; nhưng kết luận phải được xác minh bằng **code review, tài liệu version của driver/ORM và kiểm thử hành vi thực tế**.

Thiết kế đúng là để **HQL/SQL structure thuộc quyền kiểm soát của ứng dụng**, truyền mọi giá trị không tin cậy qua API parameter binding, allowlist những identifier/operator động, và áp đặt authorization độc lập. Logging nên ưu tiên **query shape, trace ID, query ID và metrics**; tránh ghi bind values có PII/secret vào production. Khi dữ liệu chuyển sang những sink khác như HTML, template, OS command, NoSQL hoặc LLM/agent, tiếp tục áp dụng cơ chế an toàn theo ngữ cảnh tương ứng — việc ORM đã query an toàn không tự bảo vệ các sink đó.
