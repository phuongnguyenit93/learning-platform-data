# Script engine input: ngăn dữ liệu không tin cậy trở thành mã được thực thi

## Mục tiêu học tập

Sau bài học này, người học có thể:

1. Giải thích **script engine** là gì và phân biệt rõ **script source**, **giá trị được truyền vào script** và **quyền của runtime**.
2. Nhận diện **code injection** khi dữ liệu từ HTTP, mobile app, file, database, message queue hoặc cấu hình bị đưa vào `eval`, `exec`, `GroovyShell.evaluate`, `ScriptEngine.eval` hay engine biểu thức tương tự.
3. Phân biệt **giá trị được bind** với **mã được nối chuỗi**, hiểu vì sao escape, kiểm tra kiểu và hạn chế ký tự không thay thế ranh giới code/data.
4. Chọn giải pháp an toàn hơn: **thư viện trực tiếp, API thao tác nghiệp vụ, enum, rule configuration có schema, DSL giới hạn hoặc AST được kiểm soát**.
5. Viết ví dụ Java JSR-223 và Python/JavaScript giữ **source code cố định**, chỉ đưa dữ liệu qua API thích hợp; hiểu giới hạn của JavaScript engine và thư viện khác nhau.
6. Đánh giá các vấn đề **host objects, reflection/class loading, filesystem, network, runtime context, dependency/plugin, tenant isolation, secret exposure** và giới hạn của sandbox in-process.
7. Thiết kế kiểm thử gồm nguồn dữ liệu bất thường, source integrity, phân quyền, timeout, worker isolation và ngăn **second-order code injection**.

## 1. Script engine input là gì?

**Script engine** là một thành phần có khả năng phân tích và thực thi một ngôn ngữ lập trình hoặc biểu thức ở thời điểm chạy. Ví dụ thường gặp là:

- JavaScript runtime có `eval()`, `Function(...)` hoặc API thực thi script của nền tảng.
- Python có `eval()` và `exec()`.
- JVM có các engine tương thích JSR-223 (`javax.script.ScriptEngine`) hoặc thư viện nhúng như Groovy.
- Công cụ workflow, rule engine hoặc template engine có thể diễn giải một ngôn ngữ biểu thức; mức độ quyền phụ thuộc engine và cấu hình.

Một ứng dụng có thể dùng script engine cho tính toán tùy biến, quy tắc giảm giá, bộ lọc báo cáo, điều kiện workflow, biến đổi nội dung hoặc công cụ quản trị. Việc có script engine **không đồng nghĩa có lỗ hổng**. Rủi ro xuất hiện khi **dữ liệu không được phép điều khiển chương trình** lại trở thành **script source** mà engine chạy.

Ba khái niệm phải được tách:

| Khái niệm | Ví dụ | Câu hỏi bảo mật |
| --- | --- | --- |
| **Script source** | `"baseScore + adjustment"` | Ai quyết định đoạn mã? Có được phê duyệt và bảo vệ khỏi sửa trái phép không? |
| **Script input/data** | `baseScore=20`, `adjustment=5` | Giá trị được truyền riêng hay bị nối vào source code? |
| **Execution authority** | File system, network, database, host APIs | Engine được phép làm những gì nếu script chứa mã không mong đợi? |

Một luồng an toàn giữ **mã tin cậy** và **giá trị không tin cậy** ở hai vai trò khác nhau. Một luồng rủi ro biến giá trị thành lệnh hoặc biểu thức có quyền thay đổi hành vi.

## 2. Code injection khác với input không hợp lệ và khác với chủ động chạy script

**Code injection** trong phạm vi bài này là tình huống dữ liệu đến từ một **ranh giới tin cậy thấp hơn** được diễn giải như mã có khả năng thực thi ở nơi ứng dụng chỉ định xử lý dữ liệu. Ví dụ API chỉ muốn nhận một con số để cộng, nhưng backend lại nối input đó vào đoạn Python/JavaScript rồi gọi `eval`.

Cần phân biệt:

1. **Dữ liệu không hợp lệ:** người dùng gửi một chuỗi thay vì số. Validation có thể từ chối mà không cần đánh giá như chương trình.
2. **Code injection:** một string vốn phải là giá trị lại được nối vào mã nguồn, khiến engine diễn giải nó như toán tử, lệnh gọi hoặc câu lệnh khác.
3. **Sản phẩm cho phép chạy code do người dùng viết:** nếu một sandbox coding playground chủ động nhận source và chạy nó, hành động đó không nhất thiết là “injection” theo định nghĩa đầu vào; nhưng nó vẫn là **untrusted-code execution** với yêu cầu cô lập và quản trị rủi ro rất cao.
4. **Script/template injection:** nếu input trở thành source của một template hoặc expression engine, lỗi có thể mang tên *server-side template injection (SSTI)*, *expression language injection* hay *code injection* tùy sink và khả năng engine. Phương án phòng vệ phải dựa vào engine thực tế.

**Điểm phân biệt thực dụng:** “người dùng được phép gửi *data* hay được phép gửi *code*?” Nếu hợp đồng chỉ cho data mà code lại thực thi nó, đó là đường injection cần chặn. Nếu hợp đồng thật sự cho user-authored code, không thể sửa bằng một lệnh escape thông thường; phải thiết kế cơ chế chạy mã không tin cậy được cách ly.

## 3. Dữ liệu đi qua những ranh giới nào trước khi chạy?

```mermaid
flowchart TD
    A["HTTP / mobile / webhook / queue / database"] --> B["Parse + validation + authentication"]
    B --> C["Ứng dụng chọn nghiệp vụ hoặc rule"]
    C --> D{"Script source đến từ đâu?"}
    D -- "Hằng / artifact được phê duyệt" --> E["Code tin cậy"]
    D -- "Ghép chuỗi hoặc field của client" --> F["Code bị ảnh hưởng bởi input"]
    E --> G["Bind giá trị bằng API riêng"]
    G --> H["Script engine"]
    F --> H
    H --> I["Host API / file / network / database / output"]
```

Các nguồn đầu vào cần rà soát:

- Text nhập từ HTTP body, query/path parameter, cookie, header hoặc mobile app.
- Cấu hình “formula”, “condition”, “script”, “template” do tenant admin hoặc người vận hành nhập.
- Nội dung CSV, Excel, JSON, YAML, webhook, queue hoặc file import.
- Biểu thức đã lưu trong database rồi được job nền lấy ra.
- Giá trị do AI, công cụ tự động hoặc hệ thống tích hợp sinh ra; output dạng text **không tự được cấp quyền chạy code**.
- Các object API được truyền cho script, dù bản thân source code được cố định.

Nếu script engine chạy trong tiến trình ứng dụng với quyền truy cập database/network/file, đường injection có thể ảnh hưởng những tài nguyên đó. Tác động thực tế phụ thuộc runtime, cấu hình host access và quyền hệ điều hành — không thể kết luận “toàn quyền máy chủ” từ việc thấy `eval()` mà chưa biết ngữ cảnh.

## 4. Anti-pattern: nối input vào script source

Ví dụ một API cho nhập “phần điều chỉnh điểm” và tính điểm cuối bằng JavaScript:

```javascript
// KHÔNG AN TOÀN: requestBody.adjustment là text từ client.
const source =
  "const finalScore = baseScore + (" +
  requestBody.adjustment +
  "); finalScore;";

const result = eval(source);
```

API thực chất chỉ cần **một số nguyên giới hạn**, nhưng chương trình đã đặt input bên trong cú pháp JavaScript. Một chuỗi không hợp lệ có thể thay đổi cú pháp, làm script lỗi hoặc gây hành vi ngoài ý định nếu engine hiểu nó như mã.

Lỗi tương tự với Python:

```python
# KHÔNG AN TOÀN: tạo source Python từ một chuỗi trong request.
adjustment_text = request_json["adjustment"]
program = "result = base_score + (" + adjustment_text + ")"
exec(program)
```

Và với Java/Groovy:

```java
// KHÔNG AN TOÀN nếu expression là dữ liệu do client kiểm soát.
String script = "baseScore + (" + request.getParameter("adjustment") + ")";
Object result = groovyShell.evaluate(script);
```

**Vấn đề nằm ở sự thay đổi vai trò:** input ban đầu là một giá trị nghiệp vụ, nhưng giờ trở thành **phần của chương trình**. Đổi `eval` thành “compile rồi chạy” không sửa được lỗi khi source vẫn chứa input không tin cậy.

### Tại sao escape quote không đủ?

Đối với một ngôn ngữ lập trình, cú pháp gồm nhiều thành phần: dấu nháy, toán tử, dấu ngoặc, từ khóa, phép truy cập thuộc tính, hàm, import và lệnh gọi. Một hàm tự viết để thay `'` bằng ký tự escape có thể không bao quát string literal, template literal, Unicode, parser mode hoặc cách engine nội suy mã.

Cơ chế đúng là **không tạo script source từ data**. Nếu chỉ cần số, parse thành số và tính bằng code thông thường. Nếu cần script đã được hệ thống viết sẵn, giữ script source cố định rồi truyền dữ liệu như **bound values**.

## 5. Phòng vệ ưu tiên số một: không dùng script engine nếu không cần

Trước khi tìm cách sandbox engine, hãy xác định ứng dụng thực sự cần script hay chỉ cần **một phép tính hoặc lựa chọn nghiệp vụ**.

Ví dụ tính điểm với số nguyên trong JavaScript:

```javascript
function calculateFinalScore(baseScore, rawAdjustment) {
  if (!Number.isInteger(baseScore) || baseScore < 0 || baseScore > 100) {
    throw new TypeError("baseScore không hợp lệ");
  }
  if (!Number.isInteger(rawAdjustment)
      || rawAdjustment < -20 || rawAdjustment > 20) {
    throw new TypeError("adjustment không hợp lệ");
  }

  const result = baseScore + rawAdjustment;
  return Math.max(0, Math.min(100, result));
}
```

Code này không chạy bất kỳ đoạn script do client tạo. Nó nhận **dữ liệu**, kiểm tra kiểu và khoảng giá trị rồi áp nghiệp vụ tường minh.

Một số ví dụ thay thế script engine:

| Nhu cầu | Thường không cần script engine | Lợi ích |
| --- | --- | --- |
| Tính giá có thuế | Hàm domain, decimal/rational arithmetic | Rõ kiểu số và làm tròn |
| Chọn trạng thái đơn | Enum và state machine | Chặn chuyển trạng thái trái phép |
| So sánh field | Structured filter với operator allowlist | Không nhận code tự do |
| Tính chiết khấu | Rule type `fixed` hoặc `percentage` | Dễ validate và test |
| Tạo thông báo | Template cố định, dữ liệu chỉ là text | Tránh SSTI và output injection |
| Chạy workflow | Các action ID được đăng ký sẵn | Phân quyền hành động rõ |
| Chọn report | Report ID → query đã phê duyệt | Tránh biến input thành SQL/script |

Càng ít ngôn ngữ động phải diễn giải, số đường data-to-code cần bảo vệ càng ít.

## 6. Rule dạng dữ liệu có schema: giải pháp thay thế script tuỳ ý

Giả sử sản phẩm cần cho người quản lý cấu hình một quy tắc chiết khấu. Thay vì lưu:

```json
{
  "script": "grossCents * 0.9"
}
```

hãy dùng dữ liệu có cấu trúc:

```json
{
  "kind": "percentage",
  "basisPoints": 1000,
  "maxDiscountCents": 50000
}
```

Trong mô hình này, `kind` chỉ được chọn từ tập hành vi hợp lệ. `basisPoints` là số nguyên biểu diễn phần mười nghìn; 1000 tương đương 10%. Code domain tự tính giá thay vì chạy script text.

Ví dụ Python minh họa:

```python
def calculate_discount(gross_cents: int, rule: dict) -> int:
    if type(gross_cents) is not int or not (0 <= gross_cents <= 10**9):
        raise ValueError("gross_cents không hợp lệ")
    if type(rule) is not dict:
        raise ValueError("rule sai kiểu")
    if set(rule) != {"kind", "basisPoints", "maxDiscountCents"}:
        raise ValueError("rule sai schema")
    if rule["kind"] != "percentage":
        raise ValueError("kind không hỗ trợ")

    bp = rule["basisPoints"]
    cap = rule["maxDiscountCents"]
    if type(bp) is not int or not (0 <= bp <= 10_000):
        raise ValueError("basisPoints không hợp lệ")
    if type(cap) is not int or not (0 <= cap <= 100_000):
        raise ValueError("maxDiscountCents không hợp lệ")

    discount = (gross_cents * bp) // 10_000
    return min(discount, cap, gross_cents)
```

