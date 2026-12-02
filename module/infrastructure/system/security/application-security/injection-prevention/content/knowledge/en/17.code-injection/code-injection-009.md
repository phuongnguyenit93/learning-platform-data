# Disable dynamic evaluation: Loại bỏ diễn giải mã động để phòng chống code injection

## 1. Tổng quan: dữ liệu không được tự trở thành mã thực thi

**Disable dynamic evaluation** là nguyên tắc **không diễn giải dữ liệu không tin cậy thành mã chương trình hoặc biểu thức có khả năng thực thi tùy ý**. Thay vì lấy chuỗi từ HTTP request, database, file cấu hình, message queue hoặc dịch vụ bên ngoài rồi đưa vào một interpreter, ứng dụng dùng **API dữ liệu**, **các nhánh logic được định nghĩa trước** hoặc **ngôn ngữ đầu vào nhỏ, có kiểm soát**.

Trong nhiều ngôn ngữ lập trình có các API cho phép đánh giá mã động:

- Python: `eval()`, `exec()`, `compile()` kết hợp với execution.
- JavaScript: `eval()`, `Function()`/`new Function()`; trong trình duyệt có thể gặp timer nhận **chuỗi code**.
- Ruby: `eval` và các biến thể thực thi mã trong context.
- PHP: `eval()`.
- Java hoặc .NET: một số script engine, expression engine hay cơ chế biên dịch và nạp mã lúc chạy.
- Template engine, rule engine, expression evaluator hoặc plugin system: tùy cấu hình, chúng cũng có thể diễn giải đầu vào thành cú pháp có quyền truy cập tài nguyên.

**Code injection** xảy ra khi input vượt qua trust boundary, được interpreter hiểu là **cú pháp mã** thay vì dữ liệu. Hậu quả phụ thuộc quyền của runtime, các API có thể truy cập và ngữ cảnh thực thi: thay đổi logic, truy cập dữ liệu nhạy cảm, thao tác file/network, hoặc trong một số trường hợp **remote code execution (RCE)**. Không phải mọi chuỗi đưa vào một expression engine đều tự động dẫn tới RCE; mức độ ảnh hưởng phải được chứng minh theo môi trường cụ thể.

Bài thuộc chương **Code injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị hiểu là lệnh, truy vấn hoặc cú pháp thực thi, bao gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; trọng tâm gồm tham số hóa, output encoding, kiểm thử và phòng thủ đúng ngữ cảnh. Bài này tập trung vào **loại bỏ dynamic evaluation như biện pháp phòng vệ tại nguồn** và cách xử lý các trường hợp ứng dụng cần tính năng cấu hình hoặc biểu thức động.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Nhận diện **source → transformation → dynamic-evaluation sink** trong code.
2. Phân biệt **parse dữ liệu** với **thực thi cú pháp chương trình**.
3. Thay `eval`/`exec`/`Function` bằng API có kiểu, allowlist và bảng dispatch.
4. Thiết kế **expression DSL** chỉ hỗ trợ toán tử/ngữ nghĩa được cấp phép, không phải một ngôn ngữ lập trình đầy đủ.
5. Giải thích vì sao **lọc ký tự, xóa builtins, CSP hay VM context** không tự thay thế việc xóa ranh giới code-evaluation nguy hiểm.
6. Phân biệt code injection với template injection, command injection, deserialization nguy hiểm và XSS.
7. Lập kế hoạch kiểm thử, giảm quyền, rà soát và di chuyển từ hệ thống cũ đang sử dụng mã động.

## 2. Dynamic evaluation là gì và khi nào nguy hiểm?

**Static code** được viết, review và phân phối cùng ứng dụng. **Dynamic evaluation** lấy một chuỗi hoặc cấu trúc biểu thức, biên dịch/diễn giải nó **trong thời gian chạy**.

Ví dụ ở Python:

~~~python
# Hằng số mã do developer viết: không phải input chưa tin cậy.
result = 2 + 3

# Chuỗi biểu thức có thể được đánh giá lúc chạy.
result = eval("2 + 3")
~~~

Ví dụ thứ hai không tự là lỗ hổng khi chuỗi được kiểm soát hoàn toàn bởi ứng dụng và không thể bị nguồn ngoài sửa đổi. Nhưng nếu chuỗi được lấy từ request:

~~~python
# KHÔNG AN TOÀN: dữ liệu client được dùng như Python expression.
expression = request_json["expression"]
result = eval(expression)
~~~

thì caller có thể điều khiển **nội dung mã mà Python đánh giá**, không chỉ chọn dữ liệu. Đây là sự phá vỡ ranh giới **data → code**.

| Thành phần | Ví dụ | Vai trò |
| --- | --- | --- |
| **Source** | HTTP body, form, queue, DB row, imported config | Mang giá trị có thể do nguồn ít tin cậy kiểm soát. |
| **Transformation** | Ghép chuỗi, interpolation, decode, lưu/đọc lại | Có thể khiến nguồn input bị che khuất. |
| **Sink** | `eval`, `exec`, `new Function`, script compiler | Nơi dữ liệu trở thành mã hoặc ngôn ngữ thực thi. |
| **Execution context** | Process permissions, globals, loaded modules, filesystem/network | Quyết định khả năng của mã được đánh giá. |
| **Impact** | Sai kết quả, lộ dữ liệu, tác dụng phụ, RCE trong một số môi trường | Phụ thuộc sink và môi trường thực tế. |

~~~mermaid
flowchart TD
    U["HTTP / DB / queue: giá trị chưa tin cậy"] --> P["Parse / ghép chuỗi"]
    P --> B{"Ứng dụng xử lý bằng gì?"}
    B -->|"eval / exec / Function"| X["Interpreter đọc input như source code"]
    X --> D["Có thể thay đổi logic và thực hiện side effect"]
    B -->|"JSON parser / schema / dispatch"| V["Input vẫn là dữ liệu có kiểu"]
    V --> S["Ứng dụng chọn hành động đã định nghĩa"]
    S --> O["Chỉ thực hiện nghiệp vụ được cấp quyền"]
~~~

**Nguyên tắc chính:** Không dựa vào việc input *trông giống dữ liệu* để cho phép đánh giá bằng interpreter. Khi đầu vào tới một **code-evaluation sink**, cú pháp và quyền thực thi của ngôn ngữ đó mới là yếu tố quyết định.

## 3. Python: vì sao eval và exec với dữ liệu ngoài là sai thiết kế?

### 3.1. eval đánh giá biểu thức Python

`eval(source)` có thể đánh giá một Python expression trong một namespace. Trường hợp điển hình là “máy tính” nhận chuỗi:

~~~python
# KHÔNG AN TOÀN: raw input được diễn giải như Python source.
def calculate_unsafe(expression: str):
    return eval(expression)
~~~

Ứng dụng có thể chỉ muốn `"2 + 3"`, nhưng `eval` không biết hợp đồng “chỉ cộng trừ số nhỏ” nếu code không thiết kế một bộ đánh giá giới hạn. Nó là một interpreter Python có khả năng xử lý nhiều loại biểu thức theo ngữ cảnh hiện tại.

**Không coi việc thêm regex chặn vài token như `import` là phương án đáng tin cậy.** Cú pháp Python rộng hơn vài từ khóa; cùng một khả năng có thể được biểu diễn bằng nhiều cách, và hệ thống dễ bỏ sót đường truy cập đối tượng/tài nguyên.

### 3.2. exec đánh giá các câu lệnh

`exec(source)` có thể thực thi câu lệnh Python; vì vậy các tác vụ “cho admin nhập đoạn script điều khiển quy tắc” cần một **mô hình quyền riêng**, không được coi như xử lý field text thông thường.

~~~python
# KHÔNG AN TOÀN nếu custom_code do người dùng ngoài quyền viết.
custom_code = request_json["script"]
exec(custom_code)
~~~

Không phải cứ tên tính năng là “automation” hoặc “formula” thì dùng `exec` phù hợp. Nếu sản phẩm chỉ cần chọn hành động đã định nghĩa, hãy dùng **lược đồ thao tác và dispatch table**.

### 3.3. compile không biến nguồn dữ liệu thành an toàn

Một đoạn code có thể thay `eval(source)` bằng:

~~~python
# Vẫn là dynamic evaluation nếu source đến từ người dùng.
code_obj = compile(expression_from_user, "<input>", "eval")
result = eval(code_obj)
~~~

