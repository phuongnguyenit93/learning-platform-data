# Template expression: kiểm soát biểu thức trong template để chống Expression Injection

> **Chương:** Expression injection  
> **Module:** `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`  
> **Đề bài:** Template expression — biểu thức trong template engine, cách giữ dữ liệu ngoài ở vai trò dữ liệu thay vì nguồn expression, và kiểm soát quyền khi render/evaluate.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **template expression**, phân biệt cú pháp biểu thức, giá trị và context được engine đánh giá.
2. Nhận biết **expression injection** và **server-side template injection (SSTI)** khi input chưa tin cậy bị đưa vào template/expression source.
3. Viết code đúng với Python **Jinja2**, Java **Thymeleaf + SpEL** và JavaScript **Handlebars**, dựa trên template cố định và named variables.
4. Phân biệt đánh giá expression với hiển thị dữ liệu, và nhận diện rủi ro từ object, helper, method, bean và extension functions.
5. Tránh **double evaluation**, preprocessing, expression string do client chọn và cấu hình biểu thức được lưu rồi thực thi sau.
6. Thiết kế lựa chọn field/operation thông qua schema, enum, allowlist hoặc một DSL có AST giới hạn.
7. Kết hợp **output encoding theo ngữ cảnh**, object-level authorization, quota và kiểm thử đầu cuối.
8. Biết vì sao sandbox của template/expression engine không mặc nhiên tương đương sandbox bảo mật để chạy mã người dùng.

## 1. Template expression là gì?

Một template là bản mẫu tạo HTML, email hoặc tài liệu từ **cấu trúc cố định** và **dữ liệu**. Expression là thành phần cú pháp để engine truy cập biến, tính toán, thực hiện điều kiện hoặc dùng các helper đã được cấu hình.

Ví dụ Jinja2:

```html
<h1>Chào {{ customer_name }}</h1>
<p>Mã hóa đơn: {{ invoice.code }}</p>
<p>Trạng thái: {{ invoice.status_text }}</p>
```

Ở đây `{{ customer_name }}` là template expression. Nó không đơn giản là phép tìm–thay chuỗi không có ngữ nghĩa: engine phân tích tên biến và có thể truy cập thuộc tính trong context.

Một template Thymeleaf trong ứng dụng Spring:

```html
<h1 th:text="${customer.displayName}">Khách hàng</h1>
<span th:text="${invoice.totalText}">Tổng tiền</span>
```

Cú pháp gốc của Thymeleaf ở đây dùng dấu dollar + ngoặc nhọn (`${...}`); trong môi trường tích hợp Spring, expression liên quan có thể được xử lý bởi **Spring Expression Language (SpEL)**. Trong những cấu hình Thymeleaf khác, engine có thể dùng OGNL; không nên coi SpEL và OGNL là cùng một cú pháp hay cùng một tập capability.

### Những ranh giới khác nhau

| Thành phần | Ví dụ | Kiểm soát phù hợp |
|---|---|---|
| Template source | `<p>{{ name }}</p>` | Do ứng dụng phát hành, không lấy raw từ client. |
| Expression syntax | `{{ name }}`, `${profile.name}` | Do developer hoặc DSL giới hạn quyết định. |
| Tên biến/property | `name`, `profile.name` | Tên cố định/allowlist trong view model. |
| Giá trị dữ liệu | `"Mai"`, `"{{ 7 * 7 }}"` | Có thể do client gửi; phải giữ là data. |
| Context của evaluator | Object, map, helper, bean, function | Chỉ cung cấp capability cần thiết. |
| Output | HTML/email/JSON sau render | Encode đúng sink và kiểm tra quyền. |

**Bất biến chính:** giá trị của `name` thay đổi thì chỉ **giá trị được hiển thị** thay đổi; cấu trúc template và biểu thức mà engine phân tích không được thay đổi.

## 2. Cơ chế expression injection

Một ứng dụng thông thường cho phép người dùng nhập tên khách hàng. Nếu dùng template có tên biến cố định:

```python
template = env.get_template("welcome.html")
html = template.render(customer_name=raw_customer_name)
```

`raw_customer_name` được truyền như một giá trị, **không được compile thành template source**.

Ngược lại, nếu lập trình viên nối chuỗi input vào nguồn template:

```python
# KHÔNG AN TOÀN: dữ liệu tham gia tạo source của template.
source = "<h1>Xin chào " + raw_customer_name + "</h1>"
html = env.from_string(source).render()
```

Khi đó engine được yêu cầu phân tích văn bản có nguồn gốc client như template syntax. Một chuỗi trông như Jinja expression có thể được đánh giá thay vì hiển thị như dữ liệu.

### Minh họa ranh giới

```text
Giá trị nhập:       {{ 7 * 7 }}
Bind như string:    {{ 7 * 7 }}  (chỉ là văn bản)
Compile như source: engine có thể đánh giá thành 49
```

Đây là phép thử khái niệm dùng trong môi trường được phép; hành vi thực tế phụ thuộc engine, phiên bản, cấu hình và ngôn ngữ biểu thức. Không suy luận một payload minh họa hoạt động giống nhau trên mọi engine.

### Mô hình luồng dữ liệu

```mermaid
flowchart TD
    A["Client / file / DB / webhook"] --> B["Parse + validation"]
    B --> C{"Dữ liệu dùng ở đâu?"}
    C -->|Compile expression/template source| D["Expression parser"]
    D --> E["Có thể gọi helper, method, truy cập object"]
    E --> F["Rủi ro lộ dữ liệu/side effect/DoS"]
    C -->|Bind làm giá trị| G["Template cố định từ server"]
    G --> H["Render + contextual encoding"]
    H --> I["Chỉ trả dữ liệu được phép"]
```

**Điểm sai không phải sự tồn tại của biểu thức trong template.** Điểm sai là đã cho nguồn chưa tin cậy quyết định **cú pháp biểu thức được thực thi** hoặc cấp các capability ngoài nhu cầu hiển thị.

