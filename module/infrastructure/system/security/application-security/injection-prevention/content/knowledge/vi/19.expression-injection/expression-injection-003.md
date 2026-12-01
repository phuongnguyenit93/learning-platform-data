# OGNL injection

## Mục tiêu học tập

Sau khi hoàn thành bài học, bạn có thể:

- Giải thích **OGNL (Object-Graph Navigation Language)** và lý do nó không phải cơ chế đọc thuộc tính thuần dữ liệu.
- Nhận diện lỗ hổng **OGNL injection** khi dữ liệu không tin cậy bị đánh giá như **expression source** trong Java hoặc Apache Struts 2.
- Phân biệt **root object**, **evaluation context**, **expression**, **value**, **member access** và quyền của tiến trình thực thi.
- Nhận biết những đường thực thi biểu thức trực tiếp, qua Struts 2 ValueStack/tag, thông điệp, file cấu hình, dữ liệu đã lưu và đánh giá nhiều lần.
- Đánh giá tác động phù hợp: đọc field ngoài quyền, gọi phương thức ngoài ý định, thay đổi trạng thái hoặc tiêu tốn tài nguyên, thay vì mặc định mọi expression đều dẫn đến thực thi lệnh hệ điều hành.
- Thay thế expression do client chọn bằng **DTO hẹp, allowlist field/operator, handler cố định hoặc DSL/AST có giới hạn**.
- Xây bộ kiểm thử chứng minh input giống OGNL vẫn được giữ như **giá trị**, không thể thay đổi cú pháp được thực thi và không truy cập object hoặc tenant ngoài quyền.

Bài thuộc chương **Expression injection** của module **SECURITY_APPLICATION_SECURITY_INJECTION_PREVENTION**. Module khảo sát khi input không tin cậy bị diễn giải thành lệnh, truy vấn hoặc cú pháp thực thi: SQL/NoSQL, OS command, LDAP, XPath, template, XSS và prompt injection. Trong bài này, **OGNL parser/evaluator** là sink cần quan tâm; cách phòng vệ phải phù hợp ngữ pháp OGNL, không thể lấy nguyên HTML escaping hay SQL parameterization để áp dụng.

## 1. OGNL là gì?

**Object-Graph Navigation Language (OGNL)** là ngôn ngữ biểu thức được dùng trong những chương trình Java để tham chiếu dữ liệu trong đồ thị đối tượng và tính giá trị. Một expression có thể đọc thuộc tính, duyệt nhiều tầng đối tượng, dùng toán tử, và trong những ngữ cảnh được cho phép có thể tương tác với phương thức hoặc thành phần động khác.

Ví dụ một đối tượng đọc-only:

~~~text
CustomerView:
  displayName = "An"
  level       = "GOLD"
  orderCount  = 12

Expression: displayName
Result:     "An"

Expression: orderCount
Result:     12
~~~

Ứng dụng chỉ cần cho người dùng chọn một trong ba trường trên **không cần** cung cấp toàn bộ ngôn ngữ OGNL. Nếu lấy raw text client gửi rồi dùng nó như expression, ứng dụng đã trao cho client quyền quyết định **đường đi và khả năng được đánh giá**, thay vì chỉ chọn một tên field nghiệp vụ.

Trong **Apache Struts 2**, OGNL có vai trò trong hệ thống biểu thức và ValueStack. Cách đánh giá cụ thể phụ thuộc phiên bản, thành phần/tag và cấu hình framework. Vì thế khi review phải xem đúng **điểm nào nhận expression**, không suy luận rằng mọi chuỗi có dấu ngoặc đều tự thực thi.

## 2. Expression và data là hai vai trò khác nhau

Một expression là **cấu trúc để evaluator diễn giải**. Một value là **dữ liệu mà nghiệp vụ muốn xử lý hoặc hiển thị**.

~~~text
Dữ liệu người dùng:
  "%{1 + 2}"

Nếu chỉ là displayName:
  hiển thị nguyên văn "%{1 + 2}"

Nếu bị chuyển thành expression source ở một ngữ cảnh hỗ trợ cú pháp đó:
  có thể được phân tích và tính toán thay vì được hiển thị như text
~~~

Chuỗi `%{...}` thường gắn với một số ngữ cảnh expression của Struts. Tuy nhiên, bản thân một string trong database, HTML hay JSON **không tự động được OGNL đánh giá**. Chỉ khi một API/framework thực sự **đưa nó qua parser/evaluator** mới có ranh giới injection.

Có thể tóm tắt:

| Thành phần | Ví dụ | Vai trò mong đợi |
| --- | --- | --- |
| Field key | `displayName` | Lựa chọn API hẹp |
| Field value | `An` hoặc `%{1 + 2}` | Dữ liệu người dùng |
| OGNL source | `displayName`, `orderCount > 10` | Biểu thức do code tin cậy quyết định |
| Evaluation context | Root và các object được engine truy cập | Quyết định năng lực/ảnh hưởng |
| Rendered output | HTML, text, JSON | Cần output policy riêng |

**Quy tắc:** Nếu API chỉ có hợp đồng chọn trường, đừng để người gọi gửi **một expression string**.

## 3. OGNL có những khả năng nào cần review?

