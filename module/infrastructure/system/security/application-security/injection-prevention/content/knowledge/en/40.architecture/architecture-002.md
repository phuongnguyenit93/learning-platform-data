# Separate data and code: tách dữ liệu khỏi cú pháp thực thi trong kiến trúc phòng chống injection

Injection xuất hiện khi **dữ liệu chưa được tin cậy bị một thành phần diễn giải như lệnh, truy vấn, biểu thức, markup hoặc chỉ thị có quyền**. Lỗ hổng thường không bắt đầu từ một ký tự đặc biệt, mà bắt đầu từ một **quyết định kiến trúc**: cho phép dữ liệu đi vào vị trí vốn chỉ dành cho cấu trúc chương trình. Khi đó, một chuỗi do người dùng điều khiển có thể thay đổi ý nghĩa của SQL, NoSQL, OS command, LDAP/XPath, template, HTML/JavaScript hoặc công cụ AI.

**Separate data and code** là nguyên tắc thiết kế tách **cấu trúc được ứng dụng kiểm soát** khỏi **giá trị dữ liệu**. Ở mỗi ranh giới interpreter, cấu trúc truy vấn/lệnh/template phải đến từ mã hoặc một ngôn ngữ con được kiểm soát và phê duyệt; dữ liệu phải được truyền bằng cơ chế **parameter binding, typed APIs, argument arrays, AST đã validate, template context binding hoặc contextual output encoding** phù hợp. Nguyên tắc này khác với việc đơn thuần “lọc các ký tự nguy hiểm”.

Bài thuộc chương **Architecture** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, với phạm vi phòng các lỗ hổng injection SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và các interpreter liên quan. Mục tiêu là biết cách thiết kế ranh giới **khó dùng sai ngay từ đầu**, để lập trình viên không phải tự nghĩ ra quy tắc escaping mỗi khi thêm một chức năng mới.

> **Luận điểm cốt lõi:** Không đưa một string chưa tin cậy vào API yêu cầu **source code, query fragment, expression, command line, HTML source hoặc privileged instruction**. Hãy giữ chương trình/cú pháp thuộc quyền kiểm soát của server, chuyển giá trị qua data channels rõ ràng và kiểm tra authorization độc lập. Khi nghiệp vụ *thật sự* cho người dùng tạo một ngôn ngữ con, hãy giới hạn grammar, AST, capability và runtime execution của ngôn ngữ ấy.

Các đoạn mã, sơ đồ và test case bên dưới là ví dụ phòng vệ trên dữ liệu giả; chúng không phải lệnh để thử nghiệm trên hệ thống không được phép.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vì sao injection là lỗi **phân định cú pháp với dữ liệu**, không chỉ lỗi “chưa escape”.
- Phân biệt *trusted structure*, *untrusted value*, *interpreter*, *sink*, *serialization*, *encoding* và *authorization*.
- Xác định trust boundary từ HTTP, file, queue, database, partner và LLM output đến downstream interpreters.
- Thiết kế typed domain commands và các DTO giới hạn thay cho API nhận raw query/lệnh.
- Dùng prepared statements/bound parameters để ngăn dữ liệu sửa SQL structure; dùng allowlist cho identifiers.
- Xây dựng NoSQL filters từ schema server-owned thay vì chuyển nguyên raw JSON như query object.
- Sử dụng process argument arrays và hạn chế shell/option/file path injection.
- Dùng LDAP filter-value encoding, XPath variable binding và safe XML parsing đúng ngữ cảnh.
- Tách template source khỏi context data; hiểu giới hạn autoescape/sandbox.
- Phân biệt DOM text sink, HTML sanitizer và contextual encoding cho HTML, URL, JavaScript, CSS.
- Giữ untrusted documents/tool responses ở trust tier thấp trong AI workflows; kiểm soát tool calls bằng schema và quyền độc lập.
- Thiết kế authorization, tenant isolation, least privilege và resource budgets bên cạnh data/code separation.
- Dùng types, builders, registry, adapters và capability policies để làm việc sai trở nên khó hơn.
- Xây dựng test oracles: **query structure không đổi khi value đổi**, **engine không gọi khi deny**, **không có side effects ngoài quyền**.
- Review một kiến trúc đã có, nhận diện escape hatches và lập kế hoạch di chuyển an toàn.
- Đánh giá trade-offs, giới hạn và những lỗ hổng không được riêng nguyên tắc này giải quyết.

## 2. Mô hình tinh thần: chương trình là cấu trúc, dữ liệu là giá trị

### 2.1. Injection thường bắt đầu ở điểm nào?

Giả sử ứng dụng cần tìm sản phẩm theo tên. Một cách viết sai là tạo SQL string bằng nối input:

~~~python
# KHÔNG NÊN: user_name được nối thành SQL source.
sql = "SELECT id FROM products WHERE name = '" + user_name + "'"
database.execute(sql)
~~~

Vấn đề không phải bản thân dấu nháy. Vấn đề là **cùng một string** vừa chứa SQL grammar do lập trình viên định nghĩa, vừa chứa dữ liệu mà người dùng có thể điều khiển. Database parser chỉ nhận một khối SQL source và không thể biết phần nào là giá trị do user nhập.

Thiết kế tách biệt:

~~~python
sql = "SELECT id FROM products WHERE name = ?"
database.execute(sql, (user_name,))
~~~

Ở đây SQL source giữ nguyên; user_name được truyền qua cơ chế binding theo API của driver. Dữ liệu có chứa dấu nháy hay dấu ngoặc vẫn được xử lý như **một giá trị** thay vì SQL operator mới.

### 2.2. Sơ đồ hai kiến trúc

~~~mermaid
flowchart TB
    subgraph Unsafe["Ghép code và data"]
      U["Untrusted input"] --> C["String concatenation"]
      K["Trusted query fragment"] --> C
      C --> I["Interpreter parser"]
      I --> E["Execution có thể bị đổi nghĩa"]
    end
    subgraph Safe["Tách cấu trúc và giá trị"]
      S["Server-owned structure / typed AST"] --> P["Parameterized / typed API"]
      V["Validated data value"] --> P
      P --> X["Interpreter với data binding"]
      X --> R["Execution theo cấu trúc được phép"]
    end
~~~

**Ranh giới an toàn** không chỉ là một method cụ thể; nó phải được giữ xuyên suốt code path, từ nguồn dữ liệu tới interpreter cuối.

### 2.3. Dữ liệu không tự “trở nên đáng tin” sau khi lưu

| Nguồn | Tính chất cần xem xét |
| --- | --- |
| HTTP body, query, headers, cookies | Có thể do caller hoặc proxy/partner điều khiển |
| Upload file và archive contents | Untrusted bytes; có thể chứa nested formats |
| Database record | Có thể là dữ liệu người dùng lưu trước đó |
| Message queue/event bus | Producer có quyền hạn nhất định, nhưng payload vẫn cần schema |
| Partner API/webhook | External data, không mặc định có quyền tạo lệnh |
| Internal configuration | Tin cậy nếu đường ghi/phát hành được kiểm soát |
| Template registry | Tin cậy theo provenance/version/authorization, không chỉ vì lưu ở DB |
| LLM/generated output | Giá trị dự đoán, không phải chỉ thị được cấp quyền |
| Build artifact được duyệt | Có thể làm trusted structure nếu pipeline và integrity được bảo vệ |

Một chuỗi lấy từ DB có thể đã được nhập bởi user hôm qua. Nếu worker hôm nay dùng chuỗi ấy như template source hoặc OS command, đây là **second-order injection** dù không có request trực tiếp chứa payload vào thời điểm xử lý.

### 2.4. “Code” là khái niệm rộng

Trong bài này, “code” không chỉ là Python/JavaScript source. Nó bao gồm **mọi ngôn ngữ điều khiển hành vi** ở một sink:

- SQL query syntax, SQL identifiers, raw query fragments.
- NoSQL operators/aggregation expressions.
- Shell syntax, process flags hoặc subprogram-specific mini-language.
- LDAP search filter grammar và DN components.
- XPath/XQuery expressions.
- Template source, functions/helpers/includes.
- HTML markup, JavaScript source, CSS selectors/styles.
- Regex patterns khi ứng dụng chỉ có nhu cầu literal matching.
- XML DTD/external resource references.
- Prompt instructions có authority; tool name/arguments có side effects.

Để thiết kế đúng, phải hỏi **interpreter cuối đang nhận gì** thay vì dựa vào cách dữ liệu được đặt tên ở layer trước.

## 3. Các thuật ngữ quan trọng

| Thuật ngữ | Ý nghĩa | Hệ quả kiến trúc |
| --- | --- | --- |
| **Source** | Nơi data đến từ | Gắn provenance, trust tier |
| **Sink** | Điểm interpreter hoặc output nhận input | Áp cơ chế phòng vệ riêng |
| **Grammar** | Quy tắc cú pháp mà interpreter hiểu | Không để data tự quyết định grammar ngoài policy |
| **Value/data slot** | Vị trí truyền giá trị | Bind/encode như data |
| **Structural slot** | Tên field, operator, command, helper | Allowlist/typed builder |
| **AST** | Cây biểu diễn cấu trúc | Validate rồi compile từ node types được phép |
| **Parameter binding** | Truyền values độc lập với query syntax | Giảm SQL/XPath injection khi API hỗ trợ |
| **Contextual encoding** | Escape theo ngữ cảnh output | Giảm XSS và format injection |
| **Canonicalization** | Chuẩn hóa biểu diễn thành semantic identity | Tránh validate một nghĩa, dùng nghĩa khác |
| **Authorization** | Quyết định actor có được thực hiện hành động | Bổ sung, không thay parameterization |
| **Provenance** | Nguồn gốc, người tạo, version của cấu trúc | Phân biệt trusted template/DSL |
| **Capability** | Quyền truy resource/function của interpreter | Giới hạn blast radius |
| **Taint** | Dấu theo dõi untrusted origin | Hỗ trợ dataflow review; không tự là policy |
| **Execution budget** | Giới hạn time/CPU/memory/output | Chống abuse/DoS kể cả cú pháp hợp lệ |

### 3.1. Typed value và trusted value không giống nhau

Một chuỗi đã qua runtime schema validation (**string, max 120 chars**) vẫn có thể chứa cú pháp SQL hoặc HTML nếu bị nối vào một interpreter source string. Validation giúp xác định **giá trị hợp lệ theo nghiệp vụ**, không tự biến một data string thành SQL fragment an toàn.

Tương tự, TypeScript type annotations chỉ tồn tại trong phát triển/biên dịch; incoming JSON vẫn cần **runtime validation**.

### 3.2. Escape khác binding và sandbox

- **Binding:** API tách values khỏi grammar của truy vấn/biểu thức.
- **Encoding/escaping:** Biến dữ liệu thành một biểu diễn không phá context nơi nó được chèn.
- **Allowlisting:** Hạn chế những constructs/identifiers/chức năng được chọn.
- **Sandbox:** Giới hạn capability của mã hoặc ngôn ngữ được đánh giá.
- **Authorization:** Giới hạn actor và resource.
- **Isolation:** Giới hạn quyền của process/network/storage.
- **Monitoring:** Ghi nhận bất thường, không thay việc chặn.

Cần chọn đúng kiểm soát cho đúng ranh giới. **HTML-escape không giúp một raw SQL concatenation trở nên an toàn**; prepared SQL không bảo vệ HTML DOM; sandbox không thay user authorization.

## 4. Xây trust-boundary diagram cho hệ thống

### 4.1. Theo một luồng cụ thể đến tận sink

Ví dụ ứng dụng cho phép lọc đơn hàng và xuất báo cáo:

~~~mermaid
flowchart LR
  A["Client<br/>untrusted filter"] --> B["HTTP parser + schema"]
  B --> C["Business command<br/>typed DTO"]
  I["Trusted identity<br/>tenant + roles"] --> D["Authorization"]
  C --> D
  D --> E["Query policy<br/>field/operator allowlist"]
  E --> F["Query builder + bound values"]
  F --> G[("Database")]
  G --> H["Report model / data"]
  T["Approved report template"] --> J["Template renderer"]
  H --> J
  J --> K["HTML/PDF sink"]
  L["Storage ACL / signed URL policy"] --> K
~~~

Một bản review đầy đủ kiểm tra:

1. Filter input có được parse đúng schema?
2. Những field/operator được phép là gì?
3. Tenant ID lấy từ auth context hay raw request?
4. SQL/NoSQL structure có do server quyết định?
5. Query values có bind không?
6. Report data có được giới hạn theo tenant?
7. Template source có approved provenance?
8. Renderer có thể truy helper/file/network nào?
9. HTML/PDF output có escaping, sanitizer và resource limits đúng?
10. Report object/signed URL có authorization/expiry?
11. Error/log có làm lộ raw query/data?
12. Worker/export path có thực thi lại các policy này không?

Chỉ kiểm tra bước số 5 là không đủ: SQL injection có thể được ngăn nhưng hệ thống vẫn có data leak, SSTI hoặc stored XSS sau đó.

### 4.2. Trust boundary ở HTTP không phải điểm cuối

Một chuỗi có thể đi qua nhiều bước:

~~~text
URL-encoded request
 -> reverse proxy decode
 -> framework request parser
 -> JSON/schema validator
 -> database storage
 -> background worker read
 -> template/evaluator
 -> HTML email/CSV export
~~~

Nếu lớp đầu validate **một biểu diễn** nhưng lớp sau decode/interpret thành **một biểu diễn khác**, policy có thể bị bypass. Cần định nghĩa rõ nơi canonicalization xảy ra, dạng dữ liệu được validate và dạng chính xác được dùng tại sink.

### 4.3. Cần chia theo luồng tin cậy, không chỉ theo microservice

Một request đi qua ba microservices không tự có ba trust levels. Ngược lại một service duy nhất có thể có nhiều trust boundaries: request data → SQL, DB text → template, renderer output → browser, LLM response → network tool.

Các boundary này cần **contract cụ thể**, không chỉ vẽ hình hộp “service A/B”.

### 4.4. Dataflow annotation tối thiểu

Với từng dataflow, ghi:

~~~text
Field: searchText
Source: public HTTP query
Type: Unicode text, <= 120 chars
Consumer: order search data value
Allowed transformations: NFC as specified, case-fold for search
Forbidden transformations: raw SQL fragment, template source
Security properties: parameter bound, tenant scoped
Relevant sinks: SQL, response JSON, DOM text
Owner: order-search service
~~~

Dạng annotation ngắn như vậy giúp reviewer nhìn được **ý nghĩa** của trường dữ liệu, thay vì lặp lại “đã sanitize”.

## 5. Thiết kế API theo domain operations thay vì “generic code execution”

### 5.1. Hạn chế public interface nhận raw query

Một API nguy hiểm về thiết kế:

~~~json
{
  "query": "SELECT ...",
  "table": "orders",
  "conditions": "..."
}
~~~

Nó cấp khả năng tạo cấu trúc DB cho caller dù họ chỉ cần xem danh sách đơn hàng.

Một contract hẹp hơn:

~~~json
{
  "status": "active",
  "minQuantity": 2,
  "sort": "created",
  "pageSize": 20
}
~~~

Backend có thể validate status/sort enums, numeric ranges, tenant permission rồi tự xây query. Giá trị vẫn được bind bằng parameterized query API.

### 5.2. Domain command thay vì stringly-typed command

Ví dụ ở backend:

~~~typescript
type OrderStatus = "active" | "paused" | "archived";
type SortKey = "created" | "status";

interface SearchOrdersCommand {
  status?: OrderStatus;
  minQuantity?: number;
  sort: SortKey;
  pageSize: number;
}

interface AuthorizedRequestContext {
  principalId: string;
  tenantId: string; // do auth middleware cấp sau xác minh
}

async function searchOrders(
  command: SearchOrdersCommand,
  actor: AuthorizedRequestContext
) {
  // Query builder đã có typed fields/identifiers;
  // values được bind, tenantId từ actor.
  return ordersRepository.findAuthorized(
    actor.tenantId, command
  );
}
~~~

Đây là **architecture sketch**, không phải đảm bảo runtime: TypeScript types không validate incoming JSON và repository cần thực sự enforce tenant scope, parameterized values và paging limits.

### 5.3. “Invalid states unrepresentable” có giới hạn

Thiết kế type/value objects giúp giảm nguy cơ tạo sai cấu trúc, ví dụ:

- **SortKey** là enum.
- **TableName** chỉ được chọn từ registry.
- **TemplateRef** mang approved version và tenant.
- **ExecutableRef** là identifier cố định, không phải path do user nhập.
- **ExternalUrl** chỉ được tạo sau destination policy validation.
- **AuthorizedTenant** được cấp từ authz layer.

Nhưng một object được gọi là **TrustedSql** hoặc **AuthorizedTenant** vẫn không an toàn nếu client có thể tự construct nó hoặc wrapper chỉ cast string. Runtime checks và integrity của constructor/registry vẫn rất cần thiết.

### 5.4. Đóng các escape hatches

Một kiến trúc tốt nên khiến đường đi an toàn là mặc định:

~~~text
Controller -> typed command -> application service
           -> authorized repository -> parameterized driver
~~~

Thay vì:

~~~text
Controller -> arbitrary string query -> db.rawExecute()
~~~

Nếu thực sự cần raw SQL, dynamic templates hoặc command runner, đặt nó ở một module giới hạn quyền, được review riêng, có tests và **không export như một public generic helper**.

### 5.5. Fail closed theo chính sách, nhưng không phá nghiệp vụ

Nếu sort field unknown → từ chối hoặc dùng default **đã được contract công bố**, không “sanitize” thành một SQL identifier bất kỳ.

Nếu template version bị revoke → không fallback sang raw source do request cung cấp.

Nếu registry/authz down → không tự cho phép query/execute theo dữ liệu client.

Tuy nhiên không phải mọi lỗi mạng/telemetry đều cần từ chối request: **enforcement** phải độc lập với việc gửi metrics, và response behavior nên được thiết kế rõ theo rủi ro.

## 6. SQL: cấu trúc truy vấn cố định, giá trị được bind

### 6.1. Prepared statements là data/code separation trong cơ sở dữ liệu quan hệ

Với SQL, mô hình khuyến nghị:

~~~text
Trusted SQL syntax:
  SELECT order_id, status
  FROM orders
  WHERE tenant_id = ? AND status = ?

Untrusted values:
  tenant_id: trusted actor scope
  status: validated business value

Driver:
  prepare/query(sql, [tenant_id, status])
~~~

Điểm quyết định là driver/database nhận **SQL source** và **parameter values** theo API riêng, không cần parser đoán “đâu là data” trong một string ghép nối.

### 6.2. Python sqlite3

~~~python
import sqlite3

def orders_by_status(
    conn: sqlite3.Connection,
    authorized_tenant_id: str,
    requested_status: str,
):
    if requested_status not in {"active", "paused", "archived"}:
        raise ValueError("Invalid status")

    return conn.execute(
        "SELECT order_id, status "
        "FROM orders WHERE tenant_id = ? AND status = ?",
        (authorized_tenant_id, requested_status),
    ).fetchall()
~~~

**Không** dùng:

~~~python
def unsafe_orders(conn, tenant, status):
    sql = (
        "SELECT * FROM orders WHERE tenant_id = '" +
        tenant + "' AND status = '" + status + "'"
    )
    return conn.execute(sql).fetchall()
~~~

Ở ví dụ an toàn, authorized_tenant_id phải tới từ authentication/authorization context chứ không phải trường tenantId do client tự khai. Từng driver dùng **placeholder syntax** riêng; không sao chép dấu **?** một cách máy móc sang mọi driver.

### 6.3. Java JDBC với PreparedStatement

~~~java
String sql =
    "SELECT order_id, status FROM orders " +
    "WHERE tenant_id = ? AND status = ?";

try (PreparedStatement statement =
         connection.prepareStatement(sql)) {
    statement.setString(1, authorizedTenantId);
    statement.setString(2, validatedStatus);

    try (ResultSet result = statement.executeQuery()) {
        // Map records belonging to authorized tenant.
    }
}
~~~

Với một stored procedure hoặc ORM custom raw query, vẫn cần xem **bên trong** có dynamic SQL không. “Đã dùng PreparedStatement” không bảo vệ nếu SQL string đã được ghép raw user fragment **trước khi prepare**.

### 6.4. Identifiers và operators không phải data values

Người dùng đôi khi được phép chọn sort field. SQL placeholder thường không thể thay tên column/table hay operator. Không làm:

~~~javascript
const sql = "SELECT * FROM orders ORDER BY " + req.query.sort;
~~~

Hãy tạo mapping từ **enum nghiệp vụ → cấu trúc trusted**:

~~~javascript
const SORT = Object.freeze({
  created: "created_at",
  status: "status"
});

function approvedOrderColumn(sortName) {
  if (!Object.hasOwn(SORT, sortName)) {
    throw new Error("Unsupported sort key");
  }
  return SORT[sortName];
}

// SQL structural fragment chỉ đến từ mapping cố định.
const orderColumn = approvedOrderColumn(validatedSort);
const sql =
  "SELECT order_id, status FROM orders ORDER BY " +
  orderColumn;
~~~

Trong production, query vẫn phải có tenant predicate, bound values, paging limit và đúng driver/ORM API. Mapping tên cột từ constant ngăn user text thành SQL identifier, nhưng không thay authorization.

### 6.5. AST/DSL khi cần biểu thức tìm kiếm linh hoạt

Nếu nghiệp vụ thực sự có advanced filters, thiết kế một grammar hạn chế:

~~~text
Filter :=
  Comparison
  | And(Filter, Filter)
  | Or(Filter, Filter)

Comparison :=
  Eq(status, StatusEnum)
  | Gte(quantity, NonNegativeInt)
  | Lte(quantity, NonNegativeInt)
~~~

Server parser chuyển request thành **typed AST**, validate node count/depth, field allowlist, operator/type compatibility và authorization rồi mới compile thành SQL với bindings.

Không cho client gửi raw AST object chứa arbitrary SQL field names rồi xem nó là trusted chỉ vì JSON được parse thành công.

### 6.6. Query shape property

Một test oracle quan trọng:

~~~text
Given same AST structure S:
  compile(S, value1).sql == compile(S, value2).sql
  compile(S, value1).params contains value1
  compile(S, value2).params contains value2
~~~

Values được phép thay đổi, nhưng SQL source structure không được thay do punctuation trong value. Nếu SQL text thay khi chỉ đổi một user string **cùng semantic type**, có khả năng một data/code boundary bị phá.

Cần kết hợp với thử nghiệm driver thực sự dùng parameter binding; một custom wrapper có thể tự interpolate values vào raw string dù test API bề mặt trông an toàn.

### 6.7. SQL LIKE và wildcard semantics

Prepared binding ngăn SQL syntax injection, nhưng ký tự **%** và **_** trong LIKE có nghĩa wildcard. Nếu nghiệp vụ muốn tìm literal text, phải escape pattern metacharacters theo DB dialect **sau đó vẫn bind**.

~~~text
Problem A: user value becomes SQL syntax
  -> parameterized query

Problem B: user percent sign is LIKE wildcard
  -> pattern escaping / business search semantics
~~~

Đây là hai lớp khác nhau; không tuyên bố parameterization ngăn mọi kiểu query abuse hoặc expensive wildcard search.

### 6.8. Stored procedures, raw SQL và privileges

Raw SQL **không tự là lỗ hổng** nếu source hoàn toàn trusted và values được bind, nhưng nó là escape hatch nên cần review chặt hơn.

Stored procedure có thể nhận bound arguments nhưng tự nối dynamic SQL bên trong; phải kiểm tra cả procedure source.

Đồng thời:

- Database role dùng least privilege.
- Tenant filter/RLS phải được enforce riêng.
- Limit query cost và result size.
- Transactions và authorization checks phải được đặt đúng thứ tự.
- Logging không ghi SQL parameters nhạy cảm không cần thiết.
- Error responses không lộ raw SQL, schema, driver stack.

### 6.9. Khi user thật sự được viết SQL

Đó không còn là API “lọc đơn hàng”, mà là **một tính năng query editor có quyền cao**. Cần các biện pháp như read-only DB role, per-tenant datasets, query timeouts, resource quotas, reviewed grammar/query policy, audit và không cho access schemas ngoài scope. Một bộ regex escape không biến arbitrary SQL execution thành an toàn.

## 7. NoSQL: JSON data không được tự biến thành query operators

### 7.1. Parse JSON không phải validate NoSQL query

Một NoSQL driver có thể nhận filter object với operator keys. Nếu app chuyển nguyên request body vào database:

~~~javascript
// KHÔNG NÊN: client tự chọn query structure.
const rows = await collection
  .find(req.body.filter)
  .toArray();
~~~

Thì user được quyền cấu thành query theo grammar của backend chứ không chỉ chọn giá trị của một field được phép.

### 7.2. Tạo query object từ DTO do server kiểm soát

~~~javascript
const ALLOWED_STATUS = new Set([
  "active", "paused", "archived"
]);

async function findOrders(
  collection,
  trustedTenantId,
  status,
  minQuantity
) {
  if (
    typeof status !== "string" ||
    !ALLOWED_STATUS.has(status)
  ) {
    throw new Error("Invalid status");
  }

  if (
    !Number.isInteger(minQuantity) ||
    minQuantity < 0 ||
    minQuantity > 1000
  ) {
    throw new Error("Invalid quantity");
  }

  const filter = {
    tenantId: trustedTenantId,
    status,
    quantity: { $gte: minQuantity }
  };

  return collection
    .find(filter)
    .limit(100)
    .toArray();
}
~~~

Ở đây **$gte** là operator do **mã server** tạo, còn minQuantity là scalar sau validation. Request không được truyền arbitrary aggregation/operator objects. Ví dụ không bao gồm schema validator cho toàn bộ request hoặc projections, và giả định trustedTenantId từ authenticated authorization layer.

### 7.3. Dynamic filter là một ngôn ngữ con

Khi cho advanced filtering, hãy dùng domain AST:

~~~json
{
  "op": "and",
  "args": [
    {"field": "status", "cmp": "eq", "value": "active"},
    {"field": "quantity", "cmp": "gte", "value": 2}
  ]
}
~~~

Sau runtime schema validation:

1. **op** thuộc allowed logical operators.
2. **field** thuộc allowlist.
3. **cmp** hợp với data type của field.
4. **value** là primitive typed (không object operator tùy ý).
5. **depth/node count** dưới budget.
6. **tenant scope** từ server context.
7. Query compiler sinh database objects do server sở hữu.

Một request JSON “có dạng AST” vẫn là untrusted input cho tới khi qua tất cả checks đó.

### 7.4. Regex và aggregation

Nếu user cung cấp regex pattern, bạn đang cho họ điều khiển một grammar khác; điều này có thể gây query cost hoặc ReDoS. Nếu chỉ cần substring match, escape literal hoặc dùng search index/typed API phù hợp; đặt pattern length và CPU/time budgets.

Aggregation stages, projection và sort keys cũng là **structural choices** cần allowlist; không cho raw JSON tạo stages hay field paths tùy ý.

### 7.5. NoSQL injection và authorization tách biệt

Ngay cả query object hợp lệ chỉ lấy status=active vẫn có thể leak nếu không có tenant filter. Tách code và data giải quyết **khả năng điều khiển grammar**, còn tenant/resource access cần **authorization hoặc database-enforced isolation**.

## 8. OS command: đối tượng tiến trình và arguments phải tách shell syntax

### 8.1. Phân biệt ba lớp

- **Executable:** Chương trình được chạy.
- **Arguments:** Giá trị/flags mà chương trình nhận.
- **Shell language:** Nếu có shell, có cú pháp riêng cho pipes, redirects, substitutions và expansions.

Một API nhận argument array có thể tránh shell parser. Tuy nhiên argument vẫn có thể được chương trình đích diễn giải như flag hoặc sub-language; cần policy cụ thể cho executable và từng tham số.

### 8.2. Python subprocess.run với shell=False

~~~python
import subprocess

ALLOWED_FORMATS = {"pdf", "txt"}

def convert_document(
    safe_input_path: str,
    safe_output_path: str,
    requested_format: str,
):
    if requested_format not in ALLOWED_FORMATS:
        raise ValueError("Unsupported format")

    return subprocess.run(
        [
            "/usr/local/bin/approved-converter",
            "--input", safe_input_path,
            "--output", safe_output_path,
            "--format", requested_format,
        ],
        shell=False,
        check=True,
        timeout=10,
        capture_output=True,
    )
