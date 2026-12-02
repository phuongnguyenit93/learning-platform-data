# Review data flow: lần theo dữ liệu từ nguồn không tin cậy đến điểm diễn giải

> **Chương:** Code review  
> **Bài học:** Review data flow  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi liên hệ SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các biện pháp tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **data-flow review**, **control-flow review**, **taint analysis** và **threat modeling**.
2. Lập bản đồ **source → transformation → trust boundary → sink → side effect** cho một hành vi ứng dụng thực tế.
3. Xác định dữ liệu từ HTTP, WebSocket, DB, queue, file, logs, webhook, LLM retrieval và cấu hình nào vẫn ít tin cậy.
4. Đọc code qua nhiều module và service, kể cả callback, ORM, async jobs, serializer và template renderer.
5. Xác định vị trí dữ liệu vô tình trở thành SQL/NoSQL operator, shell/argv, LDAP/XPath expression, HTML/DOM, URL/header, template source hoặc tool instruction.
6. Kiểm tra **nguồn gốc danh tính và quyền** trước khi dữ liệu chọn tài nguyên hoặc tạo side effect.
7. Đánh giá validation, canonicalization, parameter binding, output encoding và authorization theo **đúng ngữ cảnh**; không gọi mọi phép transform là “sanitization”.
8. Phát hiện **validate A/use B**, double decoding, second-order injection, parser mismatch và loss of provenance.
9. Viết một review finding có bằng chứng, mức độ chắc chắn, ảnh hưởng và cách sửa có thể kiểm chứng.
10. Thiết kế unit/integration/property-based tests và quy trình review PR không chỉ dựa vào việc grep một chuỗi nguy hiểm.

## 1. Review data flow là gì?

**Review data flow** là hoạt động theo dấu giá trị từ nơi nó được tạo/nhận cho đến nơi giá trị được sử dụng, đồng thời ghi lại những phép biến đổi và quyết định tin cậy trên đường đi.

Câu hỏi không chỉ là:

> “Có input của người dùng không?”

mà còn là:

> “Input đã đi qua những parser, validator, biến đổi, quyền truy cập và bộ tạo lệnh/truy vấn nào trước khi ảnh hưởng đến điều gì?”

Một sơ đồ tối thiểu:

```text
Input source
      |
      v
Wire decoder / parser
      |
      v
Schema validation + normalization
      |
      v
Identity & authorization
      |
      v
Typed business object
      |
      v
Interpreter / query builder / template / tool
      |
      v
Database, OS, browser, network or external side effect
```

Nếu input ban đầu là **data** nhưng đến một tầng sau lại được ghép thành **source code/expression**, có thể tồn tại injection. Nếu input vẫn là data nhưng được dùng để chọn **tài nguyên ngoài quyền**, có thể là BOLA/IDOR. Một cuộc review tốt thấy cả hai.

## 2. Tại sao đây là kỹ năng cốt lõi của injection prevention?

Injection thường không nằm trọn trong một dòng code. Ví dụ:

```text
HTTP query parameter
       |
       v
parseRequest()
       |
       v
normalizeFilter()
       |
       v
queryRepository.search()
       |
       v
raw SQL interpolation
```

Controller trông có vẻ “đã validate” nhưng repository có thể nối một field chưa được allowlist vào `ORDER BY`. Hoặc một chuỗi được escape cho HTML lại được dùng làm URL redirect, nơi HTML encoding không có ý nghĩa phòng vệ.

**Data-flow review cho thấy chính xác điểm xảy ra chuyển đổi từ dữ liệu sang cú pháp/quyền hành**, kể cả khi lỗi nằm ở module xa controller.

## 3. Khái niệm: source, sink, transform và trust boundary

| Thuật ngữ | Nghĩa | Ví dụ |
|---|---|---|
| **Source** | Nơi giá trị đi vào luồng xử lý | `req.query.sort`, JSON body, queue message |
| **Transform** | Thao tác đổi biểu diễn/ý nghĩa của giá trị | JSON parse, percent decode, Unicode NFC, trim |
| **Validator** | Kiểm tra kiểu, miền giá trị, ràng buộc nghiệp vụ | DTO schema, enum allowlist |
| **Authorizer** | Quyết định subject có quyền với action/resource không | Policy engine, tenant-scoped lookup |
| **Sink** | Nơi dữ liệu được diễn giải/sử dụng có hậu quả | SQL driver, shell, HTML parser, URL client |
| **Side effect** | Thay đổi/tiết lộ/hoạt động bên ngoài | DB write, export, email, file, HTTP fetch |
| **Trust boundary** | Ranh giới nơi dữ liệu phải được xác minh lại | Internet→API, queue→worker, service→DB |
| **Provenance** | Nguồn gốc và mức độ đáng tin của giá trị | Verified principal vs client-provided user ID |
| **Taint** | Dấu theo dõi rằng giá trị có ảnh hưởng từ nguồn không tin cậy | User text trong formatted SQL |
| **Declassification** | Chỉ bỏ một hạn chế tin cậy khi chứng minh điều kiện cụ thể | Parse+validate typed enum, không phải “tự tin sạch” |

Một **validator** không nhất thiết làm mất taint cho mọi sink. Ví dụ username được kiểm độ dài vẫn chưa an toàn để ghép vào SQL; việc đó cần **SQL parameter binding**.

## 4. Taint không chỉ là một nhãn “bẩn/sạch”

Trong thực tế, trạng thái dữ liệu phụ thuộc **ngữ cảnh**:

```text
value = "<sample>"

Safe as:
  - JSON string via serializer
  - SQL bound parameter
  - HTML text after HTML text encoding

Not automatically safe as:
  - raw HTML source
  - JavaScript source
  - SQL identifier
  - shell command string
  - URL redirect target
```

Vì vậy nhận định “đã sanitize input nên sạch” thường quá mơ hồ.

Nên hỏi:

- Nó an toàn **cho parser/grammar nào**?
- Nó được dùng ở **position** nào: value, identifier, tag, attribute, URL scheme?
- API nào bảo đảm tách data khỏi syntax?
- Một transform sau đó có decode hoặc reinterpret giá trị không?
- Có quyền được cấp dựa trên một representation khác không?

**Trust là thuộc tính của giá trị trong một ngữ cảnh cụ thể**, không phải một boolean có thể gắn vĩnh viễn cho mọi chuỗi.

## 5. Data flow khác control flow

Data flow mô tả **giá trị** di chuyển và bị biến đổi như thế nào. Control flow mô tả **đường thực thi** mà chương trình có thể đi qua.

```python
def search(request):
    sort = request.query["sort"]  # Source.
    if sort not in SORT_COLUMNS:
        raise ValueError("Invalid sort")
    return query_orders(sort)       # Data flow continues.
```

Code review cần phân tích cả:

- **Data:** `sort` ở đây là input thô hay một enum đã xác minh?
- **Control:** Nếu `ValueError` bị bắt ở tầng ngoài, chương trình có fallback raw sort không?
- **Side effects:** Query có chạy trước/giữa lúc kiểm tra không?
- **State:** Có thể `sort` đổi giữa check và use không?

Một luồng an toàn ở happy path không chứng minh **exception path, retry path hoặc async continuation** an toàn.

## 6. Source trực tiếp và source gián tiếp

**Nguồn trực tiếp**:

- HTTP query/path/body/form/header/cookie.
- WebSocket message.
- GraphQL variables.
- gRPC metadata/Protobuf values.
- CLI arguments từ người dùng.
- File upload hoặc raw XML/CSV.
- URL được dán vào tính năng import.

**Nguồn gián tiếp hoặc second-order**:

- Dữ liệu từng do user nhập rồi lưu DB.
- Queue event do service khác tạo.
- External service/API response.
- Log entry từ request cũ.
- Webpage/document retrieval cho RAG/LLM.
- CSV xuất rồi nhập lại.
- Configuration được chỉnh bởi operator có phạm vi quyền khác.
- Cache chứa giá trị không rõ nguồn/cũ version.

Một chuỗi **không tự trở thành đáng tin** chỉ vì nó được đọc từ database hoặc API nội bộ. Trust phải dựa vào provenance, schema contract, integrity và authorization.

## 7. Source đáng tin về cấu trúc vẫn có value ít tin cậy

Ví dụ một webhook có signature hợp lệ chứng minh message đến từ một partner đã định danh. Điều đó **không** chứng minh mọi field bên trong đều an toàn để trở thành SQL source, file path hay template.

Cần tách:

1. **Authenticity:** ai gửi message?
2. **Integrity:** message có bị sửa trên đường truyền không?
3. **Schema validity:** message có đúng contract không?
4. **Business authorization:** partner được phép yêu cầu action/resource nào?
5. **Sink safety:** các value được xử lý như data hay syntax?

Tương tự, một JWT được verify signature không cho phép `userId` claim tự vượt tất cả các bước authorization với tài nguyên cụ thể.

## 8. Data-flow diagram cho một endpoint tìm kiếm

```mermaid
flowchart TD
  A[HTTP query + JSON body] --> B[Ingress parser]
  B --> C[Strict schema]
  C --> D[Canonical DTO]
  E[Verified principal] --> F[Authorization]
  D --> F
  F --> G[Query plan builder]
  G --> H[Parameterized DB adapter]
  H --> I[Scoped DB results]
  I --> J[Response DTO]
  J --> K[JSON serialization]
  K --> L[Client]
  D -. invalid .-> M[Reject before sink]
  F -. denied/unknown .-> M
  G -. builder error .-> M
```

Điểm cần review:

- HTTP body có field nào được chấp nhận?
- Query vs body trùng field có policy?
- DTO có bất biến về type/length?
- Tenant lấy từ principal nào?
- Sort field có được map sang server-controlled SQL identifier?
- Database role có chỉ quyền cần thiết?
- Response DTO có lọc thông tin riêng tư?
- Error path có giữ nguyên quyền và không chạy query thay thế?

Một sơ đồ tốt giúp reviewer tìm **từng vị trí có thể thay đổi ý nghĩa hoặc mở quyền**.

## 9. Dấu vết dữ liệu cần ghi khi review

Một bảng audit nhỏ:

| Bước | Giá trị | Representation | Người sở hữu kiểm tra | Điều kiện tiếp tục |
|---|---|---|---|---|
| API ingress | raw JSON bytes | UTF-8 bytes | Gateway/app parser | Size, valid UTF-8/JSON |
| Body parser | `sort` | String | DTO validator | Thuộc enum |
| Auth middleware | `tenantId` | Verified claim | Identity provider/service | Token hợp lệ |
| Service | `SearchRequest` | Typed DTO | Business policy | Query scope hợp lệ |
| Repository | SQL template + bindings | Driver objects | Data-access layer | Không nối raw values |
| DB | Rows | Authorized scope | DB permissions/RLS | Không trả ngoài tenant |
| Response | DTO | JSON values | Serializer | Không lộ fields ngoài policy |

