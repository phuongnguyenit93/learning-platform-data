# Test expression payload: kiểm thử injection trong các bộ đánh giá biểu thức

## 1. Mục tiêu: chứng minh dữ liệu có bị đánh giá như biểu thức hay không

**Expression injection** xảy ra khi dữ liệu chưa tin cậy được đưa vào **nguồn biểu thức** (*expression source*) mà một engine phân tích và đánh giá. Engine có thể là Spring Expression Language (SpEL), Jakarta Expression Language (EL), OGNL, MVEL, Apache Commons JEXL, một template expression engine hoặc ngôn ngữ quy tắc (rule engine) của sản phẩm. Tùy cấu hình, biểu thức có thể chỉ thực hiện phép toán hoặc được cấp thêm khả năng truy cập thuộc tính, gọi hàm, nạp kiểu, tương tác với object và các tác vụ khác.

**Test expression payload** là hoạt động dùng những **đầu vào thử nghiệm được kiểm soát** để xác định:

1. Dữ liệu được hiển thị/lưu giữ **nguyên văn** hay bị biên dịch, phân tích và đánh giá?
2. Có bộ đánh giá biểu thức nào được gọi ngoài ý định của tính năng không?
3. Nếu tính năng **chủ động cho phép biểu thức**, phạm vi toán tử, biến, hàm và tài nguyên có bị giới hạn theo hợp đồng không?
4. Có lỗi, side effect, rò rỉ thông tin hoặc vượt quyền khi gặp biểu thức sai cú pháp hay quá tốn tài nguyên không?
5. Việc phòng vệ có được kiểm tra bằng test tự động và môi trường tương đương production không?

Đây là bài học về **phương pháp kiểm thử phòng vệ**, không phải hướng dẫn chạy lệnh hệ điều hành hoặc lấy secret qua expression engine. Những ví dụ probe dưới đây chỉ sử dụng phép toán, chuỗi literal hoặc ký hiệu không phá hoại. Chúng phù hợp để học cách **phát hiện sai ranh giới**, nhưng chỉ được chạy trên ứng dụng/môi trường mình sở hữu hoặc được phép kiểm thử.

### Phân biệt với những dạng injection lân cận

| Dạng lỗi | Interpreter | Dữ liệu bị đưa nhầm thành |
| --- | --- | --- |
| Expression injection | SpEL, EL, OGNL, JEXL, MVEL hoặc rule engine | Biểu thức có toán tử, biến, lời gọi |
| Server-side template injection (SSTI) | Jinja2, Twig, FreeMarker, template engine | Template source / expression trong template |
| SQL injection | SQL parser | Cú pháp query, điều kiện, lệnh SQL |
| OS command injection | Shell / command interpreter | Cú pháp dòng lệnh hệ điều hành |
| XPath/LDAP injection | XPath/LDAP filter parser | Điều kiện và cấu trúc truy vấn |
| Cross-site scripting (XSS) | Trình duyệt | Markup/script trong output |
| Prompt injection | LLM và workflow tool | Chỉ thị/hành động ngoài trust boundary |

**Quan trọng:** Một số template engine có expression language bên trong. Nếu user input trở thành template source, lỗi có thể được gọi là **SSTI**, đồng thời bao gồm cơ chế **expression injection**. Khi kiểm thử, phải định danh đúng **engine, đầu vào, sink và tập quyền** thay vì chỉ tìm một chuỗi ký tự chung.

## 2. Threat model: nguồn dữ liệu, điểm đánh giá và quyền hiệu lực

Một luồng có nguy cơ:

```text
HTTP / webhook / queue / file / database
     ↓
Trường input: filter, formula, condition, rule, message, label
     ↓
Application nội suy thành expression source
     ↓
Expression parser / evaluator
     ↓
Variables, object graph, functions, services trong evaluation context
     ↓
Kết quả boolean/string/number hoặc side effect
```

```mermaid
flowchart TD
    U["Giá trị chưa tin cậy"] --> P["Parse schema và kiểm tra kiểu"]
    P --> Q{"Nội dung đi vào đâu?"}
    Q -->|"Giá trị cho biểu thức cố định"| V["Parser xử lý source do code sở hữu"]
    V --> E["Evaluator đọc input như dữ liệu"]
    Q -->|"Ghép vào expression source"| C["Parser có thể thấy cú pháp do user tạo"]
    C --> X["Injection: thay đổi biểu thức/ngữ nghĩa"]
    E --> A["Authorization và quota vẫn cần"]
    X --> A
```

**Điểm sink** thường có tên như `parseExpression`, `evaluate`, `eval`, `compile`, `getValue` hoặc API template source. Ngoài các lệnh gọi trực tiếp, còn có rule engine, workflow runner, expression-enabled configurations và thư viện bên thứ ba tự nội suy biểu thức.

Một trường `expression` trong request **không tự chứng minh có lỗi**: nếu sản phẩm là một máy tính hoặc công cụ tạo quy tắc cho phép người dùng viết biểu thức, parser có thể là tính năng chủ đích. Khi đó bài toán chuyển sang **sandbox/DSL, phép toán được phép, data exposure, authorization và giới hạn tài nguyên**. Ngược lại, một trường chỉ cần mang tên khách hàng hoặc nhãn báo cáo **không nên** được quyền thay đổi expression.

### Xác định quyền của evaluation context

Một biểu thức được chạy trong context chỉ có biến số thuần khác với một context chứa toàn bộ request, application context, service/DAO, hàm đọc file, object có getter gây side effect hoặc quyền nạp kiểu. Vì vậy đánh giá mức độ ảnh hưởng phải dựa trên:

- Engine và phiên bản thực tế.
- Chế độ đánh giá, parser options, class/type/property accessors.
- Những biến, functions, root object, bean resolver hoặc helper được expose.
- Principal/tenant và quyền DB, filesystem, network của process.
- Giới hạn recursion, timeout, memory, output và concurrency.
- Khả năng render/đánh giá **lần hai** ở downstream.

## 3. Thiết kế probe không phá hoại: hỏi đúng câu, quan sát đúng dấu hiệu

Một *probe* là đầu vào thử nghiệm nhằm kiểm tra một giả thuyết. Với expression injection, ưu tiên các phép toán/chuỗi **không tạo side effect**; chẳng hạn thử xem một engine có đánh giá biểu thức số học hay không.

Ba loại quan sát chính:

| Quan sát | Diễn giải hợp lý | Điều chưa thể kết luận |
| --- | --- | --- |
| Input được giữ nguyên | Có thể đang đi qua luồng dữ liệu thông thường | Không chứng minh mọi sink khác đều an toàn |
| Kết quả tính toán xuất hiện | Có khả năng expression đã được evaluate ở một tầng | Chưa xác định chắc engine hay quyền thực thi |
| Lỗi parse/evaluate | Có thể có expression parser hoặc validation liên quan | Không tự chứng minh injection hoặc khả năng RCE |

Ví dụ một trang cho người dùng đặt **tiêu đề**. Nếu nhập chuỗi `{{ 7 * 11 }}` mà kết quả hiển thị thành `77`, đó là tín hiệu cần truy vết liệu backend có biến tiêu đề thành template source hay không. Nếu kết quả là nguyên chuỗi `{{ 7 * 11 }}`, có thể giá trị đang được xử lý đúng như dữ liệu. Tuy nhiên, một frontend hoặc service khác vẫn có thể xử lý lại chuỗi này sau đó.

