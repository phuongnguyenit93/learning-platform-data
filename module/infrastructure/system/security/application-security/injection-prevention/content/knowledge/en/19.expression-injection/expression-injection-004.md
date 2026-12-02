# MVEL injection: giữ dữ liệu tách khỏi biểu thức được đánh giá

## 1. MVEL injection là gì?

**MVEL (MVFLEX Expression Language)** là một ngôn ngữ biểu thức dùng trong hệ sinh thái Java để đọc thuộc tính, thực hiện phép tính, so sánh, gọi logic và đánh giá điều kiện trong các ứng dụng có cấu hình hoặc luật nghiệp vụ linh hoạt. MVEL có thể xuất hiện trực tiếp qua thư viện `org.mvel2` hoặc gián tiếp bên trong hệ thống rule, workflow, cấu hình hay sản phẩm tích hợp một expression engine.

**MVEL injection** xảy ra khi dữ liệu không tin cậy đi vào vị trí **mã biểu thức MVEL**, khiến engine phân tích hoặc thực thi cú pháp mà nguồn dữ liệu không có quyền quyết định. Hai tình huống cần phân biệt:

- **Nối input vào source biểu thức:** API dự định nhận một giá trị, nhưng code ghép giá trị ấy vào chuỗi MVEL trước khi gọi `MVEL.eval(...)` hoặc `MVEL.compileExpression(...)`.
- **Chấp nhận nguyên biểu thức từ người gọi:** API chỉ cần một điều kiện nghiệp vụ có giới hạn nhưng lại cho người dùng cung cấp source MVEL tùy ý để đánh giá dưới quyền server.

Không phải lần sử dụng MVEL nào cũng là lỗ hổng. Một biểu thức do đội phát triển tạo và kiểm soát có thể được compile sẵn rồi chạy với biến dữ liệu riêng. Ngược lại, một biểu thức được người dùng chỉnh sửa có thể trở thành **tính năng thực thi code có chủ đích**; khi đó phải đánh giá threat model và quyền thực thi như một môi trường xử lý mã không tin cậy, không thể chỉ gọi nó là “dữ liệu cấu hình”.

Bài thuộc chương **Expression injection** của mô-đun **Injection Prevention**. Cùng nguyên nhân gốc với SQL/NoSQL, OS command, LDAP, XPath, template, XSS hay prompt injection, ranh giới cần giữ là **dữ liệu không tin cậy không được biến thành cú pháp thực thi**. Cách bảo vệ cụ thể phụ thuộc cú pháp và API của MVEL; không thể dùng HTML encoding hoặc SQL escaping để bảo vệ một expression evaluator.

### Sau bài học, người đọc có thể

1. Nhận diện nơi MVEL source được tạo, compile, cache và evaluate.
2. Giải thích sự khác biệt giữa **expression source**, **compiled expression** và **variable context**.
3. Phân biệt **expression injection**, lỗi phân quyền và chạy rule tùy ý như một tính năng sản phẩm.
4. Viết Java code giữ expression cố định, validate giá trị và bind biến thay vì nối chuỗi.
5. Thay một phần nhu cầu biểu thức động bằng enum, rule table hoặc DSL/AST giới hạn.
6. Phân tích nguy cơ khi context chứa object có quyền, khi bật import/method/property access và khi compile/evaluate code người dùng.
7. Thiết kế kiểm thử bảo đảm input không thay đổi chương trình và quyền thực thi.

## 2. Ba thành phần của một lời gọi MVEL

Một biểu thức MVEL có thể dùng các giá trị trong **variable context**:

```text
Expression source do server kiểm soát:
    totalCents >= minTotalCents && status == 'PAID'

Variable context:
    totalCents     = 25000
    minTotalCents  = 20000
    status         = "PAID"

Evaluation result:
    true
```

Trong ví dụ trên:

- `totalCents`, `minTotalCents` và `status` là **tên biến xuất hiện trong source**.
- Các số nguyên và chuỗi được truyền như **giá trị** trong context.
- Toán tử `>=`, `&&` và phép so sánh `==` thuộc **chương trình do server định nghĩa**.
- Kết quả `true` là dữ liệu đầu ra, không phải bằng chứng rằng bất cứ biểu thức nào cũng được phép đánh giá.

MVEL hỗ trợ nhiều loại biểu thức hơn điều kiện boolean đơn giản. Khả năng chính xác phụ thuộc phiên bản và cách engine được tích hợp. Một số cấu hình có thể cho phép truy cập thuộc tính, gọi method, biểu thức tạo đối tượng hoặc các tính năng mở rộng. Không nên coi MVEL là một “string comparator” vô hại mà không xem xét ngữ cảnh engine đang được cấp.

### API thường gặp trong MVEL2

