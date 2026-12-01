# Disable method invocation: Chặn lời gọi phương thức trong expression engine để giảm expression injection

## 1. Vì sao một biểu thức “chỉ để lọc dữ liệu” có thể nguy hiểm?

Nhiều ứng dụng cho phép người dùng cấu hình biểu thức ngắn: điều kiện bật khuyến mãi, kiểm tra trạng thái đơn hàng, lọc danh sách, chọn nhánh workflow hoặc quyết định gửi thông báo. Ví dụ, quản trị viên muốn viết quy tắc:

```text
priority >= 3 and published
```

Nhìn bên ngoài, biểu thức chỉ kiểm tra hai giá trị. Nhưng **expression engine** thường hỗ trợ nhiều hơn phép so sánh: đọc thuộc tính, truy cập phần tử, gọi phương thức, gọi hàm, tạo đối tượng, tham chiếu kiểu, gọi bean hoặc chạy những toán tử có chi phí lớn. Tập tính năng cụ thể phụ thuộc ngôn ngữ và cấu hình engine.

Ví dụ, nếu một engine cho phép biểu thức dạng:

```text
customer.getDisplayName()
```

thì đó là **method invocation**: chương trình đánh giá biểu thức gọi phương thức của một object trong runtime. Việc này khác đáng kể với chỉ đọc một số nguyên `priority`. Nếu object được cung cấp có phương thức truy cập dữ liệu nội bộ hoặc thực hiện side effect, tác giả biểu thức có thể nhận được **năng lực của object**, chứ không chỉ kiểm tra một giá trị.

**Disable method invocation** nghĩa là cấu hình môi trường đánh giá hoặc ngôn ngữ con sao cho biểu thức **không được trực tiếp gọi phương thức tùy ý** của các đối tượng được cung cấp. Đây là một biện pháp hữu ích giảm bề mặt **expression injection**, đặc biệt khi biểu thức đến từ request, dữ liệu bên ngoài, tenant admin hoặc bản ghi có thể bị thay đổi.

Tuy nhiên, **cấm method call không đồng nghĩa expression engine an toàn tuyệt đối**. Việc đọc thuộc tính có thể gọi getter ngầm; toán tử, phép điều hướng object, regular expression, helper và quyền của host runtime vẫn có thể gây rủi ro. Với nghiệp vụ chỉ cần vài điều kiện, **không nhận biểu thức tự do** thường an toàn và dễ kiểm chứng hơn.

Bài thuộc chương **Expression injection** trong module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module nghiên cứu lỗ hổng khi dữ liệu chưa tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi trong SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection; các lớp phòng vệ gồm parameterization, output encoding, kiểm thử và kiểm soát theo ngữ cảnh. Ở đây, ta đi sâu vào **lời gọi phương thức trong expression language**, cách vô hiệu hóa chúng, giới hạn của việc vô hiệu hóa, và thiết kế một ngôn ngữ quy tắc có khả năng được kiểm soát.

### Mục tiêu học tập

Sau bài học, người đọc có thể:

1. Phân biệt **giá trị dữ liệu**, **property access**, **explicit method invocation**, **function invocation**, **type/constructor reference** và **host capability**.
2. Nhận diện ranh giới dữ liệu–cú pháp trong Spring Expression Language (SpEL) và các expression engine khác.
3. Hiểu cách `SimpleEvaluationContext` hạn chế lời gọi phương thức so với context đa năng hơn của SpEL.
4. Giải thích vì sao getter có side effect, object graph và biểu thức tốn tài nguyên vẫn cần hạn chế dù đã tắt method invocation.
5. Ưu tiên **DSL/DTO có schema và allowlist** hoặc AST được kiểm soát cho yêu cầu nghiệp vụ hẹp.
6. Thiết kế integration/unit tests xác minh những phương thức, dữ liệu và thao tác bị từ chối, bên cạnh kết quả hợp lệ.
7. Kết hợp biện pháp với authorization, least privilege, bảo vệ đầu ra và giới hạn tài nguyên.

## 2. Method invocation trong expression language là gì?

Một ngôn ngữ biểu thức có thể chứa nhiều loại thao tác:

| Dạng biểu thức | Ví dụ minh họa theo phong cách SpEL | Điều engine phải làm |
| --- | --- | --- |
| Hằng số | `3`, `true` | Trả về giá trị |
| Toán tử logic/so sánh | `priority >= 3` | Đọc dữ liệu rồi so sánh |
| Truy cập thuộc tính | `customer.name` | Resolve một property của object |
| Truy cập phần tử | `items[0]` | Đọc phần tử theo chỉ mục |
| Gọi phương thức | `customer.getName()` | Tìm và gọi method của object |
| Gọi phương thức chuỗi | `name.toUpperCase()` | Thực thi method của string |
| Tham chiếu kiểu tĩnh | `T(java.lang.String)` | Resolve một Java type nếu engine cho phép |
| Tạo đối tượng | `new java.util.Date()` | Gọi constructor nếu được cho phép |
| Tham chiếu bean | `@pricingService` | Resolve một bean nếu có bean resolver |
| Gọi hàm đã đăng ký | `#approvedFunction(...)` | Gọi function được bind trong context |
| Toán tử regex | `name matches '...'` | Dùng regex engine và tài nguyên CPU |
| Phép chọn/projection | `items.?[published]` | Duyệt tập dữ liệu và đánh giá nhiều lần |

Ví dụ dùng cú pháp **theo phong cách Spring Expression Language**; mỗi engine khác có quy tắc, các tính năng và parser riêng. Không sao chép nguyên biểu thức này vào OGNL, JEXL, MVEL, JSP EL hay JavaScript mà không đọc tài liệu tương ứng.

**Lời gọi phương thức tường minh** thường có dạng `object.method(arguments)`. Nhưng **đường dẫn dẫn tới tác động** không giới hạn ở dấu ngoặc tròn: property resolver có thể gọi getter, một custom accessor có thể truy cập repository, hoặc operator có thể dùng một subsystem tốn tài nguyên.

### Câu hỏi trọng tâm

Khi expression chỉ cần trả lời **“priority có từ 3 trở lên không?”**, có cần cho tác giả biểu thức gọi bất kỳ phương thức Java nào không? Thông thường là **không**. Nếu vẫn bật method invocation, ta đang cấp một năng lực lớn hơn nhiều so với nhu cầu nghiệp vụ.

## 3. Expression injection xảy ra khi nào?

Expression injection xuất hiện khi ứng dụng coi **nội dung biểu thức không đáng tin** là source được engine phân tích và đánh giá trong một môi trường có khả năng truy cập dữ liệu hoặc gọi hành vi.

Mẫu dễ mắc lỗi:

```java
// KHÔNG NÊN: ruleExpression là biểu thức tùy ý do client gửi.
ExpressionParser parser = new SpelExpressionParser();
StandardEvaluationContext context =
    new StandardEvaluationContext(domainObject);

Object value = parser.parseExpression(ruleExpression).getValue(context);
```

Nếu `ruleExpression` từ request hoặc database mà người dùng có thể sửa, một tác giả rule có thể thử sử dụng mọi tính năng biểu thức mà parser và evaluation context cho phép. `StandardEvaluationContext` là môi trường SpEL giàu tính năng, không được xem là **sandbox mặc định cho biểu thức đối kháng**.

Vấn đề cốt lõi có hai phần:

1. **Source:** dữ liệu do người ít tin cậy kiểm soát được parse như biểu thức thực thi.
2. **Authority:** evaluation context/host trao cho expression những đối tượng, resolvers và capabilities không cần thiết.

Cùng một rule có thể vô hại khi nằm trong mã do developer review, nhưng nguy hiểm khi được đưa thành **trường cấu hình mà tenant hoặc client được phép sửa**. Sự thay đổi **ai có quyền viết expression source** làm thay đổi threat model.

### 3.1. Điểm phát sinh phổ biến

- Rule engine cho người dùng viết điều kiện bằng chuỗi.
- Trường cấu hình chọn biểu thức, được lưu trong DB rồi thực thi lại.
- Annotation/SpEL vốn do developer viết nhưng bị thay thế bởi input runtime.
- Template hoặc automation workflow cho nhập một đoạn expression.
- Search/filter API nhận source expression thay vì DTO typed filter.
- Tính năng pricing/eligibility tự lắp biểu thức từ form.
- Plugin hoặc no-code platform cho tenant tự cấu hình rule.
- Nội dung tạo bởi công cụ/LLM được đưa tới expression interpreter mà không có bước chính sách.

Đừng đồng nhất tất cả thành code injection có thể chạy lệnh OS. **Tác động thực tế phụ thuộc năng lực được cấp**, nhưng đọc sai dữ liệu, thay đổi logic phê duyệt hoặc gây DoS đã là vấn đề bảo mật dù không có thực thi OS command.

## 4. Trust boundary: expression được xem và được gọi những gì?

```mermaid
flowchart TD
    A["Client / tenant rule / dữ liệu từ DB"] --> B["Request parser + schema"]
    B --> C{"Nhu cầu nghiệp vụ"}
    C -->|"Điều kiện đơn giản"| D["DSL/DTO có kiểu và allowlist"]
    C -->|"Cần expression engine"| E["Ngôn ngữ con + giới hạn grammar"]
    D --> F["Evaluator code cố định"]
    E --> G["Evaluation context hạn chế"]
    G --> H["Chặn direct method invocation và các capability không cần"]
    I["Principal và dữ liệu đã kiểm tra quyền"] --> J["View DTO thuần dữ liệu"]
    J --> F
    J --> G
    H --> K["Giới hạn thuộc tính, hàm, tài nguyên"]
    K --> L["Kết quả bool/number/string theo hợp đồng"]
    F --> L
    L --> M["Service kiểm tra quyền trước khi quyết định tác động"]
```

**Bất biến an toàn mong muốn:** một rule dùng để chọn kết quả boolean không thể tùy ý thay đổi tài khoản, truy vấn dữ liệu khác tenant, gọi HTTP, truy cập secret manager, thay đổi file, gửi email hoặc tạo tiến trình.

Muốn chứng minh điều đó, phải giới hạn **cả ngôn ngữ**, **dữ liệu trong context** và **các thao tác host có thể thực hiện**. Chỉ nhìn thấy một tùy chọn “disable methods” là chưa đủ.

## 5. Phân biệt explicit method call với property getter

Giả sử Java có class:

```java
public final class TicketView {
    private final int priority;
    private final boolean published;

    public TicketView(int priority, boolean published) {
        this.priority = priority;
        this.published = published;
    }

    public int getPriority() {
        return priority;
    }

    public boolean isPublished() {
        return published;
    }
}
```

Một expression engine có thể cho đọc:

```text
priority >= 3 and published
```

bằng **property accessor**. Đối với JavaBean, thao tác đọc `priority` có thể thực thi method `getPriority()` và `published` có thể thực thi `isPublished()` bên dưới.

Nhưng nếu expression cố gọi:

```text
getPriority()
```

đó là **explicit method invocation**. Một evaluation context có thể cho phép property read nhưng **không cho expression tự chọn/call method**.

Đây là điểm tinh tế rất quan trọng:

> **Disable method invocation thường chặn lời gọi method tường minh trong ngôn ngữ biểu thức; nó không nhất thiết cấm mọi method mà runtime hoặc property accessor gọi bên trong.**

Vì vậy, **getter phải được xem như một thao tác có thể chạy code**. Không đưa một domain object có getter nạp dữ liệu từ DB, gọi dịch vụ ngoài, giải mã secret hoặc làm thay đổi trạng thái vào môi trường evaluate rule không đáng tin.

### 5.1. Getter “read-only” vẫn có thể làm nhiều việc

```java
// PSEUDOCODE: ví dụ getter không nên cấp vào context không tin cậy.
public String getRiskSummary() {
    return remoteRiskService.query(accountId);
}
```

Biểu thức chỉ đọc `riskSummary` có thể kích hoạt một request mạng hoặc truy vấn tốn tài nguyên. Người viết rule không cần gọi `remoteRiskService.query(...)` trực tiếp.

Thiết kế tốt hơn:
- Tầng service **quyết định dữ liệu nào cần tính trước**.
- Kiểm tra quyền và giới hạn chi phí khi tạo dữ liệu.
- Đưa vào evaluator một DTO có **getter đơn giản, không side effect** hoặc một cấu trúc value an toàn.
- Chỉ mở những property thực sự cần cho rule.

## 6. Spring SpEL: `StandardEvaluationContext` và `SimpleEvaluationContext`

**Spring Expression Language (SpEL)** cho phép parse và evaluate biểu thức trong một `EvaluationContext`. Hai môi trường thường gặp có mục đích khác nhau:

- **`StandardEvaluationContext`:** hỗ trợ hệ tính năng rộng của SpEL, có thể cấu hình property/method/constructor resolvers, type locator, bean resolver, functions... Nó phù hợp với expression đáng tin hoặc những chức năng ứng dụng có review, **không nên dùng mặc định cho source do client viết**.
- **`SimpleEvaluationContext`:** được thiết kế cho một tập tính năng hạn chế theo mô hình data binding/đọc ghi thuộc tính. Nó **không hỗ trợ** những tính năng như Java type reference, constructor reference hoặc bean reference theo mô hình mặc định; hỗ trợ **instance method invocation chỉ khi được cho phép rõ ràng trong cấu hình builder**, và mức quyền còn phụ thuộc property accessors được chọn.

Mức hỗ trợ cụ thể và API có thể thay đổi theo phiên bản Spring. Khi triển khai, phải **khóa/kiểm thử đúng phiên bản thư viện đang dùng**. Điều quan trọng là chọn một context có **tập năng lực hẹp**, không chỉ cố xóa một resolver khỏi môi trường vốn được thiết kế cho tính năng đầy đủ.

### 6.1. Ví dụ SpEL với read-only data binding, không bật method invocation

```java
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class TicketRuleEvaluator {
    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    private static final EvaluationContext CONTEXT =
        SimpleEvaluationContext.forReadOnlyDataBinding().build();

    public static boolean matches(TicketView view) {
        // Biểu thức cố định được ứng dụng review.
        Expression rule = PARSER.parseExpression(
            "priority >= 3 and published"
        );

        Boolean value = rule.getValue(CONTEXT, view, Boolean.class);
        return Boolean.TRUE.equals(value);
    }
}
```

Ở ví dụ:

1. `TicketView` là một view object nhỏ, chỉ có getter thuần dữ liệu.
2. `forReadOnlyDataBinding()` chọn cơ chế property access phục vụ đọc dữ liệu binding.
3. **Không gọi `withInstanceMethods()`**: biểu thức không được tự do gọi instance method theo cấu hình `SimpleEvaluationContext` mặc định này.
4. Source expression được **server cố định**, nên rủi ro từ tác giả rule không đáng tin cũng được loại ở trường hợp minh họa này.
5. Kết quả được kỳ vọng là `Boolean`; ứng dụng không dùng expression result như đối tượng có quyền hoặc một câu lệnh mới.

**Chú ý:** điểm 4 là lớp bảo vệ mạnh hơn điểm 3. Một hệ thống cho phép user gửi bất kỳ SpEL expression nào **vẫn cần** giới hạn grammar, dữ liệu, output và tài nguyên ngay cả khi dùng `SimpleEvaluationContext`.

### 6.2. Sai lầm: bật lại lời gọi method vì rule cũ không chạy

```java
// CẨN THẬN: mở rộng quyền của expression language.
SimpleEvaluationContext context =
    SimpleEvaluationContext.forReadOnlyDataBinding()
        .withInstanceMethods()
        .build();
```

API `withInstanceMethods()` là một lựa chọn cho phép instance method invocation trong các phiên bản Spring hỗ trợ nó. Nếu rule đến từ người ít tin cậy, bật lựa chọn này làm ranh giới ngôn ngữ rộng hơn so với cấu hình không có method calls.

Khi một rule cần phép chuyển chữ hoa, định dạng ngày hay kiểm tra đặc thù, cách an toàn hơn thường là:

- Tính giá trị cần thiết ở **tầng service đáng tin cậy** rồi đưa vào DTO, hoặc
- Bổ sung một toán tử nghiệp vụ cố định trong DSL/AST đã review.

Không mở toàn bộ phương thức của Java objects chỉ vì một chức năng nhỏ cần “format” hoặc “lookup”.

### 6.3. Phân biệt cấu hình cho phép đọc property và viết property

`SimpleEvaluationContext` có những phương thức builder cho các nhu cầu data-binding khác nhau, chẳng hạn read-only. Chọn **read-only** khi rule chỉ có nhiệm vụ đánh giá điều kiện; không cấp quyền ghi thuộc tính nếu không có nhu cầu.

Tuy nhiên, read-only property access **không phải authorization** và không ngăn mọi side effect nội bộ của getter. Nếu evaluator được cấp một object có getter đọc secret, việc đọc property có thể đã là sai dù biểu thức không gọi method trực tiếp.

## 7. Test SpEL: kiểm tra lời gọi method thực sự bị từ chối

Một test tốt không chỉ kiểm tra rule hợp lệ trả `true`. Nó phải có **negative tests** với biểu thức mà hệ thống đã quyết định không hỗ trợ.

Giả sử `TicketView` đã được định nghĩa như mục 5, và dùng Spring Test/JUnit Jupiter:

```java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;
import org.springframework.expression.EvaluationContext;
import org.springframework.expression.EvaluationException;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

class RestrictedSpelTest {
    private final ExpressionParser parser =
        new SpelExpressionParser();

    private final EvaluationContext context =
        SimpleEvaluationContext.forReadOnlyDataBinding().build();

    private final TicketView view = new TicketView(4, true);

    @Test
    void allowsApprovedPropertyReads() {
        Boolean result = parser
            .parseExpression("priority >= 3 and published")
            .getValue(context, view, Boolean.class);

        assertEquals(Boolean.TRUE, result);
    }

    @Test
    void rejectsExplicitMethodInvocation() {
        assertThrows(
            EvaluationException.class,
            () -> parser.parseExpression("toString()")
                .getValue(context, view)
        );
    }

    @Test
    void rejectsJavaTypeReference() {
        assertThrows(
            EvaluationException.class,
            () -> parser.parseExpression("T(java.lang.String)")
                .getValue(context, view)
        );
    }
}
```

Điểm cần chứng minh là **method call/type access không được phép trong cấu hình và phiên bản engine đang triển khai**. Nếu một ví dụ bị chặn ngay lúc parse thay vì lúc evaluate, loại exception cụ thể có thể khác; test thực tế nên bắt **đúng kết quả “bị từ chối”** theo hợp đồng ứng dụng và phiên bản thư viện, không phụ thuộc một thông báo lỗi cố định.

**Không dùng test này để suy ra SpEL chỉ còn phép so sánh và không thể tiêu tốn tài nguyên.** Cấu trúc biểu thức, truy cập thuộc tính/collection, regex và ngữ nghĩa toán tử còn cần một lớp hạn chế riêng.

## 8. Vì sao tắt method invocation vẫn chưa đủ?

Một số đường đi khác nhau có thể còn hoạt động trong expression engine:

| Bề mặt | Vì sao vẫn quan trọng? | Cách thu hẹp |
| --- | --- | --- |
| **Property getter** | Một lần đọc thuộc tính có thể gọi Java getter | DTO với getter thuần, không có secret/side effect |
| **Nested object graph** | Expression đi sâu tới field nhạy cảm | Không truyền entity/request/config/DI container |
| **Indexing / map keys** | Có thể đọc trường ngoài ý định | Chỉ cấp mapping với key công khai |
| **Collection selection/projection** | Duyệt lượng dữ liệu lớn hoặc tập khác tenant | Giới hạn collection/DSL, pre-scope dữ liệu |
| **Operators** | Regex/toán học có thể rất tốn tài nguyên | Allowlist operator và ngân sách |
| **Functions** | Một function do host đăng ký có thể thao tác dữ liệu | Không đăng ký function tổng quát |
| **Custom property accessor** | Accessor có thể truy vấn hoặc ghi dữ liệu | Review accessor, hạn chế object và quyền |
| **Type/constructor references** | Có thể tạo hoặc truy cập loại object ngoài mong muốn | Chọn context ngăn type/constructor |
| **Bean references** | Có thể tới service có quyền cao | Không cấp bean resolver cho rule ngoài |
| **Result handling** | Kết quả bị dùng làm HTML, SQL, URL hoặc command | Kiểm tra type và encode tại sink kế tiếp |
| **Runtime authority** | Engine cùng process với secret/DB credentials | Tách privilege/isolation khi rủi ro cao |

Không nên viết một phép kiểm tra kiểu “không thấy dấu ngoặc tròn thì biểu thức an toàn”. Lời gọi method tường minh chỉ là **một kiểu syntax** trong hệ tính năng lớn hơn.

### 8.1. Property navigation và secrets

Ví dụ một ứng dụng để `root` là đối tượng `request` hoặc `appConfig`. Biểu thức có thể đọc thuộc tính hoặc map keys mà template/engine cho phép, ngay cả khi method calls trực tiếp bị chặn. Kết quả có thể là cookie, thông tin khách hàng, token, hoặc cấu hình chưa nên xuất.

**Giảm khả năng tiếp cận đối tượng nguy hiểm** là biện pháp mạnh hơn chỉ cố chặn từng biểu thức nghi vấn. Không đưa `request`, `session`, `config`, `secretManager` hoặc `repository` vào context của rule do client quyết định.

### 8.2. Property resolution có thể gọi code

Ví dụ `invoice.total` có thể được resolve bằng một getter tính toán thuần. Nhưng nếu entity có lazy loading, getter có thể truy vấn database hoặc nạp quan hệ dữ liệu nhạy cảm. Dù biểu thức không có dấu `()`, việc đánh giá vẫn có thể làm CPU/IO và lấy dữ liệu mới.

