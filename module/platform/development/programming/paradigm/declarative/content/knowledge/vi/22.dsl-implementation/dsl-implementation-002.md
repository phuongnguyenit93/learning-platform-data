# Tách cây cú pháp khỏi mô hình ngữ nghĩa của miền

Khi xây dựng một DSL (Domain-Specific Language), parser cần biến văn bản thành một cấu trúc mà chương trình có thể xử lý. Nhưng cấu trúc phản ánh cách người viết gõ câu lệnh chưa chắc đã là mô hình tốt để biểu diễn nghiệp vụ. Một cây cú pháp có thể chứa dấu ngoặc, từ khóa, tên biến và thứ tự token; ứng dụng lại cần biết đó là chính sách giảm giá, điều kiện áp dụng, mức giảm và giới hạn đơn hàng.

Vì vậy, một kiến trúc DSL thường tách hai biểu diễn:

- **Cây cú pháp trừu tượng (Abstract Syntax Tree - AST):** biểu diễn cấu trúc của chương trình theo grammar sau khi bỏ qua chi tiết cú pháp không cần thiết.
- **Mô hình ngữ nghĩa của miền (domain semantic model hoặc domain model):** biểu diễn ý nghĩa nghiệp vụ mà ứng dụng cần hiểu, kiểm tra, tối ưu hoặc thực thi.

AST trả lời câu hỏi “người viết đã mô tả biểu thức nào theo cú pháp DSL?”. Mô hình miền trả lời “biểu thức đó có nghĩa gì trong nghiệp vụ?”. Tách hai lớp giúp thay đổi cú pháp mà không buộc toàn bộ logic nghiệp vụ phải thay đổi theo.

Bài học đặt trong phạm vi lập trình khai báo: người dùng mô tả điều kiện hoặc chính sách mong muốn, còn engine phân tích và quyết định cách đánh giá. Ta dùng một DSL giảm giá đơn hàng xuyên suốt để thấy ranh giới giữa cú pháp và ngữ nghĩa.

## 1. Vì sao không nên dùng cây cú pháp làm mô hình nghiệp vụ?

Giả sử người dùng viết:

~~~text
discount when customer.isMember and order.total >= VND(500000)
    rate 10 percent
    limit VND(100000)
~~~

Parser có thể tạo ra một cây gồm:

- Một node khai báo discount.
- Một node điều kiện when.
- Một node AND.
- Hai node tham chiếu thuộc tính.
- Một node so sánh lớn hơn hoặc bằng.
- Một node literal tiền tệ.
- Một node rate.
- Một node limit.

Đó là cấu trúc phù hợp để phản ánh grammar. Nhưng dịch vụ bán hàng cần biết những khái niệm cụ thể hơn:

- Đây là chính sách giảm giá có điều kiện.
- Đối tượng áp dụng là khách hàng thành viên.
- Giá trị đơn hàng tối thiểu là 500.000 VND.
- Tỷ lệ giảm là 10%.
- Số tiền giảm tối đa là 100.000 VND.

Nếu logic tính giá phải duyệt các node cú pháp như WhenNode, AndNode hay LiteralNode, nghiệp vụ sẽ phụ thuộc trực tiếp vào parser. Khi grammar thay đổi, nhiều thành phần ứng dụng có thể phải sửa.

### 1.1. Hai lớp giải quyết hai vấn đề khác nhau

| Tiêu chí | AST | Mô hình ngữ nghĩa của miền |
|---|---|---|
| Mục tiêu | Biểu diễn cấu trúc chương trình | Biểu diễn khái niệm nghiệp vụ |
| Phụ thuộc | Grammar và cú pháp DSL | Quy tắc và khái niệm của miền |
| Thành phần | Node, toán tử, literal, tham chiếu | Policy, điều kiện, giá trị miền, hành động được phép |
| Ví dụ | AndExpression, CompareExpression | MemberOrderDiscount |
| Người dùng chính | Parser, validator cú pháp, semantic analyzer | Domain service, evaluator, optimizer nghiệp vụ |
| Thay đổi thường gặp | Cú pháp, dấu phân cách, từ khóa | Chính sách, giới hạn, quy tắc nghiệp vụ |

