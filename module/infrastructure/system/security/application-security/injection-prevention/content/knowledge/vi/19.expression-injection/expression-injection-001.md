# Expression Language injection: khi dữ liệu trở thành biểu thức được thực thi

## 1. Expression Language injection là gì?

**Expression Language injection (EL injection)** xảy ra khi ứng dụng đưa dữ liệu không đáng tin vào **nội dung biểu thức** mà một *expression engine* phân tích và đánh giá. Thay vì được dùng như một giá trị, chuỗi bên ngoài có thể trở thành toán tử, truy cập thuộc tính, lời gọi phương thức, tham chiếu kiểu hoặc những cấu trúc mà ngôn ngữ biểu thức hỗ trợ.

Expression Language (EL) xuất hiện trong nhiều công nghệ, đặc biệt trong hệ sinh thái Java: **Jakarta Expression Language / Unified EL**, **Spring Expression Language (SpEL)**, **Object-Graph Navigation Language (OGNL)**, **MVEL** và những chức năng template, validation, cấu hình hoặc rule engine có khả năng tính biểu thức.

Ví dụ: một dịch vụ dự định tính tổng giá trị theo công thức cố định, nhưng lại cho client quyết định công thức:

~~~java
// KHÔNG AN TOÀN: input trở thành nguồn biểu thức SpEL.
String rawExpression = request.getParameter("formula");

ExpressionParser parser = new SpelExpressionParser();
Object result = parser.parseExpression(rawExpression)
                      .getValue(evaluationContext);
~~~

Nếu client được gửi một chuỗi như `7 * 7`, engine có thể tính ra `49`. Điều đó cho thấy **phần dữ liệu đã được đánh giá như biểu thức**. Tùy cách cấu hình parser, evaluation context, các object được expose và phiên bản engine, tác động có thể chỉ là thay đổi kết quả hoặc nghiêm trọng hơn như truy cập dữ liệu, gọi phương thức hay thực hiện thao tác ngoài ý định.

Ở hướng an toàn, **biểu thức do code tin cậy định nghĩa**, còn dữ liệu của người dùng chỉ được truyền vào dưới dạng variables:

~~~java
// Ý tưởng: source cố định, dữ liệu được bind vào context.
Expression expression =
    new SpelExpressionParser().parseExpression("#unitPrice * #quantity");

SimpleEvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();

context.setVariable("unitPrice", 12);
context.setVariable("quantity", 3);

Integer total = expression.getValue(context, Integer.class); // 36
~~~

Trong ví dụ này, hai biến nhận **giá trị** chứ không chứa source expression. `SimpleEvaluationContext` còn có tập tính năng hẹp hơn `StandardEvaluationContext`. Điều đó hữu ích như một lớp phòng vệ bổ sung nhưng **không làm an toàn việc tùy tiện parse expression do client viết**.

Bài này thuộc chương **Expression injection** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu lỗ hổng khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Trong bài này, *sink* cần bảo vệ là **expression parser/evaluator**.

### Mục tiêu sau bài học

1. Hiểu expression language, expression source, evaluation context và sự khác biệt giữa **value** và **syntax**.
2. Nhận diện EL injection trong SpEL, Jakarta EL, OGNL, MVEL và những hệ thống dùng expression engine.
3. Phân biệt EL injection với server-side template injection (SSTI), XSS, SQL injection và business rule abuse.
4. Thiết kế expressions cố định, bind variables và allowlist cấu trúc lựa chọn.
5. Biết giới hạn của input validation, output encoding, sandbox và các evaluation context.
6. Kiểm thử bằng biểu thức vô hại, kiểm tra quyền truy cập và xây regression tests.

## 2. Expression Language dùng để làm gì?

Một expression engine giúp ứng dụng tính toán hoặc truy cập dữ liệu bằng một ngôn ngữ gọn hơn code ứng dụng. Tính năng tùy engine có thể gồm:

- Toán tử số học, so sánh, logic và nối chuỗi.
- Truy cập thuộc tính đối tượng, phần tử trong collection hoặc map.
- Điều kiện, lựa chọn giá trị mặc định và biểu thức ba ngôi.
- Gọi những phương thức, hàm hoặc helper được engine cho phép.
- Truy cập biến trong context.
- Tham chiếu kiểu/class, tạo object hoặc các năng lực mở rộng khác ở một số engine/cấu hình.

Ví dụ một **biểu thức do developer viết**:

~~~text
#amount > 1000 and #customerTier == 'premium'
~~~

Cú pháp trên chỉ có tính minh họa cho một kiểu expression language; operator và cách truy cập biến **khác nhau theo engine**. Mục đích hợp lệ có thể là tính điều kiện giảm giá hay điều kiện hiển thị. Nhưng nếu toàn bộ expression string đến từ HTTP request, client không còn chỉ chọn giá trị `amount` hay `customerTier` — họ có thể quyết định **ngữ pháp đánh giá**.

### 2.1. Ba thành phần phải được phân biệt

| Thành phần | Ý nghĩa | Nguồn nên tin cậy |
| --- | --- | --- |
| **Expression source** | Chuỗi/AST mà engine phân tích thành lệnh biểu thức | Code server, policy đã kiểm duyệt hoặc DSL hạn chế |
| **Evaluation context** | Biến, object, function, property/method resolvers, type resolvers | Được tạo theo quyền và schema của operation |
| **Input values** | Số, chuỗi, boolean, ngày, danh sách và dữ liệu được tính | Có thể do client cung cấp nhưng phải validate/bind như data |

Khi một value đi vào **expression source**, ranh giới bị phá vỡ. Khi một context chứa object quá mạnh, mức ảnh hưởng của bất kỳ lỗi source injection nào có thể tăng cao.

~~~mermaid
flowchart TD
    A["HTTP / file / webhook / DB / AI text"] --> B["Parse và validate input"]
    B --> C{"Đưa giá trị vào đâu?"}
    C --> D["Variable values<br/>kiểu/schema giới hạn"]
    C --> E["Expression source string<br/>được ghép hoặc parse trực tiếp"]
    F["Expression source tin cậy"] --> G["Expression parser"]
    E --> G
    G --> H["Expression evaluator"]
    D --> H
    I["Evaluation context / resolvers<br/>quyền và object"] --> H
    H --> J["Kết quả, resource, side effect"]
    K["Authorization / least privilege"] -.-> J
