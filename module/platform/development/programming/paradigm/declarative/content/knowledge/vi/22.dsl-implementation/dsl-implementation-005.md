# Chuẩn hóa đặc tả thành một biểu diễn trung gian

Trong **Declarative Programming (lập trình khai báo)**, người dùng mô tả kết quả, điều kiện hoặc trạng thái mong muốn. Một DSL (Domain-Specific Language) cung cấp cú pháp phù hợp với miền nghiệp vụ để viết những mô tả đó. Tuy nhiên, cú pháp mà con người viết thường không phải hình thức thích hợp nhất để kiểm tra, tối ưu hay thực thi.

Ví dụ, hai biểu thức sau có thể cùng mô tả một tập khách hàng:

~~~text
customer.active AND customer.country = "VN"
customer.country == "VN" && customer.active == true
~~~

Chúng dùng ký hiệu khác nhau nhưng có thể mang cùng ý nghĩa nếu DSL quy định AND và && là alias, = và == là alias, đồng thời một Boolean field đứng độc lập tương đương với điều kiện field đó là TRUE. Nếu mỗi backend phải hiểu trực tiếp mọi biến thể cú pháp, logic phân tích và thực thi sẽ bị lặp lại. Cách giải quyết là chuyển đặc tả về một **biểu diễn trung gian (Intermediate Representation - IR)** có cấu trúc, kiểu dữ liệu và semantics rõ ràng.

IR tạo ranh giới giữa ngôn ngữ nguồn và engine thực thi. Parser xử lý cú pháp; semantic analyzer kiểm tra tên và kiểu; các bước normalization biến đổi cây biểu thức mà vẫn bảo toàn ý nghĩa; backend lowering chuyển IR sang SQL, Java predicate, rule engine hoặc một dạng thực thi khác.

## 1. Vì sao cần một biểu diễn trung gian?

Một DSL thường có nhiều cách viết cho cùng một ý định. Nó cũng có thể được mở rộng theo thời gian: thêm toán tử, kiểu dữ liệu, hàm miền nghiệp vụ hoặc backend mới. Nếu gắn parser trực tiếp với từng backend, mỗi thay đổi sẽ lan rộng qua nhiều thành phần.

IR giải quyết các vấn đề sau:

- **Tách cú pháp khỏi semantics:** tên toán tử hoặc cách viết có thể thay đổi mà ý nghĩa cốt lõi vẫn ổn định.
- **Kiểm tra trước khi chạy:** phát hiện field không tồn tại, kiểu không tương thích, hàm không được phép hoặc biểu thức sai miền.
- **Chuẩn hóa một lần:** các backend nhận cùng một mô hình đã được kiểm tra.
- **Tối ưu có kiểm soát:** loại bỏ điều kiện dư thừa, gộp biểu thức và tính trước hằng số khi phép biến đổi bảo toàn semantics.
- **Hỗ trợ nhiều backend:** một đặc tả có thể được chuyển thành SQL, Java predicate hoặc một execution plan khác.
- **Dễ kiểm thử:** kiểm thử parser, type checker, normalization và backend độc lập.
- **Có thể quan sát và giải thích:** giữ nguồn gốc node để báo lỗi theo vị trí trong DSL.

Không nên xem IR chỉ là một DTO chứa chuỗi biểu thức. Một IR hữu ích biểu diễn rõ node, kiểu dữ liệu, toán tử, nullability, tham chiếu field và những quy tắc ngữ nghĩa mà backend cần biết.

## 2. Pipeline từ DSL đến thực thi

Một pipeline điển hình gồm các giai đoạn:

~~~mermaid
flowchart TD
    A[DSL source text] --> B[Lexer and parser]
    B --> C[Source AST]
    C --> D[Name and type resolution]
    D --> E[Typed IR]
    E --> F[Normalization passes]
    F --> G[Canonical IR]
    G --> H[Semantic validation and limits]
    H --> I[Backend lowering]
    I --> J[SQL / Java predicate / Rule engine]
    J --> K[Execute and observe]
~~~

Mỗi giai đoạn có trách nhiệm riêng:

| Giai đoạn | Đầu vào | Kết quả | Câu hỏi cần trả lời |
|---|---|---|---|
| Lexing/parsing | Chuỗi DSL | AST theo cú pháp | Câu lệnh có đúng grammar không? |
| Name resolution | AST và schema | Tham chiếu đã phân giải | customer.country là field nào? |
| Type checking | AST đã phân giải | Typed AST/IR | So sánh hai vế có hợp lệ không? |
| Lowering to core IR | Typed AST | Node cốt lõi | Có thể biểu diễn bằng tập node chuẩn nào? |
| Normalization | Typed IR | IR đã chuẩn hóa | Có thể đơn giản hóa mà không đổi nghĩa không? |
| Validation | Normalized IR | IR được chấp nhận | Có vượt giới hạn hoặc dùng tính năng bị cấm không? |
| Backend lowering | Canonical IR | SQL/bytecode/plan | Backend có hỗ trợ semantics này không? |
| Execution | Plan và dữ liệu | Kết quả | Thực thi có đúng và quan sát được không? |

Không phải hệ thống nào cũng cần tách thành nhiều service hay module riêng. Với DSL nhỏ, các giai đoạn có thể nằm trong một thư viện. Điều quan trọng là ranh giới trách nhiệm vẫn rõ để không trộn cú pháp, kiểm tra kiểu, tối ưu và thực thi vào cùng một hàm.

## 3. Từ cú pháp nguồn đến AST

Giả sử DSL cho phép mô tả điều kiện khách hàng:

~~~text
customer.active AND
(
    customer.country = "VN"
    OR customer.tier IN ["GOLD", "PLATINUM"]
)
~~~