`compile` tạo code object từ source; nó không chứng minh source đã được cấp quyền, không đảm bảo biểu thức chỉ dùng operator được phép và không loại bỏ side effect. Nguyên tắc **tránh biến dữ liệu thành mã** vẫn bị vi phạm.

### 3.4. Không dựa vào “xóa builtins” để tạo sandbox

Một ý tưởng từng được áp dụng là:

~~~python
# KHÔNG COI ĐÂY LÀ SANDBOX AN TOÀN.
result = eval(user_expression, {"__builtins__": {}}, {})
~~~

Dictionary globals/locals giới hạn một số tên truy cập trực tiếp, nhưng đây **không phải sandbox cho mã Python đối kháng**. Python có object model và nhiều khả năng phản chiếu; mức độ vượt hạn chế phụ thuộc runtime và các đối tượng vô tình bị expose. Thêm regex blacklist hoặc danh sách tên cấm sẽ tạo ra bề mặt khó kiểm chứng.

**Nếu không cần ngôn ngữ Python thực sự, đừng cho chạy Python.** Hãy định nghĩa ngữ nghĩa nghiệp vụ nhỏ hơn và dùng code cố định.

## 4. JavaScript: eval, Function và timer nhận chuỗi

### 4.1. eval và Function

~~~javascript
// KHÔNG AN TOÀN: đầu vào trở thành JavaScript source.
function evaluateUnsafe(expression) {
  return eval(expression);
}
~~~

~~~javascript
// KHÔNG AN TOÀN: không có eval nhưng vẫn tạo code động.
function calculateUnsafe(expression) {
  const fn = new Function("return (" + expression + ");");
  return fn();
}
~~~

`new Function` biên dịch một chuỗi thành một function. Không nên cho rằng **đổi từ `eval` sang `Function` là đã khắc phục code injection**. Phạm vi biến và cơ chế thực thi có khác, nhưng nguồn chưa tin cậy vẫn quyết định syntax.

Tương tự, một helper đặt tên `evaluate`, một engine expression, hoặc một phương thức trong thư viện bên thứ ba có thể **nội bộ** gọi evaluator. Khi review cần tìm **hành vi thực tế**, không chỉ từ khóa `eval` trong source.

### 4.2. Timer dạng chuỗi trong trình duyệt

Một số API timer trên trình duyệt có thể nhận **chuỗi code**, ví dụ:

~~~javascript
// Không an toàn: browser có thể diễn giải string như JavaScript.
setTimeout(userProvidedCode, 1000);
~~~

Nên truyền callback function:

~~~javascript
// Không đánh giá string như source.
setTimeout(() => {
  renderStatus(validatedStatus);
}, 1000);
~~~

Trong **Node.js**, timer API hiện đại yêu cầu callback function; không nên suy rằng Node.js `setTimeout` sẽ đánh giá string như trình duyệt. Luôn xác định đúng runtime/browser/API trước khi đánh giá một sink.

### 4.3. Một số API có thể diễn giải chuỗi khác

- Một chuỗi đưa vào `innerHTML` hoặc template HTML có thể trở thành **markup/browser execution sink**, không phải `eval` trực tiếp.
- Một URL kiểu `javascript:` đưa vào DOM/navigation có thể là đường thực thi script trong ngữ cảnh browser, tùy API và chính sách.
- `import()` hoặc `require()` nhận đường dẫn module: rủi ro **nạp code không đáng tin** nếu đường dẫn/tài nguyên bị client điều khiển; đây không đồng nhất với `eval` nhưng cũng cần allowlist và kiểm soát module provenance.
- WebAssembly compile/instantiate, script engines và runtime plugin loaders có khả năng thực thi logic; nếu nguồn binary/script không đáng tin, cần chính sách riêng.

**Không gom mọi chuỗi vào “eval”**: cần chỉ ra cụ thể cú pháp được interpreter nào đánh giá và dùng biện pháp đúng sink.

## 5. Thay eval dùng để đọc JSON bằng JSON parser

Một anti-pattern phổ biến là nhận cấu hình JSON rồi dùng `eval` hoặc `Function` để parse:

~~~javascript
// KHÔNG AN TOÀN: không parse dữ liệu bằng code evaluator.
function parseConfigUnsafe(text) {
  return eval("(" + text + ")");
}
~~~

Thay bằng parser dữ liệu được thiết kế cho JSON:

~~~javascript
function parseConfig(text) {
  if (typeof text !== "string" || text.length > 4096) {
    throw new TypeError("Invalid configuration text");
  }

  const config = JSON.parse(text);

  if (config === null ||
      typeof config !== "object" ||
      Array.isArray(config)) {
    throw new TypeError("Expected configuration object");
  }

  const mode = config.mode;
  if (!["basic", "extended"].includes(mode)) {
    throw new TypeError("Invalid mode");
  }

  return { mode };
}
~~~

`JSON.parse` phân tích **cú pháp dữ liệu JSON**, không chạy JavaScript source. Tuy nhiên:

1. Nó **không tự làm dữ liệu đáng tin** hoặc kiểm tra quyền đối với các field.
2. Nó có thể tạo object với các key mà ứng dụng không mong muốn; vẫn cần **schema validation** và lựa chọn trường rõ ràng.
3. Với JSON quá lớn hoặc cấu trúc sâu, vẫn cần giới hạn kích thước, độ sâu và tài nguyên.
4. Nếu parse xong lại đưa một field vào `eval`/`Function`, vấn đề code injection quay trở lại ở **sink kế tiếp**.

Trong Python cũng vậy:

~~~python
import json

def parse_user_options(raw_json: str):
    if type(raw_json) is not str or len(raw_json) > 4096:
        raise ValueError("Invalid JSON")
    data = json.loads(raw_json)
    if type(data) is not dict:
        raise ValueError("Expected object")

    mode = data.get("mode")
    if mode not in ("basic", "extended"):
        raise ValueError("Unsupported mode")
    return {"mode": mode}
~~~

Không dùng `eval(raw_json)` chỉ vì một payload “trông giống Python dictionary”. JSON và Python literal có khác biệt về cú pháp, kiểu và semantics.

## 6. Python ast.literal_eval: đúng phạm vi và những giới hạn

Python cung cấp `ast.literal_eval` để xử lý các dạng **Python literal** nhất định như string, number, tuple/list/dict/set theo ngữ nghĩa của phiên bản. Nó **không** thực thi các function call hoặc biểu thức Python tùy ý như `eval`.

Nhưng phải phân biệt:

- Nếu hợp đồng đầu vào là **JSON**, ưu tiên `json.loads`, không phải `ast.literal_eval`.
- `literal_eval` xử lý **Python literal syntax**, không phải một ngôn ngữ tính toán tổng quát.
- Tên “literal” **không bảo đảm an toàn tài nguyên**: một số cấu trúc đầu vào có thể gây dùng nhiều bộ nhớ, CPU hoặc stack; tài liệu Python cảnh báo không dùng tùy tiện với dữ liệu không tin cậy.
- Sau parse vẫn cần schema và authorization cho dữ liệu kết quả.

Ví dụ minh họa một cấu hình **được kiểm soát và giới hạn**:

~~~python
import ast

# Chỉ dùng nếu hợp đồng thực sự chấp nhận Python literal.
value = ast.literal_eval("['read', 'write']")

if not isinstance(value, list):
    raise ValueError("Expected list")
if any(item not in ("read", "write") for item in value):
    raise ValueError("Unsupported capability")
~~~

Với nguồn không tin cậy, tốt hơn nên dùng format dữ liệu chuẩn và parser có **giới hạn tài nguyên rõ ràng**. Đừng coi `ast.literal_eval` là sandbox hoặc giải pháp thay thế mọi `eval`, nhất là nơi input lớn hoặc grammar yêu cầu phép tính.

## 7. Thay eval tính toán bằng phép toán được định nghĩa trước

Một use case phổ biến là “calculator API” nhận operation và operands. Nếu chỉ hỗ trợ cộng/trừ/nhân/chia, không cần Python hay JavaScript interpreter đầy đủ.

### 7.1. API dữ liệu có kiểu

~~~json
{
  "operation": "add",
  "left": 12,
  "right": 5
}
~~~

### 7.2. Python dispatch theo allowlist

~~~python
from operator import add, sub, mul, truediv
from math import isfinite

OPERATIONS = {
    "add": add,
    "subtract": sub,
    "multiply": mul,
    "divide": truediv,
}

