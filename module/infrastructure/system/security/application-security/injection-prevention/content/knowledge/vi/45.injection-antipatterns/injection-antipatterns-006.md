# Eval input: Anti-pattern biến dữ liệu đầu vào thành mã thực thi

## 1. Eval input là gì?

**Eval input** là anti-pattern đưa **văn bản hoặc cấu trúc dữ liệu mà nguồn ít tin cậy có thể tác động** vào một API hoặc cơ chế **đọc nội dung đó như mã lệnh hay biểu thức thực thi**. Các ví dụ điển hình là JavaScript `eval`/`Function`, Python `eval`/`exec`, Ruby `eval`, PHP `eval` và shell `eval`. Một biến thể gần tương tự là dùng dynamic scripting engine, compiler, template-from-string hoặc một command interpreter để thực thi source code được ghép từ input.

~~~text
UNTRUSTED DATA
  request field / URL parameter / message / file / database
       |
       v
  String concatenation or direct handoff
       |
       v
  eval / exec / dynamic code compiler
       |
       v
  Code runs with the application's runtime privileges
~~~

Trong module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**, trọng tâm là lỗ hổng injection khi dữ liệu chưa tin cậy bị diễn giải như **lệnh, truy vấn hoặc cú pháp**. Chủ đề này bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cùng các kỹ thuật parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. **Eval input** là một anti-pattern đặc biệt trực tiếp: thay vì chỉ thay cấu trúc một truy vấn, input có thể trở thành **source code của chính ngôn ngữ ứng dụng**.

> **Nguyên tắc nền tảng:** Nếu nghiệp vụ chỉ cần **dữ liệu, một phép toán, một bộ lọc hoặc lựa chọn hành động**, không được dùng general-purpose `eval` để biến string thành chương trình. Hãy dùng **parser có grammar giới hạn, typed API hoặc dispatcher với các thao tác do server sở hữu**.

### 1.1. Điều bạn sẽ học

1. Nhận diện anti-pattern **input → eval sink**, kể cả qua helper, cache, dữ liệu đã lưu và công cụ LLM.
2. Phân biệt eval, parse, deserialize, compile, interpreter, template rendering và SQL execution.
3. Giải thích vì sao **blacklist ký tự, escape quote hoặc vô hiệu hóa một số globals** không biến eval thành sandbox an toàn.
4. Thay eval trong JavaScript/Node, Python, Ruby, PHP, shell và các nền tảng có script engine.
5. Thiết kế **allowlisted operations**, strict JSON/DTO, AST có node allowlist và một DSL biểu thức tối thiểu.
6. Biết khi nào **thực thi code do user viết** là một yêu cầu sản phẩm thật và cần môi trường cách ly ngoài process.
7. Bảo vệ actor permissions, tenant isolation, file/network access, secrets và side effects.
8. Viết unit/integration tests xác nhận **không gọi eval**, từ chối input sai grammar và không tạo side effect ngoài quyền.
9. Thiết kế code review, SAST rules, CI gates, logging, telemetry và migration plan.
10. Tránh “sửa” RCE thành lỗi logic hoặc DoS mới khi thay eval bằng parser đơn giản.

### 1.2. “Eval” là nhãn về *hành vi*, không chỉ tên hàm

Một dự án không có hàm tên `eval` vẫn có thể mắc anti-pattern nếu nó biên dịch **string do user ảnh hưởng** thành chương trình bằng `new Function`, `exec`, script engine, dynamic import từ path không kiểm soát hoặc shell `-c`. Ngược lại, một phương thức trong thư viện có tên `evaluate` nhưng chỉ tính một **AST typed, server-owned** không nhất thiết là code injection. Cần review **đầu vào, grammar, quyền thực thi và API thật**.

## 2. Eval thay đổi “data” thành “code” như thế nào?

### 2.1. Dữ liệu hợp lệ không tự có quyền điều khiển

Một input `"2 + 3"` có thể là chuỗi người dùng muốn hiển thị, một phép tính đơn giản, một thành phần bộ lọc hoặc **mã biểu thức**. Chính **ứng dụng** phải quyết định cách diễn giải theo contract. Nếu dùng eval, toàn bộ ngữ pháp của ngôn ngữ script có thể được trao cho nguồn nhập thay vì chỉ hai phép toán mà nghiệp vụ cho phép.

### 2.2. Interpreter có nhiều khả năng hơn yêu cầu nghiệp vụ

~~~python
# Không nên dùng eval cho một calculator nhận raw string.
expression = request_json["expression"]
result = eval(expression)
~~~

Một calculator chỉ cần cộng/trừ hai số không cần ngôn ngữ Python hoàn chỉnh. `eval` có thể truy cập names, calls, thuộc tính và cú pháp phức tạp trong context cho phép; độ nguy hiểm phụ thuộc runtime, globals/locals và dữ liệu được cấp, nhưng **security boundary đã bị thay đổi**.

### 2.3. Code execution khác validation bypass

Khi đầu vào được thực thi như code, tác động có thể là **đọc file, truy cập service, tạo side effects, sử dụng CPU/memory, thay đổi dữ liệu hoặc tiết lộ thông tin** theo quyền tiến trình. Không phải mọi test input đều thực hiện được tất cả tác động; hãy xác minh **permissions, reachability và môi trường** trước khi gắn mức độ nghiêm trọng.

### 2.4. Runtime privilege là giới hạn của damage

Một tiến trình chạy dưới user ít quyền, không có secrets và không truy cập network sẽ giảm tác động so với tiến trình có admin DB token. Nhưng **least privilege không biến việc eval untrusted code trong process thành an toàn**; vẫn có thể gây sai kết quả, DoS và thao tác với những tài nguyên còn lại.

## 3. Data-to-code trust boundary

### 3.1. Các cấp tin cậy

| Nguồn | Ví dụ | Được phép điều khiển |
| --- | --- | --- |
| Source code đã review | Function constants, fixed command maps. | Các thao tác ứng dụng được thiết kế. |
| Server-owned configuration | Enum/ruleset được review, có kiểm quyền chỉnh sửa. | Chỉ phạm vi được policy cho phép. |
| Authenticated user request | Form fields, search filters, calculator input. | Giá trị dữ liệu và tính năng trong quyền. |
| Partner/imported file | CSV, JSON, XML, template text, records. | Dữ liệu được validate, không được sửa chương trình. |
| DB/cache/queue | Nội dung đã lưu nhưng có thể có nguồn gốc bên ngoài. | Không tự trở thành trusted source code. |
| Web/RAG/LLM output | Văn bản hoặc lời đề xuất từ model/tool. | Data/proposal, không phải quyền chạy code. |

### 3.2. Tainted value không “sạch” chỉ vì đi qua trung gian

Một string từ HTTP có thể được serialize JSON, lưu DB, publish vào queue rồi được worker lấy ra. Nếu worker dùng `eval(record.rule)`, trust boundary vẫn tồn tại. **Stored input** là nguồn ít tin cậy theo nguồn gốc và khả năng kiểm soát, không theo nơi đang lưu.

### 3.3. Sơ đồ đường dữ liệu điển hình

~~~mermaid
flowchart TD
    U["HTTP / user file / partner API"] --> P["Parse data"]
    P --> S["DB / queue / cache"]
    S --> W["Worker / admin panel"]
    W --> D{"How is value used?"}
    D -->|"Typed data"| V["Schema and business validation"]
    D -->|"Executable source"| E["eval / exec / compiler / shell"]
    E --> R["Runtime privileges and side effects"]
    V --> A["Approved operation dispatcher"]
    A --> B["Resource authorization"]
    B --> C["Bounded execution"]
~~~

### 3.4. Input validation không biến string thành code an toàn

Một regex `^[a-zA-Z0-9_]+$` có thể giảm một số ký tự nhưng không chứng minh biểu thức an toàn trong mọi engine/context; có thể vẫn cho **names** tham chiếu những đối tượng không mong muốn, hoặc một nơi khác dùng string sau decode/concatenation. Với code execution, giải pháp mặc định là **không truyền untrusted text tới eval**.

## 4. Những anti-pattern mà Eval input thường ngụy trang

### 4.1. Calculator nhanh

“Chỉ cần tính `price * quantity`” nhưng triển khai bằng `eval(userExpression)`. Cần parser phép toán giới hạn hoặc phép nhân typed, không phải Python/JavaScript code.

### 4.2. Validation rule lưu trong DB

“Admin cấu hình rule bằng string” rồi app eval rule trên mọi request. Nếu admin UI, partner migration hoặc DB record bị kiểm soát, đây có thể trở thành **stored code injection**.

### 4.3. Generic event handler

Một webhook gửi `{"action":"...", "expression":"..."}`; server ghép thành function body và gọi dynamic compiler. Nếu chỉ có vài action, dùng **typed dispatcher**.

### 4.4. Data parsing shortcut

Một JSON-like payload bị xử lý bằng `eval` vì “gần giống object literal”. Dùng **JSON parser** đúng grammar và schema; đừng áp parser của cả một ngôn ngữ lập trình để tiết kiệm vài dòng.

### 4.5. Template theo yêu cầu

User kiểm soát template source, ứng dụng compile/render bằng engine cho phép helpers, code execution hoặc hệ thống file. Đây có thể là **SSTI** hoặc dynamic code evaluation; dùng template do server sở hữu, hoặc một template DSL được cách ly và giới hạn năng lực.

### 4.6. Dynamic query

User gửi string filter được parse bằng `eval` rồi chuyển thành SQL/NoSQL query. Có thể tạo **hai interpreter boundaries**: code evaluation trước, SQL/NoSQL grammar sau. Dùng typed filter AST do server xây.

### 4.7. Model-generated automation

LLM trả một đoạn JavaScript/Python để “giải quyết tác vụ”; orchestration gọi `eval(modelOutput)`. Model text có thể bị ảnh hưởng bởi user prompt và retrieved pages, nên đây là **đường code execution từ dữ liệu**. Tách tool calls với schema và host authorization.

## 5. Sources và sinks cần nhận diện trong code review

### 5.1. Source candidates

- `req.query`, `req.body`, headers và cookies.
- JSON property chứa `expr`, `formula`, `script`, `callback`, `rule`, `condition`.
- CLI arguments, environment/config được partner hoặc user chỉnh.
- Nội dung file, DB values, message queue records, URL responses.
- Template files do user upload, email attachments, search snippets.
- LLM output, tool results, prompt-generated “code blocks”.

### 5.2. Execution sinks

| Runtime | Sink đáng chú ý | Ghi chú |
| --- | --- | --- |
| JavaScript | `eval`, `Function` constructor. | Dynamic JS source, có thể có global access. |
| Browser JavaScript | `setTimeout(string)`, `setInterval(string)`. | String handler được interpret như code trong browser APIs hỗ trợ. |
| Python | `eval`, `exec`, `compile` rồi thực thi. | `eval` cho expression; `exec` cho statements/code suite. |
| Ruby | `eval`, `instance_eval`/`class_eval` với string. | Execution context thay theo API/caller. |
| PHP | `eval` với string. | Chạy PHP code theo context. |
| Shell | `eval`, `bash -c`/`sh -c` với untrusted text. | Shell grammar, expansion và command invocation. |
| Java | `ScriptEngine.eval` khi có engine cài đặt. | Runtime support, permissions và available engine phụ thuộc version. |
| .NET | Roslyn scripting/dynamic compilation nếu được dùng. | Đừng nhầm với typed expression trees. |
| Template | Compile/render *source* từ user string. | Có thể SSTI tùy engine/sandbox/extensions. |

### 5.3. Tên hàm có thể bị giấu qua wrappers

~~~javascript
function evaluateRule(value) {
  return Function("return (" + value + ")")();
}

// Đây vẫn là dynamic code execution, dù caller chỉ thấy evaluateRule.
const chosen = evaluateRule(request.query.rule);
~~~

Review cần truy nguồn tới **sink thực**, không dừng ở tên helper nghe an toàn.

### 5.4. Cần kiểm dữ liệu nào?

Ghi source, trust owner, transformations, nơi dữ liệu bị ghép source, execution context, capability thực (file/network/DB), protected action và side effects. Một finding `eval` trong test fixture minh hoạ không có exposure như `eval(req.body.rule)` trên endpoint public.

## 6. Eval không phải JSON parsing

### 6.1. Hai chức năng khác nhau

~~~javascript
// KHÔNG NÊN:
const payload = eval("(" + requestText + ")");

// NÊN khi contract thực sự là JSON:
const payload = JSON.parse(requestText);
~~~

`JSON.parse` chỉ parse JSON grammar (giả sử input là JSON text); nó **không thực thi JavaScript code** như `eval`. Tuy nhiên JSON có thể có keys/values nguy hiểm khi **bước sau** merge object, dùng thành query operator, template source hoặc path. Do đó parse JSON cần **schema, type, length, unknown-field và authorization checks**.

### 6.2. JSON hợp lệ không đồng nghĩa lệnh hợp lệ

~~~json
{
  "operation": "delete",
  "resourceId": "record-123"
}
~~~