Tốt hơn là tạo **snapshot/view dữ liệu đã được truy xuất dưới quyền thích hợp**, rồi evaluate trên snapshot đó.

### 8.3. Biểu thức có thể làm thay đổi logic mà không gọi method

Một rule nhập bởi tenant có thể chỉ dùng hằng số và toán tử để trả `true` trong mọi trường hợp. Điều đó không phải sandbox escape, nhưng có thể phá nghiệp vụ nếu server dùng boolean ấy làm **quyết định cấp quyền, duyệt thanh toán hoặc bỏ qua bước kiểm tra**.

**Không giao quyết định authorization trọng yếu cho biểu thức do chủ thể hưởng lợi tự sửa.** Khi cho người dùng cấu hình rule nghiệp vụ, phải tách rõ **quyền cấu hình** và **giới hạn mà rule được phép quyết định**.

## 9. Chặn method invocation bằng blacklist chuỗi là thiết kế yếu

Một số code thử từ chối expression chứa dấu chấm, cặp ngoặc hoặc một vài tên method:

```java
// KHÔNG NÊN: blacklist cú pháp thay cho parser/policy.
if (rule.contains("getClass")
        || rule.contains("Runtime")
        || rule.contains("exec")) {
    throw new IllegalArgumentException("Forbidden expression");
}
```

Cách này dễ mắc lỗi vì:

- Ngữ pháp engine có thể biểu diễn nhiều loại thao tác mà blacklist không xét.
- Một method nguy hiểm có thể mang tên hoàn toàn khác.
- Toán tử và property access vẫn có thể gây lộ dữ liệu/DoS.
- Các biến thể viết hoa, escape, nối chuỗi và cách parser normalize có thể khác.
- Khi nâng cấp engine, cú pháp mới có thể không nằm trong danh sách cũ.
- Blacklist thường từ chối nhầm biểu thức hợp lệ mà vẫn bỏ sót ngữ nghĩa nguy hiểm.

**Phương pháp đáng tin hơn** là chọn **một tập cú pháp được phép**: chỉ chấp nhận những expression nodes, trường và operator mà nghiệp vụ công bố; từ chối phần còn lại theo kiểu fail-closed.

Một expression không có method invocation vẫn có thể không được phép về nghiệp vụ. Vì vậy cần **method restriction + syntax allowlist + data scope + authorization**.

## 10. Lựa chọn mạnh hơn: không nhận expression source, nhận DTO có kiểu

Nếu chức năng chỉ cho lọc ticket theo mức độ ưu tiên, không có lý do để cho client viết một ngôn ngữ biểu thức.

Thay vì:

```json
{
  "expression": "priority >= 3 and published"
}
```

hãy nhận hợp đồng tường minh:

```json
{
  "field": "priority",
  "operator": "gte",
  "value": 3
}
```

Server kiểm tra:
- `field` phải đúng `priority`.
- `operator` phải nằm trong `eq`, `gte`, `lte`.
- `value` phải là number nguyên trong miền được hỗ trợ.
- Client không được gửi Java method, bean, function, type hoặc biểu thức tự do.
- Ngữ nghĩa của bộ lọc nằm trong code server, không phụ thuộc cú pháp của một engine.

### 10.1. Ví dụ Java: quy tắc nghiệp vụ hoàn toàn không có method invocation

Mã sau minh họa một rule object sau bước parse/validate HTTP:

```java
public record PriorityRule(
    String field,
    String operator,
    int value
) {}

public final class PriorityRules {
    private PriorityRules() {}

    public static boolean matches(
        PriorityRule rule,
        TicketView ticket
    ) {
        if (!"priority".equals(rule.field())) {
            throw new IllegalArgumentException("Unsupported field");
        }
        if (rule.value() < 1 || rule.value() > 5) {
            throw new IllegalArgumentException("Priority outside range");
        }

        int actual = ticket.getPriority();

        return switch (rule.operator()) {
            case "eq" -> actual == rule.value();
            case "gte" -> actual >= rule.value();
            case "lte" -> actual <= rule.value();
            default ->
                throw new IllegalArgumentException("Unsupported operator");
        };
    }
}
```

Ví dụ dùng Java hỗ trợ record và switch expression (chẳng hạn Java 17). **Không có expression parser ở sink này**; client chỉ chọn ba mã nghiệp vụ. Lời gọi `ticket.getPriority()` tồn tại **trong code server cố định**, không phải một method mà client được phép chọn/call. Đây là khác biệt quan trọng: **chặn method invocation của tác giả rule** không có nghĩa ứng dụng phải ngừng gọi mọi method trong code đã review.

### 10.2. Runtime validation vẫn bắt buộc

Type `PriorityRule` không chứng minh JSON từ HTTP hợp lệ. Cần một adapter nhận JSON dưới dạng dữ liệu không tin cậy, xác thực:

1. Object chỉ có ba key đã công bố.
2. `field` và `operator` là string đúng enum, không phải array/object/null.
3. `value` là số nguyên, không vượt miền và không bị ép kiểu tùy tiện.
4. Giới hạn request size, độ sâu parse và số điều kiện.
5. Không dùng spread/merge toàn payload vào một object evaluator có quyền.
6. Không lấy `tenantId`, role hoặc authorization flags từ rule JSON.

Nếu một ứng dụng có thư viện JSON Schema/Jakarta Bean Validation, có thể dùng chúng để cưỡng chế hợp đồng tại runtime. Điều quan trọng là **validation thực sự được chạy** và builder chỉ tiêu thụ dữ liệu đã xác minh.

### 10.3. Tại sao DTO hẹp khác method blocking?

| Lựa chọn | Biểu thức do client viết? | Những gì cần bảo vệ thêm |
| --- | --- | --- |
| **DTO + code evaluator** | Không | Runtime schema, dữ liệu/authorization, quota |
| **AST/DSL riêng có allowlist** | Có, nhưng grammar hẹp | Parser/AST, các toán tử, độ sâu, data scope |
| **Expression engine hạn chế** | Có | Context, method/function/type/property access, giới hạn thực thi |
| **Expression engine đầy đủ** | Có | Rủi ro lớn nhất khi user không đáng tin; cần kiến trúc khác |

Với một vài phép toán so sánh, **DTO + code evaluator** thường là điểm khởi đầu dễ kiểm tra hơn việc phải duy trì một sandbox phức tạp.

## 11. Nếu buộc phải hỗ trợ expression: định nghĩa ngôn ngữ con

Một số sản phẩm thực sự cần điều kiện phức tạp hơn, chẳng hạn:

```text
priority >= 3 and published == true
```

Thay vì mở mọi tính năng engine, hãy công bố grammar:

```text
Allowed fields:
  priority   : integer
  published  : boolean

Allowed comparisons:
  priority   : eq, gte, lte
  published  : eq

Allowed boolean composition:
  and
  (optional) or, với số nhánh tối đa

Disallowed:
  method calls, function calls, constructors,
  type references, bean references,
  arbitrary property paths, arbitrary indexes,
  regex, scripts, assignments, custom class lookup
```

Một AST có thể chứa những node như:

```json
{
  "type": "and",
  "conditions": [
    {
      "type": "compare",
      "field": "priority",
      "operator": "gte",
      "value": 3
    },
    {
      "type": "compare",
      "field": "published",
      "operator": "eq",
      "value": true
    }
  ]
}
```