Dưới đây là ví dụ để **nhận diện ngữ pháp**. Engine và các policy khác nhau có thể từ chối một số dạng:

| Nhóm | Dạng minh họa | Ý nghĩa |
| --- | --- | --- |
| Property | `displayName` | Đọc một thuộc tính |
| Property path | `profile.city` | Duyệt object graph |
| Index | `orders[0]` | Lấy phần tử |
| Arithmetic | `1 + 2` | Tính toán |
| Condition | `orderCount > 10` | Biểu thức boolean |
| Context variable | `#someVariable` | Tham chiếu biến context |
| Method call | `someMethod()` | Gọi phương thức khi được phép |
| Static member syntax | `@java.lang.Math@max(1, 2)` | Cú pháp static member theo OGNL |
| Collection expression | Dạng toán tử trên tập hợp | Có thể duyệt/biến đổi nhiều phần tử |

Không phải mọi cấu hình OGNL đều cho phép tất cả những biểu thức này. Nhưng **danh sách đó cho thấy sự khác biệt lớn giữa một field key và một ngôn ngữ biểu thức**.

Ngay cả khi static method bị chặn, property traversal vẫn có thể dẫn tới **lộ dữ liệu ngoài quyền**. Getter hoặc method được gọi có thể gây I/O hoặc side effect. Vì vậy đánh giá bảo mật không chỉ hỏi có thể chạy lệnh hệ điều hành hay không.

## 4. Mô hình rủi ro: source → transform → sink → privilege

~~~mermaid
flowchart TD
    U["HTTP / DB / file / queue / AI"] --> D["Dữ liệu không tin cậy"]
    D --> T["Format, lưu, decode hoặc ghép chuỗi"]
    T --> Q{"Được dùng dưới dạng nào?"}
    Q -->|"Value/DTO"| S["Code nghiệp vụ có cấu trúc"]
    Q -->|"OGNL expression source"| E["OGNL parser/evaluator"]
    A["Expression do developer quản lý"] --> E
    E --> C["Root object + evaluation context"]
    C --> P["Property/method được member policy cho phép"]
    R["Quyền Java process và đối tượng context"] --> P
~~~

Bốn câu hỏi quan trọng:

1. **Source:** Ai có thể thay đổi giá trị trước khi evaluator nhận nó? Client, admin, file, database, webhook hay model AI?
2. **Transform:** Có nối chuỗi, format thông điệp, chuẩn hóa, lưu/rút từ cache, parse hai lượt không?
3. **Sink:** API cụ thể nào gọi OGNL, hay tag/helper nào thực sự đánh giá biểu thức?
4. **Authority:** Root/context chứa những object, method, dữ liệu, credential và quyền hệ thống gì?

Lỗ hổng xuất hiện khi **nguồn được phép gửi dữ liệu** lại có thể kiểm soát **source của expression** tại sink. Một giá trị từ database vẫn có thể không đáng tin vì người dùng đã ghi nó ở lượt trước.

## 5. Java: ví dụ gọi OGNL với input không tin cậy

Đoạn minh họa **cố ý không an toàn**:

~~~java
import ognl.Ognl;

public final class UnsafeReader {
    public Object read(Object root, String userExpression)
            throws Exception {
        // Không truyền raw expression do client chọn cho evaluator.
        return Ognl.getValue(userExpression, root);
    }
}
~~~

API cụ thể và overloads của OGNL có thể khác theo phiên bản dependency; điều quan trọng ở ví dụ là **biến userExpression trở thành OGNL source**.

Nếu sản phẩm muốn đọc `displayName`, API trên đang cho client khả năng chọn **một biểu thức tổng quát**. Một expression có thể thử đi qua thuộc tính khác của root, tính toán hoặc sử dụng tính năng động nếu ngữ cảnh cho phép.

Đây không phải lỗi do tên biến, dấu nháy hay việc response JSON chứa kí tự đặc biệt. Sai lầm thiết kế là **đặt nguồn không tin cậy vào đúng vị trí parser mong đợi source code**.

## 6. Đừng chỉ kiểm tra một biểu thức có chạy được không

Một chuỗi thử là `1 + 2` có thể hữu ích để xác định liệu engine có đang **đánh giá giá trị như expression** hay không, trong một môi trường kiểm thử được cấp phép.

Tuy nhiên:

- Một biểu thức tính toán thành công không tự chứng minh có arbitrary code execution.
- Một biểu thức bị lỗi không chứng minh mọi expression nguy hiểm đã bị chặn.
- Cấu hình member access, phiên bản Struts/OGNL và object graph ảnh hưởng kết quả.
- Ngay cả khi những cú pháp động bị giới hạn, vẫn có thể có truy cập field ngoài quyền.
- Test đúng phải chứng minh **business API không cho input điều khiển expression source**.

Dùng probe **vô hại** và test bất biến của luồng dữ liệu; không cần cố thực thi những thao tác ảnh hưởng filesystem hoặc quyền quản trị để xác minh ranh giới cơ bản.

## 7. Struts 2: ValueStack và vị trí đánh giá biểu thức

Trong Struts 2, OGNL được dùng trong một số cơ chế truy xuất giá trị, bao gồm **ValueStack** và các tag/helper có semantics biểu thức.

