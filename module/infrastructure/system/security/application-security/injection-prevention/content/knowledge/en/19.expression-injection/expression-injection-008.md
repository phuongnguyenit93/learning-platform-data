# Allowlist property access: giới hạn thuộc tính mà Expression Language được phép đọc

## 1. Vấn đề: một tên thuộc tính cũng có thể trở thành quyền truy cập

Trong ứng dụng dùng **Expression Language (EL)**, lập trình viên thường cho phép biểu thức đọc thuộc tính của một object, ví dụ trạng thái đơn hàng, tổng tiền, tên khách hàng hoặc thuộc tính tài khoản. Điều đó hữu ích cho tính toán, điều kiện hiển thị và báo cáo, nhưng cũng tạo rủi ro: **nếu dữ liệu không tin cậy quyết định thuộc tính nào được truy cập, ứng dụng có thể làm lộ dữ liệu hoặc cho phép hành vi vượt quá nhu cầu nghiệp vụ**.

Ví dụ trong **Spring Expression Language (SpEL)**, một biểu thức minh họa có thể truy cập thuộc tính của biến:

~~~text
#order.status
#order.totalMinor
#order.customer.email
~~~

Ba đường truy cập này không có cùng mức độ nhạy cảm. UI báo cáo có thể chỉ cần `status` và `totalMinor`; việc đọc `customer.email` có thể đòi hỏi một quyền khác. Một object còn có thể liên kết đến các object lớn hơn, getters tự tải dữ liệu hoặc methods có side effects.

**Allowlist property access** là quy tắc **chỉ cho phép truy cập một tập thuộc tính cụ thể, được định nghĩa trước bởi server và phù hợp với quyền của người gọi**, thay vì tin bất kỳ tên thuộc tính, đường dẫn lồng nhau hoặc expression do client gửi.

Bài học này thuộc chương **Expression injection** của module `SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION`. Module tìm hiểu các lỗ hổng khi dữ liệu không đáng tin bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection, cũng như parameterization, output encoding, kiểm thử và phòng vệ theo ngữ cảnh. Với Expression Language, **property selection** là một điểm quan trọng trong ranh giới **dữ liệu → cấu trúc biểu thức → năng lực của evaluator**.

> **Nguyên tắc chính:** chỉ cho người dùng chọn những tên trường đã được server công bố và cho phép; không để client định nghĩa đường property bất kỳ. Nếu không cần một expression engine, hãy đọc thuộc tính bằng code hoặc mapping trực tiếp.

### Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **expression source**, **property path**, **runtime value**, **evaluation context** và **authorization**.
2. Nhận diện lỗi khi chuyển chuỗi từ request thành property expression.
3. Thiết kế allowlist chính xác theo **thao tác, đối tượng, vai trò và tenant**.
4. Dùng mapping từ **field ID → getter/DTO** thay vì dynamic reflection, raw SpEL/OGNL/MVEL.
5. Hiểu giới hạn của `SimpleEvaluationContext`, getter chỉ đọc và sandbox.
6. Ngăn truy cập gián tiếp qua nested paths, indexed properties, methods, maps hoặc object graph.
7. Viết unit/integration tests bao gồm trường hợp từ chối, quyền, Unicode và rủi ro vận hành.

## 2. Expression injection khác với việc đọc thuộc tính thông thường ra sao?

Một biểu thức tin cậy có thể đọc thuộc tính hợp lệ:

~~~java
// Ý tưởng: expression do developer định nghĩa trước.
String expression = "#order.status == 'paid'";
~~~

Nếu `order` được tạo từ một DTO đã được authorize và expression source do server kiểm soát, đó là cách dùng EL bình thường. Ngược lại, đoạn sau tạo source từ một trường người dùng:

~~~java
// ANTI-PATTERN: dữ liệu từ client quyết định expression source.
String fieldPath = request.getParameter("field");
String expression = "#order." + fieldPath;

Object value = parser.parseExpression(expression)
                     .getValue(evaluationContext);
~~~

Lập trình viên có thể chỉ dự định cho phép `status` hoặc `totalMinor`. Nhưng `fieldPath` được ghép vào **cú pháp EL trước khi parser chạy**. Nếu không có ràng buộc, client không chỉ chọn “một giá trị” mà đang ảnh hưởng **đường truy cập object graph, và có thể cả cấu trúc biểu thức**.

Cần phân biệt hai lỗi:

- **Expression-source injection:** client thay đổi cú pháp mà evaluator được yêu cầu parse, có thể vượt khỏi một property path đơn thuần.
- **Unauthorized property access:** cú pháp vẫn hợp lệ, nhưng field được đọc nằm ngoài quyền/nghiệp vụ, ví dụ `billingEmail`, `internalNotes` hoặc thông tin của tenant khác.

Hai lỗi có thể xảy ra cùng nhau; **allowlist property** giúp giới hạn cả hai khi được áp dụng **trước khi tạo source**, nhưng không thay thế kiểm soát quyền và giới hạn evaluation context.

## 3. Mô hình đường đi của dữ liệu

~~~mermaid
flowchart TD
    A["Request: field ID<br/>status, total_minor, ..."] --> B["Parse kiểu + validate schema"]
    B --> C["Authorize actor, tenant,<br/>operation và field"]
    C --> D{"Field nằm trong allowlist?"}
    D -->|Không| E["Từ chối và audit metadata"]
    D -->|Có| F["Mapping ID tới getter cố định<br/>hoặc expression được duyệt"]
    G["Resource DTO đã ràng buộc quyền"] --> F
    F --> H["Đọc dữ liệu như value"]
    H --> I["Serialize/output encode<br/>theo context"]
    J["Raw property path / expression"] -. "KHÔNG cho đi thẳng" .-> K["EL parser với object graph rộng"]
~~~

Điểm **ra quyết định** phải nằm ở backend. UI có thể chỉ hiển thị các lựa chọn hợp lệ, nhưng client vẫn có thể tự tạo HTTP request với tên field khác. Do đó, “dropdown đã giới hạn” không phải là kiểm soát bảo mật.

