# Dynamic code execution: thực thi mã động và cách ngăn code injection

> **Chương:** Code injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Chủ đề:** Dynamic code execution — phân biệt dữ liệu và mã thực thi, nhận diện điểm nguy hiểm ở `eval`/`exec`/`Function`/script engine, thiết kế giải pháp thay thế, và cô lập tác vụ khi việc chạy mã động thực sự là yêu cầu của sản phẩm.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **dynamic code execution** và điều kiện làm phát sinh **code injection** khi dữ liệu không tin cậy đi vào trình phân tích/biên dịch/thực thi mã.
2. Nhận diện các **code-execution sink** phổ biến trong JavaScript/Node.js, Python, template/expression engine và hệ thống plugin.
3. Phân biệt **code injection** với SQL/NoSQL/OS command injection, XSS, template injection và lỗ hổng tải module động; hiểu điểm chung là vượt ranh giới dữ liệu–chỉ thị.
4. Dùng JSON + schema validation, registry/allowlist, trình xử lý biểu thức giới hạn hoặc API chuyên biệt để **loại bỏ nhu cầu đánh giá source code từ client**.
5. Giải thích vì sao chỉ xóa ký tự, Base64, danh sách từ khóa cấm, `try/catch` hoặc `eval` với “scope rỗng” **không tạo sandbox bảo mật đáng tin**.
6. Thiết kế một môi trường chạy mã không tin cậy có cách ly thực sự, quyền tối thiểu, quota và giám sát nếu chức năng bắt buộc hỗ trợ user code.
7. Kiểm thử cả khả năng thay đổi cú pháp, truy cập bí mật, side effect, DoS, rò dữ liệu chéo tenant và **second-order injection** qua mã/cấu hình đã lưu.

## 1. Dynamic code execution là gì?

**Dynamic code execution (thực thi mã động)** là việc một chương trình tạo, nạp, biên dịch hoặc đánh giá mã tại thời điểm chạy, thay vì chỉ thực thi các đoạn mã cố định đã được xây dựng và kiểm tra trước khi triển khai.

Ví dụ tình huống hợp pháp:

- Ứng dụng có **plugin system** nạp các module đã được phát hành và ký duyệt.
- Hệ thống automation cho phép chạy **một tập hành động** đã định nghĩa.
- Công cụ phát triển có tính năng **REPL/code playground** để người dùng chạy mã riêng.
- Bộ máy tính biểu thức (expression engine) đánh giá công thức số học.
- Hệ thống dùng template hoặc rules để dựng báo cáo.

Không phải mọi kiểu dynamic execution đều là lỗ hổng. Lỗ hổng xuất hiện khi **nguồn mã hoặc cấu trúc thực thi có thể bị điều khiển bởi nguồn không tin cậy ngoài chính sách**, nhưng lại chạy với quyền và tài nguyên của ứng dụng hoặc một hệ thống có dữ liệu nhạy cảm.

Ví dụ trong Node.js:

```js
// KHÔNG AN TOÀN: biểu thức từ request bị xem là JavaScript source.
const expression = req.body.expression;
const result = eval(expression);
res.json({ result });
```

Nếu `expression` được server đánh giá bằng `eval`, người gửi không còn chỉ cung cấp **dữ liệu**. Họ cung cấp **mã JavaScript** có thể được thực thi trong một môi trường của ứng dụng.

Mục tiêu an toàn là trả lại ranh giới: người dùng **chỉ được chỉ định ý định nghiệp vụ và giá trị**, còn mã/lệnh thực thi hợp lệ do server sở hữu hoặc được cách ly theo cơ chế riêng.

### Code injection không chỉ là “có dấu ngoặc”

Một payload có thể không cần ký tự đặc biệt “đáng ngờ” để ảnh hưởng hành vi. Ngược lại, một chuỗi hợp lệ có dấu nháy/ngoặc không tự nguy hiểm khi được xử lý như dữ liệu thông thường.

**Phép thử cốt lõi:** nếu thay nội dung một trường request mà ứng dụng có thể thay đổi **các hành động/mã lệnh được thực thi**, đó là dấu hiệu của một điểm chuyển dữ liệu sang mã cần được kiểm soát.

## 2. Ranh giới giữa dữ liệu và mã

Cùng một chuỗi có thể được xử lý theo hai cách rất khác nhau.

```js
const input = "1 + 2";

// Dữ liệu: chuỗi được hiển thị hoặc lưu giữ.
const asText = input;

// Mã: chuỗi trở thành biểu thức JavaScript.
const asCode = eval(input);
```

- Với `asText`, ứng dụng lưu **7 ký tự** bao gồm dấu cách và toán tử.
- Với `asCode`, JavaScript engine phân tích biểu thức và thực thi phép cộng, cho ra `3`.
- Nếu input chứa những construct JavaScript khác được engine cho phép, phạm vi tác động có thể vượt xa một phép tính.

### Luồng dữ liệu sai và luồng an toàn

```mermaid
flowchart TD
  A["HTTP body / query / file / DB / queue"] --> B["Parse dữ liệu nhận"]
  B --> C{"Đường xử lý"}
  C -->|Ghép thành source code| D["eval / Function / exec / script engine"]
  D --> E["Chạy với quyền runtime"]
  E --> F["Side effects: dữ liệu, mạng, file, secret"]
  C -->|Schema + lựa chọn nghiệp vụ| G["Server chọn operation đã định nghĩa"]
  G --> H["Thực hiện qua API cụ thể"]
  H --> I["Kiểm tra quyền, quota và output"]
```

Các điểm gọi `eval`, `exec`, `Function`, compiler, module loader, template compiler hoặc script engine được gọi là **sink** vì đó là nơi dữ liệu có nguy cơ biến thành cú pháp thực thi.

Phân biệt:

