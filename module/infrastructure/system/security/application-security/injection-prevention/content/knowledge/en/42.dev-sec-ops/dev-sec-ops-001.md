# SAST injection rule: thiết kế và vận hành quy tắc phân tích mã nguồn để phát hiện injection

> **Chương:** DevSecOps  
> **Bài học:** SAST injection rule  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu lỗ hổng injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích SAST, injection rule và các giới hạn của kiểm tra tĩnh.
2. Phân biệt **syntax/pattern rule**, **taint/data-flow rule**, **semantic query**, **policy rule** và cảnh báo dependency scanner.
3. Xác định source, sink, sanitizer, validator, propagator, trust boundary và authorization guard trong code thực.
4. Viết quy tắc ưu tiên hành vi **data → executable/query syntax**, không chỉ tìm một danh sách ký tự đáng ngờ.
5. Đọc và kiểm tra ví dụ Semgrep-style YAML, tư duy CodeQL data-flow và các phát hiện thủ công cho SQL, NoSQL, OS command, LDAP/XPath, template, XSS, headers và prompt injection.
6. Phân tích đường đi qua controller, helper, repository, callbacks, async worker và stored data.
7. Tách SQL value parameterization khỏi dynamic identifier allowlist và các ngoại lệ ngữ cảnh khác.
8. Xây positive/negative rule tests, test corpus, precision/recall và quy trình triage có chứng cứ.
9. Cấu hình CI gate, rule packs, baseline, suppressions, ownership, versioning và rollout giảm nhiễu.
10. Chuyển một finding thành bản sửa code và regression test, không tuyên bố an toàn tuyệt đối khi scan PASS.

## 1. SAST injection rule là gì?

**Static Application Security Testing (SAST)** kiểm tra mã nguồn, biểu diễn trung gian hoặc artifact biên dịch mà không nhất thiết phải vận hành toàn bộ hệ thống.

Một **injection rule** mô tả những cấu trúc hoặc luồng dữ liệu có thể khiến giá trị ít tin cậy trở thành cú pháp được interpreter thực thi.

Ví dụ một quy tắc có thể báo khi:

```python
sql = "SELECT id FROM users WHERE name = '" + user_name + "'"
cursor.execute(sql)
```

vì `user_name` có thể ảnh hưởng **SQL source**. Trong khi đoạn sau dùng driver parameter binding:

```python
cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (user_name,)
)
```

giữ `user_name` ở vai trò **giá trị dữ liệu**.

SAST không chạy SQL thật và không tự chứng minh actor có thể khai thác endpoint. Nó đưa ra **giả thuyết có căn cứ về cấu trúc hoặc data-flow**, cần review reachability, API semantics, authorization và tests.

## 2. Vì sao phát hiện injection khó hơn tìm từ khóa?

Không thể chỉ tìm:

- `execute(`.
- `innerHTML`.
- `eval(`.
- `subprocess.run`.
- `renderString`.
- `xpath(`.
- `find(`.

Các API này có thể nhận input an toàn hoặc không tùy cách xây dữ liệu.

Ví dụ:

```python
query = "SELECT id FROM users WHERE id = %s"
cursor.execute(query, (user_id,))
```

có `execute` nhưng không ghép input vào source. Ngược lại:

```python
query = make_query_from_sort_field(request.args["sort"])
cursor.execute(query)
```

không có dấu nháy hay `+` cạnh sink, nhưng đường đi có thể vẫn nguy hiểm nếu helper dựng SQL từ input.

**Rule tốt mô tả quan hệ source–transformation–sink với ngữ cảnh**, không chỉ nhận diện sự tồn tại của một lời gọi hàm.

## 3. Các thuật ngữ trong SAST data-flow

| Thuật ngữ | Vai trò | Ví dụ |
|---|---|---|
| **Source** | Nguồn dữ liệu có thể do bên ít tin cậy kiểm soát | `request.args["sort"]` |
| **Sink** | Điểm data có thể thành cú pháp/quyền/side effect | `cursor.execute(sql)` |
| **Taint** | Nhãn phân tích cho biết giá trị có ảnh hưởng từ source | `sort` truyền qua helper |
| **Propagation** | Quy tắc truyền taint qua phép gán/hàm/object | `x → normalize(x) → y` |
| **Sanitizer** | Thao tác được chứng minh ngăn loại sink cụ thể | HTML text encoder cho HTML text sink |
| **Validator** | Hạn chế type/range/allowlist, thường không là sanitizer toàn cục | `status in {"open","closed"}` |
| **Barrier** | Điều kiện/operation khiến đường gây nguy hại không thể đi tiếp theo model | Typed constant enum mapping |
| **Trust boundary** | Điểm dữ liệu chuyển giữa miền thẩm quyền | HTTP→API, queue→worker |
| **Finding** | Vị trí, đường đi và lập luận do analyzer báo | Request input reaches SQL source |
| **False positive** | Cảnh báo nhưng không vi phạm invariant trong ngữ cảnh thật | Constant fragment from allowlist bị gắn taint |
| **False negative** | Rule không báo một trường hợp nguy hiểm có thật | Wrapper không được model hóa |

Các công cụ có thuật ngữ và semantics riêng. Không coi một method tên `sanitize` mặc nhiên làm mất taint.

## 4. Data flow khác control flow

**Data flow** trả lời “giá trị này từ đâu tới?”. **Control flow** trả lời “điều kiện nào cho phép đoạn code chạy?”.

```python
def search(req, db):
    sort = req.args["sort"]
    if sort not in SORTS:
        raise ValueError("invalid sort")

    return db.execute(build_query(sort))
```

Để kết luận:

1. `SORTS` là map các hằng server-owned hay set những strings có thể ghép trực tiếp?
2. `build_query` có dùng raw `sort` hay dùng constant SQL fragment?
3. Có catch/fallback bypass validator không?
4. `db.execute` nhận query source hay prepared statement object?
5. `req.args` là client-controlled source.
6. Hành động DB còn cần tenant scoping/authorization.

Một taint engine chỉ truyền nhãn mà không hiểu **branch condition**, có thể báo dư. Một engine hiểu branch condition nhưng không biết helper có interpolation có thể bỏ sót.

## 5. Ngữ cảnh của module Injection Prevention

Trong một module bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, không thể tạo một generic “escape user input” rule cho mọi sink.

```text
Untrusted HTTP / file / queue / DB / document
                  |
                  v
          Parsing and transformation
                  |
                  +--> SQL/NoSQL query builder
                  +--> OS command / CLI
                  +--> LDAP / XPath expression
                  +--> Template compilation
                  +--> HTML / DOM / header / CSV
                  +--> URL fetch / network
                  +--> LLM tool action
```

Mỗi sink có **grammar, authority và output semantics riêng**.

Ví dụ HTML escaping có thể bảo vệ text trong HTML nhưng không được coi là sanitizer cho SQL. SQL parameterization không tự bảo vệ một dynamic `ORDER BY` identifier. JSON parsing không tự loại NoSQL operator objects.

## 6. Threat modeling trước khi viết rule

Trước mỗi rule, viết rõ:

- **Asset:** database, session, file, cloud data, tenant records, tool capabilities.
- **Threat actor:** anonymous user, authenticated user, partner, document author, compromised service.
- **Source:** chính xác API/field/representation nào attacker có thể ảnh hưởng.
- **Transform:** parsers, normalize/decode, serializers, cache, mapping.
- **Sink:** API nào biên dịch/thực thi grammar hoặc side effect.
- **Invariant:** dữ liệu không thể đổi cấu trúc truy vấn/lệnh hay vượt quyền.
- **Safe mechanism:** binding, server-owned template, typed DSL, safe DOM.
- **Unsafe mechanism:** interpolation/raw DSL/eval/compile.
- **Reachability:** route, call graph, deployment constraints.
- **Outcome:** read/write/exec, output HTML, network/tool call.
- **Test oracle:** query AST/argv/DOM/selected IDs/side effects.

Ví dụ invariant:

> Mọi request value `status` chỉ được đi vào `cursor.execute` dưới dạng bound argument; nó không thể thay SQL source string.

Một invariant như vậy phù hợp với rule và test hơn câu “chặn ký tự nháy đơn”.

## 7. Các dạng SAST rule

| Loại | Câu hỏi | Ví dụ |
|---|---|---|
| AST pattern | Có dùng API nguy hiểm hoặc cấu trúc anti-pattern không? | `shell=True` |
| Taint/data flow | Untrusted value có đến sink qua transforms không? | User → SQL source |
| Interprocedural | Có luồng qua nhiều hàm/method không? | Controller → repo |
| Semantic query | Có ràng buộc type/AST/call relationships không? | CodeQL query |
| Configuration rule | Chính sách chạy có làm tăng rủi ro không? | Debug enabled, unsafe template options |
| Dependency rule | Thư viện có lỗ hổng đã biết không? | Vulnerable parser release |
| Secret scanner | Credentials có bị lộ trong code không? | Hardcoded token |
| Custom model | Framework-specific sources/sinks/sanitizers | Homegrown ORM wrapper |

**Một dependency alert hoặc secret finding không nên được trình bày như direct evidence của SQL injection.** Chúng có thể liên hệ đến blast radius nhưng thuộc lớp phát hiện khác.

## 8. Rule pattern-based: giá trị và giới hạn

Pattern rule phù hợp với cấu trúc rõ ràng:

```python
subprocess.run(command, shell=True)
```

Nó giúp review lời gọi shell. Nhưng:

- `command` có thể là hằng do server sở hữu.
- `shell=True` là yếu tố cần review, không tự chứng minh attacker control.
- Đường nguy hiểm có thể qua `os.system`, `Popen`, helper hoặc framework khác.
- Một rule `shell=True` có thể không tìm argument injection khi `shell=False` mà user kiểm soát flags.
- String concatenation không luôn là vấn đề nếu chỉ xây log message với structured escaping.

Kết quả pattern rule nên phân loại **anti-pattern/candidate**; cần data-flow và context để đánh giá reachability.

## 9. Rule taint-based: nguồn đến điểm diễn giải

Mô hình:

```text
HTTP request field (source)
        |
        v
helper / formatter / f-string
        |
        v
SQL query source argument (sink)
        |
        v
Finding if untrusted influence reaches SQL source
```