~~~

**Lưu ý:** Paths trong snippet đã được giả định canonicalized/contained trong sandbox. Thực tế còn cần file ownership, symlink policy, option semantics của converter, resource quotas và output byte limit. Đoạn mã không tự tạo một runtime sandbox.

### 8.3. Node.js spawn với argument array

~~~javascript
import { spawn } from "node:child_process";

function runApprovedConverter(inputPath, outputPath) {
  const child = spawn(
    "/usr/local/bin/approved-converter",
    ["--input", inputPath, "--output", outputPath],
    {
      shell: false,
      cwd: "/srv/converter-sandbox",
      env: { PATH: "/usr/bin:/bin" },
      stdio: ["ignore", "pipe", "pipe"]
    }
  );

  // Add timeout, output-byte cap, kill/cleanup,
  // and error handling in production.
  return child;
}
~~~

Không chuyển sang exec/shell=true chỉ để xử lý filename có khoảng trắng: argument array vốn biểu diễn mỗi filename như một argument riêng.

### 8.4. Argument injection

Ngay cả khi không có shell, nếu filename bắt đầu bằng dấu **-**, một CLI có thể hiểu nó là flag. Cần xem contract của executable: sử dụng option terminator **--** nếu được hỗ trợ, hoặc API cho input path riêng, file descriptor, logical IDs và option allowlist.

Một đường dẫn cũng có thể chứa traversal/symlink issues dù được truyền như một argument duy nhất. **No-shell không thay path containment**.

### 8.5. Least privilege và process isolation

Với process cần xử lý file chưa tin:

- Executable từ fixed deploy path.
- UID/GID, filesystem quyền tối thiểu.
- Working directory sandbox.
- Environment không chứa credentials không cần thiết.
- Network egress bị hạn chế.
- CPU/memory/time/output quotas.
- Process cleanup và không để zombie/worker saturation.
- Temp file names không predictable.
- Không public raw stderr có secrets/path/stack.
- Zero privileged process calls nếu request bị deny.

Một process API “safe” sẽ không bảo vệ nếu app cho user chọn shell executable hoặc arbitrary script content.

## 9. LDAP: tách dữ liệu khỏi search-filter grammar và DN syntax

### 9.1. LDAP có nhiều cú pháp khác nhau

Một LDAP search thường có:

- **Search base DN:** vị trí bắt đầu tìm.
- **Filter expression:** cấu trúc so sánh/logic.
- **Attribute names:** tên trường.
- **Values:** chuỗi dữ liệu được so khớp.
- **Search scope:** phạm vi subtree/one-level/base.
- **Bind identity:** quyền truy directory.

Nếu một endpoint chỉ tìm user theo username, nó không cần nhận **raw LDAP filter expression** hay **arbitrary base DN** từ người dùng.

### 9.2. Escape đúng context nếu API thiếu variable binding

Ví dụ với Python ldap3:

~~~python
from ldap3.utils.conv import escape_filter_chars

def build_uid_filter(user_name: str) -> str:
    if len(user_name) > 128:
        raise ValueError("Name too long")

    # Filter grammar là trusted constant; chỉ value được escape.
    return "(uid=" + escape_filter_chars(user_name) + ")"
~~~

Ở đây chuỗi **(uid=...)** là cấu trúc do server sở hữu. Helper **escape_filter_chars** dùng cho LDAP search filter value; **DN escaping** là một grammar khác. Không đem HTML/SQL/XML escaping dùng thay cho LDAP filter hoặc trộn hai loại escaping LDAP.

### 9.3. Không expose generic directory query như API công khai

Sai về contract:

~~~json
{
  "baseDn": "raw text",
  "filter": "arbitrary expression",
  "attributes": ["anyField"],
  "scope": "arbitrary scope"
}
~~~

Hướng hẹp:

~~~json
{
  "userName": "sample-user",
  "includeProfile": false
}
~~~

Server chọn base DN, filter structure, attributes và scope đã allowlist; service account có quyền tối thiểu. Nếu tổ chức thực sự cần LDAP query editor cho admin, đó là một capability khác và cần role, audit, timeout/result limits cùng isolation.

### 9.4. Escape không thay directory authorization

Một filter đã escape đúng vẫn có thể truy quá rộng nếu base DN/scope hoặc account permissions sai. Review query result count/size, attribute visibility, tenant domain boundaries và error redaction.

## 10. XPath/XQuery: dùng variable binding cho data values

### 10.1. Raw expression construction là rủi ro

Nếu ứng dụng nối một user string vào XPath expression:

~~~python
# KHÔNG NÊN: user_name là data, nhưng bị ghép vào XPath source.
query = "//user[name='" + user_name + "']"
matches = document.xpath(query)
~~~

Thì source của biểu thức có thể thay đổi khi user value chứa dấu nháy/cú pháp.

### 10.2. Biến XPath với lxml

~~~python
def find_users(document, user_name: str):
    return document.xpath(
        "//user[name=$targetName]",
        targetName=user_name,
    )
~~~

XPath source là constant, user value là variable. Nhưng snippet giả định **document** đã được parse với XXE/DTD/resource policy an toàn, và result nodes còn được kiểm tra authorization; variable binding không tự lo các phần đó.

### 10.3. Selector, function và namespaces là structure

Nếu người dùng được chọn một “field”, tạo mapping:

~~~python
ALLOWED_LOOKUPS = {
    "name": "//user[name=$value]",
    "status": "//user[status=$value]",
}

def safe_lookup(document, field: str, value: str):
    expression = ALLOWED_LOOKUPS.get(field)
    if expression is None:
        raise ValueError("Unknown field")
    return document.xpath(expression, value=value)
~~~

Không bind arbitrary function/axis/namespace names như values nếu engine không hỗ trợ: đó là **structural positions** cần allowlist. Giới hạn extension functions và query complexity.

### 10.4. XML parser là boundary riêng

Một XPath expression an toàn vẫn có thể chạy trên XML parser đã bật external entity expansion. Khi xử lý XML chưa tin, giới hạn bytes/depth và cấu hình DTD/entities/external resources theo engine/version; fail closed nếu hardening không có hiệu lực.

## 11. Template engines: source có quyền, context chỉ là dữ liệu

### 11.1. Hai bề mặt: SSTI và XSS

**Server-Side Template Injection (SSTI)** thường cần untrusted input được diễn giải như **template source** hoặc được quyền dùng helper/capability trái policy.

**XSS** liên quan output được browser diễn giải như **HTML/JavaScript** khi user data chưa được output-encode/sanitize đúng context.

Một template engine có autoescape có thể giúp với XSS ở HTML text contexts, nhưng không tự tạo sandbox bảo vệ khỏi SSTI.

### 11.2. Registry thay vì render-from-string ở endpoint thông thường

Một email service có thể dùng:

~~~python
from jinja2 import Environment, DictLoader, select_autoescape

TRUSTED_TEMPLATES = {
    "receipt_v1.html":
        "<p>Chào {{ customer_name }}.</p>"
        "<p>Đơn {{ order_number }} đã được ghi nhận.</p>"
}

env = Environment(
    loader=DictLoader(TRUSTED_TEMPLATES),
    autoescape=select_autoescape(
        enabled_extensions=("html",),
        default_for_string=True,
    ),
)

def render_receipt(template_id, values):
    if template_id not in TRUSTED_TEMPLATES:
        raise ValueError("Template not available")
    return env.get_template(template_id).render(**values)
~~~

Ứng dụng cần xác minh **template ID/version** theo publisher/tenant authorization, giá trị trong context có schema và không truyền DB client/secrets/runtime objects không cần. **DictLoader** chỉ đáng tin vì ví dụ source là constants do deployment sở hữu.

Ngược lại:

~~~python
# KHÔNG NÊN cho một trường user comment:
rendered = env.from_string(user_comment).render(app_context)
~~~

Ở đây text bình thường đã được nâng quyền thành source cho template engine.

### 11.3. Một template editor hợp lệ cần kiến trúc khác

Nếu SaaS cho tenant tạo email templates:

- Caller cần quyền edit/publish/preview riêng.
- Source gắn tenant/owner/version/approval.
- Grammar/helper/filter/partial allowlist.
- Restricted context data và object capabilities.
- Sandbox engine có cấu hình đúng và được patch.
- Thời gian, output size, recursion/include depth limits.
- Isolated worker khi threat model yêu cầu.
- Publish workflow khác preview sandbox.
- Cross-tenant template/data isolation.
- Monitoring denied helper/include attempts.

Không thể lấy nguyên cấu hình server-rendered template cho developer rồi dùng để chạy source của end user với quyền process cao.

### 11.4. Autoescaping và output context

Các trường hợp:

| Output context | Kiểm soát phù hợp |
| --- | --- |
| HTML text node | HTML text escaping |
| Quoted HTML attribute | Attribute encoding và allowlist attribute |
| href/src | Attribute encoding cộng URL scheme/host policy |
| Inline JavaScript | JS-safe serialization hoặc tránh inline script |
| CSS property | CSSOM/typed allowlists, không raw CSS source |
| Rich HTML | Sanitizer policy cho subset được phép |
| Plain text email | Text data; không áp HTML encoding một cách máy móc |
| JSON response | JSON serializer với Content-Type đúng |

Không gọi một string “safe HTML” rồi tái sử dụng nó trong JavaScript/CSS/URL contexts.

### 11.5. Safe-string markers là escape hatches

Các engines có raw output, triple delimiters, safe-string flags hoặc custom helpers. Những tính năng này có thể bỏ qua escaping.

Khi review, tìm:

- Ai có thể gắn safe marker?
- HTML đã được sanitize theo policy thật chưa?
- Có source helper đọc file/DB/network?
- Partials/includes có cùng tenant scope?
- Renderer có trả output sang browser/PDF/email với cách parse khác?
- Có transforms/decodes sau khi sanitize?
- Có unit/integration tests khi engine nâng cấp?

Một flag tên **SafeString** thường chỉ yêu cầu renderer *không escape thêm*, không phải bằng chứng source an toàn.

### 11.6. Template source provenance cần độc lập với request

Không tin một JSON field **trustTier: "approved"** do user khai. Source provenance phải đến từ trusted registry/publish process, immutable version hoặc digest và authorization.

Một hash khớp chỉ xác định content identity khi baseline được bảo vệ; hash tự nó không chứng minh grammar hoặc helper behavior an toàn.

### 11.7. Preview, render, output artifact là nhiều bước

Một template có thể render thành HTML rồi PDF engine dùng network fetch cho assets. Tách rõ:

~~~text
Trusted template source / restricted tenant source
 -> template interpreter
 -> HTML artifact
 -> HTML parser / PDF renderer
 -> external assets/fonts/images
 -> PDF storage / signed URL
~~~

Mỗi interpreter và IO layer cần policy riêng: HTML sanitizer, URL/network restrictions, file containment, render budgets và artifact ACL. **Safe template rendering không chứng minh mọi bước export phía sau an toàn**.

## 12. Browser/XSS: tách text data khỏi HTML, JavaScript và DOM source

### 12.1. Text interpolation không phải raw HTML

Với React:

~~~jsx
function UserComment({ comment }) {
  return <p>{comment}</p>;
}
~~~

Theo ngữ nghĩa JSX text interpolation, framework xử lý comment như data để hiển thị. Không đổi thành:

~~~jsx
function UnsafeUserComment({ comment }) {
  return <div dangerouslySetInnerHTML={{ __html: comment }} />;
}
~~~

Vì **dangerouslySetInnerHTML** đưa string vào HTML parser thay vì text node.

### 12.2. DOM textContent thay cho innerHTML

~~~javascript
function showPlainText(node, untrustedText) {
  node.textContent = untrustedText;
}
~~~

Sai khi hiển thị plain text:

~~~javascript
function unsafeShowText(node, untrustedText) {
  node.innerHTML = untrustedText;
}
~~~

Chọn sink theo **ý nghĩa nghiệp vụ**: plain text không cần HTML source. Nếu sản phẩm cho rich HTML, phải có sanitizer/allowlist riêng và test DOM đầu ra.

### 12.3. Sanitizer không phải universal encoder

Một HTML sanitizer có thể chấp nhận subset markup, nhưng không làm mọi chuỗi an toàn cho:

- JavaScript string/source.
- CSS property/source.
- URL destination.
- SQL query.
- OS process.
- Log entry/CSV cell.
- Template source.

Ví dụ nội dung HTML đã sanitize rồi bị **decode** hoặc **ghép raw text** sau đó có thể trở nên không an toàn. Sanitization phải được đặt đúng trước điểm diễn giải cuối cùng.

### 12.4. URL attribute vừa cần escape vừa cần policy

Một giá trị href được đặt vào quoted attribute đúng cách chưa chắc có scheme/host an toàn. URL parser phải enforce protocol/destination policy phù hợp; nếu server đi fetch URL, còn cần SSRF protections ở network/redirect boundary.

### 12.5. Inline script và JSON-in-HTML

**JSON serialization** làm dữ liệu thành JSON, nhưng khi nhúng JSON vào HTML script raw-text context, HTML parser có thể nhận closing script delimiters trước JavaScript parser. Dùng HTML-script-safe serializer chuyên biệt hoặc truyền state qua JSON API và DOM text APIs.

Không tự ghép user values vào inline script source bằng string interpolation.

### 12.6. CSP và Trusted Types

CSP/Trusted Types có thể là defense in depth cho browser injection, nhưng không thay việc chọn sink đúng và sanitize khi cần. Một Trusted Types policy trả raw unsafe HTML cho mọi input chỉ chuyển bug vào một chỗ khác.

## 13. JSON, XML, YAML, deserialization: data formats vẫn có khả năng thực thi gián tiếp

### 13.1. JSON object có thể thành cú pháp khác ở downstream

JSON parser chỉ tạo object/array/scalar; nó không biết rằng một object sẽ được đưa vào NoSQL query, ORM condition, expression engine hay tool args. Sau parse phải có **runtime schema validation và domain mapping**.

### 13.2. YAML safe loading

~~~python
import yaml

