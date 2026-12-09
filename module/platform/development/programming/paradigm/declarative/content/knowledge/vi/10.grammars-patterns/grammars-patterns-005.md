# Văn phạm, ký hiệu kết thúc và ký hiệu không kết thúc

Một ngôn ngữ khai báo cần có cú pháp đủ rõ để con người viết được yêu cầu và máy có thể phân tích yêu cầu đó một cách nhất quán. Văn phạm (grammar) mô tả những chuỗi nào được xem là câu lệnh hợp lệ và cách các thành phần của câu lệnh kết hợp với nhau. Trong văn phạm, hai loại ký hiệu nền tảng là **ký hiệu kết thúc (terminal)** và **ký hiệu không kết thúc (nonterminal)**.

Terminal là những đơn vị xuất hiện trực tiếp trong chuỗi đầu vào sau khi phân tích từ vựng, chẳng hạn từ khóa SELECT, dấu phẩy, toán tử >=, số nguyên hoặc tên định danh. Nonterminal là tên các cấu trúc cú pháp được định nghĩa bằng những quy tắc sinh, chẳng hạn Query, Expression, Predicate hoặc SortList. Nonterminal giúp mô tả cấu trúc lồng nhau mà không phải liệt kê mọi chuỗi ký tự có thể có.

Sự phân biệt này xuất hiện trong SQL, JPQL, ngôn ngữ cấu hình, DSL, ngôn ngữ truy vấn và nhiều định dạng dữ liệu. Nó là nền tảng để parser chuyển câu lệnh thành cây cú pháp, rồi các bước phân tích ngữ nghĩa và engine thực thi tiếp tục xử lý. Hiểu grammar giúp thiết kế DSL có cấu trúc, phát hiện câu lệnh sai sớm và tách bạch cú pháp với ý nghĩa nghiệp vụ.

## 1. Văn phạm là gì?

Văn phạm hình thức mô tả cách tạo ra các chuỗi hợp lệ trong một ngôn ngữ. Một văn phạm phi ngữ cảnh (Context-Free Grammar - CFG) thường được biểu diễn bằng bộ bốn:

\[
G = (N, T, P, S)
\]

Trong đó:

- \(N\): tập các ký hiệu không kết thúc (nonterminals).
- \(T\): tập các ký hiệu kết thúc (terminals), thường không giao với \(N\).
- \(P\): tập các quy tắc sinh (productions).
- \(S\): ký hiệu bắt đầu (start symbol), thuộc \(N\).

Ký hiệu bắt đầu là cấu trúc cấp cao nhất mà parser cần nhận diện. Các quy tắc sinh chỉ ra một nonterminal có thể được thay bằng chuỗi terminal và/hoặc nonterminal nào.

Ví dụ một văn phạm số học đơn giản:

~~~text
Expression -> Number
Expression -> Expression "+" Number
Number     -> DIGIT
~~~

Expression và Number là nonterminal. + và DIGIT là terminal. Ký hiệu bắt đầu là Expression. Văn phạm này tạo ra các biểu thức như 4, 4+2, 4+2+7.

Một grammar có thể được viết bằng BNF, EBNF hoặc một ký pháp tương đương. Cách viết khác nhau nhưng ý tưởng cốt lõi vẫn là tập hợp các quy tắc mô tả cấu trúc hợp lệ.

## 2. Ký hiệu kết thúc (terminal)

Terminal là đơn vị cú pháp cơ bản mà parser nhận từ bộ phân tích từ vựng (lexer). Trong grammar, terminal thường được biểu diễn bằng:

- Từ khóa cố định: SELECT, FROM, WHERE, AND.
- Dấu phân cách: "(", ")", ",", ";" và ".".
- Toán tử: =, <>, >=, +, *.
- Nhóm token: IDENTIFIER, INTEGER_LITERAL, STRING_LITERAL.

Terminal có thể là một ký tự cụ thể, một chuỗi ký tự cố định hoặc một loại token được lexer nhận diện. Ví dụ, grammar có thể dùng terminal IDENTIFIER để đại diện cho mọi tên hợp lệ như customer, order_id hoặc createdAt.

