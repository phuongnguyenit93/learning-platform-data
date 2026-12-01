# IAST data flow — theo dấu dữ liệu chưa tin cậy trong runtime để phát hiện injection

> **Chương:** DevSecOps  
> **Bài học:** IAST data flow  
> **Mô-đun:** SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION  
> **Phạm vi:** Interactive Application Security Testing (IAST), instrumented runtime data flow, taint tracking, source–propagation–sanitizer–sink, kiểm thử và vận hành trong CI/CD. Nội dung tập trung vào phát hiện và khắc phục các lỗ hổng injection: SQL/NoSQL, OS command, LDAP, XPath/XQuery, template, XSS, path/URL, logging và những ranh giới sử dụng dữ liệu trong ứng dụng có LLM/tool.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **IAST (Interactive Application Security Testing)** và ý nghĩa của **data flow** trong một ứng dụng đang chạy.
2. Phân biệt IAST với **SAST**, **DAST**, kiểm thử đơn vị, fuzzing, code review và **RASP**.
3. Nhận diện **sources**, **propagators**, **validators**, **sanitizers/encoders**, **sinks** và **trust boundaries**.
4. Diễn giải một trace taint từ HTTP input tới SQL/NoSQL, shell, HTML/DOM, LDAP/XPath hoặc template engine; đánh giá vì sao một data flow có hoặc không dẫn đến injection.
5. Hiểu IAST instrument bytecode/runtime/framework theo cách nào ở mức khái niệm, không nhầm với giải pháp chỉ dùng log hoặc chỉ thu HTTP traffic.
6. Thiết kế **test traffic có coverage** để kích hoạt các nhánh và sinks cần đo; không mặc định agent có thể nhìn thấy code path chưa chạy.
7. Phân biệt finding có bằng chứng và false positive/false negative do sanitizer models, data-flow propagation, framework/version, reflection hoặc unsupported sinks.
8. Bảo vệ dữ liệu và hiệu năng khi chạy IAST: privacy, secrets, sampling, test tenant, agent access, overhead, build parity và công tác vận hành.
9. Đưa IAST vào quy trình **DevSecOps**: CI integration, triage, ownership, regression, severity, rollout và metrics.
10. Dùng các ví dụ, sơ đồ, test harness, finding template và checklist để review một deployment IAST thực tế.

## 1. IAST là gì?

**IAST — Interactive Application Security Testing** là phương pháp kiểm tra bảo mật ứng dụng **khi ứng dụng đang chạy và được tương tác/kiểm thử**, thường bằng cách instrument runtime, framework hoặc thư viện để quan sát luồng thực thi và dữ liệu đi tới các API nhạy cảm.

Trong bối cảnh injection, IAST cố gắng trả lời:

> “Dữ liệu mà caller không hoàn toàn kiểm soát được có đi qua những phép biến đổi nào và cuối cùng được truyền đến một API có thể hiểu nó như lệnh, truy vấn hoặc cú pháp thực thi không?”

Một IAST agent có thể nắm:

- HTTP entry point hoặc nguồn dữ liệu chưa tin cậy.
- Function/call stack và bước truyền dữ liệu.
- Những phép nối chuỗi, parsing, decoding hoặc formatting có ảnh hưởng tới giá trị.
- Library/API sinh query, process, HTML, template hoặc URL.
- Bằng chứng framework có dùng **prepared/bound arguments**, encoder hay sanitizer thích hợp không.
- File/line liên quan, test transaction và điều kiện thực thi, tùy instrumenter hỗ trợ.

**IAST không nhất thiết tự động tạo dữ liệu tấn công.** Nhiều hệ thống IAST cần test suite, browser automation, API checks hoặc người kiểm thử tạo traffic để chạy code paths; IAST quan sát những đường được kích hoạt.

## 2. “Data flow” trong IAST là gì?

**Data flow** là hành trình một giá trị đi qua chương trình:

```text
source (dữ liệu chưa tin cậy)
  → biến / property / parser / helper
  → transformation hoặc sanitizer
  → function/service/middleware
  → sink (API có ngữ nghĩa nhạy cảm)
```

Ví dụ:

```text
HTTP GET /search?q=...
  → request.query["q"]
  → String(q)
  → build "SELECT ..." bằng nối chuỗi
  → db.query(fullQuery)
```

Nếu `q` đi trực tiếp vào **SQL source text**, interpreter SQL có thể xem dữ liệu đó là một phần cú pháp truy vấn. Nếu query dùng parameterized values theo API hỗ trợ, luồng dữ liệu vẫn tồn tại nhưng **không nhất thiết còn SQL injection tại sink đó**.

Mục tiêu IAST là có **bằng chứng runtime** cho đường từ source tới sink và nhận biết **biện pháp bảo vệ có hiệu lực trong context hay không**.

## 3. Source, propagation, sanitizer và sink

| Khái niệm | Vai trò | Ví dụ |
| --- | --- | --- |
| **Source** | Điểm nhập dữ liệu có độ tin cậy thấp | Query params, body, headers, cookie, webhook |
| **Taint label** | Nhãn “có thể bị caller điều khiển” | Input từ `req.query.name` |
| **Propagation** | Truyền/copy/ghép dữ liệu tainted qua code | Assignment, concat, format, collections |
| **Transformation** | Thay giá trị hoặc biểu diễn | URL decode, lowercase, trim, JSON parse |
| **Validation** | Ràng buộc loại/grammar/semantic range | Allowlist enum, UUID parser |
| **Sanitizer/encoder** | Biến đổi theo ngữ cảnh để ngăn data thành cú pháp | HTML text escaping, LDAP filter escaping |
| **Safe API** | Tách cấu trúc lệnh khỏi dữ liệu | Prepared SQL, typed query builder |
| **Sink** | API diễn giải giá trị trong grammar/ngữ cảnh có rủi ro | SQL engine, shell, DOM HTML, template compiler |
| **Trust boundary** | Ranh giới giữa dữ liệu và quyền/diễn giải | HTTP→SQL, document→template, model→tool |
| **IAST finding** | Đường nguy cơ cùng bằng chứng và điều kiện | Query value được ghép vào SQL source |

**Không phải transformation nào cũng là sanitizer.** `trim()`, `lowercase()`, `String()` hoặc JSON serialization không tự chống SQL injection, XSS hay command injection.

## 4. Mô hình tổng quát IAST ở runtime

```mermaid
flowchart TD
  A[HTTP/API/Test request] --> B[App framework runtime]
  B --> C[Business code / dependencies]
  C --> D{Sensitive sink}
  D --> E[SQL / NoSQL / LDAP / XPath]
  D --> F[Process / filesystem / URL]
  D --> G[HTML / template / response]
  H[IAST instrumentation hooks] -. observes .-> B
  H -. observes .-> C
  H -. observes .-> D
  I[Taint source identification] --> H
  H --> J[Trace + policy engine]
  J --> K[Finding with evidence]
  L[CI / API tests / browser flows] --> A
  M[Privacy + sampling + access controls] --> H
```

Các bước:

1. App được chạy với các hooks/instrumentation tương thích.
2. Test gửi request và kích hoạt routes/branches.
3. Agent xác định hoặc gắn nhãn dữ liệu từ nguồn chưa tin cậy.
4. Agent theo dõi propagation trong phạm vi framework/runtime được instrument.
5. Khi dữ liệu tới sink, agent kiểm sink rule/context và các guards được biết.
6. Engine tạo finding hoặc evidence record, kèm route và code path nếu đủ dữ liệu.
7. Developer triage, sửa gốc, chạy lại regression.

**Không thấy finding không chứng minh code an toàn**: có thể route chưa được chạy, agent không quan sát loại taint/sink đó, hoặc configuration không đúng.

## 5. IAST khác SAST, DAST và RASP thế nào?

| Phương pháp | Dữ liệu chính | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **SAST** | Source/bytecode, control/data-flow tĩnh | Có thể kiểm nhiều nhánh không cần chạy | Có thể thiếu runtime context, false positives |
| **DAST** | HTTP/browser interaction từ ngoài | Thấy hành vi hệ thống deployed | Có thể khó xác định code line hoặc data propagation |
| **IAST** | Runtime-instrumented execution khi test | Theo dấu source→sink thực; stack và framework context | Chỉ thấy đường được kích hoạt và hooks hỗ trợ |
| **RASP** | Runtime security instrumentation khi app phục vụ traffic | Có thể phát hiện/ngăn một số hành vi trong runtime | Tính năng block/overhead tùy giải pháp; khác mục tiêu test |
| **Fuzzing** | Sinh biến thể input vào parser/API | Khám phá edge cases | Không tự chứng minh exploitability nếu thiếu oracle |
| **Code review** | Con người hiểu kiến trúc/semantic | Bắt business logic, authorization, unsupported paths | Tốn thời gian, phụ thuộc phạm vi và chuyên môn |

**IAST có thể dùng cùng kỹ thuật instrumentation với RASP**, nhưng IAST chủ yếu phục vụ **kiểm thử/phát hiện**, còn RASP tập trung bảo vệ/giám sát trong khi app hoạt động. Sản phẩm có thể kết hợp hai chức năng; phải xem cấu hình thực.

## 6. IAST không phải máy quét “tự hiểu mọi code”

Đôi khi có hiểu lầm: “Cài agent vào app là phát hiện mọi injection.” Không chính xác vì:

- Route chưa chạy thì agent khó quan sát execution path đó.
- Một callback/worker async có thể nằm ngoài scope agent.
- Có thể thiếu hooks cho thư viện/driver tự viết hoặc native code.
- Data taint có thể bị mất ở serialization, reflection, native method, subprocess hoặc external service boundary.
- Một sink không được instrument sẽ không tạo trace phù hợp.
- Rule/sanitizer model có thể sai với phiên bản framework hoặc context.
- Một data flow nhìn nguy hiểm nhưng actually safe vì allowlist/type/permission mà agent không hiểu.
- Một data flow chưa từng bị attacker kiểm soát nhưng agent gắn nhãn quá rộng.
- Chỉ thấy tainted input đến sink không đồng nghĩa payload đã thực sự thực thi.

**IAST là một nguồn bằng chứng mạnh, không là bằng chứng hoàn tất coverage.** Kết hợp source review, SAST, DAST, tests và threat modeling.

## 7. Bốn câu hỏi của một finding IAST có chất lượng

Với bất kỳ finding nào, hỏi:

1. **Source:** Attacker/user bên ngoài có thể kiểm soát giá trị nào, trong điều kiện quyền nào?
2. **Path:** Giá trị đi qua transformations và functions nào tới sink?
3. **Sink:** Interpreter nào nhận nó, ở **đúng ngữ cảnh** gì (SQL value, SQL identifier, shell argv, HTML text, JS source...)?
4. **Control:** Validation, safe API, encoding hoặc authorization nào đã được áp, có đúng tại sink không?

Sau đó mới đánh giá:

- **Reachability:** Route/branch có chạy thật trong triển khai?
- **Impact:** Có thể đổi câu truy vấn, thực thi code, XSS, SSRF hay chỉ lỗi parser?
- **Privilege:** Cần role đặc biệt hay public?
- **Exploitability:** Có test tái hiện với dữ liệu giả, không gây hại?
- **Mitigation:** Framework/version có escape/bind đúng không?
- **Scope:** Single tenant hay cross-tenant, read-only hay write?

**Không kết luận “Critical SQLi” chỉ từ một tainted parameter xuất hiện trong query log.**

## 8. Request sources phổ biến trong ứng dụng web

Nguồn được gắn taint có thể bao gồm:

| Source | Ví dụ | Lưu ý |
| --- | --- | --- |
| Query | `req.query.q` | Array/object coercion khác nhau theo parser |
| Route/path params | `req.params.id` | Có thể đã URL-decoded |
| Body JSON/form | `req.body.filter` | Nested object/operator risk |
| Cookies | `Cookie: theme=...` | Cookie tự khai được nếu không cryptographically protected |
| Headers | `User-Agent`, `Referer` | Client hoàn toàn có thể tùy biến |
| Upload metadata | Original filename, content type | Không dùng filename làm storage key |
| Upload content | Text/XML/CSV/ZIP/PDF | Parser, path và stored injection |
| Webhooks | External JSON/XML | Signature xác minh nguồn, không biến nội dung thành policy |
| GraphQL variables | `variables.search` | Query/resolver context |
| WebSocket/SSE | Event fields | Stateful flow, nhiều requests/messages |
| Environment/config | Deployment data | Có nguồn kiểm soát riêng, không mặc định user-tainted |
| Database value | Text do user từng lưu | Second-order/stored injection |
| Tool/API response | HTTP body, stderr | Downstream taint/trust semantics |

Một số IAST agents tập trung taint **HTTP ingress**, không tự theo dõi mọi database/external input. Review coverage/configuration cụ thể trước khi diễn giải số liệu.

## 9. Taint propagation trong string operations

Ví dụ:

```javascript
const input = String(req.query.q ?? "");
const trimmed = input.trim();
const label = "Search for: " + trimmed;
```

Dù có `String`, `trim` và nối với constant text, dữ liệu chưa tin cậy vẫn nằm trong `label`.

Các propagation operations cần chú ý:

- Copy/assignment, return value.
- String concat, interpolation, formatting.
- `substring`, `split`, `join`, regex replace.
- Collections/maps/objects và destructuring.
- JSON parse/stringify, XML parsing.
- URL encoding/decoding và Unicode normalization.
- Promise/callback/async context.
- Templating helper, serializer, ORM query builder.
- Conversion qua bytes và character encodings.
- Queue, file, cache hoặc database round-trip.

**Taint tracking phải dựa vào implementation của agent**, không suy rằng mọi biến thể trên đều được instrument. Khi thiếu support, có thể thấy trace bị đứt mà input vẫn chưa an toàn.

## 10. Sanitizer không phải “xóa mọi taint”

Tùy mục tiêu, một encoder có thể làm value an toàn cho **một sink cụ thể**:

- HTML text encoder bảo vệ text node.
- HTML quoted-attribute encoder bảo vệ attribute value, nhưng URL attributes còn cần policy.
- SQL bound value bảo vệ SQL **value** context, không bind table/column names.
- LDAP filter escaping khác LDAP DN escaping.
- URL encoder giúp đúng URI component grammar, không cho quyền fetch URL tùy ý.
- Regex validation có thể ràng buộc input grammar, không mặc định bảo vệ shell/SQL.
- JSON string escaping không bảo đảm an toàn khi nhúng vào HTML `<script>`.

Không nên để IAST rule gắn `sanitizeAll()` là “safe” cho mọi sink.

### Cặp sink đối lập

```text
input = "<b>hello</b>"

HTML text:
  escapeHTMLText(input) -> hiển thị text an toàn

JavaScript source:
  escapeHTMLText(input) -> không phải một JS source encoder

SQL value:
  preparedQuery("... WHERE name = ?", [input])
  -> dữ liệu không thành SQL grammar
```

**An toàn được chứng minh theo context và API thực**, không theo tên một helper.

## 11. Trust boundary phải được xác định bằng nghiệp vụ

Một biến chưa hẳn untrusted chỉ vì nó từng đến từ request, và một biến không hẳn trusted chỉ vì lấy từ DB.

Ví dụ:

```text
request.sort = "newest"
  → validate enum
  → server map "newest" to constant SQL column "created_at"
  → build ORDER BY created_at
```

Ở đây chuỗi identifier được chọn từ constant allowlist do developer sở hữu.

Ngược lại:

```text
DB.comment = "<untrusted text originally supplied by user>"
  → admin report
  → raw HTML concatenation
```

Dù dữ liệu đến từ DB, nó vẫn chưa được tin để làm HTML source.

IAST có thể không biết origin lâu dài của database value nếu taint labels không vượt persistence boundary. **Đừng coi absence of taint là proof of trust**.

## 12. Runtime evidence và source trace không phải một thứ

Một trace có thể có nhiều mức chi tiết:

| Mức | Bằng chứng | Diễn giải |
| --- | --- | --- |
| Source observed | HTTP value nhận từ `q` | Input có thể đã vào app |
| Tainted call observed | `db.query` nhận string liên quan `q` | Data flow khả nghi |
| Query structure observed | Raw SQL text chứa user-derived fragment | Nguy cơ SQL source injection |
| Safe binding observed | `db.execute(sql, [value])` | Value có thể đã được bound an toàn |
| Policy observed | URL host allowlist/AuthZ check | Có control, phải xác minh semantics |
| Runtime effect observed | DOM node mới, query altered, process spawned | Bằng chứng mạnh hơn về impact |
| Protected outcome | Operation denied/exception safe | Control có thể đã hoạt động |

Không nhất thiết IAST vendor nào cũng ghi tất cả các mức. Điều quan trọng là **triage dựa trên evidence thật**, không lấp chỗ trống bằng giả thuyết.

## 13. Khi nào finding là actionable?

Một finding nên dẫn tới sửa code nếu có:

- Endpoint/source cụ thể.
- Call stack hoặc file/function sink.
- Cơ chế data enters interpreter.
- Missing/ineffective guard.
- Reproducer trong môi trường test.
- Root cause fix được đề xuất.
- Severity có cơ sở từ impact và privileges.
- Owner của route/component.
- Test bảo vệ regression sau khi sửa.

Một cảnh báo chỉ ghi “Untrusted input used” không đủ để phân loại injection; đó có thể là **candidate cần điều tra**, không phải lỗ hổng confirmed.

## 14. Các phép đo cần ghi khi chạy IAST

Chỉ số hữu ích:

- Số routes/endpoints đã được test **có instrument**.
- Tỷ lệ test cases kích hoạt thành công entry points mục tiêu.
- Số unique sensitive sink callsites được quan sát.
- Số findings mới, reopened, fixed, accepted risks.
- Số findings có source→sink trace và code ownership.
- Time to triage/fix, change failure rate.
- False positive rate theo rule/runtime version.
- Agent overhead (CPU, memory, latency), crash/compatibility issues.
- Số unsupported sinks/libraries được ghi nhận.
- Phân bố test contexts theo AuthN/roles/tenants.
- Tỷ lệ regression tests pass trước và sau patch.

Không nên coi **số lượng requests**, **số MB trace** hoặc **không có findings** là coverage bảo mật đầy đủ. Sử dụng nhiều metrics và ghi rõ denominator.

## 15. IAST data flow là một lát cắt của DevSecOps

Một pipeline mẫu:

```mermaid
flowchart LR
  A[Developer commit] --> B[Build + unit tests]
  B --> C[SAST / dependency checks]
  C --> D[Deploy instrumented staging]
  D --> E[API + integration + browser tests]
  E --> F[IAST trace / policy analysis]
  F --> G[Normalize / deduplicate / triage]
  G --> H{Release gate policy}
  H -->|Pass| I[Deploy / rollout]
  H -->|Block| J[Fix + regression]
  J --> A
  I --> K[Runtime monitoring / feedback]
  K --> A
```

IAST phù hợp tại nơi ứng dụng **đang chạy với test traffic kiểm soát được**. Nếu chỉ cài agent trong build artifact nhưng không thực thi tests, coverage thường rất hạn chế.

## 16. SQL injection: nhìn rõ giá trị được ghép vào query hay bind thành tham số

Với một endpoint tìm kiếm:

```javascript
// KHÔNG AN TOÀN: q được dùng để tạo SQL source text.
app.get("/search", async (req, res) => {
  const q = String(req.query.q ?? "");
  const rows = await db.unsafeQuery(
    "SELECT id, name FROM items WHERE name = '" + q + "'"
  );
  res.json({ rows });
});
```

Dữ liệu truyền:

```text
HTTP query.q
  → String coercion
  → concatenation with SQL literal
  → db.unsafeQuery(fullStatement)
```

Điểm IAST cần nhận ra: **một phần của SQL statement text được xây từ nguồn chưa tin cậy**.

Cách sửa:

```javascript
app.get("/search", async (req, res) => {
  const q = String(req.query.q ?? "");
  const rows = await db.execute(
    "SELECT id, name FROM items WHERE name = ?",
    [q]
  );
  res.json({ rows });
});
```

**Placeholder syntax thay đổi theo driver** (ví dụ PostgreSQL thường `$1`, thư viện MySQL/SQLite có cách khác). Ví dụ này chỉ minh họa prepared/bound values; cần dùng API của adapter thật.

### Quan sát ở IAST

Một trace “q đến database” **không đủ để báo lỗi**. Value vẫn đến database trong trường hợp parameter binding an toàn. Agent phải phân biệt **query structure** với **bound parameters** hoặc reviewer kiểm code/query telemetry.

## 17. Dynamic SQL structure: khi giá trị không thể bind identifier

Một sorting endpoint:

```javascript
const sort = String(req.query.sort ?? "recent");
const sql = "SELECT id FROM items ORDER BY " + sort;
await db.query(sql);
```

Raw user input quyết định SQL identifier/expression. Một prepared statement **không thường bind table/column/keyword name như value**.

Cách dùng mapping constant:

```javascript
const SORT_COLUMNS = new Map([
  ["recent", "created_at"],
  ["name", "name"]
]);

const rawSort = req.query.sort;
const key = typeof rawSort === "string" ? rawSort : "";
const column = SORT_COLUMNS.get(key) ?? "created_at";

const rows = await db.query(
  "SELECT id FROM items ORDER BY " + column
);
```

Ở đây statement source vẫn có string concatenation nhưng `column` chỉ lấy từ constant allowlist. IAST có thể báo cảnh báo nếu mô hình propagation không hiểu lựa chọn trusted constant, và reviewer cần **đọc code trước khi kết luận**.

**Đánh giá tính an toàn bằng tập giá trị có thể tới sink**, không chỉ có dấu `+` hay không.

## 18. SQL/ORM: query builder vẫn có raw escape hatch

ORM và query builders có thể giúp parameterization nhưng nhiều thư viện có API raw:

```text
repository.findByName(name)             → thường bind value
query.where("name = ?", [name])         → dùng placeholder nếu đúng driver
query.orderByRaw(userSort)              → cần review
query.raw("... " + requestValue)        → cần review
```

Các câu hỏi IAST/code review:

- Value có được đưa vào bind parameter array/typed API không?
- Raw fragments có nhận request/body/filter config chưa tin cậy không?
- Một query template được cache hoặc sinh từ file/document do user thay đổi không?
- Bulk update/delete có tenant/AuthZ scope không?
- Error messages có lộ raw query/bind values ra HTTP/log viewer?
- Driver wrapper/custom function có được agent instrument không?
- Transpiled or generated code có ảnh hưởng source map/stack của finding?

**Không coi tất cả ORM data flow là safe**; nhưng cũng không gắn tất cả query builder calls là SQL injection.

## 19. NoSQL injection: data object có thể đổi vai trò thành operator

Một API nhận JSON body:

```javascript
// KHÔNG NÊN: truyền thẳng object chưa kiểm schema vào query.
const account = await users.findOne(req.body.filter);
```

Tainted value ở đây không nhất thiết là **string**; có thể là object có key/operator mà query engine diễn giải.

Một thiết kế explicit:

```javascript
const input = req.body;
if (!input || typeof input.username !== "string") {
  return res.status(422).json({ code: "INVALID_USERNAME" });
}
if (!/^[a-z0-9_-]{1,40}$/i.test(input.username)) {
  return res.status(422).json({ code: "INVALID_USERNAME" });
}
const account = await users.findOne({
  username: input.username
});
```

### IAST data-flow nuance

Agent phải có **structural taint model** cho objects và Mongo/NoSQL driver APIs; chỉ theo dõi strings có thể bỏ lọt operator/key injection. Reviewer cần kiểm:

- User có kiểm soát query **shape** không?
- Có schema strict và từ chối unknown fields không?
- Có tập operators/filters được phép nếu nghiệp vụ cần tìm kiếm động không?
- Có object-level access scope không?

Input schema và AuthZ là hai control khác nhau. Một username hợp lệ về regex vẫn có thể thuộc tài khoản ngoài quyền.

## 20. OS command injection: shell source khác argv arguments

Một đường nguy hiểm:

```python
import subprocess

def list_files(user_pattern: str):
    # KHÔNG AN TOÀN: ghép dữ liệu vào shell command source.
    return subprocess.check_output(
        "some-tool --find " + user_pattern,
        shell=True,
        text=True,
    )
```

IAST cần phân biệt `shell=True`/shell command string với typed process runner.

Hướng thiết kế tốt:

```python
import subprocess

ALLOWED_PRESETS = {
    "recent": "--recent",
    "all": "--all",
}

def run_report(preset: str) -> str:
    flag = ALLOWED_PRESETS.get(preset)
    if flag is None:
        raise ValueError("Unsupported preset")

    result = subprocess.run(
        ["/usr/local/bin/report-tool", flag],
        shell=False,
        cwd="/srv/report-work",
        capture_output=True,
        text=True,
        timeout=5,
        check=True,
    )
    return result.stdout[:2048]
```

**Lưu ý:** Executable/path trong ví dụ là môi trường giả định, cần tồn tại và được phép thực thi khi chạy integration test. `shell=False` làm giảm shell injection nhưng **không tự chống argument injection** nếu argv cho user chọn flags, không chống path traversal/TOCTOU và không cấp quyền chạy command. Vì vậy dùng constant allowlist, working directory và sandbox.

Một IAST agent cần biết process API và loại arguments; “taint đến `subprocess.run`” không tự là lỗi nếu taint nằm trong một filename data argument được xử lý an toàn theo contract.

## 21. LDAP injection: filter context và DN context khác nhau

Một filter builder sai:

```text
(&(objectClass=person)(uid=<raw-user-input>))
```