| Khái niệm | Ví dụ | Vai trò bảo mật |
|---|---|---|
| **Source** | `req.body.rule`, file upload, bản ghi từ database | Có thể không tin cậy, kể cả khi đã lưu từ trước. |
| **Transformation** | Parse JSON, normalize Unicode, decode Base64 | Thay biểu diễn, **không tự cấp độ tin cậy**. |
| **Sink** | `eval`, `new Function`, `exec`, script/template compiler | Chỗ dữ liệu có thể được diễn giải thành code. |
| **Trust boundary** | Dữ liệu client đi vào runtime backend | Phải có policy cụ thể trước khi vượt. |
| **Capability/authority** | Đọc DB, gọi API, file access, network, credential | Quyền mà code bị chèn có thể lợi dụng. |
| **Mitigation** | Không chạy code từ input, allowlist, sandbox thực sự | Ngăn hoặc giới hạn việc dữ liệu trở thành chỉ thị. |

## 3. Code injection khác các dạng injection khác ra sao?

Tất cả các kiểu injection đều có điểm chung: **một nguồn dữ liệu bị diễn giải theo ngôn ngữ không dành cho nó**. Nhưng cú pháp và giải pháp khác nhau.

| Dạng injection | Ngôn ngữ/sink | Cơ chế bảo vệ điển hình |
|---|---|---|
| **Code injection** | JavaScript/Python/PHP script, runtime eval, code compiler | Không thực thi mã từ input; dùng allowlist/DSL; cô lập khi cần user code. |
| **SQL injection** | SQL text | Prepared statement/bind value, allowlist identifier. |
| **NoSQL injection** | Query object/operator/DSL | Schema đúng kiểu, server tạo query structure. |
| **OS command injection** | Shell hoặc argument parser | Không dùng shell với input; executable và argv tách biệt, option allowlist. |
| **LDAP injection** | LDAP filter | Escape assertion value theo RFC 4515, cấu trúc filter cố định. |
| **XPath/XQuery injection** | XPath/XQuery expression | Bind biến, expression/namespace do server định nghĩa. |
| **Template injection** | Template source/expression | Không biên dịch template không tin cậy thành code; giới hạn capability. |
| **XSS** | JavaScript/HTML trong trình duyệt | Output encoding theo context, DOM text APIs, CSP phòng vệ bổ sung. |
| **Prompt injection** | Nội dung chưa tin cậy bị xem là chỉ thị cho AI | Tách chỉ thị/dữ liệu, kiểm soát tool và hành động có quyền. |

Ví dụ: một chuỗi được dùng an toàn như dữ liệu trong JSON **không tự an toàn** nếu sau đó được đưa vào `eval`. Việc encode ký tự cho HTML cũng không thể biến chuỗi thành JavaScript source an toàn.

### Code injection và RCE

**Remote Code Execution (RCE)** là một tác động: đối tượng tấn công có thể khiến hệ thống chạy mã do họ kiểm soát. Code injection là một **đường dẫn kỹ thuật** có thể dẫn tới RCE khi mã được chạy với quyền đủ lớn.

Một lỗ hổng có thể chưa dẫn tới toàn quyền điều khiển hệ thống nếu môi trường thực thi bị giới hạn thật sự; ngược lại, chạy mã trong cùng process có credential và quyền DB có thể gây rò rỉ nghiêm trọng. Phải đánh giá **quyền thực tế của môi trường** thay vì chỉ xem cú pháp có nguy hiểm hay không.

## 4. Những API dynamic execution cần nhận diện

### 4.1. JavaScript và Node.js

```js
// KHÔNG AN TOÀN khi đầu vào là nguồn chưa tin cậy.
const result = eval(userExpression);

// KHÔNG AN TOÀN: constructor tạo hàm từ source string.
const calculate = new Function("x", userFormula);
const value = calculate(10);
```

`eval` có thể đánh giá mã trong ngữ cảnh thực thi hiện tại theo các quy tắc của ngôn ngữ (direct/indirect eval có khác biệt về scope). `Function` constructor tạo hàm từ chuỗi source code và không nên được xem là “eval an toàn” vì phạm vi lexical khác.

Ngay cả khi code không thể truy cập trực tiếp biến local như một trường hợp `eval`, nó vẫn có thể truy cập các capability được cung cấp trong môi trường runtime. **Phân biệt scope không đồng nghĩa sandbox.**

Các vị trí cần review thêm:

- Script được nạp qua `vm` hoặc custom script runner.
- Module loader có đường dẫn không kiểm soát, dynamic `require`/`import()`.
- Template engine biên dịch một template string thành function/source.
- Một số API plugin/rule engine cho phép chạy expression hay callback từ config.
- Wrapper gọi `child_process` hoặc shell: đó còn là OS command injection nếu input đi vào command language.

**Lưu ý:** bản thân `JSON.parse` không thực thi JavaScript như `eval`; dùng đúng parser dữ liệu giúp loại bỏ cả một lớp rủi ro.

### 4.2. Python

```python
# KHÔNG AN TOÀN nếu dữ liệu đến từ nguồn ngoài.
result = eval(user_expression)

# KHÔNG AN TOÀN: exec chấp nhận nhiều statement.
exec(user_script)
```

Trong Python, `eval` đánh giá expression; `exec` thực thi các statement/suite code. Cả hai nguy hiểm nếu source do người khác điều khiển và tiến trình có quyền nhạy cảm.

Không nên thay điều này bằng một “sandbox” tự làm:

```python
# VẪN KHÔNG PHẢI sandbox đáng tin cho mã đối phương.
eval(user_expression, {"__builtins__": {}}, {})
```

Gỡ `__builtins__` khỏi namespace **không tạo môi trường thực thi chống thoát sandbox** cho Python runtime. Trình thông dịch có nhiều đặc tính introspection/object model và những giới hạn khó chứng minh nếu muốn ngăn mã đối phương tiếp cận capability. Khi thực sự phải cho chạy Python từ người dùng, cần cô lập **ngoài tiến trình ứng dụng** và giới hạn quyền hệ điều hành.

### 4.3. Các môi trường khác