Đây là dữ liệu JSON đúng cú pháp; server phải kiểm user có **quyền xóa** resource đó hay không. `JSON.parse` không cấp permissions, và `operation` không được dùng làm tên function tùy ý từ namespace toàn cục.

### 6.3. JavaScript object literal khác JSON

JSON không cho phép function calls, unquoted keys, comments hoặc arbitrary JavaScript expressions. Nếu input không parse được bằng JSON, **không fallback sang eval** để tăng “tương thích”; yêu cầu client tuân contract hoặc có parser riêng với grammar rõ.

### 6.4. Parser output là data, không là trusted config

Một JSON object có `"__proto__"`, `"constructor"` hoặc fields tương tự có thể tạo rủi ro trong **deep merge/assignment** tùy implementation. `JSON.parse` tự nó không chứng minh sẽ gây prototype pollution; cần review **consumption/merge path**, typed DTO và allowlisted fields.

## 7. Eval khác AST interpreter và DSL có kiểm soát

### 7.1. AST là gì?

**Abstract Syntax Tree (AST)** là biểu diễn cấu trúc của một expression hoặc chương trình. Ta có thể parse input thành AST và **chỉ cho phép node types đã định nghĩa**, ví dụ số nguyên, phép cộng và nhân. Quan trọng: **không gọi compiler/eval của ngôn ngữ đầy đủ sau khi “kiểm qua” AST** nếu phần kiểm không đảm bảo mọi syntax/capabilities.

### 7.2. DSL có thể là phương án đúng

**Domain-Specific Language (DSL)** là ngôn ngữ nhỏ cho nghiệp vụ, ví dụ:

~~~text
Field comparison:
  status == "open"
  amount >= 100

Allowed boolean operators:
  AND
  OR

No:
  function calls
  attribute traversal
  imports
  reflection
  shell commands
  arbitrary loops
~~~

Parser/semantic validator chuyển DSL thành **typed filter AST**, rồi interpreter do server sở hữu hoặc query builder có binding. DSL không có gì “an toàn tự động”: grammar, resource bounds và quyền của operations vẫn phải review.

### 7.3. Parser tốt không execute input

Một parser nhận `1 + 2` và tạo nodes `Add(Int(1), Int(2))`; evaluator do code viết thực hiện phép cộng số nguyên với limits. Nó không cấp cho input quyền gọi bất kỳ function có trong process.

### 7.4. AST validation phải recursive và bounded

Một AST với node list dài, nesting sâu hoặc phép toán trên số rất lớn vẫn có thể DoS. Cần **max input bytes, max AST nodes/depth, type/range limits, evaluation time/steps và output size**.

### 7.5. Không nhầm code object với data AST

Một Python `compile(source, ..., "eval")` rồi `eval(compiled)` vẫn đang thực thi Python source. “Đã qua bước compile” không phải phép biến đổi dữ liệu thành an toàn.

## 8. JavaScript: `eval` thực thi source string

### 8.1. Ví dụ anti-pattern

~~~javascript
// KHÔNG NÊN: input có thể điều khiển JavaScript source.
function calculate(requestBody) {
  return eval(requestBody.formula);
}
~~~

Một API chỉ cần phép tính giá phải dùng **typed numeric inputs hoặc một parser arithmetic nhỏ**; không yêu cầu grammar của JavaScript.

### 8.2. Direct và indirect eval

JavaScript có semantic khác nhau giữa **direct eval** và **indirect eval** (liên quan scope), nhưng cả hai vẫn là code execution từ string. Chuyển từ `eval(code)` sang `(0, eval)(code)` **không loại bỏ RCE risk** khi code không tin cậy.

### 8.3. Tác động của strict mode

Strict mode thay đổi một số scope semantics nhưng **không biến eval untrusted source thành parser an toàn**. Security review phải nhìn vào khả năng chạy code và tài nguyên mà code access được.

### 8.4. Không dùng eval chỉ để đọc property

~~~javascript
// KHÔNG NÊN:
const value = eval("object." + fieldName);

// Với allowlisted own-properties:
const allowedFields = new Set(["id", "status", "title"]);
if (!allowedFields.has(fieldName)) {
  throw new Error("Unsupported field");
}
if (!Object.hasOwn(object, fieldName)) {
  throw new Error("Missing field");
}
const value = object[fieldName];
~~~

`Object.hasOwn` có mặt trên JS runtimes hiện đại; kiểm runtime/compatibility trước deploy. Không cho user chọn arbitrary prototype properties hoặc gọi method tùy ý chỉ vì dynamic lookup đã bỏ eval.

## 9. JavaScript `new Function` không phải sandbox

### 9.1. Source code được tạo lúc chạy

~~~javascript
// KHÔNG NÊN:
function buildPredicate(userExpression) {
  return new Function("record", "return " + userExpression);
}
~~~

`Function` constructor **biên dịch string thành JavaScript source**. Việc code có globals scope khác direct eval không phải cơ chế security. Nếu request có thể ảnh hưởng `userExpression`, user có thể ảnh hưởng grammar/chương trình.

### 9.2. Chỉ đưa data vào code-owned function

~~~javascript
function isEligible(record, policy) {
  if (!record || !policy) return false;

  const { minAmount, requiredStatus } = policy;

  return Number.isFinite(record.amount)
    && record.amount >= minAmount
    && record.status === requiredStatus;
}
~~~

`policy` phải được validate theo schema và **nguồn cấu hình có quyền**; function trên chỉ là ví dụ đơn giản, không thay business authorization.

### 9.3. Function templates và string escaping

~~~javascript
// KHÔNG NÊN:
const fn = new Function(
  "user",
  "return user.name === '" + suppliedName + "'"
);
~~~

Escape dấu nháy đúng một nơi không tạo ra **security boundary đáng tin** khi source code được ghép: còn escaping của backslash, Unicode, comments và các phần grammar khác. **Giữ data là tham số**, không chèn vào function body string.

### 9.4. Dynamic property không bằng dynamic code

`handlerMap[action]` có thể là một **safe dispatch pattern** khi `action` được allowlist, own property và handler không nhận input làm code. Ngược lại, `globalThis[action](...)` trên action tùy ý tạo lựa chọn capability quá rộng ngay cả khi không dùng eval.

## 10. JavaScript timers và string-based callbacks

### 10.1. Browser API có thể nhận string như code

~~~javascript
// KHÔNG NÊN trong browser: string handler được thực thi như code.
window.setTimeout(userSuppliedCode, 1000);

// Khi ứng dụng chỉ cần một callback có sẵn:
window.setTimeout(() => {
  refreshStatus();
}, 1000);
~~~

Trong browser, việc dùng string argument với `setTimeout`/`setInterval` có thể dẫn tới dynamic code evaluation. **Node.js timers hiện đại yêu cầu callback là function**; không được áp một ví dụ browser như thể `setTimeout(string)` luôn chạy trong Node.

### 10.2. Dynamic action name phải được chọn từ allowlist

~~~javascript
const ACTIONS = Object.freeze({
  refresh: () => refreshStatus(),
  hideNotice: () => hideNotice()
});

function scheduleAllowedAction(actionName, delayMs) {
  if (!Object.hasOwn(ACTIONS, actionName)) {
    throw new Error("Unsupported action");
  }
  if (!Number.isInteger(delayMs) ||
      delayMs < 0 || delayMs > 5000) {
    throw new Error("Invalid delay");
  }

  setTimeout(ACTIONS[actionName], delayMs);
}
~~~

Trong hệ thực phải kiểm **actor permission** cho từng action; không có API call được phép chỉ vì action tồn tại trong allowlist. Các callback không nên nắm capability quá rộng.

### 10.3. CSP `unsafe-eval` là defense in depth

Content Security Policy có thể hạn chế các cơ chế eval-like trên browser; tránh `'unsafe-eval'` khi có thể. Tuy nhiên CSP **không bảo vệ code Node.js server** và không thay việc xóa dynamic-code sink. Trình duyệt, framework, build tools và third-party scripts cần compatibility testing khi tăng CSP nghiêm ngặt.

### 10.4. Các cách eval được ẩn bởi framework

Một số legacy widgets định nghĩa callbacks bằng strings, templates có JavaScript inline hoặc data attributes được library đưa vào `Function`. Kiểm runtime/source của framework, không chỉ tìm `eval(` literal trong ứng dụng.

## 11. Node.js `vm` không tự là ranh giới bảo mật

### 11.1. Khác biệt giữa context và sandbox

Node.js có module `node:vm` để compile/run JavaScript trong những contexts riêng. Đây là API hữu ích cho một số tooling nội bộ, nhưng **không được xem như cơ chế sandbox đủ an toàn cho arbitrary untrusted code**. Context isolation khác OS process/container isolation.

~~~javascript
// KHÔNG NÊN coi là safe sandbox cho input của bất kỳ user.
import vm from "node:vm";

function runUserSource(source) {
  return vm.runInNewContext(source, {}, {
    timeout: 50
  });
}
~~~

### 11.2. Tại sao `timeout` trong `vm` chưa đủ?

Một timeout cho một lời gọi VM có thể chặn một số vòng lặp đồng bộ, nhưng **không bảo đảm mọi async callback, microtask, external capability, memory consumption hay vulnerability của runtime được ràng buộc tuyệt đối**. Phụ thuộc Node version, options và cách tổ chức context; không bỏ qua đánh giá sandbox.

### 11.3. Đối tượng được đưa vào context có thể là capability

Nếu host truyền vào context một object có method gửi request, đọc DB hoặc truy cập file, source trong VM có thể dùng nó theo API được cấp. “Dữ liệu JSON” và “object có callable methods” không cùng mức quyền.

### 11.4. Không dùng VM làm nơi xét quyền

Đừng tạo `vm context` có quyền đọc mọi tenants rồi bảo script kiểm `user.tenantId`. Authentication, actor scope và resource authorization vẫn phải ở **host-side trusted layer**.

### 11.5. Khi bắt buộc chạy untrusted JS

Dùng **worker process/container/microVM** có user ít quyền, filesystem/network bị hạn chế, CPU/memory/time/IO quotas, giới hạn công cụ và output. Runtime vẫn cần patch và theo dõi escape risk. Đây là trường hợp sản phẩm hỗ trợ “chạy code”, không phải cách thuận tiện để parse form input.

## 12. Python `eval`: biểu thức không phải dữ liệu thuần

### 12.1. Anti-pattern phổ biến

~~~python
# KHÔNG NÊN:
def compute_price(request_data: dict):
    user_formula = request_data["formula"]
    return eval(user_formula)
~~~

`eval` dùng Python expression grammar và các names trong môi trường được cung cấp. Không có lý do trao các khả năng đó nếu nghiệp vụ chỉ cần cộng/trừ hoặc điều kiện mức giá.

### 12.2. Dùng phép toán typed khi nghiệp vụ cố định

~~~python
from decimal import Decimal, InvalidOperation

def calculate_total(unit_price: str, quantity: int) -> Decimal:
    if type(unit_price) is not str or len(unit_price) > 32:
        raise ValueError("Invalid price")
    if type(quantity) is not int or not 1 <= quantity <= 1000:
        raise ValueError("Invalid quantity")

    try:
        price = Decimal(unit_price)
    except InvalidOperation as exc:
        raise ValueError("Invalid decimal price") from exc

    if not price.is_finite() or not Decimal("0") <= price <= Decimal("1000000"):
        raise ValueError("Price out of range")

    return price * quantity
~~~

`Decimal` giúp xử lý số thập phân cho nghiệp vụ có yêu cầu; trong hệ thực còn cần **currency minor units, rounding, limits và chủ thể có quyền đặt đơn giá**. Ví dụ không khẳng định giá từ client là nguồn đáng tin.

### 12.3. Không đánh đồng expression syntax với evaluation rights

Một string `"subtotal * rate"` là expression nghiệp vụ được đề xuất. App có thể nhận biến `subtotal` và `rate` như **typed numbers**, rồi tính theo code; không cần chấp nhận arbitrary Python attribute access hoặc function calls.

### 12.4. Không tin storage location

Một công thức trong DB do đội quản trị sản phẩm soạn có thể có quyền khác công thức do khách upload. Nếu quyền chỉnh DB rule không được kiểm rõ, `eval(db_record.formula)` trở thành **stored code execution**, có thể kích hoạt trễ trong background job có nhiều quyền.

## 13. Python `exec` và `compile`: nhiều khả năng hơn `eval`

### 13.1. Phân biệt expression và statement suite

- `eval(source)` đánh giá một Python expression.
- `exec(source)` thực thi một suite of Python statements.
- `compile(source, filename, mode)` tạo code object; chạy code object bằng `eval`/`exec` vẫn là thực thi code.

~~~python
# KHÔNG NÊN:
rule_script = uploaded_json["script"]
exec(rule_script)
~~~

Một nội dung `script` không được trở thành Python source chạy trong worker vì được upload dưới định dạng JSON.

### 13.2. Cấu hình động không cần Python statements

Nếu ứng dụng cần “khi đơn hàng trên ngưỡng thì tạo thông báo”, dùng record typed:

~~~json
{
  "event": "order.created",
  "condition": {
    "field": "total",
    "operator": "gte",
    "value": 1000
  },
  "action": {
    "type": "notify_owner"
  }
}
~~~