AST có thể giữ lại thông tin nguồn để báo lỗi. Mô hình miền có thể bỏ các chi tiết cú pháp và tập trung vào ý nghĩa đã được xác định.

### 1.2. AST không phải lúc nào cũng cần một mô hình trung gian

Với DSL nhỏ, AST có thể đã đủ gần với khái niệm miền. Ví dụ một DSL chỉ biểu diễn biểu thức số học thuần có thể dùng trực tiếp cây biểu thức làm đầu vào cho evaluator.

Tuy nhiên, khi ứng dụng có quy tắc nghiệp vụ, nhiều cú pháp tương đương, nhiều nguồn đầu vào hoặc nhiều engine thực thi, một mô hình ngữ nghĩa riêng thường có giá trị. Không nên tạo lớp trung gian chỉ để tăng số lượng class; cần có ranh giới thực sự về trách nhiệm và vòng đời.

## 2. Vị trí của AST và domain model trong pipeline

Một pipeline triển khai DSL thường có các bước:

~~~text
Văn bản DSL
    |
    v
Lexer / Tokenizer
    |
    v
Parser
    |
    v
Concrete Syntax Tree (tùy chọn)
    |
    v
Abstract Syntax Tree
    |
    v
Semantic Analysis
    |
    v
Domain Semantic Model
    |
    v
Validation / Planning / Optimization
    |
    v
Evaluator hoặc Runtime
~~~

Không phải implementation nào cũng cần lưu Concrete Syntax Tree (CST). Parser có thể tạo AST trực tiếp. Sơ đồ thể hiện ranh giới khái niệm:

- Lexer nhận diện token như identifier, keyword, literal và toán tử.
- Parser kiểm tra token có khớp grammar và tạo cấu trúc cú pháp.
- AST giữ các thành phần cần cho phân tích tiếp theo.
- Semantic analysis giải quyết tên, kiểu, tham chiếu và ý nghĩa của biểu thức.
- Domain model biểu diễn chính sách hoặc quy tắc miền đã được phân tích.
- Validator kiểm tra invariant nghiệp vụ; planner hoặc optimizer chuẩn bị cách đánh giá.
- Runtime đánh giá mô hình theo dữ liệu và context của một invocation.

Điểm quan trọng là parser không nên tự quyết định mọi ý nghĩa nghiệp vụ. Parser xác định cấu trúc hợp lệ; semantic analyzer diễn giải cấu trúc đó trong một môi trường miền cụ thể.

## 3. Concrete Syntax Tree và Abstract Syntax Tree

Concrete Syntax Tree (CST) thường phản ánh đầy đủ cấu trúc grammar hơn AST. Nó có thể chứa node cho dấu ngoặc, dấu phẩy, từ khóa và các thành phần phụ trợ. AST thường bỏ các chi tiết chỉ phục vụ việc viết cú pháp.

Ví dụ biểu thức:

~~~text
(order.total >= VND(500000)) and customer.isMember
~~~

CST có thể giữ node cho dấu ngoặc mở, dấu ngoặc đóng và từ khóa and. AST có thể rút gọn thành:

~~~text
And
├── GreaterThanOrEqual
│   ├── Property(order, total)
│   └── MoneyLiteral(500000, VND)
└── Property(customer, isMember)
~~~

AST vẫn giữ cấu trúc cần để phân tích biểu thức nhưng không nhất thiết giữ mọi token.

### 3.1. Khi nào cần CST?

CST hữu ích khi công cụ cần:

- Format lại DSL nhưng giữ phong cách trình bày.
- Tạo syntax highlighting và editor hỗ trợ sửa mã.
- Refactor cú pháp mà phải giữ comment hoặc vị trí dấu ngoặc.
- Sinh lại văn bản gần giống nguyên bản.
- Báo lỗi chính xác tại token hoặc khoảng văn bản.

Nếu DSL chỉ được nạp một lần để đánh giá chính sách, AST có thể đủ. Nếu cần editor, formatter hoặc refactoring, giữ CST hoặc token stream sẽ hữu ích.

### 3.2. AST nên phản ánh cấu trúc, không nhét nghiệp vụ vào tên node

Một AST có thể có các node tổng quát:

~~~text
Expression
├── BinaryExpression(operator, left, right)
├── UnaryExpression(operator, operand)
├── PropertyAccess(target, property)
├── FunctionCall(name, arguments)
├── Identifier(name)
└── Literal(value)
~~~

Hoặc dùng các node chuyên biệt:

~~~text
AndExpression(left, right)
GreaterThanOrEqual(left, right)
PropertyReference(path)
MoneyLiteral(amount, currency)
~~~

Chọn cách nào tùy grammar và nhu cầu phân tích. AST nên làm rõ cấu trúc biểu thức, trong khi ý nghĩa như “đơn hàng đủ điều kiện giảm giá thành viên” nên nằm trong domain model sau semantic analysis.

## 4. Ví dụ AST cho một chính sách giảm giá

DSL minh họa:

~~~text
discount MemberDiscount {
    when customer.isMember
         and order.total >= VND(500000)

    rate 10 percent
    limit VND(100000)
}
~~~

Parser có thể tạo AST như sau:

~~~text
DiscountDeclaration
├── name: MemberDiscount
├── condition: AndExpression
│   ├── PropertyAccess
│   │   ├── target: Identifier(customer)
│   │   └── property: isMember
│   └── GreaterThanOrEqual
│       ├── PropertyAccess
│       │   ├── target: Identifier(order)
│       │   └── property: total
│       └── MoneyLiteral
│           ├── amount: 500000
│           └── currency: VND
├── rate: PercentageLiteral(10)
└── limit: MoneyLiteral(100000, VND)
~~~

AST này chưa chứng minh rằng:

- customer là đối tượng có trong context.
- customer.isMember có kiểu Boolean.
- order.total có kiểu Money.
- currency của literal tương thích với tiền tệ của order.
- rate nằm trong miền nghiệp vụ cho phép.
- limit không âm và có đơn vị phù hợp.

Những kiểm tra đó thuộc semantic analysis và domain validation.

## 5. Mô hình ngữ nghĩa của miền

Mô hình ngữ nghĩa của miền biểu diễn những khái niệm mà ứng dụng thực sự cần. Với ví dụ giảm giá, mô hình có thể gồm:

- DiscountPolicy: một chính sách giảm giá.
- EligibilityCondition: điều kiện để chính sách áp dụng.
- CustomerMembershipCondition: yêu cầu khách hàng là thành viên.
- MinimumOrderAmount: ngưỡng tổng tiền đơn hàng.
- PercentageRate: tỷ lệ giảm.
- MaximumDiscount: số tiền giảm tối đa.
- Currency: loại tiền tệ.

Mô hình có thể được biểu diễn bằng kiểu dữ liệu độc lập với parser:

~~~java
import java.math.BigDecimal;
import java.util.Currency;
import java.util.List;

record DiscountPolicy(
    String id,
    EligibilityCondition eligibility,
    Percentage rate,
    Money maximumDiscount
) {}

sealed interface EligibilityCondition
    permits MemberOnly, MinimumOrderAmount, AllOf {}

record MemberOnly() implements EligibilityCondition {}

record MinimumOrderAmount(Money amount)
    implements EligibilityCondition {}

record AllOf(List<EligibilityCondition> conditions)
    implements EligibilityCondition {}

record Money(BigDecimal amount, Currency currency) {}

record Percentage(BigDecimal value) {}
~~~

Ví dụ dùng record và sealed interface, có từ Java 17. Các kiểu này minh họa cấu trúc domain model; trong dự án thực tế cần bổ sung kiểm tra invariant, constructor hoặc factory phù hợp.

Percentage cần có quy ước biểu diễn thống nhất. Ví dụ, có thể chuẩn hóa 10 percent thành giá trị thập phân 0.10; khi đó phép nhân Money với Percentage dùng trực tiếp giá trị này. Money cũng cần quy định scale, rounding mode và cách từ chối hoặc chuyển đổi currency khác nhau. Không nên để các chi tiết này tùy thuộc từng evaluator.

### 5.1. Mô hình miền dùng ngôn ngữ nghiệp vụ

Domain model nên sử dụng tên có ý nghĩa trong lĩnh vực:

- MinimumOrderAmount thay vì GreaterThanOrEqualNode.
- MaximumDiscount thay vì LimitLiteral.
- MemberOnly thay vì PropertyAccess(customer, isMember).

