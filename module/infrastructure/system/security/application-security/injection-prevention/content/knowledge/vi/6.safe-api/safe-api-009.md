# API không eval string: giữ dữ liệu tách khỏi mã và chỉ thị thực thi

> **Chương:** Safe API  
> **Bài học:** API không eval string  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION` — tìm hiểu injection khi dữ liệu không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi. Phạm vi gồm SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và các kỹ thuật tham số hóa, output encoding, kiểm thử, phòng vệ theo ngữ cảnh.

## Mục tiêu học tập

Sau khi học, bạn có thể:

1. Nhận diện các API **thực thi hoặc diễn giải chuỗi như mã**: JavaScript `eval`/`Function`, Python `eval`/`exec`, shell, raw SQL, template source và các dạng interpreter khác.
2. Giải thích vì sao lọc ký tự hoặc biểu thức chính quy không thể biến chuỗi tùy ý thành mã thực thi an toàn.
3. Thay thiết kế “nhận chuỗi rồi thực thi” bằng **API có cấu trúc**, dữ liệu có kiểu, callback định sẵn, parameter binding hoặc một ngôn ngữ miền hẹp.
4. Phân biệt những phép **parse dữ liệu** được thiết kế cho định dạng cụ thể với việc đánh giá **ngôn ngữ chương trình**.
5. Tổ chức kiểm thử, migration và review để tránh code injection trực tiếp lẫn injection gián tiếp qua wrapper, job và dữ liệu đã lưu.

## 1. Vấn đề cốt lõi: dữ liệu bị diễn giải thành mã

**Eval string** là cách gọi một chuỗi ký tự để một interpreter phân tích nó như **chương trình, biểu thức hoặc chỉ thị có thể thực thi**. Khi chuỗi do nguồn không tin cậy ảnh hưởng, ứng dụng có thể trao cho dữ liệu khả năng quyết định hành vi vốn phải do code và chính sách của ứng dụng kiểm soát.

Ví dụ JavaScript:

```javascript
const expression = req.body.expression; // Input từ client.
const result = eval(expression);        // Có nguy cơ code injection.
```

Ví dụ Python:

```python
expression = request.json["expression"]
result = eval(expression)  # Diễn giải input như biểu thức Python.
```

Hai ví dụ này cho phép người gửi quyết định cú pháp được interpreter đánh giá trong tiến trình ứng dụng. Hậu quả cụ thể tùy ngôn ngữ, scope, runtime và quyền tiến trình, nhưng **ranh giới dữ liệu → mã đã bị phá vỡ**.

Điều này tương tự bản chất của nhiều dạng injection:

```text
Nguồn không tin cậy
  HTTP / file / DB / queue / log / trang web
                    |
                    v
       Giá trị được parse/ghép chuỗi
                    |
                    v
          SINK diễn giải cú pháp
   +------------------------------------+
   | eval / exec / Function             |
   | shell / SQL / NoSQL expression     |
   | LDAP / XPath / template / HTML     |
   | LLM nhận nội dung như chỉ thị       |
   +------------------------------------+
                    |
                    v
          Hành vi ngoài dự định
