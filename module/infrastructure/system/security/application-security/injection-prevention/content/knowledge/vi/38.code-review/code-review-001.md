# Find string concatenation: rà soát phép nối chuỗi có thể dẫn đến injection

## 1. “Find string concatenation” trong code review nghĩa là gì?

**Find string concatenation** là một bước rà soát source code nhằm phát hiện nơi chương trình **ghép những phần dữ liệu thành chuỗi mới** rồi đưa chuỗi đó tới một thành phần có thể **diễn giải nó như cú pháp hoặc lệnh**. Đây là một tín hiệu quan trọng khi tìm injection, bởi một giá trị ban đầu là dữ liệu có thể trở thành một phần của SQL, NoSQL expression, shell command, LDAP filter, XPath, template, HTML, JavaScript, CSS, URL, CSV hoặc prompt chỉ qua một phép ghép chuỗi.

Trong chương **Code review** của mô-đun **Injection Prevention**, bài học này phục vụ mục tiêu phát hiện và ngăn lỗi khi dữ liệu không tin cậy được diễn giải như **lệnh, truy vấn hoặc cú pháp thực thi**. Phạm vi mô-đun gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

**Điểm quan trọng:** **không phải mọi phép nối chuỗi đều là lỗ hổng**. Một chuỗi được ghép để hiển thị trong DOM bằng `textContent` có thể hoàn toàn an toàn. Nguy cơ xuất hiện khi **một thành phần từ nguồn ít tin cậy có thể chi phối grammar của sink**, thay vì chỉ là giá trị dữ liệu.

### Hai ví dụ khác nhau về bản chất

```js
// NGUY HIỂM: dữ liệu từ request được chèn vào SQL source.
const sql = "SELECT id FROM users WHERE email = '" +
  req.query.email + "'";
await db.query(sql);

// TỐT: cấu trúc SQL cố định, email là bound value.
const sqlSafe = "SELECT id FROM users WHERE email = $1";
await db.query(sqlSafe, [req.query.email]);
```

```js
// Nối text không tự là injection nếu sink giữ nó là text.
const message = "Tìm kiếm: " + String(req.query.q ?? "");
target.textContent = message;
```

Bài không dừng ở việc “tìm dấu `+`”. Nó hướng dẫn một quá trình **source → biến đổi → phép nối → sink → parser → ảnh hưởng**.

### Sau bài này, bạn có thể

1. Liệt kê cú pháp nối chuỗi thường gặp trong JavaScript/TypeScript, Python, Java, Go, C#, PHP và các hệ template.
2. Tìm **cả nối chuỗi trực tiếp lẫn gián tiếp** qua helper, interpolated string, `StringBuilder`, `format` và collections.
3. Dùng tìm kiếm văn bản để khoanh vùng, rồi dùng **AST/data-flow/taint reasoning** để xác minh.
4. Phân biệt giá trị có thể bind bằng parameters với **identifier, operator, keyword hoặc template source** cần allowlist hay API typed.
5. Xác định rủi ro tại các sink SQL/NoSQL, OS command, LDAP/XPath, HTML/JS/CSS/URL, CSV/log và LLM.
6. Viết review comments có evidence và hướng sửa cụ thể, không tạo false positives vì mọi phép nối đều bị coi là xấu.
7. Thiết kế unit/integration tests kiểm tra **cấu trúc sink không đổi**, dữ liệu vẫn là giá trị và không phát sinh side effects ngoài ý định.
8. Ưu tiên triage và theo dõi remediation trong quy trình pull request.

## 2. Phép nối chuỗi là tín hiệu, không phải bằng chứng

Một phép nối có thể phục vụ nhiều mục đích:

| Mục đích | Ví dụ | Đánh giá ban đầu |
| --- | --- | --- |
| Text hiển thị | `"Xin chào " + displayName` đưa vào `textContent` | Có thể an toàn |
| URL query | `"/search?q=" + encodeURIComponent(q)` | Cần xem URL scheme, origin và điểm dùng |
| SQL source | `"WHERE name='" + name + "'"` | Nguy cơ SQL injection |
| OS command string | `"tool " + filename` đưa vào shell | Nguy cơ command injection |
| CLI argv list | `["--input", filename]` với tool cố định | Tốt hơn, còn phải kiểm tra option/path |
| Log text | `"Invalid input: " + raw` | Có thể log forging/leak |
| Template source | `templateEngine.renderString("Hi " + text)` | Có thể SSTI |
| HTML raw source | `"<p>" + text + "</p>"` đưa vào `innerHTML` | Có thể XSS |
| SQL identifier | `"ORDER BY " + sortField` | Cần allowlist identifier |
| LLM message | `"System: " + retrievedText` | Phải xem trust level, tool authority |

**Chỉ thấy phép nối thì chưa thể kết luận.** Reviewer phải trả lời:

- Các mảnh chuỗi có nguồn từ đâu? Hằng số trusted hay từ client/queue/DB/third party?
- Có transformation nào trước khi nối? Decode, normalize, escape, cast, validate?
- Chuỗi sau nối đi đâu? Logger, JSON serializer, `db.query`, `innerHTML`, `exec`, template compiler hay một hệ thống downstream?
- Sink hiểu chuỗi như **text/data**, **query syntax**, **HTML markup**, **command language** hay **instruction**?
- Có authorization và resource scoping độc lập không?
- Chứng cứ nào cho thấy input làm thay đổi syntax/behavior ngoài contract?

**Một finding có chất lượng phải gắn với sink và đường dữ liệu, không chỉ với operator nối chuỗi.**

## 3. Mô hình source → transform → concat → sink

```mermaid
flowchart TD
  A["Untrusted source: HTTP, queue, DB, file"] --> B["Decode / normalization / validation"]
  B --> C["Concatenation / interpolation / formatting"]
  C --> D{"Sink xử lý thế nào?"}
  D -->|"Text/data API"| E["Kiểm tra context + quyền"]
  D -->|"SQL / LDAP / XPath"| F["Query grammar có thể đổi"]
  D -->|"Shell / CLI"| G["Command / option grammar có thể đổi"]
  D -->|"HTML / JS / CSS"| H["Markup / code context có thể đổi"]
  D -->|"Template / prompt"| I["Expression / instruction có thể đổi"]
  F --> J["Binding / allowlist / typed APIs"]
  G --> J
  H --> J
  I --> J
  E --> K["Đánh giá kết quả"]
  J --> K
```

### Source có thể không ở cùng hàm với phép nối

```js
function formatFilter(value) {
  return "name = '" + value + "'";
}

async function listUsers(req) {
  const filter = formatFilter(req.query.name);
  return db.query("SELECT * FROM users WHERE " + filter);
}
```

Nếu chỉ tìm trong hàm `listUsers`, reviewer thấy chuỗi `filter` có vẻ “đã được helper xử lý”. Cần mở định nghĩa `formatFilter` và truy ngược `value` về request. Một số lỗi còn đi qua DTO, cache, message broker hoặc DB trước khi tới sink.

### Sink có thể ở một hàm khác

```js
function buildMessage(text) {
  return "<strong>" + text + "</strong>";
}

function renderError(container, msg) {
  container.innerHTML = msg;
}

// Hai hàm kết hợp tạo đường untrusted text -> HTML source.
renderError(node, buildMessage(req.query.error));
```

Nói cách khác, **đường nối và đường thực thi có thể cách nhau nhiều lớp**. Đây là lý do tìm kiếm dấu `+` cần đi kèm call graph và taint/data flow.