def calculate(payload):
    if type(payload) is not dict:
        raise ValueError("Invalid request")

    operation = payload.get("operation")
    fn = OPERATIONS.get(operation) if type(operation) is str else None
    if fn is None:
        raise ValueError("Unsupported operation")

    left = payload.get("left")
    right = payload.get("right")
    # bool là subclass của int trong Python, cần loại riêng.
    if type(left) not in (int, float) or type(right) not in (int, float):
        raise ValueError("Expected numeric values")
    if not (isfinite(left) and isfinite(right)):
        raise ValueError("Expected finite values")
    if not (-10000 <= left <= 10000 and -10000 <= right <= 10000):
        raise ValueError("Out of range")
    if operation == "divide" and right == 0:
        raise ValueError("Division by zero")

    result = fn(left, right)
    if not isfinite(result):
        raise ValueError("Non-finite result")
    return result
~~~

Các tên `add`, `subtract`, `multiply`, `divide` là **khóa nghiệp vụ**, không phải raw Python code. `OPERATIONS` chứa **function objects do server định nghĩa**, không tra bất kỳ hàm nào theo tên client tự nghĩ ra.

### 7.3. JavaScript dispatch bằng switch

~~~javascript
function calculate(payload) {
  if (!payload || typeof payload !== "object" ||
      Array.isArray(payload)) {
    throw new TypeError("Invalid request");
  }
  const { operation, left, right } = payload;

  if (!Number.isFinite(left) || !Number.isFinite(right) ||
      Math.abs(left) > 10000 || Math.abs(right) > 10000) {
    throw new TypeError("Invalid numeric operands");
  }

  let value;
  switch (operation) {
    case "add":
      value = left + right;
      break;
    case "subtract":
      value = left - right;
      break;
    case "multiply":
      value = left * right;
      break;
    case "divide":
      if (right === 0) throw new RangeError("Division by zero");
      value = left / right;
      break;
    default:
      throw new TypeError("Unsupported operation");
  }
  if (!Number.isFinite(value)) {
    throw new RangeError("Non-finite result");
  }
  return value;
}
~~~

**Tại sao an toàn hơn?** Dữ liệu từ client chỉ được lựa chọn **một nhánh đã được review**. Không có bước chuyển một chuỗi chưa tin cậy thành cú pháp JavaScript/Python.

**Lưu ý:** Schema/range check không thay thế authorization, và logic số học còn có vấn đề về làm tròn/độ chính xác theo miền nghiệp vụ. Nhưng chúng đã loại bỏ hẳn code-evaluation sink không cần thiết.

## 8. Đừng cho client chọn arbitrary function name

Một “biện pháp thay eval” chưa đúng có thể làm như sau:

~~~python
# KHÔNG AN TOÀN về phạm vi chức năng:
# Bất kỳ function nào có trong globals đều có thể được chọn.
func = globals()[request_json["function"]]
result = func(request_json["argument"])
~~~

Không còn chuỗi `eval`, nhưng caller có thể gọi **function không nằm trong hợp đồng nghiệp vụ**, gây ra lỗi authorization hoặc logic. Tương tự, JavaScript dùng lookup từ global object hoặc phản chiếu property động có thể làm lộ hàm ngoài dự kiến.

**Thay đúng:** bảng dispatch được xây bằng hằng số server-side và allowlist tối thiểu:

~~~python
def get_balance(account_id, actor):
    # Kiểm tra quyền actor với account_id ở service.
    return authorized_balance_lookup(account_id, actor)

def get_profile(account_id, actor):
    return authorized_profile_lookup(account_id, actor)

HANDLERS = {
    "balance": get_balance,
    "profile": get_profile,
}

def dispatch(action, account_id, actor):
    handler = HANDLERS.get(action)
    if handler is None:
        raise ValueError("Unsupported action")
    return handler(account_id, actor)
~~~

Bảng dispatch giới hạn **tên hành động**, còn mỗi handler vẫn cần quyền actor/target/action. Nếu một handler dùng `eval` bên trong, rủi ro **chưa biến mất**; code review phải theo luồng dữ liệu đến sink cuối cùng.

## 9. Biểu thức và rule engine: thiết kế DSL giới hạn

Có sản phẩm thực sự cần tính năng động: bộ lọc quy tắc, workflow, chính sách giá, điều kiện cảnh báo. Thay vì cho khách hàng nhập Python/JS source, nên định nghĩa **domain-specific language (DSL)** nhỏ, khai báo rõ tập toán tử và dữ liệu được phép.

Ví dụ rule dạng JSON:

~~~json
{
  "all": [
    {"field": "orderTotal", "operator": "gte", "value": 100},
    {"field": "country", "operator": "eq", "value": "VN"}
  ]
}
~~~

### 9.1. Một interpreter DSL chỉ gồm dữ liệu có cấu trúc

~~~javascript
const ALLOWED_FIELDS = Object.freeze({
  orderTotal: "orderTotal",
  country: "country"
});

function evaluateCondition(rule, order) {
  if (!rule || typeof rule !== "object" || Array.isArray(rule)) {
    throw new TypeError("Invalid condition");
  }
  const field = ALLOWED_FIELDS[rule.field];
  if (field === undefined) {
    throw new TypeError("Unknown field");
  }

  if (field === "orderTotal") {
    if (!Number.isFinite(rule.value)) {
      throw new TypeError("Expected numeric value");
    }
    if (rule.operator === "gte") {
      return order.orderTotal >= rule.value;
    }
    if (rule.operator === "eq") {
      return order.orderTotal === rule.value;
    }
    throw new TypeError("Invalid numeric operator");
  }

  if (field === "country") {
    if (rule.operator !== "eq" || typeof rule.value !== "string") {
      throw new TypeError("Invalid country rule");
    }
    return order.country === rule.value;
  }

  throw new TypeError("Unsupported condition");
}

function evaluateRule(rule, order) {
  if (!rule || !Array.isArray(rule.all) ||
      rule.all.length === 0 || rule.all.length > 10) {
    throw new TypeError("Invalid rule");
  }
  return rule.all.every(item => evaluateCondition(item, order));
}
~~~

Mẫu này **không đánh giá JavaScript source**. Nó chuyển dữ liệu JSON thành các phép so sánh **do ứng dụng viết**. Khi mở rộng rule engine cần thêm:

- Schema rõ cho root và từng node; không bỏ qua field lạ một cách mơ hồ.
- Giới hạn độ sâu cây, số node, kích thước chuỗi, thời gian và chi phí tính toán.
- Quy tắc type conversion nhất quán; tránh so sánh giữa string và number ngoài ý muốn.
- Allowlist trường theo role và loại tài nguyên, không để rule đọc secrets.
- Authorization về ai được tạo/sửa/kích hoạt rule và chúng áp dụng trên dữ liệu nào.
- Versioned schema để rule cũ không âm thầm nhận thêm khả năng từ phiên bản mới.

### 9.2. Vì sao blacklist token không tạo ra DSL an toàn?

Một chuỗi biểu thức như `"price > 100 and country == 'VN'"` có thể trông vô hại. Nếu đưa nguyên vào `eval`, nó vẫn thuộc ngữ pháp của ngôn ngữ host. **Chặn từ khóa nguy hiểm không làm grammar Python/JavaScript co lại thành DSL**.

Để hỗ trợ biểu thức dạng text, cần **parser riêng hoặc thư viện expression được thiết kế với tập cú pháp hẹp**, dựng AST, xác thực node/field/operator, rồi đánh giá trên một evaluator có kiểm soát và quota. Đây là giải pháp có chi phí thiết kế/kiểm thử lớn hơn so với JSON DSL khi nhu cầu còn đơn giản.

## 10. AST: parse không đồng nghĩa execution an toàn

**Abstract syntax tree (AST)** biểu diễn cấu trúc cú pháp. Nhiều ngôn ngữ hỗ trợ parse source thành AST. Tuy nhiên:

- Việc có AST **không tự biến mã đối kháng thành an toàn**.
- AST của ngôn ngữ đầy đủ có thể chứa call, attribute access, lambda, comprehension hoặc những cấu trúc không phù hợp.
- Nếu sau khi parse bạn gọi `compile(ast)` rồi `eval`, vẫn đang đánh giá ngôn ngữ host.
- Cây quá sâu/lớn và biểu thức tính toán đắt đỏ có thể gây **resource exhaustion** ngay cả khi không có IO.
- Một danh sách node bị cấm dễ bị thiếu; ưu tiên **chỉ cho phép rõ những node cần thiết**.