### 3.1. Những gì phải được server kiểm soát

| Thành phần | Kiểm soát mong muốn |
| --- | --- |
| **Field ID** trong request | Chỉ chấp nhận mã thuộc tập cho phép, ví dụ `status` |
| **Đường property thực** | Chỉ lấy từ mapping literal trong code, không nối raw field |
| **Object được đọc** | DTO/resource đã được kiểm tra quyền và tenant |
| **Kiểu giá trị trả về** | Rõ ràng theo schema: string, int, bool, datetime... |
| **Quyền theo field** | Có thể khác nhau giữa support, finance và end user |
| **Thao tác** | Read, sort, filter, export có allowlist **khác nhau** |
| **Output** | Chỉ serialize những field được phép, encode theo sink |
| **Evaluation engine** | Nếu cần dùng, source và context được ràng buộc chặt |

Một trường có thể **được phép hiển thị** nhưng **không được phép lọc** vì filter có thể làm lộ sự tồn tại của dữ liệu nhạy cảm. Một trường có thể được phép **sắp xếp** nhưng không được phép **xuất raw value**. Thiết kế allowlist vì thế nên gắn với từng operation.

## 4. Tại sao “read-only property” vẫn có rủi ro?

Một nhầm lẫn là: “Evaluator chỉ đọc property nên không thể nguy hiểm”. Có ít nhất năm lý do điều đó không đúng.

1. **Lộ dữ liệu:** đọc email cá nhân, secret, token hoặc tài chính cũng là hậu quả dù không ghi dữ liệu.
2. **Object graph rộng:** `order.customer.organization...` có thể đi tới object chứa dữ liệu ngoài nhu cầu.
3. **Getter có side effects:** một số getter có thể thực hiện lazy loading, truy vấn DB, HTTP call, tính toán tốn tài nguyên hoặc biến đổi trạng thái; tên “getter” không bảo đảm thuần.
4. **Metadata/reflection:** một số ngôn ngữ biểu thức và cấu hình cho phép đường truy cập dẫn tới class/type/method/bean, mở rộng năng lực của evaluator.
5. **Authorization:** đúng thuộc tính của **sai tài nguyên hoặc sai tenant** vẫn là lỗi.

~~~text
Object graph ví dụ:

Order
 ├── reference               (cần hiển thị)
 ├── status                  (cần hiển thị)
 ├── totalMinor              (finance mới được xem)
 ├── customer
 │    ├── displayName
 │    ├── personalEmail       (nhạy cảm)
 │    └── identityDocument    (nhạy cảm hơn)
 ├── paymentProvider
 │    └── credentials         (không bao giờ expose)
 └── auditTrail              (nội bộ)
~~~

Khi cho client đi tự do trong graph, việc “chỉ đọc” không còn là ranh giới bảo mật đủ mạnh.

## 5. Anti-pattern 1: ghép property path vào SpEL

~~~java
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;

ExpressionParser parser = new SpelExpressionParser();

String propertyPath = request.getParameter("property");
String source = "#order." + propertyPath;

// KHÔNG AN TOÀN nếu propertyPath do client kiểm soát.
Object result = parser.parseExpression(source)
                      .getValue(evaluationContext);
~~~

Các vấn đề:

- `propertyPath` không được chứng minh là **tên của một field đã cho phép**.
- Nó có thể chứa dấu phân cách path, indexed access, syntax khác hoặc cố gắng truy cập đối tượng liên quan.
- `evaluationContext` có thể cung cấp năng lực mạnh hơn mục tiêu hiển thị.
- Nếu root là ORM entity, việc đọc property có thể gây lazy loading hoặc truy cập dữ liệu nhạy cảm.
- Một property lấy được hợp lệ về cú pháp vẫn có thể vi phạm chính sách quyền.

**Không sửa bằng cách cấm một vài chuỗi như `class` hay `getClass`.** Danh sách cấm không bao quát hết đường truy cập, các object mới được thêm sau này hoặc những cú pháp thay thế của engine.

### 5.1. Anti-pattern 2: dynamic reflection

Không chỉ expression engine mới gây vấn đề. Ví dụ code Java tự đọc property bằng tên từ request:

~~~java
// Pseudocode chống chỉ định nếu fieldPath đến từ input ngoài:
// beanWrapper.getPropertyValue(request.getParameter("field"))
// propertyUtils.getProperty(bean, request.getParameter("field"))
~~~

Các utility reflection và property access thường hỗ trợ nested/indexed properties. Nếu biến `field` không có allowlist, đây cũng là một **rủi ro object exposure**, dù không nhất thiết là EL injection theo định nghĩa hẹp.

Cách giải quyết tốt nhất thường là **mapping từ tên field công khai sang getter cụ thể** chứ không chuyển tên trường client thành lời gọi reflection tùy ý.

## 6. Thiết kế allowlist theo field ID, không theo chuỗi đường dẫn

Đầu vào nên là một **public field ID** có ý nghĩa nghiệp vụ, không phải một property path tự do:

~~~json
{
  "order_id": "ord_123",
  "field": "status"
}
~~~

Backend ánh xạ:

~~~text
"status"       -> OrderSummary::status
"reference"    -> OrderSummary::reference
"total_minor"  -> OrderSummary::totalMinor (yêu cầu quyền finance)
~~~

Và **không** công bố mapping cho:

~~~text
"customer.email"
"customer.identityDocument"
"paymentProvider.credentials"
"class"
"getClass()"
"someField[0]"
~~~

Điều cốt lõi: public field ID là tên hợp đồng API, **không nhất thiết trùng tên getter/attribute nội bộ**. Khi object model thay đổi, chỉ mapping phía server thay đổi. Client không được biết hoặc điều khiển đường đi trong object graph.

### 6.1. Allowlist mang tính “deny by default”

- Nếu field không có trong map: **từ chối**.
- Nếu field có trong map nhưng không phù hợp role/operation: **từ chối**.
- Nếu field có quyền nhưng resource không thuộc actor: **từ chối**.
- Nếu thiếu giá trị: áp dụng contract cho `null`, không tự “thử field khác”.
- Không fallback từ field bị cấm sang `toString()` hoặc serialize cả object.