### Quy tắc chọn phép thử

1. **Chỉ thử trên phạm vi được phép:** staging, local, test tenant, mock service hoặc môi trường penetration test được ủy quyền.
2. **Ưu tiên giá trị bất biến:** số học và chuỗi vô hại, không gọi method có tác dụng, không đọc environment/secret.
3. **Có đối chứng:** gửi chuỗi bình thường, cùng chuỗi có syntax marker, và một chuỗi trông giống syntax nhưng được escape/literal.
4. **Đặt expected output trước khi chạy:** phân biệt “giữ nguyên”, “đánh giá hợp lệ theo tính năng”, “bị reject”.
5. **Ghi điểm dữ liệu có thể được biến đổi:** HTML escape, JSON serialization, URL encode, markdown renderer hoặc ứng dụng frontend có thể đổi chuỗi mà không có expression evaluation.
6. **Kiểm tra tác dụng phụ bằng spy/mock:** một request bị từ chối không được tạo job, gửi email, ghi DB hoặc gọi helper nhạy cảm.
7. **Giữ giới hạn tải:** không dùng vòng lặp vô hạn, biểu thức rất dài, recursion sâu hoặc phép tính tốn tài nguyên làm probe ban đầu.

### Tránh xác nhận sai do chọn payload không đúng engine

Một cú pháp biểu thức **không phải tiêu chuẩn chung**. Jinja2 thường dùng `{{ ... }}` trong template source; JSP/EL có cách biểu diễn `${...}` trong các ngữ cảnh cụ thể; SpEL khi dùng qua API parse raw expression có thể nhận `7 * 11` **không có dấu bao**. Việc gửi một dấu bao sai và không thấy thay đổi **không chứng minh an toàn**.

Vì vậy hãy nhận diện technology và **đường code thực thi** trước khi chọn probe. Nếu chưa biết engine, nên rà soát source/configuration, không bắn hàng loạt payload ngẫu nhiên và kết luận dựa vào lỗi trả về.

## 4. Bộ probe cơ bản: arithmetic, literal và sai cú pháp có kiểm soát

### Probe A — biểu thức số học vô hại

Khi test một template source **được phép kiểm thử**, có thể dùng:

```text
{{ 7 * 11 }}
```

Nếu engine là Jinja2 và chuỗi đó thực sự nằm trong **template source**, kết quả có thể là `77`. Đây là minh họa cho hành vi evaluator, **không phải lời hứa mọi template engine đều xử lý như vậy**. Nếu chuỗi ấy nằm trong giá trị của biến context, Jinja2 thông thường sẽ hiển thị nó nguyên văn.

### Probe B — literal và chuỗi trông giống mã

So sánh một giá trị thông thường với một giá trị chứa ký hiệu:

```text
Tên báo cáo: Q4
Tên báo cáo: {{ 7 * 11 }}
Tên báo cáo: { { 7 * 11 } }
```

Ở đây cần quan sát chính xác **trường dữ liệu được lưu/đưa ra**. Nếu ký hiệu bị HTML-escape, đó là dấu hiệu về xử lý đầu ra; nếu phép toán bị evaluate, đó là dấu hiệu khác. Nếu ứng dụng có định dạng Markdown hoặc syntax highlighting, những hệ thống đó có thể xử lý ký tự mà không tạo SSTI.

### Probe C — cú pháp không hợp lệ

Trong môi trường test kiểm soát, một marker bị thiếu dấu đóng như `{{ 7 * ` có thể giúp kiểm tra lỗi parser **nếu đang test đúng Jinja2 source context**. Không suy rằng một phản hồi `500` là bằng chứng đủ của SSTI: đó cũng có thể là exception từ validation, API gateway hoặc logic không liên quan.

Lỗi cần được xử lý an toàn: không trả raw exception, tên classpath, variables, template source, connection strings hoặc trace nội bộ ra người gọi. Một test tốt kiểm tra **cả không phát side effect và không lộ thông tin**, thay vì chỉ đếm status code.

### Probe D — phép thử thứ tự đánh giá

Hãy quan sát **dữ liệu ở từng bước** trong một môi trường có instrumentation:

```text
Input từ client
   ↓
Giá trị sau parse/validation
   ↓
Template/expression source trước compile
   ↓
Biến/context được bind
   ↓
Kết quả từ evaluator
   ↓
Output HTML/JSON/PDF được encode
```

Ghi nhận cấu trúc nhưng **không log nguyên secret hoặc toàn bộ context**. Nếu một literal chỉ trở thành expression ở vòng render thứ hai, test phải cover vòng đó. Một phép thử trên output HTTP của vòng đầu có thể bỏ sót rủi ro trong email worker hoặc PDF renderer.

## 5. Bảng cú pháp minh họa theo engine: không copy payload giữa các ngữ cảnh

Các ví dụ sau chỉ chứa toán tử vô hại và **phải được hiểu trong context mà engine thực sự dùng**:

| Engine / ngữ cảnh | Mẫu probe số học minh họa | Điều kiện cần lưu ý |
| --- | --- | --- |
| Jinja2 template source | `{{ 7 * 11 }}` | Chỉ evaluate khi là source/template expression, không tự parse lại context string |
| FreeMarker template source | `${7 * 11}` | Cú pháp interpolation của FreeMarker; kết quả/format theo config |
| Jakarta EL trong JSP/EL hỗ trợ | `${7 * 11}` | Chỉ trong vị trí mà EL được đánh giá, không phải mọi chuỗi chứa marker |
| Spring SpEL qua `parseExpression` | `7 * 11` | Raw SpEL expression có thể không cần marker; template mode dùng cấu hình khác |
| Thymeleaf Spring dialect | `${7 * 11}` bên trong một attribute expression phù hợp | Không suy raw HTML text sẽ tự evaluate; phụ thuộc dialect/context |
| MVEL/JEXL qua API evaluator | `7 * 11` | Dùng khi input thực sự là expression source |
| OGNL qua API parse/evaluate | `7 * 11` | Có thể có cú pháp khác theo framework/embedding |

**Bảng không phải bộ payload phổ quát để quét mọi server.** Ví dụ Spring SpEL dùng trong template parsing có thể dùng **prefix/suffix** do ứng dụng định nghĩa; biểu thức Spring `#{...}` trong cấu hình framework không có nghĩa mọi API `parseExpression` tự nhận dấu bao đó. OGNL, MVEL và JEXL có khả năng khác nhau theo phiên bản và config; cần xem **đúng nơi gọi parser**.

Số học được chọn để **phát hiện khả năng đánh giá** mà không thử nạp kiểu, truy cập thuộc tính nhạy cảm, gọi phương thức hoặc chạy command. Nếu chỉ xác định có đánh giá không, không cần chuyển ngay sang payload nguy hiểm hơn. Phần đánh giá năng lực và quyền nên thực hiện qua **code review, kiểm tra context và unit/integration tests trong môi trường cô lập**.

## 6. Những dấu hiệu dễ bị hiểu sai khi quan sát kết quả

### 6.1. `77` không nhất thiết là injection

Nếu tính năng là “máy tính biểu thức” và user chủ động nhập `7 * 11`, kết quả `77` là **đúng hợp đồng**. Lỗ hổng chỉ tồn tại nếu engine đánh giá input **ngoài ý định**, hoặc tính năng biểu thức được phép nhưng không giới hạn đúng quyền, dữ liệu, hàm, tài nguyên hoặc tenant.

