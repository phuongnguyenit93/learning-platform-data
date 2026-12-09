# Thiết kế cú pháp gần nghiệp vụ mà vẫn có ngữ nghĩa chính xác

## 1. Mục tiêu của một DSL

Domain-specific language (DSL) là ngôn ngữ được thiết kế cho một miền vấn đề cụ thể. Nó cung cấp từ vựng, cấu trúc và phép toán phù hợp với cách người trong lĩnh vực đó mô tả công việc.

Ví dụ:

- DSL định giá mô tả điều kiện áp dụng giảm giá và cách tính giá cuối.
- DSL định tuyến mô tả điều kiện chọn kho hoặc nhà vận chuyển.
- DSL phân quyền mô tả ai được thực hiện hành động nào trên tài nguyên nào.
- DSL truy vấn mô tả dữ liệu cần lấy và điều kiện lọc.
- DSL cấu hình mô tả trạng thái mong muốn của một dịch vụ.

Một DSL tốt giúp người viết biểu đạt ý định ở mức nghiệp vụ, còn engine chịu trách nhiệm phân tích và thực thi theo hợp đồng đã định nghĩa.

Mục tiêu không phải làm cú pháp giống tiếng tự nhiên đến mức có thể viết tùy ý. Mục tiêu là tạo một ngôn ngữ đủ gần cách nói của domain để dễ đọc, nhưng đủ hình thức để compiler hoặc interpreter xác định chính xác:

- Cấu trúc nào hợp lệ?
- Mỗi tên tham chiếu đến dữ liệu nào?
- Biểu thức có kiểu gì?
- Toán tử có nghĩa gì và ưu tiên ra sao?
- Quy tắc được chọn theo thứ tự nào?
- Dữ liệu thiếu hoặc sai được xử lý thế nào?
- Kết quả thực thi có thể là gì?
- Những thao tác nào bị cấm?

Đó là cách một DSL hỗ trợ lập trình khai báo: người viết mô tả điều kiện và kết quả mong muốn, engine diễn giải theo semantics ổn định.

## 2. Gần nghiệp vụ không có nghĩa là ngôn ngữ tự nhiên

Một yêu cầu như:

~~~text
Ship the order quickly when the customer is important,
unless the destination is restricted.
~~~

có thể dễ hiểu với con người nhưng mơ hồ với máy:

- Quickly là trong bao lâu?
- Important được xác định bằng hạng khách hàng, doanh thu hay điểm đánh giá?
- Restricted lấy từ danh sách nào và tại thời điểm nào?
- Nếu khách hàng quan trọng nhưng địa chỉ bị hạn chế thì quy tắc nào thắng?
- Ship là quyết định tạo kế hoạch hay thực sự gọi nhà vận chuyển?

DSL nên yêu cầu các khái niệm đó được định nghĩa:

~~~text
policy "priority-shipping" version 1 {
  input customer: Customer
  input destination: Destination
  input context: ShippingContext

  decide first_match {
    when customer.tier == CustomerTier.GOLD
      and not (destination.country in context.restrictedCountries)
    then approve(method = ShippingMethod.EXPRESS);

    otherwise reject(code = "DESTINATION_RESTRICTED");
  }
}
~~~

Đây vẫn là cú pháp giả định, nhưng mỗi thành phần có thể được gắn với một field, một kiểu và một quy tắc cụ thể.

Ngôn ngữ gần nghiệp vụ cần giảm khoảng cách giữa thuật ngữ domain và tên trong DSL. Nó không nên che giấu các quyết định kỹ thuật cần được công bố.

## 3. Bắt đầu từ mô hình domain, không bắt đầu từ dấu câu

Trước khi chọn ngoặc nhọn, dấu hai chấm hoặc từ khóa, hãy xác định mô hình domain:

- Các thực thể: Order, Customer, Destination, Shipment.
- Các thuộc tính: status, tier, country, weight.
- Các giá trị: PAID, GOLD, VN, EXPRESS.
- Các đại lượng: tiền, khối lượng, thời gian, khoảng cách.
- Các hành động hoặc kết quả: approve, reject, select, calculate.
- Các điều kiện: equals, greater than, belongs to, exists.
- Các nguồn dữ liệu: request input, snapshot, catalog version.

Một bảng thuật ngữ có thể được thống nhất với chuyên gia nghiệp vụ:

| Thuật ngữ nghiệp vụ | Tên trong DSL | Kiểu |
| --- | --- | --- |
| Trạng thái đơn hàng | order.status | OrderStatus |
| Hạng khách hàng | customer.tier | CustomerTier |
| Quốc gia nhận hàng | destination.country | CountryCode |
| Khối lượng kiện | order.weight | Mass |
| Tổng tiền | order.total | Money |
| Thời điểm yêu cầu | context.requestedAt | Instant |

Tên nên phản ánh khái niệm domain, không phản ánh tên cột database hoặc class nội bộ nếu những chi tiết đó không phải hợp đồng của DSL.

## 4. Chọn phạm vi DSL

Trước khi thiết kế, xác định DSL chịu trách nhiệm tới đâu:

| Phạm vi | Ví dụ | Đặc điểm |
| --- | --- | --- |
| Expression DSL | Điều kiện và phép tính | Nhỏ, dễ nhúng vào cấu hình |
| Rule DSL | Nhiều điều kiện và kết luận | Cần semantics về ưu tiên, xung đột |
| Query DSL | Lọc, join, projection | Cần mô hình dữ liệu và query planning |
| Workflow DSL | Các bước và trạng thái | Cần điều phối, lỗi và phục hồi |
| Configuration DSL | Desired state và tham số | Cần merge, default, validation |
| Policy DSL | Quyền, giới hạn, quyết định | Cần fail-safe, audit và versioning |