Taint rule phải phân biệt **đối số SQL source** và **tuple bindings** trong:

```python
cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (request.args["name"],)
)
```

Nếu gắn toàn bộ `cursor.execute(...)` làm sink, analyzer có thể báo sai cả giá trị được bind an toàn. Model nên tập trung vào **query text / query AST / identifier grammar position**.

## 10. Context-sensitive sanitizer là gì?

Một thao tác “an toàn” phải khớp đúng sink:

| Mechanism | An toàn trong ngữ cảnh | Không tự bảo vệ |
|---|---|---|
| Prepared statement binds | SQL scalar values | SQL identifiers/keyword positions |
| Server-owned enum→constant mapping | Allowed identifiers/sort fragments | Arbitrary string interpolation khác |
| HTML text encoding | HTML text | Inline JavaScript/CSS/URL policy |
| `textContent` | DOM text insertion | URL navigation, rich HTML sanitizer |
| LDAP value escaping/builder | LDAP filter value | XPath/SQL/OS arguments |
| XPath variable binding | XPath scalar values | Dynamic function/path/attribute names |
| Shell-free argv array | Shell source parsing | CLI option/argument injection |
| Strict DTO schema | Types/fields/ranges | Authorization/SQL bind/output encoding |
| URL allowlist | Approved parsed destinations (nếu triển khai đủ) | DNS rebinding/redirect/egress nếu không kiểm |
| Tool gateway guard | Action/resource authorization | Parser/resource limits ở tool inputs |

Đừng cấu hình một `sanitizeUserInput` thành sanitizer chung chỉ vì tên của hàm nghe đúng.

## 11. Source không chỉ là HTTP body

Các nguồn cần model:

- Query, path, body, headers, cookies.
- GraphQL variables.
- WebSocket message data.
- gRPC metadata và message fields.
- CLI flags trong ứng dụng phục vụ end users.
- Uploaded files/CSV/XML/JSON.
- Partner webhooks và third-party API results.
- Database fields từng chứa user content.
- Queue messages và background job payloads.
- Cache contents có provenance không chắc chắn.
- Environment/config có thể do operator khác quyết định.
- Retrieved web pages, emails, documents và tool outputs cho LLM.
- Browser URL/hash/local state khi client-side XSS là mục tiêu.

Một dữ liệu được đọc từ database hoặc queue vẫn có thể gây **second-order injection**. Model cần phân biệt trusted code constants với stored user content.

## 12. Sink không chỉ là execute()

Một danh sách khởi tạo:

| Injection family | Sink đáng review |
|---|---|
| SQL | `execute(queryText)`, raw ORM/native query |
| NoSQL | `find(rawObject)`, dynamic operators/query DSL |
| OS command | Shell eval/exec, command constructors |
| Argument | CLI argv flags/operands không được kiểm |
| LDAP | Filter expression compiler/builder |
| XPath | `xpath(expr)`, expression compiler |
| Template | `from_string`, dynamic template compile |
| XSS | `innerHTML`, `dangerouslySetInnerHTML`, unsafe template raw output |
| Headers | Dynamic HTTP header construction với control chars |
| CSV | Spreadsheet-export cells có thể bị diễn giải formula |
| URL/SSRF | HTTP client network fetch/redirect |
| File path | File open/archive extract theo untrusted path |
| Deserialization | Unsafe object/polymorphic loader |
| LLM tools | Model-proposed call đến privileged executor |

Hàm tên `render`, `search` hoặc `query` có thể chỉ là wrapper. Muốn bao phủ đúng phải xác định **API cuối cùng diễn giải input**.

## 13. Phân loại severity: không đếm chuỗi đáng ngờ

Một cảnh báo có thể:

- Có injection construction thật nhưng chỉ dùng hằng internal.
- Có untrusted interpolation reachable trong internal-only service.
- Có query execution nhưng role DB read-only.
- Có cross-tenant disclosure do thiếu authz, dù query parameterized.
- Có template compilation trên dữ liệu user trong sandbox restricted.
- Có runtime resource limit giảm DoS nhưng không chặn injection.
- Chỉ là pattern trùng cú pháp, không thể đi đến sink thực.

Báo cáo cần tách:

1. **Confidence:** cơ chế source→sink có thật không?
2. **Reachability:** có entrypoint attacker-controllable không?
3. **Impact:** quyền DB/OS/tool, dữ liệu và tenant scope.
4. **Compensating controls:** runtime least privilege, egress, authorization, CSP.
5. **Residual risk:** những gì chưa xác minh.

Không tự gắn `critical` chỉ vì một pattern match vào `eval`; cũng không bỏ qua nguy cơ chỉ vì endpoint trả 500.

## 14. AST pattern khác regex grep

Regex grep hữu ích để khám phá nhanh:

```text
grep("exec(")
grep("innerHTML")
grep("SELECT")
```

Nhưng có thể khớp comments, string literals, tên hàm khác hoặc bỏ lỡ AST tương đương.

AST-aware rule hiểu cấu trúc:

- Function call và argument positions.
- Member access.
- Literal vs interpolated expression.
- Assignment và scope.
- Certain boolean/type constraints.
- Nested expression forms.

Tuy nhiên AST pattern cũng có giới hạn:

- Reflection/dynamic property lookup.
- Metaprogramming.
- Custom DSL.
- Generated code.
- Cross-language serialization.
- Runtime-specific overloads.

**Độ chính xác của AST match phụ thuộc parser và mô hình semantics**, không tự bảo đảm “bắt tất cả injection”.

## 15. Semgrep-style rule đơn giản: cảnh báo shell=True

Ví dụ cấu trúc rule YAML cho Python:

```yaml
rules:
  - id: python-shell-true-review
    languages: [python]
    severity: WARNING
    message: >
      Review shell=True; keep untrusted values out of shell
      command source and prefer fixed executables with argv.
    patterns:
      - pattern: subprocess.run(..., shell=True, ...)
```

Rule này hướng tới code gọi `subprocess.run` trực tiếp với `shell=True`, **không chứng minh giá trị là attacker-controlled**. Khi chạy rule thực tế:

- Test cú pháp matcher trên phiên bản Semgrep đã pin.
- Kiểm `subprocess.Popen`, `check_output`, `os.system` và wrappers.
- Định nghĩa “allowed with documented constant source” nếu policy cho exceptions.
- Không auto-fix `shell=True` thành `shell=False` nếu command argument vẫn là một string; cần chuyển sang argv đúng semantics.

**Ví dụ rule chỉ minh họa cấu trúc và cần rule-test verification trên tool version thực tế**, không được mặc nhiên coi đã chạy.

## 16. Semgrep taint rule: request input vào SQL source argument

Một ví dụ **minh họa** Semgrep taint mode trong Python:

```yaml
rules:
  - id: python-request-to-sql-source
    languages: [python]
    severity: ERROR
    message: >
      Request-controlled data reaches SQL query text.
      Bind scalar values and allowlist dynamic identifiers.
    mode: taint
    pattern-sources:
      - pattern: request.args[$KEY]
      - pattern: request.form[$KEY]
    pattern-sinks:
      - patterns:
          - pattern: $CUR.execute($SQL, ...)
          - focus-metavariable: $SQL
```

Giải thích:

- Source chỉ minh họa Flask-like access; phải thêm sources cho framework thực.
- Sink cố gắng tập trung **SQL source parameter**, không phải bound-value tuple.
- Rule có thể bỏ sót `executemany`, wrappers, ORM raw queries hoặc request handlers không dùng biến tên `request`.
- Nếu query text được chọn qua server-owned mapping, rule có thể cảnh báo dư nếu model không nhận ra barrier.
- Việc matcher/taint engine hỗ trợ các constructs và độ phủ interprocedural **phụ thuộc phiên bản, engine/edition và code shape**.
- Cần các test `ruleid`/`ok`, positive/negative fixtures hoặc cơ chế tương đương trước khi production enable.

Không copy ví dụ này rồi tuyên bố scanner đã bao phủ “SQL injection của toàn hệ thống”.

## 17. Source model theo framework phải có hợp đồng rõ

Một Python Flask application có thể dùng:

```python
request.args.get("q")
request.form.get("q")
request.json
request.get_json()
```

FastAPI có thể nhận typed parameters/Body models qua function signatures. Django dùng `request.GET`, `request.POST`, `request.body`. Node/Express dùng `req.query`, `req.params`, `req.body`; Spring MVC dùng `@RequestParam`, `@RequestBody`.

Không một pattern có tên `request` duy nhất bao phủ hết.

Cần review:

- Route/method mapping.
- Framework input objects.
- Custom deserializers/middleware.
- DTO transformations.
- Request aliasing.
- Event/queue sources.
- Direct service calls không đi qua controller.

**Taint source được model theo ngữ nghĩa API**, không chỉ theo tên biến tình cờ.

## 18. Parameterization: trường hợp an toàn phải vượt qua negative test

```python
user_name = request.args["name"]

cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (user_name,)
)
```

Một rule chỉ báo khi user text thành **first query-text argument** không nên báo case này chỉ vì user_name xuất hiện trong call.

Nhưng rule cần báo nếu:

```python
user_name = request.args["name"]
query = "SELECT id FROM users WHERE name = '" + user_name + "'"
cursor.execute(query)
```

Test cả hai trong cùng corpus để ngăn rule trở thành cảnh báo “mọi database calls”. Muốn kiểm SQL injection theo app thực, không được xem thêm `tenant_id` bind là đủ; còn phải xác minh per-resource authorization.

## 19. Dynamic SQL identifier là một rule riêng

SQL placeholders thường bind **values**, không đại diện tùy ý cho identifiers như table/column names, cũng không đại diện câu `ORDER BY created_at DESC`.

Sai:

```typescript
const sql =
  "SELECT id FROM orders ORDER BY " + req.query.sort;
```

Đúng hướng:

```typescript
const sortMap = {
  created_desc: "created_at DESC",
  amount_desc: "amount DESC"
} as const;

function selectedSort(raw: unknown): string {
  if (typeof raw !== "string" ||
      !Object.prototype.hasOwnProperty.call(sortMap, raw)) {
    throw new Error("invalid sort");
  }

  return sortMap[raw as keyof typeof sortMap];
}
```

