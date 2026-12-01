# Find dynamic query: Cách tìm, phân loại và sửa truy vấn động trong code review chống injection

## 1. “Find dynamic query” có nghĩa là gì?

Trong code review bảo mật, **find dynamic query** là quá trình xác định mọi vị trí ứng dụng **xây dựng, biến đổi hoặc thực thi truy vấn có một phần cấu trúc hay giá trị phụ thuộc dữ liệu ở runtime**, rồi đánh giá liệu dữ liệu không tin cậy có thể trở thành **cú pháp mà query interpreter thực thi** hay không.

Những truy vấn động có thể xuất hiện trong:
- SQL thuần, stored procedures, migration/reporting tools.
- ORM: HQL, JPQL, Criteria APIs, raw query helpers.
- NoSQL: MongoDB filter/aggregation, document-query operators.
- Search engines: Elasticsearch/OpenSearch DSL, SQL-like search, filter expressions.
- LDAP filters, XPath/XQuery expressions.
- GraphQL resolvers và query-generation layers.
- Analytics pipelines, background jobs, exports, admin consoles.
- Tool workflows/LLM-generated queries hoặc DSL được chuyển thành SQL.

Ví dụ Python:

```python
# NGUY HIỂM: input tham gia tạo SQL syntax.
sql = "SELECT id FROM customers WHERE email = '" + email + "'"
rows = conn.execute(sql).fetchall()
```

Thay bằng:

```python
# TỐT HƠN: cấu trúc truy vấn cố định, email là bound value.
rows = conn.execute(
    "SELECT id FROM customers WHERE email = ?",
    (email,),
).fetchall()
```

Trong cả hai ví dụ, giá trị `email` thay đổi lúc chạy. Nhưng **chỉ ví dụ đầu đặt giá trị vào SQL source**. Đây là lý do **“dynamic query” không đồng nghĩa “SQL injection”**; reviewer phải xem **query được cấu tạo như thế nào và parser nào xử lý nó**.

Bài thuộc chương **Code review** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như truy vấn, lệnh hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection; cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong bối cảnh đó, “Find dynamic query” là một kỹ năng **lần theo dataflow từ source tới query sink** để nhận diện ranh giới dữ liệu–cú pháp bị phá vỡ.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Tìm query construction sites và execution sinks trong một repository lớn mà không bỏ qua helpers, stored procedures và worker jobs.
2. Phân biệt **runtime values được bind** với **runtime syntax được nối/compile**.
3. Áp dụng static search, call graph, AST và taint-flow analysis để tăng độ bao phủ.
4. Xác định untrusted sources, sanitization/validation steps, trusted query fragments và authorization context.
5. Review SQL, ORM/HQL/JPQL, MongoDB/NoSQL, search DSL, LDAP, XPath/XQuery và GraphQL.
6. Xử lý các thành phần không bind bằng value parameter thông thường: tên cột, `ORDER BY`, operators, projection, joins.
7. Nhận biết second-order injection, implicit conversions, query stored in config/database và query-generation từ AI.
8. Tạo code fixes an toàn với parameterization, typed builders, allowlists và least privilege.
9. Viết kiểm thử khẳng định input chỉ thay đổi **bound values**, không thay đổi **query grammar**.
10. Báo cáo phát hiện với bằng chứng thực tế, mức độ tin cậy và hướng khắc phục có thể review.

## 2. Kết quả cần có của một lần rà soát

Mục tiêu không phải “tìm được vài chuỗi có từ `SELECT`”. Một kết quả hữu ích cần trả lời:

| Câu hỏi | Bằng chứng cần có |
| --- | --- |
| Query nào? | Điểm xây dựng và điểm execute, file/hàm/operation |
| Source nào? | HTTP params, body, queue, DB, config, file hoặc tool output |
| Ai kiểm soát source? | End user, partner, admin, system-owned literal |
| Dữ liệu đi qua đâu? | Parsing, normalization, helper, serialization, cache |
| Query sink nào? | Driver `execute`, ORM raw API, NoSQL `find`, LDAP search, XPath evaluate |
| Cấu trúc có đổi được không? | Value binding, identifier selection, operator/fragment composition |
| Kiểm soát hiện có? | Schema, parameterization, business allowlist, typed AST |
| Có vượt quyền không? | Principal/tenant/resource authorization, DB privileges |
| Hậu quả nào? | Đọc/ghi sai, lộ dữ liệu, availability, unexpected interpreter behavior |
| Fix và test ra sao? | Diff đề xuất, regression, integration, reviewer owner |

Một reviewer có thể kết luận **không có lỗi injection tại chỗ đó** nếu query động nhưng mọi giá trị được bind, các cấu trúc động đến từ allowlist và authorization đúng. Một “grep match” chỉ là **candidate**, không phải phát hiện đã xác nhận.

## 3. Mô hình dataflow: source → transform → query builder → sink

```mermaid
flowchart TD
    A["Untrusted source: HTTP / queue / DB / file"] --> B["Parsing + domain validation"]
    B --> C["Helpers / services / DTOs"]
    C --> D{"Query construction"}
    D -->|"String concat / interpolation"| E["SQL, HQL, XPath or DSL source"]
    D -->|"Fixed query + bound values"| F["Driver/typed query builder"]
    D -->|"Dynamic structure"| G["Server-owned allowlist + identifier builder"]
    E --> H["Interpreter / execute sink"]
    F --> H
    G --> H
    H --> I["Authorization + result and resource limits"]
    J["Reviewer follows data and caller trust"] --- A
    K["Reviewer inspects actual execute API"] --- H
```

### 3.1. Sources không chỉ nằm trong controller

Các nguồn đáng xem:
- HTTP path/query params, JSON/form body, headers, cookies.
- GraphQL arguments, mutation inputs, variables.
- WebSocket messages và gRPC requests.
- CSV/XML/JSON imports và uploaded filenames.
- Partner webhooks, scheduled integration files.
- Queue events, async job parameters, background tasks.
- Database records nhập từ người dùng trước đó.
- Feature flags/config nếu admin hoặc external service có thể thay đổi.
- AI/LLM response, RAG document content, generated search filters.
- Environment variables nếu một deployment boundary cho phép actor không tin cậy sửa.

**Một string có nguồn từ database không tự trở thành trusted query syntax.** Cần xét **ai từng ghi nó, ai được sửa và nó được dùng tại sink nào**.

### 3.2. Transforms có thể làm mờ dấu vết

Ví dụ:

```text
request.query.sort
  -> parseSortOptions()
  -> searchOptions.sortField
  -> repository.findMany()
  -> buildOrderClause()
  -> sql.execute()
```

Nếu chỉ nhìn controller, có thể thấy `parseSortOptions()` trông giống validation. Nếu chỉ nhìn repository, có thể không biết `sortField` có phải một identifier do user chọn. Reviewer cần lần ngược **cả hai đầu**.

### 3.3. Sinks là điểm thực thi, không chỉ điểm tạo string

Một câu query được tạo ở file A nhưng chỉ thực thi trong file B. Tìm cả:
- Construction site: `format`, concatenation, template rendering, builder composition.
- Execution site: `execute`, `query`, `raw`, `find`, `aggregate`, `evaluate`, `search`.
- Wrapper: `db.run`, `repository.lookup`, `searchClient.call`, `queryService.execute`.
- Dynamic stored procedure internals nếu quyền rà soát cho phép.

Không dừng ở `sql = ...` nếu biến ấy đi qua nhiều helper mới vào driver.

## 4. Phân biệt bốn kiểu “động”

| Kiểu | Ví dụ | Review trọng tâm |
| --- | --- | --- |
| **Giá trị động đã bind** | `WHERE email = ?` + params | Driver binding thật, types, authz |
| **Cấu trúc động do code chọn** | `ORDER BY created_at DESC` từ allowlist | Allowlist tin cậy, identifier quoting |
| **Cấu trúc được dựng từ raw text** | `ORDER BY ` + clientField | Injection hoặc truy vấn ngoài quyền |
| **Query source lấy trực tiếp từ client/config** | Client gửi `filterExpr`/`queryText` | Query language exposure, sandbox/capabilities |

### 4.1. “Dữ liệu được escape trước” không đủ

Một helper như:

```python
cleaned = user_input.replace("'", "")
sql = "SELECT * FROM users WHERE name = '" + cleaned + "'"
```

không tạo boundary tương đương prepared statement. Bộ lọc quote có thể sai theo SQL dialect, vị trí cú pháp, encoding và thay đổi query trong tương lai; còn làm mất dữ liệu hợp lệ.

**Với SQL values, ưu tiên parameterization bằng driver**. Với cấu trúc động, dùng allowlist/trusted query builder.

### 4.2. “Có placeholder trong string” vẫn chưa chắc an toàn

Ví dụ nguy hiểm:

```javascript
// KHÔNG NÊN: một placeholder không bảo vệ sort fragment.
const sql =
  "SELECT id FROM orders WHERE status = $1 ORDER BY " +
  request.query.sort;
await db.query(sql, [request.query.status]);
```

`status` đã bind nhưng `sort` vẫn vào SQL structure. Reviewer phải kiểm tra **mọi dữ liệu đi vào source text**, không chỉ đếm số placeholders.

### 4.3. Query động hợp lệ

Một reporting API có thể xây một predicate gồm những điều kiện được phép bằng builder có tham số. Nếu:
- Field names do code quyết định.
- Operators do code quyết định.
- Values được bind.
- Tenant scope được enforce.
- Result/page budget rõ.

thì việc câu query thay đổi theo filter options **không tự là vulnerability**.

## 5. Quy trình review theo hai hướng: từ sink và từ source

**Sink-first** thường nhanh khi mục tiêu là find dynamic query:
1. Liệt kê database/query clients và execution wrappers.
2. Tìm calls đi đến interpreter.
3. Kiểm tra query argument: literal, AST, query object hay string được build.
4. Nếu build động, lần ngược values tới untrusted sources.
5. Đánh giá data/syntax boundary và authorization.
6. Ghi finding hoặc safe justification.

**Source-first** hữu ích với một route mới:
1. Liệt kê mọi fields do client điều khiển.
2. Truy theo DTO, helpers và repositories.
3. Ghi sink mà mỗi field đi tới.
4. Kiểm tra control ở sink.
5. Test sự khác biệt giữa valid/invalid input.

### 5.1. Kết hợp hai hướng để giảm blind spots

Chỉ source-first có thể bỏ sót worker jobs và DB-stored input. Chỉ sink-first có thể bỏ sót wrapper “đáng tin” nhưng thực tế được nhiều callers đưa dữ liệu vào.

