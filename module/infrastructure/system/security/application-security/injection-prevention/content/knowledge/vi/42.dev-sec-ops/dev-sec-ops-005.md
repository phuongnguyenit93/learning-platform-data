# Security lint: phát hiện và ngăn tái xuất hiện injection trong DevSecOps

## 1. Security lint là gì và giải quyết vấn đề nào?

**Security lint** là việc áp dụng các quy tắc phân tích mã, cấu hình và cách sử dụng API nhằm phát hiện sớm **mẫu lập trình có rủi ro bảo mật** trong editor, pre-commit, pull request (PR) và pipeline CI/CD. Nó mở rộng tư duy của lint thông thường — vốn hay kiểm tra style, lỗi cú pháp và những pattern dễ gây bug — sang **rủi ro về trust boundary, sink nguy hiểm và thiếu cơ chế phòng vệ**.

Ví dụ, một bộ lint có thể cảnh báo khi lập trình viên viết:

~~~python
# Không an toàn: input được nối vào cú pháp truy vấn.
sql = "SELECT id FROM invoices WHERE owner = '" + request.args["owner"] + "'"
cursor.execute(sql)
~~~

Hoặc khi tạo shell command từ input:

~~~javascript
// Không an toàn: giá trị có thể trở thành một phần shell syntax.
exec("report-tool --format " + req.body.format);
~~~

Trong hai trường hợp, điểm cần sửa không phải khoảng trắng hay kiểu đặt tên biến. Vấn đề là **dữ liệu chưa tin cậy đi vào cú pháp mà SQL engine hoặc shell sẽ diễn giải**.

Security lint tốt giúp nhóm phát hiện những mẫu như vậy **trước khi merge**, giải thích vì sao đáng lo, đề xuất API an toàn, đồng thời cho phép reviewer xem xét ngữ cảnh và tránh đổ hàng trăm cảnh báo không hữu ích lên nhà phát triển.

Bài **“Security lint”** thuộc chương **“DevSecOps”** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Phạm vi module tập trung vào injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng tham số hóa, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Trong bài này, trọng tâm là **biến kiến thức chống injection thành kiểm tra lặp lại được trong vòng đời phát triển phần mềm**.

### Mục tiêu học tập

Sau khi học, bạn có thể:

1. Giải thích điểm giống và khác giữa security lint, SAST, taint analysis, dependency scan, secret scan, DAST và kiểm thử runtime.
2. Chọn những rule có tín hiệu tốt cho SQL/NoSQL, shell, template, XSS, path, header và dynamic code execution.
3. Hiểu **source → transform → sink**, kể cả trường hợp input được lưu vào database/queue rồi mới diễn giải.
4. Viết một rule kiểm tra ứng dụng hoặc cấu hình theo công cụ phù hợp.
5. Thiết kế test cases cho rule: positive, negative, tainted, sanitized, safe-by-construction và false positive.
6. Kết hợp security lint với pull request, code review, CI/CD và nhịp nâng cấp rule/tool.
7. Phân loại cảnh báo theo reachability, attacker control, sink capability và quyền runtime thay vì tên API đơn lẻ.
8. Quản lý baseline, suppression, waiver, thời hạn ngoại lệ và người chịu trách nhiệm.
9. Hiểu giới hạn của static scanning khi gặp reflection, wrapper, stored data, framework dynamic behavior hoặc LLM tool execution.
10. Đưa ra kế hoạch triển khai thực tế, đo hiệu quả và xây checklist nghiệm thu.

### Một nguyên tắc quan trọng

> **Security lint là lớp phát hiện và ngăn tái phát, không phải chứng nhận rằng ứng dụng đã miễn nhiễm injection.** Một rule cần xác định đúng ranh giới data/code; kết luận cuối vẫn phụ thuộc vào các controls, runtime và bằng chứng.

## 2. Đặt security lint trong chuỗi DevSecOps

Một quy trình phát triển có nhiều thời điểm có thể kiểm lỗi:

~~~mermaid
flowchart LR
    A["Developer/editor"] --> B["Local lint"]
    B --> C["Commit / PR"]
    C --> D["Security lint + SAST"]
    D --> E["Review / triage"]
    E --> F["Build + tests"]
    F --> G["Staging security checks"]
    G --> H["Release"]
    H --> I["Runtime monitoring"]
    I -. "Rules + regressions" .-> B
~~~

Security lint có giá trị khi nó **rẻ, nhanh và có khả năng sửa được ngay trong PR**. Nhưng những vấn đề cần HTTP parser/proxy thực, live browser, quyền DB hoặc sự phối hợp nhiều services sẽ cần kiểm thử ở tầng khác.

### 2.1. Shift left không có nghĩa bỏ security testing về sau

Phát hiện sớm giảm chi phí sửa. Tuy nhiên static lint không trực tiếp chứng minh:

- Query driver thực sự bind tham số đúng.
- Shell không diễn giải những arguments thành flags nguy hiểm.
- Browser/renderer có cấu hình output encoding và CSP phù hợp.
- Reverse proxy và backend thống nhất HTTP framing.
- Authorization ngăn truy cập cross-tenant.
- LLM tool executor không chạy một action trái quyền.
- Deployment sử dụng đúng configs, credentials và phiên bản thư viện.

Những điều này cần **unit/integration/security tests và runtime policies**.

### 2.2. Lint nên phản hồi hữu ích ngay ở nơi lập trình viên sửa

Một cảnh báo tốt có:

- Vị trí file/function và đoạn code gây rủi ro.
- Tên ngắn của security rule.
- Mô tả **input đi vào sink nào**.
- Cách sửa dùng API an toàn hoặc giới hạn grammar.
- Liên kết tài liệu nội bộ/triage guidance.
- Độ chắc chắn (confirmed path/candidate) và severity phù hợp.

Thông báo “Security violation” không có giải thích sẽ dễ bị tắt hoặc bỏ qua.

## 3. Phân biệt security lint với các kỹ thuật khác

| Kỹ thuật | Kiểm cái gì? | Thế mạnh | Giới hạn |
| --- | --- | --- | --- |
| Lint truyền thống | Style, pattern lỗi phổ biến | Nhanh, chạy editor | Không chuyên trust boundary |
| Security lint | Anti-pattern/API/config rủi ro | PR feedback sớm | Có thể ít ngữ cảnh |
| SAST | Static code security analysis | AST/call graph/taint rộng hơn | False positives/negatives, modeling |
| Taint analysis | Dòng dữ liệu từ source tới sink | Phát hiện injection theo context | Khó với dynamic/stored flows |
| Secret scanning | Secret/token bị commit | Ngăn credential leak | Không tìm SQLi/XSS trực tiếp |
| SCA/dependency scan | Lỗ hổng và license dependencies | Giúp quản lý version/rủi ro supply chain | Không xem app dùng API sai |
| IaC/config scan | Config cloud/container/infra | Phát hiện quyền/cấu hình rủi ro | Không chứng minh dataflow của app |
| DAST | Behavior của app đang chạy | Thấy lỗi ở exposed endpoints | Coverage hạn chế, môi trường ảnh hưởng |
| Fuzzing | Input variants/cases bất thường | Bắt parser/runtime bugs | Chi phí, oracle khó, cần sandbox |
| Code review | Ý định, business policy, context | Đánh giá workflow và trust | Không mở rộng vô hạn |
| Runtime monitoring | Exploit attempts/effects | Phát hiện ở deployment thật | Có thể quá muộn sau tác động |

Security lint thường là **một nhóm rules chạy trên static representation**. Một số công cụ lint có AST/taint; một số công cụ SAST cũng có thể chạy nhẹ như lint. **Tên gọi không tạo ranh giới cứng**: hãy xem mức phân tích, loại evidence và phạm vi thực sự của tool.

### 3.1. Tránh thuật ngữ “linter tự chứng minh exploitable”

Một lexical pattern phát hiện `eval` mới là **candidate**. Để kết luận khả năng khai thác, cần xem user control, reachability, guardrails và quyền interpreter.

### 3.2. Linter có thể chứng minh một invariant rất hẹp

Ví dụ một rule AST hoặc type-aware check có thể chứng minh **trong những file được phân tích** không có lời gọi `eval` trực tiếp. Điều đó không chứng minh không có dynamic code execution qua alias, plugins hoặc external libraries.

### 3.3. Lớp phát hiện và lớp bảo vệ tách nhau

Rule “cấm concat SQL” giúp tránh bug mới; **prepared statement thực sự** mới là runtime protection. Rule “cấm child_process.exec trên request field” giúp phát hiện; **fixed executable + argv** mới giảm việc shell hiểu dữ liệu như lệnh.

## 4. Nguồn, biến đổi, sink và sanitizer

Security lint cần một mô hình dữ liệu tối thiểu:

~~~mermaid
flowchart TD
    A["Untrusted source"] --> B["Assignment / transform"]
    B --> C{"Guard or safe construction?"}
    C -->|No| D["Execution / query / render sink"]
    C -->|Yes| E["Typed data + constrained API"]
    D --> F["Potential injection impact"]
    E --> G["Behavior constrained by grammar"]
    H["Security lint"] -. "Model source" .-> A
    H -. "Trace transformations" .-> B
    H -. "Recognize sink" .-> D
    H -. "Validate safety assumptions" .-> C
~~~

- **Source:** HTTP body/query/header, webhook, file upload, database record do user kiểm soát, queued event, third-party API, search content hoặc model output.
- **Transform:** decode, concat, interpolation, cast, JSON parse, mapping, storage, sanitize, replace hoặc render.
- **Sink:** hàm diễn giải input thành SQL/command/template/HTML/JS/LDAP/XPath/regex hoặc hành động có quyền.
- **Guard/control:** strict schema, bound parameters, allowlist, safe API, output encoding đúng context, actor authorization, isolation.

### 4.1. Biến đổi không nhất thiết giảm mức untrusted

Ví dụ:

~~~javascript
const raw = req.query.username;
const normalized = raw.trim().toLowerCase();
const sql = "SELECT * FROM users WHERE name='" + normalized + "'";
~~~

`trim` và `toLowerCase` **không tách** data khỏi SQL grammar. Một taint analyzer tốt tiếp tục coi `normalized` là tainted cho mục tiêu SQL.

### 4.2. Một sanitizer chỉ an toàn với sink được thiết kế

HTML encoding không đúng cho SQL parameterization. SQL escaping không phù hợp shell. Regex escaping không sửa việc user chọn arbitrary file path. Linter cần context-aware modeling hoặc ưu tiên nhận diện **safe APIs có semantics rõ**.

### 4.3. Stored/second-order taint

Một input có thể được lưu dạng chuỗi trong DB hôm nay rồi chuyển vào template compiler hoặc query builder ngày mai. Rule nội hàm một function có thể không thấy flow xuyên transactions/services. Với các đường này, thêm integration tests và review entrypoint/consumer.

### 4.4. Phân biệt “được parse thành dữ liệu” và “được thực thi”

`JSON.parse` thường chỉ parse data, không tự chạy JS. Nhưng nếu object đó được chuyển thẳng vào NoSQL filter hoặc dynamic dispatcher, nguy cơ nằm **ở sink sau parsing**.

## 5. Chọn scope rule theo rủi ro injection

Không nên khởi động bằng một rule “cấm mọi thứ nguy hiểm” quá rộng. Bắt đầu từ các sink có tác động rõ và có cách sửa trực tiếp.

| Nhóm | Dấu hiệu đáng tìm | Hướng xử lý |
| --- | --- | --- |
| SQL/ORM raw | SQL string concat/template literal chứa input | Placeholder binding/typed query builder |
| Dynamic SQL structure | User chọn `ORDER BY`/table/column raw | Allowlist map identifier/direction |
| NoSQL | Request object làm query/operator/filter | Strict schema + code-owned query |
| OS command | Shell string hoặc `shell=True` | Fixed binary + argv |
| Argument injection | User-controlled argv bắt đầu bằng `-` | Enum flags, option terminator nếu hỗ trợ |
| Template/SSTI | User text thành template source | Trusted template + data bindings |
| XSS/DOM | `innerHTML`/raw HTML từ input | `textContent`, contextual encoding |
| Header/CRLF | Raw value vào header text | Response APIs + field-specific policy |
| Path/file | User path vào open/read/write | Resource ID + trusted root/handle |
| Regex/ReDoS | Arbitrary user regex | Literal search hoặc bounded engine |
| Eval/dynamic code | `eval`/`exec`/`Function`/VM | Remove eval, typed DSL |
| LDAP/XPath | User fragment vào filter/query syntax | Binding/context escaping |
| Unsafe deserialization | Untrusted object stream/unsafe loader | Data-only format + type allowlist |
| Prompt/tool injection | LLM text thành tool name/command | Fixed registry + auth/approval |