**Không làm động mapping bằng cách quét mọi getter public của class.** Một trường mới thêm vào model có thể vô tình được phơi lộ nếu allowlist được sinh bằng reflection tự động.

## 7. Ví dụ Java hoàn chỉnh: mapping sang getter cố định

Ví dụ dưới đây không dùng SpEL cho việc đọc ba field. Đây là lựa chọn tốt vì **không có lý do cần expression engine** chỉ để lấy một field đã biết.

~~~java
import java.util.Map;
import java.util.function.Function;

public final class OrderFieldReader {

    public enum Role {
        SUPPORT,
        FINANCE
    }

    // DTO dành cho luồng đọc, không phải ORM entity đầy đủ.
    public record OrderSummary(
        String reference,
        String status,
        long totalMinor
    ) {}

    // Field mà cả support và finance được phép đọc.
    private static final Map<String, Function<OrderSummary, ?>> COMMON =
        Map.of(
            "reference", OrderSummary::reference,
            "status", OrderSummary::status
        );

    // Field bổ sung chỉ được đọc khi caller có quyền FINANCE.
    private static final Map<String, Function<OrderSummary, ?>> FINANCE_ONLY =
        Map.of(
            "total_minor", OrderSummary::totalMinor
        );

    public static Object read(
        OrderSummary order,
        String requestedField,
        Role authenticatedRole
    ) {
        if (order == null || authenticatedRole == null
            || requestedField == null) {
            throw new IllegalArgumentException("Invalid request");
        }

        Function<OrderSummary, ?> getter = COMMON.get(requestedField);

        if (getter == null && authenticatedRole == Role.FINANCE) {
            getter = FINANCE_ONLY.get(requestedField);
        }

        if (getter == null) {
            throw new IllegalArgumentException("Unsupported field");
        }

        return getter.apply(order);
    }
}
~~~

Giả định quan trọng:

- `authenticatedRole` phải do backend lấy từ **authenticated identity/authorization service**, không lấy trực tiếp từ một field `role` trong request.
- `order` phải đến từ truy vấn **đã ràng buộc quyền trên resource và tenant**.
- Object `OrderSummary` là DTO giới hạn, không chứa email, token hoặc tham chiếu DB.
- Map chỉ chứa những getter literal do code định nghĩa. Không dùng reflection theo tên client.
- Ví dụ có hai role và ba field để dễ hiểu. Production có thể cần permissions chi tiết hơn (`ORDER_READ_FINANCE`, `EXPORT_DATA`), nhưng ý tưởng vẫn vậy.

### 7.1. Tại sao không dùng switch với tên getter động?

Cả `switch (requestedField)` và mapping `Map<String, Function<...>>` **đều có thể an toàn** nếu case/mapping là literal do server định nghĩa. Ngược lại, việc nội suy `requestedField` vào một tên method hoặc một expression source tạo đường truy cập động không kiểm soát.

### 7.2. Thêm field mới phải là thay đổi có chủ đích

Khi product bổ sung trường `riskScore` cho `OrderSummary`, nó **không tự xuất hiện trong `COMMON` hay `FINANCE_ONLY`**. Lập trình viên phải xem xét và thêm mapping theo quyền nếu thật sự cần. Đây là đặc tính an toàn của **default deny**.

## 8. Kiểm thử Java: chấp nhận đúng field, từ chối đường truy cập khác

~~~java
import static org.junit.jupiter.api.Assertions.*;

import org.junit.jupiter.api.Test;

class OrderFieldReaderTest {

    private final OrderFieldReader.OrderSummary order =
        new OrderFieldReader.OrderSummary(
            "ORD-123",
            "paid",
            125000L
        );

    @Test
    void supportCanReadPublicFields() {
        assertEquals(
            "paid",
            OrderFieldReader.read(
                order, "status", OrderFieldReader.Role.SUPPORT
            )
        );
    }

    @Test
    void financeCanReadFinanceOnlyField() {
        assertEquals(
            125000L,
            OrderFieldReader.read(
                order, "total_minor", OrderFieldReader.Role.FINANCE
            )
        );
    }

    @Test
    void supportCannotReadFinanceOnlyField() {
        assertThrows(
            IllegalArgumentException.class,
            () -> OrderFieldReader.read(
                order, "total_minor", OrderFieldReader.Role.SUPPORT
            )
        );
    }

    @Test
    void nestedAndReflectionLookingPathsAreRejected() {
        String[] denied = {
            "customer.email",
            "class",
            "getClass()",
            "status.class",
            "status[0]",
            "toString()",
            "",
            "STATUS"
        };

        for (String field : denied) {
            assertThrows(
                IllegalArgumentException.class,
                () -> OrderFieldReader.read(
                    order, field, OrderFieldReader.Role.FINANCE
                ),
                "Unexpected field accepted: " + field
            );
        }
    }
}
~~~

Bài test xác minh **allowlist field/role trong một hàm cụ thể**. Nó không kiểm tra resource authorization hoặc nguồn `authenticatedRole`. Cần bổ sung test tích hợp ở controller/repository để chứng minh một user tenant A không chọn được order thuộc tenant B.

### 8.1. Đừng kiểm tra chỉ “hàm không ném exception”

Một test chỉ gọi `read(order, "status", role)` có thể bỏ sót các đường truy cập đặc biệt. Negative cases về **nested path, method-looking syntax, field không tồn tại, role không đủ quyền và null** là phần quan trọng nhất của allowlist test.

## 9. Khi cần SpEL: giữ expression source cố định

Nhiều hệ thống đã dùng SpEL để tính một rule. Hướng thiết kế tốt là **không cho user gửi property path vào expression**, mà chuyển các scalar values cần thiết vào context.

Ví dụ:

~~~java
import org.springframework.expression.Expression;
import org.springframework.expression.ExpressionParser;
import org.springframework.expression.spel.standard.SpelExpressionParser;
import org.springframework.expression.spel.support.SimpleEvaluationContext;

public final class OrderEligibility {