Parser tạo cây cú pháp (Abstract Syntax Tree - AST). Cây phản ánh cấu trúc biểu thức, không nhất thiết giữ mọi chi tiết trình bày như dấu cách hoặc dấu ngoặc dư thừa:

~~~text
And
├── Field(customer.active)
└── Or
    ├── Equal
    │   ├── Field(customer.country)
    │   └── String("VN")
    └── In
        ├── Field(customer.tier)
        └── List("GOLD", "PLATINUM")
~~~

AST còn có thể giữ vị trí nguồn (source span) để báo lỗi:

~~~java
record SourceSpan(
    int startOffset,
    int endOffset,
    int line,
    int column
) {}
~~~

Một node AST có thể giữ span của toàn biểu thức hoặc span riêng cho từng token. Khi semantic analyzer phát hiện field không tồn tại, hệ thống có thể chỉ ra chính xác tên field và vị trí trong DSL.

### AST không phải IR cuối cùng

AST chủ yếu trả lời câu hỏi “người viết đã tạo cấu trúc cú pháp nào?”. Nó có thể chứa:

- Tên field dưới dạng chuỗi chưa phân giải.
- Tên hàm chưa kiểm tra.
- Literal chưa xác định kiểu.
- Cú pháp viết tắt như BETWEEN, NOT IN hoặc toán tử alias.
- Nhóm ngoặc và node chỉ phục vụ parser.

Backend không nên phải tự giải quyết những chi tiết này. AST là đầu vào cho semantic analysis và lowering.

## 4. Phân giải tên và kiểm tra kiểu

Sau parsing, hệ thống cần biết mỗi tên trong DSL tham chiếu đến đối tượng nào. Ví dụ customer.country cần được tra trong schema hoặc model miền nghiệp vụ:

| Tên trong DSL | Thông tin đã phân giải |
|---|---|
| customer.active | Field ID customer.active, kiểu Boolean, không nullable |
| customer.country | Field ID customer.country, kiểu String, nullable |
| customer.tier | Field ID customer.tier, kiểu Enum, nullable |
| "VN" | Literal String |
| 3 | Literal Integer hoặc kiểu số theo quy tắc DSL |

Phân giải tên giúp tránh phụ thuộc vào chuỗi field ở backend. IR có thể dùng field ID ổn định hoặc một symbol đã liên kết với schema.

### Type checking

Semantic analyzer kiểm tra các biểu thức có hợp lệ theo kiểu dữ liệu:

- Boolean field có thể dùng với AND/OR.
- String field có thể so sánh với String literal.
- Date field không nên so sánh với một chuỗi tùy ý nếu không có quy tắc parse rõ ràng.
- Enum field chỉ nhận giá trị thuộc miền enum đã định nghĩa.
- IN yêu cầu các phần tử trong tập tương thích với kiểu của vế trái.
- Hàm phải có chữ ký, kiểu trả về và chính sách null đã biết.

Ví dụ hợp lệ:

~~~text
customer.country = "VN"
customer.orderCount >= 3
customer.createdAt >= date("2026-01-01")
~~~

Ví dụ cần từ chối nếu DSL không khai báo phép chuyển kiểu:

~~~text
customer.orderCount = "three"
customer.createdAt > "next Monday"
customer.active CONTAINS "yes"
~~~

Không nên tự ép mọi giá trị về String để tránh lỗi kiểu. Ép kiểu ngầm có thể làm thay đổi ý nghĩa, gây lỗi ở backend hoặc khiến query không sử dụng được index. Nếu cần conversion, hãy biểu diễn cast trong IR và xác định quy tắc chuyển đổi, độ chính xác và hành vi khi thất bại.

### Typed IR

Sau khi phân giải tên và kiểu, node có thể chứa đủ thông tin để backend không phải đoán:

~~~java
enum DataType {
    BOOLEAN, INTEGER, DECIMAL, STRING, DATE, TIMESTAMP, ENUM
}

record FieldRef(
    String fieldId,
    DataType type,
    boolean nullable
) {}

record TypedLiteral(
    Object value,
    DataType type
) {}
~~~

Trong triển khai thật, Object value nên được thay bằng mô hình literal có kiểu hoặc value object bất biến, để serialization và kiểm tra kiểu an toàn hơn. Ví dụ Decimal cần giữ precision/scale, timestamp cần xác định timezone semantics, enum cần giữ định danh miền.

## 5. Thiết kế tập node cốt lõi của IR

Một IR nên có ít node hơn cú pháp DSL. Nhiều cách viết có thể hạ về cùng một node cốt lõi.

Ví dụ mô hình Java 17:

~~~java
sealed interface Expr
    permits PredicateExpr, ValueExpr {}

sealed interface PredicateExpr extends Expr
    permits And, Or, Not, Compare, IsNull, InSet, TruthLiteral {}

sealed interface ValueExpr extends Expr
    permits FieldValue, LiteralValue, CastValue {}

record And(List<PredicateExpr> terms) implements PredicateExpr {}
record Or(List<PredicateExpr> terms) implements PredicateExpr {}
record Not(PredicateExpr term) implements PredicateExpr {}

record Compare(
    CompareOp operator,
    ValueExpr left,
    ValueExpr right
) implements PredicateExpr {}

record IsNull(ValueExpr value, boolean negated)
    implements PredicateExpr {}

record InSet(
    ValueExpr value,
    List<LiteralValue> values,
    boolean negated
) implements PredicateExpr {}

record TruthLiteral(Truth value) implements PredicateExpr {}

record FieldValue(FieldRef field) implements ValueExpr {}
record LiteralValue(TypedLiteral literal) implements ValueExpr {}
record CastValue(ValueExpr value, DataType targetType)
    implements ValueExpr {}

enum CompareOp { EQ, NE, LT, LE, GT, GE }
enum Truth { TRUE, FALSE, UNKNOWN }
~~~