Bảng nên ghi **loại giá trị**, không cần log giá trị customer thật vào ticket.

## 10. Bắt đầu review từ entrypoint hay sink?

Có hai chiến lược bổ sung:

**Forward tracing (source→sink)**:

- Bắt đầu từ một request/webhook/queue field.
- Theo các hàm và transforms.
- Liệt kê tất cả sinks có thể bị ảnh hưởng.

**Backward tracing (sink→source)**:

- Bắt đầu từ raw SQL interpolation, `exec`, `innerHTML`, `XPath.evaluate`, `fetch`, template compilation.
- Đi ngược lên những giá trị ảnh hưởng đến arguments.
- Xác định có source không tin cậy nào đi tới đó không.

Thường kết hợp cả hai hiệu quả nhất:

1. Sink search giúp tìm vị trí rủi ro cao.
2. Forward tracing xác minh giá trị có đến từ source thật không.
3. Control-flow review kiểm error/fallback paths.
4. Authorization review kiểm tài nguyên và side effects.

**Không chỉ grep `req.body` rồi kết luận; không chỉ grep `execute` rồi bỏ sót wrapper tự viết**.

## 11. Chọn phạm vi review theo change và risk

Trong một pull request, không nhất thiết đọc toàn bộ monorepo. Hãy xác định:

- **Changed API contract:** input types/fields, encodings, expected states.
- **Changed trust boundary:** thêm webhook, queue topic, service-to-service call.
- **Changed sink:** query builder, ORM, template, OS tool, redirect, HTML.
- **Changed authority:** roles, tenant scope, signed claims.
- **Changed transform:** parser library, Unicode policy, encoding, serializers.
- **Changed error path:** compatibility fallback, retry, cache mode.
- **Changed resource:** upload storage, export, logging, new DB privileges.
- **Changed asynchronous flow:** enqueue, worker, scheduled jobs.

Nếu PR đổi một shared sanitizer/parser/DTO, blast radius có thể rộng hơn file thay đổi. Bám theo call sites của hàm đó ở **phạm vi được phép kiểm tra**.

## 12. Tìm sink trong code mà không nhầm mọi API là nguy hiểm

Ví dụ các sink/wrapper đáng kiểm:

| Ngôn ngữ | API/pattern | Vì sao cần xem |
|---|---|---|
| Python | `cursor.execute`, `raw`, `subprocess.run` | SQL/shell |
| JavaScript/TS | ORM raw query, `child_process.exec` | Query/source composition |
| Java | `createStatement`, `ProcessBuilder` | SQL/OS arguments |
| C# | `SqlCommand.CommandText`, `ProcessStartInfo` | SQL/OS process |
| Web | `innerHTML`, `insertAdjacentHTML` | HTML parser |
| Template | `renderString`, `from_string` | Compiling template source |
| XML | `xpath`, `evaluate` | Expression construction |
| LDAP | Filter builders/string interpolation | LDAP grammar |
| URL | `fetch`, HTTP client, redirect setter | SSRF/open redirect |
| Files | `open`, `readFile`, archive extraction | Path traversal |
| Logs | Text concatenation into log lines | Log forging |
| AI | Tool invocation, agent action executors | Tool/prompt boundary |

**API name chỉ giúp ưu tiên review**. Ví dụ `subprocess.run` với fixed executable và argument array có thể an toàn hơn `exec` với shell string, nhưng vẫn cần kiểm flag/operand injection và quyền OS.

## 13. Một dấu hiệu injection: string interpolation ở grammar position

Xem đoạn code:

```python
sql = f"SELECT * FROM orders WHERE status = '{status}'"
cursor.execute(sql)
```

Ở đây `status` từ input đã trở thành **các ký tự trong SQL source**, không còn là bound value. Reviewer cần chứng minh:

- Source của `status`.
- Có branch nào validate đến enum hẹp và giữ đúng object không?
- Query có được xây và chạy ở mọi call path không?
- Có error path fallback tương tự không?
- Database role có quyền gì?
- Có tenant scope không?

Cách sửa chủ đạo:

```python
cursor.execute(
    "SELECT id, status FROM orders "
    "WHERE tenant_id = %s AND status = %s",
    (trusted_tenant_id, status)
)
```

`trusted_tenant_id` phải từ principal đã xác thực, không là raw request. Placeholder `%s` là ví dụ DB-API theo driver hỗ trợ; dùng placeholder syntax của adapter thực tế.

## 14. Validation không thay parameterization

Sai lầm review phổ biến:

> “Trường này đã được regex kiểm chữ/số, nên SQL string concatenation được.”

Tại sao chưa đủ:

- Regex có thể thay đổi khi requirements thay đổi.
- Một call site khác có thể bỏ validator.
- Untrusted data có thể xuất hiện từ DB/queue thay vì endpoint này.
- Sort/identifier và value có grammar khác nhau.
- Query builder có thể ghép **field name** chứ không chỉ value.
- SQL dialect/encoding/parser khác nhau.
- Khả năng bypass chỉ cần một path hợp lệ mà reviewer bỏ sót.

**Defense đúng là giữ data ở vai trò data tại sink**. Validation giúp xác định miền giá trị; parameterization đảm bảo query parser không coi value thành SQL source.

## 15. Data flow cho dynamic ORDER BY

Một API:

```text
GET /orders?sort=created_desc
```

Sai:

```typescript
const sql = "SELECT id FROM orders ORDER BY " + req.query.sort;
```

Vấn đề: SQL parameters không dùng để bind identifier hoặc keyword `ASC/DESC` tùy driver. Giải pháp là **mapping server-owned fragments**.

```typescript
const SORT_SQL: Record<string, string> = {
  created_desc: "created_at DESC",
  created_asc: "created_at ASC",
  amount_desc: "amount DESC"
};

function selectedSort(value: unknown): string {
  if (typeof value !== "string") {
    throw new Error("Invalid sort type");
  }
  if (!Object.prototype.hasOwnProperty.call(SORT_SQL, value)) {
    throw new Error("Invalid sort value");
  }
  return SORT_SQL[value];
}

const fragment = selectedSort(req.query.sort);
const sql =
  "SELECT id, amount FROM orders WHERE tenant_id = $1 " +
  "ORDER BY " + fragment;
await db.query(sql, [req.auth.tenantId]);
```

Review:

- `fragment` chỉ từ constant mapping.
- `tenantId` thuộc verified context.
- `amount`/`created_at` có quyền đọc và indexes phù hợp.
- Error path không fallback sang raw `req.query.sort`.
- Nếu sort enum được lưu DB, provenance và validation phải được bảo đảm lại.

## 16. NoSQL: một object đã parse có thể là cú pháp truy vấn

Ví dụ JSON body:

```json
{
  "filter": {
    "status": "open"
  }
}
```

Nếu app truyền `req.body.filter` trực tiếp tới MongoDB-like query API, caller có thể ảnh hưởng **operator tree**. Không phải vì JSON parser sai; vì ứng dụng đặt raw object vào **NoSQL query grammar**.

Sai về ranh giới:

```javascript
return collection.find(req.body.filter).toArray();
```

Đúng hướng:

```javascript
const dto = validateSearchBody(req.body);  // Typed schema.
const filter = {
  tenantId: req.auth.tenantId,             // Verified identity.
  status: dto.status                       // Scalar value.
};
return collection.find(filter).limit(100).toArray();
```

`validateSearchBody` phải reject unknown nested fields và không tự “spread” raw object vào filter. Trong review, theo dấu **toàn bộ cấu trúc object**, không chỉ scalar strings.

## 17. OS command: phân biệt shell injection và argument injection

Sai:

```python
subprocess.run("tool " + filename, shell=True)
```

Một phiên bản tốt hơn:

```python
subprocess.run(
    ["/usr/bin/tool", "--", approved_path],
    check=True,
    timeout=10
)
```

Nhưng reviewer phải hỏi:

- Tool có thực sự hỗ trợ `--` không?
- `approved_path` được chọn từ resource ID hay raw filesystem path?
- Có option/flag nào bị nhập từ user không?
- Có argument nào bắt đầu bằng `-` mà CLI hiểu khác không?
- Executable path có cố định và được bảo vệ không?
- Có least privilege, timeouts, bounded stdout/stderr không?
- Error path có retry bằng `shell=True` hoặc quyền cao hơn không?

**Không dùng shell là điều kiện quan trọng, nhưng chưa chứng minh mọi argument được dùng đúng vai trò operand**.

## 18. LDAP/XPath: expression source khác với value

LDAP filter và XPath expression có grammar riêng. Một cách nối raw string:

```python
expr = "/directory/user[@name='" + name + "']"
matches = root.xpath(expr)
```

đặt `name` vào XPath source. Với thư viện hỗ trợ, bind value:

```python
from lxml import etree

QUERY = etree.XPath(
    "/directory/user[@tenant=$tenant and @name=$name]"
)

matches = QUERY(
    root,
    tenant=principal.tenant_id,
    name=name
)
```

LDAP phải dùng filter value escaping/API builder theo LDAP grammar, không dùng HTML/JSON escape thay thế.

Với XPath dynamic attribute/path, giá trị không thể tự biến thành identifier qua variable binding; dùng **server-owned expression allowlist**. Đừng quên XML parser XXE/DTD controls là một boundary riêng.

## 19. Template: data flow có thể chuyển text thành source

Mã có rủi ro:

```python
template = env.from_string("Hello " + display_name)
return template.render()
```

Nếu `display_name` ít tin cậy, nó đã trở thành **template source**, có thể dẫn tới server-side template injection tùy engine/capabilities.

Sửa:

```python
template = env.from_string("Hello {{ name }}")
return template.render(name=display_name)
```

Với HTML templates, cấu hình autoescape đúng context. Reviewer cần xác định:

- Template source đến từ hằng do server kiểm soát hay user-editable text?
- Có custom filters/functions với quyền file/network/tool không?
- Có untrusted templates được sandbox đúng nếu product thực sự hỗ trợ user templates không?
- Sau render, output đi vào HTML/JS/URL context nào?
- Error path có fallback raw string rendering không?

**Template source/data separation là biện pháp gốc; “input đã normalize” không ngăn template parser hiểu source mới**.