## 3. Expression injection, SSTI và XSS khác nhau ở đâu?

| Kiểu vấn đề | Bộ diễn giải bị tác động | Biện pháp chính |
|---|---|---|
| Expression injection | SpEL, OGNL, Jinja expression, EL, MVEL hoặc rule engine | Không evaluate raw input; expression cố định/AST giới hạn. |
| SSTI | Template parser/evaluator phía server | Template source đáng tin, data binding, giới hạn context. |
| Code injection | Interpreter/compiler chạy source code | Không chạy input qua `eval`/`exec`, cô lập nếu cần. |
| XSS | HTML/DOM/JavaScript phía trình duyệt | Output encoding đúng ngữ cảnh, tránh raw HTML và event handlers. |
| SQL/NoSQL injection | Query text/object/operator | Parameterization và cấu trúc query được kiểm soát. |
| Prompt injection | Nội dung ngoài bị AI xem như chỉ thị | Tách dữ liệu/chỉ thị, quyền tool/action. |

**SSTI có thể bắt đầu từ expression injection**, nhưng hai thuật ngữ không hoàn toàn đồng nghĩa: expression engine cũng có thể chạy bên ngoài template. Một expression được bind đúng trong template cố định có thể không gây SSTI nhưng kết quả vẫn có thể gây **XSS nếu output được đưa vào HTML sai cách**.

HTML escaping giải quyết cách **browser** hiểu output, không ngăn backend expression engine đánh giá một đoạn source chưa tin cậy trước đó.

## 4. Các đường nguy hiểm cần nhận diện

| Tình huống | Anti-pattern | Điểm cần review |
|---|---|---|
| Biên dịch template string | `env.from_string(req.body.template)` | Client quyết định template source. |
| Parse SpEL từ request | `parser.parseExpression(rawExpression)` | Dữ liệu trở thành source expression. |
| Nối chuỗi tạo biểu thức | `"name == '" + input + "'"` | Input có thể phá literal/đổi phép so sánh. |
| Chọn field tùy ý | `getattr(object, requestedField)` | Đọc property ngoài allowlist. |
| Chọn helper/method động | `invoke(service, requestedMethod)` | Có thể gọi hành động nhạy cảm. |
| Template name/include | `get_template(req.query.name)` | Có thể chọn template nội bộ ngoài quyền. |
| Render lần hai | `from_string(renderedHtml)` | Giá trị lần 1 trở lại thành source lần 2. |
| Saved expression | `parseExpression(storedRule)` | Second-order injection từ cấu hình đã lưu. |

Không nên gán nhãn mọi expression cố định là nguy hiểm. Ví dụ `{{ total_text }}` trong template đáng tin được cung cấp plain string là cách triển khai bình thường. Rủi ro nằm ở **chuyển input thành ngữ pháp thực thi**.

## 5. Jinja2: giữ expression thuộc về file template

### 5.1. Environment cho HTML

```python
from jinja2 import Environment, FileSystemLoader
from jinja2 import StrictUndefined, select_autoescape

env = Environment(
    loader=FileSystemLoader("/srv/app/templates"),
    autoescape=select_autoescape(
        enabled_extensions=("html", "xml"),
        default_for_string=True,
    ),
    undefined=StrictUndefined,
)

def render_profile(display_name: str, role_label: str) -> str:
    if not isinstance(display_name, str) or len(display_name) > 120:
        raise ValueError("Invalid display name")

    template = env.get_template("profile.html")
    return template.render(
        display_name=display_name,
        role_label=role_label,
    )
```

File `profile.html` do ứng dụng sở hữu:

```html
<h1>{{ display_name }}</h1>
<p>Vai trò: {{ role_label }}</p>
```

`display_name` là **dữ liệu**; `role_label` nên được tính ở backend từ vai trò đã được xác minh thay vì tin nhãn tự khai của client.

- `StrictUndefined` giúp phát hiện biến bị thiếu, **không phải sandbox**.
- `autoescape` dùng để encode output HTML thông thường, không kiểm soát source template hoặc authorization.
- `FileSystemLoader` không tự chứng minh thư mục an toàn nếu attacker có quyền ghi vào file mẫu.
- Chỉ cung cấp **view model tối thiểu**, không đưa DB connection, request session hoặc secret vào context.

### 5.2. Dữ liệu giống expression vẫn là dữ liệu

```python
template = env.from_string("<p>{{ name }}</p>")  # source cố định
assert template.render(name="{{ 7 * 7 }}") == "<p>{{ 7 * 7 }}</p>"
```

Khi source cố định, giá trị string không tự được parse lại thành expression. Đây là bất biến hữu ích cho unit test.

### 5.3. Đừng đưa object mạnh vào context

```python
# KHÔNG NÊN: view layer được cấp capability rộng.
template.render(
    database=db_session,
    request=request,
    tokens=service_tokens,
    user=current_user,
)
```

Một số engine cho phép truy cập property, filter, gọi hàm hoặc helper. Nếu template source bị thay đổi hoặc có biểu thức ngoài dự kiến, context giàu capability làm tăng tác động.

Thay thế bằng plain DTO:

```python
template.render(
    display_name=allowed_user.display_name,
    role_label=verified_role_label,
    can_download=authorized_can_download,
)
```

DTO nên chứa scalar/list đã chọn; getter phức tạp hoặc proxy vẫn có thể gây side effect khi template đọc property. Truy vấn dữ liệu và kiểm tra quyền nên được thực hiện trước khi render.

## 6. Thymeleaf: cấu trúc template và ngôn ngữ expression

Thymeleaf có nhiều loại standard expressions:

| Cú pháp | Vai trò thường gặp |
|---|---|
| `${...}` | Variable expression để đọc model/context. |
| `*{...}` | Selection expression trên object được chọn. |
| `#{...}` | Message/i18n expression. |
| `@{...}` | Link URL expression. |
| `~{...}` | Fragment expression. |