## 4. Những nguồn input phải xem là không tin cậy

Nguồn không tin cậy không chỉ gồm `req.query` và `req.body`.

| Nguồn | Ví dụ | Vì sao cần review |
| --- | --- | --- |
| HTTP query/path/body | Search term, item ID, filter | Client trực tiếp chọn giá trị |
| Headers/cookies | User-Agent, custom headers, session data | Dữ liệu có thể giả mạo hoặc bị sửa |
| Upload metadata | Filename, MIME type, archive entry | Có thể ảnh hưởng file path/CLI output |
| Database record | Comment, profile, imported catalog | Có thể xuất phát từ user trong quá khứ |
| Queue/event | Webhook, event payload, job name | Publisher/contract có thể thay đổi |
| Third-party API | Error detail, URL, search result | Không có quyền tin tưởng tuyệt đối |
| Config không có integrity bảo đảm | Tenant rule, admin-defined template | Một bên khác có thể chỉnh |
| Search index | Snippets, document metadata | Có thể chứa untrusted text |
| Log file | Request paths hoặc prior errors | Dễ gây second-order injection |
| LLM/retrieval results | Tool output, retrieved passages | Có thể chứa instruction giả |

**Dữ liệu đã lưu trong database không tự trở thành trusted.** Nếu tác giả comment từng nhập text chứa markup, việc đọc lại từ DB rồi ghép vào HTML vẫn có thể là stored XSS.

### Phân loại theo provenance

Trong code review, ghi rõ biến:

```text
UNTRUSTED: req.query.sort
TRUSTED_CONFIG: SORT_COLUMNS constant map
AUTHORIZED_DATA: user row after tenant scoping
DERIVED: selectedColumn = SORT_COLUMNS[req.query.sort]
SINK: db.query("ORDER BY " + selectedColumn)
```

Bản thân `selectedColumn` đã được chọn qua registry **có thể** an toàn hơn nhiều so với nối raw `sort`. Reviewer cần kiểm tra registry có thật sự do server quản lý, không chứa giá trị runtime do user chỉnh, và cách sử dụng có giới hạn phù hợp.

## 5. Nhận diện tất cả những kiểu nối chuỗi

Tìm riêng `+` là thiếu. Những biểu thức sau có thể tạo cùng một string:

| Ngôn ngữ | Cú pháp cần tìm | Ghi chú |
| --- | --- | --- |
| JavaScript/TypeScript | `a + b`, `a += b` | Có thể coercion; phân tích type |
| JavaScript/TypeScript | Template literal `${value}` bên trong backticks | Không có `+` nhưng vẫn interpolation |
| JavaScript | `[].join(" ")`, `String(value)` kết hợp | Join tạo command/SQL source |
| Python | `a + b`, f-string, `str.format`, `"%s" % x` | F-string không tự parameterize SQL |
| Java | `"..." + value`, `StringBuilder.append`, `String.format` | Builder vẫn tạo source string |
| C# | Interpolated string, `string.Concat`, `StringBuilder.Append` | Interpolation không bảo đảm SQL binding |
| Go | `fmt.Sprintf`, `strings.Builder`, `strings.Join` | `fmt.Sprintf` chỉ format string |
| PHP | `.`, `.=`, double-quoted interpolation | Query strings và HTML thường gặp |
| Ruby | `+`, `<<`, interpolation `#{value}` | Cần kiểm tra sink cuối |
| SQL stored procedure | `CONCAT` hoặc dynamic SQL strings | SQL trong database cũng là source |
| Template code | Raw/unsafe HTML helpers, runtime template compile | Phải phân biệt bind data với compile source |

**Ghi chú:** JavaScript template literal dùng `${value}` bên trong backticks, còn Ruby dùng `#{value}` trong double-quoted strings. Tính nguy hiểm không nằm ở ký hiệu cụ thể mà ở chỗ interpolation được dùng làm **source** cho parser tiếp theo.

### Những cách “không có dấu nối” cũng cần review

```python
# Không có dấu cộng nhưng vẫn tạo SQL source từ user input.
sql = f"SELECT id FROM users WHERE email = '{email}'"

# Format method cũng không bind parameter.
sql = "SELECT id FROM users WHERE email = '{}'".format(email)

# '%' của Python cũng tạo chuỗi thông thường.
sql = "SELECT id FROM users WHERE email = '%s'" % email
```

Đối lập với ba trường hợp trên, DB API có thể nhận `sql` và `params` **ở hai tham số riêng**, khi đó driver thực hiện binding. Reviewer phải đọc **chữ ký hàm query thực tế**, không suy từ việc trong source có ký hiệu `%s`.

## 6. Khoanh vùng nhanh bằng tìm kiếm văn bản

Một lượt tìm kiếm văn bản giúp dựng danh sách candidate trước khi kiểm tra AST/data-flow. Dùng công cụ phù hợp với repository, chẳng hạn `rg` (ripgrep), IDE “Find usages”, code search hoặc SAST.

### Ví dụ lệnh tìm kiếm gợi ý

```sh
# Các mẫu chỉ để định hướng; KHÔNG phải detector hoàn chỉnh.
rg -n 'query\(|execute\(|exec\(|spawn\(|ProcessBuilder|subprocess|innerHTML|outerHTML'
rg -n 'StringBuilder|String\.format|fmt\.Sprintf|join\(|renderString|eval\('
rg -n 'ORDER BY|GROUP BY|FROM |WHERE |INSERT INTO|UPDATE |DELETE FROM'
rg -n 'shell:\s*true|shell=True|sh -c|cmd /c|powershell'
```

Những tìm kiếm này có thể tạo nhiều kết quả, hoặc bỏ sót wrapper gọi sink qua alias. **Không dùng grep output làm danh sách vulnerability cuối cùng.**

### Thu hẹp phạm vi thông minh

1. Bắt đầu từ **high-risk sinks**: database driver, process API, HTML parsers, template compiler.
2. Tìm **callers** của wrapper quanh các sink này.
3. Truy ngược những tham số từ request, queue, file và DB.
4. Kiểm tra **biến đổi trước và sau** phép nối.
5. Ghi lại sinks chưa tìm thấy bằng text search, bổ sung AST/SAST.
6. Ưu tiên code mới hoặc code vừa thay đổi trong PR, nhưng vẫn xem đường data-flow cũ được kích hoạt bởi thay đổi đó.

### Cẩn trọng khi tìm pattern

- Một template literal có thể nằm cách sink vài dòng hoặc được return từ helper.
- `StringBuilder` có thể nằm trong class dùng chung.
- ORM query-builder có thể an toàn ở value binding nhưng nguy hiểm nếu nhận raw SQL fragments.
- Source code generated/vendor/minified có thể cần policy review khác.
- Một snippet chứa SQL để **giảng dạy** hoặc test fixture không phải sink thực.

## 7. AST và taint analysis: từ matching đến đường dữ liệu

**AST (Abstract Syntax Tree)** phân biệt biểu thức code với text xuất hiện trong comment/string. Ví dụ AST có thể tìm:

- Binary expression với operator `+`.
- Template literal có interpolation.
- Call expression `format`/`join`.
- Invocation của các sink `query`, `exec`, `innerHTML`.
- Assignment và return value đi qua nhiều hàm.

**Taint analysis** theo dõi nguồn ít tin cậy qua biến đổi và kiểm tra có đi tới sink không. Nó thường có mô hình:

```text
Sources:
  HTTP request fields, headers, files, queue, DB records

Propagators:
  concatenation, interpolation, format, append, return, join

Sanitizers/validators:
  context-specific, bounded, not automatically universal

Sinks:
  SQL source, shell source, HTML parse sinks,
  template compile, LDAP/XPath expression, URL navigation

Finding:
  source -> propagation chain -> sink
```

### Vì sao sanitizer phải theo context?

Một hàm `escapeHtml` có thể phù hợp cho **HTML text** nhưng không tự an toàn cho SQL source hoặc shell. `encodeURIComponent` encode URL component, không xác minh URL scheme/origin hoặc quyền truy cập. `JSON.stringify` tạo JSON string, nhưng nếu nhúng JSON vào **HTML `<script>` raw-text context**, vẫn cần xử lý phù hợp. Một taint engine quá rộng khi xem mọi hàm tên `sanitize` là “clean” sẽ bỏ sót lỗi.

### Giới hạn của công cụ

- Dynamic dispatch, reflection, native bindings và framework magic có thể làm mất data-flow.
- Query builders có API safe/unsafe lẫn nhau.
- Alias, async callbacks và inter-service paths làm việc trace khó hơn.
- String được lấy từ DB/cache có thể bị thiếu provenance.
- Tool có thể tạo false positive vì một sink luôn nhận **constant trusted string**.

**Code review của con người cần kiểm tra đường dữ liệu cụ thể và semantics của API**, không chỉ dựa vào severity do analyzer gắn.

## 8. SQL injection: phép nối ở WHERE, VALUES và LIKE

### Anti-pattern: ghép value vào SQL

```js
async function findUser(db, email) {
  const sql =
    "SELECT id, email FROM users WHERE email = '" +
    email +
    "'";
  return db.query(sql);
}
```

Khi `email` không đáng tin, nội dung của nó trở thành **một phần SQL source**. Bất kể có validate email bằng regex hay không, thiết kế đúng hơn là tách cú pháp SQL khỏi dữ liệu.

### Sửa bằng parameter binding

```js
async function findUser(db, email) {
  const sql =
    "SELECT id, email FROM users WHERE email = $1";
  return db.query(sql, [email]);
}
```

Đây là cú pháp placeholder kiểu PostgreSQL (ví dụ thư viện `pg`). Các driver khác dùng `?`, named parameters hoặc cơ chế riêng. **Không tự nối dấu quote quanh placeholder**; driver nhận value qua kênh binding.

### Phân biệt nối SQL constants và input

```js
const sql =
  "SELECT id, email " +
  "FROM users " +
  "WHERE active = TRUE";
```

Chỉ nối **hằng số trusted** không có nghĩa tự sinh SQL injection. Reviewer vẫn có thể đề xuất cải thiện readability, nhưng không nên tạo finding security khi không có input không tin cậy đi vào source.

### LIKE và wildcard semantics

Dùng parameter binding vẫn cần quyết định policy cho ký tự wildcard `%` và `_`:

```js
// Giá trị được bind, không ghép vào SQL source.
const rows = await db.query(
  "SELECT id FROM products WHERE title ILIKE $1",
  ["%" + searchText + "%"]
);
```

Ở đây phép nối tạo **giá trị parameter**, không phải SQL source. Nó tránh SQL injection ở cấu trúc query, nhưng người dùng vẫn có thể ảnh hưởng tới semantics wildcard. Nếu sản phẩm muốn tìm **literal substring**, cần escape wildcard theo SQL dialect và dùng `ESCAPE` đúng cách; thêm length limits và query timeout.

**Một phép nối có thể an toàn đối với injection nhưng vẫn có rủi ro business logic hoặc resource exhaustion.**

## 9. SQL identifier, ORDER BY và LIMIT: nơi parameterization không đủ

DB parameters thường bind **giá trị**, không bind tên bảng/cột, keyword hoặc hướng sắp xếp. Mẫu sau rất đáng kiểm tra:

```js
// KHÔNG NÊN:
const sql = "SELECT id, title FROM products ORDER BY " +
  req.query.sort;
await db.query(sql);
```

### Dùng allowlist cho cấu trúc

```js
const SORT_COLUMNS = Object.freeze({
  newest: "created_at",
  title: "title",
  price: "price_cents",
});

const SORT_DIRECTIONS = Object.freeze({
  asc: "ASC",
  desc: "DESC",
});

function selectSort(sortKey, directionKey) {
  const column =
    typeof sortKey === "string" &&
    Object.hasOwn(SORT_COLUMNS, sortKey)
      ? SORT_COLUMNS[sortKey]
      : SORT_COLUMNS.newest;

  const direction =
    typeof directionKey === "string" &&
    Object.hasOwn(SORT_DIRECTIONS, directionKey)
      ? SORT_DIRECTIONS[directionKey]
      : SORT_DIRECTIONS.desc;

  return { column, direction };
}

async function listProducts(db, req) {
  const { column, direction } = selectSort(
    req.query.sort, req.query.direction
  );

  const sql =
    "SELECT id, title FROM products ORDER BY " +
    column + " " + direction +
    " LIMIT $1";

  return db.query(sql, [50]);
}
```

**Có phép nối nhưng được giới hạn bởi registry**: `column` và `direction` chỉ là những hằng số trusted do server quản lý. Reviewer cần xác minh input không thể sửa registry; không spread raw object hoặc dùng fallback `|| req.query.sort`.

### Các chi tiết cần xem

- Enum có được xác thực nghiêm ngặt? `Object.hasOwn` tránh truy cập inherited property từ input.
- Có cho client chọn tên bảng hoặc schema ngoài tập được phép không?
- Tên identifier có được quote theo SQL dialect khi cần không?
- Nếu `LIMIT`/`OFFSET` nhận từ input, có parse thành integer, bound/range và timeout không?
- Dynamic filters được compose bằng **typed builder** hay raw SQL fragment?
- Stored procedures có dùng dynamic SQL source bên trong không?

**Đừng thay bằng cách dùng `escapeSql(value)` cho cả identifier và value.** Hai ngữ cảnh khác nhau.

## 10. ORM và query builder: API “đẹp” vẫn có đường raw

Một ORM có thể cung cấp API an toàn cho values nhưng cũng hỗ trợ **raw SQL**:

```ts
// Pattern cần review: ghép raw fragment.
const fragment = "created_at > '" + inputDate + "'";
return repository.query(
  "SELECT id FROM orders WHERE " + fragment
);
```

### Hướng đúng hơn

```ts
const query = repository
  .createQueryBuilder("order")
  .where("order.createdAt > :from", {
    from: validatedDate,
  })
  .andWhere("order.tenantId = :tenant", {
    tenant: trustedTenantId,
  });

return query.getMany();
```

Ví dụ minh họa semantics kiểu TypeORM; cú pháp và mapping field phải được xác minh theo thư viện/phiên bản thực tế.

### Review checklist cho ORM

1. `raw`, `literal`, `unsafe` hoặc string-based query APIs có xuất hiện không?
2. Parameter API thật sự bind value hay chỉ nội suy string?
3. ORM builder có cho input tùy ý chọn column/operator không?
4. Tenant/owner filters có luôn được áp đúng nhánh query?
5. SQL generated thực tế được kiểm tra ở integration test chưa?
6. Query logs có lộ raw parameters/PII không?
7. Pagination, sort và search có bounded resources không?
8. Đường “count”, “export”, “bulk delete” có tái sử dụng an toàn không?