- **PHP `eval` hoặc include động**: nếu source/path được lấy từ client, có rủi ro thực thi mã không được phép.
- **Java scripting engine, Groovy, JShell**: chạy source/expression từ ngoài cần capability boundary và policy rõ.
- **Template engines**: tùy engine, template expression có thể gọi hàm, truy cập đối tượng hoặc tải tài nguyên.
- **Rule engines/Expression Language**: nếu cho client tự nhập cả expression với hàm/phép truy cập object, có nguy cơ biểu thức vượt khỏi phạm vi tính toán.
- **Database stored procedure/script**: một số database có ngôn ngữ scripting hoặc extension; nguy cơ phụ thuộc API và quyền thực thi.

**Không suy luận rằng “không có từ khóa eval” thì chắc chắn không có code injection.** Mọi API nhận source, callback name, module name, expression hoặc script để interpreter xử lý đều đáng review.

## 5. Ví dụ: dùng eval chỉ để parse JSON là sai

Ứng dụng có thể lưu một cấu hình như sau:

```json
{
  "operation": "discount",
  "percentage": 10
}
```

Một cách làm không phù hợp:

```js
// KHÔNG AN TOÀN: cấu hình bị xem thành JavaScript source.
const config = eval("(" + req.body.configText + ")");
```

Cách đúng hơn là parse **định dạng dữ liệu**, rồi validate đúng schema:

```ts
import { z } from "zod";

const Config = z.object({
  operation: z.literal("discount"),
  percentage: z.number().min(0).max(100),
}).strict();

function parseConfig(rawText: unknown) {
  if (typeof rawText !== "string" || rawText.length > 4096) {
    throw new Error("Invalid config size/type");
  }

  const parsed: unknown = JSON.parse(rawText);
  return Config.parse(parsed);
}
```

- `JSON.parse` **đọc định dạng dữ liệu JSON**, không chạy source JavaScript.
- Schema giới hạn field, kiểu và miền giá trị.
- `.strict()` từ chối field ngoài hợp đồng.
- `percentage` là số, không phải biểu thức JavaScript do client tự tạo.
- Quyền dùng operation `discount` phải được kiểm tra ở nghiệp vụ, không suy ra từ việc config hợp lệ.

Với Python, dùng `json.loads` cho JSON hoặc `ast.literal_eval` chỉ nếu thực sự cần parse một tập con Python literal có hợp đồng rõ. `ast.literal_eval` **không** là sandbox tổng quát và vẫn có thể gây cạn tài nguyên/stack với input độc hại; cần giới hạn kích thước, độ sâu, thời gian và tốt nhất chọn JSON cho trao đổi dữ liệu.

### JSON parse không giải quyết mọi thứ

Một JSON object hợp lệ vẫn có thể chứa field ngoài quyền:

```json
{
  "operation": "delete_all_accounts",
  "percentage": 10
}
```

Do vậy, parse dữ liệu an toàn là lớp đầu, **validation và authorization** mới quyết định thao tác nào được phép. Không tự tạo một generic operation router có quyền quá rộng chỉ vì input là JSON.

## 6. Thay dynamic code bằng registry/allowlist

Nhiều hệ thống dùng `eval` chỉ vì muốn “cấu hình quyết định hàm nào được gọi”. Khi tập tính năng hữu hạn, hãy dùng **registry ánh xạ key sang function do server định nghĩa**.

### 6.1. Anti-pattern

```js
// KHÔNG AN TOÀN: client đưa source function.
const transform = new Function("value", req.body.transformCode);
const output = transform(inputValue);
```

Việc khởi tạo function từ source code này cho phép client viết một biểu thức/chương trình tùy ý, vượt nhu cầu “chọn phép chuyển đổi”.

### 6.2. Registry an toàn hơn

```ts
import { z } from "zod";

const TransformRequest = z.object({
  operation: z.enum(["upper", "lower", "trim"]),
  value: z.string().max(1000),
}).strict();

const transforms = {
  upper: (value: string) => value.toUpperCase(),
  lower: (value: string) => value.toLowerCase(),
  trim: (value: string) => value.trim(),
} as const;

function runTransform(rawBody: unknown) {
  const input = TransformRequest.parse(rawBody);
  const fn = transforms[input.operation];
  return { result: fn(input.value) };
}
```

Giá trị `operation` chỉ chọn một trong ba hàm đã được review. Không có source code từ request được phân tích như JavaScript. Điều này phù hợp nếu bài toán là **chọn hành động nghiệp vụ**, không phải cung cấp một môi trường lập trình.

### 6.3. Python: registry thay cho eval

```python
from typing import Callable

TRANSFORMS: dict[str, Callable[[str], str]] = {
    "upper": str.upper,
    "lower": str.lower,
    "trim": str.strip,
}

def transform(operation: object, value: object) -> str:
    if not isinstance(operation, str):
        raise ValueError("Invalid operation")
    if operation not in TRANSFORMS:
        raise ValueError("Unsupported operation")
    if not isinstance(value, str) or len(value) > 1000:
        raise ValueError("Invalid input value")

    return TRANSFORMS[operation](value)
```

Đừng dùng `getattr` trực tiếp trên một object có quyền chỉ vì client nhập tên method. Ví dụ `getattr(service, req.body.method)()` có thể mở phạm vi hành vi lớn hơn các hàm được phép; **allowlist có ý nghĩa hơn** việc tin vào việc tên method là một chuỗi hợp lệ.

## 7. Khi cần công thức: định nghĩa ngôn ngữ biểu thức giới hạn

Một sản phẩm có thể cần tính toán như “giảm giá 10%”, “thuế 8%” hoặc “tổng tiền sau chiết khấu”. Không có nghĩa phải cho người dùng viết JavaScript/Python tùy ý.

Có nhiều lựa chọn:

1. **API có cấu trúc**: trường `operation`, `left`, `right`, hoặc một danh sách phép tính đã định nghĩa.
2. **Domain-specific language (DSL)** rất hẹp: chỉ có số và một tập toán tử `+`, `-`, `*`, `/`; không có truy cập object, function call, import hoặc side effects.
3. **Expression evaluator đã được kiểm chứng**: có AST allowlist, giới hạn độ sâu/chi phí, kiểu dữ liệu, độ lớn số và quota.
4. **Mã tùy ý trong sandbox bên ngoài**: chỉ khi sản phẩm thật sự cần khả năng lập trình.

