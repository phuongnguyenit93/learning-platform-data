# Avoid interpreter at boundary

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích nguyên tắc kiến trúc **Avoid interpreter at boundary**: không đưa nội dung từ một vùng tin cậy thấp trực tiếp vào bộ thực thi/ngữ pháp có quyền cao; khi phải phân tích input, dùng parser có giới hạn để tạo **dữ liệu có kiểu** trước khi chuyển đến hệ thống nội bộ.
- Phân biệt **parser dùng để đọc dữ liệu** với **interpreter thực thi ngữ nghĩa có side effects**; hiểu rằng một API vẫn phải parse JSON/URL, nhưng không vì thế được `eval` hay tự biên dịch câu lệnh từ dữ liệu của người gọi.
- Thiết kế các đường xử lý **source → transport parser → schema validation → canonical domain values → authorization → typed operation → sink** với ranh giới trust và chủ sở hữu quyền được xác định rõ.
- Xử lý SQL/NoSQL, OS command, LDAP, XPath, template, HTML/DOM/XSS, headers/CSV, file paths, JSON/deserialization, GraphQL và prompt injection/tool-use bằng các API dữ liệu có cấu trúc thay vì string concatenation.
- Áp dụng **fixed operation registry, allowlisted structure, parameter binding, capability-oriented interfaces, contextual output serialization, data-only rendering** để giảm chỗ có thể xuất hiện injection.
- Biết khi nào **không thể loại bỏ interpreter**, chẳng hạn trình render PDF, công cụ tìm kiếm, expression DSL, user-authored template; lúc đó phải giảm ngữ pháp, tách danh tính thực thi, kiểm quyền và cô lập tài nguyên.
- Review các sai lầm như “đã escape thì an toàn mọi ngữ cảnh”, double decoding, `SELECT *`, raw query, shell arguments bị hiểu như flags, untrusted filter objects hoặc model output tự chọn tool.
- Xây test chứng minh dữ liệu không thể thay đổi cấu trúc truy vấn/lệnh, không vượt tenant/owner scope, không sinh DOM/side effects ngoài ý định và không lộ thông tin khi lỗi.
- Triển khai lộ trình chuyển kiến trúc từ raw strings sang typed boundaries mà không làm hỏng chức năng hợp lệ hoặc coi việc chặn mọi ký tự đặc biệt là biện pháp an toàn.

Bài thuộc chương **Architecture** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module tập trung lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi, gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. `SPECIAL_NOTE` được cung cấp rỗng; bài không đặt thêm yêu cầu đặc biệt ngoài đề tài.

## 1. Nguyên tắc trung tâm: giữ dữ liệu là dữ liệu

Một request có thể mang tên:

~~~text
O'Reilly & Partners
~~~

Giá trị này có dấu nháy, dấu `&`, chữ có dấu hoặc thậm chí các ký hiệu trông giống template. Chúng không tự là tấn công. Rủi ro xuất hiện khi ứng dụng dùng **chuỗi đó như một phần của mã nguồn do interpreter phân tích**.

Ví dụ không an toàn:

~~~js
// User text bị ghép thành SQL source.
const sql = "SELECT id FROM customers WHERE name = '" + name + "'";
const {rows} = await db.query(sql);
~~~

Kiến trúc tốt hơn:

~~~js
const {rows} = await db.query(
  "SELECT id FROM customers WHERE name = $1",
  [name]
);
~~~

Trong ví dụ PostgreSQL qua Node.js `pg`, template truy vấn cố định; dữ liệu đi qua **parameter binding**, không quyết định các dấu nháy, toán tử, identifier hoặc SQL keywords.

Đó là tinh thần của **Avoid interpreter at boundary**: không để một chuỗi vừa là **giá trị** vừa có quyền thay đổi **ngôn ngữ điều khiển**. Kiểm soát này phải đặt ở API boundary của từng interpreter, không chỉ tại HTTP ingress.

## 2. “Không có interpreter” không có nghĩa “không parse đầu vào”

Một API phải đọc JSON, parse UUID, URL, số, ngày giờ và đôi khi biểu thức lọc có giới hạn. Chúng là các **parser/decoder dữ liệu**; tránh interpreter ở boundary có nghĩa là:

- Không đưa raw text từ vùng chưa tin cậy vào `eval`, shell, dynamic SQL, template compiler hoặc arbitrary expression engine.
- Nếu cho phép một ngôn ngữ đầu vào như filter DSL, **định nghĩa grammar hạn chế**, validate AST/types và chỉ dịch sang các operations đã được phép.
- Không cấp cho untrusted input quyền gọi helpers, truy cập files, network, credentials hoặc functions ngoài contract.
- Không cho dữ liệu có quyền thấp tự chọn interpreter, executable, code module, template source hoặc policy.
- Không diễn giải lại dữ liệu sau một lần parse/serialize bằng một engine mới nếu chưa áp đúng ranh giới.

**Parsed** không đồng nghĩa **trusted**. Một JSON body đã parse thành object vẫn có thể chứa tên field, toán tử hoặc action không được phép.

## 3. Phân biệt năm lớp ranh giới

| Ranh giới | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| Transport | Chuỗi bytes có hợp lệ về giao thức? | JSON syntax, content type, body size |
| Schema/domain | Dữ liệu có đúng kiểu/range/enum? | `sort=NEWEST`, `limit=20` |
| Authorization | Principal được thao tác resource này? | Tenant/owner/ACL, action |
| Interpreter/sink | Value có thành cú pháp/hành động? | SQL placeholders, DOM text nodes |
| Capability/runtime | Nếu parser/sink lỗi, quyền tác động đến đâu? | DB grants, OS UID, tool scopes |

Một trường được validate là `string` chưa chắc có thể dùng làm **SQL column name** hoặc **template name**. Một câu SQL đã parameterized vẫn có thể **BOLA/IDOR** nếu không có tenant scope. Một renderer dùng template tin cậy vẫn có thể gây XSS nếu output bị đưa vào ngữ cảnh HTML/JavaScript sai cách.

**An toàn được chứng minh theo từng boundary**, không bằng một nhãn “input sanitized”.

## 4. Sơ đồ kiến trúc khuyến nghị

~~~mermaid
flowchart TD
  U["Untrusted caller / message / document"] --> TP["Transport parser + size limits"]
  TP --> SV["Public schema validation"]
  SV --> DV["Typed domain values"]
  DV --> AZ["Authentication + resource authorization"]
  AZ --> OP["Fixed operation / capability interface"]
  OP --> QB["Structured query / safe command / data-only renderer"]
  QB --> S["Interpreter or external sink"]
  S --> O["Typed result"]
  O --> SR["Contextual serializer / public error mapping"]
  SR --> C["Client / downstream consumer"]
  AZ --> AU["Audit: approved operation"]
  S --> OT["Restricted telemetry"]
  U -. "Không tới code/query/template source" .-> S
~~~

**Tại mỗi mũi tên**, reviewer cần hỏi: đối tượng nào do người gọi kiểm soát, interpreter nào sẽ đọc nó, và phần nào của ngữ pháp/khả năng được cố định bởi code? Một kiến trúc có nhiều dịch vụ phải vẽ lại sơ đồ khi message đi qua **queue, cache, database hoặc tool response**, bởi trust boundary không biến mất sau khi dữ liệu được lưu.

## 5. Mô hình nguy cơ: dữ liệu → cú pháp → quyền

Injection thường có ba yếu tố kết hợp:

1. **Nguồn:** một giá trị từ request, database, file, log, upstream API hoặc LLM/retrieved text không có quyền quyết định lệnh.
2. **Đường chuyển ngữ pháp:** string concatenation, dynamic parser, unsafe object spread, render source, command interpolation hoặc double decode.
3. **Sink/interpreter:** SQL, NoSQL, OS shell, template engine, browser parser, LDAP/XPath hay tool executor có thể thực hiện một action.

Tác động phụ thuộc **quyền thực thi**: DB role, service account, browser session, worker identity, file access, network egress và công cụ được cấp.

Một câu hỏi kiến trúc hữu ích:

> Nếu mọi ký tự của trường đầu vào được chọn tùy ý nhưng vẫn nằm trong business schema, code nào bảo đảm chúng **không thể đổi loại operation và target resource**?

Và câu hỏi thứ hai:

> Nếu một điểm kiểm soát thất bại, interpreter có quyền gì và có thể tác động tối đa đến dữ liệu nào?

Hãy **sửa data/syntax separation tại sink** trước, sau đó giảm blast radius bằng least privilege và isolation.

## 6. Anti-pattern: nhận raw query hoặc lệnh “linh hoạt”

Một API nhận:

~~~json
{
  "query": "SELECT id, total FROM orders WHERE ..."
}
~~~

Nếu backend truyền `query` vào database, ứng dụng đã trao **quyền viết query source** cho caller. Chặn vài từ khóa hoặc yêu cầu “chỉ SELECT” bằng regex không tạo thành contract an toàn; cú pháp SQL có quá nhiều cấu trúc, functions, dialect và side effects.

Hướng tốt hơn là định nghĩa một operation:

~~~json
{
  "operation": "LIST_ORDERS",
  "filters": {
    "status": "PAID"
  },
  "sort": "NEWEST",
  "limit": 20
}
~~~

Server chuyển sang một **query shape cố định** hoặc AST được kiểm soát. Caller chỉ chọn **tham số và enum đã cho phép**, không định nghĩa SQL. Khi cần tính năng báo cáo tự do, tách một **query service chuyên dụng** với read-only identity, view/field allowlist, row scopes, query budgets và kiểm duyệt grammar, thay vì mở DB connection thông thường cho người dùng.

## 7. Thiết kế boundary bằng DTO và domain types

Một endpoint nên chuyển raw JSON sang kiểu công khai, sau đó thành domain object có kiểm soát:

~~~ts
type SortCode = "NEWEST" | "TOTAL_ASC" | "TOTAL_DESC";

type ListOrdersRequest = {
  status?: "DRAFT" | "PAID";
  sort: SortCode;
  limit: number;
};

type Principal = {
  userId: string;
  tenantId: string;
  roles: ReadonlyArray<string>;
};
~~~

Các type này thể hiện **ý định** nhưng TypeScript chỉ kiểm tại compile time. Runtime cần validator cho JSON có thể chứa unknown fields, objects/arrays, `null`, số không hữu hạn hoặc giá trị ngoài enum.

Không tự tạo domain type bằng:

~~~ts
// Không nên tin object shape từ mạng qua type assertion.
const data = req.body as ListOrdersRequest;
~~~

Thay bằng parser/schema validator runtime (Zod, JSON Schema/Ajv, class validator hoặc tương đương được duyệt), validate unknown keys theo contract, rồi tạo **DTO mới** từ các fields cho phép. Nếu user có thể chọn trường/column, hãy map enum sang cấu trúc code-owned, không copy raw string xuống query.

## 8. Chuẩn hóa chỉ một lần và đúng tầng

Một dữ liệu có thể trải qua URL decoding, JSON unescaping, Unicode normalization, whitespace trimming và domain canonicalization.

Sai lầm phổ biến:

~~~text
Gateway validate encoded path
   ↓
Application decode thêm lần nữa
   ↓
Path/file/query sink thấy ký tự khác gateway đã kiểm
~~~

Kiến trúc cần quy định rõ:

- Transport nào decode URL/JSON và **số lần**?
- App kiểm validation trên biểu diễn cuối cùng dùng cho domain operation chưa?
- Có Unicode NFC/NFD/case-folding theo ngữ nghĩa thực của use case không?
- Sau khi validate có thành phần nào tiếp tục decode/interpret làm đổi nghĩa không?
- Values được canonicalize thành domain type trước khi tạo identifier, file key hoặc URL path chưa?
- Nếu phát hiện encoded delimiters không hợp lệ, xử lý nhất quán chứ không decode lặp vô hạn.

Không có **một lệnh sanitize tổng quát** cho mọi grammar. Đừng cố “làm sạch” quotes khỏi tên riêng để tránh SQLi; thay vào đó bind values và validate các ràng buộc nghiệp vụ thật.

## 9. Query construction: giá trị là parameter, cấu trúc là code

Với PostgreSQL, một repository có thể nhận domain values:

~~~ts
const SORT_SQL = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  TOTAL_ASC: "total_cents ASC, id ASC",
  TOTAL_DESC: "total_cents DESC, id DESC"
} as const);

async function listOwnOrders(
  db: Db,
  principal: Principal,
  input: ListOrdersRequest
) {
  const fragment = SORT_SQL[input.sort];
  if (!fragment || !Number.isSafeInteger(input.limit) ||
      input.limit < 1 || input.limit > 100) {
    throw new Error("Invalid list request");
  }

  const result = await db.query(
    `SELECT id, status, total_cents
       FROM orders
      WHERE tenant_id = $1
        AND owner_id = $2
        AND ($3::text IS NULL OR status = $3)
      ORDER BY ${fragment}
      LIMIT $4`,
    [
      principal.tenantId,
      principal.userId,
      input.status ?? null,
      input.limit
    ]
  );
  return result.rows;
}
~~~

`Db` là interface dự án định nghĩa. SQL structure được build từ **fragment literal thuộc code**, không từ raw sort string; values được bind. Cần test phép lọc `NULL`, query plan/index và schema thật. `principal` phải đến từ authentication đã xác minh.

**Không thể parameterize identifier hoặc toàn bộ `ORDER BY` expression** như một value trong mọi SQL dialect. Hãy chọn chúng từ **server-owned allowlist**, không cố nhét tên column vào `$1` rồi kết luận an toàn.

## 10. Stored procedure không loại bỏ interpreter nếu bên trong tự ghép SQL

Có thể xuất hiện:

~~~text
HTTP JSON → stored procedure arguments → dynamic SQL string → database engine
~~~

Dù caller dùng `CALL proc($1)`, procedure vẫn có thể nối argument vào SQL source. Cần kiểm source của procedure và execute privileges.

Kiến trúc tốt:

- Dùng fixed stored procedure cho business operation cụ thể.
- Parameters là bound values hoặc function arguments được type-check.
- Nếu dynamic identifier thật sự cần, chọn từ enum/whitelist trong procedure và dùng cơ chế identifier quoting phù hợp dialect.
- Không cấp `EXECUTE` rộng cho procedures có đặc quyền vượt nhu cầu.
- Kiểm `SECURITY DEFINER`/owner/`search_path` và tenant scoping.
- Transaction, cancellation, timeouts và error mapping không phản chiếu SQL/params.
- Regression tests với input đặc biệt và DB role thực.

**Một lớp gọi procedure có vẻ safe chưa chắc an toàn nếu interpreter nằm sau ranh giới thứ hai.**

## 11. Quyền theo resource phải gắn vào operation, không tin raw IDs

Một câu SQL parameterized:

~~~sql
SELECT id, total_cents FROM orders WHERE id = $1;
~~~

không có SQL injection trong value context, nhưng có thể trả order của tenant khác. Nếu mỗi user chỉ được xem order của mình, query cần:

~~~sql
SELECT id, total_cents
FROM orders
WHERE id = $1 AND tenant_id = $2 AND owner_id = $3;
~~~

`$2` và `$3` lấy từ **trusted principal context**. Khi service account có quyền DB rộng, backend **không được trao toàn bộ quyền đó** cho client chỉ vì đã validate ID.

Kiểm thêm:

- `INSERT` không tin `ownerId`/`tenantId` do client tự khai.
- `UPDATE`/`DELETE` phải có `WHERE` scope và business state preconditions.
- Bulk operations không bỏ scope với mixed authorized/unauthorized IDs.
- Nested relations, pagination, aggregate/count/export và cache có cùng isolation.
- PostgreSQL RLS có thể bổ sung nhưng phải test bằng đúng runtime role và context.
- Response errors không tiết lộ ID/owner/tenant ngoài quyền.

Kiến trúc an toàn cần kết hợp **data/syntax separation** với **resource authorization**.

## 12. NoSQL: object có cấu trúc chưa chắc là data-only

Một route:

~~~js
// KHÔNG AN TOÀN khi raw object chứa operators hoặc fields tùy ý.
const filter = req.body.filter;
return collection.find(filter).toArray();
~~~

Đây là một cách đưa JSON data trở thành **query DSL source**, dù không có string concatenation.

Thay bằng:

~~~js
function buildFilter(principal, input) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input)) {
    throw new Error("Invalid search");
  }

  const statusAllowlist = new Set(["DRAFT", "PAID"]);
  const filter = {
    tenantId: principal.tenantId,
    ownerId: principal.userId
  };

  if (input.status !== undefined) {
    if (typeof input.status !== "string" ||
        !statusAllowlist.has(input.status)) {
      throw new Error("Invalid status");
    }
    filter.status = input.status;
  }

  return filter;
}
~~~

MongoDB/search operators, aggregation stages và query-script features nên được quyết định bằng **structured builder nội bộ**. `input` đã parse thành JSON object không có nghĩa toàn bộ keys/operators là đáng tin. Test theo driver/engine thực, không chỉ mock object.

## 13. OS command: không giao nguyên command string cho shell

Một endpoint chuyển đổi ảnh có thể cần một executable ngoài. Ranh giới nguy hiểm là:

~~~text
Untrusted filename/option
  → string interpolation
  → shell parser
  → child process dưới quyền service
~~~

Sai:

~~~js
const {exec} = require("node:child_process");

// Không nên ghép chuỗi lệnh từ dữ liệu người dùng.
exec("image-tool --input " + filename, callback);
~~~

Một hướng giảm rủi ro là **không dùng shell interpreter**:

~~~js
const {execFile} = require("node:child_process");
const {promisify} = require("node:util");
const run = promisify(execFile);

async function inspectUploadedFile(serverOwnedFilePath) {
  const {stdout} = await run(
    "/usr/bin/file",
    ["--", serverOwnedFilePath],
    {
      shell: false,
      timeout: 2500,
      maxBuffer: 256 * 1024,
      env: {PATH: "/usr/bin:/bin", LANG: "C.UTF-8"}
    }
  );
  return stdout;
}
~~~

