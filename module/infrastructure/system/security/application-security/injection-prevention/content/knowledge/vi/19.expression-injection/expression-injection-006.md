# Expression parser config — cấu hình bộ phân tích biểu thức theo quyền tối thiểu

> **Chương:** Expression injection  
> **Bài học:** Expression parser config  
> **Phạm vi:** Application Security — Injection Prevention

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **expression source**, **parser**, **AST**, **evaluation context** và **evaluator** để nhận diện ranh giới dữ liệu trở thành cú pháp thực thi.
2. Hiểu vì sao SpEL, OGNL, JEXL, MVEL, template expressions và rule engines cần cấu hình **ngôn ngữ con** theo mục đích nghiệp vụ.
3. Thiết kế **grammar/node/function/variable allowlist** và giới hạn type, bean, method, property, constructor, resource access.
4. So sánh `SimpleEvaluationContext` và `StandardEvaluationContext` trong Spring SpEL mà không xem một cấu hình hạn chế là sandbox tuyệt đối.
5. Áp dụng **AST validation + evaluator riêng** cho phép tính hạn chế, không dùng `eval` hoặc thực thi biểu thức người dùng như Python/JavaScript code.
6. Đặt giới hạn **độ dài source, số node, độ sâu, độ lớn kết quả, thời gian, bộ nhớ** và các capability của engine.
7. Kiểm thử expression injection, quyền dữ liệu đa tenant, stored rules, parser error, cache, version và tác động phụ.

## 1. Expression và expression injection là gì?

**Expression** là một chuỗi hoặc cây cú pháp được một engine diễn giải để tính toán, so sánh, chọn giá trị hoặc điều khiển một quyết định nghiệp vụ.

Ví dụ công thức số học:

```text
subtotal - discount + tax
```

Hoặc biểu thức lấy thuộc tính trong một ngôn ngữ có hỗ trợ property access:

```text
customer.status
```

Một ứng dụng có thể dùng expression trong bảng tính giá, workflow, template email, filter, báo cáo, policy, cấu hình và hệ thống rule engine.

**Expression injection** xuất hiện khi input từ nguồn ít tin cậy được engine diễn giải **như cấu trúc biểu thức vượt quyền lựa chọn mà ứng dụng định cho người dùng**. Rủi ro cụ thể phụ thuộc ngôn ngữ của engine và capability mà runtime cung cấp.

Ví dụ Python không an toàn:

```python
# KHÔNG AN TOÀN: expression từ client được chạy như Python code.
formula = request_json["formula"]
result = eval(formula)
```

`eval` không phải một DSL an toàn dành cho người dùng. Việc xóa vài ký tự, chặn từ khóa hoặc sửa `__builtins__` không nên được dùng như một sandbox tin cậy.

Tác động có thể là thay đổi logic tính toán, đọc thuộc tính không được phép, gọi method có side effect, truy cập file/network/DB hoặc tiêu tốn tài nguyên. **Không phải mọi expression injection mặc nhiên là RCE**; cần đánh giá capabilities thực tế.

## 2. Phân biệt parser, evaluator và context

| Thành phần | Vai trò | Câu hỏi bảo mật |
| --- | --- | --- |
| Expression source | Chuỗi được viết để tính toán/ra quyết định | Ai kiểm soát cú pháp? |
| Parser/compiler | Phân tích source thành AST hoặc dạng thực thi | Grammar và node types được phép là gì? |
| AST validator | Kiểm tra cấu trúc theo chính sách | Có default deny đối với node ngoài allowlist? |
| Evaluation context | Chứa biến, object, function, resolver và quyền truy cập | Biểu thức có thể nhìn thấy/gọi những gì? |
| Evaluator/runtime | Thực thi phép tính, truy xuất hoặc lời gọi | Có giới hạn bước, time, memory, side effect? |
| Output boundary | Trả kết quả sang API/template/SQL | Kết quả có đúng kiểu, quyền và encoding? |

Ví dụ:

```text
Source:      subtotal + tax
AST:         Add(Name("subtotal"), Name("tax"))
Context:     subtotal = 100; tax = 10
Evaluation:  110
```

Một parser chấp nhận `subtotal + tax` chỉ chứng minh **cú pháp hợp lệ**. Nó chưa chứng minh biến thuộc đúng tenant, kết quả nằm trong khoảng cho phép hay evaluator không có đường gọi chức năng đặc quyền.

**Parser configuration cần song hành với policy của runtime và dữ liệu.** Đặc biệt, một context chỉ có một biến `service` nhưng giá trị là một admin service có method đọc/xóa file có thể nguy hiểm hơn context chứa hàng chục số nguyên thuần.

## 3. Luồng dữ liệu và ranh giới tin cậy

```mermaid
flowchart TD
    A[Request / queue / DB / config / AI output] --> B[Expression source hoặc rule]
    B --> C{Đường xử lý}
    C -->|Raw source vào engine tổng quát| D[Expression có thể dùng capability ngoài ý định]
    D --> E[Lộ dữ liệu / side effect / DoS]
    C -->|Typed schema / DSL hạn chế| F[Kiểm tra source length]
    F --> G[Parse AST]
    G --> H[Node, biến, hàm allowlist]
    H --> I[Context data-only đã phân quyền]
    I --> J[Evaluate có ngân sách]
    J --> K[Kết quả đúng kiểu/quyền]
```

Nguồn expression thường gặp:

- `formula` hoặc `condition` trong HTTP request.
- Rule người dùng lưu trong hệ quản trị cấu hình.
- `filterExpression` hoặc `sortExpression` của API.
- Workflow definition, rule của đối tác hoặc dashboard.
- Cấu hình trong DB rồi background worker tải lại.
- Template source, email và tài liệu có syntax expression.
- Đề xuất thao tác do trợ lý AI sinh ra.

Việc một expression được lưu trong database hoặc queue **không làm nó trở thành code đáng tin**. Khi chạy lại, worker có thể sở hữu quyền mạnh hơn client ban đầu, nên cần kiểm tra lại schema và policy.

## 4. Bảng cấu hình expression parser cần review

| Bề mặt | Rủi ro nếu mở tự do | Chính sách phù hợp |
| --- | --- | --- |
| Grammar | Người dùng tạo biểu thức ngoài tính năng | Allowlist node/production rules |
| Variable names | Tham chiếu dữ liệu không được phép | Biến tường minh, data-only, đúng quyền |
| Property access | Đi sâu vào object, getter, ORM | DTO hẹp hoặc accessor giới hạn |
| Method calls | Side effect, gọi service | Tắt hoặc registry helper thuần được duyệt |
| Type/class references | Truy cập class/static members | Không cho trong DSL người dùng |
| Constructors | Tạo object/khả năng mới | Không cho |
| Bean resolution | Gọi service trong DI container | Không expose bean đặc quyền |
| Assignment/mutation | Thay đổi state | DSL read-only |
| Function registration | Gọi helper ngoài ý định | Registry hằng số, kiểm tra args/quyền |
| External resources | Đọc file, URL, network | Tắt hoặc đi qua API chuyên dụng |
| Reflection/introspection | Khám phá internal structure | Không cho |
| Nesting/recursion | Quá tải parser/evaluator | Giới hạn depth, node count |
| Arithmetic | Số lớn, exponent, precision | Giới hạn operator và giá trị |
| Cache/compiled AST | Phát tán quyền hoặc rò dữ liệu | Cache policy/version/scope |
| Exceptions | Lộ class/method/secret | Error boundary và redaction |

