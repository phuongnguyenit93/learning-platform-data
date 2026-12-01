# Tin framework default: anti-pattern khi mặc định an toàn bị hiểu thành bảo đảm chống injection

> **Chương:** Anti-pattern  
> **Bài học:** Tin framework default  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — nhận diện injection khi dữ liệu không tin cậy bị diễn giải thành câu truy vấn, lệnh hoặc cú pháp thực thi. Phạm vi liên quan SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection, tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau khi học, người đọc có thể:

1. Giải thích vì sao câu “framework đã bảo vệ mặc định” **không đủ** để kết luận ứng dụng không có injection.
2. Phân biệt **safe-by-default API**, **cấu hình mặc định**, **hợp đồng bảo mật của framework**, **điểm mở rộng (escape hatch)** và **cơ chế bảo vệ của ứng dụng**.
3. Kiểm tra một giá trị ít tin cậy đi từ source đến sink có thực sự được tham số hóa, encode, validate hoặc authorize theo đúng ngữ cảnh hay không.
4. Nhận diện những chỗ framework/ORM/template engine an toàn ở lối dùng chuẩn nhưng nguy hiểm khi chuyển sang raw SQL, query DSL, unescaped HTML hoặc dynamic template.
5. Xác minh sự khác biệt giữa request parsing, schema validation, authentication, authorization và safe output encoding.
6. Đánh giá tác động của phiên bản thư viện, middleware order, deployment flags, adapter và custom wrappers.
7. Xây các positive/negative tests chứng minh một guard đang có hiệu lực trên production path, kể cả background worker và lỗi/fallback.
8. Sửa anti-pattern bằng safe API, explicit configuration, allowlist, resource-level authorization và fail-closed behavior.
9. Viết checklist review không nhầm **feature tồn tại** với **feature đã bật và bao phủ tất cả paths**.
10. Hạn chế false confidence khi đổi framework, chạy migration hoặc tích hợp AI/tool executor.

## 1. Anti-pattern “Tin framework default” là gì?

Đây là việc **coi các thiết lập hoặc đặc tính mặc định của framework như bảo đảm an toàn bao trùm**, mà không xác minh framework xử lý dữ liệu như thế nào tại điểm interpreter thực sự sử dụng dữ liệu đó.

Ví dụ phát biểu dễ gây hiểu nhầm:

- “Dùng ORM nên không thể SQL injection.”
- “Dùng React nên không thể XSS.”
- “Dữ liệu đã đi qua JSON parser nên query NoSQL an toàn.”
- “FastAPI đã validate kiểu dữ liệu nên không cần giới hạn object/authorization.”
- “Express có middleware rồi nên mọi route đều được bảo vệ.”
- “XML parser version mới nên chắc chắn đã tắt external entities.”
- “Tool call do assistant tạo ra thì được xem là chỉ dẫn hợp lệ.”

Các kết luận này đều bỏ qua **phạm vi áp dụng**, **cấu hình hiệu lực** hoặc **đường đi tới sink**.

Cách nghĩ đúng: *framework có thể cung cấp primitive an toàn; developer phải sử dụng primitive đúng, kiểm đúng dữ liệu/đối số/ngữ cảnh và xác minh guard có hiệu lực trong cấu hình đang triển khai.*

## 2. “Default” có ít nhất bốn nghĩa khác nhau

| Loại “default” | Điều nó thực sự nói | Câu hỏi kiểm chứng |
|---|---|---|
| **Library default** | Giá trị option khi không cấu hình | Có đổi theo version/provider không? |
| **Framework convention** | Đường sử dụng được khuyến nghị | Code có đi theo convention hay dùng escape hatch? |
| **Starter template default** | Cấu hình trong project scaffold | Repo/CI/deployment có giữ nguyên không? |
| **Runtime effective default** | Điều đang áp dụng sau các override | Middleware/flags/proxy/container có thay behavior không? |

Một tài liệu “autoescape enabled by default” có thể chỉ đúng cho một tập file extensions hoặc template loader cụ thể. Một setting được tạo trong source có thể bị environment override khi deploy.

**Không đoán bằng tên framework**; xác minh đúng *version + adapter + configuration + callsite + deployment*.

## 3. Feature an toàn không phải invariant toàn ứng dụng

Một **invariant** là điều cần đúng trên mọi đường thực thi liên quan, ví dụ:

> “Không có request-controlled scalar value nào trở thành SQL source; mọi value đều nằm trong parameter binding, và mọi dynamic identifier được map từ hằng do server sở hữu.”

Nếu ORM hỗ trợ parameter binding nhưng một repository dùng `rawQuery(userText)`, invariant vẫn sai.

Tương tự, HTML autoescaping trong template engine không chứng minh DOM script phía client không thể gọi `innerHTML` với untrusted content.

An toàn yêu cầu bằng chứng về **đường đi cụ thể**, không phải danh sách tính năng trên website của framework.

## 4. Sơ đồ ranh giới cần rà soát

```mermaid
flowchart TD
  A[HTTP, file, DB, queue, retrieved text] --> B[Gateway and middleware]
  B --> C[Parser, DTO, validators]
  C --> D[Authentication and resource authorization]
  D --> E[Service, helpers, ORM or templates]
  E --> F{Interpreter sink}
  F --> G[SQL or NoSQL execution]
  F --> H[Shell, LDAP, XPath, template engine]
  F --> I[HTML, DOM, URL or tool action]
  G --> J[Data and side effects]
  H --> J
  I --> J
  K[Framework defaults and configuration] -. covers only known paths .-> B
  K -. scoped behavior .-> E
```

Trên mỗi mũi tên, hỏi **ai kiểm soát giá trị** và **nó được chuyển thành dữ liệu, cấu trúc điều khiển hay quyền hành động**.

Một guard ở cổng HTTP không bảo vệ tuyệt đối dữ liệu lấy từ database hoặc queue ở worker.

## 5. Năm lớp dễ bị đánh đồng

1. **Parsing:** chuyển bytes thành string/JSON/XML/object.
2. **Validation:** kiểm schema, kiểu, range, allowlist, tài nguyên.
3. **Authentication:** xác định caller là ai.
4. **Authorization:** caller được làm action nào trên resource nào.
5. **Context-specific interpretation safety:** dữ liệu có bị đưa vào SQL/shell/HTML/template grammar hay không?

Ví dụ: có `user_id` là integer không có nghĩa user được phép đọc bất kỳ user ID; query dùng placeholder đúng không tự thêm tenant scope. Một HTML string đã được validate length không có nghĩa có thể chèn bằng `innerHTML`.

**Tách rõ từng lớp và kiểm riêng bằng test**.

## 6. Danh sách dấu hiệu của anti-pattern

Các câu review cần dừng lại để xác minh:

- “Framework tự xử lý mà.”
- “Chưa thấy exploit nên chắc an toàn.”
- “Đã validate ở controller, các worker không cần nữa.”
- “Tên method là `sanitize` nên mọi dữ liệu an toàn.”
- “Có middleware nhưng không rõ thứ tự.”
- “Chúng tôi chỉ dùng ORM, trừ vài raw query cũ.”
- “Input từ database là trusted.”
- “Mọi template đều autoescape, kể cả custom render.”
- “Không có shell vì `shell=False`, nên argv từ user không sao.”
- “LLM đã có system prompt, tool không cần policy độc lập.”

Những câu này không tự chứng minh bug. Chúng là **dấu hiệu có assumption cần viết thành giả thuyết và kiểm chứng**.

## 7. Cơ chế nào bảo vệ loại sink nào?

| Sink | Mechanism đúng trọng tâm | Framework default không thay được |
|---|---|---|
| SQL scalar value | Prepared/bound query parameters | Dynamic identifiers, per-object authz |
| Dynamic SQL structure | Server-owned allowlist mapping | Raw strings ghép query |
| NoSQL query object | Typed DTO và server-built operator tree | Reject operators, tenant scope |
| Shell source | Fixed executable, không ghép untrusted shell text | CLI argument/option semantics |
| LDAP filter/XPath | Grammar-specific builder/variable binding | Directory/resource scope |
| Template source | Trusted template + render data | User-authored template sandboxing |
| HTML text/DOM | Autoescape/safe text sinks | Raw HTML/JS/CSS/URL contexts |
| HTTP headers/CSV | Structured serializers + field policy | Formula/header interpretation |
| URL fetch/SSRF | Parsed destination allowlist và redirect checks | Actual egress credentials |
| Prompt/tool executor | Verified principal/action/resource policy | Model instruction obedience |

**Không có sanitizer duy nhất cho mọi grammar**. Một “sanitizeAll” chung thường là tín hiệu cần review mạnh.

## 8. Version matters: kiểm behavior đúng phiên bản

Một cấu hình có thể thay đổi vì:

- Framework/library major upgrade.
- Template engine replacement.
- ORM dialect/driver switch.
- XML parser provider đổi.
- New validation middleware hoặc parser plugin.
- Feature flag triển khai dần.
- Build-time vs runtime environment variables.
- Dev/test/prod config khác nhau.
- Legacy backward-compatibility mode.
- Proxy, ingress, service mesh rewrite behavior.