Rule có thể tìm string interpolation trong SQL identifier positions hoặc paths từ query field vào raw fragment builder; cần negative cases cho trusted mapping. Một generic sanitizer `escapeSQL(raw)` không chứng minh dynamic identifiers an toàn.

## 20. Stored procedures và query DSL cũng có sink

Một stored procedure call có thể dùng binds:

```python
cursor.execute("CALL search_users(%s)", (name,))
```

nhưng procedure nội bộ lại dựng dynamic SQL từ `name`. SAST chỉ xem Python sẽ không thấy source trong PL/pgSQL hoặc T-SQL stored procedure.

Tương tự:

- ORM HQL/JPQL native query strings.
- Mongo-like filter object operators.
- Elastic/OpenSearch query DSL.
- Dynamic SQL in migrations/jobs.
- Search APIs nhận raw expression string.

Cần model **nhiều ngôn ngữ, driver boundary và custom query wrappers**; nếu analyzer không cross-language, ghi rõ coverage gap và có DB-side review/testing bổ sung.

## 21. NoSQL: cấu trúc object cũng có thể là executable query syntax

Sai:

```javascript
const filter = req.body.filter;
return collection.find(filter).toArray();
```

Đúng hướng:

```javascript
const dto = validateSearchBody(req.body);

const filter = {
  tenantId: req.auth.tenantId,
  status: dto.status
};

return collection.find(filter).limit(100).toArray();
```

SAST rule cần phân biệt:

- Raw request object/`spread` vào query object.
- Server-owned query object có scalar bound fields.
- Unexpected operators và nested objects.
- Dynamic field names và query modifiers.
- Schema validators reject unknown fields/types, nhưng không tự thay resource authorization.
- Validated DTO bị bỏ qua khi handler lại dùng raw body.

Một rule chỉ tìm `$ne` hay `$where` trong strings sẽ bỏ sót **operator injection bằng cấu trúc object**.

## 22. OS command: shell source và argv semantics

```python
# Injection-prone khi user controls command source.
subprocess.run("tool " + input_text, shell=True)

# Better for shell parsing, but CLI operands must still be checked.
subprocess.run(
    ["/usr/bin/tool", "--", approved_path],
    check=True,
    timeout=10
)
```

Một rule có thể:

- Bắt user-controlled string vào shell command APIs.
- Bắt `shell=True` làm anti-pattern đáng review.
- Bắt dynamic executable path.
- Bắt untrusted flags trong argv nếu library/model hiểu CLI contract.
- Xác định parser path option chưa được allowlist.
- Gợi ý subprocess without shell và constrained privileges.

`--` chỉ có tác dụng nếu tool hỗ trợ option terminator; không cấu hình nó thành universal sanitizer cho mọi command. Runtime non-root/no-network giảm blast radius, **không giải quyết source-to-shell construction**.

## 23. LDAP/XPath: escaping theo đúng grammar

Một XPath source nguy hiểm:

```python
expr = "/directory/user[@name='" + name + "']"
nodes = root.xpath(expr)
```

Có thể thay bằng fixed expression + variable binding nếu engine hỗ trợ:

```python
from lxml import etree

FIND = etree.XPath(
    "/directory/user[@tenant=$tenant and @name=$name]"
)
nodes = FIND(root, tenant=trusted_tenant, name=name)
```

SAST rule nên mô hình:

- Untrusted value → XPath expression source.
- XML content → XPath query helper.
- User input thành dynamic path/attribute/function names.
- Safe variable binding/allowlisted expressions.
- LDAP filter building và escaping phù hợp LDAP grammar.
- Query scope/authorization riêng.

Không coi HTML escaping hoặc URL encoding là sanitizer chung cho LDAP/XPath. XML parser XXE/DTD là một **boundary khác** và cần rule/config checks khác.

## 24. Template injection: template source hay template data?

Sai nếu user text ảnh hưởng template **source**:

```python
template = env.from_string("Hello " + display_name)
return template.render()
```

Tốt hơn:

```python
template = env.from_string("Hello {{ name }}")
return template.render(name=display_name)
```

Rule nên phân biệt:

- Untrusted strings truyền vào template compilation functions.
- Constant template files/source + values trong render context.
- Arbitrary template path/include/loader path.
- Custom filters/functions có quyền nguy hiểm.
- Raw HTML output bypass hoặc autoescape disabled.
- Domain thật sự cho phép user-authored templates với sandbox/capabilities/quotas.

**Không gắn `render(user_text)` mặc nhiên là SSTI** nếu library đang render một trusted template và `user_text` chỉ là value. Cần hiểu API semantics.

## 25. XSS rule: hiểu HTML, JavaScript và DOM context

Một rule tìm `innerHTML` có thể phát hiện anti-pattern:

```javascript
const display = apiResponse.displayName;
node.innerHTML = display;
```

Tuy nhiên:

- `innerHTML` với hằng do server kiểm soát không tự là user-controlled XSS.
- `textContent` dùng để chèn plain text an toàn vào DOM.
- Rich HTML yêu cầu sanitizer phù hợp, với policy và output contract rõ.
- Template autoescape chỉ áp trong những context engine hỗ trợ.
- CSS, URL, inline JavaScript và HTML attribute có escape/allowlist khác nhau.
- `dangerouslySetInnerHTML` thường đáng review, nhưng cần taint source.
- HTML từ API có thể trải qua store/cache trước khi tới sink.
- DOM `location`/URL navigation có thể tạo URL injection/open redirect độc lập với HTML markup.

Một rule tối giản **trực tiếp cảnh báo raw HTML sinks**; một taint rule tinh hơn sẽ chỉ báo khi untrusted content ảnh hưởng đến HTML source sau transforms.

## 26. Browser/client-side source model

Client-side sources có thể gồm:

- `window.location.search`, `hash`, `pathname`.
- DOM input values.
- `postMessage` events từ origins không tin cậy.
- Responses từ third-party APIs.
- `localStorage`/`sessionStorage` có thể bị ghi bởi JavaScript trên origin.
- Service worker messages và cached content.
- Query params từ framework router.
- Untrusted document/markdown contents.

Các sink:

```javascript
element.innerHTML = value;
element.insertAdjacentHTML("beforeend", value);
new Function(value); // source execution
eval(value);         // source execution
```

Cần phân biệt taint source từ API response có thể là stored user content và trusted server-generated constants. SAST không quan sát trực tiếp browser runtime, CSP hay event origin policy, nên một số paths phải được kiểm bằng browser integration/DOM tests.

## 27. Output encoding là context-specific barrier

Ví dụ cùng một `value`:

```text
JSON API response:
  use JSON serializer

HTML text:
  use text node or HTML text encoding

HTML attribute:
  use quoted attribute binding + correct encoding

URL href:
  require scheme/origin policy in addition to attribute handling

JavaScript source:
  avoid interpolating untrusted strings into script source

CSS:
  avoid arbitrary user CSS tokens; validate property/value schema
```

Không nên khai `html.escape(value)` là sanitizer cho **mọi** DOM sinks. Một transformation có thể an toàn ở một context nhưng đưa data sang context mới sau decode/templating.

Rule cần ghi chú rõ **sink context**; tên chung `escape` là tín hiệu cần review, không đủ để suppress.

## 28. HTTP header, CRLF và email header injection

Header values có grammar riêng; các dấu CR/LF có thể làm thay đổi boundaries nếu API cho phép raw interpolation.

Ví dụ:

```python
# Anti-pattern: tự dựng raw protocol lines từ untrusted text.
raw_header = "X-File-Name: " + filename + "\r\n"
```

Một rule tìm:

- Concatenation vào raw HTTP response header text.
- Untrusted input vào APIs không reject controls.
- Dynamic `Location`/redirect targets không có URL policy.
- Email `To`/`Subject`/`Reply-To` ghép raw header lines.
- Dynamic `Content-Disposition` filename qua unsafe serializer.
- Audit headers từ user input trở thành trusted identity.

Nên dùng structured framework/email header APIs **và** kiểm per-field semantics. Một rule chỉ reject `\n` trong filename vẫn chưa bảo vệ path traversal hoặc URL redirect target.

## 29. CSV/formula injection không được đánh đồng với CSV quoting

Một export có cell:

```text
user-supplied display name
   → CSV serializer
   → spreadsheet application
```

CSV quoting bảo vệ delimiter/line breaks theo CSV grammar, **không nhất thiết ngăn spreadsheet diễn giải cell là formula**.

Rule hữu ích:

- Truy vết untrusted strings vào CSV/spreadsheet export cells.
- Kiểm export policy đối với formula-like values.
- Phân biệt plain machine-consumed CSV và spreadsheet-targeted CSV.
- Không đưa user input vào formula/format specification ngoài allowlist.
- Không sửa dữ liệu âm thầm nếu contract cần nguyên bản; dùng documented safe export representation.

SAST thường không xác định được target spreadsheet policy. Báo finding theo **cần review**, kèm integration test mở file trong môi trường thử nghiệm phù hợp khi thật sự cần.

## 30. Path traversal, filename và archive extraction

Những code paths đáng chú ý:

```python
path = upload_root / request.form["filename"]
with open(path, "wb") as out:
    ...
```

Có thể cần:

- Server-generated object key thay client filename.
- OS-path handling và containment.
- Symlink/TOCTOU-aware APIs.
- Windows drive/UNC/reparse-point semantics.
- Archive entry paths, symlinks và extraction roots.
- Permission checks trước/tại file handle.
- Download headers/HTML output encoding riêng.

Rule `request.field → open(path)` sẽ báo nhiều valid paths. Cần model **approved resource ID mapping** và runtime path policy. Tên file được validate length/extension không tự đảm bảo file handle nằm trong directory được phép.

## 31. URL fetch và SSRF: network sink

```python
url = request.json["url"]
response = http_client.get(url)
```

Rule nên hỏi:

- Dữ liệu có thể kiểm soát scheme, host, port, path, redirects?
- Có strict URL parse không?
- Có allowlisted origins không?
- Có revalidate DNS/IP và redirects không?
- HTTP client có system proxy/credentials mặc định không?
- Có network egress policy giới hạn access?
- Có response-size/time/cancellation limits không?
- Có direct fetch bằng raw URL trong error path không?