### Terminal không nhất thiết là một ký tự

Xét câu lệnh:

~~~sql
SELECT customer_id
FROM orders
WHERE amount >= 100
~~~

Lexer có thể chuyển chuỗi ký tự thành dãy token:

~~~text
SELECT
IDENTIFIER("customer_id")
FROM
IDENTIFIER("orders")
WHERE
IDENTIFIER("amount")
GREATER_EQUAL
INTEGER_LITERAL(100)
~~~

Trong grammar, IDENTIFIER và INTEGER_LITERAL là terminal theo loại token. Các chuỗi customer_id, orders, amount và giá trị 100 là lexeme hoặc giá trị gắn với token. Phân biệt loại token với nội dung token giúp grammar không phải định nghĩa lại từng tên bảng, cột hay con số.

### Từ khóa và định danh

Lexer cần nhận diện từ khóa như SELECT và phân biệt chúng với identifier. Quy tắc cụ thể phụ thuộc ngôn ngữ:

- Có ngôn ngữ không phân biệt chữ hoa/chữ thường đối với từ khóa.
- Có ngôn ngữ cho phép dùng từ khóa làm identifier nếu đặt trong dấu quote.
- Có ngôn ngữ dành riêng một số từ khóa, còn từ khác chỉ là từ khóa theo ngữ cảnh.

Ví dụ, SELECT có thể là keyword token trong SQL, còn selectName thường là identifier. Lexer cũng phải xử lý khoảng trắng, comment, chuỗi có escape và quy tắc nhận diện toán tử nhiều ký tự.

### Lexing và parsing là hai việc khác nhau

Lexer xử lý ký tự đầu vào và tạo token. Parser xử lý chuỗi token theo grammar để nhận diện cấu trúc. Chẳng hạn, lexer có thể nhận >= thành một token GREATER_EQUAL; parser quyết định token đó có được phép xuất hiện tại vị trí toán tử so sánh trong biểu thức hay không.

Nếu chuỗi có ký tự không hợp lệ hoặc chuỗi literal chưa đóng, lỗi thường thuộc giai đoạn lexing. Nếu token hợp lệ nhưng xuất hiện sai vị trí, lỗi thuộc giai đoạn parsing.

## 3. Ký hiệu không kết thúc (nonterminal)

Nonterminal đại diện cho một nhóm cấu trúc cú pháp. Nó không xuất hiện như một token nguyên văn trong đầu vào; thay vào đó, parser nhận diện nó bằng cách áp dụng các quy tắc sinh.

Ví dụ:

~~~text
Query        -> SelectClause FromClause
SelectClause -> "SELECT" Projection
FromClause   -> "FROM" EntityName
Projection   -> "*" | Property
Property     -> IDENTIFIER
EntityName   -> IDENTIFIER
~~~

Query, SelectClause, FromClause, Projection, Property và EntityName là nonterminal. Các chuỗi SELECT, FROM, IDENTIFIER là terminal.

Nonterminal giúp chia một cấu trúc lớn thành những phần có ý nghĩa. Thay vì viết một quy tắc khổng lồ cho mọi câu truy vấn, grammar có thể định nghĩa riêng mệnh đề SELECT, nguồn dữ liệu, điều kiện và thứ tự.

### Nonterminal có thể lồng nhau

Một truy vấn có thể chứa biểu thức, biểu thức lại chứa phép toán và ngoặc:

~~~text
Query      -> "SELECT" Projection "FROM" Source
Projection -> "*" | Property | Projection "," Property
Source     -> IDENTIFIER
Property   -> IDENTIFIER | Property "." IDENTIFIER
~~~

Với grammar này, customer.name có thể được phân tích thành Property, còn id, customer.name là một Projection gồm nhiều thuộc tính. Cấu trúc lồng nhau cho phép parser tạo cây cú pháp phản ánh quan hệ giữa các thành phần.

