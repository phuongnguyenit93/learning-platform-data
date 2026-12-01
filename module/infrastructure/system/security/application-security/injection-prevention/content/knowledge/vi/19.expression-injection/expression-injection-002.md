# SpEL injection: không để dữ liệu trở thành biểu thức thực thi trong Spring

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **Spring Expression Language (SpEL)**, những nơi Spring có thể đánh giá biểu thức và vì sao dữ liệu do client kiểm soát không được trở thành **expression source**.
2. Phân biệt **literal/value**, **SpEL expression**, **template expression** và **evaluation context**, đặc biệt khi sử dụng `SpelExpressionParser`, `@Value`, `@PreAuthorize` hoặc một tích hợp của Spring.
3. Nhận diện luồng không an toàn `parseExpression(userInput)` và các biến thể nối chuỗi dữ liệu vào biểu thức, kể cả biểu thức được lưu trong database rồi chạy ở một job khác.
4. Thay việc biên dịch expression từ client bằng **biểu thức cố định + biến `#name`**, hoặc tốt hơn là API có kiểu/DSL giới hạn khi tính năng chỉ cần lọc và lựa chọn nghiệp vụ.
5. Giải thích sự khác biệt giữa `StandardEvaluationContext` và `SimpleEvaluationContext`, cùng giới hạn của việc hạn chế truy cập type, method, bean, property, constructor và object graph.
6. Thiết kế authorization, schema validation, giới hạn tài nguyên, logging và kiểm thử xác minh dữ liệu không được nâng thành code ở bất kỳ tầng nào.

Bài thuộc chương **Expression injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module nghiên cứu injection khi dữ liệu không tin cậy bị diễn giải như lệnh, truy vấn hoặc cú pháp thực thi, bao quát SQL/NoSQL, OS command, LDAP, XPath, template, XSS, prompt injection và các biện pháp tham số hóa, output encoding, kiểm thử, phòng vệ theo ngữ cảnh. Chủ đề trực tiếp của bài này là **SpEL injection**: giữ cú pháp biểu thức Spring ở nguồn đáng tin, không đưa chuỗi từ request, tài liệu, cấu hình người dùng hay hệ thống khác vào bộ đánh giá biểu thức như mã có thẩm quyền.

## 1. SpEL là gì và tại sao injection có thể xảy ra?

**SpEL** là một ngôn ngữ biểu thức được Spring Framework sử dụng trong những ngữ cảnh như cấu hình, truy cập thuộc tính object, điều kiện, lựa chọn dữ liệu và quy tắc bảo mật. Tập tính năng thực tế phụ thuộc **phiên bản Spring**, parser, evaluation context và thành phần tích hợp.

Ví dụ SpEL đơn giản:

~~~text
1 + 2
name == 'alice'
active and score >= 10
#requestedName
name == #requestedName
~~~

Không nên coi SpEL chỉ là một “filter string” vô hại. Khi được dùng với một evaluation context giàu khả năng, ngôn ngữ biểu thức có thể hỗ trợ tham chiếu kiểu, gọi method, truy cập property, gọi constructor hoặc truy cập Spring bean nếu context cho phép.

Một ứng dụng có thể có nhu cầu hợp lệ: “lọc tài khoản theo tên”. Nếu backend viết **một biểu thức cố định** rồi truyền tên cần tìm dưới dạng giá trị, dữ liệu không làm đổi cú pháp. Ngược lại, nếu backend nhận nguyên expression từ request và gọi `parseExpression`, người dùng đã được quyền quyết định **cái gì sẽ được tính toán**.

### Dấu hiệu nhận diện quan trọng

~~~java
// Cần nghi ngờ khi expressionSource lấy từ nguồn chưa đáng tin.
Expression expression = parser.parseExpression(expressionSource);
Object result = expression.getValue(context, rootObject);
~~~

Điểm nguy hiểm không nằm ở từ khóa `parseExpression` tự thân: SpEL là tính năng hợp pháp của Spring. Nó nằm ở **nguồn của expressionSource** và **quyền mà evaluation context trao cho expression**.

## 2. Các thành phần trong một lần đánh giá SpEL

~~~mermaid
flowchart TD
    A["HTTP / JSON / dữ liệu đã lưu"] --> B["Parse + validate schema"]
    B --> C["Giá trị dữ liệu"]
    D["Biểu thức SpEL cố định do code duyệt"] --> E["SpEL parser"]
    E --> F["Compiled/parsed Expression"]
    C --> G["Evaluation variables hoặc typed DTO"]
    G --> H["EvaluationContext hạn chế"]
    F --> H
    H --> I["Kết quả"]
    J["Authorization + quyền với resources"] --> I
~~~

Các khái niệm:

| Thành phần | Mô tả | Ai được quyết định? |
|---|---|---|
| Expression source | Chuỗi cú pháp như `name == #needle` | Code hoặc cấu hình thật sự đáng tin |
| Parser | `SpelExpressionParser` chuyển source thành expression | Backend chọn và cấu hình |
| Evaluation context | Giới hạn object, variables, property/method/type/bean resolution | Backend, không phải client |
| Root object | Đối tượng làm dữ liệu đầu vào của expression | Backend chọn DTO/đối tượng đã lọc quyền |
| Variable | Giá trị được tra qua `#name` | Có thể đến từ client **sau validation** |
| Type/bean/method access | Khả năng gọi mã hoặc truy cập thành phần ứng dụng | Bị giới hạn theo nhu cầu; không tự cấp quyền |
| Kết quả | Giá trị hoặc điều kiện sau đánh giá | Phải xác thực theo nghiệp vụ trước khi dùng tiếp |

Một expression có thể cố định nhưng **root object quá rộng** cũng mở ra rủi ro: biểu thức dù được duyệt vẫn có thể đọc thuộc tính nhạy cảm nếu backend truyền vào một service, security context hoặc entity có dữ liệu không thuộc quyền. Bảo vệ phải xét đồng thời **source, context, input và output**.

## 3. Thế nào là SpEL injection?

Một lỗ hổng thường xuất hiện khi **chuỗi có nguồn không tin cậy** được dùng làm biểu thức SpEL hoặc được nối vào một biểu thức do server tạo rồi parse lại. Khác với việc chọn một giá trị, điều này cho phép input ảnh hưởng tới **AST và hành vi của expression evaluator**.

Ví dụ một endpoint dự kiến nhận `filter` với giá trị mô tả trạng thái:

~~~json
{
  "filter": "active"
}
~~~

Nhưng mã backend làm:

~~~java
// SAI: mọi chuỗi mà caller gửi sẽ được biên dịch như SpEL.
String source = request.getFilter();
SpelExpressionParser parser = new SpelExpressionParser();
Expression expression = parser.parseExpression(source);

Boolean allowed = expression.getValue(
    new StandardEvaluationContext(account),
    Boolean.class
);
~~~

Người dùng không còn chỉ gửi trạng thái `active`; họ có thể gửi **một biểu thức khác**, chẳng hạn biểu thức boolean hay phép tính mà parser hỗ trợ. Nếu hệ thống còn cấp quyền gọi method/type/bean, bề mặt có thể rộng hơn nhiều so với thay đổi kết quả lọc.

### Ví dụ kiểm thử không gây tác động phá hoại

~~~text
Đầu vào mong đợi: "active"
Đầu vào trông như expression: "1 + 2"
~~~

Trong đường code đang parse raw input như SpEL, chuỗi thứ hai có thể được đánh giá thành số `3` thay vì được hiểu là một giá trị status. Ví dụ này đủ chứng minh **ranh giới dữ liệu/cú pháp đã bị đảo** trong một hàm test kiểu `Object`; nó không tự chứng minh khả năng thực thi lệnh hệ điều hành.

Nếu code yêu cầu kết quả Boolean, biểu thức số có thể gây lỗi chuyển kiểu; điều đó không làm thiết kế an toàn. Một input khác có thể thuộc kiểu Boolean hoặc phù hợp ngữ cảnh mà application đang đánh giá.

## 4. Không nhầm parse expression và dùng giá trị làm variable

Hai cách viết có ý nghĩa bảo mật hoàn toàn khác nhau:

~~~java
// SAI: client được quyết định cả biểu thức.
Expression e = parser.parseExpression(requestedText);

// ĐÚNG HƯỚNG: expression source là hằng số do code định nghĩa.
Expression e = parser.parseExpression("name == #requestedName");
~~~

