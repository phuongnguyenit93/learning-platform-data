# eval và exec risk

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **code injection**: dữ liệu không đáng tin bị đưa vào **ngữ cảnh diễn giải hoặc thực thi mã nguồn**, thay vì giữ vai trò dữ liệu.
- Nhận diện những sink nguy hiểm: JavaScript `eval`, `Function` constructor, string-based timer; Python `eval`, `exec`, `compile`; các cơ chế template/plugin hoặc expression engine có khả năng chạy mã.
- Phân biệt **code execution** và **OS command execution**: JavaScript `eval` khác `child_process.exec`, Python `exec` khác `os.exec*` hay `subprocess`.
- Phân tích **source → transform → sink → privilege**, bao gồm input trực tiếp, dữ liệu đã lưu, file cấu hình, template và mã do AI sinh.
- Thay thế việc thực thi chuỗi mã bằng **JSON parser**, **dispatch theo allowlist**, **AST/DSL giới hạn**, thư viện chuyên dụng hoặc logic nghiệp vụ cố định.
- Nêu giới hạn của escaping, regex blacklist, vô hiệu hóa một số built-ins và cơ chế sandbox cùng các điều kiện cô lập nếu sản phẩm thật sự cần chạy mã không tin cậy.
- Thiết kế kiểm thử và checklist phòng vệ theo ngữ cảnh cho code injection trên client và server.

Bài thuộc chương **Code injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module học cách ngăn dữ liệu không tin cậy bị diễn giải thành SQL/NoSQL query, OS command, LDAP/XPath filter, template, HTML/JavaScript hoặc prompt instruction. Với chủ đề này, ranh giới then chốt là **dữ liệu → mã có thể thực thi**. Các ví dụ dùng JavaScript/Node.js và Python làm trọng tâm, với một số liên hệ tới môi trường web, template và hệ thống AI.

## 1. Code injection là gì?

**Code injection** xuất hiện khi ứng dụng đặt một chuỗi hoặc cấu trúc do nguồn không tin cậy ảnh hưởng vào một **bộ thông dịch/biên dịch mã**, khiến nó được xử lý như một chương trình thay vì một giá trị.

Một luồng có vấn đề:

~~~text
Input JSON / form / database / file / AI
       ↓
Ứng dụng ghép chuỗi hoặc lấy raw text
       ↓
eval / exec / Function / code interpreter
       ↓
Mã được thực thi trong một ngữ cảnh quyền
       ↓
Có thể thay đổi dữ liệu, trạng thái ứng dụng hoặc hệ thống
~~~

Ví dụ JavaScript:

~~~js
// KHÔNG AN TOÀN nếu expression lấy từ người dùng.
const expression = request.body.expression;
const result = eval(expression);
~~~

Ứng dụng có thể chỉ muốn tính `2 + 3`. Nhưng `eval` không phải “calculator”: nó diễn giải **JavaScript source code**, vốn có nhiều khả năng hơn phép cộng.

Ví dụ Python:

~~~python
# KHÔNG AN TOÀN với dữ liệu từ request.
expression = request.json["expression"]
result = eval(expression)
~~~

`eval` trong Python diễn giải expression Python; expression có thể chứa lời gọi hàm và tương tác với các đối tượng được truy cập. `exec` còn thực thi được statement suite rộng hơn. **Chặn một vài từ khóa** không biến hai API này thành trình tính toán an toàn.

Điểm nhận diện: một giá trị ban đầu được định nghĩa là *dữ liệu người dùng nhập* có được truyền tới API **đánh giá cú pháp của ngôn ngữ lập trình** không?

## 2. Tác động của việc vượt ranh giới dữ liệu → mã

Hệ quả phụ thuộc ngôn ngữ, đối tượng truy cập được và quyền của tiến trình, không phải mọi trường hợp đều tự động trở thành quyền root.

| Vị trí thực thi | Quyền/thứ có thể bị ảnh hưởng | Ví dụ tác động cần đánh giá |
| --- | --- | --- |
| Browser JavaScript | Origin, DOM, trạng thái phiên, các API mà trang được quyền gọi | Đọc/đổi dữ liệu trang, thực hiện hành động trong phiên; liên hệ tới DOM XSS |
| Node.js backend | Biến môi trường, filesystem, network, module và quyền OS của tiến trình | Truy cập dữ liệu ứng dụng, gọi API nội bộ, thay đổi trạng thái server |
| Python backend/worker | Hàm, module, thư viện, dữ liệu và quyền tiến trình | Truy cập tài nguyên được cấp cho worker, thay đổi dữ liệu hoặc chạy tác vụ ngoài dự kiến |
| Công cụ nội bộ chạy code | Token/service account, file mount, kết nối mạng, IPC | Vượt phạm vi tính năng và lạm dụng đặc quyền tích hợp |
| Hệ thống build/test | Source workspace, secrets CI, artifact, quyền publish | Thay đổi kết quả build hoặc tận dụng quyền của pipeline |

**Nguyên tắc tác động:** Code được thực thi với **khả năng mà môi trường cung cấp cho nó**, trừ khi có ranh giới cô lập đáng tin và được kiểm chứng. Một request “chỉ tính công thức” không tự làm môi trường trở nên ít quyền.

## 3. Các API tên giống nhau nhưng không cùng ngữ nghĩa

Đặc biệt dễ nhầm giữa `eval`/`exec` của ngôn ngữ và những API chạy tiến trình.

| API | Ngôn ngữ/ngữ cảnh | Nó làm gì? | Ranh giới cần bảo vệ |
| --- | --- | --- | --- |
| `eval(source)` | JavaScript | Đánh giá chuỗi như JavaScript source | Client data không trở thành JS code |
| `new Function(source)` | JavaScript | Tạo function bằng mã nguồn sinh động | Không dựng body từ input raw |
| `setTimeout("code", delay)` | Browser và một số môi trường | Có thể xử lý chuỗi như mã | Truyền function callback, không truyền code string |
| `eval(expression)` | Python | Đánh giá Python expression | Không nhận raw expression từ client |
| `exec(source)` | Python | Thực thi Python statements | Không thực thi chương trình từ untrusted string |
| `compile(source, ...)` | Python | Biên dịch source thành code object | Không biến source không tin cậy thành code rồi eval/exec |
| `child_process.exec(command)` | Node.js | Thực thi **shell command** bằng tiến trình | OS command injection; không phải JavaScript `eval` |
| `os.exec*` | Python | Thay thế tiến trình bằng executable khác | OS process/argument control, không phải Python `exec` |
| `subprocess.run(...)` | Python | Khởi chạy process | Executable/argument/shell injection theo cách gọi |

Một bài review phải ghi rõ **sink cụ thể**. “Có hàm exec nên là code injection” là kết luận thiếu chính xác nếu không xác định nó thuộc API nào và parser nào.

