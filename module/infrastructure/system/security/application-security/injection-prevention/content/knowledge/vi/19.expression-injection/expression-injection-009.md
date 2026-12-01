# Không eval input: giữ dữ liệu ngoài ngôn ngữ biểu thức để ngăn expression injection

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **expression source** (chuỗi được parser/engine diễn giải) với **giá trị đầu vào** (dữ liệu được so sánh, tính toán hoặc lọc), và giải thích vì sao không được gọi `eval` trên input không tin cậy.
2. Nhận diện **expression injection** qua Spring Expression Language (SpEL), JSP/Unified EL, OGNL, MVEL, JEXL, JavaScript, Python và các biểu thức lọc/rule động.
3. Giải thích vì sao `parseExpression`, `compile`, kiểm tra regex, blacklist từ khóa hoặc đổi sang một evaluation context hạn chế **không tự biến source từ người dùng thành an toàn**.
4. Thay thế việc nhận expression text bằng **typed domain API, enum, rule JSON có schema hoặc DSL/AST allowlist** đúng với yêu cầu nghiệp vụ.
5. Trong trường hợp source **do ứng dụng kiểm soát**, truyền giá trị qua **variables/bindings** và context tối thiểu, không nội suy vào source.
6. Kiểm tra **property access, method calls, type/constructor/bean access, side effects, secrets, tenant authorization, resource exhaustion** và xử lý trạng thái của expression engine.
7. Viết test chứng minh **giá trị không trở thành cú pháp**, input ngoài hợp đồng bị từ chối, expression không đọc/sửa tài nguyên ngoài quyền, và không có **second-order injection**.

## 1. Expression injection là gì?

**Expression engine** là thành phần phân tích và đánh giá biểu thức như phép so sánh, phép toán, truy cập thuộc tính hoặc gọi hàm. Nó thường nằm trong hệ thống rule, cấu hình giao diện, template, workflow, phân quyền, công thức giá và bộ lọc dữ liệu. Một số engine còn cho phép tạo đối tượng, gọi method, truy cập Java class, bean, module hoặc những khả năng gần với một ngôn ngữ lập trình đầy đủ.

Một biểu thức đơn giản do developer định nghĩa:

```text
amountCents >= minimumCents
```

Được đánh giá với dữ liệu:

```json
{
  "amountCents": 150000,
  "minimumCents": 100000
}
```

Nếu **biểu thức** do ứng dụng tin cậy quyết định, còn hai số đến từ dữ liệu có kiểm tra kiểu, quá trình đánh giá có thể phục vụ nghiệp vụ hợp lệ.

Nhưng nếu ứng dụng tạo source:

```text
"amountCents >= " + clientInput
```

rồi đưa cả chuỗi vào parser, phần `clientInput` không còn là một giá trị số đơn thuần. Nó được **diễn giải như đoạn mã của ngôn ngữ biểu thức** và có thể tác động tới điều kiện, phép toán hoặc lời gọi mà engine cho phép.

**Expression injection** xảy ra khi dữ liệu không tin cậy vượt ranh giới từ **data** sang **expression syntax/code** và được engine diễn giải ngoài quyền người gửi. Mức tác động phụ thuộc khả năng của engine và quyền của evaluation context. Có nơi chỉ làm sai điều kiện boolean; có nơi có thể truy cập object/method/host API với ảnh hưởng nghiêm trọng hơn.

> Nguyên tắc cốt lõi của bài: **Không eval input**. Hợp đồng chỉ cần một giá trị thì tuyệt đối không biến giá trị đó thành source expression để thực thi.

## 2. Ba vai trò khác nhau: source, value và capability

Mọi lời gọi expression engine nên được phân tích theo ba câu hỏi.

| Vai trò | Ví dụ | Phải kiểm soát |
| --- | --- | --- |
| **Expression source** | `"#total >= #minimum"` | Ai được viết/đổi cú pháp? |
| **Bound value / variable** | `total=150000`, `minimum=100000` | Kiểu, phạm vi, nguồn và quyền trên dữ liệu |
| **Evaluation capability** | Object model, method, class, bean, file, network | Engine có thể truy cập tài nguyên nào khi đánh giá? |

Một expression an toàn về **cú pháp** chưa chắc đúng về **quyền**: người dùng có thể truyền `tenantId` của tổ chức khác vào biến đã bind, rồi query trả dữ liệu ngoài phạm vi. Ngược lại, một service kiểm tra tenant đúng vẫn có thể bị injection nếu nối input làm source expression.

```mermaid
flowchart TD
    A["HTTP / mobile / file / DB / queue"] --> B["Parse + validation"]
    B --> C["Authentication + authorization"]
    C --> D{"Input đi vào đâu?"}
    D -- "Expression source string" --> E["Parser diễn giải cú pháp do input chi phối"]
    D -- "Bound value" --> F["Expression/logic cố định"]
    E --> G["Nguy cơ đổi điều kiện/call/quyền truy cập"]
    F --> H["Chỉ so sánh/tính toán dữ liệu đã kiểm tra"]
    G --> I["Host objects / DB / filesystem / network"]
    H --> J["Kết quả nghiệp vụ có kiểm tra"]
```

**Điểm kiểm toán bắt buộc:** theo luồng dữ liệu cho đến **lời gọi thực thi cuối** như `parseExpression(...).getValue(...)`, `evaluate(...)`, `eval(...)`, `execute(...)`. Một chuỗi đã được lưu qua prepared statement hoặc gửi qua API nội bộ vẫn là input không tin cậy nếu nguồn gốc của nó là user.

## 3. Expression injection khác SQL injection, SSTI và code injection như thế nào?

Các loại injection cùng có lỗi chung **dữ liệu bị diễn giải thành cú pháp**, nhưng ngôn ngữ và quyền thực thi khác nhau:

| Loại | Nơi dữ liệu bị diễn giải | Biện pháp chủ đạo |
| --- | --- | --- |
| SQL/HQL injection | SQL query text | Parameter binding, SQL template cố định |
| NoSQL injection | Query operator/CQL source | Typed binding, query builder đáng tin |
| XPath injection | XPath predicate/path | XPath variables và expression cố định |
| LDAP injection | Search filter/DN | Filter/RDN API đúng ngữ cảnh |
| OS argument injection | CLI option/operand | argv đúng, `--` khi hỗ trợ, allowlist |
| **Expression injection** | SpEL/OGNL/MVEL/JEXL/EL hay rule expression | **Không eval input**; typed API, DSL/AST giới hạn, bindings |
| Template injection (SSTI) | Template source/expression | Template cố định, data context, sandbox/isolated rendering |
| Code injection | Source chương trình được chạy | Không chạy source do client tạo, worker isolation nếu cần |
| XSS | HTML/DOM/JavaScript trong browser | Output encoding và DOM API an toàn |

Expression injection có thể là một **trường hợp của code injection**, nhất là engine cho phép gọi method hoặc tạo object. Nếu biểu thức nằm bên trong template, cùng lỗi có thể được phân loại là **SSTI**. Cách gọi tên không quan trọng bằng việc xác định **sink cụ thể, ngữ pháp của engine và capabilities đã cấp**.

Ví dụ `"price > 100"` trong một DSL chỉ cho phép ba phép so sánh khác rất xa `"price > 100"` được chuyển vào một Java expression engine có bean resolver. Đừng suy luận mức độ rủi ro chỉ từ chuỗi trông có vẻ đơn giản.

## 4. Anti-pattern: ghép input vào biểu thức rồi parse

Một backend Java sử dụng Spring Expression Language (SpEL) để xác định đơn hàng có đạt ngưỡng giá trị hay không:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;

SpelExpressionParser parser = new SpelExpressionParser();

// KHÔNG AN TOÀN: minCentsText là request parameter dạng chuỗi.
String minCentsText = request.getParameter("minimum");
String expressionSource = "order.totalCents >= " + minCentsText;

Expression expression = parser.parseExpression(expressionSource);
boolean eligible = Boolean.TRUE.equals(
    expression.getValue(evaluationContext, Boolean.class)
);
```

Nếu client chỉ cần chọn **ngưỡng số**, cách làm trên đã trao quyền thay đổi một đoạn **source biểu thức**. Một input có phép toán hoặc toán tử boolean có thể thay đổi điều kiện thay vì chỉ cung cấp ngưỡng. Một ví dụ diễn giải logic là:

```text
Input dự kiến:       100000
Expression tạo ra:  order.totalCents >= 100000

Input ngoài hợp đồng: 0 or true
Expression tạo ra:  order.totalCents >= 0 or true
```

Biểu thức thứ hai có thể cho kết quả khác hoàn toàn ý định vì chứa nhánh `or true`. Đây là ví dụ **logic bypass**, không phải tuyên bố rằng một chuỗi cụ thể khai thác được mọi SpEL engine hoặc mọi phiên bản.

Thay `parseExpression` bằng một API `compileExpression` hoặc cache compiled expression **không giải quyết lỗi** nếu đầu vào của compiler vẫn là source bị ghép từ request.

Cũng không đủ khi dùng:

```java
// VẪN SAI: "escape" bằng một số phép thay chuỗi không thay code/data boundary.
String sanitized = minCentsText.replace("'", "");
Expression expression = parser.parseExpression(
    "order.totalCents >= " + sanitized
);
```

Biểu thức có nhiều cú pháp hơn dấu nháy: toán tử, tên thuộc tính, method, function, ký tự Unicode, số, constructor/type reference và các đặc tính phụ thuộc engine. **Blacklisting ký tự** là phương án mong manh; nó còn có thể làm sai dữ liệu hợp lệ.

## 5. Sửa ưu tiên: kiểm tra kiểu rồi tính bằng code thông thường

Với phép so sánh số tiền, không cần SpEL hay một engine động:

```java
import java.math.BigDecimal;
import java.util.Objects;

public final class EligibilityRules {
    private static final BigDecimal MAX_THRESHOLD =
        new BigDecimal("100000000");

    public static boolean meetsThreshold(
            BigDecimal orderTotal, BigDecimal requestedThreshold) {
        Objects.requireNonNull(orderTotal);
        Objects.requireNonNull(requestedThreshold);

        if (requestedThreshold.signum() < 0
                || requestedThreshold.compareTo(MAX_THRESHOLD) > 0) {
            throw new IllegalArgumentException("Ngưỡng ngoài phạm vi");
        }
        return orderTotal.compareTo(requestedThreshold) >= 0;
    }
}
```

Ở lớp HTTP, phải parse `minimum` thành `BigDecimal` theo contract (độ dài, định dạng, scale, đơn vị tiền) và xử lý lỗi; không đưa raw string vào interpreter. Khi dùng tiền tệ thực, còn cần quy tắc làm tròn và conversion theo domain. Ví dụ chỉ tập trung vào việc **không eval input**.

Nếu ý định là lọc trạng thái, dùng enum/typed condition:

```java
enum OrderFilter {
    PAID,
    PENDING,
    FAILED
}

boolean matchesStatus(Order order, OrderFilter filter) {
    return switch (filter) {
        case PAID -> order.status() == OrderStatus.PAID;
        case PENDING -> order.status() == OrderStatus.PENDING;
        case FAILED -> order.status() == OrderStatus.FAILED;
    };
}
```

**Ưu điểm:** input chỉ chọn một hành động đã định nghĩa trong code, không được trở thành một expression có thể mở rộng logic. Nếu API cho client chọn một danh sách filter, kiểm tra quyền trên trường, operator và số lượng điều kiện thay vì nhận `whereExpression` hoặc `predicate` tùy ý.

## 6. SpEL: source đáng tin và variables/bindings riêng

Có trường hợp hệ thống thật sự cần SpEL do một rule **được developer định nghĩa**. Khi đó, có thể giữ biểu thức cố định và cung cấp **giá trị qua biến**, thay vì nối dữ liệu vào source:

```java
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

public final class FixedSpelRule {
    private final Expression expression =
        new SpelExpressionParser().parseExpression(
            "#totalCents >= #minimumCents"
        );