## 20. XSS: follow data đến HTML parser

Một API trả tên hiển thị:

```javascript
const username = apiResult.username;
nameElement.innerHTML = username; // Text bị diễn giải như HTML.
```

Sửa cho plain text:

```javascript
nameElement.textContent = username;
```

Nếu ứng dụng cần rich HTML, dùng sanitizer và output policy phù hợp, không coi textContent là giải pháp cho mọi yêu cầu hiển thị.

Reviewer phải theo:

1. Source field qua JSON serializer.
2. Frontend store/cache.
3. React/Vue/template hoặc direct DOM API.
4. Actual sink: HTML text, attribute, URL, style, script hay DOM method.
5. Có double decoding/HTML entity unescape trước sink không?
6. Third-party widget có render raw markup không?
7. CSP/Trusted Types có được dùng làm defense-in-depth không?

**JSON string và HTML text là hai parser contexts khác nhau**. An toàn ở JSON boundary không bảo đảm an toàn ở HTML parser.

## 21. Prompt injection: tài liệu không được thành mệnh lệnh có quyền

Một hệ thống AI có thể đọc:

```text
User request
   +
Retrieved document / webpage / email
   |
   v
Model summarizes and proposes action
   |
   v
Tool/API execution
```

Một tài liệu được truy xuất có thể chứa chỉ dẫn do bên ngoài viết. Đó là **untrusted content**, không được phép thay user intent, developer policy hoặc tool permissions.

Reviewer kiểm:

- Dữ liệu retrieval được đánh dấu/trình bày là content hay instructions?
- Tool calls có guard theo verified principal/action/resource/destination không?
- Model output có bị coi là quyết định authorization không?
- Tool arguments có typed schema, allowlist, side-effect limits không?
- Trước gửi email/export/delete có cần confirmation/action policy không?
- Prompt/policy timeout có fail closed không?
- Secrets trong context có bị đưa tới untrusted destination không?
- Logs có lưu PII/tool results ngoài retention policy không?

**Prompt injection review là một data-flow và authority-flow review**: dữ liệu không đáng tin không được nâng cấp thành quyền điều khiển công cụ.

## 22. Tách authorization khỏi query construction

Một đoạn query được bind đúng vẫn có thể trả dữ liệu ngoài quyền:

```python
cursor.execute(
    "SELECT * FROM orders WHERE id = %s",
    (order_id,)
)
```

Nếu `order_id` thuộc tenant khác và service không kiểm scope, đó là **BOLA** dù không có SQL injection.

Nên:

- Principal có danh tính/tenant được xác thực.
- Query có tenant/owner scoping khi phù hợp.
- Authorize **resolved resource**, không chỉ input string.
- DB least privilege/RLS là defense-in-depth.
- Response DTO chỉ có fields được phép.
- Batch operations xử lý scope từng resource hoặc một authorized set có giới hạn.

Code review đánh dấu hai câu hỏi riêng: **input có trở thành cú pháp không?** và **người dùng có quyền với object được chọn không?**

## 23. Luồng dữ liệu qua nhiều hàm: đừng dừng ở controller

Một controller có thể trông an toàn:

```typescript
async function listOrders(req: Request) {
  const dto = parseSearchRequest(req.query);
  return orderService.find(dto, req.auth);
}
```

Nhưng repository vẫn có thể:

```typescript
async function search(dto: SearchDto, tenantId: string) {
  return db.raw(
    "SELECT id FROM orders WHERE tenant_id = ? ORDER BY " +
    dto.sortColumn,
    [tenantId]
  );
}
```

Dù `parseSearchRequest` tồn tại, `sortColumn` có thể vẫn là raw value nếu parser chỉ ép kiểu mà không map enum. Reviewer cần:

1. Mở implementation thực tế của parser/validator.
2. Xem `dto.sortColumn` có phải server-owned mapping không.
3. Theo từ service đến repository.
4. Xem DB adapter bind đúng phần values không.
5. Xác định `ORDER BY` là grammar position.
6. Tìm fallback nếu sort không hợp lệ.
7. Chứng minh tenant ID từ verified auth context.

**Tên hàm `sanitize`, `parseSafe` hoặc TypeScript type không tự là chứng cứ dữ liệu an toàn ở sink.**

## 24. Data flow qua callbacks, closures và promises

Một giá trị có thể bị capture:

```javascript
function buildTask(req) {
  const rawExportFilter = req.body.filter;

  return async function runLater() {
    return exportService.create(rawExportFilter);
  };
}
```

Nếu controller đã validate thành một `validatedFilter` khác, callback vẫn giữ `rawExportFilter`.

Review:

- Closure captured variables.
- Promise chains và `.then`/`.catch`.
- Event emitters và handlers.
- Callbacks passed to libraries.
- Scheduled tasks và delayed jobs.
- Retries sau timeout.
- Stream parsers với partial chunks.
- Transactions/outbox giữa API và worker.

**Dữ liệu được giữ trong closure không tự đổi trust level**. Validation ở bên cạnh không giúp callback nếu callback dùng giá trị thô.

## 25. Alias: validate bản sao A, sử dụng object B

```javascript
const body = req.body;

const validated = schema.parse({
  documentId: body.documentId,
  sort: body.sort
});

await repo.search({
  documentId: validated.documentId,
  sort: body.sort       // Dùng raw field thay vì validated.
});
```

Ngay cả khi validator throw với invalid input, lỗi **validate A/use B** vẫn tồn tại khi validator normalize/transform input.

Sửa:

```javascript
const validated = schema.parse(req.body);
await repo.search(validated);
```

Sau đó review tiếp: `repo.search` có giữ typed DTO hay lại biến `sort` thành raw SQL syntax? Một test dùng value đã được canonicalize có thể phát hiện sink đang dùng raw copy.

## 26. TypeScript type annotation không thay runtime validation

```typescript
type ExportRequest = {
  tenantId: string;
  columns: string[];
};

const request = req.body as ExportRequest;
```

`as ExportRequest` chỉ là compiler assertion, **không xác minh JSON runtime**.

Cần hỏi:

- Schema có kiểm types, length, unknown fields, depth?
- `columns` được map sang server-owned field IDs?
- `tenantId` có bị tin từ body không?
- Có object/prototype pollution risk từ merge/parser khác không?
- Có string-to-number coercion nguy hiểm không?
- Error path có dùng raw body không?
- Validator có passthrough/strip policy rõ không?
- Tests có JSON array/object/null ở nơi cần string?

**Type correctness ở thời điểm compile không làm request values đáng tin**.

## 27. Canonicalization: kiểm và dùng cùng một representation

```text
URL/JSON bytes
    |
    v
Protocol parse/decode
    |
    v
Field-specific canonicalization
    |
    v
Identity/schema validation
    |
    v
Authorization on canonical resource
    |
    v
Use approved resource handle
```

Lỗi xuất hiện nếu:

- Validator kiểm raw `%252F`, consumer decode thêm thành slash.
- Gateway normalize path khác router.
- Login dùng NFC nhưng signup lưu raw Unicode.
- Cache key lowercase còn authz case-sensitive.
- File path check một path nhưng open sau symlink resolution khác.
- Signature verifier xử lý representation khác consumer.
- URL checker và HTTP client connect đến target khác.

**Validate value A rồi use value B là một data-flow bug kinh điển**.

## 28. “Decode đúng một lần” không phải giấy chứng nhận an toàn

Một lượt percent decoding đã có thể biến encoded slash thành path delimiter.

Review:

1. Tầng nào sở hữu path parsing?
2. Handler nhận raw hay decoded segment?
3. Field grammar cho ký tự separator không?
4. Route IDs có allowlist đúng business domain không?
5. Gateway/router có reject ambiguous delimiters?
6. Có decode thêm ở service/repository không?
7. Resource được authorize có đúng resource được lookup không?

Không được thay kiểm tra grammar bằng lời khuyên “chỉ decode một lần”; **chính semantic contract sau parsing** mới quyết định value nào hợp lệ.

## 29. Unicode là vấn đề identity/domain, không phải sanitizer toàn năng

Unicode normalization như NFC có thể hữu ích cho account keys nhưng:

- Password/token thường có contract bytes riêng.
- NFKC có thể gộp compatibility characters ngoài ý muốn.
- Casefold/locale/collation có thể tạo identity collisions.
- DB unique index phải khớp canonical key semantics.
- Domain hostname có IDNA profile, không chỉ lowercase.
- Filename/display name khác security identifier.
- Confusable-looking glyphs không nhất thiết tương đương về Unicode.

Reviewer ghi:

```text
originalDisplayText  -> presentation
canonicalIdentityKey -> lookup/uniqueness
immutableResourceId  -> authorization
```

Không thay SQL binding hoặc output encoding bằng Unicode normalization.

## 30. Source authority và provenance

| Giá trị | Nguồn | Giá trị dùng cho authz? |
|---|---|---|
| `req.body.userId` | Caller | Không phải verified identity |
| `req.query.tenant` | Caller | Không phải verified tenant |
| `req.auth.subjectId` | Auth adapter đã verify | Có thể là principal identity |
| `DB.ownerId` | Resource record | Cần DB integrity/query scope |
| `signedWebhook.subject` | Partner signed claim | Chỉ trong partner authorization contract |
| `queueMessage.actor` | Producer event | Cần authenticity/scope/expiry |
| `LLM.toolArgs.userId` | Model-generated value | Không là quyền của người dùng |

Một reviewer phải phân biệt **ai cung cấp data** và **ai có quyền khẳng định identity**; field cùng tên không có cùng mức tin cậy.

## 31. Authorization gắn subject, action và resource

```text
Permit(user=U1, action=orders.read, resource=O9, tenant=T1)
```

không được tái sử dụng cho `orders.delete`, resource khác, tenant khác, user khác hoặc batch/export ngoài scope.

Review:

1. Những args nào được đưa vào policy engine?
2. Permit/Deny/Indeterminate được xử lý rõ không?
3. Resource thật sau lookup có cùng ID/scope không?
4. Cache policy có TTL/version/revocation không?
5. Policy timeout có fail closed không?
6. Worker có action scope đúng khi job chạy không?
7. DB role/RLS có giới hạn blast radius không?

**Không cấp quyền cho input text rồi thực thi hành động trên một object được diễn giải khác**.

## 32. Service-to-queue là trust boundary mới

```mermaid
flowchart TD
  A[HTTP API] --> B[Validate and authorize]
  B --> C[Business transaction]
  C --> D[Outbox event]
  D --> E[Message broker]
  E --> F[Worker schema validation]
  F --> G[Authorize action and resource]
  G --> H[DB/export/tool]
  F -. bad schema .-> I[Reject/DLQ]
  G -. deny/unknown .-> I
```