Với Thymeleaf/Spring, một số variable expressions được xử lý qua **SpEL**. Với cấu hình Thymeleaf không sử dụng Spring integration, evaluator có thể dùng **OGNL**. Các engine/version khác nhau về cú pháp, capability và security restrictions; phải kiểm tra runtime đang triển khai, không giả định mọi expression có quyền tương đương.

### 6.1. Sử dụng `th:text` với view model đã phân quyền

```html
<!DOCTYPE html>
<html xmlns:th="http://www.thymeleaf.org">
<body>
  <h1 th:text="${profile.displayName}">Tên</h1>
  <p th:text="${profile.roleLabel}">Vai trò</p>
</body>
</html>
```

Backend tạo một `ProfileView` chỉ chứa field được phép, không cho người gửi tự đặt nội dung expression. Với cách sử dụng thông thường, `th:text` xuất giá trị dưới dạng text đã escape. Trái lại, `th:utext` biểu thị unescaped text và có rủi ro XSS khi đầu vào chưa được sanitize.

### 6.2. Sai lầm: parse SpEL do client gửi

```java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

ExpressionParser parser = new SpelExpressionParser();

// KHÔNG AN TOÀN nếu rawExpression đến từ request/saved config.
Object result = parser.parseExpression(rawExpression).getValue();
```

`parseExpression` biến source string thành cấu trúc expression để đánh giá. Một phương án cũng không an toàn là nối raw input vào string literal của expression:

```java
String source = "name == '" + requestName + "'";
Object result = parser.parseExpression(source).getValue(context);
```

Rủi ro phụ thuộc evaluator, root object, method/type/bean resolvers, framework version và cách sử dụng kết quả. Dù expression bị giới hạn, vẫn không có lý do chấp nhận một **ngôn ngữ biểu thức tùy ý** nếu API chỉ cần so sánh một tên.

### 6.3. Khi thật sự cần evaluator, source nên cố định

```java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

final class ProfileView {
    private final String displayName;
    private final String roleLabel;

    ProfileView(String displayName, String roleLabel) {
        this.displayName = displayName;
        this.roleLabel = roleLabel;
    }

    public String getDisplayName() { return displayName; }
    public String getRoleLabel() { return roleLabel; }
}

public final class ProfileExpressions {
    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    // Expression source do ứng dụng định nghĩa.
    private static final Expression NAME =
        PARSER.parseExpression("displayName");

    public static String name(ProfileView profile) {
        var ctx = SimpleEvaluationContext
            .forReadOnlyDataBinding()
            .build();

        return NAME.getValue(ctx, profile, String.class);
    }
}
```

`SimpleEvaluationContext` hỗ trợ một tập con SpEL hướng tới binding, hạn chế nhiều tính năng mạnh của `StandardEvaluationContext`, nhưng **không tự biến một expression source chưa tin cậy thành an toàn**. Phải tránh root object có method/getter side effect và không bật thêm capability không cần thiết.

**Cách đơn giản hơn nếu chỉ cần một field:** `profile.getDisplayName()` trực tiếp, không cần expression engine.

## 7. Handlebars: helper cũng là một capability

Template cố định:

```html
<h2>{{ displayName }}</h2>
<p>{{ statusText }}</p>
```

JavaScript:

```js
import Handlebars from "handlebars";

const source = "<h2>{{ displayName }}</h2>";
const template = Handlebars.compile(source); // source đáng tin

const html = template({ displayName: rawName });
```

Trong cách dùng thông thường, biểu thức `{{ value }}` được Handlebars escape HTML; `{{{ value }}}` hoặc helper trả `SafeString` có thể bỏ escaping và gây XSS.

Helper là function do server đăng ký:

```js
Handlebars.registerHelper("formatMoney", (value) => {
  return Number(value).toLocaleString("vi-VN");
});
```

Đừng cho client chọn method/helper source tùy ý, đừng làm helper gọi `eval` trên tham số, và không truyền raw request, database connection hay secret vào context.

```js
// KHÔNG AN TOÀN nếu template source được client điều khiển.
const t = Handlebars.compile(req.body.templateSource);
const output = t({ currentUser, services });
```

Handlebars, Jinja2 và Thymeleaf có capability/syntax khác nhau; không dùng sự giới hạn của một engine làm bằng chứng rằng **mọi user-authored template** đều có thể chạy trong backend với dữ liệu nhạy cảm.


## 8. Double evaluation và expression preprocessing

Dữ liệu có thể đi qua nhiều bước. Một bước đầu tiên bind dữ liệu đúng cách **không bảo đảm** bước sau sẽ tiếp tục coi nó là dữ liệu.

### 8.1. Render lần hai: text trở thành source

```python
# Lần 1: user_message là giá trị, không phải source.
first = env.get_template("message.html").render(
    message=user_message
)

# KHÔNG AN TOÀN: output chứa user text trở thành source lần 2.
second = env.from_string(first).render(
    current_user=current_user,
    internal_config=internal_config,
)
```

Giả sử `message.html` có `<p>{{ message }}</p>`. Ở lần render đầu, dấu phân cách nằm trong `user_message` chỉ là text. Nhưng nếu code gửi **toàn bộ kết quả** vào `from_string` thì engine parse lại biểu thức nằm trong dữ liệu và có thể đánh giá chúng.

Biện pháp:

1. Render **một lần** với template source cố định.
2. Với bố cục nhiều tầng, dùng include/layout/macro do **developer kiểm soát**, không compile lại output.
3. Nếu cần một chuỗi có placeholder cho user chỉnh sửa, dùng **placeholder language giới hạn** chứ không dùng toàn bộ ngôn ngữ template.
4. Không gọi `renderString` hoặc một expression parser khác trên text đã render.
5. Dùng test chứng minh input giống syntax của engine vẫn được hiển thị như dữ liệu sau toàn bộ pipeline.