Ở cách thứ hai, `#requestedName` là một **variable reference cố định trong cú pháp**, còn giá trị được gán riêng trong evaluation context:

~~~java
EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();
context.setVariable("requestedName", validatedName);

Boolean matched = e.getValue(context, accountView, Boolean.class);
~~~

Đây là một hình thức **tách dữ liệu khỏi biểu thức**, tương tự về mục tiêu với parameter binding trong SQL hoặc XPath variable binding. Tuy nhiên, **API SpEL không đồng nhất với prepared statement SQL**: không nên coi `#name` là cơ chế bảo vệ mọi chức năng của engine nếu expression source, root object hoặc context vẫn bị client kiểm soát.

### Một giá trị chứa cú pháp vẫn chỉ là giá trị

~~~text
requestedName = "O'Neil"
requestedName = "1 + 2"
requestedName = "name == 'alice'"
~~~

Khi từng chuỗi được truyền dưới dạng giá trị cho biến `#requestedName`, biểu thức `name == #requestedName` chỉ so sánh `name` với **chuỗi nguyên văn**. Không có lần parse mới đối với nội dung của biến trong thiết kế này.

**Cảnh báo:** nếu ở bước sau code lại lấy `context.getVariable("requestedName")`, biến thành chuỗi expression và gọi `parseExpression`, ranh giới sẽ bị phá ở bước sau. Phải kiểm tra **toàn bộ luồng dữ liệu**.

## 5. Ví dụ Java: expression cố định + SimpleEvaluationContext

Ví dụ dưới dùng một DTO nhỏ, chỉ đưa vào evaluator trường dữ liệu cần so sánh. Java 17 và phiên bản Spring Framework phù hợp với các API SpEL được minh họa.

~~~java
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class SafeCustomerMatcher {
    // Biểu thức do developer quyết định, không nhận từ request.
    private static final Expression NAME_EQUALS =
        new SpelExpressionParser().parseExpression(
            "name == #requestedName"
        );

    public static final class CustomerView {
        private final String name;

        public CustomerView(String name) {
            this.name = name;
        }

        public String getName() {
            return name;
        }
    }

    public boolean matches(CustomerView customer, String rawName) {
        if (customer == null) {
            throw new IllegalArgumentException("Missing customer");
        }
        if (rawName == null || rawName.length() > 100) {
            throw new IllegalArgumentException("Invalid name");
        }

        // Context chỉ hỗ trợ data binding ở mức truy cập đọc.
        EvaluationContext ctx =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        // rawName là giá trị; nó không được chèn vào expression text.
        ctx.setVariable("requestedName", rawName);
        Boolean result = NAME_EQUALS.getValue(
            ctx,
            customer,
            Boolean.class
        );
        return Boolean.TRUE.equals(result);
    }
}
~~~

Ví dụ:

~~~java
SafeCustomerMatcher matcher = new SafeCustomerMatcher();
var customer = new SafeCustomerMatcher.CustomerView("O'Neil");

boolean first = matcher.matches(customer, "O'Neil");
boolean second = matcher.matches(customer, "1 + 2");

// first == true; second == false.
~~~

Trong mã trên:

1. `NAME_EQUALS` được tạo **một lần từ chuỗi hằng số**.
2. Client chỉ có khả năng cung cấp giá trị của `requestedName`, đã được kiểm tra kiểu và độ dài.
3. DTO chỉ có property `name`; không đưa bean factory, datasource hoặc entity chứa bí mật vào root object.
4. `SimpleEvaluationContext.forReadOnlyDataBinding()` dùng mức truy cập property phục vụ data binding và hạn chế nhiều tính năng nâng cao so với `StandardEvaluationContext`.
5. Context mới được tạo theo lần gọi; không tái sử dụng context mutable cùng các biến khác nhau giữa nhiều request.
6. Quyền xem customer **chưa được chứng minh** bởi `matches`. Tầng gọi phải xác nhận người dùng được truy cập customer đó trước khi đưa nó vào evaluation.

Nếu nghiệp vụ chỉ cần so sánh tên, mã Java đơn giản `customer.getName().equals(rawName)` thường **dễ hiểu và ít rủi ro hơn SpEL**. Ví dụ dùng SpEL để chỉ ra phương pháp khi hệ thống thực sự cần language này.

## 6. SimpleEvaluationContext và StandardEvaluationContext

Spring cung cấp các mô hình evaluation context với mức năng lực khác nhau.

| Khía cạnh | StandardEvaluationContext | SimpleEvaluationContext |
|---|---|---|
| Mục đích | Đánh giá SpEL đầy đủ, linh hoạt | Tập tính năng giới hạn cho data binding |
| Root/variables | Có | Có, trong giới hạn context |
| Property access | Có thể cấu hình resolver | Cấu hình qua builders cho data binding / property access |
| Type reference | Có thể khả dụng qua type locator | Không hỗ trợ các tham chiếu type như context đầy đủ |
| Constructor invocation | Có khả năng theo cấu hình engine | Không hỗ trợ constructor references |
| Bean references | Có thể dùng khi có BeanResolver | Không hỗ trợ bean references |
| Method invocation | Có trong context đầy đủ | Chỉ khi cấu hình phương án cho phép, ví dụ instance methods |
| Trường hợp nên dùng | Biểu thức đáng tin và cần tính năng đầy đủ | Biểu thức được duyệt cần quyền biểu thức hẹp |

`SimpleEvaluationContext` là **phòng vệ chiều sâu**, không phải chứng minh rằng mọi expression do user viết đều an toàn. Nó vẫn là một expression evaluator với quyền truy cập những property/operation đã bật. Nếu dữ liệu trong root object chứa thông tin nhạy cảm, người dùng được quyền viết expression tự do vẫn có thể ảnh hưởng cách truy xuất những thông tin đó hoặc tiêu thụ tài nguyên.

### Ví dụ nguy hiểm khi dùng StandardEvaluationContext

~~~java
// SAI nếu rawExpression đến từ client.
StandardEvaluationContext ctx =
    new StandardEvaluationContext(sensitiveService);

Object value = new SpelExpressionParser()
    .parseExpression(rawExpression)
    .getValue(ctx);
~~~

Context đầy đủ có thể hỗ trợ lời gọi method, property traversal và các tính năng khác. Trên một số môi trường, hỗ trợ type reference/constructor/bean resolver còn mở bề mặt đáng kể. Mức tác động phụ thuộc Spring version, cấu hình context, root object và quyền của tiến trình.

Không nên hiểu rằng `new StandardEvaluationContext()` tự động cho mọi expression quyền đọc bất kỳ Spring bean: **bean access thường cần `BeanResolver` thích hợp**. Cũng không suy ra rằng mọi chuỗi expression là remote code execution; cần đánh giá khả năng của context thực tế.

## 7. Những cú pháp SpEL cho thấy đây không chỉ là tìm kiếm string

Một vài ví dụ minh họa **khả năng ngôn ngữ** theo ngữ cảnh engine hỗ trợ:

~~~text
name                   // truy cập property trên root object
#requestedName         // giá trị variable
name == #requestedName // so sánh
score > 10             // boolean expression
T(java.lang.Math).abs(-7) // tham chiếu type và gọi method tĩnh
new java.lang.String('demo') // constructor expression
~~~

Những cú pháp cuối nhằm giải thích **tính năng của SpEL**, không phải một danh sách phép toán được phép cho client. Với `StandardEvaluationContext` có đủ resolver, chúng có thể được hỗ trợ; `SimpleEvaluationContext` giới hạn type/constructor references.

Nếu một expression được phép tham chiếu object hay class nhạy cảm, khả năng đọc property hoặc gọi method có thể làm tăng hậu quả. Vì thế:

- Không để user kiểm soát `T(...)` type names hoặc constructor source.
- Không cấp `BeanResolver` cho expression không cần bean.
- Không đưa datasource, service, credentials, request/response hoặc application context vào root nếu không thực sự cần.
- Không mở method invocation nếu chỉ cần đọc một property có kiểu.
- Không giả định cấm một vài từ như `T(`, `new` hoặc `class` là biện pháp hoàn chỉnh.

## 8. ParserContext và template expressions: một ranh giới dễ nhầm

SpEL có thể được dùng dưới dạng **biểu thức thuần** hoặc **template expression** nhúng giữa văn bản. Ví dụ dùng parser với `ParserContext.TEMPLATE_EXPRESSION`:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.common.TemplateParserContext;
import org.springframework.expression.spel.standard.SpelExpressionParser;