### 5.1. Mức ưu tiên theo product

Một API public nhận user filters có thể cần rules SQL/NoSQL trước; một notification system có templates lại cần SSTI/XSS; một platform tự động hóa cần command/dynamic tool/LLM rules. Hãy **ưu tiên những đường thực sự tồn tại** thay vì scan tất cả ngôn ngữ bất kể codebase.

### 5.2. Rule có cách sửa rõ ưu tiên hơn rule mơ hồ

Ví dụ cảnh báo “Không ghép dữ liệu vào SQL, dùng binding” thường dễ sửa hơn “Possible injection somewhere near execute()” không có dataflow.

### 5.3. Không bắt mọi occurrence chỉ vì tên hàm

Một hàm có tên `execute` có thể là fixed SQL prepared statement, while `processRule` có thể gọi `eval` bên trong. Mô hình symbols, implementation và call sites, không dựa hoàn toàn vào tên.

## 6. Ba cấp độ rules và đánh đổi

### 6.1. Level A — Lexical rule

Tìm text bằng regex hoặc keyword.

~~~bash
# Chỉ đọc mã trong repository được phép.
rg -n --hidden -g '!node_modules' -g '!dist' \
  '\beval\s*\(|\bshell\s*=\s*True|new\s+Function\s*\(' .
~~~

**Ưu:** nhanh, dễ tạo. **Nhược:** comments, strings, multiline, aliases, shadowing và call semantics có thể gây false positives/negatives.

### 6.2. Level B — AST/symbol rule

Phân tích cấu trúc cú pháp, phân biệt `CallExpression`, `MemberExpression`, function calls, imports, arguments. Có thể nhận ra API `child_process.exec` khác helper `db.exec`.

**Ưu:** precision tốt hơn lexical. **Nhược:** AST vẫn không tự biết untrusted flow xuyên modules hoặc DB.

### 6.3. Level C — Dataflow/taint rule

Định nghĩa sources, sinks, propagation và sanitizers. Cố tìm đường `req.body.x → helper → template string → sql.execute`.

**Ưu:** gần với root cause injection. **Nhược:** cần modeling đúng framework, wrappers, dynamic behavior, sanitizers và thường có chi phí cao hơn.

### 6.4. Dùng nhiều cấp độ một cách có chủ đích

Một linter rule cho **direct `eval`** phù hợp như cảnh báo nhanh; taint analysis giúp nâng độ tin cậy với raw user input; unit/integration security tests khẳng định behavior. Không thay một cấp bằng cấp khác khi cần coverage.

## 7. Rule design: contract trước khi viết pattern

Trước khi viết rule, hãy định nghĩa:

~~~text
Rule ID       : INJ-JS-DYNAMIC-EVAL-001
Goal          : Phát hiện JS source được chạy động
Languages     : JavaScript, TypeScript
Source class  : Request, stored user rules, tool output
Sink class    : eval / Function constructor / VM
Trigger       : Direct sink candidate hoặc tainted source-to-sink
Safe example  : Typed operation registry
Action        : Review/replace code execution
Severity      : Context-dependent
Owner         : Application security + affected team
Tests         : Positive, negative, aliases, wrapper, role cases
Exception     : Documented with owner/expiry
~~~

### 7.1. Trigger và finding là hai thứ khác nhau

Một AST match phát hiện `new Function(source)` có thể mở một review bắt buộc. Nhưng report không nên tự viết “attacker có quyền RCE” nếu chưa xác minh source và runtime privileges.

### 7.2. Định nghĩa phạm vi rõ

Một rule chỉ chạy ở `src/**/*.ts` không phát hiện code trong jobs/workers/scripts. Nó cũng không bao phủ thư viện native hoặc generated production bundles. Phạm vi lint phải được ghi nhận trong policy.

### 7.3. Safe-by-construction cases phải nằm trong test suite

Nếu rule flag mọi `cursor.execute`, sẽ báo nhầm cả prepared statements. Hãy có ví dụ an toàn:

~~~python
cursor.execute(
    "SELECT id FROM invoices WHERE owner_id = %s",
    (owner_id,),
)
~~~

Mỗi lần cải thiện rule cần kiểm nó **không tăng noise quá mức** ở những mẫu an toàn mà nhóm đang dùng.

## 8. Severity, confidence và remediation priority

Một alert nên có ít nhất ba trục riêng:

1. **Severity/impact:** nếu flow bị khai thác, hậu quả gì?
2. **Confidence:** tool có đủ evidence rằng flow này nguy hiểm hay chỉ là candidate?
3. **Priority:** cần sửa lúc nào theo reachability, exposure, business risk và policy?

| Ví dụ | Evidence | Cách triage |
| --- | --- | --- |
| Public request → raw SQL concat | Strong source-to-sink | Ưu tiên cao |
| `new Function` với expression literal nội bộ | Sink candidate | Review, không tự gọi exploitable |
| `innerHTML` với hardcoded markup | Sink candidate, context | Kiểm fixed/trusted source và browser |
| Shell command từ file path đã normalize | Incomplete safety | Kiểm flags, executable, actor |
| User-provided regex rất dài | Potential ReDoS | Kiểm engine, input size và timeouts |
| `yaml.safe_load` với strict schema | Safe pattern candidate | Không xem như unsafe loader |
| LLM tool name → fixed registry | Constrained dispatch | Kiểm authorization sau lookup |

### 8.1. Không quy mọi injection thành RCE

SQLi có thể gây đọc/sửa dữ liệu, XSS ảnh hưởng browser context, ReDoS gây quá tải CPU, prompt injection có thể dẫn tới action sai nếu executor không chặn. Tác động **phụ thuộc quyền và sink**, không tự động giống nhau.

### 8.2. Confidence phải có mô tả

Ví dụ `HIGH_CONFIDENCE` nếu analyzer theo được `req.query.x` đến `db.execute("..." + x)` mà không có binding. `LOW_CONFIDENCE` nếu chỉ thấy `execute(variable)` không biết origin/driver.

### 8.3. Không dùng một con số máy móc thay threat model

Một internal-only admin flow có thể vẫn rủi ro nếu user admin chỉ thuộc tenant A trong shared service. Một public feature không chứa secrets/side effects có impact khác. Review có căn cứ về actor/permissions.

## 9. Phân biệt security lint của ứng dụng với lint cấu hình

Security lint có thể kiểm cả **application code** lẫn **configuration**:

- Rules cho SQL, shell, template, DOM và dynamic code sinks.
- Rules cho web framework middleware: missing security headers, raw CORS reflection, `trust proxy` thiếu boundary.
- IaC cho container privileges/network ingress/egress.
- CI YAML: pull-request workflows có secrets hoặc lệnh không được kiểm.
- LLM tool registry/config: arbitrary executor exposed, unknown permission policy.
- Dependency configuration: unsafe parser settings, disabled security checks.

### 9.1. Lỗi cấu hình có thể làm injection nghiêm trọng hơn

Một command injection trong process ít quyền không có network khác với process chạy privileged và mount secrets. IaC/config lint có thể phát hiện điều kiện làm tăng blast radius.

### 9.2. Tránh “linter config” quá tin cậy

Một IaC rule phát hiện `privileged: true` không nói app có injection; ngược lại security lint không phát hiện privileged workloads không chứng minh runtime an toàn.

### 9.3. DevSecOps liên kết hai luồng review

Khi phát hiện unsafe eval/shell, kiểm đồng thời **code path** và **runtime quyền**. Hướng sửa thường gồm thay safe API cộng với least privilege/quotas; không chỉ tắt cảnh báo.

## 10. Developer experience: feedback sớm và hướng sửa rõ

Bộ lint không có khả năng duy trì nếu mỗi PR phát ra hàng nghìn cảnh báo chưa triage. Cần tối ưu tín hiệu và cách nhà phát triển nhận phản hồi.

### 10.1. Trong IDE/pre-commit

Chạy nhanh những rules có tín hiệu cao như direct `eval`, unsafe deserialization, obvious SQL concatenation hoặc lệnh shell từ raw strings. Không nên ép developer chờ full repository interprocedural analysis cho mỗi lần save.

### 10.2. Trong PR

Chạy rules theo changed files/paths và một tập full scan có chi phí phù hợp. Đánh dấu **new findings** so với baseline và cung cấp remediation hints.

### 10.3. Trong scheduled scans

Một full repository scan định kỳ phát hiện vấn đề bị lỡ do change-based scope, nâng rules, dependency behavior hoặc stale waivers.

### 10.4. Chỉ báo chất lượng của rule

- Bao nhiêu findings được reviewer xác nhận?
- Bao nhiêu findings được sửa thay vì suppress?
- Rule có bỏ sót known unsafe fixtures không?
- Review có mất nhiều thời gian phân tích false positives không?
- Có regression issue cùng pattern tái diễn không?
- Rule có áp dụng đúng teams/services hay bị skip?

Một bộ rule ít nhưng đáng tin, có owner, tests và hướng sửa thường hiệu quả hơn tập rule rộng nhưng không ai đọc.


## 11. Semgrep: phát hiện trực tiếp các eval APIs

Semgrep là ví dụ về công cụ có thể định nghĩa rules dựa trên cú pháp và trong một số trường hợp theo luồng taint. Quy tắc dưới đây minh họa cách tìm **candidate** cho JavaScript/TypeScript:

~~~yaml
rules:
  - id: injection-review-dynamic-js
    languages: [javascript, typescript]
    severity: WARNING
    message: "Review dynamic JavaScript execution; prefer typed operations."
    pattern-either:
      - pattern: eval(...)
      - pattern: new Function(...)
      - pattern: Function(...)
~~~

Mục tiêu ở đây là nhắc reviewer kiểm những chỗ **source text có thể bị thực thi**. Đây chưa phải bằng chứng attacker điều khiển source.

### 11.1. Ví dụ input rule nên flag

~~~javascript
// Candidate rõ: source được biên dịch ở runtime.
const compute = new Function("x", rawExpression);
const result = compute(3);
~~~

### 11.2. Ví dụ có thể báo nhưng chưa đủ kết luận

~~~javascript
const internal = eval("2 + 2");
~~~

Trên phương diện code quality, có thể thay bằng biểu thức thường. Nhưng để triage bảo mật, `internal` là literal chứ không thể hiện đường input do client điều khiển.

### 11.3. Ví dụ dễ bị bỏ sót

~~~javascript
const evaluator = Function;
const fn = evaluator(untrustedBody);
~~~

Rule tìm `new Function(...)` có thể không theo aliases. Để tăng coverage, cần symbol/call graph analysis, rule cho wrappers và review code động.

### 11.4. Đừng coi rule minh họa là cấu hình production đã kiểm chứng

Cú pháp rule, khả năng giải quyết aliases và engines có thể khác theo phiên bản Semgrep; cần pin tool version, kiểm với fixtures thật và bổ sung framework-specific sources/sinks. **Không nói “đã chống RCE” chỉ nhờ rule này.**

## 12. Semgrep: taint rule cho Express → eval

Taint mode có thể mô hình hóa một source là field request, sink là API thực thi code.

~~~yaml
rules:
  - id: injection-express-input-to-eval
    languages: [javascript]
    severity: ERROR
    message: "Untrusted Express input may reach a JavaScript evaluator."
    mode: taint
    pattern-sources:
      - pattern: req.body.$FIELD
      - pattern: req.query.$FIELD
    pattern-sinks:
      - pattern: eval(...)
      - pattern: new Function(...)
~~~

### 12.1. Luồng cần bị phát hiện

~~~javascript
app.post("/rules/preview", (req, res) => {
  const expression = req.body.expression;
  const result = eval(expression);
  res.json({ result });
});
~~~

Input `req.body.expression` được chuyển đến `eval`; đây là một đường source-to-sink có rủi ro rõ. Dù có thêm length limit, khả năng thực thi JavaScript source vẫn tồn tại.

### 12.2. Cách xử lý tốt hơn

Nếu business chỉ cho phép cộng/trừ/nhân, API nên nhận enum và arguments có type. Nếu business cần expression phức tạp, dùng parser/AST evaluator chỉ cho phép grammar đã xác định, giới hạn depth, operations và resource budgets. Không dùng regex cấm vài chữ rồi gọi `eval`.