Đây là mô hình minh họa. Trong hệ thống thật, cần thêm validation cho danh sách node, nullability, source metadata, function calls, parameters và schema version.

Một số quyết định thiết kế quan trọng:

- Phân biệt predicate với value expression: customer.country là một giá trị, còn customer.country = "VN" là điều kiện.
- Dùng enum cho toán tử thay vì lưu chuỗi tùy ý.
- Lưu kiểu dữ liệu và nullability ở field reference.
- Biểu diễn IS NULL riêng, không biến nó thành phép so sánh = null.
- Biểu diễn IN với semantics rõ ràng cho danh sách rỗng và phần tử null.
- Giữ node bất biến để nhiều pass có thể đọc và tạo cây mới an toàn.

### IR không nên phụ thuộc vào cú pháp của một backend

Không nên đặt chuỗi SQL như customer.country = ? trực tiếp vào node IR. Nếu IR chứa SQL, nó sẽ không còn là ranh giới trung lập giữa DSL và backend. Hãy lưu cấu trúc biểu thức, field ID, kiểu và operator; backend tự sinh placeholder, quote identifier và binding parameter.

## 6. Chuẩn hóa khác với parsing và type checking

**Normalization** biến các biểu thức hợp lệ về dạng nhất quán hơn. Nó không sửa một biểu thức sai kiểu thành biểu thức hợp lệ và không thay thế bước kiểm tra quyền.

Ví dụ các biểu thức:

~~~text
(A AND B) AND TRUE
A AND (B AND TRUE)
TRUE AND B AND A
~~~

Trong Boolean logic thuần, chúng có thể được chuẩn hóa về cùng cấu trúc:

~~~text
AND(A, B)
~~~

Kết quả chuẩn hóa giúp:

- So sánh hai đặc tả có tương đương về cấu trúc hay không.
- Tạo cache key ổn định.
- Tránh lặp lại công việc trong backend.
- Dễ kiểm thử các quy tắc biến đổi.
- Giảm số hình dạng biểu thức mà optimizer phải xử lý.

Normalization cần bảo toàn semantics đã được xác định của DSL. Nếu DSL có semantics khác SQL, không thể tùy tiện áp dụng quy tắc dựa trên SQL hoặc ngược lại.

## 7. Những phép biến đổi normalization thường gặp

Các pass nên nhỏ, có tên và có điều kiện áp dụng rõ ràng. Không nên tạo một hàm normalize() chứa hàng chục phép biến đổi không thể kiểm tra riêng.

### 7.1. Hạ alias về toán tử chuẩn

DSL có thể chấp nhận nhiều cách viết:

~~~text
customer.active == true
customer.active = TRUE
~~~

Nếu grammar quy định == và = đồng nghĩa, parser hoặc lowering có thể đưa cả hai về Compare(EQ, ...). Literal Boolean nên trở thành node kiểu Boolean thay vì chuỗi "true".

Tên toán tử chuẩn hóa phải được định nghĩa trong DSL contract. Không được tự coi hai toán tử giống nhau chỉ vì ký hiệu của chúng trông gần nhau.

### 7.2. Flatten các node kết hợp

AND và OR có tính kết hợp trong logic Boolean và trong logic ba giá trị của SQL. Có thể làm phẳng cây:

~~~text
AND(A, AND(B, C))
       ↓
AND(A, B, C)

OR(A, OR(B, C))
       ↓
OR(A, B, C)
~~~

Node danh sách giúp giảm độ sâu cây và đơn giản hóa các pass phía sau. Nếu danh sách chỉ có một phần tử, có thể thay node AND/OR bằng phần tử đó; nếu danh sách rỗng, dùng identity đúng của phép toán. Những biến đổi đại số này giả định các predicate thuần và không có side effect quan sát được; nếu DSL cho phép hàm có tác dụng phụ, cần giữ semantics đánh giá đã công bố và giới hạn pass tương ứng.

### 7.3. Loại bỏ identity

Trong predicate Boolean:

- AND(A, TRUE) có thể thành A.
- OR(A, FALSE) có thể thành A.

Nếu một node AND có nhiều con, loại bỏ tất cả phần tử TRUE; nếu OR có nhiều con, loại bỏ tất cả phần tử FALSE.

### 7.4. Rút gọn absorbing element

Trong Boolean logic:

- AND(A, FALSE) luôn FALSE.
- OR(A, TRUE) luôn TRUE.

Trong logic ba giá trị SQL, hai quy tắc absorbing này vẫn đúng: FALSE AND UNKNOWN là FALSE; TRUE OR UNKNOWN là TRUE. Tuy nhiên, constant folding phải dùng đúng bảng chân trị mà IR khai báo.

### 7.5. Rút gọn phủ định kép

~~~text
NOT(NOT(A)) -> A
~~~

Quy tắc này hợp lệ với Boolean và logic ba giá trị vì phủ định hai lần trả lại giá trị ban đầu. Khi có node phủ định đặc biệt như IS NOT NULL, có thể hạ về node chuyên biệt để backend tạo SQL rõ ràng.

### 7.6. Gộp literal và constant folding

Biểu thức chỉ chứa literal có thể được tính trước:

~~~text
3 >= 2       -> TRUE
"VN" = "VN"  -> TRUE
NOT(FALSE)   -> TRUE
~~~

Chỉ fold khi kiểu và semantics đã xác định. Với Decimal, không dùng phép tính floating point không chính xác nếu miền nghiệp vụ yêu cầu decimal chính xác. Với ngày giờ, không fold biểu thức phụ thuộc timezone hiện tại nếu timezone chưa cố định.

### 7.7. Chuẩn hóa hướng so sánh

Có thể đưa literal về phía phải bằng cách đảo toán tử:

~~~text
3 < customer.orderCount
        ↓
customer.orderCount > 3
~~~

Ánh xạ cần chính xác:

| Biểu thức ban đầu | Dạng chuẩn |
|---|---|
| 3 < x | x > 3 |
| 3 <= x | x >= 3 |
| 3 > x | x < 3 |
| 3 >= x | x <= 3 |
| 3 = x | x = 3 |

Không đổi hướng so sánh nếu phép toán có semantics đặc biệt như collation, kiểu bất đối xứng hoặc hàm chuyển đổi không giao hoán.

### 7.8. Deduplicate điều kiện giống nhau

Với predicate thuần và xác định, có thể loại điều kiện lặp:

~~~text
AND(A, A, B) -> AND(A, B)
OR(A, A, B)  -> OR(A, B)
~~~

Chỉ làm việc này khi node có cùng semantics, kiểu, collation, null handling và parameter binding. Hai field có tên hiển thị giống nhau nhưng khác tenant, schema hoặc nguồn dữ liệu không phải cùng một node.

## 8. Sắp xếp node và canonical representation

Một IR chuẩn hóa có thể vẫn có nhiều cách sắp xếp con:

~~~text
AND(country = "VN", active = TRUE)
AND(active = TRUE, country = "VN")
~~~

Vì AND giao hoán, có thể tạo một **canonical form** để hai biểu thức có serialization ổn định. Ví dụ sắp xếp theo node type, field ID, operator và biểu diễn literal đã chuẩn hóa.

Canonical form hữu ích cho:

- Hash/cache key.
- Phát hiện đặc tả trùng lặp.
- So sánh snapshot trong test.
- Lưu audit và diff giữa các phiên bản đặc tả.
- Tái sử dụng plan đã biên dịch.

Tuy nhiên, không nhất thiết phải sắp xếp thứ tự thực thi của mọi node. Chỉ nên canonicalize thứ tự khi biểu thức có semantics thuần, xác định và phép toán thực sự giao hoán. Nếu DSL cho phép hàm không thuần, nondeterministic hoặc có chi phí/giới hạn đánh giá quan sát được, việc đổi thứ tự có thể làm thay đổi hành vi hoặc lỗi.

Một thiết kế an toàn có thể giữ hai thông tin:

- executionTerms: thứ tự node được giữ theo chính sách đánh giá.
- canonicalKey: dạng sắp xếp ổn định để so sánh và cache.

Không nên dùng thứ tự serialization đã sắp xếp như cam kết rằng database sẽ đánh giá điều kiện theo thứ tự đó. SQL optimizer có quyền chọn execution plan; ứng dụng không được dựa vào short-circuit của SQL để bảo vệ một biểu thức có thể gây lỗi.

## 9. Phân biệt no-filter với predicate TRUE

Một trường hợp dễ nhầm là “không có filter”. Nó không luôn giống một predicate luôn đúng.

Ví dụ, query builder có thể nhận một filter tùy chọn:

~~~text
countryFilter = absent
~~~

Ý nghĩa là không thêm điều kiện country vào query. Trong khi đó:

~~~text
country = "VN" OR TRUE
~~~

Là một biểu thức logic luôn đúng. Nếu thay no-filter bằng TRUE rồi đưa nó vào OR, query có thể mất toàn bộ giới hạn.

Nên biểu diễn sự vắng mặt ở tầng input/query specification riêng:

~~~java
sealed interface FilterInput
    permits NoFilter, PresentFilter {}

record NoFilter() implements FilterInput {}

record PresentFilter(PredicateExpr predicate)
    implements FilterInput {}
~~~

Khi xây dựng nhóm filter tùy chọn bằng AND, chỉ lấy các PresentFilter rồi fold bằng identity TRUE. Khi xây dựng nhóm lựa chọn bằng OR, fold bằng identity FALSE nếu hợp đồng nói tập lựa chọn rỗng nghĩa là không có lựa chọn nào khớp. Nếu một nhóm OR tùy chọn rỗng có nghĩa là bỏ qua cả nhóm, hãy loại nhóm khỏi query specification thay vì tạo OR rỗng. NoFilter không phải một node predicate tùy tiện để ghép bằng mọi toán tử.

Với authorization, danh sách tài nguyên được phép rỗng phải thành FALSE/deny hoặc lỗi theo contract. Không được đổi nó thành NoFilter, vì như vậy có thể mở rộng truy cập ngoài ý muốn.

## 10. NULL và ba giá trị logic phải được giữ trong IR

SQL có ba giá trị logic: TRUE, FALSE và UNKNOWN. Một so sánh với NULL thường trả UNKNOWN:

~~~sql
NULL = 'VN'       -- UNKNOWN
NULL <> 'VN'      -- UNKNOWN
NOT (NULL = 'VN') -- UNKNOWN
~~~

Nếu IR chỉ dùng Boolean hai giá trị nhưng backend sinh SQL, constant folding có thể sai. Ví dụ, trong Boolean hai giá trị, A OR NOT A luôn TRUE. Nếu A là UNKNOWN trong SQL, A OR NOT A vẫn UNKNOWN.

Có hai hướng thiết kế:

1. **IR theo semantics SQL ba giá trị:** biểu diễn TRUE/FALSE/UNKNOWN và dùng bảng chân trị SQL khi fold.
2. **DSL theo semantics Boolean hai giá trị:** định nghĩa rõ cách NULL được xử lý, ví dụ mọi phép so sánh nullable đều được chuyển thành predicate hai giá trị với quy tắc null cụ thể.

Không nên để semantics thay đổi ngầm tùy backend. Nếu cùng một DSL chạy trên Java predicate và SQL, hai backend phải có cùng kết quả theo contract hoặc phải tuyên bố rõ phần semantics không tương thích.

### Ví dụ bảng chân trị AND/OR