**Tên thư viện hay tên helper không đủ bảo chứng.** Hãy xem lời gọi thực tế tới DB driver và tài liệu API cho từng loại parameter.

## 11. Python: f-string, format và DB-API placeholders

Trong Python, f-string tiện nhưng **không parameterize SQL**:

```python
# KHÔNG NÊN:
query = f"SELECT id FROM accounts WHERE email = '{email}'"
cursor.execute(query)
```

Cách đúng phụ thuộc DB driver:

```python
# Ví dụ DB-API driver hỗ trợ %s placeholders
# như psycopg; không dùng Python string formatting.
cursor.execute(
    "SELECT id FROM accounts WHERE email = %s",
    (email,),
)
```

### Phân biệt hai cách có ký hiệu giống nhau

```python
# NGUY HIỂM: toán tử % làm string interpolation trước driver.
query = "SELECT id FROM accounts WHERE email = '%s'" % email
cursor.execute(query)

# AN TOÀN HƠN: driver nhận text và values riêng.
cursor.execute(
    "SELECT id FROM accounts WHERE email = %s",
    (email,),
)
```

Tên placeholder, rules về tuple/list và cách bind identifiers tùy driver. Nếu cần dynamic identifiers, dùng **API identifier composition** của driver và allowlist tên được phép thay vì đưa tên cột như một parameter value.

### String join và fragments

```python
# Cần review: fragments có từ user không?
where_clause = " AND ".join(predicates)
query = "SELECT id FROM accounts WHERE " + where_clause
```

Nếu `predicates` là **chuỗi raw được dựng từ user**, rủi ro vẫn tồn tại. Nếu đây là fragments do code chọn từ tập cố định và values được bind riêng, có thể an toàn. Reviewer phải nhìn **cách tạo từng element**, không chỉ dòng `join`.

## 12. Java JDBC: StringBuilder không làm query an toàn hơn

### Anti-pattern

```java
StringBuilder sql = new StringBuilder();
sql.append("SELECT id FROM users WHERE email = '");
sql.append(userEmail);
sql.append("'");

Statement st = connection.createStatement();
ResultSet rs = st.executeQuery(sql.toString());
```

`StringBuilder` chỉ là công cụ ghép chuỗi. `Statement.executeQuery` vẫn nhận một **SQL source string**.

### Sửa bằng PreparedStatement

```java
String sql =
    "SELECT id FROM users WHERE email = ?";

try (PreparedStatement st =
         connection.prepareStatement(sql)) {
    st.setString(1, userEmail);
    try (ResultSet rs = st.executeQuery()) {
        while (rs.next()) {
            // Xử lý record đã qua authorization.
        }
    }
}
```

### Review nhanh Java

- Tìm `Statement`, `createStatement`, `executeQuery` và `executeUpdate`.
- Tìm `StringBuilder.append` ở gần query/LDAP/HTML/command sinks.
- Tìm `String.format` và `MessageFormat.format` tạo SQL/source.
- Tìm `Runtime.getRuntime().exec` và `ProcessBuilder`, đặc biệt khi gọi shell.
- Tìm `@Query(nativeQuery = true)`/dynamic query strings.
- Kiểm tra prepared statements **không được tự ghép identifiers raw**.
- Kiểm tra stored procedure có dynamic SQL bên trong.

**Không phải mọi `PreparedStatement` đều tự động an toàn nếu SQL source được ghép từ raw input trước khi prepare.** Đặc biệt các identifiers và optional clauses phải do code quyết định.

## 13. NoSQL: nối chuỗi và object merging đều cần review

NoSQL injection không chỉ đến từ nối chuỗi. Nhiều MongoDB/NoSQL APIs nhận **object filter**, và user có thể đưa operator object hoặc tên field không được phép.

### Anti-pattern object pass-through

```js
// KHÔNG NÊN: caller quyết định query grammar.
const filter = req.body.filter;
const records = await collection.find(filter).toArray();
```

### Anti-pattern xây JSON query bằng string

```js
// KHÔNG NÊN: tạo JSON source bằng nối input.
const source = '{"email":"' + req.body.email + '"}';
const filter = JSON.parse(source);
```

Chuỗi này vừa dễ lỗi quoting, vừa làm mờ trust boundary.

### Hướng đúng: typed predicate cố định

```js
function customerFilter(trustedTenantId, rawCustomerId) {
  if (typeof rawCustomerId !== "string" ||
      rawCustomerId.length > 52) {
    throw new Error("INVALID_CUSTOMER_ID");
  }
  const match = /^cus_[A-Za-z0-9_-]{1,48}$/.exec(rawCustomerId);
  if (match === null || match[0] !== rawCustomerId) {
    throw new Error("INVALID_CUSTOMER_ID");
  }

  return {
    tenantId: trustedTenantId,
    customerId: rawCustomerId,
  };
}

// Query object keys do code kiểm soát.
const filter = customerFilter(tenantId, req.body.customerId);
const records = await collection.find(filter, {
  projection: { _id: 1, customerId: 1 },
  maxTimeMS: 2000,
}).limit(50).toArray();
```

**Lưu ý:** `$` trong JavaScript có thể khớp trước newline cuối. Vì vậy đoạn code dùng `exec` rồi so `match[0]` với toàn bộ input để thực hiện **full-match**, không chỉ gọi `.test`. Kiểm tra shape chưa chứng minh ID thuộc tenant; quyền và resource scope vẫn cần kiểm tra riêng.

NoSQL `$where`, server-side script, aggregation pipelines và ORM “raw filter” cần policy riêng. **Đừng cho input điều khiển operator hoặc field name** nếu contract chỉ cho chọn một giá trị.

## 14. OS command: nối shell string và nối argument

### Nguy hiểm: ghép shell command

```js
import { exec } from "node:child_process";

function inspectFile(rawName) {
  // KHÔNG AN TOÀN: rawName trở thành shell source.
  exec("file " + rawName);
}
```

### Tốt hơn: executable cố định, argument list

```js
import { execFile } from "node:child_process";

function inspectAuthorizedFile(authorizedPath, callback) {
  execFile(
    "/usr/bin/file",
    ["--", authorizedPath],
    {
      shell: false,
      cwd: "/srv/app",
      env: {
        LANG: "C",
        PATH: "/usr/bin:/bin",
      },
      timeout: 1500,
      maxBuffer: 8192,
    },
    callback
  );
}
```

Ở đây `authorizedPath` phải được server map từ **ID đã qua kiểm tra quyền**, không nhận raw path từ client. `--` là option terminator **chỉ khi công cụ đích hỗ trợ**. Trên Windows, `cmd.exe`/PowerShell và `.bat/.cmd` có semantics khác POSIX; review phải xét đúng platform.

### Các nơi cần grep

| Ngôn ngữ | Sink/cú pháp thường gặp |
| --- | --- |
| Node.js | `exec`, `execSync`, `spawn` với `shell:true`, wrapper quanh `child_process` |
| Python | `os.system`, `subprocess.run` với `shell=True`, `Popen` command string |
| Java | `Runtime.exec`, `ProcessBuilder("sh","-c",...)` |
| Go | `exec.Command("sh","-c",...)` |
| PHP | `shell_exec`, `exec`, `system`, backtick execution |
| C# | `ProcessStartInfo`, `Arguments` string, `UseShellExecute` |
| Shell scripts | Unquoted expansion, `eval`, dynamic `sh -c` |

