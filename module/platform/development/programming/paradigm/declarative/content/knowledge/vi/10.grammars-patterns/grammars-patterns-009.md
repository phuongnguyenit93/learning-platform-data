# Tách luật cú pháp khỏi ý nghĩa nghiệp vụ sau phân tích

Một ngôn ngữ khai báo thường cho phép người dùng viết quy tắc bằng cú pháp gần với ngôn ngữ nghiệp vụ: lọc đơn hàng, áp dụng mức giảm giá, mô tả ràng buộc hoặc khai báo trạng thái mong muốn. Để thực thi an toàn và nhất quán, hệ thống cần tách hai câu hỏi: **câu chữ có đúng cấu trúc ngôn ngữ không?** và **cấu trúc đó có ý nghĩa hợp lệ trong miền nghiệp vụ không?**

Ngữ pháp (grammar) quy định những chuỗi nào được xem là câu lệnh hợp lệ về mặt cú pháp. Phân tích cú pháp (parsing) chuyển chuỗi đó thành cấu trúc như cây cú pháp trừu tượng (AST). Sau đó, các bước phân tích ngữ nghĩa kiểm tra tên trường, kiểu dữ liệu, đơn vị, quyền hạn và quy tắc nghiệp vụ. Chỉ khi các bước cần thiết thành công, engine mới đánh giá quy tắc hoặc tạo kế hoạch thực thi.

Tách các lớp này giúp một DSL giữ được cú pháp ổn định trong khi mô hình nghiệp vụ có thể thay đổi; đồng thời lỗi được báo đúng chỗ. Một câu lệnh có thể viết đúng ngữ pháp nhưng vẫn vô nghĩa, ví dụ so sánh số tiền với chuỗi văn bản hoặc áp dụng mức giảm giá vượt giới hạn cho phép.

## 1. Một quy tắc có hai lớp ý nghĩa

Giả sử hệ thống bán hàng cho phép khai báo quy tắc giảm giá. Người quản trị muốn viết:

```text
rule gold_order_discount
when customer.tier == GOLD and order.total >= 1000000 VND
then discount 10%;
```

Ý định nghiệp vụ là: nếu khách hàng thuộc hạng GOLD và tổng đơn ít nhất một triệu đồng Việt Nam, hệ thống đưa ra quyết định giảm giá 10%.

Để chấp nhận quy tắc này, hệ thống cần trả lời hai nhóm câu hỏi:

| Lớp | Câu hỏi | Ví dụ |
|---|---|---|
| Cú pháp | Từ khóa, tên, toán tử và dấu kết thúc có đặt đúng vị trí không? | Có `rule`, `when`, `then`; biểu thức có `and`; hành động có phần trăm và dấu `;` |
| Ngữ nghĩa | Các thành phần có tồn tại, đúng kiểu và hợp lệ theo nghiệp vụ không? | `customer.tier` là hạng khách hàng; `GOLD` là một hạng hợp lệ; `order.total` là tiền VND; mức giảm nằm trong miền cho phép |

Parser có thể chấp nhận cấu trúc `discount 150%;` vì nó đúng hình thức theo ngữ pháp. Nhưng bộ kiểm tra ngữ nghĩa có thể từ chối vì chính sách chỉ cho phép giảm từ 0 đến 50%. Ngược lại, nếu viết thiếu `then`, parser phải báo lỗi cú pháp trước khi xét đến mức giảm.

## 2. Ngữ pháp mô tả hình dạng của câu lệnh

Ngữ pháp hình thức có thể được mô tả bằng EBNF (Extended Backus–Naur Form). Với DSL giảm giá đơn giản ở trên, một ngữ pháp minh họa là:

```ebnf
rule          = "rule", identifier,
                "when", expression,
                "then", action, ";" ;

expression    = disjunction ;
disjunction   = conjunction, { "or", conjunction } ;
conjunction   = negation, { "and", negation } ;
negation      = [ "not" ], comparison ;
comparison    = primary, [ comparator, primary ] ;

primary       = qualifiedName | literal | "(", expression, ")" ;
qualifiedName = identifier, { ".", identifier } ;

comparator    = "==" | "!=" | ">" | ">=" | "<" | "<=" ;
literal       = number, [ currencyCode ]
              | string
              | "true"
              | "false" ;

action        = "discount", number, "%" ;
identifier    = letter, { letter | digit | "_" } ;
number        = digit, { digit }, [ ".", digit, { digit } ] ;
currencyCode  = "VND" | "USD" | "EUR" ;
```