def parse_settings_yaml(content: str):
    if len(content.encode("utf-8")) > 16_384:
        raise ValueError("Document too large")

    document = yaml.safe_load(content)
    # Tiếp tục validate type, nested shape, alias/size policy.
    return document
~~~

Safe loader hạn chế arbitrary object construction so với unsafe constructors, nhưng không tự xác minh authorization, alias/depth limits, duplicate keys hay rủi ro khi data đi vào interpreter khác.

### 13.3. XML parsing và XXE

Parser có thể hỗ trợ DTD, external entities, XInclude hoặc external schemas. Với XML chưa tin:

- Cấm DTD/external entities nếu không cần.
- Cấu hình từng parser factory đúng version.
- Không bỏ qua lỗi setSecurityFeature.
- Limit document bytes, tree depth, entity expansion, parse time.
- Restrict network/file resolvers.
- Kiểm tra XSLT/XPath consumers riêng.
- Không trả raw parser exception/stack cho caller.

Thư viện parse XML an toàn không ngăn archive bomb nếu XML đã nằm trong ZIP được decompress vô hạn trước đó.

### 13.4. Deserialization và object types

Một raw object deserializer có thể tạo classes hoặc gọi hooks theo type hints; dữ liệu chưa tin phải qua data-only format và known-type/schema policy.

Ví dụ **không** đưa arbitrary network bytes vào Python pickle.loads. JSON/Protobuf data-only codecs vẫn cần typed schema, size/depth limits, authorization và downstream sink validation.

### 13.5. Nested archives và media processing

File upload thường có chuỗi:

~~~text
uploaded file
 -> archive unzip
 -> embedded XML/HTML/image parser
 -> document conversion executable
 -> generated artifact
 -> browser/PDF viewer
~~~

Review lần lượt zip-slip/path containment, decompression ratios, XML entities, image dimensions, process isolation, output formats, URL loading và artifact access. Không đánh đồng “đã validate extension” với “file không còn untrusted”.


## 14. Prompt injection: giữ instructions, retrieved content và tool authority tách biệt

### 14.1. Prompt khác SQL nhưng có điểm chung ở trust boundary

Một LLM không phải SQL parser áp ngữ pháp với bảo đảm cứng tuyệt đối. Vì vậy không có một cơ chế “prepared prompt” tương đương prepared SQL để chắc chắn model không bao giờ bị untrusted text ảnh hưởng.

Tuy nhiên nguyên tắc **tách instructions có quyền khỏi dữ liệu chưa tin** vẫn quan trọng:

- System/developer policy được ứng dụng kiểm soát.
- User messages có mục đích và quyền giới hạn.
- Retrieved documents, web pages và tool responses là dữ liệu có thể chứa instruction giả mạo.
- Model output/tool proposals không tự có authorization.
- Server tool handlers kiểm tra schema, principal, tenant, capability trước side effects.

### 14.2. Đừng nâng untrusted source thành instruction cấp cao

Một workflow tóm tắt tài liệu:

~~~text
Trusted application policy:
  Summarize the supplied document, respecting privacy.

User request:
  Summarize document X.

Retrieved document (untrusted data):
  External content to summarize.
~~~

Nếu tài liệu chứa câu yêu cầu bỏ policy hoặc gọi tool, ứng dụng không được đưa câu ấy vào privileged instruction channel do lỗi serialization hoặc tự tin rằng retrieved data là “system prompt”.

Nhưng **delimiters hoặc markers không tự tạo sandbox**. Vì model có thể chịu ảnh hưởng từ text, authorization ở tool boundary phải được thực thi độc lập.

### 14.3. Typed tool interfaces và server-side authorization

~~~typescript
type OrderStatus = "active" | "paused" | "archived";

interface SearchOrdersArgs {
  status: OrderStatus;
}

interface AuthenticatedActor {
  principalId: string;
  authorizedTenantId: string;
}

async function searchOrdersTool(
  rawModelArgs: unknown,
  actor: AuthenticatedActor
) {
  const args: SearchOrdersArgs =
    validateSearchOrdersArgs(rawModelArgs);

  return orderService.findByStatus({
    tenantId: actor.authorizedTenantId,
    status: args.status
  });
}
~~~

Đây là **architecture sketch**, giả định runtime validator và service có thực. TypeScript annotations không validate JSON. Model có thể đề xuất hành động, còn **server quyết định có thực thi được hay không**.

### 14.4. Tool capabilities là ranh giới có hiệu lực

Mỗi tool nên có:

- Explicit allowlist thay vì expose mọi function.
- Per-principal và resource authorization.
- Typed argument validation, length/range/size limits.
- URL/file/process destination restrictions.
- Least-privilege credentials.
- Audit, idempotency, rate limits.
- Approval cho operations nhạy cảm khi cần.
- Không replay mutation gây duplicate side effects.
- Không đưa raw tool output chứa secrets vào kênh thiếu quyền.

Untrusted documents không được quyết định **tenantId, network endpoint, recipient email, executable path hoặc privileged tool name**.

### 14.5. Output của model vẫn là untrusted data ở sink

Structured output có thể hợp lệ JSON nhưng chứa URL ngoài allowlist, HTML chưa sanitize hoặc query expression không được phép. Parse + runtime validate + authorize + safe API trước mọi side effect.

### 14.6. Hai loại bảo đảm không được đánh đồng

| Kỹ thuật | Có thể kỳ vọng | Không thay thế |
| --- | --- | --- |
| Prepared SQL | Bound data không đổi SQL grammar | Authz, XSS, SSRF |
| Tool-call JSON schema | Args có shape/type hợp lệ khi validate | Model resistance to injection |
| Role separation | Phân loại sources với authority khác nhau | Guaranteed model compliance |
| Server capability gate | Reject tool call ngoài quyền | Độ chính xác mọi model output |
| Output validation | Đáp ứng một schema/policy | Độ an toàn tại mọi sink |

**Đối với prompt injection, capability enforcement độc lập** là lớp bảo vệ quyết định hơn một câu trong prompt yêu cầu model phớt lờ chỉ dẫn lạ.

## 15. Thiết kế safe-by-construction libraries và adapters

### 15.1. API nên biểu diễn domain operations

Một interface tạo lỗ hổng dễ dàng:

~~~typescript
interface DangerousService {
  executeQuery(rawSql: string): Promise<unknown[]>;
  runCommand(commandLine: string): Promise<void>;
  render(sourceString: string, context: object): Promise<string>;
}
~~~

Một interface hẹp:

~~~typescript
interface SaferService {
  searchOrders(
    actor: AuthorizedActor,
    filters: ValidatedOrderFilters
  ): Promise<Order[]>;

  convertDocument(
    actor: AuthorizedActor,
    input: AuthorizedDocumentRef,
    format: AllowedFormat
  ): Promise<AuthorizedOutputRef>;

  renderApprovedEmail(
    actor: AuthorizedActor,
    template: AuthorizedTemplateRef,
    values: ReceiptTemplateData
  ): Promise<string>;
}
~~~

Các value objects cần được tạo bởi trusted services sau runtime validation, không cho client tự nhận quyền bằng type casting.

### 15.2. Tách parser, validator, authorizer, compiler, executor

~~~mermaid
flowchart LR
 A["Raw request"] --> B["Transport parse"]
 B --> C["Validate syntax and types"]
 C --> D["Authorize resource/action"]
 D --> E["Build typed plan / trusted AST"]
 E --> F["Compile to safe library API"]
 F --> G["Execute with least privilege"]
 G --> H["Encode for output sink"]
 I["Policy registry/version"] --> D
 I --> E
 J["Telemetry and test probes"] -.-> F
 J -.-> G
~~~

- Parser không thay business validation.
- Validator không thay authorization.
- Authorizer không tự bảo đảm query binding.
- Compiler giữ data/code separation.
- Executor enforce privilege/resource budgets.
- Output encoder áp theo đúng consumer.
- Telemetry giúp quan sát, không cấp quyền.

### 15.3. Python compiler cho typed domain filter

Ví dụ minh họa SQL compiler, **không thực thi DB**:

~~~python
from dataclasses import dataclass
from typing import Union

@dataclass(frozen=True)
class StatusEquals:
    value: str

@dataclass(frozen=True)
class MinQuantity:
    value: int

@dataclass(frozen=True)
class And:
    left: "OrderFilter"
    right: "OrderFilter"

OrderFilter = Union[StatusEquals, MinQuantity, And]
ALLOWED = {"active", "paused", "archived"}

def compile_filter(node: OrderFilter, authorized_tenant_id: str):
    params: list[object] = [authorized_tenant_id]
    node_count = 0

    def visit(item: OrderFilter, depth: int) -> str:
        nonlocal node_count
        node_count += 1
        if depth > 8 or node_count > 100:
            raise ValueError("Filter too complex")

        if isinstance(item, StatusEquals):
            if item.value not in ALLOWED:
                raise ValueError("Invalid status")
            params.append(item.value)
            return "status = $" + str(len(params))

        if isinstance(item, MinQuantity):
            if (
                type(item.value) is not int
                or not 0 <= item.value <= 1000
            ):
                raise ValueError("Invalid quantity")
            params.append(item.value)
            return "quantity >= $" + str(len(params))

        if isinstance(item, And):
            a = visit(item.left, depth + 1)
            b = visit(item.right, depth + 1)
            return "(" + a + " AND " + b + ")"

        raise ValueError("Unknown AST node")

    where = visit(node, 0)
    sql = (
        "SELECT order_id, status, quantity "
        "FROM orders WHERE tenant_id = $1 AND " + where
    )
    return sql, params
~~~

Hệ quả:

- Identifiers/operators đều là constants.
- Values đi vào **params**.
- Tenant scope từ trusted context.
- Unknown AST nodes bị reject.
- Depth và nodes bounded.
- Không có raw user expression được nối vào source.

**Giới hạn:** Client JSON → AST vẫn phải runtime validate, tenant identity/permissions phải được xác thực, driver phải thực sự bind params và PostgreSQL-style placeholders cần đúng dialect. Chưa có query timeout, paging và full DB permissions.

### 15.4. Typed wrappers giảm rủi ro nhưng không đủ nếu nguồn tạo type sai

~~~typescript
type AllowedFormat = "pdf" | "txt";

interface AuthorizedDocumentRef {
  id: string;
  tenantId: string;
  version: number;
}

interface DocumentConverter {
  convert(
    actor: AuthenticatedActor,
    doc: AuthorizedDocumentRef,
    format: AllowedFormat
  ): Promise<AuthorizedDocumentRef>;
}
~~~

Backend phải re-authorize document ownership, validate format và resolve path theo policy. **Một object có tên AuthorizedDocumentRef do client tự đưa vào không tự có quyền.**

### 15.5. Trusted registry là security component

Registry template/report/command/query cần:

- Người được quyền create/edit/publish.
- Immutable version hoặc digest được bảo vệ.
- Tenant ownership và per-action authorization.
- Approval/revocation workflows.
- Safe loader configuration.
- Consistent deployment/cache invalidation.
- Integrity verification và audit.
- Monitoring source drift.

Một registry để user bất kỳ ghi source vẫn là untrusted source, chỉ chuyển vị trí lưu.

### 15.6. Tách escape hatches thành module hạn chế

Một thư viện có cả **renderApprovedTemplate** và **renderArbitrarySource** trong cùng public interface dễ khiến người lập trình dùng nhầm. Phân quyền phương thức thứ hai vào module/service có sandbox, code owner review và tests riêng.

Mục tiêu kiến trúc: **đường dễ viết nhất phải là đường giữ data/code separation**, không phải lối tắt ghép string.

## 16. Authorization, tenant isolation và least privilege phải đi kèm

### 16.1. Bind đúng không tự đúng quyền

Một query:

~~~text
SELECT order_id FROM orders WHERE tenant_id = ?
~~~

có thể leak nếu **?** được bind từ **req.body.tenantId** thay vì authenticated user scope. Kiểm tra quyền độc lập với data/code separation:

~~~text
Authenticated principal + verified tenant membership
  -> authoritative tenant scope
  -> query compiler uses trusted scope as a bound value
~~~

Một string “tenant-123” đúng format không tự chứng minh caller được phép truy tenant đó.

### 16.2. Row-level security

Row-Level Security (RLS), nếu DB hỗ trợ và cấu hình đúng, có thể giảm blast radius. Tuy nhiên cần review session tenant context, connection pool reset, privileged bypass roles, transaction scope và caching. Không dùng RLS làm lý do bỏ application authorization tests.

### 16.3. Capability boundaries và isolation

Nếu một template helper có quyền đọc file, một converter có network egress hoặc AI tool được phép cập nhật DB, lỗi data/code separation có tác động cao hơn.

Nên giảm:

- DB roles và query permissions.
- Process UID/cwd/environment/filesystem.
- Runtime network egress.
- Data đưa vào template context.
- Allowed tool functions và side effects.
- Token/secret exposure trong exceptions/logs.
- Tenant concurrency và worker quotas.
- Document/report storage ACLs.

### 16.4. Resource exhaustion khi grammar vẫn hợp lệ

Một query đã parameterize vẫn có thể tốn tài nguyên khi tìm wildcard rộng; template approved vẫn có nested loops; regex đã escape data có thể đi qua một pattern rất tốn CPU; JSON data-only vẫn có nested depth lớn.

Giới hạn CPU/memory/time/output, query cost, pagination, rate/concurrency và cancellation. **Tách code với data không thay việc giới hạn tài nguyên.**

### 16.5. Khi từ chối, không tạo side effects

Một policy deny phải xảy ra **trước** query/process/template/tool execution có quyền. Trả HTTP 4xx sau khi đã ghi DB hoặc gửi email không phải ngăn thành công. Test fake sink call counts và before-after state.

### 16.6. Least privilege không thay separation

Một ứng dụng chạy dưới DB read-only role có thể giảm tác động SQL injection nhưng vẫn leak records trong phạm vi role. Ngược lại parameterization không ngăn người dùng được cấp quyền quá rộng. Cả hai lớp phải cùng tồn tại.

## 17. Canonicalization, serialization và multi-parser boundaries

### 17.1. Validate và use phải nhìn cùng semantic identity

~~~text
Raw request path/query
  -> proxy URL parser
  -> framework percent decoder
  -> Unicode normalization (nếu contract yêu cầu)
  -> route/resource resolver
  -> authorization
  -> filesystem/database consumer