Nếu raw value chèn vào grammar của LDAP filter, có rủi ro thay đổi query semantics.

IAST cần quan sát:

- Input user đến filter source hay bound/escaped value?
- API có phân biệt **LDAP filter** (RFC 4515) và **DN** (RFC 4514) không?
- User có thể thay base DN, attributes, search scope hoặc filter structure không?
- Escape có diễn ra **đúng context và đúng thứ tự** không?
- Backend authorization/least privilege có giới hạn dữ liệu search được không?

**Không đánh đồng LDAP escaping với HTML escaping**, và không tự viết escaping bằng replace một vài ký tự.

Một IAST product có thể thiếu hook cho client LDAP chuyên biệt; ghi limitation và thêm unit/integration tests cho LDAP query builder.

## 22. XPath/XQuery injection: expression source phải tách khỏi dữ liệu

Tương tự SQL, XPath/XQuery cho phép expressions có cấu trúc:

```text
//user[name = <unsafe-expression-construction>]
```

Nếu application nối chuỗi chưa tin cậy thành biểu thức, parser có thể diễn giải cú pháp ngoài ý định. Hướng vững hơn:

- Parameter/variable binding nếu XPath engine hỗ trợ.
- Fixed expression source do developer sở hữu.
- Allowlist path/query structure khi cần dynamic selection.
- XML parser được cấu hình chống XXE.
- Chặn input độ sâu/kích thước vượt cap.
- Kiểm document/resource authorization sau truy vấn.

**IAST có thể bắt được data flow tới API compile/evaluate expression**, nhưng phải biết framework XPath cụ thể và loại value có được bind hay ghép source.

## 23. Template injection: data trở thành template source

Một đường rủi ro:

```python
# KHÔNG AN TOÀN khi raw_content do user kiểm soát:
template = template_engine.from_string(
    "<h2>" + raw_content + "</h2>"
)
return template.render(context)
```

Nếu engine biên dịch source này, user data có thể được hiểu như template syntax.

Tách source và data:

```python
# Trusted template source:
template = template_engine.get_template("preview.html")
return template.render({"content": raw_content})
```

Dù vậy, HTML autoescape phải bật đúng context; `|safe`/raw HTML escape hatch có thể gây XSS.

IAST cần theo dấu:

- `raw_content` đến template compile API hay chỉ tới context binding?
- Template engine có sandbox/allowlist nếu ứng dụng cho phép user-authored templates không?
- Helper functions, object capabilities, filesystem/network có bị expose không?
- Có bypass tương tự `render_template_string`/`evaluate` không?
- Output được browser parse như HTML/JS/CSS ở đâu?

**Template source an toàn không bảo đảm output ở mọi context đều được encode đúng.**

## 24. Reflected XSS: sink HTML phải được đánh giá tại output context

Server code:

```javascript
// KHÔNG AN TOÀN:
res.type("html").send(
  "<p>Search: " + String(req.query.q ?? "") + "</p>"
);
```

Dòng dữ liệu:

```text
req.query.q
  → String()
  → HTML source concatenation
  → HTTP response text/html
  → browser HTML parser
```

Fix bằng template engine autoescape hoặc client `textContent`; với HTML output, phải encode theo **HTML text/quoted attribute context**. Không dùng generic encoding chung cho JS source/URL/CSS.

### IAST limitation

Agent trong server có thể quan sát `res.send` nhưng **không nhất thiết thấy browser DOM execution**. Một trace server-side giúp tìm reflected output risk; browser automation/DAST có thể xác minh DOM và CSP/browser behavior.

**HTTP response chứa input chưa đủ kết luận XSS** nếu output là JSON/plain text hay được escape theo đúng context.

## 25. DOM XSS: phía client có thể nằm ngoài IAST server-agent

Một frontend:

```javascript
const q = new URLSearchParams(location.search).get("q") ?? "";
document.querySelector("#results").innerHTML = q;
```

Source và sink đều ở browser. Nếu IAST chỉ instrument Java/JVM hoặc Node backend, **luồng này có thể hoàn toàn vô hình với agent**.

Phòng vệ:

```javascript
document.querySelector("#results").textContent = q;
```

Với URL attributes, kiểm scheme/destination; với rich HTML, sanitizer có allowlist và DOM tests. Để đo DOM XSS, cần browser-focused scanning/DOM taint instrumentation hoặc tests; IAST vendor có thể có phần hỗ trợ frontend, nhưng không mặc định.

## 26. Stored XSS và second-order injection: taint có thể đứt ở DB

```mermaid
flowchart LR
  A[POST comment] --> B[Validate text length]
  B --> C[(Database stores raw text)]
  C --> D[GET admin comments]
  D --> E[Template / DOM renderer]
  E --> F{Output context safe?}
  F -->|Text binding| G[Literal text]
  F -->|Raw HTML| H[Potential stored XSS]
```

Nếu IAST gắn taint ở `POST` rồi kết thúc request, taint label có thể **không tồn tại** khi `GET` ở request khác đọc DB record. Đây là giới hạn phổ biến nếu agent không hỗ trợ propagation qua storage/database.

Cách bổ sung:

1. Dùng test fixtures lưu markup-like data giả.
2. Gọi route reader/admin view trong isolated test tenant.
3. Quan sát data được đưa vào HTML/raw DOM sink hay text binding.
4. Dùng browser DOM assertion, không chỉ server response string.
5. Review provenance của DB fields từ user input.
6. Cân nhắc cấu hình persistence taint nếu product hỗ trợ, nhưng có privacy/overhead implications.

**Stored input không tự thành trusted chỉ vì đã nằm trong database.**

## 27. Path traversal và filename: sink là filesystem API

Sources thường gặp:

- Uploaded `originalFilename`.
- URL/path parameter.
- Archive entry name.
- User-selected export path.
- Client-supplied object key.

Một rủi ro:

```python
from pathlib import Path

BASE = Path("/srv/private-uploads")

def unsafe_open(name: str):
    # KHÔNG AN TOÀN: raw name có thể điều khiển path.
    return (BASE / name).read_bytes()
```

Biện pháp vững hơn:

- Sinh opaque storage key từ server; tách original filename làm metadata.
- Authorize file ID/resource theo principal/tenant.
- Dùng filesystem APIs hỗ trợ directory handle/symlink/race protection.
- Không chỉ kiểm `startswith` trên chuỗi.
- Validate canonical/normalized path theo platform và API thật.
- Không tự percent-decode nhiều lần sau path validation.
- Giới hạn kích thước file, zip extraction depth và output root.

IAST agent cần instrument filesystem APIs, không suy mọi tainted filename đã tạo path traversal exploit; xem root containment và AuthZ.

## 28. SSRF và URL-based sinks: parsing, DNS và redirects

Một ứng dụng nhận URL rồi gọi HTTP client:

```javascript
// CẦN REVIEW: raw user URL được dùng trong outbound fetch.
const response = await fetch(req.body.url);
```

Rủi ro không chỉ là cú pháp URL. Phải xác minh:

- Allowed schemes, hostnames, ports.
- IPv4/IPv6 và DNS resolution tới private/link-local/internal networks.
- Redirect target checks.
- DNS rebind/time-of-check–time-of-use mitigation.
- Egress network policy.
- Credentials, headers và sensitive tokens không tự đi kèm.
- Response size/time/redirect depth limits.
- Resource/request ownership và business intent.

IAST có thể thấy user-derived URL đến HTTP client, nhưng **không tự biết toàn bộ network egress guardrails của deployment**. Kết hợp integration testing với network policy.

## 29. HTTP header và CRLF injection: sink là response protocol

Một app có thể gán `Location`, `Content-Disposition` hoặc custom headers từ input. Nếu API chấp nhận CR/LF hoặc parsing khác nhau giữa layers, giá trị có thể thay cấu trúc response.

IAST cần kiểm:

- Source có đi vào header value raw không?
- Framework/header builder có reject invalid characters không?
- URL redirect có allowlist policy không?
- Filename trong `Content-Disposition` có format/encoding đúng không?
- Proxy/gateway có decode value hoặc tạo error page mới không?
- Tests có query values `%0D`/`%0A`, literal CR/LF, quotes trong môi trường test không?

**HTML escaping không bảo vệ HTTP headers**. Kiểm theo header grammar/URL policy và dùng framework safe header APIs.

## 30. Logging/CSV injection: từ input sang hệ thống phân tích

Một chương trình log:

```javascript
// KHÔNG NÊN: raw input được nối vào text log.
logger.info("Bad filter: " + req.query.filter);
```

Với CR/LF/control chars, raw text logs có thể bị chia dòng hoặc làm sai người đọc. Một JSON structured logger có thể giúp giữ field framing, nhưng nếu log viewer lấy raw field đưa vào `innerHTML` hoặc export sang CSV, nguy cơ stored injection vẫn tồn tại.

IAST có thể xem logging API là sink nếu rule pack hỗ trợ; nhiều agents tập trung SQL/XSS/command hơn, vì vậy cần **code review theo downstream sink**.

Kiểm thử:

- Event type/severity/tenant/actor do server tạo.
- Không log raw credentials/PII/SQL parameter values.
- Field size cap và redaction.
- Log viewer escape text.
- CSV export có spreadsheet formula policy.
- AI incident summarizer coi raw log contents là untrusted evidence.

## 31. Prompt injection trong chuỗi tool/LLM không giống mọi IAST taint sink

Một model có thể đọc tài liệu ngoài:

```text
document body (untrusted)
  → RAG context
  → LLM recommendation
  → proposed tool call
  → backend tool policy
  → executor
```

**IAST truyền thống** thường instrument framework/runtime APIs, không tự hiểu “LLM đã làm theo chỉ thị trong tài liệu”. Do đó:

- IAST vẫn hữu ích tại executor: SQL query, network fetch, OS process, file writes.
- Cần riêng prompt-injection evaluation, provenance tracking và policy tests cho model/tool boundary.
- Tool name, arguments, principal và tenant scope phải được validate ở backend.
- Không coi model-proposed request là authorization.
- Dữ liệu ngoài không được thay system/developer policy hoặc quyết định side effects.
- Detection ở mô hình không thay guardrails có tính quyết định.

Nếu một công cụ IAST công bố hỗ trợ LLM/tool calls, kiểm **thực sự instrument điểm nào** (model requests, tool router, downstream APIs) và evidence/policy scope; không suy từ tên sản phẩm.

## 32. Một sink có thể an toàn cho một context nhưng nguy hiểm cho context khác

Bảng định hướng:

| Data flow | Sink/grammar | Control cần tìm |
| --- | --- | --- |
| `name` → SQL value | SQL prepared execution | Bound parameter |
| `sort` → SQL column | SQL identifier grammar | Mapping tới constants |
| `filter` → Mongo query | NoSQL operator/object | Strict schema + typed query |
| `filename` → filesystem path | OS filesystem/path | Server key, containment, AuthZ |
| `term` → HTML text | Browser HTML text | Autoescape/`textContent` |
| `html` → DOM raw sink | Browser HTML parser | Trusted source hoặc sanitizer |
| `url` → outbound request | HTTP client/network | Scheme/host/IP/redirect/egress policy |
| `arg` → shell command | Shell source | Không build shell string; safe argv |
| `arg` → argv option | Executable argument parser | Enum/allowlist/option separator nếu phù hợp |
| `value` → LDAP filter | LDAP filter grammar | Context-specific escaping |
| `value` → LDAP DN | DN grammar | DN escaping khác filter |
| `value` → XPath | XPath expression | Variable binding/fixed source |
| `content` → template compiler | Template expression | Trusted source/data binding |
| `text` → log viewer | JSON/HTML | Structured log + DOM text |
| `text` → CSV export | CSV + spreadsheet | CSV quoting + formula policy |
| `modelOutput` → tool | Typed operation | AuthN/AuthZ/approval/action policy |

**Không dùng một global sanitizer để “xóa taint”.** Tìm **đúng phép bảo vệ tại đúng sink**.

## 33. Các mô hình instrumentation IAST thường gặp

IAST có thể được triển khai bằng nhiều kỹ thuật:

- **Language runtime/bytecode instrumentation:** Hook methods trong JVM/CLR hoặc runtime hỗ trợ để theo dõi sources/sinks và propagators.
- **Framework/library hooks:** Quan sát HTTP router, DB driver, template engine, process runner, XML parser, logging.
- **Application agent/SDK:** Thêm agent vào tiến trình ứng dụng và gửi trace/rule events đến analysis service.
- **Test-framework integration:** Liên kết request/test case với data-flow observations, đôi khi bật detection theo phiên test.
- **Hybrid:** Kết hợp runtime hooks, proxy traffic, browser instrumentation hoặc static metadata.

Mỗi phương pháp có trade-offs về độ phủ, overhead, privacy và khả năng tương thích.

**Instrumentation không phải lúc nào là APM.** APM đo latency/transactions/error rates; IAST cần hiểu **nguồn dữ liệu và sink semantics** để phát hiện injection. Một distributed trace có spans không đồng nghĩa có taint tracking.