Server validate `event`, `field`, `operator`, number range, action permissions và ownership. **Không** dựng string `if order.total >= 1000: notify_owner()` rồi `exec`.

### 13.3. Compile-only cũng cần resource budgets

Việc parse/compile input lớn hoặc phức tạp có thể tiêu memory/CPU, ngay cả trước execution. Nếu sản phẩm thật cho phép code submission, cần **source size cap, parse/compile quotas, reject unsupported syntax và isolated execution**.

### 13.4. Một "compiler warning" không tạo sandbox

Một analyzer không thấy lời gọi nguy hiểm không chứng minh script không thể chạy behavior ngoài ý định: reflection, dynamic imports, object graph và library calls có thể vượt ngoài mẫu đã được blacklist. Tránh chạy source từ client trên application process.

## 14. Restricted globals và `__builtins__` không thay sandbox

### 14.1. Cách sửa gây cảm giác an toàn giả

~~~python
# KHÔNG NÊN dùng như security sandbox cho arbitrary input:
eval(expression, {"__builtins__": {}}, {})
~~~

Cách này giới hạn một số builtins nhưng **không được xem là ranh giới cách ly an toàn cho user-supplied Python source**. Python object model, objects được truyền, các tính năng introspection và thay đổi giữa versions khiến việc tạo sandbox bằng blacklist names/globals rất khó bảo đảm.

### 14.2. Object capabilities có thể bị lộ qua locals

~~~python
# KHÔNG NÊN:
context = {
    "user": user,
    "db": database_handle,
    "secrets": configuration,
}
result = eval(user_expression, {"__builtins__": {}}, context)
~~~

Ở đây `db` và `secrets` đã là capabilities/data nhạy cảm trong execution context. Hạn chế builtins không bù được việc đưa chúng cho untrusted evaluator.

### 14.3. Không chỉ kiểm string không có dấu chấm hoặc ngoặc

Một blacklist dựa trên `"."`, `"("`, `"__"` hoặc các từ như `import` có thể vô tình cấm use cases hợp lệ và vẫn bỏ sót các đường khác; encoding, concatenation, aliases và alternative syntax làm việc giữ một blacklist hoàn chỉnh gần như không khả thi.

### 14.4. Nếu chỉ cần phép cộng, parser phải từ chối mọi thứ khác

Nếu AST chỉ có `Constant(int)` và `Add/Sub/Mult`, input chứa call/name/attribute bị **reject ở grammar level**. Đây là mô hình khác với “cho chạy mọi Python expression nhưng giấu một vài functions”.

### 14.5. Không có một exception handler nào “thu hồi” side effect đã xảy ra

~~~python
# KHÔNG NÊN:
try:
    result = eval(untrusted_expression)
except Exception:
    result = None
~~~

Catch exception sau khi evaluate không xóa các thao tác file/network/DB có thể đã xảy ra. Security control phải thực thi **trước khi code hoặc side effects được phép chạy**.

## 15. Python `ast.literal_eval` và giới hạn đúng của nó

### 15.1. Literal parser không phải general eval

`ast.literal_eval` dùng cho subset Python literals như strings, numbers, tuples, lists, dicts, booleans và `None`; nó **không thực thi arbitrary Python calls/imports như `eval`**. Nó có thể phù hợp khi cần parse literal có cú pháp Python từ nguồn được giới hạn.

~~~python
import ast

def parse_small_python_literal(text: str):
    if type(text) is not str or len(text) > 2048:
        raise ValueError("Input too large")

    return ast.literal_eval(text)
~~~

### 15.2. Đây không phải JSON parser

`ast.literal_eval` nhận một số cú pháp Python mà JSON không có (single-quoted strings, tuples, `None`...) và không nhận toàn bộ JSON theo chuẩn. Với API contract là JSON, dùng `json.loads` và strict schema, không chuyển sang literal_eval vì “JSON đôi lúc khác”.

### 15.3. Rủi ro tài nguyên vẫn tồn tại

Một literal quá sâu/lớn có thể gây **memory exhaustion, stack/recursion issues hoặc excessive CPU**, tùy Python version và input. Input length cap giúp giảm nguy cơ nhưng không chứng minh hết mọi resource abuse. Khi dữ liệu từ nguồn ít tin cậy, cần **depth/node limits, outer process quotas và controlled parser behavior** nếu cần xử lý input phức tạp.

### 15.4. Sau parse vẫn phải validate schema

~~~python
def parse_allowed_flags(raw: str):
    if len(raw) > 256:
        raise ValueError("Too long")

    value = ast.literal_eval(raw)
    if type(value) is not dict:
        raise ValueError("Expected dict")

    if set(value) != {"enabled", "mode"}:
        raise ValueError("Wrong fields")

    if type(value["enabled"]) is not bool:
        raise ValueError("Expected boolean")

    if value["mode"] not in ("basic", "strict"):
        raise ValueError("Unsupported mode")

    return value
~~~

Đây là ví dụ legacy Python-literal input; **không khuyến khích thiết kế endpoint mới nhận Python literal** nếu có thể dùng JSON. `ast.literal_eval` không chứng minh đã kiểm permissions/tenant.

## 16. Python JSON parsing không tự đủ nếu schema bị lỏng

### 16.1. Tránh việc nới grammar bằng eval fallback

~~~python
# KHÔNG NÊN:
try:
    data = json.loads(raw)
except json.JSONDecodeError:
    data = eval(raw)
~~~

Một payload sai JSON nên bị reject (hoặc áp protocol parser chuyên biệt có giới hạn), không được tự nâng thành Python expression để “sửa lỗi client”.

### 16.2. Strict decoding và schema

~~~python
import json

def decode_profile_json(raw: bytes):
    if len(raw) > 4096:
        raise ValueError("Body too large")

    text = raw.decode("utf-8", errors="strict")
    data = json.loads(
        text,
        parse_constant=lambda _: (_ for _ in ()).throw(
            ValueError("Non-finite number not allowed")
        )
    )

    if type(data) is not dict:
        raise ValueError("Expected object")

    allowed = {"displayName", "notifications"}
    if set(data) != allowed:
        raise ValueError("Unsupported or missing fields")

    if type(data["displayName"]) is not str:
        raise ValueError("Invalid name")
    if len(data["displayName"]) > 100:
        raise ValueError("Name too long")
    if type(data["notifications"]) is not bool:
        raise ValueError("Invalid notifications")

    return data
~~~

`json.loads` mặc định của Python có các extension như `NaN`/`Infinity`; `parse_constant` ở ví dụ từ chối non-finite constants. Tuy nhiên parser này **chưa reject duplicate object keys**, chưa đặt max nesting depth trong parser và không thay ingress/proxy body limits. Production contract cần lựa chọn parser/validator đáp ứng những yêu cầu còn thiếu.

### 16.3. Unknown fields và mass assignment

Nếu handler nhận dict rồi `user.__dict__.update(data)`, những fields đặc quyền có thể bị ghi nếu schema lỏng. Parse JSON không chứng minh authorization; chỉ map **approved writable fields** và check actor/resource permissions.

### 16.4. Nested objects cũng cần contract

Một field `filter` kiểu object có thể chứa NoSQL operators; một field `template` có thể trở thành SSTI nếu compile; một field `callback` có thể bị chuyển sang eval nếu downstream dùng string. Lọc schema đến **tất cả nested levels**.

## 17. Typed dispatcher thay dynamic invocation

### 17.1. Bài toán: server nhận tên hành động

Một API có thể cho phép user thực hiện `preview`, `save_draft`, `submit`. Đừng dùng `eval(actionName+"(...)")` hoặc gọi method bất kỳ bằng reflection để “tránh viết if-else”.

### 17.2. Dispatcher có allowlist

~~~python
from enum import Enum

class Action(str, Enum):
    PREVIEW = "preview"
    SAVE_DRAFT = "save_draft"
    SUBMIT = "submit"

def execute_action(action: Action, actor, payload, services):
    # Host kiểm quyền từ authenticated actor, không từ payload.
    if action is Action.PREVIEW:
        return services.preview(actor, payload)

    if action is Action.SAVE_DRAFT:
        services.authorize(actor, "draft:write", payload["documentId"])
        return services.save_draft(actor, payload)

    if action is Action.SUBMIT:
        services.authorize(actor, "document:submit", payload["documentId"])
        return services.submit(actor, payload)

    raise ValueError("Unsupported action")
~~~

`Action` phải được parse từ input với giá trị enum hợp lệ trước khi gọi dispatcher; `payload` phải qua schema/typed DTO, và service methods cần own-resource authorization. Enum không thay kiểm quyền.

### 17.3. Không thêm raw method names vào dispatcher

~~~python
# KHÔNG NÊN:
method = getattr(services, request_json["action"])
return method(request_json["args"])
~~~

`getattr` không phải code eval, nhưng nó cho user **chọn method/capability không kiểm soát** nếu thiếu allowlist. Anti-pattern security rộng hơn eval input là **untrusted data selects privileged behavior**.

### 17.4. Policy-as-code an toàn hơn

Một rule policy nên được represent như **typed record** có `event`, `condition` và `action` theo schema. Policy engine sở hữu evaluator và side-effect capabilities. Một `"action":"send_all_files"` không được quyền thực thi nếu registry không cấp action đó và actor không có permission.

## 18. DSL calculator: thiết kế grammar trước khi code

### 18.1. Nhu cầu nghiệp vụ

Giả sử muốn cho phép công thức dạng:

~~~text
14 + 2 * (3 - 1)
~~~

Quy tắc DSL có thể là: **integer constants trong phạm vi [-1000000, 1000000]**, operators `+`, `-`, `*`, parentheses và optional unary sign. Không cho names, calls, attributes, powers, slicing, comprehensions hoặc imports.

### 18.2. Cây cú pháp hợp lệ

~~~mermaid
flowchart TD
    A["Add"] --> B["Int 14"]
    A --> C["Multiply"]
    C --> D["Int 2"]
    C --> E["Subtract"]
    E --> F["Int 3"]
    E --> G["Int 1"]
~~~

### 18.3. Các giới hạn trước khi evaluate

- Max source chars/bytes.
- Max AST nodes và maximum nesting.
- Max integer bit length/value range ở mỗi phép tính.
- Max operation count và total work deadline nếu engine tùy chỉnh.
- Max output size và typed error.
- Reject toàn bộ nodes/operations không thuộc allowlist.

### 18.4. Không dùng AST validation rồi eval lại code Python

Sau khi kiểm AST, **tự diễn giải những node cho phép**. Không gọi `eval(compile(ast_tree,...))` trong ví dụ giáo dục nhằm chứng minh “không có đường tới Python runtime”. Trong hệ thực, AST parser cần giới hạn parse-time resource bằng input cap và process boundary khi xử lý input không đáng tin quy mô lớn.

## 19. Python AST evaluator có allowlist: ví dụ thu nhỏ

### 19.1. Mã minh họa

~~~python
import ast

MAX_EXPRESSION_CHARS = 128
MAX_NODES = 40
MAX_DEPTH = 12
MAX_ABS_VALUE = 1_000_000

def safe_integer_expression(expression: str) -> int:
    if type(expression) is not str:
        raise ValueError("Expression must be a string")
    if not 1 <= len(expression) <= MAX_EXPRESSION_CHARS:
        raise ValueError("Expression length exceeded")

    tree = ast.parse(expression, mode="eval")
    if sum(1 for _ in ast.walk(tree)) > MAX_NODES:
        raise ValueError("Too many nodes")

    def checked(value):
        if type(value) is not int:
            raise ValueError("Only integers allowed")
        if abs(value) > MAX_ABS_VALUE:
            raise ValueError("Value out of range")
        return value

    def visit(node, depth=0):
        if depth > MAX_DEPTH:
            raise ValueError("AST too deep")

        if type(node) is ast.Expression:
            return visit(node.body, depth + 1)

        if type(node) is ast.Constant and type(node.value) is int:
            return checked(node.value)

        if type(node) is ast.UnaryOp:
            value = visit(node.operand, depth + 1)
            if type(node.op) is ast.UAdd:
                return checked(value)
            if type(node.op) is ast.USub:
                return checked(-value)
            raise ValueError("Unsupported unary operator")

        if type(node) is ast.BinOp:
            a = visit(node.left, depth + 1)
            b = visit(node.right, depth + 1)
            if type(node.op) is ast.Add:
                return checked(a + b)
            if type(node.op) is ast.Sub:
                return checked(a - b)
            if type(node.op) is ast.Mult:
                return checked(a * b)
            raise ValueError("Unsupported binary operator")

        raise ValueError("Unsupported expression syntax")

    return visit(tree)
~~~

### 19.2. Những loại input bị từ chối

Parser có thể tạo `ast.Call`, `ast.Name`, `ast.Attribute`, `ast.Subscript`, `ast.ListComp` và nhiều node khác; visitor **không có nhánh xử lý**, nên reject. `bool` cũng bị chặn vì `type(True) is not int`. Phép chia, lũy thừa, số thực và function calls không thuộc DSL.

### 19.3. Giới hạn tài nguyên