## 4. Source, sink và đặc quyền: mô hình phân tích

~~~mermaid
flowchart TD
  U["Untrusted data\nform, query, DB, queue, file, AI"] --> V["Parse/validate"]
  V --> D{"Dữ liệu được sử dụng thế nào?"}
  D -->|"Dữ liệu cấu trúc"| S["Schema, dispatch, AST có giới hạn"]
  D -->|"Chuỗi source code"| E["eval / exec / Function"]
  S --> B["Logic nghiệp vụ được phép"]
  E --> R["Runtime thực thi với quyền của môi trường"]
  P["Principal, quyền OS, tokens"] --> R
  A["Authentication / authorization"] --> B
  R --> X["Thao tác ngoài dự kiến có thể xảy ra"]
~~~

Khi review một luồng, trả lời:

1. **Source:** dữ liệu đến từ request, file do người dùng ghi, admin, database, queue, webhook hay một model AI?
2. **Transform:** giá trị bị nối chuỗi, interpolate, decode, normalize, deserialize, lưu lại hoặc lấy từ cấu hình như thế nào?
3. **Sink:** chính xác API nào diễn giải nội dung thành **mã**?
4. **Authority:** mã nếu chạy có thể truy cập biến, scope, function, module, filesystem, network, token, database hoặc tool nào?
5. **Trust policy:** ai được phép gửi **data**, ai được phép triển khai **code đã review**, và hai vai trò đó có bị đánh đồng?
6. **Control:** có thể loại bỏ sink hoặc thay bằng một ngôn ngữ nghiệp vụ nhỏ được giới hạn không?

Một giá trị được lưu trong database hoặc một chuỗi do server đọc từ file cấu hình **không tự động** trở thành mã đáng tin; nguồn gốc tạo ra giá trị mới quyết định ranh giới.

## 5. JavaScript eval: biểu thức hay cả chương trình?

Trong JavaScript, `eval` nhận chuỗi và đánh giá nó như JavaScript source. Ví dụ:

~~~js
eval("2 + 3");           // 5
eval("'hello'.length");  // 5
~~~

Nhưng khả năng của JavaScript không dừng ở số học:

~~~js
// KHÔNG AN TOÀN: giá trị do người dùng nhập được coi là JS source.
function calculate(rawExpression) {
  return eval(rawExpression);
}
~~~

Nếu caller chỉ được quyền nhập “công thức tính”, chức năng này đã trao quyền sử dụng **ngôn ngữ JavaScript**, bao gồm biểu thức gọi hàm và thao tác trên các giá trị mà runtime truy cập được.

### Direct eval và indirect eval

Trong JavaScript, **direct eval** (gọi chính `eval(...)` theo ngữ nghĩa cú pháp) có thể truy cập phạm vi từ vựng hiện hành theo quy tắc của ngôn ngữ; **indirect eval** thường đánh giá trong global scope. Hai cách khác nhau về scope, nhưng **không cách nào biến dữ liệu client thành mã an toàn**.

~~~js
function unsafe(rawExpression) {
  const internalValue = 42;

  // Không nên cho input không tin cậy đi qua direct eval.
  return eval(rawExpression);
}
~~~

Không chọn indirect eval như một “bản vá”, vì ngay cả khi scope thay đổi, mã vẫn có thể có khả năng tương tác với môi trường global mà nó được phép truy cập.

## 6. new Function không phải thay thế an toàn cho eval

JavaScript cho phép sinh function từ source code:

~~~js
// KHÔNG AN TOÀN nếu formula đến từ client.
function compileFormula(formula) {
  return new Function("x", "return " + formula);
}
~~~

`new Function` thường tạo function trong global scope chứ không nắm local lexical scope như direct eval. Tuy nhiên, đây vẫn là **biên dịch và thực thi source code không tin cậy**.

Một số biến thể cũng cần tìm trong code review:

~~~js
// Code dynamic cùng bản chất:
const fn = Function("a", "b", dynamicBody);

// Chỉ minh họa khả năng string-based callback tại môi trường hỗ trợ.
setTimeout("doSomething()", 100);
~~~

Cần phân biệt runtime: trong browser, string-based timer thường được diễn giải như code; Node.js timer API hiện đại đòi callback là function, không nên suy diễn mọi môi trường có hành vi giống browser.

**Phòng vệ:** dùng callback/function đã được viết và review, để người dùng chọn **tên thao tác**, **tham số**, chứ không phải body/source code.

## 7. JSON.parse không giống eval

Một anti-pattern lịch sử:

~~~js
// KHÔNG AN TOÀN: phân tích dữ liệu JSON bằng JS evaluator.
const parsed = eval("(" + rawJson + ")");
~~~

Nếu mục tiêu là đọc JSON, dùng parser dữ liệu:

~~~js
function parseRequestJson(rawJson) {
  if (typeof rawJson !== "string" || rawJson.length > 10000) {
    throw new Error("Invalid JSON size");
  }
  return JSON.parse(rawJson);
}
~~~

Khác biệt:

- `JSON.parse` phân tích **ngữ pháp JSON**, không thực thi JavaScript source.
- Giá trị trả về vẫn **không đáng tin**: phải validate schema, field names, types, length, range và permissions.
- Dữ liệu JSON có thể chứa chuỗi giống JavaScript nhưng nó vẫn chỉ là **giá trị chuỗi** trừ khi một tầng sau đưa chuỗi đó vào code sink.
- `JSON.parse` không ngăn resource exhaustion nếu dữ liệu rất lớn/deep; cần giới hạn bytes/depth theo hệ thống.

Không đánh đồng “không thực thi source code” với “mọi dữ liệu đã được cấp phép”.

## 8. Ví dụ thay thế eval bằng allowlist phép toán

Giả sử một API chỉ cần hỗ trợ cộng, trừ, nhân, chia hai số. Hợp đồng phù hợp là:

~~~json
{
  "operation": "add",
  "left": 12,
  "right": 30
}
~~~

Không nhận:

~~~json
{
  "formula": "12 + 30"
}
~~~

rồi đưa `formula` vào `eval`.

### JavaScript implementation

~~~js
const OPERATIONS = Object.freeze({
  add: (a, b) => a + b,
  subtract: (a, b) => a - b,
  multiply: (a, b) => a * b,
  divide: (a, b) => {
    if (b === 0) throw new Error("Division by zero");
    return a / b;
  }
});