    private static final ExpressionParser PARSER =
        new SpelExpressionParser();

    // Source cố định do code duyệt, không phụ thuộc request.
    private static final Expression RULE =
        PARSER.parseExpression(
            "#orderStatus == 'paid' and #totalMinor >= #minTotal"
        );

    public static boolean eligible(
        String validatedStatus,
        long authorizedTotalMinor,
        long minTotal
    ) {
        if (minTotal < 0 || minTotal > 1_000_000_000L) {
            throw new IllegalArgumentException("Invalid threshold");
        }

        SimpleEvaluationContext context =
            SimpleEvaluationContext.forReadOnlyDataBinding().build();

        context.setVariable("orderStatus", validatedStatus);
        context.setVariable("totalMinor", authorizedTotalMinor);
        context.setVariable("minTotal", minTotal);

        return Boolean.TRUE.equals(
            RULE.getValue(context, Boolean.class)
        );
    }
}
~~~

**Ở đây không cần property access động**: context chỉ chứa ba scalar variables. Nếu người gọi có nhu cầu chọn trường, backend có thể dùng mapping ở mục 7 để chọn scalar value đã được authorize, rồi truyền scalar đó cho một expression literal khác đã được phê duyệt.

### 9.1. SimpleEvaluationContext không phải property allowlist tự động

`SimpleEvaluationContext` của Spring SpEL có phạm vi tính năng hẹp hơn `StandardEvaluationContext`, nhưng điều đó **không tự đồng nghĩa chỉ có đúng các property nghiệp vụ được phép**. Ví dụ nếu context được cấu hình cho phép đọc bean properties và bạn đưa vào một object nhiều thuộc tính, những thuộc tính được property accessor hỗ trợ có thể vẫn đọc được.

Vì vậy:

- Không đưa entity/bean graph rộng vào context do user-authored expressions truy cập.
- Không chỉ dựa vào “read-only” để chống lộ dữ liệu.
- Kiểm tra các custom property/method/index resolvers thực tế.
- Không cho user truyền raw source ngay cả khi đang dùng SimpleEvaluationContext.
- Ưu tiên DTO tối thiểu hoặc **scalar variables** cho những rule đơn giản.

### 9.2. Vì sao StandardEvaluationContext cần thận trọng hơn?

`StandardEvaluationContext` có tập khả năng SpEL rộng và hỗ trợ cấu hình property/method/type/bean resolvers. Nếu một biểu thức có nguồn không đáng tin chạy với context giàu object, đánh giá cần bao gồm đường đến methods, types và tài nguyên khác; **property allowlist một mình không đủ để biến evaluator thành sandbox**.

Nếu sản phẩm phải cho người dùng viết biểu thức, cân nhắc một **DSL hạn chế** hoặc engine chuyên biệt được cô lập thay vì trực tiếp dùng toàn bộ SpEL.

## 10. Nếu dùng custom PropertyAccessor: áp dụng nhiều lớp

Một số hệ thống cần tích hợp với expression engine và cho phép đọc một tập thuộc tính của object. Khi đó có thể viết **custom property accessor** chỉ nhận các property name đã được công bố, song phải kiểm tra toàn bộ bề mặt evaluator.

Ở mức thiết kế:

~~~text
canRead(target, propertyName):
    return target là DTO được phép
       AND propertyName thuộc allowlist của operation
       AND authenticated actor có quyền field

read(target, propertyName):
    nếu không được phép -> từ chối
    nếu được phép -> gọi getter cố định từ mapping

canWrite(...):
    return false

write(...):
    luôn từ chối
~~~

**Đây là pseudocode**, không phải API implementation đầy đủ cho mọi version SpEL. Trong triển khai thật, interface `PropertyAccessor` và `TypedValue` có contract của Spring mà phải tuân thủ.

### 10.1. Những lỗi vẫn có thể xảy ra

- Vẫn còn các property accessors khác trong context nên request đi đường khác.
- Map/index access không được kiểm soát cùng chính sách.
- Method resolvers, type references hoặc functions còn khả năng vượt phạm vi property accessor.
- Root object hoặc variable khác expose một đường object graph không qua accessor được viết.
- Một getter đã allowlist nhưng có side effect hoặc truy cập data tenant khác.
- Context bị tái sử dụng giữa các request, làm lộ variables/permissions.

**Không kết luận an toàn chỉ vì đã viết `canRead` theo allowlist.** Phải kiểm tra cả expression syntax được chấp nhận, context composition và toàn bộ resolvers hoạt động trong engine/phiên bản triển khai.

## 11. Nested paths: không chấp nhận “dotted path” tùy ý

Một endpoint có thể muốn hiển thị tên người mua. Yêu cầu này **không bắt buộc** cho client quyền truy cập vào:

~~~text
customer.name
customer.email
customer.address
customer.paymentMethods
customer.account.owner
customer.account.settings
...
~~~

Nếu hỗ trợ `"customer." + subPath`, allowlist cấp đầu `customer` không còn đủ; client có thể đi sâu vào nhiều property. Thay vào đó, ánh xạ **public ID không có ý nghĩa navigation**:

~~~text
"buyer_name" -> orderSummary.buyerDisplayName
"order_total" -> orderSummary.totalMinor
~~~

Dữ liệu `buyerDisplayName` nên được backend tạo ra sau khi đã xác minh nguồn và quyền, không expose toàn bộ object `Customer` trong evaluator chỉ để lấy một trường.

### 11.1. Các biến thể đường truy cập cần nhận diện

| Dạng source / selector | Nguy cơ |
| --- | --- |
| `customer.email` | Nested property đi sang object liên quan |
| `items[0].price` | Indexing vào collection và object graph |
| `attributes['secret']` | Truy cập key map không nằm trong schema public |
| `customer?.email` | Safe-navigation giúp xử lý null, **không** kiểm tra quyền |
| `getCustomer().getEmail()` | Method invocation thay vì property lookup |
| `class`, `getClass()` hoặc metadata tương tự | Có thể là đường introspection tùy runtime/engine |
| `orders.![...]` hoặc cú pháp projection của engine | Có thể xử lý/duyệt collection lớn |
| `customer.address.city` | Property path nhiều cấp, cần quyền và giới hạn sâu |