~~~text
HTTP request
   ↓
Action + model
   ↓
ValueStack / OGNL context
   ↓
Tag, formatter hoặc helper
   ↓
Expression được evaluate
   ↓
Kết quả render hoặc xử lý nghiệp vụ
~~~

Phải kiểm tra:

- Expression lấy từ literal developer, từ tên biến cố định, hay **raw input**?
- Thuộc tính tag đang được diễn giải như **expression** hay literal text?
- Một giá trị đã được render có bị đưa vào evaluator **lần thứ hai** không?
- Framework có hạn chế context/member/static access và các hạn chế đó áp dụng trên đường code thực tế không?
- Root/context có chứa service hoặc dữ liệu nhạy cảm không?

**Không kết luận rằng bất kỳ nội dung `%{...}` nào trong Struts đều bị thực thi.** Ý nghĩa cụ thể phụ thuộc tag/attribute, cấu hình và sink cuối.

## 8. Tag attribute expression khác data hiển thị

Trong những ngữ cảnh thích hợp của Struts tags, một developer có thể cố định expression để lấy field:

~~~jsp
<%-- Minh họa: expression do developer định nghĩa trong tag. --%>
<s:property value="%{customer.displayName}" />
~~~

Giả sử `customer.displayName` có giá trị là chuỗi `%{1 + 2}`, mục tiêu nghiệp vụ thông thường là **hiển thị chuỗi đó như dữ liệu**, không parse lại thành expression.

Một luồng sai là:

~~~text
Client gửi field hoặc message
   ↓
Backend dùng raw string ấy làm expression tại tag/helper
   ↓
ValueStack đánh giá biểu thức do client điều khiển
~~~

Điều cần bảo vệ là **source provenance**: expression do developer kiểm soát; giá trị do client/DB chỉ được truyền như value. Nếu muốn người dùng chọn trường, dùng **field allowlist** trước khi truy cập dữ liệu.

## 9. Evaluation context quyết định phạm vi tác động

OGNL evaluator không hoạt động trong khoảng trống. Nó thường sử dụng **root object** và context có biến/đối tượng được cung cấp.

Một số object không nên tùy tiện đưa vào context cho expression không tin cậy:

- Entity có trường như password hash, internal score hoặc record của tenant khác.
- ORM session/repository hoặc service container.
- Request/session object chứa token hoặc credential.
- Filesystem/network clients và helpers có side effects.
- Object có getter thực hiện lazy-loading hoặc truy vấn tốn tài nguyên.
- Runtime/service object có quyền quản trị.

Ngay cả một property path trông có vẻ “chỉ đọc” cũng có thể đi đến trường không được cấp quyền hoặc kích hoạt getter có hành vi phức tạp.

**Ưu tiên:** Dùng DTO dữ liệu thuần, field tối thiểu, không truyền service/object giàu quyền. Nhưng DTO hẹp là **giảm tác động**, không phải lý do cho phép client viết raw OGNL source.

## 10. Giải pháp cho API chọn trường: Java switch và DTO

Với nhu cầu lấy một trong các trường `displayName`, `level`, `orderCount`, có thể loại bỏ OGNL:

~~~java
// Java 17: DTO chỉ có dữ liệu cần công khai.
public record CustomerView(
    String displayName,
    String level,
    long orderCount
) {}

public final class CustomerFieldReader {
    public static Object read(CustomerView customer, String field) {
        if (customer == null || field == null) {
            throw new IllegalArgumentException("Missing input");
        }

        return switch (field) {
            case "displayName" -> customer.displayName();
            case "level" -> customer.level();
            case "orderCount" -> customer.orderCount();
            default -> throw new IllegalArgumentException(
                "Unsupported field"
            );
        };
    }
}
~~~

Đặc tính:

1. Client chỉ chọn **key nghiệp vụ** trong danh sách cố định.
2. Không có bước parse text thành OGNL source.
3. Không có property path hoặc method name tự do.
4. DTO không chứa service/repository hoặc những thuộc tính nội bộ không cần xuất.
5. Mọi field ngoài danh sách đều bị từ chối.

**Chú ý:** Trước khi tạo DTO, ứng dụng vẫn phải xác minh người gọi có quyền xem **customer/tenant**. Việc ngăn expression injection không tự cấp quyền dữ liệu.

## 11. Kiểm tra quyền trước khi trả một field

Một luồng nghiệp vụ hẹp:

~~~json
{
  "customerId": "c_103",
  "field": "level"
}
~~~

Service minh họa:

~~~java
public Object readCustomerField(
        Principal principal, String customerId, String field) {

    Customer customer = customerRepository.findByPublicId(customerId)
        .orElseThrow(NotFoundException::new);

    authorization.requireCanRead(principal, customer);

    CustomerView view = new CustomerView(
        customer.getDisplayName(),
        customer.getLevel(),
        customer.getOrderCount()
    );

    return CustomerFieldReader.read(view, field);
}
~~~

Những lớp cần phân biệt:

- **Input validation:** `customerId` có format, `field` thuộc allowlist.
- **Authentication:** `principal` đã được xác minh.
- **Authorization:** principal có quyền xem object và field.
- **Expression safety:** Không có raw expression từ input.
- **Output safety:** Giá trị cuối được encode/serialize đúng context.