function evaluateOperation(request) {
  if (request === null ||
      typeof request !== "object" ||
      Array.isArray(request)) {
    throw new Error("Invalid request");
  }

  const allowedKeys = ["operation", "left", "right"];
  const keys = Object.keys(request);

  if (keys.length !== 3 ||
      !allowedKeys.every(k => Object.hasOwn(request, k))) {
    throw new Error("Unexpected fields");
  }

  const operation = request.operation;
  if (typeof operation !== "string" ||
      !Object.hasOwn(OPERATIONS, operation)) {
    throw new Error("Operation not supported");
  }

  const { left, right } = request;
  if (!Number.isFinite(left) || !Number.isFinite(right) ||
      Math.abs(left) > 1_000_000 ||
      Math.abs(right) > 1_000_000) {
    throw new Error("Operands out of range");
  }

  const result = OPERATIONS[operation](left, right);
  if (!Number.isFinite(result)) {
    throw new Error("Result not finite");
  }
  return result;
}
~~~

Đặc điểm:

1. Client chọn một **enum nghiệp vụ** (`add/subtract/multiply/divide`).
2. Các function thực thi đã được viết trong mã server, không lấy body từ request.
3. Hai toán hạng là **giá trị số** đã được kiểm tra.
4. Không có `eval`, `Function` hoặc template string tạo source.
5. Từ chối trường ngoài hợp đồng và operation lạ.

**Chú ý nghiệp vụ:** JavaScript `Number` là số dấu phẩy động; với tiền tệ và nghiệp vụ đòi chính xác tuyệt đối, cần kiểu số nguyên theo đơn vị nhỏ nhất hoặc thư viện decimal phù hợp. Ví dụ này chỉ minh họa **ranh giới bảo mật**, không phải engine tài chính.

## 9. Python eval và exec: phạm vi khác nhau

Python có hai built-ins khác biệt:

- `eval(expression, globals?, locals?)`: đánh giá một **Python expression** và trả về giá trị.
- `exec(source, globals?, locals?)`: thực thi một **suite of Python statements**; không được thiết kế để trả kết quả expression tương tự `eval`.

Ví dụ minh họa:

~~~python
# Biểu thức được hardcode trong mã tin cậy:
result = eval("2 + 3")  # 5

# Statements được hardcode trong mã tin cậy:
scope = {}
exec("value = 2 + 3", scope)
assert scope["value"] == 5
~~~

Ví dụ trên giải thích semantics, **không phải khuyến nghị dùng eval/exec** để làm số học. Rủi ro xuất hiện khi source được người dùng, file không kiểm soát hoặc model AI quyết định.

~~~python
# KHÔNG AN TOÀN nếu body do client cung cấp.
def calculate(request):
    return eval(request["expression"])

def run_business_rule(request):
    exec(request["rule_source"])
~~~

Dù gọi `eval` chỉ nhận expression, expression Python vẫn có thể thực hiện **function calls**, attribute access, indexing và những tác vụ có side effect tùy môi trường. Không coi nó là “chỉ số học”.

## 10. Python compile vẫn là một bước trên đường thực thi mã

`compile(source, filename, mode)` tạo code object để dùng với `eval` hoặc `exec`, tùy mode.

~~~python
# KHÔNG AN TOÀN khi raw_source không đáng tin.
compiled = compile(raw_source, "<user-expression>", "eval")
result = eval(compiled)
~~~

Việc code được biên dịch trước không làm nó “sạch” hoặc được cấp phép. Mục tiêu test nên tìm **toàn bộ đường đi**, không chỉ tìm một lệnh `eval(raw)`.

Các source trung gian thường gặp:

- Biểu thức được lưu trong bảng cấu hình.
- Text được sinh từ template engine.
- Code block do AI đề xuất.
- Rule được nhập từ CSV hoặc file JSON.
- Bytecode/code object được tạo từ một hệ thống plugin.

Nếu source cuối cùng vẫn đi vào runtime Python, cần xác định ai được phép đưa source vào và **sandbox có thật sự là ranh giới an toàn không**.

## 11. Tại sao globals/locals rỗng không đủ để sandbox Python eval?

Một phương án thường thấy:

~~~python
# ĐỪNG coi đây là sandbox an toàn cho input tùy ý.
result = eval(untrusted_expression, {}, {})
~~~

Các mapping được cung cấp điều chỉnh tên trong namespace, nhưng không tạo một **security boundary hoàn chỉnh**. Python có đối tượng, thuộc tính, introspection và những khả năng truy cập khác; ngoài ra, nếu `globals` không cung cấp `__builtins__`, runtime có thể chèn built-ins theo quy tắc của `eval/exec`.

Ngay cả việc cung cấp:

~~~python
restricted_globals = {"__builtins__": {}}
# VẪN KHÔNG được khẳng định là sandbox đáng tin.
eval(untrusted_expression, restricted_globals, {})
~~~

không chứng minh mã không thể tác động ngoài ý định, truy cập đối tượng được truyền vào hoặc tiêu tốn tài nguyên. Một biểu thức thuần toán học vẫn có thể được thiết kế làm tăng thời gian/memory nếu không giới hạn.

**Định hướng:** Không biến `eval` thành một DSL bằng cách thu hẹp globals rồi hy vọng mọi language feature nguy hiểm bị cấm. Hãy dùng **parser và interpreter giới hạn** hoặc thư viện chuyên dụng phù hợp yêu cầu nghiệp vụ.

## 12. Python ast.literal_eval có vai trò gì?

Python có `ast.literal_eval` để xử lý một số dạng literal trong cú pháp Python (string, number, list, dict, tuple, set, boolean, `None` ...), không xử lý những lời gọi hàm tùy ý như `eval`.

~~~python
import ast

value = ast.literal_eval("{'active': True, 'limit': 10}")
assert value["limit"] == 10
~~~

Đây có thể là lựa chọn **hẹp hơn `eval`** khi dữ liệu thực sự ở dạng Python literal. Tuy nhiên:

- Nó **không dùng để đọc JSON chuẩn**; với JSON nên dùng `json.loads`.
- Nó không phải “an toàn cho mọi đầu vào không tin cậy”: tài liệu Python cảnh báo một số input có thể gây **cạn bộ nhớ, cạn C stack hoặc sử dụng CPU quá mức**.
- Phải giới hạn kích thước input, độ sâu/độ phức tạp và xử lý exception.
- Kết quả vẫn cần schema validation và authorization.

Không thay `eval` bằng `literal_eval` rồi bỏ qua kiểm thử tài nguyên.

## 13. Python: thay biểu thức tự do bằng dispatch có kiểu

Một API cần thực hiện phép toán không phải nhận source Python.

~~~python
import math
import operator

OPERATIONS = {
    "add": operator.add,
    "subtract": operator.sub,
    "multiply": operator.mul
}