~~~

## 3. Ví dụ ngắn: phân biệt dữ liệu và biểu thức

Giả sử tính năng sinh lời chào nhận tên người dùng. Bản an toàn dùng expression cố định và variable:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class GreetingExample {
    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    private static final Expression MESSAGE =
        PARSER.parseExpression("'Xin chào ' + #customerName");

    public static String greeting(String customerName) {
        if (customerName == null || customerName.length() > 120) {
            throw new IllegalArgumentException("Invalid customer name");
        }

        SimpleEvaluationContext context =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        context.setVariable("customerName", customerName);
        return MESSAGE.getValue(context, String.class);
    }
}
~~~

Nếu tên là `"7 * 7"` hoặc `"T(java.lang.Math).abs(-7)"`, các ký tự đó vẫn chỉ là **nội dung biến `customerName`**. Chúng không bị đưa vào parser như source mới.

Ngược lại:

~~~java
// KHÔNG AN TOÀN nếu client kiểm soát customerName.
String source = "'Xin chào ' + " + customerName;
String greeting = parser.parseExpression(source).getValue(context, String.class);
~~~

Ở đây chương trình tạo expression source từ hai phần ghép chuỗi. Một chuỗi user nhập vốn chỉ là dữ liệu nay bị xem là một phần expression. **Không cần một payload nguy hiểm để hiểu lỗi:** chỉ cần xác định thời điểm input được nối trước khi gọi `parseExpression`.

## 4. Phân biệt các công nghệ Expression Language

Nói “EL” không có nghĩa tất cả framework đều dùng cùng cú pháp hay có cùng quyền thực thi.

| Công nghệ | Ví dụ vai trò | Điểm cần chú ý |
| --- | --- | --- |
| **Jakarta EL / Unified EL** | Expression trong view/component, binding thuộc tính, trang Jakarta Faces/JSP | Phân biệt `${...}` / `#{...}` theo framework; variable/function/method resolvers |
| **Spring SpEL** | Biểu thức trong cấu hình, condition, security rule, integration | `ExpressionParser`, evaluation context, property/method/type access |
| **OGNL** | Truy cập object graph; xuất hiện trong một số framework web như Struts | Khả năng method/property access và nơi input được evaluate |
| **MVEL** | Rule expression, data binding, expression evaluation | Parse/compile expression từ input và object model được expose |
| **Template engines** | Jinja/Thymeleaf/FreeMarker/Twig... có expression syntax | Có thể xảy ra SSTI qua template source hoặc expression injection tại resolver |
| **Rule/config engines** | Filter công việc, định tuyến, điều kiện giá | Người dùng có viết “công thức” hay chỉ chọn rules từ tập cho phép? |

**Lưu ý:** dấu `${...}` được dùng trong một số ngữ cảnh Jakarta EL; `#{...}` có thể là syntax deferred/khác theo framework. SpEL sử dụng `#{...}` trong một số **template/config contexts** như Spring bean definitions, nhưng `SpelExpressionParser.parseExpression` có thể nhận **expression body trực tiếp** như `#quantity * #unitPrice`. Không thể suy luận rằng cùng một chuỗi source sẽ được diễn giải giống nhau trong mọi framework.

### 4.1. Phần nào thuộc cú pháp, phần nào thuộc dữ liệu?

Ví dụ một policy dùng SpEL:

~~~text
#amount >= 1000 and #region == 'APAC'
~~~

- `>=` và `and` là **operator** do developer chọn.
- `#amount` và `#region` là **tên biến** trong source.
- `1000` và `'APAC'` là literal giá trị cố định thuộc expression.
- Giá trị runtime của `amount` hay `region` phải được truyền qua **context variables**, không ghép vào source.

Với chính sách phức tạp, có thể lựa chọn một **decision table, enum hoặc JSON DSL giới hạn** thay vì tự cho user nhập expression đầy đủ.

## 5. EL injection khác với SSTI và XSS ra sao?

**SSTI** xảy ra khi dữ liệu đi vào *template source* được render trên server. Template engine có thể dùng một **expression language** bên trong, nên SSTI có thể bao hàm cả việc đánh giá expression không tin cậy.

**EL injection** nhấn mạnh trực tiếp vào **expression evaluation**, có thể xảy ra **không cần HTML template**: rule engine, cấu hình, security expressions, dynamic validation, condition của workflow hoặc một API đánh giá công thức.

**XSS** lại xảy ra ở **bộ diễn giải của trình duyệt**, khi dữ liệu được hiển thị như HTML/JavaScript không an toàn.

| Rủi ro | Sink | Mẫu thiết kế sai | Cơ chế chính |
| --- | --- | --- | --- |
| EL injection | Expression parser/evaluator | `parseExpression(userInput)` | Source do server kiểm soát; variables tách riêng |
| SSTI | Server-side template compiler | `from_string(userContent)` | Mẫu tin cậy, data context, cô lập authoring |
| SQL injection | SQL parser | Nối input vào `WHERE`/query text | Parameter binding, safe query builder |
| NoSQL injection | Filter/query parser | Nhận raw operators/expressions | Typed filter objects và allowlist |
| XPath injection | XPath parser | Nối user text vào expression | Variable binding hoặc compile AST hạn chế |
| XSS | Browser HTML/JS interpreter | Render untrusted data như markup/script | Contextual output encoding, safe DOM |
| Prompt injection | LLM/agent interpretation | Dữ liệu nguồn ngoài bị nâng thành chỉ dẫn tool | Tool authorization, provenance, action validation |

**Output encoding HTML không thay thế việc kiểm soát expression source.** Nếu một chuỗi đã được SpEL evaluate ở server, HTML encoding của output diễn ra **quá muộn** để ngăn EL injection. Ngược lại, biểu thức được đánh giá an toàn chưa chắc đầu ra HTML an toàn nếu nó tiếp tục được đưa vào DOM/`innerHTML` sai ngữ cảnh.