Không nên gộp mọi thứ vào một ngôn ngữ chỉ vì chúng đều có cú pháp khai báo. Một biểu thức boolean và một workflow có side effect có yêu cầu semantics rất khác nhau.

Giữ DSL nhỏ trong phạm vi đã chọn giúp grammar, type system, diagnostics và bảo mật dễ kiểm soát.

## 5. External DSL và embedded DSL

Có hai hướng triển khai phổ biến.

**External DSL** có cú pháp riêng, được lưu trong file hoặc gửi qua API. Nó thường cần lexer/parser, AST, validator và runtime riêng.

~~~text
policy.shipping
rules/order-policy.dsl
~~~

Ưu điểm:

- Người không viết Java vẫn có thể đọc hoặc chỉnh sửa.
- Có thể thiết kế cú pháp sát domain.
- Có thể version, lưu audit và phân tích tĩnh độc lập.

Chi phí:

- Phải xây parser và tooling.
- Phải duy trì grammar và compatibility.
- Cần thông báo lỗi và editor support tốt.

**Embedded DSL** dùng cú pháp của một ngôn ngữ chủ như Java, Kotlin hoặc Scala:

~~~java
Specification<Order> eligible =
    hasStatus(OrderStatus.PAID)
        .and(totalAtLeast(minimumTotal))
        .and(destinationIn(allowedCountries));
~~~

Embedded DSL tái sử dụng compiler, type checker và IDE của ngôn ngữ chủ. Tuy nhiên, cú pháp bị giới hạn bởi ngôn ngữ đó và có thể đòi hỏi người dùng hiểu Java/Kotlin.

Chọn external hay embedded theo người dùng, vòng đời đặc tả, yêu cầu bảo mật và chi phí vận hành.

## 6. Thiết kế từ ví dụ nghiệp vụ

Giả sử cần mô tả chính sách vận chuyển:

- Chỉ xử lý đơn đã thanh toán.
- Khối lượng kiện không vượt giới hạn của dịch vụ.
- Chỉ giao tới quốc gia được hỗ trợ.
- Nếu nhiều quy tắc phù hợp, quy tắc đầu tiên thắng.
- Nếu không có quy tắc phù hợp, từ chối với mã lý do xác định.

Một DSL minh họa:

~~~text
policy "standard-shipping" version 1 {
  input order: Order
  input destination: Destination

  decide first_match {
    when order.status == OrderStatus.PAID
      and order.weight <= 20 kg
      and destination.country in [CountryCode.VN, CountryCode.SG]
    then approve(method = ShippingMethod.STANDARD);

    otherwise reject(code = "NO_ELIGIBLE_SERVICE");
  }
}
~~~

Người đọc có thể nhận ra nghiệp vụ, nhưng engine cũng có thể phân tích cú pháp, kiểm tra kiểu và đánh giá biểu thức theo quy tắc xác định.

Các tên OrderStatus.PAID, ShippingMethod.STANDARD, Order và Destination không phải chuỗi tùy ý. Chúng phải được khai báo trong type environment hoặc catalog mà DSL tin cậy.

## 7. Grammar là hợp đồng cú pháp

Grammar xác định chuỗi token nào tạo thành chương trình hợp lệ. Một grammar nhỏ có thể viết bằng EBNF:

~~~ebnf
policy        = "policy", string, "version", integer,
                "{", inputDecl, { inputDecl }, decisionBlock, "}" ;

inputDecl     = "input", identifier, ":", typeName ;

decisionBlock = "decide", "first_match", "{",
                ruleClause, { ruleClause }, otherwiseClause,
                "}" ;

ruleClause    = "when", expression, "then", decision, ";" ;

otherwiseClause
              = "otherwise", decision, ";" ;

decision      = "approve", "(", argumentList, ")"
              | "reject", "(", argumentList, ")" ;

argumentList  = argument, { ",", argument } ;
argument      = identifier, "=", ( literal | nameRef ) ;

expression    = orExpr ;
orExpr        = andExpr, { "or", andExpr } ;
andExpr       = notExpr, { "and", notExpr } ;
notExpr       = "not", notExpr | comparison ;
comparison    = primary, [ compareOp, primary | "in", listLiteral ] ;

compareOp     = "==" | "!=" | "<" | "<=" | ">" | ">=" ;
primary       = nameRef, [ "(", [ expression, { ",", expression } ], ")" ]
              | literal
              | "(", expression, ")" ;

literal       = string | number | boolean | quantity ;
quantity      = number, unitName ;
listLiteral   = "[", [ listItem, { ",", listItem } ], "]" ;
listItem      = literal | nameRef ;
nameRef       = identifier, { ".", identifier } ;
typeName      = identifier, { ".", identifier } ;
identifier    = letter, { letter | digit | "_" } ;
unitName      = identifier ;
integer       = digit, { digit } ;
number        = [ "-" ], digit, { digit }, [ ".", digit, { digit } ] ;
boolean       = "true" | "false" ;
string        = '"', { stringChar | escape }, '"' ;
stringChar    = ? any Unicode scalar except quote, backslash, CR and LF ? ;
escape        = ? backslash followed by quote, backslash, n, r or t ? ;
letter        = ? ASCII letter A-Z or a-z ? ;
digit         = "0" | "1" | "2" | "3" | "4"
              | "5" | "6" | "7" | "8" | "9" ;
~~~

Grammar trên là ví dụ minh họa, không phải chuẩn của một DSL có sẵn. Khi triển khai, vẫn cần hoàn thiện xử lý escape string và comment ở lexer, chữ ký hàm được phép gọi, các phép toán số học và những kiểu decision bổ sung.

Grammar minh họa giới hạn identifier ở chữ cái ASCII, chữ số và dấu gạch dưới. Nếu cần tên Unicode, phải định nghĩa chuẩn hóa và quy tắc so sánh identifier thay vì để phụ thuộc locale hoặc nền tảng.

