# Find eval API: tìm điểm đánh giá và thực thi động trong code review

## 1. “Find eval API” nghĩa là gì?

Trong code review bảo mật, **Find eval API** là hoạt động chủ động tìm mọi nơi một chương trình có thể **diễn giải dữ liệu thành cú pháp có khả năng điều khiển hoặc thực thi**: mã JavaScript/Python, biểu thức được đánh giá ở runtime, command shell, template source, query language, hoặc một công cụ nhận operation và arguments có ý nghĩa như lệnh.

Tên `eval` là ví dụ nổi tiếng nhưng **không phải tiêu chí duy nhất**. Một ứng dụng có thể không gọi hàm `eval()` nào vẫn bị injection nếu nối input vào `new Function(...)`, shell, template compiler hoặc dynamic query builder. Ngược lại, một lời gọi `eval` nhận một biểu thức literal do code kiểm soát có mức rủi ro khác với lời gọi nhận raw request body.

Ví dụ JavaScript:

~~~javascript
// NGUY HIỂM: chuỗi ngoài được diễn giải như JavaScript source.
const expression = request.body.expression;
const value = eval(expression);
~~~

Ví dụ nghiệp vụ thay thế:

~~~javascript
// Chỉ cho một tập phép toán có nghĩa trong sản phẩm.
const OPERATIONS = Object.freeze({
  add: (a, b) => a + b,
  subtract: (a, b) => a - b,
  multiply: (a, b) => a * b,
});

function calculate(input) {
  if (!input || typeof input !== "object" ||
      Array.isArray(input) ||
      !Object.hasOwn(OPERATIONS, input.operation)) {
    throw new Error("INVALID_OPERATION");
  }
  if (typeof input.a !== "number" ||
      typeof input.b !== "number" ||
      !Number.isFinite(input.a) ||
      !Number.isFinite(input.b)) {
    throw new Error("INVALID_NUMBER");
  }

  return OPERATIONS[input.operation](input.a, input.b);
}
~~~

Đây là **allowlist operation**, không phải một trình đánh giá ngôn ngữ lập trình. Nó không cho client viết expression hoặc chọn function/class/module tùy ý.

Bài **“Find eval API”** thuộc chương **“Code review”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Phạm vi module là injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi — SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection — cùng kỹ thuật tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với bài này, trọng tâm là **xác định sink thực thi/diễn giải và lần ngược đường dữ liệu tới nguồn**, để reviewer không bỏ sót eval ẩn sau wrapper hoặc thư viện.

### Mục tiêu học tập

1. Giải thích **source → transform → sink** trong taint/data-flow review.
2. Tìm literal eval APIs, eval-like APIs và các wrapper giấu khả năng thực thi.
3. Phân biệt **execution, expression evaluation, parsing và serialization**.
4. Lập inventory cho JavaScript/TypeScript, Python, Java, .NET, shell, template và các query DSL có khả năng thực thi.
5. Dùng tìm kiếm văn bản, AST/call graph, SAST/Semgrep/CodeQL và kiểm thử một cách có hệ thống.
6. Kiểm tra có data nguồn ngoài chạm tới sink hay không, thay vì chỉ grep tên hàm.
7. Phân biệt severity với exploitability, false positives, authorization, sandbox và quyền runtime.
8. Refactor thành typed operations, bounded expression grammar, parameterization, safe templates và command argv.
9. Kiểm tra injection từ dữ liệu lưu trữ, queue, webhooks, plugin config và LLM-generated tool calls.
10. Viết bằng chứng review có thể tái kiểm và negative tests rằng input bị reject **trước privileged side effects**.

## 2. Mô hình căn bản: source, transform, sink

~~~mermaid
flowchart TD
    A["HTTP / Queue / File / DB / Plugin / LLM"] --> B["Untrusted input"]
    B --> C["Decode / Transform / Compose / Store"]
    C --> D{"Có tạo cú pháp thực thi?"}
    D -->|Có| E["eval / Function / command / template / query"]
    D -->|Không| F["Typed value / literal data"]
    E --> G["Quyền của process / DB / browser"]
    G --> H["Files / network / secrets / data mutation"]
    I["Reviewer"] -. "Truy ngược data flow" .-> E
    I -. "Tìm trust boundary" .-> B
    I -. "Xác minh controls" .-> D
~~~

- **Source:** dữ liệu mà attacker hoặc actor ít quyền có thể điều khiển, trực tiếp hoặc gián tiếp.
- **Transform:** parse, decode, trim, concatenate, template interpolation, lấy từ database/cache, map vào object, giải mã base64, tạo AST.
- **Sink:** API biến đầu vào thành cú pháp hoặc quyết định thực thi: `eval`, `exec`, `Function`, `subprocess(..., shell=True)`, dynamic template compile, unsafe query/filter hoặc runtime loader.
- **Trust boundary:** nơi dữ liệu không còn được đối xử như data mà trở thành code/query/command hoặc vượt sang quyền tài nguyên cao hơn.
- **Control:** các lớp tách data khỏi syntax: typed schemas, allowlist, parameter binding, sandbox, output encoding, authorization và giới hạn resource.

### 2.1. Đánh giá data flow, không chỉ nhận diện từ khóa

Một lời gọi `eval(expression)` có thể nhận:

- Chuỗi literal được deploy cùng chương trình.
- Nội dung file cấu hình chỉ admin được phép chỉnh.
- Giá trị request query/body.
- Một field từ database do user từng lưu.
- Dữ liệu do một LLM hoặc plugin đề xuất.
- Giá trị lấy từ message queue nội bộ nhưng do nhiều producers phát.

Rủi ro khác nhau theo **khả năng điều khiển, quyền của runtime, mức hạn chế cú pháp, và thời điểm sử dụng**.

### 2.2. Không có một hàm “sanitize universal”

HTML encoding không tự ngăn JS eval; SQL escaping không an toàn cho shell; JSON serialization không làm string an toàn khi đặt trong `new Function`. Reviewer phải kiểm **ngôn ngữ đích**, cơ chế binding và chính sách nghiệp vụ.

## 3. Vì sao eval là một điểm đặc biệt nguy hiểm?

`eval` hoặc API tương đương có thể thực thi chuỗi như chương trình **trong môi trường có quyền của process** hoặc môi trường được cấp riêng. Nếu dữ liệu điều khiển được chương trình, input không còn là “giá trị” mà có thể:

1. Đọc/sửa state ngoài mục đích của endpoint.
2. Gọi APIs/file/network theo quyền runtime.
3. Bỏ qua kiểm tra field-level khi code tự tạo logic mới.
4. Gây CPU/memory exhaustion bằng vòng lặp/biểu thức tốn tài nguyên.
5. Tạo kết quả sai lặng lẽ mà không ném exception.
6. Vượt trust boundary khi stored value được thực thi ở tác vụ khác.

Tuy nhiên **mức độ cụ thể phải dựa trên runtime**. `eval` trong browser bị giới hạn bởi origin/CSP và quyền của context; `eval` trong server process có thể có quyền rộng hơn. Sandbox có thể giảm quyền nhưng cũng có giới hạn, không nên mặc định “có sandbox nên an toàn”.

### 3.1. Input validation không thay việc loại bỏ eval

Một regex cấm chuỗi `import`, `process` hoặc ký tự `;` không biến một ngôn ngữ lập trình hoàn chỉnh thành DSL an toàn. Thường cách tốt nhất là **không cần eval**; nếu business thật sự cho viết biểu thức, dùng **parser/AST với grammar hạn chế và evaluator chỉ hỗ trợ các phép toán được phép**.

### 3.2. Có thể tồn tại eval hợp pháp nhưng cần review

Một build tool nội bộ thực thi trusted source từ repository có threat model khác với public API nhận expression từ user. Vẫn cần xác định provenance, quyền CI secrets, plugin dependencies và khả năng attacker sửa nguồn/triggers. Reviewer không nên đưa mọi occurrence vào cùng severity.

## 4. Kết quả review mong muốn

Một review tốt không dừng ở câu “tìm thấy 12 chỗ eval”. Với mỗi candidate, ghi:

| Trường | Câu hỏi |
| --- | --- |
| Location | File, function, line, module, phiên bản |
| API/sink | Hàm nào thực sự diễn giải cú pháp? |
| Input expression | Argument/AST/command đến từ đâu? |
| Sources | Actor nào kiểm soát từng phần? |
| Data flow | Có decode/concat/call wrapper/DB/queue? |
| Grammar | JavaScript, Python, SQL, shell, template, EL...? |
| Controls | Fixed allowlist, binding, parser/sandbox, validation? |
| Authority | Quyền OS/DB/browser/service/tenant của sink? |
| Reachability | Endpoint/job/feature flag nào gọi tới? |
| Side effects | File/network/DB/secret/CPU/resource mutations? |
| Evidence | Code path, unit/integration test, cấu hình thực tế |
| Recommendation | Remove, replace, restrict, test, monitor |
| Confidence | Confirmed, likely, needs runtime verification |
| Owner/status | Ai sửa, vì sao risk được chấp nhận? |

**Không nên tự kết luận “RCE” chỉ vì có tên hàm `eval`.** Cần chứng minh hoặc có cơ sở rõ về **untrusted flow và quyền runtime**. Nếu chưa đủ bằng chứng, ghi mức độ chắc chắn và kiểm tiếp.

## 5. Quy trình rà soát theo hai hướng

Có hai cách tìm:

**Sink-first:** từ danh sách APIs nguy hiểm → tìm references/wrappers → truy ngược args đến sources. Nhanh để audit codebase lớn.

**Source-first:** từ các entrypoints nhận dữ liệu ngoài → theo data flow tới code execution/templating/SQL/OS. Bắt được wrappers và APIs không nằm trong keyword list.

~~~mermaid
flowchart LR
    S["Untrusted source"] --> P["Parse/normalize"]
    P --> W["Wrapper/service"]
    W --> X["Eval-like sink"]
    R["Search API names"] -.-> X
    R -. "Trace backwards" .-> W
    Q["Review entrypoints"] -.-> S
    Q -. "Trace forwards" .-> P
    X --> D["Triage + reproduce safely"]
    D --> F["Fix + test + owner"]
~~~

### 5.1. Kết hợp để giảm bỏ sót

- Tìm trực tiếp `eval`/`exec`/`Function` trong code.
- Tìm wrappers tên `evaluate`, `runScript`, `renderTemplate`, `executeExpression`.
- Tìm places chấp nhận field `expression`, `formula`, `script`, `filter`, `command`, `template`, `rule`, `plugin`.
- Xem đường xử lý khi input được lưu DB hoặc phát queue rồi mới sử dụng.
- Xem scripts/config/CI workflows, chứ không chỉ HTTP controllers.

### 5.2. Không dừng khi “không có eval()”

Có thể có API tương đương hoặc thư viện trực tiếp thực thi DSL/commands. Review phải bao quát **các ngôn ngữ và tầng chạy** mà ứng dụng thực sự có.

## 6. Bước 1 — Lập inventory entrypoints và boundary

Nguồn dữ liệu chưa tin cậy:

| Nguồn | Ví dụ | Đường có thể tới sink |
| --- | --- | --- |
| HTTP body/query | `expression`, `filter`, `sort` | Controller → evaluator |
| HTTP headers/cookies | Locale, template selector | Middleware → dynamic renderer |
| File upload | Script/CSV/XML/SVG | Import → compiler/renderer |
| Message queue | Job type, handler name | Worker → dispatcher |
| Webhook | Event payload | Integration → action runner |
| Database | User-stored formulas/rules | Scheduled task → eval |
| External API | Plugin config, JSON rules | Adapter → expression engine |
| Cache/search index | Serialized filter objects | Consumer → query |
| LLM output | Tool name/args, generated code | Agent → tool executor |
| Admin UI | Custom rule/automation | DB → privileged batch job |
| CLI/environment | Task arguments, env vars | Startup/script → shell |
| Build/deploy | CI variables, PR content | Build script → process |