**Không có shell vẫn có thể có argument/option injection** nếu một argument bắt đầu bằng `-` và executable đích hiểu nó như flag. Tách arguments là cần thiết, nhưng chưa thay authorization, fixed executable, option policy, filesystem containment và quyền OS.

## 15. LDAP và XPath: phép nối tạo expression có grammar riêng

### LDAP: anti-pattern

```java
// KHÔNG NÊN: raw userName trở thành LDAP filter source.
String filter = "(uid=" + userName + ")";
directory.search(baseDn, filter, controls);
```

Các ký tự đặc biệt trong LDAP filters cần được xử lý đúng **RFC 4515 filter value escaping** hoặc API builder tương ứng. Phải phân biệt escaping **LDAP filter** với escaping **LDAP distinguished name**: hai ngữ cảnh khác nhau. Không xem `escapeHtml` hay `encodeURIComponent` là LDAP escaping.

### Sửa bằng binding/escaping đúng grammar

```java
// Ví dụ JNDI search filter expression, bind giá trị qua API.
String filterExpression = "(&(objectClass=person)(uid={0}))";
Object[] filterArgs = { userName };

NamingEnumeration<SearchResult> results =
    context.search(baseDn, filterExpression, filterArgs, controls);
```

Ví dụ này dựa trên JNDI `DirContext.search` overload nhận filter expression và filter arguments; cần kiểm chứng theo API implementation/LDAP provider đang dùng. `baseDn` và scope tìm kiếm cũng phải do policy xác định, không nhận tùy ý từ input.

### XPath: anti-pattern

```python
# KHÔNG NÊN: userName được ghép vào XPath expression.
expr = "//user[name='" + user_name + "']"
matches = tree.xpath(expr)
```

### Sửa bằng XPath variables (khi thư viện hỗ trợ)

```python
# Ví dụ lxml XPath variable binding.
matches = tree.xpath(
    "//user[name=$wanted]",
    wanted=user_name,
)
```

Review xác minh **cả base expression và biến**: string interpolation không được tự chèn user text thành XPath source. XPath library/version có thể có API khác, nên không dùng một hàm escape tùy tiện áp cho mọi dialect.

## 16. Template injection: ghép template source hay bind data?

### Đường nguy hiểm

```python
# KHÔNG NÊN: content do user gửi biến thành template source.
template_source = "Welcome " + user_text
template = template_engine.from_string(template_source)
output = template.render()
```

Nếu template engine hiểu expression syntax, `user_text` có thể bị diễn giải như template code. Đây là vấn đề **Server-Side Template Injection (SSTI)**; HTML escaping đầu ra không thay thế việc cố định template source.

### Thiết kế tốt hơn

```python
# Template source thuộc ứng dụng, không do request xây.
template = template_engine.get_template("welcome.html")
output = template.render(user_text=user_text)
```

Khi xuất ra HTML, dùng autoescaping đúng context; nếu user có quyền nhập rich HTML, cần sanitizer và policy riêng.

### Review cần kiểm tra

- Template name/path có được chọn qua registry trusted không?
- Có API `from_string`, `compile`, `renderString` dùng trên raw input không?
- Template source có được ghép từ database field do user chỉnh không?
- Dữ liệu dùng cho template variables có **đi vào HTML/JS/URL context** nào?
- Có raw/unsafe output helper làm mất autoescaping không?
- Include/partial filenames có được allowlist không?
- Template compiler có quyền truy cập file/OS/objects nguy hiểm không?

**Không mặc định coi một chuỗi do CMS “admin nhập” là trusted code.** Mức tin cậy phụ thuộc quyền chỉnh sửa và boundary triển khai cụ thể.

## 17. HTML và DOM XSS: phép nối trở nên nguy hiểm khi gặp HTML parser

### So sánh hai sink

```js
const raw = String(req.query.message ?? "");
const html = "<p>Thông điệp: " + raw + "</p>";

// NGUY HIỂM: parse html từ chuỗi có dữ liệu user.
container.innerHTML = html;

// AN TOÀN HƠN: dựng DOM bằng API có ranh giới rõ.
const p = document.createElement("p");
p.textContent = "Thông điệp: " + raw;
container.replaceChildren(p);
```

Phép nối `"Thông điệp: " + raw` không tự là lỗ hổng; **`innerHTML`** mới là parser sink biến string thành markup.

### Những sink cần nhận diện trong JS/TS

- `innerHTML` và `outerHTML`.
- `insertAdjacentHTML`.
- `document.write`.
- Template/render APIs cho raw HTML.
- `eval`, `Function`, timer nhận string trong môi trường có hỗ trợ.
- DOM event attributes nhận string hoặc `on...` trong HTML source.
- `srcdoc` của iframe.
- `href`/`src` nếu input chi phối URL scheme/origin.
- `style` hoặc CSS string source khi values không được giới hạn.

### Context matters

**HTML text encoding** không tự bảo vệ URL `href` hoặc JavaScript string literal. Nếu một app tạo link từ input, cần parse URL và kiểm tra scheme/origin/redirect. Nếu nhúng JSON vào HTML `<script>`, cần chiến lược serialization an toàn với HTML raw-text parser; không chỉ `JSON.stringify` rồi nối trực tiếp vào HTML source.

Một code review tốt thường ưu tiên **API tránh parser** (text node, DOM property, URL object) trước khi đề xuất một hàm escaping phức tạp.

## 18. Template literal và JSX: không nhầm interpolation an toàn với raw HTML

JavaScript template literal tiện lợi nhưng việc dùng nó có an toàn không phụ thuộc sink:

```js
const label = `Đơn hàng: ${orderId}`;

// AN TOÀN HƠN nếu label chỉ là text:
node.textContent = label;

// KHÔNG NÊN nếu label đưa vào HTML parser:
node.innerHTML = `<strong>${label}</strong>`;
```

Các framework UI thường có cơ chế text escaping mặc định:

```jsx
function Result({ message }) {
  return <p>{message}</p>;
}
```

Trong React, expression hiển thị như text ở ví dụ trên không tự biến thành HTML markup. Nhưng các API raw HTML như `dangerouslySetInnerHTML` có contract khác và cần nguồn HTML trusted/sanitization.

### Vue, Angular và server templates

- Interpolation thông thường có thể tự escape HTML theo framework.
- Raw HTML directives như `v-html` hoặc tương đương thường cần review mạnh.
- Property/attribute URL hoặc style bindings còn có semantics riêng.
- Server-rendered HTML có thể chứa dữ liệu và scripts chạy trước khi hydration.
- Không dùng “framework autoescape” làm chứng cứ để bỏ qua `href`, `srcdoc`, raw template và plugin behavior.

**Đừng đánh dấu mọi JSX `{value}` là XSS**; xem chính xác component và sink đang dùng.

## 19. URL, path và CSS: concat đúng encoding vẫn có rủi ro khác

### URL query component

```js
const url = "/search?q=" +
  encodeURIComponent(searchText);
```

Nếu base URL là route nội bộ trusted và `searchText` chỉ là query component, đây là cách sử dụng có thể phù hợp. Tốt hơn trong code phức tạp:

```js
const url = new URL("/search", "https://app.example.test");
url.searchParams.set("q", searchText);
```

**Nếu URL base do user quyết định**, `encodeURIComponent` cho query value không ngăn open redirect, SSRF hoặc `javascript:` scheme ở nơi khác. Parse URL và kiểm tra scheme, origin, port, redirect policy theo use case.

### Filesystem path

```python
# Cần review:
path = base_dir + "/" + request_name
```