## 34. Taint label ở runtime có thể được theo dõi theo những mức nào?

Một số IAST engine theo dõi “tainted/untrusted” ở mức object/string; một số khác có thể theo dõi **phần ký tự** trong chuỗi, ví dụ value đã ghép với constant.

Minh họa:

```text
SQL = "SELECT * FROM users WHERE name='" + input + "'"

Position:
  [trusted constant][tainted segment][trusted constant]
```

**Range-aware taint** có thể giúp phân biệt phần nào trong statement là dữ liệu chưa tin cậy. Nhưng:

- String builder có thể mất provenance tùy hook support.
- Charset encode/decode tạo byte arrays khác object.
- Native libs/FFI không nhất thiết truyền taint đúng.
- Cached/persisted data có thể không giữ label.
- Hashing, numeric conversion, enums có semantics khác string propagation.
- Một sanitization step có thể loại rủi ro cho một sink nhưng không cho sink khác.

Không tự suy loại taint granularity từ một ảnh trace đẹp. Kiểm vendor/runtime, supported libraries và positive/negative fixtures.

## 35. Coverage: “code chạy” khác “dữ liệu đến sink”

Có ít nhất ba cấp coverage:

1. **Route executed:** Một request chạm endpoint.
2. **Branch/function executed:** Logic liên quan được chạy, kể cả error path.
3. **Security-sensitive data-flow executed:** Untrusted value đi qua source và reach sink trong branch đó.

Ví dụ một test chỉ gọi `GET /reports` khi không có filters có thể phủ route nhưng **không kích hoạt raw dynamic filter builder** ở nhánh lỗi.

IAST cần test traffic đủ:

- Success and failure paths.
- Logged-in và anonymous roles.
- Admin/reporting routes nếu scope cho phép.
- Query/body combinations.
- Nested filters và dynamic structure options.
- File upload/download, batch, webhook, async jobs.
- Locale/encoding variants.
- Feature flags và fallback paths.
- Redis/cache hit/miss, DB errors và retry behavior.

**Coverage nên gắn với risk-bearing flows, không chỉ con số endpoint count.**

## 36. Test traffic tạo bởi ai?

IAST engine thường **không đồng nghĩa với một test generator**. Các nguồn traffic có thể là:

| Traffic producer | Phù hợp cho | Cần kiểm |
| --- | --- | --- |
| Unit/integration tests | Adapter/service behavior | Có chạy cùng instrumented process không? |
| API contract tests | REST/GraphQL paths | Auth, payload, content type, errors |
| Browser E2E tests | UI + DOM + server routes | Login, hydration, rich content |
| DAST crawler/scanner | Khám phá input surfaces | Test environment và rate limits |
| Fuzzer | Boundaries, encodings, parser states | Resource budgets và deterministic oracle |
| Synthetic traffic scripts | Rare workflow, scheduled jobs | No real external side effects |
| Manual QA | Complex business journeys | Reproducibility và session tagging |
| Replay of sanitized traffic | Representative branch behavior | Privacy, replay permissions, idempotency |

Nếu không có test traffic, IAST agent chỉ quan sát rất ít đường. Không nên tạo traffic phá hoại hoặc thử trên production ngoài phạm vi được phép.

## 37. Gắn test case với IAST finding

Một finding có giá trị hơn nếu biết:

- Test ID.
- Build/revision ID.
- Endpoint/operation ID.
- Authenticated test role (không cần username thật).
- Request correlation ID.
- Agent/runtime version.
- Source field name (không log raw value).
- Sink class/method.
- Stack/source location.
- Guard evidence.
- Policy/rule ID.
- Timestamp/environment.
- Finding fingerprint.

Một schema **minh họa** (không phải format của vendor cụ thể):

```json
{
  "finding_id": "IAST-0042",
  "rule_id": "sql.dynamic.statement",
  "severity": "high",
  "app_build": "build-204",
  "environment": "staging-security",
  "test_case": "api-search-dynamic-sort",
  "route_id": "GET /api/search",
  "source": {
    "type": "http.query",
    "field": "sort"
  },
  "sink": {
    "type": "sql.statement_builder",
    "location": "SearchRepository.buildSort"
  },
  "status": "needs_triage",
  "raw_sensitive_values_included": false
}
```

**Không suy từ field `severity=high` rằng exploit đã được xác nhận.** Severity cần review theo ảnh hưởng và khả năng khai thác.

## 38. Correlation ID và distributed tracing

Một request có thể đi:

```text
Ingress → API → job queue → worker → database/template
```

IAST agent ở API service **không tự quan sát** các hàm chạy trong worker process. Correlation giúp gắn sự kiện cùng workflow, nhưng:

- Trace ID không chứng minh taint vượt service.
- Một value đã serialize/deserialize có thể mất taint label.
- Worker có thể dùng service account khác và permission khác.
- Queue message fields cần schema/ACL riêng.
- API trace có thể kết thúc trước khi job error xuất hiện.
- Không nên dùng raw client-provided trace ID làm trusted identity.

Một multi-service IAST deployment phải ghi rõ **instrumented services** và **blind spots**, không suy “distributed trace xuyên suốt” là data-flow provenance xuyên suốt.

## 39. Framework, runtime và library compatibility

Trước khi bật IAST, kiểm:

- JVM/CLR/Node/Python/Go runtime và supported versions.
- Web framework: routing, body parser, template layer.
- SQL/NoSQL driver và ORM versions.
- Process execution, LDAP/XPath/XML and HTTP client APIs.
- Native extensions/FFI.
- Async execution patterns, promises, coroutines, thread pools.
- Streaming/parsers, reactive pipelines.
- Containers/serverless/short-lived processes.
- Encryption/compression/serialization boundaries.
- Agent compatibility với profiler/APM/coverage instrumentation khác.
- Release notes/known limitations của agent theo phiên bản.

**Không dựa vào tên framework chung chung**. Một major version đổi handler/driver có thể khiến hooks không còn nhận đúng source hoặc sink.

## 40. Instrumentation startup và deployment parity

Một mô hình an toàn trong test environment:

```text
Build application artifact
  → deploy same app version to isolated staging
  → attach/enable compatible IAST agent
  → verify agent health and runtime hooks
  → run seeded integration/API/browser tests
  → collect findings + test correlation
  → disable/remove agent when pipeline ends
```

Không tự đặt environment variables giả mang tên một sản phẩm IAST rồi coi là cấu hình chuẩn. Cách attach agent khác nhau tùy runtime/vendor:

- JVM agent arg hoặc profiler API.
- Container init/instrumentation injection.
- Runtime startup module/SDK.
- Framework plugin/agent instrumentation.
- Kubernetes admission/controller injection nếu được tổ chức phê duyệt.

Cần xác minh build hash, startup flags, config source, network egress và data ownership. Một agent “được cài” nhưng không hook được DB driver là test chưa đạt chuẩn.

## 41. Container/Kubernetes: những điểm vận hành cần đo

Khi đưa IAST vào staging Kubernetes:

- Image digest của app giống artifact dự kiến release.
- Agent version được pin và tương thích.
- Giới hạn CPU/memory, tránh OOMKilled do instrumentation.
- Số replicas/canary đủ để test repeatable.
- Readiness/liveness/startup probes không biến agent failure thành loop.
- Egress tới collector theo allowlist và TLS.
- Agent credentials từ secret manager, không hardcode trong manifest.
- RBAC tối thiểu, không yêu cầu quyền cluster-wide không cần thiết.
- Pod logs và collector retention/redaction theo data policy.
- Rollout/rollback plan khi latency tăng hoặc agent không tương thích.
- Trace/finding metadata có build/service identity rõ.
- Không để IAST instrumentation của tenant này thấy raw payload tenant khác ngoài quyền.

**Không nên biến IAST test thành một deployment production toàn cluster chỉ để lấy số lượng findings**. Chọn staging/scope, đo overhead và đánh giá nguy cơ.

## 42. Performance overhead: những gì phải đo

Instrumentation có chi phí:

- CPU tăng khi intercept nhiều methods.
- Memory cho taint labels, stack buffers, trace queues.
- Latency request tăng.
- Garbage collection hoặc object allocation tăng.
- Startup time.
- Throughput giảm khi high cardinality.
- Extra network traffic tới collector.
- Disk usage khi local buffering.
- Overhead tăng theo payload length/depth hoặc enabled rules.
- Tương tác với JIT/runtime compilation và APM agents.

Đo trên:

| Metric | Baseline no IAST | With IAST |
| --- | --- | --- |
| P50/P95/P99 latency | Đo bằng load test có kiểm soát | Đo cùng traffic |
| CPU usage | Cùng build và resources | So delta |
| Memory/GC | Cùng container limits | So delta |
| Throughput | Cùng concurrency | So delta |
| Error/crash rate | Baseline | Quan sát regression |
| Startup time | Baseline | Quan sát impact |
| Collector egress | Không agent | Bounded telemetry |
| Findings completeness | Baseline không có IAST | Known positive/negative fixtures |

**Không có một con số overhead chung** cho mọi agent/framework/workload. Đặt SLO và điều kiện rollback theo hệ thống thực.

## 43. Privacy: data-flow evidence có thể chứa dữ liệu nhạy cảm

Một trace chi tiết có thể ghi:

- Raw HTTP query/body.
- Cookies hoặc Authorization header.
- SQL bind parameters và user email.
- File paths/usernames.
- Source code snippets nội bộ.
- Database URLs/hostnames.
- Stack traces chứa tên service và modules.
- Tool output/LLM prompts có PII.

Thực hiện:

1. Chọn **metadata-first**; hạn chế raw payload capture.
2. Redact field-level trước transmission và storage.
3. Encrypt telemetry in transit/at rest.
4. Collector tenant/team isolation và RBAC.
5. Retention ngắn phù hợp điều tra và yêu cầu pháp lý.
6. Log access audit và export permissions.
7. Data residency và third-party vendor review khi cần.
8. Không đưa secret thật vào fuzz/IAST test fixtures.
9. Kiểm APM/proxy/log cùng capture raw data ngoài IAST.
10. Delete/rotate canary artifacts sau test.

**Một công cụ bảo mật không được biến thành kênh thu thập secrets ngoài phạm vi.**

## 44. Redaction và privacy có thể làm mất bằng chứng

Nếu mọi input đều bị thay bằng `[REDACTED]` trước khi agent đánh dấu taint, trace có thể không còn chứng minh **giá trị nào đến sink**. Ngược lại, thu đủ raw string để chứng minh path có thể vi phạm privacy.

Giải pháp thường là:

- Taint labels/provenance IDs thay vì full values.
- Field names, types, lengths, encode/context labels.
- Hashed or sampled values **không dùng như fingerprint nhận diện cá nhân** nếu không có chính sách.
- Synthetic test corpus có ID xác định và không có PII.
- Selective short-lived evidence capture trong isolated lab.
- Cross-check source/sink IDs với request ID.
- Restricted access cho forensic traces chi tiết.

**Thiết kế kiểm chứng bảo mật và bảo mật dữ liệu phải được cân bằng ngay từ đầu**, không đợi có incident.

## 45. Rule tuning: false positives và false negatives

### False positive có thể xảy ra khi

- Input đi tới SQL driver nhưng dưới dạng **bound value**.
- Sorting identifier lấy từ trusted constant map.
- Raw HTML sink chỉ nhận trusted static markup.
- URL đã qua strict destination allowlist tại nơi khác.
- Runtime taint propagation quá rộng, không phân biệt field source và field do server tạo.
- Agent không hiểu sanitizer hoặc framework escaping.
- Test fixture dùng payload marker giả nhưng không có attacker reachability.

### False negative có thể xảy ra khi

- Route chưa được test.
- Data được gửi sang worker/service không instrument.
- IAST hook không hỗ trợ driver/custom wrapper.
- Taint label mất sau serialization/byte conversion/storage.
- DOM XSS chỉ có ở frontend mà agent server-side không đo.
- XSS chỉ xuất hiện sau HTML/JS reparse.
- Một sanitizer được model là trusted nhưng thực tế sai output context.
- Native/FFI/process or reflection path không được quan sát.

**Rule tuning phải giữ cả negative và positive regression fixtures**. Đừng whitelist cả module chỉ để dashboard “sạch”.

## 46. Finding fingerprint và deduplication

Một testcase có thể chạy 1.000 requests và tạo 1.000 trace events cho **một root cause**.

Fingerprint nên gắn với:

- Rule ID/category.
- Source type và normalized field identity.
- Sink callsite hoặc stable source location.
- Application/module/service ID.
- Relevant code path/call stack abstraction.
- Build/version và remediation state.

Không dùng raw user input làm fingerprint vì privacy/high cardinality. Nhưng **cũng không gộp quá mức** các findings khác context: một method có thể được gọi cả với bound params và raw dynamic source ở branch khác.

### “Đã sửa” phải dựa trên gì?