Danh sách ví dụ mô tả các nhóm cú pháp, **không có nghĩa tất cả được hỗ trợ bởi mọi engine**. Không nên tạo denylist chuỗi con dựa vào bảng này. Hãy **chỉ nhận public field IDs thuộc enum**; nếu thực sự cần nested data, công bố mapping toàn phần sang một scalar DTO đã được duyệt.

### 11.2. Safe navigation không phải security guard

Một biểu thức dạng `customer?.email` có thể không lỗi khi `customer` là `null`, nhưng vẫn đọc email khi object tồn tại. Nó **không** quyết định actor có quyền xem email hay không.

## 12. Map/index access và serializer mặc định

Ngay cả khi đã giới hạn bean property access, một expression engine có thể được cấu hình đọc key từ `Map`, phần tử `List` hoặc dữ liệu JSON. Các API này cũng phải chịu allowlist.

Ví dụ object context:

~~~json
{
  "public": {"status": "paid"},
  "internal": {"fraud_note": "restricted"}
}
~~~

Nếu evaluator được đưa **toàn bộ map** và một selector do client quyết định, client có thể yêu cầu `internal` dù property accessor cho Java bean đã bị hạn chế. Phòng vệ:

- Chỉ đưa vào context **map đã lọc đúng schema và quyền**.
- Không cho client chọn arbitrary map key hoặc JSONPath-style traversal.
- Dùng getter mapping/DTO được thiết kế riêng cho view.
- Nếu cần thao tác trên list, giới hạn số phần tử, depth và field của từng item.
- Đừng dùng chức năng “serialize object as JSON” làm fallback khi tên field không được hỗ trợ.

**Một map chỉ đọc vẫn có thể chứa dữ liệu không được phép đọc.**

## 13. Allowlist khác nhau theo hành động: read, filter, sort và export

Một thuộc tính có thể có ý nghĩa khác nhau ở các API:

| Field | Hiển thị | Lọc | Sắp xếp | Export |
| --- | --- | --- | --- | --- |
| `reference` | Cho phép | Cho phép | Cho phép | Cho phép |
| `status` | Cho phép | Cho phép | Cho phép | Cho phép |
| `total_minor` | Theo quyền | Theo quyền | Theo quyền | Theo quyền |
| `customer_email` | Có thể chỉ support được xem | Có thể không cho lọc | Thường không cần | Quyền/export policy riêng |
| `fraud_flag` | Chỉ bộ phận được chỉ định | Không mặc định | Không mặc định | Không mặc định |
| `internal_note` | Không công khai | Không công khai | Không công khai | Không công khai |

Bảng chỉ là **chính sách minh họa**, không phải quy định mặc định của mọi hệ thống. Điểm quan trọng là mỗi endpoint phải dùng **allowlist theo khả năng (capability)**, không một `ALLOWED_PROPERTIES` toàn cục được chia sẻ cho mọi thao tác.

### 13.1. Filter có thể làm lộ dữ liệu mà không trả field

Nếu không được xem `fraud_flag` nhưng lại được phép lọc `fraud_flag=true`, user có thể suy luận tình trạng của record qua số lượng kết quả. Vì vậy, **permission “filter by field” có thể nhạy cảm như permission đọc giá trị field**.

Tương tự, sort theo thuộc tính nhạy cảm có thể tạo kênh tiết lộ thứ tự/xếp hạng. Không cho phép chỉ vì output không có cột đó.

### 13.2. Export thường có bề mặt khác UI

Một màn hình có thể che email nhưng endpoint CSV export lại serialize toàn bộ DTO/entity. Phải áp allowlist ở **đường xuất dữ liệu thực tế**, không chỉ ở frontend.

## 14. DSL thay cho EL khi người dùng muốn chọn điều kiện

Giả sử một sản phẩm muốn người dùng tạo bộ lọc:

~~~text
status = "paid" AND total_minor >= 100000
~~~

Không nên cho client gửi trực tiếp biểu thức SpEL hoặc property path:

~~~json
{"expression": "#order.status == 'paid' and #order.totalMinor > 100000"}
~~~

Dùng cấu trúc dữ liệu giới hạn:

~~~json
{
  "all": [
    {"field": "status", "op": "eq", "value": "paid"},
    {"field": "total_minor", "op": "gte", "value": 100000}
  ]
}
~~~

Backend kiểm tra:

1. `field` là public ID nằm trong allowlist **cho filter** và quyền actor.
2. `op` được phép **cho đúng kiểu field**, không phải operator chung.
3. `value` có kiểu/miền phù hợp; không chấp nhận raw expression string.
4. Số predicates, độ sâu cây và độ dài các list có giới hạn.
5. Điều kiện tenant/ACL bắt buộc được áp dụng **bên ngoài** toàn bộ filter tùy chọn.
6. Compilation chuyển sang một **typed AST/query builder** đã kiểm soát, không nối thành source SpEL/SQL từ raw strings.

### 14.1. Ví dụ Python evaluator nhỏ không dùng getattr/eval

~~~python
from collections.abc import Mapping

ALLOWED_STATUSES = {"pending", "paid", "cancelled"}

def filter_matches_public_order(rule: Mapping, order: Mapping) -> bool:
    if not isinstance(rule, Mapping):
        raise ValueError("Rule must be an object")
    if set(rule.keys()) != {"field", "op", "value"}:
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

    raise ValueError("Unsupported field/operator")
~~~

Đoạn code này xử lý một predicate. Nó **không gọi `eval`**, không dùng `getattr(order, userField)`, không cho user chọn nested path và không hỗ trợ method call.

Trong production, `order` phải là DTO **đã scoped theo tenant/ACL** và chỉ chứa fields được phép theo operation. Nếu hỗ trợ `all`/`any`, cần thêm giới hạn cây, logic kết hợp và bảo vệ hiệu năng.

### 14.2. Nếu filter được chuyển xuống database