Một phép thử cần ghi rõ:

- **Input field** thực tế dành cho text thuần hay expression?
- **Parser** có được gọi một cách có chủ đích hay không?
- **Policy** của ngôn ngữ biểu thức cho phép những toán tử/function nào?
- **Principal** hiện tại được phép đánh giá biểu thức với dữ liệu nào?

### 6.2. `500` không tự chứng minh có SSTI/RCE

Lỗi server có thể đến từ các nguyên nhân khác. Cần **log server có kiểm soát, test spy parser, trace handler** và chứng cứ về luồng dữ liệu trước khi kết luận expression injection. Khi phát hiện lỗi parse, không trả nguyên diagnostic ra public endpoint.

### 6.3. Output được escape không chứng minh expression chưa evaluate

Auto-escaping HTML hoặc JSON encoding hoạt động **sau** một số bước xử lý biểu thức. Một biểu thức có thể đã được đánh giá trên server, rồi kết quả bị HTML-escape khi hiển thị. Đây là lý do test cần xem **source vs value**, không chỉ nhìn trang có XSS hay không.

### 6.4. Không thấy output không có nghĩa không có side effect

Một expression engine có thể được dùng để quyết định boolean, rule, điều kiện điều hướng hoặc trigger tác vụ. Kết quả evaluation có thể **không bao giờ được phản hồi cho client**. Trong trường hợp này, test cần kiểm tra hành vi qua unit tests, telemetry an toàn hoặc side-effect spies, không mặc định “không thấy 77” nghĩa là không có injection.

## 7. Ví dụ Spring SpEL: dữ liệu threshold không được trở thành expression source

Giả sử backend cần kiểm tra điều kiện **tuổi của user lớn hơn hoặc bằng ngưỡng tối thiểu**. Nếu API nhận ngưỡng từ một hệ thống cấu hình không tin cậy, không được ghép text vào SpEL source:

```java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.StandardEvaluationContext;

// KHÔNG AN TOÀN: raw threshold trở thành một phần biểu thức SpEL.
static boolean isEligibleUnsafe(
    int actualAge, String untrustedThreshold
) {
    ExpressionParser parser = new SpelExpressionParser();
    StandardEvaluationContext context = new StandardEvaluationContext();
    context.setVariable("age", actualAge);

    String expression = "#age >= " + untrustedThreshold;
    Boolean result = parser.parseExpression(expression)
        .getValue(context, Boolean.class);
    return Boolean.TRUE.equals(result);
}
```

Khi `actualAge = 16` và input `untrustedThreshold = "18"`, expression có ý nghĩa so sánh `16 >= 18` và kết quả `false`. Nhưng input thử nghiệm vô hại `"18 or true"` tạo ra expression:

```text
#age >= 18 or true
```

Theo cú pháp SpEL hỗ trợ toán tử boolean, phần `or true` có thể khiến kết quả đánh giá thành `true` dù người dùng chưa đủ tuổi. **Dữ liệu threshold đã thay đổi logic của điều kiện**. Đây là minh họa expression injection trực tiếp vào rule, không cần gọi shell, nạp class hay truy cập secret.

### Phòng vệ A — nếu nghiệp vụ chỉ cần so sánh số, không dùng expression engine

```java
static boolean isEligible(int actualAge, String untrustedThreshold) {
    // Chỉ nhận số nguyên thập phân theo contract; giới hạn range nghiệp vụ.
    if (untrustedThreshold == null ||
        !untrustedThreshold.matches("[0-9]{1,3}")) {
        throw new IllegalArgumentException("INVALID_THRESHOLD");
    }
    int minAge = Integer.parseInt(untrustedThreshold);
    if (minAge < 0 || minAge > 120) {
        throw new IllegalArgumentException("INVALID_THRESHOLD");
    }
    return actualAge >= minAge;
}
```

Cách này loại bỏ hẳn parser biểu thức khỏi bài toán chỉ cần phép so sánh. Input `"18 or true"` bị từ chối vì không phải số theo contract. Tuy nhiên người dùng vẫn không được tự xác định một chính sách tuổi tối thiểu có thẩm quyền nếu nghiệp vụ không cho phép. **Data validation và authorization là hai lớp độc lập**.

### Phòng vệ B — biểu thức cố định, giá trị truyền qua context

Khi một tính năng thật sự cần engine, hãy giữ **expression do code kiểm soát** và đặt các giá trị vào biến thay vì nội suy chúng thành source:

```java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

static boolean isEligibleWithFixedExpression(int age, int minAge) {
    ExpressionParser parser = new SpelExpressionParser();
    var context = SimpleEvaluationContext.forReadOnlyDataBinding().build();
    context.setVariable("age", age);
    context.setVariable("minAge", minAge);

    // Chuỗi biểu thức do developer sở hữu, không bao giờ ghép raw input.
    Boolean result = parser.parseExpression("#age >= #minAge")
        .getValue(context, Boolean.class);
    return Boolean.TRUE.equals(result);
}
```

`SimpleEvaluationContext` là một lựa chọn có phạm vi hoạt động hạn chế hơn `StandardEvaluationContext` đối với nhiều tính năng SpEL, nhưng **không nên được hiểu là sandbox đầy đủ để đánh giá biểu thức do kẻ tấn công viết**. Trong ví dụ, cách phòng trực tiếp là expression source `"#age >= #minAge"` **cố định**; `age` và `minAge` chỉ là dữ liệu. Nếu không cần expression engine, phương án A đơn giản và dễ kiểm tra hơn.

### Test hồi quy cho ví dụ SpEL

```java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class AgeRuleTest {
    @Test
    void thresholdIsDataNotExpression() {
        assertFalse(isEligible(16, "18"));
        assertThrows(IllegalArgumentException.class,
            () -> isEligible(16, "18 or true"));
    }

    @Test
    void fixedExpressionUsesTypedValues() {
        assertFalse(isEligibleWithFixedExpression(16, 18));
        assertTrue(isEligibleWithFixedExpression(20, 18));
    }
}
```

Trong project thực tế, hai hàm phải được đặt trong class/module và import phù hợp; test minh họa có thể điều chỉnh cú pháp JUnit theo project. Quan trọng là **assertion phản ánh contract**, không kiểm thử bằng cách cho expression engine chạy các hàm gây side effect. Nên test thêm input quá dài, số âm, số quá lớn và thao tác với user/tenant ngoài phạm vi cho phép.

## 8. Jinja2: test literal được giữ nguyên, không render lần hai

Với Jinja2, ranh giới phổ biến là **template source** so với **context data**. Đây là một biến thể biểu thức trong template; nếu source được user điều khiển, bài toán thường thuộc SSTI.

```python
from jinja2 import Environment

env = Environment(autoescape=True)
template = env.from_string("<p>{{ label }}</p>")

# label ở vị trí dữ liệu, không phải source.
untrusted_label = "{{ 7 * 11 }}"
html = template.render(label=untrusted_label)

assert html == "<p>{{ 7 * 11 }}</p>"
```

Test này kiểm tra input trông giống template expression không được evaluate. Một test đối chứng **chỉ trong test harness** có thể chứng minh engine đánh giá source expression:

```python
from jinja2 import Environment

env = Environment(autoescape=True)
assert env.from_string("{{ 7 * 11 }}").render() == "77"
```

Không được suy từ việc engine **có khả năng** đánh giá biểu thức ra kết luận endpoint bị SSTI. Cần chứng minh endpoint **đã cho dữ liệu user đi vào source**. Trái lại, test ở context value đúng chưa chứng minh không tồn tại đường render lần hai trong email, PDF hoặc worker.

### Vấn đề double-render

```python
first = env.from_string("{{ label }}").render(
    label="{{ 7 * 11 }}"
)
assert first == "{{ 7 * 11 }}"

# KHÔNG AN TOÀN khi áp dụng lên dữ liệu user ở production.
# Minh họa tác dụng khi nội dung output lại bị compile như template source.
assert env.from_string(first).render() == "77"
```

**Test phòng vệ** nên xác minh hệ thống không gọi `from_string`/`render_template_string` lần hai trên văn bản đã chứa dữ liệu chưa tin cậy. Nếu bắt buộc xử lý nhiều giai đoạn, cần giữ *source trusted* riêng ở từng giai đoạn và truyền dữ liệu qua context thay vì dùng output làm source.

### Autoescape không phải phép thử SSTI

Nếu user nhập HTML `<b>test</b>` và response hiển thị `&lt;b&gt;test&lt;/b&gt;`, điều đó cho thấy HTML escaping hoạt động ở context hiện tại. Nó **không kiểm tra** input `{{ 7 * 11 }}` có thể bị parser đánh giá hay không. Ngược lại, output `77` trong một đường source động chứng minh khả năng đánh giá expression, không có nghĩa trình duyệt có thể chạy JavaScript.

## 9. Khi một rule engine chủ động cho phép biểu thức: test theo policy

Một hệ thống quản lý chương trình khuyến mãi, bộ lọc bảng hoặc rule automation có thể **cố ý** cho người dùng viết biểu thức. Chẳng hạn quyền của một nhân viên được quản lý để tạo điều kiện `total >= 1000`. Kết quả tính toán không phải bug chỉ vì nó được đánh giá; vấn đề là **biểu thức có được thực thi trong phạm vi được cấp hay không**.

Thiết kế một DSL có cấu trúc giúp giới hạn các khả năng:

```json
{
  "field": "totalAmount",
  "operator": "gte",
  "value": 1000
}
```

Ở đây, `field` và `operator` phải thuộc allowlist do hệ thống định nghĩa; `value` là kiểu số được kiểm tra. Đừng chuyển toàn bộ JSON thành source của một ngôn ngữ mạnh rồi đánh giá trong context chứa toàn bộ object của ứng dụng.

### Ví dụ TypeScript không cần expression engine

```ts
type Rule = {
  field: "totalAmount";
  operator: "gte" | "lte";
  value: number;
};

type Order = { totalAmount: number };

function matchesRule(rule: Rule, order: Order): boolean {
  if (!Number.isFinite(rule.value) ||
      rule.value < 0 || rule.value > 1_000_000) {
    throw new Error("INVALID_RULE_VALUE");
  }
  switch (rule.operator) {
    case "gte":
      return order.totalAmount >= rule.value;
    case "lte":
      return order.totalAmount <= rule.value;
  }
}
```

TypeScript type chỉ có tác dụng khi dữ liệu đã được validate; **HTTP JSON cần runtime schema validation**, không ép kiểu kiểu `as Rule` rồi tin mọi field. Bài toán thật phải kiểm tra principal có quyền tạo/sửa rule, rule áp dụng cho dataset/tenant nào và action được kích hoạt khi điều kiện đúng.

### Tập test cho DSL có chủ đích

| Trường hợp | Payload test | Kỳ vọng |
| --- | --- | --- |
| Rule được phép | `field=totalAmount, operator=gte, value=1000` | Kết quả so sánh đúng |
| Field ngoài allowlist | `field=internalSecret` | Reject trước evaluation |
| Operator ngoài allowlist | `operator=callMethod` | Reject, không tạo source expression |
| Value là chuỗi biểu thức | `value="1000 or true"` | Reject vì sai kiểu số |
| Value quá lớn/NaN | Số ngoài range hoặc không hữu hạn | Reject |
| Object có field lạ | JSON chứa `className` hoặc `method` | Reject nếu schema strict |
| Rule trỏ tài nguyên tenant khác | ID hợp lệ nhưng sai tenant | Authorization deny |
| Quá nhiều điều kiện lồng nhau | AST quá sâu | Reject theo depth/node budget |
| Evaluation có side effect | Helper giả lập cố ghi DB | Không có helper effectful trong môi trường được phép |

## 10. Xây test harness có kiểm soát: tách parser, evaluator và side effects

Một test tốt không cần cho phép expression tùy ý thực thi trên server thật. Ở mức unit, có thể **spy** vào nơi compile/evaluate và assert rằng text từ user **không xuất hiện trong source**, còn giá trị đã validate được truyền qua một binding riêng.

Ví dụ Python sử dụng một *fake evaluator* ghi nhận invocation:

```python
from dataclasses import dataclass

@dataclass
class Call:
    source: str
    variables: dict[str, object]

class FakeExpressionEngine:
    def __init__(self) -> None:
        self.calls: list[Call] = []

    def evaluate(self, source: str, variables: dict[str, object]) -> bool:
        self.calls.append(Call(source, variables.copy()))
        # Fake cố ý không parse hoặc thực thi expression.
        return False

def check_age(engine: FakeExpressionEngine, age: int, min_age: int) -> bool:
    if age < 0 or min_age < 0:
        raise ValueError("INVALID_AGE")
    return engine.evaluate(
        "age >= min_age", {"age": age, "min_age": min_age}
    )

fake = FakeExpressionEngine()
check_age(fake, 16, 18)
assert len(fake.calls) == 1
assert fake.calls[0].source == "age >= min_age"
assert fake.calls[0].variables == {"age": 16, "min_age": 18}
```

Ví dụ minh họa **kiểm tra contract của lời gọi parser**; nó không chứng minh engine thật có cú pháp `age >= min_age` hoặc khả năng binding tương ứng. Test tích hợp cần sử dụng đúng API engine/provider/phiên bản để kiểm tra parser thật và quyền của context.

### Khi nào cần integration test trên evaluator thật?

- Khi ứng dụng buộc phải cho phép một tập expression.
- Khi đang sửa một sink đã từng nội suy raw text.
- Khi parser có cơ chế type/property/method resolution phụ thuộc cấu hình.
- Khi engine được cập nhật version hoặc plugin/functions thay đổi.
- Khi một rule có thể mở khóa hành động nhạy cảm hoặc ảnh hưởng tiền, quyền, tài nguyên.

Chạy các bài kiểm thử đó trên môi trường cô lập, dùng **test-only context với dữ liệu giả và helper không gây side effect**. Không truyền production credentials, không kết nối tới hệ thống mạng ngoài phạm vi. Dùng fake/spy cho các helper mà ứng dụng không cho phép gọi, và test rằng chúng có **0 invocation** khi input bị reject.

## 11. Thiết kế negative tests theo từng ranh giới

Đừng chỉ thử chuỗi marker. Cần kiểm tra các điều kiện quanh quá trình parse/evaluate:

| Ranh giới | Input/tình huống | Điều cần xác nhận |
| --- | --- | --- |
| Kiểu dữ liệu | Null, object/array thay string, số dạng sai | Reject trước parse |
| Độ dài | Expression/text vượt tối đa | Reject không cấp parser tài nguyên quá lớn |
| Unicode/canonicalization | Ký tự khoảng trắng, ký tự tương tự dấu đặc biệt | Validate đúng contract; không double-decode |
| Template vs value | `{{ 7 * 11 }}` ở một field text | Không thành source và không evaluate |
| Expression parser | Marker được chọn đúng engine | Kết quả phù hợp policy; không giả định mọi parser giống nhau |
| Quoting | Input có quote, backslash hoặc dấu đóng | Không sửa cấu trúc expression cố định |
| Logical bypass | `18 or true` ở trường số | Reject, không làm điều kiện thành luôn đúng |
| Evaluation context | Tên biến/field không được cấp | Không expose context internals |
| Function allowlist | Tên hàm/method ngoài tập cho phép | Không resolve/call helper ngoài policy |
| Tenant | Rule đang cố xem dữ liệu tenant khác | Authorization deny |
| Resource limits | Cấu trúc lặp hoặc expression AST sâu | Quota/deadline và giới hạn complexity hoạt động |
| Error path | Parse error, evaluator error | Không chuyển thành allow/default-true |
| Second-order | Input từ DB/queue, render lần hai | Kiểm tra lại nguồn/contract tại sink |
| Telemetry | Raw expression chứa dữ liệu cá nhân | Không log secret/source thô trên kênh phổ thông |

### Test một điều kiện khi lỗi phải fail closed

Giả sử rule engine dùng expression để quyết định **có cho phép thao tác hay không**. Một lỗi parse hoặc timeout **không được chuyển thành `true`** chỉ để hệ thống tiếp tục:

```java
// KHÔNG AN TOÀN:
try {
    return evaluateAccessRule(expression, user);
} catch (Exception ex) {
    return true; // Fail open khi không đủ bằng chứng cấp quyền.
}

// THIẾT KẾ HƯỚNG ĐÚNG:
try {
    return evaluateTrustedAccessRule(user);
} catch (RuleUnavailableException ex) {
    return AccessDecision.ERROR;
}
```

Đoạn minh họa không định nghĩa `evaluateAccessRule`, `RuleUnavailableException` hoặc `AccessDecision`; đó là các thành phần thuộc ứng dụng. Điều quan trọng là **ERROR khác ALLOW**. Với những quyết định phân quyền bắt buộc, service gọi phải bảo đảm ERROR **không thực thi hành động**; cách trả response có thể phân biệt lỗi dịch vụ với quyền bị từ chối.

## 12. Quy trình test thực tế: từ giả thuyết đến bằng chứng

### Bước 1 — Xác định tính năng và hợp đồng dữ liệu

Trước khi thử bất kỳ probe nào, ghi lại:

- Endpoint, message consumer hoặc job nào nhận dữ liệu.
- Trường nào chỉ là text thuần, trường nào là **biểu thức được phép**.
- Loại dữ liệu hợp lệ, giới hạn kích thước và nguồn identity.
- Hành động nào sẽ được chạy khi kết quả rule là `true` hoặc `false`.
- Nguồn template/expression source có được kiểm soát bởi code, admin hay người dùng cuối.
- Bất kỳ hệ thống phụ thuộc nào có thể bị tác động: database, email, queue, file, network.

Nếu một rule được chủ động cấp quyền cho editor, hãy xác định **phạm vi của editor**: họ có quyền đọc field nào, viết rule cho dataset nào, và có được kích hoạt action nhạy cảm hay không. “Cho phép viết biểu thức” không đồng nghĩa “cho phép mọi method/bean trong process”.

### Bước 2 — Xây ba đường thử có đối chứng

Ví dụ một trường `label` phải là text thuần:

| Nhóm test | Input | Mục đích |
| --- | --- | --- |
| Baseline | `Quarterly report` | Xác minh tính năng bình thường |
| Marker vô hại | `{{ 7 * 11 }}` | Tìm dấu hiệu template expression bị evaluate |
| Near miss | `{ { 7 * 11 } }` | Phân biệt parser thực với việc ứng dụng thay chuỗi theo cách khác |

Chọn marker **phù hợp với engine thực tế**, không phải lúc nào cũng dùng Jinja2 syntax. Nếu không thể biết engine từ source/config, test trắng hộp ở bước sau thường có giá trị hơn việc đoán engine qua output.

### Bước 3 — Quan sát trước và sau evaluator

Ở unit test, dùng spy/adapter để kiểm tra **chuỗi source mà engine nhận**, những variables được bind và các hàm được cho phép. Trong integration test, quan sát response, event, job và database test. Hạn chế log raw input nhạy cảm; có thể ghi **mã case và loại phép thử** thay vì nội dung đầy đủ.

**Bằng chứng mạnh** không chỉ là thấy `77`; nó gồm trace đường dữ liệu chứng minh source expression được tạo từ input chưa tin cậy, và test hồi quy chứng minh bản sửa đã ngăn input đổi source.

### Bước 4 — Xác định kiểu kết quả

```mermaid
flowchart TD
    A["Test case: input + contract + expected"] --> B["Chạy trên môi trường được phép"]
    B --> C{"Quan sát được gì?"}
    C -->|"Literal giữ nguyên"| D["Có thể đúng boundary; kiểm tra sink khác"]
    C -->|"Biểu thức evaluate"| E{"Có được chủ động cho phép?"}
    E -->|"Không"| F["Injection candidate: truy nguồn source"]
    E -->|"Có"| G["Đánh giá DSL policy / authorization / quota"]
    C -->|"Lỗi hoặc timeout"| H["Phân loại lỗi, xem trace và side effect"]
    F --> I["Sửa ở sink và thêm regression test"]
    G --> I
    H --> I
```

### Bước 5 — Sửa cơ chế, không chỉ chặn một payload

Nếu issue là một field text bị ghép vào expression source, đổi sang **expression template cố định** và truyền field qua biến hoặc bỏ hẳn expression engine. Sau đó test lại với marker và các loại input khác, để chứng minh **cả lớp lỗi** được ngăn thay vì một chuỗi cụ thể.

Nếu issue là một DSL quá rộng, giới hạn AST/grammar/functions, loại bỏ object hoặc helper mạnh khỏi evaluation context, áp authorization trước khi evaluate, và test cả những action có side effect.

### Bước 6 — Ghi kết luận có giới hạn

Ví dụ một kết luận kỹ thuật có giá trị:

> Trong endpoint cập nhật label, giá trị `{{ 7 * 11 }}` được giữ nguyên và spy xác nhận không có lệnh compile template nào nhận label làm source. Với luồng email worker tương ứng, một regression test cũng xác nhận không có render lần hai. Những đường khác chưa được kiểm thử không nằm trong phạm vi kết luận.

Một kết luận như “WAF chặn payload số học nên không thể có expression injection” là **quá mức**; WAF chỉ là một lớp quan sát/ngăn chặn bổ sung và phụ thuộc ngữ cảnh/parser.

## 13. Kiểm thử đen hộp và trắng hộp bổ trợ nhau

### Black-box: quan sát qua giao diện công khai