- Code change sửa root cause.
- Regression test kích hoạt đúng path và sink.
- IAST rescan với cùng test coverage và agent rules.
- Không tái xuất hiện flow thiếu protection.
- Tests xác nhận chức năng vẫn đúng.

**Finding biến mất vì test không còn chạy hoặc agent bị tắt không phải bằng chứng remediation.**

## 47. Severity: từ data flow đến risk

IAST thường có rule severity, nhưng tổ chức nên hiệu chỉnh theo:

| Tiêu chí | Câu hỏi |
| --- | --- |
| Exposure | Endpoint public, authenticated hay internal? |
| Reachability | Attacker có thể điều khiển source tới sink không? |
| Sink | SQL, shell, HTML, template hay logging? |
| Guard | Parameterization, encoding, allowlist có hiệu lực? |
| Privilege | Process/DB/tool đang chạy quyền gì? |
| Data scope | Có PII/secrets/cross-tenant data? |
| Exploit path | Có input có thể biến thành executable grammar không? |
| Evidence | Taint trace, code line, test reproduction hay đoán? |
| Mitigation | Sandbox, CSP, WAF, egress controls—mức bảo vệ thực? |
| Business impact | Confidentiality, integrity, availability? |

**Risk scoring không nên chỉ sao chép vendor severity**. Ví dụ reflected text đã được HTML escape không nên được ưu tiên như command source từ unauthenticated request.

## 48. Giới hạn của IAST đối với logic nghiệp vụ và quyền

IAST có thể quan sát nhiều sink nhưng vẫn bỏ sót:

- IDOR/tenant-scoped authorization logic.
- Insecure approval flow.
- Business workflow manipulation.
- Weak password reset/account recovery.
- Role escalation qua logic.
- Data leakage do chọn sai SQL query **không phải injection**.
- Incorrect rate limiting hoặc replay behavior.
- LLM tool consent/purpose confusion.
- Authorization trong stored/async requests.

Đây là lý do IAST phải kết hợp **unit/integration security tests, object-level AuthZ checks và manual threat modeling**. Không phủ định giá trị IAST: nó cung cấp những chứng cứ runtime đáng chú ý cho interpreter-boundary risks, nhưng không thay mọi lớp kiểm thử khác.

## 49. Một mô hình taint nhỏ để hiểu khái niệm (không phải IAST agent)

Trước khi dùng sản phẩm thực, hãy hiểu một value có thể mang **nhãn nguồn** qua các hàm.

Ví dụ Python tự viết **chỉ dùng trong bài học**:

```python
from dataclasses import dataclass
from typing import FrozenSet

@dataclass(frozen=True)
class Tracked:
    value: str
    sources: FrozenSet[str]

def from_request(value: str, field: str) -> Tracked:
    return Tracked(value=value, sources=frozenset({field}))

def concat(prefix: str, value: Tracked, suffix: str = "") -> Tracked:
    return Tracked(
        value=prefix + value.value + suffix,
        sources=value.sources,
    )

def inspect_sql_statement(statement: Tracked) -> dict:
    return {
        "sink": "SQL_STATEMENT_TEXT",
        "tainted": bool(statement.sources),
        "source_fields": sorted(statement.sources),
    }

request_name = from_request("alice", "query.name")
statement = concat("SELECT * FROM users WHERE name='", request_name, "'")
assert inspect_sql_statement(statement) == {
    "sink": "SQL_STATEMENT_TEXT",
    "tainted": True,
    "source_fields": ["query.name"],
}
```

**Quan trọng:** Đây chỉ là một mô phỏng minh họa. Nó không instrument Python/SQL runtime, không tự phát hiện sanitizers, không theo taint qua all built-ins, và không phân biệt SQL source với bound parameter nếu không được lập mô hình. Không dùng nó làm security scanner.

Mô phỏng cho thấy data-flow reasoning có hai phần: **giá trị** và **nguồn gốc có thẩm quyền**. IAST agent thực phải giải quyết việc truyền nhãn qua rất nhiều API, threads, libraries và sinks.

## 50. Tại sao không thể “chỉ kiểm có taint ở sink”?

Một API database an toàn vẫn nhận giá trị từ người dùng:

```python
def search_user(conn, name: str):
    return conn.execute(
        "SELECT id FROM users WHERE username = ?",
        (name,),
    )
```

Dữ liệu `name` vẫn tới DB driver. Bất biến thực là:

```text
SQL grammar is server-owned,
user-provided name is a bound value,
so user text cannot modify SQL parse structure.
```

Một taint oracle thô:

```text
if tainted_input_reaches_database: flag SQLi
```

sẽ báo sai. Cần phân biệt:

- Tainted value trong **query statement source**.
- Tainted value ở **bound parameter**.
- Dynamic identifier lấy từ **server allowlist**.
- Driver tự interpolation không an toàn dù API nhìn giống placeholder.
- Stored procedure hoặc raw function nội bộ lại nối SQL.

**IAST findings tốt phải kết hợp data flow và semantic model của sink API.**

## 51. Pytest: bắt regression SQL binding bằng test double

Đây là một test deterministic không cần IAST vendor hay database thật, dùng để **bổ trợ** finding IAST.

```python
class RecordingDatabase:
    def __init__(self):
        self.calls = []

    def execute(self, sql, params):
        self.calls.append((sql, params))
        return []

def safe_search(db, raw_name):
    sql = "SELECT id FROM users WHERE username = ?"
    return db.execute(sql, (raw_name,))

def test_raw_name_cannot_change_query_shape():
    db = RecordingDatabase()
    value = "a'b & <tag>"

    safe_search(db, value)

    assert len(db.calls) == 1
    query, parameters = db.calls[0]
    assert query == (
        "SELECT id FROM users WHERE username = ?"
    )
    assert parameters == (value,)
```

Test này chứng minh code **truyền query template cố định và bound arguments** theo interface `execute(sql, params)`. Để xác minh driver thực thi prepared query đúng, cần một integration test dùng driver/DB phiên bản sẽ triển khai. Với PostgreSQL, placeholder và method khác, không copy `?` một cách máy móc.

Một finding IAST ở `db.execute` cần đọc **parameter propagation** trước khi báo SQL injection.

## 52. Node/Express + Supertest: đường HTTP thực cho dữ liệu tìm kiếm

Ví dụ Express tạo route và truyền input vào repository:

```javascript
import express from "express";

export function buildApp(repository) {
  const app = express();

  app.get("/api/search", async (req, res, next) => {
    try {
      const raw = req.query.q;
      if (typeof raw !== "string" || raw.length > 80) {
        return res.status(422).json({
          code: "INVALID_QUERY"
        });
      }

      const rows = await repository.findByName(raw);
      return res.json({ rows });
    } catch (error) {
      return next(error);
    }
  });

  app.use((error, _req, res, _next) => {
    // Public error không chứa stack/error message.
    res.status(500).json({ code: "INTERNAL_ERROR" });
  });

  return app;
}
```

Repository thật dùng parameterized query và tenant/permission filters phù hợp. Test harness có thể tạo mock:

```javascript
import request from "supertest";
import { describe, expect, it } from "vitest";
import { buildApp } from "./app.js";

describe("search data flow", () => {
  it("chuyển đúng input data tới repository", async () => {
    const received = [];
    const app = buildApp({
      findByName: async value => {
        received.push(value);
        return [];
      }
    });

    const input = "a'b & <tag>";
    const response = await request(app)
      .get("/api/search")
      .query({ q: input });

    expect(response.status).toBe(200);
    expect(received).toEqual([input]);
    expect(response.body).toEqual({ rows: [] });
  });

  it("từ chối input vượt size cap", async () => {
    const app = buildApp({
      findByName: async () => {
        throw new Error("Unexpected DB call");
      }
    });

    const response = await request(app)
      .get("/api/search")
      .query({ q: "x".repeat(81) });

    expect(response.status).toBe(422);
  });
});
```

**IAST setup thực:** Test runner phải gửi request tới **process chạy với instrumentation**, không chỉ tạo một app mock trong cùng test process nếu agent được gắn ở staging service khác. Test này minh họa **API contract/data propagation**; nó không chứng minh IAST agent đã attach hay SQL sink đã thực thi.

## 53. Java/Spring Boot: data flow từ request tới parameterized repository

Một controller minh họa:

```java
@RestController
@RequestMapping("/api/items")
class ItemController {
    private final ItemRepository repository;

    ItemController(ItemRepository repository) {
        this.repository = repository;
    }

    @GetMapping("/search")
    List<ItemSummary> search(@RequestParam String q) {
        if (q.length() > 80) {
            throw new ResponseStatusException(
                HttpStatus.UNPROCESSABLE_ENTITY,
                "INVALID_QUERY"
            );
        }
        return repository.searchByName(q);
    }
}
```

Repository dùng JDBC `PreparedStatement` với **fixed query**:

```java
List<ItemSummary> searchByName(String q) {
    return jdbcTemplate.query(
        "SELECT id, name FROM items WHERE name = ?",
        (rs, rowNum) -> new ItemSummary(
            rs.getLong("id"),
            rs.getString("name")
        ),
        q
    );
}
```

**Giới hạn ví dụ:** Các đoạn code giả định có imports, `ItemRepository`, `ItemSummary`, dependency injection và error response mapping trong ứng dụng. Cần thêm tenant-specific AuthZ nếu danh sách items không public. Không đưa raw `ResponseStatusException` message hoặc driver error ra HTML error page.

Khi chạy IAST trên JVM, quan sát repository/JDBC calls và xác minh hook có phân biệt bound arguments.

## 54. Django: ORM parameterization và raw escape hatches

Một Django view:

```python
from django.http import JsonResponse

def search_items(request):
    q = request.GET.get("q", "")
    if len(q) > 80:
        return JsonResponse(
            {"code": "INVALID_QUERY"},
            status=422,
        )

    rows = list(
        Item.objects.filter(name=q)
        .values("id", "name")[:20]
    )
    return JsonResponse({"rows": rows})
```

Ở đây model `Item`/imports cần được khai báo. Django ORM xây query với bind variables trong những API thông thường; nhưng IAST/QA vẫn cần xem:

- Có dùng `raw()`/`RawSQL`/custom expressions không?
- Có dynamic query composition từ JSON objects không?
- AuthZ/tenant scoping có đúng không?
- Error page/templates có autoescape không?
- Driver/framework/agent support có đủ để capture SQL sink?
- Querysets có được thực thi ở worker/background path khác test hay không?

**Không nên thêm `html.escape(q)` trước query** để “chống SQLi”; nó làm đổi dữ liệu và không phải SQL parameterization. Encode output khi xuất HTML theo đúng context.

## 55. Go: data flow qua `database/sql` và `QueryContext`

Một function:

```go
package data

import (
    "context"
    "database/sql"
)

func FindItem(
    ctx context.Context, db *sql.DB, name string,
) (*sql.Rows, error) {
    return db.QueryContext(
        ctx,
        "SELECT id, name FROM items WHERE name = ?",
        name,
    )
}
```

Điểm cần kiểm:

- Placeholder syntax tương thích driver.
- Database account least privilege.
- Row-level/tenant authorization riêng nếu cần.
- Timeouts/context cancellation.
- Dynamic column/table names chỉ lấy từ constants.
- Test runner thực thi path này trong instrumented process.
- IAST tooling có instrument `database/sql`/driver này không? Đừng mặc định mọi agent hỗ trợ Go.

**Không chuyển query thành `fmt.Sprintf("... %s ...", name)`** nếu `name` là raw user value.

## 56. JavaScript DOM: test đúng sink ở browser, không trông chờ server IAST

Với frontend:

```javascript
export function renderSearchTerm(root, raw) {
  root.textContent = raw;
}
```

Vitest/jsdom test:

```javascript
// @vitest-environment jsdom
import { describe, it, expect } from "vitest";
import { renderSearchTerm } from "./render.js";

describe("DOM sink safety", () => {
  it("markup-like input remains text", () => {
    const root = document.createElement("div");
    const input = '<em id="unexpected">example</em>';
    renderSearchTerm(root, input);

    expect(root.textContent).toBe(input);
    expect(root.querySelector("#unexpected")).toBeNull();
  });
});
```

**Đây là test cho client DOM semantics**, không là kết quả IAST server. Nếu có vendor IAST chỉ instrument backend, hãy đưa test DOM/browser vào bộ kiểm tra bổ sung và không đánh dấu frontend XSS “covered by IAST” khi không có instrumentation tương ứng.

## 57. Browser E2E test: reflected input từ route và DOM cuối

Playwright E2E concept:

```javascript
import { test, expect } from "@playwright/test";

test("search query is rendered as literal text", async ({ page }) => {
  const input = '<span id="unexpected">example</span>';

  await page.goto(
    "/search?q=" + encodeURIComponent(input)
  );

  const heading = page.locator(
    "[data-testid='search-heading']"
  );

  await expect(heading).toContainText(input);
  await expect(page.locator("#unexpected")).toHaveCount(0);
});
```