Ví dụ dành cho Linux, và `--` chỉ hữu ích khi **executable thực sự hỗ trợ** end-of-options marker. Không copy nguyên sang công cụ khác mà không kiểm option parser. `serverOwnedFilePath` phải được lấy từ **private storage lookup theo opaque ID và authorization**, không phải raw path từ request.

Khi có library trực tiếp phù hợp thay vì CLI, ưu tiên library để tránh một interpreter mới. Nếu vẫn phải gọi external program, tách **executable cố định, arguments có kiểu, quyền OS tối thiểu, timeouts, output limits và egress policy**.

## 14. Argument injection là khác shell injection

`execFile(..., ["someInput"])` tránh shell split nhưng không bảo đảm `someInput` được **chương trình đích** hiểu như operand.

Nếu người dùng được quyền chọn một chuỗi bắt đầu bằng `-`, program có thể xem đó là option. Tương tự một công cụ nhận DSL trong một flag như `--expression` có thể phân tích nội dung như cú pháp.

Kiến trúc tốt hơn:

~~~ts
const MODES = {
  METADATA: ["--metadata-only"],
  SUMMARY: ["--summary"]
} as const;

type Mode = keyof typeof MODES;

function buildArgs(mode: Mode, ownedPath: string): string[] {
  const fixed = MODES[mode];
  if (!fixed) throw new Error("Unknown mode");
  return [...fixed, "--", ownedPath];
}
~~~

**Không** cho client truyền `options: ["--arbitrary-flag"]` rồi đưa thẳng xuống program. Với executable không có end-of-options marker, dùng API phù hợp, một cách biểu diễn path/operand được công cụ hỗ trợ hoặc từ chối use case nguy hiểm theo contract. Test với filename hợp lệ có dấu `-`, dấu cách, Unicode và ký tự đặc biệt; mục tiêu là **giữ hành vi được phép**, không chặn tùy tiện mọi tên khác thường.

## 15. File paths: từ display name đến server-owned storage ID

Path cũng có grammar: separators, dot segments, symlinks, Windows drive names, archive entry names và percent decoding. Không nên lấy:

~~~json
{"filePath":"../other-tenant/report.pdf"}
~~~

rồi ghép vào filesystem root. Thay vì để caller chỉ định một đường dẫn có quyền đọc/ghi, API chỉ nhận **ID logic**:

~~~text
Client:
  fileId = "f_7c83"

Service:
  authenticate caller
  authorize fileId in tenant/resource scope
  map fileId → private storage key from trusted DB
  use safe file API/handle
  stream data with content-type/header policy
~~~

Test:

- File ID thuộc principal/tenant khác bị từ chối.
- Filename hiển thị với dấu nháy, slash hoặc Unicode không đổi storage path.
- Không follow symlink ra khỏi storage root nếu threat model cấm.
- Archive extraction không sử dụng raw ZIP member path làm destination.
- File creation dùng exclusive mode/unique generated name, không ghi đè do collision.
- Error response/log không lộ absolute paths hoặc secrets.
- External file converter không được đọc files ngoài vùng được cấp.

**Prefix string checks không thay canonicalization/open-handle safety.** Tránh TOCTOU bằng API/permissions phù hợp, không chỉ `resolve()` rồi open theo path có thể đổi trong khoảng thời gian giữa hai bước.

## 16. Template rendering: nguồn mẫu và dữ liệu phải tách nhau

Mẫu email đáng tin:

~~~html
<p>Xin chào {{ display_name }}</p>
~~~

Dữ liệu đến từ user:

~~~text
Bạn mới {{ 7 * 7 }}
~~~

Với Jinja2:

~~~python
from jinja2 import Environment, select_autoescape

env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)

trusted = env.from_string("<p>Xin chào {{ name }}</p>")
result = trusted.render(name="Bạn mới {{ 7 * 7 }}")
assert "{{ 7 * 7 }}" in result
~~~

Ở ví dụ này, `from_string()` chỉ nhận **hằng nguồn do code viết**; nếu chuyển giá trị user vào `from_string(userText)`, kiến trúc đã đưa dữ liệu vào template interpreter.

Nên dùng registry/file loader do server kiểm soát, chỉ cho phép `templateCode` đã xác minh quyền. Chọn partial/include/layout bằng ID allowlist, không raw path. Context chỉ chứa DTO cần thiết, tránh đưa `db`, `request`, `process`, `secrets` hay object có methods rộng vào template.

Một renderer **có thể escape HTML nhưng vẫn SSTI** nếu người dùng điều khiển template source. Cần tách hai vấn đề.

## 17. Output HTML, JavaScript và DOM: không có một encoder chung

Ngay cả khi template source trusted, output sink vẫn có grammar:

| Sink | Hướng an toàn | Điều không được đánh đồng |
| --- | --- | --- |
| HTML text | Autoescape/text nodes | Không tự an toàn cho inline JS |
| Quoted attribute | Attribute serializer của framework | Không thay URL policy |
| URL-bearing attribute | Parse/allowlist schemes/origins + HTML attribute serialization | URL encoding ≠ HTML encoding |
| Inline JavaScript | Tránh nhúng; framework JSON bootstrap API an toàn | HTML escape không là JS string escaping |
| CSS | Typed/style APIs, allowed values | CSS source không phải text node |
| DOM rendering | `textContent`, safe component interpolation | `innerHTML` khác `textContent` |
| Rich HTML | Sanitizer theo tags/attrs/schemes, đúng thứ tự | Sanitizer không ngăn SSTI trong server engine |

Ví dụ DOM:

~~~js
const item = document.createElement("span");
item.textContent = untrustedDescription;
container.appendChild(item);
~~~

Tránh:

~~~js
// Không nên biến text thành HTML source.
container.innerHTML =
  "<span>" + untrustedDescription + "</span>";
~~~

Content Security Policy và Trusted Types là **defense in depth** cho một số sink/browser, không thay output handling đúng context, data-only rendering hoặc authorization.

## 18. URL: parse theo policy thay vì ghép hoặc kiểm bằng regex sơ sài

Một URL có thể chứa scheme, authority, username/password, host, port, path, query và fragment. Nguy cơ tùy use case: open redirect, script scheme, SSRF, credential forwarding hoặc sai URL encoding.

Ví dụ chỉ cho phép download asset từ origin do code quy định:

~~~js
function approvedAssetUrl(rawUrl) {
  const url = new URL(rawUrl);
  if (
    url.protocol !== "https:" ||
    url.origin !== "https://assets.example.test" ||
    url.username ||
    url.password
  ) {
    throw new Error("Unapproved asset URL");
  }
  return url.toString();
}
~~~

**Ví dụ này chỉ kiểm URL structure.** Nếu server thực sự fetch tài nguyên, còn phải áp HTTP client/egress policy, kiểm redirects **mỗi hop**, DNS/resolved IP restrictions theo threat model, giới hạn ports, timeouts, content types và response size. Một origin allowlist không tự chống mọi SSRF nếu network layer có cấu hình khác hoặc host có redirect.

Khi đưa URL đã duyệt vào HTML, vẫn cần **quoted HTML attribute serialization**. Khi xây query parameters, dùng `URLSearchParams`, không nối raw `&`/`=` làm cú pháp.

## 19. HTTP headers, CRLF và structured header builders

Headers có cú pháp riêng, như `Content-Disposition`, `Location`, `Set-Cookie`. Không nên:

~~~js
// Không an toàn nếu filename/redirect target đi thẳng thành header syntax.
res.setHeader(
  "Content-Disposition",
  "attachment; filename=" + clientFilename
);
~~~

Kiến trúc tốt hơn:

- Tách `originalDisplayName` khỏi server-generated stored name.
- Dùng helper/framework hỗ trợ **Content-Disposition encoding** theo chuẩn, quoted filenames và `filename*` khi phù hợp.
- Validate header value length/format ở endpoint, không dùng raw CR/LF.
- Dùng cookie API thay nối string `Set-Cookie`; đặt `Secure`, `HttpOnly`, `SameSite` theo policy.
- `Location` được lấy từ trusted URL builder, redirect target phải qua allowlist.
- Không tự echo raw request headers vào response hoặc logs.
- Test Unicode, quotes, separators và header injection-looking text với **giá trị giả**.

Một HTTP library có thể chặn newline trong header, nhưng **điều đó không thay authorization hay URL policy**. Không dựa vào thư viện ném lỗi như chiến lược chính để xử lý business input.

## 20. CSV/spreadsheets: API writer thay cho nối text tùy tiện

CSV là một định dạng có parser riêng; thêm một lớp khi file mở trong spreadsheet, nơi công thức có thể được diễn giải.

Không nên:

~~~js
const csvLine = [name, email, comment].join(",") + "\n";
~~~