Điểm quan trọng là grammar phân biệt cấu trúc cú pháp thay vì dùng các quy tắc mơ hồ như "một dòng bất kỳ chứa điều kiện".

## 8. Grammar cần xác định token và lexical rules

Parser thường làm việc trên token do lexer tạo ra. DSL nên quy định:

- Identifier bắt đầu và kết thúc bằng ký tự nào.
- Từ khóa có phân biệt hoa thường không.
- String literal escape dấu nháy và newline ra sao.
- Number literal có dấu, phần thập phân và exponent không.
- Unit suffix được nhận diện thế nào.
- Comment dùng ký hiệu gì.
- Whitespace và newline có ý nghĩa hay chỉ dùng phân tách.
- Unicode identifier có được phép không.

Ví dụ:

~~~text
MAX_WEIGHT
maxWeight
"Customer is active"
20 kg
12.50 USD
~~~

Nếu OrderStatus.PAID là enum literal, parser cần giữ cấu trúc name reference để semantic resolver phân biệt nó với field order.status. Nếu USD là mã tiền tệ, grammar và type checker phải biết nó thuộc đơn vị tiền, không chỉ là một token string.

Không nên để lexer và parser tự suy đoán format theo locale máy chạy. DSL cấu hình thường cần format machine-readable ổn định.

## 9. Precedence và associativity

Biểu thức:

~~~text
A or B and C
~~~

cần một cách đọc duy nhất. Một lựa chọn phổ biến là:

1. Primary và phép so sánh.
2. NOT.
3. AND.
4. OR.

Khi đó:

~~~text
A or B and C
~~~

được phân tích thành:

~~~text
A or (B and C)
~~~

Grammar có thể thể hiện precedence bằng các tầng nonterminal như orExpr, andExpr và comparison. Đây là cách rõ ràng hơn việc dựa vào quy tắc parser không được công bố.

Hãy hỗ trợ dấu ngoặc để người viết thể hiện grouping:

~~~text
(A or B) and C
~~~

Với phép toán số học, cần công bố thêm precedence của nhân, chia, cộng, trừ và unary minus. Không nên giả định người dùng sẽ suy ra đúng chỉ từ ký hiệu quen thuộc.

## 10. Ngữ nghĩa cú pháp và ngữ nghĩa tĩnh

Grammar trả lời câu hỏi chuỗi có đúng cấu trúc không. Nó không bảo đảm biểu thức có ý nghĩa.

Ví dụ:

~~~text
order.weight <= "heavy"
~~~

Chuỗi này có thể hợp lệ về grammar nếu hai vế đều là primary expression, nhưng không hợp lệ về kiểu vì Mass không thể so sánh với String.

Một DSL cần ít nhất hai lớp kiểm tra:

- **Syntax validation:** token và cấu trúc có khớp grammar không?
- **Semantic/type validation:** tên có tồn tại, kiểu có tương thích, toán tử có áp dụng được và giá trị có hợp lệ không?

Các lỗi ngữ nghĩa nên được phát hiện trước khi thực thi nếu có thể. Một policy không nên được publish chỉ vì parser có thể tạo AST.

## 11. Type system làm cho ý định chính xác

Type system nên mô tả các kiểu domain, không chỉ primitive:

| Kiểu DSL | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| Boolean | Điều kiện đúng/sai | order.isPaid |
| String | Văn bản | customer.name |
| Integer | Số nguyên | item.quantity |
| Decimal | Số thập phân | order.total |
| Money | Số tiền có currency | 100 USD |
| Mass | Khối lượng có unit | 20 kg |
| Instant | Thời điểm | context.now |
| Duration | Khoảng thời gian | 30 min |
| Enum | Tập giá trị hữu hạn | OrderStatus.PAID |
| List<T> | Danh sách phần tử kiểu T | ["VN", "SG"] |
| Option<T> | Giá trị có thể vắng mặt | customer.middleName |

Type checker cần biết field nào tồn tại trên Order, Destination và các input khác. Nó cũng cần biết phép so sánh nào hợp lệ.

Ví dụ:

- Money chỉ so sánh trực tiếp khi currency tương thích.
- Mass chỉ so sánh sau khi chuẩn hóa hoặc đổi unit.
- Instant có thể so sánh với Instant.
- Instant không thể cộng với Money.
- List<CountryCode> chỉ chứa mã quốc gia hợp lệ.

## 12. Literal có đơn vị

Literal có đơn vị làm rõ đại lượng:

~~~text
20 kg
5 km
30 min
100 USD
~~~

Nếu input order.weight có kiểu Mass, phép so sánh:

~~~text
order.weight <= 20 kg
~~~

có thể hợp lệ. Nếu order.weight là Money, cùng biểu thức phải bị từ chối ở bước type checking.

Engine cần quy định:

- Đơn vị nào được hỗ trợ?
- Đơn vị chuẩn nội bộ là gì?
- Có cho phép đổi đơn vị tự động trong cùng dimension không?
- Làm tròn ở đâu?
- Đơn vị không tương thích báo lỗi nào?
- Currency conversion có được phép không và lấy tỷ giá từ đâu?

Đổi kg sang g là chuyển đổi đơn vị xác định. Đổi USD sang VND phụ thuộc tỷ giá và thời điểm, nên không thể xem là conversion hằng số.

## 13. Kiểu enum thay cho string tùy ý

Tránh dùng chuỗi tự do cho các trạng thái hữu hạn:

~~~text
order.status == "PAID"
~~~

Tốt hơn là:

~~~text
order.status == OrderStatus.PAID
~~~

OrderStatus.PAID được resolve thành một giá trị OrderStatus. Khi đó:

~~~text
order.status == CustomerTier.GOLD
~~~

bị từ chối vì GOLD thuộc CustomerTier chứ không thuộc OrderStatus.