| A | B | A AND B | A OR B |
|---|---|---|---|
| TRUE | TRUE | TRUE | TRUE |
| TRUE | FALSE | FALSE | TRUE |
| TRUE | UNKNOWN | UNKNOWN | TRUE |
| FALSE | TRUE | FALSE | TRUE |
| FALSE | FALSE | FALSE | FALSE |
| FALSE | UNKNOWN | FALSE | UNKNOWN |
| UNKNOWN | TRUE | UNKNOWN | TRUE |
| UNKNOWN | FALSE | FALSE | UNKNOWN |
| UNKNOWN | UNKNOWN | UNKNOWN | UNKNOWN |

NOT UNKNOWN = UNKNOWN. Các bảng này là nền tảng để kiểm thử pass constant folding và phép biến đổi biểu thức.

### IS NULL không phải = NULL

IR nên có node IsNull(value, negated) để biểu diễn kiểm tra null. Khi hạ xuống SQL:

- IsNull(x, false) thành x IS NULL.
- IsNull(x, true) thành x IS NOT NULL.

Không hạ x IS NULL thành x = NULL, vì biểu thức thứ hai cho UNKNOWN trong SQL.

### IN với tập rỗng và phần tử null

x IN [] có thể được chuẩn hóa thành FALSE theo semantics tập rỗng. x NOT IN [] có thể thành TRUE. Nhưng nếu tập có phần tử NULL, SQL có thể trả UNKNOWN cho một số giá trị không khớp. IR cần giữ được sự hiện diện của null trong tập hoặc từ chối nó theo contract; không âm thầm xóa phần tử null.

Đặc biệt, nếu danh sách rỗng có nghĩa “không được cấp quyền nào”, kết quả là FALSE. Nếu một filter tùy chọn absent có nghĩa “không thêm predicate”, nó phải được loại khỏi query specification trước khi tạo node IN.

## 11. Chuẩn hóa literal và quy tắc kiểu

Canonical representation cần định nghĩa cách biểu diễn literal ổn định:

| Kiểu | Điều cần cố định |
|---|---|
| Integer | Miền giá trị và overflow |
| Decimal | Precision, scale, rounding mode |
| String | Unicode normalization, case sensitivity, collation |
| Date | Calendar và định dạng |
| Timestamp | Timezone, instant hay local date-time |
| Enum | Symbol ổn định, không phụ thuộc label hiển thị |
| Boolean | Chỉ hai giá trị hay có nullable/UNKNOWN |

Ví dụ 1, 1.0 và 1.00 có thể cùng giá trị số nhưng khác precision/scale. Nếu miền nghiệp vụ coi chúng tương đương, canonicalizer cần chuyển về dạng chuẩn theo kiểu đích. Nếu precision có ý nghĩa, không được xóa khác biệt.

Với String, không tự động lowercase hoặc trim nếu DSL chưa định nghĩa việc đó. "VN" và "vn" có thể khác nhau theo collation. Với Unicode, hai chuỗi nhìn giống nhau có thể có cách mã hóa khác; nếu cần normalization, quy tắc phải là một phần của DSL contract.

Với thời gian, literal ngày như 2026-01-01 khác timestamp 2026-01-01T00:00:00Z. Không được tự thêm timezone của máy chạy vào biểu thức nếu không có timezone mặc định được công bố.

## 12. Kiểm tra khả năng backend trước khi lowering

Không phải mọi backend đều hỗ trợ cùng một tập node. Ví dụ:

- SQL có thể hỗ trợ phép so sánh, IN, LIKE, IS NULL và một số hàm.
- Java predicate có thể gọi code Java, nhưng cần cân nhắc hiệu năng khi dữ liệu lớn.
- Rule engine có thể hỗ trợ forward chaining hoặc pattern matching mà SQL không có.
- Một backend policy có thể giới hạn hàm và toán tử để bảo đảm an toàn.

Trước khi lowering, backend capability checker cần xác nhận:

- Node và operator có được hỗ trợ không.
- Kiểu dữ liệu có thể ánh xạ chính xác không.
- Null semantics có tương thích không.
- Hàm có được phép và có implementation không.
- Giới hạn số lượng parameter, độ sâu cây và kích thước IN có bị vượt không.
- Có cần chia query hoặc dùng chiến lược thay thế không.

Nếu backend không thể bảo toàn semantics, hãy từ chối với lỗi có vị trí nguồn và lý do rõ ràng. Không được âm thầm bỏ qua điều kiện không hỗ trợ hoặc thay bằng một biểu thức gần giống.

## 13. Lowering IR sang backend

Sau khi IR được kiểm tra và chuẩn hóa, backend chuyển từng node sang dạng thực thi.

### SQL backend

Ví dụ IR:

~~~text
AND(
  EQ(Field(customer.country: STRING), Param(0: STRING)),
  EQ(Field(customer.active: BOOLEAN), TRUE)
)
~~~

Có thể hạ thành:

~~~sql
WHERE customer.country = ?
  AND customer.active = ?
~~~

Các giá trị được truyền bằng parameter binding. Field identifier phải được lấy từ schema đã phân giải và được quote theo dialect nếu cần. Không nối tên field hoặc literal do người dùng nhập trực tiếp vào SQL.

Backend chịu trách nhiệm:

- Sinh placeholder theo dialect.
- Binding parameter đúng kiểu.
- Quote identifier đã được whitelist.
- Ánh xạ Boolean, Decimal, timestamp và enum đúng.
- Thêm ngoặc để giữ precedence.
- Xử lý IN lớn theo giới hạn database.
- Tạo execution plan hoặc query metadata nếu hệ thống cần.

### Java predicate backend