SpelExpressionParser parser = new SpelExpressionParser();
Expression template = parser.parseExpression(
    "Hello #{#displayName}",
    new TemplateParserContext()
);
~~~

Với template parser context tiêu chuẩn, `#{...}` xác định **đoạn SpEL cần đánh giá**, còn phần văn bản ngoài delimiters là literal. Nhưng nếu **cả template source** lấy từ user, user có thể tác động tới chỗ đặt delimiters và nội dung expressions.

Thiết kế phù hợp:

~~~java
// Template cố định.
Expression template = parser.parseExpression(
    "Hello #{#displayName}",
    new TemplateParserContext()
);

EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();
context.setVariable("displayName", validatedName);

String output = template.getValue(context, String.class);
~~~

Lúc này tên người dùng là **variable value**, không được parse lại để tìm `#{...}`. Nếu nội dung của `validatedName` là một chuỗi trông như template syntax, nó vẫn là dữ liệu khi được chèn qua variable ở lần đánh giá này.

### Không tự nối template source từ request

~~~java
// SAI nếu rawDisplayName do client điều khiển.
String templateText = "Hello " + rawDisplayName;
Expression template = parser.parseExpression(
    templateText,
    new TemplateParserContext()
);
~~~

Nếu một giá trị chứa cú pháp template mà evaluator nhận diện, data có thể được nâng thành expression. Điều này khác với việc biểu thức cố định tham chiếu biến `#displayName`.

**Lưu ý:** delimiter mặc định `#{...}` của SpEL template context không giống mọi biểu thức template của mọi hệ thống. Thymeleaf, JSP EL, Spring Security và các thành phần tích hợp có cú pháp/đường đánh giá khác nhau; phải kiểm tra chính nơi phát sinh evaluation sink.

## 9. @Value và cấu hình Spring: khi nào phải xem như nguồn code?

Trong Spring, annotation `@Value` có thể dùng **placeholder** hoặc **SpEL**:

~~~java
@Value("#{2 * 3}")
private int computed;

@Value("some-literal")
private String plainText;
~~~

Cũng có cấu hình theo cơ chế **property placeholder**:

~~~java
@Value("${app.display-name:Default Application}")
private String applicationName;
~~~

Ở đây `${app.display-name:Default Application}` là cú pháp property placeholder của Spring, **không phải chính biểu thức SpEL `#{...}`**. Cần phân biệt property resolution với expression evaluation, lưu ý rằng một số tích hợp có thể xử lý nhiều giai đoạn và cách cấu hình cụ thể có thể khác giữa các phiên bản Spring.

Trong ứng dụng thực:

- `@Value("#{...}")` có thể được đánh giá khi Spring tạo/configure bean, tùy nơi annotation được xử lý.
- Một chuỗi cấu hình có nội dung giống expression **không mặc định** được parse thành SpEL ở mọi API; nguy cơ xuất hiện ở **đường code biến chuỗi thành expression source**.
- Nếu hệ thống cho tenant/admin chỉnh những cấu hình được dùng làm SpEL source, đây là một bề mặt code-selection/expression-injection cần model quyền riêng.
- Không nên đưa input HTTP trực tiếp vào quá trình tạo/đánh giá cấu hình expression.
- Không dùng phép thay chuỗi trong `@Value` template để ghép tên class, bean hoặc property path tùy ý từ user.

Chọn **kiểu cấu hình có schema rõ** (enum, boolean, integer, list các lựa chọn hợp lệ) thay vì lưu nguyên SpEL string nếu nghiệp vụ chỉ cần một giá trị.

## 10. @PreAuthorize và biểu thức bảo mật: không trộn cú pháp với dữ liệu

Spring Security có thể dùng SpEL hoặc các biểu thức theo cơ chế method security cho annotation như `@PreAuthorize`:

~~~java
@PreAuthorize("hasAuthority('REPORT_EXPORT')")
public byte[] exportReport(String reportId) {
    // Implementation cần kiểm quyền trên chính reportId nếu chính sách yêu cầu.
    return service.export(reportId);
}
~~~

Biểu thức trong annotation được viết **tĩnh trong source code**, nên client không trực tiếp chọn expression source trong ví dụ. Nếu các thành phần security expression references được framework cung cấp như `authentication`, `principal` hoặc method parameters, kết quả còn phụ thuộc cấu hình security.

### Phân biệt kiểm tra capability và object authorization

Một người có authority `REPORT_EXPORT` chưa chắc có quyền xuất **mọi report ID**:

~~~java
@PreAuthorize(
    "hasAuthority('REPORT_EXPORT') and " +
    "@reportAccess.canExport(authentication, #reportId)"
)
public byte[] exportReport(String reportId) {
    return service.export(reportId);
}
~~~

Ví dụ giả định Spring Security method security được bật, bean `reportAccess` có sẵn cho expression handler và `canExport` kiểm tra resource/tenant trên backend. Đây là **biểu thức cố định** do developer viết; `#reportId` là method argument data, không phải SpEL source do client tự tạo.

Không xây annotation/security expression bằng cách nối `reportId` từ request thành string rồi parse trong một authorization evaluator tùy biến. Không dùng một biểu thức hợp lệ để suy ra user được quyền nạp mọi bean hoặc đọc mọi property. Nếu dự án sử dụng cấu trúc permission rules động do admin cấu hình, cần ranh giới và quy trình phê duyệt riêng.

## 11. BeanResolver, type access và root object: hạn chế bề mặt thực thi

Trong evaluation context mạnh, expression có thể truy cập properties và gọi methods; một số context được cấu hình với `BeanResolver` để tham chiếu bean. Các quyền này cần được xem như **khả năng thực thi** hơn là tiện ích string formatting.

~~~java
// Minh họa context có root là một đối tượng có nhiều quyền.
StandardEvaluationContext ctx =
    new StandardEvaluationContext(applicationService);
~~~

Nếu `applicationService` có public methods thao tác file, database hoặc tài khoản, expression evaluator giàu khả năng có thể mở ra đường truy cập không dành cho người dùng. Những biện pháp giảm bề mặt:

1. **Không truyền root object nhạy cảm.** Chuyển sang DTO chỉ chứa các field đã được phép.
2. **Dùng SimpleEvaluationContext** theo nhu cầu data binding nếu ứng dụng cần expression đơn giản.
3. **Không cài BeanResolver** nếu chức năng không sử dụng bean references.
4. **Không bật method invocation tùy ý** nếu chỉ cần so sánh thuộc tính.
5. **Không dùng StandardEvaluationContext** cho raw expression do client tự viết; tách quyền của context khỏi quyền của request.
6. **Hạn chế type/package resolution và property access** trong những trường hợp biểu thức được tin cậy nhưng cần sandbox tương đối; phải kiểm chứng bằng test theo phiên bản.

Ngay cả một context giới hạn vẫn có thể cần bảo vệ **CPU, thời gian đánh giá và số lần truy cập dữ liệu**. Chỉ dựa vào một danh sách API bị tắt mà không giới hạn nguồn dữ liệu và tài nguyên không phải một thiết kế toàn diện.

## 12. Nối chuỗi vào biểu thức: “escape nháy” không phải binding

Một lỗi phổ biến xuất hiện khi developer muốn so sánh với một tên do request cung cấp:

~~~java
// SAI: rawName trở thành một phần của SpEL source.
String source = "name == '" + rawName + "'";
Expression expression = parser.parseExpression(source);
~~~

Với dữ liệu hợp lệ như `O'Neil`, một literal được đặt trong nháy đơn đã có thể gây lỗi parse nếu không xử lý escape. Một chuỗi trông giống biểu thức còn có thể khiến parser diễn giải sai ý định ban đầu.

**Tự escape các dấu nháy không phải giải pháp ưu tiên** vì:

- Phải biết đúng ngữ pháp literal của phiên bản SpEL, kể cả template context và các bước decoding.
- Có thể có nhiều lớp parser; dữ liệu được escape cho một ngữ cảnh không an toàn ở ngữ cảnh khác.
- Tên property, method hoặc type không phải string literal; escaping literal không bảo vệ chúng.
- Nếu một thư viện tiện ích giải mã hay tái parse sau đó, escape trước có thể mất tác dụng.
- Việc escape không kiểm quyền trên root object hoặc những method mà expression được phép gọi.