| API hoặc thành phần | Vai trò | Lưu ý bảo mật |
| --- | --- | --- |
| `MVEL.eval(expression, vars)` | Phân tích và đánh giá một chuỗi biểu thức với variables | Nguy hiểm nếu `expression` đến từ nguồn không tin cậy. |
| `MVEL.compileExpression(source)` | Biên dịch source thành biểu diễn có thể thực thi | Compile không phải kiểm tra an toàn; source vẫn quyết định logic. |
| `MVEL.executeExpression(compiled, vars)` | Thực thi biểu thức đã biên dịch với variables | An toàn về **source injection** khi `compiled` thật sự do server kiểm soát và variables không bị đánh giá lại như code. |
| `ParserContext` / cấu hình parser | Cấu hình typing, inputs/imports và những đặc tính của biểu thức | Tùy chọn kiểu và compile **không phải sandbox bảo mật**. |
| Context/root object | Dữ liệu và đối tượng mà biểu thức có thể truy cập | Đưa service, session, repository hay object giàu method có thể mở rộng quyền của một biểu thức không tin cậy. |

**Không đánh đồng cú pháp hợp lệ với quyền hợp lệ.** Một chương trình compile thành công có thể vẫn truy cập dữ liệu nhạy cảm hoặc thực hiện tính toán ngoài mục tiêu nghiệp vụ nếu engine và context cho phép.

## 3. Trust boundary: từ HTTP input đến expression evaluator

```mermaid
flowchart TD
    A["Client / DB / queue / rule config"] --> B{"Input có được dùng làm source MVEL?"}
    B -->|"Có: nối chuỗi hoặc eval raw"| C["MVEL parser / compiler"]
    C --> D["Expression có quyền của môi trường server"]
    D --> E["Object context, method, dữ liệu, tài nguyên"]
    B -->|"Không: dữ liệu theo schema"| F["Validate kiểu, enum, quyền"]
    G["Expression cố định hoặc DSL được duyệt"] --> H["Evaluate với context tối thiểu"]
    F --> H
    H --> I["Output/authorization/resource limits"]
```

Những nguồn không nên mặc nhiên tin cậy:

- HTTP query/body/path/header; cấu hình do khách hàng hoặc admin nghiệp vụ chỉnh sửa.
- Rule hoặc expression được lấy từ database, cache, file JSON/YAML, bảng Excel hay queue.
- Dữ liệu từ API đối tác, kết quả tìm kiếm hoặc response của LLM.
- Giá trị đã được lưu trước đó rồi được ghép vào biểu thức ở một bước xử lý sau (*second-order injection*).
- Template hoặc script được nạp từ file mà người dùng có quyền upload/thay thế.

**“Đã nằm trong database” không phải lý do để coi source là trusted.** Cần truy vết **ai có quyền tạo và sửa** chuỗi đó, quy trình duyệt và cách nó được sử dụng ở evaluator.

Một chuỗi dữ liệu thông thường có thể vô hại trong context nhưng lại là code tại sink MVEL. Ví dụ, chuỗi `"totalCents >= 100"` chỉ là text nếu được lưu trong trường ghi chú; nó trở thành một điều kiện khi ứng dụng gọi `MVEL.eval(noteText, vars)`.

## 4. Anti-pattern: nối dữ liệu vào source trước khi đánh giá

### 4.1. Ghép ngưỡng số từ client vào điều kiện

Giả sử backend chỉ muốn kiểm tra đơn hàng có tổng tiền lớn hơn hoặc bằng ngưỡng do caller chọn:

```java
import java.util.Map;
import org.mvel2.MVEL;

public boolean unsafeCheck(
        String rawThreshold,
        int totalCents
) {
    // KHÔNG AN TOÀN: rawThreshold được parse như cú pháp MVEL.
    String expr = "totalCents >= " + rawThreshold;
    Object result = MVEL.eval(
        expr,
        Map.of("totalCents", totalCents)
    );
    return Boolean.TRUE.equals(result);
}
```

Một đầu vào hợp lệ là `"10000"`, tạo `totalCents >= 10000`. Nhưng nếu gửi chuỗi `"0 || true"`, expression được tạo sẽ là:

```text
totalCents >= 0 || true
```

Ở đây caller đã đưa **toán tử logic** vào source, khiến kết quả có thể đúng bất kể tổng tiền. Ví dụ chỉ minh họa **thay đổi điều kiện** trên dữ liệu giả, không yêu cầu chạy lệnh hệ điều hành. Rủi ro thực tế còn phụ thuộc source, quyền và cấu hình tích hợp MVEL.

Điểm sai không phải là chuỗi số “chưa được escape” theo một chuẩn chung. Điểm sai là **một giá trị nghiệp vụ bị biên dịch thành biểu thức**. Sửa bằng cách parse sang số, kiểm tra phạm vi, rồi bind giá trị hoặc so sánh trực tiếp trong Java.

### 4.2. API nhận nguyên rule expression