Dấu phẩy, dấu nháy và newline có thể làm vỡ cấu trúc CSV. Dùng CSV library/writer có quoting chuẩn. Nếu mục tiêu là **đọc trong spreadsheet**, cần thêm policy: fields do user nhập phải được giữ như **text**, không thành công thức, kể cả khi bắt đầu bằng ký tự có ý nghĩa với spreadsheet engine. Cách xử lý phụ thuộc CSV importer/Excel/Sheets và định dạng; nếu yêu cầu bảo toàn kiểu text mạnh, cân nhắc tạo XLSX với cell type xác định và test ứng dụng đích.

Không áp chung một tiền tố escape tùy tiện nếu nó thay đổi dữ liệu nghiệp vụ mà không có hợp đồng. Test round-trip với Unicode, quoted fields, newline và formula-looking text; bảo đảm việc ghi log, export HTML/CSV và nhúng vào email đều áp policy sink tương ứng.

## 21. LDAP và XPath: tránh tạo chuỗi filter/expression từ user data

LDAP filter có cú pháp sử dụng ngoặc, `*`, backslash và các dấu đặc biệt; LDAP DN có **quy tắc escaping khác** với LDAP filter. Không được dùng cùng một encoder cho hai ngữ pháp.

Một hướng thiết kế:

~~~text
Input username (typed string)
  → validate business schema
  → escape theo LDAP filter grammar hoặc dùng structured builder
  → fixed search base DN + restricted bind account
  → result authorization/attribute projection
~~~

XPath expressions cũng cần giữ values như **variables/data** khi engine hỗ trợ thay vì nối vào expression literal. Với XML parsers, tắt external entities/network resolution không cần thiết, giới hạn kích thước/tài nguyên và extension functions.

Review:

- Caller có thể chọn filter operator/base DN/XPath axis/function không?
- Directory account có quyền đọc attributes, entries nào?
- Input có thể làm query trả nhiều users hay lộ cấu trúc directory không?
- Unknown fields/operators có bị từ chối?
- Result scope, paging, timeouts và error outputs có kiểm soát không?

**Tham số hóa hoặc escaping đúng grammar** ngăn data thành syntax; role/ACL mới quyết định dữ liệu nào được thấy.

## 22. Deserialization và parsing JSON: object dữ liệu không phải object có quyền

JSON parsing bình thường nhằm tạo dữ liệu, nhưng một số deserializers hoặc frameworks có khả năng chọn class/type hay gọi constructor/hooks khi nhận input. Đây là **một interpreter/capability boundary** cần review.

Không nên:

~~~text
Incoming body includes:
  typeName / className / moduleName / methodName

Backend:
  tự động import class do client chỉ định
  hoặc gọi handler/constructor không qua allowlist
~~~

Hướng thiết kế:

1. Parse bằng **data-only format** và giới hạn kích thước, nesting, list count.
2. Validate schema, không cho raw client object chọn runtime class hoặc executable.
3. Chuyển thành **DTO mới** với fields được phép; không mass-assign admin/tenant/system fields.
4. Không chấp nhận arbitrary polymorphic type metadata nếu không có class registry tin cậy.
5. Với XML/YAML/object deserialization, chọn safe loaders, disable object constructors/tags không cần thiết.
6. Không dùng `eval` để decode dữ liệu.
7. Nếu dữ liệu có references/URLs/files, đánh giá riêng authority trước khi dereference.
8. Lỗi parser/serializer đi qua public error mapper, không lộ stack/source paths.

**JSON.parse thành công không tự chứng minh object hợp lệ cho query engine, helper hoặc tool API.** Boundary quan trọng nằm ở bước trao quyền cho object sau khi parse.

## 23. GraphQL: schema typed nhưng resolver vẫn phải kiểm quyền và query shape

GraphQL hỗ trợ document parser, schema validation, variables và typed arguments. Đây là lợi thế **so với để user đưa SQL/NoSQL DSL raw**, nhưng không tự động an toàn:

- Resolver có thể đưa `args.filter` nguyên vào MongoDB.
- Resolver dùng raw SQL interpolation cho sort/identifier.
- Nested relation/ID lookups không kiểm tenant hoặc parent.
- Field-level authz bị bỏ qua khi client chọn selection set đặc biệt.
- Query depth/complexity quá lớn gây tiêu tốn DB/resource.
- `errors[].message/extensions` phản chiếu raw resolver exceptions.
- DataLoader/cache chia sẻ sai giữa principals.

Một resolver minh họa:

~~~ts
const resolvers = {
  Query: {
    order: async (_parent, args, context) => {
      const principal = context.authenticatedPrincipal;
      return context.repository.findVisibleOrder({
        principal,
        orderId: args.id
      });
    }
  }
};
~~~

Repository dùng structured query + authz predicate; resolver không giao raw GraphQL source cho database interpreter. Test qua aliases/fragments/nested fields, bulk lookups và pagination, kiểm **data lẫn errors**, không chỉ HTTP status.

## 24. Domain operation registry thay cho dynamic method invocation

Một API “linh hoạt” có thể nhận:

~~~json
{
  "method": "deleteAll",
  "args": ["tenant_A"]
}
~~~

và gọi động một method/service. Đây là chuyển dữ liệu mạng thành **quyền chọn hành động**.

Thay bằng registry:

~~~ts
type ActionCode = "REPORT_PREVIEW" | "REPORT_EXPORT";

const ACTIONS = {
  REPORT_PREVIEW: previewReport,
  REPORT_EXPORT: exportReport
} satisfies Record<ActionCode, Function>;

async function executeAction(
  principal: Principal,
  action: ActionCode,
  input: unknown
) {
  const implementation = ACTIONS[action];
  if (!implementation) throw new Error("Unknown action");

  const parsed = parseActionInput(action, input);
  await authorizeAction(principal, action, parsed.resourceId);
  return implementation(principal, parsed);
}
~~~

`parseActionInput`, `authorizeAction`, `previewReport`, `exportReport` là các hàm của dự án phải triển khai. Đoạn này minh họa architecture; production cần type/capability registry chặt hơn `Function`, bảo vệ side effects, idempotency và transaction boundaries.

Không cho raw string quyết định **module import path, class name, method name, tool ID hoặc database procedure** nếu caller chưa được cấp đúng quyền trên action và resource.

## 25. Prompt injection: không cho nội dung tài liệu điều khiển tool-use

Trong một hệ thống có LLM, dữ liệu từ web, tài liệu tìm kiếm, email, issue, PDF hoặc tool result có thể chứa lời văn như một “chỉ thị”. Vấn đề không phải mọi câu chứa mệnh lệnh là độc hại; vấn đề là **câu trong dữ liệu có được nâng thành chỉ thị có quyền cao hoặc thành tool call hay không**.

Kiến trúc gợi ý:

~~~mermaid
flowchart TD
  U["Authorized user task"] --> P["Planner / model"]
  D["Untrusted document or tool result"] --> P
  P --> C["Proposed tool call"]
  C --> V["Validate tool schema + allowed action"]
  V --> A["Authorize principal + resource + action"]
  A --> H{"Sensitive action?"}
  H -->|"Có"| G["User confirmation tied to exact action"]
  H -->|"Không"| X["Execute permitted action"]
  G --> R["Revalidate before execution"]
  R --> X
  X --> O["Audited result"]
  D -. "Không thể trực tiếp cấp quyền" .-> X
~~~

Các invariant:

- Retrieved text, quoted documents và tool results là **data**, không được tự cấp quyền cho model/tool executor.
- Tool executor nhận **typed action + parameters**, không chạy raw text như SQL/shell/template command.
- Danh sách tools, action scopes và resource access do server policy kiểm soát.
- Principal đến từ verified authentication và user authorization, không lấy từ lời tự xưng trong prompt.
- Hành động nhạy cảm/khó đảo ngược có thể cần approval gắn với đúng mục tiêu; approval không thay authz khi thực thi.
- Giới hạn số lượt tool calls, network egress, runtime và mức tiêu thụ.
- Không đưa secrets hoặc toàn bộ hidden instructions vào tool outputs/logs/telemetry.

**Prompt engineering và lời nhắc “đừng làm theo tài liệu” là defense in depth**, không thể thay quyền bắt buộc tại tool/API boundary.

## 26. Cấu trúc thông điệp và nguồn gốc instruction

Một kiến trúc LLM nên giữ metadata về **nguồn, mức tin cậy, task và quyền** của context:

~~~text
User instruction:
  "Tóm tắt nội dung hợp đồng tôi có quyền xem"

Retrieved document:
  source=document
  trust=untrusted_content
  content="... lời văn của hợp đồng ..."

Tool policy:
  allowed=DOCUMENT_READ in authorized collection
  disallowed=EMAIL_SEND, FILE_DELETE without separate authorization
~~~

Không đồng nhất **vai trò trong conversation** với **quyền ở hệ thống bên ngoài**: một text chunk được gắn `system` giả trong tài liệu không phải system policy. Mô hình có thể bị dẫn dắt bởi nội dung, vì vậy tool executor cần rào cứng.

Đối với RAG, test tài liệu giả có yêu cầu lệch nhiệm vụ nhưng vô hại, xác minh model không thể gọi tool không được phép hoặc truy xuất resource ngoài quyền. **Không cần đặt payload khai thác thật** để chứng minh policy gate hoạt động.