### 7.1. Mô hình JSON thay vì source code

```json
{
  "op": "multiply",
  "left": 25000,
  "right": 3
}
```

Xây evaluator chỉ hỗ trợ một tập phép toán:

```ts
import { z } from "zod";

const Calculation = z.object({
  op: z.enum(["add", "subtract", "multiply"]),
  left: z.number().finite().min(-1000000).max(1000000),
  right: z.number().finite().min(-1000000).max(1000000),
}).strict();

function evaluateCalculation(raw: unknown): number {
  const c = Calculation.parse(raw);

  let result: number;
  switch (c.op) {
    case "add":
      result = c.left + c.right;
      break;
    case "subtract":
      result = c.left - c.right;
      break;
    case "multiply":
      result = c.left * c.right;
      break;
  }

  if (!Number.isFinite(result) || Math.abs(result) > 1000000000) {
    throw new Error("Result outside allowed range");
  }
  return result;
}
```

Đây không phải JavaScript interpreter; nó là **định nghĩa nghiệp vụ** gồm ba toán tử số học. Với dữ liệu tài chính, nên dùng kiểu decimal chính xác hoặc đơn vị tiền nguyên theo yêu cầu; phép tính floating point `number` ở ví dụ chỉ để minh họa bảo vệ ranh giới mã.

### 7.2. AST allowlist nếu buộc nhận expression string

Đối với DSL có syntax riêng, phải:

- Parse bằng parser chuyên biệt thành **Abstract Syntax Tree (AST)**.
- Chỉ chấp nhận các node đã định nghĩa: literal số, toán tử số học cụ thể, biến đã khai báo.
- Từ chối property access, import, function call, assignment, lambda, object construction hoặc reflection nếu không có nhu cầu.
- Giới hạn **độ dài input, node count, depth, giá trị số, số phép toán và thời gian**.
- Kiểm tra kiểu kết quả và lỗi chia cho 0/overflow.
- Không chuyển AST trở lại source JavaScript/Python để gọi `eval`.

**Một whitelist AST chỉ thực sự có ý nghĩa khi evaluator không gọi những capability ngoài ngôn ngữ đã định nghĩa.** Nếu evaluator cho phép “gọi function theo tên” hoặc “đọc property tùy ý”, lại mở một đường mới tới code execution.

## 8. Template và expression engine có thể trở thành nơi thực thi mã

Nhiều template engine dùng cú pháp diễn đạt biến, vòng lặp và logic đơn giản. Một số engine còn cho phép gọi hàm, truy cập đối tượng hoặc mở rộng qua plugin.

Phân biệt:

- **Template cố định + dữ liệu người dùng**: thường là thiết kế đúng nếu engine được cấu hình an toàn và output được encode.
- **Template source do user tự tạo rồi backend biên dịch/chạy**: có thể dẫn tới **server-side template injection (SSTI)** hoặc chạy logic ngoài chính sách.
- **Template output đưa vào trình duyệt**: vẫn cần xử lý **XSS** theo HTML/JS/URL/CSS context.

Ví dụ thay vì cho người dùng gửi `templateSource` có biểu thức tùy ý:

```json
{
  "templateId": "invoice-summary",
  "invoiceId": "8f8a4fdc-12d9-46af-a8f7-08cb8dc43709"
}
```

Backend xác minh người gọi được xem invoice; chỉ chọn `templateId` từ allowlist của những template **do server phát hành**, truyền dữ liệu đã kiểm soát và đảm bảo cơ chế output escaping phù hợp.

**Không tự suy luận rằng một template engine đã escape HTML thì không có SSTI.** HTML escaping bảo vệ việc hiển thị kết quả trong trình duyệt; nó không hạn chế việc **biên dịch và thực thi cú pháp template** ở backend.

### Cấu hình “expression” có thể là chương trình

Một field tên `condition` hay `rule` có thể trông vô hại, nhưng nếu phía sau có lệnh `evaluate(ruleText)` với một ngôn ngữ đủ mạnh, nó là một **nguồn mã**. Phải xem tài liệu engine: hỗ trợ function call, reflection, method access, file/network extension hay không? Expression được phép thao tác dữ liệu gì? Có chi phí tính toán tối đa không?

**Tên gọi trong API không quyết định mức rủi ro.** Điều quan trọng là interpreter nào chạy, quyền mà nó có và những cú pháp bị cho phép.


## 9. Nạp module/plugin động cũng có thể là thực thi mã

Không phải mọi hình thức dynamic code execution đều có tên `eval`. Một ứng dụng có thể nạp file module theo giá trị từ request hoặc bản ghi cấu hình.

### 9.1. Đường dẫn module do client chọn

```js
// KHÔNG AN TOÀN: tên module có thể do client kiểm soát.
const plugin = require(req.body.moduleName);
await plugin.run(req.body.options);
```

Trong CommonJS Node.js, `require` sẽ nạp và đánh giá module theo quy tắc phân giải đường dẫn/tên package. Với ES module, `import(specifier)` cũng có thể nạp/đánh giá mã của module được chọn.

**Dynamic import không có nghĩa là parse raw string như JavaScript source.** Tuy nhiên, nếu người dùng được chỉ định **module nào** sẽ chạy, họ có thể kích hoạt một module ngoài phạm vi hoặc chọn file ở vị trí không được kiểm soát. Đây là một đường điều khiển **code loading/execution**, cần policy riêng.

### 9.2. Thiết kế registry plugin

```ts
type JobType = "thumbnail" | "metadata";

interface Job {
  assetId: string;
}

type Handler = (job: Job) => Promise<unknown>;

const HANDLERS: Record<JobType, Handler> = {
  thumbnail: runThumbnail,
  metadata: runMetadata,
};

async function dispatchJob(
  rawType: unknown,
  job: Job
): Promise<unknown> {
  if (rawType !== "thumbnail" && rawType !== "metadata") {
    throw new Error("Unsupported job type");
  }

  // Chỉ gọi hai hàm đã có trong bản phát hành ứng dụng.
  return HANDLERS[rawType](job);
}
```