Một node Compare có thể được biên dịch thành lambda hoặc predicate object. Nếu IR giữ semantics ba giá trị, evaluator Java nên trả về Truth (TRUE/FALSE/UNKNOWN), rồi chỉ chọn bản ghi có kết quả TRUE tại ranh giới lọc. Nếu DSL định nghĩa semantics Boolean hai giá trị, evaluator có thể trả boolean sau khi áp dụng null policy đã công bố. Backend phải xác định quy tắc này để không tạo ra kết quả khác SQL ngoài ý muốn. Với dữ liệu lớn, không nên tải tất cả bản ghi về JVM chỉ để đánh giá predicate nếu database có thể thực hiện filter hiệu quả hơn.

### Rule engine backend

IR có thể được chuyển thành rule facts, conditions hoặc pattern. Nếu rule engine có semantics riêng về conflict resolution, agenda hoặc forward chaining, cần xác định ánh xạ tương đương. Một predicate filter đơn giản không tự động tương đương một rule có thể tạo thêm facts hoặc phát sinh hành động.

## 14. Giữ source map và giải thích kết quả

Normalization có thể xóa, gộp hoặc tạo node mới. Nếu chỉ giữ canonical IR, hệ thống có thể không biết node sau biến đổi đến từ phần nào của DSL gốc.

Một cách làm là lưu metadata nguồn bên ngoài node:

~~~java
record NodeId(long value) {}

record SourceMap(
    Map<NodeId, List<SourceSpan>> origins
) {}
~~~

Ví dụ AND(A, TRUE) được rút gọn thành A; node A giữ source span của chính nó, còn diagnostic metadata có thể ghi rằng TRUE cũng tham gia biểu thức đã chuẩn hóa. Khi nhiều node được gộp, một node IR có thể liên kết với nhiều span nguồn.

Source map hữu ích khi:

- Backend báo field hoặc operator không hỗ trợ.
- Query plan vượt giới hạn.
- Một biểu thức bị loại bỏ trong normalization.
- Người dùng cần xem “vì sao bản ghi này khớp”.
- Hệ thống audit cần truy lại đặc tả gốc.

Không nên đưa source span vào cache key canonical nếu vị trí trình bày không ảnh hưởng semantics. Hai biểu thức giống nhau ở hai dòng khác nhau vẫn có thể dùng chung plan, nhưng diagnostic vẫn cần giữ nguồn gốc riêng.

## 15. Validation sau normalization

Một IR hợp lệ về kiểu vẫn có thể không an toàn hoặc quá tốn kém. Trước khi lowering, cần kiểm tra:

- Độ sâu cây và số node tối đa.
- Kích thước tập IN.
- Số lượng hàm gọi và chi phí ước lượng.
- Field được phép truy cập trong context hiện tại.
- Toán tử có nằm trong allow-list không.
- Hàm có deterministic/pure hay không.
- Query có giới hạn tenant hoặc authorization bắt buộc không.
- Kiểu dữ liệu và schema version còn tương thích không.

Validation phải chạy sau các phép biến đổi có thể tạo cấu trúc mới. Một pass normalization có bug có thể tạo node không hợp lệ dù AST đầu vào đúng.

### Giới hạn tài nguyên

DSL do người dùng cung cấp có thể tạo biểu thức rất sâu hoặc tập literal rất lớn. Hệ thống nên có giới hạn:

| Tài nguyên | Ví dụ giới hạn cần định nghĩa |
|---|---|
| Độ dài DSL | Số ký tự tối đa |
| AST/IR nodes | Số node tối đa |
| Nesting depth | Độ sâu ngoặc và node lồng |
| IN values | Số phần tử tối đa |
| Function calls | Số lần gọi và danh sách hàm được phép |
| Compilation time | Deadline phân tích và lowering |
| Query complexity | Join, subquery hoặc pattern tối đa |

Các con số cụ thể phụ thuộc hệ thống và database. Quan trọng là giới hạn được kiểm tra sớm, trả lỗi có thể hiểu và không làm cạn tài nguyên của process.

## 16. Canonical IR, hash và cache

Khi hai đặc tả tương đương được chuẩn hóa về cùng một dạng, hệ thống có thể tạo hash từ canonical serialization:

~~~text
canonical bytes
    -> stable hash
    -> cache lookup
    -> compiled plan
~~~

Để hash ổn định:

- Dùng node type và operator ID ổn định.
- Dùng field ID thay cho label hiển thị.
- Serialize literal theo kiểu và format chuẩn.
- Sắp xếp child của phép giao hoán khi được phép.
- Quy định rõ null, decimal, timestamp và enum.
- Gắn IR version và schema version vào cache identity.

Cache key có thể cần cả backend dialect/version, collation, timezone policy và các capability ảnh hưởng semantics. Nếu query phụ thuộc tenant, role hoặc authorization scope, phải bảo đảm cache không tái sử dụng plan/kết quả theo cách làm rò rỉ dữ liệu giữa các context.

Phân biệt:

- **Plan cache:** lưu cấu trúc đã biên dịch, có thể parameterize literal.
- **Result cache:** lưu dữ liệu kết quả, cần tính cả parameter và context bảo mật liên quan.

Một canonical hash giống nhau không tự chứng minh hai request được phép dùng chung kết quả. Cache correctness luôn phụ thuộc vào đầy đủ các yếu tố ngữ nghĩa.

## 17. Thứ tự các pass và khả năng lặp lại

Pass normalization nên có thứ tự xác định và càng gần tính idempotent càng tốt:

~~~text
Resolve names
    -> Type check
    -> Lower aliases to core operators
    -> Insert explicit casts
    -> Flatten AND/OR
    -> Fold constants
    -> Remove identity/absorbing nodes
    -> Simplify NOT and comparisons
    -> Deduplicate safe pure terms
    -> Build canonical key
    -> Validate backend capabilities
~~~

Ví dụ, cần resolve kiểu trước khi constant-fold phép cộng hoặc so sánh literal. Cần biết null semantics trước khi rút gọn IN, NOT IN hoặc phủ định. Cần biết node có pure/deterministic trước khi reorder hoặc deduplicate.

