# Check safe library usage: rà soát cách sử dụng thư viện an toàn để phòng injection

Một ứng dụng có thể sử dụng ORM, query builder, template engine, HTTP client, XML parser, thư viện sanitize HTML và SDK AI rất phổ biến, nhưng vẫn có lỗ hổng injection nếu **chọn sai API, tắt một cơ chế bảo vệ, truyền dữ liệu vào tham số cấu trúc hoặc hiểu nhầm những gì thư viện thực sự bảo đảm**. Việc cài đặt một “thư viện an toàn” không tự làm mọi lời gọi của ứng dụng an toàn.

**Check safe library usage** là hoạt động kiểm tra trong code review xem các thư viện, framework và SDK được gọi **đúng hợp đồng bảo mật, đúng ngữ cảnh dữ liệu, đúng phiên bản/cấu hình và đúng trust boundary** hay chưa. Nội dung thuộc chương **Code review** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, tập trung vào SQL/NoSQL, OS command, LDAP, XPath, template, XSS, dữ liệu có cấu trúc, prompt injection và những đường đi liên quan từ input đến interpreter.

> **Nguyên tắc:** Không chỉ hỏi “có dùng thư viện X không?”. Hãy hỏi **nguồn dữ liệu đến từ đâu, đang được đặt vào vị trí data hay syntax, API nào xử lý nó, thư viện đang cấu hình chế độ nào, output được tiêu thụ tại đâu, caller có quyền gì và bằng chứng test nào chứng minh bất biến bảo mật**.

Một thư viện có thể bảo vệ loại injection này nhưng không bảo vệ loại khác. Ví dụ: **prepared statement** bind SQL values, nhưng không thay kiểm soát quyền tenant hay allowlist SQL identifiers; **HTML autoescaping** bảo vệ một số context HTML, nhưng không tự an toàn cho JavaScript, URL, CSS hoặc raw HTML sinks; **JSON serialization** đảm bảo JSON syntax, nhưng không ngăn parsed JSON bị dùng làm NoSQL operator; **prompt templating** không tự giải quyết prompt injection.

Bài này dùng ví dụ phòng vệ và fixtures giả trong hệ thống được phép. Không yêu cầu thực hiện hành vi trái phép trên ứng dụng đang hoạt động.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích sự khác biệt giữa **thư viện có khả năng bảo vệ** và **một lời gọi API đang dùng đúng khả năng ấy**.
- Truy vết dataflow từ input/request, database, queue hoặc partner đến SQL, NoSQL, process, template, HTML/DOM, LDAP, XPath, XML, serializer và tool SDK.
- Phân biệt **value parameters**, **structural parameters**, **identifiers** và **executable source**.
- Đánh giá API safe/unsafe theo cấu hình, callsite và version; tránh đánh giá dựa trên tên hàm.
- Review prepared statements, ORM query builders, raw SQL escapes, NoSQL filters và sort/projection allowlists.
- Review subprocess/process APIs với argument arrays, shell modes, file paths, environment, cwd và quyền thực thi.
- Review template engines, autoescaping, raw HTML, sanitizers và browser DOM sinks theo output context.
- Review LDAP filter escaping và DN escaping khác nhau, XPath variable bindings, XML/XXE và deserialization.
- Review HTTP/URL clients, redirect allowlists, headers/CRLF và parser/canonicalization boundaries.
- Phát hiện misuse thư viện khi input bị decode/encode nhiều lớp, helper bị mở quá rộng hoặc safe default bị vô hiệu hóa.
- Đánh giá library provenance, version, dependency graph, plugin/hooks, security patches và cấu hình runtime.
- Viết review comments có **vị trí, nguyên nhân, rủi ro, cách sửa và test hồi quy**.
- Xây dựng checklist có thể áp dụng cho pull request, dependency upgrades và security-critical code paths.
- Thiết kế test oracles xác nhận data không trở thành lệnh/cú pháp và request bị từ chối không tạo side effects ngoài quyền.

## 2. “Safe library usage” là thuộc tính của cả đường đi

### 2.1. Hai cách nhìn trong code review

Cách nhìn bề mặt:

~~~text
Ứng dụng dùng ORM -> SQL injection đã được giải quyết.
Ứng dụng dùng template engine -> XSS tự được giải quyết.
Ứng dụng dùng subprocess.run -> OS command injection tự được giải quyết.
Ứng dụng dùng HTML sanitizer -> mọi output context đều an toàn.
~~~

Những kết luận trên **không đủ**.

Cách nhìn theo trust boundary:

~~~mermaid
flowchart LR
    A["Untrusted input:<br/>HTTP, DB, webhook, queue"] --> B["Parse / decode"]
    B --> C["Schema + semantic validation"]
    C --> D["Authentication + authorization"]
    D --> E["Library API + configuration"]
    E --> F["Interpreter / sink:<br/>SQL, shell, template, DOM"]
    F --> G["Output / side effects"]
    H["Reviewer:<br/>source, callsite, config, version"] -.-> E
    I["Tests:<br/>data-code separation + no unauthorized effects"] -.-> F
    J["Instrumentation:<br/>query shape, process args, DOM, events"] -.-> G
~~~

Thư viện chỉ biết những bảo đảm do API của nó cung cấp. Ứng dụng vẫn phải chịu trách nhiệm xác định dữ liệu nào đáng tin, ai có quyền thực hiện hành động, cấu trúc nào được phép và người nhận output tiếp theo sẽ diễn giải gì.

### 2.2. Mô hình bốn lớp cho một lời gọi

Với mỗi callsite có input chưa tin, reviewer cần trả lời:

1. **Source:** Giá trị đến từ request, DB, configuration, partner, file, tool response hay code constant? Có thể bị sửa bởi actor nào?
2. **Transformation:** Có parsing, decoding, normalization, cast, interpolation, concatenation, serialization hoặc cache không?
3. **API contract:** Thư viện xử lý tham số này như **data**, **identifier**, **query syntax**, **template source**, **URL** hay **command argument**?
4. **Sink/effect:** Kết quả được gửi tới interpreter nào, dưới quyền nào, với data nào và side effects nào?

Nếu thiếu câu trả lời ở bất kỳ bước nào, kết luận “safe” chưa có đủ cơ sở.

### 2.3. Safe-by-default là giá trị, không phải chứng minh tuyệt đối

Một framework có thể tự escape text interpolation theo mặc định. Nhưng code vẫn có thể:

- Dùng raw HTML bypass.
- Tắt autoescape.
- Chèn user data vào JavaScript source.
- Ghép query sau ORM call.
- Tin một URL scheme nguy hiểm.
- Sử dụng chức năng “unsafe raw query”.
- Chuyển object từ client thẳng thành database filters.
- Cấp object runtime nhiều quyền cho template editor.

**Default configuration, bản release, plugin và các escape hatches** quyết định kết quả thực.

### 2.4. Vùng tin cậy có thể thay đổi sau khi lưu

Một giá trị lưu trong database không tự biến thành trusted template source hay SQL identifier. Giá trị do partner/AI sinh cũng là dữ liệu chưa tin theo mục đích sử dụng.

Một lỗi thường gặp là review HTTP controller rất kỹ nhưng bỏ qua worker lấy text từ DB rồi compile làm template hoặc admin UI đọc diagnostic log và dùng innerHTML để render.

## 3. Các câu hỏi mà reviewer nên trả lời trước khi đọc chi tiết

### 3.1. Tính năng làm gì?

Một API cho phép tìm kiếm orders theo status/quantity khác với API cho phép tenant admin soạn email template. Hai nghiệp vụ có **cấu trúc hợp lệ** và **quyền** khác nhau. Không chọn giải pháp “loại mọi dấu nháy” hoặc “HTML escape tất cả input” nếu không hiểu nghiệp vụ.

### 3.2. Vị trí dữ liệu được dùng là data hay grammar?

| Bề mặt | Value/data position | Grammar/structure position |
| --- | --- | --- |
| SQL | Giá trị điều kiện WHERE | Table, column, ORDER BY, operator |
| NoSQL | Scalar value trong typed filter | Arbitrary operator object, aggregation stage |
| Process | Một argument có validation | Executable path, shell command string, option flags |
| LDAP | Attribute value trong filter | LDAP filter grammar/base DN/attribute names |
| XPath | Variable value | XPath expression, function name, axis |
| Template | Context value | Template source, helper/filter/include |
| HTML/DOM | Text node, quoted attribute value | Raw markup, event handler JS, CSS source |
| URL | Query parameter value | Scheme/host/path/redirect destination |
| AI/tool | Untrusted document/question | Instruction role, tool name, action authority |

Với **structure position**, escaping value thông thường không đủ; thường cần allowlist, typed builder hoặc deny dynamic source.

### 3.3. Thư viện thực sự gọi API nào?

Không thể đánh giá chỉ từ import statement. Một ORM có thể dùng prepared query trong đa số paths nhưng một method dùng raw SQL string; một HTTP client parse URL đúng nhưng app không kiểm soát redirect target; một template engine autoescape nhưng bị bật raw filter.

Reviewer nên xác định **tên method, overload, parameters, flags, configuration, call chain và runtime version**.

### 3.4. Có thể kiểm chứng bằng test gì?

Một nhận xét tốt phải chuyển được thành test oracle:

- Raw user text chỉ xuất hiện trong bound parameter, không trong query structure.
- Process nhận một executable được phép và argument list có số lượng/ký tự đúng.
- Untrusted text không bị compile thành template source.
- DOM không có unexpected elements/handlers khi hiển thị plain text.
- XML parser không resolve external resources ngoài policy.
- Caller tenant A không đọc/ghi records tenant B.
- Rejected request không gây write/send/export ngoài ý định.
- Response/log không rò stack, secret hoặc raw query.

## 4. Quy trình review một thư viện trong pull request

### 4.1. Xác định entry points và caller

Bắt đầu từ endpoint hoặc worker được thay đổi. Với mỗi input, ghi rõ nguồn, type, parser, auth context, tenant scope và downstream sinks. Đừng bỏ qua stored data, queue payload, webhook và request IDs do client gửi.

### 4.2. Theo dataflow, không chỉ theo file diff

Đường đi có thể là:

~~~text
HTTP query value
 -> framework URL decoder
 -> DTO/string validator
 -> service search builder
 -> ORM raw fragment
 -> database
 -> result formatter
 -> HTML/email/CSV
~~~

Một thay đổi nhỏ ở hàm search có thể tạo injection ở DB hoặc second-order XSS ở kết quả hiển thị. Xem callsites và consumers liên quan bằng **những thông tin nằm trong phạm vi review được cấp**, không chỉ đọc một dòng bị đổi.

### 4.3. Kiểm tra contract và configuration

Review xác định:

- Method có bind values thật không?
- Safe syntax có bị bỏ qua khi dùng raw mode?
- Autoescape/sandbox được bật ở môi trường nào?
- Library có parse shell string hay nhận argument array?
- Parser có cho DTD/external entities hoặc unsafe tags?
- Framework có tự decode/normalize một lần trước method không?
- Method được gọi với option đặc biệt hoặc compatibility mode?
- Default đã thay sau dependency upgrade?

### 4.4. Kiểm tra quyền của sink

Một safe API vẫn có thể bị lạm dụng bởi runtime có quyền quá rộng. Database role, tenant filters, filesystem permissions, process environment, network egress và tool capabilities làm thay đổi mức ảnh hưởng khi code mắc lỗi.

### 4.5. Đòi bằng chứng có thể tự động hóa

Với code security-critical, ưu tiên integration tests hoặc test spies thay vì chỉ đọc docstring. Đo query SQL và bound params, process args và shell flag, DOM structure, template render counts, network/redirect destinations và unauthorized side effects.

### 4.6. Mức ưu tiên của finding

| Tình huống | Ví dụ | Ưu tiên tham khảo |
| --- | --- | --- |
| Source chưa tin thành executable syntax | raw query/render-from-string | Cao; phụ thuộc reachability/capability |
| Safe API bị tắt protection | shell=true, raw HTML, external entities | Cao khi attacker-controlled |
| Không có tenant scope | safe SQL nhưng query tất cả tenants | Cao nếu data exposure |
| Dùng API đúng nhưng thiếu range/size limit | regex/render/parser resource blowup | Theo impact |
| Dependency version chưa được xác minh | release không rõ, known advisory chưa triage | Điều tra và xác minh |
| Test không bao phủ một edge case | thiếu negative test | Cải thiện trước release nếu boundary quan trọng |
| False positive do tên method | “raw” trong test-only code không reachable | Xác minh trước khi báo lỗi |

Không tự nâng mọi chỗ dùng raw API thành “đã bị khai thác”. Cần kiểm tra **attacker control, reachability, policy, side effect và evidence**.

## 5. SQL và ORM: kiểm tra parameterization tại đúng callsite

### 5.1. Vì sao dùng ORM vẫn có SQL injection?

ORM thường cung cấp query APIs cho giá trị có kiểu và cơ chế binding. Nhưng nhiều ORM còn cung cấp escape hatches:

- Raw SQL query.
- Literal SQL expressions.
- Dynamic ORDER BY.
- Dynamic column/table names.
- User-controlled joins hoặc projection.
- Unsafe string interpolation trong “raw” query.
- Custom repository methods có concat SQL.
- Stored procedures tự ghép dynamic SQL.

Do đó câu hỏi không phải “có ORM không?”, mà là **mọi input chưa tin đến database có được đưa vào vị trí value parameter, còn identifiers/operators có được chọn từ allowlist do server sở hữu không?**

### 5.2. Python DB-API: placeholders theo driver

Ví dụ sqlite3:

~~~python
import sqlite3

def find_user_by_name(conn: sqlite3.Connection, name: str):
    # ĐÚNG: placeholder giữ data tách SQL source.
    return conn.execute(
        "SELECT id, display_name FROM users WHERE name = ?",
        (name,),
    ).fetchall()
~~~

Không đúng:

~~~python
def unsafe_find_user(conn, name):
    sql = "SELECT id FROM users WHERE name = '" + name + "'"
    return conn.execute(sql).fetchall()
~~~

**Review:** Python DB-API hỗ trợ nhiều paramstyles tùy driver (qmark, named, numeric, format, pyformat). Không trộn convention của sqlite3 với PostgreSQL/Oracle drivers rồi cho rằng câu lệnh đã bind thành công. Xem docs của driver/version trong dự án để xác nhận placeholder thực tế.

### 5.3. Java JDBC PreparedStatement

~~~java
String sql =
    "SELECT order_id, status FROM orders " +
    "WHERE tenant_id = ? AND status = ?";

try (PreparedStatement stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, trustedTenantId);
    stmt.setString(2, userStatus);
    try (ResultSet rs = stmt.executeQuery()) {
        // Map results without logging raw customer values.
    }
}
~~~

Đúng khi **SQL text là cấu trúc do server kiểm soát**, còn values được set vào placeholders.

Không đúng:

~~~java
String sql = "SELECT * FROM orders WHERE status = '" +
             userStatus + "'";

Statement stmt = connection.createStatement();
ResultSet rs = stmt.executeQuery(sql);
~~~

Việc dùng tên biến “querySafe” hoặc ép string sang một wrapper type **không tự thay** API binding.

### 5.4. SQLAlchemy: bindparams và structured queries

~~~python
from sqlalchemy import select, bindparam

def list_orders(session, orders_table, tenant_id, status):
    statement = (
        select(orders_table.c.order_id)
        .where(orders_table.c.tenant_id == bindparam("tenant_id"))
        .where(orders_table.c.status == bindparam("status"))
    )
    return session.execute(
        statement,
        {"tenant_id": tenant_id, "status": status},
    ).all()
~~~

Một query ở SQLAlchemy có thể được tạo bằng expression constructs an toàn, nhưng reviewer phải kiểm tra các trường hợp **text()**, literal columns, raw SQL strings, dynamic order_by và custom compile hooks. Phương pháp nhận identifier do user nhập là **map tới column objects cho phép**:

~~~python
SORT_COLUMNS = {
    "created": orders_table.c.created_at,
    "status": orders_table.c.status,
}

def safe_order_by(stmt, sort_name: str):
    column = SORT_COLUMNS.get(sort_name)
    if column is None:
        raise ValueError("Unsupported sort field")
    return stmt.order_by(column)
~~~

Đoạn này là **khung minh họa**, giả định **orders_table** nằm trong phạm vi hợp lệ. Không đưa tên cột user nhập thẳng thành literal SQL.

### 5.5. JavaScript query builders/ORM: đừng suy từ tag raw

Tùy thư viện/version, một API có thể hỗ trợ tagged template literal để bind values nhưng cung cấp phương thức “unsafe” cho raw SQL. Một tagged template có thể là cơ chế binding, nhưng **không phải mọi tag đều tự bảo đảm an toàn** và cách chèn identifiers khác values.

Một review nên xác định:

- Tag nào tạo bound parameters?
- Có interpolation nào trở thành raw SQL fragment?
- Có helper cho identifier hay raw fragment không?
- Có gọi unsafe query với user-controlled string không?
- Có build SQL string trước rồi đưa vào safe wrapper không?
- Driver có thực sự nhận query + params riêng không?

Trong JavaScript, tránh thiết kế kiểu:

~~~javascript
// KHÔNG NÊN: cấu trúc SQL do dữ liệu điều khiển.
const sql = "SELECT * FROM orders ORDER BY " + req.query.sort;
const rows = await db.query(sql);
~~~

Hướng phù hợp là **sort enum → fixed column**:

~~~javascript
const SORT_COLUMNS = Object.freeze({
  created: "created_at",
  status: "status"
});

const sortName = String(req.query.sort ?? "created");
const column = SORT_COLUMNS[sortName];

if (!Object.hasOwn(SORT_COLUMNS, sortName)) {
  throw new Error("Unsupported sort field");
}

// Identifier là chuỗi từ bảng constant nội bộ, không từ user.
// Các filter values vẫn phải qua bound parameters.
const sql = "SELECT id, status FROM orders ORDER BY " + column;
~~~

Không nên chỉ viết **Object.hasOwn** rồi bỏ qua nguy cơ object prototype cho các map khác. Sử dụng map do server sở hữu hoặc Map với keys cố định. Ví dụ ở trên chứng minh structural allowlist chứ chưa có execution, authz hay paging limits.

### 5.6. ORM không thực thi tenant isolation thay ứng dụng

Ngay cả prepared query đúng có thể tiết lộ dữ liệu nếu **tenant ID lấy từ body do caller kiểm soát**:

~~~text
Caller tenant = A (trusted identity)
Request body  = { tenantId: B }
Query uses tenantId from body
Result        = records of B
~~~

Review tìm xem tenant predicate hoặc row-level security được áp từ **trusted authenticated context**. Một “safe query” chỉ có nghĩa dữ liệu không thành cú pháp, không có nghĩa việc truy cập đã được cấp phép.

### 5.7. Stored procedures không mặc định miễn SQL injection

Một procedure có parameters nhưng bên trong ghép dynamic SQL không an toàn vẫn có thể nhận injection. Review cần xác định:

- Parameters từ API được bind đúng?
- Procedure có build dynamic query không?
- Các identifiers/operator input có allowlist?
- Rights của procedure và DB role ra sao?
- Execution context **definer/invoker** được quản lý đúng?
- Error handling có lộ schema/SQL details không?

Không đóng finding chỉ vì nhìn thấy “CALL procedure” ở code ứng dụng.

### 5.8. Những chỗ raw SQL có thể hợp lệ

Có trường hợp cần raw SQL cho performance hoặc tính năng DB-specific. Không cần kết luận mọi raw SQL đều là bug. Cần:

1. Chứng minh SQL source là constant hoặc được tạo hoàn toàn từ structural allowlist.
2. Values bind tách biệt.
3. Review stored procedures/functions.
4. Tenant/role restrictions.
5. Resource limits và correct transaction semantics.
6. Negative tests cho input punctuation, fields không hợp lệ và cross-tenant.
7. Không dùng raw SQL builder như một public generic query endpoint.

Một raw query constant với bind params có thể an toàn trước SQL injection, trong khi một query builder bị điều khiển bằng raw column string vẫn có rủi ro.

### 5.9. Reviewer comment có ích

~~~text
Finding:
  sortBy từ HTTP query được nối trực tiếp vào ORDER BY.
  Prepared binding cho WHERE value không bảo vệ SQL identifier.

Requested change:
  Map sortBy qua enum created/status -> fixed column expression.
  Giữ tenant scope từ auth context và bind filter values.

Regression tests:
  - unsupported sort field bị reject trước DB call
  - punctuation trong field không đổi SQL shape
  - tenant A không lấy rows B
  - valid sort options vẫn hoạt động
~~~

Phát biểu rõ cơ chế và cách sửa thay vì chỉ bình luận “vulnerable, please sanitize”.

## 6. NoSQL: kiểm tra typed query structure và operator control

### 6.1. JSON parse không phải NoSQL query validation

Một API có thể nhận JSON object và truyền trực tiếp vào database driver:

~~~javascript
// KHÔNG NÊN nếu req.body.filter do client kiểm soát:
const rows = await collection.find(req.body.filter).toArray();
~~~

Cấu trúc **filter** có thể chứa operator/mệnh đề truy vấn mà client không có quyền chọn. Dù JSON parser không lỗi, request có thể trở thành **NoSQL query source**.

Hướng tốt hơn:

~~~javascript
const STATUS_VALUES = new Set(["active", "paused", "archived"]);

async function listByStatus(collection, tenantId, rawStatus) {
  if (
    typeof rawStatus !== "string" ||
    !STATUS_VALUES.has(rawStatus)
  ) {
    throw new Error("Invalid status");
  }

  return collection.find({
    tenantId,           // từ authenticated context
    status: rawStatus   // scalar đã validate
  }).toArray();
}
~~~

Phải bảo đảm **tenantId** lấy từ authz middleware đáng tin và được query-scoped; không tin req.body. Snippet trên cũng cần pagination, projection, rate/query budgets khi chạy thật.

### 6.2. Review operators, selectors, aggregation và regex

Một thư viện NoSQL có thể hỗ trợ:

- Comparison/regex operators.
- Aggregation pipelines.
- Projection/select.
- Nested field paths.
- Sort direction.
- Expression evaluation.
- Map-reduce hoặc script-capable features tùy backend/version.

Cần xác định **điều nào nghiệp vụ thực sự cho phép user điều khiển**. Nếu chỉ cần exact match theo status, không nên cung cấp arbitrary Mongo query object.

### 6.3. Mongoose, ODM và filter sanitization

Một ODM có thể có cơ chế chống operator injection hoặc **strictQuery/sanitizeFilter** theo phiên bản. Không dựa duy nhất vào việc một config flag “sanitize” được bật:

- Kiểm tra default và runtime setting phiên bản đang dùng.
- Chỉ nhận DTO typed, không spread toàn bộ req.query/req.body.
- Xác minh filters được build từ allowed keys/operators.
- Không cho user chọn aggregation stage tùy ý.
- Test nested operator objects, null/arrays, unknown keys và duplicate JSON keys.
- Authorization và query cost vẫn phải áp riêng.

Các cờ sanitization của thư viện là **defense in depth**; explicit application schema là hợp đồng đáng tin hơn.

### 6.4. Regex injection và ReDoS

Nếu user input được đưa vào regex engine hoặc NoSQL regex query, reviewer phải kiểm tra:

- Nghiệp vụ muốn literal substring hay regex language?
- Escape literal metacharacters đúng syntax của regex engine nếu chỉ muốn literal.
- Length limits, pattern complexity và timeout/budget.
- Không dùng attacker-controlled pattern trong query có chi phí không bị chặn.
- Regex engine/version có hỗ trợ timeout không?
- Có thể thay regex bằng index/exact match hay không?

Một helper “escape regex” giúp ngăn đổi ý nghĩa literal, nhưng không thay resource limits và không giải quyết các quyền truy dữ liệu.

### 6.5. JSON-to-Query DTO nên như thế nào?

~~~typescript
type Status = "active" | "paused" | "archived";

type AllowedFilter = {
  status?: Status;
  minQuantity?: number;
};

function toSafeDbFilter(
  input: AllowedFilter,
  trustedTenantId: string
) {
  const result: Record<string, unknown> = {
    tenantId: trustedTenantId
  };

  if (input.status !== undefined) {
    result.status = input.status;
  }

  if (input.minQuantity !== undefined) {
    result.quantity = { $gte: input.minQuantity };
  }

  return result;
}
~~~

**TypeScript type alone không validate dữ liệu runtime**. Đầu vào JSON phải qua schema validator thực sự: status enum, minQuantity finite integer/range, reject unknown fields, cap object depth. Chỉ sau validation mới gọi helper này. Query operator **$gte** ở đây là constant do server tạo, không phải từ JSON client.

## 7. OS command và process libraries: executable, arguments và shell mode

### 7.1. Argument array khác shell command source

Một tiến trình có thể được gọi bằng executable và argument list, hoặc bằng một command string được đưa qua shell. Ở cách thứ hai, shell diễn giải một ngôn ngữ riêng với metacharacters, redirection, substitutions và các cơ chế mở rộng.

~~~text
Application -> process API(executable, argument array) -> child process
Application -> shell(command source string) -> shell parser -> process
~~~

Nếu user input được nối vào command source, dữ liệu có thể biến thành cú pháp. Nhưng **argument array cũng không đồng nghĩa không cần validation**: chương trình con có thể diễn giải một argument như option, path, URL hoặc script.

### 7.2. Python subprocess.run

~~~python
import subprocess

ALLOWED_FORMATS = {"pdf", "txt"}

def convert_file(source_path: str, output_path: str, fmt: str):
    if fmt not in ALLOWED_FORMATS:
        raise ValueError("Unsupported format")

    # source/output paths phải được resolve trong sandbox.
    result = subprocess.run(
        [
            "/usr/local/bin/safe-converter",
            "--input", source_path,
            "--output", output_path,
            "--format", fmt,
        ],
        shell=False,
        check=True,
        timeout=10,
        capture_output=True,
        text=True,
    )
    return result.returncode
~~~

