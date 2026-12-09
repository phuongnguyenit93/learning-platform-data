# Phạm vi tên, bí danh và tránh xung đột khi kết hợp

## 1. Vì sao hợp thành đặc tả cần quản lý tên?

Lập trình khai báo cho phép mô tả điều kiện, truy vấn, quy tắc, schema hoặc trạng thái mong muốn. Một đặc tả có thể được viết riêng lẻ rồi kết hợp với các đặc tả khác để tạo thành yêu cầu lớn hơn.

Ví dụ một hệ thống tìm đơn hàng có thể ghép các điều kiện:

- Đơn hàng thuộc về khách hàng hiện tại.
- Đơn hàng chưa bị hủy.
- Đơn hàng được tạo trong khoảng thời gian yêu cầu.
- Đơn hàng có tổng tiền vượt một ngưỡng.

Khi từng điều kiện được định nghĩa ở module khác nhau, chúng có thể cùng sử dụng tên như status, id, owner hoặc createdAt. Nếu không có quy tắc về phạm vi và cách phân giải, engine có thể không biết tên đó chỉ đến trường nào, biến nào hoặc đặc tả nào.

Vấn đề tương tự xuất hiện khi ghép SQL query, JSON Schema, DSL, logic rules, Java Specification hoặc các lớp cấu hình. Tên là cách tham chiếu tới một thực thể; phạm vi xác định nơi tên có ý nghĩa; namespace xác định không gian định danh; alias cung cấp một tên thay thế có phạm vi sử dụng.

Một thiết kế tốt phải làm rõ:

- Tên nào được khai báo ở đâu?
- Tên nào có thể nhìn thấy tại vị trí hiện tại?
- Nếu nhiều khai báo cùng tên xuất hiện thì chọn theo quy tắc nào?
- Alias có giữ nguyên danh tính của đối tượng gốc không?
- Khi ghép đặc tả, engine báo lỗi, yêu cầu qualification hay tự chọn một khai báo?
- Nếu tên không trùng nhưng các điều kiện mâu thuẫn thì phát hiện như thế nào?

## 2. Phân biệt identifier, binding, scope, namespace và alias

Các khái niệm liên quan nhưng không đồng nghĩa:

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Identifier | Chuỗi tên dùng để tham chiếu | customerId |
| Declaration | Nơi tạo ra tên và liên kết nó với một thực thể | khai báo biến customerId |
| Binding | Quan hệ giữa identifier và thực thể được tham chiếu | customerId trỏ tới biến hiện tại |
| Scope | Phạm vi mà binding có hiệu lực | block method, query block |
| Namespace | Không gian định danh dùng để phân biệt các tên | sales.Order, billing.Order |
| Qualified name | Tên kèm đường dẫn hoặc namespace | billing.Order |
| Alias | Tên thay thế cho một thực thể đã có | orders AS o |
| Shadowing | Khai báo bên trong che khuất tên ở scope bên ngoài | biến local trùng tên field |

Identifier chỉ là cách viết tên. Ý nghĩa của nó đến từ binding trong scope hiện tại. Cùng chuỗi customerId có thể tham chiếu tới biến khác nhau trong hai method hoặc hai query block.

Alias không tạo ra một thực thể nghiệp vụ mới. Nó tạo một cách gọi khác trong một phạm vi nhất định. Nếu alias bị coi như một bản sao độc lập, hệ thống có thể làm mất thông tin về nguồn gốc hoặc cho phép cấu hình không nhất quán.

## 3. Scope xác định nơi tên có hiệu lực

Scope có thể được tổ chức theo nhiều cấp:

~~~text
Application
  |
  +-- Module / Package
  |      |
  |      +-- Type / Schema
  |             |
  |             +-- Method / Query block
  |                    |
  |                    +-- Local variable / Alias
  |
  +-- Plugin namespace
~~~

Một tên có thể hợp lệ ở scope này nhưng không nhìn thấy ở scope khác. Ví dụ:

- Biến local chỉ tồn tại trong block.
- Field được truy cập thông qua instance hoặc type.
- Table alias chỉ có ý nghĩa trong query block.
- JSON Schema definition được tham chiếu qua URI và JSON Pointer.
- Biến trong rule có thể chỉ có hiệu lực trong một rule hoặc một quantifier.
- Tên cấu hình có thể được kế thừa từ module cha hoặc bị override ở môi trường con.

Không nên dùng một bảng tên toàn cục cho mọi thành phần nếu ngôn ngữ hoặc hệ thống đã có scope tự nhiên. Cần mô tả rõ cách tra cứu từ scope hiện tại ra scope cha, namespace import và registry toàn cục.

## 4. Lexical scope và dynamic scope

Trong lexical scope, binding được xác định theo cấu trúc văn bản của chương trình hoặc đặc tả. Người đọc có thể nhìn vị trí khai báo và cấu trúc lồng nhau để biết tên tham chiếu tới đâu.

Ví dụ không hợp lệ trong Java: khai báo local variable trùng tên trong block lồng nhau của cùng method.

~~~java
String status = "OPEN";

if (ready) {
    String status = "READY";
    process(status);
}
~~~

Trong Java, ví dụ khai báo lại biến local status trong block lồng nhau cùng method như trên không hợp lệ vì phạm vi khai báo local variable không cho phép redeclare theo cách đó. Ví dụ shadowing hợp lệ hơn là một field bị biến local che khuất:

~~~java
class OrderView {
    private String status = "UNKNOWN";

    void render(String status) {
        System.out.println(status);       // parameter
        System.out.println(this.status);  // field
    }
}
~~~

Trong nhiều ngôn ngữ, dynamic scope có thể tra cứu tên dựa trên chuỗi lời gọi runtime. Cách này làm kết quả phụ thuộc caller và thường khó phân tích hơn. Các DSL khai báo nên ưu tiên quy tắc lexical hoặc quy tắc resolution tĩnh có thể giải thích.

## 5. Namespace giúp phân biệt tên giống nhau

Hai module có thể cùng định nghĩa Order:

~~~text
sales.Order
billing.Order
~~~

Tên ngắn Order có thể mơ hồ nếu cả hai namespace đều được import. Qualified name giữ thông tin nguồn:

~~~java
sales.Order salesOrder;
billing.Order billingOrder;
~~~

Trong Java thực tế, tên package đầy đủ có thể được dùng trực tiếp trong source khi cần phân biệt hai type cùng tên đơn giản. Java không có cú pháp import alias cho type như một số ngôn ngữ khác.

Namespace nên ổn định, có chủ sở hữu và tránh phụ thuộc vào tên hiển thị có thể thay đổi. Với plugin hoặc module mở rộng, nên cấp namespace riêng thay vì yêu cầu mọi plugin dùng một registry tên ngắn toàn cục.

## 6. Qualified name và quy tắc tra cứu

Một hệ thống có thể định nghĩa thứ tự resolution như sau:

1. Tìm tên local trong scope hiện tại.
2. Tìm tên trong scope cha theo quy tắc lexical.
3. Tìm tên được import tường minh.
4. Tìm tên trong namespace mặc định được cấu hình.
5. Nếu vẫn không tìm thấy, báo unresolved identifier.
6. Nếu nhiều binding cùng mức ưu tiên, báo ambiguous identifier.

Ví dụ:

~~~text
current scope: orderQuery
local alias: customer -> crm.Customer
imported type: billing.Money

customer.status  -> crm.Customer.status
Money            -> billing.Money
sales.Order      -> sales.Order
~~~

Không nên âm thầm chọn binding đầu tiên trong danh sách nếu có hai candidate ngang mức ưu tiên. Thứ tự file hoặc thứ tự load plugin không phải quy tắc resolution ổn định.

## 7. Alias là tên thay thế có phạm vi

Alias giúp làm ngắn biểu thức hoặc phân biệt vai trò của một nguồn:

~~~sql
SELECT o.id, c.name
FROM orders AS o
JOIN customers AS c ON c.id = o.customer_id;
~~~

Trong query này:

- orders là tên bảng.
- o là alias của bảng orders.
- customers là tên bảng.
- c là alias của bảng customers.

Alias giúp biểu thức ngắn hơn và làm rõ cột đến từ nguồn nào. Nó không thay đổi danh tính bảng hoặc dữ liệu gốc.

Alias hữu ích khi:

- Tên nguồn dài.
- Join nhiều bảng có cột cùng tên.
- Một nguồn được dùng nhiều vai trò trong cùng query.
- Cần đặt tên output ổn định cho projection.
- Muốn tách tên nội bộ khỏi tên công khai của API hoặc báo cáo.

## 8. Quy tắc đặt alias

Một alias tốt nên:

- Có ý nghĩa theo vai trò, không chỉ là một chữ cái nếu query phức tạp.
- Ổn định trong phạm vi đặc tả.
- Không trùng với alias khác đang cùng scope.
- Không che khuất tên quan trọng nếu ngôn ngữ cho phép shadowing.
- Không làm người đọc nhầm alias với tên thực thể.
- Được khai báo gần nơi sử dụng.

Ví dụ:

~~~sql
SELECT
    paid_order.id,
    buyer.display_name
FROM orders AS paid_order
JOIN customers AS buyer
    ON buyer.id = paid_order.customer_id;
~~~

Alias paid_order và buyer dài hơn o và c, nhưng có thể dễ hiểu hơn khi query có nhiều join và subquery.

Trong query ngắn, alias o và c vẫn hợp lý nếu quy ước nhất quán. Không có một độ dài alias tối ưu cho mọi tình huống.

## 9. Alias không nên che giấu ngữ nghĩa

Một alias như x, tmp hoặc data có thể làm biểu thức ngắn nhưng không nói được vai trò. Với DSL, tên alias có thể là một phần của hợp đồng đọc được:

~~~text
let activeCustomers = customers where status == ACTIVE
let overdueInvoices = invoices where dueDate < today

activeCustomers join overdueInvoices
    on activeCustomers.id == overdueInvoices.customerId
~~~

Nếu đổi alias activeCustomers thành x, cấu trúc vẫn có thể hợp lệ nhưng ý định khó hiểu hơn. Alias nên giúp người đọc nhận diện vai trò và nguồn.

Không dùng alias để làm cho hai kiểu không tương thích trông giống nhau. Ví dụ đổi tên một Money thành Length không tạo ra phép chuyển đổi hợp lệ.

## 10. Shadowing và rủi ro khi ghép đặc tả

Shadowing xảy ra khi tên trong scope bên trong che khuất tên ở scope bên ngoài:

~~~text
outer scope:
  status = ORDER_STATUS

inner scope:
  status = PAYMENT_STATUS
~~~