Thực hiện mapping field ID sang **cột/đường Criteria API do server chọn**, rồi bind **giá trị** như parameters. Không nối raw field name từ JSON vào `ORDER BY` hay `WHERE`. Một DSL an toàn trước EL injection có thể vẫn gây **SQL injection** nếu compiler biến tên field trực tiếp thành SQL string.

## 15. Canonicalization và kiểm tra tên field

Một allowlist đáng tin phải so sánh với **giá trị sẽ thực sự được sử dụng**, không kiểm tra một chuỗi rồi để tầng sau biến đổi.

Các tình huống dễ sai:

- Framework đã URL-decode `field`, nhưng helper lại decode thêm lần nữa.
- Validator so sánh trước khi `trim()`, tầng query builder lại trim sau.
- Validator dùng lowercase còn resolver dùng case-sensitive/case-insensitive khác.
- Unicode normalization biến một tên có ký tự trông giống ASCII thành dạng khác.
- Định danh gồm dấu chấm, dấu ngoặc vuông hoặc ký tự escape được parser sau hiểu theo cách riêng.
- Field ID được nối thêm prefix/suffix sau bước allowlist rồi đưa vào evaluator.

### 15.1. Hướng đơn giản: mã trường API dạng cố định

Nếu public field IDs chỉ là `reference`, `status` và `total_minor`, có thể quy định **ASCII snake_case** với exact matching, không tự chuyển `STATUS` thành `status`. Cách này dễ test, không mang ý nghĩa user text và tránh tranh cãi về Unicode confusables.

~~~python
ALLOWED_FIELDS = frozenset({"reference", "status", "total_minor"})

def validate_public_field(value: object) -> str:
    if type(value) is not str:
        raise ValueError("Expected a field ID")
    if value not in ALLOWED_FIELDS:
        raise ValueError("Unsupported field")
    return value
~~~

Nếu business muốn hỗ trợ alias, dùng **mapping alias rõ ràng** trước khi cho vào canonical ID, không “normalize mọi thứ” một cách không kiểm soát.

### 15.2. Không thay user text bằng tên property nội bộ

Một label hiển thị như `"Tổng tiền"` không nên tự được biến thành tên property bằng cách bỏ dấu, bỏ khoảng trắng hoặc suy luận camelCase. API nên nhận **mã field ổn định**, còn bản dịch label được lưu riêng.

## 16. Multi-tenant và thứ tự kiểm tra quyền

Giới hạn property access không thay cho **quyền trên record**.

Một luồng an toàn:

~~~text
1. Authenticate actor.
2. Resolve tenant/roles từ trusted identity.
3. Load đúng resource theo tenant + object ACL.
4. Xây dựng DTO có các field cần cho operation.
5. Validate field ID và field-level permission.
6. Đọc getter đã allowlist.
7. Serialize giá trị theo output context.
~~~

Không làm theo:

~~~text
1. Load mọi record/entity bằng service role rộng.
2. Cho client chọn property tùy ý để evaluate.
3. Sau đó mới cố lọc output.
~~~

Nếu evaluator đã truy cập một property nhạy cảm, việc che output **không đảm bảo dữ liệu không đã được dùng trong branch, log, error hoặc side effect**.

### 16.1. Quyền field phụ thuộc ngữ cảnh

Không nên lấy `role=FINANCE` từ JSON request và đưa thẳng vào `OrderFieldReader.read`. Role phải do hệ thống xác thực/quyền quản lý. Một field có thể nhạy cảm tùy region, tenant, mục đích xử lý hoặc trạng thái đơn.

Đối với role có quyền rộng, nên gắn permission theo **capability** và kiểm soát ở backend/service, không chỉ ở renderer.

### 16.2. Tránh side channel

Một API trả `"Unsupported field"` cho field không tồn tại nhưng `"Forbidden field"` cho field nhạy cảm có thể làm lộ schema nội bộ. Tùy threat model, có thể trả thông báo public thống nhất, trong khi log nội bộ ghi mã lỗi **đã loại bỏ dữ liệu nhạy cảm**. Trạng thái HTTP và semantics cần phù hợp contract mà không tiết lộ dữ liệu ngoài quyền.

## 17. Tài nguyên và hiệu năng của property access

Một tên property có thể trông vô hại nhưng gây chi phí lớn nếu getter tự thực hiện công việc.

Ví dụ:

- Getter lazy-load toàn bộ danh sách đơn liên quan.
- Getter tính tổng từ số lượng bản ghi rất lớn.
- Getter gọi service ngoài để lấy profile/credit score.
- Getter sinh file lớn hoặc tải attachment.
- Một property lồng nhau tạo N+1 database queries.
- Projection trên collection lớn gây tăng CPU/RAM.

Vì vậy khi lập allowlist, ngoài **quyền đọc**, cần đánh giá **chi phí truy xuất**:

| Thuộc tính | Khả năng tốn tài nguyên | Cách kiểm soát |
| --- | --- | --- |
| Scalar đã có trong DTO | Thường nhỏ | Ưu tiên |
| Nested entity property | Có thể lazy-load | Flatten DTO sau truy vấn có scope |
| Collection property | Có thể quá lớn | Giới hạn số phần tử và paging |
| Computed property | Có thể truy vấn DB/HTTP | Tính trước có timeout/cache phù hợp |
| Property chứa binary/file | Output lớn hoặc nhạy cảm | Endpoint riêng có authorization |
| Method-derived property | Có thể side effect | Không expose qua generic field selector |

Đặc biệt với công cụ cho người dùng chọn nhiều fields để export, cần giới hạn **số cột, số dòng, timeout và tổng kích thước output**. Allowlist tên trường ngăn truy cập ngoài chính sách nhưng **không tự giới hạn độ phức tạp của tác vụ**.

## 18. Kiểm thử toàn diện: positive, negative, quyền và regression

### 18.1. Ma trận test