Một review hiệu quả dùng:
- **Sink inventory** để bao phủ chỗ thực thi.
- **Source inventory** để xác định ai có quyền sửa input.
- **Taint flow** nối chúng qua code.
- **Manual reasoning** cho context-specific security semantics.

### 5.2. Ghi scope rõ trước khi tìm

- Repository/workspace và commit.
- Modules/services trong phạm vi.
- DB dialects, driver/ORM versions.
- Native SQL, HQL/JPQL, NoSQL, LDAP, XPath, search DSL.
- Runtime query configs, migrations, stored procedures.
- Code generated và third-party library boundaries.
- Có đọc integration service code hay chỉ thấy API wrapper?
- Những phần không truy cập được phải được ghi là **review gap**, không kết luận an toàn.

## 6. Text search: tìm ứng viên nhanh bằng các từ khóa đúng

Các mẫu tìm không cần chạy dịch vụ. Có thể dùng công cụ repository search, IDE hoặc ripgrep trên **codebase được phép**.

Ví dụ shell commands để người review tự chọn lọc trong repository:

```bash
# Tìm những API execution phổ biến.
rg -n 'execute(Query|Update)?\s*\(' src/
rg -n '(query|raw|rawQuery|executeRaw)\s*\(' src/
rg -n '(create(Native)?Query|prepareStatement)\s*\(' src/
rg -n '(find|aggregate|search|evaluate)\s*\(' src/

# Tìm gợi ý xây query source.
rg -n 'ORDER BY|GROUP BY|HAVING|WHERE|JOIN' src/
rg -n 'StringBuilder|String\.format|fmt\.Sprintf' src/
rg -n 'sql\.SQL|sql\.Identifier|Prisma\.raw' src/
rg -n 'FromSqlRaw|ExecuteSqlRaw|createNativeQuery' src/
```

**Đây là ví dụ heuristic**, không phải bộ lệnh quét chính xác mọi ngôn ngữ/framework. Tùy shell/OS và cách tổ chức source, dấu quote/escape của pattern có thể cần điều chỉnh; các lệnh này không được chạy tự động trong bài học.

### 6.1. Tìm theo dependency/library thực tế

Nếu dự án dùng Python `sqlite3`, `psycopg`, `SQLAlchemy`; Node `pg`, `mysql2`, `Knex`, `Prisma`; Java `JDBC`, `Hibernate`, `JPA`; .NET `EF Core`; Go `database/sql`, thì mỗi client có cách tạo query khác nhau.

Có thể xây một **query sink registry** nội bộ:

| Stack | Candidate sinks/constructors | Cần đọc thêm |
| --- | --- | --- |
| Python sqlite3/DB-API | `execute`, `executemany`, `executescript` | SQL arg vs params |
| PostgreSQL psycopg | `execute`, `sql.SQL`, `sql.Identifier` | Dynamic fragments, binding |
| SQLAlchemy | `text`, `execute`, raw `connection.exec_driver_sql` | Bindparam, Core AST, literal SQL |
| Node pg | `pool.query`, `client.query` | `text` và `values` fields |
| Node mysql2 | `query`, `execute` | Driver API semantics, placeholder behavior |
| Knex | `raw`, builder ordering/filter methods | Raw interpolation vs bindings |
| Prisma | `$queryRaw`, `$queryRawUnsafe`, `Prisma.raw` | Tagged template vs unsafe raw |
| Java JDBC | `Statement.execute`, `PreparedStatement` | SQL text, parameter setters |
| Hibernate/JPA | `createQuery`, `createNativeQuery` | JPQL vs native, named params |
| .NET EF Core | `FromSqlRaw`, `FromSqlInterpolated`, `ExecuteSqlRaw` | Raw SQL vs safe value parameters |
| Go database/sql | `db.Query`, `Exec`, `QueryRow` | Query format vs args |
| MongoDB | `find`, `aggregate`, `$where` | Filter structure/operators |
| Elasticsearch | `search`, raw query DSL | Query object/allowlisted clauses |
| LDAP/XPath | `search`, `xpath`, `evaluate` | Filter/expression variable binding |

**Danh sách này là khởi điểm.** Dùng dependency hiện có, đọc wrapper và version semantics; tên hàm không chứng minh injection nếu query source được bind/constructed đúng.

### 6.2. Grep sẽ có cả false negatives lẫn false positives

Có thể bỏ sót:
- Query được build ở một package khác.
- Một custom adapter đổi tên `execute` thành `findRecords`.
- Code generation/runtime reflection.
- Stored procedures trong DB.
- Query template được tải từ database/config.
- SQL strings split nhiều dòng hoặc qua nhiều helpers.
- DSL builder có tên không gợi SQL.

Có thể báo nhầm:
- Unit tests chứa code vulnerable để kiểm chứng.
- Query string trong tài liệu.
- SQL literal do developer cố định.
- Builder đã bind mọi values.
- Interpolation chỉ ghép **trusted literals**.

Vì vậy static search là bước **khởi tạo inventory**, không phải phán quyết cuối.

## 7. Tìm dynamic construction qua syntax, không chỉ SQL keywords

Một số dấu hiệu trong code:

- `+` nối chuỗi tạo query text.
- Python f-strings và `.format()` tại đường đi tới DB call.
- JavaScript template literals có expression interpolation.
- Java `String.format`, `StringBuilder.append`.
- Go `fmt.Sprintf` hoặc `strings.Builder` cho query.
- C# string interpolation với `FromSqlRaw`/raw commands.
- String templates trong XML/YAML config.
- Raw query helpers như `raw`, `unsafe`, `literal`.
- Object spreading/merging của untrusted NoSQL filters.
- Query AST node được tạo từ user-selected node types.
- SQL clauses/identifiers lấy từ request fields.

### 7.1. Nối chuỗi không tự là injection

```python
# Có thể hợp lệ nếu cả hai fragments là trusted literals.
BASE = "SELECT id FROM orders "
FILTER = "WHERE status = ?"
sql = BASE + FILTER
conn.execute(sql, (status,))
```

Ở đây cấu trúc query do code quyết định, `status` bind. Reviewer cần xác nhận fragments thực sự là trusted immutable constants.

### 7.2. Không phải tagged templates nào cũng giống nhau

Một số thư viện JS hỗ trợ SQL tagged-template functions tự bind interpolation values. Một plain template literal không có bảo đảm ấy. Ngược lại, thư viện tagged templates có thể có escape hatch cho raw SQL fragments.

Để review:
1. Kiểm tra chính xác API/library version.
2. Đọc semantics của tagged template/helper.
3. Xem dynamic values có thành parameters không.
4. Xác định raw/unsafe fragments.
5. Tạo test inspect generated SQL + bound values.

**Không đánh giá an toàn chỉ dựa vào việc source code dùng dấu backtick hay từ “raw”.**

## 8. AST và taint analysis: tăng độ bao phủ khi codebase lớn

**AST (abstract syntax tree)** giúp phân biệt:
- String literal.
- Interpolated string.
- Function call.
- Identifier/field lookup.
- Object construction.
- Dataflow giữa biến và hàm.

**Taint analysis** đánh dấu dữ liệu từ source không tin cậy và theo dõi khi nó đi tới sink. Kết quả thường là candidate flows cần manual review.

### 8.1. Ba yếu tố của một rule

1. **Source:** request/body/headers/queue/DB fields, tool output.
2. **Propagation:** concatenation, helper returns, field assignment, DTO mapping.
3. **Sink:** SQL `execute/query`, NoSQL `find/aggregate`, LDAP/XPath eval, raw expression compilation.

Một **sanitizer annotation** chỉ nên có tác dụng nếu nó bảo vệ **đúng parser context** và không mất hiệu lực qua biến đổi sau đó. Với SQL values, chuẩn là driver parameterization; “SQL escape” tự viết không nên làm bộ phân tích dừng cảnh báo toàn bộ.

### 8.2. Rule biểu diễn ý tưởng, không coi là rule chạy được ngay

```text
source:
    incoming HTTP request parameter

propagate:
    through string concatenation and helper return values

sink:
    execute(dynamic_sql_text)

report when:
    source influences SQL query text rather than parameter array

exclude only when:
    trusted fragment selection or typed query AST is proven
```

Đây là **mô tả rule logic**, không phải cú pháp riêng của Semgrep/CodeQL hay một SAST engine cụ thể. Khi triển khai static rules, viết tests với positive và negative samples theo ngôn ngữ/framework trong repository.

### 8.3. Các trường hợp interprocedural flow

```text
controller:
    sort = request.query.sort
    return service.list(sort)

service:
    config = buildSearchConfig(sort)
    return repo.list(config)

repository:
    sql = "SELECT ... ORDER BY " + config.orderBy
    return db.execute(sql)
```

Một tool chỉ xem single function có thể không nối được source/sink. Manual review cần xem **call graph và trust type của config.orderBy**.

## 9. Phân loại phát hiện theo bằng chứng và mức độ nghiêm trọng

Một bảng quyết định sơ bộ:

| Nhóm | Bằng chứng | Hành động |
| --- | --- | --- |
| **Confirmed untrusted query text** | Raw client field trực tiếp vào SQL/HQL source | Fix ưu tiên; test authz/impact |
| **Dynamic structure without allowlist** | Sort/table/operator từ input chưa giới hạn | Chuyển thành trusted mapping |
| **Untrusted query object** | JSON filter nguyên dạng đi vào NoSQL DSL | Thiết kế typed request DSL |
| **Suspicious indirect flow** | Helper trả query fragment từ DB/config không rõ provenance | Truy vết thêm |
| **Safe parameterized value** | Trusted query template, params riêng và test | Ghi safe justification |
| **Trusted dynamic clauses** | Whitelisted code literals/typed builder | Review policy drift |
| **Unknown/insufficient evidence** | Sink nằm trong dependency không đọc được | Ghi gap, không đoán |

### 9.1. Severity không chỉ dựa vào cú pháp

Tác động phụ thuộc:
- DB role có quyền read-only hay write/admin.
- Query chạy trên dữ liệu public hay PII/secrets.
- Tenant isolation.
- Service có network/file access gì.
- Hành động có thể bị lặp hoặc tự động hóa không.
- Rate limits, timeouts, auditability.
- Dữ liệu tới sink trước hay sau authorization.
- Có thể đọc/ghi dữ liệu không được phép hay không.

Một query concatenation trên data nhạy cảm có thể nghiêm trọng hơn một query chỉ đọc catalog public; tuy nhiên cả hai đều cần sửa **nếu có injection boundary đã xác nhận**.

### 9.2. Không suy RCE chỉ từ SQL injection

Một SQL injection có thể dẫn tới nhiều tác động tùy DB engine và privileges, nhưng **không tự chứng minh remote code execution**. Viết finding theo evidence: input có thể ảnh hưởng SQL structure, dữ liệu/hành động gì bị ảnh hưởng, constraints và quyền DB. Không nâng mức severity dựa vào khả năng chưa kiểm chứng.

