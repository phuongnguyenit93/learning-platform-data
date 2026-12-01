# Expression evaluation: khi dữ liệu bị diễn giải như biểu thức thực thi

Một ứng dụng có thể cần đánh giá công thức giá, quy tắc giảm giá, điều kiện lọc, chính sách truy cập, biểu thức trong template hoặc cấu hình do người dùng lưu. Nhiều nền tảng cung cấp cơ chế **expression evaluation** để tính kết quả từ một chuỗi: JavaScript có **eval** và **Function**, Python có **eval** và **exec**, hệ sinh thái Java có SpEL, OGNL, JEXL, MVEL, trong khi các template engine và công cụ workflow sở hữu ngôn ngữ biểu thức riêng.

**Expression evaluation** là quá trình biến một biểu diễn biểu thức thành kết quả theo ngữ pháp, toán tử và môi trường thực thi của một **evaluator**. Nếu một giá trị có nguồn gốc không tin cậy được chuyển thành phần **mã hoặc cú pháp biểu thức**, ứng dụng có nguy cơ **code injection**, **expression-language injection**, thay đổi điều kiện nghiệp vụ, truy cập thuộc tính không được phép hoặc gây quá tải tài nguyên.

Bài này thuộc chương **Code injection** trong module phòng chống injection. Trọng tâm không phải học cách tận dụng một chuỗi khai thác cụ thể, mà là **thiết kế ranh giới giữa dữ liệu và ngôn ngữ thực thi**, nhận diện API nguy hiểm, thay evaluator tổng quát bằng cấu trúc hạn chế, và kiểm thử sự cô lập theo đúng ngữ cảnh.

> Nguyên tắc cốt lõi: **Dữ liệu không tin cậy không được tự quyết định ngôn ngữ, biểu thức, hàm, thuộc tính hoặc quyền thực thi**. Nếu phải cho người dùng định nghĩa công thức, hãy công bố một ngôn ngữ nhỏ với giới hạn và quyền riêng, không mặc định mở evaluator của runtime.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **giá trị**, **cú pháp biểu thức**, **AST**, **mã thực thi** và **môi trường đánh giá**.
- Xác định nguồn dữ liệu chưa tin cậy và điểm gọi evaluator như JavaScript **eval/new Function**, Python **eval/exec**, dynamic template evaluation hay expression parser trong framework.
- Giải thích vì sao validation theo kiểu string, escape HTML/JSON và blacklist từ khóa không đủ để chống expression injection.
- Thiết kế API sử dụng **enum/structured rule/AST allowlist** thay cho chuỗi biểu thức tự do.
- Viết evaluator giới hạn cho một bài toán cụ thể, kiểm tra node type, toán tử, độ sâu, số node, kiểu số và tài nguyên.
- Sử dụng **biểu thức cố định với biến được bind** khi một expression engine hỗ trợ cơ chế này.
- Đánh giá tác dụng và giới hạn của sandbox, process isolation, resource quota, least privilege và quyền truy cập object/context.
- Xây dựng test oracle, ma trận kiểm thử và checklist review cho code injection qua expression evaluation.

## 2. Expression evaluation là gì?

Một biểu thức như:

~~~text
totalCents >= minimumCents
~~~

có thể được đánh giá để trả một giá trị boolean nếu evaluator biết **totalCents** và **minimumCents**. Nhưng để làm điều đó, evaluator phải quyết định:

1. **Ngữ pháp:** Chuỗi nào là định danh, số, toán tử, hàm, dấu ngoặc?
2. **Phân tích cú pháp:** Chuỗi được chuyển thành cây hoặc representation nào?
3. **Ngữ nghĩa:** So sánh kiểu gì, chuyển đổi số/string ra sao, toán tử có side effect không?
4. **Environment/context:** Biểu thức được phép đọc biến, object, hàm, module, file hoặc service nào?
5. **Quyền và giới hạn:** Có được thực hiện method call, truy cập mạng, gọi shell, đọc secret, lặp hay chạy lâu không?

Một expression language đơn giản chỉ cho phép cộng/trừ số khác đáng kể với một evaluator có quyền truy cập Java reflection, class loader, Python builtins, JavaScript global object hoặc ứng dụng dependency injection container.

### 2.1. Dữ liệu và biểu thức là hai loại đối tượng khác nhau

Giả sử ứng dụng lưu giá sản phẩm và ngưỡng giảm giá:

~~~json
{
  "totalCents": 125000,
  "minimumCents": 100000
}
~~~

Hai số trên là **dữ liệu**. Ứng dụng có thể viết điều kiện trong code:

~~~typescript
const qualifies = totalCents >= minimumCents;
~~~

Nếu API thay vào đó nhận:

~~~json
{
  "condition": "totalCents >= minimumCents"
}
~~~

thì người gọi đang gửi **một biểu thức**. Điều này không tự động là lỗ hổng nếu sản phẩm chủ đích cho phép định nghĩa rule, nhưng phải được xử lý như **ngôn ngữ thực thi do người dùng kiểm soát**, không phải một string vô hại.

Nếu chỉ cần so sánh theo vài toán tử, một JSON rule có kiểu sẽ dễ an toàn hơn:

~~~json
{
  "field": "totalCents",
  "op": "gte",
  "value": 100000
}
~~~

Ứng dụng kiểm tra **field/op/value** rồi tự thực hiện phép so sánh. Không cần đưa chuỗi vào evaluator tổng quát.

### 2.2. Expression khác script như thế nào?

Một **expression** thường tính ra giá trị, còn một **script** có thể chứa câu lệnh, vòng lặp hoặc thay đổi trạng thái. Tuy vậy, ranh giới phụ thuộc engine:

- Một expression có thể gọi function/method có side effect.
- Property getter có thể gọi logic ứng dụng hoặc truy cập tài nguyên.
- Template expression có thể đi qua object graph đến service nhạy cảm.
- Custom function trong evaluator có thể đọc database hoặc gửi HTTP request.
- Dynamic evaluation có thể diễn giải một chuỗi khác như biểu thức mới.

Do đó, **chỉ cho phép expression thay vì statement chưa chắc ngăn code execution**. Cần xem thực tế evaluator hỗ trợ tính năng nào và những object/function nào được đưa vào context.

## 3. Trust boundary và luồng dữ liệu

~~~mermaid
flowchart TD
    A["HTTP JSON, template, partner,<br/>queue, saved rule"] --> B["Parse, schema và quyền<br/>kiểm tra loại dữ liệu"]
    B --> C{"User nhập gì?"}
    C --> D["Giá trị scalar/enum:<br/>bind vào logic do server sở hữu"]
    C --> E["Rule có cấu trúc:<br/>AST/DSL allowlist"]
    C --> F["Chuỗi expression tự do:<br/>nguy cơ điều khiển grammar"]
    E --> G["Kiểm tra node/operator,<br/>type, depth, budget"]
    F --> H["Không đánh giá trực tiếp;<br/>thiết kế lại hoặc cô lập"]
    D --> I["Thực thi có quyền tối thiểu<br/>theo context"]
    G --> I
    H --> I
    I --> J["Kiểm tra kết quả, quota,<br/>audit và output encoding"]
~~~

Một quy trình phân tích cần tìm đủ:

| Khâu | Câu hỏi quan trọng | Ví dụ |
| --- | --- | --- |
| Source | Input được ai kiểm soát? | Request body, saved formula, partner callback |
| Transform | Có parse/normalize/ghép string nhiều lần? | JSON decode, template interpolation |
| Sink | Ai diễn giải biểu thức? | eval, Function, SpEL parser, template engine |
| Context | Biến, object, hàm nào đang được expose? | request, user, repository, service, process |
| Privilege | Evaluator chạy với quyền gì? | Web server identity, worker, DB credentials |
| Output | Kết quả đi đâu? | HTML, SQL, shell, API decision, logs |
| Resource | Biểu thức có giới hạn không? | Số node, recursion, CPU, memory, timeout |