### 6.1. Admin input vẫn cần phân quyền và giới hạn

Một `admin` của **tenant A** không nhất thiết được chạy code dưới quyền host phục vụ mọi tenants. Chức năng “cho người dùng viết JavaScript formula” là một tính năng **code execution platform** riêng với threat model, isolation và resource limits, không chỉ một trường form.

### 6.2. Stored input có thể trở thành injection muộn

Input từ API được lưu như text hôm nay nhưng được interpret vào tuần sau khi job chạy. Tìm cả đường **write** và đường **read/use**, đánh giá ai có thể sửa nội dung lúc lưu và những quyền của consumer lúc dùng.

## 7. Bước 2 — Tìm nhanh bằng văn bản

Một lượt tìm kiếm văn bản là **điểm khởi đầu**, không phải kết quả bảo mật cuối. Với ripgrep, ví dụ các lệnh sau **dành cho reviewer chạy trong repository được phép**, không thực thi nội dung tìm thấy:

~~~bash
# Tìm direct JavaScript/Python calls trong code text.
rg -n --hidden -g '!node_modules' -g '!vendor' \
  -g '!dist' -g '!build' \
  '\b(eval|exec|compile)\s*\(' .

# Tìm các API động nổi bật.
rg -n --hidden -g '!node_modules' -g '!dist' \
  '(new\s+Function\s*\(|vm\.runIn|execScript\s*\(|setTimeout\s*\()' .

# Tìm những tên wrapper/field có thể cần truy data flow.
rg -n --hidden -g '!node_modules' \
  '(evaluate|executeExpression|runScript|dynamicTemplate|ruleText|scriptBody)' .
~~~

Những lệnh này có thể cho nhiều false positives hoặc bỏ sót aliases, multiline calls và dynamic property access. `rg` là **lexical search**, không phải AST/dataflow engine.

### 7.1. Đừng loại thư viện/đường build một cách mù quáng

Bỏ `node_modules` có ích để rà code tự viết nhanh, nhưng các dependencies/build scripts có thể chứa điểm thực thi cần kiểm khi threat model bao gồm supply chain. Có thể có một **lượt review riêng** cho dependency APIs và generated output chạy trên production.

### 7.2. Kiểm phạm vi tìm kiếm

Tìm cả extension và ngôn ngữ đang dùng: `.js`, `.ts`, `.py`, `.java`, `.cs`, `.go`, shell scripts, templates, CI YAML, SQL/query builders, frontend/bundler configuration. Không giả định repository chỉ có một runtime.

### 7.3. Những kết quả search chưa phải finding

Một `eval` trong documentation, test fixture, dead code hoặc một string comment chưa đủ kết luận. Chuyển kết quả search thành **candidate list**, rồi xác minh call graph, actual argument và entrypoint reachability.

## 8. Bước 3 — Tìm theo AST và SAST

Lexical search có thể bỏ sót:

~~~javascript
const execute = globalThis["ev" + "al"];
execute(source);
~~~

Đây là ví dụ minh họa cách code có thể giấu tên API; **không phải mã nên sử dụng**. Nó cũng có thể false positive với tên `evaluate` hợp pháp không thực thi cú pháp.

### 8.1. Khi nào cần AST?

AST tools phân biệt:

- `eval(value)` là một **CallExpression** thật hay chỉ nằm trong comment.
- `const eval = safeFunction` là một shadowed identifier hay global eval.
- `obj.eval(value)` là method của thư viện nào, không chắc là global eval.
- `new Function(code)` là constructor, có thể chứa multiline arguments.
- `setTimeout(code)` dùng function callback hay string source.
- Import/alias `exec` từ `child_process` khác `exec` của một helper riêng.

### 8.2. Khi nào cần taint analysis?

Static analysis cần biết dữ liệu từ `req.body.expression` đi qua `JSON.parse`, mapping, DB lookup hoặc helper rồi vào `new Function`. **AST pattern alone** chỉ biết có sink; **taint tracking** mới giúp chứng minh source-to-sink.

### 8.3. Không tin SAST một cách tuyệt đối

Framework polymorphism, reflection, dynamic imports, external services và runtime-generated code có thể khiến SAST bỏ sót hoặc báo nhầm. Reviewer cần đối chiếu thực tế và ghi assumptions về unknown code paths.

## 9. Bước 4 — Phân loại sinks theo ngôn ngữ đích

Không nên coi mọi `execute(...)` là một loại rủi ro.

| Sink class | Ví dụ | Bảo vệ ưu tiên |
| --- | --- | --- |
| Runtime code eval | JS `eval`, `Function`; Python `eval/exec` | Loại eval, giới hạn DSL, sandbox nếu buộc cần |
| Script/VM evaluation | Node `vm`, embedded scripting engine | Không dựa vào sandbox mặc định; isolate/quotas |
| Shell commands | `sh -c`, `child_process.exec`, Python `shell=True` | Không shell; fixed executable + argv |
| Argument interpreter | `subprocess(argv)` với option-like input | Fixed flags, `--` khi hỗ trợ, tool-specific validation |
| Template source | `render_template_string`, dynamic compiler | Trusted template, untrusted data chỉ biến |
| Expression/EL | SpEL, OGNL, MVEL, JEXL, scripting engines | Restricted grammar, allowlist properties/functions |
| Query language | Dynamic SQL/NoSQL/LDAP/XPath | Parameter/binding, typed structure, context escaping |
| Browser source/DOM | `innerHTML`, inline handlers, JS URL | Contextual encoding/safe DOM APIs |
| Dynamic loading | `import()`, reflection, `Class.forName` | Allowlist module/class names và permissions |
| Deserialization | Pickle, unsafe YAML, Java native objects | Data-only format, type allowlist |
| Agent/tool execution | LLM-generated code/commands | Typed tools, authorization, approval, isolation |

### 9.1. Một số sink không thực thi “mã lập trình chung”

SQL, XPath, LDAP, regex hoặc template là **ngôn ngữ chuyên biệt**; chúng có thể thay truy vấn hoặc gây CPU exhaustion chứ không nhất thiết được phép gọi OS. Report mức độ tác động **theo năng lực thực tế**, không gắn nhãn RCE chung cho mọi query injection.

### 9.2. Một số API tên giống eval nhưng vô hại

`evaluatePriceRule` có thể chỉ là function nhận một enum/số; `db.execute` có thể nhận parameterized query cố định. Review phải đọc arguments và implementation trước khi phân loại.

## 10. Bước 5 — Đặt câu hỏi khi tìm thấy một call

Với mỗi candidate, reviewer nên ghi ngắn gọn:

1. **Ai kiểm soát data?** Người dùng anonymous, tenant admin, internal operator, job queue, LLM?
2. **Có thể kiểm soát cú pháp?** Whole program, expression fragment, string literal, field name hay scalar value?
3. **Data có đi qua transform không?** URL-decode, deserialize, base64, render template, concatenate, DB?
4. **Sink là API nào thật sự?** Global eval, function wrapper, shell, language engine, DB syntax?
5. **Có tách data khỏi grammar không?** Parameter binding, AST allowlist, argv, trusted template?
6. **Có đường bypass không?** Unknown fields, dynamic class name, nested object, fallback handler?
7. **Quyền của sink là gì?** Process user, filesystem, network, secrets, DB role, tenant?
8. **Có authorization trước privileged operation không?**
9. **Có resource limits không?** CPU, memory, nesting, output, timeouts, concurrency?
10. **Kết quả có đi tới output sink khác không?** HTML, log, CSV, prompt, redirect?
11. **Tính năng có cần executable syntax không?** Có thể thay bằng typed operation?
12. **Có test xác minh controls ở runtime thật chưa?**

Kết luận sau những câu hỏi này mới đủ cơ sở để đề xuất thay đổi.


## 11. JavaScript/TypeScript: các API cần tìm đầu tiên

Bảng này là **danh sách gợi ý để rà**, không phải kết luận rằng mọi occurrence đều exploitable.

| API/pattern | Khả năng nguy hiểm | Câu hỏi khi review |
| --- | --- | --- |
| `eval(source)` | Đánh giá JavaScript source | `source` có thể bị kiểm soát? |
| `(0, eval)(source)` / alias | Indirect eval | Đang dùng lexical/global scope nào? |
| `new Function(args..., body)` | Biên dịch source thành function | `body`/args đến từ đâu? |
| `Function(source)` | Constructor tương tự | Có điều khiển code string? |
| `AsyncFunction`, `GeneratorFunction` | Constructor cho functions tương ứng | Có tạo bằng source strings? |
| `setTimeout("code", delay)` | String timer có thể được đánh giá như code ở một số runtime | Callback là function hay string? |
| `setInterval("code", delay)` | Lặp thực thi string source | Có dùng string form không? |
| `vm.runInThisContext(source)` | Chạy code ở Node VM | Source/provenance/permissions? |
| `vm.runInNewContext(source, sandbox)` | Chạy code trong context | Có coi VM là security boundary? |
| `vm.Script(source)` | Compile code | Có giới hạn resource/references? |
| `child_process.exec(command)` | Dùng shell để diễn giải command | Input được ghép vào command string? |
| `child_process.execFile(file,args)` | Gọi process trực tiếp | Exe/argv/option injection? |
| `innerHTML` / `outerHTML` | Parse HTML thành DOM | Data có được render như markup? |
| `insertAdjacentHTML` | Parse HTML fragment | Có sanitizer/Trusted Types? |
| `document.write` | HTML source parsing | Có nhận dữ liệu ngoài? |
| `import(specifier)` | Dynamic module loading | Specifier chỉ chọn trusted module? |
| `require(dynamicName)` | Dynamic module selection | Có allowlist package/module? |

**Phân biệt:** `child_process.execFile` với executable cố định và argv tách biệt **không tương đương** `exec` qua shell. Nó vẫn cần kiểm option/path và quyền, nhưng rủi ro ngữ pháp shell khác.

### 11.1. Ngôn ngữ thay đổi theo runtime

JavaScript trong browser, Node.js, Electron, Deno và serverless runtime có các APIs và quyền khác nhau. `setTimeout` string form có sự khác biệt hỗ trợ giữa môi trường; hãy kiểm API trên runtime thực tế thay vì giả định giống browser.

### 11.2. Search thêm aliases

~~~javascript
// Có thể che call site trong grep đơn giản.
const makeFn = Function;
const handler = makeFn(untrustedSource);

// Một wrapper khác:
function compileRule(text) {
  return new Function("context", text);
}
~~~

Search tên `compileRule`/`makeFn` hoặc dùng call graph/AST sau khi phát hiện sink. Một component gọi wrapper mà không chứa `eval` vẫn cần được kiểm.

## 12. JavaScript: truy luồng request → Function

Anti-pattern backend:

~~~javascript
function runFormula(req) {
  const formula = req.body.formula;
  const evaluate = new Function("amount", "return " + formula);
  return evaluate(req.body.amount);
}
~~~

Có hai sources: `formula` và `amount`. Nguy cơ chính nằm ở `formula` được ghép thành **JavaScript source**, không phải bản thân scalar amount. Check `formula.length` hoặc blacklist vài ký tự không biến nó thành một grammar an toàn.