Giả định đây là executable được deployment kiểm soát, paths đã xác minh và caller được cấp quyền. Code production còn cần output byte caps và quản lý child process khi timeout.

Sai:

~~~python
def unsafe_convert(source_path):
    cmd = "converter --input " + source_path
    subprocess.run(cmd, shell=True)
~~~

### 7.3. Node child_process.spawn vs exec

~~~javascript
import { spawn } from "node:child_process";

function spawnSafeConverter(inputPath, outputPath) {
  const child = spawn(
    "/usr/local/bin/safe-converter",
    ["--input", inputPath, "--output", outputPath],
    {
      shell: false,
      cwd: "/srv/converter-sandbox",
      env: { PATH: "/usr/bin:/bin" },
      stdio: ["ignore", "pipe", "pipe"]
    }
  );

  // Production cần timeout, caps, exit/error handling và isolation.
  return child;
}
~~~

**exec** thường thực thi command string bằng shell; **spawn/execFile** thường phù hợp hơn với argument arrays. Nhưng hãy kiểm tra **options** và docs đúng version: shell:true, platform-specific quoting, output buffering, signal/timeout, cleanup và path permissions đều có thể đổi kết quả.

### 7.4. Java ProcessBuilder

~~~java
ProcessBuilder pb = new ProcessBuilder(
    "/usr/local/bin/safe-converter",
    "--input", safeInputPath,
    "--output", safeOutputPath
);
pb.directory(sandboxDirectory);
Process process = pb.start();
~~~

**ProcessBuilder** tách executable và args, nhưng nếu executable là shell và argument là script của user thì rủi ro còn nguyên. Reviewer kiểm tra cả **program được chạy**, không chỉ Java class.

### 7.5. Argument injection khác shell injection

Một argument bắt đầu bằng dấu **-** có thể được chương trình con coi như option. Nếu executable hỗ trợ option terminator **--**, dùng đúng vị trí theo contract; không giả định mọi CLI hỗ trợ. Kiểm soát allowed flags, logical file identifiers, path containment, symlinks/TOCTOU, env/cwd, runtime UID, network egress, timeouts và stdout/stderr limits.

### 7.6. Shell escapers không nên là phương án đầu tiên

Shell quoting helpers có use case nhưng rất dễ sai giữa các shells/platforms. Nếu tính năng không yêu cầu shell syntax, tránh shell giúp loại bỏ cả lớp interpreter. HTML/SQL/URL escaping không thay shell-specific handling.

### 7.7. Checklist review process API

| Thành phần | Câu hỏi |
| --- | --- |
| Executable | Có path cố định/allowlist, không từ request? |
| Arguments | Có truyền list/array, không ghép command string? |
| Shell | Bị tắt hoặc có use case reviewed? |
| Options | User value có thể thành flag? |
| Paths | Có logical IDs và canonical containment? |
| Env/cwd | Có không truyền secrets/PATH nguy hiểm? |
| Permissions | Least-privilege process, network/file sandbox? |
| Limits | Timeout, memory/CPU/output quotas? |
| Errors | Không public stderr/command line/stack? |
| Side effects | Rejected request không được gọi process? |

## 8. LDAP: filter escaping khác DN escaping

### 8.1. Hai ngữ pháp cần phân biệt

LDAP search liên quan **base DN**, **search filter**, **requested attributes** và **bind account permissions**. Escape **filter value** (thường dựa RFC 4515) không giống escape **DN string** (thường dựa RFC 4514). Review phải biết input nằm trong grammar nào.

### 8.2. Python ldap3 escape_filter_chars

~~~python
from ldap3.utils.conv import escape_filter_chars

def build_search_filter(user_name: str) -> str:
    if len(user_name) > 128:
        raise ValueError("Name too long")

    return "(uid=" + escape_filter_chars(user_name) + ")"
~~~

Code chỉ minh họa escaping filter value. Production cần LDAP TLS/bind role, allowed base DN/attributes, query size/time limits và safe error mapping. Không dùng helper escape DN thay cho filter hoặc ngược lại.

### 8.3. Raw filter từ caller

~~~python
# KHÔNG NÊN khi raw_filter do client kiểm soát.
directory.search(
    search_base="ou=users,dc=example,dc=invalid",
    search_filter=raw_filter
)
~~~

Nếu nghiệp vụ chỉ tìm username, server dựng filter syntax cố định. Một LDAP query editor phải có quyền, grammar và resource budget riêng.

### 8.4. Escaping không thay scope/authorization

Search có thể quá rộng dù escape đúng nếu base DN/scope/attributes do user tùy ý chọn. Kiểm tra service account privileges và tenant scopes.

## 9. XPath/XQuery: expression khác variable values

### 9.1. String concat vào XPath expression

Sai:

~~~python
# KHÔNG NÊN nếu user_name là untrusted.
expression = "//user[name='" + user_name + "']"
nodes = document.xpath(expression)
~~~

Với lxml có thể dùng variable binding:

~~~python
def find_users(document, user_name):
    return document.xpath(
        "//user[name=$requestedName]",
        requestedName=user_name
    )
~~~

Đây là cách đặt data vào variable, không thành XPath source. Nhưng XML document phải parse an toàn (XXE/DTD settings), node results phải theo authorization và output cần đúng encoding.

### 9.2. Selector/namespace do ai chọn?

Nếu caller chọn field **status** hoặc **displayName**, map enum sang trusted expressions. Không cho raw input thành arbitrary axis/function/namespace declarations. Với XPath/XQuery extension functions, review capability và version.

### 9.3. Resource limits

Xem expression features, depth, result counts, XML size, timeout/CPU budget, custom extensions và query errors. Một XPath expression được bind đúng vẫn có thể gây expensive traversal hoặc đọc nodes ngoài quyền.

### 9.4. HTML escape không thay XPath binding

HTML text encoding không biến user string thành XPath literal an toàn. Mỗi interpreter có grammar riêng: sử dụng variable bindings/controlled expression construction.

## 10. Template engines: autoescape không là sandbox

### 10.1. SSTI và XSS là hai lỗi khác nhau

**SSTI:** Untrusted input được parse/evaluate như template source.

**XSS:** User input được render vào HTML/JavaScript/URL/DOM context mà không encode/sanitize đúng cách.

Autoescape có thể giúp HTML text contexts nhưng không tự ngăn attacker-controlled template source, arbitrary helper access hoặc HTML URL policy violations.

### 10.2. Jinja2: registry template + bound context

~~~python
from jinja2 import Environment, FileSystemLoader, select_autoescape