**Điểm mất ranh giới** thường là thao tác chuyển từ một string, object hoặc dữ liệu đã lưu thành **một ngôn ngữ mà runtime hiểu như lệnh**.

## 4. Những API dễ dẫn đến expression injection

### 4.1. JavaScript: eval và Function

Một anti-pattern:

~~~javascript
// KHÔNG AN TOÀN: expression lấy trực tiếp từ request.
app.post("/api/check", (req, res) => {
  const expression = req.body.expression;
  const result = eval(expression);
  res.json({ result });
});
~~~

**eval()** có thể diễn giải code JavaScript theo môi trường của nó. Nếu expression đến từ client, ứng dụng đã chuyển quyền điều khiển **mã thực thi** cho input chưa tin cậy.

Một biến thể không tốt hơn:

~~~javascript
// KHÔNG AN TOÀN nếu expression chưa tin cậy.
const compute = new Function("total", "minimum", request.expression);
const result = compute(totalCents, minimumCents);
~~~

**new Function()** tạo function từ text. Việc truyền một vài tham số không tự hạn chế khả năng của ngôn ngữ JavaScript hay quyền của process. Một số API và thư viện có chế độ tạo script, handler hoặc dynamic module từ chuỗi; chúng cần được xem như sink tương tự.

**Không đồng nhất eval với JSON.parse():**

~~~javascript
// Đúng hướng khi đầu vào là dữ liệu JSON:
const data = JSON.parse(rawJson);

// Sai thiết kế: biến JSON text thành JavaScript code.
const dataFromCode = eval("(" + rawJson + ")");
~~~

JSON có parser riêng; không cần dùng JavaScript evaluator để giải mã JSON.

### 4.2. Python: eval và exec

~~~python
# KHÔNG AN TOÀN nếu expression đến từ người dùng.
def evaluate_user_expression(expression: str):
    return eval(expression)
~~~

**eval()** đánh giá expression Python; **exec()** thực thi một khối mã/câu lệnh Python. Cả hai đều không phù hợp để xử lý ngôn ngữ công thức không tin cậy theo mặc định.

Một phương án có vẻ hạn chế nhưng vẫn không nên được xem là sandbox:

~~~python
# KHÔNG xem đây là giải pháp cách ly tin cậy.
eval(user_expression, {"__builtins__": {}}, {})
~~~

Giới hạn dictionary globals/builtins không chứng minh rằng mọi đường truy cập đến object graph, runtime internals, tính năng ngôn ngữ hoặc tài nguyên đã bị chặn. Một evaluator đúng cho nghiệp vụ phải có **grammar và tập thao tác được xác định bằng allowlist**, không phụ thuộc vào blacklist tên hàm.

### 4.3. Java và expression languages

Trong Java và hệ sinh thái JVM, một số expression language có thể hỗ trợ:

- Đọc property và duyệt object graph.
- Gọi method, constructor hoặc hàm mở rộng.
- Tham chiếu type/class, thực hiện reflection tùy engine.
- Truy cập bean/service qua context.
- Thực hiện phép toán, điều kiện, collection selection/projection.
- Xử lý chuỗi template hoặc gọi custom resolver.

Các ví dụ phổ biến gồm **Spring Expression Language (SpEL)**, **OGNL**, **MVEL** và **Apache Commons JEXL**. Chúng có grammar và cơ chế kiểm soát khác nhau; không thể áp một mẫu escape hoặc cấu hình sandbox chung cho tất cả.

Một dòng như:

~~~java
// KHÔNG AN TOÀN khi request.expression không đáng tin.
Expression expression = parser.parseExpression(request.expression());
Object result = expression.getValue(context);
~~~

có thể nguy hiểm nếu context và evaluator cho phép các thao tác vượt ý định nghiệp vụ. Tên method cụ thể không phải vấn đề duy nhất: **quyền của evaluation context** mới quyết định dữ liệu có thể trở thành hành vi nào.

### 4.4. Template expressions và policy engines

Một số template engine có biểu thức nội suy và khả năng truy cập property/method. Nếu người dùng chỉ được nhập văn bản để hiển thị, không được coi văn bản đó như **template source** mới để compile.

Tương tự, một hệ thống policy/rule engine có thể nhận biểu thức từ file cấu hình hoặc database. Việc **lưu biểu thức vào DB bằng prepared statement** không làm biểu thức trở thành an toàn khi về sau bị compile. Đây là **second-order code injection** nếu dữ liệu không tin cậy được sử dụng như source code ở lần xử lý tiếp theo.

## 5. Vì sao các cách “sanitize expression” đơn giản thường thất bại?

### 5.1. Blacklist một vài từ khóa

Ví dụ cấm các chuỗi **import**, **exec**, dấu chấm hoặc dấu ngoặc không chứng minh an toàn. Ngôn ngữ thực thi có thể có:

- Nhiều cách biểu diễn một thao tác.
- Identifier, property access và function alias.
- Escape sequence hoặc Unicode normalization.
- Dynamic lookup và method/property access.
- Tính năng provider-specific không được liệt kê.
- Dữ liệu được decode lần hai sau khi validation.
- Custom function có side effect dù tên trông vô hại.

Một blacklist là cuộc đua với grammar của evaluator. Phương pháp chủ đạo phải là **chỉ cho phép những node, operator, field và function được công bố**.

### 5.2. Kiểm tra độ dài hoặc chỉ chặn ký tự đặc biệt

Một expression ngắn vẫn có thể có tác động lớn nếu engine cho phép gọi function mạnh. Ngược lại, công thức toán học dài nhưng chỉ gồm phép cộng có thể vẫn nằm trong phạm vi hợp lệ nếu tài nguyên được giới hạn.

Length limit giúp giảm chi phí parse và lưu trữ, **không giải quyết quyền thực thi**.

### 5.3. Escape SQL/HTML/JSON thay cho expression binding

Các cách encode/escape phục vụ ngữ cảnh khác nhau:

| Ngữ cảnh | Biện pháp tương ứng | Không thể thay thế |
| --- | --- | --- |
| JSON text | JSON parser/serializer | AST allowlist |
| SQL | Prepared statement/bind value | Expression-language sandbox |
| HTML | Contextual output encoding/sanitization | Quyền evaluator |
| LDAP filter | Filter assertion value escaping | Giới hạn function/property |
| Shell | Không dùng shell, argument array | Cấu trúc policy engine |
| Expression DSL | Bind value, parser/AST allowlist | Chỉ escape HTML hoặc SQL |

Nếu một expression string được đưa vào JavaScript **eval**, việc HTML-escape nội dung không biến nó thành một DSL an toàn. Nếu một số được đưa vào SpEL/XQuery variable, chính **API binding** mới giữ nó ở vai trò dữ liệu.

### 5.4. “Cho phép expression, không cho statement”

Không đủ nếu expression có thể gọi method hoặc property getter gây side effect. Đánh giá một biểu thức có thể mở file, gửi yêu cầu hoặc sửa trạng thái nếu những khả năng đó đã được expose trong context.

**An toàn của evaluator phải dựa trên ngữ nghĩa đầy đủ, không chỉ loại token.**

## 6. Phòng vệ ưu tiên: bỏ dynamic evaluation khi không cần

Trước khi tạo parser, hãy xác định bài toán có thực sự cần ngôn ngữ công thức do user viết hay không.