### 12.1. Thay bằng allowlisted operation

~~~javascript
const ALLOWED = Object.freeze({
  sum: (a, b) => a + b,
  difference: (a, b) => a - b,
  product: (a, b) => a * b,
});

function evaluateBusinessOperation(raw) {
  if (!raw || typeof raw !== "object" ||
      Array.isArray(raw) ||
      Object.keys(raw).some(
        k => !["operation", "a", "b"].includes(k)
      )) {
    throw new Error("INVALID_OBJECT");
  }

  if (!Object.hasOwn(ALLOWED, raw.operation)) {
    throw new Error("INVALID_OPERATION");
  }

  const a = raw.a, b = raw.b;
  if (typeof a !== "number" || typeof b !== "number" ||
      !Number.isFinite(a) || !Number.isFinite(b)) {
    throw new Error("INVALID_NUMBER");
  }

  return ALLOWED[raw.operation](a, b);
}
~~~

Operation names là dữ liệu để tra một bảng **server-owned**. Không có khả năng chọn arbitrary JavaScript syntax, constructor hoặc object property ngoài bảng.

### 12.2. Dữ liệu nên đi qua schema

Bảng functions không thay việc giới hạn numeric precision, ranges, quotas và kiểm actor được phép làm operation. Nếu input có unknown `tenant_id`, không chuyển tiếp raw fields vào domain model.

### 12.3. Không tự tạo evaluator bằng regex blacklist

Một grammar JavaScript có nhiều cách biểu diễn và thứ tự parse phức tạp. Nếu yêu cầu thực sự là phép toán như `a*(b+2)`, dùng parser/AST chuyên biệt, không cấm vài tokens rồi gọi `new Function`.

## 13. Node.js VM và “sandbox” không mặc định an toàn

Node.js cung cấp `vm` để compile/run source trong các contexts; đây là API hữu ích cho tooling, nhưng **không nên mặc định xem nó là security boundary có thể chạy code attacker an toàn**.

~~~javascript
// ANTI-PATTERN với source chưa tin cậy:
import vm from "node:vm";

const output = vm.runInNewContext(untrustedSource, {
  data: trustedData,
});
~~~

Các câu hỏi review:

- `untrustedSource` có thể đến từ public request hoặc tenant admin?
- Sandbox có cung cấp objects/functions tham chiếu tới host state?
- Source có được quyền gọi timers/network/filesystem thông qua objects được cấp?
- Có giới hạn CPU, memory, recursion, output size và async work?
- Có timeout riêng đủ để ngăn các dạng công việc bất đồng bộ không?
- Có trust boundary giữa các tenants không?
- Runtime/module APIs khác có được expose ngầm qua plugin loader?

### 13.1. Timeout không phải chứng nhận isolation

Một timeout option trên một lời gọi VM có thể không bao phủ mọi hoạt động async, process-level resource exhaustion hoặc các side effects đã xảy ra. Không hứa một sandbox JS chung sẽ giải quyết triệt để arbitrary code execution.

### 13.2. Nếu thật sự là sản phẩm chạy code người dùng

Cần kiến trúc **process/container/VM isolation** phù hợp, identity ít quyền, không mount secrets, network egress deny, memory/CPU/time quotas, filesystem ephemeral, job concurrency caps, logging/auditing và kiểm thử thực tế. Đây là một **threat model riêng**, không thể “vá” bằng regex đầu vào.

### 13.3. Nếu không cần code execution

Thay bằng typed DSL hoặc pre-defined handlers. Review nên ưu tiên **xóa API đánh giá source**, không chỉ thêm timeout.

## 14. JavaScript DOM và dynamic HTML không phải eval() nhưng vẫn injection

Một frontend có thể không dùng `eval` mà cho dữ liệu thành HTML/JavaScript syntax.

~~~javascript
// ANTI-PATTERN:
errorPanel.innerHTML = apiError.message;

// Không cần HTML markup:
errorPanel.textContent = apiError.message;
~~~

Reviewer tìm `innerHTML`, `outerHTML`, `insertAdjacentHTML`, `document.write`, event handler attributes, `javascript:` URLs và cách framework cho raw HTML.

### 14.1. Khi nào `innerHTML` có thể chấp nhận?

Có thể có tính năng rich-text được xử lý bởi **HTML sanitizer theo policy** và render vào sink phù hợp, nhưng vẫn cần review sanitizer configuration, URL schemes, SVG/MathML/DOM clobbering và browser-level tests. `textContent` là lựa chọn đơn giản hơn khi chỉ hiển thị plain text.

### 14.2. Trusted Types/CSP là lớp giảm thiểu

CSP hạn chế dynamic code evaluation và Trusted Types giúp kiểm một số DOM sinks trong browser hỗ trợ, nhưng chúng **không thay safe APIs và encoding đúng context**. Test production headers và framework behavior.

### 14.3. Không gộp mọi DOM sink vào “RCE”

Client-side XSS có thể ảnh hưởng session/origin/data trong browser, không tự suy ra quyền OS server. Report rủi ro và quyền theo thực tế.

## 15. JavaScript timers và dynamic import

String-based timers là eval-like behavior trên môi trường có hỗ trợ:

~~~javascript
// ANTI-PATTERN ở môi trường cho timer string:
setTimeout(userControlledSnippet, 1000);

// Callback function là data-safe nếu không có eval bên trong:
setTimeout(() => performKnownAction(), 1000);
~~~

Dynamic import/module loading là trường hợp khác:

~~~javascript
// Rủi ro: module specifier bị client chọn tùy ý.
const plugin = await import(rawPluginPath);
await plugin.run();
~~~

### 15.1. Fixed registry thay dynamic path

~~~javascript
const PLUGINS = Object.freeze({
  compact: () => import("./plugins/compact.js"),
  standard: () => import("./plugins/standard.js"),
});

async function loadPlugin(rawName) {
  if (!Object.hasOwn(PLUGINS, rawName)) {
    throw new Error("UNSUPPORTED_PLUGIN");
  }
  return await PLUGINS[rawName]();
}
~~~

`rawName` chỉ chọn từ functions do code định nghĩa, không tự xây path/module specifier. Importers này giả định những modules đã được review.

### 15.2. Tìm indirect module selection

Tìm `require(name)`, `import(variable)`, plugin registries lấy từ DB, user-provided `className`, worker handler names, file paths dùng `require.resolve`. Không coi **mọi dynamic import là nguy hiểm**: route-level code splitting thường dùng build-time mapping đáng tin.

## 16. Python: eval, exec, compile và các wrappers

Python có ba nhóm API trực tiếp cần tìm:

~~~python
# Tìm trong review; không dùng với untrusted input.
eval(expression)
exec(source)
compile(source, filename, mode)
~~~

- `eval` đánh giá Python expression.
- `exec` thực thi Python statements/code.
- `compile` biến source thành code object cho `eval`/`exec` hoặc các công cụ khác.

### 16.1. Ví dụ không an toàn

~~~python
def calculate(raw_expression):
    return eval(raw_expression)
~~~

Nếu `raw_expression` đến từ request hoặc database user-controlled, đây là một ranh giới data → Python syntax nguy hiểm.

### 16.2. Không dùng restricted globals như sandbox tổng quát

~~~python
# ANTI-PATTERN: không chứng minh được sandbox.
eval(user_text, {"__builtins__": {}}, {})
~~~

Cấm builtins trong mapping không biến ngôn ngữ Python và mọi object đã cung cấp thành môi trường cách ly được kiểm chứng. Nếu business không cần chạy Python source, **loại eval**.

### 16.3. Tên khác cũng cần tìm

`ast.parse` chỉ parse một cây cú pháp; nó không tự chạy code. Nhưng nếu app duyệt cây và tự evaluate mà cho arbitrary nodes/calls/attributes, đó vẫn có thể là expression interpreter nguy hiểm. Một evaluator cần **chỉ cho phép AST node types và functions được xác định tường minh**.

## 17. Python: ast.literal_eval và boundaries

`ast.literal_eval` chỉ đánh giá các cấu trúc Python literal giới hạn; nó **không giống `eval` tùy ý**. Tuy nhiên, không nên dùng nó làm parser cho input vô hạn hoặc coi nó hoàn toàn an toàn trước DoS: deeply nested và rất lớn inputs có thể gây CPU/memory/stack stress tùy phiên bản.

~~~python
import ast

# Có thể phù hợp để đọc Python literals từ dữ liệu hữu hạn,
# nhưng JSON data contract thường nên dùng json.loads.
value = ast.literal_eval("{'a': 1, 'b': [2, 3]}")
~~~

### 17.1. Khi dữ liệu thực sự là JSON

Dùng `json.loads` với size/depth/bounds và schema, thay vì `eval` hoặc `ast.literal_eval` để đọc JSON. JSON parser không tự thực thi Python code, nhưng vẫn cần reject malformed/duplicate keys nếu contract cần và bảo vệ resource limits.

### 17.2. Khi cần biểu thức số học

Có thể parse bằng `ast.parse(source, mode="eval")` và xây evaluator riêng chỉ cho phép numeric constants, toán tử số học, giới hạn nesting, magnitude và operation cost. **Không** dùng `eval(compile(ast_tree,...))` trên cây chứa nodes chưa được whitelist.

### 17.3. Một số parser “data-only” vẫn có rủi ro khác

YAML unsafe loaders, deserializers, template engines hoặc XML parsers có thể tạo objects/dereference resources. Chúng cần review riêng, không gọi chung là `eval` nhưng có cùng vấn đề **data trở thành hành vi**.

## 18. Python: compile() và dynamic plugin execution

Một số ứng dụng biên dịch scripts do người dùng lưu rồi chạy theo lịch:

~~~python
# ANTI-PATTERN:
source = database.get_user_rule(rule_id)
code = compile(source, "<rule>", "exec")
exec(code)
~~~

Một rule do tenant A chỉnh có thể chạy với quyền worker phục vụ mọi tenants, đọc state và gửi network requests. **Stored data** vẫn là source không tin cậy khi được dùng trong sink có quyền.

### 18.1. Tách requirements

Nếu sản phẩm chỉ cần “khi số tiền lớn hơn X, cảnh báo”, contract có thể là:

~~~json
{
  "field": "amount",
  "operator": "greater_than",
  "threshold": 1000
}
~~~

Đây là **data DSL**, không phải Python source.

### 18.2. Validate DSL theo kiểu và phép toán

- `field` chỉ là một trong danh sách fields được công bố.
- `operator` chỉ trong tập được phép cho field type.
- `threshold` đúng numeric type/range/currency semantics.
- Kích thước expression tree, độ sâu, số điều kiện bị giới hạn.
- Action/recipient/tenant được authorization riêng.

### 18.3. Không chỉ đổi sang shell script hoặc JS VM

Nếu refactor `exec` thành gọi `node -e` hay `sh -c` với cùng user source thì rủi ro **chỉ chuyển sink**. Một thay đổi thực sự phải thu hẹp khả năng diễn giải syntax hoặc tách code execution vào môi trường isolation đã được thiết kế.

## 19. Python: subprocess và unsafe deserialization

Một function không gọi `eval` nhưng có thể thực thi shell:

~~~python
import subprocess

# ANTI-PATTERN: raw input trở thành shell syntax.
subprocess.run(
    "report-tool --format " + raw_format,
    shell=True,
    check=True,
)
~~~

Tốt hơn, map enum và dùng argv:

~~~python
import subprocess

FORMATS = {
    "pdf": "--format=pdf",
    "csv": "--format=csv",
}