### 12.3. Vì sao rule này có thể bỏ sót?

Nó chưa biết:

- Express request alias/destructuring.
- Input có đường dẫn `req.body` khác một field trực tiếp.
- Raw query ở middleware custom.
- Stored expression từ database.
- Queue consumer hoặc webhook payload.
- Call qua wrapper hoặc dynamic property.
- Context sanitizer/validator nào đã được ứng dụng thật sự triển khai.

Mọi rule taint là **một mô hình**; hãy liên tục kiểm bằng fixtures và incident patterns của hệ thống.

### 12.4. Không chỉ khai báo một function là “sanitizer”

Một function tên `sanitizeExpression` có thể chỉ làm `replace(";", "")`, không đủ bảo vệ general-purpose interpreter. Trước khi model một function làm taint sanitizer, cần chứng minh **output không thể biểu diễn syntax nguy hiểm đối với sink cụ thể**.

## 13. ESLint: cấm eval-like APIs trong JavaScript

ESLint có các rules cơ bản giúp cấm direct code-evaluation patterns. Ví dụ **flat config cho file JavaScript**:

~~~javascript
// eslint.config.mjs
export default [
  {
    files: ["**/*.js", "**/*.mjs", "**/*.cjs"],
    rules: {
      "no-eval": "error",
      "no-implied-eval": "error",
      "no-new-func": "error",
      "no-script-url": "error",
    },
  },
];
~~~

### 13.1. Mục tiêu mỗi rule

| Rule | Dạng vấn đề nên tìm |
| --- | --- |
| `no-eval` | Lời gọi eval trực tiếp |
| `no-implied-eval` | Các API nhận source string có thể dẫn tới eval-like behavior |
| `no-new-func` | Function constructor từ source strings |
| `no-script-url` | Một số JavaScript URL strings |

Các rules này **giảm diện tích bề mặt** nhưng không thay taint analysis. Chúng không chứng minh không có shell/SQL/template injection, dynamic loaders hay unsafe DOM usage.

### 13.2. TypeScript cần cấu hình parser phù hợp

`files` của ví dụ chỉ match JavaScript. Để kiểm TypeScript, cần parser/config của stack tương ứng; không chỉ thêm `*.ts` rồi giả định ESLint hiểu mọi cú pháp. Type-aware rules cũng cần project setup riêng theo tool version.

### 13.3. Khi codebase có trusted eval use case

Build tooling hoặc rule engine đặc biệt có thể dùng eval có chủ ý. Ngoại lệ phải scope đúng function/file, có owner, lý do, threat model và tests; tránh tắt rule trên toàn bộ project.

### 13.4. Không “sửa linter” bằng đổi tên API

Thay `eval(...)` thành `Function(...)`, dynamic import hoặc shell command để thoát lint **không sửa root cause**. Nếu product không cần code execution, giải pháp là loại khả năng user nhập source tùy ý.

## 14. Python Bandit và các dấu hiệu có giá trị

Bandit là một ví dụ công cụ kiểm anti-pattern bảo mật trong mã Python. Những nhóm kiểm thường hữu ích khi audit injection:

- `eval` và một số dynamic execution patterns.
- `subprocess` với shell involvement.
- `os.system` và process invocation.
- Unsafe deserialization hoặc YAML loader configurations.
- Cách dựng SQL query bằng string interpolation.
- Một số use case của assert/hardcoded credentials, liên quan các rủi ro khác.

Các ID rule cụ thể và semantics có thể thay đổi theo phiên bản; **xác minh output phiên bản đang dùng**, không lấy danh sách này làm rule contract.

### 14.1. Ví dụ tìm anti-pattern

~~~python
import subprocess

def render_report(raw_format: str):
    # ANTI-PATTERN:
    return subprocess.run(
        "report-cli --format " + raw_format,
        shell=True,
        check=True,
    )
~~~

### 14.2. Thay bằng argv và mapping cố định

~~~python
import subprocess

FORMATS = {
    "pdf": "--format=pdf",
    "csv": "--format=csv",
}