Điểm quan trọng:

- `rule` được parse như dữ liệu JSON, **không chuyển qua `eval` hoặc `exec`**.
- `kind` nằm trong allowlist; một trường hợp chưa định nghĩa bị từ chối.
- Mọi trường và kiểu được kiểm tra, bao gồm việc từ chối boolean khi cần integer trong Python (vì `bool` kế thừa `int`).
- Không có khả năng gọi API tùy ý, đọc file hoặc tạo network request trong “công thức”.
- Các quy tắc làm tròn và mức trần thuộc nghiệp vụ. Người dùng có thể được phép tạo rule nhưng **quyền áp dụng rule** vẫn phải kiểm tra riêng.

Đối với quy tắc phức tạp hơn, có thể thiết kế DSL (*domain-specific language*) với grammar giới hạn; nhưng không nên gọi một ngôn ngữ lập trình đầy đủ là “DSL an toàn” chỉ vì giao diện đặt tên như vậy.

## 7. DSL và AST allowlist: linh hoạt có kiểm soát

Khi một API thật sự cần expression linh hoạt, có thể thiết kế ngôn ngữ chỉ gồm **toán tử và toán hạng được phép**, không hỗ trợ gọi hàm tùy ý, thuộc tính, import, loop, mutation hoặc host objects.

Ví dụ một DSL dữ liệu:

```json
{
  "op": "all",
  "conditions": [
    { "field": "status", "op": "eq", "value": "paid" },
    { "field": "totalCents", "op": "gte", "value": 10000 }
  ]
}
```

Ứng dụng parse JSON thành cấu trúc cố định, áp schema validation, giới hạn số điều kiện/độ sâu và dùng table-driven evaluator. Trong trường hợp tạo SQL/HQL từ DSL, **field và operator được chọn từ allowlist của server**, còn `value` phải được bind trong truy vấn DB; không lấy JSON rồi ghép thành raw SQL.

Một AST evaluator an toàn cần đáp ứng:

1. **Grammar nhỏ:** node/operator nào không khai báo thì từ chối.
2. **Không có đường tới khả năng thực thi chung:** không cho tên lớp, reflection, import, call động, property traversal tùy ý hoặc “function name” do người dùng gửi.
3. **Kiểm tra kiểu và ràng buộc:** độ dài, phạm vi số, kiểu trả về và giới hạn nested expression.
4. **Giới hạn tài nguyên:** input bytes, số node AST, độ sâu, chi phí phép toán, số bản ghi được quét và timeout.
5. **Kiểm tra quyền:** người dùng có quyền đọc dữ liệu hoặc gọi chức năng đang được rule tham chiếu hay không.
6. **Không làm mất ranh giới khi sinh code ở bước sau:** nếu DSL được chuyển thành SQL, XPath, JavaScript hoặc template source, sink đó phải có cách bind/compose riêng.

### Không coi Python ast.literal_eval là bộ thực thi rule

`ast.literal_eval` được thiết kế để phân tích một tập **literal Python**, không chạy biểu thức lập trình tổng quát. Nó không đánh giá `a + b` hoặc lời gọi hàm và không giải quyết bài toán “chạy script an toàn”. Với input lớn hoặc cấu trúc lồng rất sâu, các công cụ parser/literal evaluator vẫn có thể tiêu thụ nhiều tài nguyên; cần giới hạn đầu vào và dùng parser phù hợp.

Tương tự, `json.loads` chỉ chuyển JSON thành dữ liệu, không thay validation, authorization hoặc tính đúng đắn của rule. **Parse an toàn khác với policy an toàn.**

## 8. Khi script source tin cậy: truyền input bằng binding, không nội suy

Một số hệ thống cần chạy **script cố định do nhóm phát triển hoặc operator đã được ủy quyền phê duyệt**, nhưng input của script vẫn đến từ request. Lúc này có thể truyền input qua binding API của engine.

Ví dụ Java JSR-223 ở mức minh họa:

```java
import javax.script.Bindings;
import javax.script.ScriptEngine;
import javax.script.ScriptEngineManager;
import javax.script.ScriptException;

public final class TrustedScoreRule {
    private final ScriptEngine engine;

    public TrustedScoreRule() {
        // Tên engine phụ thuộc provider được cài/triển khai.
        engine = new ScriptEngineManager().getEngineByName("js");
        if (engine == null) {
            throw new IllegalStateException("Script engine chưa được cấu hình");
        }
    }

    public int run(int baseScore, int adjustment) throws ScriptException {
        if (baseScore < 0 || baseScore > 100
                || adjustment < -20 || adjustment > 20) {
            throw new IllegalArgumentException("Input không hợp lệ");
        }

        // Đây là script source HẰNG do ứng dụng sở hữu.
        final String source = "baseScore + adjustment";

        Bindings variables = engine.createBindings();
        variables.put("baseScore", baseScore);
        variables.put("adjustment", adjustment);

        // Không nối baseScore/adjustment thành source text.
        Object value = engine.eval(source, variables);
        if (!(value instanceof Number)) {
            throw new IllegalStateException("Kết quả không phải số");
        }
        int score = ((Number) value).intValue();
        return Math.max(0, Math.min(100, score));
    }
}
```

Đây là **ví dụ thể hiện ranh giới source/value**, không phải khuyến nghị dùng engine thay cho phép cộng Java. Trong sản phẩm thực tế cần chú ý:

- **JSR-223 là API, không phải engine cụ thể.** JavaScript engine từng được cung cấp với một số bản JDK đã thay đổi/loại bỏ ở các phiên bản sau; không mặc định `getEngineByName("js")` luôn có. Kiểm tra provider/version thực tế.
- Tính tương thích `int`, `Number`, xử lý overflow và phép toán của script phụ thuộc ngôn ngữ runtime. Với tiền tệ, thời gian hoặc quyền hạn, nên dùng code có kiểu và semantics đã kiểm chứng.
- Việc dùng `Bindings` ngăn **hai giá trị trên** trở thành phần của source khi developer không nối chuỗi. Nó **không biến engine thành sandbox**.
- Chỉ bind dữ liệu cần thiết. Nếu `variables.put("service", privilegedService)`, script có thể có khả năng gọi các method trên object đó tùy engine/host configuration.
- Các `ScriptEngine` và đối tượng context **không mặc định thread-safe**. Kiểm tra hợp đồng của provider; không dùng chung mutable state hoặc binding của tenant A cho request của B.