### 8.2. Preprocessing của một số template engine

Một số engine hỗ trợ cú pháp hoặc tính năng **tiền xử lý expression**, tạo ra expression mới từ kết quả evaluation trước. Trong Thymeleaf có cơ chế expression preprocessing theo cú pháp riêng ở một số ngữ cảnh/phiên bản; nếu dữ liệu chưa tin cậy được dùng làm thành phần **source expression ở giai đoạn tiếp theo**, nguy cơ injection tồn tại.

Ví dụ ý tưởng **không gắn với payload khai thác cụ thể**:

```text
Bước 1: đọc một string cấu hình từ nguồn ngoài
Bước 2: nối string đó thành một expression mới
Bước 3: parser/evaluator đánh giá expression mới với quyền backend
```

Điểm nguy hiểm không phụ thuộc tên hàm. Khi code **evaluate → build expression string → evaluate lần nữa**, dữ liệu ở giữa có thể chuyển vai trò thành cú pháp.

Đối với template nguồn tin cậy, dùng variable/property reference tĩnh; không dùng giá trị client để xây một phần expression mới bằng preprocessing hay string concatenation.

### 8.3. Escape HTML không giải quyết double evaluation

Một string đã được encode cho HTML text node vẫn có thể chứa những ký tự có ý nghĩa với template expression parser. HTML output encoding bảo vệ **browser** chứ không chứng minh an toàn nếu string bị đưa vào **template source** sau đó.

Tương tự, Base64 encoding hoặc lưu dữ liệu vào database không cấp quyền cho việc chạy `parseExpression`. Mỗi lần dữ liệu đi vào một interpreter mới phải kiểm tra lại **ngữ cảnh đích**.

## 9. Tên field, helper và method là cấu trúc, không phải dữ liệu scalar

Giả sử API cho phép chọn tra cứu theo `email` hoặc `username`. Một thiết kế vội vàng có thể nhận cả tên property từ request rồi nối nó vào expression.

```java
// KHÔNG AN TOÀN: field do client chọn trở thành expression source.
String source = "profile." + requestedField;
Object result = parser.parseExpression(source)
                      .getValue(context, profile);
```

Ngay cả khi backend đã bind value khác đúng cách, `requestedField` vẫn có thể kiểm soát đường truy cập property/expression. Tùy language và cách nối, đây có thể là **expression injection** hoặc **information exposure do field selection sai**.

### 9.1. Chọn giữa các thao tác cố định

```java
enum LookupField { EMAIL, USERNAME }

String readField(ProfileDTO profile, LookupField field) {
    return switch (field) {
        case EMAIL -> profile.getEmail();
        case USERNAME -> profile.getUsername();
    };
}
```

Hoặc nếu thực sự cần một expression engine, chọn giữa **những Expression đã compile từ hằng số**:

```java
import java.util.Map;
import org.springframework.expression.Expression;

Map<LookupField, Expression> allowed = Map.of(
    LookupField.EMAIL, parser.parseExpression("email"),
    LookupField.USERNAME, parser.parseExpression("username")
);

Expression expression = allowed.get(validatedField);
String value = expression.getValue(context, profile, String.class);
```

Cách này giữ **source expression** do code server định nghĩa. `validatedField` là enum được parse từ request; các expression không lấy từ raw field name.

### 9.2. Không dùng tên method từ client để gọi reflection

```java
// KHÔNG NÊN: tên method do caller điều khiển.
Method method = service.getClass().getMethod(requestedMethod);
return method.invoke(service);
```

Vấn đề không chỉ là parser injection. Caller đang được chọn **hành vi** của service. Nếu cần gọi một tập thao tác, hãy dùng enum/registry và **authorization riêng cho từng action**.

Trên Jinja/Handlebars, áp dụng cùng nguyên tắc cho helper name, filter, macro, partial và object property được cho phép. Không tạo một helper chung như “invoke bất kỳ method với tên do client gửi”.

### 9.3. Dynamic template path và fragment

```python
# KHÔNG NÊN: request quyết định template/fragment cần render.
template = env.get_template(request.args["template"])
html = template.render(**data)
```

Hành vi path traversal/loader resolution tùy engine và config. Ngay cả khi loader không cho thoát thư mục, việc được chọn **bất kỳ template nội bộ** có thể đã vượt quyền nghiệp vụ. Dùng allowlist:

```python
TEMPLATES = {
    "receipt": "receipt.html",
    "summary": "summary.html",
}

def render_document(kind: str, view_model: dict) -> str:
    if kind not in TEMPLATES:
        raise ValueError("Unsupported template kind")

    return env.get_template(TEMPLATES[kind]).render(**view_model)
```

Không đưa nguyên `request.args["template"]` vào loader, không cho client chỉ định include/import/fragment tùy ý.

## 10. Khi chức năng thật sự cần expression động: dùng DSL hẹp

Một tính năng “quy tắc xét duyệt đơn” có thể cần điều kiện như:

- Tổng tiền ít nhất 1.000.000 đồng.
- Trạng thái bằng `pending`.
- Đơn hàng thuộc tenant hiện hành.

Không có nghĩa sản phẩm phải chấp nhận **SpEL, Jinja hoặc JavaScript expression tùy ý**. Hãy thiết kế một **domain-specific language (DSL)** biểu diễn ý định, không cung cấp property access/function call tự do.

### 10.1. Mô hình điều kiện JSON có schema

```json
{
  "type": "amount_at_least",
  "thresholdCents": 1000000
}
```

Ví dụ TypeScript:

```ts
import { z } from "zod";

const Rule = z.discriminatedUnion("type", [
  z.object({
    type: z.literal("amount_at_least"),
    thresholdCents: z.number().int().min(0).max(1_000_000_000),
  }).strict(),
  z.object({
    type: z.literal("status_is"),
    status: z.enum(["pending", "paid"]),
  }).strict(),
]);

type Order = {
  tenantId: string;
  totalCents: number;
  status: "pending" | "paid" | "cancelled";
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

Đây là một **evaluator nghiệp vụ** với hai trường hợp được định nghĩa sẵn. Không có phần nào lấy raw text từ client rồi gửi vào `parseExpression`, `eval` hoặc template compiler.

Mã minh họa không bao gồm authentication/permission trên từng đơn hàng; `verifiedTenantId` phải được xác định server-side, và trong ứng dụng cần thêm quyền đọc hoặc đánh giá đơn hàng theo role/owner. Nếu dữ liệu nhiều, cân nhắc dịch rule JSON thành query **parameterized** trên database, không tải mọi order về rồi mới lọc.

### 10.2. AST allowlist cho biểu thức có cú pháp riêng

Nếu UX buộc dùng biểu thức dạng text, hãy định nghĩa grammar nhỏ và dùng parser xây **Abstract Syntax Tree (AST)**.

Cho phép chẳng hạn:

- Literal số nguyên trong khoảng.
- Toán tử so sánh `==`, `>=`, `<=` được định nghĩa riêng.
- Biến đúng tên `totalCents`, `status`.
- Phép AND/OR tối đa độ sâu cố định.

Không cho phép:

- Method call, constructor, reflection, import, property traversal tùy ý.
- Gọi function được tìm theo tên trong object/service.
- Đọc file, gửi HTTP, truy vấn DB, chạy shell.
- Vòng lặp/recursion tự do hoặc expression quá dài.

**AST allowlist chỉ an toàn khi evaluator tự triển khai đúng tập node được phép**, không convert AST trở lại thành source rồi gọi `eval` hoặc `SpEL.parseExpression` với quyền rộng.

Giới hạn thêm node count, độ sâu, số phép tính, kích thước chuỗi và timeout. Một expression không có I/O vẫn có thể gây **DoS** nếu bị cho chạy phép toán tốn CPU/bộ nhớ.

### 10.3. Không dùng regex blacklist như một interpreter

Cấm dấu ngoặc hoặc một số từ khóa “nguy hiểm” không đủ để giới hạn một ngôn ngữ biểu thức phức tạp. Bất kỳ extension, cách viết tương đương, encoding hoặc API phụ trợ nào cũng có thể làm quy tắc blacklist thiếu chính xác.

Biện pháp nền tảng là **không nhận cả ngôn ngữ expression** khi sản phẩm chỉ cần vài loại điều kiện nghiệp vụ.

## 11. Khi cần template do người dùng viết: capability và sandbox

Một số sản phẩm thực sự cho phép khách hàng viết template/email riêng với if/loop/helper, tức là một hình thức **lập trình có giới hạn**. Lúc đó chỉ binding dữ liệu vào template **không giải quyết** rủi ro template source do người dùng tạo.

Cần xác định:

- Ai được viết/chỉnh template? Có cần review/approve không?
- Template được xem những object/field nào?
- Những helper/filter/extension nào được phép gọi?
- Có thể include/import tài nguyên hay gọi network không?
- Template có thể lặp vô hạn, tạo output cực lớn hay vượt tài nguyên không?
- Ai có quyền chạy template trên dữ liệu của user/tenant khác?
- Output được đưa tới email/người nhận nào?

### 11.1. Sandbox engine có giới hạn

Jinja2 có `SandboxedEnvironment` giúp kiểm soát một số thao tác/attribute. Spring SpEL có `SimpleEvaluationContext` với tập tính năng thu hẹp. Các cơ chế này **có phạm vi bảo vệ khác nhau** và không tự trở thành sandbox đầy đủ để chống một chương trình cố tình độc hại.

Không nên hiểu “bật sandbox” thành cho phép mọi expression/template từ internet chạy trong process chứa DB credential và signing key. Phải review riêng:

- Engine version và bản vá bảo mật.
- Globals, helper, object và method được cấp.
- Độ phức tạp của biểu thức, số vòng lặp, output/CPU/RAM.
- Template loader/include/import, truy cập file hoặc remote resources.
- Việc render có side effect hoặc tác vụ ngoài như gửi email/PDF.

### 11.2. Khi threat model là mã đối phương

Nếu template language cho phép hành vi đủ mạnh hoặc user-authored logic thực sự có thể chạy như code, nên cân nhắc **worker tách biệt** với:

| Ranh giới | Chính sách |
|---|---|
| Process/OS identity | User quyền tối thiểu, khác process chính. |
| File access | Chỉ dữ liệu của job, không mount secret hoặc source backend. |
| Network | Tắt theo mặc định, hoặc allowlist egress khi cần. |
| Environment | Không có database credential, signing key hoặc token ngoài scope. |
| Resources | Timeout, CPU/RAM/disk/process/output quota. |
| Concurrency | Queue/rate limit theo user/tenant. |
| Output | Kiểm tra kích thước, format, side effect, ownership trước khi trả. |
| Lifecycle | Cleanup tệp tạm và worker, không để rò data giữa tenant. |

Container không mặc nhiên là ranh giới bảo mật tuyệt đối; cấu hình mount, user, capabilities, network và runtime phải được đánh giá cho mục tiêu **chạy mã chưa tin cậy**.

**Đơn giản hóa thiết kế** luôn đáng ưu tiên: nếu sản phẩm chỉ cần chèn một vài placeholder vào email, dùng placeholder registry tĩnh thay vì cho người dùng viết template với biểu thức tùy ý.


## 12. Output encoding: expression an toàn chưa đủ chống XSS

Một expression cố định và variable binding đúng chỉ giúp giữ **dữ liệu ngoài** khỏi trở thành **template source**. Khi render HTML, trình duyệt có thể tiếp tục diễn giải đầu ra theo ngữ cảnh.

### 12.1. HTML text node

```html
<p>{{ customer_name }}</p>
```

Nếu Jinja2 autoescape HTML đúng cách, dữ liệu như `<`, `>` và `&` được biểu diễn thành text phù hợp. Trong Thymeleaf, `th:text` thường dùng escaped text; với Handlebars, `{{value}}` theo cơ chế render thông thường escape HTML.

Nhưng **đừng dựa vào điều này nếu đã dùng filter `safe`, `th:utext`, triple braces hoặc helper trả raw HTML**.

### 12.2. Attribute value cần quote và policy

```html
<input value="{{ customer_name }}">
```

Đặt attribute value trong dấu quote và sử dụng cơ chế escape đúng. Không tự dựng attribute name từ input, không đặt dữ liệu ngoài vào event handler như `onclick` hoặc expression tương đương.

```html
<!-- KHÔNG NÊN: attribute value không được quote. -->
<input value={{ customer_name }}>
```

Output escaping phải tương ứng **context**. Ngay cả khi string đã được HTML-escape để nằm trong text node, không có nghĩa có thể đặt nó an toàn vào JavaScript, CSS hoặc URL.

### 12.3. URL: HTML escaping không tự kiểm tra scheme

```html
<a href="{{ profile_url }}">Trang cá nhân</a>
```

Một URL được HTML-escape vẫn có thể trỏ đến host không mong muốn hoặc dùng scheme không được phép. Backend cần:

- Tạo đường dẫn nội bộ từ ID đã validate khi có thể.
- Giới hạn scheme/host/path theo chính sách.
- Encode từng thành phần URL đúng ngữ cảnh.
- Escape toàn URL khi đưa vào HTML attribute.
- Không dùng biến `profile_url` làm căn cứ quyết định quyền mở dữ liệu bên ngoài.

### 12.4. JavaScript inline cần serialization riêng

```html
<!-- KHÔNG NÊN: HTML escaping không tương đương JS string escaping. -->
<script>
  const name = "{{ customer_name }}";