## 10. Python DB-API: cách nhận diện nối SQL string

Mẫu sai:

```python
def find_customer(conn, email: str):
    sql = (
        "SELECT id, name FROM customers WHERE email = '"
        + email + "'"
    )
    return conn.execute(sql).fetchall()
```

Review:
- `email` có thể đến từ HTTP body/query?
- `sql` là SQL source có chứa nó?
- Có driver bind args không? **Không**.
- DB role/tenant conditions có phù hợp không?
- Dữ liệu có thể bị xử lý bằng một sanitizer upstream không?

Bản sửa:

```python
def find_customer(conn, email: str, verified_tenant: str):
    if type(email) is not str or len(email) > 254:
        raise ValueError("Invalid email input")

    return conn.execute(
        """
        SELECT id, name
        FROM customers
        WHERE email = ? AND tenant_id = ?
        LIMIT 1
        """,
        (email, verified_tenant),
    ).fetchone()
```

Ví dụ sử dụng placeholder `?` của SQLite. Python DB-API/driver khác có thể dùng `%s` hoặc kiểu khác. **Không tự thay placeholder bằng string interpolation**. `verified_tenant` phải lấy từ authenticated server context, không từ request field không tin cậy.

### 10.1. `executemany` và batch writes

Nếu batch insert dùng một SQL template cố định và danh sách parameter tuples, query có thể an toàn trước SQL syntax injection:

```python
conn.executemany(
    "INSERT INTO tags(name, tenant_id) VALUES (?, ?)",
    [(name, tenant_id) for name in validated_names],
)
```

Nhưng cần validate max item count, data types, tenant authz và transaction semantics. Parameterization không tự ngăn oversized batch abuse.

### 10.2. `executescript` không phải nơi đưa raw input

Một số SQLite APIs cho phép nhiều SQL statements trong một script. Nếu script source được nối từ user data, mức kiểm soát query structure còn yếu hơn và khó áp value binding. Dùng `execute`/prepared APIs cho application values; nếu thật sự chạy script migrations, source phải do developer/version-control quản lý và permission policy khác.

## 11. PostgreSQL psycopg: values và identifiers khác nhau

Với `psycopg`, giá trị nên truyền qua `execute(sql, params)`:

```python
def get_documents(cur, title: str, tenant_id: str):
    cur.execute(
        """
        SELECT id, title
        FROM documents
        WHERE title = %s AND tenant_id = %s
        """,
        (title, tenant_id),
    )
    return cur.fetchall()
```

Đừng nhầm `%s` của driver với Python `%` formatting:

```python
# KHÔNG NÊN:
sql = "SELECT id FROM documents WHERE title = '%s'" % title
cur.execute(sql)

# NÊN:
cur.execute(
    "SELECT id FROM documents WHERE title = %s",
    (title,),
)
```

### 11.1. Tên cột động: allowlist + identifier composer

```python
from psycopg import sql

SORTS = {
    "created": "created_at",
    "title": "title",
}
DIRECTIONS = {
    "asc": sql.SQL("ASC"),
    "desc": sql.SQL("DESC"),
}

def list_documents(cur, trusted_tenant, user_sort, user_direction):
    column = SORTS.get(user_sort)
    direction = DIRECTIONS.get(user_direction)

    if column is None or direction is None:
        raise ValueError("Unsupported sort")

    query = sql.SQL("""
        SELECT id, title
        FROM documents
        WHERE tenant_id = %s
        ORDER BY {} {}
    """).format(sql.Identifier(column), direction)

    cur.execute(query, (trusted_tenant,))
    return cur.fetchall()
```

Phân tích:
- `sql.Identifier(column)` quote identifier đúng dialect.
- Tên column **đến từ allowlist**, không phải raw input.
- `ASC/DESC` là trusted SQL literals.
- Tenant value vẫn bind.
- `sql.SQL(user_sort)` là **nguy hiểm** nếu user_sort là raw query fragment.

### 11.2. Identifier quoting không thay business allowlist

Ngay cả khi quote đúng tên cột, một user có thể **chọn cột không được phép** nếu app cho arbitrary column names. Review cả **phạm vi quyền và business semantics** của dynamic identifiers.

## 12. SQLAlchemy: Core expressions an toàn hơn tự ghép text

Một SQLAlchemy Core expression có thể bind value tự động:

```python
from sqlalchemy import select

def find_active_user(session, users_table, tenant_id, email):
    statement = (
        select(users_table.c.id, users_table.c.email)
        .where(users_table.c.tenant_id == tenant_id)
        .where(users_table.c.email == email)
    )
    return session.execute(statement).all()
```

Một expression builder thường sinh SQL + params riêng; kiểm tra compile output/test với đúng dialect và driver.

### 12.1. `text()` không làm nội suy Python string an toàn

```python
from sqlalchemy import text

# KHÔNG NÊN:
statement = text(
    "SELECT id FROM users WHERE email = '" + email + "'"
)

# NÊN: SQL text cố định và bind.
statement = text(
    "SELECT id FROM users WHERE email = :email"
)
session.execute(statement, {"email": email})
```

**Tên API `text` không phải sanitizer**. Nó chỉ mô tả một textual SQL expression; reviewer phải xem SQL source được dựng ra sao.

### 12.2. Dynamic order-by với column objects

Nếu UI cho sort theo `"created"` hoặc `"email"`:

```python
SORT_COLUMNS = {
    "created": users_table.c.created_at,
    "email": users_table.c.email,
}

column = SORT_COLUMNS.get(sort_key)
if column is None:
    raise ValueError("Unsupported sort key")

statement = select(users_table.c.id).order_by(column)
```

`users_table` là một metadata/table object trusted do app định nghĩa. **Không chuyển raw user field string thành textual SQL `order_by(text(user_sort))`**.

## 13. Java JDBC: tìm `Statement` và `PreparedStatement`

Dấu hiệu cần review:

```java
// KHÔNG NÊN: dữ liệu user chèn vào SQL source.
String sql =
    "SELECT id FROM users WHERE email = '" + email + "'";

try (Statement stmt = connection.createStatement()) {
    ResultSet rows = stmt.executeQuery(sql);
}
```

Thay bằng:

```java
String sql = """
    SELECT id
    FROM users
    WHERE email = ? AND tenant_id = ?
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setString(1, email);
    ps.setString(2, trustedTenantId);

    try (ResultSet rows = ps.executeQuery()) {
        while (rows.next()) {
            String id = rows.getString("id");
            // Xử lý approved DTO.
        }
    }
}
```

**`PreparedStatement` vẫn có thể không an toàn nếu câu SQL truyền vào constructor đã nối raw input ở phần structure.** Ví dụ:

```java
// KHÔNG NÊN: cột ORDER BY chưa được allowlist.
String sql =
    "SELECT id FROM users WHERE tenant_id = ? ORDER BY " +
    requestedColumn;

PreparedStatement ps = connection.prepareStatement(sql);
```

Có placeholder cho tenant value nhưng một fragment khác vẫn bị user điều khiển. Đây là pattern quan trọng khi review JDBC.

## 14. HQL/JPQL/JPA: ORM query language cũng là syntax

Một HQL/JPQL statement có parser riêng. Dữ liệu được nối vào HQL vẫn có thể tạo query-language injection:

```java
// KHÔNG NÊN:
String hql =
    "from Customer c where c.email = '" + email + "'";
var result = session.createQuery(hql, Customer.class).list();
```

Dùng parameters:

```java
var query = entityManager.createQuery(
    "select c from Customer c " +
    "where c.email = :email and c.tenantId = :tenant",
    Customer.class
);
query.setParameter("email", email);
query.setParameter("tenant", trustedTenantId);
var items = query.getResultList();
```

### 14.1. Criteria API cần kiểm tra nguồn field/operator

Một JPA Criteria query có thể được dựng thành object expressions thay vì HQL text. Nhưng nếu API cho user chọn arbitrary entity field names, reviewer vẫn phải kiểm tra:
- Chỉ các mapped fields được phép tìm/sort.
- Operators thuộc allowlist.
- Type validation.
- Không expose private associations/joins ngoài quyền.
- Limit/pagination.
- Tenant restrictions.

**AST/Criteria builder giải quyết query syntax injection cho values tốt hơn string concatenation, nhưng không tự thực hiện authorization hoặc policy về allowed fields.**


## 15. Node.js: `pg`, `mysql2`, Knex và tagged SQL templates

### 15.1. `pg`: SQL text và values phải tách biệt

Sai:

```javascript
// KHÔNG NÊN: input thành SQL source.
async function findOrder(pool, orderId) {
  const sql = "SELECT id FROM orders WHERE id = '" + orderId + "'";
  return (await pool.query(sql)).rows;
}
```

Sửa:

```javascript
async function findOrder(pool, orderId, principal) {
  if (typeof orderId !== "string" || orderId.length > 80) {
    throw new TypeError("Invalid order ID");
  }

  const result = await pool.query({
    text: "SELECT id, status FROM orders " +
          "WHERE id = $1 AND tenant_id = $2",
    values: [orderId, principal.verifiedTenantId],
  });

  return result.rows[0] ?? null;
}
```

`$1` và `$2` là PostgreSQL placeholders do driver xử lý. `principal.verifiedTenantId` phải đến từ authenticated server context, không lấy từ raw request body.

### 15.2. `mysql2`: phân biệt API semantics

```javascript
// KHÔNG NÊN:
const sql = "SELECT id FROM users WHERE email = '" + email + "'";
await connection.query(sql);

// Dùng parameter-binding API đúng driver:
const [rows] = await connection.execute(
  "SELECT id FROM users WHERE email = ?",
  [email],
);
```

Một số drivers có `query` hỗ trợ values/placeholders thông qua cơ chế escaping/formatting của driver, còn `execute` có thể dùng prepared execution. **Không kết luận an toàn hoặc nguy hiểm chỉ từ tên method**; kiểm tra version, placeholder behavior, identifier helpers và API contract. Không tự thay placeholder bằng string interpolation.

### 15.3. Knex: builder values vs raw fragments

```javascript
const rows = await knex("orders")
  .select("id", "status")
  .where("tenant_id", principal.verifiedTenantId)
  .where("status", requestedStatus)
  .limit(100);
```

Review:
- `requestedStatus` là scalar value theo schema.
- Tên table/column do server quyết định.
- `knex.raw` có sử dụng raw interpolation không?
- `orderBy` lấy column từ allowlist hay raw client value?
- Tenant filter/result limit có hiệu lực?

Knex/ORM không tự biến user-selected arbitrary field thành **business-authorized field**.

### 15.4. Prisma: tagged templates và raw escape hatches