Đoạn mã chỉ minh họa cấu trúc; repository, exception và authorization service phải triển khai phù hợp hệ thống.

## 12. Field allowlist khác operator allowlist

Một API lọc động có thể nhận:

~~~json
{
  "field": "orderCount",
  "operator": "gte",
  "value": 10
}
~~~

Không cần yêu cầu client gửi:

~~~json
{
  "expression": "orderCount >= 10"
}
~~~

Server có thể định nghĩa:

| Field | Operator | Kiểu value | Quy tắc |
| --- | --- | --- | --- |
| `orderCount` | `eq/gte/lte` | Số nguyên | Không âm, giới hạn max |
| `level` | `eq` | Enum | BRONZE/SILVER/GOLD |
| `displayName` | `eq/startsWith` | String | Giới hạn độ dài và Unicode |
| `internalRiskScore` | Không hỗ trợ | Không áp dụng | Field nội bộ |
| `tenantId` | Không chọn tự do | Lấy từ auth context | Scope bắt buộc |

**Cặp field + operator** mới là đơn vị chính sách. Chỉ allowlist tên field mà cho phép operator tùy ý vẫn trao cho người dùng quyền điều khiển ngôn ngữ lọc ngoài dự kiến.

## 13. Java: một bộ lọc đơn giản không dùng OGNL

~~~java
import java.util.Set;

public final class CustomerFilters {
    private static final Set<String> LEVELS =
        Set.of("BRONZE", "SILVER", "GOLD");

    public static boolean matches(
            CustomerView customer,
            String field, String operator, Object value) {

        if ("orderCount".equals(field)
                && "gte".equals(operator)
                && value instanceof Long threshold
                && threshold >= 0 && threshold <= 1_000_000L) {
            return customer.orderCount() >= threshold;
        }

        if ("level".equals(field)
                && "eq".equals(operator)
                && value instanceof String level
                && LEVELS.contains(level)) {
            return customer.level().equals(level);
        }

        throw new IllegalArgumentException("Unsupported filter");
    }
}
~~~

Đây là ví dụ in-memory để dạy thiết kế, không phải query engine production. Với dữ liệu lớn, chuyển điều kiện qua **structured database API và parameter binding**, không nối ngược thành OGNL hay SQL source tự do.

Điểm cần nhớ: field, operator và logic áp dụng do server quyết định; client chỉ cung cấp một **giá trị đúng kiểu và trong giới hạn**.

## 14. Nếu phải có rule động: dùng DSL/AST giới hạn

Một tính năng cấu hình có thể cần kết hợp nhiều điều kiện:

~~~json
{
  "type": "all",
  "conditions": [
    {
      "type": "compare",
      "field": "level",
      "operator": "eq",
      "value": "GOLD"
    },
    {
      "type": "compare",
      "field": "orderCount",
      "operator": "gte",
      "value": 10
    }
  ]
}
~~~

**AST/DSL là dữ liệu có cấu trúc**, không phải OGNL source. Để an toàn phải giới hạn:

- Node types: `all`, `compare` và các node thực sự cần.
- Fields/operators: allowlist theo cặp.
- Data types: enum, string, số nguyên, thời gian có kiểu rõ.
- Độ sâu, số node, số condition, chi phí xử lý.
- Không hỗ trợ generic method call, Java class name, reflection, context variable hoặc property traversal tùy ý.
- Không có fallback: “DSL không hiểu thì gọi OGNL evaluator”.
- Kiểm tra quyền và tenant scope tại thời điểm sử dụng rule.

Bộ interpreter chỉ được thực hiện **những thao tác đã triển khai trong code**. Nếu khách hàng cần full OGNL syntax, đó là tính năng cho phép viết code/expression với threat model riêng, không phải một bộ lọc form thông thường.

## 15. Python/JavaScript JSON không tự tạo OGNL expression

Dữ liệu đến từ JSON hoặc một API typed không tự động an toàn nếu backend cuối cùng lại chuyển giá trị thành source:

~~~text
JSON parse thành công
    ↓
{"field": "profile.city"}
    ↓
Server nối field vào OGNL expression
    ↓
OGNL evaluator xử lý property path
~~~

JSON parsing chỉ đảm bảo cú pháp JSON, **không xác minh quyền chọn expression**.

Đúng hơn:

~~~text
JSON parse
    ↓
Validate schema: field chỉ thuộc enum công khai
    ↓
Authorization theo principal và record
    ↓
Dispatch/DTO getter cố định
    ↓
Serialize kết quả theo output context
~~~

Không đánh đồng parser của dữ liệu (JSON) với parser của ngôn ngữ biểu thức (OGNL).

## 16. Blacklist token và regex không phải giải pháp

Ví dụ bản vá thiếu căn cứ:

~~~java
// CỐ Ý SAI: vẫn cho client quyết định expression source.
if (!input.contains("@") && !input.contains("#")) {
    return evaluateOgnl(input);
}
~~~

Tại sao không đủ?