Đây là ngữ pháp rút gọn để minh họa, chưa phải đặc tả lexer/parser đầy đủ cho một sản phẩm. Một triển khai thực tế còn phải quy định khoảng trắng, comment, chuỗi escape, ký tự Unicode, cách viết số thập phân và vị trí chính xác của token.

Ngữ pháp cho phép parser nhận biết cấu trúc tổng thể:

- Một khai báo bắt đầu bằng `rule`, theo sau là tên quy tắc.
- `when` mở đầu biểu thức điều kiện.
- `then` mở đầu hành động.
- Biểu thức có thể kết hợp điều kiện bằng `and`, `or`, `not` và phép so sánh.
- Hành động `discount` nhận một giá trị phần trăm.

Ngữ pháp không cần biết `GOLD` có phải hạng khách hàng hợp lệ hay một triệu VND có đủ điều kiện khuyến mại hay không. Đó là câu hỏi thuộc bước ngữ nghĩa.

## 3. Thứ tự ưu tiên toán tử cũng thuộc ngữ pháp

Một biểu thức có thể được hiểu theo nhiều cách nếu không quy định độ ưu tiên của toán tử. Ví dụ:

```text
A or B and C
```

Thông thường, `and` có độ ưu tiên cao hơn `or`, nên biểu thức được hiểu là:

```text
A or (B and C)
```

Nếu muốn nhóm khác, người viết dùng dấu ngoặc:

```text
(A or B) and C
```

Trong EBNF phía trên, `disjunction` chứa nhiều `conjunction`, còn `conjunction` chứa nhiều `negation`. Cấu trúc tầng này thể hiện `and` được gom trước `or`. Parser vì vậy tạo AST với cấu trúc nhóm rõ ràng; evaluator không phải đoán ý định từ chuỗi ký tự ban đầu.

Ngữ pháp cũng cần quy định tính kết hợp (associativity) của toán tử, chẳng hạn phép trừ thường kết hợp trái: `a - b - c` được hiểu là `(a - b) - c`. Với toán tử so sánh chuỗi như `a < b < c`, DSL cần quyết định có cho phép viết liên tiếp hay bắt buộc viết `a < b and b < c`. Không nên để mỗi parser tự chọn cách hiểu.

## 4. Parser tạo AST, không quyết định chính sách nghiệp vụ

Sau khi lexer tách token và parser kiểm tra cấu trúc, hệ thống có thể tạo AST. Với ví dụ giảm giá, cây có dạng khái niệm:

```text
Rule(name = "gold_order_discount")
├── Condition: AND
│   ├── EQUAL
│   │   ├── Field(customer.tier)
│   │   └── Name(GOLD)
│   └── GREATER_OR_EQUAL
│       ├── Field(order.total)
│       └── Money(1000000, VND)
└── Action: Discount(10, PERCENT)
```

AST giữ cấu trúc và quan hệ giữa các thành phần. Nó không cần giữ mọi dấu ngoặc hoặc khoảng trắng ban đầu vì các chi tiết đó thường không ảnh hưởng ý nghĩa. Nếu công cụ cần hiển thị lại đoạn mã hoặc gạch chân lỗi, parser có thể lưu thêm source span (vị trí bắt đầu/kết thúc) của từng node.

Một kiểu dữ liệu Java rút gọn để minh họa AST:

```java
sealed interface Expr permits And, Or, Not, Compare, FieldRef, Literal {}
sealed interface Action permits Discount {}

enum Operator { EQ, NE, GT, GE, LT, LE }

record And(Expr left, Expr right) implements Expr {}
record Or(Expr left, Expr right) implements Expr {}
record Not(Expr operand) implements Expr {}
record Compare(Expr left, Operator operator, Expr right) implements Expr {}
record FieldRef(List<String> path) implements Expr {}
record Literal(Object value, String unit) implements Expr {}

record Rule(String name, Expr condition, Action action) {}
record Discount(BigDecimal percentage) implements Action {}
```