</script>
```

Với Jinja2, có thể dùng filter `tojson` theo hợp đồng template engine để serialization phù hợp **script context**:

```html
<script>
  const state = {{ public_initial_state | tojson }};
</script>
```

`public_initial_state` phải là plain data đã validate, không chứa secret; tránh nhầm context script body với HTML attribute. Nếu kiến trúc cho phép, nên trả JSON qua API rồi đưa vào DOM bằng code JavaScript cố định thay vì lồng dữ liệu tùy ý vào inline script.

### 12.5. Expression có thể an toàn về cú pháp nhưng nguy hiểm về hành động

Ví dụ template có expression cố định hiển thị một link `download_url` do server tạo. Nếu server cấp URL download tài liệu khác tenant mà không kiểm tra quyền, template không có injection **vẫn làm lộ dữ liệu**.

Cần tách hai câu hỏi:

1. Input có trở thành **cú pháp expression** không?
2. Expression có dùng hoặc trả **dữ liệu/hành động ngoài quyền** không?

Cả hai đều phải đạt để luồng xử lý an toàn.

## 13. Authorization và view model tối thiểu

Ví dụ ứng dụng tạo email biên nhận. Client gửi `invoiceId`, backend lấy dữ liệu và render HTML.

### 13.1. Hợp đồng request

```json
{
  "invoiceId": "8f8a4fdc-12d9-46af-a8f7-08cb8dc43709",
  "layout": "compact"
}
```

`layout` là enum được cho phép; `invoiceId` là UUID nhưng **ID hợp lệ không có nghĩa thuộc quyền người gọi**.

### 13.2. Validation và DTO trong TypeScript

```ts
import { z } from "zod";

const Request = z.object({
  invoiceId: z.string().uuid(),
  layout: z.enum(["compact", "detailed"]),
}).strict();

type Auth = { tenantId: string; userId: string };

type Invoice = {
  id: string;
  tenantId: string;
  code: string;
  customerName: string;
  totalCents: number;
  privateNote: string;
};

declare function loadAuthorizedInvoice(
  id: string,
  auth: Auth
): Promise<Invoice>;

async function prepareView(rawBody: unknown, auth: Auth) {
  const request = Request.parse(rawBody);

  // Hàm phải kiểm tra object-level authorization.
  const invoice = await loadAuthorizedInvoice(request.invoiceId, auth);

  if (invoice.tenantId !== auth.tenantId) {
    throw new Error("Invoice not accessible");
  }

  const totalText = invoice.totalCents.toLocaleString("vi-VN");

  return {
    layout: request.layout,
    view: {
      invoice_code: invoice.code,
      customer_name: invoice.customerName,
      total_text: totalText,
      // Không có privateNote hoặc cả Invoice entity.
    },
  };
}
```

Đây là mẫu view-model preparation: logic quyền nằm ở service/nguồn dữ liệu, không nằm trong template expression; `privateNote` không được đưa vào context chỉ vì entity có field đó.

Nếu ứng dụng có yêu cầu tiền tệ thật, cần chuẩn đơn vị tiền và cách làm tròn chính xác; `toLocaleString` ở đây chỉ minh họa formatting.

### 13.3. Chọn template từ registry cố định

```js
const TEMPLATES = {
  compact: "receipt_compact.html",
  detailed: "receipt_detailed.html",
};