### 10.1. Mô hình allowlist cú pháp

Giả sử sản phẩm chỉ cho phép các phép toán cơ bản với hai toán hạng. Một bộ parse lý tưởng có thể chỉ sinh các node:

~~~text
Expression
  Operation: ADD | SUBTRACT | MULTIPLY | DIVIDE
  Left: finite number within range
  Right: finite number within range
~~~

Bất kỳ node khác — function call, attribute lookup, indexing, import, assignment, loop, I/O — đều không thuộc grammar và phải bị từ chối. Nếu cần mở rộng, thêm **một trường hợp có ý nghĩa nghiệp vụ và test riêng**, không mở toàn bộ ngôn ngữ host.

**Khi có thể, dùng interpreter dữ liệu đã kiểm chứng** thay cho tự xây parser phức tạp. Không coi regex cắt gọt expression string là parser an toàn cho ngôn ngữ đầy đủ.

## 11. Template và code generation: phân biệt dữ liệu với template source

Các ứng dụng dùng template engine để render email, HTML, báo cáo. Template engine có thể có khả năng truy cập biến, filter, helper, method hoặc thậm chí các tính năng mạnh hơn tùy engine. Nếu client được quyết định **template source** và engine biên dịch nó như một chương trình, có thể phát sinh **server-side template injection (SSTI)** hoặc lạm dụng template runtime.

Ví dụ nguy hiểm về thiết kế:

~~~python
# KHÔNG NÊN: user_template là template source chưa tin cậy.
template = template_engine.from_string(user_template)
result = template.render(context)
~~~

Một cách thiết kế tốt hơn:

~~~python
# Template ID chọn từ tập đã được ứng dụng duyệt.
TEMPLATE_KEYS = {
    "welcome": "emails/welcome.html",
    "receipt": "emails/receipt.html",
}

key = request_json["template"]
template_name = TEMPLATE_KEYS.get(key)
if template_name is None:
    raise ValueError("Unsupported template")

template = template_engine.get_template(template_name)
result = template.render(
    customer_name=validated_customer_name,
    order_id=validated_order_id,
)
~~~

Trong ví dụ, template là **artifact của ứng dụng**, còn dữ liệu được truyền vào **context values**. Với HTML output, cần cấu hình autoescaping và render/encode đúng ngữ cảnh để tránh XSS; **loại bỏ dynamic template compilation không thay thế output encoding**.

Nếu sản phẩm là trình chỉnh sửa template thực thụ cho người dùng, phải thiết kế sandbox/grammar quyền riêng, giới hạn helper, kiểm tra chủ thể tạo template và phân tách môi trường thực thi. Không xem engine template chung là an toàn cho mã đối kháng chỉ vì nó không mang tên `eval`.

### 11.1. Generated code từ database hoặc AI cũng là source

Một job có thể lấy code do AI đề xuất, hoặc đọc một string từ bảng `rules`, rồi thực thi tại server. Nguồn lúc này là **nội dung có thể bị ảnh hưởng từ ngoài**; không được đưa trực tiếp vào interpreter với quyền của service.

Không nên cho phép chuỗi chỉ dẫn từ mô hình, email, tài liệu hoặc log trở thành script tự động thực thi. Thiết kế workflow nên **trả về dữ liệu có schema**, kiểm tra quyền của hành động và gọi những API đã định nghĩa. Đây cũng là ranh giới quan trọng khi xử lý **prompt injection**: câu chữ trong nguồn thấp tin cậy không được biến thành quyền điều khiển công cụ thực thi.

## 12. Config, feature flag và plugin: linh hoạt không cần arbitrary eval

Một số hệ thống sử dụng `eval` để bật tính năng theo điều kiện hoặc tải plugin theo tên nhập từ cấu hình. Cần phân biệt:

| Nhu cầu | Anti-pattern | Thiết kế thay thế |
| --- | --- | --- |
| Cấu hình JSON | `eval(configText)` | `JSON.parse` / `json.loads` và schema validation. |
| Chọn operation | `eval(operationName + "(...)")` | Dispatch table allowlist. |
| Tính phí | `eval(formulaFromDB)` | Rules DSL có kiểu hoặc công thức được review/versioned. |
| Hiển thị template | Compile raw user template với quyền server | Template cố định + context data; sandbox nếu thực sự cấp quyền soạn template. |
| Feature flag | `eval(conditionFromRemoteConfig)` | Flag schema với điều kiện có ngữ nghĩa giới hạn. |
| Workflow | Thực thi user-supplied script | Chuỗi action được khai báo từ các bước đã kiểm soát. |
| Nạp module | `import(userPath)`/`require(userPath)` | Plugin catalog định danh, ký/kiểm tra provenance, quyền riêng. |
| Automation nội bộ | Script lấy từ queue rồi `exec` | Job type enum + input schema + authorization. |

**Plugin system là một bài toán trust khác:** nếu thiết kế cho phép nạp plugin code, đó là **cơ chế thực thi mã có chủ đích**. Nó vẫn cần nguồn đáng tin, chữ ký/kiểm soát phát hành phù hợp, sandbox/capabilities và quyền chấp thuận — không nên coi plugin code đến từ client bình thường là “dữ liệu”.

## 13. CSP có thể hạn chế eval trong trình duyệt nhưng không thay thế sửa code

**Content Security Policy (CSP)** là một cơ chế của trình duyệt giúp hạn chế nguồn tài nguyên có thể được tải hoặc thực thi. Với chính sách `script-src` phù hợp, nếu không cho phép `'unsafe-eval'`, trình duyệt có thể chặn nhiều dạng JavaScript evaluation từ chuỗi như `eval` và `Function`.

Một ví dụ CSP minh họa:

~~~http
Content-Security-Policy: default-src 'self'; script-src 'self'; object-src 'none'; base-uri 'none'
~~~

Đây **không phải policy sản xuất hoàn chỉnh**. Tùy sản phẩm, cần bổ sung chính sách về nonce/hash, kết nối, tài nguyên, báo cáo vi phạm và các directive khác. CSP cần được kiểm thử với ứng dụng thật, có thể bắt đầu bằng chế độ **Report-Only** để tìm những đường code phụ thuộc dynamic evaluation trước khi enforce.

Cần hiểu đúng:

- CSP là lớp **giảm thiểu rủi ro ở trình duyệt** và giúp chống một số hình thức thực thi script không mong muốn.
- Không phải bảo vệ tự động cho **Python eval**, **Node.js server-side eval**, JVM script engine hoặc tiến trình backend.
- Nếu thêm `'unsafe-eval'` chỉ để một thư viện cũ hoạt động, bạn đã nới lỏng chính sách và cần đánh giá rủi ro.
- Một số ứng dụng cần WebAssembly hoặc script compilation có các directive/chính sách bổ sung; không tự suy rằng mọi hình thức runtime compilation cùng chịu một quy tắc.
- Không được coi CSP là lý do để tiếp tục đưa chuỗi do người dùng kiểm soát vào `eval`.

### 13.1. CSP và DOM XSS là hai lớp khác nhau

Một ứng dụng có thể không dùng `eval` nhưng lại đưa dữ liệu chưa tin cậy vào HTML hoặc URL theo cách nguy hiểm. Cần dùng:

- DOM API đặt text, ví dụ `textContent`, thay vì dựng markup từ dữ liệu.
- Contextual output encoding khi render HTML/attribute/JavaScript/URL.
- Trusted Types và chính sách tương ứng ở những browser/app có yêu cầu và hỗ trợ.
- Sanitizer phù hợp nếu nghiệp vụ thực sự cho phép một tập HTML markup.

**Disable dynamic evaluation** giải quyết **code-evaluation sinks**; nó không thay thế toàn bộ biện pháp chống XSS hoặc template injection ở sink khác.

## 14. Runtime sandbox không phải phương án đầu tiên

Có nhu cầu chính đáng để chạy code người dùng: notebook, công cụ lập trình trực tuyến, nền tảng xây workflow hay plugin marketplace. Trong trường hợp này, **không thể đơn giản loại bỏ mọi dynamic execution mà vẫn giữ nguyên tính năng**. Tuy nhiên, kiến trúc phải coi đoạn code đó là **mã đối kháng có khả năng thực thi**, không phải data field bình thường.