Hãy giới hạn:
- Số node tổng cộng, độ sâu AST, số nhánh Boolean.
- Field và operator theo kiểu dữ liệu.
- Kích thước number/string và collection.
- Kết quả boolean hoặc kiểu đã công bố.
- Thời gian evaluate và số item được duyệt.
- Không có callable hoặc object có side effect.

AST này là **định dạng dữ liệu do API định nghĩa**, không phải AST của SpEL được client gửi vào để engine tin trực tiếp. Một interpreter nhỏ chỉ đi qua những node biết trước giúp **không có method invocation theo thiết kế**, thay vì phải chặn nó sau khi parse một ngôn ngữ mạnh.

## 12. Nếu phải dùng AST của engine: kiểm tra đúng grammar và quyền

Một số expression engine có API hiển thị AST hoặc hỗ trợ callback đánh giá node. Khi đó có thể cân nhắc **kiểm tra cấu trúc AST** trước evaluation, nhưng không nên giả định “chỉ cần tìm tên class `MethodReference` là đủ”.

Một chính sách AST cần:

1. **Allowlist loại node**, thay vì chỉ chặn một loại method call.
2. Chỉ cho field đơn thuộc schema, không tùy ý chuỗi nested properties.
3. Chỉ cho phép literal với kiểu/độ lớn đã xác định.
4. Chặn function, constructor, type/bean reference, assignment, regex hoặc collection projection nếu không có nhu cầu.
5. Giới hạn node count/depth và các thao tác lặp.
6. Kiểm tra parser/AST theo **phiên bản engine cụ thể**: nội bộ parser có thể thay đổi.
7. Cưỡng chế lại bằng restricted evaluation context, không chỉ dựa vào pass AST.
8. Bảo đảm code sử dụng **chính biểu thức đã kiểm tra**, không parse input lại dưới cấu hình khác.

Nếu API AST của engine không được hỗ trợ ổn định, việc viết **DSL parser riêng** cho nhu cầu hẹp có thể là phương án ít rủi ro hơn.

### 12.1. Không dùng regex để “parse” một expression language mạnh

Một blacklist `.method(` hoặc một regex không cho ngoặc tròn không mô tả được grammar của SpEL/OGNL/MVEL hay các ngôn ngữ tương tự. Nếu grammar quá phức tạp để có thể giải thích và chứng minh, đó là dấu hiệu API **đang mở quá nhiều khả năng** so với nhu cầu.

## 13. Function invocation và helper cũng phải được kiểm soát

Cấm direct instance method calls mà vẫn cho các function đã đăng ký thực hiện I/O có thể tạo ra lỗ hổng cùng bản chất.

Ví dụ một rule environment có helper:

```text
fetchCustomer(customerId)
loadFile(path)
lookupConfig(key)
sendNotification(address, content)
```

Nếu rule có thể gọi những hàm này theo tham số bất kỳ, người viết expression có thể truy cập dữ liệu ngoài phạm vi hoặc tạo side effect mà không cần chạm Java method trực tiếp.

Bảo vệ:

- **Không đăng ký function** nếu chức năng rule không cần.
- Nếu có function thuần tính toán, giới hạn input/output và chi phí.
- Với function chạm dữ liệu, kiểm tra principal, tenant, action và resource trên **mỗi lần gọi**.
- Không truyền repository/secret manager/API client vào root object.
- Tắt bean/type/constructor resolution không cần thiết.
- Giới hạn số function invocations, recursion và kết quả.

**Một helper được phép không đồng nghĩa mọi lời gọi của nó được phép.** Một sandbox expression không tự hiểu người dùng có quyền duyệt, hoàn tiền hay đọc hồ sơ nào.

## 14. Không truyền object graph đặc quyền vào evaluation context

Một lỗi thiết kế phổ biến là để root object trỏ tới toàn bộ domain model hoặc request:

```java
// KHÔNG NÊN cho rule không tin cậy nhìn thấy object graph này.
Map<String, Object> contextData = Map.of(
    "request", request,
    "session", session,
    "account", accountEntity,
    "config", applicationConfig
);
```

Rủi ro:
- `request` hoặc `session` có thể có token, cookie, header và thông tin không cần.
- `accountEntity` có thể có relationship/lazy loading tới dữ liệu riêng.
- `config` có thể chứa credential, URL nội bộ hoặc các object service.
- Getter và custom accessor có thể có side effects.
- Nếu sau này thêm field mới, biểu thức có thể nhìn thấy field ấy mà không có review.

Thay bằng **value object** chỉ có trường cần evaluate:

```java
public final class TicketView {
    private final int priority;
    private final boolean published;

    public TicketView(int priority, boolean published) {
        this.priority = priority;
        this.published = published;
    }

    public int getPriority() { return priority; }
    public boolean isPublished() { return published; }
}
```

Nếu nhiều tenant cùng có rule, data view còn phải được tạo **sau** khi service đã xác thực và áp dụng quyền truy cập đối tượng. Một DTO đơn giản nhưng chứa dữ liệu của tenant khác vẫn sai authorization.

### 14.1. Getter nên là pure operation

Một view object phục vụ expression engine lý tưởng:
- Có kiểu và tập property cố định.
- Không giữ reference tới service, database session, file, socket hoặc secret manager.
- Getter thuần lấy dữ liệu đã có, không gọi I/O hoặc thay đổi trạng thái.
- Không tự lộ toàn bộ entity qua `getRaw()`, `getConfig()` hoặc property tương tự.
- Không có thuộc tính nhạy cảm được thêm ngầm từ inheritance.
- Được review khi thay đổi schema.

**Lỗi expression injection và rò rỉ dữ liệu có thể phát sinh chỉ vì “đưa một object tiện lợi vào context”**, không nhất thiết vì code engine bị viết sai.

## 15. Phân quyền: rule không được tự cấp phép cho hành động nhạy cảm

Giả sử một người dùng có thể viết điều kiện giảm giá, nhưng hệ thống dùng cùng boolean result để quyết định **quyền phê duyệt thanh toán**. Dù rule không thể gọi method, tác giả có thể viết biểu thức luôn đúng, phá rào chắn nghiệp vụ.

Phải phân tách:

1. **Rule dùng để diễn đạt lựa chọn nghiệp vụ được ủy quyền** (ví dụ sắp xếp ticket, lọc mục đã được xem).
2. **Authorization policy** do server sở hữu, dựa vào danh tính, action, resource và context đáng tin.
3. **Guardrails** về mức giảm giá, số tiền, đối tượng nhận và trạng thái giao dịch không được do cùng tác giả rule tự bỏ.
4. **Audit và phê duyệt** khi người quản trị cấu hình các rule có ảnh hưởng tài chính/an toàn.

Ví dụ policy đúng hướng:

```text
Rule khách hàng cấu hình:
  priority >= 3

Server authorization:
  User có quyền đọc những ticket được lọc?
  Rule thuộc tenant nào?
  Có được thay đổi cấu hình rule này không?

Server business limits:
  Không tiết lộ ticket ngoài quyền.
  Không cho rule quyết định quyền truy cập dữ liệu khác tenant.
  Không cho rule gọi hành động gửi tiền/xóa tài khoản.
```

**Disable method invocation giới hạn syntax và khả năng thực thi, không xác định một quyết định nghiệp vụ có hợp pháp hay không.**

## 16. Các engine khác: đừng suy ra tính năng bảo mật từ tên chung