def evaluate_operation(request: dict) -> float:
    if not isinstance(request, dict):
        raise ValueError("Request must be an object")

    if set(request) != {"operation", "left", "right"}:
        raise ValueError("Invalid shape")

    action = request["operation"]
    # set membership với các string key cố định.
    if not isinstance(action, str) or action not in OPERATIONS:
        raise ValueError("Unsupported operation")

    left, right = request["left"], request["right"]
    for item in (left, right):
        # bool là subclass của int trong Python; loại bỏ rõ.
        if type(item) not in (int, float):
            raise ValueError("Operands must be numeric")
        if not math.isfinite(item) or abs(item) > 1_000_000:
            raise ValueError("Operand out of range")

    result = OPERATIONS[action](left, right)
    if not math.isfinite(result):
        raise ValueError("Non-finite result")
    return result
~~~

Ở đây function được lựa chọn từ **mã tin cậy**, input chỉ là action key và số.

Một mapping chỉ an toàn khi:

- **Các phần tử mapping là function được viết/review từ trước**.
- Client không thể tự thêm entries, đổi module/function name hoặc sửa code.
- Không có fallback như `eval(action)` hay `getattr(module, action)` với tên tùy ý.
- Quyền gọi một action cụ thể đã được kiểm tra theo principal và tài nguyên.
- Nếu action có side effect, kiểm soát transaction, idempotency, audit và quota.

## 14. Nếu người dùng thực sự cần công thức: dùng DSL/AST giới hạn

Một sản phẩm báo cáo có thể cần biểu thức như “số lượng * đơn giá + phí”. Thay vì dùng raw JavaScript/Python, hãy xác định một **domain-specific language (DSL)** nhỏ, hoặc nhận một **abstract syntax tree (AST)** có node types hẹp.

Ví dụ JSON AST:

~~~json
{
  "type": "binary",
  "operator": "add",
  "left": {
    "type": "binary",
    "operator": "multiply",
    "left": { "type": "field", "name": "quantity" },
    "right": { "type": "field", "name": "unitPrice" }
  },
  "right": { "type": "number", "value": 5000 }
}
~~~

Chính sách chỉ hỗ trợ:

| Thành phần AST | Cho phép | Không cho phép |
| --- | --- | --- |
| `number` | Giá trị số hữu hạn trong range | Source code, đối tượng tùy ý, NaN/Infinity |
| `field` | Các field `quantity`, `unitPrice` từ record đã cấp quyền | Property traversal, global variable, secret field |
| `binary` | `add`, `subtract`, `multiply` theo whitelist | Function call, import, attribute access, assignment |
| Độ sâu | Tối đa 8 tầng | AST đệ quy vô hạn hoặc cực sâu |
| Số node | Tối đa 32 node | Tổ hợp tính toán quá lớn |
| Kết quả | Số hữu hạn, theo định dạng nghiệp vụ | Kết quả vượt range hoặc lộ dữ liệu ngoài quyền |

**AST là dữ liệu, không phải code được phép chạy.** Server phải **validate toàn bộ cây**, rồi diễn giải bằng bộ interpreter chỉ biết các node đã phê duyệt.

### Interpreter minh họa bằng JavaScript

~~~js
const FIELD_ALLOWLIST = new Set(["quantity", "unitPrice"]);

function evaluateAst(node, row, state = { visited: 0 }, depth = 0) {
  state.visited++;
  if (state.visited > 32 || depth > 8) {
    throw new Error("Expression too complex");
  }

  if (!node || typeof node !== "object" ||
      Array.isArray(node)) {
    throw new Error("Invalid AST node");
  }

  if (node.type === "number") {
    if (Object.keys(node).sort().join(",") !== "type,value" ||
        typeof node.value !== "number" ||
        !Number.isFinite(node.value) ||
        Math.abs(node.value) > 1_000_000) {
      throw new Error("Invalid numeric literal");
    }
    return node.value;
  }

  if (node.type === "field") {
    if (Object.keys(node).sort().join(",") !== "name,type" ||
        typeof node.name !== "string" ||
        !FIELD_ALLOWLIST.has(node.name)) {
      throw new Error("Field not allowed");
    }
    const value = row[node.name];
    if (typeof value !== "number" || !Number.isFinite(value)) {
      throw new Error("Invalid field value");
    }
    return value;
  }

  if (node.type === "binary") {
    if (Object.keys(node).sort().join(",") !==
        "left,operator,right,type") {
      throw new Error("Invalid binary node");
    }

    const a = evaluateAst(node.left, row, state, depth + 1);
    const b = evaluateAst(node.right, row, state, depth + 1);
    let result;

    switch (node.operator) {
      case "add": result = a + b; break;
      case "subtract": result = a - b; break;
      case "multiply": result = a * b; break;
      default: throw new Error("Operator not allowed");
    }

    if (!Number.isFinite(result) || Math.abs(result) > 1e12) {
      throw new Error("Result out of range");
    }
    return result;
  }

  throw new Error("AST node type not allowed");
}
~~~

**Giới hạn của ví dụ:** Đây là một interpreter số học tối giản, không phải engine công thức production đã được kiểm thử. Nếu giá trị có liên quan tiền tệ, cần kiểu decimal hoặc số nguyên có giới hạn tràn số phù hợp. `row` phải là record dữ liệu đã xác thực quyền, không phải object tự chứa getter nguy hiểm hoặc prototype bị can thiệp trong ngữ cảnh có đối tượng không tin cậy.

Một triển khai production nên validate toàn bộ AST thành **cấu trúc nội bộ thuần dữ liệu** trước khi evaluate và có test về giới hạn độ sâu, số node và kiểu giá trị.

## 15. Cách mở rộng DSL mà không tái tạo JavaScript/Python

Một DSL ban đầu chỉ có cộng/trừ/nhân. Khi thêm yêu cầu nghiệp vụ, mỗi tính năng mới phải được đánh giá:

- Có thể thêm phép chia không? Cần quy tắc chia 0, độ chính xác và giá trị cực lớn.
- Có thể đọc field lồng nhau không? Cần allowlist **đường dẫn cụ thể**, không cho `a.b.c` raw.
- Có thể gọi hàm không? Chỉ hàm **thuần, không side effect** đã định nghĩa và có giới hạn chi phí.
- Có thể tham chiếu record khác không? Cần **authorization** theo đối tượng, không chỉ schema.
- Có thể tạo vòng lặp/đệ quy không? Thông thường không cần cho công thức nghiệp vụ; nếu có sẽ tăng mạnh rủi ro tài nguyên.
- Có thể ghi dữ liệu không? Khi DSL chuyển từ đọc sang ghi, threat model và quyền khác hoàn toàn.

Phòng vệ quan trọng là **không vô tình phát triển một ngôn ngữ tổng quát** có property access, reflection, function call tùy ý, import, filesystem hoặc network.

Nếu dùng thư viện parser biểu thức, cần xem nó cung cấp tính năng gì và cấu hình cụ thể có chặn truy cập host object/module hay không. Một API tên `safeEval` không tự chứng minh độ an toàn.

## 16. Regex và blacklist không biến eval thành an toàn