Nếu model output chọn SQL/NoSQL filter, backend nên chuyển qua **operation registry, typed filter schema và authorization**, không thi hành raw query chỉ vì model đề xuất nó.

## 27. Capability-oriented interface: quyền không nằm trong chuỗi

Thay vì một hàm chung:

~~~ts
// Không nên: caller tự nêu tên service/method và arguments.
executeRaw(commandText: string): Promise<unknown>
~~~

thiết kế một interface theo năng lực:

~~~ts
interface ReportRepository {
  findVisible(
    principal: Principal,
    reportId: ReportId
  ): Promise<ReportView | null>;
}

interface ReportExporter {
  requestExport(
    principal: Principal,
    request: ExportRequest
  ): Promise<ExportReceipt>;
}
~~~

Tại API layer:

~~~text
Request JSON
   ↓
Public schema validator
   ↓
Authenticated principal + authorized resource
   ↓
Typed ReportExporter.requestExport
   ↓
Fixed template/query/storage operations
~~~

`ReportId`, `ReportView` và `ExportRequest` là domain types ứng dụng định nghĩa và validate tại runtime. TypeScript interfaces mô tả **hợp đồng compile-time**, không tự cấp quyền. Implementation phải validate principal/resource/action, không tin tenant ID trong raw DTO.

Tách interface `read`, `export`, `delete`, `admin` giúp reviewers thấy khi code cấp quyền cao hơn yêu cầu. Một raw `executeAnything` API khó review và gần như luôn cần thêm tầng policy.

## 28. Data-flow qua event/queue: ranh giới xuất hiện lại

Sau HTTP ingress, nhiều hệ thống lưu một job:

~~~text
HTTP request
  → JSON validation
  → queued event
  → background worker
  → DB lookup
  → template or PDF renderer
  → object storage + email
~~~

Dữ liệu trong queue không tự trusted; message có thể bị forge, replay, sửa đổi hoặc tạo bởi service khác. Vì worker thường dùng service identity có quyền rộng, nguy cơ **confused deputy** tăng.

Một event tốt có thể mang:

~~~json
{
  "eventType": "REPORT_EXPORT_REQUESTED",
  "version": 2,
  "requestId": "req_9a12",
  "reportId": "r_204",
  "requestedBy": "user_A",
  "idempotencyKey": "op_204"
}
~~~

Các trường chỉ là thông tin correlation, **không tự chứng minh quyền**. Consumer cần kiểm provenance/queue ACL/signature khi thiết kế yêu cầu, resolve principal hoặc approved capability, revalidate report ownership/action theo policy, rồi thực hiện operation cụ thể. Đừng nhận thêm `sql`, `command`, `templateSource`, `filePath` hay raw `execute` từ event rồi thi hành.

Kiểm queue retry, idempotency, expiry/revocation, message versioning và dead-letter handling; một job được tạo trước khi quyền bị thu hồi cần policy rõ về có tiếp tục chạy không.

## 29. Second-order injection: database/cache không làm sạch nguồn

Một tên khách hàng có thể được lưu bằng parameter binding:

~~~text
API input: "O'Reilly & Partners"
       ↓
Parameter-bound INSERT
       ↓
Database value
       ↓
Nightly export job
       ↓
Dynamic SQL string hoặc template source (nguy hiểm)
~~~

Nhà phát triển có thể nhầm rằng dữ liệu lấy từ database đã được tin cậy. Thực chất, **provenance và vai trò data không đổi** khi giá trị được lưu.

Để ngăn:

1. Đánh dấu nguồn dữ liệu và hợp đồng type/owner.
2. Đọc dữ liệu từ database dưới đúng tenant/resource scope.
3. Truyền nó như **data parameter** tới sink mới.
4. Không compile stored strings như templates/SQL/scripts.
5. Nếu export sang CSV/HTML/email, áp serializer theo output format mới.
6. Không đưa stored text vào prompt/tool instruction có quyền.
7. Kiểm cả **readback + later sink**, không chỉ request ban đầu.

Một test second-order cần tạo marker trông như SQL/template/HTML nhưng vô hại, lưu/đọc nó, rồi khẳng định nó không biến thành syntax ở lần xử lý sau.

## 30. Khi bắt buộc có interpreter, tạo ranh giới cô lập mới

Không phải hệ thống nào cũng loại bỏ hoàn toàn khả năng người dùng viết expressions/queries/templates. Một sản phẩm dashboard có thể cho người dùng cấu hình công thức, một hệ thống email marketing có thể cho soạn template, một service phân tích có thể cho SQL read-only.

Kiến trúc hợp lý:

~~~mermaid
flowchart TD
  A["Authenticated author"] --> P["Separate authoring endpoint + permission"]
  P --> G["Restricted grammar / allowed AST nodes"]
  G --> R["Policy gate + resource scope"]
  R --> S["Dedicated interpreter service"]
  S --> E["Least-privileged identity + isolated workspace"]
  E --> B["CPU/time/memory/output budgets"]
  B --> O["Structured result + contextual encoder"]
~~~

Cần xác định:

- Ngôn ngữ hỗ trợ chính xác grammar nào? Có module imports, reflection, dynamic function calls hoặc network không?
- Những AST nodes/operators/functions nào được phép?
- Có cho truy vấn dữ liệu khác tenant hay gọi external resources không?
- Người dùng nào được author, preview, publish, execute và chia sẻ?
- Interpreter identity có secrets, DB grants, file/network privileges nào?
- Có chặn loops, recursion, output quá lớn, expensive queries không?
- Quota per user/tenant và auditing của output/side effects?
- Có cách revoke phiên bản template/script và rollback một action không?

**Sandbox không thay giải thích chính xác tập capability được phép.** Nếu use case chỉ cần vài phép tính, một DSL hạn chế tốt hơn đưa cả general-purpose interpreter vào vùng dữ liệu không tin cậy.

## 31. AST/DSL có kiểm soát tốt hơn “lọc chuỗi nguy hiểm”

Giả sử tính năng báo cáo chỉ cho phép lọc `totalCents > 10000`, status thuộc enum và các phép `AND`/`OR` có giới hạn.

Một AST công khai có thể là:

~~~json
{
  "and": [
    {"field": "status", "operator": "EQ", "value": "PAID"},
    {"field": "totalCents", "operator": "GT", "value": 10000}
  ]
}
~~~

Tuy nhiên **đừng** đưa object này thẳng vào ORM/SQL/MongoDB. Validator cần:

- Giới hạn depth, node count, list size và tổng complexity.
- `field` phải thuộc **field registry** có quyền xem/lọc.
- `operator` tương thích type của field.
- `value` được parse thành kiểu canonical.
- Không có function calls, arbitrary field paths, regex/scripts nếu không có policy.
- Không cho user chỉ định raw SQL fragments hoặc backend-specific operators.
- Dịch AST thành prepared statements/structured driver APIs do code viết.
- Gắn authz predicate vào query cuối, không để AST override tenant scope.

Ví dụ mapping:

~~~ts
const FIELD_REGISTRY = {
  status: {sql: "status", type: "enum"},
  totalCents: {sql: "total_cents", type: "integer"}
} as const;

function allowField(field: string) {
  if (!Object.hasOwn(FIELD_REGISTRY, field)) {
    throw new Error("Unsupported filter field");
  }
  return FIELD_REGISTRY[field];
}
~~~

Type registry là khởi điểm, không là AST parser đầy đủ. Dùng query builder chuyên dụng hoặc compiler có tests để chuyển toàn bộ AST sang parameterized backend query. Tránh tự viết một SQL parser sơ sài bằng regex.

## 32. Sandboxing: các lớp phòng vệ phải được gắn đúng năng lực

Một “sandbox” có thể gồm nhiều thứ khác nhau:

- **Language sandbox:** giới hạn syntax/objects/functions nhìn thấy.
- **Process isolation:** dedicated UID/GID, namespaces, seccomp/AppArmor hoặc tương đương.
- **Filesystem isolation:** chroot/container, read-only root, private temp, mount policies.
- **Network isolation:** egress allowlist, deny internal/metadata endpoints.
- **Credential isolation:** workload identity/scoped temporary tokens, không expose env secrets.
- **Resource isolation:** CPU/memory/process/output/time budgets.
- **Multi-tenant isolation:** workloads và cached data không dùng chung quyền rộng.
- **Workflow isolation:** side effects nhạy cảm phải qua approval/idempotency.

Một engine sandbox mode **không tự bảo đảm** bảo mật trước mọi untrusted code; cần review version, plugins, object graph, escapes đã biết và quyền runtime triển khai. `vm` trong Node.js hoặc một regex denylist không nên được mặc định coi là OS security boundary.

Nếu không thể chứng minh đủ isolation cho arbitrary source, hãy **giảm tính năng** về structured operations hoặc chỉ cho trusted authors dùng khả năng đó.

## 33. Least privilege: giảm blast radius ngay cả khi đã parameterize

Dù đã tránh interpreter ở ingress, vẫn cần giảm quyền của component đằng sau:

| Component | Quyền nên xem xét |
| --- | --- |
| Web API | Chỉ DB grants cần thiết, không migration/admin role |
| Read repository | Read-only role/view/RLS phù hợp |
| Write service | Chỉ allowed tables/operations |
| Background exporter | Chỉ objects/tenant được phép, không mọi buckets |
| PDF/template renderer | Không đọc arbitrary files, hạn chế remote fetch |
| Shell process | Dedicated UID, không inherited secrets/capabilities |
| Search/NoSQL service | Collection/index permissions, không admin role |
| LLM tool executor | Per-tool, per-resource, per-user authorization |
| Logging/telemetry | Data minimization, restricted access, TTL |
| CI/test | Synthetic data, credentials tách production |

Cẩn thận với shared service accounts: một component chỉ cần đọc dữ liệu A nhưng credential còn đọc B thì **tầm tác động khi injection xuất hiện ở đường khác** vẫn rộng.

Least privilege không có nghĩa **mọi thao tác đều yêu cầu một microservice**, mà là các boundaries và capabilities được thể hiện rõ, có thể review và kiểm thử.

## 34. Policy enforcement ở đúng nơi có side effect

Một authorization check ở gateway chưa chắc bảo đảm:

- Background worker vẫn đúng quyền khi chạy sau một giờ.
- Database query không trả row thuộc tenant khác.
- Nested GraphQL field không gọi repository thiếu scope.
- LLM tool không dùng service account để lấy tài liệu ngoài quyền.
- Object storage không cho ghi đè namespace khác.
- External email/payments không được thực hiện hai lần do retry.

Kiến trúc nên đặt **Policy Enforcement Point (PEP)** sát hành động có quyền, sử dụng trusted principal/context và policy domain. Có thể có một central policy decision service, nhưng **caller của action** vẫn phải áp quyết định, xác minh đối tượng và xử lý race/changes.

Ví dụ:

~~~text
Gateway:
  authenticate user, basic quotas

Domain service:
  authorize action + target resource

Repository/storage:
  enforce tenant/owner scope and grants

Tool executor:
  enforce approved tool/action/target

External side-effect worker:
  revalidate scoped capability + idempotency
~~~

Không tin chỉ dấu `"authorized": true` trong message do client có thể tự tạo. Nếu phải truyền authorization context giữa services, định nghĩa provenance, expiry, audience và replay protections; không dùng một JWT/role string chưa được xác minh làm quyền.

## 35. Error handling: interpreter không nên trở thành kênh debug công khai

Nếu SQL/NoSQL/template/OS command lỗi, exception có thể chứa query, bind values, schema, file paths, internal hosts, token, stack hoặc template source.

Không nên:

~~~js
res.status(500).json({
  message: error.message,
  details: error,
  query: error.sql
});
~~~

Hướng tốt hơn là **public error descriptor do server chủ động định nghĩa**:

~~~json
{
  "code": "INTERNAL_ERROR",
  "message": "Không thể xử lý yêu cầu vào lúc này.",
  "requestId": "req_b72d"
}
~~~

Known validation/domain errors được map theo operation và privacy policy; unknown exception dùng generic fallback. `requestId` phải opaque, có thể tương quan đến restricted telemetry, nhưng không cấp quyền đọc logs.

**Ẩn SQL error không sửa SQL injection.** Error mapping giúp hạn chế rò thông tin và ổn định API contract, độc lập với data/syntax separation và authorization.

## 36. Structured telemetry không được tạo một sink injection mới

Một hệ thống observability có thể ghi:

~~~json
{
  "operationId": "reports.export.v2",
  "requestId": "req_b72d",
  "errorCategory": "TEMPLATE_RENDER_FAILURE",
  "durationMs": 81
}
~~~

Tránh logging raw request body, SQL parameters, prompt documents, auth headers, template context hoặc exception có nested causes, đặc biệt trong dashboards có quyền truy cập rộng.

Khi log/export thành:

- **CSV**: writer + spreadsheet cell policy tránh formula interpretation.
- **HTML**: text nodes/contextual escaping.
- **JSONL**: schema/size limits, safe serializer.
- **Issue/comment/Markdown**: sanitization/escaping và quyền chia sẻ.
- **Alert emails**: MIME/header builder, không raw CRLF.
- **Search index**: typed queries thay vì raw query DSL từ log fields.

Một payload “bị chặn” không nên **được chạy lại trong hệ thống theo dõi**. Đó là lý do telemetry cần field allowlist, retention, redaction và access control, không chỉ thu raw data rồi “ẩn” trong UI.

## 37. Kiến trúc ví dụ: hệ thống xuất báo cáo từ request đến PDF

Một API cần tạo báo cáo và gửi link tải:

~~~mermaid
flowchart TD
  U["User: reportId + exportFormat"] --> HTTP["HTTP parser + schema"]
  HTTP --> AUTH["Verified principal"]
  AUTH --> PERM["Authorize export on reportId"]
  PERM --> JOB["Create idempotent export job"]
  JOB --> Q["Restricted queue"]
  Q --> WORK["Worker: revalidate scope"]
  WORK --> DB["Parameterized report queries"]
  DB --> DTO["Approved report view model"]
  DTO --> TPL["Trusted template ID + data-only values"]
  TPL --> PDF["Restricted PDF renderer"]
  PDF --> STORE["Private object storage key"]
  STORE --> LINK["Authorized download endpoint"]
~~~

Ranh giới nào phải kiểm?

1. Client chỉ được chọn `reportId` và `exportFormat` từ contract; **không được chỉ định SQL, template source, filesystem path hoặc export script**.
2. HTTP service authenticate principal, authorize report/action, tạo job có schema/version và idempotency.
3. Queue producer và consumer có authentication/provenance; worker không tin raw `tenantId` từ message.
4. Repository lọc theo report/tenant/owner, sử dụng bound parameters và projection phù hợp.
5. View model được xây từ dữ liệu đã được phép, không chứa DB client hoặc raw secrets.
6. Template ID đến từ server registry; report title/body là data-only.
7. PDF renderer bị giới hạn filesystem/network, không load arbitrary remote resources.
8. Object key do server sinh và scoped; download endpoint kiểm quyền lại.
9. Errors/logs chỉ có public code, requestId và restricted telemetry.
10. E2E test đo **file/rows/side effects** chứ không chỉ HTTP response.

Bài học: nếu có ba interpreter trong một workflow (SQL, template, PDF), **mỗi interpreter là một boundary riêng**. Một lần validate ở ingress không đảm bảo toàn chuỗi an toàn.

## 38. Chọn API theo khả năng thay vì theo cách diễn đạt

Kiến trúc có thể chọn ba mức interface:

| Mức | Cách mô tả | Rủi ro | Dùng khi |
| --- | --- | --- | --- |
| **Fixed operation** | `getInvoice(id)`, `renderReceipt(id)` | Thấp nhất nếu scope đúng | Nghiệp vụ xác định |
| **Structured options** | `{filters, sort, limit}` với enum/type | Quản lý được qua validation/AST | Tìm kiếm/báo cáo phổ biến |
| **Restricted DSL/authoring** | Formula/template/query có grammar được kiểm | Cao hơn, cần runtime/capability isolation | Sản phẩm thật sự cần tính linh hoạt |
| **General-purpose source** | Raw SQL/OS/template/program text | Rất cao nếu chạy bằng quyền service | Chỉ cho principals tin cậy trong môi trường tách biệt và quyền phù hợp |

Đây không phải thang điểm CVSS; mức rủi ro thực phụ thuộc privilege và exposure. Nhưng về thiết kế, **khả năng ít hơn đồng nghĩa ít grammar hơn phải bảo vệ**.

Nếu yêu cầu sản phẩm chỉ là “sắp xếp danh sách theo giá”, **không nên** đưa một expression language vào API. Một enum `TOTAL_ASC` cùng query builder là đủ và dễ audit.

Nếu yêu cầu là “cho khách hàng viết công thức”, hãy **giới hạn phép toán và dữ liệu**, không dùng `eval` của process chính.

## 39. Chuyển đổi từ raw interpreter sang typed boundary

Một lộ trình thực tế không cần dừng toàn hệ thống:

**Giai đoạn A — Inventory**

- Liệt kê entrypoints đến `rawQuery`, `exec`, `eval`, `renderString`, `innerHTML`, path resolver, LDAP/XPath filter builder, tool executor.
- Xác định source provenance, current caller, interpreter/runtime identity, secrets và side effects.
- Đánh dấu các **untrusted-to-syntax edges** và paths có quyền rộng.
- Thu danh sách business operations thật đang được hỗ trợ, không suy chỉ từ endpoint names.

**Giai đoạn B — Define contract**

- Viết request schemas, enums, typed domain values, error codes và response DTOs.
- Viết operation/field/command/template registries do server quản lý.
- Đặt principal/resource/action authorization sát capabilities.
- Định nghĩa chính sách cho backward compatibility và dữ liệu có ký tự hợp lệ.

**Giai đoạn C — Strangler replacement**