Enum giúp phát hiện lỗi chính tả, hỗ trợ autocomplete và cho phép engine kiểm tra tương thích. Nếu domain có trạng thái mở rộng động từ hệ thống ngoài, cần một kiểu có semantics khác thay vì giả vờ đó là enum đóng.

## 14. Giá trị thiếu, null và Option

DSL phải xác định field không tồn tại, field có giá trị null và field có giá trị mặc định khác nhau thế nào.

Một cách thiết kế là dùng Option<T>:

~~~text
customer.middleName: Option<String>
~~~

Người viết phải kiểm tra trước khi lấy giá trị:

~~~text
isPresent(customer.middleName)
and customer.middleName.value == "An"
~~~

Một lựa chọn khác là hỗ trợ toán tử null-safe hoặc biểu thức exists. Dù chọn cách nào, semantics phải được công bố.

Không nên để null âm thầm chuyển thành false trong mọi phép so sánh nếu người dùng không biết điều đó. Nếu DSL muốn dùng logic ba giá trị như SQL, cần định nghĩa TRUE, FALSE và UNKNOWN cùng bảng chân trị.

## 15. Boolean semantics và short-circuit

Một DSL có thể chọn logic Boolean hai giá trị nếu dữ liệu đầu vào được validate đầy đủ trước khi đánh giá:

- AND trả true khi cả hai vế true.
- OR trả true khi ít nhất một vế true.
- NOT đảo true và false.

Nếu hỗ trợ Option hoặc UNKNOWN, semantics phải được mở rộng tường minh.

Short-circuit cũng cần được định nghĩa. Một lựa chọn:

- AND đánh giá vế trái trước; nếu false thì không cần đánh giá vế phải.
- OR đánh giá vế trái trước; nếu true thì không cần đánh giá vế phải.
- Các biểu thức phải thuần, không có side effect.

Khi biểu thức thuần và không có lỗi quan sát được, thứ tự đánh giá không làm thay đổi kết quả. Nếu có phép toán có thể lỗi, như chia cho zero, quy tắc short-circuit cần được mô tả và kiểm thử.

## 16. Chọn semantics cho rule matching

Khi nhiều rule cùng khớp, engine phải có chính sách:

| Chính sách | Hành vi |
| --- | --- |
| First match | Chọn rule đầu tiên khớp |
| Highest priority | Chọn rule có priority cao nhất |
| All matches | Trả mọi rule khớp |
| Unique match | Yêu cầu đúng một rule khớp, nếu không báo lỗi |
| Collect decisions | Kết hợp kết quả theo một phép hợp thành có định nghĩa |

Ví dụ DSL ở trên dùng first_match. Điều đó có nghĩa thứ tự khai báo là một phần semantics. Nếu hai rule cùng khớp, rule xuất hiện trước thắng.

Nếu muốn thứ tự không ảnh hưởng, hãy dùng priority số rõ ràng hoặc unique match. Không nên để engine tùy tiện chọn rule theo thứ tự hash map hoặc thứ tự load.

## 17. Cần định nghĩa hành vi khi không có rule khớp

Các lựa chọn:

- Bắt buộc có otherwise.
- Trả về NoMatch như một kết quả có kiểu.
- Dùng default decision được cấu hình.
- Báo lỗi nếu policy yêu cầu một quyết định.

Với policy bảo mật, thanh toán hoặc hạn mức, default nên fail-closed nếu không xác định được quyết định an toàn. Với hệ thống gợi ý, no-match có thể là kết quả bình thường.

Không nên tự động hiểu no-match là allow. Điều đó có thể tạo lỗ hổng khi rule mới chưa được khai báo hoặc dữ liệu đầu vào không đầy đủ.

## 18. Tách biểu thức quyết định khỏi thao tác thực thi

Một policy DSL thường nên trả kết quả hoặc command data, không thực hiện HTTP, ghi database hoặc gửi email trực tiếp trong biểu thức.

Ví dụ:

~~~text
then approve(method = STANDARD)
~~~

nên được hiểu là tạo một decision có kiểu, không phải tự gọi dịch vụ vận chuyển.

Application layer nhận decision rồi thực hiện side effect theo transaction hoặc workflow phù hợp. Cách tách này giúp:

- Phân tích policy mà không cần kết nối dịch vụ ngoài.
- Kiểm thử kết quả quyết định độc lập.
- Kiểm soát quyền và giới hạn thực thi.
- Ghi audit về input, phiên bản policy và decision.
- Thay adapter mà không đổi semantics của policy.

Nếu DSL thật sự mô tả workflow, nó cần một mô hình action, state, retry và compensation riêng; không nên trộn các action tùy ý vào expression language.

## 19. Từ source text tới thực thi

Một pipeline thường có dạng:

~~~text
DSL source
   |
   v
Lexer
   |
   v
Parser
   |
   v
Abstract Syntax Tree (AST)
   |
   v
Name resolution
   |
   v
Type checking
   |
   v
Semantic validation
   |
   v
Normalized / compiled plan
   |
   v
Evaluation with explicit input context
   |
   v
Typed decision result
~~~

Mỗi giai đoạn có trách nhiệm riêng:

- Lexer nhận diện token.
- Parser kiểm tra cấu trúc và tạo AST.
- Name resolution liên kết identifier với input, field, enum hoặc function.
- Type checker xác nhận các phép toán hợp lệ.
- Semantic validator kiểm tra điều kiện domain, rule ordering và completeness.
- Compiler tạo plan hoặc bytecode an toàn.
- Evaluator chạy plan với input snapshot và trả kết quả.

Không nên gộp tất cả vào một hàm string replacement rồi gọi eval. Cách đó làm mất khả năng kiểm tra kiểu, truy vết lỗi và giới hạn năng lực của DSL.

## 20. AST giữ cấu trúc và nguồn gốc

AST biểu diễn cấu trúc chương trình sau parsing:

~~~text
And
  |
  +-- Equal
  |     +-- Field(order.status)
  |     +-- EnumLiteral(OrderStatus.PAID)
  |
  +-- LessThanOrEqual
        +-- Field(order.weight)
        +-- QuantityLiteral(20, kg)
~~~

AST nên giữ:

- Node type.
- Child nodes.
- Resolved symbol/type.
- Source span (file, line, column, offset).
- Policy/module identity.
- Version hoặc metadata cần cho diagnostics.

Giữ source span giúp thông báo lỗi trỏ đúng biểu thức. Khi compiler chuẩn hóa hoặc tối ưu AST, source mapping giúp người dùng vẫn thấy vị trí trong file gốc.

## 21. Static validation trước khi publish

Policy không nên được triển khai nếu:

- Identifier không resolve được.
- Field không tồn tại.
- Type của hai vế không tương thích.
- Literal không parse được.
- Đơn vị không thuộc đại lượng.
- Hàm không nằm trong allowlist.
- Rule ordering không hợp lệ.
- Thiếu otherwise khi policy yêu cầu.
- Decision output không khớp contract.
- Policy có vòng tham chiếu hoặc độ phức tạp vượt giới hạn.

Validation tĩnh không thay thế runtime validation. Input thực tế vẫn có thể thiếu, sai version hoặc vi phạm constraint. Nhưng nó loại bỏ nhiều lỗi ngay khi authoring hoặc trước khi publish.

## 22. Static type checking và runtime validation

Hai lớp kiểm tra có mục đích khác nhau:

| Static check | Runtime check |
| --- | --- |
| Field có tồn tại trong schema không? | Payload có field cần thiết không? |
| Kiểu biểu thức có hợp lệ không? | Giá trị có nằm trong miền cho phép không? |
| Enum literal có được khai báo không? | Giá trị enum có thuộc version schema đang dùng không? |
| Hàm có được phép gọi không? | Hàm có thể hoàn tất trong thời gian giới hạn không? |
| Rule có decision type phù hợp không? | Input snapshot có nhất quán không? |

Ví dụ, compiler biết order.weight là Mass. Runtime vẫn phải kiểm tra giá trị cân nặng không âm và payload đã được chuẩn hóa đơn vị.

## 23. Hàm được phép trong DSL

Không nên cho phép gọi mọi method của Java object. Một DSL an toàn nên có tập hàm được đăng ký:

~~~text
contains(list, value)
startsWith(text, prefix)
isPresent(option)
daysBetween(start, end)
roundMoney(amount, currencyRule)
isBusinessDay(date, calendar)
~~~

Mỗi function cần khai báo:

- Tên và phiên bản.
- Kiểu tham số.
- Kiểu kết quả.
- Có thuần hay không.
- Chi phí hoặc giới hạn thực thi.
- Quy tắc xử lý lỗi.
- Quyền cần thiết nếu function truy cập dữ liệu.

Trong expression DSL thuần, ưu tiên chỉ đăng ký pure functions. Các hàm lấy dữ liệu ngoài hoặc tạo side effect nên nằm ở application boundary.

## 24. Không cho DSL truy cập object tùy ý

Một DSL cho phép:

~~~text
customer.getClass().getClassLoader()
~~~

hoặc gọi method tùy ý có thể vô tình mở toàn bộ runtime Java cho người viết policy.

Đó không còn là một DSL giới hạn; nó gần như là một ngôn ngữ thực thi code tổng quát. Rủi ro gồm:

- Đọc file hoặc biến môi trường.
- Gọi network.
- Tạo thread.
- Truy cập reflection.
- Vòng lặp vô hạn.
- Đọc dữ liệu ngoài tenant.
- Gọi method gây side effect.

Hãy dùng object model tường minh, allowlist field/function và evaluator giới hạn. Không expose Class, reflection, classloader, process hoặc filesystem nếu domain không cần.

## 25. Parser strategy: recursive descent, LL, PEG và parser generator

Một số cách triển khai:

| Cách | Đặc điểm | Phù hợp khi |
| --- | --- | --- |
| Recursive descent | Viết parser bằng các hàm tương ứng grammar | Grammar nhỏ, kiểm soát trực tiếp |
| LL parser | Parse từ trái sang phải, chọn production theo lookahead | Grammar có thể factor để dự đoán |
| PEG | Ordered choice, thường tránh ambiguity bằng thứ tự lựa chọn | Muốn grammar biểu đạt trực tiếp |
| Parser generator | Sinh parser từ grammar | Grammar lớn hoặc cần tooling chuẩn |

Không có lựa chọn tốt nhất cho mọi DSL. Với grammar nhỏ, recursive descent dễ debug. Với grammar phức tạp, parser generator có thể giảm lỗi thủ công và cung cấp diagnostics tốt hơn.

Nếu dùng PEG, thứ tự alternative là một phần semantics parsing. Nếu dùng grammar ambiguous, parser có thể chọn parse tree khác với mong đợi. Grammar phải được kiểm tra bằng các ví dụ ranh giới.

## 26. Error recovery và thông báo lỗi

Một DSL dùng trong vận hành cần lỗi dễ sửa:

~~~text
policy shipping.dsl:14:23
TYPE_MISMATCH

Expected: Mass
Found: Money
Expression:
  order.weight <= 20 USD

Hint:
  Use a mass unit such as kg or g.
~~~

Một thông báo tốt nên có:

- Mã lỗi ổn định.
- File và vị trí.
- Biểu thức gây lỗi.
- Kiểu mong đợi và kiểu thực tế.
- Gợi ý sửa nếu có thể xác định.
- Nguồn schema hoặc function signature liên quan.

Parser có thể dùng synchronization point như dấu chấm phẩy hoặc dấu đóng block để tiếp tục thu thập lỗi sau lỗi cú pháp đầu tiên. Error recovery giúp author nhận nhiều lỗi trong một lần validate, nhưng không nên tạo AST giả rồi cho phép publish khi parse chưa thành công.