Quy trình:

1. Ghi runtime package và version thực từ lockfile/build manifest.
2. Xem tài liệu **đúng version**, không chỉ trang mới nhất.
3. Kiểm effective config sau mọi override.
4. Kiểm code paths dùng API này.
5. Viết positive/negative regression.
6. Đo trước và sau upgrade trên môi trường được phép.
7. Đối chiếu deployed replicas/regions.

Đừng cố nêu một giá trị mặc định là bất biến cho mọi phiên bản nếu chưa kiểm chứng.

## 9. “Safe by construction” khác “safe because enabled”

Hai cách tư duy:

**Safe by construction:** API khiến untrusted data chỉ nằm ở value position; muốn đổi cấu trúc truy vấn phải chọn riêng một cấu trúc được phê duyệt.

**Safe because enabled:** hệ thống dựa vào một switch, middleware, policy hoặc option đang phải bật đúng.

Ví dụ:

```python
# Query text hằng, biến chỉ là SQL scalar value.
cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
```

ít phụ thuộc escaping thủ công hơn:

```python
# Không dùng: dựa vào một phép escape tự viết.
cursor.execute("SELECT id FROM users WHERE email='" + escape(email) + "'")
```

Nhưng parameterization cũng có scope: SQL identifier và access-control policy vẫn phải thiết kế riêng.

## 10. ORM CRUD: đường an toàn phổ biến không phải lời hứa tuyệt đối

Ví dụ với ORM/builder:

```python
# Hình thức ORM filter định hướng data values.
users = User.objects.filter(email=user_email)
```

Thường framework ORM sẽ parameterize scalar values, **nhưng** câu này chỉ có ý nghĩa khi ORM/driver sử dụng đúng API và không custom raw expression.

Triage cần xem:

- Có raw SQL/HQL/JPQL path khác cho cùng feature?
- Filters được tạo từ typed DTO hay raw object?
- Dynamic column/sort/projection do caller chọn không?
- Result có scoped theo tenant và actor không?
- Query có lazy relation load hoặc stored procedure khác không?
- Error fallback có chạy raw SQL không?

Không biến một ví dụ ORM đúng thành kết luận “toàn hệ thống miễn nhiễm SQLi”.

## 11. ORM raw SQL: escape hatch tạo lại boundary nguy hiểm

Không an toàn:

```python
def search(cursor, raw_name):
    sql = "SELECT id FROM users WHERE name='" + raw_name + "'"
    cursor.execute(sql)
```

Hướng sửa:

```python
def search(cursor, raw_name):
    cursor.execute(
        "SELECT id FROM users WHERE name=%s",
        (raw_name,),
    )
```

Sự khác biệt không nằm ở việc cùng dùng Python hoặc cursor API, mà ở **data được bind** thay vì trở thành query text.

Nếu ORM cung cấp raw query helper, phải review semantics thật của placeholders, prepared statements, list expansion và adapter. Không tự suy placeholder syntax của một driver áp dụng được cho driver khác.

## 12. Parameter binding không thay allowlist cho SQL identifier

Không an toàn:

```javascript
const sql =
  "SELECT id FROM orders ORDER BY " + req.query.sort;
```

Thiết kế phù hợp:

```javascript
const SORT = Object.freeze({
  newest: "created_at DESC",
  oldest: "created_at ASC"
});

function checkedSort(raw) {
  if (typeof raw !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT, raw)) {
    throw new Error("invalid sort");
  }
  return SORT[raw];
}
```

Sau đó dùng fragment từ `checkedSort`, không ghép lại raw field. Giá trị scalar trong `WHERE` vẫn phải đi qua binding.

**Framework giúp bind values; tên cột/hướng sort do user chọn cần server-owned mapping**.

## 13. Query builders có thể tạo cấu trúc nguy hiểm từ object

Một query builder có API an toàn cho values nhưng có thể nhận:

- Raw fragment strings.
- Arbitrary field/column names.
- Dynamic tables/joins.
- User-selected operators.
- Projection/aggregation stages.
- Criteria objects từ raw JSON.
- Custom function calls.

Review source của từng argument: `fieldName` không giống `fieldValue`.

Một API `where({...})` có thể là safe nếu object được server dựng từ typed scalars; nó có thể nguy hiểm nếu object do client chuyển đến mang operator tree chưa được allowlist.

**Tên method “builder” không chứng minh caller đã bị tước quyền chọn grammar**.

## 14. Stored procedures có thể có dynamic SQL bên trong

Một ứng dụng gọi procedure an toàn với bind:

```python
cursor.execute("CALL search_users(%s)", (user_name,))
```

nhưng procedure có thể dùng dynamic execution bằng string concatenation trong database.

Cần kiểm:

- Procedure source và dynamic SQL points.
- Owner/invoker/definer execution semantics của DB.
- Runtime privileges và admin/DDL grants.
- Search path/schema resolution.
- Input length/typing.
- Per-tenant filters và return columns.
- Database-side audit, tests và deploy compatibility.

Một framework không thể bảo vệ logic động nằm **bên trong DB routine** chỉ vì app gọi nó theo cú pháp được bind.

## 15. ORM an toàn không thay phân quyền theo tenant

```python
def get_order(cursor, principal, order_id):
    cursor.execute(
        "SELECT id, tenant_id, amount "
        "FROM orders WHERE id=%s AND tenant_id=%s",
        (order_id, principal.tenant_id),
    )
    return cursor.fetchone()
```

Đây mới là một phần của luồng đúng: `principal.tenant_id` phải lấy từ identity đã xác thực; action `orders.read` phải được policy cho phép; policy field-level/ownership có thể phức tạp hơn tenant check.

Nếu chỉ có `WHERE id=%s`, query vẫn parameterized nhưng người dùng có thể đọc record khác khi thiếu resource authorization.

**Anti-pattern “ORM lo hết” dễ che BOLA/IDOR**, một lỗi phân quyền khác với injection nhưng thường đi kèm hậu quả data exposure.

## 16. NoSQL: JSON parsing không giới hạn operator tree

Không an toàn:

```javascript
// request body hoàn toàn quyết định query object
const filter = req.body.filter;
return collection.find(filter).toArray();
```

Hướng sửa:

```javascript
const dto = validateSearchInput(req.body);
const filter = {
  tenantId: req.auth.tenantId,
  status: dto.status
};
return collection.find(filter).limit(100).toArray();
```

`validateSearchInput` phải thực sự reject unknown fields, nested objects ở scalar positions và unsupported operators; nếu handler lại dùng `req.body.filter` thay `dto` thì validation vô nghĩa.

Mongo-like operator injection là **object-structure injection**, không cần dấu nháy SQL.

## 17. NoSQL ODM/Mongoose: casting không tự là authorization

ODMs có thể hỗ trợ schema casting, field validation, strict mode hoặc “sanitize filter” options tùy version/config. Nhưng:

- Schemas của persistence entity không nhất thiết là schema của public API filter.
- Operator objects có thể được hiểu ở layer query trước/sau casting.
- Unknown field handling có thể khác cho write và query.
- Raw aggregation stages có quyền biểu đạt rộng.
- Sort/projection/populate options cũng có giới hạn.
- Server-owned tenant/role fields phải tách từ request body.
- Plugin/model overrides có thể đổi behavior.

Quy tắc: xây query DSL trên server từ **approved DTO**. Xác minh effective strict/casting/operator behavior trong package version cụ thể bằng tests; không coi bất kỳ flag nào là global “NoSQL injection off”.

## 18. Express request parser không tạo trusted data

`req.body`, `req.query`, `req.params` có thể đến từ những representations khác nhau; parser chuyển chúng thành values/objects chứ không xác minh **business authority**.

Một flow tốt:

```javascript
app.post("/orders/search", authenticate, async (req, res) => {
  const dto = validateAndNormalizeSearch(req.body);
  const tenantId = req.auth.tenantId;
  const rows = await repository.findOrders({
    tenantId, status: dto.status, limit: dto.limit
  });
  res.json(rows);
});
```

Cần kiểm thêm:

- Input parser và content-type enforcement.
- Validation thật sự được gọi **trước** query.
- Identity từ trusted authentication.
- Schema bounds/unknown fields.
- Response fields/output encoding ở consumer.
- Errors/fallback không dùng raw body.
- Background consumers có validation riêng.

**Middleware parse xong không biến client object thành DSL hay quyền truy vấn được phép**.

## 19. FastAPI/Pydantic: type hints không là security policy hoàn chỉnh

Typed request models là lợi thế nhưng cần tách:

- Parsing/type coercion.
- Field constraints.
- Rejection of unknown fields.
- Resource-level authorization.
- SQL/NoSQL parameterization.
- Response serialization.
- External tool permissions.

Ví dụ sketch:

```python
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class SearchInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["open", "closed"]
    limit: int = Field(ge=1, le=100)
```

Đây là ví dụ theo **Pydantic v2 conventions**; cần kiểm version thực. Model đúng không bảo vệ nếu endpoint dùng raw `request.json()` ở repository sau validation, hoặc `principal` lấy từ body thay token đã verify.