Khi chỉ có HTTP/API, có thể đối chiếu response body, status, thời gian phản hồi và kết quả nghiệp vụ **trong scope được phép**. Đây là cách phát hiện các dấu hiệu, nhưng hạn chế:

- Output có thể không chứa kết quả expression (rule chỉ quyết định cho phép hay từ chối).
- Ứng dụng có cache, async worker hoặc nhiều vòng render.
- HTML/JSON encoding làm biến đổi output.
- Lỗi 500 hoặc latency tăng có nhiều nguyên nhân.
- Input có thể được validate trước khi đến evaluator trong đường đang thử.

Nếu nghi ngờ injection, xác minh qua instrumentation/source review trong môi trường test để tránh suy đoán. Không dùng dò quét phá hoại, gọi function nhạy cảm hoặc khai thác quyền trên hệ thống không được ủy quyền.

### White-box: xem điểm source được tạo

Đọc code của endpoint, adapter, expression compiler và call sites. Các dạng anti-pattern:

```java
// KHÔNG AN TOÀN: giá trị user nối thành expression source.
String expr = "#order.total >= " + request.getThreshold();
Boolean eligible = parser.parseExpression(expr)
    .getValue(context, Boolean.class);
```

```python
# KHÔNG AN TOÀN nếu untrusted_expression là source tùy ý:
result = expression_engine.evaluate(untrusted_expression, variables)
```

```text
Template source do user tạo
  → Template engine compile
  → Trong template có expression engine đánh giá
  → Output được HTML escape
```

Điểm chung là dữ liệu được dùng ở **vị trí cú pháp** thay vì làm giá trị. Với code Java, một phương án đơn giản là parse threshold thành số rồi so sánh trực tiếp, như phần trước; với tính năng chủ động cho phép expression, cần policy AST và context hạn chế.

### Kết hợp: chứng minh không có side effect

Khi expression result ảnh hưởng tới truy cập, ghi file hoặc gửi thông báo, test nên có spies cho:

- User/tenant authorization service.
- Các method được expose như helper/function.
- Database mutation và job queue publishing.
- Outbound HTTP và email.
- Plugin/class loader hoặc runtime script executor nếu có.

Một request bị reject nhưng đã chạy helper gửi email thì **không được coi là phòng vệ thành công**. Tương tự, lỗi parse sau khi khởi tạo object có side effect có thể đã gây hại dù response trả về lỗi.

## 14. Isolation và resource budgets khi thử engine thật

Một evaluator có thể tiêu thụ CPU, memory, stack, tạo output lớn hoặc gọi những helper được cung cấp. Bởi vậy, ngay cả những test dùng expression hợp lệ vẫn phải thực hiện **trên môi trường đúng giới hạn**.

### Thiết kế test environment

| Tầng | Cấu hình gợi ý | Vì sao |
| --- | --- | --- |
| Dữ liệu | Test-only fixtures, không dùng secret hay account production | Không lộ dữ liệu thật khi test thất bại |
| Identity | Role DB/FS/cloud ít quyền; sandbox riêng khi cần | Hạn chế phạm vi thiệt hại |
| Network | Egress hạn chế, không truy cập internal metadata hoặc production APIs | Tránh side effect ngoài scope |
| Runtime | Deadline, memory/CPU quota, giới hạn số evaluation | Ngăn phép thử làm nghẽn dịch vụ |
| Context | DTO primitives và helper thuần, không đưa service mạnh | Giảm năng lực expression |
| Observability | Correlation ID, loại lỗi, thời lượng, số lần helper gọi | Có bằng chứng mà không log secret |
| Failure behavior | ERROR không được đổi thành ALLOW | Ngăn fail-open khi evaluator không xác minh được policy |

**Sandbox của expression engine không tương đương sandbox của hệ điều hành.** Một cấu hình chỉ cho phép property read hoặc hạn chế type resolution vẫn cần quota, vì biểu thức hợp lệ có thể gây tốn tài nguyên tùy ngôn ngữ. Nếu sản phẩm cho user không tin cậy viết source expression, nên thiết kế DSL nhỏ hoặc cách ly evaluator bằng process với quyền hẹp, thay vì tin một blacklist ký tự.

### Giới hạn AST và số lần tính toán

Khi có một expression DSL hợp lệ:

- Giới hạn **độ dài source**, số node AST, độ sâu lồng nhau, số arguments và phép toán.
- Chỉ hỗ trợ kiểu dữ liệu rõ ràng; không cho truy cập object graph của hệ thống.
- Chỉ cho phép toán tử/hàm thuần được review; hạn chế recursion, vòng lặp và cấp phát bộ nhớ khi engine hỗ trợ.
- Dùng timeout ngoài process hoặc cancellation có kiểm chứng nếu engine có thể không tôn trọng deadline.
- Đặt quota request/user và giới hạn batch size, output bytes.
- Với biểu thức sử dụng regex, cân nhắc ReDoS và cấu hình regex engine riêng.

Không áp dụng “cho chạy bất kỳ expression nhưng timeout 1 giây” như biện pháp duy nhất; trong khoảng thời gian đó, một helper quyền cao vẫn có thể thực hiện side effect hoặc đọc thông tin trái phép.

### Lỗi và retry

Một biểu thức không hợp lệ, sai kiểu hoặc không có quyền **không được tự retry** bằng cách hạ chính sách, bật quyền method resolution hoặc thay evaluator mạnh hơn. Nếu evaluator lỗi hạ tầng, retry có giới hạn chỉ phù hợp với thao tác có thể lặp an toàn; đừng chạy lại những tác vụ đã tạo side effect khi không biết chúng đã hoàn tất hay chưa.

## 15. Từ phép thử sang biện pháp phòng vệ theo engine

| Tình huống phát hiện | Sửa tại gốc | Test hồi quy |
| --- | --- | --- |
| Raw user value bị nối vào SpEL expression | Expression cố định, variable binding hoặc so sánh typed trực tiếp | `18 or true` bị reject trong trường số |
| Text user bị nối vào Jinja2/FreeMarker source | Source template cố định, context value | Marker số học hiển thị nguyên, không evaluate |
| User chọn tên method/bean trong evaluator | Registry/allowlist, không expose bean/service mạnh | Method ngoài policy không được gọi |
| Rule builder chấp nhận field/operator tùy ý | AST schema chặt, enum field/operator, type checking | Field/operation ngoài allowlist bị reject |
| Biểu thức hợp lệ được chạy với context của tenant khác | Object authorization và data minimization | Cross-tenant test không trả dữ liệu/không tạo job |
| Lỗi parse được đổi thành cho phép | Fail closed, result loại ALLOW/DENY/ERROR | Parse/timeout không bao giờ sinh ALLOW |
| Template render lần hai trên dữ liệu lưu từ DB | Giữ trusted source ở mọi vòng render | Dữ liệu từ DB/queue vẫn là literal ở bước sau |
| Expression tốn tài nguyên | Giới hạn độ dài/AST/quota/deadline và isolation | Test vượt ngưỡng bị từ chối/huỷ có kiểm soát |
| Lỗi trả raw diagnostic | Lỗi public ổn định + log đã lọc | Response không lộ classpath, variable names nhạy cảm |

### Phân biệt binding và escaping

**Binding giá trị** là giữ source expression do ứng dụng kiểm soát, đưa dữ liệu vào biến/context typed. Đây là biện pháp gần nhất với **parameterized query** trong SQL.