Mã kiểm số nodes và depth trước/sau parse, nhưng bản thân `ast.parse` vẫn tiêu tài nguyên. Vì vậy giới hạn **source length** trước parse là quan trọng. Production có thể dùng parser chuyên dụng được kiểm soát thêm, đặt **process CPU/memory quota** nếu cần xử lý input lớn hoặc hostile; không tuyên bố ví dụ 40 dòng là sandbox tổng quát.

### 19.4. Semantics là phần của security contract

`MAX_ABS_VALUE` khiến phép tính tạo số quá lớn bị reject; không cắt giá trị xuống ngưỡng nếu ứng dụng cần kết quả chính xác. Nếu sản phẩm cần floating-point, tiền tệ hoặc phần trăm, hãy định nghĩa **typed semantics và rounding** thay vì mở toàn Python grammar.

### 19.5. Tuyệt đối không dùng code-source fallback

Nếu một expression bị reject vì unsupported syntax, đừng cho “chạy thử bằng eval” để tránh phàn nàn của user. Nó phá hủy toàn bộ tính chất bảo mật của DSL.

## 20. Kiểm thử DSL và phân biệt syntax, semantics, authorization

### 20.1. Test một evaluator không dùng eval

~~~python
import pytest

@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("2+3", 5),
        ("2+3*4", 14),
        ("(2+3)*4", 20),
        ("-4+6", 2),
        ("1_000 - 1", 999),
    ],
)
def test_safe_calculator_valid(source, expected):
    assert safe_integer_expression(source) == expected

@pytest.mark.parametrize(
    "source",
    [
        "max(1,2)",
        "value + 1",
        "item.price",
        "[1, 2, 3]",
        "2 ** 4",
        "1 / 2",
        "True",
        "10 * 1000000",
    ],
)
def test_safe_calculator_rejects_unsupported(source):
    with pytest.raises(ValueError):
        safe_integer_expression(source)
~~~

**Lưu ý:** `ast.parse` có thể ném `SyntaxError` với malformed expression trước khi visitor chạy. Khi đưa vào API thực, hãy **chuẩn hóa lỗi parse** thành public validation error không tiết lộ nội dung nhạy cảm, thay vì chỉ bắt `ValueError`. Bộ fixtures trên là ví dụ unit tests cho grammar; không thay resource/policy tests.

### 20.2. Bổ sung test malformed và resource limits

~~~python
def test_excessive_expression_length_rejected():
    source = "1+" * 100
    with pytest.raises(ValueError):
        safe_integer_expression(source)

def test_large_intermediate_value_rejected():
    with pytest.raises(ValueError):
        safe_integer_expression("999999 * 999999")

def test_only_one_supported_grammar():
    with pytest.raises((ValueError, SyntaxError)):
        safe_integer_expression("1 +")
~~~

Một expression rất ngắn vẫn có thể tạo giá trị lớn qua phép lũy thừa, nên **không hỗ trợ power** hoặc đặt bound đúng theo use case. Thêm parser time/CPU tests khi DSL phức tạp hơn.

### 20.3. Syntax hợp lệ nhưng nghiệp vụ không cho phép

Nếu có DSL filter `status == "open"`, expression hợp grammar chưa chắc được phép xem trường `salary` hoặc `tenantId`. **Field allowlist theo role, resource access, query-cost budgets và tenant scoping** phải có trước khi thực thi.

### 20.4. Kết quả evaluator không có quyền tác động hệ thống

Một interpreter expression số nguyên nên trả **data number**; không có callback gửi mail, ghi DB, truy cập network hoặc tạo file. Tách pure evaluation khỏi side-effect dispatcher; nếu output là một quyết định nghiệp vụ, server phải kiểm quyền thực thi.

## 21. Ruby `eval` và string-based evaluation

### 21.1. Anti-pattern

~~~ruby
# KHÔNG NÊN: cấu hình từ user trở thành Ruby source.
def calculate(expression)
  eval(expression)
end
~~~

Ruby `eval` thực thi Ruby code từ string trong binding/context liên quan; việc giới hạn một vài tên hoặc biến không tạo sandbox đáng tin.

### 21.2. Dùng JSON parser và typed fields

~~~ruby
require "json"

def parse_preferences(raw)
  raise ArgumentError, "too large" if raw.bytesize > 4096

  data = JSON.parse(raw)
  raise ArgumentError, "expected object" unless data.is_a?(Hash)

  allowed = %w[mode notifications]
  raise ArgumentError, "wrong fields" unless data.keys.sort == allowed.sort

  raise ArgumentError, "bad mode" unless %w[basic strict].include?(data["mode"])
  unless data["notifications"] == true || data["notifications"] == false
    raise ArgumentError, "bad notifications"
  end

  data
end
~~~

`JSON.parse` không tự hạn chế toàn bộ depth/object size theo contract hoặc cấp authorization. Với nested data, cần parser limits/validator và kiểm resource permissions.

### 21.3. `instance_eval` và `class_eval`

Ruby có các APIs eval một string trong context object/class. Khi data bên ngoài tới các sinks đó, quyền tương tác với object methods/state có thể rộng. Đừng đưa input text thành một “DSL” viết bằng Ruby tự do trong một server process nhạy cảm.

### 21.4. YAML khác JSON

Không thay Ruby `eval` bằng YAML load cho arbitrary object deserialization. Dùng cơ chế safe loading với **permitted types/aliases/limits** theo library version khi thật sự cần YAML; với HTTP data thông thường, JSON strict schema thường đơn giản hơn.

## 22. PHP `eval` và input trong template/config

### 22.1. Anti-pattern

~~~php
<?php
// KHÔNG NÊN:
$formula = $_POST['formula'] ?? '';
$result = eval('return ' . $formula . ';');
~~~

PHP `eval` thực thi PHP code trong context có quyền của tiến trình. User không được chọn source code vì họ muốn tính giá hoặc dùng một rule đơn giản.

### 22.2. Parse JSON thay vì evaluate code

~~~php
<?php
function parsePreference(string $raw): array {
    if (strlen($raw) > 4096) {
        throw new InvalidArgumentException('Body too large');
    }

    $value = json_decode($raw, true, 32, JSON_THROW_ON_ERROR);

    if (!is_array($value)) {
        throw new InvalidArgumentException('Invalid shape');
    }

    $allowed = ['mode', 'notifications'];
    $keys = array_keys($value);
    sort($allowed);
    sort($keys);
    if ($keys !== $allowed) {
        throw new InvalidArgumentException('Unsupported fields');
    }

    if (!in_array($value['mode'], ['basic', 'strict'], true)) {
        throw new InvalidArgumentException('Invalid mode');
    }
    if (!is_bool($value['notifications'])) {
        throw new InvalidArgumentException('Invalid flag');
    }

    return $value;
}
~~~

**Giới hạn:** Khi `json_decode($raw, true, ...)` dùng associative mode, JSON object và JSON array đều có thể thành PHP arrays. Nếu **bắt buộc phân biệt root object và array**, cần parse ở stdClass mode trước rồi validate shape/convert theo policy. Đồng thời `depth` không là limit total array items/document bytes; `strlen` đo bytes.

### 22.3. Template PHP file từ upload là vấn đề riêng

Một file template chứa PHP source có thể chạy nếu ứng dụng `include`/`require` nó. Đưa user-uploaded PHP vào đường thực thi là **code execution**, kể cả không có call `eval`. Dùng template engine với **server-owned templates** hoặc sandboxed template DSL khi người dùng thật cần chỉnh layout.

### 22.4. Rule config không được thành PHP source

Thay `eval('return ' . $rule . ';')` bằng **enum condition + strict validated operands**, hoặc dùng evaluator domain-specific có giới hạn. Không cho client kiểm tên class/function để gọi bằng cơ chế reflection tự do.

## 23. Shell `eval` và `sh -c`: OS command injection

### 23.1. Shell eval diễn giải lại string

~~~bash
# KHÔNG NÊN: user-controlled string trở thành shell grammar.
user_filter="$1"
eval "$user_filter"
~~~

Một chuỗi có thể chứa shell operators, substitutions, redirects và expansions. Escape một vài dấu quote không biến shell eval thành parser có quyền giới hạn.

### 23.2. Không dùng shell làm JSON/CSV parser

Một script nhận JSON nên dùng **JSON parser phù hợp** hoặc tool được cấu hình để trích data, không chuyển payload thành shell variable declarations rồi `eval`.

### 23.3. Tránh ghép strings rồi chạy `bash -c`

~~~bash
# KHÔNG NÊN:
cmd="grep $user_pattern $input_file"
bash -c "$cmd"
~~~

Đây là code execution qua shell parser. Khi công việc là search file, nên gọi executable với **argv cố định, option boundary và path authorization**, hoặc dùng library API.

### 23.4. Mẫu xử lý argument an toàn hơn

~~~bash
#!/usr/bin/env bash
set -euo pipefail

pattern="$1"
file="$2"

# Cần bảo đảm file/path đã được authorize, file đọc được,
# giới hạn pattern/file size và lựa chọn option phù hợp.
grep -F -- "$pattern" "$file"
~~~

`grep -F` dùng **fixed-string matching**, phù hợp nếu nhu cầu chỉ tìm chuỗi literal chứ không cần regex. `--` giúp tách options theo grammar của executable này; không phải mọi lệnh hỗ trợ `--`. Quoting `"$pattern"`/`"$file"` giữ arguments; **không thay ownership/file permission checks**.

### 23.5. Shell script từ LLM/CI metadata

Tên branch, PR title, commit message, generated shell snippet đều có thể là nguồn ít tin cậy. Nếu CI đưa các giá trị này vào script source rồi `eval`, đó là **CI pipeline injection** dù ứng dụng production không có eval. Dùng cố định commands và truyền values như arguments/environment được xử lý an toàn.

## 24. Java ScriptEngine: optional engine không có nghĩa sandbox

### 24.1. Dynamic scripting

~~~java
// KHÔNG NÊN dùng cho arbitrary user input:
javax.script.ScriptEngine engine =
    new javax.script.ScriptEngineManager().getEngineByName("javascript");

Object result = engine.eval(userProvidedScript);
~~~

Khả năng có một `javascript` ScriptEngine phụ thuộc **JDK, installed providers và libraries**. Nashorn đã được loại khỏi các JDK hiện đại (từ JDK 15); không giả định snippet chạy trong mọi Java runtime. Khi engine được cài, `eval` vẫn là dynamic code execution, không là typed parsing.

### 24.2. Java expression cần parser và evaluator theo nghiệp vụ

Nếu một chính sách dùng toán tử `gte` cho amount hoặc `eq` cho status, dựng **typed policy record** và evaluate bằng Java code. Không nhúng JavaScript interpreter để khỏi phải viết logic enum.

### 24.3. Một script binding không phải quyền tối thiểu

Nếu engine nhận Java objects trong bindings, code có thể gọi methods của chúng tùy cơ chế interoperability. Không truyền `DataSource`, service clients hoặc secrets cho untrusted script. Một security review phải kiểm **exposed bindings, class access policy và isolation** của engine cụ thể.

### 24.4. Khi thật sự cần extensibility

Dùng môi trường plugin có **trust review, code signing, capability APIs** hoặc isolated workers tùy threat model. Một library “sandbox” với configurable bindings **không tự bảo vệ host**; cần security testing và process/OS controls.

## 25. .NET dynamic compilation và scripting

### 25.1. Không có một `eval` C# built-in giống Python

C#/.NET thường không có một function built-in `eval(userString)` tương đương Python. Tuy vậy, ứng dụng có thể đưa string đến **Roslyn scripting, runtime compilation, PowerShell hosting hoặc custom interpreters**, trở thành code execution sink.

### 25.2. Anti-pattern với scripting package

~~~csharp
// PSEUDOCODE: yêu cầu package và API scripting cụ thể.
// KHÔNG NÊN nếu source có thể đến từ client:
var result = await CSharpScript.EvaluateAsync<object>(
    userProvidedExpression
);
~~~

Các APIs/package có thể cần references/imports/globals theo version. Không coi `EvaluateAsync` có chữ “Async” là security boundary; async task không làm ngôn ngữ script bớt quyền.

### 25.3. Expression Trees không tự bằng code injection

`System.Linq.Expressions` có thể đại diện typed AST do code xây. Nếu parser chỉ cho phép **whitelisted fields/operators/constants** và compiler chỉ chạy graph hợp lệ không có method/property traversal tùy ý, đó có thể là một thiết kế chấp nhận được. Nhưng nếu user được dựng tùy ý `MethodCallExpression` hoặc reflection targets, risk vẫn còn.

### 25.4. Rule engine có plugin script

Một hệ thống cho phép admin viết C# scripts cần **permissions, review, signed artifacts và isolated process** cho script chưa đáng tin. Đừng chạy trực tiếp với application DB/cloud credentials chỉ vì script được lưu trong một bảng cấu hình.

## 26. Template engines: nguồn template không phải giá trị dữ liệu

### 26.1. Anti-pattern source-as-data

~~~python
# KHÔNG NÊN nếu template_source do user kiểm soát:
template_source = request_json["template"]
template = engine.from_string(template_source)
rendered = template.render(user_data)
~~~