1. OGNL có nhiều syntax; cấm hai ký tự không giới hạn mọi đường property/method.
2. Nested property path có thể truy cập field ngoài quyền mà không cần token đó.
3. Decode/normalization hoặc tầng render tiếp theo có thể làm đổi giá trị.
4. Một input được chấp nhận vẫn có thể gây resource exhaustion.
5. Blacklist có thể làm hỏng dữ liệu người dùng bình thường.
6. Việc thêm tính năng mới thường khiến blacklist bị nới dần mà không có thiết kế quyền.

Không có một regex duy nhất vừa mô tả đầy đủ một ngôn ngữ biểu thức, vừa chứng minh mọi hành vi runtime đều an toàn. **Thay đổi hợp đồng** để user không được chọn raw OGNL source.

## 17. Escaping không thay thiết kế data/expression

Một số loại injection có API bind value hoặc quy tắc escape đúng ngữ pháp, chẳng hạn SQL parameterization hay LDAP filter assertion escaping. Nhưng OGNL là ngôn ngữ biểu thức giàu tính năng; không thể cho rằng một hàm `escapeHtml` hoặc `sanitizeSql` sẽ biến raw OGNL source thành một field key vô hại.

Hướng tốt nhất:

- Chỉ đưa **literal expression do developer viết** vào OGNL parser nếu framework cần.
- Đưa user input thành **data value**, không phải expression string.
- Nếu client chọn trường, dùng enum/allowlist và code Java cố định.
- Nếu cần công thức, dùng DSL/AST nhỏ, kiểm soát grammar và evaluator.
- Nếu thật sự phải encode một literal trong expression, cần API chuyên biệt đúng phiên bản/ngữ cảnh, nhưng **không** xem nó là giải pháp chung cho biểu thức tùy ý.

HTML output encoding vẫn cần nếu kết quả hiển thị trên web; đó là một lớp riêng với việc bảo vệ OGNL parser.

## 18. Evaluation context và nguy cơ lộ object

Giả sử một Java entity chứa:

~~~text
CustomerEntity
  displayName
  level
  orderCount
  internalRiskScore
  passwordHash
  relatedAccounts
  adminServiceReference
~~~

Nếu biểu thức do client quyết định được đánh giá trên entity đầy đủ, rủi ro có thể là **đọc field không được công khai** hoặc chạm một object reference nằm ngoài nhiệm vụ.

Ngay cả khi engine không thể chạy lệnh OS, một lỗi data exposure vẫn nghiêm trọng.

Biện pháp:

- Đưa vào context **DTO đã được lọc field**.
- Không expose full ORM entity hoặc service container khi không cần.
- Kiểm tra field-level authorization tách biệt object-level authorization.
- Đánh giá các getter có thể lazy load hoặc làm tác vụ phát sinh.
- Không cho client tùy ý đi theo property path.

## 19. Method invocation, side effect và quyền tiến trình

Tùy cấu hình, expression engine có thể cho phép gọi phương thức. Nếu root/context chứa các object như:

~~~text
reportService
accountService
notificationService
databaseSession
filesystemHelper
~~~

thì việc cho client điều khiển expression có thể tạo tác động ngoài mong muốn nếu method access cho phép.

Những tác động cần đánh giá:

- Đổi trạng thái nghiệp vụ.
- Thực hiện thao tác ghi hoặc gọi service khác.
- Đọc dữ liệu ngoài quyền.
- Gây side effect từ getter/property access.
- Dùng quá nhiều tài nguyên khi gọi method nặng.

Đừng tự suy rằng mọi expression engine đều có khả năng arbitrary command execution; **mức độ tác động phụ thuộc member-access policy, context, dependency version và quyền runtime**. Mục tiêu kiến trúc vẫn là **không đặt client input vào source expression**.

## 20. Cơ chế hardening Struts/OGNL không phải giải pháp duy nhất

Apache Struts 2 và các thư viện OGNL có những cơ chế hạn chế khả năng truy cập class, method, member và context theo từng phiên bản. Tuy nhiên, các cơ chế này thay đổi cùng security updates, cấu hình và plugin.

Khi review môi trường thực:

1. Xác định phiên bản Struts, OGNL, JDK và plugin.
2. Kiểm tra security guidance tương ứng với phiên bản đó.
3. Kiểm tra các tùy chọn nới member/static/class access có đang được bật không.
4. Kiểm tra custom evaluator, interceptor, tag và helper có đi qua security boundary dự kiến không.
5. Test **trực tiếp source→sink** và dữ liệu quyền, không chỉ kiểm tra một payload cũ đã bị chặn.
6. Giữ dependency được cập nhật theo quy trình kiểm soát thay đổi.

**Một config flag không thay cho validation và data modeling.** Dù dynamic method bị chặn, việc đọc property ngoài quyền hoặc dùng quá nhiều CPU vẫn có thể là vấn đề.

## 21. Sandbox và context tối thiểu

Một context hẹp, hạn chế member access và policy kiểm soát engine có thể là **defense in depth**. Nhưng không nên coi một OGNL context tự tạo là sandbox bảo mật hoàn chỉnh cho arbitrary expression của attacker.

Cần đặt câu hỏi:

- Context có object nhạy cảm hoặc method có side effect không?
- Property traversal có cho phép đến object lồng nhau không?
- Engine có hỗ trợ toán tử hay biểu thức gây chi phí lớn không?
- Getter có truy cập DB/network hoặc lazy-loading không?
- Custom helper có quyền cao hơn root object không?
- Có nơi khác đánh giá lại cùng expression với context rộng hơn không?
- Đã kiểm chứng security controls ở dependency version thật chưa?

Nếu sản phẩm bắt buộc thực thi những ngôn ngữ có khả năng mạnh do người dùng định nghĩa, cân nhắc kiến trúc **cách ly tiến trình, quyền OS tối thiểu, giới hạn tài nguyên và network/filesystem policy**. Nếu nghiệp vụ chỉ cần chọn field hoặc lọc record, **đừng sử dụng full OGNL rồi cố sandbox**.

## 22. Đánh giá lại biểu thức: second evaluation

Một chuỗi có thể được xử lý như data ở bước đầu, nhưng trở thành OGNL source trong bước sau:

~~~text
HTTP message chứa "%{1 + 2}"
    ↓
Ứng dụng lưu message an toàn như text
    ↓
Email/notification worker tải message
    ↓
Helper thứ hai nhận chuỗi như OGNL source
    ↓
Expression bị đánh giá trong context của worker
~~~

Đó là rủi ro **second-order OGNL injection**.

Những đường cần tìm:

- Formatted message được đưa tới evaluator lần nữa.
- Helper i18n/formatter có cơ chế phân giải biểu thức.
- Dữ liệu DB/queue được dùng làm tên property/path cho ValueStack.
- Rule text do admin nhập được worker thực thi dưới quyền service.
- AI đề xuất expression nhưng backend đưa nguyên văn vào evaluator.

Biện pháp: ở mỗi sink mới, **lưu và dùng business data/schema**, không tự nâng dữ liệu thành expression source. Kiểm tra quyền tại **thời điểm thực thi**, không chỉ lúc tạo dữ liệu.

## 23. Thông điệp i18n và helper có thể tạo ranh giới bất ngờ

Trong hệ giao diện, thông điệp có placeholders như:

~~~text
"Xin chào {name}, đơn {orderCode} đã được xử lý."
~~~

Nhiều formatter chỉ thay token bằng value. Nhưng một số helper/framework có khả năng xử lý OGNL hoặc các biểu thức động ở một bước khác.

Khi gặp các API/đường liên quan `ValueStack.findValue`, `TextParseUtil.translateVariables` hay helper cụ thể của Struts, cần xác minh **theo phiên bản**:

- Nguồn message/format text là gì?
- Helper chỉ thay dữ liệu hay thực sự đánh giá OGNL?
- Cú pháp expression được nhận ở chỗ nào?
- Context và quyền của lượt đánh giá là gì?
- Có lần parse thứ hai từ output đã render không?

Không khẳng định mọi i18n message là lỗ hổng. Vấn đề chỉ xảy ra khi một giá trị không tin cậy được dùng làm **expression syntax** tại một evaluator thực.

## 24. AI-generated rules và prompt injection

Một AI assistant có thể được yêu cầu giúp xây điều kiện lọc:

~~~json
{
  "field": "orderCount",
  "operator": "gte",
  "value": 10
}
~~~

Đây là dữ liệu có thể validate. Nếu backend thay thế bằng “model hãy viết OGNL expression rồi chúng tôi sẽ evaluate”, model output được nâng thành source code.

Hướng phòng vệ:

1. Chỉ nhận JSON/AST có schema rõ.
2. Backend có field/operator allowlist theo người dùng và tài nguyên.
3. Model không được tự thêm class name, method name, context variable hay dynamic source.
4. Hành vi ghi hoặc thao tác ngoài hệ thống cần policy riêng.
5. Không coi model output hoặc tài liệu do model đọc là chỉ thị có quyền.
6. Test khi model gửi dữ liệu ngoài schema: backend phải **fail closed**.

Prompt injection và OGNL injection là hai loại lỗi khác nhau nhưng có thể **nối tiếp nhau** nếu công cụ backend nhận untrusted expression source.

## 25. OGNL injection khác XSS và authorization failure

| Vấn đề | Ranh giới | Biện pháp |
| --- | --- | --- |
| **OGNL injection** | Dữ liệu trở thành OGNL expression source | Không evaluate raw source; DTO/allowlist/DSL |
| **XSS** | Dữ liệu được browser diễn giải thành HTML/script | Output encoding/sanitization đúng context |
| **Authorization failure** | Principal đọc/sửa object hoặc field ngoài quyền | Kiểm tra principal + tenant + resource + action |
| **Resource abuse** | Expression hoặc truy vấn tốn tài nguyên | Giới hạn depth/complexity, timeout/quota |
| **OS command injection** | Chuỗi được shell hiểu thành lệnh | Không qua shell; executable/argv allowlist |
| **SSTI** | Data thành template source | Trusted template source và data context |

Ví dụ một OGNL expression developer cố định có thể đọc đúng `displayName`, nhưng render raw HTML không an toàn vẫn có nguy cơ **XSS**. Ngược lại, HTML được escape đúng không ngăn một OGNL evaluator chạy expression từ client ở server.

## 26. Kiểm thử OGNL injection: xác minh bất biến

Bộ test nên chứng minh:

- Client không được chọn raw OGNL source.
- Field/operator được giới hạn theo allowlist.
- Những chuỗi giống expression không được evaluate khi là data.
- Root/context không expose object giàu quyền ngoài ý định.
- API không cho xem field/tenant trái quyền.
- Không có helper/tag hoặc worker đánh giá lại data ở lượt sau.
- Không có fallback sang OGNL khi validator thất bại.
- Lỗi không rò object graph, stack trace, credential.
- Expression/DSL có giới hạn input size, depth, node count và execution budget.

### Ma trận test

| Test | Input/điều kiện | Kỳ vọng |
| --- | --- | --- |
| Field hợp lệ | `displayName` | Trả field đã được phép |
| Field lạ | `unknownField` | Từ chối |
| Nested path | `profile.internalValue` | Không tự duyệt ngoài hợp đồng |
| Biểu thức số học | `1 + 2` | Không evaluate khi input chỉ là field |
| Chuỗi Struts-like | `%{1 + 2}` | Dữ liệu nguyên văn hoặc từ chối theo schema |
| Context-like | `#someVariable` | Không được dùng làm expression source |
| Static-like | `@java.lang.Math@max(1,2)` | Không evaluate từ client |
| Dữ liệu có dấu | Tên người chứa ký tự đặc biệt | Hiển thị theo output context, không parse thành OGNL |
| Không đúng kiểu | Object/array thay string | Từ chối |
| Input dài | Vượt giới hạn | Từ chối trước xử lý |
| Cross-tenant | User A đọc record B | Không trả dữ liệu |
| Stored rule | Field từ DB/queue | Revalidate tại sink |
| AI-suggested expression | Source ngoài schema | Từ chối |
| Dependency update | Struts/OGNL mới | Test lại đường parser thực tế |

Lưu ý: chuỗi static-like ở bảng là **mẫu nhận diện cú pháp vô hại**. Không cần thực thi mã có tác dụng phụ để xác minh ranh giới.

## 27. Unit test Java cho DTO reader

Có thể dùng JUnit 5 để kiểm tra reader không gọi OGNL:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;

class CustomerFieldReaderTest {
    @Test
    void acceptsKnownFields() {
        var customer = new CustomerView("An", "GOLD", 12);

        assertEquals("An",
            CustomerFieldReader.read(customer, "displayName"));
        assertEquals("GOLD",
            CustomerFieldReader.read(customer, "level"));
        assertEquals(12L,
            CustomerFieldReader.read(customer, "orderCount"));
    }

    @Test
    void rejectsExpressionLikeFieldNames() {
        var customer = new CustomerView("An", "GOLD", 12);

        for (var field : new String[] {
                "1 + 2",
                "%{1 + 2}",
                "#someVariable",
                "@java.lang.Math@max(1,2)",
                "profile.internalValue"
        }) {
            assertThrows(IllegalArgumentException.class,
                () -> CustomerFieldReader.read(customer, field));
        }
    }

    @Test
    void preservesExpressionLikeTextAsData() {
        var customer = new CustomerView("%{1 + 2}", "GOLD", 12);

        assertEquals("%{1 + 2}",
            CustomerFieldReader.read(customer, "displayName"));
    }
}
~~~

Test thứ ba quan trọng: **data giống expression vẫn là data**. Khi dữ liệu đi qua UI Struts/HTML thực, cần thêm integration test để bảo đảm không có **lượt parse OGNL thứ hai**.

## 28. Integration test trên Struts và luồng dữ liệu thật

Trong một môi trường test được cấp phép với các phiên bản dependency thật:

1. Gửi display name chứa OGNL-like syntax qua HTTP parser thật.
2. Kiểm tra Struts action, tag/helper và source expression thực sự được dùng.
3. Quan sát output: data giữ vai trò text và được encode đúng cho HTML/JSON.
4. Kiểm tra các stored values, i18n messages, queue/worker và email renderer.
5. Test người dùng ở hai tenant, dữ liệu được phép và không được phép.
6. Kiểm tra những expression được developer viết cố định không nhận raw user syntax.
7. Kiểm tra member access/defaults sau dependency upgrade.
8. Test lỗi xử lý/validation không làm lộ stack trace hoặc context nhạy cảm.
9. Test performance với rule/AST quá lớn.
10. Giữ test regression cho những code path trước đó từng đánh giá lại expression.

Đừng chỉ dựa vào response code 200/400 hoặc một probe không có kết quả mong đợi. **Bằng chứng quan trọng là luồng source→sink và hành vi nghiệp vụ**, không chỉ một chuỗi được output.

## 29. Tình huống thực hành

**Tình huống A — Chọn field qua OGNL.** API nhận `field=displayName`, backend truyền field vào `Ognl.getValue`.

*Phân tích:* Người dùng đang quyết định expression source. Hãy dùng allowlist field và DTO getter cố định.

**Tình huống B — Dữ liệu giống expression.** User lưu tên `%{1 + 2}` và giao diện hiển thị nguyên văn như text.

*Phân tích:* Đây là data hợp lệ nếu không đi qua parser OGNL lần nữa. Chuỗi trông giống expression không tự tạo injection.

**Tình huống C — Blacklist dấu @.** Backend cấm dấu `@` nhưng vẫn evaluate raw input bằng OGNL.