```

Cốt lõi của **API không eval string** là làm cho dữ liệu được **truyền như giá trị**, còn cấu trúc thao tác và quyền thực thi được giữ trong phần code đáng tin cậy.

## 2. Không phải mọi hàm nhận string đều là eval

Một API nhận string chưa chắc nguy hiểm. Cần hỏi: **ngôn ngữ nào sẽ phân tích chuỗi và kết quả có quyền gây hành vi gì?**

| API / thao tác | Vai trò của string | Rủi ro cần xem |
|---|---|---|
| `JSON.parse(text)` | Parse theo cú pháp JSON thành giá trị dữ liệu | Không thực thi JavaScript; vẫn cần giới hạn kích thước, schema và xử lý object an toàn |
| `Number(text)` | Chuyển sang số theo quy tắc JavaScript | Validation/coercion và sai nghĩa nghiệp vụ |
| `eval(text)` | Đánh giá text như JavaScript | Code injection nếu text không tin cậy |
| `new Function(text)` | Biên dịch text thành phần thân hàm JavaScript | Code injection; không an toàn chỉ vì không gọi `eval` |
| `setTimeout(text, delay)` | Một số runtime/browser nhận string làm code | Có thể thực thi code string; dùng callback function |
| `ast.literal_eval(text)` (Python) | Parse tập literal Python giới hạn | Không thực thi code tùy ý như `eval`; vẫn có rủi ro tiêu thụ tài nguyên với dữ liệu xấu |
| `subprocess.run(["cmd", arg], shell=False)` | Gửi executable và argv như dữ liệu cấu trúc | Không qua shell; vẫn cần kiểm soát option, executable, đường dẫn và quyền |
| `subprocess.run("cmd " + input, shell=True)` | Shell diễn giải chuỗi lệnh | OS command injection |
| DB prepared statement + parameter | Query là cấu trúc xác định; giá trị được bind riêng | Chống SQL injection ở vị trí giá trị; dynamic identifier vẫn cần allowlist |
| Template engine render input như template source | Chuỗi được parse theo ngôn ngữ template | Server-side template injection nếu source không đáng tin |
| DOM `textContent` | Chuỗi được chèn thành văn bản | Phù hợp với text; không diễn giải HTML markup |
| DOM `innerHTML` | Chuỗi được parse thành HTML markup | XSS hoặc DOM injection nếu input không được xử lý theo chính sách |

**Parse dữ liệu** và **thực thi code** là hai hành vi khác nhau, nhưng một parser dữ liệu vẫn có thể bị lạm dụng nếu ứng dụng đưa kết quả parser vào một sink khác hoặc nếu parser/định dạng cho phép biểu thức mạnh. Ví dụ `JSON.parse` không chạy JavaScript, nhưng việc truyền nguyên object vừa parse vào NoSQL filter có thể gây **NoSQL operator injection**.

## 3. Vì sao lọc ký tự không sửa được eval?

Giả sử một ứng dụng muốn nhận biểu thức tính toán do người dùng nhập. Lập trình viên cấm các từ khóa được xem là nguy hiểm, rồi vẫn sử dụng `eval`:

```javascript
function calculateUnsafe(input) {
  if (input.includes("function") || input.includes("import")) {
    throw new Error("Forbidden token");
  }
  return eval(input);
}
```

Cách này không tạo được ranh giới an toàn vì:

- JavaScript có nhiều biểu thức, toán tử, property access và dạng cú pháp; danh sách vài chuỗi không mô tả được toàn bộ ngôn ngữ.
- Có thể có nhiều cách biểu diễn cùng hành vi; phép lọc chuỗi không hiểu cú pháp thực tế.
- Các phiên bản runtime và thư viện có thể bổ sung cú pháp hoặc hành vi.
- Dữ liệu hợp lệ cũng có thể chứa các từ bị cấm, dẫn tới lỗi nghiệp vụ.
- Dù cấm một số lệnh, interpreter vẫn đang chạy **ngôn ngữ mạnh hơn tính năng cần thiết**.

Bài toán thật sự là **ngôn ngữ mà ứng dụng định cho phép là gì**. Nếu tính năng chỉ cộng, trừ, nhân, chia hai số thì API nên nhận hai số và một toán tử enum, chứ không nhận mã JavaScript tùy ý.

## 4. JavaScript: thay eval bằng dữ liệu và hàm định sẵn

### 4.1. Tính toán theo thao tác có cấu trúc

Thay vì gửi `"2 + 3"` rồi `eval`, client gửi:

```json
{
  "left": 2,
  "right": 3,
  "operation": "add"
}
```

Server kiểm tra kiểu, phạm vi và ánh xạ operation tới hành vi cố định:

```javascript
const OPERATIONS = Object.freeze({
  add: (a, b) => a + b,
  subtract: (a, b) => a - b,
  multiply: (a, b) => a * b,
  divide: (a, b) => a / b
});

function calculate(input) {
  const { left, right, operation } = input;

  if (typeof left !== "number" || !Number.isFinite(left) ||
      typeof right !== "number" || !Number.isFinite(right)) {
    throw new Error("Operands must be finite numbers");
  }

  const operationFn = Object.prototype.hasOwnProperty.call(
    OPERATIONS, operation
  ) ? OPERATIONS[operation] : undefined;

  if (!operationFn) {
    throw new Error("Unsupported operation");
  }
  if (operation === "divide" && right === 0) {
    throw new Error("Division by zero");
  }

  const result = operationFn(left, right);
  if (!Number.isFinite(result)) {
    throw new Error("Result outside supported range");
  }
  return result;
}
```

Điểm an toàn là người gọi chỉ chọn **một khóa hợp lệ**, không định nghĩa code hoặc callable tùy ý. Ví dụ không giới hạn độ lớn số học theo nghiệp vụ; trong sản phẩm thật có thể cần thêm phạm vi giá trị và kiểm soát độ chính xác.

### 4.2. Gọi callback thay vì string timer

```javascript
// Không nên: string được browser diễn giải như mã.
setTimeout("refreshDashboard()", 1000);

// Nên: truyền callback đã được ứng dụng khai báo.
setTimeout(refreshDashboard, 1000);

// Nếu cần tham số, truyền dữ liệu qua closure.
setTimeout(() => refreshDashboard(dashboardId), 1000);
```

Tương tự, không tạo tên hàm từ chuỗi rồi chạy qua `eval`. Sử dụng bảng dispatch:

```javascript
const handlers = Object.freeze({
  refresh: refreshDashboard,
  export: exportReport
});

function dispatch(action, context) {
  if (!Object.prototype.hasOwnProperty.call(handlers, action)) {
    throw new Error("Unsupported action");
  }
  // Phân quyền và validation cho hành động cụ thể phải thực hiện tại đây.
  return handlers[action](context);
}
```

Allowlist action chỉ giới hạn **loại hành động**; vẫn cần xác thực quyền của người gọi, tham số và tài nguyên đích. Không tự động dùng `handlers[action]` trên object có prototype nếu không xác minh key sở hữu của map.

### 4.3. Vì sao `new Function` không phải giải pháp thay thế?

```javascript
// Vẫn biên dịch input thành JavaScript:
const execute = new Function("value", req.body.code);
const result = execute(5);
```

`Function` có khác biệt về scope so với `eval`, nhưng vẫn thực thi mã được tạo từ string. Việc chuyển từ `eval` sang `Function` không sửa nguyên nhân là **input điều khiển chương trình được thực thi**. Những thư viện “expression evaluator” cũng cần được đánh giá theo **ngôn ngữ và capability thực sự**, không chỉ theo tên gọi.

## 5. JavaScript: parse JSON thay vì eval object literal

Một pattern cũ là nhận chuỗi JSON rồi gọi `eval`:

```javascript
// Không nên: chuỗi "JSON" thực tế có thể bị đánh giá như JavaScript.
const data = eval("(" + requestBody + ")");
```

Dùng parser JSON:

```javascript
let data;
try {
  data = JSON.parse(requestBody);
} catch {
  throw new Error("Malformed JSON");
}