```java
// KHÔNG AN TOÀN nếu hợp đồng chỉ cho phép chọn loại điều kiện.
String rule = request.getParameter("rule");
Object result = MVEL.eval(rule, variables);
```

Nếu product chỉ hỗ trợ “đơn hàng trên ngưỡng”, “đã thanh toán” và “khách hàng VIP”, thì cho caller viết nguyên MVEL source là trao quyền kiểm soát chương trình vượt xa nhu cầu nghiệp vụ. Dù chỉ mong nhận phép so sánh, source có thể dùng các khả năng của expression engine mà API không dự định hỗ trợ.

Nếu sản phẩm **chủ ý** cho user viết rule MVEL, đây không còn là lỗi nối chuỗi đơn thuần; cần phân quyền biên soạn, duyệt, publish, giới hạn các đặc tính của ngôn ngữ và cô lập đánh giá theo mô hình chạy mã không tin cậy.

### 4.3. Ghép tên thuộc tính, method hoặc path

```java
// KHÔNG AN TOÀN: fieldName có thể trở thành cú pháp property/method.
String expr = "order." + fieldName + " == expectedValue";
Object result = MVEL.eval(expr, variables);
```

Binding value không tự kiểm soát được **identifier** hoặc expression fragment. Nếu ứng dụng cần chọn trường `status` hay `totalCents`, phải map từ enum nghiệp vụ sang **các biểu thức server định nghĩa**, hoặc viết Java code trực tiếp. Không lấy raw property path từ request chỉ vì nó thỏa regex chữ/số/chấm.

### 4.4. Cache hoặc compile không loại bỏ lỗ hổng

```java
// KHÔNG AN TOÀN: source vẫn bị điều khiển từ request.
Serializable program = MVEL.compileExpression(rawRule);
Object result = MVEL.executeExpression(program, variables);
```

Chuyển từ `eval` sang `compileExpression` rồi `executeExpression` **không thay đổi nguồn gốc của source**. Cache compiled expression chỉ có thể thay đổi hiệu năng và vòng đời lưu trữ; nó không biến source không tin cậy thành source đáng tin.

Ngoài ra, compile với input tùy ý trên mỗi request có thể dẫn tới **CPU/memory exhaustion**, cache nở vô hạn và nhiều biểu thức đắt đỏ ngay cả khi ứng dụng không trả dữ liệu nhạy cảm.

## 5. Sửa đúng: expression cố định, giá trị được validate và bind

Nếu nghiệp vụ thực sự muốn dùng MVEL cho một điều kiện cố định, hãy đưa **giá trị** vào context thay vì source. Ví dụ dưới dùng API MVEL2 thông dụng; chi tiết dependency/phiên bản phải được xác nhận trong dự án thực tế.

```java
import java.io.Serializable;
import java.util.Map;
import java.util.Set;
import org.mvel2.MVEL;

public final class SafeOrderRule {
    private static final String TRUSTED_RULE =
        "totalCents >= minTotalCents && status == 'PAID'";

    // Source là hằng số do server phát hành, không từ request.
    private static final Serializable COMPILED =
        MVEL.compileExpression(TRUSTED_RULE);

    private static final Set<String> ALLOWED_STATUS =
        Set.of("PAID", "PENDING", "CANCELLED");

    public static boolean qualifies(
        String rawMinTotal,
        int totalCents,
        String status
    ) {
        final int minTotalCents;
        try {
            minTotalCents = Integer.parseInt(rawMinTotal);
        } catch (NumberFormatException ex) {
            throw new IllegalArgumentException("Invalid minimum");
        }

        if (minTotalCents < 0 || minTotalCents > 1_000_000) {
            throw new IllegalArgumentException("Minimum out of range");
        }
        if (totalCents < 0 || status == null
                || !ALLOWED_STATUS.contains(status)) {
            throw new IllegalArgumentException("Invalid order data");
        }

        // Context chỉ chứa primitive/immutable data cần cho biểu thức.
        Map<String, Object> vars = Map.of(
            "totalCents", totalCents,
            "minTotalCents", minTotalCents,
            "status", status
        );

        Object result = MVEL.executeExpression(COMPILED, vars);
        return Boolean.TRUE.equals(result);
    }
}
```

**Điều gì thay đổi về bảo mật?**

1. `TRUSTED_RULE` là chuỗi source **do lập trình viên kiểm soát**. Không nối `rawMinTotal` hoặc `status` vào source này.
2. `Integer.parseInt` yêu cầu ngưỡng có dạng số nguyên được Java chấp nhận, sau đó code kiểm tra **khoảng giá trị**. Chuỗi `"0 || true"` sẽ bị từ chối trước khi tới MVEL.
3. `Map.of` giữ các giá trị trong biến context; chúng không được parse thành MVEL source.
4. Context chỉ chứa số nguyên và chuỗi, không truyền `request`, repository, security context, service object hoặc đối tượng có phương thức nhạy cảm.
5. Biểu thức đã biên dịch không cần nhận thêm fragment, function name hay property path từ client.
6. Phân quyền vẫn là bước độc lập: nếu người gọi không được phép truy vấn đơn hàng của tenant nào đó, source an toàn về injection không tự cấp hay kiểm tra quyền đó.