**Không phải engine nào cũng có công tắc tắt từng mục.** Nếu không thể giới hạn grammar/capability theo yêu cầu, cần chọn parser/DSL khác hoặc tách môi trường thực thi.

## 5. Trước hết: có cần expression language không?

Một API chỉ muốn lọc đơn hàng theo trạng thái và khoảng tiền có thể nhận:

```json
{
  "status": "paid",
  "minAmount": 100,
  "maxAmount": 500
}
```

Server dùng schema xác định kiểu rồi tự dựng typed query. Không nhất thiết phải cung cấp:

```json
{
  "expression": "status == 'paid' && amount >= 100 && amount <= 500"
}
```

Ưu điểm khi không parse biểu thức tổng quát:

1. Tập field/operator được định nghĩa rõ.
2. Không thể gửi method call, object construction hoặc expression tùy ý.
3. Dễ kiểm tra quyền tenant và field.
4. Dễ đặt giới hạn cho từng tham số.
5. Đơn giản hơn khi version và kiểm thử.
6. Không phụ thuộc built-in functions của runtime.

**Nguyên tắc ưu tiên:** Nếu tính năng chỉ cho chọn một vài điều kiện, dùng **typed API và builder hằng số**. Chỉ đưa expression parser vào khi thật sự có yêu cầu nghiệp vụ cho người dùng viết công thức.

## 6. Định nghĩa ngôn ngữ con trước khi chọn thư viện

Giả sử người dùng được phép tính điểm từ các biến đã biết. Một ngôn ngữ con có thể là:

```text
expression := sum
sum        := product (("+" | "-") product)*
product    := atom ("*" atom)*
atom       := INTEGER | VARIABLE | "(" expression ")"
VARIABLE   := "base" | "bonus" | "penalty"
INTEGER    := số nguyên trong giới hạn được công bố
```

Ngôn ngữ này cố ý **không có**:

- Call method/function bất kỳ.
- Truy cập property/subscript trên object.
- Tạo object, import module, reflection.
- Assignment và thay đổi state.
- Đọc file/network/DB hoặc dùng service.
- Loop/recursion do người dùng định nghĩa.
- Lũy thừa hoặc phép toán chưa có giới hạn chi phí.

Khi cần một chức năng khác, ví dụ `min(a,b)`, phải thêm nó như một phần **chính sách ngôn ngữ được review** với kiểu, số đối số, ngân sách và phép thử. Đừng dùng blacklist để chặn một vài tên method nguy hiểm trong ngôn ngữ tổng quát.

## 7. Tách parse, validate, bind và evaluate

Một kiến trúc an toàn:

```mermaid
flowchart LR
    A[Source] --> B[Length/token limits]
    B --> C[Parser thành AST]
    C --> D[AST node/operator allowlist]
    D --> E[Variables/functions allowlist]
    E --> F[Evaluate theo ngân sách]
    G[DTO thuộc quyền của principal] --> F
    F --> H[Typed bounded result]
```

**Parse:** Chuyển source thành AST, yêu cầu tiêu thụ toàn bộ input, không chấp nhận cú pháp thừa bị bỏ qua.

**Validate:** Chỉ nhận node, operator, name, literal thuộc chính sách; giới hạn độ sâu và số lượng. Mặc định từ chối node mới sau khi nâng parser.

**Bind:** Lấy giá trị có kiểu từ dữ liệu đã kiểm tra quyền. Không truyền raw ORM entity, request, config hay service vào evaluator.

**Evaluate:** Thực hiện đúng toán tử đã cho, giới hạn chi phí và kết quả trung gian. Không dùng parser như cái cớ để gọi `eval` hoặc compile source không tin cậy thành code tổng quát.

**Output:** Xác nhận kiểu, range, quyền công bố, sau đó serialize/encode đúng ngữ cảnh tiếp theo.

## 8. Spring SpEL: StandardEvaluationContext và SimpleEvaluationContext

**Spring Expression Language (SpEL)** được dùng trong Spring để biểu diễn điều kiện, truy cập thuộc tính và nhiều logic động.

### StandardEvaluationContext

`StandardEvaluationContext` hướng tới SpEL tổng quát. Theo cú pháp/phiên bản/cấu hình, engine có thể hỗ trợ property access, method invocation, type references, constructors, functions và bean resolution.

Nó rất hữu ích cho **mã/cấu hình được developer kiểm soát**. Nhưng nếu đưa raw expression từ client vào context chứa object đặc quyền, người dùng có thể điều khiển nhiều hơn tính năng được phép.

### SimpleEvaluationContext

`SimpleEvaluationContext` được Spring cung cấp cho **một subset** của SpEL, không hỗ trợ một số khả năng tổng quát như Java type references, constructors và bean references. Các builder cho phép chọn kiểu property access; tùy cấu hình cũng có thể cho bật instance methods.

**Quan trọng:** `SimpleEvaluationContext` là **context hạn chế hơn**, không phải sandbox tuyệt đối cho biểu thức tùy ý từ user. Vẫn cần kiểm soát source, thuộc tính trên root object, method được bật và ngân sách evaluation.

| Nhu cầu | Hướng thiết kế |
| --- | --- |
| Expression hằng số do developer viết | Dùng parser/context phù hợp, review mã |
| Người dùng chỉ chọn field | Map field key sang hằng số, không parse raw source |
| Công thức toán học hạn chế | DSL nhỏ và AST allowlist |
| Người dùng nhập toàn bộ SpEL | Xem như chức năng lập trình có risk cao; không dùng full context đặc quyền |
| Expression trong policy bảo mật | Chỉ cấu hình được quản lý qua quy trình quyền/review |

Không suy rằng config của một phiên bản Spring sẽ hoạt động y hệt trên phiên bản khác; cần kiểm thử runtime thực tế.

## 9. Ví dụ Java/Spring: context chỉ đọc và expression cố định

Một ví dụ khi server đọc property đã định nghĩa trên một DTO:

```java
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class ReportViewExample {
    public static final class ReportView {
        private final String displayName;

        public ReportView(String displayName) {
            this.displayName = displayName;
        }

        public String getDisplayName() {
            return displayName;
        }
    }

    public static String showName(ReportView view) {
        ExpressionParser parser = new SpelExpressionParser();

        EvaluationContext context = SimpleEvaluationContext
                .forReadOnlyDataBinding()
                .build();

        // Source cố định của ứng dụng, không lấy từ request.
        Expression expr = parser.parseExpression("displayName");

        return expr.getValue(context, view, String.class);
    }
}
```

**Lớp bảo vệ ở ví dụ này:**

1. Source `"displayName"` là hằng số được review.
2. Root `ReportView` chỉ chứa dữ liệu hiển thị.
3. Context được chọn để phục vụ đọc property, không cần khả năng đầy đủ của standard context.
4. Không chủ động cấp bean/service hoặc resolver quyền rộng.
5. Không dùng raw expression client để điều khiển code path.

Ví dụ này không tuyên bố `SimpleEvaluationContext` ngăn mọi biểu thức nguy hiểm trong mọi hoàn cảnh. Kiểm tra đúng **version, root object, property accessors và những khả năng được bật**.

## 10. SpEL: dùng allowlist field thay cho parse user expression

Không an toàn nếu endpoint chỉ cho chọn field mà lại làm:

```java
// KHÔNG NÊN: client quyết định toàn bộ cú pháp SpEL.
String source = request.getParameter("expression");
Object value = parser.parseExpression(source).getValue(context, view);
```

Hướng đơn giản hơn:

```java
import java.util.Map;

private static final Map<String, String> FIELD_EXPRESSIONS = Map.of(
    "name", "displayName"
);

public String readField(
        String requestedKey,
        ReportViewExample.ReportView view,
        ExpressionParser parser,
        EvaluationContext context) {

    String trustedSource = FIELD_EXPRESSIONS.get(requestedKey);
    if (trustedSource == null) {
        throw new IllegalArgumentException("Field không được hỗ trợ");
    }
    return parser.parseExpression(trustedSource)
            .getValue(context, view, String.class);
}
```

Hợp đồng này chỉ có một key `name`, nên trong ứng dụng thật dùng `view.getDisplayName()` trực tiếp có thể còn tốt hơn. Điểm quan trọng là **client chỉ chọn từ tập hằng số được viết bởi ứng dụng**, không tự tạo SpEL.

Không cho client tự thay cả `FIELD_EXPRESSIONS` qua một bảng cấu hình mà người dùng thường có quyền ghi. Khi một map chứa **source code của interpreter**, quyền quản lý map phải tương ứng với quyền cấu hình code.

## 11. Những thiết lập SpEL phải kiểm tra theo phiên bản

Trong Spring, ngoài loại evaluation context, cần review:

- **Property accessors:** engine đọc bean property, field, map hay custom accessor nào?
- **Method resolvers:** có bật lời gọi instance method, static method hoặc custom resolver không?
- **Type locator và constructor resolution:** expression có thể tham chiếu class hay tạo object không?
- **Bean resolver:** có truy cập dependency injection container hoặc service không?
- **Variables/functions:** ứng dụng đã đăng ký những value hoặc callable nào?
- **Type conversion:** có ép kiểu gây hiệu ứng hoặc chấp nhận dữ liệu mơ hồ không?
- **Auto-grow references/collections:** có tự tạo/mở rộng object hoặc collection không?
- **Compiler mode:** là tối ưu thực thi, không phải biện pháp phòng injection.
- **Expression length/complexity:** có giới hạn phù hợp trong phiên bản này hoặc tầng ứng dụng không?
- **Evaluation context root:** có lazy getter, nested graph hoặc object có quyền rộng không?

**Không giả định chỉ cần tắt một tính năng là xong.** Cần viết test xác nhận các cú pháp ngoài policy bị từ chối và side effect không xảy ra.

## 12. Python AST: ví dụ evaluator số học giới hạn

Python có `ast.parse(source, mode="eval")` để chuyển source thành AST **mà không thực thi code**. Nhưng nếu sau đó gọi `eval` hoặc `compile` trên source/AST mà không kiểm soát, bạn đã quay lại một interpreter tổng quát.

Bộ ví dụ sau:

- Chỉ cho ba tên biến `subtotal`, `discount`, `tax`.
- Chỉ chấp nhận integer và các phép `+`, `-`, `*`, dấu dương/âm một ngôi.
- Không cho call, attribute, indexing, assignment, exponent, division, list, comprehension.
- Giới hạn source length, node count, depth và độ lớn số.
- **Không gọi `eval`**: tự đi qua các node được duyệt.

```python
import ast

ALLOWED_VARIABLES = frozenset({"subtotal", "discount", "tax"})
MAX_SOURCE_LENGTH = 96
MAX_AST_NODES = 40
MAX_DEPTH = 12
MAX_ABS_VALUE = 1_000_000

class InvalidFormula(ValueError):
    pass

def checked_integer(value: object) -> int:
    if type(value) is not int or abs(value) > MAX_ABS_VALUE:
        raise InvalidFormula("Giá trị không hợp lệ")
    return value

def evaluate_formula(source: object, values: dict[str, int]) -> int:
    if not isinstance(source, str):
        raise InvalidFormula("Công thức phải là string")
    if not 1 <= len(source) <= MAX_SOURCE_LENGTH:
        raise InvalidFormula("Công thức quá dài hoặc rỗng")
    if not isinstance(values, dict):
        raise InvalidFormula("Context sai kiểu")
    if set(values) != ALLOWED_VARIABLES:
        raise InvalidFormula("Variables ngoài hợp đồng")

    safe_values = {
        key: checked_integer(value)
        for key, value in values.items()
    }

    try:
        tree = ast.parse(source, mode="eval")
    except (SyntaxError, ValueError, RecursionError):
        raise InvalidFormula("Cú pháp không hợp lệ") from None

    if sum(1 for _ in ast.walk(tree)) > MAX_AST_NODES:
        raise InvalidFormula("Biểu thức quá phức tạp")

    def visit(node: ast.AST, depth: int) -> int:
        if depth > MAX_DEPTH:
            raise InvalidFormula("Biểu thức quá sâu")

        if type(node) is ast.Expression:
            return visit(node.body, depth + 1)

        if type(node) is ast.Constant:
            return checked_integer(node.value)

        if type(node) is ast.Name:
            if node.id not in ALLOWED_VARIABLES:
                raise InvalidFormula("Biến không được phép")
            return safe_values[node.id]

        if type(node) is ast.UnaryOp:
            value = visit(node.operand, depth + 1)
            if type(node.op) is ast.UAdd:
                return checked_integer(+value)
            if type(node.op) is ast.USub:
                return checked_integer(-value)
            raise InvalidFormula("Unary operator không hỗ trợ")

        if type(node) is ast.BinOp:
            left = visit(node.left, depth + 1)
            right = visit(node.right, depth + 1)

            if type(node.op) is ast.Add:
                result = left + right
            elif type(node.op) is ast.Sub:
                result = left - right
            elif type(node.op) is ast.Mult:
                result = left * right
            else:
                raise InvalidFormula("Operator không hỗ trợ")

            return checked_integer(result)

        # Mọi node khác đều bị từ chối.
        raise InvalidFormula("Cú pháp không được phép")

    return visit(tree, 0)
```