Một số Prisma raw-query APIs parameterize interpolated **values** khi gọi theo đúng tagged-template contract. Ví dụ:

```javascript
const users = await prisma.$queryRaw`
  SELECT id, email FROM "User" WHERE email = ${email}
`;
```

Trong ví dụ, `${email}` là phép nội suy **ngay bên trong tagged template** truyền trực tiếp cho Prisma. Với API này khi dùng đúng contract, `email` được xử lý như **bound value**; không tương đương việc tự tạo plain SQL string rồi đưa nó vào raw/unsafe API.

Review đặc biệt:
- `$queryRaw`/`$executeRaw` tagged APIs.
- `$queryRawUnsafe`/`$executeRawUnsafe`.
- `Prisma.raw` nhận raw SQL fragments.
- Dynamic `ORDER BY`/table/column names.
- Tenant ACL và quyền của DB role.

**Một tagged API chỉ có thể bảo đảm value binding theo contract; arbitrary raw fragments không tự an toàn.** Kiểm tra driver/Prisma version khi review và test generated SQL + params.

## 16. C# / EF Core: `FromSqlRaw` có thể đúng hoặc sai tùy call

Sai:

```csharp
// KHÔNG NÊN: string đã chứa raw value trước khi gọi EF.
string sql = "SELECT * FROM Orders WHERE CustomerId = '" +
             customerId + "'";

var orders = await context.Orders
    .FromSqlRaw(sql)
    .ToListAsync();
```

Dùng parameterized API đúng:

```csharp
var orders = await context.Orders
    .FromSqlRaw(
        "SELECT * FROM Orders WHERE CustomerId = {0}",
        customerId
    )
    .ToListAsync();
```

Hoặc interpolated API nhận `FormattableString`:

```csharp
var orders = await context.Orders
    .FromSqlInterpolated(
        $"SELECT * FROM Orders WHERE CustomerId = {customerId}"
    )
    .ToListAsync();
```

**Phân biệt:** Plain C# interpolation được đánh giá thành một `string` rồi gửi tới `FromSqlRaw` không còn parameter boundary. API nhận `FormattableString` như `FromSqlInterpolated` có thể bind interpolated **values** theo contract.

### 16.1. Dynamic column names cần allowlist

Tên table/column, sort direction và raw SQL fragments không tự trở thành valid identifiers qua value parameters. Dùng LINQ/typed expressions khi có thể; nếu phải chọn identifiers trong raw SQL, map approved business options sang trusted SQL identifiers, tiếp tục bind filter values.

### 16.2. Versioning

Tên overload và supported methods khác nhau giữa EF Core versions. Review trên dependency version thật; dùng tests để xem SQL structure và parameter collection một cách redacted, không ghi credentials/PII vào logs.

## 17. Go `database/sql`: tìm `fmt.Sprintf` và query args

Sai:

```go
// KHÔNG NÊN:
query := fmt.Sprintf(
    "SELECT id FROM orders WHERE customer_id = '%s'",
    customerID,
)
rows, err := db.QueryContext(ctx, query)
```

Sửa:

```go
// Placeholder ? áp dụng cho driver/DB có hỗ trợ.
const query = `
    SELECT id, status
    FROM orders
    WHERE customer_id = ? AND tenant_id = ?
`

rows, err := db.QueryContext(
    ctx, query, customerID, trustedTenantID,
)
```

Với PostgreSQL drivers, placeholders thường là `$1`/`$2`. `context.Context` giúp cancellation/deadline nếu driver hỗ trợ; DB vẫn cần timeouts, quotas và result limits.

### 17.1. `Sprintf` không luôn là finding

```go
// Chỉ trusted constants: không chứng minh injection.
const prefix = "SELECT id FROM orders ORDER BY "
const column = "created_at"
query := fmt.Sprintf("%s%s", prefix, column)
```

Nếu `column` sau đó nhận value từ HTTP, tình hình khác. Reviewer cần lần theo **provenance**, không báo mọi `Sprintf` là security bug.

## 18. Stored procedures: outer bind không bảo đảm dynamic SQL bên trong

Một API gọi procedure bằng bound parameters có thể vẫn bị injection nếu procedure nối dữ liệu thành SQL source.

### 18.1. SQL Server: `sp_executesql`

```sql
DECLARE @sql nvarchar(max) =
    N'SELECT id FROM dbo.Orders WHERE customer_id = @id';

EXEC sys.sp_executesql
    @sql,
    N'@id nvarchar(80)',
    @id = @customerId;
```

`@customerId` được truyền như value. Nếu code tạo `@sql` bằng cách nối raw `@customerId`, injection risk quay lại. Identifiers động cần trusted allowlist/quoting, không dùng raw text.

### 18.2. PostgreSQL PL/pgSQL: `EXECUTE ... USING`

```sql
-- Ví dụ trong thân hàm PL/pgSQL:
EXECUTE
    'SELECT id FROM orders WHERE tenant_id = $1'
USING trusted_tenant_id;
```

Với identifier động, PostgreSQL `format()` có placeholder `%I` để quote identifiers, nhưng **quoting không cấp quyền chọn arbitrary table/column**. Cần business allowlist và least privilege.

### 18.3. Stored routine privileges

Xem owner/`SECURITY DEFINER`, search path, routine dependencies và DB roles. Một routine có elevated privilege có thể làm tác động injection lớn hơn. Nếu definition không có trong repo, ghi **review gap**; không tự tuyên bố safe.

## 19. Dynamic clauses: `ORDER BY`, projection, joins, group và paging

Những cấu trúc thường phát sinh từ UI/report config:
- Sort field/direction.
- Group-by dimension.
- Selected columns/projection.
- Filter operator.
- Aggregate function.
- Join targets.
- Table/schema name.
- Pagination limit/offset.

**Value parameters không đại diện được cho mọi SQL syntax.**

### 19.1. Business allowlist làm chủ cấu trúc

```javascript
const SORT_FIELDS = Object.freeze({
  created: "created_at",
  total: "total_amount",
});
const DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function trustedSortFragment(option, direction) {
  if (
    typeof option !== "string" ||
    typeof direction !== "string" ||
    !Object.hasOwn(SORT_FIELDS, option) ||
    !Object.hasOwn(DIRECTIONS, direction)
  ) {
    throw new TypeError("Unsupported sort");
  }

  return "ORDER BY " +
    SORT_FIELDS[option] + " " + DIRECTIONS[direction];
}
```

Chỉ trusted literals trong maps được ghép thành SQL structure. Phải kiểm tra **field-level permissions**: một cột được cho phép về cú pháp chưa chắc được phép cho mọi principal.

### 19.2. `ORDER BY ?` không có nghĩa bind identifier

Ở nhiều engines:

```sql
SELECT id FROM orders ORDER BY ?;
```

thì `?` là value expression, không tự trở thành column name theo ý user. Chọn column bằng trusted identifier mapping hoặc AST nodes.

### 19.3. `LIMIT`/`OFFSET`

Với driver/engine hỗ trợ, limit/offset values có thể bind; nhưng vẫn phải parse thành integer hợp lệ, giới hạn max, tránh negative/unbounded offset và enforce cost budget. Parameterization không làm một offset rất lớn trở thành truy vấn rẻ.

## 20. `LIKE`, `IN` và inner query-language semantics

### 20.1. `LIKE` wildcard policy

```python
def escape_like(term: str) -> str:
    return (
        term.replace("\\", "\\\\")
            .replace("%", "\\%")
            .replace("_", "\\_")
    )

def find_literal(conn, term):
    pattern = "%" + escape_like(term) + "%"
    return conn.execute(
        "SELECT id FROM products WHERE name LIKE ? ESCAPE '\\'",
        (pattern,),
    ).fetchall()
```

Ví dụ dùng semantics SQLite. `escape_like` chỉ phục vụ **LIKE pattern literals**; `?` vẫn cần để bind **SQL value**. Nếu nghiệp vụ hỗ trợ wildcard search, phải định nghĩa grammar và resource budgets thay vì escape mọi wildcards.

### 20.2. `IN` không phải string CSV

Sai:

```python
sql = "SELECT id FROM orders WHERE id IN (" + ",".join(ids) + ")"
```

Đúng hơn: sinh placeholders và bind từng scalar, hoặc dùng array parameters khi DB hỗ trợ, ví dụ PostgreSQL:

```python
cur.execute(
    "SELECT id FROM orders WHERE id = ANY(%s)",
    (validated_ids,),
)
```

Cần type validation, max list count, empty-list semantics và tenant authorization.

### 20.3. Inner parser

Một bound SQL string được đưa vào **regex, full-text query, JSONPath hoặc search query-string function** vẫn có semantics riêng ở interpreter bên trong. Review phải xác định parser cuối cùng; SQL binding không tự escape syntax của Lucene/XPath/regex.

## 21. NoSQL: JSON object có thể là query syntax

MongoDB filters và aggregation pipelines có **operator semantics**. Chống mẫu:

```javascript
// KHÔNG NÊN: client chọn toàn bộ filter structure.
async function listOrders(db, req) {
  return db.collection("orders")
    .find(req.body.filter)
    .toArray();
}
```

Các key như `$eq`, `$or`, `$regex` không phải text fields thông thường ở query interpreter.

### 21.1. Fixed operators và validated scalar values

```javascript
async function listOrders(db, principal, input) {
  const validStatuses = new Set(["NEW", "PAID", "SHIPPED"]);

  if (
    typeof input.status !== "string" ||
    !validStatuses.has(input.status)
  ) {
    throw new TypeError("Invalid status");
  }

  return db.collection("orders")
    .find({
      tenantId: principal.verifiedTenantId,
      status: { $eq: input.status },
    }, {
      projection: { _id: 0, id: 1, status: 1 },
    })
    .limit(100)
    .toArray();
}
```

`$eq` và field names đến từ source code, input chỉ cung cấp value. Vẫn cần authenticated tenant identity và result budget.

### 21.2. Không merge raw filter object

```javascript
// KHÔNG NÊN:
const filter = {
  tenantId: principal.verifiedTenantId,
  ...req.body.filter,
};
```

Raw object có thể ghi đè `tenantId` hoặc đưa arbitrary operators vào query. **Đảo thứ tự spread không phải là một policy an toàn tổng quát**. Dựng typed filter từ các fields riêng đã validate.

### 21.3. Aggregation pipelines

Một `pipeline` array do client gửi có thể chứa stages/expressions có khả năng truy cập dữ liệu hoặc sử dụng tài nguyên vượt dự định. Không forward raw pipeline vào `aggregate()`. Nếu cần custom reporting, xây restricted business DSL:
- Field/operator/stage allowlists.
- Max stages/depth/cost.
- Required tenant scope.
- Projection/join permissions.
- No arbitrary server-side scripts nếu không cần.
- Result and execution limits.