Đây là mô hình minh họa; mã thực tế cần định nghĩa cách biểu diễn giá trị có kiểu an toàn, kiểm tra tính hợp lệ của từng node và các constructor phù hợp. Lợi ích của AST là các bước sau có thể làm việc trên cấu trúc có kiểu thay vì phân tích chuỗi lặp đi lặp lại.

## 5. Phân tích ngữ nghĩa gồm những việc gì?

Sau khi có AST, hệ thống kiểm tra xem cấu trúc đó có thể được diễn giải trong ngữ cảnh nghiệp vụ hay không. Một số việc thường gặp:

### Phân giải tên (name resolution)

Mọi tên được tham chiếu phải được nhận diện trong môi trường hợp lệ. Ví dụ:

- `customer.tier` phải là trường được DSL công bố.
- `order.total` phải tồn tại trong mô hình dữ liệu.
- `GOLD` phải là một hạng khách hàng được định nghĩa.
- `discount` phải là một hành động được phép trong loại quy tắc này.

Nếu viết `customer.tire`, parser vẫn có thể tạo `FieldRef(customer.tire)` vì chuỗi đó đúng hình thức tên. Name resolver mới phát hiện `tire` không tồn tại trong mô hình.

### Kiểm tra kiểu (type checking)

Toán tử phải được áp dụng lên các kiểu tương thích. Ví dụ:

```text
customer.tier == GOLD
order.total >= 1000000 VND
```

Phép so sánh thứ nhất cần hai giá trị thuộc kiểu hạng khách hàng. Phép so sánh thứ hai cần hai giá trị tiền tệ có đơn vị tương thích. Biểu thức `order.total >= "one million"` có thể đúng cú pháp nhưng sai kiểu.

### Kiểm tra đơn vị và miền giá trị

Số tiền không chỉ là số thập phân; nó còn có đơn vị tiền tệ. So sánh `100 USD` với `1000000 VND` cần quy tắc chuyển đổi tỷ giá và thời điểm tỷ giá, hoặc phải bị từ chối nếu DSL không hỗ trợ quy đổi.

Mức giảm giá `150%` có thể parse thành một số phần trăm nhưng không hợp lệ nếu miền chính sách là từ 0 đến 50. Các giới hạn như vậy là điều kiện ngữ nghĩa hoặc kiểm tra nghiệp vụ, không phải cấu trúc cú pháp.

### Kiểm tra ngữ cảnh và quyền hạn

Một trường có thể tồn tại nhưng không được phép dùng trong mọi loại quy tắc. Ví dụ, DSL dành cho nhân viên chăm sóc khách hàng có thể không cho phép đọc trường nội bộ về rủi ro tín dụng. Hệ thống cần kiểm tra quyền truy cập và phạm vi dữ liệu trước khi đánh giá.

### Kiểm tra tính nhất quán giữa các quy tắc

Hai quy tắc riêng lẻ có thể hợp lệ nhưng xung đột khi cùng áp dụng. Ví dụ, một quy tắc giảm 10% và một quy tắc giảm 20% cùng khớp một đơn hàng. Hệ thống cần chính sách kết hợp: chọn ưu tiên cao nhất, cộng dồn, lấy mức lớn hơn, hay báo xung đột. Không thể để kết quả phụ thuộc vào thứ tự file hoặc thứ tự nạp nếu điều đó chưa được quy định.

## 6. Từ AST sang biểu diễn đã kiểm tra kiểu

Một kiến trúc rõ ràng thường tạo ra một biểu diễn trung gian sau khi kiểm tra ngữ nghĩa. AST ban đầu có thể chứa tên chưa được giải quyết; typed AST hoặc intermediate representation (IR) sẽ thay chúng bằng tham chiếu đã được xác định và kiểu dữ liệu cụ thể.

Ví dụ, node:

```text
Field(customer.tier)
```

có thể được chuyển thành:

```text
ResolvedField(
    entity = Customer,
    field = tier,
    type = CustomerTier
)
```

Khi đó, evaluator không cần tra cứu tên `tier` từ đầu cho mỗi đơn hàng. Nó có thể đọc trực tiếp trường đã được phân giải theo metadata đã kiểm tra. Tương tự, literal `1000000 VND` có thể được chuẩn hóa thành một giá trị Money có kiểu và đơn vị rõ ràng.