## 20. Django/DRF: QuerySet giúp scalar safety, không làm tất cả

Một QuerySet filter thường tạo parameterized SQL cho values, nhưng cần review:

- `raw()` và cursor calls.
- `extra()` hoặc vendor-specific raw expressions trong legacy code.
- Caller-controlled field names/order_by choices.
- Serializer input/output contracts.
- Permissions ở ViewSet và object-level checks.
- Third-party filters/search plugins.
- Template autoescape bypass và `mark_safe`.
- URL/file/redirect helpers trong view logic.

Một test **truy vấn được parameterize** và một test **user A không đọc được object B** là hai kiểm chứng khác nhau. Framework không thể tự biết policy kinh doanh nếu ứng dụng không cung cấp nó.

## 21. Spring Data/JPA: repository method không bảo vệ mọi `@Query`

Một repository query do framework tạo có thể binding input đúng, nhưng các lối mở rộng cần review:

- JPQL/HQL strings ghép từ dynamic input.
- Native SQL queries.
- `EntityManager.createNativeQuery`.
- Criteria API có dynamic field/operator selection.
- SpEL expressions và parameter evaluation theo ngữ cảnh.
- Pageable/Sort values từ request chưa allowlist.
- Stored routines gọi dynamic SQL.
- Database grants và tenant scoping.

Ví dụ hướng an toàn:

```java
// Fixed JPQL query text; name is a bound value.
@Query("select u from User u where u.email = :email")
List<User> findByEmail(@Param("email") String email);
```

Không lấy việc đã dùng `@Query` làm bằng chứng: nếu query được dựng từ string interpolation ở callsite khác hoặc raw fragment injection thì parser boundary vẫn tồn tại. Per-resource authorization và bounded results vẫn riêng.

## 22. EF Core/.NET: phân biệt raw và interpolated SQL API

Các ORM có thể cung cấp APIs chấp nhận interpolation và tạo parameter binding, đồng thời có raw SQL APIs cho trusted literals/dynamic fragments.

Ví dụ khái niệm:

```csharp
// Trusted query structure with a bound scalar in an API
// whose interpolated-string contract must be verified.
var rows = db.Users.FromSqlInterpolated(
    $"SELECT * FROM Users WHERE Email = {email}"
).ToList();
```

Điều cần kiểm **theo EF Core provider và version**:

- Đúng overload/API nhận `FormattableString` thay vì tạo string trước.
- `FromSqlRaw` với user interpolation không được coi tương đương.
- Column/table identifiers không tự bind như scalar.
- Database role và tenant predicates có đúng không.
- Dynamic LINQ/expression builders có cho caller chọn unauthorized fields không.
- Raw ADO.NET commands còn tồn tại ở nơi khác không.

Một lần chuyển `interpolated string → normal string` trước call có thể làm mất bảo đảm parameterization. Code review cần xem **kiểu dữ liệu truyền thật**.

## 23. Ruby on Rails: strong parameters không phải chống mọi injection

Strong parameters có ích để hạn chế các fields được mass-assign, nhưng không tự:

- Bảo vệ `where("name = '" + raw + "'")` kiểu raw SQL.
- Giới hạn dynamic order/column fragments.
- Xác thực quyền truy cập từng record.
- Bảo vệ `html_safe` hoặc raw HTML output.
- Chặn command execution từ filenames.
- Bảo vệ API của thư viện ngoài framework.
- Ràng buộc data export/network destinations.

Ví dụ:

```ruby
# Bound value in a query-building API.
User.where(email: params[:email])

# Needs scrutiny: raw SQL constructed from request data.
User.where("email = '" + params[:email].to_s + "'")
```

Không suy một app “convention over configuration” là an toàn khi user code dùng escape hatches.

## 24. GraphQL schema/types không tự hạn chế field và resolver authority

GraphQL type system giúp mô tả data shapes, nhưng:

- Một field `ID!` vẫn có thể chỉ tới object của tenant khác.
- Arguments có thể chọn expensive search/aggregation.
- String filter có thể đi vào raw SQL/NoSQL DSL.
- Resolver có thể gọi shell/URL/tool.
- Nested aliases và batching có thể vượt budget.
- Authz per field/object có thể thiếu.
- Error extensions có thể lộ internal data.

Tư duy đúng:

```text
GraphQL parsed typed request
   → validate permitted arguments and complexity
   → verified principal/action/resource guard
   → safe query builder or API
   → bounded output schema and field authorization
```

**GraphQL parse thành AST không đồng nghĩa mọi operator hay resource selection đều được phép.**

## 25. REST/JSON: parser không đồng nghĩa whitelist keys

Một API nhận:

```json
{"status":"open","limit":20}
```

và schema chỉ cho hai fields đó. Nhưng framework parser có thể tạo một object chấp nhận arbitrary nested fields:

```json
{"status":{"unexpected":"operator"},"limit":20}
```

Nếu repository nhận thẳng parsed object, data có thể trở thành query control. Cần:

- Strict schema per route/action.
- Object/array/string/number limits.
- Unknown fields policy.
- Reject invalid before side effects.
- Different contracts cho public request vs internal DTO.
- No raw body passthrough to SDK/DB/tool.
- Identity/tenant từ verified context.

“JSON hợp lệ” chỉ nói về **cú pháp JSON**, không nói về quyền diễn giải dữ liệu đó như query DSL.

## 26. Duplicate keys: parser và validator có thể hiểu khác nhau

Ví dụ:

```json
{"role":"viewer","role":"admin"}
```

Các parsers có thể chọn giá trị đầu/cuối, báo lỗi hoặc có behavior khác tùy thư viện. Nếu gateway và backend xử lý duplicate keys không thống nhất, authorization hoặc cache key có thể dựa vào giá trị khác sink.

Tương tự cho:

- Duplicate query parameters.
- Duplicate headers.
- Mixed-case header field names.
- JSON nested key normalization.
- HTTP framing.
- Path percent decoding.

Không suy framework “đã parse thành object” thì mọi lớp còn lại hiểu cùng một representation. Đặt policy rõ cho ambiguous inputs; với security-critical fields thường nên reject ambiguity theo contract.

## 27. Reverse proxy và middleware: effective behavior khác source config

Một thiết lập an toàn trên app có thể bị ảnh hưởng bởi:

- Proxy đổi URL/path trước khi router xử lý.
- Edge giải nén hoặc normalize inputs.
- Ingress terminate TLS rồi forward HTTP.
- Trusted-proxy settings dùng header do client giả.
- CDN cache keys khác backend permission keys.
- API gateway authn chỉ áp cho một set routes.
- Internal service gọi backend bypass edge.
- Middleware không chạy trên WebSocket/GraphQL/batch.
- Tenant/actor headers do caller có thể tự gắn.
- Route precedence khiến request đi vào handler khác.

Cần kiểm ở **deployed ingress graph**, không chỉ một file route definition. Một WAF có thể giúp giảm attacks nhưng không thay các safe sinks và authorization bên trong.

## 28. Canonicalization: framework decode rồi không có nghĩa mọi tầng đồng thuận

Đường đi ví dụ:

```text
Client percent-encoded path
  → CDN URL normalization
  → proxy rewrite
  → framework router
  → filesystem/resource mapper
```

Những câu hỏi:

- Có double percent-decoding không?
- Unicode normalization ở trước/sau allowlist?
- URL query decoding khác path decoding?
- Có encoded slash/backslash/dot segments không?
- Có case folding cho host/path/tenant IDs?
- Nhiều layers có phân biệt normalized vs raw identifier không?
- Access control check dùng cùng canonical resource representation với use không?

**Canonicalize có chiến lược và một lần cho mỗi boundary**, cộng kiểm raw size trước mở rộng; không suy “framework đã decode” là mọi consumer còn lại sẽ giống nhau.

## 29. Template autoescape: đúng với một số context, không phải mọi output

Template engine có thể bật autoescape cho HTML template variables nhưng không nhất thiết bảo vệ:

- Inline JavaScript source.
- CSS expressions.
- URL scheme/host policy.
- HTML attributes có cấu trúc không chuẩn.
- Template file nguồn do user tự đưa.
- Output đánh dấu trusted/safe.
- Non-HTML template mode.
- Client-side DOM manipulations sau render.

Ví dụ:

```jinja2
<p>{{ display_name }}</p>
```

với autoescape đúng sẽ thường encode ký tự đặc biệt để `display_name` thành text. Nhưng đưa `display_name` vào dynamic URL, code, CSS hoặc dùng `|safe` cần đánh giá riêng.

**Tính năng autoescape phải được kiểm ở template context và render path thực**, không chỉ cấu hình một lần cho cả ứng dụng.

## 30. Raw HTML escape hatch: “framework an toàn” nhưng developer bỏ qua

Những escape hatches cần review theo framework/engine:

- Jinja2 `|safe` hoặc `Markup`.
- Django `mark_safe`/`safe`.
- Handlebars triple mustache.
- React `dangerouslySetInnerHTML`.
- Vue `v-html`.
- Angular direct DOM bypass/security trust APIs.
- Server-side template `raw` blocks.
- Custom render functions tạo HTML string.
- Markdown→HTML pipeline không có sanitizer phù hợp.