## 6. Dấu hiệu nhận diện trong code review

Những biểu hiện đáng chú ý:

1. API/endpoint có tham số `formula`, `condition`, `expression`, `rule` hoặc `predicate` được gửi nguyên vào expression engine.
2. Source expression được dựng bằng phép nối chuỗi, `String.format` hoặc template interpolation chứa giá trị ngoài.
3. Dữ liệu từ database, webhook hoặc file cấu hình được **đánh giá như expression** thay vì giá trị.
4. Một biểu thức được **render/evaluate lần hai**, nhất là sau khi output đã chứa input ngoài.
5. Framework tự parse annotation, attribute hoặc string configuration được dựng từ request.
6. Evaluation context được truyền cả `request`, `applicationContext`, database session, security object hay helper có side effects.
7. Một biến thể “sandbox” bị cấu hình để cho phép method/type access rộng hoặc dùng custom resolvers không kiểm soát.
8. Những API cho user viết condition nhưng không có giới hạn AST, depth, memory/time hoặc quyền dữ liệu.

### 6.1. Kiểm tra nguồn dữ liệu ở mỗi điểm chuyển đổi

~~~text
HTTP "condition"
  -> DTO validation
  -> lưu database như một string
  -> background worker đọc lại
  -> expressionParser.parseExpression(condition)
  -> evaluator có quyền truy cập dữ liệu tenant
~~~

Việc string đã được lưu qua prepared SQL **không giúp bảo vệ expression engine**. Dữ liệu vẫn là *untrusted input* tại lần sử dụng tiếp theo. Đây là một dạng **second-order expression injection**.

## 7. Anti-pattern SpEL: nhận raw expression từ request

~~~java
// Không an toàn: ví dụ để nhận diện lỗi, không triển khai với input ngoài.
ExpressionParser parser = new SpelExpressionParser();
StandardEvaluationContext context = new StandardEvaluationContext(rootObject);

String source = request.getParameter("filter");
Boolean allowed = parser.parseExpression(source)
                        .getValue(context, Boolean.class);
~~~

Đây là kiến trúc nguy hiểm vì:

- `source` là cú pháp của language, không phải một value để so sánh.
- `StandardEvaluationContext` hỗ trợ những tính năng mạnh của SpEL; object/root/resolvers được cấu hình sẽ ảnh hưởng mức độ khả dụng của expression.
- Một kết quả Boolean không chứng minh expression chỉ đọc hoặc vô hại.
- Nếu kết quả được dùng để quyết định **authorization**, người dùng có thể được trao quyền tự viết điều kiện cấp quyền.
- Nếu expression chạy trong process có quyền rộng, mức tác động còn tùy framework/runtime.

**Không sửa bằng việc chỉ kiểm tra expression có ký tự `(`, `T(`, `@` hay một từ khóa nào đó.** Denylist các fragment cú pháp dễ bị vượt qua ở những hệ DSL phức tạp và có thể chặn dữ liệu hợp lệ.

### 7.1. An toàn hơn khi yêu cầu chỉ là lọc theo trường

Thay vì cho phép một chuỗi SpEL tùy ý:

~~~json
{
  "filter": "#status == 'paid' and #total >= 100000"
}
~~~

API nên nhận dữ liệu có schema:

~~~json
{
  "status": "paid",
  "min_total_minor": 100000
}
~~~

Server có thể triển khai bằng **if/else và API truy vấn tham số hóa**:

~~~java
if (!ALLOWED_STATUSES.contains(filters.status())) {
    throw new IllegalArgumentException("Invalid status");
}
if (filters.minTotalMinor() < 0) {
    throw new IllegalArgumentException("Invalid minimum");
}

// Server kiểm soát predicate và authorization.
return orderService.findOrders(
    authenticatedTenantId,
    filters.status(),
    filters.minTotalMinor()
);
~~~

Cách này loại bỏ nhu cầu parse EL từ request. Một rule nhỏ có thể được thực hiện bằng code bình thường, dễ kiểm thử hơn và có bề mặt tấn công thấp hơn.

## 8. Dùng biểu thức cố định và binding variables

Khi thực sự cần expression engine, nguyên tắc tương tự parameter binding trong SQL là **giữ expression source cố định** và truyền values riêng.

### 8.1. Ví dụ SpEL dùng SimpleEvaluationContext

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class EligibilityRule {
    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    // Biểu thức do developer duyệt, không nhận từ HTTP.
    private static final Expression RULE =
        PARSER.parseExpression("#age >= 18 and #active == true");

    public static boolean isEligible(int age, boolean active) {
        if (age < 0 || age > 130) {
            throw new IllegalArgumentException("Invalid age");
        }

        SimpleEvaluationContext context =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();
        context.setVariable("age", age);
        context.setVariable("active", active);

        Boolean result = RULE.getValue(context, Boolean.class);
        return Boolean.TRUE.equals(result);
    }
}
~~~

Điểm đáng chú ý:

- `RULE` là literal được tạo từ **code tin cậy**.
- Input chỉ thay đổi values của `#age` và `#active`.
- `SimpleEvaluationContext` được thiết kế để hạn chế một số năng lực so với `StandardEvaluationContext`, ví dụ không hỗ trợ Java type references và constructors theo đặc tính của Spring SpEL; khả năng còn lại phụ thuộc cấu hình thực tế.
- Hàm kiểm tra miền tuổi vì **nghiệp vụ**, không phải để “escape” expression.
- Bản thân sample chỉ là **rule nghiệp vụ**. Nếu dùng để kiểm tra quyền thật, cần thêm authenticated actor, resource scope và chính sách authorization server.

**Cảnh báo:** không nên dùng `SimpleEvaluationContext` như cái cớ để cho client gửi raw expression. API này không tự cung cấp bảo đảm cô lập một ngôn ngữ lập trình tùy ý; những accessors/method resolvers được bật và object đưa vào context vẫn cần đánh giá.