Sử dụng với dữ liệu nghiệp vụ đã phân quyền:

```python
context = {
    "subtotal": 1000,
    "discount": 100,
    "tax": 50,
}
assert evaluate_formula(
    "subtotal - discount + tax",
    context,
) == 950
```

Ví dụ tập trung vào **mô hình parser/AST whitelist**, không phải khuyến nghị tự xây mọi expression engine. Với production cần review grammar, fuzzing, kiểm thử tải và chọn thư viện phù hợp. Nếu tính tiền thật, cần policy kiểu `Decimal`, rounding và scale rõ ràng thay vì dùng integer ví dụ một cách máy móc.

## 13. Vì sao AST validator phải default deny?

| Node | Ý nghĩa | Quyết định trong DSL số học |
| --- | --- | --- |
| `Expression` | Gốc | Cho phép |
| `Constant` | Hằng | Chỉ int có giới hạn |
| `Name` | Biến | Chỉ ba tên cố định |
| `BinOp` | Binary math | Chỉ Add/Sub/Mult |
| `UnaryOp` | Unary math | Chỉ UAdd/USub |
| `Call` | Gọi hàm | Từ chối |
| `Attribute` | Truy cập property | Từ chối |
| `Subscript` | Index/slice | Từ chối |
| `Lambda` | Hàm do user tạo | Từ chối |
| `ListComp` / `GeneratorExp` | Comprehension/iteration | Từ chối |
| `IfExp` | Conditional | Từ chối |
| `Compare` | So sánh | Chưa được phép |
| `NamedExpr` | Assignment expression | Từ chối |
| `Pow` | Exponentiation | Từ chối |

Một blacklist vài node được coi là nguy hiểm sẽ bỏ sót node khác, nhất là sau nâng version parser. **Tập node được hỗ trợ phải là một tập đóng theo yêu cầu nghiệp vụ**.

Nếu thêm phép chia, cần quy định chia cho zero, kiểu kết quả, rounding, precision và resource budget. Nếu thêm `min`, phải có bảng hàm được phê duyệt và giới hạn số arguments. Không chỉ thêm một nhánh evaluator rồi mặc nhiên mở một tính năng chưa test.

## 14. Pytest kiểm tra grammar, context và ngân sách

```python
import pytest

SAFE_CONTEXT = {
    "subtotal": 100,
    "discount": 20,
    "tax": 5,
}

@pytest.mark.parametrize("expression, expected", [
    ("subtotal - discount + tax", 85),
    ("(subtotal + tax) * 2", 210),
    ("-discount + subtotal", 80),
    ("subtotal - (discount + tax)", 75),
])
def test_allowed_arithmetic(expression, expected):
    assert evaluate_formula(expression, SAFE_CONTEXT) == expected

@pytest.mark.parametrize("expression", [
    "other_variable",
    "subtotal.attribute",
    "subtotal[0]",
    "abs(subtotal)",
    "[x for x in [1, 2]]",
    "2 ** 100",
    "subtotal / 2",
    "subtotal == 100",
    "subtotal if tax else discount",
    "{'x': 1}",
    "True",
])
def test_forbidden_nodes_are_rejected(expression):
    with pytest.raises(InvalidFormula):
        evaluate_formula(expression, SAFE_CONTEXT)

def test_large_result_is_rejected():
    with pytest.raises(InvalidFormula):
        evaluate_formula("1000000 * 1000000", SAFE_CONTEXT)

def test_bool_is_not_accepted_as_integer():
    bad = dict(SAFE_CONTEXT)
    bad["tax"] = True
    with pytest.raises(InvalidFormula):
        evaluate_formula("subtotal + tax", bad)

def test_source_length_is_limited():
    with pytest.raises(InvalidFormula):
        evaluate_formula("1" * 97, SAFE_CONTEXT)

def test_unapproved_variable_cannot_enter_context():
    bad = dict(SAFE_CONTEXT)
    bad["service"] = object()
    with pytest.raises(InvalidFormula):
        evaluate_formula("subtotal", bad)
```

Các test chứng minh parser/evaluator **không mở ngoài grammar đã định nghĩa**, nhưng chúng chưa chứng minh quyền dữ liệu của source context. Cần integration test với đối tượng/tenant và engine thật.

## 15. JEXL, OGNL, MVEL: không dùng một cấu hình cho mọi engine

**Apache Commons JEXL**, **OGNL** và **MVEL** là các expression technologies trong hệ Java. Mỗi engine có các cơ chế và mức hỗ trợ khác nhau cho:

- Property/method access.
- Variables, function namespace và custom resolvers.
- Class/type references, constructors hoặc static members.
- Object accessors, indexing, coercion.
- Custom scripts, loops hoặc biểu thức phức tạp.
- Sandbox/permissions và runtime options.

Khi nhận expression source do người dùng tạo:

1. Xác định **engine và phiên bản thật**.
2. Tìm **capability chính xác cần dùng**, rồi disable phần còn lại qua cơ chế được hỗ trợ.
3. Đừng expose full Java service graph, dependency injection context hoặc secrets.
4. Chỉ đăng ký helpers thuần và data-only variables.
5. Hạn chế method invocation, reflection, type/class resolution và I/O.
6. Đặt ngân sách parse/evaluation ở tầng phù hợp.
7. Test cả những cú pháp **không được chạy** và side effects tương ứng.
8. Nếu không có cách giới hạn ngôn ngữ đáng tin cậy, dùng DSL khác hoặc isolation.

**Tên “sandbox” trong tài liệu không đủ là bảo đảm.** Engine có thể thay đổi behavior hoặc bổ sung cú pháp ở phiên bản mới; cập nhật dependency phải đi cùng regression testing.

## 16. JavaScript: eval và Function constructor không phải DSL

```javascript
// KHÔNG AN TOÀN: source từ client được chạy như JS.
const result = eval(request.body.expression);
```

```javascript
// Cũng không an toàn nếu source không tin cậy.
const evaluator = new Function("context", request.body.expression);
const value = evaluator(context);
```

`new Function` vẫn biên dịch JavaScript source. Việc giới hạn một tham số `context` không chứng minh code không thể tiếp cận khả năng khác.

Hướng an toàn hơn:

- Nhận dữ liệu có cấu trúc theo schema.
- Dùng parser dành cho grammar con và evaluator có AST allowlist.
- Không dùng `eval`, `new Function` hoặc dynamic module import với source client.
- Không đưa function, network client, file system hoặc service đặc quyền vào context.
- Nếu tính năng thật sự là chạy JavaScript của người dùng, thiết kế một hệ thống chạy mã riêng với isolation/capabilities và quota.