## 22. Search engine DSL và query-string parsers

Elasticsearch/OpenSearch nhận JSON DSL có cấu trúc. Một builder dùng typed fields/operators có thể bảo vệ ngữ nghĩa tốt hơn raw query string:

```javascript
function buildSearchRequest(principal, term) {
  if (typeof term !== "string" || term.length > 120) {
    throw new TypeError("Invalid search term");
  }

  return {
    size: 20,
    query: {
      bool: {
        filter: [
          { term: { tenant_id: principal.verifiedTenantId } },
        ],
        must: [
          { match: { title: term } },
        ],
      },
    },
  };
}
```

Review: index/tenant scope, fields, query operators, search result privacy, size, expensive queries và timeouts.

### 22.1. `query_string` khác text search

Một số search APIs nhận **query-string language** hỗ trợ operators, field selectors, wildcard và grouping. Đưa raw client text vào query-string parser tức là cho client điều khiển grammar của một ngôn ngữ. Nếu sản phẩm cần **keyword search**, chọn search API có semantics text phù hợp hoặc restricted DSL; không dùng một regex “sanitize search query” như bằng chứng mọi operators đã bị loại.

### 22.2. Search injection khác SQL injection

Một ứng dụng có thể parameterize SQL metadata query hoàn toàn đúng, rồi vẫn đưa raw user search string tới một query-string search interpreter. **Mỗi parser cần control riêng**, không tái sử dụng HTML/SQL escaping.


## 23. LDAP, XPath và XQuery: truy vấn động ngoài SQL

### 23.1. LDAP filter construction

LDAP filter có grammar riêng. Không nên ghép một giá trị người dùng vào raw filter:

```python
# KHÔNG NÊN:
filter_text = "(uid=" + supplied_uid + ")"
results = ldap_client.search_s(base_dn, scope, filter_text)
```

Nếu library nhận filter string, dùng **LDAP filter escaping** đúng context bằng library phù hợp, ví dụ `python-ldap`:

```python
from ldap.filter import escape_filter_chars

value = escape_filter_chars(supplied_uid)
filter_text = "(uid=" + value + ")"
```

Đây là escaping cho **filter value**, không phải distinguished name (DN). DN có quy tắc khác. Reviewer còn phải kiểm tra base DN, search scope, field/operator allowlist, directory permissions, limit kết quả và timeouts.

### 23.2. XPath variable binding

```python
# KHÔNG NÊN: client value thành XPath expression.
expression = "//user[@id='" + supplied_id + "']"
matches = root.xpath(expression)
```

Với `lxml`:

```python
matches = root.xpath(
    ".//user[@id = $wanted]",
    wanted=supplied_id,
)
```

`$wanted` là XPath variable. XML escaping bảo vệ XML source, không bảo đảm XPath expression literal syntax. Dynamic selectors cần business allowlist hoặc typed traversal.

### 23.3. XQuery và stored expressions

XQuery processors có cơ chế external variables ở nhiều implementations. Nếu ứng dụng tải `queryText` từ DB/config hoặc cho admin/partner tạo filter language:
- Ai có quyền sửa query source?
- Giá trị có external variable binding không?
- Có giới hạn functions, network/file access và external document resolution?
- Kết quả có được scope theo principal/tenant?
- Query có time/memory/result budgets không?

Một query được lưu trong database **vẫn có thể chưa tin cậy** nếu người dùng từng ghi nó.

## 24. GraphQL variables chỉ bảo vệ GraphQL source, không bảo vệ SQL ở resolver

Chống mẫu:

```javascript
// KHÔNG NÊN: raw client term vào GraphQL document source.
const document =
  'query { search(term: "' + term + '") { id } }';
```

Dùng variables:

```javascript
const document = `
  query Search($term: String!) {
    search(term: $term) { id title }
  }
`;

const data = await client.request(document, { term });
```

Nhưng resolver vẫn có thể tạo lỗi SQL:

```javascript
// KHÔNG NÊN: GraphQL variable được nối vào SQL text.
async function searchResolver(_, args, context) {
  const sql =
    "SELECT id FROM documents WHERE title = '" + args.term + "'";
  return context.db.query(sql);
}
```

Phải sửa bằng SQL parameterization ở resolver. **Mỗi parser có một boundary riêng**, không dùng GraphQL variables làm bảo đảm cho mọi downstream.

### 24.1. GraphQL query cost và authorization

GraphQL document hợp lệ vẫn có thể truy cập nhiều fields hoặc tạo resolver fan-out. Review:
- Field/resource authorization.
- Tenant scoping, DataLoader/cache separation.
- Query depth/cost, pagination.
- Variable type/size validation.
- Dynamic SQL projection names từ GraphQL selection set.
- Error masking và data leakage.

### 24.2. Server-to-server GraphQL query generation

Nếu backend xây GraphQL document dựa vào danh sách fields do client chọn, các fields phải được ánh xạ sang **schema-approved fragments**. Truyền scalar values qua variables không tự làm arbitrary field selection an toàn.

## 25. SQL do AI/LLM sinh: model output không tự trở thành trusted query

```text
User question or RAG content
  -> LLM proposes SQL / query DSL
  -> application executes result
  -> database or search engine returns data
```

Một model có thể tạo query tới private tables, cross-tenant records, expensive joins, DML/DDL không mong muốn hoặc function calls. Prompt injection qua tài liệu truy xuất cũng có thể ảnh hưởng kết quả. Dòng chữ “chỉ tạo SELECT an toàn” trong prompt **không phải enforcement**.

### 25.1. Tìm gì trong code review?

1. Raw model text có đi thẳng vào `db.execute` hoặc unsafe query API không?
2. Tool credential/DB role có quyền quá rộng không?
3. User/model có chọn schema, table, field hoặc operations tùy ý không?
4. Có AST parse đúng dialect và policy allowlist cho allowed query constructs không?
5. Row-level/tenant authorization có do server enforce không?
6. Có timeout, max rows/bytes và resource-cost limits không?
7. Có human approval cho hành động nhạy cảm không?
8. Có audit/provenance an toàn và test các tình huống prompt injection không?

Ngay cả AST chỉ có `SELECT` vẫn có thể đọc bảng không được phép hoặc gây DoS. Read-only DB account giúp giới hạn write, nhưng không tự hạn chế mọi SELECT và disclosure.

### 25.2. Chuyển kết quả model thành **business intent**

Thay vì yêu cầu SQL, có thể dùng schema:

```json
{
  "operation": "orders_by_status",
  "parameters": {
    "status": "PAID"
  }
}
```

Backend chọn `operation` từ allowlist, validate `status` và principal, rồi chạy **fixed server-owned parameterized query**. Đây là một ranh giới dễ review và test hơn raw SQL generation.

## 26. Second-order injection: stored data vẫn là dữ liệu

Một request lưu dữ liệu bằng bind parameters:

```python
conn.execute(
    "INSERT INTO saved_reports(name) VALUES (?)",
    (report_name,),
)
```

Một worker đọc lại rồi sử dụng sai:

```python
# KHÔNG NÊN: saved string bị dùng làm SQL source.
saved_name = load_saved_report_name()
sql = "SELECT id FROM saved_reports WHERE name = '" + saved_name + "'"
rows = conn.execute(sql).fetchall()
```

```mermaid
flowchart TD
    A["User creates saved value"] --> B["Parameterized INSERT"]
    B --> C["DB / cache / queue"]
    C --> D["Nightly worker or report builder"]
    D --> E{"Consumer treats value as?"}
    E -->|"Bind data"| F["Fixed query + params"]
    E -->|"Concatenate into query source"| G["Second-order injection boundary"]
    H["Reviewer checks provenance across time"] --- C
```

### 26.1. Những trường dễ che giấu query source

`savedFilter`, `queryExpression`, `whereClause`, `orderExpression`, `reportTemplate`, `customQuery`, `searchDSL`, `predicate` và `formula` đều đáng kiểm tra. Tên trường **không phải bằng chứng**; cần biết ai được sửa và chỗ nào compile/execute.

### 26.2. Config và feature flags cũng có trust boundary

Một query template trong version-controlled config do developer review khác một config mà partner có thể sửa từ self-service UI. Xác định quyền edit thực tế trước khi gắn nhãn trusted SQL fragment.

## 27. Syntax injection, authorization và query cost là ba tầng khác nhau

Một prepared query vẫn có thể:
- Đọc document tenant khác nếu thiếu authorization.
- Trả private columns do projection không hạn chế.
- Xuất dữ liệu khi caller không có quyền export.
- Chạy full scan qua wildcard search rộng.
- Trả nhiều rows hoặc tiêu thụ CPU quá mức.
- Dùng DB role quá rộng.
- Lộ raw DB error như một oracle.

### 27.1. Bind an toàn nhưng thiếu tenant scope

```python
def get_document(conn, document_id):
    return conn.execute(
        "SELECT id, private_note FROM documents WHERE id = ?",
        (document_id,),
    ).fetchone()
```

Query này an toàn trước việc value `document_id` đổi SQL syntax nhưng **không tự ngăn BOLA/IDOR**. Cần verified principal/tenant scope, resource policy và output field controls.

### 27.2. Bound `LIKE` không đồng nghĩa query rẻ

```sql
SELECT id FROM orders WHERE name LIKE ?;
```

Một pattern rộng vẫn có thể gây full-table scan. Dùng pattern policy, indexes, pagination, statement timeout, cost budget và quotas. SQL bind giải quyết **parser syntax**, không giải quyết availability.

### 27.3. Error masking là lớp riêng

Ẩn raw SQL exceptions làm giảm information disclosure, nhưng không sửa query concatenation. Error-based injection có thể vẫn gây thay đổi kết quả, timing hoặc side effects dù mọi lỗi đều là `INTERNAL_ERROR`.

## 28. Khi nào ghi finding và khi nào cần bằng chứng thêm?

Một finding hoàn chỉnh cần:
1. **Source:** dữ liệu đến từ đâu và ai có thể sửa.
2. **Propagation:** code path qua những helpers nào.
3. **Sink:** driver/query interpreter nào execute.
4. **Boundary failure:** vì sao input thay đổi syntax/operations ngoài policy.
5. **Controls:** validation, binding, allowlists hiện có.
6. **Impact:** DB privileges, data classification, tenant isolation.
7. **Remediation:** API/builder thay thế.
8. **Regression tests** dự kiến.
9. **Assumptions** và bằng chứng còn thiếu.

### 28.1. Ví dụ finding ngắn gọn