## 27. Thiết kế từ khóa và tên field

Một số nguyên tắc:

- Từ khóa dành cho cấu trúc ngôn ngữ, không dành cho mọi khái niệm nghiệp vụ.
- Tên field nên theo domain vocabulary.
- Enum literal nên có namespace hoặc kiểu để tránh nhầm.
- Tránh từ khóa quá chung như value, data, item nếu có tên cụ thể hơn.
- Quy định rõ case sensitivity.
- Tránh để một từ vừa là keyword vừa là identifier mà không có escape rule.

Ví dụ:

~~~text
order.status == "paid"
~~~

Với enum đóng và cần kiểm tra tĩnh, nên dùng:

~~~text
order.status == OrderStatus.PAID
~~~

## 28. Cú pháp dạng từ khóa hay biểu tượng?

Hai phong cách thường gặp:

~~~text
when order.total >= 100 USD and customer.tier == CustomerTier.GOLD
~~~

và:

~~~text
order.total >= 100 USD && customer.tier == CustomerTier.GOLD
~~~

Từ khóa như and, or, not thường dễ đọc với người nghiệp vụ. Ký hiệu như &&, ||, == ngắn và quen thuộc với lập trình viên.

Grammar minh họa ở trên chọn and/or/not; ví dụ dùng && và || là một phương án cú pháp khác, cần được thêm vào grammar nếu muốn hỗ trợ.

Chọn theo người dùng chính, không theo sở thích của người thiết kế. Cần giữ nhất quán trong toàn bộ DSL; không nên hỗ trợ nhiều cách viết đồng nghĩa nếu không có nhu cầu rõ, vì mỗi cách thêm chi phí tài liệu, parser và test.

## 29. Ngữ nghĩa của số và tiền

DSL phải công bố:

- Số nguyên và decimal có giới hạn chữ số nào?
- Có hỗ trợ exponent không?
- Phép chia có scale mặc định không?
- Rounding mode là gì?
- Overflow được báo lỗi hay saturate?
- Money có bắt buộc currency không?
- Có cho phép so sánh hai currency khác nhau không?

Ví dụ:

~~~text
order.total >= 100 USD
~~~

chỉ hợp lệ nếu order.total là Money tương thích với USD. Không tự động dùng tỷ giá hiện tại nếu policy không khai báo nguồn và thời điểm rate.

Với tiền, dùng decimal arithmetic có quy tắc scale/rounding rõ. Không dùng binary floating point làm mặc định cho giá trị tài chính.

## 30. Ngữ nghĩa ngày giờ và thời điểm

Một biểu thức:

~~~text
order.createdAt >= today
~~~

có thể mơ hồ nếu today không xác định timezone và kiểu dữ liệu.

Nên dùng input context rõ:

~~~text
order.createdAt >= context.startOfBusinessDay
~~~

hoặc function có hợp đồng rõ:

~~~text
isWithinBusinessDays(order.createdAt, context.now, 3, calendar)
~~~

Clock, timezone và calendar phải được cung cấp tường minh. Không nên để evaluator tự lấy thời gian hệ thống hoặc timezone máy chạy vì cùng policy và payload có thể cho kết quả khác nhau.

## 31. Định nghĩa null và lỗi đánh giá

Một DSL có thể chọn một trong hai hướng:

**Boolean hai giá trị:** input được validate trước; field bắt buộc thiếu là input error; field tùy chọn được biểu diễn bằng Option và phải kiểm tra presence.

**Logic ba giá trị:** biểu thức có TRUE, FALSE và UNKNOWN; các toán tử có bảng chân trị công bố rõ, tương tự cách SQL xử lý NULL.

Không trộn hai mô hình một cách ngầm định. Nếu dùng UNKNOWN, rule matching cần nói UNKNOWN có được xem là không khớp hay làm toàn policy thất bại.

Cũng cần phân biệt:

- Parse error: source không đúng grammar.
- Type error: phép toán không hợp kiểu.
- Input validation error: dữ liệu runtime sai contract.
- Evaluation error: phép tính không thể hoàn tất.
- Decision rejection: kết quả nghiệp vụ từ chối hợp lệ.

Các loại này có cách xử lý và mức độ nghiêm trọng khác nhau.

## 32. Biên dịch DSL thành SQL hoặc query plan

Một DSL truy vấn có thể được dịch thành SQL, nhưng compiler phải giữ semantics:

~~~text
DSL AST
  |
  v
Type/name validation
  |
  v
Relational plan
  |
  v
SQL + bound parameters
  |
  v
Database
~~~

Không nối chuỗi input trực tiếp vào SQL:

~~~java
String sql = "SELECT * FROM orders WHERE status = '" + status + "'";
~~~

Thay vào đó, tạo SQL structure từ AST và truyền giá trị qua bind parameter:

~~~sql
SELECT *
FROM orders
WHERE status = ?
~~~

Identifier như tên bảng hoặc cột thường không thể bind bằng parameter. Nếu DSL cho phép chọn field động, compiler phải resolve field qua schema và allowlist identifier hợp lệ.

## 33. Giữ semantics giữa evaluator và SQL

Một policy có thể chạy in-memory hoặc được dịch thành SQL. Hai đường thực thi phải tương đương theo hợp đồng:

- Case sensitivity của string.
- Collation và Unicode normalization.
- NULL/UNKNOWN semantics.
- Decimal precision và rounding.
- Timezone và timestamp precision.
- So sánh enum.
- Phép toán trên list và empty collection.

Ví dụ Java String.equals và collation không phân biệt hoa thường trong database có thể cho kết quả khác nhau. Không được giả định cùng một biểu thức source luôn tương đương nếu backend có semantics khác.