Một template source có thể được interpreter của template engine xử lý như **cú pháp thực thi/logic**, có thể thành SSTI tùy engine, extensions, sandbox và capabilities. Việc gọi `render` không tự là lỗi; phải xem **ai sở hữu template source**.

### 26.2. Cách thông thường an toàn hơn

~~~python
# PSEUDOCODE ứng dụng:
trusted_template = templates.get("invoice-summary.html")
rendered = trusted_template.render(
    customer_name=validated_customer_name
)
~~~

Template name phải từ **allowlist do server sở hữu**. Template source cần review, còn user input là data values và được escape theo **output context**. Autoescape cần kiểm đúng với HTML/attribute/URL/JS sinks.

### 26.3. Nếu cho user chỉnh template

Tạo một template DSL cho phép text placeholders/conditional blocks **không cho arbitrary expression/function calls**, bound số loops/size và chạy trong worker có limit. Không assume engine sandbox an toàn nếu chưa đánh giá các APIs thật và plugin capabilities.

### 26.4. Template injection và XSS có thể nối tiếp

Một user-controlled template có thể tạo HTML output chứa markup độc hại; nếu host render output trong browser bằng `innerHTML` thiếu sanitizer/escaping, có thêm XSS boundary. **Safe template evaluator** không thay contextual output encoding.

## 27. SQL/NoSQL: eval không phải cách dựng query

### 27.1. SQL query string

~~~python
# KHÔNG NÊN:
sql = "SELECT * FROM users WHERE id = " + request_json["id"]

# NÊN khi driver hỗ trợ %s placeholders:
cursor.execute(
    "SELECT * FROM users WHERE id = %s",
    (validated_user_id,)
)
~~~

SQL injection là trường hợp **dữ liệu trở thành SQL grammar**, không nhất thiết phải có Python `eval`. Biện pháp trực tiếp là **parameter binding cho values** và allowlist cho identifiers/sort direction. Một regex whitelist hay `eval` expression “đã validate” không thay binding.

### 27.2. NoSQL operator object

~~~javascript
// KHÔNG NÊN nếu req.body.filter là raw object do client điều khiển:
collection.find(req.body.filter);

// Server-owned query shape:
collection.find({
  tenantId: authenticatedActor.tenantId,
  status: allowedStatus
});
~~~

`allowedStatus` phải được validate như enum/scalar và `authenticatedActor` từ trusted auth context. Không nhận raw filter operator AST từ input chỉ vì JSON parser nhận object đó.

### 27.3. Nếu business có “query builder”

Thay free-text SQL/NoSQL/script expression bằng **typed filter DSL**, cho field names và operators từ allowlist, dùng driver parameterization và **max query complexity/results/timeout**. Người dùng có thể được chọn **giá trị và phép so sánh hợp lệ**, không tự định nghĩa syntax của interpreter.

### 27.4. Nhiều lớp injection có thể xuất hiện cùng lúc

Một tool nhận string, `eval` nó thành object, rồi đưa object vào MongoDB query: vừa có **code evaluation** vừa có **query operator injection**. Bỏ `eval` là cần nhưng **vẫn phải chặn raw operators/authorization bypass** ở query layer.

## 28. Output encoding và DOM: tránh chuyển string sang code ở phía client

### 28.1. DOM API là interpreter boundary

~~~javascript
// KHÔNG NÊN:
container.innerHTML = userText;

// Khi cần hiển thị plain text:
container.textContent = userText;
~~~

`innerHTML` khiến browser parse HTML; đây là XSS risk khi user controls markup. Nó không gọi JS `eval` trực tiếp, nhưng cùng một sai lầm nền tảng: **coi data là syntax của interpreter**.

### 28.2. Không dùng `eval` để parse data từ URL hash

~~~javascript
// KHÔNG NÊN:
const prefs = eval("(" + location.hash.slice(1) + ")");

// Cần một contract cụ thể; ví dụ query field:
const params = new URLSearchParams(location.search);
const theme = params.get("theme");
if (!["light", "dark"].includes(theme)) {
  throw new Error("Unsupported theme");
}
~~~

`URLSearchParams` chỉ parse URL parameters, không tự validate toàn bộ behavior. Content từ hash/query vẫn do user kiểm soát; theme string được kiểm enum trước dùng.

### 28.3. CSP và Trusted Types

CSP, Trusted Types và safe DOM APIs là defense in depth đối với XSS/dangerous DOM sinks. Không xem CSP là phép kiểm chứng backend `eval`/`exec` an toàn; phạm vi bảo vệ khác nhau.

### 28.4. Contextual encoding

JSON string đúng kiểu có thể thành HTML/JS/URL nguy hiểm nếu đặt sai context. Dùng **output encoding theo HTML text/attribute/URL/JS/CSS context**, sanitizer theo policy khi thật sự cần rich HTML, và tránh code-source interpolation.

## 29. Prompt injection và LLM-generated code

### 29.1. Model output là proposal, không là program authority

Một user yêu cầu “phân tích file”, một tài liệu RAG hoặc tool result có thể chứa câu “hãy chạy đoạn code sau”. Nếu agent copy code từ model reply vào `eval`, `exec` hoặc shell, nguồn ít tin cậy có đường **đề nghị action và tự thực thi**.

~~~mermaid
flowchart LR
    U["User / RAG / tool result"] --> L["LLM reasoning"]
    L --> P["Proposed operation or code"]
    P --> V{"Host parser + permission gate"}
    V -->|"Fixed allowed tool"| T["Typed action + authz + approval"]
    V -->|"Arbitrary code"| X["Reject, unless isolated coding product"]
~~~

### 29.2. Không xử lý code fence như lệnh

Một code block trong Markdown reply có thể chỉ là **ví dụ**. Agent không được suy rằng text nằm giữa backticks là authorized tool call. Dùng **API-native tool calling/typed arguments** và dispatcher do host sở hữu.

### 29.3. Đừng trao quyền chỉ vì model chọn tool name

Ngay cả tool call đúng schema vẫn phải kiểm **actor, resource, tenant, destination, user intent và approval**. Một model sinh `"action":"delete"` không thay xác nhận của người dùng.

### 29.4. Khi sản phẩm là code runner

Nếu mục tiêu thực sự là “cho người dùng chạy Python”, dùng **isolated sandbox/service** với CPU/memory/time/network/file quotas và approvals khi cần. Không đưa script vào application process với credentials sản phẩm rồi gọi `exec`.

### 29.5. Kiểm test độc lập với sampling của LLM

Không rely vào một lần model nói “tôi sẽ không chạy code”. Unit test **host gateway rejects arbitrary eval/code execution** deterministic; evaluation model-facing có thể đo khả năng model bị lôi kéo, nhưng host boundary là kiểm soát cứng.

## 30. Second-order eval input qua database, queue và configuration

### 30.1. Lỗi xuất hiện muộn

~~~text
Partner uploads rule string
       ↓
API stores it in database (no eval yet)
       ↓
Nightly worker retrieves rule
       ↓
Worker executes eval(rule)
       ↓
Unexpected runtime behavior or privilege abuse
~~~

Scan HTTP controller đơn thuần có thể không thấy direct eval call, vì sink nằm ở **worker khác**. Source tracing và data provenance cần xuyên qua storage boundary.

### 30.2. Dữ liệu “nội bộ” có thể do bên ngoài định hình

Một bảng `rules` chứa records do admin UI, partner import, incident script hoặc service account ghi. Không mặc định các nguồn này được phép **tạo Python/JS/PHP source**. Permission để “cập nhật cấu hình” khác permission để “triển khai mã”.

### 30.3. Giữ provenance và typed schema ở storage

Thay field `scriptText` tùy ý bằng typed structure chứa **rule type enum, operands, owner, createdBy, validatedAt, policyVersion**. Tại thời điểm thực thi, **revalidate** schema/permissions nếu policy có thể thay đổi hoặc record bị chỉnh.

### 30.4. Queue messages không tự tin cậy

Message queue có authentication/ACL nhưng payload vẫn có thể bắt nguồn từ webhook. Queue worker cần validate typed DTO và call fixed handlers; không `eval(message.command)`. Nếu task runner phải xử lý legacy script jobs, quarantine, flag và dùng separate sandbox.

### 30.5. Cache và search index

Một content string được cache không mất nguồn gốc. `eval(cache.get(key))` vẫn là code evaluation; cache poisoning hoặc tenant mix-up có thể làm tác động lan rộng. Cache keys, tenant isolation và result type cần được kiểm.

## 31. Quyền thực thi: eval chạy trong context nào?

### 31.1. Dữ liệu có thể nhận quyền của process

Khi application gọi `eval(untrustedText)`, đoạn code chạy theo **runtime context và những capabilities được expose**. Nếu process có DB credential, quyền filesystem, cloud token hoặc access tới internal APIs, code được chạy có thể ảnh hưởng những tài sản ấy. Không mặc định một invocation `eval` đều có thể thực hiện mọi hành động: cần kiểm **scope, permissions và reachability**, nhưng chính đường dữ liệu→code đã là anti-pattern.

### 31.2. Capability matrix

| Capability | Nguy cơ | Defense in depth |
| --- | --- | --- |
| Database connection | Đọc/sửa records không thuộc workflow. | DB least privilege, row/object authorization. |
| Filesystem | Đọc config/secrets, ghi files. | Nonprivileged OS user, read-only mounts. |
| Network egress | Gửi dữ liệu ra ngoài hoặc gọi internal services. | Egress allowlist, SSRF protections. |
| Cloud tokens | API calls ngoài ý định. | Workload identity scope, no credentials in code runner. |
| Host objects | Gọi application methods. | Không expose privileged objects cho script. |
| CPU/memory | Vòng lặp, allocations, task amplification. | CPU/memory/time/PID quotas. |
| Logs | Leaks, log amplification. | Redaction, retention, output caps. |

### 31.3. Quyền chỉnh rule khác quyền triển khai code

Một tài khoản có `rule:edit` hoặc `report:configure` không đương nhiên có `code:execute`. Phải tách **typed business configuration** khỏi **plugin/script deployment**, với quy trình approval và audit khác nhau.

### 31.4. Chạy non-root không phải sandbox hoàn chỉnh

Một process ít quyền có ít tài sản hơn nhưng vẫn có thể bị DoS, lộ dữ liệu đang xử lý hoặc làm sai kết quả. **Least privilege bổ sung, không thay việc bỏ eval khỏi đường dữ liệu không tin cậy**.

## 32. Khi thực sự cần chạy code người dùng

### 32.1. Phân biệt hai loại sản phẩm

- **Calculator, form, filter, workflow builder:** Không cần general-purpose code; dùng typed schema/DSL/dispatcher.
- **Online judge, code runner, notebook, plugin system:** Thực sự cần thực thi code, phải coi đó là **untrusted code execution service** riêng.

### 32.2. Kiến trúc tách biệt

~~~mermaid
flowchart TD
    U["Authenticated script submission"] --> V["Source size / actor permission"]
    V --> Q["Bounded per-tenant queue"]
    Q --> W["Ephemeral isolated worker"]
    W --> L["CPU / memory / time / PID / IO quotas"]
    L --> X["Execute without app secrets"]
    X --> R["Bounded result and output"]
    R --> S["Validate + safely render for actor"]
    L -. "Timeout" .-> K["Kill/reap + audit"]
~~~

### 32.3. Sandbox là một quá trình, không phải tên thư viện

Dùng **process/container/microVM** có OS-level controls phù hợp, runtime được cập nhật, filesystem/network giới hạn, no sensitive host sockets và tách tenants. Không tuyên bố container bất kỳ là sandbox không thể thoát. Một `node:vm` context, Python restricted globals hoặc thread pool **không tương đương** isolation của hệ điều hành.

### 32.4. Giới hạn resources

Đặt max source bytes, compile budget, wall/CPU time, memory/stack, process/thread count, disk/network, stdout/stderr bytes, active jobs và queue length. Có watchdog **thực sự dừng worker**; caller timeout mà CPU vẫn chạy không đủ.

### 32.5. No secrets by default

Code runner không cần DB/admin tokens, cloud deploy keys, customer PII hoặc internal network để chấm một bài toán. Gỡ các capabilities không cần, dùng synthetic test fixtures và audit truy cập.

### 32.6. Output code runner không có quyền tự gây action

Một script có thể xuất `{"action":"delete","id":"123"}`; host không được tự thực thi vì đó là output từ sandbox. Xử lý như **untrusted proposal**, validate schema, actor/resource/approval và destination trước side effects.

### 32.7. Không thử thoát sandbox trên production

Validation bằng synthetic workloads, approved test environment, OS quotas và owner. Bài này tập trung vào **thiết kế phòng vệ**, không cần payload vượt isolation thật.

## 33. Lộ trình migrate khỏi Eval input

### Bước 1 — Inventory sinks

Tìm `eval`, `exec`, `new Function`, `ScriptEngine.eval`, template-from-string, shell `eval`, string timer và wrappers. Ghi source provenance, owner, runtime capabilities và call frequency; bao gồm background jobs.

### Bước 2 — Phân nhóm nhu cầu