Tên nghiệp vụ giúp domain service không cần biết người dùng đã viết cú pháp như thế nào.

### 5.2. Mô hình miền không phải bản sao AST

Nếu domain model chỉ đổi tên AST node nhưng vẫn giữ identifier, token và cấu trúc cú pháp, việc tách lớp chưa tạo nhiều giá trị.

Ví dụ, một model chỉ có:

~~~text
DomainAndNode
DomainPropertyAccessNode
DomainMoneyLiteralNode
~~~

vẫn đang phản ánh grammar. Một model miền tốt hơn diễn đạt ý nghĩa:

~~~text
MemberOnly
MinimumOrderAmount(VND(500000))
PercentageRate(0.10)
MaximumDiscount(VND(100000))
~~~

Mô hình miền có thể chuẩn hóa nhiều cách viết thành cùng một biểu diễn.

## 6. Semantic analysis: từ cấu trúc đến ý nghĩa

Semantic analysis diễn giải AST dựa trên symbol table, type environment, module imports và quy tắc miền.

Với AST của MemberDiscount, bước này có thể:

1. Phân giải tên MemberDiscount và kiểm tra trùng tên.
2. Xác định customer và order có trong context của policy.
3. Kiểm tra customer.isMember trả về Boolean.
4. Kiểm tra order.total có kiểu Money.
5. Kiểm tra VND(500000) có cùng currency hoặc có quy tắc chuyển đổi hợp lệ.
6. Xác minh rate là Percentage và nằm trong miền cho phép.
7. Xác minh maximumDiscount là Money không âm.
8. Tạo DiscountPolicy và EligibilityCondition.

Nếu một bước thất bại, không nên tạo domain model có vẻ hợp lệ nhưng chứa binding chưa giải quyết. Có thể trả về tập diagnostics và chỉ tạo mô hình khi các lỗi nghiêm trọng đã được xử lý.

### 6.1. Phân biệt lỗi cú pháp và lỗi ngữ nghĩa

| Loại lỗi | Ví dụ | Giai đoạn phát hiện |
|---|---|---|
| Syntax error | Thiếu dấu ngoặc hoặc từ khóa | Parser |
| Unresolved reference | Không có binding customer | Name resolution |
| Type error | So sánh Money với Region | Type checking |
| Domain validation error | Tỷ lệ giảm vượt giới hạn chính sách | Domain validation |
| Runtime data error | Context thiếu dữ liệu khách hàng tại thời điểm chạy | Runtime |

Phân loại đúng giúp thông báo lỗi chỉ ra nguyên nhân và giai đoạn xử lý.

### 6.2. Semantic model có thể chứa kiểu đã phân giải

AST thường giữ tên như Identifier("customer"). Sau semantic analysis, tham chiếu có thể được thay bằng symbol hoặc binding đã phân giải:

~~~text
Unresolved AST:
    Identifier("customer").isMember

Resolved expression:
    ReadProperty(
        symbol = ContextSymbol<Customer>(customer),
        property = Customer.isMember
    )
~~~

Mô hình miền cuối cùng có thể chuyển tiếp thành MemberOnly mà không giữ đường dẫn cú pháp.

Ví dụ, node AND trong AST được ánh xạ thành AllOf chứa hai điều kiện miền: MemberOnly và MinimumOrderAmount(Money(VND, 500000)). Việc chuyển đổi này gom chi tiết truy cập thuộc tính customer.isMember thành khái niệm thành viên, đồng thời chuyển phép so sánh order.total với literal thành ràng buộc ngưỡng đơn hàng.

## 7. Chuyển đổi AST sang domain model

Một mapper hoặc semantic analyzer chịu trách nhiệm chuyển AST thành domain model. Nó không nên chỉ sao chép node; nó phải xác minh và diễn giải ngữ nghĩa.

Ví dụ giả định:

~~~java
DiscountPolicy toDomain(DiscountDeclarationAst ast,
                        SemanticContext context) {
    EligibilityCondition eligibility =
        mapCondition(ast.condition(), context);

    Percentage rate =
        mapPercentage(ast.rate(), context);

    Money maximum =
        mapMoney(ast.limit(), context);

    validateDiscountRate(rate);
    validateMaximumDiscount(maximum);

    return new DiscountPolicy(
        ast.name(),
        eligibility,
        rate,
        maximum
    );
}
~~~