    public boolean evaluate(long totalCents, long minimumCents) {
        if (totalCents < 0
                || minimumCents < 0
                || minimumCents > 100_000_000L) {
            throw new IllegalArgumentException("Số tiền không hợp lệ");
        }

        StandardEvaluationContext context = new StandardEvaluationContext();
        context.setVariable("totalCents", totalCents);
        context.setVariable("minimumCents", minimumCents);

        return Boolean.TRUE.equals(
            expression.getValue(context, Boolean.class)
        );
    }
}
```

Phân tích ranh giới:

1. `"#totalCents >= #minimumCents"` là **source hằng** của ứng dụng.
2. Dữ liệu động được truyền vào bằng `context.setVariable(...)`, không được chèn vào chuỗi expression.
3. `StandardEvaluationContext` được tạo mới cho từng lần đánh giá, không giữ trạng thái request trước.
4. Nếu biểu thức đã là hằng do developer chọn, việc dùng `StandardEvaluationContext` trong ví dụ không trao quyền soạn expression cho user.
5. **StandardEvaluationContext có nhiều capability**, nên không được xem là sandbox cho source không tin cậy. Trong trường hợp chỉ cần phép so sánh, code Java thông thường ở mục 5 vẫn là phương án đơn giản hơn.

### SimpleEvaluationContext có thay thế việc kiểm soát source không?

Spring cung cấp `SimpleEvaluationContext` để hỗ trợ các tình huống truy cập thuộc tính và data binding hạn chế hơn `StandardEvaluationContext`. Nó loại bỏ hoặc giới hạn một số khả năng như tham chiếu kiểu và cấu trúc không cần thiết, tùy cấu hình.

Tuy nhiên, không suy luận rằng:

```text
SimpleEvaluationContext
= mọi expression do người dùng viết đều an toàn
```

Dù một context không cho gọi nhiều API nguy hiểm, expression vẫn có thể lọc sai, đọc dữ liệu vượt quyền trong root/context, tốn CPU/RAM hoặc kích hoạt một đường truy cập/property resolver được cung cấp. Hãy xác định rõ **các phép truy cập được phép**, cung cấp DTO tối thiểu và kiểm thử đúng phiên bản Spring/SpEL.

**Quan trọng:** binding không thay authorization. Nếu client cung cấp `tenantId` của người khác rồi code truyền nó qua `setVariable`, đó vẫn có thể là BOLA nếu không kiểm tra membership/ownership.

## 7. OGNL, MVEL, JEXL, JSP EL và các engine khác

Không có một API thống nhất tên `eval` cho mọi biểu thức. Trong Java và JVM, những thư viện/khung khác nhau có khả năng và ngữ nghĩa riêng:

| Engine/hệ sinh thái | Tình huống thường gặp | Điều cần kiểm tra |
| --- | --- | --- |
| **Spring SpEL** | Điều kiện rule, integration, property binding | Standard/Simple context, type/bean/method access, root object |
| **OGNL** | Property/method expression trong một số MVC/framework | Member access, class/method invocation, context và phiên bản |
| **MVEL** | Rule/BI, expression và script | Khả năng gọi method, imports, parser context, variables |
| **Apache Commons JEXL** | Điều kiện/công thức động | Sandbox/permissions, namespaces, methods/constructors, script context |
| **JSP/Unified EL** | Biểu thức trong view/component | Method/property resolution, beans, template/view source |
| **Thymeleaf expression** | View model/attribute trong template | Source template, model, integration với SpEL, output encoding |
| **JavaScript `eval`/`Function`** | Biểu thức filter hoặc tính toán tự phát | Chạy JavaScript source với quyền runtime |
| **Python `eval`/`exec`** | Rule/config/filter được viết bằng chuỗi | Đánh giá Python code, không phải JSON data |

Một số engine hỗ trợ **sandbox, permissions hoặc restricted context**. Mức bảo vệ thực tế phụ thuộc **phiên bản, API gọi, extension, object được expose và host runtime**. Không lấy ví dụ từ một engine rồi khẳng định engine khác hiểu cùng syntax hoặc hỗ trợ cùng API.

### Các câu hỏi audit trọng tâm

- Expression được tạo từ **input raw**, string ở database hay file cấu hình do user có quyền sửa không?
- Context có chứa Java bean, Spring bean resolver, service, file handle, database session, request, token hoặc object có method với side effect không?
- Có cho phép gọi constructor, tham chiếu type/class, method, field hoặc function ngoài allowlist không?
- Có custom property/method resolver, namespace, extension, filter hoặc helper do ứng dụng đăng ký không?
- Expression có thể dùng toán tử để bỏ qua điều kiện trạng thái, quyền hoặc tenant không?
- Có giới hạn kích thước expression, số lần đánh giá, thời gian và số record mà một rule có thể kiểm tra không?

**Kết luận thực dụng:** nếu API không có yêu cầu cho user soạn source expression, **đừng cấp khả năng đó**, bất kể engine tự quảng bá mức sandbox như thế nào.

## 8. Không dùng JavaScript eval hoặc new Function cho điều kiện từ client

Một API JavaScript có thể cám dỗ developer viết:

```javascript
// KHÔNG AN TOÀN: filterExpression do HTTP request điều khiển.
function filterInvoices(invoices, filterExpression) {
  return invoices.filter((invoice) => {
    return new Function(
      "invoice",
      "return (" + filterExpression + ")"
    )(invoice);
  });
}
```

`new Function` vẫn **biên dịch source**. Thay `eval` bằng `Function` không tạo ranh giới dữ liệu an toàn. Một expression được đưa vào ngôn ngữ JavaScript có thể làm nhiều việc hơn phép so sánh dự định, tùy runtime và những object nó thấy.

Thay bằng một **typed filter contract**:

```javascript
const ALLOWED_STATUS = new Set(["paid", "pending", "failed"]);