Test project phải có route/UI fixture đúng. Chạy với **backend instrumented** nếu muốn IAST thu HTTP traces; Playwright riêng chỉ kiểm browser outcome.

Cần thử:

- Server render và client hydration.
- Error response path.
- Query/hash/URL changes.
- Admin view chứa stored text.
- Trường attribute URL policy (không chỉ text).
- CSP/Trusted Types behavior nếu có.

**Không dùng một payload “không popup” để chứng minh mọi XSS contexts đều an toàn**.

## 58. Malformed/encoded input để kích hoạt sanitizer và parser branches

Corpus nên bao gồm:

- Plain ASCII baseline.
- Quotes, angle brackets, ampersands.
- Unicode NFC/NFD/emoji/combining sequences.
- Percent encoding, double-encoded separators.
- Malformed percent syntax.
- Valid/invalid UTF-8 bytes.
- JSON nested types, unknown fields.
- HTTP CR/LF trong safe test fixtures.
- SQL-like marker text trong string value.
- NoSQL operator-like objects bị schema reject.
- Filenames/path segments và ZIP entry names.
- Template delimiters như literal text.
- LDAP filter/DN grammar characters.
- Tool arguments bắt đầu bằng hyphen.
- Boundary lengths (max−1/max/max+1).
- Invalid content types và parser errors.

Mục đích không phải chạy payload phá hoại, mà **kích hoạt đường kiểm soát và xác minh sink semantics**.

IAST agent có thể thấy các giá trị này đi qua decoder/validator; nếu rule chỉ dựa vào một signature kiểu “dấu nháy trong SQL”, dễ gây cả false positives lẫn false negatives.

## 59. Negative test quan trọng ngang positive test

Một IAST rule cho SQLi cần:

### Positive fixture

```text
untrusted input → raw SQL source concat → SQL execution API
Expected: finding candidate
```

### Negative fixture

```text
untrusted input → prepared bound parameter → SQL execution API
Expected: no SQLi finding at that sink
```

Các negative cases khác:

- Enum sort → trusted constant column name.
- HTML text interpolation được framework escape đúng.
- Source value được validate thành integer bounds trước arithmetic use.
- Process argv constant flags, user data field được validate.
- URL destination do server chọn từ allowlist.
- Template source file constant, user text chỉ là data binding.

Nếu rule/agent vẫn báo lỗi ở negative fixtures, cần triage model hoặc cấu hình; **không bỏ suppression toàn bộ sink category** vì sẽ che findings thật.

## 60. Assertion “agent attached” và “sink observed”

Một pipeline IAST tốt có các **health assertions riêng**, chẳng hạn:

```text
Instrumentation status:
  app build matches expected artifact
  agent version is supported
  runtime hooks loaded
  collector reachable
  test IDs correlated

Coverage status:
  target route executed
  target sink observed
  known-positive fixture surfaced
  known-negative fixture handled correctly

Security status:
  no unresolved high-confidence policy-gating findings
  required authorization tests pass
```

Nếu agent không attach hoặc collector down, không nên xuất report `0 vulnerabilities` rồi auto-pass.

### Phân biệt lỗi hạ tầng với lỗ hổng

- **Agent unhealthy:** Coverage invalid/scan incomplete.
- **Test failed before exercising endpoint:** Flow not covered.
- **Finding produced:** Cần triage severity/evidence.
- **Finding absent with healthy coverage:** Chỉ là negative observation với phạm vi đã test.
- **Rule unsupported:** Không kết luận loại lỗ hổng đó đã được kiểm.

**Một release gate tốt phải có trạng thái `INCOMPLETE`**, không ép mọi failure thành `PASS` hoặc `VULNERABLE`.

## 61. Một cấu trúc CI/CD không gắn tên sản phẩm

Ví dụ một pipeline conceptual:

```yaml
stages:
  - build
  - test
  - security_observation
  - triage_gate
  - deploy

tasks:
  build:
    command: "Build application artifact and record digest"
  instrumented_staging:
    command: "Deploy same digest with approved IAST instrumentation"
  traffic:
    command: "Run API integration and browser test suite"
  observe:
    command: "Collect IAST health, coverage and findings"
  validate:
    command: "Check known positive/negative fixtures and coverage"
  gate:
    command: "Block unresolved policy-gating findings OR incomplete scan"
  cleanup:
    command: "Remove test data and stop instrumentation resources"
```

**Đây là YAML mô tả quy trình, không phải syntax của GitHub Actions/GitLab CI/Jenkins hay vendor IAST**. Khi triển khai thật, ánh xạ sang runner/CD platform đang dùng; không chạy các string `command` như shell commands.

Quan trọng hơn format:

- Phải biết **app build nào** được test.
- Test environment có IAST agent thật.
- Có thể kiểm health và coverage.
- Findings được triage/fingerprint/owner.
- Release decision tách scanner failure với vulnerability.
- Cleanup và data protection diễn ra dù tests fail.

## 62. Một ma trận test gate theo trạng thái

| IAST health | Required coverage | Finding risk | Gate |
| --- | --- | --- | --- |
| Healthy | Đủ | Không có finding mới phải chặn | PASS |
| Healthy | Đủ | Có finding xác minh thuộc policy block | BLOCK |
| Healthy | Thiếu | Không có finding | INCOMPLETE |
| Unhealthy | Bất kỳ | Bất kỳ | INCOMPLETE |
| Healthy | Đủ | Finding chưa triage | REVIEW theo policy |
| Healthy | Đủ | False positive đã có rationale còn hợp lệ | PASS_WITH_EXCEPTION nếu policy cho phép |
| Healthy | Đủ | Known finding accepted risk có hạn | PASS_WITH_EXCEPTION nếu policy cho phép |

Các trạng thái minh họa, không phải API response của công cụ cụ thể. Với **policy-gating severity**, tổ chức nên có review/owner và thời hạn accepted risk; không tự auto-dismiss vì scanner bận hoặc thiếu coverage.

## 63. Progressive rollout: PR → nightly → pre-release

Một cách cân bằng tốc độ và coverage:

| Lịch chạy | Bộ test | Mục tiêu |
| --- | --- | --- |
| Mỗi PR | Unit/integration + nhỏ số flows trọng yếu | Regression nhanh |
| Nightly | API/browser suite rộng hơn, encoded inputs | Phủ nhiều branches |
| Trước release | Staging instrumented với app/proxy config gần thật | Đánh giá đúng build và flows |
| Sau driver/framework upgrade | Known positive/negative and compatibility fixtures | Phát hiện lost hooks |
| Sau incident | Minimized reproducer + targeted suite | Ngăn lại root cause |

Không nên chỉ đợi pentest cuối kỳ. Một finding có thể được phát hiện sớm khi nó vừa đi vào codebase; mapping route/sink→owner giúp fix nhanh hơn.

**IAST làm tốt khi tham gia một hệ thống kiểm thử chủ động, không phải chạy tự phát không có người triage.**

## 64. Finding lifecycle và ownership

Một finding đi qua:

```mermaid
stateDiagram-v2
  [*] --> Observed
  Observed --> NeedsTriage
  NeedsTriage --> Confirmed
  NeedsTriage --> FalsePositive
  NeedsTriage --> NeedsMoreCoverage
  Confirmed --> Assigned
  Assigned --> Fixed
  Fixed --> ReTest
  ReTest --> Closed: Evidence pass
  ReTest --> Reopened: Flow still unsafe
  FalsePositive --> [*]
  NeedsMoreCoverage --> Observed: Test improved
  Closed --> [*]
```

Mọi trạng thái cần evidence:

- **Observed:** Tool tạo trace.
- **Confirmed:** Reviewer xác minh reachable source→unsafe sink.
- **Fixed:** Code change đã implement.
- **ReTest:** Same path được chạy với agent khỏe.
- **Closed:** Regression và controls pass.
- **FalsePositive:** Lý do cụ thể, code/version context.
- **NeedsMoreCoverage:** Chưa đủ data để kết luận.
- **Accepted risk:** Có owner, scope, hạn và business approval nếu chính sách cho phép.

**Đừng đóng finding chỉ vì nó không xuất hiện trong lần scan kế tiếp** nếu test path chưa chạy.

## 65. Case study 1: IAST nhìn thấy SQLi ở nhánh sort chưa được test

### Bối cảnh

Một API tìm kiếm mặc định dùng query builder an toàn, nhưng lựa chọn `sort=custom` đi vào raw SQL builder.

```text
GET /api/search?sort=recent
  → enum maps to constant column
  → safe

GET /api/search?sort=custom&expr=<value>
  → raw expr concatenated to ORDER BY source
  → SQL driver
```

Nếu integration tests chỉ gửi `sort=recent`, IAST không quan sát nhánh thứ hai.

### Quy trình điều tra

1. Tìm route và test case kích hoạt `sort=custom`.
2. Xác minh principal có thể gọi nhánh đó không.
3. Ghi source `expr`, propagation và sink query builder.
4. Kiểm raw input có vào SQL **source text** không.
5. Không dùng payload phá hoại hoặc DB production; sử dụng marker/fixture giả.
6. Sửa bằng map supported sort keys sang trusted columns/expressions.
7. Đặt fixed template query và bind các **values** riêng.
8. Chạy lại IAST trên **cả hai nhánh**.
9. Thêm negative fixtures cho allowed enum và positive fixtures cho raw source.
10. Kiểm query authorization/tenant scope vẫn đúng.

**Kết luận:** Một trace IAST có thể rất hữu ích, nhưng chỉ khi test traffic chạm đúng code path và reviewer phân biệt SQL statement source với bound values.

## 66. Case study 2: ORM có raw API và false confidence

### Bối cảnh

Một nhóm chuyển sang ORM và cho rằng mọi truy vấn đã parameterized. Nhưng một báo cáo hỗ trợ dynamic filters dùng raw fragment API:

```text
request.filters
  → filterBuilder(...)
  → rawWhere(userPart)
  → ORM execution
```

### Điều cần xác minh

- Raw function nhận query structure hay data?
- User có chọn operator/column/table names không?
- Có strict allowlist cho fields/operators?
- Các values có được bind không?
- Agent có instrument ORM layer **và** DB driver không?
- Row-level tenant authorization có được áp độc lập không?
- Có test fixture cho nested filter objects không?

### Sửa

Chỉ cho phép known filter schema, map operators sang trusted constants, bind values, giới hạn array/depth và không truyền raw query string. Với reporting engine cho phép users tự viết query, cần **môi trường/quyền chạy riêng**, không coi đó là API tìm kiếm bình thường.

**Kết luận:** Framework/ORM abstractions giảm rủi ro, nhưng raw escape hatches vẫn là nơi IAST và code review cần ưu tiên.

## 67. Case study 3: NoSQL query object bị user kiểm soát

### Bối cảnh

Một search endpoint nhận JSON `filter`, sau đó truyền nguyên object vào Mongo/NoSQL query API.

### Data flow

```text
HTTP POST /api/accounts/search
  → JSON parser returns object
  → request.body.filter
  → collection.find(filter)
```

Nếu chỉ theo dõi string taint, agent có thể bỏ lọt **operator keys và cấu trúc object**.

### Test và fix

- Dùng fixtures với nested objects/unknown fields, không dùng dữ liệu thật.
- Schema chỉ cho phép đúng fields, types và operators cần thiết.
- Xây query object do code sở hữu từ parsed fields.
- Không nhận request body làm raw query.
- Enforce tenant/ownership scope trong query.
- Hạn chế depth, array count, query cost/timeout.
- So IAST report với static review để xem structured taint có được support không.
- Thêm tests để raw unexpected keys không tới query engine.

**Kết luận:** Dòng dữ liệu nguy hiểm có thể là **object structure**, không chỉ chuỗi chứa ký tự giống câu lệnh.

## 68. Case study 4: Reflected XSS được nhìn thấy nhưng browser behavior chưa được xác minh

### Bối cảnh

IAST server-side đánh dấu một query value được nối vào `res.send` với `text/html`. Nó báo source→HTML sink.

### Triage cần phân biệt

- Response HTML có quote/escape đúng không?
- Input đi vào HTML **text**, attribute, script, style hay URL context?
- Template engine có autoescape/hardening không?
- `Content-Type` có đúng HTML hay JSON?
- Browser có tạo DOM nodes ngoài ý định khi nhận test value không?
- CSP/Trusted Types có enforce và giảm exploit path không?
- Input có thể được người khác/victim nhìn thấy không?
- Có client hydration đưa chuỗi qua `innerHTML` lần nữa không?

### Bổ sung bằng test

```javascript
import { test, expect } from "@playwright/test";

test("search input stays plain text", async ({ page }) => {
  const input = '<b id="unexpected">demo</b>';
  await page.goto("/search?q=" + encodeURIComponent(input));

  await expect(
    page.locator("[data-testid='search-term']")
  ).toContainText(input);
  await expect(page.locator("#unexpected")).toHaveCount(0);
});
```