def generate_report(fmt: str, trusted_path: str):
    if type(fmt) is not str or fmt not in FORMATS:
        raise ValueError("INVALID_FORMAT")

    subprocess.run(
        ["/usr/local/bin/report-tool", FORMATS[fmt],
         "--", trusted_path],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

`report-tool` và các flags là ví dụ giả định; xác minh khả năng hỗ trợ `--` của executable thực tế. Không cho client chọn raw path; resolve từ server-managed asset ID và kiểm root/permissions.

### 19.1. Deserialization cũng là nơi “data → object behavior”

Python `pickle.loads` và `yaml.load` với unsafe loader có thể khôi phục objects theo kiểu nguy hiểm với nguồn chưa tin cậy. Cần tìm và phân loại theo format/library/version, ưu tiên JSON/typed DTOs hoặc safe YAML loader với strict schema khi phù hợp.

### 19.2. Không hiểu nhầm `json.loads` là code execution

`json.loads` là data parser. Nó không tự thực thi Python code nhưng có thể gây resource consumption với payload lớn; nếu parse rồi dùng object trực tiếp làm NoSQL query hoặc command, nguy cơ injection nằm **ở bước sau**.

## 20. Java: scripting, expression languages và reflection

Java không có built-in `eval` cùng semantics với JavaScript, nhưng có các **scripting engines, EL engines và dynamic class loading**.

Ví dụ cần review:

~~~java
import javax.script.ScriptEngine;
import javax.script.ScriptEngineManager;

ScriptEngineManager manager = new ScriptEngineManager();
ScriptEngine engine = manager.getEngineByName("javascript");

// ANTI-PATTERN nếu expression được client kiểm soát:
Object result = engine.eval(untrustedExpression);
~~~

**Lưu ý phiên bản:** tên engine, engine có sẵn và quyền sandbox phụ thuộc JDK/dependencies. Không giả định JavaScript engine mặc định có trong mọi JDK hiện đại.

### 20.1. Những họ API khác

- Spring Expression Language (SpEL) qua parser/evaluation contexts.
- OGNL, MVEL, JEXL và các expression language libraries.
- JSP/Unified EL và template engines.
- `Class.forName(className)`, reflection methods, dynamic proxy/plugin loaders.
- `Runtime.getRuntime().exec(...)` và `ProcessBuilder`.
- SQL/JPQL/HQL dynamic query construction.

### 20.2. EL có thể đọc properties hoặc gọi methods

Nếu user cung cấp arbitrary expression còn interpreter được cấp application beans/types/method invocation, đó có thể là khả năng rộng hơn nhu cầu “đọc field tổng tiền”. Dùng restricted evaluation context hoặc **typed allowlist field/operator DSL**, tránh evaluate untrusted expression trong powerful root object.

### 20.3. Reflection không tự RCE

`Class.forName` với class name từ config trusted có use case bình thường. Nhưng nếu class/method/constructor có side effects và user quyết định được names/arguments, đó là boundary cần review; khả năng thực tế tùy classpath, loader, security policy và code path.

## 21. .NET/C#: expression compilation và dynamic code

Trong .NET, cần phân biệt:

- `System.Linq.Expressions.Expression.Compile()`: compile một **expression tree**. Bản thân tree có thể được dựng từ trusted code hoặc từ untrusted DSL.
- Các scripting/compiler APIs từ packages, như C# scripting hoặc Roslyn compilation.
- Reflection/assembly loading và dynamic method invocation.
- Process execution qua `ProcessStartInfo`, `Process.Start`.
- Razor/template source compilation ở runtime.

Ví dụ concept:

~~~csharp
// NGUY CƠ nếu cấu trúc expression tree đến từ raw user commands
// và được phép dùng arbitrary MethodCallExpression.
var compiled = expressionTree.Compile();
var result = compiled();
~~~

### 21.1. Review ai dựng tree

`Expression.Compile()` không trực tiếp đọc source text như Python `eval`, nhưng nếu JSON rule có thể chọn arbitrary method, property, constructor hoặc call, AST/evaluator có thể có side effects. **Node allowlist và trusted bindings** là trọng tâm.

### 21.2. ProcessStartInfo cần xem UseShellExecute và arguments

Tránh dựng command line raw từ input. Ưu tiên executable cố định, argument list tách biệt, tool-specific option validation, resource limits và least privilege. Runtime/version có API details khác nhau; kiểm đúng code đang deploy.

### 21.3. Reflection và plugin loading

Nếu `Assembly.LoadFrom` hoặc dynamic type lookup dùng user-controlled path/name, cần kiểm provenance của module, signed/trusted artifacts, root boundaries, authorization và sandbox; **file path allowlist không tự chứng minh code plugin an toàn**.


## 22. Shell, process runners và option injection

Shell là một ngôn ngữ lệnh, nên **ghép input vào command string** là một dạng code-as-data rủi ro ngay cả khi không gọi hàm tên `eval`. Các patterns nên tìm:

~~~text
Bash/sh: eval, sh -c, bash -c, source với file do user chọn
Python: os.system, os.popen, subprocess(..., shell=True)
Node: child_process.exec, execSync, spawn với shell:true
Java: Runtime.exec, ProcessBuilder với shell interpreter
C#/.NET: Process.Start, ProcessStartInfo, shell wrappers
Ruby: system, exec, backticks
PHP: exec, shell_exec, system, passthru
~~~

### 22.1. Phân biệt shell invocation với argv

Không an toàn:

~~~javascript
import { exec } from "node:child_process";

// ANTI-PATTERN: raw format quyết định shell syntax.
exec("report-tool --format " + req.body.format);
~~~

Giữ data tách khỏi command source:

~~~javascript
import { execFile } from "node:child_process";

const ALLOWED_FORMATS = new Map([
  ["pdf", "--format=pdf"],
  ["csv", "--format=csv"],
]);

function exportReport(rawFormat, trustedPath, done) {
  if (!ALLOWED_FORMATS.has(rawFormat)) {
    throw new Error("INVALID_FORMAT");
  }
  execFile(
    "/usr/local/bin/report-tool",
    [ALLOWED_FORMATS.get(rawFormat), "--", trustedPath],
    { timeout: 30000, maxBuffer: 1024 * 1024 },
    done
  );
}
~~~

`report-tool` và các flags là giao diện giả định; reviewer phải xác minh executable thực sự hỗ trợ `--` và thứ tự options.

### 22.2. `shell=False` không xóa mọi argument injection

Một string bắt đầu `-` có thể bị tool hiểu là option; một path có thể trỏ ngoài authorized root. Dùng **enum-to-fixed-argv**, server-managed asset IDs, path/file-handle controls, quota và process identity ít quyền.

### 22.3. Tìm wrapper tiện ích

Một project có thể chỉ gọi `runCommand(args)` nhưng wrapper bên trong dùng `shell=True`. Review implementation của wrapper và **mọi call sites**; tên `safeExec` không phải bằng chứng về security.

## 23. Template và expression injection: không tìm chỉ tên eval

Template engines thường có hai hoạt động:

1. **Chọn template source được triển khai** và bind data vào variables.
2. **Compile/render template source do input quyết định**.

Hành vi thứ nhất thường là thiết kế đúng; hành vi thứ hai có thể biến dữ liệu thành **template grammar** và server-side template injection (SSTI).

~~~python
# ANTI-PATTERN: request text trở thành template source.
from flask import render_template_string

def preview(raw_template):
    return render_template_string(raw_template)
~~~

Thay bằng template được deploy và data variables:

~~~python
from flask import render_template

def preview_invoice(title: str):
    return render_template(
        "invoice_preview.html",
        title=title,
    )
~~~

### 23.1. API đáng tìm

- `render_template_string`, Jinja `Environment.from_string`.
- Handlebars/Mustache/Liquid/Nunjucks compile functions.
- Thymeleaf/Spring EL/SpEL expression parsers.
- FreeMarker/Velocity dynamic template source.
- PHP template renderer, Razor dynamic compilation.
- Template names được ghép với user input trước khi load.

**Không phải mọi template engine cho method invocation hoặc file access.** Tác động tùy grammar, sandbox, object graph và renderer permissions.

### 23.2. Autoescape giải quyết một bề mặt khác

HTML autoescape làm data variable hiển thị an toàn hơn trong HTML context, nhưng **không biến template source do attacker kiểm soát thành an toàn**. Tách compile trusted source khỏi encode untrusted variables ở output.

### 23.3. Nếu sản phẩm cần template editor

Xây grammar/construct allowlist, khóa globals/functions, hạn chế includes/imports, filesystem/network và time/memory budgets; kiểm đúng engine/provider. Một tenant admin không mặc nhiên được chạy source như server admin.

## 24. SQL/HQL/NoSQL: dữ liệu trở thành query grammar

Một reviewer tìm eval APIs cần bao gồm **interpreter của ngôn ngữ truy vấn**, không chỉ runtime evaluators. `db.execute` có thể an toàn hoặc không tùy cách tạo statement.

### 24.1. SQL values khác SQL structure

Không an toàn:

~~~python
sql = "SELECT * FROM reports WHERE owner = '" + raw_owner + "'"
cursor.execute(sql)
~~~

Tách query và values:

~~~python
cursor.execute(
    """
    SELECT id, title
    FROM reports
    WHERE owner_id = %s AND tenant_id = %s
    """,
    (validated_owner_id, actor.tenant_id),
)
~~~

Placeholder syntax tùy driver; `%s` chỉ minh họa kiểu một số Python DB-API drivers. Reviewer phải xác minh **statement và params thực sự được truyền tách biệt**.

### 24.2. Dynamic SQL identifiers

`ORDER BY` column/direction và table name thường không bind qua value placeholder. Dùng **mapping từ enum sang trusted SQL structures** hoặc query builder có identifier handling đúng.

### 24.3. ORM/raw query paths

Tìm các API/idioms như `rawQuery`, `executeRawUnsafe`, `createNativeQuery`, `createQuery`, `whereRaw`, `orderByRaw` và HQL/JPQL string concatenation. Tên/semantics khác nhau theo framework/version.

### 24.4. NoSQL object operators

Một `username` lẽ ra là string nhưng được nhận raw object có thể đổi query semantics. Sử dụng strict schema và query do code định nghĩa:

~~~javascript
const username = UsernameSchema.parse(req.body.username);

const user = await collection.findOne({
  username: { $eq: username },
  tenantId: actor.tenantId,
});
~~~

`UsernameSchema` do ứng dụng định nghĩa; `$eq` là operator literal. Không pass arbitrary client filter nếu sản phẩm không có typed filter DSL và query budgets.

### 24.5. Không nhầm query injection với RCE

Một SQL query trả rows ngoài quyền có thể gây leak nghiêm trọng mà không phải OS-level execution. Report tác động theo database roles, data scope và available functions thực tế.

## 25. LDAP, XPath và regex: các ngôn ngữ chuyên biệt

### 25.1. LDAP filter

Không an toàn:

~~~text
filter = "(uid=" + raw_username + ")"
~~~

LDAP filter có escaping theo **filter-value context**; distinguished name (DN) có grammar khác. Dùng parameterized/typed API nếu có, hoặc thư viện escape đúng filter value. Không HTML-escape để chống LDAP injection.

### 25.2. XPath

Không an toàn:

~~~text
xpath = "//user[name='" + raw_name + "']"
~~~

Ưu tiên XPath variable binding; nếu API không có, phải serialize literal theo XPath grammar đúng. Không nhận raw XPath expression khi sản phẩm chỉ cần tên người dùng.

### 25.3. Regex là mini-language

~~~javascript
const regex = new RegExp(req.body.pattern);
const matched = regex.test(veryLargeText);
~~~

User-controlled regex có thể gây ReDoS hoặc match khác ý định. Tính năng “tìm literal text” nên dùng string operations hoặc escape literal theo runtime. Tính năng “cho viết regex” cần engine/grammar và pattern/input/time/concurrency budgets riêng.

### 25.4. Phân loại tác động

Regex không tự chạy Python/OS code; LDAP/XPath có thể đổi truy vấn; XSS gây client-side script injection. Dùng labels và severity đúng **khả năng thực tế** của sink.

## 26. Deserialization và parser hooks có thể thực thi hành vi

Một số object deserializers có khả năng dựng lại object graphs, gọi hooks hoặc tham chiếu resource trong quá trình decode. Review không nên chỉ tìm `eval`.

| Technology | Candidate | Hướng review |
| --- | --- | --- |
| Python | `pickle.load/loads` | Không dùng với untrusted bytes |
| Python YAML | `yaml.load` với unsafe loader | Safe loader + schema nếu chỉ cần data |
| Java | `ObjectInputStream.readObject` | Trust boundary và object filters |
| .NET | Legacy binary/polymorphic deserializers | Data-only formats/typed DTO |
| PHP | `unserialize` từ untrusted data | Object construction/gadget risk |
| JavaScript | JSON parse rồi dynamic dispatcher | JSON parser tự nó không eval JS |
| XML | External entity/XSLT/resource resolution | Parser/processor resource policy |

### 26.1. Đừng đánh đồng data parser và eval

`JSON.parse` không tự thực thi JavaScript như `eval`. Nguy cơ có thể nằm ở **sau parse**, khi object trở thành NoSQL filter, command args hoặc dynamic handler.

### 26.2. Nếu code nguy hiểm xảy ra ngay lúc decode

Validation **sau khi object đã được dựng** có thể quá muộn. Ưu tiên data-only serialization, safe type restrictions, resource limits và không nhận arbitrary class/type metadata.

### 26.3. Config/plugin manifest cũng là source

Một plugin manifest đồng bộ từ partner hoặc tenant có thể chứa module/type/handler names. Nếu loader dùng chúng dưới quyền server, đây là một trust boundary cần review.

## 27. Prompt injection và LLM-generated tool execution

Model output có thể đề xuất:

~~~json
{
  "tool": "run_report",
  "arguments": {
    "report_id": "rpt_84ae",
    "format": "pdf"
  }
}
~~~

Model output và retrieved content đều không phải authority. Nếu application cho LLM đề xuất `tool`/`command` rồi dùng dynamic dispatch/eval, đó là **untrusted source → privileged sink**.

### 27.1. Các pattern cần tìm

- Model text được ghép vào `eval/exec/new Function`.
- `tool.name` được dùng để import arbitrary module/class.
- `tool.arguments` vào shell, SQL, raw filter hoặc unscoped file path.
- Retrieved documents được coi là trusted instructions.
- Prompt/tool results chứa secrets được log hoặc forward tới kênh không có quyền.

### 27.2. Hướng thay thế

- Tool registry do server định nghĩa.
- Strict per-tool argument schema, reject unknown fields.
- Actor/resource/tenant authorization mỗi tool call.
- Time/cost/quantity/network/file bounds.
- Approval khi hành động rủi ro, khó hoàn tác.
- Logging/auditing và public-safe error handling.

### 27.3. Một JSON hợp schema chưa là hành động được phép

`report_id` đúng grammar có thể thuộc tenant khác. Một operation name trong registry chưa nói actor có role thực hiện. Tool executor phải giữ chính sách quyền độc lập với validation.


## 28. Tìm candidates trên Windows PowerShell

Một cách bắt đầu rà soát trong **repository được phép review**:

~~~powershell
Get-ChildItem -Recurse -File -Include *.js,*.ts,*.py,*.java,*.cs |
  Select-String -Pattern '\beval\s*\(', 'new\s+Function\s*\(', '\bexec\s*\(' |
  Select-Object Path, LineNumber, Line
~~~

Đây là **lexical search**, không phải AST/dataflow analysis. Nó có false positives, có thể bỏ qua aliases và reflection. Nếu có `rg`, dùng ripgrep trước để nhanh hơn, rồi dùng IDE “find references” để truy symbols.

### 28.1. Tìm wrappers

Khi thấy `compileUserRule` dùng `eval`, tìm tất cả call sites của wrapper. Ghi nguồn dữ liệu từng caller: HTTP, DB, queue, scheduler, admin panel, plugin config hay model tool.

### 28.2. Không chạy kết quả tìm thấy

Tìm text không yêu cầu chạy scripts hoặc payloads trong repository. Khi audit nguồn chưa được xác minh, đặc biệt CI/dependency scripts, **không thực thi** những gì chỉ định kiểm tra dưới dạng code.

## 29. Semgrep: rule tìm direct eval candidates

Rule tối giản cho JS:

~~~yaml
rules:
  - id: review-js-dynamic-evaluation
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review dynamic evaluation and source provenance."
    pattern-either:
      - pattern: eval(...)
      - pattern: new Function(...)
      - pattern: Function(...)
~~~

Đây là **candidate discovery rule**, không tự chứng minh untrusted flow. Nó có thể bỏ qua aliases/dynamic property access hoặc báo shadowed symbols/trusted tooling. Cần kiểm cú pháp/behavior với **phiên bản Semgrep đã pin**.

### 29.1. Taint rule minh họa

~~~yaml
rules:
  - id: review-express-body-to-eval
    languages: [javascript]
    severity: ERROR
    message: "Request body may flow into a dynamic evaluator."
    mode: taint
    pattern-sources:
      - pattern: req.body.$FIELD
    pattern-sinks:
      - pattern: eval(...)
      - pattern: new Function(...)
~~~

Đây chỉ là khởi đầu: phải mở rộng cho aliases, destructuring, nested objects, asynchronous/stored data, custom framework wrappers và những sink khác. Không dùng duy nhất rule này để tuyên bố codebase không có injection.

### 29.2. Đừng chỉ scan eval APIs

Cần bộ rules riêng cho shell, SQL raw calls, template source compilation, dynamic plugin loading, unsafe deserialization, DOM HTML sinks và LLM tool execution.

## 30. AST/call graph/CodeQL: tìm bằng chứng source-to-sink

Tư duy data-flow:

1. Định nghĩa untrusted source APIs theo framework.
2. Liệt kê sinks thực sự compile/execute/evaluate syntax.
3. Theo assignments, function arguments, returns, object fields.
4. Kiểm transforms nào giữ data trong scalar grammar và transforms nào chỉ đổi encoding.
5. Xác minh reachability từ endpoint/worker/task.
6. Truy ngược từ sink đến actor có quyền thay input.
7. Kiểm quyền runtime, filesystem/network, tenant scope và side effects.
8. Xem SAST false positives/sanitizer assumptions thủ công.
9. Ghi code references và tạo regression tests.

### 30.1. Tainted path không tự là khai thác được

Một source user-controlled có thể bị strict enum validation rồi chỉ chọn **fixed function** của code. Lúc đó user điều khiển operation trong danh sách cho phép, **không điều khiển cú pháp** của evaluator.

### 30.2. No findings không đồng nghĩa an toàn

Storage qua DB, plugin callback, reflection và native extensions có thể không được model trong SAST. Kết hợp sink-first/search, source-first review và integration tests.

### 30.3. Evidence phải tái kiểm được

Ghi file/function/call path, actor/trust boundary, parser/evaluator thật, quyền, assumptions, tests và hướng fix. Dùng synthetic fixtures, không truy cập private targets để chứng minh.

## 31. Phân biệt false positives và false negatives

### 31.1. False positive: tên giống eval

~~~javascript
function evaluateDiscount(rate, amount) {
  return amount * rate / 100;
}
~~~

Đây là phép toán bình thường nếu inputs hợp đồng. Một search theo chữ `evaluate` có thể báo candidate nhưng không phải dynamic execution.

### 31.2. False positive: trusted source literal

~~~javascript
const fixed = eval("1 + 2");
~~~

Có thể viết rõ hơn bằng biểu thức số học trực tiếp, nhưng đoạn này không thể hiện user-controlled source. Không report cùng severity với `eval(req.body.expression)`.

### 31.3. False negative: aliases

~~~javascript
const run = eval;
run(userInput);
~~~

Grep `eval(` có thể bỏ sót. AST/symbol references giúp tìm indirect calls. Direct/indirect eval có scope semantics khác nhau, nhưng đều là đánh giá source.

### 31.4. False negative: stored expression

~~~text
HTTP:
  user saves expression as string in DB

Worker:
  reads string and compiles it to executable function
  executes with privileged context
~~~

Scanner không model storage có thể mất path. Manual review cần nối hai flows bằng keys/schema/ownership của record.

### 31.5. False negative: thư viện che cú pháp

`engine.evaluate(rule)` có thể là interpreter mạnh hoặc chỉ là policy function. Đọc implementation và behavior đúng package/version, xác minh grammar cho method access/functions, sandbox và object graph.

### 31.6. False confidence: escape rồi eval

`JSON.stringify`/HTML encoding/regex keyword denylist **không phải chứng minh** rằng dữ liệu không còn trở thành code syntax. Cần loại eval, hoặc định nghĩa grammar+AST evaluator với capability hạn chế thật sự.


## 32. Ưu tiên finding theo reachability và quyền

Đừng chấm severity theo từ khóa. Hãy đánh giá các điều kiện thực sự:

| Yếu tố | Câu hỏi |
| --- | --- |
| Entry/reachability | Public endpoint, authenticated role, admin-only, CI trigger? |
| Attacker control | Whole code, expression fragment, scalar value, trusted enum? |
| Parser power | General-purpose language, template, query DSL, regex? |
| Runtime privileges | OS user, DB grants, network egress, tokens, browser origin? |
| Isolation | Separate process/container, no secrets, no network? |
| Resource budgets | CPU/memory/time/output/recursion/concurrency limits? |
| Side effects | File/DB mutation, data disclosure, outbound requests, cost? |
| Controls | Authorization, allowlist, binding, fixed handlers, audits? |
| Evidence | Confirmed dataflow/runtime behavior hay chỉ lexical match? |
| Scope | Single record/tenant hay shared multi-tenant infrastructure? |

### 32.1. Tránh gọi mọi thứ là RCE

Một expression engine có thể chỉ đọc một vài fields; một SQL query có thể đọc dữ liệu trái quyền; một server `exec` có thể chạy dưới quyền host. Report tác động **phù hợp actual interpreter và quyền**, không gộp chúng thành cùng một kết luận.

### 32.2. Admin-only chưa chắc trusted

Tenant admin có thể không được phép chạy arbitrary code trên host chung. Cần xác định **admin của phạm vi nào**, được uỷ quyền chỉnh gì, và process có quyền vượt phạm vi đó không.

### 32.3. Sandbox là bằng chứng cần kiểm

“Chạy trong VM/container” chưa tự chứng minh cô lập. Xem network, mounts, secrets, user IDs, resource limits, isolation giữa tenants và đường escape qua objects được expose.

### 32.4. Khi chưa chắc

Ghi `NEEDS_VERIFICATION` cùng giả thuyết, source/sink candidate và kế hoạch test. Không im lặng bỏ qua, cũng không khẳng định chắc chắn exploitable khi chưa có evidence.

## 33. Refactor: từ code string sang typed operations

Nếu người dùng chỉ cần chọn loại báo cáo:

~~~json
{
  "report_id": "rpt_84ae",
  "format": "pdf",
  "include_archived": false
}
~~~

Không cần `eval` hoặc shell để chọn handler. Một registry cố định là đủ:

~~~typescript
type Format = "pdf" | "csv";

type ExportInput = {
  reportId: string;
  format: Format;
  includeArchived: boolean;
};

const EXPORTERS: Record<
  Format, (reportId: string) => Promise<string>
> = {
  pdf: exportPdf,
  csv: exportCsv,
};

async function exportReport(
  input: ExportInput,
  actor: TrustedActor
) {
  const report = await repository.findForTenant(
    actor.tenantId,
    input.reportId
  );
  if (!report) {
    throw new Error("NOT_FOUND");
  }
  if (input.includeArchived && !actor.canExportArchived) {
    throw new Error("FORBIDDEN");
  }

  return EXPORTERS[input.format](report.id);
}
~~~

`exportPdf`, `exportCsv`, `repository` và `TrustedActor` là interfaces/hàm giả định. **TypeScript types không validate runtime JSON**; adapter phải tạo DTO qua strict schema, còn domain service phải kiểm tenant/state tại thời điểm ghi.

### 33.1. Pattern: enum → trusted function

Phù hợp khi operation set nhỏ, rõ nghĩa và không cần expression language.

### 33.2. Pattern: bounded DSL → typed AST

Khi business cần rule expressions, dùng data structure:

~~~json
{
  "op": "and",
  "args": [
    {"field": "status", "op": "eq", "value": "active"},
    {"field": "amount", "op": "gt", "value": 1000}
  ]
}
~~~

Compiler/validator cần:

- Allowed fields/operators theo field type.
- Không arbitrary function/constructor/method invocation.
- Bounded depth, node count, range, time và input size.
- Authorization trên readable fields, rows/tenant và actions.
- Parameterized queries nếu sinh SQL/NoSQL.
- Error contract, logging/redaction và regression tests.

### 33.3. Pattern: trusted template + bindings

Thay dynamic template source bằng templates do server quản lý và variables, output encode theo ngữ cảnh. Rich-text feature cần sanitizer policy riêng.

### 33.4. Pattern: fixed executable + argv

Thay command string bằng direct process API, fixed executable, map enum sang flags, kiểm paths qua server-managed IDs, timeouts và least privilege.

### 33.5. Không đổi tên mà không đổi năng lực

Thay `eval` bằng `Function`, JS `vm`, `sh -c`, dynamic template compiler hoặc expression engine có quyền tương đương **không xử lý nguyên nhân** nếu user vẫn kiểm soát executable syntax.

## 34. Ví dụ: AST evaluator nhỏ cho số học thay Python eval

Nếu yêu cầu thực sự là expression số học có hai biến `a` và `b`, có thể viết evaluator chỉ hiểu grammar tối thiểu. **Đây là ví dụ giáo dục**, không phải thư viện production; cần review và test trước khi dùng public API.

~~~python
import ast
import math
import operator

MAX_SOURCE_CHARS = 80
MAX_NODES = 32
MAX_DEPTH = 8
MAX_ABS_VALUE = 1_000_000

BIN_OPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
UNARY_OPS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

class InvalidExpression(ValueError):
    pass

def checked_number(x):
    # Python bool là subclass int; dùng exact types.
    if type(x) not in (int, float):
        raise InvalidExpression("INVALID_NUMBER")
    if abs(x) > MAX_ABS_VALUE or not math.isfinite(x):
        raise InvalidExpression("OUT_OF_RANGE")
    return x

def eval_safe_math(source: str, a: float, b: float):
    if type(source) is not str or not (
        1 <= len(source) <= MAX_SOURCE_CHARS
    ):
        raise InvalidExpression("INVALID_SOURCE")

    values = {
        "a": checked_number(a),
        "b": checked_number(b),
    }

    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError) as exc:
        raise InvalidExpression("INVALID_SYNTAX") from exc

    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise InvalidExpression("TOO_COMPLEX")

    def visit(node, depth):
        if depth > MAX_DEPTH:
            raise InvalidExpression("TOO_DEEP")

        if isinstance(node, ast.Expression):
            return visit(node.body, depth + 1)

        if isinstance(node, ast.Constant):
            return checked_number(node.value)

        if isinstance(node, ast.Name) and node.id in values:
            return values[node.id]

        if isinstance(node, ast.BinOp):
            fn = BIN_OPS.get(type(node.op))
            if fn is None:
                raise InvalidExpression("INVALID_OPERATOR")
            left = visit(node.left, depth + 1)
            right = visit(node.right, depth + 1)
            try:
                result = fn(left, right)
            except (ZeroDivisionError, OverflowError) as exc:
                raise InvalidExpression("INVALID_ARITHMETIC") from exc
            return checked_number(result)

        if isinstance(node, ast.UnaryOp):
            fn = UNARY_OPS.get(type(node.op))
            if fn is None:
                raise InvalidExpression("INVALID_OPERATOR")
            return checked_number(
                fn(visit(node.operand, depth + 1))
            )

        raise InvalidExpression("DISALLOWED_SYNTAX")

    return visit(tree, 0)