Ví dụ hợp đồng đơn giản:

```json
{
  "operation": "add",
  "left": 40,
  "right": 2
}
```

```javascript
function calculate(input) {
  if (
    !input ||
    input.operation !== "add" ||
    !Number.isSafeInteger(input.left) ||
    !Number.isSafeInteger(input.right)
  ) {
    throw new Error("Input không hợp lệ");
  }

  const result = input.left + input.right;
  if (!Number.isSafeInteger(result)) {
    throw new Error("Kết quả ngoài giới hạn");
  }
  return result;
}
```

API trên không cho user viết expression source tùy ý, nên không có nhu cầu sử dụng JavaScript evaluator tổng quát.

## 17. Variable binding: giá trị không được biến thành source

Một expression cố định:

```text
subtotal - discount + tax
```

nên nhận các giá trị đã được kiểm tra qua biến trong evaluation context.

Sai:

```python
# KHÔNG NÊN: dữ liệu trở thành cú pháp expression.
source = "subtotal + " + request_json["taxExpression"]
```

Đúng về nguyên tắc:

```python
source = "subtotal - discount + tax"  # Source được duyệt.
values = {
    "subtotal": subtotal_from_authorized_data,
    "discount": discount_from_authorized_policy,
    "tax": tax_from_authorized_data,
}
result = evaluate_formula(source, values)
```

Variable binding bảo vệ **ranh giới value/source**, nhưng không tự hạn chế các capability mà chính source có thể gọi. Nếu engine cho expression reference class, method hoặc bean, source vẫn cần được kiểm soát.

**Phân biệt:** Tên biến thuộc allowlist; giá trị biến có kiểu và quyền riêng; output cũng phải được kiểm tra theo sink tiếp theo.

## 18. Evaluation context: hạn chế dữ liệu và quyền thực thi

Một context có rất ít key vẫn có thể chứa capability quá mạnh:

```java
// KHÔNG NÊN cấp service quyền rộng vào context user expression.
context.setVariable("service", privilegedService);
```

Hoặc:

```python
context = {
    "request": request,
    "session": session,
    "db": db_session,
    "settings": app_secrets,
    "service": internal_service,
}
```

Khi engine cho property/method access, một biểu thức có thể dùng những khả năng không hề liên quan đến nghiệp vụ tính toán.

Context tốt hơn chứa dữ liệu đơn giản đã kiểm tra quyền:

```json
{
  "subtotal": 100,
  "discount": 20,
  "tax": 5
}
```

**Data-only context** cần đáp ứng:

1. Chỉ có tên biến đã được định nghĩa trong grammar/contract.
2. Giá trị là scalar hoặc DTO hẹp; không phải object quyền rộng.
3. Không có request, session, ORM entity, database handle, service, logger, config hoặc module.
4. Không có lazy-loaded relationship hay getter làm I/O không mong đợi.
5. Dữ liệu đã được lọc theo tenant, principal, object và field permission.
6. Không có helper/global/resolver ngầm cho phép mở capability ngoài mục đích.

**Giảm context không phải sandbox**. Nếu engine có built-in functions truy cập class, filesystem hoặc tài nguyên, các con đường đó vẫn cần được loại bỏ hoặc giới hạn riêng.

## 19. Property access có thể gọi code: getter không luôn thuần

Trong một expression language, truy cập thuộc tính như:

```text
order.customer.balance
```

có thể được thực hiện qua:

- Map/dictionary lookup.
- Java getter hoặc reflection.
- Python property/descriptor.
- Proxy object.
- ORM lazy-loading.
- Custom property accessor do ứng dụng đăng ký.

Vì vậy, **cú pháp chỉ đọc chưa chắc có tác động chỉ đọc**. Một getter có thể truy vấn database, gọi network, tải một collection lớn hoặc làm thay đổi trạng thái theo implementation.

Các câu hỏi khi review:

- Có cần cho phép property chaining không, hay biến scalar là đủ?
- Nested depth có giới hạn không?
- Có property accessor đặc biệt tự tìm method hay bean theo tên không?
- Các object trong context có getter/lazy relationship truy cập dữ liệu ngoài tenant?
- Có thể đưa giá trị cần thiết vào DTO trước khi chạy expression không?
- Có phương thức nào được engine gọi thông qua conversion hoặc overloaded operators?

**Hướng ưu tiên:** Thực hiện data fetching và authorization trong service; expression engine chỉ tính toán trên giá trị đã được chuẩn hóa.

## 20. Functions/helpers: registry đóng và tham số có kiểu

Một DSL đôi khi cần các hàm như `min`, `max` hoặc `clamp`. Hãy định nghĩa mỗi hàm như một phần **giao diện công khai của ngôn ngữ con**.

Với mỗi function cần xét:

- Tên được phép và arity/số lượng tham số.
- Kiểu, khoảng giá trị và conversion.
- Tính thuần: không làm thay đổi state hoặc gọi I/O.
- Chi phí thực thi theo input.
- Kết quả là dữ liệu nguyên thủy hay object mang thêm capability?
- Có phải hàm nào đó được gọi lặp quá nhiều lần hay không?
- Có thể sử dụng dữ liệu ngoài quyền không?

| Function | Có phù hợp với DSL số học thông thường? | Lý do |
| --- | --- | --- |
| `min(a,b)` / `max(a,b)` trên số đã giới hạn | Có thể | Thuần, ít chi phí |
| `clamp(value, low, high)` | Có thể | Rõ domain và kiểu |
| `round(decimal, scale)` | Có điều kiện | Phải định nghĩa precision/rounding |
| `currentUser()` trả principal object | Không nên | Expose graph dữ liệu/quyền |
| `queryDatabase(query)` | Không | Data access đặc quyền |
| `httpGet(url)` | Không | Network/SSRF |
| `readFile(path)` | Không | Filesystem |
| `callMethod(name, args)` | Không | Dynamic invocation |
| `evaluateAgain(source)` | Không | Chuyển sang interpreter mới |
| `renderTemplate(source)` | Không | Tạo template injection sink |

Không chỉ kiểm tra function name bắt đầu bằng chữ cái hoặc thuộc namespace trông vô hại. **Registry phải nêu rõ callable và ý nghĩa**, sau đó hạn chế arguments và quyền tương ứng.

## 21. Class, type, constructor, bean và reflection

Một số expression engines có thể, tùy cấu hình, cung cấp các khả năng:

- Tham chiếu tới Java class/type hoặc static member.
- Tạo object qua constructor.
- Truy cập Spring bean hoặc dependency injection container.
- Gọi method qua reflection.
- Import module hoặc function namespace.
- Sử dụng custom resolver, type converter hoặc getter với side effect.