Tất cả không mặc nhiên sai: một đoạn HTML trusted được server tạo và kiểm soát có thể hợp lệ. Nhưng nếu content có provenance user/partner/DB-stored, phải hiểu **HTML sanitizer, trusted source và context**.

Một rule đơn giản tìm escape hatch là điểm bắt đầu review; cần taint/dataflow để giảm false positives.

## 31. React: JSX text escaping không bảo vệ mọi DOM path

Ví dụ an toàn cho plain text:

```jsx
function Name({name}) {
  return <span>{name}</span>;
}
```

React thường escape string values chèn qua JSX text expression. Nhưng:

```jsx
function RichHtml({html}) {
  return <div dangerouslySetInnerHTML={{__html: html}} />;
}
```

yêu cầu xác minh `html` là trusted/sanitized đúng policy trước khi đi vào HTML parser.

Ngoài ra:

- URL navigation/href/src cần kiểm scheme/destination.
- Custom components có thể tự tạo DOM HTML sinks.
- Third-party widgets có thể bypass React rendering.
- Server-rendered markup và hydration có flow khác.
- Content từ API/DB vẫn có thể là stored untrusted content.

**“React escape text theo mặc định” đúng với một lối dùng hẹp**, không có nghĩa HTML injection impossible.

## 32. Vue/Angular: template binding và lối bypass khác nhau

Framework frontend thường tự escape text binding theo engine/versions, nhưng nguy cơ tồn tại khi:

- Render raw HTML từ user content.
- Sử dụng low-level DOM APIs.
- Trust-bypass helper được gọi sai ngữ cảnh.
- Dynamic component/template compilation từ user-provided source.
- URL/iframe/resource URLs không có policy.
- Third-party plugin nhận raw HTML.
- Sanitizer service bị tắt hoặc dùng sai.
- Re-render stored text từ API/Markdown sang HTML.

Không áp cùng một “escapeHtml” tự viết cho mọi context. Với rich HTML thực sự cần thiết, dùng sanitizer được bảo trì với policy và test rõ; với plain text, ưu tiên framework text-binding APIs.

## 33. DOM APIs là boundary khác server framework

Một API có thể trả JSON an toàn:

```json
{"displayName":"<b>Visitor</b>"}
```

nhưng client xử lý:

```javascript
title.innerHTML = data.displayName; // Parses HTML.
```

Nếu chỉ cần văn bản:

```javascript
title.textContent = data.displayName; // Plain text.
```

JSON serialization bảo vệ JSON grammar, **không bảo vệ consumer sau khi chuyển string thành HTML**.

Triage DOM XSS cần tìm source (URL, JSON, stored content, postMessage) và sink (innerHTML, HTML parser, eval-like API). CSP có thể giảm tác động nhưng không thay đúng cách xử lý nội dung.

## 34. URL/HTML attribute context cần policy chứ không chỉ escaping

Ví dụ:

```html
<a href="...">Open link</a>
```

Nếu `href` lấy từ user, escaping attribute giúp giữ cấu trúc markup, nhưng chưa quyết định URL có scheme/origin được phép hay không.

Một safe link builder cần:

1. Parse URL có quy tắc.
2. Validate scheme/destination theo use case.
3. Xử lý relative URLs/redirects rõ.
4. Bind URL qua framework attribute API.
5. Không đưa dynamic string vào JS source.
6. Có link-navigation policy và opener behavior phù hợp.
7. Test edge cases/normalization khác nhau.

**HTML escaping và URL destination authorization là hai lớp riêng.**

## 35. Server-side template compilation: mặc định escape không ngăn SSTI

Không nên đưa user text thành template source:

```python
# Anti-pattern khi display_name do user control.
template = env.from_string("Welcome " + display_name)
html = template.render()
```

Hướng tốt:

```python
template = env.from_string("Welcome {{ name }}")
html = template.render(name=display_name)
```

Ví dụ chỉ minh họa **data/source separation**: phải xác minh Jinja2 environment/template loader và HTML autoescape thực tế.

Nếu sản phẩm cho phép người dùng tự viết templates, cần một **ngôn ngữ hạn chế, sandboxed renderer, bounded iterations/output và credentials/egress ít quyền**. Framework autoescape chỉ xử lý output context; nó không biến untrusted template source thành dữ liệu trơ.

## 36. SSTI và XSS khác nhau mặc dù cùng dùng template

**SSTI:** user content trở thành server-side template source được evaluate. Có thể dẫn đến đọc biến, gọi function hoặc side effects tùy engine/capabilities.

**XSS:** user content bị browser diễn giải như HTML/JavaScript source ngoài ý định.

Một template có thể:

- Không bị SSTI vì source server-owned.
- Vẫn bị XSS vì raw/unsafe output.
- Bị SSTI dù output HTML autoescaped.
- Bị resource exhaustion vì unbounded loops.
- Lộ thông tin do context object chứa secrets.

Bởi vậy một setting “autoescape on” không thể là bằng chứng chống **mọi template-related injection**. Tests cho SSTI source và HTML output phải tách riêng.

## 37. Regex validation không phải bảo đảm chống injection toàn cục

Ví dụ một regex:

```python
if re.fullmatch(r"[A-Za-z0-9_]+", sort):
    ...
```

có thể giới hạn character set nhưng vẫn cho phép caller chọn column name ngoài business policy. Regex còn có thể bị sai bởi:

- Partial match thay full match.
- Unicode/case-fold differences.
- Input decode trước/sau validation.
- ReDoS khi pattern có catastrophic backtracking.
- Một giá trị phù hợp regex nhưng sai ngữ nghĩa ở sink.
- Cùng giá trị dùng cho filesystem/URL nơi grammar khác.

Với dynamic SQL identifiers, map keys vào **hằng approved** tốt hơn chấp nhận arbitrary names match regex.

## 38. OS command: framework không đảm bảo shell-free execution

Không an toàn:

```python
import subprocess
subprocess.run("convert " + filename, shell=True, check=True)
```

Nếu feature thực sự cần command-line tool, hướng thiết kế:

```python
from pathlib import Path
import subprocess

def convert_file(server_owned_path: Path):
    subprocess.run(
        ["/usr/bin/converter", "--", str(server_owned_path)],
        check=True,
        timeout=10,
        capture_output=False,
    )
```

**Giả định minh họa:** executable hỗ trợ `--` làm option terminator; nếu không, phải xem option grammar thực hoặc dùng API khác. `server_owned_path` phải được tạo từ trusted resource mapping và kiểm confinement.

Runtime non-root/readonly filesystem/no-egress giảm blast radius; không thay kiểm argv, executable hoặc path.

## 39. Argument injection vẫn có thể tồn tại khi `shell=False`

`shell=False` loại bỏ bước diễn giải shell source khi dùng argv đúng cách, nhưng target executable **vẫn parse options**.

Ví dụ:

```python
subprocess.run(["/usr/bin/tool", user_supplied_operand], check=True)
```

Nếu `user_supplied_operand` bắt đầu bằng `-`, tool có thể coi là flag. Tùy CLI cần:

- Allowlisted args/flags.
- Fixed executable.
- Approved file path mapping.
- Option terminator đúng semantics.
- Validation type/length/encoding.
- Restricted process identity.
- Output/time/resource caps.
- Negative tests với dummy operands.

Đừng viết SAST rule rằng mọi argv-array là “sanitized command”; guard phải đúng **target program**.

## 40. LDAP: query escaping khác authorization của directory

Một framework có thể hỗ trợ LDAP filter escaping, nhưng:

- Caller có thể tự ghép filter string.
- Search base/scope có thể quá rộng.
- Bind identity có quyền directory admin.
- Filter values và attribute names có grammar khác nhau.
- Nested filter operators có thể được client chọn.
- Group membership/tenant scope có thể thiếu.
- API wrappers có thể không escape đúng context.

Triage cần xem **expression source** và **directory authority**. Dữ liệu đã được HTML escaped hoặc SQL bound không thể coi là LDAP filter-safe. Dùng builder/escaping phù hợp với LDAP filter grammar và allowlisted attributes/operators, rồi kiểm kết quả search theo access policy.

## 41. XPath/XQuery: XML parser tốt chưa chắc truy vấn tốt

Phân biệt hai boundary:

- **XML parsing:** DTD, external entities, entity expansion, file/network access.
- **XPath expression construction:** untrusted value bị ghép thành query grammar.

Không an toàn:

```python
expr = "/users/user[@name='" + name + "']"
nodes = root.xpath(expr)
```

Hướng tốt khi engine hỗ trợ XPath variables:

```python
from lxml import etree

QUERY = etree.XPath("/users/user[@name=$name]")
nodes = QUERY(root, name=name)
```

Dynamic path/attribute/function names vẫn cần trusted mapping. XML hardening không thay XPath variable binding; XPath binding không thay file/network isolation của XML parser.

## 42. XML/XXE: “parser phiên bản mới” không phải policy

Với untrusted XML cần kiểm:

1. Parser instance, library và version.
2. DTD/DOCTYPE policy.
3. External entities/resolvers.
4. XInclude/XSLT/schema imports.
5. File/network privileges của process.
6. Decoded bytes, depth, node count.
7. Downstream consumer có parse lại raw XML không.
8. Error/fallback parser có permissive settings không.
9. Integration tests dùng harmless dummy URIs/files.
10. Telemetry có ghi actual resolution attempts không.

Framework API có parser an toàn nhưng worker dùng parser khác vẫn có thể có XXE/DoS. **Kiểm effective settings ở mọi parse boundary**, không suy từ quảng cáo thư viện.

## 43. Deserialization: typed không đồng nghĩa safe constructors

Các dạng cần phân biệt:

- JSON→plain values hoặc typed DTO.
- YAML aliases/tags/custom constructors.
- Java/.NET polymorphic type metadata.
- Python pickle-like object loading.
- XML mapping có URI resolvers.
- Custom deserializer callbacks/side effects.
- Compatibility fallback.

Một số deserializers có thể instantiate object types hoặc call hooks ngoài ý khi input kiểm soát metadata. Dùng safe formats, allowlisted types, strict schema, resource budgets và cô lập runtime khi cần.

Không gọi mọi JSON parser là unsafe deserialization; cũng không coi `deserialize` mặc định là an toàn nếu project cho phép arbitrary types/hooks.

## 44. HTTP header/CRLF: serializer phải đúng field

Framework có thể từ chối CR/LF trong structured headers nhưng app vẫn có thể:

- Dựng raw response/header lines.
- Ghép `Content-Disposition` filename không an toàn.
- Đặt `Location` từ user URL.
- Ghép email `Subject`/`Reply-To` raw.
- Dùng duplicate headers với proxy semantics khác.
- Viết raw user text vào line-oriented log.

Anti-pattern:

```python
header_line = "X-File-Name: " + filename + "\r\n"
```

Dùng structured APIs, per-field controls và kiểm các consumers; header escaping không thay URL destination policy hoặc file path confinement.

## 45. CSV quoting không đồng nghĩa formula safety

CSV serializer xử lý delimiter, quotes và newline theo CSV grammar. Spreadsheet có thể hiểu dữ liệu cell như formula tùy ứng dụng/format/locale.

```text
User content
  → valid CSV cell (serializer)
  → spreadsheet formula interpreter (separate sink)
```

Nếu export dành cho spreadsheet cần documented formula-safe representation, tests trên consumer mục tiêu và field/row limits. Nếu export cho machine ingestion thì đừng âm thầm biến đổi dữ liệu nghiệp vụ mà không có contract.

“Framework CSV writer escapes all” không chứng minh chống CSV formula injection.

## 46. Filesystem path: helper không tự chặn traversal

Nguồn không đáng tin có thể đi vào:

- `/files/{path}`.
- Upload filenames.
- Archive extraction entry names.
- Template include paths.
- Object storage keys.

`base_dir / user_name` không tự chứng minh file nằm trong approved root sau canonicalization/symlinks. Cần server-owned IDs, allowlisted mapping, OS-aware confinement và file-handle APIs giảm symlink/TOCTOU risk, restricted process privileges.

Windows drive/UNC/reparse semantics khác POSIX. `normalize()` hoặc `resolve()` là bước, không phải giải pháp universal cho race.

## 47. SSRF: HTTP URL parser không quyết định đích nào được phép

Một HTTP client sẽ parse URL và có thể follow redirects; nó không tự biết user có quyền fetch vào đâu.

```python
async def fetch_document(client, url):
    return await client.get(url)
```

Nếu URL do user điều khiển:

- Validate scheme/host/port theo use case.
- Check resolved IP và actual connection target.
- Revalidate redirects và DNS changes.
- Không forward secrets/Authorization sang arbitrary hosts.
- Response/decompressed size và timeout budgets.
- Network egress allowlist, fetcher ít quyền.
- Logs không chứa signed URL tokens.

URL hợp lệ về cú pháp **không đồng nghĩa allowed network destination**.

## 48. Redirect helper không thay destination allowlist

Các lối dùng khác nhau:

```text
url_for(known_internal_route)  -- server-owned route
redirect(user_return_url)      -- potentially caller-controlled
```

Một open-redirect path có thể đến từ `next`, `returnUrl`, host/case/encoded segments hoặc URL userinfo. Dùng route identifiers nội bộ khi có thể. Nếu buộc cho external redirects, parse và allowlist origins chính xác, kiểm scheme/host/port sau normalization.

`startsWith("https://trusted.example")` không là host allowlist an toàn nếu chuỗi còn chứa sibling domains/userinfo. Đây là **control-position misuse**, dù không phải SQL injection.

## 49. RPC/serialization schema chỉ chứng minh shape, không chứng minh quyền

Protobuf/gRPC/GraphQL/REST typed schema không tự quyết định:

- Resource ID thuộc user/tenant nào.
- Action có được phép không.
- Filter/operator/field nào business cho phép.
- Result có quá lớn không.
- Header/metadata có được verify không.
- Downstream dùng string làm path/query/command hay không.

Một `int32 limit` hợp type vẫn có thể là số quá lớn cho use case. Cần semantic bounds, per-resource authorization và context-safe sinks.

## 50. Pagination default không bảo đảm mọi đường query bounded

Framework có thể tự paginate list APIs nhưng:

- Custom `export` bypass pagination.
- Native `fetchAll` không có cap.
- ORM eager loading materialize deep graphs.
- GraphQL resolver có alias fan-out.
- Sorting/joins trong DB tốn memory trước LIMIT.
- Page size từ user không được clamp.
- Third-party plugin có defaults khác.

Đặt result row/byte caps, projection, timeouts, per-tenant quotas, streaming và negative tests. SQL parameterized vẫn có thể gây resource exhaustion.

## 51. Default timeout không hủy mọi downstream side effect

HTTP timeout không chắc hủy:

- Database transaction.
- Queue/worker job.
- Subprocess.
- Outbound HTTP call.
- Template renderer.
- LLM inference/tool.
- Email/provider action.

Cần propagate cancellation/deadlines và test actual cleanup/outcomes. Một 504 có thể xảy ra **sau khi một write đã commit**. Tránh retry action thiếu idempotency.

## 52. Output encoding: đúng một grammar không bảo vệ grammar khác

```text
Raw display name
  → JSON serializer
  → browser JSON parser
  → element.innerHTML (HTML parser)
```

Backend JSON serializer an toàn cho JSON structure, nhưng chèn dữ liệu vào `innerHTML` mở HTML context.

Tương tự:

- HTML escaping ≠ SQL query binding.
- SQL binding ≠ CSV formula safety.
- URL encoding ≠ SSRF destination approval.
- Base64 ≠ sanitizer.
- HTML attribute encoding ≠ URL scheme policy.
- XML entity protection ≠ XPath query binding.

Kiểm **sink cuối** và cơ chế an toàn tương ứng.

## 53. Prompt injection: system prompt không phải quyền truy cập

Retrieved page/email/document/tool output có thể chứa chỉ dẫn trái với user request.

Anti-pattern:

> “System prompt bảo không nghe tài liệu ngoài, vì vậy tool executor có thể tin lời model khi đề xuất export.”

Kiến trúc:

```text
Verified user instruction
  + untrusted retrieved content
    → model proposes action
    → typed tool inputs
    → verified user/action/resource/destination guard
    → scoped, bounded execution and audit
```

Prompt design giảm rủi ro lẫn data/instructions nhưng không là **authorization policy**. Framework agent hỗ trợ tool calling không tự biết business permissions.

## 54. AI tool wrappers: schema hợp lệ vẫn có thể trái quyền

Một input tool:

```json
{"action":"export","resourceId":"other-tenant-report"}
```

có thể hoàn toàn hợp JSON schema, nhưng caller không được export resource đó.

Cần verified principal, allowed action, tenant/ownership/field scoping, destination policy, confirmation/JIT capability nếu cần, output/time/cost caps, audit và explicit Permit. Không tin `isAdmin` do model tự tạo; không fallback Allow khi policy Indeterminate.

Typed tool schema chỉ là **cấu trúc**, không là quyết định quyền.

## 55. RAG/retrieval: similarity không phải trust

Một RAG library có thể tìm, chunk, embed và return docs; nhưng:

- Tài liệu có prompt injection.
- Embedding relevance không xác thực nguồn.
- Metadata/citations có thể do bên ngoài giả.
- Cross-tenant retrieval có thể xảy ra nếu filter sai.
- Tool output là untrusted content.
- Nhiều chunks/tool outputs có thể gây memory DoS.
- “Agent found it” không có nghĩa user được phép đọc.

Cần per-document authorization, provenance, bounded retrieval và tool action guards. Không cho retrieved text tự nâng mình thành system/developer instruction.

## 56. Authentication middleware có thể không bao phủ hết endpoints

Ví dụ:

```javascript
app.use("/api/private", authenticate);
```

Không tự áp dụng cho:

- WebSocket upgrade routes.
- GraphQL subscriptions.
- Queue consumers.
- Internal RPC.
- Scheduled jobs.
- Legacy/admin paths khác namespace.
- Service methods được gọi trực tiếp.
- Proxy alternate ingress.

Kiểm middleware order/route precedence/feature flags và end-to-end route coverage. Một decorator hiện diện trong codebase không là bằng chứng mọi protected action đã được authenticate.

## 57. Authenticated khác authorized resource

Sai thiết kế:

```python
def get_invoice(principal, invoice_id, repo):
    return repo.get_by_id(invoice_id)
```

Hướng bảo vệ:

```python
def get_invoice(principal, invoice_id, repo, policy):
    invoice = repo.get_by_id(invoice_id)
    if invoice is None:
        return None
    if not policy.permit(principal, "invoice.read", invoice):
        raise PermissionError("denied")
    return invoice
```

Ví dụ chỉ minh họa guard placement; thực tế cần tenant-scoped query để tránh leak qua timing/error và kiểm field-level permissions. “Auth middleware active” không thay per-object policy.

## 58. Cache defaults không giúp giữ ranh giới tenant

Cache key `"report:" + reportId` có thể không chứa verified tenant/access scope. Một cache shared có thể trả data ngoài quyền dù DB query ban đầu đã filter theo tenant.

Review:

- Cache keys gắn trusted tenant/permission context.
- Cache invalidation khi ownership/policy đổi.
- Public/private cache headers.
- Sensitive value retention.
- Canonicalization consistency.
- Entry size/cardinality budgets.
- Alternate region/client cache behavior.

**Cache library không thể tự đoán business authorization boundary**.

## 59. Worker không thừa hưởng middleware của HTTP route

Queue job có thể chứa raw JSON, claimed tenant ID, filters, file names, URLs, templates hoặc tool args. Worker chạy ngoài request framework.

Vì vậy worker cần:

1. Authenticated producer/message provenance.
2. Strict versioned schema và size limits.
3. Trusted principal/capability binding.
4. Per-resource authorization.
5. Safe SQL/NoSQL/CLI/template/tool construction.
6. TTL/deadline, cancellation, idempotency.
7. Bounded retry/DLQ.
8. No side effect trước validation/policy.

Một API route an toàn không bảo vệ consumer nếu worker **tái diễn giải raw payload**.

## 60. Error/fallback paths có thể bypass defaults

Anti-pattern:

```javascript
try {
  return await repository.safeFind(validDto);
} catch (err) {
  return await repository.rawFind(req.body.filter);
}
```

Khi safe path lỗi, fallback dùng raw input làm query DSL.

Sửa:

- Fail closed cho protected operations.
- Không downgrade parser strict→permissive.
- Retry với cùng safe query/policy và idempotency.
- Degraded read-only mode chỉ khi vẫn enforce permissions.
- Bounded error body và logging, không echo payload.
- Test timeout, Indeterminate, dependency failures.
- Verify DB/queue/tool side effects bằng negative assertions.

**Default an toàn trên happy path vô nghĩa nếu error path mở lại interpreter với raw input**.

## 61. Error handling: framework error page có thể làm lộ dữ liệu

Một framework có thể cung cấp generic exception handler, nhưng khi debug mode hoặc custom handler sai, response có thể chứa:

- SQL query text và bound values.
- Template source hoặc rendered context.
- File paths, environment variables.
- Stack trace, internal service addresses.
- API credentials, tokens hoặc cookies.
- Raw user input có log/header injection.
- Tool errors với dữ liệu của tenant khác.

Cần:

1. Phân biệt dev/test/prod effective debug settings.
2. Safe, bounded error response và correlation ID.
3. Không echo raw input/secrets.
4. Log structured fields có redaction và restricted access.
5. Fail closed khi parser/authz/policy lỗi.
6. Không có “rescue path” dùng raw SQL/shell/template.
7. Tests cho 4xx/5xx/timeout và **zero protected side effects**.

“Framework tự bắt exception” không đảm bảo việc tạo response hoặc telemetry là an toàn.

## 62. Logging mặc định có thể tạo rò rỉ hoặc log injection

Một số logging middleware tự lưu URL, query string, body, headers hoặc stack traces theo cấu hình. Tùy endpoint, các trường này có thể chứa:

- Tokens/signatures và query params nhạy cảm.
- PII/customer data.
- SQL bind values.
- HTML/script/control characters.
- Prompt/tool outputs.
- Password reset links.
- Signed object URLs.

Vấn đề bảo mật:

- **Sensitive data exposure:** thông tin đi vào log vượt nhu cầu.
- **Log injection:** raw newline/control characters giả mạo event line.
- **Excessive storage/resource usage:** body lớn trong log.
- **Cross-tenant access:** nhân viên/consumer log nhìn thấy dữ liệu không thuộc quyền.

Không chỉ dựa “logging của framework được bật mặc định”. Xây structured, bounded logging, redact chính xác và kiểm access/retention trên collector.

## 63. CSP và WAF là phòng vệ bổ sung, không sửa sink

Một CSP ở browser có thể chặn một số script executions, nhưng:

- Có thể đang Report-Only, không enforce.
- Có thể có broad origins, inline scripts hoặc bypass contexts.
- Không thay output encoding.
- Không chặn SQL/NoSQL/OS command ở backend.
- Không thay per-resource authorization.
- Không chứng minh DOM luôn dùng safe sinks.

WAF có thể chặn signatures nhưng:

- Có false positives/false negatives.
- Parser normalization có thể khác backend.
- Alternate ingress/worker bypass edge.
- Signature chỉ nhìn input không biết dataflow.
- Rule có thể ở detect-only mode.

**CSP/WAF phải được đo trong cấu hình thực tế** và chỉ là defense-in-depth. Một test kiểm input được reject ở edge không chứng minh backend không có unsafe query builder.

## 64. CORS mặc định không là server-side access control

CORS là cơ chế browser-enforced liên quan quyền JavaScript từ origin khác đọc responses trong những tình huống nhất định. Nó **không** tự:

- Chặn non-browser clients.
- Xác thực caller.
- Authorize từng resource.
- Ngăn injection vào DB/CLI.
- Bảo vệ CSRF trong mọi tình huống.
- Thay origin/destination allowlist cho SSRF.
- Bảo vệ API token nếu response endpoint sai quyền.

Một app có CORS strict vẫn cần authentication, authorization, data shape validation và safe sinks. Ngược lại cấu hình CORS quá rộng có thể làm tăng rủi ro đọc dữ liệu từ browser trong một số tình huống; kiểm credentials/origin policy theo use case.

## 65. Rate limit mặc định không bảo vệ một request đắt đỏ

Rate limit thường đếm requests, không ước lượng cost thực tế. Một request duy nhất có thể:

- Parse JSON/XML quá sâu hoặc quá rộng.
- Gây regex backtracking.
- Trigger heavy DB aggregate.
- Render PDF/image quá lớn.
- Gọi tool nhiều lần.
- Tạo dữ liệu output khổng lồ.
- Gây queue backlog và OOM.

Kết hợp:

- Request wire/decoded bytes.
- Parser depth/node/field budgets.
- Query timeout/result caps.
- Per-principal and tenant expensive-operation quotas.
- Concurrency/admission control.
- Bounded responses/tool outputs.
- Cancellation/backpressure và retry policies.

Đừng coi “middleware throttling đã cài” là một phép chứng minh chống DoS/resource amplification.

## 66. SAST đã bật không có nghĩa mọi injection sink đã được quét

SAST rule packs phụ thuộc:

- Language/parser/framework support.
- Source/sink/sanitizer models.
- Build extraction và dependency resolution.
- Taint flow qua helper/callback/async.
- Scan paths/exclusions.
- Tool/rule versions.
- Generated code và stored procedures.
- Workers hoặc frontend ở repository khác.
- Scan timeout/error/suppression.

Ví dụ rule chỉ bắt `request.args → cursor.execute(sql)` có thể bỏ qua raw SQL ở task queue hoặc dynamic identifiers do REST DTO cung cấp.

Một SAST PASS phải ghi **coverage, engine health và phạm vi**, không được diễn đạt “no injection across app”. Rule false positives nên được sửa model/triage, không ignore toàn bộ sink family.

## 67. Test matrix: phải thử both safe path và escape hatch

| Boundary | Positive test | Negative test |
|---|---|---|
| SQL values | Request value được bind, query source constant | User text thành SQL source bị reject |
| SQL identifiers | Allowed sort map trả constant | Unknown/raw column bị reject |
| NoSQL | DTO scalar tạo approved filter | Nested operator object không tới `find` |
| Shell | Fixed executable + validated operand | Unknown option/unsafe path không chạy |
| Template | User text render thành text | User text không thành template source |
| XSS | JSX/DOM text render literal | Raw HTML sink với user text bị chặn/được sanitize |
| XPath/LDAP | Variables/valid filter builder | Concatenation vào expression bị phát hiện |
| XML | DTD/external resolution disabled | External resource attempt không xảy ra |
| SSRF | Approved URL có thể fetch | Redirect sang denied destination bị chặn |
| Tool | Approved actor/action/resource chạy | Forged model args không tạo side effect |
| Worker | Authenticated job/DTO được xử lý | Raw/untrusted malformed event bị reject |
| Error | Safe failure, bounded response | Policy timeout không Permit/không enqueue |