Trong inner scope, tham chiếu status có thể trỏ tới PAYMENT_STATUS. Nếu người viết nghĩ nó vẫn là ORDER_STATUS, quy tắc sẽ áp dụng sai.

Shadowing đôi khi hữu ích để tái sử dụng tên local, nhưng trong DSL khai báo nhiều tầng, nó có thể gây nhầm lẫn. Cần quyết định:

- Có cho phép shadowing không?
- Có bắt buộc khai báo lại tường minh không?
- Có cảnh báo khi tên bị shadow không?
- Có thể dùng qualified name để truy cập binding bên ngoài không?
- Shadowing có áp dụng cho alias, biến rule và tên schema giống nhau không?

Với policy và rule có ảnh hưởng tới dữ liệu quan trọng, hạn chế shadowing thường giúp việc review an toàn hơn.

## 11. Xung đột tên khác với mâu thuẫn logic

Hai vấn đề cần được phân biệt:

**Name conflict:** hai khai báo có cùng tên trong cùng scope hoặc resolution không xác định được binding.

**Semantic conflict:** các đặc tả có tên riêng nhưng không thể đồng thời thỏa mãn.

Ví dụ xung đột tên:

~~~text
rule A declares: status
rule B declares: status
composition scope: global
result: ambiguous binding
~~~

Ví dụ mâu thuẫn logic:

~~~text
specification A: age >= 18
specification B: age < 18
combined with AND
result: unsatisfiable
~~~

Đổi tên age thành customerAge không giải quyết được mâu thuẫn logic. Ngược lại, hai điều kiện có thể tương thích nhưng vẫn không ghép được nếu engine không phân biệt được hai binding cùng tên.

Compiler hoặc engine nên báo hai loại lỗi riêng với vị trí và nguồn đặc tả.

## 12. Các loại xung đột khi hợp thành

| Loại xung đột | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Identifier collision | Hai field cùng tên trong một namespace | Qualification hoặc rename |
| Alias collision | Hai bảng cùng alias o trong một query block | Đặt alias riêng |
| Binding ambiguity | Tên được import từ hai namespace | Import tường minh hoặc qualified name |
| Shadowing | Local name che tên scope cha | Hạn chế shadow hoặc qualify |
| Type conflict | Một tên được kỳ vọng là Money và Length | Dùng semantic type riêng |
| Schema conflict | Hai schema khai báo khác nhau cho cùng identifier | Namespace/version hoặc hợp nhất có quy tắc |
| Precedence conflict | Hai cấu hình cùng ghi một key | Chính sách override rõ |
| Logical conflict | Điều kiện AND không thể đồng thời đúng | Phân tích tính thỏa mãn |
| Version conflict | Hai module yêu cầu phiên bản contract không tương thích | Version pinning hoặc adapter |

Không nên giải quyết mọi loại xung đột bằng cách đổi tên. Trước tiên phải xác định xung đột nằm ở định danh, kiểu, precedence hay logic.

## 13. Alpha-renaming: đổi tên biến mà không đổi ý nghĩa

Trong logic và lambda calculus, alpha-renaming là đổi tên một biến bị ràng buộc trong phạm vi của nó mà vẫn giữ nguyên ý nghĩa biểu thức.

Ví dụ:

\[
\forall x,\; P(x)
\]

và:

\[
\forall y,\; P(y)
\]

có cùng ý nghĩa nếu việc đổi tên chỉ áp dụng cho biến được ràng buộc và mọi lần sử dụng tương ứng.

Khi ghép hai biểu thức:

\[
(\forall x,\; P(x)) \land (\forall x,\; Q(x))
\]

hai biến x thuộc hai phạm vi lượng từ riêng. Một bộ hợp thành có thể đổi một biến thành y để tránh capture hoặc làm rõ cấu trúc:

\[
(\forall x,\; P(x)) \land (\forall y,\; Q(y))
\]

Đổi tên phải cập nhật đồng bộ mọi tham chiếu thuộc binding đó. Chỉ thay chuỗi ký tự có thể đổi nhầm tên field hoặc identifier khác.

## 14. Variable capture khi thay thế

Một lỗi tinh vi trong phép thay thế biểu thức là variable capture: một biến tự do bị vô tình trở thành biến bị ràng buộc sau khi chèn biểu thức vào scope khác.

Ví dụ:

\[
\lambda x.\; \lambda y.\; x
\]

Nếu thay x bằng y một cách ngây thơ, ta có:

\[
\lambda x.\; \lambda y.\; y
\]

Nhưng y ở biểu thức được thay thế có thể là biến tự do; sau khi chèn, nó bị lượng từ lambda y bên trong bắt giữ. Kết quả đổi ý nghĩa.

Phép thay thế capture-avoiding phải alpha-rename biến bound gây xung đột trước khi chèn. DSL hoặc rule engine hỗ trợ macro, template hoặc substitution cần xử lý binding theo cấu trúc, không thay chuỗi thuần túy.

## 15. Hợp thành đặc tả bằng AND, OR và NOT

Một Specification thường mô tả tập đối tượng thỏa mãn một điều kiện. Có thể kết hợp các specification:

- AND: đối tượng phải thỏa cả hai.
- OR: đối tượng thỏa ít nhất một.
- NOT: đối tượng không thỏa điều kiện.

Nếu A và B là tập đối tượng:

\[
A \land B = A \cap B
\]