Nếu source script cũng đến từ client, `Bindings` không cứu được: engine vẫn đang được yêu cầu chạy **mã do client kiểm soát**.

## 9. Groovy, expression engines và host-object exposure

Groovy có API như `GroovyShell.evaluate(String)`. Nếu truyền string được ghép từ request, đây là điểm sink code injection có độ rủi ro cao, vì Groovy là ngôn ngữ JVM mạnh, có thể truy cập nhiều API trong môi trường cho phép.

Minh họa một tình huống tương đối an toàn về **nguồn script**:

```java
import groovy.lang.Binding;
import groovy.lang.GroovyShell;

public final class FixedGroovyExpression {
    public Object evaluate(int baseScore, int adjustment) {
        Binding vars = new Binding();
        vars.setVariable("baseScore", baseScore);
        vars.setVariable("adjustment", adjustment);

        String trustedCode = "baseScore + adjustment";
        return new GroovyShell(vars).evaluate(trustedCode);
    }
}
```

Code trên chỉ có ý nghĩa giảng giải “script cố định + giá trị bind”. Nó **không phải sandbox cho script không tin cậy**. Một đoạn Groovy source không đáng tin trong cùng JVM có thể có quyền đáng kể nếu không có ranh giới bảo vệ được thiết kế chuyên biệt.

### Cẩn trọng với “expression” không phải ngôn ngữ vô hại

Các thư viện expression như **Spring Expression Language (SpEL)**, OGNL, MVEL hoặc những biểu thức có khả năng gọi method/constructor có thể vượt xa phép so sánh dữ liệu. Nếu ứng dụng nhận string kiểu `"price > 100"` rồi cho engine expression đánh giá với context nhiều object hoặc method, phải xem đó là **một chương trình có khả năng truy cập tài nguyên**, không phải “chỉ là filter”.

Một số thư viện có evaluation context hạn chế hơn (ví dụ API dự định cho data binding đọc/ghi thuộc tính đơn giản), nhưng không nên mặc định mọi cấu hình là sandbox hoàn chỉnh. Cần kiểm tra version, loại expression được chấp nhận, property/method resolvers, type access, bean access và object được truyền vào.

Với hệ thống cần người dùng tự chọn filter, **structured filter DSL** với field/operator allowlist thường dễ đánh giá hơn một expression engine nhiều khả năng.

## 10. JavaScript eval, Function và node:vm

Trong JavaScript, các API như `eval(source)` hoặc `new Function(source)` có thể biến string thành mã thực thi. Nếu string đó được xây dựng từ dữ liệu không tin cậy, đây là bề mặt code injection.

```javascript
// KHÔNG AN TOÀN: input từ request được chèn vào source JavaScript.
const source = "approved = (" + requestBody.condition + ");";
eval(source);
```

Một bản sửa không nên chỉ thay `eval` bằng `Function`:

```javascript
// VẪN KHÔNG AN TOÀN nếu requestBody.condition là source không tin cậy.
const expression = requestBody.condition;
const fn = new Function("record", "return (" + expression + ")");
const result = fn(record);
```

Đổi API biên dịch không thay bản chất **chạy mã do người dùng cung cấp**.

Nếu ứng dụng chỉ cần điều kiện lọc, dùng `filterType` từ enum và xử lý bằng code cố định:

```javascript
const ALLOWED = new Set(["isPaid", "isLarge"]);

function matchesRule(ruleType, record) {
  if (!ALLOWED.has(ruleType)) throw new Error("Rule không được phép");

  if (ruleType === "isPaid") {
    return record.status === "paid";
  }
  return Number.isSafeInteger(record.totalCents)
      && record.totalCents >= 100000;
}
```

**Lưu ý cho Node.js:** module `node:vm` có thể tạo context để chạy JavaScript, nhưng tài liệu Node không coi nó là cơ chế bảo mật để chạy **mã không tin cậy**. Không sử dụng `vm.runInNewContext` rồi giả định đã cô lập filesystem, network hoặc ngăn thoát sandbox. Chạy untrusted user scripts cần kiến trúc thực thi riêng được harden, với kiểm chứng ranh giới runtime và OS phù hợp.

Đối với JavaScript chạy trong trình duyệt, CSP và các cơ chế bảo vệ web có vai trò riêng; việc tránh `eval` cũng giảm bề mặt DOM-based XSS. Nhưng bài học này tập trung vào **script engine được backend hoặc ứng dụng nhúng gọi**.

## 11. Python eval/exec: __builtins__ rỗng không phải sandbox

Một cách sửa thường thấy:

```python
# KHÔNG ĐƯỢC COI LÀ SANDBOX cho biểu thức attacker-controlled.
result = eval(untrusted_expression, {"__builtins__": {}}, {})
```

Mặc dù việc loại một số built-in thay đổi tập tên có thể gọi trực tiếp, Python vẫn là một ngôn ngữ có mô hình object, introspection và nhiều khả năng gián tiếp. Không coi `{"__builtins__": {}}` là một ranh giới bảo mật cho **untrusted code**.

Đối với use case chỉ tính số:

```python
def add_score(base_score, adjustment):
    if type(base_score) is not int or not (0 <= base_score <= 100):
        raise ValueError("base_score không hợp lệ")
    if type(adjustment) is not int or not (-20 <= adjustment <= 20):
        raise ValueError("adjustment không hợp lệ")
    return max(0, min(100, base_score + adjustment))
```

Đối với rule phức tạp hơn, dùng JSON cấu trúc với schema như mục 6 hoặc parser/AST evaluator có allowlist kiểm soát từng node. **Đừng** chạy `eval` trên output của một parser “đã validate sơ bộ”: chỉ một đường cú pháp còn sót có thể khiến input thực thi vượt ý định.

Khi Python code chạy bên trong process của service với quyền đọc filesystem hoặc dùng network, mọi cách cô lập thuần Python trong cùng interpreter đều cần đánh giá đặc biệt thận trọng. Với mã không tin cậy, ưu tiên **cách ly ở cấp process/OS**.