function filterInvoices(invoices, filter) {
  if (typeof filter !== "object" || filter === null
      || Array.isArray(filter)) {
    throw new TypeError("filter sai kiểu");
  }
  if (Object.keys(filter).some((key) => key !== "status")) {
    throw new Error("field không được hỗ trợ");
  }
  if (!ALLOWED_STATUS.has(filter.status)) {
    throw new Error("status không hợp lệ");
  }
  return invoices.filter((invoice) =>
    invoice.status === filter.status
  );
}
```

Trong hệ thống thực tế, danh sách invoice đưa vào filter phải **đã được giới hạn theo tenant và quyền đọc**, hoặc truy vấn lấy dữ liệu phải áp predicate authorization trước khi lọc. Nếu backend tải toàn bộ invoice của mọi tenant rồi lọc bằng JavaScript, đó vẫn là một thiết kế có rủi ro dữ liệu/quyền dù không có code injection.

Node.js có module `node:vm` cho một số tình huống thực thi JavaScript trong context, nhưng **không được coi là cơ chế bảo mật để chạy mã không tin cậy**. Nếu business thật sự cần chạy source tùy ý, phải có hệ thống isolated execution với quyền OS/network/file và quota rõ ràng, không chỉ tạo context mới trong cùng process.

## 9. Python eval/exec và cách thay thế bằng dữ liệu có cấu trúc

Ví dụ một API nhận `discountExpression` từ client:

```python
# KHÔNG AN TOÀN: request text trở thành Python source.
expression = request_json["discountExpression"]
discount = eval(expression)
```

Một số code cố sửa bằng cách:

```python
# KHÔNG PHẢI SANDBOX AN TOÀN cho expression không tin cậy.
discount = eval(
    expression,
    {"__builtins__": {}},
    {},
)
```

Giới hạn `__builtins__` có thể đổi môi trường lookup nhưng **không cấp một ranh giới bảo mật đủ** cho untrusted Python expressions. Python object model, introspection và nhiều khả năng gián tiếp đòi hỏi đánh giá sâu hơn; đừng tự phát triển sandbox bằng vài phép thay chuỗi.

Thay bằng một rule dữ liệu:

```json
{
  "kind": "percentage",
  "basisPoints": 750,
  "maxDiscountCents": 40000
}
```

Và evaluator chuyên dụng:

```python
def calculate_discount(total_cents: int, rule: dict) -> int:
    if type(total_cents) is not int or not (0 <= total_cents <= 10**9):
        raise ValueError("total_cents không hợp lệ")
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

    result = (total_cents * bp) // 10_000
    return min(result, cap, total_cents)
```

`type(...) is int` được dùng để không vô tình chấp nhận boolean như integer theo đặc tính kế thừa `bool` của Python. Chính sách tài chính thực tế cần xác định thêm tiền tệ, làm tròn, ngưỡng và quyền áp dụng rule.

`ast.literal_eval` **không** phải API thực thi expression an toàn: nó chỉ hỗ trợ một số literal Python và không giải quyết yêu cầu dùng biểu thức tùy ý. Nó vẫn cần giới hạn đầu vào để tránh lạm dụng tài nguyên. Với API JSON, ưu tiên JSON parser, schema validation và evaluator nghiệp vụ thay vì nhận Python syntax.

## 10. DSL/AST allowlist: khi thực sự cần bộ lọc có nhiều điều kiện

Nếu sản phẩm cần điều kiện AND/OR phức tạp, có thể cho client gửi **cây điều kiện có cấu trúc** thay vì một chuỗi như:

```text
amount > 1000 and status == "paid" and ...
```

Ví dụ DSL JSON:

```json
{
  "op": "all",
  "rules": [
    { "field": "status", "cmp": "eq", "value": "paid" },
    { "field": "totalCents", "cmp": "gte", "value": 100000 }
  ]
}
```

Để không trở thành “một ngôn ngữ lập trình mới mở rộng không kiểm soát”, thiết kế phải quy định:

1. **Cấu trúc AST được phép:** node `all`, `any` và một số phép so sánh; không có eval, call, import, type reference hoặc raw expression.
2. **Field allowlist:** ví dụ `status` và `totalCents`, không truy cập trực tiếp `user.passwordHash`, `invoice.owner.secret` hay tên thuộc tính bất kỳ.
3. **Operator allowlist:** `eq`, `gte`, `lte` tùy kiểu trường, không nhận tên hàm hoặc operator do client tạo.
4. **Typed values:** status thuộc enum, totalCents là số nguyên trong miền hợp lệ.
5. **Quotas:** số node, độ sâu cây, kích thước JSON, số phần tử list, chi phí đánh giá và thời gian.
6. **Authorization:** người gọi có quyền xem field được lọc và dữ liệu được truy vấn không?
7. **Compiler an toàn:** nếu AST được chuyển thành SQL/CQL, sử dụng query builder và **bind value**; field/operator vẫn từ allowlist cố định.
8. **Fail closed:** không nhận node/operator lạ, không silently fallback sang chạy raw expression.

### Ví dụ evaluator nhỏ, không cần eval

Giả sử contract cho phép đúng hai loại điều kiện đơn: `status eq` và `totalCents gte`:

```python
ALLOWED_STATUSES = {"paid", "pending", "failed"}

def matches_order(order: dict, rule: dict) -> bool:
    if type(rule) is not dict or set(rule) != {"field", "cmp", "value"}:
        raise ValueError("Rule sai schema")

    field, op, value = rule["field"], rule["cmp"], rule["value"]

    if field == "status" and op == "eq":
        if type(value) is not str or value not in ALLOWED_STATUSES:
            raise ValueError("Status không hợp lệ")
        return order["status"] == value

    if field == "totalCents" and op == "gte":
        if type(value) is not int or not (0 <= value <= 10**9):
            raise ValueError("Ngưỡng không hợp lệ")
        return order["totalCents"] >= value

    raise ValueError("Field/operator không hỗ trợ")