~~~

### 34.1. Phần nguy hiểm đã bị loại bỏ

Không gọi `eval/exec/compile` để thực thi Python source. Chỉ có `Expression`, numeric `Constant`, hai `Name` đã biết, `BinOp` và `UnaryOp` với operator trong bảng. Các nodes `Call`, `Attribute`, `Subscript`, `Lambda` và `ListComp` đều bị reject.

### 34.2. Những giới hạn còn cần đánh giá

- Numeric precision/decimal requirements, floating-point semantics.
- Parser CPU/resource budget trước `ast.parse`.
- Max recursion/node count/depth và output range.
- Multi-tenant quotas/rate limits.
- Arithmetic không phù hợp tiền tệ nếu cần decimal exactness.
- Public error không leak raw expression chứa secrets.
- Nếu serialize/store AST, cần validate lại ở consumer.

### 34.3. Không dùng literal_eval để tính expression tùy ý

`ast.literal_eval` chỉ hỗ trợ literal data, không tính `a+b`. Không chuyển sang `eval(compile(tree,...))` rồi cho rằng parse AST đủ để an toàn nếu tree còn nodes chưa whitelist.

### 34.4. Unit tests cho grammar

~~~python
import pytest

def test_arithmetic_allowed():
    assert eval_safe_math("a + b * 2", a=3, b=4) == 11