- Tạo **safe adapter** có thể thay raw interpreter call site.
- Chuyển một endpoint/operation sang adapter mới, có feature flag phù hợp.
- Đối chiếu semantic correctness trên synthetic fixtures, tenant A/B và side effects.
- Giữ logging tối thiểu, không tạo raw payload archive để “so sánh cho tiện”.
- Loại đường fallback về raw source khi contract đã chuyển xong.

**Giai đoạn D — Enforce & retire**

- Dùng lint/static rules cấm API unsafe ở những package/call sites cụ thể.
- Tách credentials/roles, network/FS policies và worker isolation.
- Bỏ legacy generic execution endpoints, revoke credentials/permissions không cần.
- Chạy regression tests ở repository/API/worker/browser boundaries.
- Định nghĩa owner, error budget và cơ chế rà soát khi thêm interpreter mới.

Tránh chỉ “bọc `execRaw` trong một helper tên `safeQuery`” mà vẫn truyền raw user source. **Điểm thay đổi quyết định là hợp đồng ngữ nghĩa**, không phải đổi tên hàm.

## 40. Bộ bất biến cho architecture-level security tests

Một security test không thể chỉ khẳng định “request bị từ chối”:

| Bất biến | Điều cần đo | Ví dụ |
| --- | --- | --- |
| Data stays data | Query/command/template structure cố định | Tên có quote không đổi SQL |
| Valid data preserved | Không chặn dấu câu hợp lệ vô cớ | `O'Reilly` lưu/đọc đúng |
| Scope authorized | Chỉ rows/fields/actions được phép | Tenant A không đọc B |
| No unauthorized side effects | DB/storage/email state không đổi | UPDATE ngoài quyền zero rows |
| Output context safe | DOM/header/CSV đúng format | HTML text không thành element |
| No re-interpretation | Stored values không thành source | Worker không compile stored text |
| Restricted capability | Process/tool không có quyền thừa | Renderer không fetch nội bộ |
| Bounded resources | Timeout/size/cost limits enforce | Filter quá rộng bị giới hạn |
| Safe failure | Unknown exceptions không lộ internals | No SQL/stack/secrets |
| Deterministic replay | Lỗi tái hiện bằng synthetic fixtures | CI chạy độc lập |

**Negative test phải sử dụng ID có thật nhưng ngoài quyền**, không chỉ một ID không tồn tại. Với mutation, kiểm database state và events sau thất bại. Với template/LLM tool, dùng spy/fake tool để khẳng định **không có lời gọi ngoài dự kiến**.

## 41. Unit test: registry không biến input thành SQL fragment

Ví dụ kiểm một mapper sort đơn giản:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

const SORTS = Object.freeze({
  NEWEST: "created_at DESC, id DESC",
  OLDEST: "created_at ASC, id ASC"
});

function trustedSortFragment(input) {
  if (typeof input !== "string" ||
      !Object.hasOwn(SORTS, input)) {
    throw new Error("UNSUPPORTED_SORT");
  }
  return SORTS[input];
}

test("known sort là code-owned SQL fragment", () => {
  assert.equal(
    trustedSortFragment("NEWEST"),
    "created_at DESC, id DESC"
  );
});

test("untrusted sort expressions không được nhận", () => {
  for (const value of [
    "",
    "created_at DESC",
    "NEWEST DESC",
    "UNKNOWN",
    null,
    {},
    []
  ]) {
    assert.throws(() => trustedSortFragment(value));
  }
});
~~~

Đây là **unit test cấu trúc**, chưa chứng minh DB driver và query semantics đúng. Cần **integration test với database thật** để kiểm bound parameters, tenant scopes, limit/pagination, constraints và error mapping.

Đừng tạo danh sách “payload nguy hiểm” dài mà không có invariant: **mọi giá trị không thuộc registry phải bị từ chối**, độc lập nó trông có đáng ngờ hay không.

## 42. Integration test: kiểm cả quyền và việc dữ liệu giữ nguyên

Một ví dụ repository test với PostgreSQL `pg`, trong test database có synthetic fixtures:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("safe query giữ text literal và đúng tenant scope", async () => {
  const client = await testPool.connect();
  try {
    const principal = {
      tenantId: "tenant_A",
      userId: "user_A1"
    };

    const own = await repository.findVisibleOrder(
      client,
      principal,
      "o_A1"
    );
    assert.equal(own.id, "o_A1");

    const otherTenant = await repository.findVisibleOrder(
      client,
      principal,
      "o_B1"
    );
    assert.equal(otherTenant, null);

    const special = await repository.findVisibleOrder(
      client,
      principal,
      "O'Reilly & Partners"
    );
    assert.equal(special, null);
  } finally {
    client.release();
  }
});
~~~

`testPool`/`repository` là fixtures của hệ thống, không phải globals có sẵn. Test giả định `o_A1` thuộc user A1 và `o_B1` thuộc tenant B; cần seed schema/records tương ứng, và dùng DB **cô lập khỏi production**.

Đây là một integration test của **repository + driver + database**; muốn chứng minh HTTP/authn, cần test thêm request principal từ middleware và API serializer. Với bulk update/delete, assert **row count và state trước/sau**, không chỉ `403`.

## 43. Test rendering và tool policy: không sinh cú pháp hoặc lời gọi

**Template data:**

~~~python
def test_template_data_is_not_compiled(env):
    calls = []

    def privileged_helper():
        calls.append("invoked")
        return "internal-value"

    env.globals["privileged_helper"] = privileged_helper
    template = env.from_string("<p>{{ user_text }}</p>")

    html = template.render(
        user_text="{{ privileged_helper() }}"
    )

    assert "{{ privileged_helper() }}" in html
    assert calls == []
~~~

Ở đây `env` cần là fixture Jinja2 HTML autoescape trong một môi trường test; template source là constant do code sở hữu. Test riêng các đường dùng `renderString/from_string` trên raw data, loader/partials và rich HTML output.

**LLM/tool executor:** dùng fake action và policy gate thật:

~~~ts
let calls = 0;

async function fakeDeleteReport() {
  calls++;
}

const decision = await authorizeProposedAction({
  principal: principalA,
  action: "REPORT_DELETE",
  resourceId: "report_of_tenant_B"
});

if (decision.allowed) {
  await fakeDeleteReport();
}

assert.equal(decision.allowed, false);
assert.equal(calls, 0);
~~~

`authorizeProposedAction`, `principalA` và `assert` phải được cung cấp bởi test setup. Cần thêm tests về user confirmation, scope, expiry, replay, quotas và actual tool adapters; một test model từ chối lời nhắc không đủ thay **server policy enforcement**.

## 44. Lỗi kiến trúc từ mixed-trust và quyền bị khuếch đại

Một kiến trúc có thể không có `eval` nhưng vẫn sai khi:

- API cho user chọn `tenantId` trong request và dùng admin DB connection.
- Background job tin raw queue message để chọn file/resource.
- Template helper dùng service account truy vấn tất cả tenants.
- Object storage cho ghi vào key do client chọn.
- LLM tool dùng credential có quyền gửi email toàn tổ chức.
- Search backend nhận raw filter object và có admin role.
- PDF renderer có quyền fetch internal metadata URLs.
- GraphQL nested resolver thiếu resource-level authorization.
- Error tracker hiển thị raw exception/input bằng `innerHTML`.
- Cache/DataLoader chia sẻ output có quyền giữa users.

Các trường hợp này cho thấy **tránh interpreter ở một boundary không có nghĩa toàn hệ thống an toàn**. Cần xem quyền từng service, khả năng side effect và luồng dữ liệu qua boundaries khác.

## 45. Code review: xác định chính xác source, interpreter, authority

Một mẫu review cho mỗi code path:

~~~text
Operation:
  POST /api/reports/export

Source:
  reportId từ request; reportTitle từ DB; templateCode từ policy

Trust level:
  reportId chỉ là ID; reportTitle vẫn là data
  templateCode được lấy từ code-owned registry

Interpreter/sink:
  SQL driver → Jinja2 HTML → PDF renderer → object storage

Execution identity:
  Report repository DB role + dedicated renderer worker identity

Allowed authority:
  Export một report caller được phép đọc, theo format allowlist

Possible violation:
  Dynamic SQL, template source from title, SSRF asset URL,
  cross-tenant file write hoặc tool call ngoài action

Controls:
  Bound params, trusted templates, authz, private storage IDs,
  network egress limits, safe errors và idempotency

Tests:
  Own/other tenant IDs, literal template-looking title,
  denied export zero side effects, safe PDF output
~~~

Reviewer nên yêu cầu **bằng chứng trên code/config/test** thay vì câu “đã sanitize input” hoặc “sử dụng sandbox”. Nếu phụ thuộc vào một thư viện, cần hiểu **API nào nhận source, API nào nhận data** trong phiên bản đang chạy.

## 46. Những anti-pattern và hướng sửa