Giải pháp là **biểu thức cố định và variable value**:

~~~java
Expression expression =
    parser.parseExpression("name == #requestedName");

EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();
context.setVariable("requestedName", rawName);

Boolean found =
    expression.getValue(context, approvedCustomerView, Boolean.class);
~~~

Nếu logic chỉ so sánh string đơn giản, **không dùng SpEL** còn dễ review hơn:

~~~java
boolean found =
    java.util.Objects.equals(
        approvedCustomerView.getName(),
        rawName
    );
~~~

Nguyên tắc: **chỉ dùng expression evaluator khi thật sự cần một ngôn ngữ biểu thức**, và không nâng dữ liệu lên vai trò cú pháp chỉ để tiết kiệm vài dòng code.

## 13. Vì sao blacklist và regex không giải quyết được SpEL injection?

Giả sử một API cho phép người dùng gửi raw expression, rồi backend loại vài token:

~~~java
// SAI: ví dụ kiểm tra blacklist mang tính minh họa.
if (rawExpression.contains("T(") ||
    rawExpression.contains("new ") ||
    rawExpression.contains("@")) {
    throw new IllegalArgumentException("Rejected");
}
Expression expression = parser.parseExpression(rawExpression);
~~~

Vấn đề:

1. SpEL là một ngôn ngữ thực sự: nhiều biểu thức **không chứa những từ khóa bị chặn** vẫn làm đổi logic.
2. Chuỗi có thể đi qua JSON/URL decoding, Unicode escapes, normalization, template parsing hoặc nguồn dữ liệu khác trước khi được đánh giá.
3. Một token có ý nghĩa khác nhau giữa expression string, template expression, property reference và method invocation.
4. Phiên bản Spring và những extension/custom resolvers có thể hỗ trợ cú pháp hoặc chức năng khác.
5. Blacklist không giải quyết quyền của root object, method, bean, type hoặc dữ liệu kết quả.

Regex chỉ cho phép chữ, số hoặc dấu chấm cũng không chứng minh an toàn: một **property path hợp lệ về định dạng** vẫn có thể chỉ tới object nhạy cảm. Cần **allowlist về ngữ nghĩa**, không chỉ xác minh biểu diễn string.

Một regex có thể là lớp **validation phụ** cho một alias nghiệp vụ như `status`, nhưng không nên được sử dụng để biện hộ cho `parseExpression(userString)`.

## 14. Nếu người dùng cần lọc động: dùng DSL có giới hạn

Nhiều ứng dụng dùng SpEL vì muốn nhận từ client một “biểu thức lọc” linh hoạt. Thực tế tính năng có thể chỉ cần:

~~~json
{
  "field": "status",
  "operator": "eq",
  "value": "active"
}
~~~

Thay vì client gửi:

~~~json
{
  "expression": "status == 'active'"
}
~~~

hãy tạo một **domain-specific language (DSL)** nhỏ với schema tường minh:

~~~text
field    ∈ {status, category, priority}
operator ∈ {eq, neq}
value    phải đúng kiểu và enum/range theo field
~~~

Sau đó server tự xử lý:

~~~java
public record FilterRequest(
    String field,
    String operator,
    String value
) {}

public final class SafeFilter {
    public static boolean matches(
            FilterRequest request,
            SafeItem item) {

        if (request == null || item == null) {
            throw new IllegalArgumentException("Missing filter or item");
        }
        if (request.field() == null ||
            request.operator() == null ||
            request.value() == null) {
            throw new IllegalArgumentException("Missing field");
        }

        String actual = switch (request.field()) {
            case "status" -> item.getStatus();
            case "category" -> item.getCategory();
            default -> throw new IllegalArgumentException(
                "Unsupported field"
            );
        };

        return switch (request.operator()) {
            case "eq" -> java.util.Objects.equals(
                actual, request.value()
            );
            case "neq" -> !java.util.Objects.equals(
                actual, request.value()
            );
            default -> throw new IllegalArgumentException(
                "Unsupported operator"
            );
        };
    }
}
~~~

`SafeItem` là DTO giả định của hệ thống với các getter `getStatus()` và `getCategory()`. Để chạy production, thêm validation theo enum/kiểu từng field, giới hạn số lượng filter, kiểm soát logic AND/OR và quyền đối với những field được phép xem. Ví dụ code **không cần gọi SpEL** vì nghiệp vụ không đòi ngôn ngữ đủ mạnh.

### Nếu cần nhiều điều kiện

Thay vì chuỗi SpEL tự do, định nghĩa cấu trúc JSON rõ ràng:

~~~json
{
  "all": [
    { "field": "status", "op": "eq", "value": "active" },
    { "field": "priority", "op": "gte", "value": 2 }
  ]
}
~~~

Server cần giới hạn độ sâu AST, số node, field, operators, kiểu và chi phí truy vấn; kết hợp bộ lọc người dùng với **authorization scope** bắt buộc. Có thể biên dịch DSL thành Java predicate, Criteria API, MongoDB filter builder hoặc expression **do server kiểm soát**. Không xây SpEL source bằng cách nối raw JSON field/operator để “chuyển đổi” DSL.

## 15. Nếu bắt buộc chọn expression: map exact key sang biểu thức tĩnh

Một hệ thống có thể cần 3 quy tắc được duyệt:

| Key client | Ý nghĩa nghiệp vụ | Biểu thức do server sở hữu |
|---|---|---|
| `isActive` | Tài khoản đang hoạt động | `active == true` |
| `hasScore` | Điểm đạt ngưỡng | `score >= #minimumScore` |
| `nameMatch` | Tên bằng chuỗi yêu cầu | `name == #requestedName` |

Không làm:

~~~java
// SAI: client tự chọn expression source.
Expression selected = parser.parseExpression(request.getExpression());
~~~

Hãy dùng exact mapping:

~~~java
import java.util.Map;
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;

public final class ExpressionRegistry {
    private static final SpelExpressionParser PARSER =
        new SpelExpressionParser();

    private static final Map<String, Expression> APPROVED =
        Map.of(
            "isActive", PARSER.parseExpression("active == true"),
            "hasScore", PARSER.parseExpression(
                "score >= #minimumScore"
            ),
            "nameMatch", PARSER.parseExpression(
                "name == #requestedName"
            )
        );

    public static Expression select(String key) {
        if (key == null || !APPROVED.containsKey(key)) {
            throw new IllegalArgumentException("Unsupported rule");
        }
        return APPROVED.get(key);
    }
}
~~~

Các expressions được parse **từ chuỗi hằng số** khi khởi tạo registry. Việc đưa values cho `#minimumScore` hoặc `#requestedName` phải theo type/schema tương ứng và sử dụng evaluation context hạn chế. Nếu người dùng không có quyền dùng rule `hasScore`, backend phải kiểm **quyền** ngoài việc key tồn tại trong map.

Không lấy `request.rule` rồi tự nối `"." + request.field` vào expression, không thêm package prefix và không fallback sang `parseExpression(request.rule)` nếu key không được tìm thấy.

## 16. Không để client chọn object graph để evaluation

Giả sử expression source đã cố định:

~~~text
name == #requestedName
~~~

Nhưng code lại đưa một entity rất lớn làm root object:

~~~java
// Cần xem xét: service/entity có thể chứa nhiều dữ liệu hơn expression cần.
Expression expression = parser.parseExpression(
    "name == #requestedName"
);
Boolean result = expression.getValue(
    context,
    fullCustomerEntity,
    Boolean.class
);
~~~

Nếu expression hoàn toàn cố định như ví dụ này, bản thân nó không cho user tự duyệt các field khác. Nhưng thiết kế **root object quá rộng** làm gia tăng tác động khi expression hoặc framework thay đổi, khi có custom resolver/method, hoặc khi có bug cho phép chọn biểu thức khác.

Ưu tiên tạo DTO nhỏ:

~~~java
public final class CustomerNameView {
    private final String name;

    public CustomerNameView(String name) {
        this.name = name;
    }

    public String getName() {
        return name;
    }
}
~~~

Quy tắc:

- Đánh giá trên dữ liệu đã được **ủy quyền** để đọc.
- Chỉ đưa các property thực sự cần thiết.
- Không truyền `ApplicationContext`, repository, service có quyền ghi, file handle, credential hoặc object từ request vào root nếu không cần.
- Đừng chuyển raw HTTP object thành `EvaluationContext` cho expression do user chọn.
- Nếu expression cần gọi method, cân nhắc thay bằng pure function của backend với input/output có kiểu.