| Tình huống | Đầu vào / điều kiện | Kỳ vọng |
| --- | --- | --- |
| Field phổ biến | `status`, `reference` | Đọc đúng scalar đã authorize |
| Finance field | `total_minor`, role FINANCE | Đọc đúng theo quyền |
| Field nhạy cảm | `total_minor`, role SUPPORT | Từ chối |
| Nested path | `customer.email` | Từ chối, không truy cập graph |
| Getter-like input | `getClass()` | Từ chối |
| Metadata property | `class` | Từ chối |
| Indexed property | `items[0]` | Từ chối |
| Map-like input | `attributes['secret']` | Từ chối |
| Case khác | `STATUS` | Từ chối nếu contract exact match |
| Không tồn tại | `unknownField` | Từ chối, không fallback |
| Null/array/object | Không phải string | Từ chối ngay ở schema |
| Field ID quá dài | Chuỗi bất thường | Từ chối trước công việc tốn tài nguyên |
| Unicode confusable | Tên nhìn giống ASCII | Không qua exact allowlist nếu khác byte |
| Cross-tenant | Field hợp lệ, order thuộc tenant khác | Không truy cập/không trả dữ liệu |
| Context object nhạy cảm | Rule engine dùng data từ DB | Context chỉ có DTO/scalar cho phép |
| Getter có side effect | Field dẫn đến DB call | Không được tự cho phép nếu chưa đánh giá |
| Export | Trường UI bị ẩn nhưng export được yêu cầu | Áp export-specific allowlist |
| Query builder | Field filter/sort | Mapping server-controlled, value binding |
| Error/log | Input tên field nhạy cảm | Không lộ object graph/secret |
| Version upgrade | Nâng SpEL/OGNL/MVEL/serializer | Kiểm tra lại resolvers/defaults và tests |

### 18.2. Assertions cần đầy đủ

Một test chỉ kiểm tra `getValue("status")` trả đúng “paid” chưa chứng minh an toàn. Tối thiểu cần:

1. Trường không có trong allowlist bị từ chối.
2. Trường có trong allowlist chung nhưng không thuộc quyền actor bị từ chối.
3. Nested/indexed/method-like input không được chấp nhận.
4. Role được lấy từ authenticated context, không phải từ request.
5. Record ngoài tenant không được đọc dù field hợp lệ.
6. Dữ liệu nhạy cảm không xuất hiện trong response hoặc error/log.
7. Getter allowlist không tạo side effect vượt ý định.
8. Khi model thêm field mới, endpoint **không tự công khai field mới**.

### 18.3. Test hồi quy khi đổi model

Một lỗi phổ biến là nâng cấp object model rồi dùng serialization/reflection tự động:

~~~text
Trước:
    OrderDTO {reference, status}

Sau:
    OrderDTO {reference, status, internalRiskScore}

Nếu endpoint tự liệt kê mọi property:
    internalRiskScore có thể bị expose mà không có security review.
~~~

Với mapping explicit, field mới **không được cấp quyền mặc định**. Unit tests nên assert tập field public đúng như hợp đồng (ví dụ tập keys của mapping hoặc snapshot của schema API do code kiểm soát).

## 19. Case study: bảng báo cáo cho người dùng tự chọn cột

Một nền tảng quản lý đơn hàng cho phép nhân viên chọn các cột hiển thị trong bảng và file CSV. Ban đầu, frontend gửi:

~~~json
{
  "columns": ["reference", "status", "customer.email"]
}
~~~

Backend tạo SpEL expression từ từng chuỗi:

~~~java
// ANTI-PATTERN
for (String column : requestedColumns) {
    String source = "#order." + column;
    Object value = parser.parseExpression(source)
                         .getValue(context);
    // render/export value
}
~~~

Hệ quả có thể gồm:

- Client chọn nested property không được phép.
- UI chưa hiển thị một field nhưng API vẫn xuất được vì gửi request thủ công.
- Getter truy cập entity liên quan và gây N+1 queries.
- Context chứa nhiều object với quyền rộng hơn actor.
- Nếu cột được đưa vào expression source, có thêm nguy cơ EL injection ngoài property access.

### 19.1. Thiết kế cải tiến

Contract công khai:

~~~json
{
  "columns": ["reference", "status"],
  "format": "csv",
  "limit": 100
}
~~~

Luồng server:

1. Xác minh actor/tenant và quyền export.
2. Giới hạn số cột được chọn, không cho trùng tùy ý.
3. Với từng column ID, kiểm tra **export allowlist theo role**.
4. Lấy danh sách record đã scoped đúng tenant/ACL và giới hạn số dòng.
5. Chuyển record thành DTO read-only với scalar fields đã được phép.
6. Đọc values bằng mapping getters cố định.
7. Serialize theo loại output; với CSV, kiểm tra **CSV/formula injection** nếu dữ liệu có thể bắt đầu bằng các ký tự công thức trong môi trường spreadsheet.
8. Log operation ID, số dòng/cột, thời gian; tránh log giá trị nhạy cảm.

### 19.2. Vì sao cần kiểm tra cả output CSV?

Một trường `reference` được đọc an toàn qua mapping vẫn có thể là chuỗi không đáng tin. Khi đưa vào CSV rồi mở bằng ứng dụng spreadsheet, chuỗi có cú pháp công thức có thể được diễn giải trong môi trường đó. Đây là một **sink khác**, không được bảo vệ bởi allowlist property. Cần xử lý theo quy tắc dữ liệu CSV/spreadsheet và mục đích xuất.

Tương tự, khi đưa value vào HTML hoặc template, cần output encoding đúng context; khi đưa vào LLM/agent, cần provenance và tool authorization.

## 20. Những ngộ nhận thường gặp

**“Đã dùng SpEL SimpleEvaluationContext thì không cần allowlist.”** Sai. Giới hạn một số tính năng evaluator không tự giới hạn field nào được phép đọc trong object graph.

**“Read-only nên không gây hại.”** Sai. Có thể lộ dữ liệu, kích hoạt getter tốn tài nguyên hoặc đọc record sai tenant.

**“Chỉ cần cấm `class` hoặc `getClass()`.”** Sai. Denylist không bao quát nested paths, indexed properties, map keys, custom resolvers và các field nhạy cảm mới.

**“Tên property có trong Java class nghĩa là user được đọc.”** Sai. Model nội bộ không phải hợp đồng public API.