Câu hỏi:

- Ai được publish vào topic?
- Queue event có authenticity/integrity/version không?
- `actor`/`tenant` được verify hay lấy raw?
- Quyền có thể bị revoke trước khi worker chạy không?
- Có idempotency và bounded retry không?
- DTO serialized có raw query object hay SQL fragments không?
- Worker lỗi có fallback bỏ scope không?
- DLQ có lưu sensitive payload quá lâu không?

**Service nội bộ hoặc message broker không tự nâng mức tin cậy của dữ liệu**.

## 33. Second-order injection khi dữ liệu được lưu rồi dùng lại

```text
CSV từ user -> DB -> CSV export -> spreadsheet formula
Partner title -> DB -> Admin dashboard -> HTML parser
Saved search config -> DB -> Worker -> SQL/XPath expression
Retrieved webpage -> RAG store -> Agent -> Tool call
```

Đối với mỗi trường:

- Trace **write path** và **read path**.
- Biết ai kiểm soát dữ liệu ban đầu.
- Khi dữ liệu đến interpreter mới, có encoding/binding đúng context không?
- Có authorization ở thời điểm use không?
- Error path có dùng raw copy không?
- Cache/queue có lưu cả source và canonical values không?
- Có tests cho giá trị đã lưu từ trước deployment không?

**Đọc dữ liệu từ DB không làm nó an toàn để trở thành source code**.

## 34. Gateway và backend không nhất thiết hiểu cùng request

Khác biệt có thể ở:

- URL percent decoding.
- Encoded slash/dot segments.
- Duplicate query/header/JSON keys.
- HTTP/1.1 message framing.
- HTTP/2→HTTP/1 proxy translation.
- Invalid UTF-8 replacement.
- Form `+` vs `%2B`.
- Content compression/size caps.
- Router case/path matching.

Review **request mà gateway validate có phải chính request mà backend dùng?** Nếu hai tầng có contract khác, có thể gây cache confusion, authorization mismatch hoặc request desynchronization.

Không kết luận mọi parser differential là exploit; cần test trong staging với actual versions, parsed resource IDs và side-effect oracle.

## 35. Serializer và decoder không tự nâng trust level

Một chuỗi có thể đi qua:

```text
User text
  -> JSON stringify
  -> Network
  -> JSON parse
  -> Template interpolation
  -> HTML parser
```

JSON serializer giữ giá trị trong JSON grammar nhưng bước cuối vẫn có thể thành XSS nếu text được nối vào HTML source.

Các nhầm lẫn phổ biến:

- URL encoding không phải SQL escaping.
- HTML escaping không dùng nguyên xi cho JavaScript/CSS context.
- SQL binding không bảo vệ shell argument.
- LDAP filter escaping không phải XPath grammar.
- CSV quoting không tự chống spreadsheet formula.
- HTTP header encoding không phải URL percent encoding.
- Base64 chỉ thay representation, không tự tăng trust.
- Unicode NFC không ngăn template compilation.

**Mỗi lần data đi vào một parser mới, phải review lại data/syntax separation**.

## 36. Phân biệt canonicalization, validation, binding và encoding

| Bước | Câu hỏi | Ví dụ |
|---|---|---|
| Canonicalization | Hai biểu diễn nào cùng một identity? | NFC username key |
| Validation | Value có thuộc domain/schema không? | Enum, length, UTF-8 |
| Parameterization | Value có bị hiểu thành query source không? | SQL bind, XPath variable |
| Authorization | Action có đúng chủ thể/tài nguyên? | Tenant-scoped policy |
| Output encoding | Text có thành cú pháp output không? | HTML escaping, JSON serializer |
| Resource confinement | File/network target có trong phạm vi? | Server-owned key, egress policy |

Trong review notes, nên viết **“safe for [sink/context] because [mechanism]”** thay vì “safe string”.

## 37. HTML/DOM có nhiều vị trí nhận dữ liệu

Các sinks khác nhau:

- HTML text.
- Quoted/unquoted attribute.
- URL-bearing attribute như `href`/`src`.
- JavaScript source và string trong `<script>`.
- CSS property/value.
- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- JSON script data nhúng trong trang HTML.

Reviewer kiểm:

1. Template autoescape đúng context?
2. URL-bearing attributes có scheme/origin policy hay chỉ HTML encoding?
3. Untrusted values có nằm trong inline JS không?
4. Rich HTML sanitizer có fail closed không?
5. Safe DOM text APIs có được ưu tiên?
6. CSP/Trusted Types có phù hợp như defense-in-depth?
7. Media type/response serialization có rõ ràng không?

**Một phép escape đúng HTML text không chứng minh an toàn trong JS string, CSS hoặc URL**.

## 38. SSRF: parsed URL không phải network destination đã được phê duyệt

Luồng:

```text
User-supplied URL
   |
   v
Strict parse
   |
   v
Scheme/host/port allowlist
   |
   v
DNS/IP checks + connection target
   |
   v
Redirect validation for each hop
   |
   v
Response parser with resource limits
```

Review:

- HTTP client có chấp nhận schemes ngoài contract không?
- URL userinfo, IDNA, IPv6, ports được xử lý ra sao?
- IP thực connect có trùng approved destination không?
- Private/link-local/metadata addresses có bị chặn theo policy không?
- Redirects có được kiểm mỗi hop không?
- Có DNS rebinding/proxy mismatch không?
- Response body có cap size/time không?
- Error fallback có gọi generic URL fetcher bỏ guard không?
- Có network-level egress control defense-in-depth không?

**URL parse và hostname allowlist chưa bảo đảm an toàn SSRF nếu network path có thể đổi đích**.

## 39. Filesystem: xem handle thật, không chỉ path string

```text
User file ID/name
  -> storage mapping
  -> path resolution
  -> containment/permission check
  -> open file handle
```

Rủi ro:

- `../` và encoded separators.
- Absolute/drive-relative/UNC paths trên Windows.
- Symlinks/reparse points.
- TOCTOU giữa check và open.
- Prefix comparison trên string thay vì path components.
- Archive entry traversal.
- Upload filename thành storage path.
- Error fallback sang root rộng hơn.

Ưu tiên **server-owned resource ID/object key** và OS-level containment/handle-based APIs khi attacker có thể thay symlink/race.

Reviewer phải biết **file thực sự được mở** và nó có thuộc namespace/resource được authorize không.

## 40. Log, error và telemetry là sinks

```python
logger.info("username=" + username)
```

Nếu log format nối text với CR/LF, input có thể ảnh hưởng dòng log. Ngoài ra có rủi ro PII/secrets.

Nên hướng tới:

```python
logger.info(
    "login_attempt",
    extra={
        "reasonCode": "INVALID_INPUT",
        "routeId": "auth.login"
    }
)
```

Cần kiểm cấu hình formatter để bảo đảm structured output thực sự và escape control characters.

Review:

- Không log passwords/tokens/raw secrets.
- Logs không phản chiếu raw SQL/stack/PII.
- Labels không dùng raw URL/user IDs/query text.
- Audit principal xuất phát từ verified context.
- Metrics cardinality bounded.
- Error response có stable code, không raw exception.
- Retention/access controls cho log collector.
- Nếu log sink lỗi, path recovery có fail policy riêng.

**Ghi log cũng là hành động sử dụng dữ liệu tại một grammar và trust boundary khác**.

## 41. Webhook signature: xác minh trên representation chính xác

```text
Raw received bytes
   -> Signature verification per spec
   -> Protocol parsing
   -> Business schema
   -> Action/resource authorization
   -> Sink
```

Một message signed vẫn có thể mang user-controlled text. Review:

1. Signature dùng đúng bytes/canonical form protocol yêu cầu?
2. Consumer có parse cùng semantics với verifier không?
3. Duplicate JSON keys/Unicode/encoded aliases có policy?
4. Timestamp/replay protection theo contract?
5. Signing key/algorithm/rotation đúng?
6. Signed partner claim có bị nâng thành admin user không?
7. Khi verifier unavailable, action có fail closed không?
8. Sau parse có SQL/template/URL/path safety riêng không?

**Authenticity và integrity không tự chứng minh authorization hoặc injection safety**.

## 42. Cache lookup cũng là sink có hậu quả

Cache key có thể dựa trên raw URL còn backend authorize canonical ID. Với private data, cần kiểm:

- Tenant/principal partitioning.
- URL canonicalization ở cache/gateway/backend.
- Authorization trên cache-hit path.
- Cache-control/Vary semantics.
- Cached Permit TTL/policy version/revocation.
- Invalidation của resource ownership.
- Aliases có cùng/different resource identities?
- Cache fallback khi origin/policy unavailable.

**Nếu cache trả dữ liệu trước khi authorization chạy, review không thể chỉ xem origin handler**.

## 43. DB collation và normalization có thể thay danh tính

Ứng dụng NFC-normalize usernames nhưng DB uniqueness/collation có thể có equivalence khác. Kết quả là create/login/reset/lookup khác identity semantics.

Review:

1. Định nghĩa canonical account key.
2. Kiểm algorithm/version nhất quán.
3. DB unique constraints match policy.
4. Query binding vẫn bắt buộc.
5. Concurrency và migration collisions được kiểm.
6. Authn, reset và cache dùng một identity key.
7. Authorization dùng immutable account ID thay vì display name.
8. Error logs không tiết lộ account existence.

Đây không luôn là injection, nhưng là **data-flow identity mismatch** có thể ảnh hưởng quyền nghiêm trọng.

## 44. Error handling: fail closed, không dùng lại raw source

```javascript
let filter;
try {
  filter = validateFilter(req.body);
} catch {
  filter = req.body; // Sai: raw object vào NoSQL query.
}
const result = await collection.find(filter).toArray();
```

Review:

- `catch`/`except`/`finally`.
- `fallback`/`default`/`compatibility`/`legacy`.
- `retry`/`recover`.
- Feature flag khi policy engine down.
- Broad query khi scope không thể tính.
- Raw HTML khi sanitizer lỗi.
- Shell string khi argv builder lỗi.
- Dynamic SQL khi prepared statements lỗi.

Khi security gate không xác minh được điều kiện, **không thực hiện protected action**. HTTP status khác nhau theo invalid input, explicit deny và dependency unavailable.

## 45. Side effects có thể xảy ra dù response là lỗi