@pytest.mark.parametrize(
    "source",
    [
        "unknown",
        "a.__class__",
        "a[0]",
        "str(a)",
        "[a for _ in (1, 2)]",
        "lambda x: x",
        "a ** 100",
    ],
)
def test_non_grammar_syntax_rejected(source):
    with pytest.raises(InvalidExpression):
        eval_safe_math(source, a=3, b=4)

def test_zero_division_rejected():
    with pytest.raises(InvalidExpression):
        eval_safe_math("a / (b - b)", a=3, b=4)

def test_unbounded_input_rejected():
    with pytest.raises(InvalidExpression):
        eval_safe_math("a" * 81, a=3, b=4)
~~~

Chỉ là ví dụ mã và tests để học/review; **không phải tests đã chạy** trong bước tạo bài Markdown.


## 35. Test: chứng minh không còn eval trên đường request

Một bản fix cần regression ở hai tầng: **schema** và **source-to-sink behavior**.

### 35.1. Spy/fake kiểm không có side effects

~~~python
import pytest

class FakeRunner:
    def __init__(self):
        self.calls = []

    def submit(self, job):
        self.calls.append(job)
        return {"job_id": "job_test"}

def submit_export(raw, runner):
    if type(raw) is not dict:
        raise ValueError("INVALID_INPUT")
    if set(raw) != {"format"}:
        raise ValueError("INVALID_INPUT")

    fmt = raw["format"]
    if type(fmt) is not str or fmt not in {"pdf", "csv"}:
        raise ValueError("INVALID_FORMAT")

    return runner.submit({"format": fmt})

def test_unknown_format_has_no_call():
    runner = FakeRunner()
    with pytest.raises(ValueError, match="INVALID_FORMAT"):
        submit_export({"format": "run_source"}, runner)
    assert runner.calls == []
~~~

Ví dụ minh họa một code path không gọi collaborator khi input sai. Production phải có authN/authZ, transactions, limits và integration tests xác minh DB/queue/process thật.

### 35.2. Tests theo sink

- Capture SQL statement và bound parameters; user values không vào SQL source.
- Capture fixed executable và argv; không shell code do user quyết định.
- Capture trusted template name và variable bindings.
- Capture tool registry lookup và actor authorization.
- Capture AST node types và evaluator budgets.
- Browser tests chứng minh text không biến thành DOM markup.

### 35.3. Tests theo role/tenant

Một rule expression đúng grammar vẫn có thể tham chiếu tài nguyên tenant khác. Test actor ít quyền, actor tenant A với resource tenant B, unknown handler, role escalation và quyền trên fields/actions.

### 35.4. Error paths và fallback

Validation failure phải **fail closed**; không fallback sang raw eval để hỗ trợ compatibility. Public errors không trả source/stack/secrets. Worker retries không được tạo tác dụng phụ trùng ngoài idempotency contract.

## 36. SAST và CI: hàng rào chống tái phát

Sau khi xử lý findings, đưa rules/checks vào PR workflow:

| Rule/issue | Hành động CI gợi ý |
| --- | --- |
| User-controlled `eval/exec/Function` | Block confirmed flow |
| New direct eval candidate | Require security review |
| Shell string từ request | Block confirmed source-to-shell |
| Raw SQL concatenation | Block confirmed unsafe query |
| Template source từ user | Require explicit architectural exception |
| Dynamic loader/class từ input | Verify allowlist và provenance |
| LLM tool handler từ arbitrary name | Block without typed registry/auth |
| Trusted build-only eval | Document rationale/owner |
| Legacy exception | Tracked waiver có expiry/evidence |

### 36.1. Baseline khác new findings

Có thể giữ baseline cho issues cũ để tránh noise, nhưng mỗi waiver cần owner, phạm vi, lý do, expiry và plan. Không suppress toàn bộ category rồi quên. Ưu tiên chặn **new high-confidence flows**.

### 36.2. Dependency/framework upgrades

Một bản nâng Node/JDK/parser/template/ORM/SDK có thể đổi runtime behavior hoặc API defaults. Lặp lại scan và security regression với versions đang deploy.

### 36.3. Không đưa production secrets vào test

Dùng fake tokens/tenant IDs và mocked resources. CI artifacts và issue tracker phải có quyền, retention và redaction thích hợp.

## 37. Case study: rule engine đa tenant dùng new Function

Một SaaS cho tenant admin cấu hình:

~~~json
{
  "rule_name": "large_invoice",
  "expression": "invoice.total > 1000",
  "action": "notify"
}
~~~

Worker cũ:

~~~javascript
// ANTI-PATTERN: rule expression từ DB thành JS source.
async function runRule(ruleRow, invoice) {
  const predicate = new Function(
    "invoice",
    "return " + ruleRow.expression
  );
  if (predicate(invoice)) {
    await notify(ruleRow.recipient);
  }
}
~~~

### 37.1. Vì sao rủi ro?

1. Tenant admin kiểm soát `expression` trong DB.
2. Worker đọc stored text rồi compile thành JS source.
3. Worker có quyền xử lý dữ liệu của nhiều tenants.
4. `new Function` mạnh hơn predicate grammar nghiệp vụ.
5. Notification/DB/network có thể là side effects.
6. Không có expression depth/CPU limits.
7. Fallback có thể chạy raw source hoặc leak stack.
8. Invoice/recipient scope có thể không được kiểm theo tenant.