### 14.1. Node.js vm không phải ranh giới bảo mật đáng tin cho code đối kháng

~~~javascript
const vm = require("node:vm");

// Không coi vm.runInNewContext là sandbox an toàn cho user code.
const result = vm.runInNewContext(userCode, {});
~~~

Node.js `node:vm` cung cấp môi trường context chạy JavaScript, nhưng **không được thiết kế thành cơ chế bảo mật cho code không đáng tin**. Tạo context object rỗng không có nghĩa đã cô lập mọi khả năng hoặc tài nguyên khỏi mã đối kháng.

### 14.2. Cách ly ở mức năng lực và hạ tầng

Nếu sản phẩm bắt buộc thực thi code do người dùng viết, cần thiết kế như một **dịch vụ thực thi chuyên biệt**:

1. Tách tiến trình hoặc môi trường khỏi ứng dụng quản lý tài khoản, dữ liệu và secrets.
2. Chạy với **tài khoản ít quyền**, filesystem hạn chế, network policy mặc định đóng nếu không cần.
3. Chỉ cấp các capability/API tối thiểu cho tác vụ và từng tenant.
4. Đặt quota CPU, RAM, thời gian, số process/thread, dung lượng đĩa và output.
5. Cách ly dữ liệu giữa người dùng, hạn chế tái sử dụng môi trường có state nhạy cảm.
6. Cập nhật runtime, OS/container image, policy sandbox và theo dõi sự kiện bảo mật.
7. Dùng hệ thống chấm điểm/quản lý code có hợp đồng rõ ràng, không trộn mã người dùng với tiến trình production chính.

**Container không tự động là sandbox bảo mật đầy đủ.** Mức cô lập phụ thuộc cấu hình kernel, quyền container, mount, network, runtime và các cơ chế bảo vệ bổ sung. Với dữ liệu đặc biệt nhạy cảm hoặc adversarial code, có thể cần cách ly mạnh hơn và đánh giá rủi ro riêng.

### 14.3. Nguyên tắc quyết định

- Nếu yêu cầu chỉ là **parse dữ liệu / chọn hành động / áp công thức hữu hạn**, **loại bỏ eval**.
- Nếu yêu cầu là **cho người dùng viết và chạy code thật**, thừa nhận đây là tính năng thực thi code, áp **sandbox/capability architecture** và các cơ chế giám sát chuyên biệt.
- Nếu chưa xác định được quyền cần thiết, **không chạy code người dùng trong server có production secrets**.

## 15. Input validation và escaping: vì sao không sửa được eval tổng quát?

Một vài cách vá lỗi thường gặp:

~~~python
# KHÔNG ĐỦ: chỉ cấm từ khóa đã đoán.
if "import" in expression or "open" in expression:
    raise ValueError("Forbidden")
return eval(expression)
~~~

~~~javascript
// KHÔNG ĐỦ: chặn một số ký tự nhưng vẫn dùng evaluator tổng quát.
if (text.includes(";")) throw new Error("Invalid");
return new Function("return " + text)();
~~~

Vấn đề:

1. Python/JavaScript có nhiều biểu diễn tương đương, nên **blacklist token** khó bao phủ grammar.
2. **Escaping** dùng để giữ dữ liệu ở một ngữ cảnh cụ thể, không thể biến một interpreter ngôn ngữ đầy đủ thành trình parse dữ liệu vô hại.
3. Những input hợp lệ có thể chứa dấu nháy, dấu ngoặc, Unicode hoặc dấu `$`; cấm toàn bộ thường phá nghiệp vụ mà vẫn không chứng minh an toàn.
4. Chỉ **regex allowlist ký tự** chưa đủ để giới hạn ngữ nghĩa, side effect, mức tiêu thụ tài nguyên hoặc quyền.
5. Nếu API thực sự chỉ cần integer hoặc enum, hãy **parse thành kiểu đó** và thao tác bằng code do developer viết.

**Validation vẫn rất quan trọng** sau khi bỏ eval: xác định kiểu, miền giá trị, kích thước, số phần tử, hành động được phép và quyền của actor. Nhưng vai trò của validation là **enforce data contract**, không phải giữ `eval` an toàn bằng các danh sách cấm.

## 16. Phân biệt code injection với các injection khác

| Kiểu | Interpreter/sink | Tình huống minh họa | Phòng vệ phù hợp |
| --- | --- | --- | --- |
| **Code injection** | Python/JS/other language evaluator | `eval(user_expression)` | Bỏ dynamic evaluation; typed DSL/dispatch; sandbox khi thực sự chạy user code. |
| **SQL injection** | SQL parser/database | Nối email vào SQL text | Parameterized query/binding, allowlist identifier. |
| **NoSQL operator injection** | NoSQL query operator parser | Nhận raw filter object | Schema/type validation, query shape do server kiểm soát. |
| **OS command injection** | Shell interpreter | Nối input vào shell command string | Tránh shell, dùng API thư viện hoặc argv array. |
| **Argument injection** | CLI option parser | User value bị hiểu là `--option` | Fixed flags, operand-specific syntax, `--` khi tool hỗ trợ. |
| **LDAP injection** | LDAP filter parser | Nối giá trị hoặc attribute raw vào filter | Filter escaping/builder, attribute allowlist. |
| **XPath/XQuery injection** | XPath/XQuery interpreter | Nối login vào predicate | Variable binding, query shape cố định, namespace allowlist. |
| **Template injection** | Template interpreter | Biên dịch raw user template | Template cố định, context data; sandbox nếu cấp phép template code. |
| **XSS** | Trình duyệt/DOM interpreter | Render raw HTML/script từ input | Contextual encoding, safe DOM, CSP bổ sung. |
| **Prompt injection** | LLM + workflow tool | Nội dung tài liệu được xem như lệnh điều khiển | Phân cấp hướng dẫn, tool permissions và policy gates. |

Cùng một giá trị có thể đi qua nhiều sink. Ví dụ kết quả database được đưa vào template rồi vào JavaScript trong browser. **Mỗi ngữ cảnh cần cơ chế tách dữ liệu khỏi cú pháp riêng**; không dùng một hàm escape tổng quát cho mọi nơi.

### 16.1. Unsafe deserialization và code evaluation

Một số định dạng hoặc thư viện deserialization có thể dựng object hoặc kích hoạt hành vi mạnh khi nạp dữ liệu. Tùy công cụ, **unsafe deserialization** có thể dẫn đến thực thi mã mà không có lời gọi `eval` trực tiếp trong code của ứng dụng.

Ví dụ về phân loại, không phải hướng dẫn khai thác:

- Python `pickle` không được dùng để deserialize dữ liệu chưa tin cậy.
- YAML loader có thể có chế độ hỗ trợ tạo object hoặc custom tag; nếu chỉ cần YAML data, chọn loader an toàn và schema.
- Một object parser hỗ trợ class name hoặc type discriminator do client điều khiển có thể gây rủi ro khi instantiate class ngoài allowlist.

**Bài học:** tìm cả API/thư viện **có hiệu ứng diễn giải hoặc nạp đối tượng thực thi**, không chỉ grep từ khóa `eval`. Với payload không tin cậy, dùng **format dữ liệu đơn giản, loader data-only và schema rõ ràng**.

## 17. Second-order code injection: dữ liệu đã lưu vẫn có thể bị thực thi

Một trong những lỗi khó phát hiện là dữ liệu được lưu an toàn rồi mới bị eval ở bước sau.

~~~text
User nhập rule text
        |
        v
Ứng dụng lưu vào database như một string
        |
        v
Worker đọc rule sau vài giờ
        |
        v
Worker gọi eval(rule_text) với quyền service
        |
        v
Rule text trở thành source code
~~~

Việc lưu string bằng ORM hoặc câu SQL có tham số **không bảo đảm nó an toàn khi đánh giá như code**. Chúng chỉ bảo vệ **SQL sink tại thời điểm lưu**.

### 17.1. Anti-pattern tại worker

~~~python
# KHÔNG AN TOÀN: rule_expression đến từ DB nhưng có thể
# đã được nhập bởi user trong một bước khác.
rule_expression = stored_rule.expression
is_match = eval(rule_expression)
~~~

### 17.2. Hướng sửa

~~~python
# Rule lưu dưới dạng JSON có schema, không phải Python source.
rule_data = stored_rule.rule_json
validated_rule = validate_rule_schema(rule_data)
is_match = evaluate_domain_rule(
    validated_rule,
    authorized_context,
)
~~~