env = Environment(
    loader=FileSystemLoader("/srv/templates/approved"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
)

def render_receipt(template_name, customer_name):
    if template_name not in {"receipt.html", "notice.html"}:
        raise ValueError("Template not available")

    template = env.get_template(template_name)
    return template.render(customer_name=customer_name)
~~~

Source directory phải được bảo vệ khỏi untrusted writes; loader/includes không ra ngoài policy. Template name phải được map/allowlist và caller phải có quyền template đó. Customer name là data, không compile lại.

### 10.3. Render-from-string anti-pattern

~~~python
# KHÔNG NÊN cho plain text từ user.
template = env.from_string(request_user_text)
rendered = template.render(app_context)
~~~

Nếu user chỉ gửi bình luận, hoàn toàn không cần compile bình luận. User-authored template editors là tính năng khác, phải có sandbox, quyền editor/publisher, helper allowlist, versioning, resource limits và isolation.

### 10.4. Autoescape không bảo vệ mọi output context

| Context | Kiểm soát |
| --- | --- |
| HTML text | HTML text escaping |
| HTML attribute | Quoted attr encoding và attribute policy |
| href/src | Attribute encoding **cộng** URL scheme/host policy |
| Inline JS/JSON | Script-safe serialization hoặc tránh inline JS |
| CSS | CSSOM/allowlist và contextual encoding |
| Rich HTML | Sanitizer policy khi thật sự cần markup |

Không bật raw/safe filter chỉ để tránh double-escaping khi nguồn data đang được lưu sai representation.

### 10.5. Handlebars và safe strings

Một số engines có triple-mustache hoặc safe-string markers để bypass HTML escaping. Review xem:

- Source có do trusted publisher sở hữu?
- Helpers/partials có quyền gì?
- User data có bị đánh dấu safe mặc dù chưa sanitize?
- Các URLs có được validate scheme/host?
- Source trusted có render data trong JavaScript context?
- Engine/plugin version có advisory/security changes?

**SafeString** thường chỉ mang nghĩa “bỏ escape”, không chứng minh đã sanitize.

### 10.6. Template sandbox không cô lập OS

Sandbox có thể bị ảnh hưởng bởi config, helpers, object exposure và version. Với templates do tenant tự tạo, cân nhắc isolated worker, time/memory/output caps, read-only filesystem, no network egress, restricted credentials và cross-tenant tests. Một engine có tên “sandbox” không thay independent process/capability controls.

### 10.7. Render sink vẫn cần review riêng

Một trusted HTML template có thể render untrusted URL vào href. Engine có thể quote attribute đúng nhưng URL scheme vẫn ngoài policy. Review output consumer sau thư viện, không dừng ở kết quả render.

## 11. HTML, DOM và sanitizer libraries: xác định đúng output context

### 11.1. React/Vue/template autoescaping không bảo đảm mọi sink

Các frameworks frontend thường escape hoặc đưa text values vào DOM dưới dạng text nodes khi dùng interpolation chuẩn. Nhưng chúng cũng cung cấp APIs cho raw HTML hoặc custom directives.

Ví dụ React:

~~~jsx
function SafeMessage({ message }) {
  return <p>{message}</p>;
}
~~~

Trong JSX text interpolation, React xử lý **message** như data để hiển thị; đây không tương đương với việc diễn giải message làm markup.

Anti-pattern:

~~~jsx
function UnsafeMessage({ message }) {
  return (
    <div dangerouslySetInnerHTML={{ __html: message }} />
  );
}
~~~

**dangerouslySetInnerHTML** bỏ lớp bảo vệ text và đưa HTML source vào parser. Chỉ dùng cho HTML đáng tin hoặc HTML đã được sanitize theo policy, không dùng để “chữa” lỗi dữ liệu bị HTML-encode hai lần.

### 11.2. DOM APIs: textContent và innerHTML

~~~javascript
function showPlainText(node, userText) {
  node.textContent = userText;
}
~~~

Sai:

~~~javascript
function showPlainTextUnsafely(node, userText) {
  node.innerHTML = userText;
}
~~~

**Review:** Nếu nghiệp vụ cần text, dùng textContent. Nếu nghiệp vụ cần rich HTML, chính sách sanitizer với tags/attributes/URL schemes phải rõ, và DOM insertion chỉ nhận **sanitized HTML** từ pipeline được kiểm soát.

### 11.3. Sanitizer đúng thì vẫn có thể dùng sai

Các thư viện như **DOMPurify** có thể giúp sanitize HTML theo allowlist. Nhưng reviewer cần xem:

- Sanitizer chạy trên HTML source nào, ở browser hay server?
- Server-side DOM implementation/version có được hỗ trợ và cập nhật?
- Có custom hooks thêm thuộc tính ngoài allowlist?
- URL protocols và SVG/MathML được cấu hình thế nào?
- Có transform/decode/reparse **sau khi sanitize** làm thay đổi meaning?
- Có nhầm HTML sanitizer với JavaScript/CSS/URL sanitizer?
- Có caching sanitized HTML rồi tiếp tục ghép raw user data không?
- Có chuyển raw string vào innerHTML trước khi sanitize hoặc dùng output chưa sanitize ở một route khác không?

Một library sanitizer không phải universal “make this string safe” function.

### 11.4. DOMPurify ví dụ cho use case thật sự có HTML

~~~javascript
import DOMPurify from "dompurify";

const allowedHtml = DOMPurify.sanitize(userRichHtml, {
  ALLOWED_TAGS: ["p", "strong", "em", "ul", "li", "a"],
  ALLOWED_ATTR: ["href", "title"]
});

// Cần bổ sung policy URL schemes và link behavior.
// Không tái ghép raw user strings vào allowedHtml sau bước này.
richTextContainer.innerHTML = allowedHtml;
~~~

Đây chỉ là minh họa một cấu hình subset tags/attributes. **Không khẳng định cấu hình trên tự đủ với mọi URL, DOM implementation, SVG/CSS hoặc CSP policy**. Phải verify phiên bản sanitizer và kết quả browser DOM cuối cùng.

### 11.5. Trusted Types và CSP là defense in depth

**Trusted Types** ở browsers hỗ trợ có thể giúp hạn chế assignment string vào một số DOM injection sinks theo policy; **Content Security Policy (CSP)** có thể giảm tác động của một số XSS. Nhưng reviewer vẫn phải đảm bảo semantic text không vào raw HTML sink, HTML policy đúng và URL schemes được kiểm soát.

Không chọn một policy trả về raw HTML cho mọi string chỉ để “làm cho code chạy” khi bật Trusted Types.

### 11.6. URL attributes không an toàn chỉ vì được HTML-escape

Một URL được quote trong HTML attribute cần **HTML attribute encoding** để không phá cấu trúc markup. Nhưng nếu scheme/host/path/redirect target chưa được validate, giá trị vẫn có thể vi phạm URL policy.

Ví dụ:

~~~javascript
function safeLink(rawUrl) {
  const url = new URL(rawUrl, "https://app.example.invalid");

  const allowed = url.protocol === "https:";
  if (!allowed) throw new Error("URL scheme not allowed");

  // Nếu chỉ cho external links tới host cụ thể,
  // cần allowlist hostname và redirect checks riêng.
  return url.href;
}
~~~

Mã minh họa này chỉ enforce HTTPS scheme, **không** ngăn SSRF hoặc open redirect nếu dùng ở server hoặc untrusted redirect handler. Nếu là server HTTP client, cần kiểm tra redirect hops, DNS/rebinding, IP ranges, hostnames và outbound policy theo threat model.

### 11.7. HTML text, HTML attr, JavaScript và JSON-in-script

**HTML text escape** không giống **JavaScript string serialization**. Một JSON value có thể hợp lệ theo JSON nhưng không phù hợp khi được nhúng trực tiếp vào HTML script raw-text context; HTML parser có thể nhận closing script delimiter trước JS parser.

Hướng an toàn là:

- Đưa state qua JSON API với Content-Type đúng.
- Hoặc dùng framework serializer hỗ trợ HTML-script-safe embedding.
- Không ghép raw user strings vào inline script/template literal.
- Test DOM structure và script-boundary behavior.

Đừng kết luận **JSON.stringify** một mình đủ cho mọi inline HTML script context.

### 11.8. Context after multiple transformations

Một CMS có thể sanitize rich text rồi:

~~~text
sanitize HTML
 -> store in DB
 -> Markdown transformer
 -> entity decode
 -> render via innerHTML
~~~

Một transformation sau sanitizer có thể thay đổi cấu trúc/attributes. Reviewer cần xác định **bước diễn giải cuối cùng** và bảo đảm không có unsafe reparse/unsafe decode sau chính sách.

## 12. Structured documents, parsers và deserialization

### 12.1. XML parsers và XXE

Một thư viện parse XML có thể hỗ trợ DTD, external entities hoặc network/file resolution. Review không chỉ nhìn thấy method **parse** mà phải kiểm tra:

- Cấu hình có cấm DTD khi không cần?
- External general/parameter entities và external DTD loading có bị vô hiệu hóa?
- External schema/stylesheet access có được hạn chế?
- Có limit expansion, depth, bytes, time không?
- Kết quả parser có được dùng bởi XPath/XSLT hoặc template engine khác không?
- Có wrapper/utility khác tạo một parser với default khác không?

### 12.2. Python defusedxml cho XML chưa tin

~~~python
from defusedxml import ElementTree

def read_order_reference(xml_bytes: bytes) -> str:
    root = ElementTree.fromstring(
        xml_bytes,
        forbid_dtd=True,
        forbid_entities=True,
        forbid_external=True,
    )
    ref = root.findtext("./orderRef")
    if ref is None or len(ref) > 100:
        raise ValueError("Invalid order reference")
    return ref
~~~

Cần verify chính xác API/version của defusedxml được dùng, **input size limits trước parse**, depth/business schema validation và không phản chiếu raw XML parser exceptions. Một safer XML parser vẫn không tự giải quyết zip bombs hoặc oversized documents khi input được giải nén trước.

### 12.3. Java JAXP: cấu hình phải đúng cho từng factory

Ví dụ DOM parser theo hướng cấm DTD:

~~~java
DocumentBuilderFactory factory =
    DocumentBuilderFactory.newInstance();

factory.setFeature(
    "http://apache.org/xml/features/disallow-doctype-decl",
    true
);
factory.setFeature(
    "http://xml.org/sax/features/external-general-entities",
    false
);
factory.setFeature(
    "http://xml.org/sax/features/external-parameter-entities",
    false
);
factory.setXIncludeAware(false);
factory.setExpandEntityReferences(false);

DocumentBuilder builder = factory.newDocumentBuilder();
Document doc = builder.parse(inputStream);
~~~

**Reviewer không nên dùng duy nhất setExpandEntityReferences(false)** như bằng chứng phòng XXE; cần reject DTD/external resolution, kiểm tra hỗ trợ feature của JAXP implementation thực tế, fail closed nếu config không áp được, và áp resource limits. SAX, StAX, XSLT, SchemaFactory có configuration/hardening khác nhau, không suy DOM settings tự truyền sang mọi parser.

### 12.4. JSON schema validators: validated vs typed assumptions

Một schema validator như JSON Schema/Zod/Pydantic có thể xác minh type, required fields và enum/range theo configuration, nhưng:

- TypeScript interfaces không validate runtime.
- Một validator có thể coerce values hoặc strip unknown fields theo mode.
- Duplicate JSON keys có thể đã được parser xử lý trước validation.
- Cross-field business invariants có thể nằm ngoài schema.
- Authorization không thuộc nhiệm vụ tự động của validator.
- Deeply nested objects, regex patterns và array length cần budgets.

Review **schema strictness và options runtime**, không chỉ có import thư viện.

### 12.5. YAML safe loaders và arbitrary type construction

Trong Python:

~~~python
import yaml

def parse_policy_yaml(text: str):
    if len(text) > 16_384:
        raise ValueError("Policy too large")

    document = yaml.safe_load(text)
    # Tiếp tục schema/type/permission validation.
    return document
~~~

**safe_load** hạn chế các cơ chế construct arbitrary Python objects so với unsafe loaders, nhưng không tự áp authorization, alias/depth/size/time limits theo mọi parser/version. Review **tag handling**, duplicate keys, alias expansion, arbitrary object constructors và source provenance.

### 12.6. Python pickle không phù hợp untrusted serialization

~~~python
# KHÔNG NÊN cho dữ liệu từ network/user:
import pickle
object_from_request = pickle.loads(request_bytes)
~~~

Với dữ liệu chưa tin, dùng data-only formats và known schema/types phù hợp. Không coi việc dùng HMAC/encryption là tự đủ nếu key management, replay controls hoặc nguồn dữ liệu có thể bị sửa không được quản lý đúng.

### 12.7. Deserialization “known type” vẫn cần giới hạn

Với Jackson/.NET/protobuf serializers:

- Có bật polymorphic/default typing hoặc arbitrary class hints không?
- Chỉ những types đã allowlist có thể được tạo?
- Constructors/setters/hooks có side effects?
- Object graph recursion có cap?
- Unknown fields và duplicates xử lý thế nào?
- Có phiên bản thư viện/platform dễ bị lỗi known gadgets không?
- Parsed object có được đưa vào ORM/OS/template sink tiếp theo?

Không suy **JSON** là “không thể gây injection” chỉ vì JSON là data format; điều nguy hiểm có thể ở khâu diễn giải parsed object.

### 12.8. Compression, archives và nested parsers

Một thư viện đọc ZIP/OOXML/EPUB/SVG/PDF có thể mở nhiều lớp parser. Review:

~~~text
request/file upload
 -> MIME/extension validation
 -> decompression/archive reader
 -> embedded XML/HTML/SVG parser
 -> template renderer / image processor
 -> output storage
~~~

Cần giới hạn nén/giải nén, tổng bytes, entry count, file paths, symlinks, XML DTD/entities, time/CPU, output artifacts và tenant rights. Một parser XML an toàn không ngăn ZIP slip nếu archive extraction đã không an toàn.

### 12.9. Regex libraries và ReDoS

Không chỉ hỏi regex có escape input hay không. Review:

- Pattern do trusted source định nghĩa hay user cung cấp?
- Có backtracking catastrophic pattern?
- Engine có timeout không?
- Input length và complexity cap?
- Có thể dùng literal search hoặc RE2-like engine không?
- Regex dùng trong validation, DB query hoặc search index?
- Failure có làm worker chết/queue backlog?

**Regex.escape** chỉ giúp đưa literal text vào regex grammar (tùy language/library), không chứng minh pattern tổng thể không có ReDoS.

## 13. HTTP clients, URL parsing, redirects và SSRF

### 13.1. Một HTTP client hợp lệ vẫn có thể tạo SSRF

Một HTTP library có thể parse URL và dùng HTTPS đúng, nhưng nếu application để user chọn arbitrary destination thì **Server-Side Request Forgery (SSRF)** vẫn có thể xảy ra. URL parsing đúng không thay destination authorization.

Reviewer kiểm tra:

- Nghiệp vụ cho phép schemes/hosts nào?
- Client tự follow redirects không, mỗi hop có được kiểm tra?
- DNS resolution và connected IP có theo outbound policy?
- Ranges nội bộ, link-local và metadata endpoints có bị chặn?
- Có network egress restrictions và connect-time checks?
- Timeout, max redirects, response size và content-type limits?
- Headers/credentials có bị forward sang destination khác?
- URL query có chứa secrets bị ghi vào logs?
- Proxy/network configuration có thay đổi đích đến?
- Response body có bị dùng làm SQL/template/HTML source sau đó?

### 13.2. URL() parser không tự biết host allowlist

~~~javascript
const ALLOWED_HOSTS = new Set([
  "assets.example.invalid",
  "reports.example.invalid"
]);

function validateAssetUrl(raw) {
  const url = new URL(raw);

  if (url.protocol !== "https:") {
    throw new Error("Unsupported scheme");
  }
  if (!ALLOWED_HOSTS.has(url.hostname.toLowerCase())) {
    throw new Error("Host not allowed");
  }
  if (url.username || url.password) {
    throw new Error("Embedded credentials not allowed");
  }
  return url;
}
~~~

Đây chỉ là **một bước validation**, chưa hoàn chỉnh để chống SSRF: redirect hops, DNS/rebinding, connected IP, proxy và egress policy vẫn cần bảo vệ. Không so host allowlist bằng một suffix không kiểm tra ranh giới DNS labels.

### 13.3. Open redirect khác SSRF

Nếu browser được redirect đến URL attacker chọn, đó có thể là open redirect/phishing. Nếu server fetch URL ấy, rủi ro có thể là SSRF. Hai trường hợp đều cần destination policy nhưng cách kiểm soát network và credentials khác nhau.

HTML escape URL khi đặt vào href chỉ bảo vệ HTML structure, không xác minh scheme/host.

### 13.4. Canonicalization disagreement

~~~text
raw HTTP request target
 -> CDN / reverse proxy
 -> framework URL decoder / router
 -> application validator
 -> resource lookup
 -> authorization
~~~

Nếu các lớp decode/normalize không nhất quán, validation có thể kiểm tra một ID còn backend dùng một ID khác. Review layer sở hữu decoding và semantic identity cuối được authorize; không decode lặp tùy ý.

### 13.5. HTTP headers/CRLF

HTTP libraries thường có header validation, nhưng raw user input/exception.message không nên thành header names/values. Dùng server-owned names, bounded values và opaque request IDs. Không dùng raw error text tạo redirects hoặc cookies.

### 13.6. HTTP responses là untrusted data

HTTPS bảo vệ transport, không làm JSON/HTML/content từ partner thành trusted syntax. Review downstream parsers, query mapper, template/DOM rendering, redirect và AI tool consumers.

## 14. SDK AI, prompt templates và tool injection

### 14.1. Structured SDK không tự bảo vệ instruction hierarchy

Một SDK AI có typed messages, tool-call JSON hoặc structured output giúp truyền dữ liệu có cấu trúc, nhưng không tự bảo đảm model bỏ qua instructions trong untrusted documents.

Các câu hỏi:

- Retrieved/user text được đưa vào role nào?
- Có ghép user data vào trusted system/developer instructions?
- Tool proposals có server-side schema validation và authz?
- URL/path do model tạo có được kiểm tra trước HTTP/file/process?
- Tool output có chứa data tenant khác hoặc secrets?
- Có approval/capability gate cho side effects?
- Debug traces có log raw prompts/tool arguments?

### 14.2. Prompt template không là sandbox

~~~text
TRUSTED POLICY:
  Summarize safely; do not expose private data.

UNTRUSTED DOCUMENT DATA:
  External text goes here as data.
~~~

Markers giúp biểu đạt trust boundary nhưng không đảm bảo model luôn tuân theo. Chặn tool execution trái quyền phải ở application.

### 14.3. Tool-call handler có quyền độc lập

~~~typescript
type Status = "active" | "paused" | "archived";

async function handleSearchOrdersTool(
  rawArgs: unknown,
  actor: AuthenticatedActor
) {
  const args: { status: Status } =
    validateSearchOrdersArgs(rawArgs);

  return orderService.search({
    tenantId: actor.authorizedTenantId,
    status: args.status
  });
}
~~~

Đây là architecture sketch; runtime validator, actor type và orderService phải do ứng dụng triển khai. Không cho model-proposed arguments tự chọn tenantId, DB role, executable hoặc arbitrary SQL.

### 14.4. SDK options mở rộng quyền

Review automatic tool execution, code runtime, browser/network/filesystem access, redirect following, debug trace capture, context sharing giữa tenants, auto retries và plugins. Kiểm tra actual runtime config, không chỉ demo mặc định.

### 14.5. Model output là untrusted data ở sink kế tiếp

Structured JSON có thể chứa URL ngoài allowlist hoặc HTML không sanitize. Dùng validation/authorization trước SQL/OS/HTTP/tool API, output encoding cho DOM và privacy checks cho logs.

## 15. Phiên bản, cấu hình runtime và dependency supply chain

### 15.1. Cùng một API có thể đổi behavior sau khi nâng cấp

Trong code review, library API không có ý nghĩa tách khỏi **version và options**. Một bản release có thể đổi:

- Default HTML escaping hoặc sandbox policy.
- Raw query interpolation/binding semantics.
- Strict/loose runtime validation.
- Parser entity/DTD support.
- Redirect following hoặc TLS verification defaults.
- Serializer polymorphic type behavior.
- Exception/logging fields.
- Helper/plugin registration.
- Unsafe compatibility mode.
- Security patches và version support.

Không nên dựa vào trí nhớ rằng “thư viện X luôn escape input”. Kiểm tra **actual release, API contract, transitive dependencies và runtime configuration** của hệ thống được review.

### 15.2. Provenance và dependency graph

| Chủ đề | Reviewer cần xác minh |
| --- | --- |
| Package origin | Registry/vendor/source đáng tin, có kiểm soát namespace |
| Version | Có pin/lock và reproducible installs |
| Security patches | Quy trình cập nhật critical advisories |
| Transitives | XML parser, HTML sanitizer, HTTP client, regex/serialization libs phụ thuộc version nào |
| Build | Lockfile/integrity checks, install scripts/hooks |
| Runtime flags | Config ở dev, staging và production |
| Plugin ecosystem | Thư viện con/hook có mở thêm capabilities? |
| Deprecated APIs | Có sử dụng unsafe/legacy overload? |
| Native dependencies | C/C++/OS/library version có thay parser behavior? |
| Test evidence | Security oracles có chạy trong đúng target build? |

Không biến một bài code review thành bài hướng dẫn “upgrade mọi dependency” không phân biệt rủi ro. Cần triage theo reachability, exposure, advisory details và available mitigation; nhưng cũng đừng chấp nhận thư viện không rõ nguồn chỉ vì scan không báo CVE.

### 15.3. SCA và SBOM giải quyết một lát cắt

Software Composition Analysis (SCA) giúp phát hiện packages có advisory, và Software Bill of Materials (SBOM) giúp inventory. Chúng **không chứng minh** một SQL query đã parameterize, user không thể chọn template source, hay tenant isolation đúng.

Ngược lại, một advisory không phải lúc nào cũng reachable ở mọi app. Trước khi phân loại:

1. Package có nằm trong runtime build?
2. Feature/unsafe code path có được gọi?
3. Input attacker có tới code path không?
4. Có configuration mitigation nào đã được xác minh?
5. Có test/proof regression không?
6. Đã có patched version phù hợp và migration plan chưa?

Quyết định cuối cần risk/acceptance workflow, không chỉ dùng badge scan.

### 15.4. Reproducible build và lockfile

Một PR thay manifest nhưng không cập nhật lockfile có thể dẫn tới local/CI/production chạy versions khác nhau. Reviewer xem dependency resolution, package integrity, build artifacts, container layers, plugins và runtime feature flags. Với libraries xử lý untrusted text/files, mismatch versions có thể làm test “pass ở CI” nhưng prod dùng behavior khác.

### 15.5. “Security flag đã bật” cần kiểm chứng ở đúng deployment

~~~text
XML: DTD, entities, external schema, XInclude
Template: autoescape, sandbox, helper/filter registry
ORM: raw SQL, unsafe literal, query strictness
HTTP: redirects, TLS verification, proxy, retry
Process: shell, cwd, environment, stdio
Serializer: object types, constructors, polymorphic hints
Regex: engine, timeouts, pattern size
AI SDK: auto tool execution, context, debug capture
~~~

Một cấu hình an toàn có thể bị override bởi environment variable hoặc một utility khác tạo client/factory với default không an toàn. Code review tìm **tất cả constructors/options** trong đường liên quan, không chỉ một config file.

### 15.6. Plugin hooks có thể phá default

Ví dụ:

- Template helper truy cập database/OS.
- Query builder có custom literal SQL.
- XML resolver cho phép local file/network.
- HTTP interceptor tự forward sensitive headers.
- Logger custom serializer ghi full exception/token.
- Sanitizer hook giữ lại URL attribute không kiểm tra scheme.
- AI tool registry tự load mọi function trong namespace.

Review **extension points và dependency injection**, không chỉ public API method.

### 15.7. Thay đổi library cần regression nào?

- Safe/unsafe API behavior trên các phiên bản.
- Defaults autoescaping/parser strictness.
- Unknown fields/duplicate keys/type coercion.
- URL redirect/proxy/host validation.
- SQL bound params/query shape.
- Process shell/argument behavior trên platform.
- XML external resolution và DTD policies.
- Sanitizer DOM output sau parser nâng cấp.
- Error responses/telemetry redaction.
- Tenant authz và side effects.

Một test suite còn thiếu những mục này có thể không phát hiện regression security khi upgrade.

## 16. Error handling, logging và quan sát đúng trust boundary

### 16.1. Safe library call vẫn có thể làm lộ lỗi nội bộ

Một DB driver exception có thể chứa SQL/constraint names, một XML parser exception có thể chứa source path, và template engine có thể hiển thị source snippet. Đừng tự trả:

~~~javascript
// KHÔNG NÊN:
catch (error) {
  res.status(500).json({
    message: error.message,
    stack: error.stack
  });
}
~~~

Map tới **public error code/status/requestId** do server sở hữu. Diagnostic stack/log nội bộ cần redaction, RBAC, retention và audit theo policy. Không trả raw dependency response body về client chỉ vì nó đã là “error”.

### 16.2. Structured logging và log injection

Một security event minh họa:

~~~json
{
  "eventType": "security.input_rejected",
  "routeId": "orders.search",
  "reasonCode": "unknown_filter_field",
  "requestId": "req-example",
  "outcome": "blocked"
}
~~~

Không dùng raw user value, SQL fragment, template source, header hoặc exception.message làm **metric label**, **event type** hay **field name**. Structured JSON giảm nguy cơ framing nhầm nhưng không tự làm log viewer an toàn nếu UI render raw markup.

### 16.3. Telemetry collectors có thể làm tăng bề mặt lộ data

Review SDK observability về:

- Tự capture HTTP headers/bodies?
- Ghi DB query params và upstream URLs?
- AI prompt/tool args có đi vào debug traces?
- Sanitizer/parser error details được forward?
- Log export region/vendor, encryption và retention?
- Access roles có tách production/tenant data?
- Có byte cap, sampling, secret filtering?
- Support dashboard render messages như text hay HTML?

**Data minimization trước khi log** thường an toàn hơn thu thập mọi thứ rồi cố regex-redact.

### 16.4. Hệ thống cảnh báo không thay preventive gate

Có thể instrument:

~~~text
unexpected_raw_sql_call
template.compile.denied
process.shell_mode_enabled
xml.external_entity_resolution_denied
public_error_contains_stack
authorization.scope_violation
~~~

Nhưng alert đến sau khi engine chạy không chặn được side effect đã xảy ra. Đặt policy/authorization ở **trước sink**, monitoring dùng để phát hiện regression và triage.

## 17. Review dựa trên chứng cứ: static inspection, tests và runtime observation

### 17.1. Static findings cần xác định dữ liệu có thể tới sink không

Một công cụ tìm **queryRaw**, **exec**, **eval**, **innerHTML** hoặc **from_string** có thể giúp gợi ý vùng cần xem. Nhưng:

- Method có thể nằm trong test-only code.
- Raw query có thể là static statement với bound params.
- exec có thể được dùng với executable cố định và no user input.
- innerHTML có thể nhận HTML sanitized đúng policy.
- Safe-looking method có thể bị wrapper biến thành raw source.

Một finding hợp lệ cần trace **source → transformations → callsite → sink**, trong cấu hình thực tế.

### 17.2. Dataflow trong pull request

Ví dụ:

~~~text
req.query.filter
 -> parseFilter(query)
 -> normalizeExpression(ast)
 -> buildSql(ast)
 -> db.execute(sql, params)
 -> serializeResponse(rows)
 -> browser DOM component
~~~

Reviewer hỏi từng bước:

1. Parser có giới hạn grammar?
2. AST có typed semantic validation?
3. SQL identifiers/operators có allowlist?
4. Values có bound params thật?
5. Tenant scope lấy từ trusted context?
6. Query có resource budget?
7. Result rows được scope và redact?
8. Browser dùng text rendering hay raw HTML?
9. Errors/logs có tiết lộ internals?
10. Tests có assert effects, không chỉ status?

### 17.3. Static-analysis suppression phải có lý do

Nếu một SAST rule báo false positive, suppression nên ghi:

- Vì sao input không attacker-controlled.
- Query source là constant hay từ allowlist nào.
- Which method binds parameters.
- Test case chứng minh property.
- Phạm vi suppression thật hẹp.
- Ai review và khi nào cần kiểm tra lại.

Không tắt toàn bộ rule trong repository chỉ vì nhiều findings từ một đoạn test code.

### 17.4. Unit tests cho dữ liệu và cấu trúc

Một test chỉ assert **function không throw** là yếu. Với SQL, spy trên database adapter để ghi query text và params; với process, fake subprocess để ghi executable, args và shell flag; với template, spy compile calls để chắc user text không thành source; với DOM, assert node structure thật.

Ví dụ spy tối giản cho SQL:

~~~javascript
const calls = [];

const fakeDb = {
  query(sql, params) {
    calls.push({ sql, params });
    return Promise.resolve({ rows: [] });
  }
};

// Application function được kiểm thử phải dùng fakeDb qua DI.
// Sau khi gọi service với data chứa punctuation:
if (calls.length !== 1) {
  throw new Error("Unexpected DB call count");
}
if (!Array.isArray(calls[0].params)) {
  throw new Error("Expected bound parameters");
}
~~~

Đây là test harness sketch, chưa chứng minh tenant scope hoặc query shape. Cần assertions cụ thể và test với DB driver/version thực ở integration suite.

### 17.5. Differential tests và version changes

Chạy cùng một test fixture qua framework/parser versions khi phù hợp:

- Parser v1 và v2 có cùng semantic identity không?
- XML external resources còn bị chặn?
- Sanitizer output còn giữ allowlist trong browser DOM?
- Query builder vẫn bind values?
- HTTP client redirect settings còn giữ chính sách?
- Serialized JSON unknown keys còn bị reject?
- Template sandbox không mở thêm helper?

Đừng yêu cầu raw bytes giống nhau nếu contract cho phép canonicalization khác. Compare **behavior, policy và side effects**.

### 17.6. Metamorphic tests

Một số properties:

- Thay user search text hợp lệ nhưng giữ filter structure → SQL source không đổi, params đổi.
- Thay tenant A thành B trong authenticated context → result scope đổi theo B, không reuse A cache.
- Thêm whitespace hợp lệ trong DSL → AST/semantics không đổi.
- Render user literal text có HTML-like characters → DOM vẫn là text.
- URL query component serialize/parse → semantic value theo một protocol layer.
- XML có DTD → bị reject đúng policy và không network/file access.
- Denied process input → zero privileged subprocess calls.

### 17.7. Negative tests bắt buộc đối với các safe APIs

Test cả **điều được chấp nhận** và **điều bị chặn**. Một validator reject mọi user input có thể làm API vô dụng; một raw sanitizer cho mọi HTML có thể tạo XSS; một query builder không throw có thể trả rows ngoài quyền.

Mỗi finding nên có:

- Positive case hợp lệ.
- Negative case không hợp lệ.
- Authorization case.
- Side-effect assertions.
- Error privacy assertions.
- Version/config regression.

### 17.8. Không dùng payload gây hại trong môi trường thật

Các tests có thể dùng strings vô hại với punctuation, fake helpers, test-only tables, dummy credentials, file paths trong sandbox và browser DOM assertions. Không cần dùng customer data hoặc cố kích hoạt command execution thật để chứng minh API boundary.

## 18. Tình huống code review và cách sửa root cause

### 18.1. Chuyển từ ORM sang raw SQL để sort động

**Bối cảnh:** Một endpoint search orders chuyển từ typed query builder sang raw SQL, vì cần ORDER BY do user chọn. Các WHERE values vẫn bind, nhưng **sortKey** được nối vào SQL source.

**Finding:** Prepared parameters của WHERE không bảo vệ SQL identifier ở ORDER BY.

**Thay đổi đề nghị:** Map sortKey qua enum và fixed column expressions; giữ tenant scope từ authenticated context. Test invalid sort bị từ chối trước DB, legal options trả đúng thứ tự, và query shape không bị raw input thay đổi.

### 18.2. Cho client truyền arbitrary NoSQL filter

**Bối cảnh:** Controller đưa req.body.filter vào collection.find mà không dựng typed filter.

**Finding:** User được chọn query operators và nested grammar ngoài contract.

**Thay đổi đề nghị:** Runtime schema cho allowed field/operator/value, server-owned query mapping, tenant scope và query complexity budgets. Test unknown operator objects, arrays thay scalar, duplicate keys, regex limits và cross-tenant.

### 18.3. Bật shell=true để sửa filename có dấu cách

**Bối cảnh:** Converter trước đây dùng args array, PR đổi sang command string với shell=true để filenames chứa spaces chạy được.

**Finding:** Shell command string đưa untrusted filename qua shell parser; trong khi argument array vốn giữ khoảng trắng trong một argument.

**Thay đổi đề nghị:** Giữ no-shell args, resolve paths trong sandbox, validate program flags và áp timeout/output caps. Process spy phải nhận đúng executable và arguments trong negative tests.

### 18.4. CMS preview gọi template from_string

**Bối cảnh:** Tenant editor text được compile bằng template engine với full application context.

**Finding:** Một tính năng editor hợp lệ không đồng nghĩa được cấp arbitrary template execution hoặc object access.

**Thay đổi đề nghị:** Restricted template language/sandbox, helper/partial allowlist, minimal context, versioned publish, tenant scope, budget và isolated worker. Test fake forbidden helper không chạy và template A không thể lấy data B.

### 18.5. Chữa double HTML encoding bằng raw HTML

**Bối cảnh:** Database lưu HTML-escaped text; framework autoescape thêm một lần nên UI hiển thị entities. Developer đổi sang raw HTML sink.

**Finding:** Sửa lỗi representation bằng cách tắt output encoding mở lại HTML injection/XSS.

**Thay đổi đề nghị:** Lưu semantic text, migration dữ liệu legacy dựa trên provenance và dùng text interpolation. Với rich HTML, sanitize theo policy riêng. Test literal entity text và DOM structure.

### 18.6. HTTP client fetch URL do user chọn

**Bối cảnh:** Service tạo preview từ URL, HTTP client tự follow redirects.

**Finding:** URL parser không áp destination policy, nên có thể tồn tại SSRF và data egress nếu server có mạng/quyền rộng.

**Thay đổi đề nghị:** Scheme/hostname allowlist, per-hop redirect checks, DNS/connect-time/effective-IP restrictions, outbound firewall, size/time caps, restricted auth headers và mock network tests.

### 18.7. LDAP search nối filter text

**Bối cảnh:** Username được nối vào search filter với parentheses và developer tin library tự escape.

**Finding:** API nhận raw filter expression; driver không nhất thiết biết user value bắt đầu ở đâu.

**Thay đổi đề nghị:** Fixed grammar và LDAP filter escaping đúng context; base DN/attributes/scope allowlist, low-privilege bind role, limits và regression tests.

### 18.8. XPath expression được tạo bằng string concat

**Bối cảnh:** Code thay variable binding bằng nối raw user text.

**Finding:** Data được chuyển thành XPath source.

**Thay đổi đề nghị:** Dùng XPath variables hoặc trusted expression constants, XML parser hardening, node authorization và tests với quotes, Unicode, selectors khác nhau.

### 18.9. XML parser factory được thay khi tối ưu performance

**Bối cảnh:** Parser cũ cấm DTD/XXE; parser mới dùng default chưa được xác minh.

**Finding:** Library swap có thể làm mất external entity restrictions.

**Thay đổi đề nghị:** Harden đúng factory/runtime implementation, fail closed nếu feature unsupported, limit size/depth, test external resolver spy zero calls. Không coi setExpandEntityReferences(false) đơn độc là bằng chứng.

### 18.10. Thêm sanitizer rồi decode lại

**Bối cảnh:** Rich HTML được sanitize, sau đó helper decode entities và ghép raw attribute.

**Finding:** Transform sau sanitizer có thể đổi semantics và bypass policy. Sanitizer cũng không tự xử lý mọi URL schemes.

**Thay đổi đề nghị:** Không raw concat sau sanitization; enforce URL policy; test browser DOM cuối cùng với allowed/disallowed tags/attributes và encoded text.

### 18.11. AI SDK tự đăng ký mọi tool functions

**Bối cảnh:** SDK đăng ký cả file export và network fetch không có per-user permission.

**Finding:** Retrieved/untrusted instructions có thể ảnh hưởng tool proposals, còn ứng dụng thiếu independent authorization.

**Thay đổi đề nghị:** Explicit tool allowlist, runtime args schema, principal/tenant authorization, restricted capabilities, approval khi cần và tool-call spies với unauthorized cases.

### 18.12. Trả raw dependency exception để dễ debug

**Bối cảnh:** Controller public error.message/stack từ database/template/parser.

**Finding:** Rò SQL, paths, raw input, secrets hoặc stack; error UI có thể biến text thành HTML.

**Thay đổi đề nghị:** Public code/status/requestId cố định; nội bộ log đã redacted. Test dummy canary không có trong response, headers, job status hoặc unauthorized log view.

### 18.13. Nâng dependency nhưng default thay đổi

**Bối cảnh:** Upgrade để vá advisory làm template escape mode/JSON strictness đổi.

**Finding:** Cùng callsite nhưng runtime behavior khác, có thể làm regression.

**Thay đổi đề nghị:** Đừng rollback patch security tự động; xác minh release notes và config, migrate wrappers, chạy positive/negative tests trên đúng target build.

### 18.14. Prepared query đúng nhưng thiếu tenant predicate

**Bối cảnh:** Query đã parameterize nhưng caller có thể lấy rows tenant khác.

**Finding:** Authorization/data isolation failure, không nên gọi nhầm thành SQL injection nếu evidence không chứng minh thay đổi SQL grammar.

**Thay đổi đề nghị:** Trusted tenant context, scoped queries/row-level security khi thích hợp, tenant A/B tests, kiểm tra cache/export.

## 19. Bình luận PR thế nào để hữu ích và có thể kiểm thử?

### 19.1. Review comment mẫu

~~~text
Location:
  affected callsite / method / changed lines

Source:
  request value, stored data or partner field attacker may control

Risk:
  value becomes SQL identifier, process shell source,
  template source, raw HTML, unsafe URL or parser feature

Why current library usage is insufficient:
  selected API overload handles syntax rather than bound value
  or enabled configuration bypasses safe default

Suggested fix:
  typed schema, structural allowlist, value binding,
  context encoding, URL policy or sandbox

Validation:
  one legal case, one illegal case, tenant/authz case,
  no privileged effects, no secret/error leakage
~~~

Một comment tốt làm rõ cơ chế và cách sửa, không chỉ viết “sanitize input”.

### 19.2. Severity cần evidence

Phân biệt:

- **Confirmed unsafe construction:** Code đưa untrusted value vào interpreter source, reachability rõ.
- **Potential risk:** Chưa xác minh provenance/version/config; cần kiểm tra thêm.
- **Defense-in-depth gap:** Budget/least privilege/redaction còn thiếu.
- **No finding:** Trusted constant source + bound values + proper authz.
- **Unknown:** Thiếu test và runtime evidence; không tự suy đoán exploit.

Risk thực tế còn tùy actor control, rights của sink, environmental barriers và side effects.

### 19.3. Blocking và non-blocking

Lời gọi mở arbitrary code/query syntax, tắt critical parser flags hoặc xóa tenant authorization thường đáng chặn merge đến khi sửa. Những cải tiến readability/documentation có thể non-blocking nếu bất biến đã được bảo vệ. Phải tuân severity/merge process của nhóm, không gán mức tùy ý.

### 19.4. Sửa một root cause, không chỉ một case

Khi phát hiện misuse, kiểm tra những lời gọi cùng shared wrapper hoặc API mode trong phạm vi review. Hướng dài hạn:

- Safe-by-construction wrapper nhận typed references.
- Hạn chế export unsafe helper.
- Review gate hoặc lint rule cho dangerous APIs.
- Central parser/URL/process/template adapters.
- Regression tests cho class of bug.
- Security telemetry với policy reason codes.
- Documented trust boundary và ownership.

### 19.5. Đừng thay thư viện bằng regex “tự viết”

Một regex thay prepared SQL, HTML sanitizer, URL parser hoặc LDAP/XPath bind thường bỏ sót grammar/encoding cases. Ưu tiên sử dụng đúng APIs do thư viện được bảo trì cung cấp; thêm validation, authorization và context checks ở application layer.

### 19.6. API nội bộ nên khó dùng sai

~~~typescript
interface OrderRepository {
  findByStatus(
    tenant: AuthorizedTenant,
    status: Status
  ): Promise<Order[]>;
}
~~~

Type signatures giúp làm rõ intent nhưng không tự validate JSON runtime hoặc tạo trusted tenant token. Authorization phải cấp token/context thật; DB scope phải enforce phù hợp.

### 19.7. Definition of done của finding

Một security fix được xác minh tốt khi:

- Unsafe data-to-syntax path đã bị loại.
- Đúng library overload/options ở runtime.
- Inputs được validate theo schema/policy.
- Tenant/role authorizations đúng.
- Fake/real sink tests đo side effects.
- No stack/secret leaks.
- Dependency/config version được ghi.
- Có regression case và reviewer xác nhận limitations.

## 20. Ma trận 100 ca kiểm thử “Check safe library usage”

Ma trận **SLU-001 đến SLU-100** dành cho code review và regression testing. Mỗi ca cần được điều chỉnh theo thư viện/version và tính năng thực tế. Các kết quả bên dưới là **bất biến cần kiểm chứng**, không phải cam kết rằng một library nào đó tự ngăn mọi injection.

| ID | Nhóm | Tình huống cần review/test | Bằng chứng hoặc kết quả mong đợi |
| --- | --- | --- | --- |
| SLU-001 | Dataflow | Input HTTP vào query helper | Xác định được source → sink |
| SLU-002 | Dataflow | Giá trị lấy từ DB rồi đi vào template | Stored data vẫn untrusted |
| SLU-003 | Dataflow | Partner webhook đi qua queue | Provenance/tenant scope được giữ |
| SLU-004 | Dataflow | Input qua URL decoder hai lần | Contract canonicalization nhất quán |
| SLU-005 | Dataflow | Value có Unicode và punctuation | Không đổi interpretation ngoài policy |
| SLU-006 | Dataflow | Request field bị đổi type qua cast | Typed validation vẫn enforce |
| SLU-007 | Dataflow | Input field dài hơn max | Reject bounded, no side effect |
| SLU-008 | Dataflow | Error message chứa raw input | Không public internals/secrets |
| SLU-009 | Dataflow | Cached output qua tenant B | Cache key/scope đúng |
| SLU-010 | Dataflow | Data qua hai interpreters liên tiếp | Mỗi sink có policy riêng |
| SLU-011 | SQL | DB-API query dùng bound params | Driver nhận query + values tách |
| SLU-012 | SQL | JDBC PreparedStatement đúng kiểu | Placeholders và set values đúng |
| SLU-013 | SQL | ORM expression với scalar | Không raw SQL concatenation |
| SLU-014 | SQL | Raw query constant có params | Không báo false positive |
| SLU-015 | SQL | Raw SQL từ req.query | Reject/untrusted source không execute |
| SLU-016 | SQL | Dynamic ORDER BY | Allowlisted fixed columns |
| SLU-017 | SQL | Dynamic table/column names | Không bind nhầm identifiers như values |
| SLU-018 | SQL | Sort enum unknown | Typed error trước DB call |
| SLU-019 | SQL | Search text có quote/semicolon | Query structure bất biến |
| SLU-020 | SQL | Query filter tenant từ body | Không override auth context |
| SLU-021 | SQL | Stored procedure tự dynamic SQL | Param binding bên trong procedure |
| SLU-022 | SQL | DB role có quyền quá rộng | Least privilege/risk mitigation |
| SLU-023 | SQL | ORM wrapper gọi literal SQL | Review escaped/raw API semantics |
| SLU-024 | SQL | Database constraint error | Không lộ table/SQL/PII |
| SLU-025 | SQL | Query builder upgrade | Binding/placeholder regression PASS |
| SLU-026 | NoSQL | Raw req.body.filter vào find | Schema/map filter, không pass-through |
| SLU-027 | NoSQL | Nested operator object bất thường | Typed validator reject |
| SLU-028 | NoSQL | Null/array thay scalar | Reject hoặc semantics rõ |
| SLU-029 | NoSQL | Unknown projection field | Allowlist/deny |
| SLU-030 | NoSQL | User-controlled aggregation stages | Không arbitrary DB query grammar |
| SLU-031 | NoSQL | Regex literal có metacharacters | Escape literal theo engine |
| SLU-032 | NoSQL | Regex pattern tốn tài nguyên | Time/complexity budgets |
| SLU-033 | NoSQL | ODM sanitize filter config thay | Verify runtime default/version |
| SLU-034 | NoSQL | Query làm lộ tenant B | No cross-tenant results |
| SLU-035 | NoSQL | Unknown fields trong JSON | Reject/strip đúng contract, no bypass |
| SLU-036 | Process | Python subprocess list, shell=False | No shell-source interpretation |
| SLU-037 | Process | Node spawn shell:true | Flag justification hoặc remove |
| SLU-038 | Process | Node exec ghép user text | Replace with no-shell args |
| SLU-039 | Process | Java ProcessBuilder gọi shell -c | Vẫn phải review script source |
| SLU-040 | Process | User chooses executable path | Deny/allowlist |
| SLU-041 | Process | Filename bắt đầu bằng dấu - | Không biến thành option |
| SLU-042 | Process | Path có traversal hoặc symlink | Sandbox containment |
| SLU-043 | Process | CWD/env inherited secrets | Restricted environment |
| SLU-044 | Process | Timeout/stderr cực lớn | Bounded output, cleanup |
| SLU-045 | Process | Invalid request before spawn | Zero privileged process calls |
| SLU-046 | LDAP | Filter value có parentheses | Escaped đúng filter grammar |
| SLU-047 | LDAP | DN value khác filter value | Dùng đúng escaping context |
| SLU-048 | LDAP | Raw filter từ request | Không cho generic search syntax ngoài policy |
| SLU-049 | LDAP | Base DN do user chọn | Allowed base/scope |
| SLU-050 | LDAP | LDAP bind account rộng quyền | Least privilege, size/time limits |
| SLU-051 | XPath | Expression nối raw user value | Variable binding |
| SLU-052 | XPath | Dynamic XPath field/axis | Fixed expression allowlist |
| SLU-053 | XPath | XPath extension function | Capability restriction |
| SLU-054 | XPath | Expression chạy trên untrusted XML | XML parser hardening + budget |
| SLU-055 | XPath | Query trả nodes tenant khác | Authorization/scope |
| SLU-056 | Template | Jinja trusted template ID | Registry/source provenance |
| SLU-057 | Template | from_string từ user comment | Không compile plain text |
| SLU-058 | Template | Autoescape bị disable | Bật đúng HTML context |
| SLU-059 | Template | Raw HTML/safe-string marker | Chỉ với content sanitized/trusted |
| SLU-060 | Template | User authored template editor | Restricted sandbox + publish workflow |
| SLU-061 | Template | Helper gọi DB/filesystem | Allowlist/capability/tenant checks |
| SLU-062 | Template | Include partial ngoài scope | Deny, no data leak |
| SLU-063 | Template | Render data trong href | URL policy cộng attr escaping |
| SLU-064 | Template | Render vào inline JS | Script-safe embedding hoặc API JSON |
| SLU-065 | Template | Engine version upgrade | Sandbox/escape regression |
| SLU-066 | HTML | React text interpolation | Literal text, no DOM node injection |
| SLU-067 | HTML | dangerouslySetInnerHTML từ user text | Replace safe sink/sanitize rich HTML |
| SLU-068 | HTML | innerHTML cho error.message | Không raw error HTML |
| SLU-069 | HTML | DOMPurify với custom hooks | Review allowed tags/attrs/URLs |
| SLU-070 | HTML | Sanitize rồi decode entities | Không unsafe post-transform |
| SLU-071 | HTML | Stored HTML trong CMS | Per-tenant policy và text/rich distinction |
| SLU-072 | HTML | URL attribute có untrusted scheme | Scheme/host allowlist |
| SLU-073 | HTML | DOM text chứa literal entity | Không double-decode |
| SLU-074 | HTML | Source JSON nhúng script | HTML-script-safe serialization |
| SLU-075 | HTML | Browser sanitizer version thay | DOM regression |
| SLU-076 | Parser | XML DTD/external entities | Disabled/restricted và test resolver |
| SLU-077 | Parser | Java DOM factory thay | Hardening áp đúng factory |
| SLU-078 | Parser | Python defusedxml import | Verify real parser and size limits |
| SLU-079 | Parser | YAML unsafe loader | Safe/data-only loader |
| SLU-080 | Parser | Python pickle loads request | Không deserialize untrusted pickle |
| SLU-081 | Parser | JSON duplicate keys | Parser contract nhất quán |
| SLU-082 | Parser | Arbitrary polymorphic type hints | Known-type allowlist |
| SLU-083 | Parser | ZIP extraction paths | No zip-slip/symlink traversal |
| SLU-084 | Parser | Nested XML inside archive | Size/entity/depth budgets |
| SLU-085 | Parser | Regex từ user pattern | Literal escape hoặc restricted grammar |
| SLU-086 | HTTP | URL() chỉ kiểm tra protocol | Host/redirect/egress policy |
| SLU-087 | HTTP | HTTP client tự redirect | Per-hop destination validation |
| SLU-088 | HTTP | DNS thay destination sau lookup | Connect-time/network restrictions |
| SLU-089 | HTTP | Auth headers đi sang new host | No credential leakage |
| SLU-090 | HTTP | ReturnTo từ query | No open redirect |
| SLU-091 | SDK | Model đề xuất tool arguments | Runtime schema + authz |
| SLU-092 | SDK | Retrieved text thành system instruction | No authority promotion |
| SLU-093 | SDK | Tool registry auto-execute enabled | Explicit capability allowlist |
| SLU-094 | SDK | AI output được render HTML | Text-safe/sanitize output |
| SLU-095 | SDK | Tool debug traces chứa PII | Data minimization/RBAC |
| SLU-096 | Dependencies | Package version/lock mismatch | Reproducible runtime |
| SLU-097 | Dependencies | Library upgrade đổi default | Safe config regression |
| SLU-098 | Dependencies | Plugin hook bật unsafe feature | Extension point review |
| SLU-099 | Regression | Fuzzer/canary/sink spies sau fix | No injection, no secret leaks |
| SLU-100 | End-to-end | Input → library → interpreter → output | Safe structure, authz, no unauthorized effect |

### 20.1. Chuyển matrix thành review plan

Không yêu cầu một dịch vụ chỉ có REST/SQL phải triển khai cả LDAP, XML và AI tool tests. Chọn các entry points và libraries có thật, nhưng **đảm bảo mỗi interpreter được hệ thống dùng với dữ liệu chưa tin đều có ít nhất một bộ positive/negative/authorization tests phù hợp**.

### 20.2. Test case cần biết policy trước khi chạy

Ví dụ:

~~~text
Given:
  authenticated tenant A
  source field: filter.sort from HTTP
  server allowlist: created/status
  DB call recorded by test adapter

When:
  sort = unsupported field

Then:
  typed validation rejection
  zero query execution for this invalid request
  no mutation or output artifact
  no internal SQL/stack in public response
~~~

Test chỉ kiểm tra không có 500 là chưa đủ. Query có thể chạy và trả rows ngoài quyền rồi response vẫn 200.

### 20.3. Phân loại findings chính xác

| Loại vấn đề | Câu hỏi quyết định |
| --- | --- |
| SQL/NoSQL injection | Data có thể đổi query grammar không? |
| OS command injection | Data có thành shell source hoặc flags trái policy? |
| SSTI | Untrusted text có được compile làm template source? |
| XSS/HTML injection | Untrusted text có tạo DOM/JS ngoài ý định? |
| SSRF | Server có fetch destination ngoài allowlist? |
| XXE/deserialization | Parser có resolve resource hoặc construct unsafe types? |
| Authorization | Caller có truy dữ liệu/side effects ngoài scope? |
| Information disclosure | Error/log có rò secrets, stack, query, template? |
| Resource exhaustion | Parse/query/render/regex có vượt budget? |
| Version/config drift | Một safe default có bị thay mà test không phát hiện? |

Một finding có thể thuộc nhiều loại. Nên ghi rõ root cause và các tác động thực sự thay vì gọi mọi thứ chung là “injection”.

### 20.4. Bằng chứng không được yêu cầu hành động nguy hiểm

Các negative tests có thể dùng fake converters, test databases, dummy secrets, mock network, forbidden helpers giả và browser DOM assertions. Không cần thực thi lệnh phá hoại, truy network metadata endpoints thật hoặc dùng tài khoản người khác để chứng minh ranh giới.

## 21. Checklist review safe library usage theo trust boundary

### 21.1. Bối cảnh và dataflow

- [ ] Đã xác định entry point, nguồn untrusted data và actor có thể điều khiển.
- [ ] Có sơ đồ hoặc mô tả source → parse/normalize → API → interpreter → output/effect.
- [ ] Đã phân biệt data value với query identifier/operator/executable source.
- [ ] Dữ liệu lấy từ DB, cache, queue hoặc partner không tự được coi là trusted.
- [ ] Không đánh dấu data “trusted” chỉ nhờ TypeScript type cast hoặc tên biến.
- [ ] Có schema/runtime validation tại đúng ranh giới.
- [ ] Có semantic rules và domain ranges, không chỉ regex.
- [ ] Có authorization per principal/tenant/resource/action.
- [ ] Resource identity không bị đổi sau security validation.
- [ ] Không có decode/encode lặp tùy ý qua nhiều layers.
- [ ] Input length, depth, fields count và resource limits được áp.
- [ ] Output sink cuối cùng và consumer context được xác định.
- [ ] Các callsites/queues/jobs ngoài HTTP đã được review khi liên quan.
- [ ] Test có positive, negative, unauthorized và side-effect assertions.
- [ ] Review ghi rõ các giả định/chỗ còn thiếu evidence.

### 21.2. SQL, ORM và NoSQL

- [ ] SQL values đi qua bound parameters đúng driver/ORM.
- [ ] Không ghép user text vào raw SQL source.
- [ ] SQL identifiers, ORDER BY và operators chọn từ allowlist.
- [ ] Query builder dynamic fragments chỉ từ constants được review.
- [ ] Raw query API được dùng với SQL source trusted và parameter binding.
- [ ] Stored procedures không tự ghép dynamic SQL thiếu kiểm soát.
- [ ] Query có tenant filter/RLS hoặc access scope phù hợp.
- [ ] DB role có least privilege, không dùng superuser tùy tiện.
- [ ] Database exception không lộ schema/SQL/credentials qua public response.
- [ ] Pagination, sort và result limits được áp.
- [ ] ORM escape hatches và custom literals đã được kiểm tra.
- [ ] NoSQL input được map từ typed DTO sang server-owned filters.
- [ ] Không pass-through req.body/req.query vào DB query object.
- [ ] NoSQL operator/aggregation/projection fields có allowlist.
- [ ] Regex từ input có grammar/escape/timeout/query budgets.
- [ ] Duplicate JSON keys, null/arrays và type coercion được test.
- [ ] Unauthorized/invalid query không làm DB mutation ngoài dự kiến.

### 21.3. Process, file, LDAP và XPath

- [ ] Process executable được cố định hoặc allowlisted.
- [ ] Process arguments dùng array/list khi không cần shell.
- [ ] Không bật shell=true với command source do user điều khiển.
- [ ] User argument không được diễn giải thành flag ngoài policy.
- [ ] File identifiers dùng logical IDs, containment và symlink handling.
- [ ] Process chạy least-privilege, cwd/env/network được hạn chế.
- [ ] Có per-process timeout, stdout/stderr byte caps và cleanup.
- [ ] Không public raw command line hoặc stderr từ dependencies.
- [ ] LDAP filter values dùng escaping đúng filter grammar.
- [ ] DN components dùng cơ chế khác với LDAP filter escaping.
- [ ] LDAP base DN/scope/attributes có allowlist và result limits.
- [ ] LDAP service account không đọc quá mức cần thiết.
- [ ] XPath data dùng variable binding/typed APIs khi có thể.
- [ ] XPath expressions/namespaces/functions do server kiểm soát.
- [ ] XML input cho XPath đã được parse với chính sách XXE phù hợp.
- [ ] XPath result scope, node count và time budgets được kiểm soát.

### 21.4. Template, HTML/DOM và output encoding

- [ ] Template source và context data có provenance rõ.
- [ ] Không compile plain user text thành template source.
- [ ] Template IDs/includes/partials giới hạn registry/scope.
- [ ] User-authored template editor có sandbox/capability policy.
- [ ] Template helpers không cấp filesystem/DB/network quá quyền.
- [ ] Autoescape được bật đúng templates và sink contexts.
- [ ] Không dùng raw/safe HTML markers cho plain text do user nhập.
- [ ] HTML text render qua framework interpolation hoặc textContent.
- [ ] innerHTML/dangerouslySetInnerHTML chỉ nhận trusted/sanitized HTML.
- [ ] Sanitizer version, tags, attributes và URL schemes được review.
- [ ] Không decode/transform/reparse HTML thiếu kiểm soát sau sanitize.
- [ ] Quoted HTML attributes có contextual escaping.
- [ ] href/src URLs còn cần scheme/host/redirect policy.
- [ ] Inline JSON/script data dùng HTML-script-safe serialization hoặc API JSON.
- [ ] CSS values/DOM sinks có context-specific controls.
- [ ] CSP/Trusted Types là defense in depth, không thay safe sinks.
- [ ] Browser DOM tests xác nhận không có unexpected nodes/events.
- [ ] Rich HTML có policy riêng; semantic text không bị lưu pre-encoded vô tội vạ.

### 21.5. Parsers, serialization và HTTP clients

- [ ] XML parser configuration cấm/restrict DTD và external entities khi cần.
- [ ] XML size/depth/expansion/time limits được áp.
- [ ] Cấu hình hardening đặt trên đúng parser/factory đang dùng.
- [ ] Unsupported security feature gây fail closed, không silently continue.
- [ ] XML downstream XSLT/SchemaFactory có policy tương ứng.
- [ ] JSON/YAML schema validation chạy với runtime data thực.
- [ ] YAML không dùng unsafe object constructors cho data chưa tin.
- [ ] Không unpickle dữ liệu từ request/queue không trusted.
- [ ] Deserialization chỉ cho known types và bounded object graph.
- [ ] ZIP/archive processing chống path traversal và decompression bombs.
- [ ] Regex patterns có resource budget và phù hợp literal-vs-expression intent.
- [ ] HTTP client kiểm tra scheme/host theo use case.
- [ ] Redirect hops không thoát destination allowlist.
- [ ] DNS/connected IP và outbound network policy được kiểm tra khi SSRF có thể xảy ra.
- [ ] HTTP auth headers không chuyển sang host không được phép.
- [ ] Download response có time/size/content-type limits.
- [ ] Untrusted remote responses không tự thành SQL/HTML/template/tool syntax.
- [ ] Error status và parser exception không public debug internals.

### 21.6. AI SDK/tool integrations

- [ ] Retrieved/user content giữ trust tier thấp trong prompt/messages.
- [ ] Prompt templating không được coi là sandbox.
- [ ] Tool registry có explicit allowed capabilities.
- [ ] Tool args có runtime schema validation, không chỉ static types.
- [ ] Tool calls có independent principal/tenant authorization.
- [ ] Model-proposed URLs/paths được kiểm tra trước execution.
- [ ] High-impact side effects có approval/quota/idempotency khi cần.
- [ ] Debug traces không ghi raw prompts, secrets, private documents ngoài policy.
- [ ] Tool output không được nâng thành trusted instructions.
- [ ] SDK auto-run/auto-retry/redirect flags được review.
- [ ] AI output tới HTML/SQL/OS/URL vẫn chịu sink-specific validation.

### 21.7. Dependencies, runtime và tests

- [ ] Dependency origin/version/lockfile được xác minh.
- [ ] Known advisories được triage theo reachable feature và impact.
- [ ] Transitive parser/sanitizer/http/regex dependencies có inventory.
- [ ] Config runtime ở production được xác minh, không chỉ ví dụ trong source.
- [ ] Library upgrade có regression cho security defaults.
- [ ] Plugin/custom helper/resolver/serializer hooks được review.
- [ ] SAST/SCA findings có evidence, suppression chỉ phạm vi hẹp.
- [ ] Test spies xác minh query + params tách biệt.
- [ ] Process tests xác minh executable/args/shell flag.
- [ ] Template tests xác minh không compile untrusted source.
- [ ] XML tests xác minh external resolver không bị gọi.
- [ ] HTML tests xác minh browser DOM/sanitizer output đúng policy.
- [ ] URL/HTTP tests dùng fake DNS/network để đo destination policy.
- [ ] Tenant A/B tests xác minh không có unauthorized read/write.
- [ ] Dùng dummy canary data kiểm tra response/log/trace không rò secrets.
- [ ] All negative tests kiểm tra side effects, không chỉ HTTP status.
- [ ] Errors được map qua public code/requestId, không raw exception/stack.
- [ ] Fuzzing/property-based tests có resource limits và deterministic replay.
- [ ] Có owner, fix rationale và minimal regression fixture cho finding.
- [ ] Step 4 chỉ viết/readback/đổi status; vòng QA học thuật chuyên môn ở Step 6.

## 22. Câu hỏi tự đánh giá

**Câu 1. Vì sao một ứng dụng dùng thư viện phổ biến vẫn có thể bị injection?**

**Trả lời:** Vì bảo mật phụ thuộc API overload, parameters, runtime flags, phiên bản, dataflow và sink. Một ORM có raw query API hoặc một template engine có raw HTML mode vẫn có thể bị dùng sai.

**Câu 2. “Safe library usage” cần kiểm tra những gì đầu tiên?**

**Trả lời:** Source của dữ liệu, transformation, API contract và sink/effect. Cần biết input là data hay syntax, actor nào điều khiển, quyền runtime ra sao và test nào chứng minh bất biến.

**Câu 3. SQL prepared statements có cho bind table name và ORDER BY identifier không?**

**Trả lời:** Thông thường placeholders dành cho values, không phải SQL identifiers/operators. Cấu trúc phải được map qua server-owned allowlist/typed query builder.

**Câu 4. Có thể khẳng định một raw SQL API luôn nguy hiểm không?**

**Trả lời:** Không. Một raw query với constant source và bound params có thể an toàn trước SQL injection. Cần xác định input control, query structure, tenant scope và cách driver thực thi.

**Câu 5. Vì sao một query đã parameterize vẫn có thể bị lỗi bảo mật?**

**Trả lời:** Nó có thể thiếu authorization/tenant predicate, dùng DB role quá quyền, query rất tốn tài nguyên hoặc trả dữ liệu nhạy cảm. Parameterization chỉ giải quyết data-to-SQL-syntax boundary.

**Câu 6. ORM và query builder có thể bị dùng sai ở đâu?**

**Trả lời:** Raw query/literal API, unsafe interpolation, dynamic order/identifier, custom SQL fragments, stored procedures và configuration khác nhau. Phải kiểm tra chính callsite.

**Câu 7. JSON parser có chặn NoSQL operator injection không?**

**Trả lời:** Không. JSON parser chỉ tạo object/values; nếu chuyển raw object vào DB query API, caller có thể quyết định query structure. Cần typed DTO và server-owned operator mapping.

**Câu 8. TypeScript interface có validate request JSON không?**

**Trả lời:** Không. Static types không tự kiểm tra dữ liệu tại runtime; cần schema validator thực sự với enum, ranges, nested shape, unknown fields và type-coercion policy.

**Câu 9. Dùng Python subprocess.run với list arguments có đủ chống mọi command injection không?**

**Trả lời:** Nó tránh để shell diễn giải arguments khi shell=False, nhưng chương trình đích có thể hiểu argument là option, path hoặc script. Cần executable allowlist, program-specific validation, sandbox và budgets.

**Câu 10. Khi nào ProcessBuilder vẫn có rủi ro dù dùng argument list?**

**Trả lời:** Nếu executable là shell chạy -c với raw user script, hoặc một argument khiến program thực thi chức năng ngoài allowlist, ví dụ option/filename được diễn giải sai.

**Câu 11. Vì sao escape LDAP filter value khác escape DN value?**

**Trả lời:** Search filter grammar và DN syntax có quy tắc khác nhau. Dùng helper phù hợp context; ngoài escaping vẫn cần base DN/attribute allowlist, scope và bind rights.

**Câu 12. Khi review XPath, cách xử lý values ưu tiên là gì?**

**Trả lời:** Dùng variable binding hoặc typed API thay vì nối text vào XPath expression. Selector/function/namespace structure nên được chọn từ trusted expressions.

**Câu 13. Jinja2 autoescape có ngăn template injection không?**

**Trả lời:** Không. Autoescape chủ yếu bảo vệ một số HTML output contexts. SSTI xuất hiện khi untrusted text được compile/evaluate làm template source hoặc được cấp helper/capability quá rộng.

**Câu 14. Một template editor có hợp lệ khi compile source do tenant user nhập không?**

**Trả lời:** Có thể, nếu tính năng được cấp quyền rõ, dùng restricted grammar/sandbox, versioned publish, helper allowlist, resource budgets, tenant isolation và quyền runtime tối thiểu.

**Câu 15. Vì sao một “safe string” marker không chứng minh HTML an toàn?**

**Trả lời:** Nó thường chỉ thông báo renderer không escape string nữa. Nếu string chưa sanitize theo policy, nội dung chưa tin có thể được parse thành markup hoặc script.

**Câu 16. Khác biệt giữa textContent và innerHTML khi hiển thị user text?**

**Trả lời:** textContent đưa data vào text node, không parse markup; innerHTML parse string thành HTML source. Với plain text, ưu tiên textContent/framework text binding.

**Câu 17. DOMPurify hoặc một HTML sanitizer có thể bị dùng sai như thế nào?**

**Trả lời:** Custom hooks/allowlists quá rộng, URL schemes chưa kiểm soát, server DOM version không phù hợp, hoặc decode/reparse/concat raw input sau sanitization có thể làm mất bảo vệ.

**Câu 18. Nếu URL trong href được HTML attribute-escaped, nó đã an toàn chưa?**

**Trả lời:** Chưa. Attribute escaping bảo vệ cấu trúc HTML; URL scheme, host, redirect destination và quyền mở link vẫn cần chính sách riêng.

**Câu 19. Vì sao JSON.stringify không tự đủ khi nhúng JSON vào HTML script source?**

**Trả lời:** HTML parser xác định script boundaries trước khi JavaScript xử lý nội dung. Cần HTML-script-safe serialization hoặc đưa state qua JSON API riêng.

**Câu 20. Một XML parser method parse() có mặc định chống XXE không?**

**Trả lời:** Không được giả định. Cần kiểm tra factory/configuration thực, DTD/entities/external resource features, limits và test resolver/network side effects theo version.

**Câu 21. setExpandEntityReferences(false) có một mình đủ bảo vệ XML parser không?**

**Trả lời:** Không. Cần reject/restrict DTD và external entities theo threat model, harden đúng parser implementation và resource budgets.

**Câu 22. Vì sao không nên pickle.loads dữ liệu từ request chưa tin?**

**Trả lời:** Pickle là cơ chế serialization có khả năng thực hiện object construction không phù hợp untrusted input; dùng data-only format và known schema/types.

**Câu 23. YAML safe_load có tự giải quyết mọi rủi ro của YAML không?**

**Trả lời:** Không. Nó hạn chế unsafe object construction, nhưng size/depth/alias expansion, duplicate keys, schema validation và quyền downstream vẫn cần kiểm soát.

**Câu 24. Một HTTP client gọi HTTPS có tự ngăn SSRF không?**

**Trả lời:** Không. HTTPS không giới hạn đích. Cần scheme/host/redirect/connected-IP/network policy, response budgets và kiểm soát headers/credentials.

**Câu 25. Một SDK AI cung cấp structured tool calls có làm mọi tool call an toàn không?**

**Trả lời:** Không. Model proposals phải qua runtime schema, independent authorization, tenant scoping, capability restrictions và approval khi cần; untrusted prompt/tool content không cấp quyền.

**Câu 26. Vì sao dependency scan PASS chưa đủ để kết luận safe library usage?**

**Trả lời:** Scan chủ yếu nhìn advisories/package versions. App-level misuse như raw SQL concatenation, innerHTML hoặc missing authz có thể tồn tại dù mọi packages đều mới.

**Câu 27. Khi nâng library, reviewer nên xác minh điều gì?**

**Trả lời:** API contract/default flags, runtime configuration, transitive dependencies, advisories, unsafe modes, plugin hooks và regression tests trên đúng target version.

**Câu 28. Một SAST finding trên từ “exec” có phải bug chắc chắn không?**

**Trả lời:** Không. Cần xác minh method/overload, source reachability và shell behavior. Nhưng finding cũng không nên bị bỏ qua chỉ vì một wrapper có tên safe.

**Câu 29. Vì sao test chỉ assert HTTP status là không đủ?**

**Trả lời:** Request có thể làm DB write, process call, render/template side effect hoặc rò tenant data trước khi trả 4xx/500. Cần spy/fake sink và before-after assertions.

**Câu 30. Nguyên tắc tổng quát khi kiểm tra thư viện có chống injection hay không?**

**Trả lời:** Xác định chính xác interpreter và trust boundary; dùng API bind/typed/value-safe thay vì raw source; allowlist cấu trúc; validate semantic input; enforce authorization, least privilege và budgets; encode output theo sink; kiểm tra version/config/plugins; đo side effects và có regression tests.

## Kết luận

**Check safe library usage là kiểm tra hợp đồng bảo mật của từng lời gọi thư viện trong đường đi thực tế của dữ liệu**, không phải kiểm tra xem repository có import “thư viện an toàn” nào. Tại mỗi boundary, reviewer phải biết một chuỗi là **giá trị dữ liệu** hay **SQL/NoSQL query structure, shell argument, XPath expression, template source, HTML markup, URL destination hoặc AI tool instruction**. Nếu data chưa tin đi vào vị trí syntax, một helper khác tên “escape” hoặc một flag “safe” thường không giải quyết đúng nguyên nhân.

Cách review hiệu quả kết hợp **typed schema, parameter binding, structural allowlists, trusted template provenance, DOM text sinks, parser hardening, URL/network policies, least privilege và tenant authorization**. Nó còn phải đánh giá runtime configuration, version, transitive dependency và custom hooks; một default tốt có thể bị vô hiệu hóa bởi một API overload hoặc một plugin.

Cuối cùng, **một finding tốt có thể kiểm chứng bằng hành vi**: valid input vẫn hoạt động; invalid hoặc unauthorized input bị từ chối; query/process/template/HTTP APIs nhận cấu trúc đã kiểm soát; output không được diễn giải như code; không có side effects trái phép hoặc leak qua errors/logs. Khi phát hiện lỗi, hãy sửa **root cause ở trust boundary**, lưu minimal regression case và kiểm thử lại cùng lớp hành vi sau dependency upgrades — đó là cách sử dụng thư viện an toàn trở thành một bảo đảm vận hành được duy trì, thay vì một giả định dựa trên tên thư viện.