## 4. Quy tắc sinh, ký hiệu bắt đầu và epsilon

Một production có dạng:

~~~text
Nonterminal -> chuỗi các ký hiệu
~~~

Ví dụ:

~~~text
BooleanExpr -> Comparison
BooleanExpr -> BooleanExpr "AND" Comparison
Comparison  -> IDENTIFIER "=" Literal
Literal     -> INTEGER_LITERAL | STRING_LITERAL
~~~

Hai quy tắc cho BooleanExpr có nghĩa biểu thức boolean có thể là một phép so sánh hoặc một biểu thức đã có nối thêm AND với phép so sánh khác.

### Ký hiệu bắt đầu

Ký hiệu bắt đầu xác định loại cấu trúc mà grammar chấp nhận ở cấp cao nhất. Nếu Query là start symbol, parser mong đợi toàn bộ đầu vào tạo thành một Query, thường kèm điều kiện token kết thúc đầu vào (EOF) để bảo đảm không còn phần dư ngoài ý muốn.

### Epsilon: chuỗi rỗng

Một production có thể cho phép không sinh ra ký hiệu nào. Chuỗi rỗng thường được ký hiệu là \(\varepsilon\):

~~~text
OptionalWhere -> "WHERE" Predicate
OptionalWhere -> ε
~~~

Điều này biểu đạt mệnh đề WHERE là tùy chọn. Nếu có WHERE, phải theo sau bởi Predicate; nếu không, cấu trúc này không tạo token nào.

Không nên nhầm epsilon với token rỗng trong đầu vào. Epsilon là lựa chọn của grammar để không thêm ký hiệu vào chuỗi được sinh.

## 5. BNF và EBNF

BNF (Backus-Naur Form) mô tả cấu trúc bằng production. EBNF (Extended BNF) bổ sung ký pháp tiện lợi cho phần tùy chọn và lặp:

| Ký pháp EBNF | Ý nghĩa |
|---|---|
| "SELECT" | Terminal literal |
| A B | A theo sau bởi B |
| A \| B | Chọn A hoặc B |
| [ A ] | A là tùy chọn |
| { A } | A lặp 0 hoặc nhiều lần |
| ε | Chuỗi rỗng |

Ký pháp cụ thể có thể khác giữa các tài liệu và công cụ grammar; cần đọc quy ước của parser generator đang sử dụng.

Ví dụ EBNF cho một phần DSL truy vấn:

~~~ebnf
Query       = "SELECT", Projection,
              "FROM", EntityRef,
              [ "WHERE", Predicate ],
              [ "ORDER", "BY", SortList ] ;

Projection  = "*" | Property, { ",", Property } ;
EntityRef   = Identifier, [ Identifier ] ;
Property    = Identifier, { ".", Identifier } ;
SortList    = SortItem, { ",", SortItem } ;
SortItem    = Property, [ "ASC" | "DESC" ] ;
~~~

Grammar cho phép các câu lệnh:

~~~sql
SELECT *
FROM Customer
~~~

~~~sql
SELECT id, name
FROM Customer c
WHERE c.active = TRUE
ORDER BY c.name ASC, c.id DESC
~~~

Ở đây:

- Query, Projection, EntityRef, Property, SortList, SortItem là nonterminal.
- SELECT, FROM, WHERE, ORDER, BY, ASC, DESC, *, dấu phẩy và dấu chấm là terminal.
- Identifier là tên loại token do lexer cung cấp.
- Hai mệnh đề WHERE và ORDER BY là tùy chọn do được đặt trong ngoặc vuông.
- Danh sách thuộc tính và khóa sắp xếp có thể lặp nhờ { ... }.

Đây chỉ là một grammar con để minh họa. Một ngôn ngữ truy vấn hoàn chỉnh còn cần định nghĩa literal, toán tử, hàm, alias, join, grouping, comment, quy tắc quote và các giới hạn ngữ nghĩa khác.

## 6. Từ chuỗi đầu vào đến cây cú pháp