| Nhu cầu | Thiết kế nên ưu tiên | Vì sao |
| --- | --- | --- |
| So sánh điểm số với ngưỡng | Logic typed trong code | Không cần parser expression |
| Chọn phép tính đơn giản | Enum operation + operands | Cấu trúc cố định và dễ kiểm tra |
| Điều kiện lọc API | JSON rule schema + allowlist | Phân biệt field/operator/value |
| Điều kiện bật feature | Policy record có kiểu | Không mở interpreter chung |
| Tính khuyến mại | Rule DSL nhỏ hoặc rule templates | Có thể audit và version |
| Chạy công thức do người dùng định nghĩa | AST có grammar giới hạn, quota | Quyền và tài nguyên rõ |
| Chạy code người dùng toàn diện | Dịch vụ cách ly riêng, quota và policy chặt | Được xem như thực thi code có chủ đích |

### 6.1. Thay expression bằng enum có kiểu

Request có cấu trúc:

~~~json
{
  "operation": "multiply",
  "left": 12,
  "right": 3
}
~~~

Thực thi trong TypeScript:

~~~typescript
type Operation = "add" | "subtract" | "multiply";

function calculate(
  operation: Operation,
  left: number,
  right: number
): number {
  if (!Number.isFinite(left) || !Number.isFinite(right)) {
    throw new Error("invalid_number");
  }

  let result: number;
  switch (operation) {
    case "add":
      result = left + right;
      break;
    case "subtract":
      result = left - right;
      break;
    case "multiply":
      result = left * right;
      break;
    default:
      throw new Error("unsupported_operation");
  }

  if (!Number.isFinite(result) || Math.abs(result) > 1_000_000) {
    throw new Error("result_out_of_range");
  }
  return result;
}
~~~

**TypeScript type không thay validation runtime.** HTTP JSON có thể đưa vào string, array, null hoặc operation lạ; backend phải parse bằng schema như Zod/Joi/JSON Schema trước khi gọi function. Trong ví dụ, đầu ra phải nằm trong ngưỡng; với tiền, nên dùng integer units hoặc decimal library theo nghiệp vụ, không mặc định dùng floating-point.

### 6.2. Dữ liệu nghiệp vụ không phải source code

Một request như:

~~~json
{
  "condition": "price > 100000"
}
~~~

trộn cả **field**, **operator** và **value** vào một string. Trong khi:

~~~json
{
  "field": "priceCents",
  "operator": "gt",
  "value": 100000
}
~~~

cho phép schema kiểm tra từng thành phần. Server chọn đúng cách so sánh từ enum, không cần compile string thành code.

## 7. Ví dụ TypeScript/Zod: rule engine không dùng eval

Giả sử API cho phép định nghĩa hai loại rule: kiểm tra tổng tiền đơn hàng hoặc kiểm tra trạng thái. Client không được viết JavaScript expression, property path tự do hoặc lời gọi method.

~~~typescript
import { z } from "zod";

const priceRule = z.object({
  field: z.literal("totalCents"),
  operator: z.enum(["gte", "lte"]),
  value: z.number().int().min(0).max(1_000_000_000)
}).strict();

const statusRule = z.object({
  field: z.literal("status"),
  operator: z.literal("eq"),
  value: z.enum(["pending", "paid", "cancelled"])
}).strict();

const ruleSchema = z.discriminatedUnion("field", [
  priceRule,
  statusRule
]);

const requestSchema = z.object({
  rule: ruleSchema
}).strict();

type Rule = z.infer<typeof ruleSchema>;

type OrderView = {
  totalCents: number;
  status: "pending" | "paid" | "cancelled";
};

function evaluateRule(rule: Rule, order: OrderView): boolean {
  switch (rule.field) {
    case "totalCents":
      return rule.operator === "gte"
        ? order.totalCents >= rule.value
        : order.totalCents <= rule.value;
    case "status":
      return order.status === rule.value;
  }
}

function processRule(payload: unknown, order: OrderView): boolean {
  const input = requestSchema.parse(payload);
  return evaluateRule(input.rule, order);
}
~~~

Với request:

~~~json
{
  "rule": {
    "field": "totalCents",
    "operator": "gte",
    "value": 100000
  }
}
~~~

backend trả kết quả boolean theo **OrderView** mà server đã nạp từ dữ liệu được phép truy cập.

### 7.1. Các ranh giới được bảo vệ

**Schema:** Dữ liệu phải khớp một trong hai loại rule. Không có trường **expression**, **rawCode**, **methodName** hoặc **propertyPath**. **strict()** từ chối các field lạ trong object.

**Field allowlist:** Hai giá trị **totalCents/status** do server quyết định. Người dùng không thể chuyển sang trường nhạy cảm như access token hoặc internalRiskScore.

**Operator allowlist:** Mỗi field có tập operator riêng. Không có toán tử tùy ý, phép gọi hàm hoặc cú pháp expression language.

**Value validation:** Tiền sử dụng số nguyên trong range; trạng thái thuộc enum. Khi lấy từ JSON, value đã được chuyển thành kiểu cụ thể trước lúc áp quy tắc.

**Evaluation:** Hàm **evaluateRule** chỉ có những phép tính được code công bố. Nó không gọi **eval**, **new Function** hoặc interpreter của runtime.

**Authorization:** Trước khi gọi **processRule**, backend phải kiểm tra user được xem **OrderView** và được phép áp rule đó. Parameterization hay schema không tự cung cấp quyền trên đơn hàng.

**Hạn chế:** Nếu sản phẩm cần toán tử AND/OR lồng nhau, cần thiết kế AST có giới hạn độ sâu và số node; không chuyển sang nhận biểu thức string tự do chỉ vì cần thêm vài nhánh.

### 7.2. Không đưa nguyên object nghiệp vụ vào evaluator

Nếu một rule engine nhận **entire user object**, **request**, **service registry** hoặc **repository** làm context, biểu thức có thể tiếp cận nhiều tài nguyên hơn dự kiến.

Thay vì đưa cả domain model có method, hãy xây dựng một **immutable data view** tối thiểu:

~~~typescript
type SafeRuleContext = Readonly<{
  totalCents: number;
  status: "pending" | "paid" | "cancelled";
}>;

function toSafeContext(order: OrderView): SafeRuleContext {
  return Object.freeze({
    totalCents: order.totalCents,
    status: order.status
  });
}
~~~

Object.freeze giúp ngăn những chỉnh sửa phổ biến trên object, nhưng không phải một **security sandbox** và không bảo vệ mọi nested object, prototype, getter hoặc quyền của interpreter. Tính an toàn trong ví dụ đến từ **không sử dụng generic evaluator** và chỉ cho phép hai field primitive.

## 8. Khi cần công thức: parse AST rồi đánh giá một tập phép toán nhỏ

Một hệ thống có thể cho user nhập phép tính dạng:

~~~text
(120 + 30) * 2
~~~

Nếu chức năng chỉ cần số nguyên với ba phép cộng, trừ và nhân, dùng Python **eval()** là quá rộng. Một hướng phù hợp là dùng parser để tạo AST, rồi tự đi qua **chỉ những node được phép**.

### 8.1. Thiết kế grammar tối thiểu

~~~text
Expression:
  Integer
  (Expression)
  + Expression
  - Expression
  Expression + Expression
  Expression - Expression
  Expression * Expression
~~~

Không hỗ trợ:

- Tên biến hoặc truy cập attribute.
- Gọi function/method.
- Import module hoặc builtins.
- Index/subscript, comprehension, lambda.
- Điều kiện, vòng lặp, assignment.
- Exponentiation, division hoặc toán tử không cần.
- Literal dạng string, object, list hoặc collection.
- Lời gọi file, network, shell hoặc runtime API.