IR cũng là ranh giới tốt cho tối ưu hóa. Engine có thể chuẩn hóa biểu thức, gộp điều kiện thuần túy hoặc tạo kế hoạch truy vấn mà không thay đổi ý nghĩa. Mọi phép biến đổi phải bảo toàn ngữ nghĩa; nếu không chứng minh được điều đó, không nên áp dụng tối ưu.

## 7. Ngữ nghĩa tĩnh và ngữ nghĩa khi chạy

Có thể chia kiểm tra ngữ nghĩa thành hai nhóm lớn.

**Ngữ nghĩa tĩnh (static semantics)** có thể kiểm tra trước khi chạy quy tắc:

- Tên trường và hàm có tồn tại không?
- Các kiểu có tương thích không?
- Literal có đúng định dạng và miền giá trị không?
- Hành động có được phép trong ngữ cảnh này không?
- Quy tắc có tham chiếu đến dữ liệu hoặc phiên bản schema hợp lệ không?

**Ngữ nghĩa động (dynamic semantics)** mô tả điều xảy ra khi đánh giá quy tắc trên một trạng thái dữ liệu cụ thể:

- Nếu `customer.tier` là GOLD và tổng đơn đạt ngưỡng, điều kiện trả về true.
- Nếu trường dữ liệu không có giá trị, điều kiện xử lý theo chính sách null/unknown đã định nghĩa.
- Nếu nhiều quy tắc cùng khớp, engine áp dụng chính sách ưu tiên hoặc kết hợp.
- Hành động tạo ra quyết định hoặc yêu cầu thay đổi trạng thái theo hợp đồng runtime.

Một quy tắc có thể vượt qua kiểm tra tĩnh nhưng vẫn không khớp bản ghi nào khi chạy. Đó không phải lỗi cú pháp hay lỗi kiểu; đó là kết quả đánh giá trên dữ liệu hiện tại.

## 8. Phân biệt lỗi cú pháp, lỗi ngữ nghĩa và lỗi thực thi

Việc tách lớp cho phép thông báo lỗi chính xác hơn:

| Loại lỗi | Ví dụ | Bước phát hiện |
|---|---|---|
| Lỗi từ vựng | Ký tự `@` không thuộc token nào | Lexer |
| Lỗi cú pháp | Thiếu `then`, thiếu dấu `;`, ngoặc không cân bằng | Parser |
| Lỗi phân giải tên | `customer.tire` không tồn tại | Semantic analyzer/name resolver |
| Lỗi kiểu | So sánh Money với String | Type checker |
| Lỗi miền/nghiệp vụ | Mức giảm 150% vượt chính sách | Validator nghiệp vụ |
| Lỗi dữ liệu khi chạy | Giá trị bắt buộc bị thiếu hoặc dữ liệu không thỏa giả định runtime | Evaluator/runtime |
| Lỗi tác vụ bên ngoài | Database hoặc dịch vụ áp dụng hành động bị lỗi | Integration/execution layer |

Ví dụ, các đầu vào sau nên tạo lỗi khác nhau:

```text
rule r when customer.tier == GOLD then discount 10%;
```

Hợp lệ về cú pháp; có hợp lệ về ngữ nghĩa hay không phụ thuộc schema và chính sách.

```text
rule r when customer.tier == GOLD discount 10%;
```

Thiếu từ khóa `then`, nên lỗi cú pháp.

```text
rule r when customer.unknownField == GOLD then discount 10%;
```

Đúng hình thức nhưng lỗi phân giải tên nếu trường đó không tồn tại.

```text
rule r when order.total >= "many" then discount 10%;
```

Có thể parse thành phép so sánh hai biểu thức, nhưng lỗi kiểu nếu Money không thể so sánh với String.

Thông báo lỗi nên chỉ ra vị trí nguồn, tên trường hoặc toán tử gây lỗi và gợi ý sửa phù hợp. Không nên báo mọi trường hợp là “invalid rule” vì người dùng không biết cần sửa cú pháp, schema hay chính sách.

## 9. Ngữ nghĩa hành động và ranh giới tác dụng phụ

Một DSL có thể mô tả điều kiện và hành động. Tuy nhiên, đánh giá điều kiện và thực hiện tác dụng phụ nên được tách rõ.

Với quy tắc giảm giá, bước đánh giá có thể trả về một quyết định thuần túy:

```java
record DiscountDecision(
    boolean matched,
    BigDecimal percentage,
    String ruleId
) {}
```

Engine đọc AST đã kiểm tra kiểu, đánh giá điều kiện trên context của đơn hàng rồi tạo `DiscountDecision`. Một thành phần khác chịu trách nhiệm áp dụng quyết định vào đơn, ghi audit hoặc gửi sự kiện. Nhờ vậy, việc kiểm tra một quy tắc không vô tình ghi dữ liệu hoặc gửi thông báo.

Nếu DSL cho phép gọi hành động trực tiếp, hợp đồng phải nói rõ:

- Hành động có idempotent không?
- Khi nhiều quy tắc cùng khớp, hành động chạy một lần hay nhiều lần?
- Nếu một hành động lỗi, các hành động trước đó có được rollback không?
- Quy tắc có thể chạy lại khi dữ liệu thay đổi không?
- Có giới hạn quyền và tài nguyên của hàm được gọi không?

Đặc biệt với desired state, controller có thể đánh giá cùng một cấu hình nhiều lần. Hành động cần được thiết kế theo trạng thái đích và khả năng chạy lặp an toàn, thay vì giả định mỗi câu lệnh chỉ được thực hiện đúng một lần.

## 10. Cùng một sự tách lớp xuất hiện trong SQL, Java và cấu hình

DSL không phải nơi duy nhất có grammar và semantics. Nhiều nền tảng lập trình đều có các tầng tương tự:

| Hệ thống | Cú pháp/parse | Phân tích ngữ nghĩa và thực thi |
|---|---|---|
| SQL | Parser kiểm tra `SELECT`, `FROM`, `WHERE`, biểu thức và cấu trúc truy vấn | Binder phân giải bảng/cột, kiểm tra kiểu/quyền; planner chọn kế hoạch; database thực thi |
| Java | Lexer/parser kiểm tra cấu trúc chương trình và biểu thức | Compiler phân giải tên, kiểm tra kiểu, overload và access; JVM thực thi bytecode |
| Java Stream | Java compiler parse lambda và lời gọi API như biểu thức Java | Type checker kiểm tra generic/function types; Stream runtime thực hiện pipeline theo hợp đồng API |
| Prolog/Datalog | Parser nhận facts, rules và query theo grammar ngôn ngữ | Engine giải biến, áp dụng rules, unification hoặc fixed-point evaluation |
| Constraint model | Parser/API tạo biểu thức và ràng buộc | Model checker xác định miền/kiểu; solver lan truyền, phân nhánh và tối ưu |
| Desired-state YAML/JSON | Parser kiểm tra cấu trúc tài liệu | Schema/API validation kiểm tra trường, kiểu, quyền; controller đối soát trạng thái thực tế |

Trong SQL, một tên cột có thể đúng cú pháp nhưng không tồn tại trong bảng được tham chiếu. Trong Java, một biểu thức có thể được parse nhưng không biên dịch vì kiểu không tương thích. Trong cấu hình YAML, tài liệu có thể parse thành map nhưng bị API từ chối vì trường sai kiểu hoặc giá trị không được hỗ trợ. Cả ba đều cho thấy parse thành công chưa đồng nghĩa với chương trình hay cấu hình có ý nghĩa hợp lệ.

## 11. Không để parser trở thành nơi chứa chính sách

Một thiết kế dễ bảo trì giữ grammar nhỏ và ổn định, còn quy tắc nghiệp vụ được đặt trong semantic analyzer, schema hoặc policy engine phù hợp.

Ví dụ, không nên tạo một grammar riêng cho từng hạng khách hàng:

```ebnf
goldRule = "gold_customer_rule", ... ;
silverRule = "silver_customer_rule", ... ;
```

Thay vào đó, grammar chỉ cần hiểu tên và biểu thức:

```ebnf
comparison = qualifiedName, comparator, value ;
```

Semantic analyzer xác định `customer.tier` có kiểu `CustomerTier` và `GOLD` là một giá trị enum hợp lệ. Khi doanh nghiệp thêm hạng PLATINUM, hệ thống có thể cập nhật schema hoặc dữ liệu enum mà không cần sửa grammar hay parser.