Parser thường tạo một parse tree hoặc abstract syntax tree (AST) từ chuỗi token. Parse tree thể hiện các production đã được áp dụng; AST lược bỏ một số chi tiết cú pháp không cần thiết cho các bước sau.

Ví dụ biểu thức:

~~~text
amount >= 100
~~~

Lexer có thể tạo:

~~~text
IDENTIFIER("amount")
GREATER_EQUAL
INTEGER_LITERAL(100)
~~~

Một parse tree giản lược:

~~~text
Comparison
├── Property
│   └── IDENTIFIER("amount")
├── GREATER_EQUAL
└── Literal
    └── INTEGER_LITERAL(100)
~~~

AST có thể biểu diễn gọn hơn:

~~~text
GreaterThanOrEqual
├── Property("amount")
└── Integer(100)
~~~

Các bước sau có thể dùng AST để kiểm tra thuộc tính amount có tồn tại, có kiểu so sánh được với số nguyên hay không, và chuyển điều kiện thành biểu diễn nội bộ để engine xử lý.

### Derivation

Derivation (suy dẫn) là quá trình thay một nonterminal bằng vế phải của production. Ví dụ:

~~~text
Query
=> "SELECT" Projection "FROM" EntityRef
=> "SELECT" Property "FROM" EntityRef
=> "SELECT" IDENTIFIER "FROM" IDENTIFIER
~~~

Khi các nonterminal đã được thay hết, ta thu được một chuỗi terminal. Nếu chuỗi token đầu vào khớp với một chuỗi được grammar sinh ra, nó hợp lệ về mặt cú pháp.

## 7. Grammar không tự quyết định ý nghĩa nghiệp vụ

Một câu lệnh có thể đúng cú pháp nhưng sai ngữ nghĩa. Ví dụ:

~~~sql
SELECT unknownField
FROM Customer
~~~

Nếu grammar chỉ yêu cầu SELECT theo sau bởi một Property và FROM theo sau bởi EntityRef, câu lệnh này có thể được parser chấp nhận. Nhưng bước semantic analysis cần xác nhận:

- Customer có phải entity đã khai báo không?
- unknownField có phải persistent attribute của Customer không?
- Thuộc tính có truy cập được trong ngữ cảnh này không?
- Kiểu của thuộc tính có phù hợp với biểu thức tiếp theo không?
- Người gọi có quyền truy vấn dữ liệu đó không?

Grammar chủ yếu mô tả cấu trúc cú pháp. Kiểm tra tên có tồn tại, kiểu dữ liệu, quyền truy cập, quan hệ giữa các biến và ràng buộc nghiệp vụ thường thuộc semantic analysis, type checking hoặc validation.

### Phân biệt các tầng

| Tầng | Câu hỏi | Ví dụ lỗi |
|---|---|---|
| Lexing | Ký tự có tạo thành token hợp lệ không? | Chuỗi literal chưa đóng |
| Parsing | Các token có đúng cấu trúc grammar không? | Thiếu FROM hoặc dấu ngoặc không cân bằng |
| Semantic analysis | Cấu trúc có ý nghĩa trong mô hình không? | Entity hoặc thuộc tính không tồn tại |
| Type checking | Các phép toán có dùng đúng kiểu không? | So sánh ngày với kiểu không tương thích |
| Validation nghiệp vụ | Yêu cầu có đáp ứng quy tắc domain không? | Khoảng ngày bắt đầu lớn hơn ngày kết thúc |
| Planning/execution | Engine thực hiện yêu cầu bằng cách nào? | Kế hoạch tốn kém hoặc thiếu tài nguyên |

Tách các tầng giúp thông báo lỗi chính xác hơn và tránh cố nhồi mọi quy tắc nghiệp vụ vào grammar.

## 8. Tính mơ hồ của grammar

Một grammar mơ hồ (ambiguous) nếu có ít nhất một chuỗi đầu vào tạo ra nhiều parse tree khác nhau hoặc nhiều cách suy dẫn tương ứng với cấu trúc khác nhau.