\[
A \lor B = A \cup B
\]

\[
\neg A = U \setminus A
\]

U là tập vũ trụ hoặc miền đối tượng đang xét. NOT cần miền xác định; nếu không biết U là gì, phần bù có thể không rõ.

Ví dụ:

~~~text
EligibleCustomer =
    AdultCustomer AND VerifiedCustomer

SearchableOrder =
    (OpenOrder OR PaidOrder) AND RecentOrder
~~~

Các phép kết hợp nên có semantics rõ ràng và giữ được type của đối tượng đang được kiểm tra.

## 16. Thứ tự ưu tiên và grouping

Biểu thức:

~~~text
A OR B AND C
~~~

có thể được đọc là A OR (B AND C) nếu AND có ưu tiên cao hơn OR. Nhưng nếu DSL không công bố precedence, người dùng có thể hiểu thành (A OR B) AND C.

Đặc tả nên:

- Định nghĩa precedence và associativity chính thức.
- Hỗ trợ dấu ngoặc.
- Hiển thị AST hoặc biểu thức chuẩn hóa khi debug.
- Không dựa vào thứ tự dòng hoặc thứ tự import để xác định grouping.

Viết rõ:

~~~text
A OR (B AND C)
~~~

hoặc:

~~~text
(A OR B) AND C
~~~

Với policy ảnh hưởng đến quyền truy cập hoặc thanh toán, grouping phải được kiểm thử bằng các trường hợp phân biệt được hai cách hiểu.

## 17. Tính chất đại số và giới hạn tối ưu hóa

Với các predicate thuần, AND và OR thường có các tính chất:

- Giao hoán: A AND B tương đương B AND A.
- Kết hợp: (A AND B) AND C tương đương A AND (B AND C).
- Lũy đẳng: A AND A tương đương A.
- Phân phối: A AND (B OR C) tương đương (A AND B) OR (A AND C).

Các phép biến đổi này có thể giúp engine tối ưu biểu thức.

Nhưng nếu specification có side effect, phụ thuộc thời gian, truy cập mạng hoặc ghi log có ý nghĩa nghiệp vụ, đổi thứ tự có thể làm thay đổi hành vi. Ví dụ predicate A gửi request rồi predicate B kiểm tra cache; đổi thứ tự không còn vô hại.

Do đó, engine chỉ nên áp dụng tối ưu đại số khi semantics bảo đảm các biểu thức là thuần hoặc khi hợp đồng cho phép thay đổi thứ tự thực thi.

## 18. Chính sách giải quyết xung đột phải tường minh

Khi hai đặc tả khai báo cùng một thuộc tính hoặc cùng một alias, hệ thống cần chính sách:

- **Reject:** từ chối hợp thành khi có xung đột.
- **Require qualification:** yêu cầu người dùng chỉ rõ namespace.
- **Rename:** tạo tên mới cho một binding.
- **Merge:** hợp nhất theo một quy tắc có định nghĩa.
- **Override:** một nguồn có ưu tiên cao thay giá trị của nguồn thấp.

Không có lựa chọn đúng cho mọi loại dữ liệu. Với schema type hoặc security policy, reject thường an toàn hơn override ngầm. Với cấu hình môi trường, override có thể là chủ đích nếu thứ tự ưu tiên được công bố.

Không nên dùng last-write-wins như một mặc định chung. Kết quả có thể phụ thuộc thứ tự load file hoặc thứ tự plugin và khó tái lập.

## 19. Import và alias trong Java

Java cho phép import type hoặc static member để rút gọn tên:

~~~java
import java.util.List;
import java.time.Instant;
import static java.util.Comparator.comparing;
~~~

Java không hỗ trợ cú pháp import alias kiểu:

~~~text
import java.sql.Date as SqlDate
~~~

Để phân biệt hai type cùng tên đơn giản, dùng một type bằng tên đầy đủ tại vị trí cần thiết:

~~~java
java.sql.Date sqlDate;
java.util.Date utilDate;
~~~

Hoặc dùng một wrapper/domain type có tên biểu đạt ý nghĩa nghiệp vụ. Không nên đổi tên class trong package chỉ để né một import conflict nếu tên domain có ý nghĩa ổn định.

Khi hai static import cùng đưa một tên method hoặc field vào scope, lời gọi có thể mơ hồ. Gọi qua class chứa member hoặc bỏ static import gây xung đột sẽ làm nguồn gốc rõ hơn.

## 20. Alias import trong ngôn ngữ hỗ trợ

Một số ngôn ngữ hỗ trợ alias import. Ví dụ Kotlin:

~~~kotlin
import java.sql.Date as SqlDate
import java.util.Date as UtilDate

val createdAt: UtilDate = UtilDate()
val businessDate: SqlDate = SqlDate.valueOf("2026-01-31")
~~~

Alias ở đây giúp phân biệt hai type cùng tên Date. Nó không thay đổi class thực tế hay semantics của kiểu.

Khi chuyển code giữa ngôn ngữ, không nên giả định mọi ngôn ngữ có cùng tính năng alias. Trong Java, qualified name hoặc wrapper type là cách xử lý tương ứng.

## 21. SQL: alias bảng và qualification cột

Trong query có nhiều bảng chứa cột id:

~~~sql
SELECT id, status
FROM orders AS o
JOIN payments AS p ON p.order_id = o.id;
~~~