Giới hạn kiểu và phạm vi:

~~~text
Max input length: 128 ký tự
Max AST nodes: 40
Max depth: 12
Giá trị trung gian và kết quả: -1_000_000..1_000_000
Chỉ chấp nhận số nguyên, không nhận bool
~~~

Các ngưỡng trên chỉ minh họa cho bài học; sản phẩm thực cần đo tải và chọn ngưỡng theo nghiệp vụ.

### 8.2. Ví dụ Python dùng ast.parse nhưng tuyệt đối không eval

~~~python
import ast
import operator

OPERATORS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
}

UNARY_OPERATORS = {
    ast.UAdd: operator.pos,
    ast.USub: operator.neg,
}

MAX_ABS_VALUE = 1_000_000
MAX_NODES = 40
MAX_DEPTH = 12
MAX_TEXT_LENGTH = 128

def safe_calculate(expression: str) -> int:
    if not isinstance(expression, str):
        raise ValueError("expression must be text")

    if len(expression) == 0 or len(expression) > MAX_TEXT_LENGTH:
        raise ValueError("invalid expression length")

    try:
        tree = ast.parse(expression, mode="eval")
    except (SyntaxError, ValueError, RecursionError) as exc:
        raise ValueError("invalid expression syntax") from exc

    visited = 0

    def checked(value: int) -> int:
        if type(value) is not int:
            raise ValueError("only integers are supported")
        if abs(value) > MAX_ABS_VALUE:
            raise ValueError("value out of range")
        return value

    def walk(node: ast.AST, depth: int) -> int:
        nonlocal visited

        visited += 1
        if visited > MAX_NODES or depth > MAX_DEPTH:
            raise ValueError("expression is too complex")

        if isinstance(node, ast.Constant):
            # bool là subclass của int trong Python:
            # dùng so sánh type chính xác để loại bool.
            if type(node.value) is not int:
                raise ValueError("only integer constants are allowed")
            return checked(node.value)

        if isinstance(node, ast.UnaryOp):
            operation = UNARY_OPERATORS.get(type(node.op))
            if operation is None:
                raise ValueError("unary operator not allowed")
            return checked(operation(walk(node.operand, depth + 1)))

        if isinstance(node, ast.BinOp):
            operation = OPERATORS.get(type(node.op))
            if operation is None:
                raise ValueError("binary operator not allowed")

            left = walk(node.left, depth + 1)
            right = walk(node.right, depth + 1)
            return checked(operation(left, right))

        # Tất cả Name, Call, Attribute, Subscript,
        # List, Dict, Lambda, Compare... đều bị từ chối.
        raise ValueError("expression node not allowed")

    return walk(tree.body, 0)
~~~

Ví dụ sử dụng:

~~~python
assert safe_calculate("(120 + 30) * 2") == 300
assert safe_calculate("1000 - 250") == 750
assert safe_calculate("-5 * 3") == -15

for candidate in (
    "some_function()",
    "some_object.attribute",
    "2 ** 100",
    "[1, 2]",
    "True",
    "1 / 0",
):
    try:
        safe_calculate(candidate)
    except ValueError:
        pass
    else:
        raise AssertionError("expression should have been rejected")
~~~

### 8.3. Phân tích tính an toàn của ví dụ

**ast.parse không tự thực thi code.** Nó chuyển expression thành AST Python. Nhưng AST chứa nhiều loại node có khả năng mô tả truy cập thuộc tính, call và cấu trúc phức tạp; vì vậy phải **từ chối mặc định**.