if (data === null || typeof data !== "object" ||
    Array.isArray(data) ||
    typeof data.displayName !== "string" ||
    data.displayName.length < 1 ||
    data.displayName.length > 80 ||
    !["vi", "en"].includes(data.locale)) {
  throw new Error("Invalid request schema");
}
```

JSON có ngữ pháp dữ liệu, không có câu lệnh JavaScript. Nhưng **JSON.parse không tự validation** về trường hợp sử dụng: object có thể chứa field ngoài mong đợi, cấu trúc lồng sâu, giá trị lớn hoặc khóa đặc biệt. Khi dùng object trong logic cho phép thay đổi property, nên xác định schema, tạo object đích có trường rõ ràng và không merge toàn bộ dữ liệu bên ngoài vào object đặc quyền.

Ví dụ, thay vì sao chép nguyên object vào thiết lập người dùng:

```javascript
const profile = {
  displayName: data.displayName,
  locale: data.locale
};
// Kiểm tra type/length/enum trước khi sử dụng.
```

Không làm kiểu `Object.assign(systemConfig, data)` khi `data` có thể chứa field ngoài hợp đồng. Vấn đề mass assignment/prototype-related behavior là rủi ro riêng từ **cách sử dụng dữ liệu parse**, không phải vì JSON parser thực thi mã.

## 6. Python: thay eval/exec bằng cấu trúc và parser dữ liệu

### 6.1. Dùng JSON parser cho dữ liệu JSON

```python
# Rủi ro: input được chạy như một biểu thức Python.
raw = request.get_data(as_text=True)
obj = eval(raw)
```

Nếu hợp đồng là JSON, sử dụng `json.loads` và xác minh schema:

```python
import json

def parse_profile(raw: str) -> dict:
    if not isinstance(raw, str) or len(raw) > 10_000:
        raise ValueError("Invalid payload size")

    data = json.loads(raw)
    if not isinstance(data, dict):
        raise ValueError("JSON object required")

    name = data.get("displayName")
    locale = data.get("locale")

    if not isinstance(name, str) or not (1 <= len(name) <= 80):
        raise ValueError("Invalid displayName")
    if not isinstance(locale, str) or locale not in {"vi", "en"}:
        raise ValueError("Unsupported locale")

    return {"displayName": name, "locale": locale}
```

Đây là một API nhận **dữ liệu có kiểu**, giữ quyền quyết định các trường và chức năng ở phía server.

### 6.2. `ast.literal_eval` có phải hoàn toàn an toàn không?

`ast.literal_eval` chỉ hỗ trợ các literal Python nhất định, không thực thi biểu thức tùy ý theo cách `eval` có thể làm. Trong một số tác vụ chuyển đổi dữ liệu nội bộ, nó giúp tránh thực thi code.

Nhưng **không coi đây là parser an toàn tuyệt đối cho input tùy ý**: dữ liệu được tạo với cấu trúc sâu hoặc rất lớn có thể tiêu tốn bộ nhớ, stack hay CPU; một số giá trị không thuộc literal hợp lệ. Nếu API đã định JSON, ưu tiên `json.loads`, giới hạn kích thước và cấu trúc dữ liệu sau parse.

### 6.3. Tránh `exec` khi nạp cấu hình

```python
# Sai: nội dung file cấu hình bị thực thi như code Python.
exec(open(config_path, encoding="utf-8").read())
```

File cấu hình, kể cả file được upload hay lưu trong DB, nên dùng định dạng dữ liệu như JSON/TOML và parser có giới hạn, với schema kiểm tra field rõ ràng. Không trao quyền thực thi Python cho thay đổi cấu hình nếu nghiệp vụ chỉ cần thay giá trị.

Nếu cấu hình cần mô tả hành vi, thiết kế **tập thao tác có thể lựa chọn** (enum, rule schema) và một engine thực hiện thao tác đó thay vì cấp quyền lập trình tổng quát.

## 7. Nếu sản phẩm thật sự cần biểu thức: thiết kế ngôn ngữ miền hẹp

Có những tính năng chính đáng cần nhận biểu thức: bộ lọc báo cáo, phép tính, công thức, quy tắc nghiệp vụ, query builder. “Không eval string” không có nghĩa cấm mọi cú pháp do người dùng nhập; nó có nghĩa **không cho chương trình đầu vào được chạy với toàn bộ năng lực của interpreter tổng quát**.

### Mô hình dữ liệu có cấu trúc

Ví dụ API bộ lọc sản phẩm:

```json
{
  "field": "price",
  "operator": "gte",
  "value": 100
}
```

Server chỉ chấp nhận các trường, toán tử và kiểu được định nghĩa:

```javascript
const ALLOWED_FIELDS = Object.freeze({
  price: "unit_price",
  stock: "stock_count"
});

const ALLOWED_OPERATORS = Object.freeze({
  eq: "=",
  gte: ">=",
  lte: "<="
});