Các hàm `validate_rule_schema` và `evaluate_domain_rule` ở đây là **tên khái niệm** của API cần được triển khai, không phải chức năng built-in. Chúng nên từ chối node/operator ngoài tập cho phép, kiểm tra quyền đọc field và giới hạn tài nguyên.

**Những nguồn lưu trữ vẫn chưa tin cậy mặc định:** database, cache, queue, log, object storage, email template do user chỉnh sửa, config từ remote service và output của mô hình AI. Hãy review **điểm đánh giá mã**, không chỉ controller nhận HTTP ban đầu.

## 18. Threat modeling một hệ thống rule có điều kiện

Giả sử sản phẩm cho phép người quản trị cấu hình quy tắc ưu đãi với điều kiện về tổng tiền đơn hàng và quốc gia. Yêu cầu nghiệp vụ **không nói** phải cho người dùng chạy Python/JavaScript.

### 18.1. Thiết kế sai

~~~text
POST /promotion-rules
  body: {"condition": "một biểu thức tự do"}

Database lưu raw condition
  |
  v
Checkout worker:
  if eval(condition):
      apply_discount()
~~~

Rủi ro không chỉ đến từ việc người quản trị có thể dùng chức năng: tài khoản quản trị có thể bị chiếm, dữ liệu cấu hình có thể bị sửa bởi đường khác hoặc worker có quyền mạnh hơn tài khoản tạo rule.

### 18.2. Thiết kế dữ liệu

~~~json
{
  "ruleType": "minimum_total",
  "minimumTotal": 100,
  "currency": "USD",
  "discountPercent": 10
}
~~~

Ứng dụng cần:

1. Kiểm tra actor có quyền tạo/sửa/kích hoạt promotion rule.
2. Validate `ruleType` là enum do ứng dụng định nghĩa.
3. Validate giá trị tiền, đơn vị tiền tệ và phần trăm theo domain rules.
4. Lưu cấu hình như data, không chứa script source.
5. Khi checkout, chạy một handler đã review, áp điều kiện vào order thuộc quyền.
6. Kiểm tra idempotency, transaction, audit và quota khi tính ưu đãi.

~~~mermaid
flowchart TD
    A["Rule request"] --> B["Schema, actor và tenant authorization"]
    B --> C{"ruleType có allowlist?"}
    C -->|"Không"| R["Từ chối rule"]
    C -->|"Có"| D["Lưu dữ liệu có schema"]
    D --> E["Checkout worker đọc rule"]
    E --> F["Validate phiên bản schema/field"]
    F --> G["Dispatch handler đã được review"]
    G --> H["Tính kết quả có giới hạn"]
    H --> I["Kiểm tra nghiệp vụ + audit"]
~~~

### 18.3. Ranh giới quyền vẫn độc lập

Dù không còn eval, một rule `discountPercent = 100` vẫn có thể không hợp lệ về **business logic**. Một rule áp dụng lên đơn của tenant khác vẫn sai **authorization**. Việc bỏ code injection cần đi cùng validation, permissions và transaction.

## 19. Migration: thay thế hệ thống cũ đang dùng eval

Một hệ thống cũ có thể phụ thuộc dynamic evaluation ở nhiều nơi. Không nên chỉ xóa `eval` rồi để logic ngầm chuyển sang một interpreter khác.

### Giai đoạn 1 — Kiểm kê sink và dữ liệu

Tìm trong code và dependency:

- `eval`, `exec`, `compile`, `new Function`, timer dạng chuỗi.
- Dynamic template compilation, expression engine, script runner.
- Các plugin/module loader có đường dẫn từ cấu hình hoặc client.
- Deserializer có khả năng tạo object/code không tin cậy.
- Worker đọc DB/queue rồi đánh giá công thức, rule hoặc custom automation.

Lập danh sách: **ai cung cấp source, ai được gọi tính năng, interpreter gì, runtime quyền gì, có side effect nào**.

### Giai đoạn 2 — Phân loại use case

| Nhu cầu thật | Chiến lược di chuyển |
| --- | --- |
| Parse JSON/config | Chuyển sang data parser và schema. |
| Tính toán hữu hạn | Typed operands + allowlisted operations. |
| Business rules | DSL khai báo, AST giới hạn hoặc các handler cố định. |
| Template email/HTML | Template đã duyệt + context values. |
| Workflow actions | Action ID/enum + handler theo quyền. |
| Mã tùy biến là sản phẩm cốt lõi | Thiết kế dịch vụ execution biệt lập với capability/security policy. |

### Giai đoạn 3 — Mô hình dữ liệu và tương thích

- Thêm **schema version** cho dữ liệu rule/config.
- Viết bộ chuyển đổi những rule cũ **có thể biểu diễn an toàn** sang DSL mới.
- Với rule không chuyển được, **tạm dừng/từ chối có giải thích và review có kiểm soát**, thay vì tiếp tục eval ngầm.
- Không thực thi raw rule cũ chỉ để “xem nó tính ra gì” trong môi trường production; việc đánh giá có thể tạo side effect.
- Test so sánh kết quả nghiệp vụ trên dữ liệu giả lập cho các rule được chuyển đổi hợp lệ.
- Cố định đường rollback không làm sống lại sink nguy hiểm mà không có biện pháp bảo vệ.

### Giai đoạn 4 — Vận hành và quan sát

- Ghi metric cho số rule bị từ chối theo schema version, không log toàn bộ source code hoặc secrets.
- Theo dõi lỗi parse, độ trễ và quota của rule engine.
- Đặt quyền phê duyệt, kích hoạt và xem kết quả tách biệt nếu nghiệp vụ yêu cầu.
- Tăng dần phạm vi rollout theo tenant/feature flag có kiểm soát.
- Khi không còn use case hợp lệ, xóa code path evaluation và các quyền runtime liên quan.

**Đích cuối:** không chỉ “trong source không còn chữ `eval`” mà là **không còn đường dữ liệu chưa tin cậy đi tới một code interpreter có quyền ngoài hợp đồng**.

## 20. Chiến lược kiểm thử disable dynamic evaluation

Kiểm thử nên chứng minh **data không thể biến thành mã**, đồng thời ứng dụng vẫn thực hiện đúng nghiệp vụ.

| Ca thử | Thiết lập | Kết quả mong đợi |
| --- | --- | --- |
| JSON hợp lệ | Cấu hình có enum và string trong giới hạn | Parser trả dữ liệu có kiểu, không thực thi source. |
| JSON chứa text giống code | Một trường text lưu chuỗi trông như Python/JS | Text được xử lý như literal, không có side effect. |
| Operation ngoài allowlist | `{"operation":"unexpected"}` | Từ chối trước dispatch. |
| Operation có kiểu sai | Object/array thay vì string key | Từ chối do schema, không lookup hàm tùy ý. |
| Toán hạng kiểu sai | Number → string/object/null | Từ chối hoặc chuyển đổi theo quy định rõ, không eval. |
| Rule có field lạ | DSL yêu cầu trường ngoài tập cho phép | Từ chối, không truy xuất trường bí mật. |
| Rule có node lạ | Call/attribute access/loop trong biểu thức textual | Parser DSL từ chối, không fallback sang language eval. |
| Rule quá sâu/lớn | AST/JSON lồng rất sâu hoặc nhiều điều kiện | Dừng theo quota, có lỗi kiểm soát. |
| Stored rule | Rule từ database/queue | Revalidate ở worker; không eval raw text. |
| Template source từ client | Payload chỉ cung cấp template name hoặc content | Không compile raw template source ngoài quyền. |
| CSP trên browser | Thử luồng yêu cầu string-eval trong môi trường test | CSP phù hợp chặn code string-eval; giao diện hợp lệ vẫn hoạt động. |
| Authz chéo tenant | User A chọn rule/resource của B | Không đọc/đổi rule B. |
| Error handling | Dữ liệu parse lỗi và rule không hợp lệ | Không leak stack trace, secrets hoặc internal policy. |
| Rollback/side effect | Tác vụ thất bại trong workflow nhiều bước | Trạng thái và audit khớp chính sách. |

### 20.1. Unit test Python cho dispatch an toàn