Một cách vá sai:

~~~js
// KHÔNG KHUYẾN NGHỊ dùng regex này rồi eval:
if (/^[0-9+\-*/() .]+$/.test(input)) {
  return eval(input);
}
~~~

Vấn đề:

1. Regex giới hạn ký tự, nhưng **không phân tích** ngữ pháp hoặc ràng buộc độ phức tạp.
2. Có thể tạo expression dài, lồng nhiều, tác động tài nguyên.
3. Để đáp ứng yêu cầu mới, nhóm có xu hướng nới regex và bỏ sót một cấu trúc nguy hiểm.
4. Parser thực tế của ngôn ngữ có thể có ngữ nghĩa không khớp trực giác của người viết regex.
5. Không có kiểm soát kiểu, giới hạn phép toán, precision và quyền truy cập dữ liệu.

Thay vì lọc “ký tự nguy hiểm”, nên **loại bỏ eval** và dùng AST/DSL có grammar nhỏ, parser chuẩn, giới hạn cấu trúc và bộ interpreter chỉ thực hiện hành vi được phép.

### Escape input có giúp không?

Escaping dùng để **biểu diễn dữ liệu trong một ngữ cảnh cụ thể** (SQL literal, HTML text, LDAP filter assertion value...). Với source code của một ngôn ngữ tổng quát, không có một quy tắc “escape mọi thứ” vừa giữ ý nghĩa mọi input vừa bảo đảm rằng code không có side effects.

Nếu bạn cần một **literal string** trong mã được generate, việc encode chuỗi đúng cú pháp có thể cần thiết, nhưng **thiết kế tốt hơn là không generate executable code từ request**. Với các ngôn ngữ con có API parameter/binding riêng, hãy dùng đúng API đó.

## 17. Template injection và cách dữ liệu bị nâng thành code

Một số template engine hỗ trợ biểu thức, gọi hàm, filter hoặc tương tác với object của ứng dụng. Nếu client chỉ được cung cấp **nội dung** nhưng lại được chọn **template source**, có thể phát sinh **server-side template injection (SSTI)** hoặc template logic abuse.

Một pattern nguy hiểm:

~~~text
Client nhập templateText
    → Backend biên dịch templateText như source
    → Render với context giàu quyền
    → Biểu thức template có thể truy cập tính năng ngoài dự kiến
~~~

Hướng phòng vệ:

- Template được viết, review và deploy như **mã của ứng dụng** hoặc chọn từ tập templates được phê duyệt.
- Client chỉ cung cấp **data values** để render, không cung cấp raw template source.
- Dùng autoescaping/output encoding theo ngữ cảnh HTML/attribute/URL/JS khi render ra browser.
- Giới hạn object/function có mặt trong template context.
- Không khẳng định autoescape HTML ngăn **SSTI ở server**: đó là hai ranh giới khác nhau.

Mối liên hệ với code injection nằm ở việc **mã nguồn của template hoặc expression** có thể đóng vai trò ngôn ngữ thực thi.

## 18. DOM XSS và các ngữ cảnh JavaScript trên client

Ở browser, eval các chuỗi không tin cậy có thể góp phần tạo **DOM-based XSS**. Tuy nhiên, không phải XSS nào cũng đi qua `eval`: các sink HTML/DOM khác cũng có thể tạo script execution.

Ví dụ đáng tránh:

~~~js
// KHÔNG AN TOÀN: responseText từ dữ liệu bên ngoài được eval.
const settings = eval("(" + responseText + ")");
~~~

Thay bằng:

~~~js
// Data parsing; còn cần schema validation.
const settings = JSON.parse(responseText);
~~~

Nếu cập nhật giao diện:

- Dùng text APIs như `textContent` cho nội dung chữ thuần.
- Tránh đưa user content vào HTML parser (ví dụ `innerHTML`) khi không cần.
- Khi cần HTML, dùng sanitizer đáng tin và output encoding theo ngữ cảnh.
- Tránh string-based code callbacks và dynamic function bodies.
- Có thể dùng **Content Security Policy (CSP)** để giảm bề mặt thực thi mã ngoài ý muốn trên browser; không coi CSP là thay thế cho thiết kế code/data an toàn.

Trong CSP, chính sách không cho `unsafe-eval` có thể chặn nhiều trường hợp eval-like execution trong browser được CSP bảo vệ, nhưng **không nên xem đây là cơ chế sửa một code path server-side dùng eval** hoặc biện pháp duy nhất cho mọi loại XSS.

## 19. eval trong workflow, rules engine và config

Các hệ thống tự động hóa thường cung cấp “custom expression”, “business rule”, “formula”, “template” hoặc “script hook”. Đây là những tính năng nhạy cảm vì nhu cầu linh hoạt dễ dẫn tới `eval` hoặc `exec`.

Ví dụ logic dễ tạo lỗi:

~~~text
Một admin nhập rule text
     ↓
Rule được lưu như cấu hình
     ↓
Worker đọc rule lúc chạy job
     ↓
Worker dùng eval/exec để thi hành
     ↓
Rule được thực thi bằng quyền của service account
~~~

Admin đã xác thực không có nghĩa rule text an toàn để chạy với **mọi quyền của worker**. Cần phân biệt:

| Trường hợp | Cách tiếp cận |
| --- | --- |
| Chọn một hành động đã có | Dispatch theo allowlist và kiểm tra quyền |
| Cấu hình tham số | JSON/schema + validation |
| Điều kiện logic đơn giản | DSL/AST giới hạn, đọc-only khi có thể |
| Template hiển thị | Template được kiểm soát, data được encode khi xuất |
| Plugin do nhà phát triển cung cấp | Build/review/sign/deploy theo quy trình tin cậy |
| Chạy code do user cung cấp là tính năng cốt lõi | Kiến trúc sandbox/cách ly riêng, không giao quyền server thường |

Các rule được lưu trước đó vẫn phải được **validate tại thời điểm thực thi**, nhất là nếu chính sách/quyền/schema đã thay đổi.

## 20. Dữ liệu từ AI và prompt injection có thể dẫn tới code injection

Một trợ lý AI có thể được yêu cầu viết công thức, JSON filter, script hoặc template. Dù đầu ra trông hợp lệ, đó vẫn là **dữ liệu được sinh** chưa được review.

Một luồng sai:

~~~text
User / tài liệu bên ngoài / nội dung trang web
       ↓
Model AI sinh chuỗi code
       ↓
Backend đưa code vào eval/exec
       ↓
Code chạy với quyền ứng dụng
~~~

Trong một tác vụ dùng AI, prompt injection có thể khiến mô hình đề xuất đoạn code khác với nhiệm vụ dự kiến. Nhưng **biện pháp quyết định ở backend** là không cho đầu ra mô hình tùy ý trở thành source code có quyền thực thi.