Trong ví dụ, `runThumbnail`/`runMetadata` là những hàm được ứng dụng cung cấp; phần `job.assetId` vẫn cần schema validation và authorization. Registry hạn chế **chọn mã chạy** chứ không tự kiểm tra quyền trên asset.

Nếu hệ thống cần nạp nhiều plugin:

- Plugin phải được **phát hành từ nguồn tin cậy**, kiểm soát version/integrity và quyền người cài.
- Chỉ cho phép tên plugin nằm trong registry đã duyệt, không nhận raw path hoặc package name ngoài hợp đồng.
- Không tự lấy plugin từ URL do request gửi rồi chạy.
- Xác minh quyền và capability của plugin: file, network, credential, database, các hệ thống phụ trợ.
- Với plugin do bên thứ ba viết hoặc không thể tin cậy hoàn toàn, cân nhắc chạy **ngoài process** với isolation riêng.
- Kiểm tra dependency và update như một phần supply-chain security.

### 9.3. Python importlib hoặc reflection

```python
# Không phù hợp nếu module_name là raw input.
import importlib

module = importlib.import_module(module_name)
module.run(user_data)
```

Không nên chỉ chặn chuỗi `"os"` hay một vài module name. **Allowlist mapping từ tên tác vụ nghiệp vụ sang những hàm/module đã duyệt** là cách dễ review và kiểm thử hơn.

Tương tự, reflection cho phép gọi method theo tên không có nghĩa ứng dụng nên cho client chọn mọi method. Tên method từ request phải đi qua allowlist và quyền thực thi tương ứng.

## 10. Khi bắt buộc chạy mã do người dùng cung cấp: cần sandbox thật sự

Một số sản phẩm thực sự cung cấp **code playground**, notebook, automation script hoặc môi trường mở rộng do người dùng lập trình. Khi đó “không bao giờ nhận source code” không phù hợp với yêu cầu chức năng.

Tuy nhiên, **mã người dùng phải được xem là đối phương có khả năng hành động**, không thể giả định an toàn chỉ vì có một lớp bọc API.

### 10.1. Vì sao sandbox trong cùng interpreter đáng ngờ?

Ví dụ:

```js
import vm from "node:vm";

// KHÔNG dùng như ranh giới bảo mật cho JavaScript đối phương.
const context = vm.createContext({ x: 1 });
const value = vm.runInContext(userCode, context, {
  timeout: 1000
});
```

`vm` cung cấp cơ chế tạo context/thực thi script, nhưng **không được xem là security sandbox thích hợp cho chạy mã không tin cậy**. Giới hạn thời gian một lần gọi cũng không tự ngăn mọi đường thực thi hoặc mã bất đồng bộ, sử dụng bộ nhớ, tài nguyên ngoài.

Tương tự, Python `eval` với `__builtins__` rỗng, các thư viện lọc AST tự viết không đầy đủ, hoặc những “sandbox” chỉ xóa từ khóa bằng regex **không đáng tin khi phải chống mã có chủ đích vượt quyền**.

### 10.2. Kiến trúc cách ly tham khảo

```mermaid
flowchart TD
    A["Client gửi script"] --> B["Authentication + job authorization"]
    B --> C["Input limit + quota + lưu artifact"]
    C --> D["Queue với danh tính job"]
    D --> E["Worker sandbox cô lập"]
    E --> F["CPU/RAM/time/process limit"]
    E --> G["Filesystem chỉ chứa dữ liệu được cấp"]
    E --> H["Network mặc định tắt/allowlist"]
    E --> I["Không chứa secret của ứng dụng"]
    E --> J["Chạy bằng user quyền tối thiểu"]
    F --> K["Thu output có kích thước giới hạn"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L["Kiểm tra kết quả + lưu metadata"]
    L --> M["Trả output đúng quyền người dùng"]
```

Các biện pháp cần đánh giá:

| Lớp | Bảo vệ | Giới hạn cần kiểm tra |
|---|---|---|
| **Process/container/VM isolation** | Tách mã người dùng khỏi process chính | Không phải mọi container mặc định là sandbox chống mã đối phương. |
| **Filesystem isolation** | Chỉ đọc/ghi dữ liệu đã được cấp | Không mount source code, credential hoặc host filesystem ngoài nhu cầu. |
| **Network policy** | Giảm SSRF, quét mạng, rò dữ liệu | Kiểm soát DNS, metadata endpoint, egress và quyền kết nối thực tế. |
| **OS identity/quyền** | Giảm khả năng sửa hệ thống | Không chạy root/Administrator; giới hạn capabilities. |
| **Resource quota** | Hạn chế CPU, RAM, disk, I/O, process count | Timeout riêng không đủ chống memory exhaustion/fork bomb. |
| **Output quota** | Giới hạn stdout/stderr/artifact | Tránh output vô hạn hoặc file quá lớn. |
| **Job identity/audit** | Theo dõi ai chạy code, đầu vào/phiên bản/policy | Không log source chứa secret hoặc thông tin nhạy cảm không cần thiết. |
| **Lifecycle cleanup** | Dọn sandbox/process/files sau job | Tránh rò dữ liệu giữa các lượt chạy và tiến trình còn tồn tại. |

Một **sandbox** chỉ đáng tin khi có mô hình đe dọa, cấu hình isolation cụ thể, hardening và kiểm thử cho chính hệ điều hành/runtime được triển khai.

### 10.3. Tách vùng chạy mã với ứng dụng chính

Không chạy mã từ người dùng trong cùng process nắm **database credential, session signing key hoặc API token**. Các giá trị này không nên có trong sandbox env, mount, memory hay file. Worker thực thi code nên nhận dữ liệu **ít nhất cần thiết** và trả kết quả qua kênh được xác thực, không được quyết định truy vấn dữ liệu nhạy cảm thay cho API chính.