> **Phát hiện minh họa:** Route tìm kiếm dùng `sortBy` từ HTTP query để nối trực tiếp vào `ORDER BY` trong repository; `status` được bind nhưng `sortBy` không qua allowlist. **Tác động đã chứng minh:** client quyết định SQL structure ngoài sort API contract. **Khắc phục:** map business keys sang trusted columns, allowlist direction, giữ bound filter values và test dynamic query shape. **Chưa xác minh:** DB role và khả năng lộ dữ liệu ngoài quyền.

Không gắn RCE hoặc data exfiltration nếu chưa có bằng chứng.

### 28.2. Candidate findings

Nếu helper `sanitizeSort` có thể đã là allowlist nhưng chưa đọc implementation, library binding phụ thuộc version, hoặc stored routine không có trong repo, ghi **review gap** và câu hỏi cụ thể. Không vội kết luận “safe” hoặc “critical” theo tên method.


## 29. Quy trình chứng minh một query sink an toàn

```mermaid
flowchart TD
    A["Find execution sink"] --> B{"Query source or AST?"}
    B -->|"Fixed SQL"| C["Verify bind parameters"]
    B -->|"Dynamic fragments"| D{"Who controls fragments?"}
    D -->|"Trusted allowlist"| E["Check business field permissions"]
    D -->|"Untrusted strings/objects"| F["Trace source and create finding"]
    C --> G["Verify authz and resource budgets"]
    E --> G
    F --> H["Refactor to binding or typed builder"]
    H --> G
    G --> I["Document evidence and assumptions"]
```

Một query được chuẩn bị sẵn **vẫn có thể có fragment động chưa kiểm soát**. Kết luận nên là một trong ba trạng thái:
- **Confirmed issue:** đã chứng minh untrusted data ảnh hưởng query grammar/operator ngoài policy.
- **Safe under stated assumptions:** values được bind, structure do allowlist/AST điều khiển, quyền/budget được review.
- **Needs investigation:** thiếu code của adapter, DB routine, config edit policy hoặc driver semantics.

Không dùng “grep không thấy gì” làm bằng chứng toàn bộ hệ thống an toàn.

## 30. Unit tests chứng minh data khác source

### 30.1. Python SQLite in-memory

```python
import sqlite3

def setup_db():
    conn = sqlite3.connect(":memory:")
    conn.execute("""
        CREATE TABLE customers (
            id INTEGER PRIMARY KEY,
            tenant_id TEXT NOT NULL,
            email TEXT NOT NULL
        )
    """)
    conn.executemany(
        "INSERT INTO customers(id, tenant_id, email) VALUES (?, ?, ?)",
        [
            (1, "tenant-A", "o'connor@example.com"),
            (2, "tenant-B", "o'connor@example.com"),
        ],
    )
    return conn

def find_email(conn, tenant_id, email):
    return conn.execute(
        "SELECT id FROM customers WHERE tenant_id = ? AND email = ?",
        (tenant_id, email),
    ).fetchall()

def test_apostrophe_is_data():
    conn = setup_db()
    try:
        assert find_email(
            conn, "tenant-A", "o'connor@example.com"
        ) == [(1,)]
    finally:
        conn.close()

def test_tenant_predicate():
    conn = setup_db()
    try:
        assert find_email(
            conn, "tenant-B", "o'connor@example.com"
        ) == [(2,)]
    finally:
        conn.close()
```

Đây là test cho **query data semantics**. Trong production, `tenant_id` phải đến từ authenticated principal; một test tự truyền `"tenant-B"` vào repository chưa chứng minh end-user authorization đúng.

### 30.2. Node `pg`: inspect SQL text và bound values

```javascript
import test from "node:test";
import assert from "node:assert/strict";

test("lookup separates query structure from data", async () => {
  const calls = [];
  const fakePool = {
    async query(cmd) {
      calls.push(cmd);
      return { rows: [] };
    },
  };

  const input = "O'Connor";
  const principal = { verifiedTenantId: "tenant-A" };

  await findOrder(fakePool, input, principal);

  assert.equal(calls.length, 1);
  assert.match(calls[0].text, /WHERE id = \$1/);
  assert.deepEqual(calls[0].values, [
    "O'Connor",
    "tenant-A",
  ]);
  assert.equal(calls[0].text.includes(input), false);
});
```

`findOrder` là hàm ở mục 15. Unit test kiểm tra API boundary của driver, không thay integration test với production DB/ORM versions.

### 30.3. Dynamic sort allowlist tests

```javascript
import assert from "node:assert/strict";

assert.equal(
  trustedSortFragment("created", "desc"),
  "ORDER BY created_at DESC"
);
assert.throws(
  () => trustedSortFragment("unknown_field", "desc")
);
assert.throws(
  () => trustedSortFragment("created", "unknown_direction")
);
```

Không cần payload khai thác; test **unknown input không tạo SQL structure** là đủ để xác minh tính chất allowlist.

### 30.4. Property-based invariants

Với mọi value hợp schema:
- Query source/AST chỉ thay đổi bởi **trusted structural choices**.
- Input đi vào parameter collection, không vào raw query text.
- Unknown selectors/operators bị reject trước execution.
- Không âm thầm truncate/normalize làm thay resource identity.
- Principal/tenant scope không lấy từ raw user fields.
- Rejected request không gây side effects.
- Lỗi public không chứa raw SQL exception.

Một ORM có thể đổi whitespace hoặc generated aliases giữa versions; không snapshot byte-for-byte vô ích nếu có thể kiểm tra **bound parameters + AST semantics**.

## 31. Integration tests: quyền, parser boundaries và availability

| Test | Boundary | Expected |
| --- | --- | --- |
| Tên có apostrophe | SQL binding | Giữ nguyên value |
| Unicode hoặc whitespace | Encoding | Không thành syntax |
| Wrong numeric type | Schema | Reject trước DB |
| Unknown sort key | SQL structure | Reject |
| Allowed sort choices | Identifier mapping | Trusted fragments |
| List `IN` quá dài | Query cost | Limit/reject |
| `LIKE` có wildcard | Pattern grammar | Theo contract |
| ORM raw escape hatch | Query execution | Không raw interpolation |
| Stored procedure dynamic SQL | DB routine | Param inside |
| Mongo raw operator object | NoSQL | Không forward |
| Saved filter từ DB | Second order | Typed builder |
| GraphQL → SQL resolver | Multi-parser | Bind SQL value |
| Tenant A đọc resource B | Authorization | Denied/no data |
| Unexpected SQL exception | Error | Safe response, internal alert |
| Expensive query | Availability | Timeout/cap |
| LLM-generated query | Tool execution | No arbitrary privileged raw SQL |
| Driver upgrade | Regression | Binding vẫn đúng |

**Không dùng lỗi SQL parser hoặc HTTP 500 làm phép thử duy nhất.** Query có thể đổi ý nghĩa mà không ném exception. Test qua staging/ephemeral DB được phép, kết hợp query params, data results, permission checks và resource limits.

## 32. False positives khi tìm query động

- **Trusted fragments:** nối hai code-owned SQL constants không tạo untrusted syntax.
- **Typed AST builder:** query thay đổi theo business enums được phép, values vẫn bind.
- **Migrations/test fixtures:** có thể chứa static SQL hoặc intentionally vulnerable examples; kiểm tra chúng có chạy với untrusted data không.
- **Log strings:** chứa từ `SELECT` không chắc là execution sink, nhưng có thể lộ SQL/PII nếu log raw queries.
- **Helper naming:** `safeQuery`/`sanitizeSort` không đủ làm bằng chứng; phải đọc implementation và callers.

Ví dụ concat có thể hợp lệ:

```python
BASE = "SELECT id FROM users "
CONDITION = "WHERE tenant_id = ?"
sql = BASE + CONDITION
conn.execute(sql, (trusted_tenant,))
```

Nếu một fragment sau này được thay bằng HTTP value, phải review lại. **Tính tin cậy là thuộc tính của provenance và API boundary, không nằm trong tên biến.**

## 33. Remediation: từ raw string sang typed capability

Một hướng khắc phục:
1. Chuyển SQL/HQL values sang driver bind parameters.
2. Chuyển dynamic identifiers/operators/sort sang business allowlist.
3. Chuyển NoSQL raw filters sang typed DTO → fixed operators.
4. Giảm quyền DB/role và enforce tenant ACL.
5. Đặt query time/result/list budgets.
6. Dùng domain schema validation, không blacklist ký tự.
7. Áp centralized safe errors/log redaction.
8. Thêm regression tests cho cả syntax và authz.
9. Kiểm tra compatibility với client cũ.
10. Document reason nếu thực sự cần dynamic query text do privileged admin quản lý.

Sai:

```python
# KHÔNG sửa SQL concatenation bằng bộ lọc ký tự.
clean = user_input.replace("'", "").replace(";", "")
sql = "SELECT id FROM users WHERE email = '" + clean + "'"
```

Đúng: fixed SQL template và bound value; một email hợp lệ chứa apostrophe phải giữ nguyên meaning.

### 33.1. Raw query APIs cần hạn chế scope

Nếu dùng SQL raw cho reports hoặc DDL:
- Source fragments đến từ developer-owned constants.
- Identifiers từ allowlist và dialect-aware quoting.
- Scalar values bind.
- Không expose raw operators/expressions từ user.
- Least-privilege account, timeouts, limits.
- Tests inspect generated SQL + parameters.

**Không cấm máy móc mọi truy vấn động**: một typed query builder có allowlist, binding và authorization đúng là một thiết kế hữu ích.

## 34. Review comment: viết nhận xét có thể hành động

Một comment tốt:

> `listOrders()` lấy `sortBy` từ HTTP query rồi nối vào `ORDER BY`, trong khi `status` dùng bound parameter. Mình chưa thấy allowlist cho `sortBy`. Có thể map `created`/`total` sang trusted columns và `asc`/`desc` sang constants, rồi test unknown sort bị reject và SQL source không chứa raw input không?

Một comment thiếu giá trị:

> “Có nối chuỗi SQL, chắc chắn bị RCE.”

Câu thứ hai thiếu provenance, execution sink, privileges và test evidence. Nếu quyền DB hoặc capability chưa rõ, mô tả **điều đã chứng minh** và **điều cần xác minh**. Không suy RCE hoặc cross-tenant exfiltration chỉ từ một grep match.


## 35. Case study A: tìm dynamic `ORDER BY` trong API báo cáo đa tenant

### 35.1. Bối cảnh

Một API cho người dùng tìm báo cáo:

```http
GET /api/reports?status=PAID&sortBy=created&direction=desc
Authorization: Bearer ...
```

Nghiệp vụ chỉ cho:
- Filter `status` trong `NEW`, `PAID`, `ARCHIVED`.
- Sort theo `created` hoặc `total`.
- Sort direction `asc`/`desc`.
- Max page size 100.
- Chỉ xem reports thuộc tenant đã xác thực.