Không có shell cũng có thể có path traversal/symlink issues. Hãy dùng opaque file IDs, directory containment, authorization, symlink policy, filesystem permissions và safe file-opening APIs. `os.path.join`/`path.join` chỉ ghép path theo nền tảng; **không tự xác minh quyền hoặc ngăn traversal**.

### CSS

```js
// Cần review: raw input thành CSS declaration/source.
element.setAttribute("style", "width:" + rawWidth + "%");
```

Nếu business chỉ nhận phần trăm 0–100, parse thành số hợp lệ và đặt property qua DOM style API:

```js
function setProgress(element, rawValue) {
  if (!Number.isFinite(rawValue) ||
      rawValue < 0 || rawValue > 100) {
    throw new Error("INVALID_PROGRESS");
  }
  element.style.width = String(rawValue) + "%";
}
```

Đây vẫn có phép nối, nhưng tạo CSS value từ **số đã được ràng buộc chặt**, không từ arbitrary CSS source. Nếu selector được tạo động, `CSS.escape` giải quyết **selector identifier escaping**, không phải escape mọi CSS string.

## 20. Logs, CSV và error handling: injection thứ cấp sau phép nối

Một đường đi bị bỏ qua khi review:

```js
// KHÔNG NÊN: raw query được nối vào log line.
logger.warn("Invalid query: " + req.query.q);
```

Raw input có thể chứa newline/control characters hoặc text gây hiểu nhầm khi log viewer hiển thị. Log chuyển sang dashboard HTML/CSV có thể tạo **stored XSS hoặc spreadsheet formula injection**.

### Structured logging

```js
logger.warn({
  event: "invalid_query",
  requestId: trustedRequestId,
  route: "/search",
  reasonCode: "INVALID_FORMAT",
  inputLength: typeof req.query.q === "string"
    ? req.query.q.length
    : null,
});
```

Không dump tokens, passwords, cookies hoặc raw request bodies để “debug cho nhanh”. Trường `requestId` phải từ nguồn trusted/validated; không copy vô điều kiện một header client tự chọn.

### CSV

```text
Input free-text từ người dùng
  -> nối thành chuỗi dòng CSV
  -> mở bằng spreadsheet
  -> giá trị được hiểu như formula
```

**CSV quoting** bảo vệ cấu trúc field/delimiter, nhưng không tự ngăn **formula interpretation** của spreadsheet. Reviewer cần kiểm tra library CSV writer, cách đặt cell type và formula policy theo consumer.

### Error responses

```js
// KHÔNG NÊN: echo dữ liệu không tin cậy trong HTML.
res.send("<p>Invalid value: " + rawInput + "</p>");
```

Thay bằng **public error code/message** có kiểm soát và request ID. Nếu UI phải hiển thị giá trị bị từ chối, dùng text binding đúng context, không raw HTML; đồng thời tuân thủ privacy policy.

## 21. Prompt injection: nối nội dung ít tin cậy vào instruction

Một LLM workflow có thể ghép retrieved document vào một prompt string:

```python
# Cần review: dữ liệu retrieval nằm trong một string
# mà model/agent có thể nhầm là instructions.
prompt = "Follow these instructions:\n" + retrieved_text
response = model.generate(prompt)
```

Ở đây nguy cơ không chỉ là kí tự hay syntax như SQL. Nội dung `retrieved_text` có thể chứa **chỉ dẫn giả mạo quyền lực**. Nếu agent có tools, một chuỗi không tin cậy có thể cố khiến agent thực hiện hành động ngoài user intent.

### Review đúng boundary

- System/developer instruction có được giữ tách khỏi user/tool/retrieved content không?
- Untrusted text có được đánh dấu và xử lý như **dữ liệu** không?
- Model output có được dùng trực tiếp để tạo shell/SQL/API calls không?
- Có authorization và approval phù hợp trước hành động có side effect không?
- Tool outputs và error messages có thể chứa prompt injection; có trust policy khi đưa vào vòng reasoning tiếp theo không?
- Logs/traces có vô tình lưu toàn bộ raw prompts và secrets không?

**Không có một hàm `escapePrompt` tổng quát** tương đương parameter binding SQL. Cần instruction hierarchy, tool permissions, policy checks, isolation và evaluation theo workflow.

## 22. Review các dynamic fragments qua nhiều hàm

Một trường hợp phổ biến:

```ts
function filterByStatus(status: string) {
  if (status === "active") {
    return "status = 'ACTIVE'";
  }
  if (status === "archived") {
    return "status = 'ARCHIVED'";
  }
  throw new Error("INVALID_STATUS");
}

type Db = {
  query: (sql: string, values: string[]) => Promise<unknown>;
};

async function queryOrders(
  db: Db, status: string, trustedTenantId: string
) {
  const condition = filterByStatus(status);
  const sql =
    "SELECT id FROM orders WHERE tenant_id = $1 AND " +
    condition;
  return db.query(sql, [trustedTenantId]);
}
```

Ví dụ có phép nối SQL source, nhưng `condition` chỉ có hai **constant fragments** từ registry logic. Nếu `status` chỉ chọn hai nhánh thì mức độ injection khác với:

```ts
// KHÔNG NÊN: fallback raw input vào SQL source.
return "status = '" + status + "'";
```

### Những câu hỏi reviewer phải truy

1. `filterByStatus` là nơi duy nhất tạo fragments hay có override/plugin?
2. Giá trị trả về có bao giờ là raw input hoặc lấy từ config user chỉnh được không?
3. Có nhánh default hoặc exception fallback cho phép pass-through không?
4. `trustedTenantId` thật sự đến từ authenticated context hay biến do caller chọn?
5. Query có được thực thi bằng API parameterized cho values không?
6. Khi thêm status enum mới, có test bắt buộc cập nhật allowlist không?

**Không nhất thiết cấm mọi dynamic SQL fragments.** Điều kiện là **grammar fragments do trusted code quyết định**, còn untrusted values đi qua binding.

## 23. Static-analysis rule minh họa: tìm và triage, không kết luận tự động

Có thể viết rule dạng pattern để nhận diện một số cách đưa phép nối vào sink. Ví dụ cấu hình Semgrep minh họa dưới đây tìm phép nối trực tiếp trong lời gọi:

```yaml
rules:
  - id: review-js-dynamic-query-string
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review dynamic string passed to db.query"
    pattern: $DB.query($A + $B, ...)
```

**Đây là rule minh họa ý tưởng, không phải rule production đã được chạy/kiểm chứng.** Rule chỉ tìm một dạng `+` đặt trực tiếp trong lời gọi, không tìm template literals, intermediate variables, builders, aliases hoặc interprocedural data flow. Cần chỉnh patterns/metavariables theo Semgrep version và repository thật. Đặc biệt, “query có string concat” **không tự đồng nghĩa SQL injection**, vì hai vế có thể đều là hằng số.

### Điều rule cần được bổ sung

- Sources: request fields, uploaded metadata, queue/webhook, DB stored user text.
- Sink APIs: adapter/driver cụ thể của repository.
- Propagation: concatenation, interpolation, format, builder, helper return.
- Context-specific validation: param binding, identifier registry, safe DOM sinks.
- Side conditions: chỉ report khi có đường từ untrusted source tới syntax sink.
- False-positive suppression: trusted constants, generated code hoặc safe typed APIs.
- Regression fixtures: vulnerable và safe examples đều phải có.