Đây là pseudocode Java để thể hiện trách nhiệm. Các hàm mapCondition, mapPercentage và mapMoney cần phân giải tên, kiểu và giá trị theo quy tắc DSL.

### 7.1. Không để domain model phụ thuộc parser

Domain model không nên import package parser hoặc giữ tham chiếu đến lớp AST. Chiều phụ thuộc nên đi từ lớp triển khai DSL vào miền:

~~~text
Parser / AST
      |
      v
Semantic Analyzer / Mapper
      |
      v
Domain Model
      |
      v
Domain Evaluator
~~~

Ứng dụng miền có thể sử dụng domain model mà không cần khởi tạo parser. Điều này giúp test nghiệp vụ độc lập và cho phép tạo policy từ API, database hoặc công cụ quản trị khác.

### 7.2. Mapper cần báo lỗi có ngữ cảnh

Nếu AST chứa literal VND nhưng dữ liệu đơn hàng dùng USD, mapper không nên chỉ ném một lỗi chung. Nó cần báo:

- Vị trí nguồn của literal.
- Kiểu hoặc currency mong đợi.
- Giá trị nhận được.
- Quy tắc chuyển đổi được hỗ trợ hay không.

Nhờ đó người viết DSL có thể sửa đúng biểu thức.

## 8. Source location và diagnostics

Khi AST được chuyển thành domain model, một số chi tiết cú pháp sẽ bị loại bỏ. Nhưng hệ thống vẫn cần chỉ ra lỗi ở vị trí trong file DSL.

Có thể giữ metadata nguồn riêng:

~~~java
record SourceSpan(
    int startLine,
    int startColumn,
    int endLine,
    int endColumn
) {}

record Located<T>(
    T value,
    SourceSpan source
) {}
~~~

AST node có thể mang SourceSpan. Khi mapper tạo domain model, diagnostics hoặc mapping table giữ liên hệ giữa phần tử miền và vị trí nguồn.

Không nhất thiết phải đưa SourceSpan vào mọi domain object. Có thể dùng một SemanticArtifact chứa domain model cùng source map:

~~~text
SemanticArtifact
    domainModel
    sourceMap
    diagnostics
    sourceVersion
~~~

Domain evaluator chỉ cần domainModel. Editor hoặc công cụ quản trị dùng sourceMap để highlight quy tắc gây ra kết quả.

### 8.1. Diagnostic nên có mã và mức độ

Một diagnostic hữu ích thường có:

- Mã lỗi ổn định.
- Severity: error, warning hoặc info.
- Thông điệp dễ hiểu.
- Source span.
- Gợi ý sửa nếu có thể.
- Liên kết đến quy tắc hoặc symbol liên quan.

Mã lỗi ổn định giúp IDE, CI và công cụ phân tích tự động xử lý mà không phải phân tích chuỗi thông báo.

### 8.2. Lỗi tổng hợp và phục hồi parser

Parser có thể cố gắng phục hồi sau lỗi để báo nhiều lỗi cú pháp trong một lần. Tuy nhiên, AST được tạo sau phục hồi có thể chứa ErrorNode hoặc phần chưa hoàn chỉnh.

Semantic analyzer phải biết cách xử lý node lỗi: bỏ qua phần phụ thuộc, tạo diagnostic bổ sung có kiểm soát hoặc dừng chuyển đổi. Không nên biến node lỗi thành giá trị mặc định trong domain model.

## 9. Chuẩn hóa và biểu diễn tương đương

Hai cách viết có thể mang cùng ý nghĩa:

~~~text
order.total >= VND(500000)
~~~

và:

~~~text
VND(500000) <= order.total
~~~

Parser tạo AST khác nhau về thứ tự toán hạng. Semantic analyzer có thể chuẩn hóa cả hai thành cùng một điều kiện miền:

~~~text
MinimumOrderAmount(VND(500000))
~~~

Chuẩn hóa giúp:

- Giảm số dạng biểu diễn mà evaluator phải hỗ trợ.
- So sánh hoặc cache policy theo ngữ nghĩa.
- Phát hiện quy tắc trùng lặp.
- Sinh mô tả chính sách nhất quán.
- Tối ưu các điều kiện tương đương.

### 9.1. Chỉ chuẩn hóa khi phép biến đổi bảo toàn ngữ nghĩa

Không phải biểu thức nào cũng có thể đổi thứ tự tùy ý. Ví dụ, phép so sánh với null, giá trị unknown, phép chia có thể lỗi hoặc hàm có tác dụng phụ có thể khiến phép biến đổi đại số thay đổi kết quả.

Một semantic model nên xác định rõ:

- Phép toán có tính giao hoán hay không.
- Phép toán có tính kết hợp hay không.
- Giá trị thiếu được xử lý thế nào.
- Có bảo đảm biểu thức thuần hay không.
- Độ chính xác số học và quy tắc làm tròn.

Chỉ áp dụng canonicalization khi có chứng minh hoặc hợp đồng ngữ nghĩa phù hợp.

## 10. Domain model và các nguồn đầu vào khác nhau

Một lợi ích lớn của việc tách domain model là cùng một mô hình có thể được tạo từ nhiều nguồn:

~~~text
DSL Text --------> Parser -----------+
                                     |
Admin API ---------------------------+--> Domain Model
                                     |
Database Policy Records -------------+
                                     |
Programmatic Builder ----------------+
~~~

Ví dụ, một trang quản trị có thể tạo DiscountPolicy qua form. Một dịch vụ khác có thể gọi API để gửi cấu hình. DSL text cũng có thể được biên dịch thành cùng DiscountPolicy.

Nếu domain model độc lập với parser, evaluator không cần biết chính sách đến từ DSL hay API.

### 10.1. Domain model làm hợp đồng chung

Domain model có thể trở thành hợp đồng nội bộ giữa:

- Công cụ biên tập policy.
- Bộ lưu trữ và versioning.
- Bộ kiểm tra nghiệp vụ.
- Evaluator.
- Bộ tối ưu.
- API giải thích kết quả.

Điều này giảm sự phụ thuộc vào grammar và cho phép mỗi thành phần tiến hóa riêng.

### 10.2. Không biến domain model thành DTO tùy tiện

Một tập field không có invariant chưa chắc đã là domain model. Nếu DiscountPolicy cho phép rate âm, maximumDiscount sai currency hoặc điều kiện rỗng không hợp lệ, evaluator phải tự phòng vệ ở nhiều nơi.

Nên dùng constructor hoặc factory để bảo đảm invariant tại lúc tạo mô hình. Những giá trị miền như Money và Percentage nên kiểm tra đơn vị và miền hợp lệ.

## 11. Đánh giá domain model

Sau khi có mô hình ngữ nghĩa, evaluator xử lý nó với context:

~~~java
DiscountResult evaluate(
    DiscountPolicy policy,
    Order order,
    Customer customer
) {
    if (!isEligible(policy.eligibility(), order, customer)) {
        return DiscountResult.notApplicable();
    }

    Money rawDiscount = order.total()
        .multiply(policy.rate());

    Money applied = min(
        rawDiscount,
        policy.maximumDiscount()
    );

    return DiscountResult.applied(applied);
}
~~~

Ví dụ minh họa cách evaluator sử dụng khái niệm miền. Nó không duyệt AndExpression, PropertyAccess hay MoneyLiteral. Những node đó đã được semantic analyzer chuyển thành chính sách có ý nghĩa.

Phép nhân và hàm min trong ví dụ là thao tác miền giả định. Implementation cần bảo đảm hai giá trị Money cùng currency và áp dụng quy tắc làm tròn đã công bố trước khi tạo DiscountResult.

### 11.1. Tách đánh giá khỏi tác dụng phụ

Nếu evaluator chỉ tính kết quả, nó dễ kiểm thử và có thể được tối ưu. Việc ghi nhận giao dịch, cập nhật database hoặc gửi sự kiện nên thuộc application service hoặc workflow có hợp đồng riêng.

Ví dụ:

~~~text
Evaluate DiscountPolicy
        |
        v
DiscountResult
        |
        v
Application Service
        |
        +--> Persist order
        +--> Publish event