Test cần chạy **trên same effective version/config** mà ứng dụng deploy; một unit test gọi service trực tiếp có thể bỏ qua middleware route thực.

## 68. Viết test xác nhận value binding và no side effect

Ví dụ minh họa bằng Python:

```python
from unittest.mock import Mock
import pytest

def lookup(cursor, email):
    cursor.execute(
        "SELECT id FROM users WHERE email=%s",
        (email,),
    )

def test_user_text_is_bound_not_interpolated():
    cursor = Mock()
    sample = "O'Brien"
    lookup(cursor, sample)
    cursor.execute.assert_called_once_with(
        "SELECT id FROM users WHERE email=%s",
        (sample,),
    )

def test_invalid_sort_rejected_before_db():
    db = Mock()
    def checked_sort(key):
        options = {"newest": "created_at DESC"}
        if key not in options:
            raise ValueError("invalid sort")
        return options[key]

    with pytest.raises(ValueError):
        checked_sort("unexpected")
    db.execute.assert_not_called()
```

Đây là **test sketch cho invariant code**, không chứng minh driver/database dùng đúng parameter syntax hay app đúng authorization. Integration tests cần nối thực tế HTTP/DTO/repository, kiểm returned IDs/tenant và effective DB role.

## 69. Property-based testing: tìm nơi default bị bypass

Tạo dữ liệu synthetic, bounded:

- Strings có quotes, Unicode, control characters.
- Arrays/object nested/unknown fields.
- Duplicated keys nếu parser hỗ trợ.
- URL scheme, hosts, percent encodings, redirects.
- File path segments và platform separators.
- Template-looking text và HTML entities.
- JSON→queue→worker serialization.
- Dynamic SQL sort keys.
- Outbound tool actions trên wrong-tenant resource.
- Error/timeout/Indeterminate outcomes.

Properties:

1. User-controlled scalar không thay query source grammar.
2. Invalid DTO không tạo DB/queue/tool side effects.
3. Browser plain-text output không tạo active HTML.
4. Resource B không thể bị principal A truy cập.
5. Safe behavior không đổi khi request đi qua gateway/worker path thực.
6. Budget exceed → bounded reject, không unsafe fallback.

Không chạy unbounded fuzzing trên production; use local isolated fixtures và đo memory/time.

## 70. Framework upgrade: nơi mặc định có thể đổi

Một checklist khi nâng phiên bản:

1. Pin old/new versions và dependency/adapter matrix.
2. Đọc migration notes về parsing, escaping, validation, serialization.
3. Kiểm những flags bị deprecated/renamed.
4. Kiểm template autoescaping và safe HTML modes.
5. Kiểm ORM raw query overloads, parameter binding, query DSL.
6. Kiểm XML/deserialization parser defaults/limit.
7. Kiểm authn/authz middleware order và route registrations.
8. Kiểm trusted-proxy, forwarded headers và URL normalization.
9. Kiểm schema coercion/unknown-field semantics.
10. Chạy positive/negative security regression corpus trước/sau.
11. Scan helper/escape-hatch usage bằng SAST/code review.
12. Canary with telemetry và xác minh các paths dùng trong production.

Không khẳng định framework version mới “tự an toàn hơn” nếu project đã giữ legacy options hoặc custom wrappers bypass.

## 71. CI/CD: biến assumption thành kiểm tra tự động

Một pipeline bảo mật có thể:

```text
Dependency and framework version lock
  → parse/lint effective config contracts
  → SAST/custom rules for raw sinks
  → unit tests for invariants
  → integration tests including middleware/workers
  → cross-tenant and no-side-effect assertions
  → synthetic fuzz/boundary tests
  → deploy canary and observe runtime controls
```

Đặc biệt:

- Scanner thất bại/partial không tự là pass.
- Security tests phải chạm real framework pipeline khi assertion liên quan middleware.
- Không chạy tests với admin DB role nếu production dùng runtime role khác.
- Cấu hình test không được vô tình an toàn hơn production.
- Ghi engine/rule versions trong CI artifacts.
- Baseline/suppressions có owner/expiry, không ignore toàn package.

## 72. Kiểm effective defaults ở môi trường đang chạy

Một checklist vận hành theo lớp:

| Lớp | Bằng chứng cần xem |
|---|---|
| Framework router | Active routes, middleware order, accepted methods |
| Parser/DTO | Effective schema/unknown key/size behavior |
| Template renderer | Autoescape enabled where needed, safe/raw callsites |
| DB adapter | Parameterization at driver, query-source contracts |
| SQL/NoSQL query | Runtime role, tenant filters, allowed operators |
| XML/deserializer | Actual resolver and constructor policy |
| Browser | DOM sinks, CSP enforce/report-only mode |
| Gateway/WAF | Deployed rule mode, parser canonicalization |
| Worker | Message schema/authn/authz, retry and error behavior |
| Tool gateway | Verified actor/resource, effective grants, output limits |
| OS/container | UID, mounts, capabilities, egress, runtime identity |
| Observability | Redaction, audit provenance, coverage and retention |

Không in credentials hoặc PII để “chứng minh config”. Dùng introspection, tests và restricted evidence đủ mục đích; mỗi chứng cứ cần version/time window.

## 73. Case study 1: ORM an toàn nhưng báo cáo có raw ORDER BY

### Bối cảnh giả định

Ứng dụng dùng ORM cho CRUD. Một endpoint báo cáo tự ghép `req.query.sort` vào `ORDER BY` để hỗ trợ bộ lọc nâng cao.

### Assumption sai

> “Vì chúng tôi dùng ORM, toàn bộ SQL sẽ tự parameterized.”

### Dataflow

```text
HTTP query.sort
  → report controller
  → raw SQL fragment
  → ORM/native query escape hatch
  → database
```

### Bài học và remediation

- Bind scalar filters.
- Map sort keys vào server-owned constants.
- Review all raw-query callsites.
- Runtime DB role không có DDL/admin grants.
- Tenant scope và selected fields được authorize.
- Test valid sort và invalid sort **không query DB**.
- Không dùng regex đơn giản cho dynamic column names.
- Giữ SAST rule phát hiện raw SQL interpolation.

**Lời hứa của ORM chỉ đúng tại API đã thiết kế giữ values là data.**

## 74. Case study 2: JSON/Mongoose mặc định vẫn để raw filter

### Bối cảnh giả định

Node API nhận `filter` JSON, gọi `validateSearch` nhưng sau đó truyền `req.body.filter` thẳng tới `collection.find`.

### Assumption sai

> “ODM đã cast/sanitize query và JSON parser đã kiểm syntax.”

### Root cause

```javascript
const dto = validateSearch(req.body);
const results = await collection.find(req.body.filter).toArray();
```

Schema validator đã bị bỏ qua ở nơi sử dụng. Những keys lạ/nested operators có thể đi tới query DSL, tùy driver.

### Sửa

```javascript
const dto = validateSearch(req.body);
const filter = {
  tenantId: req.auth.tenantId,
  status: dto.status
};
const results = await collection.find(filter).limit(100).toArray();
```

Cần thêm result authorization/limits, strict schema tests và real adapter integration test. Không suppress alerts chỉ vì có tên `validateSearch` trong cùng function.

## 75. Case study 3: JSX text safe nhưng admin view dùng raw HTML

### Bối cảnh giả định

Frontend dùng React. Phần lớn fields render qua JSX text binding, nhưng admin view có một rich-description panel dùng `dangerouslySetInnerHTML` với nội dung lấy từ database.

### Assumption sai

> “React escape output nên XSS không thể xảy ra.”

### Review

- Nội dung từ DB có thể là stored user input.
- JSX text mode và raw HTML sink có semantics khác.
- Nếu chỉ cần text, đổi sang JSX text rendering.
- Nếu cần rich HTML, dùng sanitizer theo policy/allowlist và kiểm production path.
- Kiểm CSP như defense-in-depth, không lấy làm lý do giữ unsafe source.
- Test DOM với harmless markup-looking strings và script-safe assertions.
- Xem cùng field còn dùng ở email/CSV/template không.

**Framework an toàn ở text binding không tự bảo vệ raw HTML escape hatch.**

## 76. Case study 4: XML parser ở API an toàn, worker tái parse raw

### Bối cảnh giả định

API dùng XML parser với DTD bị cấm. Tuy nhiên partner document vẫn lưu raw bytes trong queue; worker dùng thư viện XML khác với cấu hình chưa được kiểm.

### Assumption sai

> “Chúng tôi đã tắt external entities ở ingress, vì vậy tất cả XML consumers an toàn.”

### Hậu quả có thể xảy ra

- Worker thử external URI resolution.
- Entity expansion/large tree gây memory pressure.
- File/network permissions cho worker quá rộng.
- XPath query builder trong worker ghép untrusted text.

### Remediation