Ví dụ grammar số học:

~~~text
Expr -> Expr "+" Expr
Expr -> Expr "*" Expr
Expr -> "(" Expr ")"
Expr -> NUMBER
~~~

Với đầu vào:

~~~text
2 + 3 * 4
~~~

Grammar trên có thể tạo hai cách hiểu:

~~~text
(2 + 3) * 4
~~~

hoặc:

~~~text
2 + (3 * 4)
~~~

Hai cách hiểu cho kết quả khác nhau. Ngôn ngữ cần quy định toán tử nhân có độ ưu tiên cao hơn cộng và quy tắc kết hợp của mỗi toán tử.

### Mã hóa độ ưu tiên bằng các nonterminal riêng

Có thể phân tầng grammar:

~~~text
Expression -> Expression "+" Term | Term
Term       -> Term "*" Factor | Factor
Factor     -> "(" Expression ")" | NUMBER
~~~

Expression xử lý phép cộng, Term xử lý phép nhân, Factor xử lý ngoặc hoặc số. Vì Term nằm bên trong Expression, phép nhân được nhóm trước phép cộng.

Với grammar này, 2 + 3 * 4 được phân tích thành:

~~~text
2 + (3 * 4)
~~~

Quy tắc kết hợp trái được thể hiện qua dạng đệ quy trái của Expression và Term. Tuy nhiên, parser recursive descent đơn giản thường không xử lý trực tiếp đệ quy trái. Có thể chuyển grammar sang dạng không đệ quy trái hoặc dùng parser generator hỗ trợ cơ chế phù hợp.

## 9. Đệ quy trái, left factoring và lựa chọn parser

### Đệ quy trái

Production:

~~~text
Expression -> Expression "+" Term | Term
~~~

là đệ quy trái vì nonterminal Expression xuất hiện ở đầu vế phải của chính nó. Parser top-down đơn giản có thể gọi lặp vô hạn khi cố phân tích Expression.

Một dạng tương đương về ngôn ngữ có thể chuyển thành:

~~~text
Expression -> Term ExpressionTail
ExpressionTail -> "+" Term ExpressionTail | ε
~~~

Grammar mới tránh đệ quy trái trực tiếp. Khi xây dựng AST, parser hoặc bước xử lý sau cần kết hợp các phép cộng theo hướng trái để giữ ngữ nghĩa mong muốn. Không nên suy ra associativity chỉ từ việc danh sách toán hạng được biểu diễn bằng đệ quy phải.

### Left factoring

Nếu hai production có cùng tiền tố:

~~~text
Statement -> "IF" Condition "THEN" Statement "ELSE" Statement
Statement -> "IF" Condition "THEN" Statement
~~~

parser top-down có thể chưa biết chọn production nào sau khi đọc tiền tố chung. Left factoring tách phần chung:

~~~text
Statement -> "IF" Condition "THEN" Statement ElsePart
ElsePart  -> "ELSE" Statement | ε
~~~

Với ví dụ thực tế, còn phải giải quyết quy tắc gắn ELSE với IF gần nhất (dangling else). Một grammar hoặc quy tắc ưu tiên cần diễn đạt rõ lựa chọn đó.

### LL và LR ở mức khái quát

- Parser LL thường phân tích từ trái sang phải, xây dựng suy dẫn trái và dự đoán production từ token nhìn trước. Grammar thường cần tránh đệ quy trái và có thể cần left factoring.
- Parser LR phân tích từ trái sang phải, xây dựng suy dẫn phải theo chiều ngược; có thể xử lý nhiều grammar biểu thức với đệ quy trái và precedence/associativity được khai báo.
- Parser PEG dùng ordered choice: thứ tự lựa chọn nhánh có ý nghĩa, khác với phép chọn thay thế không thứ tự của CFG truyền thống.

Không có một loại parser phù hợp cho mọi DSL. Cần cân nhắc độ phức tạp grammar, khả năng báo lỗi, hiệu năng, công cụ sinh parser và khả năng bảo trì.