### 35.2. Reviewer tìm được đoạn code

```javascript
// KHÔNG NÊN:
async function listReports(db, req, principal) {
  const status = req.query.status;
  const sortBy = req.query.sortBy;

  const sql =
    "SELECT id, total_amount, created_at FROM reports " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + sortBy;

  return db.query(sql, [
    principal.verifiedTenantId,
    status,
  ]);
}
```

`tenant_id` và `status` đã bind. Nhưng `sortBy` trở thành raw SQL structure. Nếu chỉ dùng pattern “query có `$1` và `$2` nên safe”, reviewer sẽ bỏ sót.

### 35.3. Ghi lại dataflow

```text
GET /api/reports?sortBy=...
    -> req.query.sortBy
    -> local variable sortBy
    -> string concatenation after ORDER BY
    -> db.query(sql, params)
    -> PostgreSQL SQL parser
```

**Các câu hỏi cần xác minh:**
1. Gateway có allowlist `sortBy` không? Nếu có, contract có thể bị bypass qua caller khác?
2. Hàm repository có được gọi từ queue/admin service không?
3. DB role đọc các columns/tables nào?
4. Field-level permissions áp cho `total_amount` không?
5. Query timeout/result cap có hiệu lực không?
6. Public error có làm lộ DB syntax error không?

### 35.4. Bản sửa với trusted fragments

```javascript
const STATUS = new Set(["NEW", "PAID", "ARCHIVED"]);
const SORTS = new Map([
  ["created", "created_at"],
  ["total", "total_amount"],
]);
const DIRECTIONS = new Map([
  ["asc", "ASC"],
  ["desc", "DESC"],
]);

async function listReports(db, input, principal) {
  if (!STATUS.has(input.status)) {
    throw new TypeError("Unsupported status");
  }
  if (
    !SORTS.has(input.sortBy) ||
    !DIRECTIONS.has(input.direction)
  ) {
    throw new TypeError("Unsupported sort");
  }

  const limit = Number(input.limit ?? 50);
  if (!Number.isInteger(limit) || limit < 1 || limit > 100) {
    throw new TypeError("Invalid page size");
  }

  const column = SORTS.get(input.sortBy);
  const direction = DIRECTIONS.get(input.direction);

  // Chỉ trusted strings từ allowlist được ghép vào cấu trúc.
  const text =
    "SELECT id, total_amount, created_at FROM reports " +
    "WHERE tenant_id = $1 AND status = $2 " +
    "ORDER BY " + column + " " + direction + " " +
    "LIMIT $3";

  const result = await db.query({
    text,
    values: [principal.verifiedTenantId, input.status, limit],
  });
  return result.rows;
}
```

Đoạn code là **mẫu minh họa**, chưa có auth middleware, error mapping, authorization cho từng report hoặc cursor pagination. Nếu `total_amount` là field nhạy cảm, **bản thân lựa chọn `total` còn cần field-level permission**. DB/index/driver có thể yêu cầu định nghĩa tie-breaker để pagination ổn định.

### 35.5. Test review acceptance

- `created/asc` và `total/desc` tạo đúng trusted clauses.
- `sortBy` ngoài allowlist bị reject trước DB call.
- `direction` ngoài allowlist bị reject.
- `status` là bound value.
- `limit` là bounded integer và bound parameter.
- `tenant_id` do principal xác thực cấp.
- Authorized tenant A không thấy reports tenant B.
- Output không lộ fields ngoài quyền.
- SQL errors không được gửi raw tới client.
- DB role/result/time quotas phù hợp.

**Kết quả mong muốn:** reviewer có thể chứng minh dynamic sort **được giới hạn về cấu trúc và quyền**, thay vì chỉ thấy input đã được “sanitize”.

## 36. Case study B: saved filter trong database và worker chạy nền

### 36.1. Luồng dữ liệu

Một sản phẩm cho user lưu cấu hình report:

```json
{
  "name": "My weekly orders",
  "filter": {
    "status": "PAID",
    "minTotal": 100
  }
}
```

Đường đi:

```text
POST /saved-reports
  -> validate JSON
  -> parameterized INSERT to saved_reports
  -> queue report job
  -> worker reads saved_reports.filter_json
  -> builds dynamic query
  -> exports CSV
```

### 36.2. Bẫy second-order

Nếu worker nhận một `filterExpression` string và nối vào SQL:

```python
# KHÔNG NÊN:
saved_filter = get_saved_filter(report_id)
sql = "SELECT id, total FROM orders WHERE " + saved_filter
rows = db.execute(sql).fetchall()
```

thì dữ liệu có nguồn từ DB vẫn đang trở thành query grammar. Parameterized INSERT ban đầu **không bảo vệ consumer**.

### 36.3. Bản sửa: typed filter schema → fixed SQL

Ví dụ với schema rất hẹp:

```python
from decimal import Decimal

ALLOWED_STATUSES = {"NEW", "PAID", "ARCHIVED"}

def list_saved_report_orders(
    conn,
    saved_filter: dict,
    trusted_tenant_id: str,
):
    if type(saved_filter) is not dict:
        raise ValueError("Invalid saved filter")
    if set(saved_filter) != {"status", "minTotal"}:
        raise ValueError("Unexpected filter fields")

    status = saved_filter["status"]
    if type(status) is not str or status not in ALLOWED_STATUSES:
        raise ValueError("Invalid status")

    # Tránh float precision và tùy ý nhận SQL expression.
    min_total = Decimal(str(saved_filter["minTotal"]))
    if not min_total.is_finite() or min_total < 0:
        raise ValueError("Invalid minimum total")

    return conn.execute(
        """
        SELECT id, total
        FROM orders
        WHERE tenant_id = ?
          AND status = ?
          AND total >= ?
        ORDER BY id
        LIMIT 500
        """,
        (trusted_tenant_id, status, str(min_total)),
    ).fetchall()
```

**Giới hạn ví dụ:** Đoạn `Decimal(str(...))` chỉ phù hợp nếu request schema đã giới hạn input types và precision. Production cần explicit decimal parsing/scale/range, không nhận arbitrary objects hoặc số vô hạn; nếu dùng SQLite test adapter, DB numeric affinity và decimal types cần integration tests. Lấy tenant từ trusted report ownership context, **không từ JSON lưu trong DB mà user có thể sửa**.

### 36.4. Export CSV là một sink khác

Một query SQL đã an toàn vẫn có thể xuất trường user-controlled text thành CSV rồi bị spreadsheet diễn giải như formula. Cần chính sách spreadsheet-safe export **riêng**, cùng CSV serialization, row/file size limits và download authorization.

**Bài học:** Review từ source đến **tất cả downstream consumers**, không dừng ở INSERT an toàn.

## 37. Quy trình PR review thực tế

Một workflow ngắn có thể áp cho mỗi PR có thay đổi data access:

1. **Xác định diff:** endpoint/service/repository/store procedure nào thay đổi?
2. **Tìm query clients:** driver, ORM, search/LDAP/XPath, generated-query tools.
3. **Liệt kê source fields:** parameters, payload, saved filters, queue messages.
4. **Tìm điểm dựng cấu trúc:** raw strings, interpolations, builders và object spreads.
5. **Đi tới sink thực:** `execute`, `query`, `find`, `aggregate`, `search`.
6. **Phân loại values/structure:** cái gì bind, cái gì được ghép?
7. **Kiểm tra trust/provenance:** literal do code viết, allowlist, hay client input?
8. **Kiểm tra policy:** authorization, tenant, field projection, limits, errors.
9. **Soát đường khác:** background worker, caching, stored procedures, batch import.
10. **Viết test:** syntax/data separation, negative selector, ownership, cost.
11. **Đánh giá impact theo evidence:** không suy tính năng DB mà chưa xác minh.
12. **Ghi comment/finding:** file/hàm, source→sink, fix, assumptions.
13. **Xác minh lại diff sau fix:** không còn fallback raw query.
14. **Cập nhật catalog/rule:** thêm static search rule nếu pattern có thể lặp lại.
15. **Ghi review gaps:** dependencies/procedures chưa kiểm tra.

### 37.1. Đừng chỉ review controller

Một route có thể gọi service trung gian, một admin job có thể reuse repository, và một query template có thể tải từ DB. **Review theo execution flow**, không theo ranh giới một file.

### 37.2. Đừng chỉ review SQL injection

Cùng một function có thể:
- Đã parameterize SQL.
- Nhưng dùng user filename với shell string.
- Hoặc đưa data vào HTML `innerHTML`.
- Hoặc chạy XPath expression nối chuỗi.
- Hoặc cho model output gọi raw DB tool.

Mỗi parser boundary cần công cụ và bằng chứng riêng.

## 38. Anti-pattern và cách đọc đúng

| Pattern | Sai lầm review | Phán đoán đúng |
| --- | --- | --- |
| `"SELECT..." + input` | “Chỉ là text” | Tìm sink; nếu execute, review syntax |
| `db.query(sql, params)` | “Có params nên safe” | Xem phần SQL text có raw fragments |
| `PreparedStatement(sql)` | “Chắc chắn an toàn” | SQL source đã được build thế nào? |
| `ORM.query(...)` | “ORM chặn tất cả” | Xem raw HQL/SQL helpers và dynamic fields |
| `sql.Identifier(userField)` | “Quote rồi là được phép” | Cần business allowlist |
| `WHERE col LIKE ?` | “Không còn wildcard issue” | Pattern grammar vẫn có semantics |
| `IN (...)` qua `join` | “IDs đều là số” | Bind từng value/array, validate count |
| `req.body.filter` → Mongo `find` | “JSON là data thuần” | Operators là query syntax |
| `...req.body.filter` vào tenant filter | “Tenant có trong object” | Có thể bị override/DSL injection |
| Raw Elasticsearch `query_string` | “Không phải SQL nên an toàn” | Search grammar riêng |
| GraphQL variables | “Resolver SQL an toàn” | SQL sink phải bind lại |
| `xmlEscape` trước XPath | “Đã escape” | XPath variables hoặc proper literal handling |
| Stored procedure outer bind | “Routine tự an toàn” | Review dynamic SQL bên trong |
| Data load từ DB | “Nội bộ là trusted” | Provenance/second-order |
| `LLM generated SELECT` | “Chỉ SELECT nên safe” | AST/dataset/role/cost/tenant checks |
| SQL string trong unit test | “Đây là production injection” | Xác minh actual runtime sink |
| Trusted constants concat | “Nối chuỗi là lỗi” | Kiểm tra provenance, có user flow không |
| Prepared SQL query không tenant filter | “Không có injection là xong” | Kiểm tra BOLA/authorization |
| WAF chặn keywords | “Không cần fix query concat” | WAF chỉ defense in depth |
| Test chỉ HTTP 500 | “Không có error là safe” | Query semantics/params/ACL tests |