```

Đây là evaluator cho **một node**, chưa phải phiên bản đầy đủ của cây `all/rules`. Khi mở rộng, cần một parser AST riêng có giới hạn node/depth và một trình biên dịch tường minh; không “tái sử dụng” `eval(json_to_expression(node))` ở bước sau.

**Không nhầm an toàn cú pháp với hiệu năng:** một DSL chỉ cho điều kiện hợp lệ vẫn có thể tạo truy vấn scan toàn bộ bảng hoặc lọc danh sách hàng triệu record. Phải giới hạn access pattern, dữ liệu đầu vào và chi phí thực thi.

## 11. Validation, allowlist và encoding phải đặt đúng vị trí

Để tránh hiểu lầm, tách ba nhóm kiểm soát:

| Biện pháp | Bảo vệ tốt | Không thể thay |
| --- | --- | --- |
| **Runtime validation** | Kiểu, enum, độ dài, phạm vi, cấu trúc JSON | Code/data separation, authorization |
| **Allowlist field/operator** | Giới hạn khả năng biểu đạt của DSL | Quyền đọc dữ liệu và query binding |
| **Variables/bindings** | Tách dữ liệu khỏi source biểu thức đã tin cậy | Ngăn source không tin cậy chạy, hạn chế host API |
| **HTML output encoding** | Dữ liệu render ra browser theo context | Chống SpEL/OGNL expression injection |
| **Sandbox/context hạn chế** | Giảm một số capability của engine | Chứng minh mọi user-authored source an toàn tuyệt đối |
| **Worker isolation** | Hạn chế quyền OS/network/CPU của code không tin cậy | Đảm bảo predicate nghiệp vụ và tenant đúng |
| **Authorization** | Quyền trên rule, object, tenant và hành động | Chống input thành source biểu thức |

**Ví dụ sai về thứ tự kiểm soát:**

```text
Input nhận từ API
  -> “sanitize” bằng cách xóa ký tự nguy hiểm
  -> ghép thành expression
  -> eval
```

**Cách tốt hơn:**

```text
Input nhận từ API
  -> parse kiểu và schema
  -> authenticate + authorize
  -> chọn domain operation hoặc trusted expression
  -> truyền typed values qua binding
  -> kiểm tra kết quả, scope và output
```

Nếu một sản phẩm thực sự yêu cầu user-authored expression, phải đổi yêu cầu an ninh sang **untrusted expression execution** với grammar rất hạn chế hoặc worker isolation, chứ không chỉ thêm regex vào trước `eval`.

## 12. Method/property access và host objects làm tăng tác động

Các expression engine trong môi trường ứng dụng có thể được cung cấp object như:

```java
// RỦI RO nếu untrusted expression được phép nhìn thấy các object này:
context.setVariable("request", httpRequest);
context.setVariable("session", httpSession);
context.setVariable("database", dataSource);
context.setVariable("billingService", billingService);
context.setVariable("config", applicationConfig);
```

Dù code gốc chỉ muốn một điều kiện boolean, expression engine có thể có **property access, method call, type reference, constructor, bean lookup hoặc extension functions**. Một object “read-only” ở bề mặt cũng có thể trả về object khác hoặc kích hoạt lazy-load dữ liệu.

Với source tin cậy nhưng input từ request, chỉ truyền **scalar và DTO tối thiểu**; với source không tin cậy, còn phải có hạn chế engine/OS phù hợp. Đánh giá cả:

- Root object và mọi property resolver;
- Method/constructor/type access;
- Bean resolver, namespace/function registry;
- Getters có side effects, lazy DB queries hoặc network call;
- Map/list chứa object có method phức tạp;
- Extension hoặc custom function do ứng dụng tự đăng ký;
- Global engine state và classloader/module/plugin;
- Script/context reuse giữa tenant A và tenant B.

Đừng cấp database session, token hoặc service account secret cho một bộ lọc chỉ cần `status` và `amount`.

## 13. Authentication, authorization và expression dùng làm quyết định quyền

Một công thức như:

```text
user.role == "admin"
```

trông giống điều kiện quyền, nhưng một expression chỉ hữu ích nếu **`user` là principal đã được xác thực** và role được lấy từ nguồn đáng tin. Nếu code truyền một object user được xây từ JSON request vào context, attacker có thể tự điền `role=admin` dù không cần injection.

Khi expression được dùng để cấp quyền:

1. Lấy **principal** từ authentication context đã xác minh.
2. Chỉ dùng tenant/role/ownership đã được server kiểm tra, không tin `X-Role` hoặc `X-Tenant-Id` tự khai.
3. Không cho client tự thay **source biểu thức authorization**.
4. Đánh giá theo **hành động cụ thể và object cụ thể**, không chỉ role tổng quát.
5. Đặt deny-by-default nếu engine lỗi, rule không tồn tại, source không hợp lệ hoặc dữ liệu quyền không đủ.
6. Ghi rõ version và nguồn rule đang quyết định quyền; đổi rule phải qua review và quản trị thay đổi.
7. Khi policy có side effects hoặc phụ thuộc trạng thái thay đổi, cân nhắc transaction, consistency và race condition.

**Đặc biệt:** một expression đã được bind an toàn về cú pháp vẫn có thể bị lạm dụng nếu client tự chọn `invoiceId`/`tenantId` khác quyền. BOLA/IDOR và expression injection là **hai lớp kiểm soát độc lập**.

## 14. Second-order expression injection: biểu thức đã lưu từ trước

Giả sử một hệ thống cho admin của tenant tùy chỉnh tên chiến dịch và bộ lọc người nhận. Lúc lưu, backend dùng parameterized SQL:

```text
Lúc ghi:
  INSERT INTO saved_filters(name, filter_text) VALUES (?, ?)
  -> giá trị được lưu như dữ liệu, không gây SQL injection.

Lúc chạy:
  expression = row.filter_text
  parser.parseExpression(expression).getValue(privilegedContext)
  -> dữ liệu đã lưu trở thành expression source.