**Giới hạn của ví dụ:** với một phép so sánh đơn giản, dùng **Java trực tiếp** thường dễ hiểu và giảm attack surface hơn MVEL. Minh họa MVEL chỉ hữu ích để thấy API binding. Mọi expression source dù cố định cũng phải được review và test theo semantics của phiên bản MVEL triển khai.

### Biến context không được đánh giá lại như code

Binding chỉ giữ an toàn khi engine nhận giá trị như dữ liệu. Nếu một chương trình có logic đọc `ruleText` trong context rồi lại gọi `MVEL.eval(ruleText, ...)`, ranh giới đã bị phá ở **lần đánh giá thứ hai**. Vì vậy phải kiểm tra **toàn bộ luồng** dữ liệu, không chỉ lời gọi đầu tiên.

## 6. Khi có nhiều rule: enum và registry thay vì raw MVEL

Nhiều sản phẩm chỉ cần một số ít loại điều kiện nhưng đã đưa MVEL vào để “dễ mở rộng”. Khi đó registry có kiểm soát thường phù hợp hơn.

```java
import java.util.Map;
import java.util.function.Predicate;

public final class OrderChecks {
    public record Order(int totalCents, String status) {}

    private static final Map<String, Predicate<Order>> CHECKS = Map.of(
        "paid", order -> "PAID".equals(order.status()),
        "large", order -> order.totalCents() >= 100_000
    );

    public static boolean evaluate(
        String rawCheck,
        Order order
    ) {
        if (rawCheck == null || order == null
                || order.totalCents() < 0) {
            throw new IllegalArgumentException("Invalid order");
        }

        Predicate<Order> check = CHECKS.get(rawCheck);
        if (check == null) {
            throw new IllegalArgumentException("Unknown check");
        }

        return check.test(order);
    }
}
```

Ở đây:

- Caller chọn `"paid"` hoặc `"large"` — **không** viết MVEL source.
- Các predicate Java đã được compile, review và phát hành với code.
- Có thể giới hạn role được chọn một số rule; **allowlist không thay authorization**.
- Với dữ liệu của nhiều tenant, truy vấn database và cung cấp đối tượng `Order` phải được phân quyền trước khi rule chạy.
- `Map` immutable trong ví dụ; không có endpoint cho caller tự thay đổi registry.

Nếu quy tắc cần thay đổi theo cấu hình, có thể lưu **giá trị của tham số** thay vì source. Ví dụ, một bản ghi cấu hình có `minTotalCents=100000`; backend validate số nguyên rồi dùng một hàm Java cố định.

## 7. DSL/AST giới hạn cho yêu cầu điều kiện linh hoạt

Khi nghiệp vụ cần kết hợp nhiều điều kiện, nên chọn một **định dạng biểu thức dữ liệu** có grammar nhỏ và kiểm tra bằng schema thay vì nhận MVEL source tùy ý.

Ví dụ JSON mô tả một phép so sánh:

```json
{
  "op": "gte",
  "field": "totalCents",
  "value": 100000
}
```

Phía server định nghĩa rằng `op` chỉ được `gte` hoặc `eq`, `field` chỉ nằm trong allowlist, và kiểu `value` phải phù hợp. Một mô hình đơn giản bằng Java 17:

```java
public sealed interface OrderRule
    permits MinimumTotalRule, StatusRule {
    boolean matches(OrderView order);
}

public record OrderView(int totalCents, String status) {}

public record MinimumTotalRule(int threshold)
    implements OrderRule {

    public MinimumTotalRule {
        if (threshold < 0 || threshold > 1_000_000) {
            throw new IllegalArgumentException("Invalid threshold");
        }
    }

    @Override
    public boolean matches(OrderView order) {
        return order.totalCents() >= threshold;
    }
}

public record StatusRule(String expectedStatus)
    implements OrderRule {

    public StatusRule {
        if (!"PAID".equals(expectedStatus)
                && !"PENDING".equals(expectedStatus)) {
            throw new IllegalArgumentException("Invalid status");
        }
    }

    @Override
    public boolean matches(OrderView order) {
        return expectedStatus.equals(order.status());
    }
}
```

**Parser API chưa được viết trong ví dụ:** HTTP JSON phải được parse thành **đúng một** loại rule trên cơ sở enum được phép, từ chối trường lạ và kiểm tra kiểu, độ dài, giới hạn lồng nhau. Không được thêm một nhánh `RawMvelRule`, `CallMethodRule` hoặc `ExpressionFromClient` làm “lối thoát” rồi tự động evaluate string.