**Escaping expression syntax** chỉ có ích trong một số API/engine/context khi sản phẩm buộc phải tạo source text. Nó phụ thuộc ngôn ngữ, quoting và các bước decode/parse. Không có “HTML escape”, “SQL escape” hoặc một regex chung nào đủ an toàn cho mọi expression engine.

**Sandbox/allowlist** cần thiết khi tính năng chủ động cho phép user cung cấp **source expression**. Trong trường hợp này không thể biến toàn bộ expression thành giá trị mà vẫn giữ chức năng; phải thiết kế **tập cấu trúc và năng lực được phép**.

### Tại sao blacklist một marker không sửa được gốc?

Nếu ứng dụng cấm `{{` nhưng sau đó đưa input vào SpEL raw parser, payload đó vốn không phải syntax của SpEL API đang dùng. Nếu ứng dụng cấm từ `true` nhưng vẫn ghép input vào expression source, có thể còn nhiều cách sửa ngữ nghĩa điều kiện. Thay vì đuổi theo từng ký tự/chuỗi, hãy chặn **đường đưa dữ liệu vào source** hoặc sử dụng grammar allowlist có parser/AST kiểm soát.

## 16. Thiết kế test tự động cho CI: không chạy payload mạnh để chứng minh lớp phòng vệ

Một bài test hồi quy tốt phải **ổn định, không phụ thuộc secret hoặc network** và chứng minh một invariant của kiến trúc: *giá trị chưa tin cậy không làm thay đổi source expression được phép*.

### Ví dụ pytest: trường tiêu đề không được biên dịch thành template

```python
from jinja2 import Environment

def render_title(title: str) -> str:
    if len(title) > 120:
        raise ValueError("INVALID_TITLE")
    env = Environment(autoescape=True)
    template = env.from_string("<h1>{{ title }}</h1>")
    return template.render(title=title)

def test_expression_marker_is_literal() -> None:
    assert render_title("{{ 7 * 11 }}") == "<h1>{{ 7 * 11 }}</h1>"

def test_html_output_is_encoded() -> None:
    assert render_title("<b>test</b>") == (
        "<h1>&lt;b&gt;test&lt;/b&gt;</h1>"
    )

def test_validation_happens_before_render() -> None:
    try:
        render_title("a" * 121)
        assert False, "Expected INVALID_TITLE"
    except ValueError as error:
        assert str(error) == "INVALID_TITLE"
```

Test thứ nhất chứng minh marker biểu thức đi qua luồng value; test thứ hai kiểm tra HTML output encoding; test thứ ba đảm bảo input sai contract bị từ chối. **Ba phép thử bảo vệ ba đặc tính khác nhau**. Không được suy từ việc HTML đã được escape rằng đường compile template ngoài endpoint này cũng an toàn.

### Ví dụ test negative cho expression rule

Một test an toàn đối với rule threshold phải chứng minh:

```text
Given: user age = 16
When: threshold input = "18"
Then: decision = false

Given: user age = 16
When: threshold input = "18 or true"
Then: validation rejects input before expression compilation

Given: rule source owned by application
When: age=16, minAge=18 bound as typed variables
Then: evaluator returns false, no extra helper is invoked
```

Đừng viết test “biểu thức nguy hiểm nhất có thực thi được không” trên CI dùng production secrets; điều quan trọng là thiết kế khiến **mọi input ngoài contract không thể trở thành source**. Khi cần kiểm chứng sandbox chuyên biệt, hãy làm trong một pipeline cô lập với dữ liệu giả, quota và test harness đã được duyệt.

### Mutation/regression tests

Một kỹ thuật review hữu ích là kiểm tra xem test có **bắt được một thay đổi làm mất ranh giới** không. Ví dụ trong review, giả sử code an toàn `parseExpression("#age >= #minAge")` bị ai đó đổi thành `parseExpression("#age >= " + rawThreshold)`. Test phải phát hiện việc raw threshold xuất hiện trong source hoặc từ chối những giá trị có thể đổi logic, **trước khi bản sửa bị đưa vào production**.

Không cần thực hiện mutation trên branch production; có thể mô phỏng trong test-only fixture hoặc review assertion. Mục tiêu là đánh giá chất lượng test: test chỉ kiểm tra input bình thường sẽ không đủ để phát hiện regression này.

## 17. Đọc kết quả kiểm thử: từ tín hiệu đến mức độ ảnh hưởng

**Một expression probe có kết quả tính toán không trực tiếp nói lên mức độ nghiêm trọng.** Việc phân loại cần thêm bằng chứng:

| Mức quan sát | Bằng chứng | Hướng đánh giá |
| --- | --- | --- |
| **Chỉ có dấu hiệu** | Số học evaluate, syntax error hoặc output thay đổi | Truy vết parser; loại trừ feature hợp lệ/transformations |
| **Injection được xác nhận** | Untrusted data xuất hiện trong source và thay đổi ngữ nghĩa ngoài contract | Sửa source/value boundary; thêm regression test |
| **Vi phạm quyền/ngữ cảnh** | Biểu thức được phép gọi helper/field hoặc xem resource ngoài policy | Giới hạn context/DSL và object authorization |
| **Có side effect** | Helper/handler bị gọi, DB/job/file bị thay đổi trái phép trong test | Xem xét impact và lớp cô lập/quyền |
| **Khả năng rộng hơn đã được chứng minh** | Có evidence về năng lực runtime cụ thể trong môi trường được ủy quyền | Đánh giá theo quyền thực tế, không suy đoán |

Đừng ghi báo cáo “RCE” chỉ vì `{{ 7 * 11 }}` ra `77`. Nó chứng minh **khả năng đánh giá biểu thức trong một ngữ cảnh**, không chứng minh engine có thể chạy lệnh hệ điều hành. Ngược lại, không đánh giá thấp trường hợp biểu thức có thể làm điều kiện authorization luôn đúng: không cần RCE vẫn có thể dẫn tới lộ dữ liệu hoặc hành động trái quyền.

### Một mẫu báo cáo ngắn gọn

```text
Finding: Untrusted threshold affects rule expression
Input: threshold (HTTP JSON, intended numeric)
Sink: SpEL expression source created with string concatenation
Probe: benign boolean suffix in isolated test
Observed: rule result changes from deny to allow
Expected: invalid numeric input rejected before evaluation
Impact: authorization/eligibility logic can be bypassed
Evidence: input-to-source code path + test assertion + no production data
Remediation: parse typed integer; use direct comparison or fixed expression
Regression: test rejects non-numeric threshold and verifies deny result
```

Đây là mẫu thông tin, không phải khẳng định về một ứng dụng cụ thể. Khi báo cáo, nêu **engine/version, phạm vi test, principal, resource, quyền thực thi và điều kiện cần xảy ra**, kèm giới hạn của kết luận.

### Không công bố dữ liệu nhạy cảm trong bằng chứng

Nếu việc thử trên môi trường được ủy quyền làm lộ dữ liệu thật trong log hoặc response, không chép nguyên password, token, tài khoản hoặc thông tin cá nhân vào báo cáo phổ thông. Dùng **redaction**, mã tham chiếu, synthetic fixtures và kênh báo cáo bảo mật theo quy trình tổ chức.

## 18. Các tình huống tự đánh giá

### Tình huống A — Title chứa dấu expression