Những khả năng này hữu ích trong cấu hình **do developer/admin đặc quyền tin cậy**, nhưng thường không có lý do để tồn tại trong một formula/filter do người dùng thường nhập.

Khi cấu hình:

1. Không expose `ApplicationContext`, `BeanFactory` hoặc service locator cho expression của user thường.
2. Tắt hoặc giới hạn type reference, constructor và static member nếu engine hỗ trợ.
3. Không dùng method resolver cho phép gọi tùy ý.
4. Hạn chế property accessors và kiểm tra nested graph.
5. Tách evaluator của **trusted configuration** khỏi evaluator cho **user-authored expressions**.
6. Viết test riêng cho từng nhóm capability bị cấm theo **engine/version thật**.

Một blacklist tên class/method rất dễ thiếu; một allowlist grammar nhỏ đáng tin hơn là cố duy trì danh sách mọi hành động nguy hiểm của một runtime lớn.

## 22. Resource exhaustion: cả parser và evaluator đều cần giới hạn

Expression không cần gọi hệ điều hành mới gây DoS. Một biểu thức ngắn có thể tạo ra phép tính lớn; một expression dài hoặc nested sâu có thể tiêu tốn CPU/bộ nhớ khi parse.

### Giới hạn tại parse-time

- Kích thước source theo byte hoặc ký tự, thống nhất với encoding.
- Số token/node.
- Độ sâu parentheses/AST.
- Độ dài literal.
- Số tham chiếu biến/hàm.
- Rate limit số lần compile expression.
- Kích thước/tuổi của compiled-AST cache.

### Giới hạn tại evaluation-time

- Số phép toán hoặc số bước.
- Giá trị trung gian, precision/scale và output range.
- Số phần tử collection; số lần lặp/hàm gọi.
- Timeout và cơ chế hủy thực sự.
- Memory, CPU, disk, số job đồng thời.
- Network/file/DB I/O nếu engine có helper tương ứng.
- Concurrency/rate limit theo principal/tenant.

**Một timeout ở HTTP request không nhất thiết dừng ngay công việc CPU-bound đồng bộ**. Khi bắt buộc đánh giá expression không tin cậy với ngôn ngữ mạnh, có thể cần process isolation/OS quotas và cơ chế terminate riêng.

Ví dụ trong DSL `evaluate_formula`, lũy thừa bị cấm hoàn toàn; nếu sau này muốn hỗ trợ, cần dự đoán chi phí trước khi tính chứ không chỉ dựa trên độ dài source. Tương tự regex, collection transformation hoặc truy vấn DB trong helper cần hạn mức riêng.

## 23. Parse error, type error và rò rỉ thông tin

Expression parser có thể trả lỗi chứa:

- Tên class, method, bean hoặc property.
- Stack trace và thông tin implementation.
- Một phần source có dữ liệu nhạy cảm.
- Đường dẫn file hoặc module.
- Tên biến nội bộ và cấu trúc object.
- Chi tiết type conversion hoặc resource resolution.

Public API nên trả mã lỗi ổn định và thông điệp theo hợp đồng:

```json
{
  "error": {
    "code": "INVALID_EXPRESSION",
    "message": "Biểu thức không thuộc cú pháp được hỗ trợ.",
    "requestId": "req-8d31"
  }
}
```

Với lỗi hệ thống bất ngờ:

```json
{
  "error": {
    "code": "EXPRESSION_PROCESSING_FAILED",
    "message": "Không thể xử lý biểu thức.",
    "requestId": "req-8d31"
  }
}
```

Cần phân biệt lỗi **schema/syntax của client** với lỗi của evaluator/service. Không trả nguyên parser exception hoặc context; hạn chế log raw expression nếu có dữ liệu riêng, secret hoặc tham số không nên lưu.

**Ẩn thông báo lỗi không phải cách khắc phục expression injection.** Một biểu thức ngoài policy có thể thành công và tạo side effect mà không có exception.

## 24. Authorization và multi-tenant data

Giả sử người dùng tenant A gửi rule tính giá cho đơn hàng:

```text
subtotal - discount + tax
```

Nếu server truy xuất order trước khi kiểm tra tenant, expression có thể tính trên thông tin của tenant B ngay cả khi grammar hoàn toàn an toàn.

Anti-pattern:

```python
# Sai quyền nếu get_order không ràng buộc principal/tenant.
order = repository.get_order(request_json["orderId"])
values = {
    "subtotal": order.subtotal,
    "discount": order.discount,
    "tax": order.tax,
}
result = evaluate_formula(request_json["formula"], values)
```

Hướng đúng:

```python
order = repository.get_order_for_tenant(
    request_json["orderId"],
    principal.tenant_id,
)
if order is None:
    raise LookupError("Không có đơn hàng được phép")

values = {
    "subtotal": order.subtotal,
    "discount": order.discount,
    "tax": order.tax,
}
result = evaluate_formula(approved_formula, values)
```

**Grammar allowlist không thay authorization.** Mỗi biến/field phải thuộc đúng phạm vi được phép. Nếu một DSL cho user chọn tên field, danh sách field được phép phải căn cứ **quyền đọc và nghiệp vụ**, không tự mở toàn bộ schema dữ liệu.

Tầng service/repository nên áp dụng tenant scope để giảm nguy cơ một evaluator được gọi từ worker, API hoặc AI tool mà bỏ qua bước kiểm tra ở controller.

## 25. Second-order expression injection qua saved rules

Lỗ hổng có thể không nằm ở bước lưu expression mà ở lúc worker dùng lại:

```text
Client tạo rule qua API
        ↓
Database lưu biểu thức
        ↓
Background worker đọc rule sau nhiều giờ
        ↓
Engine tổng quát với service account quyền cao
        ↓
Đánh giá biểu thức như code/cú pháp
```

Đây là **second-order injection**. Biểu thức đã nằm trong DB không tự trở thành trusted code.

Biện pháp:

1. Lưu DSL có schema hoặc AST đã được duyệt, kèm **grammar version**.
2. Validate lại tại thời điểm thực thi; đặc biệt sau khi nâng engine.
3. Gắn rule với principal/tenant được quản lý đáng tin, không tin các trường `isAdmin` hoặc `tenantId` tự do.
4. Kiểm tra quyền hiện tại: quyền bị thu hồi cần có hành vi rõ ràng.
5. Bảo đảm evaluation context của worker là data-only và scope theo đúng job.
6. Giới hạn số lần chạy, retry, time/resource và idempotency.
7. Audit rule changes, approval, activation và kết quả.

Nếu rule có thể kích hoạt hành động ghi dữ liệu, tốt hơn nên phân biệt **phần điều kiện (expression)** với **phần hành động (operation API được phân quyền)**. Đừng cho expression trực tiếp gọi bất kỳ method có side effect nào.

## 26. Biểu thức trong template, policy, workflow và AI tool