### 16.1. Spring EL trong security và template

SpEL xuất hiện ở nhiều hệ sinh thái Spring, bao gồm cơ chế authorization expression hoặc nơi binding dữ liệu. **Expression được viết bởi developer** trong annotation/cấu hình khác với **expression text đến từ client**.

Một annotation bảo mật có expression source cố định đã được review không đồng nghĩa API nên cho client sửa expression và dùng cùng context quyền cao. Nếu cho đối tác định nghĩa rule, hãy dùng DSL riêng hoặc evaluation context hẹp theo phiên bản Spring đang dùng.

### 16.2. Apache Commons JEXL

JEXL là một expression/script engine có cơ chế cấu hình feature và quyền introspection trong những phiên bản nhất định. Khi xử lý expression không đáng tin, cần đánh giá:
- Cho phép method call, constructor và class reference hay không?
- Những object/namespace/function nào được expose?
- Quyền introspection có giới hạn ở những kiểu được duyệt không?
- AST, loop, script statement và assignment có bị hạn chế không?
- Cấu hình đã test với **chính phiên bản thư viện** chưa?

Không mặc định một cờ chỉ tắt method call sẽ chặn mọi truy cập property, namespace function hoặc tính toán nặng.

### 16.3. OGNL và MVEL

OGNL và MVEL có những khả năng biểu thức riêng, có thể truy cập thuộc tính, phương thức hoặc các dạng thực thi phức tạp tùy phiên bản/cấu hình. Một số framework dùng chúng trong binding, rule hoặc template.

Khi source từ user:
- Không trao toàn bộ domain model hoặc object framework.
- Không dựa vào blacklist method name/class name.
- Chọn chế độ đánh giá hẹp, introspection policy và class/member access phù hợp nếu engine cung cấp.
- Ưu tiên một DSL riêng khi chỉ cần phép so sánh/lọc.
- Kiểm tra thực tế các cơ chế traversal, function, constructor, reflection và output.

**Không có API “disable method invocation” phổ quát cho mọi expression engine**. Lệnh/cờ cấu hình phải theo phiên bản và điểm sử dụng thực tế, không sao chép tùy tiện từ SpEL.

### 16.4. JSP EL, template engine và `eval`

Một engine có tên “Expression Language” không mặc nhiên chỉ cho phép đọc property. Một số runtime hỗ trợ gọi method hoặc function. Nếu nội dung expression do client viết được đưa thẳng tới API evaluate, cần threat model tương tự.

Với JavaScript `eval`/`new Function` hoặc Python `eval`, không nên xem việc xóa một số global là tương đương cấu hình expression engine an toàn. Những runtime đó được thiết kế để thực thi ngôn ngữ lập trình rộng; với điều kiện nghiệp vụ nhỏ, dùng parser/DSL riêng.

## 17. Expression injection khác SQL injection và template injection ở đâu?

Cả ba cùng có mẫu **dữ liệu thành cú pháp**, nhưng bộ diễn giải và phòng vệ cụ thể khác nhau.

| Sink | Dữ liệu bị hiểu thành gì? | Phòng vệ trọng tâm |
| --- | --- | --- |
| **Expression engine** | Property, operator, method/function/type/bean call | Cấu trúc/grammar hẹp, disable methods, context tối thiểu |
| **SQL query** | SQL statement/operator/identifier | Prepared statements cho giá trị, allowlist cấu trúc |
| **NoSQL query object** | Operator/filter/pipeline | Runtime schema và typed query builder |
| **Template source** | Biến, biểu thức, vòng lặp hoặc gọi helper | Template cố định, binding dữ liệu, context tối thiểu |
| **OS command** | Shell syntax hoặc CLI options | Không qua shell, argument list, option allowlist |
| **LDAP/XPath** | Filter hoặc path expression | Escaping/binding theo parser, selector allowlist |
| **HTML/JavaScript** | Markup/script source | Output encoding và DOM APIs phù hợp |
| **LLM/prompt workflow** | Chỉ thị trong nội dung chưa tin cậy | Phân cấp tin cậy, tool authorization bằng code |

**Không dùng HTML escaping để “sanitize” SpEL** hoặc SQL parameterization để giải quyết method invocation. Dùng đúng biện pháp tại **expression evaluation sink**. Nếu kết quả expression sau đó được đưa vào HTML, SQL, shell hoặc prompt/tool, phải bảo vệ tại sink kế tiếp.

## 18. Expression nguồn từ database vẫn là dữ liệu không tin cậy

Một luồng phổ biến:

```text
Bước 1: Tenant admin lưu "ruleExpression" vào database.
Bước 2: Worker nền đọc bản ghi rule.
Bước 3: Worker evaluate rule với entity và context của server.
Bước 4: Kết quả quyết định tạo email, xuất dữ liệu hoặc cập nhật trạng thái.
```

Việc lưu rule bằng prepared statement không biến expression source thành code đáng tin. Nếu user có quyền sửa rule tại bước 1, worker phải tiếp tục xem nó là **untrusted expression** khi đánh giá ở bước 3.

Biện pháp:
- Lưu **schema/version của DSL hoặc AST** thay vì source của một ngôn ngữ mạnh khi có thể.
- Kiểm tra quyền người sửa/đăng rule.
- Validate lại và biên dịch bằng restricted engine khi worker sử dụng.
- Không truyền credential, request object, repository hay tài khoản DB quản trị cho expression context.
- Ràng buộc kết quả bởi authorization nghiệp vụ của worker.
- Giới hạn thời gian, độ sâu, số phép toán và số job.
- Audit lịch sử sửa rule và quyền phê duyệt khi rule ảnh hưởng tài chính.

**Second-order expression injection** thường không gây hậu quả khi dữ liệu được lưu, mà khi một context quyền cao hơn đọc nó và evaluate sau này.

## 19. Regex, độ phức tạp và denial of service

Cấm method call vẫn có thể để lại toán tử regex, phép chọn trên collection hoặc biểu thức logic quá lớn. Một biểu thức không chứa lời gọi hàm vẫn có thể gây **tiêu thụ tài nguyên đáng kể**.

Ví dụ một ngôn ngữ cho phép:

```text
name matches 'some-pattern'
```

Nếu pattern được client tự đặt, regex engine có thể phải xử lý pattern hoặc dữ liệu phức tạp. Với một số pattern và engine, chi phí match rất lớn. Đây là **semantic/resource risk** khác với direct method invocation.

Cần:
- Chỉ cho regex khi nghiệp vụ cần; nếu chỉ cần tìm literal, dùng toán tử literal phù hợp.
- Giới hạn pattern length, những tính năng được phép và độ dài dữ liệu đem match.
- Giới hạn expression nodes, độ sâu và số lần evaluate.
- Có timeout hoặc ngân sách thực thi thực sự; không giả định mọi regex engine có thể bị ngắt giữa chừng.
- Áp dụng rate limits/quota theo principal.
- Test trên dữ liệu có kích thước đại diện.
- Cân nhắc engine biểu thức và regex có cơ chế giới hạn/độ phức tạp phù hợp nếu bắt buộc hỗ trợ.

### 19.1. Không coi `length <= 256` là giới hạn đủ mạnh

Giới hạn số ký tự giúp giảm input khổng lồ, nhưng một chuỗi ngắn vẫn có thể tạo AST sâu, chứa toán tử mạnh hoặc kích hoạt getter I/O. Cần **giới hạn cấu trúc và ngữ nghĩa**, không chỉ số byte/character.