## 12. Source từ cấu hình, database và job: second-order code injection

Không phải mọi source nguy hiểm đến trực tiếp từ request đang xử lý. Xem tình huống:

```text
Ngày 1:
  API nhận "formula" từ người dùng và lưu bằng parameterized SQL.
  => Việc lưu an toàn khỏi SQL injection.

Ngày 2:
  Background worker đọc formula từ database.
  Script engine nhận formula như source và chạy.
  => Mã đã lưu giờ được thực thi với quyền worker.
```

Đây là một dạng **second-order code injection**: dữ liệu được lưu thành công và chỉ gây nguy hiểm tại **lần sử dụng sau**, khi nó đi qua ranh giới data-to-code.

Các bề mặt tương tự:

- Admin UI cho sửa “custom business rules”, rồi scheduler thực thi trong job có quyền rộng.
- Tập tin cấu hình được import từ bên thứ ba chứa đoạn script hoặc expression.
- Metadata template của tenant được sử dụng làm template source thay vì như dữ liệu.
- Hệ thống tự động tạo “script đề xuất” và tự chạy mà không có phê duyệt.
- Một artifact trong object storage được tải về và thực thi vì có nhãn “approved” do client tự gắn.

**Tín hiệu cần audit:** input ban đầu được lưu như data, nhưng đường chạy job sau này có `eval(scriptText)` hoặc tương đương. SQL parameterization khi lưu dữ liệu **không** đảm bảo an toàn khi dữ liệu trở thành code.

Nếu sản phẩm cho phép lưu rules theo script, phải xác định chính sách **ai được tạo, sửa, phê duyệt, xuất bản và chạy** từng artifact. Nếu không có yêu cầu thực sự cho user-authored code, dùng DSL có cấu trúc sẽ loại bỏ phần lớn rủi ro này.

## 13. Host access, object capabilities và quyền của script

Một script engine nhúng không chạy trong “chân không”. Nó có thể nhìn thấy:

- Các biến đã bind;
- Object, service, callback, filesystem handle hoặc logger mà ứng dụng truyền vào;
- API chuẩn của ngôn ngữ và thư viện/extension đã nạp;
- Quyền của process, biến môi trường, token, network socket, database connection;
- State/caches của engine từ lần thực thi trước;
- Các chức năng của nền tảng giúp truy cập class, module hoặc host APIs.

Ví dụ một binding không nên có:

```java
// RỦI RO nếu chạy script không tin cậy:
bindings.put("databaseConnection", connection);
bindings.put("fileService", privilegedFileService);
bindings.put("sessionToken", currentSessionToken);
```

Ngay cả khi đoạn script chỉ dự định dùng `price`, việc expose một object đặc quyền có thể mở thêm đường gọi method không dự kiến. Một DTO chỉ chứa scalar hoặc bản sao dữ liệu hạn chế có thể giảm khả năng truy cập trực tiếp, nhưng **không đủ để sandbox mã không tin cậy** khi engine có quyền truy cập host APIs khác.

### Những câu hỏi phải trả lời trước khi bật script engine

1. Script có thể gọi reflection hoặc import class/module tùy ý không?
2. Có thể đọc environment, file, process arguments hoặc credential không?
3. Có thể tạo thread/process hoặc mở network connection không?
4. Có thể gọi phương thức có side effect trên object được bind không?
5. Có thể nạp plugin, package hoặc module ngoài allowlist không?
6. Có thể thay đổi global engine state và ảnh hưởng execution sau không?
7. Có thể dùng vòng lặp, đệ quy, cấp phát nhiều bộ nhớ hoặc tạo output vô hạn không?
8. Có thể lấy dữ liệu tenant A và đưa sang một network/file sink mà tenant B đọc được không?

Nếu câu trả lời chưa rõ, không được gọi đó là “sandbox an toàn” chỉ vì engine có một vài tùy chọn disable API. Phải **xác minh sản phẩm, version, các tính năng host access và ranh giới OS thực tế**.

## 14. Khi thật sự cần user-authored scripts: cách ly kiến trúc

Một hệ thống xử lý bài tập lập trình hoặc automation marketplace đôi khi **phải** chạy source do người dùng cung cấp. Trong trường hợp này, không nên nhúng trực tiếp source vào JVM/Python/Node process của API có database credentials.

Thiết kế cơ bản:

```mermaid
flowchart LR
    A["API: authenticate, authorize, validate quota"] --> B["Job queue: source + input tối thiểu"]
    B --> C["Isolated worker / sandbox"]
    C --> D["Runner ít quyền, không có app secrets"]
    D --> E["Output bounded + status"]
    E --> F["Validate output + audit + trả về đúng tenant"]
```

**Các lớp cô lập cần xét theo threat model:**

| Lớp | Ví dụ kiểm soát | Vì sao cần |
| --- | --- | --- |
| Identity | User/UID riêng, không dùng tài khoản API privileged | Giảm quyền filesystem và process |
| Process isolation | Worker riêng, không chạy script trong request process | Tách crash, state và tài nguyên |
| Filesystem | Root/tmp riêng, mount read-only khi được, không mount secret | Hạn chế đọc/ghi file |
| Network | Deny-by-default egress, allowlist dịch vụ thật cần | Ngăn truy cập hệ nội bộ/exfiltration |
| Runtime/host API | Disable file/class/method access không cần, allowlist bindings | Giảm capabilities có sẵn trong engine |
| Resource limits | CPU, wall-clock, RAM, process count, output bytes | Hạn chế DoS và fork/spawn vô hạn |
| Dependencies | Runtime image/engine/plugin đã pin version, kiểm soát cập nhật | Giảm rủi ro từ package và extension |
| Lifecycle | Workspace mới, xóa trạng thái sau job, không tái sử dụng secret | Giảm rò rỉ giữa các lần chạy |
| Authorization | Job được ràng buộc principal/tenant/action, kiểm tra khi lấy output | Tránh đọc kết quả của người khác |
| Monitoring | Event ID, engine version, outcome, reason code | Phục vụ điều tra mà không lộ bí mật |

Container **không tự động là sandbox hoàn chỉnh**. Cấu hình privilege, mount, namespace, seccomp/AppArmor/SELinux, device access, network và kernel ảnh hưởng đáng kể. Với tác vụ không tin cậy ở mức cao, có thể cân nhắc microVM hoặc lớp cô lập mạnh hơn; cần kiểm thử và vận hành như một sản phẩm bảo mật thực thụ.