Expression language có thể xuất hiện gián tiếp trong nhiều hệ thống:

| Sink | Nguy cơ | Nguyên tắc |
| --- | --- | --- |
| Server-side template | Source do user thành mã template | Template cố định, context hẹp, output encoding |
| Workflow rule | User expression quyết định side effect | DSL, tách điều kiện và action được quyền |
| Filter/search | Raw expression đi vào query engine | Typed query builder và field allowlist |
| Security policy | Admin expression điều khiển quyền | Quản trị config đặc quyền, version, review, audit |
| Report builder | Expression tham chiếu dữ liệu nhạy cảm | Biến đã project và field authorization |
| Background job | Stored expression chạy với service account | Validate lại, giới hạn capabilities |
| AI tool | Prompt/tài liệu gợi ý rule ngoài quyền | Tool schema và authorization phía server |

Một biểu thức giống syntax template hoặc expression language có thể hợp lệ trong engine này nhưng là dữ liệu trong engine khác. **Không dùng một bộ escape chung** cho SQL, XPath, SpEL, template, shell hay prompt.

Với AI tool, thay vì nhận một input `expression` tự do để tool chạy dưới quyền service, hãy ưu tiên tool schema nhận operation, operands và resource ID có kiểu. Server quyết định expression/handler được hỗ trợ và kiểm tra quyền độc lập với prompt.

## 27. External resources, URL, file và SSRF

Một số engine/extension có thể đọc tài nguyên hoặc gọi helper truy cập bên ngoài. Khi user expression điều khiển URL/path, rủi ro có thể trở thành **SSRF hoặc đọc file ngoài ý định**, dù expression có syntax hợp lệ.

Bảo vệ:

- Không đăng ký `httpGet`, `readFile`, `loadModule` hoặc `queryDatabase` cho rule thường.
- Không cho expression tự chọn bean, module, class hoặc template path.
- Nếu nghiệp vụ buộc gọi dịch vụ ngoài, tạo API riêng nhận **endpoint/resource key** đã phê duyệt.
- Kiểm soát scheme, host, DNS, redirect, egress, file root, symlink, quota và credential theo threat model.
- Không đưa network client, file handle hoặc service credential vào evaluation context.

**Parser config và resource policy là hai lớp riêng.** Một grammar nhỏ vẫn nguy hiểm nếu function duy nhất được phép có quyền truy cập toàn hệ thống.

## 28. Logging, caching và compiled expressions

Ứng dụng có thể cache AST hoặc compiled expression để tăng hiệu năng. Một số nguy cơ:

- Cache key không chứa grammar version hoặc engine options.
- AST/compiled object giữ tham chiếu tới principal, service hoặc dữ liệu tenant.
- Cache result của tenant A được phục vụ cho tenant B.
- Rule không hợp lệ được cache trước validation.
- Khi thay đổi quyền/feature flag, cache hit bỏ qua authorization.
- Nhiều biểu thức khác nhau làm cache tăng bộ nhớ không giới hạn.

Hướng thiết kế:

1. Chỉ cache **biểu thức đã được validate**.
2. Cache AST không chứa dữ liệu riêng khi có thể.
3. Gắn key với grammar/policy version.
4. Đặt giới hạn size/TTL và chi phí compile.
5. Bind variables mỗi lần chạy từ ngữ cảnh đã phân quyền.
6. Không bỏ qua authorization nhờ cache.
7. Kiểm tra cache khi nâng engine hoặc mở tính năng expression mới.

Log nên ghi mã sự kiện, rule ID, version, principal/tenant theo policy, thời lượng và loại lỗi; tránh log full evaluation context hay secret.

## 29. Ma trận kiểm thử expression parser config

| Input/tình huống | Mục tiêu | Kết quả mong đợi |
| --- | --- | --- |
| `subtotal + tax` | Toán tử hợp lệ | Tính đúng |
| `subtotal - discount` | Biến trong allowlist | Tính đúng |
| `unknownVariable` | Biến không cho phép | Từ chối |
| `subtotal.attribute` | Property access | Từ chối trong DSL số học |
| `subtotal[0]` | Subscript | Từ chối |
| `abs(subtotal)` | Function call | Từ chối nếu không có trong DSL |
| `2 ** 100` | Exponent không phép | Từ chối |
| `subtotal / 2` | Division chưa hỗ trợ | Từ chối |
| `True` hoặc `None` | Literal sai kiểu | Từ chối |
| `1000000 * 1000000` | Kết quả trung gian quá lớn | Từ chối |
| Expression hàng nghìn ký tự | Source length | Từ chối trước parse |
| Nesting rất sâu | Parser depth | Từ chối an toàn |
| Context chứa `service` | Data-only policy | Từ chối |
| Dữ liệu tenant khác | Authorization | Không được đọc/tính |
| Type/bean/method reference trong SpEL | Capability | Không được thực hiện trong cấu hình giới hạn |
| Saved expression trong DB | Second-order | Validate lại tại sink |
| Helper đọc file/network | Capability audit | Không đăng ký |
| Parser error | Information leakage | Không lộ class/secret/stack |
| Cache expression nhiều tenant | Cache isolation | Không trộn data và quyền |
| Concurrency cao | Resource controls | Không vượt quota |
| Engine upgrade | Regression | Không mở grammar/capability ngoài ý định |
| AI gửi expression ngoài allowlist | Tool policy | Bị từ chối phía server |

### Xác minh việc từ chối không tạo side effect

Một test chỉ assert lỗi parse chưa đủ nếu engine đã thực hiện hành động trong quá trình evaluation. Dùng mock/fake/spies trong môi trường kiểm thử để xác nhận **file, network, database và mutable state không bị truy cập** khi expression bị từ chối.

## 30. Integration test với engine và phiên bản thật

Khi sử dụng SpEL, JEXL, OGNL, MVEL hoặc engine thứ ba:

1. Chạy test trên **phiên bản thực tế** và cấu hình giống production.
2. Kiểm tra cú pháp được phép, kiểu và range của kết quả.
3. Kiểm tra method/type/bean resolution không vượt policy.
4. Dùng root object có getter nhạy cảm trong fixture để quan sát khả năng property access.
5. Audit custom functions, resolvers, globals, type conversions và extension.
6. Kiểm tra source lớn, nested sâu, chi phí runtime và cancellation.
7. Kiểm tra phân quyền tenant/field và side effects.
8. Kiểm tra lỗi API, APM, log và background jobs.
9. Kiểm tra cache và concurrent evaluation.
10. Chạy regression khi thêm operator/function hoặc upgrade dependency.

**Không coi unit test với parser mock là bằng chứng đủ**. Mock không nhất thiết mô phỏng engine built-ins, reflection, expression coercion và runtime behavior.

## 31. Những ngộ nhận thường gặp