Tương tự, mức giảm tối đa 50% nên nằm trong policy cấu hình hoặc validator miền, thay vì nhúng hằng số đó vào grammar. Nhờ vậy, thay đổi chính sách không buộc phải phát hành parser mới.

Tuy nhiên, nếu nghiệp vụ thực sự thêm một cấu trúc ngôn ngữ mới, chẳng hạn biểu thức `within business_hours`, đó là thay đổi grammar và có thể cần nâng phiên bản DSL. Cần phân biệt thay đổi cú pháp với thay đổi giá trị hoặc quy tắc của miền.

## 12. Kiểm thử riêng từng tầng

Kiểm thử DSL nên bao phủ lexer, parser, AST, semantic analyzer và evaluator. Nếu chỉ kiểm thử kết quả cuối, rất khó biết lỗi nằm ở grammar, schema hay logic nghiệp vụ.

| Tầng | Kiểm thử thành công | Kiểm thử thất bại |
|---|---|---|
| Lexer | Nhận diện keyword, identifier, số, đơn vị tiền, chuỗi | Ký tự lạ, chuỗi chưa đóng, số sai định dạng |
| Parser | Câu lệnh đúng grammar tạo AST mong đợi | Thiếu keyword, sai thứ tự, ngoặc/dấu kết thúc sai |
| AST | Đúng thứ tự ưu tiên `and`/`or`, đúng cấu trúc node | Không tạo node sai hoặc mất nhóm ngoặc |
| Name resolution | Trường và enum có trong schema | Trường không tồn tại, tên mơ hồ |
| Type checking | Money so với Money, enum so với enum | Money so với String, Boolean dùng như số |
| Business validation | Mức giảm trong giới hạn, action được phép | Phần trăm vượt mức, action không được cấp quyền |
| Evaluation | Context thỏa điều kiện tạo quyết định đúng | Context không thỏa, dữ liệu null theo chính sách |
| Integration | Quyết định được áp dụng và audit đúng | Lỗi dịch vụ, retry, rollback hoặc chạy lặp |

Một số kỹ thuật kiểm thử hữu ích:

- **Golden tests:** lưu đầu vào và AST/diagnostic mong đợi để phát hiện thay đổi parser.
- **Property-based tests:** sinh biểu thức và xác nhận parser/evaluator giữ các tính chất đã định nghĩa.
- **Round-trip tests:** parse rồi pretty-print, sau đó parse lại và so sánh AST chuẩn hóa.
- **Differential tests:** đánh giá cùng một biểu thức bằng interpreter và backend SQL nếu hai backend cùng hỗ trợ một tập ngữ nghĩa.
- **Boundary tests:** thử đúng ngưỡng, thấp hơn một đơn vị, cao hơn một đơn vị và giá trị null.
- **Negative tests:** xác nhận lỗi được báo ở đúng tầng và có source location hữu ích.

## 13. Bảo mật khi nhận quy tắc từ người dùng

Một DSL cho phép người dùng khai báo quy tắc vẫn là một bề mặt đầu vào cần bảo vệ. Không nên chuyển chuỗi người dùng thành mã Java rồi gọi `eval` hoặc biên dịch và chạy mã tùy ý. Parser chỉ nên nhận những cấu trúc được grammar cho phép; semantic analyzer chỉ nên phân giải các trường và hàm nằm trong allowlist.

Các biện pháp nên cân nhắc:

- Giới hạn độ dài tài liệu, độ sâu AST và số node để tránh đầu vào gây cạn tài nguyên.
- Giới hạn số lần gọi hàm, độ phức tạp truy vấn và thời gian đánh giá.
- Không cho phép truy cập reflection, filesystem, network hoặc API nội bộ nếu DSL không cần.
- Thực hiện authorization trên từng trường và hành động, không chỉ kiểm tra lúc đăng nhập.
- Dùng parameter binding khi chuyển điều kiện sang SQL; không ghép chuỗi đầu vào vào câu truy vấn.
- Ghi lại phiên bản quy tắc, người sửa, thời điểm hiệu lực và kết quả kiểm tra.

Một quy tắc parse và type-check thành công vẫn có thể không được phép chạy trong một tenant hoặc vai trò cụ thể. Authorization là một phần của ngữ nghĩa thực thi và phải được kiểm tra ở ngữ cảnh thích hợp.