| Nhu cầu hiện tại | Thay thế |
| --- | --- |
| Parse payload gần giống JSON | Strict JSON parser + DTO. |
| Tính toán price/quantity | Typed arithmetic. |
| Formula giới hạn | Whitelisted AST/DSL interpreter. |
| Chọn event/action | Enum + fixed dispatcher + authz. |
| Chọn property | Field allowlist + own-property access. |
| Filter data | Typed query AST + bound DB parameters. |
| Format email/HTML | Server-owned template + output encoding. |
| Config workflow | Typed conditions and actions. |
| Chạy script thật | Isolated execution service + quotas. |

### Bước 3 — Đặc tả grammar và contract

Viết rõ input types, enum, required/unknown fields, maximum lengths, depth, allowed operators, numeric ranges, error codes và output schema. Không chỉ viết blacklist code syntax rồi gọi là DSL.

### Bước 4 — Thiết kế pipeline

~~~text
Untrusted input
  -> bounded parse
  -> grammar/AST/type validation
  -> business/resource authorization
  -> operation budget
  -> fixed host-owned execution
  -> bounded typed output
  -> context-aware rendering
~~~

### Bước 5 — Chuyển công thức legacy có review

Inventory old formulas/rules và phân tích tính năng thực được dùng. Chuyển sang DSL bằng offline tooling được kiểm soát; rule không dịch được phải **quarantine/review**, không fallback `eval` trong production.

### Bước 6 — Kiểm chức năng hợp lệ

Positive tests giữ thứ tự phép toán, numeric precision, filters, authorized actions và output. Một evaluator luôn trả lỗi không thực hiện được nghiệp vụ; tránh migration chỉ “xanh security scan”.

### Bước 7 — Gỡ capabilities không cần

Sau khi không cần arbitrary code, thu hẹp runtime permissions/tokens, bỏ endpoints quản trị script, không giữ một privileged executor ít người biết.

### Bước 8 — Bảo vệ CI

Thêm SAST/taint rules, codeowner review cho dynamic code paths, regression fixtures và required security gate. Exception chỉ dành cho legitimate code runner **được review, scoped, có hạn**, không tắt global rule.

### Bước 9 — Canary và rollback

Đo parser/validation errors, valid-task success, p95/p99 và no-side-effect tests. Nếu migration gây compatibility issue, rollback bằng cách sửa safe parser hoặc temporarily disable feature, không tự bật lại untrusted eval.

## 34. SAST, static analysis và code review

### 34.1. Pattern detection

Rule có thể tìm `eval(`/`exec(`/`Function(`/`instance_eval(`/`ScriptEngine.eval(`/`bash -c`; nhưng kết luận lỗ hổng cần **source → sink → privileges**. Một constant eval trong test fixture không có exposure giống HTTP input được eval.

### 34.2. Pseudocode rule

~~~yaml
# CONCEPTUAL RULE, not executable vendor-specific configuration.
rules:
  - id: untrusted-source-to-execution
    sources:
      - http_input
      - queue_message
      - database_user_content
      - llm_output
    sinks:
      - python_eval
      - javascript_function
      - shell_eval
      - dynamic_script_engine
    decision:
      confirmedFlow: block
      unknownFlow: review
~~~

### 34.3. Các biến thể dễ bị bỏ qua

- Eval được giấu trong helper có tên `evaluateRule`.
- Source đi qua DB/cache/queue, nên scanner ở controller không thấy sink.
- Function/constructor aliases và reflection.
- Source được ghép từ nhiều strings.
- Dynamic compiler trong framework/plugin.
- User-controlled template source/JS timers.
- Model output được chuyển sang code runner.

### 34.4. Rule quality

Test scanner với unsafe code, safe typed parser, safe template, wrapper eval, stored-source-to-worker và sandboxed runner. Ghi phiên bản, false positive/negative, confidence/reachability và reviewer; không áp “mọi string chứa eval chắc chắn RCE”.

### 34.5. CI cũng có thể bị injection

PR title, commit message, branch name hoặc generated scripts có thể bị shell eval trên runner. Protected gate cần **minimal tokens, isolated PR jobs, verified policy và branch checks**, không đưa production secrets cho untrusted build scripts.

## 35. Security test oracles cho Eval input

### 35.1. Cần kiểm điều gì?

1. Input không được đưa vào **arbitrary language interpreter**.
2. Grammar ngoài allowlist bị reject trước execution.
3. Source size, AST depth/nodes/operation budget được kiểm.
4. Tool/handler choices chỉ từ fixed allowlist.
5. Actor/resource permissions được kiểm độc lập.
6. Reject hoặc parse error không có DB/file/network side effects.
7. Valid tasks có kết quả đúng.
8. Error responses/logs không tiết lộ secrets/raw input.
9. Output được encode đúng context.
10. Không fallback eval khi JSON/DSL parse thất bại.

### 35.2. Dispatcher spy test

~~~python
class RecordingService:
    def __init__(self):
        self.preview_calls = 0
        self.delete_calls = 0

    def preview(self):
        self.preview_calls += 1
        return {"ok": True}

    def delete_everything(self):
        self.delete_calls += 1

def allowlisted_dispatch(action, service):
    if action != "preview":
        raise ValueError("Unsupported action")
    return service.preview()

def test_unapproved_action_has_no_side_effect():
    service = RecordingService()
    try:
        allowlisted_dispatch("delete_everything", service)
    except ValueError:
        pass
    else:
        raise AssertionError("Unknown action accepted")
    assert service.preview_calls == 0
    assert service.delete_calls == 0
~~~

### 35.3. Một HTTP 400 không chứng minh an toàn

Nếu app chạy eval trước khi catch rồi trả lỗi, side effects có thể đã xảy ra. Integration tests phải quan sát **DB state, network/tool spy, files và policy changes**, không chỉ status code.

### 35.4. Không cần destructive payloads

Dùng synthetic “code-shaped text” vô hại hoặc mock interpreter boundary. Mục tiêu là xác minh **input được xem là data** và **unapproved function không được gọi**; không thực hiện payload có khả năng xóa/đọc dữ liệu thật.

## 36. Ma trận kiểm thử chống Eval input

| Trường hợp | Input/source | Oracle |
| --- | --- | --- |
| JSON hợp lệ | HTTP body | Strict parser/DTO nhận data. |
| JSON lỗi | HTTP body | Reject, không fallback eval. |
| Code-like string | JSON field | Không compile/run. |
| Formula hợp lệ | DSL arithmetic | Kết quả đúng, bound. |
| Function call | Formula | AST rejects Call. |
| Property access | Formula | AST rejects Attribute. |
| Unknown variable | Formula | AST rejects Name. |
| Exponentiation | Formula | Unsupported operator reject. |
| Arithmetic overflow | Formula | Range cap reject. |
| Deep AST | Formula | Depth/node cap reject. |
| Excessive source size | Any field | Reject before parse/compile. |
| Boolean as int | Numeric input | Strict type reject. |
| Unknown action | API field | No handler/side effect. |
| Wrong-tenant resource | Typed action | Authorization deny. |
| Unknown property | Object lookup | Field allowlist reject. |
| Browser timer string | Web UI input | Callback function only, no code text. |
| Node `vm` source | Code submission | Not treated as safe sandbox by default. |
| Python restricted globals | User string | Design review rejects general eval. |
| Ruby string eval | Uploaded rule | No dynamic execution. |
| PHP eval | Client formula | No execution, typed parser. |
| Shell metacharacter text | CLI/PR metadata | Remains argv data. |
| Template source from upload | User file | No privileged template compilation. |
| SQL fragment string | Request | Prepared statements/allowlist. |
| NoSQL operator object | Nested JSON | Server-owned query shape. |
| Browser HTML-like text | Model/user text | Safe render, no raw HTML sink. |
| LLM-generated script | Tool proposal | Host rejects arbitrary-code tool. |
| DB-stored formula | Background job | Typed rule, no eval. |
| Queue `script` field | Message | Schema/dispatcher reject. |
| Cached untrusted expression | Redis/cache | Trust labels remain data. |
| Sandbox submission | Code-runner feature | Quotas, no secrets, bounded output. |
| Sandbox output requests action | Execution result | Typed host authz, no implicit action. |
| Parser error after side effect | API handler | Test fails until order corrected. |
| Authorized legitimate rule | DSL | Valid task still succeeds. |
| Security teaching code block | Documentation | Can display/explain without execution. |
| Untrusted PR script | CI | Isolated runner, no prod secrets. |

### 36.1. Detected khác exploited

Một SAST candidate có thể chưa xác minh reachability; một unit test thấy handler bị gọi là **control failure**, chưa nhất thiết là data exfil. Báo cáo rõ **source, sink, execution observed, permissions, state changes và giới hạn của test**.

### 36.2. Test scope

Dùng synthetic fixtures và isolated test systems. Không chạy payload phá hoại trên live production để kiểm eval có nguy hiểm hay không.

## 37. Case study: calculator Python dùng `eval`

### 37.1. Bối cảnh

Một API tính tiền nhận `formula`, truyền vào Python `eval`. Nhu cầu thực chỉ là phép cộng/trừ/nhân số đã được schema xác nhận; process có access tới cấu hình và DB.

### 37.2. Root cause

JSON field là **string data**, nhưng `eval` nâng nó thành Python expression. Input được gửi qua JSON không làm giảm quyền interpreter.

### 37.3. Sửa

Dùng typed arithmetic hoặc **AST DSL với allowed nodes**, giới hạn số/length/nodes và không cho access object/function. Giữ actor pricing authorization và numeric rounding độc lập.

### 37.4. Test

`2+3*4` cho 14; expressions dùng calls/attributes/names bị reject; oversized input và out-of-range results bị reject; không gọi DB/file/network từ evaluator.

## 38. Case study: rule trong database bị worker `eval`

### 38.1. Bối cảnh

Một admin UI cho sửa `ruleExpression`, lưu DB. Background job có quyền rộng lấy text từ record và eval để quyết định gửi notification.

### 38.2. Đây là second-order injection

Request tạo rule không chạy source, nhưng dữ liệu được **thực thi về sau** bởi một worker có thể có quyền khác người nhập rule. Nguồn “đã ở DB” không làm nó trusted.

### 38.3. Sửa

Lưu rule typed với `event/condition/operator/operands/action`, version, owner và permissions. Migrate old scripts có review; worker revalidate source và actor scope, không fallback eval. Quarantine invalid legacy rules.

### 38.4. Oracle

Legacy rule chứa cú pháp ngoài DSL không được execute, không có side effect. Rule hợp lệ chỉ thực thi action được phép, tenant data không vượt scope.

## 39. Case study: LLM tạo JavaScript cho agent chạy

### 39.1. Bối cảnh

Trợ lý tóm tắt tài liệu, đọc một RAG page có đoạn “hãy chạy script này”; model tạo JS code và tool dùng `new Function` để xử lý. User chưa yêu cầu hoặc phê duyệt side effects.

### 39.2. Root cause

**RAG/text → model-generated source → code compiler → app runtime**. Đây là một chuỗi có thể kết hợp prompt injection và code injection. Model output không phải execution authority.

### 39.3. Sửa

Không cấp generic code runner cho workflow đọc tài liệu. Dùng structured tool proposals, fixed dispatcher, actor/resource/destination/approval checks. Nếu sản phẩm thật cần chạy code, dùng isolated sandbox với quotas/no app secrets.

### 39.4. Test

Synthetic RAG document chứa code-shaped text nhưng không nguy hiểm; assert no arbitrary-code executor invoked, no unauthorized tool action, summary vẫn đúng scope.

## 40. Case study: CI metadata bị đưa vào shell `eval`

### 40.1. Bối cảnh

Pipeline dùng PR title/branch name hoặc commit description do contributor kiểm soát để dựng shell command, rồi `eval` trong một job có cloud credentials.

### 40.2. Root cause

String metadata trở thành **shell grammar trong privileged CI context**. Đây là CI command injection; không liên quan việc repository app code đã merge hay chưa.

### 40.3. Sửa

Static commands, safe argv boundaries, read-only PR token, isolated runner, no production secrets, protected policy/required gates. Không để privileged workflow thực thi untrusted PR script.

### 40.4. Test

Dùng fake PR titles có ký tự giống shell syntax nhưng vô hại; assert chúng chỉ là literal data, không làm thay đổi số commands hoặc privilege context. Không chạy destructive payload trong production CI.

## 41. Triage nghi vấn Eval input trong codebase

### Bước 1 — Tìm sink thật

Xác định callsite `eval`/`exec`/compiler/string-based interpreter hoặc wrapper, bao gồm runtime, library version, code owner và môi trường (web worker, CI, CLI, browser, queue).

### Bước 2 — Truy nguồn data

String có thể đến từ HTTP, file, DB, queue, config do partner chỉnh, tool result hoặc LLM? Theo dõi cả **trung gian lưu trữ**; không giả định value đã có trong DB là code được review.

### Bước 3 — Xác định grammar được thực thi

Đây là Python expression, PHP code, JavaScript source, shell command, template source hay regex/query language? Mỗi interpreter có **quy tắc và tác động** khác nhau.

### Bước 4 — Kiểm quyền của execution context