Một pass tốt nên:

- Có đầu vào/đầu ra rõ ràng.
- Không sửa cây đầu vào nếu IR được chia sẻ.
- Có test cho từng quy tắc.
- Ghi nhận thay đổi để debug khi cần.
- Không phụ thuộc trạng thái ngầm hoặc thời gian hiện tại.
- Có thể chạy lại mà không tiếp tục làm thay đổi kết quả sau khi đã đạt normal form.

Nếu một pass thay đổi cấu trúc mỗi lần chạy, cache key và snapshot test có thể không ổn định. Hãy định nghĩa thứ tự ưu tiên và tiêu chí canonical rõ ràng.

## 18. Kiểm thử normalization

Không chỉ test một ví dụ đầu vào và so sánh chuỗi output. Nên kiểm thử các tính chất của phép biến đổi.

### Test quy tắc cụ thể

~~~java
@Test
void removesTrueFromAnd() {
    PredicateExpr input = and(active(), truth(Truth.TRUE));

    PredicateExpr normalized = normalize(input);

    assertEquals(active(), normalized);
}

@Test
void emptyAndUsesTrueIdentity() {
    PredicateExpr normalized = normalize(new And(List.of()));

    assertEquals(truth(Truth.TRUE), normalized);
}

@Test
void emptyOrUsesFalseIdentity() {
    PredicateExpr normalized = normalize(new Or(List.of()));

    assertEquals(truth(Truth.FALSE), normalized);
}
~~~

Đây là test minh họa, giả định helper and, active và truth tạo IR bất biến. Test thực tế nên so sánh cấu trúc typed IR, không so sánh toString() phụ thuộc implementation.

### Property-based testing

Sinh nhiều cây biểu thức và kiểm tra:

- Normalize chạy hai lần cho cùng kết quả: N(N(x)) = N(x).
- Các node sau normalization vẫn thỏa invariant kiểu.
- Đánh giá cây trước và sau normalization cho cùng kết quả trên tập dữ liệu sinh.
- Canonical serialization ổn định với cùng semantics.
- Flatten không làm thay đổi kết quả.
- Loại identity không làm thay đổi kết quả.

Nếu IR theo SQL three-valued logic, generator phải sinh cả NULL và evaluator tham chiếu phải dùng TRUE/FALSE/UNKNOWN, không chỉ Boolean.

### Differential testing giữa backend

Với một tập dữ liệu nhỏ, chạy cùng canonical IR qua evaluator tham chiếu và SQL backend, rồi so sánh kết quả theo contract:

1. Sinh IR hợp lệ.
2. Tạo dữ liệu có giá trị thường, null, biên số và enum.
3. Đánh giá bằng reference evaluator.
4. Lower thành SQL có parameter binding và chạy trên database test.
5. So sánh tập ID trả về.

Test này phát hiện khác biệt về NULL, collation, timezone, decimal và empty IN giữa evaluator và database. Khi semantics của backend có khác biệt được cho phép, test phải ghi rõ vùng không tương thích thay vì ép hai kết quả phải giống nhau.

## 19. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách xử lý |
|---|---|---|
| Backend tự parse DSL | Logic cú pháp bị lặp và không nhất quán | Parse một lần thành AST/IR |
| Dùng chuỗi SQL làm IR | Khóa hệ thống vào một backend, khó kiểm tra kiểu | Dùng node có cấu trúc |
| Chuẩn hóa trước khi resolve kiểu | Fold sai literal hoặc conversion | Resolve và type-check trước |
| Ép mọi giá trị về String | Mất precision và semantics | Giữ kiểu tường minh |
| Coi NULL như FALSE | Sai kết quả SQL | Dùng three-valued logic hoặc định nghĩa null policy rõ |
| Coi absent là TRUE trong mọi phép toán | OR có thể trở thành match-all | Biểu diễn no-filter ngoài predicate |
| Bỏ phần tử null trong IN âm thầm | Thay đổi semantics | Từ chối hoặc giữ null theo contract |
| Reorder mọi node | Có thể thay đổi hành vi của hàm không thuần | Chỉ reorder biểu thức pure/deterministic |
| Deduplicate theo chuỗi hiển thị | Gộp nhầm field hoặc kiểu khác nhau | So sánh node typed và field identity |
| Không giữ source map | Khó giải thích lỗi sau normalization | Lưu nguồn gốc node qua các pass |
| Cache chỉ theo chuỗi DSL | Có thể dùng sai schema, dialect hoặc quyền | Cache theo canonical IR và context cần thiết |
| Backend bỏ qua node không hỗ trợ | Trả kết quả sai mà không báo lỗi | Capability check và từ chối rõ ràng |
| Không giới hạn độ sâu/độ lớn | Có thể cạn CPU hoặc memory | Đặt giới hạn trước compile và execute |

## 20. Ví dụ xuyên suốt: từ DSL đến SQL

Giả sử người dùng viết:

~~~text
customer.active = TRUE
AND (customer.country = "VN" OR TRUE)
AND customer.orderCount >= 3
~~~

### Bước 1: Parse

Parser tạo AST với AND ở gốc, hai node con đầu là equality và group OR, node cuối là greater-than-or-equal.

### Bước 2: Resolve và type-check

- customer.active được resolve thành field Boolean.
- customer.country được resolve thành String nullable.
- customer.orderCount được resolve thành Integer.
- TRUE là Boolean literal.
- "VN" là String literal.
- 3 là Integer literal.
- Các toán tử đều tương thích kiểu.

### Bước 3: Lower về typed IR

~~~text
And[
  Compare(EQ, Field(active: BOOLEAN), Bool(TRUE)),
  Or[
    Compare(EQ, Field(country: STRING?), String("VN")),
    TruthLiteral(TRUE)
  ],
  Compare(GE, Field(orderCount: INTEGER), Integer(3))
]
~~~