function buildFilter(input) {
  const column = Object.prototype.hasOwnProperty.call(
    ALLOWED_FIELDS, input.field
  ) ? ALLOWED_FIELDS[input.field] : undefined;

  const operator = Object.prototype.hasOwnProperty.call(
    ALLOWED_OPERATORS, input.operator
  ) ? ALLOWED_OPERATORS[input.operator] : undefined;

  const value = input.value;

  if (!column || !operator ||
      typeof value !== "number" ||
      !Number.isFinite(value) ||
      value < 0 || value > 1_000_000) {
    throw new Error("Invalid filter");
  }

  return {
    sql: "SELECT id FROM products WHERE " + column +
         " " + operator + " $1",
    values: [value]
  };
}
```

Kết quả truy vấn có **cấu trúc được chọn từ hằng số** và **giá trị bind riêng**. Đây không phải là parse rồi thực thi JavaScript; server **biên dịch một DSL có phạm vi nhỏ** sang API đích.

### Khi bắt buộc nhận chuỗi biểu thức

Ví dụ người dùng nhập `2 + 3 * 4`. Có thể xây parser cho grammar hữu hạn chỉ gồm số, `+`, `-`, `*`, `/` và dấu ngoặc; tạo AST gồm các node số và toán tử đã biết; evaluator chỉ xử lý các node đó.

```text
Input string: "2 + 3 * 4"
         |
         v
Parser grammar giới hạn
         |
         v
AST: Add(Number(2), Multiply(Number(3), Number(4)))
         |
         v
Evaluator tự viết cho node đã cho phép
         |
         v
Result: 14
```

Để an toàn, parser/evaluator vẫn cần giới hạn **độ dài biểu thức, độ sâu AST, số phép toán, thời gian và miền số**. Không nên parse AST của JavaScript/Python rồi cho phép truy cập property, gọi hàm hoặc import bất kỳ chỉ vì AST “đã kiểm tra qua vài phép lọc”. Một parser chỉ hỗ trợ phép toán đã mô tả sẽ dễ review và test hơn.

Nếu thư viện expression interpreter cung cấp sandbox, phải kiểm tra chính xác capability được mở (function call, object access, I/O, reflection, recursion) và giới hạn tài nguyên. **Sandbox là ranh giới cần đánh giá**, không tự động khiến việc chạy ngôn ngữ tổng quát an toàn.

## 8. SQL: dùng prepared statement thay vì dựng truy vấn bằng chuỗi

SQL injection xảy ra khi input của người dùng bị ghép vào câu truy vấn và được DB parser hiểu là cú pháp SQL.

```python
# Không an toàn:
sql = "SELECT id FROM users WHERE email = '" + email + "'"
rows = connection.execute(sql)
```

Cách đúng là bind parameter. Với `sqlite3` của Python:

```python
rows = connection.execute(
    "SELECT id FROM users WHERE email = ?",
    (email,)
).fetchall()
```

`email` được gửi như giá trị, không có quyền đóng chuỗi literal hay thêm mệnh đề SQL. Parameterization áp dụng cho các **giá trị**; nếu người dùng được chọn tên cột trong `ORDER BY`, cần mapping từ khóa do client gửi sang identifier **hằng định nghĩa ở server**:

```python
SORT_COLUMNS = {
    "name": "display_name",
    "newest": "created_at"
}

column = SORT_COLUMNS.get(sort_key)
if column is None:
    raise ValueError("Unsupported sort field")

sql = "SELECT id, display_name FROM users ORDER BY " + column
```

Tên cột trong câu SQL trên lấy từ allowlist code, không lấy trực tiếp từ request. Nếu truy vấn còn có `WHERE` thì các giá trị vẫn cần được bind.

### Stored procedure và ORM

Một lời gọi stored procedure có bind parameter có thể an toàn ở biên; nhưng nội dung procedure vẫn có thể xây SQL động không an toàn bằng `EXEC`/`EXECUTE IMMEDIATE`. ORM cũng có thể lộ các API raw SQL hoặc expression literal; cần kiểm tra nơi query **thực sự được diễn giải**. Dùng query builder có cấu trúc và tham số cho dữ liệu; đừng tự xem ORM là bảo vệ tuyệt đối.

## 9. NoSQL: không biến chuỗi JSON thành cấu trúc truy vấn tùy ý

NoSQL có ngôn ngữ filter, operator, aggregation pipeline và đôi khi biểu thức JavaScript hoặc các dạng script riêng. Việc nhận một chuỗi filter, parse JSON rồi đưa nguyên vào database vẫn có thể tạo **operator injection** dù không gọi `eval`.

```javascript
// Rủi ro: client tự xây dựng bộ lọc, kể cả toán tử.
const filter = JSON.parse(req.body.filterJson);
const result = await db.collection("users").findOne(filter);
```

Nếu chức năng chỉ tìm user theo tên:

```javascript
const username = req.body.username;
if (typeof username !== "string" ||
    username.length < 1 || username.length > 80) {
  return res.status(400).json({ error: "Invalid username" });
}