*Phân tích:* Chưa giải quyết gốc rễ; các đường property/method, resource abuse và quyền vẫn có thể bị ảnh hưởng.

**Tình huống D — Context có service object.** Framework evaluate expression trên root chứa method thao tác dữ liệu.

*Phân tích:* Nếu member policy cho phép gọi, side effects có thể vượt nhu cầu. Tách DTO và loại bỏ raw expression input.

**Tình huống E — Rule đã lưu trong DB.** Worker dùng expression text cũ để đọc một field.

*Phân tích:* Stored data vẫn không đáng tin tại sink mới. Chuyển sang business key/AST có schema, revalidate quyền và logic.

**Tình huống F — Struts đã bật hardening.** Nhóm kết luận không cần validate field do đã hạn chế static member access.

*Phân tích:* Không đúng. Property access ngoài quyền, logic abuse hoặc double evaluation vẫn cần xem xét theo phiên bản/threat model.

**Tình huống G — AI đề xuất expression.** Model gửi một OGNL source thay vì JSON filter.

*Phân tích:* Backend chỉ chấp nhận DSL/AST/field schema đã phê duyệt, không chạy source do model viết.

**Tình huống H — Có HTML escaping.** Một đoạn UI escape display name khi render nhưng service vẫn gọi OGNL evaluator với raw input.

*Phân tích:* HTML escaping không ngăn parser OGNL phía server. Phải xử lý từng trust boundary.

**Tình huống I — Chỉ cho đọc property, nhưng bị lộ field mật.** Engine không cho gọi method, song caller yêu cầu một field nội bộ.

*Phân tích:* Đây vẫn là data exposure/authorization issue; field-level allowlist và quyền là lớp độc lập.

**Tình huống J — Nâng cấp dependency.** Expression cũ không còn chạy trên Struts mới, nhóm coi toàn hệ thống đã an toàn.

*Phân tích:* Cần kiểm thử lại đúng đường source→sink, tag/helper, context, member access và quyền; không suy từ một test âm tính.

## 30. Checklist code review

- [ ] Đã định vị mọi **OGNL parser/evaluator** và đường Struts tag, ValueStack hoặc helper có thể đánh giá expression.
- [ ] Đã khóa/xác minh phiên bản Struts, OGNL, Java và plugin liên quan.
- [ ] Không chuyển HTTP/JSON/DB/queue/file/AI raw text thành OGNL expression source cho API chỉ cần data.
- [ ] Client chỉ gửi field/action theo allowlist, không được chọn arbitrary property path, method hoặc context variable.
- [ ] Field và operator được kiểm tra theo **cặp**, value đúng kiểu/range.
- [ ] Không dùng blacklist token, regex, HTML escaping hoặc SQL parameters như phòng vệ chính cho OGNL injection.
- [ ] Root/context là DTO hẹp; không chứa service/repository/credential hoặc object giàu quyền ngoài nhu cầu.
- [ ] Nếu dùng rule động, DSL/AST có grammar/node/operator/field allowlist và giới hạn độ sâu, số node, chi phí.
- [ ] Không fallback từ DSL không hợp lệ sang chạy raw OGNL source.
- [ ] Không có **double evaluation** qua tag, i18n, formatter, template hoặc worker.
- [ ] Stored data/admin config/AI output vẫn được revalidate tại sink.
- [ ] Authorization kiểm tra principal, tenant, record, field và action.
- [ ] Các security controls/member access của framework được xác minh theo version thực, không dựa vào một flag.
- [ ] Có test input giống OGNL, Unicode, sai kiểu, quá dài, quyền cross-tenant và các trường nhạy cảm.
- [ ] Integration test chứng minh text từ user không bị đánh giá thành expression ở lượt sau.
- [ ] Có timeout/quota, giới hạn đối tượng/collection và phòng ngừa resource exhaustion.
- [ ] Error/log không làm lộ stack trace, context object, token hoặc PII không cần thiết.
- [ ] Output được encode theo HTML/DOM/URL/JavaScript context khi cần.
- [ ] Dependency update hoặc rule/helper mới phải có security regression tests.

## 31. Ghi nhớ

- **OGNL injection** xuất hiện khi dữ liệu chưa tin cậy đi vào **expression source**, không còn chỉ là một value.
- **OGNL không chỉ là truy cập field**: các khả năng thực tế phụ thuộc cú pháp, engine, root/context, member policy, phiên bản và đặc quyền runtime.
- **Struts 2/ValueStack** cần review ở đúng tag/helper và lượt xử lý biểu thức; chuỗi chứa `%{...}` trong data không tự động thành injection.
- **Giải pháp ưu tiên** cho API đọc field hoặc rule giới hạn là **DTO, field/operator allowlist, dispatch code cố định hoặc AST/DSL hẹp**.
- **Escaping HTML, blacklist, phiên bản đã harden hoặc sandbox sơ sài** không thay thế việc giữ ranh giới data/expression.
- Cần kiểm tra **authorization, field privacy, side effects, resource budget và output context** tách biệt với injection.
- Dữ liệu từ database, admin, file, queue hoặc AI vẫn có thể gây **second-order OGNL injection** nếu được dùng làm source ở bước sau.