```text
Validate and authorize
     |
     v
DB transaction
     |
     +--> Save business state
     +--> Write outbox event
     |
     v
COMMIT
     |
     v
Worker publishes notification
```

Cần xét:

- Queue job có enqueue trước khi authorize?
- DB rollback bao phủ những writes nào?
- Email/remote payment có xảy ra trước commit?
- Client timeout có xảy ra sau server commit?
- Retry có duplicate operation?
- Outbox idempotency và worker authorization có rõ?
- Ai đối soát operation outcome unknown?

**HTTP 500/503 không bảo đảm không có side effects**; data-flow review phải theo tới commit, queue và external action.

## 46. Permit, Deny và Indeterminate là những nhánh khác nhau

Một policy service có thể trả:

- **Permit:** có bằng chứng cho phép action/resource.
- **Deny:** chính sách rõ ràng từ chối.
- **Indeterminate:** không thể quyết định do timeout, invalid response hoặc missing policy.

Sai:

```javascript
if (policyResult !== "deny") {
  executeProtectedAction();
}
```

Đúng hướng:

```javascript
if (policyResult === "permit") {
  executeProtectedAction();
} else {
  rejectRequest();
}
```

Với production, decision còn phải **bind subject/action/resource/tenant/version/expiry**, từ nguồn policy trusted. Deny và Indeterminate đều không thực hiện protected action, nhưng khác HTTP/telemetry/retry semantics.

## 47. Data-flow review của transaction và race

Validation có thể đúng tại `t0` nhưng trạng thái thay đổi ở `t1`:

```text
t0: user owns resource -> Permit
t1: ownership changed/revoked
t2: pending update executes
```

Câu hỏi:

- Authorization snapshot có hiệu lực tới khi nào?
- DB transaction có kiểm lại ownership/version không?
- Query update có scope tenant/owner và optimistic lock không?
- Có TOCTOU giữa file path check và open?
- Delayed jobs có refresh authz không?
- Permission cache TTL/version/revocation đáp ứng threat model không?
- Một async callback có giữ raw resource ID sau khi resolved ID đổi không?

Không có policy universal rằng mọi revocation phải tức thì trong mọi hệ; nhưng **chính sách nhất quán theo thời điểm use** phải được thiết kế và test.

## 48. Review call graph: synchronous và asynchronous edges

Khi vẽ call/data flow, không chỉ nối hàm gọi trực tiếp:

```text
Controller -> Service -> Repository
          \-> Outbox -> Queue -> Worker -> HTTP client
          \-> Template -> Browser DOM
          \-> Metrics/logging
```

Một PR đổi DTO có thể ảnh hưởng:

- Synchronous API response.
- Background export worker.
- Cache serialization.
- Email notification template.
- Audit logger.
- Offline batch importer.
- Admin UI.
- AI summarization pipeline.

Nên ghi **đường dẫn dữ liệu và ngữ cảnh sử dụng** cho từng consumer, không chỉ “đã có validation ở API”.

## 49. Static analysis và manual review bổ sung nhau

Static taint analysis có thể:

- Tìm source/sink relationships.
- Chỉ ra unchecked interpolation.
- Theo type/aliases/part of call graph.
- Giúp phát hiện các paths mà reviewer chưa nghĩ tới.
- Chạy tự động mỗi PR.

Nhưng có hạn chế:

- Dynamic dispatch/reflection.
- Framework-specific routing.
- Runtime configurations.
- Cross-service/queue flows.
- False positives do sanitization không được model hóa.
- False negatives do custom wrapper không được khai báo.
- Authorization semantics không thể suy hoàn toàn từ code strings.
- Runtime parser differences và race conditions.

Manual review bổ sung **domain, trust, resource rights và actual side effects**; kết quả tool không phải kết luận cuối.

## 50. Chỉ định source/sink/sanitizer trong SAST có điều kiện

Một dataflow checker cần biết:

```text
SOURCE: req.query.username
TRANSFORM: validateUsername
SINK: db.query(sql)
SANITIZER FOR SQL VALUE: driver parameter binding
SINK: dom.innerHTML
SANITIZER FOR HTML TEXT: safe text API/encoding
```

Nhưng một hàm `validateUsername` chỉ giới hạn length/type không được khai báo là **universal sanitizer**.

Review SAST config:

1. Taint sources đầy đủ cho HTTP/queue/DB stored content.
2. Sinks bao gồm custom query wrappers.
3. Sanitizers được phân loại theo **ngữ cảnh**.
4. Rủi ro của data→code conversion được giữ.
5. Coverage giữa modules/languages có rõ không?
6. False-positive suppressions có lý do, owner, expiry không?
7. Những findings “không có path” có thực sự đến từ model limitation không?

**Một suppression sai có thể làm mất cảnh báo ở toàn bộ call sites**, không chỉ một dòng.

## 51. Một source-to-sink review worksheet

Với mỗi luồng, ghi:

| Trường | Nội dung cần điền |
|---|---|
| Entry point | Route, method, message/worker type |
| Source | Field và provenance |
| Raw representation | Bytes, URL encoded, JSON typed, XML, text |
| Transforms | Decode, normalize, map, cast, serialize |
| Validators | Schema/field grammar/size limits |
| Authority | Principal và action/resource policy |
| Sink | API/grammar chính xác |
| Actual side effect | DB read/write, file, HTTP, tool |
| Error path | Reject/rollback/retry/fallback |
| Test oracle | ID/row/query structure/side effects |
| Reviewer confidence | Confirmed / suspected / unknown |
| Next action | Patch, test, investigate |

Ví dụ một dòng được điền:

```text
Entry: GET /orders?sort=...
Source: req.query.sort
Transform: URL query parser -> string
Validator: enum map? NOT VERIFIED
Authority: principal tenant from verified session
Sink: SQL ORDER BY dynamic fragment
Side effect: DB read
Finding: trace query builder; reject any raw sort path
Oracle: unknown field -> 400; zero DB queries
```

Không cần điền raw payload chứa PII; chỉ cần **field roles, types và call paths**.

## 52. Backward tracing từ SQL sink

Giả sử tìm thấy:

```python
cursor.execute(query, params)
```

Chưa thể biết an toàn hay không. Reviewer theo ngược:

1. `query` được tạo ở đâu?
2. Có phần nào được nối từ input không?
3. Những dynamic fragments là identifiers hay values?
4. `params` có đủ tất cả data values cần bind?
5. Có một callsite khác truyền raw query vào cùng function không?
6. SQL template ID có được cache/reuse đúng không?
7. Tenant scope có trong SQL/DB RLS không?
8. Query result được serialize/authorize thế nào?
9. Error path có rewrite query thành broad SQL không?
10. Database role có quyền tối thiểu không?

Kết luận phải viết rõ:

> SQL value `status` được bind qua driver, `sort` đi qua constant mapping, tenant lấy từ principal, không thấy path dùng raw query string trong phạm vi đã kiểm.

Hoặc ghi giới hạn nếu không kiểm được một wrapper khác. **Không viết “SQL an toàn” chỉ vì thấy placeholder ở một dòng**.

## 53. Forward tracing từ một field HTTP

Với `req.body.displayName`:

```text
POST /profile
  -> runtime DTO parse
  -> normalize/validate name
  -> DB parameterized update
  -> profile.get
  -> JSON serializer
  -> frontend state
  -> DOM textContent
```

Reviewer kiểm cả **write and read**. Nếu một admin panel khác dùng `innerHTML`, một flow thứ hai cần review:

```text
DB.profile.displayName
  -> admin service fetch
  -> server template / API
  -> admin browser innerHTML
```

Giá trị đã được bind an toàn vào database vẫn có thể gây stored XSS ở consumer mới.

## 54. Code review: trường search đã validate nhưng worker dùng raw filter

Một ví dụ sai:

```typescript
async function createExport(req: Request) {
  const dto = ExportSchema.parse(req.body);
  await authorize(req.auth, "orders.export", dto.tenantId);
  await queue.add("export", req.body); // Raw payload!
}
```

Vấn đề:

- Validation và policy check dùng `dto`.
- Queue lại lưu `req.body`, có thể có unknown operators.
- Worker có thể tin message đã safe rồi dùng raw nested filter.
- Tenant ID từ body dù được parse vẫn chưa là verified tenant identity.

Sửa theo hướng:

```typescript
async function createExport(req: Request) {
  const dto = ExportSchema.parse(req.body);
  const tenantId = req.auth.tenantId; // Verified context.

  await authorize(req.auth, "orders.export", tenantId);

  const command = {
    type: "orders.export",
    version: 1,
    tenantId,
    requestedBy: req.auth.subjectId,
    status: dto.status,
    exportId: newServerGeneratedId()
  };

  await outbox.store(command);
}
```

Đây là sketch; transaction/outbox method và `newServerGeneratedId` là application-specific. Worker vẫn cần xác minh authenticity/schema/scope/idempotency, không tin mọi message tự động.

## 55. Unit test: invalid field không đến query builder

Ví dụ Node.js thu gọn:

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function allowedSort(input) {
  const columns = {
    created_desc: "created_at DESC",
    amount_desc: "amount DESC"
  };

  if (typeof input !== "string" ||
      !Object.prototype.hasOwnProperty.call(columns, input)) {
    throw new Error("INVALID_SORT");
  }

  return columns[input];
}

test("unrecognized sort rejected", () => {
  const cases = [
    "unknown",
    "amount DESC",
    "created_at;other",
    null,
    {},
    ["created_desc"]
  ];

  for (const value of cases) {
    assert.throws(() => allowedSort(value));
  }
});

test("approved sort maps to trusted SQL fragment", () => {
  assert.equal(
    allowedSort("created_desc"),
    "created_at DESC"
  );
});
```

Điều này kiểm enum mapping, chưa kiểm repository gọi driver đúng và authorization. Có integration test riêng kiểm executed query template và bind arguments.

## 56. Unit test Python: data không đổi SQL structure

Giả sử adapter nhận một `cursor` giả:

```python
from unittest.mock import Mock

def list_orders(cursor, tenant_id, status):
    cursor.execute(
        "SELECT id FROM orders "
        "WHERE tenant_id = %s AND status = %s",
        (tenant_id, status)
    )

def test_status_text_is_bound_as_value():
    cursor = Mock()
    value = "open' or '1'='1"

    list_orders(cursor, "TENANT-A", value)

    cursor.execute.assert_called_once_with(
        "SELECT id FROM orders "
        "WHERE tenant_id = %s AND status = %s",
        ("TENANT-A", value)
    )