## 10. Grammar cho biểu thức điều kiện của DSL khai báo

Một DSL lọc dữ liệu có thể dùng grammar riêng cho biểu thức boolean. Ví dụ EBNF:

~~~ebnf
Predicate   = OrExpr ;
OrExpr      = AndExpr, { "OR", AndExpr } ;
AndExpr     = NotExpr, { "AND", NotExpr } ;
NotExpr     = [ "NOT" ], PrimaryPredicate ;
PrimaryPredicate
            = Comparison | "(", Predicate, ")" ;
Comparison  = Property, Comparator, Literal ;
Comparator  = "=" | "<>" | "<" | "<=" | ">" | ">=" ;
Property    = Identifier, { ".", Identifier } ;
Literal     = StringLiteral | NumberLiteral | "TRUE" | "FALSE" | "NULL" ;
~~~

Các tầng OrExpr, AndExpr và NotExpr biểu đạt thứ tự ưu tiên:

1. NOT có độ ưu tiên cao nhất.
2. AND được nhóm trước OR.
3. Ngoặc cho phép người viết thay đổi cách nhóm một cách tường minh.

Ví dụ:

~~~text
status = "PAID" OR amount >= 100 AND active = TRUE
~~~

được hiểu theo cấu trúc:

~~~text
status = "PAID"
OR
(amount >= 100 AND active = TRUE)
~~~

Grammar cho biết câu lệnh có cấu trúc hợp lệ. Semantic analysis vẫn cần kiểm tra status, amount, active có tồn tại, kiểu literal có tương thích và NULL được xử lý theo ngữ nghĩa nào.

## 11. Thiết kế terminal và nonterminal dễ bảo trì

Khi thiết kế grammar cho DSL, nên đặt tên theo vai trò cú pháp:

- Query, Statement, Expression: cấu trúc cấp cao.
- Projection, Source, Predicate, SortList: thành phần của câu lệnh.
- Identifier, StringLiteral, IntegerLiteral: loại token.
- Comparison, FunctionCall, PropertyPath: dạng biểu thức cụ thể.

Một số nguyên tắc:

1. Dùng terminal cho từ khóa, dấu câu, toán tử và loại token do lexer nhận diện.
2. Dùng nonterminal cho cấu trúc có thể lồng nhau hoặc có nhiều dạng hợp lệ.
3. Định nghĩa start symbol rõ ràng cho mỗi loại tài liệu hoặc entry point.
4. Gom quy tắc lặp và tùy chọn thành cấu trúc dễ đọc; tránh production quá dài.
5. Quy định precedence và associativity của toán tử.
6. Phân biệt cú pháp với kiểm tra tên, kiểu, quyền và quy tắc nghiệp vụ.
7. Tài liệu hóa token đặc biệt, escape, comment, khoảng trắng và từ khóa dành riêng.

Không nên tạo nonterminal cho mọi ký tự nhỏ nếu điều đó khiến grammar khó đọc. Ngược lại, không nên gộp toàn bộ câu lệnh vào một production duy nhất; khi đó grammar khó mở rộng và lỗi khó xác định vị trí.

## 12. Kiểm thử grammar và chất lượng thông báo lỗi

Grammar là một phần của giao diện ngôn ngữ. Thay đổi production có thể làm câu lệnh cũ không còn hợp lệ hoặc khiến câu lệnh trước đây có một nghĩa trở nên mơ hồ. Vì vậy, cần kiểm thử cả đầu vào hợp lệ lẫn không hợp lệ.

### Bộ ca kiểm thử