**Bảo vệ bằng context không thể thay kiểm tra permission**; DTO chứa dữ liệu đúng kiểu nhưng thuộc tenant khác vẫn là rò rỉ quyền.

## 17. Type resolution, property access, assignment và side effects

SpEL có ngữ pháp cho property references, method invocation, type references và các thao tác khác phụ thuộc context. Trong một số trường hợp, expression còn có thể gán giá trị cho property hoặc ảnh hưởng object state nếu evaluator và accessor cho phép.

### Rủi ro cần đánh giá

| Khả năng | Ví dụ bề mặt | Hướng giảm rủi ro |
|---|---|---|
| Property traversal | Đọc nested properties trên object root | DTO nhỏ, accessor hạn chế |
| Method invocation | Gọi method public có side effects | Không bật nếu không cần; factory/pure data API |
| Type reference | Tham chiếu type trong runtime | Context hạn chế, expression tĩnh |
| Constructor | Tạo object trong evaluation | Không cho biểu thức người dùng chọn constructor |
| Bean access | Tham chiếu bean nếu BeanResolver có mặt | Không cấu hình nếu không cần |
| Assignment | Thay đổi property/variable nếu context cho phép | Read-only context, immutable DTO |
| Collection/projection | Duyệt nhiều phần tử lớn | Giới hạn input và độ phức tạp |
| Expression chaining | Truy cập nhiều tầng object | Giới hạn object graph và AST |

Một số kiểm soát kỹ thuật có thể tùy chỉnh:

- PropertyAccessors và MethodResolvers do server định nghĩa.
- TypeLocator/constructor resolvers theo policy.
- BeanResolver chỉ nếu biểu thức được tin cậy cần sử dụng bean.
- Chế độ read-only data binding cho những trường hợp chỉ cần đọc property.
- Không expose extension functions hoặc object root có khả năng thực hiện I/O.

Tuy nhiên, **không nên thử biến StandardEvaluationContext thành sandbox tổng quát cho raw SpEL từ internet** chỉ bằng cách tắt vài resolver. Một biểu thức dù chỉ đọc dữ liệu vẫn có thể gây tốn tài nguyên hoặc truy cập thuộc tính không được phép nếu mô hình dữ liệu quá rộng. Giải pháp dễ kiểm soát hơn thường là **không nhận raw SpEL từ client**.

## 18. Spring Data, Security, Integration và template: kiểm tra đúng sink

Trong hệ sinh thái Spring, SpEL được các framework tích hợp với cách sử dụng khác nhau. Có nơi biểu thức được khai báo ở source code, có nơi cấu hình được tải từ file/database, có nơi chỉ nội suy giá trị trong một đoạn query hay template.

Ví dụ những vị trí nên rà soát:

| Thành phần | Khả năng xuất hiện SpEL | Câu hỏi cần hỏi |
|---|---|---|
| Spring Core `SpelExpressionParser` | Parse một source string | Source string từ đâu, context cho phép gì? |
| Spring `@Value` | Cấu hình expression trong bean definitions | Ai được sửa cấu hình, khi nào evaluate? |
| Spring Security `@PreAuthorize` | Authorization expression được khai báo | Expression có cố định và kiểm resource không? |
| Spring Data | Một số cơ chế query có hỗ trợ expression | Đoạn nào là expression source, đoạn nào chỉ là bound parameter? |
| Spring Integration | Một số router/filter/transformer dùng expression | Có nạp rule do user tạo và context có quyền gì? |
| Template/email/report subsystem | Có thể dùng SpEL hoặc language khác | Template source có đáng tin không? Delimiters nào được parse? |

**Không kết luận mọi nơi có chuỗi `#{...}` đều là cùng một sink.** Một thư viện có thể coi ký tự đó là literal, thư viện khác đánh giá SpEL, hoặc chỉ đánh giá trong cấu hình cụ thể. Phải xác định code path từ **nguồn dữ liệu** tới **parser thực sự**.

### Một ví dụ Spring Data cần phân biệt

Một repository query có thể sử dụng parameter binding với driver/ORM để truyền giá trị. Đó là **khả năng của tầng query**, khác với việc framework có hỗ trợ SpEL để tính một phần biểu thức. Không nên:

1. Tạo SQL/HQL query text bằng cách nối input.
2. Tạo SpEL source bằng cách nối input rồi để nó sinh query text.
3. Cho client chọn tên property, entity hoặc method expression tùy ý.

Nếu tính năng là tìm kiếm dữ liệu, ưu tiên builder/parameter binding và authorization của hệ database. SpEL variables không biến một chuỗi SQL động trở thành prepared statement; đó là **hai ranh giới khác nhau**.

## 19. Output encoding và SpEL injection là hai vấn đề khác nhau

Giả sử SpEL template cố định tạo một chuỗi hiển thị:

~~~java
Expression template = parser.parseExpression(
    "Welcome #{#displayName}",
    new TemplateParserContext()
);
String message = template.getValue(context, String.class);
~~~

Biến `#displayName` được truyền như giá trị nên không thay đổi cú pháp SpEL. Tuy nhiên, `message` có thể chứa ký tự như `<`, `>`, `&` từ input; nếu sau đó frontend đưa chuỗi vào **HTML markup** không được encode, vẫn có nguy cơ XSS.

| Ranh giới | Phòng vệ |
|---|---|
| Dữ liệu → SpEL evaluator | Expression cố định + variable binding |
| Kết quả → HTML text | HTML output encoding hoặc DOM text APIs |
| Kết quả → HTML attribute | Encoding phù hợp attribute và dấu nháy |
| Kết quả → SQL | SQL parameter binding |
| Kết quả → OS process | Argument list + option/permission policy |
| Kết quả → LLM/agent | Dữ liệu không tự thành instruction; quyền tool ở backend |

Không dùng HTML encoding để chống SpEL injection: HTML entities và cú pháp SpEL khác nhau. Ngược lại, SpEL variable binding không tự encode HTML output.

## 20. Second-order SpEL injection: dữ liệu đã lưu sau này thành biểu thức

Một hệ thống có thể lưu “tên điều kiện”, “bộ lọc” hoặc “email template” vào database:

~~~json
{
  "ruleId": "weekly-active-customers",
  "filter": "active",
  "message": "Hello"
}
~~~

Lúc lưu, các trường có thể được ghi bằng prepared SQL statement hoàn toàn an toàn. Nhưng một job chạy sau đó có thể viết:

~~~java
// SAI: expressionSource lấy từ database không trở thành đáng tin.
String expressionSource = persistedRule.getFilter();
Expression expression =
    new SpelExpressionParser().parseExpression(expressionSource);
Object result = expression.getValue(context, customer);
~~~

Đây là **second-order SpEL injection/unsafe expression evaluation**: lỗ hổng xuất hiện khi dữ liệu được **đọc lại** và đưa vào parser, không nhất thiết lúc lưu.

Giải pháp:

~~~java
// Rule lưu alias nghiệp vụ, không lưu arbitrary SpEL source.
String ruleKey = persistedRule.getRuleKey();
Expression expression = ExpressionRegistry.select(ruleKey);

// Context chỉ chứa dữ liệu mà job đã được quyền xử lý.
EvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding().build();
context.setVariable("requestedName", validatedStoredName);

Boolean accepted =
    expression.getValue(context, authorizedCustomerView, Boolean.class);
~~~

Job phải kiểm tra:

1. Rule key thuộc allowlist **hiện hành**; config cũ có thể chứa alias đã bị thu hồi.
2. Người/tenant sở hữu job vẫn có quyền dùng rule và truy cập dữ liệu tại **thời điểm thực thi**.
3. Giá trị dữ liệu vẫn đúng schema; không tin rằng database chỉ chứa đầu vào từ API mới.
4. Template expression source, nếu cần, được chọn từ template đã được duyệt, không từ chuỗi người dùng lưu sẵn.
5. Không có fallback từ lookup rule thất bại sang `parseExpression(rawStoredRule)`.

## 21. Canonicalization: validate sau khi parse, không nâng độ tin cậy

Một request HTTP, JSON hoặc file có thể biểu diễn cùng ký tự theo nhiều cách. Ví dụ:

~~~json
{
  "displayName": "O\u0027Neil"
}
~~~