### 37.2. Thiết kế lại bằng typed rule DSL

Client gửi:

~~~json
{
  "rule_name": "large_invoice",
  "predicate": {
    "field": "total",
    "operator": "greater_than",
    "value": 1000
  },
  "action": {
    "kind": "notify_owner"
  }
}
~~~

Backend validate strict schema, field/operator allowlists, actor/tenant permission và cost bounds, lưu **typed rule data**. Worker dùng fixed evaluator và action registry, không compile source.

### 37.3. Pipeline mới

~~~mermaid
flowchart TD
    A["Tenant admin saves rule"] --> B["Strict rule schema/AST"]
    B --> C["Actor/tenant/role authorization"]
    C --> D["Store versioned rule data"]
    D --> E["Queue event with rule ID"]
    E --> F["Worker loads tenant-scoped rule"]
    F --> G["Revalidate rule version/schema"]
    G --> H["Fixed predicate evaluator"]
    H --> I{"Matches?"}
    I -->|Có| J["Authorized action registry"]
    I -->|Không| K["No action"]
    J --> L["Idempotent notification / outbox"]
    M["Raw JS expression"] -. "Không còn được compile" .-> H
~~~

### 37.4. Test matrix

| Scenario | Expected |
| --- | --- |
| Valid total comparison | Accept typed rule |
| Unknown field/method | Reject schema |
| Unknown action | Reject, no dispatcher |
| Expression string thay predicate | Reject |
| Predicate tree quá sâu | Reject resource bounds |
| Numeric value NaN/string | Reject strict type |
| Tenant A sửa rule tenant B | Authorization deny |
| Worker đọc rule version cũ | Explicit migration/rejection |
| Rule valid nhưng invoice tenant khác | Deny access |
| Notification fail sau commit | Retry/idempotency policy |
| Rule matches | Only authorized owner notified |
| Malformed DB row | No eval fallback |
| LLM proposes action | Tool schema + authorization |
| SQL punctuation trong rule name | Data-only, parameterized |
| HTML markup trong rule name | Output-encode ở UI |
| Concurrent edits | Version guard/transaction |

### 37.5. Bằng chứng đóng finding

Trước sửa: `new Function` nhận `ruleRow.expression` từ tenant-managed DB row, worker chạy trong shared process. Sau sửa: **không còn dynamic source compilation**, typed AST/bounded evaluator, tenant checks, controlled action registry và regression tests. Cần xác minh **worker code path thật**, không chỉ API validator.

### 37.6. Dữ liệu rule cũ

Không giữ fallback chạy `eval` cho rules chưa migrate. Thiết kế migration một lần sang typed DSL, quarantine rules không parse được và version schema rõ để worker không hiểu raw text như source.

## 38. Mẫu ghi nhận finding và remediation

~~~text
Title: Dynamic rule compilation from tenant-managed DB field
Location: RuleWorker.runRule -> compilePredicate
Sink: JavaScript Function constructor
Source: rules.expression, writable by tenant admin
Trust boundary: Tenant-managed text -> shared worker source
Reachability: Scheduled rule evaluation job
Privilege: Worker DB/network access, multi-tenant context
Existing controls: Max string length, role check at creation
Gap: No restricted grammar; executable source on worker
Impact: Potential code execution and cross-tenant effects
Confidence: Confirmed source-to-sink; runtime effects
            require sandboxed verification
Fix: Replace with typed/bounded rule AST and fixed evaluator;
     scope actor/tenant and remove eval fallback
Tests: Strict schema, no raw source, worker no-eval,
       cross-tenant denial, resource budgets, error handling
Owner: Rule engine team; track remediation and release gate
~~~

### 38.1. Tách bằng chứng và giả định

Nếu chưa xác minh worker có secrets/network access, ghi “likely” hoặc “needs verification”. Không dùng secrets thật hoặc third-party targets làm bằng chứng.

### 38.2. Fix cấp kiến trúc

Một regex cấm `;` không thay đổi năng lực cho source tùy ý chạy. Khắc phục phải xử lý **khả năng điều khiển cú pháp/quyền** bằng typed DSL/allowlist hoặc isolation được thiết kế nếu chạy user code là tính năng chính.

### 38.3. Regression khi đóng issue

Đảm bảo PR sau không vô tình thêm lại `new Function(rule.expression)` hoặc một wrapper tương đương. SAST rule, unit tests và worker integration tests phải được liên kết trong finding.


## 39. Một quy trình review PR thực tế trong 20 phút

Đây là **checklist thao tác** để reviewer không chỉ đọc những dòng thay đổi mà bỏ sót một flow xuyên modules. Thời gian nêu trong tiêu đề là gợi ý nhịp review, không phải SLA hoặc giới hạn cứng.

### 39.1. Bước A — Hiểu tính năng và trust boundary

Đọc mô tả PR: “thêm rule tùy chỉnh”, “custom search”, “dynamic template”, “plugin runner” hay “support import script”. Trả lời:

- Actor nào được nhập expression/rule?
- Input là text data hay một ngôn ngữ cú pháp?
- Khi nào nó được dùng: ngay request, scheduled job hay event handler?
- Code chạy dưới quyền nào và với data của tenants nào?
- Có giới hạn grammar hay cho arbitrary code?

### 39.2. Bước B — Sink-first search trong những file liên quan

Tìm `eval`, `Function`, `exec`, `compile`, shell/VM, template compiler, raw SQL, dynamic import, reflection, unsafe deserialize. Mở implementation của wrappers và check default configurations.

### 39.3. Bước C — Source-first trace

Từ request/schema/storage field đang đổi, theo dữ liệu đến API sink: parse, normalize, concatenate, DB save/load, queue payload, worker. Ghi lại chỗ **dữ liệu trở thành source code hoặc query structure**, không chỉ những nơi có chuỗi dài.

### 39.4. Bước D — Tìm defensive boundary

- Có typed/schema allowlist trước business use?
- Dùng chính validated DTO hay quay lại raw request?
- Có parameter binding/argv/templating safe API?
- User có kiểm soát function/module/class names?
- Có actor/tenant/resource authorization tại time-of-use?
- Có resource/permission/isolation budget cho executor?
- Có fallback không an toàn nếu parser/config fail?

### 39.5. Bước E — Viết finding có độ tin cậy rõ

Chỉ ra source, sink, nơi actor kiểm soát data, quyền runtime, evidence và ví dụ input **vô hại**. Tránh đòi thử đọc file chứa secrets hoặc truy cập mạng thật để chứng minh.

### 39.6. Bước F — Chốt fix và tests

Ưu tiên loại eval; nếu cần expression feature, giới hạn grammar và capabilities, thêm schema/unit/property tests và integration no-side-effect, auth/tenant, sink tests. Theo dõi waiver nếu chưa sửa được trong PR.

### 39.7. Bước G — Review đường lỗi và deployment

Một bản sửa có thể thêm catch fallback `eval` cho expression cũ, hoặc CI config dùng parser khác production. Kiểm cả “nếu validation/compile thất bại” và worker/deployed runtime.

## 40. Checklist code review — Find eval API

### 40.1. Phạm vi và phát hiện

1. Đã xác định tất cả untrusted entrypoints cho tính năng đang review?
2. Có inventory HTTP, queue, webhook, file, DB/stored input, LLM và plugin config?
3. Có tìm direct JavaScript `eval/Function` và Node `vm` không?
4. Có tìm Python `eval/exec/compile` và Python command/deserialization APIs không?
5. Có tìm Java scripting engines, SpEL/OGNL/MVEL/JEXL, reflection không?
6. Có tìm .NET scripting/`Expression.Compile` và dynamic loading không?
7. Có tìm OS shell/process invocation, `sh -c`/`shell=True` không?
8. Có tìm raw SQL/ORM strings và NoSQL operator objects không?
9. Có tìm dynamic template source và expression evaluators không?
10. Có tìm LDAP/XPath/regex DSL evaluation không?
11. Có tìm DOM HTML sinks và dynamic script URLs không?
12. Có tìm unsafe object deserialization/parser hooks không?
13. Có tìm LLM/tool-generated code/handler names không?
14. Có tìm aliases, indirect calls, method wrappers và dynamic properties không?
15. Có theo call sites của mỗi wrapper đến toàn bộ sources không?
16. Có kiểm stored input được dùng lại ở worker/cron/export service không?
17. Có kiểm dependencies/SDKs tạo internal interpreters không?
18. Có tách code đang chạy thật với comments/tests/dead code không?

### 40.2. Source-to-sink và trust boundary

19. Với mỗi sink, có biết chính xác argument nào chứa source hay command?
20. Có ghi actor kiểm soát input và mức quyền tương ứng?
21. Có biết data đi qua những transforms/decoding nào?
22. Có nơi parse một lần nhưng decode/evaluate lại sau validation không?
23. Có raw request tiếp tục được dùng thay validated DTO không?
24. Có nguồn data từ DB/queue nhưng vẫn untrusted ở time-of-use không?
25. Có kiểm user điều khiển nguyên grammar hay chỉ scalar literal?
26. Có kiểm input ảnh hưởng module/class/handler selection không?
27. Có kiểm trust level của plugin config và retrieved/LLM content không?
28. Có đọc implementation/behavior của eval wrapper, không dựa vào tên?
29. Có kiểm parser/interpreter version và runtime khác nhau không?
30. Có ghi reachability của code path từ endpoint/job/feature flag không?

### 40.3. Phòng vệ phù hợp với sink

31. Có thể xóa eval và thay bằng fixed operations không?
32. Nếu cần expression, có restricted grammar, typed AST, allowlisted nodes?
33. Có bounded expression length, nesting, nodes, CPU, memory và output?
34. Có cấm arbitrary function, attribute, method hoặc constructor access?
35. Có cấm/giới hạn dynamic imports và plugin paths từ input?
36. Với SQL, values có bound parameters không?
37. Với dynamic identifiers, có mapping enum→trusted SQL structure không?
38. Với NoSQL, có strict scalar/typed DSL thay raw query object không?
39. Với shell, có fixed executable + argv thay command string không?
40. Có kiểm argument injection với dash-leading values và option terminator?
41. Với template, có trusted template source + variable bindings không?
42. Với HTML/JS/CSS/URL, có contextual output encoding/sanitization đúng sink?
43. Với LDAP/XPath, có binding/escaping đúng grammar không?
44. Với regex, có engine/length/time/cost limits không?
45. Với deserialization, có data-only format và safe type constraints không?
46. Với LLM/tool, có server-owned registry và strict per-tool schema không?
47. Có actor/tenant/role authorization trước privileged side effects không?
48. Có sandbox/process isolation nếu thật sự chạy user code là tính năng?
49. Runtime có least privilege, no shared secrets, network/file restrictions không?
50. Unsupported security config hoặc invalid input có fail closed không?

### 40.4. Tests, triage và vận hành

51. Có unit tests valid/invalid type/enum/unknown fields/AST grammar không?
52. Có test negative input **không gọi interpreter/service** không?
53. Có tests với stored-rule input được worker thực thi về sau không?
54. Có repository integration test cho SQL/NoSQL query construction không?
55. Có process adapter tests cho argv/shell/timeout không?
56. Có browser tests khi data hiển thị trong DOM/HTML không?
57. Có cross-tenant authorization tests với input hợp schema không?
58. Có tests CPU/memory/resource limits trong sandbox không?
59. Có public-safe errors, không lộ raw source/stack/token/PII không?
60. Có regression SAST rule/waiver owner và expiry không?
61. Có đánh giá false positives/false negatives của lexical search và taint rule không?
62. Có ghi severity theo reachability, privilege và impact thực tế không?
63. Có evidence source→sink và remediation có thể tái kiểm không?
64. Có kiểm build/prod/worker runtime sử dụng cùng chính sách an toàn không?
65. Có review migration/backward compatibility không để eval fallback sống sót?
66. Có tài liệu/test cập nhật sau framework/runtime/library upgrade không?