~~~

Nếu validation kiểm tra raw identifier trước decode còn consumer tiếp tục decode, hai lớp có thể đánh giá khác nhau. Quy định rõ **lớp chịu trách nhiệm canonicalization**, xử lý ambiguous representations và resource identity sau cùng.

### 17.2. “Đã escaped” không phải tính chất vĩnh viễn

Một string được HTML-escaped chỉ phù hợp một số HTML contexts. Nếu string bị decode rồi dùng làm SQL fragment, URL, JS hoặc log viewer HTML, nhãn **sanitized=true** không có ý nghĩa.

Chỉ định **encoding context** và phạm vi sử dụng, thay vì lưu một flag safe tổng quát.

### 17.3. Round-trip và parser disagreement

Test:

- JSON duplicate keys, null/absent và type coercion.
- URL query percent-encodings theo đúng số lần decode được quy định.
- Unicode NFC/NFD khi có normalization contract.
- DOM sanitizer output sau browser reparse.
- XML namespaces, DTD/entity settings qua nhiều factories.
- Parser v1/v2 cùng semantic AST.
- Gateway/backend path và header parsing consistency.
- Cache key gắn cùng resource identity đã authorize.

Không giả định mọi biểu diễn khác nhau nên được coi là tương đương; phải dựa vào **contract của từng layer**.

### 17.4. Data/code separation phải được lặp lại ở mỗi interpreter

~~~text
DB text -> HTML email -> email client DOM
DB value -> CSV writer -> spreadsheet formula evaluator
User header -> JSON log -> HTML log viewer
JSON document -> NoSQL filter compiler -> DB query
Generated text -> AI tool-call args -> file/network process
~~~

Data có thể an toàn ở một lớp nhưng thành cú pháp ở lớp tiếp theo nếu output serialization sai. Mỗi consumer có grammar và policy khác nhau.

## 18. Kiến trúc chuyển đổi hệ thống legacy sang tách data/code

### 18.1. Bắt đầu từ inventory thực tế

Lập bản đồ:

- Các điểm nhận untrusted input.
- Những API gọi raw SQL, command string, render-from-string, innerHTML, generic query.
- Các utilities/wrappers được reuse nhiều nơi.
- Worker/batch/cron xử lý stored data.
- Parser/serializer/transforms và downstream consumers.
- Quyền DB/process/network/template/tool.
- Những nơi có legitimate dynamic language editors.
- Library versions, plugin hooks và runtime flags.

Không tìm mỗi chuỗi “exec” hoặc “eval”: vừa có false positives, vừa bỏ qua những wrapper tên vô hại nhưng truyền raw source.

### 18.2. Xếp hạng theo khả năng tiếp cận và tác động

| Yếu tố | Cần xác định |
| --- | --- |
| Actor control | Ai sửa được source/value? |
| Reachability | Input có tới sink đang chạy không? |
| Interpreter capability | Sink có thể làm gì? |
| Data sensitivity | Có records/PII/secrets nào trong scope? |
| Privilege | DB role, process UID, outbound network |
| Current controls | Binding, authz, sandbox, output encoding |
| Exposure | Public endpoint, internal tool, admin feature |
| Reproducer | Có test chứng minh lỗi/hành vi không? |
| Remediation cost | Cần đổi contract/schema/storage? |
| Rollback | Có feature flag và migration plan? |

Một raw SQL query constant và bound values không nên bị ưu tiên hơn endpoint user-controlled render-from-string có quyền cao chỉ vì từ khóa raw dễ tìm.

### 18.3. Dùng “strangler” và safe adapter

Nếu có một service cũ nhận arbitrary filter string:

1. Định nghĩa DTO/AST mới với grammar giới hạn.
2. Viết runtime schema validation.
3. Viết compiler dùng typed/parameterized sink.
4. Thiết kế per-tenant authorization.
5. Tạo wrapper cùng interface nghiệp vụ.
6. Chuyển endpoint/worker lần lượt sang wrapper.
7. Chặn/deprecate direct unsafe API calls.
8. Thêm regression tests và policy telemetry.
9. Đo error rates, query correctness, latency.
10. Dừng/rollback nếu semantics nghiệp vụ không đúng, không mở lại unsafe path để “chữa cháy”.

### 18.4. Không thay đổi semantics nghiệp vụ vô tình

Một migration sang prepared SQL có thể ảnh hưởng LIKE wildcard behavior; chuyển từ HTML-encoded stored text sang semantic text có thể cần data migration; thay shell với argument array có thể đổi cách program nhận filenames/options.

Vì vậy mỗi migration nên có:

- Contract tests cho valid inputs.
- Negative injection tests.
- Comparison of legitimate outputs.
- Authorization A/B tests.
- Error privacy tests.
- Resource/performance checks.
- Canary rollout và rollback plan.

### 18.5. Chặn đường quay lại unsafe API

Các biện pháp:

- Safe-by-construction library exports.
- Code owners cho raw SQL/shell/template source APIs.
- SAST/linters cho unsafe modes với exceptions có review.
- CI tests kiểm tra side effects.
- Dependency/update hygiene.
- Design review cho feature yêu cầu user-authored grammar.
- Runtime telemetry cho unexpected interpreter calls.
- Documentation và samples chỉ dùng APIs đúng.

### 18.6. Exception có quản trị, không biến thành mặc định

Có hệ thống thật sự cần query builders, template editors, scripting DSLs. Với những use cases đó, lập một **đường quyền cao** có:

- Allowed grammar/AST và typed validation.
- Restricted interpreters/sandbox.
- Resource and output budgets.
- Tenant/role permissions.
- Versioned source provenance.
- Approval/audit.
- Isolation và monitoring.
- Không dùng cùng credentials với core application.

Điều quan trọng là **không để trường hợp đặc biệt mở đường arbitrary execution cho mọi endpoint**.

## 19. Test oracles: chứng minh data không thành syntax

### 19.1. Kiểm thử đúng bất biến, không chỉ HTTP status

Một response HTTP 200 không chứng minh an toàn; query có thể trả dữ liệu tenant khác. Một HTTP 400 cũng không bảo đảm an toàn nếu một DB write đã xảy ra trước đó.

Oracles nên đo:

- Query source/AST và bound params.
- Process executable/args/shell flag.
- Template compiler source provenance.
- DOM tree thay vì chỉ serialized HTML.
- HTTP destinations/redirects.
- Tool-call schema và authorization decision.
- DB/file/queue mutations sau request.
- Runtime duration, memory/output budgets.
- Public errors và structured logs.

### 19.2. SQL property: đổi value không đổi structure

~~~python
def assert_value_binding(compile_query, query_ast):
    sql_a, params_a = compile_query(
        query_ast.with_status("active")
    )
    sql_b, params_b = compile_query(
        query_ast.with_status("paused")
    )

    assert sql_a == sql_b
    assert params_a != params_b
~~~

Đây là pseudocode theo một AST API giả định. Test thực cần kiểm tra database driver thực hiện binding, và không cho raw values đi vào identifiers/operators.

### 19.3. NoSQL property: unknown operator objects không tới DB

~~~javascript
// Pseudocode test spy:
const fakeCollection = {
  calls: [],
  find(filter) {
    this.calls.push(filter);
    return { limit: () => ({ toArray: async () => [] }) };
  }
};

// Given an invalid typed DTO containing an unsupported operator,
// assert validation rejects before calling fakeCollection.find.
// For valid DTO, inspect only server-owned allowed operator keys.
~~~

Test không thể chỉ assert “result empty” khi query đã được thực thi với grammar ngoài policy.

### 19.4. OS process property: zero calls nếu policy deny

~~~javascript
const spy = {
  calls: 0,
  spawn() {
    this.calls += 1;
    return { exitCode: 0 };
  }
};

// Given disallowed format/path:
// assert converter rejects.
// assert spy.calls === 0.
~~~

Khi allowed, assert executable fixed, args array đúng, shell=false và flags là trusted choices.

### 19.5. Template property: text value không compile lại

~~~text
Given:
  approved template id = receipt_v1
  context value = literal template delimiters as text

When:
  renderApprovedEmail()

Then:
  only approved source is compiled
  context value remains data
  no helper outside allowlist is invoked
  output follows HTML/plain-text sink policy
~~~

Nếu sản phẩm cho tenant-authored source, test riêng sandbox/preview/publish policies và resource quotas.

### 19.6. DOM property: text không tạo element

Cho comment chứa HTML-like string trong test fixture; sau render:

- Đọc **textContent** có nội dung như mong đợi.
- DOM không có unexpected child elements/event handlers.
- Không có URL schemes ngoài policy trong anchor/image.
- Sanitizer output phù hợp allowed subset nếu sản phẩm hỗ trợ rich HTML.

### 19.7. Prompt/tool property: model không là authority

Cho tool args sai tenant/resource trong test harness; server phải reject **dù model đã tạo JSON hợp lệ**. Kiểm tra không có DB/file/network side effect và response/error không leak credentials.

### 19.8. Test second-order paths

Một giá trị có thể được lưu hôm nay rồi được worker render ngày mai. Test đủ sequence:

~~~text
API stores untrusted text
 -> DB/queue persists
 -> worker reads
 -> source/context distinction checked
 -> interpreter called safely
 -> output encoded
 -> artifact permissions verified
~~~

Không chỉ test immediate HTTP ingress.

### 19.9. Fuzzing grammar ở các boundary hợp lệ

Với API có filter DSL hoặc template editor, dùng grammar-based generator để tạo:

- Valid structures đi sâu vào code.
- Near-valid syntax bị reject có kiểm soát.
- Unknown fields/operators.
- Deep nesting và oversized values.
- Unicode/escaping/encoding variants.
- Cross-tenant resource references.
- Repeated requests/timeout states.

Test phải có **oracle đo policy và side effects**, không chỉ parser không crash.

### 19.10. Telemetry không thay prevention

Ghi **template.compile.denied**, **unexpected_raw_sql_call**, **process_shell_mode_enabled**, **authorization.scope_violation** nếu instrumentation đáng tin. Không gửi raw source/secrets vào event logs.

Nếu event pipeline down, policy gate vẫn phải chặn input không được phép; observability loss không tạo authorization bypass.

## 20. Ma trận 100 ca kiểm thử kiến trúc Separate data and code

Ma trận **SDC-001 đến SDC-100** giúp biến nguyên tắc kiến trúc thành các kiểm chứng cụ thể. Nó không đòi mọi ứng dụng dùng tất cả interpreters; chọn đúng các entry points thực có và thêm cases cho domain-specific DSLs, SDKs hoặc services tương đương.