### 8.2. Khi phải chọn giữa nhiều biểu thức

Có thể dùng **allowlist expression IDs**, không truyền expression text:

~~~java
private static final Map<String, String> RULES = Map.of(
    "adult_active", "#age >= 18 and #active == true",
    "senior_active", "#age >= 65 and #active == true"
);

String source = RULES.get(requestedRuleId);
if (source == null) {
    throw new IllegalArgumentException("Unsupported rule");
}

// Parse source do code server định nghĩa, bind variables riêng.
Expression expression = parser.parseExpression(source);
~~~

Trong production nên **compile/cache trước** các expressions cố định và kiểm thử mỗi rule, thay vì parse lại không cần thiết cho từng request. Lựa chọn ID không được phép bỏ qua quyền: user chỉ được dùng rule phù hợp role/tenant của mình.

## 9. Quyền và độ mạnh của EvaluationContext

Expression engine thường không chỉ đọc những scalar values. Nó có thể được phép truy cập property, map, object methods, type resolvers, constructors hoặc custom functions, tùy framework và context.

### 9.1. Vì sao context có thể làm tăng tác động?

Giả sử expression context expose:

~~~java
// Anti-pattern cho nguồn expression không đáng tin.
context.setVariable("request", request);
context.setVariable("app", applicationContext);
context.setVariable("database", entityManager);
context.setVariable("config", configuration);
context.setVariable("currentUser", userEntity);
~~~

Những object giàu tính năng có thể liên kết tới service, tài nguyên và secret. Nếu nguồn expression bị người không đáng tin kiểm soát, object graph trở thành một bề mặt quyền rộng hơn nhiều so với mục tiêu “kiểm tra điều kiện giá trị”.

**Nguyên tắc context tối thiểu:** chỉ expose các primitive/DTO cần thiết cho phép tính, ví dụ:

~~~java
context.setVariable("orderTotalMinor", authorizedTotalMinor);
context.setVariable("accountTier", validatedTier);
context.setVariable("isActive", isActive);
~~~

Không đưa toàn bộ request/session, bean factory, ORM session, filesystem service hoặc credentials vào context nếu rule không cần.

### 9.2. So sánh các kiểu context trong SpEL

| Context | Tính chất khái quát | Điểm cần đánh giá |
| --- | --- | --- |
| `StandardEvaluationContext` | SpEL tính năng rộng, có thể cấu hình resolvers/accessors | Source tin cậy, object exposure, method/type access |
| `SimpleEvaluationContext` | Tập tính năng SpEL hẹp hơn, ưu tiên data binding | Có bật custom methods/accessors không? Có loại trừ điều nguy hiểm theo threat model? |
| Context tự thiết kế/DSL | Chỉ field/operation rõ ràng do code quản lý | Cấu trúc AST, dữ liệu theo role và giới hạn tài nguyên |

**Không có cài đặt nào biến authorization thành không cần thiết.** Một expression bị hạn chế chỉ đọc vẫn có thể đọc dữ liệu không được phép nếu context cấp dữ liệu sai tenant.

### 9.3. Tuyệt đối không coi expression result là bằng chứng quyền

Nếu người dùng tự quyết định biểu thức cho phép mình truy cập tài nguyên, thì họ đang được quyền **định nghĩa chính sách**. Ngay cả khi expression engine không thể gọi phương thức nguy hiểm, việc đó vẫn là lỗi **authorization logic**.

Bảo mật phải dựa trên chính sách do server quản lý, ví dụ rule key được phê duyệt và resource ownership, chứ không phải Boolean do client tính bằng expression tùy chọn.

## 10. EL injection trong Jakarta EL / Unified EL

Jakarta EL có các khái niệm biểu thức trong view/component và APIs như `ExpressionFactory`, `ValueExpression`, `MethodExpression`, `ELContext` và những resolver tùy môi trường.

Ví dụ khái niệm với `${displayName}`:

~~~html
<!-- Cấu trúc view do developer kiểm soát. -->
<span>${displayName}</span>
~~~

Nguyên tắc đúng là cung cấp `displayName` như **giá trị dữ liệu** mà view đọc qua context/binding, thay vì dựng source của một EL expression mới từ request.

### 10.1. Anti-pattern: expression source động

~~~java
// Minh họa ý tưởng lỗi; loại context/resolver tùy framework.
String expressionText = request.getParameter("expression");

// Sai nếu request trực tiếp quyết định phần expression engine parse.
ValueExpression expr = expressionFactory.createValueExpression(
    elContext, expressionText, Object.class
);
Object value = expr.getValue(elContext);
~~~

Cách sử dụng expression API đúng hay sai còn phụ thuộc **nguồn của expressionText**. Một expression literal được developer định nghĩa có thể hợp lệ; một expression do client gửi tùy ý cần được coi là **mã không đáng tin**.

Không kết luận rằng Jakarta EL có cùng syntax, method access hoặc object resolution với SpEL. Cần đối chiếu **Jakarta EL version, application server, framework view, custom EL resolvers/functions và quyền process**.

### 10.2. Một biến text chứa cú pháp EL không nên bị evaluate lại

Giá trị literal `"${1 + 1}"` trong tên hiển thị phải giữ vai trò text nếu được đưa vào view như data. Vấn đề xuất hiện khi ứng dụng **parse lại data như expression source**, kể cả khi data đến từ database hoặc một bản dịch đã lưu trước đó.

## 11. OGNL và MVEL: cùng nguyên nhân, khác cú pháp

**OGNL** và **MVEL** là những công nghệ expression evaluation khác trong hệ sinh thái Java. Chúng có cú pháp và khả năng truy cập object khác SpEL/Jakarta EL, nhưng cùng tạo ra rủi ro khi một tác nhân không đáng tin được điều khiển **source expression**.

Những điểm cần đánh giá:

- Có đoạn code nào nhận một string rồi gọi hàm parse/evaluate OGNL/MVEL?
- Expression đến từ cấu hình tin cậy hay từ request, form field, file import, rule JSON, cookie hoặc database?
- Evaluation context chứa object nào? Có method invocation hay custom functions?
- Engine có cơ chế sandbox/policy cho property/method/type access không và đã cấu hình đúng phiên bản chưa?
- Có expression bị interpolate/parse nhiều lần không?
- Output được dùng để quyết định một giao dịch, một điều kiện truy cập hay chỉ hiển thị?

### 11.1. Nhầm lẫn với framework

Một ứng dụng có thể sử dụng OGNL gián tiếp qua framework web; không nhất thiết developer trực tiếp gọi `Ognl.parseExpression`. Tương tự, MVEL có thể nằm trong rule engine. **Rà soát điểm tích hợp, data bindings và các extension của framework**, không chỉ tìm một tên method duy nhất.

### 11.2. Giữ thông tin từ framework theo phiên bản

Các bản vá, giới hạn expression, default parser và interceptor thay đổi theo phiên bản framework. Không nên kết luận một dự án “an toàn trước EL injection” chỉ vì đang dùng một framework phổ biến hoặc vì đã tắt một tùy chọn không liên quan. Cần đánh giá **nguồn expression và evaluator thực sự đang chạy**.

## 12. EL trong template, cấu hình và security rules

### 12.1. Template rendering

Một template tin cậy có thể chứa biểu thức để hiển thị một thuộc tính. Nếu user text chỉ được truyền qua variable, đó là cách dùng bình thường. SSTI/EL injection xuất hiện khi một content field được đưa vào **template/expression source**.

Các điểm cần rà soát:

- Tạo template bằng phép nối chuỗi.
- Trả một render output rồi dùng engine parse lại.
- Render các bản dịch ngoài hoặc nội dung CMS như template source.
- Cho khách hàng sửa biểu thức trong một template dùng context đặc quyền.

### 12.2. Cấu hình động

Một hệ thống có thể lưu expressions trong cấu hình: điều kiện khởi chạy job, lựa chọn kênh gửi thông báo, đánh giá eligibility, định tuyến workflow. Cần phân biệt:

- **Operator nội bộ** có quyền thay đổi policy sau quy trình phê duyệt.
- **User ứng dụng** chỉ được chọn những rule đã công bố.
- **Input bên thứ ba** hoàn toàn không có quyền định nghĩa expression.

Nếu policy expression là một tài sản có thể chỉnh sửa, nó phải được quản trị như **source code/rule code**, gồm quyền sửa, review, versioning, test và khả năng rollback.

### 12.3. Security expressions

Một số framework dùng EL cho annotation hoặc quy tắc cấp quyền. Chúng chỉ nên được định nghĩa bởi **code/config tin cậy**, không được lắp từ chuỗi client. Nếu cần chính sách do người quản trị cấu hình, cần role rõ ràng, phê duyệt, giới hạn expression và test từng resource. Không đưa direct expression editor cho người dùng thông thường.

## 13. Khi người dùng thực sự cần viết công thức: thiết kế DSL hạn chế

Không phải tính năng nào cũng có thể chuyển thành một vài checkbox. Một nền tảng báo cáo có thể cho người dùng định nghĩa những điều kiện như:

~~~text
total_minor >= 100000 AND status == "paid"
~~~

Nhưng **không nhất thiết phải dùng SpEL/OGNL/MVEL với source raw** để thực hiện. Có thể dùng một **domain-specific language (DSL)** hoặc cây điều kiện JSON với phép toán hạn chế.

Ví dụ contract:

~~~json
{
  "all": [
    {"field": "status", "op": "eq", "value": "paid"},
    {"field": "total_minor", "op": "gte", "value": 100000}
  ]
}
~~~

Server có thể kiểm tra:

1. `field` chỉ là `status` hoặc `total_minor` theo role.
2. `op` chỉ thuộc enum hợp lệ cho **kiểu field**.
3. `value` có kiểu/range đúng.
4. Số node, độ sâu, số phần tử trong list và độ dài chuỗi có giới hạn.
5. Các biểu thức chỉ thực hiện **phép so sánh/logic**, không truy cập file, mạng, class, method hay reflection.
6. Các predicate tenant/ACL được áp đặt **độc lập** với toàn bộ bộ lọc do client chọn.
7. Bản thân DSL được **parse thành AST đã định nghĩa**, không biến thành raw code của engine mạnh hơn.

### 13.1. Ví dụ evaluator Python không dùng eval

~~~python
ALLOWED_STATUSES = {"pending", "paid", "cancelled"}
OPS = {"eq", "gte"}

def evaluate_predicate(rule: dict, order: dict) -> bool:
    if type(rule) is not dict or set(rule) != {"field", "op", "value"}:
        raise ValueError("Invalid rule schema")

    field = rule["field"]
    op = rule["op"]
    value = rule["value"]

    if field == "status" and op == "eq":
        if type(value) is not str or value not in ALLOWED_STATUSES:
            raise ValueError("Invalid status")
        return order["status"] == value

    if field == "total_minor" and op == "gte":
        if type(value) is not int or not 0 <= value <= 10**12:
            raise ValueError("Invalid amount")
        return order["total_minor"] >= value

    raise ValueError("Unsupported field/operator combination")
~~~

Đây là evaluator **rất nhỏ** cho hai loại predicate cố định. Nó không gọi `eval`, không parse code source và không có cơ chế gọi method tùy ý. Đối với AST với `all`/`any`, cần thêm validation về **độ sâu, số node và short-circuit semantics**, không chấp nhận recursive structure vô hạn.

Trong hệ thống multi-tenant, `order` phải được lấy từ nguồn đã xác thực quyền; evaluator không thay cho chính sách chọn records an toàn.

### 13.2. Khi bắt buộc dùng engine biểu thức

Nếu business thực sự cần ngôn ngữ expression mạnh:

- Coi expression source là **code cần phê duyệt**, không phải input thường.
- Tách **authoring** khỏi **executing** và định nghĩa roles.
- Dùng engine hỗ trợ **restricted syntax, explicit resolvers/accessors và context DTO** khi có thể.
- Không expose classes/constructors/method calls ngoài nhu cầu; tránh custom helpers có side effects.
- Áp sandbox OS/process với quyền file/network tối thiểu khi threat model yêu cầu.
- Giới hạn CPU, RAM, thời gian, độ sâu, output, số lần chạy và concurrency.
- Có cơ chế kiểm tra, publish và rollback.
- Test với biểu thức theo **version engine và runtime production**.

Không tự cho rằng `SimpleEvaluationContext`, một cờ sandbox hoặc denylist syntax là đủ để chạy arbitrary code từ user.

## 14. Canonicalization, encoding và nhiều lần evaluation

Một chuỗi có thể trải qua:

~~~text
HTTP decode → JSON parse → normalize → validate → database
    → background job → string interpolation → expression parse
~~~

Nếu validate ở đầu pipeline nhưng một tầng khác **decode/normalize/format** lại trước khi parse expression, giá trị cuối cùng có thể khác. Điều quan trọng nhất là **giữ nguyên vai trò data**, không dựa vào việc “chuỗi này đã được kiểm tra một lần”.

### 14.1. Double evaluation

Một cơ chế động đôi khi làm như sau:

~~~java
// Anti-pattern: lần 1 sinh ra chuỗi có thể mang source expression.
String first = renderSomeTemplateWithUserData(userValue);

// Lần 2 compile chuỗi đã chứa dữ liệu ngoài thành expression.
Object result = expressionParser.parseExpression(first).getValue(context);
~~~

Nếu `first` chứa cú pháp hợp lệ của engine, lần hai có thể biến **dữ liệu đã hiển thị** thành **lệnh biểu thức**. Đây là lỗi tương tự second-pass SSTI.

Phòng vệ: thiết kế pipeline để **parse một biểu thức đã tin cậy** và truyền values qua context, hoặc dùng **typed AST/data object** giữa các giai đoạn thay vì serialize code rồi parse lại.

### 14.2. Dữ liệu Unicode và ký tự đặc biệt

Dữ liệu có dấu nháy, dấu ngoặc, ký hiệu operator hay Unicode có thể hoàn toàn hợp lệ trong tên, ghi chú, email hoặc nhãn. Đừng “bỏ dấu đặc biệt” để sửa EL injection; giải pháp chính là **không compile những giá trị ấy**. Input validation chỉ nên giới hạn theo hợp đồng field và đơn vị phù hợp (bytes, code points, độ sâu cấu trúc).

## 15. Authorization và cô lập nhiều tenant

EL injection có thể trở nên nghiêm trọng hơn nếu evaluator có quyền đọc dữ liệu ngoài phạm vi của actor. Nhưng ngay cả khi không có injection cú pháp, một rule hợp lệ vẫn có thể **cho phép vượt quyền** nếu client được chọn resource/điều kiện phân quyền sai.

Giả sử API cho phép xem các đơn hàng trong tenant A. Không nên:

~~~text
Client cung cấp:
  expression = "true"

Backend:
  filter orders by user-provided expression
  -> trả tất cả đơn, kể cả tenant B
~~~

Cần thiết kế:

~~~text
Server:
  actor = authenticated identity
  allowedOrders = query scoped by tenant/ACL

Client:
  only optional filter choices

Server:
  result = allowedOrders filtered by validated choices
~~~

### 15.1. Phân tách policy bắt buộc khỏi filters

Một bộ lọc do người dùng tạo chỉ được **thu hẹp** tập dữ liệu họ đã có quyền, trừ khi nghiệp vụ chủ động cấp quyền khác. Client không được dùng `OR` ở cấp ngoài để bỏ qua tenant predicate, không được định nghĩa hàm đọc dữ liệu mới và không được xem expression trả Boolean như bằng chứng authorization.

### 15.2. Context object có thể là đường rò rỉ

Ngay cả evaluator chỉ được phép đọc property vẫn có thể tiếp cận thông tin nhạy cảm nếu object trong context chứa secret, đường dẫn nội bộ hoặc dữ liệu khác tenant. Hãy expose **DTO đã được authorize**, không expose toàn bộ entity/session/bean graph.

## 16. Logging và xử lý lỗi

Khi expression parse/evaluate thất bại, stack trace và thông báo lỗi có thể chứa:

- Nội dung source expression.
- Tên class, method, property và nội bộ framework.
- Dữ liệu nhạy cảm từ context.
- Input từ khách hàng hoặc secrets được nhúng sai chỗ.

Không trả raw exception đến API public. Trong log nội bộ, ưu tiên:

- `trace_id`, endpoint/operation, rule ID và version.
- Loại lỗi: invalid schema, unsupported rule, evaluation failed, timeout.
- Thời gian, số lần đánh giá và tài nguyên sử dụng.
- Actor/tenant identifier theo chính sách bảo mật và retention.

Tránh ghi nguyên expression source từ user nếu không cần để điều tra. Khi cần tái hiện lỗi, dùng dữ liệu giả và một test case tối thiểu. Log hiển thị trên dashboard vẫn cần output encoding để chống stored XSS.

## 17. Kiểm thử Expression Language injection an toàn

Không cần payload đọc file, truy cập hệ thống hay gọi phương thức nguy hiểm. Một biểu thức toán học vô hại đủ để kiểm tra liệu input đã bị engine coi là source thay vì data trong một trường hợp cụ thể.

### 17.1. Ma trận kiểm thử