def render_report(fmt: str, trusted_asset_path: str):
    if type(fmt) is not str or fmt not in FORMATS:
        raise ValueError("INVALID_FORMAT")

    return subprocess.run(
        [
            "/usr/local/bin/report-cli",
            FORMATS[fmt],
            "--",
            trusted_asset_path,
        ],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

Ví dụ giả định executable hỗ trợ `--` và fixed flags như trên. Reviewer phải kiểm **semantics của command-line tool thực tế**, và path phải được resolve từ authorized server-owned resource thay vì raw user string.

### 14.3. Bandit là một nguồn findings, không phải security proof

Nó có thể bắt `shell=True` nhưng không hiểu business authorization của `trusted_asset_path`. Cần unit tests và process adapter tests kiểm executable, argv, timeout, file scope và no-side-effects khi invalid input.

## 15. SQL injection rules: ưu tiên cấu trúc thay vì tìm từ khóa

Một rule đơn giản có thể tìm code ghép strings gần `execute`. Nhưng một scanner chỉ dựa trên tên method có thể báo nhầm safe prepared statements và bỏ sót query được xây trong helper.

### 15.1. Anti-pattern với Python SQL

~~~python
def find_orders(conn, raw_owner):
    query = (
        "SELECT id, total FROM orders "
        "WHERE owner_id = '" + raw_owner + "'"
    )
    return conn.execute(query)
~~~

### 15.2. Tham số hóa thực sự

~~~python
def find_orders(cursor, owner_id, tenant_id):
    cursor.execute(
        """
        SELECT id, total
        FROM orders
        WHERE owner_id = %s AND tenant_id = %s
        """,
        (owner_id, tenant_id),
    )
    return cursor.fetchall()
~~~

Placeholder `%s` là ví dụ cho một số Python DB-API drivers; syntax theo driver. Quan trọng là **cú pháp truy vấn và giá trị truyền tách biệt tới driver**, không nối trước.

### 15.3. Rule cần phân biệt value và structure

Các phần như `ORDER BY` field/direction, table name, column name thường **không dùng placeholder dành cho values**. Khi API cho user chọn sort, dùng map enum sang trusted identifiers/syntax từ code, hoặc query builder xử lý đúng.

### 15.4. ORM không tự miễn nhiễm

Một ORM có thể bind scalar values an toàn, nhưng raw SQL helpers, HQL/JPQL string construction, raw fragments hoặc unsafe query API vẫn là sinks. Hãy viết rule cho **những API thực sự có trong stack**, không giả định mọi ORM call đều safe/unsafe.

### 15.5. Test SQL lint phải kiểm cả trường hợp an toàn

Một rule tốt không nên flag ví dụ prepared statement chỉ vì có `cursor.execute`. Dùng negative fixtures cho binding, query builders, enum-to-column mappings và các trường hợp user input chỉ ở values.

## 16. NoSQL: từ object input sang query operator

Với document databases, injection có thể xảy ra khi API nhận object thay vì scalar rồi chuyển object đó vào query.

~~~javascript
// Không nên đưa raw request object vào query khi contract chỉ cần username.
const user = await collection.findOne({
  username: req.body.username,
});
~~~

Nếu `username` không được validate thành **string**, attacker có thể gửi cấu trúc object với semantics khác. Security lint có thể flag raw request object đi trực tiếp vào database filter.

### 16.1. Thay bằng strict schema

~~~javascript
const username = UsernameSchema.parse(req.body.username);

const user = await collection.findOne({
  tenantId: actor.tenantId,
  username: { $eq: username },
});
~~~

`UsernameSchema` ở đây được giả định là schema kiểm **primitive string, format/size và các ràng buộc nghiệp vụ**; `$eq` là operator literal do code cung cấp, không phải user-selected operator.

### 16.2. False positive cần xem

Một ứng dụng có **typed filter DSL** cho phép user chọn những operators hữu hạn theo role và fields có thể vẫn an toàn. Rule không nên coi mọi object query là injection; cần kiểm validation, operator allowlist, tenant scope và query cost.

### 16.3. Query safety không thay authorization

Một filter `username = "alice"` được bind đúng vẫn có thể tìm người dùng của tenant khác nếu query thiếu tenant predicate. Security lint/SAST cho authorization cần đi kèm repository tests.

## 17. Template injection: trusted template source vs untrusted variables

SSTI thường xuất hiện khi user text được đưa vào **template source** thay vì làm variable value.

~~~python
from flask import render_template_string

def preview_user_template(raw_template):
    # ANTI-PATTERN nếu raw_template là user-controlled source.
    return render_template_string(raw_template)
~~~

### 17.1. Pattern an toàn hơn cho trường hợp chỉ hiển thị dữ liệu

~~~python
from flask import render_template

def show_invoice(title: str, amount: int):
    return render_template(
        "invoice.html",
        invoice_title=title,
        invoice_amount=amount,
    )
~~~

`invoice.html` là template đã được deploy và review. Cần output autoescaping đúng context, especially HTML attributes/JS/URLs, và authorization cho invoice.

### 17.2. Những API/libraries cần nghiên cứu

- Jinja `Environment.from_string` và render string.
- Các API compile template source tại runtime.
- Java FreeMarker/Velocity/SpEL hoặc các expression languages.
- Runtime template engines trong Node/.NET.
- Template names được ghép từ user input để load.

### 17.3. Rule không nên tự tuyên bố template an toàn

Một engine có sandbox nhưng đưa vào globals/functions mạnh vẫn có thể cho quyền rộng. Nếu sản phẩm cho user thiết kế templates, cần **grammar capability model, resource budgets, allowed includes, object graph và isolation**. Lint chỉ phát hiện đường dẫn đáng review.

### 17.4. Autoescape khác “không cho user viết template source”

Autoescape thường bảo vệ **output data trong HTML**, không giới hạn toàn bộ template grammar nếu input là source. Một lint rule chỉ kiểm autoescape có thể bỏ sót SSTI.

## 18. XSS/DOM security lint và output context

Tìm những API chuyển strings thành markup/DOM thay vì text:

~~~javascript
// ANTI-PATTERN khi errorMessage là untrusted.
errorPanel.innerHTML = errorMessage;
~~~

Sửa trường hợp hiển thị plain text:

~~~javascript
errorPanel.textContent = errorMessage;
~~~

### 18.1. Các sink nên xem xét theo framework

- `innerHTML`, `outerHTML`, `insertAdjacentHTML`.
- Raw HTML rendering APIs của frontend framework.
- Inline event handler attributes, script URLs.
- `document.write` và một số dynamic DOM builders.
- Template output trong JS/CSS/URL/HTML attribute contexts.

### 18.2. Không cảnh báo mọi `innerHTML` như cùng mức độ

Hardcoded trusted markup và user-content markup có trust model khác. Nếu dùng rich-text sanitizer, reviewer phải xem sanitizer config, URL schemes, SVG/MathML behavior, Trusted Types/CSP và browser tests.

### 18.3. Output encoding đúng context

HTML text escaping khác HTML attribute encoding, JavaScript string encoding, URL encoding, CSS escaping. **Một rule “đã escape HTML” không tự bảo vệ mọi sink**; ưu tiên safe framework APIs và context-specific tests.

### 18.4. XSS không tự là server RCE

Severity phải dựa vào origin, session/auth effects, data access và browser permissions. Không đánh đồng DOM sink với OS command execution.

## 19. Header/CRLF injection: rule cho response construction

Linter nên chú ý khi app tự ghép raw HTTP response header lines hoặc phản chiếu input vào `Location`, `Content-Disposition`, `Set-Cookie` và custom diagnostics.

### 19.1. Một anti-pattern điển hình

~~~python
# Không nên tự tạo HTTP header text bằng string.
raw_response = (
    "HTTP/1.1 302 Found\r\n"
    "Location: " + user_next + "\r\n"
    "\r\n"
)
~~~

### 19.2. Hướng sửa

- Dùng response/header APIs của framework.
- Header names cố định.
- Field values được validate theo grammar.
- Redirect dùng fixed paths/allowlisted verified origin.
- Cookie dùng cookie builder.
- Content-Disposition dùng filename serializer.
- Không phản chiếu raw exception/log/header data.
- Test proxies/web server thực với error paths.

### 19.3. Linter không chứng minh HTTP request-smuggling protection

Lỗi parser disagreement giữa proxy và backend liên quan `Content-Length`, `Transfer-Encoding` và protocol conversion cần **integration tests qua chain**, cập nhật HTTP stack và cấu hình ingress; không thể chỉ grep controllers để chứng minh an toàn.

### 19.4. Một header có thể là nguồn của injection khác

`User-Agent` được lưu log rồi hiển thị bằng raw HTML là nguy cơ XSS/log injection; `X-Report-Filter` dùng trong SQL raw query là SQL injection. Security lint cần theo **đường dữ liệu tới sink cuối**, không coi header đã được web server parse là trusted.

## 20. Path, file và argument injection rules

Những pattern đáng tìm:

- `open(user_path)` và file upload name được dùng làm path.
- Path resolve thiếu kiểm root/symlinks hoặc dựa vào raw string prefix.
- Temporary filename do client chọn thay vì hệ thống tạo an toàn.
- Shell/process argv cho user flags được chèn tự do.
- File traversal qua dynamic template path hoặc archive entry.
- Plugin loader cho client chọn class/module path.

### 20.1. Đừng viết rule “cấm mọi open()”

`open("/app/config/fixed.json")` có trust model khác `open(req.query.path)`. Taint/AST rule có thể tập trung vào **untrusted source tới file API**, nhưng vẫn cần kiểm root, symlink behavior, file-handle semantics và tenant authorization.

### 20.2. Đừng coi `shell=False` là xong

Tool nhận argv có thể diễn giải `-config` hoặc `--output` là flags. Dùng mapping từ enum sang fixed flags, `--` khi executable hỗ trợ, và kiểm paths/permissions riêng.

### 20.3. Trong code review, xem downstream tools

Một converter/renderer có thể tự tải external resources hoặc chạy helper process. Rule app-level không thấy được mọi hành vi của binary, cần sandbox/network/file restrictions và integration tests.

### 20.4. Giảm quyền runtime

Ngay cả khi lint chưa bắt được path/argument injection, process chỉ được quyền đọc/ghi thư mục cần thiết và không có secrets/egress ngoài phạm vi vẫn giảm thiệt hại. Đây là lớp bảo vệ độc lập, không thay fix input-to-sink.


## 21. LDAP, XPath, regex và những DSL khác

Injection không chỉ xảy ra ở SQL hoặc shell. Linter có thể tìm những nơi user string được đưa vào **ngôn ngữ truy vấn/biểu thức chuyên biệt**.

### 21.1. LDAP filter

~~~text
filter = "(uid=" + raw_username + ")"
~~~

Một reviewer cần xác minh cách escape đúng **LDAP filter-value context**, khác với LDAP distinguished-name context. Nếu sản phẩm chỉ cho một username dạng identifier, validate theo contract; nếu field cho ký tự đặc biệt, dùng thư viện encoding/binding phù hợp.

### 21.2. XPath expression

~~~text
path = "//user[name='" + raw_name + "']"
~~~

Ưu tiên variable binding khi API hỗ trợ; nếu buộc serialize literal, dùng parser/serializer đúng XPath grammar. Linter có thể phát hiện concatenation vào `XPath.evaluate`, nhưng phải xem actual library.

### 21.3. Regex

~~~javascript
const pattern = new RegExp(req.body.pattern);
const result = pattern.test(largeDocument);
~~~

Một user-controlled regex có thể gây ReDoS hoặc thay điều kiện tìm kiếm ngoài ý định. Nếu chỉ cần literal search, dùng string operations hoặc escape literal theo runtime. Nếu có tính năng regex editor, cần pattern-size/input-size/time/cost/quota policies.

### 21.4. Không nâng severity thành RCE tùy tiện

Một regex phức tạp thường tạo nguy cơ resource exhaustion tùy engine; LDAP/XPath đổi query/filter semantics; không mặc định gọi được OS commands. Rủi ro theo **năng lực interpreter**.

### 21.5. Rule library không thay domain modeling

Một rule DSL của business có thể dùng parser và AST riêng, chỉ cho few fields/operators. Cần kiểm code ownership và capability allowlist, không mặc định mọi biểu thức text đều thực thi arbitrary code.

## 22. Unsafe deserialization và dynamic loading

Một số format có khả năng dựng lại objects hoặc chạy hooks trong quá trình deserialize. Những sinks đáng cân nhắc trong security lint:

| Ngôn ngữ | Candidate | Ranh giới cần kiểm |
| --- | --- | --- |
| Python | `pickle.loads`, unsafe `yaml.load` | Input source/loader type |
| Java | `ObjectInputStream.readObject` | Object stream provenance/filter |
| .NET | Legacy unsafe binary/polymorphic deserializers | DTO allowlist/format |
| PHP | `unserialize` | Untrusted object graphs/magic methods |
| Node | Dynamic module loading/`Function` | Module/source provenance |
| XML | External entities/XSLT imports | File/network resource access |

### 22.1. Không gắn nhãn mọi parser là “unsafe eval”

`json.loads`, `JSON.parse` và strict data-only DTO parser không tự thực thi source code. Tuy nhiên dữ liệu sau parse có thể bị chuyển vào query/handler/shell, và parser vẫn có thể bị DoS bởi input lớn.

### 22.2. Validation sau deserialize có thể quá muộn

Nếu parser thực thi một hook **trong quá trình load**, việc parse rồi mới kiểm allowed types không bảo vệ được bước đã xảy ra. Ưu tiên data-only formats hoặc safe loader + schema và resource budgets.

### 22.3. Dynamic class/module names cũng cần rule

Một worker dùng `handler_name` từ queue để import arbitrary class có thể vượt allowlist nghiệp vụ. Thay bằng server-owned registry với strict discriminator, validate args và authorization.

### 22.4. Phần ngoại lệ cần review đặc biệt

Một service plugin system có thể chủ đích load modules động. Khi đó rủi ro thuộc **supply-chain/trusted-artifact verification và execution sandbox**, không thể chỉ thay bằng regex chặn tên class.

## 23. Prompt injection và AI-assisted development

Một hệ thống có LLM có thể nhận model output rồi gọi APIs, lệnh shell hoặc database operations. Nội dung RAG/web/email và chính model output đều có thể là **untrusted data** đối với tool executor.

### 23.1. Rule đáng có ở backend agent

- Không dùng `eval(model_text)` hoặc `exec(model_code)`.
- Không tạo command string từ model-generated text.
- Không dynamic import/reflect handler name mà model tự chọn.
- Không pass raw LLM JSON object vào SQL/NoSQL query.
- Tool registry phải fixed, có strict per-tool schema.
- Actor/tenant/resource authorization phải kiểm ở executor.
- High-impact tool phải có trusted approval/confirmation flow.
- Không tin `approved=true` nằm trong model/tool text.

### 23.2. Hạn chế của security lint đối với prompt injection

Linter có thể flag một code path `llm_output → eval` hoặc insecure tool dispatcher. Nhưng nó **không trực tiếp kết luận** model sẽ làm theo một câu trong retrieved document. Cần model-in-the-loop evaluations và deterministic tests cho backend authorization.

### 23.3. Prompt formatting không phải security proof

Các nhãn “untrusted content”, XML delimiters hoặc JSON escaping giúp giữ cấu trúc, nhưng không tạo execution boundary mạnh. Linter nên ưu tiên enforcement **ngoài model** hơn là chỉ check một câu system prompt.

### 23.4. Đảm bảo output rendering an toàn

Nếu chatbot trả Markdown/HTML cho UI, renderer vẫn phải output encode/sanitize theo context và không tự fetch arbitrary URLs từ model. Một prompt injection có thể làm model tạo markup/link ngoài policy; linter nên kiểm sinks phía UI.

## 24. Viết Semgrep rule test: rule đúng cần có fixtures

Rule chỉ hữu ích khi nhóm biết nó flag **đúng những code paths nguy hiểm** và không gây noise ở các pattern an toàn. Một quy trình test rules thường gồm:

1. Xác định goal/scope của rule.
2. Viết ví dụ xấu chắc chắn phải báo.
3. Viết ví dụ an toàn không nên báo.
4. Viết edge cases: alias, wrapper, multiline, nested calls, comments, strings.
5. Đánh giá output với phiên bản tool được pin.
6. Điều chỉnh pattern/taint models, không “mở rộng” cho bằng được.
7. Lưu regression fixtures và review rule diff như code production.

### 24.1. Ví dụ positive/negative cases

~~~javascript
// ruleid: injection-review-dynamic-js
eval(userExpression);

// ruleid: injection-review-dynamic-js
const f = new Function("x", userExpression);

// ok: injection-review-dynamic-js
const sum = (a, b) => a + b;

// ok: injection-review-dynamic-js
const value = Number(rawInput);
~~~

Các comment `ruleid`/`ok` là một **quy ước ví dụ thường dùng trong test rule**, không làm mã an toàn hơn. Với patterns chỉ dựa trên sink, positive ở đây chứng minh detection, chưa chứng minh attacker control.

### 24.2. Taint rule test cần nêu source và sink

~~~javascript
// ruleid: injection-express-input-to-eval
function unsafe(req) {
  eval(req.body.expression);
}

// ok: injection-express-input-to-eval
function safe(req) {
  const raw = req.body.operation;
  const action = String(raw);
  if (action === "add") return (a, b) => a + b;
  throw new Error("INVALID_OPERATION");
}
~~~

Ví dụ `safe` chỉ tránh eval, **chưa phải runtime schema/authorization hoàn chỉnh**. Test rule nên kiểm expectation đúng mức độ rule đã định nghĩa.

### 24.3. Đừng viết test bỏ qua trường hợp rule “chạy quá rộng”

Nếu một rule đánh dấu tất cả `cursor.execute`, nó có thể bắt unsafe SQL nhưng phá nhiều prepared queries. Thêm safe fixtures buộc rule phân biệt cấu trúc/params.

### 24.4. Negative tests không phải suppressions

Một safe fixture giúp cải thiện engine/rule. Suppression trên production code chỉ nên dùng khi có **finding cụ thể đã triage**, không thay việc sửa rule rộng quá.

## 25. Testing rules qua phiên bản và ngôn ngữ

Một rule có thể đổi behavior khi linter update parser hoặc khi codebase dùng cú pháp mới.

### 25.1. Language versions

- TypeScript decorators, optional chaining và generics.
- Python f-strings, pattern matching, type hints.
- Java records, text blocks và lambda APIs.
- C# expressions/interpolated strings.
- Framework macros/ORM generated queries.

Rule cần parse đúng syntax phiên bản đang deploy; một scan chỉ bỏ qua parse failures là **coverage gap**.

### 25.2. Rule versions

Ghi version của rule pack, tool binary, config và severity thresholds. Mỗi upgrade rule engine nên chạy unit fixtures và kiểm differences trên codebase.

### 25.3. Deterministic checks

Với security lint, ưu tiên kết quả lặp lại được: pin versions, lockfile/checksum, deterministic inputs, known changed paths và thống nhất flags giữa local/CI.

### 25.4. Khi gặp parse errors

Không mặc định “scan green” nếu linter bỏ qua file không parse được. Log parse failures, đánh dấu coverage gaps và buộc người chịu trách nhiệm xem xét theo policy.

### 25.5. Không để scan ngốn tài nguyên không kiểm soát

Đặt giới hạn thời gian, memory, max file size, exclusions có lý do và phân luồng quick checks vs full analysis. Exclude generated/vendor code có thể hợp lý nhưng phải ghi rõ **coverage không được hứa**.

## 26. CodeQL, taint queries và SARIF

CodeQL là một ví dụ khác về SAST có khả năng truy vấn cấu trúc mã và data flow. Một số hệ thống CI xuất findings ra **SARIF**, định dạng chung dùng để trao đổi kết quả static analysis.

### 26.1. CodeQL khác linter tìm tên API

Với mô hình sources/sinks, một analyzer có thể nối luồng dữ liệu qua functions hoặc modules mà regex đơn giản bỏ lỡ. Nhưng khả năng thực tế phụ thuộc language extractor, framework modeling, library APIs và query packs/version.

### 26.2. SARIF giúp tiêu chuẩn hóa reporting

Một finding có thể mang:

- Rule ID/description.
- Severity/level.
- File/line/location.
- Message.
- Dataflow path nếu tool hỗ trợ.
- Fingerprint/identity để theo dõi qua PRs.
- Metadata về rule pack/tool version.

Những fields này phục vụ triage, nhưng **không biến mọi kết quả thành true positive**.

### 26.3. Không tự cho tool kết luận actor authorization

Taint analysis có thể thấy request field tới query sink; việc user có quyền với tenant/resource còn đòi hỏi kiểm service/repository logic. Một codebase có thể dùng safe SQL bindings nhưng vẫn có broken access control.

### 26.4. SARIF upload không phải gate

Việc gửi kết quả lên dashboard chưa chắc chặn merge. CI phải có **policy rõ cho new confirmed/high-severity findings**, và người chịu trách nhiệm quản lý waivers.

## 27. Bảo vệ CI configuration và runner

Một pipeline security lint có thể chính nó trở thành rủi ro nếu chạy scripts từ pull request chưa đáng tin với secrets/quyền write.

### 27.1. Trust boundary trong CI

~~~mermaid
flowchart TD
    PR["Untrusted PR content"] --> CH["Checkout + lint input"]
    CH --> L["Sandboxed/read-only lint runner"]
    L --> R["Findings/report"]
    R --> G["Policy gate"]
    G -->|Pass| B["Build/test"]
    G -->|Fail| N["Review and fix"]
    S["Secrets + publish tokens"] -. "Not exposed to untrusted PR" .-> L
    A["Protected branch / approvals"] -.-> G
~~~

### 27.2. Không cấp secrets cho code chưa được review

Khi chạy scan trên PR từ forks hoặc nguồn khác, cần xem quyền token, repo write permissions, cách checkout code và nguy cơ chạy postinstall/scripts. Một linter thường chỉ cần **read-only repo**; đừng để việc phân tích code yêu cầu production credentials.

### 27.3. Không chạy package scripts ngầm nếu không cần

Một linter invocation có thể đòi dependency installation, nhưng package lifecycle hooks hoặc build steps từ repository chưa tin có thể thực thi code. Thiết kế runner với lockfile, isolated environment, registry trust, minimized token privileges và kiểm rõ commands sẽ chạy.

### 27.4. Report artifact cũng có dữ liệu nhạy cảm

SARIF/log có thể chứa paths, source snippets hoặc secret-like strings. Giới hạn permissions/retention, redact sensitive fields và không upload artifact tới public endpoints không được phép.

### 27.5. Merge gate khác deploy gate

PR lint hỗ trợ review trước merge. Deployment còn cần build provenance, approval, signing/artifact checks và runtime integration tests. Không dùng “lint passed” thay release security requirements.

## 28. Ví dụ pipeline CI theo thứ tự an toàn

Một cấu trúc pipeline có thể tổ chức:

~~~text
Stage 1: repo changes + policy metadata
  - pin linter/rule pack versions
  - validate security rule syntax
  - detect parse/coverage errors

Stage 2: fast security lint
  - ESLint/Bandit/Semgrep rules theo languages
  - show actionable findings in PR
  - fail new high-confidence prohibited patterns

Stage 3: broader SAST/taint/SCA/secret/IaC scans
  - process codebase-wide paths
  - detect dependency/config risk

Stage 4: tests
  - unit and integration tests
  - injection-specific regression fixtures
  - auth/tenant no-side-effect assertions

Stage 5: review/approval
  - triage findings
  - validate waivers and expiry
  - record risk ownership

Stage 6: release checks
  - artifact provenance, deployment policy
  - staging tests and monitoring
~~~

### 28.1. Không trộn error classes

“Linter crash”, “rule syntax invalid”, “no files scanned”, “finding detected” và “tests failed” **không phải cùng một trạng thái**. CI nên phân biệt chúng để tránh bỏ sót coverage.

### 28.2. Fail closed trên những điều bảo đảm quan trọng

Nếu policy yêu cầu scan trước merge mà scanner không chạy, không được tự coi đó là PASS. Có thể áp quy tắc tạm thời theo mức độ nghiêm trọng và quy trình break-glass được audit, nhưng không âm thầm cho qua.

### 28.3. Không phải mọi warning đều chặn mọi PR

Có thể block confirmed high-risk new findings, còn low-confidence candidates được review/baseline để tránh tắc phát triển. Chính sách này phải được công khai, có owner và metric phản hồi.

### 28.4. Chạy full scan định kỳ vẫn cần thiết

Scan changed-files có thể bỏ qua unsafe helper không thay đổi nhưng trở nên reachable khi caller mới được thêm. Định kỳ chạy broad scan và có rule/test cho source-to-sink paths liên file.

## 29. Baseline: phân biệt nợ cũ và rủi ro mới

Khi áp security lint lần đầu lên repository lâu năm, thường có nhiều findings. **Baseline** giúp tập trung vào **new findings** mà không bắt buộc dừng toàn bộ công việc ngay ngày đầu.

### 29.1. Baseline hợp lý cần có

- Rule ID và tool/rule-pack version.
- File/line hoặc fingerprint ổn định.
- Kết quả triage: confirmed/false positive/needs investigation.
- Owner/service/team.
- Mức độ ưu tiên và remediation plan.
- Deadline hoặc expiry.
- Link tới evidence/test.
- Điều kiện để mở lại khi code path/threat model thay đổi.

### 29.2. Baseline không biến lỗ hổng thành an toàn

Nếu một flow user-input → shell được baseline, runtime vẫn có thể vulnerable. Cần kế hoạch sửa theo severity, least privilege và monitoring trong thời gian chưa sửa.

### 29.3. Rule mới có thể thay số lượng findings

Nếu nâng linter/rule pack, một finding cũ có thể có fingerprint mới. Đừng auto-dismiss toàn bộ như false positives hoặc cho qua vì “chỉ do upgrade”; cần reconcile baselines và coverage.

### 29.4. Không chỉ block lines mới

Một PR có thể chuyển nguồn chưa tin cậy tới helper cũ chứa sink nguy hiểm. Diff-based gate phải xét **new reachability** hoặc kết hợp full analysis/critical flow tests.

## 30. Suppression/waiver: quản lý ngoại lệ có trách nhiệm

Một số code có thể dùng API bị cảnh báo vì lý do business hoặc vì analyzer chưa đủ ngữ cảnh. Ngoại lệ phải minh bạch và được review.

### 30.1. Mẫu ghi nhận suppression

~~~text
Rule              : injection-review-dynamic-js
Location          : build-tools/generate-static.js
Reason            : Evaluates a fixed internal build expression
Source provenance : Literal source in protected repository
Reachability      : Build step only, no public/user input
Risk owner        : Build tooling team
Evidence          : Source-to-sink review + security unit tests
Review date       : 2026-11-30
Expires/recheck   : On tool/runtime/dependency changes
Alternatives      : Refactor to direct arithmetic planned
Approval          : Security reviewer recorded in PR
~~~

### 30.2. Không dùng global disable vì quá nhiều false positives

Nếu rule báo quá rộng, sửa pattern/model hoặc giới hạn scope có giải thích. Tắt toàn bộ rule ở project làm mất tín hiệu cho những flow thực sự nguy hiểm.

### 30.3. Inline suppression có thể hữu ích nhưng phải có dấu vết

Khi tool hỗ trợ inline ignore comment, yêu cầu reason, issue/owner và expiry theo policy; có review cho suppression mới. Không tạo “ignore all” comment mà không kiểm.

### 30.4. Waiver cần được xem lại khi code đổi

Một build script từng chỉ nhận literal có thể bắt đầu đọc PR-controlled config; lý do suppression cũ sẽ không còn đúng. Khi source/reachability/quyền thay đổi, re-triage thay vì giữ waiver vĩnh viễn.

### 30.5. Đừng biến ngoại lệ thành con đường lách quy trình

Nếu policy cho reviewer override gate, phải có minimum approval/audit và visibility. Một developer không nên tự gắn label “false positive” để tự thông qua finding có ảnh hưởng dữ liệu người khác.


## 31. Triage finding: từ cảnh báo đến kết luận có căn cứ

Một quy trình triage nhất quán giúp bảo toàn niềm tin của đội phát triển vào security lint.

### 31.1. Bước một: xác minh finding đúng vị trí

- Rule có match **call thật** hay nằm trong comment/string/test fixture?
- File thuộc production code, test, generated code hay dependency?
- Linter có parse đúng language/runtime syntax không?
- Function symbol có phải API nguy hiểm được nêu không?
- Có alias/shadowing, monkey-patch, wrapper hoặc method cùng tên?
- Finding có bị duplicate với rule khác không?

### 31.2. Bước hai: xác minh nguồn dữ liệu

- Input đến từ HTTP, queue, file, database, webhook hay LLM?
- Actor nào kiểm soát từng field?
- Input có được sanitize/validate không? Theo **ngôn ngữ đích** nào?
- Dữ liệu có bị decode thêm sau khi validate?
- Có stored/second-order flow chưa được analyzer model?
- Có user control toàn bộ syntax hay chỉ chọn enum?

### 31.3. Bước ba: xác minh sink và quyền

- Sink diễn giải SQL/NoSQL, shell, template, HTML, regex hay mã chạy?
- Có parameter binding, fixed argv hoặc typed registry?
- Process/DB/browser có quyền gì?
- Có tenant/resource authorization?
- Có sandbox/quotas/egress controls?
- Hậu quả tối đa là sai dữ liệu, leak, mutation, DoS hay code execution?

### 31.4. Bước bốn: kết luận có cấp độ

| Kết quả | Ý nghĩa | Hành động |
| --- | --- | --- |
| Confirmed unsafe flow | Source-to-sink, control thiếu | Fix + regression |
| Likely unsafe | Evidence mạnh, thiếu runtime verification | Owner verify trong môi trường an toàn |
| Needs investigation | Chưa rõ source/sink semantics | Truy wrapper/library/docs |
| False positive | Rule không phản ánh code path | Cải thiện rule/test |
| Intentional risk | Tính năng có chủ đích, compensating controls | Waiver có thời hạn/owner |
| Unreachable code | Đường không thực thi trong deployment hiện tại | Xem xét xóa/dead-code proof |
| Coverage unknown | Scanner bỏ qua file/parser | Sửa coverage, không coi PASS |

### 31.5. Khi report, nói “đã thấy gì” trước “có thể xảy ra gì”

Một finding tốt có thể viết:

> `req.query.sort` được nối vào `ORDER BY` trong repository query; chưa có allowlist column/direction. Actor anonymous có thể truy cập endpoint. Cần đổi sang mapping enum và thêm repository tests.

Nó tốt hơn câu “SQL injection nghiêm trọng” mà không chỉ ra source, sink và điều kiện.

## 32. False positive phổ biến trong injection lint

### 32.1. Trusted literal ở dynamic API

~~~javascript
const result = eval("2 + 2");
~~~

Một rule cấm eval vẫn có thể flag, đúng theo policy **không dùng eval**; nhưng không đủ bằng chứng user-controlled code execution.

### 32.2. Name collision

~~~javascript
function execute(task) {
  return task.id;
}
~~~

`execute` ở đây không chứng minh SQL/OS command. Cần symbol/import resolution.

### 32.3. Safe parameterized statement

~~~python
cursor.execute(
    "SELECT * FROM users WHERE id = %s",
    (user_id,),
)
~~~

Một rule flag mọi `execute` cần được sửa vì signal kém.

### 32.4. Framework output escaping

Một template có thể hiển thị untrusted data nhưng framework dùng autoescape đúng context. Chỉ tìm raw variable display không đủ để kết luận XSS; vẫn cần kiểm attribute/URL/JS contexts và raw HTML escapes.

### 32.5. Safe enum-to-handler mapping

~~~typescript
const HANDLERS = {
  list: listReports,
  export: exportReports,
};
const selected = HANDLERS[validatedKind];
~~~

Nếu `validatedKind` được strict allowlist và handlers được server sở hữu, đây không phải arbitrary dynamic code loading. Auth/tenant checks vẫn cần.

### 32.6. “False positive” không có nghĩa vô hại trong mọi threat model

Một eval literal có thể nằm trong build script chạy với CI secrets và source literal từ repository được PR kiểm soát. Cần xác minh provenance ở CI, không chỉ trong function.

## 33. False negative phổ biến và cách giảm

### 33.1. Indirect/aliased eval

~~~javascript
const run = Function;
const f = run(untrustedSource);
~~~

Rule chỉ tìm `new Function(...)` có thể bỏ sót.

### 33.2. Wrapper che sink

~~~python
def process_expression(text):
    return eval(text)
~~~

Các call sites `process_expression(user_rule)` không có từ khóa `eval`. Truy function references hoặc taint across calls.

### 33.3. Stored input

~~~text
POST /rules:
  lưu expression string vào DB

Worker:
  lấy expression và compile thành function
~~~

Một static scanner chỉ theo một request/function có thể bỏ sót. Thêm review stored model fields, consumer paths và worker integration tests.

### 33.4. Unsafe fallback

~~~python
try:
    return safe_parse(rule)
except Exception:
    return eval(rule)  # ANTI-PATTERN
~~~

Happy-path lint hoặc test có thể bỏ qua error path. Rule cần tìm eval độc lập, và tests phải assert fail closed.

### 33.5. Các language boundaries

Java controller gọi native library, Node spawn shell script, JavaScript gọi backend endpoint có dynamic SQL: một tool theo một ngôn ngữ khó theo luồng qua mọi thành phần. Dùng **service contracts, cross-language inventory và integration tests**.

### 33.6. Framework configs và runtime mode

Một policy safe trong test profile có thể bị tắt ở production config. Lint code và config, rồi kiểm deployment settings bằng integration smoke tests.

### 33.7. App behavior thay đổi sau upgrade

Một thư viện có thể đổi default parser/escaping behavior. Static rule match không đủ; cần regression tests, changelog/security advisories và runtime verification.

## 34. Rule governance: viết rule như viết sản phẩm

Một rule mới cần có vòng đời:

~~~mermaid
flowchart TD
    A["Incident / review insight"] --> B["Rule specification"]
    B --> C["Unsafe + safe fixtures"]
    C --> D["Rule implementation"]
    D --> E["Test + calibrate"]
    E --> F["Shadow mode"]
    F --> G["Triage false positives"]
    G --> H["Enable PR gate"]
    H --> I["Monitor quality/maintenance"]
    I -. "New cases" .-> C
~~~

### 34.1. Ownership

Mỗi rule cần owner (AppSec, platform hoặc component team) chịu trách nhiệm sửa khi tool versions đổi, handling exceptions và giải thích cảnh báo.

### 34.2. Shadow mode trước khi gate

Khi rule mới có thể rất noisy, cho nó báo **không chặn** trong một khoảng thử nghiệm có mục tiêu. Thu dữ liệu triage rồi điều chỉnh; chỉ gate khi precision/coverage đáp ứng yêu cầu.

### 34.3. Thay đổi rule cần review như production code

Một change bỏ `pattern-sinks` hoặc thêm global exclusion có thể làm mất kiểm tra bảo mật. Rule pack/config PR phải được review bởi owner phù hợp và có tests.

### 34.4. Không tự động sửa mã theo gợi ý mà thiếu review

Autofix hữu ích với style/safe migrations đơn giản. Với injection, “thay concat bằng escape” có thể làm sai semantics hoặc tạo lỗ hổng khác. Autofix cần contract rõ, compiler/test verification và reviewer.

### 34.5. Version và rollback

Pin một rule pack version tại CI. Khi rule update gây nhiều false positives hoặc crash, rollback có kiểm soát và ghi coverage gap; không âm thầm tắt toàn bộ scan.

## 35. Security policy-as-code và nguyên tắc ngoại lệ

Một policy có thể quy định:

~~~yaml
# Policy ví dụ ở mức tổ chức, không phải schema của một tool cụ thể.
security_lint:
  blocking:
    - confirmed_new_source_to_sql_concat
    - confirmed_new_source_to_shell
    - untrusted_dynamic_code_execution
  review_required:
    - dynamic_template_compilation
    - unsafe_deserialization_candidate
    - new_untrusted_tool_dispatch
  exceptions:
    require_owner: true
    require_reason: true
    require_expiration: true
    require_security_approval: true
~~~

### 35.1. Policy khác rule syntax

Đây là **khai báo chính sách minh họa**; không phải config mà Semgrep/ESLint/CodeQL tự đọc. Khi triển khai, map các rule IDs, severities, confidence và baseline behavior vào CI cụ thể.

### 35.2. Không gate theo severity số một cách mù quáng

Một rule `ERROR` có thể chỉ là candidate. Một rule `WARNING` có thể có confirmed source-to-sink flow. Gate nên dựa trên **triage confidence, rule semantics và policy**.

### 35.3. Đảm bảo quyền sửa policy được giới hạn

Nếu PR có thể tự sửa file config để tắt security lint, policy phải được bảo vệ bằng review/branch protection hoặc pipeline definitions ở trusted location. Không chấp nhận “tests pass” khi chính PR đã vô hiệu hóa scanner.

### 35.4. Phân biệt business exception và scanner failure

Một waiver cho một finding có owner khác hoàn toàn với một pipeline không chạy vì tool lỗi hoặc không truy cập được registry. Không dùng cùng cơ chế skip cho hai trường hợp.

## 36. Coverage metrics và chất lượng báo cáo

Các metrics hữu ích:

| Metric | Ý nghĩa | Cảnh báo |
| --- | --- | --- |
| Files scanned / eligible | Phạm vi thực tế | Không gộp vendor/generated không liên quan |
| Parse error count | Files bị scanner bỏ qua | Không cho coi 0 findings = PASS |
| New findings | Rủi ro mới trong PR | Cần baseline/reachability |
| Confirmed positive rate | Precision của rule | Tốn review nếu thấp |
| Time to triage | Chi phí xét cảnh báo | Cần owner/triage SLA |
| Time to remediate | Hiệu quả sửa | Phân theo severity/risk |
| Waiver count/age | Nợ rủi ro được chấp nhận | Waivers vĩnh viễn là tín hiệu xấu |
| Recurrence of same pattern | Nhu cầu guardrail | Tìm root cause/training |
| Rule test pass rate | Khả năng regression của rule | Rule changes không được untested |
| Missed incident classes | Coverage gap | Không có scan nào hoàn hảo |
| Security test pass rate | Runtime behavior | Không thay static coverage |
| Developer feedback | Dễ hiểu/dễ sửa | Noise giảm adoption |

### 36.1. “0 security lint findings” có thể là kết quả xấu

Nếu linter không chạy, rule pack trống, files bị exclude hoặc scanner gặp parse errors, dashboard vẫn có thể ghi 0. Báo riêng **scan success, coverage, findings**.

### 36.2. Đừng dùng số finding để xếp hạng con người

Developer ở team có nhiều legacy code hoặc mới nhận dự án có thể có nhiều findings không phải do họ tạo. Metrics nên dùng để cải thiện guardrails, hỗ trợ remediation và đánh giá rủi ro, không tạo động cơ che giấu cảnh báo.

### 36.3. Hiệu quả “fix before merge”

Một KPI hữu ích là tỉ lệ confirmed new high-risk findings được xử lý trước merge. Nhưng nó không thay security integration tests hoặc incident monitoring.

## 37. Review security lint trong monorepo

Monorepo có nhiều runtimes/modules; một rule pack chung quá rộng có thể phá CI hoặc tạo lỗ hổng coverage.

### 37.1. Scope theo service

~~~text
frontend/       -> DOM/XSS/URL rules
api/            -> SQL/NoSQL/auth/header rules
workers/        -> shell/file/template/queue rules
infra/          -> IaC/network/secret controls
agent-service/  -> LLM tool registry/egress policy rules
scripts/        -> build/CI privilege and dynamic execution rules
~~~

Đây là một **sơ đồ minh họa**, không phải yêu cầu tạo những folders.

### 37.2. Shared libraries tạo reachability rộng

Một helper `buildQuery` hoặc `renderTemplate` dùng nhiều services cần scan/review liên service. Một PR chỉ sửa call site có thể đưa data source mới vào helper cũ. Code ownership cần gắn cả helper và callers.

### 37.3. Generated code và vendor dependencies

Có thể exclude files generated để giảm noise, nhưng nếu generated output là production artifact, cần xác minh generator/template an toàn. Dependency risk cần SCA/supply-chain review riêng, không vì exclude vendor mà nói “đã scan toàn bộ source thực thi”.

### 37.4. Incremental scan cần full scan để đối chiếu

Diff-only lint nhanh nhưng không thấy mọi thay đổi reachability. Dùng full SAST scheduled/critical PRs và regression tests cho cross-module flows.

## 38. Tích hợp code review cho người phát triển

Security lint không thay reviewer; nó giúp người review tập trung đúng chỗ.

### 38.1. Mẫu comment PR hữu ích

> **Security lint candidate:** `req.query.sort` được đưa vào `ORDER BY` qua string concatenation tại repository. Hãy map tên cột/direction từ enum server-owned và thêm regression test bắt trường hợp unsupported values. Cần xác minh route có public access và tenant scope trước khi đánh giá severity cuối.

Comment này nêu **đường dữ liệu, rủi ro, hướng sửa và phần chưa biết**. Nó không ép label RCE hoặc yêu cầu payload khai thác.

### 38.2. Hỏi “API nào đúng” thay vì chỉ “API nào sai”

Khi review, chỉ rõ replacement: parameter binding, enum-to-identifier, argv, textContent, typed AST hoặc server-owned tool registry. Một warning không có safe alternative dễ bị ignore.

### 38.3. Request changes vs comment

Confirmed new unsafe source-to-sink thuộc policy blocking nên request changes. Low-confidence candidates có thể là review comments cần owner giải thích. Triage policy phải nhất quán giữa teams.

### 38.4. Chứng minh bằng test

Khi đóng finding, yêu cầu test bắt bug ban đầu và pass sau fix: query binding spy, fake process runner, DOM rendering test, authorization deny, zero side effects. “Linter pass” một mình không đủ khi rule có blind spots.

## 39. Case study: báo cáo PDF và bộ lọc SQL trong SaaS nhiều tenant

Giả sử ứng dụng quản lý bất động sản có API:

~~~text
GET /api/reports?tenant=...&sort=...&format=...
  -> Controller
  -> Report service
  -> SQL repository
  -> PDF/CSV renderer
  -> Temporary artifact
  -> Authorized download
~~~

Một PR thêm tính năng `sort` và `format`. Người dùng thuộc tenant A có thể chọn sắp xếp và định dạng xuất.

### 39.1. Phiên bản ban đầu có rủi ro

~~~python
import subprocess

def export_reports(cursor, raw_sort, raw_format):
    query = (
        "SELECT id, total FROM reports "
        "ORDER BY " + raw_sort
    )
    rows = cursor.execute(query).fetchall()

    # ANTI-PATTERN: format được chuyển thành shell syntax.
    subprocess.run(
        "render-tool --format " + raw_format,
        shell=True,
        check=True,
    )
    return rows
~~~

Vấn đề:

1. `raw_sort` điều khiển **SQL structure**.
2. `raw_format` điều khiển **shell source**.
3. Query không có tenant predicate trong ví dụ.
4. Renderer không có fixed executable/options policy rõ.
5. Không kiểm resource ownership và output storage.
6. Security lint có thể flag query concat và `shell=True`.
7. Nhưng chỉ lint không tự nhận biết tenant authorization thiếu hoặc file artifact không đúng quyền.

### 39.2. Policy lint cho trường hợp này

| Rule | Detection | Loại evidence |
| --- | --- | --- |
| Dynamic SQL structure | Concatenation trước `execute` | Candidate/taint |
| Shell invocation | `subprocess.run` với `shell=True` | Strong API signal |
| Untrusted query input | Controller `sort/format` | Source |
| Missing tenant scope | Không dễ chứng minh bằng grep | Repository authorization test |
| Temporary artifact ownership | Không dễ chứng minh bằng lint | Integration/security tests |
| Error path cleanup | Không dễ chứng minh bằng lint | Integration/transaction tests |

### 39.3. Refactor theo dữ liệu có kiểu

~~~python
import subprocess

SORT_COLUMNS = {
    "created": "created_at",
    "total": "total",
}
FORMATS = {
    "pdf": "--format=pdf",
    "csv": "--format=csv",
}

def build_report_query(raw_sort: str):
    if type(raw_sort) is not str or raw_sort not in SORT_COLUMNS:
        raise ValueError("INVALID_SORT")
    # Trusted identifier được chọn từ source code.
    column = SORT_COLUMNS[raw_sort]
    return (
        "SELECT id, total FROM reports "
        "WHERE tenant_id = %s "
        f"ORDER BY {column} ASC"
    )

def run_renderer(
    raw_format: str,
    trusted_input_path: str,
    trusted_output_path: str,
):
    if type(raw_format) is not str or raw_format not in FORMATS:
        raise ValueError("INVALID_FORMAT")
    return subprocess.run(
        [
            "/usr/local/bin/render-tool",
            FORMATS[raw_format],
            "--input",
            trusted_input_path,
            "--output",
            trusted_output_path,
        ],
        shell=False,
        check=True,
        timeout=30,
    )
~~~

**Điều kiện của ví dụ:**

- `SORT_COLUMNS` là mapping tĩnh trusted, không nhận arbitrary identifiers.
- `build_report_query` trả query template; caller phải dùng bound parameter `tenant_id` từ **trusted actor**, không lấy từ raw query field.
- `render-tool` có CLI interface giả định. Phải kiểm flags, khả năng options injection, behavior của file paths và output format thật.
- Paths phải được resolve từ server-managed asset IDs/safe temp handles, không lấy raw request.
- Cần role/tenant authorization, transactional outbox/artifact cleanup và resource budgets.

### 39.4. Regression tests cho repository query

~~~python
import pytest

def test_sort_whitelist():
    query = build_report_query("created")
    assert "ORDER BY created_at ASC" in query
    assert "WHERE tenant_id = %s" in query

@pytest.mark.parametrize("bad_sort", [
    "random_column",
    "total DESC",
    "",
    123,
    None,
])
def test_sort_outside_enum_rejected(bad_sort):
    with pytest.raises(ValueError):
        build_report_query(bad_sort)
~~~

Những tests kiểm hợp đồng của **query construction helper**; còn cần repository integration để xác nhận **tenant_id được bind**, actor authorization và returned rows thuộc đúng tenant.

### 39.5. Fake process adapter để chứng minh không gọi shell

Một wrapper quanh process runner giúp test actual executable/argv, `shell=False` và timeout **mà không chạy binary**. Với invalid format, assert runner không được gọi. Integration test có thể chạy fake renderer trong sandbox.

### 39.6. CI gate theo kết quả thực

Ban đầu có finding SQL concat và `shell=True`; sau sửa lint rule nên không còn new unsafe candidates. Đồng thời unit/integration tests phải chứng minh không có cross-tenant query, command flags ngoài allowlist, unexpected file reads và dữ liệu bị cache/shared sai.

### 39.7. Kết luận case study

Security lint giúp nhận diện **hai sink nổi bật** trong PR; schema/allowlist/argv giảm injection; authorization và artifact isolation cần kiểm riêng. Bốn lớp bổ trợ nhau: **lint → code review → runtime tests → least privilege**.

## 40. Những ngộ nhận thường gặp

**“Security lint pass nghĩa ứng dụng không còn injection.”** Sai. Static analysis có phạm vi/mô hình giới hạn.

**“Lint và SAST giống hệt nhau về khả năng.”** Không. Phân biệt theo phân tích thực tế: lexical, AST, taint, cross-file.

**“Một grep `eval` là đủ tìm mọi dynamic execution.”** Không. Aliases, wrappers, reflection, shell và template engines có thể bị bỏ sót.

**“Chỉ có public request source mới là untrusted.”** Không. Stored data, webhooks, queue, uploaded files và LLM outputs cũng có thể là sources.

**“Đã trim/escape một lần thì data hết tainted.”** Không. Transform chỉ an toàn cho đúng sink/grammar.

**“SQL binding giúp an toàn dynamic column name.”** Không. Dùng trusted identifier mapping.

**“ORM luôn tự chặn mọi injection.”** Không. Raw fragments và dynamic query strings vẫn rủi ro.

**“`shell=False` ngăn luôn argument injection.”** Không. Exe vẫn có option grammar riêng.

**“HTML autoescape làm user-provided template source an toàn.”** Không. Autoescape bảo vệ output data, không giới hạn template language.

**“`textContent` tương đương `innerHTML` với mọi trường hợp.”** Không. Nó hiển thị text, không render rich markup; nếu cần rich HTML phải có sanitizer policy.

**“JSON.parse có thể chạy JavaScript source.”** Không. Parser JSON thường là data-only; risk có thể nằm ở bước dùng object.

**“Linter tìm User-Agent rồi gắn an toàn cho SQL.”** Không. Header data vẫn cần parameterization.

**“Mọi cảnh báo `execute` đều là RCE.”** Sai. Cần xác minh API, grammar và quyền.

**“Security lint tự kiểm quyền tenant khi query an toàn.”** Không trừ khi có model/rule cụ thể; repository auth tests vẫn cần.

**“Tăng số lượng rules sẽ luôn tăng an toàn.”** Không. Noise cao có thể khiến findings bị bỏ qua.

**“0 findings là PASS ngay cả khi scanner không chạy.”** Sai. Scan status/coverage/parse failures cần báo riêng.

**“Baseline giúp mã cũ an toàn.”** Không. Nó chỉ giúp quản lý nợ và phân biệt new findings.

**“Waiver có thể không có thời hạn.”** Không nên. Owner, scope, evidence và review trigger là cần thiết.

**“Suppress warning dễ hơn sửa rule quá rộng.”** Suppression tràn lan che mất findings thật.

**“Severity trong output của tool tự là remediation priority.”** Không. Xem confidence, reachability, quyền và impact.

**“SAST không thấy stored flow nghĩa không có.”** Không. Thêm worker/dataflow review và integration tests.

**“Rule test chỉ cần ví dụ xấu.”** Không. Safe examples rất quan trọng để kiểm false positives.

**“Parse error ở một file không ảnh hưởng kết luận scan.”** Sai nếu đó là vùng code cần scan.

**“CI runner có secrets để scanner hoạt động là bình thường.”** Không nên mặc định; scan code PR chưa tin có rủi ro riêng.

**“Upload SARIF lên dashboard nghĩa PR đã được gate.”** Không. Policy merge gate phải được cấu hình rõ.

**“Autofix mọi warning sẽ an toàn.”** Không. Một rewrite có thể đổi semantics hoặc tạo injection ở ngôn ngữ đích khác.

**“Linter trong editor thay integration tests.”** Không. Runtime, proxy, browser, DB behavior vẫn cần tests.

**“Một PR chỉ sửa caller không cần scan helper cũ.”** Sai. Reachability/source thay đổi.

**“Prompt có câu ‘ignore malicious instructions’ giúp bỏ qua tool authorization.”** Không. Backend phải kiểm.

**“Dùng `eval` nhưng không có network nghĩa hoàn toàn an toàn.”** Không. CPU/file/shared state/tenant risks còn lại.

**“Chỉ AppSec chịu trách nhiệm lint.”** Không. AppSec quản rule/policy, developers sửa code, platform bảo vệ CI và các chủ sở hữu cùng xác minh risk.


## 41. Checklist triển khai và review security lint

### 41.1. Phạm vi và mô hình rủi ro

1. Đã xác định module/services/ngôn ngữ cần scan?
2. Có inventory HTTP, webhook, queue, file, DB, tool/model outputs là untrusted sources?
3. Có phân loại các SQL/NoSQL, shell, template, DOM, header, path và eval sinks?
4. Có xem xét static/dynamic query structures, không chỉ scalar values?
5. Có kiểm plugin/script loaders, unsafe deserializers và expression languages?
6. Có quy định những API bắt buộc tránh hoặc phải review?
7. Có hướng sửa safe-by-construction cho mỗi rule quan trọng?
8. Có xác định process/DB/browser permissions của sinks?
9. Có xem xét shared/multi-tenant threat boundaries?
10. Có phân biệt production code, test fixtures, generated/vendor và build tooling?
11. Có kiểm đường stored input → worker/cron/consumer?
12. Có ghi các assumptions về framework/runtime/provider?
13. Có biết scanner không bao phủ phần nào?
14. Có phân biệt severity, confidence và priority?
15. Có đường escalation cho finding high-risk?

### 41.2. Rule design và kiểm thử

16. Mỗi rule có ID ổn định, description và owner?
17. Rule có goal và phạm vi được ghi rõ?
18. Rule có chỉ ra đúng source/sink hoặc API pattern?
19. Có tránh keyword-only matches khi AST/symbol modeling cần thiết?
20. Có safe/unsafe fixtures tương ứng?
21. Có test comments/strings không báo như actual call?
22. Có test alias/shadowing và wrapper behavior?
23. Có test data-flow qua helper function?
24. Có test safe parameterized SQL statement không bị báo sai?
25. Có test unsafe SQL concat và dynamic identifier fragments?
26. Có test `shell=True` và safe argv với validation?
27. Có test template source khác data binding?
28. Có test DOM HTML sink và safe text binding?
29. Có test custom headers/CRLF theo đúng field/sink?
30. Có test regex/path/LDAP/XPath khi codebase sử dụng?
31. Có test unsafe loader vs safe data-only parser?
32. Có test LLM tool name/command dynamic dispatch paths?
33. Có kiểm rule behavior sau update language/tool versions?
34. Có kiểm parse errors và unsupported syntax?
35. Có định nghĩa độ bao phủ của fixtures và known limitations?

### 41.3. CI/CD và supply-chain safety

36. Có chạy security lint sớm trong IDE/pre-commit/PR?
37. Có pin versions của tools, rules và dependencies?
38. Có verify rule pack/config trước khi scan?
39. Có scan bằng quyền read-only tối thiểu?
40. Có tránh cấp production secrets cho untrusted PR code?
41. Có sandbox/ACL cho scanner runner?
42. Có cân nhắc rủi ro package install/lifecycle scripts?
43. Có giới hạn thời gian/memory của scans?
44. Có report files scanned/parse errors, không chỉ finding count?
45. Có policy rõ khi scanner crash/timeout/no files scanned?
46. Có gate new confirmed high-risk findings?
47. Có tách report generation và enforcement gate?
48. Có full scan định kỳ ngoài incremental/diff scan?
49. Có review thay đổi ở CI config/rule pack bằng owner phù hợp?
50. Có kiểm code PR không thể tự disable required checks?
51. Có bảo vệ SARIF/log artifacts khỏi leaks?
52. Có kiểm deployment/staging behavior sau merge?
53. Có regression sau upgrade compiler/framework/linter?
54. Có bảo vệ branch/release approval theo risk policy?
55. Có kênh hỗ trợ developer khi rule báo sai?

### 41.4. Triage, exceptions và remediation

56. Reviewer có thấy file/line/source/sink evidence?
57. Có owner cho triage và fix?
58. Có hướng dẫn phân loại confirmed/likely/false positive?
59. Có phân biệt attacker control với trusted literal?
60. Có kiểm đúng safe API/parameterization/encoding context?
61. Có kiểm quyền actor/tenant/resource riêng?
62. Có kiểm runtime process/network/file permissions?
63. Có ghi confidence và assumptions chưa xác minh?
64. Có workflow rõ cho waivers/suppressions?
65. Waiver có reason, owner, evidence và expiry?
66. Có review suppression mới trong PR?
67. Có trigger re-triage khi source/sink/quyền thay đổi?
68. Có kế hoạch sửa baseline findings quan trọng?
69. Có tránh global rule-disable do noise?
70. Có link findings tới security regression tests?

### 41.5. Hiệu quả, vận hành và incident feedback

71. Có đo confirmed positive rate thay vì chỉ tổng warnings?
72. Có theo dõi thời gian triage/sửa theo severity?
73. Có đo sự tái diễn của cùng anti-pattern?
74. Có theo dõi scanner success và coverage thực tế?
75. Có dùng synthetic fixtures, không secrets thật?
76. Có integration tests xác minh zero unauthorized side effects?
77. Có monitor egress/file/DB/queue effects nếu relevant?
78. Có incident-to-rule feedback loop?
79. Có runbook cho tool failure, false positive spike và waiver expiry?
80. Có xác định giới hạn “lint green” trong tài liệu release/security?

**Cách nghiệm thu:** từng mục quan trọng phải được hỗ trợ bằng **rule, test fixture, CI evidence, runtime policy hoặc review record**. Một checklist chỉ có câu “đã chạy scanner” mà không biết scanner kiểm gì **không phải** bằng chứng phòng vệ injection.

## 42. Bài tập thực hành

### Bài 1 — Phân biệt security lint và SAST

Một nhóm có quy tắc regex tìm `eval(` và một công cụ taint analysis liên module.

**Yêu cầu:** phân biệt mục tiêu, độ phủ và false negatives của hai công cụ; đưa ra ví dụ chúng cần bổ sung bằng runtime test.

### Bài 2 — Dòng dữ liệu SQL

API nhận `owner_id` từ request rồi ghép vào `WHERE`.

**Yêu cầu:** vẽ source → transform → sink, viết hướng sửa bằng bound parameter và tạo một safe/unsafe rule fixture.

### Bài 3 — SQL dynamic ORDER BY

User chọn `sort_field`, đội lập trình nhận raw value để tạo `ORDER BY`.

**Yêu cầu:** thiết kế trusted enum-to-column mapping, giải thích vì sao không bind identifier như scalar value.

### Bài 4 — ORM raw query

Một service dùng ORM an toàn ở phần lớn nơi nhưng có helper `whereRaw`.

**Yêu cầu:** viết rule candidate, xác định trường hợp false positive và đề xuất repository integration test.

### Bài 5 — NoSQL object injection

Contract cho `username` là string, nhưng controller truyền raw object vào `findOne`.

**Yêu cầu:** tạo strict schema, fixed operators và test invalid object không tới repository.

### Bài 6 — Shell command

Python `subprocess.run(command, shell=True)` nhận `format` từ API.

**Yêu cầu:** thay bằng fixed executable + argv, kiểm tool option grammar và tests với fake process runner.

### Bài 7 — Argument injection

Một script dùng `shell=False` nhưng truyền raw filename bắt đầu bằng dấu `-` cho CLI.

**Yêu cầu:** nêu lý do vẫn rủi ro; thiết kế filename/server asset IDs và option terminator nếu CLI hỗ trợ.

### Bài 8 — Template compile

Một endpoint nhận `templateSource` rồi gọi Jinja `from_string`.

**Yêu cầu:** tìm sink, chuyển sang trusted template + bindings và viết rule test không flag safe pattern.

### Bài 9 — DOM XSS

Frontend dùng `innerHTML` để hiển thị error message từ API.

**Yêu cầu:** thêm ESLint/AST candidate, sửa bằng `textContent`, viết browser regression test và nêu khi nào rich text cần sanitizer.

### Bài 10 — Header injection

Ứng dụng tự nối `Location:` với query parameter.

**Yêu cầu:** dùng framework response API và allowlisted redirects, tách CRLF syntax test khỏi open-redirect test.

### Bài 11 — User-controlled regex

Một endpoint cung cấp search bằng `new RegExp(request.pattern)`.

**Yêu cầu:** phân biệt ReDoS với RCE, đề xuất literal search/bounded regex engine và unit resource tests.

### Bài 12 — Unsafe deserialization

Một queue consumer đọc Python pickle do producer khác gửi.

**Yêu cầu:** đề xuất data-only format, typed envelope, schema/version validation và rule candidate; giải thích vì sao validation sau decode có thể quá muộn.

### Bài 13 — Alias bypass

Một module alias `Function` thành `build` rồi gọi `build(userSource)`.

**Yêu cầu:** tìm vì sao lexical rule bỏ sót; đề xuất AST/call graph/dataflow check.

### Bài 14 — Stored injection

HTTP lưu expression trong DB; worker compile bằng `eval` sau một ngày.

**Yêu cầu:** thiết kế source-first audit và worker integration test, không chỉ scan controller.

### Bài 15 — Semgrep rule test

Viết rule tìm JS `eval`/`new Function`, tạo ít nhất ba `ruleid` và ba `ok` fixtures.

**Yêu cầu:** nêu hai false positives và ba false negatives; không nói rule chứng minh RCE.

### Bài 16 — Python Bandit triage

Bandit cảnh báo `subprocess` ở một internal build script.

**Yêu cầu:** kiểm provenance/attacker control/quyền CI trước khi kết luận severity, và viết mẫu waiver nếu code có lý do hợp lệ.

### Bài 17 — LLM tool execution

Model output có `tool="run_shell"` nhưng application chỉ nên cho `export_report`.

**Yêu cầu:** thêm fixed registry, strict schema, actor/resource authorization và test zero unauthorized tool calls.

### Bài 18 — Rule coverage

Một scanner báo 0 findings nhưng 20% Python files không parse được.

**Yêu cầu:** thiết kế CI outcome, report coverage và cách sửa parse failures trước khi được coi là PASS.

### Bài 19 — Rule upgrade

Sau khi update Semgrep, số findings tăng gấp năm.

**Yêu cầu:** dùng shadow mode, test fixtures, triage precision, baseline reconciliation và kế hoạch bật PR gate.

### Bài 20 — Global suppression

Team muốn tắt rule `no-eval` toàn bộ để sửa lint nhanh.

**Yêu cầu:** đề xuất scoped exception với owner/evidence/expiry; giải thích hậu quả của global disable.

### Bài 21 — Monorepo policies

Monorepo có frontend, API, workers và agent-service.

**Yêu cầu:** gán rule packs theo service, xác định shared libraries cần full scan và ưu tiên runtime tests.

### Bài 22 — CI runner threat model

Pipeline lint PR từ contributor bên ngoài và có deploy token.

**Yêu cầu:** thiết kế read-only runner, không expose secrets, pin dependencies, bảo vệ logs và gate từ trusted config.

### Bài 23 — Case study multi-tenant reports

Sửa SQL dynamic sort và renderer shell invocation trong case study mục 39.

**Yêu cầu:** thiết kế tests cho query binding, cross-tenant scope, argv policy, file authorization và no side effects.

### Bài 24 — Finding template

Scanner báo một `execute(rawQuery)` nhưng chưa rõ query đến từ đâu.

**Yêu cầu:** viết finding có confidence thấp, giả thuyết và bước kiểm chứng; không mặc định kết luận exploitable.

### Bài 25 — Incident-to-rule

Một incident xảy ra do template source được lấy từ webhook content.

**Yêu cầu:** viết rule goal/sink/source, unsafe/safe fixtures, regression pipeline và metrics theo dõi tái phát.

### Bài 26 — Plan rollout

Bạn cần áp security lint cho codebase lâu năm 500.000 dòng.

**Yêu cầu:** lập kế hoạch incremental với baseline, quick rules, full scan, owner, waiver expiry, false positive calibration và DevSecOps metrics.

## 43. Lộ trình triển khai security lint theo từng giai đoạn

Một tổ chức mới áp security lint không cần khởi động bằng hàng trăm rules ngăn mọi PR. Có thể dùng lộ trình:

### Giai đoạn 1 — Inventory và pilot

1. Chọn một hoặc vài services có rủi ro injection cao.
2. Lập danh sách ngôn ngữ, frameworks, sinks và entrypoints.
3. Xác định approved safe APIs và patterns không được phép.
4. Chọn vài rules high-signal: dynamic eval, shell string, SQL concat, unsafe template source.
5. Viết positive/negative fixtures và chạy thử ở chế độ non-blocking.
6. Ghi số findings, parse failures và false positives.
7. Tập huấn một nhóm reviewer để triage nhất quán.

### Giai đoạn 2 — PR feedback và chính sách baseline

1. Pin rule pack/tool versions.
2. Tích hợp scanner vào PR CI với quyền read-only.
3. Tạo baseline cho confirmed legacy findings có owner.
4. Chặn **new confirmed high-risk flows** theo policy.
5. Gắn remediation guidance gần finding.
6. Bảo vệ security config/waivers bằng code owners.
7. Theo dõi time-to-triage và precision để giảm noise.

### Giai đoạn 3 — Mở rộng taint/dataflow

1. Bổ sung framework-specific source models.
2. Bổ sung dynamic query/template/DOM/NoSQL sinks.
3. Mô hình hóa approved safe bindings/sanitizers.
4. Kiểm wrapper và shared libraries.
5. Thêm stored input/queue/worker integration tests.
6. Chạy full scans định kỳ.
7. Reconcile findings khi runtime/dependencies đổi.

### Giai đoạn 4 — Enforcement và vận hành lâu dài

1. Tách high-confidence policy gates với review-only candidates.
2. Có documented break-glass/exception process.
3. Theo dõi waiver expiry và legacy remediation.
4. Kết nối incident response với rule improvements.
5. Định kỳ review tool quality và coverage gaps.
6. Test release/staging controls không phụ thuộc lint.
7. Báo cáo metrics theo risk/coverage, không chỉ finding count.

### 43.1. Không chờ đủ rules mới bắt đầu

Một rule bắt chính xác `request → eval` có thể ngăn rủi ro cao ngay. Quan trọng là **đừng tuyên bố coverage vượt năng lực** của rules đang dùng.

### 43.2. Đổi chính sách theo rủi ro, không theo cảm tính

Các đội có thể khác exposure. Rules cho API public và worker có secrets có thể cần gate mạnh hơn build tooling trusted. Tuy nhiên mọi ngoại lệ phải có reason/owner/evidence.

## 44. Từ incident tới regression rule: vòng phản hồi

Một ví dụ xảy ra:

~~~text
Nguồn: Webhook payload
  -> service lưu template string trong database
  -> worker render như template source
  -> engine evaluate dynamic template syntax
~~~

Sau sự cố, một nhóm có thể chỉ sửa worker hiện tại. Một chương trình DevSecOps tốt còn biến bài học thành **cơ chế ngăn bug mới**:

### 44.1. Thu thập bằng chứng an toàn

Ghi code path, source field, parser/template engine, các quyền runtime và impacted services. Dùng synthetic payload thay secrets thật trong tests/training.

### 44.2. Fix root cause

Đổi template source do user điều khiển thành **trusted template ID + data variables**; nếu cần template editor, thiết kế restricted grammar/sandbox/quotas riêng. Không chỉ cấm vài token trong template text.

### 44.3. Viết regression tests

- Unit test invalid template selector bị reject.
- Template renderer dùng trusted source.
- Worker không compile raw webhook data.
- Auth/tenant checks trước đọc record.
- Output escaping đúng HTML/URL/JS contexts.
- Zero unauthorized file/network/process calls.
- Fallback/error path fail closed.

### 44.4. Viết security lint rule

Tìm dynamic template source API tại những packages đang dùng; model webhook/DB fields là candidate sources; flag wrapper/call paths khi có evidence. Thêm safe/unsafe fixtures.

### 44.5. Đưa vào CI và review

Chạy shadow, triage false positives, áp new-finding gate, ghi owner/waivers và scan những services dùng chung renderer.

### 44.6. Xác minh không bỏ sót đường khác

Tìm email templates, notification previews, report generators và workflows tương tự. Scanner chỉ phát hiện mẫu đã model; security review/DAST/integration tests cần tiếp tục.

### 44.7. Đo hiệu quả

Theo dõi số new instances bị ngăn trước merge, time-to-fix, false positives, parse coverage và waiver age. Nếu lỗ hổng cùng class vẫn tái phát, kiểm lý do: rule sai, scope thiếu, CI bị skip hay người dùng chuyển sang một sink mới.

## 45. Tổng kết

**Security lint** là cách biến những nguyên tắc chống injection thành **phản hồi sớm, có thể lặp lại và được quản trị** trong quy trình DevSecOps. Nó có thể phát hiện những APIs có khả năng diễn giải dữ liệu như cú pháp: SQL/NoSQL raw query, shell command, dynamic template, DOM HTML, eval, deserialization, LDAP/XPath/regex hoặc LLM tool dispatch. Nhưng **một lời gọi API nguy hiểm chỉ là điểm bắt đầu**: để đánh giá thực tế cần truy nguồn dữ liệu, các transforms, ngôn ngữ đích, reachability và quyền runtime.

Bộ rules nên có **ID, mục tiêu rõ, scope, safe/unsafe fixtures, owner, version và remediation guidance**. Kết hợp lexical checks với AST/taint/SAST khi cần; chạy IDE/PR quick scans, codebase-wide scans định kỳ và integration tests cho những ranh giới linter không thể xác minh. CI phải báo rõ scanner success, files scanned và parse failures; không coi `0 findings` là bằng chứng an toàn nếu rule pack rỗng hoặc scanner bỏ qua files.

Để security lint tồn tại lâu dài, cần **triage phân biệt false positives/negatives, policy-as-code, baseline cho nợ cũ, waivers có bằng chứng và thời hạn, merge gates phù hợp và vòng phản hồi từ incident tới rule regression**. Một cảnh báo phải chỉ được đường sửa cụ thể: parameter binding, allowlisted SQL structure, fixed executable/argv, trusted templates, contextual output encoding, typed DSL hoặc server-owned tool registry cùng authorization. Những phương án này **thu hẹp khả năng user điều khiển cú pháp**, thay vì chỉ làm sạch vài ký tự.

Đối với module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`, security lint là công cụ **ngăn tái xuất hiện lỗi code-as-data ở quy mô đội ngũ**, không phải lớp bảo vệ cuối cùng. Runtime parser/API an toàn, authorization, least privilege, browser/proxy/network controls và tests có quan sát side effects vẫn là những ranh giới bảo mật quyết định. Mục tiêu của DevSecOps không phải “không còn cảnh báo”, mà là **giảm những đường dữ liệu chưa tin cậy có thể trở thành lệnh, truy vấn hoặc hành động vượt quyền trước khi chúng đến production**.