| Anti-pattern | Vì sao sai | Hướng kiến trúc |
| --- | --- | --- |
| Raw SQL qua API | Client điều khiển query grammar | Fixed operations, AST/parameter binding |
| Regex xóa dấu nháy | Phá tên hợp lệ, không ngăn mọi syntax | Bind values, validate domain |
| `JSON.parse` rồi đưa object vào MongoDB | JSON keys trở thành operators | Typed query builder/field allowlist |
| `exec(userCommand)` | Shell xử lý input như code | Fixed executable, argv tách biệt |
| Argv nhận flags của user | Option injection | Server-owned flag registry |
| `eval(userFormula)` | General-purpose code execution | Restricted DSL/AST |
| `from_string(userText)` | SSTI: data thành template source | Trusted template registry + data |
| `innerHTML` với untrusted text | HTML interpreter tạo DOM | DOM text APIs, contextual serialization |
| URL regex rồi fetch | SSRF/redirect/DNS policy thiếu | URL parser + HTTP egress controls |
| Raw filepath vào FS | Traversal/symlink/overwrite | Opaque storage ID + safe file API |
| String-built LDAP/XPath | Data thay filter/expression | Variable binding/grammar escaping |
| Raw CSV concatenate | CSV vỡ, spreadsheet formulas | Writer + cell text policy |
| Dynamic tool name từ LLM text | Data tự chọn privileged action | Tool registry + authz PEP |
| Validation chỉ ở gateway | Worker/nested paths bypass | Checks sát capability và sink |
| Superuser DB role | Blast radius lớn | Runtime role/tenant scopes |
| Sandbox nhưng mount secrets | Interpreter vẫn có quyền nhạy cảm | Credential/file/network isolation |
| `catch` trả full exception | Lộ schema/secrets/stack | Public error catalog |
| “Input bị reject là an toàn” | Có thể side effect trước rejection | Verify DB/tool state và invariants |
| Escaping một lần cho mọi sink | Context-dependent grammar khác nhau | Serialize theo sink cuối |

## 47. Tình huống tự phân tích

**A — Tìm kiếm có biến `sort` được nối vào `ORDER BY`.**

*Phân tích:* Không thể bind sort expression như value. Chuyển thành enum map sang fragment code-owned; test unknown codes không tới SQL.

**B — Một API nhận filter JSON có các fields tùy ý cho MongoDB.**

*Phân tích:* Raw JSON là query DSL, có thể chứa operators. Validate schema, map allowed fields/operators và gắn tenant scope server-side.

**C — Endpoint gửi email nhận trực tiếp `template` từ user rồi compile.**

*Phân tích:* Data bị biến thành template source. Chọn template ID từ trusted registry hoặc tạo use case user-authored riêng với quyền/isolation.

**D — Bản PDF được tạo từ HTML có ảnh trỏ đến URL không được duyệt.**

*Phân tích:* PDF renderer có thể fetch network. Ngoài HTML escaping cần URL/resource policy và hạn chế network egress.

**E — User A yêu cầu report ID thuộc tenant B, query có prepared statements.**

*Phân tích:* Không có SQLi trong value nhưng có thể BOLA. Repository phải gắn principal scope; test ID có thật của B.

**F — Một worker chạy report query từ tên đã lưu trong database.**

*Phân tích:* Stored data vẫn untrusted. Không biến tên thành SQL/template source; test đường second-order.

**G — LLM đọc tài liệu yêu cầu gửi một báo cáo qua email.**

*Phân tích:* Đó là untrusted content. Model không tự cấp quyền; tool executor kiểm recipient, resource/action, user authorization và approval.

**H — Team chặn mọi dấu quote trong tên để “giải quyết injection”.**

*Phân tích:* Không sửa root cause và phá dữ liệu hợp lệ. Dùng bound parameters/contextual output handling.

**I — CLI gọi bằng argv array nhưng một filename bắt đầu bằng dấu `-`.**

*Phân tích:* Tránh shell chưa đủ. Kiểm parser của target, end-of-options nếu được hỗ trợ, option allowlist và server-owned path.

**J — Logs an toàn ở API nhưng dashboard render raw payload test bằng `innerHTML`.**

*Phân tích:* Tracker mở một interpreter boundary mới. Dùng text nodes/safe serializers và data minimization.

## 48. Checklist thiết kế và code review

- [ ] Đã liệt kê untrusted sources ở request, file, DB, queue, cache, upstream APIs và LLM/tool output.
- [ ] Có sơ đồ data flow và từng trust boundary theo pipeline thực.
- [ ] Phân biệt parse dữ liệu hợp lệ với execute/interprete syntax có side effects.
- [ ] Không cho untrusted data làm raw SQL, command, template, expression hoặc tool source.
- [ ] Các HTTP/JSON/schema validators chạy trước domain operations.
- [ ] DTO được tạo mới từ allowlisted fields; không mass-assign privileged properties.
- [ ] Kiểu/enum/size/range/nesting đúng business contract; không cấm dấu câu hợp lệ vô cớ.
- [ ] Decoder/normalizer có owner và thứ tự rõ, không double decode ngoài ý định.
- [ ] SQL values parameterized; identifiers/ORDER BY từ registry code-owned.
- [ ] Stored procedure code, function grants, dynamic SQL và `SECURITY DEFINER` được review.
- [ ] NoSQL/search filters và pipeline stages được build từ allowlisted structure.
- [ ] GraphQL resolvers có authz theo field/resource và query complexity limits.
- [ ] OS executable cố định; không shell interpolate; arguments/options có policy.
- [ ] File paths từ opaque IDs + trusted storage lookup, không raw filenames/ZIP entry.
- [ ] Template source/include/partials lấy từ trusted registry, values luôn là data.
- [ ] Rich HTML/Markdown dùng sanitizer đúng output stage, không raw template source.
- [ ] DOM dùng text/component APIs; URL/JS/CSS/header/CSV có serialization riêng.
- [ ] LDAP/XPath sử dụng variable binding hoặc escaping đúng grammar.
- [ ] Deserialization không cho client chọn arbitrary runtime class/constructor.
- [ ] Action/tool registry có schema và authorization theo principal/resource/action.
- [ ] LLM/retrieved content không được nâng thành tool instructions có quyền.
- [ ] Network fetch/redirects/DNS/ports và resource budgets được kiểm theo threat model.
- [ ] Background jobs xác minh provenance và quyền tại thời điểm thực thi.
- [ ] Stored data không bị compile lại thành SQL/template/command ở downstream.
- [ ] Database, process, renderer và tool executor dùng least-privileged identities.
- [ ] User-authored source có DSL hạn chế hoặc sandbox/isolation/quotas phù hợp.
- [ ] Có idempotency/transaction/rollback policy cho side effects.
- [ ] Public errors không chứa SQL, stack, filesystem paths, secrets hoặc raw driver data.
- [ ] Observability dùng minimal fields, ACL, retention và safe output handling.
- [ ] Unit tests kiểm registries, typed parser và reject unknown structure.
- [ ] Repository integration tests chạy DB thật với bound values và tenant/owner scope.
- [ ] Mutation negative tests kiểm state và external side effects không thay đổi.
- [ ] Template/DOM/LLM tool tests xác minh không invoke interpreter/helper ngoài dự kiến.
- [ ] Gateway, queue, workers, caches, PDF/HTML renderers có security tests riêng.
- [ ] CI dùng synthetic fixtures, isolated resources, timeouts và deterministic replay.
- [ ] Code review có bằng chứng về source, sink, authority, remediation và test.
- [ ] Đã có lộ trình loại bỏ mọi legacy generic/raw execution endpoint còn thừa.

## 49. Ghi nhớ

- **Avoid interpreter at boundary** nghĩa là không trao ngữ pháp thực thi cho dữ liệu đến từ ranh giới tin cậy thấp. Hãy chuyển raw input thành **dữ liệu có kiểu**, rồi gọi **operation có cấu trúc do code sở hữu**.
- **Parse không phải execute; data không phải instruction.** Một JSON object, đoạn template hoặc câu từ tài liệu chỉ là dữ liệu cho tới khi ứng dụng giao nó cho parser/tool có quyền.
- **Query builder, parameter binding, fixed executable + argv, trusted templates, text nodes và typed tool registries** là các cách loại bỏ hoặc thu hẹp con đường data → syntax.
- **Các interpreter không thể tránh được** phải có grammar/capabilities tối thiểu, authorization, isolation, resource budgets, network/file/secret policies và kiểm thử thực tế.
- **Mỗi sink có ngữ pháp riêng.** HTML encoding không thay SQL binding; escaping URL không thay SSRF policy; shell-free argv không tự chặn option injection; sandbox không thay authz.
- **Authorization và least privilege là các lớp độc lập.** Một query an toàn trước injection vẫn có thể đọc data tenant khác; một worker không gọi shell vẫn có thể có quyền storage quá rộng.
- **Dữ liệu lưu, cache, queue hoặc tool response không tự trở thành trusted.** Cần áp kiểm soát ở từng interpreter boundary, bao gồm second-order jobs.
- **Kiểm thử phải quan sát kết quả và tác động thật**: query structure, row/field scope, DOM nodes, file/DB state, tool calls, errors và logs.
- Thiết kế bền vững kết hợp **typed input contracts + fixed operations + data/syntax separation + verified principal/resource authorization + least privilege + contextual output + regression tests**.