## 39. Bài tập code review có hướng dẫn

Dưới đây là ba snippets nhỏ. Hãy xác định **candidate sink**, **dữ liệu động**, **bảo vệ hiện có** và **câu hỏi cần hỏi**.

### 39.1. Snippet A

```javascript
async function lookup(pool, req) {
  return pool.query({
    text: "SELECT id FROM orders WHERE status = $1",
    values: [req.query.status],
  });
}
```

**Nhận xét:** Có SQL parameter binding cho `status`. Chưa thấy SQL syntax injection trong snippet. Nhưng cần kiểm tra input type/range, authentication/tenant scope, DB role, query cost và caller contract. Không kết luận safe hoàn toàn chỉ từ vài dòng.

### 39.2. Snippet B

```javascript
async function lookup(pool, req) {
  const sql =
    "SELECT id FROM orders WHERE tenant_id = $1 ORDER BY " +
    req.query.sort;

  return pool.query(sql, [req.auth.tenantId]);
}
```

**Nhận xét:** `sort` là candidate raw SQL structure; tenant value được bind nhưng không bảo vệ `ORDER BY`. Xác minh trust của `req.query.sort`, tìm upstream allowlist, sửa bằng map approved columns/direction. Kiểm tra `req.auth` thực sự được middleware xác minh.

### 39.3. Snippet C

```python
def lookup(conn, user_status, trusted_tenant):
    conditions = [
        "tenant_id = ?",
        "status = ?",
    ]
    sql = (
        "SELECT id FROM orders WHERE " +
        " AND ".join(conditions)
    )
    return conn.execute(
        sql,
        (trusted_tenant, user_status),
    ).fetchall()
```

**Nhận xét:** Dynamic construction nối **code-owned SQL fragments**, values vẫn bind. Đây không tự là SQL injection. Review `trusted_tenant` provenance, result limits, conditions có thể bị app sửa từ raw config/input trong tương lai không, và quyền dữ liệu.

### 39.4. Đáp án tổng quát

- **Không flag chỉ vì có string concatenation.**
- **Không approve chỉ vì có placeholder.**
- Luôn hỏi **source nào kiểm soát phần nào của query text/AST**, và test điều đó.
- Không bỏ qua authz/availability vì đang tập trung vào injection.

## 40. Checklist code review: Find dynamic query

1. Có inventory các DB/search/query clients trong phạm vi không?
2. Đã tìm execution sinks thực tế, không chỉ strings có `SELECT`?
3. Đã xác định query source, templates và dynamic fragments?
4. Có theo dõi input từ HTTP, queue, DB, file, config, AI outputs?
5. Helper/interprocedural propagation có được kiểm tra?
6. Các wrappers `db.run`/`repository.search` có được mở implementation?
7. Driver/ORM/DB dialect version có được xác nhận?
8. Query text có nối user-controlled strings không?
9. Python f-string/format/% có tạo SQL source không?
10. Java/C# string interpolation có được đưa tới raw execution API?
11. Node plain template string khác tagged safe API có được phân biệt?
12. Raw/unsafe/literal escape hatches có nhận input không?
13. Values có driver binding đúng API và type không?
14. Placeholder có được tự thay bằng string interpolation không?
15. Dynamic `ORDER BY` fields/direction có allowlist?
16. Dynamic table/column/schema/identifier có business permissions?
17. Có dùng identifier quoting đúng dialect mà không bỏ allowlist?
18. `LIMIT`/`OFFSET` có bounded integer và timeout?
19. `IN` list có binding/array API và max count?
20. `LIKE` pattern policy có tách khỏi SQL binding?
21. Có SQL builder AST/criteria nhưng vẫn cho raw operators?
22. ORM/HQL/JPQL có dùng parameters đúng cách?
23. Stored routines có dynamic SQL bên trong được bind?
24. DB role/`SECURITY DEFINER`/search path có đúng quyền?
25. NoSQL filter có bị lấy nguyên từ request object không?
26. Object spreads/merges có thể ghi đè tenant scope?
27. NoSQL aggregation pipeline stages có allowlist?
28. Search `query_string` có grammar/cost controls?
29. LDAP filter và DN escaping có đúng context?
30. XPath/XQuery có variable binding hay raw expression?
31. GraphQL variables có được bind lại tại SQL resolver?
32. GraphQL selection fields có thể ảnh hưởng projection trái quyền?
33. Saved report/filter từ DB có được coi là untrusted ở consumer?
34. Config/feature flag query templates có quyền edit ra sao?
35. LLM-generated query có allowed datasets/AST/permissions/cost?
36. Query có tenant/row/field authorization đầy đủ?
37. Query có index/result/row/time budgets?
38. DB errors có bị lộ ra public response không?
39. Logs có chứa SQL parameters/secrets không?
40. Có positive tests với dấu apostrophe/Unicode hợp lệ?
41. Có negative tests cho unknown sort/operator/table names?
42. Có kiểm tra query text khác bound params trong unit tests?
43. Có DB integration tests theo đúng driver version?
44. Có test resource/tenant isolation với hai principals?
45. Có test second-order flow từ DB/queue/worker?
46. Các false positives có safe justification không?
47. Những code paths không thấy implementation có được ghi review gap?
48. PR comment có chỉ rõ source→sink, impact và remediation?
49. Có kiểm tra fix không tạo raw fallback paths?
50. Có test regression khi upgrade ORM/driver hoặc đổi DSL?

**Không dùng checklist như công cụ đánh dấu máy móc.** Một câu trả lời “có parameterized query” chưa đủ nếu `ORDER BY` vẫn raw, tenant filter có thể bị ghi đè, hoặc search expression đi qua một parser khác.

## 41. Câu hỏi tự đánh giá

1. “Dynamic query” có luôn đồng nghĩa với injection không?
2. Tại sao cần tìm **execution sink** chứ không chỉ search `SELECT`?
3. Phân biệt source-first và sink-first review như thế nào?
4. Tại sao một value nằm trong database vẫn có thể untrusted?
5. Query structure và bound values khác nhau về cơ chế ra sao?
6. Vì sao SQL có `?` không tự bảo đảm toàn bộ query an toàn?
7. Một `ORDER BY` lấy từ user phải được giới hạn ra sao?
8. Identifier quoting có thay business allowlist không?
9. Vì sao `PreparedStatement` vẫn có thể chứa raw SQL fragments?
10. Python `psycopg` placeholder `%s` khác Python percent-formatting thế nào?
11. SQLAlchemy `text()` có tự sanitize một string được nối không?
12. Khi nào SQLAlchemy Core query builder hữu ích hơn raw text?
13. HQL/JPQL injection có thể xảy ra trong ORM không?
14. Node `pg` `text`/`values` phân tách data/syntax như thế nào?
15. Plain JavaScript template literal và tagged SQL template khác nhau ở đâu?
16. Vì sao Prisma unsafe/raw APIs cần review đặc biệt?
17. EF Core `FromSqlRaw` và `FromSqlInterpolated` khác nhau theo cách nào?
18. Một `fmt.Sprintf` trong Go là finding hay chỉ là candidate?
19. SQL stored procedure có thể injection dù outer API bind không?
20. `LIKE` wildcards có phải SQL injection khi parameterized?
21. Cần bảo vệ `IN` list và max count ra sao?
22. JSON object chuyển thành MongoDB filter có thể là query syntax không?
23. Tại sao raw object spread có thể phá tenant scoping?
24. Elasticsearch `query_string` có grammar riêng cần kiểm tra gì?
25. LDAP filter escape có dùng được cho distinguished names không?
26. XML escape có giải quyết XPath literal injection không?
27. GraphQL variables có bảo vệ SQL trong resolver không?
28. Một generated SQL query từ LLM có được tin chỉ vì model được dặn “SELECT only”?
29. Tại sao một AST chỉ có `SELECT` vẫn có thể lộ dữ liệu?
30. Second-order injection có thể xuất hiện ở worker thế nào?
31. Prepared query không có tenant filter bị lỗi gì?
32. Tại sao query cost vẫn cần giới hạn khi đã parameterized?
33. Kết quả grep có thể false positive vì lý do gì?
34. Cần bằng chứng nào để đóng finding “safe under stated assumptions”?
35. Test query text và parameter array mạnh hơn test chỉ HTTP 500 ở đâu?
36. Test data chứa apostrophe cho ta biết điều gì?
37. Test unknown sort cho ta biết điều gì?
38. Một PR review comment tốt nên chứa những thông tin nào?
39. Khi nào nên ghi “needs investigation” thay vì “critical”?
40. Quy tắc một câu nào giúp tránh nhầm lẫn giữa dữ liệu và query syntax?

## 42. Tổng kết

**Find dynamic query** là kỹ năng đi từ **điểm thực thi query** tới **nguồn dữ liệu điều khiển cấu trúc và giá trị**, rồi quyết định liệu một untrusted value có thể trở thành parser syntax, operator hoặc query capability ngoài chính sách hay không. Cần kết hợp **text search, IDE/call graph, AST/taint analysis và manual dataflow reasoning** để tìm đúng code paths mà không bị nhiễu bởi những truy vấn động hợp lệ.

Đối với SQL/ORM/HQL/JPQL, ưu tiên **fixed query structure với bind parameters**. Với tên cột/bảng, sort direction, projection, joins và operators không thể bind như ordinary values, dùng **trusted business allowlists, typed builders và dialect-aware identifier APIs**. Với NoSQL/search engines, không forward raw JSON filters/DSL/query-string expressions; với LDAP/XPath/XQuery, dùng binding hoặc escaping đúng parser; với GraphQL, giữ variables ngoài GraphQL source rồi tiếp tục bảo vệ SQL/NoSQL ở resolver. Stored data, saved filters, queue messages và LLM-generated queries vẫn cần trust-boundary review khi được tiêu thụ.

Một query có SQL binding đúng vẫn có thể lộ tài liệu tenant khác hoặc gây availability issues; vì vậy **authorization, least privilege, error masking, result/time limits và output encoding** phải được kiểm tra độc lập. Test mạnh nhất không chỉ hỏi “có trả lỗi không”, mà xác nhận **untrusted values nằm trong parameter collection, query grammar chỉ thay đổi theo trusted choices**, và caller không vượt quyền hoặc tạo side effects ngoài dự định.

**Câu hỏi code review cốt lõi:** “Tại query execution sink này, ai có thể thay đổi **cú pháp được thực thi**, ai chỉ được cung cấp **dữ liệu được bind**, và chúng ta đã chứng minh điều đó bằng code path, quyền thực tế và regression tests chưa?”