### 19.2. Kết quả expression cũng phải có hợp đồng

Một evaluator dùng để quyết định Boolean nên từ chối hoặc xử lý rõ ràng kết quả `null`, string, object hoặc tập dữ liệu. Không serialize trực tiếp toàn bộ object do expression trả ra cho client, vì nó có thể chứa dữ liệu ngoài ý định.

## 20. Sandboxing và cô lập runtime: lớp phòng vệ cuối, không phải lời giải chính

Trong vài nền tảng, việc chạy expression do người ngoài kiểm soát là tính năng không thể bỏ. Khi đó có thể cân nhắc:
- Chạy evaluation trên worker riêng với quyền OS tối thiểu.
- Không cấp environment secrets hoặc credentials không cần.
- File system read-only/isolated và network deny theo mặc định.
- Không cho engine gọi bean/service đặc quyền.
- Giới hạn CPU, memory, thread/process, timeout và output.
- Cập nhật runtime/engine và review những cơ chế extension/custom resolver.
- Cô lập job/tenant, dọn trạng thái giữa các lần đánh giá.

**Sandbox không tuyệt đối.** Một rule dù bị cấm gọi method trực tiếp vẫn có thể lạm dụng dữ liệu đã được cấp, chọn điều kiện sai nghiệp vụ hoặc tiêu thụ tài nguyên. Ngược lại, nếu root context không có secret và chỉ chứa DTO thuần, phạm vi tác động được giảm đáng kể mà không cần một lớp “chặn tên method” mong manh.

## 21. Kiểm thử có hệ thống: hợp lệ, bị chặn và ranh giới quyền

### 21.1. Ma trận kiểm thử

| Tình huống | Thuộc tính cần chứng minh | Kỳ vọng |
| --- | --- | --- |
| `priority >= 3 and published` | Property read và logic | Chấp nhận, trả Boolean |
| `toString()` | Explicit instance method invocation | Bị từ chối trong context giới hạn |
| `getPriority()` | Getter gọi tường minh | Bị từ chối, khác với đọc `priority` |
| `T(java.lang.String)` | Type reference | Không được hỗ trợ trong restricted context |
| `new java.util.Date()` | Constructor reference | Không được hỗ trợ |
| `@someBean` | Bean reference | Không resolve bean cho untrusted rule |
| Function do host đăng ký | Host capability | Không có function ngoài tập cho phép |
| Property trỏ tới secret | Data minimization | Không có trong root view/context |
| Property getter gọi DB | I/O side effects | Không đưa getter này vào view |
| Map key nội bộ | Object graph | Không được truy cập qua DTO |
| Rule trả string thay Boolean | Result type | Bị từ chối/không chấp nhận |
| Rule có regex phức tạp | Availability | Bị giới hạn hoặc không hỗ trợ |
| Rule quá dài/sâu | Resource budget | Từ chối trước evaluation |
| Rule tenant A đọc object tenant B | Authorization | Không truy cập dữ liệu B |
| Tenant sửa rule phê duyệt riêng | Business authorization | Không tự cấp quyền phê duyệt |
| Rule được nạp từ DB | Second-order injection | Áp dụng cùng chính sách runtime |
| Engine nâng phiên bản | Security regression | Tests quyền và parser chạy lại |
| Expression output đưa vào HTML | Output sink | Escape theo ngữ cảnh |
| Người dùng gây nhiều job | Quota | Giới hạn concurrency/chi phí |
| Log lỗi evaluation | Information leakage | Không ghi secret/full context |

### 21.2. Unit test cho evaluator DTO không có expression engine

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class PriorityRulesTest {
    private final TicketView view = new TicketView(4, true);

    @Test
    void evaluatesApprovedRules() {
        assertTrue(
            PriorityRules.matches(
                new PriorityRule("priority", "gte", 3), view
            )
        );
        assertFalse(
            PriorityRules.matches(
                new PriorityRule("priority", "lte", 3), view
            )
        );
    }

    @Test
    void rejectsUnknownFieldsAndOperators() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PriorityRules.matches(
                new PriorityRule("secret", "eq", 3), view
            )
        );
        assertThrows(
            IllegalArgumentException.class,
            () -> PriorityRules.matches(
                new PriorityRule("priority", "invoke", 3), view
            )
        );
    }

    @Test
    void rejectsOutOfRangeValues() {
        assertThrows(
            IllegalArgumentException.class,
            () -> PriorityRules.matches(
                new PriorityRule("priority", "gte", 99), view
            )
        );
    }
}
```

Test này cho thấy các lựa chọn của client chỉ có thể kích hoạt **những nhánh code cố định**. Nó vẫn chưa test parse JSON và quyền dữ liệu của người dùng; cần bổ sung ở tầng HTTP/service.

### 21.3. Integration test SpEL trong môi trường thực

Kiểm tra:
1. Engine sử dụng **`SimpleEvaluationContext` không bật instance methods** ở đúng callsite.
2. Một đường code khác không chuyển sang `StandardEvaluationContext` khi retry/cache/fallback.
3. Không có bean resolver hoặc function/hàm tùy biến được cấp ngoài chính sách.
4. Property access chỉ nhìn thấy view DTO đã allowlist.
5. Getter không I/O, không lazy-load dữ liệu nhạy cảm, không có side effects.
6. Các biểu thức bị cấm không trả kết quả hoặc dữ liệu nhạy cảm.
7. DTO sai tenant không được đưa vào evaluator; nếu đưa nhầm, service không phát hành kết quả trái quyền.
8. Rule lưu từ DB đi qua cùng validator/DSL/version policy.
9. Giới hạn độ sâu, số phần tử, CPU/timeout và output thực sự được cưỡng chế.
10. Logs, error response và trace không in raw object graph hoặc secret.

Nếu thư viện không expose trực tiếp danh sách method resolvers một cách có thể kiểm chứng, **negative tests trên engine thật** là tối thiểu để chứng minh cấu hình hoạt động như mong muốn. Test từ phiên bản/framework khác không thay thế test trong bản đang chạy.

### 21.4. Fuzz/property-based testing

Sinh những biểu thức có:
- Chuỗi property navigation dài.
- Indexing, map keys, nested collections.
- Dạng viết giống method/function call.
- Type/constructor/bean syntax.
- Regex và toán tử lặp.
- Hằng số số rất lớn hoặc chuỗi dài.
- Ký tự Unicode, khoảng trắng và biểu thức sai cú pháp.
- Tham chiếu field không có trong schema.

Thuộc tính cần chứng minh: **một expression hoặc bị từ chối bởi grammar/context, hoặc chỉ đọc giá trị đã allowlist và trả kết quả kiểu hợp đồng trong ngân sách**. Không fuzz trong môi trường production hoặc với quyền dữ liệu thật.

## 22. Tình huống vận dụng: nền tảng rule giảm giá nhiều tenant

Một hệ thống bán hàng cho từng cửa hàng cấu hình điều kiện giảm giá theo tổng đơn, nhóm khách và trạng thái đơn. Thiết kế ban đầu:

```java
// KHÔNG NÊN: biểu thức từ tenant chạy cùng context với domain object.
String rule = database.loadRule(storeId);

StandardEvaluationContext context =
    new StandardEvaluationContext(orderEntity);