Sau JSON parsing, `displayName` trở thành chuỗi `O'Neil`. Nếu một lớp kiểm tra raw JSON tìm literal dấu nháy trước parse, kết quả có thể khác giá trị thực sự được truyền tới expression evaluator.

Quy tắc:

1. Parse theo đúng giao thức; xác định **giá trị sau parse** mà ứng dụng sử dụng.
2. Validate kiểu `string`, enum, length, số, boolean và nested object theo hợp đồng.
3. Không decode lần hai sau validation trừ khi thiết kế giao thức yêu cầu và quy tắc được kiểm soát.
4. Không loại bỏ/escape ký tự có ý nghĩa chỉ để tạo cảm giác an toàn; bind dưới dạng giá trị.
5. Với alias nghiệp vụ, canonicalization phải có quy tắc rõ và **không đổi alias thành expression source**.
6. Nếu dữ liệu từ XML, queue, CSV hoặc database sau này được đưa sang SpEL, coi đó vẫn là nguồn không tin cậy.

Ví dụ string `"1 + 2"` có thể là **tên hiển thị hợp lệ** và không cần bị cấm. Vấn đề xảy ra khi ứng dụng gọi `parseExpression` trên nó, không phải sự tồn tại của dấu `+`.

## 22. Kiểm soát tài nguyên và độ phức tạp của expression

Ngay cả một biểu thức không có khả năng gọi method nhạy cảm vẫn có thể tiêu tốn CPU hoặc bộ nhớ nếu được phép duyệt nhiều phần tử, thực hiện thao tác lặp gián tiếp hoặc xử lý object graph lớn. Việc parse/evaluate expression trong một request hot path còn có thể tăng độ trễ và tạo tải lớn khi nhiều request đồng thời.

Những điều cần xem xét:

- **Giới hạn số biểu thức được phép:** registry chỉ chứa vài expression đã kiểm thử sẽ dễ kiểm soát hơn một language đầy đủ.
- **Giới hạn input:** độ dài string, số phần tử collection, kích thước DTO, depth và số rule trong một request.
- **Giới hạn output:** không cho kết quả là tập object quá lớn hoặc toàn bộ entity nhạy cảm.
- **Cache parsed expressions cố định:** tránh parse lặp lại source không đổi; cache không phải chỗ lưu raw expression từ user.
- **Không bật tính năng cần nhiều quyền** như method/constructor/bean access khi không cần.
- **Giới hạn thời gian và tài nguyên:** timeout ở HTTP layer không nhất thiết dừng được mọi phép tính bên trong một thread; khi cần thực thi logic cấu hình phức tạp, cân nhắc worker tách biệt, deadline và quota có thể thực thi thực sự.
- **Kiểm thử chi phí:** dữ liệu đầu vào lớn hoặc nhiều nested collection có thể làm biểu thức chậm dù không tạo ra command injection.

### SpEL compilation không phải cơ chế bảo mật

Một số phiên bản Spring hỗ trợ chế độ biên dịch biểu thức nhằm tối ưu hiệu năng trong những trường hợp tương thích. **Biên dịch không làm một expression không tin cậy trở nên an toàn.** Nguồn expression và quyền context vẫn phải được kiểm soát. Không sử dụng việc compiled/cached như chứng cứ đã parameterize.

### Reuse parsed expression và reuse evaluation context khác nhau

`Expression` được tạo từ **source cố định** có thể được giữ để tái sử dụng nếu API và cách sử dụng phù hợp. Ngược lại, một `EvaluationContext` lưu variables/root objects mutable theo request không nên được chia sẻ tùy tiện giữa nhiều tenant/user hoặc threads. Nếu context bị tái sử dụng sai, giá trị của request này có thể ảnh hưởng request khác dù expression không bị injection.

## 23. Kiểm thử tự động: giá trị không được parse lại

Ví dụ JUnit 5 kiểm tra `SafeCustomerMatcher` ở mục 5. Giả định các class được khai báo cùng module test hoặc import đúng package.

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class SafeCustomerMatcherTest {
    private final SafeCustomerMatcher matcher =
        new SafeCustomerMatcher();

    @Test
    void ordinaryNameMatches() {
        var view =
            new SafeCustomerMatcher.CustomerView("alice");
        assertTrue(matcher.matches(view, "alice"));
    }

    @Test
    void apostropheRemainsLiteralData() {
        var view =
            new SafeCustomerMatcher.CustomerView("O'Neil");
        assertTrue(matcher.matches(view, "O'Neil"));
    }

    @Test
    void expressionLookingInputDoesNotBecomeAnExpression() {
        var view =
            new SafeCustomerMatcher.CustomerView("alice");

        assertFalse(matcher.matches(view, "1 + 2"));
        assertFalse(
            matcher.matches(view, "name == 'alice'")
        );
    }

    @Test
    void expressionLookingTextCanStillBeLegitimateName() {
        var view =
            new SafeCustomerMatcher.CustomerView("1 + 2");
        assertTrue(matcher.matches(view, "1 + 2"));
    }

    @Test
    void nullAndOversizedInputAreRejected() {
        var view =
            new SafeCustomerMatcher.CustomerView("alice");

        assertThrows(
            IllegalArgumentException.class,
            () -> matcher.matches(view, null)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> matcher.matches(view, "x".repeat(101))
        );
    }
}
~~~

Các test này chứng minh **biểu thức cố định chỉ so sánh giá trị nguyên văn** theo API được thiết kế. Chúng chưa chứng minh toàn hệ thống không có `parseExpression(userInput)` ở endpoint, job hay framework khác. Cần thêm test tích hợp tại source-to-sink boundary.

### Kiểm tra rule alias và không có fallback

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class ExpressionRegistryTest {
    @Test
    void knownAliasResolvesToReviewedExpression() {
        assertNotNull(ExpressionRegistry.select("nameMatch"));
        assertNotNull(ExpressionRegistry.select("isActive"));
    }

    @Test
    void arbitraryExpressionIsNotAcceptedAsAlias() {
        assertThrows(
            IllegalArgumentException.class,
            () -> ExpressionRegistry.select("1 + 2")
        );
    }

    @Test
    void anUnknownRuleNeverFallsBackToParsing() {
        assertThrows(
            IllegalArgumentException.class,
            () -> ExpressionRegistry.select(
                "T(java.lang.Math).abs(-7)"
            )
        );
    }

    @Test
    void nullAndCaseVariantsAreNotSilentlyAllowed() {
        assertThrows(
            IllegalArgumentException.class,
            () -> ExpressionRegistry.select(null)
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> ExpressionRegistry.select("NAMEMATCH")
        );
    }
}
~~~

Trong các unit test này, chuỗi `T(java.lang.Math).abs(-7)` là một ví dụ **vô hại để kiểm tra rằng expression-looking text không được coi là rule alias**. Không cần thử thực thi payload gây hại hoặc đụng đến hệ thống production.

### Negative test cho capability của SimpleEvaluationContext

Nếu dự án đặt tiêu chuẩn rằng context dùng cho user-facing filters không được resolve type references, có thể viết test về **capability**:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.Expression;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

class EvaluationContextCapabilityTest {
    @Test
    void simpleReadOnlyContextRejectsTypeReference() {
        Expression expression =
            new SpelExpressionParser().parseExpression(
                "T(java.lang.Math).abs(-7)"
            );

        var ctx =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        assertThrows(
            EvaluationException.class,
            () -> expression.getValue(ctx)
        );
    }
}
~~~

Test này đánh giá **một đặc tính** của context trong Spring version đang dùng. Nó không có nghĩa chỉ cần chọn `SimpleEvaluationContext` là có thể nhận và thực thi tùy ý mọi expression của người dùng. Nguyên tắc chính vẫn là không cho nguồn không tin cậy quyết định expression source.

## 24. Ma trận kiểm thử SpEL injection và authorization