### Vì sao timeout in-process không đủ?

Một lời gọi `future.cancel(true)` hay thread interrupt không bảo đảm mọi script engine ngừng ngay, đặc biệt khi mã có vòng lặp không kiểm tra interrupt hoặc đang gọi native/host APIs. Với mã không tin cậy, **worker process độc lập** cho phép terminate process và áp hạn mức OS. Ngay cả vậy, phải xử lý những subprocess do worker sinh, file còn sót, quota và network activity.

Mọi đầu ra của worker cũng là **dữ liệu không tin cậy**. Không dùng output đó làm SQL text, shell command, HTML script hoặc code mới nếu không có lớp phòng vệ theo sink.

## 15. Authorization cho script và dữ liệu đầu vào

Dù source script đã được kiểm soát, người dùng có thể cố:

- Gọi một rule của tenant khác;
- Sửa nội dung rule khi chỉ có quyền chạy;
- Chạy phiên bản cũ đã bị thu hồi;
- Cấp cho rule input chứa reference tới file/record không thuộc quyền;
- Truy cập output hoặc log của job khác;
- Dùng “manager” role trong một tenant như quyền admin toàn hệ thống.

Vì vậy cần phân biệt các quyền:

| Hành động | Quyền điển hình cần kiểm tra |
| --- | --- |
| Tạo draft rule | `rules.create` trong tenant |
| Sửa rule | `rules.update` với ownership/workspace |
| Phê duyệt/đưa vào production | `rules.publish` với policy kiểm duyệt |
| Chạy rule | `rules.execute` trên phiên bản cụ thể |
| Đọc input dữ liệu | Object-level read permission |
| Nhận output/log | Quyền với job và tenant |
| Cấp thêm capability cho rule | Quyền quản trị chuyên biệt, không tự động từ vai trò editor |

**Bindings có nguồn đáng tin hay không?** Một user có thể tự gửi `tenantId` hợp lệ nhưng không được quyền xem dữ liệu tenant đó. Truyền nó bằng `Bindings` ngăn code injection về cú pháp, **không** ngăn BOLA. Service phải kiểm tra quyền trên đối tượng và hành động trước khi đưa dữ liệu vào script.

Một điểm dễ bỏ sót là **script registry integrity**: một record mang cờ `approved=true` do request tự ghi không thể coi là đã được duyệt. Cần workflow cấp quyền, history/version, audit và bảo vệ đường lưu/triển khai artifact.

## 16. Engine state, thread safety và rò rỉ giữa các tenant

Không phải mọi engine đều có cùng mô hình state. Một số script engine giữ biến global, cache compiled script, classloader, module cache hoặc context riêng. Nếu ứng dụng dùng chung object engine giữa nhiều request, có thể phát sinh:

- Script A ghi giá trị vào global scope, script B đọc được trong lần chạy sau.
- Bindings/context cho tenant A còn tồn tại khi request tenant B đến.
- Compiled script hoặc rule cache key thiếu `tenantId`/`version` và dùng nhầm artifact.
- Logger/callback hoặc credential của request trước chưa được gỡ khỏi context.
- Lỗi/timeout khiến engine còn ở trạng thái không xác định nhưng vẫn được pool tái sử dụng.

**Không mặc định `ScriptEngine` thread-safe.** Với JSR-223, engine provider có thể công bố đặc tính threading khác nhau; phải kiểm tra implementation. Với Groovy, JavaScript engine, Python interpreter nhúng hoặc rule engine khác, vòng đời context và cách quản lý thread có đặc tính riêng.

Gợi ý vận hành:

1. Script source được version theo nội dung và quyền, **không** chỉ theo một tên do client nhập.
2. Dùng execution context và bindings riêng cho từng call; chỉ truyền dữ liệu tối thiểu.
3. Nếu cache compiled script, key phải gắn với artifact version, runtime version và scope cần thiết.
4. Không giữ secret/host object privileged trong global state lâu hơn cần.
5. Worker chạy untrusted scripts phải reset/cách ly state giữa job và có cơ chế loại bỏ worker lỗi.
6. Test xen kẽ tenant A/B nhiều lần, kể cả sau exception, timeout hoặc job bị hủy.

Tách context giảm rò rỉ vô ý, nhưng **không thay sandbox OS** khi source không tin cậy.

## 17. Input validation, output encoding và các loại injection khác

**Validation** và **code/data separation** là hai lớp khác nhau:

- Kiểm tra kiểu, enum, độ dài và phạm vi giúp API từ chối dữ liệu sai hợp đồng và hạn chế tiêu thụ tài nguyên.
- Giữ script source cố định/bind biến giúp giá trị không bị diễn giải thành mã.
- Authorization quyết định ai được chạy, truy cập input và nhận output.
- Resource isolation giảm hậu quả nếu script độc hại thực sự được chạy.
- Output encoding bảo vệ sink tiếp theo khi kết quả hiển thị thành HTML, JSON hoặc log.

Ví dụ script trả về string có dấu `<` hoặc dấu nháy. Nếu ứng dụng chèn trực tiếp vào `innerHTML` thì có thể tạo **XSS**, dù bản thân script engine không bị injection. Nếu kết quả script được nối thành SQL hay shell command, lại phát sinh SQL/OS injection. Dữ liệu **không trở thành tin cậy chỉ vì nó xuất phát từ script đã chạy**.

### So sánh các injection theo nơi diễn giải dữ liệu

| Sink | Input bị biến thành gì? | Biện pháp trọng tâm |
| --- | --- | --- |
| SQL/HQL | Mệnh đề truy vấn | Prepared statements, parameter binding, identifier allowlist |
| NoSQL/CQL | Cú pháp truy vấn hoặc operator | Typed binding, cấu trúc query do server định nghĩa |
| Shell/CLI | Lệnh shell hoặc option | Không shell, argv, option/path validation |
| LDAP | Search filter/DN | Filter/RDN builder và escaping theo ngữ cảnh |
| XPath/XQuery | Predicate/đường dẫn/bản mã truy vấn | Variable binding, expression allowlist |
| Template | Template source hoặc biểu thức | Không nhận template tự do, data binding, hạn chế engine |
| Script engine | Source code/biểu thức thực thi | Không eval data, code cố định + bindings, DSL/AST, sandbox khi thực sự chạy mã |
| HTML/DOM | Markup/script được browser diễn giải | Output encoding, DOM APIs an toàn |