Một DSL có thể thêm `all`/`any` và các phép toán khác nếu thực sự cần, nhưng phải giới hạn:

| Bề mặt | Giới hạn nên có |
| --- | --- |
| Số node AST | Giới hạn tổng số điều kiện. |
| Độ sâu | Giới hạn nested `all`/`any` và đệ quy. |
| Trường được đọc | Allowlist field theo role; không có property path tùy ý. |
| Toán tử | Enum theo kiểu dữ liệu: số, text, boolean, ngày. |
| Giá trị | Schema runtime với min/max, kích thước, định dạng và encoding rõ ràng. |
| Method/function | Chỉ hàm thuần đã được phép; mặc định không có I/O/reflect/constructor. |
| Chi phí chạy | Deadline, số record, concurrency và rate limit. |
| Output | Kiểm tra kiểu, giới hạn kích thước, encode đúng sink tiếp theo. |

**AST có kiểu không tự là sandbox** nếu AST vẫn có node tùy ý gọi method, truy cập tài nguyên hoặc thực thi mã. Sức mạnh bảo vệ đến từ **tập thao tác được phép** và việc evaluator chỉ thực hiện đúng tập đó.

## 8. ParserContext, typing và “sandbox” MVEL: giới hạn cần biết

MVEL2 có các API cấu hình/`ParserContext` và có thể hỗ trợ chế độ kiểm tra kiểu mạnh hơn hoặc khai báo inputs tùy phiên bản. Những lựa chọn này có ích để phát hiện **lỗi lập trình, kiểu hoặc tên biến**, nhưng không được quảng bá thành cơ chế cô lập mã không tin cậy.

| Cơ chế | Giúp ích gì? | Không giải quyết điều gì? |
| --- | --- | --- |
| Đặt input variables có kiểu | Tăng khả năng phát hiện sai kiểu/sai tên biến. | Không chứng minh biểu thức không thể truy cập tài nguyên hoặc method khác. |
| Strong typing | Giảm một số trường hợp kiểu mơ hồ khi compile. | Không phải chính sách phân quyền và không giới hạn I/O/CPU. |
| Compile source trước | Kiểm tra cú pháp, chuẩn bị biểu diễn chạy. | Không phân biệt source của attacker với source trusted. |
| Không đưa helper nhạy cảm vào context | Thu hẹp object graph hiển lộ. | Không đủ nếu engine vẫn có khả năng truy cập class/constructor/static API/extension theo cấu hình. |
| Chặn từ khóa bằng regex | Có thể loại một vài input cụ thể. | Không bảo đảm bao phủ cú pháp tương đương, property/method access, alias hay phiên bản khác. |
| ClassLoader riêng | Hỗ trợ tổ chức/nạp class theo ứng dụng. | Không mặc nhiên là security boundary chống code tùy ý. |
| Timeout | Giảm khả năng lệnh chiếm slot quá lâu. | Không ngăn side effect xảy ra trước deadline hay quyền truy cập ngoài phạm vi. |

### 8.1. Vì sao không thể chỉ “lọc dấu chấm” hoặc tên method?

Các ngôn ngữ biểu thức thường có nhiều cách biểu diễn truy cập dữ liệu, lời gọi method, property và phép toán. Việc chỉ cấm `.`, `new`, `class` hoặc một tên phương thức cụ thể vừa có thể chặn dữ liệu hợp lệ, vừa bỏ sót những cú pháp khác.

Một biểu thức chỉ có toán tử số học cũng có thể tạo ra chi phí tính toán lớn nếu không có giới hạn tài nguyên, tùy chức năng engine. Chặn từ khóa **không ngăn được DoS**.

### 8.2. Java SecurityManager không phải kế hoạch chính

Không nên thiết kế an toàn cho MVEL tùy ý chỉ dựa vào Java `SecurityManager`, vốn đã bị hạn chế và loại bỏ khỏi vai trò kiểm soát đáng tin cậy trên nhiều JDK hiện đại. Hãy sử dụng thiết kế **không đánh giá source không tin cậy** khi có thể; nếu yêu cầu sản phẩm buộc phải chạy mã do người khác viết, cần một ranh giới **process/VM/container** phù hợp threat model với quyền hệ điều hành và quota thực tế.

### 8.3. Kiểm tra phiên bản và tích hợp cụ thể

MVEL có thể xuất hiện thông qua engine khác (ví dụ rule/workflow platform), kèm import, property handler, resolver, dữ liệu root hoặc helper do nền tảng đăng ký. Không giả định rằng cấu hình mặc định của thư viện MVEL2 độc lập giống cách MVEL được nhúng trong một sản phẩm cụ thể.