| Loại | Ví dụ | Điều cần xác nhận |
|---|---|---|
| Câu lệnh tối thiểu | SELECT * FROM Customer | Parse thành công |
| Thành phần tùy chọn | Có hoặc không WHERE/ORDER BY | Chấp nhận đúng các biến thể |
| Danh sách | Nhiều cột phân cách bằng dấu phẩy | Lặp đúng số phần tử |
| Lồng nhau | Biểu thức có ngoặc | Cây cú pháp đúng cấu trúc |
| Ưu tiên toán tử | a OR b AND c | AND được nhóm trước OR |
| Token sai | Chuỗi chưa đóng | Báo lỗi lexing |
| Cấu trúc sai | SELECT FROM Customer | Báo lỗi parsing tại vị trí phù hợp |
| Cấu trúc đúng nhưng sai ngữ nghĩa | Thuộc tính không tồn tại | Parser thành công, semantic analysis báo lỗi |

### Kiểm thử tương thích grammar

Với DSL đã được sử dụng, nên lưu một tập câu lệnh thực tế làm regression corpus. Khi thay grammar:

- Parse lại các câu lệnh hợp lệ đã lưu.
- Xác nhận câu lệnh không hợp lệ vẫn bị từ chối.
- So sánh AST trước và sau với những cấu trúc không chủ đích thay đổi.
- Kiểm tra precedence, associativity và vị trí lỗi.
- Đánh giá các thay đổi phá vỡ tương thích và có kế hoạch phiên bản nếu cần.

### Thông báo lỗi hữu ích

Parser nên báo vị trí lỗi, token gặp được và nhóm token mong đợi nếu có thể. Ví dụ:

~~~text
Lỗi tại dòng 3, cột 12:
Đang mong đợi tên thuộc tính sau dấu chấm,
nhưng gặp từ khóa FROM.
~~~

Thông báo rõ giúp người viết DSL sửa câu lệnh nhanh hơn. Với parser có recovery, cần bảo đảm AST lỗi không bị đưa vào engine thực thi như một truy vấn hợp lệ.

## 13. Từ grammar đến engine khai báo

Trong một hệ thống truy vấn hoặc DSL khai báo, quá trình thường có dạng:

~~~text
Chuỗi nguồn
   |
   v
Lexer: ký tự -> token
   |
   v
Parser: token + grammar -> parse tree / AST
   |
   v
Semantic analysis: tên, kiểu, quan hệ, quyền
   |
   v
Logical representation / logical plan
   |
   v
Optimizer
   |
   v
Execution engine
~~~

Grammar quyết định câu lệnh có đúng cấu trúc hay không. Nó không quy định engine phải dùng thuật toán nào để thực thi. Hai câu lệnh có AST khác nhau có thể được chuẩn hóa thành cùng logical plan; một logical plan có thể được optimizer chuyển thành nhiều physical plan tương đương về ngữ nghĩa.

Ví dụ, câu lệnh:

~~~sql
SELECT name
FROM Customer
WHERE status = 'ACTIVE'
~~~

cần được lexer nhận diện token, parser dựng cấu trúc Query, semantic analyzer xác nhận Customer và name/status tồn tại, rồi engine mới tạo kế hoạch đọc dữ liệu. Cú pháp hợp lệ chỉ là điều kiện đầu tiên để truy vấn có thể chạy.

Đây là cách grammar hỗ trợ mục tiêu của lập trình khai báo: người dùng mô tả kết quả mong muốn bằng ngôn ngữ có cấu trúc; hệ thống phân tích mô tả, xác nhận ý nghĩa và lựa chọn cách thực thi.

## Kết luận

Terminal là đơn vị cú pháp cơ bản do lexer cung cấp; nonterminal là cấu trúc được định nghĩa bằng production; start symbol chỉ ra loại đầu vào mà grammar cần nhận diện. Các quy tắc sinh kết hợp những ký hiệu này thành ngôn ngữ, còn parser dùng chúng để tạo parse tree hoặc AST. Grammar cần thể hiện rõ cấu trúc, tính tùy chọn, lặp, độ ưu tiên và associativity; semantic analysis tiếp tục kiểm tra tên, kiểu và quy tắc nghiệp vụ. Khi tách rõ lexing, parsing, semantics và execution, DSL khai báo sẽ dễ hiểu, dễ mở rộng và có hành vi nhất quán hơn.