**Không có một hàm `sanitize(input)` dùng chung cho mọi sink.** Biện pháp phải phù hợp ngôn ngữ và quyền của nơi dữ liệu được sử dụng.

## 18. Nhật ký và quan sát: tránh biến log thành nguồn rò rỉ

Hệ thống thực thi rule có thể cần audit event để điều tra:

```json
{
  "event": "rule.execution",
  "ruleId": "r-734",
  "ruleVersion": 12,
  "tenantId": "tenant-a",
  "executionId": "job-991",
  "outcome": "rejected",
  "reasonCode": "UNSUPPORTED_RULE_TYPE"
}
```

Các trường này phải do service xác định hoặc xác minh; không lấy `tenantId` hay `outcome` từ client làm sự thật.

**Không log toàn bộ** script source, host object, bindings, password, access token, database connection string hoặc raw exception có chứa bí mật. Nếu lưu source để audit hoặc tái tạo, phải xác định phân quyền đọc, lưu trữ mã hóa, retention và xử lý dữ liệu nhạy cảm. Có thể ghi content hash, version, engine version và dấu thời gian thay vì in nguyên source vào log thông thường.

Đối với thất bại do syntax error hoặc runtime exception:

- Trả lỗi có mã ổn định cho client; không công khai đường dẫn nội bộ, classpath, endpoint admin hoặc stack trace.
- Ghi kết quả kiểm tra và lý do ở kênh nội bộ, đã lọc dữ liệu nhạy cảm.
- Theo dõi số lần thử gửi source trái phép, quyền bị từ chối, timeout và worker bị kill.
- Tách **script không hợp lệ** với **không đủ quyền** và **engine không khả dụng** trong vận hành nội bộ.
- Không retry vô hạn một script có side effects hoặc thay đổi trạng thái; xác định idempotency và transaction boundaries.

Nếu một rule đã thay đổi dữ liệu rồi fail, job retry có thể thực thi tác động phụ hai lần. Phòng chống injection không thay kiểm soát transaction, idempotency hay tính nhất quán nghiệp vụ.

## 19. Checklist audit đường thực thi script engine

Trong code review, nên trả lời các câu hỏi:

1. **Nguồn của script source là gì?** Hằng trong code, artifact đã phê duyệt hay dữ liệu từ user/tenant?
2. **Có code path nào ghép string thành source không?** `eval(f"...")`, `exec("..." + value)`, `GroovyShell.evaluate(userText)`, `ScriptEngine.eval(scriptFromDb)`?
3. **Khi source cố định, input được truyền như data thế nào?** Bindings, arguments, DTO, hay thay thế chuỗi thủ công?
4. **Có thể loại bỏ engine không?** Dùng domain API, rule configuration, enum, filter DSL thay thế?
5. **Nếu dùng DSL, grammar/AST có giới hạn thật không?** Có cấm import, method call, reflection, property path, loop và chức năng ngoài policy không?
6. **Input được kiểm tra kiểu, kích thước, độ sâu và hạn mức chưa?** Có rủi ro CPU/RAM DoS không?
7. **Ai được cấp quyền với script/rule?** Tạo, sửa, duyệt, chạy và thu hồi có tách quyền không?
8. **Engine có host access gì?** Có thấy DB connection, file service, network, environment, secret không?
9. **Có chạy code không tin cậy trong API process không?** Nếu có, phải xem lại thiết kế cách ly.
10. **Sandbox có kiểm soát OS thật không?** Identity, filesystem mount, network, CPU/RAM/process count, timeout và cleanup?
11. **Context có được tái sử dụng giữa tenant không?** Cache key, binding/global state và thread-safety được kiểm tra chưa?
12. **Second-order sources** như database/config/queue có bị thực thi ngoài dự kiến không?
13. **Output script đi đâu?** HTML/DOM, SQL, shell, file path hoặc log có cần biện pháp riêng không?
14. **Log có lộ source/bindings/secret không?** Error response có tiết lộ cấu hình/stack trace không?
15. **Test có xác minh hành vi cuối cùng không?** Không chỉ kiểm tra “engine báo syntax error”.

Một số API có tên rất trung tính, ví dụ `executeFormula()` hoặc `evaluateExpression()`. Cần kiểm tra implementation: chúng có thể chỉ dùng số học an toàn, hoặc có thể là lớp bọc của một engine có quyền thực thi rộng. **Đánh giá theo sink thực tế, không theo tên hàm.**

## 20. Ma trận kiểm thử cho script engine input

Thử nghiệm phải diễn ra trong môi trường **được phép**, không chạy mã không tin cậy lên database production hoặc worker có secret thật. Với mã thực thi do người dùng cung cấp, dùng sandbox thử nghiệm và dữ liệu giả.

| Tình huống | Đầu vào hoặc điều kiện | Kỳ vọng |
| --- | --- | --- |
| Input hợp lệ | `adjustment=5` | Tính đúng theo rule |
| Sai kiểu | Object/list/null thay integer | Validation từ chối, không eval source |
| String giống code | Input chứa dấu ngoặc, nháy, toán tử, chữ khóa | Không thay script source, bị từ chối hoặc xử lý như data |
| Chuỗi rất dài | Hàng trăm KB hoặc hơn | Từ chối theo kích thước trước parser |
| Rule type lạ | `kind="runCode"` | Từ chối ngoài allowlist |
| Field lạ trong JSON | Thêm `__proto__` hoặc trường không định nghĩa | Schema từ chối/không tác động tới evaluator |
| Operator lạ | `op="call"`, field nhạy cảm | AST/DSL từ chối |
| DSL lồng sâu | Hàng nghìn condition nested | Bị giới hạn depth/node count |
| Số quá lớn | Integer cực dài, lũy thừa/overflow | Bị giới hạn theo kiểu và nghiệp vụ |
| Source thay đổi | Cố sửa script artifact chưa có quyền | Không thể xuất bản/chạy bản chưa duyệt |
| Script đã lưu | Job đọc formula từ database | Không tự eval data tự do; dùng DSL/verified artifact |
| Binding object đặc quyền | Cố truyền service/database handle | Không có capability ngoài allowlist |
| Tenant chéo | User A gọi rule/data của B | Từ chối tại authorization |
| Rule hết hiệu lực | Job tham chiếu version đã thu hồi | Không thực thi |
| Engine cache | Request A/B xen kẽ | Không giữ biến/context của request trước |
| Runtime exception | Script trusted lỗi | Không lộ secret/stack trace ngoài phạm vi |
| Timeout | Mã thử nghiệm vòng lặp lâu trong sandbox | Worker bị giới hạn/terminate, không treo API |
| Bộ nhớ lớn | Rule/task vượt quota | Bị worker sandbox chặn; cleanup đúng |
| Network | Script thử dùng network ngoài danh sách | Bị policy chặn |
| Filesystem | Script thử đọc path ngoài vùng sandbox | Không được cấp quyền |
| Log | Binding chứa fake secret | Fake secret không xuất hiện trong log/response |
| Output đến web | Rule trả text chứa markup | Render bằng output encoding/DOM text |
| Retry | Job thất bại sau tác động phụ | Không nhân đôi mutation trái contract |