**“UI dropdown đã giới hạn nên backend có thể nhận bất kỳ field.”** Sai. Client có thể sửa request; kiểm soát phải ở backend.

**“Field được phép hiển thị cũng tự được phép sort/filter/export.”** Sai. Các khả năng có thể làm lộ dữ liệu theo cách khác nhau.

**“Cho phép path `customer.name` vì customer đã trong allowlist.”** Không đủ. Quyền tại một object không tự mở toàn bộ nested graph.

**“Dùng reflection để tự sinh allowlist luôn tiện hơn.”** Dễ tạo overexposure khi model thay đổi. Một allowlist đúng phải là **tập được duyệt rõ ràng**, không phải mọi property public.

**“Đã ràng buộc field name thì không cần kiểm tra tenant.”** Sai. Field access và object authorization là hai chiều độc lập.

**“Chỉ cần encode HTML output để chống EL injection.”** Không. EL injection xảy ra lúc evaluator diễn giải expression, còn HTML encoding chỉ bảo vệ sink trình duyệt.

**“Dữ liệu lấy từ database luôn trusted.”** Không. Dữ liệu đã lưu có thể được người ngoài nhập trước đó; khi dùng làm expression source hoặc key truy cập phải kiểm tra lại theo sink.

## 21. Checklist code review

1. Field ID/selector được gửi từ nguồn nào: HTTP, file, webhook, queue, database hay AI?
2. Có nơi nào nối field selector vào **SpEL/OGNL/MVEL/Jakarta EL expression source** không?
3. Có đường gọi reflection/bean wrapper/JSONPath nhận raw property path không?
4. Public field IDs có thuộc **allowlist explicit**, không tự sinh bằng reflection không?
5. Allowlist có được chia theo read, filter, sort, export và role/permission không?
6. Nested/indexed/map/method access có bị từ chối trừ khi có mapping riêng được duyệt không?
7. Object truyền evaluator có phải **DTO/scalars tối thiểu**, hay toàn bộ entity, request và framework context?
8. `SimpleEvaluationContext`/custom accessor có giới hạn đúng theo phiên bản engine và mọi resolvers không?
9. Các getters được cho phép có side effect, lazy loading, tài nguyên hay data ngoài quyền không?
10. Resource được xác minh tenant/ACL trước khi build context và trước khi evaluate không?
11. Validation/normalization của field ID có nhất quán giữa API, mapping và evaluator không?
12. Có giới hạn số field, size, depth, rows, time và concurrency không?
13. Lỗi unsupported field có làm lộ tên thuộc tính nội bộ hoặc secret không?
14. Có test cả positive, negative, nested path, method-like input, Unicode, multi-tenant và role không?
15. Khi thêm property vào model, có cơ chế không tự public và yêu cầu review quyền không?
16. Kết quả field khi đưa sang HTML, SQL, CSV, shell hoặc AI tool có được bảo vệ theo sink mới không?

## 22. Bài tập vận dụng

### Bài 1 — Chỉ ra ranh giới bị phá vỡ

~~~java
String field = request.getParameter("field");
String source = "#order." + field;
Object result = parser.parseExpression(source).getValue(context);
~~~

**Yêu cầu:** giải thích vì sao field selector trở thành source cú pháp EL. Viết lại thiết kế dùng map public field IDs sang getters cố định.

### Bài 2 — Read-only không đồng nghĩa được xem

Một object `User` chứa `displayName`, `email`, `recoveryToken` và `roles`. Một dashboard chỉ cần `displayName`.

**Yêu cầu:** đề xuất DTO và allowlist phù hợp; giải thích vì sao không đủ để chỉ bật chế độ property read-only trong evaluator.

### Bài 3 — Quyền theo thao tác

`total_minor` được finance xem, support không xem; cả hai được phép thấy `status`. Một API export CSV dùng chung field mapping với UI.

**Yêu cầu:** đề xuất bảng permission theo **read/export/filter**, test của role SUPPORT/FINANCE và cách từ chối field chưa được công bố.

### Bài 4 — Nested path và object graph

Client gửi `customer.address.city`. Product chỉ muốn hỗ trợ tìm theo **thành phố nhận hàng**.

**Yêu cầu:** chuyển sang public ID `shipping_city`, backend tạo DTO scalar đã authorize, và không cho client truy cập arbitrary nested property.

### Bài 5 — Từ EL sang DSL

User cần lọc đơn theo `status = paid` và `total_minor >= 100000`.

**Yêu cầu:** thiết kế JSON DSL field/operator/value có allowlist, type validation, giới hạn AST và predicate tenant/ACL bắt buộc. Nêu vì sao compiler DSL không được nối raw field name vào SQL.

## 23. Tổng kết

**Allowlist property access** là biện pháp phòng ngừa cốt lõi khi một hệ thống có Expression Language, dynamic field selectors hoặc reflection-based object access. Nó đảm bảo **chỉ những public field IDs được server định nghĩa và cấp quyền** mới có thể dẫn tới một phép đọc dữ liệu. Không nên trao cho client khả năng chọn arbitrary property path, nested object, method hoặc expression source.

Thiết kế mạnh nhất thường là **không cần EL cho việc đọc field**: dùng mapping literal từ field ID sang getter/DTO scalar, kiểm soát quyền theo **operation + role + tenant**, và từ chối theo mặc định. Nếu phải dùng SpEL/OGNL/MVEL hay một evaluator khác, hãy giữ expression source tin cậy, context tối thiểu, giới hạn accessors/methods/resolvers và kiểm thử đầy đủ. **SimpleEvaluationContext, read-only access, encoding HTML và denylist property names không thay thế allowlist cùng authorization.**

Đúng với nguyên tắc xuyên suốt module phòng chống injection, dữ liệu phải được giữ là dữ liệu ở mọi ranh giới: khi được chuyển sang SQL, LDAP, XPath, template, shell, CSV hay công cụ AI, cần tiếp tục áp dụng **safe APIs, binding/encoding và kiểm soát quyền theo ngữ cảnh của sink mới**.