**Kết luận:** Runtime source→sink trace là bằng chứng tốt, nhưng phải xác minh output context và browser DOM để kết luận reflected XSS có thực sự hiện diện.

## 69. Case study 5: Stored XSS không xuất hiện trong IAST trace

### Bối cảnh

Người dùng gửi một comment chứa text giống HTML; comment được lưu database. Một ngày sau admin mở dashboard có raw HTML renderer. Agent chỉ theo dõi HTTP request lúc ghi comment, không giữ taint qua DB.

### Phân tích

- `POST /comments`: source tainted, sink DB insert **có parameterization an toàn**.
- `GET /admin/comments`: DB query trả string, agent không nhận biết nguồn gốc chưa tin cậy.
- `innerHTML` ở client: có thể không nằm trong server instrumentation.

### Bổ sung kiểm tra

1. Test seed comment data với markup-like text.
2. Gọi admin UI bằng test account có quyền.
3. Verify DOM text không tạo elements ngoài ý định.
4. Kiểm `data-*`, template `safe`/`raw` hoặc component raw HTML escapes.
5. Kiểm tenant-level access khác nhau.
6. Triage DB values theo **provenance của field**, không theo taint label hiện tại.
7. Thêm stored-XSS/second-order regression trong E2E suite.

**Kết luận:** IAST không có finding có thể vì **mất taint khi qua storage boundary**. Đây không phải bằng chứng field an toàn.

## 70. Case study 6: Command injection candidate ở process runner

### Bối cảnh

Một file-processing service gọi tool convert document. Filename từ user được truyền tới wrapper.

```text
HTTP upload metadata
  → original filename
  → converter wrapper
  → external process
```

Một IAST rule báo “tainted value passed to command execution.”

### Triage

- Có dùng shell string hay argv array?
- Executable path do code kiểm soát không?
- User có thể chọn options bắt đầu bằng hyphen không?
- Output path có được tạo bởi server và sandbox không?
- Working directory, temp filesystem và symlink behavior?
- Timeout, CPU/memory/file size limits?
- Tool có privilege/network access gì?
- Còn đường lỗi stderr chứa filename tới HTML/log viewer không?

### Fix strategy

Đổi interface sang `convert_document(file_id, preset_enum)`, dùng server-generated storage key, fixed executable/argv, option allowlist và process sandbox. Không coi `shell=False` là giải pháp duy nhất nếu downstream executable có argument injection hoặc xử lý path nguy hiểm.

**Kết luận:** Cần biết ý nghĩa của arguments, không chỉ có tainted string trong API call.

## 71. Case study 7: SSRF candidate đi tới HTTP client

### Bối cảnh

Một ứng dụng tạo preview từ URL mà user nhập. Agent thấy `request.body.url` truyền tới HTTP client.

### Điều tra

- URL parse/canonicalize ở đâu?
- Scheme/host/port allowlist có áp không?
- DNS resolution và IP destination checks có xảy ra tại connect time không?
- Redirects có được kiểm lại không?
- Network egress policy chặn private/internal destinations?
- HTTP client có tự thêm credentials hoặc privileged headers?
- Có hạn chế response size, redirects, timeout, proxy behavior?
- Có auth/authorization để user được dùng chức năng preview?

### Kết luận

IAST **data flow tới HTTP client** là tín hiệu review phù hợp, nhưng SSRF exploitability cần evidence network/destination policy. Một domain allowlist đúng kết hợp egress control có thể làm route an toàn; một regex URL đơn giản chưa đủ.

## 72. Case study 8: False positive vì mapping constant

### Bối cảnh

IAST thấy raw request `sort` được dùng để quyết định column trong query string và đánh dấu dynamic SQL.

Code:

```javascript
const column = new Map([
  ["date", "created_at"],
  ["score", "relevance"]
]).get(String(req.query.sort ?? "")) ?? "created_at";

const sql = "SELECT id FROM reports ORDER BY " + column;
```

### Review

- Tập output của `column` chỉ gồm trusted constants.
- User không tự chọn arbitrary SQL expression.
- Không có đường khác mutate Map sau đó.
- Query values ở các filters còn cần binding.
- Test `sort` unknown/special values nên chọn fallback an toàn.
- Taint engine có thể gắn nhãn kết quả mapping do phụ thuộc control flow.

**Kết luận:** Có data dependency không đồng nghĩa string source chứa dữ liệu của attacker. Ghi rationale false positive cụ thể và giữ regression/allowlist logic, không xóa toàn bộ rule SQLi.

## 73. Case study 9: IAST collector mất kết nối nhưng dashboard “không có finding”

### Bối cảnh

Nightly suite chạy xanh, IAST dashboard không có cảnh báo. Sau đó phát hiện agent đã không gửi trace vì collector network policy thay đổi.

### Root cause

- Pipeline chỉ kiểm test exit code.
- Không có agent health assertion.
- Không xác minh known-positive fixture/rule coverage.
- Zero finding bị diễn giải như zero vulnerability.
- Alert collector failure không đi tới security owner.

### Fix

1. CI phải kiểm agent initialized và collector reachable.
2. Kiểm trace count/coverage với known-safe synthetic test cases.
3. Khi không nhận expected instrumentation evidence, trả `INCOMPLETE`.
4. Không auto-unblock release trong trạng thái không quan sát được.
5. Alert owner của security scanning infrastructure.
6. Version/pin agent, config và trusted network endpoints.
7. Chạy lại test sau khi agent phục hồi.
8. Không báo cáo `0 findings` như một đánh giá bảo mật hoàn chỉnh.

**Kết luận:** Health và coverage là tiền đề để diễn giải kết quả IAST.

## 74. Case study 10: Data-flow evidence làm lộ thông tin nhạy cảm

### Bối cảnh

Để điều tra SQLi, một team bật capture đầy đủ SQL bind parameters. Traces gửi tới một dashboard rộng quyền, bao gồm email và token giả trong fixtures, có nguy cơ tương tự với real users nếu áp production.

### Root cause

- Raw evidence capture không có data classification.
- Collector access/retention không tương ứng nhạy cảm.
- Trace metadata và payload bị trộn.
- APM/IAST agents ghi trùng dữ liệu.

### Fix

- Tối thiểu hóa raw values và chỉ giữ source field names, types, lengths, callsite IDs.
- Dùng synthetic canary fixtures.
- Tách restricted forensic sampling, TTL và approval.
- Redaction/filtering trước export.
- RBAC/tenant isolation, encryption và access audit.
- Không gửi real tokens/PII vào CI artifacts.
- Test xem dữ liệu raw có lọt vào alert/ticket/CSV/LLM summarizer không.

**Kết luận:** IAST được thiết kế để tăng an toàn, nhưng **telemetry của chính nó là tài sản cần bảo vệ**.

## 75. Mẫu báo cáo finding IAST có thể hành động

```text
Finding ID: IAST-SQL-014
Module: product-search
Build: build-204
Test case: search_sort_custom
Route: GET /api/search

Source:
  HTTP query field "expr" (untrusted, bounded test fixture)

Propagation:
  request parser -> controller -> repository helper

Sink:
  SQL statement builder at ProductSearchRepository
  user-derived text contributed to query source

Observed guard:
  No trusted-column allowlist on the custom sort branch
  Query values elsewhere are bound normally

Impact hypothesis:
  SQL statement structure may be controlled by caller
  (requires controlled reproduction and privilege analysis)

Reproducer:
  Isolated staging request + IAST trace + SQL source observation

Recommended fix:
  Remove raw custom sort expression
  Map allowlisted options to developer-owned constants
  Bind all query values

Regression:
  Test default sort, custom sort deny, unknown enum fallback
  Run with healthy agent and assert sink observed

Owner:
  Search backend team
State:
  Confirmed / needs implementation
```

Mẫu này là **case giả định**, không phải kết quả kiểm thử một hệ thống thật.

**Phải phân biệt điều đã quan sát với điều dự đoán:** “Query text có user-derived fragment” có thể là bằng chứng, còn “attacker đã đọc được toàn bộ database” chỉ nói nếu có bằng chứng thực.

## 76. Quy trình thực hành IAST data-flow từ đầu đến cuối

Một quy trình có thể kiểm toán:

### Bước 1 — Xác định mục tiêu bảo mật

- Ứng dụng nào, version/build nào?
- Route/API nào có rủi ro injection lớn?
- Sinks nào: SQL/NoSQL, shell, template, HTML, LDAP/XPath, URL?
- Có workers/queues, browser DOM hoặc RAG/tool flows ngoài instrumentation không?
- Các dữ liệu và quyền nào phải được bảo vệ?

### Bước 2 — Thiết kế lab an toàn

- Chọn staging/isolated test environment có approval.
- Synthetic accounts/tenant separation.
- Test database, fake external endpoints và mock process side effects.
- Không ghi secret thật vào fixtures.
- Resource/time/network limits, cleanup và access control.
- Pin app build, runtime, agent, driver versions.

### Bước 3 — Instrument và xác minh health

- Cài/attach agent bằng cơ chế được hỗ trợ.
- Xác nhận startup hooks, collector connectivity và permissions.
- Xác nhận expected source/sink rule coverage.
- Chạy **known-positive** và **known-negative** synthetic fixtures.
- Ghi process IDs/build/agent version.
- Nếu health fail: **không diễn giải zero findings là PASS**.

### Bước 4 — Chạy test traffic có mục tiêu

- API positive và rejection paths.
- Query/route/body/header/upload inputs.
- Different roles/tenants.
- Dynamic SQL/NoSQL filters, template rendering, file/URL processing.
- Browser/DOM flows và async jobs nếu nằm trong scope.
- Input data bounded và không gây DoS.

### Bước 5 — Thu trace và đối chiếu

- Nối test ID/request ID với finding.
- Xác định source, transforms, sink và controls.
- Xem taint có vượt DB/queue/HTTP boundaries không.
- Kiểm sink grammar thực, không chỉ method name.
- Ghi các paths chưa chạy hoặc không instrument.

### Bước 6 — Triage và sửa

- Kiểm reachability/attacker control.
- Phân biệt value binding với raw statement source.
- Xem encoder/sanitizer theo context.
- Xác minh AuthZ và resource/data scope.
- Sửa bằng safe APIs, allowlists, output encoding, scoped tools.
- Dùng test fixture và proof ngoài production.

### Bước 7 — Regression và release decision

- Chạy lại cùng path và cùng test role.
- IAST agent healthy, sink observed và flow được khắc phục.
- Unit/integration/browser tests pass.
- Scanner failures được đánh dấu incomplete, không auto-pass.
- Findings còn lại có owner, severity, SLA và risk exception hợp lệ.
- Dọn test accounts/data và stop instrumentation tài nguyên.

**Thành công không phải “IAST scanner chạy xanh”**, mà là **rủi ro xác định được, hành động khắc phục được, tests tái hiện được và coverage được nói đúng phạm vi**.

## 77. Một bộ tiêu chí đánh giá chất lượng IAST data flow

| Tiêu chí | Câu hỏi xác minh |
| --- | --- |
| Runtime coverage | Đúng process, build và endpoints được instrument không? |
| Source modeling | Query/body/headers/cookies/file/DB objects có được theo dõi? |
| Propagation | Assignment/concat/encoding/async/storage có giữ taint? |
| Sink precision | Phân biệt SQL text/bound value, shell/argv, HTML/DOM? |
| Sanitizer modeling | Hiểu đúng encoder theo context và allowlists? |
| Triage fidelity | Có stack/source location và test correlation? |
| False-positive handling | Có reason/suppression scope cụ thể? |
| False-negative visibility | Unsupported APIs và untested paths có được nêu? |
| Framework support | Supported versions/ORM/driver/plugin được xác nhận? |
| Performance | Overhead trong SLO đã đo với traffic tương đương? |
| Privacy | Telemetry không chứa secret/PII ngoài policy? |
| CI integration | Có gate riêng cho HEALTH/INCOMPLETE/FINDINGS? |
| Ownership | Findings tới đúng nhóm code với SLA/triage? |
| Remediation | Regression chạy cùng source→sink path? |
| Operational safety | Rollout/rollback, quota và cleanup rõ? |

### Không đồng nhất các con số

- **0 findings** không chứng minh mọi sinks an toàn.
- **100% tested routes** không chứng minh mọi branches/sensitive data flows đã chạy.
- **Agent attached** không chứng minh mọi drivers/hooks hoạt động.
- **False positive thấp** không chứng minh false negatives thấp.
- **Một data-flow graph đẹp** không tự chứng minh exploitability.
- **Unauthenticated test pass** không bảo đảm authenticated/admin paths.
- **IAST thấy SQLi** không đồng nghĩa người dùng đã truy cập được data ngoài quyền.

Đặt metrics cạnh **phạm vi, thời điểm, agent version và test evidence**.