Ký hiệu ? cho biết field nullable.

### Bước 4: Normalize

OR(country = "VN", TRUE) luôn TRUE theo logic ba giá trị của SQL vì TRUE OR UNKNOWN vẫn TRUE. Sau đó TRUE là identity của AND, nên node được rút gọn:

~~~text
And[
  Compare(EQ, Field(active: BOOLEAN), Bool(TRUE)),
  Compare(GE, Field(orderCount: INTEGER), Integer(3))
]
~~~

Phép rút gọn chỉ loại nhánh OR luôn đúng; hai điều kiện active và orderCount vẫn được giữ nguyên. Vì vậy, kết quả tương đương query chỉ chứa hai điều kiện này.

### Bước 5: Lower sang SQL

~~~sql
WHERE customer.active = ?
  AND customer.order_count >= ?
~~~

Parameter binding:

| Vị trí | Giá trị | Kiểu |
|---|---|---|
| 1 | TRUE | BOOLEAN |
| 2 | 3 | INTEGER |

Backend không cần parse lại tên field hay đoán kiểu. Nó dùng field mapping đã resolve và literal đã type-check.

### Bước 6: Lưu metadata và quan sát

Canonical IR có thể được hash để tái sử dụng plan. Source map vẫn giữ vị trí của các điều kiện gốc để log và giải thích. Execution metrics ghi thời gian compile, thời gian query, số hàng trả về và backend version. Không ghi literal nhạy cảm vào log nếu chính sách dữ liệu không cho phép.

## 21. Khi nào không nên normalize quá mức?

Không phải mọi biểu thức đều cần được biến thành một cây phẳng hoặc sắp xếp hoàn toàn. Một số thông tin có giá trị cần giữ lại:

- Thứ tự ưu tiên do DSL quy định khi biểu thức không thuần.
- Source grouping phục vụ diagnostic hoặc giải thích.
- Tên alias do người dùng đặt để hiển thị.
- Provenance cho biết điều kiện đến từ policy nào.
- Hint hoặc annotation mà backend cần nhưng không thuộc logic Boolean.
- Thông tin version và schema dùng để diễn giải literal.

Có thể giữ metadata ở side table hoặc node wrapper, trong khi phần predicate cốt lõi được chuẩn hóa. Mục tiêu là có một biểu diễn dễ kiểm tra và thực thi, không phải xóa sạch mọi thông tin nguồn.

Nếu DSL chỉ cho phép predicate thuần và deterministic, normalization có thể mạnh hơn. Nếu DSL cho phép hàm truy cập thời gian hiện tại, random, external lookup hoặc user-defined function, cần đánh dấu volatility và giới hạn phép biến đổi tương ứng.

## 22. Liên hệ với lập trình khai báo

IR là nơi đặc tả được biểu diễn độc lập với cách thực thi. Người viết DSL khai báo điều kiện cần thỏa; parser và semantic analyzer chuyển nó thành mô hình có kiểu; normalization tạo một hình thức nhất quán; backend chọn cách thực thi phù hợp.

| Lớp | Điều được mô tả | Thành phần chịu trách nhiệm |
|---|---|---|
| DSL | Ý định và quy tắc theo ngôn ngữ miền | Người dùng/nhà thiết kế DSL |
| AST | Cấu trúc cú pháp nguồn | Parser |
| Typed IR | Ý nghĩa, kiểu và tham chiếu đã phân giải | Semantic analyzer |
| Canonical IR | Dạng chuẩn đã đơn giản hóa | Normalization passes |
| Execution plan | Cách thực thi trên backend cụ thể | Backend compiler/optimizer |
| Runtime | Kết quả trên dữ liệu thật | Database, JVM hoặc rule engine |

Tách các lớp này giúp DSL có thể phát triển mà không buộc mọi backend hiểu từng biến thể cú pháp. Quan trọng hơn, semantics của đặc tả được kiểm tra trước khi thực thi, và các phép tối ưu chỉ được áp dụng khi bảo toàn ý nghĩa đã cam kết.

## 23. Câu hỏi tự kiểm tra

Thiết kế một DSL cho điều kiện áp dụng ưu đãi:

~~~text
customer.active
AND customer.country = "VN"
AND (
    customer.tier IN ["GOLD", "PLATINUM"]
    OR customer.orderCount >= 5
)
~~~

Hãy mô tả:

- AST parser tạo ra.
- Cách resolve field và literal theo schema.
- Typed IR cần có những node nào.
- Các bước normalization và thứ tự chạy.
- Cách xử lý AND/OR rỗng, TRUE/FALSE và no-filter.
- Semantics của field nullable và phép so sánh NULL.
- Quy tắc canonical serialization và cache key.
- Source map để giải thích lỗi sau normalization.
- Cách kiểm tra backend hỗ trợ node và kiểu dữ liệu.
- Cách lowering sang SQL có parameter binding.
- Test cho empty collection, NULL, constant folding và tính idempotent của normalization.

Sau đó giải thích:

- Vì sao AST chưa đủ để backend thực thi an toàn?
- Vì sao type checking cần diễn ra trước constant folding?
- Khi nào có thể flatten, reorder hoặc deduplicate AND/OR?
- Vì sao no-filter khác predicate TRUE?
- Làm thế nào giữ tương đương giữa Java evaluator và SQL backend?
- Khi nào backend phải từ chối một node thay vì bỏ qua nó?
- Vì sao canonical hash cần schema version và backend semantics?

Một IR tốt làm cho đặc tả trở nên có cấu trúc, có kiểu và có thể kiểm tra. Nó cho phép normalization và tối ưu diễn ra có kiểm soát, đồng thời giữ được đường truy vết từ ý định ban đầu đến câu lệnh hoặc kế hoạch thực thi cuối cùng.