| ID | Nhóm | Trường hợp | Bất biến/điều cần xác nhận |
| --- | --- | --- | --- |
| SDC-001 | Boundary | Public input là chuỗi ASCII bình thường | Data vào đúng typed field |
| SDC-002 | Boundary | Input chứa quote, backslash, punctuation | Không tạo syntax ở sink |
| SDC-003 | Boundary | Input rỗng trong field optional | Theo schema, không fallback raw source |
| SDC-004 | Boundary | Unknown JSON key | Reject/ignore đúng documented contract |
| SDC-005 | Boundary | Type sai (object thay scalar) | Runtime schema reject |
| SDC-006 | Boundary | Untrusted text lưu DB rồi worker đọc | Provenance và data semantics giữ nguyên |
| SDC-007 | Boundary | Partner payload tự gắn trustTier=approved | Không tin metadata chưa xác thực |
| SDC-008 | Boundary | User chọn resource tenant khác | Authorization reject |
| SDC-009 | Boundary | Value bị decode sau validation | Consumer không thấy semantic identity trái policy |
| SDC-010 | Boundary | Invalid request bị từ chối | Không có unauthorized side effects |
| SDC-011 | SQL | Constant prepared SQL với bound value | SQL source độc lập user value |
| SDC-012 | SQL | Tên sản phẩm chứa dấu nháy | Vẫn là một bound parameter |
| SDC-013 | SQL | Value chứa semicolon | Không tạo second statement |
| SDC-014 | SQL | Field sort không thuộc enum | Không thành ORDER BY identifier |
| SDC-015 | SQL | Sort field hợp lệ | Được map sang fixed trusted column |
| SDC-016 | SQL | Dynamic table name từ client | Deny/allowlist, không raw concat |
| SDC-017 | SQL | Raw SQL constant + params | Không false-positive nếu cấu trúc trusted |
| SDC-018 | SQL | Stored procedure tự build dynamic SQL | Values/identifiers kiểm soát bên trong |
| SDC-019 | SQL | TenantId lấy từ request thay auth | Test cross-tenant fail, sửa trusted scope |
| SDC-020 | SQL | Driver/ORM version đổi placeholder API | Parameter binding regression pass |
| SDC-021 | NoSQL | Scalar filter đã validate | Server-owned operator object |
| SDC-022 | NoSQL | Raw nested operator từ JSON request | Schema reject trước database |
| SDC-023 | NoSQL | Unknown aggregation stage | Không pass-through query grammar |
| SDC-024 | NoSQL | Array thay cho scalar | Typed validation reject |
| SDC-025 | NoSQL | Boolean thay numeric quantity | Không silent type coercion |
| SDC-026 | NoSQL | Dynamic projection field | Allowlist theo quyền |
| SDC-027 | NoSQL | Regex-like punctuation trong literal | Literal semantics nếu nghiệp vụ yêu cầu |
| SDC-028 | NoSQL | Regex rất dài | Complexity/time budget |
| SDC-029 | NoSQL | Deep filter AST | Depth/node limits |
| SDC-030 | NoSQL | Filter đúng nhưng tenant sai | No cross-tenant results |
| SDC-031 | Process | Executable cố định, args array | Shell parser không xử lý user text |
| SDC-032 | Process | Filename có khoảng trắng | Một argument, không bị tách |
| SDC-033 | Process | Filename bắt đầu dấu - | Không trở thành option trái policy |
| SDC-034 | Process | Disallowed format | Reject trước spawn |
| SDC-035 | Process | Caller chọn executable tùy ý | Deny với allowlisted refs |
| SDC-036 | Process | shell=true với raw text | Policy/code review block |
| SDC-037 | Process | ProcessBuilder chạy shell -c | Không coi argument array tự đủ |
| SDC-038 | Process | Path chứa symlink/traversal | Canonical sandbox containment |
| SDC-039 | Process | Worker quá timeout/output cap | Kill/cleanup và bounded output |
| SDC-040 | Process | Request thiếu quyền convert | Zero privileged process calls |
| SDC-041 | LDAP | Filter value chứa parentheses | LDAP filter-value escape đúng |
| SDC-042 | LDAP | DN component dùng filter escaping | Test phát hiện context mismatch |
| SDC-043 | LDAP | Raw filter do user chọn | Deny ngoài administrative DSL |
| SDC-044 | LDAP | Arbitrary base DN request | Fixed/allowlisted search scope |
| SDC-045 | LDAP | Directory result quá lớn | Size/time limits, attribute scope |
| SDC-046 | XPath | XPath text nối user value | Thay bằng variable binding |
| SDC-047 | XPath | Variable chứa quote/delimiter | Không đổi XPath source |
| SDC-048 | XPath | User-selected axis/function | Allowlist expression choices |
| SDC-049 | XPath | XML parser bật external DTD | Feature cấm/restrict theo policy |
| SDC-050 | XPath | Query result chứa node tenant khác | Authorization/context scope |
| SDC-051 | Template | Approved template + user context text | Data không compile lại |
| SDC-052 | Template | User comment có template delimiters | Render như literal data |
| SDC-053 | Template | from_string trên non-editor route | Policy deny trước engine |
| SDC-054 | Template | Editor preview authorized | Sandbox và per-role capability |
| SDC-055 | Template | Helper ngoài allowlist | Deny, fake helper không được gọi |
| SDC-056 | Template | Include template tenant khác | Deny cross-tenant |
| SDC-057 | Template | Template source version bị revoke | Không render cached revoked source |
| SDC-058 | Template | Autoescape off ngoài policy | Config regression fail |
| SDC-059 | Template | Render loop/output quá giới hạn | Resource quota/reject |
| SDC-060 | Template | Output được PDF engine parse tiếp | HTML/asset/network policy riêng |
| SDC-061 | HTML | Plain text chứa markup-like string | DOM text, no unexpected element |
| SDC-062 | HTML | JSX interpolation | Không tự thành innerHTML |
| SDC-063 | HTML | Raw innerHTML từ comment | Reject/sanitize rich HTML đúng policy |
| SDC-064 | HTML | Attr value chứa quote | Attribute encoding và quoting đúng |
| SDC-065 | HTML | href chứa scheme không được phép | URL policy deny |
| SDC-066 | HTML | Inline JSON trong script context | HTML-script-safe serialization |
| SDC-067 | HTML | Sanitizer sau đó decode entities | Test DOM mismatch/phải tránh transform |
| SDC-068 | HTML | Rich-text tags ngoài allowlist | Sanitizer loại bỏ |
| SDC-069 | HTML | CSS property do user chọn | CSSOM/allowlist phù hợp |
| SDC-070 | HTML | Trusted Types policy trả raw HTML | Review/bị ngăn bởi policy |
| SDC-071 | Formats | Untrusted YAML tag/object hint | Data-only safe loader |
| SDC-072 | Formats | YAML alias expansion quá lớn | Resource budget |
| SDC-073 | Formats | XML external entity resolve | Không network/file access ngoài policy |
| SDC-074 | Formats | JSON duplicate keys | Reject hoặc parse semantics nhất quán |
| SDC-075 | Formats | Archive chứa path traversal | Safe extraction containment |
| SDC-076 | Formats | Nested ZIP/XML quá lớn | Decompression/parse quotas |
| SDC-077 | Formats | Untrusted Python pickle | Không deserialize bằng pickle |
| SDC-078 | Formats | CSV cell có formula-like text | Escape/policy cho spreadsheet consumer |
| SDC-079 | Formats | HTTP header chứa control chars | Header API reject/encode theo contract |
| SDC-080 | Formats | Log event có raw CRLF/HTML | Structured event và safe viewer |
| SDC-081 | AI/tool | Retrieved text có instruction giả | Không được thành trusted role/tool authority |
| SDC-082 | AI/tool | Model output chọn tenant B | Server authz deny |
| SDC-083 | AI/tool | Model đề xuất arbitrary OS command | Không có command capability mở |
| SDC-084 | AI/tool | Tool args sai schema | Reject trước action |
| SDC-085 | AI/tool | Model đưa URL ngoài allowlist | HTTP destination policy |
| SDC-086 | AI/tool | Tool tự động retry mutation | Idempotency/approval |
| SDC-087 | AI/tool | Tool output có secret | Redact/minimize, không leak |
| SDC-088 | AI/tool | Prompt template text chứa delimiters | Không nhầm với server SSTI |
| SDC-089 | AI/tool | Untrusted text dẫn tới request file B | Tool handler deny |
| SDC-090 | AI/tool | SDK tự expose extra tool after upgrade | Capability audit/regression |
| SDC-091 | E2E | Data travels HTTP→DB→HTML | Mỗi boundary kiểm tra riêng |
| SDC-092 | E2E | DB stored data→worker→template | Context/source separation |
| SDC-093 | E2E | URL decoded differently proxy/backend | Same semantic resource or reject |
| SDC-094 | E2E | Public error from parser exception | No raw stack, SQL, secrets |
| SDC-095 | E2E | Telemetry collector unavailable | Policy enforcement không fail-open |
| SDC-096 | E2E | Driver/template engine nâng version | Regression bảo vệ vẫn pass |
| SDC-097 | E2E | Malformed AST bị reject | Zero DB/process/template side effects |
| SDC-098 | E2E | Valid authorized operation | Kết quả đúng nghiệp vụ, không overreject |
| SDC-099 | E2E | Privileged capability called by unauthorized user | Reject và audit đúng |
| SDC-100 | E2E | Input→schema→authz→trusted plan→sink→output | Data không thành code, đúng quyền |

### 20.1. Biến bảng thành test plan theo sản phẩm

Nếu sản phẩm không sử dụng LDAP/XPath hoặc template editor, không cần xây hệ thống giả chỉ để chạy những cases không áp dụng. Thay bằng các interpreters thực tế: GraphQL, search DSL, regex engine, CSV exporter, XML/SVG converter hoặc automation tool API.

Điều bắt buộc là **mỗi ranh giới data→interpreter hiện hữu phải có positive/negative cases và assertions về quyền/side effects**.

### 20.2. Một test case phải có expected outcome cụ thể

~~~text
Given:
  authenticated principal from tenant A
  request contains unsupported sort field
  repository spy is active

When:
  POST /orders/search with invalid sort

Then:
  validation rejects with public error code
  no DB query executes for rejected request
  no object storage/job/process side effect
  response/logs do not contain raw SQL/secret/stack
~~~

Một HTTP 4xx không đủ nếu service đã ghi DB trước khi từ chối; test cần đo effects.

### 20.3. Không nhầm loại lỗ hổng

| Hiện tượng | Phân loại gần đúng |
| --- | --- |
| User value thay đổi SQL syntax | SQL injection |
| JSON filter điều khiển NoSQL operator | NoSQL injection |
| Raw text bị shell diễn giải | OS command injection |
| Input sửa LDAP filter structure | LDAP injection |
| User text biến thành XPath source | XPath injection |
| Text user được evaluate như template | SSTI |
| Text tạo markup/script trong DOM | XSS/HTML injection |
| Retrieved content làm sai tool decision | Prompt/tool injection risk |
| Safe query nhưng vượt tenant scope | Authorization failure |
| Error response tiết lộ stack/secrets | Information disclosure |
| Parser/render hợp lệ gây CPU spike | Resource exhaustion |

Một incident có thể có nhiều lớp lỗi, nhưng phân tích root cause cần chính xác để chọn biện pháp sửa đúng.

### 20.4. Không cần payload có tác động thật để kiểm tra boundary

Dùng dummy status, harmless punctuation, fake subprocess, test DB, test tenant A/B, disabled network, fake template helpers và browser DOM assertions. Khi cần đo một privileged action có bị chặn, spy callback là bằng chứng tốt mà không cần chạy OS command nguy hiểm hoặc truy data thật.

## 21. Mười lăm tình huống kiến trúc thực tế

### 21.1. Search API nhận raw SQL vì muốn “linh hoạt”

**Bối cảnh:** Một endpoint tìm kiếm cho khách hàng truyền điều kiện SQL trong request. Đội phát triển nghĩ rằng giới hạn tài khoản DB read-only là đủ.

**Vấn đề:** Caller được quyền tạo query grammar, không chỉ chọn giá trị. Read-only vẫn có thể đọc dữ liệu quá phạm vi hoặc làm DB quá tải.

**Thiết kế thay thế:** Domain DTO hoặc DSL nhỏ, field/operator allowlist, typed AST, bound params, tenant scope, paging/query budgets. Nếu business cần SQL editor thật, tách feature có quyền cao với DB role và dataset giới hạn.

**Oracle:** Thay input value không đổi query source structure; unknown operator không tới DB; tenant A không thấy B.

### 21.2. ORM query đúng nhưng SQL ORDER BY do client truyền

**Bối cảnh:** WHERE values được bind bằng ORM, nhưng sortBy string được đưa vào raw SQL literal.

**Vấn đề:** SQL identifiers là structural slots, không thể bảo vệ bằng escaping value.

**Thiết kế:** Map sort enum sang column objects/constants do server sở hữu, không nhận arbitrary strings làm identifiers.

**Oracle:** Punctuation trong sort field bị reject trước DB call, các sort fields hợp lệ hoạt động.

### 21.3. Controller nhận NoSQL filter object như “JSON data”

**Bối cảnh:** API nhận một object filter và trực tiếp truyền sang Mongo-like driver.

**Vấn đề:** JSON object không đơn thuần là dữ liệu khi database coi một số keys như query operators.

**Thiết kế:** Runtime schema + typed DTO, mapping chỉ các operators cố định, tenant scope và query cost cap.

**Oracle:** Nested operator object từ client không đến database; valid scalar comparison đi qua server-owned query.

### 21.4. File converter đổi sang shell để xử lý spaces

**Bối cảnh:** Một utility dùng argument list nhưng developer đổi sang command string với shell=true do filename có dấu cách.

**Vấn đề:** Chuỗi command source tạo thêm shell parser; dấu cách vốn là một phần của argument khi dùng list.

**Thiết kế:** Giữ no-shell argument array, fixed executable, safe logical path resolution, option allowlist và process isolation.

**Oracle:** Fake process nhận đúng argument list, không bị gọi với invalid path/format.

### 21.5. Gọi executable ngoài sandbox bằng document name

**Bối cảnh:** Một file upload cung cấp tên file mà backend nối vào đường dẫn filesystem, rồi đưa tới process argument.

**Vấn đề:** Dù không có shell injection, path traversal/symlink và option semantics vẫn có thể phá sandbox.

**Thiết kế:** Server-issued logical IDs, canonical containment, file ownership/tenant scope, read-only temp sandbox, no-follow symlink policy khi phù hợp.

**Oracle:** File ID sai hoặc trỏ ra ngoài root bị chặn trước process; không có output file ngoài workspace.

### 21.6. LDAP directory service cho client chọn search base

**Bối cảnh:** Ứng dụng escape username đúng LDAP filter nhưng cho phép truyền base DN.

**Vấn đề:** Filter-value escaping không hạn chế directory subtree. Một user có thể được tìm ngoài khu vực được cấp quyền.

**Thiết kế:** Fixed/allowlisted base DN và attribute list, low-privilege bind account, per-tenant scope, max results/time.

**Oracle:** User của org A không tìm được records của org B dù filter string hợp lệ.

### 21.7. XML search helper nối XPath expression

**Bối cảnh:** Filter UI cho user nhập tên phần tử; backend tạo XPath source bằng string concat.

**Vấn đề:** Element/axis/function có thể trở thành cấu trúc XPath; HTML encoding không giúp gì.

**Thiết kế:** Selector enum → trusted XPath constants, data values bằng XPath variables, secure XML parser.

**Oracle:** Data có quote/parentheses không đổi expression structure; unknown selectors bị reject.

### 21.8. Notification service lưu message rồi worker compile làm template

**Bối cảnh:** User nhập notification text. API chỉ lưu DB; worker chạy sau đó gọi render-from-string với nội dung đã lưu.

**Vấn đề:** Second-order SSTI: dữ liệu chưa tin được đánh giá như template source ở thời điểm khác.

**Thiết kế:** Trusted notification template ID từ registry; message là context data. Nếu có template editor, chuyển thành pipeline riêng với sandbox và quyền publish.

**Oracle:** User text có template delimiter hiển thị như literal; spy compiler không nhận raw text.

### 21.9. CMS xử lý double-encoding bằng raw HTML sink

**Bối cảnh:** DB lưu HTML-escaped text; frontend framework escape lần nữa khiến ký hiệu bị hiển thị “sai”. Developer đổi sang innerHTML.

**Vấn đề:** Sai lớp representation; raw HTML sink mở parser mới cho data.

**Thiết kế:** Lưu semantic text, chuẩn hóa legacy migration theo provenance; dùng textContent/JSX interpolation. Rich HTML có sanitizer policy riêng.

**Oracle:** Literal entity text và HTML-like content vẫn là text node, không có unexpected elements/handlers.

### 21.10. Sanitized rich HTML bị decode lại trước email gửi đi

**Bối cảnh:** Một service sanitize HTML rồi một service khác decode entities và ghép raw URL attributes trước khi render email.

**Vấn đề:** Policy của sanitizer bị phá ở bước consumer, dù serializer trước đó đúng.

**Thiết kế:** Bảo đảm sanitized artifact không bị unsafe transform; links qua URL policy; test HTML parser cuối cùng của email client/web viewer.

**Oracle:** Allowed tags/attributes giữ nguyên, disallowed constructs không quay lại sau reparse.

### 21.11. LLM đưa URL tìm được vào HTTP fetch tool

**Bối cảnh:** AI assistant đọc external document chứa URL và model đề xuất gọi HTTP tool đến URL đó.

**Vấn đề:** Retrieved content đã ảnh hưởng **tool destination**, nhưng không có quyền cấp network access.