| Tình huống | Giá trị hoặc đường đi | Kết quả mong đợi |
|---|---|---|
| So sánh bình thường | `requestedName = "alice"` | Chỉ khớp tên tương ứng |
| Tên có dấu nháy | `O'Neil` | Không lỗi parse, vẫn so sánh nguyên văn |
| Chuỗi nhìn giống biểu thức | `1 + 2` | Không được đánh giá như phép cộng |
| Chuỗi giống predicate | `name == 'alice'` | Không đổi source/logic |
| Alias không tồn tại | `rule="custom"` | Từ chối, không parse raw rule |
| Alias trùng cú pháp SpEL | `rule="T(...)"` | Bị từ chối như unknown alias |
| User gửi type expression | Một field data có `T(...)` | Không có quyền type resolution từ giá trị |
| User gửi template delimiter | `displayName` có `#{...}` | Chỉ là chuỗi, không parse lần hai |
| Root object nhiều field | Có trường secret/PII | Evaluator chỉ nhận DTO có quyền |
| Bean reference | Expression ngoài danh sách muốn tham chiếu bean | Không được đưa vào evaluator |
| Method có side effects | Handler có method ghi file/DB | Không được gọi qua user expression |
| JSON escape | `O\u0027Neil` | Parse rồi bind giá trị nguyên văn |
| Kiểu sai | Object/array thay string | Schema từ chối |
| Input dài bất thường | Chuỗi vượt giới hạn | Từ chối trước evaluation |
| Boolean string | `"false"` thay boolean | Schema xử lý đúng kiểu, không truthiness ngầm |
| Tenant khác | Cùng tên, khác tenant | Không đánh giá/đọc resource ngoài quyền |
| Rule cần quyền cao | Alias hợp lệ nhưng user thiếu capability | Từ chối trước khi chạy |
| Spring Security | `reportId` thuộc tenant khác | Authorization check thất bại |
| Cấu hình đã lưu | String từ DB được dùng lại trong job | Revalidate, chọn rule từ registry |
| Plugin/context tùy biến | Custom method/property resolver được bật | Chỉ mở khả năng đã review |
| Nhiều request đồng thời | Values khác nhau trên shared service | Không lẫn variables giữa user |
| Đầu ra HTML | Tên chứa HTML markup | Output encoding phù hợp |
| Dữ liệu lớn | Collection/root có số phần tử lớn | Có hạn mức/điều kiện dữ liệu |

### Bất biến cốt lõi cần assert

1. **Expression source không phụ thuộc vào request, dữ liệu đã lưu hoặc output của mô hình AI.**
2. Biến từ client chỉ được truyền như **giá trị** qua API context, không qua string interpolation vào source.
3. **Các rules được chọn từ exact allowlist**; không có fallback sang parser nhận arbitrary text.
4. **EvaluationContext có quyền tối thiểu**, không lộ service/database/bean không cần thiết.
5. **Authorization được kiểm tra độc lập**, trước khi lấy dữ liệu nhạy cảm hoặc chạy action đặc quyền.
6. Output được bảo vệ theo sink tiếp theo; SpEL binding không tự ngăn XSS, SQL hay shell injection.

## 25. Kiểm thử tích hợp ở những nơi Spring tự đánh giá expression

SpEL có thể được đánh giá gián tiếp qua framework. Một số kiểm thử unit của parser không đủ để chứng minh request đi đúng đường. Hãy kiểm tra những vị trí sau tùy stack:

**Spring Security:** tạo fixture gồm hai tenant, một user có quyền đọc, một user có quyền export và report thuộc tenant khác. Kiểm tra `@PreAuthorize` hoặc permission evaluator không cấp quyền chỉ vì `reportId` hợp lệ về định dạng. Đừng chỉ assert mã HTTP: xem record/field nào được đọc hoặc xuất.

**Spring `@Value` và configuration:** nếu một phần cấu hình được cấp từ database/config service, xác định chuỗi nào là literal, chuỗi nào được Spring đánh giá như SpEL và ai có thể thay đổi cấu hình. Kiểm tra config sai không làm nạp type/bean hoặc chạy expression ngoài danh sách.

**Spring Data:** bảo đảm tham số tìm kiếm đi qua cơ chế bind của ORM/database; nếu có SpEL trong query definition, expression source phải nằm trong code đáng tin và không lắp raw user input vào HQL/SQL text sau đánh giá.

**Template/report/email:** nếu template được admin quản lý, phân biệt tài khoản có quyền sửa template source với người chỉ nhập nội dung. Test tên người dùng chứa chuỗi giống `#{...}` không bị parser đánh giá lần hai, và HTML output được encode.

**Scheduled jobs:** rule ID/config được lưu phải được kiểm tra lại theo allowlist và quyền hiện hành trước khi chạy. Test trường hợp rule đã bị disable, role bị thu hồi và dataset chuyển tenant.

Với những component sử dụng cú pháp expression riêng hoặc khác phiên bản, không sao chép nguyên test SpEL parser rồi suy ra thành phần đó cũng có cùng capabilities. Xác minh framework thực sự gọi evaluator nào, với context/root nào.

## 26. Điều tra và quan sát vận hành

Khi nghi ngờ SpEL injection:

1. Xác định **source** của chuỗi được parse: HTTP body, query string, header, database, queue, log, config, template hoặc output từ một thành phần khác.
2. Tìm **sink** gọi `parseExpression`, `Expression.getValue`, template evaluator hoặc tính năng expression của framework.
3. Kiểm tra code có nối `"..." + untrustedValue + "..."`, string formatting hoặc replace trước lúc parse không.
4. Xác định evaluation context: `StandardEvaluationContext`, `SimpleEvaluationContext`, root object, variables, property/method/type resolvers và BeanResolver.
5. Quan sát quyền của tiến trình và các resource có thể truy cập từ object graph hoặc bean.
6. Kiểm tra cách expression được đánh giá trong background jobs, khi retry và khi cache.
7. Kiểm tra tác động thực: record nào bị đọc/ghi, service nào được gọi, output gì được phát ra; không chỉ dựa vào lỗi SpEL parser.

### Logging

Ghi correlation ID, endpoint/job, **rule alias**, version của rule, policy, kết quả allowlist hit/miss, loại lỗi, thời gian evaluation và số bản ghi có ảnh hưởng. Tránh log raw expression từ user, thông tin cá nhân, credential hoặc full object graph. Nếu cần log để điều tra, dùng cơ chế truy cập audit và che dữ liệu nhạy cảm.

Không trả nguyên stack trace, tên bean, tên class nội bộ, đường dẫn filesystem hoặc biểu thức bảo mật cho client. Lỗi unknown alias nên có thông điệp API ngắn gọn, ổn định.

### Khi phát hiện source không tin cậy đang được parse

Hành động ưu tiên là **cắt đường dữ liệu tới parser**: chuyển sang alias/DSL có schema hoặc biểu thức tĩnh và variables. Sau đó rà soát các context khác sử dụng cùng cấu hình, kiểm tra khả năng hành vi đã xảy ra, hạn chế quyền runtime và thêm regression tests. Việc chỉ cài đặt một blacklist tạm thời không giải quyết gốc của ranh giới bị sai.

## 27. Sai lầm thường gặp và cách sửa

| Sai lầm | Vấn đề | Hướng sửa |
|---|---|---|
| `parseExpression(request.expression)` | Client quyết định SpEL AST | Không nhận raw expression; dùng alias/DSL |
| `parseExpression("name=='" + x + "'")` | Dữ liệu bị ghép thành source | `name == #requestedName` + setVariable |
| Chặn vài ký tự/từ khóa | Không bao phủ ngữ pháp và context | Cố định source, validate values |
| Coi `SimpleEvaluationContext` là sandbox tổng quát | Vẫn có khả năng đọc/compute theo cấu hình | Expression allowlist + context hạn chế |
| Coi `StandardEvaluationContext` là chỉ xử lý string | Có thể có method/type/bean capabilities | Không dùng với raw user expression |
| Cho input quyết định property path | Hợp lệ về cú pháp vẫn có thể đọc field nhạy cảm | Allowlist field hoặc typed DTO |
| Đưa `ApplicationContext` làm root | Phơi khả năng của các object có quyền cao | Root DTO tối thiểu |
| Cho user chọn `BeanResolver` hoặc type resolver | Mở rộng vùng mã có thể truy cập | Resolver do server kiểm soát, giới hạn nhu cầu |
| Dùng `@PreAuthorize` nhưng chỉ kiểm role | Không bảo vệ object/resource ID | Kiểm tenant/owner/ACL riêng |
| Dùng SpEL binding rồi ghép kết quả vào SQL | SQL vẫn có thể bị injection | Prepared SQL/ORM parameter binding |
| Dùng template cố định nhưng output thành HTML raw | XSS ở sink sau | Output encoding đúng ngữ cảnh |
| Tin rule lấy từ database | Second-order injection | Revalidate alias, không parse stored source |
| Thêm fallback khi unknown alias | Mở lại arbitrary expression execution | Fail closed |
| Chỉ kiểm HTTP 200/400 | Có thể đã đọc resource hoặc gây side effects | Assert dữ liệu và hành động thực |
| Share mutable context giữa request | Lẫn dữ liệu/variables | Context theo lời gọi hoặc scope đúng |