Có thể giới hạn DSL vào một tập con có thể dịch chính xác, hoặc từ chối compile các expression không có phép ánh xạ tương đương.

## 34. Phiên bản DSL và tương thích

Khi grammar hoặc semantics thay đổi, cần quản lý version:

~~~text
policy "standard-shipping" version 2 {
  ...
}
~~~

Version có thể xác định:

- Grammar version.
- Type schema version.
- Function catalog version.
- Rule matching semantics.
- Default behavior.
- Serialization format của AST hoặc compiled plan.

Không nên chỉ tăng version khi cú pháp thay đổi. Thay đổi precedence, null semantics, rounding hoặc first-match thành all-match đều có thể làm kết quả khác dù source vẫn parse được.

## 35. Migration và deprecation

Khi thay đổi DSL:

1. Xác định source nào bị ảnh hưởng.
2. Cung cấp diagnostics hoặc migration tool.
3. Hỗ trợ đọc version cũ trong thời gian chuyển tiếp nếu cần.
4. Tạo version mới với semantics rõ.
5. So sánh decision của version cũ và mới trên bộ input đại diện.
6. Publish có kiểm soát.
7. Theo dõi lỗi và kết quả sau rollout.

Không nên diễn giải lại source cũ theo semantics mới mà không versioning. Điều đó làm audit khó và có thể thay đổi quyết định lịch sử.

## 36. Testing grammar

Kiểm thử cú pháp cần có:

- Ví dụ hợp lệ cho từng production.
- Ví dụ không hợp lệ cho từng token và cấu trúc.
- Precedence và grouping.
- String escape và Unicode.
- Number literal và unit suffix.
- Nested parentheses.
- Comment và whitespace.
- End-of-file ở giữa biểu thức.
- Tên keyword bị dùng như identifier.
- Error recovery tại dấu phân cách.

Golden test có thể lưu source, AST mong đợi và diagnostics mong đợi. Khi grammar thay đổi, diff AST dễ phát hiện thay đổi semantics ngoài ý muốn.

## 37. Testing semantics và type system

Ngoài parser test, cần kiểm tra:

- Mọi field hợp lệ resolve đúng kiểu.
- Unknown field bị từ chối.
- Enum literal sai type bị từ chối.
- So sánh hai unit cùng dimension được xử lý đúng.
- So sánh khác dimension bị từ chối.
- Currency mismatch không được âm thầm quy đổi.
- Missing field và Option semantics đúng.
- First-match và otherwise hoạt động như công bố.
- Type của decision output khớp contract.
- Function không nằm trong allowlist bị từ chối.

Một source parse thành công nhưng type checking thất bại vẫn là policy không hợp lệ để publish.

## 38. Property-based và differential testing

Property-based testing có thể kiểm tra invariant:

- Cùng input snapshot và cùng policy version luôn cho cùng decision.
- Đổi thứ tự source không đổi kết quả nếu semantics dùng priority duy nhất, không dùng source order làm tie-break, và priority không đổi.
- Alpha-renaming hoặc formatting không đổi semantics.
- Chuyển đổi đơn vị giữ nguyên đại lượng trong tolerance quy định.
- Không có input nào tạo decision type ngoài tập được công bố.

Differential testing hữu ích khi có hai evaluator:

1. Chạy AST evaluator trên một tập input.
2. Chạy SQL backend hoặc compiled evaluator trên cùng input.
3. So sánh kết quả.
4. Phân loại khác biệt do NULL, collation, decimal hoặc timezone.

Nếu hai backend không tương đương, compiler cần giới hạn expression hoặc báo không hỗ trợ thay vì trả kết quả khác mà không cảnh báo.

## 39. Security và giới hạn tài nguyên

DSL có thể được viết bởi người dùng nghiệp vụ, admin hoặc plugin. Cần giới hạn:

- Kích thước source.
- Độ sâu AST.
- Số lượng rule.
- Số lượng node được đánh giá.
- Thời gian thực thi.
- Số lượng phần tử collection.
- Số lần gọi function.
- Kích thước output.
- Quyền truy cập input field.

Không cho DSL tùy ý tạo thread, đọc file, gọi process hoặc truy cập network. Nếu cần function truy cập dữ liệu, expose qua capability có quyền rõ ràng, timeout và audit.

Input data cũng là dữ liệu không tin cậy. Phải validate schema, giới hạn kích thước chuỗi/list và tránh biểu thức regex có thể gây catastrophic backtracking.

## 40. Multi-tenant và quyền truy cập dữ liệu

Nếu nhiều tenant dùng chung DSL engine, input context cần được giới hạn theo tenant:

- Field nào policy được phép đọc?
- Policy thuộc tenant nào?
- Có thể tham chiếu dữ liệu tenant khác không?
- Function nào được gọi?
- Ai có quyền tạo, sửa, publish và rollback policy?
- Compiled plan được cache theo những yếu tố nào?

Không được cache compiled plan hoặc decision chỉ theo source text nếu tenant, schema version hoặc function catalog có thể khác. Cache key phải chứa identity/version của context có ảnh hưởng đến semantics.

## 41. Observability và giải thích decision

Một DSL nghiệp vụ cần trả lời vì sao policy chọn kết quả:

~~~text
Decision: APPROVE
Policy: standard-shipping
Version: 1
Matched rule: rule-1

Conditions:
  order.status == OrderStatus.PAID                        -> true
  order.weight <= 20 kg                                   -> true
  destination.country in [CountryCode.VN, CountryCode.SG] -> true

Result:
  method = ShippingMethod.STANDARD
~~~

Trace có thể lưu policy ID/version, input snapshot reference, matched rule, kết quả điều kiện và decision code. Cần tránh log dữ liệu cá nhân hoặc bí mật không cần thiết.

Giải thích decision nên dựa trên AST và evaluation trace, không phải tạo câu mô tả hậu nghiệm không gắn với phép đánh giá thật.