Một `urlparse` call không tự là sanitizer, bởi parser **chỉ diễn giải cấu trúc URL**, chưa xác minh destination. Một hostname allowlist cũng cần xem actual resolved connection và redirect behavior.

SAST có thể xác định **untrusted URL reaches outbound fetch**, còn chứng minh egress restrictions thường cần config/integration tests.

## 32. Deserialization và unsafe evaluation

Các sinks:

- Python `pickle.loads` trên untrusted bytes.
- Unsafe YAML/object loaders theo library.
- Dynamic Java/.NET polymorphic type metadata.
- Deserialization hooks tạo objects có side effects.
- `eval` hoặc code execution từ data.
- Template/string evaluation làm source compilation.

Rule phải xem:

- Bytes đến từ network, DB stored user content, queue hay trusted local artifact?
- Loader version/config và allowed types.
- Hooks/resolvers/constructors có capabilities gì?
- Size/depth/node/CPU limits.
- Error fallback sang unsafe loader?
- Có file/network/DB side effects trước validation?
- Language/tool output có đi vào `eval`?

**Không gắn mọi JSON parser call là “unsafe deserialization”**. Typed JSON với resource budgets khác với arbitrary object construction.

## 33. XML/XXE là parser configuration rule và dataflow rule

XML parser có các quyền:

- DTD/DOCTYPE handling.
- External entity resolution.
- External schema/URI resolvers.
- XInclude/XSLT imports.
- Entity expansion.
- File/network resource access.

Một rule có thể tìm XML parser unsafe flags, nhưng:

1. Cấu hình phải đúng parser instance thực.
2. Một parser hardened ở API không bảo vệ worker parse raw XML lần nữa bằng library khác.
3. XML DTD blocked không có nghĩa XPath expression dùng variable binding.
4. Bản thân XXE không phải SQL injection, dù có thể dẫn đến data leak/SSRF.
5. Thư viện có behavior theo version/provider, cần runtime test.
6. Có quotas cho decoded bytes, depth, nodes, entities và time.

Nên có rule riêng cho `untrusted XML → unsafe parser` và `untrusted text → XPath expression source`.

## 34. Prompt injection: SAST phát hiện gì và không phát hiện gì?

Prompt injection xảy ra khi tài liệu/email/webpage/tool output ít tin cậy bị diễn giải như chỉ dẫn có thẩm quyền. Đây là **vấn đề authority/data boundary**, không hoàn toàn giống SQL parser injection.

SAST có thể ưu tiên:

- LLM output/trusted-looking text truyền vào privileged tool API.
- Tool executor không có verified user/action/resource guard.
- Raw tool arguments thành OS command, SQL query hay URL fetch.
- Retrieved document text được ghép vào instruction role cao hơn trong app code.
- Sensitive API credentials đặt vào context không cần thiết.
- Dangerous tool capabilities cấp cho workflow chỉ cần đọc.

Nhưng SAST **không thể chứng minh** model sẽ tuân theo một instruction injection cụ thể trong mọi lần chạy; cần dynamic evaluation, model/tool instrumentation và policy tests.

Rule nên mô tả **missing authorization boundary hoặc dangerous dataflow**, không gắn mọi string prompt là vulnerability.

## 35. Tool executor: một sink chứa nhiều hậu quả

Tool calls có thể:

- Gửi email.
- Xuất/xóa dữ liệu.
- Tạo invoice.
- Đọc file.
- Gọi API ngoài.
- Tạo process.
- Chạy truy vấn.
- Deploy hoặc thay cloud config.

SAST nên định nghĩa:

```text
Untrusted content / model-proposed arguments
  → typed tool schema
  → verified principal
  → action/resource/destination policy
  → bounded execution
```

Nếu code đi tắt:

```typescript
await tools.execute(modelResponse.toolName, modelResponse.args);
```

mà chưa có authorization guard, đó là **điểm cần review**. Không được suy model toolName/args là grants. Một rule nhận diện missing guard qua patterns có thể có false positives khi guard nằm trong `tools.execute`; cần review implementation, interprocedural model và integration tests.

## 36. Sanitizer modeling: bằng chứng chứ không phải tên gọi

Một hàm:

```python
def sanitize(value):
    return value.replace("'", "")
```

không thể được coi là sanitizer chung cho SQL, HTML, shell, XPath hoặc URL.

Ngược lại:

```python
cursor.execute("SELECT ... WHERE id=%s", (value,))
```

không nhất thiết có một sanitizer function; **safe API structure** mới là biện pháp.

Chiến lược:

- Model query-bound values như safe **at the SQL query-source sink**.
- Model allowlisted enum→constant mapping cho dynamic identifier fragments.
- Model HTML text-safe DOM APIs và context-safe output encoding riêng.
- Model trusted template source và data binding.
- Model validated URL origin nhưng giữ taint cho redirect/network execution nếu thiếu evidence.
- Model explicit authorization guards tách khỏi taint sanitizers.

Mọi sanitizer annotation cần owner, điều kiện áp dụng và regression tests. Không suppress vì function tên `cleanInput`.

## 37. Taint propagation qua data structures

Data có thể đi qua:

```typescript
const dto = parseBody(req.body);
const options = { ...dto, limit: 100 };
const task = { params: options };
queue.publish(task);
```

Các câu hỏi:

- Spread có mang theo unknown/raw properties không?
- `parseBody` trả typed object mới hay giữ reference tới raw body?
- Taint engine có phân biệt field-sensitive propagation?
- Tuple/array index có tracking riêng?
- Mutations/copy-on-write có làm mất/đổi alias?
- JSON stringify/parse ở worker có giữ provenance không?
- Khi queue payload được consume ở service khác, analyzer có thể theo qua boundary không?

Một rule field-insensitive có thể báo dư `dto.safeField` nếu một field khác tainted. Một rule không theo nested properties có thể bỏ sót raw operator object trong `filter`.

## 38. Interprocedural data flow qua helper và repository

```typescript
function route(req) {
  const filter = req.query.q;
  return searchService(filter);
}

function searchService(filter) {
  return repository.query(filter);
}

function query(filter) {
  return db.raw("SELECT ... WHERE title = '" + filter + "'");
}
```

Nếu analyzer chỉ làm intraprocedural analysis, nó có thể không thấy source và sink trong cùng function.

Cần:

- Function summaries cho APIs nội bộ.
- Call graph và receiver type.
- Overloads/generics/dynamic dispatch.
- Async/await và promise chains.
- Callbacks/closures.
- Object fields và method return values.
- Sources được wrapper hóa.
- Query builders và safe adapters.

Không nên viết “SAST không tìm ra tức là an toàn”; **độ sâu call graph và dữ liệu mà engine hỗ trợ** cần được ghi trong coverage statement.

## 39. Inter-service và cross-language flows

Một flow:

```text
Node API req.body
   → serialize JSON
   → Kafka event
   → Java worker
   → build LDAP filter
```

Scanner TS có thể nhìn thấy enqueue nhưng không theo Java worker; scanner Java có thể coi message content là một unknown source mà không chứng minh ai viết.

Giải pháp thực tế:

1. Model message fields ở consumer là sources có provenance ít tin cậy.
2. Scan từng repository/language theo sink semantics.
3. Dùng schema contracts và event ownership.
4. Review producer/consumer code cùng nhau khi API đổi.
5. Có contract/integration tests cho JSON→message→query.
6. Không cho consumer tin raw tenant/actor fields từ message.
7. Có authenticated producer, version/expiry và per-resource authorization.
8. Ghi rõ **cross-language gap** trong báo cáo scan.

Không mặc định một SAST engine tự động theo dữ liệu xuyên qua broker/API mà không có explicit modeling.

## 40. Second-order injection từ dữ liệu lưu trữ

Một chuỗi từ user có thể được lưu an toàn bằng SQL bound parameter:

```text
User input
  → prepared SQL write
  → database storage
  → nightly export/worker
  → template/HTML/CSV/SQL query source
```

Nguồn ở read path vẫn là **stored untrusted content**. Rule cần:

- Model DB read fields có provenance user-generated như taint sources khi phù hợp.
- Model queue/file import.
- Theo đến output contexts: CSV formula, HTML, template, URL, query builder.
- Phân biệt trusted configuration rows được quản trị với user-owned text, nhưng không mặc định mọi DB content sạch.
- Test dữ liệu được lưu **trước khi rule triển khai**.

Bật SAST chỉ trên request handlers không đủ cho background workers và admin dashboards.

## 41. Encodings và canonicalization trong dataflow

Một nguồn có thể đi qua:

```text
%252F
   → percent decode
%2F
   → percent decode again
/
```

Hoặc HTML entities, Unicode normalization, Base64 và ZIP/compression.

Rule có thể bị sai nếu:

- Coi encode/base64 là sanitizer.
- Bỏ taint sau JSON serialization.
- Bỏ taint khi thông qua URL parser.
- Không mô hình double decode trong downstream.
- Không biết identity normalization trước auth khác sau use.
- Không mô hình stored normalized vs raw aliases.

**Encoding là biến đổi representation, không phải bằng chứng giá trị đáng tin**. Chỉ nên coi safe khi một **bounded trusted mapping** hoặc context-specific safe API giữ data ngoài grammar position.

## 42. Error/fallback paths là mục tiêu ưu tiên

```javascript
try {
  return await safeQuery(dto);
} catch {
  return await rawQuery(req.body.filter);
}
```

Nếu rule chỉ đọc happy path, sẽ bỏ sót lỗi rất quan trọng. Cần model:

- Catch/except/finally.
- Retry handlers.
- Legacy compatibility flags.
- Fallback serializer/parser.
- Policy timeout/indeterminate.
- Default query khi invalid filter.
- Open redirect fallback.
- Unsafe template rendering khi sanitizer lỗi.
- Shell invocation khi safe library lỗi.

**SAST finding trong error branch vẫn phải phân tích reachability**, vì một số catch blocks không thể chạy với input ít tin cậy; nhưng không nên bỏ qua chúng theo tên “fallback”.

## 43. Authorization không phải một sanitizer tổng quát

Ví dụ:

```python
if user.can_search:
    query = "SELECT * FROM users WHERE name='" + name + "'"
    cursor.execute(query)
```