## 28. Checklist code review SpEL injection

1. Có endpoint/job nào nhận chuỗi có tên `expression`, `formula`, `condition`, `rule`, `template` hoặc `filter` không?
2. Chuỗi đó có đi tới `SpelExpressionParser.parseExpression` hoặc evaluator tương đương không?
3. Expression source có phải hằng số/registry được code review hay được nối từ input?
4. Nếu dữ liệu cần tham gia expression, có dùng variables qua `EvaluationContext` thay vì string replacement không?
5. Schema có từ chối object/array/null khi field cần string không?
6. Có allowlist chính xác cho rule keys, fields, operators và template IDs không?
7. Unknown alias có **fail closed** hay fallback sang raw parser?
8. Root object có chứa secret, repository, service hoặc các field chưa được phép đọc không?
9. Evaluation context có bật type/method/constructor/bean access không cần thiết không?
10. Có dùng `StandardEvaluationContext` ở source không tin cậy không? Nếu có, vì sao chưa chuyển thiết kế?
11. Dùng `SimpleEvaluationContext` có phù hợp tính năng và có test hạn chế capability không?
12. Có expression references từ `@Value`, Spring Security, Spring Data, Integration hoặc template framework không? Đường dữ liệu cụ thể là gì?
13. Authorization có kiểm tra action/resource/tenant độc lập với expression result không?
14. Có expression/templating source lấy từ database hoặc queue và được đánh giá lần hai không?
15. Có bước URL/JSON/XML decode hoặc canonicalization sau validation không?
16. Kết quả expression có đi tiếp vào SQL, shell, HTML hoặc LLM mà không được bảo vệ ngữ cảnh không?
17. Có giới hạn root size, số rule, thời gian và độ phức tạp đánh giá không?
18. Có test tên có nháy, chuỗi giống SpEL, alias lạ, quyền tenant và rule bị thu hồi không?
19. Logging/error handling có tránh lộ nội bộ bean/classpath/secret không?
20. Mã nguồn và cấu hình có quy định rõ ai được sửa **expression source** và ai chỉ được nhập **variable values** không?

## 29. Bài tập tình huống: bộ lọc khách hàng cho hệ thống đa tenant

Một ứng dụng Spring Boot cho phép nhân viên tìm tài khoản của **tenant hiện tại**, với một số bộ lọc được công bố:

~~~json
{
  "rule": "nameMatch",
  "value": "O'Neil"
}
~~~

Chính sách:

- Nhân viên phải được xác thực và thuộc tenant đang hoạt động.
- Người dùng chỉ được tìm tài khoản mà mình có quyền đọc.
- Rule hợp lệ gồm `nameMatch`, `isActive` và `minScore`; mỗi rule có schema/kiểu dữ liệu riêng.
- Không có API nhận raw SpEL `expression`, tên class, tên bean hoặc property path ngoài allowlist.
- Với rule `nameMatch`, dữ liệu được so sánh nguyên văn, kể cả dấu nháy đơn và chuỗi trông giống SpEL.
- Đối với report hoặc export có quyền cao hơn, không tự dùng kết quả rule để thay thế kiểm tra permission.

### Bài tập thực hành

1. Thiết kế DTO request với `rule` enum/alias và `value` được validate theo rule. Từ chối unknown fields.
2. Viết registry exact key → expression cố định hoặc Java predicates. Giải thích khi nào **không cần SpEL**.
3. Nếu dùng SpEL, tạo `SimpleEvaluationContext.forReadOnlyDataBinding()`, root DTO nhỏ và variables `#requestedName`, `#minimumScore`.
4. Không gọi `parseExpression` trên input từ request; không ghép `value` vào string expression.
5. Lấy `tenantId` từ session/membership đã xác minh, lọc dữ liệu ở tầng truy vấn có authorization scope **trước** khi đánh giá rule.
6. Test `O'Neil`, `1 + 2`, chuỗi giống predicate, `rule="T(java.lang.Math).abs(-7)"`, null, object, input quá dài và sai kiểu.
7. Dùng fixture hai tenant có cùng tên người dùng; xác nhận không có kết quả cross-tenant dù rule match.
8. Xây job chạy rule đã lưu; khi quyền bị thu hồi hoặc rule bị disable, job phải từ chối thay vì fallback sang raw expression.
9. Giả sử kết quả hiển thị trong HTML: giải thích output encoding cần thiết dù variable binding đúng.
10. Đề xuất cách ghi metric/trace mà không log thông tin cá nhân hoặc expression source không tin cậy.

### Tiêu chí đánh giá

Một lời giải đạt yêu cầu phải xác định:

- Phần nào là **source expression** và tại sao nó đáng tin.
- Phần nào là **variable value** và cách validate theo schema.
- Các capability của **evaluation context** và object root.
- **Authorization** cho tenant, action và tài nguyên.
- Regression tests bảo đảm input có cú pháp SpEL chỉ là dữ liệu, không phát sinh execution ngoài chức năng.

## 30. Câu hỏi tự kiểm tra

1. SpEL là gì? Vì sao nó không chỉ là một ngôn ngữ tìm kiếm chuỗi?
2. Điều gì nguy hiểm khi gọi `parseExpression(req.body.expression)`?
3. Phân biệt `parseExpression("name == #value")` với `parseExpression("name == '" + value + "'")`.
4. `SimpleEvaluationContext` khác `StandardEvaluationContext` về những khả năng nào?
5. `SimpleEvaluationContext` có tự cho phép nhận mọi raw expression từ Internet không?
6. Vì sao `BeanResolver` và root object có nhiều service là bề mặt cần hạn chế?
7. Type reference và constructor syntax có thể quan trọng ra sao khi xem xét trust boundary?
8. Khi nào có thể dùng Java predicates thay cho SpEL?
9. Tại sao kiểm tra chỉ chữ/số trong tên property không thay thế field allowlist?
10. `@Value` luôn đánh giá mọi chuỗi cấu hình như SpEL hay không?
11. Trong `@PreAuthorize`, vì sao kiểm tra role chưa đủ cho quyền trên một report ID?
12. Template parser khác gì expression parser thuần, và input `#{...}` cần được xử lý thế nào?
13. Rule được lưu bằng SQL prepared statement có mặc nhiên an toàn khi sau này truyền vào SpEL parser không?
14. Nếu `#displayName` được bind an toàn, tại sao output HTML vẫn cần encoding?
15. Biên dịch/cache expression có phải một cơ chế ngăn injection không?
16. Vì sao một `EvaluationContext` mutable dùng chung nhiều request có thể gây lỗi?
17. Những test nào chứng minh một string `1 + 2` không được tính như biểu thức?
18. Làm sao phát hiện framework đã đánh giá expression dù code không trực tiếp gọi `parseExpression`?
19. Nếu hệ thống thật sự cần công cụ quy tắc do quản trị viên cấu hình, cần tách role và sandbox như thế nào?
20. Bằng chứng nào đủ để kết luận dữ liệu, expression source, context và authorization được kiểm soát ở toàn bộ luồng?

## Kết luận

**SpEL injection** xuất hiện khi dữ liệu không tin cậy được trao quyền quyết định **source của biểu thức** mà Spring sẽ phân tích và đánh giá. Cách bảo vệ mạnh nhất là **không chấp nhận raw SpEL từ client**, ưu tiên logic có kiểu/DSL giới hạn; nếu cần SpEL, chọn expression từ code hoặc registry đã duyệt và truyền giá trị bằng `#variables` qua evaluation context được giới hạn. **StandardEvaluationContext** có thể cung cấp nhiều khả năng hơn cần thiết; **SimpleEvaluationContext** giúp thu hẹp bề mặt nhưng không thay cho source allowlist, data scope và authorization. Mỗi nơi dữ liệu đi tiếp—database, HTML, shell, template khác hoặc agent—lại phải được bảo vệ theo ngữ cảnh riêng. Chỉ khi kiểm tra cả **nguồn biểu thức, quyền của evaluator, quyền dữ liệu và kết quả thực thi** thì hệ thống mới giữ được ranh giới giữa dữ liệu và mã đáng tin.