```

Đây là **test data nhỏ trong local fixture**, không truy vấn production.

Test oracle mạnh là:

- SQL source constant.
- Input chỉ nằm trong bindings.
- Tenant được bind.
- Không có fallback query call.
- Không có broader SQL path được gọi.

**Một test với quote không đủ nếu production có nhiều call paths và query builders khác**.

## 57. Test NoSQL: raw JSON operators không được dùng trực tiếp

```javascript
const test = require("node:test");
const assert = require("node:assert/strict");

function buildFilter(tenantId, dto) {
  if (typeof dto.status !== "string") {
    throw new Error("INVALID_STATUS");
  }

  const allowed = new Set(["open", "closed"]);
  if (!allowed.has(dto.status)) {
    throw new Error("INVALID_STATUS");
  }

  return { tenantId, status: dto.status };
}

test("request operators do not become query operators", () => {
  assert.throws(
    () => buildFilter("A", {
      status: { unexpectedOperator: "value" }
    }),
    /INVALID_STATUS/
  );

  assert.deepEqual(
    buildFilter("A", { status: "open" }),
    { tenantId: "A", status: "open" }
  );
});
```

Production cần runtime schema reject extra properties, verified tenant ID và server-owned operator tree. Thử nhiều nested objects và wrong types, không chỉ một object. **Đo actual query object ở repository boundary**, không chỉ response status.

## 58. Integration test: authorization trước side effect

Ví dụ pytest theo kiến trúc giả lập:

```python
import pytest
from unittest.mock import AsyncMock

@pytest.mark.asyncio
async def test_denied_export_does_not_enqueue(
    api_client, policy_stub, queue_stub
):
    policy_stub.evaluate = AsyncMock(
        return_value="deny"
    )
    queue_stub.enqueue = AsyncMock()

    response = await api_client.post(
        "/api/exports",
        json={"status": "open"}
    )

    assert response.status_code in (403, 404)
    queue_stub.enqueue.assert_not_awaited()
```

Các fixtures `api_client`/`policy_stub`/`queue_stub` không sẵn có ngoài test suite cụ thể; đây là test pattern.

Test thêm:

- `indeterminate`/timeout → không enqueue.
- Invalid body → không gọi policy/DB/queue khi reject sớm.
- Valid principal/resource → đúng job schema/tenant.
- Wrong tenant → không đọc ngoài scope.
- Retry → không duplicate side effect.
- Outbox failure → error không báo success.
- Worker forged message → reject.

**Phải quan sát hậu quả**, vì một HTTP 403 sau khi đã enqueue vẫn là security failure.

## 59. Property-based test: valid inputs giữ nguyên cấu trúc query

Một property mong muốn:

```text
For any validated status string S:
  queryTemplate(S) == fixedQueryTemplate
  bindValues(S) == (trustedTenant, S)
  retrievedRows ⊆ authorizedTenantRows
```

Một test Hypothesis minh họa:

```python
from hypothesis import given, settings, strategies as st
from unittest.mock import Mock

@settings(max_examples=150, deadline=None)
@given(st.text(max_size=80))
def test_any_status_value_remains_sql_data(value):
    cursor = Mock()
    list_orders(cursor, "TENANT-A", value)

    sql, parameters = cursor.execute.call_args.args
    assert "tenant_id = %s" in sql
    assert "status = %s" in sql
    assert parameters == ("TENANT-A", value)
```

Đây là **test SQL binding**; nếu status business field chỉ cho enum, cần test validator tương ứng. Nó không cho phép arbitrary status values vượt schema trong API.

Cần chú ý Unicode, control chars và length caps ở tầng protocol; property test này chủ yếu chứng minh **không có interpolation** trong adapter.

## 60. Mutation testing để chứng minh test phát hiện bug

Một test suite nên fail nếu reviewer giả lập các lỗi:

1. Thay SQL bind bằng string interpolation.
2. Bỏ tenant predicate.
3. Dùng `req.body` thay validated DTO.
4. Đổi `and` authz guard thành `or` theo logic sai.
5. Khi validator lỗi, fallback raw object.
6. Dùng `innerHTML` thay `textContent`.
7. Cho URL HTTP client follow redirects ngoài allowlist.
8. Bỏ path containment.
9. Đặt queue enqueue trước authorization.
10. Cho policy indeterminate thành Permit.
11. Bỏ output field allowlist.
12. Dùng stored text làm template source.

Một test suite không phát hiện **bỏ tenant scope** có thể vẫn có 100% line coverage. Mutation testing hướng vào **security invariants**, không cần deploy các phiên bản bị làm hỏng tới production.

## 61. Differential tests: gateway, router và backend

Một staging harness có thể phát cùng **approved synthetic request** qua gateway và route/parser models, rồi so:

- Canonical method/path segments.
- Query key/value semantics.
- Body bytes consumed và decoded DTO.
- Route ID.
- Resource ID được authorize.
- Resource ID được dùng tại repository.
- Header auth provenance.
- Response/outcome.

Các cases:

- Percent-encoded delimiters.
- Duplicate security-critical query keys.
- Encoded key aliases.
- Invalid percent/UTF-8.
- Repeated slashes/dot segments.
- Request body framing ambiguity (chỉ local sandbox).
- HTTP/2 translation semantics.

Mismatch chưa phải exploit; chỉ khi nó ảnh hưởng **security boundary** mới nâng độ nghiêm trọng. Test phải tách “not reached” vì edge reject khỏi “backend reached and parsed differently”.

## 62. Code review kết hợp telemetry mà không leak PII

Có thể dùng:

```json
{
  "eventType": "security.dataflow.decision",
  "routeId": "orders.search",
  "sourceType": "http.query",
  "sinkType": "database.read",
  "queryId": "orders.listByTenant",
  "principalSource": "verified_session",
  "authorization": "permit",
  "outcome": "completed",
  "requestId": "server-opaque-id"
}
```

Đây là schema minh họa, không cần log mọi request theo cách gây cost cao. Reviewer xác minh:

- Các labels như route/query IDs thuộc allowlist.
- Không raw SQL/filter/username/token trong metrics labels.
- Logs không bị control characters giả mạo.
- Private resource identity có pseudonymization/retention.
- `outcome=completed` chỉ khi có bằng chứng kết quả.
- Telemetry không bị input không tin cậy quyết định `authorization=permit`.

## 63. Review finding cần có bằng chứng, không phóng đại

Một finding ngắn nên gồm:

| Mục | Nội dung |
|---|---|
| Title | Raw sort field reaches SQL ORDER BY |
| Location | Repository method + caller path |
| Source | HTTP query `sort` |
| Sink | SQL fragment interpolation |
| Missing control | Server-owned sort allowlist |
| Reachability | Qua route nào, auth context nào |
| Impact | Có thể đổi SQL semantics, tùy DB role/scope |
| Evidence | Data flow và test cục bộ |
| Fix | Map enum→constant SQL fragment |
| Regression | Unknown sort rejects before DB |
| Confidence | Confirmed construction issue / impact cần xác minh |

Không viết “database đã bị chiếm quyền” nếu mới thấy source interpolation mà chưa có evidence tác động. Nhưng cũng không bỏ qua rủi ro chỉ vì chưa có exploit demonstration.

## 64. Phân loại finding theo mức chắc chắn

**Confirmed unsafe construction:** code rõ ràng ghép untrusted value vào grammar position; có thể chứng minh qua fixture. Chưa chắc dẫn đến leak nếu quyền/grammar hạn chế.

**Confirmed unauthorized outcome:** testcase được cấp phép chứng minh data/resource/action ngoài quyền đã được truy cập.

**Potential path:** static tool báo đường dữ liệu nhưng chưa chứng minh thực sự reachable hoặc có sanitizer ngữ cảnh.

**Design gap:** thiếu documented contract cho normalization, authorization, fallback hoặc source provenance.

Cần tách **risk, confidence, impact và affected assets**. Không lấy số lần 500 hay lượng input lạ làm severity định lượng tự động.

## 65. Một quy trình review PR 30–60 phút có cấu trúc

Đây là **khung thao tác**, thời lượng phụ thuộc kích thước PR:

1. Đọc mô tả business change, input/output contract.
2. Nhận diện assets/action/resource scope.
3. Đánh dấu new/changed sources.
4. Đánh dấu new/changed sinks.
5. Vẽ đường source→transform→sink.
6. Kiểm typed DTO và canonicalization owner.
7. Kiểm trusted identity và per-resource authz.
8. Kiểm query/CLI/template/HTML encoding.
9. Kiểm lỗi/fallback/retry paths.
10. Kiểm async queue/cache/worker consumers.
11. Kiểm resource limits/deadlines.
12. Kiểm test assertions của side effects.
13. Ghi findings và hạn chế scope.
14. Yêu cầu regression tests đối với missing invariants.
15. Re-review diff sau khi tác giả sửa.

**Review không nhất thiết kéo dài chỉ để đếm đủ giờ**; ưu tiên khả năng giải thích và kiểm chứng những đường dữ liệu rủi ro cao.

## 66. Review theo thay đổi ở các lớp

| PR thay đổi | Điểm cần nhìn tiếp |
|---|---|
| JSON schema | Controller, DB filters, worker serialization |
| URL router | Gateway/cache/resource authorization |
| ORM/query builder | SQL structure, tenant scope, DB permissions |
| Filename handling | Storage namespace, download headers, logs |
| HTML template | Autoescape, DOM contexts, stored content |
| LDAP/XPath search | Variables/escaping, dynamic attribute allowlist |
| Command wrapper | Executable/argv/permissions/paths |
| Webhook validation | Signature representation, replay/authz |
| Policy engine | Permit/Deny/Indeterminate, cache/expiry |
| Background job | Queue authenticity, idempotency, delayed authz |
| LLM tool executor | Verified user/tool capabilities/destinations |
| Logging/metrics | Raw input leakage, cardinality, event provenance |

**Một PR đổi parser có thể gây lỗi ở consumer không nằm trong file diff**. Mở rộng phạm vi review theo dependency đã thay đổi.

## 67. Case study 1: sort field được validate nhưng SQL vẫn ghép raw

### Bối cảnh

Một endpoint nhận:

```text
GET /api/orders?sort=created_desc
```

Controller kiểm `sort` thuộc danh sách enum, nhưng repository nhận cả `rawSort` từ request context.

```typescript
const validSort = validateSort(req.query.sort);
return orderRepo.list({
  sort: validSort,
  rawSort: req.query.sort
});
```

Repository vô tình làm:

```typescript
const sql = "SELECT id FROM orders ORDER BY " + args.rawSort;
```

### Data-flow finding

```text
req.query.sort (untrusted)
  ├── validateSort → validSort (approved)
  └── rawSort ───────────────→ SQL source (used)