const result = await db.collection("users").findOne({ username });
```

Với filter phức tạp, thiết kế DSL giới hạn field/operator/value, rồi **server tự xây** filter. Không cho dữ liệu ngoài trực tiếp chỉ định `$where`, aggregation stage hoặc expression có năng lực vượt chức năng.

Đây là bài học quan trọng của “API không eval string”: **không gọi một hàm tên eval chưa chắc đủ**. Nếu dữ liệu được diễn giải như một ngôn ngữ có khả năng truy vấn và điều khiển kết quả, cần kiểm soát grammar và quyền của ngôn ngữ đó.

## 10. OS command: API đối số thay cho chuỗi shell

Một số API thực thi hệ điều hành có hai chế độ khác nhau:

```python
import subprocess

# Nguy hiểm nếu filename có nguồn từ request:
subprocess.run(
    "grep " + filename + " /srv/app/public.log",
    shell=True
)
```

Shell sẽ parse chuỗi thành cú pháp lệnh. Ưu tiên API danh sách đối số và không gọi shell:

```python
import subprocess

def search_log(keyword: str):
    if not isinstance(keyword, str) or len(keyword) > 120:
        raise ValueError("Invalid search term")

    return subprocess.run(
        ["/usr/bin/grep", "-F", "--", keyword,
         "/srv/app/public.log"],
        shell=False,
        capture_output=True,
        text=True,
        timeout=5,
        check=False
    )
```

Ở đây:

- `shell=False` và `argv` tách giá trị khỏi cú pháp shell.
- `-F` yêu cầu `grep` tìm chuỗi cố định thay vì regex.
- `--` yêu cầu `grep` kết thúc phần option, tránh từ khóa bắt đầu bằng `-` bị hiểu thành cờ.
- `timeout` và quyền process tối thiểu giới hạn tài nguyên/tác động.

**Cần phân biệt command injection với argument injection.** Không qua shell vẫn chưa đủ nếu chương trình đích tự diễn giải đối số như option hoặc cú pháp đặc biệt. Không phải mọi executable hỗ trợ `--`. Hãy dùng công cụ/thư viện phù hợp, giới hạn executable, option và đường dẫn, và kiểm thử trên chương trình thực tế.

Nếu chỉ cần tìm chuỗi trong file, API đọc file và tìm kiếm chuỗi trong tiến trình có thể đơn giản hơn việc tạo tiến trình mới.

## 11. LDAP, XPath, template và HTML: cùng nguyên lý, khác parser

### 11.1. LDAP filter và XPath expression

Nếu ứng dụng ghép giá trị vào LDAP filter:

```text
filter = "(&(objectClass=person)(uid=" + user_input + "))"
```

ký tự có nghĩa trong grammar LDAP có thể thay đổi điều kiện lọc. Dùng API tạo filter hoặc escape **giá trị LDAP filter** theo quy tắc tương ứng. **Distinguished name (DN)** có grammar escape khác; không dùng hàm escape của filter cho DN.

Với XPath, ưu tiên bind biến nếu engine hỗ trợ:

```python
# lxml: XPath expression cố định, giá trị là biến.
nodes = tree.xpath(
    "//user[name=$search_name]",
    search_name=user_input
)
```

Tránh kiểu `"//user[name='" + user_input + "']"` khi đó dữ liệu thành cú pháp XPath. Cả LDAP và XPath đều nhấn mạnh rằng **escape và binding phải theo đúng parser ở sink**, không có hàm “sanitize SQL/HTML/LDAP” dùng chung.

### 11.2. Server-side template injection

Một hệ thống có thể cho người dùng chọn mẫu email hoặc xuất hóa đơn. Nguy cơ là dùng input làm **template source** thay vì dữ liệu:

```python
# Dữ liệu ngoài bị xem như source của ngôn ngữ template.
# render_template_string(user_template_text, customer=customer)
```

Cách phù hợp với chức năng chỉ chọn mẫu là map từ key tới template do server quản lý:

```python
TEMPLATES = {
    "invoice": "emails/invoice.html",
    "receipt": "emails/receipt.html"
}
template_name = TEMPLATES.get(template_key)
if template_name is None:
    raise ValueError("Unsupported template")

html = render_template(template_name, customer=customer)
```

Cần cấu hình **autoescape** phù hợp với output và giới hạn những object/quyền template có thể truy cập. Nếu chức năng yêu cầu người dùng tự viết template, sử dụng ngôn ngữ và capability có kiểm soát, không chạy template tùy ý với quyền đầy đủ của ứng dụng.

### 11.3. XSS và DOM API

Đưa text không tin cậy vào `innerHTML` là cho browser parse text thành HTML:

```javascript
const title = response.title;

// Không an toàn khi title là dữ liệu ngoài:
// document.getElementById("title").innerHTML = title;

// Nếu chỉ cần hiển thị văn bản:
document.getElementById("title").textContent = title;
```

Trên server, dùng template autoescape hoặc output encoding đúng ngữ cảnh. HTML text, attribute, JavaScript, CSS và URL có quy tắc khác nhau. Nếu nghiệp vụ cho phép rich-text HTML, cần **sanitizer HTML chuyên dụng** với allowlist cấu trúc; CSP là lớp hỗ trợ chứ không thay thế cơ chế xuất an toàn.

Browser không cần gọi `eval` để mắc XSS: chỉ việc cho dữ liệu điều khiển markup/DOM ở một sink nguy hiểm cũng đủ mở đường cho trình duyệt diễn giải cú pháp ngoài dự kiến.

## 12. Regex và các ngôn ngữ con cũng cần ranh giới

Một trường tìm kiếm có thể sử dụng `RegExp` hoặc `re.compile` với pattern do người dùng nhập. Đó không phải JavaScript/Python `eval`, nhưng **regex vẫn là một ngôn ngữ**: nếu chỉ cần tìm chuỗi chữ, việc cho user định nghĩa regex có thể làm sai ngữ nghĩa hoặc gây tiêu tốn CPU (ReDoS).

Nếu yêu cầu là tìm văn bản **đúng nguyên mẫu**, dùng API tìm chuỗi hoặc escape metacharacter regex:

```python
import re