Khi review, phải xác định **phiên bản chính xác**, ai tạo `ParserContext`, loại object nào được đặt trong variables, classpath và các function/helper được expose, cũng như quyền của process thực thi evaluator.

## 9. Context là một phần của bề mặt tấn công

Giả sử một biểu thức được đánh giá trên object `user`. Nếu ứng dụng đưa toàn bộ một service object có method vào context, khả năng của biểu thức sẽ phụ thuộc vào API được engine cho phép truy cập, không chỉ vào tên biến dự định dùng.

### Context không nên chứa gì?

```text
Không truyền vào MVEL context nếu không thật sự cần:

- HttpServletRequest / HttpSession đầy đủ
- DataSource, JDBC connection, repository hoặc service container
- filesystem, network client, process runner
- classloader hoặc reflection-related helpers
- security token, secret, environment map
- object quản trị có method ghi/xóa dữ liệu
- dữ liệu của tenant hoặc người dùng khác
```

Thay vào đó, tạo DTO/Map **chỉ có dữ liệu cần thiết**:

```java
Map<String, Object> vars = Map.of(
    "totalCents", order.totalCents(),
    "status", order.status(),
    "isVerifiedCustomer", verifiedCustomer
);
```

Nếu input `order` đến từ database, backend phải kiểm tra quyền truy cập record trước khi dựng context. Một expression hợp lệ có thể lộ dữ liệu **nếu ứng dụng đã đặt dữ liệu bí mật vào context**. Đây là vấn đề ủy quyền và thu hẹp quyền, không chỉ là source injection.

### Tránh “truy vấn theo thuộc tính tùy ý”

Khi caller chỉ được lọc theo `status` và `totalCents`, đừng cho họ gửi `fieldPath` như `customer.internalNotes` và tự dùng trong MVEL. Tên property cũng là **lựa chọn cấu trúc và dữ liệu**; nó cần allowlist và kiểm tra quyền theo field.

## 10. Khi sản phẩm thật sự cho người dùng viết MVEL rule

Có những sản phẩm quản trị workflow hoặc automation cần một ngôn ngữ luật. Khi đó cần **quyết định rõ** ai được viết, duyệt và chạy rule, rule chạy trên dữ liệu nào, và những API nào được cung cấp.

### 10.1. Ưu tiên giảm ngôn ngữ trước khi cô lập

Nếu nhu cầu chỉ là điều kiện boolean trên vài field, DSL/AST hạn chế phù hợp hơn một MVEL interpreter đa dụng. Nếu sản phẩm đã cho người dùng viết MVEL, có thể cần kế hoạch thay thế hoặc cơ chế **compile/validate chỉ một tập con** do một parser/semantic checker thực sự kiểm soát. Một regex hoặc danh sách từ khóa cấm **không đủ** để chứng minh tính an toàn.

### 10.2. Tách evaluation khỏi backend quyền cao

```mermaid
flowchart TD
    A["Rule author gửi source"] --> B["Identity/RBAC, review, phiên bản hóa"]
    B --> C["Job queue + size/rate limits"]
    C --> D["Worker cô lập, không có secret"]
    D --> E["Compile rule trong isolation"]
    E --> F["Evaluate trên DTO đã phân quyền"]
    F --> G["Output cap và validate"]
    G --> H["Thu hồi worker/process tree/temp files"]
    H --> I["Audit, kết quả có kiểm soát"]
```

Các lớp cần triển khai theo threat model:

- **Identity & lifecycle:** phân quyền tạo/sửa/duyệt/publish rule; có version, audit và rollback.
- **Isolation:** worker/process tách biệt backend, tài khoản ít quyền, không chia sẻ session, DB credential hoặc cloud metadata.
- **Filesystem/network:** workspace tạm, filesystem read-only khi có thể, chặn egress/ingress không cần thiết, bảo vệ đường tới metadata service.
- **CPU/RAM/PID/disk/output:** giới hạn cả compile và evaluate; không chỉ HTTP timeout.
- **Input dataset:** chuyển DTO đã được phân quyền, giới hạn số record/field; không cấp quyền truy vấn lại DB tùy ý.
- **Classpath/dependency:** chỉ dùng thư viện đã được quản lý; không để caller tự nạp jar, classpath hoặc custom method handler.
- **Cancellation/cleanup:** thu hồi process tree, file tạm, queue slot khi timeout hoặc lỗi; tránh retry vô hạn.
- **Monitoring:** audit theo rule ID, tenant ID, request ID, resource use; tránh log secret, PII và source nhạy cảm không cần thiết.

**Container không phải bảo đảm tuyệt đối.** Nếu đối tượng được phép nộp code có thể cố ý tìm cách vượt sandbox, cần cân nhắc isolation mạnh hơn (VM/microVM), hardening kernel, seccomp/AppArmor/SELinux, chính sách mạng, cập nhật runtime và kiểm thử tách biệt tenant.