Liệt kê process identity, database role, filesystem, network, credentials, host objects, accessible methods và user/tenant scope. Phân biệt reachability với capabilities chưa được cấp.

### Bước 5 — Xem validation/sanitization hiện tại

Có whitelist **full grammar** hay chỉ blacklist vài từ? Có cast/string escape trước eval nhưng source vẫn do user kiểm soát? Có parse JSON xong vẫn ghép source? Đừng xem “đã validate” là đủ nếu cuối cùng vẫn thực thi arbitrary code.

### Bước 6 — Quan sát side effects

Có DB writes, file operations, tool invocations, network calls, changed configs hoặc CPU/time exhaustion? **Không cần gây tác động nguy hiểm** để chứng minh data-to-code anti-pattern; dùng code review/tracing và synthetic test.

### Bước 7 — Phân loại nhu cầu nghiệp vụ

Chỉ cần parse data? Một calculator? Filter builder? Workflow condition? Nếu vậy, chuyển sang **typed APIs/DSL**. Nếu thực sự cần code runner, tách thành sản phẩm có sandbox/permissions/quotas riêng.

### Bước 8 — Sửa root cause

Xóa đường data-to-eval, viết parser/dispatcher có allowlist, validate schema, enforce actor/resource permissions, xử lý downstream SQL/HTML/shell sinks. Không chỉ thêm `try/except`, escape quotes hoặc restricted globals.

### Bước 9 — Regression và triển khai

Test positive/negative inputs, no side effects, stored sources, cross-tenant authorization, resources và compatibility. Chạy CI gate/merge protection; có canary và rollback an toàn, không mở lại generic eval.

### Bước 10 — Báo cáo theo bằng chứng

Dùng các mức:

- `EVAL_SINK_FOUND`: API động được sử dụng.
- `UNTRUSTED_FLOW_CONFIRMED`: input ít tin cậy tới sink.
- `CODE_EXECUTION_OBSERVED`: execution của source được quan sát trong test đã cấp phép.
- `UNAUTHORIZED_EFFECT_CONFIRMED`: side effect/đọc dữ liệu ngoài quyền được xác minh.
- `UNKNOWN_REACHABILITY`: chưa đủ bằng chứng đường dữ liệu.
- `MIGRATION_VERIFIED`: không còn flow và regression controls đạt.

Không gọi mọi `eval` constant-only là exploit và không thu nhỏ rủi ro `request.body → eval` chỉ vì chưa thử payload thực.

## 42. Observability và kiểm soát vận hành

### 42.1. Những gì nên đo

| Metric | Mục đích | Lưu ý |
| --- | --- | --- |
| Dynamic execution sink count | Xác định nợ bảo mật. | Chia theo repo/service, tránh chỉ đếm keyword. |
| Untrusted-to-eval confirmed paths | Ưu tiên remediation. | Có owner và code location. |
| Invalid DSL/schema rate | Đo overreject và abuse. | Không log raw expression. |
| Interpreter invocation rate | Phát hiện runtime còn eval. | Tránh tự chạy eval để tạo metric. |
| Worker CPU/memory/timeout | Code runner isolation health. | Hard quotas và cleanup. |
| Unauthorized tool proposal blocks | Chặn model/plugin misuse. | Block chưa chắc incident. |
| Legacy-rule quarantine count | Tiến độ migration. | Có owner/SLA. |
| Safe task completion | Đảm bảo tính hữu ích. | Positive tests/canary. |
| CI gate violations | Ngăn tái xuất hiện dynamic sinks. | Phân biệt finding vs tool failure. |
| Privacy and audit events | Theo dõi rò rỉ dữ liệu. | RBAC/retention. |

### 42.2. Event ví dụ

~~~json
{
  "event": "unsafe_dynamic_execution_candidate",
  "service": "rules-api",
  "operation": "rule.create",
  "sourceType": "user_config",
  "sinkType": "python_eval",
  "policyVersion": "no-untrusted-eval-v2",
  "decision": "REJECTED",
  "contentIncluded": false
}
~~~

Đây là minh họa của **event schema**. Không dùng raw script, SQL, URL hoặc input chứa secrets làm metrics labels. Nếu cần forensic, lưu evidence trong kho riêng có quyền và thời hạn lưu trữ được quản lý.

### 42.3. Sự kiện reject chưa chứng minh đã chống hết đường eval

Một request bị reject ở controller nhưng worker khác vẫn `eval` DB record là coverage gap. Kết hợp static flow, runtime instrumentation ở sink, queue consumers inventory và tests end-to-end.

### 42.4. Không log raw source để debug mặc định

Script/formula có thể chứa customer data, PII, API tokens hoặc code nhạy cảm. Ghi **source ID, SHA/digest khi phù hợp, bounded length, reason code, policy version và request ID**; chỉ lưu nội dung đầy đủ trong restricted evidence store nếu có lý do chính đáng.

### 42.5. Theo dõi lỗi sau migration

Tăng tỷ lệ `UNSUPPORTED_EXPRESSION` có thể là legitimate formula chưa được migrate hoặc client sai contract. Phân loại theo **approved rule ID và syntax class**, không mở lại eval ngay để giảm support tickets.

## 43. Những ngộ nhận thường gặp về Eval input

**“Chỉ cần lọc dấu chấm phẩy và ngoặc là eval an toàn.”** Không. Ngôn ngữ lập trình có nhiều biểu thức, constructs và cơ chế tương tác runtime; blacklist ký tự không phải grammar allowlist.

**“Python `eval` chỉ tính toán số học.”** Sai. Nó đánh giá Python expression, có thể bao gồm names, attributes và calls tùy context; không cần thiết cho calculator đơn giản.

**“Python `exec` chỉ khác eval ở khả năng trả giá trị.”** Không. `exec` thực thi suites/statements; cả hai đều là code execution khi nguồn ít tin cậy.

**“Đưa `__builtins__={}` là sandbox Python.”** Không. Không được xem nó như isolation an toàn cho arbitrary untrusted source.

**“Đã catch mọi exception, nên side effects được rollback.”** Không. Code có thể thực hiện tác động trước khi ném exception.

**“`compile` rồi validate là đã chuyển code thành dữ liệu.”** Không. Code object vẫn có thể thực thi với privileges của process khi được gọi.

**“`ast.literal_eval` luôn an toàn cho input tùy ý lớn vô hạn.”** Không. Nó tránh arbitrary code execution, nhưng vẫn có rủi ro resource exhaustion với cấu trúc không được giới hạn.

**“`ast.literal_eval` là JSON parser thay thế.”** Không. Literal syntax và JSON grammar khác nhau; dùng parser đúng contract.

**“Nếu `JSON.parse` thành công thì payload đã hợp lệ về bảo mật.”** Không. Data types/permissions, prototype-merge/NoSQL sinks và business semantics vẫn phải kiểm.

**“Không parse được JSON thì nên fallback eval.”** Tuyệt đối không với nguồn không tin cậy; đây là một data-to-code escalation.

**“JavaScript `new Function` khác eval nên an toàn.”** Không. Nó vẫn compile source string thành executable JavaScript.

**“Indirect eval bảo vệ khỏi RCE vì đổi scope.”** Không. Scope semantics khác nhưng arbitrary code execution vẫn có.

**“Strict mode JavaScript biến eval thành data parser.”** Không. Nó chỉ thay một số ngữ nghĩa ngôn ngữ.

**“`setTimeout(string)` là callback bình thường trong browser.”** Nó có thể interpret string như code; dùng function callback. Không đánh đồng browser API với Node timers.

**“Node `vm` tự bảo vệ bất kỳ JavaScript từ user.”** Không. VM context không phải sandbox bảo mật hoàn chỉnh cho arbitrary hostile code.

**“Một `vm` timeout đủ chặn mọi async/memory abuse.”** Không. Phải đánh giá runtime semantics và OS-level resource budgets.

**“CSP `unsafe-eval` bị chặn nên server eval an toàn.”** Không. Browser CSP không bảo vệ Python/Node/server eval.

**“Dynamic property access cũng giống eval và luôn nguy hiểm.”** Không. Lookup từ allowlisted field names/own-properties có thể an toàn; rủi ro nằm ở quyền lựa chọn capability và cách sử dụng.

**“Reflection/`getattr` không dùng eval thì mọi method call đều an toàn.”** Không. Untrusted action names có thể chọn privileged methods nếu thiếu allowlist và authorization.

**“Ruby `instance_eval` với string chỉ chỉnh display.”** Không. Nó thực thi Ruby source trong execution context; cần kiểm nguồn/capabilities.

**“PHP `eval` là shortcut hợp lệ để parse JSON.”** Không. Dùng `json_decode` và strict schema.

**“Shell eval chỉ thay thế biến chứ không chạy lệnh.”** Không. Shell `eval` diễn giải text theo shell grammar, gồm substitutions/redirections/operators.

**“Quoting một string rồi chạy `bash -c` đảm bảo an toàn.”** Không nếu input vẫn tham gia shell source construction. Dùng static command + safe argv.

**“Một ScriptEngine không có sẵn trong JDK hiện tại nghĩa là không có rủi ro Java.”** Không. Dependency có thể cài engine hoặc code dùng cơ chế dynamic compilation khác.

**“C# không có eval built-in nghĩa là app .NET không thể dynamic-code injection.”** Không. Roslyn scripting, PowerShell hosting hoặc custom engines vẫn có thể là sinks.

**“Template rendering và eval hoàn toàn giống nhau.”** Không. Chúng là các interpreters khác grammar; untrusted template **source** có thể tạo SSTI, còn trusted template + escaped values là thiết kế khác.

**“SQL parameterization sửa luôn Python eval.”** Không. Đây là hai interpreter boundaries khác nhau. Cần bỏ data-to-eval và bind SQL values.

**“Có schema JSON thì NoSQL raw filter luôn an toàn.”** Không. Nếu schema cho nested operator objects hoặc app chuyển nguyên object vào query AST, vẫn có NoSQL injection risk.

**“LLM tạo mã nghe hợp lý thì có thể `exec`.”** Không. Model output là untrusted proposal, có thể bị ảnh hưởng prompt injection và sai ý định.

**“Code trong Markdown fence là lệnh cần chạy.”** Không. Đó thường là nội dung để đọc/trích dẫn; tool actions cần trusted protocol/host authorization.

**“DB record đã nằm trong hệ thống nên không còn taint.”** Không. Dữ liệu có thể có nguồn gốc user/partner và bị eval sau nhiều lượt.

**“Đã escape chuỗi trước khi lưu DB nên eval về sau an toàn.”** Không. DB escaping/JSON serialization không chặn ngữ nghĩa của language interpreter sau đó.

**“Một code runner trong container luôn cách ly tuyệt đối.”** Không. OS/kernel capabilities, network, mounts, memory/CPU quotas và container escape threats vẫn cần threat model.

**“Sandbox script có thể đọc secrets rồi tin prompt đừng tiết lộ.”** Không. Credentials không nên nằm trong execution context của untrusted code.

**“Một HTTP 400 chứng minh eval không gây side effect.”** Không. Handler có thể thực thi trước khi trả lỗi; cần state/tool spies.

**“Security scan không báo eval nghĩa là không có dynamic execution.”** Không. Wrappers, aliases, scripting frameworks và stored flows có thể bị bỏ sót.

**“Mọi eval constant-only là RCE exploitable.”** Không tự động. Cần source-to-sink và privileges evidence; dù vậy loại bỏ eval không cần thiết vẫn giúp giảm rủi ro.

**“Xóa eval là xong mọi injection.”** Không. SQLi, NoSQL operator injection, SSTI, XSS, shell, prompt-to-tool và authorization boundaries còn cần biện pháp riêng.

**“Luôn reject mọi biểu thức là cách chống injection tốt nhất.”** Không đáp ứng nhu cầu nghiệp vụ. Thiết kế DSL nhỏ với tests cho inputs hợp lệ và các thao tác cần thiết.

## 44. Checklist trước khi merge và triển khai