const { layout, view } = await prepareView(req.body, auth);
const html = templateEngine.render(TEMPLATES[layout], view);
```

`templateEngine.render` là API tổng quát minh họa; khi tích hợp phải dùng đúng thư viện. Các filename nằm trong registry server, không có `templateSource` từ client và không có expression string được tạo động.

**View model tối thiểu là một ranh giới capability.** Không truyền nguyên `req`, `database`, `process.env`, repository, object entity hoặc function có side effect vào template.

### 13.4. Điều kiện hiển thị không thay quyền API

Một template có thể chứa:

```html
{% if can_export %}
  <a href="/reports/export">Xuất báo cáo</a>
{% endif %}
```

`can_export` phải được backend tính từ authorization, không lấy nguyên từ body. Quan trọng hơn, endpoint `/reports/export` vẫn phải **kiểm tra quyền khi được gọi**. Ẩn link bằng template không bảo vệ hành động khỏi người dùng tự gửi HTTP request.

## 14. Cấu hình expression đã lưu: second-order injection

Một hệ thống CMS hoặc rule engine cho phép lưu công thức/điều kiện. Worker chạy sau có thể đọc lại:

```java
// KHÔNG AN TOÀN nếu storedExpression từng do user/đối tác sửa.
String storedExpression = savedRule.getExpression();
Object decision = spelParser.parseExpression(storedExpression)
                            .getValue(evaluationContext);
```

Dữ liệu đang nằm trong database không tự trở nên đáng tin. Đây là ví dụ **second-order expression injection**: payload được lưu ở bước trước, đến lần dùng sau mới đi vào expression evaluator.

Một mẫu khác với template engine:

```python
# KHÔNG AN TOÀN: saved message bị chạy như template source.
record = saved_messages.get(message_id)
html = env.from_string(record.body).render(
    internal_user=current_user,
    config=internal_config,
)
```

Nếu mục tiêu sản phẩm chỉ là cho người dùng nhập **nội dung**, hãy giữ `record.body` như text và bind vào placeholder của template cố định:

```python
template = env.get_template("message_wrapper.html")
html = template.render(message_text=record.body)
```

### Bản ghi rule lưu dạng cấu trúc có schema

```json
{
  "schemaVersion": 1,
  "type": "status_is",
  "status": "pending"
}
```

Khi worker chạy:

1. Parse/validate **lại** theo schema version hiện hành, không tin cờ “đã validate khi lưu”.
2. Kiểm tra quyền owner, tenant và người/công việc thực thi **tại thời điểm hiện tại**.
3. Chuyển rule sang handler/DSL evaluator đã định nghĩa, không compile expression text tùy ý.
4. Kiểm soát tài nguyên/side effect; không dùng quyền quá rộng của service account làm quyền mặc định cho mọi saved rule.
5. Ghi audit phù hợp; không log secret, raw source nhạy cảm hoặc output ngoài quyền.

Nếu sản phẩm thật sự bán tính năng **user-authored expression**, phải có chính sách riêng về cú pháp, dữ liệu được cấp, approval/isolation, versioning và quyền chạy; không dùng pipeline render thông thường của backend như một sandbox ngầm.

## 15. Tình huống thực hành: email chăm sóc khách hàng

Một hệ thống email có code:

```python
def render_email(request, env):
    name = request.json["name"]

    source = "<h1>Chào " + name + "</h1>"
    template = env.from_string(source)

    return template.render(
        current_user=current_user,
        account_service=account_service,
    )
```

### Câu hỏi

1. Dữ liệu `name` chuyển thành template source ở bước nào?
2. Vì sao `template.render(current_user=...)` không đủ đảm bảo an toàn khi `source` đã chứa input?
3. `account_service` trong context làm tăng capability gì?
4. Bật HTML autoescape có ngăn expression injection từ `source` không?
5. Nếu giá trị `name` là `{{ 7 * 7 }}`, luồng mong đợi phải xử lý như thế nào?
6. Cần sửa code thế nào để template source do developer sở hữu?
7. Khi email có URL profile, chỉ HTML escaping có đủ không?
8. Nếu email body được lưu trong database rồi job gửi sau, có thể gọi lại `from_string(record.body)` không?
9. Nếu client chọn template `welcome` hoặc `reminder`, lựa chọn đó được kiểm soát bằng cách nào?
10. Nếu email được gửi sau khi user bị thu hồi quyền, worker phải làm gì?

### Hướng giải

- Không nối `name` thành template source; tạo file `welcome.html` cố định chứa `<h1>Chào {{ customer_name }}</h1>`.
- Kiểm tra `name` là string và giới hạn độ dài, rồi truyền `template.render(customer_name=name)`.
- Không truyền service object/secret vào render context; chỉ đưa plain values đã được phép đọc.
- Cấu hình autoescape HTML đúng cho template, không dùng raw/safe đối với dữ liệu client.
- Dấu phân cách engine nằm trong `name` phải xuất hiện như **text**, không được đánh giá.
- Link dùng route server xây từ ID/URL đã kiểm soát, encode đúng HTML attribute context.
- Saved email body vẫn là dữ liệu, không tự trở thành template source; validate lại quyền người gửi/người nhận.
- Template type chọn từ enum/registry, không nhận raw file path.

## 16. Ma trận kiểm thử Template expression

| Nhóm | Đầu vào/tình huống | Kỳ vọng |
|---|---|---|
| String bình thường | `"Mai"` | Render đúng một text value. |
| Dấu phân cách engine | `"{{ 7 * 7 }}"` | Không evaluate lại khi là named variable. |
| Dấu nháy/ngoặc | `O'Neil`, `(Blue)` | Không đổi expression tree hoặc parse state. |
| Text trông như code | Chuỗi có method/function syntax | Được giữ như dữ liệu. |
| HTML markup | Text chứa tag HTML | Text node được HTML-escape; không tạo element. |
| Attribute value | Text chứa dấu quote | Được escape trong attribute có quote. |
| JavaScript context | Dữ liệu có ký tự JS/HTML đặc biệt | JSON serialization/JS-safe handling. |
| URL không được phép | Scheme/host lạ | Bị từ chối hoặc không tạo link ngoài policy. |
| Raw HTML mode | `th:utext`, `safe`, triple braces | Không dùng với data chưa sanitize. |
| Raw template source | `req.body.templateSource` | Không được đưa vào compile/from_string. |
| Expression raw | `req.body.expression` | Không được đưa vào `parseExpression`. |
| Dynamic property | Field không thuộc allowlist | Bị từ chối, không tạo expression source. |
| Dynamic method | Chọn tên method/service ngoài policy | Không gọi function ngoài registry. |
| Unknown helper | Template yêu cầu helper chưa phê duyệt | Lỗi có kiểm soát, không cấp capability tùy ý. |
| Double render | Render output bị compile lần nữa | Luồng bị cấm hoặc xử lý như data. |
| Saved rule | Expression cũ chứa syntax engine | Validate lại, không evaluate raw source. |
| Cross-tenant | User A yêu cầu dữ liệu của B | Không render/đọc object B. |
| Quyền đã thu hồi | Job cũ chạy sau khi owner mất quyền | Worker kiểm tra lại và từ chối. |
| Context quá rộng | DB connection, secret, service object | Không được đưa vào template context. |
| Đầu vào lớn | String/array/template quá dài | Quota/timeout/output cap hoạt động. |
| Sandbox user template | Nguồn template do user sở hữu | Capability bị giới hạn, không đọc secret hoặc mạng ngoài policy. |
| Downstream output | HTML đưa sang PDF/email/AI | Bảo vệ theo sink tiếp theo, không re-evaluate source. |