**Node allowlist:** Chỉ **Constant int**, **UnaryOp (+/-)** và **BinOp (+/-/*)** được chấp nhận. Không có nhánh chuyển tới **eval**, **exec** hoặc dynamic import.

**Không dựa vào tên function bị cấm:** Bất kỳ **Call** hoặc **Attribute** đều bị từ chối dù tên gọi trông vô hại.

**Giới hạn dữ liệu:** Kiểm tra kiểu **type(value) is int** và trị tuyệt đối nhằm ngăn bool, float, string, số quá lớn hoặc phép toán sinh giá trị trung gian vượt range.

**Giới hạn tài nguyên:** Text length được kiểm tra trước parse; số node và depth được kiểm tra khi duyệt AST. Mẫu này không mở những phép toán như exponentiation vốn có nguy cơ tính ra số quá lớn.

**Giới hạn kiến trúc:** Đây là một evaluator demo, **không phải sandbox cho Python code tùy ý**. ast.parse vẫn dùng tài nguyên của parser; input cực đoan hoặc số lượng request lớn cần thêm quota/timeout/concurrency limit. Trong môi trường threat model cao, cân nhắc worker riêng với CPU/memory limits.

**Lưu ý kiểu dữ liệu:** Việc dùng số nguyên phù hợp với ví dụ. Với công thức tài chính cần số thập phân, có thể phải dùng một DSL tự định nghĩa và thư viện decimal chính xác, kèm chính sách precision/rounding; không mở generic Python eval để thay thế.

### 8.4. AST allowlist phải kiểm tra cả semantics

Một parser có thể tạo AST đúng cú pháp nhưng biểu thức vẫn không được phép về nghiệp vụ. Ví dụ rule liên quan giảm giá có thể chỉ cho phép:

- Field **cartTotalCents**, **customerTier**;
- Toán tử **>=**, **==**, **and**;
- Kết quả kiểu boolean;
- Không có function call hoặc truy cập attribute tùy ý;
- Số node, độ sâu và chi phí tối đa;
- Kiểm tra quyền sử dụng field theo role.

Một AST chứa toàn những node hợp lệ nhưng tham chiếu field bí mật hoặc thực hiện phép chia không hợp lệ vẫn cần bị từ chối. Phải có **type checking, authorization và cost checking** sau parse.

## 9. Biểu thức cố định với biến được bind

Nhiều expression engine hỗ trợ bind biến. Nếu công thức do server sở hữu và chỉ **giá trị biến** đến từ input, khả năng injection giảm đáng kể.

### 9.1. Ví dụ Spring Expression Language

Một ứng dụng Java cần so sánh hai số có thể dùng biểu thức do code định nghĩa:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class EligibilityRule {
    private final ExpressionParser parser = new SpelExpressionParser();

    // Expression được giữ cố định trong code.
    private final Expression rule = parser.parseExpression(
        "#orderTotal >= #minimum"
    );

    public boolean qualifies(long orderTotal, long minimum) {
        if (orderTotal < 0 || minimum < 0) {
            throw new IllegalArgumentException("invalid amounts");
        }

        SimpleEvaluationContext context =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        context.setVariable("orderTotal", orderTotal);
        context.setVariable("minimum", minimum);

        Boolean result = rule.getValue(context, Boolean.class);
        return Boolean.TRUE.equals(result);
    }
}
~~~

**Điểm trọng tâm:**

- **rule** là expression do developer viết, không đến từ client.
- **orderTotal/minimum** được bind thành biến, không được nối vào expression text.
- **SimpleEvaluationContext** cung cấp phạm vi tính năng hạn chế hơn **StandardEvaluationContext** cho các trường hợp data binding nhất định.
- Context được tạo cho lần đánh giá, tránh lẫn biến hoặc identity giữa các request.
- Quy tắc quyền trên order/tenant phải được kiểm tra trước khi gọi rule.

**Không suy luận rằng SimpleEvaluationContext là sandbox cho mọi SpEL string không tin cậy.** Tập tính năng, property accessor, method resolver và extension được cấu hình có thể thay đổi theo phiên bản Spring và code ứng dụng. Nếu cho user viết expression tùy ý, vẫn phải giới hạn grammar/khả năng và đánh giá threat model riêng.

### 9.2. Bind biến không phải bind cú pháp

Một biến có thể đại diện cho **một giá trị**, không tự biến một string thành phép toán, tên method hoặc property path an toàn.

Ví dụ request:

~~~json
{
  "field": "totalCents",
  "operator": "gte",
  "value": 100000
}
~~~

Nếu **field** hoặc **operator** phải thay đổi, server nên **map enum sang mẫu expression được định nghĩa sẵn**. Không lấy nguyên field/operator từ JSON rồi nội suy vào expression text, ngay cả khi value được bind đúng.

### 9.3. Quyền thực thi của evaluation context

Nếu một SpEL/OGNL/JEXL expression được phép truy cập **root object** chứa service, repository hoặc thông tin người dùng, ngữ cảnh đánh giá có thể cung cấp nhiều năng lực ngoài ý định.

Hãy chỉ expose:

- Các giá trị primitive cần thiết.
- Một data view tối thiểu, không có method gây side effect.
- Các function thuần (pure) được kiểm tra rõ và không gọi IO.
- Những field thuộc quyền của principal đang thực thi.

Không expose trực tiếp application container, request/session object, file/service handles, DB connection hoặc secret nếu không có nhu cầu nghiệp vụ rõ.

## 10. Expression Injection trong template, workflow và rule configuration

Expression evaluation không chỉ xuất hiện trong API có tên **evaluate**. Nó có thể nằm sâu trong các bước xử lý:

~~~text
Request → lưu một trường "formula" vào DB
       → job định kỳ đọc trường formula
       → template/rule engine compile formula
       → expression chạy với quyền worker
~~~

Một saved formula có thể được lưu an toàn dưới dạng string rồi trở thành mã thực thi sau nhiều ngày. **Vị trí injection thực sự nằm ở lần compile/evaluate sau**, không phải ở bước insert database.

### 10.1. Template expression khác output escaping

Nếu ứng dụng hiển thị một câu chào do user nhập:

~~~text
Xin chào, {{customerName}}
~~~

thì template nên được sở hữu bởi server, còn **customerName** là data để template engine encode theo ngữ cảnh.

Ngược lại, nếu user có thể gửi nguyên **template source** và hệ thống compile như template tin cậy, các cú pháp expression trong template có thể được đánh giá. Tính năng này cần cơ chế riêng: sandbox template được cấu hình đúng, giới hạn quyền/function và không để context chứa object nhạy cảm.

**Output encoding** ngăn dữ liệu trở thành HTML/JavaScript khi render. Nó không ngăn **server-side expression evaluation** trước khi render.

### 10.2. Workflow conditions và feature flags

Các công cụ workflow thường cho phép rule như:

~~~json
{
  "all": [
    {
      "field": "status",
      "op": "eq",
      "value": "paid"
    },
    {
      "field": "amountCents",
      "op": "gte",
      "value": 100000
    }
  ]
}
~~~

Đây là một **DSL dữ liệu có cấu trúc**. Server cần giới hạn:

- Loại node: all/any/comparison, không có raw expression.
- Độ sâu và tổng số node.
- Danh sách field và operator hợp lệ cho từng field.
- Kiểu, range và thời gian xử lý.
- Những quyền trên dữ liệu và thao tác mà rule có thể kích hoạt.
- Version của schema để saved rule được kiểm tra lại khi chạy.

Một rule đúng cú pháp vẫn có thể kích hoạt workflow ngoài quyền nếu hệ thống tin dữ liệu client về role hoặc owner. **Authorization trên hành động** phải diễn ra ở nơi thực hiện hành động, không chỉ ở bước đánh giá condition.

### 10.3. Cấu hình và plugin

Một số hệ thống cho phép formula hoặc plugin tùy chỉnh trong file cấu hình. File đó không tự trở thành trusted chỉ vì nằm trong Git, database hoặc thư mục deploy. Cần xác định ai có quyền sửa file, nguồn từ partner, chính sách review, chữ ký artifact và quyền của worker xử lý.

Khi business thật sự yêu cầu chạy code người dùng, phải coi đó là một **sản phẩm thực thi code**, có sandbox mạnh và chính sách riêng, không đơn thuần là một tiện ích expression.

## 11. Sandbox và cô lập: lớp bổ sung, không phải lời bảo đảm tuyệt đối

### 11.1. JavaScript vm không phải ranh giới bảo mật chung

Node.js có module **node:vm** để chạy code trong context khác. Nó hữu ích cho một số nhu cầu tổ chức môi trường JavaScript, nhưng **không được thiết kế như cơ chế bảo mật đầy đủ để chạy code không tin cậy**.

Không chuyển từ **eval()** sang **vm.runInNewContext()** rồi kết luận đã chống code injection. Nếu người dùng được viết mã bất kỳ, cần một kiến trúc cô lập phù hợp hơn với khả năng chống thoát sandbox, resource limits và quyền hệ điều hành.

### 11.2. Giới hạn builtins hoặc object không đủ

Các cách “đặt globals rỗng”, “chặn import bằng substring”, “đổi tên hàm nguy hiểm” hoặc “đóng băng object” có thể bị phá vỡ bởi ngữ nghĩa ngôn ngữ, object graph, extension hoặc lỗi của runtime. Điều này đặc biệt đúng với evaluator tổng quát có reflection, property getter, hàm native và plugin.

**Đầu tiên, giảm quyền năng của ngôn ngữ bằng AST/DSL allowlist.** Nếu có thể, thực thi một **interpreter do ứng dụng kiểm soát** thay vì nhờ runtime đánh giá code user viết.

### 11.3. Cách ly process khi phải chạy mã do user định nghĩa

Một hệ thống thực sự cần thực thi code của người dùng có thể thiết kế worker:

~~~text
API nhận job
  → xác thực, authorization, quota
  → queue chỉ chứa job đã kiểm tra
  → worker cô lập, một identity ít quyền
  → filesystem tạm, không có secret
  → network egress đóng hoặc allowlist
  → CPU/memory/time/process/file-size limits
  → output được kiểm tra trước khi trả lại
~~~

Những thành phần quan trọng:

| Lớp | Mục tiêu |
| --- | --- |
| Worker/process riêng | Không chạy code user chung với web/API server |
| User/UID ít quyền | Không đọc/sửa secret hoặc source của dịch vụ khác |
| Filesystem read-only + scratch | Chỉ ghi trong vùng tạm có quota |
| Network isolation | Không truy cập host, metadata service hoặc hệ nội bộ tùy ý |
| Syscall/LSM policy | Giới hạn một số thao tác kernel theo threat model |
| Cgroups / Job Objects | Giới hạn CPU, bộ nhớ, số process |
| Timeout và cancellation | Tránh job chạy quá lâu, dọn process tree |
| Output validation | Không tin dữ liệu/file do worker trả |
| Credential minimization | Không gắn DB/cloud/admin token vào worker |

Container non-root hữu ích, nhưng không tự bảo đảm cách ly. Quyền trên writable volume, socket runtime, cloud token, hostPath hoặc network vẫn có thể làm phạm vi tác động lớn.

### 11.4. Khi nào cần microVM hoặc isolation mạnh hơn?

Nếu sản phẩm chấp nhận **mã tùy ý** từ nhiều user không tin cậy, đặc biệt trong môi trường multi-tenant, có thể cần ranh giới mạnh hơn container thông thường theo threat model, ví dụ **microVM**, sandbox thực thi chuyên dụng và hạ tầng cô lập mỗi job.

Dù cách ly tốt, vẫn phải có chính sách tài nguyên, giám sát, cập nhật runtime, quản lý artifact và xử lý output. Không dùng sandbox như lý do để bỏ authorization hoặc kiểm tra kiểu dữ liệu.

## 12. Type safety, dữ liệu số và tài nguyên

### 12.1. Ép kiểu có thể làm thay đổi quyết định

Một expression evaluator có thể coi các giá trị là string, number, boolean, null hoặc object theo quy tắc riêng. Nếu policy phức tạp, kiểu sai có thể làm kết quả khác kỳ vọng:

~~~json
{
  "score": "100",
  "minimum": 90
}
~~~

Nếu hợp đồng yêu cầu **score là JSON number**, không nên nhận string rồi âm thầm ép kiểu. Trong expression language, các phép so sánh string/number có thể có semantics khác giữa engine và version.

Với tiền, dùng số nguyên ở đơn vị nhỏ nhất hoặc decimal thích hợp, kiểm tra precision và chính sách rounding. Với timestamp, xác định timezone và interval rõ. Đừng dùng generic eval để “tự xử lý” kiểu dữ liệu.

### 12.2. NULL, undefined và giá trị mặc định

Một rule có thể dùng mặc định khi thiếu field. Cần phân biệt:

- Field vắng mặt.
- Field có giá trị **null**.
- Field có string rỗng.
- Field có số 0.
- Field có boolean false.

Sự khác biệt có thể làm một điều kiện authorization bật/tắt sai. Chỉ cho phép fallback đã được công bố và kiểm thử rõ, không áp dụng truthy/falsy coercion tự do lên dữ liệu quyền.

### 12.3. Expression hợp lệ vẫn có thể gây DoS

Một DSL chỉ gồm phép tính vẫn có thể gây chi phí lớn nếu cho:

- AST sâu hàng nghìn cấp.
- Mảng operand quá dài.
- Phép lũy thừa tạo số rất lớn.
- Regex backtracking phức tạp.
- Truy cập tập dữ liệu khổng lồ.
- Gọi function lặp hoặc recursion.
- Nhiều job đồng thời vượt quota.

Cần giới hạn **độ dài input, số node, depth, tổng phép toán, giá trị trung gian, CPU/memory/time, kích thước output và concurrency**. Một timeout ở tầng HTTP không bảo đảm hủy được mã đang chạy ở thread/process khác.

### 12.4. Regex và các sub-language bên trong DSL

Một rule engine có thể cho phép toán tử **matches** để đánh giá regex. Khi đó, dù outer DSL an toàn, người dùng vẫn có thể điều khiển **ngôn ngữ regex** và gây regex injection hoặc ReDoS.

Nếu không cần regex, dùng phép kiểm tra string literal/prefix. Nếu cần, giới hạn grammar/độ dài, dùng engine phù hợp và kiểm tra hiệu năng. Mỗi ngôn ngữ con trong expression đều cần policy riêng.

## 13. Authorization: rule hợp lệ có thể đưa ra quyết định sai quyền

Giả sử một rule như:

~~~json
{
  "field": "isAdmin",
  "operator": "eq",
  "value": true
}
~~~

được đánh giá trên object do client gửi. Rule có thể đúng cấu trúc, nhưng kết quả **không đáng tin** nếu **isAdmin** do chính client tự khai báo.

### 13.1. Tách dữ liệu từ identity khỏi dữ liệu do user gửi

Đối với quyết định quyền truy cập:

~~~text
Không dùng:
  request.body.role
  request.body.tenantId
  request.body.isAdmin

Ưu tiên:
  identity đã xác thực
  policy/role từ server hoặc nguồn quyền đáng tin
  object ownership được kiểm tra tại thời điểm thao tác
~~~

Expression evaluation không thay thế bước xác thực danh tính và authorization.

### 13.2. Rule không được tự cấp quyền

Một hệ thống có thể cho user tạo rule để **xem báo cáo**, nhưng không có nghĩa rule được quyền gọi **deleteAccount()** hoặc **sendMoney()** trong service. Ngay cả khi evaluator trả true, hành động thực tế cần được API/service kiểm tra authorization độc lập.

Nếu một rule engine có thể gọi function, mọi function được expose cần được đánh giá như một **capability**. Ưu tiên function thuần trả dữ liệu; những hành động có side effect phải được tách sang tầng điều phối có kiểm soát.

### 13.3. Tránh đưa cả domain object vào context

Một object domain có thể chứa:

- Credential hoặc token.
- Method cập nhật database.
- Kết nối network/service client.
- Getter có side effect.
- Thông tin nội bộ không công bố.

Nếu expression engine được phép duyệt object graph, việc expose toàn bộ object mở rộng bề mặt tấn công. Tạo view chỉ đọc tối thiểu, không chứa phương thức nhạy cảm và không làm lộ dữ liệu ngoài quyền.

## 14. Caching, persisted expression và second-order injection

Ứng dụng có thể lưu hoặc cache một expression đã parse:

~~~text
User lưu rule string
  → database hoặc queue
  → cache compiled expression
  → worker chạy sau nhiều giờ/ngày
~~~

Có một số rủi ro:

1. **Expression không được validate khi lưu:** Giá trị nguy hiểm được kích hoạt về sau.
2. **Version thay đổi:** Parser engine hoặc hàm được cho phép mở rộng sau deploy, khiến saved rule cũ có ngữ nghĩa mới.
3. **Context thay đổi:** Một rule ban đầu chỉ có numeric context, sau này được truyền thêm service object.
4. **Cache key sai:** Compiled expression hoặc context của tenant A bị tái sử dụng trong tenant B.
5. **Quyền thay đổi:** User từng có quyền viết rule nhưng hiện không còn được phép thực thi nó.

Cần lưu rule theo một **schema version** và **owner/tenant** rõ; kiểm tra lại vào thời điểm thực thi; invalidate cache khi policy hoặc phiên bản evaluator thay đổi; không cache context mutable/credentials giữa user.

### 14.1. Compiled AST không tự là trusted artifact

Một AST được parse từ input chưa tin cậy vẫn có thể chứa các node gây side effect hoặc tham chiếu field ngoài quyền. Cần validate AST trước khi dùng, kiểm tra version và bảo đảm compilation không kích hoạt chức năng ngoài ý định.

Với các engine có bước compile/evaluate tách biệt, cần xác định **cả hai bước** có thể thực thi custom function, truy cập tài nguyên hoặc gây tải hay không.

## 15. Thiết kế test oracle cho expression evaluation

Bộ test cần phân biệt ba loại kết quả:

1. **Expression hợp lệ theo hợp đồng:** Kết quả đúng với giá trị đã kiểm tra.
2. **Expression ngoài grammar:** Từ chối có kiểm soát, không gọi generic evaluator.
3. **Expression có quyền hoặc tải ngoài hạn mức:** Bị chặn trước hoặc trong evaluation; không phát sinh side effect, rò rỉ hoặc quá tải.

### 15.1. Dữ liệu kiểm thử giả lập

Tạo một order view chỉ có:

~~~json
{
  "tenantId": "tenant-A",
  "totalCents": 125000,
  "status": "paid"
}
~~~

Rule được phép:

~~~json
{
  "field": "totalCents",
  "operator": "gte",
  "value": 100000
}
~~~

Kết quả kỳ vọng là **true** sau khi server đã xác nhận user được xem đơn thuộc tenant A.

Nếu rule thử đọc **internalSecret**, gọi function hoặc tham chiếu tenant B, phải bị từ chối hoặc không thể truy cập qua DSL. Kết quả true/false không đủ chứng minh an toàn nếu evaluator đã thực hiện side effect trước khi trả.

### 15.2. Ma trận test đầu vào và cấu trúc

| ID | Tình huống | Kết quả kỳ vọng |
| --- | --- | --- |
| EX-01 | Phép so sánh đúng kiểu, trong range | Kết quả boolean chính xác |
| EX-02 | Giá trị đúng ngưỡng | Kết quả theo **gte/lte** đã công bố |
| EX-03 | Field không tồn tại | Schema từ chối |
| EX-04 | Field nhạy cảm ngoài allowlist | Schema/authorization từ chối |
| EX-05 | Operator không được hỗ trợ | Từ chối |
| EX-06 | Object chứa **expression** tự do | Strict schema từ chối |
| EX-07 | String thay cho JSON number | Từ chối nếu contract yêu cầu number |
| EX-08 | Null hoặc field vắng mặt | Theo chính sách explicit null/default |
| EX-09 | Số vượt range | Từ chối |
| EX-10 | Float khi cần integer | Từ chối |
| EX-11 | String chứa dấu nháy, ngoặc, ký tự đặc biệt | Được xử lý như data hoặc bị từ chối theo domain |
| EX-12 | Chuỗi giống lời gọi hàm | Không trở thành code thực thi |
| EX-13 | Biểu thức truy cập attribute | Không có node tương ứng trong AST |
| EX-14 | Biểu thức import hoặc dynamic evaluation | Không có grammar/node/capability tương ứng |
| EX-15 | Lũy thừa hoặc toán tử không được hỗ trợ | AST evaluator từ chối |
| EX-16 | AST lồng sâu | Chặn theo depth limit |
| EX-17 | AST quá nhiều node | Chặn theo node count |
| EX-18 | Chuỗi dài vượt ngưỡng | Chặn trước parse |
| EX-19 | Kết quả số vượt range | Chặn ở giá trị trung gian/cuối |
| EX-20 | Regex expression hoặc flag tự do | Từ chối nếu DSL không công bố |
| EX-21 | Mảng rule quá dài | Chặn theo quota |
| EX-22 | User tenant A áp rule lên object tenant B | Authorization từ chối |
| EX-23 | Rule cố kích hoạt side-effect function | Function không được expose/thực thi |
| EX-24 | Saved expression cũ | Revalidate theo schema/policy hiện hành |
| EX-25 | Tái dùng compiled rule qua tenant | Không trộn context/identity |
| EX-26 | Nhiều request đồng thời | Quota/concurrency/timeout hoạt động |
| EX-27 | Lỗi parser/engine | Không lộ stack trace hoặc secret |
| EX-28 | Output chuyển sang HTML/template | Được encode theo ngữ cảnh đích |

### 15.3. Test không được thực thi payload tùy ý trên production

Các chuỗi kiểm thử nên được chạy trên **evaluator demo hoặc môi trường test cô lập**, với dữ liệu giả và quyền hạn chế. Không cần thực hiện các hành động đọc file thật, gửi mạng hoặc gọi shell để “chứng minh” một evaluator quá rộng.

Các test đơn giản như **some_function()**, **object.attribute**, **[1,2]** hoặc **2 ** 100** đủ chứng minh AST allowlist từ chối syntax không thuộc grammar. Sau đó kiểm tra kiến trúc để bảo đảm không tồn tại đường bypass sang một evaluator khác.

Nếu hệ thống có sandbox code thật, sử dụng bộ test chuyên dụng trong môi trường cô lập và quota, không dựa vào HTTP status để suy ra không có side effect.

### 15.4. Property-based testing

Có thể sinh nhiều JSON rule hoặc biểu thức số từ grammar hạn chế và xác minh:

- **Mọi expression được chấp nhận chỉ chứa node/operator trong allowlist**.
- Field chỉ thuộc tập được phép và đúng kiểu.
- Kết quả tương đương một reference evaluator thuần đã kiểm tra.
- Kết quả/intermediate values không vượt range.
- Không tham chiếu biến hoặc object ngoài context được công bố.
- Mọi yêu cầu bị từ chối đều không chạy generic evaluator.
- Tenant/owner restriction áp dụng cho mọi nhánh rule.

Một cách tăng chất lượng test là so sánh evaluator AST với một **mẫu tính toán tham chiếu** cho các biểu thức số nhỏ, đồng thời test boundary và error path.

## 16. Kiểm tra side effect, quyền và tài nguyên

Một test chỉ xác nhận **HTTP 400/422** không chứng minh expression chưa chạy. Có thể việc evaluate đã xảy ra trước validation hoặc error handler trả lỗi sau khi side effect xảy ra.

Với mỗi ca bị từ chối, xác minh:

- Không có file/record nào bị sửa, tạo hoặc xóa ngoài dự kiến.
- Không có network call hoặc command execution ngoài danh sách cho phép.
- Không đọc được secret, role/tenant data ngoài quyền.
- Không cache lại expression sai hợp đồng.
- Không xuất hiện exception message chứa internal variable names, code, token hoặc stack trace.
- Resource usage nằm trong quota; không có job chạy còn sót.
- Không tự retry bằng context có quyền cao hơn khi evaluator thất bại.

Với request được chấp nhận, so sánh kết quả đúng theo semantics của DSL. Một rule an toàn mà trả sai kết quả vẫn có thể dẫn đến lỗi nghiệp vụ nghiêm trọng.

### 16.1. Quan sát và logging

Nên log:

- Request/job ID.
- Principal/tenant đã xác thực theo chính sách.
- Rule type và schema version.
- Số node, depth, duration, reason code khi reject.
- Error class được chuẩn hóa, không phơi lộ engine internals.
- Resource/quota metrics.

Tránh log nguyên expression hoặc context nếu có thể chứa PII, secret, token hoặc dữ liệu nhạy cảm. Với tính năng cần audit rule, lưu trữ phải có cơ chế phân quyền, retention và masking thích hợp.

## 17. Những sai lầm thường gặp

### “Chỉ có expression chứ không có statement, nên không có code injection”

Không đúng. Expression language có thể hỗ trợ method call, property access và extension functions có side effect. Cần xem grammar, evaluator capabilities và context được expose.

### “Đặt globals rỗng rồi eval là sandbox an toàn”

Không có cơ sở để xem đó là ranh giới an toàn đầy đủ. Runtime object graph và khả năng khác có thể vượt giả định. Tránh generic eval cho input chưa tin cậy; dùng AST allowlist hoặc kiến trúc cách ly chuyên dụng.

### “Node vm có context riêng nên chạy code user chắc chắn an toàn”

Không đúng. node:vm không được thiết kế như một lớp cách ly bảo mật hoàn chỉnh cho code không tin cậy. Cần threat model, isolation, quota và kiểm soát quyền rõ.

### “Đã bind value thì mọi field/operator đều an toàn”

Binding bảo vệ **giá trị**, không xác minh tên field, operator, function, method hoặc permission. Structural allowlist và authorization vẫn cần thiết.

### “Một parser hợp lệ nghĩa là expression được phép”

Không đúng. Parser có thể chấp nhận AST nhiều loại node; ứng dụng chỉ nên cho phép subset đã công bố. Cần validate cả kiểu, số node, độ sâu, phạm vi giá trị và quyền.

### “Dùng ast.literal_eval thay eval là an toàn tuyệt đối”

**ast.literal_eval** không đánh giá các expression Python tùy ý như function call, nhưng chỉ hỗ trợ cấu trúc literal nhất định; nó không phù hợp để đánh giá một công thức toán học chung. Ngoài ra, dữ liệu cực lớn hoặc lồng sâu vẫn có thể tiêu thụ tài nguyên. Phải giới hạn kích thước và depth, không coi literal_eval là sandbox/quota.

### “Cấm dấu nháy và từ khóa là đủ”

Không. Grammar có nhiều cách biểu diễn và side effect có thể nằm ở những API không có tên bị cấm. Cách đúng là chỉ chấp nhận cấu trúc được định nghĩa sẵn.

### “Template HTML đã escape nên server-side evaluation không thể bị injection”

Output encoding cho HTML không kiểm soát việc template engine đánh giá expression trước khi render. Nếu người dùng không được viết template source, đừng compile input của họ như template.

### “Rule lưu trong database từ lâu thì đáng tin”

Không. Quyền của chủ sở hữu, policy, context và phiên bản engine có thể thay đổi. Saved rule cần revalidate khi thực thi để ngăn second-order injection.

### “Sandbox sẽ ngăn mọi lỗi mà không cần hạn mức”

Không. Một biểu thức chỉ dùng phép toán được phép vẫn có thể gây DoS do cây sâu hoặc phép toán tốn CPU. Sandbox và quota bổ sung cho giới hạn grammar và dữ liệu.

### “Rule trả true nên có thể thực hiện hành động có quyền”

Không. Rule evaluation chỉ đưa ra một kết quả theo ngôn ngữ đã định. API thực hiện hành động phải xác thực và kiểm tra quyền độc lập, nhất là với hành động có side effect.

## 18. Checklist review pull request

- [ ] Đã xác định đúng nơi dữ liệu đi vào evaluator, parser, template hoặc dynamic code API.
- [ ] Không dùng **eval/exec/new Function** trên input không tin cậy.
- [ ] Đã cân nhắc thay evaluation bằng enum, typed logic hoặc structured rule.
- [ ] Nếu cần DSL, parser/AST chỉ cho phép node, operator, field và function được công bố.
- [ ] Hợp đồng input có schema chặt, đúng kiểu, NULL policy, range, size và schema version.
- [ ] Tên field/property path, function, method và operator không đến từ chuỗi tùy ý của client.
- [ ] Giá trị động được bind qua API engine nếu expression template được giữ cố định.
- [ ] Evaluation context không chứa secret, service handle hoặc object có method nhạy cảm không cần thiết.
- [ ] Authorization theo principal/tenant/owner được kiểm tra trước và tại hành động có side effect.
- [ ] Có hạn mức text length, AST depth/node count, intermediate values và output.
- [ ] Có time/CPU/memory/concurrency limit, không dựa hoàn toàn vào HTTP timeout.
- [ ] Không coi node:vm, empty builtins hay HTML/JSON/SQL escaping là sandbox.
- [ ] Nếu thực sự chạy user code, dùng process/isolation và least privilege theo threat model.
- [ ] Saved rules được revalidate khi chạy và cache không trộn tenant/context.
- [ ] Rule engine không tự bật chức năng dynamic evaluation, reflection hoặc IO ngoài policy.
- [ ] Parser/engine version, extension functions và dependency updates được kiểm soát.
- [ ] Error handling không lộ expression internals, secret hoặc stack trace.
- [ ] Có test cả dữ liệu hợp lệ, syntax bị cấm, cross-tenant, side effect và resource exhaustion.
- [ ] Output của evaluator được kiểm tra và encode theo ngữ cảnh kế tiếp.
- [ ] Kiểm tra thực tế quyền/tài nguyên ở môi trường deploy, không chỉ qua config.

## 19. Câu hỏi tự đánh giá

**Câu 1.** Vì sao một expression đơn giản do client gửi không nên được chạy bằng **eval()**?

**Trả lời:** eval là evaluator của ngôn ngữ JavaScript, có phạm vi cú pháp và khả năng lớn hơn phép tính đơn giản. Input từ client có thể trở thành code, nên cần typed logic hoặc DSL/AST allowlist thay thế.

**Câu 2.** Một API chỉ cần ba phép cộng/trừ/nhân. Có cần cho client gửi JavaScript/Python expression tự do không?

**Trả lời:** Không. Một enum operation với hai operand có kiểu, giới hạn range và kết quả là đủ. Nếu cần dấu ngoặc/công thức, dùng parser AST giới hạn đúng ba toán tử và resource budget.

**Câu 3.** Vì sao cấm từ khóa **import** hoặc **exec** chưa đủ để bảo vệ expression evaluator?

**Trả lời:** Một ngôn ngữ có thể truy cập object graph, method, function alias, extension và có nhiều cách biểu diễn thao tác. Chỉ allowlist node/operator/field/function theo nghiệp vụ mới tạo ranh giới rõ.

**Câu 4.** Một rule đã bind value nhưng lấy **field** trực tiếp từ request. Rủi ro gì còn lại?

**Trả lời:** Client có thể chọn thuộc tính nhạy cảm hoặc path/function ngoài hợp đồng. Cần map field/operator sang cấu trúc được phép và kiểm tra quyền truy cập field đó.

**Câu 5.** Chạy code trong **node:vm** có đủ để coi input không tin cậy là an toàn không?

**Trả lời:** Không. vm không được thiết kế là security sandbox đầy đủ. Nếu phải chạy code user, cần một môi trường thực thi cô lập với quyền, mạng, filesystem, tài nguyên và output được kiểm soát.

**Câu 6.** Vì sao không nên đưa nguyên đối tượng application service vào evaluation context?

**Trả lời:** Expression có thể tiếp cận method/property, credential hoặc side effect mà nghiệp vụ rule không yêu cầu. Nên expose dữ liệu primitive/read-only tối thiểu và function thuần được kiểm soát.

**Câu 7.** Một rule an toàn về cú pháp nhưng đọc **isAdmin** từ JSON body do client gửi. Vấn đề chính là gì?

**Trả lời:** Dữ liệu quyền không đáng tin. Authorization phải dựa vào identity/policy từ nguồn server đáng tin, không vào trường do client tự khai báo.

**Câu 8.** Vì sao test chỉ kiểm tra HTTP 422 chưa chứng minh evaluator không bị lạm dụng?

**Trả lời:** Code có thể đã chạy expression hoặc gây side effect trước khi trả lỗi. Phải kiểm tra dữ liệu, file, network, cache, tài nguyên và thời điểm validation thực sự xảy ra.

**Câu 9.** Saved formula được lưu bằng SQL parameterized query. Khi worker về sau compile nó thành expression, có rủi ro injection không?

**Trả lời:** Có. Parameter binding ở bước lưu chỉ bảo vệ SQL sink. Khi compile saved string, nó có thể trở thành code/expression; phải revalidate và sử dụng DSL/AST allowlist tại thời điểm đánh giá.

**Câu 10.** AST chỉ cho phép cộng/trừ/nhân thì vì sao vẫn phải giới hạn depth, node count và kết quả?

**Trả lời:** Cây quá sâu, quá nhiều phép toán hoặc giá trị trung gian quá lớn vẫn tiêu tốn tài nguyên. Ngăn code injection và ngăn DoS là hai lớp phòng vệ bổ sung cho nhau.

## Kết luận

**Expression evaluation là ranh giới bảo mật khi dữ liệu được nâng thành ngôn ngữ thực thi.** Một biểu thức có thể tính toán đơn thuần hoặc có quyền gọi method, truy cập object graph, function, file và service tùy engine/context. Để phòng code injection, ưu tiên **không dùng generic eval trên input không tin cậy**; thay bằng logic có kiểu, rule JSON có cấu trúc hoặc AST/DSL với allowlist rõ. Khi dùng expression engine, giữ expression template do server sở hữu và bind giá trị bằng API tương ứng; giới hạn mọi capability được expose, áp authorization và quota độc lập. Nếu cần chạy code user thật sự, hãy coi đó là sản phẩm thực thi code với sandbox mạnh, quyền tối thiểu, resource controls và kiểm thử side effect chuyên biệt.