| Ngộ nhận | Cách hiểu đúng |
| --- | --- |
| "Parse được là an toàn." | Parser kiểm tra syntax, không xác nhận policy/capabilities. |
| "Chặn dấu nháy là đủ." | Expression còn có property, method, function, type và AST. |
| "`SimpleEvaluationContext` là sandbox tuyệt đối." | Nó giảm capability SpEL, nhưng không thay source policy và tests. |
| "Tắt compiler mode chặn injection." | Optimization/compilation mode không phải security boundary. |
| "Không dùng `eval` thì hết expression injection." | Các expression engines khác vẫn là interpreter. |
| "Context có ít key thì chắc chắn an toàn." | Một key có thể chứa admin service. |
| "Property access chỉ đọc." | Getter/ORM proxy có thể làm I/O hoặc side effect. |
| "Blacklist method/class nguy hiểm là đủ." | Cần grammar/capability allowlist. |
| "Variable binding đã giải quyết mọi expression injection." | Value tách source nhưng source vẫn có quyền riêng. |
| "Expression ngắn không thể gây DoS." | Exponent, recursion, regex, helper có thể rất đắt. |
| "Regex đủ để validate toàn ngôn ngữ." | Cần parse/AST để xử lý cấu trúc lồng nhau. |
| "Biểu thức trong DB đã đáng tin." | Có second-order injection tại worker. |
| "Authorization viết trong expression là đủ." | Quyền phải được kiểm tra trước khi cấp dữ liệu/capability. |
| "Timeout HTTP luôn hủy evaluator." | Công việc CPU-bound có thể vẫn chạy. |
| "Ẩn stack trace là sửa injection." | Một expression ngoài quyền có thể chạy thành công. |

## 32. Tình huống tổng hợp: hệ rule tính điểm ưu đãi

Một nền tảng cần cho người dùng có quyền quản lý khuyến mại tạo công thức tính điểm, nhưng không cho họ gọi service hoặc đọc dữ liệu khác tenant.

### Hợp đồng

```json
{
  "ruleId": "score-2026",
  "formula": "subtotal - discount + tax",
  "scope": "current-tenant"
}
```

### Thiết kế phòng vệ

1. **AuthN/AuthZ:** Kiểm tra quyền tạo và kích hoạt rule; tách tác giả khỏi người duyệt khi có tác động tài chính lớn.
2. **Grammar:** Chỉ phép số học cần thiết; không method/constructor/reflection/file/network.
3. **Parser:** Giới hạn source length, AST nodes và depth.
4. **AST validation:** Allowlist mọi node, operator, variable; default deny.
5. **Context:** Chỉ `subtotal`, `discount`, `tax` đúng kiểu và giới hạn.
6. **Data scope:** Lấy từ đơn hàng thuộc principal/tenant, kiểm tra quyền trước khi bind.
7. **Evaluator:** Không dùng `eval`, kiểm tra intermediate result và budget.
8. **Storage:** Rule có owner, grammar version, approval status, audit.
9. **Worker:** Validate lại source và policy trước khi chạy.
10. **Quotas:** Rate limit, concurrency, timeout và memory budget theo tenant.
11. **Output:** Kết quả typed, không lộ raw exception/secret.
12. **Tests:** Grammar, denied capabilities, cross-tenant, cache, concurrency và regression khi upgrade.

```mermaid
flowchart LR
    A[User formula] --> B[Permission + input schema]
    B --> C[Parse + AST allowlist]
    C --> D[Store versioned rule]
    D --> E[Worker revalidate]
    F[Authorized tenant order] --> G[Data-only values]
    E --> H[Bounded evaluator]
    G --> H
    H --> I[Typed result + audit]
```

Vì nghiệp vụ chỉ cần toán học giới hạn, một DSL nhỏ thường dễ chứng minh an toàn hơn việc mở toàn bộ SpEL, JEXL hay JavaScript cho expression từ người dùng.

## 33. Checklist review Expression parser config

- [ ] Expression source đến từ đâu; ai được quyền tạo/sửa/kích hoạt nó?
- [ ] Có thể thay raw expression bằng typed API không?
- [ ] Đã đặc tả grammar và **allowlist AST nodes/operators/functions** chưa?
- [ ] Parser có tiêu thụ toàn bộ source và từ chối cú pháp thừa không?
- [ ] Node chưa biết có bị mặc định từ chối không?
- [ ] Có giới hạn source length, token/node count, literal size và depth không?
- [ ] Variables có tên/kiểu giới hạn và được bind như dữ liệu không?
- [ ] Context có data-only DTO, tránh request/session/DB/service/secret không?
- [ ] Các property accessors/getters có thể truy cập dữ liệu ngoài quyền không?
- [ ] Method invocation, class/type refs, constructor và bean resolution có bị chặn/giới hạn không?
- [ ] Function/helper registry có thật sự chỉ chứa callable thuần được duyệt không?
- [ ] Có giới hạn intermediate values, execution steps, timeout và tài nguyên không?
- [ ] Có tránh `eval`, `exec` và `new Function` với source từ user không?
- [ ] Với SpEL, đã review cả parser options và evaluation context theo version chưa?
- [ ] Với JEXL/OGNL/MVEL, đã test engine và sandbox/permissions thực tế chưa?
- [ ] Tenant, owner, field và operation authorization có được kiểm tra **trước evaluation** không?
- [ ] Có tránh external file/network/DB access từ expression không?
- [ ] Saved rules có được validate lại khi worker chạy không?
- [ ] Cache compiled expressions và data có tách policy/tenant/version không?
- [ ] Error response/log/APM có che raw context, class, stack và secrets không?
- [ ] Có unit test, integration test, fuzzing và regression khi thêm syntax hoặc nâng version không?
- [ ] AI tool có áp schema và quyền độc lập với nội dung prompt không?

## 34. Ghi nhớ

**Expression parser config** là quá trình xác định **ngôn ngữ nào được phép diễn giải, biến/hàm nào được dùng và capability nào evaluator có quyền thực thi**. Nó không đơn giản là một tùy chọn "safe" hay một hàm escape dấu nháy.

Nếu nghiệp vụ chỉ cần lọc theo field hoặc tính toán hạn chế, hãy ưu tiên **typed API hoặc DSL với AST allowlist**. Với SpEL/JEXL/OGNL/MVEL, cần kiểm soát expression source, grammar, evaluation context, method/property/type/bean resolution, functions, dữ liệu, quyền và ngân sách tài nguyên. `SimpleEvaluationContext` hữu ích khi cần một subset của SpEL, nhưng **không phải sandbox tuyệt đối cho expression tùy ý**.

**Bất biến quan trọng:** Nguồn không tin cậy chỉ được cung cấp **giá trị hoặc ngôn ngữ con đã phê duyệt**; nó không được tự nâng cấp thành **cú pháp, quyền truy cập hay năng lực thực thi mới** của expression engine.