| Tình huống | Đầu vào / setup | Kỳ vọng |
| --- | --- | --- |
| Giá trị giống expression | `"7 * 7"` trong field tên | Không bị đánh giá thành 49 |
| Chuỗi có syntax EL | `"${1+1}"`, `"#{1+1}"` như text | Không compile thành expression source ngoài ý định |
| Dấu nháy/ngoặc | Text hợp lệ chứa ký tự cú pháp | Vẫn là dữ liệu hoặc từ chối đúng schema |
| Rule ID hợp lệ | `"adult_active"` | Chọn source literal do server duyệt |
| Rule ID không hợp lệ | `"unknown"` | Bị từ chối trước evaluator |
| Field/operator DSL ngoài enum | `{"field":"...","op":"..." }` | Bị từ chối, không parse qua engine chung |
| Số quá lớn/list quá dài | Input vượt giới hạn | Không gây resource exhaustion |
| Context chứa secret | Test kiểm tra context construction | Không expose object/field không cần |
| Tenant khác | Actor A và resource B | Không dùng expression để vượt ACL |
| Double evaluation | Data đã qua render/DB | Không được compile lại |
| Method/property access | Expression source do user gửi | Không được đi vào evaluator hoặc bị sandbox/DSL chặn |
| Java framework version | Nâng engine/release | Evaluator config và hành vi kiểm thử lại |
| Error/log | Expression malformed | Không lộ source nhạy cảm/stack trace ra client |

**Không dùng “không có exception” làm oracle duy nhất.** Test cần xác minh kết quả, data provenance, role và side effects.

### 17.2. Test SpEL với source cố định

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class GreetingExampleTest {
    @Test
    void expressionLookingNameIsLiteral() {
        String input = "7 * 7";

        String result = GreetingExample.greeting(input);

        assertEquals("Xin chào 7 * 7", result);
        assertNotEquals("Xin chào 49", result);
    }

    @Test
    void typeLookingTextIsLiteral() {
        String input = "T(java.lang.Math).abs(-7)";

        String result = GreetingExample.greeting(input);

        assertEquals("Xin chào " + input, result);
    }

    @Test
    void excessiveInputIsRejected() {
        assertThrows(
            IllegalArgumentException.class,
            () -> GreetingExample.greeting("a".repeat(121))
        );
    }
}
~~~

Đây là test của **đúng một hàm** dùng source literal. Nó không tự chứng minh tất cả Spring controllers, rule engines hoặc template paths đều an toàn. Khi áp dụng thực tế, cần kiểm tra cả các điểm gọi `parseExpression` khác.

### 17.3. Test tích hợp trong luồng nghiệp vụ

1. Gọi API qua đường HTTP thật hoặc job queue với data giả.
2. Theo trace, xác định có chỗ nào input đi vào expression parser.
3. Kiểm tra expression source có **chỉ từ code/allowlist** và context có DTO giới hạn.
4. Thử chuỗi text chứa cú pháp EL vô hại; xác minh output giữ nguyên semantics.
5. Test quyền trên hai tenant và user role khác nhau.
6. Test giới hạn thời gian, kích thước và output trong worker nếu có user-authored formulas.
7. Xác minh lỗi parser không tiết lộ nội bộ/secret; log chỉ có metadata cần thiết.
8. Lặp lại sau nâng phiên bản engine, thay custom resolver hoặc thay đổi data model.

## 18. Case study: bộ lọc đơn hàng động bằng SpEL

Một sản phẩm cho phép khách hàng xem danh sách đơn hàng và lựa chọn điều kiện lọc. Phiên bản đầu nhận toàn bộ điều kiện dưới dạng expression string:

~~~json
{
  "expression": "#order.status == 'paid'"
}
~~~

Backend xử lý bằng `parser.parseExpression(request.expression)` và đánh giá trên mỗi `order`, với root object là entity giàu thuộc tính. Thiết kế này tạo ít nhất ba rủi ro:

- **EL injection:** client điều khiển expression source.
- **Data exposure:** expression có thể truy cập property/method ngoài trường lọc được phép tùy context.
- **Authorization / cost:** việc filter trong memory sau khi lấy dữ liệu có thể mở rộng tập đối tượng hoặc quét quá nhiều record.

### 18.1. Chuyển sang API filter có schema

~~~json
{
  "status": "paid",
  "min_total_minor": 100000,
  "sort": "newest",
  "limit": 50
}
~~~

Server:

1. Xác thực actor, xác định tenant/role.
2. Validate `status` theo enum, tiền theo số nguyên đơn vị nhỏ nhất, `sort` theo allowlist và `limit` có cap.
3. Dùng repository/query builder tạo SQL có **parameter binding** và predicate tenant/ACL bắt buộc.
4. Không đưa filter raw vào SpEL hoặc dynamic SQL.
5. Giới hạn kết quả và thời gian, kiểm tra dữ liệu trước khi trả về.

Đây vừa là cách phòng EL injection, vừa tránh **truy vấn dữ liệu quá rộng rồi filter bên ứng dụng**.

### 18.2. Nếu vẫn cần công thức tính giá

Có thể định nghĩa **rule ID** do server quản lý, ví dụ `"standard_discount"` và `"member_discount"`. Rule code chỉ được sửa trong quy trình kiểm duyệt; đơn hàng, số tiền, membership được truyền như values. Nếu cần rule do doanh nghiệp tự soạn, dùng **DSL hạn chế** và worker cô lập theo quyền, không để arbitrary SpEL chạy trên entity/bean graph.

### 18.3. Test tiêu chí chấp nhận

- Expression string raw từ request bị từ chối.
- Enum/DSL hợp lệ tạo kết quả đúng.
- Truy vấn luôn ràng buộc tenant/ACL trước filter tự chọn.
- Đầu vào chứa chuỗi giống cú pháp SpEL không đổi cấu trúc.
- Context không expose database, config, filesystem hoặc secrets.
- Timeout và giới hạn kết quả được thực thi.
- Không có side effects ngoài thao tác được API mô tả.

## 19. Những ngộ nhận phổ biến

**“EL chỉ là một công thức tính số, nên không thể nguy hiểm.”** Không. Khả năng engine phụ thuộc parser, context và các resolvers. Một số engine hỗ trợ property/method/type access; đánh giá input như source vẫn là rủi ro.

**“Dùng SimpleEvaluationContext là có thể nhận expression tùy ý.”** Không. Context hẹp hơn giúp giảm bề mặt nhưng không phải sandbox đầy đủ hoặc authorization policy. Cần giữ source tin cậy hay dùng DSL được giới hạn.

**“Bật autoescape HTML là đủ.”** Không. Autoescape làm việc ở output HTML; EL injection xảy ra khi expression được evaluate trên server.