Nếu **không có** hệ thống isolation đủ tin cậy theo yêu cầu sản phẩm, không nên triển khai endpoint thực thi MVEL source do caller tự gửi. Chuyển yêu cầu sang DSL hẹp và tập hàm được phép.

## 11. Kiểm thử MVEL injection

Kiểm thử bằng biểu thức an toàn trên dữ liệu giả, không chạy payload truy cập file/network hoặc lệnh hệ điều hành trên môi trường thật. Mục tiêu là xác nhận **source luôn do server kiểm soát**, values không bị compile, và hiệu quả phân quyền không phụ thuộc vào lỗi parser.

### 11.1. Ma trận kiểm thử

| Ca kiểm thử | Input hoặc trạng thái | Kết quả kỳ vọng |
| --- | --- | --- |
| Ngưỡng hợp lệ | `rawMinTotal="10000"` | Parse thành số nguyên, bind biến, evaluate đúng. |
| Giá trị giống toán tử | `rawMinTotal="0 || true"` | Bị parser số từ chối trước MVEL; không đổi source. |
| Dấu nháy/ký tự cú pháp | `"' && true"` ở field string | Là dữ liệu hoặc bị schema từ chối; không ghép thành expression. |
| Expression đầy đủ từ client | Request có `rule="true"` | API thông thường không cho raw rule; từ chối field ngoài hợp đồng. |
| Ngưỡng âm/quá lớn | `-1` hoặc `999999999` | Bị range validation từ chối. |
| Kiểu object/array | JSON object khi cần scalar | Runtime schema từ chối; không tự `toString()` rồi compile. |
| Field được phép | `field=status` trong DSL | Ánh xạ tới node/field đã duyệt. |
| Field trái quyền | `field=secretToken` | Bị allowlist và authorization từ chối. |
| Method/property path tùy ý | `field=customer.internalNotes` | Không cho client tạo MVEL property expression mới. |
| Node AST không hỗ trợ | `op=invokeMethod` | DSL parser/semantic validator từ chối. |
| AST quá sâu | Nhiều điều kiện `all`/`any` | Depth/node budget chặn trước đánh giá. |
| Context giàu quyền | Service/repository object | Không được đưa vào map biến cho rule không tin cậy. |
| Trùng tenant | Rule yêu cầu dữ liệu tenant khác | Resource authorization chặn trước evaluation. |
| Source lấy từ database | Một string giống MVEL đã lưu | Không tự compile; cần xác định người sở hữu và phê duyệt. |
| Compile liên tục | Nhiều source khác nhau | API bình thường không compile per-request raw source; quota/cache có giới hạn. |
| Đánh giá quá lâu | Rule test gây tính toán dài trong worker cô lập | Deadline/resource limit thu hồi worker, không để task orphan. |
| Output bất thường | Kết quả không phải boolean | Bị kiểm tra kiểu/semantic contract từ chối. |
| Thực thi tại sink thứ hai | Text rule đi qua queue/templating | Không bị evaluate lại ở bước sau. |
| Update engine version | Thay thư viện MVEL/rule platform | Regression test cho parser, imports, method access và permission boundaries. |
| Khi chạy user-authored rules | Rule không được duyệt, không có quyền | Không publish/evaluate ngoài môi trường cách ly. |

### 11.2. Unit test cho fixed expression

Với `SafeOrderRule`, test không cần biểu thức độc hại:

```java
import static org.junit.jupiter.api.Assertions.*;

class SafeOrderRuleTest {
    @org.junit.jupiter.api.Test
    void validatesThresholdAndEvaluatesFixedExpression() {
        assertTrue(SafeOrderRule.qualifies(
            "10000", 25000, "PAID"
        ));

        assertFalse(SafeOrderRule.qualifies(
            "30000", 25000, "PAID"
        ));

        assertFalse(SafeOrderRule.qualifies(
            "10000", 25000, "PENDING"
        ));

        assertThrows(
            IllegalArgumentException.class,
            () -> SafeOrderRule.qualifies(
                "0 || true", 25000, "PAID"
            )
        );
    }
}
```

Test nên kết hợp với kiểm tra kiến trúc: **không tồn tại đường đi nào từ request field đến `MVEL.eval(raw)` hoặc `MVEL.compileExpression(raw)`** ở API được thiết kế chỉ nhận tham số nghiệp vụ. Có thể viết adapter/repository test để chặn mọi source khác ngoài tập hằng số đã duyệt.

### 11.3. Integration test phải xét effective privileges

Nếu một sản phẩm có policy cho phép rule tác động đến dữ liệu, integration test cần sử dụng ít nhất hai tenant với quyền khác nhau và workspace cô lập. Xác nhận rule không đọc field ngoài quyền, không tự thay đổi nguồn expression hoặc context, không truy cập file/network, và bị chấm dứt trong ngân sách tài nguyên. **Mock một evaluator trả `false` không chứng minh được sandbox an toàn.**