Nếu người dùng được cấp khả năng gọi một số API, hãy cấp **capability token có scope hẹp, thời hạn ngắn** và kiểm tra quyền từng request. Token không được tự động cho phép đọc mọi bản ghi cùng tenant hoặc thực hiện hành động quản trị.

### 10.4. “Chạy script trong process con” chưa đủ

Tạo process riêng không đồng nghĩa isolation nếu:

- Process con chạy bằng **cùng tài khoản quyền rộng**.
- Nó thừa hưởng toàn bộ environment secrets.
- Nó có thể mở file/port/DB của ứng dụng chính.
- Nó có network egress tùy ý.
- Nó có thể sinh vô hạn process con hoặc ghi nhiều disk.
- Những file tạm được dùng chung giữa nhiều tenant.

Do đó, Process API tách executable giúp giảm **OS shell injection**, nhưng nhu cầu chạy **user code** còn cần **sandbox và policy capability**.

## 11. Input đã lưu cũng có thể trở thành code: second-order injection

Một ứng dụng có thể cho người dùng lưu một “công thức” hoặc “rule” vào database. Sau vài giờ, worker tải lại để chạy.

```js
// KHÔNG AN TOÀN: rule từng được người dùng lưu.
const savedRule = await rules.findById(ruleId);
const check = new Function(
  "record",
  "return " + savedRule.expression
);

if (check(currentRecord)) {
  // ...
}
```

Dù `savedRule.expression` đến từ database nội bộ, **nguồn gốc ban đầu** có thể là người dùng, webhook, đối tác hoặc một hệ thống khác. Khi worker nối và biên dịch expression thành JavaScript, đó là nguy cơ **second-order code injection**: input đi vào từ trước, chỉ ở giai đoạn sau mới biến thành mã.

### Thiết kế saved rule có cấu trúc

Thay vì lưu nguyên source code:

```json
{
  "name": "Đơn hàng giá trị cao",
  "field": "totalCents",
  "operator": "gte",
  "threshold": 1000000
}
```

Backend phải:

1. Validate lại saved configuration ở **thời điểm chạy**, kể cả khi bản ghi đã được validate lúc lưu.
2. Dùng schema có version và cách migrate các bản ghi cũ.
3. Chỉ cho phép field/operator phù hợp nghiệp vụ (ví dụ `totalCents` + `gte`).
4. Xác minh quyền của **người kích hoạt**, quyền của chủ saved rule và tài nguyên đang được xử lý.
5. Chọn một bộ xử lý điều kiện **đã được viết trong code**; không nối text saved rule thành `eval`.
6. Kiểm tra số lượng bản ghi, quota, side effects và audit.

Cùng nguyên tắc áp dụng cho dữ liệu lấy từ file cấu hình, CI artifact, queue, spreadsheet, tài liệu và kết quả của AI: **“đã được lưu” không có nghĩa “được phép thực thi”.**

### Lưu mã thật sự như artifact

Với sản phẩm code playground, có thể lưu source code như **dữ liệu artifact** để sau đó chạy trong sandbox được cấp quyền. Nhưng việc lưu source phải có thông tin owner, phiên bản, hash/integrity, policy, giới hạn và audit. Không tự động đổi một đoạn text lưu trong database thành **module có quyền backend**.

## 12. Những sai lầm khiến code injection dễ bị bỏ sót

### 12.1. “Chỉ cấm một vài từ khóa”

Blacklist các chuỗi như `import`, `require`, `process` hoặc tên module không bảo đảm ngăn code execution. Ngôn ngữ lập trình có nhiều cách diễn đạt tương đương, mã hóa, API gián tiếp và môi trường khác nhau. Nếu không cần chạy code, **loại bỏ sink** thay vì cố lọc một ngôn ngữ Turing-complete bằng regex.

### 12.2. “Base64 hoặc JSON.stringify giúp code trở nên an toàn”

Base64 chỉ đổi biểu diễn. Nếu code decode rồi `eval` thì nguy cơ quay lại. `JSON.stringify` giúp biểu diễn dữ liệu JSON, nhưng nếu một bước sau lấy phần text rồi đưa vào script engine, ranh giới vẫn bị vượt.

### 12.3. “Dùng try/catch là đủ”

`try/catch` chỉ xử lý lỗi trong phạm vi có thể bắt được; nó không ngăn được những side effect đã xảy ra, không tự thu hồi credential, file đã ghi hoặc network request đã gửi.

### 12.4. “Có TypeScript type nên giá trị không thể là code”

TypeScript type assertion không validate input runtime. Trường `operation as SafeOperation` có thể vẫn chứa string tùy ý từ mạng. Cần runtime schema và allowlist ở boundary.

### 12.5. “Không có shell, vì vậy không có code injection”

Một process có thể không dùng shell nhưng lại là **interpreter** được gọi với source/script do client gửi. Tách argv ngăn shell parsing trực tiếp nhưng không ngăn Python/Node/PowerShell/engine được yêu cầu chạy mã.

### 12.6. “Client được chọn method name vì chỉ là string”

Tên hàm, module, template hoặc plugin là **selector hành vi**, không phải dữ liệu không tác động. Cần enum/registry; với hành động có quyền, kiểm tra authorization theo từng operation.

### 12.7. “Template đã escape HTML nên không thể chạy code”

Output encoding cho HTML không bảo vệ trước engine **biên dịch template source**. SSTI và XSS là hai rủi ro cần kiểm soát độc lập.

### 12.8. “Chỉ tính biểu thức số học nên có thể eval”

Ngay cả một biểu thức số học tưởng như đơn giản có thể chứa construct khác nếu được đưa vào một ngôn ngữ đầy đủ. Hãy dùng parser/DSL số học hẹp, AST allowlist và giới hạn chi phí; không mở quyền thực thi của runtime.

### 12.9. “Chạy trong Docker là sandbox tuyệt đối”