context.setVariable("pricingService", pricingService);
context.setVariable("customer", customerEntity);

Boolean eligible = parser.parseExpression(rule)
    .getValue(context, Boolean.class);
```

Các rủi ro:

- Tenant có thể tạo expression mạnh hơn điều kiện giá trị đơn thuần.
- Context có entity, quan hệ, method và service giàu quyền.
- Rule có thể đọc dữ liệu hoặc gọi hành động mà chức năng giảm giá không cần.
- Quyền sửa rule và quyền được giảm giá có thể bị gộp.
- Worker chạy rule sau đó với quyền DB cao hơn người tạo rule.
- Nếu rule tốn tài nguyên, nhiều đơn hàng có thể bị chậm.

**Thiết kế phù hợp hơn:**

1. **Hợp đồng rule:** tenant chọn `minTotal`, `customerSegment` và `orderStatus` qua JSON schema, không nhận SpEL source tự do.
2. **Runtime validation:** số tiền/mã phân khúc/enum trạng thái đúng miền và kích thước.
3. **Dữ liệu ít quyền:** tạo `DiscountRuleView` gồm tổng tiền, currency và segment đã tính từ đơn hàng của đúng tenant.
4. **Evaluator hẹp:** code server hoặc DSL/AST chỉ có phép so sánh cần thiết; không có method/function/bean reference.
5. **Giới hạn nghiệp vụ:** mức giảm tối đa, budget, sản phẩm áp dụng, số lần dùng do server cưỡng chế.
6. **Authorization:** chỉ store admin có quyền mới được sửa rule, không sửa rule của tenant khác.
7. **Lifecycle:** version, duyệt thay đổi quan trọng, lưu dấu người sửa và kiểm tra policy khi worker áp dụng.
8. **Tài nguyên:** giới hạn số rule mỗi đơn, phép so sánh, deadline và retry.
9. **Output:** chỉ dùng kết quả Boolean theo hợp đồng, không trả root object hoặc dữ liệu nội bộ.
10. **Testing:** các trường hợp “always true”, nhập rule bất hợp lệ, nhiều tenant, trường nhạy cảm, kết quả và khả năng thực thi vượt quyền.

Nếu sản phẩm thật sự cần cú pháp biểu thức cho người dùng nâng cao, hãy kiểm soát **cả tập cú pháp lẫn evaluation context**. Việc chỉ gọi `withInstanceMethods(false)` theo một API giả định không phải giải pháp: phải dùng **cấu hình thật của phiên bản engine**, và test nó cùng dữ liệu/view/host environment thực tế.

### Câu hỏi tự đánh giá

1. Vì sao `priority` có thể đọc được nhưng `getPriority()` vẫn nên bị chặn?
2. Một getter gọi database có phải “không thực thi method” chỉ vì expression không chứa dấu ngoặc không?
3. `SimpleEvaluationContext` khác `StandardEvaluationContext` như thế nào về mục đích và phạm vi?
4. Vì sao không nên bật `withInstanceMethods()` cho source expression do tenant quản lý?
5. Nếu một rule chỉ có toán tử logic nhưng luôn trả `true`, rủi ro nào thuộc **business authorization**?
6. Vì sao một biểu thức lấy từ database vẫn cần được xem là untrusted source?
7. Một function do host đăng ký có thể gây tác động gì dù direct Java method calls đã bị chặn?
8. Nếu chỉ cần lọc priority, tại sao DTO + switch thường rõ ràng hơn triển khai một sandbox SpEL?
9. Một biểu thức không có method call có thể làm DoS qua những con đường nào?
10. Làm sao chứng minh phiên bản engine đang dùng thực sự từ chối method/type/bean access?

## 23. Checklist code review: Disable method invocation

Trước khi triển khai expression engine nhận source ngoài, hãy kiểm tra:

1. **Ai có quyền viết expression source?** Developer, người dùng, tenant admin, webhook hay dữ liệu lưu trong DB?
2. **Có thể loại bỏ expression source bằng DTO/DSL nghiệp vụ không?**
3. **Engine và phiên bản chính xác là gì?** Những tính năng method/function/type/bean/constructor được cấu hình ra sao?
4. **Direct instance method invocation đã bị chặn thật chưa?** Có negative tests không?
5. **Custom method resolvers, extension functions hoặc namespace helpers** có còn cấp quyền ngoài ý định không?
6. **Property accessors** có thể gọi getters/lazy loading/remote I/O không?
7. **Root context** có chỉ là DTO thuần dữ liệu, không chứa request/session/config/repository/secret không?
8. **Nested properties/map keys** có thể mở dữ liệu ngoài schema không?
9. **AST/grammar** có allowlist node/field/operator, không chỉ blacklist method name không?
10. **Regex, projection, collection traversal, numeric constants** có giới hạn chi phí không?
11. **Result type** có được kiểm tra trước khi dùng trong nghiệp vụ không?
12. **Authorization** có được server quyết định tách khỏi rule do người hưởng lợi sửa không?
13. **Stored rules** có version, ownership, audit và được validate lại khi thực thi không?
14. **Runtime** có quyền OS/DB/network/secrets tối thiểu không?
15. **Timeout, CPU, memory, concurrency và output** có giới hạn được cưỡng chế không?
16. **Error/logging** có tránh in toàn bộ expression context hoặc dữ liệu nhạy cảm không?
17. **Kết quả expression** có đi vào HTML, SQL, shell, template hay workflow LLM cần bảo vệ tiếp không?
18. **Nâng cấp framework/engine** có chạy lại regression tests về method access và type/bean/function resolution không?

**Một dòng cấu hình “disable method invocation” là cần thiết trong nhiều thiết kế, nhưng chỉ có ý nghĩa khi đi cùng một context tối thiểu và một ngôn ngữ được kiểm soát.**

## 24. Tổng kết

**Disable method invocation** nhằm ngăn người viết biểu thức tự do gọi phương thức trên object có trong môi trường evaluate. Với Spring SpEL, cách tiếp cận phù hợp cho nhu cầu đọc dữ liệu đơn giản có thể dùng **`SimpleEvaluationContext.forReadOnlyDataBinding().build()`** mà **không bật `withInstanceMethods()`**, đồng thời sử dụng **view DTO chỉ có những thuộc tính công khai cần thiết**.

Tuy vậy, **property read có thể gọi getter bên trong runtime**; những biểu thức không chứa method call vẫn có thể truy cập dữ liệu ngoài phạm vi, tiêu thụ tài nguyên hoặc tạo kết quả sai nghiệp vụ. Vì thế, chặn method calls **không thay thế** allowlist grammar/AST, quyền dữ liệu, giới hạn tài nguyên, quyền runtime và output encoding.

Khi nghiệp vụ chỉ cần một số điều kiện so sánh, ưu tiên **DTO/DSL có schema và evaluator do code server sở hữu**, không cần tiếp nhận source code expression mạnh. Nếu phải nhận expression, hãy ràng buộc **ai được viết rule**, **nó có thể đọc gì**, **nó có thể gọi gì** và **nó có thể quyết định hành động nào**, rồi kiểm thử cả trường hợp được phép lẫn bị từ chối.

Câu hỏi review quan trọng nhất: **“Biểu thức này chỉ có thể đánh giá những giá trị đã cho phép, hay thông qua method, property, function, type hoặc host API nó vẫn có thể thực hiện nhiều hơn chức năng nghiệp vụ cần?”**