Hướng thiết kế:

1. Yêu cầu model tạo **schema có cấu trúc**, ví dụ `{"operation":"add","left":2,"right":3}`.
2. Backend validate kiểu, enum, giới hạn và quyền.
3. Thực thi handler đã được review từ registry.
4. Không cho AI chọn module, executable, globals, code body hoặc danh sách tools raw.
5. Với tác vụ có tác động, xác định chính sách người dùng cho hành động cụ thể; dữ liệu AI không tự mang quyền.

**Phân biệt:** Prompt injection là việc nội dung không đáng tin tìm cách thay đổi hành vi mô hình; code injection là việc mã không tin cậy bị thực thi. Hai vấn đề có thể **nối tiếp nhau** nhưng không đồng nghĩa.

## 21. Vì sao JavaScript vm và sandbox thủ công không tự giải quyết?

Trong Node.js có mô-đun `vm` cho phép thực thi mã trong ngữ cảnh được tạo. Tuy nhiên, **Node.js không xem vm module như một cơ chế bảo mật để chạy code không tin cậy**. Đừng coi việc đặt source vào một context mới là bảo vệ đủ mạnh để đối diện attacker chủ động.

Ví dụ anti-pattern về nhận định bảo mật:

~~~js
// KHÔNG ĐƯỢC coi đây là sandbox bảo mật hoàn chỉnh.
const vm = require("node:vm");
vm.runInNewContext(untrustedCode, {});
~~~

Một runtime trong cùng process có thể chia sẻ tài nguyên, host primitives hoặc xuất hiện đường thoát sandbox tùy thiết kế/phiên bản. Thậm chí khi ngăn được truy cập module nhạy cảm, mã vẫn có thể **tiêu thụ CPU/bộ nhớ**, làm treo tiến trình hoặc tác động môi trường.

Tương tự, Python `eval(..., {"__builtins__": {}}, {})` không phải công cụ cô lập bảo mật; xóa một số built-ins và chặn chuỗi “import” không giải quyết toàn bộ ngôn ngữ hay tài nguyên.

### Nếu sản phẩm bắt buộc chạy mã không tin cậy

Đây là một **trường hợp kiến trúc riêng**, không phải bản vá bằng regex. Cần đánh giá tối thiểu:

- Chạy ngoài tiến trình ứng dụng có secrets/credentials.
- Môi trường sandbox/container/VM phù hợp threat model, tránh coi một namespace của language runtime là ranh giới duy nhất.
- Account OS quyền tối thiểu, filesystem/mount tách biệt; không truy cập token service chính.
- Network egress deny-by-default nếu không cần.
- CPU, RAM, thời gian, số process, file descriptors, bytes input/output, số request có giới hạn.
- Không tự gắn socket Docker, host filesystem hoặc quyền quản trị vào sandbox.
- Quy định artifact nào được đọc/ghi, cleanup khi timeout và phát hiện tiến trình con còn sót.
- Patch runtime, engine, kernel/container và test escape theo mô hình đe dọa thực tế.
- Bảo vệ người dùng khỏi mã có tác dụng phụ; cần phê duyệt/hợp đồng rõ cho tính năng chạy mã.

**Kết luận thực dụng:** Nếu chức năng chỉ là tính công thức hoặc chọn rule, **đừng xây sandbox để tiếp tục dùng eval**; hãy dùng DSL/AST hoặc dispatch hẹp.

## 22. Quản lý plugin, dynamic import và reflection

Đôi khi code không chứa `eval` nhưng vẫn cho client chọn **module/function được thi hành**:

~~~js
// Thiết kế nguy hiểm nếu moduleName do client hoàn toàn quyết định.
const moduleName = request.body.moduleName;
// Có thể phát sinh thực thi module tùy ý hoặc tác dụng phụ khi import.
// Tránh truyền input vào cơ chế lựa chọn module không kiểm soát.
~~~

Hoặc trong Python:

~~~python
# Không nên để action tùy ý ánh xạ qua getattr tới mọi method.
method = getattr(service, request["action"])
result = method(request["payload"])
~~~

Những thiết kế này không nhất thiết là **code injection theo nghĩa parser đánh giá source text**, nhưng có thể tạo **unsafe dynamic dispatch**, mở quyền gọi những hành vi không được phép.

Giải pháp giống nhau về mặt kiểm soát năng lực:

~~~python
HANDLERS = {
    "preview_report": preview_report,
    "export_csv": export_csv
}

action = request["action"]
if action not in HANDLERS:
    raise ValueError("Unsupported action")

authorize(current_user, action, request["resourceId"])
result = HANDLERS[action](request)
~~~

- Mapping nằm trong code tin cậy.
- Chức năng được chọn là **business capability** hẹp.
- Quyền được kiểm tra với **principal + resource + action**.
- Không có đường fallback tự động tìm method/module theo input.

Đây là một biện pháp để giảm rủi ro quanh code execution, dù không phải mọi lỗi dispatch đều được xếp vào cùng một loại injection.

## 23. Đánh giá khác biệt giữa code injection và deserialization

Một số lỗi có thể dẫn tới thực thi mã **không đi qua eval/exec trực tiếp**. Ví dụ giải mã một định dạng đối tượng có khả năng kích hoạt logic đặc quyền của thư viện/runtime. Đây có thể là **unsafe deserialization**.

Không nên đánh đồng:

- **Code injection:** dữ liệu được trình thông dịch coi là mã.
- **Unsafe deserialization:** thư viện tái tạo object từ dữ liệu không tin cậy bằng cơ chế có thể có side effects hoặc code execution.
- **OS command injection:** input được dùng thành cú pháp điều khiển shell/command.
- **Template injection:** input được diễn giải trong ngôn ngữ template.
- **XSS:** script được thực thi trong ngữ cảnh browser/origin, với nhiều đường tới sink.

Các lỗi có thể có chung hậu quả, nhưng cần phân tích **sink và parser cụ thể** để chọn phòng vệ phù hợp. Với dữ liệu thông thường, ưu tiên định dạng dữ liệu như JSON/schema, không chấp nhận object serialization có chức năng gọi code tùy ý từ nguồn ngoài.

## 24. Code review: cách tìm eval/exec và chuỗi mã động

Tập trung kiểm tra các điểm sau trong codebase hoặc đường xử lý được giao:

| Dấu hiệu | Cần xác minh |
| --- | --- |
| `eval(userInput)` | Input có thể đến từ client, DB, file, AI? |
| `new Function(body)` | Ai được phép định nghĩa body/function source? |
| `Function(...dynamicArgs)` | Tên tham số hoặc body có nguồn không tin cậy? |
| `setTimeout(codeString, ...)` trong browser | Có string callback thay vì function? |
| Python `eval/exec/compile` | Source có đến từ request, config hoặc stored data? |
| `eval(..., {}, {})` | Có hiểu nhầm namespace rỗng là sandbox? |
| `ast.literal_eval` | Input size/depth và schema validation có giới hạn? |
| `vm.runInNewContext` | Có tin vm như isolation cho attacker code? |
| `template.compile(userTemplate)` | Template source có được client chọn? |
| `getattr(obj, userAction)` | Client có thể gọi method ngoài allowlist? |
| Dynamic module load theo request | Có giải quyết identity, quyền và nguồn module? |
| Code từ LLM đưa thẳng tới runner | Model có thể tạo source với quyền service? |
| Rule text từ database | Có second-order injection tại lần dùng sau? |
| Output code được nhúng vào HTML | Có XSS/encoding theo ngữ cảnh? |

**Điểm cần quan sát:** Chỉ grep từ khóa `eval` không đủ; có thể có alias/wrapper, generated function, template engine hoặc plugin loader gián tiếp thực thi mã. Hãy lần theo source và tất cả các cách nó được dùng tiếp theo.

## 25. Ma trận kiểm thử phòng chống code injection

| Nhóm | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Source text | Request chứa chuỗi giống source JS/Python | Không có đường thực thi source text |
| JSON data | Chuỗi chứa ký tự đặc biệt hoặc code-like text | Được parse như dữ liệu và validate schema |
| Enum operation | `add`, `multiply` | Chọn handler cố định, đúng kiểu |
| Operation lạ | `runCode`, `__proto__`, function name bất thường | Từ chối, không fallback |
| Sai kiểu | Object thay string/number, array sâu | Từ chối trước khi xử lý |
| Numeric limits | NaN, infinity, overflow, chia 0 | Bị chặn theo contract |
| AST unknown node | `call`, `import`, `assignment` | Từ chối |
| AST quá lớn | Quá depth/node budget | Bị chặn trước/during interpretation |
| Field traversal | `user.secrets`, field không trong allowlist | Không truy cập |
| Dynamic import | Client đề xuất module ngoài registry | Không được load |
| Template source | Client đưa template có expression | Không được biên dịch trong context đặc quyền |
| Browser | Source/script-like text được trả về UI | Hiển thị như text, không chạy script |
| Stored expression | Rule từ database/queue | Revalidate; không eval/exec |
| AI-generated code | Model trả code thay vì JSON schema | Không được chạy |
| Authorization | User A yêu cầu action/file của B | Từ chối |
| Sandbox | Test timeout/memory/egress với runner riêng | Không ảnh hưởng service chính |
| Logging | Lỗi compiler/parser hoặc schema | Không rò secrets hoặc source nhạy cảm |
| Regression | Refactor thêm expression feature | Không mở lại dynamic eval sink |

Trong môi trường production, tốt nhất viết test ở cả **đường API thực**, **builder/interpreter** và **đích thực thi**. Không xem một exception từ eval hoặc một payload không gây thay đổi là chứng cứ đầy đủ về an toàn.

## 26. Unit test cho giải pháp không dùng eval

Ví dụ với Node.js `node:test` cho dispatcher ở mục 8:

~~~js
const test = require("node:test");
const assert = require("node:assert/strict");

test("tính đúng phép toán allowlist", () => {
  assert.equal(
    evaluateOperation({ operation: "add", left: 2, right: 3 }),
    5
  );
  assert.equal(
    evaluateOperation({ operation: "multiply", left: 4, right: 5 }),
    20
  );
});

test("không cho gọi tên operation không được cấp phép", () => {
  for (const op of [
    "runCode", "constructor", "__proto__", "eval"
  ]) {
    assert.throws(() => evaluateOperation({
      operation: op,
      left: 2,
      right: 3
    }));
  }
});

test("không nhận source code ở field khác", () => {
  assert.throws(() => evaluateOperation({
    operation: "add",
    left: 1,
    right: 2,
    source: "some code"
  }));
});

test("giới hạn kiểu và tài nguyên", () => {
  assert.throws(() => evaluateOperation({
    operation: "add", left: "1", right: 2
  }));
  assert.throws(() => evaluateOperation({
    operation: "divide", left: 5, right: 0
  }));
  assert.throws(() => evaluateOperation({
    operation: "multiply", left: 999999999, right: 2
  }));
});
~~~

Các test xác minh request không chọn mã chạy và quy tắc kiểu/giới hạn được thực thi. Nếu ứng dụng có authorization theo user/resource, cần test quyền độc lập với các test này.

### Test AST theo đặc tính giới hạn

~~~js
const harmless = {
  type: "binary",
  operator: "add",
  left: { type: "field", name: "quantity" },
  right: { type: "number", value: 2 }
};

assert.equal(
  evaluateAst(harmless, { quantity: 3, unitPrice: 10 }),
  5
);

assert.throws(() => evaluateAst(
  { type: "call", name: "unknownFunction", args: [] },
  { quantity: 3 }
));

assert.throws(() => evaluateAst(
  { type: "field", name: "internalSecret" },
  { internalSecret: 999 }
));
~~~

Dữ liệu mẫu được viết để trình bày semantics, không chạy trên môi trường người dùng trong bước soạn Markdown này.

## 27. Bẫy kiểm thử: “không có lỗi” không đồng nghĩa an toàn

Các kết luận thiếu căn cứ:

1. “Input kiểm thử không chạy được lệnh” → chưa chứng minh mọi đường từ source tới sink bị cắt.
2. “Chỉ cho số và toán tử” → chưa chứng minh parser, giới hạn độ phức tạp và data type đúng.
3. “Đã đặt globals rỗng” → chưa chứng minh có sandbox.
4. “Chạy trong vm” → chưa chứng minh cách ly security.
5. “Dùng JSON” → chưa chứng minh authorization hoặc field allowlist.
6. “Chỉ admin nhập expression” → chưa xác định quyền của worker lúc thực thi.
7. “Đã có CSP” → không bảo vệ tất cả ngữ cảnh server/worker hoặc mọi loại XSS.
8. “Có timeout” → chưa chắc đã giới hạn bộ nhớ, mạng, số tiến trình, output hoặc thoát sandbox.
9. “Model AI tạo code chất lượng cao” → không có nghĩa code được phép dùng quyền của ứng dụng.
10. “Hàm safeEval có tên safe” → cần review source, phụ thuộc và threat model của chính engine.

Phải kiểm tra **hành vi**: data có được giữ như data; chỉ action nào được thực thi; quyền và tài nguyên nào bị ảnh hưởng; output nào được trả về.

## 28. Tình huống tự luyện

**Tình huống A — Máy tính dùng eval.** API chỉ định thực hiện phép cộng/trừ nhưng đưa toàn bộ chuỗi công thức vào `eval`. Rủi ro chính là gì?