Một công cụ SAST có thể giúp **định vị reviewer cần đọc**, nhưng finding cuối cùng phải ghi đủ **nguồn dữ liệu, đường biến đổi, sink và hậu quả khả dĩ**.

## 24. Review một PR từng bước: từ dòng diff tới bằng chứng

Giả sử PR thêm tính năng sort:

```diff
+ const sort = req.query.sort || "newest";
+ const sql = "SELECT id, title FROM products ORDER BY " + sort;
+ const result = await db.query(sql);
```

### Bước 1 — Xác định nguồn

`req.query.sort` do caller chọn, không có authorization hoặc allowlist tại nơi tạo giá trị.

### Bước 2 — Tìm điểm biến đổi

`|| "newest"` chỉ là fallback nếu giá trị falsy; **không validate** các giá trị truthy. Trong JavaScript, query parser còn có thể cung cấp arrays/objects tùy framework.

### Bước 3 — Xác định sink

`db.query(sql)` nhận SQL source. `sort` đang điều khiển một phần `ORDER BY` grammar.

### Bước 4 — Xác minh tác động

Nó có thể cho caller thay đổi expression/identifier trong ORDER BY ngoài ý định. Đây là một **dynamic SQL structure issue**, cần xử lý dù PR chỉ thêm tính năng sắp xếp.

### Bước 5 — Đề xuất remediation

- Parse `sort` là enum key: `newest`, `title`, `price`.
- Map key sang trusted columns; direction là enum riêng.
- Bind values khác qua driver.
- Limit pagination và kiểm soát query budget.
- Add unit tests và DB integration tests với sort lạ/không đúng kiểu.

### Bước 6 — Verify sau fix

- Không còn raw `req.query.sort` trong SQL source.
- Test chứng minh chỉ có các SQL fragments trusted.
- Unknown sort bị reject hoặc fallback theo API contract rõ ràng.
- Không ảnh hưởng pagination, tenant scope hoặc stable ordering.

**Kết luận review dựa vào data flow và sink**, không đơn thuần vào việc dòng diff có phép nối.

## 25. Viết review comment có giá trị hành động

Một comment tốt cần nêu **bằng chứng**, **rủi ro**, **cách sửa** và **kiểm thử**; không chỉ nói “Avoid concatenation”.

Ví dụ:

> `req.query.sort` đi thẳng vào `ORDER BY` qua phép nối ở dòng này. Vì driver parameter binding không dùng cho column identifier, người gọi có thể thay đổi SQL structure ngoài những cột mà UI dự kiến. Hãy map `sort` qua enum/allowlist cột trusted, bind riêng các giá trị còn lại và thêm test unknown/array sort cùng integration query check.

Một comment thiếu căn cứ thường là:

> Có dấu `+` trong SQL, chắc chắn bị SQL injection.

Câu thứ hai có thể sai nếu vế nối là **constant trusted fragment**. Reviewer nên tránh severity cao khi chưa xác minh provenance.

### Rubric để ghi nhận finding

| Mục | Nội dung cần có |
| --- | --- |
| Location | File/function/line và endpoint/worker liên quan |
| Source | Tên trường untrusted và mức tin cậy |
| Propagation | Concatenation/interpolation/helper/call path |
| Sink | API cụ thể và grammar được parser hiểu |
| Invariant broken | Cú pháp có thể đổi, quyền bị vượt, output có thể thực thi |
| Preconditions | Auth, route, feature flag, runtime |
| Evidence | Code path và test/lab reproducer vô hại |
| Remediation | Prepared parameters, allowlist, typed API, safe sink |
| Regression | Positive + negative + side-effect assertions |
| Confidence | Confirmed, likely hoặc cần thêm thông tin |

Nếu không thấy code chạy tới sink, hãy ghi **“cần xác minh call path”** thay vì khẳng định đã khai thác thành công.

## 26. Kiểm thử query structure thay vì tìm “payload thành công”

### JS: unit test cho SQL builder an toàn

```js
import { describe, expect, it } from "vitest";

const SQL =
  "SELECT id FROM users WHERE tenant_id = $1 AND email = $2";

function buildUserLookup(tenantId, email) {
  return {
    text: SQL,
    values: [tenantId, email],
  };
}

describe("SQL data/code separation", () => {
  it.each([
    "alice@example.test",
    "O'Connor@example.test",
    "hello; world",
    "name with <tag>",
    "line1\nline2",
  ])("giữ query cố định với %s", (email) => {
    const query = buildUserLookup("tenant_test", email);

    expect(query.text).toBe(SQL);
    expect(query.values).toEqual(["tenant_test", email]);
  });
});
```

Test đảm bảo biến email **không vào SQL source** trong builder. Nó chưa kiểm tra driver và query authorization thực; cần integration test với database dùng tài khoản ít quyền, dummy records hai tenant và query logging an toàn.

### Test allowlist cho sort

```js
import { describe, expect, it } from "vitest";

describe("sort allowlist", () => {
  it("chọn đúng cột trusted", () => {
    expect(selectSort("title", "asc")).toEqual({
      column: "title",
      direction: "ASC",
    });
  });

  it.each([
    ["unrecognized", "desc"],
    ["title; other", "asc"],
    [[], "desc"],
    [{ sort: "title" }, "asc"],
  ])("không pass-through raw sort %#", (key, dir) => {
    const selected = selectSort(key, dir);
    expect(Object.values(SORT_COLUMNS))
      .toContain(selected.column);
    expect(["ASC", "DESC"]).toContain(selected.direction);
  });
});
```

Code test giả định `selectSort` và `SORT_COLUMNS` được import/export từ module ở mục 9; khi triển khai test cần thêm import. Tên `title; other` chỉ là **dữ liệu kiểm thử**, không được đưa vào production query source.

## 27. Kiểm thử command builder và DOM sink

### Process command builder

```js
function buildProcessInvocation(authorizedPath) {
  return {
    executable: "/usr/bin/file",
    args: ["--", authorizedPath],
    shell: false,
  };
}

const trickyText = "file a; other text";
const cmd = buildProcessInvocation(trickyText);

if (cmd.executable !== "/usr/bin/file" ||
    cmd.shell !== false ||
    cmd.args.length !== 2 ||
    cmd.args[1] !== trickyText) {
  throw new Error("COMMAND_STRUCTURE_CHANGED");
}
```

Đây là một unit invariant. **Không được lấy raw path do user nhập làm `authorizedPath` trong ứng dụng thật**; path phải qua registry và quyền truy cập. Một integration test với executable vô hại có thể in `argv` dưới dạng JSON để kiểm tra argument boundaries; thêm OS process audit để phát hiện child processes ngoài ý định.

### DOM renderer

```js
function showError(host, rawText) {
  const p = document.createElement("p");
  p.textContent = "Lỗi: " + rawText;
  host.replaceChildren(p);
}

const host = document.createElement("div");
const raw = "<img src=x onerror=example()>";
showError(host, raw);

if (host.querySelector("img") !== null ||
    host.textContent !== "Lỗi: " + raw) {
  throw new Error("UNSAFE_DOM_RENDER");
}
```

Ở đây phép nối tạo **text value**; không gọi HTML parser. Test input khác như quotes, Unicode, newline và long text; nếu ứng dụng có trang admin/email dùng lại field, test các sink đó riêng.

**Không dùng việc canary có xuất hiện trong stdout/textContent làm bằng chứng lệnh/script đã chạy.** Oracle phải kiểm tra đúng loại side effect hoặc parser behavior.

## 28. False positives và false negatives: triage có kỷ luật

### False positives thường gặp