~~~python
def test_calculator_rejects_code_like_values():
    assert calculate({
        "operation": "add",
        "left": 2,
        "right": 3,
    }) == 5

    rejected = (
        {"operation": "not-supported", "left": 2, "right": 3},
        {"operation": "add", "left": "2+3", "right": 1},
        {"operation": ["add"], "left": 2, "right": 3},
        {"operation": "divide", "left": 4, "right": 0},
    )

    for item in rejected:
        try:
            calculate(item)
            raise AssertionError("Invalid input accepted")
        except (ValueError, TypeError):
            pass
~~~

**Lưu ý:** hàm `calculate` ở phần 7 là ví dụ được test. Nếu dùng pytest/unittest, nên viết assertions cụ thể cho loại lỗi. Việc assert sai kiểu không gây gọi code interpreter là phần quan trọng hơn việc đếm số trường hợp “payload” lọt hay không.

### 20.2. Unit test JavaScript cho cấu trúc DSL

~~~javascript
function assertEqual(actual, expected) {
  if (actual !== expected) {
    throw new Error("Unexpected result");
  }
}

function testRules() {
  const order = { orderTotal: 125, country: "VN" };

  const good = {
    all: [
      { field: "orderTotal", operator: "gte", value: 100 },
      { field: "country", operator: "eq", value: "VN" }
    ]
  };
  assertEqual(evaluateRule(good, order), true);

  const bad = {
    all: [
      { field: "unknownField", operator: "eq", value: "x" }
    ]
  };
  let rejected = false;
  try {
    evaluateRule(bad, order);
  } catch (error) {
    rejected = error instanceof TypeError;
  }
  assertEqual(rejected, true);
}
~~~

Trong test suite thật, cần bổ sung ca expression sâu, số lượng node, chuyển đổi kiểu, user/tenant context, xử lý lỗi và hiệu năng. **Không cần chạy mã không tin cậy** để chứng minh nó không có quyền: test quan sát rằng schema/dispatch **từ chối trước sink**.

### 20.3. Tích hợp với mock interpreter

Trong hệ thống đang chuyển đổi, có thể thay điểm gọi evaluator cũ bằng một **test double** hoặc instrumentation để bảo đảm không còn đường code production mới gọi nó. Test sẽ thất bại ngay khi một request JSON cấu hình rơi vào evaluator, thay vì cố tạo một payload có tác động.

~~~text
Arrange:
  - Tạo một request chứa field text giống biểu thức code.
  - Cấu hình test double cho legacy evaluator: nếu được gọi thì fail test.
Act:
  - Gọi API và background worker xử lý request.
Assert:
  - Legacy evaluator không được gọi.
  - Request được parse thành schema hoặc bị từ chối rõ ràng.
  - Không có side effect trái hợp đồng.
~~~

Trong trường hợp thực sự cung cấp sandbox code execution, integration tests phải chạy trong môi trường cô lập, dùng policy/quota và dữ liệu giả, không cần chứng minh bằng cách khai thác production.

## 21. Rà soát với grep/search code: tìm sink và đường vòng

Một reviewer có thể tìm các từ khóa `eval`, `exec`, `Function` để bắt đầu, nhưng **không dừng ở đó**.

Các câu hỏi:

1. Từ request/queue/DB/config có chuỗi hoặc object nào đi vào compiler, template engine hoặc script runner không?
2. Có wrapper tên `calculateExpression`/`evaluateRule` thực chất gọi `eval` không?
3. Có sử dụng `compile`, `Function` hoặc load module động dưới dạng khác không?
4. Có library expression DSL nào mặc định cho phép function call, property access, object mutation hoặc I/O không?
5. Có lối “fallback” từ parser DSL thất bại sang `eval` để giữ tương thích không?
6. Có source được lấy từ email, AI output, user-editable template hoặc dữ liệu lưu trữ không?
7. Có phân quyền ai được **tạo, sửa, kích hoạt hoặc xem** kết quả rule/script không?
8. Có giới hạn độ sâu/độ dài, RAM/CPU và runtime khi xử lý cấu trúc không?
9. Có cách kiểm chứng không một object nhạy cảm hoặc credential nào bị chuyển vào context chạy expression không?
10. Có cơ chế ghi log/monitoring mà không vô tình lộ source chứa PII hoặc secrets không?

Không nên kết luận an toàn chỉ vì không thấy literal token `eval(` trong code. Nhiều framework có evaluator ẩn dưới interface khác.

## 22. Defense in depth: loại bỏ sink là lớp mạnh nhất

| Lớp | Hành động | Giới hạn |
| --- | --- | --- |
| **Eliminate eval** | Dùng data parser/typed API/dispatch thay code execution. | Cần thiết kế lại tính năng “scriptable” thực sự. |
| **Schema + allowlist** | Kiểm tra kiểu, field, operation, giá trị, quyền. | Không tự bảo vệ nếu còn eval toàn ngôn ngữ host. |
| **Narrow DSL** | Chỉ những node/operator có nghĩa nghiệp vụ; đánh giá bởi code cố định. | Phải kiểm soát độ phức tạp, trường được đọc và phiên bản. |
| **Authorization** | Actor/tenant/resource/action kiểm tra độc lập. | Không sửa lỗi dữ liệu bị diễn giải như code. |
| **Runtime isolation** | Ít quyền, network/file policies, sandbox/quota cho code thật. | Không chắc chắn nếu sandbox cấu hình sai; không thay thiết kế an toàn. |
| **CSP** | Hạn chế browser string-eval/script injection. | Không áp dụng cho server-side eval, không thay output encoding. |
| **Observability** | Theo dõi evaluator, rule rejection, chi phí và side effects. | Phát hiện không thay ngăn chặn. |
| **Regression tests** | Chứng minh invalid inputs bị từ chối trước sink. | Test cần bao phủ cả batch/worker/legacy route. |

Một hệ thống có thể có CSP, WAF, logging và sandbox nhưng vẫn sai thiết kế nếu **user-supplied text được eval bằng quyền của backend**. Khi không có lý do nghiệp vụ để thực thi code từ text, **bỏ API eval đó** là lựa chọn ưu tiên.

## 23. Khi phát hiện code injection

Quy trình phản ứng theo mức rủi ro:

1. **Xác định sink:** evaluator, template/script engine, runtime và phiên bản chính xác.
2. **Truy nguồn:** nguồn input từ request, database, queue, plugin/config hoặc worker nào?
3. **Đánh giá context:** globals/locals, modules, environment, filesystem, network, secrets và quyền process.
4. **Xác định tác động:** liệu input có thể chỉ đổi kết quả, hay có thể tạo side effect, đọc dữ liệu hoặc truy cập tài nguyên ngoài chức năng?
5. **Khoanh vùng:** tạm tắt tính năng eval hoặc hạn chế các luồng nguồn nếu cần, giữ evidence/audit theo chính sách.
6. **Sửa root cause:** thay eval bằng data contract/dispatch/DSL, hoặc chuyển code execution thật sang service cô lập.
7. **Rà soát stored inputs:** rule/template/script được lưu trước đó và các job có thể đánh giá chúng.
8. **Kiểm thử:** thêm regression tests cho chuỗi giống code, operator/field lạ, quyền chéo tenant và side effects.
9. **Theo dõi:** metrics và audit để xác nhận đường đánh giá cũ không còn được sử dụng ngoài ý định.

Nếu bằng chứng cho thấy process đặc quyền có thể đã thực thi dữ liệu đối kháng, cần phối hợp điều tra secrets, dữ liệu bị truy cập, lateral movement và khôi phục theo quy trình ứng cứu của tổ chức. Không thể đánh giá phạm vi chỉ từ một stack trace của `eval`.

## 24. Những ngộ nhận thường gặp

**“Chỉ cần chặn từ khóa import hoặc dấu chấm phẩy.”** Ngôn ngữ host có nhiều cú pháp; blacklist không biến `eval` thành một parser dữ liệu an toàn.

**“Python eval chỉ đánh giá biểu thức, nên không có tác dụng phụ.”** Expression có thể chứa thao tác với object/function tùy context. Khả năng thực tế phụ thuộc các đối tượng và globals được phép.

**“Bỏ builtins và truyền globals={} là sandbox.”** Không. Đây không phải thiết kế cô lập mã Python đối kháng được bảo đảm.

**“new Function an toàn hơn eval nên có thể dùng với JSON.”** Không. Cả hai có thể chuyển chuỗi thành JavaScript source. Dùng `JSON.parse` với schema cho JSON.