id có thể không rõ nguồn nếu cả hai nguồn đều có cột cùng tên. Nên qualify:

~~~sql
SELECT
    o.id AS order_id,
    p.id AS payment_id,
    o.status AS order_status,
    p.status AS payment_status
FROM orders AS o
JOIN payments AS p ON p.order_id = o.id;
~~~

Qualification xác định cột thuộc nguồn nào. Output alias order_id và payment_id đặt tên rõ cho projection trả về.

Trong query phức tạp, nên dùng alias nhất quán và tránh dùng cùng một alias cho hai nguồn trong cùng query block.

## 22. Scope của alias trong SQL

Alias bảng thường có hiệu lực trong query block nơi nó được khai báo. Alias trong subquery không tự động trở thành alias ở query ngoài:

~~~sql
SELECT recent.order_id
FROM (
    SELECT o.id AS order_id
    FROM orders AS o
    WHERE o.created_at >= DATE '2026-01-01'
) AS recent;
~~~

Ở query ngoài, tên nguồn là recent; alias o thuộc query block bên trong.

Alias của biểu thức SELECT có quy tắc visibility riêng. Trong nhiều hệ quản trị, output alias có thể dùng trong ORDER BY nhưng không dùng được trong WHERE của cùng query block do thứ tự xử lý logic. Một số dialect có khác biệt. Khi cần portability, dùng biểu thức lặp lại hoặc một derived table/CTE để tạo scope rõ ràng.

Không nên suy ra phạm vi alias SQL chỉ từ vị trí văn bản mà không xét query block và dialect.

## 23. CTE và tên quan hệ tạm

Common Table Expression đặt tên cho một query con trong phạm vi một statement:

~~~sql
WITH recent_orders AS (
    SELECT id, customer_id, created_at
    FROM orders
    WHERE created_at >= DATE '2026-01-01'
),
active_customers AS (
    SELECT id, display_name
    FROM customers
    WHERE active = TRUE
)
SELECT
    ro.id AS order_id,
    ac.display_name AS customer_name
FROM recent_orders AS ro
JOIN active_customers AS ac ON ac.id = ro.customer_id;
~~~

Tên recent_orders và active_customers giúp chia query thành các đặc tả có thể đọc riêng. Alias ro và ac là tên local của các relation trong query cuối.

Tên CTE cần tránh trùng với tên CTE khác trong cùng WITH scope. Khi dùng CTE đệ quy hoặc CTE lồng, cần theo quy tắc resolution của dialect.

## 24. JSON Schema: namespace và tái sử dụng định nghĩa

JSON Schema hỗ trợ định danh schema bằng $id và tái sử dụng định nghĩa thông qua $ref. Một schema có thể chứa các định nghĩa trong $defs:

~~~json
{
  "$id": "https://schemas.example.test/order/v1",
  "$defs": {
    "Money": {
      "type": "object",
      "properties": {
        "amount": {"type": "number"},
        "currency": {"type": "string"}
      },
      "required": ["amount", "currency"]
    }
  },
  "type": "object",
  "properties": {
    "total": {"$ref": "#/$defs/Money"}
  }
}
~~~

Ở đây $id tạo định danh URI cho schema; $defs.Money đặt tên định nghĩa cục bộ; $ref trỏ tới định nghĩa đó bằng JSON Pointer fragment.

Hai schema khác nhau có thể cùng có $defs.Money mà không xung đột nếu chúng có base URI khác nhau. Khi hợp nhất schema, cần giữ hoặc đổi $id và cập nhật mọi reference tương ứng.

## 25. allOf, anyOf, oneOf và not

JSON Schema cung cấp các keyword hợp thành:

| Keyword | Ý nghĩa |
| --- | --- |
| allOf | Instance phải hợp lệ với mọi subschema |
| anyOf | Instance phải hợp lệ với ít nhất một subschema |
| oneOf | Instance phải hợp lệ với đúng một subschema |
| not | Instance không được hợp lệ với subschema |

Ví dụ:

~~~json
{
  "allOf": [
    {"$ref": "#/$defs/BaseOrder"},
    {
      "properties": {
        "status": {"const": "OPEN"}
      },
      "required": ["status"]
    }
  ]
}
~~~

allOf là phép giao các ràng buộc, không phải cơ chế kế thừa class. Nếu một subschema yêu cầu status là OPEN và subschema khác yêu cầu status là CLOSED, instance không thể thỏa cả hai.

oneOf đặc biệt cần chú ý: nếu instance thỏa hai subschema cùng lúc, nó không hợp lệ vì yêu cầu đúng một nhánh.

## 26. Xung đột khi ghép JSON Schema

Hai schema có thể cùng khai báo một property name nhưng ràng buộc khác nhau:

~~~json
{
  "allOf": [
    {
      "properties": {
        "age": {"type": "integer", "minimum": 18}
      },
      "required": ["age"]
    },
    {
      "properties": {
        "age": {"type": "integer", "maximum": 17}
      },
      "required": ["age"]
    }
  ]
}
~~~

Tên age không xung đột về định danh vì cả hai subschema đang ràng buộc cùng một property. Vì cả hai subschema đều yêu cầu age, miền hợp lệ là rỗng: age phải vừa lớn hơn hoặc bằng 18 vừa nhỏ hơn hoặc bằng 17.

Đây là semantic conflict, không phải name collision. Đổi một property thành customerAge có thể thay đổi ý nghĩa dữ liệu và không phải cách sửa tương đương.