## 14. Tiến hóa grammar và tương thích quy tắc cũ

DSL thường sống lâu hơn một phiên bản ứng dụng. Khi grammar thay đổi, các quy tắc cũ có thể không còn parse được hoặc có thể được hiểu theo cách khác. Một số nguyên tắc giúp giảm rủi ro:

1. Phiên bản hóa ngôn ngữ hoặc schema nếu có thay đổi không tương thích.
2. Tránh thay đổi độ ưu tiên toán tử âm thầm.
3. Giữ parser có thể báo cảnh báo cho cú pháp sắp bị loại bỏ trước khi từ chối.
4. Lưu AST/IR hoặc bản quy tắc có version khi cần tái lập kết quả lịch sử.
5. Chạy bộ kiểm thử trên toàn bộ quy tắc hiện có trước khi phát hành grammar mới.
6. Tách policy data khỏi grammar để thay đổi giới hạn nghiệp vụ không đòi hỏi parser mới.

Nếu một quy tắc được đánh giá lại nhiều tháng sau, hệ thống cần biết phiên bản grammar, schema và policy nào đã tạo ra quyết định cũ. Nếu không lưu các phiên bản liên quan, cùng một chuỗi văn bản có thể cho kết quả khác sau khi mô hình dữ liệu hoặc chính sách thay đổi.

## 15. Quy trình từ văn bản đến quyết định

Có thể tóm tắt các tầng xử lý như sau:

```text
Văn bản DSL
    |
    v
Lexer: nhận diện token
    |
    v
Parser: kiểm tra grammar và tạo AST
    |
    v
Semantic analysis
  - resolve tên
  - kiểm tra kiểu và đơn vị
  - kiểm tra miền và quyền
  - kiểm tra xung đột quy tắc
    |
    v
Typed AST / IR
    |
    v
Evaluator hoặc query planner
    |
    v
Quyết định / kết quả
    |
    v
Tầng tác dụng phụ được kiểm soát
```

Không phải hệ thống nào cũng có đúng từng module riêng như sơ đồ. Một compiler hoặc framework có thể gộp một số bước. Điều quan trọng là các trách nhiệm vẫn phân biệt được: grammar định nghĩa hình dạng, semantic analysis xác nhận ý nghĩa, engine đánh giá hoặc lập kế hoạch, còn tầng tác dụng phụ thực hiện hành động được cho phép.

## 16. Cách quyết định một thay đổi thuộc grammar hay semantics

Khi có yêu cầu mới, hãy hỏi:

1. Người dùng cần một cấu trúc câu lệnh mới hay chỉ thêm một trường/giá trị nghiệp vụ?
2. Token, toán tử, thứ tự thành phần hoặc cách nhóm biểu thức có thay đổi không?
3. Cấu trúc hiện tại đã biểu diễn được yêu cầu nhưng cần kiểm tra thêm kiểu, quyền hoặc giới hạn không?
4. Quy tắc mới áp dụng tĩnh cho mọi tài liệu hay chỉ phụ thuộc dữ liệu lúc chạy?
5. Thay đổi có thể làm quy tắc cũ được hiểu khác đi không?
6. Có cần nâng phiên bản DSL hoặc schema không?

Ví dụ, thêm hạng khách hàng `PLATINUM` thường là thay đổi miền giá trị và dữ liệu enum; grammar vẫn có thể giữ nguyên. Thêm toán tử `matches` hoặc cú pháp nhóm mới là thay đổi grammar và cần parser hỗ trợ. Giới hạn giảm giá từ 50% xuống 40% là thay đổi policy; không nên sửa grammar chỉ vì giới hạn số học thay đổi.

Tách luật cú pháp khỏi ý nghĩa nghiệp vụ giúp DSL dễ phát triển và dễ kiểm soát. Parser trả lời câu hỏi “cấu trúc này có đúng ngôn ngữ không?”, semantic analyzer trả lời “cấu trúc này có hợp lệ trong mô hình và chính sách hiện tại không?”, còn engine trả lời “khi áp dụng lên dữ liệu này thì kết quả là gì?”. Giữ ba câu hỏi riêng biệt giúp thông báo lỗi rõ ràng, kiểm thử theo tầng, tối ưu an toàn và thay đổi nghiệp vụ mà không phải viết lại ngôn ngữ mỗi lần.