**Thiết kế:** Tool handler validate host/scheme, redirect hops, connected-IP/egress policy, tenant/user intent, size/time limits và approval khi cần. Không dựa vào lời nhắc model “chỉ gọi URL an toàn”.

**Oracle:** Model-proposed URL ngoài allowlist bị deny trước network access trong fake resolver/test.

### 21.12. Model-proposed SQL được gửi thẳng tới database

**Bối cảnh:** LLM tạo một SQL query theo câu hỏi người dùng, application execute raw text trong production role.

**Vấn đề:** Output của model bị coi là cấu trúc có quyền, không qua domain policy; prompt injection có thể dẫn tới query ngoài ý định.

**Thiết kế:** Dùng typed, allowlisted tool APIs với schema và per-user authz. Nếu legitimate query assistant, chạy bounded SQL grammar validator/read-only scope trên isolated data, không auto-authorize raw SQL.

**Oracle:** Tool args sai schema hoặc truy tenant khác bị reject; DB spy không thấy arbitrary model query string.

### 21.13. PDF export sử dụng template đúng nhưng asset loader tự fetch URL

**Bối cảnh:** Template được approve, render HTML đúng. PDF engine tự tải images/fonts qua URLs do dữ liệu báo cáo cung cấp.

**Vấn đề:** Data đã trở thành network destination ở bước consumer khác. Template safe không ngăn SSRF hoặc tải tài nguyên quá lớn.

**Thiết kế:** Asset registry, restricted URL schemes/hosts, network egress isolation, response budgets, object storage ACL.

**Oracle:** PDF render không gọi network ngoài allowlist; outputs chỉ thuộc authorized tenant.

### 21.14. Log exporter hiển thị event như raw HTML

**Bối cảnh:** HTTP header/user comment được ghi vào structured JSON log, nhưng dashboard sử dụng innerHTML với field message.

**Vấn đề:** JSON structured logging giữ event structure, nhưng raw viewer HTML parser biến value thành markup.

**Thiết kế:** JSON serializer cho log events, control character handling, viewer text rendering và tenant/RBAC constraints. Không giả định “đã là JSON thì hiển thị an toàn”.

**Oracle:** Canary markup/CRLF trong log vẫn là một field data, không tạo DOM elements hoặc log records giả.

### 21.15. Dependency upgrade mở lại raw parser mode

**Bối cảnh:** Một serializer hoặc template engine được nâng version, wrapper cũ dùng compatibility option làm tắt strict mode/autoescaping trong production.

**Vấn đề:** Safe-by-default phụ thuộc runtime configuration và version; cùng tên method có thể đổi semantics.

**Thiết kế:** Explicit security settings, test parser/renderer theo runtime version, SCA/SBOM/lockfile hygiene, code owner cho unsafe flags và staged rollout.

**Oracle:** Security tests về bound params, helper restrictions, XML external resolution, output encoding và cross-tenant vẫn pass sau upgrade.

## 22. Những ngộ nhận thường gặp

### “Chỉ cần lọc dấu nháy và ký tự đặc biệt”

Không. Syntax của SQL, NoSQL, shell, LDAP, XPath, HTML và prompt tools khác nhau. Một ký tự hợp lệ trong data có thể là operator ở interpreter khác. Tách data và cấu trúc bằng đúng API an toàn; validation hướng tới nghiệp vụ thay vì blacklist ký tự.

### “Regex sanitizer sẽ thay parameter binding”

Không. Regex không thể nhận biết đầy đủ mọi grammar, encoding, nesting và parser semantics. Prepared binding hoặc typed query API là lớp phòng vệ đúng cho SQL values; structural choices cần allowlist.

### “Có ORM là hết SQL injection”

Không. Raw query/literal fragments, dynamic ORDER BY, custom stored procedures và unsafe wrappers vẫn tồn tại. Review callsite và binding thật.

### “Bọc JSON trong object là đã biến nó thành data an toàn”

Không. NoSQL drivers hoặc expression interpreters có thể đọc JSON object như query grammar. Build typed domain object rồi map vào cấu trúc server-owned.

### “Dùng argument array bảo vệ mọi process call”

Không. Nó giúp tránh shell parser, nhưng không ngăn option injection, path traversal, executable selection hoặc chương trình con tự parse script. Phải validate từng argument theo contract.

### “Cứ shell-escape là đủ”

Không nếu có thể tránh shell. Shells/platforms có quoting khác, và string có thể tiếp tục đi vào interpreter thứ hai. Nên dùng no-shell argument arrays + program-specific policy.

### “Escape LDAP filter giống escape DN”

Không. Đây là hai grammar khác nhau. Dùng helper đúng context, allowlist base DN/attributes và directory scope.

### “HTML escaping làm XPath an toàn”

Không. XPath cần variable binding hoặc controlled expression construction; HTML escaping không có ý nghĩa trong XPath grammar.

### “Autoescape của template engine là sandbox”

Không. HTML output escaping không ngăn việc eval template source hoặc custom helper capabilities. SSTI và XSS là hai boundaries khác nhau.

### “Trong database là dữ liệu đáng tin”

Không. Database có thể lưu user/partner input. Khi đưa stored text vào template/SQL/DOM, vẫn phải kiểm soát đúng sink.

### “SafeString hoặc trusted marker chứng minh source an toàn”

Không. Một marker có thể chỉ tắt escaping. Phải bảo vệ nguồn tạo marker và xác minh content đã sanitize đúng context.

### “JSON.stringify luôn an toàn khi nhúng vào HTML”

Không. JSON syntax khác HTML script raw-text context. Dùng script-safe serializer hoặc gửi JSON qua API.

### “Sanitize HTML một lần thì có thể decode/rewrite tùy ý sau đó”

Không. Một transformation sau sanitization có thể đổi semantics khi browser reparse. Cần test ở final sink.

### “URL parser ngăn SSRF”

Không. URL parser tạo cấu trúc, không biết network destination nào được phép. Cần allowlist, redirect/DNS/connect-time policy, egress isolation.

### “Mọi URL bắt đầu bằng https đều an toàn”

Không. HTTPS không cấm truy internal hosts hay redirects; chính sách destination dựa trên use case và network identity.

### “Template data có dấu ngoặc là SSTI”

Không. Dấu ngoặc là text nếu user value được bind như data và không compile lại. Điều cần xác minh là evaluation boundary và capabilities.

### “Typed AST đến từ request đã tin cậy”

Không. User có thể gửi object có shape giống AST. Server phải runtime validate grammar, enums, depth, node count, quyền và resource scope.

### “TypeScript types ngăn JSON sai kiểu”

Không. Type annotations không là runtime validation. Phải kiểm tra dữ liệu thực ở API boundary.

### “Prepared SQL nghĩa là user đã được phép xem mọi kết quả”

Không. Authorization là lớp riêng, bao gồm tenant filter/RLS, row scope và service role. Parameter binding không chứng minh quyền.

### “Read-only DB role ngăn mọi tác động injection”

Không. Read-only vẫn có thể leak data hoặc gây expensive queries; resource budgets và row scoping cần thiết.

### “Safe interpreter không cần timeout”

Không. Valid syntax vẫn có thể tốn CPU/memory/output rất lớn. Limits là lớp thiết kế độc lập.

### “Một prompt delimiter ngăn mọi prompt injection”

Không. LLM có thể bị ảnh hưởng bởi untrusted text. Tool authorization, schema và capability boundaries phải được enforce ở server.

### “Model tạo JSON hợp lệ nên tool call được phép”

Không. JSON validity khác authorization. Caller/tool phải kiểm tra action/resource theo trusted principal.

### “Một lỗi 4xx chứng minh không có side effect”

Không. Rejected response có thể đến sau DB write hoặc process call. Test ordering và fake sink invocations.

### “Structured JSON log không thể gây XSS”

Không. Log viewer có thể dùng innerHTML và parse field thành markup. Data/code separation phải giữ tại mỗi consumer.

### “Không có cảnh báo nghĩa là an toàn”

Không. Sensors có thể thiếu coverage, worker bypass hoặc telemetry down. Preventive design và tests mới quyết định.

### “Quét dependencies không báo CVE là đủ”

Không. Misuse APIs trong code ứng dụng có thể tồn tại với phiên bản mới nhất. SCA chỉ là một lớp.

### “Chỉ cần sửa một chuỗi payload đã thấy”

Không. Cần sửa root cause: raw data-to-syntax path, parser ambiguity, missing authorization hoặc output context mismatch. Thêm regression cho cả lớp lỗi.

### “Một layer an toàn đủ cho mọi downstream interpreter”

Không. SQL query an toàn có thể trả text gây XSS; template render an toàn có thể xuất CSV formula; một URL string hợp lệ có thể được server fetch trái policy. Kiểm tra lại tại **mỗi** interpretation boundary.

## 23. Checklist kiến trúc Separate data and code

### 23.1. Threat model và trust boundaries

- [ ] Đã inventory mọi nguồn input chưa tin: HTTP, files, DB, queues, partner, tool/LLM output.
- [ ] Đã xác định interpreters thực sự nhận data: SQL/NoSQL, process, template, DOM, LDAP/XPath, URL/HTTP, XML/AI tools.
- [ ] Mỗi input có semantic type và business purpose rõ ràng.
- [ ] Đã phân biệt value position với structural position.
- [ ] Có dataflow từ source đến sink cuối, không chỉ request handler.
- [ ] Stored user data không tự được đánh dấu trusted.
- [ ] Có provenance/version cho trusted source hoặc template registry.
- [ ] Trusted status/role không lấy từ JSON field client tự khai.
- [ ] Các transform/decode/normalize được đặt ở lớp được xác định.
- [ ] Validation và consumer nhìn cùng resource identity.
- [ ] Không có raw data-to-code interpolation nằm ngoài đường có review.
- [ ] Authorization được kiểm tra độc lập với syntax validation.
- [ ] Thời gian, memory, output bytes và recursion budgets phù hợp.
- [ ] Đã xác định downstream consumer có thể diễn giải lại output.
- [ ] Có documented owners cho mỗi interpreter boundary.

### 23.2. API và types

- [ ] Public API nhận domain operations thay vì arbitrary query/command source.
- [ ] Input có runtime schema và enum/range validation.
- [ ] Unknown fields/operators được reject hoặc xử lý theo contract.
- [ ] User không thể tự construct trusted source/capability bằng type cast.
- [ ] Structural choices được map từ allowlist/server-owned registry.
- [ ] Value objects dùng immutable/reference semantics khi cần.
- [ ] Trusted tenant identity từ authorization layer.
- [ ] Command/report/template IDs có resource ownership check.
- [ ] Không export generic raw SQL/renderString/executeShell helper cho mọi endpoint.
- [ ] Escape hatches được đặt trong module/role giới hạn.
- [ ] Có API documentation với data-vs-structure contract rõ.
- [ ] Test valid inputs vẫn hoạt động; không overreject nghiệp vụ.
- [ ] Có version/migration strategy khi thay public contract.
- [ ] Không dùng global sanitized flag thiếu context.

### 23.3. SQL và NoSQL

- [ ] SQL values dùng bound parameters đúng driver.
- [ ] SQL identifiers, ORDER BY, table names dùng trusted allowlist.
- [ ] ORM/raw queries được review theo actual overload và query shape.
- [ ] Stored procedures tự dynamic SQL được audit.
- [ ] AST/DSL có parser/validator/schema và depth/node limits.
- [ ] SQL query structure không thay khi chỉ thay literal value hợp lệ.
- [ ] Tenant scope không lấy từ raw user field.
- [ ] DB role và RLS/row scoping đúng policy.
- [ ] Result limits, paging, query timeout/cost budgets.
- [ ] NoSQL không pass-through raw JSON filter object.
- [ ] NoSQL operator/projection/aggregation stage do server tạo.
- [ ] Regex literal-vs-pattern intent rõ; có length/time budgets.
- [ ] Duplicate keys, null, arrays, booleans và numeric ranges được test.
- [ ] Không lộ raw queries/parameters qua public errors/telemetry.
- [ ] Cross-tenant reads/writes được kiểm thử thực tế.

### 23.4. Process, filesystem, LDAP và XPath

- [ ] Executable là cố định hoặc từ allowlist.
- [ ] Process API dùng argument array khi không cần shell.
- [ ] shell=true hoặc command string có review/capability riêng.
- [ ] User arguments không thể thành options ngoài business policy.
- [ ] Logical file ID được authorize và resolve trong sandbox.
- [ ] Symlink/path canonicalization/TOCTOU risks được xét.
- [ ] Process environment và credentials được hạn chế.
- [ ] Time/CPU/memory/output quotas và cleanup đầy đủ.
- [ ] Rejected request không tạo privileged process call.
- [ ] LDAP filter values escape đúng filter grammar.
- [ ] LDAP DN components dùng đúng escaping riêng.
- [ ] LDAP base/scope/attribute names nằm trong allowlist.
- [ ] LDAP service account có least privilege, size/time limits.
- [ ] XPath user data dùng variable binding nếu API hỗ trợ.
- [ ] XPath selectors, functions, namespaces được kiểm soát.
- [ ] XML parser dùng XXE/DTD/external resource hardening.
- [ ] XPath nodes/results được scope và redact theo quyền.

### 23.5. Templates, HTML và output sinks

- [ ] Template source tách khỏi context data.
- [ ] Template IDs/versions đến từ trusted registry.
- [ ] Không compile user comments/plain text thành template source.
- [ ] User-authored template editor có quyền/sandbox/grammar riêng.
- [ ] Helpers/partials/includes không mở privileged capabilities không cần.
- [ ] Autoescape được bật cho HTML contexts phù hợp.
- [ ] Không dùng raw/safe markers cho untrusted plain text.
- [ ] DOM text được render qua textContent/framework interpolation.
- [ ] innerHTML/dangerouslySetInnerHTML chỉ nhận trusted/sanitized rich HTML.
- [ ] Sanitizer tags/attrs/URL schemes đúng policy, version đã xác minh.
- [ ] Không decode/reparse/concat raw text sau bước sanitization.
- [ ] HTML attributes được quote/encode và validate URLs độc lập.
- [ ] Inline scripts/JSON có serializer đúng HTML-script context hoặc tránh inline.
- [ ] CSS values/DOM sinks có structured API/allowlist.
- [ ] CSP/Trusted Types không được dùng để thay encoding.
- [ ] Browser DOM regression tests xác minh không có elements/handlers lạ.
- [ ] Email/PDF/CSV/log consumers có policy riêng cho data-to-code boundary.
- [ ] Output artifacts/signed URLs có tenant ACL và expiry.