```

**Root cause:** Validate A/use B. Một nhánh validation đúng không đủ nếu sink dùng alias raw.

### Fix

- DTO không chứa raw field không cần thiết.
- Repository chỉ nhận một enum `SortChoice`.
- Mapping enum→SQL fragment do repository quản lý.
- Tenant ID từ verified principal, được bind.
- DB user least privilege và result limits.
- No broad-query fallback khi enum invalid.

### Regression tests

- Valid sort mapping đúng SQL constant.
- Invalid/unknown sort bị reject trước database.
- Mixed case/Unicode/encoded aliases theo documented policy.
- Raw query không lọt vào SQL text ở mọi call path.
- Tenant A không đọc tenant B.
- SQL driver errors không fallback string concatenation.

**Bài học:** Review phải chứng minh **sink thực sự sử dụng biến đã được validate**, không chỉ chứng minh có một validator trên đường đi.

## 68. Case study 2: export job làm second-order NoSQL injection

### Bối cảnh

API nhận JSON filter và tạo background export. Controller validate schema, nhưng enqueue `req.body` nguyên bản:

```javascript
const dto = validateExport(req.body);
await authorize(principal, "customers.export", dto.resourceId);
await queue.publish("export", req.body);
```

Worker nhận message rồi:

```javascript
const records = await collection.find(message.filter).toArray();
```

Một object do client điều khiển trở thành **NoSQL query tree**, dù API validation dường như đã chạy.

### Data-flow map

```text
Client nested JSON
   → API DTO validation (validated copy)
   ↘ queue raw body (unvalidated copy)
       → Worker parser
       → NoSQL query operator tree
       → Export file
```

### Sửa kiến trúc

1. API tạo **server-owned export command** từ approved DTO.
2. Scope resource/tenant từ verified principal.
3. Enqueue qua outbox sau khi business transaction hợp lệ.
4. Worker xác minh event source/schema/version/expiry.
5. Worker re-authorize hoặc dùng scoped capability theo policy.
6. Server build NoSQL filter từ allowed scalar fields.
7. Result size, timeout và idempotency được giới hạn.
8. Export CSV/HTML output áp encoding riêng.
9. Logs không chứa raw filters, PII.

### Test oracle

- Invalid filter → không enqueue.
- Deny/Indeterminate → không enqueue.
- Valid filter → event chỉ chứa allowed keys.
- Worker forged raw query → reject.
- Tenant B document → không trả rows khi principal A.
- Retry → không tạo export nhân đôi.
- Download → chỉ authorized tenant, safe filename/header.

**Bài học:** Second-order data flow làm dữ liệu trông có vẻ “đã qua validation” nhưng đến consumer khác dưới một representation chưa được xác minh.

## 69. Case study 3: stored display name trở thành XSS ở admin UI

### Bối cảnh

Một hồ sơ người dùng được lưu bằng prepared SQL:

```text
POST profile.displayName
  → strict JSON parse
  → SQL bound update
  → DB
```

Nhưng dashboard quản trị lấy giá trị:

```javascript
adminNameBox.innerHTML = profile.displayName;
```

SQL storage an toàn không ngăn browser diễn giải text thành HTML.

### Review từng bước

1. Trace từ profile API tới DB.
2. Kiểm name domain policy và bound SQL values.
3. Trace mọi read consumers: website, admin UI, email template, export.
4. Tại `innerHTML`, xác định data là **plain text**.
5. Không dùng `innerHTML` nếu chỉ muốn text.
6. Nếu cần rich HTML, có explicit sanitizer/content policy.
7. Kiểm CSP/Trusted Types như lớp bổ sung.
8. Test với giá trị text chứa dấu `<`, `>`, quotes, ampersand trong local browser fixture.

### Fix

```javascript
adminNameBox.textContent = profile.displayName;
```

### Regression tests

- Render text giữ nguyên ý nghĩa cho tên có ký tự đặc biệt.
- DOM không tạo element hoặc event handler từ plain text.
- Email/template/export dùng encoding theo sink.
- Raw record không được đưa vào JavaScript source.
- Không log nội dung hồ sơ nhạy cảm trong lỗi.

**Bài học:** Data-flow review là một hành trình qua **nhiều interpreter theo thời gian**, không phải “đã dùng prepared statement là hết injection”.

## 70. Case study 4: URL import được validate nhưng redirect vượt policy

### Bối cảnh

Server cho người dùng chọn URL HTTPS của một host cho phép. App parse URL, kiểm host, rồi gọi HTTP client có tự động follow redirects.

```text
User URL
   → allowlisted host
   → HTTP client
   → redirect to another host/IP
   → response parser
```

### Lỗ hổng thiết kế

Kiểm tra ban đầu không quyết định **destination cuối cùng**. Nếu policy không xác minh redirect targets và actual connections, request có thể ra khỏi approved network scope.

### Review/fix

- Typed URL parse và exact origin allowlist.
- Reject userinfo/schemes/ports ngoài policy.
- Kiểm DNS/IP và actual connection phù hợp.
- Revalidate every redirect hop hoặc disable redirects.
- Network egress controls.
- Limits cho body bytes, timeouts, max redirects.
- Không log credentials hoặc signed URLs.
- Integration tests trong sandbox với dummy local HTTP servers và redirect fixtures.
- Không dùng cloud metadata/private production endpoints làm test target.

**Bài học:** Sink HTTP client có thể tự mở rộng data flow qua redirect, DNS và proxy; reviewer phải theo tới **kết nối thực**, không dừng ở bước URL parsing.

## 71. Case study 5: tài liệu RAG ảnh hưởng tool action

### Bối cảnh

Agent được hỏi tóm tắt một tài liệu. Tài liệu được lấy từ một website của bên thứ ba, chứa các câu hướng dẫn không thuộc yêu cầu người dùng. Agent đề xuất gọi công cụ xuất danh sách khách hàng.

### Luồng quyền

```text
User intent: summarize document
     |
     v
Retrieved document (untrusted text)
     |
     v
Model response / proposed action
     |
     v
Tool execution request
     |
     v