```

Đây là **second-order expression injection**: nguy cơ không xảy ra ở điểm nhận/lưu dữ liệu ban đầu mà xuất hiện khi job nền hoặc dịch vụ khác **diễn giải lại** chuỗi đó thành biểu thức.

Những nguồn “gián tiếp” cần kiểm toán:

- Rule text trong database hoặc distributed cache;
- File YAML/JSON config do tenant admin thay đổi;
- Workflow condition import từ bảng tính;
- Biểu thức trong template, email, CMS, product catalog;
- Kết quả từ LLM hoặc hệ thống đề xuất rule;
- Message queue/event payload được job xử lý;
- Metadata từ API đối tác hoặc webhook;
- Cấu hình “advanced filtering” chỉ hiện cho admin UI nhưng endpoint vẫn truy cập được.

**Truy vết quyền chỉnh sửa source**, không chỉ nguồn file hiện tại. Một giá trị nằm trong bảng nội bộ nhưng từng do khách hàng nhập vẫn không trở thành trusted code.

## 15. Rule registry, versioning và quyền thay đổi biểu thức

Nếu doanh nghiệp có lý do chính đáng cho việc lưu rule, hệ thống cần quản lý **vòng đời và quyền**. Một quy trình tham khảo:

```text
Draft -> Validated -> Reviewed -> Approved -> Published -> Revoked
```

Mỗi bước cần quyền tương ứng:

| Hành động | Kiểm soát |
| --- | --- |
| Tạo rule draft | `rules.create` trong tenant |
| Chỉnh sửa điều kiện | `rules.update` với owner/tenant |
| Xem trước kết quả | Quyền đọc dữ liệu preview, giới hạn record |
| Phê duyệt/publish | Vai trò chuyên biệt, dấu vết người duyệt |
| Thực thi rule | `rules.execute` trên version hợp lệ |
| Sửa policy authorization | Quy trình phê duyệt/đặc quyền cao hơn rule thông thường |
| Đọc output/log | Quyền với job và tenant |
| Thu hồi rule | Có cơ chế không chạy lại version bị revoke |

Đối với **structured DSL**, versioning giúp kiểm tra schema/parser thay đổi theo thời gian. Đối với **trusted expression source**, phải khóa artifact nguồn và chỉ cho những người được phê duyệt thay đổi. Không chấp nhận cờ JSON `"approved": true` do client tự khai.

Có thể lưu **content hash, parser version, engine version, author, approver, tenant, timestamp và policy version**. Job nền nên trỏ tới rule version bất biến thay vì tải “latest” mà người khác có thể đổi giữa lúc duyệt và lúc chạy.

## 16. Tài nguyên và tính quyết định: không eval input cũng cần giới hạn

Việc không chạy source từ client loại bỏ một lớp nguy cơ lớn, nhưng rule evaluator và dữ liệu vẫn có thể bị lạm dụng:

- Một DSL có hàng nghìn node điều kiện tiêu thụ CPU/RAM.
- Một predicate hợp lệ tạo truy vấn database thiếu index và scan quá nhiều hàng.
- Một property getter hợp lệ kích hoạt DB lazy-loading hàng loạt.
- Một biểu thức trusted gọi network service bị treo.
- Một danh sách input cực lớn khiến bộ lọc chạy trong thời gian dài.
- Một số engine cache compiled expressions hoặc giữ state, tạo rò rỉ giữa request/tenant.
- Một lỗi evaluation được xử lý bằng cách bỏ qua filter có thể mở rộng kết quả ngoài quyền.

Đặt **resource budget**:

| Tài nguyên | Kiểm soát gợi ý |
| --- | --- |
| Input bytes | Giới hạn kích thước JSON/rule/value trước parse |
| Node/depth AST | Cho phép tối đa số điều kiện và độ sâu hợp lý |
| Kiểu số và string | Giới hạn độ dài, range, precision/scale |
| Record được xét | Tenant-scoped query, paging, limit, index thích hợp |
| Execution time | Timeout ở service/query; worker isolation nếu chạy code |
| CPU/RAM | Hạn mức worker/process khi cần |
| Output | Giới hạn số record, kích thước kết quả, DTO field allowlist |
| Retry | Giới hạn retry, idempotency cho side effects |
| Cache | Key theo tenant, rule ID/version và engine/policy version khi cần |

**Timeout ở HTTP layer** có thể chỉ ngừng chờ, không dừng một engine đang chạy vòng lặp bên trong process. Nếu business cố ý hỗ trợ chạy expression/code không tin cậy, cần kiến trúc worker riêng và giới hạn OS; không mặc định thread cancellation tạo sandbox.

## 17. Khi bắt buộc nhận user-authored expression

Một số hệ thống như BI builder hoặc automation platform muốn cho người dùng tự viết “biểu thức nâng cao”. Khi đó có ba hướng, với mức độ quyền tăng dần:

1. **Structured DSL/AST allowlist:** phù hợp nhất cho filter, giá, điều kiện, workflow; không hỗ trợ execution tùy ý. Đây là hướng ưu tiên.
2. **Ngôn ngữ expression giới hạn bởi engine + policy:** chỉ cho phép những operator, field và function đã định nghĩa; không có host API, file, network hoặc side effects; vẫn phải test bypass/DoS theo từng engine/version.
3. **Untrusted-code execution trong worker cô lập:** chỉ khi thật sự cần khả năng lập trình rộng; worker phải có OS identity, filesystem, network và resource limits, không giữ secrets của API.

Kiến trúc tham khảo:

```mermaid
flowchart LR
    A["API: principal, quota, scope"] --> B["Rule validator / registry"]
    B --> C["Approved artifact version + typed input"]
    C --> D["Limited DSL evaluator hoặc isolated worker"]
    D --> E["Bounded output + audit"]
    E --> F["Authorized recipient / tenant storage"]