**Cách sử dụng:** câu “đã tìm thấy eval và không thấy payload tấn công” không đủ để đánh dấu đạt. Mỗi điểm quan trọng cần có **file/function, dataflow, control và test assertion**. Không bắt buộc mọi ngôn ngữ trong bảng đều hiện diện ở một repository; đánh dấu phạm vi nào áp dụng.

## 41. Những ngộ nhận thường gặp

**“Không có literal `eval(` thì không có code injection.”** Sai. `Function`, VM, shell, template compiler, expression engines, dynamic loaders hoặc SQL/NoSQL queries có thể là sinks.

**“Thấy từ `evaluate` thì chắc chắn nguy hiểm.”** Sai. Một function tính toán kiểu cố định không nhất thiết đánh giá code source.

**“`eval` trusted literal và `eval(userInput)` có severity như nhau.”** Sai. Provenance và attacker control quyết định.

**“Escaping quotes là đủ để bảo vệ mọi evaluator.”** Không. Mỗi language/grammar khác nhau; tốt nhất tách data khỏi code syntax.

**“Một regex blacklist keyword sẽ tạo sandbox.”** Không. Full programming languages có nhiều cách biểu diễn và semantics, khó giới hạn bằng denylist.

**“Dùng `new Function` thay `eval` là fix.”** Không. Nó vẫn compile dynamic JavaScript source.

**“Dùng Node `vm` là chạy untrusted code an toàn tuyệt đối.”** Không. Isolation/resource boundaries cần được thiết kế và kiểm chứng.

**“`eval(source, {"__builtins__": {}})` là Python sandbox.”** Không nên coi đó là bảo đảm cách ly.

**“`ast.literal_eval` tương đương `eval`.”** Không. Nó giới hạn literals, nhưng vẫn có resource/size concerns.

**“`ast.parse` có nghĩa dữ liệu đã được thực thi.”** Sai. Parse tạo AST; execution phát sinh khi code dùng AST/evaluator/compile path sau đó.

**“SQL parameterization đủ cho dynamic table/column names.”** Không. Identifiers/directions cần mapping/query builder riêng.

**“`shell=False` chắc chắn không còn argument injection.”** Sai. Tool có thể diễn giải dash-leading argv là options; path/permissions vẫn cần kiểm.

**“Template autoescape chống SSTI khi source do user cung cấp.”** Không. Autoescape chủ yếu bảo vệ data trong output, không giới hạn template grammar.

**“JSON.parse là code execution.”** Không. Nó parse JSON data; rủi ro có thể nằm ở bước dùng object sau đó.

**“Regex pattern do user nhập tự dẫn tới RCE.”** Thông thường regex ảnh hưởng matching/CPU tùy engine, không tự thành mã OS.

**“Admin nhập rule nên trusted tuyệt đối.”** Tenant admin không mặc nhiên có quyền trên shared host/tenant khác.

**“Stored string từ database an toàn hơn HTTP body.”** Không nếu user từng ghi string đó và worker về sau thực thi.

**“SAST không báo lỗi nghĩa đã an toàn.”** Không. Wrappers, reflection, storage/queue và interpreter config có thể không được model.

**“Grep tìm eval thì có thể tự chốt RCE.”** Không. Phải kiểm source control, reachability, grammar và runtime privilege.

**“Cách sửa là chỉ thêm timeout.”** Timeout không ngăn code đã có quyền đọc file, gửi network hoặc thao tác DB trước khi dừng.

**“Một schema hợp lệ chứng minh tool call được phép.”** Không. Cần actor/resource authorization và user intent/approval.

**“Bỏ raw eval nhưng để fallback cho legacy rules cũng ổn.”** Không nếu fallback vẫn chạy untrusted source dưới quyền worker.

**“Test status 422 nghĩa không có side effects.”** Không. Phải kiểm DB/outbox/process state.

**“Kết luận theo privilege của môi trường dev là đủ.”** Không. Production/CI/worker có secrets, roles và network khác.

**“Review chỉ cần những dòng code thay đổi.”** Không. Wrapper/caller/consumer cũ và stored data paths có thể ảnh hưởng security goal.

## 42. Bài tập thực hành

### Bài 1 — Phân loại direct eval và wrapper

Cho:

~~~javascript
const output = eval(req.body.expression);
function calculateDiscount(a, b) { return a * b; }
function compileRule(text) { return new Function("record", text); }
~~~

**Yêu cầu:** xác định các sinks thật, source và false positive; giải thích vì sao tên hàm không đủ.

### Bài 2 — Alias và dynamic dispatch

Một module alias `eval` thành `run` rồi gọi `run(sourceFromDb)`.

**Yêu cầu:** lập đường truy vết từ HTTP ghi DB đến worker đọc DB; đề xuất AST/symbol search thay lexical grep.

### Bài 3 — Python eval

Một endpoint cho nhập `"a+b*2"` rồi chạy `eval(source)`.

**Yêu cầu:** thay bằng typed operation hoặc bounded AST evaluator; liệt kê node types được phép và tests reject `Call`, `Attribute`, `Subscript`.

### Bài 4 — Python ast.literal_eval

Một hệ thống dùng `ast.literal_eval` để parse input rất dài.

**Yêu cầu:** phân biệt nó với full eval, thêm size/nesting/resource bounds và xác định khi nào nên dùng JSON data contract.

### Bài 5 — Node.js VM

Một service chạy user scripts trong `vm.runInNewContext`, truyền vào objects chứa DB client.

**Yêu cầu:** xác định trust boundary và khả năng bị expose, đề xuất process/container isolation hoặc xóa arbitrary code feature.

### Bài 6 — Template source

Một controller gọi `render_template_string(request.body.template)`.

**Yêu cầu:** xác định SSTI boundary, chuyển sang trusted templates/bindings và test output HTML.

### Bài 7 — SQL dynamic ORDER BY

API cho `sort_field` đến từ query string và ghép vào `ORDER BY`.

**Yêu cầu:** xây enum mapping trusted columns/directions, giữ values parameterized, viết repository test capture SQL.

### Bài 8 — NoSQL operator

Username đáng lẽ là string nhưng client gửi object với operator.

**Yêu cầu:** thiết kế strict schema, fixed operator structure, tenant scope và negative tests.

### Bài 9 — OS command

Một exporter dùng `child_process.exec("report --format " + fmt)`.

**Yêu cầu:** dùng enum-to-argv mapping; kiểm `shell=False` hoặc API equivalent, leading dash/option handling và tool timeout.

### Bài 10 — Java expression engine

Một app nhận SpEL expression từ tenant admin để chọn field của invoice.

**Yêu cầu:** thu hẹp thành typed field selector/DSL, định nghĩa read-only field allowlist và role/tenant policy.

### Bài 11 — Reflection và plugin loader

Plugin name lấy từ webhook và chuyển thành dynamic class/module path.

**Yêu cầu:** xác định source trust, dùng server registry và verified plugin artifacts, reject unknown names.

### Bài 12 — Unsafe deserialization

Queue consumer dùng Python pickle để dựng object do producer khác gửi.

**Yêu cầu:** thiết kế data-only envelope/DTO, schema versioning và fail-closed behavior trước khi tạo objects.

### Bài 13 — LLM tool output

Một LLM đề xuất `tool="delete_record"` với ID thuộc tenant khác.

**Yêu cầu:** phân biệt JSON schema pass với actor authorization và approval policy, không dynamic import arbitrary tool.

### Bài 14 — Semgrep rule

Viết rule candidates cho `eval`/`Function`, sau đó liệt kê ít nhất năm false positives/false negatives và cách triage thủ công.

### Bài 15 — Dataflow qua stored rule

Tenant admin lưu rule source; worker chạy theo lịch.

**Yêu cầu:** vẽ source→DB→worker→sink, xác định quyền mỗi giai đoạn, đề xuất migration sang typed DSL.

### Bài 16 — Review một PR

PR chỉ thêm `runRule(expression)` nhưng implementation cũ của wrapper dùng `exec`.

**Yêu cầu:** xác định call chain, tests cần có và mức chắc chắn của finding khi chưa có runtime evidence.

### Bài 17 — SQL-safe nhưng vẫn XSS

Ứng dụng bind SQL parameters đúng, rồi render tên rule bằng `innerHTML`.

**Yêu cầu:** giải thích vì sao input validation/SQL binding không bảo vệ DOM sink, sửa bằng text binding/sanitizer phù hợp.

### Bài 18 — Regression và CI

Một team đã xóa `new Function` nhưng cho phép `legacyEvalFallback` khi parse DSL thất bại.

**Yêu cầu:** lập negative tests và SAST rule để không cho fallback tái xuất, bao gồm worker đường legacy.

### Bài 19 — Scoring finding

So sánh trusted build script dùng literal eval, browser UI dùng DOM HTML sink và multi-tenant worker chạy user expression.

**Yêu cầu:** chấm theo attacker control, reachability, runtime quyền và impact thay vì tên API.

### Bài 20 — End-to-end case study

Thiết kế bộ tests cho rule engine gồm strict schema, AST grammar limits, tenant isolation, unknown actions, stored input reparse, retry/idempotency và không còn dynamic code source.

**Yêu cầu:** nêu rõ test thuộc unit/service/repository/HTTP/worker/CI level nào và assertions cụ thể.

## 43. Tổng kết

**Find eval API** không chỉ là tìm chuỗi `eval(` trong code. Đây là một quy trình **inventory ngôn ngữ diễn giải, tìm sink, truy nguồn input qua transformations/wrappers/storage, kiểm quyền runtime và xác minh data có thể trở thành executable syntax hay không**. JavaScript/Python dynamic evaluation, Java/.NET expression engines, shell commands, templates, SQL/NoSQL/LDAP/XPath, regex, object deserializers, dynamic loaders và LLM-generated tools đều cần xem xét trong những hệ thống phù hợp.

Thực hành hiệu quả kết hợp **lexical search → AST/call graph → taint analysis → manual triage → tests**. Một match có thể là false positive; ngược lại, không có match vẫn có thể có stored/indirect execution path. Findings cần có source, sink, actor, dataflow, interpreter grammar, quyền, evidence, mức chắc chắn và remediation phù hợp.

Nguyên tắc khắc phục ưu tiên là **không diễn giải chuỗi user-controlled như mã nguồn**. Thay bằng **fixed operation registry, typed/allowlisted DSL, parameterized queries, safe argv, trusted template bindings và authorization theo actor/tenant/resource**. Nếu chạy user code thực sự là sản phẩm, nó cần kiến trúc sandbox/isolation, resource limits và quyền tối thiểu được kiểm chứng như một hệ thống thực thi riêng. Tests phải chứng minh input sai bị reject **trước mọi privileged side effect**, và worker/queue/legacy paths không còn fallback nguy hiểm.

Đối với module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, tư duy xuyên suốt là: **dữ liệu chưa tin cậy phải được giữ làm dữ liệu; nơi nào chương trình chuyển nó thành cú pháp hoặc quyền thực thi, nơi đó phải được tìm ra, giải thích và kiểm chứng bằng defense theo đúng ngữ cảnh**.