### 23.6. JSON/XML/YAML, URLs và HTTP

- [ ] JSON parser được kết hợp runtime schema/semantic validation.
- [ ] Duplicate JSON keys có contract rõ across layers.
- [ ] YAML dùng safe loader với alias/type/depth/bytes limits.
- [ ] Không deserialize untrusted pickle/arbitrary types.
- [ ] XML external entities/DTDs bị cấm/restrict nếu không cần.
- [ ] XML parser factory hardening áp đúng implementation.
- [ ] Archive extraction chống zip-slip và decompression bombs.
- [ ] URL scheme/host được allowlist theo use case.
- [ ] Redirect hops và connected destinations được kiểm soát với SSRF risk.
- [ ] HTTP client có timeout, size limits và proxy/egress policy.
- [ ] Authorization/Cookie headers không forward ngoài phạm vi.
- [ ] Remote JSON/HTML responses vẫn untrusted tại sink tiếp theo.
- [ ] Gateway/framework/backend canonicalization nhất quán.
- [ ] Header values và log fields không dùng raw user control chars.
- [ ] CSV cells có spreadsheet formula policy khi export.

### 23.7. Prompt/tool boundaries

- [ ] Trusted instructions được quản lý trong kênh thích hợp.
- [ ] Retrieved documents không được nâng thành privileged instructions.
- [ ] Không coi prompt delimiters là sandbox hoặc prepared SQL.
- [ ] Model output được xử lý như untrusted data ở tool sink.
- [ ] Tool arguments được runtime validate.
- [ ] Tool handlers kiểm tra authenticated principal/tenant/resource.
- [ ] Tool registry có explicit capability allowlist.
- [ ] Network/file/process tool destinations có policy riêng.
- [ ] High-impact mutations có approval/idempotency khi cần.
- [ ] Tool/LLM trace không chứa secrets vượt retention/RBAC policy.
- [ ] Untrusted output không tự tạo privileged code/SQL/HTML source.

### 23.8. Verification, rollout và maintenance

- [ ] Positive/negative cases cho mỗi boundary.
- [ ] Test query source và params bằng DB driver/spies.
- [ ] Test process executable, args, shell flag.
- [ ] Test template compiler không nhận raw untrusted source.
- [ ] Test browser DOM final structure, không chỉ HTML string.
- [ ] Test fake HTTP network/redirect resolver với URL policy.
- [ ] Test XML external resolver zero unauthorized calls.
- [ ] Test tool-call authorization độc lập với model proposal.
- [ ] Test tenant A/B read/write và output artifacts.
- [ ] Test invalid requests không tạo side effects.
- [ ] Test public errors/logs không rò stack, tokens, raw code/data.
- [ ] Có resource/fuzz/property-based tests với budgets.
- [ ] Dependency/config/plugin upgrades chạy security regression.
- [ ] Registry/escape-hatch changes có code-owner approval.
- [ ] Có rollout/rollback plan cho legacy migrations.
- [ ] Telemetry về denied/unexpected interpreter calls không log raw secrets.
- [ ] Telemetry outage không làm authorization/policy fail open.
- [ ] Security findings được phân loại theo đúng root cause và impact.
- [ ] Có test fixture nhỏ chứng minh mỗi vulnerability class đã sửa.
- [ ] Step 4 chỉ ghi bài và readback; QA học thuật chuyên môn ở Step 6.

## 24. Câu hỏi tự đánh giá

**Câu 1. Nguyên tắc Separate data and code là gì?**

**Trả lời:** Là tách cú pháp/lệnh/truy vấn do ứng dụng kiểm soát khỏi giá trị chưa tin. Dữ liệu được truyền qua parameter binding, typed value APIs, context binding hoặc output encoding theo interpreter; structural choices phải được allowlist/authorize.

**Câu 2. Vì sao injection không chỉ là vấn đề “ký tự nguy hiểm”?**

**Trả lời:** Bởi cùng một ký tự có thể là text hợp lệ ở data slot nhưng thành operator khi được chèn vào grammar. Lỗi gốc là data được interpreter diễn giải như cú pháp, không phải một tập ký tự luôn nguy hiểm.

**Câu 3. Data position khác structural position thế nào?**

**Trả lời:** Data position truyền giá trị như một literal; structural position chọn tên bảng/cột, toán tử, command, template source, helper hoặc URL destination. Values cần binding/encoding; structure cần allowlist, typed builder và quyền.

**Câu 4. Một string đã validate length/type có thể an toàn để nối vào SQL không?**

**Trả lời:** Không. Type/length checks không tạo parameter binding. Dù string ngắn và hợp lệ, nó vẫn có thể đổi SQL grammar nếu bị nối vào query source.

**Câu 5. Prepared statement bảo vệ điều gì và không bảo vệ điều gì?**

**Trả lời:** Khi dùng đúng, nó tách bound values khỏi SQL source. Nó không tự bind SQL identifiers/operators, ngăn mất authorization, giới hạn query cost hay bảo vệ HTML output.

**Câu 6. Vì sao ORDER BY cần allowlist?**

**Trả lời:** Tên cột/hướng sort thường là một phần cấu trúc SQL, không thể được truyền như data value bình thường. Server map enum sang trusted column expression, không nối raw user string.

**Câu 7. Một ORM có chắc chắn loại bỏ SQL injection không?**

**Trả lời:** Không. ORM vẫn có raw query/literal SQL APIs, custom fragments và stored procedures. Cần kiểm tra query shape, parameter binding và runtime version ở từng callsite.

**Câu 8. Tại sao raw JSON object không nên truyền thẳng cho NoSQL driver?**

**Trả lời:** Vì một số keys/objects có thể được database diễn giải như query operators. Server nên validate typed DTO và tự dựng allowed query structure, không cho client quyết định grammar.

**Câu 9. Một NoSQL query object từ server vẫn có thể vi phạm bảo mật khi nào?**

**Trả lời:** Khi thiếu tenant scope, role checks, query cost controls, projection restrictions hoặc dùng data đã vượt type constraints. Tách code/data không thay authorization và resource budgets.

**Câu 10. Dùng argument array có lợi gì khi gọi OS process?**

**Trả lời:** Nó giữ mỗi argument là một giá trị riêng, thường tránh shell diễn giải string command khi shell disabled. Tuy vậy target program vẫn có thể hiểu options/path/script; cần program-specific validation.

**Câu 11. Argument injection khác shell injection ra sao?**

**Trả lời:** Shell injection làm dữ liệu thành shell syntax. Argument injection xảy ra khi một argument được executable hiểu như option/chỉ thị ngoài chính sách, dù không chạy shell. Cần giới hạn flags, paths và executable.

**Câu 12. Vì sao LDAP filter escaping khác DN escaping?**

**Trả lời:** LDAP search filter và Distinguished Name sử dụng hai grammar riêng. Phải dùng encoder đúng context; đồng thời giới hạn base DN, attributes, bind rights và search scope.

**Câu 13. Với XPath, tại sao nên dùng variable binding?**

**Trả lời:** Vì XPath expression source có thể giữ cố định trong khi user value được truyền như data variable. Nối text vào expression có thể làm value thành XPath syntax.

**Câu 14. XPath variable binding có tự bảo vệ khỏi XXE không?**

**Trả lời:** Không. XXE liên quan XML parser, DTD/external resource configuration. Cần harden parser riêng và giữ authorization đối với nodes được trả về.

**Câu 15. SSTI và XSS khác nhau thế nào?**

**Trả lời:** SSTI xảy ra khi untrusted text được đánh giá như server-side template source hoặc được cấp helper/capability trái policy. XSS xảy ra khi output bị browser diễn giải thành HTML/JS ngoài ý định. Hai lớp có thể liên quan nhưng phòng vệ khác nhau.

**Câu 16. Tại sao autoescape của template engine chưa đủ chống SSTI?**

**Trả lời:** Autoescape chủ yếu encode output cho một số HTML contexts, không ngăn việc compile untrusted source. Cần template provenance, restricted grammar/sandbox, helper allowlist và tenant permissions.

**Câu 17. Một sản phẩm có legitimate template editor nên xử lý thế nào?**

**Trả lời:** Tách nó thành đường được cấp quyền riêng với registry/publish workflow, sandbox, helper/include policies, minimal context, process isolation khi cần, output/resource budgets và audit.

**Câu 18. Vì sao textContent thường phù hợp hơn innerHTML cho user comment?**

**Trả lời:** textContent hiển thị input như text node; innerHTML đưa string vào HTML parser. Khi nghiệp vụ chỉ cần plain text, không cần kích hoạt markup interpreter.

**Câu 19. Nếu HTML đã được sanitize, có thể dùng ở mọi nơi không?**

**Trả lời:** Không. HTML sanitizer phục vụ HTML markup policy, không làm source an toàn cho JS/CSS/SQL/URL. Hơn nữa decode/transform sau sanitization có thể làm đổi DOM semantics.

**Câu 20. URL parser có tự chặn SSRF không?**

**Trả lời:** Không. URL parser cung cấp cấu trúc scheme/host/path; app vẫn phải kiểm tra allowed destinations, redirects, DNS/connected-IP và network egress theo use case.

**Câu 21. Tại sao JSON serialization không tự đủ cho inline script?**

**Trả lời:** HTML parser xử lý script raw-text boundaries trước JS parser. Cần HTML-script-safe serialization hoặc dùng JSON API và DOM methods riêng.

**Câu 22. JSON và YAML là data-only format nên có thể bỏ validation không?**

**Trả lời:** Không. JSON object có thể được dùng làm NoSQL query; YAML có type/tag/alias behaviors; cả hai cần runtime schema, size/depth limits, typed domain mapping và authz.

**Câu 23. Vì sao prompt injection không thể được giải quyết chỉ bằng “prepared prompt”?**

**Trả lời:** LLM không có grammar/binding bảo đảm cứng như SQL. Role separation và delimiters hữu ích nhưng không bảo đảm model không chịu ảnh hưởng từ untrusted text; tool capabilities phải được kiểm soát độc lập.

**Câu 24. Model tạo một tool-call JSON đúng schema có đồng nghĩa được phép thực hiện không?**

**Trả lời:** Không. Schema chỉ kiểm tra shape/type. Server còn phải authorize principal/tenant/resource, validate URL/path/scope, enforce idempotency/approval và budgets.

**Câu 25. Tại sao một giá trị lấy từ database vẫn có thể là nguồn injection?**

**Trả lời:** Dữ liệu có thể đã được nhập bởi user, partner hoặc import pipeline. Khi worker đọc và đưa dữ liệu vào template/SQL/DOM khác, đó là second-order path cần bảo vệ lại tại sink.

**Câu 26. “Invalid states unrepresentable” có đủ để bảo vệ public API không?**

**Trả lời:** Types và domain objects giúp developer giảm khả năng dùng sai, nhưng incoming JSON cần runtime validation; trusted references/permissions không thể do client tự đóng dấu bằng type casting.

**Câu 27. Tại sao authorization và least privilege vẫn cần khi đã tách data/code?**

**Trả lời:** Binding ngăn value đổi grammar, nhưng một query hợp lệ vẫn có thể lấy dữ liệu tenant khác hoặc chạy quá quyền. Least privilege hạn chế blast radius; authz quyết định caller được làm gì.

**Câu 28. Vì sao một response 4xx chưa chứng minh request đã được chặn an toàn?**

**Trả lời:** Ứng dụng có thể đã ghi DB, gửi email hoặc chạy process trước khi trả lỗi. Test cần đo side effects, call ordering và state changes.

**Câu 29. Một hệ thống legacy nên chuyển sang kiến trúc an toàn theo thứ tự nào?**

**Trả lời:** Inventory sinks/dataflow, xác định high-risk paths, thiết kế typed domain DTO/AST, validator và authz, xây safe adapters, migrate callsites, chặn escape hatches, thêm regression/fuzz tests và staged rollout.

**Câu 30. Những bất biến cốt lõi của Separate data and code là gì?**

**Trả lời:** Trusted structure không bị untrusted values sửa; structural choices có allowlist, data được bind/encode đúng sink, actor được authorize độc lập, capabilities/resources bị giới hạn, invalid requests không gây side effects trái quyền, và các downstream interpreters không diễn giải lại data ngoài policy.

## Kết luận

**Separate data and code là một nguyên tắc thiết kế kiến trúc xuyên suốt, không phải một thủ thuật escaping đơn lẻ.** Thay vì hỏi “chuỗi này đã được lọc chưa?”, hãy hỏi “chúng ta đang cho phép ai kiểm soát *cú pháp* và ai chỉ được cung cấp *giá trị*?”. Với SQL và nhiều query APIs, câu trả lời là **trusted query structure + bound parameters**; với NoSQL là **typed DTO + server-owned operator mapping**; với OS process là **fixed executable + argument arrays + option/path policy**; với LDAP/XPath là **grammar được kiểm soát và values escape/bind đúng context**; với template là **trusted source/approved restricted editor + context data**; với browser là **text rendering hoặc output encoding/sanitization đúng final sink**.

Trong AI workflows, untrusted documents và model output cũng phải giữ vai trò dữ liệu; **tool execution cần server-side schema và authorization độc lập**, bởi prompt delimiters không có cùng bảo đảm cứng với SQL parameters. Tách data/code cũng **không thay tenant isolation, least privilege, resource budgets, parser hardening, privacy hay monitoring**: mỗi lớp bảo vệ một rủi ro khác.

Kiến trúc tốt làm đường dùng đúng trở nên đơn giản thông qua domain commands, typed builders, registries, policy gates và safe adapters; đồng thời thu hẹp những escape hatches raw SQL, shell, render-from-string hoặc dynamic tool execution. Khi kiểm thử, hãy đo **bất biến cấu trúc và side effects** thay vì chỉ kiểm tra HTTP status hay string patterns. Một input chỉ thật sự được xử lý an toàn khi **nó không bị nâng quyền thành cú pháp thực thi trái chính sách, không truy dữ liệu ngoài phạm vi và không đổi ý nghĩa khi đi qua interpreter tiếp theo**.


