Một user nhập `{{ 7 * 11 }}` vào tiêu đề. Trang hiển thị nguyên chuỗi này, còn log cho biết engine chỉ render template cố định `<h1>{{ title }}</h1>`.

**Phân tích:** Không có bằng chứng title được compile thành source ở luồng đang thử. Vẫn cần xem các đường khác như email, PDF, batch job và các lần render tiếp theo. Auto-escaping phục vụ output HTML là một lớp khác.

### Tình huống B — Tính toán hợp lệ trong công cụ tạo công thức

Một editor được cấp quyền nhập `7 * 11` vào công cụ công thức và nhận `77`.

**Phân tích:** Đây có thể là tính năng đúng. Kiểm tra editor có quyền sửa công thức, ngôn ngữ công thức có grammar/operator/functions tối thiểu, không expose object/secret, có quota và không tạo side effect ngoài contract. Không gọi là injection chỉ vì expression được đánh giá.

### Tình huống C — Input số bị nối vào SpEL

Backend dùng `"#score >= " + inputThreshold`. Input `"50 or true"` được dùng thay vì integer.

**Phân tích:** Source expression đã do raw input chi phối, có thể làm logic trở thành luôn đúng. Test phòng vệ cần reject threshold không phải số hợp lệ hoặc dùng fixed source với variable binding.

### Tình huống D — Cấm dấu ngoặc nhọn trong input

Một nhóm thêm validation không cho người dùng nhập `{{`, nhưng hệ thống thật dùng raw SpEL expression và vẫn nối input vào source.

**Phân tích:** Cấm marker Jinja2 không giải quyết cú pháp SpEL đang dùng. Tránh blacklist theo payload; thay cách tạo expression hoặc dùng grammar/AST allowlist nếu đây là tính năng expression editor.

### Tình huống E — Một helper có quyền truy cập file

Template editor được phép viết biểu thức giới hạn, nhưng engine expose helper đọc file cấu hình hệ thống. Parser hoạt động đúng theo cú pháp, autoescape bật.

**Phân tích:** Rủi ro nằm ở **capability được expose cho source chưa tin cậy**. Autoescape không thu hồi việc helper đọc dữ liệu; cần bỏ helper khỏi context, giới hạn tài nguyên/role và cân nhắc isolation/sandbox thực sự. Test trên mock helper, không dùng file secret thật.

### Tình huống F — Input từ queue được xem như rule

Một worker nhận text rule qua queue, do hệ thống đối tác có thể gửi. Vì message được đưa qua broker nội bộ, worker gọi expression engine trực tiếp.

**Phân tích:** Queue không tự làm source đáng tin. Worker cần xác thực nguồn, kiểm tra tenant, schema và quyền; nếu chỉ cần điều kiện nghiệp vụ cố định, dùng structured DSL. Nếu chấp nhận source expression thì áp policy của engine, cô lập và quota.

### Tình huống G — Parse lỗi nhưng policy trả ALLOW

Một hệ thống kiểm tra truy cập bằng expression; exception xảy ra thì handler trả `true` để “không làm gián đoạn dịch vụ”.

**Phân tích:** Đây là fail-open nghiêm trọng. Test phải xác minh cả parse errors, timeouts và missing variables đều **không** cấp quyền. Có thể trả kết quả ERROR và response lỗi hạ tầng phù hợp, nhưng không thực thi action chưa được chứng minh là hợp lệ.

### Tình huống H — Không thấy payload trong response

Một expression chỉ quyết định có tạo một job hay không, không in ra kết quả. Pentest chỉ xem HTTP body nên không thấy thay đổi.

**Phân tích:** Quan sát response không đủ. Test unit/integration với spy job publisher hoặc DB state cần kiểm tra việc expression có làm thay đổi **hành vi** ngoài policy không. Không dùng side effect phá hoại để kiểm tra; dùng mock hoặc môi trường riêng.

## 19. Checklist kiểm thử expression payload trước khi release

1. Đã xác định **engine, phiên bản, cú pháp và API parse/evaluate** đang dùng chưa?
2. Trường input có contract là **text thuần** hay **biểu thức được phép**? Principal nào có quyền nhập nó?
3. Có đường nào đưa dữ liệu HTTP/queue/file/DB/AI vào `parseExpression`, `evaluate`, `eval` hoặc template source bằng nối chuỗi không?
4. Probe đã được chọn **theo đúng engine và embedding context**, không suy đoán từ tên công nghệ gần giống chưa?
5. Payload đầu tiên có **không phá hoại, không đọc secret, không gọi helper quyền cao** và chỉ chạy trên môi trường được phép không?
6. Có baseline và near-miss để phân biệt expression evaluation với HTML/JSON formatting hoặc text replacement không?
7. Có xác minh **source mà parser thực sự nhận**, thay vì chỉ nhìn output cuối không?
8. Có test input được truyền như **typed value/context variable**, không được parse lại thành source ở lần xử lý tiếp theo không?
9. Với tính năng DSL hợp lệ, đã allowlist field/operator/function/type, kiểm tra AST/độ sâu và không expose service mạnh chưa?
10. Có kiểm tra principal, tenant, resource và action trước khi đánh giá hoặc tạo side effect không?
11. Khi lỗi parser, thiếu biến, timeout hoặc policy deny, có bảo đảm **không cấp quyền** và không chạy helper không?
12. Test có giám sát side effects qua spy DB/queue/file/network thay vì chỉ HTTP status không?
13. Có giới hạn CPU/memory/time/output/concurrency, sử dụng dữ liệu test và secret giả không?
14. Có test đường gián tiếp: input đã lưu trong DB, queue, email, PDF worker hoặc render lần hai không?
15. Có regression tests cho input số học marker, logical bypass, kiểu sai, field/hàm ngoài allowlist và cross-tenant không?
16. Log và error response có tránh raw expression, credential, object graph, stack trace, classpath và dữ liệu nhạy cảm không?
17. Báo cáo có ghi rõ **bằng chứng và giới hạn kết luận**, không đồng nhất số học được đánh giá với RCE không?

## 20. Tóm tắt

**Test expression payload** không đơn thuần là gửi một chuỗi có dấu ngoặc rồi xem output có biến thành số hay không. Đó là quy trình xác minh **dữ liệu từ đâu đến, có bị đưa vào expression source không, evaluator có năng lực gì và một kết quả có thể dẫn tới hành động nào**.

Một chiến lược test tốt có bốn đặc tính:

- **Đúng engine:** probe phải khớp syntax và cách nhúng expression đang được sử dụng.
- **Đúng ranh giới:** phân biệt biểu thức cố định + biến dữ liệu với expression source do input điều khiển.
- **Đúng bằng chứng:** quan sát source, context, side effects và authorization thay vì chỉ nhìn response/error.
- **Đúng phòng vệ:** ưu tiên bỏ expression engine nếu không cần; nếu cần, sử dụng typed binding, grammar/AST allowlist, data minimization, least privilege, quota và regression tests.

**Ghi nhớ:** Một phép toán vô hại bị đánh giá ngoài ý định là **tín hiệu để kiểm tra và sửa ranh giới dữ liệu–biểu thức**, không tự động là bằng chứng RCE. Khi dữ liệu không tin cậy chỉ còn là **giá trị đã được kiểm tra** hoặc một biểu thức trong **ngôn ngữ được cấp phép và cô lập**, nguy cơ expression injection được giảm ngay tại gốc.