### 16.1. Unit test: named binding không chạy biểu thức từ dữ liệu

```python
from jinja2 import Environment, select_autoescape

test_env = Environment(
    autoescape=select_autoescape(default_for_string=True)
)

template = test_env.from_string("<p>{{ name }}</p>")  # source tĩnh

assert template.render(name="Mai") == "<p>Mai</p>"
assert template.render(name="{{ 7 * 7 }}") == "<p>{{ 7 * 7 }}</p>"
assert template.render(name="<b>Mai</b>") == "<p>&lt;b&gt;Mai&lt;/b&gt;</p>"
```

Test chứng minh giá trị của biến không tự thành source và HTML text được escape trong cấu hình đó. Nó **không tự kiểm tra** quyền, template loader, helper, URL/JS context, double render hoặc sandbox.

### 16.2. Integration test theo từng engine

- Chạy trên **version engine/framework thật** của ứng dụng, không chỉ mock.
- Với Thymeleaf/SpEL, test đúng tích hợp Spring, evaluation context và cấu hình expression restrictions.
- Với Jinja2/Handlebars, test các helper/filter/global được cấp và cơ chế escaping thực tế.
- Instrument những nơi gọi `parseExpression`/`from_string`/`compile` với input động.
- Gửi request chứa field lạ, kiểu sai, dữ liệu giống expression, chuỗi rất dài và Unicode.
- Kiểm tra view model không chứa secret hoặc object có quyền.
- Kiểm tra **output/side effect**, không chỉ mã HTTP; một service có thể trả lỗi sau khi đã gửi email hoặc tạo file.
- Test dữ liệu hai tenant, quyền theo từng hành động, saved templates và quyền bị thu hồi.
- Không thử source thực thi nguy hiểm trên production; dùng môi trường kiểm thử cô lập và dữ liệu giả.

## 17. Checklist code review

- [ ] Đã xác định ngôn ngữ template/expression đang dùng: Jinja2, Thymeleaf/SpEL, OGNL, Handlebars hoặc engine khác, cùng version.
- [ ] Template source và source expression là cố định/được phê duyệt, không chứa raw request hoặc saved text chưa tin cậy.
- [ ] Input client chỉ được truyền làm **named values**, không bị nối vào expression syntax hoặc compile lại.
- [ ] Không có đường double render, expression preprocessing hoặc evaluator thứ hai biến data thành source.
- [ ] Không gọi `parseExpression(raw)`, `eval(raw)` hay `from_string(raw)` với nguồn ngoài không có chính sách sandbox riêng.
- [ ] Property, method, function, bean, helper, include và fragment được giới hạn bởi policy/registry.
- [ ] Nếu cần field/operation động, dùng enum/allowlist hoặc DSL với AST giới hạn.
- [ ] Runtime validation kiểm tra kiểu, độ dài, enum, schema version và miền giá trị của input/saved rule.
- [ ] Context chỉ có DTO/plain values và field được phép; không truyền DB, session, secrets hoặc service objects.
- [ ] Có kiểm tra user/tenant/object authorization độc lập với việc template có render được hay không.
- [ ] Autoescape bật theo HTML/XML cần thiết; `safe`, `th:utext` và triple braces không dùng cho string chưa sanitize.
- [ ] Attribute, URL, JavaScript, CSS và rich text được encode/validate theo **ngữ cảnh riêng**.
- [ ] Khi cho phép user-authored template, đã có giới hạn capability, tài nguyên, quyền và isolation theo threat model.
- [ ] Có giới hạn thời gian, CPU/RAM, độ dài input/output, loop/depth và concurrency khi cần.
- [ ] Đã test dấu phân cách engine ở vai trò data, HTML/JS special characters, double render, saved expressions, field/helper lạ.
- [ ] Đã test quyền chéo tenant, quyền bị thu hồi, logging và side effects khi lỗi.
- [ ] Output dùng ở SQL/LDAP/HTML/PDF/template/AI khác phải được bảo vệ theo **sink mới**, không coi đã qua template là trusted.

## Ghi nhớ

**Template expression là cú pháp mà engine đánh giá, không phải nơi để nối dữ liệu tùy ý thành mã.** Hãy để ứng dụng sở hữu template source và expression, còn input chỉ được truyền dưới dạng **giá trị của named variables** trong một view model tối thiểu. Tránh parse expression raw, dynamic property/method, double render và second-order injection từ cấu hình đã lưu. Khi cần điều kiện động, dùng **DSL/AST allowlist** thay vì một ngôn ngữ expression đầy quyền; khi người dùng thật sự được viết template, cần capability isolation và quota. Cuối cùng, đừng nhầm chống SSTI/expression injection với chống XSS hoặc authorization: output encoding, quyền dữ liệu và kiểm soát side effect là những lớp phòng vệ độc lập.