### Unit test ranh giới source/bindings

Ở đường chạy **script tin cậy**, có thể test với một fake/spying engine thay cho engine thực, rồi xác minh:

```text
Expected source (hằng bất biến):
  baseScore + adjustment

Input:
  adjustment = một string chứa ký tự giống code

Expected:
  validation từ chối string sai kiểu trước engine
  hoặc (nếu tính năng thực sự nhận string) engine chỉ nhận nó như bound value

Not allowed:
  source = "baseScore + (" + requestText + ")"
```

Một integration test cần xác minh kết quả thực, quyền truy cập, state và secret exposure. Test chỉ cho thấy một payload tạo `SyntaxError` **không** chứng minh đã chống mọi code injection; input khác có thể vẫn được engine thực thi.

## 21. Tình huống thực hành: rule engine tính phí trong ứng dụng nhiều tenant

Một dịch vụ SaaS cho phép mỗi tổ chức cấu hình chi phí xử lý. Client gửi:

```json
{
  "tenantId": "tenant-b",
  "formula": "amountCents * 0.95",
  "recordId": "invoice-402"
}
```

Code hiện tại:

```python
# KHÔNG AN TOÀN — minh họa nhiều ranh giới sai.
tenant = request_json["tenantId"]
formula = request_json["formula"]
invoice = database.find_invoice(request_json["recordId"])
context = {"amountCents": invoice.amount_cents, "tenant": tenant}

result = eval(formula, context)
database.update_invoice(invoice.id, int(result))
```

Worker dùng tài khoản database có quyền với mọi tenant và chạy trong cùng process với API, có credential đi kèm.

**Câu hỏi:** Đâu là code injection, đâu là lỗi quyền? Thiết kế lại thế nào để hỗ trợ chiết khấu hợp lệ mà không phải chạy Python code do client gửi?

**Gợi ý lời giải:**

1. **Code injection:** `formula` lấy trực tiếp từ request rồi truyền vào `eval()` như Python source. Dictionary `context` không làm source trở thành data.
2. **BOLA/authorization:** `tenantId` và `recordId` do client gửi chưa chứng minh có quyền trên invoice. Cần principal đã xác thực, membership và quyền `invoice.update` đối với đối tượng.
3. **Tác động quyền rộng:** worker dùng credentials có thể sửa nhiều tenant; nếu script có tác dụng ngoài ý muốn, blast radius lớn. Cần giới hạn DB role và tác vụ ở tenant đã phân quyền.
4. **Thay script bằng rule dữ liệu:** nhận `kind="percentage"` và `basisPoints` với schema, ngưỡng, làm tròn rõ ràng; không có trường `formula` tự do.
5. **Thực thi domain API:** server tính kết quả bằng số nguyên/decimal an toàn; giới hạn mức chiết khấu, kiểm tra trạng thái invoice, thay đổi trong transaction và ghi audit.
6. **Tách quyền cấu hình rule:** người quản lý tenant có thể tạo draft, nhưng quyền publish/run rule phải theo chính sách; record khác tenant không bao giờ được cập nhật chỉ vì rule hợp lệ.
7. **Không truyền host objects đặc quyền cho expression engine:** nếu vẫn dùng script cố định, chỉ bind dữ liệu tối thiểu và không dùng in-process runtime cho user-authored code.
8. **Test:** tenant A không sửa invoice B; công thức trông giống code bị từ chối như input ngoài schema; rule quá lớn bị từ chối; không có source từ request đi tới `eval`; không lộ secret; update transaction/affected rows đúng.

Phác thảo luồng sửa:

```text
HTTP { tenantId, recordId, rule: { kind, basisPoints, cap } }
  -> parse / schema validation
  -> authenticate principal
  -> authorize invoice.update trong tenant
  -> load invoice đúng owner/tenant
  -> validate rule fields và quyền áp dụng
  -> evaluate bằng domain function cố định (không eval/exec)
  -> transaction: update có scope, ghi audit
  -> trả DTO chứa trường được phép
```

Nếu nhu cầu về sau thực sự yêu cầu **user-authored scripts**, đó phải là một chức năng riêng với cơ chế cấp phép và **isolated execution service** đáp ứng threat model, không nên “mở rộng” endpoint tính giá hiện tại bằng việc nhận Python source từ JSON.

## Ghi nhớ

**Script engine input là ranh giới giữa dữ liệu và chương trình có thể được thực thi.** Khi mã do ứng dụng quản lý, hãy giữ **script source cố định** và đưa giá trị qua binding/argument API thay vì nối chuỗi; tốt hơn nữa, dùng **hàm nghiệp vụ, enum, rule cấu trúc, DSL/AST allowlist** để không phải eval. Nếu thật sự cần chạy mã do người dùng viết, hãy coi đó là **untrusted-code execution**: cần workflow phân quyền, worker cách ly, quyền host/OS tối thiểu, không có credential ứng dụng, giới hạn CPU/RAM/network/file và giám sát. `Bindings`, `eval` với built-ins rỗng, expression context hạn chế hoặc một VM cùng process **không tự trở thành sandbox bảo mật**. Kiểm thử cả code injection, second-order sources, tenant authorization, rò rỉ context và output sang các sink khác, để dữ liệu không bao giờ vô tình được trao quyền điều khiển chương trình.