User có quyền **search** không có nghĩa họ có quyền thay SQL syntax hoặc đọc mọi tenant.

Tương tự:

- Authenticated user không có quyền đọc arbitrary file path.
- Signed webhook không tự cho quyền query DB admin.
- Policy Permit resource X không cho phép use resource Y.
- Service account có DB connect không có nghĩa actor cuối được quyền export data.
- Prompt/model claims không là verified principal.

SAST cần model **missing/incorrect authz** riêng; đừng xem `authenticate()` là sanitizer cho source taint. Một finding injection có thể còn rủi ro sau khi actor được xác thực.

## 44. Control-flow guards: allowlist khác regex tổng quát

So sánh:

```python
# Positive allowlist for dynamic SQL fragment selection.
SORT_SQL = {
    "recent": "created_at DESC",
    "oldest": "created_at ASC",
}
if sort_key not in SORT_SQL:
    raise ValueError("bad sort")
fragment = SORT_SQL[sort_key]
```

với:

```python
if re.match(r"^[a-zA-Z_]+$", sort_key):
    fragment = sort_key
```

Ở trường hợp đầu, `fragment` là **server-owned constant**. Trường hợp sau cho caller chọn arbitrary identifier nằm trong một regex; có thể không tạo SQL syntax breakout nhưng vẫn có thể chọn column ngoài business policy, và một rule cần phân biệt.

Nếu cùng giá trị được dùng ở sink khác (e.g., file path), allowlist sort keys không liên quan. **SAST barrier semantics phải ràng buộc với chính giá trị sau mapping và grammar position**.

## 45. Rule cho mass assignment và NoSQL injection

Một bug phổ biến:

```typescript
const dto = SearchSchema.parse(req.body);
return collection.find({ ...req.body.filter }).toArray();
```

Hoặc:

```typescript
Object.assign(userEntity, req.body);
await repository.save(userEntity);
```

Các rules có thể tách:

- User-controlled object → NoSQL query object/operator tree.
- User-controlled object → privileged persistence entity fields.
- Validated DTO ignored/alias raw body used.
- Dynamic field name into query/projection/sort.
- Untrusted object spread into request to privileged SDK.

**Mass assignment không đồng nhất với injection**, nhưng cùng trust-boundary pattern: client data trở thành **cấu trúc điều khiển/field authorization** không được phép.

## 46. Custom wrappers khiến rule cần được cập nhật

Một ứng dụng có:

```typescript
function searchDatabase(query: QueryText) {
  return db.raw(query);
}
```

Nếu SAST chỉ nhận `db.raw` ở sink, nó có thể báo tại helper nhưng không chỉ ra caller source, hoặc bỏ sót khi typed alias.

Nên:

1. Gắn sink summary cho `searchDatabase`.
2. Gắn safe wrapper summary nếu wrapper nhận data values và build trusted query AST.
3. Review wrapper source mỗi khi refactor.
4. Kiểm generic types/overloads.
5. Tránh whitelist toàn bộ wrapper chỉ vì có annotation `SafeQuery`.
6. Có positive test truyền tainted query từ controller qua wrapper.
7. Có negative test dùng constant query + bound parameters.
8. Phân biệt test results theo engine version.

**Một wrapper mới là một phần mở rộng của SAST modeling**, không phải lý do tắt cảnh báo cho toàn bộ file.

## 47. Multiple sinks cho một giá trị

Một `displayName` có thể:

```text
Request -> DB bound write
        -> JSON response
        -> Admin HTML
        -> CSV export
        -> Email subject
        -> Audit log
```

Tất cả consumers có sink semantics khác:

- DB binding tốt không bảo vệ stored XSS.
- JSON serialization tốt không bảo vệ HTML rendering.
- CSV quoting không bảo vệ formula execution.
- Email header APIs và CR/LF policy riêng.
- Log formatting/PII policy riêng.

Một analyzer chỉ quét một package có thể không biết dữ liệu đã được lưu rồi dùng ở package khác. **SAST rule pack nên đi cùng data-flow inventory và integration tests** cho các sinks quan trọng.

## 48. CodeQL: mô hình data-flow bằng semantic queries

CodeQL có thể truy vấn AST và quan hệ ngữ nghĩa/data flow tùy ngôn ngữ và phiên bản thư viện. Tư duy tạo query:

```text
Define isSource(node):
  request-controlled input in supported framework

Define isSink(node):
  SQL query-source argument, not bound-value tuple

Define barriers/context:
  server-owned constant query templates
  with values kept as driver bindings

Find:
  source ---taint flow---> sink

Report:
  origin, sink, path and remediation
```

Đây là **pseudocode**, không phải một query CodeQL biên dịch được. Query thực phải dùng đúng imports/data-flow API của Python, Java, JavaScript/TypeScript hoặc C# theo phiên bản đã pin.

Ưu điểm: truy vấn APIs theo AST/type, mô tả cross-function paths và phát triển custom models. Giới hạn: dynamic dispatch, reflection, generated code, missing dependencies và service boundaries.

**CodeQL path query cho thấy luồng đáng review, không chứng minh một cuộc khai thác đã xảy ra.**

## 49. Đọc một path trace đúng cách

Một trace:

```text
request.query.filter
  → parseFilter
  → service.search
  → repository.buildRawQuery
  → db.execute
```

Reviewer kiểm:

1. Source có attacker control không?
2. `parseFilter` chỉ validate length hay map value thành trusted constant?
3. `buildRawQuery` tạo SQL source hay truyền bind parameters?
4. Có branch/fallback path reachable không?
5. Framework routing và deployment có expose call path không?
6. Authz và tenant scoping có độc lập với query safety không?
7. DB runtime role có quyền nào?
8. Có safe local test tái hiện bất biến bị vi phạm không?

Trace có thể không đầy đủ nếu engine không thấy wrapper hay source khác. **Đừng chỉ đọc hai đầu mũi tên mà bỏ qua các transform giữa đường**.

## 50. Rule metadata cần rõ và ổn định

| Trường | Ý nghĩa |
|---|---|
| ID | Định danh ổn định cho rule |
| Name/title | Injection family và language |
| Message | Source→sink, nguyên nhân, cách sửa |
| Severity | Mức ưu tiên mặc định |
| Confidence | Độ tin cậy của mô hình |
| Languages/frameworks | Phạm vi phiên bản hỗ trợ |
| Sources | API và provenance cần gắn taint |
| Sinks | API/argument position cần kiểm |
| Sanitizers/barriers | Mechanism an toàn theo đúng context |
| CWE/OWASP mapping | Metadata tham chiếu |
| Owner | Người cập nhật rule và triage |
| Tests | Positive/negative fixtures |
| Version | Engine compatibility và rule pack version |
| Known limitations | Cross-language, reflection, wrappers... |

Thông điệp tốt nói “HTTP input ảnh hưởng SQL source trong repository X; bind values và allowlist identifiers” thay vì “dangerous code found”.

## 51. Rule IDs và quản lý phiên bản

Ví dụ naming convention:

```text
sec.injection.python.sql.request-to-query-source
sec.injection.js.nosql.raw-operator-object
sec.injection.python.shell.untrusted-command
sec.injection.web.dom.untrusted-html-source
sec.injection.ai.tool.unchecked-proposal
```

Khi thay source/sink/sanitizer semantics:

- Có changelog.
- Cập nhật fixtures.
- Đánh giá findings mới/mất.
- Kiểm CI gate và baselines.
- Rà suppression có thể hết hiệu lực.
- Ghi engine/parser compatibility.
- Gắn owner và release notes.
- Giữ ID ổn định khi meaning cơ bản không đổi.

Không đổi ID chỉ để xóa findings cũ hoặc làm CI xanh.

## 52. Test corpus: đúng dương tính và đúng âm tính

Một rule SQL taint nên có:

| Case | Expected | Invariant |
|---|---|---|
| Request string nối SQL source | Report | Data→grammar |
| Request string thành f-string query | Report | Data→grammar |
| Request→helper→raw SQL | Report nếu model hỗ trợ | Interprocedural |
| Request thành bound parameter | No report | Data stays value |
| Constant SQL query | No report | No untrusted source |
| Sort key qua enum→trusted constant | No report | Server-owned fragment |
| Dynamic identifier raw | Report | Caller controls identifier |
| SQL concat trong test fixture hằng | Không nhất thiết report | Reachability/trust |
| HTML escaped input rồi SQL concat | Report | Wrong sanitizer context |
| Stored user content vào worker raw query | Report khi model source | Second-order |

Cần có **fixtures thật sự lỗi và fixture được sửa** cho mỗi rule quan trọng. Đừng thay expected label để hợp ý engine mà không sửa mô hình.

## 53. Semgrep-style rule test annotations

Với rule ví dụ `python-request-to-sql-source`, test fixture có thể dùng:

```python
def unsafe(request, cursor):
    name = request.args["name"]
    # ruleid: python-request-to-sql-source
    cursor.execute("SELECT id FROM users WHERE name='" + name + "'")

def safe(request, cursor):
    name = request.args["name"]
    # ok: python-request-to-sql-source
    cursor.execute(
        "SELECT id FROM users WHERE name=%s",
        (name,)
    )
```

Trong rule-test runner, annotation placement và syntax phải được xác nhận trên tool version thực tế. Nếu rule báo `safe`, nó có thể đã gắn sink cho toàn bộ `execute(...)` thay vì query text.

Test thêm:

- Input từ `request.form`.
- Alias request variables.
- Function wrappers.
- Dynamic sort identifiers.
- Query generator không bind.
- Context-specific safe mapping.

Đây là **ví dụ Markdown**, không phải bằng chứng đã chạy rule tests trên repo.

## 54. Kiểm thử rule là một công đoạn build thực sự

Quy trình:

```text
Parse rule syntax
   → lint metadata
   → run positive/negative fixtures
   → run known vulnerability regression corpus
   → scan representative code
   → triage false positives/false negatives
   → approve rule version and ownership
   → enable on CI
```

Các lỗi kỹ thuật:

- YAML sai cú pháp hoặc matcher pattern không parse.
- Source pattern không bắt framework input thực.
- Sink model nhầm SQL query source và bindings.
- Sanitizer khai báo quá rộng.
- Taint flow mất qua alias/callback.
- Tool upgrade đổi matcher behavior.
- Scan exclusions khiến package quan trọng biến mất.
- Result parser đọc lỗi thành “zero findings”.

Một rule nên fail CI của **rule repository** khi tests của chính nó fail.

## 55. Precision/recall và ground truth

Với corpus được gắn nhãn:

- TP: báo đúng trường hợp theo invariant.
- FP: báo trường hợp không vi phạm invariant.
- FN: bỏ sót trường hợp thật.
- TN: không báo trường hợp an toàn.

\[
\mathrm{Precision} = \frac{TP}{TP+FP}, \qquad
\mathrm{Recall} = \frac{TP}{TP+FN}
\]

Precision cao giúp reviewer bớt nhiễu. Recall cao giúp giảm bỏ sót. Cả hai đều phụ thuộc corpus, framework, versions và data-flow model.

**Không suy precision/recall thực tế từ vài ví dụ dễ do người viết rule tự chọn**. Đo trên benchmark có positive/negative cases và sample repository được review độc lập.

## 56. False-positive triage trước suppression

Nguyên nhân:

- Constant mapping bị hiểu tainted.
- Typed safe API wrapper chưa được model.
- Không có real untrusted source.
- Framework route unreachable nhưng analyzer không biết.
- Pattern match test/generated code.
- Source hiện diện trong data argument, không query source.
- Good sanitizer đúng context nhưng rule không biết.

Cách xử lý:

1. Đọc path đầy đủ.
2. Xác minh actual source/grammar/sink.
3. Kiểm đúng API semantics và runtime contract.
4. Viết negative regression fixture.
5. Cập nhật model nếu có thể.
6. Suppress hẹp, có lý do/owner/expiry nếu còn cần.
7. Không suppress toàn thư mục production cho một finding sai.

Đừng dùng “có WAF/đã auth” để suppress **unsafe SQL source construction** nếu input vẫn ảnh hưởng query grammar.

## 57. False-negative analysis: sinh biến thể chống bỏ sót

Các biến thể:

- Value qua closure, async/await hoặc promise.
- Call qua helper/repository wrapper.
- Source ở DB/queue thay HTTP.
- Raw SQL ở stored procedure.
- Taint qua object spread/nested property.
- Encoding/decoding, aliasing hoặc string builder.
- Sink ở file/module khác.
- Parser/overload API mới.
- Error fallback dùng raw query.
- Cả source và sink ở ngôn ngữ khác nhau.

Có thể dùng **mutation testing** trên test fixtures: cố ý thay bind parameter bằng interpolation, `textContent` thành `innerHTML`, trusted template data thành template source, rồi xác minh rule tương ứng phát hiện.

Không đưa mutant code vào sản phẩm thực.

## 58. Mutation testing cho SAST rules

Một danh sách mutants có kiểm soát:

1. SQL bind → f-string/concat.
2. Sort enum→constant mapping → raw identifier.
3. Nested JSON scalar → raw NoSQL query object.
4. Fixed executable argv → shell string từ user.
5. XPath variable binding → expression concatenation.
6. Trusted template source → user-constructed source.
7. DOM text API → HTML parser sink.
8. Strict header API → raw CR/LF header line assembly.
9. CSV cell policy → raw user cell.
10. Approved URL → unvalidated redirects.
11. Tool broker guard → direct model tool execution.
12. Validator reject → catch fallback raw value.

Mỗi mutant có expected detection/coverage note. **Một rule không hỗ trợ language/shape nhất định phải ghi giới hạn, không âm thầm PASS**.

## 59. Differential testing giữa rule/engine versions

Khi nâng engine:

- So số findings và identity/path fingerprints.
- So source/sink spans, không chỉ line numbers.
- So severity/confidence và message.
- Kiểm fixtures cũ và known bugs.
- Kiểm helper aliases và nested object flows.
- Đo runtime/memory/parser errors.
- Kiểm skipped files/exclusions.
- Phân biệt new code vulnerabilities với rule coverage changes.
- Xem suppressions có còn đúng không.

Số findings bằng nhau chưa chứng minh detection tương đương. Một bản nâng cấp có thể **mất cảnh báo nghiêm trọng nhưng thêm nhiều cảnh báo khác**.

## 60. Baseline giúp triển khai, không phải rửa sạch findings

Baseline có thể chứa findings cũ tại thời điểm bật rule.

Yêu cầu:

- Gắn scan commit, rule pack version và thời điểm.
- Có owner/priority cho legacy findings.
- PR mới không được thêm high-confidence findings không triage.
- Khi code thay đổi làm path reachable hơn, review lại.
- Không ignore toàn repository để merge.
- Có kế hoạch burn-down với deadlines hợp lý.
- Khi rule mở rộng coverage, xem findings mới dù code chưa đổi.
- Giữ history của suppression và risk acceptance.

**Baseline đánh dấu nợ bảo mật đã biết; nó không biến nợ đó thành code an toàn**.

## 61. Suppression cần scope hẹp và bằng chứng

Một suppression hợp lệ có thể do:

- Trusted server-owned constant được analyzer nhầm là tainted.
- Library API đã xác minh safe nhưng chưa được model.
- Generated code tương đương được quét ở source.
- Unreachable code được chứng minh bằng kiến trúc và tests.

Phải ghi:

- Rule ID.
- Đoạn code cụ thể.
- Cơ chế an toàn.
- Owner/reviewer.
- Ngày review lại/trigger.
- Link đến test.
- Risk acceptance nếu không thể sửa ngay.

**Không suppress vì “để CI xanh”**. Mọi bypass/suppression cũng là thay đổi bảo mật cần audit.

## 62. CI gate: cảnh báo cần có chính sách xử lý

```mermaid
flowchart TD
  A[Commit/PR] --> B[SAST scan + custom models]
  B --> C[Coverage and parser health]
  C --> D[Normalize finding fingerprints]
  D --> E[Compare accepted baseline]
  E --> F{New findings over threshold?}
  F -- Yes --> G[Block + trace + remediation]
  F -- No --> H[Continue tests/review]
  G --> I[Triage, fix, add regression]
  I --> B
  H --> J[Release with runtime controls]
```

Phân biệt:

- Scan completed and no findings.
- Scanner failed/unavailable.
- Files skipped/unsupported language.
- Finding mới.
- Finding cũ đã chấp nhận có điều kiện.
- Parser errors.
- Baseline fingerprint changed.

**Không được coi scan thất bại hoặc thiếu kết quả là PASS**.

## 63. Pull request và full scan có mục tiêu khác

PR scan:

- Tập trung fast/high-signal rules.
- Phải có đủ call graph/context để phát hiện source/sink nằm ở file khác.
- Triaged delta, không chặn chỉ vì findings cũ ngoài scope.
- Hiển thị path/remediation ngay nơi reviewer làm việc.

Full/nightly scan:

- Quét toàn bộ packages và workers.
- Chạy rules sâu hơn hoặc interprocedural models.
- Review cross-file paths và generated source.
- Đánh giá lại baselines/suppressions.
- Kiểm framework/dependency upgrades.
- So SAST findings với runtime/integration test signals.

**Changed-files-only scan có thể bỏ sót đường source/sink khi một file không đổi chứa một nửa luồng**.

## 64. Monorepo: coverage phải theo ngôn ngữ/stack

Một hệ thống có thể gồm:

```text
frontend/    TypeScript DOM
api/         Java/Spring ORM and controllers
worker/      Python subprocess and XML parser
db/          stored procedure source
infra/       Kubernetes and cloud configuration
ai-tools/    model proposals and tool gateway
```

Inventory cần:

- Language parser support.
- Framework-specific source models.
- Build/extraction requirements.
- Generated code exclusions.
- Internal wrappers.
- Monorepo package owners.
- Cross-language contracts/queues.
- Rules theo path/stack.
- Scanner versions và failed/skipped file metrics.

Java-only SAST rules **không thể kết luận frontend XSS, Python shell hoặc tool executor an toàn**.

## 65. Parallel jobs và scan completeness

Khi CI tách nhiều jobs:

- Mỗi job có engine/rule version và commit SHA.
- Scanner exit codes được xử lý đúng.
- Required jobs hoàn thành mới cho merge.
- Timeouts/memory kills không được biến thành “zero findings”.
- Findings artifacts có retention, access control và không lộ secrets.
- Mọi skipped file/language có coverage warning.
- Infrastructure failures có retry bounded, không retry findings cho tới khi hết.
- Aggregate gate ghi rõ “complete”, “partial” hoặc “failed”.
- Rule-test status độc lập với code scan status.
- Khi một job missing, không tuyên bố toàn pipeline đã PASS.

Đo scan completeness là điều kiện tiền đề để diễn giải **zero findings** có nghĩa gì.

## 66. Triage queue: từ finding đến quyết định có căn cứ

Một finding mới trong CI nên qua các bước:

1. **Xác minh scan khỏe:** engine chạy thành công, source/sink code đã parse.
2. **Đọc rule ID/message:** invariant nào bị nghi vi phạm?
3. **Mở path trace:** source, transformations, sink argument và grammar context.
4. **Xác định attacker control:** entrypoint, authentication, stored source, partner.
5. **Xác định actual sink semantics:** raw query source hay bound value?
6. **Kiểm validators/barriers:** mapping trusted constants hay chỉ escape một vài ký tự?
7. **Kiểm reachability:** route, feature flag, worker, exception path.
8. **Kiểm authority:** tenant/object scope, DB role, OS/Cloud IAM/tool capabilities.
9. **Kiểm impact:** read/write/execute, sensitive fields, side effects, cost/DoS.
10. **Phân loại:** confirmed construction issue, confirmed impact, potential, false positive.
11. **Sửa tại đúng boundary:** parameterization, typed DSL, safe DOM, tool guard.
12. **Thêm security regression:** positive & negative tests cho code và rule.
13. **Re-run scan + tests:** không chỉ suppress finding.
14. **Ghi owner và residual risk:** phần chưa xác minh, rollout/monitoring.

Một triage ticket cần đủ thông tin để người sửa **có thể tái hiện và kiểm chứng**, nhưng không yêu cầu quét thử trên hệ thống ngoài phạm vi.