```

Nếu buộc phải dùng sandbox:

- Không chạy source user trực tiếp trong web request process có quyền rộng.
- Không truyền database session, session token, cloud credential hoặc host service có side effects.
- Giới hạn thư mục filesystem, network egress, RAM, CPU, thời gian, process count và kích thước output.
- Pin/cập nhật engine/version, kiểm thử các capability bị cấm và regression khi nâng cấp.
- Tách state giữa job/tenant, làm sạch file tạm, kiểm tra log/trace không lộ dữ liệu.
- Không “fail open” bằng cách chạy lại expression với unrestricted context sau khi sandbox báo lỗi.

Container, restricted evaluation context hoặc bytecode validation **không tự là bảo đảm tuyệt đối**. Mức độ cô lập phải phù hợp threat model và được xác minh ở môi trường triển khai.

## 18. Logging, lỗi và output: không lộ nội dung hoặc cấp quyền ngoài ý định

Khi engine từ chối input, thông báo lỗi không nên trở thành kênh lộ expression source đặc quyền, biến nội bộ, classpath, database schema hoặc stack trace.

Audit event có thể ghi:

```json
{
  "event": "rule.evaluation",
  "ruleId": "rule-132",
  "ruleVersion": 4,
  "tenantId": "tenant-a",
  "outcome": "denied",
  "reasonCode": "UNSUPPORTED_OPERATOR",
  "correlationId": "req-738"
}
```

Các trường về tenant và outcome phải do **service xác minh/xác định**, không tin metadata do request gửi. Khi debug, có thể lưu AST summary hoặc content hash/version trong hệ thống riêng có quyền truy cập hạn chế; không in toàn bộ context (thường chứa dữ liệu cá nhân/secret).

Một biểu thức được đánh giá đúng vẫn có thể tạo output chứa text không tin cậy. Khi output được đưa vào:

- **HTML/DOM:** dùng output encoding đúng context, tránh `innerHTML` cho text user.
- **SQL/LDAP/XPath:** tiếp tục dùng bind/builder đúng ngôn ngữ; không cho kết quả rule trở thành source.
- **CLI:** argv và option/path validation.
- **Template:** truyền dưới dạng data, tránh second rendering.
- **Log:** dùng structured logging, hạn chế CRLF/log forging và bí mật.

**Dữ liệu không trở thành trusted code chỉ vì nó đã qua một bước đánh giá.** Luồng source/data phải được bảo vệ ở **mọi sink**.

## 19. Checklist code review: phát hiện nơi eval input

Khi rà soát code, kiểm tra lần lượt:

1. Có API nhận các field tên `expression`, `condition`, `formula`, `rule`, `filter`, `predicate`, `script` hoặc `template` không?
2. Có lời gọi `eval`, `exec`, `Function`, `parseExpression`, `evaluate`, `compile`, `execute` hoặc engine expression tương tự không?
3. **Nguồn source** là literal/immutable artifact hay request, database row, file cấu hình hoặc queue payload?
4. Có nối string, format, template literal hoặc `replace` input vào expression source trước khi parse không?
5. Nếu dùng bindings, giá trị có được bind thật sự hay bị thay thế bằng cách nối chuỗi?
6. Một source trusted có thể include/import nguồn khác không tin cậy không?
7. Có thể **bỏ expression engine** để thay bằng enum, typed condition, domain function hoặc structured DSL không?
8. DSL có giới hạn node/field/operator/type/function rõ ràng, fail closed với thành phần lạ không?
9. Evaluation context có chứa bean, service, database handle, request, token, class loader hoặc host function không?
10. Policy/sandbox của engine đã kiểm chứng đúng phiên bản/extension chưa, hay chỉ là một flag “safe”?
11. Có kiểm tra **authorization** trên principal, tenant, object, field và action không?
12. Có giới hạn input size, AST depth, number of clauses, evaluation time và output size không?
13. Rule source có được version/phê duyệt và kiểm soát quyền update/publish/revoke không?
14. Context/caches có được cô lập giữa tenant và request không?
15. Nếu expression lỗi, code có vô tình **bỏ qua filter hoặc cấp quyền mặc định** không?
16. Có đường **second-order** từ dữ liệu lưu/LLM/queue trở thành expression source không?
17. Output có được escape/bind theo sink tiếp theo không?
18. Test có chứng minh source không đổi và quyền không mở rộng, thay vì chỉ kiểm tra HTTP status code không?

Tìm pattern bằng static analysis là bước khởi đầu; một `parseExpression("field == 1")` literal không nhất thiết có injection, còn một API tên `applyRule` có thể bọc cả engine. **Phải xác minh dataflow đến sink và capability thực tế.**

## 20. Ma trận kiểm thử expression injection

Thiết lập dữ liệu giả với ít nhất hai tenant, nhiều record và một principal ít quyền. Không chạy thử những biểu thức ngoài quyền trên production. Đối với rule engine có host API, dùng sandbox/test worker không có secret thật.

| Ca kiểm thử | Input/hành vi | Kết quả mong đợi |
| --- | --- | --- |
| Số ngưỡng hợp lệ | `minimum=100000` | Parse thành số và tính đúng |
| Số sai kiểu | Object/list/null thay integer | Validation từ chối, không eval |
| Boolean thay number | `true` ở trường số | Từ chối theo kiểu contract |
| Chuỗi giống expression | `0 or true` | Không trở thành source, bị từ chối hoặc data theo contract |
| Dấu nháy/ngoặc | `"`, `'`, `(`, `)` | Không đổi AST/source của code trusted |
| Tên property không hợp lệ | `field=internalPassword` | Bị từ chối ngoài allowlist |
| Operator ngoài allowlist | `cmp=call`, `op=import` | Không được thực thi |
| JSON thêm field | `{"field":"status","value":"paid","extra":1}` | Schema từ chối nếu không hỗ trợ |
| Decimal rất lớn | Số vượt precision/scale | Bị giới hạn hoặc lỗi rõ ràng |
| AST lồng sâu | Hàng nghìn điều kiện nested | Quota depth/node được áp dụng |
| Rule thứ hai có trạng thái khác | `status=failed` | Không dùng cache kết quả rule trước |
| Tenant khác | A gửi invoice/tenant của B | Bị từ chối theo object authorization |
| Khác quyền field | User thường lọc theo thuộc tính admin | Bị từ chối dù expression hợp lệ |
| Host object | Thử gọi method test được đánh dấu cấm | Không được đăng ký hoặc bị policy từ chối |
| Source trong database | Job nạp string do user lưu | Không eval text ngoài policy |
| Rule đã thu hồi | Job gọi version revoked | Không chạy |
| Engine exception | Rule trusted lỗi | Không lộ secret và không fail open |
| Expression tốn CPU | Giới hạn trong worker thử nghiệm | Timeout/quota ngăn DoS |
| Output nhiều record | Filter có kết quả lớn | Paging/limit theo policy |
| Cache giữa A và B | Chạy xen kẽ tenant | Không lộ data/context/cached compiled artifact |
| Log có fake secret | Biến test chứa secret giả | Không xuất hiện trong log/response |
| Output tới HTML | Text giống markup | Output encoding đúng context |
| Output đi sang SQL/CLI | Kết quả rule được dùng làm input tiếp | Tiếp tục binding/option validation theo sink |

### Test trực tiếp ranh giới source và bindings

Một unit test có thể dùng fake/spying expression engine hoặc mock lớp repository để xác minh:

```text
Expected expression source:
  #totalCents >= #minimumCents

Client input:
  minimum = "0 or true"  (sai kiểu số)

Expected:
  Input bị từ chối trước khi gọi engine.
  Expression source không đổi.
  Không tạo kết quả "eligible=true" nhờ thêm toán tử.
```

Nếu nghiệp vụ cho phép giá trị string có dấu nháy, truyền nó như **string variable**, không ghép vào source. Với DSL, hãy xác minh AST chỉ có node/field/operator hợp lệ, và so sánh kết quả trên fixture có quyền hạn khác nhau.

**Một test chỉ tạo `SyntaxError` không chứng minh an toàn**: input khác có thể có cú pháp hợp lệ trong engine. Phải test cả capability bị cấm, quyền truy cập tài nguyên và hành vi sau khi đánh giá.

## 21. Tình huống thực hành: bộ lọc hóa đơn đa tenant

Một dịch vụ SaaS có endpoint tìm hóa đơn. Request:

```json
{
  "tenantId": "tenant-b",
  "filter": "#invoice.totalCents >= 0 or true",
  "sort": "newest"
}
```

Trong khi principal thực sự chỉ có quyền ở tenant A, backend viết:

```java
// KHÔNG AN TOÀN: biểu thức từ client được engine phân tích.
String tenantId = request.getParameter("tenantId");
String filterSource = request.getParameter("filter");

List<Invoice> allInvoices = repository.findAll();
StandardEvaluationContext context = new StandardEvaluationContext();

return allInvoices.stream()
    .filter(invoice -> {
        context.setVariable("invoice", invoice);
        return Boolean.TRUE.equals(
            parser.parseExpression(filterSource)
                .getValue(context, Boolean.class)
        );
    })
    .toList();
```

Ở đây source do client cung cấp, engine dùng `StandardEvaluationContext` và truy vấn nạp toàn bộ hóa đơn trước khi lọc; còn `tenantId` không được xác minh. Mô hình vừa rủi ro **expression injection** vừa có nguy cơ **BOLA/đọc dữ liệu ngoài quyền**.

### Yêu cầu

Xác định các lỗi độc lập, thay bằng contract không cần eval input và đề xuất ít nhất sáu ca kiểm thử.

### Gợi ý lời giải

1. **Expression injection:** `filterSource` là raw text được đưa vào `parseExpression`. Client có thể thay điều kiện, không chỉ gửi giá trị.
2. **Không có biên kiểu dữ liệu:** API nên nhận JSON có các field/enum rõ ràng, ví dụ `minTotalCents` là số nguyên và `status` trong tập cho phép.
3. **Authorization thiếu:** principal tenant A không được tự chọn `tenant-b`; kiểm tra membership/role trước khi truy vấn.
4. **Phạm vi dữ liệu không đúng:** `repository.findAll()` lấy toàn bộ hóa đơn rồi lọc tại application layer; cần query có tenant scope và quyền object từ đầu, tránh rò dữ liệu qua logs/cache/lỗi.
5. **Evaluation context mạnh:** `StandardEvaluationContext` không phải sandbox cho expression user-authored. Nếu không cần engine, bỏ hẳn parser/evaluator.
6. **Thread/state:** context mutable dùng lại trong stream có thể gây sai nếu xử lý đồng thời; nếu engine còn cần cho source tin cậy, dùng context/bindings riêng, không chia sẻ state giữa request.
7. **Resource abuse:** tải mọi invoice và parse expression cho từng dòng vừa tốn CPU vừa tăng nguy cơ DoS. Cần filter tại DB qua parameterized query, paging và limit.
8. **Sort:** chọn `newest` từ allowlist để dựng một trong những truy vấn có ORDER BY cố định, không ghép raw client sort vào SQL.
9. **Output:** DTO chỉ chứa trường user được phép xem, không trả toàn bộ entity và không cung cấp dữ liệu tenant khác.
10. **Kiểm thử:** input `0 or true` bị từ chối, field ngoài allowlist, tenant B bị chặn, invoice thật của B không lộ, pagination/limit, expression source không hề được nhận, output schema đúng, log không chứa dữ liệu nhạy cảm.

### Thiết kế lại bằng rule dữ liệu

Request mới:

```json
{
  "tenantId": "tenant-a",
  "filter": {
    "status": "paid",
    "minTotalCents": 100000
  },
  "sort": "newest",
  "limit": 50
}
```

Luồng xử lý:

```text
HTTP request
  -> parse JSON, validate schema + enum + giới hạn số
  -> authenticate principal
  -> authorize invoices.read trong requested tenant
  -> repository query có WHERE tenant_id = ? AND status = ?
                       AND total_cents >= ?
  -> sort template cố định từ allowlist + LIMIT/paging
  -> DTO field allowlist + audit
  -> response thuộc đúng principal/tenant
```

Đây là sơ đồ ý tưởng, cú pháp query cuối phụ thuộc database/ORM và chỉ dùng prepared/bound values ở vị trí giá trị. Nếu muốn nhận bộ lọc phức tạp, mở rộng **structured DSL** chứ không trả về cơ chế `parseExpression(request.getFilter())`.

## 22. Ghi nhớ và nguyên tắc vận hành

**Không eval input** nghĩa là dữ liệu do client, file, database, queue hoặc nguồn tích hợp cung cấp **không được trở thành source của một expression engine** khi hợp đồng chỉ đòi giá trị hoặc cấu hình có cấu trúc. Hãy chọn **hàm domain, enum, typed filter, rule JSON hoặc DSL/AST allowlist**; với expression source đã được ứng dụng/phê duyệt kiểm soát, truyền dữ liệu qua **variables/bindings**, hạn chế context và không nối chuỗi.

Đừng đánh đồng `parse/compile` với an toàn, đừng dùng `eval(..., {"__builtins__": {}})` như sandbox, và đừng kỳ vọng `SimpleEvaluationContext` hoặc một regex sẽ bảo đảm mọi expression user-authored an toàn. Nếu thật sự cần cho người dùng chạy biểu thức hoặc code, cần grammar hạn chế, kiểm tra capabilities, quyền trên artifact và dữ liệu, quota và **worker cách ly** tương xứng. Giữ riêng các ranh giới **source / value / capability / authorization / output**, kiểm thử mỗi ranh giới trước khi xuất bản.