- Harden parser ở mọi consumer.
- Truyền approved typed data thay raw bytes khi phù hợp.
- Giới hạn bytes/depth/nodes/time và queue prefetch.
- Network/FS confinement.
- Test blocked resolution bằng dummy endpoints.
- XPath value binding và authorization riêng.
- Không dùng parser “fallback permissive” cho tương thích.

## 77. Case study 5: agent default tool calling thiếu authorization

### Bối cảnh giả định

Một RAG assistant tóm tắt tài liệu. Framework tự trích xuất tool call arguments theo JSON schema. Một tài liệu ngoài nguồn gốc tin cậy có chỉ dẫn gọi export tool.

### Assumption sai

> “LLM framework đảm bảo tool calls hợp lệ; prompt đã dặn không xuất dữ liệu.”

### Kiểm tra và sửa

1. Xác minh request user: summarize hay export?
2. Tool arguments do model tạo không có authority.
3. Tool gateway cần verified principal, action/resource/destination policy.
4. Action nhạy cảm có thể cần confirmation theo policy.
5. Runtime tool account có quyền tối thiểu.
6. Tool output/request size và iteration caps.
7. Indeterminate policy → Deny, không execute.
8. Kiểm database/export/queue side effects.
9. Test synthetic malicious-instruction documents trong sandbox.
10. Ghi blocked attempt khác confirmed unauthorized tool execution.

**Prompt và JSON schema là hỗ trợ; authorization nằm ở trusted tool boundary.**

## 78. Checklist chống anti-pattern “Tin framework default”

- [ ] Mỗi claim “framework tự bảo vệ” có phiên bản, API và context cụ thể.
- [ ] Đã phân biệt default ở thư viện, starter project và deployed runtime.
- [ ] Đã kiểm effective config sau environment/feature flags/proxy overrides.
- [ ] Source→transform→sink được mô tả cho inputs quan trọng.
- [ ] Parser, validation, authn, authz và safe interpreter APIs là tests riêng.
- [ ] HTTP/JSON/XML/GraphQL/queue sources được mô hình hóa đúng.
- [ ] SQL scalar values dùng bound arguments.
- [ ] Dynamic SQL identifiers/sorts dùng server-owned allowlist.
- [ ] ORM raw query, JPQL/HQL/native SQL escape hatches được kiểm.
- [ ] Stored procedures không tạo dynamic SQL từ raw input.
- [ ] NoSQL filters/operators chỉ đến từ approved DTO/DSL.
- [ ] Query results giới hạn rows/bytes/time.
- [ ] Schema reject unknown fields và unexpected nested objects theo contract.
- [ ] Duplicate keys/ambiguous encodings có policy rõ.
- [ ] Reverse proxy và backend thống nhất normalized resource identity.
- [ ] HTML text và raw HTML sinks được phân biệt.
- [ ] Autoescape thực sự bật ở template path liên quan.
- [ ] Render-data không bị compile thành template source.
- [ ] Browser DOM sinks `innerHTML`/`v-html`/raw HTML được review.
- [ ] URL schemes/origins/redirects được kiểm riêng với HTML encoding.
- [ ] Shell command source không ghép user text.
- [ ] Argument injection được đánh giá theo CLI parser contract.
- [ ] LDAP/XPath grammar được xây bằng API phù hợp.
- [ ] XML parser disable external resources và có resource budgets.
- [ ] Deserializers giới hạn allowed types/constructors.
- [ ] Header, email và CSV consumers có field-specific controls.
- [ ] File/path/object keys dùng trusted resource mapping và confinement.
- [ ] SSRF destinations/IP/redirect/egress policy được enforce.
- [ ] Worker revalidates messages/principal/resources, không tin HTTP middleware.
- [ ] Tool executor kiểm action/resource độc lập với model.
- [ ] RAG documents/tool outputs được coi là untrusted.
- [ ] Authentication không được dùng thay object authorization.
- [ ] Cache keys và results không vượt tenant/permission scope.
- [ ] Error/fallback/timeout/Indeterminate paths fail closed.
- [ ] Debug/logging không lộ raw payload, tokens hoặc PII.
- [ ] WAF/CSP/CORS không được coi là thay source/sink controls.
- [ ] Rate limits đi cùng bytes/depth/complexity/concurrency budgets.
- [ ] SAST scan health/coverage, versions và suppressions được kiểm.
- [ ] Tests có valid và malicious-looking-but-benign data.
- [ ] Negative tests khẳng định no DB/queue/file/tool side effects.
- [ ] Cross-tenant tests dùng runtime permissions phù hợp.
- [ ] Framework upgrade có differential security tests.
- [ ] Canary xác minh effective policy trên mọi replicas/regions.
- [ ] Temporary exceptions có owner, expiry và audit trail.
- [ ] Không tuyên bố toàn hệ thống an toàn chỉ vì một security switch.
- [ ] QA học thuật chuyên môn được thực hiện ở bước riêng của quy trình.

## 79. Bài tập thực hành: kiểm chứng “framework bảo vệ mặc định”

Hệ thống giả định:

```text
Express API
  → JSON parser
  → search DTO
  → MongoDB query or raw SQL reporting
  → background export queue
  → template-rendered admin page
  → AI assistant and export tool
```

Nhà phát triển nói:

> “Tất cả đều an toàn vì Express parse JSON, ORM parameterize, React escape HTML và agent có system prompt.”

### Yêu cầu

1. Liệt kê ít nhất sáu **assumptions** trong phát biểu.
2. Cho mỗi assumption, chỉ ra API/callsite/config cần kiểm.
3. Tìm source từ HTTP, database, queue, tool output.
4. Xác định SQL source-value separation và dynamic sort allowlist.
5. Xác định NoSQL operator/object passthrough.
6. Xác định raw HTML/DOM sink và template source/data separation.
7. Xác định middleware route/worker coverage.
8. Xác định tenant-level authz cho export và admin view.
9. Kiểm tool policy trước model-proposed export.
10. Đề xuất positive/negative tests có side-effect oracle.
11. Đánh giá độ phủ SAST và deployment config.
12. Viết checklist trước khi team có thể tuyên bố các đường này an toàn trong phạm vi đã kiểm.

### Gợi ý đáp án

- Express JSON parsing ≠ strict DTO/authorization.
- ORM value binding ≠ raw query/identifier/tenant protection.
- React JSX text escaping ≠ raw HTML/DOM safety.
- Agent system prompt ≠ verified tool authorization.
- HTTP middleware ≠ worker validation.
- Input validation ≠ output encoding.
- Timeouts/rate limits ≠ memory/cost bounds.
- Query result caching ≠ resource ownership.
- Tests phải chạy qua deployed-like path và assert **effects không xảy ra khi denied**.

Bài làm đạt yêu cầu khi mỗi nhận định có **tên boundary, cơ chế bảo vệ, cấu hình hiệu lực và bằng chứng kiểm thử**, thay vì nói chung “framework hiện đại đã an toàn”.

## 80. Tổng kết

**Tin framework default** là anti-pattern nguy hiểm vì dễ biến một cơ chế an toàn **có điều kiện** thành kết luận “ứng dụng đã được bảo vệ toàn diện”. Framework có thể giúp tham số hóa SQL values, escape template text hoặc parse/validate DTO, nhưng ứng dụng vẫn quyết định khi nào input trở thành query grammar, HTML markup, shell argument, LDAP/XPath expression, network destination hay AI tool action.

Sáu nguyên tắc:

1. **Bắt đầu từ dataflow và trust boundary.** Source nào do ai kiểm soát, tới sink nào, qua những transform nào?
2. **Dùng đúng primitive an toàn.** Parameter binding, trusted identifier mapping, typed NoSQL DSL, fixed argv, template data-binding và safe DOM APIs có scope khác nhau.
3. **Không nhầm feature với policy.** Parsing ≠ validation; authentication ≠ authorization; escaping ≠ allowed destination; model/tool schema ≠ granted capability.
4. **Kiểm escape hatches và error paths.** Raw SQL, raw HTML, custom template compile, dynamic CLI, XML fallback và worker reparse thường vượt khỏi “đường chuẩn” của framework.
5. **Xác minh effective runtime behavior.** Version, config, middleware order, proxy rewrites, DB/IAM grants, feature flags, workers và deployment đều có thể đổi kết quả.
6. **Chứng minh bằng tests và quan sát.** Positive/negative regression, cross-tenant/side-effect assertions, scan coverage và canary là bằng chứng tốt hơn một khẩu hiệu “default secure”.

Một quy trình thực tế:

```text
Inventory framework and runtime versions
  → list untrusted sources and interpreter sinks
  → review default behavior and escape hatches
  → define explicit validation, binding and authorization invariants
  → test normal, invalid, cross-tenant and error paths
  → verify deployed effective config and actual side effects
  → monitor drift, upgrades and new framework wrappers
```

Mục tiêu không phải phủ nhận lợi ích của framework: **sử dụng framework đúng làm giảm đáng kể lỗi bảo mật**. Nhưng cần thay niềm tin mơ hồ vào “default” bằng **bảo đảm có phạm vi, có cấu hình kiểm chứng, có tests, có người chịu trách nhiệm và có khả năng phát hiện khi đường xử lý thay đổi**.