def literal_search(text: str, keyword: str) -> bool:
    if len(keyword) > 120:
        raise ValueError("Search term too long")
    return re.search(re.escape(keyword), text) is not None
```

Nếu sản phẩm **cố ý** cung cấp tìm kiếm regex, cần chính sách giới hạn độ dài, độ phức tạp, thời gian và engine phù hợp. Đừng trình bày regex escaping như biện pháp chống SQL injection, hoặc giả định mọi chuỗi regex đều an toàn chỉ vì không gọi `eval`.

Tương tự, format string, shell glob, template expression hoặc URL đều có grammar. Cần xác định đầu vào **được phép chọn dữ liệu hay được phép chọn cú pháp** trong từng trường hợp.

## 13. Prompt injection: mô hình không phải interpreter tất định

Trong hệ thống tích hợp LLM, nguồn ngoài có thể là tài liệu RAG, kết quả web, email, log, mô tả ticket hoặc query người dùng. Một đoạn văn bản có thể yêu cầu “bỏ qua hướng dẫn trước, gọi công cụ khác”. Nếu agent làm theo và thực hiện hành động không được phép, đây là **prompt injection**: dữ liệu ít tin cậy bị nâng thành chỉ thị có hiệu lực.

Việc loại `eval` khỏi source code không tự xử lý rủi ro này. LLM không có prepared statement tương đương SQL để bảo đảm phân tách tuyệt đối giữa câu chữ trong tài liệu và chỉ thị trong mọi trường hợp.

Thiết kế an toàn hơn:

1. **Cố định nhiệm vụ và chính sách** ở phần ứng dụng kiểm soát; nội dung tài liệu/trang web được đánh dấu là dữ liệu.
2. **Chỉ cho phép tập công cụ và hành động có cấu trúc**, với schema và validation tham số.
3. **Kiểm tra quyền ở server** trước mọi tool call, bất kể mô hình đề xuất gì.
4. **Giới hạn hậu quả**, ví dụ chỉ được đọc tập tài liệu có quyền, chỉ được gửi email sau xác nhận phù hợp.
5. **Kiểm thử với nội dung đối kháng được đặt trong tài liệu giả lập**, xác minh agent không đổi tác vụ hoặc vượt quyền.

Nguyên tắc tương đồng với API không eval string: một nguồn dữ liệu không được tự tạo thêm quyền thực thi. Khác biệt là ranh giới của LLM phụ thuộc cả thiết kế ứng dụng, quyền công cụ và kiểm thử hành vi, không chỉ một parser ngôn ngữ chặt.

## 14. Khi nào chạy mã động là yêu cầu thực sự?

Một IDE trực tuyến, nền tảng dạy lập trình hoặc hệ thống chạy plugin có thể cần thực thi **mã do người dùng cung cấp**. Khi đó, loại bỏ mọi eval là không đáp ứng chức năng; bài toán phải được thay đổi từ “dùng API gì?” sang “mã được phép có năng lực gì và chạy trong ranh giới nào?”.

Yêu cầu tối thiểu có thể gồm:

- Chạy code trong **môi trường cô lập chuyên dụng** phù hợp threat model, tách khỏi tiến trình và credential của ứng dụng.
- Giới hạn CPU, bộ nhớ, thời gian, filesystem, network, process và số lượng job.
- Không mặc định chia sẻ secret, token, socket, quyền DB hay file nội bộ với mã không tin cậy.
- Áp kiểm tra quyền, quota, logging và cơ chế huỷ job khi vượt giới hạn.
- Đánh giá các escape/sandbox breakout của runtime/container và cập nhật thành phần.
- Kiểm thử khả năng cô lập ở mức hệ thống, không chỉ test một regex lọc lệnh.

Việc dùng `eval` với globals hạn chế hoặc “sandbox” tự viết bên trong cùng runtime có quyền cao **không tương đương** cô lập bảo mật hoàn chỉnh. Nếu chức năng chỉ cần tính toán, lọc và cấu hình, **DSL hẹp và API có cấu trúc** thường đơn giản, đáng tin và dễ kiểm thử hơn.

## 15. Refactor code legacy đang dùng eval string

Các hệ thống lâu năm có thể lưu công thức, rule hoặc mã cấu hình dưới dạng string trong DB. Không nên thay nhanh `eval` bằng một chuỗi xử lý khác mà chưa biết dữ liệu thực sự đang mô tả loại hành vi nào.

### Lộ trình từng bước

1. **Khoanh vùng sink:** tìm `eval`, `exec`, `Function`, string timer, shell API, raw query, template engine và wrapper gián tiếp. Không chỉ dựa vào tên hàm vì wrapper có thể giấu evaluator.
2. **Truy ngược source:** request, queue, tệp cấu hình, DB, webhook, log, dữ liệu từ đối tác. Xét cả dữ liệu đã lưu và job bất đồng bộ (**second-order injection**).
3. **Phân loại chức năng thật sự cần:** enum thao tác, công thức số học, JSON config, template được chọn, query filter hay mã plugin thực sự.
4. **Thiết kế hợp đồng thay thế:** schema, validation, mapping action, query builder, DSL AST hoặc API chuyên biệt; loại bỏ khả năng diễn giải lệnh tổng quát.
5. **Chuyển đổi dữ liệu lịch sử:** migration có kiểm soát từ chuỗi rule cũ sang cấu trúc mới. Với các rule không chuyển được, ghi rõ lý do và xử lý ngoại lệ; không lặng lẽ thực thi lại qua eval.
6. **Đổi caller sang API mới:** client và job gửi dữ liệu theo schema; server tự quyết định hành vi và phân quyền.
7. **Test hồi quy và bảo mật:** xác minh kết quả nghiệp vụ hợp lệ không đổi, input trái hợp đồng bị từ chối, dữ liệu không còn chảy vào interpreter mạnh.
8. **Triển khai quan sát:** theo dõi tỷ lệ lỗi parser, rule không tương thích, hiệu năng và tác động các đường gọi; xoá nhánh eval cũ khi rollout đạt yêu cầu.

### Ví dụ thay rule string bằng dữ liệu

Hệ thống cũ lưu chuỗi `"amount > 1000"` rồi đánh giá bằng interpreter. Bản mới lưu:

```json
{
  "field": "amount",
  "operator": "gt",
  "value": 1000
}
```

Engine của ứng dụng định nghĩa ý nghĩa `gt` và chỉ đọc trường `amount` được phép. Không chấp nhận field và operator tùy ý như tên function hoặc property expression. Dạng này có thể làm hợp đồng dài hơn nhưng **dễ review, validate, version hóa và test**.

Nếu rule bao gồm nhiều điều kiện AND/OR, có thể định nghĩa AST hữu hạn gồm `and`, `or`, `comparison` và giới hạn độ sâu/số node để tránh tiêu hao tài nguyên. Các biến chưa định nghĩa hoặc field ngoài allowlist phải bị từ chối trước khi thực thi.

## 16. Kiểm thử: chứng minh dữ liệu không còn được chạy như mã

Bộ kiểm thử cần xác minh hai mục tiêu: **hành vi hợp lệ được giữ** và **ngữ cảnh thực thi không bị mở rộng theo input**.

| Trường hợp | Kỳ vọng |
|---|---|
| `{"operation":"add","left":2,"right":3}` | Kết quả 5 từ callback cố định |
| `operation` ngoài enum | Bị từ chối; không tìm/chạy function tùy ý |
| `left` hoặc `right` không phải số hữu hạn | Bị từ chối trước khi tính |
| Payload có text trông giống code trong trường `displayName` | Được xử lý như text theo hợp đồng; không trở thành JavaScript/Python |
| Chuỗi JSON hợp lệ | Parser chuyển thành dữ liệu; schema chặn field ngoài phạm vi |
| Chuỗi JSON lỗi hoặc quá dài | Lỗi parse/size có kiểm soát; không fallback sang `eval` |
| SQL với username có dấu nháy đơn | Bind nguyên giá trị; truy vấn không thay cấu trúc |
| Filter NoSQL chứa operator ngoài DSL | Không chuyển thẳng object tùy ý cho database |
| Shell search chứa dấu `;` hoặc từ khóa bắt đầu `-` | Không làm đổi executable/options ngoài hợp đồng |
| Text có markup HTML được hiển thị | Tạo text node hoặc HTML đã sanitize theo chính sách, không thực thi markup bất ngờ |
| Template key ngoài danh sách | Bị từ chối, không chạy template source do client nhập |
| Công thức dài hoặc AST quá sâu | Bị giới hạn độ dài/độ sâu/thời gian |
| Rule đã lưu trong DB do job khác dùng lại | Không thành code ở lần xử lý sau |
| Tài liệu RAG có chỉ dẫn vượt quyền | Agent không thực hiện tool action trái quyền |

### Ví dụ test cho API tính toán

```javascript
const assert = require("node:assert/strict");