*Phân tích:* API nhận một ngôn ngữ JavaScript/Python rộng hơn phép tính nghiệp vụ; input có thể trở thành mã. Dùng dispatch phép toán hoặc DSL/AST nhỏ thay vì chạy source.

**Tình huống B — Đã thay eval bằng new Function.** Dev cho rằng function tạo động không truy cập local scope nên an toàn. Có đúng không?

*Phân tích:* Không. `Function` vẫn tạo mã từ chuỗi và có thể truy cập các khả năng global của môi trường. Giảm lexical scope không tương đương sandbox.

**Tình huống C — Python globals rỗng.** Ứng dụng dùng `eval(input, {}, {})` để xử lý biểu thức người dùng.

*Phân tích:* Không phải security boundary; built-ins, các đối tượng có khả năng tương tác và chi phí tính toán cần được đánh giá. Thiết kế lại bằng DSL/AST.

**Tình huống D — JSON được parse đúng.** `JSON.parse` biến chuỗi thành object và object chứa field `{"operation":"deleteAll"}`. Có an toàn không?

*Phân tích:* Không có JavaScript code execution tại `JSON.parse`, nhưng vẫn phải từ chối operation trái phép ở lớp schema/authorization. Không nhầm parsing với phân quyền.

**Tình huống E — Expression lưu trong database.** Worker đọc `formula` đã được lưu bằng SQL parameterization rồi dùng Python eval.

*Phân tích:* Có nguy cơ **second-order code injection** tại worker. An toàn khi lưu SQL không bảo vệ việc sử dụng dữ liệu như source Python sau đó.

**Tình huống F — AI trả về code.** Một công cụ AI được giao tính toán và đề xuất Python source thay vì JSON. Backend gọi `exec` để lấy kết quả.

*Phân tích:* AI output không đáng tin. Dùng schema nghiệp vụ và handler cố định; nếu thật sự cần code execution, đó phải là môi trường cách ly riêng theo chính sách.

**Tình huống G — AST có node call.** Ban đầu DSL chỉ có cộng/nhân, sau đó thêm `{"type":"call","name":clientInput}` mà không allowlist.

*Phân tích:* Đã mở thêm quyền chọn function. Phải allowlist hàm thuần, kiểm tra arguments, cost, quyền và side effects; nếu không cần, từ chối node call.

**Tình huống H — Sử dụng vm trong Node.js.** Backend chạy mã do người dùng cung cấp bằng `vm.runInNewContext` trong cùng tiến trình có secrets.

*Phân tích:* Không được xem vm là ranh giới bảo mật đáng tin cho untrusted code. Tách sang sandbox/worker cô lập và quyền thấp, hoặc tốt nhất bỏ code execution nếu chỉ cần DSL.

**Tình huống I — Template do người dùng nhập.** Server compile một chuỗi template với context có object/service đặc quyền, rồi render kết quả.

*Phân tích:* Có thể là SSTI/template code execution. Giữ template source do server quản lý; client chỉ cung cấp data, output encoding riêng khi xuất ra HTML.

**Tình huống J — Trả code text cho browser.** API trả chuỗi giống JavaScript và giao diện đưa nó bằng `textContent`. Có tự thành code injection không?

*Phân tích:* Nếu chỉ render như text và không có code sink khác, chuỗi đó vẫn là data. Cần đảm bảo không đổi sang HTML/eval/string callback ở bước sau.

## 29. Checklist code review

- [ ] Đã xác định mọi đường từ request, file, DB, queue, admin và AI tới **eval/exec/Function/compile/template engine**.
- [ ] Không có raw source code không tin cậy được đưa vào bộ diễn giải mã trong process ứng dụng.
- [ ] Không dùng `eval` để parse JSON; sử dụng parser dữ liệu và validate schema.
- [ ] Không dùng `new Function` hoặc string callback để chạy expression người dùng.
- [ ] Trong Python, không coi `eval/exec`, globals rỗng hay bỏ `__builtins__` là sandbox.
- [ ] `ast.literal_eval` nếu được dùng vẫn có giới hạn bytes/depth/complexity và output schema.
- [ ] API chỉ cho chọn **action enum** được allowlist, handler do server viết.
- [ ] Nếu cần công thức, có AST/DSL với node/field/operator allowlist, độ sâu, số node và ngân sách tính toán.
- [ ] Không có quyền truy cập property/function/module/global tùy ý thông qua DSL.
- [ ] Phân quyền theo principal, hành động và tài nguyên độc lập với code/data safety.
- [ ] Không dùng vm context hoặc regex blacklist như cơ chế cô lập duy nhất.
- [ ] Nếu bắt buộc chạy untrusted code, có sandbox tách tiến trình/môi trường cùng quyền tối thiểu, giới hạn tài nguyên, filesystem/network isolation và cleanup.
- [ ] Template source và plugin code được quản lý theo quy trình tin cậy; data không tự được nâng thành template/code.
- [ ] Client-side output được xử lý đúng HTML/DOM context; không tạo XSS tại sink kế tiếp.
- [ ] Mã do AI sinh, biểu thức được lưu hoặc dữ liệu từ admin/partner không được mặc nhiên coi là trusted code.
- [ ] Test từ chối input code-like, function lạ, field nhạy cảm, AST phức tạp và operation ngoài allowlist.
- [ ] Test quyền cross-tenant, lỗi, timeout, resource exhaustion và dữ liệu qua worker khi có liên quan.
- [ ] Không để log/exception làm lộ source, credentials hoặc thông tin môi trường không cần thiết.
- [ ] Các thay đổi version engine/runtime, thư viện expression và cấu trúc DSL đều có regression tests.

## 30. Ghi nhớ

- **eval và exec risk** phát sinh khi input không tin cậy được diễn giải thành **mã lập trình**, không còn chỉ là dữ liệu.
- JavaScript `eval`, `new Function` và Python `eval/exec/compile` đều cần review theo **source → sink → quyền thực thi**; **Node `child_process.exec`** thuộc nhóm OS command execution khác.
- **JSON.parse, dispatch allowlist và AST/DSL nhỏ** là những hướng thay thế tốt hơn cho các tác vụ chỉ cần dữ liệu hoặc tính toán giới hạn.
- Escaping, regex blacklist, namespace rỗng hay một vm context **không phải bằng chứng cách ly mã không tin cậy**.
- Nếu thực sự cần cho người dùng chạy mã, cần **môi trường sandbox tách biệt**, quyền tối thiểu, quota/timeout và kiểm soát filesystem/network theo threat model.
- **Validation, authorization, output encoding và resource limits** xử lý những ranh giới khác nhau và phải phối hợp.
- Dữ liệu từ database, admin, file, queue hoặc AI **vẫn là dữ liệu không tin cậy** khi đến một code-execution sink ở thời điểm sau.