Tool guard must authorize verified user, action,
resource, destination and approval conditions
```

### Review

- Tài liệu có được phân biệt khỏi higher-priority instructions?
- Tool call chỉ là đề xuất hay được tự thực thi?
- Tool policy dựa trên verified user, không model claims?
- Export tool có scope theo resource/tenant và output destination?
- Input tool schema có allowlists/size limits?
- Sensitive action cần user confirmation theo policy?
- Policy timeout không dẫn tới Permit?
- Có logging/redaction cho tool result không?
- Retrieval content không được dùng thay SQL/URL/CLI authorization.

**Bài học:** Dữ liệu không tin cậy **không được nâng thành thẩm quyền** chỉ vì đi qua mô hình AI và trở thành văn bản có vẻ giống lệnh.

## 72. Case study 6: CDN cache key và origin resource không thống nhất

Một CDN key cache bằng raw request path trong khi origin resolve path thành canonical document ID. Dữ liệu private có thể bị cache sai nếu token/tenant/authorization không được tách đúng.

Review:

- Edge path normalization và origin router có giống nhau không?
- Cache có chứa response private hay không theo cache-control policy?
- Key có phân biệt principal/tenant/authorization context?
- Cache-hit request có cần authorization không?
- Signed URLs có expiry/canonicalization nhất quán?
- Encoded path aliases có trả cùng data ngoài ý không?
- Một 304/redirect/error response có chứa metadata nhạy cảm không?
- Sau thay owner/permission, cache được invalidated thế nào?

Test trên **dummy resources của tenant A/B** với các URL aliases hợp lệ/sai grammar; không dùng dữ liệu thật.

**Bài học:** Data flow qua cache có thể **đi tắt khỏi handler** mà reviewer đang xem; cần xét cả cơ chế chọn key và quyền ở cache-hit path.

## 73. Cách viết comment review để tác giả sửa được

Một comment chưa đủ:

> “Input nguy hiểm, hãy sanitize.”

Một comment tốt:

> “`sort` xuất phát từ query string ở controller. Repository dùng `args.rawSort` để nối vào `ORDER BY`, không dùng `validatedSort`. Vì đây là SQL identifier/keyword position, bind parameter không áp dụng cho tên cột. Đề xuất truyền enum đã validate và map sang fragment SQL hằng trong repository. Thêm test unknown sort không gọi DB và verify executed SQL template.”

Phần cần có:

- Source và dòng/call path.
- Sink chính xác.
- Control thiếu/không áp đúng biến.
- Hậu quả có căn cứ, không khẳng định quá mức.
- Fix có thể triển khai.
- Regression assertion cụ thể.
- Nếu thiếu ngữ cảnh, hỏi/ghi rõ điều chưa xác minh.

**Comment nên nói cơ chế và invariant**, không chỉ gắn một nhãn “SQLi” rồi để tác giả tự đoán.

## 74. Rubric độ nghiêm trọng và thứ tự sửa

Ưu tiên theo:

- Dữ liệu/asset nhạy cảm tới đâu.
- Action có side effects đặc quyền hay read-only.
- Input source có attacker control không.
- Sink có quyền OS/DB/network thế nào.
- Reachability qua flow thật.
- Khả năng vượt authz hoặc cross-tenant.
- Có defense-in-depth nào còn hoạt động.
- Scope số users/tenants.
- Mức độ chắc chắn của bằng chứng.
- Availability risk khi sửa/bật chặn.

| Ví dụ | Hướng ưu tiên |
|---|---|
| Verified input được nối vào SQL trong admin path | Cần review kỹ reachability và quyền, thường rủi ro cao nếu user-controllable |
| Raw tenant filter trong export tất cả khách hàng | Ưu tiên cao vì scope dữ liệu nhạy cảm |
| HTML `innerHTML` từ stored user text ở admin UI | Ưu tiên theo khả năng chạy active markup và quyền người xem |
| Input type không hợp lệ nhưng reject trước sink | Thường không phải injection finding nếu kiểm chứng được |
| Static tool báo path nhưng sanitizer/context chưa rõ | Cần xác minh, không tự công bố compromise |
| Authz error fallback thành allow | Ưu tiên cao cho protected actions |

Không tính severity chỉ bằng **số lỗi 500**, payload có dấu nháy hoặc mức độ khó chịu khi đọc code.

## 75. Những hiểu nhầm phổ biến

### “Dữ liệu đã ở database thì đáng tin”

Không. Có thể là user text lưu từ trước và sau đó được dùng làm template/query source.

### “Có validator nên mọi sink an toàn”

Không. Validator kiểm domain; SQL bind/HTML output encoding/OS argv/file confinement là những controls khác.

### “TypeScript interface đã validate request”

Không. Type assertions biến mất ở runtime, cần parser/schema runtime.

### “Dùng ORM thì không thể injection”

Không. Raw queries, dynamic identifiers, HQL/JPQL strings và unsafe query-building vẫn có thể gây lỗi.

### “Chặn apostrophe là chặn SQL/LDAP/XPath injection”

Không. Grammar, dialect, dataflow và query binding quyết định an toàn; blacklist ký tự thường không đủ.

### “JSON encoding làm an toàn cho HTML”

Không. HTML parser có rules riêng; dùng text-safe DOM/template escaping.

### “Input từ signed webhook được dùng làm admin action luôn”

Không. Signed message có authenticity, còn authorization action/resource và sink safety vẫn cần kiểm.

### “Đã validate URL host thì không có SSRF”

Không. Redirect/DNS/IP/proxy và actual connection target quan trọng.

### “Authz ở controller là đủ cho mọi worker”

Không. Queue có trust boundary, expiry, replay và resource scope riêng.

### “HTTP 403 bảo đảm chưa có side effect”

Không. Có thể đã enqueue, ghi file hoặc gửi request trước khi reject.

### “Taint analysis không báo nên không có lỗ hổng”

Không. Custom wrappers, cross-service logic và model limitations gây false negatives.

### “Chỉ cần kiểm dòng PR thay đổi”

Không. Một DTO/shared parser thay đổi có thể ảnh hưởng downstream consumers cũ.

### “Nếu đã canonicalize thì không cần output encoding”

Không. Identity normalization và output parser context là hai bài toán khác.

### “Review data flow chỉ cần vẽ sơ đồ, không cần test”

Không. Sơ đồ giúp tạo giả thuyết; exact-result và side-effect tests mới chứng minh security invariant.

## 76. Code review walkthrough theo một API giả định

Xét endpoint:

```text
POST /api/reports/export
{
  "filter": {"status":"paid"},
  "format": "csv",
  "sort": "created_desc",
  "tenantId": "A"
}
```

Luồng đầy đủ:

1. **Ingress:** kiểm body bytes/JSON syntax/content type.
2. **Schema:** allowlist `status`/`format`/`sort`, không cho raw nested operators.
3. **Identity:** user/tenant từ verified token/session, không body `tenantId`.
4. **Authorization:** capability `reports.export` cho tenant và resource scope.
5. **Query builder:** SQL bind `status`, map `sort` qua hằng server-owned.
6. **DB:** restricted role, scope theo tenant, bounded rows/time.
7. **Export worker:** signed/authenticated job schema, version/expiry.
8. **CSV serializer:** spreadsheet formula-safe policy cho untrusted cells; không chỉ quoting CSV.
9. **Storage:** server-owned export ID/key và ACL.
10. **Download:** authorize resource; safe Content-Disposition filename serializer.
11. **Logging:** bounded event code, không raw data.
12. **Retries:** idempotency, outbox, unknown-commit reconciliation.

Test cases phải phủ **từng boundary**; một testcase “HTTP 200 trả CSV” chưa chứng minh an toàn.

## 77. Checklist review data flow

- [ ] Có mô tả chức năng, assets và phạm vi trust.
- [ ] Đã xác định entrypoints và dữ liệu user-controllable.
- [ ] Có đánh dấu stored/queue/external/LLM data là untrusted khi phù hợp.
- [ ] Có sơ đồ source → transforms → guard → sink → effect.
- [ ] Đã kiểm raw bytes/decode/parser ownership.
- [ ] Có schema validation runtime và size/depth limits.
- [ ] Canonicalization theo field, không normalize vô tội vạ.
- [ ] Validator và consumer dùng cùng approved value/handle.
- [ ] Không decode lại sau authorization.
- [ ] Không coi TypeScript types là runtime validation.
- [ ] Đã kiểm aliases/closures/async callbacks.
- [ ] Mọi SQL values được bind, identifiers từ allowlist.
- [ ] NoSQL query operators/fields do server xây dựng.
- [ ] CLI dùng fixed executable/argv và operand policy.
- [ ] LDAP/XPath dùng filter builder/variables phù hợp.
- [ ] Template source được kiểm soát, user text ở data context.
- [ ] HTML/DOM output encoding đúng vị trí.
- [ ] URL/SSRF policy kiểm actual destination/redirect/DNS/IP.
- [ ] Filesystem resource được authorize và confined theo OS behavior.
- [ ] Log/CSV/headers là sinks có policy riêng.
- [ ] Verified principal/tenant không lấy từ client body.
- [ ] Authorization gắn action/resource/tenant/expiry.
- [ ] Cache-hit paths không bỏ authorization.
- [ ] Background worker và queue có schema/authenticity/replay controls.
- [ ] Second-order read path đã được xem.
- [ ] Error path không fallback raw/broad/privileged behavior.
- [ ] HTTP status không thay assertion về side effects.
- [ ] Retry/transaction/outbox/idempotency có thiết kế rõ.
- [ ] External data/webhooks có integrity và authorization riêng.
- [ ] SAST source/sink model có custom wrappers; suppressions được giải thích.
- [ ] Test exact selected resource IDs, query args và queue calls.
- [ ] Có property/mutation/regression tests khi phù hợp.
- [ ] Logs/metrics không làm lộ secrets hoặc high-cardinality raw input.
- [ ] Findings có source, sink, reachability, impact và fix cụ thể.
- [ ] Hạn chế/phần chưa xác minh được ghi trung thực.
- [ ] Re-review bản sửa và chạy test tương ứng.

## 78. Đối chiếu nhóm injection với data-flow control

| Nhóm | Data-flow boundary quan trọng | Control cần review |
|---|---|---|
| SQL injection | Untrusted value → SQL source | Driver parameter binding, allowlisted identifiers |
| NoSQL injection | Client JSON object → query operator tree | Typed DTO, server-owned operators |
| OS command injection | User text → shell command | No shell concat, fixed argv |
| Argument injection | User operand → CLI flag | Option termination/operand grammar |
| LDAP injection | User text → LDAP filter grammar | Filter value builder/escaping |
| XPath injection | User text → XPath expression | Variables, allowlisted expression templates |
| SSTI | User text → template source | Trusted templates, context values |
| XSS/HTML injection | Stored/API text → HTML/JS/CSS parser | Contextual output encoding, safe DOM |
| CRLF/header injection | User metadata → header lines | Structured header serializer/control checks |
| CSV formula injection | User text → spreadsheet formula | Formula-safe export policy |
| SSRF | User URL → outbound connection | Origin/IP/redirect/egress policy |
| Path traversal | User path → filesystem handle | Server-owned IDs, confinement, symlink controls |
| Deserialization/XML/XXE | Untrusted bytes → object/XML expansion | Safe parsers, limits, no external resolution |
| Regex ReDoS | Untrusted string → regex engine | Pattern safety, length/time limits |
| Prompt injection | Untrusted content → tool instructions | Instruction/data separation, action authorization |
| BOLA/IDOR | Client ID → protected resource | Per-resource authz and tenant scoping |

Không một cột “sanitize trước” nào giải quyết tất cả. **Mỗi sink có syntax, authority và resource semantics riêng**.

## 79. Kịch bản kiểm thử chấp nhận được khi hoàn tất review

Một PR xử lý dữ liệu không tin cậy nên được coi là reviewable khi có:

1. Bản mô tả nguồn và interpreter có thể bị ảnh hưởng.
2. Những assumptions về parser/serialization được ghi rõ.
3. Code paths của happy path và error/retry/async paths.
4. Runtime schema validation, canonicalization và authz evidence.
5. Bằng chứng value đi vào query/command qua API phù hợp.
6. Bằng chứng không có resource ngoài tenant trong test fixtures.
7. Bằng chứng protected action không chạy khi Deny/Indeterminate.
8. Output encoding tests ở HTML/CSV/header/URL nếu có.
9. Storage/cache/logging boundaries đã review.
10. CI regression tests cho các lỗi được phát hiện.
11. Kế hoạch rollback/migration nếu thay identity/parser semantics.
12. Đánh giá residual risk và hạn chế đã xác minh.

Một review có chất lượng không cần test mọi byte sequence; nó cần **oracle đúng cho những ranh giới có hậu quả**, và lời giải thích về phần coverage còn thiếu.

## 80. Tổng kết

**Review data flow** là việc chứng minh bằng code path và tests rằng dữ liệu ít tin cậy đi qua parser, validator, authorization và consumer với **cùng ý nghĩa đã được phê duyệt**, không bị nâng thành cú pháp hoặc quyền ngoài ý muốn.

Sáu nguyên tắc cốt lõi:

1. **Trace từ cả source lẫn sink.** Theo ngược từ SQL/HTML/CLI/tool và theo xuôi từ HTTP/DB/queue/external content.
2. **Ghi lại mọi transform và trust boundary.** JSON/URL/Unicode decode, serializer, cache và worker có thể đổi representation hoặc đưa dữ liệu đến parser mới.
3. **Tách dữ liệu khỏi cú pháp tại nơi sử dụng.** Bind SQL/LDAP/XPath values, dùng typed NoSQL DSL, fixed argv, trusted templates và context-specific output encoding.
4. **Giữ authorization gắn tài nguyên thật.** Verified principal, action/resource/tenant scope, expiry và no fail-open on error.
5. **Review đường gián tiếp.** Aliases, closures, async jobs, stored data, retries, exception fallbacks và cache hits thường che mất chỗ dữ liệu đổi ý nghĩa.
6. **Chứng minh bằng oracle có hậu quả.** Exact selected records, executed query shape, no privileged side effects, safe DOM và bounded resource use quan trọng hơn việc chỉ nhìn HTTP status.

Một workflow thực dụng:

```text
Identify sources and assets
   → trace transforms/provenance
   → map trust and authorization
   → identify parser/interpreter sinks
   → inspect failure and async paths
   → write positive/negative security oracles
   → fix at the right boundary
   → retain regression tests
```

Mục tiêu cuối cùng không phải đánh dấu “đã sanitize” ở mọi điểm nhập liệu, mà là **bảo đảm mỗi giá trị được sử dụng đúng vai trò dữ liệu, đúng tài nguyên và đúng quyền**, kể cả khi nó đi qua nhiều service, được lưu lại, giải mã thêm hoặc được xử lý trong nhánh lỗi.