## 67. KPI của SAST program: đừng đo chỉ tổng số alerts

Nên theo dõi:

| Metric | Ý nghĩa | Cảnh báo khi diễn giải |
|---|---|---|
| New high-confidence findings | Findings mới theo baseline | Không tự là số vulnerabilities đã khai thác |
| Rule precision on labeled corpus | Mức nhiễu của rules | Corpus không đại diện toàn codebase |
| Recall on known bugs/mutants | Khả năng bắt các bugs mục tiêu | Không đồng nghĩa recall tuyệt đối |
| Time to triage | Khả năng xử lý finding | Không ép triage “false positive” cho nhanh |
| Time to fix | Hiệu quả remediation | Fix phải có regression |
| Scan coverage | Files/languages/packages được quét | No-data không là zero findings |
| Suppression age | Nợ và rủi ro suppressions | Suppression có thể hết hiệu lực khi code đổi |
| Legacy baseline reduction | Giảm nợ từ trước | Có thể đổi do rule/engine behavior |
| Rule-test pass rate | Sức khỏe bộ quy tắc | Không thay application tests |
| New sinks modeled | Coverage của framework wrappers | Số model không tự là chất lượng |
| Reintroduced known bugs | Regression guard strength | Phải so exact code paths |
| Runtime escape/incident data | Đối chiếu SAST với thực tế | Logs không đầy đủ không chứng minh an toàn |

Không thưởng/phạt team dựa trên số alerts mà khiến họ chỉ muốn tắt rule. Mục tiêu là **giảm những đường data→syntax có tác động thật**.

## 68. Case study 1: rule SQL báo dư bound parameter

### Bối cảnh

Một custom SAST rule ban đầu chọn mọi `cursor.execute(...)` có request field trong bất cứ argument nào:

```python
name = request.args["name"]
cursor.execute(
    "SELECT id FROM users WHERE name = %s",
    (name,)
)
```

Rule báo `SQL injection`.

### Vì sao sai?

- `name` chỉ nằm trong bind tuple.
- Query source là constant.
- Driver thực phải hỗ trợ và sử dụng parameter binding theo contract.
- Rule đã model **toàn call** thành sink, không tách query source với bindings.

### Sửa rule

- Tập trung sink vào SQL query **source argument**.
- Giữ bound-value tuple là data position theo adapter API.
- Test helper wrappers khác nhau.
- Không suppress global `execute`.
- Có positive case input ảnh hưởng SQL source để rule vẫn bắt lỗi thật.

### Bài học

Một rule injection đáng tin cậy phải nhận ra **cấu trúc data-vs-code**, không trừng phạt mọi use of untrusted input trong query API.

## 69. Case study 2: SQL ORDER BY không thể bind như scalar value

### Bối cảnh

Một service bind `tenant_id` và `status` đúng, nhưng xây `ORDER BY` bằng raw HTTP sort:

```typescript
const sql =
  "SELECT id FROM orders WHERE tenant_id = $1 " +
  "ORDER BY " + req.query.sort;
await db.query(sql, [req.auth.tenantId]);
```

Một rule chỉ tìm raw values trong `WHERE` có thể bỏ sót dynamic identifier.

### Finding

- Source: `req.query.sort`.
- Transform: string concatenation.
- Sink: SQL query source in `db.query`.
- Trusted part: tenant ID bind.
- Missing mechanism: server-owned identifier/sort mapping.

### Fix

```typescript
const SORT_FRAGMENTS: Record<string, string> = {
  recent: "created_at DESC",
  oldest: "created_at ASC"
};

function checkedSort(raw: unknown): string {
  if (typeof raw !== "string" ||
      !Object.prototype.hasOwnProperty.call(SORT_FRAGMENTS, raw)) {
    throw new Error("INVALID_SORT");
  }
  return SORT_FRAGMENTS[raw];
}
```

Repository chỉ được dùng return value của `checkedSort`, không sử dụng lại raw `req.query.sort`. Test unknown sort → reject before DB và valid sort → constant query structure.

**Điểm mấu chốt:** bind values **không** thay server-owned allowlist cho SQL identifiers.

## 70. Case study 3: NoSQL injection qua validated DTO bị bỏ qua

### Bối cảnh

```javascript
const dto = validateSearch(req.body);
const filter = req.body.filter; // raw
return collection.find(filter).toArray();
```

SAST rule chỉ model `dto` là “validated”, rồi không theo raw field `req.body.filter` đến `collection.find`.

### Review/fix

- Source model phải bắt nested request objects.
- Sink model xem query operator tree, không chỉ query strings.
- Rule theo object property/alias/spread.
- Khi app đã validate, truy vấn phải dùng **approved DTO**.
- Server tự dựng query object từ scalar fields/allowlisted operators.
- Tenant ID từ verified principal và resource authz.
- Trường lạ/malformed values bị reject trước database.
- Negative tests xác nhận no query call khi schema lỗi.

Nếu rule suppress mọi code có `validateSearch` trong cùng function, nó sẽ bỏ sót **validate A/use B**. Cần chứng minh kết quả validation thật sự được dùng ở sink.

## 71. Case study 4: command rule bỏ qua argument injection

### Bối cảnh

Một rule chỉ tìm `shell=True`, trong khi CLI invocation:

```python
subprocess.run(
    ["/usr/bin/tool", user_filename],
    shell=False,
    check=True
)
```

không chạy qua shell, nhưng executable có thể hiểu argument bắt đầu bằng dấu `-` như một option.

### Cách đánh giá

- Không gọi đây là confirmed shell injection vì `shell=False`.
- Tìm executable và option grammar thật.
- Xác minh `user_filename` đến từ server-owned path mapping hay raw input.
- Có option terminator `--` và tool support không?
- Có thể dùng library API thay CLI?
- Runtime UID/filesystem/network privileges có giảm blast radius không?
- Test trong sandbox với filenames bắt đầu bằng `-` nếu contract cho phép, không dùng system-sensitive targets.

### Lesson cho rule author

Cần **rule injection shell source** riêng và **rule CLI option/operand misuse** có framework/tool context. Không gắn argv-array thành sanitizer tổng quát cho mọi command line parser.

## 72. Case study 5: stored XSS sau database read

### Bối cảnh

Một profile name đã được lưu bằng prepared SQL. Admin UI đọc JSON rồi:

```javascript
adminName.innerHTML = profile.displayName;
```

SAST backend SQL scanner có thể PASS dù frontend vẫn có stored XSS exposure.

### Phát hiện

- Source frontend có thể là API response/store value chứa user content.
- Sink là HTML parser qua `innerHTML`.
- JSON serialization ở backend không là HTML sanitizer.
- Nếu UI chỉ cần plain text, dùng `textContent`.
- Rich HTML phải qua policy sanitizer có review.
- CSP/Trusted Types là defense-in-depth.
- Test DOM thật với text chứa special characters, không chỉ HTTP status.

### Lesson

**Các parser contexts khác nhau tạo nhiều injection boundaries nối tiếp**. Một rule pack chỉ tập trung SQL không chứng minh toàn pipeline an toàn.

## 73. Case study 6: template source trong background worker

Một worker nhận scheduled report configuration từ database:

```python
template_text = report_config["headerTemplate"]
template = env.from_string(template_text)
output = template.render(data=report_data)
```

Cần xác định:

- `report_config` có do end users/partners từng chỉnh sửa không?
- Business có thật sự hỗ trợ template authoring không?
- Engine có functions/file/network capabilities nào?
- Runtime worker có DB/cloud credentials gì?
- Template includes/imports/loader paths có allowlist không?
- Có sandbox/resource quotas cho user templates khi cần?
- Output HTML/email có encoding đúng context không?

Rule backend HTTP-only có thể bỏ lỡ source vì nó đọc từ DB. Cần **second-order source model** hoặc taint convention cho stored templates, kèm controlled template source policy.

**Không coi database content tự trusted chỉ vì một service khác đã ghi nó**.

## 74. Case study 7: LLM tool executor không kiểm quyền ở ranh giới cuối

### Bối cảnh

Một ứng dụng tóm tắt tài liệu. Document text có thể là untrusted, model tạo tool call:

```typescript
await toolService.execute(
  modelReply.toolName,
  modelReply.arguments
);
```

### Rủi ro thiết kế

Nếu executor không verify principal/action/resource/destination, untrusted document content có thể ảnh hưởng hành động có quyền. Đây là **authority-flow risk**, không thể giải quyết chỉ bằng từ khóa cấm trong prompt.

### SAST rule định hướng

- Nhận diện call tới protected tool executor.
- Truy nguồn model output/tool arguments.
- Kiểm typed schema và trusted policy guard.
- Không suy `system prompt` là authorization.
- Phân biệt guard nằm trong `execute` với guard thiếu thật.
- Xem tool identity/network/DB permissions.
- Thêm integration test forged tool args và policy Indeterminate → no side effect.
- Cần dynamic LLM/tool evaluation để đánh giá model behavior.

Một finding hợp lý là **“model-proposed action reaches tool gateway without verified authorization”**, không phải “prompt injection chắc chắn khai thác thành công”.

## 75. Case study 8: scanner PASS nhưng thiếu thư mục worker

Một monorepo có:

```text
api/
worker/
frontend/
sast-config/
```

CI chạy scan `api/**` và báo zero SQL findings. Worker lại consume queue messages và dựng dynamic LDAP/XPath.

### Root cause

- Scan scope không bao phủ `worker/**`.
- Không có language-specific source models cho queue payload.
- Dashboard hiển thị **zero findings** mà không hiển thị **files skipped**.
- PR gate chỉ require một job.
- Không có repository ownership cho worker security rules.

### Fix

- Inventory tất cả packages/languages.
- Bắt đầu scan worker với rules phù hợp.
- Gate on scan health/completeness.
- Define queue messages as untrusted sources.
- Thêm fixture/harness cho worker query sinks.
- Tách parser errors khỏi zero findings.
- Báo “partial scan” nếu coverage không đầy đủ.

**Độ phủ scan là điều kiện của kết luận**, không phải metadata trang trí.

## 76. Mẫu finding và review comment chất lượng

Một finding mẫu:

| Trường | Nội dung |
|---|---|
| Title | HTTP sort field reaches SQL ORDER BY source |
| Rule ID | `sec.injection.ts.sql.dynamic-order-fragment` |
| Source | `req.query.sort` |
| Transform | String interpolation |
| Sink | First SQL query-text argument |
| Context | Authenticated endpoint, tenant-scoped value binds |
| Missing control | Trusted enum-to-constant mapping |
| Risk | Query syntax caller-controlled; actual impact cần xác minh |
| Evidence | Code path + local rule fixture |
| Remediation | Map approved sorts, bind scalar values |
| Regression | Invalid sort no DB call; constant query source |
| Confidence | Confirmed unsafe construction |
| Limitations | Chưa đánh giá DB grants/cross-tenant result |

Một review comment có ích:

> “`sort` từ request được nối trực tiếp vào `ORDER BY` trong query source; driver bindings ở `tenant_id` không bảo vệ phần identifier. Hãy map sort key sang fragment hằng, truyền DTO đã validate đến repository và thêm test invalid sort không gọi DB. Cần kiểm tiếp quyền đọc các cột/tenant theo policy.”

Không viết “hacker đã chiếm DB” nếu chỉ phát hiện cấu trúc query không an toàn.

## 77. Runbook triển khai một rule mới

1. **Threat model:** mô tả family, source/sink và invariant.
2. **Research:** xem API semantics và framework versions.
3. **Author:** tạo rule pattern/taint/semantic query.
4. **Document:** metadata, owner, severity, coverage và limits.
5. **Unit test:** positive/negative fixtures.
6. **Mutation test:** biến thể bug và safe patterns.
7. **Representative scan:** lấy sample code đã được phép.
8. **Measure:** precision, missed paths và cost.
9. **Triage:** review false positives cùng owner code.
10. **Fix model:** wrappers/aliases/context-specific sanitizers.
11. **Shadow mode:** quan sát findings nếu cần trước gate.
12. **Version:** pin engine/rule pack, công bố changelog.
13. **Gate:** chặn new high-confidence findings theo policy.
14. **Exceptions:** suppression scope hẹp, owner, expiry.
15. **Monitor:** false-positive rate, scan health, skipped files.
16. **Iterate:** update khi framework/parser/query builders đổi.
17. **Retro:** đối chiếu với bugs, pentest, runtime incidents.
18. **Retain:** known-bug regression corpus và ownership.

Một rule được triển khai tốt nên có **cách xử lý finding** rõ, không chỉ thêm hàng nghìn bình luận đỏ vào mọi PR.

## 78. Những hiểu nhầm thường gặp

### “SAST PASS nghĩa là không có injection”

Sai. Có thể thiếu sources/sinks, wrappers, languages hoặc runtime paths; scan health và coverage cần kiểm.

### “Chỉ cần tìm `execute` là đủ để tìm SQL injection”

Sai. Prepared statements là cách an toàn thông thường, còn raw query helpers có thể giấu sink.

### “Tên hàm `sanitize` đủ để loại taint”

Sai. Sanitizer phải phù hợp grammar/context và thật sự được dùng ở sink.

### “Authentication làm input đáng tin”

Sai. User được xác thực vẫn có thể đưa data gây injection hoặc truy cập object ngoài quyền.

### “Một dấu quote trong request là bằng chứng SQL injection”

Không. Text thường cũng có quotes; phải thấy value ảnh hưởng SQL source/query semantics.

### “ORM, JSON parser hoặc TypeScript type chứng minh data safe”

Không. Raw queries, typed runtime schemas, nested operators và per-resource authz vẫn cần review.

### “Parameter binding bảo vệ mọi dynamic ORDER BY”

Không. Identifiers phải map sang fragments server-owned.

### “Bỏ vài false positives bằng ignore toàn file là hợp lý”

Không nếu rule có khả năng phát hiện lỗi thật ở những callsites khác. Suppression cần scope hẹp.

### “Rule mới báo thêm lỗi nghĩa là code vừa bị lỗi”

Không nhất thiết; scanner coverage có thể vừa mở rộng trên code cũ.

### “Mất findings sau upgrade là do bug đã fix”

Không nhất thiết; engine/model có thể thay behavior hoặc bỏ scan files.

### “No findings khi job bị timeout cũng là PASS”

Sai. Scan thất bại/partial phải được ghi rõ.

### “SAST biết cả quyền DB, Kubernetes và tool policy khi nhìn code”

Thông thường không đầy đủ. Runtime privileges, config và actual side effects cần kiểm bằng nguồn khác.

### “Prompt injection có thể được loại hoàn toàn bằng một static string rule”

Không. Model behavior là runtime, tool authorization và evaluation cần được kiểm độc lập.

### “Một rule phù hợp mọi languages/framework versions”

Không. Parser/APIs/source/sink semantics khác nhau; cần test per stack/version.

## 79. Checklist thiết kế và vận hành SAST injection rules

- [ ] Rule có ID, owner, phiên bản, language và mục tiêu rõ ràng.
- [ ] Có threat model và security invariant cụ thể.
- [ ] Xác định đúng untrusted sources, kể cả queue/DB stored data.
- [ ] Phân loại SQL, NoSQL, shell, LDAP, XPath, template, HTML, URL, tool sinks.
- [ ] Taint sink tập trung grammar/source argument, không nhầm bind tuple.
- [ ] SQL scalar values được bind, dynamic identifiers được allowlist.
- [ ] Nested NoSQL operator objects không được coi là scalar data.
- [ ] Shell source và CLI argument injection được phân biệt.
- [ ] LDAP/XPath dùng context-specific builders/variables.
- [ ] Template source được tách khỏi render values.
- [ ] HTML/DOM text và raw markup sinks được phân biệt.
- [ ] Header/CSV/URL/file paths có rules theo grammar riêng.
- [ ] XML external entity/deserialization có parser/config checks riêng.
- [ ] Tool executor có trusted policy guard, không dựa vào model claims.
- [ ] Model framework request APIs đúng version, aliases và wrappers.
- [ ] Source/sink custom helpers có regression tests.
- [ ] Không xem generic `sanitize`/`escape` là universal sanitizer.
- [ ] Không xem authentication là sanitizer cho injection.
- [ ] Có mapping for second-order and inter-service sources.
- [ ] Ghi rõ cross-language, reflection và dynamic dispatch gaps.
- [ ] Rule syntax và matcher engine được kiểm trên phiên bản đã pin.
- [ ] Có positive fixtures cho các injection paths chính.
- [ ] Có negative fixtures cho safe APIs/constant mappings.
- [ ] Có tests cho error/fallback/async flows.
- [ ] Có mutation tests hoặc known-bug corpus khi phù hợp.
- [ ] Precision/recall được tính trên labeled corpus, không suy từ số alerts.
- [ ] False positives được triage và dùng để cải thiện model.
- [ ] False negatives dẫn tới thêm fixtures/model hoặc ghi coverage gap.
- [ ] Rule messages cung cấp source, sink, remediation và context.
- [ ] Severity và confidence không được đánh đồng.
- [ ] Baseline có version/owner/plan giảm nợ.
- [ ] Suppression hẹp và có lý do, owner, expiry.
- [ ] CI gate phân biệt complete scan, partial scan và tool failure.
- [ ] Required jobs không cho merge khi scans bắt buộc missing.
- [ ] PR scan có whole-program context khi cần.
- [ ] Nightly/full scan bao phủ workers/frontend/stored procedures trong scope.
- [ ] Engine upgrade được differential-test trên fixtures và sample code.
- [ ] Findings artifacts không chứa secrets/PII ngoài policy.
- [ ] Logs/metrics không tạo high-cardinality raw labels.
- [ ] Findings được liên kết code owner và bug-tracking.
- [ ] Phát hiện thật được sửa tại source–sink, có code/test regression.
- [ ] Application runtime authorization và least privilege vẫn được kiểm riêng.
- [ ] Không tuyên bố đã QA chuyên môn hoặc an toàn production chỉ bằng PASS kỹ thuật.

## 80. Tổng kết

**SAST injection rule** là một cơ chế DevSecOps giúp tự động nhận diện khi dữ liệu không tin cậy có thể bị đưa vào vị trí cú pháp hoặc hành động có quyền, trước khi thay đổi được triển khai. Nhưng bản thân rule **không phải bằng chứng tuyệt đối** về lỗ hổng hoặc tính an toàn.

Sáu nguyên tắc quan trọng:

1. **Viết rule theo source–sink và grammar context.** Mục tiêu là nhận diện data→query/code/HTML/tool instruction, không tìm vài dấu nháy hay tên hàm.
2. **Mô hình safe APIs đúng chỗ.** SQL bindings, allowlisted identifiers, trusted templates, safe DOM và typed DSL có cơ chế khác nhau; generic sanitizers dễ tạo false negatives.
3. **Theo đường đi thực.** Call graph, aliases, async workers, stored data và cross-service boundaries có thể làm taint biến mất khỏi model.
4. **Test cả lỗi thật và code an toàn.** Positive/negative fixtures, mutation tests, representative scans và precision/recall giúp rule không bị quá ồn hoặc bỏ lọt.
5. **Đưa vào CI có trách nhiệm.** Rule version, baseline, suppression, scan coverage, parser health và failure modes cần được quản trị; no-data không phải PASS.
6. **Triage và sửa tại đúng boundary.** Reviewer xác nhận reachability, authority và side effects, rồi sửa SQL binding/NoSQL DSL/template/DOM/tool guard thay vì chỉ suppress cảnh báo.

Một chu trình SAST injection detection có thể áp dụng:

```text
Threat model and invariant
   → define sources, sinks and context-sensitive barriers
   → implement versioned pattern/taint/semantic rule
   → positive/negative and mutation rule tests
   → scan with coverage/health reporting
   → triage paths and validate actual risk
   → fix source/sink or authorization design
   → retain regression tests and monitor drift
```

Mục tiêu cuối cùng không phải có nhiều cảnh báo nhất, mà là **giảm những đường thực thi nơi dữ liệu ít tin cậy có thể trở thành truy vấn, lệnh, markup hoặc quyền công cụ**, đồng thời giữ kết quả quét có thể giải thích, kiểm thử và sử dụng được trong hoạt động phát triển hàng ngày.