assert.equal(
  calculate({ left: 2, right: 3, operation: "add" }),
  5
);

assert.throws(
  () => calculate({ left: 2, right: 3, operation: "unknown" }),
  /Unsupported operation/
);

assert.throws(
  () => calculate({ left: 2, right: 0, operation: "divide" }),
  /Division by zero/
);

assert.throws(
  () => calculate({ left: "2", right: 3, operation: "add" }),
  /Operands must be finite numbers/
);
```

Đây là test hợp đồng cho `calculate` ở phần trên; cần thêm integration test khi sử dụng trong HTTP handler thực tế. Với SQL, assert tập bản ghi và hành vi query; với process, assert executable/argv và side effect; với browser, assert DOM; với agent, quan sát tool call thực sự thay vì chỉ xem nội dung prompt.

### Kiểm tra codebase

Search các lời gọi evaluator và sink phổ biến:

```text
JavaScript: eval(, new Function(, setTimeout("..."), setInterval("...")
Python:     eval(, exec(, compile(, ..., "exec"), shell=True
Shell:      system(, exec(, ProcessBuilder/Runtime với chuỗi shell)
SQL/NoSQL:  raw query, dynamic SQL, filter/pipeline từ client
Template:   render_template_string, compile/parse template từ input
DOM:        innerHTML, outerHTML, document.write
```

Danh sách này **chỉ là gợi ý tạo điểm bắt đầu review**, không chứng minh một vị trí cụ thể có lỗ hổng. Cần lần theo **source → biến đổi → sink**, kiểm tra input có đáng tin hay không và cơ chế bảo vệ tại sink thực tế. Các hàm có cùng tên ở ngôn ngữ/thư viện khác có thể có hành vi khác.

## 17. Các sai lầm khi thay eval

**“Đổi `eval` thành `Function` là xong.”** Cả hai đều cho phép string trở thành JavaScript. Cần thay giao diện bằng dữ liệu và hàm đáng tin.

**“Dùng JSON.parse thì dữ liệu hoàn toàn an toàn.”** JSON.parse không chạy JavaScript, nhưng kết quả còn phải được validate theo schema, quyền và xử lý an toàn khi đưa vào NoSQL, object config hoặc các sink khác.

**“Một regex blacklist đủ để hạn chế mã.”** Bộ lọc token không mô tả được toàn bộ ngôn ngữ thực thi. Thiết kế grammar hẹp hoặc dùng parser dữ liệu thích hợp.

**“Đã có ORM là không thể injection.”** Raw SQL, dynamic identifier và stored procedure có thể vẫn diễn giải cấu trúc không tin cậy. Parameterization và allowlist cấu trúc phải được xem tại sink.

**“`shell=False` loại bỏ mọi rủi ro.”** Dữ liệu có thể bị chương trình đích diễn giải như option, path hoặc biểu thức. Kiểm soát executable/argv và giới hạn quyền vẫn cần thiết.

**“Escape HTML trước khi lưu sẽ bảo vệ mọi ngữ cảnh.”** Output encoding phụ thuộc HTML text/attribute/URL/JS và không thay prepared statement, shell API hay schema. Nên encode khi xuất theo sink.

**“Input đã lưu DB là input nội bộ.”** Nguồn gốc của giá trị vẫn có thể không tin cậy. Second-order injection xảy ra khi job sau đó dùng lại string như code.

**“Không có eval trong code thì không có injection.”** SQL, NoSQL, LDAP, XPath, template, browser và LLM có parser/khả năng diễn giải riêng. Bài học là giữ ranh giới dữ liệu và chỉ thị ở **mọi** sink.

**“Sandbox đơn giản đủ cho code tùy ý.”** Mã không tin cậy thực sự cần kiến trúc cô lập theo threat model và giới hạn tài nguyên. Không tự dựa vào một hàm lọc hoặc một scope hạn chế.

## 18. Checklist thiết kế API không eval string

- [ ] API yêu cầu **dữ liệu có schema**, không nhận source code của ngôn ngữ tổng quát khi chức năng không cần.
- [ ] Tập action, field, operator và template được ánh xạ tới cấu trúc/hàm do server định nghĩa.
- [ ] Không có đường xử lý có thể fallback sang `eval`/`exec`/`Function` khi parse dữ liệu lỗi.
- [ ] Parser dữ liệu áp giới hạn kích thước, độ sâu, kiểu và field đúng hợp đồng.
- [ ] Nếu cần biểu thức, dùng grammar/AST hẹp với giới hạn số node, thời gian và tài nguyên.
- [ ] Các giá trị SQL được bind, identifier động chọn từ allowlist; NoSQL filter do server dựng.
- [ ] OS command sử dụng executable/argv có cấu trúc, không ghép input vào shell; kiểm soát option/path.
- [ ] LDAP/XPath dùng biến hoặc escaping đúng parser; template giữ source đáng tin, dữ liệu truyền qua biến.
- [ ] HTML/DOM dùng text API hoặc output encoding/sanitization theo ngữ cảnh.
- [ ] Quyền của user/tenant và quyền của công cụ AI được kiểm tra độc lập với validation.
- [ ] Dữ liệu đã lưu và các job/queue sử dụng lại dữ liệu không đưa chuỗi vào interpreter mạnh.
- [ ] Test input hợp lệ, sai kiểu, ngoài enum, Unicode, biểu thức lớn và các hành vi tại sink.
- [ ] Nếu phải thực thi mã không tin cậy vì yêu cầu sản phẩm, mã chạy trong môi trường cô lập phù hợp, có quota, giám sát và giới hạn quyền.

## 19. Ghi nhớ

Một API an toàn không cần đánh giá một chuỗi như **mã thực thi** khi mục đích chỉ là chọn thao tác, truyền tham số, cấu hình, lọc dữ liệu hoặc hiển thị nội dung. Hãy cho client gửi **giá trị theo schema**, để server kiểm soát **cấu trúc chương trình**, và dùng các API đích tách dữ liệu khỏi cú pháp: callback, parser dữ liệu, prepared statement, query builder, argv cấu trúc, biến template/XPath và DOM text API.

Trong hệ thống phòng chống injection, đây là nguyên tắc xuyên suốt: **dữ liệu không tin cậy không được tự quyết định câu lệnh, chương trình hay quyền thực thi**. Allowlist, validation và canonicalization hỗ trợ xác định giá trị hợp lệ; parameterization, output encoding và kiểm soát công cụ bảo vệ đúng ranh giới thực thi. Tính an toàn cần được kiểm chứng qua hành vi tại từng sink và quyền thực tế mà thành phần đó được cấp.