**“Expression trả Boolean nên không có side effect.”** Không chắc. Việc đánh giá expression và các method/helper có thể mang side effects tùy engine/context. Đừng dựa vào kiểu kết quả.

**“Chặn dấu ngoặc hoặc chuỗi T( là xong.”** Denylist không bền và có thể chặn dữ liệu hợp lệ. Giải pháp là không parse input làm source, hoặc thiết kế restricted DSL có AST allowlist.

**“Expression trong config/DB là trusted.”** Không mặc định. Quyền ghi config/DB, nguồn đồng bộ, authoring workflow và bước đánh giá mới quyết định độ tin cậy.

**“SSTI và EL injection hoàn toàn giống nhau.”** Có giao nhau nhưng khác trọng tâm: SSTI qua template source, EL injection qua expression parser có thể tồn tại bên ngoài template.

**“Nếu không thể thực thi mã OS thì không có lỗ hổng.”** Không đúng. Đổi kết quả nghiệp vụ, truy cập property nhạy cảm, vượt quyền hoặc DoS có thể đã đủ nghiêm trọng.

**“Rule engine đã chạy trong container nên không cần giới hạn.”** Container có thể có quyền file/network rộng; cần kiểm soát context, sandbox, quotas và tenant authorization.

## 20. Checklist review Expression Language injection

1. **Nguồn:** expression source đến từ code, cấu hình được phê duyệt hay request/file/webhook/AI?
2. **Sink:** những chỗ gọi `parseExpression`, `createValueExpression`, `eval` hoặc API parser của framework là gì?
3. **Ranh giới:** user values được bind vào variables hay nối vào source trước khi compile?
4. **Engine/version:** SpEL, Jakarta EL, OGNL, MVEL hay engine tích hợp nào thực sự được dùng?
5. **Context:** object, root, methods, type resolvers, function resolvers, bean references nào được expose?
6. **Mode hạn chế:** SimpleEvaluationContext/sandbox/accessors có được cấu hình theo threat model không?
7. **Source policy:** rule IDs, template IDs hoặc AST do server kiểm soát và có quy trình phê duyệt không?
8. **Authentication/authorization:** expression có thể thay hoặc nới lỏng policy của actor/tenant không?
9. **Inputs:** kiểu, độ dài, enum, null, list/depth và canonicalization có rõ không?
10. **Double evaluation:** output đã chứa data ngoài có bị compile/evaluate lại không?
11. **Quyền process:** worker có quyền file/network/secret vượt nhu cầu không?
12. **Resource limits:** timeout, CPU/RAM, output size, depth, concurrency và retry có giới hạn không?
13. **Error/log:** stack trace, source expression hoặc context có bị lộ không?
14. **Tests:** có cả case user text giống expression, rule invalid, tenant khác và engine version upgrades không?
15. **Sink tiếp theo:** kết quả expression sang HTML/SQL/shell/AI có kiểm tra ngữ cảnh mới không?

## 21. Bài tập thực hành

### Bài 1 — Nhận diện điểm injection

~~~java
String formula = request.getParameter("formula");
Object result = parser.parseExpression(formula).getValue(context);
~~~

**Yêu cầu:** xác định nguồn không tin cậy và điểm bắt đầu dữ liệu trở thành cú pháp. Chuyển thiết kế sang một expression source cố định với variables hoặc rule ID đã allowlist.

### Bài 2 — So sánh expression và value

Một API có trường `customerName`. Người dùng nhập `7 * 7`.

**Yêu cầu:** trong cách dùng an toàn, kết quả của lời chào cần là `Xin chào 7 * 7` hay `Xin chào 49`? Giải thích vai trò của `parseExpression` và `context.setVariable`.

### Bài 3 — Cấu hình context

Một hệ thống cho user tự viết điều kiện trong SpEL và đưa vào context cả `applicationContext`, `database` và `request`.

**Yêu cầu:** chỉ ra rủi ro của từng object, đề xuất DTO tối thiểu, chế độ evaluation hạn chế và lựa chọn DSL thay thế.

### Bài 4 — Multi-tenant rule

Client được gửi một expression quyết định record nào có quyền xem, trong khi dữ liệu ở nhiều tenant.

**Yêu cầu:** thiết kế lại luồng sao cho server áp tenant/ACL bắt buộc trước mọi filter tự chọn; nêu test với hai tenant.

### Bài 5 — Second-order EL injection

Một chuỗi note được lưu an toàn bằng prepared SQL, nhưng background worker lấy ra rồi `parseExpression(note)` để tạo báo cáo.

**Yêu cầu:** giải thích vì sao SQL parameterization không đủ, xác định sink thứ hai và đề xuất render note như data hoặc chọn rule tin cậy.

## 22. Tổng kết

**Expression Language injection** là lỗi khi **dữ liệu không tin cậy được phân tích và đánh giá như expression source**. Nó có thể xuất hiện trong Java/Jakarta EL, SpEL, OGNL, MVEL, template engines, rule/config systems và các workflow tạo điều kiện động. Tác động tùy engine/context, từ sai kết quả tới lộ dữ liệu, vượt quyền, side effects hoặc DoS; không được mặc định luôn có hoặc không có khả năng thực thi mã.

Phòng vệ ưu tiên: **không parse expression từ input ngoài**, dùng source cố định hoặc rule ID đã kiểm duyệt, truyền values qua variables/context, tối thiểu hóa quyền và object exposure, và tách policy/tenant authorization khỏi filter tự chọn. Khi người dùng thực sự cần viết công thức, hãy thiết kế **DSL/AST hạn chế** hoặc một môi trường evaluation cô lập có giới hạn và quy trình kiểm duyệt.

Nguyên tắc của toàn module vẫn xuyên suốt: **dữ liệu an toàn ở một sink không tự an toàn ở sink khác**. Một chuỗi đã được lưu an toàn trong SQL hay hiển thị đúng trong HTML vẫn cần được giữ là **dữ liệu**, không được nâng thành expression, shell command, truy vấn LDAP/XPath hay chỉ dẫn có thẩm quyền cho AI agent.