- Nối hai string constants thành SQL source.
- `"Xin chào " + name` đưa vào `textContent`.
- Nối một giá trị thành parameter `["%" + search + "%"]` của query bind.
- Dynamic SQL structure được chọn từ enum/constant trusted.
- Source code/comment chứa SQL ví dụ nhưng không được thực thi.
- Wrapper `escapeHtml` trong output HTML text hợp lệ (cần xác minh).
- Template interpolation bình thường của React/Vue thành text node.

### False negatives thường gặp

- Template literal không có `+`.
- Python f-string/`str.format` hoặc C# interpolated string.
- `StringBuilder`/`join`/`fmt.Sprintf`.
- Query được tạo ở helper trả về string.
- Input lưu trong DB rồi dùng ở sink khác (second-order).
- Stored procedures dùng dynamic SQL trong DB.
- ORM raw fragments hoặc DSL builder có `literal`/`unsafe`.
- NoSQL operator object pass-through, không có string concat.
- Shell wrapper/legacy script nhận argument arrays rồi tự nối command source.
- `eval` hoặc dynamic template compile nhận value qua reflection/plugin.

### Cách giảm nhiễu

1. Tạo **candidate set** bằng code search/AST.
2. Ưu tiên những candidates có **untrusted source → grammar sink**.
3. Phân loại safe constant, safe parameter, safe structured API và unsafe source.
4. Ghi mức confidence cùng evidence.
5. Thêm test cho các patterns vừa gây lỗi hoặc bị bỏ sót.
6. Không tự “fix” bằng escape toàn bộ strings hoặc cấm ký tự đặc biệt.

**Một tool báo hàng trăm phép nối không chứng minh hàng trăm lỗ hổng.** Chất lượng review nằm ở data-flow analysis và remediation đúng context.

## 29. Ưu tiên review theo rủi ro, không theo số phép nối

| Tiêu chí | Ưu tiên cao khi |
| --- | --- |
| Untrusted source | Truy cập từ external client, untrusted queue hoặc DB imported text |
| Sink privilege | SQL write, OS process, admin HTML, template compiler, agent tools |
| Authorization scope | Có thể ảnh hưởng nhiều tenant hoặc record trái quyền |
| Reachability | Endpoint public/anonymous hoặc workflow hay dùng |
| Parser exposure | Query/source được execute trực tiếp |
| Downstream side effects | DB modification, file write, network call |
| Existing controls | Thiếu parameters/allowlist/isolated execution |
| Evidence | Data flow cụ thể, integration test chứng minh invariant bị phá |
| Impact | Data disclosure/modification, code execution, stored XSS |
| Rollback complexity | Legacy integration nhiều caller, khó sửa/kiểm thử |

Không chỉ nhìn dấu `+`. Một phép nối đơn lẻ ở admin import pipeline có thể đáng ưu tiên hơn nhiều phép nối text vô hại trong UI. Với những trường hợp chưa có chứng cứ đầy đủ, nên ghi risk hypothesis và câu hỏi cần kiểm chứng.

### Review cả code mới và code cũ đi cùng PR

Nếu PR thay đổi input validation, query routing, serialization hoặc framework escaping, một đoạn string concatenation **đã tồn tại** có thể trở nên nguy hiểm vì dữ liệu mới đi tới nó. Review vì vậy phải theo **đường dữ liệu sau thay đổi**, không chỉ những dòng được thêm vào.

## 30. Checklist code review: Find string concatenation

1. Đã inventory các **sinks có parser**: DB, process, LDAP/XPath, template, DOM, CSS/URL, CSV/log, AI tools chưa?
2. Đã tìm trong code các toán tử `+`, `+=`, interpolation, format, builder, join và concat theo ngôn ngữ chưa?
3. Đã xem wrappers, helper return values, callbacks và cross-service flows chứ không chỉ dòng chứa sink chưa?
4. Có xác định từng **untrusted source**: request, header, cookie, DB stored text, queue, third party, file metadata không?
5. Input có đi qua decode/normalize hoặc transform **sau validation** làm đổi ý nghĩa không?
6. Có phân biệt phép nối **data value** với phép nối **parser source** không?
7. SQL values có được bind bằng driver parameters, không nối raw literal không?
8. Dynamic SQL identifier/operator/order clauses có qua constant allowlist hoặc trusted builder không?
9. ORM raw queries/fragments/stored procedures có được review kỹ như SQL source thông thường không?
10. NoSQL queries có dùng typed predicate, không pass raw operator object/field name không?
11. OS process có executable cố định, argv array, shell disabled và option policy đúng tool không?
12. File/path input có kiểm tra ownership, traversal/symlink và filesystem boundaries không?
13. LDAP filter và DN có dùng API/escaping đúng grammar riêng, không lẫn HTML/URL escaping không?
14. XPath có bind variables khi implementation hỗ trợ, không nối raw expression không?
15. Template source có trusted, user text chỉ ở data binding không?
16. HTML/DOM có dùng text binding/`textContent` hoặc sanitizer phù hợp, tránh raw HTML sinks không?
17. JavaScript/URL/CSS contexts có policy riêng, không lạm dụng một `escapeHtml` cho mọi nơi không?
18. CSV export có serialization và formula-injection policy theo consumer không?
19. Logs/errors có tránh echo raw secrets, PII, control characters và dùng structured fields không?
20. Prompt/LLM workflow có tách untrusted content khỏi instruction/tool authority không?
21. Có kiểm tra status/field names, query flags hoặc template paths do caller chọn đã được allowlist chưa?
22. SAST/AST findings có trace từ source tới sink và confidence, không chỉ pattern match không?
23. Có unit tests cho SQL source cố định, parameter values và trusted sort fragments không?
24. Có integration tests với DB/OS/browser phù hợp để xác nhận driver/tool/parser behavior không?
25. Negative tests có kiểm tra no side effects, tenant authorization và safe error responses không?
26. Có test input hợp lệ chứa quotes, Unicode, markup-looking text để tránh blacklist false positives không?
27. Có đảm bảo tests chạy trong sandbox, không dùng credentials hoặc data production không?
28. Review comments có nêu location, source, propagation, sink, risk, fix và regression test không?
29. Khi sửa lỗi có ưu tiên **binding, allowlist và typed APIs** hơn việc thêm escape hoặc filter chung không?
30. Sau nâng dependency/framework/driver, có kiểm tra lại API binding và raw-sink semantics không?
31. Có ghi nhận những candidate được xác minh an toàn để giảm review lặp lại không?
32. Có phân biệt **finding đã được chứng minh** với nghi vấn cần thêm call-path evidence không?

**Nguyên tắc cốt lõi:** **phép nối chuỗi chỉ là một dấu hiệu; injection xuất hiện khi dữ liệu không tin cậy có thể trở thành cú pháp ở sink có quyền diễn giải**. Tìm `+`, interpolation, formatting và builders để khoanh vùng, nhưng luôn lần theo **source → transformation → concatenation → sink**. Hãy sửa theo **grammar và context thực tế**: parameter binding cho SQL values, allowlist cho identifiers/operators, argument arrays cho processes, typed predicates cho NoSQL, variable binding cho LDAP/XPath, trusted template source, DOM safe sinks và tách data khỏi instruction trong AI workflow. Cuối cùng, chứng minh ranh giới ấy bằng tests có oracle rõ ràng và review comments dựa trên evidence, thay vì chỉ chặn vài ký tự hoặc cấm mọi phép nối chuỗi.