## 12. Những hiểu lầm thường gặp

- **“MVEL chỉ là so sánh chuỗi nên không có injection.”** MVEL là một expression language; cú pháp và tính năng vượt xa một phép so sánh đơn giản tùy tích hợp.
- **“`compileExpression` an toàn hơn `eval` đối với raw input.”** Nếu source do caller điều khiển thì compile trước không sửa được trust boundary.
- **“Strong typing hoặc ParserContext tạo sandbox.”** Những API đó không phải bằng chứng cô lập quyền thực thi.
- **“Cấm dấu chấm, từ `new` hoặc một vài method name là đủ.”** Blacklist ký tự không đảm bảo ngăn mọi đường thực thi hoặc lạm dụng tài nguyên.
- **“Đã đưa input vào Map nên luôn an toàn.”** Nếu Map chứa source được evaluate lại hoặc object giàu quyền, rủi ro vẫn còn.
- **“Một rule đã lưu trong DB là đáng tin.”** Quyền ghi và quá trình duyệt mới quyết định nguồn code có được tin hay không.
- **“Chỉ chạy rule read-only thì không nguy hiểm.”** Nó vẫn có thể làm lộ dữ liệu hoặc tiêu thụ quá nhiều CPU/RAM.
- **“Không có exception nghĩa là biểu thức hợp lệ về bảo mật.”** Parser đánh giá tính hợp lệ về cú pháp/ngữ nghĩa ngôn ngữ, không kiểm tra quyền nghiệp vụ.
- **“Chỉ dùng timeout là đủ.”** Side effect có thể xảy ra trước timeout; process tree và quota vẫn phải quản lý.
- **“Cho user nhập rule là một biến thể của nhập text.”** Nếu rule được compiler/evaluator xử lý như chương trình, đó là **quyền viết code**, không chỉ là dữ liệu.
- **“Regex xác thực rồi nối vào biểu thức là tương đương binding.”** Validation có thể cần nhưng không tạo cùng ranh giới cấu trúc như binding biến vào source cố định.
- **“Dùng container là chắc chắn an toàn.”** Quyền host, network, secret, filesystem, kernel và cơ chế cô lập vẫn cần kiểm định.

## 13. Checklist code review: MVEL injection

1. Ở đâu trong hệ thống đang dùng `MVEL.eval`, `MVEL.compileExpression`, `MVEL.executeExpression` hoặc engine có nhúng MVEL?
2. Source expression có bao giờ chứa dữ liệu từ HTTP, file, queue, DB, API đối tác, LLM hoặc cấu hình do khách hàng chỉnh sửa không?
3. Nếu input chỉ là giá trị, đã parse/validate kiểu và bind qua variables thay vì nối vào source chưa?
4. Nếu input là tên field/method, option hoặc fragment, đã dùng enum/allowlist/AST để tránh raw expression chưa?
5. Source được compile có thực sự thuộc tập hằng số/template đã được duyệt, có version và kiểm soát quyền sửa không?
6. Có đường đánh giá lần hai từ một context string, template output hoặc rule đã lưu không?
7. `ParserContext`, imports, helper, root object và classpath có được xem xét theo phiên bản MVEL/rule engine cụ thể không?
8. Context có chỉ gồm dữ liệu tối thiểu, không có service object, HTTP session, token, secret, I/O hoặc repository ngoài nhu cầu không?
9. Quyền user/role/tenant và quyền đọc từng record/field có được kiểm tra **trước khi** đánh giá rule không?
10. Nghiệp vụ có thể thay MVEL tùy ý bằng Java function, enum, rule table hoặc DSL/AST giới hạn không?
11. Nếu thực sự cho user viết MVEL, source có được duyệt/publish theo quyền, chạy trong worker cô lập, không có secret và có quota không?
12. Compile và evaluation có deadline, memory/CPU/PID/output/concurrency limit, process cleanup và monitoring không?
13. Diagnostics/log có tránh lộ expression nhạy cảm, path, dữ liệu khách hàng và secret; output có được validate/encode theo sink không?
14. Test đã kiểm tra trường hợp `0 || true` là **giá trị bị từ chối** chứ không thành toán tử, cũng như field trái quyền, dữ liệu second-order, kiểu sai và resource limits chưa?

**Nguyên tắc cốt lõi:** **MVEL expression là chương trình; dữ liệu nghiệp vụ không được trở thành source của chương trình đó**. Ưu tiên tính toán trực tiếp bằng Java hoặc DSL/AST có giới hạn. Khi cần MVEL cho logic trusted, giữ source cố định và bind các giá trị đã validate qua variable context tối thiểu. Nếu cho user tự viết biểu thức, hãy coi đó là quyền thực thi mã cần phân quyền, cô lập và giới hạn tài nguyên riêng.