## 78. Những hiểu lầm phổ biến về IAST

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “IAST quét hết code mà không cần test.” | Cần thực thi paths để quan sát runtime |
| “IAST là DAST scanner có thêm tên code.” | IAST dựa trên instrumentation/data flow ở app runtime |
| “Có distributed tracing nghĩa có taint tracking.” | Trace spans không tự mang source/sink semantics |
| “Agent thấy taint ở SQL nghĩa SQLi.” | Phải phân biệt raw SQL source và bound values |
| “Prepared queries làm taint biến mất.” | Giá trị untrusted vẫn tới DB nhưng nằm trong parameter context |
| “ORM luôn safe.” | Raw SQL/fragments và query structure vẫn cần review |
| “Một regex input validation luôn là sanitizer.” | Phụ thuộc grammar, normalization và sink |
| “HTML escaping bảo vệ shell, SQL, URL.” | Mỗi interpreter/context có API bảo vệ riêng |
| “`shell=False` bảo vệ mọi process calls.” | Còn argument injection/options/paths/privileges |
| “DB data tự trusted.” | Stored/second-order taint vẫn tồn tại |
| “Server IAST thấy hết DOM XSS.” | Browser-only sources/sinks có thể nằm ngoài scope |
| “IAST bắt mọi SSRF.” | Network/DNS/redirect policy không luôn quan sát được |
| “IAST bắt prompt injection tự nhiên.” | Model authority confusion cần evaluation và tool policy riêng |
| “Một runtime agent có thể quan sát worker khác.” | Service/process boundary có thể làm mất taint |
| “Không có finding nghĩa không có lỗ hổng.” | Có thể thiếu coverage/hooks/rules |
| “False positive = không cần test.” | Cần documented guard/reproducer để classify |
| “Sửa một regex là đủ.” | Sửa bằng safe API/validation theo context |
| “Disable instrumentation mà report vẫn xanh là OK.” | Scanner unhealthy phải là INCOMPLETE |
| “IAST có thể chạy production mọi lúc.” | Cần privacy/performance/approval và vendor scope |
| “Log raw request giúp trace tốt hơn nên luôn chấp nhận.” | Có thể gây lộ secrets, PII và tạo new sinks |
| “Scanner severity là độ nghiêm trọng cuối cùng.” | Phải đánh giá reachability, AuthZ, impact |
| “Số lượng findings càng nhiều càng tốt.” | Precision, coverage và remediation quan trọng |
| “Build được scan khác build release cũng được.” | Cần build/config parity và traceability |
| “Chỉ test happy path là đủ.” | Error, async, admin, nested/encoded flows cũng cần |
| “Finding biến mất nghĩa đã fix.” | Phải xác minh same path/sink vẫn được chạy |
| “Chỉ cần CI xanh là security hoàn tất.” | IAST là một lớp trong DevSecOps |

## 79. Checklist IAST data-flow khi triển khai

### Scope và kiến trúc

- [ ] Đã xác định ứng dụng, environment, build digest và runtime versions?
- [ ] Đã liệt kê các endpoints/workflows có rủi ro injection?
- [ ] Đã lập source inventory: HTTP, browser, file, DB, queue, external API, AI tool?
- [ ] Đã lập sink inventory: SQL/NoSQL, shell/argv, LDAP/XPath, template, HTML/DOM, URL, log?
- [ ] Đã phân biệt ranh giới trust/authorization với data-flow?
- [ ] Đã ghi rõ services, workers, browser paths nằm ngoài instrumentation?
- [ ] Đã phân loại sensitive data và tool privileges theo tenant/user?
- [ ] Có owner của từng API/module/sink để triage?

### Instrumentation và coverage

- [ ] IAST agent/SDK tương thích framework/runtime/driver versions thật?
- [ ] Agent hooks được load và collector nhận telemetry?
- [ ] Security tests thực sự chạy trên **instrumented process**?
- [ ] Có known-positive fixtures cho những sinks quan trọng?
- [ ] Có known-negative fixtures (prepared bind, constant allowlist, text render)?
- [ ] Route/branch/error paths và async jobs có coverage cần thiết?
- [ ] Browser-only DOM XSS có test bổ sung nếu server agent không nhìn thấy?
- [ ] Storage/cache/queue/service boundaries có được ghi là limitations?
- [ ] Có trace/test IDs, source field, sink callsite, agent/build version?
- [ ] Unsupported libraries/sinks không bị đánh dấu “covered”?
- [ ] Không có finding khi agent unhealthy không được coi PASS?
- [ ] Build và proxy/security configs giống deployment mục tiêu ở mức thích hợp?

### Injection semantics

- [ ] SQL findings phân biệt bound parameters với raw statement source?
- [ ] Dynamic SQL columns/tables/sort fields có map trusted constants?
- [ ] NoSQL objects/operators có strict schema, unknown fields được chặn?
- [ ] Shell/OS process dùng fixed executable/argv và option/path allowlist?
- [ ] LDAP filter vs DN escaping được phân biệt theo đúng grammar?
- [ ] XPath/XQuery expression không ghép raw user input thành source?
- [ ] Template source và template data có ranh giới rõ?
- [ ] HTML text/attribute/script/style/URL contexts có encoder và safe API phù hợp?
- [ ] Stored/second-order paths qua DB có tests riêng?
- [ ] Filesystem path containment/AuthZ/symlink risks được đánh giá?
- [ ] SSRF có scheme/host/redirect/DNS/IP/egress policy thực?
- [ ] Headers/CRLF/log viewer/CSV export có downstream sink tests?
- [ ] LLM/tool outputs không được coi là authorized instructions?
- [ ] AuthN/AuthZ/object-level checks vẫn độc lập với IAST findings?

### Privacy, performance và vận hành

- [ ] Có consent/approval và scope cho instrumented staging/production?
- [ ] Không dùng credentials/dữ liệu khách hàng thật trong test fixtures?
- [ ] Raw request/bind parameters/stack/source snippets được redaction theo policy?
- [ ] Collector dùng TLS/encryption, RBAC, tenant isolation, retention?
- [ ] Có access audit và data deletion/cleanup cho telemetry?
- [ ] Agent/collector network egress chỉ tới destinations được phép?
- [ ] App/agent version được pin; startup/memory/CPU/SLO đo baseline/delta?
- [ ] Agent failure không gây vòng restart/availability incident?
- [ ] Có timeout/resource budgets cho requests/fuzzing/tests?
- [ ] Metrics/log labels không lấy raw input tạo high cardinality?
- [ ] Có rollback và process để tắt instrumentation an toàn khi cần?
- [ ] APM/proxy/log/error-reporting không nhân đôi dữ liệu nhạy cảm?

### Findings, CI và release

- [ ] Finding có source→transforms→sink và code/test correlation?
- [ ] Severity được review theo reachability, guard, privileges và impact?
- [ ] False positives có chứng cứ và suppression scope hẹp?
- [ ] Không whitelist cả rule/module để dashboard “xanh”?
- [ ] Finding fingerprint dựa trên callsite/rule chứ không raw payload?
- [ ] Có phân biệt observed, confirmed, fixed, retested, accepted risk?
- [ ] Gate có PASS/BLOCK/INCOMPLETE/REVIEW phù hợp?
- [ ] Scanner unhealthy hoặc coverage thiếu **không auto-pass**?
- [ ] Fix dùng safe API/allowlist/output encoding, không chỉ che message?
- [ ] Regression test lại cùng source→sink path với agent khỏe?
- [ ] User/tenant/auth scenarios và error paths có negative tests?
- [ ] Các findings chưa fix có owner/SLA/risk decision?
- [ ] CI cleanup luôn chạy để xóa test fixtures và temporary artifacts?
- [ ] Khi nâng runtime/driver/agent, có compatibility regression suite?
- [ ] Không tự chạy thử payload phá hoại trên production ngoài phạm vi được phép?

## 80. Từ điển thuật ngữ

| Thuật ngữ | Ý nghĩa |
| --- | --- |
| **IAST** | Interactive Application Security Testing, kiểm thử bảo mật có runtime instrumentation |
| **Instrumentation** | Gắn hooks/sensors vào runtime/framework/API calls |
| **Runtime** | Ứng dụng và các thư viện khi đang thực thi |
| **Data flow** | Hành trình dữ liệu qua functions/transforms tới sink |
| **Source** | Nguồn dữ liệu có thể bị ảnh hưởng bởi attacker/caller |
| **Taint** | Nhãn/metadata cho biết dữ liệu chưa tin cậy |
| **Propagation** | Truyền taint qua phép xử lý dữ liệu |
| **Sanitizer** | Biến đổi dữ liệu để giảm rủi ro trong một context |
| **Encoder** | Biểu diễn dữ liệu phù hợp grammar của sink |
| **Validator** | Kiểm type/format/range/schema/semantic constraints |
| **Sink** | API/điểm dữ liệu được diễn giải trong ngữ cảnh nhạy cảm |
| **Trust boundary** | Ranh giới giữa dữ liệu/nguồn và quyền/diễn giải |
| **SAST** | Static Application Security Testing, kiểm mã/bytecode không cần chạy |
| **DAST** | Dynamic Application Security Testing, kiểm thử ứng dụng qua interface khi chạy |
| **RASP** | Runtime Application Self-Protection, bảo vệ ở runtime |
| **SQL parameter binding** | Tách SQL value khỏi statement grammar |
| **Prepared statement** | Query template được chuẩn bị để bind parameters |
| **Raw query** | API cho phép truyền query source, cần review nguồn |
| **Stored injection** | Dữ liệu lưu trước rồi bị interpreter sử dụng lại |
| **Second-order injection** | Injection diễn ra sau một hoặc nhiều bước xử lý/lưu trữ |
| **False positive** | Finding cảnh báo nguy cơ không tồn tại trong context thật |
| **False negative** | Lỗi có thật nhưng công cụ không phát hiện |
| **Coverage** | Phạm vi routes/branches/sensitive flows thực sự được kiểm |
| **Evidence** | Trace/test/code/callsite minh họa kết luận |
| **Finding fingerprint** | Khóa nhóm những cảnh báo cùng root cause |
| **Triage** | Đánh giá evidence, reachability, severity và owner |
| **Regression test** | Kiểm thử giữ cho lỗi không tái xuất hiện sau fix |
| **CI/CD** | Continuous Integration/Delivery/Deployment |
| **Least privilege** | Chỉ cấp quyền tối thiểu cần thiết |
| **AuthN** | Authentication: xác định chủ thể |
| **AuthZ** | Authorization: quyền action trên resource |
| **INCOMPLETE** | Kết quả kiểm thử chưa đủ dữ liệu/coverage để kết luận |
| **SLO** | Service Level Objective cho hiệu năng/độ tin cậy |

## 81. Ghi nhớ

**IAST data flow** là việc dùng quan sát trong **runtime được instrument** để xác định **dữ liệu chưa tin cậy đến từ đâu, được biến đổi thế nào, đi qua API nào và có được truyền vào sink trong ngữ cảnh an toàn hay không**.

Mười nguyên tắc quan trọng:

1. **IAST là interactive:** Cần ứng dụng chạy và tests kích hoạt đúng đường code.
2. **Theo dấu source→sink:** Không chỉ nhìn HTTP status hay stack trace đơn lẻ.
3. **Taint không đồng nghĩa lỗ hổng:** Bound SQL values và escaped HTML text vẫn có thể chứa dữ liệu chưa tin cậy nhưng an toàn tại sink.
4. **Sanitizer theo context:** SQL parameterization khác HTML encoding, LDAP escaping, URL policy và shell argument validation.
5. **Nhận diện blind spots:** Async services, DB persistence, browser DOM, native code và unsupported libraries có thể làm mất taint.
6. **Không đọc dashboard như chân lý:** Finding phải được triage; zero finding chỉ có ý nghĩa khi health/coverage đủ.
7. **Sửa ở gốc:** Loại raw interpreter source, dùng typed APIs, allowlists và AuthZ theo resource.
8. **Chạy IAST an toàn:** Staging có quyền, synthetic data, privacy controls, performance budget và cleanup.
9. **Tích hợp DevSecOps có trách nhiệm:** Correlate test→trace, fingerprint, owner, severity, CI gate và re-test cùng path.
10. **Bổ trợ bằng nhiều lớp:** SAST, DAST/browser tests, fuzzing, manual review, monitoring và model/tool policy tests.

**Bất biến quan trọng nhất:** **Nếu một giá trị chưa tin cậy đi vào SQL/NoSQL, OS process, LDAP/XPath, template, HTML/DOM, filesystem, URL hoặc tool executor, hệ thống phải chứng minh rằng giá trị vẫn chỉ là dữ liệu theo đúng API/ngữ cảnh và quyền đã kiểm. IAST giúp tìm bằng chứng runtime cho ranh giới này, nhưng sự an toàn phải được bảo đảm bằng code, policy và kiểm thử đầy đủ—không phải chỉ bằng việc cài một agent.**