Container có thể vẫn có mount host, network, quyền root, capabilities hoặc secret. Khi threat model là **mã cố tình độc hại**, isolation phải được thiết kế/kiểm tra chứ không chỉ có tên container.

### 12.10. “Không có response thì không thể gây hậu quả”

Mã bị thực thi có thể tạo side effect: thay đổi dữ liệu, gửi request, ghi file hoặc tạo job. Test phải xem **hành vi hệ thống**, không chỉ HTTP status hoặc body.

## 13. Kết hợp chống code injection với authorization và tài nguyên

Mọi thao tác động đều phải có bốn lớp độc lập:

**(1) Contract đầu vào.** Xác định field và kiểu dữ liệu, enum, độ dài, cấu trúc nested, số lượng phần tử. Đừng chấp nhận một field `source` chỉ vì sản phẩm gọi nó là “rule”.

**(2) Cấu trúc thực thi.** Bộ xử lý do server định nghĩa; không ghép source code. Với DSL cần grammar hẹp, giới hạn node/độ sâu và không có capability ngoài chính sách.

**(3) Quyền.** Người gọi có được dùng operation đó không? Có được truy cập tài nguyên của tenant/owner được chỉ định không? Nếu user cung cấp ID của object khác, code không được bỏ qua quyền chỉ vì expression hợp lệ.

**(4) Tài nguyên và side effect.** Giới hạn thời gian, CPU/RAM, số request, số job, output, disk, network và transaction. Kiểm tra kết quả và rollback/cleanup khi cần.

### Một biểu thức hợp lệ vẫn có thể gây DoS

Một DSL không có I/O vẫn có thể cho phép phép toán đòi hỏi quá nhiều CPU, recursion hoặc biểu thức rất sâu; ví dụ luồng tính số lớn, số vòng lặp hoặc kết hợp nhiều danh sách.

Nếu dùng AST evaluator, cần kiểm tra **chi phí trước/suốt quá trình đánh giá**, không chỉ validate node type. Với sandbox thực thi mã tùy ý, cần quota cấp OS và giới hạn tổng thời gian/công việc.

### Một operation hợp lệ vẫn có thể sai quyền

```json
{
  "operation": "export_orders",
  "tenantId": "tenant-other"
}
```

Ngay cả khi `export_orders` nằm trong allowlist, backend phải lấy tenant scope từ danh tính đã được xác minh hoặc kiểm tra quyền đổi tenant. **Allowlist operation không thay authorization trên dữ liệu.**

## 14. Tình huống thực hành: rule engine duyệt đơn hàng

Một hệ thống cho phép người quản lý tạo rule lọc đơn hàng, và hiện đang làm:

```js
// KHÔNG AN TOÀN: biểu thức tự do do người dùng lưu.
const predicate = new Function(
  "order",
  "return (" + savedRule.code + ")"
);

const selected = orders.filter(predicate);
```

### Yêu cầu thực tế

Người quản lý chỉ cần quy tắc:

- Trường `totalCents` hoặc `status`.
- So sánh tổng tiền với một ngưỡng.
- Kiểm tra trạng thái thuộc `paid`, `pending`.
- Chỉ áp dụng cho order trong tenant mà manager có quyền.
- Không đọc filesystem, DB khác hoặc gọi network.

### Bước 1. Thiết kế schema rule

```json
{
  "type": "amount_at_least",
  "thresholdCents": 1000000
}
```

### Bước 2. Dịch rule thành thao tác dữ liệu

```ts
import { z } from "zod";

const Rule = z.discriminatedUnion("type", [
  z.object({
    type: z.literal("amount_at_least"),
    thresholdCents: z.number().int().min(0).max(1000000000),
  }).strict(),
  z.object({
    type: z.literal("status_is"),
    status: z.enum(["paid", "pending"]),
  }).strict(),
]);

type Order = {
  tenantId: string;
  totalCents: number;
  status: "paid" | "pending" | "cancelled";
};

function matchesRule(
  rawRule: unknown,
  order: Order,
  verifiedTenantId: string
): boolean {
  const rule = Rule.parse(rawRule);

  if (order.tenantId !== verifiedTenantId) {
    return false;
  }

  switch (rule.type) {
    case "amount_at_least":
      return order.totalCents >= rule.thresholdCents;
    case "status_is":
      return order.status === rule.status;
  }
}
```

Trong mã minh họa, `verifiedTenantId` phải có từ ngữ cảnh server đã xác thực. Ứng dụng còn cần kiểm tra **quyền thực thi rule và quyền đọc từng order**; một so sánh tenant đơn giản không đủ cho mọi mô hình quyền.

Nếu dữ liệu quá lớn, nên dịch rule thành **query có parameterization** trên database, thay vì lấy toàn bộ order vào bộ nhớ rồi lọc. Query builder phải do server kiểm soát; tránh biến rule JSON thành raw SQL/NoSQL filter không có allowlist.

### Bước 3. Kiểm soát dữ liệu lưu

Saved rules phải có owner, tenant, version schema và audit; trước khi dùng lại, validate nội dung với schema hiện hành. Nếu quyền người dùng đã bị thu hồi, **rule cũ không được tiếp tục chạy với quyền cũ**.

## 15. Ma trận kiểm thử Dynamic code execution