~~~

Không nên để việc duyệt AST hoặc kiểm tra điều kiện tự động gửi thông báo hay trừ tiền.

### 11.2. Giải thích kết quả

Mô hình miền có thể giúp giải thích vì sao chính sách được hoặc không được áp dụng:

~~~text
Decision:
    eligible = false

Reasons:
    - Customer is not a member
    - Minimum order amount is 500000 VND
~~~

Để hiển thị lại vị trí trong DSL, kết hợp reason code của domain model với source map. Domain evaluator không cần phụ thuộc vào AST để tạo lý do nghiệp vụ.

## 12. Versioning của cú pháp và mô hình ngữ nghĩa

Grammar và domain model có vòng đời khác nhau.

- Grammar version thay đổi cách viết, từ khóa hoặc cấu trúc câu lệnh.
- Semantic model version thay đổi ý nghĩa hoặc cấu trúc nghiệp vụ.
- Runtime version thay đổi cách đánh giá, độ chính xác hoặc khả năng hỗ trợ.

Một thay đổi cú pháp có thể không làm đổi domain model. Ví dụ đổi từ khóa when thành if nhưng vẫn tạo cùng EligibilityCondition.

Ngược lại, một thay đổi nghiệp vụ như thêm giới hạn theo từng nhóm khách hàng có thể cần domain model mới dù grammar gần như không đổi.

### 12.1. Version hóa artifact

Artifact đã biên dịch có thể lưu:

~~~text
CompiledPolicy
    grammarVersion
    semanticModelVersion
    domainModel
    sourceHash
~~~

Khi nạp artifact, runtime kiểm tra phiên bản mô hình có tương thích hay cần migrate/recompile. Không nên giả định domain model cũ luôn có thể chạy trên evaluator mới.

### 12.2. Migration nên tách khỏi parsing

Nếu schema domain model đổi, migration có thể chuyển model cũ sang model mới:

~~~text
DomainModel v1
      |
      v
Migration
      |
      v
DomainModel v2
~~~

Migration nên kiểm tra invariant mới và báo rõ trường hợp không thể chuyển đổi tự động. Parser không nên gánh trách nhiệm di trú dữ liệu nghiệp vụ đã lưu.

## 13. Kiểm thử các ranh giới

Nên kiểm thử riêng từng bước và hợp đồng giữa các bước.

### 13.1. Parser tests

- Cú pháp hợp lệ tạo AST đúng cấu trúc.
- Ưu tiên toán tử được phản ánh đúng.
- Dấu ngoặc thay đổi cây theo dự kiến.
- Literal tiền tệ giữ đúng số và currency.
- Cú pháp lỗi tạo diagnostic có vị trí.

### 13.2. Semantic analysis tests

- Identifier được phân giải đúng symbol.
- Thuộc tính có kiểu phù hợp.
- Tiền tệ không tương thích bị từ chối.
- Rate ngoài miền được báo lỗi.
- Tên hoặc policy trùng bị phát hiện.

### 13.3. Mapping tests

- AST của ví dụ giảm giá tạo đúng DiscountPolicy.
- Hai cách viết tương đương tạo cùng domain model.
- Node không hỗ trợ tạo diagnostic rõ.
- Source map vẫn liên kết phần tử miền với vị trí nguồn.
- Không tạo domain object khi có semantic error nghiêm trọng.

### 13.4. Domain model tests

- Constructor/factory từ chối invariant sai.
- Money không cộng hoặc so sánh sai currency.
- Percentage nằm trong miền được quy định.
- EligibilityCondition đánh giá đúng.
- DiscountResult tuân thủ maximumDiscount và quy tắc làm tròn.

### 13.5. End-to-end tests

Đưa văn bản DSL qua toàn bộ pipeline và xác minh kết quả nghiệp vụ:

~~~text
DSL source
    -> AST
    -> Domain Model
    -> Evaluation
    -> Expected DiscountResult
~~~

End-to-end test xác minh các lớp kết nối đúng với nhau; unit test từng lớp giúp khoanh vùng nguyên nhân khi thất bại.

## 14. Những lỗi kiến trúc thường gặp