## 27. additionalProperties và composition

Một lỗi phổ biến khi ghép object schema là đặt additionalProperties:false trong một subschema rồi kỳ vọng property được khai báo ở subschema khác vẫn được chấp nhận.

Trong JSON Schema, additionalProperties được đánh giá dựa trên các property được khai báo trong cùng schema object theo semantics của keyword đó. Vì vậy, với một số cấu trúc allOf, property được khai báo ở nhánh khác vẫn có thể bị xem là additional.

Ví dụ, schema cơ sở đóng object có thể từ chối một field mới được thêm ở nhánh mở rộng. Với các dialect hiện đại hỗ trợ unevaluatedProperties, có thể dùng keyword đó để xét những property chưa được đánh giá sau khi composition. Cần xác định dialect/version cụ thể trước khi dùng.

Không nên coi allOf là phép ghép văn bản của hai object schema. Hãy kiểm tra kết quả validation bằng instance đại diện, đặc biệt với additionalProperties, unevaluatedProperties và required.

## 28. DSL: symbol table và name resolution

Một DSL thường cần compiler hoặc interpreter xây symbol table để ánh xạ tên sang binding:

~~~text
source text
   |
   v
lexer / parser
   |
   v
AST
   |
   v
scope analysis
   |
   v
symbol table
   |
   v
name resolution
   |
   v
type checking / validation
   |
   v
execution plan
~~~

Symbol table có thể lưu:

- Tên khai báo.
- Loại symbol: variable, function, rule, schema, alias.
- Scope chứa symbol.
- Kiểu hoặc schema của symbol.
- Vị trí nguồn để báo lỗi.
- Namespace và module sở hữu.
- Binding đã được resolve.

Khi parser gặp identifier, compiler không nên chỉ tìm chuỗi trong một map toàn cục. Nó phải xét scope, namespace import và quy tắc shadowing.

## 29. Ví dụ DSL với namespace và alias

~~~text
namespace sales

specification OpenOrder =
    order.status == "OPEN"

specification RecentOrder =
    order.createdAt >= request.since

alias Buyer = crm.Customer

query SearchOrders {
    from sales.Order as order
    join Buyer as buyer
        on buyer.id == order.customerId
    where OpenOrder and RecentOrder
}
~~~

Ví dụ minh họa một DSL giả định. Quy tắc của DSL phải xác định:

- OpenOrder và RecentOrder thuộc namespace sales hay query scope?
- order được khai báo bởi from và chỉ có hiệu lực trong query?
- Buyer là alias type hay alias relation?
- buyer.id được resolve theo schema nào?
- request.since là biến input hay field của một object?

Nếu các khái niệm này không được phân biệt, một tên có thể vô tình tham chiếu nhầm binding.

## 30. Phạm vi biến trong logic rules

Trong logic programming, biến thường được ràng buộc trong một rule hoặc query. Ví dụ:

~~~prolog
eligible_customer(Customer) :-
    verified(Customer),
    \+ blocked(Customer).
~~~

Customer là biến của rule. Khi kết hợp nhiều rule, mỗi rule có phạm vi biến riêng theo semantics của ngôn ngữ. Engine phải tránh coi hai biến cùng tên ở hai rule là một biến toàn cục.

Ví dụ:

~~~prolog
can_ship(Order) :-
    order_customer(Order, Customer),
    eligible_customer(Customer).

eligible_customer(Person) :-
    verified(Person),
    \+ blocked(Person).
~~~

Customer và Person là hai biến local ở hai rule; quan hệ giữa chúng được tạo bởi đối số truyền vào eligible_customer. Đổi tên biến trong một rule không làm đổi logic nếu mọi lần xuất hiện được cập nhật nhất quán.

## 31. Composable Specification trong Java

Một Specification có thể biểu diễn predicate có thể kết hợp:

~~~java
public interface Specification<T> {
    boolean isSatisfiedBy(T candidate);

    default Specification<T> and(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate)
                && other.isSatisfiedBy(candidate);
    }

    default Specification<T> or(Specification<T> other) {
        return candidate ->
            this.isSatisfiedBy(candidate)
                || other.isSatisfiedBy(candidate);
    }

    default Specification<T> not() {
        return candidate -> !this.isSatisfiedBy(candidate);
    }
}
~~~

Các đặc tả:

~~~java
Specification<Order> open =
    order -> order.status() == OrderStatus.OPEN;

Specification<Order> highValue =
    order -> order.total().compareTo(Money.of("1000", "USD")) > 0;

Specification<Order> recent =
    order -> !order.createdAt().isBefore(cutoff);

Specification<Order> searchable = open.and(highValue).and(recent);
~~~

Vì cùng Specification<Order>, compiler ngăn kết hợp trực tiếp Specification<Customer> với Specification<Order>. Generic type bảo vệ loại đối tượng, còn ý nghĩa của từng field và đơn vị tiền vẫn cần được mô hình hóa trong domain.

Trong hệ thống thực tế, Specification có thể được chuyển thành SQL predicate, Criteria API hoặc query plan. Khi đó composition phải giữ đúng semantics giữa in-memory evaluation và database translation.

## 32. Tên đặc tả và tên biến trong registry

Nếu hệ thống lưu specification theo tên để tái sử dụng, registry cần có namespace:

~~~text
sales.OpenOrder
sales.RecentOrder
billing.PastDueInvoice
identity.VerifiedCustomer
~~~