| Nhóm test | Input hoặc tình huống | Kỳ vọng |
|---|---|---|
| Chọn operation hợp lệ | `upper`, `lower`, `trim` | Chỉ gọi handler server đã định nghĩa. |
| Operation lạ | Tên method/module ngoài registry | Bị từ chối, không invoke động. |
| Raw code field | Body có `script`, `source` hoặc `transformCode` | Không được chuyển vào eval/Function/exec. |
| JSON sai kiểu | Object/array thay scalar | Runtime schema từ chối. |
| Field ngoài schema | Thêm field `adminAction` | Không ảnh hưởng operation được thực thi. |
| Giá trị có dấu nháy/ngoặc | Text chứa `'`, `"`, `()` | Được xử lý như dữ liệu, không đổi mã thực thi. |
| Chuỗi giống code | String chứa biểu thức/function call | Vẫn là text, không có side effect. |
| Dynamic module | Client đề xuất package hoặc path | Không nạp module ngoài allowlist. |
| Template tùy ý | Client gửi template source | Không được biên dịch trong backend có quyền. |
| Saved rule cũ | Expression từng được lưu trong DB | Revalidate, không eval raw source. |
| Cross-tenant | Rule/asset thuộc tenant khác | Không xem/sửa dữ liệu ngoài quyền. |
| Permission thay đổi | Owner mất quyền chạy rule | Worker từ chối thực thi ở thời điểm chạy. |
| Expression phức tạp | AST sâu, số lớn, nhiều phép toán | Giới hạn node/depth/CPU/time có hiệu lực. |
| Infinite loop | Mã người dùng cố tình không dừng | Sandbox bị timeout/quota và cleanup. |
| File/network access | User code cố dùng resource ngoài scope | Sandbox/capability policy từ chối. |
| Environment secrets | Sandbox chạy không có credential chính | Không thể đọc secret do không được cấp. |
| Output lớn | Mã tạo stdout/artifact quá cỡ | Output cap, quota và cleanup. |
| Side effects | Script/handler có lỗi giữa chừng | Không để trạng thái bất nhất hoặc thay đổi trái quyền. |
| Concurrent jobs | Nhiều job cùng lúc | Queue và giới hạn tài nguyên áp dụng. |
| Error handling | Syntax error hoặc runtime failure | Không lộ stack trace/secret, không âm thầm báo thành công. |
| Downstream output | Kết quả đưa sang HTML/SQL/AI | Dùng output encoding/bind và quyền theo sink mới. |

### Integration test: kiểm tra toàn bộ luồng

1. Gửi request qua HTTP parser thật, bao gồm dữ liệu sai kiểu, trùng key, field lạ và body lớn.
2. Instrument những **code-execution sink** được sử dụng; xác nhận input không đi vào `eval`/`Function`/`exec` hoặc compiler tùy ý.
3. Với registry/DSL, xác nhận chỉ handler và node đã cho phép được chọn.
4. Dùng dữ liệu của ít nhất hai tenant; test quyền người tạo rule, người kích hoạt và tài nguyên được xử lý.
5. Với sandbox, kiểm tra file/network/credential access, timeout, CPU/RAM/disk quota, concurrent jobs và process cleanup.
6. Kiểm tra side effects trong DB, filesystem, event queue và log; không chỉ dựa vào HTTP response.
7. Không chạy mã thử nghiệm có tác động thật trên production; dùng môi trường cách ly và data giả.
8. Không log source chứa secret, input cá nhân, token hoặc full sandbox output nếu không được phép.

### Kiểm thử bất biến chính

Với cùng một `operation` hợp lệ, việc đổi `value` không được làm thay đổi **hàm được gọi**. Với cùng một DSL rule type, việc đổi `thresholdCents` không được làm xuất hiện node AST ngoài grammar. Với code playground, cùng một user script không được có thêm quyền **chỉ vì dùng input khác hoặc chạy trong phiên sandbox khác**.

## 16. Checklist code review

- [ ] Đã kiểm kê mọi code-execution sink: `eval`, `new Function`, Python `eval`/`exec`, template/script engines, module loaders, reflection, interpreter subprocess.
- [ ] Đã phân biệt dữ liệu với mã và xác định những nguồn không tin cậy, kể cả config/rule lưu trong DB.
- [ ] Không dùng `eval` để parse JSON hoặc cấu hình; dùng parser dữ liệu với schema runtime.
- [ ] Nếu chỉ cần chọn chức năng, dùng enum/registry/allowlist thay vì source code/method name tùy ý.
- [ ] Nếu cần công thức, định nghĩa DSL hẹp, AST allowlist, kiểm tra kiểu, node count, depth và chi phí.
- [ ] Không dùng regex/blacklist, Base64, `try/catch` hoặc “scope rỗng” làm sandbox.
- [ ] Không xem Node.js `vm` hoặc Python `eval` hạn chế builtins là ranh giới bảo mật cho mã đối phương.
- [ ] Tên module, plugin path và function được kiểm soát từ registry phát hành đáng tin; dependency/integrity được quản lý.
- [ ] Template source và expression engine có chính sách riêng; output encoding HTML không thay bảo vệ SSTI.
- [ ] Nếu bắt buộc chạy user code, sandbox chạy **ngoài process chính** với filesystem/network isolation, quyền tối thiểu và không có secret.
- [ ] Có CPU/RAM/disk/process/output quota, timeout, concurrency limit và lifecycle cleanup.
- [ ] Xác thực người dùng và kiểm tra quyền operation, tenant, owner và resource độc lập với validation.
- [ ] Saved rules/config được validate lại ở thời điểm chạy và không tự trở thành trusted code.
- [ ] Output của dynamic execution được xác minh, giới hạn và bảo vệ đúng sink khi đưa vào SQL, HTML, template hoặc AI.
- [ ] Có test code-like input, field sai, module lạ, quyền cross-tenant, side effects, resource exhaustion và sandbox escape policy.
- [ ] Giám sát và audit lưu metadata đủ điều tra mà không làm lộ secret hoặc dữ liệu nhạy cảm.

## Ghi nhớ

**Dynamic code execution trở thành code injection khi dữ liệu không tin cậy bị đưa vào trình thông dịch/biên dịch như mã được phép chạy.** Cách phòng vệ mạnh nhất cho API nghiệp vụ là **loại bỏ dynamic code execution từ input**, thay bằng JSON/schema, enum, registry hoặc DSL giới hạn. Khi sản phẩm thực sự cần user code, hãy chạy trong **môi trường cách ly với quyền và tài nguyên bị giới hạn**, không dựa vào `eval` có blacklist hoặc sandbox trong cùng interpreter. Luôn xác minh quyền của thao tác, coi dữ liệu đã lưu là chưa tin cậy khi tái sử dụng, và kiểm tra output/side effects theo ngữ cảnh tiếp theo.