## 42. Quản lý policy lifecycle

Một policy thường trải qua:

~~~text
Draft
  |
  v
Parse and validate
  |
  v
Test / review
  |
  v
Approved
  |
  v
Published version
  |
  +--> Active
  |
  +--> Retired / rolled back
~~~

Draft không nên tự động ảnh hưởng production. Publish cần kiểm tra grammar, type, test, quyền và version. Rollback cần chỉ rõ version được khôi phục.

Nếu policy được chỉnh sửa bởi nhiều người, có thể cần review diff ở cả source lẫn AST/semantic diff để biết thay đổi thực sự trong điều kiện và quyết định.

## 43. Quy trình thiết kế một DSL

Một quy trình thực tế:

1. Xác định người dùng và quyết định nghiệp vụ mà DSL cần mô tả.
2. Thu thập ví dụ thật, ví dụ biên và các trường hợp mâu thuẫn.
3. Chuẩn hóa domain vocabulary và schema input.
4. Chọn external hay embedded DSL.
5. Xác định type system và đơn vị.
6. Viết grammar nhỏ cho các ví dụ đã chọn.
7. Định nghĩa precedence, evaluation order và rule matching.
8. Định nghĩa missing/null/error semantics.
9. Thiết kế AST và source mapping.
10. Xây name resolution và static validation.
11. Chỉ expose function được allowlist.
12. Xây evaluator hoặc compiler.
13. Viết parser, semantic, property và security tests.
14. Thử với người dùng domain và điều chỉnh vocabulary.
15. Version, review và publish theo lifecycle.

Không nên bắt đầu bằng một grammar lớn rồi tìm cách ép mọi yêu cầu nghiệp vụ vào đó. Grammar nên phát triển từ các ví dụ và semantics đã được thống nhất.

## 44. Một ví dụ end-to-end: policy vận chuyển

### Source

~~~text
policy "standard-shipping" version 1 {
  input order: Order
  input destination: Destination

  decide first_match {
    when order.status == OrderStatus.PAID
      and order.weight <= 20 kg
      and destination.country in [CountryCode.VN, CountryCode.SG]
    then approve(method = ShippingMethod.STANDARD);

    when order.status == OrderStatus.PAID
      and order.weight <= 5 kg
      and destination.country == CountryCode.TH
    then approve(method = ShippingMethod.ECONOMY);

    otherwise reject(code = "NO_ELIGIBLE_SERVICE");
  }
}
~~~

### Static checks

Compiler xác nhận:

- Order và Destination tồn tại trong schema catalog.
- order.status có kiểu OrderStatus.
- OrderStatus.PAID là giá trị của OrderStatus.
- order.weight có kiểu Mass.
- 20 kg và 5 kg là Mass literal.
- destination.country có kiểu CountryCode.
- Danh sách CountryCode.VN và CountryCode.SG có kiểu List<CountryCode>.
- approve trả ShippingDecision.
- reject trả cùng kiểu ShippingDecision.
- first_match có otherwise.

### Runtime input

~~~json
{
  "order": {
    "status": "PAID",
    "weight": {
      "value": "3.5",
      "unit": "kg"
    }
  },
  "destination": {
    "country": "VN"
  }
}
~~~

Adapter nhận payload cần parse status thành OrderStatus.PAID, country thành CountryCode.VN và khối lượng thành Mass trước khi đưa input đã validate vào evaluator.

### Evaluation

Rule đầu tiên khớp:

- status là OrderStatus.PAID: true.
- weight không quá 20 kg: true.
- country thuộc VN hoặc SG: true.

Engine trả:

~~~json
{
  "decision": "APPROVE",
  "method": "STANDARD",
  "policy": "standard-shipping",
  "version": 1,
  "matchedRule": 1
}
~~~

Đây là kết quả quyết định. Application layer có thể dùng nó để tạo shipment hoặc gọi carrier service theo quy trình riêng. DSL không tự tạo shipment.

## 45. Checklist review DSL

Trước khi đưa DSL vào sử dụng, hãy xác minh:

- Người dùng mục tiêu có hiểu vocabulary không?
- Mỗi thuật ngữ có định nghĩa domain rõ không?
- Grammar có xác định và không mơ hồ không?
- Precedence và grouping được công bố chưa?
- Type checker có phát hiện field và phép toán sai không?
- Unit, currency, time và rounding có semantics rõ không?
- Missing/null/UNKNOWN được xử lý thế nào?
- Rule ordering và no-match behavior có rõ không?
- Decision có tách khỏi side effect không?
- Function có allowlist và type signature không?
- AST có source span để giải thích lỗi không?
- Compiler/evaluator có giới hạn tài nguyên không?
- SQL translation có dùng bind parameters không?
- Version có bao gồm thay đổi semantics không?
- Có parser, semantic, property, differential và security tests không?
- Có lifecycle draft/review/publish/rollback không?

## Kết luận

Thiết kế DSL là thiết kế một hợp đồng giữa người mô tả nghiệp vụ và engine thực thi. Cú pháp nên dùng từ vựng quen thuộc, nhưng grammar, type system, precedence, rule matching, missing-value semantics và error behavior phải chính xác. Một chuỗi dễ đọc nhưng mơ hồ không phải là một đặc tả đáng tin cậy.

Hãy bắt đầu từ domain vocabulary và ví dụ thật, tạo grammar vừa đủ, chuyển source thành AST có type và source mapping, rồi validate trước khi thực thi. Giới hạn function và quyền truy cập, tách decision khỏi side effect, version hóa semantics và kiểm thử nhiều backend nếu cần. Khi các phần đó được xác định, DSL có thể vừa dễ đọc với chuyên gia nghiệp vụ vừa đủ chặt để engine xử lý nhất quán, an toàn và có thể giải thích.