Không nên lưu tất cả bằng key ngắn OpenOrder, RecentOrder, PastDueInvoice trong một map toàn cục nếu nhiều module có thể định nghĩa trùng tên.

Registry có thể hỗ trợ alias:

~~~text
alias CurrentOpenOrders = sales.OpenOrder AND sales.RecentOrder
~~~

Alias CurrentOpenOrders nên trỏ tới AST hoặc specification identity đã resolve, không chỉ lưu một chuỗi để ghép lại tùy ý ở mỗi nơi.

Nếu specification gốc thay đổi, cần quyết định alias theo tham chiếu động hay snapshot version. Quyết định đó ảnh hưởng reproducibility và audit.

## 33. Configuration overlay và precedence

Hợp thành cấu hình thường dùng nhiều lớp:

~~~text
defaults
   |
   v
module config
   |
   v
environment config
   |
   v
deployment override
   |
   v
effective configuration
~~~

Ví dụ:

~~~yaml
defaults:
  timeoutSeconds: 10
  retries: 2

staging:
  timeoutSeconds: 20

deployment:
  retries: 4
~~~

Kết quả hiệu lực có thể là timeoutSeconds = 20 và retries = 4 nếu thứ tự ưu tiên được định nghĩa như sơ đồ.

Nhưng cấu hình phải làm rõ:

- Merge sâu hay thay toàn bộ object?
- List được nối, thay thế hay hợp nhất theo key?
- Giá trị null có nghĩa xóa, reset hay là một giá trị?
- Key không biết bị bỏ qua hay báo lỗi?
- Hai lớp cùng đặt một key có được override không?
- Nguồn nào được phép override security-sensitive setting?

Không nên phụ thuộc vào thứ tự file tình cờ được đọc. Hãy định nghĩa precedence và lưu nguồn gốc giá trị cuối cùng để có thể giải thích cấu hình hiệu lực.

## 34. Namespace cho plugin và extension

Trong hệ thống cho phép plugin khai báo rule hoặc schema, mỗi plugin nên có namespace riêng:

~~~text
plugin.shipping.DistanceLimit
plugin.billing.CreditPolicy
plugin.identity.VerificationRule
~~~

Lợi ích:

- Tránh tên ngắn trùng nhau.
- Có thể giới hạn quyền đăng ký theo namespace.
- Dễ truy vết nguồn rule.
- Có thể version hoặc disable một plugin độc lập.
- Giảm phụ thuộc vào thứ tự load.

Không nên để plugin ghi đè rule của module khác chỉ vì cùng tên. Nếu extension cần thay thế hành vi, phải có extension point được công bố, quyền sở hữu rõ và chính sách override có kiểm soát.

## 35. Alias có thể ổn định contract bên ngoài

Alias đôi khi được dùng để giữ tên public ổn định trong khi implementation đổi:

~~~text
public specification: EligibleBuyer
internal implementation:
    crm.CustomerVerified AND risk.ScoreAccepted
~~~

Consumer phụ thuộc vào EligibleBuyer. Module sở hữu alias có thể thay implementation mà không bắt mọi consumer biết tên nội bộ.

Để tránh làm alias trở thành lớp che giấu:

- Ghi rõ owner và version.
- Xác định alias có phải public API không.
- Có test bảo đảm semantics.
- Ghi lại dependency tới specification gốc.
- Có quy tắc deprecation khi đổi hoặc xóa.
- Không đổi nghĩa alias âm thầm.

Tên public ổn định không có nghĩa implementation có thể thay đổi tùy ý mà không ảnh hưởng consumer.

## 36. Chẩn đoán lỗi name resolution

Thông báo lỗi tốt nên nêu:

- Identifier gây lỗi.
- Scope hiện tại.
- Các candidate đã tìm thấy.
- Namespace của từng candidate.
- Vị trí khai báo.
- Gợi ý qualification hoặc alias.

Ví dụ:

~~~text
AMBIGUOUS_IDENTIFIER: Order

Candidates:
  sales.Order
    declared at sales/order.dsl:12
  billing.Order
    declared at billing/order.dsl:8

Use a qualified name or declare an explicit alias.
~~~

Với duplicate alias:

~~~text
DUPLICATE_ALIAS: customer

First declaration: query.dsl:4
Second declaration: query.dsl:9

Aliases must be unique within query scope.
~~~

Với semantic conflict, cần báo các ràng buộc liên quan:

~~~text
UNSATISFIABLE_SPECIFICATION:
  age >= 18  from adult-policy.dsl:3
  age < 18   from minor-policy.dsl:7
~~~

Thông báo có nguồn gốc giúp người dùng sửa đặc tả mà không phải đoán engine đã resolve tên thế nào.

## 37. Kiểm thử scope và alias

Các ca kiểm thử nên bao gồm:

1. Tên local được resolve trước tên scope cha theo quy tắc đã công bố.
2. Qualified name luôn trỏ tới namespace dự kiến.
3. Hai tên giống nhau ở hai namespace không xung đột.
4. Hai alias trùng trong cùng scope bị từ chối.
5. Alias ở query block con không rò sang query cha.
6. Shadowing được cho phép hoặc từ chối đúng policy.
7. Alpha-renaming không làm đổi kết quả biểu thức.
8. Substitution không tạo variable capture.
9. Import ambiguity được báo thay vì chọn ngẫu nhiên.
10. allOf/anyOf/oneOf/not có semantics đúng.
11. SQL projection alias được dùng đúng phạm vi dialect.
12. Configuration overlay có precedence xác định.
13. Semantic conflict được phân biệt với name conflict.
14. Error message chứa source location và candidate.