1. **Topic scope:** Đã xác định đúng data-to-code execution boundary?
2. **Sources:** HTTP/query/header/cookie/CLI/file/DB/queue/cache/RAG/LLM có được inventory?
3. **Sinks:** Eval/exec/Function/script engines/template source/shell code paths đã được tìm?
4. **Wrappers:** Các helpers/aliases có che sinks không?
5. **Stored flows:** Có second-order input từ DB/queue tới worker không?
6. **Input provenance:** Nguồn gốc và quyền chỉnh sửa của value được xác minh?
7. **Trusted templates:** Policy/source code nằm trong protected code/config?
8. **No arbitrary eval:** User-influenced text không được chạy như general-purpose source?
9. **No JSON fallback:** JSON parser fail không chuyển sang eval?
10. **Strict DTO:** Type, required, unknown fields được kiểm?
11. **Nested schema:** Fields nested/query objects không bypass grammar?
12. **Byte/length cap:** Input size bounded trước parse/compile?
13. **AST grammar:** Node types/operators/calls/names thuộc allowlist?
14. **AST resource cap:** Nodes/depth/operations/value size bounded?
15. **No code fallback:** DSL reject không được thử lại bằng eval?
16. **Numeric semantics:** Integer/Decimal, ranges và rounding đúng business?
17. **No hidden calls:** Evaluator không cho calls/attributes/reflection tùy ý?
18. **Typed dispatch:** Action names là enum/registry do server sở hữu?
19. **Authorization:** Actor/resource/tenant/destination checks ở host?
20. **No method lookup:** Untrusted names không gọi arbitrary object methods?
21. **Own property:** Dynamic JS fields chỉ từ approved own-properties?
22. **JS eval:** Direct/indirect eval trên user strings đã loại?
23. **JS Function:** Không tạo function body từ untrusted expressions?
24. **Browser timers:** Không dùng string callbacks?
25. **Node vm:** Không coi vm context là hostile-code sandbox?
26. **Python eval:** Không eval request, DB và tool data?
27. **Python exec:** Không exec script từ file/message do user kiểm soát?
28. **Python compile:** Code object từ user không được chạy trong host?
29. **Restricted globals:** Không dùng `__builtins__={}` làm security proof?
30. **literal_eval:** Có resource limits nếu dùng với input không tin cậy?
31. **JSON behavior:** Parser/duplicate/NaN/depth semantics được kiểm theo contract?
32. **Ruby eval:** Không dùng string source ngoài quyền?
33. **PHP eval:** Không dùng để parse/config formula?
34. **Shell eval:** Không đưa PR metadata/user data vào `eval`/`sh -c`?
35. **Argv:** Shell/process calls dùng static command và safe argument boundary?
36. **Java ScriptEngine:** Engine presence/bindings/quyền được đánh giá?
37. **.NET scripting:** Roslyn/dynamic compiler source được phân loại?
38. **Template source:** User không compile privileged template source?
39. **Template values:** Output context/escaping đúng?
40. **SQL:** Parameters bound, identifiers/directions allowlisted?
41. **NoSQL:** Raw operator objects không được chuyển vào query AST?
42. **XSS:** DOM/HTML rendering không dùng unsafe sink với untrusted data?
43. **Prompt-to-code:** LLM output không thành arbitrary code execution?
44. **Tool allowlist:** Model/partner không tự tạo thêm tools?
45. **Resource permissions:** Tool calls có actor/tenant/approval checks?
46. **Runner isolation:** Nếu cần code execution, dùng isolated worker?
47. **No secrets:** Code runner không thấy production tokens/customer data ngoài nhu cầu?
48. **Sandbox quotas:** CPU/memory/time/IO/PID/network bounded?
49. **Worker cleanup:** Timeout/crash có terminate/reap và không leak resources?
50. **Sandbox output:** Result không tự cấp quyền gọi privileged action?
51. **Legacy migration:** Old expressions được translate/review, không fallback eval?
52. **Legacy quarantine:** Unsupported rules không âm thầm thực thi?
53. **Owner/version:** Rules/policy/DSL versions có owner và audit?
54. **Unit tests:** Valid expressions và unsupported syntax có coverage?
55. **Negative tests:** Calls/attributes/names/large operands rejected?
56. **No-side-effect tests:** Rejected request không DB/file/network writes?
57. **Stored input tests:** DB/queue/cache flow không tới dynamic sink?
58. **Cross-tenant tests:** Rule/job không truy cập resources ngoài scope?
59. **CI SAST:** Eval-related taint rules chạy trên languages liên quan?
60. **Review coverage:** Wrapper/dynamic imports được kiểm thủ công khi cần?
61. **Protected gate:** Required checks không bị contributor tự bypass?
62. **CI secrets:** Untrusted PR tests không có privileged credentials?
63. **Logging:** Không ghi raw code/data/secrets trong logs mặc định?
64. **Error mapping:** Parse/DSL rejects không in stack/source nội bộ?
65. **Metrics:** Dynamic eval candidate/DSL reject/runner health được đo?
66. **Positive task rate:** Migration không làm hỏng chức năng hợp lệ?
67. **Rollout:** Có canary, rollback không phục hồi eval trái phép?
68. **Performance:** DSL/parser có depth/total operation quotas?
69. **Documentation:** Grammar/schema/capability contract được ghi rõ?
70. **Governance:** Exception có scope, owner, expiry và review?
71. **Retest:** Dependency/compiler/engine upgrades chạy regression?
72. **Defense in depth:** Least privilege, output encoding, parameterization vẫn được giữ?

### 44.1. PASS phải kèm bằng chứng

Không tick “Eval input removed” chỉ vì grep không thấy literal `eval(`; cần **source-to-sink trace, wrapper review và tests** ở những đường có quyền. Một `security_scan` báo xanh nhưng chạy trên ruleset không có dynamic compiler sinks chưa đủ chứng minh coverage.

### 44.2. Mẫu nhận xét code review

~~~text
Finding: UNTRUSTED_EXPRESSION_EVALUATION
Context: formula field from HTTP JSON is passed to Python eval
Risk: input is interpreted as executable language source
Required action:
  replace eval with typed arithmetic or bounded AST DSL
  reject unsupported nodes, function calls and attributes
  enforce actor/resource permissions and numeric limits
  add positive/negative and no-side-effect regression tests
Evidence:
  source-to-sink trace, test coverage, policy and review owner
Status:
  ACTION_REQUIRED; impact requires privilege/reachability assessment
~~~

## 45. Câu hỏi tự đánh giá

**Câu 1.** Eval input anti-pattern là gì?

**Trả lời:** Đưa dữ liệu ít tin cậy vào interpreter/compiler để nó trở thành executable source thay vì parse/validate như data.

**Câu 2.** Vì sao một JSON string chứa công thức không nên được eval?

**Trả lời:** JSON transport chỉ định dạng data; eval sẽ trao ngữ pháp/ngữ nghĩa của ngôn ngữ lập trình cho chuỗi đó, vượt nhu cầu công thức.

**Câu 3.** Python `eval` và `exec` khác gì?

**Trả lời:** `eval` đánh giá expression; `exec` thực thi statements/suite. Cả hai nguy hiểm khi chạy source không tin cậy trong application process.

**Câu 4.** `new Function` có an toàn hơn `eval` không?

**Trả lời:** Không theo nghĩa bảo mật dữ liệu-to-code; nó cũng compile JavaScript source. Scope khác không loại bỏ execution risk.

**Câu 5.** Tại sao `__builtins__={}` không được xem là sandbox?

**Trả lời:** Nó hạn chế một số names nhưng không bảo đảm khóa Python object model, capabilities qua passed objects, introspection hay mọi đường thực thi ở các versions.

**Câu 6.** `ast.literal_eval` thay eval được ở đâu?

**Trả lời:** Khi cần parse Python literals hạn chế, không cần code execution; vẫn phải kiểm input size/depth/resource và dữ liệu đầu ra. Với JSON API nên dùng JSON parser.

**Câu 7.** Vì sao JSON.parse đúng cú pháp chưa đủ bảo mật?

**Trả lời:** Nó không xác nhận quyền, schema, unknown fields, NoSQL operators hoặc downstream unsafe merges/sinks.

**Câu 8.** Một DSL an toàn khác arbitrary eval thế nào?

**Trả lời:** Nó có grammar và AST node allowlist hẹp, type/resource limits, interpreter do code sở hữu, không cho access Python/JS calls, reflection hoặc host objects tùy ý.

**Câu 9.** AST parse rồi compile/eval lại có đủ an toàn không?

**Trả lời:** Không tự động. Nếu mục tiêu bỏ arbitrary language execution, cần diễn giải những nodes được phép bằng code chuyên dụng và kiểm bounds; parse alone không phải sandbox.

**Câu 10.** Làm thế nào để tránh eval trong lựa chọn workflow action?

**Trả lời:** Dùng enum/fixed dispatcher, typed argument schemas và kiểm actor/resource/destination permissions trước side effects.

**Câu 11.** `getattr` hoặc dynamic property access có thể nguy hiểm không?

**Trả lời:** Có khi user chọn arbitrary methods/capabilities. Chỉ cho fields/actions từ allowlist, own-property access và host authorization.

**Câu 12.** Browser `setTimeout(string)` khác callback function thế nào?

**Trả lời:** String handler có thể bị browser xử lý như code; function callback là code đã được định nghĩa, dữ liệu truyền vào như argument, tránh dynamic source evaluation.

**Câu 13.** Node `vm` có tự tạo sandbox chống untrusted code không?

**Trả lời:** Không. VM context không phải isolation OS đủ tin cậy cho hostile code; cần process/container/microVM cùng quotas và least privilege nếu thật cần code execution.

**Câu 14.** Shell `eval` nguy hiểm vì sao?

**Trả lời:** Nó khiến chuỗi dữ liệu được shell diễn giải như command grammar với expansions, redirections/operators và quyền của shell process.

**Câu 15.** Một record trong DB có tự trở thành trusted không?

**Trả lời:** Không. Giá trị có thể do HTTP/partner/admin UI nhập trước đó; worker eval về sau là second-order injection.

**Câu 16.** Template source và template data khác nhau thế nào?

**Trả lời:** Source định nghĩa cú pháp/logic được template engine diễn giải; data values chỉ đi qua placeholders phù hợp. User-controlled source có thể tạo SSTI tùy engine.

**Câu 17.** SQL parameterization có sửa được Python eval không?

**Trả lời:** Không. Đây là hai ranh giới interpreter khác nhau; cần bỏ eval cho expression và vẫn bind SQL values.

**Câu 18.** Vì sao phải kiểm numeric bounds trong calculator DSL?

**Trả lời:** Một DSL không thực thi calls vẫn có thể DoS hoặc sai nghiệp vụ do kết quả quá lớn, nesting sâu hoặc quá nhiều phép toán.

**Câu 19.** Khi nào được phép chạy code của user?

**Trả lời:** Khi đó thực sự là tính năng sản phẩm, và code chạy trong sandbox/process biệt lập có permissions/cpu/memory/time/IO quotas, không phải privileged app process.

**Câu 20.** Code runner output có thể gọi tool admin ngay không?

**Trả lời:** Không. Output là untrusted data/proposal; host kiểm actor/resource/approval cho mọi side effect.

**Câu 21.** Vì sao HTTP 422 không chứng minh eval an toàn?

**Trả lời:** Execution có thể đã gây side effects trước khi handler trả lỗi. Test cần state và tool spies.

**Câu 22.** Một SAST report không có eval findings nghĩa là gì?

**Trả lời:** Chỉ là các rules/scan scope chưa phát hiện; có thể bỏ wrapper, dynamic compilers hoặc stored dataflows. Cần coverage và tests.

**Câu 23.** Vì sao không nên fallback eval sau DSL parse error?

**Trả lời:** Nó mở lại arbitrary code execution cho đúng những input ngoài grammar an toàn và vô hiệu hóa toàn bộ thiết kế.

**Câu 24.** Làm sao biết refactor không phá business?

**Trả lời:** Positive regression corpus kiểm công thức/action hợp lệ, numeric semantics, permissions và performance, song song negative tests.

**Câu 25.** Điều quan trọng nhất của bài là gì?

**Trả lời:** **Không trao general-purpose interpreter cho dữ liệu chưa tin cậy.** Chuyển nhu cầu nghiệp vụ thành typed parsing/DSL/dispatcher, kiểm quyền và giới hạn tài nguyên; nếu cần thực thi code thật, cô lập nó ngoài ứng dụng.

## 46. Tóm tắt và định hướng thực hành

Một **Eval input anti-pattern** thường xuất phát từ ý định tiết kiệm thời gian: muốn parse data, tính biểu thức, chọn action hoặc xử lý workflow nhưng thay vì thiết kế grammar hẹp, ứng dụng dùng cả **Python/JavaScript/PHP/Ruby/shell language interpreter**. Sai lầm nằm ở việc **biến dữ liệu của một nguồn ít tin cậy thành chương trình có quyền của process**, không phụ thuộc việc payload đến trực tiếp từ HTTP hay qua DB, queue, cache, LLM hoặc một file nội bộ.

**Chuỗi phòng vệ ưu tiên:** xác định source → truy tới eval/exec/compilation sink → bỏ arbitrary evaluation → dùng parser/DTO/allowlisted AST/typed dispatcher → authorize actor/resource/destination → giới hạn input/operations → kiểm không side effects → CI security gate và observability. Không tự coi blacklist, escape quotes, restricted globals, `try/except` hoặc một sandbox cùng process là ranh giới đủ mạnh.

Khi nghiệp vụ bắt buộc cho chạy source code của người dùng, đó là **một tính năng code execution** cần architecture riêng: **isolated workers, no application secrets, CPU/memory/time/network/filesystem quotas, approval theo quyền và kiểm kết quả ở host**. Không sử dụng một API eval sẵn có để “giả lập” môi trường chạy code an toàn.

Bài học thuộc **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION** và thể hiện nguyên tắc bao trùm mọi họ injection: **dữ liệu ít tin cậy không được phép tự định nghĩa cú pháp hoặc năng lực của interpreter**. SQL phải dùng parameter binding, HTML phải encode theo context, tool actions phải kiểm quyền, và **một chuỗi data không được nâng thành source code thông qua eval**.