**“JSON.parse giải quyết mọi vấn đề bảo mật.”** Nó không chạy JavaScript code, nhưng dữ liệu parsed vẫn cần schema/authorization; một field có thể được đưa vào sink khác sau đó.

**“ast.literal_eval là sandbox hoàn toàn và không cần giới hạn.”** Không. Nó không chạy code Python tùy ý như `eval` nhưng vẫn có thể gây sử dụng tài nguyên đáng kể; dùng đúng hợp đồng và giới hạn.

**“Một AST đã parse là an toàn để compile/eval.”** Không. Cần kiểm soát node/operator/field và **không thực thi ngôn ngữ host đầy đủ**.

**“CSP làm server-side eval an toàn.”** Không. CSP là cơ chế ở browser, không phải sandbox cho backend.

**“Node vm là sandbox cho code không tin cậy.”** Không nên coi `node:vm` là security boundary cho adversarial code.

**“Sandbox hoặc container cho phép chạy bất kỳ code nào.”** Rủi ro còn phụ thuộc quyền, network, secrets, kernel/runtime và policy/quota. Sandbox cần thiết kế chuyên biệt nếu thật sự chạy user code.

**“Đã lưu rule trong database thì rule đáng tin.”** Không. Dữ liệu lưu có thể bắt nguồn từ bên ngoài và gây second-order injection khi worker eval sau này.

**“Đổi eval thành gọi hàm theo tên client gửi là an toàn.”** Chỉ đúng khi dispatch table chứa tập handler cố định và được cấp quyền. Reflection/global lookup có thể mở các hàm ngoài nghiệp vụ.

**“Không có eval thì ứng dụng không còn injection.”** Vẫn có thể có SQL, LDAP, XPath, template, shell, XSS hoặc prompt injection tại interpreter khác.

**“Mọi eval xuất hiện trong code đều là RCE.”** Tác động tùy input kiểm soát được đến đâu, runtime, khả năng gọi hàm và quyền. Phải chứng minh bằng phân tích luồng dữ liệu và ngữ cảnh.

## 25. Checklist trước khi merge

1. **Source:** Có dữ liệu chưa tin cậy từ HTTP, queue, DB, log, file, AI output hoặc config không?
2. **Evaluation sinks:** Có `eval`, `exec`, `Function`, compiler, script/template engine hoặc loader có quyền mạnh?
3. **Need:** Tính năng thật sự cần chạy code, hay chỉ parse JSON, chọn action hoặc tính công thức hữu hạn?
4. **Replacement:** Có thể dùng typed API, JSON schema, dispatch table và code cố định?
5. **Expression DSL:** Nếu cần, grammar có nhỏ, phân quyền field/operator và giới hạn AST size/depth?
6. **No fallback:** Khi DSL parse lỗi, có tránh fallback sang eval/legacy script không?
7. **Parse vs execute:** Đầu vào có được parse như dữ liệu, không diễn giải như source code?
8. **Authorization:** Actor/tenant/resource/action, quyền tạo/kích hoạt rule và output có được kiểm tra?
9. **Template:** Có chỉ render template được duyệt và đưa dữ liệu vào context?
10. **Client JS:** Có bỏ string timers/eval/new Function và dùng DOM/JS APIs an toàn?
11. **CSP:** Browser CSP có hạn chế eval và được test/report phù hợp, không làm giả bằng cách thêm unsafe-eval?
12. **Code execution feature:** Nếu thật sự chạy code, có service biệt lập với quyền/quota/resource policy?
13. **Modules/plugins:** Có kiểm soát origin, phiên bản, signature/quyền và module path allowlist?
14. **Stored data:** Worker/batch có kiểm tra lại rule/config, không đánh giá dữ liệu đã lưu?
15. **Resources:** Có giới hạn độ dài JSON, số node/độ sâu, thời gian/CPU/RAM/output?
16. **Secrets:** Context không để lộ credentials/API token/object nhạy cảm cho evaluator?
17. **Testing:** Test invalid operations, type mismatch, code-looking text, nested rule, tenant và side effects?
18. **Observability:** Có audit phiên bản rule, kết quả và sự kiện bất thường mà không log secrets?
19. **Migration:** Có kế hoạch chuyển rule cũ sang format có schema và ngừng legacy evaluator?
20. **Other sinks:** Sau khi loại eval, còn nơi nào raw data thành SQL/shell/HTML/template/LDAP/XPath syntax?

## 26. Câu hỏi ôn tập

**Câu 1.** Vì sao `eval(request_json["expression"])` nguy hiểm dù hệ thống chỉ quảng cáo tính năng “máy tính”?

**Trả lời:** `eval` diễn giải **Python expression**, trong khi hợp đồng nghiệp vụ chỉ cần vài phép tính. Nếu người gọi kiểm soát toàn bộ biểu thức, họ có thể ảnh hưởng cú pháp/khả năng thực thi ngoài tập toán tử mong muốn. Nên nhận operation/operands có kiểu hoặc dùng DSL giới hạn.

**Câu 2.** Chuyển từ `eval(text)` sang `new Function(text)` trong JavaScript có loại bỏ code injection không?

**Trả lời:** Không. `Function` cũng tạo code từ string. Nếu chỉ cần JSON data, dùng `JSON.parse` và schema; nếu cần hành động, dùng dispatch allowlist.

**Câu 3.** Tại sao `ast.literal_eval` không nên dùng như parser JSON chính và không mặc định là an toàn tài nguyên?

**Trả lời:** Nó phân tích **Python literals** chứ không phải JSON, và input phức tạp vẫn có thể tốn bộ nhớ/CPU/stack. JSON nên được xử lý bằng parser JSON với giới hạn và schema.

**Câu 4.** Nếu ứng dụng đã có CSP chặn unsafe-eval, backend Node.js/Python dùng eval có được bảo vệ không?

**Trả lời:** Không. CSP áp dụng cho trình duyệt theo policy, không sandbox cho server-side interpreter.

**Câu 5.** Tại sao `globals()[user_selected_name]` có thể nguy hiểm dù không dùng eval?

**Trả lời:** Nó cho caller quyền chọn function theo reflection ngoài tập nghiệp vụ. Phải dùng bảng dispatch chứa các handler đã phê duyệt và kiểm tra quyền trên action/resource.

**Câu 6.** Một rule được lưu bằng SQL parameter binding rồi worker eval nó. Đã an toàn chưa?

**Trả lời:** Chưa. Binding chỉ bảo vệ SQL khi lưu; worker tạo **second-order code injection** khi biến stored string thành mã. Nên lưu rule dưới dạng data schema và đánh giá bằng interpreter DSL cố định.

**Câu 7.** Khi nào thật sự cần sandbox thay vì chỉ bỏ eval?

**Trả lời:** Khi tính năng chủ đích cho phép người dùng viết/chạy code tùy biến, ví dụ notebook hay coding platform. Khi đó phải coi code là đối kháng, chạy trong môi trường cô lập với policy/quota/ít quyền, không trong backend có production secrets.

**Câu 8.** Vì sao một DSL với field/operator allowlist vẫn cần authorization?

**Trả lời:** Cấu trúc cú pháp an toàn không có nghĩa caller được xem mọi field hoặc thực hiện mọi action. Cần kiểm tra actor, tenant, target, field và quyền kích hoạt rule.

## 27. Ghi nhớ

**Disable dynamic evaluation là loại bỏ khả năng biến input chưa tin cậy thành mã thực thi** khi nghiệp vụ không thật sự cần ngôn ngữ lập trình đầy đủ. Không dùng `eval`, `exec`, `new Function` hay các evaluator tương đương để parse JSON, lựa chọn action, tính công thức đơn giản hoặc thực thi rule từ database. Thay bằng **data parser + typed schema**, **dispatch table**, **DSL/AST có grammar và capability giới hạn** hoặc template đã được phê duyệt.

Nếu sản phẩm bắt buộc hỗ trợ **user-authored code execution**, hãy kiến trúc nó thành một **dịch vụ sandbox độc lập**, áp least privilege, quotas, network/file policies, audit và authorization. Các biện pháp như CSP, input validation, output encoding, resource limits và giám sát hỗ trợ bảo vệ theo ngữ cảnh, nhưng không thay cho việc loại bỏ sink nguy hiểm. Tư duy xuyên suốt module là **để dữ liệu ở vai trò dữ liệu, không cho nguồn có độ tin cậy thấp tự quyết định cú pháp hoặc quyền thực thi**.