**Dùng AST làm domain model dù nghiệp vụ đã khác grammar.** Logic miền phải biết mọi chi tiết parser và trở nên khó thay đổi.

**Đưa quy tắc nghiệp vụ vào parser.** Parser trở nên phức tạp và khó tái sử dụng với nguồn dữ liệu khác.

**Domain model giữ token hoặc node parser.** Hai lớp phụ thuộc ngược nhau, làm mất lợi ích của việc tách.

**Mapper chỉ sao chép field.** Các tham chiếu chưa giải quyết, sai kiểu hoặc invariant không được kiểm tra.

**Bỏ mất source location quá sớm.** Người dùng nhận lỗi chung chung và không biết sửa dòng nào.

**Tạo domain object dù semantic analysis thất bại.** Runtime phải xử lý mô hình không hoàn chỉnh và có thể đưa ra quyết định sai.

**Chuẩn hóa biểu thức mà không xét null hoặc side effect.** Hai biểu thức không tương đương về ngữ nghĩa bị gộp thành một.

**Tạo domain model quá tổng quát.** Mọi khái niệm đều trở thành node expression chung và evaluator lại phải giải mã grammar.

**Tách lớp nhưng không có consumer độc lập.** AST và domain model trùng lặp mà không tạo ranh giới trách nhiệm thực sự.

## 15. Quy trình triển khai thực tế

1. Xác định khái niệm nghiệp vụ mà DSL cần biểu diễn.
2. Thiết kế grammar và ví dụ cú pháp hợp lệ/không hợp lệ.
3. Xây lexer và parser để tạo CST hoặc AST phù hợp.
4. Thiết kế AST theo cấu trúc biểu thức, không theo chi tiết nghiệp vụ.
5. Xây symbol table và semantic context.
6. Phân giải identifier, property path và kiểu.
7. Chuyển AST sang domain model bằng semantic analyzer/mapper.
8. Kiểm tra invariant và chuẩn hóa biểu diễn miền.
9. Giữ source map và diagnostics cho công cụ phát triển.
10. Đưa domain model vào validator, planner hoặc evaluator.
11. Kiểm thử parser, semantic analysis, mapping và domain logic riêng.
12. Version hóa grammar, domain model và artifact đã biên dịch.

## 16. Nhìn theo lập trình khai báo

Trong DSL khai báo, văn bản nguồn mô tả điều kiện hoặc chính sách mong muốn. AST giúp engine hiểu cấu trúc biểu thức. Semantic analysis biến cấu trúc đó thành ý nghĩa nghiệp vụ có kiểu và đã được kiểm tra. Domain model là hợp đồng ổn định hơn giữa phần ngôn ngữ và phần ứng dụng.

Khi hai lớp được tách đúng, người thiết kế có thể đổi cách viết DSL mà vẫn giữ nguyên ý nghĩa nghiệp vụ. Cũng có thể tạo cùng một policy từ DSL, API hoặc giao diện quản trị rồi dùng chung evaluator. Engine vẫn có thể tối ưu domain model mà không cần phụ thuộc token, dấu ngoặc hay từ khóa của grammar.

Tách lớp không phải mục tiêu tự thân. Nếu DSL đơn giản và AST đã biểu diễn trực tiếp miền, dùng một mô hình có thể hợp lý. Khi cú pháp, nghiệp vụ và runtime có vòng đời khác nhau, AST riêng và domain model riêng giúp giới hạn thay đổi, kiểm thử độc lập và giữ ngữ nghĩa rõ ràng.

## 17. Kết luận

AST biểu diễn cấu trúc cú pháp mà parser nhận được; mô hình ngữ nghĩa của miền biểu diễn ý nghĩa nghiệp vụ mà ứng dụng cần. Lexer và parser xử lý văn bản, semantic analyzer phân giải tên và kiểu, mapper tạo domain model, còn validator và evaluator làm việc với các khái niệm miền.

Một ranh giới tốt giữ AST độc lập với nghiệp vụ, giữ domain model độc lập với parser và vẫn lưu source mapping để giải thích lỗi hoặc kết quả. Cách tổ chức này giúp DSL thay đổi cú pháp, hỗ trợ thêm nguồn tạo policy và tiến hóa runtime mà không kéo mọi thành phần đi cùng một thay đổi.