Với compiler hoặc DSL engine, nên kiểm thử cả AST sau resolution, không chỉ kết quả cuối. Điều đó giúp phát hiện binding sai dù một vài test dữ liệu tình cờ cho kết quả giống nhau.

## 38. Property-based testing cho phép đổi tên

Nếu alpha-renaming được triển khai đúng, đổi tên một biến bound thành tên mới không xung đột không được thay đổi semantics.

Một thuộc tính:

~~~text
evaluate(expression)
==
evaluate(alphaRename(expression, freshName))
~~~

Generator nên tạo biểu thức có nested scopes, shadowing và free variables. Test cần xác minh các tham chiếu bound được cập nhật, còn free variable giữ nguyên binding.

Tương tự, thay một alias SQL bằng alias mới duy nhất trong cùng query block không nên đổi kết quả query nếu mọi reference được cập nhật đồng bộ.

Đây là kiểm thử cấu trúc và semantics, không chỉ kiểm tra chuỗi source sau thay thế.

## 39. Refactor khi xuất hiện xung đột

Khi ghép hai đặc tả và gặp xung đột:

1. Xác định tên đang xung đột và scope của từng khai báo.
2. Xác định hai binding có cùng danh tính hay là hai thực thể khác nhau.
3. Kiểm tra type và schema của từng binding.
4. Nếu là hai thực thể khác nhau, dùng namespace hoặc qualified name.
5. Nếu chỉ cần tên local ngắn, tạo alias duy nhất.
6. Nếu biến bị capture, thực hiện alpha-renaming theo AST.
7. Nếu là override cấu hình, áp dụng precedence đã công bố.
8. Nếu là mâu thuẫn logic, phân tích điều kiện và miền dữ liệu.
9. Cập nhật reference theo binding, không thay chuỗi toàn cục.
10. Chạy test resolution, semantics và compatibility.

Đổi tên chỉ giải quyết vấn đề định danh. Không dùng rename để che mâu thuẫn logic hoặc phá vỡ contract.

## 40. Những anti-pattern thường gặp

| Anti-pattern | Hậu quả | Cách cải thiện |
| --- | --- | --- |
| Một registry tên ngắn toàn cục | Plugin dễ trùng tên | Namespace theo module |
| Tự chọn candidate đầu tiên | Kết quả phụ thuộc thứ tự load | Báo ambiguous identifier |
| Alias một chữ cái trong query lớn | Khó hiểu nguồn dữ liệu | Alias theo vai trò |
| Shadowing không giới hạn | Tên tham chiếu đổi nghĩa bất ngờ | Giới hạn hoặc cảnh báo |
| Đổi tên bằng search-and-replace | Có thể sửa nhầm binding | Rename theo AST/symbol |
| Coi allOf là kế thừa | Hiểu sai semantics schema | Xem như giao các ràng buộc |
| Override cấu hình last-write-wins ngầm | Khó tái lập | Precedence tường minh |
| Dùng alias để đổi nghĩa type | Sai hợp đồng kiểu | Chuyển đổi hoặc adapter thực |
| Gộp name conflict và unsatisfiable logic | Chẩn đoán sai | Phân loại lỗi riêng |
| Tối ưu lại thứ tự predicate có side effect | Đổi hành vi | Chỉ tối ưu biểu thức thuần |

## 41. Checklist thiết kế name scope và composition

Trước khi công bố một DSL, schema hoặc API composition, hãy xác định:

- Các loại identifier được hỗ trợ là gì?
- Scope được lồng theo cấu trúc nào?
- Resolution order có xác định không?
- Namespace có owner và version không?
- Qualified name có cú pháp gì?
- Alias có phạm vi và vòng đời ra sao?
- Có cho phép shadowing không?
- Rename có bảo toàn binding và tránh capture không?
- Các toán tử composition có semantics và precedence nào?
- Conflict policy là reject, qualify, rename, merge hay override?
- Có phân biệt name conflict và semantic conflict không?
- Schema reference có base URI và dialect rõ không?
- Configuration overlay có quy tắc merge list/object/null không?
- Diagnostics có source location và candidate không?
- Có test AST, resolution, semantics và compatibility không?

## Kết luận

Hợp thành đặc tả đòi hỏi quản lý tên như một phần của semantics. Scope xác định nơi identifier có hiệu lực; namespace phân biệt các module; qualified name làm rõ nguồn; alias cung cấp tên thay thế có phạm vi; shadowing và variable capture cần được kiểm soát khi lồng hoặc biến đổi biểu thức.

Khi kết hợp SQL, Java Specification, JSON Schema, DSL, logic rules hoặc cấu hình, hãy định nghĩa quy tắc resolution, precedence và conflict policy rõ ràng. Phân biệt xung đột định danh với mâu thuẫn logic, đổi tên theo binding thay vì chuỗi, và chỉ áp dụng tối ưu đại số khi biểu thức có semantics thuần. Những quy tắc này giúp đặc tả có thể tái sử dụng, ghép nối và kiểm tra mà không phụ thuộc vào thứ tự load hay cách đoán tên của engine.
